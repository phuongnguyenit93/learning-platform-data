# Bài toán phân tích bytecode bằng API đi cùng JDK

Một ứng dụng Java có thể cần kiểm tra một file `.class` để biết lớp nào được khai báo, phương thức nào tồn tại, phương thức gọi những API nào, trường nào được đọc hoặc ghi, hay một class file có phiên bản và cấu trúc phù hợp với JDK đang dùng hay không. Các nhu cầu này xuất hiện trong công cụ phân tích dependency, kiểm tra tương thích thư viện, kiểm toán bytecode, plugin build và hệ thống quan sát mã được biên dịch.

Trước đây, lập trình viên thường đọc bytecode bằng công cụ dòng lệnh `javap`, tự phân tích định dạng nhị phân hoặc dùng thư viện bytecode bên ngoài. JDK hiện có API chuẩn `java.lang.classfile` để đọc, tạo và biến đổi class file. API này cung cấp mô hình cho lớp, phương thức, trường, thuộc tính, constant pool và các lệnh bytecode, giúp chương trình phân tích dữ liệu có cấu trúc thay vì tự xử lý từng byte và chỉ số constant pool.

**Trạng thái hiện tại:** Class-File API là tính năng chính thức từ Java 24 theo JEP 484. Java 23 chỉ có bản Preview lần thứ hai theo JEP 466. Trên JDK 24 trở lên, bao gồm JDK 27, có thể dùng API mà không cần `--enable-preview`.

## 1. Bài toán phân tích bytecode

Sau khi biên dịch, mã Java được biểu diễn trong file `.class` theo định dạng của JVM. File này không chỉ chứa dãy lệnh bytecode. Nó còn có thông tin phiên bản, cờ truy cập, tên lớp cha, interface, trường, phương thức, constant pool và nhiều thuộc tính mô tả metadata.

Một công cụ phân tích bytecode có thể cần trả lời các câu hỏi như:

- Lớp này có tên gì, kế thừa lớp nào và triển khai interface nào?
- Lớp có những trường và phương thức nào? Descriptor của từng phương thức là gì?
- Phương thức có phần thân bytecode hay là abstract/native?
- Phương thức gọi những phương thức khác nào và truy cập trường nào?
- Lệnh `invokedynamic` có bootstrap method và bootstrap arguments gì?
- File được biên dịch theo phiên bản class file nào? Runtime hiện tại có hỗ trợ phiên bản đó không?
- File có lỗi định dạng hoặc lỗi verification mà API có thể phát hiện không?

Ví dụ, khi một thư viện mới được thêm vào dự án, công cụ có thể quét các class file để lập báo cáo tham chiếu giữa các lớp. Khi nâng cấp JDK, công cụ tương thích có thể kiểm tra major version của class file trước khi đưa nó vào một quy trình xử lý tiếp theo.

## 2. Vì sao dùng API đi cùng JDK?

Có ba cách phổ biến để quan sát mã đã biên dịch:

| Cách tiếp cận | Phù hợp khi nào | Giới hạn chính |
| --- | --- | --- |
| `javap` | Cần xem nhanh bytecode, descriptor, constant pool hoặc thuộc tính của một lớp | Đầu ra là văn bản dành cho người đọc; khó dùng làm mô hình dữ liệu trong chương trình |
| Java Reflection | Cần xem lớp, trường, phương thức và annotation của lớp đã được nạp trong JVM | Không cung cấp danh sách lệnh bytecode; cần class có thể được nạp và liên kết trong môi trường hiện tại |
| Class-File API | Cần đọc cấu trúc `.class` trực tiếp, duyệt instruction, tạo báo cáo hoặc xử lý tự động | Cần hiểu mô hình class file và xử lý các trường hợp như thuộc tính tùy chỉnh, class file không hợp lệ hoặc phiên bản không được hỗ trợ |

Class-File API thuộc module `java.base`, package `java.lang.classfile` và các package con `attribute`, `constantpool`, `instruction`. Vì là API chuẩn của JDK, ứng dụng không cần thêm dependency bên ngoài chỉ để đọc cấu trúc class file cơ bản. API cũng được cập nhật cùng định dạng class file mà JDK hỗ trợ.

Điều này không có nghĩa mọi thư viện bytecode bên ngoài đều lỗi thời. Một thư viện như ASM vẫn có thể phù hợp nếu dự án cần hỗ trợ JDK cũ hơn Java 24, cần hệ sinh thái plugin riêng hoặc cần chức năng chuyên biệt. Với công cụ mới chỉ nhắm tới JDK 24 trở lên và nhu cầu đọc class file phổ thông, API chuẩn của JDK là điểm bắt đầu tự nhiên.

