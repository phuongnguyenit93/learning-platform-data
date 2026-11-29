# `ClassFile.of()`, `parse()` và `ClassModel`

Class file là định dạng nhị phân mà JVM sử dụng để mô tả class, interface, field, method, bytecode và metadata. Khi cần xây dựng công cụ kiểm tra dependency, phân tích bytecode hoặc đọc metadata mà không nạp class vào ứng dụng, có thể dùng **Class-File API** trong package `java.lang.classfile`.

Điểm bắt đầu của API là `ClassFile.of()`. Từ context này, gọi `parse(...)` để đọc file `.class` thành một `ClassModel`. Mô hình sau đó cho phép truy cập thông tin tổng thể của class, danh sách field, method, interface, version và các thành phần con.

## 1. Trạng thái và vị trí của Class-File API

Class-File API được phát triển qua các giai đoạn sau:

| JDK | JEP | Trạng thái |
| --- | --- | --- |
| JDK 22 | JEP 457 | Preview lần đầu |
| JDK 23 | JEP 466 | Preview lần thứ hai |
| **JDK 24** | **JEP 484** | **Ổn định, không còn preview** |
| JDK 25–27 | — | API ổn định tiếp tục được duy trì và mở rộng |

Trong JDK 27, API nằm trong module `java.base`, package `java.lang.classfile`. Không cần thêm dependency, `--add-modules` hoặc `--enable-preview` để sử dụng các API đọc class file cơ bản.

Không nhầm Class-File API với các thư viện nội bộ hoặc công cụ cũ. `java.lang.classfile` là API công khai được chuẩn hóa từ JDK 24. Các ví dụ trong bài dùng API JDK 27; mã nguồn tương tự có thể biên dịch bằng JDK 24 trở lên nếu chỉ sử dụng những phương thức đã có trong release tương ứng.

## 2. Vai trò của `ClassFile`, `parse()` và `ClassModel`

Ba thành phần có quan hệ như sau:

| Thành phần | Vai trò |
| --- | --- |
| `ClassFile` | Context cung cấp các thao tác parse, build, transform và verify class file; có thể cấu hình bằng options |
| `ClassFile.of()` | Tạo context với các options mặc định |
| `ClassFile.parse(...)` | Đọc dữ liệu class file từ `Path` hoặc `byte[]` và tạo mô hình |
| `ClassModel` | Mô tả một class file đã parse; cung cấp accessor để đọc metadata và các thành phần bên trong |

Luồng xử lý thông thường:

```mermaid
flowchart TD
    A[File .class hoặc byte array] --> B[ClassFile.of]
    B --> C[ClassFile context]
    C --> D[parse Path hoặc byte[]]
    D --> E[ClassModel]
    E --> F[Metadata và version]
    E --> G[Fields và Methods]
    G --> H[CodeModel và CodeElement]
```

`ClassFile.of()` không đọc một class cụ thể. Nó tạo context để thực hiện các thao tác. Việc đọc xảy ra khi gọi `parse(...)`.

## 3. Tạo context bằng `ClassFile.of()`

Để dùng options mặc định:

```java
import java.lang.classfile.ClassFile;

ClassFile classFile = ClassFile.of();
```

`ClassFile` là context có thể tái sử dụng cho nhiều lần parse. API cũng có overload `ClassFile.of(ClassFile.Option... options)`. Mỗi option là một giá trị triển khai `ClassFile.Option`. Có thể thay đổi options của một context hiện có bằng `withOptions(...)`, phương thức này trả về một context khác với cấu hình đã chọn.

Options hữu ích khi công cụ cần kiểm soát cách xử lý attribute, constant pool, stack map hoặc các chi tiết parse/transform khác. Với nhu cầu đọc metadata thông thường, `ClassFile.of()` là điểm bắt đầu phù hợp. Không cần tự cấu hình mọi option nếu chưa có yêu cầu cụ thể.

## 4. Đọc class file bằng `parse(Path)`

Nếu class file đã nằm trên filesystem, overload nhận `Path` là cách ngắn gọn nhất:

```java
import java.io.IOException;
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.nio.file.Path;

public class ReadClassFile {
    public static void main(String[] args) throws IOException {
        Path classPath = Path.of(args[0]);

        ClassFile classFile = ClassFile.of();
        ClassModel model = classFile.parse(classPath);

        System.out.println(model.thisClass().asInternalName());
    }
}
```

`parse(Path)` đọc file tại đường dẫn được cung cấp và trả về `ClassModel`. Phương thức có thể ném `IOException` nếu không đọc được file. Nếu nội dung không phải class file hợp lệ hoặc version không được runtime hiện tại hỗ trợ, API có thể ném `IllegalArgumentException`.

Đường dẫn thường trỏ đến file `.class` trong thư mục output, thư mục giải nén từ JAR hoặc thư mục build của dự án. Class-File API không yêu cầu file phải nằm trên classpath vì nó đọc trực tiếp dữ liệu từ `Path`.

## 5. Đọc từ `byte[]` bằng `parse(byte[])`

Khi dữ liệu đã có trong bộ nhớ, có thể dùng overload nhận `byte[]`:

```java
import java.io.IOException;
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.nio.file.Files;
import java.nio.file.Path;

Path path = Path.of("out/com/example/OrderService.class");
byte[] bytes = Files.readAllBytes(path);

ClassModel model = ClassFile.of().parse(bytes);
System.out.println(model.thisClass().asInternalName());
```

Hai overload có cùng mục đích nhưng đầu vào khác nhau:

| Overload | Khi nên dùng | Lỗi đáng chú ý |
| --- | --- | --- |
| `parse(Path)` | Đọc trực tiếp file trên filesystem | `IOException`, `IllegalArgumentException` |
| `parse(byte[])` | Dữ liệu đã nằm trong bộ nhớ, đến từ network, archive hoặc nguồn khác | `IllegalArgumentException` |

Với file rất lớn hoặc dữ liệu không đáng tin cậy, cần kiểm soát kích thước trước khi đọc toàn bộ thành `byte[]` để tránh tiêu thụ bộ nhớ quá mức. Nếu chỉ cần đọc một file có sẵn, `parse(Path)` giúp tránh bước tự đọc byte array trong mã ứng dụng.

## 6. `ClassModel` biểu diễn điều gì?

`ClassModel` là mô hình bất biến (*immutable*) của một class file. Nó cung cấp hai cách tiếp cận:

- **Random access:** gọi accessor để lấy đúng thông tin cần thiết, ví dụ `thisClass()`, `fields()` hoặc `methods()`.
- **Traversal:** duyệt các `ClassElement` theo thứ tự cấu trúc của class file.

Một class file có thể được nhìn theo cấu trúc:

```text
ClassModel
├── Class metadata, version, flags, superclass, interfaces
├── FieldModel[]
│   └── Field attributes
└── MethodModel[]
    ├── Method metadata and attributes
    └── CodeModel (nếu method có Code attribute)
        └── CodeElement[] (instructions và pseudo-instructions)
```

`ClassModel` không phải đối tượng Java đã được JVM nạp. Nó là mô hình dữ liệu mô tả nội dung class file, phù hợp để đọc hoặc phân tích mà không thực thi class.

## 7. Đọc tên class, superclass, interface và version

Một số accessor thường dùng:

| Accessor | Thông tin |
| --- | --- |
| `thisClass()` | Constant-pool entry mô tả class hiện tại |
| `superclass()` | `Optional<ClassEntry>` mô tả superclass |
| `interfaces()` | Danh sách interface được class triển khai |
| `flags()` | Các access flag của class |
| `majorVersion()` | Major version của class file |
| `minorVersion()` | Minor version của class file |
| `isModuleInfo()` | Cho biết file có phải module descriptor hay không |

Ví dụ:

```java
static void printClassInfo(ClassModel model) {
    System.out.println("Class: " + model.thisClass().asInternalName());
    System.out.println("Version: " + model.majorVersion()
        + "." + model.minorVersion());

    model.superclass().ifPresent(superClass ->
        System.out.println("Superclass: " + superClass.asInternalName())
    );

    for (var implementedInterface : model.interfaces()) {
        System.out.println("Interface: "
            + implementedInterface.asInternalName());
    }

    System.out.println("Module descriptor: " + model.isModuleInfo());
}
```

