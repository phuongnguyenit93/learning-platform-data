# Khởi tạo giá trị mặc định và bảo đảm quan sát dữ liệu

Khi Java tạo một object hoặc array, các field và phần tử nhận giá trị mặc định trước khi chương trình sử dụng chúng. Quy tắc này bảo đảm chương trình không đọc một field instance chưa được gán như thể nó chứa dữ liệu ngẫu nhiên. Nhưng việc có giá trị mặc định không đồng nghĩa mọi thay đổi sau đó đều tự động được thread khác nhìn thấy.

Để hiểu cấp phát bộ nhớ đúng cách, cần phân biệt hai bảo đảm:

- **Default initialization:** field và array component nhận giá trị mặc định theo kiểu dữ liệu trước khi được sử dụng.
- **Visibility / safe publication:** khi một thread khởi tạo object rồi chia sẻ reference cho thread khác, cần có quan hệ đồng bộ phù hợp để thread nhận quan sát được trạng thái đã khởi tạo.

Đặc tả Java Memory Model (JMM) định nghĩa cách các thao tác đọc/ghi được quan sát giữa các thread. JVM có thể tối ưu cách cấp phát và lưu dữ liệu, nhưng phải giữ nguyên các bảo đảm ngữ nghĩa này. Bài học thuộc chương **Cấp phát bộ nhớ** của module RUNTIME_JVM_RUNTIME, tập trung vào thứ tự khởi tạo, giá trị mặc định, happens-before và cách công bố object an toàn.

Sau bài học, bạn có thể:

- Liệt kê giá trị mặc định của field và array theo từng kiểu dữ liệu.
- Phân biệt field được khởi tạo mặc định với local variable phải definite assignment.
- Mô tả thứ tự cấp phát object, gọi constructor, chạy field initializer và static initializer.
- Giải thích vì sao default initialization không thay thế safe publication.
- Nhận diện data race và vấn đề visibility khi chia sẻ object giữa nhiều thread.
- Chọn `volatile`, `synchronized`, class initialization, `Thread.start()` hoặc concurrent utilities để công bố dữ liệu.
- Giải thích bảo đảm đặc biệt của `final` fields và nguy cơ `this` escape trong constructor.

## 1. Giá trị mặc định của field và array

Java quy định giá trị mặc định theo kiểu dữ liệu. Các giá trị này áp dụng cho instance fields, static fields và các phần tử của array.

| Kiểu | Giá trị mặc định |
|---|---|
| `boolean` | `false` |
| `byte` | `0` |
| `short` | `0` |
| `int` | `0` |
| `long` | `0L` |
| `char` | `\u0000` (ký tự null, giá trị số 0) |
| `float` | `0.0f` |
| `double` | `0.0d` |
| Kiểu tham chiếu, gồm class, interface và array reference | `null` |

Ví dụ:

```java
class Defaults {
    boolean enabled;
    int count;
    long total;
    char marker;
    String name;
    Object payload;
}

Defaults value = new Defaults();

System.out.println(value.enabled); // false
System.out.println(value.count);   // 0
System.out.println(value.total);   // 0
System.out.println(value.marker == '\u0000'); // true
System.out.println(value.name);    // null
System.out.println(value.payload); // null
```

Array component cũng nhận giá trị mặc định:

```java
int[] numbers = new int[3];
String[] names = new String[2];

System.out.println(numbers[0]); // 0
System.out.println(names[0]);   // null
```

Không cần viết vòng lặp để gán `0` hoặc `null` cho từng phần tử mới tạo. Quy tắc mặc định đã bảo đảm trạng thái ban đầu đó.

### 1.1. Giá trị mặc định không phải giá trị khởi tạo theo nghiệp vụ

Giá trị mặc định chỉ là trạng thái ban đầu theo kiểu dữ liệu. Nó không nhất thiết là trạng thái hợp lệ của ứng dụng.

Ví dụ, `balance = 0` có thể hợp lệ với một tài khoản mới, nhưng `port = 0`, `customerId = 0` hoặc `config = null` có thể biểu thị cấu hình chưa hoàn chỉnh. Nếu một field bắt buộc phải có giá trị, hãy khởi tạo rõ ràng hoặc kiểm tra bất biến trong constructor.

```java
class ServerConfig {
    private final int port;

    ServerConfig(int port) {
        if (port < 1 || port > 65535) {
            throw new IllegalArgumentException("Invalid port: " + port);
        }
        this.port = port;
    }
}
```

