# Thực hành: Viết công cụ đọc, sinh và biến đổi class file bằng Class-File API chuẩn

## 1. Bối cảnh, mục tiêu và phiên bản JDK

**Java Class-File API** trong package `java.lang.classfile` cho phép chương trình Java **đọc (parse), tạo (generate), biến đổi (transform) và kiểm tra (verify) nội dung các tệp `.class`** mà không phải tự giải mã từng byte theo định dạng JVM Class File. Từ **Java 24, JEP 484**, API này đã **chuẩn hóa** trong module `java.base`.

Đây là bài thuộc chương **Thực hành tổng hợp Java 24** của học phần `JAVA_VERSION_JAVA24`. Bạn sẽ tự xây một công cụ dòng lệnh nhỏ có tên `ClassTool`, áp dụng cùng lúc **làm việc với bytes và `Path`, immutable class models, builders, transforms, kiểm chứng bytecode và quy trình chạy kiểm thử**. Mục tiêu là học một API có giá trị **trên JDK mới**, không phụ thuộc vào giao diện preview cũ.

Sau bài học, bạn sẽ thực hiện được:

1. Đọc `.class` bằng `ClassFile.of().parse(...)` và báo **internal class name, class-file major/minor version, fields, methods và descriptors**.
2. Sinh một `.class` độc lập bằng `ClassFile.of().build(...)`, `ClassDesc`, `MethodTypeDesc` và `ClassBuilder.withMethodBody(...)`.
3. Sử dụng **`ClassTransform.dropping(...)`** để loại một method được phép loại khỏi class; **không** tự chỉnh constant pool indexes.
4. Kiểm tra bằng `ClassFile.verify(...)` và chạy lớp được sinh bằng `java`/`javap`.
5. Bảo đảm class được sinh có **major version 68 (Java 24)** ngay cả khi tác giả chạy tool dưới JDK mới hơn.
6. Phát hiện thao tác transform nguy hiểm (ví dụ xóa method còn được gọi), ngăn ghi đè ngoài ý muốn và phân biệt **verify class structure** với **test hành vi runtime**.
7. Thiết kế bài kiểm thử dương/âm và tiêu chí nghiệm thu cụ thể cho một công cụ sửa bytecode.

### 1.1. Trạng thái API: preview trước đây, **chuẩn từ Java 24**

| JDK | Trạng thái Class-File API | Cách dùng nên áp dụng hiện nay |
| --- | --- | --- |
| **Java 22 — JEP 457** | Preview lần đầu | Chỉ có ý nghĩa khi nghiên cứu lịch sử API |
| **Java 23 — JEP 466** | Preview lần hai | **Không** lấy ví dụ preview cũ làm mẫu production |
| **Java 24 — JEP 484** | **API chuẩn (finalized)** | Dùng `java.lang.classfile` trực tiếp, **không cần `--enable-preview`** |
| **Java 25–27** | API chuẩn vẫn được cung cấp | Dùng đúng contract của JDK mục tiêu; khi sinh bytecode cho JDK 24, cần chủ động chọn class-file version |

Class-File API **không phải ASM** và không yêu cầu thêm dependency vào project cho ví dụ dưới đây. `java.lang.classfile` nằm trong **`java.base`**, có các package con `attribute`, `constantpool`, `instruction`. Những thư viện khác vẫn có thể phù hợp theo mục đích, nhưng bài này cố ý dùng **API JDK chuẩn**.

**Liên hệ phạm vi module:** Java 24 còn có Stream Gatherers, AOT, cải tiến virtual threads và các khả năng mật mã mới. Công cụ `ClassTool` tập trung riêng vào **cấu trúc class file**; nó không tự đo hiệu năng virtual threads, không bật AOT hay biến một chương trình thành “mật mã hậu lượng tử”. Mỗi tính năng cần API và phép kiểm riêng.

## 2. Kiến thức nền cần biết trước khi sửa `.class`

### 2.1. `.java` khác `.class`

```text
         Java source
          Greeter.java
               |
          javac (compiler)
               |
               v
          Greeter.class
     +-----------------------+
     | magic: 0xCAFEBABE     |
     | version: major/minor  |
     | constant pool         |
     | access flags          |
     | this/super/interfaces |
     | fields                |
     | methods + Code        |
     | attributes            |
     +-----------------------+
               |
        JVM class loading
       linking / verifying
               |
               v
          Java bytecode
            executes
```

Một `.class` lưu **định dạng JVM** (JVMS, chương 4). Nó chứa **constant pool** với các mục chỉ tới tên lớp, field, method, literal và descriptors; cấu trúc **methods** chứa những attributes như `Code`; nhiều thông tin chỉ được đánh giá **khi cần**.

**Class-File API** biểu diễn các thành phần bằng các **model bất biến** (`ClassModel`, `MethodModel`, `CodeModel`, `ClassElement`...) và dựng class mới bằng **builder/transform pipeline**. Phương pháp này tránh phải tự giữ đúng `constant_pool_index`, độ dài nhánh, stack maps, method bytes và nhiều chi tiết thấp tầng khác.

### 2.2. Class-file version không đồng nhất với phiên bản tool

| Java | Major class-file version | Ví dụ |
| --- | ---: | --- |
| Java 21 | 65 | `javac --release 21` |
| Java 22 | 66 | Từ `javac --release 22` |
| Java 23 | 67 | Từ `javac --release 23` |
| **Java 24** | **68** | Đích của bài thực hành |
| Java 25 | 69 | Mặc định của compiler JDK 25 nếu không chỉ định `--release` |
| Java 26 | 70 | Khi tạo bytecode bằng bản JDK tương ứng |
| Java 27 | 71 | Khi tạo bytecode bằng bản JDK tương ứng |

Trong `Class-File API`, **`ClassFile.JAVA_24_VERSION`** có giá trị **68**, và `ClassBuilder.withVersion(major, minor)` quyết định version của class được **sinh mới**. Ở ví dụ, đặt **`withVersion(ClassFile.JAVA_24_VERSION, 0)`** để tạo class Java 24 thông thường, không bật preview.

**Đừng nhầm:** `minor = 65535` đánh dấu **class file dùng preview features** cho một major version phù hợp; nó không cần thiết cho Class-File API chuẩn. Nếu cố lấy class phiên bản **69** (Java 25) rồi chỉ đổi header thành **68**, JVM 24 **không nhất thiết** chạy được: các constant/instructions/API phụ thuộc phiên bản và verification rules có thể khác. Ví dụ của bài sinh bytecode hợp lệ ngay từ đầu, không “đổi nhãn” từ binary tùy ý.

### 2.3. Những loại model thường gặp

| Kiểu | Nhiệm vụ |
| --- | --- |
| `ClassFile` | Context và API `parse`, `build`, `transformClass`, `verify` |
| `ClassModel` | Mô hình bất biến của một `.class` đã đọc |
| `ClassBuilder` | Sinh class: flags, supertype, methods, attributes |
| `MethodModel` | Tên method, descriptor, flags, optional `CodeModel` |
| `CodeBuilder` | Ghi các bytecode instructions đúng thứ tự |
| `ClassTransform` | Chọn **giữ, thay thế hoặc bỏ** class elements |
| `ClassDesc` | Mô tả tượng trưng tên kiểu, ví dụ `java.lang.String` |
| `MethodTypeDesc` | Mô tả tượng trưng descriptor của phương thức |
| `ClassFile.verify(byte[])` | Trả về danh sách `VerifyError` theo khả năng kiểm tra của API |

Đặc biệt, **`ClassModel.thisClass().asInternalName()`** trả tên nội bộ với dấu **`/`**, ví dụ `lab/GeneratedDemo`; `ClassDesc.of("lab.GeneratedDemo")` nhận **binary name** với dấu **`.`**. Nhầm hai cách biểu diễn này là một lỗi phổ biến khi tự thao tác bytecode.

## 3. Đề bài dự án: `ClassTool`

Bạn sẽ tạo **một chương trình CLI** gồm **bốn lệnh**:

| Lệnh | Đầu vào | Kết quả | Kiểm tra chính |
| --- | --- | --- | --- |
| `generate <output.class>` | Đường dẫn tệp output mới | Sinh `lab.GeneratedDemo` có `main` và `debugFlag` | Version 68, method/code hợp lệ |
| `inspect <input.class>` | Đường dẫn tệp có sẵn | In metadata/method names/descriptors | Class file parse được |
| `strip-debug <input.class> <output.class>` | Tệp vừa sinh và output mới | Bỏ method `debugFlag()I`, giữ `main` | Input đúng lớp demo; không còn method debug |
| `verify <input.class>` | Tệp có sẵn | In `VERIFY_OK` hoặc lỗi | `ClassFile.verify` không có lỗi |

### 3.1. Kết quả mong muốn

```text
ClassTool.java
out/
  original/
    lab/
      GeneratedDemo.class      # có <init>, main, debugFlag
  clean/
    lab/
      GeneratedDemo.class      # có <init>, main; KHÔNG có debugFlag
```

Đây là **cấu trúc sau khi người học chạy các lệnh thực hành**, không phải file đã được tạo sẵn. **Tool không có quyền ghi đè tự động**: đường dẫn output mới phải chưa tồn tại. Cả bản gốc và bản biến đổi có **cùng binary class name** (`lab.GeneratedDemo`), nên được đặt ở **hai thư mục classpath khác nhau**, tránh nhầm JVM chọn phiên bản nào.

### 3.2. Hợp đồng của class được sinh

`lab.GeneratedDemo` có:

1. Constructor public `<init>()V` gọi constructor `Object`.
2. `public static void main(String[] args)` in một chuỗi thông báo.
3. `public static int debugFlag()` trả `7` để thực hành xóa method.

**`main` không gọi `debugFlag`**, nên trong **bài mẫu**, bỏ `debugFlag` không làm thay đổi kết quả chạy `main`. Không biến thao tác “xóa method theo tên” thành một general-purpose obfuscator: việc xóa method thực sự được nơi khác gọi sẽ có thể gây `NoSuchMethodError`, `NoSuchMethodException` (khi phản xạ), lỗi framework hoặc phá hợp đồng binary.

## 4. Mã nguồn hoàn chỉnh: `ClassTool.java`

Tạo file **`ClassTool.java`** trong một thư mục thử nghiệm với **JDK 24+**. Chương trình dưới đây chỉ dùng JDK, không cần Gradle/Maven/ASM.

```java
import java.io.IOException;
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.ClassTransform;
import java.lang.classfile.MethodModel;
import java.lang.constant.ClassDesc;
import java.lang.constant.MethodTypeDesc;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.List;

public final class ClassTool {
    private static final ClassFile CF = ClassFile.of();
    private static final String INTERNAL_NAME = "lab/GeneratedDemo";

    private static final ClassDesc OBJECT = ClassDesc.of("java.lang.Object");
    private static final ClassDesc SYSTEM = ClassDesc.of("java.lang.System");
    private static final ClassDesc PRINT_STREAM =
        ClassDesc.of("java.io.PrintStream");

    private static final MethodTypeDesc VOID_METHOD =
        MethodTypeDesc.ofDescriptor("()V");
    private static final MethodTypeDesc MAIN_METHOD =
        MethodTypeDesc.ofDescriptor("([Ljava/lang/String;)V");

    private ClassTool() {}

    // 1) GENERATE: tạo class file Java 24 (major 68), minor 0.
    static byte[] generateBytes() {
        return CF.build(ClassDesc.of("lab.GeneratedDemo"), clb ->
            clb.withVersion(ClassFile.JAVA_24_VERSION, 0)
               .withFlags(ClassFile.ACC_PUBLIC | ClassFile.ACC_SUPER)
               .withMethodBody(
                   "<init>", VOID_METHOD, ClassFile.ACC_PUBLIC,
                   code -> code.aload(0)
                       .invokespecial(OBJECT, "<init>", VOID_METHOD)
                       .return_()
               )
               .withMethodBody(
                   "main", MAIN_METHOD,
                   ClassFile.ACC_PUBLIC | ClassFile.ACC_STATIC,
                   code -> code.getstatic(
                               SYSTEM, "out", PRINT_STREAM
                           )
                       .ldc("Hello from Java 24 Class-File API")
                       .invokevirtual(
                           PRINT_STREAM, "println",
                           MethodTypeDesc.ofDescriptor(
                               "(Ljava/lang/String;)V"
                           )
                       )
                       .return_()
               )
               .withMethodBody(
                   "debugFlag", MethodTypeDesc.ofDescriptor("()I"),
                   ClassFile.ACC_PUBLIC | ClassFile.ACC_STATIC,
                   code -> code.bipush(7).ireturn()
               )
        );
    }

    // 2) READ: parse và liệt kê metadata của file.
    static void inspectBytes(byte[] bytes) {
        ClassModel model = CF.parse(bytes);
        System.out.println("class=" + model.thisClass().asInternalName());
        System.out.println("version=" + model.majorVersion()
            + "." + model.minorVersion());
        System.out.println("fields=" + model.fields().size());
        System.out.println("methods=" + model.methods().size());

        for (MethodModel method : model.methods()) {
            System.out.println("  " + method.methodName().stringValue()
                + method.methodType().stringValue()
                + " code=" + method.code().isPresent());
        }
    }

    // 3) VERIFY: từ chối output có lỗi bytecode đã phát hiện.
    static void verifyBytes(byte[] bytes) {
        List<VerifyError> errors = CF.verify(bytes);
        if (!errors.isEmpty()) {
            for (VerifyError error : errors) {
                System.err.println("VERIFY_ERROR " + error);
            }
            throw new IllegalArgumentException(
                "Class verification failed: " + errors.size() + " error(s)"
            );
        }
        System.out.println("VERIFY_OK");
    }

    // 4) TRANSFORM: chỉ cho phép xóa debugFlag từ class demo đã biết.
    static byte[] stripDebug(byte[] bytes) {
        ClassModel original = CF.parse(bytes);
        if (!INTERNAL_NAME.equals(original.thisClass().asInternalName())) {
            throw new IllegalArgumentException(
                "Only lab/GeneratedDemo is supported by this exercise"
            );
        }

        long count = original.methods().stream()
            .filter(method -> method.methodName().equalsString("debugFlag")
                && method.methodType().equalsString("()I"))
            .count();
        if (count != 1) {
            throw new IllegalArgumentException(
                "Expected exactly one debugFlag()I method, found " + count
            );
        }

        ClassTransform removeDebug = ClassTransform.dropping(
            element -> element instanceof MethodModel method
                && method.methodName().equalsString("debugFlag")
                && method.methodType().equalsString("()I")
        );
        byte[] changed = CF.transformClass(original, removeDebug);

        ClassModel output = CF.parse(changed);
        if (output.majorVersion() != original.majorVersion()
                || output.minorVersion() != original.minorVersion()) {
            throw new IllegalStateException("Class version changed");
        }
        if (output.methods().stream().anyMatch(
                method -> method.methodName().equalsString("debugFlag")
                    && method.methodType().equalsString("()I"))) {
            throw new IllegalStateException("debugFlag was not removed");
        }
        return changed;
    }

    // Chỉ tạo output mới, không âm thầm ghi đè file người học có sẵn.
    private static void writeNew(Path output, byte[] bytes)
            throws IOException {
        Path parent = output.toAbsolutePath().getParent();
        if (parent != null) {
            Files.createDirectories(parent);
        }
        Files.write(output, bytes, StandardOpenOption.CREATE_NEW,
            StandardOpenOption.WRITE);
        System.out.println("WROTE " + output.toAbsolutePath());
    }

    private static void requireArgs(String[] args, int count) {
        if (args.length != count) {
            throw new IllegalArgumentException(
                "Usage: java ClassTool "
                    + "generate <output.class> | inspect <input.class> | "
                    + "strip-debug <input.class> <output.class> | "
                    + "verify <input.class>"
            );
        }
    }

    public static void main(String[] args) throws IOException {
        if (args.length == 0) {
            requireArgs(args, 2); // Tạo hướng dẫn sử dụng.
        }

        switch (args[0]) {
            case "generate" -> {
                requireArgs(args, 2);
                byte[] bytes = generateBytes();
                verifyBytes(bytes);
                writeNew(Path.of(args[1]), bytes);
            }
            case "inspect" -> {
                requireArgs(args, 2);
                inspectBytes(Files.readAllBytes(Path.of(args[1])));
            }
            case "strip-debug" -> {
                requireArgs(args, 3);
                byte[] changed = stripDebug(
                    Files.readAllBytes(Path.of(args[1]))
                );
                verifyBytes(changed);
                writeNew(Path.of(args[2]), changed);
            }
            case "verify" -> {
                requireArgs(args, 2);
                verifyBytes(Files.readAllBytes(Path.of(args[1])));
            }
            default -> throw new IllegalArgumentException(
                "Unknown command: " + args[0]
            );
        }
    }
}
```

