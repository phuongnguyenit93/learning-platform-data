# Phân biệt phương thức đặc biệt `<clinit>` với `<init>`

Trong class file Java có hai tên phương thức đặc biệt dễ bị nhầm lẫn: **`<clinit>`** và **`<init>`**. Cả hai đều liên quan đến khởi tạo, nhưng chúng làm hai công việc khác nhau. `<clinit>` thực hiện **khởi tạo lớp hoặc interface**, chủ yếu để gán giá trị cho trường `static` và chạy khối `static`. `<init>` là **phương thức khởi tạo đối tượng**, được compiler tạo từ constructor trong mã nguồn và chạy trên từng đối tượng khi chương trình tạo instance.

Phân biệt hai phương thức này giúp hiểu vì sao static initializer chỉ chạy một lần cho một class do một class loader định nghĩa, trong khi constructor chạy theo mỗi lần tạo đối tượng; vì sao `new` có thể kích hoạt static initialization trước constructor; và vì sao lỗi trong static initializer có thể khiến những lần sử dụng lớp sau đó thất bại với `NoClassDefFoundError`.

## 1. Hai giai đoạn khởi tạo khác nhau

JVM có quá trình khởi tạo lớp và quá trình tạo đối tượng. Chúng liên quan nhưng không đồng nhất:

| Đặc điểm | `<clinit>` | `<init>` |
|---|---|---|
| Mục tiêu | Khởi tạo trạng thái `static` của class hoặc interface. | Khởi tạo trạng thái instance của một đối tượng. |
| Nguồn trong Java | Các biểu thức khởi tạo trường `static` không phải hằng compile-time và các khối `static`. | Các constructor được khai báo trong class. |
| Phạm vi | Mỗi class/interface được định nghĩa bởi một class loader có quá trình initialization riêng. | Chạy theo chuỗi constructor khi tạo từng đối tượng. |
| Số lượng trong class file | Tối đa một `<clinit>`; có thể không có nếu không cần mã khởi tạo static. | Có thể có nhiều `<init>` với descriptor khác nhau tương ứng các constructor overload. |
| Descriptor | Luôn là `()V`. | Có tham số tùy constructor và kết thúc bằng `)V`. |
| Cách thực thi | JVM tự gọi trong quá trình class initialization khi có active use. | Bytecode thường gọi bằng `invokespecial` trên đối tượng chưa khởi tạo. |
| Tính kế thừa | Không được kế thừa. | Không được kế thừa; constructor lớp con có thể gọi constructor lớp cha. |

Ví dụ ngắn:

```java
class Account {
    static int createdCount = 0;
    int balance;

    static {
        System.out.println("class initialized");
    }

    Account(int initialBalance) {
        balance = initialBalance;
        createdCount++;
        System.out.println("object constructed");
    }
}
```

`static` block và `createdCount` thuộc trạng thái lớp, nên mã khởi tạo của chúng được đưa vào `<clinit>`. Constructor `Account(int)` được biên dịch thành `<init>(I)V`; mỗi lần tạo `Account` theo constructor đó sẽ chạy chuỗi khởi tạo instance tương ứng.

## 2. `<clinit>`: phương thức khởi tạo class hoặc interface

### 2.1 JVM tạo `<clinit>` từ mã nguồn như thế nào?

`<clinit>` là tên được quy định ở mức class file cho phương thức khởi tạo lớp. Lập trình viên không khai báo trực tiếp một phương thức tên `<clinit>` trong Java. Compiler tổng hợp mã từ:

- Các biểu thức khởi tạo trường `static` cần thực thi lúc class initialization.
- Các khối `static { ... }`.

Các biểu thức và khối này được thực hiện theo thứ tự xuất hiện trong phần thân class hoặc interface. Compiler ghép chúng vào một phương thức `<clinit>` duy nhất. Nếu không có công việc khởi tạo static cần thực thi, class file có thể không chứa `<clinit>`.

Ví dụ:

```java
public class ApplicationSettings {
    static String environment = readEnvironment();

    static {
        System.out.println("loading application settings");
    }

    static int retryLimit = 3;

    private static String readEnvironment() {
        return System.getProperty("app.env", "dev");
    }
}
```

Về mặt khái niệm, compiler tạo một `<clinit>` thực hiện lần lượt việc gọi `readEnvironment()` và gán `environment`, chạy `static` block, rồi gán `retryLimit`. Bytecode chính xác có thể khác theo compiler, nhưng thứ tự quan sát được phải giữ đúng ngữ nghĩa Java.

### 2.2 Chữ ký và đặc điểm của `<clinit>`

Trong class file, `<clinit>` có descriptor `()V`: không nhận tham số và trả về `void`. Nó là phương thức static đặc biệt do JVM quản lý. Nó không phải một API mà mã Java gọi trực tiếp, cũng không xuất hiện như một phương thức thông thường qua reflection.

Một class file có tối đa một `<clinit>`. Khác với constructor, không có overload `<clinit>` vì JVM cần một điểm thực thi duy nhất cho quá trình khởi tạo static của class/interface đó.

### 2.3 Khi nào `<clinit>` được chạy?

Class initialization diễn ra khi JVM cần thực hiện một **active use** theo quy tắc của Java. Những tình huống điển hình gồm:

- Tạo instance của class bằng `new`.
- Gọi một phương thức `static` được khai báo trong class.
- Đọc hoặc ghi trường `static` được khai báo trong class, nếu trường đó không phải compile-time constant theo quy tắc của Java.
- Một số thao tác reflection yêu cầu khởi tạo class, chẳng hạn `Class.forName(name)` với hành vi mặc định `initialize = true`.
- Lớp chứa phương thức `main` được khởi tạo trước khi lời gọi `main` được thực hiện.

Không phải mọi thao tác nhắc đến tên class đều khởi tạo class. Ví dụ, lấy class literal `ApplicationSettings.class` hoặc nạp class mà chưa initialize không tự động đồng nghĩa với việc chạy `<clinit>`. `ClassLoader.loadClass()` thông thường nạp lớp mà chưa yêu cầu khởi tạo.

Với reflection, có thể yêu cầu rõ hành vi này bằng overload ba tham số:

```java
ClassLoader loader = Thread.currentThread().getContextClassLoader();

Class<?> metadataOnly = Class.forName("com.example.Plugin", false, loader);
Class<?> initialized = Class.forName("com.example.Plugin", true, loader);
```

Tham số `false` yêu cầu nạp lớp mà chưa initialize; `true` yêu cầu initialize nếu class chưa được khởi tạo. Điều này hữu ích khi framework quét metadata của plugin nhưng muốn trì hoãn công việc static cho đến lúc plugin thực sự được dùng.

Có một ngoại lệ quan trọng với compile-time constant. Trường `static final` có kiểu primitive hoặc `String` và được khởi tạo bằng constant expression có thể được compiler ghi qua `ConstantValue` và giá trị có thể được nhúng trực tiếp vào mã của lớp sử dụng. Việc đọc hằng như vậy không nhất thiết kích hoạt initialization của lớp khai báo nó.

Ví dụ:

```java
public class Limits {
    static {
        System.out.println("Limits initialized");
    }

    public static final int MAX_USERS = 100; // compile-time constant
    public static final Integer DEFAULT_USERS = Integer.valueOf(10); // không phải constant variable
}
```

Lớp sử dụng `Limits.MAX_USERS` có thể được biên dịch thành lệnh tải hằng số trực tiếp, không cần đọc trường bằng `getstatic`; do đó chỉ truy cập `MAX_USERS` không nhất thiết chạy `<clinit>`. Truy cập `DEFAULT_USERS` là truy cập trường static thông thường và có thể kích hoạt initialization của `Limits`.

### 2.4 Initialization được đồng bộ và chỉ thực hiện một lần

JVM phối hợp các luồng để bảo đảm quá trình initialization của một class/interface được đồng bộ. Một luồng thực hiện `<clinit>`; luồng khác cần sử dụng class trong lúc đó phải chờ cho tới khi initialization hoàn tất hoặc thất bại.