API này làm việc với file nhị phân, không cần nạp lớp đích bằng `ClassLoader` và không thực thi mã trong lớp đó. Điều này hữu ích khi phân tích artifact chưa thể chạy trong môi trường hiện tại hoặc khi chỉ cần kiểm tra cấu trúc đã biên dịch.

## 3. Mô hình đọc class file

Điểm vào chính là `ClassFile`. Tạo một context bằng `ClassFile.of()`, sau đó gọi `parse()` để nhận `ClassModel`:

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.nio.file.Path;

ClassModel model = ClassFile.of().parse(Path.of("build/classes/java/main/com/example/OrderService.class"));
```

`parse()` có hai dạng đầu vào thường dùng:

- `parse(Path)`: đọc trực tiếp file `.class` trên filesystem và có thể ném `IOException` nếu xảy ra lỗi I/O.
- `parse(byte[])`: đọc dữ liệu class file đã có trong bộ nhớ, ví dụ byte array lấy từ một entry trong JAR hoặc từ một nguồn lưu trữ khác.

`ClassModel` là mô hình gốc của class file. Từ đây, có thể truy cập từng phần theo nhu cầu:

| Model hoặc accessor | Nội dung |
| --- | --- |
| `ClassModel.thisClass()` | Constant-pool entry mô tả tên lớp hiện tại |
| `ClassModel.superclass()` | Lớp cha, nếu có |
| `ClassModel.interfaces()` | Các interface được triển khai |
| `ClassModel.flags()` | Access flags của lớp |
| `ClassModel.majorVersion()` / `minorVersion()` | Phiên bản định dạng class file |
| `ClassModel.fields()` | Danh sách trường |
| `ClassModel.methods()` | Danh sách phương thức |
| `ClassModel.attributes()` | Các thuộc tính của lớp |
| `ClassModel.constantPool()` | View chỉ đọc của constant pool |

Các model con tiếp tục mở rộng cây cấu trúc:

```text
ClassModel
  |
  +-- FieldModel
  |     +-- tên trường, descriptor, flags, attributes
  |
  +-- MethodModel
  |     +-- tên phương thức, method descriptor, flags
  |     +-- CodeModel (nếu phương thức có phần thân)
  |           +-- CodeElement / Instruction
  |           +-- exception handlers
  |           +-- line number và metadata debug
  |
  +-- Class attributes
  +-- ConstantPool
```

`MethodModel.code()` trả về `Optional<CodeModel>` vì phương thức abstract hoặc native không có `Code` attribute. Khi duyệt bytecode, cần kiểm tra trường hợp không có code thay vì giả định mọi phương thức đều có phần thân.

## 4. Đọc thông tin lớp và danh sách phương thức

Ví dụ sau đọc metadata cơ bản từ một class file:

```java
import java.io.IOException;
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.FieldModel;
import java.lang.classfile.MethodModel;
import java.nio.file.Path;