### 4.1. Vì sao code này tương thích từ Java 24?

- `ClassFile.of()`, `ClassModel`, `ClassTransform.dropping`, `ClassBuilder.withVersion` và `withMethodBody` có trong **API chuẩn JDK 24**.
- `ClassDesc` / `MethodTypeDesc` là **nominal descriptors** được hỗ trợ chính thức, không phải tự nối raw constant-pool indexes.
- `JAVA_24_VERSION` bằng **68** và `minor = 0` đảm bảo class kết quả không mang “preview class file marker”.
- Các instructions được sinh chỉ dùng `aload`, `invokespecial`, `getstatic`, `ldc`, `invokevirtual`, `bipush`, `ireturn` và `return_` — bytecode chuẩn, không yêu cầu API/runtime Java mới hơn.
- `Files.write(..., CREATE_NEW, WRITE)` bảo vệ output khỏi **ghi đè vô ý**; người học muốn chạy lại phải chọn đường dẫn mới hoặc xóa đúng file demo sau khi xác minh.

**Không khởi chạy lệnh `strip-debug` trên một JAR/library thực tế khi chưa phân tích call graph, reflection, frameworks, attributes, nested classes và binary compatibility.** Tool chỉ cho phép lớp minh họa do chính bài học sinh ra. Trong code production, hãy lưu bản gốc, kiểm thử sau transform và cân nhắc giới hạn đầu vào.

## 5. Thực hành bốn lệnh trên JDK 24 trở lên

### 5.1. Chuẩn bị môi trường

Chọn một **thư mục làm việc riêng**, ví dụ `class-file-lab/`, đặt `ClassTool.java` vào đó. Xác minh:

```bash
java --version
javac --version
javap -help
```

**Yêu cầu:** compiler và runtime của **JDK 24 trở lên**. Không dùng `javac` của JDK 21/22/23 để biên dịch mã nguồn `ClassTool` theo API đã **chuẩn hóa** của Java 24.

Với **JDK 24**:

```bash
javac ClassTool.java
```

Với **JDK 25/26/27**, nếu vẫn muốn chương trình công cụ `ClassTool` chạy được dưới **runtime Java 24**, hãy biên dịch:

```bash
javac --release 24 ClassTool.java
```

`--release 24` khiến **chính `ClassTool.class`** sử dụng API và class-file target Java 24. Trong khi đó, **`withVersion(ClassFile.JAVA_24_VERSION, 0)`** khiến lớp `lab.GeneratedDemo` **do tool sinh ra** có class-file version 68. **Hai việc khác nhau** và đều cần chú ý khi bạn build tool bằng một JDK mới nhưng triển khai tại JDK 24.

Không cần `--enable-preview` cho Class-File API ở Java 24+. Nếu project khác dùng preview language feature, đó là một quyết định riêng và không tự làm cho bytecode Java 24 thông thường trở thành class preview.

### 5.2. Bước 1 — Sinh class file

```bash
java ClassTool generate out/original/lab/GeneratedDemo.class
```

Đầu ra dạng:

```text
VERIFY_OK
WROTE .../out/original/lab/GeneratedDemo.class
```

Tool tạo thư mục `out/original/lab` nếu chưa có, sau đó ghi bytes. Lệnh có **`CREATE_NEW`**, nên nếu đã tạo file này trước đó, chạy lại sẽ báo **`FileAlreadyExistsException`**. Đó là hành vi chủ đích để không ghi đè bản gốc.

**Không chọn đầu ra tùy tiện** kiểu `some/library.jar`: tool đang sinh **một class file đơn**, không tạo một ZIP/JAR. Phần mở rộng `.class` giúp người đọc hiểu đúng định dạng, nhưng Java không kiểm tra định dạng chỉ theo phần mở rộng tên file.

### 5.3. Bước 2 — Đọc và hiển thị cấu trúc

```bash
java ClassTool inspect out/original/lab/GeneratedDemo.class
```

Kết quả dự kiến:

```text
class=lab/GeneratedDemo
version=68.0
fields=0
methods=3
  <init>()V code=true
  main([Ljava/lang/String;)V code=true
  debugFlag()I code=true
```

Đọc từng phần:

- `class=lab/GeneratedDemo`: **internal name** của Java class, dùng dấu `/`.
- `68.0`: class major **68 = Java 24**, minor **0 = không gắn preview marker**.
- `fields=0`: demo không khai báo field riêng. `System.out` mà method `main` tham chiếu là **field của `java.lang.System`**, không phải field của class `lab.GeneratedDemo`.
- `methods=3`: bao gồm **constructor** `<init>`. Constructor có mặt trong `methods` của định dạng class file, không phải “field”.
- `main([Ljava/lang/String;)V`: `[Ljava/lang/String;` là descriptor **mảng `String[]`**, `V` là **void**.
- `debugFlag()I`: `I` là kiểu trả về **`int`**; method có body vì `code=true`.

Để kiểm tra độc lập bằng công cụ JDK cổ điển vẫn hữu ích:

```bash
javap -classpath out/original -p lab.GeneratedDemo
javap -classpath out/original -c lab.GeneratedDemo
```

`javap -p` hiển thị cả methods có quyền truy cập khác; `-c` cho thấy bytecode instructions; `javap -v` giúp phân tích **constant pool, flags, major/minor và attributes** khi cần.

### 5.4. Bước 3 — Chạy class được sinh, không cần source `.java`

```bash
java -cp out/original lab.GeneratedDemo
```

Kết quả:

```text
Hello from Java 24 Class-File API
```

Lưu ý:

- **`-cp out/original`** là **root classpath**, không phải thư mục `out/original/lab`.
- Binary name lúc khởi chạy là **`lab.GeneratedDemo`**, không phải `lab/GeneratedDemo` và không phải đường dẫn `.class`.
- JVM **không cần file `GeneratedDemo.java`**: bytes đã chứa đầy đủ class/method.
- Chạy được trên JVM phù hợp không có nghĩa bytecode được sinh từ input bất kỳ là an toàn. Ví dụ này sử dụng **class do ta chủ động sinh**.

### 5.5. Bước 4 — Biến đổi class file

```bash
java ClassTool strip-debug \
    out/original/lab/GeneratedDemo.class \
    out/clean/lab/GeneratedDemo.class
```

**Chú ý PowerShell:** các lệnh nhiều dòng dùng ký tự `\\` là cú pháp **Bash**, **không phải** continuation của PowerShell. Trên Windows, dùng **một dòng**:

```powershell
java ClassTool strip-debug out/original/lab/GeneratedDemo.class out/clean/lab/GeneratedDemo.class
```

Đầu ra:

```text
VERIFY_OK
WROTE .../out/clean/lab/GeneratedDemo.class
```

Đối chiếu:

```bash
java ClassTool inspect out/clean/lab/GeneratedDemo.class
javap -classpath out/clean -p lab.GeneratedDemo
```

Kết quả của `inspect`:

```text
class=lab/GeneratedDemo
version=68.0
fields=0
methods=2
  <init>()V code=true
  main([Ljava/lang/String;)V code=true
```

Số phương thức giảm từ **3 xuống 2**. `main` và constructor được giữ nguyên. Kết quả **không còn `debugFlag()I`**; đấy là **thay đổi binary API surface**, mặc dù bài mẫu không gọi method này.

### 5.6. Bước 5 — Verify và chạy bản sau transform

```bash
java ClassTool verify out/original/lab/GeneratedDemo.class
java ClassTool verify out/clean/lab/GeneratedDemo.class

java -cp out/clean lab.GeneratedDemo
```

Kết quả dự kiến:

```text
VERIFY_OK
VERIFY_OK
Hello from Java 24 Class-File API
```

