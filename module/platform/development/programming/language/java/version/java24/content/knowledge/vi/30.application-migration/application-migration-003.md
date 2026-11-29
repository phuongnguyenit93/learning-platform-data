# Xác minh framework, thư viện, annotation processor và agent hỗ trợ class-file 68

## 1. Mục tiêu và hiện trạng hỗ trợ

Bài thuộc chương **Nâng cấp ứng dụng lên Java 24** của module `JAVA_VERSION_JAVA24`. Trọng tâm là kiểm tra **toàn bộ công cụ đọc, sinh hoặc sửa Java bytecode** khi ứng dụng chuyển sang JDK 24. Đối tượng cần đánh giá không chỉ là ứng dụng tự viết, mà còn có **framework, build tools, thư viện phụ thuộc bắc cầu, annotation processors, test instrumentation, Java agents và runtime cuối cùng**.

Sau bài học, bạn có thể:

1. Giải thích **Java 24 có class-file major version 68**, so sánh với Java 17/21/23/25/27 và nhận diện minor version liên quan preview.
2. Phân biệt “JDK chạy được”, “trình biên dịch tạo được class-file 68”, “thư viện đọc/sửa được class-file 68” và “framework hỗ trợ Java 24” — **bốn cam kết khác nhau**.
3. Kiểm kê dependency graph, tìm các công cụ chứa ASM/Byte Buddy/Javassist và kiểm tra độ tương thích của **Lombok, MapStruct, QueryDSL, Dagger, JaCoCo, Mockito, APM/profiling agents**.
4. Cấu hình **annotation processing tường minh** theo thay đổi đã có từ JDK 23 và tránh lỗi code generation lặng lẽ không chạy.
5. Đọc class-file version bằng `javap -verbose`, phân tích file header, kiểm tra multi-release/shaded/nested JAR.
6. Cấu hình Maven/Gradle và CI để thử **JDK 24**, chạy tests/agents trên JDK thực tế sẽ triển khai, kiểm soát security và rollback.

> **Kiến thức hiện hành đến 29/11/2026:** **Class-file major 68 thuộc Java 24** (JVMS §4.1); Java 25 là 69, Java 26 là 70 và Java 27 là 71. **JDK 24 là bản non-LTS đã qua chu kỳ cập nhật thông thường**: dùng nó để hiểu/đánh giá cột mốc 68, nhưng sản phẩm nên chọn một **JDK còn được nhà cung cấp hỗ trợ** rồi lặp lại toàn bộ compatibility test. Các mốc phiên bản thư viện phía dưới là **ngưỡng bắt đầu hỗ trợ Java 24 được dự án chính thức công bố**, **không phải lời khuyên giữ nguyên những bản cũ ấy đến hiện tại**. Chọn bản vá còn được duy trì, lưu version/digest, kiểm thử hệ thống thực tế; với Java 25–27 cần đối chiếu tiếp class-file versions 69–71.

Module Java 24 còn bao gồm Stream Gatherers, Class-File API, virtual threads, AOT và mật mã hậu lượng tử. Các tính năng ấy có thể làm build/runtime phức tạp hơn nhưng **không thay thế phép kiểm tra class-file 68**: một ASM/agent cũ vẫn có thể thất bại khi đọc bytecode của một class Java 24 dù business logic không dùng API Java 24 nào đặc biệt.

## 2. Class-file version 68 nghĩa là gì?

Một file `.class` bắt đầu bằng:

```text
Byte 0..3:  CA FE BA BE      (magic)
Byte 4..5:  minor_version    (unsigned short)
Byte 6..7:  major_version    (unsigned short)
...
```

Bảng theo Java Virtual Machine Specification:

| Java release | Major class-file version |
|---|---:|
| Java 8 | 52 |
| Java 11 | 55 |
| Java 17 | 61 |
| Java 21 | 65 |
| Java 22 | 66 |
| Java 23 | 67 |
| **Java 24** | **68** |
| Java 25 | 69 |
| Java 26 | 70 |
| Java 27 | 71 |

**Hai khả năng tương thích cần phân biệt:**

- **JVM runtime**: JDK 24 đọc được các class files hợp lệ ở phiên bản được nó hỗ trợ (tối đa major 68, tùy preview). Một runtime Java 21 **không thể** chạy file major 68: thường phát sinh `UnsupportedClassVersionError`.
- **Bytecode library**: dù đang chạy trên JDK 24, một framework có ASM/Byte Buddy phiên bản cũ vẫn có thể ném `IllegalArgumentException: Unsupported class file major version 68`, hoặc lỗi biến đổi bytecode. **Nâng JVM không tự nâng các phiên bản ASM được đóng gói bên trong dependency.**

### 2.1. Minor version và preview

Từ class-file format hiện đại, **minor `0`** biểu thị file thường, còn **minor `65535`** có thể biểu thị file dùng preview features của Java release tương ứng.

```text
Class-file major=68, minor=0
  -> Java 24 class file thường

Class-file major=68, minor=65535
  -> Class file gắn với Java 24 preview features;
     chỉ load khi chạy đúng Java 24 và bật --enable-preview.
```

**Cực kỳ quan trọng:** Java 25 hoặc 27 có thể load class-file major 68 thường nhưng **không** thể chạy một **Java 24 preview class file 68.65535** như file bình thường bằng cách bật preview của Java mới. Preview bytecode bị ràng buộc **đúng release đã tạo ra nó**.

Không phải mọi chương trình được biên dịch với một tính năng ngôn ngữ hay API Java 24 đều tạo preview minor; `javac` chỉ đánh dấu preview theo quy tắc của chính feature và release. Cần **đọc minor thực tế**, không đoán qua tên source file.

### 2.2. Tách bytecode target khỏi JDK chạy build

Chạy trên JDK 24:

