# Ma trận phiên bản: mã Java 23, API chính thức 24, 25 và preview 27

Khi nâng cấp Java, cụm từ “dùng Java 23” có thể nói đến nhiều thứ khác nhau: cú pháp source, API mà chương trình gọi, JDK dùng để biên dịch, phiên bản bytecode được sinh ra hoặc JDK chạy ứng dụng. Các thành phần này có thể khác phiên bản nếu dự án cross-compile, nhưng phải được cấu hình và kiểm thử cùng nhau.

Ví dụ, một nhóm có thể dùng JDK 27 để biên dịch source Java 23 và triển khai trên runtime Java 25. Cấu hình đó hợp lệ nếu compiler bị giới hạn bằng `--release 23`, mọi dependency cũng tương thích với Java 23 và runtime 25 có thể chạy bytecode 23. Ngược lại, nếu biên dịch bằng `-source 23 -target 23` nhưng vô tình gọi API chỉ có từ Java 27, class file vẫn mang phiên bản 23 nhưng sẽ lỗi khi chạy trên runtime cũ.

Bài học này lập ma trận cho Java 23, 24, 25 và 27, tách rõ source level, API, class-file major version, tính năng ổn định, Preview và Incubator. Phần sau mở rộng ma trận sang Maven, Gradle, annotation processor, JPMS, container và vòng đời hỗ trợ của các bản phân phối JDK.

**Mốc tham chiếu:** JDK 27 là bản GA mới nhất tại ngày 29-11-2026. Java 25 là bản LTS hiện hành trong nhóm phiên bản được xét; Java 27 là feature release không phải LTS. “LTS” và thời gian hỗ trợ cụ thể do từng nhà cung cấp công bố, không phải một thời hạn chung áp dụng cho mọi bản phân phối.

## 1. Bốn phiên bản cần tách riêng

| Thành phần | Câu hỏi cần trả lời | Cấu hình hoặc nơi kiểm tra |
| --- | --- | --- |
| Source language level | Compiler chấp nhận cú pháp Java của release nào? | `--release`, hoặc `--source` khi có lý do cụ thể |
| API level | Source được phép gọi API Java/JDK đến release nào? | `--release` và dependency compile-time |
| Compiler/toolchain JDK | JDK nào thực sự chạy `javac`, annotation processor và công cụ build? | Gradle toolchain, Maven Toolchains, `JAVA_HOME`, IDE và CI |
| Runtime JDK | JVM nào nạp và chạy ứng dụng trong test, container và production? | `java --version`, image runtime, máy chủ triển khai |
| Class-file version | Bytecode được tạo theo định dạng JVM nào? | `javap -verbose`, `ClassFile.majorVersion()` |
| Feature status | Tính năng là stable, Preview hay Incubator? | JEP và tài liệu đúng release JDK |

Các phiên bản này có quan hệ với nhau nhưng không thể thay thế cho nhau. Chọn source level không tự chọn JDK chạy build; chọn bytecode target không tự giới hạn API; dùng runtime mới hơn không biến Preview API thành API ổn định.

## 2. Ma trận Java 23, 24, 25 và 27

| Release | Source level | Class-file major | Một số tính năng/API ổn định đáng chú ý | Preview hoặc Incubator tiêu biểu |
| --- | ---: | ---: | --- | --- |
| Java 23 | 23 | 67 | Javadoc Markdown (JEP 467) | Module Import Declarations (JEP 476), Flexible Constructor Bodies (JEP 482), Scoped Values (JEP 481), Class-File API (JEP 466), Stream Gatherers (JEP 473); Vector API lần incubator thứ tám (JEP 469) |
| Java 24 | 24 | 68 | Class-File API (JEP 484), Stream Gatherers (JEP 485) | Scoped Values (JEP 487), Structured Concurrency (JEP 499), Flexible Constructor Bodies (JEP 492); Vector API lần incubator thứ chín (JEP 489) |
| Java 25 | 25 | 69 | Scoped Values (JEP 506), Flexible Constructor Bodies (JEP 513), Module Import Declarations (JEP 511), Compact Source Files and Instance Main Methods (JEP 512) | Primitive Types in Patterns (JEP 507), Structured Concurrency (JEP 505); Vector API lần incubator thứ mười (JEP 508) |
| Java 27 | 27 | 71 | Bao gồm các API ổn định từ những release trước và API ổn định của Java 26/27 | Primitive Types in Patterns (JEP 532, Preview lần thứ năm), Lazy Constants (JEP 531, Preview lần thứ ba), Structured Concurrency (JEP 533, Preview lần thứ bảy), PEM Encodings (JEP 538, Preview lần thứ ba); Vector API lần incubator thứ mười hai (JEP 537) |

