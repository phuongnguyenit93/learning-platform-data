# Phần thực hành dùng `java.lang.classfile` chính thức của Java 24 trở lên

Từ Java 24, JDK cung cấp Class-File API ổn định trong package `java.lang.classfile`. API này cho phép chương trình đọc, phân tích, tạo và biến đổi file `.class` theo mô hình của JVM mà không cần tự giải mã từng byte hoặc thêm thư viện ngoài cho các tác vụ class-file thông dụng.

Class-File API từng ở trạng thái preview trong Java 22 (JEP 457) và preview lần thứ hai trong Java 23 (JEP 466). JEP 484 hoàn tất API trong Java 24. Vì vậy, ví dụ trong bài dùng chữ ký API ổn định từ Java 24 trở lên; không cần `--enable-preview`. Khi bảo trì mã preview Java 22/23, hãy dùng đúng JDK của release preview và bật `--enable-preview` ở cả bước biên dịch lẫn chạy; chuyển mã sang API final trước khi dùng trên JDK hiện hành.

## 1. Chuẩn bị môi trường

Kiểm tra JDK đang dùng:

```bash
java -version
javac -version
```

Để dùng `java.lang.classfile`, cả compiler và runtime phải là Java 24 trở lên. API nằm trong module nền tảng `java.base`, nên không cần thêm dependency Maven/Gradle hoặc khai báo `--add-modules`.

Class-File API là API để xử lý cấu trúc file `.class`. Công cụ dòng lệnh `javap` vẫn hữu ích khi cần xem nhanh một file; Class-File API phù hợp khi cần viết chương trình phân tích, kiểm tra, lập báo cáo hoặc biến đổi bytecode theo logic riêng.

## 2. Hiểu cấu trúc file `.class` trước khi đọc

Một file `.class` là dữ liệu nhị phân theo đặc tả JVM, không phải file Java source. Cấu trúc cấp cao gồm:

| Thành phần | Nội dung |
| --- | --- |
| `magic` | Giá trị `0xCAFEBABE` nhận diện class file |
| `minor_version`, `major_version` | Phiên bản định dạng class file và trạng thái preview nếu có |
| `constant_pool` | Hằng số, tên lớp, tên method, descriptor và các tham chiếu ký hiệu |
| `access_flags` | Các cờ như `public`, `final`, `interface`, `abstract` |
| `this_class`, `super_class`, `interfaces` | Lớp hiện tại, lớp cha và các interface |
| `fields` | Khai báo trường và thuộc tính của trường |
| `methods` | Khai báo method, constructor và các thuộc tính của chúng |
| `attributes` | Metadata như `SourceFile`, annotation, `Signature`, `Record`, `NestMembers`, `PermittedSubclasses` và nhiều loại khác |

Một số major version thường gặp:

| Java | Major version |
| --- | ---: |
| Java 23 | 67 |
| Java 24 | 68 |
| Java 25 | 69 |
| Java 26 | 70 |
| Java 27 | 71 |

Từ Java 12, `minor_version = 65535` đánh dấu class file được biên dịch phụ thuộc vào preview feature của release tương ứng. `minor_version = 0` là định dạng thông thường. Không nên suy ra một class file có thể chạy trên JDK hiện tại chỉ vì file đó được parse thành công; khả năng nạp và chạy còn phụ thuộc phiên bản bytecode, API và preview feature.

## 3. Mô hình đọc của Class-File API

API tổ chức file class theo mô hình và phần tử:

- `ClassFile` là context để parse, verify, build hoặc transform class file. Tạo context mặc định bằng `ClassFile.of()`.
- `ClassModel` đại diện cho toàn bộ một class file. Có thể đọc metadata qua accessor như `thisClass()`, `majorVersion()`, `fields()` và `methods()`.
- `FieldModel` đại diện cho một field; `MethodModel` đại diện cho một method hoặc constructor.
- `CodeModel` đại diện cho phần thân bytecode của method.
- `CodeElement` là phần tử trong code, có thể là instruction hoặc pseudo-instruction như nhãn, số dòng và thông tin debug.
- `Attribute` biểu diễn metadata gắn với class, field, method hoặc code.
- `ConstantPool` cung cấp các entry được bytecode và metadata tham chiếu đến.

Các model có thể được duyệt theo hai cách. Dùng accessor như `model.methods()` khi chỉ cần một phần cấu trúc; dùng `Iterable` hoặc `elementStream()` khi cần duyệt các phần tử theo thứ tự. Mô hình này giúp chỉ đọc phần cần thiết thay vì tự giải mã toàn bộ file.

## 4. Đọc class file từ đường dẫn

`ClassFile.of().parse(Path)` là cách trực tiếp để đọc file `.class` từ ổ đĩa. Ví dụ sau in tên lớp, phiên bản bytecode, lớp cha, interface, field và method:

```java
import java.io.IOException;
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.FieldModel;
import java.lang.classfile.MethodModel;
import java.nio.file.Path;

public class ClassFileInspector {
    public static void main(String[] args) throws IOException {
        if (args.length != 1) {
            System.err.println("Usage: ClassFileInspector <path-to-class-file>");
            return;
        }

        Path classPath = Path.of(args[0]);
        ClassModel model = ClassFile.of().parse(classPath);

        System.out.println("Class: "
                + model.thisClass().asInternalName().replace('/', '.'));
        System.out.printf("Class-file version: %d.%d%n",
                model.majorVersion(), model.minorVersion());

        model.superclass().ifPresent(parent ->
                System.out.println("Superclass: "
                        + parent.asInternalName().replace('/', '.')));

        model.interfaces().forEach(type ->
                System.out.println("Interface: "
                        + type.asInternalName().replace('/', '.')));

        System.out.println("Fields:");
        for (FieldModel field : model.fields()) {
            System.out.printf("  %s %s %s%n",
                    field.flags().flags(),
                    field.fieldType().stringValue(),
                    field.fieldName().stringValue());
        }

        System.out.println("Methods:");
        for (MethodModel method : model.methods()) {
            System.out.printf("  %s %s %s%n",
                    method.flags().flags(),
                    method.methodName().stringValue(),
                    method.methodType().stringValue());
        }
    }
}
```

`methodType()` và `fieldType()` trả về descriptor JVM, không phải cú pháp kiểu Java thông thường. Ví dụ, descriptor `()V` nghĩa là method không có tham số và trả về `void`; `(I)Ljava/lang/String;` nghĩa là nhận một `int` và trả về `java.lang.String`. Khi cần làm việc với descriptor theo kiểu biểu tượng, dùng `methodTypeSymbol()` hoặc `fieldTypeSymbol()`.

Nếu class file đã nằm trong bộ nhớ dưới dạng `byte[]`, có thể dùng overload `parse(byte[])`:

```java
byte[] bytes = java.nio.file.Files.readAllBytes(classPath);
ClassModel modelFromBytes = ClassFile.of().parse(bytes);
```

Hai overload tạo cùng loại `ClassModel`; chọn cách đọc theo nơi dữ liệu đang nằm.

## 5. Biên dịch class mẫu và chạy công cụ đọc

Tạo file `src/demo/Greeter.java`:

```java
package demo;

public class Greeter {
    private final String prefix;

    public Greeter(String prefix) {
        this.prefix = prefix;
    }

    public String greet(String name, int count) {
        return prefix + ", " + name + " x" + count;
    }
}
```

Đặt `ClassFileInspector.java` trong `src/`, sau đó biên dịch cả hai file bằng JDK 24 trở lên:

```bash
javac -d out src/demo/Greeter.java src/ClassFileInspector.java
```

Chạy chương trình đọc class file:

```bash
java -cp out ClassFileInspector out/demo/Greeter.class
```

Kết quả cụ thể phụ thuộc JDK dùng để biên dịch, nhưng sẽ có tên lớp `demo.Greeter`, major version tương ứng, superclass `java.lang.Object`, field `prefix`, constructor và method `greet` cùng descriptor của chúng.

## 6. Đọc bytecode trong từng method

`MethodModel.code()` trả về `Optional<CodeModel>` vì không phải method nào cũng có phần thân bytecode. Method abstract hoặc native thường không có `Code` attribute. Với method có code, duyệt các `CodeElement` và chỉ xử lý những phần tử là `Instruction`:

```java
import java.lang.classfile.CodeElement;
import java.lang.classfile.Instruction;
import java.lang.classfile.MethodModel;

static void printInstructions(MethodModel method) {
    method.code().ifPresent(code -> {
        System.out.println("Bytecode of "
                + method.methodName().stringValue() + ":");

        for (CodeElement element : code) {
            if (element instanceof Instruction instruction) {
                System.out.println("  " + instruction.opcode());
            }
        }
    });
}
```

`Instruction.opcode()` trả về enum `Opcode`; tên enum tương ứng mnemonic của JVM như `ALOAD`, `INVOKEVIRTUAL`, `GETFIELD`, `INVOKEDYNAMIC` hoặc `ARETURN`. `CodeModel` còn có thể chứa pseudo-instruction, vì vậy không nên ép mọi `CodeElement` thành `Instruction`.

Có thể gọi `printInstructions(method)` bên trong vòng lặp duyệt `model.methods()` ở ví dụ trước để xem bytecode của từng method. Chuỗi instruction là biểu diễn ở cấp JVM; nó không khôi phục nguyên văn biểu thức Java hoặc tên biến cục bộ nếu metadata debug không có trong class file.

## 7. Tìm các class và method được tham chiếu

