# Giới hạn biến đổi đối với framework và công cụ sinh bytecode

> Cập nhật ngày 29-11-2026. Class-File API (`java.lang.classfile`) đã ổn định từ JDK 24 theo JEP 484. Bài viết dùng API Java SE 27 hiện hành. Cần phân biệt biến đổi byte của class file trước khi nạp với thay đổi định nghĩa của class đã được JVM nạp; hai công việc này có cơ chế và giới hạn khác nhau.

Framework, agent và công cụ sinh bytecode thường cần thay đổi class file để thêm mã đo thời gian, kiểm tra quyền, tạo proxy, dệt lời gọi hoặc sinh lớp lúc chạy. Class-File API cung cấp mô hình cấp cao để đọc, tạo và biến đổi class file mà không phải tự thao tác trực tiếp trên từng byte, chỉ số constant pool hay offset của instruction.

Tuy vậy, một class file được ghi ra thành công chưa chắc có thể nạp, liên kết hoặc hoạt động đúng trong ứng dụng. Công cụ phải tính đến phiên bản class file, verifier của JVM, thuộc tính mở rộng, class loader, module, các class phụ thuộc và quy tắc instrumentation. Đây là những giới hạn cần thiết kế ngay từ đầu khi xây dựng framework hoặc bytecode generator.

## 1. Phân biệt ba phạm vi biến đổi

Trước khi chọn API, hãy xác định thời điểm và đối tượng cần biến đổi:

| Phạm vi | Cơ chế | Giới hạn chính |
| --- | --- | --- |
| Biến đổi file `.class` độc lập trước khi chạy | `ClassFile.parse(...)`, `ClassFile.transformClass(...)`, `ClassFile.build(...)` | Công cụ chịu trách nhiệm ghi file mới, cập nhật các class phụ thuộc và kiểm thử artifact sau biến đổi |
| Biến đổi class khi JVM đang nạp class | `java.lang.instrument.ClassFileTransformer` kết hợp `Instrumentation.addTransformer(...)` | Transformer phải trả về class file hợp lệ trước khi JVM định nghĩa class; thứ tự transformer và class loader ảnh hưởng kết quả |
| Thay đổi class đã được nạp | `Instrumentation.retransformClasses(...)` hoặc `redefineClasses(...)` | JVM giới hạn thay đổi cấu trúc class; không thể tùy ý thêm/xóa field, method hoặc đổi quan hệ kế thừa |

Class-File API xử lý cấu trúc byte của class file và tạo ra byte mới. Nó không tự định nghĩa class vào một class loader, không thay thế class đã nạp trong JVM và không tự quản lý vòng đời của Java agent. Nếu cần biến đổi trong lúc nạp hoặc thay đổi class đang chạy, phải kết hợp Class-File API với cơ chế phù hợp của `java.instrument` hoặc class loader do ứng dụng quản lý.

## 2. Class-File API ổn định và phạm vi hỗ trợ

Class-File API nằm trong package `java.lang.classfile` thuộc module `java.base`. Đây là API công khai của Java SE từ JDK 24, không phải API preview và không cần bật `--enable-preview`.

