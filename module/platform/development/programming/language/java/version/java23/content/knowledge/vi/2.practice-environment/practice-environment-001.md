# Kiểm tra JDK của terminal, IDE, công cụ build và kiểm thử

## 1. Mục tiêu và phạm vi bài thực hành

Trong chương **Môi trường thực hành** của module `JAVA_VERSION_JAVA23`, bài này giúp bạn chứng minh **JDK nào đang thực sự biên dịch, tạo tài liệu và chạy ứng dụng hoặc bài kiểm thử**, thay vì chỉ nhìn vào một giá trị `JAVA_HOME`. Điều này đặc biệt quan trọng khi thử các cải tiến được giới thiệu quanh Java 23 như **Javadoc Markdown (JEP 467)**, thay đổi mặc định **annotation processing**, công cụ và các tính năng preview đang tiến hóa.

Hoàn thành bài học, bạn cần có khả năng:

1. Đọc và đối chiếu **`java`, `javac`, `javadoc`, `jar`, `javap`, `jshell`** từ terminal; tìm đúng binary qua `PATH` và `JAVA_HOME`.
2. Phân biệt **JDK chạy chính IDE**, **Project/Module SDK**, **Run/Debug JRE**, **Gradle JVM**, **Maven runner/toolchain** và **test JVM**.
3. Dùng một **chương trình Java không có dependency** để ghi lại phiên bản, vendor, đường dẫn runtime và JVM process; phát hiện mismatch sớm bằng điều kiện assert.
4. Biên dịch với **`--release 23`**, đọc **class-file major 67** và kiểm tra Markdown Javadoc với cú pháp `///` đã có từ JDK 23.
5. Biết khi nào một build dùng compiler JDK khác với JVM đang chạy Maven/Gradle; cấu hình Gradle Java Toolchains và Maven Toolchains đúng cách.
6. Chứng minh **test được chạy trên đúng JDK**, không chỉ test source đã compile; lập bảng kiểm chứng cho CI/CD và runtime triển khai.
7. Tránh nhầm API chuẩn với preview/incubator, phát hiện annotation processor chưa chạy và xây phương án nâng lên JDK còn được bảo trì.

> **Tình trạng tại tháng 11/2026:** **JDK 23 là bản non-LTS và đã qua vòng cập nhật công khai thông thường**. Dùng nó để học các thay đổi từ Java 23 trong môi trường không xử lý secrets/production traffic; trong công việc thực tế, chọn **JDK còn được vendor hỗ trợ** (ví dụ Java 25 LTS) và lặp lại toàn bộ phép kiểm tra. **JEP 467 — Markdown Documentation Comments** đã được phát hành từ **Java 23** và vẫn áp dụng trên JDK mới, **không cần `--enable-preview`**. Trái lại, **Class-File API trên Java 23 là second preview (JEP 466)** nhưng được chuẩn hóa từ Java 24 (JEP 484): chỉ việc đổi JDK có thể làm khác compiler flags/API. Ghi rõ feature release khi đánh giá tính ổn định.

**Phạm vi kiến thức:** đây là hướng dẫn kiểm tra và xây quy trình có thể lặp lại, **không** hướng dẫn tiếp tục duy trì runtime hết vòng cập nhật để vận hành production. Các đường dẫn Windows/macOS/Linux trong ví dụ mang tính minh họa; tự thay bằng JDK folder và wrapper thực tế, không copy mù tên user/path.

## 2. Sáu lớp JDK thường bị nhầm

```text
                        MÁY DEVELOPER / CI
  +----------------------------------------------------------+
  | Hệ điều hành, CPU, PATH, JAVA_HOME                         |
  |   |                                                      |
  |   +--> Terminal `java`, `javac`, `javadoc`                 |
  |   |          |                                           |
  |   |          +--> Ứng dụng khởi động trực tiếp từ shell    |
  |   |                                                      |
  |   +--> IDE bootstrap runtime (IDE/JBR/JDT process)        |
  |              |                                           |
  |              +--> Project SDK / language level           |
  |              +--> Run/Debug JVM                          |
  |              +--> IDE JUnit/Test JVM                     |
  |              |                                           |
  |              +--> Maven hoặc Gradle (build JVM)          |
  |                        |                                 |
  |                        +--> Compiler JDK / toolchain      |
  |                        +--> Test JDK / test runner        |
  +----------------------------------------------------------+
                         |
                         v
         Runtime đóng gói / container / service production
         có thể là MỘT JDK KHÁC và module graph khác
```

| Lớp | Có tác dụng gì? | Cách quan sát tốt nhất |
|---|---|---|
| **Terminal launcher** | Quyết định lệnh `java`, `javac` mà shell tìm thấy | `command -v`, `Get-Command`, `where.exe`, `java -version`, `javac -version` |
| **IDE bootstrap JDK** | Chạy bản thân IDE hoặc language server | IDE About / runtime details; **không** suy đó là Project SDK |
| **Project/Module SDK** | IDE hỗ trợ code completion, syntax, compiler configuration | Project Structure / Java Build Path / Java Runtime UI |
| **Build JVM** | Chạy Maven Core hoặc Gradle daemon, plugins | `mvn -version`, `./gradlew --version` |
| **Compiler toolchain** | Chạy `javac`, chọn language/API/class-file target | Toolchain config + compiler logs + `javap -verbose` |
| **Run/Test JVM** | Thực thi app và JUnit/test runner/Gradle Test/Surefire fork | **In `System.getProperty("java.home")` bên trong chính process ấy** |
| **Production/runtime image** | Chạy artifact đóng gói, có thể qua `jlink`, container hoặc service | Command line của process + probe và runtime metadata |

Một build có thể **Maven chạy JDK 25, compiler dùng JDK 23, tests chạy JDK 21**. Điều đó không luôn là lỗi: ví dụ dự án cố tình cross-compile/test; **lỗi là khi nhóm không biết hoặc chưa kiểm chứng cấu hình ấy**. Không suy `mvn -v` sẽ xác định cả JDK của `javac` khi có toolchains.

### 2.1. Các tên phiên bản cần ghi rõ

