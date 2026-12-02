# Cân bằng tải HTTP và tích hợp AJP theo nhu cầu

Khi một ứng dụng Java web cần phục vụ nhiều người dùng hoặc không được phép phụ thuộc vào một Tomcat duy nhất, hệ thống thường đặt **reverse proxy/load balancer** phía trước nhiều instance Tomcat. Proxy nhận request từ client, chọn backend còn khỏe, chuyển request tới đúng Connector rồi gửi response trở lại. Kết nối **proxy → Tomcat** có thể dùng HTTP/1.1, HTTPS hoặc **AJP**; lựa chọn nào cũng cần phối hợp với `HttpSession`, cấu hình URL công khai, health check, giới hạn kết nối và chính sách bảo mật.

Trong phần lớn triển khai mới, **HTTP reverse proxy là lựa chọn đơn giản và dễ vận hành**: dễ hỗ trợ TLS nội bộ khi cần, WebSocket/HTTP Upgrade, tracing, công cụ chẩn đoán và nhiều loại proxy. **AJP (Apache JServ Protocol)** vẫn hữu ích trong một số hệ thống tích hợp Apache HTTP Server/mod_jk hoặc mod_proxy_ajp, nhưng có mô hình trust đặc biệt và phải khóa chặt mạng, secret và request attributes. Không chọn AJP chỉ vì cho rằng nó đương nhiên nhanh hơn HTTP.

Bài học nằm trong module vận hành **Apache Tomcat như servlet container**, nối từ Connector/Coyote, Servlet và session tới triển khai WAR, TLS, logging, giám sát và xử lý sự cố production.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Vẽ được đường đi client → load balancer → Tomcat → servlet với HTTP và AJP.
- Phân biệt reverse proxy, load balancing, SSL termination, session affinity và session replication.
- Cấu hình HTTP load balancing với Apache httpd `mod_proxy_balancer` và hiểu một phương án Nginx đơn giản.
- Sử dụng `Engine.jvmRoute` và `JSESSIONID` để giải thích sticky session, lỗi lệch route và failover.
- Thiết kế health/readiness checks, timeout, connection reuse, draining và rolling deployment.
- Giải thích AJP13 và thời điểm tích hợp với `mod_proxy_ajp` hoặc `mod_jk` có lý do thực tế.
- Cấu hình AJP Connector an toàn qua `address`, `secretRequired`, `secret` và kiểm soát attributes.
- Cấu hình `RemoteIpValve` và forwarded headers mà không tin dữ liệu do client tự giả mạo.
- Kiểm tra TLS, redirect, URL, cookie, session, lỗi 502/503/504 và chỉ số vận hành.
- Đề xuất tiêu chí quyết định HTTP/HTTPS hay AJP cho hệ thống production.

## 1. Sơ đồ tổng quan cân bằng tải Tomcat

Giả sử một ứng dụng `/catalog` chạy trên hai Tomcat riêng biệt. Reverse proxy nhận HTTPS công khai và cân bằng request vào hai backend trong mạng ứng dụng.

```text
                          Internet / Browser
                          HTTPS app.example.test
                                   |
                                   v
                         +--------------------+
                         | Reverse proxy / LB |
                         | TLS, routing, WAF  |
                         | health, retry      |
                         +--------------------+
                             |           |
            HTTP(S) / AJP    |           |   HTTP(S) / AJP
                             v           v
                       +-----------+ +-----------+
                       | Tomcat A  | | Tomcat B  |
                       | nodeA     | | nodeB     |
                       | /catalog  | | /catalog  |
                       +-----------+ +-----------+
                             |           |
                             +-----+-----+
                                   |
                                   v
                         Database / shared services
```

Các vai trò tách biệt:

| Thành phần | Trách nhiệm chính | Không tự giải quyết |
|---|---|---|
| Client | Gửi HTTPS request, giữ cookie/token | Không biết instance Tomcat nào được chọn nếu proxy che giấu |
| Reverse proxy | TLS termination, định tuyến, cân bằng tải, health, giới hạn request | Không tự sao chép `HttpSession` giữa hai Tomcat |
| Tomcat HTTP/AJP Connector | Tiếp nhận request từ proxy, chuyển vào Coyote/Catalina | Không tự quyết định backend khác để failover |
| Tomcat Context/Servlet | Xử lý nghiệp vụ, tạo response, có thể dùng session | Không tự cung cấp LB ngoại vi |
| Database/session store | Lưu dữ liệu cần bền vững hoặc state phân tán | Không thay thế phân quyền và health check ứng dụng |

**Cân bằng tải** là phân phối request; **high availability** còn cần kiểm tra lỗi, loại node hỏng, có đủ capacity ở node còn lại và quản lý dữ liệu. Hai Tomcat sau proxy chưa đương nhiên là HA nếu cùng phụ thuộc một DB không dự phòng hoặc chỉ có một proxy duy nhất.

## 2. Chọn giao thức cho đoạn proxy → Tomcat

| Phương án | Điểm mạnh | Điểm cần lưu ý | Dùng khi |
|---|---|---|---|
| HTTP/1.1 nội bộ | Phổ biến, dễ debug, proxy hỗ trợ tốt | Không mã hóa nếu là HTTP thường | Đường truyền mạng riêng đã được bảo vệ đủ theo policy |
| HTTPS nội bộ | Mã hóa, có thể xác minh backend certificate/mTLS | Quản lý CA, cert, rotation và overhead TLS | Đoạn mạng không tin cậy, zero-trust hoặc bắt buộc compliance |
| AJP13 | Hợp với một số hạ tầng Apache httpd/mod_jk và metadata AJP | **Không mã hóa**, secret không thay thế TLS, request attributes cần được hạn chế | Có yêu cầu tích hợp Apache/AJP cụ thể được chấp nhận bảo mật |

HTTP/2 ở đoạn **client → proxy** không buộc đoạn **proxy → Tomcat** cũng phải HTTP/2. Proxy có thể nhận HTTP/2/TLS rồi chuyển HTTP/1.1 tới Tomcat; ứng dụng vẫn xử lý cùng Servlet request. Tương tự, nếu chọn AJP, HTTP/2 của client kết thúc ở proxy, không có nghĩa AJP đã biến thành HTTP/2.

### 2.1. HTTP cân bằng tải và HTTP proxying khác gì?

**Reverse proxy một backend** chỉ chuyển request tới một Tomcat. **Load balancing** dùng một pool nhiều backend và thuật toán lựa chọn (round-robin, weighted, least-connections, request-count…). Nếu session là state trong RAM, thuật toán phân phối request còn tương tác với affinity/cookie; chỉ bật round-robin có thể làm người dùng mất session khi request đến node khác.

### 2.2. Khi nào AJP có lý do rõ ràng?

- Đang vận hành Apache HTTP Server với `mod_proxy_ajp` hoặc `mod_jk`, có cấu hình và kinh nghiệm quản trị AJP.
- Cần truyền một số thông tin request mà connector/proxy integration hiện có dùng qua AJP, đã đánh giá rõ thuộc tính được phép.
- Đang migrate hệ thống legacy và cần duy trì giao thức backend trong giai đoạn kiểm soát thay đổi.

Nếu dùng Nginx hoặc load balancer cloud phổ biến và không có yêu cầu AJP, **HTTP/HTTPS thường thuận tiện hơn**. Đừng bật AJP Connector “để dành”; Connector không dùng tới nên bị vô hiệu hóa hoặc loại khỏi `server.xml`.