Các mục Preview/Incubator trong bảng là ví dụ tiêu biểu, không phải danh sách đầy đủ của từng release. Một tính năng có thể được preview nhiều lần rồi trở thành chính thức, tiếp tục preview, thay đổi thiết kế hoặc bị rút lại. Khi chọn tính năng, hãy tra JEP và API specification của đúng JDK dùng để compile và run.

### Đọc trạng thái tính năng theo đúng release

- **Stable/final:** có trong API hoặc ngôn ngữ chính thức của release. Ví dụ, Class-File API và Stream Gatherers chính thức từ Java 24; Scoped Values chính thức từ Java 25.
- **Preview:** cần bật rõ ràng bằng `--enable-preview` khi biên dịch và chạy. Preview chỉ thuộc release cụ thể; class được biên dịch với Preview của JDK 27 phải chạy bằng JDK 27 với Preview được bật.
- **Incubator:** thường được cung cấp qua module incubator như `jdk.incubator.vector`; cần thêm module bằng `--add-modules`. Đây không phải cùng cơ chế với Preview và không cần `--enable-preview` chỉ vì API là incubator.

Một ví dụ về quá trình tiến hóa: Scoped Values là Preview trong Java 23 và 24, sau đó trở thành API chính thức từ Java 25. Structured Concurrency vẫn là Preview lần thứ bảy trong Java 27. Vector API vẫn là Incubator lần thứ mười hai trong Java 27. Không được lấy trạng thái của một release cũ rồi áp dụng cho release mới.

Javadoc Markdown là tính năng chính thức có từ Java 23. Ngược lại, String Templates đã bị rút khỏi JDK 23 sau các vòng Preview trước đó; không đưa cú pháp này vào ma trận như một API hoặc ngôn ngữ hiện hành.

## 3. Class-file major version và khả năng chạy ngược

JVM kiểm tra phiên bản class file khi nạp lớp. Các major version liên quan đến ma trận này:

| Java release | Class-file major | Runtime tối thiểu theo định dạng |
| --- | ---: | --- |
| Java 23 | 67 | Java 23 |
| Java 24 | 68 | Java 24 |
| Java 25 | 69 | Java 25 |
| Java 27 | 71 | Java 27 |

Runtime mới thường hỗ trợ class file của các release cũ. Vì vậy, JVM 27 có thể nạp class file major 67, 68 hoặc 69 nếu class file và các dependency khác hợp lệ. JVM 23 không thể nạp class file major 68 hoặc cao hơn.

Class file sử dụng Preview có minor version đặc biệt `65535` đối với major version từ 56 trở lên. Một class file Preview của Java 27 không trở thành class file tương thích với Java 28 hoặc Java 25 chỉ vì các runtime đó mới hơn. Preview class file chỉ được nạp bởi JVM của đúng release đã tạo nó và khi runtime bật Preview.

Có thể xem version của một class bằng:

```shell
javap -verbose target/classes/com/example/App.class
```

Hoặc đọc bằng Class-File API từ Java 24 trở lên:

```java
import java.io.IOException;
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.nio.file.Path;

class ReadVersion {
    public static void main(String[] args) throws IOException {
        ClassModel model = ClassFile.of().parse(
                Path.of("target/classes/com/example/App.class"));
        System.out.println(model.majorVersion() + "." + model.minorVersion());
    }
}
```

Class-File API là API ổn định từ Java 24. Khi dùng nó trong một dự án có `--release 23`, chính API này không khả dụng vì Java 23 chưa cung cấp API đó.

## 4. `--release` khác `-source` và `-target` như thế nào?

