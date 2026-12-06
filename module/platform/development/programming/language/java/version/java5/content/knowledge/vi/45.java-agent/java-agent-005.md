# ClassFileTransformer và đường đi biến đổi lớp lúc nạp

## 1. Bối cảnh và mục tiêu

Java Instrumentation cho phép agent quan sát hoặc thay đổi bytecode của lớp khi JVM định nghĩa lớp. Từ Java 5, API `java.lang.instrument` cung cấp `Instrumentation` và `ClassFileTransformer`, tạo nền tảng cho profiler, APM agent, tracing agent, coverage tool và công cụ chẩn đoán runtime.

`ClassFileTransformer` nhận byte của một class trước khi JVM định nghĩa hoặc trong một số thao tác thay đổi lớp được hỗ trợ. Transformer có thể trả về bytecode mới để JVM tiếp tục xử lý. Các transformer được gọi theo một chuỗi; kết quả của transformer trước trở thành đầu vào của transformer tiếp theo.

Đây là cơ chế mức thấp và có ảnh hưởng trực tiếp đến khả năng nạp lớp của ứng dụng. Bytecode sai định dạng, thay đổi cấu trúc lớp không được phép hoặc xử lý không an toàn trong transformer có thể làm class loading thất bại hoặc khiến ứng dụng chạy sai.

Bài học tập trung vào API nền tảng và nguyên tắc vẫn còn áp dụng trong Java hiện đại:

- `ClassFileTransformer` và chữ ký `transform()` từ Java 5.
- Đường đi từ class bytes đến verifier và class definition.
- Thứ tự thực thi nhiều transformer.
- Phân biệt load-time transformation, redefine và retransform.
- Giới hạn khi thay đổi cấu trúc class.
- Tính thread-safe, hiệu năng và khả năng tương thích class loader.
- Khác biệt phiên bản Java 5 với các khả năng bổ sung từ Java 6 trở đi.

Sau bài học, bạn có thể:

- Xây dựng agent dùng `premain()` và đăng ký transformer.
- Lọc lớp cần instrument dựa trên class name và class loader.
- Hiểu ý nghĩa của `null`, byte đầu vào và byte đầu ra.
- Tránh sửa trực tiếp mảng byte do JVM truyền vào.
- Phân biệt transformer incapable và capable khi retransformation.
- Thiết kế transformer an toàn khi nhiều lớp được nạp đồng thời.
- Kiểm tra bytecode và xử lý lỗi mà không làm hỏng class loading.

## 2. Agent và Instrumentation

Agent là thành phần được JVM nạp để cung cấp khả năng instrumentation. Với agent khởi chạy cùng ứng dụng, JVM gọi phương thức `premain()` của agent trước khi gọi `main()` của ứng dụng.

Chữ ký thường dùng:

~~~java
public static void premain(String agentArgs,
                           Instrumentation instrumentation)
~~~

Agent nhận đối số cấu hình qua `agentArgs` và đối tượng `Instrumentation` do JVM cung cấp. Từ đối tượng này, agent có thể đăng ký transformer:

~~~java
instrumentation.addTransformer(transformer);
~~~

API `addTransformer(ClassFileTransformer)` có từ Java 5. Tại thời điểm này, transformer được đăng ký để nhận các class definition xảy ra sau đó.

Manifest của agent cần khai báo lớp có `premain()`:

~~~text
Premain-Class: com.example.agent.MonitoringAgent
~~~

Khởi chạy ứng dụng với agent:

~~~text
java -javaagent:monitoring-agent.jar -jar application.jar
~~~

Agent có thể nhận đối số cấu hình:

~~~text
java -javaagent:monitoring-agent.jar=include=com.example.service -jar application.jar
~~~

`agentArgs` là chuỗi do launcher chuyển cho agent. Agent phải tự parse và validate cấu hình; không đưa chuỗi này trực tiếp vào tên class hoặc biểu thức thực thi.

### 2.1. Ví dụ agent tối thiểu

~~~java
package com.example.agent;

import java.lang.instrument.Instrumentation;

public final class MonitoringAgent {
    public static void premain(String agentArgs,
                               Instrumentation instrumentation) {
        ClassFileTransformer transformer =
                new MonitoringTransformer(agentArgs);
        instrumentation.addTransformer(transformer);
    }
}
~~~

