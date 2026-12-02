# Đóng gói runtime theo JDK đích bằng jlink, jpackage khi phù hợp

Khi phân phối ứng dụng Java, có thể yêu cầu người dùng tự cài một JDK/JRE tương thích hoặc đóng gói kèm một runtime image do mình kiểm soát. Với lựa chọn thứ hai, `jlink` tạo runtime image chỉ gồm các module cần thiết; `jpackage` tạo application image và bộ cài native theo nền tảng như EXE/MSI, DEB/RPM, PKG/DMG.

Hai công cụ thuộc JDK và được dùng ở giai đoạn build/release. Runtime image được tạo ra là sản phẩm khác: nó chứa Java runtime và các module cần chạy ứng dụng, thường không chứa compiler, công cụ đóng gói hay tài liệu phát triển. Máy build cần một JDK đầy đủ; máy người dùng chỉ cần runtime image đi kèm ứng dụng.

Bài này dựa trên tài liệu Oracle JDK 27 hiện hành. Điểm cần đặc biệt chú ý là từ JDK 25, `jpackage` không tự động đưa service bindings vào runtime image. Nếu ứng dụng cần provider module qua `ServiceLoader`, phải yêu cầu `--bind-services` qua `--jlink-options` hoặc tự tạo runtime image bằng `jlink`.

## 1. Khi nào nên đóng gói runtime riêng?

Đóng gói runtime riêng có lợi khi cần:

- Phân phối ứng dụng desktop mà người dùng không phải tự cài Java.
- Kiểm soát JDK feature release, vendor, bản cập nhật và module được phép chạy.
- Giảm dung lượng so với việc phân phối cả JDK.
- Tạo launcher, shortcut, file association và installer quen thuộc với từng hệ điều hành.
- Giảm sự cố do ứng dụng vô tình chạy bằng Java khác với Java đã kiểm thử.

Không phải mọi ứng dụng đều cần `jlink` hoặc `jpackage`:

| Kiểu triển khai | Cách phù hợp |
|---|---|
| Ứng dụng CLI/server chạy trong môi trường đã quản lý JDK | Phân phối JAR/container và ghi rõ JDK tối thiểu; không cần installer native |
| Ứng dụng modular cần runtime nhỏ, cố định | Tạo custom runtime bằng `jlink` |
| Ứng dụng desktop cần installer native, launcher và runtime kèm theo | Dùng `jpackage`; có thể để công cụ tự gọi `jlink` |
| Ứng dụng cần runtime image đã được tùy biến sâu | Chạy `jlink` riêng, kiểm thử image rồi truyền `--runtime-image` cho `jpackage` |
| Ứng dụng phụ thuộc nhiều plugin/JAR động hoặc native library phức tạp | Đánh giá kỹ module closure; có thể dùng runtime đầy đủ hơn hoặc cung cấp JDK do tổ chức quản lý |

Một runtime nhỏ hơn không tự động có nghĩa là ứng dụng an toàn hơn hoặc nhanh hơn. Mục tiêu là tạo runtime đủ dùng, có thể cập nhật và kiểm thử được.

## 2. Phân biệt JDK build-time và runtime được phân phối

`jlink`, `jpackage`, `jdeps` và `jmod` là công cụ của JDK. Chúng cần có trên máy build/release, không phải yêu cầu để chạy ứng dụng đã đóng gói.

| Thành phần | Vai trò | Có cần trên máy người dùng? |
|---|---|---|
| JDK đầy đủ | Chứa compiler, JDK tools, module metadata và công cụ đóng gói | Không, nếu ứng dụng đã kèm runtime |
| `jdeps` | Phân tích dependency của class/JAR/module | Không |
| `jlink` | Tạo runtime image từ module và dependency | Không |
| `jpackage` | Tạo application image hoặc installer native | Không |
| `jmod` | Tạo/kiểm tra JMOD archive phục vụ module packaging | Không |
| Runtime image | Chứa Java launcher, runtime modules và thư viện native cần chạy | Có, nếu ứng dụng đóng gói runtime |
| JAR/module ứng dụng và tài nguyên | Logic, cấu hình, resource của ứng dụng | Có |

