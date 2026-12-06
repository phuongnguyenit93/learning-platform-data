# Phân biệt class literal, đọc hằng và truy cập trường tĩnh thông thường

Không phải mọi cách nhắc đến một lớp trong Java đều khiến JVM chạy static initializer của lớp đó. Biểu thức `SomeType.class`, việc đọc một hằng compile-time như `SomeType.MAX_SIZE`, việc đọc một trường static thông thường và lời gọi một static method có thể trông gần giống nhau trong mã nguồn nhưng có hành vi khởi tạo khác nhau.

Sự khác biệt này quan trọng khi thiết kế thư viện, plugin, registry, cấu hình và hệ thống khởi động ứng dụng. Một class literal có thể được dùng để đăng ký kiểu mà chưa chạy mã static của kiểu đó. Một constant variable có thể được compiler nhúng trực tiếp vào caller. Trong khi đó, đọc một static field không phải hằng hoặc gọi static method sẽ kích hoạt initialization của lớp khai báo thành viên theo quy tắc JVM.

Bài học này tập trung vào ba tình huống chính: **class literal**, **đọc constant variable**, và **truy cập static member thông thường**; sau đó mở rộng sang class loading, reflection và thứ tự khởi tạo để giúp xác định chính xác thời điểm mã khởi tạo được chạy.

## 1. Loading, linking và initialization là các bước khác nhau

Khi JVM gặp một kiểu chưa được sử dụng, có thể cần nạp class file, liên kết kiểu và cuối cùng khởi tạo nó. Ba khái niệm không đồng nghĩa:

- **Loading:** tìm bytecode và tạo biểu diễn runtime của class hoặc interface.
- **Linking:** xác minh bytecode, chuẩn bị cấu trúc dữ liệu và phân giải các tham chiếu ký hiệu.
- **Initialization:** thực thi các biểu thức khởi tạo static và static initializer của lớp trong phương thức đặc biệt `<clinit>`.

~~~mermaid
flowchart TD
    A["Yêu cầu sử dụng một kiểu"] --> B["Loading"]
    B --> C["Linking"]
    C --> D["Verification"]
    D --> E["Preparation"]
    E --> F["Resolution"]
    F --> G{"Có yêu cầu initialization?"}
    G -- "Không" --> H["Kiểu đã nạp/liên kết, chưa chạy <clinit>"]
    G -- "Có" --> I["Initialization"]
    I --> J["Chạy static field initializer và static block"]
    J --> K["Tiếp tục thao tác Java"]
~~~

Một class có thể đã được load mà chưa được initialize. Đây chính là trạng thái thường gặp khi dùng class literal hoặc gọi API nạp lớp không yêu cầu khởi tạo.

Không nên suy luận rằng “JVM đã biết lớp” đồng nghĩa “static block của lớp đã chạy”. Nếu cần xác định chính xác, hãy quan sát tác động của static initializer hoặc bật log class initialization.

## 2. Class literal: SomeType.class

Class literal là biểu thức lấy đối tượng `Class` đại diện cho một kiểu:

~~~java
Class<?> type = PaymentService.class;
~~~

Biểu thức `PaymentService.class` cho phép chương trình lấy metadata đại diện cho kiểu `PaymentService`. Nó có thể khiến JVM phải nạp hoặc phân giải kiểu để cung cấp đối tượng `Class`, nhưng **không tự nó khởi tạo PaymentService** và không chạy static initializer của lớp.

Ví dụ:

~~~java
class PaymentService {
    static {
        System.out.println("[init] PaymentService");
    }
}

public class ClassLiteralDemo {
    public static void main(String[] args) {
        System.out.println("before");
        Class<?> type = PaymentService.class;
        System.out.println(type.getName());
        System.out.println("after");
    }
}
~~~

Kết quả dự kiến:

~~~text
before
PaymentService
after
~~~

Dòng `[init] PaymentService` không xuất hiện. Lớp đã được tham chiếu bằng class literal nhưng static initializer chưa chạy.

