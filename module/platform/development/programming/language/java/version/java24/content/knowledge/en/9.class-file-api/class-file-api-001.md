# JEP 484: Class-File API trở thành API chuẩn trong Java 24

## 1. Vì sao JEP 484 quan trọng?

**JEP 484 — Class-File API** chính thức đưa một bộ API để **đọc (parse), tạo (generate) và biến đổi (transform) file `.class` của Java** vào nền tảng Java SE 24. Từ Java 24, công cụ phân tích bytecode, thư viện sinh lớp, trình kiểm tra phụ thuộc, công cụ instrument và hệ thống build có thể sử dụng trực tiếp các API công khai trong `java.lang.classfile` thay vì phải tự đọc từng byte của định dạng class file.

Đây là kiến thức còn hữu ích hiện nay: `java.lang.classfile` đã là **API chuẩn từ Java 24** và vẫn hiện diện trong đặc tả API của JDK 27. Không cần `--enable-preview` để dùng **Class-File API chính thức**, dù Java 24 còn có những tính năng *khác* đang preview. Khi viết code chạy trên JDK mới hơn, luôn đối chiếu Javadoc của **phiên bản đích**, bởi các kiểu/phương thức phụ có thể tiếp tục phát triển sau Java 24.

### Trạng thái theo phiên bản

| Java | Giai đoạn | Ý nghĩa khi sử dụng |
| --- | --- | --- |
| Java 22 | **JEP 457 — Preview lần đầu** | Có API thử nghiệm, chưa phải hợp đồng ổn định |
| Java 23 | **JEP 466 — Preview lần hai** | Tiếp tục hoàn thiện thiết kế và nhận phản hồi |
| **Java 24** | **JEP 484 — Final/standard** | Chính thức cung cấp trong module `java.base`, không cần preview |
| **Java 25, 26, 27** | **Vẫn là API chuẩn** | Tiếp tục được cung cấp; cần xem Javadoc release đích cho thay đổi/bổ sung API |

Bài thuộc chương **Class-File API** của module Java 24. Sau khi học, bạn có thể:

1. Giải thích điểm khác nhau giữa **đặc tả định dạng `.class` trong JVMS** và **thư viện Class-File API**.
2. Nhận diện các thành phần `ClassFile`, `ClassModel`, `MethodModel`, `CodeModel`, builder, transform và constant pool.
3. Viết mã JDK 24 để **phân tích** một `.class` và xem tên field/method, phiên bản class file.
4. **Sinh** một class file thực sự và **biến đổi** một lớp bằng `ClassTransform`, sau đó kiểm tra kết quả.
5. Đánh giá rủi ro về version, verification, thuộc tính tùy chỉnh và tính tương thích khi nâng cấp công cụ xử lý bytecode.

