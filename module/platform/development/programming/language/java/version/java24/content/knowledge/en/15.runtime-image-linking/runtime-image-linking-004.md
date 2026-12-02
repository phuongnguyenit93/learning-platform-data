# Dùng `jlink` từ runtime image có khả năng liên kết khi không có thư mục `jmods`

## 1. Mục tiêu và bối cảnh Java 24

Thông thường, công cụ **`jlink`** cần các module Java được đóng gói sẵn trong thư mục `$JAVA_HOME/jmods` để tạo một **custom runtime image**. Từ **Java 24**, **JEP 493 — Linking Run-Time Images without JMODs** cho phép một **bản dựng JDK được cấu hình phù hợp** dùng chính các module trong runtime image hiện có làm nguồn liên kết, **không bắt buộc có thư mục `jmods`**.

Đây là khả năng có giá trị lâu dài của Java 24: giảm dung lượng bản phân phối JDK mà vẫn giữ chức năng tạo runtime tối giản cho ứng dụng. Tuy nhiên, **không phải mọi JDK 24 trở lên đều bật khả năng này**. Người học phải kiểm tra bản phân phối JDK đang sử dụng thay vì mặc định rằng thiếu `jmods` là an toàn.

Bài học thuộc chương **Liên kết runtime image** của học phần **`JAVA_VERSION_JAVA24`**. Mục tiêu cụ thể là:

- Hiểu khác nhau giữa **JDK runtime image**, **JMOD files** và **custom runtime image**.
- Xác minh JDK có hỗ trợ **linking from run-time image** trước khi chạy `jlink` không cần `jmods`.
- Tạo runtime chỉ gồm module nền tảng hoặc runtime có module ứng dụng bằng `jlink`.
- Phân biệt **module path cho ứng dụng** với nguồn module nền tảng lấy từ runtime image của JDK.
- Nắm các giới hạn quan trọng: không tự nhân bản `jdk.jlink`, không tự động cross-link sang hệ điều hành khác, không lấy mọi dependency động một cách kỳ diệu.
- Kiểm thử, tối ưu, cập nhật bảo mật và xử lý các lỗi khi thiếu module.

### Trạng thái hiện hành

| Mốc | Ý nghĩa | Có cần `--enable-preview`? |
| --- | --- | --- |
| **JDK 24 / JEP 493** | Bổ sung khả năng xây JDK **linkable runtime** và liên kết trực tiếp từ các module của runtime image | **Không** |
| **JDK 25+** | Cơ chế tiếp tục được sử dụng ở các bản phân phối JDK có bật hỗ trợ lúc build; hành vi phụ thuộc **bản dựng/vendor**, không chỉ số phiên bản | **Không** |
| **JDK dùng cơ chế cũ** | `jlink` tiếp tục lấy module JDK từ `jmods`; vẫn dùng được bình thường khi thư mục đó có mặt | **Không** |

**JEP 493 không phải preview API.** Đây là thay đổi của **công cụ và quá trình dựng/phân phối JDK**. Khác với một tính năng ngôn ngữ preview, người dùng không thể bật nó trên một JDK đã cài đặt bằng `--enable-preview`. Khả năng **phải được bật khi JDK được build**, ví dụ qua tùy chọn cấu hình OpenJDK `--enable-linkable-runtime`; vendor có thể chọn bật hoặc không.

> **Định hướng dùng kiến thức còn hiệu lực:** Với Java 24, kiểm tra JEP 493 để hiểu cơ chế; với hệ thống mới, sử dụng một JDK vẫn được hỗ trợ như JDK 25 LTS **và kiểm tra capability thực tế**. Không lấy một cách làm riêng của vendor làm mặc định cho tất cả JDK. Các tính năng khác như Stream Gatherers, Class-File API, virtual threads, AOT và mật mã hậu lượng tử có trạng thái riêng, không quyết định khả năng `jlink` của bản phân phối.

## 2. Ba khái niệm không được nhầm

### 2.1. JDK runtime image

Một JDK được cài đặt có thư mục chứa các công cụ như `bin/java`, `bin/javac`, `bin/jlink` và nội dung của các module Java trong `lib/modules`. JVM có thể truy cập chúng qua hệ thống tệp `jrt:/`.

Ví dụ mô hình khái niệm của một JDK:

```text
my-jdk/
├── bin/
│   ├── java
│   ├── javac
│   └── jlink
├── lib/
│   └── modules          ← các module đang được runtime sử dụng
└── jmods/               ← có thể KHÔNG có ở JDK linkable
    ├── java.base.jmod
    ├── java.logging.jmod
    └── ...
```

