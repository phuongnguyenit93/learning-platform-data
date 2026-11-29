# Địa chỉ lắng nghe, port và giới hạn truy cập

Tomcat Connector là điểm tiếp nhận kết nối mạng của một Tomcat Service. Mỗi Connector gắn với một giao thức và một địa chỉ lắng nghe gồm IP cùng TCP port. Cấu hình đúng địa chỉ và port quyết định máy nào có thể mở kết nối đến Tomcat; các giới hạn kết nối, thread pool, timeout và quy tắc firewall quyết định hệ thống chịu được bao nhiêu lưu lượng và request nào được phép đi tiếp.

Khi vận hành production, cần phân biệt ba việc: địa chỉ mà tiến trình Tomcat bind trên máy chủ, cổng TCP mà Connector lắng nghe và địa chỉ nguồn của client được phép truy cập. Thuộc tính address của Connector điều khiển địa chỉ cục bộ; nó không phải danh sách IP client được phép. Việc giới hạn nguồn truy cập cần được thực hiện ở firewall, reverse proxy hoặc chính sách Valve phù hợp.

## 1. Connector lắng nghe ở đâu?

Một Connector HTTP có thể được hình dung như một socket server đang lắng nghe tại một cặp địa chỉ:

```text
IP cục bộ + TCP port
Ví dụ: 10.20.1.15:8080
```

Khi client kết nối đến địa chỉ này, hệ điều hành chuyển kết nối TCP đến socket mà Connector đã mở. Tomcat đọc dữ liệu HTTP, tạo request/response và chuyển request vào Engine của Service.

Ví dụ cấu hình cơ bản:

```xml
<Connector
    address="127.0.0.1"
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="20000" />
```

Trong ví dụ này, Connector chỉ lắng nghe trên loopback IPv4. Ứng dụng hoặc reverse proxy chạy trên cùng máy có thể kết nối đến 127.0.0.1:8080; máy khác trong mạng không thể kết nối trực tiếp qua địa chỉ mạng của máy chủ.

### Các kiểu địa chỉ thường gặp

| Địa chỉ | Ý nghĩa | Trường hợp sử dụng |
|---|---|---|
| 127.0.0.1 | Loopback IPv4 | Chỉ client chạy trên cùng máy |
| ::1 | Loopback IPv6 | Chỉ client IPv6 trên cùng máy |
| 10.x.x.x, 172.16–31.x.x, 192.168.x.x | Địa chỉ IPv4 private | Lắng nghe trên interface mạng nội bộ |
| 0.0.0.0 | Mọi interface IPv4 cục bộ | Nhận kết nối trên tất cả interface IPv4 |
| :: | Địa chỉ wildcard IPv6 | Lắng nghe trên các interface IPv6; hành vi nhận IPv4 còn phụ thuộc OS/socket dual-stack |

Nếu bỏ thuộc tính address, Connector thường bind trên các địa chỉ cục bộ theo mặc định của implementation và hệ điều hành. Không nên suy luận phạm vi truy cập chỉ từ việc không có thuộc tính này; hãy xác minh socket thực tế sau khi Tomcat khởi động.

Ví dụ, một máy có cả interface quản trị 10.20.1.15 và interface public 203.0.113.20. Nếu Connector bind vào 0.0.0.0, nó có thể nhận kết nối qua cả hai interface IPv4. Nếu chỉ cần phục vụ reverse proxy nội bộ, bind vào 10.20.1.15 hoặc loopback sẽ thu hẹp bề mặt mạng.

### Bind address không phải client address

Cần phân biệt:

- address: IP cục bộ của máy chủ mà Connector mở socket.
- Địa chỉ nguồn: IP của client đang kết nối đến socket.
- RemoteAddrValve hoặc RemoteCIDRValve: cơ chế Tomcat có thể dùng để cho phép/chặn request theo địa chỉ client mà Tomcat nhìn thấy.
- Firewall/security group: lớp mạng có thể chặn kết nối trước khi request đến Tomcat.

Ví dụ, đặt address là 127.0.0.1 không có nghĩa là “chỉ cho phép client có IP 127.0.0.1” trên mọi interface. Nó có nghĩa là socket chỉ bind loopback. Ngược lại, bind 0.0.0.0 không tự động mở port ra Internet nếu firewall và network policy vẫn chặn lưu lượng bên ngoài.

