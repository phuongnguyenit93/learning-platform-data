# JEP 493: Linking Run-Time Images without JMODs

> **Phạm vi — Liên kết runtime image, Java 24.** JEP 493 bổ sung cho JDK 24 khả năng xây dựng một **JDK có thể dùng `jlink` tạo custom runtime image mà không cần thư mục `jmods/` của chính JDK đó**. Điều kiện là **nhà phân phối đã bật khả năng này khi build JDK**. Đây là cải tiến chính thức ở mức JDK toolchain, **không phải preview** và không cần `--enable-preview`. Tính đến **29/11/2026**, JEP 493 vẫn có giá trị khi chọn JDK mới hơn, nhưng trạng thái enabled/disabled phụ thuộc bản phân phối. Trong production, ưu tiên bản JDK còn được cập nhật, chẳng hạn một bản phân phối **Java 25 LTS**, thay vì giữ Java 24 non-LTS.

## 1. Vì sao JDK truyền thống cần JMODs?

Từ Java 9, Java Platform Module System (JPMS) và `jlink` hỗ trợ tạo **custom runtime image** bằng cách chọn các module cần thiết và những phụ thuộc của chúng. Một bản JDK thông thường mang:

| Thành phần | Công dụng |
| --- | --- |
| `bin/java` | Chạy ứng dụng trên JVM |
| `lib/modules` | Chứa module đã liên kết trong runtime image hiện tại, ở định dạng *jimage* |
| `jmods/*.jmod` | Các **packaged modules** làm đầu vào cho quá trình liên kết một image mới |
| `bin/jlink` | Công cụ giải quyết module graph, xử lý các plugin và tạo image đầu ra |

Một file `.jmod` có thể mang class files, resources, thư viện native, header và thành phần platform cần để tạo runtime mới. Nó **không giống JAR ứng dụng** và **không cần được ứng dụng bình thường nạp trực tiếp khi chạy**.

Bản JDK đã có các module trong `lib/modules` để chạy Java. Nếu vẫn mang thêm toàn bộ `jmods/*.jmod` nhằm phục vụ `jlink`, kích thước bản phân phối bị tăng vì có hai dạng biểu diễn của nhiều thành phần hệ thống.

**Vấn đề JEP 493 giải quyết:** làm sao bộ JDK vẫn chạy được `jlink` để tạo image nhỏ cho ứng dụng mà **không phải phân phối bản đóng gói JMOD dư thừa**?

## 2. JEP 493: liên kết trực tiếp từ runtime image hiện có

Ở chế độ truyền thống, `jlink` lấy các module hệ thống từ JMODs:

```text
JDK truyền thống
  bin/jlink
  lib/modules     (dữ liệu cho JVM)
  jmods/*.jmod    (dữ liệu để jlink tạo image)
         |
         +--> jlink --> custom runtime image
```

JEP 493 thêm chế độ **linking from the run-time image**:

```text
JDK đã bật linkable-runtime khi build
  bin/jlink
  lib/modules + metadata/tài nguyên cần thiết cho việc liên kết
         |
         +--> jlink --> custom runtime image
              không cần JMODs của JDK nguồn
```

```mermaid
flowchart LR
    A["JDK truyền thống"] --> B["JMODs của JDK"]
    D["JDK linkable-runtime"] --> E["Runtime image hiện tại"]
    B --> J["jlink: chọn modules"]
    E --> J
    M["Modules ứng dụng / bên thứ ba"] --> J
    J --> O["Custom runtime image"]
```

**Điều không thay đổi:** `jlink` vẫn giải quyết module dependencies, chạy các plugin theo cấu hình và tạo image trong thư mục được chỉ định bởi `--output`. Java code đang chạy trong image không biết các module đã được lấy từ JMODs hay runtime image nguồn.

| Câu hỏi | Truyền thống | Khi JEP 493 được bật |
| --- | --- | --- |
| Nguồn cho module hệ thống | `$JAVA_HOME/jmods` | Runtime image của JDK |
| Có thể tạo image gọn bằng `jlink`? | Có | Có |
| Có bắt buộc đóng gói JMODs trong bản JDK? | Thông thường có | Không |
| Có tự thêm module ứng dụng? | Không | Không |
| Có thay đổi cú pháp Java? | Không | Không |
| Có thêm cờ khi chạy ứng dụng? | Không | Không |
| Có thể tạo image cho OS khác chỉ từ bộ JDK hiện tại? | Cần module/JMODs đích | Không, nếu không có JMODs đích |
| Có mọi tính năng của một JDK đầy đủ trong image đầu ra? | Không mặc định | Không mặc định |