Ví dụ dùng cú pháp Java 5, không phụ thuộc dynamic attach. Agent nên khởi tạo cấu hình và transformer gọn nhẹ trong `premain()`; không thực hiện quét classpath hoặc I/O lớn trên đường nạp lớp nếu không cần thiết.

## 3. Chữ ký ClassFileTransformer

Trong Java 5, interface có phương thức:

~~~java
byte[] transform(
        ClassLoader loader,
        String className,
        Class<?> classBeingRedefined,
        ProtectionDomain protectionDomain,
        byte[] classfileBuffer)
        throws IllegalClassFormatException;
~~~

Ý nghĩa các tham số:

| Tham số | Ý nghĩa |
| --- | --- |
| `loader` | Class loader định nghĩa lớp. Có thể là `null` nếu lớp được định nghĩa bởi bootstrap class loader. |
| `className` | Tên lớp ở dạng internal name, dùng dấu `/`, ví dụ `com/example/OrderService`. |
| `classBeingRedefined` | Lớp đang được redefine/retransform; trong lần nạp lớp mới thường là `null`. |
| `protectionDomain` | Protection domain được gắn với lớp, có thể dùng để xem nguồn code và quyền bảo vệ. |
| `classfileBuffer` | Bytecode đầu vào tại bước transformer hiện tại. |

Tên lớp trong `className` không giống tên Java source:

~~~text
Java source name:  com.example.OrderService
Internal name:     com/example/OrderService
~~~

Không thay `/` bằng `.` trước khi so sánh với internal name. Nếu cần tên hiển thị cho log, có thể chuyển đổi sau khi đã thực hiện logic lọc.

### 3.1. Transformer không được giả định loader luôn khác null

Các lớp nền tảng có thể được định nghĩa bởi bootstrap class loader. Khi đó `loader` có thể là `null`. Không gọi `loader.getClass()` hoặc `loader.toString()` khi chưa kiểm tra null.

Không nên mặc định mọi lớp cùng tên đều là cùng một kiểu runtime. Hai class loader khác nhau có thể định nghĩa hai lớp có cùng binary name nhưng identity khác nhau. Khi agent cần theo dõi đúng phạm vi ứng dụng, phải cân nhắc cả class name và class loader.

## 4. Quy tắc trả về của transform()

Giá trị trả về có ý nghĩa quan trọng:

- Trả `null`: transformer không thay đổi class bytes ở bước của mình.
- Trả `byte[]` mới: các byte này trở thành đầu vào cho transformer tiếp theo hoặc cho bước JVM định nghĩa lớp.
- Ném `IllegalClassFormatException`: JVM xử lý lần gọi transformer như trường hợp transformer không cung cấp thay đổi; việc ném exception không phải cách từ chối class một cách đáng tin cậy.

Ví dụ transformer chỉ quan sát tên lớp và không sửa bytecode:

~~~java
import java.lang.instrument.ClassFileTransformer;
import java.security.ProtectionDomain;

public final class MonitoringTransformer
        implements ClassFileTransformer {

    private final String includePrefix;

    public MonitoringTransformer(String agentArgs) {
        this.includePrefix = "com/example/";
    }

    public byte[] transform(
            ClassLoader loader,
            String className,
            Class<?> classBeingRedefined,
            ProtectionDomain protectionDomain,
            byte[] classfileBuffer) {

        if (className == null
                || !className.startsWith(includePrefix)) {
            return null;
        }

        // Chỉ ghi nhận metadata cần thiết; không log bytecode hoặc secret.
        return null;
    }
}
~~~

Transformer trả `null` khi không cần thay đổi. Đây là cách thể hiện rõ ràng và ít rủi ro nhất cho transformer chỉ quan sát.

### 4.1. Không sửa trực tiếp classfileBuffer

`classfileBuffer` là dữ liệu đầu vào do JVM cung cấp. Transformer không được sửa mảng này tại chỗ. Nếu cần biến đổi, tạo mảng byte đầu ra riêng và trả về:

~~~java
byte[] transformed = bytecodeLibrary.transform(classfileBuffer);
return transformed;
~~~

Đoạn `bytecodeLibrary` là minh họa cho thư viện xử lý class file đã được ứng dụng lựa chọn và kiểm tra phiên bản. Không tự sửa bytecode bằng cách thay chuỗi hoặc thay offset thủ công; cấu trúc class file có constant pool, attribute, stack map frame và các chỉ số tham chiếu liên quan.

