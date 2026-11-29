# `ClassTransform` và giữ lại phần tử không cần sửa

## Mục tiêu

Sau bài này, bạn có thể:

- Giải thích `ClassTransform` xử lý các phần tử của một class file như thế nào.
- Giữ nguyên phần tử không thuộc phạm vi biến đổi bằng `builder.with(element)`.
- Nhận biết vì sao không thực hiện thao tác nào trong một transform đồng nghĩa với loại bỏ phần tử.
- Chọn helper như `transformingMethods`, `transformingMethodBodies`, `dropping` và `andThen` để giảm mã lặp.
- Viết một phép biến đổi chỉ tác động đến phương thức hoặc instruction được chọn.
- Kiểm tra class file đầu ra và cân nhắc các attribute khi cấu trúc class thay đổi.

## Trạng thái Class-File API trong Java hiện đại

Class-File API nằm trong package `java.lang.classfile`, cung cấp API chuẩn để đọc, tạo và biến đổi file `.class`. API này được giới thiệu dưới dạng preview trong JDK 22 qua JEP 457, preview lần thứ hai trong JDK 23 qua JEP 466 và trở thành API ổn định trong JDK 24 qua JEP 484.

`ClassTransform`, `CodeTransform`, `MethodTransform`, `FieldTransform` và `ClassFile.transformClass(...)` đều thuộc API ổn định từ JDK 24. Trên JDK 24 trở lên, không cần `--enable-preview` hoặc `--add-exports` để sử dụng chúng. Các ví dụ trong bài dùng API Java SE 27 hiện hành.

| Phiên bản | JEP | Trạng thái |
|---|---|---|
| JDK 22 | JEP 457 | Preview lần đầu. |
| JDK 23 | JEP 466 | Preview lần thứ hai. |
| JDK 24 trở đi | JEP 484 | API ổn định trong `java.base`. |

Vì API đã thay đổi trong giai đoạn preview, không sao chép nguyên các ví dụ JDK 22 hoặc 23 mà chưa kiểm tra chữ ký hiện hành. Khi viết mã mới, dùng `java.lang.classfile` của JDK 24+.

## `ClassTransform` làm việc với những phần tử nào?

Một class file gồm nhiều phần tử: access flags, superclass, interfaces, fields, methods và các attributes. Mỗi method lại chứa các phần tử như access flags, descriptor, attributes và `CodeAttribute`; bên trong code có instruction, label, exception handler và thông tin debug.

Class-File API biểu diễn các phần tử đó qua các model như `ClassModel`, `MethodModel` và `CodeModel`. `ClassTransform` nhận từng `ClassElement` cùng một `ClassBuilder`. Transform quyết định phần tử đó sẽ được đưa vào class file mới, thay bằng nội dung khác hay bị loại bỏ.

```mermaid
flowchart TD
    A[ClassModel đầu vào] --> B[ClassTransform]
    B --> C{Phần tử cần sửa?}
    C -->|Không| D[builder.with element]
    C -->|Có| E[Phát phần tử mới vào builder]
    C -->|Cần loại bỏ| F[Không phát phần tử]
    D --> G[ClassBuilder]
    E --> G
    F --> G
    G --> H[Class file mới]
```

Một điểm rất quan trọng của API là **transform tự viết không tự động giữ lại phần tử**. Với mỗi phần tử được chuyển đến `accept(builder, element)`, nếu không muốn thay đổi thì phải gọi `builder.with(element)`. Nếu không có thao tác nào với builder, phần tử đó bị loại khỏi kết quả.

## Quy tắc quan trọng: không sửa thì phải `builder.with(element)`

`ClassTransform` là functional interface. Vì vậy, có thể viết bằng lambda:

```java
ClassTransform keepAll = (builder, element) -> {
    builder.with(element);
};
```

Đây là một transform không làm thay đổi các phần tử. API cũng cung cấp sẵn `ClassTransform.ACCEPT_ALL` cho mục đích này:

```java
ClassTransform keepAll = ClassTransform.ACCEPT_ALL;
```

So sánh hai cách xử lý:

```java
// Giữ nguyên phần tử trong class file mới.
ClassTransform keep = (builder, element) -> builder.with(element);

// Không phát phần tử vào builder: phần tử sẽ bị loại bỏ.
ClassTransform drop = (builder, element) -> {
    // Không gọi builder.with(element) và không tạo phần tử thay thế.
};
```

Đừng nhầm việc không ném exception với việc giữ nguyên dữ liệu. Trong một transform, chỉ các phần tử được gửi vào builder mới xuất hiện trong kết quả. Khi thay một phần tử, transform phải phát phần tử thay thế và chỉ phát một lần nếu muốn thay thế đúng một-một.

## Ví dụ: chỉ loại bỏ một method và giữ nguyên phần còn lại

Giả sử cần loại bỏ method có tên `legacyEntry` khỏi một class. Tất cả fields, attributes, methods khác và các phần tử class còn lại phải được giữ nguyên:

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.ClassTransform;
import java.lang.classfile.MethodModel;

ClassTransform removeLegacyEntry = (builder, element) -> {
    if (element instanceof MethodModel method
            && method.methodName().stringValue().equals("legacyEntry")) {
        return; // Không gửi method này vào builder: loại bỏ nó.
    }

    builder.with(element); // Giữ mọi phần tử khác.
};

ClassFile classFile = ClassFile.of();
ClassModel model = classFile.parse(inputPath);
byte[] output = classFile.transformClass(model, removeLegacyEntry);
```

Đây là ví dụ minh họa phần lõi của transform; `inputPath` là `Path` trỏ đến file `.class` cần xử lý. Điều kiện kiểm tra method name chỉ là tiêu chí lựa chọn. Trước khi loại bỏ một method trong ứng dụng thật, cần xác nhận không còn code, reflection, framework hoặc thư viện nào phụ thuộc vào method đó. Nếu còn caller, class vẫn có thể được ghi ra nhưng ứng dụng có thể gặp `NoSuchMethodError` khi liên kết hoặc chạy.

Điều kiện `return` chỉ bỏ qua đúng phần tử `MethodModel` đang xét. Với mọi phần tử khác, `builder.with(element)` đưa chúng vào class file mới. Nếu bỏ dòng này, các fields, attributes và methods không khớp điều kiện cũng sẽ bị loại bỏ.

## Biến đổi có chọn lọc bằng các helper có sẵn

Trong thực tế, thường chỉ cần thay đổi một phần nhỏ của class file. Các helper của `ClassTransform` đã tự chuyển tiếp phần không nằm trong phạm vi biến đổi đến builder.

| Helper | Phạm vi tác động | Phần được tự động chuyển tiếp |
|---|---|---|
| `transformingFields(FieldTransform)` | Các `FieldModel`. | Các phần tử class khác. |
| `transformingMethods(MethodTransform)` | Các `MethodModel`. | Các phần tử class khác. |
| `transformingMethods(filter, transform)` | Chỉ các method khớp predicate. | Method không khớp và các phần tử class khác. |
| `transformingMethodBodies(CodeTransform)` | Code body của các method có code. | Phần tử class và method không thuộc code body. |
| `transformingMethodBodies(filter, transform)` | Code body của các method khớp predicate. | Method không khớp và các phần tử class khác. |
| `dropping(filter)` | Các phần tử khớp predicate bị loại. | Phần tử không khớp được giữ lại. |

Ví dụ dùng `dropping` để loại bỏ một method có tên `legacyEntry`:

```java
ClassTransform removeLegacyEntry = ClassTransform.dropping(
    element -> element instanceof MethodModel method
        && method.methodName().stringValue().equals("legacyEntry")
);
```

Helper này giữ các phần tử không khớp điều kiện. Khi viết lambda thủ công, phải tự gọi `builder.with(element)` cho nhánh cần giữ; khi dùng helper có sẵn, hành vi chuyển tiếp đã được thực hiện bởi helper.

## Ví dụ thực tế: thay lời gọi static trong một method

Giả sử class `Client` có method `callFoo()` gọi method static trong `com.example.Foo`. Cần chuyển lời gọi đó sang `com.example.Bar`, trong khi giữ nguyên tất cả instruction khác, các method khác và metadata của class.

Đầu tiên, viết một `CodeTransform` xử lý luồng `CodeElement`:

```java
import java.lang.classfile.CodeTransform;
import java.lang.classfile.Opcode;
import java.lang.classfile.instruction.InvokeInstruction;
import java.lang.constant.ClassDesc;