public class ClassSummary {
    public static void main(String[] args) throws IOException {
        if (args.length != 1) {
            System.err.println("Usage: java ClassSummary <class-file>");
            return;
        }

        Path classPath = Path.of(args[0]);
        ClassModel model = ClassFile.of().parse(classPath);

        System.out.println("Class: " + model.thisClass().asInternalName());
        System.out.println("Version: " + model.majorVersion()
                + "." + model.minorVersion());

        model.superclass().ifPresent(parent ->
                System.out.println("Superclass: " + parent.asInternalName()));

        System.out.println("Fields:");
        for (FieldModel field : model.fields()) {
            System.out.printf("  %s%n", field.fieldName().stringValue());
        }

        System.out.println("Methods:");
        for (MethodModel method : model.methods()) {
            System.out.printf("  %s %s%n",
                    method.methodName().stringValue(),
                    method.methodType().stringValue());
        }
    }
}
```

`ClassEntry.asInternalName()` trả về tên nội bộ theo quy ước JVM, trong đó dấu `/` phân cách package. Ví dụ `com/example/OrderService` tương ứng với tên nhị phân `com.example.OrderService`.

`methodType()` trả về method descriptor, chẳng hạn `(Ljava/lang/String;I)Z`. Descriptor mô tả kiểu tham số và kiểu trả về theo định dạng JVM; nó không phải chữ ký Java đã khôi phục đầy đủ. Thông tin generic, nếu được ghi vào class file, nằm trong `Signature` attribute riêng.

## 5. Duyệt bytecode để tìm lời gọi phương thức và truy cập trường

Phần thân của phương thức được biểu diễn bằng `CodeModel`. Khi duyệt `CodeModel`, mỗi phần tử là một `CodeElement`. Có thể kiểm tra kiểu phần tử để xử lý instruction cần quan tâm.

Hai instruction hữu ích cho việc phân tích dependency là:

- `InvokeInstruction`: mô tả các lệnh gọi phương thức như `invokevirtual`, `invokestatic`, `invokespecial` và `invokeinterface`.
- `FieldInstruction`: mô tả các lệnh đọc hoặc ghi trường như `getfield`, `putfield`, `getstatic` và `putstatic`.

Ví dụ hoàn chỉnh dưới đây nhận đường dẫn một file `.class`, in metadata của lớp và liệt kê các lời gọi phương thức, truy cập trường cùng các call site `invokedynamic` trong từng phương thức:

```java
import java.io.IOException;
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.CodeElement;
import java.lang.classfile.CodeModel;
import java.lang.classfile.MethodModel;
import java.lang.classfile.instruction.FieldInstruction;
import java.lang.classfile.instruction.InvokeDynamicInstruction;
import java.lang.classfile.instruction.InvokeInstruction;
import java.nio.file.Path;

public class BytecodeInspector {
    public static void main(String[] args) throws IOException {
        if (args.length != 1) {
            System.err.println("Usage: java BytecodeInspector <class-file>");
            return;
        }

        ClassModel model = ClassFile.of().parse(Path.of(args[0]));
        String className = model.thisClass().asInternalName().replace('/', '.');

        System.out.printf("Class: %s%n", className);
        System.out.printf("Class-file version: %d.%d%n",
                model.majorVersion(), model.minorVersion());

        model.superclass().ifPresent(parent ->
                System.out.println("Superclass: " + parent.asInternalName()));

        for (MethodModel method : model.methods()) {
            System.out.printf("%nMethod: %s %s%n",
                    method.methodName().stringValue(),
                    method.methodType().stringValue());

            method.code().ifPresent(BytecodeInspector::printReferences);
        }
    }

