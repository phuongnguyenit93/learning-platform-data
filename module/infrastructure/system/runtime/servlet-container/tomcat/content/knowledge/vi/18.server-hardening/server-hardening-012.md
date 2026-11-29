# Rà soát cấu hình đặc quyền và tính năng không cần thiết

Một Apache Tomcat có thể chạy ứng dụng web Java ổn định nhưng vẫn để lộ những khả năng không cần thiết: tài khoản hệ điều hành có quyền quá rộng, giao diện quản trị truy cập được từ Internet, AJP hoặc JMX đang lắng nghe ngoài mạng nội bộ, chức năng hot-deploy không được kiểm soát, hay một Context được cấp đặc quyền chỉ vì cấu hình cũ. Các khả năng này có thể không gây lỗi ngay lập tức, nhưng làm tăng bề mặt tấn công và phạm vi thiệt hại nếu tài khoản, WAR hoặc thành phần mạng bị xâm nhập.

**Server hardening** là quá trình giảm quyền và chức năng xuống mức cần thiết cho workload, rồi xác minh rằng ứng dụng vẫn hoạt động đúng. Việc này không đồng nghĩa với tắt mọi thứ hoặc sao chép một file server.xml “an toàn tuyệt đối”. Một Connector dùng cho health check, một Realm quản lý danh tính hay một Manager được bảo vệ phục vụ CI/CD có thể cần thiết. Điều quan trọng là có **lý do nghiệp vụ, chủ sở hữu, ranh giới truy cập và phép kiểm chứng** cho mỗi khả năng đang bật.

Bài học thuộc chương **Bảo vệ máy chủ** của module RUNTIME_SERVLET_CONTAINER_TOMCAT. Trong lộ trình hiểu Apache Tomcat như servlet container cho ứng dụng Java, từ Connector, lifecycle, classloader, WAR, session, JNDI đến TLS, logging, giám sát, hiệu năng và xử lý sự cố production, bài này tập trung vào rà soát các quyền đặc biệt và tính năng chưa cần dùng: phát hiện, đánh giá rủi ro, thay đổi ít nhất, kiểm chứng và rollback.

## 1. Phân biệt bề mặt tấn công, quyền và chức năng

Ba khái niệm cần rà soát song song:

| Khái niệm | Ví dụ trong Tomcat | Hậu quả nếu quản lý yếu |
|---|---|---|
| Bề mặt tấn công | HTTPS/HTTP/AJP/JMX connector, Manager, Host Manager, endpoint debug | Có thêm đường để kẻ tấn công gửi request hoặc thực hiện thao tác |
| Đặc quyền | User chạy JVM, quyền ghi vào appBase, tài khoản Manager, quyền JMX, Context privileged | Một sai sót hoặc credential lộ có thể dẫn tới hành động vượt nhu cầu |
| Tính năng không cần thiết | Example apps, remote deployment, autoDeploy, TRACE, listing, debug listener | Tăng độ phức tạp và số điểm cần vá, giám sát, bảo vệ |

Một hướng tiếp cận thực tế là **least privilege** (quyền tối thiểu) kết hợp **minimum functionality** (chỉ bật năng lực cần dùng). Đừng chỉ hỏi “Có chức năng này không?”, mà hỏi “Ai cần, vào thời điểm nào, từ địa chỉ nào, với quyền nào, và nếu tắt sẽ ảnh hưởng gì?”.

### 1.1. Threat model tối giản

Giả sử một dịch vụ Inventory chạy trên Tomcat, nhận HTTPS từ load balancer, dùng DataSource JNDI và triển khai WAR qua pipeline. Mục tiêu:

- Người dùng chỉ truy cập API qua đường HTTPS được công bố.
- Pipeline triển khai chỉ được ghi đúng artifact và kích hoạt rollout đã duyệt.
- Nhân viên vận hành được xem log/metrics nhưng không mặc nhiên có quyền deploy WAR hay thực thi mã.
- Tomcat JVM không có quyền root/Administrator hoặc ghi tùy ý vào toàn bộ hệ thống.
- AJP, debug port, remote JMX và trang Manager không được mở nếu không dùng.
- Secret, private key và cấu hình nhạy cảm không bị lộ qua web root/log.

Nếu hệ thống có yêu cầu khác, ví dụ Apache httpd dùng AJP hoặc đội vận hành dùng Manager qua VPN, cần thiết kế biện pháp bảo vệ tương ứng thay vì tắt một thành phần thiết yếu.

### 1.2. Sơ đồ ranh giới

~~~mermaid
flowchart TD
    U[Client Internet] --> L[Load balancer / reverse proxy]
    L --> C[Tomcat HTTP(S) Connector]
    C --> W[Ứng dụng Inventory]
    W --> D[(Database)]
    O[Operator / CI qua mạng quản trị] --> M[Manager hoặc management API khi được phép]
    M --> T[Tomcat management plane]
    S[Service account không đặc quyền] --> P[Tomcat process]
    P --> R[Chỉ đọc WAR/config/key cần thiết]
    P --> X[Chỉ ghi logs/temp/work được phép]
~~~

Các đường kết nối là sơ đồ trách nhiệm, không mô tả yêu cầu mở mọi mũi tên trên cùng hệ thống. Mạng quản trị phải có kiểm soát truy cập riêng. Database và secret store phải xác thực ứng dụng theo danh tính đã cấp, không chỉ dựa vào việc request đi từ một địa chỉ IP của Tomcat.

## 2. Quy trình kiểm kê trước khi thay đổi

Hardening nên bắt đầu bằng một bảng kiểm kê có bằng chứng. Với mỗi instance:

1. Xác định phiên bản Tomcat, Java runtime và lịch cập nhật bảo mật.
2. Xác định CATALINA_HOME, CATALINA_BASE, PID, account chạy JVM và cách khởi động (systemd, Windows Service, container).
3. Liệt kê cổng TCP đang lắng nghe và thành phần thực sự giữ cổng.
4. Xác định Engine/Host/Context, WAR, Manager/Host Manager và những endpoint vận hành còn cần.
5. Ghi nhận Connector HTTP/HTTPS/AJP, shutdown port, JMX remote và debugging.
6. Xác định tài khoản, role, Realm, ACL thư mục, khóa riêng TLS và JNDI credentials.
7. Xác định CI/CD deploy thế nào, ai được thay WAR và rollback ra sao.
8. Ghi baseline health, login/session, TLS, traffic thực tế và monitoring.

Không chỉnh cấu hình chỉ bằng cách nhìn một file server.xml nếu Tomcat đang dùng CATALINA_BASE riêng hoặc có nhiều instance. Một số cấu hình tới từ environment/system properties, deployment descriptor, application framework, reverse proxy hoặc image/container runtime.

### 2.1. Mẫu hồ sơ kiểm kê

| Hạng mục | Cần ghi | Ví dụ minh họa |
|---|---|---|
| Instance | Tên môi trường và đường dẫn CATALINA_BASE | inventory-prod-01 |
| Runtime | Tomcat/JDK build đang chạy | Ghi version thực tế, không suy từ folder |
| Account | Service user và các nhóm hệ điều hành | tomcat-svc, không có sudo |
| Listener | Địa chỉ bind và cổng | 127.0.0.1:8080, không có AJP |
| Quản trị | Manager/JMX/SSH, nơi và người được truy cập | Chỉ qua VPN hoặc không dùng |
| Deployment | Cách phát hành WAR và quyền ghi | Pipeline với artifact bất biến |
| TLS | Nơi terminate TLS, chứng chỉ và key owner | Load balancer hoặc Tomcat |
| Cấu hình | server.xml, context.xml, web.xml, JVM flags | Có quản lý phiên bản và rollback |

Giá trị trong bảng phải được thu thập từ môi trường, không phải lấy ví dụ minh họa làm cấu hình chuẩn.

## 3. Chạy Tomcat với quyền hệ điều hành tối thiểu

Tomcat là JVM chạy mã ứng dụng, thư viện và có thể nạp WAR mới. Nếu process chạy với quyền root hoặc tài khoản Windows Administrator, một lỗ hổng remote code execution trong ứng dụng có thể thừa hưởng những quyền đó.

### 3.1. Tài khoản riêng cho dịch vụ

Các nguyên tắc:

- Dùng user/service account riêng không có quyền đăng nhập tương tác nếu không cần.
- Không cấp sudo/Administrator cho service account để tiện thao tác.
- Chỉ cấp quyền đọc binary, config, WAR, certificate/key cần thiết.
- Chỉ cấp quyền ghi các thư mục thực sự cần, thường là logs, temp, work và thư mục dữ liệu được xác định rõ.
- Không dùng cùng một tài khoản toàn quyền cho CI runner, Tomcat và quản trị database.
- Tách quyền **triển khai** (thay artifact) khỏi quyền **thực thi** (chạy JVM).