## 2. TCP port và cách chọn port

Port là số hiệu endpoint TCP trên một địa chỉ IP. Dải port TCP có 16 bit, từ 0 đến 65535; các port từ 1 đến 1023 thường được gọi là well-known/privileged ports. Trên Unix/Linux, tiến trình thông thường cần quyền đặc biệt hoặc capability phù hợp để bind port thấp hơn 1024. Với Tomcat chạy bằng tài khoản dịch vụ không đặc quyền, cách triển khai phổ biến là để reverse proxy lắng nghe 80/443 và chuyển tiếp đến port nội bộ như 8080/8443.

Một số port thường thấy trong môi trường Tomcat:

| Port ví dụ | Vai trò thường gặp | Lưu ý |
|---|---|---|
| 8080 | HTTP Connector nội bộ | Không phải cổng bắt buộc; có thể đổi theo môi trường |
| 8443 | HTTPS Connector | Chỉ là HTTPS khi Connector được cấu hình TLS |
| 8009 | AJP Connector trong một số cấu hình | Chỉ bật khi cần và giới hạn truy cập |
| 8005 | Shutdown port trong một số cấu hình cũ/mặc định | Không phải HTTP; nên giới hạn nội bộ hoặc vô hiệu hóa theo cấu hình hỗ trợ |

Các giá trị trên chỉ là ví dụ. Hãy kiểm tra server.xml, trạng thái socket và cấu hình của reverse proxy thay vì giả định một Tomcat instance đang dùng các port này.

### Port lắng nghe khác port outbound

Khi Tomcat gọi database hoặc dịch vụ HTTP bên ngoài, kết nối đi ra thường dùng một source port tạm thời do OS cấp. Port tạm thời này không phải Connector đang lắng nghe và không cần khai báo trong server.xml.

Ví dụ:

```text
Client -> Tomcat:8080
Tomcat -> Database:5432
Tomcat -> External API:443
```

Connector điều khiển cổng nhận kết nối vào. Firewall outbound và cấu hình network của ứng dụng quyết định Tomcat có thể gọi các dịch vụ bên ngoài hay không.

### Tránh xung đột port

Trên cùng một địa chỉ IP, hai tiến trình thường không thể đồng thời bind cùng một TCP port với cùng kiểu socket. Nếu Tomcat báo Address already in use, có thể:

- Một Tomcat instance khác đã chiếm port.
- Một service khác đang lắng nghe trên port đó.
- Hai Connector trong cùng instance khai báo trùng port và địa chỉ.
- Một tiến trình cũ chưa dừng hoàn toàn sau lần restart trước.

Có thể dùng cùng một port trên hai địa chỉ IP cụ thể khác nhau nếu OS và cách bind cho phép. Tuy nhiên, Connector bind 0.0.0.0:8080 thường xung đột với Connector khác bind 10.20.1.15:8080, vì socket wildcard đã bao phủ địa chỉ đó.

Khi chạy nhiều Tomcat instance trên một máy, mỗi instance cần có bộ port không xung đột, CATALINA_BASE riêng và log riêng. Đừng chỉ đổi HTTP port mà quên HTTPS, AJP hoặc shutdown port nếu các cổng đó vẫn được bật.

## 3. Cấu hình address và port trong server.xml

Connector được khai báo bên trong Service. Ví dụ một HTTP Connector chỉ nhận kết nối từ reverse proxy chạy cùng máy:

```xml
<Service name="Catalina">
    <Connector
        address="127.0.0.1"
        port="8080"
        protocol="org.apache.coyote.http11.Http11NioProtocol"
        connectionTimeout="20000"
        maxConnections="500"
        acceptCount="100" />

    <Engine name="Catalina" defaultHost="localhost">
        <Host name="localhost" appBase="webapps" />
    </Engine>
</Service>
```

Nếu reverse proxy nằm trên một máy khác trong mạng private, thay loopback bằng địa chỉ private phù hợp, ví dụ 10.20.1.15. Đồng thời cấu hình firewall chỉ cho phép IP hoặc subnet của proxy kết nối đến port 8080.

Nếu muốn Connector nhận trên tất cả interface IPv4, có thể dùng:

```xml
<Connector
    address="0.0.0.0"
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol" />
```

