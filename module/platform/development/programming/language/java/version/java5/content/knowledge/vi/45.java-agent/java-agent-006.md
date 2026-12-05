# Giá trị trả về của transformer và thứ tự xử lý

## 1. Transformer nằm ở đâu trong quá trình nạp lớp?

`ClassFileTransformer` là điểm mở rộng của Java Instrumentation API. Agent đăng ký một transformer với `Instrumentation.addTransformer()` để JVM gọi phương thức `transform()` khi một class được nạp, redefine hoặc retransform theo khả năng runtime.

Transformer nhận bytecode ở dạng class-file bytes trước khi JVM xác minh và áp dụng định nghĩa lớp. Nó có thể:

- Trả `null` để giữ nguyên bytecode đầu vào hiện tại.
- Trả một mảng `byte[]` mới chứa class file đã biến đổi.
- Ném exception để báo lỗi xử lý; theo hợp đồng API, tác động tới pipeline giống như không biến đổi.

Khi có nhiều transformer, JVM ghép các lần biến đổi thành một chuỗi. Byte array do transformer trước trả về trở thành đầu vào cho transformer tiếp theo. Vì vậy, giá trị trả về và thứ tự gọi quyết định chính xác bytecode cuối cùng mà JVM nhận được.

Bài thuộc chương **Java agent** của module **JAVA_VERSION_JAVA5**. Nội dung tập trung vào semantics của return value, cách các transformer phối hợp, thứ tự bốn nhóm transformer, khác biệt giữa class load/redefine/retransform, exception handling, đăng ký và gỡ transformer, cũng như kiểm thử pipeline. ClassFileTransformer và Instrumentation có từ Java 5; retransformation được bổ sung ở Java 6; overload có thông tin Module xuất hiện ở Java 9. Các ranh giới phiên bản được nêu rõ để code tương thích runtime mục tiêu.

## 2. Chữ ký transform và ý nghĩa tham số

Chữ ký gốc có từ Java 5:

~~~java
byte[] transform(
    ClassLoader loader,
    String className,
    Class<?> classBeingRedefined,
    ProtectionDomain protectionDomain,
    byte[] classfileBuffer
) throws IllegalClassFormatException;
~~~

Các tham số:

| Tham số | Ý nghĩa |
|---|---|
| `loader` | Defining class loader; có thể là null nếu bootstrap loader định nghĩa lớp |
| `className` | Tên lớp theo internal form, ví dụ `com/acme/OrderService` |
| `classBeingRedefined` | null khi định nghĩa lớp lần đầu; có Class object khi redefine hoặc retransform |
| `protectionDomain` | ProtectionDomain của lớp đang được định nghĩa hoặc thay thế |
| `classfileBuffer` | Byte array chứa class file đầu vào; transformer không được sửa mảng này |

Tên lớp dùng dấu gạch chéo thay vì dấu chấm. Không tự đổi tên trước khi chuyển cho thư viện bytecode nếu thư viện đó mong đợi internal name.

`loader == null` không có nghĩa lớp không có defining loader; nó thường biểu thị bootstrap loader. Các lớp do application server hoặc plugin loader định nghĩa có thể có loader riêng dù cùng binary name.

## 3. Ba kết quả của transform

Hợp đồng return value có ba trường hợp cần phân biệt:

| Kết quả | Ý nghĩa | Pipeline tiếp tục thế nào? |
|---|---|---|
| `null` | Transformer không biến đổi lớp | Transformer kế tiếp nhận bytecode hiện tại |
| Mảng byte hợp lệ mới | Transformer thay thế class file | Transformer kế tiếp nhận mảng mới |
| Exception | Transformer không cung cấp kết quả biến đổi | JVM xử lý như không biến đổi và vẫn gọi transformer kế tiếp |

Nếu transformer trả null, không có nghĩa toàn bộ pipeline bị bỏ qua. Nó chỉ có nghĩa transformer hiện tại không thay đổi bytecode mà nó nhận được.

