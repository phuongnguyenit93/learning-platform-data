# Tránh để `this` thoát ra ngoài khi đối tượng chưa hoàn chỉnh

Khi một đối tượng Java đang được tạo, các trường của nó có thể vẫn mang giá trị mặc định như `null`, `0` hoặc `false`, hoặc các bước thiết lập bất biến của lớp chưa hoàn tất. Nếu constructor đưa tham chiếu `this` ra bên ngoài quá sớm, một đối tượng khác hoặc một luồng khác có thể truy cập đối tượng ở trạng thái dở dang. Lỗi này được gọi là *this escape*.

`this` escape thường xảy ra khi constructor đăng ký callback, đưa đối tượng vào registry dùng chung, khởi chạy thread, gửi tác vụ đến executor hoặc gọi một phương thức bên ngoài và truyền `this` làm đối số. Việc đối tượng đã được cấp phát bộ nhớ hay một số trường đã có giá trị không có nghĩa là quá trình khởi tạo đã hoàn tất.

Java 25 đã chuẩn hóa Flexible Constructor Bodies (JEP 513), cho phép thực hiện một số thao tác trước lời gọi `super(...)` hoặc `this(...)` nhưng vẫn giới hạn chặt việc truy cập đối tượng đang được tạo. Cơ chế này giúp kiểm tra tham số và chuẩn bị dữ liệu an toàn trước khi dựng lớp cha. Nó không tự động ngăn mọi trường hợp `this` escape xảy ra sau lời gọi constructor cha; lập trình viên vẫn phải kiểm soát thời điểm công bố đối tượng.

## 1. `this` escape là gì?

Trong một constructor, `this` tham chiếu đến đối tượng đang được khởi tạo. Tham chiếu này bị escape khi nó được đưa ra ngoài phạm vi khởi tạo hiện tại trước khi constructor hoàn tất. Từ thời điểm đó, mã bên ngoài có thể giữ tham chiếu và gọi phương thức trên đối tượng, kể cả khi constructor sau đó ném ngoại lệ.

Ví dụ đơn giản:

```java
final class Service {
    static Service current;

    private String name;
    private boolean ready;

    Service(String name) {
        current = this;       // Đưa this ra ngoài quá sớm.
        this.name = name;
        this.ready = true;
    }
}
```

Một luồng khác có thể đọc `Service.current` sau khi dòng gán đầu tiên chạy nhưng trước khi `name` và `ready` được thiết lập. Luồng đó có thể nhìn thấy `name == null` hoặc `ready == false` dù constructor vẫn đang chạy.

Khai báo `current` là `volatile` không sửa được thứ tự sai này. Một lần ghi tham chiếu vào trường `volatile` chỉ tạo quan hệ hiển thị cho các thao tác xảy ra trước lần ghi đó. Các phép gán `name` và `ready` ở sau lần ghi không được bảo đảm hiển thị cho luồng đọc tham chiếu. Cách đúng là hoàn tất việc khởi tạo trước, sau đó mới công bố tham chiếu bằng một cơ chế có bảo đảm an toàn luồng.

`this` escape cũng có thể xảy ra dù không gán trực tiếp vào biến static. Bất kỳ API bên ngoài nào giữ lại tham chiếu nhận được đều có thể khiến đối tượng thoát ra ngoài.

## 2. Những cách phổ biến làm `this` escape

### Đăng ký listener hoặc callback trong constructor

Đây là lỗi thường gặp trong hệ thống sự kiện, giao diện người dùng, observer và bộ xử lý thông báo:

```java
import java.util.Objects;

interface EventBus {
    void subscribe(Runnable callback);
}

final class Subscriber {
    private final String name;
    private String state;

    Subscriber(EventBus bus, String name) {
        bus.subscribe(this::onEvent); // Callback giữ tham chiếu đến this.
        this.name = Objects.requireNonNull(name);
        this.state = "READY";
    }

    private void onEvent() {
        System.out.println(name + ": " + state);
    }
}
```

