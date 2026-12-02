# setenv.sh, setenv.bat và cấu hình môi trường

Tomcat dùng các script khởi động để chuẩn bị môi trường JVM trước khi chạy Catalina. Quản trị viên có thể đặt các biến và tùy chọn JVM trong `setenv.sh` trên Linux/Unix hoặc `setenv.bat` trên Windows. Nhờ vậy, cấu hình bộ nhớ, system property, logging và các tham số runtime được quản lý bên ngoài mã nguồn ứng dụng.

Tomcat tìm file `setenv` trong thư mục `bin` của instance (`CATALINA_BASE`) trước; nếu không có, script sẽ tìm trong `bin` của bộ cài (`CATALINA_HOME`). Khi nhiều instance dùng chung một bộ cài, đặt file riêng trong từng `CATALINA_BASE/bin` giúp mỗi instance có cấu hình môi trường độc lập.

## 1. Vì sao cần `setenv.sh` và `setenv.bat`?

Một tiến trình Tomcat cần biết vị trí Java, vị trí bộ cài và instance, thư mục tạm, cũng như các tùy chọn JVM trước khi khởi động. Có thể khai báo các biến này trong shell, trong môi trường hệ điều hành, trong service manager hoặc trực tiếp trong script khởi động. Tuy nhiên, khi vận hành nhiều instance, việc gom tùy chọn riêng của Tomcat vào `setenv` giúp cấu hình dễ đọc, dễ kiểm tra và dễ quản lý phiên bản.

Hai file có cùng mục đích nhưng dùng cú pháp khác nhau:

- `setenv.sh` là shell script được `catalina.sh` nạp trong môi trường shell của tiến trình khởi động.
- `setenv.bat` là batch script được `catalina.bat` nạp trên Windows.

Các file này không có sẵn trong mọi bản phân phối Tomcat; quản trị viên tự tạo khi cần. Nếu không có file `setenv`, Tomcat vẫn có thể chạy bằng các giá trị mặc định và biến môi trường được cung cấp từ bên ngoài.

## 2. Tomcat tìm `setenv` ở đâu?

Hai biến thư mục quan trọng là:

- `CATALINA_HOME`: thư mục chứa bộ cài Tomcat, bao gồm script, thư viện lõi và các thành phần phân phối.
- `CATALINA_BASE`: thư mục chứa cấu hình và dữ liệu của một instance, thường gồm `conf`, `logs`, `webapps`, `work`, `temp` và `bin`.

Nếu chỉ chạy một instance đơn giản, `CATALINA_HOME` và `CATALINA_BASE` có thể cùng trỏ tới một thư mục. Khi chạy nhiều instance từ cùng một bộ cài, mỗi instance nên có `CATALINA_BASE` riêng.

Thứ tự tìm `setenv` của các startup script Tomcat thông dụng:

1. Kiểm tra `CATALINA_BASE/bin/setenv.sh` hoặc `CATALINA_BASE\bin\setenv.bat`.
2. Nếu file ở `CATALINA_BASE/bin` không tồn tại, kiểm tra file tương ứng trong `CATALINA_HOME/bin`.
3. Nếu cả hai vị trí đều không có file, tiếp tục khởi động với môi trường đã được cung cấp từ hệ điều hành hoặc service manager.

```text
/opt/tomcat/                    # CATALINA_HOME dùng chung
├── bin/
│   ├── catalina.sh
│   ├── startup.sh
│   └── shutdown.sh
└── lib/

/srv/tomcat/orders/             # CATALINA_BASE của instance orders
├── bin/
│   └── setenv.sh               # cấu hình riêng của instance orders
├── conf/
├── logs/
├── temp/
├── webapps/
└── work/

/srv/tomcat/inventory/          # CATALINA_BASE của instance inventory
├── bin/
│   └── setenv.sh               # cấu hình riêng của instance inventory
├── conf/
├── logs/
├── temp/
├── webapps/
└── work/
```

