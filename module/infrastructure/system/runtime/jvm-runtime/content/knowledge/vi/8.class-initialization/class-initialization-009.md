# Thiết kế khởi tạo lười và chẩn đoán deadlock khi nạp ứng dụng

## Mục tiêu bài học

Sau bài này, bạn có thể:

- Phân biệt nạp lớp, liên kết và khởi tạo lớp; xác định những thao tác làm JVM khởi tạo một class.
- Giải thích thứ tự chạy static field initializer và static initializer block.
- Chọn cách khởi tạo lười phù hợp bằng initialization-on-demand holder, enum hoặc double-checked locking.
- Giải thích vì sao cơ chế khởi tạo lớp của JVM an toàn giữa nhiều thread và cách nó công bố trạng thái đã khởi tạo.
- Nhận diện deadlock do hai thread khởi tạo chéo class hoặc do static initializer giữ khóa ứng dụng.
- Dùng thread dump, class initialization log và Java Flight Recorder để điều tra ứng dụng bị treo trong lúc khởi động.
- Thiết kế static initializer ngắn, dễ dự đoán và tránh phụ thuộc vòng giữa các class.

## 1. Nạp lớp, liên kết và khởi tạo là những giai đoạn khác nhau

JVM không chạy static initializer ngay khi tìm thấy file `.class`. Một class đi qua ba giai đoạn khái quát:

- **Loading:** class loader tìm byte của lớp và JVM tạo định nghĩa class tương ứng.
- **Linking:** JVM kiểm tra class file, chuẩn bị dữ liệu static và resolve các symbolic reference theo nhu cầu.
- **Initialization:** JVM thực thi các phép gán static field có biểu thức khởi tạo và các static initializer block theo thứ tự quy định.

Vì vậy, một class có thể đã được load nhưng chưa được initialize. Ví dụ, class loader có thể tìm thấy `DatabaseClient.class` khi ứng dụng khởi động, nhưng static initializer của class chỉ chạy khi có thao tác chủ động sử dụng class đó.

```mermaid
flowchart TD
    A[Class loader doc byte] --> B[Loading]
    B --> C[Linking]
    C --> D[Verification]
    D --> E[Preparation: static fields nhan gia tri mac dinh]
    E --> F[Resolution: symbolic references]
    F --> G[Cho den khi co active use]
    G --> H[Initialization: chay static initializers]
    H --> I[Class san sang duoc su dung]
```

Resolution có thể được thực hiện sớm hoặc trì hoãn đến khi symbolic reference được dùng. Điều này không thay đổi quy tắc rằng initialization có những điểm kích hoạt cụ thể. Nắm rõ ranh giới này giúp phân biệt log class loading với log class initialization và tránh kết luận sai rằng mọi class được load đều đã chạy static initializer.

## 2. Khi nào JVM khởi tạo một class?

Theo quy tắc của Java, một class được initialize ngay trước lần đầu tiên xảy ra một trong những thao tác chủ động sử dụng sau:

- Tạo instance của class bằng `new`.
- Gọi một static method được khai báo bởi class.
- Gán một static field được khai báo bởi class.
- Đọc một static field được khai báo bởi class, trừ trường hợp field là *constant variable* theo định nghĩa của Java.
- Một số thao tác reflection yêu cầu khởi tạo class, chẳng hạn `Class.forName(name, true, loader)`.

Ví dụ:

```java
final class FeatureFlags {
    static {
        System.out.println("FeatureFlags initialized");
    }

    static boolean enabled() {
        return true;
    }
}

public class Startup {
    public static void main(String[] args) {
        System.out.println("before");
        FeatureFlags.enabled();
        System.out.println("after");
    }
}
```

Khi `FeatureFlags.enabled()` được gọi lần đầu, JVM khởi tạo `FeatureFlags` trước khi thực hiện thân static method. Log sẽ xuất hiện theo thứ tự `before`, `FeatureFlags initialized`, rồi `after`.

### 2.1. Constant variable là ngoại lệ quan trọng

Một `static final` primitive hoặc `String` được khởi tạo bằng constant expression có thể là *constant variable*:

```java
final class BuildInfo {
    static final int API_LEVEL = 3;
    static final String NAME = "checkout";

    static {
        System.out.println("BuildInfo initialized");
    }
}
```

