# Agent, instrumentation và thay đổi bytecode trong quá trình nạp lớp

Java agent là thành phần được nạp vào một JVM để quan sát hoặc thay đổi hành vi của ứng dụng. Với Java Instrumentation API, agent có thể đăng ký bộ biến đổi class file, theo dõi class được nạp, yêu cầu JVM retransformation/redefinition trong giới hạn được hỗ trợ, và truy cập một số thông tin runtime. Đây là nền tảng của nhiều công cụ APM, profiler, coverage, tracing, mocking và runtime diagnostics.

Instrumentation tác động trực tiếp đến đường nạp lớp và mã đang chạy. Một transformer có thể thay đổi method body, chèn lời gọi đo thời gian, thêm tracing context hoặc điều chỉnh bytecode trước khi JVM định nghĩa class. Vì vậy, agent vừa là công cụ vận hành mạnh vừa là một phần của trusted computing base: agent lỗi có thể làm class không verify được, thay đổi semantics, tăng latency, gây classloader leak hoặc làm lộ dữ liệu nhạy cảm.

Bài học này giải thích startup agent và dynamic attach, Instrumentation API, hợp đồng của `ClassFileTransformer`, khác biệt giữa load-time transformation, retransformation và redefinition, các giới hạn schema của JVM, tương tác với classloader/module system, tương thích JDK, rủi ro bảo mật và quy trình triển khai an toàn.

## 1. Java agent và instrumentation nằm ở đâu trong JVM?

Một Java class được biên dịch thành class file chứa constant pool, field/method metadata, bytecode và các attribute. Khi classloader định nghĩa class, JVM kiểm tra định dạng, liên kết các tham chiếu và xác minh bytecode trước khi class được sử dụng.

Agent có thể tham gia vào quá trình này bằng cách nhận byte array của class file và trả về byte array đã biến đổi:

~~~mermaid
flowchart TD
    A["Classloader nhận class bytes"] --> B["ClassFileTransformer chain"]
    B --> C["Bytecode đã biến đổi"]
    C --> D["JVM define / link class"]
    D --> E["Verification và preparation"]
    E --> F["Class được sử dụng và thực thi"]
    G["Java agent"] --> H["Instrumentation API"]
    H --> B
~~~

Sơ đồ mô tả luồng khái quát. Chi tiết thứ tự transformation, cache byte và việc gọi lại transformer phụ thuộc loại thao tác (load, retransform, redefine) và transformer được đăng ký là retransformation-capable hay không.

### 1.1. Agent có thể làm gì?

Một agent thường thực hiện một hoặc nhiều nhiệm vụ:

- Gắn probe ở đầu/cuối method để đo thời gian hoặc đếm lời gọi.
- Thu thập call stack, exception hoặc context cho tracing.
- Thay bytecode để hỗ trợ coverage, profiling hoặc kiểm thử.
- Theo dõi class loading, class unloading và classloader.
- Thêm khả năng quan sát cho framework hoặc thư viện không có instrumentation sẵn.
- Tái biến đổi một số class đã được nạp khi runtime hỗ trợ.

Agent không phải một sandbox. Code của agent chạy trong cùng JVM và thường có quyền của process ứng dụng. Nếu agent được phép đọc dữ liệu nhạy cảm hoặc thay đổi bytecode, nó có thể ảnh hưởng đến gần như mọi logic trong process.

### 1.2. Java agent và native agent

| Loại | Cơ chế | Mục đích thường gặp |
|---|---|---|
| Java agent | `-javaagent`, `Instrumentation`, `ClassFileTransformer` | Thay đổi class file, quan sát class và method |
| Native JVMTI agent | `-agentlib` hoặc `-agentpath` | Debugging, profiling native, VM-level events và capabilities |
| JNI library | `System.loadLibrary`, `System.load` | Gọi native function từ Java |

Ba cơ chế có thể được dùng cùng nhau nhưng không đồng nghĩa. Java agent dùng API Instrumentation; JVMTI là giao diện native dành cho công cụ tương tác sâu với VM; JNI là cơ chế gọi mã native từ Java.

## 2. Startup Java agent với -javaagent

Startup agent được nạp khi JVM khởi động, trước khi gọi application `main()`. Đây thường là cách triển khai ổn định và dễ kiểm soát nhất vì agent được khai báo rõ trong command line.

~~~bash
java -javaagent:observability-agent.jar -jar service.jar
~~~

Có thể truyền options riêng cho agent:

~~~bash
java -javaagent:observability-agent.jar=service=checkout,mode=profile -jar service.jar
~~~

Phần sau dấu `=` được truyền thành chuỗi options cho phương thức `premain`. Agent tự định nghĩa cách parse chuỗi này.

### 2.1. Manifest của agent JAR

Agent JAR phải khai báo entry phù hợp trong manifest:

~~~text
Manifest-Version: 1.0
Premain-Class: com.example.agent.ObservabilityAgent
Can-Redefine-Classes: true
Can-Retransform-Classes: true
Can-Set-Native-Method-Prefix: false
~~~

Các thuộc tính quan trọng:

| Manifest attribute | Ý nghĩa |
|---|---|
| `Premain-Class` | Tên class chứa startup entry point |
| `Agent-Class` | Tên class chứa dynamic attach entry point |
| `Can-Redefine-Classes` | Agent yêu cầu quyền redefine class nếu JVM hỗ trợ |
| `Can-Retransform-Classes` | Agent yêu cầu quyền retransform class nếu JVM hỗ trợ |
| `Can-Set-Native-Method-Prefix` | Agent yêu cầu quyền đặt prefix cho native method resolution |

Các capability không tự động được cấp chỉ vì agent muốn dùng. Hãy kiểm tra `Instrumentation.isRedefineClassesSupported()`, `isRetransformClassesSupported()` và khả năng của từng class trước khi gọi API.

### 2.2. Entry point premain

Agent class cung cấp một trong hai chữ ký:

~~~java
public static void premain(String agentArgs, Instrumentation inst)
~~~

hoặc:

~~~java
public static void premain(String agentArgs)
~~~

Nếu cả hai tồn tại, JVM ưu tiên chữ ký nhận `Instrumentation`. Ví dụ:

~~~java
package com.example.agent;

