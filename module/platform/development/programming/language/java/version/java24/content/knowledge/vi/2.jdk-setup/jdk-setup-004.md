# Thiết lập SDK, language level và runtime Java 24 trong IDE

Java 24 là phiên bản Java SE phát hành tháng 3/2025. Muốn học hoặc kiểm thử các khả năng của **JDK 24** như Stream Gatherers, Class-File API, tối ưu virtual threads, AOT hay các thuật toán mật mã hậu lượng tử, trước tiên cần biết chính xác **JDK nào biên dịch mã** và **JVM nào thực thi chương trình**. Việc chỉ chọn “Java 24” trong một ô cài đặt của IDE chưa bảo đảm hai điều đó.

> **Lưu ý về thời điểm sử dụng (11/2026):** Java 24 là bản *non-LTS*, đã hết chu kỳ cập nhật thông thường của Oracle từ 9/2025. Dùng JDK 24 để học tính năng theo phiên bản, tái hiện lỗi hoặc kiểm thử khả năng tương thích; với hệ thống mới cần duy trì dài hạn, ưu tiên một bản LTS đang được hỗ trợ (chẳng hạn Java 25) và chính sách hỗ trợ của nhà cung cấp JDK. Bản JDK 24 lưu trữ có thể thiếu các bản vá bảo mật mới; không mặc định dùng nó cho production.

## 1. Phân biệt các tầng cấu hình

| Tầng | Vai trò | Câu hỏi cần trả lời |
| --- | --- | --- |
| **Project SDK / Module SDK** | JDK mà IDE gắn với dự án hoặc module để nhận diện thư viện chuẩn, biên dịch khi dùng trình build nội bộ | IDE đang tham chiếu tới thư mục JDK nào? |
| **Language level** | Mức cú pháp Java được editor và compiler của IDE chấp nhận; có thể chọn riêng cho module | Có đang cho phép cú pháp Java 24 hay chế độ preview? |
| **Compiler JDK và `--release`** | JDK thực hiện biên dịch; `--release 24` giới hạn cú pháp, API chuẩn và đầu ra tương thích Java 24 | File `.class` được biên dịch cho phiên bản nào? |
| **Build tool JVM** | JVM khởi chạy Maven hoặc Gradle; có thể khác JDK dùng để biên dịch nếu có toolchain | Maven/Gradle đang chạy bằng JVM nào? |
| **Application runtime / Run Configuration** | JVM thực sự chạy ứng dụng, debug hoặc test | Khi Run, `java.version` và `java.home` là gì? |
| **IDE runtime và terminal** | JVM chạy chính IDE và lệnh `java` trong terminal; không nhất thiết trùng các tầng trên | Cài đặt nào đang được kiểm tra? |

Ví dụ: Project SDK = JDK 24, nhưng Run Configuration dùng JDK 21 thì mã biên dịch Java 24 có thể báo `UnsupportedClassVersionError`. Ngược lại, máy có JDK 25 và biên dịch bằng `--release 24` có thể tạo mã đích Java 24, nhưng điều đó **không chứng minh** ứng dụng đang chạy trên JDK 24.

Quy tắc thực hành cho bài này: **compiler có hỗ trợ release 24 → language level 24 → output Java 24 → Run bằng JDK 24**. Khi làm dự án thực tế, lưu yêu cầu compiler/release trong cấu hình build để đồng bộ IDE, terminal và CI. Bytecode Java 24 có **major version 68**.

## 2. Chuẩn bị JDK 24 và kiểm tra đường dẫn

