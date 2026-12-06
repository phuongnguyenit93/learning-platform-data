# Instrumentation và khả năng JVM cung cấp

## 1. Instrumentation là gì?

Java Instrumentation là API cho phép một **Java agent** quan sát và tác động có kiểm soát tới quá trình định nghĩa class trong JVM. Agent nhận đối tượng `Instrumentation` từ JVM, đăng ký bộ biến đổi bytecode, truy vấn các class đã được nạp và — nếu JVM hỗ trợ — yêu cầu định nghĩa lại hoặc biến đổi lại class đang chạy.

API này được đưa vào Java 5 trong package `java.lang.instrument`. Nó vẫn được dùng trong công cụ giám sát, profiling, đo coverage, tracing, kiểm thử và các framework cần bổ sung hành vi vào bytecode.

Các khả năng chính:

- Đăng ký `ClassFileTransformer` để quan sát hoặc thay đổi bytecode khi class được nạp.
- Liệt kê class đã được nạp và class mà một class loader đã khởi tạo.
- Kiểm tra JVM có hỗ trợ redefine hoặc retransform class hay không.
- Định nghĩa lại bytecode của class đã nạp nếu class và JVM cho phép.
- Ước lượng kích thước bộ nhớ nông của một object bằng `getObjectSize()`.
- Trên JDK mới hơn, dùng các API mở rộng cho retransformation, module và attach agent.

Instrumentation không phải API để đọc toàn bộ heap, đo chính xác dung lượng object graph, tự động profiling CPU hoặc thay thế JMX. Mỗi công cụ có phạm vi riêng.

Bài thuộc chương **Java agent** của module `JAVA_VERSION_JAVA5`. Trọng tâm là phần Java 5 còn áp dụng hiện nay, đồng thời ghi rõ các năng lực được bổ sung sau Java 5 để tránh đưa API mới vào mã nguồn yêu cầu tương thích Java 5.

## 2. Java agent và Instrumentation

Java agent là thành phần được JVM nạp để chạy mã quản trị hoặc biến đổi class. Agent thường có một điểm vào tĩnh nhận đối số cấu hình và đối tượng Instrumentation.

Có hai cách nạp agent:

| Cách nạp | Điểm vào | Thời điểm |
| --- | --- | --- |
| Startup agent | `premain(String, Instrumentation)` | Khi JVM khởi động, trước khi gọi main của ứng dụng |
| Dynamic agent | `agentmain(String, Instrumentation)` | Khi agent được gắn vào JVM đang chạy, nếu runtime cho phép |

Startup agent là lựa chọn dễ kiểm soát hơn cho hệ thống production: agent được khai báo rõ trong lệnh khởi chạy và sẵn sàng trước khi ứng dụng tải class nghiệp vụ.

Dynamic attach hữu ích cho chẩn đoán có mục tiêu nhưng phụ thuộc Attach API, quyền của process và chính sách runtime. JDK mới cũng đang siết việc nạp agent động; phần sau sẽ trình bày ranh giới này.

### 2.1. Instrumentation chỉ được cung cấp cho agent

Ứng dụng Java thông thường không tự gọi constructor để tạo đối tượng `Instrumentation`. JVM truyền đối tượng này cho phương thức `premain` hoặc `agentmain` của agent đã được nạp đúng cách.

Không nên thiết kế ứng dụng phụ thuộc vào một biến static toàn cục để giả lập Instrumentation. Hãy truyền đối tượng này tới thành phần agent cần dùng và giới hạn phạm vi truy cập.

### 2.2. Agent chạy trong cùng JVM với ứng dụng

Agent không phải process sandbox riêng. Mã agent chạy trong JVM đích, có thể tác động đến class loading, hiệu năng, bộ nhớ và dữ liệu mà process có quyền truy cập.

Vì vậy, chỉ nạp agent có nguồn gốc đáng tin cậy. Một agent lỗi hoặc độc hại có thể làm ứng dụng khởi động thất bại, thay đổi hành vi class hoặc làm lộ dữ liệu trong bộ nhớ.

## 3. Startup agent với premain

JVM nhận diện startup agent qua manifest attribute `Premain-Class` trong JAR agent. Class được khai báo phải có phương thức public static `premain` phù hợp.

Chữ ký thường dùng:

```java
public static void premain(
        String agentArgs,
        Instrumentation instrumentation) {
    // Khởi tạo agent và đăng ký transformer.
}
```

`agentArgs` là chuỗi tùy chọn lấy từ phần sau dấu bằng trong tham số `-javaagent`. `instrumentation` là đối tượng do JVM cung cấp.

Ví dụ agent tối giản:

```java
package example.agent;

import java.lang.instrument.Instrumentation;

public final class MonitoringAgent {

    public static void premain(
            String agentArgs,
            Instrumentation instrumentation) {

        if (instrumentation == null) {
            throw new IllegalStateException(
                    "Instrumentation is not available"
            );
        }

        System.out.println("Agent started: " + agentArgs);

        instrumentation.addTransformer(
                new TracingTransformer()
        );
    }
}
```

