# Kiểu mô hình bất biến và cách duyệt phần tử

Class-File API biểu diễn nội dung `.class` bằng các *model* và *element* bất biến. Thay vì sửa trực tiếp một đối tượng đại diện cho class file, chương trình đọc các model, duyệt các element cần thiết, rồi dùng builder/transform để tạo bytes của class file mới nếu cần thay đổi.

Các model có cấu trúc phân cấp: `ClassModel` đại diện cho toàn bộ class; `FieldModel` và `MethodModel` đại diện cho field và method; `CodeModel` đại diện cho phần thân method. Mỗi model có thể được đọc theo hai cách:

- **Truy cập ngẫu nhiên (random access):** gọi accessor như `fields()`, `methods()`, `code()` khi đã biết loại dữ liệu cần lấy.
- **Duyệt phần tử (traversal):** dùng `elementStream()`, `forEach()`, `iterator()` hoặc `elementList()` để xử lý các member element theo cấu trúc của class file.

## Trạng thái API hiện hành

Class-File API được preview trong Java 22 và Java 23, sau đó được hoàn tất bằng JEP 484 trong Java 24:

| Phiên bản | JEP | Trạng thái |
|---|---|---|
| Java 22 | JEP 457 | Preview lần đầu |
| Java 23 | JEP 466 | Preview lần thứ hai |
| Java 24 | JEP 484 | Chính thức, không còn preview |
| Java 25, 26 và 27 | — | API ổn định được kế thừa từ Java 24 |

Trong JDK 27, các kiểu đọc class file nằm trong `java.base`, package `java.lang.classfile` và các package con như `java.lang.classfile.attribute`, `java.lang.classfile.constantpool`, `java.lang.classfile.instruction`. Không cần `--enable-preview` khi dùng các API này trên Java 24 trở lên.

## Model và element là gì?

*Model* mô tả một cấu trúc lớn trong class file, ví dụ class, field, method hoặc code body. *Element* là một thành phần có thể xuất hiện trong quá trình duyệt cấu trúc đó. Một model cũng có thể đồng thời là element của model cấp trên:

- `FieldModel` là model của một field và cũng là `ClassElement` của `ClassModel`.
- `MethodModel` là model của một method và cũng là `ClassElement` của `ClassModel`.
- `CodeModel` là model của thân method và cũng là `MethodElement` của `MethodModel`.
- `Instruction` là `CodeElement` đại diện cho một lệnh bytecode.

Mối quan hệ có thể hình dung như sau:

```text
ClassModel
  |
  +-- ClassElement
  |     +-- AccessFlags
  |     +-- ClassFileVersion
  |     +-- Superclass / Interfaces
  |     +-- FieldModel
  |     |      +-- FieldElement
  |     |      +-- Attribute
  |     |
  |     +-- MethodModel
  |            +-- MethodElement
  |            +-- Attribute
  |            +-- CodeModel (nếu method có Code attribute)
  |                   +-- CodeElement
  |                          +-- Instruction
  |                          +-- PseudoInstruction
  |                          +-- Attribute
  |
  +-- Class-level Attribute
```

Không phải mọi method đều có `CodeModel`. Method `abstract`, `native` hoặc method không có `Code` attribute sẽ không có phần thân bytecode; vì vậy `MethodModel.code()` trả về `Optional<CodeModel>`.

## Vì sao model và element là bất biến?

Các model và element là mô tả bất biến của nội dung class file. Chúng không cung cấp setter để thay tên method, đổi access flag hoặc sửa instruction ngay trên model đã parse. Cách thiết kế này có một số lợi ích:

- Nhiều bước phân tích có thể đọc cùng một mô tả mà không làm thay đổi nội dung gốc.
- Kết quả đọc dễ dự đoán vì accessor không thay đổi cấu trúc model.
- Việc thay đổi class file được thể hiện rõ qua `ClassBuilder`, `MethodBuilder`, `CodeBuilder` hoặc các `ClassTransform`/`MethodTransform`/`CodeTransform`.
- Ranh giới giữa dữ liệu đầu vào và class file được tạo mới rõ ràng hơn.