import java.lang.instrument.Instrumentation;

public final class ObservabilityAgent {
    private ObservabilityAgent() {}

    public static void premain(
            String agentArgs,
            Instrumentation instrumentation) {
        AgentConfig config = AgentConfig.parse(agentArgs);
        ClassFileTransformer transformer =
            new TimingTransformer(config);
        instrumentation.addTransformer(transformer, true);
    }
}
~~~

Ví dụ dùng các class `AgentConfig` và `TimingTransformer` minh họa cho phần còn lại của bài. Agent thực tế cần validate options, quản lý lỗi khởi tạo và tránh làm chậm startup.

### 2.3. Thứ tự nhiều startup agent

Nếu command line có nhiều `-javaagent`, JVM gọi `premain` theo thứ tự khai báo. Các transformer được đăng ký trong quá trình đó tham gia transformation pipeline theo quy tắc của Instrumentation API.

Ví dụ:

~~~bash
java \
  -javaagent:tracing-agent.jar \
  -javaagent:coverage-agent.jar \
  -javaagent:security-agent.jar \
  -jar service.jar
~~~

Không nên giả định hai agent độc lập hoàn toàn. Agent thứ nhất có thể thay bytecode mà agent thứ hai sẽ nhận; hai agent có thể cùng instrument một method, thay đổi stack trace hoặc làm thay đổi thứ tự advice. Hãy kiểm thử tổ hợp agent đúng như command line production.

### 2.4. Lỗi trong premain

JVM gọi `premain` trước application `main()`. Nếu startup agent không khởi tạo thành công theo quy tắc của Java launcher, JVM có thể hủy quá trình khởi chạy và không gọi application main. Vì vậy:

- Kiểm tra agent JAR và manifest trước deploy.
- Giữ startup logic ngắn, có log lỗi rõ ràng.
- Không kết nối đồng bộ đến dịch vụ ngoài nếu không thật sự cần.
- Có phương án tắt agent bằng cấu hình deployment đã được kiểm soát.

## 3. Dynamic attach với agentmain

Ngoài startup agent, JVM có thể nạp Java agent vào process đang chạy qua Attach API, nếu runtime và môi trường cho phép. Đây là cách một số profiler hoặc công cụ chẩn đoán kết nối vào service mà không cần restart.

Dynamic agent JAR khai báo:

~~~text
Manifest-Version: 1.0
Agent-Class: com.example.agent.ObservabilityAgent
Can-Retransform-Classes: true
Can-Redefine-Classes: true
~~~

Entry point thường dùng:

~~~java
public static void agentmain(
        String agentArgs,
        Instrumentation instrumentation)
~~~

hoặc:

~~~java
public static void agentmain(String agentArgs)
~~~

Ví dụ phía công cụ attach:

~~~java
import com.sun.tools.attach.VirtualMachine;

public final class AttachAgent {
    public static void main(String[] args) throws Exception {
        String pid = args[0];
        String agentJar = args[1];

        VirtualMachine vm = VirtualMachine.attach(pid);
        try {
            vm.loadAgent(agentJar, "mode=diagnostic");
        } finally {
            vm.detach();
        }
    }
}
~~~

Attach API thuộc module `jdk.attach` trong JDK. Công cụ attach có thể cần chạy bằng user phù hợp và cùng môi trường process namespace. Một số runtime image tối giản không chứa module/tool này.

### 3.1. Dynamic attach khác startup agent

| Khía cạnh | Startup `-javaagent` | Dynamic attach |
|---|---|---|
| Thời điểm | Khi JVM khởi động, trước app main | Sau khi JVM đã chạy |
| Entry point | `premain` | `agentmain` |
| Khai báo manifest | `Premain-Class` | `Agent-Class` |
| Class đã load | Agent có thể đăng ký transformer trước phần lớn application loading | Muốn thay đổi class đã load cần retransform/redefine và capability phù hợp |
| Vận hành | Rõ ràng trong startup config | Phụ thuộc attach mechanism, quyền và chính sách runtime |
| Tính lặp lại | Dễ tái tạo qua deployment config | Phải ghi nhận ai attach, khi nào và agent nào |

Dynamic attach tiện cho điều tra sự cố nhưng làm tăng bề mặt quản trị. Nên có quy trình phê duyệt, audit và giới hạn agent được phép nạp.

### 3.2. JEP 451 và cảnh báo dynamic agent loading

JEP 451 đưa ra cảnh báo về việc nạp agent động qua Attach API trong JDK 21, nhằm chuẩn bị cho việc siết mặc định trong các bản JDK tương lai. Tùy phiên bản runtime, operator có thể thấy warning khi dynamic agent được nạp; `-XX:+EnableDynamicAgentLoading` là cờ opt-in được dùng trên các bản hỗ trợ để cho phép hành vi này một cách tường minh.

Hành vi chính xác phụ thuộc JDK/vendor/version. Kiểm tra release notes và warning của runtime đang triển khai. Startup agent được khai báo bằng `-javaagent` là cơ chế riêng và không bị đồng nhất với dynamic attach.

## 4. Instrumentation API

`java.lang.instrument.Instrumentation` là giao diện chính agent nhận được từ JVM. Nó cho phép agent đăng ký transformer, truy vấn class đã nạp, kiểm tra capability và yêu cầu một số thao tác trên class.

Các API thường gặp:

| API | Công dụng |
|---|---|
| `addTransformer(transformer)` | Đăng ký transformer không yêu cầu retransform |
| `addTransformer(transformer, true)` | Đăng ký transformer retransformation-capable nếu JVM hỗ trợ |
| `removeTransformer(transformer)` | Gỡ transformer đã đăng ký |
| `getAllLoadedClasses()` | Lấy các class đã được JVM load |
| `getInitiatedClasses(loader)` | Lấy class mà loader đã initiate |
| `isModifiableClass(clazz)` | Kiểm tra class có thể redefine/retransform không |
| `isRedefineClassesSupported()` | Kiểm tra hỗ trợ redefine |
| `isRetransformClassesSupported()` | Kiểm tra hỗ trợ retransform |
| `redefineClasses(definitions)` | Định nghĩa lại class bằng byte array cung cấp |
| `retransformClasses(classes)` | Yêu cầu chạy lại transformation pipeline |
| `getObjectSize(object)` | Ước lượng shallow size của object |
| `appendToBootstrapClassLoaderSearch(jar)` | Thêm JAR vào bootstrap classloader search |
| `appendToSystemClassLoaderSearch(jar)` | Thêm JAR vào system classloader search |
| `redefineModule(...)` | Thêm một số quan hệ đọc/export/open/use/provide cho module |