Nếu agent không khởi tạo được hoặc `premain` ném exception không được xử lý, JVM có thể dừng khởi động ứng dụng. Vì vậy, startup agent cần kiểm tra cấu hình sớm và đưa lỗi khởi tạo ra log có thể chẩn đoán.

### 3.1. Manifest của agent

Một manifest tối thiểu:

```text
Manifest-Version: 1.0
Premain-Class: example.agent.MonitoringAgent
```

Nếu agent cần redefine hoặc retransform class, khai báo rõ capability tương ứng:

```text
Manifest-Version: 1.0
Premain-Class: example.agent.MonitoringAgent
Can-Redefine-Classes: true
Can-Retransform-Classes: true
```

Hai attribute capability là tùy chọn. Chỉ khai báo khi agent thật sự dùng tính năng đó và đã kiểm tra hỗ trợ trên JVM đích. Khai báo trong manifest không thể buộc một JVM không hỗ trợ tự có thêm capability.

### 3.2. Khởi chạy ứng dụng với agent

Cú pháp:

```text
java -javaagent:monitoring-agent.jar -jar application.jar
```

Truyền đối số riêng cho agent:

```text
java -javaagent:monitoring-agent.jar=profile=light,trace=false -jar application.jar
```

JVM gọi `premain` trước `main` của ứng dụng. Nếu khai báo nhiều `-javaagent`, các agent startup được gọi theo thứ tự xuất hiện trên command line.

Không đặt secret như password hoặc token trực tiếp trong agent argument nếu chúng có thể xuất hiện trong process listing, log khởi chạy hoặc hệ thống quản trị.

### 3.3. Tạo JAR agent

Một quy trình build khái quát:

```text
javac -d build/classes src/example/agent/MonitoringAgent.java src/example/agent/TracingTransformer.java
jar cfm monitoring-agent.jar MANIFEST.MF -C build/classes .
```

Các lệnh minh họa cách biên dịch class và đóng gói manifest. JDK hiện đại không còn hỗ trợ mọi mức source/target rất cũ; nếu phải tạo bytecode chạy trên JVM cũ, cần toolchain phù hợp và kiểm tra giới hạn class-file version.

## 4. ClassFileTransformer: điểm mở rộng bytecode

`ClassFileTransformer` là interface mà agent đăng ký để nhận callback khi JVM định nghĩa class hoặc thực hiện thao tác redefine/retransform phù hợp.

Phương thức Java 5:

```java
byte[] transform(
        ClassLoader loader,
        String className,
        Class<?> classBeingRedefined,
        ProtectionDomain protectionDomain,
        byte[] classfileBuffer)
        throws IllegalClassFormatException;
```

Ý nghĩa tham số:

| Tham số | Ý nghĩa |
| --- | --- |
| `loader` | Class loader đang định nghĩa class; có thể là null với bootstrap loader |
| `className` | Tên nội bộ của class, dùng dấu slash, ví dụ `com/example/OrderService` |
| `classBeingRedefined` | Class hiện có khi redefine/retransform; null khi nạp class lần đầu |
| `protectionDomain` | ProtectionDomain gắn với class definition |
| `classfileBuffer` | Bytecode class file đầu vào cho lần biến đổi |

Transformer trả về:

- Mảng byte mới nếu muốn thay bytecode.
- `null` nếu không thay đổi class.

Không sửa trực tiếp mảng `classfileBuffer` được truyền vào. Khi biến đổi, tạo byte array đầu ra mới theo hợp đồng của thư viện bytecode.

### 4.1. Transformer chỉ quan sát class

Ví dụ sau chỉ ghi nhận class mục tiêu và trả null, nghĩa là không thay đổi bytecode:

```java
package example.agent;

import java.lang.instrument.ClassFileTransformer;
import java.lang.instrument.IllegalClassFormatException;
import java.security.ProtectionDomain;

public final class TracingTransformer
        implements ClassFileTransformer {

    public byte[] transform(
            ClassLoader loader,
            String className,
            Class<?> classBeingRedefined,
            ProtectionDomain protectionDomain,
            byte[] classfileBuffer)
            throws IllegalClassFormatException {

        if ("com/example/OrderService".equals(className)) {
            System.out.println(
                    "Observed OrderService, loader=" + loader
            );
        }

        return null;
    }
}
```

Tên class trong callback dùng dấu slash, không phải dấu chấm. Ví dụ `com.example.OrderService` trong mã Java tương ứng với `com/example/OrderService` trong tham số `className`.

Ví dụ này là transformer quan sát. Nó không chèn logging vào method, không sửa method body và không thay đổi class file.

### 4.2. Biến đổi bytecode thực sự

Để thay đổi bytecode, transformer cần đọc class file, sửa cấu trúc class và trả về byte array hợp lệ. Instrumentation API không cung cấp bộ API cấp cao để thêm method hoặc chèn instruction Java.