Đọc `BuildInfo.API_LEVEL` hoặc `BuildInfo.NAME` từ class khác không nhất thiết làm `BuildInfo` được initialize. Compiler có thể nhúng giá trị constant trực tiếp vào bytecode của client. Vì vậy, không nên dùng việc đọc constant variable làm cơ chế kích hoạt khởi tạo lười.

Ngược lại, một field `static final` có giá trị được tính bằng lời gọi method hoặc biểu thức không phải constant expression thường cần class initialization để nhận giá trị:

```java
final class RuntimeConfig {
    static final String ENDPOINT = System.getenv("APP_ENDPOINT");
}
```

`ENDPOINT` không phải constant variable theo nghĩa của JLS. Việc đọc field này cần đảm bảo class đã được initialize.

### 2.2. Khởi tạo superclass và superinterface

Khi một class được initialize, JVM trước hết initialize superclass của nó. JVM cũng phải initialize những superinterface có khai báo default method theo quy tắc của JLS. Điều này bảo đảm các default method cần thiết đã sẵn sàng trước khi class con được khởi tạo.

Việc initialize một interface riêng không tự động initialize tất cả superinterface của nó. Đây là điểm khác với class inheritance và thường quan trọng khi đọc log khởi tạo của hệ thống có nhiều interface.

## 3. Thứ tự thực thi static initializer

Trong một class, các phép gán field static có biểu thức khởi tạo và static initializer block được thực hiện theo thứ tự văn bản trong class, sau khi các bước khởi tạo cha cần thiết hoàn tất.

```java
final class RuntimeSettings {
    static String mode = readMode();

    static {
        System.out.println("mode=" + mode);
    }

    static int retries = 3;

    static String readMode() {
        System.out.println("readMode");
        return "safe";
    }
}
```

Khi `RuntimeSettings` được initialize, thứ tự là:

1. JVM chuẩn bị các static field với giá trị mặc định (`null`, `0`, `false`...).
2. Chạy biểu thức khởi tạo `mode = readMode()`.
3. Chạy static block và in giá trị `mode`.
4. Gán `retries = 3`.

Không phải tất cả static field đều được gán giá trị cuối cùng ngay trong bước preparation. Preparation chỉ cấp giá trị mặc định; biểu thức khởi tạo trong mã Java chạy ở bước initialization.

### 3.1. Truy cập đệ quy trong lúc class đang khởi tạo

Nếu chính thread đang initialize class lại yêu cầu initialize class đó, JVM nhận biết đây là yêu cầu đệ quy của cùng thread và không chờ chính nó. Tuy nhiên, phần code tiếp tục chạy có thể quan sát static field chưa được gán giá trị cuối cùng.

```java
final class Registry {
    static final String NAME = lookupName();

    static String lookupName() {
        return NAME == null ? "default" : NAME;
    }
}
```

Trong ví dụ này, khi `lookupName()` chạy, `NAME` vẫn đang mang giá trị mặc định `null`, vì biểu thức gán chưa hoàn tất. Việc đọc field trong quá trình khởi tạo đệ quy không nhất thiết gây deadlock, nhưng có thể tạo trạng thái khởi tạo khó hiểu.

Tránh gọi qua lại nhiều lớp trong static initializer. Nếu cần phối hợp nhiều thành phần, hãy đưa logic vào một phương thức khởi tạo rõ ràng sau khi các class đã được initialize.

## 4. Vì sao cơ chế khởi tạo lớp an toàn giữa nhiều thread?

JVM đồng bộ hóa quá trình initialize một class hoặc interface. Với một class cụ thể:

- Một thread thực hiện initialization.
- Thread khác nếu cần dùng class trong khi initialization đang diễn ra sẽ phải chờ kết quả.
- Khi initialization thành công, các thread chờ có thể tiếp tục sử dụng class đã được khởi tạo.
- Các thao tác khởi tạo được công bố an toàn theo quy tắc memory model; thread sử dụng class sau khi initialization hoàn tất nhìn thấy trạng thái đã được thiết lập.

Đây là nền tảng của các mẫu khởi tạo lười dựa trên static nested class. Ứng dụng không cần tự thêm `synchronized` cho lần khởi tạo class do JVM quản lý.

JVM dùng một initialization lock gắn với từng class/interface theo mô hình đặc tả. Cách hiện thực lock cụ thể là chi tiết của JVM; không nên giả định lock này luôn xuất hiện như một object monitor thông thường trong mọi loại thread dump.

### 4.1. Nhiều thread cùng yêu cầu một class