**Ranh giới:** không phải chỉ cần xóa `jmods/` khỏi một JDK bất kỳ là kích hoạt JEP 493. Nếu JDK không được build đúng cách, việc xóa có thể làm `jlink` mất khả năng tìm module hệ thống.

## 3. Phân biệt tùy chọn build JDK với lệnh jlink

JEP 493 được thiết kế để nhà xây dựng JDK có thể bật một **build-time configuration**:

```sh
# Minh họa cho người tự build OpenJDK từ mã nguồn:
bash configure --enable-linkable-runtime
```

`--enable-linkable-runtime` là tùy chọn ở **giai đoạn cấu hình xây dựng JDK**, không phải tham số người dùng truyền vào `jlink` lúc tạo runtime image. Có liên quan đến cách JDK giữ các packaged modules và chuẩn bị dữ liệu để liên kết từ image.

**Không chạy các lệnh sau với mong đợi bật JEP 493:**

```sh
# Sai mục đích:
jlink --enable-linkable-runtime ...
java --enable-linkable-runtime ...
java --enable-preview ...
```

Nhà phát triển **không cần tự biên dịch JDK** để sử dụng JEP 493: có thể chọn một JDK distribution đã bật sẵn. Ví dụ, **Eclipse Temurin 24.0.0+36** và các build Java 24 tương ứng được Adoptium công bố là bật JEP 493 và không kèm `jmods/`. **Không mặc định Oracle JDK, Temurin, các vendor khác hoặc mọi bản patch đều dùng cùng lựa chọn build**.

### Lợi ích dung lượng phải hiểu đúng

JEP 493 đặt mục tiêu giảm khoảng **25% kích thước bản phân phối JDK** khi có thể bỏ packaged modules. Adoptium báo cáo **riêng cho Temurin 24** khoảng **35% nhỏ hơn ở archive** và **15% nhỏ hơn sau khi giải nén trên ổ đĩa**.

Các con số này **không có nghĩa** mọi custom runtime image do `jlink` tạo sẽ nhỏ hơn 25% hoặc ứng dụng tự chạy nhanh hơn 25%. Image đầu ra phụ thuộc root modules, services, native dependencies, compression, strip options và nền tảng thực tế.

## 4. Kiểm tra capability trên JDK bạn đang dùng

**Cách chắc chắn nhất là hỏi chính binary `jlink` của JDK đó**:

```sh
java --version
jlink --version
jlink --help
```

Một JDK có image-based linking enabled có thể in ở cuối kết quả:

```text
Capabilities:
    Linking from run-time image enabled
```

Nếu thấy **disabled**, bản JDK đó không bật chế độ này; hãy kiểm tra JMODs và tài liệu vendor. Nếu có nhiều JDK trên `PATH`, tránh kết luận từ kết quả của nhầm bản JDK:

```sh
"$JAVA_HOME/bin/java" --version
"$JAVA_HOME/bin/jlink" --help
```

Thử tạo một image với thông tin chi tiết:

```sh
jlink --add-modules java.base --output runtime-base --verbose
```

Ở chế độ liên kết từ runtime image, kết quả có thể chứa:

```text
Linking based on the current run-time image.
java.base jrt:/java.base (run-time image)
```

Đây là bằng chứng cụ thể về nguồn module khi liên kết, không cần xóa hay thay đổi file trong JDK.

**Trên Windows PowerShell**:

```powershell
& "$env:JAVA_HOME\bin\java.exe" --version
& "$env:JAVA_HOME\bin\jlink.exe" --help
& "$env:JAVA_HOME\bin\jlink.exe" --add-modules java.base --output runtime-base --verbose
.\runtime-base\bin\java.exe --list-modules
```

Ví dụ giả định thư mục `runtime-base` chưa tồn tại. Khi chạy lại, hãy chỉ định output mới; **không bao giờ chọn `$JAVA_HOME` làm thư mục đầu ra**.

## 5. Thực hành 1: custom runtime image từ module hệ thống

Có thể tạo một image chỉ cần `java.base`:

```sh
jlink --add-modules java.base --output minimal-java \
      --strip-debug --no-man-pages --no-header-files

./minimal-java/bin/java --version
./minimal-java/bin/java --list-modules
```

`--add-modules java.base` chọn một root module; `jlink` giải quyết những dependency cần thiết. Kết quả thường chỉ có `java.base`:

```text
java.base@<version-của-JDK>
```

Nếu ứng dụng dùng HTTP client, logging và JDBC, cần thêm những module thích hợp, ví dụ:

```sh
jlink --add-modules java.base,java.net.http,java.logging,java.sql \
      --output service-runtime

./service-runtime/bin/java --list-modules
```

Không có một tập module đúng cho mọi ứng dụng. Nếu thiếu `java.sql`, `java.net.http`, security providers hoặc locale data, chương trình có thể hỏng **sau khi** liên kết đã thành công.

### Vì sao hình ảnh tối giản không phải JDK đầy đủ?

Image do `jlink` tạo chủ yếu dùng để **chạy** các ứng dụng với module đã chọn. Nó không nhất thiết chứa `javac`, `javadoc`, `jlink`, `jcmd` hoặc các công cụ gỡ lỗi. Một image có `java.base` không tương đương việc nén toàn bộ một bản JDK.

**Kết luận thử nghiệm này:** xác minh `jlink` hoạt động và output image có đúng module graph; **không phải** benchmark độc lập chứng minh mức giảm kích thước nhờ JEP 493.

## 6. Thực hành 2: liên kết một ứng dụng Java có module

Chương trình dưới đây minh họa **cả module ứng dụng và module hệ thống**.

Cấu trúc mã nguồn:

```text
src/
  com.example.hello/
    module-info.java
    com/example/hello/Main.java
```

`src/com.example.hello/module-info.java`:

```java
module com.example.hello {
    requires java.logging;
}
```

`src/com.example.hello/com/example/hello/Main.java`:

```java
package com.example.hello;

import java.util.logging.Logger;

public final class Main {
    private static final Logger LOG = Logger.getLogger(Main.class.getName());

    public static void main(String[] args) {
        LOG.info("Hello from custom runtime");
        System.out.println("Active modules: "
                + ModuleLayer.boot().modules().size());
    }
}
```

Biên dịch, liên kết và chạy (POSIX shell):

```sh
mkdir -p mods

javac --module-source-path src -d mods \
      src/com.example.hello/module-info.java \
      src/com.example.hello/com/example/hello/Main.java

jlink --module-path mods \
      --add-modules com.example.hello \
      --launcher hello=com.example.hello/com.example.hello.Main \
      --output hello-runtime --verbose

./hello-runtime/bin/hello
./hello-runtime/bin/java --list-modules
```

Những module cần nhìn thấy gồm:

```text
java.base@...
java.logging@...
com.example.hello
```

**Chính xác điều gì xảy ra?**

1. `javac` biên dịch module `com.example.hello` cùng khai báo `requires java.logging`.
2. `jlink --module-path mods` tìm module ứng dụng; **đường dẫn này vẫn cần thiết** dù JEP 493 enabled.
3. Các module hệ thống `java.base`, `java.logging` được lấy từ **JMODs** hoặc **runtime image** tùy cấu hình JDK.
4. `--launcher` tạo điểm vào `hello` để dùng runtime image đã liên kết.
5. Lúc chạy, ứng dụng dùng module graph nằm trong image đầu ra.

**JEP 493 không bỏ yêu cầu cung cấp module ứng dụng.** Nó chỉ thay đổi cách lấy **các module của JDK** khi không có packaged JMODs.

### Với ứng dụng chạy trên classpath

Một JAR thường, không phải named module, **không tự được đưa vào image** nếu bạn chỉ chạy `jlink --add-modules ...`. Một lựa chọn là tạo runtime chứa đủ module của JDK và phân phối JAR riêng:

```sh
./service-runtime/bin/java -cp app.jar com.example.Main
```

Đây là mẫu minh họa (giả định `app.jar` có class phù hợp). Phân biệt **runtime image** với **gói ứng dụng**; `jpackage` có thể kết hợp cả hai cho quá trình phát hành.

## 7. Xác định module graph: cả dependency tĩnh và động

`jlink` theo dependency graph của JPMS. Các ứng dụng thật còn có phụ thuộc chỉ xuất hiện khi chạy:

| Nguồn phụ thuộc | Ví dụ | Việc kiểm tra |
| --- | --- | --- |
| `requires` trong module descriptor | `java.logging`, `java.sql` | Được resolver giải quyết |
| Service providers | JDBC drivers, `ServiceLoader`, bảo mật | Cần module provider hoặc chính sách service binding |
| Reflection và `Class.forName` | Plugin tìm class bằng tên | Không chắc `jdeps` tự phát hiện |
| Charset bổ sung | `jdk.charsets` | Test đúng bộ mã ứng dụng sử dụng |
| Locale bổ sung | `jdk.localedata` | Test định dạng ngôn ngữ/ngày giờ |
| Native/FFM/JNI | Thư viện nền tảng | Test trên OS/architecture đích |
| Observability | JFR, management modules | Bảo đảm đủ module khi triển khai |

Dùng `jdeps` như bước khảo sát:

```sh
jdeps --print-module-deps app.jar
```

Đây là công cụ phân tích **phụ thuộc tĩnh**, **không bảo đảm** phát hiện hết reflection, provider và runtime configuration.

Tùy chọn `jlink` cần hiểu:

| Option | Tác dụng |
| --- | --- |
| `--module-path paths` | Nơi tìm các module ứng dụng, module bổ sung hoặc target JMODs |
| `--add-modules a,b,c` | Các root modules cho image |
| `--bind-services` | Bổ sung service provider modules; có thể làm module graph lớn lên |
| `--strip-debug` | Bỏ thông tin debug trong image |
| `--no-man-pages` | Bỏ tài liệu man |
| `--no-header-files` | Bỏ headers dùng trong phát triển |
| `--include-locales=...` | Giới hạn locale (cần module `jdk.localedata` khi phù hợp) |
| `--compress` | Nén resource; đối chiếu mức nén được hỗ trợ bằng `jlink --help` của bản JDK |

Đặc biệt với JEP 493, **đừng bật `--bind-services` vô điều kiện**: nó có thể kéo những module bổ sung như `jdk.jlink`, xung đột với giới hạn của image-based linking (phần 9).

## 8. Thay đổi quan trọng khác trong JDK 24: `ALL-MODULE-PATH`

Từ **JDK 24**, hành vi `--add-modules ALL-MODULE-PATH` đã đổi: **phải chỉ định `--module-path` tường minh**.

```sh
# Không còn hợp lệ trên JDK 24+:
jlink --add-modules ALL-MODULE-PATH --output all-image
```

Đây là thay đổi **JDK-8345259**, riêng biệt với việc JEP 493 bật hay tắt. Nếu dùng JDK **có JMODs** và thực sự muốn đưa mọi module từ thư mục đó:

```sh
jlink --module-path "$JAVA_HOME/jmods" \
      --add-modules ALL-MODULE-PATH \
      --output all-image
```

Với JDK **không có `jmods/`**, ví dụ trên không phù hợp vì đường dẫn không tồn tại. Trong đa số ứng dụng, **nên chọn đúng modules cần thiết** thay vì đóng gói tất cả:

```sh
jlink --add-modules java.se --output java-se-image
```

`java.se` là aggregator của các module chuẩn Java SE, **không phải mọi module JDK**. Mục tiêu tạo image nhỏ sẽ thất bại nếu chọn mọi module chỉ vì tiện.

## 9. Các giới hạn quan trọng của cách liên kết không JMODs

### 9.1 Không thể tự tạo image cho OS khác chỉ từ runtime hiện tại

Một JDK trên Linux chứa JVM/native libraries dành cho Linux. Nó **không mang đầy đủ các DLL và binary của Windows**. Vì vậy, nếu đang dùng bộ JDK linkable không JMODs trên Linux, bạn không thể chỉ nhờ `lib/modules` đó mà tạo image Windows.

Để cross-link:

1. Có **target JMODs** cho OS/architecture đích từ nguồn đáng tin cậy.
2. Đảm bảo chúng **tương thích với `jlink` tool JDK**.
3. Cung cấp JMODs đúng qua `--module-path`.
4. Kiểm thử output **trên hệ đích**, không chạy `java.exe` Windows trên Linux rồi đánh giá là lỗi Java.

**Lưu ý cập nhật:** từ **JDK 26 (JDK-8347831)**, Oracle ghi nhận kiểm tra cross-link nghiêm ngặt hơn: các module chuẩn/JDK của đích phải khớp **version và vendor** của JDK có công cụ `jlink`. Không thể kết hợp tùy tiện hai build khác patch/vendor chỉ vì cùng major release.