`jlink` thường lấy module JDK từ thư mục `jmods` của JDK build. Một runtime image được tạo ra không phải bản sao đầy đủ của JDK: thông thường không có `javac`, `javadoc`, `jdeps`, `jlink`, `jpackage`, source archive hoặc tài liệu phát triển. `jpackage` mặc định còn truyền các tùy chọn strip native commands, debug info, man pages và header files cho `jlink`.

Vì vậy:

- CI/release agent phải cài một JDK phù hợp để chạy công cụ.
- `JAVA_HOME` dùng để build runtime phải trỏ tới JDK có module/JMOD tương thích với mục tiêu phát hành.
- Không cần cài JDK cho người dùng cuối khi runtime image đã được đóng gói đầy đủ.
- Nếu ứng dụng thực sự cần biên dịch Java tại runtime qua Java Compiler API, phải thiết kế và kiểm thử riêng module/runtime cần thiết; đừng giả định runtime image tối giản có `jdk.compiler`.

## 3. Module graph và module closure

`jlink` tạo image từ các module, không phải từ danh sách package tùy ý. Đầu vào có thể là:

- Module JDK trong thư mục `jmods`.
- Modular JAR có `module-info.class`.
- JMOD archive.
- Thư mục module đã giải nén (exploded module).

Module được chỉ định bằng `--add-modules` là root của quá trình link. `jlink` thêm các module root cùng dependency closure mà module system phân giải được, bao gồm các module được yêu cầu qua `requires`.

Ví dụ:

    jlink ^
      --module-path "%JAVA_HOME%\jmods;mods" ^
      --add-modules com.example.desktop,java.logging,java.sql ^
      --output build\runtime ^
      --strip-debug ^
      --no-header-files ^
      --no-man-pages ^
      --compress=zip-6

Ví dụ trên dùng Windows cmd.exe và dấu chấm phẩy phân cách module path. Trên Linux/macOS, module path dùng dấu hai chấm:

    jlink \
      --module-path "$JAVA_HOME/jmods:mods" \
      --add-modules com.example.desktop,java.logging,java.sql \
      --output build/runtime \
      --strip-debug \
      --no-header-files \
      --no-man-pages \
      --compress=zip-6

`com.example.desktop` là module ứng dụng trên module path `mods`; `java.logging` và `java.sql` được thêm tường minh để thể hiện dependency ứng dụng cần. Nếu các module đó đã nằm trong closure, việc thêm tường minh không tạo bản sao.

### Phân tích dependency bằng jdeps

Với JAR/class/module có thể phân tích tĩnh, `jdeps --print-module-deps` xuất danh sách module dạng dấu phẩy, có thể đưa vào `jlink --add-modules`.

    jdeps --multi-release 27 ^
      --recursive ^
      --print-module-deps ^
      --class-path "lib/*" ^
      app.jar

Nếu JAR có dependency dạng multi-release, `--multi-release 27` yêu cầu phân tích phiên bản class phù hợp. Đảm bảo classpath có đủ thư viện ứng dụng để kết quả không bị thiếu dependency.

Có thể dùng output của `jdeps` làm điểm bắt đầu:

    jdeps --multi-release 27 --recursive --print-module-deps --class-path "lib/*" app.jar

Đọc và review danh sách module, sau đó truyền danh sách đã duyệt vào `jlink`. Không đưa output chưa được kiểm tra thẳng vào lệnh sản xuất.

### Giới hạn của phân tích tĩnh

`jdeps` phân tích dependency từ bytecode và module graph. Nó không thể tự suy ra đầy đủ mọi dependency được nạp động:

- Class được nạp bằng reflection hoặc tên class đọc từ cấu hình.
- Provider được tìm qua `ServiceLoader` hoặc file `META-INF/services`.
- Plugin JAR được tải từ thư mục bên ngoài.
- Native library được nạp qua JNI hoặc FFM.
- Resource, locale, font, image codec và file cấu hình được đọc theo tên lúc runtime.
- Module được ứng dụng bật tùy theo feature flag hoặc môi trường.