Các thư viện bytecode được duy trì như ASM hoặc Byte Buddy thường được dùng cho công việc này. Chọn phiên bản tương thích với class-file version và JDK mục tiêu; không tự sửa bytecode bằng thao tác chuỗi hoặc thay thế byte tùy tiện.

Quy trình khái quát:

1. Kiểm tra class name và loại class cần biến đổi.
2. Phân tích `classfileBuffer` bằng thư viện bytecode.
3. Thực hiện thay đổi nhỏ, có giới hạn và xác định rõ.
4. Tạo byte array class file mới.
5. Trả byte array cho JVM.
6. Kiểm thử class được tải, verify, link và chạy đúng trên JDK mục tiêu.

Một byte array không hợp lệ có thể làm class loading hoặc redefine thất bại. Transformer cần xử lý lỗi có chủ đích và không làm hỏng các class không thuộc phạm vi.

### 4.3. Lỗi trong transformer

Nếu transformer trả `null`, JVM tiếp tục với bytecode hiện tại hoặc đầu ra của transformer trước đó trong chuỗi.

Nếu transformer ném exception, JVM không coi exception đó như lỗi nghiệp vụ được ném ngược trực tiếp về caller của class loading; các transformer tiếp theo vẫn có thể được gọi và thao tác class vẫn có thể tiếp tục như thể transformer này không tạo thay đổi. Vì vậy, transformer cần tự ghi diagnostic đã làm sạch và có cơ chế quan sát lỗi.

Nếu transformer trả bytecode sai định dạng hoặc không tương thích, JVM có thể từ chối class bằng lỗi định dạng hoặc liên kết. Không nuốt lỗi biến đổi rồi giả định class đã được instrument thành công.

## 5. Đăng ký và gỡ transformer

Java 5 cung cấp:

```java
instrumentation.addTransformer(transformer);
instrumentation.removeTransformer(transformer);
```

Đăng ký transformer để nhận các lần class definition xảy ra sau thời điểm đăng ký. Transformer không tự chạy lại trên mọi class đã được nạp trước đó.

Muốn tác động tới class đã nạp, agent phải dùng redefine/retransform nếu JVM hỗ trợ và class có thể sửa đổi.

### 5.1. Gỡ transformer khi không còn cần

`removeTransformer` yêu cầu JVM gỡ transformer đã đăng ký. Nếu transformer đang được gọi hoặc class loading diễn ra đồng thời, một số callback đã bắt đầu vẫn có thể hoàn tất.

Do đó, sau khi gỡ transformer, không giả định mọi hoạt động liên quan đã dừng tức thì. Quản lý trạng thái transformer sao cho callback đang chạy không truy cập tài nguyên đã bị giải phóng.

### 5.2. Transformer phải an toàn khi có nhiều luồng

Class loading có thể diễn ra đồng thời trên nhiều thread. Không giả định callback `transform` chỉ chạy trên một thread.

Transformer nên:

- Tránh state mutable dùng chung hoặc bảo vệ state đúng cách.
- Không block trên I/O mạng hoặc thao tác chậm.
- Giới hạn log, không ghi mọi class không cần thiết.
- Không gọi ngược vào code ứng dụng đang trong quá trình khởi tạo.
- Tránh gây vòng lặp class loading do chính transformer kích hoạt.
- Không giữ class loader hoặc Class object lâu hơn nhu cầu.

Một transformer được gọi trong giai đoạn class loading nhạy cảm. Việc tải thêm dependency, khởi tạo logging phức tạp hoặc chờ lock có thể gây chậm, deadlock hoặc đệ quy biến đổi.

## 6. Truy vấn class đã được nạp

Instrumentation cho phép lấy danh sách class hiện đang được JVM nạp:

```java
Class<?>[] classes =
        instrumentation.getAllLoadedClasses();

System.out.println("Loaded classes: " + classes.length);
```

Phương thức `getAllLoadedClasses()` trả về mảng Class đại diện cho class đang được nạp trong JVM tại thời điểm truy vấn. Đây là góc nhìn toàn JVM, không chỉ riêng class loader của ứng dụng agent.

Có thể lọc theo tên:

```java
Class<?>[] classes =
        instrumentation.getAllLoadedClasses();

for (int i = 0; i < classes.length; i++) {
    Class<?> type = classes[i];

    if ("com.example.OrderService".equals(type.getName())) {
        System.out.println(
                "Found OrderService, loader=" + type.getClassLoader()
        );
    }
}
```

Tên class giống nhau không đảm bảo là cùng một class runtime. Hai class cùng tên được định nghĩa bởi hai class loader khác nhau là hai định nghĩa độc lập.

### 6.1. getInitiatedClasses khác getAllLoadedClasses

`getInitiatedClasses(ClassLoader loader)` trả về các class mà class loader được chỉ định đã khởi tạo theo quan hệ initiating loader.

Điều này khác với việc class loader trực tiếp định nghĩa class. Một loader có thể yêu cầu loader khác tải class; vì vậy, không dùng `getInitiatedClasses` như danh sách chỉ chứa class do loader đó define.

Ví dụ:

```java
Class<?>[] initiated =
        instrumentation.getInitiatedClasses(applicationClassLoader);

for (int i = 0; i < initiated.length; i++) {
    System.out.println(initiated[i].getName());
}
```

Nếu cần biết class loader nào định nghĩa class cụ thể, đọc `Class.getClassLoader()` trên từng Class object. Với bootstrap loader, giá trị có thể là null.

### 6.2. Danh sách class là snapshot tại thời điểm gọi

Class có thể được nạp hoặc unload sau khi mảng trả về được tạo. Không dùng một lần gọi `getAllLoadedClasses()` làm danh sách đồng bộ tuyệt đối cho toàn bộ thời gian chạy.

Nếu cần xu hướng, lấy mẫu định kỳ và gắn timestamp/process identity. Nếu cần biết sự kiện class loading theo thời điểm, kết hợp transformer, logging hoặc JFR phù hợp runtime.

## 7. Ước lượng kích thước object

`Instrumentation.getObjectSize(Object objectToSize)` trả về ước lượng dung lượng lưu trữ mà JVM dùng cho object được chỉ định.

Ví dụ:

```java
Object sample = new Object();

long shallowSize =
        instrumentation.getObjectSize(sample);

System.out.println("Approximate size: " + shallowSize);
```

Đây là kích thước nông của object được truyền vào. Nó không cộng đệ quy các object được tham chiếu từ field của object đó.

Ví dụ một object có field trỏ tới một mảng lớn, `getObjectSize` không cộng toàn bộ mảng và các phần tử vào kết quả. Kích thước thực tế còn phụ thuộc JVM implementation, object layout, alignment và cấu hình runtime.

### 7.1. Không dùng getObjectSize để đo toàn bộ heap

Không dùng API này để thay thế:

- Heap dump và phân tích retained size.
- `MemoryMXBean` hoặc `MemoryPoolMXBean`.
- Công cụ profiler và JFR.
- Phân tích dominator tree hoặc GC roots.

Có thể dùng getObjectSize để so sánh ước lượng shallow size của một số instance cùng runtime, nhưng không coi kết quả là số byte chính xác, ổn định giữa JVM hoặc phiên bản.

## 8. Redefine class: định nghĩa lại class đã nạp

`Instrumentation.redefineClasses(ClassDefinition...)` cho phép agent cung cấp định nghĩa class mới cho class đã được nạp, nếu JVM hỗ trợ và class có thể sửa đổi.

Trước khi gọi, kiểm tra:

- `isRedefineClassesSupported()`: JVM có hỗ trợ redefine không.
- `isModifiableClass(Class)`: class cụ thể có thể sửa đổi không.
- Agent JAR có khai báo `Can-Redefine-Classes: true` nếu chạy qua agent manifest.

Ví dụ khung đặt trong một lớp agent; phương thức khai báo các checked exception mà API có thể ném:

```java
import java.lang.instrument.ClassDefinition;
import java.lang.instrument.Instrumentation;
import java.lang.instrument.UnmodifiableClassException;

public final class RedefinitionSupport {

    public static void redefine(
            Instrumentation instrumentation,
            Class<?> targetClass,
            byte[] newClassBytes)
            throws ClassNotFoundException, UnmodifiableClassException {

        if (!instrumentation.isRedefineClassesSupported()) {
            throw new UnsupportedOperationException(
                    "Class redefinition is not supported"
            );
        }

        if (!instrumentation.isModifiableClass(targetClass)) {
            throw new UnsupportedOperationException(
                    "Target class is not modifiable"
            );
        }

        ClassDefinition definition =
                new ClassDefinition(targetClass, newClassBytes);

        instrumentation.redefineClasses(
                new ClassDefinition[] { definition }
        );
    }
}
```

`newClassBytes` là bytecode đã được ứng dụng biên dịch và kiểm tra trước khi gọi phương thức. Bytecode phải tương ứng đúng class mục tiêu và tuân theo giới hạn redefine của JVM.

### 8.1. Giới hạn cấu trúc class

HotSwap/redefine tiêu chuẩn chủ yếu cho phép thay đổi phần triển khai method. Không dựa vào redefine để thay đổi schema của class đang chạy.

Các thay đổi thường không được hỗ trợ:

- Thêm hoặc xóa field.
- Thêm hoặc xóa method.
- Đổi tên field hoặc method.
- Thay đổi chữ ký method.
- Thay đổi superclass hoặc tập interface đã implement.

Các giới hạn cụ thể được quy định bởi JVM và implementation. Hãy kiểm tra tài liệu runtime đích; nếu cần thay đổi cấu trúc class, dùng quy trình restart/redeploy hoặc thiết kế extension phù hợp.

### 8.2. Ảnh hưởng đến method đang chạy

Khi class được redefine, các invocation mới dùng định nghĩa method mới sau khi thao tác hoàn tất. Stack frame đang thực thi method cũ có thể tiếp tục chạy bytecode cũ cho tới khi frame đó kết thúc.

Redefine cũng không chạy lại static initializer chỉ vì class được định nghĩa lại. Không giả định static field được reset hoặc mọi object instance được tạo lại.

