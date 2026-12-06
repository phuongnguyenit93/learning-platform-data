# Đăng ký, gỡ transformer và xử lý lỗi

## 1. Transformer nằm ở đâu trong Java instrumentation?

Java Instrumentation API cho phép Java agent quan sát và biến đổi bytecode của class khi JVM định nghĩa, định nghĩa lại hoặc retransforms class. Thành phần nhận callback biến đổi là `ClassFileTransformer`.

Agent nhận đối tượng `Instrumentation` từ JVM trong hàm khởi tạo `premain` hoặc `agentmain`, sau đó đăng ký transformer bằng `addTransformer`. Khi không còn cần biến đổi class trong tương lai, agent gọi `removeTransformer`.

Vòng đời cơ bản:

1. JVM nạp agent và gọi entry point.
2. Agent kiểm tra khả năng instrumentation của runtime.
3. Agent tạo transformer và đăng ký vào Instrumentation.
4. JVM gọi transformer khi có class phù hợp đi qua pipeline.
5. Agent theo dõi lỗi, trạng thái và tài nguyên của transformer.
6. Khi dừng tính năng, agent gỡ đúng instance transformer.

Instrumentation API thuộc `java.lang.instrument`, có từ Java 5 và vẫn được dùng trong Java hiện đại. Chủ đề này tập trung vào quản lý vòng đời transformer, khả năng tương thích và xử lý lỗi trong callback.

## 2. Startup agent và Instrumentation instance

Agent chạy lúc khởi động JVM khai báo phương thức:

~~~java
public static void premain(
        String agentArgs, Instrumentation instrumentation) {
    AgentRuntime.start(agentArgs, instrumentation);
}
~~~

JVM gọi `premain` trước khi gọi `main` của ứng dụng khi agent được khai báo bằng `-javaagent`. Tham số `Instrumentation` là đối tượng agent dùng để đăng ký transformer và truy vấn capability.

JAR agent cần manifest entry `Premain-Class` trỏ tới lớp chứa phương thức premain. Nếu thiếu entry hoặc chữ ký phương thức không hợp lệ, JVM không thể khởi tạo agent đúng cách.

Giữ Instrumentation instance trong thành phần quản lý vòng đời của agent. Không tạo giả một Instrumentation implementation để gọi transformer; đối tượng này do JVM cung cấp.

## 3. Manifest khai báo khả năng agent

Một startup agent có thể dùng manifest:

~~~text
Manifest-Version: 1.0
Premain-Class: com.example.agent.Agent
Can-Redefine-Classes: true
Can-Retransform-Classes: true
~~~

Hai thuộc tính capability là yêu cầu agent gửi tới JVM:

- `Can-Redefine-Classes`: agent cần khả năng redefine class.
- `Can-Retransform-Classes`: agent cần khả năng retransform class.

Đặt giá trị true không bảo đảm mọi runtime đều hỗ trợ. Sau khi nhận Instrumentation, vẫn phải gọi các phương thức kiểm tra capability trước khi dùng API tương ứng.

Chỉ khai báo capability thực sự cần. Nếu agent chỉ biến đổi class mới khi load, không cần yêu cầu retransformation hoặc redefinition.

## 4. Dynamic agent và agentmain

Một agent có thể được nạp vào JVM đang chạy qua cơ chế attach nếu runtime cho phép. Entry point có dạng:

~~~java
public static void agentmain(
        String agentArgs, Instrumentation instrumentation) {
    AgentRuntime.start(agentArgs, instrumentation);
}
~~~

JAR khai báo `Agent-Class` trong manifest. Khả năng attach phụ thuộc JDK, công cụ attach, quyền tiến trình và policy vận hành. API attach được bổ sung sau Java 5; không giả định nó có trên runtime Java 5.

Các runtime mới có thể cảnh báo hoặc áp dụng policy hạn chế dynamic agent loading. Với agent thuộc ứng dụng, ưu tiên khai báo rõ ở startup nếu có thể; khi cần attach, kiểm tra chính sách của đúng JDK triển khai và không tìm cách vượt qua kiểm soát của môi trường.

