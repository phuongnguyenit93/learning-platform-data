# Giới hạn tương thích nền tảng và cấu hình image được liên kết

> **Module:** `JAVA_VERSION_JAVA24` · **Chương:** Liên kết runtime image.
>
> **Mục tiêu:** hiểu vì sao runtime image do `jlink` tạo ra phụ thuộc hệ điều hành, kiến trúc CPU, JDK và tập module; phân biệt hỗ trợ *linking without JMODs* của JDK 24 với khả năng cross-link; lựa chọn cấu hình image, kiểm thử và nâng cấp phù hợp trên những bản JDK hiện hành.

**Thông tin còn áp dụng đến 29/11/2026:** JDK 24 đưa vào **JEP 493 — Linking Run-Time Images without JMODs**, cho phép một JDK được **build sẵn với khả năng đặc biệt** để `jlink` tạo custom runtime images ngay từ nội dung runtime của JDK, không cần bộ `jmods` cài kèm. Khả năng này **không mặc định được bật ở tất cả bản phân phối JDK**; chẳng hạn Eclipse Temurin bật từ bản Temurin 24. Cách `jlink` chọn module, giới hạn hệ điều hành/kiến trúc và yêu cầu kiểm thử vẫn có hiệu lực với JDK 25–27. **Từ JDK 26, cross-linking còn bị kiểm tra chặt hơn: module nền tảng phải khớp phiên bản và vendor với `jlink` đang dùng.**

Một runtime image Java chứa **JVM và các thư viện native theo nền tảng đích**. Nó **không phải JAR thuần Java có thể mang qua mọi hệ điều hành**, cũng **không phải native executable tạo bằng GraalVM Native Image**. Mục đích của bài là chọn được image đúng **target**, không chỉ làm cho lệnh `jlink` thành công.

## 1. Runtime image là gì và tại sao phải liên kết?

`jlink` là công cụ chuẩn của JDK để lắp ráp một runtime từ **tập module được chọn và các phụ thuộc của chúng**, thay vì phân phối toàn bộ JDK cho ứng dụng. Image thường có cấu trúc tương tự:

```text
custom-runtime/
├── bin/
│   └── java            # hoặc java.exe trên Windows
├── conf/
├── lib/                # JVM, thư viện native, modules image, cấu hình
├── legal/
└── release             # metadata runtime
```

Nếu được yêu cầu, nó có thể chứa **module ứng dụng** và launcher riêng. Runtime được tạo vẫn thực thi bytecode qua JVM, sử dụng class loading, JIT và GC như một Java runtime tương thích. `jlink` **không biên dịch application bytecode thành một chương trình native độc lập**.

```text
Module descriptors + module-path + JDK modules đích
                         │
                  jlink resolution
                         │
                  + plugins liên kết
                         │
             Runtime image cho OS/arch cụ thể
                         │
              bin/java + native libraries
                         │
              chạy ứng dụng trên nền tảng đích
```

Các lợi ích thường được kỳ vọng là giảm dung lượng phân phối, giảm bề mặt thành phần không cần thiết và quản lý nhất quán môi trường runtime. **Không có cam kết** mọi ứng dụng sẽ giảm startup hoặc bộ nhớ theo một tỷ lệ nhất định; cần đo kết quả với module set thực tế.

## 2. Phân biệt JDK, JMOD, module và JEP 493

| Thuật ngữ | Vai trò | Có thể thiếu trong bản JDK không? |
| --- | --- | --- |
| **JDK** | Có compiler, các tool và một runtime Java | Là nguồn để chạy `jlink` |
| **JMOD** (`.jmod`) | Gói chứa module JDK, bao gồm bytecode, tài nguyên và thành phần native thích hợp | **Có**: JDK bật JEP 493 có thể không phát hành kèm bộ JMODs |
| **Module ứng dụng** | Module có `module-info.class`, tập packages và các `requires` | Tùy ứng dụng, được đưa qua module path |
| **Runtime image** | Kết quả liên kết gồm JVM, các module đã chọn và dependency transitives | Không tự có toàn bộ tool của JDK |
| **JEP 493** | Cho phép `jlink` lấy module từ **runtime image của chính JDK** thay vì bắt buộc có JMODs | Phụ thuộc **cấu hình lúc build JDK**, không phải cờ runtime có thể bật tùy ý |

Trước JDK 24, workflow phổ biến lấy JDK platform modules từ `$JAVA_HOME/jmods`. **JEP 493 làm thay đổi giả định này**: một JDK phù hợp có thể liên kết được dù **không có thư mục `jmods`**. Mục tiêu giảm khoảng 25% kích thước **JDK distribution** trong JEP không đồng nghĩa mọi **custom runtime image** sẽ nhỏ hơn 25%; kết quả phụ thuộc vendor, phương thức đóng gói, module đã chọn và plugin.

### 2.1. Kiểm tra capability của đúng JDK đang dùng

