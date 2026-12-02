# Class-file major version 68 và dấu hiệu bytecode dùng preview

> **Chương:** Cờ tính năng và tương thích · **Module:** `JAVA_VERSION_JAVA24` · **Mốc kiểm chứng:** 29/11/2026.  
> Bài này áp dụng quy tắc class-file của Java SE 24 để phân biệt bytecode Java 24 thông thường với bytecode phụ thuộc *preview*, điều tra lỗi khi chạy trên JDK khác phiên bản và thiết kế kiểm thử/nâng cấp. Các nguyên tắc major/minor vẫn được đặc tả JVM hiện hành duy trì; ví dụ chạy Java 24 dành cho kiểm thử tương thích có chủ đích.

## 1. Bài toán: vì sao hai file `.class` đều là Java 24 nhưng khả năng chạy lại khác nhau?

Một ứng dụng được biên dịch bằng JDK 24 có thể tạo ra hai file `.class` nhìn gần như giống nhau:

| Header class-file | Ý nghĩa | Điều kiện JVM nạp lớp |
| --- | --- | --- |
| **major 68, minor 0** (`68.0`) | Định dạng class-file chuẩn của Java SE 24, không gắn phụ thuộc preview | JVM **Java 24 hoặc mới hơn** hỗ trợ major 68; vẫn cần API/thư viện tương thích |
| **major 68, minor 65535** (`68.65535`) | Class-file **phụ thuộc preview của riêng Java SE 24** | **Chỉ JVM Java 24** với `--enable-preview`; JDK 25 trở lên **không được nạp** lớp này, kể cả bật preview |
| **major 69, minor 0** (`69.0`) | Class-file chuẩn của Java SE 25 | JVM Java 25 hoặc mới hơn; **Java 24 không nạp** |
| **major 65, minor 0** (`65.0`) | Class-file chuẩn của Java SE 21 | JVM Java 21 hoặc mới hơn, nếu các phụ thuộc khác tương thích |

