# MethodTransform, CodeTransform và phạm vi biến đổi

> Cập nhật ngày 29-11-2026. Class-File API đã ổn định từ JDK 24 theo JEP 484. `MethodTransform` và `CodeTransform` trong JDK 27 là API Java SE chính thức, không cần `--enable-preview` và không cần thêm module riêng vì chúng thuộc `java.base`.

Khi biến đổi bytecode, cần chọn đúng cấp độ của cấu trúc đang sửa. Một method gồm các thành phần như access flags, annotation, thông tin tham số, exception declaration và phần thân `Code`. Phần thân lại gồm instruction, label, exception handler, thông tin debug và một số attribute khác.

`MethodTransform` làm việc trên các thành phần của một method. `CodeTransform` làm việc sâu hơn, chỉ trên các thành phần bên trong `Code` attribute. Chọn đúng phạm vi giúp giữ lại metadata không liên quan và tránh vô tình làm thay đổi hợp đồng của method.

## 1. Cấu trúc và phạm vi của transform

Class-File API biểu diễn class file thành các model lồng nhau. Có thể hình dung phạm vi biến đổi như sau:

```text
ClassModel
  └─ ClassTransform
       └─ MethodModel
            └─ MethodTransform
                 ├─ AccessFlags
                 ├─ MethodParametersAttribute
                 ├─ RuntimeVisibleAnnotationsAttribute
                 ├─ ExceptionsAttribute
                 ├─ SignatureAttribute
                 └─ CodeModel
                      └─ CodeTransform
                           ├─ Instruction
                           ├─ LabelTarget
                           ├─ ExceptionCatch
                           ├─ LineNumber
                           ├─ LocalVariable
                           └─ StackMapTableAttribute
```

| API | Đầu vào | Phạm vi xử lý | Builder nhận kết quả |
| --- | --- | --- | --- |
| `ClassTransform` | `ClassElement` | Thành phần cấp class, gồm method, field và class attributes | `ClassBuilder` |
| `MethodTransform` | `MethodElement` | Thành phần của một method, gồm flags, metadata và `CodeModel` nếu có | `MethodBuilder` |
| `CodeTransform` | `CodeElement` | Instruction, pseudo-instruction và attribute trong thân method | `CodeBuilder` |

`MethodTransform` và `CodeTransform` đều là functional interface. Mỗi transform nhận một builder cùng một element; transform quyết định giữ element, thay thế nó bằng element khác, phát ra nhiều element hoặc loại bỏ element đó.

## 2. MethodModel và MethodElement

`MethodModel` mô tả một method trong class file. Có thể lấy các method từ `ClassModel.methods()` hoặc nhận `MethodModel` khi duyệt các phần tử của class.

Một `MethodModel` có thể được đọc qua accessor hoặc duyệt như một `CompoundElement<MethodElement>`. Những thông tin thường dùng gồm:

- `methodName()`: tên method.
- `methodType()`: descriptor của method.
- `methodTypeSymbol()`: descriptor ở dạng `MethodTypeDesc`.
- `flags()`: access flags.
- `code()`: `Optional<CodeModel>`, rỗng đối với method không có thân mã như abstract hoặc native method.
- `attributes()`: các attribute gắn với method.

`MethodElement` là marker interface cho các phần tử bên trong method. Các loại thường gặp gồm `AccessFlags`, `CodeModel`, `ExceptionsAttribute`, `MethodParametersAttribute`, `RuntimeVisibleAnnotationsAttribute`, `RuntimeInvisibleAnnotationsAttribute`, `SignatureAttribute`, `DeprecatedAttribute`, `SyntheticAttribute` và `UnknownAttribute`.

`AccessFlags` xuất hiện đúng một lần khi duyệt một method. `CodeModel` chỉ xuất hiện nếu method có `Code` attribute. Vì vậy, một `MethodTransform` phải chấp nhận rằng không phải method nào cũng có phần thân để xử lý.

## 3. MethodTransform xử lý toàn bộ thành phần của method

`MethodTransform` là transform trên luồng `MethodElement`. Dùng nó khi cần thao tác ở cấp method, ví dụ:

- Giữ, thay thế hoặc loại bỏ một attribute của method.
- Điều chỉnh access flags trong giới hạn builder cho phép.
- Xử lý `CodeModel` thông qua một `CodeTransform`.
- Thực hiện thao tác cuối sau khi đã duyệt hết các phần tử method.

Các factory method hữu ích:

| API | Công dụng |
| --- | --- |
| `MethodTransform.ACCEPT_ALL` | Chuyển tiếp tất cả phần tử của method sang builder |
| `MethodTransform.dropping(predicate)` | Chuyển tiếp các phần tử không khớp predicate; loại bỏ phần tử khớp |
| `MethodTransform.transformingCode(codeTransform)` | Biến đổi `CodeModel` bằng `CodeTransform`, chuyển tiếp các phần tử method khác |
| `MethodTransform.endHandler(consumer)` | Chuyển tiếp phần tử và gọi consumer khi hoàn tất transform method |
| `MethodTransform.ofStateful(supplier)` | Tạo transform có trạng thái riêng cho mỗi lần duyệt |
| `andThen(next)` | Nối transform hiện tại với transform tiếp theo |

### Ví dụ: bỏ metadata tên tham số của một method

`MethodParametersAttribute` lưu thông tin tên và cờ của tham số. Nếu công cụ chỉ muốn loại metadata này khỏi một method, có thể dùng `MethodTransform.dropping(...)`:

```java
import java.lang.classfile.ClassTransform;
import java.lang.classfile.MethodTransform;
import java.lang.classfile.MethodParametersAttribute;

MethodTransform removeParameterNames = MethodTransform.dropping(
        element -> element instanceof MethodParametersAttribute);

ClassTransform transformCreateMethod = ClassTransform.transformingMethods(
        method -> method.methodName().equalsString("create"),
        removeParameterNames);
```

`ClassTransform.transformingMethods(predicate, methodTransform)` áp dụng `MethodTransform` chỉ cho method có tên `create`. Các method khác và các phần tử cấp class khác được chuyển tiếp nguyên trạng.

Việc loại `MethodParametersAttribute` không đổi descriptor của method và không thay đổi cách JVM gọi method. Tuy nhiên, reflection có thể không còn cung cấp tên tham số đã biên dịch cùng class file; `Parameter.isNamePresent()` có thể trả về `false`. Framework phụ thuộc vào tên tham số để binding dữ liệu có thể bị ảnh hưởng. Chỉ loại metadata khi đã hiểu bên tiêu thụ nó.

### Giới hạn của MethodBuilder

`MethodBuilder` hỗ trợ xây dựng thân mã bằng `withCode(...)`, biến đổi thân mã bằng `transformCode(...)` và đặt access flags bằng `withFlags(...)`. Cờ `ACC_STATIC` không thể bị thay đổi sau khi builder đã được tạo vì điều đó có thể làm mất tính nhất quán với dữ liệu đã cung cấp cho builder.

`MethodTransform` xử lý các phần tử của một method hiện hữu; nó không phải công cụ tổng quát để đổi tên method hoặc đổi descriptor của method đó. Những thay đổi như vậy cần tạo lại method ở cấp `ClassBuilder` và đồng bộ các lời gọi, method handle, reflection metadata, generic signature và thành phần liên quan khác.

## 4. CodeModel và CodeElement

`CodeModel` mô tả phần thân của method, tức `Code` attribute. `CodeModel` là một `CompoundElement<CodeElement>` và có thể được truy cập qua `MethodModel.code()`.

`CodeElement` gồm ba nhóm chính:

1. **Instruction:** lệnh bytecode thực thi như load/store, arithmetic, invoke, branch, return, throw và type check.
2. **Pseudo-instruction:** phần tử biểu diễn cấu trúc hoặc vị trí trong code, ví dụ label target, line number, local variable scope và exception handler.
3. **Attribute:** metadata gắn với code như stack map table, type annotation hoặc unknown attribute.

Thứ tự của instruction và một số pseudo-instruction có ý nghĩa. Nếu di chuyển hoặc loại bỏ một phần tử, phải bảo đảm branch target, exception range, local variable scope và stack map vẫn phù hợp với bytecode mới.

## 5. CodeTransform chỉ xử lý thân method

`CodeTransform` là transform trên luồng `CodeElement`. Dùng nó khi muốn sửa instruction hoặc metadata nằm trong `CodeModel`, chẳng hạn:

- Thay một lời gọi method bằng lời gọi khác có cùng hợp đồng tương thích.
- Chèn hoặc loại bỏ một instruction.
- Thay đổi cách xử lý một hằng số hoặc phép toán.
- Điều chỉnh label, branch hoặc một phần metadata code khi cần thiết.

`CodeTransform` không xử lý tên method, descriptor, access flags, annotation cấp method hoặc `ExceptionsAttribute`. Các phần tử đó thuộc phạm vi `MethodTransform`.