## 3. Thiết kế HTTP load balancing với Apache httpd

Apache HTTP Server 2.4 có các module `mod_proxy`, `mod_proxy_http`, `mod_proxy_balancer` và balancer method như `mod_lbmethod_byrequests`. Chúng có thể đưa nhiều Tomcat HTTP backend vào cùng một pool.

### 3.1. Mô hình lab

| Thành phần | Địa chỉ riêng minh họa | Vai trò |
|---|---|---|
| Apache httpd | `10.50.0.5:443` | Reverse proxy TLS và load balancer |
| Tomcat A | `10.50.0.11:8080` | Ứng dụng `/catalog`, route `nodeA` |
| Tomcat B | `10.50.0.12:8080` | Ứng dụng `/catalog`, route `nodeB` |
| Public hostname | `app.example.test` | Browser sử dụng HTTPS |

Các địa chỉ `10.50.0.x` chỉ minh họa mạng riêng. Phải thay theo IP thật và cấu hình firewall phù hợp; không mặc định các node lab tồn tại.

### 3.2. Cấu hình Tomcat HTTP Connector

Trong `server.xml` của **Tomcat A**:

```xml
<!-- Tomcat A: Service hiện có, phần Connector bên trong -->
<Connector address="10.50.0.11"
           port="8080"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           connectionTimeout="20000"
           maxThreads="200"
           maxConnections="8192"
           redirectPort="8443" />
```

Với **Tomcat B**, cấu hình tương đương nhưng `address="10.50.0.12"`. Việc đặt `address` giúp Connector chỉ bind trên interface backend dự kiến; firewall còn phải **chỉ cho proxy/health checker tin cậy truy cập**. Không trực tiếp expose cổng 8080 ra Internet.

`maxThreads`, `maxConnections`, `acceptCount` và `connectionTimeout` xử lý những giới hạn khác nhau. Không tăng `maxThreads` vô điều kiện khi latency tăng: nguyên nhân có thể nằm ở DB pool, số request chờ upstream hoặc CPU TLS tại proxy.

### 3.3. Cấu hình httpd balancer với stickiness

Ví dụ fragment VirtualHost (cần `mod_ssl`, `mod_proxy`, `mod_proxy_http`, `mod_proxy_balancer`, `mod_lbmethod_byrequests` và `mod_headers`; certificate path, host và backend phải thay):

```apache
<VirtualHost *:443>
    ServerName app.example.test
    SSLEngine on
    SSLCertificateFile /etc/httpd/tls/fullchain.pem
    SSLCertificateKeyFile /etc/httpd/tls/privkey.pem

    ProxyRequests Off
    ProxyPreserveHost On

    # Ví dụ chỉ khi httpd là edge proxy trực tiếp nhận client.
    # Bỏ các forwarded headers giả mạo trước khi mod_proxy thêm metadata mới.
    RequestHeader unset X-Forwarded-For
    RequestHeader unset X-Forwarded-Host
    RequestHeader unset X-Forwarded-Server
    RequestHeader set X-Forwarded-Proto "https"
    ProxyAddHeaders On

    <Proxy "balancer://catalog-http">
        BalancerMember "http://10.50.0.11:8080" route=nodeA
        BalancerMember "http://10.50.0.12:8080" route=nodeB
        ProxySet lbmethod=byrequests stickysession=JSESSIONID
    </Proxy>

    ProxyPass        "/catalog/" "balancer://catalog-http/catalog/" connectiontimeout=3 timeout=30
    ProxyPassReverse "/catalog/" "balancer://catalog-http/catalog/"
</VirtualHost>
```

Đây là **ví dụ triển khai lab/staging**, không phải file đầy đủ để copy production. SSL certificate phải hợp lệ, proxy phải chặn `/manager` và các URL quản trị không được phép, đồng thời phải có health check, giới hạn request, log và timeout phù hợp. Nếu không có nhu cầu dùng sticky session, bỏ `stickysession` và cân nhắc state ngoài tiến trình/ứng dụng stateless.

Lưu ý `ProxyPassReverse` giúp chỉnh các header redirect phù hợp với URL proxy trong trường hợp backend trả location cần rewrite; nó **không tự sửa tất cả URL trong HTML/JSON**, không tự chỉnh mọi `Set-Cookie` `Path`/`Domain` và không giải quyết ứng dụng sinh absolute link sai. Duy trì cùng public path `/catalog` tại proxy và backend để giảm những vấn đề này.

### 3.4. Bảo vệ forwarded headers tại edge

Proxy có thể thêm `X-Forwarded-For`, `X-Forwarded-Proto` và `X-Forwarded-Host`. Client độc hại cũng có thể tự gửi chúng. Do đó:

1. Proxy ở biên phải **xóa hoặc ghi đè** các forwarded header từ nguồn không tin cậy trước khi chuyển tiếp.
2. Chỉ những proxy có IP được trust mới được ảnh hưởng địa chỉ client và scheme trong Tomcat.
3. Nếu có nhiều hop, xác định rõ proxy đầu tiên tin cậy, proxy trung gian và thứ tự IP trong `X-Forwarded-For`.
4. Không dùng header do client tự khai để quyết định authentication, origin security hay allowed IP.

Nếu proxy đã nhận HTTPS công khai, servlet vẫn có thể thấy request nội bộ HTTP/8080, gây redirect về `http://...` hoặc cookie thiếu `Secure` nếu không cấu hình scheme/forwarding đúng. Phần `RemoteIpValve` bên dưới giải quyết chuyện này theo mô hình trust.

## 4. Một phương án HTTP bằng Nginx

Nginx phù hợp với HTTP reverse proxy và các thuật toán upstream cơ bản. Ví dụ **không có session affinity**, dành cho API stateless hoặc ứng dụng đã đưa state cần chia sẻ ra ngoài:

```nginx
upstream catalog_backends {
    least_conn;
    server 10.50.0.11:8080 max_fails=3 fail_timeout=10s;
    server 10.50.0.12:8080 max_fails=3 fail_timeout=10s;
    keepalive 32;
}

server {
    listen 443 ssl;
    server_name app.example.test;
    ssl_certificate     /etc/nginx/tls/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/privkey.pem;

    location /catalog/ {
        proxy_pass http://catalog_backends;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        # Nginx trong ví dụ là edge proxy: không nối thêm XFF từ client.
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_connect_timeout 3s;
        proxy_read_timeout 30s;
    }
}
```

Nginx `least_conn` chọn backend theo số kết nối active theo cách Nginx thực hiện; `max_fails` và `fail_timeout` là cơ chế fail detection thụ động, **không tương đương readiness check chủ động từ ứng dụng**. Ví dụ trên giả định Nginx là edge proxy trực tiếp; nếu Nginx nằm sau edge proxy khác, `$scheme` và `$remote_addr` có thể phản ánh **hop hiện tại**, không phải HTTPS public/IP client thật. Khi đó cần cấu hình trusted real-IP/forwarding theo đúng topology và không tin header từ nguồn tùy ý.

Đừng giả định `ip_hash` trong Nginx là lựa chọn session affinity tuyệt đối: nhiều client sau NAT có thể đi vào một node, IP có thể đổi, và `ip_hash` không tự parse hậu tố `jvmRoute` trong `JSESSIONID`. Muốn route theo session cookie cần cấu hình/tính năng proxy phù hợp hoặc dùng session store phân tán.

## 5. Sticky session và jvmRoute của Tomcat