## 5. ClassFileTransformer là callback biến đổi bytecode

Transformer cài đặt interface `ClassFileTransformer`. Trên Java 5 đến Java 8, phương thức callback có chữ ký:

~~~java
public byte[] transform(
        ClassLoader loader,
        String className,
        Class<?> classBeingRedefined,
        ProtectionDomain protectionDomain,
        byte[] classfileBuffer)
        throws IllegalClassFormatException {
    return null;
}
~~~

Ý nghĩa các tham số:

- `loader`: class loader định nghĩa class; null có thể biểu thị bootstrap class loader.
- `className`: tên class ở dạng internal name, dùng dấu gạch chéo, ví dụ `com/example/Order`; có thể null với array class.
- `classBeingRedefined`: class hiện hữu đang redefine/retransform; null với định nghĩa mới.
- `protectionDomain`: miền bảo vệ gắn với class.
- `classfileBuffer`: bytecode đầu vào cho transformer.

Callback có thể được gọi cho nhiều class loader và nhiều class khác nhau. Không giả định chỉ có một luồng gọi transformer.

## 6. Quy tắc trả về của transform

Kết quả từ `transform` có ý nghĩa rõ:

| Giá trị trả về | Ý nghĩa |
| --- | --- |
| `null` | Transformer không thay đổi class; pipeline dùng bytecode đầu vào hiện tại |
| `byte[]` mới | Bytecode trả về trở thành đầu vào cho transformer kế tiếp hoặc JVM |
| `IllegalClassFormatException` | Báo rằng class bytes không hợp lệ để xử lý theo callback |

Không trả byte array rỗng để biểu thị “không thay đổi”. Dùng null cho trường hợp đó.

Không sửa trực tiếp `classfileBuffer` được truyền vào. Nếu cần biến đổi, tạo byte array kết quả riêng và trả về. Bytecode phải đúng định dạng class file và thỏa các ràng buộc của JVM.

## 7. Viết transformer có lọc class mục tiêu

Transformer thường chỉ xử lý một tập class được xác định trước. Ví dụ:

~~~java
public final class OrderTransformer implements ClassFileTransformer {
    public byte[] transform(
            ClassLoader loader,
            String className,
            Class<?> classBeingRedefined,
            ProtectionDomain protectionDomain,
            byte[] classfileBuffer)
            throws IllegalClassFormatException {

        if (!"com/example/Order".equals(className)) {
            return null;
        }

        // Helper trả bytecode mới nếu có thay đổi, null nếu không đổi.
        return transformOrderClass(classfileBuffer);
    }

    private byte[] transformOrderClass(byte[] original)
            throws IllegalClassFormatException {
        // Gọi bytecode library đã được agent đóng gói và kiểm thử.
        return null;
    }
}
~~~

Ví dụ chỉ minh họa điểm lọc và callback. Trong transformer thật, nếu bytecode không thay đổi, trả null thay vì trả lại một bản sao giống hệt. Điều này giúp pipeline rõ ràng hơn và tránh công việc không cần thiết.

Lọc class bằng internal name chính xác. Tránh điều kiện quá rộng như mọi class bắt đầu bằng `com/` nếu agent chỉ cần instrument một số package.

## 8. Tránh tự biến đổi class của agent

Agent nên loại trừ package của chính agent và các thư viện bytecode mà nó sử dụng. Nếu transformer cố biến đổi class của chính nó trong lúc đang chạy callback, có thể gây vòng lặp class loading, đệ quy hoặc lỗi khởi tạo.

Các nguyên tắc hữu ích:

- Loại trừ package agent khỏi phạm vi transform.
- Tránh gọi reflection hoặc khởi tạo class phụ không cần thiết trong callback.
- Đóng gói và khởi tạo thư viện bytecode trước khi bật transformer nếu phù hợp.
- Không tải cấu hình qua mạng trong callback.
- Không giữ lock rộng khi gọi thư viện bytecode.
- Không dùng class mục tiêu để ghi log hoặc định dạng message nếu việc đó có thể kích hoạt load class đệ quy.