```bash
java --version
jlink --version
jlink --help
```

Với JDK bật JEP 493, output `jlink --help` có thể hiển thị:

```text
Capabilities:
      Linking from run-time image enabled
```

Với bản build không bật, có thể hiển thị `disabled`. **Đọc output của tool thực tế**, không suy đoán chỉ từ chuỗi version “Java 24/25/27”. Vendor A và B có thể chọn cấu hình build khác nhau; ngay cả các sản phẩm cùng vendor cũng có thể phát hành các artifact có mục đích khác nhau.

Nếu dùng PowerShell để lọc:

```powershell
jlink --help | Select-String "Linking from run-time image"
```

Đây là kiểm tra **năng lực liên kết của tool/JDK**, không phải kiểm tra runtime image đã tạo có chạy được trên target hay không.

### 2.2. Không nhất thiết phải có thư mục `jmods`

- **Bản JDK có JMODs**: `jlink` có thể đọc module đóng gói từ đó như trước.
- **Bản JDK không có JMODs nhưng báo capability enabled**: `jlink` có thể đọc module nền tảng từ runtime image hiện tại của JDK.
- **Không có cả JMODs lẫn capability phù hợp**: không nên kỳ vọng liên kết các platform modules thành công; phải dùng JDK/toolchain khác hoặc bộ module JMOD tương thích đúng yêu cầu.

**Không tạo một thư mục `jmods` rỗng để “sửa lỗi”**: nó không cung cấp JVM native libraries hay module data để liên kết. Nếu cần JMODs cho target khác nền tảng, lấy chúng từ **artifact JDK target có nguồn gốc rõ ràng**, không copy thủ công các file `.class` của JDK này sang bản khác.

## 3. Giới hạn số một: runtime image gắn với hệ điều hành và kiến trúc

Một `.jar` dùng Java bytecode có thể chạy trên nhiều nền tảng có JVM thích hợp. **Runtime image** lại chứa executable và thư viện native của JVM nên phụ thuộc:

- **OS**: Windows, Linux, macOS, v.v.
- **CPU architecture**: x86_64/amd64, aarch64/arm64, v.v.
- **ABI / thư viện hệ thống**: ví dụ bản Linux gắn với glibc không được mặc nhiên coi là chạy trên image nền Alpine/musl; phiên bản thư viện hệ thống và native dependencies cũng quan trọng.
- **JDK implementation, vendor, build và cập nhật bảo mật**: xác định binary/runtime được dùng để tạo image.
- **Ứng dụng và các native dependencies riêng**: JNI, agent, driver, codec, cryptography provider và các thư viện phụ thuộc OS.

| Image đã liên kết | Máy chạy | Kết luận |
| --- | --- | --- |
| Linux x86_64 với thư viện native phù hợp | Linux x86_64 có ABI compatible | **Có thể chạy**; vẫn cần test và dependency hệ thống |
| Linux x86_64 | Windows x86_64 | **Không**: khác OS |
| Linux x86_64 | Linux arm64 | **Không** nếu không có cơ chế mô phỏng/biên dịch lại phù hợp |
| Windows x86_64 | Windows x86_64 phù hợp | **Có thể chạy**, còn phụ thuộc DLL, môi trường và chính sách bảo mật |
| macOS arm64 | macOS x86_64 | Không mặc định; phải kiểm tra binary/khả năng tương thích thực tế |
| Linux glibc x86_64 | Linux musl x86_64 | **Không được mặc nhiên coi là compatible**, dù cùng CPU |

**Điểm mấu chốt:** cùng Java major version hoặc cùng CPU **không đủ** để bảo đảm binary runtime image chạy đúng. Những thành phần như `libjvm.so`, `java.exe`, `libjli`, `libnio` và native providers thuộc **target runtime**, không do Java bytecode tự cung cấp.

### 3.1. `--endian` không phải cờ chọn hệ điều hành

`jlink --endian little|big` chọn thứ tự byte cho phần image được tạo theo hợp đồng plugin. Nó **không** làm `jlink` chuyển:

- executable ELF thành PE/`.exe` của Windows;
- thư viện Linux `.so` thành Windows `.dll`;
- binary x86_64 thành binary arm64;
- glibc thành musl;
- thư viện native của vendor A thành vendor B.

Việc xây một image **cho platform khác** cần có **các module và native resources đúng target**. Không thể tạo Windows runtime chỉ bằng việc chạy `jlink --endian little` trên bộ JDK Linux.

## 4. Giới hạn số hai: JMOD-less không đồng nghĩa tự cross-link

JEP 493 giúp một bản JDK tạo runtime **cho chính platform được đóng gói trong JDK đó**, không tự sinh những native components của platform khác.

