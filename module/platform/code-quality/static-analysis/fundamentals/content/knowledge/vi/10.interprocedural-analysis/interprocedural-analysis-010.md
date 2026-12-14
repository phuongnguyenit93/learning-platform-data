# Giới hạn của reflection, nạp lớp động và lời gọi qua mã native

## 1. Tại sao phân tích liên phương thức có thể mất dấu một lời gọi?

Trong Java, một phương thức hiếm khi hoạt động độc lập: dữ liệu đi qua tham số, giá trị trả về, trường đối tượng và nhiều lời gọi. **Phân tích liên phương thức (interprocedural analysis)** kết nối thông tin giữa các phương thức để phát hiện lỗi hoặc nguy cơ bảo mật không nằm trọn trong một thân hàm. Nó thường dựa trên **đồ thị lời gọi (call graph)**, phân giải kiểu, phân tích luồng điều khiển và luồng dữ liệu, hoặc các **tóm tắt phương thức (method summaries)**.

Với lời gọi trực tiếp, việc dựng quan hệ gọi thường tương đối rõ:

```java
class Processor {
    static String normalize(String value) {
        return value.trim();
    }

    static int length(String input) {
        return normalize(input).length();
    }
}
```

Trong `length`, công cụ thấy lời gọi `normalize(input)` và có thể theo dữ liệu `input` vào thân `normalize`. Nếu `input == null`, `trim()` có thể ném `NullPointerException`. Tuy nhiên, chương trình Java còn có thể chọn phương thức **dựa trên chuỗi tại thời điểm chạy**, nạp mã **không có trong tập lớp ban đầu**, hoặc chuyển sang **thư viện native** mà bộ phân tích Java không nhìn thấy thân hàm.

Ví dụ:

```java
Class<?> type = Class.forName(className);
Object handler = type.getDeclaredConstructor().newInstance();
type.getMethod("handle", String.class).invoke(handler, input);
```

Nếu `className` chỉ biết lúc chạy, chỉ nhìn vào mã nguồn này không đủ để xác định lớp nào sẽ được khởi tạo và thân `handle` nào sẽ thực thi. **`invoke` là lời gọi API reflection**, không phải đích nghiệp vụ thực sự cuối cùng.

Bài **Giới hạn của reflection, nạp lớp động và lời gọi qua mã native** thuộc chương **Liên phương thức** của module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. Bài giải thích vì sao các công cụ phân tích tĩnh Java cần mô hình đặc biệt cho reflection, class loading và JNI/native; những điểm nào có thể gây **false negative** (bỏ sót lỗi) hoặc **false positive** (cảnh báo sai); và cách đọc cảnh báo khi dùng công cụ trong IDE, build hoặc CI.

**Mục tiêu:** sau bài học, bạn có thể phân biệt lời gọi trực tiếp với lời gọi khó phân giải, mô tả tác động của class loader và native method lên call graph, chỉ ra giả định *closed-world/open-world*, và xây quy trình điều tra những cảnh báo liên phương thức không đủ chứng cứ.

## 2. Ôn lại call graph và những giả định về phạm vi chương trình

### 2.1. Đỉnh và cạnh của đồ thị lời gọi

Trong một **call graph**, đỉnh thường là phương thức (hoặc cặp *phương thức–ngữ cảnh* với phân tích nhạy ngữ cảnh), còn cạnh cho biết một vị trí gọi có thể chuyển điều khiển đến phương thức đích nào. Với lời gọi ảo, một call site có thể có **nhiều đích khả dĩ**.

```java
interface Filter {
    String apply(String value);
}

class TrimFilter implements Filter {
    public String apply(String value) { return value.trim(); }
}

class UpperFilter implements Filter {
    public String apply(String value) { return value.toUpperCase(); }
}

static String run(Filter filter, String input) {
    return filter.apply(input);
}
```

Không cần reflection, lời gọi `filter.apply(input)` đã có thể tới `TrimFilter.apply` hoặc `UpperFilter.apply`, tùy đối tượng thực tế. Bộ phân tích có thể dùng **Class Hierarchy Analysis (CHA)**, **Rapid Type Analysis (RTA)** hoặc **points-to/alias analysis** để xây tập đích. Tập quá rộng làm thêm đường không xảy ra; tập quá hẹp làm bỏ sót đường thật.

```mermaid
flowchart TD
    A["run(Filter, String)"] --> B["filter.apply(input)"]
    B -. "đích có thể" .-> C["TrimFilter.apply"]
    B -. "đích có thể" .-> D["UpperFilter.apply"]
```

Reflection, nạp lớp động và native làm bài toán khó hơn vì danh sách đích **có thể không xác định hoàn toàn từ các khai báo và bytecode đã biết**.

### 2.2. Closed-world và open-world

| Giả định | Nghĩa thực dụng | Hệ quả đối với phân tích |
| --- | --- | --- |
| **Closed-world** | Tập lớp, phương thức và các cách tạo đối tượng liên quan được xem là đã biết đầy đủ. | Dễ giới hạn call graph và chứng minh thuộc tính hơn, **nếu giả định đúng**. |
| **Open-world** | Code mới có thể xuất hiện khi chạy qua plugin, loader, reflection, cấu hình hoặc môi trường. | Phải dự phòng những đích chưa thấy; khó khẳng định không còn đích gọi nào khác. |

Một dự án có đầy đủ source cho ứng dụng **chưa chắc closed-world**: có thể còn thư viện JAR chỉ có bytecode, plugin được phát hiện qua `ServiceLoader`, cấu hình DI, lớp tải theo tên hoặc thư viện native. Ngược lại, một hệ thống có cơ chế phát hiện plugin nhưng triển khai bị giới hạn bởi cấu hình đóng và đã cung cấp toàn bộ artifact cho analyzer **có thể** phân tích chính xác hơn.

**Điểm quan trọng:** *có thể gọi* khác *chắc chắn được gọi*. Khi một cạnh chỉ là xấp xỉ, đừng coi nó là đường thực thi đã được chứng minh khả thi. Một kết luận “không có đường tới sink” cũng cần kiểm tra xem analyzer có bỏ qua đích chưa biết hay không.

## 3. Reflection: tên phương thức không còn là lời gọi tĩnh trực tiếp

**Reflection** cung cấp API như `Class`, `Method`, `Constructor`, `Field` trong `java.lang.reflect`. Chương trình có thể tra cứu lớp, lấy phương thức và gọi nó bằng đối tượng `Method` ở thời điểm chạy.

```java
import java.lang.reflect.Method;

class Commands {
    public void ping(String message) {
        System.out.println(message);
    }
}

class ReflectionDemo {
    static void invokePing() throws ReflectiveOperationException {
        Class<?> clazz = Commands.class;
        Object instance = clazz.getDeclaredConstructor().newInstance();
        Method method = clazz.getMethod("ping", String.class);
        method.invoke(instance, "hello");
    }
}
```

Ở ví dụ này, lớp, tên phương thức và kiểu tham số đều là **hằng được chỉ rõ**, nên một analyzer có hỗ trợ reflection phù hợp có thể nối call site `Method.invoke` đến `Commands.ping(String)`. Nhưng Java **không yêu cầu** mọi analyzer phải thực hiện phép nối này. Một bộ dò lời gọi chỉ tìm opcode `invokevirtual` trực tiếp tới `Commands.ping` sẽ không nhìn thấy nó.

### 3.1. Tên lớp và tên phương thức có thể đến từ đầu vào

```java
import java.lang.reflect.Method;

static Object invokeConfigured(String className, String methodName, String argument)
        throws ReflectiveOperationException {
    Class<?> clazz = Class.forName(className);
    Object target = clazz.getDeclaredConstructor().newInstance();
    Method method = clazz.getMethod(methodName, String.class);
    return method.invoke(target, argument);
}
```