private static final ClassDesc BAR =
    ClassDesc.of("com.example.Bar");

CodeTransform redirectFooCalls = (builder, element) -> {
    if (element instanceof InvokeInstruction call
            && call.opcode() == Opcode.INVOKESTATIC
            && call.owner().name().stringValue().equals("com/example/Foo")) {

        builder.invokestatic(
            BAR,
            call.name().stringValue(),
            call.typeSymbol(),
            call.isInterface()
        );
    } else {
        builder.with(element); // Giữ instruction hoặc code element khác.
    }
};
```

Nhánh thay thế phát một lời gọi `invokestatic` mới với owner là `Bar`, giữ nguyên tên method, method descriptor và thông tin owner là interface hay class. Nhánh còn lại gọi `builder.with(element)`, nên các instruction không khớp, label, exception handler và code element khác tiếp tục được đưa vào code mới.

Tiếp theo, nâng `CodeTransform` thành `ClassTransform` và chỉ áp dụng cho method tên `callFoo`:

```java
import java.lang.classfile.ClassTransform;
import java.lang.classfile.MethodModel;

ClassTransform transformClient =
    ClassTransform.transformingMethodBodies(
        method -> method.methodName().stringValue().equals("callFoo"),
        redirectFooCalls
    );
```

Helper này chỉ mở rộng phép biến đổi xuống code body của method khớp điều kiện. Fields, attributes, method khác và các phần tử class còn lại được tự động chuyển tiếp. Trong chính `CodeTransform`, vẫn phải giữ từng code element không thay đổi bằng `builder.with(element)`.

Để áp dụng lên class file:

```java
import java.io.IOException;
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

static void rewrite(Path input, Path output) throws IOException {
    ClassFile classFile = ClassFile.of();
    ClassModel model = classFile.parse(input);

    byte[] transformed = classFile.transformClass(model, transformClient);
    List<VerifyError> errors = classFile.verify(transformed);

    if (!errors.isEmpty()) {
        throw new IllegalStateException(errors.toString());
    }

    Files.write(output, transformed);
}
```

Trong ứng dụng hoàn chỉnh, đặt các đoạn khai báo import, field `BAR`, `redirectFooCalls` và `transformClient` trong cùng một class tiện ích. `Foo` và `Bar` phải có method static tương ứng với cùng tên và descriptor; nếu không, class có thể không liên kết hoặc chạy đúng dù quá trình biến đổi và ghi file thành công. Cũng cần bảo đảm kiểu owner mới phù hợp với `call.isInterface()`.

## Ghép nhiều transform bằng `andThen`

`andThen` cho phép nối các transform cùng cấp. Output của transform trước được đưa làm input cho transform sau, tránh phải tạo và parse lại một class model trung gian.

```java
ClassTransform transform = firstTransform
    .andThen(secondTransform)
    .andThen(thirdTransform);