Cách bind này có thể cần thiết trong container, nơi proxy hoặc load balancer truy cập qua interface mạng của container. Khi đó phải giới hạn truy cập bằng port publishing, firewall, security group hoặc network policy. Bind wildcard bên trong container không đồng nghĩa tự động công khai dịch vụ ra Internet; phạm vi phơi lộ còn phụ thuộc cách container port được publish.

### Một Service có nhiều Connector

Có thể khai báo HTTP và HTTPS Connector trong cùng Service để cùng chuyển request vào một Engine:

```xml
<Service name="Catalina">
    <Connector
        address="10.20.1.15"
        port="8080"
        protocol="org.apache.coyote.http11.Http11NioProtocol" />

    <Connector
        address="10.20.1.15"
        port="8443"
        protocol="org.apache.coyote.http11.Http11NioProtocol"
        SSLEnabled="true">
        <SSLHostConfig>
            <Certificate
                certificateKeystoreFile="/etc/tomcat/server.p12"
                certificateKeystorePassword="${keystore.password}"
                type="RSA" />
        </SSLHostConfig>
    </Connector>

    <Engine name="Catalina" defaultHost="app.internal">
        <Host name="app.internal" appBase="webapps" />
    </Engine>
</Service>
```

Hai Connector có thể có chính sách bind, TLS và giới hạn riêng. Nếu TLS được kết thúc ở reverse proxy, Tomcat có thể chỉ cần HTTP Connector nội bộ; nếu TLS kết thúc trực tiếp tại Tomcat, cần quản lý chứng chỉ, private key, protocol/cipher và quyền đọc keystore.

SSLEnabled="true" mới bật xử lý TLS cho Connector theo cấu hình tương ứng. Việc chọn port 8443 tự nó không mã hóa kết nối. Tương tự, port 8080 không bắt buộc phải là HTTP trong mọi kiến trúc; protocol thực tế do thuộc tính protocol và cấu hình Connector quyết định.

## 4. Giới hạn kết nối: maxConnections, acceptCount và maxThreads

Ba thuộc tính này thường bị nhầm là cùng giới hạn số người dùng. Chúng kiểm soát các phần khác nhau của đường đi request:

| Thuộc tính | Kiểm soát | Khi đạt giới hạn |
|---|---|---|
| maxConnections | Số kết nối đồng thời Connector quản lý | Connector ngừng nhận thêm kết nối để xử lý cho đến khi có slot; hành vi queue tiếp theo phụ thuộc OS và Connector |
| acceptCount | Hàng đợi kết nối chờ ở tầng socket khi năng lực xử lý đã đạt ngưỡng | Kết nối có thể phải chờ trong backlog; nếu backlog đầy, client có thể timeout hoặc bị từ chối |
| maxThreads | Số worker thread xử lý request khi Connector dùng thread pool nội bộ | Request phải chờ worker rảnh hoặc bị ảnh hưởng bởi giới hạn hàng đợi |

maxConnections là giới hạn kết nối TCP đang được Connector quản lý. Một kết nối keep-alive có thể tồn tại giữa nhiều request HTTP; vì vậy số kết nối không đồng nghĩa số request đang chạy đồng thời.

acceptCount liên quan đến backlog của socket. Đây không phải một hàng đợi ứng dụng có cam kết giữ đủ đúng số request như cấu hình. OS có thể điều chỉnh giới hạn backlog và hành vi khi queue đầy phụ thuộc hệ điều hành, kernel và loại Connector.

maxThreads điều khiển worker thread của Connector khi dùng pool nội bộ. Nếu Connector tham chiếu Executor bên ngoài, hãy điều chỉnh giới hạn tại Executor. Tăng maxThreads không làm database xử lý nhanh hơn và có thể khiến số request đồng thời vượt quá khả năng của dependency.

Ví dụ cấu hình để minh họa các giới hạn:

```xml
<Connector
    address="10.20.1.15"
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxConnections="500"
    acceptCount="100"
    maxThreads="100"
    connectionTimeout="20000" />
```

Các con số này không phải cấu hình tối ưu chung. Cần đo tải thực tế, latency p95/p99, số kết nối, worker đang bận, CPU, heap và khả năng của database trước khi điều chỉnh.

### Khi nào nên tăng từng giới hạn?

