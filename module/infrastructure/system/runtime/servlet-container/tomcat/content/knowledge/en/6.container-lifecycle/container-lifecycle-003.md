# Đọc log để nhận diện các giai đoạn khởi động

Khi Tomcat khởi động, nhiều thành phần được khởi tạo theo thứ tự: tiến trình Java, JVM, Bootstrap, Catalina, Server, Service, Connector, Engine, Host và các web application. Mỗi giai đoạn có thể ghi log từ logger khác nhau. Đọc log theo trình tự thời gian và nhận diện tên logger giúp xác định Tomcat đã đi đến đâu, thành phần nào đang khởi tạo và lỗi đầu tiên xuất hiện ở bước nào.

Một điểm cần nhớ: Tomcat khởi động thành công không đồng nghĩa mọi web application đều hoạt động đúng. Server có thể tiếp tục chạy trong khi một Context triển khai thất bại hoặc ứng dụng chưa sẵn sàng phục vụ nghiệp vụ. Vì vậy cần đọc cả log cấp máy chủ, log triển khai ứng dụng và kiểm tra endpoint sau khởi động.

## 1. Những nơi Tomcat ghi log

Tomcat sử dụng JULI, một hệ thống logging dựa trên Java Util Logging được điều chỉnh cho Tomcat. Cấu hình logging mặc định thường nằm tại:

```text
$CATALINA_BASE/conf/logging.properties
```

Thư mục log mặc định của instance thường là:

```text
$CATALINA_BASE/logs/
```

Tên file cụ thể phụ thuộc logging.properties, handler được cấu hình, phiên bản Tomcat và cách chạy tiến trình. Với cấu hình mặc định phổ biến, có thể gặp:

| File / nguồn log | Nội dung thường thấy |
|---|---|
| catalina.YYYY-MM-DD.log | Sự kiện Catalina, vòng đời Server/Service/Engine, thông báo khởi động và nhiều lỗi cấp container |
| localhost.YYYY-MM-DD.log | Sự kiện của Host localhost, Context và triển khai web application thuộc Host đó |
| manager.YYYY-MM-DD.log | Hoạt động của ứng dụng Manager nếu được cài đặt và sử dụng |
| host-manager.YYYY-MM-DD.log | Hoạt động của Host Manager nếu được cài đặt và sử dụng |
| catalina.out | stdout/stderr được chuyển hướng vào file bởi script khởi động trên một số hệ Unix/Linux |
| Log ứng dụng | Log do ứng dụng hoặc framework tự cấu hình; có thể nằm trong thư mục riêng hoặc được chuyển đến hệ thống tập trung |

Không phải mọi cài đặt đều tạo tất cả các file trên. Tên Host, handler và cấu hình riêng có thể làm thay đổi tên hoặc vị trí file.

### catalina.out khác catalina.YYYY-MM-DD.log

Hai nguồn này thường bị nhầm:

- catalina.YYYY-MM-DD.log là file do JULI handler ghi theo cấu hình logging của Tomcat.
- catalina.out thường là file nhận stdout/stderr khi dùng script chạy nền trên Unix/Linux. Nếu chạy Tomcat ở foreground, output có thể hiện trên terminal hoặc được service manager thu thập.
- Windows Service sử dụng wrapper/service configuration để định tuyến stdout, stderr và log service; không nên mặc định sẽ có catalina.out giống môi trường Linux.

Khi không tìm thấy lỗi trong catalina log, hãy kiểm tra cả stdout/stderr, log của service manager và log ứng dụng. Một lỗi xảy ra trước khi JULI sẵn sàng có thể chỉ xuất hiện ở console hoặc hệ thống quản lý service.

## 2. Đọc một dòng log Tomcat

Một dòng log thường có timestamp, mức độ, logger, tên phương thức và thông điệp. Ví dụ minh họa:

```text
28-Nov-2026 08:15:02.314 INFO [main]
org.apache.catalina.startup.VersionLoggerListener.log
Server version name: Apache Tomcat/10.1.x
```

Các thành phần:

| Thành phần | Ý nghĩa |
|---|---|
| Timestamp | Thời điểm ghi log; cần đối chiếu timezone của JVM, máy chủ và hệ thống log tập trung |
| Level | Mức độ như SEVERE, WARNING, INFO, CONFIG, FINE |
| Thread | Thread phát ra log; startup thường có thread main, nhưng callback và tác vụ khác có thể dùng thread riêng |
| Logger / class | Thành phần tạo log, ví dụ Catalina startup, core, Coyote hoặc Jasper |
| Message | Nội dung sự kiện, thông tin cấu hình hoặc lỗi |

Các mức thường gặp:

- SEVERE: lỗi nghiêm trọng, thường cần điều tra ngay.
- WARNING: tình trạng bất thường hoặc cấu hình có thể gây vấn đề.
- INFO: thông tin vòng đời, triển khai và trạng thái hoạt động.
- CONFIG / FINE / FINER / FINEST: thông tin chi tiết hơn, tùy cấu hình logging.

Không nên chỉ tìm từ ERROR. Java Util Logging dùng SEVERE và WARNING trong nhiều thông báo lỗi; mức và cách trình bày có thể khác nếu ứng dụng dùng SLF4J, Log4j hoặc hệ thống log khác.

### Nhận diện logger theo lớp

| Logger / package thường gặp | Vai trò cần liên hệ |
|---|---|
| org.apache.catalina.startup | Bootstrap, Catalina startup, HostConfig và triển khai ứng dụng |
| org.apache.catalina.core | Server, Service, Engine, Host, Context và vòng đời Container |
| org.apache.coyote | Connector, protocol handler và xử lý giao thức |
| org.apache.tomcat.util.net | Endpoint, socket và tầng mạng |
| org.apache.jasper | JSP engine và biên dịch JSP |
| Logger của ứng dụng/framework | Khởi tạo dependency, listener, filter, servlet và logic ứng dụng |

Tên logger giúp khoanh vùng lớp phát sinh sự kiện, nhưng không luôn chỉ ra nguyên nhân gốc. Hãy đọc thông điệp và toàn bộ stack trace, đặc biệt các dòng Caused by.

## 3. Bức tranh tổng thể của quá trình khởi động

Có thể chia startup thành các giai đoạn để đọc log:

```mermaid
flowchart TB
    A["OS / Service Manager<br/>Tạo tiến trình Java"]
    B["JVM và Bootstrap<br/>Đọc tham số, nạp runtime"]
    C["Catalina / Server init<br/>Đọc server.xml, tạo cấu trúc"]
    D["Service start<br/>Engine, Host và Container"]
    E["Deploy web applications<br/>Context, classloader, resources"]
    F["Connector start<br/>Bind socket và nhận kết nối"]
    G["Server startup complete<br/>Kiểm tra endpoint và readiness"]
    A --> B --> C --> D --> E --> F --> G
```

Đây là sơ đồ khái niệm. Một số log init Connector xuất hiện trước log Service start vì Tomcat có thể khởi tạo protocol handler trong giai đoạn init rồi mới start endpoint ở giai đoạn start. Thứ tự chính xác của một số dòng phụ thuộc phiên bản, cấu hình và các thành phần được bật.

Khi đọc log, hãy xác định mốc cuối cùng đã hoàn tất và mốc đầu tiên bị lỗi. Đừng giả định dòng cuối cùng trong file luôn là nguyên nhân: stack trace có thể trải dài nhiều dòng, log có thể được ghi vào nhiều file và một số thông báo tiếp theo có thể chỉ là hệ quả.

## 4. Giai đoạn 1: OS tạo tiến trình và JVM khởi tạo

Trước khi Tomcat có thể ghi log Catalina, hệ điều hành phải tạo được tiến trình Java và JVM phải khởi tạo thành công.

Các thông tin thường được ghi trong giai đoạn đầu gồm:

- Phiên bản Tomcat và phiên bản Java đang chạy.
- Java Home, CATALINA_HOME và CATALINA_BASE được sử dụng.
- Các tham số JVM, system properties và classpath khởi động.
- Các cảnh báo liên quan đến native library, module hoặc môi trường.

