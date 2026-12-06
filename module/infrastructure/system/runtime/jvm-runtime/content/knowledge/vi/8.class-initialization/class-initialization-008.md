# Khởi tạo đối tượng, gọi constructor và xuất bản tham chiếu

## 1. Tạo đối tượng gồm nhiều bước

Trong Java, biểu thức `new SomeClass(...)` thường được mô tả ngắn gọn là “tạo một object”. Ở mức JVM, quá trình này có nhiều bước: lớp phải sẵn sàng để sử dụng, vùng nhớ cho instance được cấp phát, các field nhận giá trị mặc định, chuỗi constructor được gọi, field initializer và instance initializer chạy theo thứ tự, rồi constructor hoàn tất. Sau đó tham chiếu mới được trả về cho biểu thức gọi.

Quá trình này liên quan đến ba khái niệm cần tách biệt:

- **Allocation:** dành vùng nhớ để biểu diễn instance.
- **Initialization:** thiết lập trạng thái ban đầu của instance thông qua field initializer, initializer block và constructor.
- **Publication:** làm cho tham chiếu đến instance có thể được code khác, đặc biệt là thread khác, quan sát.

Một object có thể đã được cấp phát nhưng constructor chưa hoàn tất. Nếu tham chiếu thoát ra ngoài trong khoảng thời gian đó, code khác có thể nhìn thấy một object chưa được khởi tạo đầy đủ. Đây là nguồn gốc của nhiều lỗi khó tái hiện trong hệ thống đa luồng.

```mermaid
flowchart TD
    A["Biểu thức new Type(args)"] --> B["Đảm bảo class đã initialization"]
    B --> C["Cấp phát vùng nhớ cho instance"]
    C --> D["Đặt field về giá trị mặc định"]
    D --> E["Chạy chuỗi constructor: super / this"]
    E --> F["Field initializer và instance initializer"]
    F --> G["Constructor body hoàn tất"]
    G --> H["Trả tham chiếu về caller"]
    H --> I["Publication cho code khác"]
```

Sơ đồ thể hiện trình tự khái quát. JIT có thể tối ưu allocation hoặc biến đổi cách thực thi, nhưng phải bảo toàn ngữ nghĩa Java mà chương trình quan sát được.

## 2. Allocation và giá trị mặc định của field

### 2.1. JVM cấp phát instance

Khi thực hiện biểu thức:

```java
Customer customer = new Customer("C-100");
```

JVM cần tạo một instance của `Customer`. Với HotSpot, đường cấp phát phổ biến có thể sử dụng Thread-Local Allocation Buffer (TLAB), một vùng cấp phát nhỏ được dành riêng cho từng thread. Nếu cấp phát nhanh trong TLAB không phù hợp, JVM có thể dùng đường cấp phát khác có đồng bộ hoặc xử lý đặc biệt.

Một object thông thường trên heap thường có các thành phần như:

- Object header chứa thông tin phục vụ runtime, ví dụ trạng thái lock/mark và thông tin lớp theo cách triển khai.
- Các instance field của lớp và lớp cha.
- Padding/alignment để đáp ứng yêu cầu căn chỉnh bộ nhớ.

Chi tiết object layout phụ thuộc JVM, phiên bản, kiến trúc, garbage collector và tùy chọn runtime. Java Language Specification không quy định mọi object phải có header bao nhiêu byte hay field phải nằm theo một offset cố định. Không nên viết ứng dụng phụ thuộc vào layout nội bộ này.

### 2.2. Field nhận giá trị mặc định trước khi initializer chạy

Trước khi constructor thiết lập giá trị cụ thể, các instance field được đặt về giá trị mặc định của kiểu:

| Kiểu field | Giá trị mặc định |
|---|---|
| Kiểu số nguyên (byte, short, int, long) | 0 |
| Kiểu số thực (float, double) | 0.0 |
| char | Ký tự U+0000 |
| boolean | false |
| Kiểu tham chiếu | null |

Ví dụ:

```java
public class Account {
    int balance;
    boolean active;
    String owner;

    void printState() {
        System.out.println(balance); // 0
        System.out.println(active);  // false
        System.out.println(owner);   // null
    }
}
```

Khi `new Account()` được thực hiện, các field đã có giá trị mặc định trước khi constructor body chạy. Sau đó field initializer và constructor có thể thay đổi các giá trị đó.

Không nhầm giá trị mặc định của instance field với biến local. Biến local trong method phải được gán chắc chắn trước khi đọc; compiler từ chối đọc biến local chưa được khởi tạo trên mọi đường điều khiển hợp lệ.

### 2.3. Allocation có thể được tối ưu khỏi heap

Ở mức ngôn ngữ, `new` tạo ra một object có identity và hành vi theo quy tắc Java. Tuy nhiên, JIT có thể dùng escape analysis và scalar replacement để loại bỏ allocation vật lý nếu chứng minh object không thoát ra ngoài và không cần identity quan sát được ở những điểm liên quan.

Ví dụ:

```java
final class Coordinates {
    final int x;
    final int y;

    Coordinates(int x, int y) {
        this.x = x;
        this.y = y;
    }
}

final class CoordinateCalculator {
    static int sum(int x, int y) {
        Coordinates point = new Coordinates(x, y);
        return point.x + point.y;
    }
}
```

Trong một workload phù hợp, compiler có thể thay object bằng hai giá trị số và không tạo allocation heap thông thường. Đây là tối ưu của runtime; code vẫn phải tuân theo ngữ nghĩa object của Java.

Vì vậy, không nên suy ra số lượng object heap chỉ bằng cách đếm biểu thức `new` trong source. Khi cần đo allocation, hãy dùng JFR, profiler hoặc công cụ heap phù hợp với đúng JVM.

## 3. Trình tự field initializer, initializer block và constructor

### 3.1. Quy tắc tổng quát

Với một object thuộc lớp con, trình tự khởi tạo có thể hiểu như sau:

1. Vùng nhớ instance được cấp phát và toàn bộ instance field nhận giá trị mặc định.
2. Constructor của lớp con bắt đầu và chuyển quyền sang constructor lớp cha qua `super(...)`, trực tiếp hoặc gián tiếp.
3. Các lớp cha được khởi tạo theo chuỗi kế thừa; với mỗi lớp, field initializer và instance initializer của lớp đó chạy theo thứ tự xuất hiện trong source trước phần thân constructor tương ứng.
4. Sau khi constructor lớp cha hoàn tất, field initializer và instance initializer của lớp con chạy theo thứ tự xuất hiện trong source.
5. Phần thân constructor của lớp con tiếp tục và hoàn tất.

Với lớp không khai báo `extends`, Java mặc định có quan hệ kế thừa từ `Object`. Constructor không viết lời gọi constructor khác sẽ có lời gọi `super()` ngầm định nếu quy tắc ngôn ngữ cho phép.

### 3.2. Ví dụ quan sát thứ tự khởi tạo

```java
class Parent {
    private int parentValue = logValue("Parent field");

    {
        System.out.println("Parent initializer block");
    }

    Parent() {
        System.out.println("Parent constructor");
    }

    private int logValue(String message) {
        System.out.println(message);
        return 10;
    }
}

class Child extends Parent {
    private int childValue = logValue("Child field");

    {
        System.out.println("Child initializer block");
    }

    Child() {
        System.out.println("Child constructor");
    }

    private int logValue(String message) {
        System.out.println(message);
        return 20;
    }
}
```

Khi chạy `new Child()`, thứ tự quan sát được là:

```text
Parent field
Parent initializer block
Parent constructor
Child field
Child initializer block
Child constructor
```

Các field initializer và instance initializer block của cùng một lớp được thực thi theo thứ tự văn bản trong lớp đó. Chúng không chạy trước constructor của lớp cha.

Trong ví dụ, phương thức `logValue` của mỗi lớp là private, nên lời gọi trong initializer của từng lớp được xác định riêng. Tránh dùng ví dụ có method override ở đây vì dynamic dispatch trong constructor có một rủi ro riêng được trình bày ở phần sau.

### 3.3. Nhiều constructor và `this(...)`

Một constructor có thể ủy quyền cho constructor khác cùng lớp bằng `this(...)`:

```java
public final class Account {
    private final String id;
    private final long createdAt;

    public Account(String id) {
        this(id, System.currentTimeMillis());
    }

    public Account(String id, long createdAt) {
        this.id = id;
        this.createdAt = createdAt;
    }
}
```

Constructor `Account(String id)` chuyển việc khởi tạo cho `Account(String id, long createdAt)`. Chuỗi constructor cuối cùng phải gọi constructor của lớp cha. Field initializer và instance initializer của lớp hiện tại chỉ chạy một lần trong chuỗi constructor đó, ở constructor đi tiếp đến `super(...)`; chúng không chạy lại ở mỗi constructor dùng `this(...)`.

Điều này tránh việc một object thực hiện cùng một initializer nhiều lần chỉ vì constructor được xâu chuỗi.

### 3.4. Khởi tạo class và khởi tạo instance là hai giai đoạn khác nhau

Java còn có **class initialization**, thường liên quan đến static field initializer và static initializer block. Nó không đồng nghĩa với việc khởi tạo từng instance.

Ví dụ:

```java
import java.util.HashMap;
import java.util.Map;

public class Cache {
    static final Map<String, String> DEFAULTS = loadDefaults();

    private static Map<String, String> loadDefaults() {
        System.out.println("Class initialization");
        return new HashMap<>();
    }

    private final String name = createName();

    private String createName() {
        System.out.println("Instance initialization");
        return "cache";
    }

    public Cache() {
        System.out.println("Constructor body");
    }
}
```

Class initialization diễn ra khi có active use theo quy tắc JVM, chẳng hạn tạo instance lần đầu, gọi static method hoặc đọc/ghi một static field không phải constant variable. JVM đồng bộ hóa quá trình khởi tạo class để các thread khác không quan sát class ở trạng thái khởi tạo dở dang theo cách thông thường.