Khi `className` và `methodName` là tham số chưa bị ràng buộc, **tập phương thức đích** có thể rất lớn hoặc phụ thuộc vào lớp được tải khi chạy. Phân tích theo luồng chuỗi (*string analysis*) có thể giúp khôi phục một tập hữu hạn:

```java
String name = enabled ? "example.SafeHandler" : "example.FastHandler";
Class<?> type = Class.forName(name);
```

Nếu analyzer biết hai tên này, có classpath phù hợp và hiểu ngữ nghĩa `Class.forName`, nó có thể thử nối tới hai lớp đã nêu. Trường hợp `name` đọc từ file cấu hình, mạng hoặc biến môi trường thì không thể tự suy ra các giá trị hợp lệ nếu không có mô hình/config tương ứng.

### 3.2. Vì sao chỉ dò `Method.invoke` là chưa đủ?

Mỗi bước reflection có những điều kiện riêng:

1. **Tìm lớp:** tên lớp cần tồn tại và loader phù hợp; việc tải/khởi tạo có thể có tác dụng phụ.
2. **Chọn constructor:** kiểu tham số, khả năng truy cập và quy tắc khởi tạo phải phù hợp.
3. **Chọn method:** `getMethod` tìm các phương thức `public` phù hợp tên và kiểu tham số được cung cấp; `getDeclaredMethod` tìm trên lớp được chỉ định, không tìm theo cách tương tự qua toàn bộ hệ kế thừa.
4. **Gọi method:** `Method.invoke` thực thi phương thức thông qua reflection; với phương thức instance, đối tượng nhận phải phù hợp, và thực thi có thể chịu quy tắc dispatch tương ứng.
5. **Xử lý lỗi:** lookup hoặc gọi có thể ném ngoại lệ; ngoại lệ do phương thức đích ném thường được bao trong `InvocationTargetException` khi đi qua `Method.invoke`.

Chỉ nhìn vào tên `methodName` mà không biết kiểu tham số có thể nhận nhầm một **overload** khác. Chỉ tìm class tên trùng mà không biết **class loader** cũng có thể nhầm hai định nghĩa lớp khác nhau.

### 3.3. `setAccessible` không phải cách bỏ qua mọi giới hạn module

Một chương trình có thể dùng `getDeclaredMethod` và `setAccessible(true)` hoặc `trySetAccessible()` để thử truy cập thành viên không `public`. Tuy nhiên **strong encapsulation** của hệ module Java và các quy tắc kiểm tra truy cập có thể ngăn thao tác này, làm phát sinh ngoại lệ hoặc trả kết quả không thành công. Vì vậy, analyzer không nên suy ra mọi reflective access đều thành công chỉ vì chương trình gọi `setAccessible`.

Reflection còn có đường **lỗi**: `ClassNotFoundException`, `NoSuchMethodException`, `IllegalAccessException`, `InvocationTargetException`, lỗi khởi tạo lớp và các lỗi liên quan khác. Một CFG liên phương thức muốn suy luận đầy đủ phải xét cả đường trả bình thường và các cạnh ngoại lệ thích hợp.

## 4. Nạp lớp động: code được nhìn thấy vào lúc nào?

Java hỗ trợ nhiều cơ chế lấy `Class` và nạp mã. Một số API dễ nhầm:

| Cơ chế | Điều nó thường làm | Chú ý đối với phân tích |
| --- | --- | --- |
| `Class.forName("pkg.Type")` | Tìm và mặc định khởi tạo lớp được chỉ định theo ngữ nghĩa của overload một tham số. | Có thể kích hoạt **class initializer** (`<clinit>`); tên có thể là chuỗi tính lúc chạy. |
| `Class.forName(name, initialize, loader)` | Cho phép chỉ định loader và có khởi tạo ngay hay không. | `initialize = false` không có nghĩa lớp sẽ không bao giờ khởi tạo về sau. |
| `ClassLoader.loadClass(name)` | Yêu cầu loader tải/trả về một lớp; hành vi khởi tạo không giống mặc định `Class.forName(String)`. | Loader có thể do ứng dụng cung cấp và có quy tắc tìm lớp riêng. |
| `ServiceLoader.load(Service.class)` | Tìm các provider theo cơ chế dịch vụ Java. | Tập provider có thể phụ thuộc module path, classpath, cấu hình và runtime. |
| Loader tùy chỉnh / plugin JAR | Định nghĩa các lớp từ nguồn được cấu hình lúc chạy. | Artifact thực tế có thể vắng mặt khi analyzer chạy. |

Chỉ biết một tên nhị phân như `org.example.Plugin` **chưa chắc xác định duy nhất một lớp runtime**. Trong JVM, danh tính lớp có liên quan đến **tên lớp và defining class loader**. Hai class loader khác nhau có thể định nghĩa hai lớp có cùng tên nhưng không phải cùng kiểu runtime.

### 4.1. Side effect ngay từ việc khởi tạo lớp

```java
class InitExample {
    static {
        System.out.println("InitExample initialized");
    }

    public static void run() {
        System.out.println("run");
    }
}

static void loadAndRun() throws ReflectiveOperationException {
    Class<?> clazz = Class.forName("InitExample");
    clazz.getMethod("run").invoke(null);
}
```

Trong ví dụ, `Class.forName(String)` mặc định có thể kích hoạt khởi tạo lớp, khiến khối `static` chạy **trước** lời gọi `run()`. Công cụ chỉ nối cạnh đến `run` mà bỏ qua `<clinit>` có thể bỏ sót tác dụng phụ, thao tác I/O hoặc lỗi xuất hiện khi khởi tạo lớp.

**Lưu ý về mã minh họa:** `loadAndRun` phải được đặt trong một lớp hợp lệ; các ví dụ code độc lập trong bài có thể cần ghép vào cùng tệp hoặc lớp để thực thi. Trong chương trình có package, chuỗi truyền cho `Class.forName` cần sử dụng tên nhị phân đầy đủ phù hợp.

### 4.2. `ServiceLoader` và plugin

```java
import java.util.ServiceLoader;

interface Exporter {
    void export(String text);
}

class ExportRunner {
    static void run(String text) {
        ServiceLoader<Exporter> providers = ServiceLoader.load(Exporter.class);
        for (Exporter exporter : providers) {
            exporter.export(text);
        }
    }
}
```

Từ lời gọi `Exporter.export(text)`, analyzer nhìn thấy khai báo interface nhưng **chưa đủ** để biết nhà cung cấp nào sẽ được tìm thấy. Tập provider thực tế phụ thuộc cấu hình dịch vụ, JAR/module có mặt khi chạy và class loader. Một ứng dụng có thể còn hỗ trợ cài plugin sau khi build ban đầu; do đó giả định chỉ có các lớp đang nằm trong source tree dễ bỏ sót đường đi thực tế.

Một công cụ mạnh có thể đọc các provider đã khai báo trong những artifact được giao, áp dụng points-to cho đối tượng nhận và liên kết sang thân `export` tương ứng. Tuy nhiên, nếu có plugin chỉ được tải trong môi trường triển khai, phân tích từ repository đơn lẻ không thể tự biết chính xác nó thực hiện điều gì.

### 4.3. Đừng đánh đồng thiếu lớp với đường không thể xảy ra

Giả sử analyzer không tìm thấy `example.SafeExporter` vì JAR provider chưa có trên classpath phân tích. Điều này có thể mang một trong các nghĩa:

- Lớp thật sự không có trong bản triển khai và lời gọi sẽ thất bại.
- Lớp **có ở runtime** nhưng thiếu trong môi trường analyzer.
- Lớp sẽ được tải qua loader hoặc cấu hình khác.
- Chuỗi tên lớp có thể dẫn đến nhiều lớp khác nhau tùy dữ liệu đầu vào.