Lưu ý trên Windows, các công cụ có phần mở rộng `.exe`. Cây thư mục chỉ mang tính minh họa, không phải danh sách đầy đủ của một bản phân phối.

### 2.2. JMOD files

`.jmod` là định dạng đóng gói module phục vụ việc liên kết runtime image, có thể chứa cả tài nguyên/native components cần cho nền tảng. Ở JDK truyền thống, bản thân các module đã nằm trong runtime image, nhưng còn có **bản đóng gói lại trong `jmods`** phục vụ `jlink`. Sự trùng lặp này làm tăng dung lượng JDK.

JEP 493 giảm nhu cầu trùng lặp bằng cách cho phép bản dựng JDK giữ thêm thông tin cần thiết để `jlink` liên kết từ runtime image. Bởi vậy, một bản JDK **không có `jmods`** vẫn có thể tạo custom runtime **nếu** nó được build với khả năng phù hợp.

### 2.3. Custom runtime image

Đây là thư mục đầu ra của `jlink`, chứa một runtime Java với **những module được chọn cùng các dependency bắt buộc của chúng**. Nó có thể dùng để chạy ứng dụng mà **không phải cài cả JDK** trên máy triển khai tương thích.

```text
JDK nguồn có khả năng linkable:
  bin/jlink + runtime image hiện tại (jrt:/...)
                   │
                   │ --add-modules java.base,java.logging
                   ▼
              custom-runtime/
              ├── bin/java
              └── lib/modules
```

Không nhầm custom runtime image với **GraalVM Native Image** hoặc **AOT compiler**: `jlink` chủ yếu **lắp ghép module và tối ưu runtime**, chứ **không biên dịch mọi bytecode ứng dụng thành tệp thực thi mã máy độc lập với JVM**. JDK 24 còn có những khả năng AOT liên quan khởi động, nhưng chúng giải quyết bài toán khác và có quy trình riêng.

## 3. Kiểm tra khả năng trước khi chạy: bắt buộc

**Đừng dùng sự vắng mặt của `jmods` như bằng chứng duy nhất.** Một bản cài đặt có thể bị thiếu file hoặc bị đóng gói không đúng; phải kiểm tra trực tiếp capability mà `jlink` công bố.

### 3.1. Kiểm tra trên Linux/macOS

```bash
java --version
jlink --version
jlink --help
```

Ở cuối kết quả `jlink --help`, một JDK đã bật JEP 493 có thể hiển thị:

```text
Capabilities:
      Linking from run-time image enabled
```

Nếu thấy:

```text
Capabilities:
      Linking from run-time image disabled
```

thì **không thể dựa vào runtime image của JDK đó để thay `jmods`**. Nếu `jmods` vẫn có, `jlink` truyền thống vẫn sử dụng được.

### 3.2. Kiểm tra trên Windows PowerShell

```powershell
java --version
jlink --version
jlink --help | Select-String "Linking from run-time image"

# Nếu JAVA_HOME đã được cấu hình:
if ($env:JAVA_HOME) {
    Test-Path (Join-Path $env:JAVA_HOME "jmods")
}
```

**Luôn kiểm tra `java` và `jlink` là công cụ của cùng bản JDK mong muốn.** Máy có nhiều JDK trên `PATH` có thể chọn nhầm `jlink`; nên gọi đường dẫn tuyệt đối tới `<jdk>/bin/jlink` nếu cần. Đường dẫn thư mục `jmods` và chuỗi capability chỉ cung cấp **hai thông tin khác nhau**:

| `jlink --help` | Thư mục `jmods` | Kết luận |
| --- | --- | --- |
| **enabled** | Không có | Trường hợp JEP 493 điển hình, có thể link từ runtime image |
| **enabled** | Có | JDK có hỗ trợ JEP 493; `jlink` có thể lấy từ nguồn module hiện diện trên module path trước |
| **disabled** | Có | `jlink` có thể hoạt động theo đường JMOD thông thường |
| **disabled** | Không có | **Không đủ điều kiện** cho quy trình không JMOD; cần JDK/bộ JMOD thích hợp |

Ví dụ thực tế: **Eclipse Temurin 24 GA** đã bật JEP 493 trong bản phân phối, nên có thể không có thư mục `jmods`. Nhưng điều này không có nghĩa mọi bản OpenJDK của vendor khác hoặc tất cả JDK 25/26/27 đều bật. Quyết định dựa trên **`jlink --help` tại máy đang chạy**.

## 4. Ví dụ tối giản: tạo runtime từ JDK không có `jmods`