byte[] output = classFile.transformClass(model, transform);
```

Thứ tự có ý nghĩa: `secondTransform` nhận các phần tử được phát ra từ `firstTransform`; `thirdTransform` nhận kết quả của transform thứ hai. Khi kết hợp nhiều bước, kiểm tra xem bước trước có vô tình loại bỏ phần tử mà bước sau cần xử lý hay không.

Nếu một transform cần lưu trạng thái trong lúc duyệt các phần tử, có thể dùng `ClassTransform.ofStateful(supplier)`. Supplier được gọi để tạo một transform mới cho mỗi lần biến đổi. Cách này tránh chia sẻ state mutable của một lượt duyệt sang lượt khác khi tái sử dụng transform.

`ClassTransform.endHandler(finisher)` là helper chuyển tiếp các phần tử vào builder và gọi hàm cuối khi hoàn tất. Nó hữu ích khi cần bổ sung hoặc hoàn tất nội dung ở cuối lượt biến đổi mà không phải tự viết nhánh chuyển tiếp cho từng phần tử.

## Giữ lại attributes và hiểu giới hạn của việc bảo toàn

`builder.with(element)` giữ phần tử được chuyển đến builder về mặt mô hình. Điều đó không có nghĩa byte output phải giống byte input. Class-File API có thể tạo lại constant pool, sắp xếp hoặc tái mã hóa cấu trúc và cập nhật các index cần thiết. Vì vậy, hãy so sánh cấu trúc và hành vi cần bảo toàn thay vì dựa vào so sánh byte-for-byte.

Attributes cần được chú ý riêng. Một số attribute phụ thuộc vào constant pool hoặc label mà API có thể cập nhật. Một số attribute khác phụ thuộc vào thông tin mà API không theo dõi đầy đủ, ví dụ index đến interface trong class. `ClassFile.AttributesProcessingOption` điều khiển cách xử lý các attribute như vậy:

| Tùy chọn | Hành vi |
|---|---|
| `PASS_ALL_ATTRIBUTES` | Giữ tất cả attribute gốc nguyên trạng; đây là mặc định. |
| `DROP_UNKNOWN_ATTRIBUTES` | Loại attribute có mức phụ thuộc dữ liệu `UNKNOWN`. |
| `DROP_UNSTABLE_ATTRIBUTES` | Loại attribute có mức phụ thuộc `UNSTABLE` trở lên. |

Ví dụ cấu hình tường minh để giữ attributes:

```java
ClassFile classFile = ClassFile.of(
    ClassFile.AttributesProcessingOption.PASS_ALL_ATTRIBUTES
);
```

`PASS_ALL_ATTRIBUTES` giúp bảo toàn attribute gốc nhưng không chứng minh rằng mọi attribute vẫn đúng về mặt ngữ nghĩa sau một phép biến đổi làm thay đổi dữ liệu mà attribute tham chiếu. Nếu thay đổi cấu trúc như method, interface, code offset hoặc annotation, hãy đánh giá các attribute phụ thuộc vào cấu trúc đó và chọn chính sách phù hợp. Khi cần loại attribute không thể đảm bảo tính đúng, cân nhắc `DROP_UNKNOWN_ATTRIBUTES` hoặc `DROP_UNSTABLE_ATTRIBUTES` và ghi rõ ảnh hưởng trong công cụ biến đổi.

## Kiểm tra class file sau biến đổi

Sau khi transform, nên kiểm tra ít nhất ba lớp vấn đề:

1. **Cấu trúc class file:** gọi `ClassFile.verify(byte[])` để nhận danh sách `VerifyError`; danh sách rỗng nghĩa là API không phát hiện lỗi xác minh trong phạm vi kiểm tra của nó.
2. **Liên kết symbolic reference:** kiểm tra class, method, field và descriptor mới có tồn tại, đúng visibility và đúng loại invocation hay không.
3. **Hành vi runtime:** chạy test hoặc tải class trong môi trường tương ứng để phát hiện lỗi linkage, access, bootstrap hoặc khác biệt hành vi nghiệp vụ.

`verify()` không thay thế kiểm thử runtime. Một method reference có thể đúng định dạng bytecode nhưng trỏ đến method không tồn tại trong class đích; lỗi đó có thể chỉ xuất hiện khi JVM resolve reference.

Để quan sát bytecode trước và sau biến đổi, có thể dùng `javap` đi kèm JDK:

```bash
javap -c -v -p -classpath output com.example.Client
```

`-c` hiển thị bytecode, `-v` hiển thị thông tin chi tiết như constant pool và attributes, còn `-p` hiển thị cả member không public. `javap` là công cụ kiểm tra; nó không thay thế `ClassTransform` khi cần tạo class file mới.

## Lỗi thường gặp

- **Quên `builder.with(element)`:** phần tử không được phát ra sẽ bị loại bỏ. Luôn có nhánh giữ phần tử không cần sửa.
- **Chỉ xử lý instruction mà quên code element khác:** code stream còn có label, exception handler và thông tin debug; giữ các element không khớp bằng `builder.with(element)`.
- **Dùng helper rồi lại tự chuyển tiếp trùng lặp:** `transformingMethodBodies`, `transformingMethods` và `dropping` đã tự chuyển tiếp các phần tử ngoài phạm vi; đọc hợp đồng helper để tránh phát một phần tử hai lần.
- **Thay invocation nhưng làm sai descriptor:** method đích phải tương thích về tên, kiểu tham số, kiểu trả về và loại invocation.
- **Cho rằng transform thành công đồng nghĩa class chạy được:** vẫn cần verify, kiểm tra symbolic reference và test runtime.
- **Mặc định mọi attribute đều an toàn:** `PASS_ALL_ATTRIBUTES` giữ attribute nguyên trạng nhưng không thể tự xác nhận mọi tham chiếu ngữ nghĩa sau khi cấu trúc thay đổi.
- **Dùng API preview của JDK 22/23:** từ JDK 24, dùng API stable trong `java.lang.classfile` và không bật preview flag.

## Kết luận

`ClassTransform` biến đổi class file bằng cách xử lý từng `ClassElement` và phát kết quả vào `ClassBuilder`. Quy tắc cốt lõi là: nếu một phần tử không cần sửa, hãy gọi `builder.with(element)`; nếu không phát phần tử hoặc phần tử thay thế, nó sẽ bị loại khỏi kết quả. Các helper như `transformingMethodBodies`, `transformingMethods` và `dropping` tự chuyển tiếp phần tử nằm ngoài phạm vi. Class-File API đã ổn định từ JDK 24, vì vậy có thể dùng trực tiếp trong dự án hiện đại mà không bật preview. Sau biến đổi, hãy kiểm tra bytecode, attributes, liên kết và hành vi runtime để bảo đảm class file mới vẫn đáp ứng hợp đồng của ứng dụng.

## Tài liệu tham khảo

- [JEP 457: Class-File API (Preview)](https://openjdk.org/jeps/457) — lần preview đầu tiên trong JDK 22.
- [JEP 466: Class-File API (Second Preview)](https://openjdk.org/jeps/466) — lần preview thứ hai trong JDK 23.
- [JEP 484: Class-File API](https://openjdk.org/jeps/484) — hoàn tất API trong JDK 24.
- [Java SE 27 API — `ClassTransform`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassTransform.html) — helper, `ACCEPT_ALL`, `dropping`, `transformingMethodBodies`, `andThen` và `ofStateful`.
- [Java SE 27 API — `ClassFileTransform`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFileTransform.html) — quy tắc `builder.with(element)` và việc không phát phần tử sẽ loại phần tử.
- [Java SE 27 API — `ClassFile`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.html) — parse, transform, verify và các option của Class-File API.
- [Java SE 27 API — `ClassFile.AttributesProcessingOption`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.AttributesProcessingOption.html) — chính sách giữ hoặc loại attributes sau biến đổi.
- [Java SE 27 API — `CodeTransform`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/CodeTransform.html) — biến đổi các `CodeElement` và áp dụng vào method body.
- [Java SE 27 API — `CodeBuilder`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/CodeBuilder.html) — các phương thức phát instruction vào code builder.