Một thiết kế thư mục có thể như:

~~~text
/opt/tomcat/current/               binary, chỉ đọc đối với service
/srv/tomcat/inventory/conf/         cấu hình, chỉ đọc đối với service
/srv/tomcat/inventory/webapps/      WAR, chỉ ghi qua pipeline
/srv/tomcat/inventory/logs/         service có quyền ghi
/srv/tomcat/inventory/temp/         service có quyền ghi
/srv/tomcat/inventory/work/         service có quyền ghi
/srv/tomcat/inventory/secrets/      key/secret, đọc hạn chế
~~~

Đây là mô hình mục tiêu. Trong một cấu hình có unpackWARs=true hoặc autoDeploy, Tomcat có thể cần quyền ghi vào thư mục expanded app; vì vậy phải xác định cách triển khai và trạng thái hiện tại trước khi siết ACL, không thay chmod hàng loạt khiến WAR không còn deploy.

### 3.2. Không chạy JVM dưới root chỉ để bind cổng 443

Cổng thấp như 443 có thể yêu cầu quyền đặc biệt tùy hệ điều hành. Các lựa chọn có thể gồm:

- Để reverse proxy/load balancer bind 443; Tomcat lắng nghe cổng không đặc quyền phía sau.
- Dùng capability được giới hạn và cơ chế khởi tạo phù hợp nếu hệ điều hành hỗ trợ.
- Đặt quy tắc chuyển tiếp port được quản lý bởi hệ thống mạng.

Không cấp toàn bộ quyền root cho một web application chỉ vì cần cổng 443. Nếu dùng Linux capability như CAP_NET_BIND_SERVICE, phải giới hạn đúng tiến trình, tránh cấp rộng các capability khác và kiểm thử cách runtime/JVM nhận quyền.

### 3.3. Windows Service và container

Trên Windows, dùng service account chuyên biệt thay vì LocalSystem nếu không có yêu cầu đặc biệt; cấu hình ACL của thư mục binary, log, keystore và deployment riêng. Trong container, chạy non-root khi có thể, dùng filesystem read-only và mount volume ghi theo đúng nhu cầu. Các thiết lập như rootless container hoặc Kubernetes securityContext không thay thế việc rà soát quyền của chính Tomcat.

### 3.4. Ngăn leo thang qua file permission

Kiểm tra định kỳ:

- Có user không đáng tin cậy nào ghi được vào WAR, WEB-INF/lib hoặc thư mục Common lib không?
- Có user không đáng tin cậy nào sửa được server.xml, catalina.properties, Realm hoặc Context XML không?
- Có file certificate private key hoặc password file bị world-readable không?
- Có symlink trong vùng ứng dụng trỏ tới khu vực nhạy cảm ngoài appBase không?
- Có backup chứa mật khẩu trong thư mục được Tomcat phục vụ qua HTTP không?

Quyền ghi vào appBase hoặc Common lib là quyền có thể thay đổi mã được JVM chạy. Quyền ghi vào cấu hình Realm/Manager có thể dẫn tới cấp quyền quản trị trái phép. Những quyền này phải được xem là **quyền triển khai mã**, không phải quyền bảo trì file thông thường.

## 4. Rà soát các Connector và cổng mạng

Một cổng mạng đang mở là một giao diện tiếp nhận dữ liệu. Không phải mọi cổng Tomcat đều cần công khai:

| Interface | Mục đích | Nếu không cần | Nếu cần |
|---|---|---|---|
| HTTP Connector | Ứng dụng web/health hoặc traffic từ proxy | Bỏ cấu hình hoặc không mở tới mạng không tin cậy | Bind đúng IP, giới hạn firewall, bảo vệ TLS tại điểm thích hợp |
| HTTPS Connector | Trực tiếp nhận TLS | Bỏ nếu TLS terminate toàn bộ ở proxy và không dùng upstream TLS | Chứng chỉ, TLS versions, hostname/SNI, quyền private key |
| AJP Connector | Kết nối từ front-end hỗ trợ AJP | Gỡ hoặc vô hiệu hóa | Bind private interface, secret và mạng tin cậy |
| Shutdown listener | Cơ chế shutdown bằng TCP của Tomcat truyền thống | Cân nhắc port=-1 nếu dùng cơ chế stop khác | Giới hạn loopback và quyền host |
| Remote JMX | Quản trị/JVM monitoring | Không bật | Authentication, TLS, địa chỉ và firewall giới hạn |
| JDWP debug | Debug JVM từ xa | Không bật trong production thường trực | Chỉ dùng cửa sổ chẩn đoán, network isolation và quyền truy cập hạn chế |

### 4.1. Bind interface thay vì chỉ tin firewall

Ví dụ một Connector chỉ nhận traffic từ loopback:

~~~xml
<Connector
    address="127.0.0.1"
    port="8080"
    protocol="HTTP/1.1"
    connectionTimeout="20000" />
~~~

Nếu proxy chạy trên máy khác, loopback sẽ khiến proxy không kết nối được; khi đó dùng địa chỉ backend private cùng firewall/network policy. Đừng chỉ đặt port=8080 rồi giả định Tomcat chỉ nghe nội bộ: giá trị address bị bỏ trống có thể khiến connector bind trên nhiều interface theo môi trường.

### 4.2. HTTP và HTTPS có cần bật đồng thời?

Nếu proxy đã terminate HTTPS và gửi HTTP trên mạng nội bộ được bảo vệ, Tomcat có thể chỉ cần một HTTP Connector backend. Nếu compliance yêu cầu mã hóa cả chặng proxy–Tomcat, cần HTTPS/mTLS giữa các hop. Không mở thêm HTTPS Connector mặc định chỉ vì hướng dẫn mẫu có cổng 8443.

Nếu Tomcat trực tiếp cung cấp HTTPS, cần đánh giá có thật sự cần HTTP Connector để redirect không. Mọi cổng public phải có lý do, chính sách firewall và giám sát.

### 4.3. Cách quan sát cổng lắng nghe

Linux:

~~~bash
ss -ltnp
~~~

Windows PowerShell:

~~~powershell
Get-NetTCPConnection -State Listen |
    Select-Object LocalAddress,LocalPort,OwningProcess
~~~

Kết quả cổng phải được đối chiếu PID đúng Tomcat instance. Lệnh có thể cần quyền phù hợp để xem tiến trình sở hữu socket. Nếu chạy trong container, địa chỉ lắng nghe bên trong container chưa cho biết cổng nào đã được publish bên ngoài.

## 5. AJP: loại bỏ nếu không sử dụng

AJP là giao thức phục vụ tích hợp với một số reverse proxy/web server. Nó không phải endpoint HTTP thông thường dành cho browser. Nếu hệ thống chỉ dùng HTTP/HTTPS Connector, không có lý do duy trì thêm AJP port.

### 5.1. Rủi ro và nguyên tắc

AJP cho phép front-end chuyển request cùng một số metadata đặc biệt cho Tomcat. Nếu cấu hình lắng nghe rộng và mạng cho phép người không đáng tin cậy kết nối, kẻ tấn công có thể khai thác bề mặt AJP, bypass giả định về proxy hoặc lợi dụng những lỗ hổng đã được công bố trong các bản Tomcat cũ. Việc vá bản Tomcat là bắt buộc, nhưng **cô lập AJP khỏi Internet vẫn cần thiết**.

Với ứng dụng không dùng AJP, loại bỏ Connector tương ứng trong cấu hình có hiệu lực và xác nhận cổng không còn lắng nghe sau restart. Không chỉ che cổng trong security group rồi để chức năng dư thừa hoạt động mãi.

### 5.2. Khi bắt buộc dùng AJP

Ví dụ cấu trúc minh họa cho front-end ở cùng máy:

~~~xml
<Connector
    protocol="AJP/1.3"
    address="127.0.0.1"
    port="8009"
    secretRequired="true"
    secret="REPLACE_WITH_INJECTED_SECRET" />
~~~

Giá trị REPLACE_WITH_INJECTED_SECRET **chỉ là placeholder**, không được sử dụng làm mật khẩu thật. Trong triển khai thực tế, cung cấp bí mật thông qua cơ chế cấu hình/secret management được kiểm soát; không commit bí mật vào source. Nếu front-end ở máy khác, bind tới địa chỉ private và giới hạn firewall/chính sách mạng ở cả hai đầu thay vì loopback.

Trong Tomcat 10.1, secretRequired mặc định là true. Khi cơ chế này bật, Connector phải có secret phù hợp; front-end phải gửi cùng secret. Không thay secretRequired thành false chỉ để khắc phục lỗi kết nối AJP nếu chưa đánh giá và phê duyệt rủi ro.

Kiểm tra thêm:

- Front-end thực sự dùng AJP, không phải HTTP proxy thông thường.
- AJP chỉ nghe trên interface đã dự kiến.
- Secret được lưu trữ, rotation và kiểm soát quyền đọc.
- Firewall chỉ cho front-end hợp lệ truy cập.
- Không có AJP route nào public qua load balancer hoặc port publishing.
- Tomcat được cập nhật theo security advisory của nhánh đang sử dụng.

## 6. Shutdown port và phương thức dừng Tomcat

Tomcat truyền thống có thể mở TCP shutdown listener được cấu hình tại phần tử Server, thường dùng để nhận shutdown command từ công cụ cục bộ. Ví dụ:

~~~xml
<Server port="8005" shutdown="SHUTDOWN">
    <!-- Service và Connector -->
</Server>
~~~

Không xem shutdown command như một giao thức quản trị an toàn cho mạng công khai. Nếu không cần cơ chế shutdown TCP, có thể cấu hình:

~~~xml
<Server port="-1">
    <!-- Các thành phần khác của Server -->
</Server>
~~~

Giá trị port=-1 vô hiệu hóa shutdown listener. Tuy nhiên, **cách dừng Tomcat phải được điều chỉnh theo**: cơ chế gửi shutdown command qua cổng sẽ không còn hoạt động. Hãy dùng service manager/orchestrator gửi tín hiệu hoặc API vòng đời phù hợp, bảo đảm Tomcat có thời gian graceful shutdown.

Sau khi thay đổi, thử chu trình:

1. Khởi động Tomcat và kiểm tra shutdown TCP port đã đóng.
2. Dùng systemd/Windows Service/container orchestrator để yêu cầu dừng theo thiết kế.
3. Quan sát Context cleanup, dừng thread, xử lý request đang chạy và đóng kết nối.
4. Khởi động lại và xác minh readiness.

Đừng đặt port=-1 rồi kỳ vọng lệnh catalina.sh stop vẫn hoạt động theo cách cũ mà không kiểm tra. Cũng đừng mở cổng shutdown ra mạng chỉ để hỗ trợ script dừng ứng dụng từ xa.

## 7. Management plane: Manager, Host Manager, JMX và debug

Một lỗi vận hành thường gặp là cùng một endpoint vừa phục vụ khách hàng vừa cho phép deploy WAR, tạo virtual Host, chạy JMX operation hoặc gắn remote debugger. Các giao diện này có quyền và rủi ro khác hẳn API nghiệp vụ.

### 7.1. Manager và Host Manager

Tomcat Manager hỗ trợ deploy, undeploy, start, stop, xem trạng thái và một số thao tác quản trị ứng dụng. Host Manager hỗ trợ quản lý virtual host. Trong một số bản phân phối, các webapp này có sẵn trong appBase; việc có sẵn trên disk không bảo đảm chúng đang public, nhưng phải kiểm tra route và quyền truy cập thực tế.

Khuyến nghị:

- Nếu CI/CD hoặc operator **không dùng** Manager/Host Manager, gỡ chúng khỏi tập ứng dụng được deploy hoặc cấu hình để chúng không có đường truy cập.
- Nếu cần, chỉ cho phép từ mạng quản trị/VPN, dùng TLS và hạn chế network layer.
- Không đưa Manager/Host Manager ra Internet rồi chỉ dựa vào mật khẩu mạnh.
- Không dùng tài khoản quản lý Tomcat làm tài khoản người dùng nghiệp vụ.
- Chỉ cấp role quản lý đúng tác vụ, ghi nhận ai có quyền deploy và thu hồi khi không cần.
- Không cấp đồng thời nhiều role quản trị cho cùng tài khoản nếu không có nhu cầu cụ thể.

Các role điển hình:

| Role | Năng lực chính | Nguy cơ |
|---|---|---|
| manager-gui | Truy cập giao diện Manager HTML | Quản lý ứng dụng qua UI |
| manager-script | Truy cập text API của Manager | Tự động hóa deploy, thay mã chạy |
| manager-jmx | Truy cập JMX proxy qua Manager | Gọi operation quản trị |
| manager-status | Xem trạng thái | Ít quyền hơn nhưng vẫn lộ thông tin runtime |
| admin-gui / admin-script | Quyền trong Host Manager | Thay đổi cấu hình virtual host |

Tài khoản có quyền triển khai WAR nên được coi là tài khoản có khả năng đưa mã thực thi vào JVM. Nó không chỉ là “quyền chỉnh giao diện”.

### 7.2. Giới hạn theo địa chỉ với Valve nhưng không thay firewall

Ví dụ mô hình giới hạn truy cập ứng dụng quản trị từ loopback:

~~~xml
<Context privileged="true">
    <Valve
        className="org.apache.catalina.valves.RemoteAddrValve"
        allow="127\.0\.0\.1|::1" />
</Context>
~~~

Đây là ví dụ **cho Context quản trị đặc thù của Tomcat**, không phải lý do đặt privileged=true trên ứng dụng Inventory. Mẫu allow phải được kiểm tra trên đúng dạng địa chỉ IP Tomcat nhận sau proxy. Nếu proxy đứng trước, Tomcat có thể nhìn thấy IP proxy thay vì IP người dùng, dẫn tới rule quá rộng hoặc vô tình chặn operator.

Không chỉ dựa vào RemoteAddrValve. Hãy kết hợp firewall, mạng quản trị và authentication/authorization. Nếu cần dùng IP gốc từ forwarded header, phải cấu hình RemoteIpValve chỉ tin proxy được phê duyệt; header do client Internet tự khai không phải bằng chứng đáng tin cậy.

### 7.3. Tài khoản trong tomcat-users.xml

Nếu instance dùng MemoryRealm/UserDatabaseRealm với file user nội bộ, kiểm tra file khai báo role/user và quyền đọc. Không giữ tài khoản mẫu hoặc mật khẩu dễ đoán. Không đưa mật khẩu vào web root, repository hay log.

Ưu tiên hệ thống quản lý danh tính có audit, rotation và quy trình thu hồi quyền nếu môi trường cần quản trị ở quy mô lớn. Dù tài khoản được lưu ở đâu, chỉ cấp role tối thiểu và kiểm tra thực tế endpoint nào sử dụng role đó.

### 7.4. Remote JMX

JMX có thể cung cấp metrics và MBean operations, trong đó một số operation có khả năng thay đổi runtime. Với nhu cầu chỉ đọc số liệu, cân nhắc exporter/agent cục bộ với quyền và network phù hợp thay cho remote JMX không được bảo vệ.

Nếu bật remote JMX:

- Dùng xác thực và phân quyền theo cơ chế được hỗ trợ.
- Bảo vệ TLS và xác minh certificate khi đi qua mạng không tin cậy.
- Bind qua mạng quản trị và giới hạn firewall.
- Kiểm soát cả các port RMI liên quan, không chỉ registry port.
- Không vô hiệu hóa authentication/SSL trong production theo hướng dẫn debug tạm thời.

Lệnh jcmd hoặc JMX local có thể hữu ích cho operator có quyền OS phù hợp; không cần mở remote JMX chỉ để xem heap/thread trên chính máy chạy Tomcat.

### 7.5. Java remote debug (JDWP)

JVM có thể chạy với Java Debug Wire Protocol cho IDE gắn vào. Debug interface có thể quan sát hoặc thay đổi trạng thái thực thi JVM, vì vậy không nên bật trong production thường trực.

Rà soát JVM options như:

~~~text
-agentlib:jdwp=transport=dt_socket,server=y,...
~~~

Nếu buộc phải debug sự cố hiếm trong production, dùng cửa sổ bảo trì được phê duyệt, mạng cách ly và thời gian bật ngắn; ghi audit ai truy cập và tắt sau khi kết thúc. Không mặc định JDWP được bảo vệ giống HTTPS.

## 8. Context privileged, crossContext và Resource access

Một số thuộc tính Context ảnh hưởng trực tiếp đến ranh giới giữa ứng dụng và container.

### 8.1. privileged là gì?

Thuộc tính privileged của Context cho phép ứng dụng được đối xử như ứng dụng có đặc quyền với các servlet container-provided trong những trường hợp nhất định.

~~~xml
<Context privileged="false">
</Context>
~~~

Giá trị false là mặc định phù hợp cho ứng dụng web thông thường. Các ứng dụng quản trị đi kèm Tomcat có thể cần cấu hình privileged riêng; **không sao chép privileged=true sang WAR nghiệp vụ** chỉ để “tăng quyền” khi gặp lỗi.

privileged ở Context không đồng nghĩa JVM chạy root. Đây là loại quyền **bên trong container**, vẫn phải được rà soát vì có thể mở những khả năng không dành cho ứng dụng thông thường.

### 8.2. crossContext

crossContext cho phép ứng dụng sử dụng ServletContext.getContext để truy cập Context khác trên cùng virtual host theo quy tắc của Servlet container:

~~~xml
<Context crossContext="false">
</Context>
~~~

