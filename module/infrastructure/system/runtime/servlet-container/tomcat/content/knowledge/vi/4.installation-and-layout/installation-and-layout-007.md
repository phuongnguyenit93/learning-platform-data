# JAVA_HOME, JRE_HOME và đường dẫn Java thực sự được dùng

Apache Tomcat chạy bên trong một tiến trình Java Virtual Machine (JVM). Vì vậy, khi cài đặt hoặc xử lý sự cố Tomcat, cần biết chính xác JVM được khởi động từ bản Java nào. Hai biến môi trường thường quyết định lựa chọn này là `JAVA_HOME` và `JRE_HOME`, nhưng giá trị đang thấy trong terminal chưa chắc là giá trị mà tiến trình Tomcat production đã sử dụng.

`JAVA_HOME` thường trỏ đến thư mục cài JDK; `JRE_HOME` trỏ đến môi trường runtime Java nếu dùng một runtime tách riêng. Với script khởi động Tomcat chuẩn, `JAVA_HOME` được ưu tiên; nếu không có `JAVA_HOME`, script có thể dùng `JRE_HOME`. Nếu cả hai được đặt, `JRE_HOME` bị bỏ qua. Để xác định Java thực sự đang chạy, cần kiểm tra cấu hình khởi động và chính tiến trình JVM.

## 1. Phân biệt JDK, Java runtime và các thư mục Tomcat

### 1.1. JDK và JRE

**JDK (Java Development Kit)** là bộ công cụ phát triển Java. Nó bao gồm chương trình chạy Java cùng các công cụ như compiler `javac`, `javadoc`, `jcmd`, `jstack` và những công cụ khác tùy bản phân phối.

**JRE (Java Runtime Environment)** là môi trường cần để chạy ứng dụng Java: JVM, thư viện runtime và các thành phần hỗ trợ. Trong các bản Java cũ, JRE thường được phân phối thành một gói riêng. Từ Java 9 trở đi, cách đóng gói runtime đã thay đổi; các bản JDK hiện đại thường không còn đi kèm một thư mục JRE con theo cách cũ. Có thể dùng JDK để chạy Tomcat mà không cần cài một JRE riêng.

Tomcat cần một Java runtime tương thích với phiên bản Tomcat đang dùng. Dùng JDK làm runtime thường thuận tiện hơn cho vận hành vì có sẵn các công cụ chẩn đoán như `jcmd` và `jstack`. Hãy kiểm tra yêu cầu Java của đúng nhánh Tomcat và ứng dụng trước khi nâng cấp JDK; không suy ra tính tương thích chỉ từ việc lệnh `java` chạy được.

### 1.2. Các biến và thư mục thường gặp

| Tên | Vai trò | Ví dụ giá trị |
|---|---|---|
| `JAVA_HOME` | Gốc thư mục cài JDK; script Tomcat dùng Java từ đây khi biến được đặt | `/usr/lib/jvm/temurin-21-jdk` |
| `JRE_HOME` | Gốc thư mục Java runtime khi không dùng `JAVA_HOME` | `/opt/java/jre` |
| `CATALINA_HOME` | Thư mục cài đặt Tomcat chứa binary và thư viện dùng chung | `/opt/apache-tomcat` |
| `CATALINA_BASE` | Thư mục cấu hình và dữ liệu của một Tomcat instance | `/srv/tomcat/orders` |
| `PATH` | Danh sách thư mục shell tìm chương trình khi gọi lệnh theo tên | `/usr/local/bin:/usr/bin` |

Các biến này có mục đích khác nhau. `JAVA_HOME` và `JRE_HOME` chỉ vị trí Java; `CATALINA_HOME` và `CATALINA_BASE` chỉ vị trí Tomcat. `PATH` quyết định shell tìm lệnh `java` nào khi người dùng gõ `java`, nhưng script Tomcat chuẩn thường gọi executable từ `JAVA_HOME` hoặc `JRE_HOME` đã xác định.

Ví dụ một máy có thể có bố cục:

```text
/usr/lib/jvm/temurin-21-jdk/       # JAVA_HOME
├── bin/java
├── bin/javac
├── bin/jcmd
└── lib/

/opt/apache-tomcat/                # CATALINA_HOME
├── bin/catalina.sh
├── bin/startup.sh
└── lib/

/srv/tomcat/orders/                # CATALINA_BASE
├── bin/setenv.sh
├── conf/server.xml
├── logs/
├── temp/
├── webapps/
└── work/
```

`JAVA_HOME` phải trỏ đến thư mục gốc của JDK, không phải `bin`, không phải file `java` và cũng không phải thư mục Tomcat. Ví dụ đúng là `/usr/lib/jvm/temurin-21-jdk`; ví dụ sai là `/usr/lib/jvm/temurin-21-jdk/bin/java`.

## 2. Tomcat chọn Java như thế nào?

Khi chạy `startup.sh` hoặc `startup.bat`, script chuyển tiếp sang `catalina.sh` hoặc `catalina.bat`, sau đó thiết lập classpath và executable Java trước khi khởi chạy Bootstrap của Tomcat. Với script khởi động chuẩn, quy tắc lựa chọn có thể hiểu như sau:

```mermaid
flowchart TD
    A[Chạy startup.sh / startup.bat] --> B[Đọc môi trường và setenv]
    B --> C{JAVA_HOME đã đặt?}
    C -->|Có| D[Chọn JAVA_HOME/bin/java]
    C -->|Không| E{JRE_HOME đã đặt?}
    E -->|Có| F[Chọn JRE_HOME/bin/java]
    E -->|Không| G[Không xác định được Java]
    D --> H[Khởi chạy JVM và Tomcat Bootstrap]
    F --> H
```

- Nếu `JAVA_HOME` được đặt hợp lệ, script dùng Java trong `JAVA_HOME`. Khi đó `JRE_HOME` không quyết định executable được chọn.
- Nếu không đặt `JAVA_HOME` nhưng có `JRE_HOME`, script dùng Java trong `JRE_HOME`.
- Nếu không có biến nào phù hợp, script khởi động chuẩn không có cơ sở xác định runtime và sẽ báo lỗi.
- Đường dẫn phải chứa executable có thể chạy: `bin/java` trên Linux/macOS hoặc `bin\java.exe` trên Windows.

Do đó, khi cả hai biến đang có giá trị, không nên kết luận Tomcat chọn JRE chỉ vì `JRE_HOME` trỏ đến một thư mục khác. Với script chuẩn, `JAVA_HOME` có độ ưu tiên cao hơn. Để tránh người vận hành hiểu nhầm, nên chỉ cấu hình biến cần thiết hoặc ghi rõ biến nào là nguồn chính.

### 2.1. Biến môi trường được kế thừa khi khởi động

Một tiến trình chỉ nhận được môi trường tại thời điểm nó được tạo. Nếu mở terminal, đặt `JAVA_HOME`, rồi chạy `startup.sh`, tiến trình con sẽ nhận giá trị đó. Nếu sau đó đổi `JAVA_HOME` trong terminal, JVM đang chạy không tự chuyển sang Java mới; cần khởi động lại Tomcat bằng cấu hình mới.

Điều này cũng giải thích vì sao hai terminal có thể khởi động hai Tomcat bằng hai JDK khác nhau. Một shell có thể dùng Java 17, shell khác dùng Java 21; mỗi tiến trình giữ runtime đã nạp lúc khởi động.

### 2.2. `setenv.sh` và `setenv.bat`

Tomcat cho phép đặt các biến khởi động trong script tùy chỉnh `setenv.sh` trên Linux/macOS hoặc `setenv.bat` trên Windows. File này thường được đặt trong `CATALINA_BASE/bin` cho một instance; cũng có thể đặt trong `CATALINA_HOME/bin` để dùng chung cho installation. Khi cả hai vị trí cùng có file, cấu hình theo instance trong `CATALINA_BASE` được ưu tiên theo quy tắc của script Tomcat.

