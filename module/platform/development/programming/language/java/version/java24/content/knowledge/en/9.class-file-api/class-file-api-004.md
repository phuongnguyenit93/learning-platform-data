# Lazy parsing, mô hình bất biến và xử lý class file lỗi

> **Phạm vi: Class-File API của Java 24.** Từ **JDK 24, JEP 484** đưa API đọc, sinh và biến đổi class file trong `java.lang.classfile` thành **tính năng chính thức** của Java SE; không cần `--enable-preview`. Bài giải thích cách **phân tích lười (lazy parsing)**, ý nghĩa của **mô hình bất biến**, và cách **phát hiện, phân loại, xử lý class file hỏng** khi xây dựng công cụ kiểm tra bytecode. Các nguyên tắc vẫn áp dụng trên JDK mới hơn (Javadoc Java 25/26 tiếp tục mô tả lazy inflation và lỗi tại accessor). Tại **29/11/2026**, JDK 24 đã qua vòng cập nhật phổ biến; hãy dùng JDK đang được hỗ trợ để chạy công cụ trong production, ví dụ một bản phân phối **JDK 25 LTS** còn nhận bản vá.

## 1. Class-File API dùng để làm gì?

Tệp `.class` chứa định dạng nhị phân được quy định bởi **Java Virtual Machine Specification (JVMS) — Chapter 4**: phiên bản class file, constant pool, thông tin lớp, fields, methods, attributes, bytecode, stack map frames...

Java 24 cung cấp **Class-File API** để thao tác với định dạng này theo mô hình đã được chuẩn hóa:

- **Đọc và phân tích:** chuyển bytes của class file thành mô hình `ClassModel` để duyệt cấu trúc.
- **Sinh:** xây class file từ các builder tương ứng.
- **Biến đổi:** đọc phần tử gốc, chọn phần giữ lại/thay thế và ghi ra bytes của class mới.
- **Kiểm tra:** dùng `ClassFile.verify(...)` để thu thập lỗi xác minh ở mức class/bytecode.

Các package chính:

| Package | Nội dung |
| --- | --- |
| `java.lang.classfile` | `ClassFile`, `ClassModel`, `MethodModel`, `FieldModel`, `CodeModel`, phần tử, builders và transforms |
| `java.lang.classfile.attribute` | Các dạng attribute của class, method, field, code và quy tắc đọc/ghi |
| `java.lang.classfile.constantpool` | `ClassEntry`, `Utf8Entry` và các entry trong constant pool |
| `java.lang.classfile.instruction` | Mô hình các bytecode instructions và pseudo-instructions |

API được đưa vào Java 22–23 ở trạng thái preview, **hoàn thiện trong Java 24** theo **JEP 484**. Không nên bê nguyên ví dụ của các đợt preview cũ khi Javadoc phiên bản cuối đã thay đổi chữ ký hoặc quy tắc. Hãy tra cứu API của **đúng JDK đích**.

### Phân biệt với nạp/lập trình runtime

`ClassFile.of().parse(bytes)` **phân tích dữ liệu nhị phân**, không tạo một instance của lớp trong class file và **không khởi chạy `main` hay `<clinit>`** của lớp đó. Đây là lựa chọn thích hợp cho công cụ phân tích tĩnh. Nó cũng **không thay thế hoàn toàn** class loading, linkage, xác minh của JVM hay chính sách bảo mật hệ thống.

## 2. Mô hình API: element, model, builder, transform

Khi đọc bytes, API trả về **cây mô hình**:

```mermaid
flowchart TD
    B["class bytes / Path"] --> P["ClassFile.of().parse(...)"]
    P --> C["ClassModel"]
    C --> F["FieldModel"]
    C --> M["MethodModel"]
    C --> A["Attributes / Constant Pool"]
    M --> CM["CodeModel (nếu có)"]
    CM --> I["Bytecode instructions"]
    C -.->|"Elements bất biến"| T["Builders / ClassTransform"]
    T --> NB["class bytes mới"]
```

`ClassModel` là **gốc** của mô hình một class. `fields()` và `methods()` giúp đi trực tiếp đến những phần cần thiết; duyệt `ClassModel` như `Iterable<ClassElement>` phù hợp khi muốn xem một chuỗi phần tử đa dạng. `MethodModel.code()` trả `Optional<CodeModel>` vì method `abstract` hoặc `native` có thể không mang `Code` attribute.