Vì thế, thông báo *unresolved class* hoặc *unresolved reflective target* không phải bằng chứng rằng đường ứng dụng không thể chạy. Trước khi gắn nhãn **false positive** hoặc **unreachable**, phải xác định classpath, module path, plugin runtime và giả định của bộ phân tích.

## 5. Dynamic proxy, method handle và callback cũng làm call graph khó dựng

Reflection không phải cơ chế duy nhất để chuyển một lời gọi Java đến triển khai chưa xác định ở mã nguồn.

### 5.1. Dynamic proxy chuyển lời gọi qua `InvocationHandler`

```java
import java.lang.reflect.Proxy;

interface Greeter {
    String greet(String name);
}

class ProxyExample {
    static Greeter create() {
        return (Greeter) Proxy.newProxyInstance(
            Greeter.class.getClassLoader(),
            new Class<?>[] { Greeter.class },
            (proxy, method, args) -> "Hello, " + args[0]
        );
    }

    static String run() {
        return create().greet("Lan");
    }
}
```

Từ góc nhìn source, lời gọi `create().greet("Lan")` nhắm đến interface `Greeter`, nhưng đối tượng nhận là **proxy được sinh khi chạy**. Hành vi thực tế của lời gọi đi qua `InvocationHandler.invoke(...)` của proxy. Nếu analyzer không mô hình hóa việc tạo proxy, call graph có thể **thiếu cạnh đến handler**, nơi chứa logic cần kiểm tra.

Không nên suy ra rằng handler luôn chuyển lời gọi đến một `Greeter` cụ thể: trong ví dụ nó **tự tạo chuỗi kết quả**; trong ứng dụng khác nó có thể thực hiện RPC, kiểm tra phân quyền, ghi log, truy xuất dữ liệu hoặc ủy quyền cho đối tượng khác. Các framework AOP/DI cũng có thể tạo lớp proxy tương tự với những cơ chế triển khai khác nhau.

### 5.2. Method handles và `invokedynamic`

Java còn có API `java.lang.invoke.MethodHandle` và các điểm liên kết `invokedynamic` trong bytecode. Chúng có thể xuất hiện trong việc triển khai lambda, method reference, một số cơ chế liên kết động hoặc thư viện runtime.

```java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

class HandleExample {
    public static String echo(String value) {
        return value;
    }

    static String run(String input) throws Throwable {
        MethodHandle handle = MethodHandles.lookup().findStatic(
            HandleExample.class,
            "echo",
            MethodType.methodType(String.class, String.class)
        );
        return (String) handle.invokeExact(input);
    }
}
```

Ở đây đích của handle có thể phân giải từ hằng `HandleExample.class`, tên `echo` và `MethodType`. Nhưng nếu handle được truyền qua nhiều phương thức, lưu trong trường hoặc lựa chọn theo cấu hình, việc xác định đích trở thành một bài toán **data-flow/points-to**. Một analyzer chỉ tìm lời gọi tên `echo` trực tiếp sẽ không tự nhận ra toàn bộ luồng.

**Không đánh đồng `invokedynamic` với reflection hay JNI.** Mỗi cơ chế có quy tắc liên kết khác nhau. `invokedynamic` được liên kết qua bootstrap method và đối tượng `CallSite`; phân tích chính xác cần mô hình hóa cơ chế liên kết được sử dụng. Nhiều lời gọi lambda đơn giản có thể được công cụ hiện đại xử lý tốt, nhưng không có bảo đảm mọi bootstrap động đều được giải đầy đủ.

### 5.3. Callback làm hướng gọi “đảo ngược”

```java
import java.util.function.Consumer;

class CallbackExample {
    static void withValue(Consumer<String> action) {
        action.accept("data");
    }

    static void run() {
        withValue(value -> System.out.println(value.length()));
    }
}
```

Đích của `action.accept` phụ thuộc callback được truyền vào. Nếu callback đăng ký với framework, sự kiện có thể phát sinh sau đó từ code ngoài phạm vi dự án. Khi phân tích chỉ bắt đầu từ `main` hoặc một tập entry point hẹp, các callback nhận từ framework có thể trở thành **điểm vào bổ sung** cần cấu hình hoặc mô hình hóa.

## 6. Lời gọi native: Java biết chữ ký, chưa chắc biết hiệu ứng

**Native method** là phương thức Java có triển khai ngoài thân bytecode Java, thường thông qua **Java Native Interface (JNI)** hoặc một cơ chế tương tác mã ngoại khác. Ở source, có thể nhìn thấy khai báo:

```java
class NativeBridge {
    static {
        System.loadLibrary("samplebridge");
    }

    static native int compute(int value);

    static int run(int value) {
        return compute(value);
    }
}
```

`native` khai báo phương thức nhưng **không có thân Java**. `System.loadLibrary("samplebridge")` yêu cầu runtime nạp thư viện native tương ứng theo quy tắc nền tảng; ví dụ chỉ minh họa, không thể chạy thành công nếu thiếu thư viện đúng tên và cài đặt JNI phù hợp. Ở classfile, một phương thức native có cờ `ACC_NATIVE`; không có chuỗi bytecode Java thực thi thân phương thức đó để công cụ Java thuần túy duyệt tiếp.

Một bộ phân tích tại call site `compute(value)` có thể biết:

- Kiểu tham số và kiểu trả về theo descriptor JVM (ở đây đều là `int`).
- Quan hệ lời gọi từ `run` đến khai báo `NativeBridge.compute`.
- Các ngoại lệ hoặc hành vi được khai báo/diễn giải qua hợp đồng đã được cung cấp.

Nhưng **chỉ từ chữ ký**, nó không thể suy ra chính xác thư viện native có đọc/ghi trường nào, cấp phát bộ nhớ, truy cập tệp hay trả giá trị trong khoảng nào. Nhiều lỗi liên quan đến JNI hoặc thư viện C/C++ có thể không nằm trong phạm vi kiểm tra của công cụ chỉ phân tích bytecode Java.

### 6.1. Native có thể thay đổi trạng thái Java

```java
class Session {
    String token = "ready";
}

class NativeMutator {
    static native void change(Session session);

    static int check(Session session) {
        if (session == null || session.token == null) {
            return 0;
        }
        change(session);
        return session.token.length();
    }
}
```

Nếu native implementation thay đổi `session.token` thành `null` (ví dụ thông qua JNI), `session.token.length()` có thể ném NPE. Lập luận “đã kiểm tra `token != null` trước lời gọi” **không đủ** khi lời gọi có thể sửa trường ấy.

Với một lời gọi thiếu thân và thiếu summary, analyzer có nhiều lựa chọn:

- **Giả định không có tác dụng phụ:** chạy nhanh và nhiều khi chính xác với hàm thật sự thuần, nhưng **không an toàn** nếu native thực tế thay đổi heap.
- **Giả định có thể thay đổi những phần heap có thể truy cập:** bảo thủ hơn, dễ phát sinh cảnh báo do những trạng thái giả.
- **Áp dụng summary/hợp đồng đã kiểm chứng:** có thể cân bằng tốt hơn, nhưng phụ thuộc độ chính xác và phạm vi của summary.

Không có một chính sách mặc định chung cho mọi công cụ. Với mã có JNI, cần đọc hướng dẫn analyzer về *unknown calls*, *side effects* và *native modeling*.

### 6.2. Native có thể gọi ngược vào Java

JNI cung cấp cơ chế tìm lớp/phương thức Java và gọi chúng từ native, ví dụ thông qua các API kiểu `Call<type>Method`. Điều này tạo **cạnh gọi từ native quay lại Java**, dù mã nguồn Java không có lời gọi trực tiếp từ phương thức native đến callback.