### 2.1. Class literal không đồng nghĩa với tạo đối tượng

`PaymentService.class` không tương đương với:

~~~java
new PaymentService()
~~~

`new` là một active use và kích hoạt initialization của lớp trước khi tạo instance. Class literal chỉ lấy đối tượng metadata `Class`; nó không tạo instance của `PaymentService`.

### 2.2. Class literal của mảng và kiểu nguyên thủy

Class literal cũng áp dụng cho mảng và kiểu nguyên thủy:

~~~java
Class<?> stringType = String.class;
Class<?> arrayType = String[].class;
Class<?> intType = int.class;
Class<?> voidType = void.class;
~~~

Một số điểm cần nhớ:

- `String[].class` đại diện cho kiểu mảng String.
- Class literal của kiểu mảng không kích hoạt initialization của kiểu phần tử.
- `int.class`, `boolean.class`, `void.class` trả về các đối tượng Class đại diện cho kiểu nguyên thủy hoặc void.
- `T.class` không hợp lệ nếu `T` là type parameter; type variable không có class literal trực tiếp.

Class literal rất hữu ích trong registry, dependency injection, serialization, reflection và API nhận kiểu. Có thể đăng ký `PaymentService.class` mà chưa chạy logic khởi tạo static của PaymentService.

## 3. Đọc constant variable: trường static final có phải lúc nào cũng là hằng?

Không phải mọi trường `static final` đều là compile-time constant. Theo ngôn ngữ Java, một **constant variable** là biến `final` có kiểu nguyên thủy hoặc `String`, được khởi tạo bằng một constant expression.

Ví dụ constant variable:

~~~java
class Limits {
    static final int MAX_RETRIES = 3;
    static final long TIMEOUT_MS = 5_000L;
    static final String REGION = "ap" + "-southeast";
}
~~~

Các trường trên là constant variable vì:

- Có modifier `final`.
- Kiểu là primitive hoặc `String`.
- Giá trị khởi tạo là constant expression có thể tính tại compile time.

Các ví dụ sau **không** phải constant variable:

~~~java
class RuntimeSettings {
    static final Integer RETRIES = 3;             // Integer không phải primitive/String
    static final int PORT = readPort();           // gọi method
    static final String NAME = new String("api"); // tạo object
    static int DEFAULT_SIZE = 128;                 // không có final

    static int readPort() {
        return 8080;
    }
}
~~~

Tên trường có chữ `final` không đủ để kết luận đó là constant variable. Kiểu và biểu thức khởi tạo cũng phải thỏa điều kiện.

### 3.1. Đọc constant variable không kích hoạt initialization

Khi mã khác đọc một constant variable, compiler Java thường thay tham chiếu trường bằng chính giá trị hằng. Caller không cần đọc trường static ở runtime.

~~~java
class Protocol {
    static {
        System.out.println("[init] Protocol");
    }

    public static final int VERSION = 7;
    public static final String NAME = "JVM" + "-Runtime";
}

public class ConstantReadDemo {
    public static void main(String[] args) {
        System.out.println(Protocol.VERSION);
        System.out.println(Protocol.NAME);
    }
}
~~~

Kết quả:

~~~text
7
JVM-Runtime
~~~

Static initializer của `Protocol` không chạy. Caller sử dụng giá trị đã biết tại compile time thay vì thực hiện một lần đọc static field thông thường.

Trong class file, giá trị của constant variable có thể được ghi trong attribute `ConstantValue`. Compiler cũng có thể phát bytecode nạp trực tiếp giá trị, ví dụ `bipush`, `sipush` hoặc `ldc`, thay vì lệnh `getstatic` tham chiếu đến trường.

### 3.2. Hằng String cũng có thể là constant variable

Biểu thức nối chuỗi chỉ gồm các hằng compile-time vẫn có thể là constant expression:

~~~java
static final String SERVICE = "order" + "-" + "api";
~~~

