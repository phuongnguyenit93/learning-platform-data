# Windows service và cấu hình Java của tiến trình dịch vụ

Apache Tomcat có thể chạy trên Windows như một chương trình Java khởi động từ Command Prompt, hoặc được đăng ký thành **Windows Service** để Service Control Manager (SCM) quản lý việc start, stop và tự khởi động cùng máy. Với mô hình service, bộ tham số JVM **không nhất thiết đến từ cùng nguồn** với khi chạy `catalina.bat run`: Java home, đường dẫn `jvm.dll`, heap, garbage collector, system properties và log output thường được cấu hình qua **service wrapper** (Apache Commons Daemon **Procrun**) và thông tin đã lưu khi cài dịch vụ.

Đây là ranh giới quan trọng trong vận hành Tomcat. Kỹ sư có thể sửa `setenv.bat`, mở terminal thấy `JAVA_HOME` mới, chạy `java -version` thành công và tưởng Tomcat service cũng đã nhận cấu hình ấy. Thực tế dịch vụ có thể vẫn chạy **JVM cũ**, với `-Xmx` cũ và tài khoản Windows khác. Hệ quả có thể là lỗi TLS/truststore, thiếu quyền ghi logs, không tìm được JDBC driver hoặc native library, lỗi `OutOfMemoryError`, start timeout, hoặc chỉ hỏng sau khi reboot.

Bài học thuộc chương **Dịch vụ và container** của mô-đun Apache Tomcat; tập trung vào **Windows service và cấu hình Java của tiến trình dịch vụ**, từ cơ chế SCM/Procrun đến Java Virtual Machine options, service account, JVM diagnostics, logging, hardening, monitoring, backup/rollout và troubleshooting production.

> **Phạm vi phiên bản:** Ví dụ dùng quy ước tên `tomcat10.exe`, `tomcat10w.exe` và `Tomcat10` để minh họa cho một bản Tomcat 10.x trên Windows. Với Tomcat 9/11 hoặc gói cài đặt khác, tên executable, service mặc định, tab GUI, option và Java baseline có thể khác. Luôn đối chiếu **runtime/service wrapper đang cài thực tế**; không sao chép tên ví dụ như mặc định bắt buộc.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt Tomcat chạy qua `startup.bat`/`catalina.bat` với Tomcat chạy như Windows Service.
2. Giải thích vai trò Windows SCM, service executable và Apache Commons Daemon Procrun.
3. Xác định service name, service account, đường dẫn binary, startup type và PID đang chạy.
4. Quản lý service bằng Services MMC, PowerShell và `sc.exe` theo quyền được cấp.
5. Hiểu mục đích `service.bat`, `tomcat10.exe` và `tomcat10w.exe` theo version.
6. Cấu hình đúng `Java Virtual Machine`, `Java Home`, Java Options, heap, stack và GC logs.
7. Phân biệt `JAVA_HOME`, `JRE_HOME`, `JAVA_OPTS`, `CATALINA_OPTS`, `setenv.bat` với cấu hình Procrun đã lưu.
8. Tách biệt `CATALINA_HOME` và `CATALINA_BASE` khi vận hành nhiều instance.
9. Kiểm tra hiệu lực JVM flags, system properties và file path trên **đúng tiến trình dịch vụ**.
10. Thiết lập least-privilege service identity, log/diagnostic paths, TLS secrets và restart policy.
11. Khoanh vùng các lỗi thường gặp như 1067/1053, JVM mismatch, port collision và thiếu quyền.
12. Thực hiện thử nghiệm trên staging, thay đổi an toàn, rollback và đối chiếu sau reboot.

## 2. Hai cách chạy Tomcat trên Windows

| Tiêu chí | Command-line Tomcat | Tomcat Windows Service |
|---|---|---|
| Cách start thường gặp | `catalina.bat run`, `startup.bat` | SCM, Services MMC, `Start-Service` |
| Tiến trình quản lý | Terminal/shell/script | SCM và service wrapper |
| JVM options | Thường từ `setenv.bat`/`JAVA_OPTS`/`CATALINA_OPTS` qua scripts | Procrun service configuration, đã lưu lúc cài/cập nhật |
| Java runtime | Do script và env tại lúc khởi động chọn | JVM path/Java Home/auto-detection do wrapper cấu hình |
| Tài khoản | User đang chạy terminal | Service logon account |
| Working directory | Tùy vị trí script/terminal | Phụ thuộc service wrapper và cấu hình runtime |
| Output | Console hoặc file theo script | Wrapper stdout/stderr, JULI, Windows events tùy thiết lập |
| Auto-start khi boot | Cần scheduler/service manager riêng | SCM startup type/recovery |
| Stop/shutdown | Script hoặc terminal signal | SCM truyền stop tới wrapper |
| Vận hành lâu dài | Phù hợp debug/lab | Phù hợp tích hợp vòng đời Windows Server |

**Cùng một thư mục Tomcat không đồng nghĩa cùng cách khởi động.** Trước khi sửa tham số, phải xác định instance đang phục vụ HTTP được tạo bởi terminal hay bởi service. Nếu chạy cả hai cùng dùng một Connector port, thường gặp lỗi bind conflict.

## 3. Sơ đồ chuỗi khởi động của Windows Service

```mermaid
flowchart TD
    A[Windows Service Control Manager] --> B[Service executable: Procrun]
    B --> C[Service parameters + account + environment]
    C --> D[JVM / jvm.dll hoặc Java start mode theo wrapper]
    D --> E[Tomcat Bootstrap]
    E --> F[Server - Service - Connector - Engine - Host]
    F --> G[Web applications / Servlet / Filter]
    G --> H[HTTP requests]
    B --> L[Wrapper logs and Event Log]
    E --> J[JULI / application logs]
```

Luồng khởi động điển hình:

1. SCM chạy binary service đã đăng ký bằng một security identity.
2. Procrun đọc cấu hình service tương ứng, xác định Java runtime, mode và tham số.
3. Wrapper khởi tạo JVM hoặc tiến trình Java theo start mode.
4. Tomcat Bootstrap xác định `catalina.home`/`catalina.base`, cấu hình server và logging.
5. Tomcat start Connector, Context, listeners và ứng dụng.
6. Node chỉ nên được đưa vào load balancer khi endpoint readiness/health thực sự đạt.
7. Khi stop, SCM yêu cầu service dừng; wrapper chuyển lệnh vào cơ chế stop đã cấu hình.

Các bước chính xác phụ thuộc Tomcat package, Procrun release và `StartMode/StopMode`. Không giả định mọi service đều có process tên `java.exe`; với một số mode, JVM được nạp trực tiếp vào executable service.

## 4. Windows SCM quản lý những gì?

SCM quản lý **đăng ký và trạng thái Windows Service**, như:

- Service name và display name.
- Binary path và account được dùng khi khởi động.
- Startup type: Automatic, Automatic (Delayed Start), Manual, Disabled.
- Service dependencies.
- Running/Stopped/Pending và PID theo khả năng OS/provider.
- Recovery action khi service failure.
- Quyền start, stop, update service configuration.

SCM **không tự hiểu** Java heap, classloader, WAR, JDBC pool hoặc Tomcat Connector. Những phần đó thuộc Procrun/JVM/Tomcat. Khi một Tomcat service báo **Running**, nó chỉ nói rằng SCM nhìn thấy service đang chạy, **không chứng minh Servlet app đã ready** hoặc mọi URL đều trả HTTP 200.

Một HA proxy nên dùng health/readiness riêng thay vì chỉ dựa vào service state.

## 5. Phân biệt service name và display name

Trong Windows có hai tên thường dễ nhầm:

| Thuộc tính | Ý nghĩa | Ví dụ |
|---|---|---|
| **Service name** | Định danh nội bộ cho `sc.exe`, PowerShell và Procrun | `OrdersTomcat` |
| **Display name** | Nhãn thân thiện trong Services MMC | `Apache Tomcat - Orders` |
| Executable name | Tên file wrapper trên disk | `tomcat10.exe` |
| Instance directories | `CATALINA_BASE` và thư mục config/logs | `C:\TomcatInstances\orders` |

Các lệnh `Start-Service`, `sc.exe qc` và `tomcat10w.exe //ES//...` cần **service name thực tế**, không tùy tiện thay bằng display name hoặc tên file binary.

Kiểm tra trong Services MMC hoặc bằng PowerShell thay vì đoán service có tên mặc định là `Tomcat10`.

## 6. Xem service và binary path bằng PowerShell

Mở PowerShell trong môi trường có quyền đọc service configuration:

```powershell
# Thay OrdersTomcat bằng Service name thực tế.
Get-Service -Name 'OrdersTomcat' |
    Select-Object Name, DisplayName, Status, StartType

Get-CimInstance Win32_Service -Filter "Name='OrdersTomcat'" |
    Select-Object Name, DisplayName, State, StartMode,
                  StartName, PathName, ProcessId
```

Thông tin cần ghi:

- `StartName`: tài khoản chạy service.
- `PathName`: executable và arguments được SCM dùng.
- `ProcessId`: PID hiện tại nếu service đang chạy.
- `StartMode`: tự động hay manual.
- `State`: trạng thái OS-level.

Có thể dùng:

```powershell
sc.exe qc OrdersTomcat
sc.exe queryex OrdersTomcat
```

**PowerShell có alias `sc` ở một số môi trường**; gọi rõ `sc.exe` để tránh nhập nhằng. Không paste output `PathName` hoặc registry settings công khai nếu có credential/path nhạy cảm.

## 7. Apache Commons Daemon Procrun là gì?

**Procrun** là service wrapper thuộc Apache Commons Daemon, thường được Tomcat Windows distribution dùng để kết nối Java application lifecycle với Windows Service API. Với Tomcat 10.x, gói phân phối có thể đi kèm các file như:

- `tomcat10.exe`: wrapper/service executable.
- `tomcat10w.exe`: công cụ giao diện quản lý cấu hình service.
- `service.bat`: script hỗ trợ install/remove và thiết lập thông số khi dùng Windows zip distribution tương ứng.

