# Port đã được sử dụng và bind sai địa chỉ

## 1. Mục tiêu và phạm vi

Trong vận hành Apache Tomcat, các lỗi như **Address already in use**, **Cannot assign requested address**, **Permission denied** hoặc Connector không thể truy cập từ reverse proxy thường bị gộp chung thành “cổng Tomcat bị lỗi”. Thực tế, đây là những tình huống khác nhau: socket bị một process khác chiếm, Tomcat cố bind vào IP không tồn tại, service account thiếu quyền, cấu hình chỉ lắng nghe loopback hoặc ứng dụng chạy trong network namespace khác.

Bài học này thuộc chương **Chẩn đoán sự cố** của module RUNTIME_SERVLET_CONTAINER_TOMCAT. Nội dung tập trung vào Tomcat như một servlet container: Server/Service/Connector, vòng đời startup, WAR deployment, cổng HTTP/HTTPS/AJP, địa chỉ IP, IPv4/IPv6, reverse proxy, TLS, logging và cách khôi phục dịch vụ an toàn trên Linux, Windows, VM, Docker và Kubernetes.

Sau bài học, người đọc có thể:

- Giải thích chính xác một TCP listening socket được xác định bởi protocol, local address, address family, local port và network namespace.
- Phân biệt lỗi trùng cổng (EADDRINUSE), bind vào địa chỉ không có trên máy (EADDRNOTAVAIL), thiếu quyền (EACCES) và kết nối từ client bị từ chối/timeout.
- Đọc đúng root cause trong Catalina log thay vì chỉ thấy “LifecycleException”.
- Xác định process/PID hoặc service đang giữ cổng bằng ss, lsof, fuser, Get-NetTCPConnection và netstat.
- Nhận biết hai Tomcat instances dùng chung server.xml hoặc CATALINA_BASE dù dự định chạy độc lập.
- Cấu hình Connector.address, Connector.port, Server.portOffset, shutdown port và bindOnInit đúng ngữ cảnh.
- Phân biệt HTTP Connector mặc định với AJP Connector có mặc định địa chỉ bind khác nhau.
- Xử lý IPv4/IPv6, wildcard bind, hostname resolution và Java networking preferences.
- Giải thích vì sao 127.0.0.1 phù hợp với proxy cùng namespace nhưng sai khi proxy chạy ở host/pod khác.
- Chẩn đoán Docker port publishing, Kubernetes Service/Pod network, hostNetwork/hostPort và node port conflicts.
- Xác minh TCP connectivity, HTTP Host/Context routing và TLS certificate/SNI theo đúng tầng.
- Viết checklist và runbook có bằng chứng, giới hạn tác động và rollback trước khi sửa production.

Các ví dụ sử dụng **Tomcat 10.1, Java 17/21, HTTP 8080, HTTPS 8443 và AJP 8009** như các giá trị minh họa. Không ngầm cho rằng mọi Tomcat instance bật cả ba Connectors. Mọi thay đổi cấu hình hoặc hành động stop/restart trên production phải theo quyền sở hữu và change window của hệ thống.

## 2. Hiểu chính xác socket, địa chỉ và cổng

Một server socket TCP lắng nghe trên một **địa chỉ cục bộ và cổng** thuộc network namespace và address family tương ứng. Một kết nối TCP được phân biệt bằng địa chỉ/cổng nguồn và đích, nhưng quy tắc độc quyền của **listening port** khác chuyện nhiều connections cùng đi qua một port.

~~~mermaid
flowchart LR
    C["Client TCP source IP:ephemeral-port"]
    N["Network / NAT / LB"]
    A["Tomcat Connector socket"]
    S["Servlet pipeline"]
    C --> N -->|"destination IP:port"| A --> S
~~~

### 2.1. Một cổng không “bị chiếm” trên toàn mạng

Ví dụ port 8080:

~~~text
Host A / network namespace A: 127.0.0.1:8080
Host B / network namespace B: 127.0.0.1:8080
Container C / namespace C:    0.0.0.0:8080
~~~

Ba endpoint có thể cùng tồn tại vì là các không gian mạng khác nhau. Ngược lại, hai services trong **cùng network namespace** thường không thể đồng thời bind cùng một tổ hợp TCP address/port bị chồng lấn. Có các tùy chọn socket reuse đặc biệt tùy hệ điều hành, nhưng đó không phải cách tiêu chuẩn để chạy hai Tomcat Connectors bất kỳ trên cùng endpoint.

### 2.2. Wildcard bind khác specific-address bind

| Địa chỉ cấu hình | Nghĩa thực tế thường gặp | Ai có thể kết nối? |
|---|---|---|
| 127.0.0.1 | IPv4 loopback của namespace hiện tại | Process ở cùng namespace qua loopback |
| 0.0.0.0 | IPv4 wildcard: mọi địa chỉ IPv4 trong namespace | Client đến bất kỳ local interface phù hợp firewall/NAT |
| 192.0.2.10 | Một IPv4 cụ thể đang gắn trên local interface | Client có route tới đúng IP ấy |
| ::1 | IPv6 loopback | Client IPv6 ở cùng namespace |
| :: | IPv6 wildcard | IPv6; có thể thêm IPv4-mapped theo JVM/OS/socket settings |
| hostname | Được resolve thành địa chỉ khi bind | Phụ thuộc DNS/hosts và việc IP đó có tồn tại cục bộ |

192.0.2.10 thuộc dải địa chỉ tài liệu, **không phải** địa chỉ nên gán vào production nếu không thuộc mạng của bạn.

Đối với **Tomcat 10.1 NIO/NIO2 Java Connectors**, tài liệu chính thức ghi khi cấu hình địa chỉ wildcard 0.0.0.0 hoặc ::, mặc định có thể lắng nghe cả IPv4 lẫn IPv6, trừ khi JVM system properties thay đổi hành vi. Vì vậy không được suy rằng thấy một listener [::]:8080 thì IPv4 chắc chắn không hoạt động; cần kiểm tra bằng cả curl -4 và curl -6.

### 2.3. Wildcard và loopback có thể chồng lấn

Trên cùng IPv4 namespace:

~~~text
Process A: 0.0.0.0:8080  (mọi IPv4 interface)
Process B: 127.0.0.1:8080 (nằm trong phạm vi wildcard)
~~~

Thông thường B không bind được vì A đã giữ wildcard. Ngược lại, hai specific addresses **khác nhau** có thể cùng dùng port, ví dụ 127.0.0.1:8080 và 192.0.2.10:8080, nếu OS/network settings cho phép và địa chỉ thực sự tồn tại trên host.

Không dùng sự khác biệt của địa chỉ để trốn policy: một Connector HTTP chỉ nên public ra những interfaces cần thiết.

### 2.4. LISTEN không phải TIME_WAIT

| TCP state | Ý nghĩa | Có tự chứng minh port đã bị listener chiếm? |
|---|---|---|
| LISTEN | Socket chờ inbound connections | Có, đối với address/port/family được hiển thị |
| ESTABLISHED | Một TCP connection đang trao đổi | Không phải listening socket mới |
| TIME_WAIT | Trạng thái sau đóng connection theo TCP | Không tự đồng nghĩa một service vẫn đang listen |
| CLOSE_WAIT | Peer đã đóng một chiều, local chưa close | Không tự chứng minh listen bind conflict |

Nếu thấy nhiều TIME_WAIT với local port 8080, đừng kết luận đó là lý do Tomcat không thể bind. Cần kiểm tra **LISTEN socket owner** và quy tắc bind cụ thể; một số hệ điều hành/socket options có tình huống restart nhanh phức tạp, nhưng không nên đổi reuseAddress hoặc kill tiến trình chỉ dựa trên TIME_WAIT count.

### 2.5. TCP khác UDP

Tomcat HTTP/HTTPS/AJP connectors trong bài dùng TCP. Một process đang listen UDP/8080 không tự chứng minh nó chiếm TCP/8080. OS tools cần lọc đúng protocol. Tương tự, Kubernetes Service có cả TCP/UDP port declarations; đừng chẩn đoán TCP bằng kết quả quét UDP.

### 2.6. Local bind và network reachability là hai vấn đề

Tomcat có thể bind thành công trên 0.0.0.0:8080 nhưng client từ mạng khác vẫn timeout do firewall, security group, network policy hoặc routing. Ngược lại, Tomcat bind 127.0.0.1:8080 và curl localhost trả 200 nhưng load balancer remote không thể kết nối. **Bind thành công không đồng nghĩa truy cập được từ mọi nơi.**

## 3. Phân biệt các dấu hiệu lỗi ban đầu

Các thông báo thường thấy trong Java/Tomcat:

~~~text
java.net.BindException: Address already in use: bind
java.net.BindException: Cannot assign requested address: bind
java.net.SocketException: Permission denied
org.apache.catalina.LifecycleException: Protocol handler initialization failed
org.apache.coyote.AbstractProtocol.init
~~~

Output thật thay đổi theo JDK, OS, Connector và code path. Những dòng trên là **mẫu minh họa**, không phải toàn bộ stack trace của một release cụ thể.

### 3.1. Address already in use (EADDRINUSE)

Thông thường một listener khác đã chiếm endpoint, ví dụ một Tomcat cũ còn chạy trên 8080 hoặc service khác đang dùng wildcard bind. Nhưng phải phân tích address family, network namespace và server.xml/portOffset; chỉ thấy số 8080 trong stack không đủ để khẳng định process nào là nguyên nhân.

### 3.2. Cannot assign requested address (EADDRNOTAVAIL)

Tomcat cố bind vào một địa chỉ IP **không có trên máy/namespace ở thời điểm startup**, chẳng hạn dùng 192.0.2.10 trong cấu hình của một VM có IP 10.30.1.15, hoặc IP cloud đã đổi sau khi thay interface.

Đây **không phải** trùng cổng. Tăng port từ 8080 lên 8181 sẽ không làm một địa chỉ IP không tồn tại xuất hiện.

### 3.3. Permission denied (EACCES)

Có thể do port đặc quyền, policy của Linux capabilities, security manager/policy OS, firewall/service restrictions hoặc một số cơ chế bảo vệ khác. Ví dụ trên nhiều Linux systems, binding trực tiếp một TCP port thấp hơn ngưỡng net.ipv4.ip_unprivileged_port_start có thể cần quyền đặc biệt. Giá trị ngưỡng có thể bị cấu hình khác nhau, kể cả trong container.

**Không** sửa bằng cách chạy Tomcat với root hoặc Windows Administrator mặc định. Nên dùng reverse proxy trên cổng 80/443, hoặc cơ chế cấp quyền tối thiểu đã được duyệt, đồng thời kiểm tra bảo mật.

### 3.4. Connection refused

Client gửi SYN tới endpoint nhưng không có listener chấp nhận tại địa chỉ/port ấy, hoặc network stack/firewall trả reject. Đây là **lỗi ở phía kết nối**, không tự chứng minh Tomcat đã log BindException. Cần kiểm tra listener, address, firewall và proxy target.

### 3.5. Connection timed out

Thường gợi ý packet bị drop, route/NAT/security policy sai, server quá tải hoặc endpoint không phản hồi đúng hạn. Khác với refused; không đổ ngay cho “port đang bị service khác chiếm”.

### 3.6. HTTP 404/502/503

- 404: HTTP server có thể đã trả response, nhưng Host/Context/Servlet mapping không đúng.
- 502: proxy có thể không nhận được response hợp lệ từ upstream.
- 503: upstream/app/LB có thể không ready hoặc quá tải; tùy hệ thống.

Các status này cần logs và HTTP routing để phân biệt. Chúng **không** là bằng chứng trực tiếp về socket bind.

### 3.7. HTTPS trên cổng HTTP và ngược lại

Một TCP listener ở port 8443 có thể thuộc HTTP plaintext service không cấu hình TLS, hoặc port 8080 có thể là TLS nếu người vận hành chọn như vậy. Port number **không xác định protocol**. Test TLS handshake bằng đúng URL/s_client, thay vì xem một TCP connect thành công.

## 4. Cấu trúc Tomcat có những cổng nào?

~~~mermaid
flowchart TD
    S["Server trong conf/server.xml"]
    P["Shutdown listener: Server.port, nếu bật"]
    SV["Service"]
    E["Engine / Host / Context"]
    H["HTTP Connector: TCP 8080"]
    T["HTTPS Connector: TCP 8443"]
    A["AJP Connector: TCP 8009, nếu bật"]
    S --> P
    S --> SV --> E
    SV --> H
    SV --> T
    SV --> A
    H --> E
    T --> E
    A --> E