`--release N` là lựa chọn phù hợp cho cross-compilation bằng `javac`. Nó giới hạn đồng thời:

1. Quy tắc ngôn ngữ/source level của Java release N.
2. API Java SE và JDK được định nghĩa cho release N.
3. Class-file target tương ứng với release N.

Ví dụ dùng compiler JDK 27 để tạo bytecode tương thích Java 23:

```shell
javac --release 23 -d out src/main/java/com/example/App.java
```

Kết quả là source được kiểm tra theo ngôn ngữ Java 23, chỉ được gọi API có trong Java 23 và class file được tạo với major version 67.

### Vì sao `-source 23 -target 23` chưa đủ?

Hai tùy chọn này chủ yếu điều khiển cú pháp và định dạng class file. Khi compiler JDK 27 được dùng, nếu không giới hạn platform API bằng `--release` hoặc một hệ thống boot/system API tương ứng, source có thể tham chiếu API mới hơn Java 23 nhưng vẫn sinh class file major 67.

Ví dụ sai mục tiêu tương thích:

```shell
# Không dùng cách này để cam kết tương thích Java 23.
javac -source 23 -target 23 -d out src/main/java/com/example/App.java
```

Nếu `App.java` gọi `ScopedValue` (API chính thức từ Java 25), compiler JDK 27 có thể nhìn thấy API đó dù bytecode được tạo theo target 23. Khi chạy trên JVM 23, ứng dụng có thể gặp lỗi liên kết như `NoClassDefFoundError` hoặc `NoSuchMethodError`.

Không kết hợp `--release` với `--source` hoặc `--target`; javac không cho phép dùng các nhóm tùy chọn này cùng nhau. `--release` đã bao gồm ba mục tiêu cần thiết.

### Ví dụ giới hạn API theo từng release

```shell
# Java 23: API tối đa theo Java 23, class major 67.
javac --release 23 -d out23 src/main/java/com/example/App.java

# Java 24: có thể dùng Class-File API và Stream Gatherers ổn định.
javac --release 24 -d out24 src/main/java/com/example/App.java

# Java 25: có thể dùng ScopedValue ổn định.
javac --release 25 -d out25 src/main/java/com/example/App.java

# Java 27: có thể dùng API ổn định của JDK 27.
javac --release 27 -d out27 src/main/java/com/example/App.java
```

JDK 27 chỉ hỗ trợ `--release` cho release hiện tại và một tập release trước đó được javac công bố. Kiểm tra `javac --help` trên đúng JDK trước khi chọn release cũ; không giả định mọi phiên bản lịch sử đều còn được hỗ trợ.

## 5. Preview phải được compile và run trên cùng release

Preview feature của release N phải được biên dịch bằng compiler của release N với `--enable-preview`, kết hợp `--release N` hoặc `-source N`. Khi chạy, phải dùng JVM của cùng release N và bật Preview.

Ví dụ dùng Structured Concurrency Preview lần thứ bảy trong JDK 27:

```shell
# Dùng javac của JDK 27.
javac --enable-preview --release 27 -d out src/main/java/com/example/App.java

# Dùng java của JDK 27.
java --enable-preview -cp out com.example.App
```

Không thể dùng compiler JDK 27 với `--enable-preview --release 23` để lấy lại Preview của Java 23. Preview chỉ được bật cho release hiện tại của compiler. Muốn thử Preview Java 23, cần dùng compiler JDK 23 và runtime JDK 23.

Khi tính năng đã final ở release mới hơn, hãy chuyển source sang API chính thức và bỏ `--enable-preview` nếu dự án không còn sử dụng Preview khác. Ví dụ, mã dùng Scoped Values nên nhắm Java 25+ để dùng API chính thức thay vì giữ Preview Java 23/24.

## 6. Incubator module không phải Preview

Vector API trong Java 27 vẫn là Incubator lần thứ mười hai theo JEP 537. API nằm trong module `jdk.incubator.vector`; để dùng, cần thêm module khi biên dịch và chạy:

```shell
javac --add-modules jdk.incubator.vector -d out src/main/java/com/example/VectorApp.java
java --add-modules jdk.incubator.vector -cp out com.example.VectorApp
```