Nếu không có yêu cầu liên lạc giữa các Context bằng Servlet API, để false. Bật crossContext không phải cách chia sẻ authentication, session hoặc object Java an toàn giữa các ứng dụng. Nếu cần trao đổi dữ liệu giữa các service, ưu tiên API/message có kiểm soát identity và authorization rõ ràng.

### 8.3. allowLinking của WebResourceRoot

Tomcat WebResources có thể cấu hình cho phép tài nguyên ứng dụng đi theo symbolic link:

~~~xml
<Context>
    <Resources
        className="org.apache.catalina.webresources.StandardRoot"
        allowLinking="false" />
</Context>
~~~

Giá trị mặc định của allowLinking là false. Chỉ bật khi thật sự cần và đã kiểm tra ranh giới đường dẫn, quyền file và tác động tới static resources. Trên filesystem không phân biệt chữ hoa/thường, việc bật liên kết có thể tăng nguy cơ bypass kiểm soát tài nguyên hoặc đường dẫn.

Không dùng symlink vào thư mục secret/config ngoài web application để “tiện tải file” qua DefaultServlet. Tài nguyên public và dữ liệu bí mật phải có vùng lưu trữ, ACL và authorization riêng.

### 8.4. Cấu hình JNDI resource và secret

Một Context có thể chứa Resource cho DataSource hoặc mail service; file cấu hình đôi khi có password. Kiểm tra:

- Chỉ thành phần có quyền sở hữu mới đọc được secret.
- Không commit username/password thật vào Context XML.
- Resource không trỏ nhầm tới hệ thống production từ staging.
- Pool không sử dụng tài khoản database quá đặc quyền nếu ứng dụng chỉ cần CRUD giới hạn.
- Nếu secret được inject từ môi trường, bảo vệ cả log, biến môi trường và nơi lưu secret.

Đặt DataSource trong JNDI không tự làm database credential an toàn; đặc quyền của database account vẫn phải được thiết kế theo least privilege.

## 9. Triển khai WAR: giảm khả năng chạy mã ngoài quy trình phát hành

Một WAR là artifact có thể chứa servlet, filter, listener và thư viện thực thi. Nếu một người không tin cậy ghi được WAR vào appBase trong khi automatic deployment đang bật, đây có thể trở thành đường đưa mã vào Tomcat mà không cần quyền đăng nhập Manager.

### 9.1. autoDeploy, deployOnStartup và reloadable

Ví dụ mô hình có kiểm soát:

~~~xml
<Host
    name="localhost"
    appBase="webapps"
    deployOnStartup="true"
    autoDeploy="false"
    unpackWARs="true">
</Host>
~~~

Với deployOnStartup=true, Tomcat có thể triển khai artifact khi Host khởi động. Với autoDeploy=false, Host không tự động quét để triển khai lại khi tệp thay đổi trong quá trình chạy. Cấu hình này hữu ích khi thay đổi ứng dụng phải đi qua pipeline hoặc orchestration được điều phối.

**Không hiểu autoDeploy=false là đủ an toàn nếu appBase vẫn world-writable.** Tại lần khởi động tiếp theo, artifact độc hại vẫn có thể được phát hiện. Quyền file và quy trình kiểm soát phát hành là lớp bảo vệ quan trọng hơn.

Đối với Context, thuộc tính reloadable mặc định là false. Khi bật, Tomcat theo dõi một số thay đổi class/JAR và có thể reload ứng dụng; điều này tiện trong phát triển nhưng thường không cần trong production:

~~~xml
<Context reloadable="false">
</Context>
~~~

Không tắt reloadable hay autoDeploy mà không xác nhận cơ chế cập nhật hiện tại. Một số môi trường dựa vào automatic deployment; đổi cấu hình có thể khiến bản phát hành mới không xuất hiện sau khi copy WAR.

### 9.2. deployXML và copyXML

Các thuộc tính Host như deployXML và copyXML điều khiển việc Tomcat xử lý Context descriptor đóng gói trong WAR và sao chép nó ra XML base theo cơ chế triển khai.

Những điểm cần kiểm tra:

- Ứng dụng có thật sự cần META-INF/context.xml trong WAR không?
- Có Context descriptor bên ngoài WAR được team vận hành quản lý riêng không?
- Cấu hình embedded có yêu cầu Resource/JNDI hoặc các thuộc tính đặc quyền không?
- Ai có thể thay WAR và qua đó tác động đến Context metadata?
- Nếu cấm embedded descriptor, deployment có bị thiếu JNDI Resource hoặc thiết lập bắt buộc không?

Có thể cân nhắc hạn chế việc nhận cấu hình Context từ WAR không tin cậy; nhưng không đặt deployXML=false mù quáng vì nó có thể làm ứng dụng phụ thuộc metadata trong WAR không còn chạy đúng. Ưu tiên mô hình quản trị rõ: artifact bất biến, Context descriptor do operator quản lý và test đầy đủ sau mỗi thay đổi.

### 9.3. unpackWARs và exploded directory

unpackWARs quyết định Tomcat giải nén WAR hay chạy từ archive khi phù hợp. Đây là lựa chọn deployment/performance, không phải công tắc hardening duy nhất. Với unpackWARs=true, thư mục exploded được tạo lại khi redeploy; không chỉnh sửa class trực tiếp ở đó như cách phát hành chính thức.

Nếu cần tắt unpackWARs, phải thử JSP, static resource, class loading và thư viện phụ thuộc cấu trúc filesystem. Dù chạy trực tiếp từ WAR, việc cho một user không tin cậy thay file WAR vẫn là rủi ro nghiêm trọng.

### 9.4. Quyền với webapps, conf và Common lib

Một ma trận đơn giản:

| Đối tượng | Service account Tomcat | Pipeline/Operator triển khai | Người dùng khác |
|---|---|---|---|
| WAR được phát hành | Đọc, và ghi khi deployment model thật sự yêu cầu | Quyền ghi theo quy trình | Không ghi |
| CATALINA_HOME/lib, CATALINA_BASE/lib | Đọc | Thay đổi có phê duyệt/restart | Không ghi |
| server.xml, Realm, Context XML | Đọc | Chỉnh sửa có kiểm soát | Không đọc/ghi tùy tiện |
| Private key/secret | Đọc đúng file cần thiết | Rotation theo policy | Không đọc/ghi |
| logs, temp, work | Ghi theo nhu cầu | Đọc giám sát có kiểm soát | Không ghi |

Với container hoặc filesystem read-only, có thể mount writable volumes riêng cho logs/temp/work. Với exploded WAR, phải đánh giá nơi cần ghi trước khi siết hệ thống; nếu không, khởi động có thể lỗi do quyền file.

## 10. Chức năng mặc định và ứng dụng mẫu

Các bản phân phối Tomcat có thể chứa docs, examples, Manager hoặc Host Manager tùy cách cài đặt và gói phát hành. Không mặc định bản production nào cũng có, và không mặc định mọi thứ có sẵn trong filesystem đều được public.

### 10.1. Docs và examples

Ứng dụng examples có chức năng minh họa Servlet/JSP và endpoint không phục vụ nghiệp vụ production. Tài liệu docs có thể làm lộ phiên bản hoặc cấu hình tham khảo. Nếu không cần vận hành các ứng dụng này trên production, loại chúng khỏi tập ứng dụng triển khai. Nếu đội vận hành cần docs, có thể dùng bản offline hoặc nguồn tài liệu chính thức với quyền truy cập phù hợp.

Không xóa nhầm ROOT application của sản phẩm. Một Context tên ROOT có thể là ứng dụng nghiệp vụ chính. Hãy kiểm tra artifact, ownership và route trước khi gỡ.

### 10.2. DefaultServlet và directory listing

Tomcat DefaultServlet phục vụ static resources và có các thuộc tính như listings, readonly. Với nhu cầu thông thường:

- listings nên không cho liệt kê directory nếu không có chủ đích xuất bản nội dung.
- readonly nên giữ true để không mở các phương thức thay đổi tài nguyên tĩnh do DefaultServlet quản lý.
- Không đặt thư mục upload nhạy cảm vào vùng static resource có thể phục vụ trực tiếp mà không có authorization.

Ví dụ cấu hình Servlet được minh họa ở mức ý tưởng:

~~~xml
<servlet>
    <servlet-name>default</servlet-name>
    <servlet-class>org.apache.catalina.servlets.DefaultServlet</servlet-class>
    <init-param>
        <param-name>listings</param-name>
        <param-value>false</param-value>
    </init-param>
    <init-param>
        <param-name>readonly</param-name>
        <param-value>true</param-value>
    </init-param>
    <load-on-startup>1</load-on-startup>
</servlet>
~~~

