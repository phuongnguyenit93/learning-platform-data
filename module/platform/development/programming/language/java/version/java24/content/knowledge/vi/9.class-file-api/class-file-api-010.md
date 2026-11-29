# Kiểm chứng bytecode và đánh giá tích hợp với instrumentation hoặc thư viện bytecode

> **Chương:** Class-File API  
> **Module học:** `JAVA_VERSION_JAVA24` — khảo sát khả năng hữu ích của Java 24 trên JDK mới, lựa chọn API chuẩn, kiểm thử đúng đắn và nâng cấp phù hợp.  
> **Thời điểm đối chiếu:** 29/11/2026. **Class-File API trở thành API chuẩn trong JDK 24** qua [JEP 484](https://openjdk.org/jeps/484), thuộc module `java.base`, package `java.lang.classfile`. API này tiếp tục có trong JDK 25–27. Bài sử dụng giao diện công khai hiện hành; không dùng `com.sun.tools.classfile` hoặc `jdk.internal.org.objectweb.asm` như một phụ thuộc sản phẩm.

## 1. Khi nào phải kiểm chứng bytecode?

Một file `.class` là dữ liệu nhị phân theo đặc tả **Java Virtual Machine Specification (JVMS)**, không phải mã nguồn Java. Biên dịch bằng `javac` tạo ra bytecode; nhưng ứng dụng thực tế còn có thể nhận bytecode từ:

- Framework ORM, proxy, mocking hoặc dependency injection sinh class tại thời điểm chạy.
- Agent quan sát (APM, tracing, coverage, profiling) chèn lời gọi vào method khi class được nạp hoặc khi nó được biến đổi lại.
- Công cụ build tạo mã, shading, obfuscation hoặc điều chỉnh annotation và metadata.
- Thư viện bytecode như ASM hoặc Byte Buddy thực hiện rewrite, chuyển đổi và sinh class.
- Plugin hoặc JAR bên thứ ba được biên dịch bằng một phiên bản Java khác với runtime đang triển khai.

Bytecode sai có thể gây `ClassFormatError`, `VerifyError` hoặc lỗi liên kết khi JVM nạp class; bytecode hợp lệ nhưng sai ý nghĩa nghiệp vụ vẫn có thể trả kết quả sai, ghi log sai hoặc gây lỗi bảo mật. Vì vậy, kiểm chứng phải gồm **nhiều tầng**, không chỉ việc gọi `parse()` hoặc `verify()`.

| Tầng kiểm tra | Công cụ / cơ chế | Câu hỏi được trả lời |
|---|---|---|
| **Định dạng và khả năng đọc** | `ClassFile.of().parse(bytes)` | Bytecode có cấu trúc và phiên bản được Class-File API/JDK đang chạy hỗ trợ không? |
| **Xác minh bytecode** | `ClassFile.of().verify(bytes)` | Các ràng buộc xác minh class và mã lệnh được verifier phát hiện có thỏa không? |
| **Kiểm tra nội dung** | `ClassModel`, `MethodModel`, `javap -c -v` | Tên class, method, opcode, descriptor, annotation, stack maps và metadata có đúng kỳ vọng không? |
| **Khả năng nạp/liên kết** | Chạy JVM với classpath/module path và dependencies đúng | JVM đích có chấp nhận, nạp, liên kết class và giải quyết tham chiếu không? |
| **Hành vi và tương thích** | Unit/integration tests, kiểm thử agent, benchmark | Phương thức làm đúng việc, agent không phá semantics, latency và startup còn đạt yêu cầu không? |

**Điểm phân biệt:** `ClassFile.verify(...)` trả danh sách lỗi xác minh mà nó phát hiện; danh sách rỗng **không** chứng minh mọi dependency có mặt, mọi lời gọi sẽ liên kết thành công, ứng dụng không có lỗi logic, hoặc tất cả bản JVM đều xử lý giống nhau. Ngược lại, `javap` giúp con người xem bytecode nhưng cũng **không thay** kiểm tra runtime.

## 2. Class-File API chuẩn từ Java 24: những đối tượng chính

Class-File API gồm các package `java.lang.classfile`, `java.lang.classfile.attribute`, `java.lang.classfile.constantpool` và `java.lang.classfile.instruction`; tất cả thuộc module chuẩn `java.base`.

| API | Vai trò | Lưu ý khi kiểm chứng |
|---|---|---|
| `ClassFile.of()` | Tạo context xử lý class file với options mặc định. | Resolver/attribute/stack-map options cần được điều chỉnh nếu môi trường khác mặc định. |
| `ClassFile.parse(byte[])`, `parse(Path)` | Đọc dữ liệu thành `ClassModel`. | Mô hình **lazy**: truy cập các thành phần về sau vẫn có thể ném `IllegalArgumentException`. |
| `ClassModel` | Truy cập phiên bản, tên class, field, method và attributes. | Mô hình mô tả cấu trúc; không tương đương một `Class<?>` đã được JVM nạp. |
| `MethodModel`, `CodeModel`, instruction interfaces | Đọc method descriptor, khối lệnh, lời gọi và truy cập field. | Cần hiểu JVMS, operand stack, local variables và label/branch targets. |
| `ClassFile.verify(byte[]/ClassModel/Path)` | Chạy bộ kiểm tra classfile và trả `List<VerifyError>`. | Có thể cần `ClassHierarchyResolver` phù hợp; vẫn phải chạy thử trên JVM đích. |
| `ClassFile.transformClass(...)`, `ClassTransform` | Viết một class mới từ model và phép biến đổi. | Output là mảng byte mới; không được mặc định nó giống nguyên từng byte với input. |
| `ClassFile.StackMapsOption` | Điều chỉnh sinh/tái sử dụng thông tin stack-map frame. | Mặc định `STACK_MAPS_WHEN_REQUIRED`; thay đổi control flow cần kiểm thử verification. |
| `ClassFile.ClassHierarchyResolverOption` | Chỉ định bộ phân giải quan hệ class khi verify/sinh stack maps. | Resolver mặc định dùng system class loader, có thể **không nhìn thấy** class của app/plugin/agent. |

Những API này không phải preview ở JDK 24. Ví dụ dùng `ClassFile.of()` và `verify()` có thể biên dịch với `javac --release 24` mà không cần `--enable-preview` hoặc module incubator.

### 2.1. Nhận diện phiên bản class file

Thông tin phiên bản ở phần đầu class gồm `major_version` và `minor_version`. Những mốc thường gặp:

| Java target | Major version | Tác động khi chạy |
|---|---:|---|
| Java 21 | **65** | Runtime Java 21 đọc class tương ứng, với điều kiện không có preview incompatibility. |
| Java 24 | **68** | Class được biên dịch cho Java 24 không chạy trực tiếp trên JVM 21. |
| Java 25 | **69** | Class target Java 25 cần JVM hỗ trợ định dạng tương ứng. |
| Java 26 | **70** | Cần runtime hỗ trợ target này. |
| Java 27 | **71** | Cần runtime hỗ trợ target này. |

Với class sử dụng preview features, `minor_version = 65535` đánh dấu preview và gây **ràng buộc chặt với phiên bản Java tương ứng**. Class-File API chuẩn ở JDK 24 **không đồng nghĩa** mọi class được nó xử lý là class preview; chỉ dữ liệu đầu vào thực sự dùng preview mới chịu quy tắc này.

**Không sử dụng con số major để tự quyết định rằng bytecode hoàn toàn tương thích.** Vẫn có điều kiện về API thư viện, đặc tính JVM, dynamic linkage và hành vi của các agent khác.

## 3. Công cụ kiểm chứng bytecode offline: ví dụ chạy được từ JDK 24+

Mục tiêu: đọc một file `.class` từ đĩa, chạy verifier, in tên class và danh sách method, trả mã thoát khác 0 nếu phát hiện lỗi.

File `ClassAudit.java`:

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

public final class ClassAudit {
    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            System.err.println("Usage: java ClassAudit <file.class>");
            System.exit(2);
        }

        Path path = Path.of(args[0]);
        byte[] original = Files.readAllBytes(path);
        ClassFile api = ClassFile.of();

        try {
            List<VerifyError> problems = api.verify(original);
            if (!problems.isEmpty()) {
                for (VerifyError problem : problems) {
                    System.err.println("VERIFY: " + problem.getMessage());
                }
                System.exit(1);
            }

            // Việc parse/access có thể còn phát hiện lỗi do mô hình lazy.
            ClassModel model = api.parse(original);
            System.out.printf("Class: %s, version=%d.%d%n",
                    model.thisClass().asSymbol().displayName(),
                    model.majorVersion(), model.minorVersion());

            for (var method : model.methods()) {
                System.out.println("Method: "
                        + method.methodName().stringValue());
            }
            System.out.println("Class-File API verification: PASS");
        } catch (IllegalArgumentException malformed) {
            System.err.println("Không đọc được class file: "
                    + malformed.getMessage());
            System.exit(1);
        }
    }
}
```

File `ExampleApp.java` để kiểm chứng:

```java
public final class ExampleApp {
    public static int plusOne(int value) {
        return value + 1;
    }