`ClassEntry.asInternalName()` trả tên ở dạng internal name của JVM, trong đó dấu chấm được thay bằng dấu gạch chéo, ví dụ `com/example/OrderService`. Đây là cách biểu diễn trong class file; nếu cần tên hiển thị theo Java source, có thể thay `/` bằng `.`.

`superclass()` trả về `Optional` vì một số class file không có superclass, chẳng hạn `java.lang.Object` hoặc module descriptor. Không nên gọi `get()` một cách mù quáng; hãy dùng `ifPresent`, `orElse` hoặc kiểm tra sự hiện diện.

`majorVersion()` và `minorVersion()` là các giá trị unsigned 16-bit được biểu diễn bằng `int`. JDK 27 hỗ trợ class-file major version đến 71; có thể truy vấn giới hạn của runtime đang chạy bằng `ClassFile.latestMajorVersion()`. Với class file dùng preview feature từ Java 12 trở đi, minor version đặc biệt là `ClassFile.PREVIEW_MINOR_VERSION` (`65535`).

## 8. Đọc field bằng `FieldModel`

`ClassModel.fields()` trả về danh sách `FieldModel`. Mỗi field model cho phép đọc tên, descriptor kiểu và access flags:

```java
import java.lang.classfile.FieldModel;

static void printFields(ClassModel model) {
    for (FieldModel field : model.fields()) {
        System.out.printf(
            "Field: %s, descriptor: %s%n",
            field.fieldName().stringValue(),
            field.fieldType().stringValue()
        );
    }
}
```

`fieldName()` và `fieldType()` trả về `Utf8Entry` trong constant pool. `stringValue()` chuyển entry thành `String`. Field descriptor là định dạng JVM, không phải lúc nào cũng giống cú pháp Java source. Ví dụ:

| Java type | Field descriptor |
| --- | --- |
| `int` | `I` |
| `long` | `J` |
| `boolean` | `Z` |
| `java.lang.String` | `Ljava/lang/String;` |
| `int[]` | `[I` |

Nếu cần biểu diễn kiểu thành dạng symbolic, `fieldTypeSymbol()` trả về `ClassDesc`. Đây là lựa chọn phù hợp khi xây dựng công cụ phân tích type thay vì tự phân tích chuỗi descriptor.

## 9. Đọc method bằng `MethodModel`

`ClassModel.methods()` trả về danh sách `MethodModel`. Có thể đọc tên method, descriptor tham số/kiểu trả về và kiểm tra method có thân bytecode hay không:

```java
import java.lang.classfile.MethodModel;

static void printMethods(ClassModel model) {
    for (MethodModel method : model.methods()) {
        System.out.printf(
            "Method: %s%s, hasCode=%s%n",
            method.methodName().stringValue(),
            method.methodType().stringValue(),
            method.code().isPresent()
        );
    }
}
```

`methodType()` trả descriptor JVM của method. Ví dụ `(Ljava/lang/String;I)Z` biểu diễn method nhận `String` và `int`, trả về `boolean`. Có thể dùng `methodTypeSymbol()` để lấy `MethodTypeDesc` thay vì xử lý descriptor dạng chuỗi.

`code()` trả về `Optional<CodeModel>`:

- Method thông thường có phần thân bytecode nên thường có `CodeModel`.
- Method `abstract` hoặc `native` không có `Code` attribute, do đó `code()` rỗng.

Không giả định mọi method đều có bytecode. Constructor và static initializer `<clinit>` là method đặc biệt trong class file; chúng cũng được biểu diễn trong danh sách method.

## 10. Từ `MethodModel` đến `CodeModel`

Khi cần đọc bytecode của một method, lấy `CodeModel` từ `MethodModel.code()`:

```java
static void inspectMethodCode(MethodModel method) {
    method.code().ifPresent(code -> {
        System.out.println("Exception handlers: "
            + code.exceptionHandlers().size());

        code.forEach(element ->
            System.out.println(element.getClass().getSimpleName())
        );
    });
}
```

`CodeModel` mô tả `Code` attribute của method. Nó là một `CompoundElement<CodeElement>` có thể duyệt theo thứ tự; thứ tự element có ý nghĩa vì bytecode là chuỗi instruction và metadata liên quan. Instructions được đọc qua các `CodeElement` và có thể phân loại bằng pattern matching hoặc `instanceof` theo các interface instruction cụ thể.