    private static void printReferences(CodeModel code) {
        for (CodeElement element : code) {
            if (element instanceof InvokeInstruction call) {
                System.out.printf("  INVOKE %s.%s%s [%s]%n",
                        call.owner().asInternalName().replace('/', '.'),
                        call.name().stringValue(),
                        call.type().stringValue(),
                        call.opcode());

            } else if (element instanceof FieldInstruction field) {
                System.out.printf("  FIELD %s.%s:%s [%s]%n",
                        field.owner().asInternalName().replace('/', '.'),
                        field.name().stringValue(),
                        field.type().stringValue(),
                        field.opcode());

            } else if (element instanceof InvokeDynamicInstruction dynamic) {
                System.out.printf("  INVOKEDYNAMIC %s%s bootstrap=%s%n",
                        dynamic.name().stringValue(),
                        dynamic.type().stringValue(),
                        dynamic.bootstrapMethod());
            }
        }
    }
}
```

Chương trình trên chỉ đọc cấu trúc class file. Nó không nạp hoặc khởi tạo lớp đích. Kết quả có thể dùng để lập báo cáo dependency, tìm nơi gọi một API hoặc phát hiện lớp đang truy cập trường của một thành phần khác.

### Vì sao cần xử lý riêng `invokedynamic`?

`InvokeInstruction` không đại diện cho opcode `invokedynamic`. API cung cấp `InvokeDynamicInstruction` riêng vì đây là call site được liên kết động thông qua bootstrap method.

Lambda expression, method reference và một số biểu thức nối chuỗi có thể được biên dịch thành `invokedynamic`. Khi phân tích các trường hợp này, chỉ tìm `InvokeInstruction` là chưa đủ. Có thể đọc thêm:

- `InvokeDynamicInstruction.name()` và `type()`: tên và descriptor của call site.
- `InvokeDynamicInstruction.bootstrapMethod()`: bootstrap method.
- `InvokeDynamicInstruction.bootstrapArgs()`: các bootstrap argument, có thể chứa method handle hoặc thông tin hằng khác.

Bootstrap method và các argument giúp phân tích sâu hơn cách JVM liên kết call site. Tuy vậy, không nên xem mọi `invokedynamic` là một lời gọi trực tiếp đến một lớp ứng dụng; cần diễn giải bootstrap metadata theo từng loại call site.

## 6. Constant pool và attributes chứa thông tin gì?

Constant pool lưu nhiều tham chiếu và hằng số mà class file sử dụng. API cung cấp view chỉ đọc thông qua `ClassModel.constantPool()`. Những entry thường gặp gồm:

| Entry | Vai trò |
| --- | --- |
| `Utf8Entry` | Chuỗi UTF-8 được class file tham chiếu, như tên, descriptor và chuỗi hằng |
| `ClassEntry` | Tên lớp hoặc kiểu tham chiếu |
| `NameAndTypeEntry` | Tên và descriptor của một thành viên |
| `FieldRefEntry` | Tham chiếu đến trường của lớp hoặc interface |
| `MethodRefEntry` | Tham chiếu đến phương thức của lớp |
| `InterfaceMethodRefEntry` | Tham chiếu đến phương thức của interface |
| `MethodHandleEntry` | Method handle được dùng trong các cấu trúc như bootstrap arguments |
| `DynamicEntry` / `InvokeDynamicEntry` | Hằng động hoặc call site được liên kết động |

Attributes bổ sung metadata ở cấp lớp, trường, phương thức hoặc `Code` attribute. Ví dụ:

- `Signature`: thông tin generic signature.
- `RuntimeVisibleAnnotations` và `RuntimeInvisibleAnnotations`: annotation được lưu trong class file.
- `Exceptions`: danh sách checked exception được khai báo trong metadata phương thức.
- `LineNumberTable`: ánh xạ vị trí bytecode với số dòng nguồn nếu compiler ghi debug information.
- `LocalVariableTable`: tên và kiểu biến cục bộ nếu có debug information.
- `StackMapTable`: metadata phục vụ bytecode verification.
- `BootstrapMethods`: bootstrap method và argument cho các dynamic call site.

Nhiều attribute được biểu diễn thành model hoặc element riêng. Một số attribute gắn chặt với phần cấu trúc khác, chẳng hạn `BootstrapMethods` được truy cập thông qua constant pool, còn line number và local-variable metadata được biểu diễn trong quá trình duyệt `CodeModel`.

Không nên giả định mọi file `.class` đều có tên biến cục bộ hoặc số dòng nguồn. Compiler có thể không ghi các debug attribute này, hoặc công cụ đóng gói có thể đã loại bỏ chúng. Phân tích bytecode cần dựa vào metadata thực sự có trong file.

## 7. Đọc class file trong JAR

Trong dự án thực tế, class file thường nằm trong JAR thay vì một thư mục riêng. Có thể dùng `JarFile` để lấy byte array của entry `.class`, sau đó đưa cho `ClassFile.parse(byte[])`:

```java
import java.io.InputStream;
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.nio.file.Path;
import java.util.jar.JarEntry;
import java.util.jar.JarFile;

Path jarPath = Path.of("libs/application.jar");
String entryName = "com/example/OrderService.class";

try (JarFile jar = new JarFile(jarPath.toFile())) {
    JarEntry entry = jar.getJarEntry(entryName);
    if (entry == null) {
        throw new IllegalArgumentException("Không tìm thấy class: " + entryName);
    }

    try (InputStream input = jar.getInputStream(entry)) {
        byte[] bytes = input.readAllBytes();
        ClassModel model = ClassFile.of().parse(bytes);
        System.out.println(model.thisClass().asInternalName());
    }
}
```

Để quét toàn bộ JAR, duyệt `JarFile.entries()`, lọc entry có tên kết thúc bằng `.class`, rồi phân tích từng byte array. Cần xử lý riêng `module-info.class` vì đây là module descriptor chứ không phải lớp ứng dụng thông thường; có thể kiểm tra bằng `ClassModel.isModuleInfo()`.

Với multi-release JAR, cùng một lớp có thể có nhiều phiên bản trong các thư mục `META-INF/versions/`. Khi phân tích, cần xác định mục tiêu là xem toàn bộ các biến thể được đóng gói hay xem phiên bản mà runtime cụ thể sẽ chọn.

## 8. Kiểm tra phiên bản và lỗi class file

Class file có major version và minor version. Major version xác định định dạng mà compiler tạo ra; ví dụ major version 67 tương ứng Java 23, 68 tương ứng Java 24, 69 tương ứng Java 25, 70 tương ứng Java 26 và 71 tương ứng Java 27.

Với class file dùng preview feature của một Java release, minor version có thể mang giá trị đặc biệt `65535` (từ major version 56 trở lên). Khi phân tích artifact, hãy đọc cả major và minor version; chỉ nhìn major version có thể bỏ qua dấu hiệu file phụ thuộc preview.

Có thể đọc hai giá trị này từ model:

```java
System.out.printf("major=%d, minor=%d%n",
        model.majorVersion(), model.minorVersion());
