# JAVA_HOME, PATH và lựa chọn JDK làm ví dụ

> **Chương:** Môi trường công cụ
>
> **Học phần:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Làm chủ môi trường dòng lệnh qua shell, đường dẫn, quoting, biến môi trường, luồng vào ra, pipeline và mã thoát. Thực hành viết script, kiểm soát tiến trình, cấu hình PATH và phân biệt Bash với PowerShell để tự động hóa công việc an toàn, dễ kiểm tra.

Một máy phát triển có JDK 17 và JDK 21. Khi mở terminal, `java -version` hiển thị một bản; `javac -version` lại hiển thị bản khác. `echo "$JAVA_HOME"` cho thấy một đường dẫn thứ ba. Dự án trong IDE vẫn chạy được, nhưng lệnh build trong CI báo *unsupported class file major version*, *invalid target release* hoặc *Java compiler not found*. Nếu vội sửa `PATH` hoặc `JAVA_HOME` toàn hệ thống theo một hướng dẫn bất kỳ, ta có thể làm hỏng các dự án đang cần bản JDK khác.

Vấn đề gốc là **có nhiều cơ chế chọn Java khác nhau**. Shell tìm executable `java`/`javac` theo `PATH` và quy tắc command lookup của nó; `JAVA_HOME` chỉ là một **quy ước biến môi trường** mà nhiều công cụ dùng để tìm vị trí Java; Maven, Gradle, IDE, version manager và toolchains còn có những thiết lập **riêng**. Các cơ chế này có thể trỏ đến những bản cài đặt khác nhau mà vẫn hợp lệ, hoặc có thể mâu thuẫn làm build không tái lập được.

Bài học dùng JDK làm ví dụ cụ thể để hiểu cách quản lý **môi trường công cụ**: truy tìm executable thật được chạy, phân biệt environment của process với cấu hình lâu dài, chọn JDK có chủ đích cho một phiên hoặc một dự án, tránh làm bẩn `PATH`, và kiểm tra **bản JDK thực sự được từng công cụ sử dụng**. Ví dụ sử dụng lệnh **chỉ đọc** hoặc thay đổi environment của **process hiện tại/tiến trình con**; không yêu cầu sửa Registry, file profile hệ thống, symlink chung hoặc cấu hình máy không thuộc quyền sở hữu.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt JDK, Java runtime, Java launcher `java` và trình biên dịch `javac`.
2. Hiểu cấu trúc một JDK và vị trí thư mục `bin`.
3. Giải thích `JAVA_HOME` nên trỏ tới **thư mục gốc của JDK**, không phải `bin`.
4. Giải thích tại sao `java -version` không nhất thiết phản ánh `JAVA_HOME`.
5. Phân biệt PATH lookup với việc một công cụ đọc `JAVA_HOME`.
6. Xác định `java` và `javac` thực tế qua `command -v`, `type -a`, `where.exe` và `Get-Command`.
7. Hiểu `PATH`, `PATHEXT`, symbolic links, shell command cache và các executable shims.
8. Kiểm tra version và kiến trúc bằng những lệnh thích hợp với Java 8 hoặc Java 9+.
9. Truy nguyên một đường dẫn `java` qua symlink/alternatives trên Linux.
10. Dùng `/usr/libexec/java_home` trên macOS khi công cụ có sẵn.
11. Kiểm tra Java từ CMD và PowerShell trên Windows.
12. Phân biệt `Process`, `User`, `Machine` environment trên Windows.
13. Chọn JDK cho một lệnh hoặc một shell con **mà không sửa cấu hình persistent**.
14. Tránh thêm trùng `JAVA_HOME/bin` vào PATH khi nạp cấu hình nhiều lần.
15. Hiểu vai trò của SDKMAN!, jenv, asdf, mise và các trình quản lý phiên bản khác.
16. Phân biệt JDK của shell, IDE, Maven, Gradle, daemon và Java toolchains.
17. Phân biệt Java chạy build tool với JDK dùng biên dịch/test theo toolchain.
18. Kiểm tra trường hợp `java` và `javac` chọn **khác bản cài đặt**.
19. Hiểu vì sao CI/container/service có PATH và HOME khác terminal tương tác.
20. Tránh `setx PATH` làm mất dữ liệu môi trường trên Windows.
21. Tránh PATH hijacking, shims không tin cậy và lộ thông tin khi debug.
22. Thiết kế hợp đồng Java version có thể kiểm chứng cho nhóm phát triển.

## 2. Mô hình: có ba câu hỏi độc lập

Trước khi chỉnh biến, hãy hỏi **ba câu khác nhau**:

| Câu hỏi | Cách tìm câu trả lời | Giá trị thu được |
| --- | --- | --- |
| Gõ `java` thì **file nào** được chạy? | `command -v`, `type -a`, `Get-Command`, `where.exe`, kiểm tra symlink/shim. | Đường tìm executable của shell. |
| `JAVA_HOME` hiện trỏ đến đâu? | `printf '%s\n' "$JAVA_HOME"` hoặc `$env:JAVA_HOME`. | Một biến môi trường, không tự chứng minh executable đang dùng. |
| Maven/Gradle/IDE **dùng JDK nào**? | Version output, cấu hình toolchain/IDE, log build hoặc process thực. | JDK điều khiển build, compile hoặc run theo từng tầng. |

**Không thay câu hỏi này bằng câu hỏi khác.** `JAVA_HOME=/opt/jdk-21` là một thông tin; `command -v java` trả `/usr/bin/java` là thông tin khác. Cần xác định `/usr/bin/java` là symlink tới đâu và build tool có thật sự dùng giá trị nào.

## 3. Sơ đồ đường chọn Java

```mermaid
flowchart TD
    A["Shell / IDE / CI launcher"] --> B{"Cách xác định Java?"}
    B -->|"Gọi java theo tên"| C["Command lookup theo PATH\n+ alias / function / shim"]
    B -->|"Đọc JAVA_HOME"| D["JAVA_HOME/bin/java\nnếu tool có hỗ trợ"]
    B -->|"Toolchain / IDE setting"| E["JDK được cấu hình riêng\nhoặc auto-detect"]
    C --> F["Executable hoặc symlink được chọn"]
    D --> F
    E --> F
    F --> G["Java runtime/launcher đang chạy"]
    E --> H["JDK dùng compiler/test\ncó thể khác JVM chạy build"]
```

**Sơ đồ khái niệm:** Không phải Java launcher nào cũng đọc `JAVA_HOME`, và không phải mọi build tool đều dùng `JAVA_HOME` theo cùng cách. Một chương trình có thể chọn JDK dựa trên setting, toolchain, plugin hoặc environment của launcher.

## 4. JDK là gì và khác JRE thế nào?

**JDK (Java Development Kit)** cung cấp runtime và công cụ phát triển Java, điển hình:

- `bin/java`: Java launcher, thường dùng chạy ứng dụng.
- `bin/javac`: Java compiler.
- `bin/jar`, `bin/javadoc`, `bin/javap`: các công cụ khác tùy phiên bản/phân phối.
- Runtime modules, libraries, configuration và metadata của JDK.

**JRE (Java Runtime Environment)** theo cách gọi truyền thống là môi trường thực thi, có thể không bao gồm compiler. Với Java 8, nhiều bản JDK có một thư mục con `jre`; từ Java 9 trở lên, cách bố trí runtime theo module thay đổi và không nên giả định luôn có `jdk/jre` như trước.

### Kết luận cho người viết build script

Nếu tác vụ cần biên dịch, kiểm tra:

```sh
"$JAVA_HOME/bin/javac" -version
```

không chỉ:

```sh
"$JAVA_HOME/bin/java" -version
```

Một Java runtime chạy được chương trình **không chứng minh** JDK compiler có sẵn.

## 5. `JAVA_HOME` nên chỉ thư mục nào?

Ví dụ Linux:

```text
/opt/jdks/jdk-21/
├── bin/
│   ├── java
│   └── javac
├── conf/
└── lib/
```

Một giá trị hợp lý:

```text
JAVA_HOME=/opt/jdks/jdk-21
```

Không phải:

```text
JAVA_HOME=/opt/jdks/jdk-21/bin
```

Vì các tool dùng quy ước:

```text
$JAVA_HOME/bin/java
$JAVA_HOME/bin/javac
```

Nếu trỏ `JAVA_HOME` vào `bin`, chúng có thể tìm nhầm đường dẫn dạng:

```text
/opt/jdks/jdk-21/bin/bin/java
```

### Trên macOS

Một ví dụ JDK bundle có dạng:

```text
/Library/Java/JavaVirtualMachines/example-21.jdk/Contents/Home
```

Giá trị `JAVA_HOME` thông thường là **`Contents/Home`**, không phải root bundle `.jdk` và cũng không phải `Contents/Home/bin`.

### Trên Windows

Ví dụ JDK root:

```text
C:\Program Files\ExampleJDK\jdk-21
```

Lệnh chạy Java trong đó thường ở:

```text
C:\Program Files\ExampleJDK\jdk-21\bin\java.exe
```

Những path chỉ là ví dụ: phải dùng đường dẫn thật của **JDK đang được cài và tin cậy** trên máy.

## 6. `JAVA_HOME` là quy ước, không phải công tắc đổi JDK toàn hệ thống

Một shell POSIX có thể đặt:

```sh
JAVA_HOME=/opt/jdks/jdk-21
export JAVA_HOME
```

Nhưng khi gõ:

```sh
java -version
```

shell thường tìm executable `java` theo **PATH và command lookup**, không tự hiểu rằng phải chạy `"$JAVA_HOME/bin/java"`.

Nếu PATH có:

```text
/usr/local/bin:/usr/bin:/opt/jdks/jdk-21/bin
```

thì executable đầu tiên phù hợp trong chuỗi tìm kiếm có thể là Java cài ở nơi khác.

### Ngược lại

Nếu chạy:

```sh
"$JAVA_HOME/bin/java" -version
```

bạn gọi **trực tiếp launcher trong JDK đã chỉ định**, không trông chờ PATH tìm `java` bằng tên ngắn. Phải kiểm tra file tồn tại, có quyền thực thi và `JAVA_HOME` không rỗng trước khi gọi trong script quan trọng.

## 7. `PATH` là gì trong bài toán chọn Java?

Trên Unix-like, PATH là danh sách thư mục, thường phân tách bằng `:`:

```text
/usr/local/bin:/usr/bin:/bin:/opt/jdks/jdk-21/bin
```

Trên Windows, PATH thường phân tách bằng `;`:

```text
C:\Windows\System32;C:\Tools;C:\Program Files\ExampleJDK\jdk-21\bin
```

Khi người dùng nhập tên `java`, shell hoặc process creation API áp các quy tắc command lookup phù hợp, thường có PATH làm nguồn tìm kiếm. **Thứ tự rất quan trọng**.

### Ba hệ quả

1. JDK có `bin` **đứng sớm hơn** có thể được chọn trước JDK khác.
2. Thay `JAVA_HOME` mà không thay PATH **có thể không đổi** kết quả `java -version`.
3. Thay PATH mà không thay `JAVA_HOME` có thể khiến `java` và build tool dùng **hai JDK khác nhau**.

PATH mô tả đường tìm lệnh, không phải cơ sở dữ liệu xác nhận version, vendor hay nguồn tin cậy của JDK.

## 8. Tên `java` có thể là executable, symlink, shim hoặc wrapper

Khi gõ:

```sh
java -version
```

shell có thể tìm thấy:

- Executable trực tiếp trong thư mục `bin` của JDK.
- Symlink như `/usr/bin/java` trỏ qua trình quản lý alternatives.
- Shim của SDKMAN!, jenv, asdf, mise hoặc công cụ khác.
- Shell function/alias có tên `java`.
- Wrapper script điều chỉnh environment rồi chạy Java thật.

Vì vậy, **đường dẫn được tìm thấy đầu tiên chưa chắc là JDK home thật**.

### Đừng xóa shim hoặc symlink khi chưa hiểu

Một symlink của package manager có thể là phần của cơ chế chọn Java chuẩn cho hệ thống. Thay hoặc xóa nó thủ công có thể ảnh hưởng nhiều chương trình. Hãy kiểm tra nó trỏ tới đâu trước.

## 9. Đọc `JAVA_HOME` an toàn trên POSIX shell

Trong Bash/Zsh/sh:

```sh
printf 'JAVA_HOME=%s\n' "${JAVA_HOME-<unset>}"
```

Cú pháp `${JAVA_HOME-<unset>}` hiển thị marker khi biến **không được đặt**. Nó không làm thay đổi biến.

Kiểm tra thư mục gốc nếu biến được đặt:

```sh
if [ -n "${JAVA_HOME-}" ]; then
    if [ -x "$JAVA_HOME/bin/java" ] &&
       [ -x "$JAVA_HOME/bin/javac" ]; then
        printf 'JAVA_HOME looks like a usable JDK candidate\n'
    else
        printf 'JAVA_HOME missing java or javac\n' >&2
    fi
fi
```

### Hạn chế của kiểm tra `-x`

- Có quyền execute không có nghĩa executable đúng kiến trúc hay runtime hoạt động.
- Không bảo đảm file thuộc vendor tin cậy.
- JDK có thể thiếu thành phần trong bản cài đặt rút gọn hoặc bị hỏng.
- File có thể thay đổi giữa kiểm tra và sử dụng.
- Một tool có thể có hợp đồng `JAVA_HOME` khác.

Phải chạy lệnh kiểm tra version phù hợp nếu muốn xác minh **JDK dùng được**.

## 10. Lấy phiên bản Java: chú ý Java 8 và Java 9+

Lệnh tương thích phổ biến:

```sh
java -version
javac -version
```

`java -version` dùng được trên Java 8 và các bản mới, thường in thông tin version trên **stderr** ở nhiều launcher. Không coi thiếu text ở stdout là bằng chứng Java không chạy.

Từ Java 9 trở lên còn có:

```sh
java --version
```

**Không áp `java --version` như yêu cầu bắt buộc cho Java 8**: một số launcher cũ không hỗ trợ option hai dấu gạch.

### Điều gì nên so sánh?

- Major version có đúng với dự án không?
- `java` và `javac` có cùng family/version dự kiến không?
- Distribution/vendor và architecture có phù hợp không?
- Toolchain có chạy Java ở đúng môi trường (host/container/CI) không?

Không parse chuỗi version một cách mù quáng từ stdout bằng regex chỉ phù hợp một vendor/phiên bản.

## 11. Một bảng phân biệt nhanh

| Thông tin | Ví dụ lệnh | Điều có thể suy ra |
| --- | --- | --- |
| Đường dẫn biến `JAVA_HOME` | `printf '%s\n' "$JAVA_HOME"` | Tool nào đọc biến có thể dùng home này. |
| Java được PATH chọn | `command -v java` | Vị trí/định nghĩa command do shell báo. |
| Compiler được PATH chọn | `command -v javac` | Vị trí/định nghĩa `javac`. |
| Version của Java theo PATH | `java -version` | Launcher hiện được gọi từ shell và thông tin version. |
| Version compiler theo PATH | `javac -version` | Compiler hiện được gọi và version. |
| Version Java trong JAVA_HOME | `"$JAVA_HOME/bin/java" -version` | Runtime tại JDK root được chỉ định. |
| Compiler trong JAVA_HOME | `"$JAVA_HOME/bin/javac" -version` | Compiler tại root được chỉ định. |

**Một dòng trong bảng không thay thế toàn bộ các dòng còn lại.** Khi chẩn đoán lệch JDK, cần đối chiếu cả đường dẫn và version.

## 12. `command -v`, `type -a` và `which` trên Linux/macOS

Trên shell POSIX:

```sh
command -v java
command -v javac
```

cho biết shell sẽ phân giải tên command theo cách nào; với một số shell, kết quả có thể là tên function/alias, không nhất thiết là đường dẫn executable.

Trong **Bash**:

```bash
type -a java
type -a javac
```

liệt kê các cách phân giải command, có thể cho thấy alias/function và nhiều file trên PATH.

### Vì sao không chỉ dùng `which java`?

`which` thường là executable ngoài hoặc utility với semantics riêng; nó có thể không biết alias/function hoặc command cache của shell hiện tại. Không có nghĩa `which` vô dụng, nhưng khi debug shell lookup, **`type -a` và `command -v` thường sát cơ chế shell hơn**.

Nếu dùng Zsh/Fish, các công cụ và cú pháp tương tự có thể khác; hãy kiểm tra help của shell thật.

## 13. Command cache của Bash và PATH thay đổi

Bash có thể ghi nhớ đường dẫn executable đã tìm qua **hash table** để tăng tốc.

Quan sát:

```bash
hash
type -a java
```

Nếu bạn vừa thay cấu hình executable/PATH hoặc symlink và nghi shell đang dùng kết quả cũ, trong Bash có thể thử:

```bash
hash -r
```

để xóa bảng hash command của Bash hiện tại.

### Giới hạn

- `hash -r` không sửa `JAVA_HOME`.
- Nó không thay symlink hoặc JDK đang cài.
- Nó không làm process đang chạy tự đổi runtime.
- Không phải shell nào cũng có `hash -r` cùng semantics.
- Nó không sửa cấu hình Java riêng của Gradle daemon hay IDE.

**Đừng dùng `hash -r` thay cho việc xác định đường dẫn java/javac thật**.

## 14. Symlink và alternatives trên Linux

Trên một số Linux distribution:

```text
/usr/bin/java
    → /etc/alternatives/java
        → /usr/lib/jvm/example-jdk/bin/java
```

Chuỗi trên chỉ minh họa; không phải mọi máy có cùng cơ chế hoặc directory.

Lệnh chỉ đọc phổ biến trên Linux:

```sh
ls -l /usr/bin/java
```

Trên GNU/Linux có thể dùng:

```sh
readlink -f /usr/bin/java
```

để resolve đường dẫn symlink thực tế.

### Tính di động

`readlink -f` là tiện ích phổ biến của GNU coreutils, **không bảo đảm có cùng option trên mọi macOS/BSD**. Nếu mục tiêu là portable shell, không ràng buộc script vào `readlink -f` mà không kiểm tra OS.

Trên Linux dùng hệ Debian/Ubuntu, có thể quan sát:

```sh
update-alternatives --display java
```

Trên hệ khác có thể dùng `alternatives --display java` hoặc manager khác. **Đây không phải API POSIX chung**.

## 15. Java alternatives và compiler alternatives có thể lệch nhau

Một máy có thể có các lựa chọn:

```text
java  → JDK 21
javac → JDK 17
```

Nếu cấu hình `java` và `javac` trong alternatives/command lookup không đồng bộ, phiên bản compiler/runtime có thể khác nhau.

### Kiểm tra chỉ đọc

```sh
command -v java
command -v javac
java -version
javac -version
```

Nếu có symlink, kiểm tra target theo công cụ của hệ đích.

### Không đổi alternatives để thử bài học

Các lệnh cấu hình hệ thống như `update-alternatives --config java` có thể thay executable mặc định **cho nhiều process khác**. Đó là thay đổi quản trị, không phải bước bắt buộc của lab.

Với một dự án riêng, **chọn JDK trong phiên shell/CI** thường là phạm vi dễ kiểm soát hơn.

## 16. macOS: tìm JDK qua `/usr/libexec/java_home`

Trên macOS có tiện ích hệ thống:

```sh
/usr/libexec/java_home -V
```

để xem các Java installations mà tiện ích nhận diện theo cơ chế của macOS. Thông tin có thể được in qua stderr; đừng coi việc không thấy stdout là “không có JDK” khi dùng `-V`.

Có thể yêu cầu một major version khi bản đó được cài:

```sh
/usr/libexec/java_home -v 17
```

Thường tiện ích trả về đường dẫn `Contents/Home` của một JDK phù hợp.

### Chọn JDK theo major version cho một shell

```sh
jdk_home=$(/usr/libexec/java_home -v 17) || {
    printf 'JDK 17 not found through macOS java_home\n' >&2
    exit 2
}
```

Đây là mẫu để dùng **trong script hoặc shell con**, không phải hướng dẫn đổi cấu hình toàn máy. Nếu tiện ích không có hoặc không tìm thấy bản yêu cầu, phải dừng và kiểm tra bản cài đặt, không tự chọn JDK khác.

## 17. Lưu ý macOS GUI apps và shell environment

Trên macOS, một IDE mở từ GUI (Finder/Dock/launcher) có thể không nhận `JAVA_HOME` và PATH giống terminal mở từ shell login/interactive. Một terminal có thể `export JAVA_HOME=...` trong file profile, nhưng một ứng dụng GUI được khởi động bằng cơ chế khác **không đọc profile đó**.

### Hệ quả

- `java -version` trong Terminal không chứng minh IDE đang dùng cùng Java.
- Setting JDK của IDE có thể hoàn toàn độc lập.
- Build chạy từ IDE và build chạy từ terminal có thể khác.
- Không nên sửa file shell profile chỉ để chữa một IDE có **Project SDK** cấu hình sai.

**Kiểm tra chính quá trình chạy build**, không chỉ cửa sổ terminal thuận tiện nhất.

## 18. Windows CMD: quan sát Java và JAVA_HOME

Trong CMD:

```cmd
echo %JAVA_HOME%
where.exe java
where.exe javac
java -version
javac -version
```

**Đây là thao tác quan sát**, trừ khi `java` hoặc `javac` được tìm thấy là một executable không tin cậy. Trên máy quản trị, cần xem đường dẫn trước khi chạy file lạ.

### Những điểm cần phân biệt

- `%JAVA_HOME%` được CMD mở rộng từ environment của CMD process.
- `where.exe java` tìm những file phù hợp theo đường tìm kiếm.
- `java -version` thực thi command được CMD chọn theo lookup rules.
- `javac -version` có thể trỏ tới JDK khác.
- `where.exe` có thể in nhiều kết quả.
- Một số Windows có shim/launcher hoặc đường `javapath`; không mặc định kết quả đầu là JDK root.

Đặc biệt, việc `echo %JAVA_HOME%` hiển thị một chuỗi **không chứng minh** thư mục ấy tồn tại hoặc chứa JDK đầy đủ.

## 19. Windows: quote một đường dẫn JDK có dấu cách

Đường dẫn kiểu:

```text
C:\Program Files\ExampleJDK\jdk-21
```

có dấu cách, nên trong CMD khi gọi theo path đầy đủ:

```cmd
"%JAVA_HOME%\bin\java.exe" -version
"%JAVA_HOME%\bin\javac.exe" -version
```

Nếu `JAVA_HOME` bị đặt sai thành chuỗi rỗng, các lệnh có thể tạo path không mong muốn. Trong batch production cần **kiểm tra trước**:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

if not defined JAVA_HOME (
    echo JAVA_HOME is not defined. 1>&2
    exit /b 2
)

if not exist "%JAVA_HOME%\bin\javac.exe" (
    echo JDK compiler not found at JAVA_HOME. 1>&2
    exit /b 3
)