~~~

### 4.1. HTTP Connector

~~~xml
<Connector port="8080"
           protocol="HTTP/1.1"
           address="127.0.0.1"
           connectionTimeout="20000" />
~~~

Ví dụ này phù hợp khi reverse proxy chạy **cùng network namespace** hoặc test client ở localhost. Không tự copy cấu hình address=127.0.0.1 cho proxy chạy trên host khác.

Tomcat 10.1 HTTP NIO/NIO2 Connector có **địa chỉ mặc định là toàn bộ local addresses** nếu không cấu hình address. Điều đó có thể làm HTTP bị exposed hơn mong đợi. Chỉ định địa chỉ rõ nếu topology cần giới hạn exposure.

### 4.2. HTTPS Connector

~~~xml
<Connector port="8443"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           SSLEnabled="true">
    <SSLHostConfig protocols="TLSv1.2,TLSv1.3">
        <Certificate
            certificateKeystoreFile="conf/https.p12"
            certificateKeystoreType="PKCS12"
            certificateKeystorePassword="REPLACE_WITH_MANAGED_SECRET"
            type="RSA" />
    </SSLHostConfig>
</Connector>
~~~

Đây là ví dụ cấu trúc TLS. Không để keystore password thực trong source repo. Nếu bind thành công nhưng certificate sai hostname/chain, đó là lỗi TLS **sau bind**, cần kiểm tra riêng.

### 4.3. AJP Connector

~~~xml
<Connector port="8009"
           protocol="AJP/1.3"
           address="127.0.0.1"
           secretRequired="true"
           secret="REPLACE_WITH_STRONG_SECRET" />
~~~

Theo tài liệu Tomcat 10.1, **AJP Connector mặc định bind loopback**, khác HTTP Connector. AJP yêu cầu bổ sung security boundary: secret, trusted proxy và firewall/network policy. Đừng mở 0.0.0.0:8009 ra mạng công cộng chỉ để sửa lỗi proxy không kết nối được.

### 4.4. Shutdown port là cổng khác

~~~xml
<Server port="8005" shutdown="SHUTDOWN">
    ...
</Server>
~~~

Port 8005 là **TCP shutdown listener**, không phải HTTP. Nếu hai Tomcat instances cùng cố sử dụng 8005, có thể xảy ra conflict dù HTTP 8080 của instance mới đã chuyển sang 8181.

Tomcat hỗ trợ đặt Server.port=-1 để tắt shutdown socket. Theo tài liệu chính thức, điều này phù hợp với Apache Commons Daemon/Windows Service hay service managers phù hợp, nhưng **không tương thích với việc stop bằng các standard shell scripts catalina.sh stop/shutdown.sh** dựa vào shutdown port. Thiết kế lifecycle phải được kiểm chứng trước khi đổi.

### 4.5. Một Tomcat Server có nhiều Services/Connectors

Một process Tomcat có thể quản lý nhiều Connectors và ports. Cần inventory tất cả Connectors, không chỉ grep giá trị 8080. Một Connector thất bại có thể không buộc cả Tomcat process thoát, tùy cấu hình throwOnFailure và lifecycle error handling.

### 4.6. Shared Executor không phải cổng TCP

Tomcat StandardThreadExecutor chứa các request-processing threads; nó **không listen TCP**. Khi số workers bận, client có thể timeout nhưng không phải vì executor “chiếm port”. Đừng sửa maxThreads để chữa một BindException thực sự ở Connector.

## 5. Những cấu hình trong server.xml dễ gây hiểu lầm

### 5.1. Connector.address

~~~xml
<Connector port="8080"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           address="127.0.0.1" />
~~~

Attribute address quyết định **local IP mà socket bind vào**. Không phải URL người dùng, public hostname hoặc địa chỉ của reverse proxy. Nếu client truy cập từ máy khác, phải xem interface/routing/security policy theo architecture.

### 5.2. Connector.port

port là local TCP port mà Connector yêu cầu lắng nghe, trước khi tính Server.portOffset. Giá trị 0 được Tomcat hỗ trợ để chọn port ngẫu nhiên khi bind, chủ yếu hữu ích cho embedded/testing; không dùng tùy tiện cho production service được LB trỏ vào port cố định.

### 5.3. Server.portOffset

~~~xml
<Server port="8005" portOffset="1000" shutdown="SHUTDOWN">
    <Service name="Catalina">
        <Connector port="8080" protocol="HTTP/1.1" />
        <Connector port="8443" protocol="HTTP/1.1" SSLEnabled="true">
            <!-- TLSHostConfig/Certificate cần bổ sung thực tế -->
        </Connector>
    </Service>
</Server>
~~~

Trong ví dụ, offset là 1000 nên **shutdown** lắng nghe 9005, **HTTP** lắng nghe 9080, **HTTPS** lắng nghe 9443 (nếu Connector TLS config được hoàn thiện và thành công). File XML minh họa chưa là server.xml hoàn chỉnh và không thể dùng trực tiếp cho startup.

Đừng sửa file 8080 nhưng quên portOffset khiến actual port thành 9080. portOffset áp dụng cho Server.port và nested Connector ports, không phải một cách dịch public port ở proxy một cách tự động.

### 5.4. bindOnInit

Tomcat 10.1 Connector có:

~~~xml
<Connector port="8080"
           protocol="HTTP/1.1"
           bindOnInit="true" />
~~~

Mặc định bindOnInit=true: server socket được bind khi Connector **initialized**, không phải đợi lúc start; khi Connector destroyed socket được unbind. Nếu bindOnInit=false, socket được bind tại **start** và unbind tại stop.

Điều này đặc biệt quan trọng với **catalina configtest**: configtest chạy đường khởi tạo (load/init), nên với bindOnInit=true nó **có thể phát hiện lỗi port conflict ngay lúc configtest**. Tuy nhiên configtest chưa chứng minh Host/Context/WAR healthy hay HTTP request xử lý tốt. Với bindOnInit=false, một số bind errors chỉ xuất hiện khi start thật.

### 5.5. throwOnFailure

Theo tài liệu HTTP Connector 10.1, throwOnFailure mặc định false: lifecycle failure có thể được log thay vì propagate theo cách khiến toàn bộ startup fail. System property org.apache.catalina.startup.EXIT_ON_INIT_FAILURE có thể thay đổi mặc định này. Vì vậy **đừng đánh dấu deployment PASS chỉ dựa vào exit code của launcher hoặc process java còn sống**; cần test expected listeners và routes.

### 5.6. proxyName, proxyPort và scheme không đổi bind

~~~xml
<Connector port="8080"
           protocol="HTTP/1.1"
           proxyName="orders.example.internal"
           proxyPort="443"
           scheme="https"
           secure="true" />
~~~

Những thuộc tính proxy/URL ảnh hưởng thông tin server name/port/scheme mà ứng dụng nhìn thấy trong một số topology; chúng **không** làm Tomcat tự bind cổng 443 hoặc địa chỉ orders.example.internal. Khi reverse proxy ở trước container, cần hiểu RemoteIpValve/forwarded headers, trust boundary và Host mapping riêng.

### 5.7. server.address của Spring Boot không sửa external Tomcat

Khi ứng dụng Spring Boot WAR được deploy vào **Tomcat standalone**, Connector binding thuộc server.xml hoặc service config của Tomcat. Các properties spring-boot như server.port và server.address chủ yếu điều khiển **embedded servlet container** khi chạy executable JAR/WAR bằng java -jar; không tự điều chỉnh Connector của Tomcat ngoài.

### 5.8. Không sửa port bằng cách chỉ đổi URL client

Nếu Tomcat lắng nghe 8080 nhưng proxy đang trỏ 8181, đổi URL browser sang :8181 chỉ chuyển nơi lỗi. Cần chọn đúng chủ thể sở hữu port: Tomcat Connector, Docker host publishing, Kubernetes Service/targetPort, Nginx upstream hay LB health target.

## 6. Đọc log đúng component và thời điểm

Một ví dụ stack trace minh họa:

~~~text
SEVERE [main] org.apache.catalina.core.StandardService.initInternal
Failed to initialize connector [Connector["http-nio-8080"]]
org.apache.catalina.LifecycleException: Protocol handler initialization failed
Caused by: java.net.BindException: Address already in use: bind
~~~

Tên class, thread, phrasing và mức log thay đổi theo version, OS và Connector. Bắt đầu từ **Caused by** cụ thể cùng **tên Connector và port thực**, sau đó đối chiếu socket đang LISTEN.

### 6.1. Những file/log sinks đáng kiểm tra

~~~text
CATALINA_BASE/logs/catalina.YYYY-MM-DD.log
CATALINA_BASE/logs/localhost.YYYY-MM-DD.log
stdout/stderr dưới systemd journal, Windows Service wrapper hoặc container logs
application logs của WAR nếu start tới giai đoạn app
~~~

Không mặc định mọi môi trường ghi catalina.out; JULI logging và service manager có thể chuyển hướng output. Không đọc một stdout trống rồi kết luận không có BindException.

### 6.2. Đọc trước/sau lỗi theo timeline

Thu các dữ kiện:

1. Timestamp và instance nào có startup failure.
2. Connector name/protocol/address/port, có portOffset không.
3. IOException/BindException chính xác.
4. Lỗi xảy ra trong init hay start, liên hệ bindOnInit.
5. Các Connectors khác có start bình thường không.
6. Expected HTTP/HTTPS/AJP health checks pass/fail.
7. Service manager coi process active, failed hoặc restart loop.

### 6.3. Không nhầm triệu chứng war lỗi với bind

Một WAR có ServletException, NoClassDefFoundError hoặc JNDI NameNotFoundException có thể khiến endpoint 404/500/503 trong khi HTTP Connector đã bind bình thường. Lúc đó đổi port 8080 thành 8181 không sửa được WAR. Điều tra theo đúng lớp, chỉ mở rộng sang classloader/Servlet/JNDI khi socket và HTTP routing đã được xác minh.

## 7. Linux: tìm process thực sự đang giữ listening port

Ưu tiên công cụ đọc trạng thái socket rồi đối chiếu PID. Các lệnh dưới đây **không dừng hoặc thay đổi process**.

### 7.1. ss: công cụ đầu tiên nên thử

~~~sh
ss -ltnp
ss -ltnp '( sport = :8080 )'
~~~

Các tùy chọn: -l chỉ listening sockets; -t là TCP; -n hiển thị số port thay vì resolve tên; -p hiển thị process nếu có quyền. Ví dụ:

~~~text
State  Recv-Q Send-Q Local Address:Port Peer Address:Port Process
LISTEN 0      100    0.0.0.0:8080       0.0.0.0:*         users:(("java",pid=24150,fd=61))
~~~

Output chỉ minh họa. Nếu không thấy PID, có thể vì quyền truy cập /proc bị hạn chế hoặc process thuộc user khác. Không suy rằng listener không có owner; dùng quyền vận hành hợp lệ và kiểm tra namespace.

### 7.2. lsof: đối chiếu TCP LISTEN

~~~sh
lsof -nP -iTCP:8080 -sTCP:LISTEN
~~~

Ví dụ:

~~~text
COMMAND   PID USER    FD TYPE DEVICE NODE NAME
java    24150 tomcat  61u IPv6  ...   TCP *:8080 (LISTEN)
~~~

lsof không có sẵn trong mọi minimal container image. Trên production bị khóa quyền, ưu tiên công cụ hiện có hoặc kênh debug được phê duyệt thay vì cài thêm packages tùy tiện.

### 7.3. fuser: tra cứu chứ không kill bừa

~~~sh
fuser -n tcp 8080
~~~

Lệnh trên hiển thị các PIDs liên quan tới TCP port khi có đủ quyền. **Không dùng fuser -k 8080/tcp**, kill -9 hoặc stop service ngay chỉ vì nhìn thấy PID: đó có thể là JVM production khác, reverse proxy hoặc tiến trình không thuộc quyền sở hữu.

### 7.4. Xác minh PID thuộc instance nào

Giả sử PID=24150:

~~~sh
ps -p 24150 -o pid,ppid,user,etime,args
readlink -f /proc/24150/cwd
~~~

Đối chiếu service account, process start time, CATALINA_HOME, CATALINA_BASE, systemd unit/container identity và JVM startup options. Chỉ thấy tên java chưa xác định được đây là Tomcat standalone, Spring Boot embedded, Maven test hay IDE process.