Nếu dùng JPMS, module ứng dụng khai báo dependency:

```java
module com.example.vectorapp {
    requires jdk.incubator.vector;
}
```

Không cần `--enable-preview` chỉ để bật Vector API. Tuy nhiên, vì API vẫn là incubator, cần dùng đúng JDK/module version mà ứng dụng đã kiểm thử. Không xem `jdk.incubator.vector` như một API Java SE ổn định và không giả định API của JDK 27 giống API incubator trong JDK 23.

## 7. Runtime JDK, compiler toolchain và target release

Một dự án có thể sử dụng nhiều JDK cho các nhiệm vụ khác nhau:

| Vai trò | Ví dụ cấu hình | Tác động |
| --- | --- | --- |
| JDK chạy Gradle/Maven | `JAVA_HOME`, Gradle daemon JVM, JDK chạy Maven | Quyết định môi trường chạy build tool và mặc định compiler nếu không chọn toolchain riêng |
| Compiler toolchain | JDK 27 | Quyết định compiler thực sự chạy và API công cụ có sẵn cho processor/plugin |
| Target release | `--release 23` | Giới hạn source, API và class-file output ở Java 23 |
| Test runtime | JDK 23, 25 hoặc 27 | Kiểm tra hành vi và khả năng nạp class trong runtime được chọn |
| Production runtime | JRE/JDK trong VM hoặc container | Quyết định API runtime, class-file version và bản vá bảo mật thực tế |

Nếu muốn kiểm thử khả năng chạy trên Java 23 nhưng build bằng JDK 27, cấu hình compiler `--release 23` và chạy test trên JDK 23. Nếu chỉ chạy test bằng JDK 27, test chưa chứng minh ứng dụng không gọi API mới hơn Java 23 qua reflection, service loading hoặc dependency runtime.

## 8. Maven và Maven Compiler Plugin

Maven Compiler Plugin 3.16.0 là phiên bản ổn định hiện hành tại thời điểm viết bài. Plugin mặc định sử dụng `javac` của JDK chạy Maven; có thể chọn JDK khác bằng Maven Toolchains hoặc cấu hình compiler tương ứng.

Ví dụ POM pin plugin version và target Java 23:

```xml
<properties>
    <maven.compiler.release>23</maven.compiler.release>
    <maven.compiler.plugin.version>3.16.0</maven.compiler.plugin.version>
</properties>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>${maven.compiler.plugin.version}</version>
            <configuration>
                <release>${maven.compiler.release}</release>
            </configuration>
        </plugin>
    </plugins>
</build>
```

Nếu cần dùng compiler JDK 27 trong khi Maven chạy trên JDK khác, cấu hình Maven Toolchains và khai báo JDK mong muốn. Hãy kiểm tra `mvn -version`, toolchain đã chọn và log compile để biết compiler nào thực sự được dùng.

Không nhầm phiên bản Maven Compiler Plugin với phiên bản Java target. Plugin 3.16.0 có thể điều khiển `javac` qua `--release 23`; nó không có nghĩa bytecode được tạo theo Java 27. Ngược lại, POM chỉ đặt `maven.compiler.release` nhưng Maven thực tế chạy bằng một JDK không hỗ trợ release đó thì build vẫn thất bại.

## 9. Gradle và Java toolchains

Gradle 9.8 là phiên bản đầu tiên hỗ trợ Java 27 để chạy Gradle daemon và dùng JDK 27 làm Java toolchain. Tài liệu tương thích hiện hành của Gradle 9.9.3 ghi nhận JVM 17–27 được hỗ trợ để chạy Gradle; JVM 28 trở lên chưa được hỗ trợ tại thời điểm tham chiếu.

Ví dụ dùng JDK 27 để compile source Java 23:

```kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(27)
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release = 23
}
```

Toolchain chọn JDK thực thi compiler; `options.release` giới hạn API, source và bytecode. Đây là hai cấu hình độc lập. Có thể chọn toolchain 25 và release 23, hoặc toolchain 27 và release 25 tùy chính sách dự án.