Đây **không phải yêu cầu thêm một DefaultServlet thứ hai** vào mọi web.xml. Tomcat thường đã cấu hình DefaultServlet trong conf/web.xml, với nhiều giá trị mặc định phù hợp. Trước khi chỉnh, hãy đọc cấu hình hiệu lực và tránh tạo mapping xung đột hoặc vô tình loại các thiết lập hiện có.

### 10.3. HTTP TRACE

HTTP TRACE không phải chức năng ứng dụng nghiệp vụ thông thường. Với Tomcat HTTP Connector, allowTrace mặc định là false:

~~~xml
<Connector
    port="8080"
    protocol="HTTP/1.1"
    allowTrace="false" />
~~~

Không bật TRACE nếu không có yêu cầu chẩn đoán được phê duyệt. Đồng thời kiểm tra proxy hoặc API gateway ở phía trước, vì mỗi tầng có thể xử lý TRACE khác nhau. Nếu request trả 405 hoặc 403, xác định chính xác tầng từ chối và không kết luận chỉ từ một dòng config.

### 10.4. HTTP server headers và trang lỗi

Tomcat có thể đưa thông tin nhận dạng server hoặc stack trace vào response nếu cấu hình phù hợp. Hạn chế thông tin không cần thiết là tốt, nhưng **ẩn version không thay thế việc vá lỗ hổng**.

Ví dụ tại Host:

~~~xml
<Host name="localhost" appBase="webapps">
    <Valve
        className="org.apache.catalina.valves.ErrorReportValve"
        showReport="false"
        showServerInfo="false" />
</Host>
~~~

Valve này kiểm soát nội dung lỗi do Tomcat phát sinh theo đường xử lý của container; nó không tự loại bỏ dữ liệu nhạy cảm do ứng dụng trả ra trong body riêng. Đảm bảo application exception handler không đưa stack trace, credential, SQL hay đường dẫn nội bộ tới client.

Connector có các thuộc tính liên quan HTTP Server header và xpoweredBy. Không đặt banner tuỳ ý như một biện pháp chống tấn công chủ lực; cần ghi rõ header nào do Tomcat tạo, header nào do proxy thêm, và test response ở endpoint thật.

## 11. TLS, forwarded headers và vùng tin cậy của reverse proxy

Khi TLS terminate ở reverse proxy, Tomcat có thể thấy backend request là HTTP dù client kết nối HTTPS. Nếu dùng forwarded headers để xác định scheme, địa chỉ client hoặc redirect URL, phải giới hạn nguồn header này.

### 11.1. RemoteIpValve

RemoteIpValve cho phép Tomcat đọc thông tin client/scheme gốc từ các header do proxy gửi, với những điều kiện tin cậy được cấu hình. Rủi ro xảy ra khi một client Internet có thể tự đặt X-Forwarded-For hoặc X-Forwarded-Proto rồi Tomcat tin ngay như thông tin chính thống.

Nguyên tắc:

- Chỉ tin header từ proxy có địa chỉ trong tập đã cấu hình và được kiểm soát mạng.
- Proxy cần loại bỏ/ghi đè forwarded headers không đáng tin cậy từ client.
- Backend connector không được public để người dùng bỏ qua proxy.
- Kiểm thử trực tiếp và qua proxy các URL redirect, session Secure cookie và kiểm tra HTTPS.
- Đừng dùng IP address từ header chưa xác minh làm cơ chế authorization chính.

### 11.2. Bảo vệ session cookies

Session cookie có thể hoạt động như một bearer credential. Với môi trường HTTPS:

- Bật Secure khi cookie chỉ được gửi qua HTTPS.
- Dùng HttpOnly phù hợp để giảm truy cập từ JavaScript không cần thiết.
- Chọn SameSite theo nhu cầu ứng dụng/SSO và đánh giá CSRF.
- Đổi session ID khi nâng quyền hoặc sau login theo cơ chế authentication đang dùng.
- Có session timeout và invalidate phù hợp.

Security cookie attributes phụ thuộc vào Context, web.xml, framework, Tomcat version và proxy scheme. Không mặc định Secure sẽ được đặt đúng chỉ vì browser truy cập proxy bằng HTTPS.

### 11.3. Security response headers

Ứng dụng hoặc Tomcat HttpHeaderSecurityFilter có thể hỗ trợ những header như X-Content-Type-Options, X-Frame-Options và Strict-Transport-Security. Tuy nhiên:

- HSTS chỉ dùng có chủ đích trên HTTPS với tên miền/cấu trúc subdomain phù hợp.
- CSP thường cần thiết kế theo tài nguyên và script cụ thể của ứng dụng.
- X-Frame-Options và frame-ancestors của CSP cần phù hợp luồng nhúng hợp lệ.
- Tránh hai tầng proxy/Tomcat đặt header mâu thuẫn hoặc trùng giá trị khó kiểm soát.

Hãy xác định chủ sở hữu cấu hình header (proxy hoặc ứng dụng) để giảm drift. Không sao chép một bộ header “điểm tối đa” khiến login, iframe nghiệp vụ hoặc external API hỏng mà không có test.

## 12. Giới hạn tài nguyên và cấu hình dễ bị lạm dụng

Một instance chỉ cung cấp các Connector cần dùng vẫn có thể bị cạn thread, connection, bộ nhớ hoặc dung lượng log vì request bất thường. Hardening nên kiểm tra các giới hạn ở cấp Connector và ứng dụng, nhưng không đặt con số tùy tiện cho mọi workload.

### 12.1. Request size, parameter count và timeout

Các nhóm thiết lập đáng rà soát trong Tomcat HTTP Connector:

| Nhóm | Thuộc tính tiêu biểu | Rủi ro nếu cấu hình không phù hợp |
|---|---|---|
| Kết nối đồng thời | maxConnections, acceptCount | Cạn socket hoặc queue backlog; từ chối traffic hợp lệ |
| Thread xử lý | maxThreads hoặc Executor dùng chung | Thread exhaustion hoặc tăng memory khi tải cao |
| Kích thước header | maxHttpRequestHeaderSize | Header quá lớn tăng bộ nhớ/CPU và có thể bị lạm dụng |
| Form parameters | maxParameterCount, maxPostSize | Form lớn hoặc quá nhiều parameter gây chi phí parse |
| Thời gian chờ | connectionTimeout, keepAliveTimeout | Connection nhàn rỗi chiếm tài nguyên quá lâu |
| Request body xử lý lỗi | maxSwallowSize | Ảnh hưởng cách connection được tái sử dụng khi body bị từ chối |
| Upload | MultipartConfig, application limits, proxy limits | File lớn vượt budget disk/temp/memory |

Mỗi thuộc tính có đơn vị, giá trị mặc định, trường hợp đặc biệt và hành vi phụ thuộc protocol. Phải đọc tài liệu đúng phiên bản Tomcat trước khi thay đổi. Ví dụ một giới hạn của form-encoded POST không phải giới hạn tổng quát cho mọi JSON body; multipart upload có cơ chế giới hạn riêng.

Nếu đặt timeout quá ngắn, client mạng yếu hoặc upload hợp lệ có thể lỗi. Nếu đặt maxThreads quá cao, ứng dụng/blocking JDBC call có thể làm JVM và database quá tải. Vì vậy, dùng load test, error budget và dữ liệu phân phối request thực tế để chọn ngưỡng.

### 12.2. Upload và temp directory

Nếu ứng dụng cho phép upload:

- Giới hạn loại file, kích thước và số lượng theo use case.
- Lưu tệp ở vị trí không được phục vụ trực tiếp qua DefaultServlet nếu dữ liệu cần bảo vệ.
- Không sử dụng tên file do client đưa lên để tạo đường dẫn tuyệt đối mà không kiểm tra.
- Đặt quota, dung lượng và cleanup cho thư mục tạm.
- Quét file theo chính sách nội dung/malware phù hợp.
- Bảo vệ quyền thư mục upload, tránh đường đi từ upload tới WAR, WEB-INF/lib hoặc conf.

Tắt directory listing nhưng lưu upload public theo một URL có thể đoán được không đủ bảo vệ dữ liệu. Cần authorization cho việc tải nội dung và chính sách lưu trữ phù hợp.

### 12.3. Không vô hiệu hóa toàn bộ giới hạn để sửa lỗi

Một request bị từ chối vì quá nhiều tham số hay header không luôn là lý do nâng giá trị rất lớn hoặc đặt unlimited. Trước tiên xác định endpoint, client, kích thước hợp lệ và khả năng abuse. Kiểm tra cả giới hạn của reverse proxy, Tomcat và framework; đặt khác nhau có thể khiến client nhận các mã lỗi khó dự đoán.

## 13. Logging, metrics và thông tin nhạy cảm

Tăng cường bảo mật không chỉ là chặn request; còn là khả năng phát hiện truy cập bất thường mà không tự tạo rủi ro rò rỉ dữ liệu.

### 13.1. Access log