Một process command line có thể chứa credential, token hoặc đường dẫn bí mật. Trong ticket/incident report, chỉ ghi thông tin định danh đã được làm sạch, không copy nguyên toàn bộ flags.

### 7.5. Khi PID biến mất giữa hai lệnh

Một service có thể restart liên tục, khiến PID lúc ss khác với PID lúc ps. Đây là tín hiệu crash loop hoặc hai automation đang tranh quyền khởi động. Thu timestamp và các logs theo service; không dùng PID cache từ vài phút trước để dừng process.

### 7.6. LISTEN ở IPv6 không có nghĩa IPv4 bị tắt

Ví dụ:

~~~text
LISTEN 0 100 [::]:8080 [::]:* users:(("java",pid=24150,fd=61))
~~~

Với Java NIO/NIO2 dual-stack, listener có thể phục vụ IPv4 qua IPv4-mapped addresses. Cần kiểm tra thực:

~~~sh
curl -4 --connect-timeout 2 --max-time 5 -i http://localhost:8080/orders/health
curl -6 --connect-timeout 2 --max-time 5 -i http://localhost:8080/orders/health
~~~

Đường /orders/health chỉ là endpoint minh họa do ứng dụng cung cấp. Nếu nhận 404, server có thể vẫn bind và xử lý HTTP đúng; cần xem đúng Context/Host.

### 7.7. Kiểm tra trong đúng network namespace

Trong Docker/Kubernetes, host có thể hiển thị một port-forward/proxy process trong khi Tomcat lắng nghe ở namespace container. Chỉ xem ss trên host không tự xác định được socket của container. Khi có quyền, thu listener inventory cả namespace host và app trước khi nói port bị trùng.

## 8. Windows: xác định OwningProcess và service

Tomcat có thể chạy qua catalina.bat, Windows Service/Procrun, IDE hoặc một Java process khác. Quy tắc address/port ownership vẫn như trên Linux.

### 8.1. PowerShell Get-NetTCPConnection

~~~powershell
Get-NetTCPConnection -State Listen -LocalPort 8080 |
    Select-Object LocalAddress,LocalPort,OwningProcess
~~~

Ví dụ:

~~~text
LocalAddress LocalPort OwningProcess
------------ --------- -------------
0.0.0.0           8080         24150
~~~

Nếu output có nhiều IPv4/IPv6 records, xem từng local address và PID, không chỉ cộng tất cả thành “một port”.

### 8.2. Từ PID tới process và command line

~~~powershell
Get-Process -Id 24150
Get-CimInstance Win32_Process -Filter 'ProcessId = 24150' |
    Select-Object ProcessId,Name,ExecutablePath,CommandLine
~~~

Không paste CommandLine chứa credentials vào logs/ticket. Xem process của service account khác có thể đòi quyền thích hợp; không suy từ access denied rằng process không tồn tại.

### 8.3. netstat và tasklist

~~~cmd
netstat -ano -p tcp
tasklist /FI "PID eq 24150"
~~~

netstat hiển thị cả LISTENING, ESTABLISHED và các states khác. Chỉ lọc đúng *Local Address* và LISTENING; một remote port 8080 trong established connection không chứng minh Tomcat đang giữ local 8080.

### 8.4. Liên hệ PID với Windows Service

~~~powershell
Get-CimInstance Win32_Service |
    Where-Object { $_.ProcessId -eq 24150 } |
    Select-Object Name,DisplayName,State,StartName,PathName
~~~

Với tên service đã xác minh:

~~~powershell
sc.exe queryex TomcatOrders
sc.exe qc TomcatOrders
~~~

TomcatOrders là tên minh họa. Trên PowerShell, dùng sc.exe thay vì sc (có thể là alias Set-Content). Không dừng nhầm production service có display name tương tự.

### 8.5. HTTP.sys và port reservations

Một số services trên Windows sử dụng HTTP.sys, có thể nhìn thấy process System/PID 4 sở hữu listener. Các lệnh **chỉ đọc** hỗ trợ điều tra:

~~~powershell
netsh http show servicestate
netsh http show urlacl
netsh interface ipv4 show excludedportrange protocol=tcp
~~~

URL ACL không đồng nghĩa đang có TCP LISTEN. Excluded port ranges hoặc socket reservations có thể liên quan quyền bind trong những điều kiện cụ thể. Đối chiếu Get-NetTCPConnection, Event Viewer/service logs và đúng exception trước khi kết luận.

Không xóa URL ACL, tắt IIS, thay excluded ranges hoặc dừng System/PID 4 để giải phóng cổng; đó là thay đổi ảnh hưởng hệ thống.

### 8.6. Windows firewall không trực tiếp tạo EADDRINUSE

Một firewall rule chặn inbound thường khiến remote client không truy cập được dù Tomcat đã LISTEN. Nếu Tomcat startup báo BindException: Address already in use, tìm listener owner trước; nếu startup thành công nhưng client timeout, mới ưu tiên firewall/route.

## 9. Khi Connector cố bind vào IP không tồn tại

Giả sử server.xml từ node A được copy sang node B:

~~~xml
<Connector port="8080"
           address="10.10.1.12"
           protocol="HTTP/1.1" />
~~~

Node B có IP 10.10.1.13, không có 10.10.1.12 trên interface của nó. Khi đó có thể thấy Cannot assign requested address (EADDRNOTAVAIL), không phải EADDRINUSE.

### 9.1. Linux: xem interfaces/IPs

~~~sh
ip -br address
ip -4 address show
ip -6 address show
~~~

Địa chỉ cấu hình phải thuộc local interface của network namespace Tomcat. Có route đến IP khác hoặc có DNS record chỉ tới nó **không đủ** để bind.

### 9.2. Windows: xem addresses

~~~powershell
Get-NetIPAddress |
    Select-Object IPAddress,InterfaceAlias,AddressFamily,PrefixLength,AddressState
~~~

Chú ý address state và interface status; IP tentative/deprecated/không active có thể không hoạt động như địa chỉ sẵn sàng.

### 9.3. DNS hostname không nhất thiết thuộc máy đó

Ví dụ:

~~~xml
<Connector port="8080" address="orders.example.internal" />
~~~

Nếu DNS orders.example.internal trỏ tới **load balancer VIP ở máy khác**, Tomcat không thể bind như một IP local. Connector.address là **địa chỉ interface cục bộ**, không phải public URL. Mô hình phù hợp hơn thường là bind local interface/wildcard có network policy, còn DNS/LB mapping nằm ở hạ tầng.

### 9.4. Kiểm tra resolution

~~~sh
getent ahosts orders.example.internal
getent hosts localhost
~~~

~~~powershell
Resolve-DnsName orders.example.internal
~~~

Phải chạy trong DNS/network context của JVM đích: DNS laptop, VM khác hoặc Kubernetes Pod khác có thể trả kết quả khác.

### 9.5. Loopback của container không phải loopback host

Một Tomcat chạy trong container và bind 127.0.0.1:8080 chỉ nghe ở loopback **bên trong container**. Docker published port hoặc Kubernetes Service cần đưa traffic tới container/pod interface; nếu ứng dụng chỉ nghe 127.0.0.1 trong container, external requests có thể không tới được. Cấu hình bind 0.0.0.0 **bên trong container** thường phù hợp cho Service/NAT, nhưng phải kết hợp firewall/NetworkPolicy/ingress và không hiểu nó là public IP để client gọi.

### 9.6. IP động trên cloud host

Địa chỉ IP gắn với node/VIP có thể thay đổi sau autoscaling, replacement hoặc thay network interface. Hardcode address từ node cũ dễ gây EADDRNOTAVAIL ở node mới. Dùng cấu hình từ orchestration, hoặc bind address ổn định có guardrails, đồng thời cập nhật network inventory.

## 10. IPv4, IPv6 và localhost: các lỗi khó nhìn thấy

### 10.1. localhost là tên, không phải một địa chỉ duy nhất

Nhiều OS có cả ánh xạ 127.0.0.1 và ::1 cho localhost. Nếu Connector chỉ nghe 127.0.0.1, kết nối tới ::1 thất bại; nếu chỉ nghe ::1, client IPv4 cũng thất bại. Điều này thường xuất hiện khi script sử dụng localhost nhưng ứng dụng dùng địa chỉ IP literal.

### 10.2. Kiểm tra từng address family

~~~sh
curl -4 --connect-timeout 2 --max-time 5 -i http://localhost:8080/orders/health
curl -6 --connect-timeout 2 --max-time 5 -i http://localhost:8080/orders/health
ss -ltnp '( sport = :8080 )'
~~~

HTTP 404 không nhất thiết đồng nghĩa port không bind; kiểm tra đúng Context/Host. Nếu Connection refused ở một family, xem listener family và địa chỉ loopback tương ứng.

### 10.3. JVM networking properties

~~~text
-Djava.net.preferIPv4Stack=true
-Djava.net.preferIPv6Addresses=true
~~~

Đây là cấu hình phạm vi JVM, có thể ảnh hưởng các WAR, JDBC/HTTP clients và DNS resolution. Không bật/tắt tùy ý trên production; kiểm tra JDK version, OS socket semantics và test staging trước.

### 10.4. Wildcard IPv6 và IPv4-mapped addresses

Một listener [::]:8080 có thể nhận IPv4 trong môi trường dual-stack, tùy JVM/OS và IPV6_V6ONLY. Nếu Connector khác cố bind 0.0.0.0:8080, vẫn có thể conflict. Không kết luận chỉ bằng một dòng hiển thị IPv6; test cả IPv4 và IPv6.

### 10.5. IPv6 link-local có scope

Địa chỉ dạng fe80::... thường gắn với interface/zone. Không lấy địa chỉ link-local của node khác làm public Connector.address; nó không phải hostname hoặc IP routable chung cho mọi client.

### 10.6. Bind address khác Host header và SNI

~~~text
Local socket:      0.0.0.0:8443
Public DNS:        orders.example.internal
HTTP Host:         orders.example.internal
TLS SNI:           orders.example.internal
Servlet Context:   /orders
~~~

Bind đúng chưa chứng minh virtual Host routing, TLS certificate/hostname hoặc Context path. Cần đo từng tầng riêng.

## 11. Hai Tomcat instances trên cùng máy: không chỉ 8080

~~~text
CATALINA_HOME=/opt/tomcat-10.1
CATALINA_BASE(A)=/srv/tomcat/instance-a
CATALINA_BASE(B)=/srv/tomcat/instance-b
~~~

Mỗi instance cần PID, config, logs, temp, work, webapps và cổng riêng trong cùng host namespace.

### 11.1. Copy server.xml gây trùng nhiều cổng

~~~text
HTTP:     8080
HTTPS:    8443
AJP:      8009 (nếu bật)
Shutdown: 8005 (nếu bật)
~~~

Nếu A/B cùng bind wildcard trên cùng VM, instance thứ hai có thể va nhiều listeners. Đổi HTTP 8080 thành 8180 chưa chắc giải quyết TLS/AJP/shutdown.

### 11.2. Port offset có phạm vi rõ

Instance A:

~~~xml
<Server port="8005" portOffset="0" shutdown="SHUTDOWN">
    <!-- Connector ports nằm trong Service -->
</Server>
~~~

Instance B:

~~~xml
<Server port="8005" portOffset="1000" shutdown="SHUTDOWN">
    <!-- Connector ports giữ base values -->
</Server>
~~~

B sẽ dùng shutdown 9005, HTTP 9080, HTTPS 9443 và AJP 9009 nếu các Connectors được bật. Offset không tự dịch port ở reverse proxy hoặc mở firewall. Nếu Server.port=-1, shutdown listener bị tắt và cách stop bằng standard scripts có thể không còn hoạt động như cũ.

### 11.3. Không để hai JVM chung CATALINA_BASE

Hai processes cùng đọc/ghi conf/logs/temp/work/webapps có thể race khi deploy, JSP compile, session persistence hoặc log rotation. Hãy cấp riêng BASE, service identity và cổng.

### 11.4. Service wrapper có thể dùng BASE khác terminal

systemd EnvironmentFile hoặc Windows Service JVM options có thể trỏ tới một CATALINA_BASE khác. Sửa server.xml tại BASE A nhưng service thực dùng BASE B sẽ không thay actual port. Đối chiếu startup logs, process args và service config.

### 11.5. Bảng inventory