Khi Tomcat A có session trong RAM, request kế tiếp cần quay lại Tomcat A để giữ state, trừ khi session đã được replicate hoặc lưu ở store bên ngoài. **Sticky session/session affinity** là một cách ưu tiên request cùng client/session về cùng backend.

Tomcat hỗ trợ `Engine.jvmRoute`: suffix route được nối vào session ID mà container tạo. Ví dụ:

```text
JSESSIONID=ABCD1234.nodeA
                      ^^^^^
                       route
```

Apache httpd `mod_proxy_balancer` có thể đọc suffix sau dấu chấm trong cookie `JSESSIONID` để định tuyến tới worker có `route=nodeA`.

### 5.1. Cấu hình jvmRoute khác nhau ở mỗi Tomcat

Trong phần `Engine` đang có của `server.xml`, bổ sung `jvmRoute` chứ không tạo thêm một Engine thứ hai:

```xml
<!-- Tomcat A, trích phần mở đầu Engine hiện hữu -->
<Engine name="Catalina" defaultHost="localhost" jvmRoute="nodeA">
    <!-- Các Host/Context hiện tại giữ nguyên. -->
</Engine>
```

Tomcat B dùng `jvmRoute="nodeB"`. Các giá trị này phải khớp `route=nodeA` và `route=nodeB` ở `BalancerMember` của proxy, và phải **duy nhất** trong nhóm các instance có thể nhận cùng request.

`jvmRoute` không phải hostname DNS và không tự tạo cơ chế sao chép session. Khi Tomcat A chết, LB có thể chuyển request đến B; **B có thể không tìm thấy session ID tương ứng** nếu chỉ dùng session trong RAM.

### 5.2. Cookie routing và URL rewriting

Một request có thể có:

```http
GET /catalog/cart HTTP/1.1
Host: app.example.test
Cookie: JSESSIONID=ABCD1234.nodeA
```

Với `stickysession=JSESSIONID`, mod_proxy_balancer tìm `nodeA` và ưu tiên Tomcat A nếu backend còn khả dụng. Nếu Cookie `Path`, `Domain` hoặc `Secure` sai, browser có thể không gửi session cookie và proxy không có thông tin affinity.

Tomcat còn có URL rewriting dạng `;jsessionid=...`, nhưng để ID xuất hiện trên URL dễ lộ qua log/history/Referer. Ưu tiên cookie HTTPS và, với ứng dụng phù hợp, chọn session tracking mode `COOKIE` thay vì bật URL-based tracking vì lý do tương thích chưa rõ.

### 5.3. Session affinity không đồng nghĩa session replication

| Tình huống | Sticky session, state ở RAM | Sticky + session replication | Session store bên ngoài |
|---|---|---|---|
| Request bình thường | Thường tới cùng node | Thường tới cùng node | Có thể xử lý nhiều node nếu store/locking cho phép |
| Một node crash | Session có thể mất | Có thể khôi phục ở node khác nếu replication đã đồng bộ | Có thể khôi phục tùy HA của store |
| Rolling deploy | Cần drain/session lifetime | Cần tương thích serialization và deployment | Cần tương thích data schema/session format |
| Chi phí | Đơn giản | Network và bộ nhớ bản sao | I/O và độ phức tạp external store |

Tomcat cluster có `DeltaManager`, `BackupManager` và các thành phần replication; cấu hình cluster cần đánh dấu ứng dụng `<distributable/>`, attributes serializable và kiểm thử failover thật. Bật sticky session không bật clustering, và bật clustering không đảm bảo dữ liệu bị thay đổi ngay bên trong một mutable attribute được replicate đúng.

## 6. Thuật toán chọn backend và giới hạn affinity

| Chiến lược | Cách chọn | Lợi ích | Rủi ro/trade-off |
|---|---|---|---|
| Round-robin/request-count | Chia request theo lượt hoặc theo tải request | Đơn giản cho stateless | Request cùng phiên có thể đổi node |
| Weighted | Node mạnh nhận nhiều request hơn | Phù hợp capacity không đều | Weight không phản ánh DB contention hay latency thực |
| Least connections | Chọn node ít connection hơn | Có thể hữu ích khi request/connection kéo dài | HTTP keep-alive không tương đương số task đang chạy |
| Cookie/session affinity | Ưu tiên backend theo route | Giữ session RAM tại node | Hotspot và session loss khi node hỏng |
| Consistent hashing | Dựa trên key để giữ phân phối khi pool đổi | Giảm dịch chuyển key trong một số mô hình | Không tự đảm bảo state hoặc bảo mật key |

Đừng đánh giá thành công chỉ bằng phân phối 50/50. Một node có session nặng, database pool nhỏ hoặc GC pause lớn có thể nghẽn dù số request bằng node khác. Kết hợp load testing và backend health để điều chỉnh capacity.

### 6.1. Session affinity có thể tạo hotspot

Giả sử nhiều session có lưu lượng lớn đều được ghim vào nodeA. Dù nodeB rảnh, những request đó vẫn quay về nodeA. Khi quá tải, tăng số node mới không tự phân phối lại những session đã gắn route; cần chính sách drain, expire, external session store hoặc từng bước đổi route có kiểm soát.

## 7. Health check và readiness quyết định LB có được gửi request không

Một backend mở port 8080 không nhất thiết sẵn sàng phục vụ nghiệp vụ. Có thể Tomcat đã bind Connector nhưng Context chưa khởi tạo xong, DataSource chưa kết nối hoặc ứng dụng đang drain.

Phân biệt:

- **Liveness:** process hoặc runtime còn hoạt động; không nên phụ thuộc quá nhiều vào DB tạm thời.
- **Readiness:** node có thực sự sẵn sàng nhận **request nghiệp vụ mới** không, dựa trên dependencies bắt buộc và chế độ drain.
- **Startup:** quá trình khởi động chưa hoàn tất, có thể cho phép thời gian lớn hơn.

Thiết kế `GET /catalog/health/ready` chỉ trả thành công khi có thể nhận request; endpoint này không nên tạo `HttpSession` mới và không được lộ thông tin nhạy cảm. Nếu cần auth/allowlist trên health endpoint, bảo đảm LB có credential hoặc truy cập mạng riêng.

### 7.1. Active và passive health checks

| Kiểu | Cách hoạt động | Điểm mạnh | Hạn chế |
|---|---|---|---|
| Active | Proxy định kỳ gọi `/health/ready` | Phát hiện lỗi trước khi request thật tới | Phụ thuộc tính năng/modules của proxy và endpoint đúng |
| Passive | Quan sát connect timeout, 502/503, failure count | Không cần endpoint riêng | Có thể cần request thật bị lỗi mới phát hiện |
| External control | Orchestrator tự gỡ backend/drain | Dễ tích hợp deploy/auto scaling | Cần đồng bộ config với proxy và trạng thái thực tế |

Apache httpd có `mod_proxy_hcheck` cho active health checks ở các bản hỗ trợ; không nên coi `retry` hay `status` của BalancerMember là thay thế hoàn toàn readiness probe. Nginx open-source có passive failure detection mặc định trong nhiều cấu hình; active health checks có thể phụ thuộc edition/module hoặc công cụ bên ngoài.

### 7.2. Graceful drain trước khi dừng node

Một rolling deployment hợp lý:

1. Thông báo proxy không gửi **request/session mới** tới node sắp cập nhật.
2. Giữ request đang chạy và, nếu cần, session sticky cũ cho đến khi hết thời hạn drain đã xác định.
3. Đợi in-flight requests/WebSocket streams hoặc chủ động đóng theo contract.
4. Stop/deploy/start Tomcat hoặc nâng version WAR đúng phương pháp.
5. Chạy startup/readiness, smoke test và kiểm tra lỗi.
6. Thêm node trở lại pool từng bước, theo dõi p95/p99, error rate và active sessions.

Không gộp thao tác “disable backend” với “kill process ngay” nếu đang có request hoặc session chưa hoàn tất. Với state chỉ ở RAM, drain chưa đủ để bảo toàn toàn bộ session sau khi hết thời hạn; cần chính sách người dùng có thể đăng nhập lại hoặc giải pháp state replication/store.

## 8. AJP13 là gì?

**AJP13** là giao thức nhị phân trên TCP giữa front-end web server và servlet container. Nó có thể truyền method, URI, header, metadata SSL, thông tin remote user và một số request attributes bằng AJP packet.

```text
Browser HTTPS
      |
      v
Apache HTTP Server (TLS + routing)
      |
      | AJP13 frames qua private network
      v
Tomcat AjpNioProtocol :8009
      |
      v
Coyote -> Catalina -> Servlet
```

AJP không phải HTTP request dạng text, không phải TLS và không phải kết nối WebSocket. Đừng dùng `curl http://host:8009` để kiểm thử AJP endpoint: curl HTTP không tạo AJP frame hợp lệ. Hãy kiểm tra qua fronting proxy hoặc công cụ chuyên biệt đã được cấp phép.

### 8.1. AJP được dùng qua những công cụ nào?

- **`mod_proxy_ajp`** của Apache HTTP Server: sử dụng URL `ajp://backend:8009` trong `ProxyPass` hoặc `BalancerMember`.
- **`mod_jk`** (Apache Tomcat Connectors): cấu hình worker và load balancer riêng; hữu ích cho hạ tầng legacy có chính sách mod_jk hiện hữu.
- Một số web server/connector đặc thù khác nếu còn được dự án hỗ trợ.

Các phiên bản Tomcat hiện đại dùng AJP Connector NIO/NIO2. **APR/native HTTP/AJP Connector cũ đã bị loại bỏ từ Tomcat 10.1**, nhưng AJP NIO/NIO2 vẫn có thể được sử dụng. Không copy class protocol của APR cũ vào cấu hình Tomcat 10.1/11.

### 8.2. Vì sao bảo mật AJP phải nghiêm ngặt?

AJP cho phép phía proxy chuyển thông tin có ý nghĩa nội bộ tới Tomcat, bao gồm request attributes mà ứng dụng hoặc container có thể sử dụng. Nếu một client không tin cậy kết nối trực tiếp tới cổng AJP, ranh giới trust bị phá vỡ. Các sự cố bảo mật AJP trong quá khứ (ví dụ họ lỗi thường được nhắc tới với tên Ghostcat) cho thấy mở AJP ra Internet là một rủi ro nghiêm trọng.

Theo tài liệu Tomcat, cần đặc biệt kiểm soát `address`, `secret`, `secretRequired` và `allowedRequestAttributesPattern`. **AJP chạy dạng rõ (cleartext)**; secret có thể bị quan sát trên đường truyền nếu mạng không được bảo vệ. Secret **không thay thế** VPN/IPsec/mạng tin cậy hay firewall.

## 9. Cấu hình AJP Connector an toàn trên Tomcat

Chỉ bật AJP khi có proxy AJP thật sự. Ví dụ Tomcat A trên `10.50.0.11`:

```xml
<Connector protocol="org.apache.coyote.ajp.AjpNioProtocol"
           address="10.50.0.11"
           port="8009"
           secretRequired="true"
           secret="REPLACE_WITH_STRONG_RANDOM_ASCII_SECRET"
           packetSize="8192"
           maxThreads="200" />
```

Tomcat B dùng `address="10.50.0.12"` và secret phù hợp với balancer, theo chính sách phân phối/rotation. **Chuỗi `REPLACE_WITH_STRONG_RANDOM_ASCII_SECRET` là placeholder, không được dùng thật.** Chỉ nạp giá trị mạnh từ hệ thống quản lý secret/triển khai có kiểm soát; lưu ý secret AJP yêu cầu ký tự ASCII phù hợp theo Tomcat.

| Thuộc tính | Ý nghĩa | Lưu ý |
|---|---|---|
| `protocol` | Chọn AJP NIO/NIO2 implementation | Không dùng APR connector class đã bị loại bỏ |
| `address` | IP/interface bind cho AJP | Bind private IP/loopback cụ thể; không dùng `0.0.0.0` vô cớ |
| `port` | Cổng AJP, thường 8009 | Chỉ proxy được phép truy cập |
| `secretRequired` | Yêu cầu có secret hợp lệ trong cấu hình để Connector khởi động | **Mặc định true** trên Tomcat hiện đại |
| `secret` | Shared secret mà proxy phải gửi cho Tomcat | Phải khớp, không mã hóa dữ liệu AJP |
| `allowedRequestAttributesPattern` | Regex cho các request attributes bổ sung được tin | Không đặt `.*`; chỉ mở đúng danh sách cần thiết |
| `packetSize` | Kích thước packet tối đa, thường 8192 bytes | Nếu thay, cần đồng bộ cấu hình proxy/mod_jk phù hợp |
| `maxThreads` | Giới hạn luồng xử lý AJP requests đồng thời | Phối hợp DB pool, executor và tải thực |

### 9.1. Ý nghĩa chính xác của secretRequired

Với `secretRequired="true"`, Tomcat **không khởi động** AJP Connector nếu `secret` không được cấu hình với giá trị khác rỗng. Một khi đã cấu hình secret, proxy **phải gửi secret trùng khớp**; nếu không request sẽ bị từ chối dù bạn thay đổi `secretRequired`.

**Không nên đặt `secretRequired="false"` để làm cho AJP hoạt động** khi gặp lỗi cấu hình proxy. Nếu cần dùng AJP, hãy hỗ trợ truyền secret ở proxy, giới hạn IP/network rồi xác minh kết nối đúng cách.

Với bản Tomcat được cấu hình an toàn mặc định, AJP thường bind vào loopback. Nếu proxy ở máy khác và bạn cần bind private interface, phải chủ động thiết lập `address` và firewall. Không suy ra từ việc port không public rằng mọi request attributes đã an toàn.

### 9.2. allowedRequestAttributesPattern

AJP có các request attributes được định nghĩa sẵn, trong đó có thông tin SSL/client certificate. **Additional/unknown request attributes** phải được Tomcat kiểm soát. Không chấp nhận một regex quá rộng chỉ để vượt lỗi `403`.

Nếu một thư viện/ứng dụng có yêu cầu thật sự được proxy gửi một thuộc tính bổ sung, hãy kiểm tra tên thuộc tính được spec/Tomcat chấp nhận và cấu hình regex **neo đầu/cuối** cho danh sách cần thiết. Đọc log để biết thuộc tính nào bị từ chối; không copy thuộc tính untrusted từ HTTP header vào AJP attribute có ý nghĩa bảo mật.

Nếu không có use case bổ sung, **không cần khai báo `allowedRequestAttributesPattern`**, để Tomcat áp dụng cơ chế mặc định nghiêm ngặt.

## 10. Tích hợp AJP với Apache httpd mod_proxy_ajp