Một ứng dụng phân tích dependency có thể tìm lệnh gọi method và truy cập field trong code. `InvokeInstruction` mô hình hóa các lệnh gọi method thông thường như `invokevirtual`, `invokestatic` và `invokeinterface`; `FieldInstruction` mô hình hóa các lệnh truy cập field:

```java
import java.lang.classfile.CodeElement;
import java.lang.classfile.ClassModel;
import java.lang.classfile.MethodModel;
import java.lang.classfile.instruction.FieldInstruction;
import java.lang.classfile.instruction.InvokeInstruction;
import java.util.Set;
import java.util.TreeSet;

static Set<String> referencedMembers(ClassModel model) {
    Set<String> references = new TreeSet<>();

    for (MethodModel method : model.methods()) {
        method.code().ifPresent(code -> {
            for (CodeElement element : code) {
                if (element instanceof InvokeInstruction call) {
                    references.add(call.owner().asInternalName()
                            + "." + call.name().stringValue()
                            + call.type().stringValue());
                } else if (element instanceof FieldInstruction field) {
                    references.add(field.owner().asInternalName()
                            + "." + field.name().stringValue()
                            + ":" + field.type().stringValue());
                }
            }
        });
    }

    return references;
}
```

Đoạn code này cho danh sách tham chiếu xuất hiện trong instruction của class đang đọc. Nó không phải danh sách dependency đầy đủ của cả ứng dụng: các class có thể được nạp qua reflection, `ServiceLoader`, cấu hình, resource hoặc `invokedynamic`. Lệnh `invokedynamic` được mô hình hóa riêng bằng `InvokeDynamicInstruction`, không phải `InvokeInstruction`; nếu cần phân tích lambda hoặc string concatenation, hãy đọc thêm bootstrap method và các entry liên quan trong constant pool.

## 8. Đọc constant pool và attribute

Constant pool chứa các entry như UTF-8 string, class, string literal, số, method reference, field reference, method handle và dynamic constant. `ClassModel.constantPool()` trả về `ConstantPool`, có thể duyệt như một `Iterable<PoolEntry>`:

```java
import java.lang.classfile.constantpool.PoolEntry;

model.constantPool().forEach(entry ->
        System.out.printf("#%d tag=%d width=%d%n",
                entry.index(), entry.tag(), entry.width()));
```

`index()` là chỉ số entry trong constant pool; `tag()` cho biết loại entry theo class-file format; `width()` là số slot mà entry chiếm. Entry `long` và `double` chiếm hai slot, vì vậy không nên giả định index liên tiếp luôn tương ứng với một entry có thể sử dụng.

Attribute được đọc qua `AttributedElement`. Ví dụ, `SourceFile` cho biết tên file nguồn đã dùng để biên dịch class:

```java
import java.lang.classfile.Attributes;

model.findAttribute(Attributes.sourceFile())
        .ifPresent(source -> System.out.println(
                "Source file: " + source.sourceFile().stringValue()));
```

Không phải class file nào cũng có `SourceFile`; compiler hoặc công cụ xử lý bytecode có thể loại bỏ debug attributes. `findAttribute(...)` trả về `Optional`, vì vậy hãy xử lý trường hợp attribute vắng mặt. Có thể dùng `attributes()` để xem danh sách attribute hoặc các mapper trong `Attributes` để đọc loại metadata cụ thể.

## 9. Kiểm tra class file và xử lý dữ liệu lỗi

API có phương thức `verify` để kiểm tra class file và trả về danh sách `VerifyError`:

```java
import java.io.IOException;
import java.nio.file.Path;
import java.lang.classfile.ClassFile;

static void verifyClassFile(Path classPath) throws IOException {
    var errors = ClassFile.of().verify(classPath);

    if (errors.isEmpty()) {
        System.out.println("Class file verification passed");
    } else {
        errors.forEach(System.err::println);
    }
}
```

`verify` hữu ích khi xây dựng công cụ kiểm tra bytecode hoặc pipeline build. Kết quả này không thay thế kiểm thử hành vi ứng dụng, kiểm tra dependency lúc chạy hoặc kiểm tra quy tắc nghiệp vụ.

`parse(Path)` có thể ném `IOException` nếu không đọc được file và `IllegalArgumentException` nếu file sai định dạng hoặc có phiên bản không được runtime hỗ trợ. Việc parse được thực hiện theo nhu cầu (lazy); do đó, `IllegalArgumentException` cũng có thể chỉ xuất hiện khi gọi accessor hoặc duyệt một phần tử cụ thể. Với file đầu vào không tin cậy, hãy xử lý lỗi ở ranh giới đọc và tránh giả định rằng chỉ cần tạo `ClassModel` là toàn bộ nội dung đã được kiểm tra.