| Instance | Host/namespace | HTTP | HTTPS | AJP | Shutdown |
|---|---|---:|---:|---:|---:|
| orders-a | VM1 | 8080 | 8443 | Tắt | -1 |
| reports-b | VM1 | 8180 | 8543 | Tắt | -1 |
| orders-c | VM2 | 8080 | 8443 | Tắt | -1 |

VM1/VM2 có thể tái sử dụng cổng vì khác namespace. Với shutdown=-1, lifecycle cần service manager phù hợp, không phụ thuộc shutdown socket.

## 12. systemd và Linux service managers

Tomcat production có thể chạy bằng unit:

~~~sh
systemctl status tomcat-orders.service
systemctl show tomcat-orders.service -p MainPID -p User -p ExecStart -p Environment
journalctl -u tomcat-orders.service --since "15 minutes ago" --no-pager
~~~

Tên unit chỉ là minh họa. Lệnh trên đọc trạng thái; không cần stop process để xem logs.

### 12.1. Hai units tranh cùng port

Nếu tomcat-orders.service và tomcat-reports.service cùng cấu hình 0.0.0.0:8080, một bên có thể fail bind. Xác minh PID owner và change history, nhận diện service được phép giữ port, rồi thiết kế cổng hoặc địa chỉ riêng với source-of-truth configuration và proxy target rõ ràng.

Không stop một unit chỉ vì nó là process chiếm port trước; có thể đó chính là production owner.

### 12.2. systemd socket activation

Một service có thể dùng systemd socket unit khiến PID 1 giữ listener. Nếu ss cho thấy systemd thay vì Java, xem socket unit và associated service. Tomcat standalone truyền thống không tự nhận file descriptor của arbitrary socket unit trừ khi có tích hợp riêng.

### 12.3. JVM active nhưng một Connector fail

Tomcat có thể tiếp tục chạy sau khi một Connector lỗi, tùy throwOnFailure hoặc EXIT_ON_INIT_FAILURE. Trạng thái systemd active chưa đủ; phải kiểm tra từng listener/HTTP endpoint mong đợi và đọc Catalina logs.

### 12.4. Low-port permission

Port 80/443 có thể yêu cầu privileges/capabilities theo Linux configuration. Mô hình thường an toàn hơn: reverse proxy/LB giữ 80/443, Tomcat bind 8080 nội bộ. Tránh chạy toàn JVM dưới root để chữa Permission denied.

### 12.5. Restart cần drain và rollback

Nếu node có sessions/in-flight requests, restart có thể ngắt request và mất session local. Với cụm, drain khỏi LB, chờ deadline, stop/start bằng service manager rồi kiểm tra ready trước khi nhận traffic. Luôn xác nhận đúng service/PID.

## 13. Docker: host port và container port là hai phạm vi

Ví dụ minh họa:

~~~sh
docker run --name tomcat-staging -p 18080:8080 my-tomcat-image
~~~

18080 là host-published port, còn 8080 là port mà Tomcat có thể lắng nghe trong container. Docker dùng network translation và có thể có userland proxy theo OS/configuration; không mặc định sẽ luôn thấy một process docker-proxy trong host ss.

### 13.1. Host port conflict khác Tomcat BindException

~~~text
Container A: host :18080 -> container A :8080
Container B: host :18080 -> container B :8080  (host mapping conflict)
~~~

Docker có thể báo port allocation/bind error **trước khi JVM Tomcat B chạy**. Thay Connector trong B từ 8080 sang 8180 không tự giải quyết trùng host port 18080. Cần sửa host mapping hoặc giải quyết reservation theo quyền ownership.

### 13.2. Bind 127.0.0.1 bên trong container

~~~xml
<Connector address="127.0.0.1" port="8080" protocol="HTTP/1.1" />
~~~

curl 127.0.0.1:8080 **bên trong container** có thể PASS, nhưng host-published traffic vẫn không tới container interface. Với NAT bridge, Connector thường cần bind 0.0.0.0 hoặc container interface phù hợp. Không quên security policy ở Docker host/ingress khi cho bind mọi container interfaces.

### 13.3. Chỉ cho host-local clients

~~~sh
docker run --name tomcat-staging \
  -p 127.0.0.1:18080:8080 \
  my-tomcat-image
~~~

Host address 127.0.0.1 trong Docker -p kiểm soát cổng được publish ở host; **không** đồng nghĩa Tomcat bên trong nên bind 127.0.0.1. Hai địa chỉ này thuộc hai network namespaces khác nhau trong bridge mode.

### 13.4. Xem mapping read-only

~~~sh
docker ps --format 'table {{.Names}}\t{{.Ports}}'
docker port tomcat-staging
docker inspect tomcat-staging
~~~

docker inspect có thể hiển thị environment variables/secrets hoặc paths nhạy cảm; không chia sẻ toàn bộ output ở kênh không có quyền. Xem network mode, HostConfig.PortBindings, published IP và actual container listener.

### 13.5. host network mode

Khi container dùng host networking (trên nền tảng hỗ trợ), Tomcat có thể trực tiếp tranh local host port với services ngoài container. Khi bridge network, một container được cấp namespace riêng nhưng Docker host publishing vẫn có giới hạn duy nhất cho host address/port.

### 13.6. Compose scale và fixed host ports

Nếu Compose scale một service thành nhiều replicas trên cùng host mà mọi replica cùng publish 8080:8080, Docker không thể cấp một host endpoint giống nhau cho tất cả. Cần service discovery/proxy, host ports riêng hoặc kiến trúc scheduling khác.

## 14. Kubernetes: Pod IP, Service, targetPort, hostPort và hostNetwork

Trong Kubernetes, mỗi Pod thông thường có network namespace riêng. Hai Pods trên một node có thể cùng listen TCP/8080 bởi chúng có Pod IP khác nhau. Nhưng **nhiều containers trong cùng một Pod** chia sẻ network namespace, nên hai processes bind 0.0.0.0:8080 trong Pod có thể conflict.

### 14.1. Service port khác listening socket của Tomcat

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: orders
spec:
  selector:
    app: orders
  ports:
    - port: 80
      targetPort: 8080
      protocol: TCP
~~~

Service port=80 là port clients trong cluster gọi; targetPort=8080 chuyển tới Pod endpoint. Tomcat vẫn phải thực sự lắng nghe ở địa chỉ Pod IP hoặc wildcard trên TCP/8080. Chỉ khai báo containerPort:8080 ở Deployment **không tạo socket listener**.

### 14.2. Pod chỉ lắng nghe loopback

Nếu Tomcat bind 127.0.0.1:8080, một exec probe curl localhost trong Pod có thể PASS, nhưng Service traffic tới Pod IP:8080 thất bại. Cần kiểm tra listener address và gọi thử Pod IP từ nguồn được NetworkPolicy cho phép.

### 14.3. Scope trùng cổng

| Kiến trúc | Phạm vi có thể tranh port |
|---|---|
| Pod thường, port 8080 | Network namespace của từng Pod |
| Hai containers cùng Pod, port 8080 | Cùng Pod namespace |
| hostNetwork: true | Node network namespace, trùng services node |
| hostPort: 8080 | Node-level host-port scheduling/allocation |
| ClusterIP Service port:80 | Virtual service routing, không phải Tomcat process bind port 80 trên node |
| NodePort | Kubernetes networking implementation; không mặc định hiện dưới Java PID trong ss |

### 14.4. Lệnh quan sát

~~~sh
kubectl get pods -o wide
kubectl describe pod orders-abc123
kubectl logs orders-abc123 --previous
kubectl get service orders -o wide
kubectl get endpointslices -l kubernetes.io/service-name=orders
~~~

Pod name là minh họa; phải dùng đúng Kubernetes context/namespace/RBAC. previous logs có thể không tồn tại nếu chưa restart hoặc đã bị rotate. Kiểm tra pod events, readiness probes và sidecar/container ports trước khi rollout restart.

### 14.5. Sidecar có thể là owner

Service mesh, log agent hoặc sidecar cùng Pod có thể bind một port mà Tomcat cũng định dùng. Cần inventory cổng của **tất cả containers trong Pod**, không chỉ Java container. Nếu sidecar đang giữ 8080, đổi Deployment containerPort metadata không tự thay underlying socket.

### 14.6. Service reachability không đồng nghĩa bind

Tomcat có thể listen 0.0.0.0:8080 và endpointslices chứa Pod IP, nhưng client Pod vẫn timeout do NetworkPolicy/CNI/firewall, sai service selector hoặc targetPort. Đây là lỗi reachability/routing, không phải chắc chắn BindException.

### 14.7. Health probe cần đúng đường mạng

Exec probe dùng localhost trong container có thể PASS nhưng Service traffic thất bại do loopback binding. HTTP probe của kubelet theo Pod IP có semantics khác. Cần test cả Pod IP endpoint, Service DNS và Ingress path nếu hệ thống dùng chúng.

## 15. Reverse proxy, LB và firewall: bind đúng vẫn chưa đủ

Một topology thường gặp:

~~~mermaid
flowchart LR
    C["Browser: https://orders.example.com"]
    LB["Reverse proxy / Load balancer: :443"]
    T["Tomcat: 10.0.1.12:8080"]
    A["WAR /orders"]
    C -->|"TLS + DNS"| LB -->|"HTTP upstream"| T --> A
~~~

### 15.1. Chẩn đoán theo từng hop

| Hop | Kiểm tra | Phép thử phù hợp |
|---|---|---|
| Client→LB DNS | DNS/route tới LB | dig/nslookup và HTTPS request |
| Client→LB TCP/TLS | 443 LISTEN, cert chain, SNI | curl verify, openssl s_client |
| LB→Tomcat TCP | Tomcat bind local IP:8080, firewall cho phép | curl/connection từ LB host/pod |
| LB→Tomcat HTTP | Host/header/path rewrite đúng | curl với Host và URL tương ứng |
| Tomcat→WAR | Context/Servlet mapping và app readiness | /orders/health theo contract |

Nếu Tomcat trả 200 từ localhost nhưng LB trả 502, không đổi Controller code trước khi xem upstream target IP/port và firewall. Nếu LB gọi Tomcat qua 127.0.0.1 nhưng chúng ở **hai hosts/containers khác nhau**, đó là địa chỉ loopback sai.

### 15.2. Bind trên public interface có thể là sai bảo mật

Nếu Tomcat nằm sau LB và chỉ LB được truy cập trực tiếp, không tự bind 0.0.0.0 rồi mở firewall Internet chỉ để chữa 502. Chọn private interface IP hoặc wildcard với firewall/network ACL đáng tin, có kiểm soát. Nếu proxy và Tomcat cùng host/namespace, bind loopback có thể phù hợp.

### 15.3. Host virtual routing và Context path

Tomcat Server/Engine/Host có thể phân phối request theo HTTP Host. Một kiểm tra:

~~~sh
curl -i --resolve orders.example.internal:8080:127.0.0.1 \
  http://orders.example.internal:8080/orders/health
~~~

Giúp kiểm tra Host header trong cùng TCP endpoint. Nếu /orders không tồn tại hoặc WAR chưa start, nhận 404 không chứng minh TCP bind sai. Cần xem Catalina HostConfig và WAR logs.

### 15.4. X-Forwarded headers không điều khiển bind

RemoteIpValve, proxyName, proxyPort và forwarded headers ảnh hưởng việc ứng dụng nhìn thấy client address/scheme/host trong một số cấu hình. Chúng không mở cổng TCP trên Tomcat. Không tin X-Forwarded-For/X-Forwarded-Proto từ Internet trực tiếp; chỉ chấp nhận từ trusted proxies để tránh spoofing.

### 15.5. TLS termination

Browser HTTPS:443 tới LB, LB HTTP:8080 tới Tomcat là một topology hợp lệ nếu private network được bảo vệ và risk assessment cho phép. Tomcat không nhất thiết có Connector SSL 8443. Chẩn đoán đúng nơi TLS thực terminate.

### 15.6. Connection refused và timeout từ LB

Nếu LB báo connection refused: kiểm tra địa chỉ/port target và listener. Nếu timeout: kiểm tra network route/firewall/drop, backlog, maxConnections và performance. Nếu TLS handshake error: kiểm tra protocol (HTTP vs HTTPS), SNI/certificate, trust chain. Không quy mọi 502 thành “port occupied”.

## 16. Kiểm thử có hệ thống: socket, HTTP, TLS và ứng dụng

Quy trình đáng tin cậy nên có bốn tầng:

~~~mermaid
flowchart TD
    A["OS: LISTEN trên address:port đúng"]
    B["TCP: connect từ nguồn client thực"]
    C["Protocol: HTTP hoặc TLS handshake đúng"]
    D["Application: Host + Context + readiness"]
    A --> B --> C --> D
~~~

### 16.1. Local socket listener

~~~sh
ss -ltnp '( sport = :8080 )'
~~~

Pass khi listener đúng TCP, local address/family và PID Tomcat được kỳ vọng. Nếu không thấy listener, xem Catalina Connector errors và portOffset. **Không dùng một dòng java process active làm thay thế.**

### 16.2. TCP connect

~~~sh
nc -vz -w 3 127.0.0.1 8080
~~~

nc/netcat syntax khác tùy implementation và không có sẵn trên mọi máy. Có thể dùng curl với timeout thay thế. TCP connect chỉ xác minh network handshake, không chứng minh protocol và webapp đều đúng.

### 16.3. HTTP protocol và Context

~~~sh
curl --connect-timeout 2 --max-time 5 \
     --show-error -i http://127.0.0.1:8080/orders/health
~~~

Không dùng / làm endpoint mặc định nếu ứng dụng thực ở /orders. Một HTTP 404 có thể cho thấy socket/HTTP Connector hoạt động nhưng route/Context sai. Trong CI nên assert status và body contract, không chỉ grep output.

### 16.4. IPv4 và IPv6 explicit

~~~sh
curl -4 --connect-timeout 2 --max-time 5 -i http://localhost:8080/orders/health
curl -6 --connect-timeout 2 --max-time 5 -i http://localhost:8080/orders/health
~~~

Nếu hai kết quả khác nhau, xem listener [::], 127.0.0.1, ::1 và JVM networking properties. Không đổi toàn bộ DNS records để sửa một trường hợp localhost test.

### 16.5. HTTPS với hostname verification thật

~~~sh
curl --cacert /secure/test-ca.pem \
  --resolve orders.example.internal:8443:127.0.0.1 \
  -i https://orders.example.internal:8443/orders/health
~~~

Đây là test trong staging với CA trust file được cấp phép. Không dùng curl -k/--insecure để đánh dấu TLS PASS, vì nó bỏ qua certificate verification.

### 16.6. TLS handshake chi tiết

~~~sh
openssl s_client \
  -connect 127.0.0.1:8443 \
  -servername orders.example.internal \
  -verify_hostname orders.example.internal
~~~

Xem certificate chain, verify result, SNI và negotiated protocol. Một handshake hoàn tất không chứng minh mọi security policy, vì s_client options/trust store quyết định xác minh. So tiếp với HTTPS client có strict verification.

### 16.7. Test từ nơi proxy thực sự chạy

Một local test trên Tomcat host chỉ chứng minh local route. Nếu LB nằm ở VM2/Pod2, chạy TCP/HTTP test **từ LB-side network identity hoặc môi trường staging tương đương**. Nếu local PASS và remote FAIL, ưu tiên address binding, firewall/NAT/NetworkPolicy/proxy target.

### 16.8. Kiểm tra listener không bị thay sau restart

Sau config change/redeploy, so PID/start time, cổng và địa chỉ trước/sau. Nếu process cũ vẫn giữ port và process mới bắt đầu rồi thất bại, đừng coi HTTP 200 trả bởi **process cũ** là dấu hiệu deploy thành công. Ghi version/instance identity trong health response hoặc metrics có kiểm soát.

## 17. Các loại lỗi và hành động đúng

| Triệu chứng | Nguồn gốc thường gặp | Bằng chứng ưu tiên | Cách xử lý |
|---|---|---|---|
| EADDRINUSE ngay startup | Listener khác sở hữu port/chồng wildcard | ss/Get-NetTCPConnection + PID | Xác minh owner, thiết kế cổng/addr không conflict |
| EADDRNOTAVAIL | Bind vào IP không có local interface | ip/Get-NetIPAddress, address config | Sửa địa chỉ local, không đổi port mù |
| EACCES/Permission denied | Privileged port/OS security | Service user, policy, capabilities | Least privilege, proxy cho 80/443 |
| Connector init fail nhưng JVM còn sống | throwOnFailure false, component riêng fail | Catalina log + health từng Connector | Fix cause, assert listener readiness |
| HTTP 127.0.0.1 OK, IP máy FAIL | Connector loopback-only | ss Local Address | Bind private interface/wildcard có firewall |
| IPv6 OK, IPv4 FAIL | IPv6-only hoặc JVM flag/socket behavior | curl -4/-6, listener family | Chọn đúng dual-stack/config |
| IPv4 OK, IPv6 FAIL | Chỉ IPv4 listener hoặc IPv6 route bị chặn | curl -4/-6, ip -6 | Cấu hình family/routing theo yêu cầu |
| Client refused nhưng Tomcat không có BindException | Sai target IP/port hoặc process down | TCP test từ client, proxy config | Sửa routing/target hoặc start service |
| Client timed out nhưng localhost OK | Firewall/NAT/security group/NetworkPolicy | Test từng hop, rules | Fix network access policy |
| HTTP 404 trên cổng đúng | Host/Context/Servlet mapping | HostConfig logs, URL | Sửa route/WAR, không sửa port |
| Docker báo port allocation error | Host published port conflict | docker ps/port/bindings | Đổi host port/ownership |
| Pod Ready local nhưng Service unreachable | Bind loopback, targetPort, selector/policy | Pod IP curl, endpointslices | Sửa Pod listener hoặc Service/network |
| Windows PID 4 đang giữ 80/443 | HTTP.sys/service reservation | netsh servicestate, listener PID | Xác minh owning HTTP service; không kill System |
| Proxy trả 502 sau đổi port | Upstream port/health target chưa đổi | Proxy logs/config + local port | Cập nhật proxy target có kiểm soát |
| Shutdown 8005 bị chiếm | Multi-instance Server.port collision | server.xml + listener | Chọn riêng hoặc disable với lifecycle thích hợp |
| TLS handshake lỗi ở 8443 | Cert/protocol khác bind | openssl/curl strict verify | Sửa SSLHostConfig, chain/SNI |
| App deploy nhưng DB 500 | JNDI/DB riêng | WAR logs/SQLException | Sửa pool/network/credential, không sửa TCP bind |

### 17.1. Không dùng quy tắc “đổi 8080 sang 8081” cho mọi lỗi

Thay port có thể giải quyết một EADDRINUSE nếu cổng mới thật sự được cấp và tất cả proxy/firewall/health targets được cập nhật. Nhưng nó không giải quyết EADDRNOTAVAIL, EACCES, một socket IPv6-only, sai JNDI, lỗi TLS hostname hay route 404.

### 17.2. Không “sửa” bằng cách vô hiệu bảo mật

Các workaround cần tránh:

- Chuyển Connector.address từ 127.0.0.1 sang 0.0.0.0 và mở Internet khi chỉ LB cần truy cập.
- Tắt AJP secretRequired/secret vì proxy bị refused.
- Chạy Tomcat bằng root/Admin để bind port thấp.
- Bỏ TLS certificate verification bằng curl --insecure.
- Dừng mọi process Java trên host để giải phóng 8080.
- Tắt firewall/NetworkPolicy toàn cụm khi mới chỉ cần mở một upstream path.

Mục tiêu khắc phục là đúng bind và đúng trust boundary, không chỉ làm một TCP connection bất kỳ thành công.

## 18. Quy trình xác định cổng nào nên thay đổi

Giả sử có hai Tomcat apps trên cùng VM, orders và reports đều muốn HTTP 8080. Các quyết định:

### 18.1. Xác định chủ thể sở hữu

Inventory:

~~~text
Service         Orders owner?    Public traffic?    Binding
tomcat-orders   yes              yes                0.0.0.0:8080
tomcat-reports  yes              no (canary)        requested 0.0.0.0:8080
~~~

Không stop orders để reports khởi động. Cần cấp cổng khác cho reports hoặc dùng address separation với cấu trúc mạng thật sự hợp lý.

### 18.2. Cập nhật cả mapping

Nếu reports đổi port thành 8180:

- Sửa Connector.port trong đúng CATALINA_BASE hoặc cấu hình template.
- Kiểm tra Server.portOffset có áp dụng không.
- Cập nhật reverse proxy upstream/health check.
- Cập nhật firewall/security groups nếu có quy tắc cổng cụ thể.
- Cập nhật deployment inventory, monitors, dashboards, runbook.
- Test 8180 LISTEN và HTTP Context trên reports, đồng thời chắc chắn orders vẫn 8080.

### 18.3. Địa chỉ riêng thay cổng riêng

Nếu host có nhiều IP thật sự local, có thể đặt:

~~~xml
<Connector address="10.30.1.10" port="8080" protocol="HTTP/1.1" />
~~~

cho app A và:

~~~xml
<Connector address="10.30.1.11" port="8080" protocol="HTTP/1.1" />
~~~

cho app B. Cách này chỉ hợp lệ khi cả hai IP được gắn cục bộ, OS cho bind riêng và không có wildcard listener khác chồng lấn. Proxy phải route đúng IP; không chọn IP tùy tiện hoặc IP load balancer remote.

### 18.4. Một Tomcat nhiều Context thay vì nhiều JVM?

Có thể deploy nhiều WAR Context trong cùng Tomcat Service dùng chung Connector 8080, phân biệt theo Host/Context path. Nhưng điều đó tạo shared JVM/GC/classloader-common/lifecycle blast radius và session/scheduler interactions; không phải giải pháp mặc định cho mọi trùng cổng. Cần cân nhắc isolation/security/version compatibility.

### 18.5. Containers có thể chạy cùng container port

Hai Docker containers bridge mode hoặc hai Kubernetes Pods bình thường có thể cùng listen 8080 trong namespace riêng. Không phải lúc nào cũng cần đổi Tomcat Connector.port để scale. Cần sửa host publish, Service targets và ingress topology.

## 19. Vì sao configtest và process status chưa đủ?

Tomcat có chế độ configtest trong Catalina; lệnh:

~~~sh
"$CATALINA_HOME/bin/catalina.sh" configtest
~~~

được chạy với CATALINA_BASE/JVM/env phù hợp, có thể kiểm tra parsing và initialization. Do Connector.bindOnInit mặc định true, một số port-bind conflicts **có thể xuất hiện ngay ở configtest**. Tuy nhiên:

1. Với bindOnInit=false, bind có thể chỉ xảy ra khi start.
2. Lỗi có thể chỉ được log, phụ thuộc throwOnFailure/EXIT_ON_INIT_FAILURE.
3. Configtest không chứng minh WAR Context và business endpoints usable.
4. Một port có thể được giải phóng lúc test nhưng bị process khác chiếm khi startup thật (race).
5. Cấu hình staging/CI có thể khác service manager runtime cuối cùng.

Vì vậy cần thêm live startup, listener inspection, HTTP/TLS checks và readiness.

### 19.1. Một server.xml XML-valid vẫn có thể bind fail

~~~xml
<Connector port="8080" address="10.30.1.99" protocol="HTTP/1.1" />
~~~

XML parse thành công, nhưng nếu IP 10.30.1.99 không có trên host, Connector sẽ lỗi. Static lint chỉ bắt syntax, không kiểm được interface đang hiện hữu.

### 19.2. Startup script trả code 0 không đồng nghĩa mọi Connector lên

startup.sh/catalina.sh start có thể trả control trước khi WAR và Connector đầy đủ. Một process Tomcat có thể sống sau khi một Connector lỗi. Trong automation, nên assert từng expected listening endpoint và readiness, không chỉ script exit code.

### 19.3. Kiểm tra sau khi đổi cấu hình

Sau thay đổi:

~~~text
configtest PASS với đúng BASE
Tomcat service started đúng PID/version
All expected connectors LISTEN đúng address/port
curl từ local interface PASS
curl từ LB-side source PASS
HTTP Host/Context readiness PASS
TLS/AJP trust/security tests PASS nếu áp dụng
Process cũ không còn giữ port ngoài ý muốn
~~~

Không chỉ chạy ping tới public LB: LB có thể route request sang node cũ còn khỏe và che việc node mới không bind được.

## 20. Lỗi cổng đặc quyền và chính sách bảo mật OS

### 20.1. Linux privileged ports

Trên nhiều Linux systems, các cổng dưới ngưỡng privileged port cần quyền phù hợp, nhưng kernel parameter net.ipv4.ip_unprivileged_port_start có thể thay đổi, kể cả trong namespace container. Vì vậy không khẳng định mọi port dưới 1024 chắc chắn bị cấm trong mọi container.