Khi initialization hoàn tất thành công, các luồng sử dụng class sau đó quan sát được trạng thái đã khởi tạo theo các quy tắc memory model. Với cùng một class được định nghĩa bởi cùng một defining class loader, `<clinit>` không được chạy lại mỗi lần tạo object.

Tuy nhiên, nếu hai class loader độc lập cùng định nghĩa một class có cùng binary name, chúng tạo ra hai class identity khác nhau. Mỗi class identity có trạng thái static riêng và quá trình `<clinit>` riêng. Vì vậy, câu nói “static initializer chạy một lần” phải hiểu là một lần cho mỗi class được định nghĩa, không phải một lần tuyệt đối trên toàn bộ tiến trình.

### 2.5 Khởi tạo đệ quy và phụ thuộc vòng

Một static initializer có thể dùng class khác, trong khi class đó lại cần class đầu tiên. Nếu cùng một luồng quay lại class đang được chính nó initialize, JVM không chạy lại `<clinit>` lần thứ hai. Tuy nhiên, luồng có thể đọc các trường đang ở trạng thái mặc định hoặc mới chỉ được gán một phần.

```java
class First {
    static int value = Second.value + 1;
}

class Second {
    static int value = First.value + 1;
}
```

Kết quả phụ thuộc class nào được active use đầu tiên và thứ tự các phép gán trong quá trình initialization. Không nên thiết kế static initializer dựa trên giả định rằng một class phụ thuộc vòng sẽ luôn có đầy đủ giá trị đã tính xong.

Ngoài ra, class initialization được đồng bộ theo từng class. Nếu hai luồng khởi tạo hai class khác nhau rồi mỗi `<clinit>` chờ class còn lại, ứng dụng có thể rơi vào deadlock khởi tạo lớp. Hạn chế gọi code phức tạp hoặc chờ tài nguyên/luồng khác bên trong static initializer để giảm rủi ro này.

## 3. `<init>`: phương thức khởi tạo instance

### 3.1 Constructor trong mã nguồn trở thành `<init>`

Trong Java, constructor có tên trùng với tên class và không khai báo kiểu trả về. Trong class file, mọi constructor được biểu diễn bằng phương thức đặc biệt tên `<init>`. Descriptor ghi các tham số constructor và kiểu trả về `V`.

Ví dụ:

```java
public class User {
    private final String name;
    private int age;

    public User(String name) {
        this(name, 18);
    }

    public User(String name, int age) {
        this.name = name;
        this.age = age;
    }
}
```

Class file có hai phương thức constructor với dạng descriptor:

| Constructor Java | Tên method trong class file | Descriptor |
|---|---|---|
| `User(String)` | `<init>` | `(Ljava/lang/String;)V` |
| `User(String, int)` | `<init>` | `(Ljava/lang/String;I)V` |

Cùng tên `<init>` nhưng descriptor khác nhau nên chúng là các method entry riêng. Constructor không được kế thừa như method thông thường. Nếu class không khai báo constructor, compiler có thể sinh constructor mặc định theo quy tắc ngôn ngữ.

### 3.2 `<init>` không phải method static

`<init>` khởi tạo một instance cụ thể, vì vậy nó chạy trên một object đang ở trạng thái chưa khởi tạo. Trong bytecode, constructor được gọi bằng `invokespecial`, thường sau `new` và `dup`:

```text
new           User
dup
ldc           "An"
invokespecial User.<init>:(Ljava/lang/String;)V
```

Đây là dạng minh họa. `new` yêu cầu JVM khởi tạo class nếu cần, rồi cấp phát object với các trường nhận giá trị mặc định. `dup` giữ một bản tham chiếu để biểu thức tạo object còn có thể trả object sau lời gọi constructor. `invokespecial` gọi constructor trên tham chiếu chưa khởi tạo.

