# Chuẩn bị hai instance Tomcat độc lập trên cùng máy

Apache Tomcat cho phép chạy nhiều instance trên cùng một máy chủ. Cách tổ chức phổ biến là dùng chung một bộ cài Tomcat thông qua `CATALINA_HOME`, sau đó tạo một `CATALINA_BASE` riêng cho từng instance. Mỗi instance có cấu hình, cổng mạng, log, thư mục tạm, ứng dụng triển khai và tiến trình JVM độc lập.

Trong bài thực hành này, chúng ta tạo hai instance `tomcat-a` và `tomcat-b` từ cùng một bản phân phối Tomcat. Instance A nhận HTTP trên cổng `8080`, instance B nhận HTTP trên cổng `8081`. Các ví dụ bao gồm Linux và Windows, cách chuẩn bị cấu trúc thư mục, chỉnh `server.xml`, cấu hình JVM, khởi động, dừng và xác minh từng instance.

Kết quả cần đạt là có thể khởi động hoặc dừng một instance mà không làm ảnh hưởng instance còn lại, xác định chính xác cấu hình đang được tiến trình sử dụng và xử lý được những lỗi thường gặp khi hai instance tranh chấp tài nguyên.

## 1. Hiểu mô hình CATALINA_HOME và CATALINA_BASE

Tomcat tách bộ cài đặt khỏi dữ liệu của từng instance bằng hai biến môi trường:

- `CATALINA_HOME` trỏ tới thư mục cài đặt Tomcat, chứa các script trong `bin`, thư viện dùng chung trong `lib` và các thành phần runtime của bản phân phối.
- `CATALINA_BASE` trỏ tới thư mục dữ liệu của một instance, chứa cấu hình, ứng dụng, log, file tạm và dữ liệu làm việc của instance đó.

Khi chạy hai instance từ cùng một bản phân phối, sơ đồ thư mục có thể như sau:

```text
/opt/tomcat/apache-tomcat-10.1.x/       # CATALINA_HOME dùng chung
|-- bin/
|-- lib/
|-- conf/                              # cấu hình mẫu ban đầu
|-- webapps/
|-- logs/
|-- temp/
`-- work/