Tên file tùy major Tomcat/packaging. Các gói installer hoặc bản phân phối do vendor tùy biến có thể dùng service executable/GUI tên khác. Không giả định mọi executable JAR Spring Boot nhúng cũng chạy qua Procrun; nhiều ứng dụng Boot dùng NSSM, WinSW, Task Scheduler hoặc công cụ service riêng.

Procrun lưu nhiều thiết lập riêng của service, vì vậy **cấu hình JVM của Windows service không nhất thiết được phản ánh trong `setenv.bat`**.

## 8. Một service có thể khởi động JVM theo các mode khác nhau

Các mode Procrun liên quan thường gặp gồm:

| Khái niệm | Mô tả |
|---|---|
| `StartMode=jvm` | Wrapper nạp JVM qua `jvm.dll` để gọi Java class theo cấu hình |
| `StartMode=Java` | Wrapper khởi động Java executable theo cách hỗ trợ của mode đó |
| `StartMode=exe` | Chạy một executable theo cấu hình wrapper |
| `StopMode` | Quy định cách gọi logic dừng; thường tương ứng start mode |
| `StartClass`/`StopClass` | Entry points được gọi cho lifecycle trong các mode Java/JVM |
| `StartParams`/`StopParams` | Arguments gửi tới entry points |

Không tự thay mode đang dùng trên production mà chưa hiểu packaging và stop behavior. Với Tomcat service do `service.bat` cài, wrapper thường cấu hình Apache Catalina Bootstrap làm entry point theo contract của Tomcat version đó.

Nếu đổi từ `jvm` sang `Java` chỉ để “dễ thấy java.exe”, bạn có thể thay process layout, classpath và stop semantics, khiến service restart hoặc SCM recovery không hoạt động như trước.

## 9. Khi nào dùng `service.bat`?

Các bản Tomcat Windows zip distribution phù hợp thường cung cấp `service.bat` để cài hoặc gỡ service. Thao tác được thực hiện từ thư mục `bin` của **đúng Tomcat installation**:

```bat
REM Chỉ ví dụ trên lab/VM được phép, không chạy vào service production.
cd /d C:\Apps\Tomcat10\bin

service.bat install OrdersTomcat

REM Gỡ service LAB khi đã stop và xác nhận đúng service name:
REM service.bat remove OrdersTomcat
```

Yêu cầu:

1. Có Windows administrative rights khi cài service nếu policy/OS yêu cầu.
2. Tomcat package có đúng `service.bat` và wrapper binaries.
3. Java runtime/version tương thích với Tomcat version.
4. `CATALINA_HOME`/`CATALINA_BASE` và instance directories đã xác định.
5. Service name chưa bị một application khác sử dụng.
6. Hiểu chính sách service account và đường dẫn runtime, logs, temp.

**Đừng gọi `service.bat install` trên production đang có cùng service name để “áp lại config”**; thao tác reinstall có thể ghi đè các tùy chỉnh owner/account/startup properties. Khi muốn điều chỉnh JVM flags của một service đang tồn tại, dùng GUI hoặc cơ chế update Procrun đã được kiểm chứng.

## 10. Công cụ cấu hình `tomcat10w.exe`

Với Windows service dùng Procrun của Tomcat 10.x, có thể mở editor GUI từ thư mục cài đặt:

```bat
cd /d C:\Apps\Tomcat10\bin
tomcat10w.exe //ES//OrdersTomcat
```

`//ES//` thường được dùng để **edit service configuration**. Tên service phải đúng. Khi mở GUI, những nhóm tab thông dụng có thể gồm:

- General: thông tin service.
- Log On: service account và quyền đăng nhập.
- Logging: wrapper log, stdout/stderr.
- Java: JVM path, Java options, Initial/Maximum memory pool, thread stack.
- Startup: startup mode/class/parameters.
- Shutdown: stop mode/class/parameters.

Tab/nhãn có thể khác theo Procrun/Tomcat version. Thay đổi các thiết lập trong GUI thường được lưu để **lần khởi động tiếp theo** sử dụng. Không coi bấm **Apply** là bằng chứng một JVM đang chạy đã thay đổi `-Xmx` hoặc `jvm.dll` ngay lập tức.

## 11. Các công cụ dòng lệnh Procrun liên quan

Một số command-line mode thường thấy:

| Lệnh/nhóm mode | Mục đích khái niệm |
|---|---|
| `//IS//ServiceName` | Install một service |
| `//US//ServiceName` | Update service đã cài |
| `//DS//ServiceName` | Delete service |
| `//ES//ServiceName` | Edit qua GUI wrapper tương ứng |
| `//PS//ServiceName` | In cấu hình service |
| `//TS//ServiceName` | Chạy ở console/test mode theo wrapper |
| `//SS//ServiceName` | Yêu cầu dừng service theo command wrapper |

Cú pháp chi tiết và hỗ trợ switch phải kiểm tra theo bản Procrun đang dùng. Ví dụ quan sát cấu hình (nếu wrapper release hỗ trợ):

```bat
cd /d C:\Apps\Tomcat10\bin
tomcat10.exe //PS//OrdersTomcat
```

**Cảnh báo bảo mật:** output cấu hình wrapper có thể chứa JVM system properties và secret-bearing options. Không đính kèm nguyên văn vào ticket công khai hoặc logs CI. Cũng không dùng `//TS` trên production đang chạy vì có thể tạo một Tomcat khác cạnh tranh port/resources.

## 12. `JAVA_HOME`, `JRE_HOME` và `jvm.dll`

Ba khái niệm này liên quan nhưng không giống nhau:

- `JAVA_HOME`: đường dẫn Java installation được scripts hoặc công cụ sử dụng.
- `JRE_HOME`: biến từng được dùng phổ biến cho Java runtime trong các script/distribution.
- `jvm.dll`: thư viện VM native mà Procrun có thể nạp khi dùng `jvm` mode.

Trong service editor, mục **Java Virtual Machine** có thể được đặt thành đường dẫn tuyệt đối tới `jvm.dll` hoặc cơ chế auto-detection được wrapper hỗ trợ. **Đổi `JAVA_HOME` ở terminal tương tác không đảm bảo đổi JVM của Windows service đã cài**.

Ví dụ một vị trí `jvm.dll` ở JDK Windows x64 có thể tương tự:

```text
C:\Program Files\Java\jdk-17\bin\server\jvm.dll
```

Tên thư mục không phải chuẩn cố định và ví dụ không chứng minh JDK 17 đang cài ở máy của bạn. Chọn runtime dựa trên **Java baseline và compatibility của Tomcat release**. Đừng ghép wrapper 32-bit với JVM DLL 64-bit.

## 13. Phân biệt Java “trong terminal” với Java “trong service”

```powershell
# Chỉ phản ánh environment của PowerShell hiện tại:
java -version
$env:JAVA_HOME

# Phản ánh service đang được SCM quản lý:
Get-CimInstance Win32_Service -Filter "Name='OrdersTomcat'" |
    Select-Object Name, StartName, PathName, ProcessId
```

Khi `java -version` trả Java 21 nhưng Tomcat service dùng một `jvm.dll` từ JDK 17, **không có mâu thuẫn**: hai cơ chế khởi động có thể chọn Java khác nhau.

Muốn xác định JVM **thực tế**, dùng tổ hợp bằng chứng:

1. Java tab/service configuration.
2. Logs startup của Tomcat/Procrun nếu có thông tin runtime.
3. JMX RuntimeMXBean/VM info khi có quyền.
4. JDK tools gắn vào đúng PID nếu attach được.
5. Compatibility/memory metrics từ JVM thực đang nhận request.

Không thay đổi OS-wide `PATH` chỉ để đoán rằng mọi service sẽ tự chuyển sang JDK mới.

## 14. `JAVA_OPTS` và `CATALINA_OPTS` có được Windows service dùng không?

Khi Tomcat được start qua `catalina.bat`, scripts thường xử lý:

- `JAVA_OPTS`: nhóm JVM options có thể dùng cho nhiều thao tác script.
- `CATALINA_OPTS`: các option hướng tới lúc start/run Tomcat theo script convention.
- `setenv.bat`: nơi scripts có thể đọc custom environment options nếu có.

**Procrun Windows service thường không chạy `catalina.bat` để khởi động**, nên việc sửa `setenv.bat` hay `CATALINA_OPTS` **không tự áp dụng** cho service đã cài.

Ví dụ anti-pattern:

```bat
REM Sửa file này rồi restart Services MMC chưa chắc đổi service JVM:
set "CATALINA_OPTS=-Xms512m -Xmx2048m"
```

Giải pháp là kiểm tra Java tab hoặc Procrun update mechanism và **xác minh effective JVM flags sau khi restart service**. Một số installation scripts có thể dùng environment variables ở thời điểm **install/update** để tạo cấu hình wrapper; điều đó không có nghĩa scripts sẽ được chạy lại vào mỗi lần SCM start.

## 15. Service account có environment riêng

Một Windows service có thể chạy dưới:

- `LocalSystem`.
- `NetworkService`.
- `LocalService`.
- Một local user/service account được cấp quyền hạn chế.
- Một domain account hoặc managed service account theo policy tổ chức.

Mỗi identity có quyền khác nhau với:

- File system: `conf`, `logs`, `temp`, webapps, certificates, diagnostics.
- Network shares và SMB authentication.
- Registry/Windows certificate store.
- Database integrated authentication hoặc domain resources.
- Environment variables cấp ở machine/user/service scope.
- Private keys, truststores và secret provider.