Giả sử hai thread cùng gọi `ServiceRegistry.instance()` lần đầu:

1. Thread A bắt đầu initialize class `ServiceRegistry`.
2. Thread B cũng cần class này và phải chờ initialization hoàn tất.
3. Thread A hoàn tất static initializer.
4. Thread B tiếp tục và nhìn thấy trạng thái đã khởi tạo.

Không có hai lần chạy đồng thời static initializer của cùng class. Đây là bảo đảm của JVM, không phải hành vi may rủi theo tốc độ CPU.

### 4.2. Khởi tạo thành công và safe publication

Các static field được gán trong quá trình class initialization được công bố an toàn cho những thread sử dụng class sau khi initialization hoàn tất. Do đó, một object được tạo và gán vào `static final` trong initializer có thể được chia sẻ mà không cần thêm khóa chỉ để công bố tham chiếu ban đầu.

Điều này không làm object mutable trở nên thread-safe. Nếu object được chia sẻ sau đó và nhiều thread cùng sửa trạng thái, ứng dụng vẫn cần đồng bộ hóa hoặc thiết kế immutable/concurrent phù hợp.

## 5. Thiết kế khởi tạo lười

Khởi tạo lười (lazy initialization) trì hoãn việc tạo một object hoặc tài nguyên cho đến khi thực sự cần. Nó hữu ích khi:

- Thành phần tốn thời gian hoặc bộ nhớ nhưng không phải mọi luồng chạy đều sử dụng.
- Ứng dụng có nhiều chế độ chạy, plugin hoặc tính năng tùy chọn.
- Việc tạo object phụ thuộc cấu hình chỉ có sau một giai đoạn khởi động.
- Cần giảm công việc trên đường khởi động chính.

Lazy initialization cũng có chi phí: trạng thái phức tạp hơn, lỗi tạo object xuất hiện muộn hơn, request đầu tiên có thể chịu độ trễ, và thiết kế không đúng có thể tạo race condition hoặc deadlock.

Không nên mặc định mọi dependency đều cần lazy. Với object nhỏ, bất biến và luôn được dùng, eager initialization thường đơn giản và dễ dự đoán hơn.

## 6. Initialization-on-demand holder idiom

Đây thường là lựa chọn gọn nhất để tạo một singleton lười, an toàn giữa nhiều thread mà không cần viết khóa thủ công.

```java
public final class MetricsRegistry {
    private MetricsRegistry() {
        // Khoi tao registry.
    }

    private static class Holder {
        static final MetricsRegistry INSTANCE = new MetricsRegistry();
    }

    public static MetricsRegistry instance() {
        return Holder.INSTANCE;
    }
}
```

Khi `MetricsRegistry` được load, class lồng `Holder` chưa cần được initialize. Lần đầu gọi `instance()`, JVM phải đọc `Holder.INSTANCE`, thao tác này kích hoạt initialization của `Holder`. JVM bảo đảm chỉ một thread thực hiện khởi tạo và các thread khác chờ. Object được tạo đúng một lần nếu initialization thành công.

### 6.1. Ưu điểm

- Lazy thật sự: `Holder` chỉ được initialize khi `instance()` được gọi.
- Thread-safe nhờ cơ chế class initialization của JVM.
- Không cần `volatile`, double-check hoặc khóa mỗi lần truy cập.
- Code ngắn, dễ đọc và dễ kiểm tra.

### 6.2. Giới hạn

- Phù hợp với static singleton hoặc tài nguyên có vòng đời gắn với class loader.
- Nếu constructor hoặc static initializer thất bại, class `Holder` bị đánh dấu khởi tạo lỗi; JVM không tự thử lại initializer ở lần gọi sau.
- Nếu cần reset, reload cấu hình hoặc retry có kiểm soát, cần một abstraction quản lý vòng đời riêng thay vì dựa vào class initialization.
- Mỗi class loader có định nghĩa `MetricsRegistry` riêng và do đó có instance riêng; singleton ở đây là singleton theo định nghĩa class trong một class loader.

## 7. Enum singleton

Nếu cần một singleton đơn giản, enum thường là lựa chọn an toàn và ngắn gọn:

```java
public enum ApplicationClock {
    INSTANCE;

    public long now() {
        return System.currentTimeMillis();
    }
}
```

Enum được initialize theo cơ chế khởi tạo class của JVM. Constant `INSTANCE` được tạo khi enum được initialize, vì vậy việc truy cập lần đầu có tính lazy theo quy tắc class initialization. Java cũng cung cấp semantics serialization và reflection đặc biệt cho enum singleton.