/srv/tomcat/instance-a/                 # CATALINA_BASE của A
|-- bin/
|   `-- setenv.sh
|-- conf/
|   |-- server.xml
|   |-- web.xml
|   |-- context.xml
|   |-- catalina.properties
|   |-- logging.properties
|   `-- Catalina/localhost/
|-- logs/
|-- temp/
|-- webapps/
`-- work/

/srv/tomcat/instance-b/                 # CATALINA_BASE của B
|-- bin/
|   `-- setenv.sh
|-- conf/
|   |-- server.xml
|   |-- web.xml
|   |-- context.xml
|   |-- catalina.properties
|   |-- logging.properties
|   `-- Catalina/localhost/
|-- logs/
|-- temp/
|-- webapps/
`-- work/
```

`CATALINA_HOME` là phần cài đặt dùng chung. Không chỉnh sửa thư viện hoặc file cấu hình mặc định trong thư mục này để cấu hình riêng cho một instance. Những khác biệt giữa A và B phải nằm trong hai thư mục `CATALINA_BASE` tương ứng. Khi dùng `CATALINA_BASE`, Tomcat đọc cấu hình của instance từ thư mục base đó.

Các thư mục `conf`, `logs`, `temp`, `webapps` và `work` cần được tách riêng. Điều này ngăn hai JVM ghi đè cấu hình, log, file tạm hoặc nội dung triển khai của nhau. Thư mục `bin` trong base có thể dùng để đặt `setenv.sh` hoặc `setenv.bat`; không cần sao chép toàn bộ script chạy từ `CATALINA_HOME`.

Mỗi instance là một tiến trình JVM riêng. Vì vậy, hai instance có PID, heap, luồng, kết nối, cổng và vòng đời độc lập. Chúng vẫn chia sẻ tài nguyên máy vật lý như CPU, RAM, ổ đĩa và network interface.

## 2. Lập kế hoạch trước khi cài đặt

Trước khi tạo thư mục, hãy thống nhất phiên bản Tomcat, JDK, tên instance, cổng và nơi lưu dữ liệu. Ứng dụng phải tương thích với phiên bản Servlet/Jakarta Servlet mà bản Tomcat hỗ trợ. Ví dụ, ứng dụng dùng `javax.servlet` thường thuộc thế hệ Servlet trước Tomcat 10; ứng dụng dùng `jakarta.servlet` cần nền tảng Jakarta tương ứng. Kiểm tra ma trận tương thích của đúng phiên bản Tomcat và JDK trước khi triển khai.

Bảng dưới đây là một bộ cổng minh họa. Hãy kiểm tra các cổng chưa bị tiến trình khác chiếm trước khi sử dụng.

| Thành phần | Instance A | Instance B | Ghi chú |
|---|---:|---:|---|
| HTTP Connector | 8080 | 8081 | Cổng nhận request HTTP |
| HTTPS Connector nếu bật | 8443 | 8444 | Mỗi instance có connector TLS riêng |
| Shutdown port | 8005 | 8006 | Cổng nhận lệnh shutdown nội bộ của Tomcat |
| AJP nếu thực sự cần | 8009 | 8010 | Mặc định nên để tắt nếu kiến trúc không sử dụng |
| JMX Remote nếu bật | 9010 | 9011 | Phải giới hạn truy cập và cấu hình bảo mật |

Các cổng shutdown, HTTP, HTTPS, AJP và JMX đều phải được xem xét. Chỉ đổi cổng HTTP mà quên shutdown port vẫn có thể khiến instance thứ hai không khởi động. `redirectPort` trong HTTP Connector cũng phải trỏ tới HTTPS Connector tương ứng nếu cấu hình chuyển hướng HTTPS.

Đặt tên thư mục dễ nhận biết, chẳng hạn `instance-a` và `instance-b`. Không đặt hai base bên trong `CATALINA_HOME`; để bộ cài đặt và dữ liệu runtime tách biệt sẽ giúp nâng cấp, sao lưu và phân quyền dễ kiểm soát hơn.

## 3. Chuẩn bị môi trường dùng chung

### 3.1. Kiểm tra Java và bộ cài Tomcat

Xác định JDK mà cả hai instance sẽ sử dụng:

```bash
java -version
echo "$JAVA_HOME"
```

Trên Windows PowerShell:

```powershell
java -version
$env:JAVA_HOME
```

Nếu `JAVA_HOME` chưa được đặt, cấu hình nó trỏ tới JDK phù hợp với phiên bản Tomcat đang cài. Không trỏ `JAVA_HOME` tới thư mục `bin` của JDK; biến này phải trỏ tới thư mục gốc của JDK.

Ví dụ Linux:

```bash
export JAVA_HOME=/usr/lib/jvm/java-21
export CATALINA_HOME=/opt/tomcat/apache-tomcat-10.1.x
```

Ví dụ Windows PowerShell:

```powershell
$env:JAVA_HOME = 'C:\Program Files\Java\jdk-21'
$env:CATALINA_HOME = 'C:\apps\apache-tomcat-10.1.x'
```

Tên thư mục phiên bản trong ví dụ chỉ là minh họa. Thay bằng đường dẫn bộ cài thực tế và xác nhận `CATALINA_HOME` chứa `bin`, `lib` và các thư mục của bản phân phối Tomcat.

### 3.2. Tạo tài khoản và quyền truy cập

Trong môi trường Linux production, chạy Tomcat bằng tài khoản dịch vụ không có quyền quản trị hệ thống. Tài khoản đó cần đọc được `CATALINA_HOME`, đọc cấu hình trong base và ghi được vào các thư mục runtime cần thiết như `logs`, `temp`, `work` và thư mục triển khai nếu Tomcat tự giải nén WAR.

Không chạy Tomcat bằng `root` chỉ để cho phép nó bind vào cổng thấp hoặc ghi được file. Nếu cần nhận traffic cổng 80/443, để reverse proxy hoặc load balancer đảm nhiệm cổng public rồi chuyển tiếp tới các HTTP Connector nội bộ.

Hai instance có thể dùng cùng tài khoản dịch vụ trong môi trường thực hành, nhưng vẫn phải có quyền và thư mục tách biệt. Môi trường production có thể dùng tài khoản riêng cho từng instance để giới hạn ảnh hưởng khi một ứng dụng bị xâm nhập.

## 4. Tạo hai CATALINA_BASE trên Linux

Giả sử bộ cài nằm tại `/opt/tomcat/apache-tomcat-10.1.x`. Tạo hai base và sao chép thư mục cấu hình ban đầu:

```bash
export CATALINA_HOME=/opt/tomcat/apache-tomcat-10.1.x

sudo mkdir -p /srv/tomcat/instance-a
sudo mkdir -p /srv/tomcat/instance-b

sudo cp -a "$CATALINA_HOME/conf" /srv/tomcat/instance-a/
sudo cp -a "$CATALINA_HOME/conf" /srv/tomcat/instance-b/