**Environment/working directory của user đang đăng nhập không nên được coi là environment của service.** Đặc biệt, các mapped drive như `Z:\` thường là tài nguyên của interactive logon session và có thể **không tồn tại** cho service account.

## 16. `CATALINA_HOME` và `CATALINA_BASE` khi chạy service

Tomcat phân biệt:

| Giá trị | Vai trò | Ví dụ minh họa |
|---|---|---|
| `CATALINA_HOME` | Thư mục binaries/libraries chung của Tomcat installation | `C:\Apps\Tomcat10` |
| `CATALINA_BASE` | Thư mục instance-specific config/logs/temp/webapps/work | `C:\TomcatInstances\orders` |
| `catalina.home` | Java system property tương ứng với home | Thường do launcher/wrapper thiết lập |
| `catalina.base` | Java system property tương ứng với base | Thường do launcher/wrapper thiết lập |

Hai instances có thể **dùng chung một installation home** nhưng nên có base directories, service names, ports và permissions riêng.

Không tạo hai services với **cùng `CATALINA_BASE`** rồi để cả hai ghi cùng `logs`, `work` và temp trong lúc chạy, nếu kiến trúc không được thiết kế/chứng minh an toàn. Các Context, Connector, JMX ObjectName và classloader/resource paths cũng có thể đụng nhau.

Khi sửa `CATALINA_BASE`, cần kiểm tra classpath, logging config, temp dir, `conf/server.xml` và thư mục deploy thực. Một service không tự đọc configuration của folder bạn đang mở trong Explorer.

## 17. Mô hình multi-instance trên một Windows host

```mermaid
flowchart TB
    SCM[Windows SCM] --> S1[Service: OrdersTomcat]
    SCM --> S2[Service: CatalogTomcat]
    S1 --> J1[JVM 1 - Catalina Base A]
    S2 --> J2[JVM 2 - Catalina Base B]
    J1 --> H[Shared Tomcat installation HOME nếu version tương thích]
    J2 --> H
    J1 --> P1[Connector 8081 / logs A / work A]
    J2 --> P2[Connector 8082 / logs B / work B]
```

Checklist riêng cho mỗi instance:

1. Unique service name/display name.
2. Unique Connector port (và shutdown/JMX ports nếu bật).
3. Unique `CATALINA_BASE`.
4. Logs/temp/work path độc lập.
5. JVM memory budget theo tổng số JVM và RAM vật lý.
6. Service account/quyền file được kiểm tra.
7. Log/metrics labels phân biệt service và PID.
8. Database pool connections được tính tổng trên các instances.

Hai JVM trên cùng Windows host tăng mức cách ly tiến trình, **không loại bỏ failure domain host**.

## 18. Java tab: những trường dễ bị hiểu sai

Một trang Java configuration trong wrapper GUI thường có các trường ý nghĩa như sau:

| Trường/khái niệm | Vai trò |
|---|---|
| Java Virtual Machine | Đường dẫn tới `jvm.dll` hoặc chế độ auto tương ứng |
| Java Classpath | JAR/classes phục vụ bootstrap khi wrapper dùng JVM mode |
| Java Options | Các JVM flags/system properties truyền tới JVM |
| Java 9 Options | Các options dành cho Java 9+ khi GUI/wrapper có hỗ trợ |
| Initial memory pool | Heap ban đầu theo option wrapper |
| Maximum memory pool | Heap maximum theo option wrapper |
| Thread stack size | Kích thước Java thread stack theo wrapper/JVM semantics |

Các trường thường tương ứng với nhóm option như `--Jvm`, `--Classpath`, `--JvmOptions`, `--JvmOptions9`, `--JvmMs`, `--JvmMx` và `--JvmSs`. **Không phải tất cả GUI phiên bản đều có cùng nhãn/đơn vị**; xác minh bản Procrun đi kèm và runtime effective flags trước khi tính toán.

## 19. `--JvmMs`, `--JvmMx` và `--JvmSs`

Các tham số Procrun phổ biến:

- `--JvmMs`: heap ban đầu, thường nhập theo **MB** trong wrapper.
- `--JvmMx`: heap tối đa, thường nhập theo **MB**.
- `--JvmSs`: thread stack size, đơn vị do wrapper version quy định (nhiều triển khai dùng KB).
- `--JvmOptions`: danh sách JVM options.
- `--JvmOptions9`: options áp cho Java 9+ theo khả năng wrapper.

Đừng nhầm `--JvmMx=2048` với `-Xmx2048m` về **cú pháp**. Cùng hướng tới giới hạn heap, nhưng một cái là Procrun parameter lưu trong service, một cái là Java VM option. 

**Tránh cấu hình hai nguồn trái nhau**: ví dụ Java tab Maximum memory pool đặt 2.048 MB còn Java Options lại có `-Xmx4096m`. JVM có thể xử lý duplicate options theo thứ tự riêng hoặc wrapper có normalization; kết quả không nên bị đoán từ GUI. Chọn **một owner cho heap limit**, kiểm tra hiệu lực trên PID.

## 20. Vì sao `-Xmx` không bằng giới hạn RAM của service?

Một JVM Tomcat có nhiều vùng ngoài Java heap:

- Metaspace/class metadata.
- Direct/native buffers của NIO/TLS.
- Platform thread stacks.
- JIT Code Cache.
- GC bookkeeping và JVM internal allocations.
- JNI/native libraries, mapped files và file buffers.
- Network socket/OS buffers và bộ nhớ liên quan.

Ví dụ một Windows VM cấp 4 GiB RAM cho một workload Tomcat không nên mặc định dùng `-Xmx4g` rồi mong hệ thống còn đủ native memory/Windows services khác.

Một ngân sách sơ bộ có thể là:

```text
Total process memory / headroom >=
    expected Java heap high-water mark
  + Metaspace and class metadata
  + direct buffers and native TLS
  + platform thread stacks
  + Code Cache / GC / JNI
  + safe margin for workload bursts