**Điều kiện tiên quyết:** đang sử dụng **JDK 24 trở lên có capability `Linking from run-time image enabled`**. Thư mục đầu ra chưa tồn tại. Các lệnh sau **không cần tùy chọn mới để bật JEP 493**:

### Linux/macOS

```bash
jlink \
  --add-modules java.base,java.logging \
  --output runtime-core \
  --verbose

./runtime-core/bin/java --version
./runtime-core/bin/java --list-modules
```

### Windows PowerShell

```powershell
jlink --add-modules java.base,java.logging --output runtime-core --verbose
.\runtime-core\bin\java.exe --version
.\runtime-core\bin\java.exe --list-modules
```

Trên một JDK linkable không có JMOD, `--verbose` thường in thông tin tương tự:

```text
Linking based on the current run-time image
java.base jrt:/java.base (run-time image)
java.logging jrt:/java.logging (run-time image)
```

Các dòng khác và thứ tự log có thể thay đổi theo vendor/JDK. Dấu hiệu cần kiểm tra là **`jrt:/... (run-time image)`**: các module Java nền tảng đến từ runtime image của **chính JDK đang chạy `jlink`**, không phải từ `$JAVA_HOME/jmods`.

Kết quả `--list-modules` được kỳ vọng chứa ít nhất các module:

```text
java.base@<version>
java.logging@<version>
```

`<version>` ở đây là **ký hiệu minh họa**, không phải đầu ra nguyên văn. Nếu muốn chỉ có một module tối thiểu, hãy chạy một lệnh **khác**:

```bash
jlink --add-modules java.base --output runtime-base
```

**Lưu ý:** `runtime-core` hoặc `runtime-base` **không chứa compiler hay công cụ build** chỉ vì được sinh từ JDK. Đây là runtime cho các module được chọn. Bạn không cần tìm `bin/javac` hay `bin/jlink` trong runtime đích.

### 4.1. Tránh hiểu sai bản chất của `--module-path`

Với JDK có JEP 493, bạn **không phải** tự thêm đường dẫn `$JAVA_HOME/jmods` (vốn không tồn tại) để tìm các module nền tảng. Khi không tìm thấy `java.base` trên module path bên ngoài, `jlink` có thể liên kết chúng từ runtime image hiện tại.

Ngược lại, nếu bạn muốn thêm **module riêng của ứng dụng**, vẫn phải cung cấp chúng trên `--module-path` hoặc một nguồn module hợp lệ. JEP 493 **không tự tìm application JAR trên classpath**, không biến thư mục tùy ý thành module và không giải quyết module dependency bị thiếu.

## 5. Ví dụ JPMS hoàn chỉnh: đóng gói runtime kèm ứng dụng

Trường hợp có ích hơn là tạo một image chạy **module ứng dụng**. Ví dụ dưới đây dùng module `demo.hello` phụ thuộc `java.logging`. Các module nền tảng được lấy từ runtime image của JDK linkable; module ứng dụng đến từ thư mục `mods`.

### 5.1. Tổ chức mã nguồn

```text
src/
└── demo.hello/
    ├── module-info.java
    └── demo/
        └── hello/
            └── Main.java
```

Nội dung `src/demo.hello/module-info.java`:

```java
module demo.hello {
    requires java.logging;
}
```

Nội dung `src/demo.hello/demo/hello/Main.java`:

```java
package demo.hello;

import java.util.logging.Logger;

public class Main {
    public static void main(String[] args) {
        Logger.getLogger(Main.class.getName()).fine("Đã khởi động");
        System.out.println("Xin chào từ Java " + Runtime.version());
    }
}
```

Đây là mã Java dùng **API chuẩn**, không dùng preview hay incubator.

### 5.2. Biên dịch thành exploded module

Trong thư mục đang chứa `src`, chạy:

```bash
javac --module-source-path src -d mods -m demo.hello
```

Đây là lệnh của **`javac` trong JDK nguồn đầy đủ**. Thư mục `mods/demo.hello` sẽ chứa `module-info.class` và `Main.class`. Không cần tạo `.jmod` của chính ứng dụng chỉ để dùng `jlink`; `--module-path` có thể nhận **exploded modules** hoặc modular JAR.

### 5.3. Dùng `jlink` lấy application module và module nền tảng

Với JDK **đã bật linking from runtime image**:

```bash
jlink \
  --module-path mods \
  --add-modules demo.hello \
  --launcher hello=demo.hello/demo.hello.Main \
  --output hello-image \
  --verbose
```

Trên Windows PowerShell, cùng lệnh viết một dòng:

```powershell
jlink --module-path mods --add-modules demo.hello --launcher hello=demo.hello/demo.hello.Main --output hello-image --verbose
```

Giải thích:

1. `--module-path mods` cung cấp module **`demo.hello` của ứng dụng**.
2. `--add-modules demo.hello` chọn root module; `jlink` giải dependency `java.logging` và `java.base` theo `module-info.java`.
3. Trong JDK linkable thiếu JMOD, nếu module `java.base` **không có trên module path ngoài**, `jlink` lấy các module Java nền tảng từ **runtime image của JDK hiện tại**.
4. `--launcher hello=demo.hello/demo.hello.Main` tạo launcher riêng tên `hello`.
5. `--output hello-image` chỉ định thư mục mới; không ghi đè runtime image nguồn.
6. `--verbose` giúp xác minh nguồn từng module.

### 5.4. Chạy và xác minh

Linux/macOS:

```bash
./hello-image/bin/hello
./hello-image/bin/java --list-modules
./hello-image/bin/java -m demo.hello/demo.hello.Main
```

Windows PowerShell:

```powershell
.\hello-image\bin\hello.exe
.\hello-image\bin\java.exe --list-modules
.\hello-image\bin\java.exe -m demo.hello/demo.hello.Main
```

Chương trình in chuỗi bắt đầu bằng `Xin chào từ Java ...`; phần phiên bản phụ thuộc JDK nguồn. Danh sách module của image phải chứa `demo.hello`, `java.logging` và `java.base`. Nếu image chạy được mà module không đúng như dự kiến, kiểm tra lại đường dẫn `mods` và `module-info.java`.

> **Lưu ý giới hạn:** nếu JDK nguồn báo `Linking from run-time image disabled` và không có JMOD, ví dụ này **không thể được xác nhận là chạy thành công** trên JDK đó. Chọn bản JDK linkable phù hợp hoặc cung cấp trọn bộ JMOD đúng nền tảng/phiên bản, thay vì cố bỏ qua lỗi.

## 6. Khi có và khi không có JMOD: `jlink` chọn nguồn nào?

Mục đích của JEP 493 là mở thêm một nguồn module, **không loại bỏ cách liên kết từ JMOD**. Có thể hình dung:

```text
                      jlink
                        |
          +-------------+-----------------+
          |                               |
    Module path ngoài                Không có java.base
    chứa java.base                    trên module path
          |                               |
    Dùng module đã được           JDK nguồn có capability?
    cung cấp tại đây                     |
                              +----------+-----------+
                              |                      |
                           enabled                disabled
                              |                      |
                       Dùng modules của         Cần JMOD hợp lệ
                       runtime image JDK       theo cơ chế cũ
```

Ở một số bản JDK, cả JMOD và khả năng linkable cùng tồn tại. Khi module cần thiết đã có trên module path, `jlink` sẽ sử dụng đường nguồn tương ứng. `--verbose` sẽ cho biết nó đang dùng `file:/.../java.base.jmod` hay `jrt:/java.base`.

**Hai tình huống rất khác nhau:**

| Tình huống | Cần làm gì? |
| --- | --- |
| Đang có JDK linkable không `jmods`, muốn giảm runtime chứa module Java chuẩn | Dùng `jlink --add-modules ... --output ...`, không chỉ định đường dẫn JMOD giả |
| Đang có JDK truyền thống với `jmods` | Tiếp tục dùng `jlink` bình thường; không cần cố chuyển cách build chỉ để học JEP 493 |
| Có module ứng dụng riêng, JDK linkable không `jmods` | `--module-path mods` cho app; các module nền tảng từ runtime JDK |
| Có JDK thiếu `jmods` **và** capability disabled | Chọn một bộ JDK phù hợp hoặc bộ JMOD tương ứng; đừng xóa/sửa file JDK để “bật” tính năng |
| Cần runtime của hệ điều hành/kiến trúc khác | Cần **bộ module/native artifacts của nền tảng đích**; xem giới hạn cross-link ở phần sau |

## 7. Các giới hạn bắt buộc của việc liên kết từ runtime image

### 7.1. Không tạo “JDK liên kết tiếp” bằng cách đưa `jdk.jlink` vào output

Một giới hạn rõ ràng của JEP 493: khi liên kết **từ runtime image** của một JDK không có JMOD, `jlink` **không cho tạo runtime đích chứa chính module `jdk.jlink`**. Lý do: cơ chế mới đòi thông tin đặc biệt trong JDK nguồn và không cho phép chuỗi link nhiều tầng từ một custom image vừa được tạo.

Đừng coi đây là lỗi khi chương trình ứng dụng chỉ cần `java.base` hoặc `java.logging`. Với các image chạy ứng dụng, **thông thường không cần `jdk.jlink`** trong runtime đích.