"%JAVA_HOME%\bin\javac.exe" -version
set "rc=%ERRORLEVEL%"

endlocal & exit /b %rc%
```

Cú pháp kiểm tra này dành cho **path/config đã được tin cậy**. Với biến đến từ nguồn không tin cậy, CMD percent expansion, delayed expansion, dấu nháy và metacharacters vẫn đòi hỏi thiết kế/kiểm thử riêng; không nhét giá trị tùy ý vào batch rồi coi quote là bảo mật tuyệt đối.

## 20. Windows `PATHEXT` và các shim

Trong CMD:

```cmd
echo %PATHEXT%
```

`PATHEXT` có thể ảnh hưởng việc tìm chương trình khi người dùng gõ `java` thay vì `java.exe`. Một đường dẫn trên PATH có thể chứa các wrapper `.cmd`, `.bat` hoặc `.exe` cùng tên.

Trên Windows, cũng có thể gặp:

- Alias hoặc executable shim do package manager tạo.
- Directory `javapath` do installer quản lý.
- Một wrapper `.cmd` chọn bản Java theo project.
- File cùng tên `java.exe` ở directory sớm hơn JDK dự kiến.
- Terminal khác nhận một environment block cũ.

**Không xóa directory `javapath` hay wrapper chỉ vì thấy nó trong PATH.** Trước tiên xác định nó thuộc công cụ nào, mục đích của nó và cách cấu hình chính thức của tool đó.

## 21. PowerShell: lệnh `where` và `where.exe` khác nhau

Trong PowerShell, `where` có thể là alias của `Where-Object`; để tìm executable Windows, nên dùng tên đầy đủ:

```powershell
where.exe java
where.exe javac
```

Để xem PowerShell giải quyết command name như thế nào:

```powershell
Get-Command -All java
Get-Command -All javac
```

Có thể chỉ rõ loại application:

```powershell
Get-Command -Name java -CommandType Application -All
```

### Không chỉ nhìn một kết quả

Nếu `Get-Command -All java` cho nhiều dòng, hãy xác định đúng `Source`, `Path` hoặc command type phù hợp. Nếu có alias/function tên `java`, cách gọi thực tế trong PowerShell có thể khác CMD.

**Mỗi shell có quy tắc command precedence riêng**, dù dùng chung biến PATH của process.

## 22. PowerShell: `$env:JAVA_HOME` không phải `%JAVA_HOME%`

Đọc biến trong PowerShell:

```powershell
$env:JAVA_HOME
$env:Path
```

Còn:

```powershell
'%JAVA_HOME%'
```

là **chuỗi literal** trong PowerShell, không được PowerShell tự mở rộng theo cú pháp CMD.

### Gọi Java ở path cụ thể

```powershell
$javaExe = Join-Path $env:JAVA_HOME 'bin\java.exe'

if (-not (Test-Path -LiteralPath $javaExe -PathType Leaf)) {
    throw "Java executable not found under JAVA_HOME"
}

& $javaExe '-version'
$rc = $LASTEXITCODE
Write-Output "Exit code: $rc"
```

Toán tử `&` rất quan trọng khi executable path chứa dấu cách và được lưu trong biến. Không xây toàn bộ chuỗi `"C:\Program Files\...\java.exe -version"` rồi cố `&` một lần: `&` nhận tên command, không tự parse chuỗi thành executable và arguments.

## 23. Windows: Process, User và Machine environment

Windows có những phạm vi lưu biến khác nhau:

| Phạm vi | Công dụng | Điều cần nhớ |
| --- | --- | --- |
| `Process` | Môi trường hiện tại của CMD/PowerShell và child process. | Có thể thay để thử trong phiên mà không sửa Registry User/Machine. |
| `User` | Cấu hình persistent của tài khoản Windows. | Tác động tới các process được tạo với environment phù hợp về sau. |
| `Machine` | Cấu hình persistent cấp máy. | Có phạm vi rộng và thường cần quyền quản trị. |

Trong PowerShell:

```powershell
[Environment]::GetEnvironmentVariable('JAVA_HOME', 'Process')
[Environment]::GetEnvironmentVariable('JAVA_HOME', 'User')
[Environment]::GetEnvironmentVariable('JAVA_HOME', 'Machine')
```

Các lệnh trên **chỉ đọc**.

### Vì sao có thể thấy ba giá trị khác?

- User variable có thể override hoặc khác Machine variable theo cơ chế environment của Windows.
- Process đã được khởi chạy **trước thay đổi** còn giữ giá trị cũ.
- IDE/terminal launcher có thể chỉnh environment riêng.
- Build runner có thể inject biến khác với giá trị lưu ở User/Machine.

Đừng ghi đè cả Windows PATH chỉ để hai dòng output “trông giống nhau”.

## 24. Không dùng `setx PATH "%PATH%;..."` như một công thức chung

Trên Windows, `setx` dùng để lưu environment persistent. Nhưng tài liệu Microsoft cảnh báo các rủi ro quan trọng:

- Gán bằng `setx` có **giới hạn 1.024 ký tự** trong những tình huống được tài liệu nêu; giá trị dài có thể bị cắt.
- `setx` có thể **mở rộng** tham chiếu như `%JAVA_HOME%` thay vì lưu dạng tham chiếu.
- `%PATH%` trong CMD có thể đã tổng hợp từ nhiều scope và thay đổi process-local.
- Cửa sổ đang mở không tự cập nhật đầy đủ giá trị persistent mới.
- Ghi toàn bộ `%PATH%` thành **User PATH** có thể làm trùng entries của Machine PATH.

Vì vậy, **không chạy**:

```cmd
rem Phản ví dụ nguy hiểm cho PATH:
rem setx PATH "%PATH%;C:\Program Files\ExampleJDK\jdk-21\bin"
```

để giải quyết một dự án cần JDK khác.

### Phương án ưu tiên

Chọn JDK ở **Process scope** hoặc cấu hình riêng của project/build tool. Khi thật sự cần thay User/Machine, phải **backup raw value, scope, Registry type**, kiểm tra độ dài và cách rollback trước.

## 25. Khi `JAVA_HOME` và PATH mâu thuẫn

Giả sử:

```text
JAVA_HOME=/opt/jdks/jdk-17

PATH=/opt/jdks/jdk-21/bin:/usr/bin:/bin
```

Khi đó:

```sh
java -version
```

có thể dùng JDK 21, còn:

```sh
"$JAVA_HOME/bin/java" -version
```

dùng JDK 17.

Một build tool đọc `JAVA_HOME` có thể chạy Java 17, trong khi script gọi `java` bằng tên ngắn có thể chạy Java 21. Cả hai command đều có thể **thành công**, nhưng các bước của pipeline không nhất quán.

### Cách xử lý

1. Xác định **hợp đồng JDK của dự án**.
2. Xem cách từng công cụ chọn Java.
3. Ghi nhận executable được PATH chọn.
4. Kiểm tra đường dẫn `$JAVA_HOME/bin/java`.
5. Chọn cách dùng **một JDK cụ thể cho tác vụ cần nó**.
6. Kiểm thử kết quả compile và runtime trong process thực hiện công việc.

Không bắt mọi tool phải dùng cùng JDK nếu dự án **cố ý** có toolchain compile/test riêng. Điều cần đạt là **đúng theo thiết kế, tái lập được và được kiểm chứng**.

## 26. `java` và `javac` lệch phiên bản

Một tình huống:

```text
java -version   → Java 21
javac -version  → javac 17
```

Những nguyên nhân có thể gồm:

- PATH có executable/shim của hai bản cài khác nhau.
- Alternatives cho `java` và `javac` được cấu hình độc lập.
- `java` được alias/function override.
- Một toolchain manager điều khiển launcher mà không điều khiển compiler.
- Chỉ cài runtime hoặc package không đầy đủ.
- Shell/process cache hoặc environment cũ.

### Không kết luận `JAVA_HOME` sai ngay

Cần kiểm tra:

```sh
command -v java
command -v javac
java -version
javac -version
```

Trên Windows dùng `Get-Command -All` hoặc `where.exe`. Sau đó so với executables dưới `JAVA_HOME`. **Chỉ sửa cơ chế gây lệch**, không xóa các bản JDK còn dùng cho dự án khác.

## 27. `java.home` trong JVM không đồng nhất máy móc với `JAVA_HOME`

Một runtime Java có system property:

```text
java.home
```

Trên một số launcher hiện đại, có thể quan sát bằng:

```sh
java -XshowSettings:properties -version
```

và tìm dòng `java.home`. Output có thể nằm ở **stderr** và chứa nhiều thông tin môi trường.

### Tại sao hai khái niệm khác nhau?

- `JAVA_HOME`: biến môi trường do shell/tool cấu hình, có thể rỗng hoặc stale.
- `java.home`: property của **JVM thực sự đang chạy**, theo cấu trúc runtime/phiên bản.
- Với JDK 8, runtime layout có thể làm `java.home` trỏ tới một thư mục `jre` bên trong JDK.
- Với Java 9+, layout và bản phân phối thay đổi.

Không lấy `java.home` rồi luôn coi nó bằng **JDK root chứa `javac`**, đặc biệt khi hỗ trợ nhiều major versions.

## 28. Thứ tự ưu tiên: PATH là một phần, không phải toàn bộ

Command lookup có thể bị chi phối bởi:

- Alias/function của shell.
- Executable path tuyệt đối được chỉ định.
- PATH theo thứ tự.
- Symlink/alternatives.
- Version manager shim.
- `PATHEXT` và các quy tắc Windows.
- Môi trường của process cha.
- Thiết lập trong IDE/build tool.

### Câu hỏi an toàn

Khi một build lỗi, **đừng chỉ hỏi “PATH có chứa JDK không?”**. Hãy hỏi:

> “Process thực sự gọi executable nào, và tool có tự chọn JDK khác sau bước khởi chạy không?”

Ví dụ Gradle launcher có thể khởi động bằng một Java rồi dùng **Java toolchain khác** để compile. PATH không phải lời giải cho mọi tầng.

## 29. Trình quản lý phiên bản JDK là gì?

Công cụ quản lý phiên bản giúp chọn JDK theo user/project/session mà không phải chỉnh PATH toàn máy bằng tay.

Những ví dụ phổ biến:

| Công cụ | Môi trường điển hình | Ý tưởng chung |
| --- | --- | --- |
| SDKMAN! | Linux/macOS và một số môi trường Unix-like | Quản lý nhiều SDK/JDK, có lệnh chọn phiên bản cho shell. |
| jenv | Unix-like và môi trường hỗ trợ | Dùng shims/setting để chọn Java theo global/local/shell. |
| asdf | Unix-like với plugin Java phù hợp | Chọn phiên bản qua file cấu hình và shims. |
| mise | Đa công cụ, tùy OS/phiên bản | Quản lý tool versions và environment theo project. |
| Công cụ doanh nghiệp/IDE | Tùy platform | Khóa JDK theo policy hoặc project setting. |

**Không có công cụ nào mặc định được cài trên mọi máy.** Không dùng tên công cụ trong bảng như bảo đảm phiên bản, command syntax hay behavior hiện tại: đọc tài liệu của đúng tool/version trước khi áp dụng.

## 30. Shim là gì và tại sao `which java` có thể không đủ?

Một manager có thể đặt directory shims ở đầu PATH:

```text
~/.jenv/shims
~/.asdf/shims
~/.local/share/mise/shims
```

Đường dẫn chỉ minh họa, khác theo tool/install.

Khi gõ:

```sh
command -v java
```

bạn có thể thấy **shim**. Shim sau đó quyết định JDK theo global/local/shell setting.

### Hệ quả

- PATH đầu tiên trỏ tới shim **không có nghĩa lỗi**.
- `JAVA_HOME` có thể được manager đồng bộ hoặc không, tùy tool/integration.
- Một file `.java-version`, `.tool-versions` hoặc project configuration có thể ảnh hưởng JDK được chọn.
- Chạy một lệnh trong directory khác có thể chọn JDK khác.
- CI không cài cùng manager/plugin có thể không hiểu file version.

**Chẩn đoán phải kiểm tra cả shim và cơ chế chọn phiên bản sau shim.**

## 31. Tại sao chỉnh PATH thủ công có thể phá version manager?

Nếu bạn prepend thủ công:

```sh
PATH="/opt/jdks/jdk-21/bin:$PATH"
export PATH
```

thư mục `jdk-21/bin` có thể đứng **trước shims** của version manager. Khi đó `java` dùng JDK 21 bất chấp project muốn JDK 17.

Ngược lại, nếu manager cài shims lên trước, bạn có thể đã đặt JAVA_HOME nhưng command `java` vẫn đi qua shim và chọn JDK khác.

### Nguyên tắc

- Nếu nhóm đã chuẩn hóa version manager, **dùng giao diện chính thức của manager** thay vì tự chèn JDK khác vào PATH.
- Nếu script chạy độc lập, có thể gọi trực tiếp `"$JAVA_HOME/bin/java"`/`javac` để giảm phụ thuộc lookup.
- Đừng viết profile vừa kích hoạt manager vừa prepend JDK hard-coded mà không kiểm tra thứ tự.
- Dùng project metadata hoặc CI config để chỉ rõ yêu cầu Java.

Không gỡ manager chỉ vì thấy shim trong PATH; cần xem nó đang phục vụ dự án nào.

## 32. Môi trường riêng cho một lệnh trên POSIX shell

Nếu có một JDK đáng tin tại `$jdk`, có thể gọi **trong process con**:

```sh
jdk='/opt/jdks/jdk-17'