```text
Máy build Linux x86_64
     │
     ├── JDK Linux x86_64, linkable-runtime enabled
     │      └── jlink đọc module từ JDK runtime hiện có
     │             └── image Linux x86_64        [đúng]
     │
     └── Muốn image Windows x86_64?
            ├── Cần module/JMOD resources target Windows x86_64
            ├── Cần jlink/toolchain tương thích version + vendor
            └── Test trên Windows x86_64        [bắt buộc]
```

**Cross-linking** là dùng `jlink` trên host này nhưng lấy **JDK platform modules của target khác** để tạo image. `jlink` có thể làm việc đó khi có **JMODs target** phù hợp. Image không thể chạy native trên host nếu OS/arch khác (ví dụ `java.exe` không chạy trên Linux thông thường).

### 4.1. Ví dụ cross-link có điều kiện, không phải lệnh dùng mọi nơi

Giả sử host là Linux, đã cài `jlink` thích hợp, và có thư mục `/opt/target-windows-jmods` chứa **JMODs Windows x86_64 cùng vendor và đúng bản JDK**. Module ứng dụng `com.example.runtime` đã được biên dịch trong `mods/`.

```bash
# Chỉ dùng khi đã có JMODs target Windows x86_64 phù hợp.
jlink \
  --module-path "/opt/target-windows-jmods:mods" \
  --add-modules com.example.runtime \
  --launcher app=com.example.runtime/com.example.runtime.Main \
  --output image-windows-x64
```

Sau khi liên kết, image này dự kiến chứa `bin/java.exe` và `bin/app.bat` theo cơ chế launcher tương ứng; hãy kiểm tra nội dung `bin/`. **Không chạy `image-windows-x64/bin/java.exe` trực tiếp trên máy Linux** để “test tương thích”; đưa artifact sang CI runner hoặc máy đích Windows x86_64.

Trên **JDK 26 trở lên**, release notes Oracle cho biết khi cross-link, **các module tiêu chuẩn và JDK phải khớp chính xác version và vendor với `jlink` đang chạy**. Không trộn JMODs Windows của vendor B, update `26.0.V` với tool `jlink` vendor A, update `26.0.U`, rồi dựa vào khả năng chúng “cùng Java 26”. Với ứng dụng nhắm JDK 27, áp dụng nguyên tắc này ngay cả khi một phép thử cục bộ dường như cho kết quả tốt.

### 4.2. Khi nào nên ưu tiên build trên target?

Nếu pipeline triển khai **Linux amd64, Linux arm64 và Windows x64**, chiến lược đơn giản, dễ xác minh là:

1. Có build runner (hoặc môi trường build đáng tin cậy) cho **mỗi OS/architecture/ABI**.
2. Cài đúng JDK vendor/update đã chọn cho target.
3. Chạy `jlink` ngay trên target platform.
4. Smoke test bằng **`bin/java` trong image mới** trước khi đóng gói.
5. Gắn nhãn artifact rõ ràng theo OS, arch, ABI và JDK.

Cross-linking hữu ích khi thật sự có nhu cầu tập trung build và sở hữu target JMODs cùng toolchain tương thích. Nó có thêm rủi ro về artifact/versioning, vì vậy không nhất thiết là mặc định tối ưu của mọi CI/CD.

## 5. Giới hạn số ba: lựa chọn module quyết định chức năng runtime

`jlink --add-modules` chọn **root modules** và tự giải quyết các `requires` transitive theo JPMS. Nhưng một tập module đủ để **link** chưa chắc đủ để **mọi feature** trong ứng dụng hoạt động.

Ví dụ:

- `java.base` luôn được cần tới nhưng không bao hàm `java.sql`, `java.net.http` hoặc `java.desktop`.
- Driver và providers được tìm bằng `ServiceLoader` có thể cần module provider riêng.
- Bộ mã hóa ký tự mở rộng có thể cần `jdk.charsets`.
- Dữ liệu locale nâng cao có thể cần `jdk.localedata`.
- Khả năng kết nối TLS/cipher, logging, JFR, management và các service provider có thể thay đổi theo tập module được chọn.
- Reflective loading, plugin discovery và các class được nạp theo cấu hình lúc chạy có thể không được xác định đầy đủ bởi static dependencies.

| Nhu cầu | Câu hỏi trước khi đóng image | Kiểm thử tương ứng |
| --- | --- | --- |
| HTTP client | Có module `java.net.http` không? | Gửi request HTTPS với CA/truststore mục tiêu |
| JDBC | `java.sql` và provider/driver được triển khai ở đâu? | Kết nối database thật, qua connection pool |
| Charset | Có cần `jdk.charsets` không? | Đọc/ghi với những charset nghiệp vụ sử dụng |
| Locale | Có cần `jdk.localedata` và ngôn ngữ cụ thể không? | Format ngày/tiền/tên vùng |
| Security providers | Provider thực tế có trong module graph không? | Khởi tạo thuật toán được yêu cầu và TLS handshake |
| Observability | Có cần `jdk.jfr`, `jdk.management` hoặc agent hỗ trợ? | Kiểm tra recording/metrics/tracing trong môi trường target |
| Native I/O | Driver, JNI, native library có cùng target OS/ABI? | Chạy tích hợp trên target, không chỉ unit test |