Enum phù hợp khi singleton không cần kế thừa một class khác và không cần cơ chế tạo instance tùy biến. Nó không phải lựa chọn phù hợp cho mọi loại dependency có cấu hình, reset hoặc vòng đời theo request/application context.

## 8. Double-checked locking với `volatile`

Khi cần lazy initialization cho một field static hoặc instance field mà không muốn khóa ở mọi lần đọc, có thể dùng double-checked locking (DCL). Cách này chỉ an toàn khi tham chiếu được khai báo `volatile` trên Java Memory Model hiện đại.

```java
public final class ExpensiveClient {
    private static volatile ExpensiveClient instance;

    private ExpensiveClient() {
        // Tao ket noi hoac cau truc noi bo.
    }

    public static ExpensiveClient instance() {
        ExpensiveClient result = instance;
        if (result == null) {
            synchronized (ExpensiveClient.class) {
                result = instance;
                if (result == null) {
                    result = new ExpensiveClient();
                    instance = result;
                }
            }
        }
        return result;
    }
}
```

### 8.1. Vì sao cần hai lần kiểm tra?

- Lần kiểm tra ngoài khóa giúp các lần gọi sau khi object đã tồn tại tránh phải vào `synchronized`.
- Nếu chưa có object, thread vào khóa.
- Lần kiểm tra bên trong khóa bảo đảm thread không tạo object lần nữa nếu một thread khác vừa tạo xong.
- Thread tạo object gán vào field `volatile`; các thread đọc field sau đó nhận được tham chiếu đã được công bố theo semantics của `volatile`.

### 8.2. Vì sao `volatile` là bắt buộc?

Việc tạo object gồm nhiều thao tác: cấp phát vùng nhớ, thiết lập field và công bố tham chiếu. Nếu tham chiếu không có cơ chế công bố phù hợp, thread khác có thể quan sát tham chiếu trước khi thấy đầy đủ trạng thái được khởi tạo theo mô hình bộ nhớ.

`volatile` thiết lập quan hệ visibility và ordering cần thiết cho DCL. DCL không có `volatile` là mẫu lỗi trên Java hiện đại; không nên dùng phiên bản cũ của mẫu này.

### 8.3. Khi nào nên dùng DCL?

DCL hữu ích khi cần lazy initialization của field và đường đọc sau lần khởi tạo rất thường xuyên. Tuy nhiên, code phức tạp hơn holder idiom. Nếu không có yêu cầu cụ thể về vòng đời hoặc hiệu năng, holder idiom thường dễ bảo trì hơn cho static singleton.

## 9. Khởi tạo lười bằng synchronized accessor

Một cách đơn giản khác là đồng bộ hóa toàn bộ phương thức lấy instance:

```java
public final class FormatterCache {
    private static FormatterCache instance;

    private FormatterCache() {}

    public static synchronized FormatterCache instance() {
        if (instance == null) {
            instance = new FormatterCache();
        }
        return instance;
    }
}
```

Cách này dễ hiểu và thread-safe. Mỗi lần gọi accessor đều cần lấy monitor của class, kể cả sau khi instance đã tồn tại. Với nhiều ứng dụng, chi phí này không đáng kể; chỉ nên chuyển sang DCL sau khi đo được contention hoặc overhead thực tế.

Đối với instance field, có thể đồng bộ hóa trên một lock riêng hoặc dùng một abstraction phù hợp. Tránh đồng bộ hóa trên object công khai mà code bên ngoài có thể khóa tùy ý.

## 10. Khởi tạo lười không phải là retry tự động

Các mẫu dựa trên class initialization có một đặc tính quan trọng: nếu initialization thất bại, class được đánh dấu erroneous. JVM không chạy lại static initializer ở lần truy cập tiếp theo.

Ví dụ:

```java
final class RemoteSettings {
    static final String VALUE = loadFromRemoteService();

    static String loadFromRemoteService() {
        throw new IllegalStateException("service unavailable");
    }
}
```

Lần đầu active use có thể ném `ExceptionInInitializerError` vì lỗi ban đầu là exception không thuộc `Error`. Những lần active use sau có thể ném `NoClassDefFoundError` với thông báo như `Could not initialize class RemoteSettings`.

