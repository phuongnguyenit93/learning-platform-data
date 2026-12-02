# Cấu trúc class file và các package java.lang.classfile

> **Chương:** Class-File API · **Module:** `JAVA_VERSION_JAVA24` · **Cập nhật:** 29/11/2026.  
> Bài học giải thích định dạng nhị phân `.class` theo JVM Specification, cách bốn package thuộc `java.lang.classfile` ánh xạ định dạng đó thành các model, builder và transform, cùng ví dụ đọc, phân tích và tạo bytecode. Những kỹ thuật được chọn là **API chuẩn từ Java 24**, vẫn áp dụng với JDK hiện hành. Các cơ chế Java 24 khác như AOT, virtual threads và mật mã hậu lượng tử có phạm vi riêng, không phải thành phần của Class-File API.

## 1. Từ JEP 484 đến API chuẩn còn sử dụng được

**JEP 484 — Class-File API** được hoàn thiện thành **API chuẩn** trong **JDK 24** sau hai lần preview. Nó cung cấp một thư viện công khai để **đọc (parse), tạo (generate) và biến đổi (transform) class file** mà không cần dựa vào parser bytecode không được hỗ trợ của JDK.

| Phiên bản Java | Trạng thái Class-File API | Yêu cầu biên dịch và chạy |
| --- | --- | --- |
| Java 22 — JEP 457 | Preview lần đầu | Theo quy định preview của Java 22 |
| Java 23 — JEP 466 | Preview lần hai | Theo quy định preview của Java 23 |
| **Java 24 — JEP 484** | **Final, API chuẩn trong `java.base`** | Dùng trực tiếp; **không** cần `--enable-preview` |
| Java 25 và Java 27 | Tiếp tục cung cấp API chuẩn | Dùng trực tiếp với JDK phù hợp |

Nguồn: [Oracle, những thay đổi quan trọng của JDK 24](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html), [Javadoc Java 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/package-summary.html) và [Javadoc Java 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/package-summary.html).

**Giá trị sử dụng thực tế:** kiểm kê API và phụ thuộc trong tệp `.class`, phân tích mã đã biên dịch, xây công cụ kiểm tra trong CI, tạo lớp động có kiểm soát, biến đổi bytecode cho công cụ instrumentation hoặc xây phần mềm phân tích tĩnh. `javap -v` vẫn hữu ích để xem trực quan, nhưng Class-File API phù hợp hơn nếu chương trình cần **truy vấn và biến đổi có kiểu dữ liệu**.

**Chọn JDK cho công việc mới:** Java 24 là bản **non-LTS** đã qua giai đoạn hỗ trợ thông thường vào cuối 2026. Có thể học cơ chế tại mốc Java 24, nhưng nên phát triển công cụ mới trên nhánh JDK đang được hỗ trợ, ví dụ **JDK 25 LTS**, đồng thời xác nhận phiên bản bytecode đầu vào/đầu ra tương ứng.

## 2. Một file `.class` chứa gì?