**Không bỏ bước chạy bản biến đổi.** `ClassFile.verify(...)` giúp phát hiện nhiều loại lỗi class file, nhưng không bảo đảm mọi dependency đã sẵn sàng, mọi nhánh chạy được, phép gọi reflection còn hợp lệ hoặc ứng dụng tương thích hoàn toàn.

### 5.7. Lệnh kiểm tra đầy đủ theo thứ tự

```bash
# Trong project thực hành mới, với JDK 24+:
javac ClassTool.java
java ClassTool generate out/original/lab/GeneratedDemo.class
java ClassTool inspect out/original/lab/GeneratedDemo.class
java ClassTool verify out/original/lab/GeneratedDemo.class
java -cp out/original lab.GeneratedDemo

java ClassTool strip-debug \
    out/original/lab/GeneratedDemo.class \
    out/clean/lab/GeneratedDemo.class
java ClassTool inspect out/clean/lab/GeneratedDemo.class
java ClassTool verify out/clean/lab/GeneratedDemo.class
java -cp out/clean lab.GeneratedDemo

# Quan sát sự khác nhau về members:
javap -classpath out/original -p lab.GeneratedDemo
javap -classpath out/clean -p lab.GeneratedDemo
```

Nếu dùng **Windows PowerShell**, chạy lệnh `strip-debug` trên một dòng như mục 5.5; các lệnh còn lại tương tự. Nếu một file output đã tồn tại, **không xóa bừa thư mục**: xem chính xác file được sinh bởi bài thực hành, rồi đổi tên output cho lần chạy mới hoặc xóa file demo có chủ đích.

## 6. Phân tích thiết kế: vì sao parse → model → transform → build?

### 6.1. API làm việc với các mô hình bất biến

```text
    input .class bytes
           |
           v
    ClassFile.of().parse(bytes)
           |
           v
       ClassModel
    (immutable view, lazy)
           |
           +---- inspect ----------------------------------+
           |                                               |
           +---- ClassTransform.dropping(...)               |
                        |                                   |
                        v                                   |
               ClassFile.transformClass                      |
                        |                                   |
                        v                                   |
                 new byte[]                                  |
                        |                                   |
                        v                                   |
                ClassFile.verify(...)                        |
                        |                                   |
                        v                                   |
                 write new .class <-------------------------+
```

`ClassModel` là **view bất biến** của class file; `ClassTransform` không “tự sửa bytes trong place” mà điều khiển builder của **class file mới**. Thiết kế đó giúp phép transform tách bạch:

- **Input**: model đã parse, vẫn có thể inspect sau transform.
- **Predicate**: thành phần nào được giữ/bỏ.
- **Output**: bytes mới do builder sinh, có thể verify và ghi riêng.

### 6.2. `ClassTransform.dropping` hoạt động ra sao?

Đoạn trọng tâm:

```java
ClassTransform removeDebug = ClassTransform.dropping(
    element -> element instanceof MethodModel method
        && method.methodName().equalsString("debugFlag")
        && method.methodType().equalsString("()I")
);

byte[] changed = ClassFile.of().transformClass(
    ClassFile.of().parse(originalBytes), removeDebug
);
```

Trong đoạn **minh họa cắt từ hàm** này, `originalBytes` là `byte[]` chứa class hợp lệ đã có. `ClassTransform.dropping(predicate)` chỉ **bỏ những class elements** mà `predicate` trả `true`; các elements khác được **chuyển tiếp** tới builder.

**Tại sao kiểm tra cả method name và descriptor?** Java cho phép **overload methods**. Tìm `debugFlag` theo tên mà bỏ qua chữ ký có thể xóa nhiều overload khác nhau. Class file còn có thể chứa các method tổng hợp (synthetic), bridge methods hoặc mô hình dùng generics; đọc descriptor và flags giúp tránh chỉnh nhầm API.

**Tại sao gọi `equalsString(...)`?** Các tên trong constant pool thường là `Utf8Entry`. Phương thức này có thể so sánh trực tiếp với literal mà không luôn phải tạo `String`, tận dụng cơ chế lazy inflation khi duyệt nhiều class files.

### 6.3. Bỏ một element nghĩa là không gọi `builder.with(element)`

Để thấy `ClassTransform` là một phép “flat map” trên class elements, bạn có thể viết cùng logic bằng lambda:

```java
ClassTransform removeDebug = (builder, element) -> {
    if (element instanceof MethodModel method
            && method.methodName().equalsString("debugFlag")
            && method.methodType().equalsString("()I")) {
        // Không chuyển method sang builder: method bị loại.
        return;
    }
    builder.with(element); // Giữ lại mọi class element khác.
};
```

**Không được quên `builder.with(element)`** cho các elements muốn giữ. Nếu lambda cố ý/nhầm lẫn không chuyển tiếp elements như methods, fields hoặc attributes, output có thể mất những thành phần quan trọng. `ClassTransform.dropping` là lựa chọn **ngắn và ít rủi ro** cho bài tập cụ thể này.

### 6.4. Constant pool và metadata sau transform

Trong mô hình class file, method references, string literals, owner types và descriptors liên quan đến **constant pool**. Builder có thể tái sử dụng/điều chỉnh các entries theo `ConstantPoolSharingOption`. Điều đó có nghĩa:

- **Không** dùng phép so sánh byte-for-byte giữa `original` và `clean` để nói “chỉ xóa đúng vài byte”; layout/indices/constant pool có thể thay đổi.
- **Không** đòi tệp sau transform luôn nhỏ hơn số byte tương ứng với method bị xóa; một số entries có thể còn tồn tại theo chính sách chia sẻ constant pool.
- Nên kiểm tra **ngữ nghĩa class model**, method list, attributes, bytecode verification và hành vi runtime.
- Nếu cần thao tác chính xác với constant pool hoặc custom attributes, đọc Javadoc `java.lang.classfile.constantpool` và `java.lang.classfile.attribute`; tránh tự sửa binary bằng `ByteBuffer.putInt` tại offset đoán được.

### 6.5. Sinh code và quản lý stack maps

Trong `generateBytes`, builder ghi instructions theo chuỗi DSL:

```java
code.getstatic(SYSTEM, "out", PRINT_STREAM)
    .ldc("Hello from Java 24 Class-File API")
    .invokevirtual(PRINT_STREAM, "println",
        MethodTypeDesc.ofDescriptor("(Ljava/lang/String;)V"))
    .return_();
```

Bytecode logic:

```text
getstatic  java/lang/System.out : Ljava/io/PrintStream;
ldc        "Hello from Java 24 Class-File API"
invokevirtual java/io/PrintStream.println(Ljava/lang/String;)V
return
```

Trước lệnh `invokevirtual`, operand stack chứa reference `PrintStream` và `String` phù hợp descriptor. Sau lời gọi `println` (trả `void`), stack lại rỗng trước lệnh `return`. Constructor `<init>` nạp `this` vào stack rồi gọi `Object.<init>()V`; `debugFlag` dùng `bipush(7)` rồi `ireturn`.

Với class phức tạp chứa branching, exceptions, stack maps hoặc local variables, **không thể chèn bytecode tùy tiện** mà bỏ qua verification. Class-File API hỗ trợ builder và các cơ chế tính toán liên quan, nhưng tác giả vẫn phải **hiểu kiểu giá trị trên operand stack, control flow và JVM verification rules**.

## 7. Kiểm thử tự động trong bộ nhớ: không cần file input/output

Trước khi ghi tool vào pipeline xử lý nhiều `.class`, nên có một **known-answer regression test** để kiểm tra kết quả bằng chính `ClassFile` và bằng **JVM class loading**.

Tạo `ClassToolSelfTest.java` **bên cạnh `ClassTool.java`** trong project thực hành:

```java
import java.lang.classfile.ClassFile;

public final class ClassToolSelfTest {
    static class BytesLoader extends ClassLoader {
        Class<?> define(byte[] bytes) {
            return defineClass(null, bytes, 0, bytes.length);
        }
    }

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) throws Exception {
        ClassFile cf = ClassFile.of();
        byte[] before = ClassTool.generateBytes();
        check(cf.verify(before).isEmpty(), "generated bytecode invalid");

        var input = cf.parse(before);
        check(input.majorVersion() == 68, "not a Java 24 class");
        check(input.minorVersion() == 0, "unexpected preview marker");
        check(input.methods().size() == 3, "expected 3 methods");

        Class<?> original = new BytesLoader().define(before);
        check(((Integer) original.getMethod("debugFlag")
            .invoke(null)) == 7, "wrong debug method value");
        original.getMethod("main", String[].class)
            .invoke(null, (Object) new String[0]);

        byte[] after = ClassTool.stripDebug(before);
        check(cf.verify(after).isEmpty(), "transformed bytecode invalid");
        var output = cf.parse(after);
        check(output.majorVersion() == 68, "major version changed");
        check(output.methods().size() == 2, "method count changed badly");
        check(output.methods().stream().noneMatch(
            m -> m.methodName().equalsString("debugFlag")),
            "debug method still present");

        // Dùng classloader riêng vì class cùng binary name nhưng khác bytes.
        Class<?> cleaned = new BytesLoader().define(after);
        try {
            cleaned.getMethod("debugFlag");
            throw new AssertionError("debugFlag was not removed");
        } catch (NoSuchMethodException expected) {
            // Đúng: method không còn trong class sau transform.
        }
        cleaned.getMethod("main", String[].class)
            .invoke(null, (Object) new String[0]);

        try {
            ClassTool.stripDebug(after);
            throw new AssertionError("second stripping should fail");
        } catch (IllegalArgumentException expected) {
            // Đúng: công cụ không im lặng khi không có debugFlag()I.
        }

        System.out.println("ALL_CLASS_TOOL_TESTS_PASSED");
    }
}
```

Chạy:

```bash
javac ClassTool.java ClassToolSelfTest.java
java ClassToolSelfTest
```

Kết quả:

```text
Hello from Java 24 Class-File API
Hello from Java 24 Class-File API
ALL_CLASS_TOOL_TESTS_PASSED
```

Trong ví dụ test, `BytesLoader` cố ý định nghĩa **hai class cùng tên ở hai class loaders khác nhau** để tránh lỗi định nghĩa trùng trong một class loader. **Đây không phải kiến trúc plugin sandbox**: không bao giờ tải class file từ nguồn không tin cậy chỉ để “xem nó có chạy không”. `ClassTool.inspectBytes` và `ClassFile.verify` có thể làm việc **không thực thi class**; chạy một class thực sự phải ở môi trường an toàn có chủ đích.

## 8. Mở rộng nâng cao: chèn lời gọi vào method body bằng `CodeTransform`

Xóa method ở cấp class là dạng transform đơn giản. Class-File API còn hỗ trợ **biến đổi nội dung `Code`** của một method thông qua `CodeTransform` và `ClassTransform.transformingMethodBodies(...)`.

**Bài tập:** chèn một dòng `System.out.println("[instrumented]")` **ở đầu `main`** nhưng vẫn giữ lại toàn bộ instructions cũ. Đừng tự chỉnh raw opcode bytes hoặc tự đoán vị trí trong constant pool.

Tạo file `InstrumentMainDemo.java` **bên cạnh `ClassTool.java`**:

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassTransform;
import java.lang.classfile.CodeBuilder;
import java.lang.classfile.CodeElement;
import java.lang.classfile.CodeTransform;
import java.lang.constant.ClassDesc;
import java.lang.constant.MethodTypeDesc;

public final class InstrumentMainDemo {
    static class BytesLoader extends ClassLoader {
        Class<?> define(byte[] bytes) {
            return defineClass(null, bytes, 0, bytes.length);
        }
    }

    public static void main(String[] args) throws Exception {
        ClassFile cf = ClassFile.of();
        byte[] original = ClassTool.generateBytes();

        CodeTransform addPrefix = new CodeTransform() {
            @Override
            public void atStart(CodeBuilder builder) {
                ClassDesc system = ClassDesc.of("java.lang.System");
                ClassDesc outType = ClassDesc.of("java.io.PrintStream");

                builder.getstatic(system, "out", outType)
                    .ldc("[instrumented]")
                    .invokevirtual(
                        outType, "println",
                        MethodTypeDesc.ofDescriptor(
                            "(Ljava/lang/String;)V"
                        )
                    );
            }

            @Override
            public void accept(CodeBuilder builder, CodeElement element) {
                builder.with(element); // Giữ TOÀN BỘ code elements cũ.
            }
        };

        ClassTransform instrumentMain =
            ClassTransform.transformingMethodBodies(
                method -> method.methodName().equalsString("main")
                    && method.methodType().equalsString(
                        "([Ljava/lang/String;)V"
                    ),
                addPrefix
            );

        byte[] changed = cf.transformClass(
            cf.parse(original), instrumentMain
        );

        if (!cf.verify(changed).isEmpty()) {
            throw new AssertionError("Invalid instrumented class");
        }

        // Chỉ nạp bytecode tin cậy do chính bài tập vừa tạo.
        Class<?> generated = new BytesLoader().define(changed);
        generated.getMethod("main", String[].class)
            .invoke(null, (Object) new String[0]);
    }
}
```

Chạy:

```bash
javac ClassTool.java InstrumentMainDemo.java
java InstrumentMainDemo
```

Kết quả:

```text
[instrumented]
Hello from Java 24 Class-File API
```

### 8.1. Vì sao cách chèn này có ý nghĩa?

- `atStart(CodeBuilder)` bổ sung những **instructions mở đầu** cho stream `Code`.
- `accept(CodeBuilder, CodeElement)` được gọi cho từng code element; `builder.with(element)` giữ lại các element cũ.
- `ClassTransform.transformingMethodBodies(predicate, codeTransform)` chỉ áp dụng cho **method có tên và descriptor phù hợp**. Constructor `<init>` và `debugFlag` không bị đổi.
- `cf.transformClass(...)` tạo bytes mới; `cf.verify(...)` kiểm tra output trước khi dùng.

**Cẩn trọng ở bài toán phức tạp:** chèn code vào đầu method có labels, exception handlers, stack maps, synchronized blocks, constructors, branch targets hoặc metadata debug cần xét **đúng semantics**. `CodeTransform` giúp tổ chức công việc, không tự chứng minh rằng logging không làm lộ secrets, không đổi timing, không gây vòng lặp phụ hoặc không phá contract của ứng dụng.

### 8.2. Khi nào cần `ClassTransform.andThen(...)`?

Khi cần nhiều phép biến đổi, API hỗ trợ **composition**:

```java
// Biến độc lập trong cùng scope (minh họa):
ClassTransform pipeline = removeDebug.andThen(instrumentMain);
byte[] output = ClassFile.of().transformClass(
    ClassFile.of().parse(originalBytes), pipeline
);
```

Trong đó `removeDebug` và `instrumentMain` là các `ClassTransform` được tạo như ở mục 6.2 và 8; `originalBytes` là byte[] class đầu vào. **Đây là đoạn minh họa ngắn, không phải file chương trình hoàn chỉnh.**

`andThen` truyền output elements của transform trước vào transform sau, thường tránh phải tạo intermediate class bytes giữa các bước. Tuy vậy, thứ tự có thể làm thay đổi kết quả — đặc biệt khi hai transforms cùng thêm/bớt methods hoặc sửa code của cùng một method. Ghi rõ thứ tự và kiểm thử end-to-end.

## 9. Kiểm thử âm và các trường hợp mép

Một công cụ biến đổi bytecode cần **fail rõ ràng** khi input sai; không tự ý sinh bytes từ class không hợp lệ hoặc ghi đè artifact của người dùng.

| Tình huống | Kỳ vọng của `ClassTool` | Vì sao quan trọng |
| --- | --- | --- |
| `ClassTool` không có argument | `IllegalArgumentException` hiển thị usage | Không chạy ngầm với đường dẫn mặc định |
| Lệnh không biết, ví dụ `delete-all` | `IllegalArgumentException` | Không nhầm command hay xoá file ngoài ý muốn |
| `generate` vào file đã tồn tại | `FileAlreadyExistsException` | Bảo vệ file gốc |
| `inspect` vào path không tồn tại | `NoSuchFileException` / `IOException` | Xác định đúng lỗi đường dẫn |
| `inspect` vào file không phải `.class` hợp lệ | `IllegalArgumentException` khi parse/truy cập model, hoặc lỗi format | Phân biệt input invalid với thiếu API |
| `strip-debug` trên `java/lang/String` hoặc class khác | `IllegalArgumentException` do class name không khớp | Không sửa nhầm library ngoài phạm vi |
| `strip-debug` lần hai trên output đã clean | `IllegalArgumentException` vì không có `debugFlag()I` | Không silently chấp nhận biến đổi rỗng |
| `verify` trên bytes JVM không chấp nhận | Lỗi từ parse/verify, hoặc danh sách `VerifyError` không rỗng | Ngăn dùng class bị phát hiện lỗi cấu trúc |
| Load `.class` có major lớn hơn JVM | Có thể `UnsupportedClassVersionError` | Tool build được chưa chắc runtime cũ load được |
| Xóa method đang được code khác gọi | Có thể `NoSuchMethodError`, `NoSuchMethodException` hoặc lỗi framework | Không chỉ dựa vào `verify` để kết luận compatibility |

### 9.1. Thử lại lệnh transform trên bản đã clean

Trong thư mục demo đã có cả hai `.class`:

```bash
java ClassTool strip-debug \
    out/clean/lab/GeneratedDemo.class \
    out/clean-again/lab/GeneratedDemo.class