### 9.2 Không hỗ trợ `jdk.jlink` trong output theo đường image-based

Một hạn chế có chủ đích: khi liên kết **từ runtime image không mang packaged modules**, `jdk.jlink` không thể được đưa vào image kết quả để tiếp tục tạo image khác theo kiểu **multi-hop linking**.

Một thông báo lỗi có thể thấy:

```text
This JDK does not contain packaged modules and cannot be used
to create another image with the jdk.jlink module
```

**Không sửa bằng `--enable-preview` hay bằng việc xóa thêm file trong JDK.** Chọn graph modules chỉ gồm những gì ứng dụng cần; nếu cần toolchain để build, hãy dùng JDK đầy đủ hoặc cấu hình các JMODs thích hợp.

### 9.3 Không chỉnh sửa tùy ý JDK nguồn

Image-based linking sử dụng **runtime image và dữ liệu metadata của bản JDK được build cho khả năng này**. Một số thay đổi thủ công với nội dung JDK nguồn, chẳng hạn file cấu hình hoặc thư viện native, có thể khiến công cụ phát hiện dữ liệu bị sửa và từ chối linking.

Đừng coi việc xóa `jmods/`, di chuyển `lib/modules` hoặc thay đổi `conf/` là phương pháp tối ưu được hỗ trợ. **Dùng JDK được phân phối nguyên vẹn, xác thực provenance và tạo image ở thư mục output riêng**.

## 10. Ảnh hưởng đến `jpackage` và các build tools

`jpackage` có thể gọi `jlink` ngầm để tạo runtime cho application image/installer, nên việc đổi nguồn module của `jlink` cũng ảnh hưởng quy trình đóng gói.

Adoptium đã công bố một lỗi cụ thể trên các bản **Temurin 24 ban đầu**: khi service binding kéo `jdk.jlink` vào output, `jpackage` có thể thất bại. Bug **JDK-8345185** được **sửa trong JDK 24.0.2** (07/2025). Vì vậy **không nên giữ workaround cũ như hướng dẫn vĩnh viễn**; trước tiên hãy nâng lên JDK đã vá.

Với **JDK 25 trở lên**, hành vi mặc định của `jpackage` liên quan **service bindings** cũng đã thay đổi. Nếu ứng dụng cần các provider modules, kiểm tra `--jlink-options`/`--bind-services` theo tài liệu JDK **đang sử dụng** và chạy test trên runtime cuối.

| Công cụ | Vai trò |
| --- | --- |
| `jmod` | Định dạng packaged module |
| `jlink` | Xây **custom runtime image** |
| `jpackage` | Xây **application image/installer**, có thể kèm runtime image |
| `jdeps` | Phân tích các phụ thuộc module tĩnh |

Có thể tạo custom runtime trước rồi đưa vào `jpackage` bằng `--runtime-image`, nếu workflow đóng gói cần kiểm soát trực tiếp modules/plugins.

## 11. Đo đúng lợi ích và tránh các khẳng định sai

JEP 493 chủ yếu nhằm **giảm kích thước bản phân phối JDK** và chi phí tải/đóng gói. Đánh giá ít nhất các chỉ tiêu sau:

| Chỉ tiêu | Cần so sánh | Không nên suy ra |
| --- | --- | --- |
| Download archive size | Hai bản JDK cùng vendor/OS/arch, khác build configuration | Mọi JDK giảm cùng tỷ lệ |
| Installed JDK size | Dung lượng khi giải nén/cài đặt | Custom image giảm tỷ lệ tương ứng |
| Output runtime image size | Cùng module graph và plugin options | Khác biệt là do JEP 493 nếu module graph khác |
| Container image size | Layer thực sự được phân phối | Toàn bộ container giảm cùng tỷ lệ JDK |
| Startup time | Benchmark khởi động có warmup/phương pháp phù hợp | JEP 493 mặc nhiên làm JVM chạy nhanh hơn |
| Build/link time | Cùng module graph, host/vendor/patch | Thời gian xây image phản ánh throughput ứng dụng |
| Runtime functional tests | TLS, JDBC, charset, locale, file system, monitoring | Chỉ chạy `java --version` đã đủ |

