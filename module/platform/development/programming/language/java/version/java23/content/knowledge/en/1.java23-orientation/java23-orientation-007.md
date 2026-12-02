# Quan hệ giữa class file, trình biên dịch và mã sinh động

> **Chương:** Định hướng Java 23 · **Module:** `JAVA_VERSION_JAVA23` · **Cập nhật:** 29/11/2026.  
> Bài học đặt **class file** vào đúng vị trí giữa **mã nguồn Java, trình biên dịch, bộ nạp lớp (class loader) và JVM**, rồi giải thích cách các framework **sinh mã trong lúc chạy**. Java 23 là cột mốc quan trọng vì **JEP 466 — Class-File API (Second Preview)**; tuy nhiên **từ JDK 24, JEP 484 đã chuẩn hóa API này**, và nó tiếp tục có mặt ở JDK 25–27. Vì vậy, ví dụ thực hành chính dùng **API chuẩn của JDK 24+**, không dựa vào cú pháp preview Java 23 đã thay đổi.

## 1. Một sơ đồ cho toàn bộ vòng đời mã Java

Một chương trình Java có thể bắt đầu từ file `.java`, nhưng JVM **không thực thi trực tiếp source Java**. Trình biên dịch `javac` biến source thành **class file** gồm bytecode và metadata theo *Java Virtual Machine Specification (JVMS)*; khi chạy, JVM nạp và liên kết lớp, kiểm tra tính hợp lệ rồi thực thi bằng interpreter/JIT theo nhu cầu.

```mermaid
flowchart TD
    A["Source .java"] --> B["javac / JavaCompiler"]
    B --> C[".class: header, constant pool, members, Code, attributes"]
    D["Class-File API hoặc bytecode framework"] --> C
    E["Proxy/lambda/metaprogramming runtime"] --> F["Generated class bytes hoặc các dạng liên kết động"]
    F --> G["JVM class definition/linkage"]
    C --> G
    G --> H["Verify, prepare, resolve, initialize"]
    H --> I["Interpreter + JIT/AOT runtime strategies"]
    I --> J["Machine instructions thực thi"]
```

**Bốn điểm không được trộn lẫn:**

1. **`javac` là *source compiler***: Java source → JVM bytecode cùng class-file metadata.
2. **`.class` là định dạng nhị phân, không phải process**: nó có thể được ghi trên đĩa/JAR, đọc từ mạng hoặc sinh thành một `byte[]` trong RAM.
3. **Class loader/`Lookup` định nghĩa lớp**: JVM nhận byte[] ở dạng class-file hợp lệ, xác định danh tính lớp theo **tên + defining class loader** (và ràng buộc module/runtime package), thực hiện các bước linkage cần thiết.
4. **JIT là trình biên dịch bên trong JVM**: tối ưu bytecode/mã thực thi tại runtime để tạo **mã máy**, **không mặc định tạo một file `.class` mới**, cũng không thay `javac` hoặc Class-File API.

**Định nghĩa dùng xuyên suốt bài:** “mã sinh động” (*dynamically generated code*) là mã hoặc lớp mới được tạo khi chương trình đang chạy (hoặc bởi công cụ/framework tạo mã), chẳng hạn một proxy class, một hidden class hay class file byte[] mới. **Gọi method qua reflection** hoặc **JIT tối ưu method đã có** không tự động được coi là cùng loại thao tác “sinh class file”.

Ví dụ sử dụng trong thực tế: framework DI/AOP tạo proxy, ORM tạo accessor, serializer tạo helper, language runtime sinh bytecode và agent instrument classes. Cũng có thư viện chỉ dùng reflection/method handles, **không cần tạo class riêng** cho mỗi lời gọi.

## 2. Bài học từ Java 23 vẫn áp dụng ở Java hiện đại

| Release | Class-File API | Điều nên làm cuối 2026 |
| --- | --- | --- |
| **JDK 22 — JEP 457** | Preview đầu tiên | Chỉ đọc như lịch sử thiết kế |
| **JDK 23 — JEP 466** | **Second Preview** trong `java.lang.classfile` | Hiểu model/transform, **không copy nguyên hướng dẫn preview** để làm hệ thống mới |
| **JDK 24 — JEP 484** | **Final API**, chuẩn trong `java.base` | Mốc bắt đầu dùng API chuẩn, **không cần `--enable-preview`** |
| **JDK 25 LTS** | Tiếp tục hỗ trợ API chuẩn | Đích thích hợp khi muốn vòng đời hỗ trợ LTS và các API từ 24 |
| **JDK 26–27** | API chuẩn tiếp tục phát triển theo class-file format | Đọc **Javadoc theo đúng JDK đang chạy**, test class version, generated stack maps và agents |
| **JDK 28** | Chưa GA vào 29/11/2026 | Không khẳng định tính năng đang thử ở early-access đã phát hành chính thức |

**JEP 466 được giới thiệu quanh Java 23 nhưng không còn là trạng thái cuối.** Trên JDK 23, người thử nghiệm phải biên dịch/chạy preview API với các flags preview của release tương ứng. Trên **JDK 24–27**, `java.lang.classfile` là API **chuẩn**, không cần preview flag.

**Điều còn bền vững từ JEP 466:** mô hình **element → model → builder → transform**, các entities bất biến, đọc class file theo cấu trúc, lazy parsing và khả năng đọc/ghi class files theo định dạng JVM mới mà không tự quản lý toàn bộ constant-pool offsets. Chi tiết API có thể đã được chỉnh từ preview; lấy **Javadoc final** làm nguồn biên dịch.

**Đừng nhầm với JEP 467 — Markdown Documentation Comments:** Java 23 cũng đưa cú pháp Javadoc Markdown `///`, nhưng đó là **cú pháp comment/documentation trong source**, không phải một class-file format mới, không phải mã bytecode sinh động. Tệp tài liệu do `javadoc` tạo ra khác với output `.class` của `javac`.