Ví dụ, đọc tên method chỉ truy vấn model:

```java
String name = method.methodName().stringValue();
```

Không có thao tác `method.setMethodName(...)`. Nếu muốn đổi nội dung class file, hãy tạo class file mới bằng builder hoặc transform. Model cũ tiếp tục đại diện cho nội dung đã parse.

**Bất biến không đồng nghĩa với luôn thread-safe.** Class-File API parse theo nhu cầu (*lazy inflation*): nhiều phần của class file chỉ được giải mã khi accessor hoặc traversal chạm tới. Javadoc lưu ý các model có thể không thread-safe do cơ chế lazy này. Không nên tự động chia sẻ cùng một model cho nhiều thread cùng lúc nếu chưa kiểm soát việc truy cập. Với tác vụ song song, có thể parse riêng theo thread hoặc trích xuất trước các dữ liệu cần thiết thành cấu trúc ứng dụng an toàn để chia sẻ.

## Lazy parsing: dữ liệu chỉ được đọc khi cần

`ClassFile.of().parse(path)` tạo `ClassModel`, nhưng không nhất thiết giải mã mọi attribute, constant pool entry và instruction ngay lập tức. Các thành phần được inflation khi chương trình yêu cầu chúng.

Điều này giúp đọc hiệu quả hơn khi chỉ quan tâm một phần class file. Ví dụ, nếu chỉ cần tên class và danh sách method, chương trình không cần duyệt bytecode của mọi method.

Mặt khác, class file malformed có thể chỉ được phát hiện khi accessor cụ thể được gọi. `parse()` có thể thành công, nhưng một lần đọc `instruction.type()` hoặc attribute sâu hơn vẫn có thể ném `IllegalArgumentException` nếu cấu trúc nhị phân tương ứng không hợp lệ. Vì vậy, xử lý lỗi quanh cả bước parse lẫn bước duyệt/đọc dữ liệu.

## CompoundElement: cổng duyệt chung

`ClassModel`, `FieldModel`, `MethodModel` và `CodeModel` đều là `CompoundElement<E>`. Interface này cung cấp các cách duyệt member element:

| API | Công dụng | Khi nên dùng |
|---|---|---|
| `elementStream()` | Trả về `Stream<E>` chứa member element | Lọc, map, tìm kiếm hoặc kết hợp pipeline Stream |
| `forEach(consumer)` | Gọi consumer cho từng element | Duyệt và xử lý từng element mà không cần pipeline |
| `iterator()` | Trả về `Iterator<E>` | Duyệt tuần tự bằng `while` hoặc vòng lặp |
| `elementList()` | Trả về `List<E>` chứa các element | Khi cần giữ danh sách để truy cập nhiều lần |
| `toDebugString()` | Tạo chuỗi debug mô tả cấu trúc | Quan sát nhanh khi debug, không dùng làm định dạng trao đổi |

`elementList()` cần giữ các element đã duyệt trong một danh sách; nếu chỉ cần lọc hoặc thống kê một lần, `elementStream()` thường gọn hơn. `toDebugString()` chỉ phục vụ debug: Javadoc không cam kết format, cấu trúc hay nội dung chuỗi ổn định giữa các phiên bản.

Một `CompoundElement` cung cấp các member element theo loại tương thích nếu chúng hiện diện. Một số element có quy tắc xuất hiện tối đa một lần hoặc đúng một lần. Khi làm việc với builder/transform, nếu một loại element chỉ được phép có một bản mà nhiều bản được đưa vào, bản xuất hiện sau cùng là bản có hiệu lực; không nên coi các element lặp là các bản thay thế độc lập.

## Cách 1: truy cập ngẫu nhiên khi biết rõ dữ liệu cần đọc

Nếu chỉ cần danh sách field và method, dùng các accessor chuyên biệt của `ClassModel`:

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.FieldModel;
import java.lang.classfile.MethodModel;
import java.nio.file.Path;