Tomcat AccessLogValve có thể ghi method, path, status, thời gian xử lý và remote address theo pattern đã chọn. Đây là nguồn hữu ích để quan sát lỗi 401/403/404, request tới endpoint quản trị hoặc traffic tăng bất thường.

Ví dụ cấu trúc:

~~~xml
<Host name="localhost" appBase="webapps">
    <Valve
        className="org.apache.catalina.valves.AccessLogValve"
        directory="logs"
        prefix="localhost_access_log"
        suffix=".txt"
        pattern="%h %l %u %t &quot;%r&quot; %s %b %D" />
</Host>
~~~

Đây là mẫu cho môi trường kiểm soát nội bộ; đường dẫn và retention phải phù hợp chính sách logging. Một đường request có thể chứa dữ liệu riêng tư nếu ứng dụng dùng query parameter không đúng cách. Không log Authorization header, raw cookie, password, token hay body mặc định.

Nếu có proxy, cần phân biệt IP thật của client và IP của hop gần nhất. Thông tin IP forwarding phải đến từ proxy tin cậy; không lấy trực tiếp bất kỳ giá trị X-Forwarded-For nào để gán trách nhiệm hoặc áp chính sách.

### 13.2. Audit các thay đổi đặc quyền

Những sự kiện nên có dấu vết:

- Ai thay server.xml, Context descriptor, Realm hoặc file secret?
- Ai deploy/undeploy WAR và phiên bản artifact nào?
- Ai đăng nhập Manager/Host Manager hoặc JMX?
- Khi nào cấu hình Connector, AJP, JDWP và remote JMX thay đổi?
- Khi nào user/group/ACL của service account hoặc thư mục đã được sửa?
- Khi nào certificate/private key được gia hạn hoặc thay thế?

Trên một JVM đơn lẻ, không phải mọi sự kiện này đều được Tomcat ghi đầy đủ. Kết hợp audit của OS, CI/CD, secret manager, repository và control plane để có nhật ký thay đổi đáng tin cậy.

### 13.3. Quyền đối với log

Log có thể chứa hostname, IP, đường dẫn hệ thống, query hoặc exception. Giới hạn người đọc và người ghi, thiết lập rotation/retention, tránh lấp đầy disk khiến Tomcat không thể tạo temp/work file. Nếu tập trung log ra hệ thống khác, mã hóa kết nối và kiểm soát quyền truy cập của log aggregator.

Không bật debug trace cực chi tiết liên tục trong production. Khi cần chẩn đoán, dùng cửa sổ và instance được phê duyệt, sau đó hoàn nguyên logger về baseline.

## 14. Runtime và supply chain: đặc quyền không chỉ nằm ở server.xml

Một thư viện độc hại hoặc có lỗ hổng trong WEB-INF/lib vẫn chạy bằng quyền của Tomcat, kể cả nếu mọi Connector đều được cấu hình tốt. Vì vậy, hardening còn cần quản lý bytecode và runtime.

### 14.1. Patch Tomcat, JDK và dependencies

Kiểm kê và theo dõi:

- Nhánh Tomcat còn được hỗ trợ và các security release tương ứng.
- Phiên bản JDK thực sự được process Tomcat sử dụng.
- Thư viện của container trong CATALINA_HOME/lib và CATALINA_BASE/lib.
- Các JAR trong từng WAR, framework và logging provider.
- Ảnh container/base image và package hệ điều hành.

Không chỉ kiểm tra version in trên thư mục cài đặt hoặc trong build.gradle. Hãy xác định binary runtime đang được chạy và artifact WAR đã deploy. Một instance có thể khởi động từ CATALINA_BASE khác hoặc giữ một JDK cũ ngoài dự kiến.

### 14.2. Không dùng cơ chế SecurityManager cũ như lời giải duy nhất

Java Security Manager là một cơ chế legacy bị hạn chế/loại bỏ dần qua các phiên bản Java hiện đại. Không dựa vào việc bật Security Manager như hàng rào bảo mật chính cho Tomcat mới; hãy dùng user không đặc quyền, OS/container isolation, firewall, ACL, policy của application và patch management.

Nếu hệ thống cũ vẫn dùng policy Security Manager, cần kế hoạch migration theo đúng JDK/Tomcat version trước khi nâng cấp. Không copy những policy cấp AllPermission chỉ để làm ứng dụng chạy.

### 14.3. Provenance và tính bất biến của artifact

Trong pipeline:

1. Build artifact từ nguồn đã được review.
2. Ghi version, checksum và thông tin phụ thuộc của WAR/image.
3. Kiểm tra secret vô tình bị đóng gói trong artifact.
4. Quét dependency và container image theo chính sách công ty.
5. Duyệt thay đổi cấu hình đặc quyền cùng release.
6. Đưa artifact đã xác minh vào môi trường bằng tài khoản triển khai có quyền giới hạn.
7. Giữ bằng chứng rollback về artifact/config đã biết tốt.

Không cho phép sửa file class/JAR trực tiếp trên production instance mà không có truy vết. Sau một lần sửa nóng, kết quả của pipeline và checksum WAR có thể không còn phản ánh bytecode mà JVM đang thực thi.

## 15. Phương pháp rà soát có bằng chứng

Không thể kết luận “đã harden” chỉ vì tất cả checklist đều được đánh dấu. Cần có bằng chứng ở ba lớp:

1. **Cấu hình:** thuộc tính đang có hiệu lực, quyền file, role, port và policy trong nguồn quản lý cấu hình.
2. **Runtime:** process thực tế đang nghe cổng nào, user nào chạy JVM, Context nào được deploy.
3. **Hành vi:** client được phép hoặc bị từ chối đúng thiết kế; application vẫn pass health và integration test.

### 15.1. Kiểm tra các port và process

Trên Linux, các lệnh đọc thông tin thông thường:

~~~bash
# Xác định cổng đang lắng nghe.
ss -ltnp

# Xem thông tin process Java theo quyền hiện tại.
ps -ef | grep '[j]ava'

# Kiểm tra quyền file hoặc directory cụ thể đã biết.
stat /srv/tomcat/inventory/conf/server.xml
stat /srv/tomcat/inventory/webapps
~~~

Với JDK tools và quyền phù hợp, có thể kiểm tra command line của process Tomcat:

~~~bash
jcmd PID_THUC_TE VM.command_line
~~~

Đổi PID_THUC_TE thành PID của process thực tế. Command line có thể chứa đường dẫn hoặc môi trường nhạy cảm; không đưa output nguyên văn vào ticket công khai nếu có secret.

Các lệnh đọc thông tin này không thay thế việc đối chiếu network security group, Kubernetes Service/Ingress hoặc firewall từ bên ngoài máy.

### 15.2. Kiểm tra HTTP endpoint có chủ đích

Ví dụ trên môi trường kiểm thử được cấp quyền:

~~~bash
# Header tại endpoint nghiệp vụ công khai.
curl -I https://inventory.example.test/health

# Xác minh cổng/route quản trị không public ngoài thiết kế.
curl -I https://inventory.example.test/manager/html

# Chỉ trong staging được cấp quyền: thử method TRACE.
curl -i -X TRACE https://inventory.example.test/
~~~

Các lệnh trên không được thực thi trong bài học; chúng là thao tác **đề xuất** cho người vận hành được ủy quyền. Đặc biệt, khi kiểm tra Manager, không gửi mật khẩu hoặc token vào command line. Kết quả cần được giải thích đúng: 404 có thể do proxy routing, Context không tồn tại hoặc app chủ động ẩn; 403 có thể đến từ proxy hay Tomcat; 401 cho thấy một cơ chế yêu cầu authentication, không tự chứng minh giao diện quản trị an toàn trước mọi rủi ro.

### 15.3. Mẫu bằng chứng kiểm toán

| Kiểm soát | Trạng thái mong muốn | Bằng chứng | Owner |
|---|---|---|---|
| Account chạy JVM | Không root, quyền tối thiểu | OS process owner, ACL | Platform |
| AJP | Tắt khi không cần | server.xml, danh sách port runtime | Platform |
| Shutdown port | Không public; vô hiệu hóa nếu dùng service manager | Server config, socket scan, stop test | Platform |
| Manager | Không công khai; quyền/role phù hợp | Route/firewall, Realm, audit log | DevOps |
| JDWP/JMX | Tắt trừ khi có nhu cầu | JVM options, open ports | SRE |
| Context privileged | False với WAR nghiệp vụ | Context XML có hiệu lực | App owner |
| crossContext | False trừ use case được duyệt | Context config | App owner |
| App deployment | Không tự nhận WAR không đáng tin cậy | File permissions, pipeline, Host config | Release |
| Private keys | Chỉ account phù hợp đọc | ACL và secret rotation record | Security |
| Logging | Có audit, không lộ credential | Log samples, retention rules | SRE |