Ví dụ đo hai **module graphs** bằng cùng một JDK:

```sh
jlink --add-modules java.base --output img-base
jlink --add-modules java.base,java.net.http,java.logging --output img-http

du -sh img-base img-http
./img-base/bin/java --list-modules
./img-http/bin/java --list-modules
```

Phép đo này cho biết **ảnh hưởng của modules được chọn**, không trực tiếp đo lợi ích bỏ JMODs. Muốn đo JEP 493, so hai **bản build cùng source/version/vendor/OS/architecture**, một giữ JMODs và một build linkable-runtime không mang JMODs.

## 12. CI/CD, bảo mật và vòng đời runtime image

`jlink` tạo một image từ **nội dung của bản JDK tại thời điểm link**. Image do bạn phân phối **không tự được vá** khi máy build cài thêm bản JDK mới.

Một quy trình an toàn:

```text
Pin JDK vendor + version + patch + OS/arch
    |
    v
Kiểm tra jlink --help và module graph
    |
    v
Biên dịch + jdeps + resolve dynamic providers
    |
    v
jlink -> runtime image
    |
    v
Smoke tests: java --version / --list-modules / app
    |
    v
Test TLS, JDBC, locale, native libs, monitoring
    |
    v
Đóng gói + provenance/SBOM + phát hành
    |
    v
Khi JDK có bản vá: rebuild image + chạy lại kiểm thử
```

**Nguyên tắc thực tế:**

- Pin **vendor/build/patch** thay vì dùng tag `latest` không kiểm soát.
- Lưu rõ lệnh `jlink`, root modules, options và checksum nguồn.
- Không chỉnh sửa JDK cài đặt để xóa module; tạo output image riêng.
- Test ứng dụng thực trên image cuối, không chỉ dùng `--list-modules`.
- Kiểm tra ServiceLoader, TLS, JDBC drivers, locale/charset, DNS và native dependencies.
- Nếu ứng dụng có observability, kiểm tra các module/tác vụ diagnostic trước khi loại bỏ tool.
- Khi cần cập nhật bảo mật, **tạo lại** image từ **JDK đã vá**, không chỉ thay bản JDK trên build server.
- Với cross-link, thử image ở OS/CPU architecture đúng đích.

### Dockerfile minh họa (không phải mẫu production đã kiểm chứng)

```dockerfile
FROM eclipse-temurin:25-jdk AS build
WORKDIR /build
COPY app.jar /build/app.jar
RUN jlink --add-modules java.base,java.logging,java.net.http --output /build/runtime

FROM debian:bookworm-slim
WORKDIR /app
COPY --from=build /build/runtime /opt/runtime
COPY --from=build /build/app.jar /app/app.jar
ENTRYPOINT ["/opt/runtime/bin/java", "-jar", "/app/app.jar"]
```

**Giả định và giới hạn:** `app.jar` có main manifest; module graph ở đây **chỉ minh họa**, chưa chắc đủ cho ứng dụng; runtime JVM phải tương thích với native libraries của base OS. Trong production nên pin image digest, chạy functional tests và kiểm tra các module/provider bị thiếu.

## 13. Phân biệt với các công nghệ Java 24 khác

| Khả năng | Giải quyết vấn đề gì? | Trạng thái/quan hệ |
| --- | --- | --- |
| **JEP 493** | Giảm JDK distribution size nhưng vẫn cho phép jlink mà không cần JMODs | Tính năng công cụ JDK 24, **build-time opt-in** |
| **jlink custom image** | Chọn module để tạo Java runtime gọn | Có từ Java 9; JEP 493 đổi **nguồn module hệ thống** |
| **JEP 483 AOT Class Loading & Linking** | Cải thiện công việc class loading/linking lúc JVM startup | **Khác với jlink**; không phải bỏ JMODs |
| **CDS/AppCDS** | Tái sử dụng metadata class phục vụ runtime | Cơ chế riêng, không quyết định có JMODs |
| **GraalVM Native Image** | Sinh executable native | Không phải runtime image của `jlink` |
| **Stream Gatherers (JEP 485)** | Intermediate operations của Stream API | **Final trong Java 24** |
| **Class-File API (JEP 484)** | Đọc/sinh/biến đổi class file | **Final trong Java 24** |
| **Virtual threads/JEP 491** | Cải thiện concurrency và pinning | Không liên quan trực tiếp JDK archive size |