Nếu `--bind-services` hoặc một bộ module quá rộng vô tình kéo `jdk.jlink` vào tập module cần liên kết, bạn có thể gặp lỗi. Cách xử lý là **xác định lại đúng tập module/nhà cung cấp dịch vụ cần thiết**, không tự ý thêm `jdk.jlink`.

Một thông báo điển hình từ các bản Temurin khi gặp trường hợp này:

```text
This JDK does not contain packaged modules and cannot be used
to create another image with the jdk.jlink module
```

Thông báo trên phản ánh **giới hạn của link-from-runtime-image**, không phải bằng chứng rằng mọi lệnh `jlink` trên JDK thiếu JMOD đều hỏng.

### 7.2. Không tự cross-link sang nền tảng khác

Ví dụ bạn đang chạy `jlink` trên Windows x64 nhưng muốn tạo runtime Linux ARM64. Runtime image trong JDK Windows chứa mã native dành cho **Windows x64**, không thể cung cấp thư viện native cần thiết cho Linux ARM64. **Chỉ có runtime image của máy nguồn thì không đủ để tạo image nền tảng khác**.

Nếu quy trình build thực sự yêu cầu cross-link, cần **bộ JMOD của JDK nền tảng đích** hoặc quy trình build chạy trực tiếp trên hệ điều hành/kiến trúc đích; phải khớp khả năng tương thích và phiên bản của công cụ. Không ghép bừa module JDK của các bản phát hành khác nhau.

**Khuyến nghị CI/CD:** đơn giản và ít sai hơn là chạy pipeline tạo runtime **trên từng OS/architecture đích**, với một JDK phù hợp của đúng vendor và phiên bản. Nếu chọn cross-link, cần quy trình kiểm thử và quản lý bộ module đích chặt chẽ.

### 7.3. Không giả định module ứng dụng tự động được đóng gói

`jlink` xử lý **JPMS modules**, không tự sao chép mọi thư viện **classpath** vào runtime. Đặc biệt:

- Một JAR không có module descriptor có thể trở thành **automatic module** trên module path; `jlink` **không liên kết automatic module** như một module ứng dụng đầy đủ.
- Ứng dụng Spring/CLI dùng classpath hoặc nested JAR có thể yêu cầu cách đóng gói khác: tạo runtime chứa các module JDK cần thiết, rồi phân phối application JAR và thư viện kèm theo.
- Phụ thuộc được load bằng reflection, `ServiceLoader`, JNI, tài nguyên tùy chọn hoặc tên lớp động có thể **không xuất hiện trong đồ thị `requires` tĩnh**.

Không có `jmods` không làm những hạn chế này biến mất: đây vẫn là hành vi module linking của `jlink`.

### 7.4. Thận trọng với `ALL-MODULE-PATH`

Trên JDK linkable thiếu JMOD, công thức:

```bash
jlink --add-modules ALL-MODULE-PATH --output all-image
```

có thể báo:

```text
Error: --module-path option must be specified with --add-modules ALL-MODULE-PATH
```

Đừng dùng cách cũ để “gom cả JDK” rồi kết luận JEP 493 không hoạt động. **Mục tiêu của custom runtime thường là chọn tập module nhỏ và có chủ đích**; vì vậy hãy khai báo các root module cụ thể. Nếu thật sự muốn xử lý toàn bộ module path, phải cung cấp module path hợp lệ và nhận thức rõ các giới hạn khác (đặc biệt `jdk.jlink`).

## 8. Kiểm kê dependencies với `jdeps` và kiểm thử module động

Để tạo image phục vụ ứng dụng thực tế, cần biết **module nào đang dùng**. `jdeps` của JDK phân tích các phụ thuộc tĩnh từ bytecode.

Với một JAR thông thường:

```bash
jdeps --print-module-deps app.jar
```

Với module ứng dụng `demo.hello` đã biên dịch ở ví dụ trên:

```bash
jdeps --module-path mods --module demo.hello --print-module-deps
```

Kết quả có thể giúp tạo danh sách root module, nhưng **không thay thế test runtime**:

- `jdeps` không thể biết chắc mọi lớp được chọn động theo cấu hình/reflective lookup.
- `ServiceLoader` có thể cần thêm module cung cấp service. `jlink` không tự bind tất cả provider nếu không yêu cầu; `--bind-services` có thể làm image lớn hơn hoặc vô tình đưa module không mong muốn vào.
- TLS/HTTPS, locale, charset, JDBC driver, logging provider, security provider hay thành phần desktop có thể có yêu cầu bổ sung tùy ứng dụng.
- Một module được liên kết **không bảo đảm** application hoạt động đúng trên máy triển khai; còn cần xác minh cấu hình, native dependencies, chính sách bảo mật và tài nguyên.