```bash
java --version
javac --version

# Tạo class file Java 24 (major 68):
javac --release 24 -d out24 src/demo/Main.java

# Dùng API của Java 21 và phát hành bytecode chạy trên Java 21
# (chỉ khi source/dependencies tương thích):
javac --release 21 -d out21 src/demo/Main.java
```

`--release 21` ràng buộc đồng thời **ngữ pháp nguồn, API chuẩn Java có thể sử dụng và class-file target**, chặt hơn việc chỉ đổi `-target`. **Nhưng nó không “hạ cấp” third-party JAR class-files**, không chứng minh mọi dependency đều tương thích Java 21, và không điều chỉnh tool-specific generators/agents.

Nếu cần chạy trên Java 21, phải kiểm tra **toàn bộ artifact và dependencies được load** bằng Java 21 thực, không chỉ thấy `javap` của class chính in major 65.

## 3. Bốn loại tương thích cần nghiệm thu riêng

| Thành phần | Câu hỏi | Lỗi thường thấy |
|---|---|---|
| **Build tool / daemon** | Maven/Gradle/Groovy/Kotlin plugin có chạy **trên JDK 24** không? | `Could not determine java version`, Groovy/ASM lỗi khi Gradle khởi tạo |
| **Compiler / generator** | `javac` và annotation processors có biên dịch/sinh class version tương ứng? | `NoSuchFieldError` vào `com.sun.tools.javac.*`, generated types biến mất |
| **Framework / library / agent** | Proxy, instrumentation, ORM, mock engine, coverage và agent có **parse/transform major 68** không? | `Unsupported class file major version 68`, `VerifyError`, transformation exception |
| **Production runtime** | JDK thực chạy, modules, reflection, JNI/agent, config, protocol đều ổn không? | `UnsupportedClassVersionError`, `InaccessibleObjectException`, attach/native warnings, bootstrap lỗi |

Một ứng dụng có thể:

- Compile Java source **thành công**, nhưng **Lombok/MapStruct processor đã không chạy**, khiến generated implementation không tồn tại.
- Qua unit tests nhưng **coverage report thất bại** vì JaCoCo đọc major 68 bằng parser cũ.
- Chạy bình thường khi không có monitoring, nhưng **APM agent** khởi động lỗi khi instrument một class mới.
- Chạy khi build trực tiếp, nhưng **Spring Boot fat JAR hoặc shaded JAR** dùng một phiên bản ASM khác với dependency graph của test.
- Hoạt động với JDK 24 nhưng **không chạy trên runtime Java 21** vì có class files major 68 hoặc dùng API Java 24.

**Khuyến nghị:** lập bảng gồm từng artifact, component version, class-file target, minimal supported JVM, khả năng hỗ trợ JDK đích và **đã kiểm thử thực**. Đừng thay chữ “compile” bằng “compatible”.

## 4. Mốc tương thích được các dự án xác nhận

Bảng dưới đây dùng tài liệu chính thức của từng dự án. **Giá trị trong cột “mốc” chỉ là bản đầu có công bố hỗ trợ Java 24**, không phải phiên bản mặc định nên pin khi xây hệ thống mới vào cuối 2026.

| Công cụ/thư viện | Mốc hỗ trợ Java 24 | Việc vẫn cần xác minh |
|---|---|---|
| **Gradle** (chạy Gradle trên Java 24) | **8.14+** | Gradle Wrapper và **Gradle daemon JVM**; plugins Groovy/Kotlin/Android/build logic |
| **ASM** (đọc/sinh class 68) | **9.7.1** có `Opcodes.V24` | ASM gốc hay **ASM đã relocate/shade** trong dependencies |
| **Byte Buddy** (runtime codegen/agents) | **1.15.4** hỗ trợ Java 24; **1.17.0** mở hỗ trợ các JDK mới hơn | Mockito/agents/plugin thường đóng gói version riêng; đổi ASM trực tiếp chưa chắc cập nhật Byte Buddy |
| **JaCoCo** (coverage/agent) | **0.8.13** hỗ trợ chính thức class Java 24 | Maven/Gradle coverage plugin, runtime agent và offline instrumentation |
| **Project Lombok** (annotation processor) | **1.18.38** bổ sung hỗ trợ JDK 24 | Dùng bản mới còn duy trì; **1.18.48** đã hỗ trợ cả JDK 27; cần test IDE/compiler |
| **Spring Boot 3.4.13** | Tài liệu ghi tương thích tới **Java 24** | Bản Boot/framework cụ thể, Spring Framework, bytecode libs và các starters |
| **Maven Compiler Plugin** | Bản 3.x hiện đại hỗ trợ `release` và explicit `annotationProcessorPaths` | `javac`/toolchains thực được chọn; Surefire/Failsafe và plugins khác cũng phải tương thích |

**Từ góc nhìn JDK 27:** Gradle compatibility matrix hiện ghi **9.8.0+** có thể chạy trên JDK 27; Lombok **1.18.48** công bố hỗ trợ JDK 27. Bất cứ mốc nào nói “hỗ trợ Java 24” **không tự chứng minh hỗ trợ Java 27**, kể cả framework/generator/agent hoạt động trên Java 24.

### 4.1. Vì sao không chỉ thêm `asm:9.7.1` vào dependencies?

Một framework có thể dùng:

- `org.objectweb.asm` được kéo qua dependency transitive, có thể nâng bằng dependency management.
- **ASM shaded/relocated** sang package riêng, ví dụ trong bytecode tool hoặc bundled compiler: thêm ASM mới **không thay thế** bản đã embed.
- **Byte Buddy** hoặc parser khác có **logic class-file version riêng**.
- Plugin của Maven/Gradle dùng **classpath/plugin classloader khác** runtime dependency.
- Java agent dùng JAR riêng qua `-javaagent` hoặc attach, không thuộc application classpath.