Ở đây, `port` không thể bị để lại ở giá trị mặc định `0` trong một object được tạo thành công thông qua constructor này.

### 1.2. JVM bảo đảm giá trị, không bắt buộc một thao tác ghi vật lý cụ thể

Khi mô tả cấp phát, ta thường nói JVM “zero memory” trước khi dùng object. Đây là cách hình dung hữu ích về hiệu quả quan sát: field phải có giá trị mặc định. JVMS/JLS quy định kết quả mà chương trình được phép quan sát, không bắt buộc mọi implementation phải thực hiện một lần ghi số 0 vật lý cho từng ô nhớ trong mọi tình huống.

JVM có thể tái sử dụng vùng nhớ đã được làm sạch, dùng TLAB, loại bỏ allocation hoặc tối ưu giá trị nếu vẫn bảo đảm ngữ nghĩa Java. Vì vậy, hãy diễn đạt chính xác là **field có giá trị mặc định theo quy tắc Java**, thay vì khẳng định mọi lần cấp phát đều phải gọi một thao tác memset cụ thể.

## 2. Field và local variable có quy tắc khác nhau

Field của object/class và array component được khởi tạo mặc định. Local variable trong phương thức thì không.

```java
class Example {
    int field; // mặc định là 0

    void run() {
        int local;
        // System.out.println(local); // lỗi biên dịch
        System.out.println(field);   // hợp lệ, in 0 nếu chưa gán
    }
}
```

Compiler kiểm tra **definite assignment**: trước mỗi lần đọc local variable, compiler phải chứng minh biến đã được gán trên mọi đường đi có thể đến lệnh đọc đó.

```java
int result;

if (condition) {
    result = 10;
} else {
    result = 20;
}

System.out.println(result); // hợp lệ: cả hai nhánh đều gán
```

Trường hợp sau không hợp lệ:

```java
int result;

if (condition) {
    result = 10;
}

System.out.println(result); // lỗi: condition có thể false
```

Definite assignment là kiểm tra tĩnh của ngôn ngữ/compiler. Nó không phải cơ chế đồng bộ giữa thread và không thay thế JMM.

## 3. Thứ tự khởi tạo một instance

Khi tạo object, Java bảo đảm các instance fields có giá trị mặc định trước khi constructor body của object chạy. Sau đó, các constructor và initializer thực thi theo thứ tự kế thừa.

Với một class đơn giản, có thể hình dung:

1. JVM cấp phát vùng lưu trữ cho instance theo cách implementation.
2. Tất cả instance fields của object nhận giá trị mặc định.
3. Constructor của superclass được thực hiện; trong quá trình đó, field initializer và instance initializer của superclass chạy theo thứ tự quy định.
4. Khi superclass constructor hoàn tất, field initializer và instance initializer của subclass chạy theo thứ tự văn bản trong class.
5. Phần thân constructor của subclass tiếp tục thực thi.

Với chuỗi kế thừa nhiều cấp, quá trình đi từ superclass cao nhất xuống subclass. Việc gọi constructor qua `this(...)` tạo chuỗi constructor trong cùng class; các initializer instance của class đó chỉ chạy một lần trong đường constructor cuối cùng gọi `super(...)`.

Ví dụ:

```java
class Base {
    Base() {
        System.out.println("Base constructor");
    }
}

class Child extends Base {
    int value = 42;

    {
        System.out.println("Child initializer: " + value);
    }

    Child() {
        System.out.println("Child constructor: " + value);
    }
}
```

Kết quả:

```text
Base constructor
Child initializer: 42
Child constructor: 42
```

Giá trị mặc định của `value` là `0` trước khi các initializer của `Child` chạy. Field initializer `value = 42` được thực thi sau khi constructor của `Base` hoàn tất và trước thân constructor `Child`.

### 3.1. Gọi phương thức override từ constructor superclass

Một lỗi thiết kế phổ biến là constructor superclass gọi một phương thức có thể bị subclass override. Khi phương thức override chạy, field initializer của subclass chưa chắc đã được thực thi.

```java
class Base {
    Base() {
        printState();
    }

    void printState() {
        System.out.println("Base");
    }
}

class Child extends Base {
    int value = 42;

    @Override
    void printState() {
        System.out.println(value);
    }
}

new Child();
```

Lời gọi trong `Base()` dispatch đến `Child.printState()`, nhưng lúc đó `Child.value` vẫn mang giá trị mặc định `0`. Field initializer `= 42` của `Child` chưa chạy.