Các cấu trúc **element/model** đại diện cho dữ liệu đã đọc theo giao diện bất biến. Các **builder** cung cấp thao tác viết class mới. **Transform** kết nối mô hình đầu vào với builder đầu ra. Phương pháp này cho phép tái dùng phần tử cũ trong biến đổi mà không cần cập nhật một `ClassModel` đang tồn tại.

| Khái niệm | Công việc | Bản chất |
| --- | --- | --- |
| `ClassFile` | Context parse/build/transform/verify với options | Cửa vào thao tác class file |
| `ClassModel` | Truy cập phiên bản, tên, field, method, attribute | Mô hình dữ liệu bất biến, nội dung được phân tích theo nhu cầu |
| `FieldModel`, `MethodModel` | Đọc tên, descriptor, flags và các attribute | Các phần tử/mô hình con |
| `CodeModel` | Duyệt instructions, exception tables và thành phần code | Có thể được tạo/giải mã muộn |
| `ClassBuilder` và các builder liên quan | Ghi cấu trúc mới | Mô hình xây dựng có trạng thái riêng |
| `ClassTransform` | Lọc/chuyển phần tử khi ghi class mới | Không cần mutate class đã parse |

## 3. Lazy parsing là gì?

**Lazy parsing** (*lazy inflation*) nghĩa là **API trì hoãn việc diễn giải nhiều phần của tệp nhị phân cho đến khi chương trình thực sự yêu cầu**. Chẳng hạn, công cụ chỉ đọc tên lớp và danh sách method có thể không cần diễn giải mọi instruction trong `Code` attribute, mọi annotation hay mọi symbolic descriptor trong constant pool.

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;

ClassModel model = ClassFile.of().parse(bytes);
System.out.println(model.thisClass().asInternalName());
System.out.println(model.methods().size());
```

Các thao tác trên cần metadata cấu trúc; chúng **không yêu cầu duyệt bytecode** của toàn bộ method.

Ngược lại:

```java
model.methods().forEach(method ->
        method.code().ifPresent(code ->
                code.forEach(instruction -> System.out.println(instruction))
        )
);
```

Khi chương trình truy cập `CodeModel` và các instruction, nhiều phần dữ liệu trước đó chưa được phân tích mới được diễn giải. **Không có cam kết** rằng mọi accessor đều có cùng chi phí hoặc rằng implementation bắt buộc dùng một lịch phân tích chính xác; nên benchmark trên bản JDK thực tế.

### Lazy parsing khác gì “đọc tệp từng phần”?

Cần phân biệt rõ:

- **Đọc bytes:** `ClassFile.parse(byte[])` nhận sẵn mảng bytes; `parse(Path)` có thể thực hiện thao tác I/O để lấy dữ liệu từ tệp.
- **Diễn giải bytes:** nhiều cấu trúc, attribute và constant-pool entry được tạo/giải mã **khi cần**, thay vì duyệt toàn bộ ngay trong một bước.
- **Kiểm tra nội dung:** dữ liệu chưa được truy cập có thể **chưa bị phát hiện lỗi**.

Vì vậy, lazy parsing **không** đồng nghĩa stream dữ liệu từ ổ đĩa với bộ nhớ hằng số. Không khẳng định `parse(Path)` sẽ tránh đọc toàn bộ tệp, cũng không coi `parse(bytes)` là “đã đọc hết và hợp lệ”.

### Vì sao lazy có ích?

Trong công cụ phân tích hàng nghìn class files, ta thường chỉ cần tên class, method và một vài attribute. Lazy parsing cho phép giảm công việc không cần thiết. Tuy nhiên, cấu trúc nằm sâu hơn sẽ chỉ được đánh giá khi được yêu cầu; **chi phí CPU và thời điểm lỗi có thể chuyển sang bước duyệt mô hình**.

## 4. Mô hình bất biến: lợi ích và giới hạn

Các **class-file elements** và mô hình đọc được có **giao diện bất biến**: không có thao tác thay `methodName`, xóa field hay cập nhật instruction **ngay trên đối tượng `ClassModel` gốc**. Mô hình này phù hợp với phân tích và biến đổi có kiểm soát:

1. Parse bytes thành `ClassModel`.
2. Duyệt phần tử cần giữ, bỏ hoặc thay.
3. Truyền phần tử đã chọn vào builder/transform.
4. Nhận **mảng bytes class file mới**.
5. Parse và verify đầu ra trước khi đưa vào pipeline tiếp theo.

**Bất biến không có nghĩa tự động thread-safe.** Javadoc Java 24/25/26 ghi rõ mô hình có thể **không an toàn khi truy cập đồng thời** vì việc khởi tạo/làm giàu dữ liệu diễn ra lười. Một mô hình có API read-only vẫn có thể giữ **cache nội bộ** cần được khởi tạo lần đầu.

Quy tắc sử dụng:

- **Ưu tiên sở hữu mỗi `ClassModel` trong một task/thread** trong lúc duyệt dữ liệu lazy.
- Nếu cần xử lý nhiều class file song song, phân bổ **các class file khác nhau cho các task**, mỗi task parse và duyệt mô hình của mình.
- Nếu cần chia sẻ kết quả giữa thread, **chuyển metadata sang DTO/record riêng** đã được đọc và kiểm tra đầy đủ. Record/danh sách bất biến tạo ra để chia sẻ khác với `ClassModel` lười.
- Không tự suy ra rằng “đã gọi `methods()` một lần” là toàn bộ cây mô hình đã warm up. Attribute, constant-pool entry, instruction có thể còn chưa được truy cập.
- Muốn thay đổi class file, **dùng builder/transform**, không tìm cách mutate cache/mô hình.

### Ví dụ snapshot dữ liệu để chia sẻ

```java
record MethodInfo(String name, String descriptor) {}