Vì vậy, redefine phù hợp cho một số thay đổi method body trong công cụ phát triển hoặc chẩn đoán; không phải cơ chế triển khai thay thế an toàn cho mọi thay đổi ứng dụng.

## 9. Retransform class: biến đổi lại class đang chạy

Retransformation được bổ sung trong Java 6. API cho phép JVM tạo lại luồng biến đổi của class đã nạp và gọi lại các transformer có đăng ký hỗ trợ retransformation.

Các API chính:

```java
instrumentation.isRetransformClassesSupported();
instrumentation.addTransformer(transformer, true);
instrumentation.retransformClasses(targetClass);
```

Tham số `true` ở overload `addTransformer` đánh dấu transformer có khả năng được gọi lại khi retransformation. Overload này và API retransform không có trong Java 5.

### 9.1. Kiểm tra capability trước khi dùng

```java
import java.lang.instrument.Instrumentation;
import java.lang.instrument.UnmodifiableClassException;

public final class RetransformationSupport {

    public static void retransform(
            Instrumentation instrumentation,
            Class<?> targetClass)
            throws UnmodifiableClassException {

        if (!instrumentation.isRetransformClassesSupported()) {
            throw new UnsupportedOperationException(
                    "Retransformation is not supported"
            );
        }

        if (!instrumentation.isModifiableClass(targetClass)) {
            throw new UnsupportedOperationException(
                    "Target class is not modifiable"
            );
        }

        instrumentation.retransformClasses(targetClass);
    }
}
```

Agent manifest phải khai báo `Can-Retransform-Classes: true` và runtime phải hỗ trợ capability. Nếu thiếu điều kiện, API có thể báo unsupported hoặc class không modifiable.

### 9.2. Redefine và retransform khác nhau thế nào?

| Tiêu chí | Redefine | Retransform |
| --- | --- | --- |
| Đầu vào chính | ClassDefinition chứa bytecode mới do agent cung cấp | JVM tái tạo luồng biến đổi từ định nghĩa class hiện có |
| Mục đích | Thay định nghĩa class bằng bytes mới | Yêu cầu áp dụng lại transformer có hỗ trợ |
| Capability | `isRedefineClassesSupported()` | `isRetransformClassesSupported()` |
| Transformer | Có thể được gọi trong quá trình redefine | Transformer đăng ký retransform-capable được gọi lại |
| Phiên bản API | Java 5 | Java 6 |

Trong retransformation, transformer không hỗ trợ retransform không được gọi lại; đầu ra trước đó của chúng được JVM dùng lại theo hợp đồng API. Transformer hỗ trợ retransform được gọi lại để tạo phần biến đổi mới.

Không nhầm retransformation với việc tải class lần thứ hai bằng class loader mới. Nó tác động tới class đã nạp trong namespace hiện tại.

## 10. Capability của JVM và giới hạn theo class

Không phải JVM nào cũng hỗ trợ mọi tính năng Instrumentation. Ngay cả khi runtime hỗ trợ redefine/retransform, một class cụ thể vẫn có thể không modifiable.

Các phép kiểm tra cần dùng:

| Phương thức | Câu hỏi |
| --- | --- |
| `isRedefineClassesSupported()` | JVM có hỗ trợ redefine class không? |
| `isRetransformClassesSupported()` | JVM có hỗ trợ retransform class không? |
| `isModifiableClass(Class)` | Class cụ thể có thể redefine/retransform không? |
| `isNativeMethodPrefixSupported()` | JVM có hỗ trợ native method prefix không? |

`isNativeMethodPrefixSupported` và `setNativeMethodPrefix` thuộc phần API được bổ sung sau Java 5. Chỉ dùng khi agent thật sự cần cơ chế xử lý native method và đã xác minh provider hỗ trợ.

Không hard-code giả định rằng mọi HotSpot, OpenJ9 hoặc JVM embedded đều có capability giống nhau. Kiểm tra runtime thực tế và xử lý trường hợp không hỗ trợ như một nhánh cấu hình bình thường.

### 10.1. Kiểm tra class trước khi sửa

Ngay cả khi JVM hỗ trợ redefine, một số loại class như primitive class hoặc array class không thể sửa đổi. Dùng `isModifiableClass` thay vì suy luận chỉ từ việc có Class object.

Nếu một class không modifiable, không lặp lại redefine/retransform vô hạn. Ghi nhận class bị bỏ qua và tiếp tục theo chính sách của agent.

## 11. Phạm vi Java 5 và API được bổ sung sau đó

Java agent là chủ đề gắn với Java 5, nhưng nhiều năng lực thường thấy trong công cụ hiện đại được bổ sung qua các phiên bản tiếp theo.