public class RandomAccessReader {
    public static void main(String[] args) throws Exception {
        ClassModel model = ClassFile.of().parse(Path.of(args[0]));

        System.out.println("Class: "
                + model.thisClass().name().stringValue());

        for (FieldModel field : model.fields()) {
            System.out.printf("FIELD %s : %s%n",
                    field.fieldName().stringValue(),
                    field.fieldType().stringValue());
        }

        for (MethodModel method : model.methods()) {
            System.out.printf("METHOD %s %s%n",
                    method.methodName().stringValue(),
                    method.methodType().stringValue());
        }
    }
}
```

`fields()` trả danh sách `FieldModel`; `methods()` trả danh sách `MethodModel`. Đây là cách phù hợp cho công cụ thống kê method, kiểm tra field, tìm descriptor hoặc lọc method theo tên.

## Cách 2: duyệt tất cả ClassElement

Khi muốn quan sát không chỉ field và method mà cả access flags, class version, superclass, interfaces và attributes, dùng `ClassModel.elementStream()` hoặc `forEach()`.

```java
import java.lang.classfile.Attribute;
import java.lang.classfile.ClassElement;
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.FieldModel;
import java.lang.classfile.MethodModel;
import java.nio.file.Path;

public class ClassElementWalker {
    public static void main(String[] args) throws Exception {
        ClassModel model = ClassFile.of().parse(Path.of(args[0]));

        model.elementStream().forEach(ClassElementWalker::describe);
    }

    private static void describe(ClassElement element) {
        switch (element) {
            case FieldModel field -> System.out.printf(
                    "FIELD %s : %s%n",
                    field.fieldName().stringValue(),
                    field.fieldType().stringValue());

            case MethodModel method -> System.out.printf(
                    "METHOD %s %s%n",
                    method.methodName().stringValue(),
                    method.methodType().stringValue());

            case Attribute<?> attribute -> System.out.println(
                    "ATTRIBUTE " + attribute.attributeName().stringValue());

            default -> System.out.println(
                    "CLASS ELEMENT " + element.getClass().getSimpleName());
        }
    }
}
```

`ClassElement` là sealed interface mô tả member của `ClassModel`. Các loại có thể gặp gồm `AccessFlags`, `ClassFileVersion`, `Superclass`, `Interfaces`, `FieldModel`, `MethodModel` và các attribute. Nhánh `default` giúp chương trình vẫn xử lý được loại element mới được bổ sung khi định dạng class file hoặc API phát triển.

Pattern matching trong `switch` đã ổn định từ Java 21. Đây là cách gọn để phân loại các subtype đã biết mà không cần chuỗi `instanceof` và ép kiểu thủ công.

## Duyệt sâu từ ClassModel đến MethodModel và CodeModel

Mô hình phân cấp cho phép bắt đầu từ class, lấy từng method, rồi đi sâu vào code body:

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.MethodModel;
import java.lang.classfile.Attribute;
import java.lang.classfile.instruction.Instruction;
import java.lang.classfile.instruction.PseudoInstruction;
import java.nio.file.Path;

public class MethodWalker {
    public static void main(String[] args) throws Exception {
        ClassModel model = ClassFile.of().parse(Path.of(args[0]));

        model.methods().forEach(MethodWalker::inspectMethod);
    }

    private static void inspectMethod(MethodModel method) {
        System.out.println("Method: "
                + method.methodName().stringValue());

        method.code().ifPresentOrElse(
                code -> code.elementStream().forEach(element -> {
                    switch (element) {
                        case Instruction instruction -> System.out.println(
                                "  INSTRUCTION " + instruction.opcode());
                        case PseudoInstruction pseudo -> System.out.println(
                                "  PSEUDO ELEMENT");
                        case Attribute<?> attribute -> System.out.println(
                                "  ATTRIBUTE "
                                        + attribute.attributeName().stringValue());
                        default -> System.out.println("  OTHER CODE ELEMENT");
                    }
                }),
                () -> System.out.println("  <no Code attribute>")
        );
    }
}
```

`MethodModel.code()` trả `Optional<CodeModel>`. Dùng `ifPresent()` hoặc `ifPresentOrElse()` để xử lý trường hợp method không có code. Không giả định mọi method đều có bytecode: abstract method và native method là các ví dụ phổ biến không có `CodeModel`.