```

Phải kiểm tra **process working set/private bytes, JVM memory pools và tổng bộ nhớ host**. Windows Working Set, Commit Size và JVM committed/used là các khái niệm khác nhau; không cộng mọi số từ dashboard như thể cùng loại tài nguyên.

## 21. Chọn JVM version và kiến trúc đúng với Tomcat

Trước khi đổi Java Virtual Machine path:

1. Xác định Tomcat release đang cài, các requirement của Java baseline.
2. Xác định wrapper binary là x64 hay x86, tương ứng JVM architecture.
3. Chọn bản JDK/JRE runtime được tổ chức phê duyệt.
4. Kiểm tra `jvm.dll` tồn tại và service account có quyền đọc.
5. Kiểm tra các Java options/GC flags đã còn được hỗ trợ trong Java mới hay chưa.
6. Kiểm tra JDBC drivers, TLS providers, JNDI, Servlet/Jakarta API compatibility.
7. Kiểm thử startup/HTTP/HTTPS/stop trên staging với exact service wrapper.
8. Có rollback JVM path và options trước khi chuyển production.

Khi nâng từ Java 8 sang Java 17/21, một số option logging/GC đã đổi hoặc bị loại bỏ. **Một flag JVM không hợp lệ có thể làm service thất bại trước khi Tomcat ghi bất kỳ catalina log nào.**

## 22. 32-bit wrapper và 64-bit JVM không tương thích

Một lỗi khá điển hình sau nâng JDK:

```text
Procrun service executable: 32-bit
JVM DLL selected:          64-bit
Result: JVM cannot be loaded into the wrapper process
```

Trong `jvm` mode, native DLL phải có kiến trúc phù hợp với process wrapper. Trường hợp này không phải lỗi Servlet hoặc cấu hình `server.xml`.

Các bước:

- Kiểm tra bản Windows wrapper thực tế.
- Kiểm tra kiến trúc JDK/JVM DLL.
- Xem Procrun wrapper stderr/log nếu load JVM thất bại.
- Cài lại/thay wrapper bằng bản phù hợp qua quy trình triển khai.
- Không “sửa” bằng cách copy `jvm.dll` từ máy khác vào thư mục tùy ý.

Nếu dùng Java executable mode, ràng buộc child process khác nhưng vẫn phải đảm bảo JDK version, executable path và classpath.

## 23. Java Options thường gặp trong Tomcat service

Những system properties tiêu biểu (phải kiểm tra với installation thực):

```text
-Dcatalina.home=C:\Apps\Tomcat10
-Dcatalina.base=C:\TomcatInstances\orders
-Djava.io.tmpdir=C:\TomcatInstances\orders\temp
-Djava.util.logging.config.file=C:\TomcatInstances\orders\conf\logging.properties
-Djava.util.logging.manager=org.apache.juli.ClassLoaderLogManager
-Duser.timezone=UTC
```

Giải thích:

| Property | Tác dụng |
|---|---|
| `catalina.home` | Chỉ đường đến Tomcat libraries/binaries |
| `catalina.base` | Xác định config/webapps/work/logs cho instance |
| `java.io.tmpdir` | Vị trí tệp tạm Java, liên quan upload/multipart/JVM tools |
| `java.util.logging.config.file` | Cấu hình JULI/JUL logging theo runtime |
| `java.util.logging.manager` | Chỉ định Tomcat JULI LogManager khi setup phù hợp |
| `user.timezone` | JVM timezone default, có thể ảnh hưởng date/time logic |
| `javax.net.ssl.trustStore` | JVM truststore cho một số TLS clients |
| `javax.net.ssl.trustStoreType` | Loại truststore tương ứng |

Không ghi `-Djavax.net.ssl.trustStorePassword=...` chứa password thật vào ticket hoặc một CLI sample công khai. Nhiều Java system properties có thể được đọc qua runtime management APIs; coi chúng là dữ liệu nhạy cảm nếu chứa secrets.

Với service do installer tạo, **đừng xóa nguyên danh sách Java Options hiện có rồi dán lại block ví dụ**: có thể vô tình bỏ `catalina.base` hoặc logging manager khiến startup hỏng.

## 24. Đặt Java Options trong GUI khác chỉnh file shell

Với Procrun GUI, mục Java Options có thể là danh sách một dòng cho mỗi option, ví dụ:

```text
-Duser.timezone=UTC
-XX:+HeapDumpOnOutOfMemoryError
-XX:HeapDumpPath=C:\TomcatInstances\orders\diagnostics
```

Đây là các option **bổ sung** cho service cụ thể. Không mặc định thay toàn bộ options đang có.

Quy trình có thể kiểm soát:

1. Mở đúng service name trong editor.
2. Sao lưu/ghi nhận cấu hình hiệu lực trước thay đổi, có kiểm soát secrets.
3. Đặt một nhóm options nhỏ và đúng syntax.
4. Apply/save, ghi revision hoặc change ticket.
5. Restart service trong maintenance window hoặc qua HA node drain.
6. Đọc effective VM flags/JMX và kiểm tra app health.
7. Rollback nếu Java exception, GC/latency hoặc resource pressure bất thường.

**Chỉ đổi trên GUI không phải hot reconfiguration của JVM đang chạy.** Những flag như heap, GC hoặc Java home chủ yếu có hiệu lực khi process được tạo lại.

## 25. JVM flags phụ thuộc JDK version

Một số nhóm ví dụ:

| Nhóm | Ví dụ | Ghi chú |
|---|---|---|
| Heap | `-Xms512m`, `-Xmx2048m` | Tương tác với wrapper memory fields |
| Stack | `-Xss1m` | Cần kiểm tra thread count/StackOverflowError |
| Direct memory | `-XX:MaxDirectMemorySize=384m` | Không giới hạn mọi native allocation |
| Heap dump | `-XX:+HeapDumpOnOutOfMemoryError` | Có thể tạo file lớn/nhạy cảm |
| Heap dump path | `-XX:HeapDumpPath=...` | Thư mục phải writable và đủ dung lượng |
| GC logging JDK 9+ | `-Xlog:gc*:file=...` | Syntax unified logging, không dùng nguyên xi cho Java 8 |
| JMX RMI | `-Dcom.sun.management.jmxremote...` | Cần xác thực/TLS/ACL nếu remote |
| System properties | `-Duser.timezone=UTC` | Ảnh hưởng runtime application |

**Không ép một bộ GC flags lấy từ Java 8 vào Java 17 mà không test.** Các option như `-XX:+UseConcMarkSweepGC` đã không còn phù hợp trên các JDK mới. Một số flag có thể làm JVM exit ngay lúc start; dấu vết đầu tiên nằm ở wrapper stderr chứ chưa chắc ở Tomcat logs.

## 26. GC log trên Windows cần đường dẫn được phép ghi

Ví dụ Java 17+:

```text
-Xlog:gc*:file=C:\TomcatInstances\orders\logs\gc.log:time,uptime,level,tags:filecount=5,filesize=20M
```

Trước khi bật:

1. Xác minh cú pháp `-Xlog` theo JDK version.
2. Service account có quyền tạo/ghi file trong `logs`.
3. Thư mục tồn tại lúc JVM khởi động, không chỉ khi một admin đăng nhập.
4. GC logging có rotation, quota/retention và collector phù hợp.
5. Agent theo dõi logs không đọc nhầm dữ liệu nhạy cảm.
6. Disk/volume có đủ không gian trong traffic burst.
7. Sau restart, file được tạo và có record GC như dự kiến.

Nếu file path sai hoặc không writable, JVM có thể lỗi khi khởi động logging. Không nhầm một lỗi native `-Xlog` với `logging.properties`/JULI của Tomcat.

## 27. Heap dump và thư mục diagnostics

Ví dụ:

```text
-XX:+HeapDumpOnOutOfMemoryError
-XX:HeapDumpPath=C:\TomcatInstances\orders\diagnostics
-XX:ErrorFile=C:\TomcatInstances\orders\diagnostics\hs_err_pid%p.log
```

**Không dùng các option này mà không có disk budget/ACL.**

- Heap dump có thể gần bằng live heap hoặc lớn hơn dự kiến theo công cụ/JVM.
- Heap dump chứa request/session/user/token và những object Java nhạy cảm.
- Fatal JVM log như `hs_err_pid...` không được đảm bảo xuất hiện với mọi `OutOfMemoryError`.
- Windows service account cần quyền ghi folder.
- Các tệp dump có thể ảnh hưởng disk dùng chung, antivirus scan hoặc backup retention.

Cần lựa chọn storage có quota, quyền truy cập hạn chế và quy trình xóa sau phân tích. Heap dump chỉ giúp điều tra **heap objects**, không bao quát toàn bộ direct/native memory của Tomcat/JVM.

## 28. Mục Logging trong Procrun và JULI là hai tầng khác nhau

Tomcat service có thể sinh nhiều nguồn log:

| Nguồn | Nội dung điển hình |
|---|---|
| **Windows SCM/Event Viewer** | Service start/stop/failure, một số event của wrapper/OS |
| **Procrun wrapper log** | JVM load, wrapper start/stop, service initialization errors |
| **Procrun stdout/stderr** | Output của JVM/Bootstrap và một phần exception tùy cấu hình |
| **Tomcat JULI logs** | Catalina/Host/Context lifecycle, container messages |
| **Application logs** | Business errors, framework startup, request correlation |
| **Access logs** | HTTP access/status/latency khi Valve/config tương ứng được bật |
| **GC logs** | GC phases/pauses theo JVM flags |
| **JFR/heap dump** | Diagnostics chuyên sâu khi được chủ động cấu hình/thu thập |

Một service có thể không có terminal console. Nếu chỉ xem `logs/catalina.yyyy-mm-dd.log` và không thấy gì, chưa đủ kết luận JVM đã khởi động: có thể nó thất bại **trước giai đoạn logging Tomcat**.

Đường dẫn/tên file Procrun thay đổi theo wrapper configuration, service name và phiên bản. Hãy kiểm tra tab **Logging** thay vì đoán tên file.

## 29. Mẫu vòng đời log khi JVM không start được

```mermaid
flowchart TD
    S[SCM starts service] --> W[Procrun begins]
    W --> J{JVM DLL and Java options valid?}
    J -->|No| E[Wrapper stderr/Event Viewer; no Catalina log yet]
    J -->|Yes| B[Tomcat Bootstrap]
    B --> C{Configuration and permissions valid?}
    C -->|No| L[JULI/Bootstrap or wrapper error]
    C -->|Yes| H[HTTP Connector starts]
    H --> R[Readiness and application logs]
```

Tư duy điều tra theo thời điểm:

1. Nếu **không thể load JVM**, kiểm tra binary architecture, DLL path, JDK flags.
2. Nếu **Tomcat Bootstrap chạy rồi lỗi**, kiểm tra `CATALINA_BASE`, `server.xml`, JULI config, classpath.
3. Nếu **Context deploy lỗi**, kiểm tra WAR, Servlet/Jakarta version, JDBC/JNDI, permissions.
4. Nếu **service Running nhưng HTTP fail**, kiểm tra Listener/Connector, port, firewall, app readiness.
5. Nếu **chỉ production/reboot mới fail**, đối chiếu service identity, env, network shares, dependencies và startup ordering.

## 30. Windows Event Viewer và Service Control Manager events

Quan sát service events qua Event Viewer: **Windows Logs → System**, lọc nguồn liên quan Service Control Manager. Những sự kiện có thể mô tả start/stop, crash hoặc timeout, nhưng **không nhất thiết bao gồm Java stack trace**.

Ví dụ PowerShell quan sát có giới hạn:

```powershell
Get-WinEvent -FilterHashtable @{
    LogName = 'System'
    ProviderName = 'Service Control Manager'
    StartTime = (Get-Date).AddHours(-2)
} -MaxEvents 50 |
    Select-Object TimeCreated, Id, LevelDisplayName, Message
```

Lưu ý:

- Cần quyền đọc Event Log theo policy.
- Provider name và event IDs thay đổi theo lỗi/Windows version.
- Giữ phạm vi thời gian hẹp để tránh output quá lớn.
- Message có thể chứa path/service identity nhạy cảm.
- Đối chiếu cùng timestamp với Procrun/JULI logs, không suy kết luận từ một event đơn lẻ.

Nếu service wrapper không start được JVM, Event Viewer/Procrun logging có thể là nơi có dấu vết hữu ích đầu tiên.

## 31. Lỗi Windows Service 1053 và 1067

Hai thông báo thường gặp khi start service:

**Error 1053:** Service không phản hồi yêu cầu start/control kịp thời theo SCM expectations. Có thể liên quan startup quá chậm, bị kẹt, process initialization hoặc wrapper không phản hồi đúng giao thức.

**Error 1067:** Process/service bị chấm dứt bất ngờ; có thể do JVM crash, lỗi classpath/options, port bind, cấu hình Tomcat, native library hoặc exception nghiêm trọng.

Đây là **mã lỗi Windows ở tầng service**, không chỉ ra chính xác root cause Java.

Quy trình:

1. Đọc SCM events và thời điểm.
2. Đọc Procrun wrapper log/stdout/stderr.
3. Kiểm tra JVM path/architecture/flags.
4. Kiểm tra classpath, `catalina.base`, TOMCAT_CONF paths, permissions.
5. Đọc JULI/App logs nếu Bootstrap đã chạy.
6. Kiểm tra port/HTTP readiness nếu service không chết.
7. Chỉ thay một nguyên nhân có bằng chứng, thử lại trên staging.

Không đơn thuần tăng Windows service timeout toàn hệ thống để che một JVM không khởi động vì flag không hợp lệ.

## 32. Service account và nguyên tắc đặc quyền tối thiểu

Không nên dùng quyền Administrator/LocalSystem mặc định cho mọi Tomcat service nếu không cần. Một account vận hành phù hợp thường cần:

- Quyền **Log on as a service**.
- Read/execute Tomcat `bin`/`lib`, JDK `bin` và ứng dụng.
- Read đúng `conf`, keystore/truststore và secrets.
- Write vào **chỉ** các folder cần ghi: `logs`, `temp`, `work`, diagnostics và upload paths.
- Network access tới DB/downstream/proxy đã được phê duyệt.
- Quyền quản lý Windows certificate/private key khi TLS dùng Windows key store.
- Không cần quyền chỉnh registry/system folders ngoài scope.

Một tài khoản ít quyền có thể làm lộ bug mà khi chạy terminal bằng admin không thấy, ví dụ lỗi `AccessDeniedException` đối với `temp` hoặc không đọc được keystore. **Không chữa bằng cách cấp Everyone Full Control** lên cả installation directory.

## 33. Phân quyền NTFS theo thư mục

Một layout tham khảo:

```text
C:\Apps\Tomcat10\
    bin\
    lib\