if [ ! -x "$jdk/bin/java" ] ||
   [ ! -x "$jdk/bin/javac" ]; then
    printf 'Selected JDK is not usable: %s\n' "$jdk" >&2
    exit 2
fi

env JAVA_HOME="$jdk" PATH="$jdk/bin:$PATH" \
    sh -c '
        printf "JAVA_HOME=%s\n" "$JAVA_HOME"
        command -v java
        command -v javac
        java -version
        javac -version
    '
```

Đây là **mẫu script**, cần thay path bằng JDK có thật. Không ghi `JAVA_HOME` hoặc PATH vào profile hay cấu hình hệ thống.

### Lợi ích

- Shell cha giữ environment cũ.
- Child nhận `JAVA_HOME` và PATH mới theo **cùng một JDK**.
- Có thể chạy nhiều dự án bằng nhiều shell con khác nhau.
- Không cần quyền root hay thay symlink global.
- Dễ sao chép vào CI/container khi đường dẫn JDK được quản lý rõ.

**Lưu ý bảo mật:** PATH đã được nối với PATH cũ; nếu PATH cũ chứa directory không tin cậy, hãy kiểm tra môi trường đầu vào. PATH mới không thay thế việc xác minh executable đích.

## 33. `env VAR=value command` khác source profile

Trong POSIX shell:

```sh
env JAVA_HOME="$jdk" PATH="$jdk/bin:$PATH" \
    "$jdk/bin/java" -version
```

`env` chạy một process với các biến environment đã đặt cho **lệnh đó**. Nó không tự thay environment của shell cha.

Trong khi:

```sh
JAVA_HOME="$jdk"
PATH="$jdk/bin:$PATH"
export JAVA_HOME PATH
```

đổi biến **trong shell hiện tại** và ảnh hưởng các child processes tiếp theo.

### Khi nào chọn cách nào?

| Nhu cầu | Cách phù hợp |
| --- | --- |
| Thử JDK một lần | `env JAVA_HOME=... PATH=... command`. |
| Chạy nhiều lệnh chung một JDK nhưng cô lập | Shell con `sh -c` hoặc subshell riêng. |
| Làm việc tương tác một thời gian | Chuyển version trong session bằng manager/đặt biến có kiểm soát. |
| Giữ lựa chọn qua nhiều terminal mới | Cấu hình user/project được quản lý; backup trước thay đổi persistent. |
| Build đa dự án | Chọn per-project JDK/toolchain, không đổi default toàn máy khi không cần. |

Chọn phạm vi **nhỏ nhất đáp ứng yêu cầu**.

## 34. Một script POSIX chỉ chạy khi đúng JDK đã chọn

Đây là **mẫu tham khảo** cho một script nhận JDK home bằng tham số:

```sh
#!/bin/sh
set -eu

if [ "$#" -ne 1 ]; then
    printf 'Usage: %s JDK_HOME\n' "$0" >&2
    exit 2
fi

jdk=$1

if [ ! -x "$jdk/bin/java" ] ||
   [ ! -x "$jdk/bin/javac" ]; then
    printf 'Not a usable JDK home: %s\n' "$jdk" >&2
    exit 3
fi

JAVA_HOME=$jdk
PATH=$JAVA_HOME/bin${PATH:+:$PATH}
export JAVA_HOME PATH

printf 'Selected JAVA_HOME=%s\n' "$JAVA_HOME"
if "$JAVA_HOME/bin/java" -version; then
    java_rc=0
else
    java_rc=$?
fi

if "$JAVA_HOME/bin/javac" -version; then
    javac_rc=0
else
    javac_rc=$?
fi

if [ "$java_rc" -ne 0 ] || [ "$javac_rc" -ne 0 ]; then
    printf 'Selected JDK failed version checks\n' >&2
    exit 4
fi

printf 'Selected JDK is usable for this process\n'
```

### Hợp đồng và giới hạn

- Script đòi **một** JDK home có executable launcher/compiler.
- Không chứng minh cùng một major version đáp ứng hợp đồng **của dự án**; cần validate major/vendor/architecture theo yêu cầu thực tế.
- `java -version` và `javac -version` có thể in ra stderr.
- Tên đường dẫn có khoảng trắng được quote.
- Không sửa PATH của shell cha khi script được **thực thi** thay vì `source`.
- Không có tác dụng quản lý version cho IDE hoặc daemon đã chạy.
- Các lời gọi trong nhánh `if` cho phép giữ và kiểm tra mã thoát tường minh ngay cả khi bật `set -e`; không đặt lệnh cần bắt lỗi ngay trước `$?` ở vị trí mà `set -e` có thể kết thúc script trước.

**Đừng source script có `exit` vào terminal tương tác.** Hãy chạy nó như một process riêng với một tham số JDK home đáng tin.

## 35. Vì sao nạp `~/.bashrc` nhiều lần có thể làm PATH dài dần?

Một cấu hình đơn giản:

```bash
export JAVA_HOME="$HOME/jdks/jdk-21"
export PATH="$JAVA_HOME/bin:$PATH"
```

khi được source nhiều lần có thể tạo:

```text
/home/me/jdks/jdk-21/bin:/home/me/jdks/jdk-21/bin:...
```

Các entry trùng có thể không làm sai ngay phiên bản được tìm, nhưng:

- PATH dài không cần thiết.
- Thứ tự ưu tiên có thể rối khi đổi JDK.
- Khó debug manager shim.
- Phát sinh lỗi khi automation nạp nhiều profile.
- Dễ ghi đè `PATH` persistent bằng dữ liệu đã trùng.

### Cách tư duy tốt hơn

Cấu hình startup cần **idempotent**: nạp nhiều lần không nhân bản entry hoặc thay đổi thứ tự ngoài dự kiến. Nhưng với project-local Java, thường còn tốt hơn nếu **không chỉnh profile lâu dài** mà dùng manager hoặc command-scoped environment.

## 36. Helper Bash tránh thêm một entry PATH trùng

Với Bash, có thể kiểm tra theo từng phần tử bằng một array, thay vì so substring:

```bash
path_has_entry() {
    local needle=$1
    local entry
    local -a parts=()

    IFS=: read -r -a parts <<< "${PATH-}"

    for entry in "${parts[@]}"; do
        [[ "$entry" == "$needle" ]] && return 0
    done

    return 1
}

path_prepend_once() {
    local dir=$1

    [[ -n "$dir" && -d "$dir" ]] || return 2

    if ! path_has_entry "$dir"; then
        PATH=$dir${PATH:+:$PATH}
        export PATH
    fi
}
```

Ví dụ với JDK đã được kiểm tra:

```bash
export JAVA_HOME="$HOME/jdks/jdk-21"
path_prepend_once "$JAVA_HOME/bin"
```

### Giới hạn quan trọng

- Đây là Bash helper, **không phải POSIX `sh` portable** (`[[...]]`, arrays, here-string).
- Nó so **chuỗi entry** chính xác; `jdk/bin` và `jdk/bin/` hoặc hai symlink tới cùng directory vẫn khác nhau.
- Nó không xóa entry JDK cũ đang có sẵn trên PATH.
- Nó không xác minh thư mục chứa `java`/`javac` có đúng version.
- Path rỗng (`::`) có ý nghĩa đặc biệt/nguy cơ trên nhiều hệ; helper không phải công cụ chuẩn hóa tất cả PATH.
- Nếu JDK home bị đổi, việc prepend một directory mới vẫn có thể để lại JDK trước đó ở phía sau.

Muốn **chuyển phiên bản nhiều lần** trong cùng session, một version manager hoặc cơ chế khôi phục PATH gốc rồi dựng lại PATH thường dễ kiểm soát hơn nối nối liên tục.

## 37. Bẫy so khớp PATH bằng substring

Giả sử PATH gồm:

```text
/opt/jdk-210/bin:/usr/bin
```

Bạn muốn biết có chứa:

```text
/opt/jdk-21/bin
```

Một kiểm tra substring thuần có thể trả kết quả sai, vì một chuỗi là tiền tố của chuỗi kia.

### Cần so theo phần tử

Trên Unix-like, separator thường là `:`; trên Windows là `;`. Việc tách PATH thành **danh sách phần tử rồi so sánh đầy đủ** giúp tránh nhầm substring.

Một số mẫu `case ":$PATH:" in *":$candidate:"* )` còn liên quan **glob pattern metacharacters** nếu candidate chứa ký tự đặc biệt. Vì vậy, trong công cụ quan trọng hãy dùng routine kiểm tra literal và các đầu vào có giới hạn, thay vì ghép path không tin cậy vào một pattern shell.

## 38. Không để entry rỗng hoặc `.` không tin cậy trong PATH

Trên nhiều môi trường Unix-like, một phần tử PATH rỗng (ví dụ `::` hoặc `:` ở đầu/cuối) có thể mang nghĩa tìm trong **current directory**; một entry `.` cũng tìm thư mục hiện tại.

Trong một thư mục mà người khác có thể ghi executable:

```text
PATH=.:/usr/bin:/bin
```

có thể làm shell chọn file không tin cậy khi người dùng chạy tên command quen thuộc.

### Kết hợp với JDK

Khi sửa PATH để tìm Java, tránh đưa:

- Directory build output mà người dùng khác có thể ghi lên đầu.
- Folder tạm hoặc download chưa xác minh.
- Một path rỗng do biến `JAVA_HOME` rỗng.
- Directory chứa shims không rõ nguồn.
- `.` vào PATH nếu không có chính sách kiểm soát.

**PATH là cơ chế command lookup và cũng là bề mặt bảo mật**, không chỉ là chuỗi cấu hình.

## 39. Biến môi trường của process con không quay về shell cha

Một script:

```sh
sh -c '
    JAVA_HOME=/opt/jdks/jdk-17
    export JAVA_HOME
    printf "%s\n" "$JAVA_HOME"