Vì vậy, cần bổ sung module root theo kiến trúc và kiểm thử. `jdeps --ignore-missing-deps` chỉ bỏ qua dependency bị thiếu khi phân tích; nó không làm dependency đó biến mất. Không dùng tùy chọn này để che một module chưa được đưa vào runtime.

### `--limit-modules`

`--limit-modules` giới hạn tập module mà module system có thể quan sát tới closure của các module được chỉ định, cộng với main module và các module được thêm qua `--add-modules`. Đây là công cụ thu hẹp không gian module, không phải cách mặc định để giảm kích thước image.

Chỉ dùng khi đã biết module graph và đã chạy regression test. Nếu giới hạn quá chặt, service provider, module nạp động hoặc dependency tùy chọn có thể không còn resolve được.

## 4. Service binding và ServiceLoader

Một số API sử dụng service provider thay vì tham chiếu implementation trực tiếp. Ví dụ: provider của logging, JDBC, security, locale, charset hoặc service riêng của ứng dụng.

Trong modular application, module tiêu thụ service khai báo `uses`, còn module cung cấp khai báo `provides ... with ...`:

    module com.example.desktop {
        requires java.sql;
        uses java.sql.Driver;
    }

    module com.example.jdbc.provider {
        requires java.sql;
        provides java.sql.Driver
            with com.example.jdbc.ExampleDriver;
    }

`jlink --bind-services` liên kết các module provider của service và dependency của chúng vào runtime image. Các provider module phải có trên module path mà `jlink` quan sát được.

Có thể xem gợi ý provider bằng:

    jlink --module-path "%JAVA_HOME%\jmods;mods" ^
      --suggest-providers java.sql.Driver

Sau đó tạo image có service binding:

    jlink --module-path "%JAVA_HOME%\jmods;mods" ^
      --add-modules com.example.desktop ^
      --bind-services ^
      --output build\runtime

### Thay đổi quan trọng từ JDK 25

Từ JDK 25, runtime image do `jpackage` tạo không còn bao gồm service bindings theo mặc định. Trước JDK 25, `jpackage` đã đưa các provider bindings vào image. Do đó, nâng từ JDK 24 trở xuống lên JDK 25+ có thể làm mất provider module dù source và lệnh `jpackage` gần như không đổi.

Nếu ứng dụng cần các service provider module, truyền `--bind-services` qua `--jlink-options`. Khi tự chỉ định `--jlink-options`, hãy truyền cả các tùy chọn mặc định mà bạn muốn giữ:

    jpackage ^
      --name ExampleDesktop ^
      --input build\input ^
      --main-jar example-desktop.jar ^
      --jlink-options "--strip-native-commands --strip-debug --no-man-pages --no-header-files --bind-services"

Nếu bỏ các tùy chọn strip mặc định khỏi danh sách trên, image có thể giữ lại thêm native commands, debug information, man pages hoặc header files. Hãy chọn có chủ đích.

Lưu ý:

- `--bind-services` chỉ xử lý provider module mà module system có thể quan sát; nó không tự đóng gói mọi plugin JAR tùy ý.
- Với ứng dụng classpath dùng `META-INF/services`, các JAR provider vẫn phải được đưa vào application input/classpath theo cấu hình launcher.
- Với provider được nạp động, hãy kiểm tra `uses`, `provides`, module path, service configuration và kết quả `ServiceLoader` trên chính runtime image đã tạo.
- Có thể thêm module provider bằng `--add-modules` nếu biết chính xác provider cần thiết; đây là lựa chọn tường minh thay cho bind tất cả provider phù hợp.

## 5. Các plugin hữu ích của jlink

JDK 27 hỗ trợ các plugin được liệt kê trong `jlink --list-plugins`. Chỉ dùng plugin được tài liệu hóa cho đúng JDK đang build.

| Tùy chọn | Tác dụng | Lưu ý |
|---|---|---|
| `--strip-debug` | Loại debug information khỏi image | Giảm dung lượng; giữ debug symbols riêng ở build pipeline nếu cần chẩn đoán |
| `--no-header-files` | Không đóng gói native header files | Thường phù hợp runtime production |
| `--no-man-pages` | Không đóng gói man pages | Thường phù hợp runtime production |
| `--compress=zip-0` đến `zip-9` | Nén resource trong image | JDK 27 mặc định `zip-6`; đo cân bằng kích thước và thời gian khởi động |
| `--include-locales` | Chỉ giữ locale data được chọn | Phải thêm module `jdk.localedata` |
| `--order-resources` | Đặt thứ tự resource theo pattern | Chỉ dùng sau khi đo hiệu quả thực tế |
| `--generate-cds-archive` | Tạo CDS archive nếu image hỗ trợ | Kiểm thử workload và môi trường mục tiêu |