Tránh gọi phương thức có thể override từ constructor. Nếu cần logic khởi tạo phức tạp, dùng factory hoặc phương thức khởi tạo tường minh sau khi object đã được dựng hoàn chỉnh.

## 4. Thứ tự khởi tạo static fields và class

Static fields cũng nhận giá trị mặc định trước khi static initializer chạy. Quá trình class initialization sau đó thực thi các static field initializer và static initializer block theo thứ tự văn bản.

```java
class RuntimeSettings {
    static int retries = 3;
    static String mode;

    static {
        mode = "production";
    }
}
```

Ở mức khái niệm:

1. Trong giai đoạn preparation của linking, static fields nhận giá trị mặc định (`retries = 0`, `mode = null`). Một static field có `ConstantValue` trong class file, thường là compile-time constant variable, được gán giá trị hằng theo quy tắc preparation.
2. Khi class được initialize, các static field initializer và static initializer block còn lại chạy theo thứ tự văn bản.
3. Sau khi initialization hoàn tất thành công, các lần active use tiếp theo quan sát được trạng thái đã khởi tạo theo quy tắc JMM.

Class initialization được đồng bộ bởi JVM. Một thread thực hiện initialization; các thread khác cần sử dụng class sẽ chờ quá trình đó hoàn tất theo quy tắc. Việc class initialization hoàn tất thành công tạo ra một quan hệ happens-before đối với các thao tác sử dụng class sau đó.

### 4.1. Active use có thể kích hoạt initialization

Các tình huống thường kích hoạt class initialization gồm:

- Tạo instance bằng `new`.
- Gọi static method của class.
- Đọc hoặc ghi static field không phải constant variable theo quy tắc active use.
- Một số thao tác reflection hoặc API yêu cầu initialize class.

Chỉ tham chiếu một class để lấy metadata không nhất thiết chạy static initializer. Ví dụ, `Class.forName(name, false, loader)` yêu cầu nạp class mà chưa initialize.

Một `static final` primitive hoặc `String` là compile-time constant variable có thể được compiler inline vào class sử dụng. Việc đọc giá trị đã inline không nhất thiết kích hoạt initialization của class khai báo constant đó. Vì thế, đừng dùng việc đọc constant để kiểm tra thời điểm static initializer chạy.

### 4.2. Static initialization và lỗi

Nếu static initializer ném exception không phải `Error`, lần initialize đầu tiên thường biểu hiện qua `ExceptionInInitializerError`. JVM ghi nhận class initialization thất bại; các lần active use sau có thể nhận `NoClassDefFoundError` với thông báo `Could not initialize class ...`.

Điều này có nghĩa static initializer nên đơn giản và có thể dự đoán. Tránh đặt các thao tác phụ thuộc môi trường như mở kết nối mạng, đọc secret hoặc thực hiện I/O phức tạp trong static block nếu có thể. Hãy chuyển chúng sang bước khởi tạo ứng dụng có xử lý lỗi rõ ràng.

## 5. Default initialization có bảo đảm gì trong JMM?

JMM quy định default initialization của một object xảy ra trước hành động đầu tiên của mọi thread; trong thuật ngữ JMM, default initialization synchronizes-with first action in every thread. Có thể hiểu rằng các giá trị mặc định của field/array không bị một thread khác nhìn thành dữ liệu rác chưa từng được khởi tạo.

Nhưng bảo đảm đó chỉ liên quan đến **default initialization**. Nó không tự động công bố những giá trị được constructor hoặc các phép gán sau đó ghi vào object cho mọi thread.

Ví dụ:

```java
class Settings {
    int port;
    String host;

    Settings() {
        port = 8080;
        host = "api.internal";
    }
}
```

Khi object được cấp phát, `port` ban đầu là `0`, `host` ban đầu là `null`. Constructor ghi `8080` và `"api.internal"`. Nếu một thread khác nhận reference qua một biến chia sẻ không có đồng bộ phù hợp, JMM không bảo đảm thread đó sẽ nhìn thấy mọi constructor writes theo thứ tự mong muốn.

Phân biệt:

| Bảo đảm | Điều được bảo đảm |
|---|---|
| Default initialization | Field/array component bắt đầu với giá trị mặc định theo kiểu. |
| Safe publication | Thread nhận object có quan hệ happens-before phù hợp với các thao tác khởi tạo cần công bố. |
| Thread safety sau publication | Các thao tác thay đổi tiếp theo được phối hợp để tránh data race hoặc trạng thái không nhất quán. |