`CodeModel` cũng là `CompoundElement<CodeElement>`, vì vậy có thể gọi `elementStream()`, `forEach()`, `iterator()` hoặc `elementList()` để duyệt nội dung code.

## Duyệt CodeElement: Instruction, PseudoInstruction và Attribute

`CodeModel.elementStream()` không chỉ chứa lệnh bytecode thực thi. `CodeElement` có thể thuộc các nhóm:

| Nhóm | Ý nghĩa | Ví dụ |
|---|---|---|
| `Instruction` | Lệnh JVM thực thi trong code array | `LoadInstruction`, `FieldInstruction`, `InvokeInstruction`, `ReturnInstruction` |
| `PseudoInstruction` | Metadata biểu diễn vị trí hoặc thông tin gắn với code | `LabelTarget`, `LineNumber`, `LocalVariable`, `ExceptionCatch` |
| `Attribute<?>` | Attribute được mô hình hóa trong code body | Type annotation hoặc attribute chưa nhận diện |

Nếu chỉ cần opcode thực thi, lọc `Instruction`. Nếu đang xây dựng công cụ phân tích control flow hoặc transform bytecode, cần giữ cả `PseudoInstruction`, vì label và thông tin vị trí có thể cần thiết để xác định đích nhảy hoặc vị trí debug.

```java
import java.lang.classfile.Attribute;
import java.lang.classfile.CodeModel;
import java.lang.classfile.instruction.Instruction;
import java.lang.classfile.instruction.PseudoInstruction;

static void inspectCode(CodeModel code) {
    code.elementStream().forEach(element -> {
        switch (element) {
            case Instruction instruction -> System.out.printf(
                    "INSTRUCTION %s (%d bytes)%n",
                    instruction.opcode(),
                    instruction.sizeInBytes());

            case PseudoInstruction pseudo -> System.out.println(
                    "PSEUDO " + pseudo.getClass().getSimpleName());

            case Attribute<?> attribute -> System.out.println(
                    "CODE ATTRIBUTE "
                            + attribute.attributeName().stringValue());

            default -> System.out.println(
                    "OTHER " + element.getClass().getSimpleName());
        }
    });
}
```

Thứ tự các element trong `CodeModel` có ý nghĩa. Thứ tự `Instruction` phải được giữ vì nó phản ánh thứ tự lệnh trong code array. Một số pseudo-instruction như `LabelTarget` và `LineNumber` cũng có quan hệ thứ tự với instruction. Không sort hoặc xử lý song song các code element theo cách làm mất thứ tự này.

### Lọc một loại instruction cụ thể

Có thể lọc trực tiếp bằng `instanceof`/pattern matching hoặc Stream filter. Ví dụ, tìm các lệnh truy cập field:

```java
import java.lang.classfile.instruction.FieldInstruction;
import java.lang.classfile.instruction.Instruction;

code.elementStream()
        .filter(FieldInstruction.class::isInstance)
        .map(FieldInstruction.class::cast)
        .forEach(fieldAccess -> System.out.printf(
                "%s %s.%s : %s%n",
                fieldAccess.opcode(),
                fieldAccess.owner().name().stringValue(),
                fieldAccess.name().stringValue(),
                fieldAccess.type().stringValue()
        ));
```

`FieldInstruction` cung cấp owner, tên field và descriptor thông qua constant pool reference đã được giải mã. Cách này đáng tin cậy hơn việc đọc comment hoặc số index constant pool từ output disassembler.

Nếu cần gọi method, có thể lọc `InvokeInstruction`; nếu cần tìm lệnh tạo object, lọc `NewObjectInstruction`; nếu cần phân tích nhánh, lọc `BranchInstruction`, `TableSwitchInstruction` và `LookupSwitchInstruction`. Mỗi loại instruction có accessor phù hợp với operand của nó.

## Duyệt attribute bằng accessor chuyên biệt

Model có thể triển khai `AttributedElement`, cung cấp `attributes()`, `findAttribute()` và `findAttributes()`. Dùng accessor chuyên biệt nếu chỉ cần một attribute:

```java
import java.lang.classfile.Attributes;

method.findAttribute(Attributes.exceptions())
        .ifPresent(attribute ->
                attribute.exceptions().forEach(exception ->
                        System.out.println(exception.name().stringValue())
                )
        );
```

Nếu cần tất cả attribute, có thể dùng:

```java
method.attributes().forEach(attribute ->
        System.out.println(attribute.attributeName().stringValue())
);
```

Không phải mọi attribute đều xuất hiện như một member element trong mọi traversal. Ví dụ, `StackMapTableAttribute` được truy cập qua việc đọc attribute tường minh vì nó được xem là dữ liệu suy ra từ code body; `BootstrapMethodsAttribute` được mô hình hóa như một phần constant pool. Khi cần một attribute cụ thể, hãy kiểm tra API của model tương ứng thay vì giả định nó luôn xuất hiện trong `elementStream()`.

## Các phương thức duyệt khác nhau khi nào?

| Cách duyệt | Ví dụ | Ưu điểm | Lưu ý |
|---|---|---|---|
| Random access | `model.methods()` | Đọc đúng loại dữ liệu, dễ hiểu | Không tự duyệt các element khác như class attributes |
| Stream | `model.elementStream()` | Dễ lọc/map/collect và kết hợp pipeline | Tránh làm mất thứ tự nếu duyệt CodeModel |
| forEach | `model.forEach(...)` | Đơn giản khi chỉ cần xử lý từng element | Không thuận tiện khi cần short-circuit hoặc kết quả tổng hợp phức tạp |
| Iterator | `for (var e : model)` hoặc `iterator()` | Duyệt tuần tự theo kiểu Iterable | Cần tự quản lý logic dừng và xử lý |
| List | `model.elementList()` | Có thể truy cập nhiều lần theo index | Tạo danh sách giữ các element đã duyệt, tốn thêm bộ nhớ |

Chọn cách duyệt dựa trên mục tiêu. Nếu biết rõ cần fields, dùng `fields()`. Nếu cần quét mọi element cùng loại trong class, dùng `elementStream()`. Nếu cần đọc bytecode, đi từ `MethodModel.code()` rồi duyệt `CodeModel`.

## Lưu ý về thứ tự và element xuất hiện một lần

Không phải mọi compound model đều có cùng quy tắc thứ tự:

- Với `CodeModel`, thứ tự element có ý nghĩa vì instruction và một số pseudo-instruction gắn với vị trí bytecode.
- Với `ClassModel`, `MethodModel` và `FieldModel`, dùng accessor chuyên biệt để lấy dữ liệu theo nhóm khi mục tiêu chỉ là đọc metadata. Không nên suy luận một thứ tự ngữ nghĩa giữa mọi loại element nếu Javadoc không cam kết.
- Một số element chỉ xuất hiện đúng một lần, ví dụ `AccessFlags` và `ClassFileVersion` trong traversal của `ClassModel`.
- `Superclass` và `Interfaces` có thể vắng mặt hoặc xuất hiện tối đa một lần tùy loại class file.

Các sealed hierarchy cho phép pattern matching theo kiểu cụ thể, nhưng Java Platform có thể bổ sung subtype mới khi class file format phát triển. Nên có nhánh `default` hoặc cách xử lý unknown element để công cụ đọc class file có khả năng thích ứng tốt hơn.

## Debug model mà không phụ thuộc format chuỗi

`toDebugString()` hữu ích khi cần quan sát nhanh model:

```java
System.out.println(model.toDebugString());
```

Chuỗi này dành cho debug. Format, cấu trúc và nội dung chính xác không được đặc tả ổn định và có thể thay đổi ở bất kỳ phiên bản tương lai nào. Không lưu `toDebugString()` làm định dạng dữ liệu, không parse chuỗi này bằng regex để thay thế việc duyệt model có kiểu.

## Immutable model không phải là cách sửa class file

Model là mô tả đầu vào. Khi cần biến đổi class file, hãy dùng builder hoặc transform để tạo nội dung mới:

```text
ClassFile.parse(...)
       |
       v
   ClassModel (immutable)
       |
       +-- đọc accessor / duyệt element
       |
       +-- ClassTransform / ClassBuilder
                    |
                    v
             byte[] class file mới
```