Trong ví dụ này, hai instance dùng chung bộ cài nhưng có thể dùng cổng, heap, system property và thư mục log riêng. Nếu đặt một `setenv.sh` chung trong `CATALINA_HOME/bin`, mọi instance không có file riêng trong `CATALINA_BASE/bin` có thể nhận cùng cấu hình đó.

## 3. Các biến môi trường và tùy chọn JVM thường gặp

| Tên | Ý nghĩa | Nơi thường cấu hình |
|---|---|---|
| `JAVA_HOME` | Đường dẫn tới JDK được chọn cho Tomcat | Môi trường hệ điều hành hoặc service manager |
| `JRE_HOME` | Đường dẫn tới Java runtime được chọn | Môi trường hệ điều hành hoặc service manager |
| `CATALINA_HOME` | Bộ cài Tomcat | Môi trường hệ điều hành hoặc startup script |
| `CATALINA_BASE` | Instance Tomcat đang chạy | Môi trường hệ điều hành hoặc startup script |
| `CATALINA_TMPDIR` | Thư mục tạm dành cho Tomcat/JVM theo cấu hình startup | Môi trường hoặc cấu hình instance |
| `JAVA_OPTS` | Tùy chọn JVM dùng chung cho các lệnh Java của script Tomcat | `setenv` hoặc môi trường bên ngoài |
| `CATALINA_OPTS` | Tùy chọn JVM dành cho tiến trình Tomcat khi start/run/debug | `setenv` hoặc môi trường bên ngoài |
| `JPDA_OPTS` | Tùy chọn JVM khi khởi động Tomcat ở chế độ JPDA/debug | `setenv` hoặc môi trường bên ngoài |

### 3.1. `JAVA_HOME` và `JRE_HOME`

`JAVA_HOME` thường trỏ đến thư mục cài JDK, ví dụ `/usr/lib/jvm/jdk-21` hoặc `C:\Program Files\Java\jdk-21`. `JRE_HOME` trỏ đến Java runtime được dùng để chạy Tomcat. Với các bản Java hiện đại, runtime thường nằm trong chính bộ JDK; mô hình cài JRE riêng không còn phổ biến như trước.

Nên chọn một cách khai báo rõ ràng và bảo đảm tài khoản chạy Tomcat có quyền đọc và thực thi Java. Nếu cả `JRE_HOME` và `JAVA_HOME` cùng được khai báo, startup script Tomcat thường ưu tiên runtime theo `JRE_HOME`; tránh để hai biến trỏ tới hai phiên bản Java khác nhau. Phiên bản Java tối thiểu phải đáp ứng yêu cầu của phiên bản Tomcat đang cài.

### 3.2. `JAVA_OPTS` và `CATALINA_OPTS`

Đây là hai biến dễ bị dùng nhầm:

- `JAVA_OPTS` được đưa vào các lệnh Java mà script Tomcat thực hiện, bao gồm cả một số lệnh không chạy server như stop hoặc kiểm tra cấu hình.
- `CATALINA_OPTS` dành cho JVM chạy Tomcat ở các chế độ start, run hoặc debug.

Vì vậy, các tùy chọn chỉ dành cho tiến trình server như heap `-Xms`, `-Xmx`, garbage collector hoặc JMX thường được đặt trong `CATALINA_OPTS`. Chỉ đặt trong `JAVA_OPTS` những system property hoặc JVM option thực sự cần có ở mọi lệnh Java của script.

Ví dụ, không nên đưa `-Xmx2g` vào `JAVA_OPTS` một cách máy móc: lệnh stop cũng có thể nhận tùy chọn đó dù không cần heap lớn. Cách phân chia rõ ràng giúp tránh cấp phát tài nguyên thừa và giảm khó khăn khi điều tra lệnh quản trị.

## 4. Ví dụ `setenv.sh` trên Linux/Unix

Giả sử Tomcat được cài ở `/opt/tomcat` và instance chạy ứng dụng orders có `CATALINA_BASE=/srv/tomcat/orders`. Tạo file `/srv/tomcat/orders/bin/setenv.sh`:

```bash
#!/bin/sh

# System properties cần cho mọi lệnh Java của script Tomcat.
JAVA_OPTS="${JAVA_OPTS:-} -Dfile.encoding=UTF-8"

# Tùy chọn dành riêng cho JVM chạy Tomcat.
CATALINA_OPTS="${CATALINA_OPTS:-} -Xms512m -Xmx2g"
CATALINA_OPTS="${CATALINA_OPTS} -XX:+UseG1GC"
CATALINA_OPTS="${CATALINA_OPTS} -Dapp.instance=orders"

export JAVA_OPTS
export CATALINA_OPTS
```

Các giá trị heap chỉ là ví dụ. `-Xms512m -Xmx2g` không phải công thức phù hợp cho mọi ứng dụng; cần xác định theo số lượng request, dữ liệu sống, cache, số thread, giới hạn bộ nhớ của container và hành vi garbage collection. Đặt `-Xms` quá cao có thể làm instance không khởi động được khi máy hoặc container thiếu bộ nhớ.

Khởi động instance với biến môi trường tương ứng:

```bash
export JAVA_HOME=/usr/lib/jvm/jdk-21
export CATALINA_HOME=/opt/tomcat
export CATALINA_BASE=/srv/tomcat/orders

"$CATALINA_HOME/bin/startup.sh"
```

Startup script sẽ tìm `setenv.sh` theo `CATALINA_BASE` và `CATALINA_HOME`, nạp nội dung file rồi sử dụng các biến đã export khi gọi JVM. File cần được tài khoản chạy Tomcat đọc được. Không nên đặt lệnh `exit`, thay đổi thư mục làm việc không cần thiết hoặc thực hiện thao tác phá hủy trong file này vì nội dung được nạp vào shell của startup script.

Nếu cần chạy lệnh trực tiếp trong foreground để quan sát log, có thể dùng:

```bash
"$CATALINA_HOME/bin/catalina.sh" run
```

`run` giữ tiến trình ở foreground nên phù hợp khi chạy trong container hoặc khi cần xem output trực tiếp. `startup.sh` thường khởi chạy Tomcat ở chế độ nền theo cơ chế của script.

## 5. Ví dụ `setenv.bat` trên Windows

Với instance có `CATALINA_BASE` là `D:\Tomcat\orders`, tạo file `D:\Tomcat\orders\bin\setenv.bat`:

```bat
@echo off

rem System properties dùng cho các lệnh Java của script Tomcat.
set "JAVA_OPTS=%JAVA_OPTS% -Dfile.encoding=UTF-8"

rem Tùy chọn dành cho JVM chạy Tomcat.
set "CATALINA_OPTS=%CATALINA_OPTS% -Xms512m -Xmx2g"
set "CATALINA_OPTS=%CATALINA_OPTS% -XX:+UseG1GC"
set "CATALINA_OPTS=%CATALINA_OPTS% -Dapp.instance=orders"
```

Cách viết `set "TEN_BIEN=gia_tri"` giúp tránh đưa dấu cách thừa vào giá trị biến. Nếu đường dẫn có khoảng trắng, hãy đặt giá trị biến trong dấu ngoặc kép theo cú pháp `set` như ví dụ dưới đây.

Mở Command Prompt và khởi động:

```bat
set "JAVA_HOME=C:\Program Files\Java\jdk-21"
set "CATALINA_HOME=D:\Tomcat\apache-tomcat"
set "CATALINA_BASE=D:\Tomcat\orders"

call "%CATALINA_HOME%\bin\startup.bat"
```

Trong PowerShell, có thể gán biến cho tiến trình hiện tại rồi gọi batch script:

```powershell
$env:JAVA_HOME = 'C:\Program Files\Java\jdk-21'
$env:CATALINA_HOME = 'D:\Tomcat\apache-tomcat'
$env:CATALINA_BASE = 'D:\Tomcat\orders'

& "$env:CATALINA_HOME\bin\startup.bat"
```