Ví dụ nếu ứng dụng dùng `HttpClient`, hãy kiểm tra module `java.net.http`. Với tính năng liên quan mật mã, có thể cần module provider như `jdk.crypto.ec` tùy môi trường và thuật toán; **không tự thêm hoặc bỏ provider một cách máy móc**. Đối với API mật mã hậu lượng tử mới, cần kiểm tra provider và JDK đích thay vì giả định toàn bộ tính năng chỉ nằm trong `java.base`.

## 9. Tối ưu kích thước và triển khai có trách nhiệm

### 9.1. Phân biệt hai loại lợi ích kích thước

**JEP 493 giúp giảm dung lượng bản phân phối JDK** bằng cách không cần giữ bản đóng gói `jmods` song song với runtime image. Mục tiêu JEP nêu **xấp xỉ 25% dung lượng JDK**, nhưng con số thực tế **phụ thuộc vendor, hệ điều hành và cách đóng gói**.

Eclipse Temurin từng công bố đối với JDK 24 linkable mức giảm cỡ **35% kích thước file tải về** và **15% dung lượng sau cài đặt**. Đây là số đo **riêng của phân phối Temurin**, không phải mức giảm được bảo đảm cho mọi JDK hoặc mọi custom runtime.

**`jlink` tạo custom runtime nhỏ** chủ yếu nhờ **chọn ít module hơn**, không phải vì JEP 493 tự làm mọi image đích nhỏ thêm 25%. Không được cộng các tỷ lệ này như một phép đo performance.

### 9.2. Một vài tùy chọn hợp lý

Sau khi đã xác minh ứng dụng chạy đúng, bạn có thể thử:

```bash
jlink \
  --add-modules java.base,java.logging \
  --strip-debug \
  --no-header-files \
  --no-man-pages \
  --output runtime-slim
```

Tùy chọn `--strip-debug`, `--no-header-files` và `--no-man-pages` giảm một số thành phần không cần thiết cho runtime sản xuất. **Không bật mọi tối ưu bằng mọi giá**: nếu cần debug, phân tích production hoặc các công cụ đặc biệt, phải cân nhắc thông tin bị loại.

**Chú ý khác biệt theo phiên bản:** cú pháp `--compress` của `jlink` đã có biến thể/thay đổi theo JDK. Nên dùng `jlink --help` hoặc tài liệu của **đúng bản JDK đích** thay vì sao chép một mức nén cũ cho mọi bản Java.

### 9.3. Runtime image không tự cập nhật

Custom runtime image được ghép từ các module của **JDK tại thời điểm build**. Khi JDK nguồn được vá lỗi bảo mật, **image đã tạo không tự nhận bản vá**. Cần:

1. Pin phiên bản/vendor JDK nguồn trong build pipeline.
2. Tạo lại custom runtime sau cập nhật JDK.
3. Chạy kiểm thử regression/smoke, kiểm tra module và native dependencies.
4. Đóng gói và phát hành image mới, cập nhật SBOM/inventory nếu tổ chức dùng.
5. Có kế hoạch rollback ứng dụng và runtime theo cùng version.

Đây là trách nhiệm bảo trì của mọi custom runtime tạo bằng `jlink`, bất kể dùng JMOD hay runtime image làm đầu vào.

## 10. Quy trình chẩn đoán nhanh khi link thất bại

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `jlink --help` báo **disabled**, `jmods` không có | JDK không có khả năng JEP 493 và thiếu JMOD | Dùng JDK linkable hoặc bản JDK/JMOD đầy đủ; không chỉ thêm `--enable-preview` |
| Báo không tìm thấy `java.base` | Module nền tảng không tìm được trên module path và không có fallback hợp lệ | Kiểm tra capability, đúng `jlink`/`JAVA_HOME`, đường dẫn JMOD và phiên bản |
| `--verbose` chỉ ra `file:/.../jmods` thay vì `jrt:/` | `jlink` đang lấy JMOD do nguồn đó khả dụng | Bình thường nếu đang cố tình dùng nguồn JMOD; không phải lỗi |
| Thông báo không thể tạo image chứa `jdk.jlink` | Giới hạn không cho multi-hop linking trong JDK thiếu JMOD | Loại `jdk.jlink` khỏi output và xem lại `--bind-services`/module roots |
| `ALL-MODULE-PATH` yêu cầu `--module-path` | Cú pháp chọn toàn bộ module path không có nguồn rõ ràng | Khai báo root module cụ thể, hoặc cung cấp module path hợp lệ |
| `Module ... not found` cho module ứng dụng | Chưa biên dịch/đóng gói app module, đường dẫn `mods` sai hoặc dependency thiếu | Kiểm tra `module-info.java`, `javac`, `--module-path` và tên module |
| `jlink` từ chối automatic module | JAR không phải explicit module phù hợp | Modular hóa ứng dụng hoặc phân phối classpath JAR bên ngoài image |
| Chạy image rồi gặp `ClassNotFoundException`/`ServiceConfigurationError` | Phụ thuộc động, provider hoặc thư viện ứng dụng chưa được đóng gói | Bổ sung module/provider phù hợp; kiểm thử luồng chạy thực tế |
| Image khác OS/architecture không chạy | Native runtime phụ thuộc nền tảng | Tạo image trên nền tảng đích hoặc dùng target JMOD tương thích |
| Sau cập nhật JDK image cũ còn CVE | Image không tự cập nhật | Rebuild, test và redeploy image |