### 20.2. Tư duy least privilege

Nếu cần HTTPS public 443, chọn một trong những mô hình được đội vận hành phê duyệt:

- Reverse proxy/LB phục vụ :443, Tomcat lắng nghe 8080 trong private network.
- Service manager cấp quyền bind cụ thể theo Linux capabilities khi cần thiết và có kiểm soát.
- Network port-forwarding/NAT được quản lý, cùng firewall rules rõ ràng.

Không đưa toàn JVM lên root nếu chỉ thiếu quyền bind một port.

### 20.3. SELinux/AppArmor/service policy

Khi đúng user/capabilities nhưng vẫn Permission denied, OS confinement có thể cấm binding hoặc các thao tác khác. Xem audit logs và unit/container security context theo quyền; thay policy đúng scope thay vì tắt SELinux/AppArmor trên production.

### 20.4. Windows reservations

HTTP.sys URL ACL, excluded port ranges, Windows Firewall hoặc service account ACL có thể gây triệu chứng khác nhau. Phải đối chiếu TCP LISTEN owners, error code và service logs; không gộp mọi sự cố permission vào “port đã bị chiếm”.

### 20.5. Ghi change ticket và rollback

Sửa port/address có thể ảnh hưởng attack surface, monitoring, firewall, auth redirects và service discovery. Ticket nên ghi old/new bind tuple, host/network namespace, proxy updates, risk, test evidence và rollback steps.

## 21. Bảy ca sự cố production và cách suy luận

### 21.1. Case A: Tomcat thứ hai lỗi cả 8080 lẫn 8005

**Bối cảnh:** Instance A chạy production. Người vận hành copy CATALINA_BASE rồi start B. B báo Address already in use trên HTTP 8080; đổi sang 8180 thì B vẫn lỗi shutdown port 8005.

**Bằng chứng:**

~~~text
ss: 0.0.0.0:8080 -> PID Tomcat A
ss: 127.0.0.1:8005 -> PID Tomcat A
Instance B config: HTTP 8180, Server.port 8005
~~~

**Nguyên nhân:** HTTP và shutdown port là hai listeners riêng. Phải kiểm tra toàn bộ HTTP/HTTPS/AJP/shutdown ports, cấp CATALINA_BASE riêng và cập nhật proxy targets; không stop production A để chạy B.

### 21.2. Case B: VM mới báo Cannot assign requested address

**Bối cảnh:** Cấu hình copy từ VM cũ có Connector.address=10.50.1.20; VM mới chỉ có 10.50.1.21. ss cho biết port 8080 rảnh.

**Nguyên nhân:** IP 10.50.1.20 không local, không phải port bị chiếm. Đổi 8080 sang 8081 không giúp. Giải pháp là cấu hình đúng local/private interface hoặc wildcard có firewall phù hợp, và tránh hardcode IP của node cũ trong source-of-truth.

### 21.3. Case C: curl localhost PASS nhưng LB trả 502

**Bối cảnh:** Tomcat trên VM A bind 127.0.0.1:8080. curl local trả 200, LB trên VM B kết nối A:8080 bị refused.

**Nguyên nhân:** loopback của A không truy cập được từ VM B. Sửa local bind sang A private IP hoặc wildcard được bảo vệ, cập nhật LB target; không mở port công khai ngoài trust boundary.

### 21.4. Case D: Docker host port allocation failure

**Bối cảnh:** Container A đã publish host 18080; Docker cố publish container B cũng tại host 18080, fail trước khi JVM B khởi động.

**Nguyên nhân:** tranh host-published port, không phải Tomcat container port. Cấp host port khác hoặc dùng reverse proxy; các containers bridge mode vẫn có thể cùng listen 8080 trong namespace riêng.

### 21.5. Case E: Kubernetes localhost probe PASS nhưng Service FAIL

**Bối cảnh:** Tomcat trong Pod bind 127.0.0.1:8080. Exec probe curl localhost PASS; Service targetPort=8080 tới Pod IP bị refused.

**Nguyên nhân:** Pod loopback socket không nhận traffic tới Pod IP. Bind Pod interface/wildcard theo policy, kiểm tra endpointslices, readiness probe và NetworkPolicy. Không cần thay ClusterIP Service port 80 chỉ vì triệu chứng này.

### 21.6. Case F: IPv6 listener và IPv4 listener chồng lấn

**Bối cảnh:** Tomcat NIO bind [::]:8080 với dual-stack; Connector khác cố bind 0.0.0.0:8080 và báo EADDRINUSE.

**Nguyên nhân:** một IPv6 wildcard socket có thể nhận cả IPv4-mapped connections. Test curl -4/-6 và xác minh JVM/OS socket settings; cấp cổng/address khác. Không chỉnh preferIPv4Stack=true trên production khi chưa đánh giá tác động.

### 21.7. Case G: systemd active, HTTPS 8443 không nghe

**Bối cảnh:** Java process active, HTTP 8080 trả 200 nhưng HTTPS 8443 không LISTEN. Catalina log có Connector init/SSL/bind failure.

**Nguyên nhân:** một Connector lỗi không nhất thiết làm toàn JVM thoát. Giám sát từng required Connector, kiểm tra bind ownership và TLS keystore/certificate; không đánh dấu release PASS dựa trên một HTTP 200.

## 22. Bài thực hành staging: tái hiện và nhận diện lỗi

Các bài thực hành chỉ chạy trên **sandbox/test instance có quyền sở hữu**, không thực hiện trên production.

### 22.1. Bài 1: EADDRINUSE có kiểm soát

Dùng hai test instances hoặc một test process giữ port 18080 trong namespace riêng. Thử start Tomcat thứ hai cùng port, ghi BindException và ss/Get-NetTCPConnection. Cleanup chỉ test process/containers mình tạo, xác minh cổng đã giải phóng.

### 22.2. Bài 2: EADDRNOTAVAIL

Trong staging có địa chỉ tài liệu không gắn trên interface:

~~~xml
<Connector port="18080" address="192.0.2.50" protocol="HTTP/1.1" />
~~~

Quan sát Cannot assign requested address, xác nhận ip/Get-NetIPAddress không có IP ấy, rồi khôi phục address hợp lệ. Không thêm IP giả vào production.

### 22.3. Bài 3: loopback và wildcard

Lần 1 bind 127.0.0.1:18080, test localhost và private IP. Lần 2 bind 0.0.0.0:18080 chỉ trong sandbox, test lại từ remote client được phép. Ghi khác biệt về local bind và network filtering.

### 22.4. Bài 4: IPv4 và IPv6

Kiểm tra localhost resolver, ss IPv6 listeners và curl -4/-6. Nếu dùng address=::1 trong staging, script IPv4 có thể fail. Khôi phục configuration support đúng family theo requirement.

### 22.5. Bài 5: portOffset

Start hai Tomcat test instances có Server.portOffset khác nhau, đo actual HTTP/shutdown/HTTPS ports rồi sửa test clients. Không nhầm port offset với proxy mapping.

### 22.6. Bài 6: Docker host publish

Chạy hai containers listen container 8080 nhưng publish host 18080 và 18081; xác minh cả hai được. Cố publish cả hai tại host 18080 trên sandbox và quan sát Docker allocation error, sau đó cleanup những containers do harness tạo.

### 22.7. Bài 7: Kubernetes Pod IP vs localhost

Trong namespace staging, so exec curl localhost với request tới Pod IP qua Service. Sửa bind address và xác minh targetPort/endpointslices. Không sửa shared production Service.

### 22.8. Bài 8: TLS sau bind

Khởi động HTTPS 18443 ở staging, dùng curl với trusted CA và hostname matching. Thử wrong hostname để thấy TLS verification FAIL dù TCP LISTEN. Không dùng curl -k làm PASS.

### 22.9. Bài 9: stale process che lỗi canary

Để test Tomcat A nghe 18080, triển khai B định thay A nhưng chưa stop A. Một health check chỉ gọi 18080 có thể trả 200 từ A dù B fail. Thêm instance/version identity assertion và process PID ownership.

### 22.10. Bài 10: cleanup sau test

Stop bằng service manager/container harness sở hữu process, xác minh PID/port giải phóng và không để temporary resources. Không kill toàn bộ Java processes trên shared host.

## 23. Mẫu script quan sát trước và sau startup

Các script sau **chỉ đọc sockets và gửi HTTP GET**, không dừng process và không tự giải phóng cổng. Chúng dành cho sandbox với endpoint readiness do ứng dụng triển khai; bản production cần thêm identity, logging và permissions.

### 23.1. Bash: socket inventory + HTTP smoke

~~~sh
#!/usr/bin/env bash
set -euo pipefail

port=18080
url="http://127.0.0.1:18080/orders/health"

echo "Current listener(s):"
ss -ltnp "( sport = :$port )" || true

code="$(curl --silent --show-error \
  --connect-timeout 2 --max-time 5 \
  --output /dev/null --write-out '%{http_code}' "$url")"

if [ "$code" != "200" ]; then
  echo "HEALTH_FAIL: HTTP $code" >&2
  exit 1
fi
echo "HEALTH_PASS"
~~~

Nếu curl không kết nối được, với set -e script có thể thoát trước dòng HEALTH_FAIL; hệ thống CI phải lưu exit code và stderr của curl. Nếu HTTP 200 từ process cũ vẫn trả về khi canary mới fail, cần thêm identity/version assertions, không dựa một GET.

### 23.2. Bash: read-only PID inspection

~~~sh
#!/usr/bin/env bash
set -euo pipefail

port=18080
ss -ltnp "( sport = :$port )"
echo "READ_ONLY_PORT_INSPECTION_COMPLETE"
~~~

Không tự parse PID rồi kill trong cùng script: PID có thể thay đổi, process thuộc user khác, hoặc tên java không đủ chứng minh quyền sở hữu.

### 23.3. Windows PowerShell: listener/readiness

~~~powershell
$port = 18080
$listeners = @(Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue)
if ($listeners.Count -eq 0) {
    throw "No listener on port $port"
}
$listeners | Select-Object LocalAddress,LocalPort,OwningProcess

$response = Invoke-WebRequest -Uri 'http://127.0.0.1:18080/orders/health' -TimeoutSec 5 -UseBasicParsing
if ([int]$response.StatusCode -ne 200) {
    throw 'Unexpected HTTP status'
}
Write-Output 'HEALTH_PASS'
~~~

Trong pipeline, Get-NetTCPConnection hiển thị listener không có nghĩa listener đó là Tomcat mới; phải đối chiếu OwningProcess với service/MainPID và expected build/version. PowerShell Invoke-WebRequest behavior khác theo versions; kiểm tra trên runner thực.

### 23.4. Startup readiness retry có giới hạn

~~~sh
#!/usr/bin/env bash
set -euo pipefail

url="http://127.0.0.1:18080/orders/health"
ok=0
for attempt in 1 2 3 4 5 6 7 8 9 10; do
  if curl -fsS --connect-timeout 1 --max-time 3 \
      --output /dev/null "$url"; then
    ok=1
    break
  fi
  sleep 2
done

if [ "$ok" -ne 1 ]; then
  echo "STARTUP_READINESS_TIMEOUT" >&2
  exit 1
fi
echo "STARTUP_READINESS_PASS"
~~~

Mẫu này minh họa bounded retries, chưa có overall wall-clock deadline độc lập. Tổng thời gian có thể gồm timeout của mỗi attempt và sleep. Trong CI/orchestrator cần đặt deadline ngoài để tránh stuck job.

### 23.5. Port-check trước startup không loại được race

Kiểm tra một port rảnh lúc T0 không bảo đảm nó vẫn rảnh khi Tomcat bind ở T1. Một process khác có thể chiếm trong khoảng giữa (time-of-check to time-of-use). Thiết kế port allocation/source-of-truth, và **luôn kiểm chứng sau startup**.

### 23.6. Không quét port dải rộng để tìm “chỗ trống”

Trên server dùng chung, quét hàng nghìn cổng rồi chọn cổng trống đầu tiên có thể phá port inventory, firewall và monitoring. Chỉ sử dụng ports đã được cấp; port 0 chỉ phù hợp với các test harness/embedded scenarios có cơ chế khám phá port thật và không dùng static LB target.

## 24. CI/CD release gates cho thay đổi Connector

