# Cài đặt JDK 24 và quản lý song song nhiều phiên bản JDK

> **Phạm vi:** thiết lập môi trường để học, biên dịch và kiểm thử những khả năng của Java 24; đồng thời giữ được các JDK khác cho dự án đang vận hành. Nội dung được đối chiếu với tài liệu chính thức đến **29/11/2026**.

## 1. Vì sao cần nhiều JDK trên cùng một máy?

Một máy phát triển có thể đồng thời phục vụ ba nhu cầu:

- **JDK 24** để kiểm chứng hành vi đúng phiên bản đã phát hành, chẳng hạn Stream Gatherers (JEP 485), Class-File API (JEP 484), thay đổi liên quan virtual threads, AOT và các thuật toán mật mã hậu lượng tử.
- **JDK 25 LTS hoặc JDK 21 LTS** để phát triển và chạy hệ thống cần dòng cập nhật bảo mật dài hạn, tùy chính sách hỗ trợ của nhà cung cấp JDK.
- **JDK theo yêu cầu của từng dự án**: một ứng dụng biên dịch cho Java 21, một thư viện cần kiểm thử trên Java 24 và một ứng dụng khác đã chuyển sang Java 25.

**Lưu ý về vòng đời:** Java 24 phát hành tháng 3/2025, là bản sáu tháng (**không LTS**). Theo lộ trình Eclipse Adoptium, nhánh Temurin 24 đã **kết thúc hỗ trợ từ tháng 9/2025**. Tại thời điểm biên soạn, hãy dùng JDK 24 từ kho lưu trữ cho học tập, tái hiện lỗi và kiểm thử tương thích trong môi trường kiểm soát; với production, chọn dòng LTS còn được bảo trì và kiểm tra chính sách cập nhật cụ thể của vendor. Không coi một bản cài JDK 24 lưu trữ là nguồn cung cấp bản vá bảo mật mới. Nguồn: [Adoptium – Temurin Support](https://adoptium.net/support/), [Oracle – Java SE 24 Archive](https://www.oracle.com/java/technologies/javase/jdk24-archive-downloads.html).

### Phân biệt bốn khái niệm

| Thành phần | Vai trò | Cách kiểm tra |
| --- | --- | --- |
| **JDK** | Bộ phát triển, có `java`, `javac`, `jshell`, `javadoc`, `jlink`... | `javac -version` |
| **`JAVA_HOME`** | Đường dẫn đến **thư mục gốc JDK**, không phải thư mục `bin` | In biến môi trường trong terminal |
| **`PATH`** | Quyết định lệnh `java`/`javac` nào được tìm thấy khi gõ tên ngắn | `where.exe java` (Windows) hoặc `type -a java` (Unix) |
| **Build toolchain** | JDK mà Maven/Gradle dùng cho tác vụ biên dịch, kiểm thử; có thể khác JDK chạy chính Maven/Gradle | Cấu hình toolchain và log build |

Một điểm rất dễ nhầm: cài xong JDK 24 **không đồng nghĩa** lệnh `java` tự chuyển sang 24. Và đổi `JAVA_HOME` **không đảm bảo** một terminal sẽ gọi đúng `java` nếu một thư mục `bin` khác đứng trước trong `PATH`.

## 2. Chọn bản phát hành và chuẩn bị cài đặt

1. Kiểm tra hệ điều hành và kiến trúc CPU: Windows x64; Linux x64 hay AArch64; macOS Intel (`x86_64`) hay Apple Silicon (`arm64`). Chọn đúng **OS + architecture + JDK**, không chọn nhầm JRE.
2. Chọn một nhà phân phối JDK tin cậy, ví dụ **Eclipse Temurin** hoặc **Oracle JDK**; xem điều khoản cấp phép tương ứng. Các bản phân phối có thể khác lịch cập nhật, gói đóng gói và điều khoản sử dụng, dù cùng mức ngôn ngữ Java.
3. Vì JDK 24 đã hết vòng đời, vào kho lưu trữ chính thức thay vì mặc định trông chờ các package manager còn cung cấp phiên bản 24:
   - [Oracle JDK 24 Archive](https://www.oracle.com/java/technologies/javase/jdk24-archive-downloads.html) — cung cấp bản **24.0.2** cho các nền tảng được liệt kê, với các liên kết SHA-256.
   - [Eclipse Temurin – Releases](https://adoptium.net/temurin/releases/?version=24) và [hướng dẫn cài từ archive](https://adoptium.net/installation/archives) — tìm bản 24 theo bộ lọc phiên bản/nền tảng nếu kho còn hiển thị.
4. Kiểm tra SHA-256 của tệp tải về với giá trị được **nhà cung cấp công bố cho đúng tệp**. Chỉ giải nén/cài đặt sau khi khớp.

Các lệnh minh họa cài thủ công dưới đây dùng **Oracle JDK 24.0.2** từ trang archive vừa nêu và giả định tệp được tải vào thư mục `Downloads`. Nếu dùng Temurin hoặc bản khác, thay đúng tên tệp, đường dẫn thư mục sau giải nén và giấy phép tương ứng; không mặc định mọi gói có tên thư mục giống nhau.

## 3. Windows: cài bản ZIP tách biệt với JDK khác

Tải **Windows x64 Compressed Archive** (`jdk-24.0.2_windows-x64_bin.zip`) từ trang Oracle. Cách dùng ZIP giúp đặt nhiều JDK trong các thư mục riêng mà không phải thay đổi cấu hình toàn hệ thống.

Mở **PowerShell** và thực hiện:

```powershell
# So sánh mã SHA-256 in ra với mã trên trang tải chính thức.
Get-FileHash -Algorithm SHA256 "$HOME\Downloads\jdk-24.0.2_windows-x64_bin.zip"

# Giải nén; tệp ZIP Oracle 24.0.2 chứa thư mục jdk-24.0.2.
New-Item -ItemType Directory -Force "$HOME\jdks" | Out-Null
Expand-Archive -LiteralPath "$HOME\Downloads\jdk-24.0.2_windows-x64_bin.zip" -DestinationPath "$HOME\jdks"

# Gọi trực tiếp JDK 24, không cần đổi PATH hệ thống.
& "$HOME\jdks\jdk-24.0.2\bin\java.exe" --version
& "$HOME\jdks\jdk-24.0.2\bin\javac.exe" -version
```

Để **chỉ terminal PowerShell đang mở** sử dụng JDK 24:

```powershell
$env:JAVA24_HOME = "$HOME\jdks\jdk-24.0.2"
$env:JAVA_HOME = $env:JAVA24_HOME
$env:Path = "$env:JAVA_HOME\bin;$env:Path"

java -version
javac -version
Get-Command java -All
where.exe java
```

Lúc này `java` và `javac` phải báo cùng nhánh **24.0.2**, còn lệnh `Get-Command`/`where.exe` giúp phát hiện những bản Java khác có sẵn. Các thay đổi `$env:` chỉ có hiệu lực cho tiến trình PowerShell hiện tại và các tiến trình con của nó; mở terminal mới sẽ dùng cấu hình ban đầu.

Nếu dùng bộ cài MSI/EXE, mở terminal mới sau khi cài rồi xác minh lại `JAVA_HOME` và thứ tự `PATH`. Với nhiều JDK, nên giữ đường dẫn tách biệt và chuyển theo terminal/dự án. **Không dùng thao tác ghi đè hàng loạt `PATH` hoặc `setx PATH` như một cách chuyển đổi JDK**: chúng có thể gây ra xung đột hoặc làm mất các mục `PATH` đang dùng.

## 4. Linux: giải nén vào thư mục của người dùng

Ví dụ cho **Linux x64**, tải `jdk-24.0.2_linux-x64_bin.tar.gz` từ Oracle Archive. Với ARM64/AArch64, chọn đúng tệp ARM64 và điều chỉnh tên tệp lệnh dưới đây.

```bash
# Kiểm tra kiến trúc và mã SHA-256 trước khi giải nén.
uname -m
sha256sum "$HOME/Downloads/jdk-24.0.2_linux-x64_bin.tar.gz"

mkdir -p "$HOME/jdks"
tar -xzf "$HOME/Downloads/jdk-24.0.2_linux-x64_bin.tar.gz" -C "$HOME/jdks"

# Kiểm tra trực tiếp bản JDK 24.
"$HOME/jdks/jdk-24.0.2/bin/java" --version
"$HOME/jdks/jdk-24.0.2/bin/javac" -version
```

Để chuyển sang JDK 24 trong **shell hiện tại**:

```bash
export JAVA24_HOME="$HOME/jdks/jdk-24.0.2"
export JAVA_HOME="$JAVA24_HOME"
export PATH="$JAVA_HOME/bin:$PATH"

java -version
javac -version
type -a java
readlink -f "$(command -v java)"
```

Trên Linux, `readlink -f` giúp tìm đích thực của liên kết `java` (nếu tiện ích này có sẵn). Nếu dùng `update-alternatives` hoặc gói DEB/RPM, hệ thống có thể quản lý lệnh Java ở mức máy; vẫn cần kiểm tra JDK dùng cho terminal, IDE và build tool. Không bắt buộc thay Java mặc định của cả máy chỉ để thử Java 24.

## 5. macOS: dùng trình chọn JDK có sẵn

Kiểm tra `uname -m`: `arm64` tương ứng Apple Silicon, `x86_64` tương ứng Intel. Tải đúng gói **macOS DMG** của JDK 24 từ trang archive và cài theo hướng dẫn của nhà cung cấp. Với gói JDK đã đăng ký với hệ thống, macOS có công cụ `/usr/libexec/java_home` để liệt kê và chọn phiên bản.

```bash
# Liệt kê các JDK mà macOS nhận diện.
/usr/libexec/java_home -V

# Chuyển sang Java 24 cho terminal hiện tại.
export JAVA_HOME="$(/usr/libexec/java_home -v 24)"
export PATH="$JAVA_HOME/bin:$PATH"

java -version
javac -version
echo "$JAVA_HOME"
type -a java
```

Nếu `/usr/libexec/java_home -v 24` báo không tìm thấy runtime phù hợp, kiểm tra đã cài đúng bộ cài JDK (không phải JRE), đúng kiến trúc và có mặt trong danh sách `-V`. Nếu chỉ **giải nén archive** thay vì chạy trình cài đặt, đường dẫn đến JDK có thể cần được trỏ trực tiếp tới thư mục `Contents/Home` theo cấu trúc gói macOS; xem [hướng dẫn archive của Adoptium](https://adoptium.net/installation/archives).

## 6. Chuyển đổi giữa các JDK theo nhu cầu

### 6.1. Cách đơn giản nhất: giữ nhiều thư mục, chạy đúng đường dẫn

Ví dụ trên Windows có các thư mục `~/jdks/jdk-24.0.2` và một bản LTS ở thư mục riêng. Chạy trực tiếp tệp thực thi của từng JDK để không phụ thuộc Java mặc định:

```powershell
& "$HOME\jdks\jdk-24.0.2\bin\java.exe" --version
# Thay đường dẫn dưới bằng đường dẫn JDK LTS đã cài thực tế.
& "$HOME\jdks\jdk-25\bin\java.exe" --version
```

Trên Linux cũng tương tự:

```bash
"$HOME/jdks/jdk-24.0.2/bin/java" --version
# Thay đường dẫn JDK LTS bằng đường dẫn thực tế trên máy.
"$HOME/jdks/jdk-25/bin/java" --version
```

Đây là cách hữu ích để kiểm thử một lệnh đơn lẻ, đặc biệt khi JDK 24 chỉ được giữ lại cho tái hiện lỗi. Để chuyển một dự án hoàn chỉnh, dùng công cụ quản lý phiên bản hoặc Java toolchains ở phần tiếp theo.

### 6.2. SDKMAN! trên Linux, macOS và WSL

[SDKMAN!](https://sdkman.io/usage/) cho phép cài/chọn nhiều JDK trong môi trường shell tương thích. Sau khi thiết lập SDKMAN! theo hướng dẫn chính thức:

```bash
sdk list java        # Xem các bản phân phối và ID hiện được cung cấp.
sdk current java     # Xem bản đang hoạt động.
sdk use java 25.0.5-tem  # Ví dụ ID; dùng ID thực sự có trong sdk list.
sdk default java 25.0.5-tem
```

- `sdk use java <ID>` chỉ đổi phiên bản trong terminal hiện tại.
- `sdk default java <ID>` đặt phiên bản mặc định cho các terminal mới.
- `sdk install java <ID>` chỉ cài được ID mà SDKMAN! hiện có hoặc hỗ trợ tải xuống.

Vì **JDK 24 đã EOSL**, ID của nhánh này có thể không còn trong `sdk list java` tại thời điểm sử dụng. **Không giả định** lệnh `sdk install java 24.0.2-tem` luôn hoạt động; khi không có bản 24, tải archive chính thức theo các phần 3–5.

Khi SDKMAN! đã quản lý bản JDK mà dự án yêu cầu, có thể ghi cấu hình trong thư mục dự án:

```bash
sdk env init          # Tạo .sdkmanrc từ môi trường hiện tại.
cat .sdkmanrc         # Kiểm tra ID JDK được ghi, sửa nếu cần.
sdk env               # Áp dụng phiên bản từ .sdkmanrc.
sdk env clear         # Trở về phiên bản mặc định khi rời dự án.
```

Ví dụ `.sdkmanrc` cho một bản JDK đã có trong SDKMAN!:

```properties
# ID ví dụ; thay bằng ID còn được cung cấp trên máy của nhóm.
java=25.0.5-tem
```

Có thể đưa `.sdkmanrc` vào Git để nhóm cùng biết phiên bản, nhưng cần bảo đảm tất cả thành viên có thể cài được ID đã chốt. SDKMAN! cũng hỗ trợ `sdk env install` để cài các SDK còn có nguồn tải.

### 6.3. jEnv trên macOS/Linux

[jEnv](https://github.com/jenv/jenv) phù hợp khi JDK đã được cài riêng và bạn muốn chọn bản theo thư mục. **jEnv không tự tải JDK**: phải cài JDK trước, thiết lập `jenv init` trong cấu hình shell, rồi đăng ký đường dẫn:

```bash
# Ví dụ cho macOS, sau khi đã cài JDK 24 và JDK 25.
jenv add "$(/usr/libexec/java_home -v 24)"
jenv add "$(/usr/libexec/java_home -v 25)"
jenv enable-plugin export    # Đồng bộ JAVA_HOME với phiên bản jEnv chọn.
jenv versions               # Xem các alias phiên bản thực tế.

# Dùng alias đúng trong `jenv versions` của máy; 24.0.2 là ví dụ.
jenv local 24.0.2
java -version
```

`jenv local` tạo tệp `.java-version` trong dự án; `jenv global` chọn mặc định cho người dùng, `jenv shell` chỉ định cho terminal hiện tại. Bước `enable-plugin export` cần thiết nếu phần mềm khác dựa vào `JAVA_HOME`. Trên Linux, thay lệnh `/usr/libexec/java_home` bằng đường dẫn gốc JDK đã cài.

| Nhu cầu | Nên sử dụng | Giới hạn cần nhớ |
| --- | --- | --- |
| Chạy thử đúng một lệnh bằng JDK 24 | Gọi tệp `.../jdk-24.../bin/java` trực tiếp | Không tự đổi JDK cho Maven/IDE |
| Chuyển JDK của terminal nhanh | `JAVA_HOME` + `PATH`, `sdk use`, `jenv shell` | Chỉ ảnh hưởng môi trường phù hợp; cần xác minh |
| Khóa JDK theo thư mục dự án | `.sdkmanrc`, `.java-version` | ID/alias phải tồn tại trên máy thành viên |
| Khóa JDK để build nhất quán | Gradle/Maven toolchains | Cần cấu hình JDK, plugin và công cụ tương thích |

## 7. Khóa phiên bản JDK ở cấp dự án với Gradle và Maven

Lệnh `java -version` trong terminal chỉ cho biết **Java được gọi từ terminal**. Gradle có thể chạy bằng một JVM nhưng dùng Java toolchain khác để biên dịch/kiểm thử; Maven cũng có thể chọn một JDK khác thông qua Toolchains Plugin. Vì vậy, nếu muốn nhóm và CI dùng đúng JDK, cần khai báo yêu cầu ngay trong cấu hình build.

### 7.1. Gradle với Kotlin DSL

Trong `build.gradle.kts` của dự án cần **biên dịch và kiểm thử bằng JDK 24**:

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

`languageVersion = 24` chọn JDK dùng cho các tác vụ Java hỗ trợ toolchain; `options.release = 24` yêu cầu `javac` biên dịch theo API và định dạng lớp của Java 24. Khi muốn ứng dụng **chạy được trên Java 21**, đổi mục tiêu `release` thành `21` và không sử dụng API chỉ có từ Java 22–24; tốt hơn nữa, xác minh bằng bộ test trên JDK 21 thật.

Theo [Gradle Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html), **Gradle 8.14 trở lên** hỗ trợ Java 24 làm toolchain và JVM chạy Gradle. Kiểm tra Gradle Wrapper của dự án (`./gradlew --version` hoặc `gradlew.bat --version` trên Windows), thay vì dựa vào bản Gradle cài chung. Gradle tìm JDK đã cài; khả năng tự tải toolchain còn phụ thuộc cấu hình nguồn cấp phát JDK, không thể giả định một bản JDK 24 đã hết hỗ trợ sẽ tự được tải về.

```bash
./gradlew --version      # JVM thực sự chạy Gradle.
./gradlew javaToolchains # Danh sách toolchain Gradle tìm được.
./gradlew test           # Chạy test theo cấu hình dự án.
```

### 7.2. Maven: kết hợp `--release` với toolchain

Trong `pom.xml` có thể khai báo **mục tiêu biên dịch** và **yêu cầu chọn JDK** riêng. Ví dụ các đoạn sau là phần tử con của `<project>`:

```xml
<properties>
    <maven.compiler.release>24</maven.compiler.release>
    <toolchain.jdk.version>[24,25)</toolchain.jdk.version>
</properties>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.16.0</version>
        </plugin>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-toolchains-plugin</artifactId>
            <version>3.3.0</version>
            <executions>
                <execution>
                    <goals>
                        <goal>select-jdk-toolchain</goal>
                    </goals>
                </execution>
            </executions>
        </plugin>
    </plugins>
</build>
```

Khoảng `[24,25)` chọn phiên bản từ 24 (bao gồm) đến dưới 25, tức dòng JDK 24. Toolchains Plugin 3.2.0+ có cơ chế dò các JDK đã cài; nếu không tìm thấy JDK 24, chỉ ra nơi cài đặt qua `JAVA24_HOME` hoặc khai báo `~/.m2/toolchains.xml` theo tài liệu chính thức. Có thể xem danh sách do Maven phát hiện:

```bash
mvn org.apache.maven.plugins:maven-toolchains-plugin:3.3.0:display-discovered-jdk-toolchains
mvn -version
mvn test
```

`mvn -version` cho thấy JDK **đang chạy Maven**, không đủ chứng minh JDK đã được plugin chọn để biên dịch. Hãy kiểm tra log chọn toolchain khi build và kết quả thử nghiệm. Thuộc tính `maven.compiler.release` dùng `javac --release`, kiểm soát phiên bản ngôn ngữ, bytecode và **các API Java SE có thể gọi**; nó không tự cài hoặc chọn một JDK. Xem [Maven Toolchains Plugin](https://maven.apache.org/plugins/maven-toolchains-plugin/), [JDK discovery](https://maven.apache.org/plugins/maven-toolchains-plugin/toolchains/jdk-discovery.html) và [Compiler Plugin – `--release`](https://maven.apache.org/plugins/maven-compiler-plugin/examples/set-compiler-release.html).

### 7.3. IDE và CI

Trong IntelliJ IDEA, Eclipse hoặc IDE khác, kiểm tra **Project SDK**, SDK của module, cấu hình Gradle JVM/Maven Runner và bộ chạy test. Các mục này có thể độc lập với `JAVA_HOME` của terminal. Khi gặp kết quả khác nhau giữa IDE và command line, hãy đối chiếu đường dẫn `java.home` của từng tiến trình thay vì chỉ nhìn nhãn “Java 24”.

Trên CI, khai báo rõ JDK cho từng job, dùng `mvnw`/`gradlew` của repository và chạy ma trận trên các phiên bản **thực sự được hỗ trợ**. Với thử nghiệm hồi quy Java 24, có thể dùng job riêng và tạo môi trường tạm thời từ bản archive đã kiểm chứng checksum; không dùng bản Java 24 đã EOSL làm runtime phục vụ người dùng thực tế.

## 8. Bài thực hành: xác minh đúng JDK 24 và API của nó

Sau khi chuyển terminal sang JDK 24, kiểm tra đồng thời **runtime** và **compiler**:

```bash
java -version
javac -version
jshell --version
```

Tạo file `Check24.java` (trong một thư mục bài thực hành, không đặt trong thư mục cài JDK):

```java
import java.util.List;
import java.util.stream.Gatherers;

public class Check24 {
    public static void main(String[] args) {
        var groups = List.of(1, 2, 3, 4, 5)
                .stream()
                .gather(Gatherers.windowFixed(2))
                .toList();
        System.out.println(groups);
    }
}
```

```bash
javac --release 24 Check24.java
java Check24
```

Kết quả mong đợi:

```text
[[1, 2], [3, 4], [5]]
```

`Stream.gather` và `Gatherers.windowFixed` là các API **chuẩn hóa ở Java 24** (JEP 485), không cần `--enable-preview` cho ví dụ này. Bài kiểm tra giúp xác nhận JDK đang biên dịch có API Java 24. Nếu chạy tệp `.class` vừa biên dịch trên JDK 21, JVM cũ có thể báo `UnsupportedClassVersionError` vì không hỗ trợ định dạng bytecode Java 24. Với những tính năng Java 24 **vẫn ở trạng thái preview**, cần cả tùy chọn biên dịch và chạy phù hợp (`--enable-preview`); hãy đối chiếu trạng thái của từng tính năng thay vì bật preview cho mọi chương trình.

## 9. Xử lý lỗi cài đặt và xung đột phiên bản

| Triệu chứng | Nguyên nhân thường gặp | Cách xác minh/khắc phục |
| --- | --- | --- |
| `java -version` là 21/25 dù vừa cài 24 | `PATH` ưu tiên JDK khác hoặc terminal chưa nhận cấu hình | Chạy thẳng `<JDK24>/bin/java`; xem `Get-Command java -All`, `where.exe java` hoặc `type -a java` rồi sửa thứ tự `PATH` trong **đúng terminal**. |
| `java` là 24 nhưng `javac` là phiên bản khác | Runtime và compiler đến từ hai thư mục khác nhau | So sánh đường dẫn thực thi và đặt `<JDK24>/bin` ở đầu `PATH`. |
| `JAVA_HOME` trỏ tới `.../bin` | Đặt sai cấp thư mục | Trỏ về **gốc JDK** (chứa thư mục `bin`). |
| `javac: command not found` / không nhận diện `javac` | Chỉ có JRE, `PATH` sai, hoặc JDK giải nén chưa đúng | Kiểm tra tệp `<JDK>/bin/javac` và cài **JDK** đầy đủ. |
| macOS không tìm thấy JDK 24 bằng `java_home` | Chưa cài gói JDK nhận diện được, sai kiến trúc, hoặc chỉ giải nén archive | Chạy `/usr/libexec/java_home -V`, kiểm tra đường dẫn `Contents/Home` của JDK. |
| Gradle báo không tìm thấy Java 24 toolchain | Gradle không phát hiện JDK hoặc thiếu nguồn cấp phát toolchain | Xem `./gradlew javaToolchains`, cấu hình phát hiện/cấp phát JDK và kiểm tra Gradle Wrapper **>= 8.14**. |
| Maven báo không khớp JDK toolchain | Chưa có JDK24 hoặc metadata/dải phiên bản cấu hình sai | Xem `display-discovered-jdk-toolchains`; kiểm tra `JAVA24_HOME`, `toolchains.xml` và khoảng phiên bản. |
| `UnsupportedClassVersionError` | Chạy bytecode mới bằng JVM cũ | Dùng runtime đủ mới hoặc biên dịch với `--release` phù hợp rồi kiểm thử trên runtime mục tiêu. |
| IDE chạy khác kết quả terminal | IDE có Project SDK/Runner JVM riêng | Kiểm tra tất cả cấu hình SDK/JVM của IDE và khởi động lại tiến trình cần thiết. |

Để xác định chính xác runtime bên trong một ứng dụng Java đang chạy, có thể in `System.getProperty("java.home")` và `Runtime.version()`; cách này hữu ích hơn khi nhiều JDK cùng xuất hiện trong `PATH` hoặc trong CI.

## 10. Quy trình đề xuất cho dự án thực tế

1. **Xác định runtime đích** của sản phẩm và chính sách cập nhật bảo mật; ưu tiên một bản LTS đang được nhà phân phối hỗ trợ, ví dụ JDK 25 LTS hoặc JDK 21 LTS khi phù hợp hệ thống.
2. **Giữ JDK 24 độc lập** trong thư mục riêng cho bài lab và kiểm thử hồi quy. Ghi lại vendor, bản vá (`24.0.2`), OS, kiến trúc và checksum; không dùng tệp tải từ nguồn không rõ ràng.
3. **Quy định phiên bản theo dự án** bằng `.sdkmanrc`/`.java-version` nếu nhóm dùng trình quản lý phiên bản, và đặt Gradle/Maven toolchain trong cấu hình build. Với ứng dụng chạy trên Java 21, kiểm soát `--release 21` và chạy test trên Java 21 thật.
4. **Đối chiếu cả ba cấp**: `java`/`javac` của terminal, JDK được Maven/Gradle chọn và JDK chạy tiến trình/test. Tránh nhầm Java dùng để chạy công cụ build với Java dùng để biên dịch.
5. **Nâng cấp có kiểm soát**: chạy build và test trên dòng LTS đích, đo lại các tình huống liên quan virtual threads, AOT, thư viện gọi native, bảo mật và hiệu năng nếu ứng dụng sử dụng; kiểm tra điều kiện bật/tắt của từng khả năng qua tài liệu của đúng phiên bản JDK.

**Kết quả cần đạt của bài:** có thể cài và gọi **JDK 24** độc lập; chuyển về **JDK LTS** mà không gỡ JDK 24; hiểu vì sao terminal/IDE/build tool đôi khi chạy JDK khác nhau; dùng cấu hình dự án để tái hiện chính xác môi trường; và không đưa bản JDK 24 đã hết hỗ trợ vào production.

## Tài liệu tham khảo

- [Eclipse Adoptium – Temurin Support / vòng đời các dòng Java](https://adoptium.net/support/).
- [Oracle – Java SE 24 Archive Downloads](https://www.oracle.com/java/technologies/javase/jdk24-archive-downloads.html).
- [Oracle – JDK 24 Installation Guide](https://docs.oracle.com/en/java/javase/24/install/).
- [Adoptium – Archive Installation và xác minh SHA-256](https://adoptium.net/installation/archives).
- [SDKMAN! – Usage / quản lý nhiều SDK và `.sdkmanrc`](https://sdkman.io/usage/).
- [jEnv – README / `local`, `global`, `export`](https://github.com/jenv/jenv).
- [Gradle – Java Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html) và [Java Toolchains](https://docs.gradle.org/current/userguide/toolchains.html).
- [Apache Maven – Toolchains Plugin](https://maven.apache.org/plugins/maven-toolchains-plugin/) và [Compiler `--release`](https://maven.apache.org/plugins/maven-compiler-plugin/examples/set-compiler-release.html).
- [OpenJDK JEP 485 – Stream Gatherers](https://openjdk.org/jeps/485).