Ngược lại, các biểu thức cần gọi method hoặc tạo đối tượng không phải constant expression:

~~~java
static final String SERVICE = System.getProperty("service.name");
static final String LABEL = new String("order-api");
~~~

Dù kết quả cuối cùng có vẻ là một chuỗi cố định, hai biểu thức này được đánh giá trong runtime và không phải constant variable.

### 3.3. Đọc static final không phải constant variable sẽ kích hoạt initialization

Ví dụ:

~~~java
class FeatureFlags {
    static {
        System.out.println("[init] FeatureFlags");
    }

    static final Integer ENABLED = 1;
    static final int LIMIT = loadLimit();

    private static int loadLimit() {
        System.out.println("[init] loadLimit");
        return 20;
    }
}

public class NonConstantReadDemo {
    public static void main(String[] args) {
        System.out.println(FeatureFlags.ENABLED);
    }
}
~~~

Kết quả:

~~~text
[init] FeatureFlags
[init] loadLimit
1
~~~

`ENABLED` là `static final`, nhưng kiểu `Integer` là kiểu tham chiếu nên không phải constant variable. Đọc trường này kích hoạt initialization của `FeatureFlags`. Trong quá trình đó, static block và các initializer khác của lớp được thực thi theo thứ tự văn bản.

## 4. Truy cập trường static thông thường

Đọc hoặc ghi một trường static không phải constant variable là một active use. Trước khi thao tác, JVM bảo đảm lớp hoặc interface thực sự khai báo trường đã được initialize.

Ví dụ:

~~~java
class DatabaseConfig {
    static {
        System.out.println("[init] DatabaseConfig");
    }

    static int poolSize = 10;
}

public class StaticFieldDemo {
    public static void main(String[] args) {
        System.out.println(DatabaseConfig.poolSize);
        DatabaseConfig.poolSize = 20;
    }
}
~~~

Lần đọc đầu tiên `DatabaseConfig.poolSize` kích hoạt initialization. Lần ghi tiếp theo không chạy lại static initializer vì một lớp chỉ được initialize một lần cho mỗi class identity trong JVM.

### 4.1. Đọc field và ghi field đều có thể kích hoạt

Hai thao tác đều là active use nếu field không phải constant variable:

~~~java
int size = DatabaseConfig.poolSize; // getstatic
DatabaseConfig.poolSize = 30;       // putstatic
~~~

Trong bytecode, các thao tác thường tương ứng với `getstatic` và `putstatic`. Khi thực thi một trong các lệnh này, JVM kiểm tra trạng thái initialization của lớp khai báo field.

### 4.2. Truy cập field qua tên subclass

Một static field có thể được truy cập bằng tên lớp con nếu field được kế thừa:

~~~java
class ParentConfig {
    static {
        System.out.println("[init] ParentConfig");
    }

    static int VALUE = 10;
}

class ChildConfig extends ParentConfig {
    static {
        System.out.println("[init] ChildConfig");
    }
}

public class InheritedStaticFieldDemo {
    public static void main(String[] args) {
        System.out.println(ChildConfig.VALUE);
    }
}
~~~

Kết quả:

~~~text
[init] ParentConfig
10
~~~

`VALUE` được khai báo trong `ParentConfig`. Việc viết `ChildConfig.VALUE` không làm `ChildConfig` được initialize; JVM initialize lớp thực sự khai báo trường là `ParentConfig`.

Đây là quy tắc dễ nhầm: class name đứng trước dấu chấm trong source không nhất thiết là lớp được initialize. Hãy xác định nơi field được khai báo.

## 5. Gọi static method cũng kích hoạt initialization

Khi một static method được gọi lần đầu, JVM initialize lớp khai báo phương thức trước khi thực hiện lời gọi.

~~~java
class Metrics {
    static {
        System.out.println("[init] Metrics");
    }

    static void report() {
        System.out.println("[call] report");
    }
}

public class StaticMethodDemo {
    public static void main(String[] args) {
        Metrics.report();
    }
}
~~~