```text
Java entry()
  -> NativeBridge.start()          // Java -> native
      -> native code
          -> JavaCallback.onData() // native -> Java
              -> anotherMethod()
```

Nếu call graph chỉ kết nối lời gọi có bytecode Java, nó có thể thấy `start()` nhưng **không thấy `onData()`**. Điều này có thể làm sót cảnh báo trong callback hoặc khiến data-flow không đi tới sink dù runtime thực sự có thể tới.

Ngoài gọi ngược, native có thể duy trì global reference, tạo thread, tương tác hệ thống tệp/network, thay đổi bộ nhớ ngoài heap Java hoặc phát sinh lỗi ở biên JNI. Một analyzer Java thuần túy không mặc nhiên hiểu những hành vi đó.

### 6.3. Native không nhất thiết tương đương “không biết gì”

Một số API native trong JDK hoặc thư viện phổ biến được analyzer **mô hình hóa thủ công**: ví dụ summary về giá trị trả về, ngoại lệ, phép sửa heap hoặc nguồn dữ liệu không tin cậy. Nếu summary nói “đường trả bình thường luôn trả về tham chiếu khác `null`” và hợp đồng đúng, kết quả phân tích nullness có thể chính xác hơn mà không cần xem mã C/C++.

Tuy nhiên, summary phải phù hợp **phiên bản thư viện và môi trường thực thi**. Một summary sai có thể loại nhầm đường nguy hiểm hoặc tạo cảnh báo giả. Không có summary thì kết luận “hàm native an toàn vì không có mã Java” là **không có cơ sở**.

### 6.4. Không chỉ có JNI

Các phương thức Java có thể tương tác với code ngoại qua JNI, các thư viện wrapper như JNA hoặc API liên kết hàm ngoại của những phiên bản JDK có hỗ trợ. Cơ chế chi tiết khác nhau, nhưng vấn đề phân tích chung là **thông tin về tác dụng phụ và luồng dữ liệu vượt ra ngoài tập thân phương thức Java đã biết**. Không nên giả định rằng mọi callsite ngoại ngữ đều mang cờ `native` trong lớp ứng dụng; một wrapper Java có thể gọi mã bên ngoài theo cơ chế khác.

## 7. Reflection, class loading và native trên đồ thị liên phương thức

Một đồ thị khái niệm giúp thấy các kiểu cạnh khác nhau:

```mermaid
flowchart TD
    A["Entry Java"] --> B["Lời gọi trực tiếp"]
    A --> C["Reflection: Method.invoke"]
    A --> D["ServiceLoader / ClassLoader"]
    A --> E["Native method"]
    B --> F["Đích Java đã phân giải"]
    C -. "cần phân tích tên, kiểu" .-> G["Đích phản chiếu có thể"]
    D -. "cần artifact + cấu hình runtime" .-> H["Provider/plugin có thể"]
    E -. "thiếu thân Java; cần summary" .-> I["Hiệu ứng native chưa biết"]
    I -. "JNI callback có thể" .-> J["Java callback"]
```

**Không phải mọi cạnh nét đứt đều được một công cụ tự tạo.** Chúng biểu thị các quan hệ *cần được khôi phục hoặc mô hình hóa*. Nếu không có khả năng nhận diện, nhiều analyzer để lại một **unknown call**. Nếu nó giả định mọi đích cùng tên đều có thể gọi, call graph có thể tăng quá rộng và sinh nhiều đường khó kiểm chứng.

### 7.1. Bảng phân biệt cách khắc phục

| Trở ngại | Điều đang thiếu | Cách tăng khả năng phân tích |
| --- | --- | --- |
| `Class.forName(variable)` | Tập giá trị chuỗi tên lớp | Theo dõi hằng/chuỗi, cấu hình reflection, tập tên được cho phép. |
| `Method.invoke` | Đích phản chiếu và overload cụ thể | Phân giải `Class`, `Method`, kiểu tham số, object receiver. |
| `ServiceLoader` | Danh sách provider và artifact tương ứng | Cung cấp JAR/module path, descriptor dịch vụ và cấu hình triển khai. |
| Custom `ClassLoader` | Lớp có thể được nạp theo cấu hình runtime | Mô hình hoặc giới hạn hợp lệ các lớp/plugin; nêu giả định open-world. |
| Dynamic proxy | Handler và đối tượng ủy quyền có thể | Theo dõi `InvocationHandler`, points-to, summary của framework. |
| `MethodHandle`/`invokedynamic` | Liên kết tới target hoặc bootstrap | Mô hình handle/callsite và các dạng bootstrap được hỗ trợ. |
| `native`/JNI | Thân mã ngoại, callback, tác dụng phụ | Native summary/hợp đồng, phân tích mã ngoại hoặc kiểm thử bổ sung. |

## 8. Ví dụ liên phương thức: luồng dữ liệu đi qua reflection

Giả sử ứng dụng chọn một thành phần xử lý theo tên lớp và truyền dữ liệu do người dùng cung cấp. Sau đây là ví dụ rút gọn, **cố ý chứa mẫu truy vấn không an toàn** để quan sát khả năng phân tích:

```java
import java.lang.reflect.Method;
import java.sql.SQLException;
import java.sql.Statement;

class ReflectiveDispatcher {
    static void dispatch(String className, String userInput, Statement statement)
            throws ReflectiveOperationException {
        Class<?> type = Class.forName(className);
        Object handler = type.getConstructor(Statement.class).newInstance(statement);
        Method method = type.getMethod("handle", String.class);
        method.invoke(handler, userInput);
    }
}

public class JdbcHandler {
    private final Statement statement;

    public JdbcHandler(Statement statement) {
        this.statement = statement;
    }

    public void handle(String name) throws SQLException {
        // Mẫu không an toàn, không nên dùng trong sản phẩm.
        statement.executeQuery(
            "SELECT id FROM users WHERE name = '" + name + "'");
    }
}
```

Giả sử chương trình gọi `dispatch("JdbcHandler", input, statement)` trong một môi trường có lớp tương ứng. Nếu `input` không đáng tin cậy, luồng taint thực tế có thể đi theo đường:

```text
userInput (source, chưa được tin cậy)
  -> dispatch(className, userInput, statement)
  -> Method.invoke(handler, userInput)
  -> JdbcHandler.handle(name)
  -> nối name vào chuỗi SQL
  -> Statement.executeQuery(sql) (sink)
```

Phân tích liên phương thức cần **khôi phục cạnh từ reflective invocation đến `JdbcHandler.handle`** và truyền thông tin taint từ `userInput` sang `name`. Nếu nó chỉ nhìn thấy lời gọi đến `java.lang.reflect.Method.invoke`, sink ở `JdbcHandler.handle` có thể bị bỏ sót.

**Điều kiện quan trọng:** với `Method.invoke`, ngoại lệ do `handle` ném thường đi ra dưới dạng `InvocationTargetException`. Nếu công cụ không mô hình hóa đường ngoại lệ, nó cũng có thể bỏ sót đường điều khiển qua `catch` ở phía gọi. Ngay cả khi có reflection edge, cần tiếp tục phân tích đến `Statement.executeQuery` để xác định nguy cơ SQL injection; không phải mọi lời gọi reflection đều là lỗ hổng.

### 8.1. Ràng buộc được tên lớp giúp ích ra sao?

Nếu `className` luôn là chuỗi hằng `"JdbcHandler"`, analyzer có cơ hội phân giải một đích tương đối chính xác. Nếu nó được chọn từ một **danh sách cho phép** hữu hạn:

```java
String handlerName = strictMode ? "SafeHandler" : "JdbcHandler";
ReflectiveDispatcher.dispatch(handlerName, userInput, statement);
```

thì phân tích chuỗi và nhánh có thể thu hẹp tập ứng viên còn hai lớp. Nhưng để biết `SafeHandler` thực sự làm gì, công cụ vẫn cần thân mã hoặc summary tương ứng. Nếu tên lớp đến từ cấu hình plugin không có mặt tại thời điểm phân tích, một số đích vẫn có thể chưa xác định được.

**Cảnh báo riêng về thiết kế:** cho phép đầu vào không đáng tin cậy tự do chọn tên lớp có thể tạo thêm rủi ro liên quan đến khả năng nạp/khởi tạo code, độc lập với SQL injection. Không nên dựa vào “không có cạnh reflection được phân giải” để coi việc chọn lớp là an toàn.

### 8.2. Giải pháp mã nguồn: ưu tiên đích gọi rõ ràng khi có thể

Khi tập handler thực sự nhỏ và cố định, thay vì lấy tên lớp từ input, có thể dùng interface với ánh xạ cấu hình đã kiểm soát:

```java
interface Handler {
    void handle(String text);
}

class PrintHandler implements Handler {
    public void handle(String text) {
        System.out.println(text);
    }
}

class Dispatcher {
    static void run(Handler handler, String input) {
        handler.handle(input);
    }
}
```

Lời gọi qua interface vẫn đa hình, nhưng các kỹ thuật CHA/RTA/points-to có thể làm việc với nó tốt hơn một chuỗi tên lớp hoàn toàn động. Nếu ứng dụng **cần** plugin, vẫn có thể giới hạn tập provider được chấp nhận, cung cấp cấu hình về chúng và thực hiện phân tích cả các artifact plugin ở bước kiểm tra phù hợp.

### 8.3. Sửa lỗ hổng SQL bằng tham số hóa, không chỉ sửa call graph

Khôi phục đích reflection giúp công cụ **phát hiện** đường taint; biện pháp phòng ngừa tại sink vẫn là dùng cơ chế SQL tham số hóa thích hợp. Với JDBC, truyền **giá trị** bằng `PreparedStatement` có placeholder:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

static void safeLookup(Connection connection, String userInput)
        throws SQLException {
    String sql = "SELECT id FROM users WHERE name = ?";
    try (PreparedStatement query = connection.prepareStatement(sql)) {
        query.setString(1, userInput);
        try (ResultSet rows = query.executeQuery()) {
            while (rows.next()) {
                System.out.println(rows.getLong("id"));
            }
        }
    }
}
```

Không nên coi độ dài ngắn, trạng thái `NonNull` hay việc `Method.invoke` thành công là bằng chứng chuỗi đã được bảo vệ khỏi injection.

## 9. Khi không thấy thân phương thức, analyzer có thể làm gì?

Tại một lời gọi chưa phân giải hoặc không có thân, analyzer thường cần chọn cách biểu diễn **tác dụng chưa biết** (*unknown effect*). Lựa chọn này liên quan trực tiếp đến tính **soundness** và khả năng cảnh báo.

### 9.1. Ba chiến lược đơn giản

| Chiến lược | Giả định thường thấy | Lợi ích | Nguy cơ |
| --- | --- | --- | --- |
| **Bỏ qua thân hoặc xem như no-op** | Lời gọi không có tác dụng quan trọng tới thuộc tính đang kiểm tra. | Nhanh, ít cảnh báo. | **False negative** nếu lời gọi thực ra sửa biến, gọi sink hoặc ném ngoại lệ. |
| **Havoc / gán trạng thái chưa biết** | Những vùng trạng thái có thể bị lời gọi tác động được nâng thành chưa biết (`⊤`) hoặc tập khả năng rộng. | Tránh khẳng định quá mạnh khi thiếu thông tin. | Có thể tăng **false positive** và mất khả năng chứng minh một phép truy cập an toàn. |
| **Summary hoặc mô hình đặc biệt** | Dùng hợp đồng về tham số, kết quả, heap, ngoại lệ, callback, taint. | Cân bằng hiệu năng và độ chính xác nếu summary đúng. | Summary sai/thiếu vẫn có thể bỏ sót hoặc báo sai. |

Khi dùng cách **havoc**, không nhất thiết phải quên mọi biến trong toàn chương trình. Phân tích *points-to/mod-ref* có thể xác định những phần trạng thái **có khả năng bị sửa**, giảm mất thông tin. Nhưng nếu không biết aliasing hoặc quyền truy cập native, tập khả năng bị sửa có thể rất rộng.

### 9.2. Method summary nên mô tả những gì?

Một summary phục vụ phân tích liên phương thức có thể có các phần sau:

```text
Method: NativeCodec.decode(byte[] input)
Preconditions: input có thể null hay không?
Normal return: kết quả có thể null hay luôn NonNull?
Exceptions: có thể ném loại nào?
Heap effects: đọc/ghi mảng input, trường hoặc trạng thái toàn cục nào?
Taint effects: dữ liệu của input có chảy tới return hoặc sink không?
Callbacks: có thể gọi ngược phương thức Java nào?
```

Đây là **mẫu trường thông tin**, không phải một định dạng summary chuẩn. Từng công cụ có ngôn ngữ mô hình riêng. Nếu người dùng cung cấp summary thiếu hiệu ứng ghi lên mảng đầu vào, analyzer có thể giữ một trạng thái cũ đã bị native thay đổi.

### 9.3. Taint và nguồn dữ liệu bên ngoài native

```java
class NativeInput {
    static native String readExternalValue();

    static String getName() {
        return readExternalValue();
    }
}
```

Nếu `readExternalValue()` đọc dữ liệu mạng hoặc nguồn không tin cậy, một rule bảo mật cần coi giá trị trả về là **tainted source** theo mô hình ứng dụng. Không có thân Java, công cụ không tự biết phương thức ấy đọc gì; nếu mặc định “kết quả sạch”, có thể bỏ sót luồng đến một SQL/command sink ở nơi khác.

Ngược lại, không phải mọi giá trị trả về từ native đều nguy hiểm. Nếu native trả về hằng đã được chứng minh hoặc một enum hữu hạn, summary bảo thủ quá mức có thể gây cảnh báo không cần thiết. Kết luận phải dựa trên **hợp đồng có bằng chứng**, không phải chỉ dựa vào từ khóa `native`.

## 10. False negative và false positive thường phát sinh ở đâu?

### 10.1. Bỏ sót do call graph thiếu cạnh

```text
Java main -> Method.invoke -> Plugin.process -> dangerousSink
              ^ analyzer chỉ thấy tới đây
```

Nếu analyzer không nối `Method.invoke` với `Plugin.process`, đường từ input đến sink **không có mặt trong call graph của phân tích**. Không có cảnh báo lúc này có thể là **false negative**, dù phiên bản chương trình với plugin thực tế có đường nguy hiểm.

Tình huống tương tự xảy ra với `ServiceLoader` thiếu provider, dynamic proxy thiếu handler hoặc JNI callback không được mô hình hóa.

### 10.2. Cảnh báo sai do đích được xấp xỉ quá rộng

```java
interface Formatter {
    String format(String input);
}

class SafeFormatter implements Formatter {
    public String format(String input) { return input == null ? "" : input; }
}

class NullableFormatter implements Formatter {
    public String format(String input) { return null; }
}