Apache HTTP Server 2.4 hỗ trợ `mod_proxy_ajp` để reverse proxy sang Tomcat dùng `ajp://`. Tham số proxy worker `secret` được `mod_proxy_ajp` hỗ trợ từ **Apache httpd 2.4.42**. Nếu hạ tầng đang chạy httpd cũ hơn, cần nâng version phù hợp thay vì tắt xác minh secret trên Tomcat.

### 10.1. Một backend AJP

```apache
# Mẫu fragment VirtualHost/Location nội bộ, không phải config hoàn chỉnh.
ProxyRequests Off
ProxyPass "/catalog/" "ajp://10.50.0.11:8009/catalog/" secret=REPLACE_WITH_STRONG_RANDOM_ASCII_SECRET
```

Điều kiện: mod_proxy và mod_proxy_ajp đã load; host/port reachable từ httpd; secret trong `ProxyPass` khớp AJP Connector. Nếu public URL path khác backend path, có thể cần xử lý redirect/URL rewriting; tốt nhất giữ cùng Context path để tránh phức tạp.

### 10.2. AJP balancer hai node

```apache
<Proxy "balancer://catalog-ajp">
    BalancerMember "ajp://10.50.0.11:8009" route=nodeA secret=REPLACE_WITH_STRONG_RANDOM_ASCII_SECRET
    BalancerMember "ajp://10.50.0.12:8009" route=nodeB secret=REPLACE_WITH_STRONG_RANDOM_ASCII_SECRET
    ProxySet lbmethod=byrequests stickysession=JSESSIONID
</Proxy>

ProxyPass "/catalog/" "balancer://catalog-ajp/catalog/" connectiontimeout=3 timeout=30
```

Các worker AJP cần có secret phù hợp với từng Tomcat backend. `route=nodeA/nodeB` phải trùng `jvmRoute` ở Tomcat A/B nếu dựa vào cookie route. Đoạn trên **không chứa TLS VirtualHost, certificate, IP ACL và health check**; phải bổ sung các lớp này khi triển khai.

Theo tài liệu `mod_proxy_ajp`, `ProxyPassReverse` thường không cần khi path public và backend giống nhau vì AJP chuyển thông tin host gốc phù hợp. Nếu proxy đổi `/apps/catalog` thành `/catalog` hoặc ứng dụng sinh redirect absolute, phải kiểm tra và rewrite cụ thể.

### 10.3. mod_jk có điểm khác gì?

`mod_jk` dùng `workers.properties` để định nghĩa AJP worker, route và LB. Trong mô hình này, `jvmRoute` của Engine thường khớp **tên worker** mà mod_jk dùng, và có `sticky_session` trong balancer worker. Cách triển khai, timeout và health/status khác `mod_proxy_ajp`.

Không copy nguyên cú pháp `BalancerMember` của `mod_proxy_ajp` vào `workers.properties`. Nếu đang có mod_jk legacy, hãy xác minh bản Tomcat Connectors JK được hỗ trợ, bảo vệ AJP secret/mạng, đánh giá chi phí duy trì và cân nhắc chuyển sang HTTP proxy khi phù hợp.

### 10.4. packetSize và giới hạn kết nối

Mặc định Tomcat AJP `packetSize` thường là **8192** bytes; giá trị tối đa theo tài liệu Tomcat là 65536. Trường hợp chain certificate/client metadata lớn có thể dẫn tới packet quá kích thước mặc định.

Khi đổi `packetSize`, cấu hình tương ứng của client proxy phải cùng mức: đối với `mod_jk` dùng `max_packet_size`; đối với các client AJP khác phải xem giới hạn/implementation thực tế của chúng. Đừng tăng lên tối đa để che lỗi payload không hợp lệ; kiểm tra request metadata, header size và memory impact.

## 11. So sánh HTTP và AJP ở các tình huống quan trọng

| Tình huống | HTTP/HTTPS backend | AJP backend |
|---|---|---|
| Đọc request bằng curl trực tiếp | Có thể dùng curl HTTP(S) | Không; cần fronting proxy/tool AJP |
| End-to-end encryption proxy → Tomcat | Có thể dùng HTTPS và mTLS | Bản thân AJP **không có TLS** |
| WebSocket/HTTP Upgrade | Nhiều proxy hỗ trợ HTTP Upgrade phù hợp | Không dùng AJP như kênh WebSocket |
| HTTP/2 công khai | Có thể terminate ở proxy, forward HTTP/1.1 | Cũng có thể terminate ở proxy, forward AJP |
| Truyền remote address/SSL metadata | Forwarded headers có trust policy | AJP fields/attributes, cần kiểm soát AJP trust |
| Session affinity | Cookie/hash/route proxy | Route qua `jvmRoute` cũng được hỗ trợ |
| Kiểm tra bằng công cụ observability | HTTP metrics/curl rất phổ biến | Cần quan sát proxy và AJP Connector |
| Khởi tạo và firewall | Mạng nội bộ, xác minh header/tín nhiệm | IP allowlist, AJP secret, giới hạn request attributes |
| Hỗ trợ proxy | Apache, Nginx, Envoy, cloud LB... | Chủ yếu Apache mod_proxy_ajp/mod_jk và một số connector khác |

Đôi khi AJP được quảng bá là “binary nên luôn nhanh”. Cả HTTP và AJP đều có overhead, connection reuse, buffering và policy riêng. Trước khi chọn vì hiệu năng, phải đo trong cùng mạng/phần cứng/payload/TLS placement, số request và session behavior tương đương.

## 12. RemoteIpValve, HTTPS offload và URL công khai

Nếu client kết nối HTTPS tới LB nhưng LB gửi HTTP vào Tomcat, giá trị request trong servlet có thể là:

```text
request.getScheme()      -> "http"
request.isSecure()       -> false
request.getServerPort()  -> 8080
request.getRemoteAddr()  -> IP của proxy
```

Nếu ứng dụng sinh redirect tuyệt đối, OAuth callback hoặc cookie dựa trên scheme, việc không biết request gốc dùng HTTPS có thể gây lỗi `http://` redirect, mixed-content hoặc cookie thiếu `Secure`.

### 12.1. RemoteIpValve với danh sách proxy tin cậy

Trong Engine/Host/Context phù hợp của Tomcat:

```xml
<Valve className="org.apache.catalina.valves.RemoteIpValve"
       internalProxies="10.50.0.5/32"
       remoteIpHeader="x-forwarded-for"
       protocolHeader="x-forwarded-proto"
       protocolHeaderHttpsValue="https"
       httpsServerPort="443"
       httpServerPort="80" />
```

`internalProxies` phải trỏ tới **địa chỉ thực tế của LB tin cậy**, không phải “mọi private IP” nếu môi trường có các client nội bộ không tin cậy. Trong các phiên bản Tomcat mới, có thể khai báo CIDR; với phiên bản cũ cần xem cú pháp tương thích của `RemoteIpValve`.

Điều kiện bắt buộc: **edge proxy xóa/ghi đè forwarded headers client tự gửi**; chỉ tin các header khi `RemoteIpValve` nhận request từ một proxy đã xác thực ở lớp mạng. Mặc định Tomcat có danh sách `internalProxies` rộng hơn; nếu hạ tầng không tin mọi mạng riêng thì phải ghi đè giới hạn này.