Method reference `this::onEvent` giữ tham chiếu đến đối tượng hiện tại. Nếu `EventBus` phát sự kiện ngay trong lúc đăng ký hoặc một luồng khác phát sự kiện trước khi constructor kết thúc, `onEvent()` có thể đọc `name` hoặc `state` khi chúng vẫn chưa được thiết lập.

Ngay cả khi API hiện tại chỉ lưu callback và chưa gọi ngay, việc đăng ký vẫn làm đối tượng thoát ra ngoài. Một thay đổi triển khai sau này có thể khiến callback được gọi đồng thời với quá trình khởi tạo.

### Khởi chạy thread hoặc gửi tác vụ

```java
import java.util.Objects;
import java.util.concurrent.ExecutorService;

final class Worker {
    private final String taskName;
    private boolean initialized;

    Worker(ExecutorService executor, String taskName) {
        executor.execute(this::runTask); // Tác vụ có thể chạy ngay.
        this.taskName = Objects.requireNonNull(taskName);
        this.initialized = true;
    }

    private void runTask() {
        if (!initialized) {
            throw new IllegalStateException("Worker chưa sẵn sàng");
        }
        System.out.println("Đang chạy: " + taskName);
    }
}
```

`this::runTask` chuyển tham chiếu đến đối tượng cho executor. Thread pool có thể bắt đầu chạy tác vụ trước khi constructor hoàn tất, khiến phương thức đọc trạng thái chưa được khởi tạo. Tự tạo `new Thread(this::runTask).start()` trong constructor có cùng vấn đề.

### Đưa đối tượng vào registry hoặc cấu trúc dùng chung

Các lời gọi như `Registry.register(this)`, `Cache.put(key, this)` hoặc `Application.setCurrent(this)` đều có thể công bố đối tượng. Nếu API giữ tham chiếu hoặc cung cấp nó cho luồng khác, đối tượng đã thoát khỏi quá trình khởi tạo.

### Tạo inner class rồi đưa nó ra ngoài

Một inner class không static giữ tham chiếu ngầm định đến đối tượng bao quanh. Nếu constructor tạo inner class rồi gửi nó cho một thành phần bên ngoài, tham chiếu đến outer `this` cũng có thể thoát ra ngoài.

```java
import java.util.concurrent.ExecutorService;

final class Controller {
    private String state;

    Controller(ExecutorService executor) {
        executor.execute(new Runnable() {
            @Override
            public void run() {
                System.out.println(state);
            }
        });
        state = "READY";
    }
}
```

Anonymous inner class ở đây giữ tham chiếu đến `Controller.this`. Dùng lambda hoặc method reference cũng không làm vấn đề biến mất nếu callback vẫn được lưu hoặc chạy trước khi constructor kết thúc.

## 3. Hoàn tất constructor rồi mới đăng ký callback

Một cách rõ ràng là để constructor chỉ thiết lập trạng thái nội tại. Việc đăng ký callback được chuyển sang factory method, chạy sau khi biểu thức `new` đã trả về một đối tượng được khởi tạo hoàn chỉnh.

```java
import java.util.Objects;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.List;

final class EventBus {
    private final List<Runnable> listeners = new CopyOnWriteArrayList<>();

    void subscribe(Runnable listener) {
        listeners.add(Objects.requireNonNull(listener));
    }

    void publish() {
        for (Runnable listener : listeners) {
            listener.run();
        }
    }
}

final class Subscriber {
    private final String name;
    private final EventBus bus;
    private String state;

    private Subscriber(EventBus bus, String name) {
        this.bus = Objects.requireNonNull(bus);
        this.name = Objects.requireNonNull(name);
        this.state = "READY";
    }

    static Subscriber create(EventBus bus, String name) {
        Subscriber subscriber = new Subscriber(bus, name);
        bus.subscribe(subscriber::onEvent);
        return subscriber;
    }

    private void onEvent() {
        System.out.println(name + ": " + state);
    }
}
```