Gradle toolchain cũng có thể được dùng cho task test, Javadoc và các task hỗ trợ toolchain. Hãy kiểm tra JVM chạy Gradle daemon riêng với JDK chạy compiler/test. Một plugin bên thứ ba có thể chưa hỗ trợ JDK 27 dù Gradle đã hỗ trợ; tài liệu Gradle 9.8 lưu ý một số công cụ như PMD có thể chưa sẵn sàng với Java 27.

## 10. Annotation processor và plugin cũng có ma trận riêng

Annotation processor chạy trong môi trường compiler, không chạy theo `--release` của source. Ví dụ, build dùng JDK 27 với `--release 23` thì processor vẫn được nạp và thực thi trong compiler JDK 27. Vì vậy:

- Processor phải tương thích với JDK/compiler API đang chạy, không chỉ với target Java 23.
- Processor không nên phụ thuộc vào các package `com.sun.tools.javac.*` nội bộ vì chúng không phải API ổn định.
- Cần pin phiên bản processor và dependency runtime của processor.
- Từ JDK 23, `javac` không chạy processor nếu không có cấu hình/yêu cầu tường minh. Hãy khai báo `-processor`, `--processor-path`, `--processor-module-path` hoặc cấu hình tương ứng trong Maven/Gradle.
- Kiểm tra riêng processor cho main source và test source.

Các plugin như Surefire, Failsafe, PMD, Checkstyle, SpotBugs, Kotlin, Groovy, Scala, JaCoCo, Error Prone và plugin đóng gói đều có yêu cầu JDK riêng. Việc Maven/Gradle chạy được trên JDK 27 không chứng minh toàn bộ plugin đã hỗ trợ JDK 27. Đọc compatibility matrix của từng plugin và pin phiên bản đã kiểm thử.

## 11. JPMS và module path

Java Platform Module System có mặt từ Java 9. Khi cross-compile, module descriptor `module-info.java` cũng phải tương thích với release đích:

```java
module com.example.app {
    requires java.net.http;
    exports com.example.api;
}
```

Nếu `module-info.java` của dự án `requires` một module chỉ xuất hiện ở JDK 24 hoặc 27, dự án không thể compile đúng theo `--release 23`. Cần kiểm tra module có tồn tại và export package tương ứng trong target release hay không.

Với incubator module như `jdk.incubator.vector`, cần khai báo module phù hợp và thêm `--add-modules` hoặc `requires` tương ứng. Incubator module không nên được đưa vào hợp đồng công khai của một thư viện yêu cầu tương thích rộng nếu chưa chấp nhận thay đổi API giữa các JDK.

Nếu dùng `jlink` để tạo runtime image, hãy tạo image bằng JDK có phiên bản tương ứng với runtime mong muốn và đưa đúng các module ứng dụng cùng module phụ thuộc vào image. `--release` của `javac` không biến `jlink` JDK 27 thành công cụ tạo runtime JDK 23.

## 12. Container và môi trường production

Container cần có hai quyết định riêng: JDK/JDK image ở build stage và runtime/JRE image ở stage chạy ứng dụng. Ví dụ, có thể build bằng JDK 27 với `--release 23`, rồi chạy bằng runtime 25 hoặc 27 nếu mọi dependency tương thích. Nếu ứng dụng dùng API chính thức từ Java 25, runtime phải là Java 25 trở lên; nếu dùng Preview Java 27, runtime phải đúng JDK 27 và bật Preview.

Một số image JDK 27 đã được công bố:

| Nhà cung cấp image | Ví dụ tag có sẵn | Lưu ý |
| --- | --- | --- |
| Amazon Corretto | `amazoncorretto:27-jdk`, `27-al2023-jdk` | Docker Official Image; có biến thể JDK, headless và JRE tùy hệ điều hành |
| Azul Zulu | `azul-zulu:27`, `azul-zulu:27-jre` | Có image Docker Official; các gói Subscriber Availability và Community Availability có chính sách hỗ trợ khác nhau |
| BellSoft Liberica | `bellsoft/liberica-openjdk-debian:27-cds` | Verified Publisher; kiểm tra tag JDK/JRE, kiến trúc và biến thể base image trước khi dùng |
| Eclipse Temurin | `eclipse-temurin` với tag theo release | Docker Official Image; kiểm tra tag hiện hành, kiến trúc và nguồn cập nhật của Adoptium |