sudo mkdir -p /srv/tomcat/instance-a/{bin,logs,temp,webapps,work}
sudo mkdir -p /srv/tomcat/instance-b/{bin,logs,temp,webapps,work}
```

Nếu lệnh được chạy bằng tài khoản quản trị, gán quyền sở hữu cho tài khoản dịch vụ Tomcat. Ví dụ khi tài khoản và nhóm dịch vụ đều tên `tomcat`:

```bash
sudo chown -R tomcat:tomcat /srv/tomcat/instance-a
sudo chown -R tomcat:tomcat /srv/tomcat/instance-b
```

Đảm bảo tài khoản dịch vụ có quyền đọc và thực thi các file cần thiết trong `CATALINA_HOME`. Không cần cấp quyền ghi cho toàn bộ bộ cài nếu instance không cập nhật thư viện tại đó.

Kiểm tra cấu trúc:

```bash
find /srv/tomcat/instance-a -maxdepth 2 -type d | sort
find /srv/tomcat/instance-b -maxdepth 2 -type d | sort
```

Mỗi base phải có thư mục `conf` riêng và các thư mục runtime riêng. Không dùng lệnh sao chép đè cấu hình từ A sang B sau khi đã bắt đầu tùy biến từng instance.

## 5. Tạo hai CATALINA_BASE trên Windows

Ví dụ dưới đây dùng PowerShell. Mở terminal với quyền đủ để tạo thư mục tại vị trí đã chọn:

```powershell
$env:CATALINA_HOME = 'C:\apps\apache-tomcat-10.1.x'
$baseA = 'C:\tomcat\instance-a'
$baseB = 'C:\tomcat\instance-b'

foreach ($base in @($baseA, $baseB)) {
    New-Item -ItemType Directory -Force -Path $base | Out-Null
    Copy-Item -Path "$env:CATALINA_HOME\conf" -Destination $base -Recurse
    New-Item -ItemType Directory -Force -Path `
        "$base\bin", "$base\logs", "$base\temp", `
        "$base\webapps", "$base\work" | Out-Null
}
```

Đoạn lệnh giả định hai thư mục base mới chưa có `conf`. Nếu đã tồn tại, hãy sao lưu và kiểm tra cấu hình trước khi sao chép để tránh ghi đè thay đổi của instance.

Kiểm tra kết quả:

```powershell
Get-ChildItem 'C:\tomcat\instance-a'
Get-ChildItem 'C:\tomcat\instance-b'
```

Tài khoản chạy Tomcat cần quyền đọc `CATALINA_HOME` và `conf`, đồng thời có quyền ghi vào `logs`, `temp`, `work` và `webapps` theo cách triển khai đã chọn. Nếu chạy như Windows Service, hãy cấu hình quyền truy cập cho đúng tài khoản dịch vụ thay vì chỉ kiểm tra quyền của tài khoản đăng nhập hiện tại.

## 6. Cấu hình server.xml riêng cho từng instance

Mỗi base có file `conf/server.xml` riêng. Mở file của instance A và tìm các phần tử `Server`, `Connector` và `Engine`.

Ví dụ các phần cấu hình chính cho instance A:

```xml
<Server port="8005" shutdown="SHUTDOWN">
    <Service name="Catalina">
        <Connector
            port="8080"
            protocol="org.apache.coyote.http11.Http11NioProtocol"
            connectionTimeout="20000"
            redirectPort="8443" />

        <Engine name="Catalina" defaultHost="localhost">
            <Host name="localhost"
                  appBase="webapps"
                  unpackWARs="true"
                  autoDeploy="true">
            </Host>
        </Engine>
    </Service>
</Server>
```

Ví dụ các phần cấu hình chính cho instance B:

```xml
<Server port="8006" shutdown="SHUTDOWN">
    <Service name="Catalina">
        <Connector
            port="8081"
            protocol="org.apache.coyote.http11.Http11NioProtocol"
            connectionTimeout="20000"
            redirectPort="8444" />

        <Engine name="Catalina" defaultHost="localhost">
            <Host name="localhost"
                  appBase="webapps"
                  unpackWARs="true"
                  autoDeploy="true">
            </Host>
        </Engine>
    </Service>