Nếu khởi tạo phụ thuộc mạng, database hoặc service ngoài, static initializer thường không phải nơi phù hợp. Một lỗi tạm thời có thể làm class không thể được initialize lại trong cùng class loader.

Hãy dùng một thành phần quản lý trạng thái có thể retry rõ ràng:

```java
public final class RemoteSettingsProvider {
    private volatile RemoteSettings current;

    public RemoteSettings get() {
        RemoteSettings result = current;
        if (result == null) {
            synchronized (this) {
                result = current;
                if (result == null) {
                    result = loadWithTimeoutAndRetryPolicy();
                    current = result;
                }
            }
        }
        return result;
    }

    private RemoteSettings loadWithTimeoutAndRetryPolicy() {
        // Cai dat load co timeout, retry va xu ly loi ro rang.
        return new RemoteSettings();
    }
}
```

Đây là khung minh họa cho một provider có chính sách retry; implementation thực tế cần quy định timeout, backoff, số lần thử, xử lý interrupt và cách làm mới cấu hình. Không nên giữ khóa trong khi thực hiện một lời gọi mạng kéo dài nếu có thể tránh.

## 11. Deadlock khi khởi tạo class

### 11.1. Một class initialize đồng thời không tự động là deadlock

Nếu nhiều thread cùng cần initialize một class, JVM chọn một thread thực hiện và các thread còn lại chờ. Đây là cơ chế đồng bộ bình thường. Deadlock chỉ xuất hiện khi có chu trình chờ: mỗi thread giữ một tài nguyên mà thread khác cần, đồng thời chờ tài nguyên do thread kia giữ.

Với class initialization, chu trình có thể xảy ra khi:

- Thread A đang initialize class `Alpha` và giữ initialization lock của `Alpha`.
- Thread B đang initialize class `Beta` và giữ initialization lock của `Beta`.
- Static initializer của `Alpha` cần gọi static method của `Beta`, nên A phải chờ `Beta` được initialize.
- Static initializer của `Beta` cần gọi static method của `Alpha`, nên B phải chờ `Alpha` được initialize.
- A chờ B và B chờ A; không thread nào hoàn tất initializer để giải phóng tình trạng chờ.

```mermaid
flowchart LR
    A[Thread A: initialize Alpha] -->|Can initialize Beta| B[Cho Beta]
    B -->|Dang duoc Thread B initialize| C[Thread B]
    C -->|Can initialize Alpha| D[Cho Alpha]
    D -->|Dang duoc Thread A initialize| A
```

Đây là deadlock giữa hai quá trình class initialization. Nó có thể làm một phần ứng dụng khởi động mãi không xong, dù CPU thấp và không có exception rõ ràng.

### 11.2. Ví dụ tái hiện deadlock chéo

Đoạn code sau cố ý tạo deadlock. Chạy nó trong một tiến trình thử nghiệm riêng, vì hai thread cuối cùng sẽ chờ nhau và `join()` không kết thúc.

```java
import java.util.concurrent.CountDownLatch;

public class ClassInitDeadlockDemo {
    private static final CountDownLatch ready = new CountDownLatch(2);
    private static final CountDownLatch go = new CountDownLatch(1);

    private static void meetBeforeCrossCall() {
        ready.countDown();
        try {
            go.await();
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new ExceptionInInitializerError(ex);
        }
    }

    static class Alpha {
        static {
            meetBeforeCrossCall();
            Beta.touch();
        }

        static void touch() {}
    }

    static class Beta {
        static {
            meetBeforeCrossCall();
            Alpha.touch();
        }

        static void touch() {}
    }

    public static void main(String[] args) throws InterruptedException {
        Thread a = new Thread(() -> Alpha.touch(), "init-alpha");
        Thread b = new Thread(() -> Beta.touch(), "init-beta");
        a.start();
        b.start();

        ready.await();
        go.countDown();

        a.join();
        b.join();
    }
}
```

Diễn biến:

1. Thread `init-alpha` bắt đầu initialize `Alpha`, vào static block và chờ latch `go`.
2. Thread `init-beta` bắt đầu initialize `Beta`, vào static block và cũng chờ `go`.
3. Thread main chỉ mở latch sau khi cả hai đã vào static initializer.
4. `init-alpha` gọi `Beta.touch()` trong khi `Beta` đang được thread kia initialize.
5. `init-beta` gọi `Alpha.touch()` trong khi `Alpha` đang được thread kia initialize.
6. Hai thread chờ initialization lock của class còn lại và deadlock.