`getObjectSize()` trả về ước lượng shallow size, không phải retained size và không tính toàn bộ object graph mà object đang giữ.

### 4.1. Capability và modifiability là hai câu hỏi khác nhau

Một JVM có thể hỗ trợ retransformation nói chung nhưng một class cụ thể vẫn không modifiable. Hãy kiểm tra cả:

~~~java
if (!inst.isRetransformClassesSupported()) {
    throw new UnsupportedOperationException("Retransformation unavailable");
}

if (!inst.isModifiableClass(targetClass)) {
    throw new IllegalArgumentException("Target class is not modifiable");
}

inst.retransformClasses(targetClass);
~~~

Class primitive, array, một số class đặc biệt của VM hoặc class bị implementation hạn chế có thể không modifiable. Không nên giả định mọi class trong `getAllLoadedClasses()` đều có thể thay đổi.

### 4.2. Gỡ transformer

Transformer nên được giữ bằng reference để có thể gỡ:

~~~java
ClassFileTransformer transformer = new TimingTransformer(config);
inst.addTransformer(transformer, true);

// Khi agent dừng hoặc không còn cần instrument:
boolean removed = inst.removeTransformer(transformer);
~~~

`removeTransformer` ngăn transformer tham gia các lần transformation sau khi được gỡ theo quy tắc API. Nó không tự động phục hồi bytecode đã được biến đổi trước đó. Nếu cần hoàn nguyên class, phải có chiến lược retransform/redefine phù hợp và hiểu chuỗi transformer còn lại.

## 5. ClassFileTransformer

`ClassFileTransformer` là callback nhận class file bytes và có thể trả về byte array mới. Transformer có thể được gọi khi class được định nghĩa lần đầu, hoặc khi JVM thực hiện retransformation/redefinition theo capability và pipeline.

### 5.1. Chữ ký transform

Trước Java 9, method chính có dạng:

~~~java
byte[] transform(
    ClassLoader loader,
    String className,
    Class<?> classBeingRedefined,
    ProtectionDomain protectionDomain,
    byte[] classfileBuffer)
~~~

Java 9 bổ sung overload có tham số `Module`:

~~~java
byte[] transform(
    Module module,
    ClassLoader loader,
    String className,
    Class<?> classBeingRedefined,
    ProtectionDomain protectionDomain,
    byte[] classfileBuffer)
~~~

Overload module-aware có default implementation tương thích với overload cũ. Khi viết agent hỗ trợ nhiều JDK, hãy biên dịch và kiểm thử theo baseline JDK mà agent cam kết hỗ trợ.

### 5.2. Ý nghĩa các tham số

| Tham số | Ý nghĩa |
|---|---|
| `module` | Module chứa class trên JDK 9+ |
| `loader` | Defining classloader; null thường biểu thị bootstrap loader |
| `className` | Tên class dạng internal name, dùng dấu `/` thay dấu chấm |
| `classBeingRedefined` | Class object khi retransform/redefine; null khi load lần đầu |
| `protectionDomain` | Protection domain gắn với class |
| `classfileBuffer` | Byte array đầu vào để transformer đọc |

Tên class thường có dạng `java/lang/String` hoặc `com/example/OrderService`, không phải `com.example.OrderService`.

### 5.3. Trả về null hay byte array?

- Trả về `null` nếu transformer không thay đổi class.
- Trả về byte array mới nếu có transformation.
- Không sửa trực tiếp `classfileBuffer`; hãy tạo output buffer riêng.

Ví dụ transformer chỉ lọc class mục tiêu và chưa thay đổi bytes:

~~~java
import java.lang.instrument.ClassFileTransformer;
import java.security.ProtectionDomain;

public final class TimingTransformer implements ClassFileTransformer {
    private final AgentConfig config;

    public TimingTransformer(AgentConfig config) {
        this.config = config;
    }

    @Override
    public byte[] transform(
            ClassLoader loader,
            String className,
            Class<?> classBeingRedefined,
            ProtectionDomain protectionDomain,
            byte[] classfileBuffer) {

        if (className == null || !config.shouldInstrument(className)) {
            return null;
        }

        // Đọc/biến đổi classfileBuffer bằng bytecode library.
        // Ví dụ này chưa thay đổi bytecode nên trả về null.
        return null;
    }
}
~~~

Ví dụ cho thấy vị trí lọc class. Một transformer thực hiện instrumentation cần trả về byte array hợp lệ được tạo bởi bytecode library.

### 5.4. Transformer có thể được gọi đồng thời

Class loading diễn ra trên nhiều thread. JVM có thể gọi transformer đồng thời cho các class khác nhau; transformer phải thread-safe:

- Không dùng mutable shared state mà không đồng bộ.
- Tránh lưu classloader/class/object trong static collection lâu dài.
- Cache metadata theo key không giữ classloader sống ngoài ý muốn.
- Không giả định một class chỉ được transform đúng một lần.
- Xử lý reentrancy và recursive class loading.

Transformer nên làm việc nhanh, không block trên network, không khởi chạy workflow nghiệp vụ và không log toàn bộ bytecode ở production.

### 5.5. Exception trong transformer

Nếu transformer ném exception, JVM vẫn tiếp tục gọi các transformer tiếp theo; transformation của transformer lỗi được xử lý như thể nó trả về `null`. Exception không được truyền ngược như lỗi trực tiếp của classloader theo cách thông thường.

Tuy nhiên, nếu transformer trả về bytecode không hợp lệ, class có thể thất bại khi parse, link hoặc verify, dẫn đến lỗi như `ClassFormatError`, `VerifyError` hoặc `LinkageError`. Vì vậy cần ghi log có kiểm soát về class name, agent version và nguyên nhân transformation thất bại.

## 6. Chuỗi transformation và nhiều agent