'
```

có thể in JDK 17 trong child. Nhưng terminal cha vẫn giữ giá trị cũ sau khi child kết thúc.

Điều tương tự xảy ra khi:

- Python/Node.js spawn process với environment riêng.
- Task Scheduler chạy job.
- CI runner tạo process cho từng step.
- IDE khởi chạy compiler/Gradle daemon với environment riêng.
- Container được tạo từ image và environment config.

**Không suy “tôi export trong script A, nên script B chạy sau ở process khác sẽ tự có biến”.** Phải xác định quan hệ cha–con và nơi biến được truyền đi.

## 40. Bash login, interactive và non-interactive startup

Một số người đặt JAVA_HOME trong `~/.bashrc` rồi ngạc nhiên khi script CI chạy:

```sh
sh -c 'echo "$JAVA_HOME"'
```

mà không thấy giá trị. Nguyên nhân có thể là:

- Shell `sh` không phải Bash.
- Non-interactive shell không nạp file startup tương tác.
- Login và non-login shell đọc **những file khác nhau**.
- CI đặt `HOME` khác hoặc bỏ qua profile.
- Script chạy dưới user/service account khác.
- Container chỉ nhận biến từ image/run configuration.

### Không hard-code một công thức cho mọi shell

Bash, Zsh, Fish, PowerShell, CMD, Git Bash và các CI runners có startup rules khác nhau. **Môi trường của automation nên được khai báo rõ ở nơi job được khởi chạy**, thay vì trông chờ một profile cá nhân đã được nạp.

Nếu cần Java 17 trong CI, cấu hình toolchain/setup-java và xác minh process environment của **chính job** thường bền vững hơn việc source `~/.bashrc`.

## 41. Windows: thử chuyển JDK chỉ trong PowerShell process

Ví dụ **không sửa Registry**, dành cho Windows PowerShell hoặc PowerShell 7 trên Windows:

```powershell
$selectedJdk = 'C:\Program Files\ExampleJDK\jdk-21'

$javaExe  = Join-Path $selectedJdk 'bin\java.exe'
$javacExe = Join-Path $selectedJdk 'bin\javac.exe'

if (
    -not (Test-Path -LiteralPath $javaExe -PathType Leaf) -or
    -not (Test-Path -LiteralPath $javacExe -PathType Leaf)
) {
    throw 'Selected path is not an installed JDK'
}

$oldHome = [Environment]::GetEnvironmentVariable('JAVA_HOME', 'Process')
$oldPath = [Environment]::GetEnvironmentVariable('Path', 'Process')

try {
    [Environment]::SetEnvironmentVariable(
        'JAVA_HOME', $selectedJdk, 'Process'
    )

    $newPath = (Join-Path $selectedJdk 'bin') +
        [IO.Path]::PathSeparator + $oldPath

    [Environment]::SetEnvironmentVariable(
        'Path', $newPath, 'Process'
    )

    & $javaExe '-version'
    $javaRc = $LASTEXITCODE

    & $javacExe '-version'
    $javacRc = $LASTEXITCODE

    if ($javaRc -ne 0 -or $javacRc -ne 0) {
        throw "JDK failed: java=$javaRc javac=$javacRc"
    }
}
finally {
    [Environment]::SetEnvironmentVariable(
        'JAVA_HOME', $oldHome, 'Process'
    )

    [Environment]::SetEnvironmentVariable(
        'Path', $oldPath, 'Process'
    )
}
```

### Ý nghĩa

- Biến được đổi trong **PowerShell process hiện tại**; chỉ các child được tạo trong khoảng đó kế thừa giá trị phù hợp.
- Khôi phục trong `finally` khi thực thi kết thúc qua đường thông thường hoặc exception được xử lý.
- Không sửa User/Machine persistent environment.
- Không cần quyền administrator.
- `JAVA_HOME` và PATH cùng trỏ tới JDK được chọn trong vùng kiểm tra.
- Lời gọi Java theo **đường dẫn tường minh**, giảm khả năng chọn shim khác.

Nếu process bị kill đột ngột, `finally` có thể không chạy; đó vẫn là process-local thay đổi, không phải Registry. Các child process/daemon được tạo trong thời gian thử có thể **tiếp tục sống với environment đã kế thừa**.

## 42. CMD: chọn JDK trong một child session

Trên Windows CMD, sử dụng một child CMD để không làm bẩn terminal cha:

```cmd
cmd.exe /d /c "set JAVA_HOME=C:\ExampleJDK\jdk-21 & set PATH=C:\ExampleJDK\jdk-21\bin;%PATH% & java -version"
```

Đây chỉ là **ví dụ cấu trúc**, đường dẫn JDK không mặc định tồn tại. Với `cmd /c`, `%PATH%` có thể được **CMD cha mở rộng trước** khi con nhận command text; đường dẫn có dấu cách/`&`/`%`/`!` cần xử lý rất cẩn thận. Vì thế, **đừng lấy dòng ghép chuỗi trên làm API an toàn cho dữ liệu động**.

### Phương án đáng tin hơn

- Viết một batch được review, nhận JDK path theo nguồn cấu hình tin cậy và dùng `setlocal`.
- Dùng PowerShell API đặt environment trong Process scope.
- Dùng công cụ CI có hỗ trợ chọn JDK.
- Nếu gọi từ một chương trình, dùng API spawn với **environment map** thay vì ghép string cho `cmd /c`.

Cách tốt nhất là **không đưa đường dẫn tùy ý qua nhiều lớp CMD parser**.

## 43. Một batch minh họa chọn Java có kiểm soát

Nếu cần một batch script **do dự án sở hữu** và sử dụng một JDK path **tin cậy, được cấu hình rõ**:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

rem Đây là path cấu hình tĩnh chỉ để minh họa.
set "JAVA_HOME=C:\ExampleJDK\jdk-21"

if not exist "%JAVA_HOME%\bin\java.exe" (
    echo java.exe not found in selected JDK. 1>&2
    exit /b 2
)

if not exist "%JAVA_HOME%\bin\javac.exe" (
    echo javac.exe not found in selected JDK. 1>&2
    exit /b 3
)

set "PATH=%JAVA_HOME%\bin;%PATH%"

"%JAVA_HOME%\bin\java.exe" -version
set "java_rc=%ERRORLEVEL%"

"%JAVA_HOME%\bin\javac.exe" -version
set "javac_rc=%ERRORLEVEL%"

if not "%java_rc%"=="0" exit /b %java_rc%
if not "%javac_rc%"=="0" exit /b %javac_rc%

echo JDK check passed.
endlocal & exit /b 0
```

### Cẩn trọng với CMD parser

Một path chứa ký tự đặc biệt như `%`, `!`, `&`, `"`, `(`, `)` có thể cần cơ chế xử lý riêng; **dấu quote không tự bảo đảm dữ liệu không tin cậy an toàn** qua CMD parse và percent expansion. Không ghép user input vào `set`, `call`, `cmd /c` theo thử-sai.

Batch được thực thi dưới dạng process riêng, hoặc qua `call` trong batch khác, có thể có hệ quả về environment và control flow khác nhau. `setlocal` dùng để giới hạn thay đổi trong phạm vi batch khi `endlocal` chạy đúng.

## 44. PowerShell `Start-Process` và môi trường của child

Nếu dùng:

```powershell
Start-Process -FilePath $javaExe -ArgumentList '-version' -Wait
```

hãy nhớ:

- `Start-Process` có semantics riêng cho `-ArgumentList`; **mảng string có thể bị nối lại** và mất ranh giới đối số có dấu cách.
- Để lấy status, thường dùng `-Wait -PassThru` rồi đọc `.ExitCode`.
- Nó không đồng nghĩa luôn chạy Java được PATH chọn, vì `-FilePath` đã chỉ định executable.
- Các phiên bản PowerShell hiện đại có thêm lựa chọn về environment khi tạo process; không giả định các parameter tương tự tồn tại trong Windows PowerShell 5.1.
- Process mới có thể còn chạy sau khi shell cha đổi environment trở lại, tùy cách quản lý vòng đời.

Nếu chỉ cần một lệnh đồng bộ, `& $javaExe -version` và `$LASTEXITCODE` thường đơn giản hơn.

## 45. Maven: `JAVA_HOME` có ảnh hưởng nhưng không phải mọi JDK compile

Maven thường có launcher như `mvn` hoặc wrapper `mvnw`/`mvnw.cmd`. Nhiều cách khởi chạy Maven xem `JAVA_HOME` để xác định Java chạy Maven.

Kiểm tra Maven **nếu đã cài**:

```sh
mvn -version
```

hoặc theo shell:

```powershell
mvn -version
```

Output thường có thông tin Maven version, Java version và Java home, nhưng format thay đổi theo Maven và runtime.

### Ba tầng cần phân biệt

1. **Java chạy chính Maven**.
2. **JDK dùng compiler plugin**.
3. **JDK dùng qua Maven Toolchains hoặc plugin cấu hình riêng**.

Một dự án có thể chạy Maven bằng JDK A nhưng compile bằng JDK B **có chủ đích**. Vì vậy `mvn -version` là bước quan sát tốt, nhưng không đủ chứng minh Java compiler thực tế của mọi module.

## 46. Maven Toolchains: chọn JDK cho một số tác vụ riêng

Maven Toolchains cho phép cấu hình JDK theo yêu cầu build và lựa chọn toolchain tương ứng. Tùy plugin hỗ trợ, compiler hoặc test có thể dùng JDK khác với Java đang chạy Maven.

### Tình huống ví dụ

```text
Maven launcher JVM: JDK 21
Compiler toolchain: JDK 17
Target application runtime: Java 17
```

Đây có thể là thiết kế hợp lệ, miễn compiler flags và compatibility được cấu hình đúng.

### Cần kiểm tra

- Toolchains configuration có tồn tại và được CI cung cấp không.
- Plugin đang dùng có hỗ trợ toolchain không.
- Build logs cho thấy compiler executable/JDK nào.
- Source/target/release level có phù hợp với Java runtime mục tiêu không.
- Machine khác có cài toolchain tương ứng không.

Đừng đổi global JAVA_HOME chỉ để bắt Maven compiler dùng bản khác, nếu dự án **đã có cơ chế toolchain riêng**.

## 47. Gradle: launcher JVM, daemon JVM và toolchain có thể khác

Gradle có thêm cơ chế daemon và Java Toolchains. Một cấu hình có thể chọn JDK cho:

- JVM khởi chạy Gradle client/launcher.
- JVM chạy Gradle daemon.
- Toolchain dùng Java compilation.
- Toolchain dùng test hoặc JavaExec task, tùy cấu hình.
- IDE Gradle JVM setting khi IDE khởi chạy Gradle.

### Vì sao `java -version` có thể không trùng với compile?

Gradle có thể chọn compiler bằng **Java Toolchains**, dựa trên yêu cầu version/vendor/implementation và khả năng tìm JDK. Vì vậy terminal đang dùng Java 21 không tự chứng minh compile đang dùng 21.

### Gợi ý quan sát

Khi đã được phép chạy build tooling:

```sh
./gradlew --version
```

hoặc trên Windows:

```powershell
.\gradlew.bat --version
```