`CountDownLatch` chỉ làm cho ví dụ tái hiện ổn định hơn. Trong ứng dụng thật, chu trình chờ thường hình thành do thứ tự khởi động, callback, static registry, logging, driver hoặc framework nạp plugin.

### 11.3. Đệ quy cùng thread khác với deadlock giữa hai thread

Nếu `Alpha` initializer gọi `Beta`, rồi `Beta` gọi lại `Alpha` trên cùng thread đang initialize `Alpha`, JVM nhận ra yêu cầu đệ quy của chính thread đó. Nó không chờ chính mình. Tuy nhiên, code trong `Beta` có thể quan sát field của `Alpha` ở trạng thái mặc định hoặc chưa hoàn chỉnh.

Deadlock chéo cần các thread khác nhau giữ các initialization lock khác nhau và chờ nhau theo chu trình. Phân biệt hai tình huống này giúp tránh chẩn đoán nhầm mọi phụ thuộc vòng giữa static initializer là deadlock.

## 12. Deadlock do static initializer và khóa ứng dụng

Không phải deadlock lúc khởi động nào cũng chỉ liên quan đến class initialization lock. Static initializer có thể lấy một khóa ứng dụng, gọi callback hoặc chờ một thread khác. Ví dụ:

```java
final class PluginRegistry {
    static final Object LOCK = new Object();

    static {
        synchronized (LOCK) {
            PluginLoader.loadAll();
        }
    }
}
```

Nếu `PluginLoader.loadAll()` gọi vào framework khác, framework đó có thể chờ một thread đang cần `PluginRegistry` hoặc một khóa khác. Khi có chu trình tài nguyên, ứng dụng có thể deadlock dù không có hai class initializer gọi trực tiếp lẫn nhau.

Các thao tác nguy hiểm trong static initializer gồm:

- Chờ `Thread.join()`, `Future.get()`, latch, semaphore hoặc condition mà thread được chờ có thể cần class đang initialize.
- Lấy khóa ứng dụng trong khi callback có thể lấy các khóa theo thứ tự ngược lại.
- Gọi code mở rộng, plugin hoặc callback do bên ngoài cung cấp.
- Khởi tạo logging, driver, dependency injection hoặc service registry có chuỗi phụ thuộc vòng.
- Thực hiện I/O mạng hoặc truy cập database kéo dài mà không có timeout.

Static initializer nên tập trung vào việc thiết lập trạng thái class đơn giản và xác định. Các công việc có thể block hoặc phụ thuộc môi trường nên chuyển sang bước startup/lifecycle tường minh, nơi ứng dụng có thể đặt timeout, log tiến độ và xử lý lỗi/retry.

## 13. Chẩn đoán deadlock trong lúc khởi động

### 13.1. Dấu hiệu từ ứng dụng

Một số dấu hiệu:

- Process vẫn sống nhưng health check hoặc readiness probe không chuyển sang trạng thái sẵn sàng.
- Startup log dừng ở cùng một class, plugin hoặc service registry.
- CPU thấp, nhưng thread khởi động ở trạng thái chờ.
- Nhiều thread có stack trace nằm trong `<clinit>`, `Class.forName`, class loader hoặc các lời gọi static method.
- Một nhóm thread chờ nhau trên monitor, condition hoặc class initialization lock.

CPU thấp không chứng minh ứng dụng bị deadlock; ứng dụng có thể đang chờ I/O hoặc một dependency ngoài. Cần kết hợp nhiều lần thread dump và log để xác định chu trình chờ.

### 13.2. Lấy thread dump

Với tiến trình đang chạy, có thể dùng:

```bash
jcmd <pid> Thread.print -l
```

Hoặc:

```bash
jstack -l <pid>
```

Tìm các thread có stack trace đi qua:

- `<clinit>`: static initializer của class.
- `Class.forName`, `ClassLoader.loadClass` hoặc framework class loader.
- `ClassLoader.defineClass` hoặc các đường nạp/định nghĩa class.
- `CountDownLatch.await`, `Future.get`, `Thread.join`, `LockSupport.park`.
- `synchronized` hoặc các method khóa trong thư viện.

Đối chiếu thread đang giữ khóa với thread đang chờ khóa đó. Nếu dump có phần `Found one Java-level deadlock`, hãy xem chu trình được JVM nhận diện. Một số initialization lock là chi tiết nội bộ của JVM nên cách thể hiện trong dump phụ thuộc phiên bản và implementation; không phải deadlock class initialization nào cũng được trình bày giống một Java monitor thông thường.