| Thông tin | Ví dụ | Ý nghĩa |
|---|---|---|
| `java.version` | `23.0.x` | Java feature/update version của JVM |
| `java.vendor` | Oracle, Eclipse Adoptium, Azul, ... | Vendor; support/crypto/runtime packaging phụ thuộc vendor |
| `java.home` | Đường dẫn JDK hoặc custom runtime | Thư mục runtime **thực sự** của process |
| `java.vm.name` | OpenJDK 64-Bit Server VM | VM implementation, không phải Java language level |
| `Runtime.version().feature()` | `23` | Feature release đang chạy |
| `java.class.version` | `67.0` trên Java 23 | Class-file format tối đa thông thường được VM nhận biết |
| `JAVA_HOME` | Đường dẫn trong environment | Chỉ là **biến môi trường**, không chứng minh lệnh Java lấy ở đó |
| `--release 23` | Compiler option | Giới hạn source/API/class-file target, **không chọn JDK để chạy compiler** |

**Đặc biệt:** `java.class.version` biểu diễn phiên bản class format, còn `java.version` là release JVM. `java.class.version=67.0` trên Java 23 **không phải** `java.version=67`.

## 3. Kiểm tra terminal theo hệ điều hành

### 3.1. Linux / macOS — lệnh chạy tại shell

```bash
# Kiểm tra các executable tìm thấy đầu tiên trên PATH:
command -v java
command -v javac
command -v javadoc
command -v jar
command -v javap
command -v jshell

# Kiểm tra phiên bản; chú ý java và javac có thể khác:
java --version
javac --version
javadoc --version
jar --version
javap -version

# JVM properties của launcher đang thực sự chạy:
java -XshowSettings:properties -version

# JAVA_HOME chỉ để đối chiếu, không phải kết luận:
printf 'JAVA_HOME=%s\n' "${JAVA_HOME:-<not set>}"
```

Trên Linux, kiểm tra symlink sau khi tìm launcher:

```bash
readlink -f "$(command -v java)"
readlink -f "$(command -v javac)"
```

`readlink -f` thường có trên Linux (GNU coreutils), **không phải option có sẵn trong mọi macOS**. Trên macOS dùng thêm:

```bash
/usr/libexec/java_home -V
type -a java
type -a javac
```

`java_home -V` cho danh sách JDK mà macOS phát hiện; nó **không đảm bảo** service/IDE/Gradle đang dùng một JDK trong danh sách ấy. Khi cần xác định chính xác runtime, dùng **absolute path**:

```bash
"$JAVA_HOME/bin/java" --version
"$JAVA_HOME/bin/javac" --version
```

Chỉ dùng lệnh trên khi `JAVA_HOME` **đã được đặt**, chứa đầy đủ JDK và có `bin/java`/`bin/javac`. Nếu shell còn hash đường dẫn executable cũ, shell lookup/cache có thể thay đổi sau khi bạn sửa `PATH`; mở terminal mới hoặc dùng khả năng refresh command cache của shell, rồi kiểm tra lại.

### 3.2. Windows PowerShell

```powershell
$env:JAVA_HOME
Get-Command java -All | Select-Object Name, Source
Get-Command javac -All | Select-Object Name, Source
where.exe java
where.exe javac

java --version
javac --version
javadoc --version
java -XshowSettings:properties -version
```

**`where.exe`, không chỉ `where`:** `where` trong PowerShell có thể là alias của `Where-Object`, trong khi `where.exe` tìm đường dẫn từ PATH.

Đối chiếu Java ở `JAVA_HOME`:

```powershell
& "$env:JAVA_HOME\bin\java.exe" --version
& "$env:JAVA_HOME\bin\javac.exe" --version
```

Nếu `$env:JAVA_HOME` rỗng, đây chỉ là **dấu hiệu chưa cấu hình biến**, không đồng nghĩa Java chưa được cài. Nếu launcher mặc định trên PATH là JDK 21 còn `JAVA_HOME` trỏ JDK 23, hai lệnh sẽ cho kết quả khác: cần sửa PATH priority, IDE/build config hoặc chọn absolute path, rồi chạy lại probe.

### 3.3. Trước khi sửa cấu hình, ghi baseline

Một bản ghi tối thiểu có thể là:

```text
OS/CPU:                         <OS + arch>
Terminal java binary:           <absolute path>
Terminal javac binary:          <absolute path>
java --version:                 <vendor, full build>
javac --version:                <version>
JAVA_HOME:                      <path or unset>
JVM java.home:                  <path>
java.class.version:             <67.0 on Java 23>
Target version của ứng dụng:    <23 or another release>
IDE project SDK / Run JRE:      <paths>
Build tool JVM / toolchain:     <paths>
Test JVM / test reports:        <paths>
```

**Không cần in nguyên tất cả environment variables** (có thể chứa tokens/secrets). Chỉ thu dữ liệu JDK và những thuộc tính phục vụ chẩn đoán; tránh đưa dữ liệu riêng tư của máy vào ticket công khai.

## 4. Chương trình `JdkFingerprint`: bằng chứng từ chính JVM đang chạy

Tạo file **`JdkFingerprint.java`** trong thư mục lab cá nhân:

```java
import java.lang.management.ManagementFactory;
import java.util.Optional;

public final class JdkFingerprint {

    private static void show(String key) {
        System.out.printf("%-23s = %s%n", key,
                System.getProperty(key, "<not available>"));
    }

    public static void main(String[] args) {
        System.out.println("=== JVM process fingerprint ===");
        System.out.println("Feature release: "
                + Runtime.version().feature());

        show("java.version");
        show("java.runtime.version");
        show("java.vendor");
        show("java.home");
        show("java.vm.name");
        show("java.vm.version");
        show("java.class.version");
        show("os.name");
        show("os.arch");
        show("file.encoding");

        System.out.println("JAVA_HOME env: "
                + Optional.ofNullable(System.getenv("JAVA_HOME"))
                        .orElse("<unset>"));
        System.out.println("Command: "
                + ProcessHandle.current().info().command()
                        .orElse("<not exposed>"));
        System.out.println("JVM process ID: "
                + ManagementFactory.getRuntimeMXBean().getPid());

        String expected = System.getProperty("expected.java.feature");
        if (expected != null) {
            int required = Integer.parseInt(expected);
            int actual = Runtime.version().feature();
            if (actual != required) {
                throw new IllegalStateException(
                        "Wrong runtime JDK feature: expected "
                                + required + ", got " + actual);
            }
            System.out.println("Feature check: PASS (" + actual + ")");
        }
    }
}
```

**Chỉ sử dụng Java SE API**; không dùng preview, incubator hoặc thư viện ngoài. Các giá trị `ProcessHandle.info().command()` có thể bị ẩn theo policy/OS; đừng coi chuỗi `<not exposed>` là lỗi. Khi không muốn log PID, lược bỏ dòng PID; mục đích bài lab là nhận diện JVM, **không thu dữ liệu nhạy cảm**.