| JDK | JEP | Trạng thái |
| --- | --- | --- |
| 22 | [JEP 457](https://openjdk.org/jeps/457) | Preview lần 1 |
| 23 | [JEP 466](https://openjdk.org/jeps/466) | Preview lần 2 |
| 24 | [JEP 484](https://openjdk.org/jeps/484) | API ổn định, đưa vào Java SE |
| 25–27 | — | API tiếp tục ổn định |

Các thành phần chính của API gồm:

- `ClassFile`: ngữ cảnh đọc, biến đổi, tạo và kiểm tra class file.
- `ClassModel`: mô hình bất biến mô tả một class file đã phân tích.
- `ClassElement`, `MethodModel`, `FieldModel`, `CodeModel`: các phần tử cấu thành class, method, field và mã lệnh.
- `ClassBuilder`, `MethodBuilder`, `CodeBuilder`: builder tạo class, method và phần thân method.
- `ClassTransform`, `MethodTransform`, `CodeTransform`: quy tắc biến đổi các phần tử tương ứng.

API dùng mô hình, builder và transform để giữ phần không thay đổi, đồng thời tạo lại phần cần sửa. Nó quản lý nhiều chi tiết định dạng như constant pool, nhãn lệnh, offset và stack map trong các trường hợp được hỗ trợ. Công cụ vẫn phải xác định đúng thay đổi cần thực hiện và bảo đảm kết quả có ý nghĩa đối với chương trình.

## 3. Giới hạn của một phép transform đơn lẻ

`ClassFile.transformClass(model, transform)` biến đổi một `ClassModel` thành byte của một class file mới. Transform được gọi trên các phần tử của class và có thể giữ nguyên, loại bỏ hoặc thay thế chúng.

Ví dụ sau loại bỏ các method có tên bắt đầu bằng `debug` khỏi một class file độc lập:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.ClassTransform;
import java.lang.classfile.MethodModel;

public class RemoveDebugMethods {
    public static void main(String[] args) throws IOException {
        Path input = Path.of(args[0]);
        Path output = Path.of(args[1]);

        ClassFile classFile = ClassFile.of();
        ClassModel model = classFile.parse(input);

        ClassTransform transform = ClassTransform.dropping(element ->
                element instanceof MethodModel method
                        && method.methodName().stringValue().startsWith("debug"));

        byte[] transformed = classFile.transformClass(model, transform);
        var errors = classFile.verify(transformed);
        if (!errors.isEmpty()) {
            throw new IllegalStateException("Class file có lỗi verifier: " + errors);
        }

        Files.write(output, transformed);
    }
}
```

Ví dụ này chỉ biến đổi một class file. Nó không tìm và sửa các class khác đang gọi method đã bị xóa. Nếu `ServiceImpl` gọi `Target.debugTrace()`, việc xóa method khỏi `Target` có thể khiến `ServiceImpl` gặp `NoSuchMethodError` khi liên kết hoặc thực thi. `ClassFile.verify(...)` trên file `Target` không chứng minh toàn bộ ứng dụng không còn tham chiếu đến method đó.

Vì vậy, framework cần phân biệt:

- **Thay đổi cục bộ:** sửa phần thân method hoặc thêm metadata không làm thay đổi hợp đồng mà caller nhìn thấy.
- **Thay đổi hợp đồng:** đổi tên class, method, descriptor, access flag, superclass, interface hoặc xóa thành viên. Các class gọi, reflection, annotation processor, cấu hình framework, service descriptor và dữ liệu tuần tự hóa có thể phụ thuộc vào hợp đồng này.
- **Thay đổi liên class:** một phép đổi tên hoặc di chuyển class thường yêu cầu cập nhật nhiều class file, module descriptor, tài nguyên và metadata liên quan. Một `ClassTransform` không tự tìm và sửa toàn bộ dependency graph.

## 4. Biến đổi cấu trúc class đã nạp bị giới hạn

Class-File API có thể tạo một class file mới với cấu trúc khác. Nhưng khi dùng `Instrumentation.redefineClasses(...)` hoặc `retransformClasses(...)` để thay đổi class đã nạp, JVM áp dụng quy tắc riêng cho hot swap.

Theo hợp đồng instrumentation, việc redefine class đã nạp không được:

- Thêm, xóa hoặc đổi tên field.
- Thêm, xóa hoặc đổi tên method.
- Thay đổi chữ ký method.
- Thay đổi modifier của class, field hoặc method theo phạm vi bị JVM bảo vệ.
- Thay đổi quan hệ kế thừa.
- Thay đổi các attribute `NestHost`, `NestMembers`, `Record` hoặc `PermittedSubclasses`.

Các thay đổi thường dùng cho instrumentation là sửa phần thân method, constant pool hoặc attribute trong phạm vi JVM cho phép. Nếu framework cần thêm field trạng thái hoặc method hỗ trợ vào một class đang chạy, `redefineClasses` không phải cơ chế để làm việc đó.

Có thể chọn một hướng khác tùy mục tiêu:

- Biến đổi class file trước khi class được nạp.
- Dùng custom class loader để định nghĩa một class mới từ byte đã biến đổi.
- Tạo subclass, proxy hoặc decorator nếu có thể mở rộng qua hợp đồng công khai.
- Chuyển trạng thái bổ sung sang một bảng ngoài như `ClassValue` hoặc cấu trúc quản lý theo instance, nếu thiết kế cho phép.
- Lên kế hoạch restart hoặc redeploy nếu cần thay đổi schema của class đang chạy.

## 5. Class loader và module là một phần của hợp đồng

Hai class có cùng tên nhị phân nhưng được định nghĩa bởi hai class loader khác nhau là hai kiểu runtime khác nhau. Bytecode có thể hợp lệ về mặt cấu trúc nhưng vẫn không liên kết được nếu tham chiếu đến class được định nghĩa trong loader không nhìn thấy được.

Framework cần xác định rõ:

- Class nào sẽ định nghĩa class được sinh ra và class loader đó có nhìn thấy mọi kiểu được tham chiếu hay không.
- Package của class mới có đúng với package và module dự kiến hay không.
- Các kiểu được tham chiếu có quyền truy cập phù hợp theo access control và module boundaries hay không.
- Các quan hệ nestmate, sealed hierarchy, record component hoặc metadata module có còn nhất quán sau biến đổi hay không.
- Class được tạo có cùng miền bảo vệ (`ProtectionDomain`) và chính sách bảo mật phù hợp với ứng dụng hay không.

Không thể giải quyết các vấn đề này chỉ bằng cách thay chuỗi tên class trong constant pool. Framework phải phối hợp bytecode, class loader, module graph và cơ chế định nghĩa class. Với Java agent, `Instrumentation.redefineModule(...)` có thể điều chỉnh một số quan hệ đọc, export hoặc open của module khi JVM cho phép; nó không tự sửa mọi lỗi liên kết do class loader gây ra.

## 6. Verifier, stack map và tính hợp lệ của bytecode

JVM kiểm tra bytecode trước khi cho phép thực thi. Một phép biến đổi method body có thể làm thay đổi độ sâu operand stack, kiểu dữ liệu trên stack, biến cục bộ, branch target, exception handler và các điểm hợp nhất luồng điều khiển.

Class-File API hỗ trợ tạo lại nhiều cấu trúc phụ thuộc:

- Constant pool entries và các tham chiếu tương ứng.
- Label và vị trí lệnh khi code array thay đổi.
- Offset của branch và việc mở rộng short jump khi cần.
- `max_stack`, thông tin biến cục bộ và stack map theo quy tắc builder.
- Các cấu trúc exception handler gắn với code.

Tuy nhiên, việc builder tạo được byte không có nghĩa logic của transform đúng. Ví dụ, nếu transform chèn một lệnh `invokevirtual` nhưng operand stack không có receiver và đối số đúng kiểu, class có thể thất bại ở bước verifier hoặc khi chạy.

### Kiểm tra kết quả bằng `ClassFile.verify`

API cung cấp `ClassFile.verify(byte[])` và `ClassFile.verify(ClassModel)` để trả về danh sách `VerifyError` tìm được:

```java
import java.lang.classfile.ClassFile;
import java.util.List;

static void verifyTransformedClass(byte[] bytes) {
    List<VerifyError> errors = ClassFile.of().verify(bytes);
    if (!errors.isEmpty()) {
        throw new IllegalStateException("Bytecode không vượt qua verifier: " + errors);
    }
}
```

Việc kiểm tra này nên nằm trong pipeline của framework sau mỗi phép biến đổi. Nó vẫn không thay thế kiểm thử nạp class bằng JVM mục tiêu, kiểm thử liên kết với dependency thật hoặc kiểm thử hành vi nghiệp vụ.

### Stack map và class hierarchy resolver

`StackMapTable` hỗ trợ verifier kiểm tra kiểu tại các basic block. Mặc định, `StackMapsOption.STACK_MAPS_WHEN_REQUIRED` cố gắng tái sử dụng stack map tương thích hoặc sinh lại khi cần. Quá trình sinh có thể thất bại nếu code có vùng không thể tới hoặc các lệnh nhảy kiểu cũ `jsr`/`ret`.

`DeadCodeOption.PATCH_DEAD_CODE` mặc định có thể thay vùng code không thể tới bằng mã giả để tạo stack map hợp lệ. Nếu công cụ cần giữ nguyên dead code, phải chủ động chọn cách xử lý stack map và cung cấp frame hợp lệ khi cần. Không nên đổi sang `DROP_STACK_MAPS` một cách tùy tiện: với class version yêu cầu stack map, bytecode có branch hoặc exception handler mà không có frame hợp lệ sẽ không vượt qua verifier.

Khi sinh code tham chiếu đến class không có trong system class loader, resolver mặc định có thể không đủ thông tin. Framework chạy trong application server, plugin host hoặc agent nên cung cấp `ClassHierarchyResolver` phù hợp với class loader thực tế để API có thể tính common superclass/interface và tạo stack map chính xác.

## 7. Attribute có thể chứa tham chiếu mà framework không nhìn thấy

Class file chứa nhiều attribute ngoài bytecode, ví dụ annotation, generic signature, nest metadata, record component, module metadata, line number và thông tin debug. Một số attribute tham chiếu đến constant pool hoặc vị trí trong code array. Khi các vị trí này thay đổi, API có thể cập nhật các tham chiếu mà nó hiểu.

Không phải attribute nào cũng có dependency được API quản lý. `AttributeMapper.AttributeStability` mô tả mức độ phụ thuộc:

| Mức | Ý nghĩa khi biến đổi |
| --- | --- |
| `STATELESS` | Chỉ chứa dữ liệu độc lập; có thể sao chép nguyên dạng |
| `CP_REFS` | Có tham chiếu constant pool; cần dịch chỉ số nếu constant pool thay đổi |
| `LABELS` | Có tham chiếu vị trí trong code array; cần cập nhật nếu code thay đổi |
| `UNSTABLE` | Tham chiếu cấu trúc mà API không quản lý đầy đủ; việc viết lại có thể không còn đúng |
| `UNKNOWN` | API không biết cấu trúc hoặc dependency của attribute |

Mặc định `AttributesProcessingOption.PASS_ALL_ATTRIBUTES` giữ lại các attribute gốc. Điều này hữu ích khi muốn bảo toàn metadata, nhưng không bảo đảm attribute `UNKNOWN` hoặc `UNSTABLE` vẫn chính xác nếu transform thay đổi cấu trúc mà attribute đó tham chiếu.

Framework có thể chọn `DROP_UNKNOWN_ATTRIBUTES` hoặc `DROP_UNSTABLE_ATTRIBUTES` để loại bỏ các attribute không thể bảo đảm. Đây là quyết định tương thích, không phải bước tối ưu vô hại: annotation hoặc metadata do framework khác sử dụng có thể biến mất. Nếu cần bảo toàn custom attribute, hãy đăng ký `AttributeMapper` phù hợp, mô tả chính xác cách đọc/ghi và mức `AttributeStability`; chỉ đánh dấu ổn định khi đã hiểu đầy đủ dependency của dữ liệu.

## 8. Tương thích với class file của JDK khác

Một runtime chỉ hỗ trợ những class file version mà nó hiểu. `ClassFile.latestMajorVersion()` cho biết major version cao nhất mà runtime hiện tại hỗ trợ. JDK 27 có major version 71. Nếu `ClassFile.parse(...)` gặp class file bị lỗi định dạng hoặc có version mới hơn runtime, nó có thể ném `IllegalArgumentException`.

Việc parse còn có tính lazy: `parse(...)` có thể trả về `ClassModel` trước khi mọi cấu trúc con được phân tích. Một accessor truy cập đến phần dữ liệu không hợp lệ có thể ném `IllegalArgumentException` sau đó. Vì vậy, framework không nên chỉ bọc lời gọi `parse` rồi coi như đã xác nhận toàn bộ class file.

Đối với công cụ phải chạy trên nhiều phiên bản JDK:

- Kiểm tra major/minor version trước khi áp dụng quy tắc có giả định về instruction hoặc attribute.
- Xác định rõ dải class file version được hỗ trợ; nếu gặp version mới hơn, bỏ qua an toàn hoặc từ chối có thông báo thay vì đoán cấu trúc.
- Nếu build class file cho runtime cũ, đặt version đích có chủ đích bằng `ClassBuilder.withVersion(...)`; đồng thời chỉ sinh instruction và attribute mà runtime đích hỗ trợ.
- Không chỉ hạ major version của một class mới rồi kỳ vọng nó chạy trên JDK cũ. Opcode, constant pool entry, attribute và quy tắc verifier mới vẫn có thể không được runtime đó hỗ trợ.
- Nhận biết class file preview có minor version `65535`. JVM chỉ nạp class preview bằng đúng phiên bản Java tương ứng và khi preview được bật; transform không tự loại bỏ sự phụ thuộc preview.

Các transform có xử lý mọi `ClassElement` hoặc `CodeElement` nên xác định chính sách cho phần tử mới xuất hiện ở JDK sau. Nếu logic bắt buộc hiểu mọi loại element, hãy từ chối khi gặp element chưa biết hoặc class version ngoài phạm vi hỗ trợ. Nếu chỉ sửa một loại element cụ thể, có thể chuyển nguyên những element khác bằng `builder.with(element)` khi chúng không bị ảnh hưởng bởi thay đổi. Bỏ qua một element trong transform đồng nghĩa với việc loại bỏ nó khỏi class file đầu ra.

## 9. Giới hạn của Java Instrumentation

`ClassFileTransformer` là điểm móc để biến đổi class file trong quá trình JVM định nghĩa, redefine hoặc retransform class. Agent đăng ký transformer bằng `Instrumentation.addTransformer(...)`.

Khi transformer không cần thay đổi class, nó nên trả về `null`. Khi có thay đổi, transformer phải tạo và trả về một `byte[]` mới; không sửa trực tiếp `classfileBuffer` đầu vào. Nếu có nhiều transformer, byte đầu ra của transformer trước trở thành đầu vào của transformer tiếp theo.

Một số giới hạn quan trọng:

- Transformer chạy trước khi JVM xác minh và áp dụng class file. JVM vẫn có thể từ chối byte đầu ra nếu sai định dạng, verifier hoặc quy tắc redefine.
- Khả năng retransformation là tùy chọn. Agent phải khai báo manifest `Can-Retransform-Classes: true`, đăng ký transformer với `canRetransform = true` và kiểm tra `Instrumentation.isRetransformClassesSupported()`.
- Transformer phải hỗ trợ đúng semantics của retransformation. Với transformer không có khả năng retransformation, JVM tái sử dụng kết quả biến đổi trước đó; với transformer có khả năng retransformation, phương thức `transform` được gọi lại.
- Khi retransformation, thứ tự gọi transformer được xác định bởi nhóm capable/incapable và thứ tự đăng ký. Không giả định transformer luôn nhận byte gốc chưa qua mọi biến đổi.
- Nếu transformer ném exception, JVM vẫn tiếp tục gọi các transformer khác và tiếp tục yêu cầu load/redefine/retransform; exception không phải cơ chế chắc chắn để hủy toàn bộ quá trình. Hãy ghi log và trả `null` khi muốn bỏ qua class có lỗi có kiểm soát.
- Biến đổi core JDK class mà chính transformer cần nạp hoặc resolve trong lúc chạy có thể gây class circularity hoặc `LinkageError`. Cần tránh phụ thuộc vòng và kiểm soát các class mà agent được phép biến đổi.

Với agent production, nên lọc theo module, class loader, tên class và điều kiện cần thiết trước khi parse. Không nên parse mọi class của JVM nếu chỉ cần instrument một package của ứng dụng.

## 10. Một class file hợp lệ chưa chắc tương thích với framework

Bytecode có thể vượt qua verifier nhưng vẫn phá vỡ hợp đồng của framework. Ví dụ:

- Spring hoặc dependency injection framework có thể dựa vào constructor, annotation, modifier, generic signature hoặc tên method để tạo bean và proxy.
- ORM có thể dựa vào constructor, field access, getter/setter, annotation và metadata record.
- Serialization framework có thể dựa vào tên field, `serialVersionUID`, constructor đặc biệt hoặc custom serialization methods.
- Coverage/profiling/monitoring agent có thể dựa vào line number, local variable table, method identity và thứ tự các transformer.
- Framework proxy có thể cần class không `final`, method có thể override và constructor có thể truy cập được.

Khi sửa một method body, hãy giữ nguyên các annotation, exception declaration, generic signature, access flag và metadata không liên quan. Khi thêm hoặc xóa thành viên trong quá trình build offline, hãy kiểm tra lại mọi công cụ tiêu thụ metadata và mọi class tham chiếu đến thành viên đó.

Nếu nhiều agent cùng instrument một class, hãy kiểm tra thứ tự transformer và khả năng phối hợp. Một transform không idempotent có thể chèn cùng đoạn mã nhiều lần khi class bị retransformation. Hãy thiết kế quy tắc nhận diện trạng thái đã instrument hoặc dựa đúng vào semantics của JVM để tránh lặp biến đổi.

## 11. Quy trình an toàn cho framework và bytecode generator

Một pipeline thực tế có thể tổ chức theo trình tự sau:

1. **Xác định mục tiêu:** offline artifact, load-time transformation hay live redefinition.
2. **Xác định phạm vi hỗ trợ:** JDK runtime, class file version, preview marker, class loader, module và loại class được phép biến đổi.
3. **Phân tích dependency:** xác định method/field/class bị thay đổi và các caller, reflection lookup, annotation, resource hoặc metadata phụ thuộc.
4. **Chọn transform nhỏ nhất:** dùng `ClassTransform`, `MethodTransform` hoặc `CodeTransform` ở phạm vi hẹp; chuyển nguyên các element không thay đổi bằng `builder.with(...)`.
5. **Xử lý attribute:** quyết định giữ, ánh xạ hoặc loại bỏ custom/unknown/unstable attribute; không mặc định metadata luôn còn đúng sau khi code thay đổi.
6. **Tạo lại và kiểm tra:** chạy `ClassFile.verify(...)`, kiểm tra version, load class bằng JVM mục tiêu và kiểm tra liên kết với dependency thật.
7. **Kiểm thử hành vi:** chạy test cho nhánh, exception, reflection, proxy, serialization và các framework sử dụng class đã biến đổi.
8. **Kiểm soát runtime:** với agent, kiểm tra manifest, retransformation support, transformer ordering, logging, idempotency và khả năng rollback.

Nên lưu lại byte gốc, byte sau biến đổi và thông tin phiên bản transform để có thể so sánh, tái tạo lỗi và rollback. Với framework chạy trong môi trường nhiều plugin hoặc nhiều agent, cần cung cấp cấu hình allowlist/denylist thay vì biến đổi mọi class nhìn thấy.

## 12. Khi nào dùng Class-File API và khi nào dùng thư viện khác?

Class-File API là lựa chọn mặc định tốt khi framework có thể yêu cầu JDK 24 trở lên và muốn dựa vào API công khai của Java để đọc, tạo hoặc biến đổi class file. Nó giúp tránh phụ thuộc vào implementation nội bộ của JDK và cung cấp mô hình tương thích với định dạng class file của JDK đang chạy.

Thư viện bytecode bên ngoài như ASM vẫn có giá trị. Framework cần hỗ trợ JDK cũ hơn Java 24, cần hệ sinh thái plugin đã tích hợp ASM, hoặc cần các tiện ích chuyên biệt có thể tiếp tục dùng thư viện đó. Không nên dùng package nội bộ như `jdk.internal.org.objectweb.asm` làm dependency ứng dụng: đó không phải API công khai được bảo đảm tương thích.

Lựa chọn công cụ nên dựa trên JDK tối thiểu mà sản phẩm hỗ trợ, mức độ cần kiểm soát class file, yêu cầu về custom attribute, runtime instrumentation và khả năng kiểm thử trên class loader thực tế. Việc đổi thư viện bytecode không tự giải quyết các giới hạn của verifier, class loader hoặc JVM redefinition.

## Tài liệu tham khảo

- [JEP 457 — Class-File API (Preview), JDK 22](https://openjdk.org/jeps/457)
- [JEP 466 — Class-File API (Second Preview), JDK 23](https://openjdk.org/jeps/466)
- [JEP 484 — Class-File API, JDK 24](https://openjdk.org/jeps/484)
- [Class-File API — Java SE 27, `ClassFile`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.html)
- [ClassFileTransform — Java SE 26 API và hướng dẫn transform](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/classfile/ClassFileTransform.html)
- [ClassFile.AttributesProcessingOption — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.AttributesProcessingOption.html)
- [AttributeMapper.AttributeStability — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/AttributeMapper.AttributeStability.html)
- [ClassFile.StackMapsOption — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.StackMapsOption.html)
- [Instrumentation — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.instrument/java/lang/instrument/Instrumentation.html)
- [ClassFileTransformer — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.instrument/java/lang/instrument/ClassFileTransformer.html)