`ClassFile.transformClass(model, transform)` nhận model gốc, duyệt element và chuyển những element được giữ/thay thế vào builder để tạo bytes mới. Cách này giữ rõ ranh giới giữa model đã parse và kết quả transform.

Không tìm cách cast model thành implementation nội bộ, không dùng reflection để sửa field private của implementation, và không giả định `elementList()` là nơi để chỉnh sửa cấu trúc gốc. Các kiểu trong API là sealed interface và implementation do JDK quản lý.

## Các lỗi thường gặp

| Lỗi | Nguyên nhân | Cách xử lý |
|---|---|---|
| Coi model là đối tượng reflection `Class<?>` | `ClassModel` mô tả file nhị phân, không phải class đã load | Dùng accessor của Class-File API để đọc metadata |
| Tìm setter để sửa `MethodModel` | Model/element là immutable | Dùng builder hoặc transform để tạo class file mới |
| Giả định parse đã đọc/kiểm tra toàn bộ class file | Parsing được thực hiện lazy | Bao cả accessor và traversal trong xử lý lỗi |
| Chia sẻ một model lazy cho nhiều thread cùng truy cập | Model có thể không thread-safe do lazy inflation | Tránh concurrent access hoặc parse riêng theo thread |
| Cho rằng `elementStream()` chỉ chứa bytecode instruction | Class/field/method/code traversal có nhiều loại element | Pattern match theo `FieldModel`, `MethodModel`, `Attribute`, `Instruction`, `PseudoInstruction` |
| Chỉ xử lý `Instruction` trong mọi bài toán code analysis | Có thể bỏ mất label, line number hoặc exception metadata | Giữ cả pseudo-instruction khi phân tích cấu trúc code |
| Sort CodeElement trước khi xử lý | Làm thay đổi thứ tự instruction/label | Giữ encounter order của `CodeModel` |
| Dùng `toDebugString()` làm format dữ liệu | Format không được cam kết ổn định | Dùng model accessor và element traversal |
| Viết switch exhaustive không có default | Sealed hierarchy có thể mở rộng ở JDK tương lai | Có nhánh xử lý element chưa biết |

## Biên dịch và chạy trên JDK 27

Class-File API là API chính thức từ Java 24, thuộc `java.base`. Ví dụ dùng `ClassFile`, `ClassModel`, `CompoundElement` và các model/element không cần bật preview hoặc thêm module:

```bash
javac --release 27 ClassElementWalker.java
java ClassElementWalker out/demo/PriceCalculator.class
```

Nếu muốn đọc class file được tạo bởi JDK mới hơn, hãy chạy parser bằng JDK hỗ trợ class file version tương ứng. `ClassFile.parse()` có thể ném `IllegalArgumentException` nếu class file malformed hoặc có version mà runtime hiện tại không hỗ trợ.

## Tài liệu tham khảo

- [JEP 484: Class-File API](https://openjdk.org/jeps/484) — hoàn tất API trong Java 24.
- [Class-File API — Java Virtual Machine APIs, Java SE 27](https://docs.oracle.com/en/java/javase/27/vm/jvm-apis.html) — nguyên tắc model/element bất biến, cấu trúc cây và lazy parsing.
- [java.lang.classfile — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/package-summary.html) — các package và mô hình Class-File API.
- [ClassModel — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassModel.html) — truy cập metadata và traversal của class.
- [CompoundElement — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/CompoundElement.html) — `elementStream()`, `elementList()`, `forEach()`, `iterator()` và quy tắc member element.
- [FieldModel — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/FieldModel.html) — model field và các member element của field.
- [MethodModel — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/MethodModel.html) — model method, `code()` và traversal.
- [CodeModel — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/CodeModel.html) — code elements, thứ tự instruction và pseudo-instruction.
- [java.lang.classfile.instruction — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/instruction/package-summary.html) — instruction, pseudo-instruction và cách đọc instruction theo pattern matching.
- [JEP 466: Class-File API (Second Preview)](https://openjdk.org/jeps/466) — trạng thái preview của API trong Java 23.