Nếu thư viện không phát hiện thay đổi, trả `null` để giữ nguyên byte đầu vào. Tránh tạo một bản sao giống hệt cho mọi class vì làm tăng cấp phát và chi phí xử lý.

## 5. Đường đi biến đổi lớp lúc nạp

Ở lần định nghĩa lớp mới, JVM và agent phối hợp theo luồng khái quát:

~~~text
Class loader yêu cầu định nghĩa lớp
             |
             v
       Đọc class bytes
             |
             v
    Transformer thứ nhất
             |
             v
    Transformer thứ hai
             |
             v
    Transformer tiếp theo...
             |
             v
       JVM nhận byte cuối
             |
             v
     Kiểm tra class format
             |
             v
        Verify bytecode
             |
             v
       Link / define class
             |
             v
       Class được sử dụng
~~~

Đây là sơ đồ khái quát. Class loading còn bao gồm loading, linking và initialization; transformer tham gia ở giai đoạn byte của lớp được định nghĩa hoặc thay đổi, không thay thế toàn bộ quy trình class lifecycle.

Byte đầu ra của transformer trước được dùng làm byte đầu vào của transformer tiếp theo. Vì vậy, transformer phải giả định bytecode có thể đã được một agent khác thay đổi. Không phụ thuộc vào offset hoặc constant-pool index cố định từ file class gốc.

JVM vẫn kiểm tra định dạng class và bytecode. Trả về mảng byte không hợp lệ có thể dẫn đến `ClassFormatError`, `VerifyError`, lỗi liên kết hoặc lỗi khác khi định nghĩa lớp.

## 6. Thứ tự nhiều transformer

Agent có thể đăng ký nhiều transformer. Thứ tự có ý nghĩa vì đầu ra của transformer trước trở thành đầu vào của transformer sau.

Trong lần nạp lớp mới hoặc redefine, các transformer được gọi theo thứ tự đăng ký tương ứng. Với retransformation, JVM phân nhóm transformer:

1. JVM tái sử dụng đầu ra đã ghi nhận của các transformer incapable từ lần nạp/redefine trước; chúng không được gọi lại trong lần retransformation này.
2. Các transformer capable được gọi sau phần đầu ra đã tái sử dụng, theo thứ tự đăng ký của nhóm capable.

Do đó, thứ tự quan sát trong retransformation có thể khác trực giác nếu chỉ nhìn thời điểm agent được khởi tạo. Khi nhiều agent cùng instrument một lớp, phải kiểm thử sự tương thích giữa các transformer.

Ví dụ chuỗi:

~~~text
Original bytes
   |
   v
Transformer A
   |
   v
Bytes A
   |
   v
Transformer B
   |
   v
Bytes B
   |
   v
JVM verifier / class definition
~~~

Transformer B không nhận lại byte gốc nếu A đã biến đổi byte. Nó nhận kết quả của A. Vì vậy, transformer không nên giả định một method hoặc instruction vẫn giữ nguyên vị trí sau khi agent khác chạy trước.

## 7. Lọc lớp trước khi phân tích bytecode

Một agent thường chỉ cần instrument một số package hoặc loại lớp. Lọc sớm giảm CPU, cấp phát và rủi ro tương thích.

Ví dụ:

~~~java
private boolean shouldTransform(String className,
                                ClassLoader loader) {
    if (className == null) {
        return false;
    }

    if (!className.startsWith("com/example/service/")) {
        return false;
    }

    if (className.startsWith("com/example/service/generated/")) {
        return false;
    }

    return true;
}
~~~

Các nhóm thường cần loại trừ:

- Lớp của chính agent và thư viện bytecode mà agent sử dụng.
- Lớp nền tảng hoặc lớp bootstrap không thuộc phạm vi.
- Proxy/generated classes có vòng đời hoặc cấu trúc đặc biệt.
- Lớp mà thư viện instrument không hỗ trợ.
- Lớp đã được biến đổi theo cách agent không thể xử lý an toàn.

Không dùng tên package làm ranh giới bảo mật. Lọc package chỉ là quyết định phạm vi instrumentation; nó không thay thế kiểm soát quyền hoặc xác thực.

### 7.1. Tránh vòng lặp tự instrument

Nếu agent instrument chính các lớp nội bộ của mình, việc nạp thư viện bytecode hoặc helper có thể kích hoạt transformer lặp lại. Hãy loại trừ package agent và các dependency cần thiết trước khi gọi thư viện phân tích class file.