| Năng lực | Mốc phiên bản |
| --- | --- |
| `premain` và `Instrumentation` | Java 5 |
| `ClassFileTransformer` và transform khi nạp class | Java 5 |
| `getAllLoadedClasses`, `getInitiatedClasses` | Java 5 |
| `getObjectSize` | Java 5 |
| `redefineClasses` và kiểm tra redefine | Java 5 |
| `addTransformer(transformer, canRetransform)` | Java 6 |
| `retransformClasses` | Java 6 |
| `appendToBootstrapClassLoaderSearch` và `appendToSystemClassLoaderSearch` | Java 6 |
| `agentmain` và Attach API | Java 6 |
| Module-aware transformation và module redefinition | Java 9 |

Java 5 vẫn là nền tảng của startup agent và class transformation. Khi viết mã cần chạy trên Java 5, không gọi các phương thức được đánh dấu Java 6 hoặc mới hơn.

### 11.1. Package module trên JDK 9+

Từ Java 9, `java.lang.instrument` thuộc module `java.instrument`. Ứng dụng dạng named module có thể cần khai báo dependency module phù hợp khi compile/run agent.

Module system cũng làm thay đổi cách truy cập package nội bộ. Không dựa vào việc agent có thể phản chiếu hoặc truy cập mọi package JDK như trên các runtime cũ.

Instrumentation API mới có khả năng điều chỉnh một số quan hệ module qua `redefineModule`, nhưng đây là năng lực JDK 9+ và cần chính sách module rõ ràng. Không dùng nó như cách mở toàn bộ JDK internals một cách tùy tiện.

## 12. Dynamic attach và agentmain

Dynamic attach cho phép một công cụ gắn agent vào JVM đang chạy. Agent JAR khai báo `Agent-Class` trong manifest và cung cấp phương thức `agentmain`.

Manifest ví dụ:

```text
Manifest-Version: 1.0
Agent-Class: example.agent.LiveDiagnosticAgent
Can-Redefine-Classes: true
Can-Retransform-Classes: true
```

Điểm vào:

```java
public final class LiveDiagnosticAgent {

    public static void agentmain(
            String agentArgs,
            Instrumentation instrumentation) {

        // Khởi tạo chức năng chẩn đoán có giới hạn.
    }
}
```

Agent động được nạp sau khi JVM đã chạy. Vì vậy, transformer mới không tự quan sát lại mọi class đã được nạp trước đó. Muốn tác động tới class hiện có, phải dùng retransform/redefine nếu runtime và class hỗ trợ.

### 12.1. Attach API không thuộc Java 5

Attach API được cung cấp từ Java 6 trong JDK tooling, với package `com.sun.tools.attach`. Từ JDK 9, nó nằm trong module `jdk.attach`.

Ví dụ khái quát từ một công cụ attach chạy ở process khác:

```java
import com.sun.tools.attach.VirtualMachine;

public final class AgentAttacher {

    public static void loadAgent(
            String targetProcessId,
            String agentPath) throws Exception {

        VirtualMachine vm = VirtualMachine.attach(targetProcessId);

        try {
            vm.loadAgent(agentPath, "mode=summary");
        } finally {
            vm.detach();
        }
    }
}
```

Đoạn này là mã Java 6+ chạy trong công cụ quản trị, không phải trong Java 5 agent. Process gọi attach cần quyền phù hợp với JVM đích và hệ điều hành.

### 12.2. JDK 21+ và cảnh báo nạp agent động

JEP 451 đưa ra cảnh báo khi agent được nạp động trong JDK 21 nhằm chuẩn bị cho việc hạn chế dynamic loading trong tương lai. Tùy chọn `-XX:+EnableDynamicAgentLoading` cho phép tổ chức thể hiện rõ ý định bật khả năng này trên runtime hỗ trợ.

Không phụ thuộc dynamic attach như đường vận hành mặc định của sản phẩm. Với agent cần thiết cho production, ưu tiên khai báo startup agent bằng `-javaagent`. Nếu cần attach để chẩn đoán, hãy xác định trước JDK, quyền process, cảnh báo runtime và chính sách triển khai.

Startup agent và dynamic agent là hai cơ chế khác nhau; cảnh báo về dynamic loading không đồng nghĩa `-javaagent` lúc khởi động bị vô hiệu hóa.

## 13. Bảo vệ agent và giới hạn tác động

Agent có quyền tác động rộng trong JVM. Một agent có thể đọc dữ liệu trong process, quan sát class, thay đổi bytecode và ảnh hưởng tới độ trễ.

Các nguyên tắc vận hành:

- Chỉ nạp agent từ nguồn tin cậy và kiểm tra checksum/signature theo quy trình tổ chức.
- Giới hạn agent theo môi trường và mục tiêu sử dụng.
- Tránh ghi password, token, request body nhạy cảm hoặc class bytes vào log.
- Không mở cổng attach/JMX hoặc endpoint điều khiển agent ra mạng công cộng.
- Hạn chế class/package được transformer xử lý.
- Có timeout, giới hạn buffer và giới hạn số sự kiện.
- Theo dõi overhead CPU, allocation, class loading latency và log volume.
- Có phương án tắt agent hoặc rollback cấu hình nếu gây sự cố.

Không xem agent là sandbox bảo mật. Nếu agent được phép chạy trong process, hãy coi nó là mã có quyền tương đương thành phần ứng dụng trong JVM đó.