Callback nên làm công việc ngắn, xác định và có thể dự đoán.

## 9. Đăng ký transformer bằng addTransformer

Cách đăng ký cơ bản:

~~~java
Instrumentation instrumentation = obtainInstrumentation();
ClassFileTransformer transformer = new OrderTransformer();

instrumentation.addTransformer(transformer);
~~~

Overload một tham số có từ Java 5. Transformer được đăng ký theo chế độ không retransformation-capable. Nó vẫn có thể được gọi khi class mới được định nghĩa và trong những hoạt động class instrumentation mà JVM cho phép theo nhóm này.

Giữ reference đúng instance transformer để có thể gỡ sau. Không tạo một instance mới khi gọi removeTransformer vì JVM quản lý transformer theo object đã đăng ký.

Trong code agent thực tế, `obtainInstrumentation` là điểm truy cập Instrumentation đã được JVM truyền cho premain/agentmain; đây không phải phương thức có sẵn trong JDK.

## 10. Đăng ký transformer có retransformation capability

Từ Java 6, có overload:

~~~java
instrumentation.addTransformer(transformer, true);
~~~

Tham số true yêu cầu đăng ký transformer vào nhóm retransformation-capable. Trước khi gọi, kiểm tra:

~~~java
if (!instrumentation.isRetransformClassesSupported()) {
    throw new IllegalStateException(
            "Runtime does not support class retransformation");
}

instrumentation.addTransformer(transformer, true);
~~~

Nếu runtime không hỗ trợ retransformation mà agent yêu cầu capability này, API có thể ném `UnsupportedOperationException`. Manifest cũng cần khai báo `Can-Retransform-Classes: true`.

Java 5 chỉ có overload `addTransformer(transformer)`; không dùng overload boolean hoặc `retransformClasses` trong code phải chạy trên Java 5.

## 11. Retransformation-capable và retransformation-incapable

Transformer được chia thành hai nhóm:

- Incapable: đăng ký bằng overload một tham số hoặc overload boolean với false.
- Capable: đăng ký bằng overload boolean với true khi runtime hỗ trợ.

Khi class được định nghĩa mới hoặc redefine, các transformer phù hợp được gọi theo pipeline. Khi retransformation, nhóm incapable không được gọi lại; JVM tái sử dụng kết quả mà nhóm này đã tạo ở lần định nghĩa/redefinition trước. Nhóm capable được gọi lại trên cơ sở bytecode ban đầu tương ứng với lần định nghĩa/redefinition đó.

Sự khác biệt này quan trọng khi gỡ transformer. Xóa transformer khỏi danh sách không tự đảo ngược bytecode đã áp dụng. Với transformer incapable, output trước đó có thể tiếp tục được tái sử dụng trong retransformation; muốn khôi phục class có thể cần nguồn bytecode gốc và redefine theo giới hạn JVM.

## 12. Thứ tự transformer trong pipeline

Các transformer Java được gọi theo nhóm capability:

1. Transformer retransformation-incapable.
2. Transformer retransformation-capable.

Trong từng nhóm, thứ tự gọi theo thứ tự đăng ký. Byte array mà transformer trước trả về trở thành đầu vào cho transformer kế tiếp. Nếu transformer trả null, bytecode đầu vào hiện tại được chuyển tiếp không thay đổi.

Điều này có nghĩa transformer không thể giả định nó luôn nhận bytecode nguyên bản. Một transformer đăng ký sau có thể nhận output đã được transformer trước biến đổi.

Thiết kế cần xác định rõ tương tác giữa nhiều agent. Tránh phụ thuộc vào thứ tự cài đặt agent không được ứng dụng kiểm soát; nếu biến đổi có xung đột, cần kiểm thử trên đúng tổ hợp agent/runtime.

## 13. removeTransformer gỡ đúng instance

Gỡ transformer bằng chính object đã đăng ký:

~~~java
boolean removed = instrumentation.removeTransformer(transformer);

if (!removed) {
    reportTransformerWasNotRegistered();
}
~~~