Class model là mô hình immutable nhưng được inflate lazy; tài liệu API lưu ý mô hình có thể không thread-safe. Không nên chia sẻ cùng một model đang được truy cập lần đầu từ nhiều thread nếu chưa có đồng bộ phù hợp. Khi cần xử lý song song nhiều file, có thể parse từng file độc lập trong từng tác vụ.

## 10. So sánh với `javap` và thư viện bytecode bên ngoài

| Công cụ | Điểm mạnh | Khi dùng |
| --- | --- | --- |
| `javap -v -c -p` | Xem nhanh metadata, constant pool, access flags, bytecode và attribute trên terminal | Điều tra một class file hoặc debug thủ công |
| `java.lang.classfile` | API chuẩn JDK, model có kiểu, duyệt có chọn lọc, parse/verify/build/transform | Viết analyzer, kiểm tra tự động, công cụ build hoặc xử lý bytecode |
| ASM và thư viện bytecode chuyên dụng | Hệ sinh thái phong phú, hỗ trợ các JDK cũ và abstraction riêng | Dự án cần tương thích JDK trước 24 hoặc đang phụ thuộc sâu vào hệ sinh thái đó |

Ví dụ xem class file bằng công cụ dòng lệnh:

```bash
javap -v -c -p out/demo/Greeter.class
```

Class-File API không làm `javap` hay ASM trở thành legacy. Với tác vụ lập trình mới trên JDK 24+, hãy cân nhắc API chuẩn trước; nếu dự án phải chạy trên JDK cũ hơn hoặc cần tính năng đặc thù của một thư viện, lựa chọn thư viện đó vẫn có thể hợp lý.

## 11. Bài thực hành

1. Biên dịch `Greeter.java` và chạy `ClassFileInspector` để in tên lớp, superclass, field và method.
2. In `majorVersion()` và `minorVersion()`; đối chiếu major version với JDK đã biên dịch.
3. Duyệt `MethodModel.code()` và đếm số instruction trong từng method. Bỏ qua các `CodeElement` không phải `Instruction`.
4. Dùng `InvokeInstruction` và `FieldInstruction` để liệt kê các class/member được tham chiếu.
5. Đọc `SourceFile` attribute và thử xử lý trường hợp class file không có attribute này.
6. Gọi `ClassFile.of().verify(path)` trên class file hợp lệ, sau đó quan sát cách chương trình báo lỗi khi file không phải class file hoặc bị cắt cụt.
7. Dùng `javap -v -c -p` để đối chiếu kết quả với chương trình tự viết.

## 12. Những điểm cần nhớ khi áp dụng

- Dùng `java.lang.classfile` từ Java 24 trở lên; đây là API ổn định và không cần bật preview.
- Không sao chép nguyên ví dụ preview Java 22/23; chữ ký API đã được hoàn tất trong Java 24.
- Chọn JDK có khả năng đọc phiên bản class file mục tiêu. Runtime cũ có thể không parse được class file được tạo bởi release mới hơn.
- Duyệt `CodeElement` theo kiểu cụ thể; không phải phần tử nào trong `CodeModel` cũng là instruction thực thi.
- Đọc descriptor JVM đúng cách; không nhầm descriptor với tên kiểu Java hiển thị trong source.
- Không coi danh sách `InvokeInstruction` là toàn bộ dependency vì `invokedynamic`, reflection và cơ chế nạp lớp động cần phân tích riêng.
- Parse class file không đồng nghĩa với nạp hoặc thực thi class đó. Chỉ phân tích bytecode không làm static initializer của class được chạy.
- Với analyzer xử lý nhiều file, cân nhắc lazy parsing, kích thước file, class file lỗi và giới hạn tài nguyên đầu vào.

## Tài liệu tham khảo

- [Class-File API — Java SE 27 Package Summary](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/package-summary.html): mô hình đọc class file, duyệt model và instruction.
- [ClassFile — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.html): `of`, `parse`, `verify`, `build` và `transformClass`.
- [ClassModel — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassModel.html): metadata lớp, fields, methods, superclass, interfaces và constant pool.
- [MethodModel — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/MethodModel.html): tên method, descriptor, flags và `code()`.
- [CodeModel — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/CodeModel.html): duyệt các `CodeElement` theo thứ tự bytecode.
- [Instruction — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/Instruction.html): opcode và kích thước instruction.
- [ConstantPool — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/constantpool/ConstantPool.html): truy cập constant pool và bootstrap method table.
- [Attributes — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/Attributes.html): các mapper cho attribute tiêu chuẩn.
- [JEP 484: Class-File API](https://openjdk.org/jeps/484): trạng thái hoàn tất trong Java 24.
- [JEP 466: Class-File API (Second Preview)](https://openjdk.org/jeps/466): giai đoạn preview lần hai trong Java 23.
- [JEP 457: Class-File API (Preview)](https://openjdk.org/jeps/457): giai đoạn preview đầu tiên trong Java 22.