```

Hoặc hỏi runtime hiện tại hỗ trợ major version mới nhất nào:

```java
int supportedMajor = ClassFile.latestMajorVersion();
System.out.println("Latest supported major version: " + supportedMajor);
```

Trên JDK 27, `ClassFile.JAVA_27_VERSION` có giá trị 71. Không nên tự giả định mọi JDK đều đọc được class file được biên dịch bởi một JDK mới hơn; `parse()` ném `IllegalArgumentException` nếu file sai định dạng hoặc có phiên bản không được runtime hiện tại hỗ trợ.

Class-File API cũng cung cấp `verify()` để nhận danh sách `VerifyError` mà API phát hiện:

```java
var verificationErrors = ClassFile.of().verify(Path.of("Target.class"));

if (verificationErrors.isEmpty()) {
    System.out.println("Không phát hiện verification error.");
} else {
    verificationErrors.forEach(System.err::println);
}
```

Đây là bước kiểm tra bổ sung. Kết quả không phát hiện lỗi không chứng minh ứng dụng sẽ chạy đúng trong mọi môi trường: liên kết dependency, quyền truy cập module, dữ liệu đầu vào và hành vi lúc chạy vẫn cần được kiểm tra riêng.

### Xử lý lỗi khi parse

Hai nhóm lỗi thường cần xử lý:

- `IOException`: không thể đọc đường dẫn hoặc entry từ nguồn lưu trữ.
- `IllegalArgumentException`: class file sai định dạng hoặc có phiên bản không được runtime hỗ trợ.

Việc parse được thực hiện theo nhu cầu (*lazy parsing*). Vì vậy, một số dữ liệu lỗi chỉ được phát hiện khi chương trình gọi accessor tương ứng, không nhất thiết ngay ở dòng `parse()`. Khi xây dựng công cụ quét nhiều file, nên đặt ranh giới xử lý lỗi theo từng file để một artifact lỗi không làm dừng toàn bộ báo cáo.

Các model và element có biểu diễn bất biến, nhưng dữ liệu được nạp dần khi truy cập. Không nên mặc định một `ClassModel` chưa được duyệt hoàn toàn có thể được nhiều thread dùng đồng thời; nếu cần xử lý song song, có thể phân chia theo file và parse model riêng trong từng tác vụ.

## 9. Khi nào dùng `javap`, Reflection hoặc Class-File API?

`javap` vẫn là công cụ có sẵn trong JDK và rất tiện khi kiểm tra thủ công. Ví dụ:

```shell
javap -p -c -v build/classes/java/main/com/example/OrderService.class
```

- `-p`: hiển thị cả thành viên private.
- `-c`: hiển thị bytecode của phương thức.
- `-v`: hiển thị thông tin chi tiết như constant pool, flags và attributes.

Khi chỉ cần trả lời nhanh một câu hỏi, `javap` thường là đủ. Khi cần lặp lại phân tích trên hàng trăm hoặc hàng nghìn class file, kết xuất báo cáo JSON, kiểm tra quy tắc nội bộ hoặc tích hợp vào build pipeline, Class-File API thuận tiện hơn vì trả về các model có kiểu dữ liệu rõ ràng.

Reflection phù hợp khi cần hỏi về đối tượng hoặc lớp đã được nạp trong JVM, chẳng hạn gọi `getDeclaredMethods()` hoặc đọc annotation runtime. Reflection không cung cấp chuỗi bytecode của từng phương thức. Nếu mục tiêu là kiểm tra `.class` chưa nạp, phân tích opcode hoặc lập quan hệ tham chiếu từ bytecode, Class-File API là lựa chọn phù hợp hơn.

## 10. Những giới hạn cần tính đến khi phân tích dependency

Ví dụ ở phần 5 phát hiện lời gọi phương thức, truy cập trường và `invokedynamic` xuất hiện trong `CodeModel`. Đây là một tập thông tin hữu ích nhưng chưa phải toàn bộ dependency của ứng dụng.

Một tham chiếu có thể xuất hiện trong constant pool, annotation, generic signature, bootstrap argument, class literal hoặc metadata khác mà không được biểu diễn bằng một lệnh `InvokeInstruction` hay `FieldInstruction` thông thường. Mã sử dụng reflection, `ServiceLoader`, tên lớp được cấu hình bằng chuỗi hoặc class được tạo lúc chạy cũng có thể tạo dependency mà phân tích bytecode tĩnh không suy ra chắc chắn.

Class-File API đọc tham chiếu được ghi trong file, nhưng việc nhìn thấy một `ClassEntry` hoặc method reference không chứng minh lớp hay phương thức đó có mặt và có thể liên kết trong runtime đích. Muốn đánh giá khả năng chạy, cần kết hợp classpath/module path thực tế, class loader, quyền truy cập và kiểm thử trong môi trường triển khai.

Do đó, cần xác định rõ mục tiêu phân tích:

- Nếu chỉ tìm lời gọi trực tiếp trong method body, duyệt `InvokeInstruction` là điểm bắt đầu hợp lý.
- Nếu cần quan hệ truy cập trường, bổ sung `FieldInstruction`.
- Nếu cần phân tích lambda, method reference hoặc call site động, đọc `InvokeDynamicInstruction`, bootstrap method và bootstrap arguments.
- Nếu cần phân tích annotation, generic type, module hoặc record, đọc attributes và các model tương ứng.
- Nếu cần đồ thị dependency đầy đủ ở mức ứng dụng, kết hợp nhiều class file, metadata đóng gói, cấu hình runtime và các cơ chế nạp lớp động.

Không nên gọi kết quả của một lần quét instruction đơn giản là toàn bộ dependency graph. Hãy mô tả rõ quy tắc thu thập và những loại tham chiếu mà công cụ chưa bao phủ.

## 11. Cách bắt đầu với Class-File API

Với JDK 24 trở lên, có thể biên dịch ví dụ `BytecodeInspector` bằng API ổn định mà không bật preview:

```shell
javac --release 24 BytecodeInspector.java
java BytecodeInspector build/classes/java/main/com/example/OrderService.class
```

Nếu dùng JDK 27 để biên dịch, vẫn có thể dùng `--release 24` nhằm giới hạn API ở mức Java 24. Nếu chương trình được biên dịch và chạy trên JDK 27 theo mặc định, API vẫn ổn định và không cần `--enable-preview`.

Lịch sử tính năng:

| Phiên bản | JEP | Trạng thái |
| --- | --- | --- |
| Java 22 | JEP 457 | Preview lần đầu |
| Java 23 | JEP 466 | Preview lần thứ hai |
| Java 24 | JEP 484 | Chính thức, không cần bật preview |
| Java 25 trở lên | — | Tiếp tục là API ổn định |

Nếu phải duy trì chương trình chạy trên JDK 23, cần lưu ý Class-File API ở phiên bản đó vẫn là Preview và phải bật preview khi biên dịch lẫn chạy. Với công cụ mới nhắm tới JDK 24 trở lên, hãy dùng API đã final và không sao chép import, chữ ký hoặc ví dụ từ các bản preview cũ mà chưa đối chiếu tài liệu hiện hành.

## Tài liệu tham khảo

- [JEP 457: Class-File API (Preview)](https://openjdk.org/jeps/457) — lần giới thiệu đầu tiên trong Java 22.
- [JEP 466: Class-File API (Second Preview)](https://openjdk.org/jeps/466) — thay đổi của bản preview Java 23.
- [JEP 484: Class-File API](https://openjdk.org/jeps/484) — API được chuẩn hóa trong Java 24.
- [Package `java.lang.classfile` (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/package-summary.html) — mô hình đọc class file, duyệt model và constant pool.
- [ClassFile (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.html) — `of`, `parse`, `verify`, class-file version và các tùy chọn xử lý.
- [ClassModel (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassModel.html) — metadata lớp, trường, phương thức và phiên bản.
- [MethodModel (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/MethodModel.html) — method descriptor, flags và `CodeModel`.
- [CodeModel (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/CodeModel.html) — duyệt instruction và các phần tử của `Code` attribute.
- [InvokeInstruction (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/instruction/InvokeInstruction.html), [FieldInstruction](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/instruction/FieldInstruction.html) và [InvokeDynamicInstruction](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/instruction/InvokeDynamicInstruction.html) — các loại instruction thường dùng khi phân tích tham chiếu.
- [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html) — thông tin phát hành JDK 27 và trạng thái GA.