**Đặc biệt:** “linking” trong tên **AOT Class Loading & Linking** và “linking runtime images” là **hai khái niệm khác nhau**. Không suy hiệu năng khởi động từ việc bản JDK đã giảm JMODs.

## 14. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể xảy ra | Hướng xử lý |
| --- | --- | --- |
| Không có `$JAVA_HOME/jmods` | Vendor phát hành JDK linkable-runtime không cần JMODs | Kiểm tra `jlink --help` và chạy link module rõ ràng |
| Không tìm thấy module `java.base` | JDK không hỗ trợ image-based linking, sai `JAVA_HOME` hoặc module path | Xác minh nguồn modules/capability, không đoán từ tên vendor |
| `ALL-MODULE-PATH` báo cần `--module-path` | Thay đổi bắt đầu từ JDK 24 | Chọn modules cần thiết hoặc cung cấp module path có thật |
| Runtime thiếu `java.net.http`, `java.sql` hoặc provider | Module graph chưa đủ; reflection/services không được phát hiện | Thêm module/provider, kiểm thử trên image cuối |
| Không thể đưa `jdk.jlink` vào output | Giới hạn image-based linking | Bỏ module đó khỏi graph; dùng JDK/toolchain đầy đủ nếu cần |
| `jpackage` lỗi `jdk.jlink` | Có thể gặp bug phiên bản JDK 24 ban đầu | Xác minh patch, xem JDK-8345185, nâng JDK đã vá |
| Cross-link không chạy trên OS khác | Không có JMODs đích/native binaries tương ứng | Lấy JMODs đích và kiểm thử trên OS đó |
| Cross-link bị từ chối vì version/vendor | Kiểm tra chặt hơn từ JDK 26 | Sử dụng module cùng vendor và bản phát hành với tool JDK |
| Runtime có lỗ hổng đã vá ở JDK mới | Image dựng từ JDK cũ | Rebuild image từ bản JDK có bản vá |

Khi điều tra, lưu **lệnh jlink đầy đủ, stdout/stderr, `java --version`, `jlink --help`, module graph, OS/arch và JDK vendor/patch**.

## 15. Bài thực hành và ma trận kiểm thử

| Bài thử | Thao tác | Tiêu chí thành công |
| --- | --- | --- |
| Capability | Chạy `jlink --help` | Xác nhận enabled/disabled theo binary dùng |
| Nguồn modules | `jlink --verbose` với `java.base` | Biết khi nào đọc `jrt:/` |
| Minimal image | Link `java.base` rồi `--list-modules` | Có image chạy được, chỉ chứa modules đã giải quyết |
| Modular app | Link ví dụ `com.example.hello` | Launcher chạy, có `java.logging` |
| Phụ thuộc động | Test ứng dụng với TLS/provider/locale | Không thiếu module tại runtime |
| Quy tắc JDK 24 | Thử `ALL-MODULE-PATH` thiếu module path | Nhận lỗi có kiểm soát |
| Output `jdk.jlink` | Thử trong môi trường JMOD-less đã bật | Hiểu và không bỏ qua giới hạn |
| Cross-platform | Có đúng JMODs đích và test runner đích | Image đúng OS/arch/vendor/version |
| Kích thước | So từng loại artifact có baseline tương đương | Không đánh đồng archive, installed size, custom image |
| Security update | Rebuild từ JDK đã vá | Image mới đã cập nhật, integration tests vẫn đạt |

### Câu hỏi tự kiểm tra

**1.** Nếu bộ JDK không có `jmods/` nhưng `jlink --help` nói *Linking from run-time image enabled*, có nghĩa bản JDK bị lỗi không?

Không. Đó có thể là cách phân phối **đúng thiết kế theo JEP 493**. Hãy xác minh bằng một thao tác liên kết nhỏ.

**2.** Có phải thêm `--enable-linkable-runtime` vào `jlink` khi build ứng dụng?

Không. Đây là **cờ cấu hình khi xây JDK**, không phải tham số dành cho lệnh `jlink` phía ứng dụng.

**3.** JEP 493 làm custom runtime image nhỏ hơn 25%?

Không có cam kết đó. Mục tiêu khoảng 25% là **JDK distribution size** khi bỏ JMODs đóng gói, không phải tỷ lệ giảm mọi output runtime.

**4.** Vì sao chạy `jlink --add-modules ALL-MODULE-PATH` không có `--module-path` thất bại trên JDK 24+?