Kết quả true cho biết transformer đã được tìm thấy và gỡ khỏi danh sách đăng ký; false cho biết không có instance tương ứng trong danh sách tại thời điểm gọi.

Lưu reference transformer ở thành phần quản lý lifecycle. Không dựa vào tên class hoặc tạo object mới cùng loại để gỡ transformer đã đăng ký.

Nếu cùng object được đăng ký nhiều lần, việc quản lý sẽ khó theo dõi và có thể để sót đăng ký. Cách tốt nhất là đăng ký một lần, lưu trạng thái registration và gỡ đúng một lần.

## 14. removeTransformer không dừng callback đang chạy ngay lập tức

Việc gỡ transformer ảnh hưởng các lần định nghĩa/biến đổi tiếp theo. Nó không bảo đảm mọi class loading đang diễn ra đã kết thúc tại thời điểm phương thức trả về. Callback có thể vẫn được gọi thêm do một thao tác class loading đã bắt đầu trước đó.

Do vậy:

- Transformer phải chịu được callback đồng thời với quá trình shutdown.
- Không giải phóng state dùng chung ngay khi remove trả về nếu callback đang chạy có thể còn truy cập.
- Có thể dùng trạng thái active/closed dạng atomic để callback mới nhanh chóng bỏ qua công việc.
- Đợi các callback đang chạy kết thúc trước khi đóng tài nguyên phụ thuộc, nếu lifecycle cần bảo đảm đó.

Gỡ khỏi registry và hoàn tất shutdown là hai việc riêng.

## 15. Gỡ transformer không hoàn tác class đã biến đổi

`removeTransformer` không tự thay bytecode của các class đã được load. Class đang chạy tiếp tục thực thi bytecode đã được JVM định nghĩa.

Nếu cần hoàn tác, phải có chiến lược riêng:

- Dùng retransformation nếu runtime hỗ trợ và transformer được đăng ký theo capability phù hợp.
- Sau khi gỡ transformer capable, retransform class để pipeline chạy mà không có transformer đó.
- Với transformer incapable, output đã áp dụng có thể được tái sử dụng; có thể cần redefine class từ bytecode gốc nếu được phép.
- Tôn trọng giới hạn schema của redefine/retransform và các agent khác trong pipeline.

Không giả định mọi biến đổi đều có thể đảo ngược. Lưu hoặc tái tạo bytecode gốc khi yêu cầu rollback thực sự cần thiết, đồng thời quản lý phiên bản class một cách an toàn.

## 16. Retransform và redefine có giới hạn

Từ Java 6, `retransformClasses` yêu cầu runtime hỗ trợ retransformation và class mục tiêu có thể sửa đổi. Phương thức có thể ném `UnsupportedOperationException` nếu runtime không hỗ trợ retransformation hoặc `UnmodifiableClassException` nếu class mục tiêu không thể sửa đổi.

Redefinition dùng `redefineClasses` và `ClassDefinition`. Phương thức có thể ném `UnsupportedOperationException` nếu runtime không hỗ trợ redefine, `ClassNotFoundException` nếu class không được tìm thấy và `UnmodifiableClassException` nếu class không thể sửa đổi. Khả năng này cũng bị giới hạn bởi capability runtime và các quy tắc JVM về thay đổi cấu trúc class.

Thông thường, hot update không thể tùy ý thêm/xóa field, thay đổi method signature, superclass hoặc interface. Hãy thiết kế biến đổi trong giới hạn schema được phép và kiểm tra `isModifiableClass` trước khi thao tác.

Không gọi retransform/redefine lặp đi lặp lại như cách chữa lỗi callback. Phải xử lý nguyên nhân và xác minh bytecode trước.

## 17. Java 9 bổ sung Module vào transform callback

Từ Java 9, `ClassFileTransformer` có overload callback nhận thêm `Module`:

~~~java
public byte[] transform(
        Module module,
        ClassLoader loader,
        String className,
        Class<?> classBeingRedefined,
        ProtectionDomain protectionDomain,
        byte[] classfileBuffer)
        throws IllegalClassFormatException {
    return transform(
            loader, className, classBeingRedefined,
            protectionDomain, classfileBuffer);
}
~~~