Nếu transformer A trả bytecode A' và transformer B trả null, kết quả A' tiếp tục được dùng. Nếu B trả B', transformer C nhận B'.

Không dùng mảng rỗng để biểu thị “không thay đổi”. Mảng rỗng là một class file không hợp lệ và có thể khiến JVM ném ClassFormatError.

## 4. Vì sao classfileBuffer không được sửa trực tiếp?

API yêu cầu transformer không sửa mảng `classfileBuffer` đầu vào. Khi cần biến đổi, tạo mảng mới chứa class file đầu ra.

Lý do:

- Đầu vào có thể là kết quả của transformer chạy trước.
- Các transformer khác cần nhận đúng bytecode mà pipeline đang truyền.
- Một số lần gọi có thể dùng lại dữ liệu đầu vào cho quá trình retransformation.
- Việc sửa tại chỗ làm khó xác định transformer nào đã thay đổi bytes và khiến lỗi phụ thuộc thứ tự gọi.

Mẫu xử lý:

~~~java
public byte[] transform(
        ClassLoader loader,
        String className,
        Class<?> classBeingRedefined,
        ProtectionDomain domain,
        byte[] classfileBuffer)
        throws IllegalClassFormatException {

    if (!shouldTransform(className, loader)) {
        return null;
    }

    byte[] transformed = bytecodeEditor.transform(classfileBuffer);

    if (transformed == null) {
        return null;
    }

    return transformed;
}
~~~

Trong ví dụ, `bytecodeEditor` đại diện cho một adapter tới thư viện bytecode đã được kiểm chứng. Adapter phải đọc đầu vào mà không sửa nó và trả một mảng mới chứa class file hợp lệ. Không coi đoạn ví dụ là thư viện có sẵn trong JDK.

Nếu thư viện bytecode có API sửa trực tiếp byte array, hãy đưa một bản sao vào thư viện và chỉ trả kết quả mới sau khi hoàn tất biến đổi.

## 5. Ví dụ transformer chỉ lọc và không biến đổi

Transformer không bắt buộc phải thay đổi mọi lớp nó nhận được:

~~~java
import java.lang.instrument.ClassFileTransformer;
import java.lang.instrument.IllegalClassFormatException;
import java.security.ProtectionDomain;

public final class ApplicationClassFilter
        implements ClassFileTransformer {

    public byte[] transform(
            ClassLoader loader,
            String className,
            Class<?> classBeingRedefined,
            ProtectionDomain domain,
            byte[] classfileBuffer)
            throws IllegalClassFormatException {

        if (className == null) {
            return null;
        }

        if (!className.startsWith("com/acme/")) {
            return null;
        }

        // Lớp thuộc phạm vi quan sát, nhưng chưa cần sửa bytecode.
        return null;
    }
}
~~~

Ví dụ này trả null cho mọi lớp. Nó có thể là bước đầu khi agent chỉ muốn đếm hoặc ghi nhận metadata class loading. Nếu ghi metadata, hãy giữ callback transform nhẹ và tránh khởi tạo logging framework nặng ngay trong class loading path.

Bộ lọc package phải tính tới class loader. Hai lớp cùng tên nhưng do hai loader khác nhau định nghĩa là hai class identity khác nhau.

## 6. Cách các transformer ghép kết quả

Giả sử có ba transformer A, B và C:

~~~text
Class file đầu vào
        |
        v
Transformer A
        |
        | trả bytes A'
        v
Transformer B
        |
        | trả null
        v
Transformer C
        |
        | trả bytes C'
        v
JVM nhận bytes C'
        |
        v
Verify và áp dụng định nghĩa lớp
~~~

B nhận bytes A' vì A đã biến đổi. B trả null nên bytes A' tiếp tục đi tới C. C trả C' nên JVM dùng C' làm class file đầu ra của pipeline.

Nếu A trả null, B nhận class file ban đầu. Nếu B ném exception, tác động tương đương B trả null; transformer tiếp theo vẫn được gọi.