Ví dụ multi-stage ở mức ý tưởng:

```dockerfile
# Build stage: dùng JDK 27 để compile theo API Java 25.
FROM amazoncorretto:27-al2023-jdk AS build
WORKDIR /workspace
COPY . .
RUN ./mvnw -B -ntp clean package -Dmaven.compiler.release=25

# Runtime stage: Java 25 là đủ nếu ứng dụng chỉ dùng API tối đa Java 25.
FROM amazoncorretto:25-al2023-headless
WORKDIR /app
COPY --from=build /workspace/target/app.jar app.jar
ENTRYPOINT ["java", "-jar", "app.jar"]
```

Tag trong ví dụ minh họa cách tách build/runtime; hãy xác minh tag JDK/JRE và digest đang phát hành trước khi dùng trong CI. Với production, pin image theo digest bất biến thay vì chỉ dùng tag mutable như `latest` hoặc `27`. Đồng thời kiểm tra:

- CPU architecture: `amd64`, `arm64` hoặc kiến trúc đang chạy thật.
- Base OS và libc: image Alpine dùng musl, còn nhiều image Debian/Ubuntu/AlmaLinux dùng glibc; native library có thể phụ thuộc ABI.
- JDK hay JRE: build stage cần compiler và công cụ; runtime stage thường chỉ cần runtime tối thiểu.
- CA certificates, timezone data, font, locale, native library và user permission.
- Digest, chữ ký/provenance, bản vá bảo mật và lịch cập nhật của image.
- Runtime trong Kubernetes/VM phải đúng mức API và bytecode mà ứng dụng yêu cầu.

## 13. Ma trận nhà cung cấp JDK và hỗ trợ production

Các nhà cung cấp phân phối OpenJDK có lịch cập nhật, điều kiện hỗ trợ và vòng đời riêng. Bảng dưới đây là ảnh chụp chính sách được công bố tại ngày 29-11-2026, không phải cam kết hỗ trợ chung cho mọi sản phẩm hoặc mọi khách hàng.

| Nhà cung cấp | JDK 27 | JDK 25 LTS | Cách hiểu khi chọn production |
| --- | --- | --- | --- |
| Oracle JDK | Non-LTS; Premier Support đến tháng 03-2027, không có Extended Support theo roadmap hiện tại | LTS; Premier đến 09-2030, Extended đến 09-2033 | Kiểm tra entitlement, license và support contract; Oracle JDK và Oracle OpenJDK builds có điều khoản khác nhau |
| Amazon Corretto | Feature Release; GA 09-2026, EOL dự kiến 04-2027 | LTS; EOL dự kiến 10-2032 | Corretto là bản phân phối production-ready; AWS Support Plan là dịch vụ riêng với lịch phát hành của Corretto |
| BellSoft Liberica | Non-LTS; commercial support theo roadmap đến 09-2027 | LTS; commercial support theo roadmap đến 03-2034 | Có các lựa chọn JDK, JRE, embedded và container; xác nhận đúng gói support và nền tảng |
| Eclipse Temurin | Có binary JDK 27; community support theo Adoptium | LTS; lịch công bố ít nhất đến 09-2033 | Eclipse không trực tiếp cung cấp SLA thương mại; có các đơn vị bên thứ ba cung cấp hỗ trợ theo hợp đồng |
| Microsoft Build of OpenJDK | Có thể có binary non-LTS; Microsoft không cung cấp commercial support cho non-LTS | LTS; earliest end-of-support 09-2030 | Commercial support chỉ áp dụng cho workload Azure/Azure Stack/Azure Arc và khách hàng có Azure Support Plan |
| Azul Zulu | Có các bản build Zulu 27 và cập nhật PSU | Có các bản build Zulu 25 LTS | Phân biệt Community Availability và Subscriber Availability; kiểm tra support lifecycle, nền tảng và điều kiện hợp đồng của gói đã chọn |