Vì JDK 24 yêu cầu module path **tường minh** khi dùng tập đặc biệt `ALL-MODULE-PATH`. Chọn root modules cụ thể là cách phù hợp khi muốn runtime image gọn.

**5.** Cần làm gì sau khi JDK nguồn được vá bảo mật?

**Rebuild custom image**, kiểm tra module graph và chạy lại smoke/integration tests. Image cũ không tự nhận bản vá.

## 16. Checklist áp dụng

- [ ] Xác nhận bản phân phối JDK đang dùng **có bật** linking from run-time image.
- [ ] Phân biệt cờ **build JDK** `--enable-linkable-runtime` với tùy chọn `jlink`.
- [ ] Không bật `--enable-preview` cho JEP 493.
- [ ] Không xóa thủ công `jmods/` khỏi JDK chưa hỗ trợ chế độ này.
- [ ] Dùng `jlink --help`/`--verbose` xác minh thay vì phỏng đoán.
- [ ] Chọn **module graph** phù hợp; không mặc định cần `ALL-MODULE-PATH`.
- [ ] Khi dùng `ALL-MODULE-PATH` trên JDK 24+, cung cấp `--module-path` hợp lệ.
- [ ] Cung cấp modules **ứng dụng/third-party** qua module path nếu cần.
- [ ] Đã test JDBC, crypto/TLS, locale, charset, native libraries và service providers.
- [ ] Không kỳ vọng image-based linking tạo ra output có `jdk.jlink` để link tiếp.
- [ ] Cross-link có **JMODs đích** và phiên bản/vendor tương thích, nhất là JDK 26+.
- [ ] Nếu dùng `jpackage`, xem bản vá và cấu hình service binding của JDK đích.
- [ ] Đo riêng download size, installed size và output image size.
- [ ] Có khả năng **rebuild image khi phát hành JDK security patches**.
- [ ] Triển khai trên JDK còn được bảo trì, không giữ Java 24 non-LTS làm mặc định.

**Kết luận:** JEP 493 cho phép một **JDK đã được xây dựng đặc biệt** liên kết các runtime images mới từ **runtime image đang có**, không cần đem thêm JMODs của chính JDK. Lợi ích chính nằm ở chi phí phân phối JDK. Cách chọn modules, xử lý providers, kiểm thử và bảo mật vẫn là trách nhiệm của đội triển khai; việc không có `jmods/` **không phải một lỗi**, nhưng cũng **không phải lý do để bỏ qua những giới hạn về platform và toolchain**.

## Nguồn tham khảo chính thức và thực tế triển khai

- [JEP 493 — Linking Run-Time Images without JMODs](https://openjdk.org/jeps/493) — mục tiêu, cấu hình và giới hạn.
- [Oracle — The Arrival of Java 24](https://blogs.oracle.com/java/the-arrival-of-java-24) — ghi nhận JEP 493 và tính chất tùy chọn lúc xây JDK.
- [Java SE 24 — jlink Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jlink.html) — module path, root modules, options, services và plugins.
- [JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html) — quy tắc `ALL-MODULE-PATH` yêu cầu module path tường minh.
- [Eclipse Adoptium — Temurin JDK 24 enables JEP 493](https://adoptium.net/en-GB/news/2025/08/eclipse-temurin-jdk24-JEP493-enabled) — kiểm tra capability, ví dụ chạy, số liệu vendor, jpackage và cross-link.
- [OpenJDK build configuration](https://github.com/openjdk/jdk/blob/master/make/autoconf/jdk-options.m4) — tham số `enable-linkable-runtime` trong build JDK.
- [Dev.java — Creating Runtime and Application Images with JLink](https://dev.java/learn/creating-runtime-and-application-images-with-jlink/) — module graph và custom images.
- [JDK 26 Release Notes](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html) — kiểm tra version/vendor chặt hơn trong cross-link.
- [Oracle — Packaging Tool User's Guide, JDK 26](https://docs.oracle.com/en/java/javase/26/jpackage/packaging-tool-user-guide.pdf) — service binding và jpackage từ JDK 25.
- [JEP 483 — Ahead-of-Time Class Loading & Linking](https://openjdk.org/jeps/483) — phân biệt AOT startup với jlink.
- [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — lựa chọn JDK còn được hỗ trợ và cập nhật.