Một transformer không nên giả định đầu vào luôn là bytecode gốc từ compiler. Nó có thể đã được agent khác biến đổi trước đó. Hãy parse class file đầu vào thực tế và chỉ thay đổi cấu trúc mà transformer sở hữu.

## 7. Thứ tự bốn nhóm transformer

Java Instrumentation quy định thứ tự áp dụng các nhóm transformer như sau:

| Thứ tự | Nhóm |
|---:|---|
| 1 | Retransformation-incapable Java transformers |
| 2 | Retransformation-incapable native transformers |
| 3 | Retransformation-capable Java transformers |
| 4 | Retransformation-capable native transformers |

Trong từng nhóm, transformer được gọi theo thứ tự đăng ký. Native transformer được cung cấp qua sự kiện `ClassFileLoadHook` của JVMTI.

Thứ tự này quan trọng khi agent Java phối hợp với profiler, debugger hoặc công cụ native. Không giả định mọi transformer trong process được gọi theo một danh sách duy nhất chỉ dựa trên thời điểm agent khởi chạy.

Nếu nhiều agent Java cùng đăng ký transformer trong một nhóm, thứ tự đăng ký quyết định chuỗi biến đổi trong nhóm đó. Bytecode đầu ra của lần gọi trước là đầu vào của lần gọi tiếp theo.

## 8. Transformer incapable và capable khác nhau thế nào?

Có hai loại transformer theo tham số `canRetransform` khi đăng ký:

- **Retransformation-incapable:** đăng ký bằng `addTransformer(transformer)` hoặc `addTransformer(transformer, false)`.
- **Retransformation-capable:** đăng ký bằng `addTransformer(transformer, true)` khi JVM hỗ trợ.

Transformer incapable vẫn được gọi khi lớp được định nghĩa lần đầu và khi lớp được redefine. Trong một lần retransform, JVM không gọi lại transformer incapable; JVM tự động áp dụng lại kết quả biến đổi trước đó của transformer này.

Transformer capable được gọi lại trong mỗi lần retransform. Vì vậy, agent có thể tính toán lại biến đổi từ đầu vào mà JVM cung cấp trong lần retransform.

Khả năng retransform được bổ sung ở Java 6. Java 5 chỉ có overload `addTransformer(ClassFileTransformer)` và transformer đăng ký theo cách đó là incapable.

## 9. Thứ tự xử lý khi định nghĩa lớp lần đầu

Khi class được nạp lần đầu, JVM gọi các nhóm transformer theo thứ tự quy định. Trong mỗi nhóm, thứ tự đăng ký được giữ.

Ví dụ có:

- Java transformer A đăng ký incapable.
- Java transformer B đăng ký incapable.
- Java transformer C đăng ký capable.
- Native transformer N thuộc nhóm incapable.
- Native transformer M thuộc nhóm capable.

Pipeline có thứ tự nhóm:

~~~text
A -> B -> N -> C -> M -> JVM
~~~

Trong ví dụ này, nếu A và B cùng thay đổi class file, N nhận đầu ra của B. C nhận đầu ra của N. M nhận đầu ra của C. JVM xác minh và áp dụng bytes cuối cùng.

Đây là thứ tự nhóm; vị trí của transformer Java/native phụ thuộc capability, không chỉ phụ thuộc thời điểm đăng ký.

## 10. Thứ tự khi retransformation

Trong lần retransformation:

1. JVM bắt đầu từ class file bytes ban đầu hoặc bytes của lần redefine gần nhất.
2. Kết quả trước đó của transformer incapable được tự động áp dụng lại, không gọi lại transform của chúng.
3. Các transformer capable được gọi lại theo thứ tự nhóm và thứ tự đăng ký.
4. JVM áp dụng class file kết quả sau khi pipeline hoàn tất.

Sơ đồ khái quát:

~~~text
Original / last redefined bytes
             |
             v
Reapply previous incapable transformations
             |
             v
Call capable transformer A
             |
             v
Call capable transformer B
             |
             v