Ba vấn đề này liên quan nhưng không thể thay thế lẫn nhau.

## 6. Data race và lỗi visibility

Một data race xảy ra khi hai thread truy cập cùng một biến, có ít nhất một thao tác ghi, các thao tác không được sắp thứ tự bởi happens-before và không được bảo vệ bằng cơ chế đồng bộ thích hợp theo JMM.

Ví dụ công bố không an toàn:

```java
class Config {
    int port;
    String host;

    Config() {
        port = 8080;
        host = "api.internal";
    }
}

class UnsafePublication {
    static Config shared;

    static void publish() {
        shared = new Config();
    }

    static void read() {
        Config current = shared;
        if (current != null) {
            System.out.println(current.port + " " + current.host);
        }
    }
}
```

Nếu `publish()` và `read()` chạy ở hai thread mà không có synchronization, có data race trên `shared`. Thread đọc có thể không thấy reference mới; và nếu thấy reference, các field thường có thể chưa được quan sát theo trạng thái mà lập trình viên kỳ vọng. Không có bảo đảm rằng kết quả luôn là `8080 api.internal`.

Điểm quan trọng:

- Đọc/ghi reference hoặc một số kiểu primitive có thể atomic theo quy tắc Java, nhưng atomicity không đồng nghĩa visibility.
- Một thao tác ghi có thể không được thread khác quan sát đúng thời điểm nếu thiếu happens-before.
- Compiler và CPU có thể sắp xếp lại thao tác trong giới hạn JMM cho phép.
- Việc chương trình chạy đúng trong một lần thử không chứng minh nó không có data race.

## 7. Happens-before: nền tảng của safe publication

Happens-before là quan hệ thứ tự trong JMM. Nếu thao tác A happens-before thao tác B, các hiệu ứng của A được bảo đảm có thể quan sát theo quy tắc bộ nhớ tại B.

Một số quan hệ quan trọng:

| Cơ chế | Quan hệ happens-before |
|---|---|
| `volatile` | Ghi vào một volatile field happens-before lần đọc tiếp theo của cùng field trong thứ tự đồng bộ tương ứng. |
| `synchronized` | Unlock monitor happens-before lần lock tiếp theo trên cùng monitor. |
| `Thread.start()` | Các thao tác trước khi gọi `start()` happens-before các thao tác trong thread mới. |
| `Thread.join()` | Các thao tác trong thread happens-before thread khác hoàn tất `join()` thành công trên thread đó. |
| Class initialization | Hoàn tất initialization của class happens-before các lần active use tiếp theo theo quy tắc JLS. |
| Concurrent utilities | Các API như `BlockingQueue`, `ConcurrentHashMap`, `Future` có memory consistency effects được tài liệu hóa. |

Hình dung:

```mermaid
flowchart LR
    subgraph Writer[Thread ghi]
        A[Khởi tạo object]
        B[Đặt các field]
        C[Ghi reference vào volatile]
        A --> B --> C
    end
    subgraph Reader[Thread đọc]
        D[Đọc cùng volatile]
        E[Đọc các field của object]
        D --> E
    end
    C -. happens-before .-> D
```

Khi thread ghi thực hiện volatile write và thread đọc sau đó đọc cùng volatile field, các thao tác trước write được công bố đến các thao tác sau read. Đó là lý do volatile reference có thể dùng để safe publication.

## 8. Các cách công bố object an toàn

Không có một cơ chế duy nhất phù hợp cho mọi tình huống. Chọn cách đồng bộ dựa trên vòng đời object và cách các thread trao đổi dữ liệu.

### 8.1. Dùng `volatile` reference

```java
class Config {
    final int port;
    final String host;

    Config(int port, String host) {
        this.port = port;
        this.host = host;
    }
}

class VolatilePublication {
    private static volatile Config shared;

    static void publish() {
        shared = new Config(8080, "api.internal");
    }

    static Config read() {
        return shared;
    }
}
```

Thread ghi hoàn thành việc tạo `Config` trước khi ghi reference vào volatile field. Thread đọc reference từ cùng volatile field sẽ quan sát các thao tác khởi tạo trước đó.

`volatile` phù hợp cho việc công bố/thay thế một reference hoặc trạng thái đơn giản. Nó không làm cho mọi thao tác trên object mutable trở thành thread-safe. Nếu sau khi công bố, nhiều thread cùng sửa `Config` hoặc các object con của nó, vẫn cần synchronization, immutability hoặc cấu trúc dữ liệu đồng thời.

