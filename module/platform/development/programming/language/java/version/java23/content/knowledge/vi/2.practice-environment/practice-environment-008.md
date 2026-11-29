# Ghi lại môi trường để tái hiện kết quả và lỗi

> **Module:** `JAVA_VERSION_JAVA23` · **Chương:** Môi trường thực hành.
>
> **Mục tiêu:** ghi được đầy đủ môi trường biên dịch và chạy Java, mã nguồn, dependency, tham số, dữ liệu và bằng chứng để một người khác tái hiện được lỗi; phân biệt vấn đề do code, JDK, IDE, build tool, CI hoặc hệ điều hành.
>
> **Mốc nội dung:** 29/11/2026. Java 23 là bản **không LTS** và không còn được nhiều nhà cung cấp duy trì bản vá. Hãy dùng JDK 23 đã lưu trữ trong môi trường thử nghiệm có kiểm soát chỉ khi phải tái hiện hành vi **đúng Java 23**. Với dự án vận hành, ưu tiên một dòng LTS còn được vendor hỗ trợ như JDK 25 hoặc 21 theo chính sách của hệ thống.

## 1. Vì sao “máy tôi chạy được” không đủ để tái hiện?

Khi hai người dùng **cùng mã Java** nhưng nhận kết quả khác nhau, nguyên nhân có thể nằm ngoài file `.java`:

- Compiler `javac` thuộc hai JDK khác nhau; mức ngôn ngữ và API `--release` khác nhau.
- Lệnh `java` trong terminal chạy bản JDK A, nhưng IDE, Gradle daemon, Maven toolchain hoặc test runner khởi tạo JVM B.
- Dependency được resolve từ version range, SNAPSHOT, repository, cache hoặc plugin khác nhau.
- Hệ điều hành, CPU architecture, quyền file, case sensitivity và native libraries khác nhau.
- Tham số `-D`, JVM flags, module/classpath, biến `JAVA_TOOL_OPTIONS`, locale, timezone và charset khác nhau.
- Data fixture, trạng thái database, dịch vụ ngoài, thứ tự test, đồng hồ hoặc mức song song khác nhau.
- Cùng Git commit nhưng một máy còn local changes hoặc file sinh ra chưa commit.

Vì vậy, bản mô tả “Java 23 trên Windows” vẫn **thiếu**: bản vá JDK, vendor, commit, build tool, compiler flags, runtime flags, input và chính xác lệnh tạo ra lỗi.

### Ba mục tiêu khác nhau

| Mục tiêu | Tiêu chí đạt | Bằng chứng |
| --- | --- | --- |
| **Tái hiện lỗi** | Lặp lại các bước và quan sát cùng triệu chứng | Command, đầu vào, kết quả mong đợi/thực tế, log, môi trường |
| **Tái hiện build** | Build lại từ cùng đầu vào và dependency đã kiểm soát, chạy với hành vi tương ứng | Commit, wrapper, plugin/dependencies, JDK, checksum artifacts |
| **Reproducible build từng byte** | Hai artifact có cùng SHA-256 | Cấu hình deterministic, timestamps/archive metadata, inputs và tool versions |

Một build chạy đúng không nhất thiết cho file JAR giống từng byte vì timestamp và metadata archive có thể khác. Ngược lại, checksum giống nhau cũng chưa khẳng định ứng dụng hoạt động đúng trên mọi JVM.

## 2. Checklist dữ liệu môi trường bắt buộc

| Tầng | Ghi lại | Giúp xác định |
| --- | --- | --- |
| **Thời điểm** | Timestamp UTC, local timezone, tên lần chạy/CI job | Tìm đúng log và trạng thái phụ thuộc |
| **Source** | Full Git SHA, branch, trạng thái working tree, testcase | Người khác chạy đúng mã nguồn |
| **Compiler** | `javac -version`, `--release`, `--enable-preview`, encoding, annotation processor | Mức source/API/classfile đã biên dịch |
| **Runtime** | Vendor, Java runtime version đầy đủ, VM build, JVM flags, system properties có liên quan | JVM thực sự chạy ứng dụng |
| **Build** | Maven/Gradle Wrapper, plugins, toolchains, dependencies đã resolve | Phân biệt build tool và toolchain |
| **OS/tài nguyên** | OS/version, architecture, filesystem, CPU/RAM/container limits | Lỗi native, I/O, concurrency, performance |
| **Locale/time** | Locale, timezone, charset, đồng hồ thời điểm chạy | Lỗi parse/format và serialization |
| **Input/output** | Dữ liệu và SHA-256 fixtures, command, exit code, stdout/stderr, stack trace | Kiểm chứng triệu chứng |
| **Hệ thống ngoài** | Database version/schema, service mock, network conditions, image digest | Giảm phụ thuộc vào trạng thái môi trường sống |