Java 23 là non-LTS. Tại thời điểm bài viết, các mốc hỗ trợ thông thường của nhiều nhà cung cấp cho Java 23 đã kết thúc hoặc không còn là lựa chọn dài hạn. Vì vậy, “tương thích source Java 23” không đồng nghĩa “nên chạy production trên JDK 23”. Có thể giữ `--release 23` để tương thích API/bytecode nhưng triển khai trên JDK 25 LTS nếu dependency và kiểm thử runtime xác nhận tương thích.

### Chọn vendor theo yêu cầu vận hành

Không có một vendor duy nhất phù hợp mọi tổ chức. Khi đánh giá, cần xác nhận:

1. Có binary cho OS, CPU architecture và base image đang dùng hay không.
2. Bản release là LTS hay feature release; ngày cập nhật cuối và ngày kết thúc hỗ trợ là khi nào.
3. Hỗ trợ là community hay commercial; SLA, CVE response và kênh escalation thuộc hợp đồng nào.
4. Có chứng nhận TCK/compatibility và các gói crypto/FIPS/CA mà hệ thống yêu cầu hay không.
5. Cách cấp phép và quyền sử dụng trong development, CI, staging, production và container.
6. Có thể pin vendor/version/digest và cập nhật security patch theo lịch vận hành hay không.

LTS là lựa chọn phù hợp khi cần thời gian bảo trì dài, nhưng vẫn phải theo dõi update release và chính sách của vendor. Feature release như JDK 27 có thể phù hợp cho nhóm cần tính năng mới và có lịch nâng cấp sáu tháng rõ ràng; không nên chọn chỉ vì đó là JDK mới nhất.

## 14. Ma trận triển khai mẫu

| Mục tiêu | Compiler/toolchain | `--release` | Runtime | Feature status |
| --- | --- | ---: | --- | --- |
| Giữ tương thích ứng dụng Java 23 | JDK 27 hoặc JDK 23 | 23 | JDK 25 LTS hoặc 27; chỉ dùng runtime 23 khi có lý do và vendor còn hỗ trợ | Chỉ dùng feature stable của Java 23; không dùng Preview 23 cũ |
| Dùng Class-File API hoặc Stream Gatherers | JDK 27 | 24 | Java 24+ | API stable từ Java 24 |
| Dùng Scoped Values chính thức | JDK 27 | 25 | Java 25+ | API stable từ Java 25 |
| Thử Structured Concurrency của JDK 27 | JDK 27 | 27 với `--enable-preview` | JDK 27 với `--enable-preview` | Preview lần thứ bảy; không dùng như API ổn định |
| Thử Vector API của JDK 27 | JDK 27 và `--add-modules jdk.incubator.vector` | 27 | JDK 27 cùng incubator module | Incubator lần thứ mười hai; API có thể thay đổi |

Ma trận này mô tả baseline kỹ thuật. Trước khi chọn, vẫn cần kiểm tra API mà dependency bên thứ ba sử dụng, module descriptor, annotation processor, compiler plugin và runtime image.

## 15. Quy trình xác định ma trận cho một dự án

1. **Chọn runtime production trước.** Xác định release, vendor, LTS/support window, OS và CPU architecture.
2. **Chọn source/API target.** Nếu cần chạy trên Java 23, đặt `--release 23`; nếu cần API Java 24/25, nâng target tương ứng.
3. **Chọn compiler toolchain.** Dùng JDK có thể chạy build tool và hỗ trợ `--release` đã chọn.
4. **Kiểm tra bytecode.** Dùng `javap -verbose` hoặc công cụ phân tích class file để xác nhận major/minor version.
5. **Kiểm tra Preview/Incubator.** Không dùng Preview cũ như API ổn định; với Preview, compile và run cùng release; với Incubator, khai báo module và pin JDK.
6. **Kiểm tra build ecosystem.** Xác minh Gradle/Maven, compiler plugin, test plugin, annotation processor và plugin phân tích mã hỗ trợ compiler JDK.
7. **Kiểm tra JPMS và dependency.** Đảm bảo module và API được yêu cầu có trong target release và runtime image.
8. **Kiểm tra container.** Pin image digest, JDK/JRE, base OS, architecture và runtime security update.
9. **Chạy test trên runtime tối thiểu.** Test không chỉ trên JDK build mới nhất; cần test bằng đúng runtime thấp nhất mà sản phẩm cam kết hỗ trợ.
10. **Lập lịch nâng cấp.** Theo dõi release notes, vendor support calendar, CVE và thay đổi Preview/Incubator.