### 10.1. Không nhầm lỗi cũ của `jpackage` là giới hạn hiện tại

Một số hướng dẫn cũ về Temurin JDK 24 ghi rằng `jpackage` mặc định có thể kéo `jdk.jlink` và gây lỗi khi tạo image từ JDK linkable không có JMOD. **Adoptium xác nhận lỗi liên quan JDK-8345185 đã được sửa trong JDK 24.0.2**. Vì thế không nên trình bày workaround của một bản phát hành cũ như thao tác bắt buộc cho mọi JDK hiện nay. Tuy nhiên **giới hạn nền tảng về không chứa `jdk.jlink` khi link từ runtime image vẫn còn cần hiểu**; nếu có lỗi, kiểm tra bản JDK và cấu hình module thật.

## 11. Kiểm thử image ở bốn lớp

Đừng chỉ nhìn thấy thư mục `hello-image` là kết luận đã thành công:

1. **Kiểm tra nguồn:** `jlink --help` báo enabled nếu đang dùng đường link-from-runtime-image; `--verbose` cho thấy module nền tảng đến từ `jrt:/`.
2. **Kiểm tra module:** chạy `<image>/bin/java --list-modules`; danh sách phải có root modules và dependencies cần thiết, không vô tình include công cụ build.
3. **Kiểm tra chức năng:** chạy launcher của ứng dụng, gọi endpoint quan trọng, kiểm tra locale, TLS, charset, logging, security providers và dữ liệu thật trong môi trường test.
4. **Kiểm tra triển khai:** trên đúng OS/CPU mục tiêu, xác minh startup, heap/RSS, native dependencies, permissions, certificate store, cơ chế quan sát, backup và security updates.

### Checklist đưa vào CI

```text
[ ] Đúng vendor/phiên bản Java đã pin
[ ] Đúng jlink binary và capability đã được kiểm tra
[ ] Module ứng dụng đã compile thành JPMS module (hoặc chiến lược classpath rõ ràng)
[ ] jdeps/dependency review không bỏ sót module/provider cần dùng
[ ] jlink exit code = 0, output mới, không dùng nhầm thư mục cũ
[ ] java --list-modules có tập module kỳ vọng
[ ] Smoke test ứng dụng bằng java/launcher TRONG image mới
[ ] Test trên đúng hệ điều hành và kiến trúc đích
[ ] Không cần/cố include jdk.jlink khi link từ runtime image
[ ] Có quy trình cập nhật/rebuild runtime khi JDK phát hành bản vá
```

**Gợi ý về khả năng quan sát:** ghi lại đầu ra `java --version`, `jlink --version`, module list và danh sách root modules đã chọn cùng artifact build. Điều này giúp phát hiện tình trạng "chạy đúng JDK version nhưng khác vendor và capability" trong môi trường nhiều máy.

## 12. Bài tập thực hành và đáp án gợi ý

### Bài 1 — Phân loại bản JDK

Máy A: `Linking from run-time image enabled`, không có `jmods`. Máy B: `disabled`, có `jmods`. Máy C: `disabled` và không có `jmods`. Với từng máy, có thể chạy `jlink --add-modules java.base --output rt-base` mà không chỉ định module path không?

**Gợi ý:** A dùng đường runtime image; B dùng JMOD truyền thống; C không đủ dữ kiện nguồn module để liên kết và cần sửa môi trường JDK.

### Bài 2 — Đọc output `--verbose`

Giải thích khác biệt giữa:

```text
java.base jrt:/java.base (run-time image)
```

và:

```text
java.base file:///some-jdk/jmods/java.base.jmod
```