Đối với một kiểm soát được đánh dấu PASS, phải có ngày xác minh, instance và version. Cấu hình có thể drift sau upgrade hoặc redeploy, nên audit cần được lặp lại tự động khi có thể.

## 16. Ưu tiên rủi ro và thay đổi an toàn

Không phải thay đổi nào cũng nên làm trong cùng một đợt. Hãy xét:

- **Khả năng khai thác:** endpoint public hay private, có xác thực không, có known CVE không.
- **Phạm vi tác động:** một Context, cả Tomcat instance hay toàn bộ cụm.
- **Quyền có thể đạt được:** chỉ đọc trạng thái, thay đổi config, deploy mã, hay quyền OS.
- **Khả năng thay đổi an toàn:** có thể tắt ngay hay cần migration về CI/monitoring.
- **Hậu quả nếu cấu hình sai:** health check mất kết nối, deploy bị kẹt, session gián đoạn, rollback chậm.

### 16.1. Ma trận ưu tiên tham khảo

| Phát hiện | Độ ưu tiên điển hình | Lý do |
|---|---|---|
| Manager public và tài khoản triển khai yếu | Rất cao | Có đường triển khai mã qua giao diện quản trị |
| AJP hoặc JDWP mở ra mạng không tin cậy | Rất cao | Bề mặt đặc quyền, không thiết kế cho client tùy ý |
| JVM chạy root mà không có lý do | Cao | Lỗi trong app có thể gây tác động cấp hệ điều hành |
| WAR/appBase hoặc Common lib ghi được bởi user không tin cậy | Rất cao | Có thể đưa bytecode mới vào JVM |
| Secret/private key readable quá rộng | Cao | Rủi ro lộ credential và giả mạo dịch vụ |
| autoDeploy bật trong pipeline có artifact bất biến | Trung bình, tùy ACL | Tăng đường thay đổi ứng dụng; cần xem quyền ghi |
| Context crossContext bật nhưng không có use case | Trung bình | Mở rộng đường tương tác giữa ứng dụng |
| Example/docs đang public | Trung bình, tùy nội dung | Bề mặt chưa cần thiết hoặc rò rỉ thông tin |
| Error page lộ stack trace | Trung bình đến cao tùy dữ liệu | Tiết lộ implementation và đôi khi secret |
| Header chứa tên/version Tomcat | Thấp nếu không có lỗ hổng khác | Information disclosure; không thay thế patch |

Đây là phân loại minh họa, không phải mức severity của CVE. Với lỗ hổng đã có advisory, mức ưu tiên phải theo exploitability thực tế, exposure và quy định của tổ chức.

### 16.2. Thay đổi từng nhóm, có rollback

Một trình tự thường an toàn:

1. **Chuẩn bị:** kiểm kê, backup cấu hình, lấy checksum artifact và baseline.
2. **Giảm exposure:** kiểm soát firewall, proxy access, Manager/JMX/JDWP nếu chưa thể thay đổi nhanh.
3. **Quyền OS/file:** tách account và siết ACL, kiểm thử quyền ghi cần thiết.
4. **Các Connector:** bỏ cổng không dùng, điều chỉnh địa chỉ bind, AJP secret nếu cần.
5. **Quyền nội bộ:** rà Context privileged/crossContext/allowLinking và quản lý Resource.
6. **Deployment:** chuyển autoDeploy/reloadable/deployXML sang mô hình được quản lý có chủ đích.
7. **Thông tin và giới hạn:** xử lý error report, directory listing, header và giới hạn tài nguyên.
8. **Kiểm chứng:** chạy integration test, bảo mật endpoint, metrics và kiểm thử stop/start.
9. **Canary/rolling rollout:** áp dụng từng instance rồi mở traffic theo kế hoạch.

Mỗi nhóm thay đổi cần có owner, test case, tiêu chí PASS/FAIL và phương án hoàn nguyên. Nếu bật một security control khiến application không thể phục vụ, việc sửa lỗi phải dựa trên bằng chứng; không bỏ hết các biện pháp bảo vệ chỉ để đạt health=200.

### 16.3. Phân biệt cấu hình được reload và cần restart

Không phải mọi chỉnh sửa server.xml, Context XML, Realm, certificate hay web.xml đều được Tomcat tải lại như nhau. Thêm/bỏ Connector và đổi phần tử Server/Service thường cần restart instance. Thay Context có thể gây redeploy hoặc reload tùy Host/autoDeploy. Thay certificate file có thể dùng cơ chế TLS reload trên những phiên bản hỗ trợ, nhưng **không** đồng nghĩa server.xml được đọc lại.

Trước khi rollout, xác định:

- Phạm vi dừng: một Context hay cả instance.
- Ảnh hưởng đến session và request đang chạy.
- Có thể rolling restart từng node không.
- Cấu hình được nạp từ đâu và thời điểm nào.
- Có đủ quyền và cơ chế dừng khi shutdown port bị tắt không.

Đánh dấu “file đã chỉnh” không đủ. Cần bằng chứng process/Context đã nhận cấu hình mới và các test bảo mật phản ánh trạng thái mới.

## 17. Case study: rà soát Tomcat phục vụ Inventory

Giả sử một Tomcat node chứa ứng dụng Inventory với kiến trúc:

~~~text
Internet
   |
HTTPS Load Balancer
   |
Private network
   |
Tomcat Inventory :8080
   |
Inventory WAR -> JNDI DataSource -> Database
~~~

Nhóm vận hành phát hiện qua kiểm kê (dữ liệu **giả định**):

- Tomcat service đang chạy dưới user chung với pipeline triển khai.
- Có HTTP Connector public trên 8080 mặc dù chỉ cần nhận từ LB.
- AJP 8009 vẫn mở dù không có front-end dùng AJP.
- Manager app tồn tại và route public có thể truy cập.
- Context Inventory đặt privileged=true từ một bản cấu hình mẫu.
- autoDeploy=true và appBase có quyền ghi quá rộng.
- JDWP đang bật từ lần debug trước.

### 17.1. Phân tích từng phát hiện

| Phát hiện | Cách xử lý dự kiến | Kiểm chứng |
|---|---|---|
| Account chung có quyền rộng | Tạo service account không đặc quyền, tách pipeline deploy | JVM owner và file ACL; app vẫn ghi logs/temp/work |
| Cổng 8080 public | Giới hạn firewall và bind private interface phù hợp | LB vẫn kết nối; Internet không vào trực tiếp |
| AJP không dùng | Gỡ AJP Connector | Không còn socket 8009; app khỏe |
| Manager public | Gỡ app nếu không cần hoặc chỉ mở mạng quản trị | Public route bị từ chối; nếu vẫn dùng, operator hợp lệ truy cập qua VPN |
| privileged=true ở Inventory | Đặt false sau khi kiểm tra dependency | Listener/Servlet/JNDI hoạt động bình thường |
| autoDeploy và appBase quyền rộng | Tách quyền ghi; cân nhắc autoDeploy=false | CI vẫn phát hành theo quy trình; không nhận file ngoài luồng |
| JDWP còn bật | Bỏ JVM debug option | Port debug đóng; quan sát metrics thay thế |

### 17.2. Kiểm thử sau hardening

Với mỗi thay đổi, xác minh:

- API health/ready và endpoint nghiệp vụ bình thường.
- Đăng nhập, session, phân quyền và kết nối database không bị ảnh hưởng.
- Kết nối LB tới backend còn hoạt động và URL redirect đúng.
- Quản trị chỉ truy cập từ vùng được phép.
- Cổng AJP/JDWP/shutdown đã đóng theo chính sách.
- CI/CD vẫn deploy và rollback được bằng quyền được cấp.
- Tomcat service dừng và khởi động lại đúng cách.
- Không phát sinh permission denied trong logs, work/temp hoặc certificate loading.

Thành công không chỉ là giảm số cổng: phải giữ hệ thống vận hành được với **quyền thấp hơn, ít đường thay đổi hơn và dữ liệu quan sát rõ hơn**.

## 18. Checklist hardening có thể áp dụng

### 18.1. Tài khoản và hệ điều hành

- [ ] Tomcat chạy bằng service account riêng, không phải root/Administrator nếu không có yêu cầu được phê duyệt.
- [ ] Service account không có shell/sudo hoặc quyền ghi ngoài phạm vi chức năng.
- [ ] CATALINA_HOME, Common lib, WAR và cấu hình không cho user không tin cậy ghi.
- [ ] Logs, temp, work và vùng dữ liệu có quyền ghi tối thiểu nhưng đủ dùng.
- [ ] TLS private key, Realm password và JNDI secret được bảo vệ.
- [ ] Có bản ghi owner và phương án rotation của account/secret.

### 18.2. Network và management