### 13.3. Lấy nhiều dump theo thời gian

Một dump chỉ cho biết trạng thái tại một thời điểm. Lấy hai hoặc ba dump cách nhau một khoảng ngắn có thể giúp xác nhận thread không tiến triển:

```bash
jcmd <pid> Thread.print -l > thread-1.txt
```

Sau đó lặp lại ở thời điểm tiếp theo và so sánh:

- Thread có giữ nguyên stack trace không?
- Thread có chuyển trạng thái không?
- Khóa hoặc tài nguyên đang chờ có thay đổi không?
- Các thread có tạo thành một chu trình chờ ổn định không?

Nếu thread đang chờ I/O, stack trace có thể giống nhau trong nhiều dump nhưng nguyên nhân không phải deadlock. Hãy kiểm tra socket timeout, trạng thái dependency và log bên ngoài trước khi kết luận.

### 13.4. Bật class initialization log

Với HotSpot trên JDK 9 trở lên, unified logging có thể ghi sự kiện khởi tạo class:

```bash
java -Xlog:class+init=trace -jar application.jar
```

Log này giúp thấy class nào bắt đầu hoặc hoàn tất initialization, tùy mức log và phiên bản JDK. Nếu lượng log quá lớn, hãy dùng mức thấp hơn hoặc lọc theo tag/đích ghi phù hợp. Có thể xem các tag và mức log JVM hỗ trợ bằng:

```bash
java -Xlog:help
```

Class loading log và class initialization log là hai thông tin khác nhau. `-Xlog:class+load=info` cho biết hoạt động nạp class; nó không thay thế log initialization khi cần xác định static initializer đã bắt đầu hay hoàn tất.

### 13.5. Java Flight Recorder

JFR có thể giúp liên kết thời điểm startup với hoạt động của thread và khóa. Tùy cấu hình recording, xem các event liên quan như:

- Java Monitor Enter và Java Monitor Wait.
- Thread Park và thread state sampling.
- Class Load và hoạt động runtime liên quan đến class.
- CPU load, execution sample và các event I/O nếu cấu hình có ghi.

JFR không phải lúc nào cũng có một event riêng mô tả đầy đủ từng bước class initialization. Hãy kết hợp recording với class initialization log và thread dump để dựng chuỗi sự kiện.

Có thể bắt đầu recording bằng `jcmd` trong môi trường hỗ trợ:

```bash
jcmd <pid> JFR.start name=startup-diagnosis settings=profile duration=90s filename=startup-diagnosis.jfr
```

Lệnh minh họa ghi recording 90 giây. Hãy xác nhận JDK và quyền attach của tiến trình; recording profile có overhead và file JFR có thể chứa thông tin vận hành cần được bảo vệ.

## 14. Quy trình xử lý deadlock khởi động

Khi ứng dụng treo trong startup, thực hiện theo thứ tự:

1. **Xác định điểm dừng:** ghi nhận log cuối cùng, thời gian startup, readiness probe và dependency đang được khởi tạo.
2. **Lấy thread dump:** tìm thread main/startup và các thread liên quan, xác định frame `<clinit>`, class loader, lock hoặc thao tác chờ.
3. **Lấy dump tiếp theo:** xác nhận thread có tiến triển hay không và khóa đang chờ có tạo chu trình hay chỉ là chờ tạm thời.
4. **Bật class initialization log:** tìm class bắt đầu initialize nhưng không hoàn tất, đồng thời đối chiếu thứ tự khởi tạo giữa các thread.
5. **Dựng đồ thị chờ:** ghi rõ thread nào đang initialize/giữ tài nguyên nào và đang chờ class, monitor hoặc thread nào.
6. **Tìm phụ thuộc vòng:** xem static initializer, callback, plugin, logging, DI container và service registry có gọi ngược vào nhau không.
7. **Sửa thiết kế:** loại bỏ gọi chéo trong static initializer, chuyển việc khởi tạo tài nguyên sang lifecycle tường minh, quy định thứ tự lock nhất quán hoặc dùng lazy holder khi phù hợp.
8. **Kiểm tra lại:** chạy startup với logging và timeout phù hợp, xác nhận readiness hoàn tất và không còn thread chờ kéo dài.