**Thông tin phải đo**, không suy đoán. Đường dẫn Java trong `JAVA_HOME` là cấu hình; không chắc lệnh `java` hoặc `javac` đang gọi đúng thư mục đó.

## 3. Thu thập phiên bản JDK và hệ điều hành từ terminal

Các lệnh ở phần này chỉ đọc thông tin, không đổi JDK đang cài. Chạy chúng trong **chính terminal** dùng tái hiện lỗi.

### 3.1. Windows PowerShell

```powershell
# Thời điểm có timezone offset.
Get-Date -Format o

# Runtime, compiler, trình tạo tài liệu.
java --version
javac -version
javadoc --version

# Thứ tự đường dẫn và executable thực tế trên PATH.
Get-Command java -All
Get-Command javac -All
where.exe java
where.exe javac

# JAVA_HOME có thể khác với executable được chọn.
$env:JAVA_HOME

# Thông tin hệ điều hành.
Get-CimInstance Win32_OperatingSystem |
    Select-Object Caption, Version, OSArchitecture
```

Nếu dùng cmd thay PowerShell, cú pháp gọi biến môi trường khác nhau. Nên ghi cả shell/phiên bản shell khi lỗi xảy ra ở script build hoặc cách trích dẫn tham số.

### 3.2. Linux

```bash
date -u '+%Y-%m-%dT%H:%M:%SZ'
java --version
javac -version
javadoc --version

command -v java
command -v javac
type -a java
type -a javac
readlink -f "$(command -v java)"     # Nếu môi trường hỗ trợ
uname -srm
cat /etc/os-release                   # Nếu có
printf 'JAVA_HOME=%s\n' "$JAVA_HOME"
```

`uname -m` trả kiến trúc kernel/máy; kiến trúc JVM đang chạy nên xác minh thêm qua `os.arch`.

### 3.3. macOS

```bash
date -u '+%Y-%m-%dT%H:%M:%SZ'
java --version
javac -version
javadoc --version
type -a java
type -a javac
/usr/libexec/java_home -V
sw_vers
uname -m
printf 'JAVA_HOME=%s\n' "$JAVA_HOME"
```

Trên macOS, `java_home -V` chỉ liệt kê JDK được hệ thống nhận diện, còn lệnh chạy thực tế có thể phụ thuộc `PATH` và Rosetta. Khi lỗi liên quan native code, ghi cả architecture của JVM, OS và binary native.

### 3.4. Chẩn đoán chính tiến trình đang chạy

`java --version` cho biết **JVM của lệnh vừa gọi**, không nhất thiết là JVM của ứng dụng chạy từ server/IDE. Khi có quyền truy cập ứng dụng đang chạy:

```bash
jcmd -l
# Thay 12345 bằng PID của Java process cần kiểm tra.
jcmd 12345 VM.version
jcmd 12345 VM.command_line
jcmd 12345 VM.flags
jcmd 12345 help
```

`jcmd` dùng cơ chế attach; cần đúng quyền và JVM hỗ trợ. Các diagnostic commands có thể khác theo vendor/phiên bản. `VM.system_properties` cũng hữu ích, nhưng không nên gửi output nguyên bản vì có thể chứa username, filesystem paths, service endpoints hoặc secrets. Đối với container, phải xác định đúng PID/namespace.