Các biến `$env:` chỉ có hiệu lực trong tiến trình PowerShell hiện tại và các tiến trình con được khởi chạy từ nó. Chúng không tự trở thành biến môi trường hệ thống cho mọi tài khoản hoặc service.

## 6. Phân biệt biến môi trường, system property và cấu hình Tomcat

Ba khái niệm này liên quan với nhau nhưng không đồng nhất:

| Loại cấu hình | Ví dụ | Cách cung cấp |
|---|---|---|
| Biến môi trường của hệ điều hành | `JAVA_HOME`, `CATALINA_BASE`, `APP_ENV` | Shell, Windows Environment Variables, systemd hoặc service manager |
| Java system property | `app.instance=orders`, `file.encoding=UTF-8` | Tham số JVM dạng `-Dapp.instance=orders` |
| Thuộc tính cấu hình Tomcat | Connector port, `defaultHost`, `appBase`, `autoDeploy` | `server.xml`, Context descriptor hoặc cơ chế cấu hình tương ứng |

Ví dụ, dòng `-Dapp.instance=orders` trong `CATALINA_OPTS` tạo Java system property `app.instance` cho JVM. Mã Java có thể đọc giá trị bằng `System.getProperty("app.instance")`. Trong khi đó, `APP_ENV=production` là biến môi trường; Java có thể đọc bằng `System.getenv("APP_ENV")`.

Với Spring Boot, biến môi trường còn có thể được ánh xạ vào externalized configuration, chẳng hạn `SERVER_PORT` có thể cung cấp giá trị cho `server.port`. Đây là cơ chế cấu hình của ứng dụng Spring Boot; không nên nhầm nó với biến `CATALINA_OPTS` hoặc thuộc tính XML của Tomcat.

Không phải mọi biến môi trường đều tự động được Tomcat hiểu. Một biến chỉ có tác dụng khi startup script, JVM, Tomcat, framework hoặc mã ứng dụng có cơ chế đọc nó.

## 7. Cấu hình nhiều instance và tách môi trường

Khi nhiều instance dùng chung `CATALINA_HOME`, mỗi instance có thể đặt `setenv` riêng trong `CATALINA_BASE/bin`. Ví dụ:

| Instance | `CATALINA_BASE` | Port ứng dụng | Heap minh họa | System property |
|---|---|---:|---:|---|
| orders | `/srv/tomcat/orders` | 8081 | 2 GB | `app.instance=orders` |
| inventory | `/srv/tomcat/inventory` | 8082 | 1 GB | `app.instance=inventory` |

Các port trong bảng cần được cấu hình tương ứng ở Connector của từng `CATALINA_BASE/conf/server.xml`. Chỉ đặt `app.instance` trong `setenv` không tự thay đổi cổng HTTP của Tomcat.

Ví dụ khởi động instance inventory:

```bash
export CATALINA_HOME=/opt/tomcat
export CATALINA_BASE=/srv/tomcat/inventory
"$CATALINA_HOME/bin/startup.sh"
```

Do `CATALINA_BASE` thay đổi, startup script sẽ nạp file `setenv` riêng của inventory nếu file đó tồn tại. Nhờ vậy, hai instance có thể dùng cùng một bộ cài nhưng có heap, system property và cấu hình vận hành khác nhau.

Không nên đặt toàn bộ cấu hình riêng của ứng dụng vào `CATALINA_HOME/bin/setenv` khi nhiều instance cần các giá trị khác nhau. Chỉ đặt tại `CATALINA_HOME` các giá trị thật sự dùng chung và không gây xung đột giữa các instance.

## 8. Quản lý cấu hình khi Tomcat chạy như service

### 8.1. Linux với systemd