</Server>
```

Đây là các phần tử minh họa để làm rõ những giá trị cần khác nhau; khi chỉnh file thật, giữ nguyên các Realm, Valve, Listener, SSLHostConfig và cấu hình ứng dụng mà môi trường cần. Không thay toàn bộ `server.xml` production chỉ bằng đoạn rút gọn trên.

Các giá trị cần kiểm tra:

1. `Server port`: cổng shutdown phải khác nhau nếu cả hai instance dùng cơ chế shutdown port. Lệnh dừng của Tomcat gửi chuỗi shutdown qua cổng này.
2. `Connector port`: mọi HTTP Connector đang bật phải dùng cổng riêng. Nếu mỗi instance có nhiều Connector, từng cặp cổng tương ứng cũng phải khác nhau.
3. `redirectPort`: nếu cấu hình HTTPS, giá trị phải trỏ tới HTTPS Connector của chính instance đó.
4. AJP Connector: nếu kiến trúc thực sự dùng AJP, gán cổng riêng, cấu hình secret và giới hạn địa chỉ truy cập. Nếu không dùng, để Connector AJP tắt.
5. JMX Remote: nếu bật để giám sát từ xa, gán cổng riêng cho từng JVM và bảo vệ bằng cơ chế xác thực, mã hóa, firewall hoặc tunnel quản trị phù hợp.

Shutdown port không phải cổng phục vụ ứng dụng. Không đưa nó ra Internet hoặc mạng người dùng. Có thể vô hiệu hóa shutdown port bằng `port="-1"`, nhưng khi đó lệnh `catalina.sh stop`/`catalina.bat stop` không thể gửi lệnh qua cổng này; phải dừng tiến trình bằng systemd, Windows Service hoặc process manager có kiểm soát.

Nếu HTTP Connector chỉ nhận traffic từ reverse proxy trên cùng máy, có thể bind Connector vào loopback bằng thuộc tính `address="127.0.0.1"`. Nếu proxy nằm trên máy khác, chọn địa chỉ interface riêng và firewall cho phép đúng nguồn. Tránh mở Connector quản trị hoặc AJP ra mạng công cộng.

## 7. Tách log, file tạm và thư mục triển khai

Vì mỗi instance có `CATALINA_BASE` khác nhau, log mặc định của Tomcat được ghi vào thư mục `logs` tương ứng. File cấu hình `conf/logging.properties` cũng riêng, cho phép điều chỉnh handler, mức log và tên file độc lập.

Ví dụ:

```text
/srv/tomcat/instance-a/logs/catalina.2026-11-28.log
/srv/tomcat/instance-a/logs/localhost.2026-11-28.log
/srv/tomcat/instance-b/logs/catalina.2026-11-28.log
/srv/tomcat/instance-b/logs/localhost.2026-11-28.log
```

Tên file cụ thể phụ thuộc cấu hình logging và thời điểm chạy. Điều cần xác nhận là log của A và B không cùng ghi vào một file có thể bị ghi đè hoặc xoay vòng không đồng bộ.

`temp` dùng cho dữ liệu tạm của instance; `work` chứa dữ liệu làm việc được Tomcat tạo ra, chẳng hạn file sinh từ JSP. Không cấu hình hai instance cùng dùng một thư mục temp hoặc work. Việc chia sẻ các thư mục này có thể gây xung đột file, lỗi quyền hoặc dữ liệu biên dịch không nhất quán.

Mỗi instance có `webapps` riêng. Nếu cả hai chạy cùng một ứng dụng, triển khai artifact vào từng base theo quy trình release. Không để hai instance cùng unpack WAR vào một thư mục dùng chung. Cấu hình context đặt trong `conf/Catalina/localhost` cũng cần tách riêng.

## 8. Cấu hình JVM riêng cho từng instance

Hai instance là hai JVM nên mỗi instance có thể dùng bộ nhớ và tham số JVM riêng. Đặt các tham số runtime trong file `setenv.sh` của base trên Linux hoặc `setenv.bat` trên Windows.

Ví dụ `/srv/tomcat/instance-a/bin/setenv.sh`:

```bash
#!/bin/sh
CATALINA_OPTS="$CATALINA_OPTS -Xms512m -Xmx1024m -Dinstance.name=tomcat-a"
export CATALINA_OPTS
```

Ví dụ `/srv/tomcat/instance-b/bin/setenv.sh`:

```bash
#!/bin/sh
CATALINA_OPTS="$CATALINA_OPTS -Xms512m -Xmx768m -Dinstance.name=tomcat-b"
export CATALINA_OPTS
```

Đặt quyền thực thi phù hợp nếu cần:

```bash
chmod 750 /srv/tomcat/instance-a/bin/setenv.sh
chmod 750 /srv/tomcat/instance-b/bin/setenv.sh
```

Tomcat tìm `setenv.sh` hoặc `setenv.bat` trong `CATALINA_BASE/bin` trước, nên mỗi instance có thể nạp tham số riêng. `CATALINA_OPTS` dành cho JVM chạy Tomcat; `JAVA_OPTS` có thể ảnh hưởng cả các lệnh Java phụ trợ như lệnh stop. Tránh đặt tham số heap khác nhau vào biến môi trường dùng chung của toàn máy nếu hai instance cần cấu hình riêng.

Ví dụ file `C:\tomcat\instance-a\bin\setenv.bat`:

```bat
@echo off
set "CATALINA_OPTS=%CATALINA_OPTS% -Xms512m -Xmx1024m -Dinstance.name=tomcat-a"
```

Ví dụ file `C:\tomcat\instance-b\bin\setenv.bat`:

```bat
@echo off
set "CATALINA_OPTS=%CATALINA_OPTS% -Xms512m -Xmx768m -Dinstance.name=tomcat-b"
```

Các giá trị heap trên chỉ là ví dụ. Tổng RAM của máy phải đủ cho cả hai heap cộng với Metaspace, direct memory, thread stack, native memory, cache hệ điều hành và các dịch vụ khác. Hai instance cùng đặt `-Xmx2g` không có nghĩa máy chỉ cần đúng 4 GB RAM. Bắt đầu bằng tải thực tế, đo RSS và GC, rồi điều chỉnh từng instance.

Nếu dùng TLS, JMX hoặc thư viện native, hãy kiểm tra đường dẫn keystore, truststore và file cấu hình trong từng base. Có thể dùng cùng một keystore chỉ khi chính sách bảo mật cho phép và quyền đọc được kiểm soát; không để mật khẩu trong repository hoặc log.

## 9. Khởi động hai instance trên Linux

Để dễ quan sát log trong lần chạy đầu tiên, dùng `run` để tiến trình chạy ở foreground. Mở terminal thứ nhất:

```bash
export CATALINA_HOME=/opt/tomcat/apache-tomcat-10.1.x
export JAVA_HOME=/usr/lib/jvm/java-21
export CATALINA_BASE=/srv/tomcat/instance-a
"$CATALINA_HOME/bin/catalina.sh" run
```

Mở terminal thứ hai và đặt `CATALINA_BASE` cho B:

```bash
export CATALINA_HOME=/opt/tomcat/apache-tomcat-10.1.x
export JAVA_HOME=/usr/lib/jvm/java-21
export CATALINA_BASE=/srv/tomcat/instance-b
"$CATALINA_HOME/bin/catalina.sh" run
```

Hai terminal có môi trường riêng. Khi dùng `run`, nhấn `Ctrl+C` trong terminal tương ứng để gửi tín hiệu kết thúc tiến trình theo cơ chế script; trong production nên dừng qua process manager và quy trình graceful shutdown.

Sau khi đã xác nhận cấu hình, có thể chạy nền bằng `start`:

```bash
export CATALINA_HOME=/opt/tomcat/apache-tomcat-10.1.x
export JAVA_HOME=/usr/lib/jvm/java-21