`RemoteIpValve` có thể đặt request attributes phục vụ `AccessLogValve`. Để access log dùng IP/scheme đã được xử lý, cần cấu hình `AccessLogValve` phù hợp như `requestAttributesEnabled="true"` và xác minh output. Không dựa vào `X-Forwarded-For` thô mà không có trust chain.

### 12.2. proxyName, proxyPort, scheme và secure

Một lựa chọn khác khi **toàn bộ request tới Connector** đều đi qua một proxy HTTPS cố định là đặt trong Connector:

```xml
<Connector port="8080"
           address="10.50.0.11"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           proxyName="app.example.test"
           proxyPort="443"
           scheme="https"
           secure="true" />
```

Điều này là **cấu hình metadata request**, không mã hóa đoạn proxy → Tomcat. Nó không phù hợp nếu cùng Connector còn phục vụ client trực tiếp HTTP hoặc nhiều public host/scheme khác nhau; khi đó `RemoteIpValve` với trust policy phù hợp thường linh hoạt hơn.

Không cấu hình xung đột cả hai cách mà không thử nghiệm. Kiểm tra servlet `getScheme()`, `getServerName()`, `getServerPort()`, `isSecure()` và redirect URL thực tế qua proxy.

## 13. URL path, Location header, cookie và session tracking

Để giữ cho request/response nhất quán, ưu tiên mapping public path giống Context path trên Tomcat:

```text
Browser:  https://app.example.test/catalog/items
Apache:   ProxyPass /catalog/ -> http://10.50.0.11:8080/catalog/
Tomcat:   Context path = /catalog
```

Khi proxy đưa `/shop` tới Tomcat `/catalog`, một số khó khăn nảy sinh:

- `Location: /catalog/login` có thể không khớp path công khai `/shop/login`.
- Cookie `JSESSIONID; Path=/catalog` không được browser gửi cho `/shop`.
- Ứng dụng có thể render link, form action, asset URL chứa Context path sai.
- Authentication callback/OAuth redirect URI có thể không khớp chính xác.
- WebSocket URL `ws://`/`wss://` có thể bị scheme/path rewrite sai.

`ProxyPassReverse` có thể sửa các response header redirect phù hợp; `ProxyPassReverseCookiePath` và `ProxyPassReverseCookieDomain` hỗ trợ cookie rewriting cho tình huống Apache httpd có mapping khác. Nhưng rewrite phức tạp dễ sai, nhất là URL bên trong HTML/JSON; ưu tiên deploy ở Context path đúng nhu cầu public.

Không cho client lấy ID session qua URL rewriting `;jsessionid` nếu chính sách ứng dụng cho phép tránh. Cookie `Secure` và `SameSite` phải được kiểm thử từ **public HTTPS host**, không chỉ qua `localhost:8080`.

## 14. Timeout, keep-alive và retry khi có proxy

Cần phân biệt nhiều giới hạn:

| Lớp | Ví dụ tham số | Tác dụng |
|---|---|---|
| Client → proxy | Client idle/header/body timeout | Chặn client chậm/không hoàn tất request |
| Proxy → backend | Connect timeout | Giới hạn thời gian tạo TCP connection tới Tomcat |
| Proxy → backend | Read/request timeout | Chờ backend gửi response hoặc dữ liệu tiếp theo |
| Tomcat Connector | `connectionTimeout` | Chờ dữ liệu request ở một số giai đoạn |
| Tomcat Connector | `maxConnections`, `acceptCount` | Giới hạn kết nối/queue |
| Tomcat worker/Executor | `maxThreads`, pool queue | Giới hạn xử lý đồng thời |
| Ứng dụng | DB timeout, HTTP client timeout, async timeout | Giới hạn thời gian chờ downstream |

Không đặt proxy read timeout thấp hơn thời gian hợp lệ của request nghiệp vụ dài mà không có phương án khác như async/polling/streaming. Ngược lại, timeout vô hạn có thể giữ connection và worker tới khi cạn tài nguyên.

### 14.1. Retry có thể tạo side effect trùng

Nếu proxy retry request GET an toàn, rủi ro nghiệp vụ thường thấp hơn. Nhưng retry POST tạo đơn hàng hoặc thanh toán có thể thực hiện operation **hai lần** nếu Tomcat đã xử lý request rồi đường trả response bị đứt.

- Chỉ retry method/request theo semantics cho phép.
- Không tự động retry request non-idempotent nếu không có hợp đồng idempotency key và cơ chế deduplication phía server.
- Giới hạn số retry/budget, có timeout chung và tránh nhân tải khi một node/DB đang lỗi.
- Quan sát cả retry count lẫn kết quả nghiệp vụ, không chỉ status code.

### 14.2. WebSocket, SSE và request lâu

WebSocket dùng cơ chế HTTP Upgrade (hoặc dạng phù hợp khi client/proxy hỗ trợ), và kết nối có thể tồn tại lâu. HTTP reverse proxy thường dễ quản lý đường Upgrade hơn so với AJP. SSE/long polling cần timeout và buffering phù hợp; một reverse proxy có thể đệm response khiến sự kiện tới muộn dù servlet đã flush.

Với connection lâu, draining cần chờ hoặc có deadline/close policy rõ ràng. Không coi `Connection: keep-alive` là đồng nghĩa session affinity; connection được tái sử dụng không bảo đảm mọi request của một user luôn tới một Tomcat nếu proxy có nhiều upstream.

## 15. Health, failover và hành vi session khi node chết

Xem một ví dụ:

1. Browser nhận `JSESSIONID=abc.nodeA` từ Tomcat A.
2. Proxy ưu tiên Tomcat A qua `jvmRoute=nodeA`.
3. Tomcat A crash; proxy đánh dấu unhealthy.
4. Proxy chuyển request mới tới Tomcat B.
5. Tomcat B không tìm thấy `abc` trong session RAM của mình nếu không có replication/store; ứng dụng có thể coi user chưa đăng nhập.

Vì vậy **LB vẫn hoạt động nhưng trải nghiệm người dùng mất session** không có nghĩa load balancing sai. Cần quyết định rõ yêu cầu của hệ thống:

- Nếu được phép login lại sau node crash: sticky + session RAM có thể đủ.
- Nếu phải giữ login/cart sau failover: dùng session replication hoặc session store phù hợp, test serialization/consistency.
- Nếu API stateless: token/security context và state ngoài tiến trình có thể loại bỏ phụ thuộc vào affinity.

Khi replicate session với Tomcat cluster, phải kiểm tra `<distributable/>`, `Serializable` attributes, phiên bản class tương thích, cluster membership, session ID route sau failover và rủi ro split-brain. Tomcat có `JvmRouteBinderValve` trong một số cấu hình cluster để cập nhật suffix route sau failover; không nên thêm tùy tiện nếu chưa có replication/failover design.

## 16. Bảo mật mạng và phân tách quyền

### 16.1. HTTP backend

- Chỉ cho LB/proxy tới cổng 8080, dùng host firewall, security group hoặc Kubernetes NetworkPolicy.
- Nếu đoạn proxy → Tomcat chạy qua mạng không tin cậy, dùng HTTPS/mTLS hoặc tunnel được bảo vệ thay vì HTTP rõ.
- Không tin `X-Forwarded-*` ngoài whitelist proxy; chuẩn hóa host/path/header theo security policy.
- Chặn đường `/manager`, `/host-manager`, JMX và health diagnostic nhạy cảm tại LB; không xem obscurity là security.
- Giới hạn kích thước header/body, số kết nối, thời gian chờ và rate ở cả proxy và Tomcat.

### 16.2. AJP backend