Khi systemd khởi chạy Tomcat thông qua `catalina.sh` hoặc `startup.sh`, script vẫn có thể nạp `setenv.sh` theo quy tắc của Tomcat. Ngoài ra, systemd có thể cấp biến môi trường bằng `Environment=` hoặc `EnvironmentFile=` trong unit. Cần xác định rõ nguồn cấu hình để tránh cùng một biến được đặt ở nhiều nơi với giá trị khác nhau.

Ví dụ unit rút gọn:

```ini
[Service]
User=tomcat
Group=tomcat
Environment="JAVA_HOME=/usr/lib/jvm/jdk-21"
Environment="CATALINA_HOME=/opt/tomcat"
Environment="CATALINA_BASE=/srv/tomcat/orders"
EnvironmentFile=-/etc/tomcat/orders.env
ExecStart=/opt/tomcat/bin/catalina.sh run
Restart=on-failure
```

Đây là ví dụ minh họa; unit thực tế cần có các thiết lập phù hợp về `Type`, `WorkingDirectory`, giới hạn tài nguyên, timeout dừng, quyền truy cập và cách quản lý PID. Nếu `ExecStart` gọi trực tiếp một lệnh Java tùy biến thay vì script Catalina, `setenv.sh` sẽ không tự được nạp.

Khi sửa unit hoặc file môi trường, cần reload cấu hình systemd và restart service theo quy trình vận hành của máy. Bảo đảm biến môi trường và `setenv.sh` không ghi đè nhau ngoài dự kiến.

### 8.2. Windows Service và Apache Commons Daemon Procrun

Trên Windows, có khác biệt quan trọng giữa chạy `startup.bat` trong Command Prompt và chạy Tomcat như Windows Service. Windows Service thường được cài và quản lý thông qua Apache Commons Daemon Procrun. Service wrapper có cấu hình JVM, Java path, classpath, startup/shutdown parameters và environment riêng.

Trong mô hình service wrapper, không nên mặc định `setenv.bat` sẽ được thực thi giống khi gọi `catalina.bat`. Cần cấu hình Java Options, Java Home, các tham số khởi động và biến môi trường thông qua công cụ cấu hình service như `tomcatXw.exe` hoặc lệnh quản lý service tương ứng với tên service đã cài. Kiểm tra đúng instance và service name trước khi thay đổi.

Nếu một cấu hình có hiệu lực khi chạy `startup.bat` nhưng không có hiệu lực khi chạy Windows Service, hãy kiểm tra service wrapper trước. Đây thường là hai đường khởi động khác nhau với nguồn cấu hình khác nhau.

## 9. Quản lý heap và các tùy chọn JVM

### 9.1. Heap size

Hai tùy chọn thường gặp:

- `-Xms`: heap ban đầu JVM cấp phát.
- `-Xmx`: giới hạn heap tối đa.

Ví dụ `-Xms512m -Xmx2g` đặt heap ban đầu 512 MB và giới hạn tối đa 2 GB. Không nên chọn giá trị theo tổng RAM của máy mà bỏ qua các tiến trình khác. Trong container, phải tính cả giới hạn memory, native memory, metaspace, thread stack, direct buffer và các thành phần ngoài heap.

Nếu có nhiều instance Tomcat trên cùng máy, tổng heap tối đa của các JVM phải nằm trong ngân sách bộ nhớ thực tế. Cộng `-Xmx` của từng instance chỉ là một phần của ngân sách vì mỗi JVM còn dùng native memory và tài nguyên hệ điều hành.

### 9.2. Garbage collector và system property

Có thể đặt các tùy chọn JVM phù hợp với phiên bản Java đang chạy, ví dụ `-XX:+UseG1GC` hoặc các thuộc tính `-D...`. Không nên sao chép một bộ tham số GC cũ sang JDK mới mà không đo đạc. Tên cờ, mặc định và hành vi có thể thay đổi theo phiên bản JVM.

Đặt system property trong `CATALINA_OPTS` khi nó chỉ cần cho tiến trình Tomcat. Ví dụ:

```bash
CATALINA_OPTS="${CATALINA_OPTS:-} -Dapp.environment=production"
export CATALINA_OPTS
```