Ví dụ chỉ giữ locale tiếng Anh và tiếng Nhật:

    jlink --module-path "%JAVA_HOME%\jmods;mods" ^
      --add-modules com.example.desktop,jdk.localedata ^
      --include-locales=en,ja ^
      --output build\runtime

Các giá trị compression cũ `--compress=0`, `--compress=1`, `--compress=2` đã deprecated trong JDK 27. Dùng dạng `zip-0` đến `zip-9`; không sao chép nguyên các lệnh từ tài liệu JDK cũ.

Không xóa resource hoặc module chỉ vì chúng không xuất hiện trong đường chạy test thông thường. Hãy kiểm tra các locale, timezone, charset, provider, font, TLS/security provider và feature tùy chọn mà ứng dụng thực sự hỗ trợ.

## 6. Runtime image không tự bao gồm mọi dependency của ứng dụng

`jlink` đóng gói module runtime. `jpackage` đóng gói application image dựa trên các file đầu vào và runtime image. Các thành phần sau vẫn phải được quản lý riêng:

| Thành phần | Cách đưa vào |
|---|---|
| JAR classpath của ứng dụng | Thư mục `--input` và cấu hình launcher |
| Modular JAR ứng dụng | Module path khi link/package |
| Plugin JAR được nạp động | Application input/plugin directory và cấu hình nạp |
| File cấu hình, template, license | `--input` hoặc `--app-content` |
| Native DLL/SO/dylib | Đưa vào app content phù hợp và cấu hình đường dẫn nạp |
| Database driver/provider | Dependency ứng dụng hoặc provider module; kiểm thử service binding |
| Locale data | Module `jdk.localedata` và `--include-locales` khi cần |
| Native dependency của OS | Kiểm tra runtime library, ABI, kiến trúc và yêu cầu cài đặt hệ thống |

Ví dụ ứng dụng dùng JNI cần DLL/SO tương ứng với OS và CPU đích. `jlink` không tự tìm và đóng gói mọi file native được `System.loadLibrary()` nạp qua tên động. Phải đưa đúng file vào application image, cấu hình vị trí tìm và kiểm thử trên máy sạch.

Với `jpackage --input`, mọi file trong thư mục input được đưa vào application image. Không để thư mục này chứa source, secret, file test, credential hoặc artifact không cần phân phối. `--app-content` có thể thêm file/thư mục ngoài input. Trên macOS, nội dung bổ sung phải phù hợp cấu trúc bundle, ví dụ nằm trong `Resources` hoặc vị trí hợp lệ dưới `Contents`.

## 7. Dùng jpackage tạo application image và installer

`jpackage` tạo ứng dụng tự chứa bằng cách kết hợp application files, launcher và Java runtime image. Nếu không truyền `--runtime-image`, công cụ dùng `jlink` để tạo runtime. Nếu đã có runtime image tùy biến, truyền `--runtime-image` để đóng gói image đó.

Các loại output JDK 27:

| `--type` | Nền tảng | Kết quả |
|---|---|---|
| `app-image` | Windows, macOS, Linux | Thư mục application image để chạy/thử nghiệm |
| `exe`, `msi` | Windows | Installer |
| `deb`, `rpm` | Linux | Package cho hệ sinh thái Debian/Red Hat |
| `pkg`, `dmg` | macOS | Installer package hoặc disk image |

### Bắt đầu từ JAR không modular

    jpackage ^
      --type app-image ^
      --name ExampleDesktop ^
      --input build\input ^
      --main-jar example-desktop.jar ^
      --main-class com.example.desktop.Main ^
      --app-version 2.4.0 ^
      --vendor "Example Company" ^
      --dest build\package