Vì thế, cách chữa “unsupported major 68” là **xác định component thật đang parse/transform**, tìm phiên bản hỗ trợ Java 24 từ vendor, và **kiểm tra artifact cuối**. Dependency override mù có thể dẫn đến `NoSuchMethodError`, `LinkageError` hoặc lỗi trong plugin.

### 4.2. Framework hỗ trợ Java 24 không bảo đảm toàn bộ stack

Ví dụ tài liệu Spring Boot 3.4.13 ghi hỗ trợ tới Java 24. Nhưng một dịch vụ Spring Boot thực tế còn dùng:

- Hibernate/JPA proxies, CGLIB/ASM hoặc Byte Buddy.
- Jackson serializers/deserializers và annotation processors.
- Lombok/MapStruct/QueryDSL, validation processors, Spring AOT hoặc GraalVM build plugins.
- Mockito/JaCoCo/JUnit cho test, IDE tools, startup/APM agents.

**Đánh giá theo phiên bản thực tế của tất cả thành phần** — đặc biệt các starter/plugin tùy chỉnh và dependencies bị khóa bởi BOM khác; không kết luận chỉ từ “Spring Boot version OK”.

## 5. Kiểm kê source, dependencies và bytecode transformers

### 5.1. Trước khi đổi JDK, lập inventory

Ghi lại:

```text
application-version / git commit:
JDK vendor, full version/build, OS, CPU:
javac/Gradle/Maven runtime JDK:
source compatibility / --release:
generated code và processors:
framework version / BOM:
dependencies có ASM/Byte Buddy/Javassist:
coverage / mocking / test runners:
-javaagent / attach agents / APM instrumentation:
shaded/fat/nested/multi-release JARs:
CI target Java runtime(s):
```

**Sử dụng Maven**:

```bash
mvn -version
mvn dependency:tree
mvn help:effective-pom
```

**Sử dụng Gradle Wrapper**:

```bash
./gradlew --version
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencies --configuration testRuntimeClasspath

# Khi đã biết module cần điều tra:
./gradlew dependencyInsight --dependency byte-buddy \
    --configuration testRuntimeClasspath
./gradlew dependencyInsight --dependency asm \
    --configuration runtimeClasspath
```

Các lệnh minh họa dùng POSIX shell. Với Windows PowerShell dùng `.\gradlew.bat`, và kiểm tra path JDK theo `Get-Command java`/`where.exe java`.

Lưu ý **Maven dependency tree không liệt kê toàn bộ dependencies của Maven plugins và agents độc lập**; `runtimeClasspath` cũng không chứa `annotationProcessor` configurations của Gradle. Cần xem riêng **buildscript, plugin resolution, processor path, test runtime, javaagent artifacts và final package**.

### 5.2. Phân loại công cụ tác động class files

| Công đoạn | Ví dụ component | Rủi ro khi major 68 |
|---|---|---|
| Compile source | `javac`, ECJ, Kotlin/Scala/Groovy compiler | Compiler/language plugin chưa hỗ trợ syntax/JDK hoặc target |
| Annotation processing | Lombok, MapStruct, Dagger, QueryDSL, AutoValue | Processor chưa chạy / dùng `javac` internals cũ / sinh source hoặc class sai |
| Build bytecode enhancement | ORM enhancers, shading/minification, AspectJ, Kotlin tools | Parser/rewriter không biết v68 |
| Tests | JUnit engine/plugin, Mockito (Byte Buddy), test classloader | Mock/proxy/agent phá class load hoặc attach |
| Coverage | JaCoCo, IDE coverage tools | Agent/instrumenter từ chối major 68 |
| Runtime framework | Dependency injection, proxies, AOP, serializers | Lỗi parse/enhance khi class đầu tiên được load |
| Agents | `-javaagent`, profiler, OpenTelemetry/APM, JVMTI | Transformer không hiểu 68, lỗi startup hoặc đường chạy lười |
| Packaging | Spring Boot repackager, shade/assembly, multi-release JAR tools | Artifact cuối khác classpath build |

**Không coi `jdeps` là công cụ chứng nhận toàn bộ tương thích**. Nó giúp phân tích phụ thuộc bytecode tĩnh; nhưng không quan sát mọi reflection, runtime proxy, generated class hay library shaded.

## 6. Kiểm tra class-file version của artifact đã build

### 6.1. `javap -verbose`: kiểm tra chính xác major và minor

Tạo **`App24.java`**:

```java
public class App24 {
    public static void main(String[] args) {
        System.out.println("Hello, Java 24 class file");
    }
}
```

Biên dịch bằng JDK 24 và quan sát:

```bash
java --version
javac --version
javac --release 24 App24.java
javap -verbose App24
java App24
```

Trong kết quả `javap`, tìm:

```text
minor version: 0
major version: 68
```

Với Windows PowerShell:

```powershell
javap -verbose App24 | Select-String 'minor version|major version'
```

Đối chiếu khi build source tương thích Java 21:

```bash
javac --release 21 -d out21 App24.java
javap -verbose -classpath out21 App24
```

Khi đó major là **65**. `--release 21` đồng thời kiểm tra Java language level và APIs chuẩn Java 21, **nhưng không hạ version của các third-party JARs**. Nếu cần chạy ứng dụng trên Java 21, phải khởi động đúng JDK 21 trong integration test và kiểm tra tất cả dependencies.

### 6.2. Đọc header `.class` bằng Java chuẩn, không phụ thuộc ASM

Tạo file **`ClassFile68Audit.java`**:

```java
import java.io.DataInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Enumeration;
import java.util.jar.JarEntry;
import java.util.jar.JarFile;

public class ClassFile68Audit {
    record Version(int major, int minor) {}

    static Version version(InputStream input) throws IOException {
        DataInputStream data = new DataInputStream(input);
        if (data.readInt() != 0xCAFEBABE) {
            throw new IOException("Not a Java .class file");
        }
        int minor = data.readUnsignedShort();
        int major = data.readUnsignedShort();
        return new Version(major, minor);
    }

    static void show(String name, Version v, boolean multiReleaseEntry) {
        System.out.printf("%s: major=%d minor=%d",
                name, v.major(), v.minor());
        if (v.major() == 68) System.out.print(" [Java 24]");
        if (v.major() > 68) System.out.print(" [newer than Java 24]");
        if (v.minor() == 65535) System.out.print(" [PREVIEW]");
        if (multiReleaseEntry) {
            System.out.print(" [MULTI-RELEASE ENTRY]");
        }
        System.out.println();
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: java ClassFile68Audit <file.class|file.jar>");
        }
        Path path = Path.of(args[0]);

        if (!path.toString().endsWith(".jar")) {
            try (InputStream in = Files.newInputStream(path)) {
                show(path.toString(), version(in), false);
            }
            return;
        }

        try (JarFile jar = new JarFile(path.toFile())) {
            Enumeration<JarEntry> entries = jar.entries();
            int count = 0;
            while (entries.hasMoreElements()) {
                JarEntry entry = entries.nextElement();
                if (entry.isDirectory()
                        || !entry.getName().endsWith(".class")) {
                    continue;
                }
                try (InputStream in = jar.getInputStream(entry)) {
                    show(entry.getName(), version(in),
                            entry.getName().startsWith(
                                    "META-INF/versions/"));
                    count++;
                }
            }
            System.out.println("Class entries: " + count);
        }
    }
}
```

Chạy:

```bash
javac --release 24 ClassFile68Audit.java
java ClassFile68Audit App24.class

jar --create --file app24.jar App24.class
java ClassFile68Audit app24.jar
```

Chương trình **chỉ đọc header**, không parse bytecode sâu hay kiểm chứng integrity. Có ba giới hạn cần hiểu:

1. **Multi-release JAR:** class major 69 nằm trong `META-INF/versions/25/` có thể là biến thể được thiết kế **chỉ cho Java 25+**. Đừng kết luận toàn bộ JAR không chạy Java 24 chỉ vì có entry version 25; kiểm tra manifest `Multi-Release: true` và class base/variant thực được tải.
2. **Nested/fat JAR:** các `BOOT-INF/lib/*.jar` của Spring Boot **không được chương trình đơn giản này quét sâu**. Phải kiểm tra nested dependencies riêng hoặc dùng tool hỗ trợ nested archives.
3. **Shaded JAR:** thư viện ASM/Byte Buddy có thể đã bị relocate vào artifact cuối. Đọc class header chỉ giúp biết target class-file, **không chứng minh transformer xử lý được class-file 68**.

Dùng thêm:

```bash
jar --list --file app24.jar
jdeps --multi-release 24 --ignore-missing-deps app24.jar
```

`jdeps` hỗ trợ phân tích phụ thuộc tĩnh nhưng **không chạy annotation processors/agents/proxies**.

## 7. Annotation processors: thay đổi từ Java 23 tiếp tục áp dụng

**Từ JDK 23**, `javac` **không tự tìm và chạy annotation processors trên classpath** nếu thiếu cấu hình rõ ràng. Trên JDK 24–27, khi cần xử lý annotation phải cung cấp tùy chọn như:

| Tùy chọn | Công dụng |
|---|---|
| `-processor com.example.MyProcessor` | Chọn processor cụ thể |
| `-processorpath` / `--processor-path` | Path riêng cho processors |
| `--processor-module-path` | Module path chứa processors |
| `-proc:full` | Yêu cầu processing **và** compilation |
| `-proc:only` | Chạy processing, không compile các lớp thông thường |
| `-proc:none` | Tắt processing |
| `-XprintRounds` / `-XprintProcessorInfo` | Theo dõi processors và các vòng xử lý |

**Nên chọn processor path cụ thể đã được review** thay vì mở lại classpath scanning tùy tiện. Nếu chỉ dùng `-proc:full` trong giai đoạn migration, cần kiểm tra bộ processor thực sự được tìm và chạy.

Ví dụ khi đã có JAR processor hợp lệ:

```bash
javac --release 24 \
    -processorpath libs/my-processor.jar \
    -XprintRounds -XprintProcessorInfo \
    -d out \
    src/demo/Example.java
```

Lệnh giả định JAR đã tồn tại và các annotation definitions nằm trên compile classpath; **không** tự cung cấp JAR. Với Maven/Gradle, cấu hình processors bằng build tool là thực hành đáng duy trì hơn.

### 7.1. Phân biệt lỗi processor và lỗi class-file parser

| Thành phần | Ví dụ lỗi khi nâng JDK | Cách xác minh |
|---|---|---|
| **Lombok** | `NoSuchFieldError` / `NoSuchMethodError` tại `com.sun.tools.javac.*` | Dùng Lombok có công bố hỗ trợ JDK và build lại sạch |
| **MapStruct** | Không có `MapperImpl`, injection/mapper không khởi tạo | Generated source xuất hiện và mapper test pass |
| **Dagger/AutoValue/AutoService** | Không sinh component/service metadata | Generated types / `META-INF/services` phù hợp |
| **QueryDSL/JPA** | Q-types thiếu sau clean build | Processor được gọi, generated Q classes hiện diện |
| **Kotlin KAPT/KSP** | Kotlin compiler/processor plugin không hỗ trợ JDK mới | Compatibility matrix của **Kotlin + plugin + JDK**, không chỉ `javac` |
| **Groovy/Scala processors** | Compiler/AST transform chứa bytecode reader cũ | Plugin/compiler version và bài test clean build |