1. Cài **JDK 24** từ bản phân phối đáng tin cậy, đúng hệ điều hành và kiến trúc CPU (x64/ARM64). Với bản cũ, xem [Oracle Java SE 24 Archive](https://www.oracle.com/java/technologies/javase/jdk24-archive-downloads.html); kiểm tra điều khoản cấp phép, mã băm/tính toàn vẹn tệp và cảnh báo về bản vá. Một bản JRE đơn thuần không cung cấp đầy đủ `javac`.
2. Ghi lại **thư mục gốc của JDK** có `bin/java` và `bin/javac`. Ví dụ Windows: `C:\jdks\jdk-24`; Linux: `/opt/jdk-24`. Đây là đường dẫn đưa vào IDE và `JAVA_HOME`, không phải đường dẫn tới thư mục `bin`.
3. Nếu có nhiều JDK, ưu tiên chọn phiên bản **theo từng dự án**. Có thể thiết lập tạm biến môi trường cho terminal đang dùng:

**Windows PowerShell** (thay đường dẫn bằng JDK 24 đã cài):

```powershell
$env:JAVA_HOME = 'C:\jdks\jdk-24'
$env:Path = "$env:JAVA_HOME\bin;$env:Path"
java -version
javac -version
Get-Command java
```

**Linux/macOS** (đường dẫn tùy cách cài; trên macOS có thể dùng `/usr/libexec/java_home -v 24` để xác định JDK đã đăng ký):

```bash
export JAVA_HOME=/opt/jdk-24
export PATH="$JAVA_HOME/bin:$PATH"
java -version
javac -version
command -v java
```

Kết quả mong đợi: `java -version` và `javac -version` đều thuộc nhánh **24**. Trên máy có nhiều bản JDK, kiểm tra cả vị trí lệnh (`Get-Command java` hoặc `command -v java`). Thay đổi `JAVA_HOME` trong terminal **không tự cập nhật** các Run Configuration hay toolchain đã thiết lập riêng trong IDE.

## 3. Cấu hình từng IDE

### 3.1. IntelliJ IDEA

Với phiên bản IntelliJ IDEA hiện hành có hỗ trợ Java 24:

1. Vào **File → Project Structure → SDKs** (hoặc phần quản lý SDK), chọn **Add JDK** rồi trỏ đến thư mục gốc JDK 24.
2. Trong **Project Structure → Project**, chọn **Project SDK = JDK 24**, **Language level = 24**. Với bài thử các tính năng Java 24 đã chuẩn hóa, chọn mức ngôn ngữ thông thường, **không bật preview**.
3. Với dự án nhiều module, xem **Project Structure → Modules → Dependencies → Module SDK** và **Modules → Sources → Language level**; module có thể ghi đè cấu hình của project.
4. Nếu dùng trình biên dịch của IntelliJ, kiểm tra **Settings → Build, Execution, Deployment → Compiler → Java Compiler**, đặt target bytecode tương ứng **24**; nếu dự án dùng Maven/Gradle, chỉnh `pom.xml` hoặc `build.gradle(.kts)` như phần 4 thay vì chỉ chỉnh trong IDE.
5. Vào **Run → Edit Configurations → cấu hình Java Application → JRE**, chọn **JDK 24** và đúng module/classpath. Chạy chương trình kiểm chứng ở phần 5 để xác thực JVM thực tế.

**Với Maven/Gradle trong IntelliJ:** kiểm tra thêm **Settings → Build Tools → Maven → Runner → JRE** hoặc **Settings → Build Tools → Gradle → Gradle JVM**. Những giá trị này là JVM chạy *công cụ build*, không mặc nhiên là toolchain biên dịch hay JVM của ứng dụng. Nếu IDE giao việc build/run cho Maven hoặc Gradle, cấu hình build và toolchain có tính quyết định; đồng bộ lại dự án sau khi sửa.

### 3.2. Eclipse IDE

1. Chọn phiên bản **Eclipse IDE/JDT đang được duy trì và hỗ trợ Java 24**, cập nhật Java tooling cần thiết.
2. Vào **Preferences → Java → Installed JREs** (trên Windows/Linux thường ở menu **Window → Preferences**), **Add → Standard VM**, trỏ tới **thư mục JDK 24** rồi chọn làm JRE của dự án nếu cần. Nhãn “JRE” trong UI có thể đại diện cho cả JDK.
3. Tại **Project → Properties → Java Build Path → Libraries**, xác nhận **JRE System Library** đang tham chiếu JDK 24. Nếu cần, chọn **Execution Environment: JavaSE-24** khi IDE cung cấp môi trường này.
4. Vào **Project → Properties → Java Compiler**, bật cấu hình riêng cho dự án và đặt **Compiler compliance level = 24**; tính năng preview là tùy chọn riêng.
5. Mở **Run → Run Configurations → Java Application → JRE** để chọn JVM chạy **JDK 24**, sau đó xác thực bằng đầu ra của chương trình.

Với dự án Maven/Gradle được nhập vào Eclipse, các thay đổi tại build file có thể được đồng bộ lại vào IDE. Không dựa vào tùy chọn compiler cục bộ nếu cấu hình dự án quy định phiên bản khác.

### 3.3. Visual Studio Code (Extension Pack for Java)

1. Cài **Extension Pack for Java** và giữ các extension Java ở phiên bản hỗ trợ JDK 24.
2. Mở **Command Palette → Java: Configure Java Runtime** để xem JDK phát hiện được và cấu hình runtime của project.
3. Khi cần chỉ rõ JDK cục bộ, cấu hình trong `settings.json` (ví dụ Linux; trên Windows thay bằng đường dẫn có dấu `\\` escape hợp lệ trong JSON):

```json
{
  "java.configuration.runtimes": [
    {
      "name": "JavaSE-24",
      "path": "/opt/jdk-24",
      "default": true
    }
  ]
}
```

`default: true` có ý nghĩa đặc biệt với dự án **không do build tool quản lý**; với Maven/Gradle, runtime của project và compile target phải theo cấu hình build tương ứng. Chạy qua **Run/Debug** rồi kiểm tra `java.version` và `java.home`, vì JDK chạy Java Language Server, terminal tích hợp và ứng dụng có thể là các bản khác nhau.

## 4. Khóa cấu hình biên dịch ở cấp dự án

### Maven: dùng `--release` thay cho cặp `source/target`

Trong `pom.xml` của dự án thử Java 24:

```xml
<properties>
    <maven.compiler.release>24</maven.compiler.release>
</properties>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.16.0</version>
        </plugin>
    </plugins>
</build>
```

Maven Compiler Plugin chuyển `release=24` thành tùy chọn tương ứng của `javac`. `--release` kiểm tra cả **API chuẩn có trong Java 24**; chỉ đặt `-source 24 -target 24` bằng JDK mới hơn có thể vô tình dùng API thuộc Java mới hơn. Để biên dịch Java 24, compiler phải có hỗ trợ release này (ví dụ JDK 24 hoặc JDK mới hơn còn hỗ trợ target 24).

```bash
./mvnw -version
./mvnw clean test
```

Trên Windows chạy `.\mvnw.cmd`; nếu repo chưa có Maven Wrapper thì dùng `mvn`. `mvn -version` hiển thị JDK **khởi chạy Maven**. Nếu cần Maven chạy trên một JDK và compiler/test dùng JDK 24 riêng, cấu hình **Maven Toolchains**; khi có toolchain, `mvn -version` không đủ xác nhận JDK được compiler sử dụng.

### Gradle: dùng Java Toolchains và `options.release`

Trong `build.gradle.kts`:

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
```

Toolchain chọn JDK phù hợp cho các tác vụ Java được hỗ trợ; `options.release` xác định API/bytecode đích của công việc biên dịch. **Gradle 8.14 trở lên** có hỗ trợ chính thức Java 24 cho *toolchains* và chạy Gradle (theo [compatibility matrix](https://docs.gradle.org/current/userguide/compatibility.html)); kiểm tra phiên bản **Gradle Wrapper** của dự án, vì IDE có thể sử dụng wrapper khác Gradle toàn cục.

```bash
./gradlew --version
./gradlew -q javaToolchains
./gradlew test
```

Trên Windows dùng `.\gradlew.bat`. Nếu không có JDK 24 tại máy và dự án chưa cấu hình nguồn tải toolchain, Gradle có thể báo không tìm được toolchain. Cài JDK 24 và cho Gradle phát hiện hoặc cấu hình cơ chế cấp phát JDK mà dự án đang sử dụng. JVM chạy **Gradle Daemon** không nhất thiết cùng phiên bản với JDK toolchain dùng để biên dịch.

## 5. Bài kiểm tra xuyên suốt từ IDE đến runtime

Tạo file `Java24Check.java` dưới source root của ứng dụng Java (hoặc tại thư mục trống để chạy bằng terminal):

```java
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class Java24Check {
    public static void main(String[] args) {
        System.out.println("java.version = " + System.getProperty("java.version"));
        System.out.println("java.home = " + System.getProperty("java.home"));
        System.out.println("runtime.feature = " + Runtime.version().feature());

        var windows = Stream.of(1, 2, 3, 4, 5)
                .gather(Gatherers.windowFixed(2))
                .toList();
        System.out.println("windows = " + windows);
    }
}
```

**Vì sao dùng ví dụ này?** `Stream.gather(...)` và `Gatherers.windowFixed(...)` trở thành **API chuẩn ở Java 24** (JEP 485). Đây là bài kiểm tra thực tế để phát hiện compiler hoặc thư viện chuẩn bị trỏ nhầm sang Java 23 trở xuống; không cần `--enable-preview`.

Nếu chạy trực tiếp bằng JDK 24 tại terminal:

```bash
javac --release 24 Java24Check.java
java Java24Check
javap -verbose Java24Check
```

Khi chạy bằng Run/Debug trong IDE, kết quả chính cần đối chiếu:

```text
java.version = 24...
java.home = .../jdk-24...
runtime.feature = 24
windows = [[1, 2], [3, 4], [5]]
```

Trong đầu ra `javap -verbose`, file class được biên dịch bằng `--release 24` có dòng `major version: 68`. Đường dẫn `java.home` và số `runtime.feature` xác nhận JVM **đang chạy**; major version xác nhận **định dạng bytecode đích**, không chứng minh chương trình nhất thiết đang được chạy bằng JDK 24.

### Khi bài học chủ động dùng preview của Java 24

Một số tính năng tại thời điểm **JDK 24** vẫn ở chế độ preview, trong khi Stream Gatherers và Class-File API đã chính thức. Với mã sử dụng **preview của chính JDK 24**, chọn language level hỗ trợ preview trong IDE và bật đồng thời compiler/runtime:

```bash
javac --enable-preview --release 24 PreviewExample.java
java --enable-preview PreviewExample
```

Với dự án Maven/Gradle, cấu hình tham số tương ứng cho **compiler lẫn tác vụ chạy/test** trong build file; chỉ bật VM option ở Run Configuration không làm compiler chấp nhận preview. Tính năng preview có thể đổi API/ngữ nghĩa giữa các bản JDK; không áp dụng cú pháp hay tham số từ bài hướng dẫn dành riêng cho JDK 25/26/27 vào bài biên dịch bằng JDK 24.

## 6. Chẩn đoán lỗi thường gặp

| Biểu hiện | Nguyên nhân hay gặp | Cách xử lý |
| --- | --- | --- |
| `error: release version 24 not supported` | `javac` dùng để build quá cũ, hoặc IDE/build tool chọn nhầm compiler | Kiểm tra `javac -version`, Maven/Gradle toolchain và JDK compiler mà IDE gọi; chọn JDK có hỗ trợ `--release 24`. |
| `UnsupportedClassVersionError` có **class file version 68.0** | JVM chạy ứng dụng cũ hơn Java 24 | Kiểm tra **Run Configuration → JRE**, JVM của task test hoặc runtime container; chuyển sang runtime phù hợp. |
| `cannot find symbol` ở `Gatherers` hoặc `Stream.gather` | Classpath/JDK API đang ở Java 23 trở xuống, hoặc compile release thấp hơn 24 | Xác thực Project/Module SDK, toolchain, `--release 24` rồi đồng bộ dự án. |
| Terminal hiển thị Java 24 nhưng Run trong IDE vẫn chạy Java khác | Terminal `PATH`/`JAVA_HOME` độc lập với Run Configuration | In `java.version` và `java.home` trong chương trình, chỉnh JRE của chính cấu hình Run. |
| Gradle báo không tìm được Java 24 toolchain | Chưa cài JDK 24, chưa được Gradle phát hiện hoặc chưa cấu hình cấp phát toolchain | Kiểm tra `./gradlew -q javaToolchains`, đường dẫn JDK và cài đặt toolchain; sau đó sync lại. |
| Gradle không hoạt động với Java 24 | Gradle Wrapper quá cũ hoặc JVM chạy Gradle không tương thích với phiên bản wrapper | Kiểm tra `./gradlew --version` và ma trận tương thích chính thức; cập nhật wrapper theo chính sách dự án. |
| Mã preview báo preview disabled / không chạy | Thiếu `--enable-preview` ở compiler hoặc JVM | Cấp flag ở đúng tác vụ compile và run/test, đồng bộ preview language level. |
| IDE hiển thị Java 24 nhưng CI cho kết quả khác | File build/CI không khóa toolchain hoặc release | Khai báo trong `pom.xml`/`build.gradle(.kts)` và thiết lập JDK tương ứng trong môi trường CI. |

## 7. Checklist hoàn thành

- [ ] Đã cài và xác thực được **JDK 24** (`java` và `javac`); hiểu giới hạn hỗ trợ bảo mật của bản non-LTS.
- [ ] **Project SDK / Module SDK** chọn đúng JDK cho bài học.
- [ ] **Language level** phù hợp Java 24; chỉ bật preview khi thực sự cần.
- [ ] Maven/Gradle có **release/toolchain** được khai báo trong cấu hình dự án; IDE đã đồng bộ lại.
- [ ] **Run/Debug JRE** trỏ đúng runtime, xác thực bằng `java.version` và `java.home`.
- [ ] Chương trình `Java24Check` in ra `runtime.feature = 24` và tập cửa sổ từ Stream Gatherers; bytecode đích có major version **68**.
- [ ] Khi chuyển sang JDK được hỗ trợ lâu dài, đánh giá lại tính năng theo **trạng thái chuẩn hóa của phiên bản đích** và chạy lại build/test.

## Tài liệu tham chiếu

- [Oracle — Java SE 24 Archive Downloads](https://www.oracle.com/java/technologies/javase/jdk24-archive-downloads.html) và [Java SE Support Roadmap](https://www.oracle.com/technetwork/java/javase/documentation/eol-135779.html): thời điểm hỗ trợ, tải bản Java 24 lưu trữ.
- [JetBrains — Which JDK is IntelliJ IDEA using for your project?](https://support.jetbrains.com/hc/en-us/articles/40252201177618-Which-JDK-is-IntelliJ-IDEA-using-for-your-project): project/module SDK, language level, compiler và Run/Debug JRE (cập nhật 10/2026).
- [Microsoft — Managing Java Projects in VS Code](https://code.visualstudio.com/docs/java/java-project): `Java: Configure Java Runtime` và `java.configuration.runtimes`.
- [Apache Maven — Setting the `--release` of the Java Compiler](https://maven.apache.org/components/plugins/maven-compiler-plugin/examples/set-compiler-release.html) và [Guide to Using Toolchains](https://maven.apache.org/guides/mini/guide-using-toolchains).
- [Gradle — Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html) và [Toolchains for JVM Projects](https://docs.gradle.org/current/userguide/toolchains.html).
- [Oracle — Stream Gatherers (Java 24)](https://docs.oracle.com/en/java/javase/24/core/stream-gatherers.html), [`javac` command (Java 24)](https://docs.oracle.com/en/java/javase/24/docs/specs/man/javac.html) và [ClassFile API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassFile.html): API chuẩn, tùy chọn compiler và class-file version.