    public static void main(String[] args) {
        System.out.println(plusOne(41));
    }
}
```

Biên dịch và thực thi với **JDK 24 trở lên**:

```bash
java --version
javac --version
javac --release 24 ClassAudit.java ExampleApp.java
java ClassAudit ExampleApp.class
java ExampleApp
```

Kết quả mẫu (thứ tự các method phụ thuộc bytecode):

```text
Class: ExampleApp, version=68.0
Method: <init>
Method: plusOne
Method: main
Class-File API verification: PASS
42
```

Chương trình đọc **file cụ thể**; đối với JAR, cần liệt kê entry, lấy nội dung đúng entry trước rồi đưa từng mảng byte vào `verify()`. Không dùng `Class.forName` để “chỉ đọc bytecode”: thao tác đó có thể dẫn tới nạp class, và trong một số trường hợp còn khởi tạo class, tạo side effect ngoài ý muốn.

### 3.1. Nếu class file bị lỗi hoặc không được hỗ trợ

- `parse()` có thể ném `IllegalArgumentException` khi phần đầu sai định dạng hoặc version không được hỗ trợ; do cấu trúc **lazy**, ngoại lệ cũng có thể xảy ra khi duyệt `methods()`, `fields()`, attributes hoặc bytecode.
- `verify()` trả danh sách `VerifyError`; không thể coi nó là API duy nhất để phát hiện mọi input bất thường. Với dữ liệu không tin cậy, vẫn phải xử lý ngoại lệ phù hợp.
- Một class file có thể được kiểm tra thành công nhưng sau đó thất bại lúc liên kết, ví dụ thiếu superclass hoặc method mà mã gọi tới. Điều đó đòi hỏi kiểm thử với đầy đủ dependency graph và JVM đích.
- Nếu đang đọc mã do bên thứ ba cung cấp, hạn chế dung lượng file/JAR, kiểm tra entry path, không nạp bytecode không tin cậy vào JVM chính chỉ để chẩn đoán. Quét offline trong môi trường cô lập.

## 4. Dùng `javap` để đối chiếu kết quả và điều tra lỗi

`javap` là công cụ chính thức đi kèm JDK để **disassemble**, hữu ích khi so sánh code trước/sau instrumentation:

```bash
javap -c -p ExampleApp
javap -v ExampleApp.class
javap -l ExampleApp.class
```

| Tùy chọn | Thông tin quan sát |
|---|---|
| `-c` | Instruction và offset của các method có code. |
| `-v` hoặc `-verbose` | Constant pool, version, flags, attributes, stack maps và các metadata khác. |
| `-p` | Cả private methods/fields để thấy thành viên compiler tạo hoặc biến đổi. |
| `-l` | Bảng số dòng nguồn và local variable nếu bytecode có thông tin debug. |
| `-s` | Descriptor ở định dạng JVM; hữu ích khi so sánh compatibility. |
| `--multi-release N` | Hỗ trợ chọn phần class tương ứng trong multi-release JAR khi công cụ được cấu hình đúng. |

Ví dụ bytecode cho `plusOne(int)` có thể chứa các lệnh kiểu `iload_0`, `iconst_1`, `iadd`, `ireturn`. Kết quả cụ thể do compiler và phiên bản JDK quyết định; **đừng viết test phụ thuộc offset hoặc index constant pool khi không có yêu cầu đặc biệt**.

`javap` là công cụ xem và hỗ trợ phân tích, không thay thế kiểm chứng bằng `ClassFile.verify` hoặc việc JVM thực sự nạp/chạy class. Đối với multi-release JAR, xác định biến thể class mà runtime mục tiêu sẽ chọn; một lần kiểm tra bản gốc trong JAR là chưa đủ.

## 5. Phép biến đổi tối thiểu và kiểm chứng lại output

Ví dụ này loại bỏ **attribute `SourceFile` ở cấp class**. Đây là biến đổi metadata nhỏ, không thay method body, nên phù hợp để hiểu quy trình **parse → transform → verify → compare**. Nó chỉ là bài tập; thông tin tên file nguồn hữu ích khi chẩn đoán stack trace nên không khuyến nghị loại bỏ trong hệ thống production nếu không có nhu cầu.

File `StripSource.java`:

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassTransform;
import java.lang.classfile.attribute.SourceFileAttribute;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

public final class StripSource {
    public static void main(String[] args) throws Exception {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                    "Usage: java StripSource <input.class> <output.class>");
        }

        Path inputPath = Path.of(args[0]);
        Path outputPath = Path.of(args[1]);
        byte[] input = Files.readAllBytes(inputPath);
        ClassFile api = ClassFile.of();

        var original = api.parse(input);
        byte[] output = api.transformClass(
                original,
                ClassTransform.dropping(
                        element -> element instanceof SourceFileAttribute)
        );

        List<VerifyError> problems = api.verify(output);
        if (!problems.isEmpty()) {
            throw new IllegalStateException("Invalid output: " + problems);
        }

        Path parent = outputPath.getParent();
        if (parent != null) {
            Files.createDirectories(parent);
        }
        Files.write(outputPath, output);
        System.out.printf("Wrote %d bytes: %s%n",
                output.length, outputPath);
    }
}
```