C:\TomcatInstances\orders\
    conf\
    logs\
    temp\
    work\
    webapps\
    diagnostics\
```

Định hướng ACL:

| Vị trí | Quyền service account điển hình |
|---|---|
| `bin`, `lib` | Read/Execute, không ghi |
| `conf` | Read, hạn chế sửa |
| Keystores/secrets | Read đúng files cần thiết, hạn chế truy cập |
| `webapps` | Read/Execute; write chỉ nếu cơ chế deploy yêu cầu |
| `logs` | Append/Create/Write theo logging setup |
| `temp`, `work` | Modify theo temp/JSP compilation policy |
| `diagnostics` | Write khi cần tạo dump, hạn chế quyền đọc/retention |
| Upload location | Write theo thiết kế ứng dụng, size/cleanup quotas |

Không tắt inheritance/đổi ACL hàng loạt trên production nếu chưa có backup/change review. Một root directory writable bởi service có thể khiến attacker lợi dụng lỗ hổng ứng dụng để sửa `lib`/`conf` hoặc binary, tăng tác động bảo mật.

## 34. Working directory và relative paths là nguồn lỗi phổ biến

Khi chạy terminal:

```text
Current directory = C:\Apps\Tomcat10\bin
Ứng dụng đọc .\config\settings.yml
=> C:\Apps\Tomcat10\bin\config\settings.yml
```

Khi chạy service, working directory có thể khác, ví dụ thư mục service wrapper thiết lập, Windows system location hoặc một giá trị riêng theo deployment.

Vì vậy:

- Không trông chờ đường dẫn `.\config\...` trong ứng dụng production.
- Dùng `catalina.base` hoặc application config directory đã xác định.
- Dùng absolute paths cho truststores, logs, heap dumps và certs.
- Kiểm tra file permissions dưới service identity.
- Tránh phụ thuộc user profile của administrator đang đăng nhập.
- Không dùng mapped drive `Z:\` nếu service chưa có logon session/map phù hợp.

Dữ liệu nghiệp vụ không nên được viết vào `CATALINA_HOME\bin` chỉ vì đó là current directory của debug session.

## 35. Đường dẫn Windows có khoảng trắng và dấu chấm phẩy

Ví dụ Java home:

```text
C:\Program Files\Eclipse Adoptium\jdk-17.0.x\bin\server\jvm.dll
```

Khi truyền qua Windows Command Prompt, PowerShell, Procrun hoặc registry-backed config, quoting/escaping có thể khác nhau. Cần phân biệt:

- Shell quoting cho khoảng trắng.
- Cách Procrun parse lists/option values.
- Dấu `;` thường xuất hiện trong Java classpath.
- Dấu `\` trong Windows paths.
- Dấu `:` trong URL hoặc `-Xlog` output specification.
- Biến môi trường `%NAME%` của CMD và `$env:NAME` của PowerShell.

**Đừng copy syntax nối `++JvmOptions` có separators từ ví dụ một phiên bản bất kỳ mà không thử trên đúng wrapper release.** Với nhiều options, GUI Java tab thường dễ review hơn; nếu dùng CLI/IaC phải test round-trip/readback để đảm bảo không bị split sai.

## 36. Java classpath của Windows service

Khi dùng Procrun JVM mode, Tomcat Bootstrap cần tìm được các JAR thích hợp. Bản Tomcat service setup thường đã điền classpath tương ứng, có thể liên quan `bootstrap.jar` và `tomcat-juli.jar` theo packaging/version.

Không xóa hoặc thay classpath chỉ vì ứng dụng WAR muốn thêm JDBC library. Các quyết định classloading của Tomcat vẫn có ranh giới:

- Tomcat common/container libraries.
- Webapp libraries trong `WEB-INF/lib`.
- JNDI resource factories và JDBC drivers theo classloader phù hợp.
- Java modules/native libraries/JNI có thể phụ thuộc JDK properties.

Lỗi `ClassNotFoundException` ở Bootstrap khác lỗi một Servlet class thiếu library trong WAR. Cần xác định lớp nào đang khởi tạo class, classloader nào chịu trách nhiệm và phạm vi dependency.

## 37. Service và cấu hình `server.xml` có quan hệ ra sao?

Procrun quản lý **tiến trình/JVM**. Tomcat đọc configuration từ `catalina.base` (chẳng hạn `conf/server.xml`) để biết:

- HTTP/HTTPS Connector ports, bind address và protocol.
- Executor thread pool, limits và timeouts.
- Engine/Host, webapp deployment behavior.
- JNDI Global Resources.
- TLS Connector/keystore ở mức Tomcat.
- Session/cluster/Valve configuration liên quan.

Phân biệt:

| Muốn đổi | Nơi thường đổi |
|---|---|
| `-Xmx`, `-Xms`, GC flags | Procrun Java tab/JVM settings của service |
| JDK/JVM được dùng | Procrun Java Virtual Machine/Java Home |
| HTTP/HTTPS port | `conf/server.xml` hoặc cơ chế Tomcat config tương ứng |
| Connector `maxThreads` | `server.xml` Connector hoặc shared Executor |
| App DataSource | Context/JNDI resource hoặc application config |
| Service start type/account | Windows SCM/Services/Procrun log-on |
| Windows firewall | Firewall/OS/network policy |
| WAR business property | App config/secret provider |

Chỉnh `-Dserver.port=9090` như kiểu Spring Boot **không mặc định thay port của external Tomcat**. External Tomcat Connector vẫn dựa trên config container.

## 38. JVM system properties ảnh hưởng TLS nhưng không thay Connector TLS config

Ví dụ JVM options có thể ảnh hưởng outbound HTTPS trust:

```text
-Djavax.net.ssl.trustStore=C:\TomcatInstances\orders\conf\client-truststore.p12
-Djavax.net.ssl.trustStoreType=PKCS12
```

Chúng liên quan JVM TLS client/JSSE trust behavior phù hợp implementation, không tự bật TLS listener 8443 cho Tomcat.

Ngược lại, để phục vụ HTTPS **inbound** trên Tomcat, cần cấu hình Connector/SSLHostConfig/Certificate theo Tomcat version, hoặc terminate TLS tại reverse proxy.

Nguy cơ thường gặp:

- Java tab chọn JDK khác, truststore mặc định đổi.
- Service account không đọc được private key/truststore.
- Đường dẫn tương đối đúng trong console nhưng sai trong service.
- Password bị lưu trong Java Options/process inspection.
- Proxy gửi forwarded headers không được Tomcat tin đúng ranh giới.

Kiểm tra handshake và certificate chain trên staging trước khi rollout.

## 39. Chọn timezone, encoding và locale cho service

Một số JVM/app settings ảnh hưởng dữ liệu:

- `-Duser.timezone=UTC` hoặc timezone nghiệp vụ phù hợp.
- Java default locale và cách format dates/numbers.
- Encoding của log/file và console output.
- Charset configuration khi Servlet request/response.
- Database/JDBC timezone/session settings.

Dịch vụ chạy dưới service account khác có thể nhận OS locale và environment khác tài khoản developer.

Tuy vậy, không mặc định đặt `-Dfile.encoding=UTF-8` có cùng hiệu lực/được hỗ trợ giống nhau trên mọi JDK. Java 18+ mặc định UTF-8 trong nhiều tình huống theo JEP 400, nhưng encoding behavior của native integrations/console vẫn có nuance. Ưu tiên **explicit UTF-8** khi đọc/ghi files và thiết kế time handling bằng `java.time`.

Thay timezone hoặc encoding là thay đổi nghiệp vụ có thể ảnh hưởng dữ liệu persisted; cần regression tests.

## 40. JMX và giám sát JVM của tiến trình dịch vụ

Một Tomcat Windows service có thể công bố JMX MBeans:

- `java.lang:type=Runtime`: runtime và uptime.
- `java.lang:type=Memory`: heap/non-heap.
- `java.lang:type=Threading`: thread counts.
- `java.lang:type=GarbageCollector,name=*`: GC metrics.
- `Catalina:type=ThreadPool,*`: busy/current threads.
- `Catalina:type=GlobalRequestProcessor,*`: request/error/bytes totals.
- `Catalina:type=Manager,*`: session metrics.

Cần đối chiếu **PID service** với JMX target; một host có thể chạy nhiều JVM.

Remote JMX RMI mở bề mặt quản trị, không phải chỉ metrics read-only. Nếu cần thu Prometheus metrics, cân nhắc exporter/agent nội bộ hoặc monitoring collector được bảo vệ thay vì bật JMX RMI không auth/TLS ngoài mạng quản trị.

**Mỗi service/JVM là một monitoring target riêng**, không scrape qua load balancer ngẫu nhiên.

## 41. Kiểm tra PID và JVM flags hiệu lực

Nếu có JDK tools và quyền attach tương ứng, có thể sử dụng:

```bat
REM PID 12345 chỉ là ví dụ. Lấy PID của đúng service trước.
jcmd 12345 VM.flags
jcmd 12345 VM.command_line
jcmd 12345 GC.heap_info
```

Giới hạn và lưu ý:

- Nếu wrapper chạy JVM trong `tomcat10.exe`, tên process không nhất thiết là `java.exe`.
- Khả năng attach phụ thuộc JDK/runtime, security policy và Windows identity/quyền.
- `VM.command_line` và `VM.system_properties` có thể chứa paths và secrets; phải redact.
- Java launcher flags có thể được chuyển qua wrapper options, vì vậy không dùng `java -version` trên terminal làm bằng chứng thay cho PID.
- Nếu `jcmd` không attach được, dùng JMX runtime metadata, service configuration, startup logs và OS process info thích hợp.

Để xác minh heap: so Java tab memory fields với `MaxHeapSize`/`HeapMemoryUsage.max` thực tế. Đừng chỉ thấy một dòng `-Xmx` trong registry rồi kết luận đó là option JVM cuối cùng đã dùng.

## 42. Trường hợp thiếu `jcmd` hoặc JVM attach bị từ chối

Một Windows service có thể chạy với JRE/runtime image thiếu đầy đủ JDK command-line tools; hoặc user đang chạy `jcmd` không có quyền attach vào tiến trình service.

Hướng xử lý:

1. Chọn JDK diagnostics đã được tổ chức phê duyệt và tương thích process.
2. Xác định PID đang chạy Tomcat.
3. Kiểm tra user/group policy/privilege ở OS.
4. Kiểm tra JVM flag/security restriction đối với attach.
5. Chọn JMX/metrics hoặc startup logs làm phương án quan sát an toàn.
6. Không thay service account thành Administrator chỉ để chạy diagnostics thường xuyên.
7. Không bật remote JMX insecure để “chữa” việc thiếu local attach.

Nếu chạy nhiều instances trên host, cẩn thận vì câu lệnh dùng nhầm PID có thể làm dump/trace một ứng dụng khác.

## 43. Service lifecycle khi nâng Java hoặc thay heap size

Một thay đổi như chuyển JDK 17 → 21 hoặc tăng heap:

```mermaid
flowchart LR
    A[Inventory service and runtime] --> B[Backup current config]
    B --> C[Validate compatibility and resources]
    C --> D[Apply wrapper Java options]
    D --> E[Drain node / maintenance]
    E --> F[Stop and start service]
    F --> G[Verify PID, JVM and HTTP readiness]
    G --> H[Observe GC / p95 / errors]
    H --> I[Keep change or rollback]