**Lombok 1.18.38** là bản đã công bố hỗ trợ JDK 24; **Lombok 1.18.48** đã công bố hỗ trợ tới JDK 27 (tại thời điểm bài). Dùng bản mới được duy trì, **không quay về một bản cũ chỉ vì mục tiêu class-file 68**. Cùng phiên bản Lombok phải hiện diện ở compile dependency và processor path; IDE builds có thể dùng đường compiler riêng.

### 7.2. Clean build là kiểm thử bắt buộc

Nếu trước đó project đã có `target/generated-sources` hoặc `build/generated` từ lần build cũ, việc **không chạy processor** có thể bị che bởi các file đã sinh sẵn. Hãy chạy clean compile và kiểm tra:

- Logs cho thấy processor đã thực sự được gọi.
- Generated sources/classes vừa được tạo lại.
- Không dùng stale compilation cache hoặc artifacts của một JDK trước đó.
- Build thất bại có chủ đích nếu generated code không tồn tại; không tắt lỗi hoặc vô hiệu annotation processing để “pass”.

## 8. Ví dụ Maven: compiler `release` và annotation processor path

Đây là **đoạn cấu hình tích hợp vào POM hiện có**, không phải một POM hoàn chỉnh:

```xml
<properties>
    <maven.compiler.release>24</maven.compiler.release>
</properties>

<dependencies>
    <dependency>
        <groupId>org.projectlombok</groupId>
        <artifactId>lombok</artifactId>
        <version>1.18.48</version>
        <scope>provided</scope>
    </dependency>
</dependencies>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.16.0</version>
            <configuration>
                <release>24</release>
                <annotationProcessorPaths>
                    <path>
                        <groupId>org.projectlombok</groupId>
                        <artifactId>lombok</artifactId>
                        <version>1.18.48</version>
                    </path>
                </annotationProcessorPaths>
            </configuration>
        </plugin>
    </plugins>
</build>
```

`annotationProcessorPaths` nêu rõ nơi compiler tìm processors và giúp đáp ứng yêu cầu từ JDK 23+. Nếu dùng MapStruct hoặc processor khác, thêm chúng theo tài liệu phiên bản tương thích, **không** biến Lombok thành một dependency runtime của toàn bộ ứng dụng.

Các versions này là **ví dụ đã được công bố trong 2026**, có thể thay đổi khi dự án cập nhật; chốt qua BOM/plugin management và chính sách bảo trì của tổ chức.

Kiểm tra:

```bash
mvn --version
mvn -B clean verify
mvn dependency:tree
```

`mvn --version` phản ánh JVM **đang chạy Maven**. Compiler JDK có thể khác do Maven Toolchains; phải xác minh `javac`/toolchain thật và `javap` trên classes sinh ra. **Không thể** dùng javac của JDK 21 để biên dịch `--release 24` bằng cách chỉ sửa POM.

**Maven compiler plugin không phải toàn bộ Maven build**: Surefire/Failsafe, Shade/Assembly, Spring Boot repackage, plugins Kotlin/Scala, codegen và coverage cần kiểm thử riêng.

## 9. Gradle: đồng bộ Wrapper, daemon, toolchain và processors

Ví dụ **`build.gradle.kts`** cho phần Java:

```kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(24)
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(24)
}

dependencies {
    compileOnly("org.projectlombok:lombok:1.18.48")
    annotationProcessor("org.projectlombok:lombok:1.18.48")

    testCompileOnly("org.projectlombok:lombok:1.18.48")
    testAnnotationProcessor("org.projectlombok:lombok:1.18.48")
}
```

**Gradle 8.14+** được công bố hỗ trợ **chạy Gradle trên JDK 24** (bao gồm daemon và Java toolchain); phiên bản cũ hơn có thể lỗi trước cả bước compile. Từ JDK 25–27 cần chọn Gradle release mới tương ứng; compatibility matrix cho biết **JDK 27 yêu cầu Gradle 9.8.0+ để chạy Gradle**.

Ba phiên bản phải tách biệt:

1. **Wrapper/Gradle version**: câu lệnh `./gradlew --version`.
2. **Gradle daemon JVM**: JDK chạy build process, có thể khác toolchain.
3. **Java toolchain/source target**: compiler được dùng và `options.release`.

Các lệnh test:

```bash
./gradlew --version
./gradlew --no-daemon clean test

# Chỉ khi project có JaCoCo plugin/report task:
./gradlew --no-daemon jacocoTestReport
```

Gradle `annotationProcessor` khác `implementation`: đặt processor chỉ trong classpath runtime **không đảm bảo compiler sẽ gọi nó**. Với MapStruct thêm thư viện annotation API cần thiết vào `implementation` và processor implementation vào `annotationProcessor`. Với Kotlin KAPT/KSP sử dụng cấu hình riêng, không tự suy rằng Java annotationProcessor đã giải quyết được.

### 9.1. Xây bằng JDK 24 nhưng chạy đích Java 21

Nếu yêu cầu runtime Java 21, cấu hình:

```kotlin
tasks.withType<JavaCompile>().configureEach {
    options.release.set(21)
}
```

Cần vẫn kiểm tra toàn bộ third-party classes/JARs chạy được trên Java 21, Java 21-compatible APIs và **test bằng Java 21 runtime thật**. Compiler/processor chạy trên JDK 24 không đồng nghĩa runtime dùng JDK 24; class-file target của app Java 21 là **65**.

## 10. Java agents: một tập rủi ro riêng với class-file 68

Một **Java agent** có thể đọc/sửa bytecode trước khi class được JVM định nghĩa, kể cả khi ứng dụng không trực tiếp phụ thuộc vào ASM hoặc Byte Buddy.