- Tăng maxConnections khi số kết nối đồng thời hợp lệ thường xuyên chạm giới hạn và máy chủ còn đủ tài nguyên socket, bộ nhớ cùng năng lực xử lý.
- Điều chỉnh acceptCount khi cần có backlog cho các đợt tăng tải ngắn; backlog quá lớn chỉ làm request chờ lâu hơn nếu ứng dụng không thể xử lý kịp.
- Tăng maxThreads khi worker pool là nút thắt đã được xác minh và dependency có thể chịu thêm request đồng thời.
- Nếu worker bị giữ bởi truy vấn database hoặc HTTP call chậm, hãy xem timeout, connection pool và thời gian xử lý dependency trước khi tăng thread.

## 5. Keep-alive và timeout của kết nối

HTTP/1.1 thường sử dụng persistent connection (keep-alive), cho phép nhiều request/response dùng lại cùng một TCP connection. Cách này giảm chi phí bắt tay TCP và TLS, nhưng kết nối nhàn rỗi vẫn chiếm một slot trong giới hạn kết nối của Connector.

Một số thuộc tính cần xem xét:

| Thuộc tính | Vai trò |
|---|---|
| connectionTimeout | Giới hạn thời gian chờ ở giai đoạn đọc request/kết nối theo hành vi Connector |
| keepAliveTimeout | Thời gian chờ request tiếp theo trên kết nối keep-alive khi được cấu hình |
| maxKeepAliveRequests | Số request tối đa có thể xử lý trên một kết nối keep-alive |
| maxConnections | Giới hạn số kết nối đồng thời mà Connector quản lý |

Nếu timeout quá dài, client chậm hoặc kết nối nhàn rỗi có thể giữ slot lâu. Nếu timeout quá ngắn, client có thể phải mở lại kết nối thường xuyên, tăng chi phí TCP/TLS và tạo tải cho hệ thống.

Không nên đặt timeout cực thấp để “chặn client chậm” mà không xem xét mạng di động, proxy và thời gian truyền request body hợp lệ. Cần thống nhất timeout giữa client, reverse proxy, load balancer và Tomcat để tránh tầng ngoài chờ lâu hơn tầng trong hoặc ngắt request khi backend vẫn đang xử lý.

## 6. Giới hạn nguồn truy cập bằng firewall và proxy

Thuộc tính address chỉ quyết định interface cục bộ nơi Tomcat lắng nghe. Muốn chỉ cho một số máy hoặc subnet truy cập, cần dùng các lớp kiểm soát nguồn.

Một mô hình thường gặp:

```mermaid
flowchart LR
    INTERNET["Internet / Client"]
    FW["Firewall / Security Group<br/>Allow nguồn tin cậy"]
    PROXY["Reverse Proxy<br/>TLS, ACL, rate limit"]
    TOMCAT["Tomcat Connector<br/>Private IP:8080"]
    APP["Web application"]
    INTERNET --> FW --> PROXY --> TOMCAT --> APP
```

Trong mô hình này:

- Firewall chỉ mở cổng public cần thiết, thường là 443 tại reverse proxy.
- Port Tomcat 8080 chỉ cho phép địa chỉ của reverse proxy hoặc subnet nội bộ.
- Tomcat không cần lắng nghe trên interface public nếu chỉ nhận request từ mạng private.
- Nếu proxy và Tomcat cùng máy, có thể bind Connector vào loopback.
- Nếu có nhiều proxy, cần liệt kê đúng dải IP của các node proxy trong firewall.

Ví dụ Linux với UFW, chỉ cho subnet proxy truy cập port 8080:

```bash
sudo ufw allow from 10.20.0.0/16 to any port 8080 proto tcp
sudo ufw status numbered
```

Lệnh allow cần đi cùng policy inbound phù hợp và phải được kiểm tra với các rule hiện có. Không giả định một rule Allow riêng lẻ sẽ chặn các nguồn khác nếu firewall đang có rule mở rộng hơn.

Ví dụ Windows Firewall:

```powershell
New-NetFirewallRule -DisplayName "Tomcat HTTP from reverse proxy" -Direction Inbound -Protocol TCP -LocalPort 8080 -RemoteAddress 10.20.0.0/16 -Action Allow
```

Các lệnh là ví dụ; phải thay subnet theo mạng thật và kiểm tra chính sách firewall hiện có. Quy tắc Allow mới có thể không đủ nếu đã có quy tắc Block ưu tiên hoặc policy ở lớp khác.