```

Không thay JVM version trực tiếp trên tất cả Windows nodes cùng lúc. Khi có nhiều Tomcat servers sau proxy:

1. Rút một node khỏi load balancer.
2. Chờ request đang xử lý hoàn tất trong deadline.
3. Stop service.
4. Update JVM path/options.
5. Start service.
6. Xác minh Servlet/Context/readiness và JVM flags.
7. Đưa node trở lại pool.
8. Lặp trên node kế tiếp nếu canary đạt.

Với standalone single-instance service, cần maintenance/downtime plan. **SCM Running không đủ cho bước đưa node lại vào LB.**

## 44. Service start và stop bằng PowerShell

Với quyền phù hợp:

```powershell
# Ví dụ chỉ dùng sau khi xác nhận service name và change window.
Get-Service -Name 'OrdersTomcat'

Start-Service -Name 'OrdersTomcat'

# Dừng khi đã rút traffic/đánh giá impact:
# Stop-Service -Name 'OrdersTomcat'
```

Hoặc:

```bat
sc.exe query OrdersTomcat
REM sc.exe start OrdersTomcat
REM sc.exe stop OrdersTomcat
```

Các lệnh `start`/`stop` không tự bảo đảm HTTP in-flight requests được phục vụ hết. Hãy kiểm tra exit/stop time và behavior của Tomcat/app.

Không dùng `taskkill /F` thay graceful stop trừ khi có một **recovery procedure** rõ và chấp nhận mất request/dữ liệu đang xử lý.

## 45. SCM Automatic, Delayed Start và dependencies

Một service có thể được cấu hình:

- Automatic: khởi động khi hệ thống boot.
- Automatic (Delayed Start): hoãn một phần thời gian so với các services automatic.
- Manual: chỉ chạy khi được gọi hoặc bởi dependency.
- Disabled: SCM không cho start theo cấu hình.
- Dependencies: SCM có thể yêu cầu những services cụ thể đã khởi động trước.

**SCM service dependency không thay thế application readiness/dependency retry.** Ví dụ SQL Server hoặc network interface báo service Running không chứng minh database đã sẵn sàng trả query hoặc DNS đã resolve. Ứng dụng cần timeout, backoff và fail-fast/degraded mode theo chính sách.

Automatic Delayed Start có thể giúp phân tán startup surge, nhưng không sửa một JDBC URL sai hoặc certificate hết hạn. Đặt delay có thể chỉ che vấn đề trong một số lần reboot.

## 46. Recovery options: restart service không phải chữa nguyên nhân

Windows SCM hỗ trợ recovery policy khi service thất bại, ví dụ restart theo lịch hoặc chạy hành động quản trị. Nên thiết kế:

1. Khi nào được tự restart, và có backoff hay giới hạn tần suất.
2. Service có làm mất HttpSession trong RAM khi restart không.
3. Startup có chạy migrations/jobs hoặc giữ database locks không.
4. JVM crash có thể tạo crash-loop nếu config sai.
5. Ứng dụng có readiness để proxy loại node đang restart không.
6. Logs/metrics có đủ để điều tra root cause.
7. Thất bại start lặp lại có yêu cầu alert/human intervention không.

Một số loại exit có thể được wrapper/SCM phân loại khác nhau; **cấu hình Recovery không bảo đảm mọi lỗi Java sẽ kích hoạt cùng hành vi**. Phải kiểm thử trên staging bằng lỗi được kiểm soát và quan sát Windows events.

## 47. Windows service và session continuity

Khi Tomcat chạy như Windows Service, việc restart làm dừng cả JVM. Tùy Session Manager và cấu hình:

- In-memory HttpSessions có thể mất.
- Persistent session serialization/restore có thể hoạt động theo config tương ứng nhưng không phải bảo đảm của mọi deployment.
- WebSocket connections bị đóng, client cần reconnect.
- Background jobs và request đang xử lý cần dừng/khôi phục đúng.
- JDBC pool phải shutdown, tránh giữ network connections.

Nếu triển khai nhiều Windows service instances sau một load balancer, cần lựa chọn sticky sessions/replication/external session store hoặc ứng dụng stateless. Một số Tomcat cluster features có thể hỗ trợ replication nhưng đòi hỏi setup, network, serialization và version compatibility; chúng không tự có chỉ vì cả hai đều chạy dưới SCM.

## 48. JVM options khi chạy nhiều Windows services trên cùng host

Giả sử có hai instances:

```text
OrdersTomcat: max heap 2048 MB
CatalogTomcat: max heap 2048 MB

Nominal heap caps sum: 4096 MB
Actual host memory needed: > 4096 MB when
  native, Metaspace, direct buffers, thread stacks,
  Windows OS, filesystem cache and agents are included.
```

Vì thế cần:

- Xác định working set/private bytes của **từng service process**.
- Tính tổng native/heap budgets và OS headroom.
- Kiểm tra số Tomcat worker threads/active connections.
- Quan sát commit charge, paging/pagefile pressure và disk I/O.
- Không chỉ dựa vào tổng max heap rồi cấp RAM đúng bằng đó.
- Phân biệt resource bottleneck của service A và B.
- Xem Windows host failure vẫn làm chết cả hai services.

Khi một node có nhiều JVM và nhiều WAR, một memory leak ở JVM A có thể gây paging ảnh hưởng JVM B dù B vẫn có heap trống.

## 49. File lock, antivirus và Windows-specific IO

Trên Windows, một số file/JAR có thể bị giữ lock khi runtime, antivirus hoặc backup software quét. Trong quá trình upgrade:

- Stop service rồi xác nhận process cũ đã thoát trước khi thay binaries.
- Không ghi đè live `tomcat10.exe`/JARs nếu installer/AV còn giữ handles.
- Đảm bảo `logs`/`work`/`temp` có dung lượng và quyền đúng.
- Xem xét antivirus scanning exclusions **chỉ theo chính sách an ninh**, không tắt bảo vệ tùy tiện.
- Kiểm tra file path length/encoding/case semantics với third-party libraries.
- Dọn stale temporary files theo runbook, không xóa toàn bộ work directory khi service đang phục vụ.

Một startup sau reboot mà lỗi `AccessDenied` khác với lỗi Java heap. Đọc wrapper/OS logs và NTFS ACL trước khi tăng JVM memory.

## 50. Environment truyền vào Procrun và các biến `PR_*`

Apache Commons Daemon Procrun có cơ chế dùng environment variables tiền tố `PR_` để tác động một số command parameters khi gọi wrapper, tùy version và option được hỗ trợ. Ví dụ về mặt ý tưởng, `PR_JVM` có thể được dùng để điều khiển thông số JVM trong một lần gọi Procrun.

Cần phân biệt:

1. **Environment của shell khi install/update** wrapper.
2. **Registry-backed service configuration** được lưu.
3. **Environment mà SCM cấp khi service process được start**.
4. **JVM system properties** truyền cho Catalina.
5. **Application-level environment/config** do WAR đọc.

Không coi việc thay `PR_*` trong PowerShell hiện tại sẽ tự thay một Windows Service đang chạy hoặc đã đăng ký trước đó. Dùng tooling/version contract phù hợp, update cấu hình được lưu và kiểm tra lại.

Tránh dùng `PR_*` để truyền secrets vào các lệnh có thể bị log hoặc lưu trong history nếu không có cách bảo vệ được phê duyệt.

## 51. Registry-backed service settings: quan sát, không sửa tay tùy tiện

Procrun thường lưu cấu hình service dưới khu vực Windows Registry liên quan service wrapper. Vị trí cụ thể có thể phụ thuộc bản distribution/architecture, ví dụ các registry keys trong nhánh **Apache Software Foundation / Procrun** cùng service name.

Khuyến nghị:

- Sử dụng `tomcat10w.exe` hoặc Procrun update command để sửa thay vì editing raw Registry values.
- Sao lưu đúng cấu hình trước khi thay đổi.
- Giới hạn quyền đọc/ghi, đặc biệt khi các Java options chứa nhạy cảm.
- Kiểm tra khác biệt 32-bit/64-bit registry views nếu gặp mismatch.
- Không sửa service settings bằng một deployment script không idempotent.
- Dùng output sanitized từ wrapper hoặc GUI để review; sau restart vẫn phải đọc **effective JVM state**.

Registry có thể chứa password/secret hoặc môi trường được truyền vào service. Không export nguyên nhánh Registry ra ticket/chat ngoài phạm vi cho phép.

## 52. Bảo mật JMX remote trong Windows Service

Nếu bật remote JMX:

- RMI registry port và RMI server port có thể cần cấu hình firewall riêng.
- `java.rmi.server.hostname` phải được client truy cập và tin cậy.
- Bật authentication, least privilege và TLS theo chính sách.
- Không mở JMX listener public với `authenticate=false`/`ssl=false`.
- Bảo vệ password/access files theo filesystem ACL.
- Lưu credentials trong secret provider/quy trình rotation thay vì tài liệu công khai.
- Không cho phép remote operations thay đổi lifecycle nếu monitoring chỉ cần đọc.

JMX không phải chỉ metrics: MBeans có thể có **operations** quản trị. Với nhu cầu Prometheus, một local JMX exporter/collector bảo vệ bằng mạng hoặc cơ chế khác thường giảm nhu cầu expose RMI.

Thay JVM JMX options trong Procrun cần restart service; việc port RMI reachable không đồng nghĩa mọi kết nối remote sẽ hoạt động qua NAT/firewall.

## 53. Monitoring theo Windows Service và Tomcat

Một dashboard production nên có cả:

| Tầng | Chỉ số |
|---|---|
| Windows SCM | Service state, unexpected stop/restart, startup failures |
| Windows process | PID, CPU, Working Set, private bytes, threads, handles |
| JVM | Heap/Metaspace, GC duration/count, class loading, thread count |
| Tomcat Connector | Request rate, busy threads, max threads, connections |
| Tomcat Context | Active sessions, reload/redeploy state |
| JDBC pool | Active/idle/pending, acquire latency |
| Proxy | Backend connect/read latency, 5xx, retries, healthy nodes |
| Application | p95/p99, error rate, business SLO, queue depth |
| Disk/logging | Free space, diagnostic dump sizes, log write errors |
| Security | Service account/ACL drift, certificate expiry, JDK patch status |

Không chỉ alert "service = Running". Có thể service vẫn Running nhưng `/orders/health` trả 503, database pool cạn hoặc Connector không bind đúng địa chỉ.

Cần correlation theo service name, PID, Tomcat version, Java version, configuration revision và instance identity để phát hiện một node dùng JVM flags lệch các node khác.

## 54. Runbook: service Running nhưng HTTP không truy cập được

1. Kiểm tra `Get-Service` và `Win32_Service.ProcessId`.
2. Đọc Tomcat startup/JULI logs xem Connector có khởi động hay không.
3. Kiểm tra HTTP/HTTPS port thực đã bind.
4. Dùng `Get-NetTCPConnection` hoặc công cụ OS được phép để xem listeners.
5. Gửi request tới `127.0.0.1:port` nếu Connector bind loopback.
6. Kiểm tra `server.xml` đúng `CATALINA_BASE`.
7. Kiểm tra Windows Firewall/Load Balancer route.
8. Xem application Context startup errors, Servlet/Jakarta dependency và DB/JNDI failures.
9. Kiểm tra TLS protocol/certificate/keystore nếu HTTPS.
10. So sánh probe/URI/path với context path thực của WAR.

Ví dụ quan sát local:

```powershell
Get-NetTCPConnection -State Listen -LocalPort 8080 |
    Select-Object LocalAddress, LocalPort, OwningProcess