Ví dụ Linux trong `CATALINA_BASE/bin/setenv.sh`:

```bash
#!/bin/sh

export JAVA_HOME=/usr/lib/jvm/temurin-21-jdk
unset JRE_HOME

export CATALINA_OPTS="-Xms1g -Xmx2g -XX:+UseG1GC"
```

Ví dụ Windows trong `CATALINA_BASE\bin\setenv.bat`:

```bat
@echo off
set "JAVA_HOME=C:\Program Files\Eclipse Adoptium\jdk-21"
set "JRE_HOME="
set "CATALINA_OPTS=-Xms1024m -Xmx2048m"
```

Đường dẫn trên chỉ là ví dụ; thay bằng thư mục Java đã cài trên máy. Với shell script, dùng `export NAME=value`; với batch file, dùng `set "NAME=value"`. Không chép cú pháp `export` của Linux sang file `.bat`.

`JAVA_OPTS` và `CATALINA_OPTS` là biến chứa tùy chọn JVM, không phải đường dẫn Java. `JAVA_OPTS` được dùng cho các lệnh Java do script gọi, kể cả một số thao tác không phải khởi động server; `CATALINA_OPTS` dành cho tiến trình Tomcat khi chạy hoặc debug. Không đặt `JAVA_HOME` vào `CATALINA_OPTS` và không nhầm các biến này với biến chọn executable.

## 3. Vì sao `java -version` chưa chứng minh Tomcat dùng Java đó?

Lệnh:

```bash
java -version
```

chỉ hiển thị phiên bản của lệnh `java` mà shell tìm thấy qua `PATH` tại thời điểm chạy. Trong khi đó, Tomcat có thể lấy Java từ `JAVA_HOME`, `JRE_HOME`, file `setenv`, cấu hình systemd hoặc cấu hình Windows Service. Vì thế, kết quả có thể khác nhau.

Ví dụ:

```text
$ which java
/usr/bin/java

$ readlink -f /usr/bin/java
/usr/lib/jvm/java-17-openjdk/bin/java

$ echo "$JAVA_HOME"
/usr/lib/jvm/temurin-21-jdk
```

Trong trường hợp này, shell gọi Java 17 qua `PATH`, nhưng script Tomcat chuẩn có `JAVA_HOME` nên sẽ chọn Java 21. Lệnh `java -version` không cho biết lựa chọn cuối cùng của Tomcat.

Ngoài ra, IDE, Maven, Gradle, cron, systemd và Windows Service có thể có môi trường riêng. Java mà IDE dùng để chạy ứng dụng hoặc Java mà Gradle dùng để build không tự động là Java của Tomcat production.

## 4. Xác minh Java trên Linux

### 4.1. Kiểm tra môi trường của shell hiện tại

```bash
printf 'JAVA_HOME=%s\n' "$JAVA_HOME"
printf 'JRE_HOME=%s\n' "$JRE_HOME"
printf 'CATALINA_HOME=%s\n' "$CATALINA_HOME"
printf 'CATALINA_BASE=%s\n' "$CATALINA_BASE"

command -v java
readlink -f "$(command -v java)"

"$JAVA_HOME/bin/java" -version
```

Các lệnh trên kiểm tra môi trường của shell và Java được chỉ định trực tiếp bởi `JAVA_HOME`. Nếu `JAVA_HOME` rỗng, không chạy dòng cuối theo nguyên dạng; hãy kiểm tra `JRE_HOME` và dùng `"$JRE_HOME/bin/java" -version` khi đó là runtime dự kiến.

Có thể xem thêm các thuộc tính runtime:

```bash
"$JAVA_HOME/bin/java" -XshowSettings:properties -version 2>&1 \
  | grep -E 'java.home|java.version|java.vendor|java.vm.name|os.arch'
```

Các thuộc tính `java.version`, `java.vendor`, `java.vm.name` và `os.arch` giúp xác nhận phiên bản, nhà cung cấp, loại VM và kiến trúc. `java.home` cho biết thư mục runtime mà JVM báo cáo; nó không phải lúc nào cũng là đường dẫn của file executable được mở ban đầu.