Kết quả:

~~~text
[init] Metrics
[call] report
~~~

Nếu một static method được kế thừa và được gọi qua tên subclass, lớp thực sự khai báo phương thức là lớp được initialize theo quy tắc active use. Tương tự field, hãy xác định declaration owner thay vì chỉ nhìn qualifier trong source.

## 6. Các active use phổ biến

Theo quy tắc initialization của Java, một class thường được initialize ngay trước lần đầu xảy ra một trong các active use sau:

1. Tạo instance của lớp bằng `new`.
2. Gọi một static method được khai báo trong lớp.
3. Gán một static field được khai báo trong lớp.
4. Đọc một static field được khai báo trong lớp nếu field đó không phải constant variable.
Với interface, cần chú ý quy tắc riêng về việc initialize interface và các superinterface.

Ngoài các active use trong mã Java, một số API cũng yêu cầu JVM initialize lớp. Ví dụ, `Class.forName(name)` mặc định initialize lớp; overload có tham số boolean cho phép yêu cầu nạp mà chưa initialize.

Các hoạt động sau tự thân không phải active use:

- Dùng `SomeType.class`.
- Đọc constant variable.
- Gọi `ClassLoader.loadClass(name)` để nạp lớp.
- Gọi `Class.forName(name, false, loader)`.
- Lấy một số metadata reflection như danh sách field hoặc method mà chưa đọc/invoke thành viên static.

Các API reflection cụ thể có thể kích hoạt initialization khi thực sự truy cập static field, gọi static method hoặc tạo instance. Vì vậy, hãy phân biệt việc lấy metadata với việc thực hiện thao tác trên thành viên.

## 7. Class.forName và ClassLoader.loadClass

Hai API thường bị nhầm khi điều tra class initialization:

### Class.forName(String)

~~~java
Class<?> type = Class.forName("com.example.Plugin");
~~~

Overload một tham số tương đương với yêu cầu nạp lớp và initialize lớp. Nếu static initializer có side effect, nó có thể chạy ngay trong lời gọi này.

### Class.forName(String, boolean, ClassLoader)

~~~java
Class<?> type = Class.forName(
    "com.example.Plugin",
    false,
    pluginClassLoader
);
~~~

Tham số `initialize=false` yêu cầu nạp lớp mà không initialize. Đây là lựa chọn hữu ích khi framework muốn kiểm tra kiểu, annotation hoặc metadata trước khi quyết định có thực sự tạo instance hay không.

Nếu truyền `true`, JVM initialize lớp:

~~~java
Class<?> type = Class.forName(
    "com.example.Plugin",
    true,
    pluginClassLoader
);
~~~

### ClassLoader.loadClass

~~~java
Class<?> type = pluginClassLoader.loadClass("com.example.Plugin");
~~~

`ClassLoader.loadClass(String)` thông thường nạp lớp mà không initialize. Class loader có thể resolve lớp theo tham số nội bộ, nhưng resolution/linking không đồng nghĩa với initialization.

### Bảng so sánh

| Thao tác | Có thể load/resolve? | Tự kích hoạt initialization? |
|---|---|---|
| `Plugin.class` | Có, nếu cần để lấy Class object | Không |
| `Class.forName("Plugin")` | Có | Có |
| `Class.forName("Plugin", false, loader)` | Có | Không |
| `Class.forName("Plugin", true, loader)` | Có | Có |
| `loader.loadClass("Plugin")` | Có | Không |
| `new Plugin()` | Có | Có |
| `Plugin.staticMethod()` | Có | Có |
| Đọc static non-constant field | Có | Có |
| Đọc constant variable | Thường không cần field access runtime | Không |

Tên lớp trong ví dụ là tên đầy đủ theo binary name, ví dụ `com.example.Plugin`.

## 8. Reflection: lấy metadata và thực sự truy cập thành viên