### Giới hạn IP ở tầng Tomcat

Trong một số tình huống, có thể dùng Valve để áp dụng allow/deny ở cấp Engine, Host hoặc Context. Ví dụ minh họa:

```xml
<Engine name="Catalina" defaultHost="app.internal">
    <Valve
        className="org.apache.catalina.valves.RemoteCIDRValve"
        allow="10.20.0.0/16,192.0.2.25/32" />

    <Host name="app.internal" appBase="webapps" />
</Engine>
```

Cấu hình trên minh họa cách giới hạn theo CIDR. Hãy kiểm tra cú pháp và thuộc tính của Valve trong phiên bản Tomcat đang dùng. Khi Tomcat đứng sau proxy, địa chỉ client mà Valve nhìn thấy có thể là địa chỉ proxy; cần cấu hình RemoteIpValve và trusted proxy đúng cách trước khi dựa vào IP client. Chỉ tin cậy các header chuyển tiếp từ proxy do mình quản lý, vì client có thể tự gửi header giả mạo.

Firewall ở tầng mạng vẫn nên là lớp bảo vệ chính cho port nội bộ. Valve là lớp kiểm soát request bổ sung, không thay thế network policy.

## 7. Reverse proxy, TLS termination và port nội bộ

Một kiến trúc phổ biến là để Nginx, Apache HTTP Server hoặc load balancer nhận HTTPS ở cổng 443, sau đó chuyển tiếp HTTP qua mạng nội bộ đến Tomcat ở cổng 8080.

```mermaid
flowchart TB
    CLIENT["Browser / API client"]
    HTTPS["Reverse proxy<br/>Public :443 / TLS"]
    PRIVATE["Private network<br/>HTTP :8080"]
    CONNECTOR["Tomcat Connector<br/>10.20.1.15:8080"]
    ENGINE["Engine / Host / Context"]
    CLIENT -->|"HTTPS"| HTTPS
    HTTPS -->|"HTTP nội bộ"| PRIVATE
    PRIVATE --> CONNECTOR
    CONNECTOR --> ENGINE
```

Lợi ích của mô hình này:

- Chứng chỉ TLS tập trung tại proxy/load balancer.
- Tomcat có thể bind trên loopback hoặc private interface.
- Firewall chỉ cần cho proxy truy cập port Tomcat.
- Proxy có thể thực hiện rate limit, request filtering, access logging và health check.
- Có thể thay đổi số Tomcat backend mà không công khai từng port nội bộ.

Nếu TLS kết thúc ở proxy, hãy cấu hình forwarded headers và RemoteIpValve phù hợp để ứng dụng nhận đúng scheme, host và địa chỉ client. Chỉ tin cậy header từ proxy đã xác định. Nếu cần mã hóa cả đoạn proxy-to-Tomcat, cấu hình HTTPS ở Connector backend hoặc dùng một cơ chế bảo vệ mạng phù hợp.

## 8. Port trong container và môi trường orchestration

Trong Docker hoặc Kubernetes, cần phân biệt port bên trong container với port được công bố trên host hoặc Service.

Ví dụ Docker:

```bash
docker run -p 127.0.0.1:8080:8080 tomcat-image
```

Cú pháp trên chỉ publish host port 8080 trên loopback host và ánh xạ vào container port 8080. Tomcat bên trong container thường phải bind vào interface mạng của container (thường là wildcard) để traffic từ host/bridge đến được socket. Nếu Tomcat chỉ bind 127.0.0.1 bên trong container, kết nối đến địa chỉ container từ bên ngoài namespace có thể không tới được Connector.

Việc bind wildcard trong container không có nghĩa cần publish port ra tất cả interface host. Có thể giới hạn địa chỉ host khi publish port, dùng firewall hoặc chỉ expose qua private network. Trong Kubernetes, Service, Ingress và NetworkPolicy quyết định cách client đi đến Pod; containerPort trong manifest chủ yếu mô tả port và không tự tạo chính sách firewall.

Ví dụ khái niệm:

```yaml
containers:
  - name: tomcat
    image: tomcat:10.1
    ports:
      - name: http
        containerPort: 8080
```

NetworkPolicy có thể giới hạn Pod nào được kết nối đến Pod Tomcat trên port 8080. Cần kiểm tra CNI hỗ trợ NetworkPolicy và policy đang áp dụng trong namespace. Một khai báo containerPort đơn lẻ không phải biện pháp kiểm soát truy cập.