Một số wrapper có thể tải Gradle distribution nếu chưa có; **đó không phải hành động hoàn toàn chỉ đọc** đối với hệ thống. Chỉ chạy khi project và policy cho phép.

Output version là điểm bắt đầu; để xác định **compiler toolchain thật**, cần kiểm tra cấu hình/log đúng task.

## 48. Gradle `org.gradle.java.home` và Java Toolchains khác nhau

Một dự án có thể cấu hình:

```properties
org.gradle.java.home=/path/to/selected/jdk
```

trong những ngữ cảnh hỗ trợ. Ý nghĩa của setting này liên quan **JVM sử dụng bởi Gradle** theo phiên bản/cơ chế của Gradle, chứ không đồng nghĩa toàn bộ Java toolchains được đặt bằng cùng một JDK.

Ngược lại, Java toolchain configuration có thể khai báo:

```kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}
```

để yêu cầu compiler/toolchain theo major version cho project Java.

### Không nhầm các lớp

- `JAVA_HOME`: environment convention.
- `PATH`: executable lookup của shell.
- `org.gradle.java.home`: cấu hình liên quan JVM dùng chạy Gradle.
- Gradle Java Toolchains: chọn JDK cho những tác vụ được hỗ trợ.
- IDE Gradle JVM: có thể điều khiển Gradle invocation trong IDE.
- Java runtime ứng dụng: có thể là môi trường deploy hoàn toàn khác.

**Không phải setting nào cũng là override của setting kia trong mọi phiên bản.** Phải xem log/version và plugin có thực sự sử dụng toolchain không.

## 49. IDE thường có nhiều lựa chọn Java khác nhau

Một IDE có thể cấu hình riêng:

- **Project SDK**.
- **Module SDK**.
- **Gradle JVM** hoặc Maven runner JRE/JDK.
- **JDK dùng compiler**.
- **JRE/JDK của cấu hình Run/Debug**.
- **Runtime chạy chính IDE**.

Do đó, việc IntelliJ IDEA, Eclipse hoặc VS Code có thể mở và chạy dự án **không chứng minh** terminal/CI có cùng JDK.

### Đường điều tra

1. Xem Project SDK/Language level.
2. Xem build tool JVM setting.
3. Xem module/toolchain/compiler settings.
4. Xem Run/Debug configuration runtime.
5. So sánh version/paths ở log build.
6. Kiểm tra `JAVA_HOME` và PATH của **process IDE** nếu tool có chức năng chẩn đoán.

Không tùy tiện sửa `JAVA_HOME` của toàn tài khoản để bù cho một project setting bị thiếu.

## 50. Java source level, target level và JDK version là các khái niệm khác

Một dự án có thể dùng JDK 21 để biên dịch mã **tương thích với Java 17**, nếu compiler được cấu hình đúng.

Trong `javac` hiện đại có option:

```sh
javac --release 17 Example.java
```

nếu compiler hỗ trợ version đích được yêu cầu. `--release` là cơ chế phù hợp khi cần giới hạn API/bytecode tương thích theo major release được compiler hỗ trợ.

### Phân biệt

- **JDK thực thi `javac`**: compiler binary/version đang chạy.
- **Source language level**: tính năng cú pháp Java cho phép.
- **Target class-file version**: bytecode output tương thích với runtime nào.
- **Available APIs**: APIs theo nền tảng runtime mục tiêu.
- **Runtime triển khai ứng dụng**: JVM thực chạy class files.

Một lỗi *unsupported class file major version* không nhất thiết chữa bằng cách chỉnh PATH; có thể vì compiler target cao hơn runtime deploy hoặc một tool/plugin đang chạy bản Java không tương thích.

## 51. Java version “đúng” phụ thuộc hợp đồng dự án

Không có một major version Java duy nhất là “đúng” cho mọi workload.

Hợp đồng nên nêu:

- **JDK major version** cần dùng.
- Vendor/distribution yêu cầu hoặc được phép.
- Architecture/OS cần hỗ trợ.
- Runtime tối thiểu cho ứng dụng.
- Toolchains dùng compiler/test/packaging.
- Phiên bản Maven/Gradle và plugins liên quan.
- Cách provision JDK trong CI/container.
- Chính sách update/security patches.
- Các lệnh kiểm tra môi trường và exit status.

### Vì sao nên dùng phiên bản cụ thể hơn một nhãn mơ hồ?

Hai bản JDK có cùng major version nhưng khác update patch/vendor có thể khác default options, trust store, crypto providers, TLS policy hoặc bug fixes. Với hệ cần tái lập nghiêm ngặt, cần **pin version/distribution** theo quy trình bảo trì phù hợp, không chỉ `JAVA_HOME` trỏ tới thư mục có tên `latest`.

## 52. CI: môi trường phải được thiết lập ở nơi job thực thi

Một workflow chạy trong CI có thể có shell khác với máy phát triển. Ví dụ:

```text
Developer Bash login shell
  → JAVA_HOME từ version manager
  → PATH từ profile cá nhân

CI runner
  → shell non-interactive
  → PATH do runner/image thiết lập
  → JAVA_HOME do setup step hoặc container image
```

### Phương án bền vững

- Dùng tác vụ setup JDK chính thức của CI hoặc image JDK đã được quản lý.
- Cố định major/patch/vendor theo yêu cầu của dự án.
- Xuất biến ở đúng **scope/lifetime** của job và step tiếp theo.
- Ghi metadata không nhạy cảm: Java version, javac version, executable path.
- Kiểm tra wrapper/build tool version và toolchain.
- Không dựa vào file `~/.bashrc` của developer.
- Không chỉnh Java mặc định của runner chia sẻ nếu job có thể dùng môi trường riêng.

Không có nghĩa một CI plugin cụ thể luôn được cài; hãy chọn cơ chế supported bởi runner thực tế.

## 53. Container: JDK trong image khác JDK của host

Giả sử host có:

```text
JAVA_HOME=/opt/jdks/jdk-21
```

nhưng container image có:

```text
JAVA_HOME=/opt/java/openjdk
```

Khi chạy build **trong container**, process thấy environment và filesystem của container; nó không tự sử dụng JDK host chỉ vì host đang có biến đó.

### Kiểm tra đúng chỗ

Trong process/container thực thi:

```sh
printf 'JAVA_HOME=%s\n' "${JAVA_HOME-<unset>}"
command -v java
java -version
command -v javac
javac -version
```

Tránh kiểm tra chỉ trong host terminal rồi suy cho container.

### Cẩn trọng với bind mounts

Mount một JDK thư mục từ host vào container có thể lỗi do kiến trúc/OS, quyền, dynamic libraries hoặc file paths. Cách phổ biến hơn là dùng **base image chứa JDK phù hợp** hoặc cơ chế provision được project hỗ trợ.

## 54. Service và daemon có environment riêng

Một service systemd, Windows Service, Java app server hoặc Gradle daemon có thể được khởi chạy **trước** khi bạn đổi JAVA_HOME/PATH trong terminal.

Process đã chạy thường giữ environment **tại thời điểm tạo**, không tự đồng bộ mỗi thay đổi ở shell khác.

### Tình huống

- Mở terminal mới thấy Java 21.
- Một service vẫn dùng Java 17 vì executable path/config của nó không đổi.
- Gradle daemon đã chạy có thể còn dùng JVM từ lần khởi động trước hoặc theo quy tắc Gradle về daemon compatibility.
- Restart IDE không nhất thiết restart một server/container độc lập.

**Không restart production service chỉ để thử bài học.** Trong vận hành thật, xem cấu hình start command của service, policy quản lý lifecycle và thủ tục change/rollback.

## 55. Chẩn đoán `java` và `javac` trên Windows theo từng bước

Trong PowerShell, các lệnh chỉ đọc sau giúp tạo bản tóm tắt:

```powershell
Write-Output "PowerShell=$($PSVersionTable.PSVersion)"
Write-Output "JAVA_HOME=$env:JAVA_HOME"

Get-Command -All java -ErrorAction SilentlyContinue
Get-Command -All javac -ErrorAction SilentlyContinue

if (Get-Command java -CommandType Application -ErrorAction SilentlyContinue) {
    & java '-version'
    $javaRc = $LASTEXITCODE
    Write-Output "java_rc=$javaRc"
}

if (Get-Command javac -CommandType Application -ErrorAction SilentlyContinue) {
    & javac '-version'
    $javacRc = $LASTEXITCODE
    Write-Output "javac_rc=$javacRc"
}

if ($env:JAVA_HOME) {
    $candidate = Join-Path $env:JAVA_HOME 'bin\javac.exe'
    Write-Output "JAVA_HOME javac exists=$(
        Test-Path -LiteralPath $candidate -PathType Leaf
    )"
}
```

### Một lưu ý khi chạy

`Get-Command` chỉ cho biết command được tìm trong môi trường PowerShell hiện tại; trước khi thực thi lệnh ở môi trường không tin cậy, cần xác minh source. Đoạn code chỉ hữu ích nếu tên `java` và `javac` trỏ tới công cụ bạn tin cậy.

Nếu `JAVA_HOME` có đường dẫn nội bộ không nên đưa vào log công khai, **không in nguyên giá trị**; ghi kết quả kiểm tra dạng Boolean hoặc metadata đã redacted.

## 56. Chẩn đoán trên POSIX shell theo từng bước

Đoạn shell **chỉ đọc** sau tránh làm thay đổi môi trường:

```sh
#!/bin/sh

printf 'JAVA_HOME=%s\n' "${JAVA_HOME-<unset>}"

printf 'java resolved as: '
command -v java || printf '<not found>\n'

printf 'javac resolved as: '
command -v javac || printf '<not found>\n'

if command -v java >/dev/null 2>&1; then
    java -version
    java_rc=$?
    printf 'java_rc=%s\n' "$java_rc"
fi

if command -v javac >/dev/null 2>&1; then
    javac -version
    javac_rc=$?
    printf 'javac_rc=%s\n' "$javac_rc"
fi

if [ -n "${JAVA_HOME-}" ]; then
    [ -x "$JAVA_HOME/bin/java" ] &&
        printf 'JAVA_HOME java exists and is executable\n'

    [ -x "$JAVA_HOME/bin/javac" ] &&
        printf 'JAVA_HOME javac exists and is executable\n'
fi
```

### Điểm cần nhớ

- `command -v java` có thể tìm alias/function của shell, không luôn là một binary path.
- `java -version` có thể in vào stderr.
- Nếu command lỗi thì `$?` phải được lấy **ngay sau command**.
- Trong script production, thay `printf` dạng quan sát bằng điều kiện lỗi rõ ràng khi JDK bắt buộc.
- Đừng công khai path/username bí mật từ environment của runner.