Ứng dụng có thể đọc thuộc tính này bằng `System.getProperty("app.environment")`. Không đặt mật khẩu database, private key hoặc token truy cập trực tiếp trong file `setenv` nếu file đó có thể bị đọc bởi người không có quyền. Nên dùng secret manager hoặc file secret với quyền truy cập giới hạn, sau đó cấu hình ứng dụng đọc secret theo cơ chế được hỗ trợ.

### 9.3. JMX và debug

JMX remote có thể được cấu hình bằng các JVM system property để giám sát MBean của JVM và Tomcat. Nếu bật JMX từ xa, phải cấu hình xác thực, TLS, cổng truy cập và firewall phù hợp. Không mở JMX không bảo vệ ra mạng công cộng.

Tomcat có chế độ JPDA để debug. Các tham số debug thường được cấu hình qua `JPDA_OPTS` và chỉ được sử dụng khi khởi động bằng chế độ debug tương ứng. Remote debugger có thể cho phép điều khiển tiến trình ứng dụng; không bật cổng debug công khai trong production.

## 10. Quy trình kiểm tra sau khi thay đổi `setenv`

Sau khi chỉnh file, hãy kiểm tra theo thứ tự:

1. Xác nhận đúng `CATALINA_HOME`, `CATALINA_BASE` và file `setenv` mà instance sẽ nạp.
2. Kiểm tra cú pháp shell hoặc batch; bảo đảm không có dấu nháy, dấu cách hoặc ký tự xuống dòng làm hỏng giá trị.
3. Xác nhận `JAVA_HOME` hoặc `JRE_HOME` trỏ tới Java tương thích với phiên bản Tomcat.
4. Khởi động instance trong môi trường kiểm thử hoặc theo quy trình restart được phê duyệt.
5. Đọc log khởi động, xác nhận JVM đã nhận đúng heap và system property dự kiến.
6. Kiểm tra connector đang listen, endpoint health, access log và các tài nguyên như datasource.
7. Quan sát heap, GC, thread và độ trễ sau khi có tải đại diện.

Một số lệnh kiểm tra hữu ích trên Linux/Unix:

```bash
echo "$JAVA_HOME"
echo "$CATALINA_HOME"
echo "$CATALINA_BASE"
"$JAVA_HOME/bin/java" -version
ps -ef | grep '[o]rg.apache.catalina.startup.Bootstrap'
```

Trên Windows, có thể kiểm tra biến trong Command Prompt:

```bat
echo %JAVA_HOME%
echo %CATALINA_HOME%
echo %CATALINA_BASE%
"%JAVA_HOME%\bin\java.exe" -version
```

Các lệnh trên chỉ là bước kiểm tra ban đầu. Để xác nhận tham số JVM thực tế, dùng công cụ phù hợp với JDK và quyền của tài khoản vận hành, ví dụ `jcmd` để kiểm tra command line hoặc cờ VM của đúng PID. Đừng suy luận rằng một dòng trong `setenv` đã được áp dụng chỉ vì file tồn tại.