static java.util.List<MethodInfo> snapshotMethods(
        java.lang.classfile.ClassModel model) {
    return model.methods().stream()
            .map(method -> new MethodInfo(
                    method.methodName().stringValue(),
                    method.methodType().stringValue()))
            .toList();
}
```

`MethodInfo` là record chứa hai `String`, danh sách từ `toList()` là không thể chỉnh sửa. Khi đã hoàn tất thành công trong một thread, kết quả này thích hợp hơn để chia sẻ cho bước xử lý báo cáo. Tuy nhiên, bản thân `snapshotMethods` **có thể ném lỗi** khi truy cập tên hoặc descriptor từ class file hỏng, nên phải nằm trong phạm vi xử lý ngoại lệ.

## 5. Ví dụ hoàn chỉnh: chỉ đọc thông tin class và danh sách method

Tạo file **`ClassFileInspector.java`**:

```java
import java.io.IOException;
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.MethodModel;
import java.nio.file.Path;

public class ClassFileInspector {
    public static void main(String[] args) {
        if (args.length != 1) {
            System.err.println("Usage: java ClassFileInspector <path-to-class>");
            System.exit(2);
        }

        Path input = Path.of(args[0]);
        try {
            ClassFile api = ClassFile.of();
            ClassModel model = api.parse(input);

            // Các lệnh đọc bên dưới CÓ THỂ gây lỗi parse lười.
            System.out.println("Class: " + model.thisClass().asInternalName());
            System.out.println("Version: " + model.majorVersion()
                    + "." + model.minorVersion());
            System.out.println("Fields: " + model.fields().size());

            for (MethodModel method : model.methods()) {
                System.out.printf("Method: %s %s%n",
                        method.methodName().stringValue(),
                        method.methodType().stringValue());
            }
        } catch (IOException e) {
            System.err.println("Không đọc được file: " + input);
            System.err.println(e.getMessage());
            System.exit(3);
        } catch (IllegalArgumentException e) {
            System.err.println("Class file không hợp lệ/không được hỗ trợ: " + input);
            System.err.println(e.getMessage());
            System.exit(4);
        }
    }
}
```

Biên dịch và chạy bằng **JDK 24 hoặc mới hơn** (đổi `--release` theo JDK sử dụng):

```sh
javac --release 24 ClassFileInspector.java
java ClassFileInspector ClassFileInspector.class
```

Dự kiến xuất hiện tên `ClassFileInspector`, phiên bản class và các method như `<init>`, `main`. **Không cần preview** cho `java.lang.classfile` từ Java 24 trở đi.

### Điều gì đáng chú ý trong đoạn mã?

- `ClassFile.of().parse(input)` có thể ném `IOException` khi truy cập tệp, `IllegalArgumentException` khi cấu trúc hoặc phiên bản không hỗ trợ.
- **Toàn bộ quá trình đọc `thisClass()`, `fields()`, `methods()`, `methodName()`, `methodType()` nằm trong `try`**, bởi lỗi dữ liệu có thể chỉ xuất hiện ở các accessor này.
- `methodType().stringValue()` trả về **descriptor** kiểu JVM (ví dụ `([Ljava/lang/String;)V`), không phải biểu diễn Java source. Nếu cần kiểu tượng trưng, có `methodTypeSymbol()`; thao tác chuyển descriptor cũng có thể phát hiện dữ liệu lỗi.
- `majorVersion()` cho biết phiên bản định dạng class file; **major 68 ứng với Java 24**. Không đánh đồng version tệp với phiên bản nhà cung cấp JDK hoặc mức hỗ trợ bảo mật.

Đây là **công cụ liệt kê metadata**, chưa thể kết luận class file hoàn toàn hợp lệ: vì lazy parsing, một `Code` attribute hỏng mà ta không động tới có thể chưa phát hiện.

## 6. Đi sâu vào bytecode: hiểu điểm phát sinh lỗi muộn

Để kiểm tra các lời gọi method trong bytecode, duyệt `CodeModel` và lọc `InvokeInstruction`. Ví dụ tiện ích độc lập (có thể thêm vào `ClassFileInspector`):

```java
import java.lang.classfile.ClassModel;
import java.lang.classfile.CodeModel;
import java.lang.classfile.MethodModel;
import java.lang.classfile.instruction.InvokeInstruction;

static void printInvocations(ClassModel model) {
    for (MethodModel method : model.methods()) {
        method.code().ifPresent((CodeModel code) -> {
            for (var element : code) {
                if (element instanceof InvokeInstruction invoke) {
                    System.out.printf("%s -> %s%n",
                            method.methodName().stringValue(),
                            invoke.owner().asInternalName());
                }
            }
        });
    }
}
```

Đây là **đoạn phương thức và import để đưa vào một lớp**, không phải một file Java tự chạy. `code()` trả `Optional<CodeModel>` và sẽ trống với method không có code body.

Ví dụ một `InvokeInstruction` vẫn có thể được duyệt, nhưng gọi `invoke.owner().asInternalName()` có thể ném `IllegalArgumentException` nếu instruction trỏ vào constant-pool index không hợp lệ. Tương tự, `ClassEntry.asSymbol()` có thể xác thực tên class/descriptor và phát hiện dữ liệu chưa được kiểm tra trước đó.

Vì thế, **đừng bắt lỗi chỉ quanh `parse(...)` rồi coi mọi accessor phía sau luôn an toàn**. Với công cụ xử lý tệp bên ngoài, phạm vi xử lý nên bao trùm toàn bộ thao tác phân tích theo yêu cầu.

### Một cách duyệt chỉ khi cần

```java
for (MethodModel method : model.methods()) {
    if (method.methodName().equalsString("main")) {
        // Chỉ khi tìm được method phù hợp mới đọc sâu code.
        method.code().ifPresent(code -> {
            long invokeCount = code.elementStream()
                    .filter(InvokeInstruction.class::isInstance)
                    .count();
            System.out.println("Số lời gọi trực tiếp: " + invokeCount);
        });
    }
}
```

`Utf8Entry.equalsString("main")` tránh tạo `String` không cần thiết cho các entry không khớp. Để hiểu ý nghĩa của mọi instruction thì vẫn phải diễn giải operand và constant-pool reference liên quan.

## 7. Xử lý class file lỗi: phân biệt 4 nhóm sự cố

| Nhóm | Biểu hiện thường gặp | Đường xử lý |
| --- | --- | --- |
| **I/O** | Tệp không tồn tại, không có quyền, lỗi đọc/ổ đĩa | `IOException` ở `parse(Path)` / `verify(Path)` |
| **Malformed hoặc unsupported format/version** | Header sai, truncated, constant pool index sai, class version chưa được JDK hiểu | `IllegalArgumentException` ở `parse(...)` **hoặc accessor sau đó** |
| **Lỗi xác minh bytecode** | Stack map, operand stack, điều khiển luồng hoặc cấu trúc bytecode không nhất quán | `ClassFile.verify(...)` có thể trả danh sách `VerifyError` |
| **Ràng buộc vượt ngoài cú pháp class file** | Thiếu dependency runtime, class loader/module access, policy triển khai | Kiểm tra tích hợp/loader thực tế; parse và verify không bảo đảm thành công |

Tùy cấu trúc, một vấn đề có thể xuất hiện ở nhiều bước. Không nên áp đặt quy tắc “`parse` thành công thì `verify` chắc chắn trống”, cũng không khẳng định mọi lỗi format đều chỉ xuất hiện trong `verify`.

### Lỗi dữ liệu đến muộn do lazy parsing

Một class file có thể đủ cấu trúc để `parse(bytes)` dựng `ClassModel`. Nhưng phần annotation, code attribute, constant pool hoặc symbolic name chỉ được giải mã khi chương trình thật sự yêu cầu.

Điều đó tạo ra hai nhu cầu triển khai khác nhau:

- **Tool khảo sát metadata:** có thể duyệt các trường cần thiết, trả kết quả một phần **nếu chính sách nghiệp vụ cho phép**, đồng thời đánh dấu phần bị lỗi. Không coi phần chưa đọc là đã được xác minh.
- **Tool kiểm tra đầu vào trước khi biến đổi, phát hành hoặc nạp:** phải đi sâu đúng những phần cần xác thực, gọi `verify` và kiểm thử quy trình tiêu thụ thực tế; **chặn đầu vào khi có lỗi nghiêm trọng**.

Quy tắc đọc file lỗi không nên bị biến thành “bắt mọi exception và bỏ qua”: ngoài `IllegalArgumentException` do malformed class file, chương trình cũng có thể có **bug** riêng. Cần ghi rõ **đường dẫn tệp, bước đọc, loại lỗi và chính sách tiếp tục/thất bại**.

## 8. `ClassFile.verify(...)`: dùng đúng mục đích, không hứa quá mức

API chính thức của Java 24 có các overload:

```java
List<VerifyError> verify(byte[] bytes);
List<VerifyError> verify(ClassModel model);
List<VerifyError> verify(Path path) throws IOException;
```

Dùng `verify` để thu thập các lỗi xác minh mà API phát hiện. Một danh sách rỗng có nghĩa là **không phát hiện verification error theo phạm vi kiểm tra hiện tại**, chứ không chứng minh mã bytecode an toàn trước mọi hình thức tấn công, không thể có lỗi liên kết, hoặc tương thích với mọi runtime.

Một tiện ích kiểm tra class file trước khi chấp nhận vào pipeline:

```java
import java.io.IOException;
import java.lang.VerifyError;
import java.lang.classfile.ClassFile;
import java.nio.file.Path;
import java.util.List;

public class ClassFileVerifier {
    public static void main(String[] args) {
        if (args.length != 1) {
            System.err.println("Usage: java ClassFileVerifier <class-file>");
            System.exit(2);
        }

        Path path = Path.of(args[0]);
        ClassFile api = ClassFile.of();

        try {
            List<VerifyError> problems = api.verify(path);

            if (!problems.isEmpty()) {
                System.err.println("Phát hiện " + problems.size() + " lỗi xác minh:");
                for (VerifyError problem : problems) {
                    System.err.println(" - " + problem.getMessage());
                }
                System.exit(1);
            }

            System.out.println("Không phát hiện lỗi xác minh.");
        } catch (IOException e) {
            System.err.println("Lỗi đọc tệp: " + path + ": " + e.getMessage());
            System.exit(3);
        } catch (IllegalArgumentException e) {
            System.err.println("Class file không hợp lệ hoặc version chưa hỗ trợ: "
                    + path + ": " + e.getMessage());
            System.exit(4);
        }
    }
}
```

**Biên dịch/chạy (JDK 24+):**

```sh
javac --release 24 ClassFileVerifier.java
java ClassFileVerifier ClassFileVerifier.class
```

`VerifyError` ở đây là **`java.lang.VerifyError`**, một subtype của `LinkageError`; phương thức `verify(...)` **trả danh sách** các đối tượng loại này để công cụ có thể báo cáo. Không nhầm cơ chế đó với việc JVM trực tiếp **ném** `VerifyError` khi nạp một class ở runtime.

Thực tế, `verify` có thể cần đọc sâu nhiều phần hơn so với một báo cáo chỉ liệt kê tên class/method, nên có chi phí khác. Trong CI có nhiều class file, cân nhắc **chỉ verify những artifact cần tin cậy cao** hoặc chia tầng quét nhanh/quét đầy đủ.

### Chính sách cho một batch có class lỗi

```text
ClassFile A.class  -- đọc & verify thành công --> ACCEPT
ClassFile B.class  -- lỗi format/verify -------> REJECT, báo file + nguyên nhân
ClassFile C.class  -- lỗi I/O ------------------> RETRY có giới hạn hoặc REPORT
```

Quyết định tiếp tục đọc class file khác hay dừng toàn bộ batch phụ thuộc hợp đồng công cụ; không để một file hỏng bị nuốt im lặng khi sản phẩm cam kết kiểm tra tất cả artifact.

## 9. Trường hợp đặc biệt: attribute hỏng

Các thuộc tính như annotation, signature, metadata nguồn hay debug information được mô hình hóa trong `java.lang.classfile.attribute`. Javadoc xác nhận **nội dung attribute được giải mã khi truy cập**. Một attribute có thể chứa constant-pool entry chưa hợp lệ; vì vậy lỗi có thể xuất hiện khi truy cập thuộc tính hoặc giá trị của nó.

Ví dụ dùng `findAttribute`:

```java
import java.lang.classfile.AttributedElement;
import java.lang.classfile.Attributes;
import java.lang.classfile.attribute.RuntimeVisibleAnnotationsAttribute;

static void printAnnotations(AttributedElement element) {
    element.findAttribute(Attributes.runtimeVisibleAnnotations())
            .map(RuntimeVisibleAnnotationsAttribute::annotations)
            .ifPresent(annotations -> {
                for (var annotation : annotations) {
                    System.out.println(annotation.className().stringValue());
                }
            });
}
```

Đây là snippet để đưa vào một lớp, không phải file tự chạy. Vị trí phát hiện lỗi có thể nằm ngay ở `findAttribute`, `annotations()` hoặc `annotation.className().stringValue()`.

**Chính sách đúng phụ thuộc từng loại attribute.** Theo JVMS, có những annotation attribute lỗi mà JVM được yêu cầu **bỏ qua âm thầm**. Với công cụ kiểm tra tương thích theo JVM, có thể bắt `IllegalArgumentException` ở **phạm vi attribute đó** và đánh dấu/skip theo đúng quy định. Điều này **không có nghĩa được bỏ qua mọi lỗi** ở `Code`, constant pool hoặc metadata cần thiết để chạy.

Một cách tiếp cận thận trọng:

```java
try {
    printAnnotations(method);
} catch (IllegalArgumentException invalidAnnotation) {
    // Chỉ bỏ qua nếu loại attribute và chính sách JVMS cho phép.
    System.err.println("Annotation metadata lỗi: "
            + invalidAnnotation.getMessage());
}
```

Trong bộ phân tích bảo mật, nên lưu cả **mức độ tin cậy của báo cáo**. Chỉ tiêu “class có 0 annotation” không giống “class có annotation lỗi và công cụ không thể đọc được”. Nếu dùng skip hợp lệ theo JVMS, báo cáo phải nêu rõ metadata đã bị bỏ qua.

## 10. Mô hình bất biến và biến đổi không phá dữ liệu gốc

Để thay đổi bytes, tạo class file mới bằng builders/transforms. Ví dụ minh họa loại các method có tên bắt đầu `debug`, theo mẫu chính thức trong Javadoc:

```java
import java.lang.classfile.ClassElement;
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.MethodModel;

// byte[] bytes đã được đọc từ nguồn đáng tin cậy.
ClassFile api = ClassFile.of();
ClassModel source = api.parse(bytes);

byte[] transformed = api.build(source.thisClass().asSymbol(), builder -> {
    for (ClassElement element : source) {
        if (!(element instanceof MethodModel method
                && method.methodName().equalsString("debug"))) {
            builder.with(element);
        }
    }
});
```

Mẫu này giữ các element không bị lọc và sinh **một `byte[]` mới**; `source` không bị sửa trực tiếp. Tuy nhiên đây **không phải** công thức có thể dùng vô điều kiện cho mọi class file production:

- Tên method khác đi có thể ảnh hưởng đến **khả năng liên kết** của code gọi đến method đó; cần xem các reference khác.
- Khi xây class mới, phải xem xét **class version, các attribute, constant pool, stack maps và tính nhất quán** sau biến đổi.
- **Builder không tự kiểm tra mọi bất nhất về mặt ngữ nghĩa** khi nhận element; có thể phát sinh `IllegalArgumentException` ở bước build nếu gặp mâu thuẫn nghiêm trọng.
- Chạy `verify(transformed)` và kiểm thử lại trên JDK sẽ triển khai. Với thay đổi làm ảnh hưởng API công khai, cần kiểm thử cả ứng dụng phụ thuộc.

Ví dụ nhằm giải thích **bất biến ở bước đọc và cách tạo đầu ra mới**. Đối với dự án thực, `ClassFile.transformClass(source, transform)` và các `ClassTransform` chuyên dụng thường cho phép diễn đạt logic thay đổi rõ hơn.

## 11. Chi phí lazy parsing: chọn đúng mức phân tích

| Mục tiêu công cụ | Dữ liệu cần truy cập | Cân nhắc hiệu năng/chính xác |
| --- | --- | --- |
| Tạo danh sách class trong một JAR | Header, tên class, version | Thường không cần duyệt mọi `CodeModel`; phát hiện lỗi chủ yếu ở phần đọc |
| Báo cáo public API | Access flags, tên/descriptor field, method, một số attributes | Đọc có chọn lọc; kiểm tra descriptor khi cần tính chính xác |
| Phát hiện lời gọi tới package nhạy cảm | Duyệt `CodeModel`, `InvokeInstruction`, constant pool | Tốn hơn; cần xử lý operand và tham chiếu lỗi |
| Thống kê annotation | Runtime-visible/invisible annotations tùy chính sách | Giải mã các attribute tương ứng; không bỏ qua silently nếu báo cáo yêu cầu đầy đủ |
| Chặn class file nguy cơ lỗi | Kiểm tra cấu trúc cần thiết và `verify` | Không chỉ dựa vào parse thành công |
| Instrumentation/biến đổi | Elements, builders, transforms, verify và test runtime | Đặc biệt chú ý stack maps, class version và thông tin tương thích |

Một vài gợi ý:

- **Lọc trước khi giải mã sâu:** kiểm tra `method.flags().flagsMask()` rồi `methodName().equalsString("work")` trước khi đọc `methodTypeSymbol()` hoặc `code()`, nếu mục tiêu chỉ là tìm một method cụ thể.
- **Không phân tích mọi code khi chỉ cần metadata:** để lazy parsing tiết kiệm thời gian/CPU đúng cách.
- **Giới hạn tài nguyên với đầu vào không tin cậy:** kích thước class file/JAR, tổng số entry, thời gian chạy, dung lượng heap và số luồng công cụ; lazy parsing không tự thay thế các hạn mức này.
- **Đọc riêng từng class file để chạy song song:** tránh chia cùng `ClassModel` lười giữa các worker.
- **Đo theo dữ liệu thật:** một class file có constant pool/annotations lớn có thể đắt ở accessor khác với một class file đơn giản; không hứa mức tăng tốc cố định.

## 12. Kiểm thử lỗi cần bao phủ những trường hợp nào?

| Ca | Cách tạo đầu vào thử nghiệm | Kết quả mong muốn |
| --- | --- | --- |
| Hợp lệ — metadata | Class vừa biên dịch bằng `javac` | Đọc tên, version, fields/methods đúng |
| Hợp lệ — code sâu | Class có nhiều method/lời gọi | Duyệt `CodeModel` và instruction không phát sinh lỗi |
| File không tồn tại | Path sai | Báo `IOException`, giữ rõ đường dẫn |
| Magic/header sai | Bytes không phải class file | Báo đầu vào không hợp lệ; không tiếp tục như class hợp lệ |
| Truncated class | Cắt bớt bytes của bản sao class | Báo lỗi sớm hoặc muộn tùy cấu trúc; không crash ngoài chính sách |
| Unsupported version | Class file tạo bởi JDK mới hơn JDK phân tích hỗ trợ | Không suy là hỏng nội dung; thông báo version không hỗ trợ và đề nghị dùng JDK mới |
| Constant pool lỗi | Fixture cố tình có index hoặc tag không hợp lệ | Lỗi có thể ở `parse` hoặc accessor; phải được ghi nhận |
| Instruction lỗi | Fixture có reference opcode/operand không hợp lệ | Duyệt sâu hoặc `verify` phát hiện lỗi theo phạm vi API |
| Attribute hỏng | Fixture annotation/signature có payload lỗi | Áp dụng đúng quy tắc JVMS của từng attribute; báo metadata bị bỏ qua nếu có |
| Chia sẻ mô hình giữa thread | Tình huống truy cập lazy từ nhiều thread | Thiết kế phải tránh dựa vào tính thread-safe chưa được API đảm bảo |
| Sau transform | Verify, so sánh metadata và chạy test ứng dụng | Bytes mới hợp lệ và hành vi phụ thuộc không bị phá |

Không nên tạo dữ liệu lỗi bằng cách sửa class đang triển khai thật. Dùng **fixture riêng trong test**, không đưa dữ liệu hỏng vào classpath production. Nếu phát hiện lỗi tại runtime, cần có **vị trí và provenance của artifact** để điều tra.

## 13. Tình trạng tính năng và kế hoạch nâng cấp

| Khả năng | Java 24 | Java 25/26 trở lên | Lưu ý |
| --- | --- | --- | --- |
| `ClassFile.of().parse(...)` và `ClassModel` | **Final (JEP 484)** | Vẫn là API chính thức | Không cần preview |
| Lazy parsing | Được mô tả rõ trong package Javadoc | Javadoc 25/26 tiếp tục mô tả | Lỗi có thể nằm ở accessor |
| Mô hình element bất biến | Là nguyên tắc thiết kế | Tiếp tục áp dụng | Không mặc định thread-safe |
| `ClassFile.verify(...)` | Có API trả lỗi xác minh | Tiếp tục có | Không thay test runtime, linkage/security |
| ClassFile transform/build | Là API chính thức | Tiếp tục có | Kiểm thử output theo class version/JDK đích |
| JDK 24 runtime cho production mới | Đã hết chu kỳ cập nhật thông thường | Nên chuyển sang JDK được bảo trì | Ưu tiên bản LTS có bản vá |

**Khi nâng cấp từ JDK 24**, cách an toàn là: dùng API đã final thay cho ví dụ preview cũ → chọn JDK đang nhận bản vá → biên dịch lại công cụ theo JDK đích → chạy bộ fixture hợp lệ và lỗi → verify các class được biến đổi → kiểm thử classloading/integration ở môi trường đích.

Nếu công cụ đọc **class file mới hơn** JDK của nó, lớp có thể bị từ chối vì **phiên bản không được hỗ trợ**; điều này khác với class file hỏng. `ClassFile.latestMajorVersion()` giúp xem major version tối đa mà API của runtime đang hỗ trợ. JDK 24 dùng **major 68**; hệ thống phân tích bytecode phải cập nhật JDK/toolchain để hiểu định dạng mới nếu đầu vào nâng phiên bản.

## 14. Checklist áp dụng

- [ ] Đã xác nhận **Class-File API là tính năng final từ Java 24**, không bật preview vô ích.
- [ ] Mỗi phần tử đọc từ class file được đối xử như **mô hình bất biến**; mọi sửa đổi đi qua builder/transform.
- [ ] Đã hiểu **lazy parsing**: chỉ đọc gì cần, nhưng mọi accessor có thể phát hiện dữ liệu lỗi.
- [ ] Không mặc định `ClassModel` lazy **an toàn để chia sẻ đa luồng**.
- [ ] Có xử lý `IOException` khi đọc Path và `IllegalArgumentException` quanh **toàn bộ quá trình duyệt**.
- [ ] Phân biệt file **không hỗ trợ version** với file thực sự **malformed**.
- [ ] Quy định rõ khi nào cần đọc sâu/verify và khi nào báo cáo được phép một phần.
- [ ] Chỉ bỏ qua attribute lỗi khi **JVMS và yêu cầu nghiệp vụ cho phép**, có ghi nhận trong báo cáo.
- [ ] Với class đã biến đổi, thực hiện `verify` cùng kiểm thử linkage/runtime trên JDK đích.
- [ ] Chạy công cụ trên bản JDK còn được cập nhật, giới hạn tài nguyên khi nhận đầu vào không tin cậy.

## Nguồn tham khảo chính thức

- [JEP 484 — Class-File API](https://openjdk.org/jeps/484) — API final trong Java 24, cách tiếp cận mô hình/builder/transform.
- [Java SE 24 — Class-File API package](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/package-summary.html) — lazy parsing, mô hình bất biến, cảnh báo thread-safety và ví dụ duyệt.
- [Java SE 24 — `ClassFile`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassFile.html) — `parse(Path)`, `parse(byte[])`, `verify`, `build`, `transformClass`, phiên bản.
- [Java SE 24 — `ClassModel`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassModel.html) — `thisClass`, `fields`, `methods`, `majorVersion`/`minorVersion`.
- [Java SE 24 — `MethodModel`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/MethodModel.html) — `methodName`, `methodType`, `code`.
- [Java SE 24 — Class-File Attributes](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/attribute/package-summary.html) — lazy attributes, `IllegalArgumentException`, một số annotation lỗi phải được bỏ qua theo JVMS.
- [Java SE 24 — Constant Pool](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/constantpool/package-summary.html) — giải mã lười, `equalsString` và xác thực descriptor.
- [Java SE 24 — Bytecode Instructions](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/instruction/package-summary.html) — lazy instruction inflation, lỗi khi đọc operands.
- [Java SE 25 — `ClassFile` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/classfile/ClassFile.html) — xác nhận API còn chính thức và semantics lỗi truy cập muộn.
- [Java SE 26 — Class-File API package](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/classfile/package-summary.html) — kiểm tra quy tắc lazy và immutability trên JDK mới.
- [JVMS §4 — The Class File Format](https://docs.oracle.com/javase/specs/jvms/se25/html/jvms-4.html) — cấu trúc nhị phân và quy tắc class file.
- [Oracle — Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — lựa chọn dòng JDK còn được hỗ trợ khi triển khai.