Với ứng dụng không modular, `jpackage` tạo runtime có tập module JDK mà classpath application thường nhận qua launcher Java. Đây là đường đóng gói đơn giản, nhưng không tương đương với việc tự xác định module closure nhỏ nhất cho ứng dụng modular.

### Đóng gói modular application

    jpackage ^
      --type app-image ^
      --name ExampleDesktop ^
      --module-path "mods;%JAVA_HOME%\jmods" ^
      --module com.example.desktop/com.example.desktop.Main ^
      --add-modules java.sql ^
      --dest build\package

Với modular application, runtime image gồm main module và transitive closure của dependency. `--add-modules` thêm module root khác khi ứng dụng cần module ngoài closure tự động.

### Đóng gói từ runtime image đã tạo riêng

    jlink --module-path "%JAVA_HOME%\jmods;mods" ^
      --add-modules com.example.desktop ^
      --bind-services ^
      --strip-debug ^
      --no-header-files ^
      --no-man-pages ^
      --compress=zip-6 ^
      --output build\runtime

    jpackage ^
      --type app-image ^
      --name ExampleDesktop ^
      --input build\input ^
      --main-jar example-desktop.jar ^
      --runtime-image build\runtime ^
      --dest build\package

`--runtime-image` cho phép dùng image đã được kiểm thử/tùy biến. `jpackage` sẽ sao chép runtime đó vào application image; không gọi `jlink` để tạo lại runtime.

### Kiểm thử trước khi tạo installer

Nên tạo `--type app-image` trước:

1. Chạy launcher trong application image.
2. Xác nhận `bin/java --list-modules` hiển thị module cần thiết.
3. Kiểm thử service provider, resource, locale, JNI và file cấu hình.
4. Chạy test trên máy/VM sạch không cài JDK.
5. Chỉ sau khi image đạt yêu cầu mới tạo EXE/MSI, DEB/RPM hoặc PKG/DMG.

Đừng chỉ chạy ứng dụng trên máy build vì máy này có thể vô tình cung cấp module, DLL, font hoặc file cấu hình nằm ngoài package.

## 8. Launcher, JVM options và metadata

`jpackage` có thể tạo launcher riêng, truyền tham số mặc định và cấu hình JVM options:

- `--arguments`: đối số mặc định truyền cho main class.
- `--java-options`: option truyền cho Java runtime, ví dụ heap size hoặc system property.
- `--add-launcher`: tạo launcher phụ với file properties riêng.
- `--icon`, `--description`, `--vendor`, `--app-version`, `--copyright`: metadata và nhận diện ứng dụng.
- `--file-associations`: đăng ký loại file mà ứng dụng mở.
- `--win-menu`, `--win-shortcut`, `--linux-shortcut`: tích hợp menu/shortcut theo nền tảng.

Ví dụ:

    jpackage ^
      --type exe ^
      --name ExampleDesktop ^
      --input build\input ^
      --main-jar example-desktop.jar ^
      --java-options Xms256m ^
      --java-options Xmx2g ^
      --arguments "--profile desktop" ^
      --win-menu ^
      --win-shortcut ^
      --icon packaging\example.ico ^
      --app-version 2.4.0 ^
      --vendor "Example Company"

Các JVM options được đóng vào launcher config; người dùng không thể tự truyền JVM options như tham số ứng dụng thông thường. Vì vậy, chỉ đưa vào các giá trị phù hợp với mọi máy đích. Tránh ghi credential, token hoặc secret trong launcher properties.

## 9. Yêu cầu nền tảng và giới hạn cross-platform

`jpackage` không tạo installer cho hệ điều hành khác với hệ điều hành đang chạy công cụ. Mỗi định dạng native phải được build trên nền tảng đích:

| Nền tảng build | Định dạng | Điều kiện đáng chú ý |
|---|---|---|
| Linux | DEB, RPM | Red Hat cần `rpm-build`; Ubuntu cần `fakeroot` |
| macOS | PKG, app trong DMG | Xcode command-line tools cần cho `--mac-sign` và tùy chỉnh DMG icon |
| Windows | EXE, MSI | Cần WiX Toolset 3.0 trở lên theo tài liệu JDK 27 |