Không nên chỉ tăng timeout của health check để che startup deadlock. Timeout dài hơn có thể làm sự cố khó nhận biết và kéo dài thời gian phục hồi. Hãy loại bỏ chu trình chờ hoặc điểm block trước.

## 15. Nguyên tắc thiết kế khởi tạo an toàn

- Giữ static initializer ngắn, xác định và không phụ thuộc network/database.
- Tránh gọi callback, plugin hoặc code do bên ngoài cung cấp trong `<clinit>`.
- Tránh chờ thread khác trong static initializer nếu thread đó có thể cần class đang initialize.
- Tránh phụ thuộc vòng giữa static initializer của nhiều class.
- Nếu cần singleton lười, ưu tiên holder idiom; dùng DCL khi có lý do rõ ràng và field `volatile`.
- Nếu cần retry, reload hoặc shutdown, dùng component quản lý lifecycle thay vì static initializer.
- Không chia sẻ object mutable trước khi constructor và bước thiết lập trạng thái hoàn tất.
- Đặt timeout cho I/O và thao tác startup có thể block.
- Ghi log tiến độ theo từng bước khởi tạo quan trọng để dễ xác định startup bị dừng ở đâu.
- Kiểm thử cold start và khởi động đồng thời trong môi trường gần production.

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Class được load thì static initializer đã chạy | Loading và initialization là hai giai đoạn khác nhau |
| Đọc mọi static final field đều kích hoạt class initialization | Constant variable có thể được inline và không kích hoạt initialization |
| Mọi superinterface luôn được initialize cùng class | Quy tắc đặc biệt áp dụng cho superinterface khai báo default method |
| Nhiều thread cùng initialize một class sẽ chạy initializer song song | JVM đồng bộ; một thread thực hiện, thread khác chờ |
| Khởi tạo đệ quy cùng thread luôn deadlock | Cùng thread được JVM nhận biết; vấn đề có thể là đọc trạng thái chưa hoàn chỉnh |
| Holder idiom cần `volatile` | JVM class initialization đã cung cấp đồng bộ và safe publication |
| DCL không cần volatile | DCL cần `volatile` để bảo đảm visibility và ordering |
| Lazy holder tự retry khi constructor lỗi | Class initialization thất bại làm class erroneous; JVM không tự chạy lại initializer |
| Mọi startup hang đều là class initialization deadlock | Có thể là I/O, monitor deadlock, Future wait hoặc dependency ngoài |
| JFR luôn có event riêng cho từng class initializer | Cần kết hợp JFR với class-init log và thread dump; event tùy cấu hình |

## 17. Tự kiểm tra sau bài học

1. Phân biệt loading, linking và initialization. Vì sao class có thể đã load nhưng static initializer chưa chạy?
2. Những thao tác nào kích hoạt class initialization? Vì sao đọc một constant variable không nhất thiết kích hoạt?
3. Static field initializer và static block chạy theo thứ tự nào?
4. Vì sao holder idiom tạo singleton lười và thread-safe mà không cần `volatile`?
5. DCL cần những lần kiểm tra nào và vì sao field phải là `volatile`?
6. Nếu static initializer ném exception ở lần đầu, điều gì có thể xảy ra ở lần sử dụng class tiếp theo?
7. Mô tả chu trình deadlock khi Thread A initialize `Alpha`, Thread B initialize `Beta`, và mỗi initializer gọi static method của class còn lại.
8. Vì sao static initializer không nên chờ `Future.get()` hoặc gọi network không timeout?
9. Dùng `jcmd Thread.print -l` và `-Xlog:class+init=trace` để xác định class nào bắt đầu initialize nhưng không hoàn tất.
10. Khi nào nên dùng một lifecycle manager có retry thay vì static holder?

## Ghi nhớ

Class initialization diễn ra khi class được chủ động sử dụng và được JVM đồng bộ hóa an toàn giữa các thread. Điều này tạo nền tảng cho lazy holder và enum singleton; double-checked locking chỉ an toàn khi tham chiếu được khai báo `volatile`. Static initializer thất bại có thể làm class trở thành erroneous và không tự retry. Deadlock khởi động xuất hiện khi các thread giữ initialization lock hoặc tài nguyên khác rồi chờ nhau theo chu trình. Hãy giữ `<clinit>` ngắn, tránh gọi chéo và chờ tác vụ bên ngoài; khi startup bị treo, kết hợp thread dump, class initialization log và JFR để xác định chu trình chờ trước khi thay đổi thiết kế.