Reflection cho phép chương trình xem cấu trúc lớp lúc runtime. Nhưng không phải mọi thao tác reflection đều initialize lớp.

Ví dụ lấy metadata:

~~~java
Class<?> type = Class.forName(
    "com.example.Report",
    false,
    Thread.currentThread().getContextClassLoader()
);

var fields = type.getDeclaredFields();
var methods = type.getDeclaredMethods();
~~~

Việc lấy danh sách field hoặc method không tự động tương đương với gọi static method hoặc đọc static field. Nó chủ yếu truy xuất metadata.

Ngược lại, truy cập giá trị static field bằng reflection sẽ initialize lớp khai báo field nếu chưa được initialize:

~~~java
var field = type.getDeclaredField("DEFAULT_LIMIT");
field.setAccessible(true);
Object value = field.get(null); // static field: có thể kích hoạt initialization
~~~

`Field.get(null)` dùng `null` làm receiver vì field là static. Đây là thao tác đọc giá trị thật của trường, khác với việc chỉ lấy đối tượng `Field`.

Gọi static method bằng reflection cũng có thể kích hoạt initialization:

~~~java
var method = type.getDeclaredMethod("start");
method.invoke(null);
~~~

Tạo instance qua `Constructor.newInstance()` cũng yêu cầu class được initialize trước khi constructor thực thi.

## 9. Trường hợp đặc biệt với interface

Interface có thể khai báo field và static method. Interface không cho phép viết static initializer block như class, nhưng các biểu thức khởi tạo field có thể được compiler đặt vào phương thức `<clinit>`. Các field khai báo trong interface mặc định là `public static final`, nhưng không phải field nào cũng là constant variable.

Ví dụ:

~~~java
interface RuntimeOptions {
    int FIXED_LIMIT = 5; // constant variable
    Integer DYNAMIC_LIMIT = loadLimit(); // không phải constant variable

    static Integer loadLimit() {
        System.out.println("[init] RuntimeOptions");
        return 50;
    }
}
~~~

Đọc `RuntimeOptions.FIXED_LIMIT` không initialize interface vì đây là constant variable. Đọc `RuntimeOptions.DYNAMIC_LIMIT` sẽ initialize interface.

Một khác biệt quan trọng:

- Initialize một class có thể kéo theo initialize superclass và các superinterface có khai báo default method theo quy tắc JVM.
- Initialize một interface không tự động initialize các superinterface của nó.

Interface chỉ có abstract method và constant không nhất thiết được initialize chỉ vì một class triển khai interface đó được initialize. Quy tắc này tránh khởi tạo hàng loạt interface chỉ vì quan hệ `implements`.

## 10. Thứ tự khởi tạo của class và superclass

Khi một class được initialize, JVM đảm bảo superclass của nó đã được initialize trước. Các superinterface có default method cũng được xử lý theo thứ tự đặc tả.

Ví dụ:

~~~java
class Base {
    static {
        System.out.println("[init] Base");
    }
}

class Derived extends Base {
    static {
        System.out.println("[init] Derived");
    }
}

public class OrderDemo {
    public static void main(String[] args) {
        new Derived();
    }
}
~~~

Kết quả:

~~~text
[init] Base
[init] Derived
~~~

Khi tạo instance Derived, JVM initialize Base trước rồi mới initialize Derived. Constructor của các lớp sẽ được thực thi sau khi initialization cần thiết hoàn tất.

## 11. Constant variable và binary compatibility

Vì compiler có thể nhúng giá trị constant variable vào class caller, thay đổi giá trị hằng trong thư viện không tự động cập nhật các caller đã biên dịch trước đó.

Giả sử thư viện phiên bản 1:

~~~java
public class ApiVersion {
    public static final int LEVEL = 1;
}
~~~

Caller:

~~~java
public class Client {
    public static void main(String[] args) {
        System.out.println(ApiVersion.LEVEL);
    }
}
~~~

Sau đó thư viện được thay bằng phiên bản 2:

~~~java
public class ApiVersion {
    public static final int LEVEL = 2;
}
~~~

Nếu chỉ thay JAR thư viện mà không biên dịch lại Client, Client cũ có thể vẫn in `1` vì giá trị đã được compiler nhúng vào bytecode. Biên dịch lại Client sẽ nhúng giá trị mới `2`.

Đây là lý do constant public trong API cần được thiết kế cẩn thận. Nếu giá trị cần thay đổi theo cấu hình hoặc cần được đọc động, có thể dùng static method:

~~~java
public class ApiVersion {
    public static int level() {
        return Configuration.currentLevel();
    }
}
~~~

Lời gọi method không bị inline như constant variable theo quy tắc ngôn ngữ, dù JIT vẫn có thể tối ưu dựa trên runtime.

## 12. Quan sát sự khác nhau bằng javap

Hãy tạo ví dụ:

~~~java
class RuntimeInfo {
    static {
        System.out.println("[init] RuntimeInfo");
    }

    static final int BUILD = 42;
    static final String LABEL = "runtime" + "-demo";
    static final Integer RETRIES = 3;
    static int timeout = 500;

    static int defaultTimeout() {
        return timeout;
    }
}

public class AccessKinds {
    public static void main(String[] args) {
        System.out.println(RuntimeInfo.class.getName());
        System.out.println(RuntimeInfo.BUILD);
        System.out.println(RuntimeInfo.LABEL);
        System.out.println(RuntimeInfo.RETRIES);
        System.out.println(RuntimeInfo.timeout);
        System.out.println(RuntimeInfo.defaultTimeout());
    }
}
~~~

Biên dịch:

~~~bash
javac -g AccessKinds.java
~~~

Xem bytecode của caller:

~~~bash
javap -c -v -p AccessKinds
~~~

Các thao tác đáng chú ý:

| Mã nguồn | Bytecode caller thường thấy | Initialization của RuntimeInfo? |
|---|---|---|
| `RuntimeInfo.class` | Nạp class literal bằng lệnh liên quan đến `ldc` | Không |
| `RuntimeInfo.BUILD` | Nạp trực tiếp số 42, ví dụ `bipush` | Không |
| `RuntimeInfo.LABEL` | Nạp trực tiếp String constant bằng `ldc` | Không |
| `RuntimeInfo.RETRIES` | `getstatic` | Có |
| `RuntimeInfo.timeout` | `getstatic` | Có |
| `RuntimeInfo.defaultTimeout()` | `invokestatic` | Có |

Lệnh chính xác có thể thay đổi theo compiler, phiên bản JDK và cách biểu thức được tối ưu. Điều cần tìm là caller có tham chiếu đến field/method ở runtime hay compiler đã thay thế biểu thức bằng giá trị constant.

Để xem thông tin constant value và initializer của lớp:

~~~bash
javap -v -p RuntimeInfo
~~~

Trong output, có thể thấy:

- Attribute `ConstantValue` trên các constant variable.
- Phương thức `<clinit>` chứa static block và các biểu thức khởi tạo không phải constant.
- Descriptor và bytecode của static method.

## 13. Quan sát thời điểm initialize bằng unified logging

Trên HotSpot, có thể bật log nạp và khởi tạo lớp:

~~~bash
java -Xlog:class+load=info,class+init=info AccessKinds
~~~

`class+load` cho biết lớp được nạp từ nguồn nào. `class+init` ghi nhận hoạt động initialization. Khi so sánh với output chương trình, có thể xác định class literal hoặc constant read không gây initialization, còn truy cập static field thông thường sẽ xuất hiện ở thời điểm thích hợp.

Nếu log quá nhiều, hãy lọc theo tên lớp hoặc dùng mức log phù hợp. Tag và mức chi tiết được hỗ trợ phụ thuộc JVM; có thể xem danh sách bằng:

~~~bash
java -Xlog:help
~~~

Đối với tiến trình đang chạy, có thể dùng `jcmd` để lấy thông tin runtime:

~~~bash
jcmd -l
jcmd <pid> VM.classloader_stats
~~~

Các lệnh này giúp xác định class loader và số lượng lớp, nhưng không phải API tổng quát để hỏi trạng thái initialized của mọi class. Để kiểm chứng hành vi, log class initialization hoặc ví dụ có static side effect thường rõ ràng hơn.

## 14. Initialization chỉ chạy một lần và có đồng bộ

Với một class identity cụ thể trong JVM, initialization chỉ được thực hiện một lần. JVM phối hợp các luồng để bảo đảm không có hai luồng đồng thời chạy static initializer của cùng lớp.

Nếu nhiều luồng cùng lúc truy cập một active use:

- Một luồng thực hiện initialization.
- Các luồng khác chờ cho đến khi initialization hoàn tất.
- Sau khi thành công, các luồng tiếp tục sử dụng lớp đã initialize.

Initialization có thể tái nhập trên cùng luồng. Nếu static initializer trực tiếp hoặc gián tiếp tham chiếu lại lớp đang initialize, JVM áp dụng quy tắc reentrant initialization thay vì chạy lại initializer lần thứ hai.

### Initialization thất bại

Nếu static initializer ném ngoại lệ:

- Nếu lỗi ban đầu không phải một đối tượng `Error`, JVM thường bọc nó trong `ExceptionInInitializerError`.
- Nếu lỗi ban đầu là `Error`, lỗi đó có thể được truyền ra trực tiếp.
- Lớp được đánh dấu ở trạng thái erroneous; các lần active use sau có thể nhận `NoClassDefFoundError`.

Ví dụ:

~~~java
class BrokenConfig {
    static {
        if (System.getProperty("config.path") == null) {
            throw new IllegalStateException("Missing config.path");
        }
    }
}
~~~

Nếu lần đầu truy cập một static member khiến initialization thất bại, các lần truy cập sau không chạy lại static block như thể bắt đầu từ đầu. Cần tìm lỗi gốc trong lần initialize đầu tiên.

## 15. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| `SomeType.class` initialize lớp | Class literal lấy đối tượng Class; không tự chạy static initializer. |
| Mọi `static final` đều là constant | Chỉ final primitive/String được khởi tạo bằng constant expression mới là constant variable. |
| Đọc hằng luôn dùng `getstatic` | Compiler thường nhúng giá trị constant vào caller. |
| Đọc static field qua subclass initialize subclass | JVM initialize lớp thực sự khai báo field. |
| `ClassLoader.loadClass` luôn initialize | Nạp lớp và initialize là hai bước khác nhau; loadClass thông thường không initialize. |
| `Class.forName(name)` giống loadClass | Overload một tham số initialize lớp; overload có cờ boolean cho phép chọn. |
| Lấy metadata reflection luôn chạy static block | Lấy metadata khác với đọc static field, gọi static method hoặc tạo instance. |
| Interface luôn initialize cùng class triển khai | Class initialization chỉ kéo theo các superinterface có default method theo quy tắc JVM; interface init không tự init superinterface. |

## Ghi nhớ

`SomeType.class` lấy đối tượng metadata của kiểu mà không chạy static initializer. Đọc một constant variable — final primitive hoặc String được khởi tạo bằng constant expression — thường được compiler nhúng trực tiếp vào caller nên không kích hoạt initialization của lớp khai báo. Đọc hoặc ghi static field thông thường, gọi static method hay tạo instance là active use và kích hoạt initialization của lớp khai báo thành viên theo quy tắc Java.

Khi điều tra vì sao static block chạy sớm hoặc chưa chạy, hãy xác định biểu thức thực tế, kiểm tra field có phải constant variable hay không, xác định lớp thật sự khai báo thành viên, rồi quan sát bytecode bằng `javap -c -v` và log `class+init`. Phân biệt rõ loading, linking và initialization sẽ giúp tránh các giả định sai về thời điểm side effect xảy ra.