Module giúp transformer biết class thuộc module nào, hữu ích khi instrument ứng dụng dùng Java Platform Module System.

Interface giữ callback cũ để tương thích. Nếu cần biên dịch trên Java 5–8, chỉ triển khai chữ ký năm tham số. Nếu build với Java 9+, có thể override overload sáu tham số để áp dụng policy theo module; đừng tham chiếu kiểu `Module` trong source phải biên dịch trên Java 5.

## 18. Xử lý exception trong transform

Callback khai báo `IllegalClassFormatException`. Exception này dùng để báo transformer không thể xử lý class bytes vì định dạng không hợp lệ.

Theo hợp đồng transformer:

- Nếu transformer ném exception không được bắt (kể cả `IllegalClassFormatException` hay `RuntimeException`), các transformer tiếp theo vẫn được gọi và quá trình load/redefine/retransform vẫn tiếp tục, tương đương hiệu ứng trả `null`.
- `IllegalClassFormatException` giúp phân biệt và hỗ trợ ghi log/chẩn đoán tình huống bytecode đầu vào sai định dạng, không phải cơ chế hủy việc nạp hoặc biến đổi class.
- Trả null có nghĩa không biến đổi, không phải một lỗi.

Không ném `RuntimeException` hay `IllegalClassFormatException` với kỳ vọng JVM sẽ hủy class loading. Nếu bytecode đầu vào không đúng định dạng theo điều kiện transformer yêu cầu, có thể ném `IllegalClassFormatException` kèm thông tin chẩn đoán để debug, nhưng không xem đây là cơ chế từ chối nạp class.

## 19. Bytecode đầu ra sai có thể gây lỗi ở JVM

Transformer có thể trả một byte array nhưng bytecode vẫn sai. JVM có thể từ chối class khi parse hoặc verify, dẫn đến lỗi như:

- `ClassFormatError`: cấu trúc class file không hợp lệ.
- `VerifyError`: bytecode không vượt qua verifier.
- `LinkageError`: liên kết class/method/field không hợp lệ hoặc xung đột.
- Lỗi tương thích khi thay đổi cấu trúc class vượt giới hạn redefine.

Các lỗi này có thể xuất hiện ở bước class definition hoặc khi JVM resolve/verify sau đó, không nhất thiết ngay tại dòng gọi transform.

Kiểm tra output bằng bytecode library và test trên đúng JDK. Không coi việc transformer trả về byte[] là bằng chứng class sẽ được JVM chấp nhận.

## 20. Callback có thể chạy đồng thời

JVM có thể tải nhiều class song song qua các class loader khác nhau. Vì vậy, cùng một transformer instance có thể nhận nhiều callback đồng thời.

Không dùng mutable field không đồng bộ để lưu state theo class. Nếu cần thống kê, dùng atomic counter hoặc cấu trúc concurrent; nếu cần cache, dùng key có đủ class loader/class identity và có chính sách giới hạn bộ nhớ.

Không giữ lock toàn cục trong transform. Callback có thể xảy ra trong quá trình khởi tạo class; lock có thể gây deadlock với luồng khác đang chờ class initialization hoặc class loader lock.

Giữ cấu hình transformer bất biến sau khi đăng ký nếu có thể. Khi cần tắt, dùng cờ trạng thái thread-safe để callback đang chạy có thể bỏ qua công việc.

## 21. Tránh đệ quy và side effect trong callback

Transform callback nằm trên đường class loading. Một hành động tưởng như bình thường như log message, gọi reflection hoặc khởi tạo helper có thể khiến JVM cần load thêm class trong khi transformer đang chạy.

Một số biện pháp:

- Khởi tạo dependency của transformer sớm.
- Loại trừ package agent và thư viện bytecode.
- Tránh I/O mạng, file hoặc database trong callback.
- Tránh gọi ứng dụng mục tiêu từ transformer.
- Không gọi retransform/redefine class đệ quy từ callback.
- Giới hạn log; ưu tiên counter hoặc buffer chẩn đoán an toàn.