Trong thân constructor, lời gọi `this(...)` hoặc `super(...)` cũng được biên dịch thành `invokespecial` tới một `<init>` khác. JVM verifier theo dõi trạng thái tham chiếu chưa khởi tạo để ngăn việc sử dụng object như một instance hoàn chỉnh trước khi constructor chain hợp lệ hoàn tất.

### 3.3 Thứ tự khởi tạo instance

Khi tạo một object, có thể hình dung các bước chính như sau:

1. JVM bảo đảm class được initialize trước khi thực hiện `new`.
2. Bộ nhớ cho object được cấp phát và các trường instance nhận giá trị mặc định (`0`, `false`, `null`, ...).
3. Constructor chain bắt đầu. Constructor lớp con gọi constructor khác trong cùng class qua `this(...)`, hoặc gọi constructor lớp cha qua `super(...)` (tường minh hoặc ngầm định).
4. Khi constructor chain đi tới constructor gọi `super(...)`, constructor lớp cha và các bước khởi tạo instance của lớp cha được thực hiện trước khi quay lại phần còn lại của constructor lớp con.
5. Các instance field initializer và instance initializer block của class được thực hiện theo thứ tự văn bản, sau khi constructor lớp cha hoàn tất và trước phần thân còn lại của constructor đó.
6. Phần thân constructor tiếp tục chạy.

Với constructor dùng `this(...)`, các initializer của class không chạy lại ở constructor đang delegate. Chúng được thực hiện trong constructor chain tại nhánh cuối cùng gọi constructor lớp cha. Nhờ đó instance initializer chỉ chạy một lần cho mỗi object, không bị lặp theo số constructor overload được nối với nhau.

Ví dụ:

```java
public class InitializationOrder {
    private int first = log("instance field first");

    {
        log("instance initializer block");
    }

    private int second = log("instance field second");

    public InitializationOrder() {
        log("no-arg constructor body");
    }

    public InitializationOrder(boolean delegated) {
        this();
        log("delegating constructor body");
    }

    private static int log(String message) {
        System.out.println(message);
        return 1;
    }
}
```

Khi chạy `new InitializationOrder(true)`, thứ tự thông thường là:

```text
instance field first
instance initializer block
instance field second
no-arg constructor body
delegating constructor body
```

Các field initializer và initializer block được thực thi theo thứ tự xuất hiện trong class. Constructor overload có `this()` gọi constructor không tham số, nên phần khởi tạo instance của class không chạy lại lần thứ hai.

## 4. Thứ tự `<clinit>` và `<init>` khi tạo object

Xét ví dụ đầy đủ:

```java
public class StartupOrder {
    static int staticFirst = log("static field first");

    static {
        log("static initializer block");
    }

    static int staticSecond = log("static field second");

    int instanceFirst = log("instance field first");

    {
        log("instance initializer block");
    }

    int instanceSecond = log("instance field second");

    public StartupOrder() {
        log("constructor body");
    }

    private static int log(String message) {
        System.out.println(message);
        return 1;
    }
}
```

Nếu lần đầu tiên chương trình thực hiện `new StartupOrder()`, class initialization diễn ra trước khi constructor chạy. Thứ tự quan sát được:

```text
static field first
static initializer block
static field second
instance field first
instance initializer block
instance field second
constructor body
```

Sau khi class đã initialize thành công, một lệnh `new StartupOrder()` tiếp theo không chạy lại static initializer. Nó vẫn cấp phát object mới, gán default values và chạy phần khởi tạo instance cùng constructor body cho object mới.

```mermaid
flowchart TD
    A[Active use: new StartupOrder] --> B{Class đã initialize?}
    B -- Chưa --> C["Chạy <clinit> một lần"]
    B -- Rồi --> D[Cấp phát object]
    C --> D
    D --> E[Gán default values cho instance fields]
    E --> F[Constructor chain: super/this]
    F --> G[Instance field initializers và blocks]
    G --> H[Phần thân constructor]
    H --> I[Object được tạo xong]
```