Ví dụ log minh họa:

```text
INFO org.apache.catalina.startup.VersionLoggerListener.log
Server version name: Apache Tomcat/10.1.x

INFO org.apache.catalina.startup.VersionLoggerListener.log
Server built: ...

INFO org.apache.catalina.startup.VersionLoggerListener.log
Java Home: /usr/lib/jvm/java-...

INFO org.apache.catalina.startup.VersionLoggerListener.log
JVM Version: ...

INFO org.apache.catalina.startup.VersionLoggerListener.log
CATALINA_BASE: /opt/tomcat/instances/orders
```

Thông điệp thực tế và trường hiển thị có thể khác theo phiên bản. Mục đích của nhóm log này là xác nhận Tomcat đang chạy bằng đúng Java và đúng instance.

Nếu không có bất kỳ log Catalina nào, hãy kiểm tra trước:

1. Service manager có tạo được tiến trình Java không?
2. Đường dẫn Java executable có tồn tại và có quyền thực thi không?
3. JAVA_HOME, CATALINA_HOME, CATALINA_BASE có trỏ đúng vị trí không?
4. JVM có lỗi tham số, thiếu bộ nhớ hoặc không nạp được thư viện native không?
5. stdout/stderr của service có chứa lỗi trước khi JULI khởi tạo không?

Một số lỗi ở giai đoạn này như không tìm thấy Java, sai quyền file hoặc tham số JVM không hợp lệ sẽ khiến Tomcat chưa thể ghi các log startup thông thường.

## 5. Giai đoạn 2: Bootstrap, Catalina và đọc server.xml

Bootstrap là điểm vào khởi chạy Tomcat. Nó chuẩn bị classloader và gọi Catalina để khởi tạo, nạp cấu hình và bắt đầu Server.

Trong giai đoạn init, Tomcat đọc cấu hình server.xml và tạo các thành phần như:

- Server và các Lifecycle Listener.
- GlobalNamingResources.
- Service.
- Executor nếu được khai báo.
- Connector và protocol handler.
- Engine, Host cùng các Container liên quan.

Nhóm log có thể nhắc đến việc khởi tạo protocol handler hoặc Listener. Nếu server.xml sai cú pháp, sai cấu trúc hoặc tham chiếu đến class không tồn tại, lỗi thường xuất hiện trong giai đoạn này.

Ví dụ lỗi XML minh họa:

```text
SEVERE org.apache.catalina.startup.Catalina.load
Catalina.start

org.xml.sax.SAXParseException
The element type "Connector" must be terminated
by the matching end-tag "</Connector>".
```

Ví dụ lỗi class:

```text
SEVERE org.apache.catalina.core.StandardService.initInternal
Failed to initialize connector

java.lang.ClassNotFoundException: com.example.CustomProtocol
```

Khi gặp lỗi parse XML, hãy đọc vị trí dòng/cột trong thông báo và kiểm tra phần tử lồng nhau, dấu ngoặc kép, thuộc tính và thẻ đóng. Khi gặp ClassNotFoundException, xác minh class có trong thư viện mà classloader Tomcat có thể nạp và tên class trong cấu hình có chính xác không.

Nếu Catalina không thể nạp cấu hình hoặc Server init thất bại, các giai đoạn deploy ứng dụng và nhận HTTP request có thể chưa bắt đầu. Sửa lỗi đầu tiên trong startup sequence rồi khởi động lại để quan sát tiến trình tiếp theo.

## 6. Giai đoạn 3: Server và Service bắt đầu hoạt động

Sau khi cấu hình được nạp và init hoàn tất, Tomcat bắt đầu vòng đời Server. Server lần lượt khởi động các Service. Một Service gắn các Connector với Engine.

Các mốc thường gặp:

```text
INFO org.apache.catalina.core.StandardService.startInternal
Starting service [Catalina]

INFO org.apache.catalina.core.StandardEngine.startInternal
Starting Servlet engine: [Apache Tomcat/10.1.x]
```