**Tài liệu nền chính thức:** [JEP 484](https://openjdk.org/jeps/484), [Java SE 24 API — `java.lang.classfile`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/package-summary.html), [Java SE 24 API — `ClassFile`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassFile.html), [JVMS 24, Chapter 4](https://docs.oracle.com/javase/specs/jvms/se24/html/jvms-4.html).

## 2. API làm gì và không làm gì?

Một file `.class` không phải mã nguồn Java. Nó chứa **class file format** do JVMS quy định: magic number, major/minor version, constant pool, access flags, class/superclass, interfaces, fields, methods và attributes. Bytecode của mỗi method có thân nằm trong `Code` attribute.

```mermaid
flowchart LR
    A[Java source .java] -->|javac| B[Class file .class]
    B -->|ClassFile.parse| C[ClassModel]
    C -->|read| D[Fields / Methods / Attributes]
    C -->|transformClass| E[New .class bytes]
    F[ClassBuilder + CodeBuilder] -->|ClassFile.build| E
    E -->|verify / run tests| G[Check validity and behavior]
```

Ba tác vụ chính:

| Tác vụ | API trọng tâm | Ví dụ ứng dụng |
| --- | --- | --- |
| **Parse / inspect** | `ClassFile.parse(...)`, `ClassModel`, `FieldModel`, `MethodModel`, `CodeModel` | Kiểm kê method, đọc flag và class-file version, tìm thao tác bytecode |
| **Generate** | `ClassFile.build(...)`, `ClassBuilder`, `MethodBuilder`, `CodeBuilder` | Sinh adapter, proxy, serializer, mã cho framework hoặc công cụ build |
| **Transform** | `ClassFile.transformClass(...)`, `ClassTransform`, `MethodTransform`, `CodeTransform` | Instrument, đổi thân method, lọc thành phần hoặc phân tích/viết lại bytecode |

**Phân biệt giới hạn:** Class-File API không tự biên dịch Java source thành bytecode (đó là vai trò của compiler như `javac`), không tự load/chạy class vừa sinh ra, không quyết định class có tương thích runtime đích, và không tự xác minh ý nghĩa nghiệp vụ. Nó cũng không thay thế toàn bộ nhu cầu của ASM/Byte Buddy trong mọi hệ sinh thái: các thư viện này vẫn có thể cung cấp DSL, plugin và mức hỗ trợ riêng, cần so sánh theo use case.

Tính năng nằm trong **`java.base`**, với các package công khai:

- [`java.lang.classfile`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/package-summary.html): API chính và các model/builder/transform.
- [`java.lang.classfile.attribute`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/attribute/package-summary.html): các attribute của class file.
- [`java.lang.classfile.constantpool`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/constantpool/package-summary.html): entry và builder của constant pool.
- [`java.lang.classfile.instruction`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/instruction/package-summary.html): mô hình hóa instruction của `Code` attribute.

Những package này là **API công khai**. Với JDK 24, không cần `--add-exports`, `--add-opens`, `--add-modules` hay import `jdk.internal.org.objectweb.asm` để gọi chúng. Nếu ứng dụng có `module-info.java`, module `java.base` được đọc mặc định theo quy tắc JPMS.

## 3. Kiến trúc: model, element, builder, transform

### 3.1. `ClassFile` là điểm vào

`ClassFile` là **sealed interface**, cung cấp context cho thao tác với class file. Một số lời gọi quan trọng ở **đúng Javadoc JDK 24**:

```java
ClassFile cf = ClassFile.of();
ClassModel model = cf.parse(bytes);         // đọc từ byte[]
ClassModel fromDisk = cf.parse(path);       // đọc từ Path; có IOException
byte[] generated = cf.build(classDesc, cb -> { /* cấu hình builder */ });
byte[] rewritten = cf.transformClass(model, transform);
var errors = cf.verify(generated);          // List<VerifyError>
```

`ClassFile.of(...)` cũng có các tùy chọn điều chỉnh phân tích/ghi class, chẳng hạn xử lý attribute lạ, debug info, stack maps, constant-pool sharing, class hierarchy resolver. Đối với ví dụ cơ bản, nên bắt đầu bằng `ClassFile.of()` với mặc định để giảm sai sót.

### 3.2. Model là cấu trúc bất biến, được phân tích theo nhu cầu

`ClassModel` đại diện một class file. Các model con như `FieldModel`, `MethodModel`, `CodeModel` lần lượt cung cấp field, method, bytecode. Model có **giao diện bất biến** và được **phân tích lười (lazy parsing)**: truy cập `methods()` không bắt buộc phân tích toàn bộ instruction của mọi method.

| Thành phần | Điều cần đọc | Ghi chú |
| --- | --- | --- |
| `ClassModel.thisClass()` | Tên lớp dưới dạng `ClassEntry` | Có thể gọi `.asInternalName()` hoặc `.asSymbol()` |
| `ClassModel.majorVersion()` / `minorVersion()` | Class-file version | Java 24 dùng major **68**, preview class file có minor **65535** |
| `ClassModel.fields()` | Danh sách `FieldModel` | Field có tên, descriptor, flags và attributes |
| `ClassModel.methods()` | Danh sách `MethodModel` | Bao gồm cả constructor bytecode tên `<init>` |
| `MethodModel.code()` | `Optional<CodeModel>` | Method `abstract`/`native` thường không có `Code` attribute |
| `ClassModel.constantPool()` | `ConstantPool` | Reference được lưu ở nhiều loại entry có tag khác nhau |

Ngoài cách truy cập theo danh sách, có thể `for (ClassElement e : model)` hoặc `model.elementStream()` để đi lần lượt qua elements. Những `ClassElement` có thể chính là `MethodModel`, `FieldModel` hoặc attribute. Khi đi sâu vào `MethodModel`/`CodeModel`, dùng `MethodElement`/`CodeElement` tương ứng.

**Chú ý quan trọng khi lập trình công cụ:** `parse(...)` có thể hoàn thành trước khi dữ liệu sai định dạng ở sâu trong class file được chạm tới. Do đó, `IllegalArgumentException` cũng có thể xuất hiện **sau** lệnh `parse`, khi code truy cập field, method, attribute hoặc instruction. Javadoc 24 còn lưu ý model lazy **có thể không thread-safe**; đừng chia sẻ một `ClassModel` đang được lazy-inflate giữa nhiều worker thread mà chưa có chiến lược đồng bộ thích hợp.

### 3.3. Builder tạo bytes; transform biến đổi theo luồng element

Ngược với model, builder mô tả thứ cần ghi: `ClassBuilder`, `MethodBuilder`, `CodeBuilder`. Các hàm `with...` và `CodeBuilder` instruction methods hoạt động cùng nominal descriptors từ `java.lang.constant` như `ClassDesc`, `MethodTypeDesc`.

`ClassTransform` là hàm nhận một **builder** và từng **`ClassElement`**: với mỗi element, có thể giữ nguyên (`builder.with(element)`), bỏ qua hoặc thay bằng element mới. Các transform tương tự có ở tầng method và code (`MethodTransform`, `CodeTransform`) và có thể kết hợp. API còn tối ưu bằng cách chia sẻ/copy constant pool khi biến đổi, nhưng không hứa mọi phép biến đổi sẽ tự hợp lệ.

## 4. Ví dụ 1 — Đọc tên lớp, field, method và version trên JDK 24

Tạo `Sample.java`:

```java
public class Sample {
    private int count = 2;

    private void debug() { // Cố ý không được gọi: dùng cho ví dụ biến đổi
        System.out.println("debug only");
    }

    public int doubleCount() {
        return count * 2;
    }

    public static void main(String[] args) {
        System.out.println(new Sample().doubleCount());
    }
}
```

Biên dịch trên **JDK 24**:

```bash
java --version
javac --version
javac --release 24 Sample.java
java Sample
```

Kết quả ứng dụng mẫu: `4`. Bây giờ viết công cụ `InspectClass24.java`:

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.FieldModel;
import java.lang.classfile.MethodModel;
import java.nio.file.Path;

public class InspectClass24 {
    public static void main(String[] args) throws Exception {
        Path source = Path.of(args.length == 0 ? "Sample.class" : args[0]);
        ClassFile classFile = ClassFile.of();
        ClassModel model = classFile.parse(source);

        System.out.println("Class: " + model.thisClass().asInternalName());
        System.out.printf("Version: %d.%d%n",
                model.majorVersion(), model.minorVersion());

        for (FieldModel f : model.fields()) {
            System.out.println("Field: " + f.fieldName().stringValue());
        }
        for (MethodModel m : model.methods()) {
            System.out.println("Method: " + m.methodName().stringValue()
                    + " " + m.methodType().stringValue());
        }

        var errors = classFile.verify(model);
        System.out.println("Verification errors: " + errors.size());
        errors.forEach(System.out::println);
    }
}
```

Thực thi:

```bash
javac --release 24 InspectClass24.java
java InspectClass24 Sample.class
```

Bạn sẽ thấy kiểu `Sample`, `Version: 68.0`, field `count`, các method `<init>`, `debug`, `doubleCount`, `main` (kèm descriptor) và `Verification errors: 0` đối với class file hợp lệ vừa tạo. Thứ tự dòng phụ thuộc vào thứ tự các thành phần trong file `.class`. `methodType().stringValue()` là **descriptor JVM**, chẳng hạn `()I` cho method trả về `int`; nó không phải chuỗi chữ ký Java với tên kiểu đầy đủ.

Có thể so sánh với công cụ JDK độc lập:

```bash
javap -p -v Sample.class
```

`javap` là cách kiểm tra bên ngoài chương trình; `ClassFile.parse` phù hợp khi bạn cần tích hợp logic phân tích vào tool/framework Java. Lưu ý ví dụ này **không tự load hay thực thi bytecode** của `Sample.class` khi parse.

### Xử lý dữ liệu không tin cậy

Khi file `.class` đến từ nguồn bên ngoài, đừng chỉ đặt `try/catch` quanh `parse(...)`:

```java
try {
    ClassModel model = ClassFile.of().parse(untrustedBytes);
    // Các accessor ở đây vẫn có thể báo IllegalArgumentException do lazy parsing
    model.methods().forEach(m -> System.out.println(m.methodName().stringValue()));
} catch (IllegalArgumentException malformed) {
    System.err.println("Class file không hợp lệ hoặc không được runtime hỗ trợ: "
            + malformed.getMessage());
}
```

Trong ứng dụng thật, thêm giới hạn kích thước đầu vào, kiểm soát số file, quyền đọc và xử lý `IOException` khi đọc từ `Path`. `ClassFile` không phải cơ chế sandbox để chạy mã nguồn không tin cậy.

## 5. Ví dụ 2 — Sinh một class file có `main()` bằng API chuẩn

Ví dụ tiếp theo tạo `GeneratedHello.class` hoàn toàn bằng builder. Không cần tự ghép `0xCAFEBABE`, địa chỉ instruction hay index constant pool.

Tạo `GenerateHello24.java`:

```java
import java.lang.classfile.ClassFile;
import java.lang.constant.ClassDesc;
import java.lang.constant.ConstantDescs;
import java.lang.constant.MethodTypeDesc;
import java.nio.file.Files;
import java.nio.file.Path;

public class GenerateHello24 {
    public static void main(String[] args) throws Exception {
        ClassFile cf = ClassFile.of();

        ClassDesc generatedClass = ClassDesc.of("GeneratedHello");
        ClassDesc system = ClassDesc.of("java.lang.System");
        ClassDesc printStream = ClassDesc.of("java.io.PrintStream");

        MethodTypeDesc mainType = MethodTypeDesc.of(
                ConstantDescs.CD_void, ConstantDescs.CD_String.arrayType());
        MethodTypeDesc printlnType = MethodTypeDesc.of(
                ConstantDescs.CD_void, ConstantDescs.CD_String);

        byte[] bytes = cf.build(generatedClass,
                cb -> cb.withFlags(ClassFile.ACC_PUBLIC)
                        .withMethodBody(ConstantDescs.INIT_NAME,
                                ConstantDescs.MTD_void,
                                ClassFile.ACC_PUBLIC,
                                code -> code.aload(0)
                                        .invokespecial(ConstantDescs.CD_Object,
                                                ConstantDescs.INIT_NAME,
                                                ConstantDescs.MTD_void)
                                        .return_())
                        .withMethodBody("main", mainType,
                                ClassFile.ACC_PUBLIC | ClassFile.ACC_STATIC,
                                code -> code.getstatic(system, "out", printStream)
                                        .ldc("Hello Class-File API")
                                        .invokevirtual(printStream, "println", printlnType)
                                        .return_()));

        var errors = cf.verify(bytes);
        if (!errors.isEmpty()) {
            throw new IllegalStateException("Invalid generated class: " + errors);
        }
        Files.write(Path.of("GeneratedHello.class"), bytes);
        System.out.println("Generated " + bytes.length + " bytes");
    }
}
```

Thử trên JDK 24:

```bash
javac --release 24 GenerateHello24.java
java GenerateHello24
java GeneratedHello
javap -c GeneratedHello
```

Kết quả chạy class được tạo:

```text
Hello Class-File API
```

Giải thích các phần quan trọng:

- `ClassDesc` và `MethodTypeDesc` diễn tả **tên lớp, kiểu trả về và tham số** bằng đối tượng có kiểm tra cấu trúc, thay cho việc tự ghép các chuỗi JVM descriptor dễ sai.
- `withMethodBody("<init>", ...)` sinh constructor mặc định, với `aload(0)` và `invokespecial Object.<init>()`, rồi `return_()`.
- `withMethodBody("main", ...)` sinh method `public static void main(String[] args)`, đọc `System.out`, đẩy chuỗi lên operand stack (`ldc`), gọi `PrintStream.println` và `return`.
- Builder sinh **bytes**; `Files.write` là bước ghi ra file. **Tạo file** khác với **load class hoặc gọi `main`**, vì thế vẫn cần `java GeneratedHello` để kiểm thử đường thực thi.

`ClassFile.of().build(...)` mặc định hướng tới **class file version mà JDK hiện tại hỗ trợ**. Với JDK 24, class file mới thường có major **68**. Khi chạy generator tương tự trên JDK 27, kết quả mặc định có thể có major **71** và không chạy trên JDK 24. Có thể cấu hình `.withVersion(...)` khi cần nhắm version cũ, nhưng chỉ sửa version header **không đảm bảo** bytecode, attributes và tham chiếu API tương thích runtime cũ. Phải kiểm tra tính hợp lệ và thử trên JDK đích.

## 6. Ví dụ 3 — Biến đổi một `.class` qua `ClassTransform`

Đây là ví dụ **học thuật có kiểm soát**: bỏ method private `debug()` vốn **không được gọi** của `Sample` ở mục 4. Nếu xóa một method đang được gọi, class file có thể vẫn parse được nhưng ứng dụng có thể lỗi `NoSuchMethodError` khi chạy; chỉ thao tác trên **bản sao file thử nghiệm**.

Viết `StripDebug24.java`:

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.ClassTransform;
import java.lang.classfile.MethodModel;
import java.nio.file.Files;
import java.nio.file.Path;

public class StripDebug24 {
    public static void main(String[] args) throws Exception {
        ClassFile cf = ClassFile.of();
        ClassModel input = cf.parse(Path.of("Sample.class"));

        ClassTransform removeDebug = ClassTransform.dropping(element ->
                element instanceof MethodModel method
                        && method.methodName().stringValue().equals("debug"));

        byte[] modified = cf.transformClass(input, removeDebug);
        var errors = cf.verify(modified);
        if (!errors.isEmpty()) {
            throw new IllegalStateException("Invalid transform: " + errors);
        }

        // Tên class bên trong bytes VẪN là Sample, đây chỉ là file để kiểm tra.
        Files.write(Path.of("SampleStripped.class"), modified);

        ClassModel result = cf.parse(modified);
        System.out.println("Methods after transform:");
        result.methods().forEach(method ->
                System.out.println(method.methodName().stringValue()));
    }
}
```

Biên dịch và thử:

```bash
javac --release 24 StripDebug24.java
java StripDebug24
java InspectClass24 SampleStripped.class
```

Danh sách method cuối **không còn `debug`**; các method khác vẫn được liệt kê. `SampleStripped.class` là **tên file bản sao** và **không đổi tên class nội bộ** (`thisClass()` vẫn là `Sample`); không thể chạy bằng `java SampleStripped` như thể đã tạo một lớp Java mới. Để triển khai class mới thực sự, còn phải tính đến internal name, đường dẫn, classloader, chữ ký và các liên kết với các lớp khác.

`ClassTransform.dropping(...)` là cách ngắn gọn cho trường hợp lọc một element. Khi cần thay instruction, có thể dùng `CodeTransform` rồi gắn vào `MethodTransform`/`ClassTransform`; khi chỉ phân tích, không cần biến đổi bytes. Javadoc Java 24 mô tả mô hình này như một phép biến đổi theo luồng element: **giữ, bỏ hoặc thay** từng phần, với tối ưu chia sẻ constant pool mặc định.

## 7. Kiểm tra tính đúng đắn: `verify` không thay cho kiểm thử runtime

`ClassFile.verify(...)` trả về `List<VerifyError>`; danh sách rỗng nghĩa là **không phát hiện lỗi xác minh nào theo trình xác minh API**. Nó hữu ích sau `build` và `transformClass`, nhưng **không** chứng minh rằng mọi class sẽ được load thành công trong môi trường ứng dụng thật hoặc hành vi nghiệp vụ vẫn đúng.

Một quy trình kiểm tra hữu ích:

1. **Kiểm tra bytes:** `ClassFile.of().parse(...)`, đọc `majorVersion()`/`minorVersion()`, rồi gọi `verify(...)` trên kết quả.
2. **Kiểm tra cấu trúc:** xem methods, fields, constant pool và attributes quan trọng; đối chiếu với `javap -v` khi cần.
3. **Kiểm tra phân giải phụ thuộc:** code có thể tham chiếu lớp/method không nằm trên runtime classpath/module path. `verify` không thể thay cho việc load/link trong hệ thống đích.
4. **Kiểm tra hành vi:** chạy unit/integration test với classloader, thư viện, module path và JDK thật. Với instrumentation, kiểm thử `StackMapTable`, exception handlers, lambda/invokedynamic, record/nestmate/sealed và những class đặc thù thực tế.
5. **Kiểm tra tương thích phiên bản:** chạy tool và class được tạo trên các JDK có trong ma trận hỗ trợ, không chỉ trong IDE của người viết.

**Những lỗi hoặc giả định sai dễ gặp:**

| Hiện tượng | Nguyên nhân khả dĩ | Cách xử lý |
| --- | --- | --- |
| `package java.lang.classfile does not exist` | Đang dùng JDK 21/23 hoặc biên dịch với `--release` nhỏ hơn 24 | Dùng JDK 24+ với `--release 24` trở lên, hoặc giữ thư viện bytecode thích hợp cho runtime cũ |
| `NoSuchMethodError` khi chạy tool Class-File API | Compile theo JDK mới hơn nhưng runtime thiếu method được bổ sung sau Java 24 | Khóa JDK runtime, so sánh `@since` theo Javadoc đích và build bằng `--release` phù hợp |
| `UnsupportedClassVersionError` | Class file có major version lớn hơn JVM đích, ví dụ 68 chạy trên Java 21 | Hạ target một cách hợp lệ hoặc biên dịch/sinh lại class tương thích với JVM đích |
| `IllegalArgumentException` sau khi `parse` đã trả model | Lazy parsing phát hiện class file malformed khi đi sâu vào model | Bao `try/catch` cả quá trình duyệt; xác nhận nguồn và giới hạn input |
| `ClassFile.verify(...)` báo lỗi stack map, nhãn, instruction | Logic sinh/biến đổi code vi phạm ràng buộc JVMS | Kiểm tra `CodeBuilder`, control-flow, stackmaps và class hierarchy resolver |
| File sau transform không chạy dù `verify` rỗng | Đã bỏ method còn được gọi, thiếu class phụ thuộc hoặc đổi signature | Kiểm tra liên kết runtime và regression tests; không chỉ đọc số lỗi verifier |
| Mất/custom attribute khác mong đợi | Attribute chưa biết hoặc phụ thuộc offsets/constant-pool bị sửa | Xem `AttributeMapper`, `AttributesProcessingOption`, chính sách giữ/bỏ thuộc tính |
| Kết quả xử lý class JDK mới lỗi trên tool JDK 24 | Tool JDK 24 không hỗ trợ định dạng class file major version mới | Cập nhật JDK chạy tool hoặc giới hạn input về class-file version phù hợp |

### Hai điểm kỹ thuật cần cân nhắc khi biến đổi bytecode

**Constant pool và attribute:** Class-File API giữ các tham chiếu qua constant-pool entries và hỗ trợ chia sẻ pool khi transform để tối ưu tốc độ/copy bytes. Không nên tự sửa index constant pool trong `byte[]`. Các attribute tùy chỉnh hoặc không nhận diện được có thể cần `AttributeMapper` và chính sách `ClassFile.AttributesProcessingOption` phù hợp; việc bỏ một attribute có thể thay đổi dữ liệu debug, tooling hoặc framework.

**Stack maps và class hierarchy:** Khi sửa control flow/instruction, cách tạo stack maps phụ thuộc ràng buộc bytecode và thông tin quan hệ lớp. Tùy chọn `ClassFile.StackMapsOption` và `ClassFile.ClassHierarchyResolverOption` có thể ảnh hưởng độ chính xác. Trong agent hoặc môi trường có classloader riêng, resolver mặc định có thể không nhìn thấy toàn bộ hệ lớp. Đừng tắt stack map chỉ để né lỗi verifier nếu chưa hiểu yêu cầu class-file version.

## 8. Ứng dụng thực tế và quyết định chọn công cụ

| Nhu cầu thực tế | Mức phù hợp của Class-File API | Điều cần đo/kiểm thử |
| --- | --- | --- |
| Quét artifact tìm lớp/method/descriptor | Rất phù hợp | Tốc độ trên JAR lớn, class file hỏng, version hỗ trợ |
| Tạo classes cho framework/serialization | Phù hợp | Bytecode verification, classloader, caching và bộ nhớ |
| Instrument method để ghi metrics/tracing | Phù hợp nhưng cần hiểu bytecode | Control flow, exception handlers, stackmaps, JDK/framework đích |
| Chỉnh sửa attributes hoặc constant pool đặc thù | Phù hợp khi có mapper/option chính xác | Unknown attributes, tính bảo toàn thông tin và tương thích |
| Thay toàn bộ ASM/Byte Buddy trong sản phẩm lớn | Tùy use case, không mặc định | Migration cost, plugin hiện hữu, API DSL, hiệu năng, chất lượng test |
| Muốn dịch mã nguồn `.java` thành `.class` | Dùng compiler, không phải công việc trực tiếp của API này | Phiên bản `javac`, `--release`, dependencies và annotation processing |

Những khả năng **Stream Gatherers, Class-File API, virtual threads không còn bị ghim khi khóa `synchronized`, AOT class loading/linking và ML-KEM/ML-DSA** đều là các điểm đáng chú ý của JDK 24, nhưng **không phụ thuộc lẫn nhau**. Dùng `ClassFile` để xây dựng công cụ đọc bytecode không tự kích hoạt AOT, mật mã hậu lượng tử hoặc thay đổi hành vi điều phối virtual threads; chúng có cơ chế cấu hình/kiểm thử riêng.

## 9. Tương thích khi nâng cấp JDK

### 9.1. Phân biệt version của API và của class file

Hai version dễ bị nhầm:

- **Version API:** công cụ của bạn gọi `java.lang.classfile.ClassFile` và các method có trên JDK đang chạy. API chuẩn có mặt từ **Java 24**; method mới xuất hiện sau đó vẫn phải kiểm tra `@since`.
- **Version dữ liệu:** mỗi `.class` có **major/minor version** theo JVMS. JDK 24 có class major **68**; JDK 25 = **69**, JDK 26 = **70**, JDK 27 = **71**. Tool chạy trên JDK cũ hơn có thể không đọc được class file mới hơn.

Một file `.class` sử dụng preview feature của Java 24 có thể có **minor version 65535** (ví dụ `68.65535`) và chỉ được JVM phù hợp của cùng release xử lý khi preview được bật. Đó là vấn đề **của class file chứa preview bytecode**, **không** có nghĩa bản thân `java.lang.classfile` là preview: Class-File API đã chính thức từ Java 24.

### 9.2. Khi build tool trên JDK mới mà phải hỗ trợ Java 24

Trong pipeline CI, có thể biên dịch nguồn công cụ trên một JDK mới bằng `--release 24` **nếu compiler đích còn hỗ trợ release đó**, và xác nhận không dùng API Class-File mới xuất hiện sau Java 24. Tuy nhiên, dữ liệu `.class` do tool **sinh ra** vẫn cần chỉ định và kiểm thử **class-file version** riêng: `--release 24` ảnh hưởng tới **code của chính tool**, không tự ép mọi output từ `ClassFile.build(...)` thành `.class` 68 khi tool chạy trên JDK khác.

Nếu cần hỗ trợ nhiều bản JDK, hãy ghi ma trận rõ ràng:

| Thành phần | Cần khai báo |
| --- | --- |
| JDK biên dịch công cụ | Ví dụ `javac 27` với `--release 24` |
| JDK chạy công cụ | Ví dụ Java 24 hoặc Java 27; đây là bản **quyết định** API và class version mặc định |
| Class-file version **đầu vào** | Ví dụ major 61/65/68; không vượt mức parser của JDK chạy |
| Class-file version **đầu ra** | Ví dụ major 68 và minor 0 nếu thật sự hỗ trợ Java 24 |
| JDK chạy **class được tạo** | Thử trên JVM mục tiêu, không chỉ dựa vào `verify` |
| API/module thư viện mà bytecode tham chiếu | Có tồn tại ở runtime đích và nằm trên classpath/module path không? |

### 9.3. Cách nâng cấp phù hợp hiện nay

Vì Java 24 **không phải release LTS**, khi quyết định runtime sản phẩm nên tra cứu bản JDK hiện được nhà cung cấp hỗ trợ và yêu cầu của hệ thống. Phần lớn logic dựa vào Class-File API chuẩn có thể chuyển theo hướng biên dịch/kiểm thử bằng JDK mới hơn; nhưng phải rà soát sự thay đổi của API, các class-file attributes/instruction mới và JDK được hỗ trợ. Tránh dùng `sun.*`, `jdk.internal.*` hoặc API bytecode nội bộ như giải pháp lâu dài; lựa chọn lớp công khai `java.lang.classfile` là hướng có cơ sở chuẩn từ Java 24.

## 10. Checklist thực hành và tham khảo

Khi làm bài hoặc áp dụng Class-File API cho tool/framework:

1. Xác nhận `java --version`, `javac --version` và target `--release` là **24 trở lên**; Class-File API chuẩn không cần `--enable-preview`.
2. Xác nhận bạn đang đọc **Javadoc của JDK đích**, không dùng một method JDK 27 trong ví dụ được quảng bá là chạy trên JDK 24.
3. Đọc `.class` bằng `ClassFile.parse`, kiểm tra `ClassModel.thisClass()`, `majorVersion()` và phần dữ liệu thực sự cần thiết.
4. Sinh hoặc transform qua builder/transform công khai; ưu tiên `ClassDesc`/`MethodTypeDesc` thay vì thao tác raw offset hoặc constant-pool index.
5. Gọi `ClassFile.verify` cho output, rồi chạy `javap` và regression tests trên đúng JVM, classloader và module path mục tiêu.
6. Với input không tin cậy, xử lý `IOException`, `IllegalArgumentException` do lazy parsing, size limit và các attribute không nhận diện được.
7. Khi chuyển JDK, kiểm tra version của **công cụ**, **class file đầu vào**, **class file đầu ra**, **runtime thực thi**, và cập nhật danh sách thư viện bytecode phụ thuộc.

### Nguồn chính thức

1. [OpenJDK — JEP 484: Class-File API](https://openjdk.org/jeps/484) — quyết định chuẩn hóa trong JDK 24; đối chiếu [JEP 457](https://openjdk.org/jeps/457) và [JEP 466](https://openjdk.org/jeps/466) khi cần lịch sử preview.
2. [Java SE 24 & JDK 24 API — `java.lang.classfile`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/package-summary.html) — tài liệu chi tiết về parsing, generating, transforming, builders, attributes và constant pool.
3. [JDK 24 API — `ClassFile`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassFile.html), [`ClassModel`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassModel.html), [`ClassTransform`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassTransform.html), [`ClassBuilder`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassBuilder.html) — chữ ký phương thức đúng phiên bản 24.
4. [JVMS Java SE 24, Chapter 4 — The Class File Format](https://docs.oracle.com/javase/specs/jvms/se24/html/jvms-4.html) — cấu trúc `.class`, major/minor version, constant pool và ràng buộc bytecode.
5. [JDK 24 Migration Guide — Significant Changes](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html) — xác nhận Class-File API là API chuẩn trong bản phát hành 24.
6. [Java SE 27 & JDK 27 API — `ClassFile`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.html) — đối chiếu hiện trạng API sau Java 24; khi dùng JDK 25–27 cần mở chính Javadoc release đó để xác minh phương thức bổ sung.