`new Subscriber(...)` hoàn tất trước khi `create()` gọi `bus.subscribe(...)`. Callback chỉ được đăng ký khi `name`, `bus` và `state` đã có giá trị. `CopyOnWriteArrayList` cũng cung cấp bảo đảm hiển thị giữa thao tác thêm listener và thao tác truy cập listener theo hợp đồng của API; nếu dùng một registry khác, cần kiểm tra cơ chế đồng bộ và công bố an toàn của nó.

Factory method đặc biệt hữu ích khi khởi tạo cần nhiều bước: tạo đối tượng, kiểm tra cấu hình, đăng ký listener, rồi trả kết quả cho bên gọi. Nếu đăng ký thất bại, factory có thể xử lý lỗi hoặc hủy tài nguyên trước khi trả về.

## 4. Dùng phương thức `start()` để tách khởi tạo và kích hoạt

Với worker, scheduler hoặc service cần bắt đầu xử lý bất đồng bộ, hãy tách hai giai đoạn: constructor thiết lập dữ liệu; `start()` mới gửi tác vụ đến executor.

```java
import java.util.Objects;
import java.util.concurrent.ExecutorService;

final class ReportWorker {
    private final ExecutorService executor;
    private final String reportName;

    ReportWorker(ExecutorService executor, String reportName) {
        this.executor = Objects.requireNonNull(executor);
        this.reportName = Objects.requireNonNull(reportName);
    }

    void start() {
        executor.execute(this::generateReport);
    }

    private void generateReport() {
        System.out.println("Đang tạo báo cáo: " + reportName);
    }
}

class Application {
    public static void main(String[] args) {
        ExecutorService executor = java.util.concurrent.Executors.newSingleThreadExecutor();
        try {
            ReportWorker worker = new ReportWorker(executor, "Doanh thu tháng");
            worker.start();
        } finally {
            executor.shutdown();
        }
    }
}
```

Ở đây `worker.start()` chỉ được gọi sau khi constructor trả về. `ExecutorService` quy định rằng các hành động của luồng trước khi gửi tác vụ xảy ra trước các hành động trong tác vụ đó. Vì vậy, trạng thái đã thiết lập trước `execute()` được hiển thị cho tác vụ. Trong ứng dụng thực tế, cần quản lý vòng đời executor phù hợp với toàn bộ ứng dụng; ví dụ trên chỉ minh họa thời điểm bắt đầu worker.

Không nên gọi `start()` từ constructor. Nếu phương thức khởi động được gọi tự động trước khi constructor kết thúc, việc tách tên phương thức không đem lại lợi ích.

## 5. Flexible Constructor Bodies: giới hạn truy cập đối tượng trước `super(...)`

Trong ngôn ngữ Java ổn định trước Java 25, lời gọi constructor tường minh `super(...)` hoặc `this(...)` phải đứng đầu constructor. Java 22, 23 và 24 lần lượt cung cấp các bản preview của Flexible Constructor Bodies; từ Java 25, tính năng này trở thành chính thức. Nó cho phép đặt một số câu lệnh trước lời gọi đó. Các câu lệnh trước lời gọi tạo thành *prologue*; các câu lệnh sau lời gọi tạo thành *epilogue*.

Phần prologue và các đối số của lời gọi constructor nằm trong *early construction context*. Trong vùng này, mã nguồn không được truy cập đối tượng đang được tạo: không được đọc trường instance, gọi instance method, dùng `this` để truyền đối tượng ra ngoài, hoặc truy cập thành viên `super`. Quy tắc này ngăn việc sử dụng đối tượng trước khi constructor của lớp cha chạy xong.

Ví dụ hợp lệ: kiểm tra tham số và chuẩn bị giá trị truyền cho lớp cha.

```java
import java.math.BigInteger;
import java.util.Objects;

public final class PositiveBigInteger extends BigInteger {
    public PositiveBigInteger(String value) {
        String normalized = Objects.requireNonNull(value).strip();
        if (normalized.isEmpty()) {
            throw new IllegalArgumentException("Giá trị không được để trống");
        }
        super(normalized);
    }
}
```

Các thao tác trên chỉ dùng tham số và biến cục bộ. Nếu dữ liệu không hợp lệ, constructor ném ngoại lệ trước khi constructor `BigInteger` được gọi.