Không tải class bằng `Class.forName()` chỉ để kiểm tra một tên lớp trong transformer. Hành động đó có thể kích hoạt class loading lồng nhau, deadlock giữa class loader hoặc recursion. Ưu tiên kiểm tra bytecode và metadata có sẵn trong callback.

## 8. Thread-safety và hiệu năng

JVM có thể nạp nhiều lớp đồng thời từ nhiều class loader. Vì vậy, transformer cần được thiết kế để nhiều lời gọi `transform()` có thể chạy đồng thời.

Nguyên tắc:

- Giữ cấu hình transformer bất biến sau khi đăng ký.
- Không lưu trạng thái theo lớp trong một field mutable không đồng bộ.
- Dùng cấu trúc thread-safe nếu cần cache metadata dùng chung.
- Không giữ tham chiếu mạnh tới mọi class loader hoặc `Class<?>` vô thời hạn.
- Không thực hiện network I/O, truy vấn database hoặc chờ lock dài trong `transform()`.
- Giới hạn log; class loading có thể xảy ra với tần suất rất cao.

Ví dụ cache theo tên lớp có thể gây xung đột nếu cùng tên được định nghĩa bởi nhiều loader. Nếu kết quả phụ thuộc loader, key cache phải phản ánh loader identity hoặc thiết kế cache theo vòng đời loader; đồng thời tránh giữ loader làm rò rỉ class loader.

Transformer nằm trên đường class definition. Một thao tác chậm có thể làm chậm khởi động ứng dụng hoặc request đầu tiên chạm tới lớp. Hãy đo overhead, giới hạn phạm vi và tránh parse/serialize class không cần thiết.

## 9. ClassFileTransformer và class loader

Class identity trong JVM không chỉ dựa vào tên. Một lớp được xác định bởi binary name cùng defining class loader. Vì thế:

- Cùng tên lớp trong hai application class loader có thể là hai kiểu khác nhau.
- Bootstrap loader có thể được biểu diễn bằng `null`.
- Agent cần tránh ép mọi loader về một tên chuỗi không duy nhất.
- Tham chiếu tới loader trong cache toàn cục có thể ngăn loader được thu hồi.

`ProtectionDomain` có thể cung cấp thông tin code source và permission context của lớp. Đây là metadata hỗ trợ chẩn đoán/chính sách; không nên dùng một mình để quyết định tin cậy bytecode.

Nếu instrument framework tạo proxy hoặc class generated, cần xác định liệu lớp đó có thuộc phạm vi mong muốn và thư viện bytecode có hỗ trợ version/attribute của class file đó hay không.

## 10. Load-time transformation, redefine và retransform

Ba tình huống cần phân biệt:

| Tình huống | Mô tả |
| --- | --- |
| Load-time transformation | Transformer được gọi khi JVM định nghĩa lớp mới sau khi agent đăng ký. |
| Redefinition | Agent cung cấp class definition mới cho một lớp đã được nạp, nếu JVM hỗ trợ và các giới hạn được đáp ứng. |
| Retransformation | JVM tạo lại byte đầu vào theo quy tắc instrumentation rồi gọi các transformer capable để tạo định nghĩa mới. |

### 10.1. Java 5: load-time transformation và redefine

Java 5 đã có:

- `Instrumentation.addTransformer(ClassFileTransformer)`.
- `Instrumentation.removeTransformer(ClassFileTransformer)`.
- `Instrumentation.redefineClasses(ClassDefinition...)` và kiểm tra `isRedefineClassesSupported()` trên VM hỗ trợ.

Khả năng redefine phụ thuộc VM và bị giới hạn bởi quy tắc thay đổi class schema. Không phải mọi JVM đều phải hỗ trợ; agent cần kiểm tra capability trước khi dùng.

Agent cần khai báo `Can-Redefine-Classes: true` trong manifest nếu muốn yêu cầu quyền redefine. Nếu capability không được khai báo hoặc VM không hỗ trợ, `isRedefineClassesSupported()` có thể trả false.

### 10.2. Java 6 trở đi: retransformation

Retransformation được bổ sung sau Java 5. Các API liên quan gồm:

- `isRetransformClassesSupported()`.
- `addTransformer(transformer, true)` để đăng ký transformer có thể được gọi lại khi retransformation.
- `retransformClasses(Class<?>...)`.