Nếu cần thực hiện tác vụ nặng, callback chỉ nên thu thập metadata tối thiểu và đẩy công việc sang thành phần khác sau khi class bytes đã được xử lý đúng.

## 22. Quản lý lỗi và cleanup theo lifecycle

Một thành phần quản lý transformer nên giữ Instrumentation, transformer instance và trạng thái registration:

~~~java
public final class TransformerRegistration {
    private final Instrumentation instrumentation;
    private final ClassFileTransformer transformer;
    private boolean registered;

    public TransformerRegistration(
            Instrumentation instrumentation,
            ClassFileTransformer transformer) {
        this.instrumentation = instrumentation;
        this.transformer = transformer;
    }

    public synchronized void register() {
        if (!registered) {
            instrumentation.addTransformer(transformer);
            registered = true;
        }
    }

    public synchronized void unregister() {
        if (registered) {
            instrumentation.removeTransformer(transformer);
            registered = false;
        }
    }
}
~~~

Ví dụ minh họa chống đăng ký/gỡ lặp ở lifecycle đơn giản. Nếu transformer có thể được gọi đồng thời, trạng thái nội bộ của chính transformer vẫn cần thread-safe; synchronized ở registration không đồng bộ hóa callback do JVM gọi.

Nếu dùng overload retransformation-capable, cần kiểm tra capability và đăng ký bằng overload boolean trong phương thức register. Khi shutdown, gỡ transformer trước, sau đó đợi callback đang chạy kết thúc rồi giải phóng tài nguyên phụ thuộc.

## 23. Theo dõi trạng thái và chẩn đoán

Một agent vận hành tốt nên ghi nhận:

- Transformer nào đã đăng ký và capability của nó.
- Số callback được gọi và số class thực sự được biến đổi.
- Số lần transform bỏ qua vì không thuộc phạm vi.
- Số lỗi định dạng hoặc lỗi bytecode.
- Thời gian xử lý callback và các trường hợp vượt ngưỡng.
- Số lần register/remove và kết quả remove.
- Trạng thái retransform/redefine khi agent yêu cầu.

Không log toàn bộ bytecode hoặc dữ liệu nhạy cảm trong constant pool. Dùng class name đã lọc, mã lỗi, agent version và request/correlation ID phù hợp.

Metric và logging không được làm callback trở thành bottleneck. Tránh ghi log đồng bộ cho mọi class được load; ưu tiên counter, sampling và log theo lỗi.

## 24. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Tạo instance mới khi remove | Không gỡ đúng transformer đã đăng ký | Giữ reference chính xác |
| Đăng ký cùng transformer nhiều lần | Callback lặp và lifecycle khó quản lý | Đăng ký một lần có trạng thái |
| Nghĩ remove hoàn tác bytecode | Class đã load vẫn giữ bytecode cũ | Dùng retransform/redefine theo capability và giới hạn |
| Dùng overload boolean trên Java 5 | Không biên dịch trên baseline cũ | Overload này có từ Java 6 |
| Không khai báo manifest capability | Runtime không cấp capability cần thiết | Khai báo đúng manifest và kiểm tra API |
| Coi exception trong transform là cách hủy load class | JVM tiếp tục như khi trả null | Không dựa vào exception để chặn nạp class; dùng IllegalClassFormatException để ghi nhận lỗi format input |
| Trả bytecode chưa verify | ClassFormatError/VerifyError khi load | Kiểm tra output và test đúng runtime |
| Sửa trực tiếp input byte array | Làm hỏng dữ liệu pipeline | Tạo output byte array riêng |
| Dùng class name dạng dấu chấm | Không khớp internal name | Dùng slash notation |
| Giả định loader luôn khác null | Bỏ sót bootstrap class | Xử lý loader null |
| Chia sẻ mutable state không đồng bộ | Race khi callback song song | Immutable state/atomic/concurrent structure |
| Log hoặc load helper trong callback | Đệ quy class loading, deadlock | Khởi tạo trước, callback ngắn |
| Giả định transformer capable luôn nhận output lần trước | Áp dụng bytecode lặp hoặc sai logic | Hiểu quy tắc retransformation và baseline bytes |
| Đóng tài nguyên ngay sau remove | Callback đang chạy có thể còn dùng | Quản lý drain/đợi callback kết thúc |
| Bỏ qua module khi chạy Java 9+ | Policy theo module không chính xác | Override callback sáu tham số nếu cần |