Sơ đồ thể hiện luồng phổ biến khi tạo object bằng Java. Constructor delegation có thể thêm các bước `this(...)` trong chain; instance initializers của một class chỉ được thực hiện ở constructor trong chain gọi constructor lớp cha.

## 5. Khởi tạo superclass và interface

### 5.1 Superclass được initialize trước subclass

Khi một class được initialize, superclass của nó phải được initialize trước. Vì vậy, nếu `Child extends Parent`, việc active use `Child` thường dẫn đến `<clinit>` của `Parent` chạy trước `<clinit>` của `Child`.

Ví dụ:

```java
class Parent {
    static { System.out.println("Parent <clinit>"); }
}

class Child extends Parent {
    static { System.out.println("Child <clinit>"); }
}
```

Lần đầu chạy `new Child()` sẽ in:

```text
Parent <clinit>
Child <clinit>
```

Với instance initialization, constructor lớp cha cũng chạy trước phần initializer và thân constructor của lớp con. Thứ tự này bảo đảm trạng thái nền tảng của object được thiết lập trước khi phần mở rộng của subclass thực hiện công việc.

### 5.2 Quy tắc interface khác class

Khởi tạo interface có quy tắc riêng:

- Khi một interface được initialize, các superinterface của nó không tự động được initialize chỉ vì quan hệ kế thừa.
- Khi một class được initialize, JVM còn phải initialize những superinterface trong hệ phân cấp có khai báo default method theo quy tắc của JVMS/JLS.
- Một interface chỉ được initialize khi có active use của chính interface theo các quy tắc tương ứng; gọi static method của interface là một ví dụ.

Điểm dễ nhầm là initialize một class không đồng nghĩa initialize tất cả interface mà class implements. Với class, các superinterface có default method mới thuộc nhóm được xử lý theo quy tắc khởi tạo. Với interface, initialization không tự lan lên các superinterface.

## 6. Constant variable và thời điểm class initialization

Một trường `static final` không phải lúc nào cũng là compile-time constant. Java chỉ coi một số biến primitive hoặc `String` được khởi tạo bằng constant expression là constant variable.

```java
class FeatureFlags {
    static {
        System.out.println("FeatureFlags initialized");
    }

    static final int RETRY_LIMIT = 5;
    static final String MODE = "safe";
    static final Integer RETRY_LIMIT_BOXED = 5;
    static final int COMPUTED_LIMIT = Integer.parseInt("5");
}
```

| Trường | Compile-time constant? | Truy cập có thể kích hoạt initialization? |
|---|---|---|
| `RETRY_LIMIT` | Có | Không chỉ vì đọc hằng này. Compiler có thể nhúng giá trị vào class dùng nó. |
| `MODE` | Có | Không chỉ vì đọc hằng này. |
| `RETRY_LIMIT_BOXED` | Không; kiểu là `Integer` | Có thể kích hoạt khi truy cập trường. |
| `COMPUTED_LIMIT` | Không; cần gọi method để tính | Có thể kích hoạt khi truy cập trường. |

Điều này có thể tạo ra hành vi bất ngờ khi người vận hành chờ static block chạy ngay sau khi một class khác đọc hằng số. Khi debug, hãy xem bytecode của class sử dụng hằng: nếu giá trị đã được nhúng trực tiếp, sẽ không có `getstatic` tới class khai báo constant.

## 7. Lỗi xảy ra trong quá trình `<clinit>`

### 7.1 `ExceptionInInitializerError`

Nếu mã khởi tạo static ném một throwable không phải `Error`, JVM thường bọc lỗi đó trong `ExceptionInInitializerError` khi báo thất bại của class initialization. Nếu throwable ban đầu là một `Error`, lỗi đó được truyền theo quy tắc tương ứng thay vì bắt buộc bọc trong `ExceptionInInitializerError`.

Ví dụ:

```java
public class BrokenConfiguration {
    static final int PORT = Integer.parseInt("not-a-port");
}
```

Khi class được initialize, `Integer.parseInt` ném `NumberFormatException`. Lỗi này xảy ra trong `<clinit>` và lần active use đầu tiên có thể nhận `ExceptionInInitializerError`, với `NumberFormatException` là nguyên nhân gốc (`cause`).