Tham khảo: [Oracle JDK 27 – Diagnostic Tools](https://docs.oracle.com/en/java/javase/27/troubleshoot/diagnostic-tools.html).

## 4. Ghi thông tin bên trong JVM bằng Java chuẩn

Một chương trình Java nhỏ giúp biết **runtime thực tế** và các cấu hình có thể ảnh hưởng hành vi. Tạo `EnvSnapshot.java`:

```java
import java.nio.charset.Charset;
import java.time.Instant;
import java.time.ZoneId;
import java.util.Locale;

public final class EnvSnapshot {
    private EnvSnapshot() {}

    public static void main(String[] args) {
        System.out.println("capturedAtUtc=" + Instant.now());
        print("java.version");
        print("java.runtime.version");
        print("java.vendor");
        print("java.vm.name");
        print("java.vm.version");
        print("os.name");
        print("os.version");
        print("os.arch");
        System.out.println("defaultLocale=" + Locale.getDefault().toLanguageTag());
        System.out.println("defaultZone=" + ZoneId.systemDefault());
        System.out.println("defaultCharset=" + Charset.defaultCharset());
        System.out.println("javaFeature=" + Runtime.version().feature());
    }

    private static void print(String key) {
        System.out.println(key + "=" + System.getProperty(key));
    }
}
```

Biên dịch và chạy với một `javac` hỗ trợ Java 23 (ví dụ JDK 23 hoặc JDK mới đang hỗ trợ target 23):

```bash
javac --release 23 -encoding UTF-8 EnvSnapshot.java
java EnvSnapshot
javap -verbose EnvSnapshot
```

Kết quả `Runtime.version()` và `java.runtime.version` dùng để kiểm tra bản JVM đang chạy; `java.vendor` phân biệt nhà phân phối. Với class thông thường biên dịch `--release 23`, `javap -verbose` cho **major 67, minor 0**. Nếu class sử dụng preview Java 23, minor có thể là `65535`; xem phần 7.

Chương trình chỉ in **trường cần chẩn đoán** và không tự động xuất toàn bộ biến môi trường. Nếu cần thêm `java.home`, classpath hay system properties khác, chọn lọc rồi làm sạch trước khi chia sẻ.

### Thử nghiệm có kiểm soát với locale và timezone

```bash
java -Duser.language=en -Duser.country=US -Duser.timezone=UTC EnvSnapshot
java -Duser.language=vi -Duser.country=VN -Duser.timezone=Asia/Ho_Chi_Minh EnvSnapshot
```

Cùng một class file nhưng `defaultLocale` và `defaultZone` khác nhau. Lỗi format số, thời gian, parse/serialize có thể chỉ xuất hiện trong một cấu hình.

Từ Java 18, JEP 400 quy định UTF-8 là charset mặc định trong cấu hình thông thường của Java. **Đổi locale không mặc nhiên đổi default charset**; encoding của file nguồn, input, thư viện và cấu hình JVM vẫn cần ghi riêng. Khi xử lý file hoặc network data nên khai báo rõ `StandardCharsets.UTF_8` nếu định dạng yêu cầu UTF-8. Nguồn: [JEP 400 – UTF-8 by Default](https://openjdk.org/jeps/400).

## 5. Ghi compiler, runtime và toolchains riêng biệt

Bốn thứ dễ bị nhầm là **JDK chạy terminal**, **JDK chạy Maven/Gradle**, **JDK compiler dùng**, và **JVM chạy unit/integration tests**. Với ứng dụng có plugin, IDE hoặc test fork, chúng có thể khác nhau.

### 5.1. Maven

Nếu repository có Maven Wrapper:

```bash
./mvnw --version
./mvnw dependency:tree
```

Windows dùng `.\mvnw.cmd --version` và `.\mvnw.cmd dependency:tree`; nếu không có Wrapper, dùng `mvn` và ghi exact version của Maven. Đầu ra `--version` cho JVM chạy **Maven**, nhưng một compiler plugin sử dụng toolchain có thể gọi JDK khác.

Với Maven Toolchains Plugin có khả năng phát hiện JDK:

```bash
./mvnw org.apache.maven.plugins:maven-toolchains-plugin:3.3.0:display-discovered-jdk-toolchains
```

Lệnh trên cho danh sách JDK phát hiện, **không chứng minh** task đang chọn JDK nào. Kết hợp cấu hình `pom.xml`/`toolchains.xml` và log build. Tham khảo [Maven JDK Toolchain Discovery](https://maven.apache.org/plugins/maven-toolchains-plugin/toolchains/jdk-discovery.html).

Ghi toàn bộ dependency **đã resolve**, plugin versions, Maven settings/repositories có liên quan, và version ranges/SNAPSHOT nếu tồn tại. Một `pom.xml` giống nhau chưa bảo đảm cùng artifact nếu nguồn dependency thay đổi.

### 5.2. Gradle

Nếu dùng Gradle Wrapper:

```bash
./gradlew --version
./gradlew -q javaToolchains
./gradlew dependencies --configuration runtimeClasspath
```

Windows dùng `.\gradlew.bat`. Configuration `runtimeClasspath` thường có ở project áp dụng Java plugin; nếu project khác loại, kiểm tra tên configuration hợp lệ. Lưu version Gradle Wrapper, Gradle JVM/daemon, JDK được chọn cho compile và test, các Gradle plugin và resolved dependencies. Nếu có dependency locking, ghi cả lockfiles đã dùng.

Ví dụ `build.gradle.kts`:

```kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(25)
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(21)
}
```

Cấu hình trên dùng **JDK 25 để biên dịch** nhưng khóa cú pháp/API/bytecode **Java 21** thông qua `--release 21`. JVM chạy Gradle và JVM chạy test vẫn phải kiểm tra riêng. Để chứng minh hỗ trợ Java 21, chạy test thật trên JDK 21. Kiểm tra Gradle Wrapper có hỗ trợ JDK toolchain/JVM đã chọn. Xem [Gradle Toolchains](https://docs.gradle.org/current/userguide/toolchains.html) và [Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html).

**Nguyên tắc:** ghi cấu hình **đang gặp lỗi** trước khi đổi công cụ. Nếu thử JDK khác, coi đó là một thí nghiệm đối chứng và ghi rõ hai command/output.

## 6. Ghi Git revision, dependencies, artifact và container

Từ thư mục Git của dự án:

```bash
git rev-parse HEAD
git status --short
git diff --stat
```

Commit hash đầy đủ xác nhận source đã commit. Nếu working tree còn modified/untracked, phải ghi nhận phần chưa commit: người khác checkout đúng commit **vẫn chưa có đủ điều kiện** tái hiện. Khi cần chia sẻ những thay đổi chưa commit, tạo một patch hoặc commit đã rà soát, không gửi secret/dữ liệu nội bộ.

Lưu checksum SHA-256 của artifact và dữ liệu đầu vào:

Windows PowerShell:

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath ".\build\libs\app.jar"
```

Linux:

```bash
sha256sum build/libs/app.jar
```

macOS:

```bash
shasum -a 256 build/libs/app.jar
```

Đường dẫn `build/libs/app.jar` chỉ minh họa kiểu output Gradle, phải thay bằng artifact thật (Maven thường ở `target/`). SHA-256 cho biết có cùng bytes; **không tự xác minh nguồn phát hành đáng tin cậy**.

Nếu chạy trong container, ngoài image tag hãy ghi **image digest**, base image, CPU/memory limits, mount volumes và những environment settings có liên quan; tag có thể chuyển sang image khác theo thời gian. Với CI, ghi job/run ID, runner OS/architecture, JDK distribution và tệp log/artifact đã lưu; CI URL có thể hết hạn lưu trữ.

## 7. Với Java 23, nhất thiết phải ghi trạng thái preview hay chuẩn

Một tính năng ra mắt quanh Java 23 có thể là **chuẩn** hoặc **preview** ở đúng release, rồi tiến hóa về sau:

| Khả năng | Java 23 | Tình trạng từ release sau | Ảnh hưởng đến tái hiện |
| --- | --- | --- | --- |
| **Markdown Javadoc Comments** (`///`, [JEP 467](https://openjdk.org/jeps/467)) | **Chuẩn** | Vẫn sử dụng trên JDK mới | Ghi version `javadoc` và encoding, không cần `--enable-preview` |
| **Stream Gatherers** ([JEP 485](https://openjdk.org/jeps/485)) | Second Preview (JEP 473) | **Chuẩn từ Java 24** | Dùng API chuẩn trên 24+, migrate và biên dịch lại code preview 23 |
| **Class-File API** ([JEP 484](https://openjdk.org/jeps/484)) | Second Preview (JEP 466) | **Chuẩn từ Java 24** | Đối chiếu signature/API mới và recompile |
| **Module Import Declarations** ([JEP 511](https://openjdk.org/jeps/511)) | Preview (JEP 476) | **Chuẩn từ Java 25** | Không giữ cấu hình preview 23 khi viết code 25+ |
| **Primitive Patterns** ([JEP 532](https://openjdk.org/jeps/532)) | Preview (JEP 455) | Vẫn preview ở Java 27 | Dùng đúng ngữ nghĩa và cờ của release đích |

### 7.1. Giới hạn bytecode preview

Trên JDK 23, với một testcase **thực sự sử dụng preview Java 23**:

```bash
# PreviewDemo.java là tên file giả định của testcase được cung cấp.
javac --enable-preview --release 23 PreviewDemo.java
java --enable-preview PreviewDemo
javap -verbose PreviewDemo
```

Compiler/runtime phải là **JDK 23 thực tế** khi tái hiện preview 23. Không phải mọi class biên dịch khi bật `--enable-preview` đều mang marker; kiểm tra file `.class` thực sự. Một class phụ thuộc preview Java 23 có thể là **`67.65535`** và không thể nạp bằng JVM Java 24/25/27 dù bật `--enable-preview` trên JVM mới. Phải cập nhật source theo tính năng hiện hành và biên dịch lại. Không sửa minor version thủ công để lách giới hạn.

Tham khảo [`javac` JDK 23](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javac.html) và [JVMS SE 23 `4.1](https://docs.oracle.com/javase/specs/jvms/se23/html/jvms-4.html).

### 7.2. Lỗi liên quan Javadoc Markdown

Nếu tài liệu sinh từ `///` hiển thị khác nhau:

- Ghi đúng `javadoc --version` và đường dẫn `javadoc` executable.
- Lưu file source, mã hóa của file và options như `-encoding`, `-docencoding`, `-charset`, `-Xdoclint` nếu có.
- Phân biệt standard doclet, custom doclet, IDE, plugin Maven/Gradle và JDK thực sự chạy tool.
- Xóa output tài liệu **trong thư mục tạm của testcase** trước khi tạo lại để tránh nhầm kết quả cũ; lưu HTML đã sinh cùng command.

JavaDoc Markdown **không phải preview ở Java 23**. Đây là cơ chế chuẩn còn áp dụng hiện nay; không nên thêm cờ preview không liên quan vào quá trình tạo tài liệu.

## 8. Một mẫu hồ sơ tái hiện để đưa vào issue

Ví dụ bên dưới là **template**, không mô tả một máy cụ thể. Điền giá trị đã quan sát; ghi `unknown` nếu chưa đo được, `not applicable` nếu không liên quan.

```yaml
case_id: JAVA-REPRO-001
captured_at_utc: "YYYY-MM-DDTHH:MM:SSZ"
symptom: "<one-sentence description>"

source:
  repo: "<repository URL or ID>"
  commit: "<full Git SHA>"
  working_tree: "clean | modified (sanitized patch ref)"

build:
  wrapper: "./gradlew | ./mvnw"
  tool_version: "<exact Maven/Gradle version>"
  compiler_jdk: "<vendor + full version + build>"
  compiler_release: 23
  compiler_flags: ["--release", "23"]
  plugins_and_dependencies: "<resolved report/lockfile ID>"

runtime:
  vendor: "<java.vendor>"
  runtime_version: "<java.runtime.version>"
  vm: "<java.vm.name + java.vm.version>"
  os: "<OS version>"
  arch: "<os.arch>"
  locale: "<Locale.getDefault()>"
  timezone: "<ZoneId.systemDefault()>"
  charset: "<Charset.defaultCharset()>"
  jvm_flags: ["<sanitized relevant flags>"]

reproduction:
  command: "<exact command without secrets>"
  input_fixture: "<filename or fixture ID>"
  input_sha256: "<hash>"
  expected: "<expected result>"
  actual: "<observed result>"
  exit_code: "<integer>"
  occurrence: "5/5 runs"
  log: "<sanitized log artifact ID>"
  produced_artifact_sha256: "<hash if available>"

external:
  database: "<version and fixture/schema ref, no secrets>"
  service_mock: "<mock version if relevant>"
  container_digest: "<image digest if relevant>"
```

Một issue nhỏ có thể rút gọn về **commit + JDK + command + input + expected/actual + stack trace**. Với lỗi ngẫu nhiên hoặc CI-specific, bảng đầy đủ giúp giảm các lượt hỏi lại.

## 9. Ca thực hành: cùng source, khác locale mặc định

Tạo `LocaleCase.java`:

```java
import java.text.NumberFormat;

public class LocaleCase {
    public static void main(String[] args) {
        System.out.println(NumberFormat.getNumberInstance().format(1234.5));
    }
}
```

Chạy hai môi trường từ cùng một compiler/runtime:

```bash
javac --release 23 -encoding UTF-8 LocaleCase.java
java -Duser.language=en -Duser.country=US LocaleCase
java -Duser.language=vi -Duser.country=VN LocaleCase
```

**Quan sát:** cùng input `1234.5` nhưng dấu phân tách và nhóm số có thể khác theo locale và dữ liệu CLDR của JDK. **Ghi đúng output thật** thay vì gán một chuỗi dự đoán cho mọi JDK.

Ví dụ báo lỗi:

- **Expected:** hệ thống trả định dạng phù hợp yêu cầu nghiệp vụ (cần ghi cụ thể khi có hợp đồng).
- **Actual:** ghi hai chuỗi output từ hai lần chạy.
- **Environment:** Git commit, JDK vendor/full version, locale, JVM options và command chính xác.
- **Khoanh vùng:** nếu test chỉ fail tại môi trường `vi-VN`, kiểm tra code có vô tình phụ thuộc `Locale.getDefault()`; nếu cần format cố định, truyền `Locale` rõ ràng cho `NumberFormat`.

Đây là bài tập đo/so sánh **một biến**, không phải khẳng định runtime Java nào có lỗi.

## 10. Với lỗi khó tái hiện: thu thập thêm điều kiện

| Loại lỗi | Nên ghi thêm | Phép kiểm chứng |
| --- | --- | --- |
| **Flaky test / race condition** | Random seed, test order, concurrency/parallelism, tỷ lệ fail và thời gian | Chạy lặp cùng seed, đổi từng yếu tố |
| **Virtual threads** | JDK build, số tasks, blocking I/O, thread dump/JFR đã lọc | Kiểm tra chênh lệch JDK, đặc biệt xử lý `synchronized` thay đổi từ JDK 24 ([JEP 491](https://openjdk.org/jeps/491)) |
| **GC/OutOfMemoryError** | Heap flags, GC, CPU/RAM limits của container, memory metrics | Chạy với cùng resource limits |
| **JNI/native** | OS, architecture, libc, native library version/checksum, file permissions | So sánh cùng architecture/image |
| **File/encoding/timezone** | File bytes/encoding, filesystem, default locale/timezone | Chạy với input và zone xác định |
| **Database/API bên ngoài** | DB version/schema, fixtures, mock response, timeout/latency | Dùng dữ liệu/response mock cố định |

Có thể dùng `jcmd 12345 Thread.print` hoặc Java Flight Recorder khi cần quan sát tác vụ đang chạy. Chỉ thu thập trên tiến trình có quyền truy cập và theo quy tắc bảo vệ dữ liệu: heap dumps, JFR recordings và system properties có thể chứa dữ liệu nhạy cảm. Ghi lại **chi phí/ảnh hưởng của instrumentation** vì logging có thể làm thay đổi timing của race condition.

### Điều tra hai máy theo trình tự

1. Lưu **lệnh, log, timestamp, expected/actual** của mỗi bên trước khi thay cấu hình.
2. Đồng bộ commit, working tree và resolved dependencies; so sánh SHA-256 artifact/fixtures.
3. Xác nhận phiên bản compiler và **JVM test/runtime thực sự**, không chỉ `java` trong terminal.
4. Thử thay **một yếu tố mỗi lần** (JDK, flags, locale, input, OS/container, concurrency), ghi mỗi lần pass/fail.
5. Với lỗi ngẫu nhiên, ghi tần suất (ví dụ `3/20`) thay vì kết luận một lần pass là đã sửa.
6. Khi đã xác định điều kiện gây lỗi, bổ sung regression test trên CI với môi trường tương ứng.

## 11. Lỗi phổ biến khi ghi hồ sơ

| Triệu chứng | Nguyên nhân hay bị bỏ sót | Hành động |
| --- | --- | --- |
| Terminal báo JDK 25 nhưng test báo lỗi JDK khác | Gradle daemon, Maven toolchain hoặc IDE chạy bằng JVM khác | Ghi JVM của từng process/task |
| `JAVA_HOME` là 23 nhưng `java --version` không phải 23 | `PATH` hoặc symlink ưu tiên JDK khác | Xác định executable thực với `where.exe`/`type -a` |
| `--release 23` mà ứng dụng không chạy trên Java 23 | Dependency có major classfile mới hơn hoặc native/API mismatch | Quét phụ thuộc và chạy integration test bằng JVM 23 thực tế |
| Bytecode preview 23 chạy thất bại trên JVM mới | Class `67.65535` cần JVM đúng release và preview flag | Cập nhật source, recompile trên release đích |
| Pass local, fail CI ở ngày/số | Locale, timezone, CLDR hoặc config runtime khác | Ghi locale/timezone đã đo và chỉ rõ format contract |
| Javadoc HTML khác giữa hai máy | Tool version, doclet, encoding hoặc output cũ | Ghi command, Javadoc JDK và tạo mới output testcase |
| Cùng commit nhưng artifact SHA-256 khác | Timestamps, plugins, metadata, dependency drift | Khóa inputs và cấu hình deterministic khi cần build từng byte |
| Lỗi không còn tái hiện sau vài ngày | Fixtures bị sửa, image tag trôi hoặc SNAPSHOT đổi | Lưu input hashes, image digest, resolved deps |
| Logs chia sẻ lộ thông tin | Dump thẳng env, `jcmd VM.command_line` hay properties | Rà soát, redaction và giới hạn quyền đọc |

## 12. Checklist hoàn thành bài học

- [ ] Tôi đã ghi full Git commit, working tree và testcase hoặc fixture có thể truy cập.
- [ ] Tôi biết **JDK compiler, JVM runtime, JVM build tool và JVM test** thật sự được dùng.
- [ ] Tôi lưu exact command, cờ `--release`/preview nếu có, JVM flags, input và exit code.
- [ ] Tôi lưu Maven/Gradle Wrapper, dependencies resolved và checksum artifact khi cần.
- [ ] Tôi biết OS/architecture, locale, timezone, charset và resource limits ảnh hưởng đến lỗi.
- [ ] Tôi ghi expected, actual, timestamp, log/stack trace và tần suất lỗi.
- [ ] Tôi đã thử ít nhất một môi trường đối chứng, chỉ thay từng điều kiện có mục đích.
- [ ] Tôi đã lọc secrets, dữ liệu người dùng và đường dẫn nhạy cảm khỏi bản chia sẻ.
- [ ] Nếu từng dùng **preview Java 23**, tôi hiểu giới hạn classfile `67.65535` và cần recompile khi nâng JDK.
- [ ] Tôi biết phân biệt **tái hiện lỗi** với **reproducible build từng byte**.

## Nguồn tham khảo chính thức

- [Oracle JDK 23 – The javac Command](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javac.html): `--release`, `--enable-preview`, encoding và compiler options.
- [Oracle JDK 27 – The java Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): JVM options, system settings và preview.
- [Oracle JDK 27 – Diagnostic Tools](https://docs.oracle.com/en/java/javase/27/troubleshoot/diagnostic-tools.html): `jcmd`, JFR, JVM flags và diagnostics.
- [JVMS SE 23 `4.1](https://docs.oracle.com/javase/specs/jvms/se23/html/jvms-4.html): class file major/minor và giới hạn preview.
- [JEP 400 – UTF-8 by Default](https://openjdk.org/jeps/400): charset mặc định của Java hiện đại.
- [JEP 467 – Markdown Documentation Comments](https://openjdk.org/jeps/467): Javadoc Markdown đã chuẩn hóa từ Java 23.
- [JEP 484 – Class-File API](https://openjdk.org/jeps/484) và [JEP 485 – Stream Gatherers](https://openjdk.org/jeps/485): API chuẩn hóa tại Java 24.
- [JEP 491 – Virtual Threads without Pinning](https://openjdk.org/jeps/491): thay đổi runtime từ Java 24 cần lưu khi đối chiếu hiệu năng/concurrency.
- [Gradle – Toolchains for JVM Projects](https://docs.gradle.org/current/userguide/toolchains.html) và [Gradle Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html).
- [Maven Toolchains Plugin – JDK Discovery](https://maven.apache.org/plugins/maven-toolchains-plugin/toolchains/jdk-discovery.html).
- [Eclipse Adoptium – Temurin Support](https://adoptium.net/support/): chính sách hỗ trợ theo phiên bản.

**Kết quả cần đạt:** người học có thể gửi một hồ sơ môi trường **đủ để người khác tự tái hiện lỗi Java**, xác minh chính xác JDK/compiler/toolchain và input, bảo vệ bí mật trong log, đối chiếu có kiểm soát giữa nhiều môi trường, đồng thời áp dụng cách làm trên JDK hiện đại và các dòng LTS còn hỗ trợ.