- **Startup agent**: `java -javaagent:agent.jar -jar app.jar`, được nạp trước main và có `premain`/`Instrumentation`.
- **Agent nạp động**: agent được attach vào JVM đang chạy. **JEP 451 từ JDK 21** đưa ra cảnh báo để chuẩn bị hạn chế dynamic attach trong tương lai; cảnh báo attach **không phải** lỗi class-file 68.
- **JVMTI/native agent**: cần kiểm tra native library ABI, JDK compatibility, quyền native access và cả bytecode transformations nếu có.

Một APM/tracing agent có thể hoạt động ở startup nhưng lỗi khi một class `@Controller`, ORM entity hoặc proxy **chỉ được load sau lần gọi endpoint cụ thể**. Vì thế, cần test **cùng agent với production**, kích hoạt startup, lazy-loading, error paths, shutdown và background jobs.

### 10.1. Agent minh họa chỉ đọc class header

Tạo file **`VersionAuditAgent.java`**:

```java
import java.lang.instrument.Instrumentation;

public final class VersionAuditAgent {
    public static void premain(String args, Instrumentation inst) {
        System.out.println("VersionAuditAgent enabled");

        inst.addTransformer((loader, name, redef, domain, bytes) -> {
            // Quan sát App24 trong bài học, KHÔNG sửa bytecode.
            if (!"App24".equals(name) || bytes == null
                    || bytes.length < 8) {
                return null;
            }

            int minor = ((bytes[4] & 255) << 8)
                    | (bytes[5] & 255);
            int major = ((bytes[6] & 255) << 8)
                    | (bytes[7] & 255);
            System.out.println(name + ": major=" + major
                    + ", minor=" + minor);
            return null;
        });
    }
}
```

Build ví dụ trên JDK 24 bằng POSIX shell, với `App24.java` ở mục 6:

```bash
javac --release 24 VersionAuditAgent.java App24.java
printf 'Premain-Class: VersionAuditAgent\n' > agent-manifest.mf
jar cfm audit-agent.jar agent-manifest.mf VersionAuditAgent.class
java -javaagent:audit-agent.jar -cp . App24
```

Windows: tạo `agent-manifest.mf` bằng editor dạng text thường với nội dung `Premain-Class: VersionAuditAgent` và **một newline cuối file**, sau đó chạy `jar cfm` và `java -javaagent:...`.

Agent này **không dùng ASM** và không sửa bytecode; nó chỉ minh họa startup instrumentation và cho thấy major 68. Việc ví dụ chạy được **không chứng minh** agent Byte Buddy/APM/profiler của tổ chức chạy được.

### 10.2. Phân biệt các lỗi liên quan agent

| Thông báo | Bản chất |
|---|---|
| `Unsupported class file major version 68` tại ASM/Byte Buddy | Transformer/parser chưa hỗ trợ major 68 |
| `UnsupportedClassVersionError` từ JVM cũ | Runtime không load được class target mới |
| Cảnh báo agent được load **dynamically** | JEP 451; kiểm tra attach policy, không phải class parser |
| `InaccessibleObjectException` | JPMS/deep reflection thiếu quyền phù hợp |
| Cảnh báo native access | JEP 472/JDK 24; JNI/JVMTI/FFM permissions, không phải class version |
| Cảnh báo `sun.misc.Unsafe` | JEP 498/JDK 24; code legacy, khác class format |
| `VerifyError` sau transformation | Bytecode được sửa sai; cần điều tra enhancer/agent |

Khi cần kiểm thử phụ thuộc attach động, có thể sử dụng **`-XX:-EnableDynamicAgentLoading` trong staging/test** để phát hiện đường chạy không còn hoạt động nếu dynamic attach bị chặn. Startup `-javaagent` vẫn là một hình thức riêng. Đừng bật deny/flags này trên production mà chưa đánh giá công cụ vận hành đang dùng.

**Không dùng `--enable-preview`, `--add-opens` hoặc flags bỏ qua giới hạn phiên bản Byte Buddy** để “chữa” một bytecode parser cũ. Chọn version agent/framework được vendor hỗ trợ trên đúng JDK, đồng thời audit agent JAR (nó có classpath/dependencies riêng).

## 11. Ma trận CI/CD bắt buộc với ứng dụng Java 24

| Bước | Test cần có | Tiêu chí PASS |
|---|---|---|
| Toolchain | Ghi full JDK vendor/build, Maven/Gradle wrapper, compiler thực | Đúng bản JDK mong đợi |
| Compilation | Clean compile, `--release` đã cấu hình, không có stale outputs | Không lỗi compiler/plugins |
| Annotation processing | Lombok/MapStruct/Dagger/QueryDSL/KAPT/KSP (nếu dùng) | Processor chạy, generated files tồn tại |
| Class-file audit | `javap`/audit tool với classes và JAR | Major/minor đúng policy; xử lý MR-JAR đúng |
| Tests | JUnit, mocking/Byte Buddy, test classloader | Tests chạy thực, không skip |
| Coverage | JaCoCo/agent và coverage report | Instrumentation/report không lỗi v68 |
| Framework | DI/AOP, ORM proxy, serialization, validation | Integration tests pass |
| Agent | Tracing/APM/security/profiling agent production | Startup + class transform + workload pass |
| Packaging | Shaded, fat/nested JAR, classpath, module path | **Artifact cuối** chạy được |
| Runtime triển khai | JDK còn hỗ trợ, đúng vendor/build, OS/CPU, native libs | E2E/canary/rollback khả dụng |

**Hai nhánh cần tách riêng:**