### 4.1. Biên dịch/chạy từ terminal trên JDK 23

```bash
javac --release 23 -d out JdkFingerprint.java
java -cp out -Dexpected.java.feature=23 JdkFingerprint
```

**Kỳ vọng:** output có feature `23`, `java.class.version=67.0` và `Feature check: PASS (23)` nếu process thực sự là JDK23.

Lưu ý thứ tự tùy chọn: `-Dexpected.java.feature=23` là **Java launcher option**, đặt **trước tên class**. Nếu bạn chạy:

```bash
java -cp out -Dexpected.java.feature=25 JdkFingerprint
```

trên JVM23, chương trình cố ý ném `IllegalStateException`; đây là cách phát hiện **test/runtime khác target**.

Trên JDK được hỗ trợ mới hơn, chọn expected version đúng với runtime, ví dụ Java25:

```bash
java -cp out -Dexpected.java.feature=25 JdkFingerprint
```

Một class-file Java23 bình thường (major 67, không preview) có thể chạy trên JVM mới hơn tương thích, **nhưng đó không phải bằng chứng mọi API hoặc dependency/agent của ứng dụng đều tương thích**.

### 4.2. Không nhầm source launcher với compiler riêng

Khi chạy:

```bash
java JdkFingerprint.java
```

Java source-file launcher sẽ **biên dịch và chạy bằng JDK của chính lệnh `java`** theo mode hỗ trợ của JDK đó; không nhất thiết dùng `javac` mà terminal tìm thấy trên PATH. Vì thế để xác nhận JDK của **từng công cụ** vẫn phải đọc `java --version` và `javac --version`, rồi kiểm class-file đích nếu build dự án.

## 5. Xác nhận class-file Java 23 và Javadoc Markdown

### 5.1. Class-file version 67 là phép kiểm tra compiler output

Sau khi biên dịch `JdkFingerprint`:

```bash
javap -verbose -classpath out JdkFingerprint
```

Tìm đầu output:

```text
minor version: 0
major version: 67
```

- Java 21 → major **65**.
- Java 22 → major **66**.
- **Java 23 → major 67**.
- Java 24 → major **68**.
- Java 25 → major **69**.
- Java 27 → major **71**.

**Nếu compiler đang chạy JDK25 nhưng dùng `--release 23`**, output chuẩn vẫn phải là class-file **67**, và compiler cũng hạn chế các APIs của Java SE release 23. Đây là phép xác minh **class target**, không phải bằng chứng compiler process thực chạy JDK23.

Đối với một class file thật sự dùng **Java 23 preview features**, class header có thể là **major 67/minor 65535**; nó chỉ chạy trên JVM23 với `--enable-preview`. Bật preview của Java25 không làm JVM25 nhận class 67.65535. **Không cần bật preview để dùng cú pháp Javadoc Markdown `///`**.

Trên PowerShell có thể lọc:

```powershell
javap -verbose -classpath out JdkFingerprint |
    Select-String 'minor version|major version'
```

Cẩn thận với **multi-release JAR**: một JAR có thể chứa các class variants trong `META-INF/versions/<release>/`. Không chỉ nhìn một file trong archive rồi kết luận toàn bộ sản phẩm có cùng class target. Với fat/nested JAR, cần kiểm tra các JAR con và runtime thực.

### 5.2. Bài lab Javadoc Markdown — tính năng chuẩn từ JDK 23

**JEP 467** cho phép sử dụng **những dòng `///` liền nhau** để viết Javadoc Markdown. Tạo **`MarkdownDoc23.java`**:

```java
/// # API kiểm tra JDK
///
/// Lớp ví dụ dùng **Markdown documentation comments**
/// từ **JDK 23**, không cần `--enable-preview`.
///
/// - Chạy `java --version` để kiểm tra launcher.
/// - So sánh `java.home` trong chính process ứng dụng.
public final class MarkdownDoc23 {

    /// Trả về số feature release của JVM hiện tại.
    ///
    /// @return ví dụ `23` khi chạy trên JDK 23
    public static int feature() {
        return Runtime.version().feature();
    }
}
```

Dùng **chính công cụ `javadoc` từ JDK23+**:

```bash
javadoc -d docs -encoding UTF-8 -docencoding UTF-8 \
    MarkdownDoc23.java
```

Trên Windows PowerShell, viết trong **một dòng** thay vì dùng dấu `\` nối dòng:

```powershell
javadoc -d docs -encoding UTF-8 -docencoding UTF-8 MarkdownDoc23.java
```

Kiểm `docs/index.html` và trang cho class `MarkdownDoc23`. Heading, emphasis và list phải được render hợp lý. Nếu dùng `javadoc` quá cũ, `///` chưa được hiểu như Markdown documentation comments; **chỉ có `java` và `javac` mới không đảm bảo `javadoc` cũng cùng bản**.

**Lưu ý:** đây là tính năng **được phát hành ở Java23 và còn dùng trên JDK hiện đại**, khác những API còn preview ở Java23 như Class-File API JEP466 (final từ Java24 JEP484). Chọn toolchain theo chức năng bạn muốn thực hiện, không chỉ theo “máy có Java23”.

## 6. Trong IDE: ít nhất bốn nơi có thể chọn JDK khác nhau

### 6.1. IntelliJ IDEA

Một IDE thường có **runtime riêng để chạy IDE** (ví dụ **JetBrains Runtime**). Đừng suy từ Help → About rằng Project SDK hoặc JVM của ứng dụng giống runtime này.

| Vị trí trong IntelliJ IDEA (tên menu có thể thay đổi) | Ý nghĩa | Kiểm tra |
|---|---|---|
| **Help → About / Runtime** | JVM chạy IDE UI | Không đồng nhất với Java của project |
| **File → Project Structure → SDKs / Project SDK** | JDK được đăng ký/chọn cho dự án | Phiên bản và absolute path của SDK |
| **Project Structure → Modules / Language level** | SDK/language level của module | Có thể khác Project SDK và `--release` build tool |
| **Run → Edit Configurations → JRE** | JVM chạy một Java Application / Run configuration | Chạy `JdkFingerprint` từ Run và xem `java.home` |
| **Run/Debug Configuration cho test** | JVM mà IntelliJ runner dùng cho JUnit | Chạy JUnit test trong IDE và xem output |
| **Settings → Build Tools → Gradle → Gradle JVM** | JVM chạy **Gradle daemon** | So với `./gradlew --version` trong IDE/terminal |
| **Build and run using / Run tests using** | Chọn IDE runner hay Gradle | Hai cách có thể có JDK/test behavior khác nhau |
| **Settings → Build Tools → Maven → Runner JRE** | JVM chạy Maven khi bấm Maven goals | So Maven console; toolchains vẫn có thể chọn compiler/test JDK riêng |