Chạy:

```bash
javac --release 24 StripSource.java
java StripSource ExampleApp.class out/ExampleApp.class

javap -v ExampleApp.class
javap -v out/ExampleApp.class
java ClassAudit out/ExampleApp.class
java -cp out ExampleApp
```

So sánh kết quả: class đã sửa không còn attribute `SourceFile`; các method và kết quả `42` vẫn hoạt động như trước. **Lưu file theo đúng đường dẫn package/tên class bên trong**, ví dụ `out/com/example/ExampleApp.class` cho class `com.example.ExampleApp`. Đổi tên file thành `ExampleAppStripped.class` mà không đổi tên class trong constant pool có thể gây lỗi khi load bằng tên mới.

### 5.1. Vì sao không so sánh `byte[]` bằng `Arrays.equals`?

Class-File API có thể làm khác thứ tự constant pool, viết lại attribute hoặc cập nhật các giá trị liên quan trong lần transform, tùy options và cấu trúc class. Hai class file có **cùng hành vi** không bắt buộc giống từng byte, và hai file **có cùng kích thước** cũng không chứng minh cùng hành vi.

Đối với biến đổi dự kiến giữ nguyên logic, nên so:

1. Tên class, superclass, interfaces, method descriptors, flags và annotations mà ứng dụng/phản chiếu phụ thuộc.
2. Các instruction trong method liên quan; trạng thái stack maps/handlers/branch targets.
3. Kết quả `ClassFile.verify`, kết quả load JVM, unit/integration tests.
4. Hành vi khi chạy cùng classpath, module path, class loader, security context và agent khác.

Một vòng `ClassTransform.ACCEPT_ALL` có thể dùng làm baseline “đọc rồi viết lại” để đo sai khác định dạng, nhưng **không** tự chứng minh tương đương byte hoặc semantic trong mọi trường hợp.

## 6. Stack maps, hierarchy resolver và attributes: nơi dễ sai nhất

### 6.1. StackMapTable và luồng điều khiển

JVM sử dụng các stack-map frames để xác minh kiểu ở các điểm liên quan trong bytecode. Khi chèn một nhánh, sửa handler, đổi thứ tự lời gọi hay thay đổi luồng điều khiển, thông tin frame cũ có thể không còn hợp lệ.

Class-File API cung cấp `ClassFile.StackMapsOption`:

| Tùy chọn | Hành vi | Khuyến nghị |
|---|---|---|
| `STACK_MAPS_WHEN_REQUIRED` (**mặc định**) | Tái sử dụng frames cũ khi tương thích, hoặc sinh lại khi cần. | Khởi đầu ở đây cho phần lớn phép biến đổi. |
| `GENERATE_STACK_MAPS` | Buộc sinh lại stack maps. | Hữu ích khi muốn kiểm tra khả năng tái sinh sau thay đổi control flow; cần resolver hợp lệ. |
| `DROP_STACK_MAPS` | Không tự sinh stack maps. | Chỉ dùng nếu có kế hoạch cung cấp thông tin đúng; code có branch/handler có thể không qua verification nếu thiếu frame cần thiết. |

API cũng có lựa chọn xử lý dead code, dead labels và short jumps. Không bật cờ “bỏ stack maps” để né lỗi verifier; phải sửa bytecode hoặc cấu hình resolver đúng. Việc sinh stack maps có thể thất bại do dead code, cấu trúc cũ hoặc không xác định được quan hệ kế thừa, ngay cả khi format ban đầu parse được.

### 6.2. Resolver mặc định không đủ cho nhiều hệ thống agent

`ClassFile.ClassHierarchyResolverOption` cho phép cấu hình `ClassHierarchyResolver` tùy chỉnh khi tạo stack maps hoặc verify. Javadoc cảnh báo resolver mặc định dùng **core reflection thông qua system class loader** để tìm class theo tên. Điều này có thể không phù hợp với:

- Ứng dụng dùng custom class loader (plugin container, application server, OSGi).
- Module path có class không nằm trên system class loader.
- Agent đang transform class trong lúc load, nơi việc cố resolve class đích có thể tạo vòng phụ thuộc hoặc `LinkageError`.
- Công cụ offline phân tích bytecode không muốn **thực thi/nạp** class chỉ để biết quan hệ kiểu.

Khi cần dựng frames cho những lớp này, cung cấp resolver nhìn thấy đúng quan hệ class/superclass/interfaces theo dữ liệu metadata mà công cụ kiểm soát, đồng thời bảo vệ khỏi truy cập ngoài ý muốn. **Không mặc định rằng `verify(bytes)` hoặc transform với default options phù hợp mọi environment.**

### 6.3. Attributes và dữ liệu không biết rõ ý nghĩa

`ClassFile.AttributesProcessingOption` mặc định `PASS_ALL_ATTRIBUTES` để giữ nguyên attributes khi transform. Tuy nhiên, một số attributes có tham chiếu tới chỉ số/offset/thứ tự có thể đã thay đổi mà API không thể kiểm chứng tính nhất quán. JDK cho phép tùy chọn loại bỏ những attribute không rõ/không ổn định:

- `DROP_UNKNOWN_ATTRIBUTES`: bỏ attributes được đánh dấu là có quan hệ dữ liệu chưa biết.
- `DROP_UNSTABLE_ATTRIBUTES`: bỏ nhóm attribute không thể bảo đảm ổn định khi transform.

Tắt/loại bỏ metadata không phải giải pháp vô hại: framework có thể dựa vào annotations, thông tin debug, nestmates, records, module attributes hoặc metadata bổ sung. Nếu package chứa custom attributes, cần đánh giá `AttributeMapper` và chính sách bảo toàn; nhiều công cụ bytecode ngoài JDK có quy ước metadata riêng.

## 7. Instrumentation thực sự hoạt động ở tầng nào?

Class-File API **đọc/viết bytecode**. Nó **không tự cài agent vào JVM**, không tự yêu cầu retransformation và không cấp thêm quyền truy cập class loader. Tầng phối hợp với runtime là **Java Instrumentation API** của module `java.instrument`.

Luồng xử lý thông thường:

```mermaid
flowchart TD
  A["JVM chuẩn bị định nghĩa class"] --> B["ClassFileTransformer.transform(...)"]
  B --> C{"Có biến đổi?"}
  C -->|"Không"| D["Trả null: giữ bytes hiện tại"]
  C -->|"Có"| E["Class-File API parse / transform"]
  E --> F["Trả byte[] mới"]
  D --> G["Transformer tiếp theo (nếu có)"]
  F --> G
  G --> H["JVM kiểm tra, link và định nghĩa class"]
  H --> I["Ứng dụng chạy và kiểm thử hành vi"]
```

Java agent nhận `Instrumentation` qua `premain(...)` khi khởi động JVM với `-javaagent:...`; một số JVM còn hỗ trợ `agentmain(...)` khi gắn agent vào tiến trình đang chạy. Vì chính sách dynamic agent loading có thể thay đổi theo JDK, nên **ưu tiên startup agent rõ ràng** trong môi trường production và kiểm tra chính sách vendor/runtime cho dynamic attach.

### 7.1. Những quy tắc của `ClassFileTransformer` không được vi phạm

| Quy tắc | Hệ quả kỹ thuật |
|---|---|
| `classfileBuffer` là đầu vào và **không được sửa tại chỗ**. | Trả `byte[]` mới nếu biến đổi; trả `null` khi không sửa. |
| Callback chạy **trước khi JVM verify/define class**. | Một output sai có thể làm class load thất bại; cần kiểm thử offline và integration. |
| `className` dùng **internal form**, ví dụ `com/example/Service`. | Không dùng dấu chấm như `com.example.Service` để so khớp nếu không chuyển đổi. |
| `loader` hoặc `className` có thể là `null` trong một số tình huống. | Kiểm tra null và tránh gọi loading phản chiếu vô ý. |
| Nhiều transformer được **chaining** theo thứ tự quy định. | Mỗi transformer có thể nhận bytes đã được transformer trước sửa, không nhất thiết là bytes từ JAR gốc. |
| Khi callback ném exception, JVM thường tiếp tục với bytecode hiện có như trường hợp trả `null`. | Không xem việc ném exception là cơ chế chắc chắn chặn class xấu; dùng log/test/chính sách riêng. |
| Retransform/redefine có giới hạn về thay đổi cấu trúc class. | Không mặc định có thể thêm/xóa method, field, đổi superclass hoặc chữ ký trên class đã load. |
| Không nên instrument các class mà chính transformer phải load để hoạt động. | Có nguy cơ class circularity, `LinkageError`, deadlock hoặc recursion. |

### 7.2. Ví dụ agent chỉ thay đổi attribute, không sửa method body

File `SourceStripAgent.java`:

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassTransform;
import java.lang.classfile.attribute.SourceFileAttribute;
import java.lang.instrument.ClassFileTransformer;
import java.lang.instrument.Instrumentation;
import java.security.ProtectionDomain;

public final class SourceStripAgent {
    public static void premain(String options, Instrumentation inst) {
        inst.addTransformer(new ClassFileTransformer() {
            @Override
            public byte[] transform(
                    Module module,
                    ClassLoader loader,
                    String className,
                    Class<?> classBeingRedefined,
                    ProtectionDomain domain,
                    byte[] classfileBuffer) {

                // Thí nghiệm chỉ ảnh hưởng đúng class của ví dụ.
                if (!"ExampleApp".equals(className)
                        || classBeingRedefined != null) {
                    return null;
                }

                try {
                    var api = ClassFile.of();
                    var model = api.parse(classfileBuffer);
                    return api.transformClass(
                            model,
                            ClassTransform.dropping(
                                    e -> e instanceof SourceFileAttribute)
                    );
                } catch (RuntimeException failure) {
                    System.err.println("Transform thất bại: " + failure);
                    return null;
                }
            }
        });
    }
}
```

Agent trên bỏ attribute `SourceFile` của class `ExampleApp` **trong quá trình load**, chỉ nhằm quan sát việc hook hoạt động. Nó trả `null` cho các class khác và cho redefinition/retransformation. Mã sản xuất cần bổ sung telemetry, xử lý lỗi, chọn class đúng package/module/loader, chính sách rủi ro và kiểm thử bytecode **trước khi phát hành agent**.

Để chạy ví dụ, chuẩn bị file `agent.mf` với nội dung (dòng trống cuối file là cần thiết cho manifest):

```text
Manifest-Version: 1.0
Premain-Class: SourceStripAgent