Để phát hành nhiều nền tảng, tạo job CI riêng cho Windows, macOS và từng họ Linux cần hỗ trợ. Cũng phải phân biệt kiến trúc CPU: x64 và AArch64 cần runtime/native library phù hợp. Không lấy runtime image Windows rồi đóng gói thành DMG, hoặc lấy image x64 chạy trên ARM mà không có kiểm thử tương thích.

Ngoài yêu cầu của `jpackage`, runtime native còn phụ thuộc ABI của OS, system libraries, C runtime, GPU/desktop stack hoặc driver. Một package có thể được tạo thành công nhưng vẫn lỗi trên máy sạch nếu thiếu native dependency bên ngoài.

## 10. Ký ứng dụng và installer

`jpackage` hỗ trợ tùy chọn ký trực tiếp trên macOS qua `--mac-sign`. JDK 27 không cung cấp một tùy chọn ký Authenticode tương đương cho Windows hoặc cơ chế ký repository Linux; các bước đó thuộc pipeline phát hành của nền tảng.

### macOS

Để phân phối ngoài Mac App Store, Oracle hướng dẫn dùng certificate `Developer ID Application` cho application bundle và `Developer ID Installer` cho installer package khi cần. `jpackage --mac-sign` cùng `--mac-signing-key-user-name` và các tùy chọn keychain/entitlements có thể ký bundle.

Ví dụ:

    jpackage \
      --type dmg \
      --name ExampleDesktop \
      --input build/input \
      --main-jar example-desktop.jar \
      --mac-sign \
      --mac-signing-key-user-name "Example Team"

Lệnh minh họa trên phải chạy trên macOS với identity/keychain hợp lệ và Xcode command-line tools. Sau ký, quy trình phân phối Developer ID thường còn cần notarization. Dùng `notarytool` của Xcode để submit, xem trạng thái/log và `stapler` để gắn ticket vào artifact. `altool` đã bị Apple ngừng nhận cho notarization từ 1/11/2023; không dùng workflow cũ này.

### Windows

Tạo EXE/MSI bằng `jpackage`, sau đó ký binary/installer bằng Authenticode qua Windows SDK SignTool hoặc dịch vụ ký được quản lý. Ký các executable/DLL/installer mà người dùng nhận được, tạo timestamp đáng tin cậy và xác minh signature trong release pipeline.

Ví dụ khái quát với SignTool:

    signtool sign /a /fd SHA256 /tr https://timestamp.example.com /td SHA256 ExampleDesktop.exe
    signtool verify /pa /v ExampleDesktop.exe

Không đưa password PFX hoặc private key vào command line/log. Dùng certificate store, HSM hoặc managed signing service và bảo vệ quyền truy cập khóa. Ký launcher/installer sau khi package hoàn tất; nếu sửa file sau khi ký, chữ ký không còn hợp lệ.

### Linux

`jpackage` tạo DEB/RPM nhưng không ký repository metadata thay cho hệ thống phân phối. Tổ chức thường ký package/repository metadata trong bước release riêng bằng công cụ và khóa phù hợp với APT/YUM/DNF hoặc repository manager. Người dùng cần có thể xác minh nguồn package và tính toàn vẹn trước khi cài.

Ký code và ký package/repository giải quyết hai lớp khác nhau. Cần định nghĩa rõ artifact nào được ký, chữ ký được xác minh ở đâu và cách luân chuyển/thu hồi khóa.

## 11. Native runtime và các dependency hệ thống

Runtime image chứa thư viện native của JDK cần cho Java runtime, nhưng không thể thay thế toàn bộ thư viện hệ thống mà ứng dụng hoặc JNI yêu cầu.

Đặc biệt:

- Windows runtime image do `jpackage` tạo có thể chứa Microsoft runtime libraries được bundle cùng JDK. Nếu ứng dụng cần version MS runtime khác, nhà phát hành phải bổ sung/thay thế theo yêu cầu.
- JNI library phải đúng OS/CPU architecture và ABI.
- JavaFX, driver, browser engine, codec hoặc thư viện native ngoài JDK phải được quản lý riêng.
- Ứng dụng desktop có thể cần font, certificate store, desktop integration hoặc thư viện đồ họa có sẵn trên hệ điều hành.
- Không copy native library từ máy build vào package nếu không biết nguồn gốc, version và license.