### 4.2. Xác minh tiến trình Tomcat đang chạy

Trước hết tìm PID của tiến trình Tomcat. Có thể dùng `ps` để tìm Bootstrap:

```bash
ps -eo pid,user,args | grep '[o]rg.apache.catalina.startup.Bootstrap'
```

Giả sử PID là `24680`, xem executable mà kernel gắn với tiến trình:

```bash
readlink -f /proc/24680/exe
```

Đây là bằng chứng trực tiếp hữu ích nhất về executable của tiến trình trên Linux. Nếu Java đã được nâng cấp hoặc thay thế trên đĩa trong lúc JVM cũ còn chạy, kết quả có thể hiển thị hậu tố `(deleted)` hoặc trỏ đến inode cũ; tiến trình vẫn đang dùng executable đã được nạp lúc khởi động.

Xem command line và các thuộc tính JVM:

```bash
tr '\0' ' ' < /proc/24680/cmdline
printf '\n'

jcmd 24680 VM.version
jcmd 24680 VM.command_line
jcmd 24680 VM.system_properties
```

`jcmd` nên được chạy bằng cùng tài khoản hệ điều hành với Tomcat hoặc tài khoản có quyền attach phù hợp. Dùng công cụ từ một JDK tương thích; nếu attach thất bại, kiểm tra user, quyền hệ thống, container boundary và chính sách JVM. `VM.version` xác nhận runtime version/vendor; `VM.command_line` cho biết tham số khởi chạy; `VM.system_properties` cho biết các thuộc tính hệ thống của JVM đang chạy.

### 4.3. Nếu Tomcat chạy bằng systemd

Một service systemd thường không đọc các file profile của người dùng tương tác như `.bashrc`. Java có thể được đặt trong unit file, drop-in, `EnvironmentFile` hoặc script `ExecStart`.

```bash
systemctl cat tomcat.service
systemctl show tomcat.service \
  -p User -p Environment -p EnvironmentFiles -p ExecStart
```

Kiểm tra các vị trí sau:

- `Environment=JAVA_HOME=...` trong unit hoặc drop-in.
- File được khai báo bởi `EnvironmentFile=`.
- Script `ExecStart` có đặt hoặc ghi đè `JAVA_HOME`, `JRE_HOME` hay `CATALINA_BASE` không.
- `setenv.sh` của `CATALINA_BASE` có thay đổi biến Java sau khi service bắt đầu chạy script không.

Sau đó đối chiếu PID do systemd quản lý với `/proc/<PID>/exe` và `jcmd`. Môi trường service mô tả cách tiến trình được cấu hình; `/proc/<PID>/exe` và thông tin JVM mô tả tiến trình đang chạy thực tế.

## 5. Xác minh Java trên Windows

### 5.1. Kiểm tra shell và biến môi trường

Trong Command Prompt:

```bat
echo %JAVA_HOME%
echo %JRE_HOME%
where java
"%JAVA_HOME%\bin\java.exe" -version
```

Trong PowerShell:

```powershell
$env:JAVA_HOME
$env:JRE_HOME
Get-Command java -All
where.exe java
& "$env:JAVA_HOME\bin\java.exe" -version
```

`where.exe java` và `Get-Command java -All` cho biết các lệnh `java` có thể được tìm thấy trong shell. Chúng không chứng minh executable nào đang được một Windows Service dùng.

### 5.2. Xem executable của tiến trình

Có thể lấy PID của tiến trình Java và xem đường dẫn executable bằng PowerShell chạy với quyền phù hợp:

```powershell
Get-CimInstance Win32_Process -Filter "Name = 'java.exe'" |
    Select-Object ProcessId, ExecutablePath, CommandLine
```

Nếu có nhiều ứng dụng Java, hãy lọc tiếp theo PID hoặc command line chứa `org.apache.catalina.startup.Bootstrap` để nhận diện đúng tiến trình Tomcat. Ví dụ:

```powershell
$tomcat = Get-CimInstance Win32_Process -Filter "Name = 'java.exe'" |
    Where-Object { $_.CommandLine -match 'org\.apache\.catalina\.startup\.Bootstrap' }

$tomcat | Select-Object ProcessId, ExecutablePath, CommandLine
```

`ExecutablePath` cho biết file thực thi được tiến trình sử dụng; `CommandLine` giúp phân biệt nhiều JVM. Truy vấn này phù hợp với Tomcat chạy như tiến trình `java.exe` ở console mode. Với Windows Service chạy qua Procrun JVM mode, process có thể là `tomcat10.exe` và JVM được nạp trong process dưới dạng `jvm.dll`; khi đó cần kiểm tra PID của service và module đã nạp ở mục tiếp theo. Nếu trường đường dẫn rỗng, thử chạy PowerShell nâng quyền hoặc dùng Process Explorer để xem Image Path và command line.

### 5.3. Nếu Tomcat chạy dưới dạng Windows Service

Tomcat cài bằng Windows Service thường sử dụng Apache Commons Daemon Procrun. Service có cấu hình Java riêng trong phần quản lý service, nên biến môi trường của terminal hiện tại không nhất thiết quyết định JVM đang chạy.

Các bước kiểm tra:

1. Xác định đúng tên service trong Services hoặc bằng `Get-CimInstance Win32_Service`.
2. Mở công cụ cấu hình service tương ứng, thường là `tomcatXXw.exe` trong thư mục `bin` của Tomcat; tên file thực tế phụ thuộc phiên bản và tên service.
3. Trong tab Java, kiểm tra `Java Virtual Machine` (đường dẫn `jvm.dll` nếu service chạy qua JVM mode), `Java Home` và các tùy chọn Java.
4. Đối chiếu với `ExecutablePath` của tiến trình và log khởi động Tomcat.

Procrun có thể chạy JVM theo chế độ phù hợp với cấu hình service. Vì vậy, đừng mặc định rằng service luôn khởi động bằng đúng file `java.exe` mà `where java` tìm thấy. Trong JVM mode, tiến trình service thường là executable Procrun như `tomcat10.exe`, còn JVM được nạp dưới dạng `jvm.dll`. Có thể tìm PID service và executable của tiến trình bằng PowerShell:

```powershell
$serviceName = 'Tomcat10'
$service = Get-CimInstance Win32_Service -Filter "Name = '$serviceName'"
$service | Select-Object Name, State, StartName, ProcessId, PathName

if ($service.ProcessId -ne 0) {
    Get-CimInstance Win32_Process -Filter "ProcessId = $($service.ProcessId)" |
        Select-Object Name, ProcessId, ExecutablePath, CommandLine

    Get-Process -Id $service.ProcessId -Module |
        Where-Object { $_.ModuleName -ieq 'jvm.dll' } |
        Select-Object ModuleName, FileName
}
```

Thay `Tomcat10` bằng đúng tên service trên máy. Việc liệt kê module có thể cần PowerShell nâng quyền và cùng kiến trúc 32/64-bit với tiến trình. Đường dẫn `jvm.dll` cho biết JVM library đang được nạp; tab Java của Procrun cung cấp thêm `Java Home` và cấu hình liên quan. Nếu thay Java, cập nhật cấu hình service rồi restart service để tiến trình mới nạp runtime.

## 6. Log Tomcat xác nhận được điều gì?

Khi khởi động, Tomcat thường ghi các thông tin như:

```text
Server version name: Apache Tomcat/...
JVM Version: ...
JVM Vendor: ...
OS Name: ...
OS Version: ...
Architecture: ...
```

Các dòng này hữu ích để xác nhận phiên bản, vendor và kiến trúc của JVM đã khởi động Tomcat. Chúng không nhất thiết hiển thị đường dẫn tuyệt đối đến executable Java. Vì vậy, nếu cần biết file Java thực sự của một tiến trình đang chạy, hãy đối chiếu PID với `/proc/<PID>/exe` trên Linux hoặc `ExecutablePath` trên Windows.