Mỗi instance vẫn có quá trình allocation và instance initialization riêng. Một class có thể được initialize một lần nhưng tạo ra hàng triệu object.

## 4. Constructor thực hiện điều gì?

### 4.1. Constructor là phần khởi tạo trạng thái instance

Constructor có tên trùng với tên lớp và không khai báo kiểu trả về. Nó có thể nhận tham số, gọi constructor lớp cha, gán field, kiểm tra invariant và ném exception nếu đối số không hợp lệ.

```java
public final class BankAccount {
    private final String accountId;
    private long balance;

    public BankAccount(String accountId, long openingBalance) {
        if (accountId == null || accountId.isBlank()) {
            throw new IllegalArgumentException("accountId is required");
        }
        if (openingBalance < 0) {
            throw new IllegalArgumentException("openingBalance < 0");
        }

        this.accountId = accountId;
        this.balance = openingBalance;
    }

    public long balance() {
        return balance;
    }
}
```

Constructor bảo đảm object được tạo ra thỏa invariant: `accountId` hợp lệ và số dư ban đầu không âm. Ví dụ dùng `String.isBlank()`, có từ Java 11. Nếu kiểm tra thất bại, constructor ném exception và biểu thức `new` không trả về một tham chiếu đến object đã khởi tạo thành công.

### 4.2. `this` và `super`

- `this.field` chỉ rõ field của instance hiện tại, hữu ích khi tham số trùng tên field.
- `this(...)` gọi một constructor khác cùng lớp.
- `super(...)` gọi constructor của lớp cha.
- `super.method()` gọi implementation của lớp cha khi cần.

Ví dụ:

```java
class Person {
    private final String name;

    Person(String name) {
        this.name = name;
    }
}

class Employee extends Person {
    private final int employeeId;

    Employee(String name, int employeeId) {
        super(name);
        this.employeeId = employeeId;
    }
}
```

Trong cú pháp constructor truyền thống, lời gọi `this(...)` hoặc `super(...)` là constructor invocation ở đầu constructor. Java 25 chuẩn hóa flexible constructor bodies, cho phép một prologue bị giới hạn xuất hiện trước lời gọi này; prologue không được sử dụng `this` như một object đã khởi tạo. Dù dùng cú pháp nào, constructor lớp cha vẫn phải được thực hiện trước field initializer và instance initializer của lớp con. Khi viết thư viện hỗ trợ nhiều baseline, hãy biên dịch theo phiên bản Java mục tiêu.

### 4.3. Constructor không phải method factory

Constructor không thể trả về object khác. Nếu cần lựa chọn implementation, tái sử dụng instance, cache object hoặc đặt tên cho ý nghĩa khởi tạo, dùng static factory:

```java
import java.net.URI;

public final class Connection {
    private final URI endpoint;

    private Connection(URI endpoint) {
        this.endpoint = endpoint;
    }

    public static Connection fromEnvironment() {
        String value = System.getenv("SERVICE_ENDPOINT");
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("SERVICE_ENDPOINT is missing");
        }
        return new Connection(URI.create(value));
    }
}
```

Static factory cũng hữu ích khi cần kiểm tra cấu hình trước khi cấp phát, chọn subclass, trả instance dùng chung hoặc giữ constructor ở phạm vi private.

## 5. Bytecode và lời gọi constructor trong JVM

### 5.1. `new`, `dup` và `invokespecial`

Xét mã nguồn:

```java
Customer customer = new Customer("C-100");
```

Bytecode điển hình có dạng khái quát:

```text
new           #Customer
dup
ldc           "C-100"
invokespecial #Customer.<init>(String)
astore_1
```

Ý nghĩa:

- `new` yêu cầu tạo instance chưa được khởi tạo hoàn chỉnh và đẩy reference lên operand stack.
- `dup` nhân đôi reference để một bản được dùng cho lời gọi constructor, bản còn lại được giữ làm kết quả biểu thức.
- `ldc` nạp tham số hằng vào operand stack.
- `invokespecial` gọi constructor `<init>` của class được chỉ định.
- Sau khi constructor hoàn tất, reference còn lại được lưu vào local variable.

Bytecode thực tế thay đổi theo tham số, compiler và context. Có thể quan sát bằng:

```bash
javac Customer.java
javap -c -v Customer
```

Tên method constructor trong class file là `<init>`. Đây là tên đặc biệt ở mức bytecode; trong source Java, lập trình viên viết tên lớp.

### 5.2. Reference chưa khởi tạo và verifier

JVM verifier theo dõi trạng thái đặc biệt của reference được tạo bởi `new` trước khi constructor phù hợp hoàn tất. Reference chưa khởi tạo không được dùng tùy ý như một object bình thường. Bytecode phải tuân thủ quy tắc về việc truyền reference này vào constructor và sử dụng `this` trong constructor.

Cơ chế này giúp phát hiện bytecode không hợp lệ có thể sử dụng object trước khi constructor hoàn tất theo cách trái với quy tắc JVM. Compiler Java thông thường sinh bytecode phù hợp; lỗi verifier thường xuất hiện khi bytecode được tạo hoặc biến đổi sai bởi công cụ, bytecode generator hay agent.