Call capable native transformers
             |
             v
Verify and install new class definition
~~~

Vì transformer incapable không được gọi lại, side effect bên ngoài như đếm số lần transform trong callback sẽ không tăng cho chúng ở mỗi lần retransform. Không dùng số callback của một transformer incapable làm bộ đếm tổng số lần lớp được retransformed.

## 11. Đầu vào transform khác nhau giữa load, redefine và retransform

Đầu vào của transformer đầu tiên phụ thuộc thao tác:

| Thao tác | Bytecode đầu vào ban đầu |
|---|---|
| Class load | Bytes được truyền vào ClassLoader.defineClass hoặc native equivalent |
| Class redefine | Bytes trong ClassDefinition truyền cho Instrumentation.redefineClasses |
| Class retransform | Bytes của lần định nghĩa ban đầu hoặc lần redefine gần nhất, sau khi JVM tự áp dụng lại các biến đổi incapable |

Trong lần retransformation, constant pool layout hoặc một số attribute có thể khác so với file class gốc. Transformer không nên phụ thuộc vào constant pool index cố định, byte offset cố định hoặc thứ tự method được giữ nguyên.

Hãy nhận diện method theo tên và descriptor, parse cấu trúc class file bằng thư viện phù hợp và kiểm tra output theo semantics redefine/retransform.

## 12. Return null trong từng giai đoạn

Return null luôn có nghĩa transformer hiện tại không cung cấp một biến đổi mới. Nhưng bytecode được giữ lại có thể khác theo vị trí trong pipeline:

- Nếu transformer đầu tiên trả null, đầu vào gốc tiếp tục đi tới transformer tiếp theo.
- Nếu transformer ở giữa trả null, kết quả của transformer trước tiếp tục đi tới transformer sau.
- Nếu transformer cuối trả null, kết quả của transformer trước được chuyển cho JVM.
- Nếu mọi transformer đều trả null, JVM dùng class file đầu vào ban đầu hoặc kết quả incapable được JVM tái áp dụng trong lần retransform.

Không hiểu null là “xóa các biến đổi trước”. Transformer không có quyền xóa kết quả trước đó chỉ bằng cách trả null.

Nếu cần hoàn nguyên instrumentation, transformer phải chủ động tạo class file đầu ra tương ứng với trạng thái mong muốn và phải tuân thủ giới hạn redefine/retransform.

## 13. Exception trong transform có tác động gì?

Theo hợp đồng ClassFileTransformer, nếu transformer ném exception mà không bắt, các transformer tiếp theo vẫn được gọi và JVM vẫn tiếp tục thử load, redefine hoặc retransform lớp. Tác động của exception giống như transformer trả null.

Điều này có hai hệ quả:

- Exception không phải cơ chế từ chối class loading.
- Một lỗi trong agent có thể làm lớp được nạp với bytecode chưa được agent đó biến đổi.

Nếu đầu vào không phải class file hợp lệ, có thể ném `IllegalClassFormatException` để hỗ trợ log và debug. Nhưng exception này cũng có tác động pass-through; nó không bảo đảm JVM từ chối lớp.

Agent cần tự ghi nhận lỗi transform bằng logging/metrics nhẹ và quyết định policy vận hành. Nếu agent là công cụ quan sát, bỏ qua biến đổi có thể là lựa chọn degrade có kiểm soát. Nếu instrumentation thực thi một policy bắt buộc, cần có cơ chế fail-fast bên ngoài transform callback hoặc kiến trúc kiểm soát khác; không dựa vào exception để chặn lớp.

## 14. Không dùng return null để báo lỗi nghiêm trọng

Một lỗi phổ biến là catch mọi exception rồi trả null mà không ghi nhận:

~~~java
try {
    return bytecodeEditor.transform(classfileBuffer);
} catch (Exception ignored) {
    return null;
}
~~~

Cách này làm lỗi biến đổi biến mất khỏi log, trong khi JVM vẫn nạp lớp không có thay đổi dự kiến. Ứng dụng có thể chạy tiếp với hành vi thiếu instrumentation và khó phát hiện.