CATALINA_BASE=/srv/tomcat/instance-a "$CATALINA_HOME/bin/catalina.sh" start
CATALINA_BASE=/srv/tomcat/instance-b "$CATALINA_HOME/bin/catalina.sh" start
```

Mỗi lệnh gán `CATALINA_BASE` cho riêng tiến trình được gọi. Khi dừng, phải dùng đúng base tương ứng:

```bash
CATALINA_BASE=/srv/tomcat/instance-a "$CATALINA_HOME/bin/catalina.sh" stop
CATALINA_BASE=/srv/tomcat/instance-b "$CATALINA_HOME/bin/catalina.sh" stop
```

Không đổi `CATALINA_BASE` rồi gọi lệnh stop theo trí nhớ. Kiểm tra PID và log trước khi dừng để tránh thao tác nhầm instance.

## 10. Khởi động hai instance trên Windows

Mở hai cửa sổ Command Prompt độc lập. Ở cửa sổ A:

```bat
set "CATALINA_HOME=C:\apps\apache-tomcat-10.1.x"
set "JAVA_HOME=C:\Program Files\Java\jdk-21"
set "CATALINA_BASE=C:\tomcat\instance-a"
"%CATALINA_HOME%\bin\catalina.bat" run
```

Ở cửa sổ B:

```bat
set "CATALINA_HOME=C:\apps\apache-tomcat-10.1.x"
set "JAVA_HOME=C:\Program Files\Java\jdk-21"
set "CATALINA_BASE=C:\tomcat\instance-b"
"%CATALINA_HOME%\bin\catalina.bat" run
```

Mỗi cửa sổ giữ biến môi trường riêng cho tiến trình được khởi chạy. Dùng `run` giúp xem lỗi cấu hình ngay trên console. Khi chuyển sang chạy nền, dùng `start` trong cửa sổ có đúng `CATALINA_BASE`:

```bat
"%CATALINA_HOME%\bin\catalina.bat" start
```

Để dừng instance, mở cửa sổ mới, đặt lại `CATALINA_HOME`, `JAVA_HOME` và `CATALINA_BASE` chính xác rồi chạy:

```bat
"%CATALINA_HOME%\bin\catalina.bat" stop
```

Nếu cài bằng Windows Service, mỗi instance cần một service name riêng và cấu hình service phải trỏ đúng `catalina.home`, `catalina.base`, JVM và tham số của instance đó. Không cài hai service với cùng tên mặc định. Sau khi cài, kiểm tra cấu hình Procrun/service wrapper để xác nhận từng service thật sự dùng base riêng; việc đặt biến trong một cửa sổ Command Prompt không tự động thay đổi tham số đã lưu của Windows Service.

## 11. Triển khai ứng dụng và xác nhận hai instance độc lập

Để dễ phân biệt kết quả, có thể triển khai hai ứng dụng thử nghiệm nhỏ hoặc cùng một ứng dụng có endpoint trả về tên instance. Ví dụ, nếu ứng dụng đọc system property `instance.name`, A trả về `tomcat-a` và B trả về `tomcat-b`.

Đặt WAR vào thư mục riêng:

```text
/srv/tomcat/instance-a/webapps/demo.war
/srv/tomcat/instance-b/webapps/demo.war
```

Hoặc triển khai hai WAR có nội dung khác nhau để nhìn thấy sự khác biệt. Chờ Tomcat hoàn tất deploy và kiểm tra log của từng base. Với cấu hình mặc định `appBase="webapps"`, URL thường là:

```text
http://localhost:8080/demo/
http://localhost:8081/demo/
```

Kiểm tra bằng curl:

```bash
curl -i http://127.0.0.1:8080/demo/
curl -i http://127.0.0.1:8081/demo/
```

Nếu ứng dụng có health endpoint, gọi endpoint đó trên cả hai cổng và xác nhận nội dung phản hồi. Kiểm tra log để chắc chắn request A được ghi trong `instance-a/logs` và request B được ghi trong `instance-b/logs`.

Một phép thử hữu ích là dừng A rồi gọi B. B vẫn phải tiếp tục phản hồi. Khởi động lại A và xác nhận cả hai hoạt động. Phép thử này chứng minh hai instance tách biệt về tiến trình và cổng, nhưng chưa chứng minh chúng có khả năng chịu lỗi khi toàn bộ máy chủ gặp sự cố.

## 12. Xác minh tiến trình, cổng và CATALINA_BASE

### 12.1. Kiểm tra tiến trình JVM

Trên Linux:

```bash
ps -ef | grep '[o]rg.apache.catalina.startup.Bootstrap'
```

Nếu có `jcmd`, lấy PID rồi xem system properties của từng JVM:

```bash
jcmd <PID> VM.system_properties | grep -E 'catalina\.(home|base)|instance.name'
```

Kết quả phải cho thấy hai PID có cùng `catalina.home` nhưng `catalina.base` khác nhau. Nếu dùng `instance.name` trong `setenv`, giá trị này cũng giúp nhận diện JVM.

Trên Windows, dùng Task Manager, Details hoặc PowerShell:

```powershell
Get-CimInstance Win32_Process -Filter "Name = 'java.exe'" |
    Select-Object ProcessId, CommandLine
