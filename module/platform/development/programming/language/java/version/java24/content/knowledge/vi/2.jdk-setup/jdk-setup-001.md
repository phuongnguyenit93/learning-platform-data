# Lựa chọn bản phân phối, hệ điều hành và kiến trúc hỗ trợ JDK 24

> **Phạm vi:** Môi trường JDK 24 · Java 24 · Cập nhật kiến thức đến **29/11/2026**. Bài học hướng dẫn chọn đúng bộ JDK cho hệ điều hành, CPU, thư viện hệ thống và mục đích sử dụng; các ví dụ dùng Java 24 để tái hiện và kiểm thử hành vi của phiên bản này.

## 1. Quyết định đầu tiên: Có thực sự cần chạy JDK 24?

**JDK 24 phát hành ngày 18/03/2025, là phiên bản sáu tháng (non-LTS), không phải bản hỗ trợ dài hạn.** Tại thời điểm biên soạn, nhánh Eclipse Temurin 24 đã kết thúc bảo trì vào tháng 9/2025; Amazon Corretto 24 kết thúc vòng đời vào tháng 10/2025. Oracle giữ các gói JDK 24 trong *Archive Downloads*, đồng thời nêu rõ gói lưu trữ không còn nhận các bản vá bảo mật mới và không được khuyến nghị cho production. Xem [lịch hỗ trợ Temurin](https://adoptium.net/support/), [lịch hỗ trợ Corretto](https://aws.amazon.com/corretto/faqs/) và [Oracle JDK 24 Archive](https://www.oracle.com/java/technologies/javase/jdk24-archive-downloads.html).

Vì vậy, **khả năng tải được JDK 24 không đồng nghĩa JDK 24 vẫn được hỗ trợ**. Hãy phân biệt ba mục tiêu:

| Mục tiêu | Lựa chọn phù hợp ở thời điểm 11/2026 | Lý do |
| --- | --- | --- |
| Xây mới hoặc triển khai dịch vụ cần cập nhật bảo mật lâu dài | Ưu tiên **JDK 25 LTS**; cân nhắc **JDK 21 LTS** nếu thư viện, framework hoặc hạ tầng chưa sẵn sàng | Chọn nhánh còn được cập nhật và lập lịch nâng cấp theo nhà cung cấp |
| Nghiên cứu chính xác hành vi của JDK 24, kiểm thử hồi quy hoặc tái hiện lỗi từng xuất hiện | Dùng **JDK 24** đã xác minh nguồn gốc, cô lập môi trường thử nghiệm và ghi rõ bản dựng | Giữ được đúng ngữ nghĩa và công cụ của phiên bản mục tiêu |
| Học các tính năng xuất hiện ở Java 24 và đã được duy trì trong Java mới | Dùng JDK đang được hỗ trợ nếu API/hành vi cần học vẫn còn tương ứng; dùng JDK 24 khi cần đối chiếu lịch sử | Tránh phụ thuộc runtime đã kết thúc cập nhật |

Java 24 là mốc quan trọng cho **Stream Gatherers (JEP 485)**, **Class-File API (JEP 484)**, **virtual threads với `synchronized` không còn pinning theo JEP 491**, **Ahead-of-Time Class Loading & Linking (JEP 483)** và **thuật toán mật mã hậu lượng tử ML-KEM/ML-DSA (JEP 496/497)**. Đây là lý do có thể cần môi trường Java 24 để chạy phép so sánh có kiểm soát. **Không suy ra mọi JEP đều ở trạng thái chuẩn hóa**: một số tính năng của JDK 24 vẫn là *preview*, *incubator* hoặc *experimental*; xem [Oracle JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24all-relnotes.html).

## 2. Phân biệt bản phát hành Java, bản phân phối JDK và bản dựng

- **Java 24**: phiên bản của nền tảng Java SE, ngôn ngữ, thư viện và JVM theo đặc tả tương ứng.
- **JDK 24**: bộ công cụ gồm `java`, `javac`, `jlink`, `jpackage`, `jar`, `javadoc`… để phát triển và chạy ứng dụng.
- **Bản phân phối (distribution)**: bộ JDK do một tổ chức đóng gói, kiểm thử và phát hành, chẳng hạn Oracle JDK, Oracle OpenJDK, Eclipse Temurin, Amazon Corretto, Azul Zulu hoặc Oracle GraalVM.
- **Bản dựng (build)**: gói cụ thể, thường ghi phiên bản cập nhật, nhà cung cấp, hệ điều hành, kiến trúc CPU và kiểu gói. Ví dụ `24.0.2` không đủ để nhận diện tệp nếu thiếu thông tin distribution/OS/CPU.

Nhiều bản phân phối dựa trên OpenJDK và có mức độ tương thích Java SE cao, nhưng **khác nhau về lịch hỗ trợ, điều kiện giấy phép, danh sách hệ điều hành/CPU, gói cài đặt, công cụ tích hợp và phương án hỗ trợ doanh nghiệp**. Bản phân phối cũng không thay thế kiểm thử thực tế của ứng dụng, nhất là khi có thư viện JNI, driver native, cơ chế TLS, provider mật mã, agent hoặc yêu cầu chứng nhận.

### Các lựa chọn đáng biết

| Bản phân phối | Khi nào xem xét cho Java 24 | Điểm phải kiểm tra |
| --- | --- | --- |
| **Oracle JDK 24** | Tái hiện hành vi trên bản dựng Oracle, đọc tài liệu cài đặt chính thức, đối chiếu bản 24.0.2 được lưu trữ | Oracle **NFTC**; gói lưu trữ không được khuyến nghị cho production; chỉ dùng tổ hợp OS/CPU thực sự có tệp |
| **Oracle OpenJDK 24** | Thực nghiệm với bản dựng OpenJDK do Oracle cung cấp | Giấy phép **GPLv2 với Classpath Exception**; tìm bản lưu trữ đúng hệ và kiểm tra checksum |
| **Eclipse Temurin 24** | Tái hiện môi trường sử dụng Temurin; muốn bản dựng OpenJDK được kiểm thử theo Java SE TCK | Nhánh **24 đã EOSL**; kiểm tra đúng gói được lưu trữ, thay vì xem bảng hỗ trợ của bản Java mới rồi suy ngược |
| **Amazon Corretto 24** | Đối chiếu ứng dụng trước đây dùng runtime Corretto/AWS | Nhánh **24 đã EOL**; kiểm tra nguồn gốc gói và chính sách của Amazon |
| **Azul Zulu 24** | Hệ thống trước đây dùng Zulu hoặc cần khảo sát các kiến trúc được nhà cung cấp phát hành | Kiểm tra *đúng phiên bản 24*, OS, kiến trúc, loại JVM và vòng đời của gói; không suy từ phạm vi của nhánh LTS |
| **Oracle GraalVM for JDK 24** | Cần so sánh chuyên biệt về GraalVM/Native Image | Là một lựa chọn riêng, không đồng nhất với Oracle JDK thông thường; xác minh kiến trúc, tính năng và vòng đời hỗ trợ |

Nguồn kiểm chứng: [Oracle JDK 24 Archive](https://www.oracle.com/java/technologies/javase/jdk24-archive-downloads.html), [Oracle Java SE Licensing FAQ](https://www.oracle.com/java/technologies/javase/jdk-faqs.html), [Adoptium Support](https://adoptium.net/support/), [Amazon Corretto FAQ](https://aws.amazon.com/corretto/faqs/), [Azul Java Versions](https://www.azul.com/glossary/java-versions/), [Oracle GraalVM for JDK 24](https://docs.oracle.com/en/graalvm/jdk/24/docs/support/).

**Lưu ý về giấy phép:** Oracle JDK 24 phát hành theo *Oracle No-Fee Terms and Conditions* (NFTC); Oracle OpenJDK và nhiều bản OpenJDK khác sử dụng GPLv2 kèm Classpath Exception. Điều kiện dùng, phân phối lại và dịch vụ hỗ trợ không giống nhau. Hãy đọc điều khoản của **đúng gói** được sử dụng, nhất là khi đưa vào sản phẩm hoặc phân phối runtime bằng `jlink`.

## 3. Chọn hệ điều hành và kiến trúc: khớp cả hai, không chỉ nhìn “64-bit”

Một gói JDK native cần khớp ít nhất:

1. **Hệ điều hành**: Windows, Linux hoặc macOS; nếu nằm trong container, xét hệ điều hành và thư viện của **container**, không chỉ của máy chủ.
2. **Kiến trúc CPU/chế độ thực thi**: `x64` (còn gọi `x86_64`/`amd64`) hoặc `AArch64` (còn gọi `arm64`) là hai nhóm phổ biến.
3. **ABI và thư viện hệ thống**: trên Linux, phải phân biệt môi trường dùng **glibc** với **musl** (ví dụ Alpine); gói tạo cho glibc không mặc nhiên chạy được trên musl.
4. **Phiên bản hệ điều hành và yêu cầu phần cứng**: chỉ được coi là hỗ trợ khi nằm trong danh sách nhà cung cấp chứng nhận hoặc đã kiểm thử theo tiêu chuẩn của dự án.
5. **Định dạng gói**: `.msi`, `.exe`, `.zip`, `.dmg`, `.tar.gz`, `.deb`, `.rpm` phù hợp quy trình triển khai, đặc quyền và cơ chế quản lý gói.

### Ma trận minh họa có thể kiểm chứng: Oracle JDK 24.0.2

Các dòng dưới đây là **gói thực sự liệt kê trong Oracle JDK 24 Archive**, không phải cam kết cho mọi bản phân phối hay mọi phiên bản hệ điều hành.

| OS | CPU | Gói Oracle JDK 24.0.2 có trong kho lưu trữ | Cách dùng phổ biến |
| --- | --- | --- | --- |
| **Windows** | **x64** | `.zip`, `.exe`, `.msi` | `.msi`/`.exe` cho cài đặt; `.zip` khi muốn tự quản lý đường dẫn |
| **macOS** | **x64 (Intel)** | `.tar.gz`, `.dmg` | `.dmg` tích hợp cài đặt macOS |
| **macOS** | **AArch64 (Apple Silicon)** | `.tar.gz`, `.dmg` | Chạy bản ARM64 native trên Apple Silicon |
| **Linux** | **x64** | `.tar.gz`, `.deb`, `.rpm` | Chọn theo distro hoặc dùng archive |
| **Linux** | **AArch64** | `.tar.gz`, `.rpm` | Dùng archive cho trường hợp không có định dạng package phù hợp |

Theo danh sách này, **không có bộ cài Oracle JDK 24 native cho Windows ARM64**, **không có `.deb` Oracle JDK 24 cho Linux AArch64**, và **không có gói x86 32-bit**. Đây là kết luận về **kho Oracle JDK 24.0.2**, không phải khẳng định toàn bộ Java hoặc mọi nhà cung cấp đều thiếu các bản dựng ấy. [Xem trực tiếp danh sách gói và SHA-256](https://www.oracle.com/java/technologies/javase/jdk24-archive-downloads.html).

### Đọc kết quả phần cứng trên máy thực tế

**Windows (PowerShell):**

```powershell
# Kiến trúc OS; hữu ích hơn tên CPU khi chạy qua cơ chế tương thích.
[System.Runtime.InteropServices.RuntimeInformation]::OSArchitecture
Get-CimInstance Win32_OperatingSystem | Select-Object Caption, Version, OSArchitecture
```

**Linux:**

```bash
uname -s
uname -m
cat /etc/os-release
ldd --version
```

`uname -m` thường trả `x86_64` hoặc `aarch64`. Lệnh `ldd --version` giúp kiểm tra libc nhưng cách hiển thị khác nhau giữa glibc và musl. Nếu đang ở container, chạy lệnh **bên trong container**, vì kiến trúc host và nền userland có thể khác.

**macOS:**

```bash
uname -m
sw_vers
```

Mac Apple Silicon thường dùng `arm64`. Trình Terminal chạy bằng Rosetta có thể khiến thông tin tiến trình khác với phần cứng; xác định ứng dụng có chạy qua giả lập hay không trước khi tải gói `x64`. Ưu tiên bản `AArch64` khi chạy native trên Apple Silicon.

**Hai nhầm lẫn phổ biến:**

- **Windows trên ARM** vẫn là Windows, không trở thành Linux AArch64. Khả năng chạy ứng dụng x64 qua giả lập không đảm bảo hiệu năng hoặc khả năng tương thích của JVM, agent và thư viện native; ưu tiên bản native được nhà cung cấp công bố.
- **WSL2** chạy môi trường Linux riêng. JDK cài trong WSL phải là **gói Linux** theo kiến trúc môi trường WSL, không phải gói Windows; ngược lại, `JAVA_HOME` của Windows không tự biến thành JDK Linux.

Với CPU khác như POWER, s390x, RISC-V hoặc ARM32, phải tra **bảng build của chính nhà cung cấp và đúng nhánh JDK 24**. Không suy từ việc OpenJDK có cổng cho kiến trúc đó rằng một nhà cung cấp nhất định có tệp JDK 24 sẵn dùng.

## 4. Quy trình chọn và kiểm chứng bộ cài

```mermaid
flowchart TD
    A["Xác định mục đích"] --> B{"Cần chạy đúng Java 24?"}
    B -- "Không" --> C["Chọn JDK còn được hỗ trợ (ưu tiên LTS)"]
    B -- "Có" --> D["Ghi OS + phiên bản + CPU + libc/container"]
    D --> E["Chọn distribution và kiểm tra lịch hỗ trợ"]
    E --> F{"Có binary đúng tổ hợp?"}
    F -- "Không" --> G["Chọn bản phân phối khác có gói phù hợp hoặc đổi môi trường thử nghiệm"]
    F -- "Có" --> H["Tải đúng bản dựng từ nguồn chính thức"]
    H --> I["Kiểm tra SHA-256/chữ ký và giấy phép"]
    I --> J["Cài song song, pin version, xác nhận java/javac"]
    J --> K["Chạy build + test trên đúng OS/CPU mục tiêu"]
```

**Bước 1 – Lập hồ sơ mục tiêu.** Ví dụ: `Ubuntu 24.04 LTS x86_64 dùng glibc`, `macOS Apple Silicon arm64` hoặc `Windows 11 x64`; thêm thông tin phiên bản image Docker, yêu cầu thư viện JNI, chính sách bản vá và giới hạn giấy phép.

**Bước 2 – Tra đồng thời ba nguồn:** (a) trang tải/tài liệu tương thích của **đúng nhánh 24**, (b) lịch bảo trì/EOL của distribution, (c) trang checksum/chữ ký cho gói định tải. Bảng “supported platforms” hiện tại của nhà cung cấp có thể mặc định hiển thị các nhánh Java mới; cần kiểm tra bộ lọc phiên bản.

**Bước 3 – Ưu tiên một bản dựng xác định.** Chẳng hạn bản `24.0.2` được Oracle lưu trong archive; giữ lại tên tệp, URL nguồn, mã SHA-256 và thời điểm tải để truy vết. Không coi `24` là một version lock đủ chính xác cho CI hoặc thử nghiệm hồi quy.

**Bước 4 – Xác thực tải xuống.** So sánh mã SHA-256 tính cục bộ với **mã do chính nhà cung cấp công bố cho đúng tệp**:

```bash
# Linux
sha256sum ten-goi-jdk-da-tai.tar.gz

# macOS
shasum -a 256 ten-goi-jdk-da-tai.tar.gz
```

```powershell
# Windows PowerShell
Get-FileHash -Algorithm SHA256 .\ten-goi-jdk-da-tai.zip
```

Chỉ đối chiếu với checksum lấy từ website chính thức; khi nhà cung cấp phát hành chữ ký và khóa công khai, kiểm tra chữ ký theo hướng dẫn của họ.

**Bước 5 – Cài vào nơi có thể quản lý phiên bản.** Các gói archive thường cho phép cài song song nhiều JDK; gói `.msi`, `.deb`, `.rpm` có thể thay đổi lựa chọn `java` mặc định hoặc đăng ký `alternatives`. Kiểm tra tác động trước khi dùng trên máy phát triển chung.

### Ví dụ cấu hình tạm thời, không thay đổi JDK toàn hệ thống

**Linux (Bash), sau khi giải nén archive thành một thư mục JDK 24.0.2:**

```bash
export JAVA_HOME="$HOME/jdks/jdk-24.0.2"
export PATH="$JAVA_HOME/bin:$PATH"
"$JAVA_HOME/bin/java" -version
"$JAVA_HOME/bin/javac" -version
```

Thay đường dẫn trên bằng **đường dẫn thực tế** sau khi giải nén. Với macOS, nếu đã cài qua gói `.dmg` và JDK được đăng ký với hệ thống:

```bash
export JAVA_HOME="$(/usr/libexec/java_home -v 24)"
export PATH="$JAVA_HOME/bin:$PATH"
java -version
javac -version
```

**Windows (PowerShell), sau khi giải nén `.zip` vào thư mục đã chọn:**

```powershell
$env:JAVA_HOME = 'C:\JDKs\jdk-24.0.2'
$env:Path = "$env:JAVA_HOME\bin;$env:Path"
& "$env:JAVA_HOME\bin\java.exe" -version
& "$env:JAVA_HOME\bin\javac.exe" -version
```

Các lệnh chỉ áp dụng trong **phiên shell hiện tại**. Tránh tự sửa `JAVA_HOME` của toàn hệ thống khi chỉ cần kiểm thử một dự án.

## 5. Xác nhận đang dùng đúng JDK, đúng nhà cung cấp và đúng kiến trúc

Ngay sau cài đặt, kiểm tra **cả Java runtime lẫn compiler**:

```text
java -version
javac -version
java -XshowSettings:properties -version
```

Trong phần `-XshowSettings:properties`, xem ít nhất:

- `java.version`: xác nhận thuộc nhánh `24` và patch mong muốn.
- `java.vendor`, `java.vendor.version` (nếu có): nhận diện bản dựng/nhà cung cấp.
- `java.home`: đường dẫn JDK thực sự đang chạy.
- `os.name`, `os.arch`: OS/kiến trúc mà JVM nhìn thấy; kiểm tra thêm thông tin host nếu dùng giả lập.

Trên Linux/macOS dùng `command -v java` và `command -v javac`; trên Windows dùng `Get-Command java` và `Get-Command javac` để tìm lệnh đang được `PATH` ưu tiên. **`java -version` trả 24 nhưng `javac -version` trả 25** là dấu hiệu môi trường đang trộn phiên bản.

Có thể kiểm tra một ví dụ tối thiểu khi muốn xác minh build và runtime đều là 24:

```java
// CheckJdk.java
public class CheckJdk {
    public static void main(String[] args) {
        System.out.println("Java feature = " + Runtime.version().feature());
        System.out.println("Vendor = " + System.getProperty("java.vendor"));
        System.out.println("OS/arch = " + System.getProperty("os.name")
                + "/" + System.getProperty("os.arch"));
    }
}
```

```text
javac --release 24 CheckJdk.java
java CheckJdk
```

Khi đang chạy đúng JDK 24, dòng đầu phải in `Java feature = 24`. Tùy chọn `--release 24` giới hạn API và mức ngôn ngữ trong quá trình biên dịch; **nó không tự chứng minh JVM runtime là 24**, vì JVM mới hơn cũng có thể chạy lớp biên dịch cho Java 24. Nếu phải thử tính năng `preview` của chính JDK 24, cần đúng JDK và các cờ `--enable-preview` tương ứng; không xem preview là hợp đồng API ổn định.

## 6. Tích hợp IDE, Maven, Gradle và container

### Build tool không tự động dùng cùng JDK với shell

Một dự án có thể đồng thời có JDK của IDE, JDK chạy Maven/Gradle, JDK để biên dịch và JDK chạy kiểm thử. Trong môi trường dùng nhiều phiên bản, nên cấu hình rõ từng vai trò.

- **Gradle:** Bảng tương thích chính thức ghi **Java 24 được hỗ trợ cho cả toolchain và chạy Gradle từ Gradle 8.14 trở lên**. Dùng Gradle Wrapper của dự án, kiểm tra `./gradlew -version` (hoặc `gradlew.bat -version` trên Windows) và `./gradlew -q javaToolchains`. Với `build.gradle.kts` có thể yêu cầu:

  ```kotlin
  java {
      toolchain {
          languageVersion = JavaLanguageVersion.of(24)
      }
  }
  ```

  Cấu hình toolchain chọn JDK để biên dịch/test khi task hỗ trợ; nó không đảm bảo mọi plugin bên thứ ba tương thích hay thay đổi JDK chạy daemon. Tham khảo [Gradle Java compatibility matrix](https://docs.gradle.org/current/userguide/compatibility.html).

- **Maven:** Kiểm tra `mvn -version` để biết Maven thực sự chạy trên JVM nào; với nhiều JDK, sử dụng **Maven Toolchains** và cấu hình plugin compiler/test để tránh vô tình biên dịch bằng một JDK khác. `maven.compiler.release=24` chỉ thiết lập đích biên dịch khi compiler hỗ trợ; kiểm thử vẫn phải chạy trên đúng runtime. Xem [Maven Compiler Plugin](https://maven.apache.org/plugins/maven-compiler-plugin/) và [Maven Toolchains Plugin](https://maven.apache.org/plugins/maven-toolchains-plugin/).
- **IDE:** Chọn đúng **Project SDK**, JDK của build tool, ngôn ngữ dự án và JDK chạy run configuration; cài JDK 24 vào máy không đồng nghĩa IDE sẽ tự chọn nó.

### Container và CI

`linux/amd64` và `linux/arm64` là hai nền tảng khác nhau. Khi xây image đa kiến trúc, kiểm tra cả **manifest của image**, JDK thực có bên trong từng nền tảng và phụ thuộc native của ứng dụng. Ghim **distribution + Java update + image digest** khi cần kết quả tái lập; tránh tag động như `latest` cho thí nghiệm Java 24. Đối với hệ thống production, chọn image dựa trên JDK còn bảo trì và được cập nhật bản vá định kỳ.

Không dùng gói JDK Linux glibc trực tiếp cho Alpine musl chỉ vì đều có nhãn `amd64`/`arm64`; hãy chọn bản dựng được nhà cung cấp công bố tương thích với Alpine/musl hoặc thay đổi base image. Các tác vụ CI dùng JDK 24 nên được giới hạn cho test tương thích và ghi rõ rủi ro của runtime hết hỗ trợ.

## 7. Ví dụ quyết định trong dự án thực tế

**Tình huống A – MacBook Apple Silicon, học Stream Gatherers và Class-File API.** Nếu cần đối chiếu hành vi Java 24, dùng bản dựng `macOS AArch64` từ kho chính thức, cấu hình riêng trong IDE và lưu thông tin `java -version`. Nếu chỉ muốn xây ứng dụng mới dùng API chuẩn đã tồn tại trên một JDK LTS còn được hỗ trợ, ưu tiên nhánh LTS và kiểm tra API theo phiên bản đích.

**Tình huống B – Dịch vụ container Linux x64, từng chạy Java 24.** Ghi chính xác bản phân phối, bản vá cuối đã cài, base image, glibc/musl và thư viện native. Lập kế hoạch nâng lên một nhánh đang được bảo trì, chạy unit/integration/load test, kiểm tra hành vi virtual threads và các provider bảo mật. Không giữ Java 24 cho production chỉ vì bản nhị phân vẫn chạy được.

**Tình huống C – Máy Windows 11 ARM64, yêu cầu tái hiện Oracle JDK 24.** Kho Oracle JDK 24.0.2 không liệt kê bản Windows ARM64 native. Xác định có thể dùng môi trường **x64 thực hoặc ảo hóa tương thích** để tái hiện chính xác hay phải chọn bản phân phối khác có hỗ trợ ARM64 Windows đã được chứng thực. Không coi bản Oracle `windows-x64` là gói ARM64 native.

**Tình huống D – Linux AArch64 cần gói `.deb`.** Kho Oracle JDK 24.0.2 liệt kê `.tar.gz` và `.rpm` cho Linux AArch64, không liệt kê `.deb`. Có thể dùng archive tại thư mục riêng khi đáp ứng yêu cầu thư viện hệ thống, hoặc tra distribution khác có gói phù hợp; không cài ép một `.deb` x64.

## 8. Sự cố thường gặp và cách định vị

| Triệu chứng | Nguyên nhân cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| `java -version` không phải 24 | `PATH`, `JAVA_HOME`, shim hoặc `alternatives` ưu tiên JDK khác | Chạy trực tiếp `$JAVA_HOME/bin/java` (PowerShell: đường dẫn `java.exe` đầy đủ), kiểm tra nguồn lệnh và cấu hình IDE |
| `Exec format error` hoặc không chạy được binary | Sai OS/CPU, ví dụ tải Linux x64 cho máy ARM64 | Xem tên gói, `uname -m`, loại image/container và bảng binary của vendor |
| Lỗi `GLIBC_... not found` hay linker trên Alpine | Khác yêu cầu libc hoặc phiên bản thư viện hệ thống | Đối chiếu ABI/runtime requirements; dùng image/binary tương thích |
| `UnsupportedClassVersionError` | Runtime cũ hơn mức class file đã biên dịch | Đối chiếu compiler, `--release`, JDK chạy test/deploy; không chỉ sửa `PATH` ở shell phát triển |
| Build thành công nhưng test/production lỗi native hoặc TLS | JDK/CPU khác nhau; JNI, agent, provider, thuật toán bảo mật phụ thuộc nền tảng | Chạy integration test trên đúng OS/CPU/JDK vendor, kiểm tra logs và thư viện native |
| Không còn gói Java 24 trong trình quản lý gói | Nhánh non-LTS đã EOL hoặc repo hiện tại chỉ phục vụ bản được hỗ trợ | Với bài lab, dùng archive chính thức có checksum; với production, nâng lên JDK đang bảo trì |
| Gradle không chạy bằng JDK 24 | Wrapper Gradle quá cũ hoặc daemon khác toolchain | Dùng Gradle **8.14+** nếu chạy daemon trên Java 24; xác minh output `-version` và toolchain |

## 9. Danh sách kiểm tra trước khi sử dụng

- [ ] Mục đích dùng JDK 24 đã được giải thích (tái hiện/kiểm thử cụ thể), hoặc đã chọn JDK LTS còn được bảo trì.
- [ ] Đã biết OS, phiên bản OS, CPU thực, môi trường container và libc nếu dùng Linux.
- [ ] Đã tìm thấy **tệp JDK 24 chính thức đúng OS/CPU**, không suy từ khả năng hỗ trợ của phiên bản Java khác.
- [ ] Đã xác nhận **nhà cung cấp, giấy phép, vòng đời hỗ trợ** và hash/chữ ký bản tải xuống.
- [ ] `java`, `javac`, IDE và build tool chọn đúng phiên bản cần thử.
- [ ] Build, unit test và integration test chạy trên hệ tương đương môi trường đích.
- [ ] Nếu đây là kiểm thử với JDK đã EOL, môi trường thử nghiệm được cô lập và có kế hoạch chuyển sang bản JDK còn được cập nhật.

## Nguồn tham khảo chính thức

1. [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — vòng đời Java SE, phân biệt nhánh LTS và non-LTS.
2. [Oracle Java SE 24 Archive Downloads](https://www.oracle.com/java/technologies/javase/jdk24-archive-downloads.html) — các gói Oracle JDK 24.0.2 theo OS/kiến trúc, checksum, cảnh báo khi sử dụng bản lưu trữ.
3. [Oracle JDK 24 Installation Guide](https://docs.oracle.com/en/java/javase/24/install/) — hướng dẫn cho Windows, macOS, Linux.
4. [Oracle JDK Licensing FAQ](https://www.oracle.com/java/technologies/javase/jdk-faqs.html) — phân biệt NFTC và GPLv2 + Classpath Exception.
5. [Adoptium Temurin Support](https://adoptium.net/support/) và [Supported Platforms](https://adoptium.net/supported-platforms) — lịch EOSL và cách tra tính tương thích theo nền tảng.
6. [Amazon Corretto FAQ](https://aws.amazon.com/corretto/faqs/) và [Azul Java Versions](https://www.azul.com/glossary/java-versions/) — vòng đời của các bản phân phối khác.
7. [Gradle Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html) — mức hỗ trợ Java 24 của Gradle.
8. [Oracle JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24all-relnotes.html) — trạng thái các tính năng Java 24.

> **Nguyên tắc áp dụng:** Luôn kiểm tra bản dựng, chứng nhận hệ điều hành và lịch hỗ trợ do nhà cung cấp công bố trước khi triển khai; một bảng từ thời điểm Java 24 mới ra mắt không đủ để kết luận hệ thống vẫn được cập nhật an toàn vào năm 2026.