Một cách xử lý có quan sát:

~~~java
try {
    return bytecodeEditor.transform(classfileBuffer);
} catch (IllegalClassFormatException e) {
    recordTransformFailure(className, "invalid input format");
    throw e;
} catch (RuntimeException e) {
    recordTransformFailure(className, "transform implementation failed");
    throw e;
}
~~~

Ví dụ minh họa cách phân loại lỗi; hàm recordTransformFailure phải nhẹ, không ném exception và không tạo class loading đệ quy. Nếu lỗi không được bắt, JVM vẫn tiếp tục pipeline như không có biến đổi. Vì vậy, log/metric phải làm rõ lớp nào đã bị bỏ qua.

Không catch Throwable rồi nuốt mọi lỗi. Các lỗi nghiêm trọng như OutOfMemoryError không nên bị biến thành một lần bỏ qua instrumentation âm thầm.

## 15. Byte array trả về phải là class file hợp lệ

JVM xác minh bytes sau khi các transformer hoàn tất. Transformer chịu trách nhiệm trả class file đúng định dạng và phù hợp class file version của runtime.

Các lỗi có thể phát sinh:

- ClassFormatError nếu class file sai cấu trúc.
- VerifyError nếu bytecode hoặc stack map không hợp lệ.
- LinkageError nếu tham chiếu hoặc ràng buộc class loader không hợp lệ.
- NoSuchMethodError/NoSuchFieldError nếu bytecode tham chiếu thành viên không tồn tại.

Không dùng mảng byte tùy ý hoặc dữ liệu chưa hoàn tất làm return value. Nếu thư viện bytecode ném lỗi hoặc trả null, xác định rõ null của adapter nghĩa là “không thay đổi” hay “không tạo được output”; không trộn hai trạng thái.

Nên xác minh output trong test bằng cách load class trên JVM mục tiêu và gọi các method đã biến đổi. Chỉ parse được class file không có nghĩa bytecode đã vượt qua verifier.

## 16. Return value phải tuân thủ redefine semantics

Một lớp có thể được transform khi load lần đầu và sau đó được redefine/retransform. Kết quả lần sau phải là một class file hợp lệ theo quy tắc thay thế định nghĩa hiện tại.

Transformer cần tránh:

- Thêm field hoặc method ở lần đầu rồi tạo output có schema khác ở lần sau.
- Chèn hook trùng lặp khi transform được gọi lại.
- Phụ thuộc constant pool index của lần đầu.
- Giả định bytes retransformation luôn bằng bytes compiler tạo ra.
- Chỉ xử lý class load mà không xử lý trường hợp classBeingRedefined khác null.

Nếu agent không hỗ trợ redefine/retransform, thiết kế và đăng ký transformer theo capability phù hợp. Nếu có hỗ trợ, kiểm thử cả lần đầu, redefine và nhiều lần retransform trên cùng class.

## 17. Ví dụ đăng ký transformer incapable

Mẫu Java 5:

~~~java
Instrumentation instrumentation = obtainInstrumentation();

ClassFileTransformer transformer =
    new ApplicationClassFilter();

instrumentation.addTransformer(transformer);
~~~

Overload một tham số đã tồn tại từ Java 5 và đăng ký transformer incapable. Nó vẫn được gọi khi class load hoặc redefine, nhưng JVM tự áp dụng lại kết quả trước đó trong retransformation.

Không giả định gọi addTransformer một tham số sẽ làm transformer chạy lại trong mọi lần retransform. Nếu cần xử lý lại mỗi lần retransform, cần runtime hỗ trợ Java 6+ và đăng ký transformer capable.

## 18. Ví dụ đăng ký transformer capable trên Java 6+

Trên Java 6+, agent có thể yêu cầu retransformation capability:

~~~java
if (!instrumentation.isRetransformClassesSupported()) {
    throw new IllegalStateException(
        "JVM không hỗ trợ retransformation"
    );
}

