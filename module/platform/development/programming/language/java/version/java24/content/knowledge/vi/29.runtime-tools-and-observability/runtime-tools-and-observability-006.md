# Đóng gói ứng dụng Windows bằng `jpackage` với WiX 4 hoặc WiX 5

> **Cập nhật đến 29/11/2026.** Java 24 bổ sung hỗ trợ **WiX Toolset 4 và WiX Toolset 5** cho `jpackage` trên Windows theo **JDK-8319457**, bên cạnh WiX 3 từng được dùng trong các đời JDK cũ. Từ đây, `jpackage` có thể tạo **Windows MSI/EXE** với WiX 4/5 và tự chuyển đổi **một số WiX source tùy biến dạng v3** sang **schema v4** khi dùng toolset mới. Trên **JDK 25 LTS và JDK 27**, `jpackage` vẫn là công cụ đóng gói chính thức, không phải preview. Bài tập trung vào **WiX 4/5 và JDK 25+** để vận dụng tính năng Java 24 trong môi trường hiện nay; không lấy quy trình WiX 3 làm hướng đi mặc định.

## 1. `jpackage` giải quyết vấn đề gì?

Một ứng dụng Java muốn phân phối cho người dùng Windows cần nhiều hơn một tệp `.jar`. Người dùng thường mong đợi:

- Chạy ứng dụng từ **Start Menu** hoặc shortcut thay vì tự cài JDK rồi gõ lệnh `java`.
- Nhận installer **`.msi` hoặc `.exe`**, có quy trình cài đặt/gỡ cài đặt và phiên bản.
- Có **Java runtime** đi kèm ứng dụng, tách khỏi tình trạng JDK/JRE có sẵn trên máy đích.
- Có icon, tên, nhà phát hành, thư mục cài, lựa chọn per-user/per-machine và quy trình cập nhật.
- Có cơ chế kiểm thử/cấp phát installer trong CI, truy vết lỗi build và kiểm soát chữ ký số.