```

Command line thường có các thuộc tính `-Dcatalina.home` và `-Dcatalina.base`. Đối chiếu PID với cửa sổ console hoặc Windows Service tương ứng.

### 12.2. Kiểm tra cổng đang lắng nghe

Linux:

```bash
ss -ltnp | grep -E ':8080|:8081|:8005|:8006'
```

Windows:

```powershell
Get-NetTCPConnection -State Listen |
    Where-Object { $_.LocalPort -in 8080, 8081, 8005, 8006 } |
    Select-Object LocalAddress, LocalPort, OwningProcess
```

Nếu một cổng không xuất hiện, kiểm tra log khởi động và cấu hình Connector. Nếu PID giữ cổng không phải tiến trình Tomcat dự kiến, cổng đó đã bị dịch vụ khác sử dụng.

### 12.3. Kiểm tra phản hồi HTTP

Gọi riêng từng instance và xác nhận status, header, nội dung và thời gian phản hồi. Một kết nối TCP thành công chưa chứng minh ứng dụng đã deploy xong; cần gọi endpoint health hoặc endpoint ứng dụng thực tế.

## 13. Dừng, khởi động lại và vận hành từng instance

Khi chạy bằng script, luôn đặt đúng `CATALINA_BASE` cho lệnh stop. Nếu dùng systemd, tạo unit riêng cho mỗi instance hoặc template unit có tham số instance; mỗi service phải có `Environment=CATALINA_HOME=...` và `Environment=CATALINA_BASE=...` tương ứng. Dùng `ExecStart` chạy `catalina.sh run` để systemd theo dõi đúng tiến trình foreground, kết hợp `User`, `Group`, giới hạn tài nguyên và chính sách restart phù hợp.

Trước khi restart, xác định instance nào cần thao tác, kiểm tra request đang xử lý và drain traffic khỏi instance nếu đang đứng sau load balancer. Dừng graceful, chờ request hoàn tất trong giới hạn timeout, sau đó mới restart. Không dùng `kill -9` hoặc End Process làm thao tác dừng bình thường vì ứng dụng có thể mất cơ hội flush dữ liệu và giải phóng tài nguyên.

Nếu hai instance phục vụ traffic production, reverse proxy hoặc load balancer phải phân phối request tới đúng cổng và có health check riêng cho từng node. Đặt tên upstream dễ nhận diện. Không dùng một health check chung khiến proxy đánh dấu cả hai instance khỏe khi chỉ một instance hoạt động.

## 14. Phân biệt độc lập instance với clustering và high availability

Hai `CATALINA_BASE` trên cùng máy tạo ra hai runtime độc lập, nhưng không tự động tạo thành Tomcat cluster. Session của A không tự xuất hiện ở B. Các file upload, cache trong bộ nhớ, scheduler và dữ liệu cục bộ cũng không được đồng bộ chỉ vì hai instance dùng cùng `CATALINA_HOME`.

Nếu load balancer chuyển request từ A sang B, người dùng có thể mất session khi ứng dụng chỉ lưu session trong bộ nhớ của một JVM. Các lựa chọn xử lý gồm session affinity (sticky session), session store dùng chung như một giải pháp externalized session, hoặc cấu hình replication/cluster phù hợp. Mỗi lựa chọn cần thiết kế và kiểm thử riêng; không giả định rằng hai instance trên cùng host đã chia sẻ trạng thái.

Hai instance cùng máy cũng không bảo vệ được trước sự cố máy chủ, kernel, ổ đĩa hoặc nguồn điện. Nếu mục tiêu là high availability, cần đặt các node trên failure domain khác nhau và thiết kế cân bằng tải, dữ liệu dùng chung, health check, deploy và failover tương ứng.

## 15. Xử lý các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
|---|---|---|
| Instance B không khởi động, báo `Address already in use` | HTTP, shutdown, HTTPS, AJP hoặc JMX trùng cổng | Đọc toàn bộ Connector và Server trong `server.xml`; xác định PID đang giữ cổng; đổi cổng B và khởi động lại |
| B chạy nhưng dùng ứng dụng hoặc cấu hình của A | `CATALINA_BASE` bị đặt sai hoặc dùng chung | Kiểm tra command line/JVM properties và `catalina.base`; đặt base riêng trong môi trường của tiến trình |
| Hai instance ghi vào cùng thư mục log hoặc work | Cấu hình đường dẫn tuyệt đối dùng chung hoặc base không đúng | Kiểm tra `CATALINA_BASE`, `logging.properties`, `java.io.tmpdir` và cấu hình Host/appBase; tách thư mục ghi |
| Tomcat báo không tìm thấy `conf/server.xml` | Base chưa có cấu hình hoặc copy sai cấu trúc | Xác nhận `CATALINA_BASE/conf/server.xml` tồn tại, đúng quyền đọc và đúng định dạng XML |
| Instance khởi động được nhưng deploy WAR thất bại | Quyền ghi, dung lượng, tương thích Java/Servlet hoặc ứng dụng lỗi | Kiểm tra log `catalina`/`localhost`, quyền `webapps`, `temp`, `work`, JDK và stack trace ứng dụng |
| Dừng A nhưng B cũng dừng | Script stop chạy với base sai hoặc process manager gộp cấu hình | Đối chiếu PID, service name và `catalina.base` trước khi dừng; cấu hình mỗi service riêng |
| Một instance thường xuyên bị OOM hoặc GC dài | Tổng heap/native memory vượt tài nguyên host hoặc tải lệch | Đo RSS, heap, GC, Metaspace, direct memory và thread; điều chỉnh heap và giới hạn đồng thời |
| Ứng dụng mất session khi request chuyển A sang B | Session nằm trong bộ nhớ JVM riêng | Dùng sticky session hoặc session store/replication đã thiết kế; kiểm thử failover |

Khi gặp lỗi, hãy bắt đầu từ log của đúng `CATALINA_BASE`. Tránh xóa `work`, `temp` hoặc thư mục deploy khi JVM vẫn đang chạy và chưa xác định file nào an toàn để dọn. Nếu cần làm sạch cache sinh tự động, dừng đúng instance trước, sao lưu dữ liệu cần thiết và chỉ xóa thư mục được tài liệu Tomcat cho phép tái tạo.

## 16. Bài thực hành có hướng dẫn

Thực hiện bài lab trong môi trường local hoặc staging.

**Bước 1: Chuẩn bị hai base.** Tạo `instance-a` và `instance-b`, sao chép `conf` từ cùng `CATALINA_HOME`, tạo riêng `logs`, `temp`, `webapps`, `work` và `bin`.

**Bước 2: Tách cổng.** Đặt shutdown port lần lượt là 8005 và 8006; HTTP Connector lần lượt là 8080 và 8081. Nếu không dùng HTTPS/AJP/JMX thì giữ các Connector tương ứng tắt.

**Bước 3: Tách JVM options.** Đặt `-Dinstance.name=tomcat-a` và `-Dinstance.name=tomcat-b` trong `setenv` riêng. Chọn heap nhỏ phù hợp với RAM máy thực hành.

**Bước 4: Khởi động.** Chạy A và B bằng hai terminal riêng với `CATALINA_BASE` tương ứng. Xác nhận cả hai tiến trình khởi động hoàn tất và không có lỗi bind cổng.

**Bước 5: Kiểm tra ứng dụng.** Deploy WAR vào hai thư mục `webapps` riêng, gọi `http://localhost:8080/...` và `http://localhost:8081/...`. Đối chiếu response và log.