## 11. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Sửa `setenv.sh` nhưng heap không đổi | Sai `CATALINA_BASE`, sai vị trí file hoặc tiến trình được khởi động bằng đường khác | Xác nhận startup script, file được nạp, PID và command line JVM |
| Tomcat không tìm thấy Java | `JAVA_HOME`/`JRE_HOME` sai hoặc tài khoản service không đọc được Java | Kiểm tra đường dẫn, quyền truy cập và `java -version` bằng đúng tài khoản service |
| Chạy tay được nhưng systemd không chạy | Unit thiếu biến môi trường, sai user, working directory hoặc quyền file | Xem `systemctl status`, journal và cấu hình unit/EnvironmentFile |
| Chạy `startup.bat` đúng nhưng Windows Service sai | Service wrapper dùng cấu hình JVM riêng, không đi theo đường khởi động batch | Kiểm tra cấu hình Procrun và Java Options của đúng service |
| JVM báo lỗi tham số không hợp lệ | Tùy chọn không được hỗ trợ ở phiên bản Java hiện tại hoặc viết sai cú pháp | Kiểm tra phiên bản Java, command line và log khởi động |
| Instance khác bị ảnh hưởng sau khi đổi cấu hình | Đặt cấu hình riêng trong `CATALINA_HOME/bin/setenv` hoặc môi trường dùng chung | Chuyển tùy chọn riêng vào `CATALINA_BASE/bin/setenv` hoặc service riêng |
| Tomcat khởi động rồi dừng vì thiếu bộ nhớ | `-Xms`/`-Xmx` quá lớn hoặc tổng bộ nhớ JVM vượt giới hạn | Kiểm tra giới hạn container, RAM, native memory và log JVM |
| Biến có giá trị rỗng hoặc bị thêm dấu nháy | Cú pháp shell/batch không phù hợp hoặc có khoảng trắng thừa | Kiểm tra cách gán biến và in giá trị trong đúng môi trường khởi động |

## 12. Nguyên tắc bảo trì cấu hình môi trường

- Giữ `CATALINA_HOME` cho bộ cài và `CATALINA_BASE` cho từng instance; không trộn cấu hình của nhiều instance vào một thư mục base.
- Đặt `setenv` riêng ở `CATALINA_BASE/bin` khi các instance cần tham số khác nhau.
- Chỉ đưa JVM option vào biến đúng phạm vi: `JAVA_OPTS` cho các lệnh Java của script, `CATALINA_OPTS` cho JVM chạy Tomcat.
- Ghi chú lý do của các tham số tuning và người sở hữu cấu hình; tránh một danh sách cờ JVM không rõ nguồn gốc.
- Không lưu secret trực tiếp trong file script hoặc repository. Giới hạn quyền đọc file cấu hình và secret theo tài khoản chạy Tomcat.
- Đồng bộ cấu hình giữa các môi trường bằng quy trình quản lý cấu hình; giữ khác biệt theo môi trường ở biến môi trường hoặc secret store.
- Khi nâng cấp Tomcat hoặc JDK, rà soát lại các cờ JVM vì một số cờ có thể bị loại bỏ hoặc đổi hành vi.
- Không giả định mọi cách chạy Tomcat đều nạp `setenv`; xác nhận đường khởi động thực tế, đặc biệt với Windows Service và các service wrapper.

## 13. Tự kiểm tra kiến thức

1. Khi `CATALINA_BASE` có `bin/setenv.sh` và `CATALINA_HOME` cũng có `bin/setenv.sh`, file nào được startup script ưu tiên?
2. Vì sao `-Xmx` thường được đặt trong `CATALINA_OPTS` thay vì `JAVA_OPTS`?
3. Một máy có hai instance Tomcat dùng chung `CATALINA_HOME`. Làm thế nào để mỗi instance có heap và system property riêng?
4. Vì sao cấu hình trong `setenv.bat` có thể không xuất hiện khi Tomcat chạy dưới dạng Windows Service?
5. Phân biệt biến môi trường `APP_ENV` với Java system property `-Dapp.environment=production`.
6. Sau khi sửa `setenv`, cần kiểm tra những gì để chứng minh JVM đã nhận tham số mới?

## 14. Kết luận

`setenv.sh` và `setenv.bat` là điểm cấu hình hữu ích cho các startup script Tomcat. Chúng cho phép chuẩn bị biến môi trường và tùy chọn JVM mà không phải sửa trực tiếp script phân phối. Nắm được thứ tự tìm file theo `CATALINA_BASE` và `CATALINA_HOME`, phân biệt `JAVA_OPTS` với `CATALINA_OPTS`, và hiểu đường khởi động của service manager sẽ giúp cấu hình nhất quán giữa Linux, Windows và nhiều instance. Sau mỗi thay đổi, luôn xác minh command line JVM, log khởi động và hành vi thực tế của ứng dụng.