Không hợp lệ nếu cố đưa `this` ra ngoài trong prologue:

```java
class Parent { }

interface Registry {
    void register(Object value);
}

class Child extends Parent {
    Child(Registry registry) {
        registry.register(this); // Lỗi biên dịch: early construction context không được dùng this.
        super();
    }
}
```

Có một ngoại lệ hẹp: prologue có thể gán trực tiếp cho trường instance được khai báo trong chính lớp đó nếu trường chưa có initializer. Không được đọc giá trị trường này trước `super(...)`.

```java
import java.util.Objects;

class Parent {
    Parent() {
        describe();
    }

    void describe() {
        System.out.println("Parent");
    }
}

final class Child extends Parent {
    private final String label;

    Child(String label) {
        this.label = Objects.requireNonNull(label); // Gán trường chưa có initializer.
        super();
    }

    @Override
    void describe() {
        System.out.println(label);
    }
}
```

Trong ví dụ, `Parent()` gọi phương thức `describe()` theo cơ chế dynamic dispatch. Nếu `Child` chỉ gán `label` sau `super()`, phiên bản override có thể nhìn thấy `null`. Java 25 cho phép gán trường `label` chưa có initializer trong prologue để tránh trường hợp cụ thể này.

Tuy vậy, gọi phương thức có thể override từ constructor vẫn là thiết kế dễ lỗi. Nếu kiểm soát được lớp cha, hãy tránh gọi phương thức override trong constructor; có thể dùng phương thức `private` hoặc `final`, hoặc chuyển thao tác đó sang bước khởi tạo sau. Gán trường trong prologue là giải pháp hữu ích khi cần tương thích với một lớp cha mà bạn không thể thay đổi, không phải lý do để chủ động gọi callback trên đối tượng đang xây dựng.

### Flexible Constructor Bodies không thay thế quy tắc chống `this` escape

Các giới hạn của early construction context chỉ bảo vệ giai đoạn trước lời gọi `super(...)` hoặc `this(...)`. Sau khi lời gọi đó hoàn tất, phần epilogue vẫn có thể truy cập `this`; vì thế, lập trình viên vẫn có thể vô tình đăng ký callback hoặc công bố đối tượng quá sớm.

Ví dụ sau vẫn có rủi ro dù sử dụng cú pháp constructor hợp lệ:

```java
import java.util.Objects;

interface EventBus {
    void subscribe(Runnable callback);
}

class Listener extends BaseListener {
    private String topic;

    Listener(EventBus bus, String topic) {
        super();
        bus.subscribe(this::onEvent); // Vẫn làm this escape.
        this.topic = Objects.requireNonNull(topic);
    }

    private void onEvent() {
        System.out.println(topic);
    }
}

class BaseListener {
    BaseListener() { }
}
```

Flexible Constructor Bodies không kiểm tra rằng constructor đã hoàn tất mọi invariant trước khi `this` được chuyển cho API bên ngoài. Hãy dùng factory method hoặc `start()` như các phần trước để kiểm soát thời điểm công bố.

## 6. Một rủi ro liên quan: gọi phương thức có thể override từ constructor

`this` không cần được gán vào registry thì đối tượng mới gặp rủi ro. Constructor của lớp cha có thể gọi một phương thức instance bị lớp con override. Java vẫn thực hiện dynamic dispatch đến phiên bản lớp con ngay cả khi các field initializer của lớp con chưa chạy.

```java
class Base {
    Base() {
        printState();
    }

    void printState() {
        System.out.println("Base");
    }
}

class Derived extends Base {
    private final int limit = 42;

    @Override
    void printState() {
        System.out.println(limit);
    }
}

class Demo {
    public static void main(String[] args) {
        new Derived();
    }
}
```

Khi `Base()` chạy, `Derived.limit` chưa được khởi tạo bởi field initializer, nên phương thức override có thể in `0`. Sau khi constructor hoàn tất, trường mới có giá trị `42`.