**Thực hành bắt buộc:** chạy `JdkFingerprint` bằng nút **Run** trong IDE, bằng **Debug**, và từ terminal tích hợp. Ghi `java.home`, `java.vendor`, `java.version` cho từng đường. Nếu khác nhau, **đó là kết quả của những cấu hình riêng**, không phải bug JDK.

Khi chạy project Gradle/Maven, ưu tiên cấu hình JDK trong **build scripts và toolchains** để IDE/CI đồng bộ. Một Run Configuration override JRE chỉ thay đường chạy ấy; **không tự đổi compiler của toàn bộ dự án**.

### 6.2. Eclipse IDE

Các nơi cần soát khi dùng Eclipse và JDT:

1. **Window → Preferences → Java → Installed JREs**: JDK/JRE được đăng ký, default của workspace.
2. **Java → Installed JREs → Execution Environments**: mapping EE như JavaSE-23 đến JDK có thể đáp ứng; không lấy “compatible” làm cam kết 100% cho feature/API mới.
3. **Project → Properties → Java Build Path → Libraries**: JRE System Library của **project**.
4. **Project → Properties → Java Compiler**: compiler compliance/source level; đây **không tự xác định Run JVM**.
5. **Run → Run Configurations → JRE** và **JUnit Run Configuration → JRE**: phiên bản chạy ứng dụng và test.
6. Nếu dự án dùng **m2e** hoặc **Buildship**, kiểm tra Java toolchain/JVM của Maven/Gradle **ngoài** cấu hình Eclipse Java Build Path.

Chạy cả Java Application và JUnit test in fingerprint. Nếu Eclipse compiler ECJ có hỗ trợ mức ngôn ngữ khác với `javac` đã cài, cần đánh giá version JDT/IDE và full build, không thay `compliance=23` để che lỗi của compiler/plugin.

### 6.3. Visual Studio Code với Java extensions

Với **VS Code Java** (ví dụ extension Language Support for Java by Red Hat):

- Mở **Command Palette → Java: Configure Java Runtime** để thấy Java runtime của workspace/project.
- `java.configuration.runtimes` có thể khai báo **nhiều Java execution environments** cho project targets, không đồng nhất với terminal PATH.
- `java.jdt.ls.java.home` là JDK khởi động **Java Language Server**, **không mặc nhiên là JDK chạy ứng dụng**. Setting `java.home` cũ đã deprecated ở extension Red Hat Java; không gợi ý dùng nó cho cấu hình mới.
- Java Test Runner / Run Configuration và Maven/Gradle extensions còn có **runtime settings riêng**; chạy probe/test ngay trong VS Code để xem kết quả.
- Terminal tích hợp có thể thừa hưởng environment từ lúc VS Code khởi động. Sau khi thay `JAVA_HOME`/PATH, mở lại terminal hoặc restart đúng thành phần để loại cache/cấu hình cũ.

**Không hardcode phiên bản JDK tối thiểu cho language server** từ một hướng dẫn cũ: yêu cầu extension có thể thay đổi trong bản cập nhật. Cần kiểm compatibility của extension hiện tại và **không lấy tooling JDK làm mặc định cho app target**.

### 6.4. Ma trận IDE phải ghi được

| Thao tác | IDE cấu hình ở đâu? | Bằng chứng |
|---|---|---|
| IDE UI / language server | IDE About / language-server settings | Version/runtime được IDE report |
| Editor/Project SDK | Project SDK/Module SDK/Execution Environment | Absolute JDK path |
| Java Run | Run/Debug config JRE | `JdkFingerprint` in `java.home` |
| Javadoc | IDE Javadoc config hoặc task build | Tool JDK đang chạy; HTML từ `///` |
| Build | Gradle JVM/Maven Runner, toolchains | Build logs + compiler class header |
| Unit tests | IDE/Gradle/Maven test runner JDK | Assertion/print bên trong test JVM |

**Bài kiểm tra cần dựa vào JVM của process**, không chỉ ảnh chụp màn hình Settings.

## 7. Maven: JVM chạy Maven khác toolchain compiler/test

### 7.1. Kiểm tra Maven đang được khởi động bằng JDK nào

```bash
mvn -version
mvn help:effective-pom
```

`mvn -version` thường hiển thị Java version và Java home của **Maven process**. Dòng này **không chứng minh** `maven-compiler-plugin`, `maven-surefire-plugin` hoặc `maven-javadoc-plugin` đang dùng đúng JDK đó nếu Maven Toolchains được cấu hình.

Từ Maven Toolchains Plugin 3.2.0+, có thể tự khám phá JDK đã cài; ví dụ dùng bản plugin có tài liệu công khai:

```bash
mvn org.apache.maven.plugins:maven-toolchains-plugin:3.3.0:display-discovered-jdk-toolchains
```

Kết quả này là **danh sách candidates**, không phải xác nhận toolchain đã được chọn cho build/test. Chỉ lựa chọn thực tế thông qua toolchain config và logs của compiler/Surefire mới là bằng chứng.

### 7.2. Cấu hình `toolchains.xml` và Maven Compiler/Surefire

Ví dụ file **`~/.m2/toolchains.xml`**, thay đường dẫn `/path/to/jdk-23` bằng JDK23 thật của môi trường **lab**:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<toolchains>
    <toolchain>
        <type>jdk</type>
        <provides>
            <version>23</version>
        </provides>
        <configuration>
            <jdkHome>/path/to/jdk-23</jdkHome>
        </configuration>
    </toolchain>
</toolchains>
```

Đây là **file do người thực hành tự chuẩn bị** ở máy cá nhân, không phải thay thế cấu hình JDK chung của dự án. Toolchain version có thể do công cụ tự khám phá ghi dưới dạng `23.0.x`; khi khớp requirements, một **version range** như `[23,24)` thường phù hợp hơn so khớp token `"23"` tuyệt đối.

Ví dụ các **đoạn cấu hình trong `pom.xml`** (không phải POM hoàn chỉnh):

```xml
<properties>
    <maven.compiler.release>23</maven.compiler.release>