### 5.1. `--bind-services` và provider modules

Theo tài liệu `jlink`, `--bind-services` giúp liên kết thêm các service provider modules và dependencies. **Tuy nhiên, nó có thể làm image lớn lên** và trong chế độ JMOD-less có giới hạn đặc biệt đối với `jdk.jlink` (xem mục 7).

```bash
# Xem provider được jlink nhận biết cho một service cụ thể.
jlink --suggest-providers java.security.Provider

# Chỉ dùng --bind-services khi đã đánh giá module được bổ sung.
jlink --add-modules java.base --bind-services --output image-with-providers
```

Ví dụ trên là **minh họa tùy chọn**, không phải cấu hình production mặc định. Thực tế nên xác định những provider cần thiết, chọn module tường minh hoặc đánh giá kết quả `--bind-services`. Tránh xử lý mọi lỗi `ClassNotFoundException` bằng `--add-modules ALL-MODULE-PATH` vì làm mất lợi ích tối giản và chưa chắc giải quyết được third-party dependencies.

### 5.2. `jdeps` là điểm bắt đầu, không phải lời chứng minh tuyệt đối

```bash
# Ví dụ phân tích dependency module của application JAR.
jdeps --print-module-deps --recursive app.jar
```

`jdeps` giúp thống kê các phụ thuộc quan sát được từ bytecode, nhưng **có thể bỏ sót reflection, các tên class trong cấu hình, plugin/service provider được load động và thư viện native**. Nếu có external JAR dependencies, phải cung cấp module/class path phù hợp khi phân tích, thay vì kết luận `jdeps` trả ít module là runtime chắc chắn đủ.

Với ứng dụng modular, `module-info.java` nên khai báo dependency tường minh. Tích hợp framework classpath phức tạp có thể dùng `jlink` để tạo **runtime gồm JDK modules**, rồi phân phối application JAR ngoài image; không cần cố link mọi automatic module vào image (bản thân `jlink` không hỗ trợ link automatic modules như những explicit modules).

## 6. Thực hành JDK 24: tạo image đơn giản và xác minh

Ví dụ một ứng dụng modular nhỏ, **không cần tính năng preview**, chạy được trên JDK 24+.

### 6.1. Mã nguồn

Cấu trúc thư mục:

```text
src/
└── com.example.runtime/
    ├── module-info.java
    └── com/example/runtime/Main.java
```

`src/com.example.runtime/module-info.java`:

```java
module com.example.runtime {
    requires java.logging;
}
```

`src/com.example.runtime/com/example/runtime/Main.java`:

```java
package com.example.runtime;

import java.util.logging.Logger;

public class Main {
    public static void main(String[] args) {
        Logger.getLogger(Main.class.getName()).info("Runtime image ready");
        System.out.println("Java: " + System.getProperty("java.version"));
        System.out.println("OS: " + System.getProperty("os.name"));
    }
}
```

### 6.2. Biên dịch và liên kết trên cùng platform

Các lệnh bash dưới đây chạy trên một máy đã cài **JDK 24**. Chúng tạo file ngoài phạm vi tài liệu bài học nếu người học tự thực hành; **không phải lệnh worker tự chạy trong repository**.

```bash
javac --release 24 \
  -d mods/com.example.runtime \
  src/com.example.runtime/module-info.java \
  src/com.example.runtime/com/example/runtime/Main.java

# Dùng JDK mà jlink có quyền truy cập platform modules
# từ JMODs hoặc từ runtime image theo JEP 493.
jlink \
  --module-path mods \
  --add-modules com.example.runtime \
  --launcher app=com.example.runtime/com.example.runtime.Main \
  --no-man-pages \
  --no-header-files \
  --output image-local
```

Khi `--module-path mods` không chứa các Java platform modules, `jlink` cần được cung cấp chúng bằng **bộ JDK đi kèm phù hợp** (JMODs hoặc runtime linking capability). Nếu gặp lỗi không giải quyết được `java.base`, cần kiểm tra **JDK distribution + capability**, không mặc nhiên coi `module-info.java` sai.

### 6.3. Kiểm chứng image mới

Trên Linux/macOS:

```bash
image-local/bin/java --version
image-local/bin/java --list-modules
image-local/bin/java -m com.example.runtime/com.example.runtime.Main
image-local/bin/app
```