Các dòng này cho biết Service và Engine đang bắt đầu. Engine tiếp tục khởi động các Host và Context thuộc nó.

Cần phân biệt:

- Starting service: Service đang bắt đầu vòng đời.
- Starting Servlet engine: Engine của Catalina bắt đầu hoạt động.
- Starting ProtocolHandler: protocol endpoint của Connector được start.
- Server startup in ... milliseconds: Catalina đã hoàn tất quá trình start Server theo góc nhìn của Tomcat.

Nếu thấy log Service nhưng không thấy log Engine, hãy xem ngay sau đó có exception khi khởi động Engine, Realm, Listener, Valve hoặc Host hay không. Nếu nhiều Host được cấu hình, một Host có thể khởi động trong khi Host khác có cảnh báo hoặc lỗi riêng.

## 7. Giai đoạn 4: Host triển khai web application

HostConfig quản lý việc phát hiện và triển khai ứng dụng trong appBase hoặc theo Context descriptor. Trong giai đoạn startup, Tomcat có thể triển khai WAR, thư mục ứng dụng và các Context được cấu hình.

Các thông báo thường gặp:

```text
INFO org.apache.catalina.startup.HostConfig.deployWAR
Deploying web application archive
[/opt/tomcat/webapps/orders.war]

INFO org.apache.catalina.startup.HostConfig.deployWAR
Deployment of web application archive
[/opt/tomcat/webapps/orders.war] has finished
in [1,245] ms
```

Tùy cách triển khai, logger có thể là deployWAR, deployDirectory hoặc deployDescriptor. Tên thông điệp có thể thay đổi giữa các bản Tomcat.

Khi đọc phần deploy, hãy ghi lại:

- Tên WAR hoặc thư mục được triển khai.
- Context path tương ứng.
- Thời điểm bắt đầu và kết thúc.
- Thời gian triển khai.
- Cảnh báo hoặc exception xuất hiện trong cùng khoảng thời gian.

Nếu một WAR triển khai chậm, hãy xem log ứng dụng trong khoảng thời gian đó. Nguyên nhân có thể đến từ quét classpath, khởi tạo framework, đọc file cấu hình, truy cập database hoặc gọi dịch vụ bên ngoài trong lúc startup.

### Deploy thất bại không nhất thiết làm Server dừng

Ví dụ:

```text
SEVERE org.apache.catalina.startup.HostConfig.deployWAR
Error deploying web application archive
[/opt/tomcat/webapps/orders.war]

Caused by: java.lang.IllegalStateException:
Failed to start component [StandardContext[/orders]]
```

Tomcat có thể tiếp tục khởi động và phục vụ các Context khác dù một ứng dụng bị lỗi. Vì vậy cần phân biệt trạng thái process, trạng thái Server và trạng thái từng Context. Một dòng Server startup complete không chứng minh mọi WAR đã deploy thành công.

## 8. Giai đoạn 5: Ứng dụng khởi tạo listener, filter và servlet

Sau khi Context được tạo và web application được triển khai, Tomcat khởi tạo môi trường Servlet cho ứng dụng. Các bước cụ thể phụ thuộc cấu hình web.xml, annotation, thứ tự load-on-startup và framework được sử dụng.

Những hoạt động có thể xuất hiện trong log ứng dụng:

- ServletContextListener nhận sự kiện context initialization.
- Framework tạo ApplicationContext hoặc dependency container.
- Filter được khởi tạo.
- Servlet có load-on-startup được khởi tạo.
- DataSource hoặc client kết nối đến dịch vụ ngoài.
- JSP được biên dịch khi được truy cập hoặc theo cấu hình.

Ví dụ log do ứng dụng ghi:

```text
INFO com.example.orders.BootstrapListener
Initializing Orders application

INFO com.example.orders.DatabaseConfiguration
Database connection pool initialized

INFO com.example.orders.BootstrapListener
Orders application initialization completed
```

Đây là log minh họa của ứng dụng, không phải thông điệp mặc định do Tomcat bảo đảm phát ra. Mỗi ứng dụng có thể dùng logger, định dạng và file khác nhau.