### 5.3. Allocation và constructor có thể có chi phí khác nhau

Chi phí tạo object không chỉ là cấp phát heap. Constructor có thể:

- Kiểm tra và chuẩn hóa tham số.
- Tạo object phụ thuộc.
- Đọc cấu hình hoặc truy cập I/O.
- Đăng ký listener/callback.
- Khởi tạo thread hoặc executor.
- Gọi method ảo hoặc gọi code bên ngoài.

Constructor càng nhiều side effect thì việc tạo object càng khó dự đoán, khó kiểm thử và khó phục hồi nếu có exception giữa chừng. Nên giữ constructor ngắn, xác định trạng thái ban đầu, xác thực input và tránh thực hiện I/O hoặc công việc dài trong constructor.

## 6. Rủi ro khi constructor gọi method có thể override

### 6.1. Dynamic dispatch xảy ra ngay cả trong constructor lớp cha

Một lỗi phổ biến là constructor lớp cha gọi một method có thể override. Java vẫn áp dụng dynamic dispatch theo kiểu thực tế của object, ngay cả khi constructor lớp cha đang chạy.

Ví dụ:

```java
class BaseTask {
    BaseTask() {
        describe();
    }

    void describe() {
        System.out.println("Base task");
    }
}

class EmailTask extends BaseTask {
    private String recipient = "ops@example.com";

    @Override
    void describe() {
        System.out.println("Recipient: " + recipient);
    }
}
```

Khi chạy `new EmailTask()`, constructor `BaseTask` chạy trước initializer của `EmailTask`. Lời gọi `describe()` trong constructor cha dispatch đến `EmailTask.describe()`, nhưng field `recipient` của lớp con chưa được gán giá trị initializer. Nó vẫn có giá trị mặc định `null`, nên output có thể là:

```text
Recipient: null
```

Sau khi constructor cha hoàn tất, initializer của `EmailTask` mới gán `"ops@example.com"`, rồi constructor lớp con chạy.

### 6.2. Cách thiết kế an toàn

- Tránh gọi method có thể override từ constructor.
- Nếu cần hành vi nội bộ, dùng method `private` hoặc `final` khi phù hợp.
- Chia quá trình thành hai giai đoạn: constructor thiết lập state, sau đó factory hoặc lifecycle method gọi `start()`/`initialize()`.
- Không gọi callback do bên ngoài cung cấp trước khi object hoàn tất khởi tạo.
- Nếu lớp được thiết kế để kế thừa, ghi rõ các method nào có thể được gọi trong quá trình construction.

Ví dụ tách construction khỏi activation:

```java
import java.util.Objects;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public final class EmailTask {
    private final String recipient;
    private ExecutorService executor;

    private EmailTask(String recipient) {
        this.recipient = Objects.requireNonNull(recipient);
    }

    public static EmailTask createAndStart(String recipient) {
        EmailTask task = new EmailTask(recipient);
        task.start();
        return task;
    }

    private void start() {
        executor = Executors.newSingleThreadExecutor();
        executor.submit(() -> sendTo(recipient));
    }

    private void sendTo(String address) {
        // Gửi email.
    }
}
```

Ở đây factory chỉ gọi `start()` sau khi constructor đã hoàn tất. Trong ứng dụng thực tế, cần bổ sung chính sách đóng executor và xử lý lỗi khởi động; ví dụ chỉ minh họa ranh giới giữa construction và activation.

## 7. Constructor thất bại và tài nguyên được cấp phát

### 7.1. Constructor ném exception

Nếu constructor ném exception, biểu thức `new` không trả về reference cho caller. Tuy nhiên, các side effect đã xảy ra trước exception không tự động được hoàn tác:

- Tệp đã mở vẫn cần được đóng.
- Socket đã tạo vẫn cần được giải phóng.
- Listener đã đăng ký có thể vẫn giữ reference đến object.
- Transaction hoặc thao tác từ xa có thể đã thay đổi trạng thái bên ngoài.
- Một thread đã được start có thể vẫn tiếp tục chạy.

Java không tự gọi một phương thức `close()` trên object có constructor thất bại. Garbage collector cũng không phải cơ chế giải phóng tài nguyên native theo thời điểm xác định.

### 7.2. Tránh để constructor sở hữu tài nguyên khó phục hồi

Ví dụ rủi ro:

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

class FileProcessor {
    private final InputStream input;

    FileProcessor(Path path) throws IOException {
        this.input = Files.newInputStream(path);
        validateHeader(input); // Có thể ném exception.
    }
}
```

Nếu `validateHeader` ném exception, caller không nhận được object để gọi `close()`, nhưng stream đã mở. Có thể bảo vệ việc khởi tạo bằng try/catch trong constructor, hoặc tốt hơn là quản lý tài nguyên ở factory:

```java
final class FileProcessor implements AutoCloseable {
    private final InputStream input;

    private FileProcessor(InputStream input) {
        this.input = input;
    }