static int size(Formatter formatter, String text) {
    return formatter.format(text).length();
}
```

Nếu môi trường runtime **bảo đảm** `formatter` ở điểm gọi chỉ là `SafeFormatter` và `input` được xử lý như trong ví dụ, lời gọi `length()` trên kết quả là an toàn về null. Nhưng một analyzer theo giả định mở có thể giữ thêm `NullableFormatter.format`, khiến kết quả trừu tượng thành `MaybeNull` và cảnh báo NPE. Trong môi trường cụ thể chỉ có `SafeFormatter`, đó có thể là false positive; nếu `NullableFormatter` có thể được truyền tới thực tế, cảnh báo có cơ sở.

Vấn đề không nằm ở việc **có hay không có lớp `NullableFormatter` trong source**, mà ở bằng chứng về **đối tượng receiver có thể chảy đến call site**. Để xác minh cần xét khởi tạo, aliasing, dependency injection và cấu hình thực tế.

### 10.3. Bỏ sót do giả định không có tác dụng phụ

```java
class MutableState {
    String value = "ok";
}

class NativeExample {
    static native void mutate(MutableState state);

    static int length(MutableState state) {
        if (state == null || state.value == null) return 0;
        mutate(state);
        return state.value.length();
    }
}
```

Nếu native `mutate` có thể đặt `state.value = null`, phép dereference cuối có thể gây NPE. Analyzer giả định `mutate` không sửa trạng thái sẽ bỏ sót lỗi. Analyzer bảo thủ có thể cảnh báo ở đây **ngay cả khi** bản native thực tế không đổi `state.value`; khi đó cần kiểm tra summary và mã native để xác minh cảnh báo.

### 10.4. Không tìm được đích không có nghĩa là không tồn tại đích

Các kết quả cần được phân biệt:

| Quan sát | Có thể kết luận gì? |
| --- | --- |
| **Target resolved:** một đích gọi đã được tìm thấy | Đích đó có thể có liên quan; vẫn cần xét đường đi và các đích khác. |
| **May-call targets:** tập đích khả dĩ | Tập này có thể bao gồm đích giả, phụ thuộc mô hình. |
| **Unknown target:** không xác định được thân gọi | Chưa thể khẳng định lời gọi không có tác dụng hoặc không chứa sink. |
| **Missing class/JAR/native binary:** artifact phân tích chưa có | Phải xác nhận môi trường runtime trước khi kết luận đường không tồn tại. |
| **Unreachable/UNSAT:** đường được chứng minh không thể xảy ra trong mô hình | Mạnh hơn việc “chưa tìm thấy”; phụ thuộc tính đúng của mô hình và giả định. |

Một nguyên tắc nhất quán: **đường không được dựng vì thiếu thông tin** khác với **đường đã được dựng rồi chứng minh không khả thi**. Lẫn lộn hai trạng thái này sẽ khiến người học đánh giá sai chất lượng của kết quả phân tích tĩnh.

## 11. Tại sao phân tích bytecode cũng không giải quyết hết vấn đề?

Một công cụ phân tích bytecode JVM có thể nhìn thấy **lệnh gọi JVM** và descriptor của phương thức rõ hơn ở một số điểm, nhưng điều đó không có nghĩa nó biết toàn bộ code được gọi khi chạy.

| Mã hoặc hành vi Java | Dấu hiệu ở bytecode | Giới hạn nếu chỉ nhìn opcode |
| --- | --- | --- |
| `target.work()` qua instance | Thường có `invokevirtual` hoặc `invokeinterface` | Cần phân giải các override có thể chạy. |
| `Class.forName(name)` | `invokestatic java/lang/Class.forName` hoặc dạng tương ứng | Lệnh trỏ tới **API reflection**, không liệt kê tên lớp thực tế nếu `name` động. |
| `method.invoke(target, args)` | Lời gọi tới `java/lang/reflect/Method.invoke` | Không trực tiếp liệt kê phương thức nghiệp vụ được phản chiếu. |
| `loader.loadClass(name)` | `invokevirtual ClassLoader.loadClass` hoặc phương thức override | Không tự cho biết bộ loader định nghĩa lớp nào. |
| `ServiceLoader.load(...)` | Lời gọi API dịch vụ và các bước duyệt provider | Provider phụ thuộc artifact, cấu hình và runtime. |
| `native` declaration | Cờ phương thức `ACC_NATIVE`, không có Java `Code` attribute cho thân native | Không có lệnh Java mô tả tác dụng thực tế trong native. |
| JNI gọi ngược Java | Thường **không có callsite Java tương ứng bên trong C/C++** | Phải nhận diện qua mô hình native/callback hoặc phân tích mã ngoại. |
| Lambda/method reference | Có thể dùng `invokedynamic` và bootstrap phù hợp | Cần hiểu liên kết/khởi tạo call site. |

Ví dụ, có thể quan sát các khai báo và vị trí gọi trong một thí nghiệm Java riêng bằng:

```bash
javac ReflectionDemo.java
javap -c -p ReflectionDemo
```

Đây chỉ là **lệnh minh họa để tự học**, không phải bước cần chạy trong quá trình soạn bài. Tên tệp và lớp cần khớp với cách bạn đặt code; những ví dụ trong tài liệu có thể cần ghép vào tệp Java phù hợp trước khi chạy.

### 11.1. Các công cụ có thể nhìn thấy những gì?

- Bộ phân tích **mã nguồn** có thể đọc AST, annotation, biểu thức chuỗi hằng và cấu hình build. Nhưng nó cần phân giải classpath để biết các lớp và overload thực tế.
- Bộ phân tích **bytecode** có thể đọc classfile và opcode JVM của các lớp được cung cấp, kể cả khi thiếu source. Nhưng reflection và native vẫn tạo các điểm gọi **không có target hiện rõ trong opcode**.
- Phân tích **mã native** riêng có thể tìm thêm tác dụng và callback, nhưng phải hiểu ABI, JNI, quản lý bộ nhớ và điều kiện xây dựng trên nền tảng thực thi.
- **Kiểm thử động** có thể xác nhận một đường thực thi với dữ liệu cụ thể. Nó không tự chứng minh các đường chưa chạy là an toàn.

Không nên mặc định một công cụ kiểm tra Java đã phân tích toàn bộ mã C/C++ chỉ vì nó thấy `System.loadLibrary` trong bytecode; tương tự, không nên mặc định một công cụ source không thể làm tốt reflection có chuỗi hằng. **Tập rule và mô hình được hỗ trợ** quan trọng hơn tên gọi “source analyzer” hay “bytecode analyzer”.

## 12. Hướng xử lý thực tế để tăng chất lượng phân tích

### 12.1. Cung cấp đúng phạm vi dependency và cấu hình triển khai

Đối với Java, việc dựng call graph phụ thuộc vào những lớp và phương thức mà analyzer nhận diện được. Hãy kiểm tra:

1. **JDK đích**, mức ngôn ngữ và cấu hình `--release`/source phù hợp với bản triển khai.
2. **Classpath và module path** đầy đủ cho các thư viện cần phân tích.
3. **JAR provider, module descriptor và metadata dịch vụ** được dùng bởi `ServiceLoader`.
4. **Cấu hình DI, class name và danh sách plugin** có thể được nạp ở runtime.
5. **Tên/thư viện native và hợp đồng API** nếu thuộc tính cần kiểm tra đi qua JNI hoặc mã ngoại.
6. **Entry points và callback registrations** khi framework gọi code ứng dụng từ bên ngoài luồng `main`.

Một bản build thiếu dependency có thể vẫn cho phép một số rule chạy, nhưng **kết luận liên phương thức** có thể yếu hoặc sai khác so với môi trường triển khai thực. Không nên khắc phục cảnh báo `unresolved target` bằng cách suppress toàn bộ file khi nguyên nhân thực tế chỉ là thiếu classpath.

### 12.2. Ràng buộc cơ chế reflection khi ứng dụng cho phép

Thay vì dùng tên lớp/method tự do từ input, có thể:

- Dùng **danh sách cho phép** các handler đã kiểm tra, hoặc enum/key ánh xạ đến lớp được chấp nhận.
- Ưu tiên **interface, factory và dependency injection** có cấu hình rõ, nếu đáp ứng nhu cầu kiến trúc.
- Cung cấp **reflection hints/config** hoặc mô hình framework cho analyzer khi công cụ hỗ trợ.
- Dùng kiểu tham số rõ và giữ ổn định API reflective lookup để giảm ambiguity.
- Khi nạp plugin, phân tích **cả plugin** hoặc tạo summary đáng tin cho giao diện plugin.

Giảm tính động giúp phân tích tốt hơn, nhưng không phải mục tiêu duy nhất: một hệ thống plugin có thể thực sự cần nạp mã độc lập ở runtime. Khi đó nên ghi rõ **phạm vi bảo đảm**: chẳng hạn “đã phân tích các provider có mặt trong build tại thời điểm kiểm tra”, thay vì “đã kiểm tra tất cả provider có thể tồn tại”.

### 12.3. Mô hình đúng tác dụng của native và lời gọi chưa biết

Với một native call liên quan đến một cảnh báo cụ thể, có thể yêu cầu người sở hữu API cung cấp hợp đồng như:

```text
API: NativeBridge.normalize(String input)
Input: có được truyền null không? Nếu null thì làm gì?
Return: có thể null không? Có giữ taint từ input không?
Heap/global: có thay đổi đối tượng khác hoặc trạng thái toàn cục không?
Exceptions/errors: những kết quả lỗi nào có thể phát sinh?
Callbacks: có thể gọi ngược Java không?
Version/platform: hợp đồng đúng với bản thư viện native nào?
```

Nếu bộ phân tích hỗ trợ modeling, đưa hợp đồng vào đúng cơ chế của công cụ; nếu không, phải **ghi nhận giới hạn** và sử dụng kiểm thử hoặc phân tích bổ sung. Không tự tạo summary kiểu “always non-null” hoặc “no side effects” chỉ để xóa cảnh báo khi chưa có bằng chứng.

### 12.4. Dùng phân tích kết hợp khi có khoảng trống khó tránh

| Phương pháp hỗ trợ | Nó bổ sung điều gì? | Nó **không** thay thế điều gì? |
| --- | --- | --- |
| **String/constant analysis** | Thu hẹp tên lớp/method phản chiếu có thể. | Không tự suy ra các chuỗi do môi trường cung cấp nếu không có dữ liệu. |
| **Points-to / CHA / RTA** | Xấp xỉ các đối tượng nhận và override. | Không khôi phục được lớp chưa có artifact hoặc loader chưa mô hình hóa. |
| **Framework-aware modeling** | Kết nối handler, DI, callback theo quy tắc framework. | Không bảo đảm plugin tùy ý làm đúng hợp đồng. |
| **Method/native summaries** | Truyền thông tin nullness, heap effects, taint qua call boundary. | Không bảo đảm đúng khi summary không phản ánh thư viện thực. |
| **Dynamic testing / instrumentation** | Quan sát đường thực thi với cấu hình và đầu vào cụ thể. | Không chứng minh tất cả đường chưa được chạy đều an toàn. |
| **Code review thư viện native** | Phát hiện hiệu ứng/bug ở phần mã ngoài JVM. | Không tự dựng toàn bộ trạng thái và call graph Java. |

## 13. Quy trình đọc cảnh báo ở IDE, build và CI

Khi thấy một cảnh báo gần `Class.forName`, `Method.invoke`, `ServiceLoader` hay `native`, đừng quyết định ngay rằng đó là lỗi hoặc false positive. Một quy trình điều tra có thể lặp lại:

| Bước | Câu hỏi cần trả lời | Bằng chứng phù hợp |
| --- | --- | --- |
| 1. Đọc rule | Công cụ cảnh báo gì: NPE, taint flow, class loading, unchecked reflection hay vấn đề khác? | Rule ID, vị trí nguồn, mức độ, đường báo lỗi. |
| 2. Xác định callsite | Lời gọi thường, `Method.invoke`, handle, proxy, provider hay native? | AST, bytecode, loại receiver và API được gọi. |
| 3. Xem target set | Có những phương thức đích nào được giải? Có mục **unknown target** không? | Call graph, logs, diagnostics của analyzer. |
| 4. Kiểm tra môi trường | Những JAR/module/provider/native library nào có mặt lúc chạy? | Cấu hình build, deployment và plugin/DI. |
| 5. Truy dấu dữ liệu | Đầu vào/giá trị có chảy vào method nào? Có thay đổi qua lời gọi không? | Data-flow path, alias information, method summary. |
| 6. Xét tính khả thi | Những điều kiện nhánh và ngoại lệ trên đường báo có đồng thời thỏa được không? | CFG, path condition, ví dụ đầu vào. |
| 7. Xem độ tin cậy | Phân tích đã hoàn tất hay có unresolved, timeout, depth limit? | Log và thống kê phạm vi phân tích. |
| 8. Hành động | Sửa lỗi thật, bổ sung model/classpath, hoặc giải thích false positive. | Bằng chứng tái hiện/chứng minh đường không khả thi, ghi chú review. |

### 13.1. Ví dụ: cảnh báo NPE sau lời gọi native

Nếu analyzer báo ở `session.token.length()` sau `NativeMutator.change(session)`, hỏi:

- Native có thể sửa `token` hoặc một alias trỏ tới `session` không?
- Có summary “không sửa heap” không? Summary ấy có được kiểm chứng theo phiên bản binary hiện tại không?
- Có khả năng `session` bị sửa bởi callback hoặc luồng khác trong lời gọi không?
- Cảnh báo phát sinh vì **havoc bảo thủ** hay có đường thực tế với `token == null`?

Nếu thư viện native được chứng minh không đụng tới `token`, cảnh báo có thể là false positive do analyzer quá bảo thủ. Nếu thư viện có quyền thay đổi `token`, cần sửa code, cập nhật hợp đồng hoặc thêm kiểm tra phù hợp **sau lời gọi**. Đừng suppress dựa trên giả định chưa được xác minh.

### 13.2. Ví dụ: không thấy taint sink qua reflection

Nếu công cụ chỉ báo `java.lang.reflect.Method.invoke` mà không nối tiếp tới plugin:

1. Kiểm tra chuỗi tên lớp/method thực tế đến từ đâu.
2. Xác nhận artifact plugin có nằm trong phạm vi phân tích không.
3. Xem analyzer có hỗ trợ phân giải reflection cho `Class.forName`/`getMethod` tương ứng không.
4. Thử bổ sung cấu hình target được hỗ trợ, **không** sửa code của plugin chỉ để làm rule chạy.
5. Nếu công cụ không hỗ trợ, ghi rõ khoảng trống và phân tích plugin riêng hoặc dùng thêm kiểm thử thích hợp.

**Không có cảnh báo** tại sink trong trường hợp này có thể chỉ vì tool chưa thấy đường đến nó. Đánh giá mức độ an toàn cần tách biệt khỏi việc một công cụ cụ thể có dựng được call graph hay không.

### 13.3. Tính tái lập giữa các môi trường

Hai lần quét cùng commit vẫn có thể ra kết quả khác nếu **classpath, JDK, plugin, native library, cấu hình entry point hoặc phiên bản analyzer** không giống nhau. Để so sánh kết quả IDE/build/CI, nên ghi nhận các yếu tố ấy, cùng rule set và thời điểm tạo artifact.

Với hệ thống plugin runtime, quét tại CI có thể chỉ phân tích provider được đóng gói trong image build; môi trường sản xuất có thể có provider khác. Trước khi tuyên bố “đã kiểm tra hết”, cần làm rõ chính xác **tập artifact và lớp được coi là có thể chạy**.

## 14. Bài tập tự kiểm tra

Hãy tự giải thích bằng call graph và dữ liệu thực tế trước khi mở đáp án. Các ví dụ độc lập, có thể cần đặt các lớp vào tệp tương ứng khi thực hành với JDK.

### Bài 1 — Reflection với tên hằng

```java
class Tools {
    public static String clean(String s) { return s.trim(); }
}