- [ ] Chỉ các Connector cần dùng đang được bật.
- [ ] Mỗi Connector bind đúng interface, firewall và proxy route.
- [ ] AJP bị tắt nếu không dùng; nếu dùng, có secret và chỉ kết nối từ front-end tin cậy.
- [ ] Shutdown listener bị tắt hoặc giới hạn theo thiết kế; cơ chế stop mới đã được test.
- [ ] Manager/Host Manager không tồn tại trên public route nếu không có yêu cầu.
- [ ] Manager roles được phân tách và gán tối thiểu.
- [ ] Remote JMX không public, có xác thực và TLS nếu thực sự cần.
- [ ] JDWP/debug interface không bật thường trực trên production.
- [ ] Forwarded headers chỉ được tin từ proxy được cấu hình, backend không public.

### 18.3. Context và deployment

- [ ] WAR nghiệp vụ không có privileged=true nếu không có yêu cầu đặc biệt rõ ràng.
- [ ] crossContext mặc định false trừ trường hợp được đánh giá.
- [ ] allowLinking không bật tùy tiện, không có symlink lộ secret.
- [ ] File upload không được ghi vào appBase, WEB-INF/lib hoặc nơi có thể deploy mã.
- [ ] autoDeploy, deployOnStartup, deployXML, copyXML, reloadable được cấu hình theo quy trình phát hành.
- [ ] Quyền deploy WAR tách khỏi quyền chạy JVM và có audit.
- [ ] Artifact được kiểm tra, có checksum/version, pipeline và rollback.
- [ ] Không còn docs/examples hoặc application mẫu không cần thiết trên production.

### 18.4. HTTP, TLS và thông tin nhạy cảm

- [ ] TRACE không được bật nếu không có nhu cầu chẩn đoán được duyệt.
- [ ] Directory listing tắt; DefaultServlet không cho ghi tài nguyên nếu không được thiết kế rõ.
- [ ] Error page không lộ stack trace, secret, SQL hoặc đường dẫn nội bộ.
- [ ] TLS protocol/cipher, certificate và trust chain phù hợp client thật.
- [ ] Session cookie được bảo vệ phù hợp với HTTPS, reverse proxy và threat model.
- [ ] Security headers có chủ sở hữu và được kiểm thử, không bị trùng/mâu thuẫn giữa các tầng.
- [ ] Giới hạn request size, parameter count, timeout, thread, connection đã có cơ sở đo.
- [ ] Access log đủ để audit nhưng không ghi credential/token và có retention.

### 18.5. Duy trì sau khi triển khai

- [ ] Tomcat, JDK, hệ điều hành, dependencies được theo dõi security update.
- [ ] Có vulnerability scanning và kiểm kê thành phần container/WAR.
- [ ] Số cổng và quyền file được kiểm tra định kỳ để phát hiện drift.
- [ ] Mọi ngoại lệ về privileged feature có owner, lý do và ngày xem xét lại.
- [ ] Các thay đổi được kiểm thử trên staging/canary trước khi rollout.
- [ ] Có test để chứng minh cả chức năng hợp lệ vẫn chạy và truy cập ngoài quyền bị từ chối.
- [ ] Runbook dừng/khởi động, quản lý secret và rollback đã được thực hành.

## 19. Những hiểu lầm cần tránh

**“Tắt tất cả Connector ngoài HTTPS là luôn an toàn nhất.”** Nếu Tomcat nằm sau proxy hoặc cần health endpoint riêng, mô hình lắng nghe hợp lý có thể khác. Mục tiêu là chỉ mở cổng thật sự cần, đúng interface và đúng trust boundary.

**“Manager có mật khẩu mạnh thì có thể để public.”** Manager có năng lực quản trị và deploy; cần thêm network isolation, role separation và audit. Một credential bị lộ vẫn có thể gây hậu quả nghiêm trọng.

**“Chỉ cần tắt autoDeploy là không thể có WAR độc hại.”** Quyền ghi appBase và quyền của pipeline vẫn quyết định ai thay được artifact. Deploy lúc startup hoặc qua Manager vẫn có thể nạp WAR không mong muốn.

**“privileged=false sẽ bảo vệ cả OS.”** Đây là thuộc tính Context, không thay thế service account không đặc quyền, container isolation hay ACL.

**“Ẩn Server header nghĩa là đã vá Tomcat.”** Giảm information disclosure không sửa CVE; phải patch và loại bỏ endpoint có rủi ro.

**“File server.xml thay đổi tức là runtime đã thay đổi.”** Nhiều thiết lập Connector/Server chỉ có hiệu lực sau restart; Context còn có đường deploy/reload riêng. Cần quan sát hành vi thật.

**“Tắt Security Manager thì không còn hardening.”** Security Manager cũ không phải cơ chế duy nhất và không phải đường bảo vệ khuyến nghị cho JVM hiện đại. Hardening dựa vào nhiều lớp độc lập có thể kiểm chứng.

**“Giới hạn mọi kích thước request càng thấp càng tốt.”** Ngưỡng quá thấp có thể phá request hợp lệ, còn ngưỡng quá cao gây DoS. Phải dựa trên workload, proxy limits và load test.

## 20. Tài liệu tham khảo chính thức

- [Apache Tomcat 10.1 - Security Considerations](https://tomcat.apache.org/tomcat-10.1-doc/security-howto.html): hướng dẫn giảm rủi ro khi vận hành Tomcat, ứng dụng mặc định, management và cấu hình.
- [Apache Tomcat 10.1 - HTTP Connector](https://tomcat.apache.org/tomcat-10.1-doc/config/http.html): address, allowTrace, timeout, giới hạn request, connection và thread.
- [Apache Tomcat 10.1 - AJP Connector](https://tomcat.apache.org/tomcat-10.1-doc/config/ajp.html): cấu hình AJP, secretRequired, secret và địa chỉ lắng nghe.
- [Apache Tomcat 10.1 - Server Component](https://tomcat.apache.org/tomcat-10.1-doc/config/server.html): shutdown port, lifecycle của Server.
- [Apache Tomcat 10.1 - Host Component](https://tomcat.apache.org/tomcat-10.1-doc/config/host.html): appBase, autoDeploy, deployOnStartup và kiểm soát triển khai.
- [Apache Tomcat 10.1 - Context Component](https://tomcat.apache.org/tomcat-10.1-doc/config/context.html): privileged, crossContext, reloadable, JNDI và các thiết lập Context.
- [Apache Tomcat 10.1 - Web Resources](https://tomcat.apache.org/tomcat-10.1-doc/config/resources.html): StandardRoot, allowLinking và ranh giới tài nguyên ứng dụng.
- [Apache Tomcat 10.1 - Default Servlet](https://tomcat.apache.org/tomcat-10.1-doc/default-servlet.html): directory listing, readonly và tài nguyên tĩnh.
- [Apache Tomcat 10.1 - Manager Application](https://tomcat.apache.org/tomcat-10.1-doc/manager-howto.html): role quản trị và các chức năng Manager.
- [Apache Tomcat 10.1 - Host Manager Application](https://tomcat.apache.org/tomcat-10.1-doc/host-manager-howto.html): quyền và khả năng quản lý virtual Host.
- [Apache Tomcat 10.1 - Realm Configuration](https://tomcat.apache.org/tomcat-10.1-doc/realm-howto.html): Realm và ánh xạ user/role.
- [Apache Tomcat 10.1 - Valve Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/valve.html): RemoteAddrValve, RemoteIpValve, ErrorReportValve và access log.
- [Apache Tomcat 10.1 - Logging](https://tomcat.apache.org/tomcat-10.1-doc/logging.html): JULI, log configuration và observability.
- [Apache Tomcat 10.1 - SSL/TLS Configuration](https://tomcat.apache.org/tomcat-10.1-doc/ssl-howto.html): certificates, TLS versions và triển khai HTTPS.

Các ví dụ trong bài dùng kiến trúc Tomcat 10.1 để minh họa. Mặc định, thuộc tính cấu hình và API liên quan có thể thay đổi theo bản Tomcat/JDK hoặc cách đóng gói của OS/container. Mọi quyết định phải dựa trên tài liệu đúng phiên bản, thông số đang có hiệu lực, và kết quả đo/kiểm thử trên topology thực.

**Kết luận:** Hardening Tomcat là một quá trình **giảm đặc quyền và chức năng có bằng chứng**. Hãy bắt đầu từ tài khoản JVM và ACL, tiếp đến là Connector/cổng quản trị, các thuộc tính Context đặc quyền, quy trình triển khai WAR, khả năng lộ thông tin và giới hạn tài nguyên. Mỗi tính năng giữ lại phải có owner và lý do; mỗi tính năng bị tắt phải được kiểm tra cả về bảo mật lẫn vận hành. Quy trình kiểm kê, giảm exposure, test, rollout và giám sát drift giúp giữ bề mặt tấn công nhỏ mà không đánh đổi tính sẵn sàng của ứng dụng.