Các lệnh kiểm tra nhanh:

```shell
java --version
javac --version
mvn -version
./gradlew --version
javac --help
javap -verbose target/classes/com/example/App.class
```

## 16. Kết luận về khả năng tương thích

- `--release` là cơ chế chính để cross-compile an toàn vì nó ràng buộc source, API và bytecode cùng một release.
- JDK 27 có thể compile code Java 23, nhưng không thể đưa API Java 24/25/27 vào chương trình cần chạy trên Java 23 bằng cách chỉ đặt `-source` và `-target`.
- Bytecode major 67/68/69/71 tương ứng Java 23/24/25/27; runtime cũ không chạy được class file mới hơn.
- Preview yêu cầu cùng release ở compile và run; Incubator cần module riêng và có thể thay đổi giữa các JDK.
- Maven/Gradle, compiler plugin, annotation processor, JPMS và container đều cần được đưa vào ma trận, không chỉ kiểm tra `javac`.
- Java 23 là non-LTS; hãy tách mục tiêu tương thích Java 23 khỏi quyết định runtime production và vòng đời hỗ trợ vendor.

## Tài liệu tham khảo

- [The `javac` Command (Java SE 27)](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html) — ý nghĩa `--release`, `--source`, `--target`, API platform và giới hạn cross-compilation.
- [Preview Features (Java SE 27)](https://docs.oracle.com/en/java/javase/27/language/preview-language-vm-features.html) — cách bật Preview khi compile/run và giới hạn theo release.
- [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html) và [Significant Changes in JDK 27](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html) — Preview/Incubator và thay đổi của JDK 27.
- [Java SE 27 ClassFile API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.html) — các hằng major version Java 23–27 và Preview minor version.
- [JDK 23 Release Notes](https://www.oracle.com/java/technologies/javase/23all-relnotes.html) và [Javadoc Markdown](https://docs.oracle.com/en/java/javase/24/javadoc/using-markdown-documentation-comments.html) — Javadoc Markdown stable từ JDK 23 và các Preview/Incubator của Java 23.
- [Significant Changes in JDK 24](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html) và [JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24all-relnotes.html) — Class-File API và Stream Gatherers final từ Java 24.
- [Significant Changes in JDK 25](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html) và [Java Language Changes Summary](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-summary.html) — Scoped Values, Flexible Constructor Bodies, Module Import Declarations và Compact Source Files final từ Java 25.
- [Gradle Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html), [Gradle Toolchains](https://docs.gradle.org/current/userguide/toolchains.html) và [Gradle 9.8 Release Notes](https://docs.gradle.org/9.8.0/release-notes.html) — hỗ trợ JDK 27 cho daemon và toolchains.
- [Maven Compiler Plugin 3.16.0](https://maven.apache.org/plugins/maven-compiler-plugin/compile-mojo.html) và [Setting `--release`](https://maven.apache.org/components/plugins-archives/maven-compiler-plugin-3.15.0/examples/set-compiler-release.html) — chọn compiler JDK bằng Toolchains và cấu hình target release.
- [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — vòng đời hỗ trợ Oracle JDK 25 LTS và JDK 27 non-LTS.
- [Amazon Corretto Support Calendar](https://aws.amazon.com/corretto/faqs/), [BellSoft Liberica Support](https://bell-sw.com/support/), [Adoptium Temurin Support](https://adoptium.net/support/) và [Microsoft Build of OpenJDK Support](https://learn.microsoft.com/en-us/java/openjdk/support) — các chính sách hỗ trợ theo vendor.
- [Azul Zulu Docker Tags](https://docs.azul.com/core/docker-image-tags.html), [Amazon Corretto Official Image](https://hub.docker.com/_/amazoncorretto) và [BellSoft Liberica Images](https://hub.docker.com/r/bellsoft/liberica-openjdk-debian/tags) — ví dụ image JDK 27 và các biến thể runtime.