## 14. Thiết kế transformer hiệu quả

Transformer nằm trên đường class loading nên chi phí nhỏ cũng có thể nhân lên theo số class được nạp.

Thiết kế tốt:

1. Lọc class name sớm để bỏ qua phần lớn class.
2. Tránh tải class hoặc khởi tạo framework trong callback transform.
3. Khởi tạo thư viện bytecode cần thiết trước khi đăng ký transformer.
4. Dùng cache có giới hạn và có khóa đúng cách nếu cần.
5. Không thực hiện I/O chậm hoặc gọi dịch vụ từ xa trong transform.
6. Trả null khi class không thuộc phạm vi hoặc không có thay đổi.
7. Giữ bytecode output hợp lệ và tương thích class-file version.
8. Có metric số lần transform, thời gian xử lý và số lỗi.

### 14.1. Tránh đệ quy class loading

Trong callback transform, nếu transformer cần tải thêm class phụ thuộc mà class đó lại kích hoạt transformer, có thể tạo chuỗi gọi lồng nhau hoặc deadlock.

Giữ transformer nhỏ và tránh dùng class nghiệp vụ của ứng dụng. Nếu dùng thư viện bytecode, nạp và khởi tạo phần cần thiết trước khi đăng ký transformer; kiểm tra kỹ class loader của dependency.

### 14.2. Không biến đổi mọi package một cách mặc định

Tránh biến đổi vô điều kiện các package nền tảng như `java.*` hoặc toàn bộ thư viện bên thứ ba. JDK có giới hạn riêng đối với class nền tảng, module và bootstrap loader.

Hãy dùng allowlist package/class, kiểm tra class loader và có cơ chế loại trừ rõ ràng cho agent, thư viện bytecode và các class hạ tầng.

## 15. Instrumentation, JMX, JFR và JVMTI khác nhau

Các công nghệ này bổ trợ nhau nhưng không cùng mục tiêu:

| Công nghệ | Vai trò chính | Khi nên dùng |
| --- | --- | --- |
| Java Instrumentation | Agent và biến đổi bytecode; truy vấn class đã nạp | Cần gắn logic vào class hoặc quan sát class loading |
| JMX/MXBean | Đọc metric và thuộc tính quản trị | Dashboard, health/management và telemetry |
| Java Flight Recorder | Ghi sự kiện runtime có cấu trúc | Điều tra CPU, allocation, lock, class loading và latency |
| JVMTI | Giao diện native cho debugger/profiler và công cụ JVM cấp thấp | Công cụ native cần sự kiện hoặc khả năng runtime sâu |

Không dùng Instrumentation chỉ để lấy metric đã có sẵn qua MXBean. Ngược lại, JMX không thay thế ClassFileTransformer khi cần thay đổi bytecode.

## 16. Lỗi thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Thiếu Premain-Class | JVM không tìm thấy điểm vào startup agent | Kiểm tra manifest trong JAR |
| Sai chữ ký premain | Agent không được gọi đúng | Dùng public static premain(String, Instrumentation) |
| Cho rằng agent tự mở socket | Không có transport nào được tạo | Agent chỉ chạy trong JVM; ứng dụng tự quản lý I/O |
| Nghĩ transformer trả null là lỗi | Class không được biến đổi nhưng vẫn có thể tải bình thường | null có nghĩa không thay đổi |
| Dùng dấu chấm trong className | Không khớp class mục tiêu | Dùng tên nội bộ có dấu slash |
| Sửa trực tiếp classfileBuffer | Có thể làm hỏng đầu vào hoặc ảnh hưởng transformer khác | Tạo byte array đầu ra mới |
| Giả định transformer chỉ chạy một thread | Race condition | Thiết kế thread-safe |
| Dùng transformer để thêm field/method qua redefine | JVM từ chối thay đổi schema class | Chỉ dùng redefine cho thay đổi được hỗ trợ |
| Không kiểm tra capability | UnsupportedOperationException hoặc lỗi sửa đổi class | Kiểm tra support và isModifiableClass |
| Gọi retransform trên Java 5 | Không có API tương ứng | Chỉ dùng từ Java 6 |
| Cho rằng redefine reset static state | Trạng thái ứng dụng vẫn giữ nguyên | Thiết kế migration/state riêng |
| Cho rằng method đang chạy đổi bytecode tức thì | Stack frame hiện tại có thể vẫn chạy code cũ | Hiểu quy tắc active frame |
| Dùng getObjectSize như retained size | Ước lượng bộ nhớ sai | Dùng heap dump/profiler |
| Nạp agent động mà không kiểm tra runtime | Attach thất bại hoặc bị cảnh báo/chặn | Kiểm tra JDK, quyền và JEP 451 |
| Ghi toàn bộ class bytes vào log | Tốn dung lượng và có thể lộ dữ liệu | Chỉ log metadata đã làm sạch |

## 17. Checklist triển khai Java agent