Một class có thể đi qua nhiều transformer. Mỗi transformer có thể nhận bytes đã được transformer trước thay đổi. Do đó, kết quả cuối cùng phụ thuộc thứ tự và khả năng retransformation của từng transformer.

Ở mức khái quát:

1. JVM bắt đầu từ class file bytes phù hợp với thao tác đang thực hiện.
2. Các nhóm transformer được áp dụng theo quy tắc Instrumentation API.
3. Output của transformer trước trở thành input cho transformer sau.
4. JVM parse, link và verify kết quả cuối cùng.

### 6.1. Retransformation-capable và incapable

Khi đăng ký transformer:

~~~java
inst.addTransformer(transformer, false); // incapable
inst.addTransformer(transformer, true);  // capable nếu JVM hỗ trợ
~~~

Transformer retransformation-incapable không được gọi lại trong mỗi lần retransform; JVM sử dụng lại kết quả transformation trước đó theo quy tắc API. Transformer retransformation-capable được gọi lại trong quá trình retransform.

Thứ tự pipeline có phân nhóm transformer incapable và capable; trong mỗi nhóm, thứ tự đăng ký có ý nghĩa. Native transformer cũng có nhóm tương ứng. Khi nhiều agent cùng can thiệp, hãy đọc tài liệu Instrumentation API của JDK mục tiêu và kiểm thử thứ tự thực tế thay vì giả định mọi transformer được gọi theo một danh sách đơn giản.

### 6.2. Tránh double instrumentation

Nếu một transformer thêm probe vào method, lần transformation tiếp theo có thể thêm probe lần nữa nếu không nhận diện bytecode đã được instrument. Hậu quả có thể là:

- Method bị ghi nhận hai lần.
- Timer hoặc tracing span bị lồng sai.
- Bytecode tăng kích thước sau mỗi lần retransform.
- Advice được chèn lặp và thay đổi semantics.

Giải pháp thường dùng:

- Thiết kế transformation idempotent.
- Dùng marker/attribute riêng nếu bytecode tool hỗ trợ và marker được bảo toàn.
- Nhận diện pattern instrumentation trước khi chèn lại.
- Kiểm thử nhiều lần retransform/redefine.
- Gỡ transformer hoặc phục hồi bytes theo chiến lược rõ ràng.

## 7. Load-time transformation, retransformation và redefinition

Ba khái niệm này liên quan nhưng khác nhau.

| Cơ chế | Khi nào | Nguồn bytecode | Mục tiêu |
|---|---|---|---|
| Load-time transformation | Class đang được định nghĩa lần đầu | Bytes mà classloader cung cấp | Thay đổi trước khi class được định nghĩa |
| Retransformation | Class đã load, JVM chạy lại transformation pipeline | Initial class bytes và kết quả được lưu theo quy tắc transformer | Áp dụng transformer capable mới/đã cập nhật |
| Redefinition | Class đã load, agent cung cấp ClassDefinition mới | Bytes do agent cung cấp | Thay định nghĩa class trong giới hạn VM |

### 7.1. Load-time transformation

Startup agent có thể đăng ký transformer trong `premain`, trước khi application main chạy. Những class được định nghĩa sau thời điểm đăng ký có thể đi qua transformer.

Class đã được load trước khi transformer đăng ký sẽ không tự động bị thay đổi. Nếu muốn instrument chúng, agent cần kiểm tra hỗ trợ retransformation/redefinition và yêu cầu thao tác phù hợp.

### 7.2. Retransformation

~~~java
if (inst.isRetransformClassesSupported()
        && inst.isModifiableClass(targetClass)) {
    inst.retransformClasses(targetClass);
}
~~~

Retransformation yêu cầu JVM chạy lại quy trình transformation cho class. Transformer capable được gọi lại; transformer incapable dùng lại output đã được ghi nhận theo hợp đồng API.

Retransformation không có nghĩa JVM đọc lại file `.class` từ đĩa. JVM dùng initial bytes được lưu cho class và transformation pipeline của runtime.

### 7.3. Redefinition

`redefineClasses()` nhận một hoặc nhiều `ClassDefinition` gồm class object và byte array mới:

~~~java
ClassDefinition definition =
    new ClassDefinition(targetClass, replacementBytes);
inst.redefineClasses(definition);
~~~

Redefinition cho phép agent cung cấp bytecode thay thế trực tiếp, nhưng vẫn phải đáp ứng capability và giới hạn của VM. Bytes cung cấp được đưa qua transformation mechanism theo hợp đồng Instrumentation API.

Không phải mọi class đều modifiable; không phải mọi thay đổi cấu trúc đều được phép. Nếu redefine thất bại, JVM có thể ném exception mô tả class/bytecode/capability không phù hợp.

### 7.4. Class đang thực thi khi redefine

Nếu một method đang có stack frame hoạt động tại thời điểm class được redefine/retransform, frame đang chạy có thể tiếp tục thực thi bytecode cũ. Những invocation mới sau đó dùng định nghĩa mới. Thao tác này không tự động khởi chạy lại class initializer và không reset static field state.

Điều này có nghĩa một thay đổi agent không nhất thiết làm mọi thread chuyển sang code mới cùng một thời điểm. Khi chẩn đoán, cần xem cả active frames và các invocation bắt đầu sau khi transformation hoàn tất.

## 8. Giới hạn schema khi thay đổi class đã load

Instrumentation API tiêu chuẩn có giới hạn với class redefinition/retransformation. Với HotSpot và các JVM tuân thủ các giới hạn phổ biến, thay đổi thường được phép tập trung vào method body và một số attribute, trong khi thay đổi cấu trúc class bị hạn chế.

Thông thường không thể:

- Thêm hoặc xóa field.
- Thêm hoặc xóa method.
- Đổi tên field hoặc method.
- Thay đổi descriptor/signature của method.
- Thay đổi superclass hoặc interface hierarchy.
- Thay đổi các đặc điểm cấu trúc mà VM yêu cầu giữ ổn định.

Các chi tiết về modifier, nest, record/sealed metadata và attribute có thể phụ thuộc phiên bản VM. Đừng dựa vào một khả năng mở rộng riêng của một vendor như thể đó là hợp đồng portable của Instrumentation API.

### 8.1. Thay method body thường khả thi hơn