Log cũng giúp nhận ra một service đã khởi động lại bằng runtime khác. Nên lưu lại thời điểm restart, phiên bản JVM, vendor, Tomcat version và node name trong thông tin vận hành để so sánh giữa các máy.

## 7. Các nguồn cấu hình Java có thể gây nhầm lẫn

| Nguồn cấu hình | Ảnh hưởng | Cách kiểm tra |
|---|---|---|
| `JAVA_HOME` | Chọn JDK cho script Tomcat chuẩn | In biến trong đúng môi trường khởi động; đọc `setenv` |
| `JRE_HOME` | Chọn runtime nếu không có `JAVA_HOME` | In biến và kiểm tra executable trong `bin` |
| `PATH` | Chọn lệnh `java` khi gọi theo tên trong shell | `command -v java`, `where.exe java` |
| `setenv.sh` / `.bat` | Có thể ghi đè biến trước khi Tomcat chạy | Đọc file trong `CATALINA_BASE/bin` và `CATALINA_HOME/bin` |
| systemd unit/drop-in | Cung cấp môi trường cho Linux service | `systemctl cat`, `systemctl show` |
| Windows Service / Procrun | Lưu cấu hình Java độc lập cho service | Tab Java trong service monitor và tiến trình thực tế |
| Container entrypoint | Chọn Java từ image hoặc script khởi động container | Kiểm tra image, entrypoint và môi trường container |
| `JAVA_TOOL_OPTIONS`, `JDK_JAVA_OPTIONS`, `_JAVA_OPTIONS` | Có thể bổ sung tùy chọn cho JVM/launcher | Kiểm tra môi trường của tiến trình và command line |

Các biến như `JAVA_TOOL_OPTIONS`, `JDK_JAVA_OPTIONS` hoặc `_JAVA_OPTIONS` có thể làm thay đổi tùy chọn JVM được nạp, ví dụ agent hoặc system property. Chúng không thay thế vai trò chọn executable của `JAVA_HOME`/`JRE_HOME`, nhưng có thể khiến hai JVM cùng phiên bản hoạt động với tham số khác nhau. Khi so sánh môi trường, hãy kiểm tra cả đường dẫn Java lẫn JVM flags.

## 8. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| `JAVA_HOME` không hợp lệ hoặc không tìm thấy Java | Trỏ nhầm đến `bin/java`, thư mục không tồn tại hoặc thiếu executable | Đặt về thư mục gốc JDK; xác minh `bin/java` hoặc `bin\java.exe` |
| `java -version` đúng nhưng Tomcat dùng bản khác | `JAVA_HOME`, `JRE_HOME`, `setenv` hoặc service config khác `PATH` | Kiểm tra tiến trình thực tế và môi trường của service |
| Tomcat chạy từ terminal nhưng service không chạy | Service thiếu quyền đọc/thực thi JDK hoặc không nhận môi trường tương tác | Kiểm tra user service, unit/service config và quyền thư mục |
| `UnsupportedClassVersionError` | Bytecode ứng dụng mới hơn Java runtime đang chạy | Xác định JVM thực tế, sau đó nâng runtime hoặc build target tương thích |
| `NoClassDefFoundError` hoặc lỗi module sau đổi JDK | Runtime khác, dependency hoặc module access khác | Xác minh phiên bản/vendor, classpath/module path và JVM options |
| Không tìm thấy `javac` hoặc `jcmd` | `JAVA_HOME` trỏ đến runtime tối giản hoặc JRE cũ | Cài JDK phù hợp và dùng JDK tools để chẩn đoán |
| `Permission denied` khi chạy Java | User service không có quyền traverse/execute thư mục | Kiểm tra quyền trên toàn bộ đường dẫn JDK và file executable |
| JVM khởi động nhưng lỗi native library | Sai kiến trúc, thư viện native hoặc biến môi trường native | Kiểm tra `os.arch`, kiến trúc JDK và thư viện native |
| Đổi `JAVA_HOME` nhưng Tomcat vẫn chạy bản cũ | JVM cũ chưa được restart hoặc service dùng cấu hình riêng | Xác minh PID và restart đúng service sau khi cập nhật cấu hình |