</properties>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.16.0</version>
            <configuration>
                <release>23</release>
                <jdkToolchain>
                    <version>[23,24)</version>
                </jdkToolchain>
            </configuration>
        </plugin>

        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <version>3.6.1</version>
            <configuration>
                <forkCount>1</forkCount>
                <jdkToolchain>
                    <version>[23,24)</version>
                </jdkToolchain>
                <systemPropertyVariables>
                    <expected.java.feature>23</expected.java.feature>
                </systemPropertyVariables>
            </configuration>
        </plugin>
    </plugins>
</build>
```

**Cách hiểu:**

- `<release>23</release>` đặt ngôn ngữ/API/bytecode target 23, **không tự chọn compiler executable**.
- Compiler `jdkToolchain` chọn JDK 23 phù hợp requirements, dù Maven CLI đang chạy trên JVM khác.
- Surefire `jdkToolchain` cho test JVM riêng, với `forkCount=1` để minh họa forked tests; `expected.java.feature` giúp assertion trong bài test phát hiện chạy nhầm.
- Phiên bản Maven plugins trên đây được công bố và có thể hoạt động tại thời điểm bài viết; trong dự án hãy **dùng version được tổ chức kiểm chứng và cập nhật bảo mật**, không pin vô thời hạn.
- Thư viện test JUnit Jupiter phải được cấu hình thêm qua dependencies/BOM; Surefire plugin **không tự cung cấp test source hoặc JUnit annotations**.
- Nếu `toolchains.xml` chưa tồn tại, cấu hình không khớp JDK có thể khiến build fail: **đó là tín hiệu đúng để CI không bí mật đổi JDK**, thay vì fallback tùy tiện.

Kiểm tra:

```bash
mvn -version
mvn -B clean verify
```

**Lưu ý quan trọng từ JDK 23:** annotation processing **không còn tự dò/chạy processors trong classpath nếu không chỉ định tường minh**. Nếu dự án dùng Lombok, MapStruct, Dagger, AutoValue, v.v., phải cấu hình `annotationProcessorPaths`, `-processor` hoặc cơ chế được plugin hỗ trợ. Clean build và kiểm generated sources mới, không dựa vào output của build cũ.

### 7.3. Maven Runner của IDE không thay thế toolchains

IntelliJ, Eclipse/m2e hoặc VS Code có thể gọi Maven bằng **một JDK riêng**. Do đó `mvn -version` ở terminal và Java version trong IDE Maven console có thể khác. Toolchains giúp xác định JDK cho các **plugin hỗ trợ toolchains**, nhưng **không bảo đảm mọi Maven plugin** đều tuân theo; cần xác minh compiler, test, javadoc và các plugins có gọi Java riêng.

## 8. Gradle: Wrapper, daemon JVM, toolchain và Test JVM

Gradle compatibility matrix ghi **Gradle 8.10** là mốc đầu hỗ trợ **Java 23 cho toolchains và chạy Gradle**. Đến cuối 2026, cần chọn một Gradle release **còn được duy trì và phù hợp JDK đang dùng**: để Gradle daemon chạy trên JDK25, matrix yêu cầu **Gradle 9.1.0+**; với JDK27 yêu cầu **9.8.0+**. **Không khuyên pin 8.10 cho production** chỉ vì đang học Java23.

Kiểm tra bằng Wrapper của project:

```bash
./gradlew --version
./gradlew -q javaToolchains
```

Windows PowerShell:

```powershell
.\gradlew.bat --version
.\gradlew.bat -q javaToolchains
```

- `./gradlew --version`: Gradle version và JVM của **Gradle launcher/daemon** tùy output phiên bản; đối chiếu với IDE Gradle JVM.
- `javaToolchains`: liệt kê toolchains Gradle đã phát hiện và metadata. **Phát hiện không đồng nghĩa task đã chọn** công cụ đó.
- Nếu project có Gradle Wrapper, ưu tiên dùng **Wrapper** thay `gradle` global; đừng chạy `gradle` từ một bản khác trên PATH rồi so kết quả.

Ví dụ **`build.gradle.kts`** cho Java23 lab (đoạn cho một Java project đang có):

```kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(23))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(23)
}

tasks.withType<Test>().configureEach {
    javaLauncher.set(javaToolchains.launcherFor {
        languageVersion.set(JavaLanguageVersion.of(23))
    })

    useJUnitPlatform()
    systemProperty("expected.java.feature", "23")
    testLogging {
        events("passed", "failed", "skipped")
        showStandardStreams = true
    }
}
```

**Nếu dùng JUnit Jupiter:** cần có JUnit dependencies tương thích qua Gradle `testImplementation`/`testRuntimeOnly` hoặc version catalog của project. Ví dụ này không tự thêm các dependencies ấy. Gradle Java toolchain thường đã cấu hình compilation, test và javadoc tasks; khai báo `javaLauncher` rõ thêm giúp người học nhận diện **JVM chạy tests**.

**Phân biệt ba thứ:**

1. **Gradle Wrapper version**: cần tương thích runtime của daemon.
2. **Gradle daemon JVM**: có thể chạy Java25, kể cả khi `java.toolchain` chọn JDK23.
3. **Java compiler/test launchers**: toolchain chọn đúng JDK theo languageVersion; cũng có thể bị task/plugin override. **In fingerprint trong test** để kiểm.

Trong IDE, nếu chọn **Run tests using IntelliJ** thay cho Gradle, cấu hình Gradle Test task có thể **không** được dùng. Chạy test lại theo cả hai đường khi nhóm thật sự sử dụng cả hai.

## 9. Kiểm tra JVM thực sự chạy JUnit/Test

### 9.1. JUnit test in JVM fingerprint và assert feature release

Trong một dự án có **JUnit Jupiter** và Java test runner phù hợp, tạo **`src/test/java/JdkRuntimeTest.java`**:

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

public class JdkRuntimeTest {

    @Test
    void testsRunWithExpectedJdk() {
        String expected = System.getProperty("expected.java.feature");
        assertNotNull(expected,
                "Pass -Dexpected.java.feature in the TEST JVM");

        int actual = Runtime.version().feature();

        System.out.println("TEST JVM feature = " + actual);
        System.out.println("TEST java.home = "
                + System.getProperty("java.home"));
        System.out.println("TEST java.vendor = "
                + System.getProperty("java.vendor"));
        System.out.println("TEST java.vm.name = "
                + System.getProperty("java.vm.name"));

        assertEquals(Integer.parseInt(expected), actual,
                "The tests were started by a different JDK");
    }
}
```