Manifest agent có thể khai báo `Can-Redefine-Classes: true` cho redefine và `Can-Retransform-Classes: true` cho retransformation khi cần các capability tương ứng. JVM vẫn có thể không hỗ trợ; phải kiểm tra `isRedefineClassesSupported()` hoặc `isRetransformClassesSupported()` trước khi gọi.

Một transformer đăng ký với `canRetransform=false` là retransformation-incapable. Trong lần retransformation, JVM không gọi lại transformer này; kết quả biến đổi trước đó của nó được tái sử dụng theo quy tắc của Instrumentation. Transformer capable được gọi lại và có thể nhận byte đã qua các bước incapable.

### 10.3. Dynamic attach không phải API Java 5

Agent có thể được nạp từ lúc JVM khởi chạy qua `-javaagent`. Cơ chế dynamic attach và phương thức `agentmain()` xuất hiện sau Java 5. Trên JDK hiện đại, việc nạp agent động còn chịu chính sách vận hành và cảnh báo của runtime; không giả định mọi môi trường cho phép attach.

Đối với hệ thống production, nên khai báo agent rõ ràng trong cấu hình khởi chạy và kiểm soát quyền nạp agent. Không dùng dynamic attach như cách triển khai mặc định nếu không có yêu cầu vận hành cụ thể.

### 10.4. Java 9 trở đi: thông tin module trong callback

Từ Java 9, `ClassFileTransformer` có thêm overload `transform()` nhận tham số `Module` trước `ClassLoader`. Overload này giúp agent nhận biết module chứa lớp đang được biến đổi, hữu ích khi ứng dụng dùng Java Platform Module System.

Chữ ký cũ với năm tham số sau `this` vẫn tồn tại để tương thích với agent được viết từ Java 5. Khi biên dịch trên JDK mới, agent cần module-aware behavior có thể override overload mới; agent cần chạy trên Java 5 thì chỉ có thể triển khai chữ ký cũ. Không tham chiếu kiểu `Module` trong source yêu cầu biên dịch bằng Java 5.

## 11. Giới hạn thay đổi cấu trúc lớp

Redefinition/retransformation bị giới hạn để giữ tương thích với class đã được JVM liên kết và các đối tượng đang tồn tại. Những thay đổi cấu trúc thường không được phép gồm:

- Thêm hoặc xóa field.
- Thêm hoặc xóa method.
- Đổi tên field hoặc method.
- Thay đổi chữ ký method.
- Thay đổi superclass hoặc tập interface theo cách làm đổi class schema.

Thay đổi phần thân method và một số thuộc tính bytecode có thể được hỗ trợ, nhưng phải tuân thủ giới hạn của JVM và verifier. Không giả định một transformer có thể biến đổi tùy ý cấu trúc class đã nạp.

Nếu cần thêm hành vi, agent thường instrument method body hiện có, gọi helper đã được nạp an toàn hoặc dùng cơ chế mở rộng ở tầng ứng dụng. Thiết kế helper cần cân nhắc class loader visibility và tránh phụ thuộc ngược vào class loader không nhìn thấy helper.

## 12. Verifier, stack map frame và tương thích bytecode

Bytecode đầu ra phải hợp lệ theo class-file format mà runtime hỗ trợ. Thư viện bytecode cần tương thích với:

- Class-file version của lớp đầu vào.
- Các attribute và constant-pool entry hiện diện.
- Stack map frame và quy tắc verifier.
- Annotation, generic signature, invokedynamic hoặc cấu trúc mới nếu class có sử dụng.
- Các giới hạn redefine/retransform nếu lớp đã được nạp.

Không nên chỉnh bytecode bằng offset cố định hoặc thao tác chuỗi trên mảng byte. Thêm instruction có thể làm thay đổi branch offset, exception table, max stack, max locals và stack map frame.

Hãy dùng thư viện bytecode được duy trì, hỗ trợ class-file version của JDK mục tiêu và cấu hình frame computation đúng. Cố định phiên bản thư viện, kiểm thử với nhiều loại class và theo dõi lỗi verifier trong môi trường staging trước khi bật agent diện rộng.

Nếu transformer không thể xử lý một class, trả `null` để giữ nguyên byte đầu vào theo chính sách bỏ qua có chủ đích. Chỉ fail ứng dụng khi đó là yêu cầu kiểm soát rõ ràng ở lớp khác; không dùng exception từ transformer như cơ chế từ chối class.

## 13. Xử lý lỗi trong transformer