Get-CimInstance Win32_Service -Filter "Name='OrdersTomcat'" |
    Select-Object Name, State, ProcessId
```

Nếu `OwningProcess` khác `ProcessId` Tomcat, có thể một process khác đang giữ port. Không tắt firewall hoặc dừng service lạ chỉ để “giải phóng cổng”.

## 55. Runbook: lỗi Java/JVM trước khi Tomcat ghi log

Nếu SCM start fail và `catalina.*.log` không có dòng mới:

1. Kiểm tra Procrun wrapper stderr và logging path.
2. Kiểm tra Windows Event Viewer Service Control Manager.
3. Xác định wrapper binary thực tại `PathName`.
4. Kiểm tra `jvm.dll` tồn tại, architecture phù hợp.
5. Kiểm tra Java version hỗ trợ Tomcat release và flag syntax.
6. Kiểm tra `--JvmOptions` hoặc Java tab có duplicate/invalid flags.
7. Kiểm tra service account có quyền truy cập JDK/bin, `conf`, temp/logs.
8. Kiểm tra classpath/bootstrap JARs theo installation.
9. Nếu cần test console mode, chỉ thực hiện trên staging với đúng paths và không trùng port.
10. Rollback cấu hình JVM gần nhất và xác minh start/readiness.

Đây là tình huống không nên bắt đầu bằng thay `server.xml` hay redeploy WAR, vì Tomcat có thể chưa tới bước load các file đó.

## 56. Runbook: Java heap/GC bất thường sau thay đổi service

Giả sử sau khi thay Maximum memory pool, service hoạt động nhưng p99 latency tăng:

1. Xác nhận JVM PID mới và effective `MaxHeapSize`.
2. Đọc heap used/committed/max và GC logs/JFR nếu có.
3. Đo Windows process working set/private bytes và host paging.
4. Kiểm tra số worker threads, `maxThreads`/Executor và JDBC pool wait.
5. Xác nhận traffic mix/caches/JIT warm-up tương đương baseline.
6. Phân biệt GC overhead, native memory pressure và downstream latency.
7. Nếu tăng heap làm host paging, đánh giá giảm heap hoặc tăng RAM có headroom.
8. Nếu p99 tăng do DB, không tiếp tục tune heap không có bằng chứng.
9. Có thể rollback Java tab/flags và restart node theo maintenance plan.
10. Ghi lại trước/sau: PID, Java version, heap, GC, p95/p99, service restarts.

Mỗi thông số phải được đánh giá trong **tổng năng lực host và hệ thống**, không tối ưu một JVM bằng cách làm thiếu RAM cho OS hoặc service khác.

## 57. Bài lab 1: cài một Tomcat Windows Service riêng

**Chỉ làm trên máy lab/Windows VM được phép**, không thay service production.

1. Chuẩn bị Tomcat Windows package có Procrun và một JDK tương thích.
2. Giải nén vào `C:\Apps\Tomcat10` trong lab.
3. Tạo `CATALINA_BASE` riêng và folders `conf/logs/temp/work/webapps`.
4. Thiết lập service account lab với quyền cần thiết.
5. Kiểm tra `service.bat` của distribution và cài `OrdersTomcat`.
6. Mở Services MMC, ghi service name, display name, account/startup type.
7. Mở `tomcat10w.exe //ES//OrdersTomcat`, xem Java tab và JVM DLL.
8. Đặt max heap vừa phải cho máy lab, lưu config.
9. Start service; kiểm tra PID, logs, HTTP Connector và endpoint lab.
10. Stop service; xác nhận port giải phóng và tiến trình đã thoát.
11. Nếu không còn dùng, gỡ **đúng service lab**, không đụng service khác.

Thực hành cần có snapshot/backup để có thể hoàn nguyên, không cài service chồng lên Tomcat đang phục vụ thật.

## 58. Bài lab 2: `setenv.bat` khác cấu hình Procrun

1. Cài một Tomcat lab service đang start thành công.
2. Ghi Java version/heap effective qua JMX/JDK tools.
3. Tạo hoặc sửa `setenv.bat` với `CATALINA_OPTS` minh họa.
4. **Không** giả định service đọc file này; restart service và đo lại heap.
5. So kết quả với chạy `catalina.bat run` trong terminal lab riêng.
6. Dừng terminal instance, tránh trùng Connector port.
7. Cập nhật giá trị qua **Java tab Procrun** hoặc update mechanism đúng version.
8. Restart service; kiểm tra `MaxHeapSize` mới.
9. Ghi rõ đường cấu hình đã thực sự ảnh hưởng từng launch mode.
10. Khôi phục baseline và loại bỏ các flags thử nghiệm.

Mục tiêu: phân biệt **script environment** với **registered service JVM configuration** bằng quan sát, không chỉ dựa trên lý thuyết.

## 59. Bài lab 3: service identity và NTFS ACL

1. Tạo service account lab có quyền tối thiểu.
2. Cấu hình service chạy với account này, bảo đảm quyền Log on as a service.
3. Cấp read/execute với `bin/lib/conf` và write với `logs/temp/work`.
4. Start service, xác nhận HTTP endpoint bình thường.
5. Trong lab riêng, thử bỏ quyền ghi của `temp` để quan sát lỗi tương ứng.
6. Đọc wrapper/JULI/OS logs; xác định file path và account gây access denied.
7. Hoàn nguyên ACL đúng thay vì cấp Everyone Full Control.
8. Kiểm tra quyền đọc TLS truststore/keystore test nếu có.
9. Thử restart VM lab và xác minh service có thể start không cần interactive login.
10. Ghi lại ACL matrix cần thiết cho deployment.

Không thay ACL trên máy production hoặc trên directory dùng chung nếu chưa có review/backup.

## 60. Bài lab 4: tăng heap và thu GC log đúng JVM

1. Start Tomcat lab service và ghi PID/effective Java version.
2. Ghi `HeapMemoryUsage.max` và current process Working Set.
3. Cấu hình heap maximum qua Java tab, tránh duplicate `-Xmx`.
4. Thêm GC logging hợp lệ với JDK version, chọn directory được phép ghi.
5. Restart service và xác nhận PID thay đổi theo quá trình stop/start.
6. Kiểm tra `MaxHeapSize`, Java version và GC log được tạo.
7. Gửi traffic hợp lệ có giới hạn, theo dõi GC/CPU/latency.
8. Đối chiếu heap max với Working Set và native overhead.
9. Gỡ hoặc reset config khi kết thúc lab.
10. Lưu bản so sánh trước/sau và lý do headroom tổng quan trọng.

Không cố tình kích hoạt OOM trong môi trường dùng chung.