`jpackage` là công cụ của JDK (chính thức từ Java 16 theo [JEP 392](https://openjdk.org/jeps/392)) tạo **application image** có launcher và runtime, sau đó có thể đóng thành **native installer**. Trên Windows, dạng `msi`/`exe` phụ thuộc công cụ dựng installer **WiX Toolset**. WiX **không** phải thư viện Java để ứng dụng import; nó là **build-time prerequisite** cho giai đoạn tạo installer.

```text
Java source + dependencies
         |
         v
    javac / Gradle / Maven
         |
         v
    application JAR(s)
         |
         v
    jpackage --type app-image
         |
         +--> launcher (.exe) + app files + bundled Java runtime
         |             |
         |             +--> chạy thử trên Windows build/test machine
         v
    jpackage --type msi / exe
         |
         +--> WiX Toolset 4 hoặc 5 ở máy đóng gói
                       |
                       v
                  Windows installer
                       |
                       v
               máy người dùng Windows
```

**Giới hạn quan trọng:** `jpackage` **không cross-package**; muốn tạo `.msi`/`.exe` cần chạy `jpackage` trên **Windows**. Đóng gói từ Linux/macOS trực tiếp thành Windows MSI bằng cách đổi `--type` **không được hỗ trợ**. Có thể tổ chức CI đa nền tảng, nhưng job Windows phải thực hiện bước Windows installer. Ngoài ra, **ứng dụng được đóng gói không đồng nghĩa installer đã được ký số, được kiểm toán bảo mật hay tự động cập nhật**.

### Mục tiêu học tập

Sau bài, bạn có thể:

1. Nêu chính xác thay đổi hỗ trợ **WiX 4/5 từ JDK 24** và ý nghĩa của **auto-detection/auto-conversion**.
2. Cài **đúng nhánh WiX 4 hoặc 5**, khóa phiên bản và chuẩn bị **WiX extensions** để tránh lỗi `WIX0144`.
3. Tạo một **JAR chạy được**, kiểm thử `app-image`, sau đó dựng **MSI và EXE** bằng `jpackage`.
4. Phân biệt tùy chọn **`--main-jar`, `--main-class`, `--input`, `--runtime-image`, `--win-console`, `--win-shortcut`, `--win-upgrade-uuid`**.
5. Tùy chỉnh installer qua `--resource-dir` mà không phụ thuộc mã XML WiX 3 không còn phù hợp làm mặc định.
6. Chẩn đoán lỗi PATH, WiX extensions, nguồn WiX tùy biến, runtime modules, nâng cấp MSI và quyền cài đặt.
7. Thiết lập kiểm thử/sản xuất có **versioning, integrity, signing, upgrade và rollback** rõ ràng.

## 2. Mốc phiên bản: Java 24 thay đổi ở đâu?

| Công cụ / mốc | Khả năng | Cách nhìn hiện hành |
|---|---|---|
| **JDK 16 — JEP 392** | `jpackage` trở thành công cụ chính thức. | Không phải tính năng mới của Java 24; API/CLI đóng gói đã có từ trước. |
| **JDK 23 trở về trước** | Trên Windows, quy trình `jpackage` dựa vào WiX 3.x. | Chỉ nhắc để giải thích những hướng dẫn cũ có `candle.exe`/`light.exe`. |
| **JDK 24 — JDK-8319457** | `jpackage` hỗ trợ **WiX 4 và WiX 5**, **bên cạnh WiX 3**; tự tìm **WiX mới nhất trong những phiên bản đã cài và nhận diện được**; tự chuyển custom WiX v3 source sang v4 schema khi cần. | Đây là **trọng tâm bài**, sử dụng trên JDK mới hơn vẫn có ích. |
| **JDK 25 LTS** | `jpackage` tạo `app-image`, `msi` và `exe` trên Windows với toolset phù hợp. | Baseline ví dụ chính: `javac --release 25`, `jpackage` JDK 25. |
| **JDK 26 / 27** | `jpackage` vẫn còn; tài liệu CLI có thể bổ sung option/điều chỉnh hành vi. | Kiểm tra đúng `jpackage --help` và tài liệu **JDK đang dùng**, không đoán flags từ screenshot cũ. |
| **WiX 4 / WiX 5** | Toolset dạng `wix.exe` (có `wix build` và extension cache) thay cho cặp CLI cũ. | **Chọn một nhánh, pin phiên bản** trên build agent. |
| **WiX 6 / 7** | Đã có các nhánh WiX mới hơn ngoài phạm vi ví dụ. | **Không tự suy** mọi tổ hợp JDK/WiX đều được kiểm thử hoặc hỗ trợ giống nhau; không dùng `dotnet tool install --global wix` không pin trên CI. |

Theo Oracle JDK 24 release notes, `jpackage` tự **chọn bản WiX mới nhất được phát hiện** nếu nhiều bản được cài. Đây là tiện ích, nhưng trong CI có thể tạo kết quả **khác nhau giữa hai lần chạy** khi agent được nâng cấp. Vì vậy nên dùng **image Windows sạch, khóa JDK và phiên bản WiX** thay vì dựa vào thứ tự PATH khó kiểm soát.

### WiX 3 và WiX 4/5 không có giao diện dòng lệnh giống nhau

```text
WiX 3 (lịch sử):
    candle.exe + light.exe

WiX 4 / 5:
    wix.exe
    wix --version
    wix extension add/list
    wix build

jpackage JDK 24+:
    tự gọi các công cụ WiX tương ứng ở build host
```

**Không cần tự viết lệnh `wix build` để đóng gói một ứng dụng `jpackage` thông thường**: `jpackage` sinh và điều phối WiX sources. Chỉ dùng lệnh WiX trực tiếp khi debug hoặc thật sự cần tùy biến nâng cao. Không chép nguyên sample chạy `candle.exe`/`light.exe` từ WiX 3 rồi áp lên WiX 5.

## 3. Chọn định dạng: `app-image`, `msi` và `exe`

| `--type` | Đầu ra Windows | Có cần WiX? | Mục tiêu |
|---|---|---|---|
| **`app-image`** | Một thư mục gồm **app launcher, files và bundled runtime**. | **Không**, cho bước image thông thường. | Kiểm thử ứng dụng/Java runtime trước khi tạo installer; có thể dùng cho kiểu phân phối portable tự quản lý. |
| **`msi`** | Windows Installer package `.msi`. | **Có**, WiX phù hợp. | Triển khai qua Windows Installer, enterprise management, cài/gỡ/nâng cấp theo chính sách. |
| **`exe`** | Windows executable installer `.exe` (thường là wrapper quanh package MSI do `jpackage` xây). | **Có**, WiX phù hợp. | Phân phối cho người dùng tải/chạy setup; cần kiểm tra UI, permissions, signing như installer khác. |

**`app-image` không phải `.msi` đã được cài.** Thử launcher ở image chứng minh runtime và JAR chạy được, nhưng chưa kiểm tra Windows Installer registration, Start Menu shortcut, UpgradeCode, rollback của MSI hoặc quyền cài. Đối với `.exe`, cũng cần thử **installer thực tế**, không chỉ chạy ứng dụng từ image.

### Máy build cần gì?

| Thành phần | Yêu cầu / cách kiểm tra |
|---|---|
| **Windows build agent** | Windows được tổ chức/doanh nghiệp cho phép dựng MSI/EXE; phù hợp kiến trúc phát hành (thường x64). |
| **JDK 25+ hoặc JDK 24 đã cập nhật** | `java -version`, `javac -version`, `jpackage --version`, `Get-Command jpackage.exe`. |
| **WiX 4 hoặc 5** | `wix --version`, `Get-Command wix.exe`; phải **đúng nhánh đã kiểm thử**. |
| **.NET SDK** | WiX 4/5 phát hành dưới dạng **.NET global tool**; `dotnet --info`, `dotnet tool list --global`. |
| **WiX extensions** | Kiểm tra **Util/UI** phù hợp phiên bản bằng `wix extension list --global`; thiếu một số extension có thể làm WiX build thất bại. |
| **Build outputs** | JAR(s) đầy đủ, resources, icon `.ico` nếu có, metadata hợp lệ, không trộn file thử nghiệm vào `--input`. |
| **Test environment** | Windows VM/máy thử sạch, tài khoản per-user/per-machine thích hợp, quyền cài/gỡ, logs, công cụ verify/signing. |

Nếu chỉ cần kiểm tra JAR và launcher, bắt đầu với **`--type app-image`** và **chưa cần cài WiX**. WiX chỉ là prerequisite **cho native MSI/EXE**, không phải yêu cầu để biên dịch `.java` thành `.jar`.

## 4. Thiết lập WiX 5 hoặc WiX 4 bằng PowerShell

WiX 4/5 được phân phối dạng công cụ `dotnet`. **Tránh cài WiX nhánh mới nhất một cách không kiểm soát**: đến cuối năm 2026 đã có các bản WiX cao hơn 5; bài này dùng một **phiên bản đã biết tồn tại ở nhánh 5.x** để trình bày thao tác, không khẳng định đây là bản release mới nhất của toàn bộ dự án WiX. Trước khi đưa vào CI, nhóm phát triển nên chọn một **patch version đã được kiểm thử, được phép sử dụng theo license**.

### 4.1. Xác minh JDK và .NET

Trong **Windows PowerShell**:

```powershell
java -version
javac -version
jpackage --version
Get-Command jpackage.exe

dotnet --info
dotnet tool list --global
```

Lệnh chỉ đọc thông tin môi trường; nếu `jpackage` không được tìm thấy, cần bảo đảm `bin` của **JDK mong muốn** có trên PATH. **Không** để `javac` của JDK khác còn `jpackage` của JDK cũ nếu mục tiêu là xây gói với JDK 25/27.

### 4.2. Cài đúng phiên bản WiX 5, không tự động lấy WiX 7

Ví dụ phiên bản **`5.0.2`** là một bản phát hành WiX 5 thực tế để minh họa cách **pin phiên bản**:

```powershell
$wixVersion = '5.0.2'
dotnet tool install --global wix --version $wixVersion

# Những extension phải cùng nhánh / version với wix.exe.
wix extension add --global "WixToolset.Util.wixext/$wixVersion"
wix extension add --global "WixToolset.UI.wixext/$wixVersion"

wix --version
wix extension list --global
Get-Command wix.exe
```

**Điều kiện:** cần .NET SDK có thể chạy được phiên bản WiX đã chọn và có quyền tải package từ nguồn NuGet đáng tin cậy. Nếu công cụ `wix` đã được cài dưới dạng global tool **khác phiên bản**, `dotnet tool install` có thể báo **đã cài**, không tự overwrite. Hãy quản lý `dotnet tool update`/`uninstall` bằng quy trình CI đã được duyệt, **không** gỡ tool trên máy dùng chung của người khác chỉ để sửa một bản build.

WiX cài qua `dotnet tool --global` thường đưa executable vào:

```powershell
$dotnetTools = Join-Path $env:USERPROFILE '.dotnet\tools'
$env:PATH = "$dotnetTools;$env:PATH"
Get-Command wix.exe
```

Đây chỉ là **điều chỉnh PATH của phiên PowerShell hiện tại** khi command chưa được tìm thấy. Không bắt buộc chỉnh PATH nếu `wix` đã hoạt động; với build agent nên cấu hình PATH ổn định ngay trong job/image.

### 4.3. Chọn WiX 4 thay WiX 5

Nếu dự án đã thử và chọn **WiX 4**, dùng cùng quy trình, đổi `$wixVersion` thành một bản 4.x đã được phê duyệt (ví dụ **`4.0.6`**) trên **một build agent riêng**. Không chạy đồng thời cả hai lệnh `dotnet tool install --global wix --version 4...` và `--version 5...` trong cùng global tool name rồi mong `jpackage` tự chọn phiên bản chính xác như mong muốn.

### 4.4. Vì sao cần `WixToolset.Util.wixext` và `WixToolset.UI.wixext`?

WiX 4/5 có **các extension packages tách riêng**. Trong thực tế, khi `jpackage` sinh installer có UI hoặc custom actions, WiX có thể báo:

```text
error WIX0144: The extension 'WixToolset.Util.wixext'
could not be found.
```

Lỗi này có thể khiến `wix.exe` trả mã lỗi **144**, rồi `jpackage` báo một `IOException`/external tool failure. **Nó không mặc nhiên có nghĩa mã Java sai, JAR thiếu `Main-Class` hay jpackage không hỗ trợ WiX 5**. Hãy kiểm tra extension cache, phiên bản **trùng với CLI**, PATH, build user và kết quả `--verbose`.

Nếu chỉ thấy `wix --version` chạy thành công **chưa đủ** để khẳng định job `msi/exe` sẽ thành công: kiểm tra cả **Util và UI**, sau đó thử đóng một MSI tối giản. Khi cài extension, nên tham khảo [WiX extension CLI documentation](https://docs.firegiant.com/wix/tools/wixext/) và các tài liệu đúng **nhánh WiX đã pin**, vì extension unversioned có thể vô tình kéo một bản không tương thích.

## 5. Một ứng dụng Java mẫu để dựng installer trên Windows

Thí nghiệm tạo **ứng dụng console**, dễ xác nhận launcher thực sự chạy và không cần giao diện Swing/JavaFX. Quy trình `jpackage` dùng được cả cho ứng dụng desktop GUI: khi chuyển sang GUI thường **bỏ `--win-console`** để không tạo cửa sổ console bên cạnh giao diện.

### 5.1. Thư mục và mã Java

```text
SamplePkgProject/
  src/demo/SamplePkg.java
  build/classes/             # javac output
  input/SamplePkg.jar        # jar output
  dist/                      # jpackage output
```

Tạo file **`src\demo\SamplePkg.java`**:

```java
package demo;

import java.time.Instant;
import java.util.Arrays;

public final class SamplePkg {
    public static void main(String[] args) {
        System.out.println("SamplePkg started");
        System.out.println("Java runtime: " + Runtime.version());
        System.out.println("UTC time: " + Instant.now());
        System.out.println("Arguments: " + Arrays.toString(args));
        System.out.println("Application completed successfully");
    }
}
```

Ví dụ dùng **Java SE API ổn định** và có thể compile `--release 25`. Timestamp thay đổi giữa các lần chạy, không phải phép kiểm tra reproducible-build byte-for-byte.

### 5.2. Biên dịch và tạo executable JAR bằng PowerShell

Chạy từ **thư mục `SamplePkgProject`**:

```powershell
New-Item -ItemType Directory -Force -Path '.\src\demo', '.\build\classes', '.\input', '.\dist' | Out-Null

java -version
javac -version

javac --release 25 -d .\build\classes .\src\demo\SamplePkg.java
if ($LASTEXITCODE -ne 0) { throw "javac failed" }

jar --create --file .\input\SamplePkg.jar --main-class demo.SamplePkg -C .\build\classes .
if ($LASTEXITCODE -ne 0) { throw "jar failed" }

java -jar .\input\SamplePkg.jar
if ($LASTEXITCODE -ne 0) { throw "Java smoke test failed" }
```

PowerShell 5.1 **không dùng `&&`** như POSIX shell để nối lệnh. `$LASTEXITCODE` kiểm tra exit code của ứng dụng native. Các bước trên tạo file **chỉ ở workspace thí nghiệm của người học**; đây là hướng dẫn, không phải thao tác đối với repository module hiện tại.

Đầu ra mẫu:

```text
SamplePkg started
Java runtime: 25.0.x+...
UTC time: 2026-...Z
Arguments: []
Application completed successfully
```

Phiên bản/timestamp không cố định. Nếu `java -jar` lỗi `ClassNotFoundException`, `NoClassDefFoundError` hoặc thiếu resource, **chưa nên tạo installer**: `jpackage` không sửa lỗi classpath của ứng dụng.

Đối với Maven/Gradle, thay `javac/jar` thủ công bằng **artifact đã build/test**, sao chép đủ JAR/dependencies vào `input`. **Không trộn `dist` vào `input`**; nếu không, quá trình packaging có thể đưa cả installer cũ hoặc file bí mật vào gói.

## 6. Tạo `app-image` và smoke-test launcher trước MSI

`jpackage` có thể tự dùng **`jlink`** dựng Java runtime đi kèm. Máy người dùng **không bắt buộc cài JDK/JRE bên ngoài** nếu image đã chứa runtime đầy đủ. Trên Windows, `--type app-image` tạo folder có launcher `.exe`, các tệp ứng dụng và runtime riêng.

```powershell
jpackage --type app-image `
    --name SamplePkg `
    --input .\input `
    --main-jar SamplePkg.jar `
    --main-class demo.SamplePkg `
    --app-version 1.0.0 `
    --vendor ExampleCo `
    --win-console `
    --dest .\dist
if ($LASTEXITCODE -ne 0) { throw "app-image failed" }

Get-ChildItem .\dist\SamplePkg
& ".\dist\SamplePkg\SamplePkg.exe" test-argument
if ($LASTEXITCODE -ne 0) { throw "Packaged launcher failed" }
```

Trong các lệnh PowerShell, **ký tự backtick ở cuối dòng** là dấu nối dòng. **Không đặt khoảng trắng sau dấu này**; có thể nhập toàn bộ lệnh `jpackage` trên một dòng để tránh lỗi copy/paste.

Đầu ra:

```text
SamplePkg started
Java runtime: 25.0.x+...
UTC time: 2026-...Z
Arguments: [test-argument]
Application completed successfully
```

Runtime trong ví dụ đến từ **application image**, không phụ thuộc `java` trên PATH. Nên chạy trên **máy Windows thử nghiệm sạch không cài JDK riêng** để xác minh phân phối tự chứa. Một thư mục app image **không phải MSI đã được Windows Installer đăng ký**.

### Ý nghĩa các option

| Option | Tác dụng | Điều cần nhớ |
|---|---|---|
| `--type app-image` | Tạo app launcher và bundled runtime, **chưa đóng installer**. | Test launcher trước khi thử cài đặt. |
| `--name SamplePkg` | Tên app và launcher mặc định. | Giữ ổn định giữa các phiên bản. |
| `--input .\input` | Thư mục chứa JAR(s)/resources chép vào image. | Không lẫn file build cache, installer cũ hay secrets. |
| `--main-jar SamplePkg.jar` | JAR chính, **tương đối với `--input`**. | Đừng truyền đường dẫn file không có ở input. |
| `--main-class demo.SamplePkg` | Main class có package đầy đủ. | Phải tồn tại trong JAR. |
| `--app-version 1.0.0` | Phiên bản package/ứng dụng. | Dùng format và chính sách nâng cấp nhất quán. |
| `--vendor ExampleCo` | Metadata nhà phát hành. | **Không phải** chứng nhận danh tính hay chữ ký code-signing. |
| `--win-console` | Console launcher cho chương trình CLI/điều tra sự cố. | GUI app thông thường không cần console. |
| `--dest .\dist` | Nơi đặt output. | Tránh dùng cùng `--input`. |

### Runtime image và phụ thuộc động

Nếu không có `--runtime-image`, `jpackage` tạo runtime bằng `jlink`; phân tích module tĩnh **không bảo đảm** tìm hết nhu cầu do reflection, service provider, JNI, JDBC driver, plugin loading hoặc native libraries. Với ứng dụng thật có `java.sql`/`java.desktop`, có thể chỉ định thêm **những module thực sự cần**:

```powershell
jpackage --type app-image --name SamplePkgFull --input .\input --main-jar SamplePkg.jar --main-class demo.SamplePkg --add-modules java.desktop,java.sql --app-version 1.0.0 --vendor ExampleCo --win-console --dest .\dist
```

Lệnh chỉ là ví dụ mở rộng module list, **không khuyến nghị thêm mọi module “cho chắc”**. Với JavaFX, phải chuẩn bị JavaFX modules và native dependencies từ bộ phân phối tương thích; **OpenJDK không tự có sẵn `javafx.controls`**.

Khi đã có runtime Windows được tạo/test riêng bằng `jlink`, `jpackage` nhận **option** `--runtime-image .\runtime-image` (đặt vào lệnh `jpackage`, không chạy độc lập). Image cung cấp phải **đúng OS/CPU architecture**, đủ providers, locales, DLL/native dependencies và modules. Một image cắt gọn quá mức có thể **đóng gói thành công nhưng chạy thất bại**.

## 7. Tạo MSI bằng WiX 4 hoặc WiX 5

**Tiền điều kiện:** `app-image` và launcher đã smoke-test thành công, `wix --version` và `wix extension list --global` xác nhận đúng WiX 4/5 đã pin, máy build là Windows. WiX sẽ được `jpackage` **tự gọi**; không phải viết `.wxs` cho ứng dụng tối giản.

### 7.1. Dựng MSI trực tiếp từ các JAR

Trong PowerShell:

```powershell
jpackage --type msi `
    --name SamplePkg `
    --input .\input `
    --main-jar SamplePkg.jar `
    --main-class demo.SamplePkg `
    --app-version 1.0.0 `
    --vendor ExampleCo `
    --description "Sample Java application" `
    --win-console `
    --win-shortcut `
    --win-menu `
    --win-menu-group "Example Tools" `
    --win-per-user-install `
    --dest .\dist `
    --verbose

if ($LASTEXITCODE -ne 0) { throw "MSI packaging failed" }
Get-ChildItem .\dist -Filter '*.msi'
```

Nếu muốn **per-machine**, bỏ `--win-per-user-install` và kiểm thử quyền Administrator/chính sách endpoint tương ứng. `--verbose` giúp quan sát các công cụ WiX được gọi và lỗi resource/extension.

**Không đoán chính xác tên tệp đầu ra** từ ví dụ. `jpackage` đặt tên theo app/version/format, có thể thay đổi cách hiển thị theo JDK; dùng `Get-ChildItem` để xác minh tệp MSI cuối.

### 7.2. Dựng MSI từ app image đã kiểm thử

Đây là lựa chọn khi muốn đóng gói **chính image đã qua smoke test**:

```powershell
jpackage --type msi `
    --app-image .\dist\SamplePkg `
    --name SamplePkg `
    --app-version 1.0.0 `
    --vendor ExampleCo `
    --win-shortcut `
    --win-menu `
    --win-per-user-install `
    --dest .\dist `
    --verbose
```

Không truyền thêm `--input`, `--main-jar` hoặc `--main-class`: launcher và JAR đã được định nghĩa trong image. **`--win-console` phải chọn ở bước tạo app image**, vì đây là cấu hình launcher, không phải thuộc tính installer thay đổi tùy ý sau khi đã build image. Nếu sửa image, phải chạy lại smoke tests.

### 7.3. Các option Windows installer

| Option | Ý nghĩa | Kiểm thử |
|---|---|---|
| `--win-shortcut` | Tạo desktop shortcut. | Tên, location và xóa shortcut sau uninstall. |
| `--win-menu` | Tạo shortcut Start Menu. | Tên, menu group, behavior qua upgrade. |
| `--win-menu-group "Example Tools"` | Nhóm Start Menu. | Định danh ổn định và đường dẫn hợp lý. |
| `--win-shortcut-prompt` | Cho phép installer hỏi người dùng về shortcut khi có giao diện phù hợp. | GUI vs silent install. |
| `--win-dir-chooser` | Thêm tùy chọn chọn install directory. | Đường cài và quyền file/registry. |
| `--win-per-user-install` | Cài per-user thay cho mặc định per-machine. | User không có quyền admin, uninstall/registry scope. |
| `--win-upgrade-uuid` | Stable GUID liên kết các phiên bản của **cùng một sản phẩm**. | Upgrade từ phiên bản N lên N+1, không sinh GUID mới mỗi bản. |
| `--license-file` | Thông tin license của ứng dụng khi đóng gói. | Tồn tại file và nội dung được phê duyệt. |
| `--icon` | Icon Windows `.ico`. | Đúng định dạng và độ phân giải. |

**Upgrade UUID phải là UUID của sản phẩm bạn**, không sao chép một UUID bất kỳ từ bài hướng dẫn vào mọi sản phẩm. Đặt GUID ổn định trong metadata/phát hành được quản lý, chẳng hạn:

```powershell
# Lệnh này minh họa cách tạo GUID một lần khi lập sản phẩm.
# Sau khi được phê duyệt, lưu ID ổn định trong cấu hình release:
[guid]::NewGuid().ToString()

# Build release sau này truyền GUID CỐ ĐỊNH:
# jpackage ... --win-upgrade-uuid $productUpgradeUuid
```

**Không** gọi `[guid]::NewGuid()` mỗi lần dựng `msi` rồi dùng kết quả làm upgrade UUID. Hãy phân biệt **version** (thay đổi qua release) và **upgrade identity** (ổn định cho các release cùng sản phẩm).

### 7.4. Per-user và per-machine khác gì?

Theo Oracle Packaging Guide:

- **Per-machine (mặc định):** vùng cài tương tự **`C:\Program Files\<AppName>`**, thường phải tuân theo chính sách Administrator/UAC.
- **`--win-per-user-install`:** mặc định dưới **`%LOCALAPPDATA%\<AppName>`** của người dùng; phù hợp một số ứng dụng desktop riêng tư nhưng **không tự vượt Group Policy**.
- Scope registry/uninstall entry, shortcut và permissions có thể khác; **phải test đúng mode triển khai**. User không cần Admin không đồng nghĩa mọi môi trường doanh nghiệp đều cho phép cài đặt.

**Tên nhà cung cấp trong `--vendor` không phải chữ ký Authenticode**: Windows không mặc định tin installer vì metadata ghi “ExampleCo”. Việc ký số và chuỗi tin cậy được xét riêng ở mục bảo mật/phát hành.

## 8. Tạo EXE installer trên Windows

`jpackage --type exe` tạo một **installer executable**. Trên Windows, `jpackage` thường dựng MSI rồi dùng một EXE wrapper; vì vậy WiX 4/5 vẫn là prerequisite và lỗi WiX vẫn có thể khiến **`--type exe` thất bại**.

### 8.1. Đóng EXE trực tiếp từ JAR

```powershell
jpackage --type exe `
    --name SamplePkg `
    --input .\input `
    --main-jar SamplePkg.jar `
    --main-class demo.SamplePkg `
    --app-version 1.0.0 `
    --vendor ExampleCo `
    --win-console `
    --win-menu `
    --win-shortcut `
    --win-per-user-install `
    --dest .\dist `
    --verbose

if ($LASTEXITCODE -ne 0) { throw "EXE packaging failed" }
Get-ChildItem .\dist -Filter '*.exe'
```

### 8.2. Đóng EXE từ app image

```powershell
jpackage --type exe `
    --app-image .\dist\SamplePkg `
    --name SamplePkg `
    --app-version 1.0.0 `
    --vendor ExampleCo `
    --win-menu `
    --win-shortcut `
    --win-per-user-install `
    --dest .\dist `
    --verbose
```

Tương tự MSI, giữ **một nguồn app image/JAR đã test**, cùng version/vendor/upgrade identity. **Không** nghĩ `exe` là một executable “portable app” chỉ vì đuôi `.exe`: đây là **installer**. Executable để chạy ứng dụng nằm trong **app-image**, còn `.exe` ở `dist` của lệnh `--type exe` là file cài đặt.

### Khi nào ưu tiên MSI hay EXE?

| Tình huống | Thường chọn | Vì sao |
|---|---|---|
| Triển khai tập trung bằng Windows Installer, GPO, Intune/SCCM/MDM | **MSI** | Dễ hòa vào quy trình quản lý gói và install/uninstall logs. |
| Người dùng tải setup từ website/app portal | **EXE installer** | Trải nghiệm setup/wrapper có thể phù hợp cách phân phối. |
| Debug lỗi runtime/đóng gói, chưa quan tâm install registration | **app-image** | Bỏ qua WiX để tách lỗi Java launcher/runtime khỏi lỗi installer. |
| Cần phân phối một thư mục tự chạy, quản lý cập nhật riêng | **app-image** | Không phụ thuộc Windows Installer, nhưng cần lifecycle/install/update khác. |

**Lựa chọn không thay thế kiểm thử.** Cả MSI và EXE phải được thử **cài, khởi chạy, nâng cấp, repair/uninstall nếu dùng, gỡ sạch và kiểm tra shortcut** trên Windows sạch. Không dựa vào việc file `.msi`/`.exe` đã được tạo như bằng chứng installer hoàn chỉnh.

## 9. Tùy biến installer: `--resource-dir` và WiX sources

`jpackage` đã có **nhiều command-line options** cho metadata, icon, shortcut, per-user install, license và launch options. Chỉ khi những option sẵn có **không đáp ứng yêu cầu**, mới nên sử dụng **`--resource-dir`** để cung cấp template/source tùy biến.

### 9.1. Một số tài nguyên được `jpackage` nhận diện trên Windows

| Tên resource | Tác dụng | Cảnh báo khi override |
|---|---|---|
| `<launcher-name>.ico` | Icon launcher/installer. | Trùng tên launcher, dùng icon đúng định dạng. |
| `main.wxs` | WiX source chính của MSI/EXE. | Có thể thay đổi cấu trúc component/directory/feature; kiểm thử upgrade và uninstall kỹ. |
| `overrides.wxi` | WiX source chứa những override variables. | Phải tương thích template `main.wxs` của JDK đã chọn. |
| `<application-name>-post-image.wsf` | Script chạy sau khi tạo application image. | Script chạy trong build pipeline, cần review quyền và nguồn mã. |
| `<package-name>-post-msi.wsf` | Hook khi dựng EXE sau khi tạo MSI nhúng. | Không coi là nơi hợp lệ để chèn thao tác tải mã tùy ý. |
| `wix-conv.xsl` | XSLT converter WiX v3 → v4 schema. | Chỉ chỉnh nếu hiểu hợp đồng của JDK/converter và test trên WiX4/5. |
| `WinInstaller.properties` | Tùy biến một số tính chất wrapper EXE. | Phụ thuộc template/version `jpackage`. |

**Danh sách tên thực tế có thể thay đổi theo JDK** và loại gói. Dùng [Oracle jpackage man page JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jpackage.html) hoặc JDK 27 để xem đúng resource name. Không dùng một template lấy từ JDK 21/23 rồi mặc nhiên áp dụng cho JDK 27.

Ví dụ ứng dụng cần icon đã chuẩn bị tại `.\resources\SamplePkg.ico`, hãy dùng option **đơn giản hơn**:

```powershell
jpackage --type msi --name SamplePkg --input .\input --main-jar SamplePkg.jar --main-class demo.SamplePkg --app-version 1.0.0 --vendor ExampleCo --icon .\resources\SamplePkg.ico --dest .\dist
```

Nếu yêu cầu override WiX template riêng, sử dụng **thư mục**:

```text
custom-wix/
  overrides.wxi
  main.wxs          # chỉ khi thực sự cần thay toàn bộ source này
```

và cung cấp **option `--resource-dir .\custom-wix`** cho một lệnh `jpackage --type msi`. **Không cần** điền hết mọi file trong danh sách; chỉ override file thật sự cần, những file khác dùng default template.

### 9.2. Java 24 hỗ trợ chuyển WiX v3 custom source sang v4

Trọng tâm **JDK-8319457** không chỉ là nhận diện `wix.exe`. Khi dùng WiX **4/5** với **custom sources** viết theo WiX v3, `jpackage` có thể **tự chuyển đổi** sang WiX v4 schema phù hợp. Điều này hỗ trợ chuyển đổi các dự án `jpackage` cũ nhưng **không có nghĩa mọi custom WiX 3 XML/custom action đều tương thích tự động 100%**.

```text
Custom WiX v3 source
   (main.wxs / file .wxs liên quan)
              |
              v
  jpackage JDK 24+
  WiX v3 -> WiX v4 converter (khi cần)
              |
              v
        WiX 4 / WiX 5
              |
              v
          MSI / EXE
```

**Điều nên làm với dự án đã có custom WiX:**

1. **Sao lưu/version-control** custom resources và xem template mặc định của **JDK 25/27 đang dùng**.
2. Dựng một installer với **không override** trước để xác định toolchain WiX cơ bản hoạt động.
3. Thêm override **từng file một** và quan sát output/log; phân biệt lỗi schema, extension và custom action.
4. Với nguồn WiX tự duy trì dài hạn, ưu tiên **WiX v4 schema** phù hợp với WiX 4/5 hơn là phụ thuộc mãi vào một lớp chuyển đổi ngược từ v3.
5. Kiểm thử đầy đủ **install, uninstall, repair và upgrade**: WiX XML compile được **không chứng minh** các component IDs, feature registration, registry/shortcut behavior đúng.

**Không ghi ngược converter output lên file source cũ mà chưa review**: đây là transformation ở build time có thể đổi namespace/element cách khai báo. Chỉ áp dụng migration có kiểm soát và so sánh artefact cuối.

### 9.3. Giữ workspace trung gian để chẩn đoán

`jpackage` hỗ trợ **`--temp`**. Nếu chỉ định một **thư mục mới hoặc trống**, tool sẽ giữ những file trung gian sau khi chạy, giúp kiểm tra `config`, `main.wxs`, `overrides.wxi` và log liên quan:

```powershell
jpackage --type msi `
    --name SamplePkg `
    --input .\input `
    --main-jar SamplePkg.jar `
    --main-class demo.SamplePkg `
    --app-version 1.0.0 `
    --vendor ExampleCo `
    --dest .\dist `
    --temp .\build\jpackage-inspect-msi `
    --verbose

Get-ChildItem .\build\jpackage-inspect-msi -Recurse |
    Select-Object FullName, Length
```

Chỉ chạy trên **workspace thí nghiệm**; đường dẫn `--temp` phải **mới hoặc trống**. Khi chạy lại, không trỏ vào một thư mục còn file cũ rồi suy log mới đã được ghi đè đúng. **Các file trung gian có thể chứa đường dẫn nội bộ, tên máy, resource metadata hoặc cấu hình nhạy cảm**, nên cần áp dụng retention/permissions thích hợp khi upload CI artifacts.

Theo [Oracle — Override jpackage Resources](https://docs.oracle.com/en/java/javase/25/jpackage/override-jpackage-resources.html), `--verbose` cho biết resource mặc định nào được sử dụng và tên file cần thêm vào `--resource-dir`. Với JDK 27, `--verbose` còn hỗ trợ **các nhóm log chi tiết** hơn, ví dụ `tools`/`resources`; hãy đối chiếu `jpackage --help` của JDK đang dùng thay vì áp dụng mọi modifier mới cho JDK 25.

## 10. Debug lỗi WiX 4/5 và các lỗi đóng gói thường gặp

### 10.1. Phân loại nhanh theo giai đoạn

```text
javac / jar gặp lỗi?
    └─► Source, classpath, main class, resources
           |
           v
jpackage --type app-image gặp lỗi?
    └─► JDK modules, runtime-image, launcher, input path
           |
           v
jpackage --type msi/exe gặp lỗi?
    ├─► wix.exe không có/không đúng version trên PATH
    ├─► WiX Util/UI extensions thiếu hoặc sai phiên bản
    ├─► custom main.wxs / overrides.wxi lỗi schema/namespace
    └─► Windows Installer metadata, filesystem/path hoặc build permissions
           |
           v
Tạo MSI/EXE xong nhưng cài/gỡ lỗi?
    └─► UAC, installer scope, upgrade identity, Windows Installer log,
        antivirus policy, locked files, DLL/native/runtime dependencies
```

### 10.2. Bảng chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| `'jpackage' is not recognized` | JDK `bin` chưa trên PATH hoặc đang dùng JRE/SDK sai. | `Get-Command jpackage.exe`, `$env:JAVA_HOME`, `jpackage --version`. |
| `'wix' is not recognized` | Chưa cài WiX, hoặc `.dotnet\tools` không trên PATH của build user. | `dotnet tool list --global`, `Get-Command wix.exe`, chỉnh PATH **trong job**. |
| `wix --version` cho nhánh không mong muốn | Global tool đã được update; agent có nhiều WiX toolchains. | Pin version, kiểm soát image/PATH, xác minh phiên bản trước job. |
| `WIX0144: extension ... could not be found` | Thiếu **Util/UI extension** hoặc extension không khớp WiX version. | `wix extension list --global`, cài bản extension tương ứng `version`. |
| `wix.exe exited with code 144` | WiX build thất bại; **không đủ** để xác định nguyên nhân. | `jpackage --verbose`, tìm dòng `WIX...` đầu tiên; kiểm tra extensions và source XML. |
| WiX báo lỗi namespace/element/attribute khi dùng `main.wxs` tùy biến | Custom source v3 không được conversion hoàn chỉnh hoặc dùng schema v4 sai. | So sánh source default JDK hiện hành; bỏ override để cô lập, cập nhật WiX v4 XML. |
| `main class ... not found` | Sai `--main-jar`/`--main-class`, package path hoặc JAR thiếu class. | `jar --list --file ...`, `java -jar ...`, thử app-image. |
| App image chạy được trên máy build nhưng không chạy trên máy khác | Thiếu native DLL, architecture mismatch, module/runtime config hoặc phụ thuộc OS. | Thử trên Windows VM sạch, kiểm tra kiến trúc/OS/VC runtime dependencies. |
| `UnsatisfiedLinkError` | Thiếu native library/ABI, không nhất thiết lỗi WiX. | Phân phối DLL đúng OS/CPU, đo `java.library.path` hoặc cách loader tìm DLL theo thiết kế. |
| MSI tạo được nhưng cài thất bại dưới tài khoản user | Scope per-machine, UAC, Group Policy, install directory permissions. | Thử per-user/per-machine riêng, đọc **msiexec verbose log**. |
| Bản N+1 cài song song thay vì upgrade | Version, ProductCode/UpgradeCode hoặc `--win-upgrade-uuid` thay đổi ngoài ý muốn. | Review metadata hai bản và Windows Installer upgrade log. |
| App `.exe` mở console không mong muốn | Đã dùng `--win-console` cho GUI. | Tạo lại app image với launcher thích hợp, rồi đóng installer. |
| Build lại cho ra installer khác nhau | JDK/WiX version, timestamps, resource ordering, paths/signing khác. | Pin toolchain, theo dõi artifact hashes và build metadata; **không mặc định byte-for-byte reproducible**. |

### 10.3. Không nhầm phiên bản toolset với API Java

Ví dụ `WIX0144` là lỗi **WiX extension resolution**, không thể giải bằng cách sửa `--release 25` thành `--release 24`, thêm `--enable-preview`, thay garbage collector hay nâng heap. Ngược lại, `UnsupportedClassVersionError` lúc chạy application image là vấn đề **runtime/bytecode target**, không phải lệnh `wix extension add`.

### 10.4. Các phép kiểm tra nhanh trên PowerShell

```powershell
Get-Command java.exe, javac.exe, jpackage.exe, wix.exe
java -version
jpackage --version
dotnet --info
dotnet tool list --global
wix --version
wix extension list --global

Get-ChildItem .\input
Get-ChildItem .\dist
```

Nếu dùng `wix` cài global bởi tài khoản **tương tác** nhưng Windows CI service chạy bằng **tài khoản khác**, extension cache và PATH **không nhất thiết giống nhau**. Đây là nguyên nhân thường gặp khi build local được còn pipeline không. Không chạy CI bằng Administrator để “sửa” lỗi extension mà không hiểu quyền và cấu hình; nên tạo agent image/test account có quyền rõ ràng.

## 11. Kiểm thử installer trên Windows: cài, chạy, gỡ và đọc log

Một installer được `jpackage` tạo ra là **đầu vào của một quy trình kiểm thử Windows**, không phải bằng chứng ứng dụng cài đặt thành công ở mọi máy. Nên dùng **Windows VM có snapshot** hoặc một môi trường thử biệt lập, đúng kiến trúc Windows và chính sách quyền cài như máy khách.

### 11.1. Quy trình smoke test được khuyến nghị

1. Bắt đầu từ **Windows test VM sạch**, tốt nhất chưa có sản phẩm và JDK riêng.
2. Kiểm tra checksum/signature của installer theo chính sách phát hành trước khi chạy.
3. Cài đúng **per-user** hoặc **per-machine** đã chọn. Tránh thử với Administrator nếu khách hàng cuối dùng non-admin.
4. Kiểm tra thư mục cài, launcher, runtime, shortcut Desktop/Start Menu và entry trong danh sách ứng dụng Windows.
5. Chạy launcher với một workflow thật (đọc file cấu hình, resource, kết nối test endpoint nếu cần), không chỉ in dòng “started”.
6. Thử **uninstall** và xác minh shortcut/registry registration đã được dọn đúng; dữ liệu người dùng cần giữ/xóa theo **product policy**, không xóa tùy tiện.
7. Thử **upgrade từ bản N sang N+1** và kiểm tra dữ liệu, version, shortcuts, file locks và rollback behavior.
8. Ghi lại **exit code/log** theo từng bước; không chỉ báo “install pass” khi cửa sổ wizard đã đóng.

### 11.2. Windows Installer logging

Với MSI sau khi xác định tệp thực tế trong `dist`, có thể chạy **trên VM thử nghiệm** bằng PowerShell:

```powershell
$msi = Get-ChildItem .\dist -Filter '*.msi' |
    Sort-Object LastWriteTime -Descending |
    Select-Object -First 1

if (-not $msi) { throw "No MSI artifact found" }

# Lệnh này THỰC SỰ cài ứng dụng: chỉ chạy trên môi trường thử.
msiexec.exe /i $msi.FullName /L*v ".\msi-install.log"

# Kiểm tra log sau khi quá trình cài hoàn tất.
Get-Item .\msi-install.log
```

`msiexec.exe /i` dùng để **install**; `/L*v` tạo **verbose log**. Khi kiểm tra cài đặt không tương tác trong CI, có thể thêm `/qn`, nhưng phải thực hiện trên VM/agent **được phép cài/gỡ** và xử lý reboot/installer exit codes một cách có chủ đích.

Các mã trả về Windows Installer thường cần biết:

| Exit code | Ý nghĩa thường gặp | Xử lý |
|---|---|---|
| **0** | Thành công. | Kiểm tra ứng dụng/shortcuts sau cài, không chỉ exit code. |
| **3010** | Thành công nhưng cần restart. | Đánh dấu yêu cầu reboot, không tự coi là lỗi source Java. |
| **1603** | Lỗi cài đặt nghiêm trọng/generic. | Đọc `msi-install.log`, tìm lỗi cụ thể, quyền, file locks, custom actions. |
| **1618** | Có quá trình Windows Installer khác đang chạy. | Đợi/quản lý thứ tự các job cài đặt, không chạy đồng thời. |

**Không** copy log thô có đường dẫn, user names, installation parameters hoặc environment details từ máy khách lên hệ thống công khai. Quản lý artifacts/retention và quyền truy cập log như dữ liệu vận hành.

### 11.3. Phân biệt log ứng dụng và log installer

| Phạm vi | Cách theo dõi | Câu hỏi cần trả lời |
|---|---|---|
| **Java app** | Console (khi có `--win-console`), application logs, JFR, health checks. | Runtime có khởi động, config/resources/modules/threads hoạt động không? |
| **jpackage build** | `jpackage --verbose`, `--temp`, output WiX. | WiX executable/extension/custom resource có build được không? |
| **Windows Installer** | `msiexec /L*v`, Windows Event Viewer và installer return codes. | Cài vào đâu, có bị UAC/policy/custom action chặn không? |
| **Distribution/security** | Authenticode verification, checksum, release record. | Artifact được phát hành có đúng phiên bản, chưa bị thay thế và được ký hợp lệ không? |

**Đừng dùng JFR để giải thích lỗi WiX `WIX0144`**: đó là lỗi của **tool build installer**, không phải runtime JVM. Ngược lại, WiX build log không thay thế JFR và application logs khi launcher đã cài khởi động nhưng treo/lỗi GC/virtual threads.

## 12. Versioning, upgrade identity và vòng đời phát hành

### 12.1. Định danh sản phẩm và phiên bản là hai thứ khác nhau

Mỗi ứng dụng Windows cần có **product identity ổn định** và **version thay đổi qua release**. `jpackage` cung cấp `--name`, `--vendor`, `--app-version` và `--win-upgrade-uuid`.

Ví dụ:

```text
Sản phẩm:       SamplePkg
Vendor:         ExampleCo
Upgrade UUID:   một GUID riêng và KHÔNG ĐỔI của SamplePkg
Release N:      1.0.0
Release N+1:    1.0.1
Kiến trúc:      Windows x64
Install scope:  per-user
```

Nếu phát hành bản mới, giữ **upgrade UUID** và tên/nhà phát hành theo hợp đồng Windows Installer; cập nhật `--app-version` với format hợp lệ. Cần nhớ Windows Installer có **quy tắc riêng với version fields**, không phải mọi chuỗi SemVer (ví dụ suffix `-beta` hoặc metadata `+build`) đều được dùng nguyên trạng trong MSI product version. Dùng **các phần số** tương thích với `jpackage`/MSI, và biểu diễn channel hoặc build metadata ở nơi khác nếu cần.

### 12.2. Những gì cần kiểm thử trong upgrade

| Trường hợp | Bài test |
|---|---|
| Cài `1.0.0` rồi nâng lên `1.0.1` | Phiên bản mới thay bản cũ theo product policy, launcher mới chạy. |
| Chạy app khi bắt đầu nâng cấp | Installer có xử lý file locks/ứng dụng đang chạy hợp lý không? |
| Chạy cài lại cùng phiên bản | Hành vi maintenance/repair đúng như thiết kế. |
| Có user data trong thư mục ứng dụng | Update không làm mất dữ liệu người dùng; không lưu mutable data trong Program Files một cách tùy tiện. |
| Nâng per-user sang per-machine | Không giả định Windows Installer tự chuyển scope; phải có migration plan riêng. |
| Gỡ ứng dụng | Gỡ binary/shortcuts đúng, giữ hoặc xóa user data theo chính sách đã thông báo. |
| Bản mới không hoạt động | Có cơ chế rollback/reinstall được kiểm thử, không dựa vào việc lưu MSI cũ vô thời hạn. |

**Không đặt file dữ liệu thay đổi của người dùng dưới thư mục cài trong `Program Files`** nếu không có lý do và mô hình permissions rõ. Với dữ liệu desktop, cân nhắc thư mục người dùng phù hợp như `%APPDATA%`/`%LOCALAPPDATA%` theo nhu cầu roaming/cache. Installer có quyền thay đổi phần cài đặt, nhưng không có nghĩa được phép xóa dữ liệu không thuộc quyền mình.

### 12.3. `--win-update-url` không phải hệ thống auto-update

`jpackage` có các option metadata như `--win-update-url`, nhưng **chỉ khai báo URL thông tin cập nhật không tạo sẵn** cơ chế download bản mới, xác minh chữ ký, rollback, delta update, hoặc bảo vệ chống downgrade. Nếu sản phẩm cần auto-update, thiết kế một **kênh cập nhật đã được đánh giá**: HTTPS, xác minh signer/artifact hashes, signed release metadata, version anti-rollback và quyền người dùng.

## 13. Bảo mật và tính toàn vẹn của gói cài đặt

### 13.1. Chữ ký Authenticode

Sau khi build ra MSI/EXE, quy trình phát hành Windows thường cần **ký mã** bằng certificate được tổ chức quản lý, tùy chính sách nội bộ và kênh phân phối.

```text
Source + approved dependencies
             |
             v
      Build and test JAR
             |
             v
      jpackage with pinned JDK/WiX
             |
             v
      Verify content and installer test
             |
             v
      Sign artifact(s) with approved cert
             |
             v
      Verify signature + checksum
             |
             v
      Publish via controlled channel
```

`jpackage --vendor "ExampleCo"` **không** ký số. Cần công cụ/signing service của Windows được tổ chức phê duyệt (ví dụ Windows SDK **SignTool** hoặc signing service/HSM) với certificate chain, timestamp phù hợp. **Không bao giờ commit private key, `.pfx` cùng mật khẩu hoặc token signing vào repository/CI logs**.

Để **kiểm tra**, dùng PowerShell trên artifact được ký:

```powershell
$installer = Get-ChildItem .\dist -File |
    Where-Object { $_.Extension -in '.msi', '.exe' } |
    Select-Object -First 1

if (-not $installer) { throw "Missing package" }
Get-AuthenticodeSignature $installer.FullName
Get-FileHash -Algorithm SHA256 $installer.FullName
```

**Đọc kết quả `Status`/`SignerCertificate` thật**; việc command chạy không có lỗi **không tự chứng minh `Status == Valid`**. Hash SHA-256 giúp nhận diện artifact, nhưng **hash không tạo xác thực nguồn gốc** nếu được gửi cùng kênh không đáng tin. Với doanh nghiệp, nên xác minh chữ ký và release metadata độc lập.

**Không ký rồi sửa installer** (thay resources hoặc repackage) mà quên ký lại: mọi mutation sau signing có thể làm chữ ký mất hiệu lực. Việc có chữ ký hợp lệ cũng **không tự bảo đảm** SmartScreen sẽ không hiện cảnh báo; reputation và chính sách endpoint là cơ chế độc lập.

### 13.2. Quản lý dependencies và licenses

Installer có thể chứa **application JARs**, runtime JDK, native DLLs, icons và WiX-generated resources. Khi phát hành, cần:

- **SBOM** hoặc inventory về JDK vendor/build, libraries, native binaries và phiên bản tương ứng.
- Kiểm tra license của **Java runtime, dependencies, WiX toolset/extensions và toolchain** theo cách sử dụng/thương mại của tổ chức; một tool build-time vẫn có điều khoản sử dụng cần xem.
- Quét dependency vulnerabilities, kiểm tra signing chain và nguồn tải WiX packages, pin SHA256/checksum khi chính sách yêu cầu.
- Không để **secrets, test database, private certificate, CI tokens hoặc local config nhạy cảm** lọt vào `--input`/`--resource-dir` hay artifact `--temp`.
- Xây các bộ cài cho **Windows x64/ARM64** theo runtime native architecture tương ứng; không đặt tên “universal” nếu chưa thử đủ kiến trúc.

**Đừng nhầm bundled Java runtime là giấy phép phân phối không điều kiện**. Runtime cần tuân theo các điều khoản của nhà phân phối JDK; việc người dùng không phải tự cài JDK là lợi ích kỹ thuật, không phải lời khuyên pháp lý.

### 13.3. Mô hình quyền

Một MSI có thể chạy với quyền cao hơn người dùng lúc cài, tùy policy/UAC. Hạn chế **custom actions** không cần thiết, tránh thực thi download/script từ nguồn không xác minh và không ghi file chạy được vào thư mục user-writable mà service quyền cao tin tưởng. Với `--resource-dir` tùy biến, **review scripts/XML như code có quyền trong quy trình phát hành**, không coi chúng là asset trang trí vô hại.

## 14. CI/CD: ma trận phiên bản và quality gates

### 14.1. Không chỉ chạy một build local rồi kết luận hỗ trợ WiX

Để xác nhận khả năng **WiX 4/5 từ JDK 24** tiếp tục phù hợp trên JDK mới, bạn nên có ít nhất các nhóm kiểm thử sau:

| Runtime/package JDK | WiX đã pin | Kết quả cần kiểm tra | Ghi chú |
|---|---|---|---|
| **JDK 25 LTS** | **WiX 4.x** | `app-image`, MSI, EXE, install/uninstall. | Dành cho nhánh dự án chọn WiX 4. |
| **JDK 25 LTS** | **WiX 5.x** | `app-image`, MSI, EXE, install/uninstall. | Nhóm minh họa chính của bài. |
| **JDK 27** | **WiX 4.x** | Kiểm tra lại CLI/runtime và installer compatibility. | Dùng build JDK 27 trên Windows; không tự suy kết quả giống JDK 25. |
| **JDK 27** | **WiX 5.x** | Kiểm tra lại template, source conversion, signing và upgrade. | Dùng để bắt regression khi nâng JDK. |
| **JDK/WiX ngoài ma trận** | Phiên bản khác (ví dụ WiX 6/7) | Thực hiện evaluation riêng nếu có nhu cầu. | Không dùng bản mới chỉ vì global tool tự update. |

**Đây là ma trận mục tiêu cần chạy**, **không phải báo cáo kết quả thực tế đã PASS** trên các tổ hợp đó. Các bản build trong tổ chức còn phụ thuộc vendor JDK, OS image, architecture, Windows policy và phiên bản cụ thể của WiX extensions.

### 14.2. Quy trình build kiểm soát

```text
Source revision + locked dependencies
          |
          v
Windows runner với JDK và WiX 4/5 pin phiên bản
          |
          v
Verify java/javac/jpackage/wix versions + extensions
          |
          v
Run application tests -> build JAR
          |
          v
Build app-image -> execute launcher -> smoke tests
          |
          v
Build MSI / EXE -> save verbose logs and manifests
          |
          v
Test VM: install -> launch -> upgrade/uninstall
          |
          v
Security scan -> sign -> verify -> hash -> release
```

**Build một lần, thử trên nhiều môi trường:** artifact cuối cần có **mã định danh release** gắn với commit/JDK/WiX versions, không tự lấy một file MSI có cùng tên từ một job khác mà coi là tương đương.

### 14.3. PowerShell: kiểm tra toolchain trước khi tạo installer

Đoạn dưới là ví dụ gate cho **job dùng WiX 5.0.2**. Nếu tổ chức dùng WiX 4 hoặc JDK 27, thay expected version theo **ma trận đã phê duyệt**:

```powershell
$ErrorActionPreference = 'Stop'
$expectedWix = '5.0.2'

$jpackageVersion = (jpackage --version | Out-String).Trim()
if ($LASTEXITCODE -ne 0) {
    throw "jpackage not available"
}
Write-Output "jpackage version: $jpackageVersion"

$actualWix = (wix --version | Out-String).Trim()
if ($LASTEXITCODE -ne 0 -or $actualWix -ne $expectedWix) {
    throw "Unexpected WiX version: $actualWix"
}

$extensions = wix extension list --global | Out-String
if ($LASTEXITCODE -ne 0) {
    throw "Cannot read WiX extensions"
}

if ($extensions -notmatch 'WixToolset.Util.wixext'
        -or $extensions -notmatch 'WixToolset.UI.wixext') {
    throw "Required WiX extensions not found"
}

Write-Output "Toolchain preflight passed"
```

**Gate này mới kiểm tra sự hiện diện của extension names**, chưa xác minh extension binary thực thi/phiên bản khớp. Trong CI thật phải kiểm tra **version của cả hai extension**, package origin, tool paths và **thực sự tạo MSI tối giản** rồi cài thử. Đừng coi `Toolchain preflight passed` là thay thế integration test.

### 14.4. Checklist trước khi publish

- [ ] Build agent là **Windows** đúng kiến trúc sản phẩm; JDK vendor/build được ghi lại.
- [ ] `javac` và `jpackage` đến từ **JDK mong muốn**, không trộn version từ PATH.
- [ ] WiX đúng **4.x hoặc 5.x đã pin**; `wix --version` và `wix extension list --global` được kiểm tra.
- [ ] Có **Util/UI extensions đúng phiên bản**, và quá trình `jpackage --type msi` không còn lỗi `WIX0144`.
- [ ] Source đã qua application tests; JAR chạy với `java -jar`, có đủ external dependencies và resource files.
- [ ] `app-image` chạy trên Windows sạch, không phụ thuộc một JDK/JRE riêng đã có trên máy.
- [ ] Runtime chứa **modules/native libraries/providers** cần thiết; không xóa nhầm resource khi shrink image.
- [ ] Cả **MSI và EXE** được dựng từ metadata/version nhất quán, không dùng stale app image.
- [ ] App metadata `--name`/`--vendor`/`--app-version`/`--win-upgrade-uuid` tuân thủ policy.
- [ ] Đã kiểm thử **per-user/per-machine** theo loại gói thực sự phát hành; kiểm tra Start Menu, Desktop, uninstall.
- [ ] Đã chạy **upgrade tests** từ phiên bản trước và kiểm tra user data/rollback/không cài song song ngoài ý muốn.
- [ ] Custom WiX sources từ `--resource-dir` đã được review, test với **WiX 4/5 schema** trên JDK đang dùng.
- [ ] Không có secrets/local credentials trong `--input`, `--resource-dir` hoặc `--temp` upload lên artifact storage.
- [ ] Installer đã được **ký số** nếu policy yêu cầu, chữ ký verified và checksum release được lưu.
- [ ] Có đường thu thập `jpackage`/WiX logs và `msiexec /L*v` logs với data-retention policy.
- [ ] Đã kiểm tra **license compliance** cho runtime, toolchain và các thư viện được phân phối.

## 15. Câu hỏi và bài tập

### Bài tập 1 — Nhận diện thay đổi Java 24

Giải thích vì sao:

1. Một hướng dẫn Java 21 chỉ dùng `candle.exe`/`light.exe` không nên được copy làm cách đóng gói mặc định cho **JDK 25 + WiX 5**.
2. **JDK-8319457** không chỉ thêm khả năng tìm `wix.exe` mà còn hỗ trợ **chuyển đổi nguồn WiX tùy biến**.
3. Nếu có nhiều phiên bản WiX trên máy, việc `jpackage` tự chọn bản mới nhất có thể làm build CI **khó tái lập**.

### Bài tập 2 — Dựng application image

Tạo `SamplePkg.java` và JAR như mục 5. Dựng `app-image` với `--win-console`, chạy launcher bằng đường dẫn trong `dist` rồi đối chiếu **`Runtime.version()`** với Java runtime được đóng kèm. Thử trên VM không có JDK bên ngoài.

**Câu hỏi:** Vì sao test này nên chạy **trước** khi thử MSI/EXE? Những lỗi nào được cô lập khỏi WiX?

### Bài tập 3 — WiX 4/5 extensions

Trên một Windows build agent được phép chỉnh toolchain, kiểm tra:

```powershell
wix --version
wix extension list --global
```

Nếu build MSI thất bại với `WIX0144` cho `WixToolset.Util.wixext`, xác định chính xác tên extension bị thiếu và phiên bản CLI, cài extension **khớp version**. Sau đó thử lại `--type msi --verbose`. Không thay `javac --release` hoặc dùng WiX 3 như một “giải pháp nhanh” cho lỗi extension.

### Bài tập 4 — MSI và EXE

Tạo cả `msi` và `exe` từ **cùng app image**. Ghi tên file, SHA-256, JDK version, WiX version và các tùy chọn cài đặt. So sánh UX trên Windows VM. Phân biệt **EXE setup** và **EXE launcher** trong app-image.

### Bài tập 5 — Kiểm thử upgrade

Phát hành `1.0.0`, sau đó dựng `1.0.1` với **cùng `--win-upgrade-uuid`**. Cài bản cũ, nâng bản mới và kiểm tra shortcuts, data, launcher, registry/uninstall. Thử tình huống **app đang chạy lúc upgrade** và một phiên cài không đủ quyền.

**Không dùng cùng upgrade UUID cho hai sản phẩm khác nhau.** Không tạo UUID mới mỗi release rồi kết luận tính năng upgrade đã được kiểm thử.

### Bài tập 6 — Tùy biến WiX

Khởi đầu từ một MSI **không có `--resource-dir`**. Bổ sung **chỉ một** file override cần thiết, dùng `--temp` để giữ generated WiX sources. Nếu custom `main.wxs` cũ viết dạng WiX 3, kiểm tra conversion sang v4 schema; đừng coi conversion là bảo đảm custom action hoạt động trên WiX 5.

### Câu hỏi tự kiểm tra

1. `jpackage` có phải tính năng mới xuất hiện lần đầu trong Java 24 không? JDK 24 bổ sung hỗ trợ **toolset nào**?
2. Vì sao không thể build Windows MSI trực tiếp bằng `jpackage --type msi` trên Linux/macOS?
3. Phân biệt `--type app-image`, `--type msi` và `--type exe`.
4. Tại sao **app-image thành công** không bảo đảm **MSI cài/gỡ thành công**?
5. `wix --version` thành công nhưng `jpackage` báo `WIX0144` — thiếu điều kiện nào?
6. Vì sao nên cài **WiX extensions cùng version** và pin WiX CLI trên Windows CI?
7. Khi dùng `--app-image` để đóng MSI, có nên thêm `--main-jar`/`--input` hay không?
8. `--win-console` dành cho loại ứng dụng nào? Ứng dụng desktop GUI có cần không?
9. `--win-upgrade-uuid` khác `--app-version` như thế nào?
10. Vì sao `--vendor "ExampleCo"` không thay cho code signing?
11. Tại sao WiX custom XML v3 không nên được dùng nguyên xi làm template mới cho WiX 5?
12. Lỗi `UnsatisfiedLinkError` sau cài có luôn do WiX/Windows Installer không?
13. Nếu MSI install thất bại với code `1603`, nên thu log như thế nào?
14. Tại sao `--win-per-user-install` không bảo đảm không gặp Group Policy/UAC restriction?
15. Cần những bước nào để xác nhận một installer đã được ký đúng và không chứa secrets?

## 16. Nguồn chính thức và tổng kết

### Java / OpenJDK / Oracle

- [Oracle — JDK 24 Release Notes, JDK-8319457](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html): **`jpackage` hỗ trợ WiX 4 và 5 trên Windows**, chọn WiX mới nhất được phát hiện, chuyển WiX v3 custom sources sang v4 schema.
- [Oracle — The Arrival of Java 24](https://blogs.oracle.com/java/the-arrival-of-java-24): mô tả ngắn về thay đổi WiX của `jpackage` trong Java 24.
- [OpenJDK — JEP 392: Packaging Tool](https://openjdk.org/jeps/392): mốc `jpackage` trở thành công cụ chính thức từ Java 16.
- [Oracle — `jpackage` Command, JDK 24](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jpackage.html): tùy chọn Windows của phiên bản đầu hỗ trợ WiX 4/5.
- [Oracle — `jpackage` Command, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jpackage.html): syntax `--input`, `--main-jar`, `--runtime-image`, `--type`, `--win-console` và Windows MSI/EXE flags cho baseline LTS.
- [Oracle — `jpackage` Command, JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jpackage.html): cập nhật tài liệu CLI, `--verbose` logging categories, runtime và platform options trên JDK mới.
- [Oracle — Packaging Overview, JDK 25](https://docs.oracle.com/en/java/javase/25/jpackage/packaging-overview.html): Windows formats, WiX requirement, `app-image` và giới hạn build **trên chính hệ điều hành đích**.
- [Oracle — Packaging Overview, JDK 27](https://docs.oracle.com/en/java/javase/27/jpackage/packaging-overview.html): xác nhận pipeline app image → MSI/EXE vẫn áp dụng ở JDK hiện hành.
- [Oracle — Basic Packaging, JDK 25](https://docs.oracle.com/en/java/javase/25/jpackage/basic-packaging.html): app launcher, bundled runtime, install paths per-user/per-machine.
- [Oracle — Override jpackage Resources, JDK 25](https://docs.oracle.com/en/java/javase/25/jpackage/override-jpackage-resources.html): `--resource-dir`, `main.wxs`, `overrides.wxi`, `--temp` và `--verbose`.
- [Oracle — `jlink` Command, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jlink.html): runtime image tùy biến và giới hạn modules.
- [Oracle — `jdeps` Command, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jdeps.html): phân tích module dependencies trước khi dựng runtime.

### WiX Toolset và Windows Installer

- [WiX Toolset — Get Started](https://docs.firegiant.com/wix/): cách dùng WiX CLI/SDK và tham chiếu tài liệu.
- [WiX — Extension and Custom Action Docs](https://docs.firegiant.com/wix/tools/wixext/): cách cài và sử dụng **versioned extensions**, `WixToolset.Util.wixext` và `WixToolset.UI.wixext`.
- [WiX — `wix.exe` Command Reference](https://docs.firegiant.com/wix/tools/wixexe/): `wix extension add`, `list`, `build` và xác định tool versions.
- [NuGet — WiX CLI Versions](https://www.nuget.org/packages/wix/): kiểm tra sự tồn tại của **WiX 4.0.6 / 5.0.2** và những phiên bản WiX mới hơn; lý do phải pin version trong CI.
- [Microsoft Learn — Windows Installer](https://learn.microsoft.com/en-us/windows/win32/msi/windows-installer-portal): Windows Installer model, logging, component/upgrade semantics.
- [Microsoft Learn — `msiexec` command-line options](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/msiexec): `/i`, `/qn`, `/L*v` và troubleshooting logs.
- [Microsoft Learn — SignTool](https://learn.microsoft.com/en-us/windows/win32/seccrypto/signtool): chữ ký số Windows Authenticode, kiểm tra signer/hash và phát hành.

### Tóm tắt

**Java 24 thêm hỗ trợ WiX 4 và WiX 5 cho `jpackage`**; trên JDK 25 LTS/27, quy trình thực tế vẫn là **build JAR → smoke-test `app-image` → tạo MSI/EXE trên Windows**. WiX 4/5 dùng **`wix.exe` và extension cache**, cần pin phiên bản CLI/extensions; thiếu **Util/UI extensions** có thể gây `WIX0144`/exit 144 dù Java source hoàn toàn đúng. `jpackage` hỗ trợ custom WiX sources và chuyển đổi **v3 → v4**, nhưng phải kiểm thử custom actions và install/upgrade. Trước phát hành, hãy xác minh **version/upgrade UUID, runtime modules, installer logs, cài/gỡ trong Windows VM sạch, code signing, artifact hashes và security/license policy**. Một MSI/EXE được tạo ra chỉ là **đầu ra build**, không phải chứng nhận đã hoạt động, an toàn hoặc sẵn sàng triển khai.