Quy tắc đến từ [Java Virtual Machine Specification (JVMS) 24 `4.1](https://docs.oracle.com/javase/specs/jvms/se24/html/jvms-4.html) và còn được giữ trong [JVMS 27](https://docs.oracle.com/javase/specs/jvms/se27/html/jvms-4.html): JVM của mỗi bản Java hỗ trợ các major trong phạm vi của nó; khi `major_version >= 56` (Java 12 trở đi), `minor_version` hợp lệ phải là **0** hoặc **65535**; lớp có minor 65535 ràng buộc vào preview của **đúng** Java release tương ứng.

**Điểm quan trọng:** `68` là **phiên bản của định dạng class-file**, không phải số phiên bản nguồn, số build của javac, nhãn vendor hay bằng chứng mã đã dùng một JEP cụ thể. Biên dịch trên JDK mới hơn với `--release 24` cũng có thể tạo ra `68.0`. Chỉ kiểm tra `major` không đủ để đánh giá khả năng tương thích.

## 2. Đọc 8 byte đầu của file class

Theo JVMS, cấu trúc header bắt đầu như sau:

```text
Offset (hex)   Độ dài   Trường              Ý nghĩa
0x00           4 byte   magic               CA FE BA BE
0x04           2 byte   minor_version       số nguyên không dấu, big-endian
0x06           2 byte   major_version       số nguyên không dấu, big-endian
0x08           ...      constant_pool_count và các thành phần khác
```

Hai ví dụ Java 24:

```text
CA FE BA BE 00 00 00 44   = major 0x0044 (68), minor 0x0000 (0)
CA FE BA BE FF FF 00 44   = major 0x0044 (68), minor 0xFFFF (65535)
```

`0xCAFEBABE` là dấu nhận diện định dạng class-file; `0x44` trong ví dụ có giá trị thập phân **68**. Số `65535` có giá trị hexa là `0xFFFF`, là **giá trị của trường minor**, không phải một access flag, annotation hay opcode mới.

### Bảng đối chiếu nhanh các phiên bản liên quan

| Java SE | Class-file major | Ghi chú |
| --- | ---: | --- |
| 8 | 52 | Định dạng nền thường gặp của thư viện cũ |
| 11 | 55 | Nhánh trước quy tắc minor 65535 dành cho preview |
| 17 | 61 | LTS |
| 21 | 65 | LTS |
| 22 | 66 | Trước Java 24 |
| 23 | 67 | Trước Java 24 |
| **24** | **68** | Đối tượng của bài này |
| 25 | 69 | LTS; class-file 68.0 vẫn có thể nạp |
| 26 | 70 | Java release sau 25 |
| 27 | 71 | Java release sau 26 |

Không suy rằng JVM Java 24 có thể nạp class major `69` chỉ vì code chỉ gọi các API đã có từ Java 8. JVM xem **class-file version** trước khi thực thi logic.

Nguồn: [Bảng 4.1-A của JVMS 24](https://docs.oracle.com/javase/specs/jvms/se24/html/jvms-4.html#jvms-4.1), [API `ClassFile.JAVA_24_VERSION`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassFile.html).

## 3. Preview là cơ chế theo từng release

Một tính năng *preview* có thiết kế được công bố để thử nghiệm rộng rãi nhưng **chưa là cam kết API/ngôn ngữ lâu dài**. Nó có thể thay đổi, tiếp tục preview hoặc trở thành tính năng chuẩn ở release sau. Để biên dịch và chạy code dùng preview của Java **24**:

1. Dùng **compiler JDK 24** và khai báo `--enable-preview --release 24` (hoặc `--enable-preview -source 24`).
2. Chạy class phụ thuộc preview bằng **JVM Java 24** với `--enable-preview`.
3. Kiểm tra **từng** `.class`, thay vì chỉ xem cấu hình của dự án hoặc cờ được truyền khi biên dịch.
4. Khi nâng JDK, **biên dịch lại mã nguồn theo release mới và xử lý thay đổi của tính năng**; không sửa header bằng tay và cũng không mong `--enable-preview` của JVM mới nạp được `68.65535`.

Sơ đồ quyết định:

```mermaid
flowchart TD
    A["Đọc major/minor của lớp"] --> B{"major có được JVM đích hỗ trợ?"}
    B -- "Không" --> C["Không nạp: cần runtime mới hoặc biên dịch lại"]
    B -- "Có" --> D{"minor = 65535?"}
    D -- "Không (minor = 0)" --> E["Qua kiểm tra phiên bản; tiếp tục xác minh API và phụ thuộc"]
    D -- "Có" --> F{"major thuộc đúng release JVM đang chạy?"}
    F -- "Không" --> G["Không nạp dù đã --enable-preview"]
    F -- "Có" --> H{"Có --enable-preview khi chạy?"}
    H -- "Không" --> I["Không nạp: preview đang tắt"]
    H -- "Có" --> J["Qua kiểm tra phiên bản preview; vẫn cần verify/link/test"]
```

`--enable-preview` là **cờ cấp compiler/runtime**. Minor `65535` mới là dấu hiệu được ghi **trong file class** để JVM thực thi quy tắc nạp. Bật cờ này không làm mọi `.class` tự động thành preview; mã dùng preview mới khiến compiler đánh dấu class phụ thuộc preview. Trái lại, mã được đánh dấu preview vẫn cần cờ lúc nạp. Xem [Oracle Java 24 Preview Features](https://docs.oracle.com/en/java/javase/24/language/preview-language-and-vm-features.html).

> **Giới hạn của việc quét header:** Minor `0` cho biết lớp **không mang cờ phụ thuộc preview trong class-file**, nhưng không chứng minh toàn bộ ứng dụng không dùng *preview API* theo cách gián tiếp, không gọi incubator module, không phụ thuộc JVM flag experimental, không có phụ thuộc JNI hoặc không dùng API chỉ xuất hiện từ Java 24. Quét class-file phải được kết hợp với kiểm thử thực tế và rà soát dependency.

## 4. Thực hành đối chiếu Java 24 chuẩn và Java 24 preview

Bài lab cần **JDK 24 thực sự** để tái hiện preview của Java 24. Vì Java 24 là bản phát hành non-LTS đã hết kỳ hỗ trợ thông thường, chỉ thực hiện trong môi trường thử nghiệm cô lập; hệ thống triển khai mới nên chọn nhánh JDK còn được bảo trì.

### Trường hợp A: mã Java 24 không dùng preview

Tạo `Plain24.java`:

```java
public class Plain24 {
    public static void main(String[] args) {
        System.out.println("Plain Java 24");
    }
}
```

Biên dịch:

```text
javac -version
javac --release 24 -d out Plain24.java
javap -verbose -classpath out Plain24
java -classpath out Plain24
```

Trong kết quả `javap -verbose`, tìm hai dòng:

```text
minor version: 0
major version: 68
```

Đây là class-file **`68.0`**. Không cần `--enable-preview`. Nếu khởi chạy trên JVM Java 21, ứng dụng sẽ bị từ chối vì major 68 cao hơn major tối đa 65 của Java 21. Trên JVM mới hơn hỗ trợ major 68, việc nạp vẫn có thể bị chặn bởi API hay phụ thuộc không tương thích, dù version hợp lệ.

### Trường hợp B: mã dùng một preview language feature của Java 24

Java 24 có tính năng **Primitive Types in Patterns, `instanceof`, and `switch` (Second Preview — JEP 488)**. Ví dụ dưới đây kiểm tra một `int` có biểu diễn chính xác thành `byte` hay không; cú pháp `value instanceof byte b` là *preview* trong Java 24.

Tạo `Preview24.java`:

```java
public class Preview24 {
    public static void main(String[] args) {
        int value = 120;
        if (value instanceof byte b) { // JEP 488: preview trong Java 24
            System.out.println("Phù hợp byte: " + b);
        }
    }
}
```

Biên dịch và kiểm tra bằng **JDK 24**:

```text
javac --enable-preview --release 24 -Xlint:preview -d out Preview24.java
javap -verbose -classpath out Preview24
```

Kết quả chứa:

```text
minor version: 65535
major version: 68
```

Chạy:

```text
java -classpath out Preview24
# Kết quả: JVM từ chối nạp lớp preview khi chưa bật tính năng

java --enable-preview -classpath out Preview24
# Kết quả: Phù hợp byte: 120
```

Với `68.65535`, hãy thử Java 25/26/27 (nếu có môi trường thử nghiệm): **cả có và không có `--enable-preview` đều không thể nạp lớp ấy**, vì preview của Java 24 không phải preview của Java 25/26/27. Không nên trích nguyên văn thông báo `UnsupportedClassVersionError` để xây logic kiểm tra: câu chữ có thể khác giữa JVM và bản vá; tiêu chí chuẩn là **major/minor** cùng phiên bản JVM.

Tài liệu ví dụ: [JDK 24 Type Patterns with Primitive Types](https://docs.oracle.com/en/java/javase/24/language/type-patterns.html), [JDK 24 Safe Casting with `instanceof`](https://docs.oracle.com/en/java/javase/24/language/safe-casting-instanceof-and-switch.html).

### Điều không nên suy ra từ hai phép thử

- Bật `--enable-preview` khi biên dịch **không tự bảo đảm** mọi class output có minor 65535: đọc kết quả thực tế bằng `javap` để xác định class nào phụ thuộc preview.
- `javap` **phân tích bytecode** nên có thể đọc header mà không thực thi `main`; đọc được bằng `javap` không có nghĩa là JVM đích sẽ nạp được.
- `68.65535` không cho biết tính năng preview **cụ thể** nào đã được dùng; phải xem source, warning từ compiler/JEP, dependency và bytecode.
- Cờ preview không giải quyết tương thích **API đã đổi**, lỗi classpath, lỗi verifier khác hoặc rủi ro runtime bảo mật.

## 5. Kiểm tra bằng Class-File API chuẩn hóa từ Java 24

**Class-File API (JEP 484)** là API **chuẩn** được hoàn thiện trong Java 24, tại package `java.lang.classfile`. Đây là lựa chọn bền vững hơn việc viết parser tùy tiện hoặc dùng API nội bộ `com.sun.tools.classfile` khi cần kiểm tra/tạo/chuyển đổi class-file. API này cung cấp các trường và hằng số đúng nghĩa:

- `ClassFile.JAVA_24_VERSION == 68`.
- `ClassFile.PREVIEW_MINOR_VERSION == 65535`.
- `ClassModel.majorVersion()`, `ClassModel.minorVersion()` đọc version sau khi parse.
- `ClassFile.of().parse(Path)` đọc và phân tích một tệp `.class` theo khả năng của runtime đang dùng.

Ví dụ `InspectClassVersion.java`, chạy với JDK 24 (hoặc JDK mới hơn tương thích API):

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.nio.file.Path;

public class InspectClassVersion {
    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException("Usage: java InspectClassVersion file.class");
        }

        ClassModel model = ClassFile.of().parse(Path.of(args[0]));
        int major = model.majorVersion();
        int minor = model.minorVersion();

        if (major >= 56 && minor != 0
                && minor != ClassFile.PREVIEW_MINOR_VERSION) {
            throw new IllegalStateException("Minor không hợp lệ: " + minor);
        }

        System.out.printf("Class version: %d.%d%n", major, minor);
        if (minor == ClassFile.PREVIEW_MINOR_VERSION) {
            System.out.println("CẢNH BÁO: Class phụ thuộc preview của release "
                    + (major - 44));
        } else {
            System.out.println("Không có dấu preview tại class-file header");
        }
    }
}
```

```text
javac --release 24 InspectClassVersion.java
java InspectClassVersion out/Plain24.class
# Class version: 68.0
# Không có dấu preview tại class-file header

java InspectClassVersion out/Preview24.class
# Class version: 68.65535
# CẢNH BÁO: Class phụ thuộc preview của release 24
```

Phép trừ `major - 44` dùng được cho các Java SE release hiện đại liên tiếp từ Java 5, nhưng nếu viết công cụ dùng chung cần đối chiếu bảng JVMS thay vì suy phiên bản cho mọi major lịch sử (đặc biệt Java 1.0/1.1 và trường hợp không hỗ trợ). Parser có thể từ chối file lỗi hoặc major mới hơn phiên bản runtime của chính công cụ; khi đó hãy chạy công cụ trên JDK có khả năng đọc định dạng tương ứng.

**Lưu ý:** `Class-File API` là tính năng đã chuẩn hóa, **không cần** `--enable-preview` chỉ để dùng `ClassFile`/`ClassModel`; việc phân tích bytecode không phải là nạp lớp vào JVM để chạy.

Nguồn: [ClassFile Java 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassFile.html), [ClassModel Java 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassModel.html), [ClassFileVersion Java 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassFileVersion.html).

## 6. Thư viện JAR, class lồng nhau và multi-release JAR

**JAR không có một major/minor duy nhất**: mỗi `.class` mang header riêng, kể cả `module-info.class` và các lớp sinh bởi compiler. Dự án có thể chứa `Plain24.class` (68.0), `Preview24.class` (68.65535), dependency Java 21 (65.0) và tài nguyên không phải bytecode.

Kiểm tra một lớp trong JAR:

```text
jar tf app.jar
javap -verbose -classpath app.jar com.example.App
```

Nếu JAR có `META-INF/versions/N/...` (multi-release JAR), có thể tồn tại nhiều biến thể cùng tên lớp cho các Java release khác nhau. Xem manifest `Multi-Release: true` và chỉ rõ phiên bản cần phân tích, ví dụ:

```text
javap --multi-release 24 -verbose -classpath app.jar com.example.App
```

Để đánh giá triển khai, kiểm tra **lớp thực sự được chọn bởi JVM đích** cùng các lớp có thể được tải về sau, chứ không chỉ lớp `main`. Một `.class` được đóng gói dưới đường dẫn multi-release có minor 65535 cũng vẫn chịu quy tắc preview; cấu trúc JAR không vô hiệu hóa giới hạn. Quét các mục `.class` trong JAR và JAR lồng (ví dụ ứng dụng được đóng gói dạng executable fat JAR) bằng công cụ build phù hợp hoặc một script phân tích archive có kiểm soát.

### Dấu hiệu khi đọc lỗi runtime

| Dấu hiệu | Cách hiểu và xử lý |
| --- | --- |
| `UnsupportedClassVersionError`, runtime hỗ trợ class-file đến 65 nhưng gặp 68.0 | JVM đang chạy **Java 21** với bytecode Java 24; nâng runtime đủ major hoặc biên dịch lại với `--release` phù hợp |
| `UnsupportedClassVersionError` kèm thông báo preview chưa bật, gặp 68.65535 trên JDK 24 | Chạy Java 24 với `--enable-preview` nếu đúng mục đích lab/test |
| Gặp 68.65535 trên JDK 25+ dù đã bật preview | Không có cờ khắc phục; **sửa source và biên dịch lại** theo JDK mới, kiểm tra thay đổi tính năng |
| `javap` báo lỗi không đọc được phiên bản quá mới | Dùng `javap` từ JDK hiểu major của class đang xem |
| Version major/minor hợp lệ nhưng `NoSuchMethodError`, `NoClassDefFoundError` hoặc lỗi module | Kiểm tra classpath/module path, API target, binary compatibility và runtime dependencies; header chỉ là một phần của phép kiểm |

**Không sửa** byte `FF FF` thành `00 00` hoặc đổi major để “qua” JVM. Điều đó tạo binary không có bảo đảm đúng ngữ nghĩa, có thể không verify, gây lỗi liên kết hoặc che mất chênh lệch API cần sửa ở source.

## 7. Tương thích của `--release`, cờ preview và các khả năng Java 24

| Cách biên dịch/cơ chế | Class-file output thường gặp | Có phải preview class-file? |
| --- | --- | --- |
| `javac --release 21` cho nguồn dùng API Java 21 | 65.0 | Không |
| `javac --release 24` cho code Java 24 chuẩn | 68.0 | Không |
| `javac --release 24 --enable-preview` và nguồn **thực sự sử dụng** preview language feature Java 24 | 68.65535 | **Có** |
| Java 24 **Stream Gatherers** (JEP 485, chuẩn) | 68.0 khi biên dịch target 24 | Không cần cờ preview cho API này |
| Java 24 **Class-File API** (JEP 484, chuẩn) | 68.0 khi biên dịch target 24 | Không cần cờ preview cho API này |
| Java 24 **virtual threads cải tiến pinning** (JEP 491, thay đổi runtime) | Không yêu cầu minor 65535 | Không phải preview language marker |
| Java 24 **AOT Class Loading & Linking** (JEP 483, cơ chế runtime) | Không tự sinh minor 65535 | Cơ chế triển khai/cấu hình runtime |
| Java 24 **ML-KEM/ML-DSA** (JEP 496/497, thuật toán/provider bảo mật) | Không tự sinh minor 65535 | Không phải cờ preview language |
| Flag JVM **experimental/incubator** ở Java 24 | Không thể xác định chỉ từ major/minor | Kiểm tra flag/module, Java release và tài liệu riêng |

Phân biệt **tính năng nền tảng đã chuẩn hóa** với preview/experimental/incubator là điều kiện quan trọng khi khảo sát các khả năng Java 24. `--release 24` **giới hạn source, class-file target và API được công khai ở Java 24**, không bảo đảm tính năng preview của Java 24 có thể được biên dịch bằng JDK 25+ chỉ bằng cách thêm `--enable-preview`. Để biên dịch **preview của release N**, dùng **javac release N** và cờ tương ứng. Sau khi chuyển lên JDK mới, cú pháp/API preview có thể đã đổi hoặc đã thành chuẩn; cần kiểm tra tài liệu **của JDK đích**.

### Tích hợp build và test

Nếu dự án dùng Gradle Kotlin DSL và cần tạo, chạy bytecode preview Java 24 trong phòng lab, cấu hình **đúng toolchain 24**:

```kotlin
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(24)
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(24)
    options.compilerArgs.add("--enable-preview")
}

tasks.withType<Test>().configureEach {
    jvmArgs("--enable-preview")
}

tasks.withType<JavaExec>().configureEach {
    jvmArgs("--enable-preview")
}
```

Đảm bảo Gradle Wrapper đủ khả năng làm việc với JDK 24 (Gradle từ **8.14** cho chạy trên Java 24). Cấu hình trên dành cho build Java 24 để tái hiện hành vi; khi nâng JDK, chỉnh đồng thời **toolchain, `options.release`, nguồn preview và JDK chạy test**. Nếu ứng dụng chỉ dùng API chuẩn, không bật preview nếu không cần. [Gradle Compatibility](https://docs.gradle.org/current/userguide/compatibility.html) và [Gradle Preview Features Configuration](https://docs.gradle.org/current/userguide/building_java_projects.html).

Với Maven, Maven Compiler Plugin có `maven.compiler.release=24` và `maven.compiler.enablePreview=true` khi thật sự dùng preview. Cấu hình chạy test (ví dụ Surefire) cũng phải chuyển `--enable-preview` cho **JVM test fork**; chỉ thêm cờ vào compiler là chưa đủ. Không thay thế bừa cấu hình `argLine` đang được các agent/plug-in khác sử dụng. [Maven Compiler Plugin — `enablePreview`](https://maven.apache.org/plugins/maven-compiler-plugin/compile-mojo.html).

## 8. Chiến lược kiểm thử CI khi nâng Java 24

Để một bản build chạy trên JDK được hỗ trợ mà không mắc bẫy preview cũ:

1. **Ghi nhận baseline**: version của `java`, `javac`, bytecode `major.minor` của các lớp và phiên bản Maven/Gradle. Xác định thư viện nào đang được compile ở `68.0`, `68.65535` hoặc major cao hơn.
2. **Phát hiện sớm bytecode preview**: trong pipeline, quét các `.class` đầu ra và dependency JAR ở những đường dẫn JVM sẽ sử dụng; báo lỗi với `68.65535` nếu target là Java 25+ hoặc nếu policy cấm preview.
3. **Đối chiếu runtime đích**: trước deploy, xác định runtime có hỗ trợ major của toàn bộ class cần tải và dependency API. Hợp lệ về header không đồng nghĩa kiểm thử đã đạt.
4. **Nâng cấp mã nguồn preview**: dùng JDK đích biên dịch lại, xử lý các JEP chuyển từ preview sang final hoặc đổi cách sử dụng. Một tính năng có cùng tên qua các release không bảo đảm cùng cú pháp hay hành vi.
5. **Chạy test xuyên môi trường**: unit, integration, smoke test trên đúng JDK/vendor/kiến trúc, bao gồm đường dẫn nạp lớp động, serialization, reflection, framework bytecode enhancement và agent.
6. **Dùng phiên bản JDK còn được cập nhật cho production**: JDK 24 là một bản non-LTS và không phải lựa chọn dài hạn đến thời điểm 11/2026; chỉ giữ môi trường JDK 24 phục vụ tương thích hoặc nghiên cứu có giới hạn.

Mẫu tiêu chí kiểm tra output Java 24:

```text
if major > maxSupportedMajor(runtime):
    FAIL("Bytecode quá mới so với JVM")

if minor == 65535:
    if major != majorOf(runtime) or not previewEnabled(runtime):
        FAIL("Preview bytecode yêu cầu đúng release và --enable-preview")
    else:
        REQUIRE_FURTHER_TESTING()

if minor == 0 and major <= maxSupportedMajor(runtime):
    REQUIRE_FURTHER_TESTING()  # Tiếp tục kiểm tra API, module, native, behavior

if major >= 56 and minor not in (0, 65535):
    FAIL("Class-file version không hợp lệ")
```

Đây là **quy tắc sàng lọc version**, không phải trình kiểm chứng đầy đủ của JVM. Với bytecode sinh ra bằng công cụ bổ sung, phải xác minh công cụ đọc/ghi hỗ trợ class-file major 68 trở lên và xử lý minor 65535 chính xác.

## 9. Câu hỏi ôn tập nhanh

**1. Khi thấy `major version: 68` trong `javap`, có thể kết luận ứng dụng chạy trên Java 25 không?** Chưa. Nếu `minor=65535`, JVM Java 25 không được nạp lớp; nếu `minor=0`, lớp có thể qua kiểm tra version, nhưng API và phụ thuộc vẫn cần kiểm thử.

**2. Vì sao `--enable-preview` không giải quyết được file `68.65535` trên JVM Java 27?** Vì cờ chỉ cho phép preview **của release đang chạy**. Header `68.65535` chỉ định preview **Java 24**.

**3. Vì sao code dùng Stream Gatherers hoặc Class-File API Java 24 có thể là `68.0`?** Các API đó được **chuẩn hóa trong Java 24**; dùng chúng không đồng nghĩa dùng preview. Độ tương thích với JVM cũ vẫn bị giới hạn bởi major 68 và sự sẵn có của API.

**4. Một JAR chứa 100 lớp `68.0` và một lớp `68.65535` có hoàn toàn portable sang JDK 25 không?** Không được kết luận như vậy. Khi lớp preview bị nạp, JVM 25 sẽ từ chối; cần kiểm kê lớp có thể được tải và loại bỏ hoặc biên dịch lại phụ thuộc preview.

**5. Làm thế nào kiểm tra đáng tin cậy?** Xem cả `minor` và `major` của **lớp đầu ra thực tế** bằng `javap -verbose` hoặc Class-File API, đồng thời chạy integration test trên JVM đích.

## Tài liệu tham khảo chuẩn và hiện hành

1. [JVMS 24 `4.1 — ClassFile Structure](https://docs.oracle.com/javase/specs/jvms/se24/html/jvms-4.html#jvms-4.1) — cấu trúc header, mapping Java 24 ↔ major 68, minor 0/65535, quy tắc nạp preview.
2. [JVMS 27 `4.1 — ClassFile Structure](https://docs.oracle.com/javase/specs/jvms/se27/html/jvms-4.html#jvms-4.1) — xác nhận quy tắc còn được duy trì ở Java mới hơn.
3. [Java 24 `ClassFile` API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassFile.html), [`ClassModel`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassModel.html), [`ClassFileVersion`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassFileVersion.html) — API chuẩn hóa để phân tích class-file.
4. [Java 24 Preview Features](https://docs.oracle.com/en/java/javase/24/language/preview-language-and-vm-features.html) — cờ compiler/runtime và ý nghĩa của preview.
5. [Java 24 Primitive Types in Patterns](https://docs.oracle.com/en/java/javase/24/language/type-patterns.html) — ví dụ thực tế JEP 488.
6. [JDK 24 Significant Changes](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html) — phân biệt các API chuẩn, cơ chế runtime và preview.
7. [Gradle Building Java Projects](https://docs.gradle.org/current/userguide/building_java_projects.html), [Maven Compiler Plugin](https://maven.apache.org/plugins/maven-compiler-plugin/compile-mojo.html) — tích hợp preview vào compile/test.

> **Nguyên tắc lưu hành:** `68.0` = bytecode Java 24 thông thường; `68.65535` = bytecode ràng buộc preview Java 24. Chọn JDK dựa trên **cả header, trạng thái chuẩn hóa của API và điều kiện hỗ trợ/bảo mật hiện tại**; không dựa riêng vào tên JEP hoặc tên bản phát hành.