## 9. Kiểm tra port và địa chỉ đang lắng nghe

Sau khi thay đổi Connector, hãy xác minh socket thực tế. Không nên chỉ dựa vào việc Tomcat ghi Server startup vì Connector có thể bind trên địa chỉ hoặc port khác dự kiến.

### Linux

Liệt kê TCP socket đang LISTEN:

```bash
sudo ss -ltnp
sudo ss -ltnp 'sport = :8080'
```

Có thể dùng lsof nếu đã cài:

```bash
sudo lsof -nP -iTCP:8080 -sTCP:LISTEN
```

Kết quả giúp xác định PID, process và địa chỉ bind. 0.0.0.0:8080 thể hiện wildcard IPv4; 127.0.0.1:8080 chỉ loopback; một private IP cụ thể thể hiện bind theo interface đó.

### Windows PowerShell

Kiểm tra socket:

```powershell
$listener = Get-NetTCPConnection -State Listen -LocalPort 8080 | Select-Object -First 1
$listener | Select-Object LocalAddress, LocalPort, OwningProcess
Get-Process -Id $listener.OwningProcess
```

Kiểm tra kết nối từ một máy client:

```powershell
Test-NetConnection -ComputerName 10.20.1.15 -Port 8080
```

Hoặc dùng curl để xem phản hồi HTTP:

```bash
curl -v http://10.20.1.15:8080/
```

Một kết nối TCP thành công chỉ chứng minh port có thể nhận kết nối. Nó chưa chứng minh ứng dụng đúng Context path hoặc dependency nghiệp vụ đã sẵn sàng. Hãy kiểm tra thêm endpoint health phù hợp.

## 10. Đọc triệu chứng khi client không truy cập được

| Triệu chứng | Khả năng cần kiểm tra |
|---|---|
| Connection refused | Không có process lắng nghe trên IP:port; bind sai interface; Connector chưa start |
| Connection timed out | Firewall, security group, route, NetworkPolicy hoặc backlog đang chặn/đầy |
| Kết nối được từ localhost nhưng không từ máy khác | Connector bind loopback hoặc firewall chỉ cho local |
| Kết nối được từ host nhưng không từ container khác | Bind address trong container, port publishing, bridge/network policy |
| HTTP 404 | TCP/HTTP đã đến server; kiểm tra Host, Context path và mapping |
| HTTP 403 | Valve, proxy ACL, ứng dụng hoặc chính sách bảo mật từ chối |
| HTTP 502/504 từ proxy | Proxy không kết nối được backend, upstream timeout hoặc backend quá tải |
| Address already in use khi startup | Port đã được process/Connector khác chiếm |
| Request chậm khi tải cao | Thread pool, maxConnections, backlog, dependency và keep-alive |
| Số connection tăng nhưng CPU thấp | Client giữ keep-alive, request chờ I/O hoặc dependency bị block |

Quy trình điều tra nên đi từ ngoài vào trong:

1. Xác định client đang kết nối hostname, IP và port nào.
2. Kiểm tra DNS hoặc địa chỉ upstream tại reverse proxy.
3. Kiểm tra firewall/security group và route giữa hai máy.
4. Trên máy Tomcat, xác nhận process đang LISTEN đúng IP:port.
5. Thử kết nối từ chính máy Tomcat rồi từ máy proxy.
6. Kiểm tra Connector startup log và access log.
7. Nếu HTTP đã đến Tomcat, kiểm tra Host header, Context path, Valve và ứng dụng.

Đừng thay đổi đồng thời address, port và firewall khi chưa biết lớp nào đang chặn. Mỗi phép kiểm tra nên giúp loại trừ một tầng cụ thể.

## 11. Kịch bản thực tế: chỉ reverse proxy được truy cập Tomcat

Giả sử hệ thống có:

- Reverse proxy: 10.20.0.10.
- Tomcat: 10.20.1.15.
- Public HTTPS được proxy nhận ở port 443.
- Tomcat HTTP nội bộ ở port 8080.

Cấu hình Connector:

```xml
<Connector
    address="10.20.1.15"
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxConnections="500"
    acceptCount="100"
    connectionTimeout="20000" />
```

Firewall trên máy Tomcat chỉ cho phép proxy:

```bash
sudo ufw allow from 10.20.0.10 to any port 8080 proto tcp
```

Kiểm tra từ proxy:

```bash
curl -v http://10.20.1.15:8080/health
```

Kết quả mong đợi là proxy kết nối được đến Tomcat và nhận response health phù hợp. Từ một máy client khác trong mạng, kết nối trực tiếp đến port 8080 phải bị firewall từ chối hoặc timeout theo policy. Client bên ngoài chỉ truy cập HTTPS trên reverse proxy.

Nếu proxy không kết nối được, kiểm tra lần lượt: Tomcat có bind 10.20.1.15 không, route có tồn tại không, firewall có cho phép source 10.20.0.10 không, proxy có trỏ đúng backend port không và ứng dụng có trả lời endpoint hay không.

## 12. Điều chỉnh giới hạn theo tải production

Không có một bộ giá trị maxConnections, acceptCount và maxThreads tối ưu cho mọi ứng dụng. Hãy thu thập baseline trước khi thay đổi:

- Concurrent connections và tỷ lệ keep-alive.
- Request rate, p95/p99 latency và error rate.
- Busy threads, current thread count và queue của Executor.
- CPU, heap, garbage collection và native memory.
- Connection pool của database và thời gian truy vấn.
- Thời gian chờ ở dịch vụ ngoài và tỷ lệ timeout.
- File descriptor, socket state và network throughput.

Một số nguyên tắc:

- Đảm bảo maxConnections phù hợp với bộ nhớ và khả năng quản lý socket của OS.
- Giữ acceptCount đủ cho burst ngắn nhưng tránh tạo backlog quá lớn khiến client chờ lâu.
- Đặt maxThreads dựa trên CPU, thời gian I/O và giới hạn database/dependency.
- Cấu hình timeout hữu hạn cho Connector, proxy và dependency.
- Dùng keep-alive hợp lý để giảm chi phí kết nối nhưng không giữ socket nhàn rỗi quá lâu.
- Theo dõi số kết nối ở cả proxy và Tomcat để phát hiện chênh lệch hoặc rò rỉ connection.
- Thay đổi từng nhóm tham số và so sánh cùng workload trước/sau.

Nếu tăng maxThreads từ 100 lên 500 trong khi database chỉ chịu được 80 kết nối hoạt động, ứng dụng có thể tạo nhiều request chờ database hơn, tăng latency và timeout. Khi đó cần tối ưu truy vấn, connection pool hoặc điều tiết request thay vì tiếp tục tăng thread.

## 13. Checklist bảo vệ Connector trước production

- [ ] Xác nhận Connector thuộc đúng Service và protocol.
- [ ] Chọn address theo interface cần phục vụ: loopback, private IP hoặc wildcard có chủ đích.
- [ ] Xác nhận port không xung đột với tiến trình hoặc instance khác.
- [ ] Không phơi shutdown port hoặc AJP ra mạng không tin cậy.
- [ ] Chỉ publish port Tomcat cần thiết; ưu tiên proxy/load balancer làm điểm public.
- [ ] Dùng firewall/security group để chỉ cho nguồn tin cậy truy cập port nội bộ.
- [ ] Nếu dùng RemoteCIDRValve, xác minh địa chỉ client và trusted proxy.
- [ ] Phân biệt maxConnections, acceptCount và maxThreads.
- [ ] Đặt connectionTimeout và keepAliveTimeout theo đặc điểm client/proxy.
- [ ] Kiểm tra TLS, certificate và private key nếu Connector trực tiếp phục vụ HTTPS.
- [ ] Xác minh socket LISTEN sau startup và thử từ cả local lẫn máy proxy.
- [ ] Theo dõi latency, connection count, thread pool và error rate sau triển khai.
- [ ] Có cấu hình rollback và ghi lại port/address cũ trước khi thay đổi.

Connector là ranh giới mạng đầu tiên của Tomcat. Bind address xác định interface cục bộ, port xác định endpoint TCP, còn firewall/proxy/Valve xác định nguồn request được phép tiếp cận hoặc đi tiếp. Khi phân biệt rõ các vai trò này và điều chỉnh giới hạn theo số liệu tải thực tế, Tomcat có thể phục vụ kết nối ổn định mà vẫn giữ bề mặt truy cập trong phạm vi mong muốn.