### 8.2. Dùng `synchronized`

```java
class SynchronizedPublication {
    private static Config shared;

    static synchronized void publish(Config value) {
        shared = value;
    }

    static synchronized Config read() {
        return shared;
    }
}
```

Cả writer và reader dùng cùng monitor của class. Unlock sau khi ghi happens-before lần lock tiếp theo của reader trên cùng monitor.

Nếu dùng instance synchronized method hoặc block, hãy chắc chắn cả hai phía thực sự khóa cùng một object monitor. Khóa hai object khác nhau không tạo quan hệ happens-before mong muốn.

### 8.3. Công bố qua static initialization

Class initialization được JVM đồng bộ. Một holder idiom phổ biến:

```java
class ServiceRegistry {
    private ServiceRegistry() {}

    private static class Holder {
        static final ServiceRegistry INSTANCE = new ServiceRegistry();
    }

    static ServiceRegistry instance() {
        return Holder.INSTANCE;
    }
}
```

`Holder` chỉ được initialize khi `instance()` truy cập `Holder.INSTANCE` lần đầu. JVM bảo đảm quá trình initialization hoàn tất trước khi các thread tiếp tục active use class; vì vậy instance được công bố an toàn mà không cần tự viết khóa cho lần khởi tạo này.

### 8.4. Công bố qua `Thread.start()`

Các thao tác thực hiện trước `Thread.start()` happens-before các thao tác trong thread mới.

```java
Config config = new Config(8080, "api.internal");

Thread worker = new Thread(() -> {
    System.out.println(config.port + " " + config.host);
});

worker.start();
```

Nếu object được khởi tạo hoàn chỉnh trước khi gọi `start()` và reference được truyền cho thread mới, thread đó có thể quan sát các thao tác khởi tạo trước `start()` theo quan hệ happens-before.

### 8.5. Công bố qua concurrent utilities

Các cấu trúc trong `java.util.concurrent` định nghĩa memory consistency effects. Ví dụ, các thao tác trước khi đưa object vào một `BlockingQueue` happens-before thao tác lấy/nhận object đó ở thread khác theo hợp đồng của API.

```java
BlockingQueue<Config> queue = new LinkedBlockingQueue<>();

// Writer thread
queue.put(new Config(8080, "api.internal"));

// Reader thread
Config config = queue.take();
System.out.println(config.port);
```

Tương tự, executor, `Future`, concurrent collections và các API đồng bộ khác có quy tắc công bố riêng được tài liệu hóa. Hãy dựa vào hợp đồng memory consistency của API, không tự suy luận rằng mọi collection đều thread-safe.

## 9. `final` fields và object được xây dựng đúng cách

JMM dành cho `final` fields một số bảo đảm đặc biệt. Nếu constructor hoàn tất mà `this` không thoát ra ngoài trong quá trình xây dựng, thread khác khi quan sát object có thể dựa vào bảo đảm initialization safety của final fields.

```java
final class ImmutableConfig {
    private final int port;
    private final String host;

    ImmutableConfig(int port, String host) {
        this.port = port;
        this.host = host;
    }

    int port() {
        return port;
    }

    String host() {
        return host;
    }
}
```

Các final fields được gán trong constructor và object không bị `this` escape. Đây là nền tảng tốt cho immutable object.

Tuy nhiên:

- `final` không thay thế mọi quy tắc safe publication cho các field không-final.
- `final` reference không làm object được trỏ đến trở nên bất biến.
- Các mutation xảy ra sau constructor vẫn cần đồng bộ nếu được chia sẻ giữa nhiều thread.
- Bảo đảm đặc biệt của final fields không cứu được object nếu constructor để `this` thoát ra ngoài trước khi hoàn tất.

Ví dụ final reference nhưng object mutable:

```java
final class Registry {
    final Map<String, String> values = new HashMap<>();
}
```

Reference `values` không thể được gán lại sau constructor, nhưng nội dung `HashMap` vẫn có thể bị thay đổi. Nhiều thread cùng sửa map mà không đồng bộ vẫn có thể gây data race.

## 10. Tránh `this` escape trong constructor

`this` escape xảy ra khi reference của object được đưa ra bên ngoài trước khi constructor hoàn tất. Thread khác hoặc callback có thể truy cập object trong lúc field initializer và constructor body chưa chạy xong.

Ví dụ nguy hiểm:

```java
class Listener {
    Listener(EventBus bus) {
        bus.register(this);
        // Constructor vẫn còn việc phải làm.
    }

    void onEvent(Event event) {
        // Có thể được gọi trước khi object được xây dựng hoàn chỉnh.
    }
}
```

Nếu `EventBus` phát event ngay sau khi đăng ký, callback có thể gọi method trên object đang khởi tạo. Tương tự, việc khởi chạy thread bằng `new Thread(this::run).start()` trong constructor có thể làm object thoát ra trước khi constructor kết thúc.

Các dạng `this` escape thường gặp:

- Đăng ký listener/callback bằng `this` trong constructor.
- Đưa `this` vào static field hoặc cache toàn cục.
- Khởi chạy thread/task tham chiếu đến `this` trước khi hoàn tất constructor.
- Gọi method có thể override từ constructor superclass.
- Truyền `this` vào code bên ngoài mà không kiểm soát khi callback có thể chạy.

Cách xử lý:

1. Giữ constructor tập trung vào việc thiết lập trạng thái nội bộ.
2. Hoàn tất constructor trước khi đăng ký listener hoặc đưa object vào registry.
3. Dùng factory method để tạo object xong rồi mới publish/subscribe.
4. Ưu tiên immutable object với final fields.
5. Không gọi method có thể override trong constructor nếu method có thể quan sát trạng thái subclass.

Ví dụ an toàn hơn:

```java
Listener listener = new Listener();
bus.register(listener); // Sau khi constructor hoàn tất
```

## 11. Safe publication không làm mọi mutation về sau tự an toàn

Giả sử object được công bố qua volatile reference. Thread nhận object sẽ thấy các field được ghi trước volatile write. Nhưng nếu sau đó writer sửa field thường trong khi reader đọc đồng thời, vẫn có thể có data race.

```java
class MutableConfig {
    int timeout;
}

static volatile MutableConfig shared;

// Writer 1
shared = new MutableConfig();

// Writer 2 sau đó
shared.timeout = 30;

// Reader khác
int timeout = shared.timeout;
```

Volatile trên reference `shared` không biến `timeout` thành volatile. Việc ghi `timeout` sau khi công bố cần cơ chế đồng bộ riêng nếu có truy cập đồng thời.

Các lựa chọn:

- Dùng immutable object và thay toàn bộ reference bằng volatile khi cần cập nhật.
- Dùng `volatile` cho field đơn lẻ nếu semantics phù hợp.
- Bảo vệ các thao tác đọc/ghi bằng cùng monitor.
- Dùng `AtomicInteger`, `AtomicReference` hoặc concurrent collection khi phù hợp.
- Dùng message passing qua queue/executor để thread không cùng sửa một state mutable.

## 12. Quan sát và kiểm chứng visibility

Lỗi visibility thường khó tái hiện. Một test chạy vài nghìn lần không chứng minh chương trình đúng theo JMM; CPU, JIT, OS và tải có thể khiến lỗi không xuất hiện trong lần chạy đó.

### 12.1. Dùng stress test có kiểm soát

Có thể viết test chạy nhiều vòng với writer/reader để tìm biểu hiện bất thường. Nhưng cần nhớ:

- Kết quả không xuất hiện không có nghĩa data race không tồn tại.
- Bật/tắt JIT hoặc đổi CPU không phải cách sửa đúng.
- `Thread.sleep()` không tạo happens-before.
- Gọi `System.gc()` không tạo quan hệ visibility giữa hai thread.
- `println()` có thể ảnh hưởng timing và che giấu race; không dùng log làm synchronization.

### 12.2. Dùng jcstress

OpenJDK jcstress là harness dành cho kiểm thử concurrency/JMM. Nó chạy nhiều biến thể thực thi để tìm các kết quả quan sát được có hợp lệ theo memory model hay không.

Một test jcstress có thể mô tả writer công bố object và reader đọc field. Các kết quả được phân loại theo trạng thái mong đợi, trạng thái chấp nhận được và trạng thái bị cấm. Công cụ này hữu ích khi kiểm tra thư viện concurrency hoặc code có yêu cầu memory ordering chính xác.

### 12.3. Vai trò của thread dump, JFR và debugger