- Chỉ bind AJP trên private IP/loopback cụ thể; không mở `8009` công khai.
- Giữ `secretRequired=true`, dùng secret mạnh, phân phối bảo mật và có kế hoạch rotate.
- Không cho phép arbitrary request attributes; tránh `allowedRequestAttributesPattern=".*"`.
- Nhớ AJP **cleartext**, secret có thể bị sniff nếu attacker quan sát network; bảo vệ đường truyền bằng topology/VPN/IPsec nếu cần.
- Cập nhật Tomcat và front connector theo bản vá; không giữ Connector AJP nếu đã chuyển toàn bộ sang HTTP.
- Không cho người vận hành không tin cậy sửa cấu hình proxy để chèn AJP attributes hoặc truy cập backend tùy ý.

### 16.3. Tránh rủi ro request smuggling/normalization

Reverse proxy và Tomcat phải thống nhất cách hiểu request target, Content-Length/Transfer-Encoding, header normalization và URI decoding. Nếu một hop kiểm tra một URL nhưng hop sau hiểu URL khác, điều kiện auth/path restriction có thể bị vượt qua.

Không nới lỏng `allowBackslash`, encoded slash, header parsing hoặc các tùy chọn non-standard chỉ để “hết lỗi 404” mà chưa kiểm tra toàn bộ chuỗi proxy → Tomcat. Nâng version và kiểm thử request parsing theo tài liệu bảo mật của từng tầng.

## 17. Quan sát và đo hiệu năng

Một hệ thống cân bằng tải cần đo cả **proxy và từng Tomcat**, không chỉ tổng request tới domain công khai:

| Nhóm chỉ số | Tại proxy | Tại Tomcat |
|---|---|---|
| Traffic | RPS, bytes, active connections | Request count, response time, access log |
| Errors | 499/502/503/504, backend connect errors, retry | 4xx/5xx ứng dụng, exception, Context status |
| Latency | Upstream connect/header/response time, p95/p99 | Servlet/DB timings, worker utilization |
| Capacity | Backend healthy/unhealthy, worker queue, pools | `maxThreads` busy, maxConnections, accept queue, GC/heap |
| Sessions | Sticky route mismatch, route changes | Active sessions, created/expired sessions |
| AJP riêng | AJP connection errors, secret mismatch, packet errors | AJP Connector logs/JMX, rejected request attrs |
| Security | Forwarded-header anomalies, rejected hosts/IP | RemoteIpValve result, authenticated principal |

Không log nguyên `JSESSIONID` hoặc AJP secret. Nếu cần debug sticky, log **route đã rút gọn** (nodeA/nodeB) hoặc biến môi trường của proxy như `BALANCER_SESSION_ROUTE`/`BALANCER_WORKER_ROUTE`, tránh log toàn bộ cookie. Khi log URL, cần hạn chế session ID dạng `;jsessionid` nếu ứng dụng còn cho phép.

### 17.1. Load test công bằng HTTP vs AJP

Để so sánh:

1. Dùng cùng app WAR, JDK/Tomcat, DB, dữ liệu test và cấu hình hai node.
2. Giữ nguyên vị trí TLS termination, cipher, cert, cookie, sticky session và health policy.
3. Dùng cùng request mix: GET, POST, upload, payload nhỏ/lớn và HTTP keep-alive.
4. Chạy baseline HTTP proxy; ghi throughput, p95/p99, CPU, bytes, memory và error count.
5. Đổi **duy nhất** đoạn backend sang AJP (và thông số cần thiết để hai mô hình tương đương).
6. Đo lại khi một node chết, khi rolling drain và khi burst traffic.
7. So sánh hiệu năng **cùng chi phí bảo mật/vận hành**, không chỉ benchmark một request đơn giản.

Nếu sự khác biệt không đáng kể hoặc không ổn định, HTTP thường là lựa chọn dễ vận hành hơn.

## 18. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân nghi ngờ | Hướng kiểm tra |
|---|---|---|
| 502 Bad Gateway | Proxy không kết nối được Tomcat, backend reset, sai protocol/port | Kiểm tra IP bind/firewall, Connector, proxy error log |
| 503 Service Unavailable | Không còn backend healthy hoặc pool bị disable | Kiểm tra readiness/health, backend membership, capacity |
| 504 Gateway Timeout | Backend phản hồi quá chậm, DB pool/GC/timeout không khớp | Ghép upstream time với Tomcat/DB metrics |
| Lúc đăng nhập được lúc không | Cookie không quay lại hoặc sticky route không khớp | Kiểm tra `JSESSIONID` suffix, `jvmRoute`, proxy route |
| Failover làm logout | Session chỉ ở RAM tại node cũ | Thiết kế replication/store hoặc chấp nhận re-login |
| Redirect HTTP thay vì HTTPS | Tomcat không biết public scheme, forwarded headers sai | Kiểm tra RemoteIpValve, `X-Forwarded-Proto`, proxy config |
| Redirect tới backend:8080 | `Host`/proxyName/proxyPort hoặc URL rewrite sai | Test Location, proxy host preservation |
| Cookie không được browser gửi | `Path`/`Domain`/`Secure`/`SameSite` không phù hợp | Dùng browser DevTools từ public host |
| AJP Connector không start | `secretRequired=true` nhưng thiếu `secret`, port bind lỗi | Đọc Tomcat startup log, Connector attrs |
| AJP request bị từ chối | Secret không khớp, request attribute không được cho phép | Xem proxy & AJP connector log, giới hạn đúng attribute |
| AJP packet size error | Payload metadata/SSL chain quá kích thước hỗ trợ | Đồng bộ packetSize với connector phía proxy |
| WebSocket không upgrade | Proxy/backend không hỗ trợ hoặc chưa forward Upgrade | Dùng HTTP proxy, kiểm tra 101 handshake/timeout |
| Một node quá tải dù có LB | Sticky hot spots, DB/GC, weights không đúng | Kiểm tra route distribution và request timing |
| Error 404 chỉ trên một node | WAR version/Context path không đồng nhất | Xác minh artifact hash, Context name và readiness |

### 18.1. Quy trình điều tra từng hop

1. Từ client, ghi thời điểm, public URL, HTTP status và correlation/request ID (không gửi cookie đầy đủ).
2. Kiểm tra certificate, DNS, LB listener và proxy access/error log.
3. Xác định backend nào được chọn, có retry hay route mismatch không.
4. Kiểm tra backend đang khỏe, đúng IP/port/protocol và thời gian connect/read.
5. Với HTTP, thử `curl` từ chính proxy tới **health endpoint nội bộ** nếu policy cho phép; với AJP, kiểm tra qua fronting connector, không dùng curl HTTP vào cổng AJP.
6. Đọc Tomcat Connector/Catalina/Host/Context logs theo timestamp.
7. So sánh request Host, scheme, path, forwarded headers đã được trust và cookie attributes.
8. Với session, xác minh route và node sở hữu state; với cluster, kiểm tra replication lag/failover.
9. Xác định thay đổi gần nhất của proxy, Tomcat, WAR, DB, TLS hoặc network policy.
10. Khôi phục bằng cách đưa node về trạng thái an toàn/drain/rollback; theo dõi lại RPS, p95, lỗi và session.

## 19. Bài thực hành: triển khai và thử failover

**Chuẩn bị:** hai Tomcat lab độc lập và một Apache httpd lab. Mỗi Tomcat triển khai cùng phiên bản `catalog.war` với `/catalog/health/ready` và endpoint hiển thị node ID chỉ trong môi trường test. Dùng IP/private network, không có dữ liệu thật.