Nguồn: [Oracle JDK 23 Preview API List](https://docs.oracle.com/en/java/javase/23/docs/api/preview-list.html), [Oracle JDK 23 Class-File API](https://docs.oracle.com/en/java/javase/23/vm/class-file-api.html), [JEP 466](https://openjdk.org/jeps/466), [JEP 484](https://openjdk.org/jeps/484), [JEP 467](https://openjdk.org/jeps/467).

## 3. Class file chứa những gì?

Một `.class` bắt đầu bằng **magic bytes `CA FE BA BE`**, tiếp theo là **minor_version** và **major_version** rồi các cấu trúc theo JVMS:

| Thành phần | Mô tả | Vai trò khi biên dịch/sinh mã |
| --- | --- | --- |
| **Magic + version** | `0xCAFEBABE` và major/minor | JVM quyết định có hiểu class-file format/preview version không |
| **Constant pool** | UTF-8 strings, tên class, method/field references, literals, method handles, dynamic constants… | Bytecode thường tham chiếu entries bằng index thay vì nhúng mọi tên trực tiếp |
| **Access flags** | `public`, `final`, `interface`, `abstract`… | Quy định loại class, mức truy cập và constraints |
| **`this_class` / `super_class`** | Danh tính class và superclass | Kiểm tra inheritance, phân giải symbols |
| **Interfaces, fields, methods** | Descriptors, signatures và flags | Định nghĩa API nhị phân thực thi, không phải source text |
| **`Code` attribute** | Bytecode instructions, operand stack/local slots, exception table… | Nội dung JVM interpreter/JIT thực thi với methods có code |
| **`StackMapTable` và attributes khác** | Verification frames, annotations, nestmates, records, modules, bootstrap methods, debug info… | Cần giữ/generate chính xác khi transform bytecode |
| **Debug metadata (nếu có)** | LineNumberTable, SourceFile, LocalVariableTable… | Hỗ trợ stack traces và debugger; không phải lúc nào cũng có |

**Không phải mọi method có `Code`:** method `abstract` hoặc `native` không có Java bytecode body tương ứng trong class file. Annotation processor có thể tạo source hoặc resource, nhưng mọi class Java cuối cùng vẫn được nạp theo quy tắc class-file/JVM (trừ những cơ chế đặc thù khác không phải Java class).

### 3.1. Major version không phải semantic version của thư viện

Theo bảng `class` file versions của **JVMS 27**:

| Java release | Class-file major | Ví dụ |
| --- | ---: | --- |
| Java 17 | **61** | Build `--release 17` |
| Java 21 | **65** | Build `--release 21` |
| **Java 23** | **67** | `javac --release 23`, không dùng preview |
| Java 24 | **68** | `javac --release 24` |
| Java 25 | **69** | `javac --release 25` |
| Java 26 | **70** | `javac --release 26` |
| **Java 27** | **71** | `javac --release 27` |

Quy tắc rất quan trọng: **JVM mới thường nạp được class files không-preview từ JDK cũ**, nhưng **JVM cũ không nạp được class-file major cao hơn mức hỗ trợ**. Ví dụ, Java 23 runtime không thể nạp `71.0` sinh bởi Java 27; sẽ thấy `UnsupportedClassVersionError`. Trong một project nhiều JDK, bytecode version của **dependency** cũng phải nằm trong giới hạn, không chỉ class `main`.

### 3.2. Minor version 65535 đánh dấu preview class files

Từ các release hỗ trợ preview, `minor_version = 65535` có ý nghĩa đặc biệt. Một class file **`67.65535`** từ Java 23 preview **không phải** class file `67.0` thông thường:

- Nó chỉ có thể được nạp trong **JVM Java 23** khi preview của **đúng Java 23** được cho phép.
- Một JVM Java 24/25/27 **không nạp được classfile preview của Java 23** chỉ vì chạy `--enable-preview` trên bản mới.
- Không tự đặt minor 65535 để “thử code mới”; sinh file thường ở `minor=0` nếu không thực sự dùng preview features.

Điểm này đặc biệt quan trọng với framework sinh bytecode: **generator phải quyết định target major/minor** theo runtime nhỏ nhất muốn hỗ trợ, không cứ chạy generator trên JDK 27 là mọi JVM cũ sẽ chấp nhận output.

Nguồn: [JVMS 27 — Mục 4.1, The class File Format](https://docs.oracle.com/javase/specs/jvms/se27/html/jvms-4.html), [JVMS 27 — Introduction and Class File Versions](https://docs.oracle.com/javase/specs/jvms/se27/html/jvms-1.html), [Oracle JDK 27 ClassFile Javadoc](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.html).

## 4. Mã nguồn → class file: `javac` thực hiện việc gì?

Ví dụ đơn giản, tạo `HelloClass.java`:

```java
public final class HelloClass {
    public static String greet(String who) {
        return "Xin chào, " + who;
    }

    public static void main(String[] args) {
        System.out.println(greet("Java"));
    }
}
```

Dùng JDK **27** hoặc **25** làm trình biên dịch, nhưng chủ ý nhắm **Java 23** bằng `--release`:

```bash
java -version
javac -version
mkdir -p out
javac --release 23 -d out HelloClass.java

# Inspect headers/constant pool/method bytecode:
javap -verbose -classpath out HelloClass
javap -c -p -classpath out HelloClass

# Chạy bằng JVM tương thích classfile 67.0:
java -cp out HelloClass
```

Kết quả kỳ vọng gồm:

```text
major version: 67
minor version: 0
Xin chào, Java
```

Trong output `javap -c`, phép cộng chuỗi có thể hiện dưới dạng **`invokedynamic`** và `BootstrapMethods` thay vì một chuỗi lời gọi `StringBuilder` rõ ràng. Đây là ví dụ tốt của **class file biểu đạt dynamic linkage**, nhưng `javap` chỉ **giải mã/hiển thị** bytecode, nó không tự sinh mã hoặc thực thi `greet`.

### 4.1. `--release` ràng buộc cái gì?

`javac --release 23` nhắm:

- Cú pháp/ngữ nghĩa của Java release đó.
- Tập Java SE **public APIs** có trong release đích.
- Class-file major tương ứng (`67`).

Nó **không** tự hạ cấp mọi dependency third-party, không chuyển các API ngoài chuẩn về bản cũ, không biến code đã biên dịch cho `71` thành `67` và không chứng minh mọi tính năng runtime hoạt động như trên JDK 23. Cần test **trên JVM thật** của release nhỏ nhất mà ứng dụng hỗ trợ.

**Phân biệt source compatibility và binary compatibility:** cùng source có thể cần biên dịch lại sau khi API đổi; cùng `.class` có thể thất bại `NoSuchMethodError`/`NoClassDefFoundError` nếu dependency runtime khác, dù major version hợp lệ. Class-file format compatibility không đủ để chứng minh khả năng vận hành.

### 4.2. `javadoc` là đường đầu ra riêng

Java 23 hỗ trợ Javadoc Markdown `///` (JEP 467):

```java
/// Một hàm cộng không có side effect.
///
/// @param a số hạng đầu
/// @param b số hạng sau
/// @return tổng hai số hạng
public final class MathDoc {
    public static int sum(int a, int b) {
        return a + b;
    }
}
```

Chú thích Markdown giúp **công cụ tạo tài liệu** xử lý nội dung trình bày, nhưng **không biến Markdown thành bytecode**. Compiler tạo `MathDoc.class` từ declarations/bodies, trong khi `javadoc` đọc source/documentation để tạo trang API. Mối quan hệ chính của bài vẫn là **class file ↔ compiler ↔ JVM/codegen**.

## 5. Sau biên dịch: nạp lớp, liên kết và JIT không phải cùng một thao tác

JVM tiếp nhận class-file bytes từ các nguồn: classpath/module path/JAR, class loader tùy chỉnh, một `Lookup.defineClass`, hidden classes hoặc công cụ sinh class động. Từ đó có ba giai đoạn lớn theo **JVMS Chương 5**:

```mermaid
flowchart TD
    A["ClassFile bytes hợp lệ"] --> B["Load / define class"]
    B --> C["Link: verify + prepare + resolve"]
    C --> D["Initialize khi điều kiện kích hoạt"]
    D --> E["Interpreter chạy bytecode"]
    E --> F["JIT tối ưu hot methods"]
    F --> G["Machine code/native instructions"]
```

**Loading:** JVM tạo representation `Class<?>` từ class file và định danh bằng **binary name + defining loader** cho các lớp thông thường. Cùng tên `com.example.Widget` nhưng do hai class loaders khác nhau định nghĩa có thể là **hai loại không tương thích**.

**Verification:** JVM kiểm tra constraints class-file/bytecode như stack typing, control flow, accessibility và nhiều điều kiện khác. Một file có magic/version đúng **vẫn có thể** bị `ClassFormatError` hoặc `VerifyError`.

**Preparation:** cấp phát/đặt trạng thái mặc định cho các static fields theo rules JVM; **khác** với chạy source initializer/`<clinit>`.

**Resolution:** đổi một số symbolic references thành direct references; không nhất thiết resolve mọi thứ tại một thời điểm. Một ứng dụng có thể lỗi `NoSuchMethodError` **chỉ khi một đường gọi được dùng**.

**Initialization:** chạy class initialization methods như `<clinit>` khi được kích hoạt theo Java rules. Nó có thể xảy ra **sau** khi `Class<?>` đã tồn tại.

**Execution:** bytecode có thể do interpreter thực thi; hot paths có thể được **JIT** biên dịch thành mã máy. JIT compilation là một kỹ thuật VM, **không có nghĩa công cụ phát hành một file `.class` khác**. AOT/CDS/runtime image trong các bản JDK mới là nhóm cơ chế tối ưu startup/deployment, cũng không thay cách khai báo class-file format.

### 5.1. Lỗi tại các bước khác nhau

| Giai đoạn | Ví dụ lỗi | Điều cần kiểm tra |
| --- | --- | --- |
| Tạo source/compile | `javac` báo type mismatch, symbol not found | JLS, `--release`, classpath/module path |
| Đọc classfile | `ClassFormatError` | Header, constant pool, attributes, format malformed |
| Version check | `UnsupportedClassVersionError` | Major/minor vs JVM version, preview rules |
| Bytecode verification | `VerifyError` | Operand stack/local slots, stack maps, branches, descriptors |
| Binary linkage | `NoClassDefFoundError`, `NoSuchMethodError`, `IllegalAccessError` | Dependency graph, loader identity, API compatibility, modules |
| Class initialization | `ExceptionInInitializerError` | Static initializer, configuration, native load, dependency side effects |
| Method execution | Exceptions nghiệp vụ, timeouts, CPU/GC pressure | Runtime behavior, locks, I/O, JFR, GC logs |
| Dynamic class definition | `IllegalAccessException`, `LinkageError`, `IllegalArgumentException` | Lookup privileges, package/module, duplicate class names |

**Không** xử lý tất cả các lỗi này bằng cách “bật preview” hoặc “thêm thư viện ASM”. Phải biết file/bytecode đã được tạo, lúc nào JVM nạp nó và giai đoạn nào bị từ chối.

## 6. Có nhiều cách sinh/chọn mã khi đang chạy

| Cơ chế | Input chính | Output/hiệu ứng | Khi dùng |
| --- | --- | --- | --- |
| **`javac` (CLI)** | Java source files | `.class` trên filesystem | Build thông thường |
| **`javax.tools.JavaCompiler`** | Java source + compiler options | `.class` qua `JavaFileManager` (file hoặc memory) | Code generation từ nguồn Java có kiểm soát |
| **Class-File API chuẩn (JDK 24+)** | Class-file model/bytecode instructions | `byte[]` / `.class`, transform existing class | Framework/agents/bytecode tooling |
| **ASM/Byte Buddy (third-party)** | DSL/method interceptors/bytecode models | Generated/transformed class bytes | Framework đã quản lý integration/compatibility; kiểm tra phiên bản |
| **`java.lang.reflect.Proxy`** | Interfaces + InvocationHandler | JVM tạo/cached proxy class và object | Proxy interface đơn giản, log/authorization wrappers |
| **`LambdaMetafactory` / `invokedynamic`** | Call-site/bootstrap + handles | Dynamic call-site linkage; runtime có thể tạo hidden classes | Lambda implementation/linkage; không nên tự viết class file nếu không cần |
| **`MethodHandles.Lookup.defineClass`** | Class-file byte[] | Ordinary class trong package/loader được phép | Dynamic class có danh tính thông thường |
| **`Lookup.defineHiddenClass`** | Class-file byte[] | Hidden class không tìm qua tên thông thường | Framework-generated implementation, lifecycle thích hợp |
| **`java.lang.instrument`** | Existing class bytes + transform | New/transformed bytes trước khi define hoặc redefine/retransform | Tracing, instrumentation, agents |
| **JIT compiler (JVM)** | Hot bytecode và VM profiling | Native machine code trong runtime | Tối ưu execution, **không phải application codegen API** |

**Quy tắc chọn:** Nếu bài toán chỉ cần đổi cách gọi một method, **reflection/method handles/proxy** có thể đủ. Nếu cần sinh **cấu trúc class/method mới**, Class-File API hoặc library bytecode là lựa chọn rõ hơn. Nếu cần biên dịch một biểu thức do **người dùng nhập**, hãy coi nó là **thực thi code không tin cậy**, không mặc nhiên dùng JavaCompiler trong cùng JVM.

### 6.1. Một khác biệt thường bị bỏ sót: compile-time codegen

Annotation processors, công cụ build sinh nguồn Java, MapStruct-style mappers hay công cụ sinh REST clients ở **build time** cũng là code generation, nhưng chúng **không nhất thiết** là *runtime dynamic code generation*. Source được sinh trước, sau đó `javac` biên dịch bình thường. Những công cụ này dễ kiểm thử/diff/packaging hơn nhưng mất tính linh hoạt tạo class khi service đang chạy.

Trong Java 23, quy trình tự động annotation processing cũng có thay đổi mặc định so với các bản cũ; đừng thiết kế pipeline dựa vào processor được **tự kích hoạt ngầm** khi nâng JDK. Khai báo processors tường minh và kiểm tra nguồn code được sinh trong build theo hướng dẫn toolchain của JDK đang dùng.

## 7. Demo thứ nhất: gọi trình biên dịch Java ngay trong ứng dụng

`JavaCompiler` có từ lâu, **không phải tính năng mới của Java 23**, nhưng nó thể hiện rõ nhánh **“source mới → class file → class loader”**. Ví dụ sau sinh một source **cố định, do chương trình kiểm soát**, biên dịch bằng system compiler rồi nạp qua `URLClassLoader`. **Không dùng ví dụ để thực thi source do user không tin cậy gửi.**

Tạo `RuntimeSourceCompilerDemo.java`:

```java
import javax.tools.JavaCompiler;
import javax.tools.ToolProvider;
import java.net.URL;
import java.net.URLClassLoader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public final class RuntimeSourceCompilerDemo {
    public static void main(String[] args) throws Exception {
        // Cần runtime image có jdk.compiler, thường là bản JDK đầy đủ.
        JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
        if (compiler == null) {
            throw new IllegalStateException(
                    "Không có system Java compiler (kiểm tra jdk.compiler)");
        }

        Path work = Files.createTempDirectory("trusted-java-compile-");
        Path source = work.resolve("DynamicGreeting.java");
        Files.writeString(source,
                "public class DynamicGreeting {"
              + " public static String greet() { return \"Hello from runtime javac\"; }"
              + " }",
                StandardCharsets.UTF_8);

        int exit = compiler.run(null, System.out, System.err,
                "--release", "23",
                "-d", work.toString(),
                source.toString());
        if (exit != 0) {
            throw new IllegalStateException("Compiler failed, exit=" + exit);
        }

        try (URLClassLoader loader = new URLClassLoader(
                new URL[] {work.toUri().toURL()},
                RuntimeSourceCompilerDemo.class.getClassLoader())) {
            Class<?> type = Class.forName("DynamicGreeting", true, loader);
            String greeting = (String) type.getMethod("greet").invoke(null);
            System.out.println(greeting);
        }

        // Demo giữ lại thư mục để người học có thể javap; trong production
        // cần quản lý cleanup, quyền filesystem và giới hạn dung lượng.
        System.out.println("Generated class: " + work.resolve("DynamicGreeting.class"));
    }
}
```

Chạy trên JDK **24+**, lý tưởng **JDK 25 LTS hoặc JDK 27**, có module `jdk.compiler`:

```bash
javac RuntimeSourceCompilerDemo.java
java RuntimeSourceCompilerDemo
```

Kỳ vọng in `Hello from runtime javac` và đường dẫn `DynamicGreeting.class`. Vì `--release 23`, generated class có **major 67** (không preview). Có thể kiểm tra:

```bash
javap -verbose /path/to/DynamicGreeting.class
```

**Tại sao đây là “biên dịch động”?** Compiler được chạy *khi ứng dụng đã chạy*, chuyển chuỗi source được kiểm soát thành class file. Sau đó `URLClassLoader` tạo class từ tệp. Không có JIT hay `ClassFile.of().build` trong bước tạo bytecode này.

### 7.1. Rủi ro vận hành

- `ToolProvider.getSystemJavaCompiler()` có thể trả **`null`** nếu runtime image không có compiler implementation; API facade ở module `java.compiler`, implementation compiler ở `jdk.compiler`.
- Mỗi compilation có overhead (parse, type attribution, classpath/JAR scanning, I/O); không dùng mỗi HTTP request khi chưa có cache, isolation và capacity planning.
- `URLClassLoader.close()` giải phóng tài nguyên loader có thể giải phóng, nhưng **không buộc class unload** ngay nếu các `Class<?>`/objects/threads còn reachable.
- Tệp tạm có thể chứa source/bytecode và được tạo trong filesystem; dùng directory có quyền giới hạn, cleanup và quota.
- **Không chạy source của client** trong JVM service production; code có thể truy cập file/network/process native theo quyền ứng dụng. Security Manager **đã bị vô hiệu hóa vĩnh viễn từ JDK 24**. Isolation phải dùng process/OS sandbox thực sự.
- `--release 23` giới hạn Java SE APIs của source; nó không xác minh nội dung là an toàn hoặc chống injection.

### 7.2. Khi nào không cần JavaCompiler?

Nếu chỉ cần một wrapper hoặc callback theo interface, `java.lang.reflect.Proxy` có thể gọn hơn. Nếu source được sinh từ template cố định mà biến thiên chỉ là dữ liệu, có thể **dùng tham số và ordinary Java methods** thay vì sinh lại class. Nếu thực sự cần phát bytecode hiệu quả và tránh runtime compiler dependency, xem Class-File API chuẩn ở phần tiếp theo.

## 8. Demo thứ hai: Class-File API sinh `byte[]` và định nghĩa hidden class

Từ **Java 24 trở lên**, thư viện chuẩn `java.lang.classfile` hỗ trợ ba thao tác chính:

- **Parse:** `ClassFile.of().parse(bytes)` trả `ClassModel` đại diện cấu trúc class file.
- **Build:** `ClassFile.of().build(classDesc, builder -> ...)` tạo **class-file bytes**.
- **Transform:** `ClassFile.of().transformClass(model, transform)` tạo bytes khác theo `ClassTransform`.

Các model/elements chủ yếu là **immutable**, builder xây dựng nội dung thành output, API trì hoãn một phần parsing khi có thể. Người viết framework không cần tự chỉnh offsets/constant-pool references từng byte.

**Quan trọng:** Class-File API **không tự định nghĩa lớp trong JVM**. Nó tạo/đọc/biến đổi **bytes**. Để thực thi, cần một cơ chế **class definition** có quyền thích hợp, chẳng hạn `MethodHandles.Lookup.defineClass`, `defineHiddenClass` hoặc `ClassLoader.defineClass`.

### 8.1. Ví dụ Java 24+: `ClassFile.of().build` + `defineHiddenClass`

Tạo `ClassFileGenerationDemo.java`, giữ trong **unnamed package** để class sinh ra và caller `MethodHandles.lookup()` thuộc cùng package:

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.constant.ClassDesc;
import java.lang.constant.ConstantDescs;
import java.lang.constant.MethodTypeDesc;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

public final class ClassFileGenerationDemo {
    public static void main(String[] args) throws Throwable {
        // BƯỚC 1: sinh class có static int answer(), không có Java source.
        byte[] bytes = ClassFile.of().build(
                ClassDesc.of("GeneratedAnswer"),
                cb -> cb.withFlags(ClassFile.ACC_PUBLIC)
                        .withSuperclass(ConstantDescs.CD_Object)
                        .withMethodBody(
                                "answer",
                                MethodTypeDesc.of(ConstantDescs.CD_int),
                                ClassFile.ACC_PUBLIC | ClassFile.ACC_STATIC,
                                code -> code.bipush(42).ireturn()));

        // BƯỚC 2: parse lại class-file bytes và xác minh format.
        ClassFile classFile = ClassFile.of();
        ClassModel model = classFile.parse(bytes);
        System.out.println("major=" + model.majorVersion());
        System.out.println("minor=" + model.minorVersion());
        System.out.println("methods=" + model.methods().size());
        if (!classFile.verify(bytes).isEmpty()) {
            throw new IllegalStateException("Generated bytecode không hợp lệ");
        }

        // BƯỚC 3: JVM define/link hidden class, cùng package với caller.
        MethodHandles.Lookup hidden =
                MethodHandles.lookup().defineHiddenClass(bytes, true);
        Class<?> generated = hidden.lookupClass();

        // BƯỚC 4: gọi method sinh ra qua handle được access-check.
        int result = (int) hidden.findStatic(
                generated, "answer", MethodType.methodType(int.class))
                .invokeExact();

        System.out.println("hidden=" + generated.isHidden());
        System.out.println("answer=" + result);
    }
}
```

Chạy bằng **JDK 24/25/27**, không cần `--enable-preview`:

```bash
javac ClassFileGenerationDemo.java
java ClassFileGenerationDemo
```

Kỳ vọng:

```text
major=<major do JDK đang chạy tạo ra, chẳng hạn 69 trên JDK 25>
minor=0
methods=1
hidden=true
answer=42
```

**Giải thích:**

1. `ClassDesc.of("GeneratedAnswer")` mô tả tên class; `withFlags` và `withSuperclass` định nghĩa access/superclass.
2. `withMethodBody("answer", ...)` tạo `public static int answer()`, descriptor `()I`. `bipush(42)` đẩy 42 lên operand stack, `ireturn` trả `int`.
3. `ClassFile.of().parse`/`verify` đọc/kiểm tra classfile. **Verify không thay toàn bộ bước JVM linking**, và một class hợp lệ về bytecode vẫn có thể gây lỗi hoặc thực hiện điều nguy hiểm khi chạy.
4. `Lookup.defineHiddenClass` mới biến bytes thành hidden class trong JVM. `ClassFile.of().build` chỉ tạo bytes, **không load class**.
5. `findStatic`/`invokeExact` là dynamic method invocation tới mã đã sinh.

**Không tạo constructor** vì ví dụ chỉ cần static method. Nếu dùng instance, generator phải sinh constructor `<init>` có lời gọi `Object.<init>` hợp lệ và quản lý initialization/visibility đúng.

### 8.2. Sinh classfile tương thích Java 23 bằng API chuẩn trên JDK mới

Generator chạy trên **JDK 27** có thể yêu cầu classfile version thấp hơn **nếu nội dung thật sự tương thích release đích**:

```java
// Bên trong handler của ClassFile.of().build(...):
cb.withVersion(ClassFile.JAVA_23_VERSION, 0);  // major 67, minor 0
```

Điều này **chỉ đổi classfile version của output**, **không** biến `java.lang.classfile` final của generator thành API final có mặt trên **JDK 23**. Công cụ phát bytecode chạy JDK 25/27 có thể tạo ordinary classfile `67.0` cho một app còn dùng Java 23 nếu không tham chiếu API/classfile features mới hơn; phải test trên JVM đích thật.

**Tuyệt đối không đặt minor `65535`** để “bật tương thích”: đây là preview marker gắn với một Java release nhất định, khiến class không chạy trên runtime ở release khác.

### 8.3. Parse → transform → build có ý nghĩa gì?

Đối với bytecode instrumentation hoặc migration, có thể biến đổi `ClassModel` thành classfile mới:

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.ClassTransform;

// Phương thức này phải nằm bên trong một class Java.
static byte[] roundTrip(byte[] oldBytes) {
    ClassFile engine = ClassFile.of();
    ClassModel source = engine.parse(oldBytes);
    return engine.transformClass(source, ClassTransform.ACCEPT_ALL);
}
```

`ClassTransform.ACCEPT_ALL` là transform pass-through để làm quen mô hình. **Không bảo đảm byte-for-byte giống input**: constant pool, attributes hoặc layout có thể được dựng lại. Instrumentation thực sự cần test **stack maps, method descriptors, exception handlers, labels, initialization order** và các ràng buộc JVM; classfile parse được không đồng nghĩa bytecode mới chạy đúng.

Nguồn: [JDK 27 ClassFile](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.html), [ClassBuilder](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassBuilder.html), [CodeBuilder](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/CodeBuilder.html), [`java.lang.classfile` package guide](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/package-summary.html).

## 9. Ordinary class, hidden class và class-loader identity

`MethodHandles.Lookup.defineClass(byte[])` định nghĩa một **ordinary class** trong cùng runtime package/defining loader/protection domain với lookup class, nếu có quyền `PACKAGE`:

```java
// Chỉ minh họa: bytes phải cùng package với lớp tạo lookup,
// và binary name chưa được define bởi loader này.
Class<?> ordinary = java.lang.invoke.MethodHandles.lookup()
        .defineClass(classBytes);
```

**Không thể** gọi lại `defineClass` với cùng binary name trong cùng defining loader để “ghi đè class cũ”; thường sẽ có `LinkageError`. Nếu framework cần nhiều generated implementations, quản lý unique names, loaders hoặc dùng hidden classes phù hợp.

`Lookup.defineHiddenClass` tạo class không được tìm theo binary name thông thường. Nó có thể được unload khi không còn references phù hợp, tùy `STRONG` option và lifecycle. Hidden class vẫn **bị verify/link/access checks**, không phải vùng chạy mã bí mật.

| Câu hỏi | Ordinary class | Hidden class |
| --- | --- | --- |
| Tìm bằng `Class.forName` như lớp thường? | Có thể, theo loader và visibility | **Không** theo lookup bằng binary name thường |
| Có identity theo tên + loader? | Có | Identity hidden riêng |
| Cơ chế define | `ClassLoader.defineClass` / `Lookup.defineClass` | `Lookup.defineHiddenClass` |
| Có thể unloading? | Khi loader và references đủ điều kiện | Linh hoạt hơn, tùy `STRONG` và reachability |
| Dùng làm public API type? | Có thể | Thường không phù hợp |
| Có phải sandbox? | **Không** | **Không** |

### 9.1. Hai class cùng tên chưa chắc là cùng loại

`com.example.Entity` do defining loader A tạo khác `com.example.Entity` do loader B tạo, dù bytes giống nhau. Các dấu hiệu thực tế:

- `ClassCastException` dù stack trace cùng class name.
- `ServiceLoader` không tìm thấy provider dù JAR hiện diện.
- Method handle/reflective cast không cùng type identity.
- Plugin gặp `LinkageError` vì duplicate definitions.

**Class identity liên quan đến defining class loader**, còn module rules bổ sung kiểm soát accessibility. **Không** coi cùng package/module name là bằng chứng type identity giống nhau. Với plugin, cần interface/shared API được định nghĩa bởi loader chung và ranh giới dữ liệu hợp lệ.

## 10. Demo thứ ba: Dynamic Proxy — codegen do JDK quản lý

`java.lang.reflect.Proxy` là API ổn định đã có từ lâu, còn dùng trên JDK 24–27. Nó tạo hoặc tái sử dụng một proxy class thực hiện **các interfaces** đã cho, rồi chuyển calls vào một `InvocationHandler`.

Tạo `DynamicProxyDemo.java`:

```java
import java.lang.reflect.Proxy;

public final class DynamicProxyDemo {
    public interface Greeting {
        String hello(String name);
    }

    public static void main(String[] args) {
        Greeting proxy = (Greeting) Proxy.newProxyInstance(
                Greeting.class.getClassLoader(),
                new Class<?>[] { Greeting.class },
                (self, method, arguments) -> {
                    if (method.getDeclaringClass() == Object.class) {
                        return switch (method.getName()) {
                            case "toString" -> "GreetingProxy";
                            case "hashCode" -> System.identityHashCode(self);
                            case "equals" -> self == arguments[0];
                            default -> throw new UnsupportedOperationException();
                        };
                    }
                    if (method.getName().equals("hello")) {
                        return "Xin chào, " + arguments[0];
                    }
                    throw new UnsupportedOperationException(method.getName());
                });

        System.out.println(proxy.hello("Java"));
        System.out.println("proxy type=" + proxy.getClass().getName());
        System.out.println("isProxy=" + Proxy.isProxyClass(proxy.getClass()));
    }
}
```

```bash
javac DynamicProxyDemo.java
java DynamicProxyDemo
```

Kỳ vọng `Xin chào, Java` và `isProxy=true`. **Không** cần `JavaCompiler`, Class-File API hoặc ASM trong code của ứng dụng; JDK chịu trách nhiệm xây/lưu cache proxy class. Mỗi lần gọi `hello` **không** tạo một class mới.

**Khi dùng:** AOP/interface wrappers, RPC/client stubs, logging/tracing/authorization decorators. **Giới hạn:** Java `Proxy` tạo proxy cho interfaces, **không** mặc nhiên subclass arbitrary concrete class. `InvocationHandler` phải xử lý đúng `equals/hashCode/toString` và method contracts; nó không tự cho phép access tới private members ngoài JPMS.

## 11. Lambda, method handles và `invokedynamic`: liên kết động không đồng nghĩa tạo source

Xét lambda:

```java
import java.util.function.IntUnaryOperator;

public final class LambdaLinkageDemo {
    public static void main(String[] args) {
        int base = 3;
        IntUnaryOperator addBase = x -> x + base;
        System.out.println(addBase.applyAsInt(7)); // 10
    }
}
```

`javac` có thể phát ra `invokedynamic` call site cho lambda. `LambdaMetafactory`/bootstrap machinery liên kết call site tới implementation, JVM có thể tạo hidden classes theo chiến lược runtime. **Không có contract** rằng một file `$$Lambda$...class` được ghi ra đĩa, hay mỗi lambda tạo class mới trên từng lời gọi. `invokedynamic` còn dùng cho cơ chế khác như string concatenation.

Mặt khác, `MethodHandles.Lookup` có thể gọi method **đã tồn tại**, hoàn toàn không cần sinh class file mới:

```java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

public final class MethodHandleDemo {
    public static int twice(int input) {
        return input * 2;
    }

    public static void main(String[] args) throws Throwable {
        MethodHandle handle = MethodHandles.lookup().findStatic(
                MethodHandleDemo.class, "twice",
                MethodType.methodType(int.class, int.class));
        int result = (int) handle.invokeExact(21);
        System.out.println(result); // 42
    }
}
```

**Đó là dynamic method resolution/invocation, không phải Class-File API build.** `Lookup` làm access checks phù hợp khi tạo handles; quyền tạo handle không đồng nghĩa được phép define class ở mọi package hay lách module encapsulation.

**JIT** cũng là bước khác: nó tối ưu hot bytecode thành mã máy dựa trên profiling, **không tự biến source Java thành class-file bytes** hoặc bảo đảm một `.class` mới được lưu. Đừng đưa JIT vào bảng đo “generated classes” của framework.

## 12. Instrumentation agents: class bytes biến đổi khi nào?

`java.lang.instrument.Instrumentation` và `ClassFileTransformer` cho phép agents nhận class bytes và trả về **bytes đã biến đổi** khi JVM chuẩn bị định nghĩa lớp, hoặc trong các trường hợp retransform/redefine được phép.

```mermaid
flowchart LR
    A["Classpath/JAR/generator"] --> B["Class-file bytes"]
    B --> C["ClassFileTransformer / Class-File API"]
    C --> D["Transformed class bytes"]
    D --> E["JVM define, verify, link"]
    E --> F["Interpreter/JIT execution"]
```

**Ba thời điểm khác nhau:**

- **Build-time weaving** thay JAR/classes trong pipeline trước deploy.
- **Load-time transformation** sửa bytes lúc một class được load/define lần đầu.
- **Retransform/redefine** áp dụng một số thay đổi lên class đã loaded, chịu constraints của JVM/Instrumentation, **không** cho tự ý thêm mọi fields/methods vào schema của class hiện hữu.

Agent order, retransformation support, package/module access, method body stack maps và tác động lên startup/latency cần kiểm thử trên **đúng JDK major/build**. **Không** dùng `jdk.internal.org.objectweb.asm` như một thư viện public ổn định; nếu phụ thuộc ASM/Byte Buddy, chọn phiên bản hỗ trợ classfile major hiện tại và kiểm thử.

**Không coi mọi thư viện ASM/Byte Buddy là “lỗi thời”** chỉ vì JDK có Class-File API. Các frameworks còn cung cấp integrations, DSL, caching và agent tooling mà classfile builder chuẩn không tự thay thế toàn bộ.

Nguồn: [JDK 27 Instrumentation API](https://docs.oracle.com/en/java/javase/27/docs/api/java.instrument/java/lang/instrument/package-summary.html), [JDK 27 Class-File API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/package-summary.html).

## 13. An toàn: class-file hợp lệ vẫn có thể là mã không tin cậy

Class generation là **khả năng thực thi code**, không phải sandbox. User gửi Java source/`.class` rồi server compile/define/run trong JVM chính có thể truy cập file/network/process với quyền process đó.

| Rủi ro | Kịch bản | Biện pháp |
| --- | --- | --- |
| **Untrusted source/code** | User gửi source, service `JavaCompiler` rồi chạy | Không thực thi trong cùng JVM; dùng worker process/OS sandbox |
| **Class-file injection** | Plugin tải bytes không có provenance | Check signed artifacts, checksum/SBOM, trusted registry |
| **Bytecode sai semantics** | Stack map/descriptor/exception handler sai | `ClassFile.verify` + test load/link và negative tests |
| **DoS** | Compile mỗi request, vòng lặp vô hạn, class churn | Rate limits, CPU/RAM/time quotas, cache và isolation |
| **Class loader leak** | Giữ `Class<?>`, thread, static cache, loaders | Quan sát Metaspace/class unloading, lifecycle rõ |
| **Module access bypass** | Thêm `--add-opens` rộng cho code chưa tin cậy | Tôn trọng JPMS; quyền mở module là quyết định review |
| **Agent supply chain** | Agent/plugin có quyền rewrite nhiều classes | Pin/check vendor artifacts, hạn chế attach/load |
| **Native access/Unsafe** | Generated code gọi JNI/FFM hoặc Unsafe | Tuân thủ JEP 472/498, không cố lách JVM integrity gates |

**Từ JDK 24, Security Manager bị vô hiệu hóa vĩnh viễn (JEP 486).** Không thể dùng `java.policy` để khôi phục sandbox cho source do user upload. ClassLoader, hidden class, `Proxy`, `ClassFile.verify` cũng **không thay thế** isolation bằng process/container với user OS quyền tối thiểu, filesystem/network restrictions và resource quotas.

**Verifier không phải malware scanner.** Một class file hợp lệ về instruction typing vẫn có thể cố ý xóa file, đánh cắp dữ liệu hoặc chạy vô hạn nếu process cho phép.

## 14. Ma trận lựa chọn cơ chế hiện hành

| Nhu cầu | Hướng ưu tiên | Khi nào đổi hướng |
| --- | --- | --- |
| Build ứng dụng Java thường | `javac` qua Maven/Gradle + `--release` | Không cần compiler trong production runtime |
| Sinh source trong CI | Annotation processor/build-time generator | Nếu input chỉ có lúc runtime |
| Generate code theo source **tin cậy** lúc chạy | `JavaCompiler` + `JavaFileManager` | Khi compiler image/overhead không phù hợp |
| Đọc/biến đổi class bytes | **Class-File API chuẩn JDK 24+** | Nếu công cụ phải chạy trên JDK cũ hơn, cân nhắc maintained library |
| Sinh class helper không có source | `ClassFile.of().build` + `Lookup` | Nếu handler/proxy API đã giải quyết được |
| Wrapper cho interfaces | `java.lang.reflect.Proxy` | Nếu cần subclass concrete classes |
| Dynamic invocation method có sẵn | `MethodHandles.Lookup` | Không cần class declaration mới |
| Lambdas/callbacks | Ordinary lambdas/method references | Không cần tự làm `invokedynamic` bootstrap |
| Instrumentation | `java.lang.instrument` + Class-File API/maintained Byte Buddy | Ràng buộc agent/attach/retransform |
| Optimizing hot code | JIT/VM profiling | Không phải code-generation API của ứng dụng |
| Chạy plugin không tin cậy | Process sandbox + hợp đồng IPC | Không dùng hidden class như sandbox |

**Quy tắc:** chọn **abstraction cao nhất** giải quyết đúng bài toán, tránh tự sinh bytecode cho tác vụ chỉ cần interface proxy hoặc một hàm Java thông thường.

## 15. Chẩn đoán và quan sát trên JDK hiện hành

Khi sinh classes động, chi phí không chỉ là tạo `byte[]`: còn có parsing, verify/link, class init, first-call JIT, classloader/Metaspace, GC và memory áp lực. Theo dõi:

- **Generation latency**: thời gian từ input model/source đến classfile bytes.
- **Definition/linkage latency**: define, verification và symbol resolution.
- **First-call latency**: initialization, bootstrap và JIT warm-up.
- **Steady-state**: throughput, p95/p99 request latency, CPU, queue length.
- **Class churn**: generated class count, loaded/unloaded classes, loader retention.
- **Memory**: Metaspace, code cache, heap, RSS và cgroup memory.
- **Correctness/security**: kết quả gọi method, authentication/authorization, module access và side effects.

Công cụ:

```bash
javap -c -p -verbose -classpath out HelloClass
jcmd -l
jcmd <PID> VM.classloaders
jcmd <PID> VM.classloader_stats
jcmd <PID> GC.heap_info
java -Xlog:help
java -Xlog:class+load=info,class+unload=info,gc*=info -jar app.jar
```

`jcmd` yêu cầu quyền phù hợp và có thể không attach được trong mọi container; `-Xlog:class+load` có log volume lớn nên cần rotation. JFR class-loading/compilation events có thể hữu ích nhưng tùy `.jfc` settings/threshold; “0 event” không chứng minh “0 class sinh”.

| Lỗi | Nguyên nhân | Bước xác minh |
| --- | --- | --- |
| `UnsupportedClassVersionError` | Classfile major/minor không hợp JVM | `javap -verbose`, `--release`, preview marker |
| `ClassFormatError` | Malformed constant pool/attributes/header | `ClassFile.parse/verify`, inspect bytes |
| `VerifyError` | Stack maps/operand stack/control-flow sai | Disassemble `javap -c -v`, sửa generator |
| `NoSuchMethodError` | Runtime API khác compile-time API | Dependencies, loaders, artifacts |
| `NoClassDefFoundError` | Missing class hoặc failed class initialization | Xem cause và module path |
| `IllegalAccessError` / `IllegalAccessException` | JPMS/package/Lookup quyền không hợp lệ | Package/defining loader/exports/opens |
| Duplicate class `LinkageError` | Same binary name trong same loader | Unique names hoặc hidden class |
| `ClassCastException` với cùng class name | Khác defining class loader | Shared interface loader và mapping |
| `ToolProvider.getSystemJavaCompiler()==null` | Runtime thiếu `jdk.compiler` | Dùng full JDK/build service hoặc bytecode API |
| `ClassFile` không có trên Java 23 runtime | Final API chỉ từ Java 24 | Dùng JDK 24+; không dùng JDK23 preview như bản final |
| Agent fail khi nâng JDK | Library chưa biết major mới | Nâng framework/agent, test target |
| Metaspace tăng liên tục | Generated classes/loaders không unload | Kiểm tra caches, classloader retention |
| Preview class `67.65535` fail Java 27 | Preview chỉ đúng release | Recompile source cho JDK mới |
| Code hợp lệ nhưng nguy hiểm | Verifier không kiểm tra mục đích code | Isolation, provenance, application policy |

## 16. Checklist khi nâng ứng dụng/bytecode tooling từ Java 23

- [ ] Xác nhận Class-File API **JEP 466 là preview Java 23**, **JEP 484 final từ Java 24**.
- [ ] Không copy nguyên mã preview Java 23 vào production 2026; đọc API/Javadoc JDK 24–27.
- [ ] Phân biệt `javac`, `JavaCompiler`, `ClassFile.of().build`, class definition, JIT.
- [ ] Ghi target classfile major/minor: 23=67, 24=68, 25=69, 26=70, 27=71.
- [ ] Không dùng `minor=65535` để tìm cách chạy preview class xuyên release.
- [ ] Khi muốn Java 23 compatibility, build `--release 23` hoặc output classfile 67.0 tương thích và test trên runtime đích.
- [ ] Với runtime compiler, kiểm tra `jdk.compiler`, permissions, temporary files/cleanup, resource quotas.
- [ ] Với bytecode generator, dùng Class-File API chuẩn/maintained libraries; kiểm tra `verify` rồi test JVM load/link.
- [ ] Với ordinary class definition, không define trùng tên trong same loader; hiểu module/package restrictions.
- [ ] Với hidden classes, quản lý references/lifecycle, không coi là public class registry hoặc sandbox.
- [ ] Dùng Proxy/lambda/method handles nếu chúng đã giải quyết được bài toán, tránh overengineering.
- [ ] Test instrumentation agents, Byte Buddy/ASM versions và class-file major của JDK mới.
- [ ] Không dùng internal JDK ASM như một public supported API.
- [ ] Test lỗi version, linkage, access, loader identity, memory/Metaspace, JIT warm-up.
- [ ] Đối với untrusted source/bytes, **không chạy trong cùng process dịch vụ chính**.
- [ ] Không nhầm Javadoc Markdown `///` (JEP 467) với class file hoặc bytecode generation.
- [ ] Khi nâng JDK, tách upgrade tooling khỏi thay đổi nghiệp vụ để rollback rõ ràng.

## 17. Câu hỏi ôn tập

**1. Java 23 có Class-File API final không?** Không. Java 23 có **Second Preview** theo JEP 466; API final từ Java 24 (JEP 484).

**2. `javac` có phải JIT không?** Không. `javac` chuyển Java source sang classfile; JIT tối ưu bytecode thành mã máy khi JVM chạy.

**3. Java 27 compile `--release 23` sinh classfile major nào?** **67**, thông thường minor **0** nếu không dùng preview.

**4. `67.65535` của Java 23 preview có thể chạy trên Java 27 với `--enable-preview` không?** Không; preview binary gắn với đúng release.

**5. `ClassFile.of().build` có tự load class vào JVM không?** Không. Nó chỉ sinh bytes; `ClassLoader`/`Lookup` mới define class.

**6. Vì sao parse thành công vẫn có thể `VerifyError`/`NoSuchMethodError`?** Vì parsing có thể lazy và linkage/verification/dependency resolution là những kiểm tra khác.

**7. Hai `com.example.Entity` từ hai defining class loaders có cùng type không?** Không; identity bao gồm defining loader.

**8. `Proxy` có phải gọi `JavaCompiler` mỗi lần invoke không?** Không. JDK tạo/cache proxy classes theo interface/loader; handler xử lý calls.

**9. Lambda tạo file `$$Lambda$...class` trên disk không?** Không có bảo đảm như vậy; runtime có thể dùng hidden classes và dynamic linkage.

**10. `MethodHandle` có luôn tạo class file mới không?** Không. Nó có thể tìm/gọi method có sẵn mà không phát bytecode class mới.

**11. Instrumentation có thể tùy ý đổi class schema đã load không?** Không. `Instrumentation`/JVM giới hạn redefinition/retransformation.

**12. Có nên chạy source/bytes client tải lên bằng `JavaCompiler` trong cùng JVM server không?** Không; security boundary thích hợp là process/OS isolation.

**13. `ClassFile.verify` danh sách rỗng chứng minh code không độc hại chứ?** Không. Nó kiểm tra tính hợp lệ bytecode, không phân tích ý định.

**14. Có nên bỏ ngay Byte Buddy/ASM khi dùng JDK 24?** Không nhất thiết; maintained frameworks có DSL/integration/caching hữu ích. Chọn theo requirements.

**15. JEP 467 Javadoc Markdown có biến `///` thành bytecode mới không?** Không. Đây là documentation syntax phục vụ javadoc.

## 18. Tài liệu tham khảo chính thức

1. [Oracle Java 23 Preview API List](https://docs.oracle.com/en/java/javase/23/docs/api/preview-list.html) — Class-File API Second Preview.
2. [JEP 457 — Class-File API (Preview)](https://openjdk.org/jeps/457) — Java 22.
3. [JEP 466 — Class-File API (Second Preview)](https://openjdk.org/jeps/466) và [Oracle Java 23 Class-File API](https://docs.oracle.com/en/java/javase/23/vm/class-file-api.html).
4. [JEP 484 — Class-File API (Final)](https://openjdk.org/jeps/484) và [Java 27 ClassFile](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.html).
5. [Java 27 `java.lang.classfile` package](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/package-summary.html) — parse/build/transform.
6. [Java 27 ClassBuilder](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassBuilder.html), [CodeBuilder](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/CodeBuilder.html) — classfile builders.
7. [JVMS 27 — Class File Format](https://docs.oracle.com/javase/specs/jvms/se27/html/jvms-4.html), [Version Table](https://docs.oracle.com/javase/specs/jvms/se27/html/jvms-1.html) — major/minor và preview marker.
8. [JVMS 27 — Loading, Linking, and Initializing](https://docs.oracle.com/javase/specs/jvms/se27/html/jvms-5.html).
9. [Java 27 JavaCompiler](https://docs.oracle.com/en/java/javase/27/docs/api/java.compiler/javax/tools/JavaCompiler.html) và [ToolProvider](https://docs.oracle.com/en/java/javase/27/docs/api/java.compiler/javax/tools/ToolProvider.html) — Java source compilation runtime.
10. [Java 27 MethodHandles.Lookup](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html) — `defineClass`, `defineHiddenClass`.
11. [Java 27 Proxy](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/reflect/Proxy.html), [LambdaMetafactory](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/LambdaMetafactory.html).
12. [Java 27 Instrumentation](https://docs.oracle.com/en/java/javase/27/docs/api/java.instrument/java/lang/instrument/package-summary.html).
13. [Java 27 javac](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html), [javap](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javap.html).
14. [JEP 467 — Markdown Documentation Comments](https://openjdk.org/jeps/467) — khác class-file generation.
15. [JEP 486 — Permanently Disable the Security Manager](https://openjdk.org/jeps/486) — ranh giới bảo mật khi chạy generated code.
16. [Oracle JDK 27 Migration Guide](https://docs.oracle.com/en/java/javase/27/migrate/index.html) — source, binary và runtime compatibility.

> **Ghi nhớ:** **`javac` hoặc `JavaCompiler` chuyển source thành classfile; Class-File API chuẩn từ JDK 24 đọc/tạo/biến đổi classfile bytes; `ClassLoader`/`Lookup` định nghĩa lớp; JVM verify/link/initialize và interpreter/JIT thực thi bytecode.** Java 23 đã giới thiệu tư duy hiện đại qua **JEP 466 Second Preview**, nhưng sản phẩm mới năm 2026 nên dùng **JEP 484 final API trên JDK 24+**. Class-file major/minor, classloader identity, preview flags, dynamic linkage và runtime JIT là các cơ chế độc lập; không dùng hidden class hay classloader làm sandbox mã chưa tin cậy.