Đây là **JUnit 5/6 Jupiter API**, không phải một file tự compile bằng `javac` khi chưa thêm JUnit library vào test classpath. Vào cuối 2026, **JUnit 6** là dòng hiện hành với Java 17+ baseline và có thể dùng cho lab Java 23. Ví dụ thêm dependencies (chọn bản vá đã được duyệt, không pin vô thời hạn):

**Maven — đoạn trong `pom.xml`:**

```xml
<dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <version>6.0.0</version>
    <scope>test</scope>
</dependency>
```

**Gradle Kotlin DSL — đoạn trong `dependencies` của `build.gradle.kts`:**

```kotlin
testImplementation("org.junit.jupiter:junit-jupiter:6.0.0")
testRuntimeOnly("org.junit.platform:junit-platform-launcher:6.0.0")
```

Đây là phiên bản minh họa **đã phát hành và còn dùng được với Java23**. Khi làm dự án thật, kiểm JUnit/JVM compatibility và dependency management/BOM của tổ chức để chọn bản cập nhật phù hợp. Gradle cần `useJUnitPlatform()`, Maven cần phiên bản Surefire hỗ trợ JUnit Platform; ví dụ ở mục 7–8 đã cấu hình các mục tương ứng.

### 9.2. Chạy JUnit từ Maven và Gradle

Với `toolchains.xml` + cấu hình compiler/Surefire của mục 7:

```bash
mvn -B -Dtest=JdkRuntimeTest test
```

JUnit test phải quan sát feature **23**. Nếu POM không đặt đúng `<expected.java.feature>23</expected.java.feature>` hoặc plugin cấu hình không được áp dụng, test sẽ báo rõ ràng thay vì “pass” nhầm. Kết quả output có thể nằm trong Maven Surefire reports, cần kiểm **reports** chứ không chỉ xem stdout.

Với Gradle task cấu hình ở mục 8:

```bash
./gradlew --no-daemon clean test
```

Test in **feature, `java.home`, vendor, VM name**. Dù Gradle daemon được chạy bằng một JDK khác, test dùng Java launcher từ toolchain 23 nếu task đã cấu hình đúng.

### 9.3. Chạy cùng test từ IDE

**IntelliJ:** tạo Run Configuration cho JUnit test, xem **JRE** và thêm VM option:

```text
-Dexpected.java.feature=23
```

Nếu chọn **Run tests using Gradle**, hãy kiểm Gradle task và toolchain settings; nếu chọn IDEA runner, hãy kiểm IDE Run Configuration. **Không giả định** property mà Gradle `test` task truyền sẽ tự xuất hiện trong một JUnit IDE runner độc lập.

**Eclipse:** trong JUnit Run Configuration → JRE chọn JDK đúng và đặt VM arguments như trên.

**VS Code Java Test Runner:** kiểm Run/Debug configuration hoặc settings được extension hỗ trợ để truyền property, đồng thời xem Java Runtime Configuration; chạy test để **đọc thực tế**. Nếu test báo `"Pass -Dexpected.java.feature..."`, điều đó chỉ ra expected property chưa được cấp trong **test process**, không tự kết luận là JDK sai.

**Nguyên tắc:** assertion có ba kết quả phân biệt:
1. **PASS** — đúng feature target trong process đã chạy test.
2. **FAIL (feature mismatch)** — đang chạy sai JDK.
3. **FAIL (expected missing)** — test runner chưa cấu hình điều kiện kiểm tra; sửa test config rồi chạy lại.

Để bảo đảm framework không chỉ in expected version mà thực sự chạy toàn bộ tests, kiểm tổng số test executed, skipped và reports. Một pipeline chạy `-DskipTests` hoặc `-x test` **không có bằng chứng xác minh JVM test**.

## 10. Mô hình CI/CD cho JDK 23 và JDK đang được hỗ trợ

Một build migration nên thử cả **class target** và **runtime triển khai thực**.

| Job | Compiler JDK | `--release` | JVM chạy unit/integration tests | Mục đích |
|---|---|---|---|---|
| **Lab Java23** | JDK 23 | 23 | JDK 23 | Kiểm JEP 467, class major 67, IDE/build environment |
| **Cross-compile** | JDK còn được hỗ trợ, ví dụ 25 | 23 | JDK25 | Chứng minh source/API target23 và runtime mới xử lý class 67 thường |
| **Supported runtime** | JDK25 được vá | 25 | JDK25 được vá | Triển khai tính năng đã final trong release đích |
| **Upgrade check** | JDK26/27 phù hợp | Phiên bản target đã chọn | JDK26/27 tương ứng | Kiểm công cụ, dependencies, test engines, warnings mới |
| **Legacy-runtime compatibility** (nếu bắt buộc) | JDK mới với `--release 21` | 21 | JDK21 còn được vendor hỗ trợ | Không thể dùng APIs chỉ có từ Java23 mà không thay thế |

**Đừng đưa JDK23 không còn được cập nhật vào mạng sản xuất chỉ để hoàn thành ma trận.** Nếu cần lab trên JDK23, thực hiện trong môi trường cách ly. Với deployment, phải chốt đúng vendor, full build, OS/architecture, patch level và trust store của JDK được chọn.

### 10.1. Bộ bằng chứng CI tối thiểu

```text
1. git commit, dependency lock/BOM, build tool wrapper version
2. OS, architecture, container image digest (nếu có)
3. Terminal java/javac absolute paths + --version
4. Maven/Gradle JVM versions
5. Compiler/toolchain JDK thực và --release
6. Output major/minor của Java class file
7. Javadoc tool version và HTML output từ /// (nếu scope cần)
8. Processor path, generated sources/classes và clean-build logs
9. JUnit/test process java.home, java.vendor, java.version
10. Tên, số lượng và trạng thái tests (không silently skipped)
11. Runtime image/container thực chạy artifact cuối
12. Rollback version và người phụ trách nâng JDK
```

**Tính tái lập:** dùng Maven Wrapper (`mvnw`) hoặc Gradle Wrapper (`gradlew`) nếu project cung cấp. Toolchain download/auto-provisioning cần repository đáng tin, checksum/provenance và policy, không coi mọi binary cùng số “23” đều giống nhau. Giữ logs đúng phạm vi: **không xuất secrets hoặc toàn bộ environment**.

### 10.2. Một lệnh kiểm tra chỉ phần terminal không đủ

Nếu chỉ có:

```bash
java --version
```

kết quả **không chứng minh** các điều sau:

- IDE đang dùng chính JDK ấy.
- Maven/Gradle compiler đang chạy cùng JDK.
- JUnit test fork chạy cùng runtime.
- Class-file target là 67.
- `javadoc` hỗ trợ JEP 467.
- Custom runtime image khi deploy có các module/provider cần thiết.

