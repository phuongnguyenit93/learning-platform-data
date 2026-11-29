# Bảo toàn hoặc xử lý attribute khi biến đổi lớp

> **Phạm vi và tính cập nhật (29/11/2026).** Class-File API thuộc `java.lang.classfile` đã trở thành **API chính thức trong Java 24** ([JEP 484](https://openjdk.org/jeps/484)) và tiếp tục được hỗ trợ trên JDK 25–27. Bài này dùng ví dụ chạy trên **JDK 25 LTS trở lên**, không cần `--enable-preview`. Java 24 không LTS được nhắc tới như cột mốc chuẩn hóa, không phải lời khuyên chọn JDK 24 làm runtime mới. Nội dung chỉ sử dụng các API còn áp dụng hiện nay: `ClassFile`, `ClassModel`, `ClassTransform`, `Attribute`, `AttributeMapper` và các tùy chọn xử lý attribute.

## 1. Vì sao biến đổi class phải quan tâm tới attribute?

Class file không chỉ gồm tên class, field, method và bytecode. Theo [Java Virtual Machine Specification §4.7](https://docs.oracle.com/javase/specs/jvms/se25/html/jvms-4.html#jvms-4.7), **attribute** là những cấu trúc metadata được gắn ở các vị trí như class, field, method, code hoặc thành phần của record. Một số attribute ảnh hưởng trực tiếp đến hành vi/runtime; số khác phục vụ reflection, generic signatures, debugger, framework, công cụ phân tích và build.

Ví dụ về các nhóm attribute:

| Vị trí / mục đích | Ví dụ thường gặp | Vì sao cần xem xét khi transform? |
|---|---|---|
| Class | `SourceFile`, `NestMembers`, `PermittedSubclasses`, `Record` | Liên quan source mapping, quan hệ lồng nhau, sealed hierarchy, record metadata. |
| Field / method | `Signature`, `RuntimeVisibleAnnotations`, `RuntimeInvisibleAnnotations`, `Deprecated` | Có thể được compiler, reflection, framework, serialization hoặc công cụ kiểm tra API sử dụng. |
| Method body (`Code`) | `StackMapTable`, `LineNumberTable`, `LocalVariableTable` | Liên quan xác minh bytecode, debug info và mapping vị trí lệnh. |
| Constant pool / linkage | `BootstrapMethods` | Liên quan `invokedynamic` và dynamic constants; không thể coi là các byte độc lập với class. |
| Nhà cung cấp công cụ riêng | Attribute tùy biến (`custom` hoặc `unknown`) | Payload có thể tham chiếu constant pool, bytecode offset, hoặc cấu trúc mà Class-File API không biết cách chỉnh sửa. |

**Bài toán:** công cụ instrument bytecode, optimizer, bytecode generator hay công cụ xử lý thư viện cần xác định metadata nào **giữ nguyên**, metadata nào **tái tạo theo cấu trúc mới**, metadata nào **phải bỏ**, và trường hợp nào **cần hiểu định dạng custom** rồi viết lại.

Sau bài học, bạn có thể:

1. Đọc danh sách attribute của class, field và method bằng `ClassModel`, `FieldModel`, `MethodModel`.
2. Viết transform giữ nguyên phần tử mặc định và transform loại một attribute cụ thể, không làm mất metadata ngoài ý muốn.
3. Phân biệt `PASS_ALL_ATTRIBUTES`, `DROP_UNKNOWN_ATTRIBUTES`, `DROP_UNSTABLE_ATTRIBUTES`; hiểu tính ổn định dữ liệu `AttributeStability`.
4. Biết lúc nào phải đăng ký `AttributeMapper` cho custom attribute, thay vì sao chép payload mù quáng.
5. Thiết kế quy trình kiểm thử **round-trip, verifier, metadata và runtime/framework** sau khi biến đổi.

## 2. Đọc attribute qua mô hình Class-File API

Đầu vào của API là byte[] hoặc đường dẫn `.class`; mô hình được tạo từ:

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;

ClassFile cf = ClassFile.of();
ClassModel model = cf.parse(classBytes);
```

Các model tuân theo phân cấp và phần lớn dữ liệu được giải mã **lười** (*lazy parsing*). Có thể dùng:

- `ClassModel.attributes()` để nhận danh sách attribute gắn vào class.
- `FieldModel.attributes()` để xem attribute của từng field.
- `MethodModel.attributes()` để xem attribute của từng method.
- `AttributedElement.findAttribute(Attributes.sourceFile())` để tìm attribute biết trước, khi cần một instance.
- `AttributedElement.findAttributes(mapper)` khi định dạng cho phép nhiều instance cùng tên.
- `Attribute.attributeName().stringValue()` để xem tên attribute.

**Chú ý quan trọng:** không phải mọi attribute đều xuất hiện như một `ClassElement`, `MethodElement` hoặc `CodeElement` độc lập khi duyệt cây. `BootstrapMethods` được xử lý gắn với constant pool; `LineNumberTable`, `LocalVariableTable`, `LocalVariableTypeTable` và `StackMapTable` gắn chặt với cấu trúc code và có thể được biểu diễn qua pseudo-instructions, metadata code hoặc kết quả sinh lại. Muốn bảo toàn thông tin debug, phải kiểm tra thêm các option dành cho debug/line numbers, không chỉ đếm số attribute gắn trực tiếp vào class.

Đối với những attribute có cấu trúc đã biết, package `java.lang.classfile.attribute` cung cấp model, ví dụ `SourceFileAttribute`, `RuntimeVisibleAnnotationsAttribute` và `SignatureAttribute`. Các mapper tương ứng nằm trong `Attributes`; chúng biết đọc và viết lại tham chiếu symbol/constant pool theo cấu trúc của loại attribute đó.

### Ba nhóm cần nhận diện

| Nhóm | Được mô hình hóa như | Cách xử lý thông thường |
|---|---|---|
| **Standard / recognized** | Model cụ thể cùng mapper tích hợp trong `Attributes` | Giữ khi không ảnh hưởng hợp đồng; tái tạo/sửa khi transform làm đổi nội dung tham chiếu. |
| **Custom đã được công cụ hiểu** | Lớp kế thừa `CustomAttribute<T>` với `AttributeMapper<T>` do công cụ đăng ký | Parse có hiểu cấu trúc, chuyển đổi tham chiếu nếu cần, serialize lại theo schema đã biết. |
| **Unknown** | `UnknownAttribute` có `contents()` là `byte[]` payload chưa diễn giải | Có thể giữ nguyên khi chứng minh an toàn hoặc bỏ theo chính sách; **không thể tự điều chỉnh tham chiếu không biết định dạng**. |

Một attribute **unknown** không có nghĩa là không cần thiết. Nó có thể là metadata chuyên dụng của một công cụ build, framework hoặc ngôn ngữ trên JVM. Nếu xóa mà không kiểm tra, một consumer phía sau có thể mất khả năng hoạt động.

## 3. Bảo toàn là hai quyết định khác nhau

Có hai tầng quyết định:

**Tầng 1 — logic biến đổi:** `ClassTransform` nhận từng `ClassElement` và quyết định gửi nó tiếp đến `ClassBuilder`, thay thế nó hoặc không gửi. Ví dụ:

```java
ClassFile cf = ClassFile.of();
ClassModel original = cf.parse(input);

// Chuyển tiếp tất cả phần tử: không chủ đích thay class.
byte[] copy = cf.transformClass(original, ClassTransform.ACCEPT_ALL);
```

`ClassTransform.ACCEPT_ALL` có nghĩa là **transform không tự loại phần tử nào**. Nó tương đương việc một transform khác gọi `builder.with(element)` cho từng phần tử class-level mà nó nhận; không đồng nghĩa output chắc chắn giống hệt input theo từng byte. Class-File API có quyền viết lại cách biểu diễn, constant pool, một số metadata hoặc phần tử liên quan theo hợp đồng và option tương ứng.

**Tầng 2 — chính sách đối với attribute có độ ổn định đáng ngờ:** tạo context bằng `ClassFile.of(AttributesProcessingOption.X)`. Mặc định là **`PASS_ALL_ATTRIBUTES`**, tức **cố giữ tất cả attribute gốc** trong một transform. Tuy nhiên, giữ nguyên metadata chưa chắc giữ được **ý nghĩa** của metadata nếu transform đã đổi số thứ tự interface, vị trí code, cấu trúc type hoặc những tham chiếu mà thư viện không thể theo dõi.

Ví dụ một custom attribute chứa thẳng một chỉ số constant pool dạng số. Khi tạo constant pool mới, các chỉ số có thể thay đổi. Nếu API không biết payload có tham chiếu ấy, việc giữ nguyên byte[] có thể khiến attribute trỏ tới entry sai; verifier bytecode thông thường có thể không phát hiện.

## 4. Ba chính sách `AttributesProcessingOption`

`ClassFile.AttributesProcessingOption` (chú ý **Attributes** ở dạng số nhiều) có ba giá trị tồn tại từ Java 24 và vẫn được tài liệu Java 25/27 mô tả:

| Option | Cơ chế khi **transform** | Khi nào cân nhắc |
|---|---|---|
| `PASS_ALL_ATTRIBUTES` | **Mặc định**: giữ các attribute gốc, kể cả attribute `UNKNOWN` và `UNSTABLE`. | Round-trip ít thay đổi, yêu cầu bảo toàn metadata, có khả năng xác minh ngữ nghĩa sau transform. |
| `DROP_UNKNOWN_ATTRIBUTES` | Bỏ những attribute có `AttributeStability.UNKNOWN`. Attribute `UNSTABLE` đã biết vẫn có thể được giữ. | Công cụ không hiểu unknown payload, có nguy cơ sai sau biến đổi và đã chấp nhận chi phí mất metadata unknown. |
| `DROP_UNSTABLE_ATTRIBUTES` | Bỏ attribute có stability **`UNSTABLE` trở lên**, bao gồm `UNKNOWN`. | Transform thay đổi mạnh cấu trúc không thể theo dõi và chính sách sản phẩm cho phép bỏ metadata này. |

Ví dụ chọn context:

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassTransform;

ClassFile preserve = ClassFile.of(
        ClassFile.AttributesProcessingOption.PASS_ALL_ATTRIBUTES);

ClassFile dropUnknown = ClassFile.of(
        ClassFile.AttributesProcessingOption.DROP_UNKNOWN_ATTRIBUTES);

ClassFile dropUnstable = ClassFile.of(
        ClassFile.AttributesProcessingOption.DROP_UNSTABLE_ATTRIBUTES);

byte[] result = preserve.transformClass(
        preserve.parse(input), ClassTransform.ACCEPT_ALL);
```

Các biến `dropUnknown` và `dropUnstable` ở đoạn trích chỉ minh họa chọn option; để áp dụng chúng cần gọi `transformClass` trên context tương ứng. **Không** hiểu `DROP_UNSTABLE_ATTRIBUTES` là thao tác làm output “an toàn tuyệt đối”: việc bỏ metadata có thể đổi hành vi reflection, annotation processing, framework, debug info hoặc consumer ngoài JVM.

### Năm mức `AttributeMapper.AttributeStability`

Một mapper khai báo mức phụ thuộc của payload vào các phần khác của class file:

| Mức | Payload phụ thuộc vào gì? | Ảnh hưởng khi transform |
|---|---|---|
| `STATELESS` | Chỉ chứa dữ liệu độc lập; không tham chiếu phần khác ngoài tên attribute. | Có thể sao chép payload trực tiếp dù cấu trúc class/constant pool thay đổi (nếu định dạng thật sự độc lập). |
| `CP_REFS` | Có tham chiếu constant pool hoặc `BootstrapMethods`. | Có thể copy trực tiếp khi giữ tương thích chỉ số constant pool; nếu pool đổi phải **giải mã và viết lại chỉ số**. |
| `LABELS` | Có cả tham chiếu vị trí bytecode trong `Code`. | Khi code offsets/labels thay đổi, cần mở model, remap labels và serialize chính xác. |
| `UNSTABLE` | Có tham chiếu cấu trúc mà thư viện không quản lý/không thể tự điều chỉnh đầy đủ. | Ngay cả khi giải mã lại, một số tham chiếu vẫn có thể sai sau transform; phải đánh giá riêng. |
| `UNKNOWN` | Không hiểu định dạng/payload. | Không thể biết chắc có các phụ thuộc nào; có thể giữ/bỏ theo chính sách nhưng **không xác thực được tính đúng của payload**. |

**Stability không phải thứ hạng chất lượng của dữ liệu.** Nó mô tả mức độ có thể sao chép hoặc hiệu chỉnh khi thay đổi class. Chọn stability sai cho custom mapper có thể dẫn tới output sai ngay cả khi phép transform không có ngoại lệ.

## 5. Thực hành hoàn chỉnh: audit và round-trip attribute

Mục tiêu là **đọc một class**, xem attribute ở class/field/method, biến đổi có chọn lọc, rồi **so sánh trước–sau**. Tất cả lệnh dùng `JDK 25 LTS` hoặc JDK mới hơn còn hỗ trợ `--release 25`. Không dùng bytecode framework ngoài JDK.

### 5.1. Tạo class đầu vào

Tạo file **`Sample.java`**:

```java
@Deprecated
public class Sample {
    @Deprecated
    public int count = 7;

    @Deprecated
    public String message() {
        return "count=" + count;
    }
}
```

Biên dịch với debug metadata:

```bash
javac --release 25 -g Sample.java
javap -v -p Sample.class
```

`javap -v` cho biết các attribute như `SourceFile`, `Deprecated`, `RuntimeVisibleAnnotations`, cùng metadata code/debug do compiler tạo. Danh sách thực tế phụ thuộc trình biên dịch, tùy chọn `-g` và cấu trúc source; không nên lấy một danh sách cố định làm hợp đồng cho mọi compiler.

### 5.2. Viết công cụ `AttributeAudit.java`

Chương trình dưới đây có bốn chế độ:

- `keep`: passthrough tất cả class elements, dùng chính sách mặc định `PASS_ALL_ATTRIBUTES`.
- `drop-unknown`: yêu cầu API bỏ unknown attributes trong transform.
- `drop-unstable`: yêu cầu API bỏ unstable lẫn unknown attributes trong transform.
- `drop-source`: **chủ động** bỏ `SourceFileAttribute` ở class-level nhưng giữ các phần tử còn lại; đây là ví dụ có chủ đích để thấy sự khác nhau giữa **filter theo loại attribute** và **option về stability**.

```java
import java.lang.classfile.Attribute;
import java.lang.classfile.AttributedElement;
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.ClassTransform;
import java.lang.classfile.FieldModel;
import java.lang.classfile.MethodModel;
import java.lang.classfile.attribute.SourceFileAttribute;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

public class AttributeAudit {
    static List<String> names(AttributedElement element) {
        return element.attributes().stream()
                .map(Attribute::attributeName)
                .map(name -> name.stringValue())
                .sorted()
                .toList();
    }

    static void describe(String title, ClassModel model) {
        System.out.println(title);
        System.out.println("  class: " + names(model));
        for (FieldModel f : model.fields()) {
            System.out.println("  field " + f.fieldName().stringValue()
                    + ": " + names(f));
        }
        for (MethodModel m : model.methods()) {
            System.out.println("  method " + m.methodName().stringValue()
                    + ": " + names(m));
        }
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 3) {
            throw new IllegalArgumentException(
                    "Usage: AttributeAudit input.class output.class "
                    + "keep|drop-unknown|drop-unstable|drop-source");
        }

        Path input = Path.of(args[0]).toAbsolutePath().normalize();
        Path output = Path.of(args[1]).toAbsolutePath().normalize();
        if (input.equals(output)) {
            throw new IllegalArgumentException("Do not overwrite the input");
        }

        String mode = args[2];
        ClassFile.AttributesProcessingOption option = switch (mode) {
            case "keep", "drop-source" ->
                ClassFile.AttributesProcessingOption.PASS_ALL_ATTRIBUTES;
            case "drop-unknown" ->
                ClassFile.AttributesProcessingOption.DROP_UNKNOWN_ATTRIBUTES;
            case "drop-unstable" ->
                ClassFile.AttributesProcessingOption.DROP_UNSTABLE_ATTRIBUTES;
            default -> throw new IllegalArgumentException(
                    "Unknown mode: " + mode);
        };

        ClassTransform transform = mode.equals("drop-source")
                ? ClassTransform.dropping(
                        e -> e instanceof SourceFileAttribute)
                : ClassTransform.ACCEPT_ALL;

        ClassFile cf = ClassFile.of(option);
        ClassModel before = cf.parse(Files.readAllBytes(input));
        byte[] changed = cf.transformClass(before, transform);
        ClassModel after = cf.parse(changed);

        describe("BEFORE", before);
        describe("AFTER", after);

        var problems = cf.verify(changed);
        if (!problems.isEmpty()) {
            throw new IllegalStateException(
                    "Class verification failed: " + problems);
        }

        Files.createDirectories(output.getParent());
        Files.write(output, changed);
        System.out.println("Wrote " + output);
    }
}
```

**Giải thích code:** `AttributedElement` là abstraction chung cho class/field/method; `attributes()` trả metadata trực tiếp gắn ở entity tương ứng. `ClassTransform.dropping(...)` chỉ loại các phần tử `ClassElement` thỏa predicate. Ở đây `SourceFileAttribute` là một `ClassElement` nên việc bỏ nó không đụng các field/method. Còn `AttributesProcessingOption` áp dụng chính sách giữ/bỏ những attribute có độ ổn định cần cân nhắc trong quá trình transform.

### 5.3. Biên dịch, chạy và so sánh

Trong cùng thư mục chứa hai file `Sample.java` và `AttributeAudit.java`:

**PowerShell (Windows):**

```powershell
javac --release 25 -g Sample.java AttributeAudit.java
java AttributeAudit Sample.class out/keep/Sample.class keep
java AttributeAudit Sample.class out/no-source/Sample.class drop-source
javap -v -p out/keep/Sample.class
javap -v -p out/no-source/Sample.class
```

**Bash (Linux/macOS):**

```bash
javac --release 25 -g Sample.java AttributeAudit.java
java AttributeAudit Sample.class out/keep/Sample.class keep
java AttributeAudit Sample.class out/no-source/Sample.class drop-source
javap -v -p out/keep/Sample.class
javap -v -p out/no-source/Sample.class
```

**Kết quả cần quan sát:**

- Ở chế độ `keep`, báo cáo attribute class/field/method của `BEFORE` và `AFTER` nên tương ứng nhau, dù file output **không bắt buộc giống hệt input theo từng byte**.
- Ở chế độ `drop-source`, attribute `SourceFile` không còn ở phần class-level của bản output; các attribute còn lại của `Sample` không bị transform chủ động loại bỏ.
- Khi chạy `drop-unknown` hay `drop-unstable` trên class `Sample` bình thường do `javac` sinh, **có thể không nhìn thấy khác biệt**: nếu không có attribute `UNKNOWN`/`UNSTABLE` ở vị trí liên quan, không có gì để loại. Muốn chứng minh chính sách này hoạt động phải dùng đầu vào chứa đúng loại attribute.
- `javap -v` giúp kiểm tra biểu diễn class file; kết quả `cf.verify(changed)` không có lỗi là **điều kiện cần**, chưa đủ để kết luận mọi custom metadata có ý nghĩa đúng.

Không thay thế bản gốc đang triển khai ngay sau bước này. Output phải được đóng gói vào bản build thử riêng, kiểm tra hash/log, so sánh hành vi và chỉ phát hành khi có bằng chứng tương thích.

## 6. Khi transform thay đổi cấu trúc: giữ nguyên có thể thành sai

Hãy xét bốn kiểu thay đổi thường gặp:

| Thao tác biến đổi | Attribute cần xem xét | Nguy cơ khi giữ nguyên mù quáng |
|---|---|---|
| Thêm/xóa/sắp xếp lại method, field | `Signature`, annotations, parameter metadata, custom references | Metadata không còn mô tả đúng API hoặc consumer đọc sai đối tượng. |
| Thay instruction hoặc vị trí label | `LineNumberTable`, `LocalVariableTable`, `StackMapTable`, type annotations có target offset | Debug mapping, biến local, xác minh stack maps hoặc target của annotation sai. |
| Đổi constant pool | `SourceFile`, `Signature`, annotations, custom attributes chứa chỉ số CP | Chỉ số nguyên trong payload có thể trỏ sang entry khác nếu không được remap. |
| Đổi interfaces, type parameter, nested relationship | Type annotations, `InnerClasses`, `NestMembers`, `PermittedSubclasses` hoặc metadata tùy biến | Metadata có thể dùng vị trí/số thứ tự mà API không thể tự kiểm chứng. |

**Class-File API không bảo đảm tự sửa mọi tham chiếu trong mọi attribute.** Với những attribute đã biết và chỉ phụ thuộc CP hoặc code labels, API có cơ chế chuyển đổi model và viết lại chỉ số khi cần. Tuy nhiên, một số attribute **UNSTABLE** (ví dụ các trường hợp type annotations tham chiếu cấu trúc thay đổi) có dữ liệu mà thư viện không quản lý đầy đủ. Giữ chúng có thể được yêu cầu để bảo toàn thông tin, nhưng không được đồng nhất “có mặt trong file output” với “metadata còn hợp lệ về ngữ nghĩa”.

### Constant pool: `SHARED_POOL` và `NEW_POOL`

`ClassFile.ConstantPoolSharingOption` mặc định là **`SHARED_POOL`** khi gọi `transformClass`: constant pool mới mở rộng từ pool cũ, giúp giữ ổn định các chỉ số gốc và giảm lượng rewriting. Có thể chọn **`NEW_POOL`** để tạo constant pool mới khi biến đổi, nhưng lúc đó các chỉ số cũ không nhất thiết trùng với chỉ số mới.

```java
ClassFile shared = ClassFile.of(
        ClassFile.ConstantPoolSharingOption.SHARED_POOL);

ClassFile fresh = ClassFile.of(
        ClassFile.ConstantPoolSharingOption.NEW_POOL);

byte[] sharedBytes = shared.transformClass(
        shared.parse(input), ClassTransform.ACCEPT_ALL);
byte[] freshBytes = fresh.transformClass(
        fresh.parse(input), ClassTransform.ACCEPT_ALL);
```

Đoạn trên minh họa **tác động của chính sách constant pool**, không khuyên dùng `NEW_POOL` chỉ để giảm kích thước output. Với recognized attributes có stability `CP_REFS`, API có thể decode/rewrite tham chiếu. Với `UnknownAttribute` chứa các chỉ số ẩn bên trong payload, API **không biết** quy tắc remap; vì thế thay pool có thể làm nội dung unknown trở nên sai. Ngay cả `SHARED_POOL` cũng không chứng minh unknown attribute an toàn nếu code offsets hay cấu trúc khác thay đổi.

### Metadata code không luôn là attribute độc lập

Khi transform code, các thông tin như line numbers hoặc local-variable scopes được mô hình hóa gắn với `CodeModel`/pseudo-instructions. Tài liệu hiện hành có các tùy chọn riêng:

- `ClassFile.DebugElementsOption`: điều khiển cách xử lý phần tử debug, chẳng hạn thông tin biến local.
- `ClassFile.LineNumbersOption`: điều khiển line-number metadata.
- `ClassFile.StackMapsOption`: điều khiển việc tạo stack maps trong những trường hợp yêu cầu.

**Không nên chỉ dùng `ClassModel.attributes().size()` để đánh giá “đã bảo toàn toàn bộ attributes”**, vì nhiều metadata ở lớp con `Code`, hoặc được API xử lý như một phần cấu trúc đặc biệt. Khi đã sửa control flow hoặc bytecode, hãy kiểm thử verifier và debugger trên output, không chỉ so sánh tên attribute.

## 7. Custom attribute: khi nào cần `AttributeMapper`?

Giả sử một công cụ nội bộ gắn attribute tên `AcmePolicy` vào class và payload chứa:

```text
u2 policyNameConstantPoolIndex
u2 methodStartOffset
u1 flags
```

Đây chỉ là **định dạng giả định để minh họa**, không phải attribute của JVM. Payload tham chiếu cả constant pool lẫn vị trí bytecode; nếu giữ nguyên sau khi công cụ sửa code hoặc tạo pool mới, các chỉ số có thể sai. Chính sách khả thi:

1. Nếu bạn **sở hữu định dạng** và phải giữ metadata, hãy định nghĩa lớp con `CustomAttribute<T>` và triển khai `AttributeMapper<T>`.
2. Mapper đặt `name()` để nhận diện attribute, `readAttribute(...)` để giải mã/làm model, `writeAttribute(...)` để viết lại, và `stability()` theo loại phụ thuộc dữ liệu **thực tế**.
3. Đăng ký mapper bằng `ClassFile.AttributeMapperOption.of(Function<Utf8Entry, AttributeMapper<?>>)` cho context dùng khi parse/transform.
4. Khi dựng output, mapper có trách nhiệm chuyển các tham chiếu cần chuyển; nếu không thể bảo đảm tính đúng, **từ chối phép biến đổi hoặc bỏ attribute theo chính sách đã được duyệt**, không báo thành công giả.

Ví dụ **đăng ký mapper đã triển khai sẵn** (đây là phương thức dùng được nếu truyền một mapper đúng hợp đồng; không triển khai định dạng `AcmePolicy` trong bài):

```java
import java.lang.classfile.AttributeMapper;
import java.lang.classfile.ClassFile;

static ClassFile withCustomMapper(AttributeMapper<?> customMapper) {
    return ClassFile.of(
            ClassFile.AttributeMapperOption.of(name ->
                    name.stringValue().equals(customMapper.name())
                            ? customMapper
                            : null),
            ClassFile.AttributesProcessingOption.PASS_ALL_ATTRIBUTES);
}
```

`AttributeMapperOption` được gọi bằng tên attribute dạng `Utf8Entry`. Mapper của người dùng **không ghi đè được** mapper built-in trong `Attributes`. Nếu tên không được nhận diện bởi built-in hay mapper bạn đăng ký, nó được biểu diễn thành `UnknownAttribute`. Đăng ký một mapper mới **không tự chứng minh payload hợp lệ**; schema parse/write và versioning của attribute phải được thiết kế và kiểm thử.

Một mapper cần đáp ứng các hợp đồng quan trọng:

- `name()` phải khớp tên attribute được chọn.
- `readAttribute(AttributedElement, ClassReader, int)` được API gọi trong lúc tạo model; tránh làm quá nhiều việc hoặc truy cập các thuộc tính của chính enclosing element khi chúng chưa sẵn sàng; mô hình nên hỗ trợ *lazy parsing* khi thích hợp.
- `writeAttribute(BufWriter, attr)` phải viết đúng **u2 attribute_name_index, u4 attribute_length và payload**, với độ dài chỉ tính phần payload. `BufWriter` hỗ trợ cập nhật độ dài sau khi viết.
- `allowMultiple()` khai báo liệu cùng entity có được chứa nhiều attribute cùng tên không. Mặc định là `false`; khi builder nhận nhiều instance, attribute cuối có thể thay thế các instance trước.
- `stability()` phải chọn đúng mức `STATELESS`, `CP_REFS`, `LABELS`, `UNSTABLE` hoặc `UNKNOWN`. Đừng trả `STATELESS` chỉ để tránh bị loại nếu payload thực ra chứa chỉ số CP/offset.

### Giữ unknown payload: khi nào được?

`UnknownAttribute.contents()` trả về `byte[]` nguyên thủy không được giải nghĩa. Có thể nhận diện và thống kê unknown attribute tại một entity:

```java
import java.lang.classfile.AttributedElement;
import java.lang.classfile.attribute.UnknownAttribute;

static void warnUnknown(AttributedElement element) {
    for (var attribute : element.attributes()) {
        if (attribute instanceof UnknownAttribute unknown) {
            System.err.println("Unrecognized: "
                    + unknown.attributeName().stringValue()
                    + ", payload bytes=" + unknown.contents().length);
        }
    }
}
```

Đây là **đoạn phương thức phụ**, không phải tệp Java chạy độc lập. Không nên in toàn bộ payload vào log vì attribute có thể chứa dữ liệu công cụ nội bộ hoặc dữ liệu nhạy cảm. Chỉ dựa vào một `byte[]` không thể biết chính xác những tham chiếu cần sửa; phải hiểu **định dạng và producer/consumer** trước khi cho phép giữ qua biến đổi mạnh.

## 8. Quy trình ra quyết định bảo toàn hay loại attribute

Một công cụ transform nên có chính sách rõ theo **mức độ thay đổi cấu trúc** và **hợp đồng metadata**:

| Trường hợp | Đề xuất ban đầu | Điều kiện đi kèm |
|---|---|---|
| Audit/round-trip gần như không thay đổi class | `PASS_ALL_ATTRIBUTES` + `ACCEPT_ALL` | So sánh trước–sau; test với class thật; không giả định binary-identical. |
| Chỉ thay metadata `SourceFile` vì cần ẩn tên file nguồn | `ClassTransform.dropping(e -> e instanceof SourceFileAttribute)` | Quyết định có chủ đích; ghi nhận việc mất thông tin debug source. |
| Thêm tracing vào method body, đổi offset/labels | Transform code với builder và tùy chọn stack maps/debug phù hợp | Kiểm tra bytecode verifier, line mappings, annotations target code; xử lý custom attr theo schema. |
| Đổi constant pool / cấu trúc lớp, xuất hiện unknown payload | Cân nhắc `DROP_UNKNOWN_ATTRIBUTES` hoặc mapper đúng chuẩn | Chỉ drop khi không vi phạm hợp đồng consumer; nếu unknown bắt buộc, cần mapper hoặc dừng transform. |
| Có attribute `UNSTABLE` và đổi interfaces/type parameters | Đánh giá kỹ `DROP_UNSTABLE_ATTRIBUTES` so với tự sửa metadata | Có thể ảnh hưởng type annotations và công cụ đọc metadata; kiểm thử reflection/framework. |
| Chuyển đổi code trên dữ liệu bên ngoài không đáng tin cậy | Xem xét hạn chế tài nguyên, kiểm soát input và lỗi parse | Không tự thực thi class vừa đọc; xác minh output và chạy kiểm thử trong môi trường cách ly. |

**Nguyên tắc thực hành:** chính sách `PASS_ALL_ATTRIBUTES` mặc định ưu tiên bảo toàn, còn hai chính sách drop là **quyết định nghiệp vụ về việc chấp nhận mất metadata**, không phải mẹo “sửa lỗi bằng cách xóa attribute”. Nếu consumer cần metadata, giữ/bỏ không thể quyết định dựa trên việc JVM có load class thành công hay không.

## 9. Kiểm thử đúng: structural validity khác semantic validity

### Ba tầng kiểm tra sau transform

1. **Đối chiếu cấu trúc:** dùng `ClassModel.attributes()`, `fields()`, `methods()`; kiểm tra các attribute được phép giữ, được phép bỏ, dấu hiệu mất metadata. Nếu cần, parse sâu các code models hoặc record components.
2. **Kiểm tra class file:** dùng `ClassFile.verify(bytes)`, `javap -v -p`, rồi thử nạp trên JDK đích. Một verifier báo rỗng **không xác nhận** unknown/custom payload còn đúng ngữ nghĩa.
3. **Kiểm thử hành vi consumer:** chạy unit/integration tests, reflection, serialization, framework proxy/DI, debugging, code coverage hoặc tool downstream thực sự dùng metadata. So sánh trạng thái trước và sau khi instrument.

Ví dụ assertion có chủ đích (có thể đưa vào một công cụ test viết riêng):

```java
ClassFile cf = ClassFile.of(
        ClassFile.AttributesProcessingOption.PASS_ALL_ATTRIBUTES);

ClassModel model = cf.parse(originalBytes);
byte[] transformed = cf.transformClass(
        model, ClassTransform.ACCEPT_ALL);

if (!cf.verify(transformed).isEmpty()) {
    throw new AssertionError("Invalid transformed class");
}

var before = model.findAttribute(Attributes.sourceFile());
var after = cf.parse(transformed).findAttribute(Attributes.sourceFile());
if (before.isPresent() != after.isPresent()) {
    throw new AssertionError("SourceFile presence changed unexpectedly");
}
```

Đây là **trích đoạn kiểm thử**, cần các import tương ứng từ `java.lang.classfile` và biến `originalBytes`. Kiểm tra riêng sự hiện diện của `SourceFile` **chưa đủ** để chứng minh nội dung giống nhau: nên so sánh nội dung attribute có ý nghĩa, số lượng annotation, target/type paths và kết quả của consumer.

### Lỗi hay gặp

| Dấu hiệu / cách làm | Vấn đề | Cách khắc phục |
|---|---|---|
| “`ACCEPT_ALL` bảo đảm file output giống input từng byte.” | Parser/builder có thể viết lại biểu diễn hoặc constant pool; transform bảo toàn các element, không cam kết cùng dãy byte. | So sánh semantic model, test behavior, và dùng diff nhị phân chỉ để chẩn đoán. |
| “`PASS_ALL_ATTRIBUTES` tự sửa được mọi attribute.” | Một số metadata `UNSTABLE` hoặc `UNKNOWN` tham chiếu cấu trúc mà thư viện không biết cách remap. | Xác định stability, dùng mapper chuẩn, test consumer hoặc drop có chủ đích. |
| “`DROP_UNSTABLE_ATTRIBUTES` chỉ xóa unknown.” | Option này còn có thể bỏ metadata `UNSTABLE` đã biết. | Chọn đúng giữa `DROP_UNKNOWN_ATTRIBUTES` và `DROP_UNSTABLE_ATTRIBUTES`. |
| “Unknown attribute chắc chắn thừa.” | Có thể là hợp đồng của plugin, framework hoặc công cụ tạo class. | Kiểm tra producer/consumer và yêu cầu tương thích trước khi bỏ. |
| “`javap` chỉ hiện `SourceFile` nên class không còn attribute nào khác.” | Nhiều attribute nằm trên field/method/code hoặc được API xử lý đặc biệt. | Xem `javap -v -p` đầy đủ và mô hình code khi cần. |
| “Verifier không lỗi tức metadata đã đúng.” | Verifier kiểm tra tính hợp lệ class/bytecode, không hiểu mọi custom payload. | Kiểm thử API reflection, serialization, debug và plugin consumer. |
| “Đổi `NEW_POOL` rồi giữ raw unknown bytes vẫn luôn đúng.” | Chỉ số constant pool nằm trong unknown payload có thể bị hỏng. | Dùng mapper hiểu định dạng, giữ điều kiện ổn định hoặc loại attribute khi được phép. |

## 10. Câu hỏi và bài tập tự kiểm tra

1. Tại sao chuyển tiếp tất cả phần tử qua `ClassTransform.ACCEPT_ALL` vẫn chưa đủ để bảo đảm unknown attribute còn đúng nếu tool thay constant pool?
2. Giải thích sự khác nhau giữa `DROP_UNKNOWN_ATTRIBUTES` và `DROP_UNSTABLE_ATTRIBUTES`. Loại nào có thể bỏ cả metadata đã được JDK nhận diện?
3. Khi sửa offset của bytecode, vì sao attribute có stability `LABELS` cần xử lý khác với `STATELESS`?
4. Từ chương trình `AttributeAudit`, thêm thống kê số lượng `RuntimeVisibleAnnotations` ở class, field và method; xác minh vẫn giữ được sau `keep`.
5. Chạy `drop-source` và dùng `javap -v` so sánh. Thông tin nào biến mất và tác dụng phụ đối với debug source là gì?
6. Thiết kế một custom mapper cho attribute chỉ chứa `u4 buildId` không tham chiếu constant pool hay code offset. Nên chọn stability nào? Vì sao phải viết đúng attribute length?
7. Nếu custom attribute chứa danh sách offset lệnh, bạn có thể để `STATELESS` không? Nếu tool thêm bytecode trước mỗi method, cần biện pháp nào?
8. Lập ma trận kiểm thử cho một tool thêm instrumentation vào phương thức được annotate và dùng framework dependency injection. Vì sao cần cả metadata audit và integration tests?

## 11. Tài liệu chính thức để đối chiếu khi nâng JDK

- [OpenJDK — JEP 484: Class-File API](https://openjdk.org/jeps/484): API trở thành **chính thức trong Java 24**.
- [Oracle — Java SE 25 `java.lang.classfile` package](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/classfile/package-summary.html): hướng dẫn chính thức về đọc, transform, attribute, custom mapper, debug info và các options.
- [Oracle — Java SE 25 `ClassFile`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/classfile/ClassFile.html): `of`, `parse`, `transformClass` và `verify`.
- [Oracle — Java SE 25 `ClassTransform`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/classfile/ClassTransform.html): `ACCEPT_ALL`, `dropping` và các lựa chọn transform.
- [Oracle — Java SE 25 `AttributesProcessingOption`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/classfile/ClassFile.AttributesProcessingOption.html): ba chính sách giữ/bỏ metadata đáng ngờ.
- [Oracle — Java SE 27 `AttributesProcessingOption`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.AttributesProcessingOption.html): đối chiếu API và ngữ nghĩa vẫn còn áp dụng.
- [Oracle — Java SE 25 `AttributeMapper.AttributeStability`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/classfile/AttributeMapper.AttributeStability.html): năm mức phụ thuộc dữ liệu.
- [Oracle — Java SE 25 `AttributeMapper`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/classfile/AttributeMapper.html), [`ClassFile.AttributeMapperOption`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/classfile/ClassFile.AttributeMapperOption.html), [`CustomAttribute`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/classfile/CustomAttribute.html): thiết kế, triển khai và đăng ký mapper.
- [Oracle — Java SE 25 `UnknownAttribute`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/classfile/attribute/UnknownAttribute.html): biểu diễn raw payload của attribute không nhận diện.
- [Oracle — Java SE 25 `ConstantPoolSharingOption`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/classfile/ClassFile.ConstantPoolSharingOption.html): phân biệt `SHARED_POOL` và `NEW_POOL`.
- [Java Virtual Machine Specification 25 — §4.7 Attributes](https://docs.oracle.com/javase/specs/jvms/se25/html/jvms-4.html#jvms-4.7): quy định định dạng và vị trí lưu attribute trong class file.

**Ghi nhớ:** Khi biến đổi bytecode bằng Class-File API, **giữ lại attribute** và **giữ đúng ý nghĩa attribute** là hai mục tiêu khác nhau. `ClassTransform` kiểm soát phần tử nào đi vào class đầu ra; `AttributesProcessingOption` kiểm soát rủi ro từ `UNKNOWN`/`UNSTABLE`; `AttributeMapper` giúp hiểu và viết lại custom metadata. Luôn kiểm tra constant pool, code offsets, thuộc tính gắn với class/field/method/code và hành vi của consumer trước khi phát hành output.