## 57. Bảng triệu chứng và giả thuyết

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra đúng |
| --- | --- | --- |
| `JAVA_HOME` đúng nhưng `java -version` sai bản. | PATH/shim/symlink chọn executable khác. | `command -v`/`Get-Command`, so với `$JAVA_HOME/bin/java`. |
| `java` có nhưng `javac` không có. | Runtime-only install, PATH thiếu compiler, shim sai. | `command -v javac`, kiểm tra JDK root và compiler. |
| `java` và `javac` khác major version. | Alternatives/PATH/shims lệch. | So đường dẫn thật và manager settings. |
| Terminal đúng nhưng IDE sai. | Project SDK/Gradle JVM/runner settings khác. | Kiểm tra settings/process của IDE. |
| Maven dùng Java khác shell. | Launcher ưu tiên JAVA_HOME hoặc wrapper/env khác. | `mvn -version`, startup script, toolchains. |
| Gradle compile bản khác `java -version`. | Java Toolchains được cấu hình riêng. | Kiểm tra Gradle toolchain và task/compiler logs. |
| CI báo `JAVA_HOME is not defined`. | Step không export, shell/profile khác. | Kiểm tra env tại đúng step/process. |
| Terminal mới đúng, daemon cũ sai. | Process cũ giữ JVM/environment khác. | Kiểm tra process/daemon lifecycle và settings. |
| Windows path chứa `Program Files` bị chia. | Quoting sai ở CMD/batch. | Dùng path quoted, PowerShell `& $exe`. |
| Sau `setx`, PATH bị hỏng. | Truncation, expansion hoặc ghi sai scope. | Kiểm tra persistent User/Machine raw values và backup. |
| macOS `java_home -V` thấy JDK nhưng `java` sai. | PATH, shim hoặc GUI environment khác. | `command -v`, `java_home -v`, version trong process thực. |
| `readlink -f` lỗi trên macOS. | Option GNU không portable. | Dùng công cụ macOS/phương án theo OS. |
| Build chạy JDK đúng nhưng runtime production lỗi. | Target release/runtime deploy không tương thích. | Xem bytecode target, runtime deploy, toolchains. |
| `chmod`/`sudo` không sửa lỗi Java. | Lỗi là executable lookup/toolchain, không phải permission. | Chẩn đoán path/version trước khi đổi quyền. |

## 58. Lab 1 — Chỉ đọc môi trường Java hiện tại

Trong Bash hoặc POSIX-compatible shell:

```sh
printf 'Java home: %s\n' "${JAVA_HOME-<unset>}"
printf 'Java command: '
command -v java || printf '<none>\n'
printf 'Javac command: '
command -v javac || printf '<none>\n'
```

Trong PowerShell trên Windows:

```powershell
$env:JAVA_HOME
Get-Command -All java -ErrorAction SilentlyContinue
Get-Command -All javac -ErrorAction SilentlyContinue
```

### Câu hỏi

- `JAVA_HOME` có được đặt không?
- Có `java` nhưng thiếu `javac` không?
- Nếu có nhiều kết quả, kết quả đầu tiên thuộc JDK nào?
- Biến environment và shell command resolution có đồng nhất không?

**Không cần chỉnh biến** để hoàn thành bài lab này.

## 59. Lab 2 — So version PATH và version từ JAVA_HOME

Chỉ chạy khi `JAVA_HOME` trỏ tới một JDK được kiểm tra:

```sh
if [ -n "${JAVA_HOME-}" ] &&
   [ -x "$JAVA_HOME/bin/java" ] &&
   [ -x "$JAVA_HOME/bin/javac" ]; then

    printf '%s\n' 'PATH-selected java:'
    java -version

    printf '%s\n' 'JAVA_HOME-selected java:'
    "$JAVA_HOME/bin/java" -version

    printf '%s\n' 'JAVA_HOME-selected javac:'
    "$JAVA_HOME/bin/javac" -version
else
    printf 'JAVA_HOME is not a usable JDK home\n' >&2
fi
```

### Điều cần phân tích

- Nếu hai output khác nhau, hãy kiểm tra PATH, symlink/shim.
- Nếu `JAVA_HOME` không hợp lệ, đừng tự động sửa bằng đường dẫn đoán.
- Nếu Java version đúng nhưng compiler không chạy, bản cài đặt có thể thiếu/hỏng hoặc không đủ quyền.
- Dự án có thể vẫn cố ý dùng toolchain khác.

## 60. Lab 3 — Chọn JDK cho shell con, không đổi parent

Nếu máy có một JDK đáng tin ở `$jdk`:

```sh
jdk='/opt/jdks/jdk-17'

if [ -x "$jdk/bin/java" ] &&
   [ -x "$jdk/bin/javac" ]; then

    printf 'Parent JAVA_HOME=%s\n' "${JAVA_HOME-<unset>}"

    env JAVA_HOME="$jdk" PATH="$jdk/bin:$PATH" \
        sh -c '
            printf "Child JAVA_HOME=%s\n" "$JAVA_HOME"
            command -v java
            java -version
            javac -version
        '

    printf 'Parent after child=%s\n' "${JAVA_HOME-<unset>}"
else
    printf 'Skip: selected JDK does not exist\n'
fi
```

### Kết luận

- Child được chọn JDK riêng.
- Parent giữ JAVA_HOME ban đầu.
- Không cần `sudo`, chỉnh symlink, Registry hoặc profile.
- Child có thể chạy `java`/`javac` cùng bản nếu PATH/JDK được chọn phù hợp.

Với JDK không có sẵn, **bỏ qua lab** thay vì cố tải/cài trong môi trường không được ủy quyền.

## 61. Lab 4 — Mô phỏng PATH conflict bằng bảng, không chỉnh hệ thống

Cho environment giả định:

```text
JAVA_HOME=/opt/jdks/jdk-17
PATH=/opt/jdks/jdk-21/bin:/usr/bin:/bin
```

Hỏi:

1. `java -version` có thể gọi bản nào?
2. `"$JAVA_HOME/bin/java" -version` gọi bản nào?
3. Nếu Maven ưu tiên JAVA_HOME, nó có thể chạy bản nào?
4. Nếu Gradle dùng toolchain 17, compiler có nhất thiết là bản PATH 21 không?

**Đáp án:**

1. Có thể là JDK 21 nếu executable đầu PATH thật sự tồn tại và không bị alias/shim override.
2. JDK 17 theo đường dẫn tường minh, nếu file tồn tại và chạy được.
3. Có thể JDK 17, tùy launcher Maven thực tế.
4. Không. Toolchain có thể chọn JDK 17 độc lập theo cấu hình.

Bài tập này dạy **mỗi cơ chế trả lời một câu hỏi khác nhau**, không bắt tất cả con số phải giống nhau.

## 62. Lab 5 — Windows Process scope và rollback

Trên PowerShell Windows, nếu không có JDK thử nghiệm, chỉ cần quan sát:

```powershell
$beforeHome = [Environment]::GetEnvironmentVariable(
    'JAVA_HOME', 'Process'
)

$beforePath = [Environment]::GetEnvironmentVariable(
    'Path', 'Process'
)

[pscustomobject]@{
    JavaHomeSet = $null -ne $beforeHome
    PathSet     = $null -ne $beforePath
    PathLength  = if ($null -eq $beforePath) { 0 } else { $beforePath.Length }
}
```

Nếu có JDK phù hợp và muốn thử đổi tạm, dùng cấu trúc `try/finally` ở mục 41. **Không chạy `setx`, không chỉnh System Environment Variables** để thực hiện bài lab.

### Kết luận

Mục tiêu là hiểu **scope** và cách kiểm tra trước/sau, không tạo một cấu hình Java persistent mới.

## 63. Lab 6 — Thử đường dẫn có dấu cách

Nếu JDK Windows được cài dưới `C:\Program Files\...`, thử trong PowerShell bằng **đúng path thật**:

```powershell
$javaExe = Join-Path $env:JAVA_HOME 'bin\java.exe'

if (Test-Path -LiteralPath $javaExe -PathType Leaf) {
    & $javaExe '-version'
    $rc = $LASTEXITCODE

    Write-Output "Exit code=$rc"
}
else {
    Write-Output 'JAVA_HOME does not point to java.exe'
}
```

Điều cần ghi nhận:

- `Join-Path` tạo đường dẫn.
- `Test-Path -LiteralPath` không hiểu wildcard pattern.
- Toán tử `&` gọi executable path dù chứa dấu cách.
- `-version` được truyền là một argument riêng.
- `$LASTEXITCODE` nên được chụp ngay sau native process.

Không dùng `Invoke-Expression "$javaExe -version"`; cách đó biến chuỗi thành PowerShell code, không cần thiết và có rủi ro.

## 64. Lab 7 — Version manager versus PATH hard-coded

Một dự án đang dùng version manager có các shim đứng đầu PATH:

```text
~/.toolmanager/shims:/usr/local/bin:/usr/bin
```

Một người dùng đặt:

```sh
PATH="/opt/jdks/jdk-21/bin:$PATH"
```

### Câu hỏi

- Khi `java` được tìm, thứ tự mới thế nào?
- Nếu dự án có file chọn JDK 17, lệnh `java` có chắc còn dùng manager không?
- Cách giảm xung đột là gì?

**Đáp án:** JDK 21/bin được thêm lên đầu, nên có thể shadow shim. Việc manager chọn JDK 17 có thể không còn tác dụng cho lời gọi tên `java`. Nên dùng API/command chính thức của manager, hoặc chọn JDK process-local có chủ đích, không pha trộn hai nguồn lựa chọn trong profile.

## 65. Lab 8 — Kiểm tra JDK trong CI/container

Một bước chẩn đoán shell có thể dùng:

```sh
set -u

printf 'JAVA_HOME set: '
if [ -n "${JAVA_HOME-}" ]; then
    printf 'yes\n'
else
    printf 'no\n'
fi

command -v java || printf 'java not found\n'
command -v javac || printf 'javac not found\n'

if command -v java >/dev/null 2>&1; then
    java -version
fi

if command -v javac >/dev/null 2>&1; then
    javac -version
fi
```

Trong CI công khai, tránh in trực tiếp các đường dẫn nội bộ nếu policy không cho phép; có thể chỉ ghi **major version và trạng thái** sau khi đã kiểm tra.

**Không coi bài lab là kiểm tra đủ về security/vendor/integrity**. Chỉ nhằm xác nhận môi trường job có các command cần thiết.

## 66. Bài tập tự kiểm tra

### Bài 1 — JAVA_HOME

**Hỏi:** `JAVA_HOME` nên trỏ đến thư mục `bin` hay thư mục gốc JDK?

**Đáp án:** **Thư mục gốc JDK**, để các công cụ có thể tìm `$JAVA_HOME/bin/java` và `$JAVA_HOME/bin/javac`.

### Bài 2 — JAVA_HOME đổi nhưng java không đổi

**Hỏi:** Vì sao export JAVA_HOME sang JDK 21 mà `java -version` vẫn là 17?

**Đáp án:** Shell thường chọn `java` qua **PATH/alias/shim**, không tự đọc JAVA_HOME để đổi executable.

### Bài 3 — PATH trước

**Hỏi:** Có hai JDK `bin` trên PATH. Thứ tự có quan trọng không?

**Đáp án:** Có. Đường tìm sớm hơn thường được chọn trước nếu không có cơ chế precedence khác, nhưng phải kiểm tra command thực tế.

### Bài 4 — JRE và JDK

**Hỏi:** `java -version` thành công có chứng minh đã cài đầy đủ compiler không?

**Đáp án:** Không. Cần kiểm tra `javac` và JDK home.

### Bài 5 — Java 8

**Hỏi:** Nên ưu tiên `java -version` hay chỉ `java --version` để kiểm tra môi trường có Java 8?

**Đáp án:** `java -version` có tính tương thích với Java 8 tốt hơn; cú pháp `--version` là của Java 9+.

### Bài 6 — `which`

**Hỏi:** Vì sao `which java` không luôn là đáp án đầy đủ?

**Đáp án:** Nó có thể không phản ánh alias/function hoặc logic command lookup của shell đang chạy; `type -a`/`command -v` thường hữu ích hơn.

### Bài 7 — `javac` khác `java`

**Hỏi:** Nếu `java -version` là 21 và `javac -version` là 17, điều đầu tiên cần làm?

**Đáp án:** Truy nguyên **đường dẫn thật** của hai command, PATH/shims/alternatives, rồi so với yêu cầu dự án; không vội sửa toàn máy.