~~~mermaid
flowchart TD
    A["Xác định owner + current port inventory"]
    B["Static config/security policy"]
    C["catalina configtest"]
    D["Start Tomcat sandbox"]
    E["Inspect listeners + HTTP/TLS readiness"]
    F["Test từ LB/Service network"]
    G["Canary/drain/rollback ready"]
    H{"Các chỉ số đạt?"}
    I["Rollout từng batch"]
    R["Rollback và phân tích"]
    A --> B --> C --> D --> E --> F --> G --> H
    H -->|Có| I
    H -->|Không| R
~~~

### 24.1. Những điều kiện tối thiểu

- Expected listeners đúng TCP port, local address/family và Tomcat PID.
- Không có unexpected public listeners, nhất là AJP/shutdown/management.
- CATALINA_BASE, runtime JDK/Tomcat version và process user đúng.
- HTTP Context readiness đạt URL thật, không chỉ ROOT hoặc TCP connect.
- TLS certificate/hostname/SNI và reverse proxy path đã test nếu có HTTPS.
- Docker/Kubernetes host/Pod/Service port mapping khớp.
- Firewall/NetworkPolicy cho đúng nguồn cần kết nối, không mở rộng vô hạn.
- Old node không che failure của new canary.
- Rollback steps đã thử trên staging.

### 24.2. configtest có thể phát hiện bind conflict, nhưng chưa đủ

Với Tomcat bindOnInit=true, catalina configtest có thể bind socket lúc init và phát hiện EADDRINUSE. Tuy nhiên kết quả PASS không bảo đảm cổng còn rảnh khi start, không chứng minh mọi WAR và network hop đều hoạt động. Với bindOnInit=false, lỗi bind có thể chỉ xuất hiện khi start.

### 24.3. Rollback đổi port phải đổi mọi mapping liên quan

Nếu đổi Tomcat 8080→8180:

1. Restore Connector.port hoặc source-of-truth template đúng revision.
2. Restore portOffset/Server.port nếu có thay đổi.
3. Restore reverse proxy upstream, health target, Docker publish hoặc Kubernetes Service targetPort.
4. Restore firewall/security rules theo least privilege.
5. Drain và restart theo release protocol.
6. Verify old version/expected PID, listener, HTTP/HTTPS và auth readiness.

Chỉ đổi server.xml về 8080 nhưng giữ LB trỏ 8180 sẽ tiếp tục gây 502.

### 24.4. Theo dõi sau canary

Quan sát connection refused/timeouts, proxy 502/503, HTTP p99, Tomcat Connector metrics, CPU/GC, socket errors và readiness failures. Một lỗi địa chỉ bind chỉ xuất hiện từ một network segment có thể bị local smoke test bỏ sót.

### 24.5. Không tự biến changed port thành security regression

Một Connector được chuyển từ private IP sang 0.0.0.0 có thể vô tình public management/path nội bộ. Gate cần kiểm tra inbound paths từ đúng và sai nguồn, firewall rules, AJP binding/secret và TLS policy, không chỉ “service accessible”.

## 25. Runbook ứng cứu khi Tomcat không mở được cổng

Một runbook hữu ích cần giúp đội vận hành vừa thu đủ chứng cứ, vừa tránh làm outage nặng hơn. Mọi bước dưới đây phải áp dụng đúng quyền sở hữu và ưu tiên khôi phục dịch vụ theo SLO.

### Bước 1. Khoanh vùng chính xác

Xác định node, service, CATALINA_BASE, container/Pod, Connector, local IP/port và thời điểm lỗi. Nếu nhiều instances có chung một host hoặc Java process, không dựa vào từ khóa tomcat để chọn process.

Ghi:

~~~text
Incident started:
Node / namespace:
Expected Tomcat instance and BASE:
Expected HTTP/HTTPS/AJP addresses and ports:
Observed client result (refused, timeout, 404, 502, TLS):
Deployment/config revision:
~~~

### Bước 2. Xác định lỗi thực là bind hay reachability

Đọc Catalina/service logs. Tìm root cause:

- Address already in use → nghi trùng listening socket.
- Cannot assign requested address → nghi IP không có cục bộ.
- Permission denied → nghi service account/capability/security policy.
- Không có bind error nhưng client refused/timeout → nghi target/route/firewall hoặc process không listen.
- TCP thành công nhưng 404/500 → HTTP Host/Context/WAR hoặc dependency, không phải bản thân bind.

### Bước 3. Thu socket inventory có timestamp

Linux:

~~~sh
ss -ltnp
~~~

Windows:

~~~powershell
Get-NetTCPConnection -State Listen |
  Select-Object LocalAddress,LocalPort,OwningProcess
~~~

Lọc đúng family/protocol/port. Nếu chạy container, thu trong namespace phù hợp. Nếu thiếu PID vì quyền, đánh dấu giới hạn dữ kiện chứ không đoán owner.

### Bước 4. Xác minh owner process và service

Kiểm PID, command, start time, CATALINA_BASE, user, systemd/Windows Service hoặc Docker/K8s deployment. Không gửi tín hiệu stop dựa trên một PID chưa xác minh.

### Bước 5. Kiểm tra actual addresses

So Connector.address với ip -br addr hoặc Get-NetIPAddress. Xem IPv4/IPv6, wildcard/loopback và local interface. Nếu IP được resolve từ hostname, xác minh DNS trong cùng network namespace.

### Bước 6. Kiểm tra tất cả cổng của Tomcat

Đối chiếu Server.port, Server.portOffset, HTTP, HTTPS, AJP, shutdown, các Service/Connectors khác và ports do sidecars/reverse proxies sở hữu. Một service có thể lỗi ở HTTPS/shutdown dù HTTP đang hoạt động.

### Bước 7. Đọc sự kiện lifecycle

Xem lỗi phát sinh trong init hay start, xem bindOnInit và throwOnFailure. Xác định Connector nào failed, process còn chạy không, và configtest có dùng đúng environment không.

### Bước 8. Kiểm tra từng hop của client

So local curl/TCP với remote LB-side source; sau đó test HTTP Host/Context và TLS handshake. Nếu local PASS nhưng remote FAIL, ưu tiên IP bind hoặc firewall/NAT/pod routing. Không sửa WAR khi request chưa tới Servlet layer.

### Bước 9. Chọn phương án khôi phục có ít blast radius

- Nếu một canary mới tranh port với production cũ, ngăn canary nhận traffic và sửa allocation; không dừng production owner.
- Nếu IP không tồn tại, sửa cấu hình địa chỉ theo source-of-truth; không chọn ngẫu nhiên IP khác.
- Nếu thiếu quyền bind 443, dùng proxy/capability policy tối thiểu; không chạy root tùy tiện.
- Nếu Docker host-publish conflict, sửa host mapping; không nhất thiết đổi Tomcat container port.
- Nếu Kubernetes Service/targetPort sai, sửa manifest/network route; không coi Pod Java bind conflict.

### Bước 10. Thử trên staging/canary và giữ rollback

Chạy configtest rồi startup thật, xác minh listener và đúng version/PID, HTTP readiness, TLS verification, LB-side connectivity, auth endpoints. Ghi rõ điều kiện rollback và thời điểm đánh giá.

### Bước 11. Rollout từng bước

Drain node nếu cần; không restart đồng loạt. Sau mỗi batch, giám sát 5xx, p99, client refused/timeout, Connector metrics, sessions và active connections.

### Bước 12. Sau sự cố: ngăn tái phát

Thêm port inventory, static config validation, OS listener assertion, network-path smoke, PID ownership check và release gate phù hợp. Ghi root cause cụ thể thay vì “Tomcat không lên”.

## 26. Cây quyết định chẩn đoán nhanh

~~~mermaid
flowchart TD
    A["Client không truy cập được Tomcat"]
    B{"Catalina log có BindException?"}
    C{"Address already in use?"}
    D["Xác định LISTEN owner/PID, family, namespace"]
    E{"Cannot assign requested address?"}
    F["Đối chiếu Connector.address với local interfaces/DNS"]
    G{"Permission denied?"}
    H["Kiểm service account/capability/OS policy"]
    I{"Expected socket LISTEN?"}
    J["Đọc Connector lifecycle, portOffset, startup logs"]
    K{"Local TCP/HTTP PASS?"}
    L["Kiểm protocol, HTTP Host/Context, TLS"]
    M["Kiểm LB proxy target, firewall, Docker/K8s routing"]
    A --> B
    B -->|Có| C
    C -->|Có| D
    C -->|Không| E
    E -->|Có| F
    E -->|Không| G
    G -->|Có| H
    G -->|Không| J
    B -->|Không| I
    I -->|Không| J
    I -->|Có| K
    K -->|Không| L
    K -->|Có| M
~~~

Đây là cây phân luồng triage, không phải bảo chứng nguyên nhân chỉ có một loại. Một hệ thống có thể vừa sai bind address, vừa sai proxy upstream target; sửa một phía chưa chắc người dùng đã truy cập được.

### 26.1. Dữ kiện cần lưu mỗi lần

- Error code và exception cause chain nguyên gốc đã làm sạch.
- Local address:port/family/protocol thực và process/PID owner.
- Service/Pod/container identity, CATALINA_BASE và Tomcat/JDK version.
- Expected vs observed ports bao gồm Server.portOffset.
- Config revision và lần deploy gần nhất.
- Local HTTP, client-side proxy/LB và TLS verification results.
- Action đã thử, kết quả, rollback status và người được phê duyệt.

### 26.2. Không dùng một kết quả green để loại bỏ mọi giả thuyết

Ví dụ:

~~~text
systemd active: true
HTTP 8080 healthy: true
HTTPS 8443 LISTEN: false
Browser /orders: 502
~~~

Đây là trạng thái có thể xảy ra. systemd và HTTP 8080 không đủ để nói 8443 hoạt động. CI/monitoring phải có expected Connector inventory.

### 26.3. Thời gian quan sát là một phần của chứng cứ

Port owner có thể đổi do restart loop, health target bị cập nhật sau deploy hoặc Kubernetes endpoints thay đổi khi Pod rollout. Mỗi kết quả phải có timestamp; không so PID/port snapshot trước rollout với lỗi 10 phút sau mà không kiểm tra sự thay đổi.

## 27. Ranh giới an toàn trong khắc phục port conflict

### 27.1. Không kill trước khi biết ownership

Các lệnh như kill -9, fuser -k, taskkill /F, Stop-Process -Force có thể cắt ngang traffic hoặc làm mất dữ liệu. Không dùng chúng làm bước xử lý mặc định. Quy trình ưu tiên: xác minh service, drain traffic, stop theo lifecycle, xác nhận socket release, chỉ escalation khi chính sách yêu cầu.

### 27.2. Không public Connector ngoài chủ đích

Chuyển Connector.address từ loopback sang 0.0.0.0 có thể mở cổng trên Internet-facing interfaces. Nếu chỉ reverse proxy được phép truy cập, dùng private bind address/ACL hoặc firewall theo topology. AJP cần secret/trusted proxy; Tomcat Manager/Host Manager không nên public.

### 27.3. Không bỏ qua certificate validation

Khi HTTPS cổng 8443 mở nhưng client TLS lỗi, việc dùng curl --insecure chỉ để nhận 200 che vấn đề xác thực máy chủ. Test phải kiểm trust chain, hostname/SNI và certificate validity bằng CA phù hợp. Port bind và TLS trust là hai tiêu chí khác nhau.

### 27.4. Không thay JVM flags không kiểm soát

Thay preferIPv4Stack, heap, GC, JVM vendor hoặc JDK version để chữa một conflict chưa xác minh có thể ảnh hưởng tất cả WAR trong cùng JVM. Nên sửa theo root cause, test trên staging và giữ rollback.

### 27.5. Không disable firewall toàn cục

Nếu client remote timeout nhưng Tomcat local HTTP PASS, xem security group/network policy cho đúng source/destination/port. Mở một allow rule chính xác có review khác với tắt toàn bộ firewall hoặc cho inbound 0.0.0.0/0.

### 27.6. Bảo mật dữ liệu chẩn đoán

Process command lines, docker inspect, systemd EnvironmentFile, Tomcat server.xml và certificate configuration có thể chứa secrets. Chỉ thu phần cần thiết, làm sạch credential/token, giới hạn ticket/log permissions và thời gian lưu.

### 27.7. Kiểm thử khi không có traffic thật