Kiểm thử trên image/VM sạch là cách phát hiện dependency vô tình được cung cấp bởi máy phát triển.

## 12. Kiểm thử runtime image và installer

Sau khi tạo image, kiểm tra module list:

    build\runtime\bin\java --list-modules

Kiểm tra launcher và runtime:

    build\package\ExampleDesktop\bin\ExampleDesktop.exe

Đường dẫn launcher thực tế khác nhau giữa Windows, macOS và Linux; kiểm tra cấu trúc image theo nền tảng. Với package đã cài, thử chạy từ installation directory mặc định và một đường dẫn có khoảng trắng.

Ma trận test tối thiểu:

| Nhóm | Kiểm tra |
|---|---|
| Runtime | Chạy trên máy không cài JDK; xác nhận version và architecture |
| Module | `--list-modules` có module bắt buộc; không thiếu module tùy chọn |
| Service | `ServiceLoader` tìm thấy provider mong đợi, đặc biệt với JDK 25+ |
| Resource | Config, locale, font, template, certificate và file data được tìm đúng |
| Native | JNI/FFM load thành công trên OS/architecture đích |
| Launcher | JVM options, application arguments, working directory và environment |
| Installer | Cài mới, nâng cấp, gỡ cài đặt, shortcut, file association |
| Signing | Signature hợp lệ, timestamp/notarization ticket hợp lệ |
| Update | Bản cập nhật thay được runtime cũ và có quy trình rollback |

## 13. Cập nhật và vòng đời custom runtime

Custom runtime image không tự cập nhật theo JDK trên máy người dùng. Nhà phát triển chịu trách nhiệm tạo và phân phối runtime image mới khi JDK có security update hoặc bug fix. Oracle nêu rõ trách nhiệm cập nhật custom runtime images thuộc về developer.

Quy trình release nên:

1. Theo dõi security update của JDK vendor/feature release đang dùng.
2. Cập nhật JDK build image và chạy lại `jdeps`/`jlink`.
3. Tạo lại runtime image với module/service closure đã duyệt.
4. Chạy regression, security và native compatibility tests.
5. Tạo lại installer, ký và notarize artifact nếu nền tảng yêu cầu.
6. Phát hành bản cập nhật ứng dụng/runtime với version và checksum rõ ràng.
7. Giữ chính sách hỗ trợ các runtime image cũ và thời hạn kết thúc hỗ trợ.

Không chỉ cập nhật JAR ứng dụng rồi để runtime image cũ vô thời hạn. JDK security fix không tự xuất hiện trong image đã đóng gói trước đó.

## 14. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Chỉ thêm module nhìn thấy trong source code | Thiếu module được nạp động | Dùng `jdeps`, inventory reflection/ServiceLoader/JNI và test runtime |
| Nghĩ `jlink` tự đóng gói toàn bộ JAR ứng dụng | Application JAR/resource không có trong runtime image | Dùng `jpackage --input` hoặc modular application module path |
| Quên `--bind-services` với JDK 25+ `jpackage` | Provider module không có trong runtime image | Truyền `--bind-services` qua `--jlink-options` hoặc add provider module tường minh |
| Nghĩ `--bind-services` quét mọi plugin classpath | Provider JAR động không được link | Đóng gói JAR vào app input và cấu hình classpath/service file |
| Dùng `--limit-modules` quá sớm | Module/service tùy chọn không resolve được | Chỉ giới hạn sau khi có module graph và regression test |
| Chỉ test trên máy có JDK đầy đủ | Máy người dùng thiếu module/native library | Test application image trên VM sạch |
| Dùng runtime image sai OS/architecture | Không chạy hoặc native load thất bại | Build/test theo từng nền tảng và kiến trúc |
| Dùng `--jlink-options --bind-services` mà quên option mặc định | Image có thể giữ thêm debug/docs/native commands ngoài ý muốn | Truyền đầy đủ option muốn giữ |
| Dùng `--compress=2` từ hướng dẫn cũ | Cảnh báo/deprecation trong JDK 27 | Dùng `--compress=zip-0` đến `zip-9` |
| Ký trước khi chỉnh sửa application image | Signature bị mất hiệu lực | Chốt nội dung image trước, sau đó ký và xác minh |
| Không rebuild runtime khi JDK có security update | Ứng dụng tiếp tục chạy runtime có lỗ hổng cũ | Rebuild, retest và phát hành runtime image mới |