Việc parse class file có tính lazy. Nội dung instruction có thể chỉ được giải mã khi người dùng truy cập element tương ứng. Điều này giúp tránh xử lý toàn bộ bytecode khi công cụ chỉ cần tên class, field hoặc method.

## 11. Ví dụ hoàn chỉnh: đọc một class file

Ví dụ sau nhận đường dẫn file `.class`, đọc metadata, field và method bằng các accessor của `ClassModel`:

```java
import java.io.IOException;
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.FieldModel;
import java.lang.classfile.MethodModel;
import java.nio.file.Path;

public final class ClassFileInspector {

    public static void main(String[] args) throws IOException {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                "Usage: ClassFileInspector <path-to-class-file>"
            );
        }

        ClassFile classFile = ClassFile.of();
        ClassModel model = classFile.parse(Path.of(args[0]));

        printClassInfo(model);
        printFields(model);
        printMethods(model);
    }

    private static void printClassInfo(ClassModel model) {
        System.out.printf("Class: %s%n",
            model.thisClass().asInternalName());
        System.out.printf("Version: %d.%d%n",
            model.majorVersion(), model.minorVersion());

        model.superclass().ifPresent(superClass ->
            System.out.println("Extends: " + superClass.asInternalName())
        );

        model.interfaces().forEach(type ->
            System.out.println("Implements: " + type.asInternalName())
        );
    }

    private static void printFields(ClassModel model) {
        for (FieldModel field : model.fields()) {
            System.out.printf("Field: %s %s%n",
                field.fieldName().stringValue(),
                field.fieldType().stringValue());
        }
    }

    private static void printMethods(ClassModel model) {
        for (MethodModel method : model.methods()) {
            System.out.printf("Method: %s%s, hasCode=%s%n",
                method.methodName().stringValue(),
                method.methodType().stringValue(),
                method.code().isPresent());
        }
    }
}
```

Biên dịch và chạy bằng JDK 27:

```bash
javac ClassFileInspector.java
java ClassFileInspector out/com/example/OrderService.class
```

Class-File API thuộc `java.base`, vì vậy không cần `--add-modules`. Cũng không cần `--enable-preview` vì API đã ổn định từ JDK 24.

## 12. Parsing là lazy: xử lý lỗi đúng cách

Class-File API đọc nội dung theo nhu cầu (*on-demand parsing*). Một lần gọi `parse(...)` có thể tạo được `ClassModel`, nhưng một accessor được gọi sau đó vẫn có thể phát hiện dữ liệu hỏng và ném `IllegalArgumentException`.

Các lỗi thường gặp:

| Lỗi | Nguyên nhân |
| --- | --- |
| `IOException` | Không đọc được file, đường dẫn không tồn tại hoặc lỗi filesystem khi dùng `parse(Path)` |
| `IllegalArgumentException` | File không hợp lệ, cấu trúc bị hỏng hoặc class-file version không được runtime hỗ trợ; có thể xuất hiện lúc parse hoặc lúc truy cập model |
| `NoSuchFileException` | File đầu vào không tồn tại; đây là một dạng `IOException` |

Với dữ liệu từ nguồn bên ngoài, không nên giả định parse thành công nghĩa là mọi cấu trúc con đều hợp lệ. Hãy xử lý lỗi quanh cả bước parse và bước truy cập các model/elements, đồng thời giới hạn kích thước đầu vào và kiểm soát nguồn file.

## 13. `ClassModel` không phải class đã được nạp vào JVM

Đọc class file và nạp class là hai thao tác khác nhau:

| Class-File API | Class loading |
| --- | --- |
| Đọc cấu trúc nhị phân thành `ClassModel` | JVM định nghĩa class trong một `ClassLoader` |
| Không chạy static initializer của class được đọc | Class initialization có thể chạy `<clinit>` khi điều kiện khởi tạo được thỏa mãn |
| Không tạo instance của class được đọc | Có thể tạo instance sau khi class được nạp và khởi tạo |
| Phù hợp phân tích bytecode, metadata và tooling | Phù hợp thực thi chương trình |