`UnsupportedClassVersionError` là dấu hiệu quan trọng: runtime đang chạy không hỗ trợ phiên bản bytecode mà class yêu cầu. Hãy xác định Java của tiến trình Tomcat trước, sau đó so sánh với Java compiler hoặc build tool đã tạo artifact. Đừng chỉ nâng `JAVA_HOME` trong terminal rồi cho rằng service production đã nhận thay đổi.

## 9. Quy trình chuẩn hóa Java cho một Tomcat instance

Một quy trình triển khai có thể thực hiện theo các bước:

1. Chọn phiên bản JDK tương thích với nhánh Tomcat, framework và ứng dụng.
2. Cài JDK vào đường dẫn ổn định, dễ quản lý quyền và bản vá.
3. Đặt `JAVA_HOME` trỏ đến thư mục gốc JDK; bỏ `JRE_HOME` nếu không có nhu cầu dùng runtime tách riêng.
4. Đặt biến trong `setenv.sh`/`.bat` hoặc service manager phù hợp với cách vận hành thực tế.
5. Xác minh executable có tồn tại và chạy được dưới tài khoản sẽ chạy Tomcat.
6. Khởi động hoặc restart đúng instance/service.
7. Kiểm tra log khởi động để xác nhận JVM version/vendor.
8. Xác minh PID đang chạy bằng `/proc/<PID>/exe`, `jcmd` hoặc `ExecutablePath` trên Windows.
9. Ghi nhận phiên bản Java, vendor, đường dẫn cài đặt, Tomcat version và thời điểm triển khai để phục vụ audit và rollback.

Với nhiều Tomcat instance trên cùng máy, có thể đặt `JAVA_HOME` riêng trong `CATALINA_BASE/bin/setenv.sh` hoặc `.bat` của từng instance. Cách này cho phép chuyển đổi runtime theo từng instance, nhưng phải quản lý tương thích và bản vá nhất quán. Nếu các instance chạy bằng JDK khác nhau, ghi rõ điều đó trong tài liệu vận hành và giám sát từng tiến trình.

## 10. Checklist xác định Java Tomcat thực sự đang dùng

- [ ] Xác định đúng PID hoặc Windows Service của Tomcat cần kiểm tra.
- [ ] Xác định cách khởi động: script tương tác, systemd, Windows Service, container hay service wrapper khác.
- [ ] Kiểm tra `JAVA_HOME` và `JRE_HOME` trong đúng môi trường của service.
- [ ] Đọc `setenv.sh`/`.bat` và unit/service configuration để tìm giá trị bị ghi đè.
- [ ] Xác minh executable Java có trong `bin` và tài khoản service có quyền chạy.
- [ ] Kiểm tra phiên bản/vendor trong log hoặc bằng `jcmd`.
- [ ] Xác minh đường dẫn executable từ tiến trình: `/proc/<PID>/exe` trên Linux hoặc `ExecutablePath` trên Windows.
- [ ] Đối chiếu JVM version với yêu cầu của Tomcat và bytecode của ứng dụng.
- [ ] Sau khi thay đổi cấu hình, restart đúng service và kiểm tra lại PID mới.

## Kết luận

`JAVA_HOME` và `JRE_HOME` là đầu vào để script Tomcat chuẩn chọn Java runtime; `JAVA_HOME` được ưu tiên khi cả hai cùng tồn tại. `PATH` chỉ cho biết shell sẽ chạy lệnh `java` nào khi gọi theo tên, còn systemd và Windows Service có thể dùng môi trường hoặc cấu hình riêng. Muốn biết Tomcat thực sự đang chạy bằng Java nào, hãy kết hợp cấu hình khởi động, log JVM và thông tin executable của chính tiến trình. Đây là cách xác nhận đáng tin cậy trước khi xử lý lỗi tương thích, nâng cấp Java hoặc chuẩn hóa nhiều Tomcat instance.