- Agent có đúng Premain-Class hoặc Agent-Class trong manifest không?
- Phương thức premain/agentmain có chữ ký hợp lệ không?
- Agent có được nạp từ nguồn tin cậy không?
- Agent argument có chứa secret không?
- Transformer có lọc class mục tiêu sớm không?
- Transformer có an toàn khi callback chạy đồng thời không?
- Có tránh I/O chậm và class loading đệ quy trong transform không?
- Bytecode mới có được tạo bằng thư viện phù hợp và kiểm thử trên JDK đích không?
- Có trả null khi không cần thay đổi không?
- Có kiểm tra isRedefineClassesSupported/isRetransformClassesSupported không?
- Có kiểm tra isModifiableClass trước khi sửa class không?
- Có phân biệt redefine và retransform không?
- Có ghi rõ API nào cần Java 6, Java 9 hoặc JDK mới hơn không?
- Dynamic attach có được cho phép bởi runtime và chính sách vận hành không?
- Có đánh giá overhead và kế hoạch rollback không?
- Log có tránh password, token và class bytes nhạy cảm không?

## 18. Bài tập tự kiểm tra

1. Java Instrumentation được cung cấp trong package nào?
2. Java agent là gì?
3. premain được gọi ở thời điểm nào?
4. Manifest cần attribute nào để khai báo startup agent?
5. Tham số agentArgs lấy từ đâu?
6. ClassFileTransformer dùng để làm gì?
7. className trong transform dùng dấu chấm hay dấu slash?
8. transform trả null có ý nghĩa gì?
9. Vì sao không sửa trực tiếp classfileBuffer?
10. getAllLoadedClasses và getInitiatedClasses khác nhau thế nào?
11. getObjectSize đo shallow size hay retained size?
12. Redefine class tiêu chuẩn có thể thêm field mới không?
13. Active stack frame được xử lý thế nào sau redefine?
14. Retransformation được bổ sung từ Java mấy?
15. Vì sao phải khai báo Can-Retransform-Classes trong manifest?
16. isModifiableClass trả lời câu hỏi gì?
17. agentmain và premain khác nhau thế nào?
18. Attach API có từ Java mấy và thuộc môi trường nào?
19. JEP 451 tác động tới dynamic agent loading ra sao?
20. Khi nào nên dùng JMX hoặc JFR thay cho Instrumentation?

**Gợi ý đáp án:**

1. java.lang.instrument.
2. Thành phần được JVM nạp để quan sát hoặc tác động tới class/runtime.
3. Khi JVM khởi động, trước main của ứng dụng.
4. Premain-Class.
5. Phần đối số theo sau dấu bằng trong -javaagent.
6. Nhận callback và tùy chọn biến đổi bytecode class.
7. Dấu slash trong tên nội bộ.
8. Không thay đổi class bytecode.
9. Để tránh làm hỏng input và ảnh hưởng transformer khác.
10. Một bên liệt kê class đang nạp toàn JVM; bên kia liệt kê class mà loader đã khởi tạo.
11. Shallow size, không tính đệ quy object được tham chiếu.
12. Không.
13. Frame đang chạy có thể tiếp tục bytecode cũ; invocation mới dùng định nghĩa mới.
14. Java 6.
15. Để agent khai báo capability retransform và runtime cho phép.
16. Class cụ thể có thể được redefine/retransform không.
17. premain chạy lúc startup; agentmain chạy khi agent được nạp vào JVM đang chạy.
18. Java 6, trong JDK tooling; từ JDK 9 là module jdk.attach.
19. JDK 21 phát cảnh báo dynamic loading và chuẩn bị siết khả năng này trong tương lai.
20. Khi chỉ cần metric hoặc sự kiện runtime; Instrumentation phù hợp khi cần agent/bytecode transformation.

## 19. Tài liệu tham khảo

- [Java SE API — Instrumentation](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/Instrumentation.html): capability, class enumeration, object size, redefine và retransform.
- [Java SE API — ClassFileTransformer](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/ClassFileTransformer.html): callback biến đổi class file.
- [Java SE API — ClassDefinition](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/ClassDefinition.html): định nghĩa mới cho class đã nạp.
- [Java SE API — Attach API](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.attach/com/sun/tools/attach/VirtualMachine.html): gắn công cụ vào JVM đang chạy.
- [JEP 451 — Prepare to Disallow the Dynamic Loading of Agents](https://openjdk.org/jeps/451): cảnh báo và định hướng chính sách dynamic agent loading.
- [Java Virtual Machine Tool Interface (JVMTI)](https://docs.oracle.com/en/java/javase/25/docs/specs/jvmti.html): giao diện native dành cho công cụ JVM cấp thấp.

**Ghi nhớ:** Java Instrumentation cung cấp nền tảng để agent đăng ký transformer, quan sát class đã nạp và — khi JVM cho phép — redefine hoặc retransform class. Hãy kiểm tra capability, tôn trọng giới hạn schema class, giữ transformer nhẹ và thread-safe, phân biệt API Java 5 với Attach/retransform của các JDK mới, đồng thời chỉ nạp agent đáng tin cậy.