1. **Khảo sát Java 24:** compile `--release 24` tạo major 68 và chạy trên JDK 24. Kiểm tra mọi plugin/processor/agent có thể xử lý major 68.
2. **Triển khai trên JDK còn được hỗ trợ:** chạy lại toàn bộ pipeline với JDK production, ví dụ JDK 25 LTS hoặc JDK mới hơn được vendor hỗ trợ. Nếu compile nguồn bằng JDK 27 cho target 27, output thông thường là **major 71**; không dùng kết quả thử class 68 để bảo đảm toolchain đã hỗ trợ v71.

Một class-file 68 **không dùng preview** có thể được load bởi JVM Java mới hơn tương thích; còn file **68.65535 dùng preview của Java 24** bị ràng buộc chính Java 24 với `--enable-preview`.

### 11.1. Quy trình chạy có thể lặp lại

```text
Chốt git commit + dependency locks/BOM + JDK image digest
                           |
                           v
Ghi java/javac/Maven/Gradle versions và full build
                           |
                           v
Clean compile + explicit annotation processor path
                           |
                           v
Audit generated code và class-file major/minor
                           |
                           v
Unit tests, mocking, coverage, AOP/ORM tests
                           |
                           v
Integration/E2E với production javaagents
                           |
                           v
Đóng gói final artifact, kiểm nested/shaded JAR
                           |
                           v
Canary trên runtime target + quan sát metrics/log
                           |
                           v
Chấp thuận hoặc rollback artifact nguyên bộ
```

Không chấp nhận **BUILD SUCCESS** nếu tests/coverage đã bị vô hiệu, annotation processors không chạy, hoặc agent chỉ chạy trong production nhưng không có mặt ở staging.

## 12. Bảng chẩn đoán và cách sửa có kiểm chứng

| Triệu chứng | Nguyên nhân thường gặp | Hành động |
|---|---|---|
| `Unsupported class file major version 68` | ASM, Groovy/Gradle plugin, Byte Buddy hoặc agent cũ | Xem stack trace, version của parser/shaded copy; nâng theo vendor |
| JVM báo `UnsupportedClassVersionError` với major 68 | Runtime thấp hơn Java 24 | Chạy bằng JDK phù hợp hoặc biên dịch `--release` thấp hơn và kiểm tra dependencies |
| `--release 24 not supported` | Compiler thực thuộc JDK thấp hơn 24 | Sửa Maven Toolchains/Gradle toolchain/JAVA_HOME |
| `NoSuchFieldError ... JCTree` | Lombok/processor dựa `javac` internals chưa tương thích | Nâng processor, clean build |
| Thiếu `MapperImpl` hoặc Q-class | Processor không chạy, generated outputs cũ che lỗi | Bật processor path tường minh, dùng debug rounds |
| Mockito/Byte Buddy tạo mock thất bại | Byte Buddy hoặc attach/proxy constraints chưa phù hợp | Nâng dependency/agent thật, chạy test trên runtime đích |
| JaCoCo báo lỗi khi instrument class | Coverage agent chưa hỗ trợ class 68 | Nâng JaCoCo, không tắt coverage để qua CI |
| Agent startup pass nhưng endpoint lỗi | Lazy class instrumentation hoặc plugin riêng cũ | E2E/soak với agent thật, phân tích transform logs |
| Dynamic attach warning | JEP 451, không phải unsupported class-file | Chọn startup agent nếu phù hợp, kiểm tra nhu cầu attach |
| Native-access warning | JEP 472, không phải class-file version | Điều chỉnh quyền native có chủ đích khi thật sự cần |
| `InaccessibleObjectException` | Framework phản chiếu vào JPMS internals | Nâng framework, cấu hình opens hẹp nếu cần |
| Bản thân JAR chạy, fat JAR lỗi | Nested/shaded dependency khác classpath test | Kiểm artifact cuối, plugin repackage và nested libraries |
| Preview file 68.65535 không chạy trên JDK 25 | Preview ràng buộc version 24 | Port source sang API đã chuẩn hoặc bỏ preview |
| Override ASM gây `NoSuchMethodError` | Conflict classpath/plugin/shaded versions | Dùng BOM/bộ phiên bản vendor được xác nhận |

**Tìm component chịu trách nhiệm trước khi chỉnh cờ JVM**. Lỗi major 68 của bytecode library không được giải bằng `--add-opens`, `--enable-preview` hay việc nâng một thư viện không liên quan.

## 13. Kế hoạch migration và rollback

1. **Chốt mục tiêu:** build bằng Java 24 để tạo class 68 hay chỉ dùng compiler JDK24 nhằm xuất class target 21, hoặc chạy trên JDK25+? Đừng gộp ba mục tiêu.
2. **Kiểm kê:** lưu framework/BOM, Maven/Gradle wrapper, plugins, processors, test instrumentation, agents, dependencies bắc cầu, JNI và runtime images.
3. **Nâng build/test trước:** đảm bảo toolchain + annotation processors + coverage/proxy framework hỗ trợ JDK target, rồi chạy clean build.
4. **Kiểm final artifact:** kiểm class versions (kể cả MR-JAR), nested/fat/shaded libraries, module settings và manifest.
5. **Kiểm thử đầy đủ:** unit, integration, coverage, agents, startup, endpoints lazy, backpressure, serialization và custom runtime.
6. **Phát hành bất biến:** khóa JDK vendor/build, app artifact, agents, config, checksums/SBOM và rollback target.
7. **Canary theo traffic thật:** quan sát error rate, startup, request p95/p99, memory/CPU, agent overhead và classloading errors.
8. **Rollback cùng bộ artifact đã kiểm thử:** không chỉ quay về app JAR mà để nguyên một agent hoặc runtime mới chưa tương thích.
9. **Duy trì:** ưu tiên JDK còn nhận bản vá; cập nhật dependency và chạy lại compatibility matrix mỗi khi nâng major JDK.

## 14. Bài tập