    static FileProcessor open(Path path) throws IOException {
        InputStream input = Files.newInputStream(path);
        try {
            validateHeader(input);
            return new FileProcessor(input);
        } catch (IOException | RuntimeException | Error e) {
            try {
                input.close();
            } catch (IOException closeFailure) {
                e.addSuppressed(closeFailure);
            }
            throw e;
        }
    }

    @Override
    public void close() throws IOException {
        input.close();
    }

    private static void validateHeader(InputStream input) throws IOException {
        // Kiểm tra header.
    }

    void process() throws IOException {
        // Xử lý dữ liệu đã được kiểm tra.
    }
}
```

Caller có thể dùng:

```java
try (FileProcessor processor = FileProcessor.open(path)) {
    processor.process();
}
```

Mẫu factory này làm rõ quyền sở hữu tài nguyên: nếu factory thất bại, factory đóng stream; nếu thành công, object trả về sở hữu stream và caller đóng object bằng try-with-resources.

### 7.3. Không khởi chạy thread hoặc đăng ký callback quá sớm

Tránh khởi chạy thread ngay trong constructor:

```java
import java.util.Objects;

class Worker {
    private final String name;

    Worker(String name) {
        this.name = Objects.requireNonNull(name);
    }

    void start() {
        new Thread(this::run, "worker-thread").start();
    }

    private void run() {
        System.out.println(name);
    }
}
```

Thread mới có thể bắt đầu thực thi `run()` trước khi constructor gán `name`. Khi đó nó có thể đọc `null`. Hơn nữa, `this` đã thoát khỏi constructor trong khi object chưa hoàn tất.

Nên tạo object trước, sau đó gọi phương thức khởi động:

```java
Worker worker = new Worker("worker-1");
worker.start();
```

Thiết kế này cho phép caller kiểm soát thời điểm object được công bố và thời điểm bắt đầu hoạt động bất đồng bộ.

## 8. Xuất bản tham chiếu (object publication)

### 8.1. Publication là gì?

Publication là hành động làm cho reference đến object có thể được code khác sử dụng. Trong chương trình đơn luồng, publication thường đơn giản: gán object vào biến hoặc trả về từ method.

Trong chương trình đa luồng, publication còn liên quan đến Java Memory Model (JMM): thread nhận reference có nhìn thấy các field đã được khởi tạo hay không, và theo thứ tự nào.

Các cách publication thường gặp:

- Gán vào field `static` hoặc field dùng chung.
- Trả object từ method rồi caller lưu vào cấu trúc chia sẻ.
- Đưa object vào queue hoặc collection được thiết kế cho concurrency.
- Gán vào field `volatile`.
- Ghi reference trong synchronized block và đọc reference trong synchronized block dùng cùng monitor.
- Truyền object cho thread mới trước khi gọi `Thread.start()`.

Không phải mọi cách chia sẻ reference đều là safe publication. Một field thông thường được nhiều thread đọc/ghi mà không có quan hệ đồng bộ có thể tạo data race.

### 8.2. `this` escape trong constructor

`this` escape xảy ra khi constructor làm cho reference của object hiện tại thoát ra ngoài trước khi construction hoàn tất.

Các tình huống phổ biến:

- Gán `this` vào biến static hoặc field dùng chung.
- Truyền `this` cho một registry, event bus hoặc listener manager.
- Đăng ký callback có thể được gọi ngay.
- Khởi chạy thread với `this` làm target.
- Gọi method bên ngoài và method đó lưu hoặc công bố reference.
- Constructor lớp cha gọi method override của lớp con, để code lớp con quan sát state chưa khởi tạo.

Ví dụ:

```java
final class UnsafeConfig {
    static UnsafeConfig shared;

    int port;

    UnsafeConfig() {
        shared = this; // Reference được công bố quá sớm.
        port = 8080;
    }
}
```

Một thread khác có thể đọc `shared` trong khi constructor vẫn đang chạy. Vì reference được chia sẻ không có quan hệ happens-before thích hợp, thread đọc không được bảo đảm quan sát `port` theo trạng thái đã thiết lập.

Vấn đề không chỉ là thứ tự hai dòng trong constructor. JMM quy định visibility và ordering giữa các thread thông qua quan hệ đồng bộ; code cần tạo một quan hệ happens-before phù hợp.

### 8.3. Safe publication bằng `volatile`

Một cách đơn giản là dùng field `volatile` cho reference được chia sẻ:

```java
final class Config {
    final int port;
    final String host;

    Config(int port, String host) {
        this.port = port;
        this.host = host;
    }
}

public final class ConfigHolder {
    private static volatile Config current;

    public static void publish(Config config) {
        current = config;
    }