instrumentation.addTransformer(transformer, true);
~~~

Manifest của agent phải khai báo:

~~~text
Can-Retransform-Classes: true
~~~

Nếu JVM không hỗ trợ retransformation mà agent yêu cầu capability này, addTransformer có thể ném UnsupportedOperationException. Kiểm tra capability trước khi đăng ký và chỉ bật manifest flag khi agent thực sự cần.

Một transformer capable được gọi lại trong mỗi lần retransformation. Việc đăng ký capable không tự động retransformation các lớp đã nạp; agent phải yêu cầu thao tác đó bằng Instrumentation API khi phù hợp.

## 19. removeTransformer và các callback đang chạy

`Instrumentation.removeTransformer()` gỡ một transformer khỏi danh sách đăng ký và trả boolean cho biết có tìm thấy instance cần gỡ hay không. Nếu cùng instance được thêm nhiều lần, API gỡ instance được thêm gần nhất.

Do class loading diễn ra đa luồng, transformer vẫn có thể nhận callback sau khi removeTransformer trả về. Một callback có thể đã bắt đầu hoặc đã lấy snapshot danh sách transformer trước khi thao tác gỡ hoàn tất.

Vì vậy:

- Không giải phóng state mà callback đang dùng ngay sau removeTransformer.
- Dùng lifecycle state để callback mới có thể nhanh chóng bỏ qua.
- Chờ các callback đang chạy kết thúc nếu cần dọn tài nguyên dùng chung.
- Không thêm cùng một instance nhiều lần; API cho phép nhưng điều đó dễ gây nhầm lẫn.
- Giữ tham chiếu đúng instance để có thể gỡ transformer.

removeTransformer không hoàn nguyên bytecode của lớp đã được biến đổi. Nó chỉ ngăn các lần gọi tương lai sau khi thao tác gỡ có hiệu lực; các lớp đã instrument vẫn giữ định nghĩa hiện tại cho tới khi có cơ chế thay thế phù hợp hoặc JVM restart.

## 20. Thread safety và tính reentrant của transformer

JVM có thể gọi transformer đồng thời từ nhiều luồng class loading. Một transformer dùng counter, cache hoặc bytecode editor mutable phải bảo đảm an toàn luồng.

Tránh:

- Dùng một parser mutable chung mà không đồng bộ.
- Giữ lock toàn cục trong lúc parse/transform class file.
- Gọi reflection hoặc Class.forName cho lớp đang được transform.
- Khởi tạo logging framework hoặc dependency injection trong callback.
- Gọi code ứng dụng có thể kích hoạt class loading đệ quy.
- Lưu class loader trong static map vô thời hạn.

Giữ callback ngắn, ít allocation và không có I/O đồng bộ. Nếu cần ghi nhận metadata, dùng cấu trúc thread-safe và giới hạn kích thước cache.

Guard chống reentrancy có thể hữu ích, nhưng không được dùng một cờ global khiến callback của thread khác bị bỏ qua nhầm. Nếu dùng ThreadLocal guard, phải cleanup trong finally.

## 21. Java 9: overload transform có Module

Từ Java 9, ClassFileTransformer có overload nhận thêm đối tượng `Module` của lớp đang được transform. Điều này giúp agent hiểu module chứa class đích và xử lý chính sách truy cập module chính xác hơn.

Thông tin module hữu ích khi:

- Instrument class thuộc named module.
- Agent cần kiểm tra module readability.
- Helper class của agent nằm trong module khác.
- Cần phối hợp với `Instrumentation.redefineModule()` để mở package có phạm vi hẹp.

Chữ ký module-aware:

~~~java
byte[] transform(
    Module module,
    ClassLoader loader,
    String className,
    Class<?> classBeingRedefined,
    ProtectionDomain protectionDomain,
    byte[] classfileBuffer
) throws IllegalClassFormatException;
~~~

API này không có trong Java 5 hoặc Java 8. Nếu agent hỗ trợ nhiều runtime, giữ implementation tương thích phiên bản hoặc build theo release phù hợp; không tham chiếu Module trong bytecode phải chạy trên Java 8.