Lý do bài học yêu cầu **đọc fingerprint từ chính từng process** là vì các process nhận cấu hình từ các nguồn khác nhau: shell environment, service, IDE, Gradle daemon, Maven toolchains, Run Configuration, container image và test framework.

## 11. Chẩn đoán những bất đồng phổ biến

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| `java --version` là 23, `javac --version` là 21 | PATH trỏ tới hai JDK hoặc shim khác nhau | Kiểm absolute binary paths, sửa PATH/JAVA_HOME có chủ đích |
| `JAVA_HOME` là 23 nhưng `java --version` khác | `JAVA_HOME` không tự quyết định PATH | Dùng JDK bin đúng, đối chiếu `Get-Command`/`command -v` |
| Terminal Java23 nhưng IntelliJ chạy app bằng 21 | Run Configuration JRE override Project SDK | Xem Run JRE và `java.home` trong app |
| IntelliJ About ghi Java khác Project SDK | IDE chạy JetBrains Runtime riêng | Giữ tách biệt IDE boot JVM và project SDK |
| Gradle chạy sai JDK dù project languageLevel 23 | Gradle daemon JVM được chọn riêng, wrapper cũ | Kiểm Gradle JVM/Wrapper, dùng version tương thích |
| Gradle 8.9 khởi tạo trên Java23 lỗi | Gradle daemon chưa hỗ trợ chính thức Java23 | Nâng wrapper theo compatibility matrix (mốc 8.10+) |
| `mvn -version` là 25 nhưng class target 67 | Maven Toolchains dùng compiler23 hoặc `--release 23` | Kiểm compiler plugin logs + `javap`; có thể hoàn toàn đúng |
| `mvn -version` là 23 nhưng JUnit test chạy 21 | Surefire đã chọn test JVM riêng qua toolchain/fork | In `java.home` trong test, sửa Surefire toolchain |
| `error: release version 23 not supported` | Compiler JDK cũ hơn 23 | Xác nhận `javac` thực, đổi toolchain |
| `UnsupportedClassVersionError` liên quan major 67 | Runtime không hỗ trợ Java23 class-file | Dùng JVM đúng, hoặc `--release` thấp hơn + test API/dependencies |
| `javap` cho major 65 dù JDK23 | Biên dịch với `--release 21` hoặc stale class file | Kiểm compile flags và chạy clean build |
| `javadoc` không render `///` | `javadoc` được gọi từ JDK cũ | Xác nhận JDK javadoc 23+, dùng path đúng |
| Lombok/MapStruct không sinh code trên JDK23 | Annotation processing cần cấu hình tường minh | Cấu hình processor path/-processor và clean build |
| IDE JUnit test không nhận `expected.java.feature` | Property cấu hình tại Gradle task nhưng IDE runner khác | Thêm VM option vào Run Configuration hoặc chọn Gradle runner |
| JUnit test `NoClassDefFoundError` Jupiter classes | Chưa có đúng JUnit Jupiter dependency/engine | Đồng bộ BOM, test classpath, Surefire/Gradle test runner |
| `java.home` trong container khác máy dev | Docker image cung cấp JDK riêng | Vào container kiểm runtime, image digest và native dependencies |
| Maven Toolchain không tìm JDK23 | `toolchains.xml` không khớp version/vendor/path | Dùng discovery, kiểm token `version`/range và `jdkHome` |
| Preview class 67.65535 không chạy JDK25 | Preview bytecode gắn với JDK23 | Port source và biên dịch lại theo release target |
| `javac` mới compile được nhưng production lỗi | Runtime target khác JDK compiler; APIs/agents/provider khác | Chạy final artifact trên runtime thực; test E2E |

**Không sửa bằng cách** bật `--enable-preview` để chữa mọi lỗi, đổi `-target` mà không kiểm API, hoặc tắt bài test đang báo JDK mismatch. Lỗi **compiler thiếu phiên bản**, **runtime thiếu class-file support** và **annotation processor không chạy** có nguyên nhân và cách khắc phục khác nhau.

## 12. Bài tập thực hành theo mức độ

### Bài 1 — Kiểm terminal (cơ bản)

Trên POSIX shell hoặc PowerShell, lấy đường dẫn thực của `java`, `javac`, `javadoc`, in full versions và `JAVA_HOME`. Chạy `JdkFingerprint` bằng Java23 trong môi trường lab. Giải thích nếu `JAVA_HOME` khác `java.home`.

**Đạt yêu cầu khi:** có đủ ba executable paths và fingerprint từ JVM đang chạy, không chỉ ảnh chụp biến môi trường.

### Bài 2 — Java23 classfile và Javadoc Markdown

Compile `JdkFingerprint` bằng `--release 23`, dùng `javap -verbose` để tìm **67.0**. Tạo `MarkdownDoc23.java`, chạy `javadoc`, kiểm HTML sinh ra từ `///`.

**Đạt yêu cầu khi:** ghi rõ hai công cụ `javac` và `javadoc` có thể là hai paths/JDK khác nhau, đồng thời xác nhận JEP467 không cần preview.

### Bài 3 — IDE và Run JRE

Đặt IDE Project SDK là Java23 trong môi trường học tập. Chạy `JdkFingerprint` từ IDE và từ terminal; đổi **chỉ Run Configuration JRE** sang một bản JDK khác mà IDE hỗ trợ, rồi so `java.home`/feature.

**Đạt yêu cầu khi:** giải thích vì sao SDK trong editor không ép runtime của Run Configuration và biết khôi phục cấu hình sau lab.

### Bài 4 — Maven và Gradle Toolchains

Cho Maven chạy bằng JDK25 nhưng compiler/test JDK23 (nếu có bản JDK23 lab và toolchains đã cấu hình). Với Gradle dùng Wrapper tương thích, toolchain23 và test JVM23. Ghi output `mvn -v`, `gradlew --version`, `javaToolchains` và JUnit test.

**Đạt yêu cầu khi:** phân biệt rõ build JVM, compile JDK, test JDK và target release. Nếu không có JDK23 đã cài, mô tả test chưa chạy; **không tự ghi PASS**.

### Bài 5 — Test Runner và CI

Chạy `JdkRuntimeTest` bằng Maven/Gradle và một lần bằng IDE runner; cấu hình `expected.java.feature` cho từng môi trường. Cố ý đặt expected sai một lần để quan sát assertion failure; sau đó sửa đúng và chạy lại.