Các factory method thường dùng:

| API | Công dụng |
| --- | --- |
| `CodeTransform.ACCEPT_ALL` | Chuyển tiếp tất cả code elements |
| `CodeTransform.endHandler(consumer)` | Gọi consumer khi hoàn tất biến đổi code |
| `CodeTransform.ofStateful(supplier)` | Tạo transform có state riêng cho mỗi lần duyệt |
| `andThen(next)` | Nối nhiều code transform |

`CodeBuilder` cung cấp các factory method theo mnemonic bytecode, ví dụ `aload`, `invokevirtual`, `invokestatic`, `branch`, `return_` và `athrow`. Khi phát instruction mới, cần bảo đảm thứ tự stack operand và kiểu dữ liệu phù hợp với chữ ký lệnh.

## 6. Quy tắc quan trọng: chuyển tiếp element không thay đổi

Khi viết transform tùy chỉnh, nếu không muốn sửa một element thì phải chuyển tiếp element đó sang builder bằng `builder.with(element)`.

```java
CodeTransform keepAll = (builder, element) -> builder.with(element);
```

Nếu transform không thực hiện hành động nào với element, element đó sẽ bị loại khỏi kết quả. Đây là quy tắc quan trọng nhất khi viết transform theo lambda.

Ví dụ một transform chỉ thay `iconst_0` bằng `iconst_1` nhưng vẫn giữ tất cả element khác:

```java
import java.lang.classfile.CodeTransform;
import java.lang.classfile.CodeElement;
import java.lang.classfile.CodeBuilder;
import java.lang.classfile.instruction.ConstantInstruction;
import java.lang.classfile.Opcode;

CodeTransform replaceZeroWithOne = (builder, element) -> {
    if (element instanceof ConstantInstruction constant
            && constant.opcode() == Opcode.ICONST_0) {
        builder.iconst_1();
    } else {
        builder.with(element);
    }
};
```

Transform trên chỉ minh họa quy tắc thay thế một instruction. Trong class file thực tế, chỉ dùng nó nếu việc thay đổi hằng số không làm sai kết quả nghiệp vụ hoặc logic điều khiển. Những element khác như label, exception handler, line number và stack map được chuyển tiếp.

## 7. Kết hợp MethodTransform và CodeTransform

Một trường hợp phổ biến là chỉ biến đổi lời gọi trong thân của một method cụ thể. Có thể kết hợp hai cấp transform:

1. `CodeTransform` nhận diện và thay instruction cần sửa.
2. `MethodTransform.transformingCode(...)` đặt code transform vào phạm vi một method.
3. `ClassTransform.transformingMethods(predicate, ...)` chọn method cần xử lý trong class.

Ví dụ sau chuyển lời gọi static từ `example.Foo` sang `example.Bar`, chỉ trong method `run`:

```java
import java.lang.classfile.ClassTransform;
import java.lang.classfile.CodeTransform;
import java.lang.classfile.MethodTransform;
import java.lang.classfile.Opcode;
import java.lang.classfile.instruction.InvokeInstruction;
import java.lang.constant.ClassDesc;

class RedirectStaticCalls {
    private static final ClassDesc BAR = ClassDesc.of("example.Bar");

    static CodeTransform redirectFooToBar() {
        return (builder, element) -> {
            if (element instanceof InvokeInstruction invoke
                    && invoke.opcode() == Opcode.INVOKESTATIC
                    && invoke.owner().name().equalsString("example/Foo")) {
                builder.invokestatic(
                        BAR,
                        invoke.name().stringValue(),
                        invoke.typeSymbol(),
                        invoke.isInterface());
            } else {
                builder.with(element);
            }
        };
    }

    static ClassTransform transformRunMethod() {
        MethodTransform methodTransform =
                MethodTransform.transformingCode(redirectFooToBar());

        return ClassTransform.transformingMethods(
                method -> method.methodName().equalsString("run"),
                methodTransform);
    }
}
```

Ví dụ giữ nguyên tên method được gọi, method descriptor và thông tin interface/class từ instruction gốc. `example.Bar` phải thực sự cung cấp method static có descriptor tương thích. Nếu chữ ký hoặc kiểu trả về không tương thích, bytecode có thể không vượt qua verifier hoặc lỗi khi liên kết/thực thi.

### Cách viết ngắn hơn khi chỉ biến đổi thân method

Nếu không cần xử lý các thành phần khác của method, có thể dùng trực tiếp overload của `ClassTransform.transformingMethodBodies(...)`:

```java
ClassTransform transformRunBody = ClassTransform.transformingMethodBodies(
        method -> method.methodName().equalsString("run"),
        RedirectStaticCalls.redirectFooToBar());
```

Hai cách có phạm vi thân mã tương đương. Cách qua `MethodTransform` hữu ích khi cùng một transform còn cần xử lý metadata hoặc những phần tử method khác. Cách `transformingMethodBodies` ngắn gọn hơn khi chỉ cần sửa code.

## 8. Biến đổi nhiều method hoặc mọi method

Có thể bỏ predicate để áp dụng transform cho mọi method có `CodeModel`:

```java
ClassTransform transformAllMethodBodies =
        ClassTransform.transformingMethodBodies(
                RedirectStaticCalls.redirectFooToBar());
```

Hoặc dùng `ClassTransform.transformingMethods(methodTransform)` khi cần xử lý toàn bộ element của mọi method.

Nên chọn phạm vi hẹp nhất đáp ứng yêu cầu. Ví dụ, nếu chỉ cần instrument `run`, đừng biến đổi mọi method trong class. Việc giới hạn phạm vi giúp tránh sửa constructor, class initializer, bridge method, synthetic method hoặc method được framework sinh ra ngoài ý muốn.

## 9. Composition bằng andThen

`andThen(...)` ghép transform hiện tại với transform tiếp theo. Các element được transform thứ nhất gửi tới builder sẽ trở thành đầu vào của transform kế tiếp.

Ví dụ, có thể ghép hai phép sửa code:

```java
CodeTransform first = ...;   // Một CodeTransform hợp lệ
CodeTransform second = ...;  // Một CodeTransform hợp lệ

CodeTransform combined = first.andThen(second);
```

Composition cho phép nhiều transform xử lý liên tiếp mà không cần tạo một class file trung gian sau mỗi bước. Cần nhớ rằng transform thứ hai nhìn thấy output elements của transform thứ nhất, không nhất thiết là element ban đầu. Vì vậy, nếu transform đầu tiên đã thay hoặc loại một instruction, transform tiếp theo sẽ nhận trạng thái sau thay đổi đó.

API triển khai `andThen(...)` bằng builder kết hợp. Thông thường không nên tự override phương thức này trong transform do ứng dụng định nghĩa.

## 10. Stateful transform và xử lý đầu/cuối

Một transform có thể cần nhớ thông tin đã gặp trong lúc duyệt, ví dụ đã thấy một annotation hay chưa, hoặc đã xử lý instruction đầu tiên nào. `ofStateful(...)` nhận một `Supplier` tạo transform mới cho mỗi lần duyệt:

```java
CodeTransform stateful = CodeTransform.ofStateful(() -> {
    class State {
        boolean foundCall;
    }

    State state = new State();

    return (builder, element) -> {
        if (element instanceof InvokeInstruction) {
            state.foundCall = true;
        }
        builder.with(element);
    };
});
```

State được tạo mới cho mỗi traversal, tránh dùng chung trạng thái giữa nhiều method hoặc nhiều lần tái sử dụng transform. Nếu tự giữ mutable state trong một transform singleton rồi dùng lại cho nhiều class, kết quả có thể phụ thuộc thứ tự xử lý trước đó.

`atStart(builder)` và `atEnd(builder)` là hook trong vòng đời transform. Chúng chạy trước và sau khi duyệt các member element. Các factory method `endHandler(...)` tạo transform chuyển tiếp các element và thực hiện hành động cuối.

Lưu ý: `endHandler` là thời điểm kết thúc quá trình biến đổi khi đang xây dựng class file, không có nghĩa là mã được chèn vào đó sẽ tự động chạy tại cuối mỗi lần gọi method. Muốn instrument mọi đường return hoặc mọi đường ném exception trong method, phải phân tích control flow và chèn instruction vào đúng các nhánh tương ứng.

## 11. Những ràng buộc khi sửa CodeElement

CodeTransform có quyền thay đổi thứ tự và nội dung code elements, nhưng bytecode phải vẫn tuân thủ cấu trúc JVM:

- **Operand stack:** instruction mới phải nhận đúng số lượng và kiểu operand; các nhánh hợp nhất phải có stack state tương thích.
- **Return type:** opcode return phải phù hợp với descriptor của method.
- **Branch và label:** khi xóa hoặc thay instruction có label target, phải bảo đảm mọi branch vẫn trỏ đến vị trí hợp lệ.
- **Exception handler:** start/end/handler label phải tiếp tục mô tả đúng vùng bảo vệ.
- **Local variable:** slot và phạm vi label phải phù hợp với biến được dùng sau biến đổi.
- **Stack map:** thay đổi control flow có thể yêu cầu tính lại stack map; hierarchy resolver phải nhìn thấy các kiểu liên quan.
- **Debug metadata:** line number và local variable table có thể không còn phản ánh chính xác mã nguồn nếu di chuyển instruction.
- **Custom/unknown attributes:** attribute có tham chiếu offset hoặc label có thể cần mapper phù hợp hoặc phải loại bỏ theo chính sách rõ ràng.

Không nên thay một instruction chỉ dựa trên tên opcode mà bỏ qua descriptor, kiểu operand, owner, invoke kind hoặc cờ interface. Đặc biệt, thay `invokestatic` bằng `invokevirtual` không phải thay đổi tương đương vì nó thay đổi cách JVM lấy receiver và cách xác định method.

## 12. Phạm vi biến đổi và những gì không tự động được cập nhật

Một `CodeTransform` chỉ sửa một `CodeModel`; nó không tự cập nhật những method khác đang gọi method này. Một `MethodTransform` chỉ xử lý một method model; nó không tự tìm mọi class tham chiếu đến method.

Ví dụ:

- Đổi tên method cần cập nhật mọi invocation, method handle, bootstrap argument, reflection string, cấu hình framework và metadata liên quan.
- Đổi descriptor cần cập nhật caller và kiểm tra lại overload resolution, bridge method và generic signature.
- Xóa annotation có thể làm thay đổi hành vi dependency injection, ORM, validation, serialization hoặc proxy framework.
- Sửa code method nhưng bỏ line number hoặc local variable metadata có thể làm debugger và profiler hiển thị thông tin kém chính xác.

Vì vậy, trước khi biến đổi, cần xác định liệu yêu cầu chỉ tác động một method body hay thay đổi hợp đồng công khai của method/class. Nếu thay đổi hợp đồng, phải xây dựng quy trình cập nhật toàn bộ dependency graph và kiểm thử tích hợp.

## 13. Kiểm tra class file sau transform

Sau khi tạo byte mới, nên xác minh class file và kiểm thử trong môi trường runtime mục tiêu:

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.util.List;

static byte[] transformAndVerify(ClassModel model, ClassTransform transform) {
    ClassFile classFile = ClassFile.of();
    byte[] output = classFile.transformClass(model, transform);

    List<VerifyError> errors = classFile.verify(output);
    if (!errors.isEmpty()) {
        throw new IllegalStateException("Bytecode verification failed: " + errors);
    }

    return output;
}
```

`ClassFile.verify(...)` giúp phát hiện lỗi verifier trong class file được tạo. Nó không chứng minh class có thể liên kết với mọi dependency hoặc hành vi nghiệp vụ vẫn đúng. Cần tiếp tục load class bằng class loader mục tiêu, chạy test cho các nhánh đã sửa và kiểm tra framework sử dụng metadata của method.

## 14. Trạng thái theo phiên bản Java

| JDK | JEP | Trạng thái Class-File API |
| --- | --- | --- |
| 22 | [JEP 457](https://openjdk.org/jeps/457) | Preview lần 1 |
| 23 | [JEP 466](https://openjdk.org/jeps/466) | Preview lần 2 |
| 24 | [JEP 484](https://openjdk.org/jeps/484) | Ổn định, đưa vào Java SE |
| 25–27 | — | API ổn định; dùng trực tiếp không cần bật preview |

Java 23 là vòng preview thứ hai của Class-File API. Với JDK 27, dùng package `java.lang.classfile` ổn định trong `java.base`. Không cần `--enable-preview`, không cần `--add-modules` và không dùng các API preview cũ của JDK 22/23.

## Tài liệu tham khảo

- [JEP 466 — Class-File API (Second Preview), JDK 23](https://openjdk.org/jeps/466)
- [JEP 484 — Class-File API, JDK 24](https://openjdk.org/jeps/484)
- [MethodTransform — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/MethodTransform.html)
- [MethodElement — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/MethodElement.html)
- [MethodModel — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/MethodModel.html)
- [MethodBuilder — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/MethodBuilder.html)
- [CodeTransform — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/CodeTransform.html)
- [CodeElement — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/CodeElement.html)
- [CodeModel — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/CodeModel.html)
- [CodeBuilder — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/CodeBuilder.html)
- [ClassTransform — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassTransform.html)
- [ClassFileTransform — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFileTransform.html)