Flexible Constructor Bodies cho phép gán một trường chưa có initializer trước `super()` như ví dụ `Child` ở phần trên. Dù vậy, cách thiết kế an toàn hơn vẫn là không gọi phương thức có thể override từ constructor. Phương thức override có thể truy cập nhiều trường khác chưa được thiết lập, gọi callback hoặc đưa tham chiếu ra ngoài.

## 7. Checklist khi viết constructor

- Chỉ xác thực tham số và tính toán dữ liệu từ tham số trước `super(...)` hoặc `this(...)`.
- Không truyền `this` cho registry, listener, callback, executor hoặc đối tượng bên ngoài trong constructor.
- Không khởi chạy thread hoặc gửi tác vụ có thể truy cập đối tượng trước khi constructor kết thúc.
- Không gọi phương thức có thể override từ constructor.
- Hoàn tất các trường và invariant trước khi đăng ký listener hoặc công bố đối tượng.
- Nếu cần kích hoạt bất đồng bộ, cung cấp `start()` hoặc factory method để thực hiện sau khi tạo đối tượng.
- Sau khi hoàn tất constructor, dùng cơ chế công bố an toàn phù hợp như `volatile`, `synchronized`, concurrent collection hoặc `ExecutorService`; cơ chế này phải bao quanh chính thao tác công bố sau khởi tạo.
- Không dựa vào `final` field để hợp thức hóa việc công bố đối tượng trước khi constructor hoàn tất.

## 8. Trạng thái tính năng theo phiên bản Java

Flexible Constructor Bodies đã trải qua các mốc sau:

| Phiên bản | JEP | Trạng thái |
| --- | --- | --- |
| Java 22 | JEP 447 | Preview lần đầu, tên ban đầu là *Statements before super(...)* |
| Java 23 | JEP 482 | Preview lần thứ hai, đổi tên thành *Flexible Constructor Bodies* |
| Java 24 | JEP 492 | Preview lần thứ ba |
| Java 25 | JEP 513 | Chính thức, không còn yêu cầu bật preview |
| Java 26 | — | Tiếp tục được hỗ trợ như tính năng ổn định |

Trên JDK 25 trở lên, có thể dùng Flexible Constructor Bodies mà không cần `--enable-preview`. Nếu dự án vẫn biên dịch với mức ngôn ngữ thấp hơn Java 25, cú pháp này không được bật chỉ vì máy phát triển cài JDK mới; cần đặt source/release level phù hợp với tính năng mà dự án được phép sử dụng.

## Tài liệu tham khảo

- [JEP 513: Flexible Constructor Bodies](https://openjdk.org/jeps/513) — phiên bản chính thức của tính năng trong Java 25.
- [Oracle Java 26 Language Guide: Flexible Constructor Bodies](https://docs.oracle.com/en/java/javase/26/language/flexible-constructor-bodies.html) — prologue, epilogue, early construction context và ví dụ gán trường trước `super(...)`.
- [Java Language Specification 26, §8.8 — Constructor Declarations](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-8.html#jls-8.8) — quy tắc constructor và early construction context.
- [Java Language Specification 26, §12.5 — Creation of New Class Instances](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-12.html#jls-12.5) — thứ tự thực thi constructor, initializer và dynamic dispatch khi tạo đối tượng.
- [CopyOnWriteArrayList (Java SE 26 API)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CopyOnWriteArrayList.html) — bảo đảm happens-before khi đưa listener vào collection và luồng khác truy cập listener.
- [ExecutorService (Java SE 26 API)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ExecutorService.html) — bảo đảm happens-before giữa các thao tác trước khi submit tác vụ và thao tác trong tác vụ.
- [SEI CERT Oracle Coding Standard for Java, TSM01-J](https://cmu-sei.github.io/secure-coding-standards/sei-cert-oracle-coding-standard-for-java/rules/thread-safety-miscellaneous-tsm/tsm01-j/) — các dạng `this` escape và ảnh hưởng đến an toàn luồng, trạng thái khởi tạo.
- [Oracle Java 25: Java Language Changes by Release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html) — xác nhận Flexible Constructor Bodies trở thành tính năng chính thức trong Java 25.