**Bước 6: Kiểm tra độc lập.** Dừng A, xác nhận B vẫn phản hồi. Khởi động lại A, sau đó dừng B và xác nhận A vẫn hoạt động.

**Bước 7: Tạo lỗi có kiểm soát.** Trong môi trường lab, tạm cấu hình HTTP Connector của B trùng cổng A. Quan sát lỗi khởi động và thông điệp `Address already in use`; sau đó khôi phục cổng riêng và xác minh B chạy bình thường.

**Bước 8: Xác nhận cấu hình runtime.** Dùng `jcmd` hoặc command line để kiểm tra hai JVM có cùng `catalina.home`, khác `catalina.base`, PID riêng và tham số `instance.name` riêng.

## 17. Checklist trước khi đưa vào vận hành

- [ ] Phiên bản Tomcat và JDK tương thích với ứng dụng.
- [ ] `CATALINA_HOME` trỏ tới đúng bộ cài dùng chung.
- [ ] Mỗi instance có `CATALINA_BASE` riêng và có `conf/server.xml` hợp lệ.
- [ ] `logs`, `temp`, `webapps`, `work` và cấu hình Context được tách riêng.
- [ ] Shutdown port, HTTP, HTTPS, AJP và JMX không bị trùng giữa các instance hoặc dịch vụ khác.
- [ ] Shutdown port và các cổng quản trị không bị mở ra mạng công cộng.
- [ ] `setenv` và heap/JVM options được cấu hình riêng cho từng instance.
- [ ] Tổng RAM, CPU, file descriptor và dung lượng ổ đĩa đủ cho cả hai tiến trình.
- [ ] Tài khoản dịch vụ có quyền tối thiểu cần thiết; không chạy Tomcat bằng root hoặc Administrator nếu không có lý do vận hành rõ ràng.
- [ ] Mỗi instance deploy ứng dụng độc lập và log được ghi đúng base.
- [ ] Health check, giám sát, log rotation, backup cấu hình và quy trình restart đã được xác nhận.
- [ ] Đã kiểm thử dừng một instance trong khi instance còn lại tiếp tục phục vụ.
- [ ] Đã xác định chiến lược session và dữ liệu nếu traffic có thể chuyển giữa hai instance.

Khi hoàn tất, bạn có hai Tomcat instance dùng chung bộ cài nhưng độc lập về cấu hình và dữ liệu runtime. Cách tổ chức này thuận tiện cho thực hành nhiều ứng dụng, kiểm thử cấu hình và phân tách workload trên một máy. Khi vận hành production, cần tiếp tục quản lý tổng tài nguyên của host và nhớ rằng hai instance cùng máy vẫn chia sẻ một điểm lỗi hạ tầng.