**Đạt yêu cầu khi:** có reports chứng minh test JVM, không chỉ `BUILD SUCCESS`.

### Bài 6 — Nâng sang một JDK được hỗ trợ

Dùng một JDK hiện được vendor hỗ trợ, compile source ở `--release 23` nếu API phù hợp, chạy artifact trên target mới, so classfile/header, Javadoc, annotation processors, unit/integration tests và runtime environment.

**Đạt yêu cầu khi:** có compatibility matrix và giải thích vì sao JDK23 trong lab **không phải** lời khuyên dùng runtime này lâu dài trên production.

## 13. Checklist trước khi tuyên bố “đã dùng đúng JDK”

- [ ] Đã ghi full JDK vendor/build và absolute path của **`java`, `javac`, `javadoc`** trong terminal.
- [ ] Hiểu `JAVA_HOME` là biến môi trường, **không đảm bảo** PATH hoặc IDE sử dụng cùng JDK.
- [ ] Biết `java -XshowSettings:properties -version` để xem effective runtime properties.
- [ ] Đã chạy `JdkFingerprint` trong **chính Run/Debug process**, không suy từ Settings.
- [ ] Đã xác nhận Project/Module SDK và compiler language level của IDE.
- [ ] Đã kiểm build JVM với `mvn -version` hoặc `./gradlew --version`.
- [ ] Đã kiểm **compiler toolchain** bằng logs/config và `javap -verbose` trên output.
- [ ] Đã kiểm test JVM bằng assertion trong JUnit và phân biệt IDE runner với Gradle/Surefire.
- [ ] Biết Java23 class-file **major 67**, preview có thể có minor **65535** và bị ràng buộc đúng release.
- [ ] Biết JEP467 Markdown Javadoc `///` dùng được từ JDK23+, không cần preview.
- [ ] Biết Java23 mặc định **không tự chạy annotation processors** nếu thiếu cấu hình processing tường minh.
- [ ] Biết Maven Toolchains và Gradle Java Toolchains có thể chọn JDK khác với JVM chạy build.
- [ ] Biết Gradle 8.10 là mốc hỗ trợ Java23, nhưng **nên chọn version còn được duy trì** theo target JDK hiện hành.
- [ ] Đã chạy **clean build, unit/integration tests, codegen, coverage và final artifact** với JDK mục tiêu.
- [ ] Đã kiểm runtime/container dùng trong deploy, không chỉ bản Java cài trên host.
- [ ] Ưu tiên JDK còn được vendor vá; ghi sự khác biệt JDK23 lab và supported production JDK.
- [ ] Có logs/bằng chứng, owner và rollback khi cập nhật build/runtime toolchains.

## 14. Tài liệu chính thức và còn hiệu lực

1. [Oracle — JDK 23 Release Notes](https://www.oracle.com/java/technologies/javase/23-relnote-issues.html) — thay đổi `javac` annotation processing và danh sách tính năng Java23.
2. [Oracle — JDK 23 `java` Command](https://docs.oracle.com/en/java/javase/23/docs/specs/man/java.html) — launcher, `-XshowSettings`, properties, class path, preview rules.
3. [Oracle — JDK 23 `javac` Command](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javac.html) — `--release`, `-processorpath`, `-proc:full`, source/class targets.
4. [Oracle — JDK 23 Javadoc Documentation Comment Specification](https://docs.oracle.com/en/java/javase/23/docs/specs/javadoc/doc-comment-spec.html) — Markdown `///` từ Java23.
5. [OpenJDK — JEP 467: Markdown Documentation Comments](https://openjdk.org/jeps/467) — tính năng đã phát hành trên Java23 và vẫn có trên JDK hiện đại.
6. [OpenJDK — JEP 466: Class-File API Second Preview](https://openjdk.org/jeps/466), [JEP 484: Class-File API Final](https://openjdk.org/jeps/484) — không mang API preview cũ sang release mới không kiểm tra.
7. [Oracle — Java 23 VM Specification §4.1](https://docs.oracle.com/javase/specs/jvms/se23/html/jvms-4.html) — class-file major67 và minor65535 preview.
8. [Gradle — Java Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html) — Gradle8.10+ Java23; Java25/26/27 cần release tương ứng.
9. [Gradle — Toolchains for JVM Projects](https://docs.gradle.org/current/userguide/toolchains.html) — compiler launcher, Test JavaLauncher và build JVM.
10. [Gradle — 8.10 Release Notes](https://docs.gradle.org/8.10/release-notes.html) — mốc hỗ trợ Java23 cả Gradle daemon/toolchains.
11. [Apache Maven — Toolchains Plugin](https://maven.apache.org/plugins/maven-toolchains-plugin/) — chọn/discover JDK độc lập JVM chạy Maven.
12. [Apache Maven — Guide to Using Toolchains](https://maven.apache.org/guides/mini/guide-using-toolchains) — `toolchains.xml`, version ranges, Compiler/Surefire/Javadoc toolchains.
13. [Maven Surefire — Using Maven Toolchains](https://maven.apache.org/surefire/maven-surefire-plugin/examples/toolchains) — JUnit tests chạy bằng JVM khác Maven Core.
14. [Maven Compiler — Annotation Processors](https://maven.apache.org/components/plugins/maven-compiler-plugin-4.x/examples/annotation-processor.html) — cấu hình processor tường minh, đổi mặc định từ JDK23.
15. [JetBrains — Which JDK Is IntelliJ IDEA Using?](https://support.jetbrains.com/hc/en-us/articles/40252201177618-Which-JDK-is-IntelliJ-IDEA-using-for-your-project) — Project SDK/Run JRE/Gradle JVM/Maven/Test.
16. [JetBrains — Change the Boot Java Runtime of the IDE](https://www.jetbrains.com/help/idea/switching-boot-jdk.html) — IDE Runtime khác project/runtime.
17. [Eclipse — Execution Environments](https://wiki.eclipse.org/Execution_Environments) — Installed JREs và Java Execution Environments.
18. [VS Code — Red Hat Java extension](https://marketplace.visualstudio.com/items?itemName=redhat.java) — `java.jdt.ls.java.home` và runtime configuration.
19. [JUnit 6 — User Guide](https://docs.junit.org/current/user-guide/) và [JUnit 6 Release Notes](https://docs.junit.org/6.0.0/release-notes.html) — Jupiter tests với Java17+ baseline, tương thích Java23.
20. [Oracle — Java 27 ClassFile API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.html) — class-file version từ Java23 tới 27 để kiểm tra tương thích nâng cấp.