### Bài 8 — Symlink Linux

**Hỏi:** `/usr/bin/java` luôn là binary Java thực?

**Đáp án:** Không. Nó có thể là symlink/alternatives tới JDK khác.

### Bài 9 — macOS

**Hỏi:** Tiện ích nào trên macOS giúp liệt kê và chọn JDK theo version?

**Đáp án:** `/usr/libexec/java_home`, ví dụ `-V` để quan sát hoặc `-v 17` để chọn bản phù hợp nếu cài.

### Bài 10 — PowerShell

**Hỏi:** Cú pháp đọc JAVA_HOME trong PowerShell là gì?

**Đáp án:** `$env:JAVA_HOME`, không phải `%JAVA_HOME%`.

### Bài 11 — Executable path có dấu cách

**Hỏi:** PowerShell gọi một file `java.exe` nằm dưới `Program Files` thế nào?

**Đáp án:** Dùng `& $javaExe '-version'` với `$javaExe` chứa path đầy đủ.

### Bài 12 — Windows scope

**Hỏi:** Thay `$env:Path` trong PowerShell có tự sửa User/Machine PATH trong Registry không?

**Đáp án:** Không. Nó thay environment của **Process scope** hiện tại.

### Bài 13 — `setx`

**Hỏi:** Vì sao tránh `setx PATH "%PATH%;..."`?

**Đáp án:** Có nguy cơ **cắt ngắn giá trị**, mở rộng `%VARIABLE%` và ghi environment từ scope đã gộp về sai scope.

### Bài 14 — Manager shim

**Hỏi:** `command -v java` trả tới một shim. Có chắc Java chưa được cài không?

**Đáp án:** Không. Shim có thể chọn JDK theo project/manager; cần xem manager settings và target thực.

### Bài 15 — Idempotence

**Hỏi:** Vì sao nạp `~/.bashrc` nhiều lần có thể tạo PATH trùng?

**Đáp án:** Mỗi lượt source prepend thêm `JAVA_HOME/bin` nếu không kiểm tra nó đã là một entry riêng.

### Bài 16 — PATH substring

**Hỏi:** Kiểm tra substring `jdk-21` trong PATH có đủ để biết entry `/opt/jdk-21/bin` tồn tại không?

**Đáp án:** Không. Cần so **đúng phần tử PATH**; substring có thể match JDK khác hoặc path chứa tiền tố tương tự.

### Bài 17 — Child environment

**Hỏi:** `env JAVA_HOME=... java -version` có tự sửa JAVA_HOME của shell cha không?

**Đáp án:** Không. Đó là environment dành cho **process con**.

### Bài 18 — Maven

**Hỏi:** `mvn -version` có chứng minh compiler toolchain của mọi module dùng cùng Java không?

**Đáp án:** Không. Maven Toolchains và plugin compiler có thể chọn JDK riêng.

### Bài 19 — Gradle

**Hỏi:** Gradle Java Toolchains có thể chọn JDK khác Java đang chạy Gradle daemon không?

**Đáp án:** Có, nếu project và task/plugin sử dụng cấu hình toolchain phù hợp.

### Bài 20 — IDE

**Hỏi:** Vì sao IDE chạy được nhưng `javac` trong terminal lại sai?

**Đáp án:** IDE có Project SDK/Gradle JVM/compiler settings riêng, không bắt buộc dùng PATH/JAVA_HOME của terminal.

### Bài 21 — CI

**Hỏi:** Tại sao biến JAVA_HOME đặt trong `~/.bashrc` không xuất hiện trong job CI?

**Đáp án:** Runner có thể dùng shell non-interactive, user khác hoặc không nạp profile đó; cần khai báo environment ở **job scope**.

### Bài 22 — Container

**Hỏi:** JDK host có tự trở thành JDK trong container không?

**Đáp án:** Không. Container có filesystem/environment riêng; phải provision/check JDK trong container.

### Bài 23 — `java.home`

**Hỏi:** Vì sao property `java.home` không phải luôn chính xác chuỗi `JAVA_HOME`?

**Đáp án:** `java.home` phản ánh runtime/JVM thực, còn `JAVA_HOME` là environment convention; layout Java 8 và Java 9+ cũng có khác biệt.

### Bài 24 — Least-change

**Hỏi:** Một dự án cần JDK 17, dự án khác cần JDK 21. Có nên thay Machine PATH toàn máy sau mỗi lần đổi dự án?

**Đáp án:** Không. Ưu tiên per-project manager/toolchain hoặc process-local environment để tránh ảnh hưởng dự án và dịch vụ khác.

### Bài 25 — Source và exit

**Hỏi:** Vì sao không nên source một script chọn JDK có lệnh `exit 2` trong terminal?

**Đáp án:** `source` chạy trong shell hiện tại; `exit` có thể kết thúc **chính shell làm việc**. Thực thi trong process riêng sẽ cô lập hơn.

### Bài 26 — Bảo mật PATH

**Hỏi:** Vì sao không đưa folder download không tin cậy lên đầu PATH để tìm `java`?

**Đáp án:** File `java` giả có thể được chọn và chạy; cần xác minh executable, owner/permission và nguồn phát hành.

## 67. Checklist trước khi thay đổi JDK

- [ ] Đã xác định yêu cầu JDK **của từng dự án** (version, vendor, architecture)?
- [ ] Đã phân biệt JDK với runtime-only installation?
- [ ] `JAVA_HOME` trỏ tới **JDK root**, không phải `bin`?
- [ ] Đã xác minh `$JAVA_HOME/bin/java` và `javac` tồn tại?
- [ ] Đã chạy `java -version` và `javac -version` theo **cùng process**?
- [ ] Có dùng cú pháp `java -version` khi phải hỗ trợ Java 8?
- [ ] Đã xác định shell thực đang dùng (Bash/Zsh/CMD/PowerShell)?
- [ ] Đã đọc đường dẫn `java`/`javac` thực được resolve?
- [ ] Đã xem nhiều kết quả command lookup, không chỉ một dòng `which`?
- [ ] Nếu có symlink/alternatives, đã xác định target thật?
- [ ] Nếu có shim manager, đã hiểu lựa chọn local/global/shell?
- [ ] Không prepend JDK thủ công lên trước manager ngoài ý muốn?
- [ ] Đã kiểm tra `JAVA_HOME` không mâu thuẫn PATH nếu tool cần đồng nhất?
- [ ] Có tránh entry PATH trùng khi source profile nhiều lần?
- [ ] Không có directory không tin cậy/entry rỗng/`.` ở vị trí ưu tiên?
- [ ] Nếu đổi Java cho một tác vụ, có thể dùng Process scope hoặc direct JDK path?
- [ ] Trên Windows, đã phân biệt Process/User/Machine environment?
- [ ] Đã tránh `setx PATH "%PATH%;..."`?
- [ ] Nếu cần thay cấu hình persistent, đã backup raw value/scope/type và rollback plan?
- [ ] Trên macOS, đã kiểm tra JDK từ `java_home` nếu dùng cơ chế đó?
- [ ] Đã kiểm tra Maven launcher JVM và compiler toolchain riêng?
- [ ] Đã kiểm tra Gradle daemon JVM và Java Toolchains riêng?
- [ ] Đã xem IDE Project SDK và Gradle/Maven runner settings?
- [ ] Đã kiểm tra runtime JVM **nơi ứng dụng triển khai**?
- [ ] Đã xác minh CI runner/container thật sự thấy Java đúng?
- [ ] Không phụ thuộc file profile cá nhân trong automation?
- [ ] Đã chụp mã thoát native command ngay sau khi thực thi?
- [ ] Không in đường dẫn/secret nội bộ không cần thiết vào CI log?
- [ ] Nếu có nhiều bản JDK, đã giữ bản cũ cho dự án khác thay vì gỡ vội?
- [ ] Đã kiểm tra sự tương thích của plugin/build tool với JDK được chọn?
- [ ] Đã có lệnh kiểm tra tối thiểu mà thành viên nhóm có thể chạy lại?

## 68. Tài liệu tham khảo

Tùy công cụ/version đang dùng, đối chiếu tài liệu chính thức:

1. [Oracle Java Platform — `java` command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/java.html): Java launcher, version options và runtime flags.
2. [Oracle Java Platform — `javac` command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/javac.html): Java compiler và `--release`.
3. [Microsoft Learn — `about_Environment_Variables`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_environment_variables): process/User/Machine environment và PowerShell.
4. [Microsoft Learn — `where`](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/where): command lookup theo file.
5. [Microsoft Learn — `setx`](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/setx): persistent environment và giới hạn.
6. [Apache Maven — Toolchains Guide](https://maven.apache.org/guides/mini/guide-using-toolchains.html): lựa chọn toolchain theo plugin.
7. [Gradle User Manual — Java Toolchains](https://docs.gradle.org/current/userguide/toolchains.html): Java compilation/test toolchains.
8. [Gradle User Manual — Build Environment](https://docs.gradle.org/current/userguide/build_environment.html): Gradle JVM/build environment settings.
9. [SDKMAN! documentation](https://sdkman.io/usage): quản lý SDK/JDK theo session.
10. [jenv documentation](https://www.jenv.be/): Java version management qua shims.
11. [asdf documentation](https://asdf-vm.com/): plugin/version selection.
12. [mise documentation](https://mise.jdx.dev/): quản lý tool versions/environment.
13. [GNU Bash Manual — Command Search and Execution](https://www.gnu.org/software/bash/manual/): command lookup, hash table, startup behavior.

**Giới hạn:** Cấu trúc thư mục JDK, options của tool/version manager, Gradle/Maven toolchain behavior và đường dẫn mặc định có thể thay đổi theo phiên bản/phân phối/OS. Không sao chép ví dụ đường dẫn nguyên xi; mọi lệnh cần kiểm tra với **JDK thực sự được cài**, build tool và phạm vi quyền được cấp.

## 69. Tổng kết

**`JAVA_HOME` và `PATH` phục vụ hai mục đích khác nhau.** `JAVA_HOME` thường là **quy ước trỏ tới gốc JDK** để công cụ như Maven, Gradle hoặc script tìm Java; `PATH` ảnh hưởng cách shell tìm `java`, `javac` và các command theo tên. Vì vậy, đổi `JAVA_HOME` không bảo đảm đổi `java -version`, và đổi PATH cũng không bảo đảm IDE hay compiler toolchain chuyển theo.

Muốn xác định JDK đang được dùng, hãy **đo cả ba tầng**: giá trị `JAVA_HOME`, executable `java`/`javac` thực sự được phân giải qua shell, và **JDK mà build tool/IDE/task cụ thể đã chọn**. Trên Linux kiểm tra symlink/alternatives; trên macOS có thể dùng `java_home`; trên Windows cần xét `where.exe`, `Get-Command`, `PATHEXT`, process/User/Machine scopes và những wrapper/shim có thể hiện diện. Đừng suy từ một output version rằng toàn bộ hệ thống đã thống nhất JDK.

Trong tự động hóa, ưu tiên **đường dẫn JDK rõ ràng, environment theo process hoặc cấu hình per-project/toolchain** thay cho sửa PATH toàn máy. Kiểm tra `java` và `javac` cùng version dự kiến, tránh PATH entries trùng hoặc directory không tin cậy, và xác minh môi trường trong **chính CI/container/service** đang thực hiện công việc. Khi có nhiều dự án cần nhiều JDK khác nhau, tính rõ ràng, khả năng tái lập và quyền thay đổi tối thiểu quan trọng hơn việc cố tạo một “Java mặc định” chung cho mọi nơi.