- **Thread dump** cho biết stack và trạng thái thread tại thời điểm chụp; nó không chứng minh một lần ghi đã được thread khác nhìn thấy.
- **JFR** có thể cho thấy thread scheduling, lock contention, park và các sự kiện runtime; nó không thay thế chứng minh JMM.
- **Debugger** có thể làm thay đổi timing và tối ưu hóa; giá trị local có thể không hiển thị chính xác khi JIT đã tối ưu.
- **GC log/heap dump** hỗ trợ điều tra vòng đời và reachability, nhưng không tự giải thích visibility của field giữa hai thread.

Khi nghi ngờ lỗi visibility, hãy đọc code để tìm quan hệ happens-before trước, sau đó dùng công cụ phù hợp để hỗ trợ tái hiện và quan sát.

## 13. Bài thực hành: công bố object cho thread khác

Mục tiêu là phân biệt default initialization, constructor writes và safe publication.

### Bước 1: Tạo object có field mặc định

```java
class Sample {
    int number;
    boolean ready;
    String label;
}

Sample sample = new Sample();
System.out.println(sample.number); // 0
System.out.println(sample.ready);  // false
System.out.println(sample.label);  // null
```

Ghi lại giá trị mặc định. Thử tạo `int[]` và `String[]` để xác nhận array component cũng được khởi tạo.

### Bước 2: Kiểm tra local variable

Khai báo một local `int value;` rồi đọc trước khi gán. Quan sát lỗi biên dịch. Gán giá trị trên mọi nhánh điều khiển rồi biên dịch lại.

### Bước 3: Công bố qua volatile

```java
class PublishedState {
    final int id;
    int amount;

    PublishedState(int id, int amount) {
        this.id = id;
        this.amount = amount;
    }
}

public class PublicationDemo {
    private static volatile PublishedState shared;

    public static void main(String[] args) throws InterruptedException {
        Thread writer = new Thread(() -> {
            shared = new PublishedState(7, 100);
        });

        Thread reader = new Thread(() -> {
            PublishedState current;
            while ((current = shared) == null) {
                Thread.onSpinWait();
            }
            System.out.println(current.id + " " + current.amount);
        });

        reader.start();
        writer.start();
        writer.join();
        reader.join();
    }
}
```

Volatile write/read tạo quan hệ happens-before. Reader sẽ quan sát reference đã công bố và các field được ghi trong constructor trước khi write đó xảy ra.

### Bước 4: Thử bỏ volatile

Đổi `shared` thành field thường và chạy lại. Test có thể vẫn in đúng trong nhiều lần chạy; điều đó không chứng minh code đúng. Về mặt JMM, writer và reader có data race trên `shared`, nên chương trình không có bảo đảm visibility.

Không dùng việc test “không tái hiện được lỗi” để kết luận việc bỏ volatile là an toàn.

### Bước 5: Thử `this` escape

Tạo class đăng ký `this` vào callback trong constructor, rồi làm cho callback có thể chạy ngay. So sánh với cách tạo object xong mới đăng ký callback. Xác định field nào có thể được callback quan sát trước khi constructor hoàn tất.

### Bảng ghi nhận

| Thử nghiệm | Bảo đảm chính | Điều cần quan sát |
|---|---|---|
| Field/array mới tạo | Giá trị mặc định | `0`, `false`, `null`, `\u0000` theo kiểu. |
| Local variable chưa gán | Không có default initialization | Compiler từ chối đọc trước khi definite assignment. |
| Chia sẻ qua field thường | Không có publication guarantee | Có data race; kết quả không được bảo đảm. |
| Chia sẻ qua volatile reference | Volatile write/read tạo happens-before | Reader thấy trạng thái đã khởi tạo trước volatile write. |
| Chia sẻ qua cùng monitor | Unlock/lock tạo happens-before | Reader vào cùng monitor quan sát writes trước unlock. |
| `this` escape trong constructor | Object chưa hoàn tất | Callback/thread có thể quan sát trạng thái chưa hoàn chỉnh. |