    public static Config current() {
        return current;
    }
}
```

Thread ghi `current` bằng volatile write; thread đọc bằng volatile read nhìn thấy write tương ứng theo quy tắc JMM. Các thao tác xảy ra trước volatile write happens-before các thao tác sau volatile read quan sát giá trị đó.

Cần lưu ý:

- `volatile` trên reference không làm mọi field mutable bên trong object trở thành volatile.
- Nếu object tiếp tục bị sửa sau publication, những thay đổi đó cần được bảo vệ bằng cơ chế đồng bộ thích hợp.
- Một field reference volatile là lựa chọn phù hợp cho cấu hình được thay thế theo từng phiên bản, đặc biệt khi object bên trong immutable.

### 8.4. Safe publication bằng synchronized

Có thể bảo vệ cả ghi và đọc reference bằng cùng monitor:

```java
public final class ConfigRegistry {
    private Config current;

    public synchronized void publish(Config config) {
        current = config;
    }

    public synchronized Config current() {
        return current;
    }
}
```

Một thao tác unlock monitor happens-before thao tác lock tiếp theo trên cùng monitor. Vì vậy, reader lấy reference sau khi lock sẽ thấy các thao tác khởi tạo xảy ra trước unlock tương ứng.

Không được chỉ đồng bộ phía ghi hoặc chỉ phía đọc rồi giả định visibility đã được bảo đảm. Quan hệ đồng bộ cần khớp ở cả hai phía.

### 8.5. Safe publication qua thread start

Theo JMM, hành động gọi `Thread.start()` happens-before mọi hành động trong thread được start. Vì vậy, nếu object được tạo xong trước khi truyền cho thread và gọi `start()`, thread mới có thể nhìn thấy state đã được thiết lập trước `start()`:

```java
final class Task implements Runnable {
    private final String message;

    Task(String message) {
        this.message = message;
    }

    @Override
    public void run() {
        System.out.println(message);
    }
}

Task task = new Task("ready");
Thread thread = new Thread(task);
thread.start();
```

Điều kiện là object được khởi tạo hoàn tất trước khi thread bắt đầu và không có race khác làm thay đổi state sau đó. Không start thread trong constructor nếu thread có thể quan sát `this` trước khi constructor kết thúc.

### 8.6. Safe publication qua concurrent collection và executor

Các cấu trúc concurrency trong thư viện Java định nghĩa memory consistency effects. Ví dụ, thao tác đưa phần tử vào một concurrent collection và thread khác lấy phần tử ra tạo quan hệ visibility theo hợp đồng của collection đó. `ExecutorService` quy định các hành động trước khi submit task happens-before việc task bắt đầu thực thi.

```java
ExecutorService executor = Executors.newSingleThreadExecutor();

Config config = new Config(8080, "api.internal");
Future<?> result = executor.submit(() -> {
    System.out.println(config.host);
    System.out.println(config.port);
});

result.get();
executor.shutdown();
```

Các cơ chế này giúp publication an toàn khi được dùng đúng hợp đồng. Chúng không làm cho những thay đổi mutable xảy ra đồng thời sau submission tự động an toàn; các cập nhật sau đó vẫn cần đồng bộ.

## 9. Final field và immutable object

### 9.1. Final field có bảo đảm visibility đặc biệt

JMM có quy tắc đặc biệt cho final field. Nếu object được khởi tạo đúng cách — constructor hoàn tất mà `this` không thoát ra ngoài trước đó — các thread nhìn thấy reference đến object sẽ được bảo đảm quan sát giá trị final field đã được gán trong constructor theo quy tắc final-field semantics.

Ví dụ:

```java
import java.util.Objects;

public final class Endpoint {
    private final String host;
    private final int port;

    public Endpoint(String host, int port) {
        this.host = Objects.requireNonNull(host);
        if (port < 1 || port > 65535) {
            throw new IllegalArgumentException("Invalid port");
        }
        this.port = port;
    }
}
```

`host` và `port` được gán trong constructor và không thay đổi sau đó. Object dễ chia sẻ và dễ suy luận hơn một object có nhiều field mutable.

### 9.2. Final field không thay thế mọi cơ chế safe publication

Final-field semantics có phạm vi cụ thể:

- Chúng không bảo đảm thread khác nhìn thấy reference ngay lập tức.
- Chúng không làm field mutable tự động thread-safe.
- Chúng không bảo vệ các thay đổi xảy ra sau constructor.
- Nếu `this` escape trước khi constructor kết thúc, bảo đảm đặc biệt dành cho final field có thể không còn áp dụng như mong đợi.
- Một final reference không làm object được tham chiếu trở thành immutable nếu object đó vẫn có thể bị sửa.

Vì vậy, thiết kế tốt thường kết hợp final field, constructor hoàn tất trước publication và một cơ chế publication rõ ràng như volatile, synchronized, thread start hoặc concurrent collection.

### 9.3. Thiết kế immutable object

Một object immutable thường có:

- Class `final` hoặc cơ chế kế thừa được kiểm soát.
- Field private và final.
- Constructor xác thực tất cả input.
- Không trả trực tiếp mutable object nội bộ.
- Defensive copy cho array/collection mutable.
- Không cung cấp setter hoặc method thay đổi state.

Ví dụ:

```java
import java.util.List;
import java.util.Objects;

public final class ServiceConfig {
    private final String host;
    private final int port;
    private final List<String> allowedOrigins;