Một agent có thể thay phần bytecode bên trong method mà vẫn giữ:

- Tên method.
- Descriptor và parameter/return types.
- Số lượng field/method.
- Quan hệ kế thừa và interface.

Ví dụ, thêm timer ở đầu/cuối một method có thể thực hiện được nếu transformer sinh bytecode hợp lệ và giữ đúng exception/control-flow semantics.

### 8.2. Thay đổi schema cần classloader hoặc thiết kế khác

Nếu cần thêm field hoặc method, lựa chọn thường là:

- Thay đổi source rồi build/deploy lại.
- Dùng wrapper/decorator hoặc side table bên ngoài object.
- Tạo class mới bằng classloader mới trong kiến trúc hỗ trợ plugin/reload.
- Dùng framework instrumentation có chiến lược riêng, nếu VM/runtime hỗ trợ và phạm vi đã được xác minh.

Không cố vượt qua giới hạn redefine bằng cách sửa trực tiếp internal VM structures; đó không phải API ổn định và có thể làm hỏng process.

## 9. Bytecode phải hợp lệ sau transformation

Transformer không chỉ sửa một chuỗi opcode. Class file có cấu trúc chặt chẽ và phải tương thích với verifier.

Một class file có thể chứa:

- Magic number và class file version.
- Constant pool.
- Access flags, this/super class và interfaces.
- Field/method definitions.
- Code attribute và exception table.
- StackMapTable frames.
- Annotation, generic signature, nest, record, module và các attribute khác.

Nếu transformer tự chỉnh byte array bằng offset mà không cập nhật cấu trúc liên quan, rất dễ tạo class file hỏng.

### 9.1. Stack, locals và stack map frames

Bytecode method có operand stack và local variable slots. Khi chèn instruction:

- `max_stack` có thể phải tăng.
- `max_locals` có thể phải thay đổi.
- Branch offset và exception table cần chính xác.
- StackMapTable phải phù hợp với control-flow mới.
- Type state tại các merge point phải hợp lệ.

Một số bytecode library có thể tính lại max stack và frames, nhưng không phải class nào cũng xử lý được nếu hierarchy resolution hoặc classloader không sẵn sàng.

### 9.2. Class version và constant pool

Bytecode library phải hiểu class file version của runtime. Class file từ JDK mới có thể chứa constant pool entry hoặc attribute mà thư viện cũ không hiểu. Nếu thư viện ghi lại class theo version thấp hơn hoặc làm mất attribute quan trọng, class có thể không load được hoặc mất metadata.

Đặc biệt cần kiểm thử với:

- Lambda và invokedynamic.
- ConstantDynamic (condy).
- Nest-based access control.
- Records và sealed classes.
- Module descriptors.
- Type annotations và stack map frames.
- Preview class file features.

### 9.3. Dùng bytecode library

Không nên tự viết parser/serializer class file cho production agent nếu không có lý do đặc biệt. Các lựa chọn thường gặp:

| Library | Vai trò |
|---|---|
| ASM | API cấp thấp để đọc, phân tích và ghi bytecode |
| Byte Buddy | API cấp cao hơn để tạo/rebase/redefine class và gắn advice |
| Javassist | API thao tác bytecode/class ở mức trừu tượng khác |

Chọn phiên bản library có hỗ trợ class file version của JDK mục tiêu. Kiểm thử class file đã biến đổi bằng verifier/runtime thật, không chỉ bằng unit test của transformer.

### 9.4. Ví dụ ý tưởng chèn timing advice

Một method instrumentation thường cần:

1. Ghi timestamp lúc method bắt đầu.
2. Thực thi body gốc.
3. Ghi timestamp khi method kết thúc.
4. Ghi nhận duration cả khi method ném exception.
5. Bảo đảm không làm thay đổi giá trị trả về hoặc exception gốc.

~~~java
long start = System.nanoTime();
try {
    return originalCall();
} finally {
    long elapsed = System.nanoTime() - start;
    Recorder.record(methodId, elapsed);
}
~~~

Đây là pseudocode minh họa semantics. Bytecode transformer phải xử lý mọi return opcode, exception handler, synchronized method và kiểu dữ liệu trả về. Advice code cũng cần tránh gọi ngược vào method đang bị instrument gây recursion.

## 10. Classloader identity và phạm vi transformation

Trong Java, identity của một class không chỉ là tên binary. Nó gắn với defining classloader. Hai class cùng tên được định nghĩa bởi hai classloader khác nhau là hai kiểu khác nhau.

~~~mermaid
flowchart TD
    A["Class bytes: com.example.Plugin"] --> B["ApplicationClassLoader"]
    A --> C["PluginClassLoader"]
    B --> D["Class identity A"]
    C --> E["Class identity B"]
    D -. "khác defining loader" .- E
~~~

Một agent có thể thấy cùng class name được load nhiều lần bởi nhiều loader. Nếu chỉ lọc theo tên, agent có thể instrument nhầm hoặc instrument quá nhiều.

### 10.1. Classloader null và bootstrap classes

Trong transformer, `loader == null` thường chỉ bootstrap classloader. Các class nền tảng có thể được nạp trước hoặc trong giai đoạn rất sớm của JVM. Instrument chúng khó hơn vì:

- Agent có thể phụ thuộc vào class chưa có sẵn ở bootstrap.
- Việc load helper class có thể tạo vòng lặp hoặc classloader visibility issue.
- Thay đổi JDK class có thể phá vỡ giả định nội bộ.
- Nhiều class nền tảng không modifiable hoặc có hạn chế đặc biệt.

Chỉ instrument bootstrap classes khi có nhu cầu rõ ràng và kiểm thử kỹ trên từng JDK.

### 10.2. Helper classes và bootstrap search

Nếu bytecode đã biến đổi gọi helper class, defining classloader của target phải nhìn thấy helper đó. Một agent có thể dùng:

~~~java
inst.appendToBootstrapClassLoaderSearch(agentHelperJar);
~~~

hoặc:

~~~java
inst.appendToSystemClassLoaderSearch(agentHelperJar);
~~~

Đây là thay đổi class search path của loader tương ứng, không phải cách chung để giải quyết mọi class visibility. Cần tránh:

- Đưa nhầm phiên bản helper vào bootstrap namespace.
- Split package và xung đột class name.
- Đưa thư viện lớn vào bootstrap gây ảnh hưởng toàn JVM.
- Làm lộ implementation detail của agent cho application code.

### 10.3. Tránh classloader leak trong agent

Agent thường sống lâu hơn application classloader của plugin/webapp. Nếu static registry của agent giữ `Class`, `ClassLoader`, `Method`, `ProtectionDomain` hoặc object thuộc plugin, classloader có thể không được unload.

Các biện pháp:

- Dùng weak/soft reference có chủ đích cho metadata phù hợp.
- Gỡ listener/transformer khi plugin lifecycle kết thúc.
- Xóa cache theo classloader.
- Không giữ class object trong static map vô thời hạn.
- Kiểm tra classloader statistics và heap dump khi nghi ngờ leak.

## 11. Module system trên JDK 9+

Java Platform Module System giới hạn module nào đọc module nào và package nào được export/open. Agent có thể gặp lỗi `IllegalAccessError`, `InaccessibleObjectException` hoặc lỗi reflective access khi helper code truy cập package không được mở.

### 11.1. exports và opens khác nhau

- **exports:** cho phép module khác truy cập public types trong package theo quy tắc module.
- **opens:** cho phép deep reflection vào package, kể cả truy cập member không public theo cơ chế reflection được hỗ trợ.

Một agent dùng reflection sâu có thể cần package được opens. Một helper gọi public type từ module khác có thể cần read edge và export phù hợp.

### 11.2. --add-exports và --add-opens

Ví dụ cấu hình lúc startup:

~~~bash
java \
  --add-exports java.base/sun.nio.ch=ALL-UNNAMED \
  --add-opens java.base/java.lang=ALL-UNNAMED \
  -javaagent:agent.jar \
  -jar service.jar
~~~

Đây là ví dụ minh họa quyền truy cập, không phải khuyến nghị mở các package JDK nội bộ rộng rãi. Chỉ cấp quyền cần thiết cho module/agent cụ thể và kiểm tra trên JDK mục tiêu.

### 11.3. redefineModule

Instrumentation API cung cấp `redefineModule()` để thêm một số quan hệ module khi module modifiable:

~~~java
inst.redefineModule(
    targetModule,
    extraReads,
    extraExports,
    extraOpens,
    extraUses,
    extraProvides
);
~~~

Các thay đổi này có tính chất bổ sung theo API; agent không dùng nó để tùy ý xóa các quan hệ module hiện có. Cần xác định đúng module, package và module đích được cấp quyền.

## 12. Tương thích JDK và bytecode library

Agent chạy bên trong process ứng dụng, nên tương thích không chỉ là “JAR compile được”. Phải xét cả:

- Java version mà agent bytecode được biên dịch.
- JDK vendor/version của target JVM.
- Class file version của class cần transform.
- Instrumentation API và Attach API có sẵn hay không.
- Module system và encapsulation.
- Bytecode library version.
- Classloader framework, application server và plugin model.
- Collector/runtime flags và agent khác cùng process.

### 12.1. Baseline Java của agent

Nếu agent cần hỗ trợ nhiều JDK, hãy chọn baseline bytecode thấp nhất trong phạm vi hỗ trợ và tránh gọi API chỉ có ở JDK mới nếu không có cơ chế tương thích. Module-aware transformer method được thêm từ Java 9; agent biên dịch cho Java 8 cần cân nhắc cách tương tác với API mới.

### 12.2. Class file version

Một bytecode library cũ có thể không đọc được class file mới. Khi JDK nâng cấp, application có thể bắt đầu tạo class có version hoặc attribute mới dù source code không thay đổi nhiều. Cần:

1. Xác định class file version của target.
2. Kiểm tra support matrix của bytecode library.
3. Chạy test trên đúng JDK/vendor.
4. Kiểm tra verify/link/load và behavior của transformed class.
5. Kiểm thử records, sealed classes, lambda, modules và preview features nếu ứng dụng dùng.

### 12.3. Multi-release JAR và classloader đặc thù

Một multi-release JAR có thể chứa class implementation khác nhau theo JDK version. Agent không nên giả định mọi runtime đều nhìn thấy cùng một byte array. Application server, OSGi, plugin framework và custom classloader cũng có thể thay đổi cách class được tìm và định nghĩa.

## 13. Bảo mật của Java agent

Agent có thể quan sát và thay đổi bytecode của ứng dụng. Một agent không đáng tin cậy có thể:

- Đọc dữ liệu trong memory, request, token hoặc credential.
- Thay đổi logic xác thực/ủy quyền.
- Chèn network call hoặc ghi dữ liệu ra ngoài.
- Thay đổi kết quả method, exception và control flow.
- Ghi lại stack trace hoặc payload nhạy cảm.
- Gây denial of service bằng CPU, allocation, lock hoặc I/O.

Vì agent chạy trong process ứng dụng, không nên coi nó là plugin bị cô lập. Việc cho phép nạp agent tương đương trao một mức tin cậy rất cao đối với mã được nạp.

### 13.1. Quản lý nguồn gốc agent

Trước khi triển khai:

- Chỉ dùng agent từ repository/vendor được phê duyệt.
- Xác minh checksum hoặc provenance của artifact.
- Pin version thay vì tải latest tùy ý lúc startup.
- Kiểm tra manifest và dependency tree.
- Quét dependency và kiểm soát license/supply chain theo quy trình tổ chức.
- Lưu lại agent version và hash trong deployment metadata.

JAR signing chỉ có ý nghĩa khi hệ thống triển khai thực sự kiểm tra chữ ký và trust policy; sự tồn tại của chữ ký không tự chứng minh agent an toàn.

### 13.2. Kiểm soát dynamic attach

Dynamic attach cho phép agent được nạp sau khi service chạy. Nên:

- Giới hạn user/process được phép attach.
- Tắt hoặc hạn chế attach nếu môi trường không cần.
- Dùng startup agent đã được khai báo khi cần instrumentation thường trực.
- Audit PID, operator, thời điểm, agent path và version.
- Theo dõi warning/flag về dynamic agent loading theo JDK.
- Không cấp quyền attach rộng cho user không tin cậy.