1. Cấu hình Tomcat A/B HTTP Connector trên private IP, `jvmRoute=nodeA`/`nodeB`.
2. Dùng `mod_proxy_balancer` cấu hình HTTP load balancing và `stickysession=JSESSIONID`.
3. Gửi nhiều request không có cookie: quan sát phân phối backend ở proxy log.
4. Tạo session và giữ cookie jar; xác nhận các request tiếp tục tới cùng route.
5. Mô phỏng Tomcat A unhealthy bằng cách drain/stop node lab theo kế hoạch.
6. Gửi request với cookie nodeA và quan sát proxy failover sang nodeB; ghi rõ session có được khôi phục hay không.
7. Bật cơ chế session replication hoặc shared state trong lab nếu muốn kiểm thử failover có giữ đăng nhập.
8. Cấu hình `RemoteIpValve` với allowlist chỉ gồm proxy; xác minh scheme/IP chính xác, test header giả mạo từ client không được tin.
9. Nếu cần AJP, tạo Connector an toàn với private address + secret, cấu hình `mod_proxy_ajp` phù hợp, thử kết nối qua proxy.
10. Cố tình cấu hình sai secret trong **lab**, xác minh request bị từ chối, rồi khôi phục.
11. Đo HTTP vs AJP với tải và chính sách tương đương, quan sát p95, CPU, error count.
12. Ghi lại runbook drain/restart/rollback và loại bỏ AJP Connector nếu không còn nhu cầu.

Các lệnh kiểm tra HTTP ở phía proxy có thể dùng:

```bash
# URL công khai qua TLS đã được tin cậy.
curl -i https://app.example.test/catalog/health/ready

# Từ host proxy, chỉ khi được phép truy cập backend HTTP riêng.
curl -i http://10.50.0.11:8080/catalog/health/ready
curl -i http://10.50.0.12:8080/catalog/health/ready

# Kiểm tra header redirect và cookie từ public host.
curl -I https://app.example.test/catalog/
```

**Không dùng `curl -k` để kết luận TLS production an toàn**, không log đầy đủ cookie/session ID và không dùng lệnh test failover trên hệ thống production chưa được phê duyệt.

## 20. Checklist triển khai production

- [ ] Đã xác định rõ nơi terminate TLS: client → proxy và proxy → Tomcat có mã hóa hay không.
- [ ] Ưu tiên HTTP/HTTPS backend khi không có yêu cầu tích hợp AJP cụ thể.
- [ ] Chỉ bind HTTP/AJP Connector vào private interface; firewall chỉ cho LB/proxy đã tin cậy.
- [ ] Nếu dùng AJP, `secretRequired=true`, có `secret` mạnh, không lộ cổng 8009 và không mở arbitrary AJP attributes.
- [ ] Phiên bản Apache httpd hỗ trợ AJP secret (`mod_proxy_ajp` từ 2.4.42) hoặc đã chọn một connector tương thích.
- [ ] `jvmRoute` đúng worker `route`, khác nhau giữa các Tomcat; test cookie stickiness thực tế.
- [ ] Xác định rõ session RAM, replication hay external store; không coi sticky là HA state.
- [ ] Health/readiness endpoint không tạo session ngoài ý muốn và không tiết lộ dữ liệu nhạy cảm.
- [ ] Có cơ chế drain khi rolling deploy, xử lý in-flight requests/WebSocket/long polling.
- [ ] Timeout, connection reuse, maxThreads/maxConnections và DB pool được kiểm thử cùng nhau.
- [ ] Chỉ retry các operation an toàn hoặc idempotent theo hợp đồng nghiệp vụ.
- [ ] Proxy xóa/ghi đè forwarded headers untrusted; Tomcat chỉ trust đúng proxy qua RemoteIpValve.
- [ ] Redirect `Location`, Context path, `JSESSIONID Path/Domain/Secure/SameSite` đúng public host.
- [ ] Không để lộ `/manager`, `/host-manager` hoặc JMX qua LB công khai.
- [ ] Log/metric ghi backend, route, latency và lỗi mà không tiết lộ nguyên cookie/secret.
- [ ] Đã test node down, DB lỗi, network partition, cert rotation và rollback.
- [ ] Không nới URI/header parser khác nhau giữa proxy và Tomcat mà chưa đánh giá security.
- [ ] Có runbook xác định route, node owner, health status và quyết định failover.

## 21. Những điểm cần nhớ

- Reverse proxy cân bằng HTTP(S) tới nhiều Tomcat là lựa chọn phổ biến và dễ quan sát; AJP chỉ bật khi có nhu cầu tích hợp cụ thể.
- AJP là giao thức nhị phân **cleartext**, không phải TLS. Bảo vệ bằng private network/firewall và secret; secret không mã hóa traffic.
- `jvmRoute` nối route vào `JSESSIONID`, giúp `mod_proxy_balancer`/`mod_jk` thực hiện sticky routing; nó **không sao chép session**.
- `secretRequired=true` yêu cầu cấu hình secret không rỗng để AJP Connector start; proxy phải gửi secret đúng.
- HTTP proxy cần kiểm soát `X-Forwarded-*` và `RemoteIpValve`, giữ đúng scheme/host/port/path/cookie trên public URL.
- Health checks, drain, retry policy và state strategy quyết định hệ thống có phục vụ tốt khi node lỗi hoặc release hay không.
- WebSocket/HTTP Upgrade thường hợp với HTTP proxy; không chuyển AJP thành kênh WebSocket.
- So sánh hiệu năng HTTP/AJP phải bao gồm p95/p99, CPU, session, failure mode và chi phí vận hành chứ không chỉ throughput.

## Tài liệu tham khảo

- [Apache Tomcat 11 — The AJP Connector](https://tomcat.apache.org/tomcat-11.0-doc/config/ajp.html)
- [Apache Tomcat 10.1 — The AJP Connector](https://tomcat.apache.org/tomcat-10.1-doc/config/ajp.html)
- [Apache Tomcat 11 — The Engine Container (jvmRoute)](https://tomcat.apache.org/tomcat-11.0-doc/config/engine.html)
- [Apache Tomcat 11 — The Valve Component (RemoteIpValve)](https://tomcat.apache.org/tomcat-11.0-doc/config/valve.html)
- [Apache Tomcat 11 — Clustering/Session Replication How-To](https://tomcat.apache.org/tomcat-11.0-doc/cluster-howto.html)
- [Apache Tomcat 11 — Security Considerations](https://tomcat.apache.org/tomcat-11.0-doc/security-howto.html)
- [Apache HTTP Server 2.4 — mod_proxy_balancer](https://httpd.apache.org/docs/2.4/mod/mod_proxy_balancer.html)
- [Apache HTTP Server 2.4 — mod_proxy_ajp](https://httpd.apache.org/docs/2.4/mod/mod_proxy_ajp.html)
- [Apache HTTP Server 2.4 — mod_proxy](https://httpd.apache.org/docs/2.4/mod/mod_proxy.html)

Khi hiểu rằng **cân bằng tải, TLS, session affinity, session replication và AJP là những quyết định độc lập nhưng liên quan**, bạn có thể chọn tuyến kết nối hợp lý, tránh mất phiên hoặc mở cổng AJP nguy hiểm, và vận hành nhiều Tomcat có kiểm soát trong production.