Trên Windows dùng launcher trong `image-local\bin\`, ví dụ:

```powershell
.\image-local\bin\java.exe --version
.\image-local\bin\java.exe --list-modules
.\image-local\bin\java.exe -m com.example.runtime/com.example.runtime.Main
```

Cần thấy `com.example.runtime`, `java.logging` và `java.base` trong danh sách module của image; version/OS phải khớp binary mục tiêu. Chạy ứng dụng ngay từ `bin/java` của image cho phép kiểm thử **runtime thực sự được phân phối**, thay vì vô tình dùng `java` toàn cục trên máy dev.

**Giải thích phụ thuộc:** module `com.example.runtime` `requires java.logging`; `java.base` được mọi module đọc ngầm. `jlink` lấy các module cần thiết theo graph, nên không yêu cầu thêm thủ công mọi module transitives.

## 7. Hạn chế riêng của chế độ liên kết từ runtime image (JEP 493)

### 7.1. Không giả định `jdk.jlink` có thể được liên kết vào output

Với **JDK không có packaged JMODs** nhưng hỗ trợ link từ runtime image, chính module `jdk.jlink` của JDK chứa dữ liệu phụ trợ để liên kết từ runtime hiện tại. Thiết kế **không hỗ trợ tự đóng gói `jdk.jlink` vào runtime image đầu ra để tiếp tục link lặp lại nhiều vòng**.

Một thao tác kéo `jdk.jlink` vào image có thể gặp lỗi tương tự:

```text
This JDK does not contain packaged modules and cannot be used
to create another image with the jdk.jlink module
```

Đây là hạn chế của **kiểu JDK build và tập module**, không phải vì mọi bản Java 24 không hỗ trợ `jlink`. Các lần liên kết tiếp theo nên dùng **JDK gốc phù hợp**, không kỳ vọng image tối giản vừa tạo có đủ linker/module data.

### 7.2. `ALL-MODULE-PATH` không phải cách thay thế module design

Trong các bản JDK bật JEP 493, lệnh:

```bash
jlink --add-modules ALL-MODULE-PATH --output image-all
```

có thể bị từ chối nếu không chỉ định `--module-path` theo quy tắc tool hiện hành. Một số hướng dẫn cũ giả định nó tự hiểu `$JAVA_HOME/jmods` ngay cả khi JDK **không còn thư mục này**.

**Cách bền vững:** chọn **root modules cần thiết** (vd. `java.base`, `java.logging`, module ứng dụng) và kiểm tra service providers. Nếu yêu cầu tạo gần đầy đủ JDK, cân nhắc dùng bản JDK distribution được hỗ trợ thay vì “custom image tối giản” chứa gần như toàn bộ modules.

### 7.3. Một lỗi `jpackage` lịch sử không nên sao chép workaround mãi

Ở những bản Temurin JDK 24 ban đầu, `jpackage` có thể gián tiếp thêm `jdk.jlink` khi liên kết service providers và gặp hạn chế trên. Theo Adoptium, lỗi **JDK-8345185** đã được sửa trong **JDK 24.0.2 (07/2025)**. Khi gặp lỗi tương tự ở công cụ mới:

1. Đọc version chính xác của JDK/`jpackage`.
2. Kiểm tra module graph thực tế bị kéo vào image.
3. Thử bản JDK đã có bản vá và release notes tương ứng.
4. Tránh biến một workaround dành cho **JDK 24.0.0/24.0.1** thành quy tắc lâu dài cho JDK 25–27.

## 8. Cấu hình tối ưu image: chọn theo mục đích, không theo thói quen

Các tùy chọn thường gặp:

| Tùy chọn `jlink` | Tác dụng | Rủi ro/điều kiện kiểm thử |
| --- | --- | --- |
| `--add-modules ...` | Chọn root modules | Thiếu module cho code path động |
| `--module-path ...` | Chọn nơi lấy module ứng dụng/target JMODs | Nhầm vendor, update hoặc OS/arch |
| `--bind-services` | Liên kết service provider modules | Image tăng kích thước; có thể kéo `jdk.jlink` trong JMOD-less mode |
| `--launcher name=module/main` | Tạo launcher ứng dụng | Tùy chọn JVM khi gọi launcher cần cấu hình đúng |
| `--strip-debug` | Bỏ debug information | Khó điều tra stack/production diagnostics nếu loại quá nhiều |
| `--no-header-files` | Bỏ header C/C++ khỏi runtime | Không phù hợp nếu image dùng để build native JNI |
| `--no-man-pages` | Bỏ man pages | Thường phù hợp cho runtime deployment |
| `--include-locales=vi,en` | Giữ locale data cụ thể | Cần thêm `jdk.localedata`, kiểm thử formatter |
| `--compress` | Nén resources trong runtime image | Đánh đổi dung lượng, thời gian giải nén và footprint |
| `--limit-modules` | Giới hạn universe of observable modules | Có thể khiến module/plugin dynamic không giải quyết được |

### 8.1. Đừng mang cú pháp nén của JDK 24 sang JDK 26–27 mà không kiểm tra

Theo manual `jlink` **JDK 24**, cú pháp hợp lệ gồm:

```bash
# Dành cho jlink của JDK 24:
jlink --add-modules java.base --compress=2 --output image-24
```

Trong **JDK 26** và tài liệu mới hơn, tùy chọn `--compress=zip-0` đến `zip-9` là dạng được khuyến nghị; các giá trị cũ `0`, `1`, `2` được đánh dấu **deprecated** và có thể bị bỏ ở tương lai.

```bash
# Dành cho jlink JDK 26+ có hỗ trợ cú pháp mới:
jlink --add-modules java.base --compress=zip-6 --output image-new
```

Không áp dụng `zip-6` cho mọi JDK 24 khi không biết phiên bản tool hỗ trợ; tương tự, không viết tutorial mới hướng JDK 27 với `--compress=2` làm cú pháp mặc định. Hãy kiểm tra `jlink --help` và `jlink --list-plugins` trong môi trường thực.

### 8.2. Locale và charset: ví dụ có kiểm soát

```bash
jlink \
  --add-modules java.base,jdk.localedata,jdk.charsets \
  --include-locales=vi,en \
  --no-man-pages \
  --output image-localized