## 22. Debug pipeline bằng metadata, không dump bí mật

Khi nhiều transformer phối hợp, log nên giúp trả lời:

- Transformer nào được gọi?
- Class name và class loader nào?
- Lần gọi thuộc load, redefine hay retransform?
- Transformer trả null, trả bytes mới hay gặp exception?
- Thời gian transform là bao lâu?
- Kích thước đầu vào/đầu ra thay đổi thế nào?
- JDK/provider và agent version nào đang chạy?

Không dump toàn bộ bytecode hoặc constant pool vào log production nếu không có lý do và kiểm soát dữ liệu. Class file có thể chứa tên package, method, string literal hoặc thông tin nội bộ của ứng dụng.

Dùng sampling hoặc debug mode có giới hạn. Metric transform duration, failure count, transformed class count và skipped count thường đủ để theo dõi hoạt động thường ngày.

## 23. Kiểm thử giá trị trả về và thứ tự xử lý

Nên có test độc lập cho từng tình huống:

| Tình huống | Kết quả mong đợi |
|---|---|
| Transformer trả null | Đầu vào hiện tại tiếp tục sang transformer sau |
| Transformer trả bytes mới | Transformer sau nhận đúng bytes mới |
| Transformer A trả bytes, B trả null | Output A tiếp tục được giữ |
| Transformer ném exception | Transformer sau vẫn được gọi; lớp vẫn được thử nạp |
| Transformer trả mảng rỗng | Test phát hiện class file không hợp lệ |
| Hai transformer cùng nhóm | Gọi theo thứ tự đăng ký |
| Java và native transformer | Tuân thủ thứ tự bốn nhóm |
| Retransform với incapable transformer | Không gọi lại incapable; dùng kết quả trước |
| Retransform với capable transformer | Gọi lại capable transformer |
| Remove khi class loading đồng thời | Chấp nhận callback đang chạy; không giải phóng state quá sớm |
| Cùng tên class, khác loader | Không trộn metadata hoặc cache |
| Module-aware transform | Module và loader được nhận diện đúng trên Java 9+ |
| Bytes đã biến đổi không hợp lệ | JVM từ chối khi verify/define theo lỗi tương ứng |

Test thứ tự nên dùng transformer giả ghi lại tên lần gọi và byte marker vào output để xác minh chuỗi. Không cần instrument class nghiệp vụ thật cho mọi test unit.

## 24. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Trả null với ý định từ chối lớp | JVM vẫn tiếp tục thử nạp lớp | Dùng cơ chế policy khác; exception không chặn pipeline |
| Trả byte array rỗng để biểu thị không đổi | ClassFormatError | Trả null |
| Sửa classfileBuffer | Vi phạm hợp đồng và làm hỏng pipeline | Tạo byte array đầu ra mới |
| Nghĩ transformer sau luôn nhận bytes gốc | Mất tương thích với agent trước | Xử lý bytecode hiện tại do pipeline truyền |
| Nghĩ thứ tự chỉ dựa vào thời điểm đăng ký | Sai khi có native và capable groups | Áp dụng thứ tự bốn nhóm |
| Nghĩ incapable chạy lại khi retransform | Sai số callback và state | Hiểu kết quả trước được JVM tái áp dụng |
| Bắt exception rồi trả null không log | Mất instrumentation âm thầm | Ghi metric/log lỗi nhẹ |
| Cho rằng IllegalClassFormatException từ chối class | Lớp vẫn được thử xử lý với bytes hiện tại | Dùng exception để chẩn đoán định dạng |
| Phụ thuộc constant pool index cố định | Hỏng khi retransform/redefine | Parse class file theo cấu trúc |
| Gỡ transformer rồi giải phóng state ngay | Callback đang chạy có thể truy cập state đã đóng | Quản lý lifecycle và in-flight calls |
| Dùng một transformer mutable không thread-safe | Race và output không xác định | Đồng bộ hẹp hoặc state bất biến |
| Không kiểm thử output trên JVM | Lỗi verifier/linkage xuất hiện ở production | Test load, verify và thực thi trên JDK mục tiêu |