## 61. Bài lab 5: xử lý start failure có kiểm soát

1. Tạo snapshot/backup service lab tốt.
2. Ghi PID, JDK path, Java options và wrapper log path.
3. Đưa **một** option JVM không được version hỗ trợ vào **service lab**.
4. Thử start và ghi Windows Event Viewer/Procrun stderr.
5. Xác nhận Tomcat chưa tới bước Connector/Context nếu JVM fail sớm.
6. Rollback option, start lại và xác minh HTTP health.
7. Thử một port bind conflict trong lab với sự cho phép, quan sát lỗi khác tầng.
8. So hai kết quả: JVM option error vs Tomcat Connector `BindException`.
9. Ghi runbook phân biệt 1053/1067/port conflict.
10. Dọn mọi listener/process test và khôi phục baseline.

Tuyệt đối không dùng production service để tạo lỗi khởi động thử nghiệm.

## 62. Bài lab 6: nâng JVM cho service theo canary

1. Chuẩn bị hai Java runtimes tương thích và đã được phê duyệt trên Windows lab.
2. Chạy Tomcat service trên runtime A, ghi version/flags/health.
3. Kiểm tra application dependencies/JDBC/TLS trên runtime B.
4. Drain service khỏi LB staging nếu có.
5. Stop service và sao lưu cấu hình Procrun.
6. Thay Java Virtual Machine path sang runtime B, không xóa các options cần thiết.
7. Start service và xác nhận actual JVM/runtime A→B đã đổi.
8. Test HTTP/HTTPS, servlet lifecycle, session, logging, metrics và GC.
9. Thử rollback về runtime A bằng config snapshot.
10. Ghi các điều kiện cần trước rollout multi-node production.

Một Java version mới có thể thay đổi GC ergonomics, cipher policies, charset và TLS provider behavior ngay cả khi application code không đổi.

## 63. Quy trình chuẩn khi đổi Java settings của production service

1. **Inventory:** tên Windows service, binary path, wrapper/Tomcat/JDK versions, instance base, account.
2. **Baseline:** PID, health, service state, heap/JVM flags, GC, latency và error rate.
3. **Backup:** lưu cấu hình service/wrapper đã được bảo vệ, quyền ACL và rollback steps.
4. **Risk analysis:** xem memory budget Windows host, JVM compatibility, Java option syntax và TLS/driver compatibility.
5. **Staging reproduction:** test bằng cùng wrapper/service account và Java runtime.
6. **Canary:** chọn một node, rút khỏi LB và chờ drain.
7. **Apply:** thay Java tab/Procrun service settings, ghi change revision.
8. **Restart:** stop/start đúng Windows service, tránh accidental parallel Catalina instance.
9. **Verify:** PID mới, JVM thực, heap max, GC log, active Connector, URL/health.
10. **Observe:** p95/p99, GC, Windows memory, service recovery events và JDBC pool.
11. **Rollout:** lặp theo node có headroom N-1, không restart toàn fleet đồng thời.
12. **Rollback:** dùng snapshots/options cũ nếu startup/metrics bất thường.
13. **Document:** cập nhật runbook và test định kỳ sau Windows reboot.
14. **Review:** xác định phiên bản JDK/Tomcat cần vá và nhịp cập nhật bảo mật.

**Đổi Java runtime/heap hầu như luôn cần JVM process restart.** Một thao tác reload WAR không đổi Java Virtual Machine đã được service wrapper nạp.

## 64. Checklist production

- [ ] Xác định rõ Tomcat chạy bằng Windows Service hay `catalina.bat`.
- [ ] Biết service name khác display name và binary executable.
- [ ] Xác nhận Procrun/Tomcat version và Java/JDK compatibility.
- [ ] Ghi lại `Win32_Service`: `StartName`, `PathName`, `ProcessId`, `StartMode`.
- [ ] Java Virtual Machine path/`jvm.dll` tồn tại và architecture phù hợp.
- [ ] Không dùng `java -version` của terminal làm kết luận về JVM của service.
- [ ] Không mặc định `setenv.bat`/`CATALINA_OPTS` có hiệu lực với Procrun service.
- [ ] Có một owner cho `-Xms/-Xmx` và wrapper memory fields.
- [ ] Đã xác minh heap/GC/runtime flags **trên PID đang nhận request**.
- [ ] `CATALINA_HOME` và `CATALINA_BASE` đúng, không tranh chấp khi multi-instance.
- [ ] `conf/server.xml` đúng base và Connector ports không đụng nhau.
- [ ] Service account least privilege, có Log on as a service.
- [ ] ACL read/execute cho JDK/Tomcat, write cho logs/temp/work/diagnostics.
- [ ] Không phụ thuộc mapped drives/relative paths của admin terminal.
- [ ] JVM options không chứa secrets được log lộ; TLS trust/keystore protected.
- [ ] GC logs và heap dumps có disk quotas, file permissions và retention.
- [ ] Có Windows SCM events, Procrun, JULI và application logs theo correlation.
- [ ] Readiness/health khác với trạng thái SCM Running.
- [ ] Remote JMX (nếu có) được bảo vệ, không bật public unauthenticated RMI.
- [ ] Có monitoring CPU/Working Set/private bytes/threads/handles và JVM heap/GC.
- [ ] Có cảnh báo service crash/restart, HTTP 5xx/p99, JDBC pool và certificate expiry.
- [ ] Service Recovery không tạo crash-loop; đã thử lỗi trên lab.
- [ ] Thay JVM/heap/flags theo staging → canary → rollout → rollback.
- [ ] Không sửa registry wrapper thủ công khi có công cụ service editor/update chính thức.
- [ ] Khi nâng JDK, kiểm tra GC flags/TLS/driver/Javax-Jakarta compatibility.
- [ ] Đã kiểm thử auto-start và permissions sau Windows reboot.
- [ ] Không dùng `taskkill /F` thay graceful stop nếu không có tình huống khẩn cấp.
- [ ] Có runbook phân biệt JVM start error, Connector bind error và app deployment error.

## 65. Câu hỏi tự kiểm tra

1. Windows SCM và Procrun đóng những vai trò khác nhau nào khi khởi động Tomcat?
2. Vì sao `sc.exe query` báo Running nhưng app vẫn có thể chưa ready?
3. Cấu hình `JAVA_OPTS` và `CATALINA_OPTS` trong `setenv.bat` có tự được service dùng không?
4. Tại sao `java -version` trong terminal không đủ để xác định Java của service?
5. Service name và display name khác nhau thế nào?
6. `tomcat10.exe` và `tomcat10w.exe` có vai trò gì?
7. `service.bat install` khác cập nhật Java tab của service đã đăng ký ra sao?
8. Khi nào `jvm.dll` architecture mismatch làm startup thất bại?
9. `--JvmMx` và `-Xmx` thuộc hai kiểu cấu hình nào?
10. Vì sao cần tránh đặt heap max ở hai nguồn mâu thuẫn?
11. Thay Java tab có làm một JVM đang chạy đổi heap ngay không?
12. `CATALINA_BASE` khác `CATALINA_HOME` ở những tài nguyên nào?
13. Hai services dùng chung base directory có thể gây lỗi gì?
14. Nếu một service account không có quyền ghi `temp`, bạn tìm dấu vết ở đâu?
15. Khi JVM không load được, Procrun logs hữu ích hơn JULI logs như thế nào?
16. Windows error 1053/1067 có phải nguyên nhân Java cụ thể không?
17. Vì sao mapped drive của interactive user có thể không tồn tại khi service chạy?
18. Cần đối chiếu những gì khi JVM options gây GC logging startup failure?
19. Tại sao `-Xmx` không được coi là tổng RAM của Tomcat process?
20. JMX và `jcmd` giúp xác nhận effective VM settings theo PID như thế nào?
21. Khi chuyển Java 8 sang JDK mới, vì sao cần kiểm tra legacy GC flags?
22. Java truststore system properties có tự bật HTTPS inbound Connector không?
23. Vì sao phải bảo vệ heap dumps và output `VM.system_properties`?
24. Khi một service restart đột ngột, làm sao phân biệt crash-loop do config sai với tải cao?
25. Làm sao xác định một service Running nhưng port bị process khác chiếm?
26. Khi có nhiều Windows services trên cùng host, memory budget nên tính như thế nào?
27. Service recovery có thay thế session persistence, graceful drain và HA không?
28. Nêu các bước canary thay Java Virtual Machine path mà không restart cả cụm.
29. Trường hợp nào nên rollback Java options thay vì sửa `server.xml`?
30. Vì sao kiểm tra sau reboot quan trọng đối với Windows Service account và môi trường?

## 66. Kết luận

Tomcat chạy trên Windows Service có **hai lớp vận hành**: **SCM/Procrun** quản lý service lifecycle, executable, account và **cấu hình JVM được lưu**, còn **Tomcat** quản lý Connector, Context, Servlet, JNDI và các ứng dụng Java web. Vì vậy, `JAVA_HOME`, `JAVA_OPTS`, `CATALINA_OPTS` và `setenv.bat` trong terminal **không phải bằng chứng** cấu hình thực tế của một service đã cài. Khi thay Java version, heap hoặc GC flags, hãy bắt đầu từ service name và Java tab/Procrun settings, rồi xác minh **đúng PID, đúng JVM và đúng Connector** sau khi restart.

Vận hành production cần thêm **least-privilege account, NTFS ACL, absolute paths, bảo vệ secrets/truststores, nhiều tầng logs, monitoring Windows/JVM/Tomcat và readiness độc lập với SCM state**. Khi xuất hiện lỗi 1053/1067, port conflict hoặc OOM, điều tra theo chuỗi **SCM → Procrun → JVM → Tomcat Bootstrap → Connector → ứng dụng**, không thay đổi cấu hình tùy đoán. Một Windows service đáng tin cậy phải có khả năng restart sau reboot, cập nhật JVM theo canary, graceful drain khi bảo trì và rollback có bằng chứng khi phiên bản hay tham số mới gây lỗi.