Class<?> type = Tools.class;
var method = type.getMethod("clean", String.class);
String output = (String) method.invoke(null, input);
```

Một analyzer có thể suy ra target nào? Nếu `input == null`, lời gọi có thể gây lỗi gì, và ngoại lệ đó thường được biểu diễn ra sao qua `Method.invoke`?

### Bài 2 — Tên lớp động

```java
Class<?> target = Class.forName(configuredClassName);
Object service = target.getDeclaredConstructor().newInstance();
```

Nếu `configuredClassName` đọc từ file cấu hình lúc chạy, vì sao không thể tự khẳng định tập lớp chỉ gồm những lớp đã thấy trong source tree? Những thông tin nào có thể giúp thu hẹp tập lớp?

### Bài 3 — Provider từ `ServiceLoader`

```java
ServiceLoader<Formatter> loader = ServiceLoader.load(Formatter.class);
for (Formatter f : loader) {
    f.format(input);
}
```

Analyzer chỉ có source cho interface `Formatter`, không có artifact provider. Có thể kết luận không có implementation nào được gọi không? Cần thêm gì để phân tích tin cậy hơn?

### Bài 4 — Native làm mất bất biến

```java
class Box { String text = "ok"; }
static native void modify(Box box);

static int length(Box box) {
    if (box == null || box.text == null) return 0;
    modify(box);
    return box.text.length();
}
```

Vì sao kiểm tra `box.text != null` trước `modify` chưa đủ để chứng minh lời gọi cuối an toàn? Summary nào giúp analyzer suy luận được?

### Bài 5 — Hai lớp cùng tên

Hai class loader khác nhau cùng định nghĩa một lớp có tên nhị phân `example.Plugin`. Hai lớp runtime đó có chắc là cùng kiểu không? Vì sao chỉ khớp chuỗi tên lớp có thể không đủ khi dựng call graph?

### Bài 6 — Proxy và handler

```java
Greeter g = (Greeter) Proxy.newProxyInstance(
    Greeter.class.getClassLoader(),
    new Class<?>[] { Greeter.class },
    (proxy, method, args) -> "hello"
);
g.greet("A");
```

Tại sao một call graph chỉ thấy lời gọi interface `Greeter.greet` mà không xét `InvocationHandler` có thể bỏ sót logic được thực thi?

### Bài 7 — Taint tới sink qua reflection

`userInput` không đáng tin cậy được truyền qua `Method.invoke` tới một `handle(String)` có thể gọi `Statement.executeQuery` với SQL nối chuỗi. Nếu analyzer không báo SQL injection, có thể là vì code an toàn không? Hãy liệt kê hai nguyên nhân khác cần kiểm tra.

### Bài 8 — Unknown target và UNSAT

Một công cụ báo `target unresolved` tại `Class.forName(name)`. Một công cụ khác chứng minh PC của nhánh tới lời gọi là `x > 10 && x < 0`. Hai trường hợp có ý nghĩa giống nhau không? Trường hợp nào cung cấp bằng chứng đường không khả thi theo mô hình?

### Bài 9 — Chọn chính sách summary

Một JNI function được xác minh chỉ tính toán trên dữ liệu đầu vào và trả về một `int`, không đọc/ghi các đối tượng Java hoặc trạng thái toàn cục. So sánh giả định `no side effects`, `havoc toàn heap` và summary chính xác trong trường hợp này. Nếu thư viện được nâng cấp, cần làm gì?

<details>
<summary>Đáp án và giải thích</summary>

1. Nếu hỗ trợ reflection với hằng, công cụ có thể nối tới `Tools.clean(String)`. `input == null` có thể gây NPE ở `trim()`; khi phương thức được gọi qua `Method.invoke`, ngoại lệ do target ném thường được bọc trong `InvocationTargetException`. Điều này khác với lỗi tra cứu phương thức.
2. Tên lớp có thể chỉ được biết từ cấu hình runtime và loader/plugin có thể nạp lớp ngoài source tree. Cần tập tên được phép, file cấu hình thực tế, classpath/module path, thông tin loader và artifact triển khai.
3. Không. Provider có thể được cung cấp bởi JAR/module chỉ có ở runtime. Cần metadata dịch vụ, module/classpath và provider classes tương ứng, hoặc hợp đồng đáng tin cho plugin.
4. Native có thể sửa trường `text` qua JNI; kiểm tra trước lời gọi không bảo đảm trường không đổi sau đó. Một summary chính xác về **read/write effects**, đặc biệt “không thay đổi `box.text`” nếu đúng, có thể giúp.
5. Không chắc; danh tính lớp runtime gắn với defining loader, không chỉ tên. Matching theo tên đơn lẻ có thể liên kết nhầm khai báo hoặc áp dụng sai giả định kiểu.
6. Proxy sinh động chuyển lời gọi qua handler. Handler có thể có tác dụng phụ, gọi sink hoặc ủy quyền tới code khác; không mô hình hóa nó có thể làm thiếu cạnh và luồng dữ liệu.
7. Không. Có thể analyzer chưa phân giải reflective target, thiếu artifact/classpath, chưa theo dõi taint qua `invoke` hoặc thiếu summary cho JDBC. Cần xác định đường thực tế và quy tắc phân tích trước khi kết luận an toàn.
8. Khác nhau. `unresolved target` là thiếu thông tin phân giải, không phải chứng minh đường không thể chạy. PC `x > 10 && x < 0` là mâu thuẫn đối với cùng biến `int` nếu không có thay đổi trạng thái giữa các điều kiện, nên có thể chứng minh `UNSAT` theo mô hình.
9. Nếu hợp đồng đã được xác minh, `no side effects` đối với **heap Java** là phù hợp, còn `havoc toàn heap` mất độ chính xác không cần thiết. Summary chính xác nên giữ cả giá trị trả về, ngoại lệ, callback và phạm vi tác dụng. Khi nâng cấp binary/native library, phải kiểm tra lại giả định và cập nhật summary nếu cần.

</details>

## 15. Kết luận: giới hạn phải được ghi rõ, không được suy diễn thành an toàn

**Reflection** có thể chọn lớp/method từ chuỗi tại runtime; **nạp lớp động** khiến tập implementation phụ thuộc loader, plugin và cấu hình triển khai; **native/JNI** đưa hiệu ứng và callback ra ngoài thân bytecode Java. Cả ba đều có thể làm **thiếu cạnh call graph**, làm mất đường taint đến sink hoặc khiến mô hình nullness/heap không chính xác. Ngược lại, giả định quá bảo thủ về mọi đích và tác dụng chưa biết có thể gây **false positive**.

Khi phân tích liên phương thức Java, hãy xác định **đích đã được phân giải, đích có thể, đích chưa biết** và **phạm vi artifact được coi là đầy đủ**. Cung cấp classpath/module path, cấu hình plugin/framework, summary đáng tin cho native và kiểm tra đường dữ liệu trên CFG khi cần. Một kết quả “không thấy cảnh báo” không thay thế được bằng chứng về tính khả thi, tính đầy đủ của call graph và độ chính xác của mô hình. Hiểu những giới hạn này giúp đọc cảnh báo đúng hơn, tránh suy luận sai khi tích hợp công cụ phân tích vào IDE, build và CI.