    public ServiceConfig(
            String host,
            int port,
            List<String> allowedOrigins) {
        this.host = Objects.requireNonNull(host);
        if (port < 1 || port > 65535) {
            throw new IllegalArgumentException("Invalid port");
        }
        this.port = port;
        this.allowedOrigins = List.copyOf(allowedOrigins);
    }

    public String host() {
        return host;
    }

    public int port() {
        return port;
    }

    public List<String> allowedOrigins() {
        return allowedOrigins;
    }
}
```

`List.copyOf` có từ Java 10, tạo danh sách không sửa được thông qua reference trả về và không cho phép phần tử null. Với baseline cũ hơn, có thể tạo defensive copy rồi bọc bằng `Collections.unmodifiableList`. Nếu phần tử bên trong cũng mutable, cần cân nhắc copy sâu hoặc dùng kiểu dữ liệu immutable cho phần tử.

Immutable object giảm nhu cầu đồng bộ cho việc đọc state sau khi publication, nhưng vẫn cần quản lý reference và vòng đời object đúng cách.

## 10. Constructor và các quy tắc Java Memory Model

### 10.1. Happens-before là nền tảng của visibility

JMM không yêu cầu mọi thread đọc thấy mọi write ngay lập tức theo thứ tự source code. Nó định nghĩa các quan hệ như program order, monitor lock/unlock, volatile read/write, thread start/join và các memory consistency effect của thư viện concurrency.

Một số quan hệ quan trọng:

| Quan hệ | Ý nghĩa |
|---|---|
| Program order | Trong một thread, hành động trước happens-before hành động sau theo thứ tự chương trình |
| Monitor unlock → lock | Unlock trên monitor happens-before lần lock tiếp theo trên cùng monitor |
| Volatile write → volatile read | Write volatile happens-before read volatile tương ứng quan sát giá trị đó |
| `Thread.start()` | Hành động trước start happens-before hành động trong thread mới |
| Thread termination → successful `join()` | Mọi hành động trong thread happens-before thread khác return thành công từ `join()` |
| Executor submission | Hành động trước khi submit task happens-before task bắt đầu thực thi theo memory consistency contract |
| Concurrent collection | Hành động trước khi đưa phần tử vào collection happens-before hành động truy cập/lấy phần tử theo contract của collection |

Nếu không có quan hệ happens-before, một thread có thể quan sát reference nhưng không nhìn thấy các field theo thứ tự mà người viết code mong đợi. Đây là lý do không nên dùng một field static thông thường để công bố object cho nhiều thread.

### 10.2. Publication và mutation là hai vấn đề riêng

Giả sử object được publish an toàn qua volatile:

```java
private static volatile MutableConfig current;
```

Thread đọc sẽ nhìn thấy state được thiết lập trước volatile write tương ứng. Nhưng nếu thread A tiếp tục thay đổi `current.timeout` trong khi thread B đọc field đó mà không có synchronization, vẫn có data race.

Safe publication giải quyết khả năng quan sát trạng thái ban đầu. Thread safety của các mutation về sau cần thiết kế riêng: immutable replacement, volatile field cho dữ liệu đơn lẻ, lock, atomic variable hoặc cấu trúc concurrency phù hợp.

### 10.3. Constructor không phải ranh giới transaction

Constructor có thể ném exception, nhưng các side effect bên ngoài heap không tự động rollback. Nếu constructor ghi database, tạo file, gửi network request hoặc đăng ký vào hệ thống khác, một lỗi sau đó có thể để lại trạng thái dở dang.

Nên ưu tiên:

1. Xác thực và chuẩn hóa input trước khi thực hiện side effect.
2. Tạo object ở trạng thái nội bộ nhất quán.
3. Thực hiện activation/registration sau constructor bằng factory hoặc lifecycle method.
4. Dùng transaction hoặc compensation cho side effect cần hoàn tác.
5. Công bố object sau khi construction và activation đã đạt trạng thái hợp lệ.

## 11. Thực hành quan sát constructor và publication

### 11.1. Quan sát thứ tự constructor

Tạo một file `InitializationOrder.java`:

```java
class Parent {
    Parent() {
        System.out.println("Parent constructor");
    }
}

class Child extends Parent {
    private int value = printAndReturn();

    {
        System.out.println("Child initializer block");
    }

    Child() {
        System.out.println("Child constructor");
    }

    private int printAndReturn() {
        System.out.println("Child field initializer");
        return 42;
    }
}

public class InitializationOrder {
    public static void main(String[] args) {
        new Child();
    }
}
```

Biên dịch và chạy:

```bash
javac InitializationOrder.java
java InitializationOrder
```

Kết quả:

```text
Parent constructor
Child field initializer
Child initializer block
Child constructor
```

Thí nghiệm này cho thấy constructor lớp cha chạy trước field initializer và initializer block của lớp con.

### 11.2. Kiểm tra bytecode

Dùng `javap` để xem lời gọi constructor:

```bash
javap -c -v InitializationOrder
```

Tìm các lệnh `new`, `dup` và `invokespecial`. Trong constructor lớp con, tìm lời gọi `Parent.<init>` trước các lệnh thiết lập field của `Child`.

### 11.3. So sánh publication không đồng bộ và publication có đồng bộ

Một thí nghiệm data race không bảo đảm tái hiện lỗi ở mọi lần chạy. Ví dụ sau minh họa một cách publication sai về mặt thiết kế:

```java
final class SharedState {
    static SharedState shared;
    int value;