```

Biên dịch trên JDK 24+; đóng gói tất cả class vào một agent JAR cho **bài thử nghiệm**:

```bash
javac --release 24 -d classes SourceStripAgent.java ExampleApp.java
jar --create --file source-agent.jar --manifest agent.mf -C classes .
java -javaagent:source-agent.jar -cp classes ExampleApp
```

Kết quả ứng dụng vẫn là `42`. Sản phẩm thực tế nên **đóng gói agent riêng** với đúng các dependency cần thiết, tránh đưa class ứng dụng vào JAR agent nếu không có lý do. Kiểm tra manifest, quyền truy cập module, phiên bản bytecode, việc tìm agent class và khả năng nạp các thư viện phụ trợ trên class loader thích hợp.

**Vì sao ví dụ agent không gọi `verify()` trong callback?** Ở môi trường agent, resolver mặc định có thể cố nạp class qua system class loader, gây lỗi hoặc vòng nạp. Kiểm chứng bytecode phải có trong **CI/offline**; nếu quyết định kiểm chứng ngay trong transformer, dùng resolver không gây class loading ngoài ý muốn và chỉ làm công việc đã được đánh giá về latency. JVM còn thực hiện bước kiểm tra khi thực sự định nghĩa class.

## 8. Retransformation, redefinition và tính hợp lệ của class đang chạy

Đối với một class đã được load, `Instrumentation.retransformClasses(...)` yêu cầu JVM chạy lại pipeline transformer; `Instrumentation.redefineClasses(...)` cung cấp definitions mới cho một tập class. Cần kiểm tra:

- `instrumentation.isRetransformClassesSupported()` và khả năng trong manifest agent (ví dụ `Can-Retransform-Classes: true`) trước khi dùng retransform.
- `instrumentation.isModifiableClass(targetClass)` trước khi yêu cầu thay đổi class cụ thể.
- Phần nào được phép sửa trên loaded class theo đặc tả instrumentation và JVM/vendor thực tế; đặc biệt **hạn chế thay đổi cấu trúc** như thêm/xóa field, method hoặc đổi superclass.
- Sự khác nhau giữa bytecode gốc, bytecode đã qua các transformer không hỗ trợ retransform và bytecode hiện hành; không mặc định mỗi lần callback nhận bytes từ file JAR nguyên gốc.
- Chính sách xử lý lỗi khi một class đã được instrument bởi agent khác, hoặc khi agent mới được gắn vào quá trình chạy.

Nếu cần sinh thêm field hoặc method, nhiều trường hợp phải xử lý **trước khi class được định nghĩa**, hoặc thiết kế cơ chế phụ trợ riêng, thay vì cố retransform một class đã load. Trên JVM đang vận hành, không kiểm thử redefinition bằng cách “thử đại” ngoài môi trường có thể phục hồi.

### 8.1. Một công cụ tốt phải tránh biến đổi lặp không kiểm soát

Ví dụ một transformer chèn lời gọi log vào đầu method mỗi lần được chạy: nếu sau đó một agent khác lại yêu cầu retransformation, logic của công cụ phải phân biệt class gốc và kết quả đã instrument, tránh thêm 2, 3, 4 lời gọi log không chủ ý. Có thể dùng dấu nhận diện/version riêng trong metadata hoặc kiểm tra mẫu instruction đã có, nhưng phải bảo đảm metadata đó không bị bỏ khi biến đổi tiếp.

Tính **idempotent** cần kiểm thử trên các sự kiện load, redefine, retransform; kiểm thử được với một agent không chứng minh pipeline an toàn khi nhiều agent cùng xử lý.

## 9. So sánh Class-File API với ASM và Byte Buddy

Không cần thay mọi thư viện bytecode đang hoạt động chỉ vì JDK có API chuẩn. Lựa chọn dựa trên baseline Java, mục tiêu công cụ và độ sâu biến đổi.

| Tiêu chí | Class-File API của JDK 24+ | ASM | Byte Buddy |
|---|---|---|---|
| Phạm vi chính | Parse, sinh, transform class file qua API công khai của JDK. | Thao tác classfile ở mức instruction/visitor/tree; linh hoạt cho transform sâu. | Tạo proxy/agent và instrumentation ở mức trừu tượng cao; che bớt chi tiết bytecode. |
| Dependency thêm | Không cần thư viện bytecode ngoài nếu runtime và compiler là JDK 24+. | Cần artifact ASM có phiên bản hỗ trợ class version mục tiêu. | Cần artifact Byte Buddy/Byte Buddy Agent và dependency tương ứng. |
| Baseline hỗ trợ JDK cũ hơn 24 | **Không chạy trực tiếp** trên JDK 17/21 vì package Class-File API chưa có. | Phù hợp khi cần hỗ trợ nhiều baseline tùy phiên bản ASM chọn. | Phù hợp với agent/framework nhiều baseline nếu dùng bản tương thích với JVM mục tiêu. |
| Tích hợp `java.lang.instrument` | Tự viết `ClassFileTransformer` và nối Class-File API vào callback. | Tự nối ASM vào transformer hoặc dùng framework có sẵn. | Có hạ tầng agent, matchers, advice, redefinition/retransformation ở mức cao hơn. |
| Kiểm soát chi tiết | Có model/instruction/transform, quản lý stack maps/attributes theo options. | Rất chi tiết, nên hiểu stack maps, labels, visitors và frame computation. | Nhanh hơn cho các trường hợp như thêm advice, intercept method, tùy khả năng framework. |
| Rủi ro tích hợp | Phụ thuộc Java 24+ và class loader/hierarchy resolver; version JDK chi phối API. | Phiên bản ASM phải hiểu class-file major và attributes của JDK mới. | Phiên bản Byte Buddy và các thư viện bên dưới phải hỗ trợ JDK, JVM vendor và mô hình agent. |
| Lựa chọn phù hợp | Tool nội bộ xây trên JDK 25/27, công cụ kiểm toán class, transform đơn giản có thể kiểm chứng. | Tool cần thao tác instruction phức tạp hoặc cần biên dịch/chạy trên JDK cũ. | Agent/APM, mocking, proxy hoặc framework cần triển khai instrumentation nhanh và bảo trì lâu dài. |

**Khuyến nghị triển khai:**

- Với công cụ **mới** chỉ chạy trên JDK 24+ và không cần abstraction của framework: thử Class-File API trước. API này đã chuẩn, có sẵn trong `java.base` và phát triển cùng định dạng classfile.
- Với sản phẩm còn phải chạy trên **JDK 17/21**: không phụ thuộc trực tiếp `java.lang.classfile` trong đường chạy chung; tiếp tục dùng thư viện hỗ trợ baseline đó hoặc phân tách module chạy trên JDK mới.
- Với hệ thống đang dùng **ASM/Byte Buddy ổn định**: ưu tiên nâng phiên bản thư viện tương thích và chạy regression tests trước khi cân nhắc chuyển toàn bộ. Có thể dùng Class-File API để **kiểm toán output** ngay cả khi thư viện khác tạo bytecode.
- Nếu cần phối hợp nhiều công cụ, có thể trao đổi thông qua **byte[] class file**: thư viện A biến đổi, Class-File API xác minh, agent trả bytes cho JVM. Không mặc định mô hình nội bộ của ASM, Byte Buddy và Class-File API tương thích trực tiếp.

Không tự động tải API JDK 24 từ module nội bộ để “backport” sang JDK 17: đó không phải hợp đồng hỗ trợ của JDK. Tương tự, đừng dựa vào bản ASM đóng gói trong `jdk.internal.org.objectweb.asm`; đó là package nội bộ, không có cam kết tương thích công khai.

### 9.1. Kiểm tra tương thích bản JDK và thư viện

Khi nâng lên Java 27, kiểm tra release notes của ASM/Byte Buddy đang dùng để biết có hỗ trợ classfile major version 71, constructor bytecode, type annotations, records/sealed classes, stack maps và các thuộc tính mới. Không mặc định “library chạy được trên JVM 27” đồng nghĩa “library đọc/sửa được mọi class đã biên dịch cho Java 27”.

Các dự án Byte Buddy/ASM có thể tích hợp bridge tới Class-File API; nếu muốn dùng bridge, kiểm tra **chính xác phiên bản bridge và phạm vi JDK được hỗ trợ** trong release notes. Việc bridge tồn tại không tự chứng minh phép rewrite giữ nguyên semantics ở mọi dạng bytecode.

## 10. Kiểm chứng bytecode trong CI: quy trình nhiều tầng

### 10.1. Quy trình đề xuất cho công cụ build hoặc agent

```mermaid
flowchart TD
  A["Biên dịch bằng --release mục tiêu"] --> B["Lấy .class/JAR trước biến đổi"]
  B --> C["Phân tích model + ClassFile.verify"]
  C --> D{"Không có lỗi?"}
  D -->|"Không"| X["Fail build, lưu diagnostics"]
  D -->|"Có"| E["Transform offline"]
  E --> F["Verify output + so sánh invariants"]
  F --> G{"Pass?"}
  G -->|"Không"| X
  G -->|"Có"| H["Load và chạy trên JVM đích"]
  H --> I["Tests với agent + thư viện khác"]
  I --> J["Đo hiệu năng, xác nhận rollback"]