### 13.3. Agent không phải security boundary

Không dùng một agent như cơ chế duy nhất để bảo vệ ứng dụng khỏi mã khác trong cùng JVM. Một agent khác có quyền tương đương có thể thay đổi transformer chain hoặc bytecode. Ranh giới bảo mật thực sự cần được thực thi ở OS, container, process identity, filesystem, network và deployment control.

### 13.4. Secret và telemetry

Instrumentation có thể vô tình ghi:

- Authorization header, cookie hoặc access token.
- Query parameter và request body.
- SQL statement chứa dữ liệu.
- File path và endpoint nội bộ.
- Giá trị field trong object.

Thu thập tối thiểu, mask/redact theo schema và hạn chế retention. Không dump toàn bộ method arguments hoặc object graph nếu không có lý do và chính sách dữ liệu phù hợp.

## 14. Hiệu năng và độ ổn định

Instrumentation thêm công việc vào đường thực thi. Một probe rất nhỏ trong một method được gọi hàng triệu lần mỗi giây có thể tạo overhead đáng kể.

### 14.1. Nguồn overhead

- Chi phí gọi helper/probe ở mỗi method entry/exit.
- Đọc clock hoặc lấy stack trace.
- Allocation cho event/context.
- Lock contention trong recorder.
- I/O hoặc network export đồng bộ.
- Bytecode lớn hơn, ảnh hưởng JIT compilation và code cache.
- Startup chậm do transform nhiều class.
- Classloader/cache retention.

### 14.2. Giảm overhead

- Chỉ instrument package/class/method cần thiết.
- Dùng sampling hoặc rate limiting nếu phù hợp.
- Tránh tạo object cho mỗi event nếu có thể.
- Dùng buffer/async exporter có giới hạn và backpressure.
- Tránh lock toàn cục trên hot path.
- Không thực hiện I/O đồng bộ trong advice.
- Giới hạn stack depth và payload.
- Đo overhead bằng benchmark và production canary.

### 14.3. Không thay đổi semantics

Một transformer cần giữ đúng hành vi gốc:

- Giữ nguyên return value và exception.
- Không nuốt exception nghiệp vụ.
- Bảo toàn synchronized/monitor behavior.
- Không đổi thứ tự side effect.
- Tránh gọi lại method bị instrument gây recursion.
- Đảm bảo cleanup trong finally.
- Cẩn thận với constructor, static initializer và native method.

Constructor đặc biệt nhạy vì bytecode có quy tắc về lời gọi `super()`/`this()` trước khi object được khởi tạo. Không chèn code tùy tiện trước điểm khởi tạo hợp lệ.

### 14.4. Failure mode

Một agent có thể:

- Làm startup thất bại.
- Làm class không verify được.
- Gây deadlock do class loading hoặc lock.
- Tạo memory/classloader leak.
- Làm tăng tail latency.
- Gây crash nếu dùng native/JVMTI sai.

Agent nên có cơ chế fail-fast hoặc fail-open được quyết định rõ theo mục đích. Với agent bảo mật, fail-open có thể bỏ qua kiểm soát quan trọng; với agent quan sát, fail-open có thể giúp ứng dụng tiếp tục chạy khi telemetry hỏng. Quyết định này phải được thiết kế và kiểm thử, không để ngẫu nhiên.

## 15. Kiểm thử transformer và agent

Kiểm thử không chỉ xác nhận callback đã chạy. Cần kiểm tra bytecode kết quả và semantics.

### 15.1. Unit test cho transformer

- Class được instrument đúng filter.
- Class ngoài scope trả về null.
- Transformer không sửa input buffer.
- Output có thể parse/verify.
- Transform lặp không tạo instrumentation trùng.
- Nhiều classloader cùng tên được xử lý đúng.
- Null bootstrap loader được xử lý.
- Class đang redefine/retransform được xử lý theo nhánh phù hợp.

### 15.2. Integration test trên JVM thật

Chạy test process với:

~~~bash
java -javaagent:agent.jar=test-mode -jar agent-integration-tests.jar
~~~

Kiểm tra:

- Agent manifest và premain.
- Startup order với agent khác.
- Class loading trước/sau đăng ký transformer.
- Retransformation và redefinition capability.
- Module access trên JDK 9+.
- JDK thấp nhất và cao nhất trong support matrix.
- Application server/custom classloader nếu có.

### 15.3. Test hiệu năng

Đo baseline không agent và có agent trong workload tương đương:

- Throughput.
- p50/p95/p99 latency.
- CPU utilization.
- Allocation rate và GC frequency.
- Startup time.
- Heap/native memory.
- JFR execution samples và lock contention.

Đừng chỉ đo một method microbenchmark nếu agent instrument nhiều package và thread trong production.

## 16. Chẩn đoán lỗi agent/instrumentation

### 16.1. Agent không được nạp

Kiểm tra:

1. Đường dẫn JAR và quyền đọc.
2. Manifest có đúng `Premain-Class` hoặc `Agent-Class`.
3. Entry class có đúng package/name và method signature.
4. Dependency của agent có thể load được.
5. Agent bytecode có tương thích JDK.
6. Với dynamic attach, Attach API và attach mechanism có được hỗ trợ.

### 16.2. Class không được instrument

Nguyên nhân thường gặp:

- Class đã load trước khi transformer đăng ký.
- Filter class name không đúng internal name.
- Class được load bởi classloader khác.
- Class không modifiable.
- Transformer bị gỡ hoặc capability không được bật.
- Event/agent chỉ bật trên một số code path.

Kiểm tra class load logs:

~~~bash
java -Xlog:class+load=info,class+unload=info -javaagent:agent.jar -jar app.jar
~~~

Unified logging có từ JDK 9; với JDK cũ dùng cơ chế logging class phù hợp với phiên bản đó.

### 16.3. VerifyError hoặc ClassFormatError

Các nguyên nhân:

- StackMapTable sai.
- Max stack/locals không đúng.
- Branch offset hoặc exception table sai.
- Constant pool hoặc attribute bị ghi hỏng.
- Bytecode library không hiểu class file version.
- Advice chèn vào constructor hoặc control flow không hợp lệ.

Giải pháp:

- Ghi lại class name và agent version.
- Lưu transformed bytes trong môi trường test có kiểm soát.
- Dùng bytecode disassembler/verifier.
- Tái hiện trên đúng JDK và dependency.
- Giảm phạm vi transformation để tìm method gây lỗi.

Không bật dump bytecode có chứa logic hoặc dữ liệu nhạy cảm trong production nếu chưa có kiểm soát lưu trữ.

### 16.4. Module access error

Nếu gặp `IllegalAccessError` hoặc `InaccessibleObjectException`:

- Xác định module chứa target và helper.
- Xác định quan hệ reads/exports/opens còn thiếu.
- Kiểm tra `--add-exports`, `--add-opens` hoặc `redefineModule`.
- Chỉ mở package cần thiết và thu hẹp module đích.

### 16.5. Classloader leak

Nếu Metaspace hoặc class count tăng sau mỗi lần reload:

- Xem classloader statistics.
- Kiểm tra static caches của agent.
- Tìm reference từ agent/system loader đến plugin loader.
- Gỡ listener/transformer và dọn registry theo lifecycle.
- Dùng heap dump/Path to GC Roots để xác định đường giữ classloader.

## 17. Quy trình triển khai agent trong môi trường thực

Một quy trình có thể lặp lại:

1. Xác định câu hỏi cần quan sát hoặc thay đổi.
2. Chọn startup agent hay dynamic attach.
3. Xác định JDK/vendor/classloader/module support matrix.
4. Pin agent và bytecode library version.
5. Kiểm tra manifest, checksum và dependency.
6. Chỉ instrument class/method cần thiết.
7. Kiểm thử bytecode verify, semantics và repeated transformation.
8. Đo overhead với workload đại diện.
9. Triển khai canary và quan sát latency/CPU/GC.
10. Ghi nhận agent version, flags và transformation scope.
11. Chuẩn bị phương án disable/rollback.
12. Kiểm tra sau nâng cấp JDK hoặc agent.

### 17.1. Startup configuration mẫu

~~~bash
java \
  -javaagent:/opt/agents/observability-agent.jar=service=orders,mode=production \
  -Xms1g -Xmx2g \
  -jar service.jar
~~~

Ghi nhận cấu hình hiệu lực trong deployment metadata. Tránh đặt secret trong agent arguments vì chúng có thể xuất hiện trong command line hoặc diagnostic output.

### 17.2. Dynamic diagnostic attach mẫu

~~~bash
jcmd <pid> JFR.start name=agent-check settings=profile duration=60s
~~~

Nếu cần attach một agent, thực hiện bằng tool được phê duyệt, xác minh PID/process identity, lưu lại agent path/hash và audit người thực hiện. Không dùng dynamic attach như cơ chế triển khai mặc định nếu startup agent phù hợp hơn.

## 18. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Java agent và JVMTI agent là một | Java agent dùng Instrumentation API; JVMTI agent là native interface |
| `-javaagent` chạy sau application main | `premain` chạy trước application main |
| Dynamic attach và startup agent giống nhau | Dùng entry point, thời điểm và chính sách khác nhau |
| Đăng ký transformer sẽ sửa mọi class đã load | Class đã load cần retransform/redefine nếu được hỗ trợ |
| `transform()` sửa trực tiếp input bytes | Nên tạo byte array output riêng; trả null nếu không đổi |
| `className` dùng dấu chấm | Dùng internal name với dấu slash |
| Mọi class đều modifiable | JVM có class đặc biệt hoặc class không thể redefine |
| Retransform đọc lại class file từ đĩa | JVM dùng initial bytes lưu cho class và pipeline theo API |
| Retransform luôn gọi mọi transformer | Transformer incapable được xử lý theo cache; capable được gọi lại |
| Redefine có thể thêm field/method tùy ý | Standard instrumentation có giới hạn schema nghiêm ngặt |
| Redefine làm thread đang chạy nhảy ngay sang bytecode mới | Active frame có thể tiếp tục bytecode cũ; invocation mới dùng định nghĩa mới |
| Transformer exception luôn làm class load thất bại | Exception của transformer được xử lý như không có transformation; output bytecode sai vẫn có thể làm load/verify thất bại |
| Agent chỉ có quyền đọc metrics | Agent có thể đọc và thay đổi hành vi trong JVM |
| Thêm helper JAR vào bootstrap là luôn an toàn | Có rủi ro namespace, visibility, conflict và classloader toàn cục |
| JDK nâng cấp không ảnh hưởng agent | Class file version, module access và bytecode library có thể thay đổi |
| JAR có chữ ký thì chắc chắn an toàn | Cần trust policy và xác minh provenance thực sự |
| Agent overhead không đáng kể | Probe trên hot path có thể tăng tail latency và allocation đáng kể |
| Gỡ transformer tự hoàn nguyên bytecode | Remove chỉ ngăn các lần transform sau; phục hồi class cần chiến lược riêng |

## Ghi nhớ

Java agent dùng `premain` với startup option `-javaagent` hoặc `agentmain` qua dynamic attach. Agent nhận `Instrumentation` để đăng ký `ClassFileTransformer`, kiểm tra class và yêu cầu retransformation/redefinition khi JVM cho phép. Transformer nhận class bytes, trả `null` nếu không đổi hoặc trả byte array mới nếu đã biến đổi; bytecode cuối cùng phải hợp lệ với class file version, verifier, classloader và module system.

Load-time transformation áp dụng khi class được định nghĩa; retransformation chạy lại pipeline theo capability của transformer; redefinition nhận bytecode thay thế. Các thao tác trên class đã load có giới hạn schema và không tự làm active stack frame chuyển ngay sang bytecode mới. Nhiều agent có thể tương tác qua transformer chain, vì vậy cần transformation idempotent, thread-safe và kiểm thử tổ hợp.

Agent chạy với quyền của process và có thể quan sát hoặc thay đổi logic ứng dụng. Chỉ nạp artifact có nguồn gốc được kiểm soát, hạn chế dynamic attach, bảo vệ dữ liệu telemetry, đo overhead và chuẩn bị rollback. Khi nâng cấp JDK, bytecode library hoặc framework classloader, phải xác minh lại compatibility matrix và kiểm thử trên runtime thực tế.