## 25. Bài tập tự kiểm tra

### Bài 1 — Return null

Một transformer trả null thì transformer tiếp theo nhận dữ liệu nào?

**Đáp án:** Nhận bytecode hiện tại trước transformer đó; nếu transformer trước đã biến đổi, đầu vào là kết quả của transformer trước.

### Bài 2 — Return bytes

Khi transformer trả một byte array mới, JVM dùng ngay mảng đó để định nghĩa lớp phải không?

**Đáp án:** Chưa. Mảng đó được truyền cho transformer tiếp theo; JVM chỉ dùng kết quả cuối của pipeline sau khi các transformer hoàn tất.

### Bài 3 — Exception

Nếu transform ném IllegalClassFormatException, JVM có chắc chắn từ chối class không?

**Đáp án:** Không. Exception có tác động tương đương return null; pipeline tiếp tục và JVM vẫn thử xử lý class.

### Bài 4 — Order

Thứ tự bốn nhóm transformer là gì?

**Đáp án:** Retransformation-incapable Java, retransformation-incapable native, retransformation-capable Java, retransformation-capable native. Trong từng nhóm giữ thứ tự đăng ký.

### Bài 5 — Retransformation

Transformer incapable có được gọi lại trong mỗi lần retransform không?

**Đáp án:** Không. JVM tự áp dụng lại kết quả biến đổi trước đó của transformer incapable.

### Bài 6 — Java version

Overload addTransformer(transformer, true) có từ phiên bản nào?

**Đáp án:** Java 6. Java 5 chỉ có overload một tham số và transformer đó là incapable.

### Bài 7 — removeTransformer

removeTransformer trả về rồi có chắc chắn không còn callback nào đang chạy không?

**Đáp án:** Không. Do class loading đa luồng, callback đã bắt đầu hoặc đã được lên lịch vẫn có thể xảy ra sau khi gỡ.

### Bài 8 — Input buffer

Transformer có được sửa trực tiếp classfileBuffer không?

**Đáp án:** Không. API yêu cầu giữ nguyên input buffer; tạo byte array mới cho output đã biến đổi.

## 26. Ghi nhớ khi áp dụng trong Java hiện đại

**Return value của transform điều khiển bytecode nào được chuyển sang transformer kế tiếp.** Trả null để giữ nguyên đầu vào hiện tại; trả byte array mới để thay thế đầu vào; exception cũng có tác động pass-through và không phải cách từ chối class loading.

JVM gọi transformer theo bốn nhóm: incapable Java, incapable native, capable Java và capable native; trong từng nhóm giữ thứ tự đăng ký. Khi retransformation, transformer incapable không được gọi lại mà kết quả trước được JVM tái áp dụng; transformer capable được gọi lại.

Không sửa classfileBuffer, không trả mảng rỗng, không giả định bytecode là bản gốc và không bỏ qua class loader. Quản lý callback đa luồng, removeTransformer race, exception diagnostics và redefine semantics. Kiểm thử pipeline trên đúng JDK/provider trước khi triển khai.

ClassFileTransformer có từ Java 5, retransformation capability có từ Java 6 và overload nhận Module có từ Java 9. Chọn API theo runtime mục tiêu và giữ transformer đơn giản, xác định, dễ quan sát.

## 27. Tài liệu API tham khảo

- [ClassFileTransformer — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/ClassFileTransformer.html)
- [Instrumentation — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/Instrumentation.html)
- [ClassFileTransformer — Java SE 8](https://docs.oracle.com/javase/8/docs/api/java/lang/instrument/ClassFileTransformer.html)
- [ClassFileTransformer — Java SE 11](https://docs.oracle.com/en/java/javase/11/docs/api/java.instrument/java/lang/instrument/ClassFileTransformer.html)