`transform()` nằm trên đường định nghĩa lớp nên lỗi cần được xử lý thận trọng:

- Kiểm tra null và metadata trước khi gọi thư viện bytecode.
- Bắt lỗi có thể dự đoán từ parser/transformer và ghi nhận có giới hạn.
- Không nuốt lỗi rồi trả bytecode một phần hoặc hỏng.
- Không ném exception để mong JVM hủy class load; lỗi transformer được xử lý theo quy tắc của Instrumentation.
- Nếu không thể biến đổi an toàn, trả `null` và ghi metric/log theo policy.

Ví dụ khung:

~~~java
public byte[] transform(
        ClassLoader loader,
        String className,
        Class<?> classBeingRedefined,
        ProtectionDomain protectionDomain,
        byte[] classfileBuffer)
        throws IllegalClassFormatException {

    if (!shouldTransform(className, loader)) {
        return null;
    }

    try {
        return transformSafely(classfileBuffer);
    } catch (RuntimeException e) {
        recordTransformFailure(className, e);
        return null;
    }
}
~~~

Các hàm `shouldTransform`, `transformSafely` và `recordTransformFailure` là helper của ứng dụng. Ví dụ cho thấy lỗi runtime có thể dự đoán được xử lý để không trả bytecode hỏng; production còn cần chính sách cho lỗi nghiêm trọng và không được che giấu lỗi khiến agent không còn hoạt động đúng.

Không bắt mọi `Throwable` rồi tiếp tục một cách mù quáng. `OutOfMemoryError`, `ThreadDeath` hoặc lỗi VM nghiêm trọng không phải lỗi biến đổi thông thường; việc nuốt chúng có thể làm trạng thái process nguy hiểm hơn.

## 14. Gỡ bỏ transformer và vòng đời agent

`Instrumentation.removeTransformer(transformer)` gỡ transformer khỏi danh sách đăng ký. Phương thức trả boolean cho biết transformer đã được gỡ hay không.

Việc remove không bảo đảm mọi lời gọi `transform()` đang chạy đồng thời đã kết thúc. Transformer cần quản lý trạng thái shutdown/cấu hình một cách an toàn và không giải phóng tài nguyên mà callback đang dùng.

Không giữ cache class bytes hoặc `ClassLoader` vô thời hạn. Khi ứng dụng triển khai lại module hoặc tạo class loader mới, tham chiếu toàn cục có thể gây class loader leak.

## 15. Kiểm thử transformer

Nên kiểm thử trên JVM và class-file version mục tiêu, gồm:

| Trường hợp | Điều cần xác minh |
| --- | --- |
| Lớp nằm trong allowlist | Transformer nhận đúng internal name và trả byte hợp lệ nếu có thay đổi. |
| Lớp ngoài phạm vi | Trả `null`, không parse hoặc log dư thừa. |
| Bootstrap class loader | Không phát sinh NullPointerException khi loader là null. |
| Hai loader định nghĩa cùng tên | Không trộn metadata hoặc cache theo tên sai. |
| Nhiều transformer | Đầu ra transformer trước là đầu vào transformer sau; thứ tự được kiểm tra. |
| Bytecode có branch/exception handler | Stack map frame và verifier chấp nhận đầu ra. |
| Lớp nạp đồng thời | Transformer không có race condition hoặc lock kéo dài. |
| Retransformation (JDK hỗ trợ) | Chỉ transformer capable được gọi lại theo đúng quy tắc. |
| Transformer ném lỗi định dạng | Lớp được xử lý theo quy tắc Instrumentation; lỗi được quan sát qua log/metric. |
| Agent shutdown/remove | Không phát sinh lỗi do callback đang chạy hoặc cache giữ class loader. |

Kiểm thử phải bao gồm ứng dụng thực tế hoặc bộ class đại diện. Một transformer hoạt động với một class đơn giản chưa chứng minh nó tương thích với proxy, lambda-generated class, framework enhancement hoặc class-file version mới.

## 16. Những lỗi thường gặp