```

| Bước | Kiểm thử cụ thể | Bằng chứng cần lưu |
|---|---|---|
| **1. Baseline** | `java --version`, `javac --version`, `javac --release N`; xác định runtime/vendor. | Version, classfile major, danh sách dependency/agent. |
| **2. Định dạng** | Parse toàn bộ các class được chọn; xử lý lỗi lazy parsing và class version. | Tên class, phiên bản, ngoại lệ/số file bị lỗi. |
| **3. Verifier** | Gọi `ClassFile.verify` với hierarchy resolver phù hợp. | Danh sách `VerifyError`, tên class/method, thông tin chẩn đoán. |
| **4. Kết quả transform** | So sánh cấu trúc, descriptors, fields, flags, annotations, instruction patterns, stack maps. | Báo cáo diff về semantic/metadata, thông tin lý do thay đổi. |
| **5. JVM thật** | Nạp và thực thi class trên mỗi runtime được hỗ trợ. | Kết quả test và lỗi `VerifyError`/`LinkageError`/`NoSuchMethodError`/... |
| **6. Agent** | Test startup `-javaagent`, classloader, module path, nhiều agent và retransform nếu hỗ trợ. | Logs, class count, đường load, lỗi agent, kết quả sau instrument. |
| **7. Độ bền** | Benchmark throughput, cold start, heap, p95/p99, áp lực nạp class đồng thời. | Số đo trước/sau, giới hạn chấp nhận, kế hoạch rollback. |
| **8. Đóng gói** | Kiểm tra manifest, classpath/module path, shaded JAR, multi-release JAR, `jlink` runtime image. | Artifact đúng của môi trường triển khai, danh sách module đi kèm. |

### 10.2. Đừng biến verification thành bước thay thế kiểm thử sản phẩm

Một agent thêm lời gọi `Metrics.increment()` vào mọi phương thức có thể tạo bytecode hoàn toàn hợp lệ mà vẫn:

- Gây recursion nếu instrument luôn chính `Metrics.increment()`.
- Thay đổi thứ tự exception/side effects hoặc làm lộ dữ liệu trong telemetry.
- Tăng độ trễ do thao tác I/O/logging ở các hot paths.
- Khiến class loader cần nạp một dependency chưa có trong module graph.
- Làm lệch cache AOT/class data sharing hoặc tăng startup cost trong môi trường JVM cụ thể.
- Tạo xung đột với agent khác chèn advice vào cùng method.

Do đó, sau khi verifier báo PASS, vẫn cần test hành vi, benchmark và kiểm thử tương thích khi kết hợp virtual threads, AOT, observability hoặc các thư viện bảo mật.

## 11. Cách dùng an toàn khi phân tích classfile không tin cậy

- Chỉ đọc JAR/classfile từ nguồn được phép và kiểm tra integrity/signature nếu quy trình phân phối yêu cầu; kiểm tra version, kích thước và số lượng entry trước khi giải nén.
- Không nạp một `Class<?>` chỉ để lấy tên/method nếu mục tiêu là đọc metadata tĩnh. Dùng `ClassFile.parse` và `ClassModel`; việc nạp code không tin cậy cần môi trường cô lập.
- Giới hạn tổng dung lượng đọc và số lượng file: Class-File API không phải chính sách chống zip bomb hoặc giới hạn tài nguyên tự động.
- Giữ **bản bytecode gốc** và thông tin nguồn khi cần rollback; tránh overwrite artifact sản phẩm trước khi hoàn thành test.
- Không cho phép client từ xa yêu cầu agent biến đổi class tùy ý; hạn chế chính sách class/module/loader, validate input và xác thực cấu hình agent.
- Đánh giá việc lưu bytecode vào log vì có thể lộ thông tin nội bộ, hằng chuỗi, symbol hoặc mã nghiệp vụ.

Đối với agent production, thời gian xử lý trong `transform` nằm trên đường định nghĩa class. Một phép phân tích nặng, lời gọi network hoặc truy cập filesystem trong callback có thể tăng startup latency đáng kể. Công cụ phân tích sâu nên chuyển sang **offline/CI** hoặc phân tích có giới hạn, không chạy trực tiếp trên mọi class được load.

## 12. Tình huống lựa chọn

### Tình huống A — Kiểm tra JAR tạo bởi code generator

**Yêu cầu:** Một code generator sinh hàng trăm class để làm serializer. Hệ thống chỉ chạy Java 25+.  
**Cách làm:** Dùng Class-File API đọc/sinh class và chạy `verify` cho mọi output; kiểm tra method descriptors và annotations; sau đó chạy integration tests bằng JVM đích. Chọn tool của JDK để giảm dependency nếu không cần chức năng framework.

### Tình huống B — Java agent đo latency của ứng dụng trên Java 17 và 27

**Yêu cầu:** Một agent APM phải chạy trên nhiều baseline.  
**Cách làm:** Giữ ASM/Byte Buddy phiên bản tương thích cho đường chạy hỗ trợ Java 17; dùng JVM/JDK 27 để kiểm thử output agent với `ClassFile.verify` và integration tests riêng. Không đưa trực tiếp type `java.lang.classfile.*` vào artifact phải chạy trên JVM 17.

### Tình huống C — Agent instrument nhưng một số module không load được

**Triệu chứng:** `verify` lỗi khi cần quan hệ kế thừa, hoặc instrumentation gây `LinkageError`.  
**Cách làm:** Kiểm tra module/loader thực tế, đừng để hierarchy resolver mặc định tự nạp lớp trong callback, giới hạn class được transform, kiểm tra helper classes có nhìn thấy được từ target loader không; chạy startup agent và dependency isolation tests.

### Tình huống D — Bytecode vẫn hợp lệ nhưng sau khi chuyển JDK chạy sai

**Triệu chứng:** Verifier PASS, nhưng runtime gọi method không có hoặc trả kết quả khác.  
**Cách làm:** Kiểm tra release target, API có sẵn trên JVM, linkage và method descriptors; xem `javap -v` trước/sau, so sánh các khối lệnh; viết integration tests theo behavior. Lỗi ngữ nghĩa thường không được verifier phát hiện.

## 13. Bảng chẩn đoán lỗi nhanh

| Hiện tượng | Gợi ý nguyên nhân | Bước xác minh |
|---|---|---|
| `UnsupportedClassVersionError` | JVM đích thấp hơn major version class, hoặc preview class không hợp lệ với JDK đang chạy. | Xem `major/minor` bằng ClassModel hoặc `javap -v`; kiểm tra `java --version` và target. |
| `ClassFormatError` | Cấu trúc classfile hoặc thuộc tính sai định dạng. | Parse/verify bytes đầu vào và đầu ra, kiểm tra transformation và constant pool. |
| `VerifyError` | Operand stack, locals, control flow, frame/typing không hợp lệ. | Kiểm tra stack maps, labels, handlers, class hierarchy và `ClassFile.verify`. |
| `NoClassDefFoundError` hoặc `NoSuchMethodError` | Dependency/class loader/linkage không khớp, dù bytecode có thể verify tốt. | Chạy integration với classpath/module path thật, kiểm tra descriptors và dependency tree. |
| Agent không được chạy | Manifest thiếu `Premain-Class`, JAR lỗi hoặc JVM không thấy agent. | Kiểm tra manifest, startup `-javaagent`, permissions và log. |
| Transformer chạy nhưng không thay đổi gì | Trả `null` hoặc lọc sai `className` (internal name). | Log class/module/loader được phép, kiểm tra điều kiện lọc và callback. |
| Agent gây recursion/linkage error | Tự instrument hoặc load class helper khi cùng class đang được định nghĩa. | Giới hạn target class, cô lập helper, giảm tác vụ runtime trong callback. |
| Lỗi chỉ xảy ra trên plugin/application server | Resolver mặc định không thấy classes qua custom class loader. | Cấu hình `ClassHierarchyResolverOption` phù hợp; kiểm tra module graph và loader. |
| Bytecode chạy được trên startup nhưng retransform fail | Thay đổi cấu trúc không hợp lệ cho class đã load hoặc thiếu capability. | Kiểm tra `isRetransformClassesSupported`, manifest và giới hạn redefinition. |
| Transform làm mất annotation/debug/metadata | Attribute processing/mapper hoặc phép drop vô tình bỏ thông tin. | So sánh `javap -v` và reflection/framework tests; giữ metadata cần thiết. |
| Multi-release JAR hoạt động trên một JDK, lỗi trên JDK khác | Runtime chọn entry khác theo phiên bản. | Kiểm toán từng entry và chạy trên mỗi runtime mục tiêu. |
| Startup chậm khi bật agent | Callback xử lý nhiều class, tính toán đắt hoặc liên quan tải class thêm. | Profile thời gian transform, benchmark startup/AOT/CDS với và không có agent. |

## 14. Bài tập thực hành

**Bài 1 — Đọc và verify:** Tạo hai file `ClassAudit.java`, `ExampleApp.java` như mục 3, dùng JDK 24+ biên dịch với `--release 24`. Ghi lại tên class, major/minor và số method. Giải thích vì sao `ClassAudit` không cần nạp `ExampleApp` bằng reflection.

**Bài 2 — Bytecode trước/sau:** Chạy `StripSource.java`, xem kết quả `javap -v` trên hai artifact. Đọc attribute `SourceFile` và đối chiếu method `plusOne`. Giải thích vì sao chỉ nhìn kích thước file hoặc so sánh bytes là chưa đủ.

**Bài 3 — Instrumentation:** Dùng `SourceStripAgent` và `agent.mf`, chạy `-javaagent` để xác nhận chương trình in `42`. Thay điều kiện `"ExampleApp".equals(className)` bằng tên sai và quan sát agent trả `null`, không ảnh hưởng class.

**Bài 4 — Tương thích runtime:** Biên dịch một class với `--release 27` trên JDK 27, rồi thử chạy trong môi trường kiểm thử Java 24. Dự đoán lỗi version; giải thích vì sao API Class-File API có từ Java 24 không làm JVM 24 chạy được classfile target 27.

**Bài 5 — Quyết định công nghệ:** Một nhóm cần viết Java agent hỗ trợ cả JDK 17 và 27; nhóm khác chỉ cần công cụ kiểm kê class trên JDK 25 LTS. Đưa ra lựa chọn Class-File API/ASM/Byte Buddy cho từng nhóm, kèm phương án test và rủi ro phụ thuộc phiên bản.

## 15. Áp dụng trên JDK hiện nay

Class-File API là lựa chọn công khai, ổn định cho **phân tích, sinh và biến đổi bytecode trên JDK 24+**. API giúp công cụ nhận diện method, attribute, class version và chạy bộ kiểm chứng, nhưng việc ứng dụng chạy đúng trên JVM vẫn đòi hỏi linkage tests, kiểm thử hành vi, môi trường class loader tương thích và đánh giá nhiều agent nếu có instrumentation.

Nếu công cụ mới chỉ phục vụ JDK được hỗ trợ từ Java 24 trở lên, có thể cân nhắc Class-File API trực tiếp. Nếu hệ thống vẫn phải chạy JDK 17/21 hoặc đã có bộ công cụ ASM/Byte Buddy ổn định, tiếp tục dựa trên các thư viện được cập nhật là phương án hợp lý. Trong mọi trường hợp, dùng **phiên bản JDK thực sự triển khai** để xác minh classfile, không phụ thuộc vào internal JDK packages hoặc preview hướng dẫn đã lỗi thời.

## 16. Tài liệu chính thức

1. [OpenJDK — JEP 484: Class-File API](https://openjdk.org/jeps/484) — tính năng chuẩn từ JDK 24, động cơ thiết kế và mô hình đọc/ghi.
2. [Java SE 24 — `java.lang.classfile` package](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/package-summary.html) — model, parsing, traversal và transformation.
3. [Java SE 24 — `ClassFile`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassFile.html) — các overload `parse`, `verify`, `transformClass` và options.
4. [Java SE 27 — `ClassFile`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.html) — đối chiếu trạng thái API hiện hành.
5. [Java SE 24 — `ClassTransform`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassTransform.html) — `dropping`, `transformingMethods` và `ACCEPT_ALL`.
6. [Java SE 24 — `StackMapsOption`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassFile.StackMapsOption.html) — mặc định và quy tắc sinh stack maps.
7. [Java SE 24 — `ClassHierarchyResolverOption`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassFile.ClassHierarchyResolverOption.html) — cảnh báo về resolver mặc định và class loaders.
8. [Java SE 24 — `AttributesProcessingOption`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassFile.AttributesProcessingOption.html) — xử lý attribute không ổn định sau biến đổi.
9. [Java SE 27 — `ClassFileTransformer`](https://docs.oracle.com/en/java/javase/27/docs/api/java.instrument/java/lang/instrument/ClassFileTransformer.html) — callback, chaining, tham số class loader và quy tắc trả `null`.
10. [Java SE 27 — `Instrumentation`](https://docs.oracle.com/en/java/javase/27/docs/api/java.instrument/java/lang/instrument/Instrumentation.html) — hỗ trợ retransform/redefine và giới hạn.
11. [Java SE 27 — `java.lang.instrument` package](https://docs.oracle.com/en/java/javase/27/docs/api/java.instrument/java/lang/instrument/package-summary.html) — khởi động agent và yêu cầu manifest.
12. [Oracle JDK 27 — `javap` command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javap.html) — disassemble và đọc metadata classfile.
13. [Byte Buddy — Release Notes](https://github.com/raphw/byte-buddy/blob/master/release-notes.md) — tham khảo trạng thái tích hợp ASM, Class-File API bridge và hỗ trợ Java của thư viện đang dùng.
14. [ASM — Documentation](https://asm.ow2.io/) — chọn bản ASM phù hợp với class-file version mục tiêu.

> **Giới hạn của bài:** Các đoạn mã được trình bày để học và áp dụng trong dự án dùng JDK hỗ trợ. Công cụ bytecode và agent cần thêm kiểm thử chuyên biệt trên JVM/runtime thực tế; bài STEP 4 chưa phải kết quả vòng Content QA chuyên môn STEP 6.