## 14. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Field mới tạo có giá trị ngẫu nhiên nếu chưa gán. | Instance/static fields và array components nhận giá trị mặc định theo kiểu. |
| Local variable cũng tự có giá trị mặc định. | Local phải definite assignment trước khi đọc; compiler kiểm tra điều này. |
| JVM luôn phải ghi số 0 vật lý vào từng ô nhớ. | Java bảo đảm giá trị quan sát được; implementation có thể tối ưu cách thực hiện. |
| Default initialization bảo đảm constructor writes luôn visible cho thread khác. | Default values có bảo đảm riêng; các ghi sau đó cần safe publication/happens-before. |
| Reference được đọc/ghi atomic nên chia sẻ reference là an toàn. | Atomicity không thay thế visibility và ordering; vẫn có thể data race. |
| `Thread.sleep()` làm dữ liệu được publish. | Sleep không tạo happens-before. |
| `final` reference làm object con bất biến. | Final chỉ ngăn gán lại reference; object được trỏ đến vẫn có thể mutable. |
| `volatile` reference làm mọi field bên trong object thành volatile. | Volatile bảo vệ publication qua reference; mutation sau đó cần đồng bộ riêng. |
| Constructor chạy xong thì không thể có `this` escape. | Constructor có thể tự đăng ký `this`, khởi chạy thread hoặc gọi callback trước khi hoàn tất. |
| Static initializer chỉ là đoạn code chạy khi class được load. | Initialization xảy ra khi có active use theo quy tắc; loading/linking không đồng nghĩa initialization. |
| Nếu test không thấy stale value thì code không có data race. | Race có thể không tái hiện trong test; cần phân tích happens-before và dùng công cụ chuyên dụng khi cần. |

## 15. Checklist khi thiết kế object được chia sẻ

Trước khi công bố object cho thread khác, hãy kiểm tra:

1. Tất cả field bắt buộc đã được gán và bất biến đã được kiểm tra trong constructor chưa?
2. Constructor có để `this` thoát ra ngoài qua listener, thread, static field hoặc callback không?
3. Reference được công bố qua cơ chế nào: volatile, monitor, class initialization, thread start hay concurrent utility?
4. Reader có sử dụng đúng cơ chế tạo happens-before không?
5. Object có immutable không? Nếu mutable, các lần đọc/ghi sau publication được bảo vệ thế nào?
6. Các object con trong graph có được công bố và đồng bộ theo cùng hợp đồng không?
7. Nếu dùng `final`, các field final có được gán trong constructor và object có được xây dựng đúng cách không?
8. Có test concurrency phù hợp, và kết luận có dựa trên JMM thay vì chỉ dựa trên kết quả một lần chạy không?

## 16. Tự kiểm tra

**Tình huống 1:** Một field `int count` chưa được gán trong constructor. Giá trị quan sát ban đầu là gì?

**Gợi ý:** `0`, vì instance field nhận giá trị mặc định trước khi constructor body chạy.

**Tình huống 2:** Một local variable `int count;` được đọc trước khi gán. Vì sao compiler từ chối?

**Gợi ý:** Local variable phải definite assignment trên mọi đường đi đến lệnh đọc; nó không có default initialization như field.

**Tình huống 3:** Thread A tạo object rồi gán vào static field thường; thread B đọc field đó. Vì sao B không được bảo đảm thấy constructor writes?

**Gợi ý:** Không có quan hệ happens-before giữa publication và read; có data race trên reference.

**Tình huống 4:** Thay field chia sẻ bằng `volatile` có tác dụng gì?

**Gợi ý:** Volatile write/read của cùng field tạo quan hệ happens-before, công bố các thao tác khởi tạo trước write đến reader sau read.

**Tình huống 5:** Constructor đăng ký `this` với event bus trước khi gán field `state`. Rủi ro là gì?

**Gợi ý:** Callback có thể chạy trước khi constructor hoàn tất và quan sát object ở trạng thái chưa hoàn chỉnh.

**Tình huống 6:** Một class có `final Map` field. Nhiều thread cùng ghi vào map có an toàn không?

**Gợi ý:** Không tự động. Final bảo vệ việc gán lại reference và có bảo đảm initialization safety; nội dung map vẫn mutable và cần đồng bộ.

**Tình huống 7:** `Thread.sleep(100)` được gọi giữa writer và reader. Nó có tạo happens-before không?

**Gợi ý:** Không. Sleep chỉ ảnh hưởng lịch chạy; nó không phải cơ chế đồng bộ bộ nhớ.

## Kết luận

Java bảo đảm instance fields, static fields và array components có giá trị mặc định trước khi được sử dụng; local variables phải được gán rõ ràng trước khi đọc. Sau khi constructor ghi các giá trị nghiệp vụ, việc thread khác nhìn thấy những ghi đó phụ thuộc vào quan hệ happens-before và cách object được công bố. Dùng volatile, cùng monitor, class initialization, thread lifecycle hoặc concurrent utilities để tạo safe publication; ưu tiên immutable object và tránh `this` escape. Default initialization giúp trạng thái ban đầu xác định, còn JMM quyết định cách trạng thái được chia sẻ và quan sát giữa các thread.