```

Kỳ vọng có thông báo tương đương:

```text
java.lang.IllegalArgumentException:
    Expected exactly one debugFlag()I method, found 0
```

Lỗi xuất hiện **trước khi ghi tệp output mới** vì `stripDebug` kiểm tra số lượng method. Không coi một command “không làm gì” là thành công khi contract yêu cầu **một debug method phải được loại**.

### 9.2. Tự kiểm tra version/preview marker

```bash
javap -v -classpath out/original lab.GeneratedDemo
```

Trong output `javap` tìm:

```text
major version: 68
minor version: 0
```

Nếu thấy **major 69** khi đích là Java 24, hãy kiểm tra đã dùng `ClassFile.JAVA_24_VERSION` trong `ClassBuilder.withVersion` chưa. Nếu thấy **minor 65535**, class đang có **preview marker** và quy tắc tương thích JVM khác. Demo này **không yêu cầu preview**.

### 9.3. Kiểm thử thứ tự lệnh và lỗi output

```text
generate --> verify --> write original
inspect  --> parse --> print
strip    --> parse --> check class/method --> transform --> verify --> write new
verify   --> verify bytes --> print result
```

Chú ý `inspect` trong ví dụ chỉ **parse và đọc metadata**; không tự chạy `verify`. Để kiểm tra toàn diện hơn, nên kết hợp **`inspect` + `verify`** hoặc bổ sung validation chung khi mở input. Trong hệ thống xử lý class file không tin cậy, còn cần **giới hạn dung lượng, timeouts, path constraints, logging, exception boundary** và đánh giá mức tiêu thụ tài nguyên.

## 10. Những bẫy khi mở rộng từ ví dụ sang công cụ thật

### 10.1. Parse là lazy; một tệp hỏng có thể lỗi muộn

Class-File API parse theo mô hình **lazy inflation**: việc gọi `ClassFile.parse(bytes)` có thể tạo `ClassModel` mà **chưa giải mã mọi attribute/constant-pool entry**. Khi bạn gọi `model.methods()`, `method.methodTypeSymbol()`, đọc annotations hoặc duyệt code, một mục sai định dạng có thể mới ném `IllegalArgumentException`.

Vì vậy, **không lấy kết quả “parse() không ném lỗi” làm bằng chứng file hoàn toàn hợp lệ**. Tùy bài toán, gọi `verify`, truy cập phần mình cần và bắt lỗi có chủ đích. Khi xử lý nhiều class files, ghi rõ file nào lỗi và giữ dữ liệu đầu vào nguyên trạng để điều tra.

### 10.2. Class-File API không phải Java decompiler

`inspectBytes` liệt kê tên, descriptor và metadata. Nó **không khôi phục nguồn `.java` nguyên thủy**, tên biến local đã bị loại bỏ, comment hay control flow “đẹp” như code nguồn. Nếu cần xem bytecode, dùng `javap -c -v`; nếu cần decompile, đó là **một bài toán khác** và phải đánh giá pháp lý/bảo mật khi dùng nguồn bên thứ ba.

### 10.3. Không tự động làm việc đúng với mọi JAR

`.jar` là **ZIP container**, có thể chứa:

- Nhiều `.class` thuộc packages khác nhau.
- `module-info.class`, `record`, `sealed` hoặc `nestmate` attributes.
- Multi-release classes trong `META-INF/versions/<release>/...`.
- Resources, metadata service provider và cấu hình framework.
- Chữ ký số (`META-INF/*.SF`, `*.RSA`, `*.EC`) có thể **không còn hợp lệ** sau khi bạn thay class bytes.

**`ClassTool` chỉ xử lý một `.class`**, không phải JAR transformer. Đừng đưa nguyên path `.jar` vào `parse` rồi chờ API tự mở ZIP. Muốn hỗ trợ JAR, phải dùng `JarFile`/`ZipFile` đúng cách, kiểm soát path traversal (Zip Slip), class name/layout, multi-release semantics, signed artifacts và tái đóng gói theo quy trình được phê duyệt.

### 10.4. Rủi ro bảo mật khi tải bytecode

**Rất quan trọng:** đọc/parse `.class` không đồng nghĩa với chạy nó. Chạy `java -cp ...` hoặc gọi `ClassLoader.defineClass(...)` **đưa code vào JVM** và có thể thực thi initializer/methods. **Không chạy file `.class` không tin cậy trên máy làm việc/CI chứa credentials** chỉ để xem nó “có lỗi verifier không”.

`ClassFile.verify` **không phải malware scanner**, sandbox hay chứng minh chương trình không mở network/đọc secrets. Nếu bắt buộc kiểm thử bytecode không tin cậy, cần cô lập tiến trình/container/VM bằng quyền OS và network policy phù hợp; từ **Java 24 Security Manager đã bị vô hiệu hóa vĩnh viễn (JEP 486)** nên không thể dùng policy Security Manager để sandbox cùng JVM.

### 10.5. Binary compatibility sau transform là trách nhiệm của bạn

Loại một method có thể phá:

- **Direct invocation** từ class khác.
- Reflection như `getMethod("debugFlag")`.
- Framework tìm methods theo annotation, name, descriptor hoặc convention.
- Service providers, serialization hooks, generated proxies, method handles.
- Debugging/monitoring tools dựa vào method name hoặc line-number attributes.

Với class minh họa, **`main` không dùng `debugFlag`**, nên output vẫn chạy. Trong production, cần **call-graph/binary-compatibility analysis, integration tests và kiểm tra JAR consumers**, không chỉ một test method count.

### 10.6. Tài nguyên và an toàn khi ghi file

Code mẫu dùng `Files.readAllBytes(...)`, thích hợp với file demo nhỏ nhưng không giới hạn kích thước. Nếu nhận upload, cần:

1. Giới hạn kích thước file và tổng bytecode trong một batch.
2. Không cho người dùng kiểm soát output path tùy ý vượt thư mục được phép; chuẩn hóa path, kiểm tra symlink và quyền OS.
3. Sử dụng **temporary file + atomic move** nếu cần giao dịch cập nhật artifact trong workflow production, với điều kiện filesystem hỗ trợ.
4. Không sửa JDK installed modules hoặc classes của ứng dụng đang chạy bằng file overwrite.
5. Log class name, version, digest hash, transform rule và kết quả verification; không log secrets nhúng trong bytecode/constant pool nếu không cần.
6. Không dùng `ClassLoader` cho input chưa tin cậy chỉ để kiểm tra metadata.

**CREATE_NEW** là lựa chọn bảo vệ phù hợp trong bài mẫu nhưng không phải cơ chế transaction hay file-lock toàn diện. Có thể cần thiết kế quyền thao tác file chặt hơn khi ứng dụng phục vụ nhiều người dùng.

## 11. Khi nào chọn Class-File API, `javap` hoặc công cụ khác?

| Mục tiêu | Công cụ/phương án |
| --- | --- |
| Đọc nhanh flags, descriptors, bytecode của một class | `javap -v`, `javap -c`, `javap -p` |
| Phân tích nhiều classes bằng code Java | `ClassFile.parse(...)` + `ClassModel` |
| Sinh một class mới từ symbolic descriptors | `ClassFile.build(...)` và builders |
| Loại/thay thế một class/method/code element | `ClassTransform`, `MethodTransform`, `CodeTransform` |
| Xác minh class file trước khi phân phối | `ClassFile.verify(...)` **cộng với** JVM/runtime tests |
| Di trú source Java và refactor mức AST | Java compiler/tree API, IDE hoặc static analysis phù hợp |
| Phân tích JAR dependencies, classes missing | `jdeps` và build dependency tooling |
| Quan sát hoạt động của JVM đang chạy | JFR, `jcmd`, logs, metrics; **khác** với công cụ sửa class file |

Class-File API có thể hỗ trợ instrumentation tại build time hoặc khi tạo code, nhưng **nó không tự ghi lại JFR events** và không thay thế các công cụ observability runtime. Đặt đúng câu hỏi: *muốn biến đổi artifact trước khi chạy, hay muốn quan sát JVM khi nó đang chạy?*

## 12. Nghiệm thu và quy trình kiểm thử CI

### 12.1. Bảng kiểm tra tính đúng

| ID | Bài test | Kết quả bắt buộc |
| --- | --- | --- |
| **T01** | `generateBytes()` trả bytes hợp lệ | `verify` trả danh sách rỗng |
| **T02** | Parse class vừa sinh | Internal name đúng `lab/GeneratedDemo` |
| **T03** | Kiểm tra version | `major=68`, `minor=0` |
| **T04** | Kiểm tra members | Có `<init>()V`, `main([Ljava/lang/String;)V`, `debugFlag()I` |
| **T05** | Chạy `main` bản gốc | In `Hello from Java 24 Class-File API` |
| **T06** | `stripDebug` | Không còn `debugFlag()I`, methods từ 3 → 2 |
| **T07** | Verify bản sau transform | Không có `VerifyError` từ `ClassFile.verify` |
| **T08** | Chạy `main` bản clean | In cùng thông báo như bản gốc |
| **T09** | Tìm `debugFlag` bản clean bằng reflection | `NoSuchMethodException` |
| **T10** | Strip lần hai | `IllegalArgumentException`, không tạo output mới |
| **T11** | Ghi output trùng path | `FileAlreadyExistsException`, giữ nguyên bytes gốc |
| **T12** | Dùng runtime Java 24 | Class có major 68 chạy được nếu code/API dependency tương thích |

Nếu chỉ có JDK 25/26/27, bạn có thể kiểm **T01–T11** trên JDK hiện hành, nhưng **không khẳng định đã chứng minh T12** khi chưa chạy thử với một runtime Java 24 thực. Ngược lại, khi **thực sự dùng JDK 24** để chạy tool và lớp được sinh, đó là phép kiểm tích hợp đúng mốc phiên bản học phần.

### 12.2. CI cần làm rõ ba loại điều kiện

```text
                   source ClassTool.java
                           |
                  javac --release 24
                           |
                      ClassTool.class
                           |
                      tool smoke test
                           |
            +--------------+---------------+
            |                              |
       generate bytes                 strip-debug
            |                              |
      major/minor=68.0                methods=2
            |                              |
           verify ------------------------ verify
            |                              |
         JVM load/run ------------------ JVM load/run
            |                              |
            +----------- PASS -------------+
```

- **Compile target:** `javac --release 24` xác nhận tool không vô tình gọi API chỉ xuất hiện sau Java 24.
- **Class-file target:** `withVersion(ClassFile.JAVA_24_VERSION, 0)` xác nhận bytes do tool sinh mang major đúng.
- **Runtime verification:** chạy `ClassToolSelfTest` và smoke test trên Java 24 thực nếu đây là môi trường triển khai hỗ trợ.

Ngoài ba lớp trên, CI của sản phẩm cần kiểm thử dependencies, bytecode load, classpath/module-path, security và khả năng nâng cấp JDK. **Không dựa vào riêng `javap` hoặc chỉ so kích thước bytes**.

## 13. Bài tập tự luyện và tiêu chí đánh giá

### Bài 1 — Đọc một file do `javac` sinh

Tự viết một lớp nhỏ:

```java
public class BasicCalculator {
    public static int add(int a, int b) {
        return a + b;
    }
}
```

Biên dịch trong **project bài tập riêng**:

```bash
javac --release 24 BasicCalculator.java
java ClassTool inspect BasicCalculator.class
```

**Câu hỏi:** `ClassTool.inspect` hiển thị class name, version, method descriptors và `code=true` như thế nào?

**Đáp án gợi ý:** tên class là `BasicCalculator`; class-file version **68.0**; có constructor `<init>()V` (do `javac` sinh nếu bạn không khai báo constructor) và method `add(II)I`. Mã `add` nhận **2 int** và trả **int**, không phải `()I`.

### Bài 2 — Thêm một method mới bằng builder

Thay phần `generateBytes()` để sinh thêm:

```java
// Thêm vào chuỗi clb.withMethodBody(...) của chương trình bài tập:
.withMethodBody(
    "answer", MethodTypeDesc.ofDescriptor("()I"),
    ClassFile.ACC_PUBLIC | ClassFile.ACC_STATIC,
    code -> code.bipush(42).ireturn()
)
```

**Yêu cầu nghiệm thu:** `inspect` phải có `answer()I`, `verify` pass và gọi `answer` bằng reflection trả `42`. Lưu ý `CodeBuilder.bipush` nhận một signed byte immediate trong khoảng `-128..127`; thử `200` sẽ cần chiến lược khác, ví dụ `sipush(200)`.

### Bài 3 — Đổi method bị loại

Tạo một method `debugText()Ljava/lang/String;` trong class được sinh, rồi sửa `ClassTransform.dropping` để chỉ bỏ `debugText` và **giữ nguyên `debugFlag()I`**.

**Yêu cầu:** predicate phải kiểm tra cả **name** và **descriptor**. Bài test phải xác nhận số lượng methods và kết quả chạy `main`.

### Bài 4 — Thử giới hạn API

Đưa một tệp text `hello.txt` vào `ClassTool.inspect`. Hãy phân biệt:

- Lỗi file không tồn tại.
- Lỗi nội dung không phải class file hợp lệ.
- Lỗi class có major vượt quá khả năng của JVM/tool.

**Gợi ý:** `Files.readAllBytes` có thể ném `IOException`; `ClassFile.parse` hoặc accessor có thể ném `IllegalArgumentException` do dữ liệu sai. Khi **load để chạy**, class version quá mới có thể ném `UnsupportedClassVersionError`. Không viết một `catch (Exception ignored)` để che mọi nguyên nhân.

### Bài 5 — Tự chứng minh Class-File API không phải sandbox

`ClassFile.verify` cho output rỗng nhưng class vẫn có `main` gọi `System.out.println`. Điều đó nói gì?

**Đáp án:** verifier kiểm tra các điều kiện cấu trúc/bytecode; nó **không đánh giá mục đích của ứng dụng**, không cấm I/O hợp lệ và không thay thế OS isolation. Class được verify vẫn có thể thực hiện các thao tác cho phép đối với Java process khi nó được chạy.

### Bài 6 — Hai class loaders với cùng binary name

Trong `ClassToolSelfTest`, vì sao dùng hai instance của `BytesLoader` để nạp **hai phiên bản khác nhau** của `lab.GeneratedDemo`?

**Đáp án:** trong một `ClassLoader`, một class được định danh bởi **(binary name, defining loader)**. Định nghĩa cùng một binary name hai lần trong cùng loader là lỗi linkage; dùng loaders khác nhau cho phép so sánh hai phiên bản để thử nghiệm mà không cần ghi class file.

### Bài 7 — Instrumentation

Sửa `InstrumentMainDemo` để in:

```text
[instrumented] lab.GeneratedDemo.main
Hello from Java 24 Class-File API
```

Sau đó thử áp dụng `ClassTransform.transformingMethodBodies` cho **tất cả** methods có `Code`. Vì sao cần xác định rõ method nào được phép thêm prefix?

**Gợi ý:** constructor, static initializer, native/abstract methods, exception handlers và các vị trí cần có stack constraints khác nhau. Thêm code tuỳ tiện có thể làm sai bytecode, ảnh hưởng performance, logging semantics hoặc làm lộ dữ liệu.

### Bài 8 — Bản clean có còn tương thích mọi ứng dụng?

Một class khác gọi `lab.GeneratedDemo.debugFlag()`. Sau khi bạn xóa method, `ClassFile.verify` của `GeneratedDemo` vẫn trả danh sách rỗng. Lần chạy có thể gặp lỗi gì?

**Đáp án:** tại điểm JVM resolve/execute callsite có thể gặp **`NoSuchMethodError`**; code dùng reflection có thể gặp **`NoSuchMethodException`**. Verify của **một class đơn** không thay thế phân tích binary compatibility của **toàn ứng dụng**.

### Bài 9 — Target Java 24 trên JDK 25+

Team chạy công cụ bằng **JDK 25** và thấy:

```text
ClassTool.class: major 69
lab/GeneratedDemo.class: major 68
```

Có mâu thuẫn không? Làm sao khiến tool tự chạy được trên runtime **Java 24**?

**Đáp án:** không mâu thuẫn. `ClassTool.class` là output của `javac`, còn `lab.GeneratedDemo.class` là output của `ClassFile.build`. Biên dịch tool bằng `javac --release 24 ClassTool.java` (trên JDK có hỗ trợ target 24), đồng thời tiếp tục dùng `withVersion(ClassFile.JAVA_24_VERSION,0)` cho generated class. Kiểm tra dependencies/API và smoke test với runtime Java 24 thật.

### Bài 10 — Thiết kế JAR transformer an toàn

Nếu muốn nâng `ClassTool` để xử lý một JAR nhiều class, hãy nêu:

1. Cách duyệt entries và phân biệt `.class` với resources.
2. Cách đối chiếu path bên trong ZIP với `thisClass().asInternalName()`.
3. Cách xử lý `META-INF/versions/...` của **multi-release JAR**.
4. Cách kiểm soát output size, duplicate entries và **Zip Slip**.
5. Cách xử lý JAR có chữ ký số và quy trình ký lại nếu cần.
6. Cách kiểm tra không phá method references, annotations, frameworks và module metadata.
7. Cách chứng minh mỗi output pass verifier và tích hợp test.

**Gợi ý:** thiết kế là bài phân tích, **không** tự ý viết/sửa JAR đã ký của một thư viện trong deployment thật. Các công đoạn signing, SBOM, provenance và cập nhật dependencies phải được kiểm soát bởi pipeline xây dựng.

### 13.1. Thang điểm gợi ý cho một bài nộp

| Hạng mục | Điểm tối đa | Tiêu chí |
| --- | ---: | --- |
| **Đọc/inspect** | 20 | Tên, version, method descriptors đúng; xử lý file lỗi rõ ràng |
| **Sinh class** | 20 | Binary name chuẩn, major 68, main/constructor hoạt động |
| **Transform** | 20 | Chỉ bỏ `debugFlag()I`, giữ lại main và version |
| **Verify/test** | 20 | `verify`, runtime run, negative tests và automated test đầy đủ |
| **An toàn và tài liệu** | 10 | Không ghi đè, không load untrusted bytes, giải thích phạm vi |
| **Nâng cao** | 10 | `CodeTransform` hoặc pipeline có test và giới hạn được giải thích |
| **Tổng** | **100** | Có thể nghiệm thu độc lập dựa vào T01–T12 |

## 14. Checklist trước khi dùng Class-File API trong một hệ thống thực tế

```text
[ ] Sử dụng JDK 24+; java.lang.classfile là standard API, không cần preview
[ ] Chọn target class-file major/minor phù hợp runtime đích
[ ] Parse input bằng ClassFile.of().parse(...) thay vì sửa raw indexes
[ ] Kiểm tra input size/path và class identity trước khi transform
[ ] Duyệt ClassModel/MethodModel, phân biệt binary name và internal name
[ ] Dùng MethodTypeDesc và ClassDesc thay vì tự nối descriptor sai
[ ] ClassTransform giữ đúng các elements không cần thay đổi
[ ] Nếu drop method: kiểm tra usages, overloads, reflection, ABI
[ ] Nếu thay Code: kiểm tra stack maps, branches và exception handlers
[ ] ClassFile.verify(output) không có lỗi
[ ] Chạy end-to-end tests trên đúng JDK/runtime/provider mục tiêu
[ ] Không dùng ClassLoader để thử bytecode chưa tin cậy trong JVM chính
[ ] Bảo vệ output paths và không âm thầm overwrite artifacts
[ ] Đánh giá signed JAR, multi-release JAR, JPMS, record/nest attributes
[ ] Giữ bản gốc và log transform rule/provenance để rollback
[ ] Đọc release notes/Javadoc khi nâng từ Java 24 sang JDK 25–27
```

## 15. Tài liệu chính thức

- [OpenJDK JEP 484 — Class-File API](https://openjdk.org/jeps/484): **chuẩn hóa API trong Java 24**, mục tiêu đọc/sinh/transform class file.
- [Oracle JDK 24 — `java.lang.classfile`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/package-summary.html): mô hình immutable, lazy parsing, transformations, attributes, examples.
- [Oracle JDK 24 — `ClassFile`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassFile.html): `parse`, `build`, `transformClass`, `verify`, phiên bản `JAVA_24_VERSION`.
- [Oracle JDK 24 — `ClassModel`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassModel.html): `thisClass`, `majorVersion`/`minorVersion`, `methods` và `fields`.
- [Oracle JDK 24 — `ClassBuilder`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassBuilder.html): `withVersion`, `withFlags`, `withMethodBody`.
- [Oracle JDK 24 — `CodeBuilder`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/CodeBuilder.html): bytecode instruction builders, `getstatic`, `invokevirtual`, `bipush`, `return_`.
- [Oracle JDK 24 — `ClassTransform`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassTransform.html) và [`CodeTransform`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/CodeTransform.html): `dropping`, `transformingMethodBodies`, composition.
- [Oracle JDK 24 — `java.lang.classfile.constantpool`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/constantpool/package-summary.html): constant pool entries và lưu ý lazy inflation.
- [Oracle JDK 24 — `java.lang.classfile.attribute`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/attribute/package-summary.html): thuộc tính được đọc/bảo toàn/biến đổi.
- [Oracle — JVM Specification Java SE 24, Chapter 4](https://docs.oracle.com/javase/specs/jvms/se24/html/jvms-4.html): cấu trúc `.class`, constant pool, methods, attributes và binary format.
- [Oracle JDK 24 — `javap` tool](https://docs.oracle.com/en/java/javase/24/docs/specs/man/javap.html): công cụ kiểm tra compiled class, flags, disassembly và constant pool.
- [Oracle JDK 27 — `java.lang.classfile`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/package-summary.html): đối chiếu API chuẩn trên JDK mới, kiểm tra các additions/chú thích `Since` trước khi dùng cho code target Java 24.
- [OpenJDK JEP 457 — Class-File API (Preview)](https://openjdk.org/jeps/457) và [JEP 466 — Second Preview](https://openjdk.org/jeps/466): **chỉ để hiểu lịch sử** trước khi API chuẩn hóa, không phải cách khởi chạy đề xuất hiện nay.
- [OpenJDK JEP 486 — Permanently Disable the Security Manager](https://openjdk.org/jeps/486): lý do không thể dựa vào Security Manager để cô lập bytecode không tin cậy trên Java 24+.

**Tổng kết:** Từ **Java 24**, `java.lang.classfile` là **API chuẩn** để **parse → inspect → build → transform → verify** class files mà không cần một bytecode library bên ngoài. Trong bài thực hành, `ClassTool` tạo một `lab.GeneratedDemo` với **major 68**, đọc tên/method descriptors, xóa đúng `debugFlag()I` qua `ClassTransform.dropping`, kiểm tra bằng `ClassFile.verify` và chạy cả hai phiên bản để chứng minh `main` vẫn hoạt động. `CodeTransform` cho phép mở rộng sang instrument method bodies. **Kiểm chứng bytes hợp lệ không thay thế security sandbox hay regression tests**; khi áp dụng cho hệ thống thật phải bảo toàn binary compatibility, metadata, target Java version và provenance của artifact.