Các thử nghiệm gây BindException, đổi bind IP, fail TLS hoặc cố tình sai proxy target nên chạy trong sandbox/canary đã được cho phép, không thực hiện trên toàn cụm production đang nhận request. Chỉ can thiệp production theo runbook đã có approvals và kế hoạch khôi phục.

## 28. Checklist production trước và sau khi thay Connector

1. Xác định đúng Tomcat instance, CATALINA_HOME và CATALINA_BASE.
2. Xác nhận Tomcat 10.1 version, JDK thực chạy process và service manager.
3. Xác nhận owner của từng local listening socket bằng PID/service/container.
4. Có bản inventory HTTP/HTTPS/AJP/shutdown/management ports theo node/namespace.
5. Kiểm tra IPv4/IPv6 family và địa chỉ local thực, không chỉ số port.
6. Phân biệt 127.0.0.1, 0.0.0.0, ::1, :: và một private interface IP.
7. Không nhầm bind address với public hostname, DNS hoặc HTTP Host header.
8. Connector.address không trỏ tới LB VIP remote không tồn tại trên local interface.
9. Xác nhận Server.portOffset và actual port của mọi Connector.
10. Nếu shutdown port=-1, stop lifecycle không phụ thuộc standard shutdown scripts.
11. HTTP Connector và AJP Connector có default bind behavior được kiểm tra riêng.
12. AJP chỉ bật khi cần, có secret và network trust boundary.
13. Kiểm tra bindOnInit khi giải thích lỗi trong configtest hay startup.
14. Biết throwOnFailure/EXIT_ON_INIT_FAILURE ảnh hưởng error propagation.
15. Không coi process alive hoặc systemd active là mọi Connector đều ready.
16. Nếu nhiều Tomcat instances cùng host, các BASE và ports không conflict.
17. Không có stale old JVM đang giữ cổng của deployment mới.
18. Không suy từ TIME_WAIT rằng một service đang LISTEN.
19. Trên Linux, ss/lsof/fuser chỉ được dùng để kiểm tra owner trước khi can thiệp.
20. Trên Windows, đối chiếu Get-NetTCPConnection OwningProcess với service.
21. Nếu PID 4/HTTP.sys, xác minh URL ACL/reservation trước khi đổi hệ thống.
22. Không tự kill/stop một process chỉ vì nó đang giữ cổng dự kiến.
23. Nếu dùng Docker, biết rõ host published port và container listening port.
24. Nếu dùng Kubernetes, phân biệt Service port, targetPort, Pod IP, hostPort và NodePort.
25. Các containers cùng Pod/hostNetwork được kiểm tra về port collision.
26. Test local loopback và Pod/private IP riêng, không chỉ một exec curl localhost.
27. Reverse proxy/LB upstream trỏ đúng IP:port và đúng Host/Context.
28. Firewall, security group và NetworkPolicy chỉ cho phép nguồn cần thiết.
29. Không mở wildcard Internet-facing khi chỉ internal proxy cần truy cập.
30. Kiểm tra HTTPS handshake, CA/hostname/SNI và certificate expiry thật.
31. Không dùng curl --insecure để đánh dấu TLS PASS.
32. Nếu reverse proxy terminate TLS, không giả định Tomcat phải nghe 8443.
33. Test servlet Context /orders thay vì chỉ kiểm trang ROOT.
34. Nếu Tomcat listen nhưng WAR 404/500, điều tra Host/Servlet/classloader/JNDI.
35. Startup/configtest chạy trên đúng CATALINA_BASE và environment đã render.
36. Live startup và listener inspection bắt buộc sau configtest.
37. Test từ nguồn client/Proxy/LB network chứ không chỉ Tomcat localhost.
38. Có timeout và bounded retries trong test harness.
39. Có canary/drain, rollback mappings và version/PID identity checks.
40. Theo dõi 5xx/p99, connection failures, restart loops và logs sau rollout.
41. Các thao tác test cố ý gây conflict chỉ chạy trên staging có quyền sở hữu.
42. Secrets không xuất hiện trong process output/diagnostic ticket công khai.
43. File cấu hình sửa đúng nguồn sự thật, không bị service wrapper ghi đè.
44. Nếu lỗi là Permission denied, xem privileges/OS policy chứ không chạy root.
45. Sau fix, verify không còn unexpected public listeners và không phá app khác.

## 29. Câu hỏi tự ôn tập và tình huống phỏng vấn

**Câu 1.** Tomcat báo Address already in use ở 8080. Điều đầu tiên cần làm?

**Gợi ý:** xác nhận actual local address/family/port, process owner bằng ss hoặc Get-NetTCPConnection, rồi đối chiếu CATALINA_BASE/service identity. Chưa dừng process.

**Câu 2.** Khác biệt giữa EADDRINUSE và EADDRNOTAVAIL?

**Gợi ý:** EADDRINUSE là endpoint trùng/không bind được vì local socket conflict; EADDRNOTAVAIL thường là địa chỉ IP muốn bind không tồn tại trên local interface/namespace.

**Câu 3.** Tomcat bind 127.0.0.1:8080, curl trên máy trả 200 nhưng reverse proxy remote trả 502. Vì sao?

**Gợi ý:** reverse proxy từ máy khác không thể truy cập loopback của Tomcat host. Cần private bind interface/wildcard với firewall/trust policy và đúng LB upstream.

**Câu 4.** Khi dùng Server.portOffset=1000 và Connector.port=8080, listener thực ở đâu?

**Gợi ý:** 9080; shutdown Server.port cũng bị offset nếu bật. Phải xác minh actual server.xml và process logs.

**Câu 5.** Vì sao Tomcat có thể ở trạng thái active dù HTTPS Connector không mở?

**Gợi ý:** lifecycle error handling/throwOnFailure có thể cho phép process tiếp tục khi một Connector thất bại. Phải test từng expected listener.

**Câu 6.** configtest có phát hiện trùng cổng không?

**Gợi ý:** Có thể, vì Connector.bindOnInit mặc định true và configtest chạy initialization; nhưng kết quả còn tùy throwOnFailure, cấu hình và runtime, không thay live readiness.

**Câu 7.** Docker -p 18080:8080 bị lỗi allocated host port; có nên đổi server.xml 8080?

**Gợi ý:** Chưa. Lỗi host publishing ở Docker, còn container port 8080 có thể dùng ở nhiều bridge namespaces.

**Câu 8.** Kubernetes Pod curl localhost:8080 PASS nhưng Service targetPort=8080 FAIL?

**Gợi ý:** Pod có thể chỉ bind loopback, hoặc Service selector/endpoints/NetworkPolicy sai. Test Pod IP và từng network hop.

**Câu 9.** ss thấy [::]:8080; có chắc IPv4 port 8080 trống không?

**Gợi ý:** Không. Java NIO/NIO2 dual-stack có thể nhận IPv4-mapped connections. Phải test -4/-6 và OS/JVM settings.

**Câu 10.** Có thể tăng maxThreads để sửa BindException?

**Gợi ý:** Không. maxThreads chi phối request-processing concurrency, không sửa local socket conflict.

**Câu 11.** Hai Tomcat instances cùng host, HTTP khác port nhưng shutdown đều 8005 thì sao?

**Gợi ý:** Vẫn có thể va shutdown port. Kiểm tra Server.port/portOffset hoặc tắt shutdown port với lifecycle manager phù hợp.

**Câu 12.** Tomcat HTTPS 8443 LISTEN nhưng browser báo certificate mismatch; đây có phải bind failure?

**Gợi ý:** Không. Socket có thể đúng; TLS certificate/SNI/hostname verification lỗi ở tầng giao thức/bảo mật.

**Câu 13.** Vì sao không dùng kill -9 hoặc fuser -k ngay khi thấy port 8080 có PID?

**Gợi ý:** PID có thể thuộc production owner khác; force kill gây outage/mất in-flight requests. Xác minh ownership, drain và stop đúng lifecycle trước.

**Câu 14.** Một DNS record public trỏ tới LB, có nên dùng làm Connector.address ở Tomcat phía sau?

**Gợi ý:** Thường không, vì Connector bind vào local interface chứ không bind được remote LB VIP. Dùng local private IP/wildcard có network policy.

## 30. Tóm tắt mô hình tư duy

Khi thấy Tomcat không phục vụ được HTTP, hãy đặt câu hỏi theo thứ tự:

~~~text
1. Đúng Tomcat process, BASE, service user và cấu hình chưa?
2. Có BindException không? Chính xác EADDRINUSE, EADDRNOTAVAIL hay EACCES?
3. Socket owner là ai; đang LISTEN ở address/family/port nào?
4. Có Server.portOffset hoặc Connector khác tranh port không?
5. Tomcat có chạy trong host, container, Pod hay network namespace đặc biệt?
6. TCP connect được từ chính nơi client/proxy hoạt động không?
7. HTTP/HTTPS/AJP protocol và TLS trust đúng chưa?
8. Host/Context/WAR readiness có hoạt động trên socket đó không?
9. Cách sửa có tạo security exposure hoặc ngắt service khác không?
10. Đã có canary, monitor và rollback chưa?
~~~

**Một số kết luận cốt lõi:**

- **EADDRINUSE** → tìm listening socket owner và endpoint chồng lấn.
- **EADDRNOTAVAIL** → kiểm IP cục bộ, DNS và network namespace.
- **EACCES** → kiểm account/capabilities/security policy, không chạy root mặc định.
- **Loopback-only** → curl local có thể PASS, remote proxy vẫn FAIL.
- **IPv6 wildcard** → có thể chồng IPv4 theo Java NIO/OS, cần test thực.
- **Tomcat Connector port ≠ Docker host port ≠ Kubernetes Service port ≠ public LB port**.
- **configtest PASS ≠ Connector và WAR ready**, dù bindOnInit=true có thể phát hiện conflict ở init.
- **Process alive ≠ mọi Connector healthy**, vì failure có thể chỉ ảnh hưởng một Connector.

Port conflict không phải bài toán thử ngẫu nhiên các con số 8081/8082 cho tới khi service chạy. Đó là bài toán xác định đúng **local address, TCP port, owner, network namespace, lifecycle và trust boundary**, rồi thay đổi có kiểm soát, kiểm chứng từ đúng điểm client và giữ an toàn cho các services còn lại.

## 31. Tài liệu tham khảo chính thức

- Apache Tomcat 10.1 — HTTP Connector Configuration (address, port, bindOnInit, throwOnFailure): https://tomcat.apache.org/tomcat-10.1-doc/config/http.html
- Apache Tomcat 10.1 — AJP Connector Configuration (loopback, secretRequired): https://tomcat.apache.org/tomcat-10.1-doc/config/ajp.html
- Apache Tomcat 10.1 — Server Component (shutdown port, portOffset): https://tomcat.apache.org/tomcat-10.1-doc/config/server.html
- Apache Tomcat 10.1 — Service Component: https://tomcat.apache.org/tomcat-10.1-doc/config/service.html
- Apache Tomcat 10.1 — Host Configuration: https://tomcat.apache.org/tomcat-10.1-doc/config/host.html
- Apache Tomcat 10.1 — Context Configuration: https://tomcat.apache.org/tomcat-10.1-doc/config/context.html
- Apache Tomcat 10.1 — Security Considerations: https://tomcat.apache.org/tomcat-10.1-doc/security-howto.html
- Apache Tomcat 10.1 — SSL/TLS Configuration How-To: https://tomcat.apache.org/tomcat-10.1-doc/ssl-howto.html
- Apache Tomcat 10.1 — RUNNING.txt (startup/stop): https://tomcat.apache.org/tomcat-10.1-doc/RUNNING.txt
- Apache Tomcat 10.1 — Monitoring and Management: https://tomcat.apache.org/tomcat-10.1-doc/monitoring.html
- Oracle Java 21 — Networking Properties: https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/doc-files/net-properties.html
- Microsoft Learn — Get-NetTCPConnection: https://learn.microsoft.com/en-us/powershell/module/nettcpip/get-nettcpconnection
- Microsoft Learn — netsh http: https://learn.microsoft.com/en-us/windows-server/networking/technologies/netsh/netsh-http
- Docker Docs — Publishing and Exposing Ports: https://docs.docker.com/get-started/docker-concepts/running-containers/publishing-ports/
- Kubernetes Docs — Service Networking: https://kubernetes.io/docs/concepts/services-networking/service/
- Kubernetes Docs — Pod Networking: https://kubernetes.io/docs/concepts/services-networking/
- Kubernetes Docs — Configure Liveness, Readiness and Startup Probes: https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/