```

Ví dụ cần JDK có các modules đó; runtime có thể lớn hơn image chỉ chứa `java.base`. Trong test, thử locale thực tế:

```java
var formatter = java.text.NumberFormat.getCurrencyInstance(
        java.util.Locale.forLanguageTag("vi-VN"));
System.out.println(formatter.format(123456.78));
```

**Đừng kết luận đã hỗ trợ tất cả locale chỉ từ một format test**, vì data và service provider có thể thay đổi theo JDK. Tối ưu footprint phải đi cùng **ma trận locale/charset theo nhu cầu sản phẩm**.

## 9. Tính tương thích Java version và preview ở image đầu ra

Runtime image mang **phiên bản JVM được liên kết**, không tự thay đổi quy tắc classfile compatibility:

- App build bằng `javac --release 24`, class version **68.0**, có thể chạy trên runtime image Java 24+ tương thích (với đầy đủ API/module).
- Bytecode **preview Java 24** (`68.65535`) chỉ được **JVM Java 24 với `--enable-preview`** nạp. Image Java 25/26/27 không thể tải marker preview 24 chỉ bằng việc thêm cờ preview của bản mới.
- Tính năng đã chuẩn hóa ở Java 25 vẫn cần **cập nhật source và biên dịch lại** nếu artifact Java 24 dùng class preview; `jlink` không “chữa” marker preview.
- Nếu app sử dụng **Stream Gatherers hoặc Class-File API chuẩn ở JDK 24**, image Java 21 không có API đó. Giảm major version trong file `.class` không tạo ra module/API còn thiếu.

Vì vậy khi build runtime image:

```text
Chọn runtime Java tối thiểu
        │
        ├── Compile --release đúng target
        ├── Kiểm tra preview/bytecode + dependency
        ├── Chọn JDK link đúng version/vendor/platform
        ├── Link và test module graph
        └── Test trực tiếp image/bin/java trên target OS/CPU
```

**Không nên** dùng `--enable-preview` để xử lý một lỗi thiếu module của `jlink`; đó là hai cơ chế hoàn toàn khác nhau.

## 10. Bảo mật và vận hành: runtime image không tự nhận bản vá

Theo tài liệu chính thức `jlink`, **người phát triển chịu trách nhiệm cập nhật custom runtime images**. Một image được tạo từ JDK 24.0.x sẽ không tự cập nhật JVM khi máy chủ cài JDK 25 hoặc JDK 27 bên ngoài. Các binary native và library trong image là **bản snapshot của JDK tại lúc liên kết**.

Quy trình vận hành nên lưu:

- Vendor, phiên bản **đầy đủ** (bao gồm update/build), OS, CPU arch, ABI/runtime base image.
- Danh sách module: xuất từ **`image/bin/java --list-modules`**.
- Source revision, checksum JAR và dependencies, checksum image.
- Plugin `jlink` đã bật, compression, service binding, locale/charset, JVM opts.
- Bản vá bảo mật cần áp dụng, lịch **rebuild image** theo cập nhật JDK.
- Kiểm thử tối thiểu và phương án rollback khi image mới thất bại.

Không nên giả định image nhỏ đồng nghĩa “an toàn hơn” theo một phép đo duy nhất: loại module không dùng giúp giảm một số thành phần triển khai, nhưng vẫn có JVM, native libs, cấu hình TLS, CA certificates và dependency cần được bảo trì.

### 10.1. Image tối giản vẫn có dependency ngoài JVM

Khi deploy trong container nhỏ, xác minh các dependency thực tế:

- Dynamic linker và C runtime phù hợp target Linux distribution.
- CA/truststore và chứng chỉ TLS cần thiết; thay đổi nguồn truststore phải được kiểm tra.
- File `tzdb`, locale data nếu ứng dụng dùng ngày giờ địa phương hay formatter.
- Native libraries từ JNI/FFM/driver; file permissions và khả năng nạp `System.loadLibrary`.
- Quyền của process, đường ghi logs/temp, file configs và environment variables.
- Agent/observability có được hỗ trợ trong runtime được rút gọn hay không.

Ví dụ một image Java có thể chạy `System.out.println("OK")` nhưng thất bại ở **TLS handshake hoặc JDBC connection** vì provider/CA/native dependency khác với môi trường phát triển. Đó là lý do phải test theo nghiệp vụ, không chỉ chạy `java --version`.

## 11. CI/CD đa nền tảng: thiết kế artifact theo target

Một pipeline mẫu:

```text
Mã nguồn + build đã khóa dependencies
                    │
          Compile + unit tests
                    │
             JDK / release policy
                    │
        ┌───────────┼───────────────┐
        │           │               │
  Linux amd64    Linux arm64     Windows amd64
  (glibc/musl?)  (glibc/musl?)    (Windows DLL?)
        │           │               │
    jlink JDK    jlink JDK       jlink JDK
    đúng target  đúng target     đúng target
        │           │               │
   Smoke test    Smoke test      Smoke test
   trên target   trên target     trên target
        │           │               │
        └───────────┼───────────────┘
             Lưu artifact có nhãn
             vendor + version + OS + arch
                    │
                Deploy + theo dõi