### 7.2 Class bị đánh dấu erroneous

Nếu class initialization thất bại, class đó được đánh dấu ở trạng thái erroneous đối với defining class loader. JVM không thử chạy lại `<clinit>` như một cơ chế retry mỗi khi ứng dụng truy cập class.

Các lần active use sau có thể thất bại bằng `NoClassDefFoundError`, thường có thông điệp tương tự `Could not initialize class ...`. Điều này giải thích vì sao log đầu tiên chứa `ExceptionInInitializerError` và các request sau lại chứa `NoClassDefFoundError`.

Không nên chỉ xử lý `NoClassDefFoundError` ở request sau mà bỏ qua lỗi đầu tiên. Hãy tìm lần initialization đầu tiên và nguyên nhân gốc trong `cause`.

### 7.3 Tránh công việc dễ thất bại trong static initializer

Static initializer chạy trong quá trình class initialization, có thể được kích hoạt bởi một thao tác tưởng như đơn giản như đọc static field. Nếu `<clinit>` thực hiện I/O, gọi service từ xa, parse cấu hình không đáng tin cậy hoặc phụ thuộc class khác theo vòng, lỗi có thể khiến class không thể sử dụng trong suốt vòng đời class loader.

Một số nguyên tắc thiết kế:

- Chỉ đặt các phép gán static đơn giản, xác định và nhanh trong static initializer.
- Đưa I/O, kết nối mạng và thao tác có thể retry vào bước khởi động ứng dụng có xử lý lỗi rõ ràng.
- Nếu cần lazy initialization, dùng holder idiom hoặc một cơ chế quản lý trạng thái có chủ đích.
- Ghi nhận đầy đủ exception gốc khi initialization thất bại.

Ví dụ holder idiom:

```java
public class ExpensiveService {
    private ExpensiveService() {
        // Khởi tạo instance khi thực sự cần.
    }

    private static class Holder {
        static final ExpensiveService INSTANCE = new ExpensiveService();
    }

    public static ExpensiveService instance() {
        return Holder.INSTANCE;
    }
}
```

Class `Holder` chỉ được initialize khi `instance()` truy cập `Holder.INSTANCE`. Cơ chế class initialization an toàn giữa các luồng giúp thực hiện lazy initialization mà không cần tự viết double-checked locking cho trường hợp đơn giản này.

## 8. Lỗi và rủi ro trong constructor `<init>`

Constructor cũng có thể ném exception. Nếu constructor thất bại, biểu thức tạo object không trả về một instance đã khởi tạo thành công cho caller. Các tài nguyên đã được cấp phát trước khi lỗi xảy ra vẫn cần được giải phóng đúng cách.

Ví dụ:

```java
public class FileSession {
    private final java.io.InputStream input;

    public FileSession(String path) throws java.io.IOException {
        input = new java.io.FileInputStream(path);
        validateHeader(input); // Nếu ném exception, constructor thất bại
    }
}
```

Nếu `validateHeader` ném exception sau khi file đã mở, constructor cần tự đóng stream trước khi ném tiếp, hoặc dùng một cấu trúc quản lý tài nguyên phù hợp để tránh rò rỉ. Không nên cho rằng GC sẽ đóng file vì object không được tạo xong.

Một rủi ro khác là **escape `this` trước khi constructor hoàn tất**. Ví dụ, constructor đăng ký `this` làm listener hoặc đưa `this` vào một static collection trước khi các field cuối cùng được gán. Một luồng khác có thể quan sát object ở trạng thái chưa hoàn chỉnh. Hãy tránh công bố tham chiếu tới `this` cho code bên ngoài trước khi constructor hoàn tất.

## 9. Quan sát `<clinit>` và `<init>` bằng `javap`

Tạo class mẫu:

```java
public class InitProbe {
    static int staticValue = initStatic();
    int instanceValue = initInstance();

    static {
        System.out.println("static block");
    }

    {
        System.out.println("instance block");
    }

    public InitProbe() {
        System.out.println("constructor body");
    }

    public InitProbe(int value) {
        this();
        instanceValue = value;
    }

    static int initStatic() {
        System.out.println("static field initializer");
        return 1;
    }

    int initInstance() {
        System.out.println("instance field initializer");
        return 2;
    }
}
```

Biên dịch và xem bytecode:

```bash
javac -g -d out src/InitProbe.java
javap -classpath out -p -c -v InitProbe
```

Trong output, tìm các method:

- `static {};` là cách `javap` thường hiển thị `<clinit>`. Xem các lệnh gọi `initStatic`, gán `staticValue` bằng `putstatic` và mã từ static block.
- `public InitProbe();` tương ứng `<init>()V`. Xem lệnh `aload_0`, `invokespecial java/lang/Object.<init>`, mã khởi tạo `instanceValue` bằng `putfield`, instance block và constructor body.
- `public InitProbe(int);` tương ứng `<init>(I)V`. Có thể thấy lời gọi `invokespecial InitProbe.<init>:()V` do `this()` tạo ra, rồi phần thân constructor overload tiếp tục chạy.

Tên hiển thị `static {};` là cách trình bày của `javap`; trong class file, tên thực tế là `<clinit>`. Tương tự, constructor hiển thị bằng cú pháp Java nhưng tên method trong class file là `<init>`.

## 10. Bảng so sánh nhanh khi đọc bytecode

| Dấu hiệu | `<clinit>` | `<init>` |
|---|---|---|
| Tên trong class file | `<clinit>` | `<init>` |
| Descriptor mẫu | `()V` | `()V`, `(I)V`, `(Ljava/lang/String;)V`, ... |
| Static? | Có | Không |
| Có tham số? | Không | Có thể có |
| Nguồn mã Java | `static` field initializer và static block | Constructor |
| Bytecode gán field | Thường dùng `putstatic` | Thường dùng `putfield` |
| Lời gọi đặc trưng | JVM điều phối trong class initialization | `invokespecial` trên object chưa khởi tạo |
| Tần suất | Một lần cho mỗi class identity được định nghĩa bởi class loader, nếu có `<clinit>` | Theo từng lần tạo object và constructor chain |
| Lỗi thường thấy | `ExceptionInInitializerError`, các lần sau có thể `NoClassDefFoundError` | Exception/Error từ constructor; object không được trả về như instance hoàn tất |

## 11. Những điểm cần ghi nhớ

- `<clinit>` khởi tạo trạng thái static của class/interface; compiler tạo nó từ static field initializer và static block, với descriptor `()V`.
- `<init>` là biểu diễn trong class file của constructor; có thể overload, có descriptor chứa tham số và luôn kết thúc bằng `)V`.
- `<clinit>` được JVM điều phối khi class initialization được kích hoạt; `<init>` thường được gọi bằng `invokespecial` trên object chưa khởi tạo.
- Class initialization diễn ra một lần cho mỗi class identity/defining class loader; constructor chain chạy cho từng object được tạo.
- `new` kích hoạt class initialization nếu cần trước khi constructor hoàn tất việc tạo instance.
- Static field initializer và static block chạy theo thứ tự văn bản; instance field initializer và instance block chạy theo thứ tự văn bản sau constructor lớp cha và trước phần còn lại của constructor lớp đó.
- `this(...)` nối constructor trong cùng class; initializer của class không chạy lặp lại qua từng constructor được delegate.
- Compile-time constant có thể được nhúng vào class sử dụng và không kích hoạt initialization chỉ vì được đọc.
- Initialization được đồng bộ; lỗi trong `<clinit>` có thể khiến class trở thành erroneous, dẫn đến `ExceptionInInitializerError` ban đầu và `NoClassDefFoundError` ở lần dùng sau.
- Dùng `javap -p -c -v` để phân biệt `<clinit>`, các overload `<init>`, `putstatic`, `putfield` và lời gọi `invokespecial` trong class file.