1. Compile `App24.java` với `--release 24`, xác minh `javap -verbose` cho major 68/minor 0. Compile lại `--release 21` và so major 65.
2. Dùng `ClassFile68Audit` quét một JAR có `META-INF/versions/25`. Vì sao entry major 69 không tự làm một multi-release JAR không chạy được trên JDK 24?
3. Phân biệt JVM chạy Gradle daemon, Java toolchain để compile và Java runtime chạy tests; Gradle 8.14 hỗ trợ JDK nào, khi nào cần Gradle 9.8+?
4. Với ứng dụng dùng Lombok/MapStruct, clean build cùng processor path tường minh, kiểm generated sources. Tại sao chỉ có annotation JAR trên classpath không đảm bảo processor chạy từ JDK23+?
5. Dò Byte Buddy/ASM trong transitive dependencies và agent. Vì sao nâng `asm` của ứng dụng không sửa ASM đã shaded trong plugin?
6. Chạy `VersionAuditAgent` và sau đó một agent thực của dự án. Vì sao ví dụ đọc header thành công **không chứng minh** agent thứ ba transform được class 68?
7. Phân biệt `UnsupportedClassVersionError` của JVM cũ với `IllegalArgumentException: Unsupported class file major version 68` do parser.
8. Lập CI matrix gồm compile/processor/test/coverage/agent/fat JAR/runtime để chuyển Java 24 đến JDK còn được hỗ trợ.
9. Giải thích vì sao class version 68.65535 không chạy trên JDK27 chỉ bằng `--enable-preview`.
10. Đề xuất rollout/canary/rollback khi nâng framework và bytecode libraries, có bằng chứng phiên bản/digest.

## 15. Checklist hoàn thành

- [ ] Nắm **Java 24 class-file major 68**, Java 21=65 và Java 27=71.
- [ ] Hiểu minor 65535 của preview và giới hạn version khi chạy.
- [ ] Phân biệt Java runtime, Gradle/Maven daemon, compiler toolchain và `--release`.
- [ ] Đọc class-file headers bằng `javap` và biết hạn chế MR-JAR/nested JAR.
- [ ] Kiểm framework/dependencies bắc cầu lẫn plugins/agents chứa ASM hoặc Byte Buddy đã relocate.
- [ ] Biết ASM 9.7.1, Byte Buddy 1.15.4, JaCoCo 0.8.13, Lombok 1.18.38 là **mốc ban đầu hỗ trợ class 68**, không phải bản nên pin lâu dài.
- [ ] Biết Gradle 8.14 hỗ trợ daemon Java24, JDK27 cần Gradle 9.8+.
- [ ] Biết JDK23+ cần annotation processor configuration tường minh.
- [ ] Dùng `annotationProcessorPaths` (Maven) hoặc `annotationProcessor` (Gradle).
- [ ] Clean build và xác minh generated sources/classes thực sự.
- [ ] Unit, integration, mocking, coverage và agent thật đã được chạy trên runtime target.
- [ ] Không nhầm warning dynamic attach JEP451 với lỗi parse class 68.
- [ ] Không dùng JVM flags thay thế việc nâng thư viện đã lỗi thời.
- [ ] Có CI matrix, canary/rollback và JDK đang được vendor bảo trì.

## 16. Nguồn chính thức và còn hiệu lực

1. [Oracle JVMS Java 24 §4.1](https://docs.oracle.com/javase/specs/jvms/se24/html/jvms-4.html) — cấu trúc class-file major/minor.
2. [Oracle Java 24 ClassFile API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassFile.html) — major 68/minor preview.
3. [OpenJDK JEP 484: Class-File API](https://openjdk.org/jeps/484) — API Class-File chuẩn Java 24.
4. [Oracle JDK 24 javac](https://docs.oracle.com/en/java/javase/24/docs/specs/man/javac.html) và [javap](https://docs.oracle.com/en/java/javase/24/docs/specs/man/javap.html) — `--release`, annotation processing và bytecode inspection.
5. [Oracle JDK 23 Release Notes](https://www.oracle.com/java/technologies/javase/23-relnote-issues.html) — annotation processing không tự chạy khi thiếu cấu hình.
6. [Inside Java — Annotation Processing Defaults](https://inside.java/2024/06/18/quality-heads-up/) — `-proc:full`, processor path.
7. [Gradle Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html) — daemon/toolchains Java 24–27.
8. [Gradle 8.14 Release Notes](https://docs.gradle.org/8.14/release-notes.html) — Java 24 support.
9. [ASM Versions](https://asm.ow2.io/versions.html) — ASM 9.7.1 `Opcodes.V24`.
10. [Byte Buddy Compatibility](https://github.com/raphw/byte-buddy#java-version-compatibility) — Byte Buddy/JDK matrix.
11. [JaCoCo Change History](https://www.jacoco.org/jacoco/trunk/doc/changes.html) — 0.8.13 hỗ trợ Java24.
12. [Project Lombok Changelog](https://projectlombok.org/changelog) — Java24 ở 1.18.38, JDK27 ở 1.18.48.
13. [Spring Boot 3.4 Requirements](https://docs.spring.io/spring-boot/3.4/system-requirements.html) — mốc tương thích framework.
14. [Maven Compiler Plugin](https://maven.apache.org/plugins/maven-compiler-plugin/compile-mojo.html) — `release`, processor paths.
15. [OpenJDK JEP 451: Dynamic Agent Loading](https://openjdk.org/jeps/451) — phân biệt attach warnings và startup javaagents.
16. [OpenJDK JEP 472: JNI native access](https://openjdk.org/jeps/472) và [JEP 498: Unsafe memory access warnings](https://openjdk.org/jeps/498) — các warning migration khác.
17. [Oracle Java 27 ClassFile API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.html) — JDK27 class major 71.