**Gợi ý:** Cùng là module `java.base`, nhưng nguồn dữ liệu liên kết khác nhau; chỉ số phiên bản JDK không tự cho biết đường nào được chọn.

### Bài 3 — Tạo module ứng dụng

Biên dịch `demo.hello` và liên kết thành `hello-image`. Kiểm tra `--list-modules` có ít nhất `demo.hello`, `java.logging` và `java.base`. Điều gì xảy ra nếu bỏ `--module-path mods`?

**Gợi ý:** `jlink` không tự phát hiện module ứng dụng từ thư mục làm việc; thiếu nó có thể dẫn đến `Module demo.hello not found`.

### Bài 4 — Phân tích giới hạn

Một đội muốn dùng runtime `hello-image` vừa tạo để chạy `hello-image/bin/jlink` và tiếp tục tạo một image khác, trong khi JDK nguồn dùng JEP 493 không có JMOD. Tại sao thiết kế này không phù hợp?

**Gợi ý:** Image tạo theo đường runtime-image-linking không được chứa `jdk.jlink`; hãy giữ **JDK nguồn đầy đủ và phù hợp** trong build pipeline, không tạo chuỗi build từ runtime đầu ra.

### Bài 5 — Sửa quan niệm sai

Nhận định nào đúng?

- "JDK 25 luôn link không JMOD được vì phiên bản lớn hơn 24." **Sai**: còn phụ thuộc cách bản JDK đó được build.
- "Chỉ cần xóa `jmods` là bật JEP 493." **Sai**.
- "`jlink` tạo native binary không cần JVM." **Sai**.
- "Custom runtime image có thể cần rebuild sau khi JDK phát hành security update." **Đúng**.
- "JEP 493 loại bỏ nhu cầu cung cấp module ứng dụng trên `--module-path`." **Sai**.

### Bài 6 — Thiết kế quy trình triển khai

Bạn triển khai một app Java 25 trên Windows và Linux, sử dụng logging, HTTP/TLS và một provider mật mã. Hãy mô tả:

1. Chọn JDK vendor/version và kiểm tra capability thế nào.
2. Xác định module ứng dụng, các module Java và service providers ra sao.
3. Xây image trên từng nền tảng thế nào.
4. Kiểm thử nào bảo đảm không thiếu provider hoặc native dependency.
5. Làm thế nào để phát hành lại image khi JDK được vá bảo mật.

**Gợi ý:** lập module inventory, dùng `jdeps` cộng kiểm thử thực tế, dùng `jlink --verbose`, không cross-link dựa vào image của OS khác và không bỏ quy trình rebuild runtime.

## 13. Tài liệu tham khảo chính thức

- [OpenJDK — JEP 493: Linking Run-Time Images without JMODs](https://openjdk.org/jeps/493): mục tiêu, cách bật lúc build và các giới hạn của liên kết từ runtime image (Java 24).
- [Oracle Java 24 — Tài liệu công cụ `jlink`](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jlink.html): `--add-modules`, `--module-path`, `--verbose`, `--bind-services`, custom runtime và trách nhiệm cập nhật image.
- [Oracle Java 25 — Tài liệu công cụ `jlink`](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jlink.html): đối chiếu cách dùng trên bản JDK LTS có phiên bản mới hơn.
- [dev.java — Creating Runtime and Application Images with jlink](https://dev.java/learn/creating-runtime-and-application-images-with-jlink/): bài hướng dẫn hiện đại về module graph, application images, services và giới hạn của `jlink`.
- [Eclipse Adoptium — Eclipse Temurin JDK 24 enables JEP 493](https://adoptium.net/en-GB/news/2025/08/eclipse-temurin-jdk24-JEP493-enabled): minh họa `jlink --help`, `--verbose` đọc `jrt:/` khi không có JMOD, các trường hợp `jdk.jlink`, `jpackage` và `ALL-MODULE-PATH`.
- [OpenJDK JDK source — cấu hình `--enable-linkable-runtime`](https://github.com/openjdk/jdk/blob/master/make/autoconf/jdk-options.m4): thể hiện tính năng là **build-time capability**, có thể do vendor chọn.

**Tóm tắt cần nhớ:** **Không có `jmods` không đồng nghĩa `jlink` không hoạt động.** Nếu JDK được dựng với **`Linking from run-time image enabled`** (JEP 493 từ Java 24), `jlink` có thể lấy **các module JDK từ runtime image hiện tại** và kết hợp với module ứng dụng được cung cấp riêng. Kiểm tra capability, dùng `--verbose` để xác nhận nguồn module, không cố đưa `jdk.jlink` vào image đích, không giả định cross-link tự động, và luôn kiểm thử/rebuild custom runtime khi triển khai.