```

**Không chỉ gắn tag Docker image `--platform linux/arm64` là đủ** nếu JVM binary bên trong vẫn được tạo bằng x86_64. Build tooling phải thực sự sử dụng **target modules/native resources**. Cần test bằng runner/VM/container có môi trường target phù hợp.

Checklist trước phát hành:

1. `jlink --version`, `java --version`, `jlink --help` đã được lưu trong CI log?
2. Tập modules chính xác, không dùng `ALL-MODULE-PATH` để che thiếu dependency?
3. OS/architecture/ABI của image đúng target; nếu cross-link có đủ **target JMODs**?
4. JDK 26+ cross-link đã xác nhận **exact vendor + update version**?
5. Tất cả codec/charset/locale/provider/TLS/JDBC/observability cần thiết đã test?
6. Chạy `image/bin/java --list-modules` và smoke/integration test trên target?
7. Có JDK security-update policy để rebuild image kịp thời?
8. Có metadata, checksum, SBOM nếu tổ chức yêu cầu và quy trình rollback?
9. Có đo kích thước, startup, RSS/CPU trên image thật mà không đánh đồng chúng với JEP 493 build-size goal?
10. Đã kiểm tra license/legal files, file ownership và quyền khi đóng gói?

## 12. Cách chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `jlink` không tìm được `java.base` | Thiếu JMODs và JDK không bật/không truy cập được runtime-linking capability | Chọn JDK build phù hợp; kiểm tra `jlink --help`, module path |
| Image thiếu `java.sql`/service provider | Chọn root modules không đủ cho runtime path | Điều chỉnh `--add-modules`, kiểm tra `ServiceLoader`, chạy integration tests |
| `ALL-MODULE-PATH` báo cần `--module-path` | JDK JMOD-less và quy tắc mới của `jlink` | Định nghĩa root modules; nếu cần ALL-MODULE-PATH thật, chỉ định module path phù hợp |
| Không thể link image có `jdk.jlink` | Giới hạn JEP 493 từ JDK không có packaged modules | Không tạo multi-hop linker image; dùng JDK gốc |
| `jpackage` JDK 24 cũ bị lỗi do `jdk.jlink` | Bug đã được ghi nhận ở một số bản 24 ban đầu | Nâng lên bản đã sửa **24.0.2+** hoặc JDK được hỗ trợ |
| Link từ Linux sang Windows rồi không chạy được trên Linux | Image đúng là chứa runtime Windows | Kiểm thử bằng Windows target, không chạy binary Windows trên Linux |
| Cross-link bị từ chối trên JDK 26/27 | Target JMOD version/vendor không khớp `jlink` | Ghép chính xác vendor/update/build tương thích theo quy định |
| `UnsatisfiedLinkError` ở target | Sai OS/CPU/ABI hoặc thiếu native library | Build từ target modules, đối chiếu native deps và target base |
| App chạy `--version` nhưng HTTP/TLS fail | Thiếu provider, CA, module, service binding | Test đường thực thi HTTPS/TLS, kiểm tra runtime security config |
| `ClassNotFoundException` khi load plugin | Reflection/dynamic loading không được tính vào module graph | Kiểm tra classpath/module path runtime và dependency thực |
| `--compress=2` bị cảnh báo deprecated | Dùng cú pháp nén cũ trên jlink mới | Với JDK 26+, ưu tiên `zip-0`..`zip-9` |
| Image không nhận bản vá CVE dù host cập nhật JDK | Runtime image chứa JVM snapshot cũ | Rebuild và redeploy image từ JDK đã cập nhật |

## 13. Bài tập áp dụng

**Bài 1 — xác định đúng capability.** Trên hai JDK vendor khác nhau nhưng cùng Java 24 (nếu có), chạy `jlink --help`. Ghi lại enabled/disabled, sự tồn tại của `jmods` và giải thích vì sao không thể suy từ version.

**Bài 2 — image tối giản.** Biên dịch `com.example.runtime` như mục 6, link, chạy `image-local/bin/java --list-modules` và giải thích lý do `java.logging` được đưa vào theo `requires`.

**Bài 3 — thử loại module.** Tạo image chỉ có `java.base`, rồi chạy tác vụ dùng `java.net.http.HttpClient`. Đoán lỗi trước khi thử; sau đó link lại với module phù hợp và test HTTP thực tế.

**Bài 4 — phụ thuộc nền tảng.** Giải thích vì sao image Linux x86_64 không thể chạy trực tiếp trên Windows x86_64 hoặc Linux arm64; vì sao `--endian` không giải quyết được sự khác biệt.

**Bài 5 — cross-link.** Thiết kế pipeline tạo Windows x64 image trên Linux build server bằng target JMODs; liệt kê những metadata phải ghi và cách kiểm tra nghiêm ngặt version/vendor khi dùng JDK 26+.

**Bài 6 — provider.** Với một ứng dụng dùng `ServiceLoader` và UTF-8 cùng một legacy charset, dự đoán `jdeps` sẽ hoặc không sẽ phát hiện gì. Thiết kế integration tests cho service provider và charset.

**Bài 7 — tối ưu footprint.** So sánh image default, image dùng `--strip-debug --no-man-pages --no-header-files`, và image thêm `jdk.localedata`. Đo kích thước, memory, startup và rủi ro chẩn đoán.

**Bài 8 — nâng JDK.** Một runtime image đã link từ JDK 24 với app dùng preview Java 24. Khi nâng sang JDK 27, phải đổi source/bytecode, JDK link tool, module set và CI tests như thế nào?

**Bài 9 — vận hành.** Đề xuất cách cập nhật custom runtime image theo mỗi Critical Patch Update mà không phụ thuộc vào JDK của host. Phân loại test nên chạy trước và sau deploy.

## 14. Nguồn chính thức và tài liệu đang được duy trì

1. [OpenJDK JEP 493 — Linking Run-Time Images without JMODs](https://openjdk.org/jeps/493): lý do và hạn chế của chế độ link từ runtime image, lựa chọn cấu hình khi **build JDK**.
2. [Oracle — JDK 24 jlink command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jlink.html): `--module-path`, `--add-modules`, `--launcher`, service binding, compression và cú pháp JDK 24.
3. [Eclipse Adoptium — Eclipse Temurin JDK 24 enables JEP 493](https://adoptium.net/en-GB/news/2025/03/eclipse-temurin-jdk24-JEP493-enabled): ví dụ capability enabled, JMOD-less distribution, cross-link với target JMODs, hạn chế `jdk.jlink` và bug `jpackage` đã được sửa.
4. [Dev.java — Creating Runtime and Application Images with JLink](https://dev.java/learn/creating-runtime-and-application-images-with-jlink/): module images, root modules, service providers, cross-platform image từ target JMODs và kiểm thử.
5. [Oracle — JDK 26 jlink command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jlink.html): cú pháp hiện hành và đánh dấu deprecated đối với các mức nén cũ.
6. [Oracle — JDK 26 Release Notes, JDK-8347831](https://www.oracle.com/java/technologies/javase/26all-relnotes.html): **stricter version checking when cross-linking**, exact version và vendor cho standard/JDK modules.
7. [Oracle — JDK 27 jlink command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jlink.html): đối chiếu các cờ và plugins trên bản JDK mới trước khi đưa vào CI/CD.
8. [Oracle JDK 24 — jpackage Image and Runtime Modifications](https://docs.oracle.com/en/java/javase/24/jpackage/image-and-runtime-modifications.html): cách `jpackage --runtime-image` dùng custom runtime đã liên kết.
9. [Oracle — The jdeps Command, JDK 24](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jdeps.html): phân tích static dependencies trước khi link, kết hợp integration tests cho dynamic dependencies.

**Ghi nhớ:** `jlink` lắp ráp **một JVM và bộ module cho nền tảng cụ thể**. **JEP 493** chỉ làm JDK có thể liên kết không cần đóng gói JMODs khi vendor bật capability; nó không tự thêm native modules của OS khác, không tự cập nhật runtime image và không loại bỏ yêu cầu chính xác module graph. Trên JDK 26+, khi cross-link phải kiểm soát **version và vendor khớp chính xác**, rồi chạy kiểm thử ngay trên target OS/architecture. Tập module nhỏ là điểm khởi đầu; **đúng chức năng, đúng nền tảng, được vá bảo mật và kiểm chứng trên môi trường thật** mới là runtime image phù hợp để triển khai.