Mỗi class file là một chuỗi byte biểu diễn **một class, interface hoặc module descriptor** theo [JVMS `4](https://docs.oracle.com/javase/specs/jvms/se24/html/jvms-4.html). JVM đọc các số nguyên nhiều byte theo thứ tự **big-endian**, và dùng đơn vị `u1`, `u2`, `u4` tương ứng 1, 2, 4 byte **không dấu**.

Cấu trúc ở mức khái quát:

```text
ClassFile {
    u4 magic;                         // 0xCAFEBABE
    u2 minor_version;
    u2 major_version;

    u2 constant_pool_count;
    cp_info constant_pool[constant_pool_count - 1];

    u2 access_flags;
    u2 this_class;
    u2 super_class;

    u2 interfaces_count;
    u2 interfaces[interfaces_count];

    u2 fields_count;
    field_info fields[fields_count];

    u2 methods_count;
    method_info methods[methods_count];

    u2 attributes_count;
    attribute_info attributes[attributes_count];
}
```

**Không xem file `.class` như bản in tuần tự của mã Java.** Compiler có thể sinh các method tổng hợp, bridge method, constructor, metadata và instruction khác với cách trình bày trong source. Ngược lại, lớp `module-info.class` cũng có định dạng class file nhưng đại diện cho **module descriptor**, không có dạng lớp ứng dụng thông thường.

### Ý nghĩa của các trường

| Vị trí | Trường | Mục đích |
| --- | --- | --- |
| 0–3 | `magic` | Bốn byte đầu `CA FE BA BE` xác định định dạng |
| 4–5 | `minor_version` | Phiên bản nhỏ; có thể đánh dấu preview |
| 6–7 | `major_version` | Phiên bản class-file, ví dụ Java 24 là **68** |
| Sau header | `constant_pool` | Bảng ký hiệu và hằng số: tên lớp, tên phương thức, descriptor, literal, dynamic constants |
| Sau constant pool | `access_flags` | Thuộc tính như public, final, interface, abstract, module |
| Kế tiếp | `this_class`, `super_class` | Chỉ mục đến constant pool mô tả chính lớp và superclass |
| Kế tiếp | `interfaces` | Danh sách interface trực tiếp |
| Kế tiếp | `fields` | Thông tin field và attributes của field |
| Kế tiếp | `methods` | Method, descriptor, flags, attributes; có thể gồm bytecode trong `Code` |
| Cuối | `attributes` | Metadata cấp class, ví dụ `SourceFile`, `Record`, `NestMembers`, annotations |

Các trường như `constant_pool_count`, `fields_count` là **số lượng thành phần**, không chỉ ra byte offset tùy ý. Mục nhập constant pool có độ dài khác nhau; riêng `CONSTANT_Long` và `CONSTANT_Double` chiếm **hai chỉ số** constant pool theo đặc tả. Vì vậy, `constant_pool_count - 1` là số *slot* địa chỉ, không đồng nghĩa số object constant pool có thể đếm trực tiếp.

### Header Java 24 và preview

```text
CA FE BA BE 00 00 00 44 ...     => magic đúng, minor 0,     major 68
CA FE BA BE FF FF 00 44 ...     => magic đúng, minor 65535, major 68
```

- **`68.0`** là class-file thông thường của Java 24 (hoặc output target `--release 24`).
- **`68.65535`** là bytecode ràng buộc *preview features của Java 24*. Chỉ **JVM Java 24** được nạp nó khi bật `--enable-preview`; JVM Java 25 trở lên không được nạp ngay cả khi bật preview. Đây là quy tắc **định dạng class-file**, không phải chỉ thị để bật preview khi **sử dụng Class-File API**.
- **`69.0`** là class-file Java 25; JVM Java 24 không hỗ trợ. Phiên bản **70** tương ứng Java 26, **71** tương ứng Java 27.

Các số này có sẵn trong `ClassFile.JAVA_24_VERSION` (68) và `ClassFile.PREVIEW_MINOR_VERSION` (65535). Phân tích được `.class` bằng parser không có nghĩa JVM đích có thể thực thi nó; kiểm tra version, verifier, thư viện và runtime vẫn cần thực hiện riêng.

Nguồn: [JVMS 24 `4.1](https://docs.oracle.com/javase/specs/jvms/se24/html/jvms-4.html#jvms-4.1), [`ClassFile` Java 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassFile.html).

## 3. Bốn package tạo nên Class-File API

Tất cả thuộc **module `java.base`**, là API công khai từ Java 24. Package cha và ba package con có vai trò rõ ràng:

| Package | Các kiểu tiêu biểu | Trách nhiệm |
| --- | --- | --- |
| **`java.lang.classfile`** | `ClassFile`, `ClassModel`, `FieldModel`, `MethodModel`, `CodeModel`, `ClassBuilder`, `CodeBuilder`, `ClassTransform`, `Attributes` | Điểm vào, mô hình class/method, xây dựng và biến đổi |
| **`java.lang.classfile.attribute`** | `SourceFileAttribute`, `CodeAttribute`, `RuntimeVisibleAnnotationsAttribute`, `RecordAttribute`, `ModuleAttribute`, `StackMapTableAttribute` | Mô hình của từng thuộc tính `attribute_info` |
| **`java.lang.classfile.constantpool`** | `ConstantPool`, `ConstantPoolBuilder`, `ClassEntry`, `Utf8Entry`, `MethodRefEntry`, `NameAndTypeEntry`, `InvokeDynamicEntry` | Truy cập và xây dựng các entry của constant pool |
| **`java.lang.classfile.instruction`** | `InvokeInstruction`, `FieldInstruction`, `BranchInstruction`, `ConstantInstruction`, `ReturnInstruction`, `ExceptionCatch` | Trình bày các bytecode instructions và một số pseudo-instructions trong method body |

Ngoài bốn package này, **`java.lang.constant`** (API công khai có sẵn từ Java 12) thường được sử dụng chung qua `ClassDesc`, `MethodTypeDesc`, `MethodHandleDesc` và các descriptor danh nghĩa. Chẳng hạn `ClassDesc.of("demo.Example")` là cách cung cấp tên class có cấu trúc và được xác thực trong lúc xây dựng, thay vì trực tiếp thao tác chuỗi mã hóa ở constant pool.

`java.lang.constant` **không phải package con của `java.lang.classfile`**. Phân biệt điều này để đọc đúng Javadoc và khai báo import.

### Quan hệ giữa định dạng nhị phân và mô hình API

```mermaid
flowchart TD
    A["Bytes của .class theo JVMS `4"] --> B["ClassFile.of().parse(bytes / Path)"]
    B --> C["ClassModel (thông tin class)"]
    C --> D["FieldModel"]
    C --> E["MethodModel"]
    C --> F["Attributes cấp class"]
    C --> G["ConstantPool"]
    E --> H["CodeModel qua Code attribute"]
    E --> I["Attributes cấp method"]
    D --> J["Attributes cấp field"]
    H --> K["CodeElement / Instruction"]
    H --> L["Attributes và pseudo-instruction"]
    G --> M["PoolEntry / ClassEntry / Utf8Entry ..."]
```

Cấu trúc cây cho phép công cụ chỉ đọc một phần cần thiết: muốn lấy tên phương thức thì không phải giải mã mọi bytecode; muốn tìm chỗ gọi phương thức thì đi sâu vào `CodeModel`.

## 4. Điểm vào: `ClassFile`, `ClassModel` và duyệt theo tầng

Từ Java 24 trở đi, bắt đầu với `ClassFile.of()`. Context này cung cấp:

- **`parse(byte[])` và `parse(Path)`** → `ClassModel`.
- **`build(ClassDesc, builderLambda)`** hoặc `buildTo(...)` → tạo class file mới.
- **`transformClass(ClassModel, ClassTransform)`** → tạo bytes sau biến đổi.
- **`verify(ClassModel)`, `verify(byte[])`, `verify(Path)`** → danh sách lỗi xác minh; rỗng khi không phát hiện lỗi.
- **`withOptions(...)`** → điều chỉnh chính sách parse/write/transform khi có nhu cầu.

Một `ClassModel` có thể được truy cập theo hai cách:

**Truy cập chọn lọc** bằng `thisClass()`, `majorVersion()`, `minorVersion()`, `flags()`, `interfaces()`, `fields()`, `methods()`, `attributes()`, `constantPool()`.

**Duyệt các phần tử** qua interface `Iterable<ClassElement>`, ví dụ dùng `for (ClassElement element : model)` rồi phân nhánh `instanceof FieldModel`, `MethodModel`... Tương tự, `MethodModel` là tập các `MethodElement`; `CodeModel` là tập `CodeElement` theo đúng thứ tự bytecode.

### Mô hình bất biến, giải mã lười

Javadoc mô tả `ClassModel` là **mô hình bất biến (immutable)**, nhưng nhiều phần được **parse theo nhu cầu (lazy)**. Điều này có hai hệ quả quan trọng:

1. Đọc tên phương thức thường không buộc API giải mã mọi instruction; phù hợp việc quét nhiều file trong CI.
2. Tệp hỏng có thể khiến **`IllegalArgumentException` xuất hiện lúc gọi accessor**, không nhất thiết ngay khi gọi `parse`. Javadoc cũng cảnh báo **model lazy có thể không thread-safe**; đừng chia sẻ cùng model và truy cập song song không kiểm soát chỉ vì interface bất biến.

Đối với đầu vào không tin cậy, nên giới hạn kích thước tệp, xử lý exception tại đường đọc dữ liệu và phân tích trong môi trường không thực thi code. Parse **không phải `ClassLoader.defineClass`**, không tự chạy `main`, constructor hay static initializer của lớp đang khảo sát.

Nguồn: [package `java.lang.classfile` Java 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/package-summary.html), [`ClassModel`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassModel.html).

## 5. Thực hành: đọc cấu trúc và tìm lệnh gọi từ `.class`

### 5.1. Tạo một lớp đơn giản làm đầu vào

Tạo `DemoTarget.java`:

```java
public class DemoTarget {
    private final int base;

    public DemoTarget(int base) {
        this.base = base;
    }

    public int plus(int value) {
        return Math.addExact(base, value);
    }
}
```

Biên dịch bằng **javac JDK 24 hoặc mới hơn**:

```text
java -version
javac -version
javac --release 24 -d out DemoTarget.java
javap -v out/DemoTarget.class
```

`javap -v` dùng để đối chiếu trực quan: thấy `major version: 68`, `minor version: 0`, constant pool, fields, methods và instructions. Nếu dùng JDK 25+, `--release 24` giới hạn class-file target và API ở mốc Java 24; không đồng nghĩa runtime mặc định của hệ thống là Java 24.

### 5.2. Đọc bằng API chuẩn

Tạo `InspectClassFile.java`:

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.CodeElement;
import java.lang.classfile.FieldModel;
import java.lang.classfile.MethodModel;
import java.lang.classfile.instruction.InvokeInstruction;
import java.nio.file.Path;

public class InspectClassFile {
    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException("Dùng: java InspectClassFile path/to/X.class");
        }

        var api = ClassFile.of();
        ClassModel model = api.parse(Path.of(args[0]));

        System.out.println("Class: " + model.thisClass().asSymbol().displayName());
        System.out.printf("Version: %d.%d%n",
                model.majorVersion(), model.minorVersion());

        if (model.minorVersion() == ClassFile.PREVIEW_MINOR_VERSION) {
            System.out.println("Cảnh báo: class phụ thuộc preview của release này");
        }

        for (FieldModel field : model.fields()) {
            System.out.println("Field: " + field.fieldName().stringValue());
        }

        for (MethodModel method : model.methods()) {
            System.out.printf("Method: %s %s%n",
                    method.methodName().stringValue(),
                    method.methodTypeSymbol().descriptorString());

            method.code().ifPresent(code -> {
                for (CodeElement element : code) {
                    if (element instanceof InvokeInstruction call) {
                        System.out.printf("  invokes: %s.%s%n",
                                call.owner().asSymbol().displayName(),
                                call.name().stringValue());
                    }
                }
            });
        }

        var errors = api.verify(model);
        System.out.println("Verification errors: " + errors.size());
    }
}
```

Chạy:

```text
javac --release 24 InspectClassFile.java
java InspectClassFile out/DemoTarget.class
```

Ví dụ output (thứ tự chi tiết do compiler quyết định):

```text
Class: DemoTarget
Version: 68.0
Field: base
Method: <init> (I)V
  invokes: java.lang.Object.<init>
Method: plus (I)I
  invokes: java.lang.Math.addExact
Verification errors: 0
```

`MethodModel.code()` trả `Optional<CodeModel>` vì phương thức **abstract/native** không có method body `Code`. Lệnh `InvokeInstruction` mô hình hóa các lời gọi thường như `invokestatic`, `invokevirtual` và `invokespecial`; **`invokedynamic` có model riêng**, nên công cụ tìm toàn bộ lời gọi phải xử lý thêm `InvokeDynamicInstruction` và bootstrap metadata tùy mục đích.

Phép quét trên kiểm kê **lệnh gọi có trong bytecode**, không suy ra lệnh nào thực sự chạy tại runtime và cũng chưa bao gồm các loại phụ thuộc như kiểu tham số, annotation hay reflection.

## 6. Constant pool: lưu cấu trúc thay vì tự tính chỉ mục

Constant pool không phải một `Map<String,Object>` tự do. Các entry theo JVMS có **tag và quan hệ tham chiếu**:

| Nhóm entry | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| `Utf8Entry` | `"DemoTarget"`, `"plus"`, `"(I)I"` | Chuỗi tên và descriptor mã hóa trong class file |
| `ClassEntry` | `java/lang/Object` | Mô tả loại tham chiếu trong class file |
| `NameAndTypeEntry` | `plus:(I)I` | Tên và kiểu của field/method |
| `MethodRefEntry`, `FieldRefEntry` | `Math.addExact:(II)I` | Tham chiếu tượng trưng đến thành viên |
| `IntegerEntry`, `StringEntry`... | Hằng literal | Dữ liệu dùng trong code hoặc metadata |
| `MethodHandleEntry`, `MethodTypeEntry`, `InvokeDynamicEntry`, `ConstantDynamicEntry` | Dynamic linking | Hỗ trợ lambda, dynamic call site và dynamic constants |

Ví dụ descriptor phương thức `(II)I` có **hai tham số `int` và kết quả `int`**, còn `(I)V` có một tham số `int` và trả `void`. `Ljava/lang/String;` chỉ reference type `String`; `[I` là mảng `int[]`. Đây là **JVM descriptor**, không phải cú pháp khai báo generic Java; kiểu generic thường được mô tả thêm bởi attribute `Signature`.

Các interface như `ClassEntry`, `MethodRefEntry` có thể trả về **symbolic descriptor**; ví dụ `call.owner().asSymbol()` là `ClassDesc`. Nên ưu tiên truy cập qua model và `ClassDesc`/`MethodTypeDesc`. Khi tạo file mới, builder có khả năng tạo hoặc tái sử dụng entry phù hợp trong `ConstantPoolBuilder`; thường không cần người dùng tự đặt chỉ số constant pool.

### Đọc có chọn lọc để tiết kiệm chi phí

`Utf8Entry.equalsString("work")` có thể so sánh theo tên **mà không cần luôn chuyển entry sang String**. Với công cụ quét rất nhiều class:

```java
// Giả sử method là một MethodModel đã lấy từ ClassModel.
boolean isStaticWork =
        (method.flags().flagsMask() & ClassFile.ACC_STATIC) != 0
        && method.methodName().equalsString("work");
```

Ưu tiên kiểm tra access flags trước, rồi kiểm tra tên, sau đó mới đọc sâu hơn. Tuy vậy, **constant pool malformed có thể phát sinh exception khi được truy cập lazy**, vì thế cần xử lý dữ liệu lỗi theo chính sách kiểm tra của công cụ.

Nguồn: [package `java.lang.classfile.constantpool`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/constantpool/package-summary.html), [JVMS `4.4](https://docs.oracle.com/javase/specs/jvms/se24/html/jvms-4.html#jvms-4.4).

## 7. Attributes: nơi lưu annotations, records, modules và metadata

Bên cạnh các trường cấu trúc, `attribute_info` bổ sung thông tin ở cấp **class**, **field**, **method**, **Code** và một số thành phần lồng bên trong. Các ví dụ quan trọng hiện nay:

| Attribute | Vị trí / ý nghĩa | Kiểu API |
| --- | --- | --- |
| `Code` | Body bytecode của method không abstract/native | `CodeAttribute`; duyệt dưới dạng `CodeModel` |
| `SourceFile` | Tên tệp source khi compiler có cung cấp | `SourceFileAttribute` |
| `RuntimeVisibleAnnotations` | Annotation có thể đọc được ở runtime | `RuntimeVisibleAnnotationsAttribute` |
| `Signature` | Chữ ký generic bổ sung bên cạnh JVM descriptor | `SignatureAttribute` |
| `Record` | Thành phần record | `RecordAttribute` |
| `PermittedSubclasses` | Lớp con được phép của sealed class | `PermittedSubclassesAttribute` |
| `Module` | Metadata module trong `module-info.class` | `ModuleAttribute` |
| `StackMapTable` | Thông tin frame hỗ trợ xác minh bytecode | `StackMapTableAttribute` |

Đọc một attribute cụ thể qua `AttributedElement.findAttribute(...)` cùng mapper từ `Attributes`:

```java
import java.lang.classfile.Attributes;
import java.lang.classfile.ClassFile;
import java.lang.classfile.attribute.SourceFileAttribute;
import java.nio.file.Path;

public class ReadSourceFile {
    public static void main(String[] args) throws Exception {
        var model = ClassFile.of().parse(Path.of(args[0]));
        model.findAttribute(Attributes.sourceFile())
                .map(SourceFileAttribute::sourceFile)
                .ifPresent(entry -> System.out.println(entry.stringValue()));
    }
}
```

`SourceFile` là metadata **không bắt buộc**; không tìm thấy thì `Optional` rỗng. Với annotations, records, sealed classes và modules, áp dụng mô hình tương tự bằng **mapper đúng loại** của `Attributes` và kiểu attribute chuyên biệt.

**Cẩn trọng khi biến đổi:** không phải mọi attribute đều có thể giữ nguyên khi bytecode hoặc constant pool thay đổi. Một số attribute chứa offset code, chỉ số constant pool, labels hoặc cấu trúc liên hệ; phải chọn chính sách giữ/bỏ/tái tạo metadata dựa trên hợp đồng của API. `BootstrapMethodsAttribute` và `StackMapTableAttribute` có những cách xử lý đặc biệt, không nên giả định luôn xuất hiện dưới dạng phần tử thông thường khi duyệt cây.

Nguồn: [`java.lang.classfile.attribute`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/attribute/package-summary.html), [`Attributes`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/Attributes.html).

## 8. Instructions: nơi mô hình hóa các lệnh JVM thật sự

`MethodModel` mô tả một method; khi method có code, `CodeModel` mô tả dãy **`CodeElement`**. Trong đó có instruction thực và **pseudo-instruction** hỗ trợ labels, line numbers, exception handlers hoặc thông tin gỡ lỗi.

| Kiểu trong `instruction` | Dạng bytecode | Công dụng |
| --- | --- | --- |
| `InvokeInstruction` | `invokestatic`, `invokevirtual`, `invokeinterface`, `invokespecial` | Phân tích lời gọi phương thức trực tiếp |
| `FieldInstruction` | `getfield`, `putfield`, `getstatic`, `putstatic` | Phân tích truy cập field |
| `BranchInstruction` | Nhảy có điều kiện/không điều kiện | Mô hình nhánh, thường tham chiếu `Label` |
| `ConstantInstruction` | `ldc` hoặc tải hằng dạng opcode | Phân tích literal trong code |
| `ReturnInstruction` | `ireturn`, `areturn`, `return`... | Kết thúc method |
| `ExceptionCatch`, `LabelTarget`, `LineNumber` | Pseudo-instructions / metadata | Mô hình vùng bắt exception, điểm nhảy, mapping dòng |

Ví dụ duyệt instruction theo loại:

```java
method.code().ifPresent(code -> {
    for (var element : code) {
        if (element instanceof java.lang.classfile.instruction.InvokeInstruction i) {
            System.out.println("Call: " + i.owner().asSymbol().displayName()
                    + "." + i.name().stringValue());
        }
    }
});
```

Đây là **đọc** mã bytecode. Việc thay instruction cần đi qua **`CodeBuilder` và transform phù hợp** để duy trì cấu trúc hợp lệ. Không chèn/xóa vài byte theo offset tùy ý, vì có thể làm sai branch targets, exception tables, stack maps, constant pool hoặc các attribute tham chiếu vị trí.

Nguồn: [`java.lang.classfile.instruction`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/instruction/package-summary.html), [`CodeModel`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/CodeModel.html).

## 9. Tạo class file bằng builder thay cho tự ghép bytes

Class-File API có builder cho class, field, method và code. Ví dụ dưới đây **tạo một class chỉ có static method** trả 42, không cần thao tác trực tiếp constant pool; dùng trong công cụ sinh code/bytecode.

Tạo `GenerateAnswer.java`:

```java
import java.lang.classfile.ClassFile;
import java.lang.constant.ClassDesc;
import java.lang.constant.MethodTypeDesc;
import java.nio.file.Files;
import java.nio.file.Path;

public class GenerateAnswer {
    public static void main(String[] args) throws Exception {
        byte[] bytes = ClassFile.of().build(
                ClassDesc.of("demo.Answer"),
                builder -> builder
                        .withFlags(ClassFile.ACC_PUBLIC)
                        .withMethodBody(
                                "answer",
                                MethodTypeDesc.ofDescriptor("()I"),
                                ClassFile.ACC_PUBLIC | ClassFile.ACC_STATIC,
                                code -> code.bipush(42).ireturn()));

        Path output = Path.of("out", "demo", "Answer.class");
        Files.createDirectories(output.getParent());
        Files.write(output, bytes);

        var errors = ClassFile.of().verify(bytes);
        if (!errors.isEmpty()) {
            throw new IllegalStateException("Class không hợp lệ: " + errors);
        }
        System.out.println("Đã ghi: " + output);
    }
}
```

Biên dịch và chạy trên **JDK 24** (hoặc JDK mới hơn có API):

```text
javac --release 24 GenerateAnswer.java
java GenerateAnswer
javap -verbose -classpath out demo.Answer
```

`MethodTypeDesc.ofDescriptor("()I")` nghĩa là phương thức **không tham số trả về `int`**. `bipush(42)` đẩy số 42 lên operand stack; `ireturn()` trả về `int`. Kết quả có method `public static int answer()`. Ví dụ tối giản chủ ý không thêm constructor instance; nếu cần khởi tạo instance, phải xây thêm constructor hợp lệ.

**Phiên bản output:** mặc định builder nhắm class-file version phù hợp với **JDK đang chạy công cụ sinh bytecode**, không tự động theo `--release` đã dùng để biên dịch công cụ. Nếu chạy `GenerateAnswer` bằng JDK 27, cần **kiểm tra `major/minor`** của file được tạo; đừng mặc định nó là `68` chỉ vì chương trình generator từng được compile với `--release 24`. Khi công cụ cần xuất bytecode cho Java cũ, phải cấu hình version rõ ràng qua API tương ứng, chỉ sử dụng instruction/attribute được JVM đích hỗ trợ và kiểm thử tương thích.

Nguồn: [`ClassFile.build`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassFile.html), [`ClassBuilder`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassBuilder.html), [`CodeBuilder`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/CodeBuilder.html).

## 10. Biến đổi class file bằng `ClassTransform`

Với tác vụ thay đổi bytecode, tạo `ClassModel` rồi áp một `ClassTransform`. Ví dụ phục vụ kiểm thử: **xóa các method có tên bắt đầu bằng `debug`**, giữ các thành phần khác. Đây là thao tác **sinh ra bản sao mới**; không ghi đè vào file input.

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassTransform;
import java.lang.classfile.MethodModel;
import java.nio.file.Files;
import java.nio.file.Path;

public class RemoveDebugMethods {
    public static void main(String[] args) throws Exception {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                    "Dùng: java RemoveDebugMethods input.class output.class");
        }

        var api = ClassFile.of();
        var model = api.parse(Path.of(args[0]));
        var transform = ClassTransform.dropping(
                element -> element instanceof MethodModel method
                        && method.methodName().equalsString("debugInternal"));

        byte[] updated = api.transformClass(model, transform);

        var errors = api.verify(updated);
        if (!errors.isEmpty()) {
            throw new IllegalStateException("Verification lỗi: " + errors);
        }

        Path output = Path.of(args[1]);
        if (output.getParent() != null) {
            Files.createDirectories(output.getParent());
        }
        Files.write(output, updated);
    }
}
```

```text
javac --release 24 RemoveDebugMethods.java
java RemoveDebugMethods out/DemoTarget.class out/DemoTargetCopy.class
javap -p out/DemoTargetCopy.class
```

Vì `DemoTarget` không có method `debugInternal`, bản sao trên **không mất method nào**; đây là cách kiểm tra thao tác transform an toàn trước khi áp dụng lên lớp thử nghiệm có method `debugInternal`. Nếu thử với class khác, phải xem lại cả **quan hệ gọi**: xóa method đang được phương thức khác tham chiếu có thể dẫn đến `NoSuchMethodError` tại runtime. `verify` kiểm tra điều kiện class-file, không chứng minh ứng dụng giữ nguyên hành vi hay tương thích binary với mọi thư viện.

`ClassTransform.dropping(...)` chỉ áp dụng cho **ClassElement**; muốn thay phần bên trong method body, dùng **`MethodTransform`/`CodeTransform`** và factory `ClassTransform.transformingMethodBodies(...)` khi phù hợp. `ClassTransform.andThen(...)` hỗ trợ phối hợp nhiều bước thay đổi.

### Ba chính sách rất quan trọng khi transform

1. **Constant pool sharing:** mặc định có thể tận dụng pool của file gốc để giảm công việc; nếu bỏ rất nhiều thành phần, có thể cân nhắc chính sách tái tạo pool. Không mặc định file biến đổi sẽ có constant pool giống hệt hoặc giữ thứ tự entry cũ.
2. **Attributes chưa hiểu rõ:** cần biết chính sách giữ/bỏ khi biến đổi, bởi dữ liệu tham chiếu offset hoặc pool có thể thành sai. Có thể cấu hình `ClassFile.AttributesProcessingOption`; trường hợp custom attribute cần mapper đúng hợp đồng.
3. **Stack maps, branch labels, frame computation:** builder có công cụ hỗ trợ, nhưng vẫn cần class hierarchy resolver thích hợp khi tham chiếu class không có trên system class loader; sau khi sinh, dùng verifier và kiểm thử nạp lớp trên runtime đích.

Nguồn: [`ClassTransform` Java 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassTransform.html), [package guide — transforming classfiles](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/package-summary.html).

## 11. Lựa chọn công cụ: `javap`, Class-File API hay thư viện bên ngoài?

| Nhu cầu | Công cụ phù hợp | Vì sao |
| --- | --- | --- |
| Muốn xem nội dung một `.class` khi gỡ lỗi | `javap -v`, `javap -c` | Nhanh, sẵn có trong JDK |
| Muốn duyệt nhiều class và kiểm tra tên/descriptor/instruction bằng code Java | **Class-File API** | API chuẩn, typed model, lazy parse |
| Muốn tạo hoặc transform class file trong ứng dụng cần bảo trì dài hạn | **Class-File API** | Builder và transform công khai từ JDK 24 |
| Ứng dụng phải chạy và biên dịch bằng JDK 21 | Thư viện bytecode công khai hỗ trợ Java 21 hoặc nâng JDK | Java 21 **chưa có** `java.lang.classfile` |
| Phải kiểm tra chất lượng class sinh ra | `ClassFile.verify` + kiểm thử JVM đích | Verifier là bước cần, chưa đủ để xác nhận mọi hành vi |
| Cần làm việc với JAR nhiều lớp | Duyệt từng `.class` trong ZIP/JAR, xét multi-release entries | JAR không có một major/minor duy nhất |

**Không xây giải pháp mới dựa vào `jdk.internal.org.objectweb.asm` hay các package `jdk.internal.*`.** Đây là thành phần nội bộ không được bảo đảm làm public API ổn định. Đồng thời, Class-File API không có mục tiêu thay `java.lang.reflect` để tương tác với **đối tượng/lớp đã nạp**; hai API giải quyết hai nhu cầu khác nhau.

### Build và triển khai

- **Maven:** dùng JDK 24+ cho compiler/toolchain; đặt `maven.compiler.release=24` nếu sản phẩm cần gọi API này và mức triển khai tối thiểu là Java 24. Đừng bật preview chỉ vì dùng Class-File API.
- **Gradle:** dùng Java toolchain hỗ trợ Java 24+, cấu hình `options.release.set(24)` khi nhắm Java 24. Kiểm tra bản Gradle phù hợp JDK chạy daemon; [Gradle compatibility matrix](https://docs.gradle.org/current/userguide/compatibility.html) là nguồn xác nhận.
- **CI:** ghi nhận cả **JDK thực thi công cụ**, **major/minor đầu vào**, **major/minor đầu ra**, policy preview, checksum artifact, runtime tối thiểu để chạy class sinh ra.
- **Module system:** `java.lang.classfile` thuộc `java.base`, không cần thêm module incubator hoặc JVM flag `--add-exports` để gọi API công khai; ứng dụng module có thể `requires java.base;` nhưng mặc định đã đọc `java.base`.

## 12. Kiểm thử và sự cố cần nhận diện

| Tình huống | Dấu hiệu | Cách xử lý |
| --- | --- | --- |
| Biên dịch bằng JDK 21 | `package java.lang.classfile does not exist` | Chọn compiler/toolchain Java 24 trở lên |
| File đầu vào có major mới hơn parser đang hỗ trợ | `IllegalArgumentException` khi parse/accessor | Chạy công cụ bằng JDK biết định dạng class-file tương ứng |
| File dùng preview của Java 24 | `major=68, minor=65535` | Phân tích header được, nhưng chạy lớp phải đúng JVM 24 với `--enable-preview` |
| Tệp malformed | Parse hoặc accessor ném lỗi | Bắt exception, ghi tên nguồn, giới hạn phạm vi quét |
| Method thiếu `Code` | `MethodModel.code()` rỗng | Bình thường với abstract/native method; xử lý `Optional` |
| Transform bị sai branch/stack map | `verify` báo lỗi hoặc JVM từ chối nạp | Xem lại labels, bytecode, descriptor, hierarchy resolver |
| Transform làm mất method vẫn được gọi | Runtime `NoSuchMethodError` | Kiểm tra ABI và test tích hợp; verifier không thay thế kiểm tra phụ thuộc |
| Chạy bằng JDK 27 tạo ra class cao hơn dự kiến | `javap -v` cho major lớn hơn 68 | Cấu hình class-file target rõ ràng, kiểm tra output chứ không suy từ compiler target của tool |
| Phân tích `module-info.class` như lớp thông thường | Thiếu superclass/method như mong đợi | Dùng `ClassModel.isModuleInfo()`, xử lý `ModuleAttribute` |

### Ma trận test đề xuất

- [ ] Class Java 24 thông thường `68.0`: parse, liệt kê field/method, verify.
- [ ] Class có metadata `SourceFile`, `Signature`, record, sealed class hoặc annotation.
- [ ] Method abstract/native không có `Code`; method thông thường có `Code`.
- [ ] Bytecode với `invokestatic`, `invokevirtual`, `invokedynamic` và dynamic constants.
- [ ] Class Java 24 preview `68.65535` nếu công cụ cần nhận diện chính sách preview.
- [ ] Class bị cắt ngắn, index constant pool sai hoặc descriptor malformed; không được khiến pipeline xử lý mất kiểm soát.
- [ ] Transform giữ nguyên và transform bỏ/đổi element; kiểm tra verifier, metadata và liên kết runtime.
- [ ] JAR thường và **multi-release JAR**: chọn biến thể class tương ứng phiên bản Java đích.
- [ ] Chạy thử trên **JDK thực tế sẽ dùng**; phân biệt thành công parse với thành công nạp/thực thi.

## 13. Câu hỏi ôn tập

**1. Vì sao Class-File API trong JDK 24 không cần `--enable-preview`?** Vì JEP 484 đã **final** ở Java 24; yêu cầu preview thuộc hai mốc JDK 22/23 trước đó.

**2. `ClassModel` và `ClassBuilder` khác nhau như thế nào?** `ClassModel` là mô hình đọc bất biến/lazy của file class; `ClassBuilder` nhận các phần tử để sinh class-file mới. `ClassTransform` nối luồng đọc và ghi.

**3. Vì sao `constant_pool_count - 1` không đơn giản là số entry Java objects?** Constant pool là cấu trúc nhị phân có chỉ số, `Long`/`Double` dùng hai slot theo JVM Specification; entry còn có thể được giải mã theo nhu cầu.

**4. Class-file `68.65535` có chạy trên JVM Java 27 nếu bật preview không?** Không. Preview bytecode gắn với **đúng release** đã biên dịch, tức Java 24 trong ví dụ này.

**5. `ClassFile.verify(bytes)` trả danh sách rỗng có nghĩa lớp an toàn và tương thích hoàn toàn không?** Không. Vẫn phải kiểm tra phụ thuộc, hành vi nghiệp vụ, class hierarchy, module/classpath, khả năng nạp và điều kiện bảo mật.

## Nguồn tham khảo chính thức

1. [JVMS Java 24 — `4.1 The ClassFile Structure`](https://docs.oracle.com/javase/specs/jvms/se24/html/jvms-4.html#jvms-4.1), [`4.4 Constant Pool`](https://docs.oracle.com/javase/specs/jvms/se24/html/jvms-4.html#jvms-4.4), [`4.7 Attributes`](https://docs.oracle.com/javase/specs/jvms/se24/html/jvms-4.html#jvms-4.7): đặc tả định dạng bytecode.
2. [Oracle JDK 24 — Significant Changes](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html): xác nhận Class-File API là API chuẩn từ JEP 484.
3. [Javadoc Java 24 — `java.lang.classfile`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/package-summary.html): tài liệu package với ví dụ parse, build, transform.
4. [Javadoc Java 24 — `java.lang.classfile.attribute`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/attribute/package-summary.html): mô hình attribute.
5. [Javadoc Java 24 — `java.lang.classfile.constantpool`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/constantpool/package-summary.html): constant pool và cơ chế parse lazy.
6. [Javadoc Java 24 — `java.lang.classfile.instruction`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/instruction/package-summary.html): các interface mô hình bytecode.
7. [Javadoc Java 24 — `ClassFile`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassFile.html), [`ClassModel`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassModel.html), [`ClassTransform`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassTransform.html): phương thức parse/build/verify/transform.
8. [Javadoc Java 27 — `java.lang.classfile`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/package-summary.html): xác nhận các package tiếp tục là public API đến mốc cuối 2026.
9. [JEP 484 — Class-File API](https://openjdk.org/jeps/484): mốc chuẩn hóa; [JEP 457](https://openjdk.org/jeps/457) và [JEP 466](https://openjdk.org/jeps/466) là lịch sử preview trước Java 24.

> **Nguyên tắc áp dụng:** Class-file là cấu trúc nhị phân được quy định bởi JVM Specification; bốn package `java.lang.classfile` cung cấp các model, builders và transforms để thao tác bằng API chuẩn. Khi xây công cụ mới, chọn JDK còn được cập nhật, kiểm tra **version và tính hợp lệ của bytecode đầu ra**, đồng thời giữ kiểm thử runtime và khả năng tương thích của ứng dụng trong quy trình phát hành.