    SharedState() {
        shared = this;
        value = 42;
    }
}
```

Thread khác đọc `SharedState.shared` mà không có đồng bộ có thể không nhìn thấy state như mong đợi. Không nên dùng việc chạy thử mà “luôn thấy 42” để kết luận code an toàn; JMM cho phép nhiều cách quan sát khi có data race.

Sửa bằng volatile reference và công bố sau khi constructor hoàn tất:

```java
final class SharedState {
    final int value;

    SharedState(int value) {
        this.value = value;
    }
}

final class SharedStateHolder {
    private static volatile SharedState shared;

    static void publish() {
        SharedState state = new SharedState(42);
        shared = state;
    }

    static SharedState read() {
        return shared;
    }
}
```

Trong ứng dụng thật, cần xác định khi nào reader được phép chạy và xử lý trường hợp `read()` trả về `null` trước lần publication đầu tiên.

## 12. Các lỗi thường gặp và cách điều tra

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Subclass method thấy field bằng 0 hoặc null trong constructor cha | Constructor cha gọi method override trước initializer của subclass | Tìm virtual call trong constructor; chuyển logic sang bước sau construction |
| Thread khác thấy reference nhưng field chưa có giá trị mong đợi | `this` escape hoặc publication thiếu happens-before | Kiểm tra static/shared field, callback, thread start, volatile/lock |
| Constructor ném exception nhưng file/socket vẫn mở | Resource được cấp phát trước khi constructor thất bại | Dùng factory quản lý resource và try-with-resources |
| Constructor bị gọi nhiều lần qua chuỗi overload | Dùng `this(...)` không rõ luồng ủy quyền hoặc initializer đặt ở nhiều nơi | Vẽ constructor chain; nhớ initializer của instance chỉ chạy một lần |
| Field final không được gán | Constructor không gán trên mọi đường kết thúc bình thường | Kiểm tra nhánh điều kiện và constructor delegation |
| Thread bắt đầu chạy trước khi object sẵn sàng | Thread được start trong constructor hoặc `this` được truyền ra ngoài | Tách `create` và `start`; publish sau constructor |
| Tạo nhiều object hơn dự kiến trong profile | Allocation phụ thuộc workload/JIT, hoặc object thực sự escape | Dùng JFR allocation events hoặc profiler; không chỉ đếm `new` |
| Output constructor khác thứ tự dự kiến | Nhầm field initializer, initializer block và superclass constructor | So sánh thứ tự source trong từng lớp và constructor chain |

## 13. Nguyên tắc thiết kế constructor và publication

- Giữ constructor ngắn, dễ đọc và tập trung vào việc thiết lập invariant.
- Xác thực tham số trước khi gán state hoặc thực hiện side effect.
- Ưu tiên field `final` cho state không thay đổi sau construction.
- Tránh gọi method có thể override từ constructor.
- Không công bố `this`, đăng ký callback hoặc start thread trước khi constructor hoàn tất.
- Đưa I/O và resource ownership phức tạp vào factory hoặc lifecycle method có quy tắc đóng rõ ràng.
- Dùng volatile, synchronized, thread start, executor hoặc concurrent collection để tạo publication phù hợp.
- Phân biệt safe publication của trạng thái ban đầu với thread safety của các mutation về sau.
- Không dựa vào object layout, TLAB hoặc việc allocation có/không xảy ra như một bảo đảm của ngôn ngữ.
- Khi điều tra, kết hợp bytecode (`javap`), thread dump, JFR và phân tích JMM thay vì chỉ quan sát một lần chạy.

## 14. Ghi nhớ

Khi thực hiện `new`, JVM cấp phát instance, đặt field về giá trị mặc định, gọi constructor theo chuỗi kế thừa, chạy field initializer và instance initializer đúng thứ tự, rồi hoàn tất constructor. Class initialization là giai đoạn riêng, thường chỉ diễn ra một lần cho mỗi class trong mỗi class loader; instance initialization diễn ra cho từng object.

Constructor là nơi thiết lập invariant, nhưng không nên biến nó thành nơi khởi động toàn bộ hệ thống. Gọi method override, đăng ký callback, start thread hoặc truyền `this` ra ngoài khi constructor chưa kết thúc có thể làm code khác quan sát object chưa hoàn chỉnh.

Sau khi object được tạo, publication phải tuân theo Java Memory Model. Dùng immutable object, final field và cơ chế happens-before như volatile, synchronized, thread start hoặc concurrent collection để bảo đảm thread khác nhìn thấy trạng thái cần thiết. Cuối cùng, hãy nhớ rằng constructor thất bại không tự rollback side effect và garbage collector không thay thế việc đóng tài nguyên có vòng đời xác định.