Không dùng `Class.forName(...)` chỉ để đọc metadata nếu không cần nạp class. Class loading có thể kích hoạt resolution và initialization theo cách mà một công cụ phân tích class file không mong muốn. Với mục tiêu đọc cấu trúc, `ClassFile.of().parse(...)` là cách trực tiếp.

Parse cũng không đồng nghĩa với xác minh bytecode đầy đủ như JVM verifier. Class-File API có các phương thức `verify(...)` riêng khi cần kiểm tra class file theo khả năng verifier của API; việc đọc metadata đơn thuần không nên được coi là bằng chứng rằng class sẽ chạy thành công trên mọi JVM.

## 14. Khi nào nên dùng `ClassFile.of()` và `ClassModel`?

Các tình huống phù hợp:

- Kiểm tra class file được tạo bởi compiler hoặc bytecode generator.
- Đọc tên class, superclass, interface, field, method và version.
- Xây dựng báo cáo dependency hoặc công cụ kiểm tra tương thích.
- Phân tích method có `Code` attribute và duyệt bytecode khi cần.
- Viết static analysis, instrumentation hoặc tooling làm việc trực tiếp với cấu trúc class file.

Nếu chỉ cần xem nhanh bytecode trên terminal, `javap -verbose` vẫn tiện lợi. Nếu cần xử lý có cấu trúc trong chương trình Java, Class-File API cung cấp model và accessor có kiểu, không phải tự parse constant pool hoặc byte offset bằng tay.

## 15. Quy trình đọc class file

1. Xác định file `.class` cần phân tích và kiểm tra nguồn dữ liệu.
2. Tạo context bằng `ClassFile.of()`; chỉ thêm options khi có nhu cầu cụ thể.
3. Gọi `parse(Path)` cho file trên filesystem hoặc `parse(byte[])` khi đã có dữ liệu trong bộ nhớ.
4. Dùng `ClassModel` để đọc tên class, superclass, interfaces, flags và version.
5. Duyệt `fields()` và `methods()` khi cần thông tin thành viên.
6. Với method có bytecode, kiểm tra `code()` trước khi đọc `CodeModel`.
7. Chỉ duyệt instructions khi bài toán cần phân tích thân method; tận dụng lazy parsing để tránh xử lý không cần thiết.
8. Xử lý `IOException` và `IllegalArgumentException` ở cả parse lẫn accessor vì dữ liệu có thể được giải mã theo nhu cầu.
9. Nếu cần xác minh bytecode, dùng chức năng verify riêng; không coi việc tạo được `ClassModel` là kiểm chứng đầy đủ khả năng thực thi.

`ClassFile.of()` tạo context để làm việc với class file, `parse(...)` chuyển dữ liệu nhị phân thành `ClassModel`, và `ClassModel` cung cấp cách đọc có cấu trúc đối với class, field, method và bytecode. Đây là API chuẩn, ổn định từ JDK 24 và có sẵn trong JDK 27; phù hợp cho tooling và phân tích bytecode mà không cần nạp hay chạy class được kiểm tra.

## Tài liệu tham khảo

- [ClassFile — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.html) — `of()`, `parse(Path)`, `parse(byte[])`, options, version và lỗi parse.
- [ClassModel — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassModel.html) — mô hình class, metadata, version, fields, methods, superclass và interfaces.
- [FieldModel — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/FieldModel.html) — tên field, descriptor, flags và attributes.
- [MethodModel — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/MethodModel.html) — tên method, descriptor, flags và `code()`.
- [CodeModel — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/CodeModel.html) — mô hình `Code` attribute và thứ tự `CodeElement`.
- [ClassEntry — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/constantpool/ClassEntry.html) — tên internal, symbolic descriptor và constant-pool entry.
- [Utf8Entry — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/constantpool/Utf8Entry.html) — chuỗi trong constant pool và `stringValue()`.
- [JEP 484: Class-File API](https://openjdk.org/jeps/484) — đưa Class-File API thành API chuẩn trong JDK 24.
- [JEP 466: Class-File API (Second Preview)](https://openjdk.org/jeps/466) — lịch sử preview trong JDK 23.