| Giả định sai | Thực tế |
| --- | --- |
| `className` dùng dấu chấm như tên Java. | Callback cung cấp internal name với dấu `/`. |
| `loader` luôn khác null. | Bootstrap class loader được biểu diễn bằng null. |
| Hai lớp cùng tên luôn là cùng một class. | Class identity còn phụ thuộc defining class loader. |
| Có thể sửa trực tiếp `classfileBuffer`. | Không sửa mảng đầu vào; tạo byte array đầu ra riêng. |
| Trả null làm class loading thất bại. | Null có nghĩa transformer không cung cấp thay đổi. |
| Mọi transformer đều nhận byte gốc. | Transformer sau nhận kết quả của transformer trước. |
| Transformer có thể chạy tuần tự trên một thread duy nhất. | Nhiều class có thể được biến đổi đồng thời; cần thread-safe. |
| Ném IllegalClassFormatException là cách chặn class. | Exception được xử lý như không có thay đổi từ transformer; không phải cơ chế từ chối tin cậy. |
| Java 5 có retransformation và agentmain. | Retransformation và dynamic attach/agentmain được bổ sung sau Java 5. |
| Có thể thêm field/method khi retransform lớp đã nạp. | Redefinition/retransformation bị giới hạn thay đổi class schema. |
| Bytecode hợp lệ trên một JDK sẽ hợp lệ trên mọi JDK. | Class-file version, verifier và provider/library support thay đổi theo runtime. |
| Remove transformer dừng ngay mọi callback đang chạy. | Callback đã bắt đầu có thể còn tiếp tục; cần quản lý shutdown an toàn. |
| Transformer Java 5 nhận được module của lớp. | Tham số `Module` trong overload transform được bổ sung từ Java 9. |

## 17. Bài tập tự kiểm tra

**Câu 1.** `ClassFileTransformer` được đăng ký qua đối tượng nào?

**Đáp án:** `Instrumentation.addTransformer()`.

**Câu 2.** `className` có dạng `com.example.OrderService` hay `com/example/OrderService`?

**Đáp án:** Dạng internal name `com/example/OrderService`.

**Câu 3.** `transform()` trả `null` có nghĩa gì?

**Đáp án:** Transformer không thay đổi class bytes ở bước của mình.

**Câu 4.** Vì sao không sửa trực tiếp `classfileBuffer`?

**Đáp án:** Đây là buffer đầu vào do JVM cung cấp; transformer phải tạo byte array đầu ra riêng nếu có biến đổi.

**Câu 5.** Vì sao transformer sau có thể không nhìn thấy bytecode gốc?

**Đáp án:** Nó nhận kết quả do transformer trước trả về.

**Câu 6.** Java 5 có `retransformClasses()` không?

**Đáp án:** Không. Retransformation được bổ sung từ Java 6; Java 5 có load-time transformation và các API redefine theo capability của VM.

**Câu 7.** Có thể thêm field vào lớp đã nạp bằng redefine/retransform không?

**Đáp án:** Không. Các thao tác này bị giới hạn thay đổi cấu trúc class; cần giữ schema tương thích.

**Câu 8.** Vì sao transformer cần thread-safe?

**Đáp án:** JVM có thể định nghĩa nhiều lớp đồng thời từ nhiều class loader và gọi transform trên nhiều thread.

## Ghi nhớ

`ClassFileTransformer` nhận class bytes trên đường JVM định nghĩa hoặc thay đổi lớp. Agent đăng ký transformer qua `Instrumentation`; callback cung cấp class loader, internal name, class đang redefine, protection domain và byte đầu vào. Trả `null` nếu không thay đổi; nếu biến đổi, tạo byte array riêng và trả về cho transformer tiếp theo. Transformer phải lọc lớp sớm, thread-safe, nhanh và tương thích class-file version. Java 5 có load-time transformation và redefine theo capability; retransformation cùng dynamic attach được bổ sung sau đó. Redefine/retransform không cho phép thay đổi tùy ý class schema. Luôn kiểm tra bytecode đầu ra, thứ tự transformer, giới hạn runtime và xử lý lỗi an toàn.

### Tài liệu tham khảo

- [Java SE API — ClassFileTransformer](https://docs.oracle.com/javase/8/docs/api/java/lang/instrument/ClassFileTransformer.html): hợp đồng transform và thứ tự gọi transformer.
- [Java SE API — Instrumentation](https://docs.oracle.com/javase/8/docs/api/java/lang/instrument/Instrumentation.html): đăng ký transformer, redefine và retransformation capability.
- [Java SE API — java.lang.instrument](https://docs.oracle.com/javase/8/docs/api/java/lang/instrument/package-summary.html): cơ chế agent và instrumentation.
- [Java Virtual Machine Specification](https://docs.oracle.com/javase/specs/jvms/se8/html/): định dạng class file, verification, linking và class loading.