Nếu gặp thông báo như:

```text
SEVERE org.apache.catalina.core.StandardContext.startInternal
One or more listeners failed to start.
Full details will be found in the appropriate container log file
```

hãy tìm stack trace chi tiết ở log Context hoặc log ứng dụng tương ứng. Lỗi có thể do listener ném exception, cấu hình framework sai, dependency không sẵn sàng hoặc tài nguyên JNDI không tìm thấy.

Cũng cần kiểm tra các Servlet có load-on-startup. Nếu Servlet chỉ khởi tạo ở request đầu tiên, ứng dụng có thể deploy thành công nhưng lỗi chỉ xuất hiện khi endpoint đầu tiên được gọi.

## 9. Giai đoạn 6: Connector start và Server startup complete

Connector thường được init trong quá trình khởi tạo Server và start khi Service bắt đầu. Khi protocol endpoint start thành công, Tomcat mở hoặc bind socket để nhận kết nối.

Ví dụ log:

```text
INFO org.apache.coyote.AbstractProtocol.start
Starting ProtocolHandler ["http-nio-8080"]

INFO org.apache.catalina.startup.Catalina.start
Server startup in [4,820] milliseconds
```

Nếu có HTTPS hoặc nhiều Connector, có thể xuất hiện nhiều dòng Starting ProtocolHandler với tên protocol và cổng khác nhau.

Những thông điệp cần phân biệt:

- Initializing ProtocolHandler: tạo và cấu hình protocol handler.
- Starting ProtocolHandler: bắt đầu endpoint; nếu thành công, Connector có thể nhận kết nối.
- Server startup in: hoàn tất quá trình start Server.
- HTTP health check thành công: ứng dụng thực tế đã phản hồi theo endpoint được kiểm tra.

Nếu Connector không bind được cổng, thường có exception như:

```text
SEVERE org.apache.tomcat.util.net.AbstractEndpoint.bind
Failed to bind to [http-nio-8080]

java.net.BindException: Address already in use
```

Hãy kiểm tra tiến trình đang giữ cổng, địa chỉ bind, cấu hình trùng cổng giữa các instance và quyền sử dụng cổng. Đừng chỉ đổi port khi chưa xác định service nào đang dùng cổng đó.

Nếu Server startup complete nhưng không truy cập được, kiểm tra tiếp:

- Connector đã start trên đúng địa chỉ và port chưa?
- Firewall, security group hoặc network policy có cho phép kết nối không?
- Reverse proxy/load balancer có trỏ đến đúng upstream không?
- Host header có khớp virtual host không?
- Context path và endpoint có chính xác không?
- Ứng dụng có thật sự hoàn tất khởi tạo không?

## 10. Đọc log khởi động theo dòng thời gian

Cách đọc hiệu quả là tạo một timeline từ timestamp, logger và nội dung. Ví dụ tổng hợp:

```text
08:15:00.010 INFO VersionLoggerListener
Server version name: Apache Tomcat/10.1.x

08:15:00.120 INFO Catalina
Initializing ProtocolHandler ["http-nio-8080"]

08:15:00.300 INFO StandardService
Starting service [Catalina]

08:15:00.410 INFO StandardEngine
Starting Servlet engine: [Apache Tomcat/10.1.x]

08:15:00.520 INFO HostConfig
Deploying web application archive [/opt/tomcat/webapps/orders.war]

08:15:02.100 INFO HostConfig
Deployment of web application archive [/opt/tomcat/webapps/orders.war]
has finished in [1,580] ms

08:15:02.200 INFO AbstractProtocol
Starting ProtocolHandler ["http-nio-8080"]

08:15:02.450 INFO Catalina
Server startup in [2,440] milliseconds
```

Đây là timeline giả lập để minh họa. Một phiên bản hoặc cấu hình khác có thể ghi log theo thứ tự, tên logger hoặc thời lượng khác.

Khi phân tích log thật:

1. Xác định dòng đầu tiên của lần khởi động bằng timestamp và thông tin version.
2. Ghi lại CATALINA_BASE và Java version để tránh đọc nhầm log của instance khác.
3. Tìm các mốc Service, Engine, HostConfig, Context và ProtocolHandler.
4. Đánh dấu tất cả SEVERE, WARNING và stack trace trong khoảng startup.
5. Tìm dòng Caused by sâu nhất có liên quan đến lỗi đầu tiên.
6. Xác định Context nào đã deploy thành công, Context nào thất bại.
7. Kiểm tra Connector nào đã start và cổng nào đang lắng nghe.
8. Gọi health endpoint để xác nhận ứng dụng sẵn sàng.

Không nên sắp xếp log chỉ theo thứ tự file nếu nhiều handler ghi riêng hoặc log được thu thập từ nhiều tiến trình. Dùng timestamp, instance identifier, PID, hostname và correlation context nếu có để ghép đúng sự kiện.

## 11. Lọc log trên Linux và Windows

Trên Linux, có thể theo dõi log khi khởi động:

```bash
tail -f "$CATALINA_BASE/logs/catalina.out"
```

Tìm các mốc quan trọng trong file Catalina:

```bash
grep -E "Starting service|Starting Servlet engine|Deploying|Deployment|Starting ProtocolHandler|Server startup|SEVERE|WARNING|Caused by" \
  "$CATALINA_BASE"/logs/catalina*.log
```

Nếu chạy dưới systemd, log stdout/stderr của service có thể xem bằng:

```bash
journalctl -u tomcat -b
```

Tên service tomcat chỉ là ví dụ; dùng đúng unit name của máy chủ. Nếu log được ghi vào file riêng, journalctl không nhất thiết chứa toàn bộ JULI output.

Trên Windows PowerShell, có thể đọc các file log mới nhất:

```powershell
Get-ChildItem "$env:CATALINA_BASE\logs\catalina*.log" |
    Sort-Object LastWriteTime -Descending |
    Select-Object -First 3

Get-Content "$env:CATALINA_BASE\logs\catalina.YYYY-MM-DD.log" -Tail 200 -Wait
```

Thay YYYY-MM-DD bằng tên file thực tế. Khi chạy Tomcat dưới dạng Windows Service, hãy kiểm tra cấu hình logging của service wrapper và Event Viewer nếu tiến trình không tạo được log Catalina.

Các lệnh trên là ví dụ thao tác. Cần chọn đúng CATALINA_BASE và file log của instance đang điều tra; nhiều instance có thể ghi các file cùng tên ở thư mục base khác nhau.

## 12. Chẩn đoán các lỗi startup thường gặp

| Dấu hiệu trong log | Giai đoạn | Hướng điều tra |
|---|---|---|
| Không tìm thấy Java executable | OS / JVM launch | JAVA_HOME, PATH, quyền và service environment |
| JVM không nhận tham số | JVM init | Kiểm tra cú pháp JVM options, phiên bản Java và memory flags |
| XML parse error trong server.xml | Catalina init | Dòng/cột XML, thẻ đóng, cấu trúc và thuộc tính |
| ClassNotFoundException khi init component | Server / Service init | Classpath, thư viện, tên class và classloader |
| Address already in use | Connector start | PID đang giữ cổng, bind address, cổng trùng |
| Keystore hoặc SSLHostConfig error | Connector init/start | File keystore, password, certificate chain, quyền đọc và cấu hình TLS |
| Deployment failed / Context failed to start | Host / Context deploy | WAR, Context descriptor, web.xml, listener, JNDI và log ứng dụng |
| One or more listeners failed to start | Web application init | Stack trace của ServletContextListener và dependency |
| Server startup complete nhưng endpoint lỗi | Readiness / application | Context path, Host header, health endpoint, proxy và dependency |
| Startup mất nhiều thời gian | Bất kỳ giai đoạn nào | Đo khoảng thời gian giữa các mốc, deploy từng WAR và tác vụ khởi tạo |

Một số tình huống thực tế:

**Tomcat không có log Catalina:** kiểm tra service manager, Java executable, quyền file, stdout/stderr và cấu hình CATALINA_BASE. Có thể tiến trình chưa vào được Bootstrap hoặc không ghi được log.

**Tomcat có Starting service nhưng không có Starting ProtocolHandler:** kiểm tra exception ở Connector, bind address, port, protocol handler và TLS. Nếu có nhiều Connector, xác định chính xác Connector nào thất bại.

**Một WAR không khởi động:** tìm tên WAR/Context trong HostConfig và localhost log; đọc stack trace của listener, filter, servlet hoặc framework. Kiểm tra JNDI resource và dependency mà ứng dụng cần lúc startup.

**Server startup complete nhưng health check thất bại:** kiểm tra Context đã deploy, ứng dụng đã hoàn tất khởi tạo, Host header, proxy route và dependency. Đừng dùng riêng trạng thái process để đánh dấu instance sẵn sàng.

**Startup chậm sau khi nâng cấp:** so sánh timeline trước/sau, số WAR, thời gian deploy từng ứng dụng, class scanning, logging, JNDI và thời gian kết nối dependency. Tìm giai đoạn tăng thời gian trước khi tăng timeout một cách chung chung.

## 13. Logging level, dung lượng và bảo vệ thông tin

Khi cần tìm hiểu startup sâu hơn, có thể tăng mức log cho package cụ thể trong logging.properties. Không nên bật FINEST cho toàn bộ Catalina và Coyote trên production trong thời gian dài vì lượng log lớn có thể làm tăng I/O, dung lượng lưu trữ và chi phí xử lý.

Một số nguyên tắc:

- Tăng log level có phạm vi cho đúng package hoặc handler cần điều tra.
- Khôi phục log level sau khi hoàn tất troubleshooting.
- Bảo đảm log rotation, retention và giám sát dung lượng filesystem.
- Không ghi password, access token, cookie, session ID hoặc private key vào log.
- Đồng bộ timezone giữa máy chủ, container runtime, proxy và hệ thống log tập trung.
- Dùng PID, hostname, CATALINA_BASE hoặc instance name để phân biệt log khi chạy nhiều instance.
- Lưu stack trace đầy đủ trong quá trình điều tra; không chỉ lưu dòng exception đầu tiên.
- Phân biệt log của Tomcat với log do ứng dụng và service manager tạo ra.

Khi chuyển log sang hệ thống tập trung, giữ timestamp gốc và metadata instance. Nếu hệ thống gom log nhiều node, timestamp sai hoặc thiếu hostname có thể làm timeline startup bị ghép nhầm giữa các máy.

## 14. Checklist đọc log trước khi kết luận Tomcat đã sẵn sàng

- [ ] Xác nhận đúng PID, Java version, CATALINA_HOME và CATALINA_BASE.
- [ ] Tìm được log đầu tiên của lần khởi động hiện tại.
- [ ] Đọc các mốc Bootstrap/Catalina và init Server.
- [ ] Xác nhận Service và Engine bắt đầu.
- [ ] Xác nhận các Host và web application quan trọng đã deploy.
- [ ] Kiểm tra listener, filter, servlet và framework initialization của ứng dụng.
- [ ] Xác nhận mọi Connector cần thiết đã start và bind đúng cổng.
- [ ] Kiểm tra SEVERE, WARNING, stack trace và Caused by.
- [ ] Gọi health endpoint qua đường truy cập thực tế, gồm cả reverse proxy nếu có.
- [ ] Kiểm tra dependency thiết yếu như database và dịch vụ ngoài.
- [ ] Theo dõi log sau startup để phát hiện lỗi phát sinh khi nhận request đầu tiên.

Đọc log theo giai đoạn giúp chuyển một file log dài thành timeline có thể kiểm chứng. Hãy bắt đầu từ môi trường tiến trình và JVM, theo dõi Catalina/Server/Service, xem quá trình deploy từng Context, rồi xác nhận Connector và health endpoint. Cách đọc này giúp phân biệt lỗi khởi động máy chủ, lỗi triển khai một ứng dụng và lỗi readiness sau khi Tomcat đã chạy.