## 25. Bài tập thực hành

**Bài tập 1 — Startup agent.** Tạo agent JAR có Premain-Class và đăng ký một transformer chỉ ghi nhận class name thuộc package test. Xác minh transformer được gọi khi class được load.

**Bài tập 2 — Return null.** Viết transformer chỉ quan sát class và luôn trả null. Xác minh class load bình thường và transformer không thay đổi bytecode.

**Bài tập 3 — Biến đổi bytecode.** Dùng bytecode library hiện hành để thay đổi một method đơn giản. Kiểm tra class sau load và xác minh verifier chấp nhận.

**Bài tập 4 — Đăng ký và gỡ.** Đăng ký một instance, gọi remove bằng đúng reference và kiểm tra boolean. Sau đó thử remove lần nữa và quan sát kết quả.

**Bài tập 5 — Callback đang chạy.** Tạo callback có thời gian xử lý ngắn có kiểm soát, gọi remove đồng thời và xác minh callback đã bắt đầu có thể vẫn hoàn tất sau remove.

**Bài tập 6 — Retransformation.** Trên JDK hỗ trợ, khai báo Can-Retransform-Classes, đăng ký transformer capable, gọi retransformClasses và ghi nhận callback. So sánh với transformer incapable.

**Bài tập 7 — Lỗi format.** Tạo fixture class bytes không hợp lệ và kiểm tra IllegalClassFormatException. Phân biệt với exception thông thường và bytecode output sai.

**Bài tập 8 — Concurrency.** Tải nhiều class từ nhiều class loader song song. Dùng counter thread-safe và xác minh transformer không có race hoặc deadlock.

**Bài tập 9 — Java version boundary.** Biên dịch implementation năm tham số theo baseline Java 5. Với source Java 9+, override thêm callback có Module và áp dụng filter theo module.

**Bài tập 10 — Rollback.** Biến đổi một class bằng transformer capable, gỡ transformer và retransform class nếu runtime hỗ trợ. Ghi nhận giới hạn khi transformer thuộc nhóm incapable hoặc class không modifiable.

## 26. Ghi nhớ

- `ClassFileTransformer` là callback biến đổi bytecode; `Instrumentation.addTransformer` đăng ký và `removeTransformer` gỡ đúng instance.
- Trả null khi không biến đổi; trả byte array mới khi có biến đổi; không sửa trực tiếp input buffer.
- Class name dùng internal form với dấu slash; bootstrap loader có thể là null.
- Transformer callback có thể chạy đồng thời; giữ state thread-safe và tránh đệ quy class loading.
- removeTransformer chỉ gỡ khỏi các lần xử lý tương lai; callback đang chạy có thể vẫn được gọi và class đã load không tự hoàn tác.
- Java 6 bổ sung overload addTransformer có cờ retransformation và API retransform; Java 5 chỉ có overload một tham số.
- Retransformation-incapable transformer không được gọi lại khi retransform; output trước đó được JVM tái sử dụng.
- Transformer capable được gọi lại khi retransform; kiểm tra manifest capability và isRetransformClassesSupported trước khi dùng.
- Exception thông thường trong transform có thể được coi như không biến đổi; dùng IllegalClassFormatException để báo class bytes không hợp lệ.
- Bytecode đầu ra sai có thể dẫn đến ClassFormatError, VerifyError hoặc LinkageError.
- Java 9 bổ sung callback có Module; chỉ dùng overload sáu tham số khi build target hỗ trợ.
- API `java.lang.instrument` có từ Java 5 và vẫn áp dụng trong Java hiện đại; dynamic agent loading cần tuân thủ policy của runtime triển khai.