## 15. Quy trình triển khai đề xuất

1. Chọn OS/CPU architecture, JDK vendor/feature release và installer format cần hỗ trợ.
2. Xác định ứng dụng modular hay classpath; liệt kê JAR, module, service provider, plugin, resource và native library.
3. Dùng `jdeps --print-module-deps` làm baseline; review các dependency động mà công cụ không phát hiện.
4. Xác định module root bằng `--add-modules`; quyết định có cần `--bind-services` hay không.
5. Tạo runtime image bằng `jlink` hoặc để `jpackage` gọi `jlink`.
6. Kiểm tra `--list-modules`, service binding, locale, native library và resource.
7. Tạo `app-image` và chạy trên máy sạch không cài JDK.
8. Tạo installer native trên runner đúng hệ điều hành.
9. Ký package bằng cơ chế của nền tảng; notarize macOS nếu phân phối theo Developer ID.
10. Xác minh chữ ký, cài đặt/nâng cấp/gỡ cài đặt và phát hành checksum.
11. Lập lịch rebuild runtime image khi JDK có security update.

## 16. Trạng thái công cụ và cơ chế hiện hành

| Thành phần | Trạng thái trong JDK 27 |
|---|---|
| `jlink` | Công cụ JDK ổn định để tạo custom runtime image từ module |
| `jdeps --print-module-deps` | Công cụ JDK ổn định để tạo danh sách module dependency phục vụ `jlink` |
| `jpackage` | Công cụ JDK ổn định để tạo application image và native installer |
| `--bind-services` của `jlink` | Tùy chọn ổn định để link service provider modules và dependency |
| Service binding mặc định của `jpackage` | Không còn được thêm mặc định từ JDK 25; phải yêu cầu rõ nếu cần |
| `--compress=zip-0` đến `zip-9` | Dạng tùy chọn hiện hành |
| `--compress=0`, `--compress=1`, `--compress=2` | Giá trị cũ đã deprecated; không dùng cho cấu hình mới |
| `jpackage --mac-sign` | Hỗ trợ ký bundle trên macOS |
| Windows Authenticode / Linux repository signing | Thực hiện bằng công cụ/quy trình ký của nền tảng, ngoài tùy chọn ký của `jpackage` |

## 17. Tài liệu tham khảo

1. [Oracle JDK 27 — The jlink Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jlink.html) — module path, module closure, `--add-modules`, `--bind-services`, plugins và compression.
2. [Oracle JDK 27 — The jdeps Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeps.html) — `--recursive`, `--print-module-deps` và phân tích module dependencies.
3. [Oracle JDK 27 — The jpackage Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jpackage.html) — package types, runtime image, launcher, signing và platform-specific options.
4. [Oracle JDK 27 — Packaging Tool User's Guide](https://docs.oracle.com/en/java/javase/27/jpackage/packaging-tool-user-guide.pdf) — packaging prerequisites, module runtime, thay đổi service binding từ JDK 25, ký macOS và image layout.
5. [Microsoft Learn — SignTool](https://learn.microsoft.com/en-us/windows/win32/seccrypto/signtool) — ký, xác minh và timestamp executable/installer Windows.
6. [Microsoft Learn — Use SignTool to Sign a File](https://learn.microsoft.com/en-us/windows/win32/seccrypto/using-signtool-to-sign-a-file) — ví dụ Authenticode sign và verify.
7. [Apple Developer — Notarizing macOS Software Before Distribution](https://developer.apple.com/documentation/security/notarizing-macos-software-before-distribution/) — Developer ID, hardened runtime, timestamp và notarization.
8. [Apple Developer — Customizing the Notarization Workflow](https://developer.apple.com/documentation/security/customizing-the-notarization-workflow) — `notarytool`, upload, ticket và staple.
