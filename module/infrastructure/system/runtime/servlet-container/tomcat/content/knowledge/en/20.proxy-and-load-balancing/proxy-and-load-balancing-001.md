# Kiến trúc reverse proxy trước Tomcat

Trong một hệ thống Java web vận hành thực tế, **Apache Tomcat** thường không nhận kết nối HTTPS từ Internet trực tiếp. Thay vào đó, client truy cập một **reverse proxy** (Nginx, Apache httpd, HAProxy, load balancer hoặc ingress), rồi proxy chuyển request đến một hay nhiều Tomcat instance chạy ứng dụng Servlet/WAR.

Reverse proxy không chỉ đơn thuần "chuyển tiếp URL". Nó có thể đảm nhận **TLS termination, định tuyến theo hostname và đường dẫn, cân bằng tải, giới hạn kết nối, xử lý timeout, kiểm soát truy cập, chuyển tiếp thông tin client và bảo vệ backend**. Ngược lại, Tomcat chịu trách nhiệm Servlet container, request processing, session, xác thực/phân quyền ứng dụng, classloader, tài nguyên và lifecycle.

Bài học thuộc chương **Proxy và cân bằng tải** của module **RUNTIME_SERVLET_CONTAINER_TOMCAT**. Mục tiêu là hiểu đúng từng chặng của kết nối, biết cấu hình một proxy đứng trước Tomcat, kiểm soát ranh giới tin cậy của forwarded headers, nhận diện tác động lên URL/session và chẩn đoán sự cố khi triển khai production.

## 1. Reverse proxy là gì?

**Reverse proxy** là thành phần nhận request thay mặt một hay nhiều máy chủ ứng dụng phía sau. Client thường chỉ thấy tên miền và cổng public của proxy, không cần biết Tomcat nằm ở máy nào hoặc có bao nhiêu instance.

~~~mermaid
flowchart LR
    U["Browser / API client"]
    P["Reverse proxy / LB<br/>HTTPS 443"]
    T1["Tomcat A<br/>HTTP 8080"]
    T2["Tomcat B<br/>HTTP 8080"]
    A1["Orders WAR<br/>/orders"]
    A2["Orders WAR<br/>/orders"]

    U -->|"HTTPS"| P
    P -->|"HTTP nội bộ"| T1
    P -->|"HTTP nội bộ"| T2
    T1 --> A1
    T2 --> A2
~~~

Phân biệt:

| Thành phần | Vai trò |
|---|---|
| Forward proxy | Đại diện client đi ra ngoài; thường do client hoặc mạng doanh nghiệp cấu hình |
| Reverse proxy | Đại diện server đứng sau; client kết nối tới frontend hostname |
| Load balancer | Phân phối traffic giữa nhiều backend; có thể được tích hợp trong reverse proxy |
| API gateway | Reverse proxy có thêm chức năng như policy, authentication, quota, API lifecycle |
| Tomcat | Servlet container chạy ứng dụng Java web, không mặc định là edge reverse proxy cho Internet |

Một reverse proxy có thể chỉ chuyển đến một Tomcat instance. Khi có nhiều backend, nó còn đóng vai trò phân phối tải và có thể thực hiện failover.

### 1.1. Vì sao đặt proxy trước Tomcat?

Các lợi ích thường gặp:

- Dùng một cổng HTTPS public cho nhiều ứng dụng/hostname.
- Quản lý chứng chỉ và chính sách TLS tại một nơi.
- Định tuyến request tới các Tomcat instance khác nhau.
- Cân bằng tải và ngắt traffic tới node không khỏe.
- Hỗ trợ rolling deployment và bảo trì từng node.
- Giới hạn kích thước request, connection rate hoặc request rate theo chính sách.
- Giữ Tomcat backend trong mạng riêng, giảm bề mặt tiếp xúc Internet.
- Ghi access log và correlation ID ở ranh giới frontend.

Tuy nhiên, proxy **không tự động** làm ứng dụng an toàn hoặc có tính sẵn sàng cao. Nếu chỉ có một proxy, proxy đó vẫn có thể trở thành single point of failure; nếu các Tomcat dùng session local nhưng LB không hiểu session, người dùng vẫn có thể mất trạng thái.

## 2. Luồng request qua nhiều chặng

Ví dụ người dùng gọi:

~~~text
https://shop.example.com/orders/api/items?status=open
~~~

Mô hình:

~~~text
Client
  |
  | TLS tới shop.example.com:443
  v
Reverse proxy (192.0.2.20:443)
  |
  | HTTP tới 10.0.1.21:8080
  v
Tomcat Connector
  |
  | Engine -> Host -> Context /orders
  v
OrderServlet / Filter -> service -> database
~~~

Trong mô hình TLS termination tại proxy:

1. Client phân giải **shop.example.com** qua DNS.
2. Client kiểm tra chứng chỉ TLS của proxy cho hostname đó.
3. Proxy nhận HTTP request sau khi giải mã TLS.
4. Proxy xác định upstream theo hostname, path hoặc rule.
5. Proxy mở hoặc tái sử dụng kết nối tới Tomcat backend.
6. Tomcat tiếp nhận request HTTP và định tuyến tới Context/Servlet.
7. Response đi ngược qua proxy để client nhận trong kết nối HTTPS.

### 2.1. Hai kết nối khác nhau

Cần phân biệt:

- **Client → proxy:** kết nối HTTPS public, có thể dùng HTTP/2 hoặc HTTP/3 tùy frontend.
- **Proxy → Tomcat:** một kết nối khác, thường là HTTP/1.1 trên mạng nội bộ; cũng có thể là HTTPS nếu cần mã hóa từ đầu đến cuối.

TLS được giải mã ở proxy **không tự động kéo dài** sang backend. Nếu backend chạy HTTP, dữ liệu ở chặng nội bộ không được TLS bảo vệ; cần đánh giá mức độ tin cậy của mạng nội bộ, yêu cầu compliance và nguy cơ truy cập ngang.

### 2.2. Response đi ngược và có thể được proxy điều chỉnh

Proxy có thể thay đổi header, buffer response, nén nội dung, chỉnh timeout hoặc xử lý lỗi từ upstream. Điều này có thể ảnh hưởng ứng dụng:

- URL redirect được Tomcat tạo có scheme/host sai.
- Session cookie thiếu Secure.
- WebSocket Upgrade không thành công.
- Server-Sent Events bị buffering.
- Upload lớn bị từ chối ở proxy trước khi đến Servlet.
- Proxy trả 502/504 nhưng Tomcat không hề ghi access log cho request.

Vì vậy, khi debug cần quan sát **cả proxy lẫn Tomcat**.

## 3. Các kiến trúc triển khai phổ biến

### 3.1. Proxy và Tomcat trên cùng máy

~~~text
Internet -> Nginx 443 -> 127.0.0.1:8080 Tomcat
~~~

Ưu điểm: đơn giản; backend có thể chỉ lắng nghe loopback và không mở cổng 8080 ra mạng.

Hạn chế: proxy và Tomcat chia sẻ CPU, RAM, filesystem và host failure domain. Không đạt high availability chỉ bằng cách thêm Nginx trên cùng máy.

### 3.2. Proxy và nhiều Tomcat trên máy khác nhau

~~~text
Internet
   |
   v
Load Balancer / Nginx 443
   |                  |
   v                  v
10.0.1.21:8080     10.0.1.22:8080
Tomcat A           Tomcat B
~~~

Cần thêm:

- Firewall hoặc security group chỉ cho proxy đến backend.
- Health/readiness checks.
- Chiến lược session khi client đổi node.
- Deploy artifact và cấu hình nhất quán giữa các node.
- Cơ chế drain, rollback và thu thập log.

### 3.3. Proxy TLS → Tomcat TLS

~~~text
Client --HTTPS--> Edge proxy --HTTPS--> Tomcat
~~~

Mô hình này phù hợp khi chặng backend cần TLS. Proxy phải **xác minh** chứng chỉ backend thay vì chỉ mã hóa mà không kiểm tra danh tính máy chủ.

Có thể sử dụng mTLS giữa proxy và Tomcat khi hạ tầng cần xác thực hai chiều, nhưng yêu cầu certificate lifecycle, truststore và ánh xạ danh tính riêng.

### 3.4. Chuỗi nhiều proxy/CDN

~~~text
Browser -> CDN/WAF -> Ingress -> Internal LB -> Tomcat
~~~

Khi có nhiều hop, thông tin client IP và HTTPS scheme cần một chính sách **trust chain** rõ. Không thể tin bừa header X-Forwarded-For mà bất kỳ client nào cũng có thể tự gửi.

## 4. Tách rõ trách nhiệm giữa proxy và Tomcat

| Chức năng | Thường ở proxy | Thường ở Tomcat/ứng dụng |
|---|---|---|
| Chứng chỉ HTTPS public | Có | Chỉ cần nếu TLS đến backend hoặc Tomcat trực tiếp nhận HTTPS |
| Chọn upstream theo hostname/path | Có | Tomcat vẫn chọn Host/Context của mình |
| Load balancing | Có | Tomcat quản lý session và vòng đời ứng dụng |
| Giới hạn body/rate ở edge | Có | Cần validation và giới hạn ứng dụng bổ sung |
| Client IP và forwarded scheme | Gửi metadata được kiểm soát | Chỉ chấp nhận metadata từ proxy tin cậy |
| Authentication | Có thể ở gateway | Ứng dụng vẫn phải thực thi authorization nghiệp vụ |
| Servlet mapping / Context | Không | Có |
| JNDI / datasource | Không | Có |
| Graceful shutdown | Drain traffic | Dừng nhận request, hoàn thành task và giải phóng resource |
| Access logs | Ghi góc nhìn edge | Ghi thời gian xử lý, lỗi và route nội bộ |

Không đặt trách nhiệm phân quyền dữ liệu hoàn toàn vào proxy. Proxy thường không biết user có được phép đọc đơn hàng của tenant khác hay không.

## 5. Cấu hình Tomcat backend cho một proxy

Với proxy trên cùng máy, Connector có thể bind vào loopback:

~~~xml
<Service name="Catalina">
    <Connector
        address="127.0.0.1"
        port="8080"
        protocol="org.apache.coyote.http11.Http11NioProtocol"
        connectionTimeout="20000" />
    <Engine name="Catalina" defaultHost="localhost">
        <Host name="localhost" appBase="webapps"
              unpackWARs="true" autoDeploy="false" />
    </Engine>
</Service>
~~~

Đây là đoạn minh họa cấu trúc, không phải server.xml đầy đủ cho mọi bản Tomcat.

Khi proxy nằm trên máy khác, Tomcat phải lắng nghe trên địa chỉ nội bộ mà proxy có thể kết nối, ví dụ **10.0.1.21:8080**. Hạn chế đường truy cập bằng firewall/security group và phân đoạn mạng.

**Không mở port 8080 cho Internet** chỉ vì proxy đang được cấu hình dùng port đó. Nếu backend lộ trực tiếp, attacker có thể vượt qua rule giới hạn rate, HTTP methods hoặc authentication ở proxy.

### 5.1. HTTP Connector và AJP Connector

Giữa proxy và Tomcat có thể dùng HTTP hoặc AJP:

- **HTTP/1.1:** tương thích rộng, dễ test bằng curl và quan sát.
- **AJP:** giao thức tích hợp chuyên biệt, thường gặp với Apache httpd/mod_jk hoặc mod_proxy_ajp.

Với AJP, cần cấu hình phù hợp với phiên bản Tomcat (bao gồm yêu cầu secret khi áp dụng), không mở cổng AJP cho mạng không tin cậy và giới hạn danh sách upstream được phép kết nối.

**Không cần AJP chỉ để đặt Nginx trước Tomcat.** Trong nhiều hệ thống hiện đại, HTTP upstream là lựa chọn đơn giản hơn.

### 5.2. Backend không tự biết URL public

Connector nhận request HTTP có thể nhìn thấy:

~~~text
scheme=http
serverPort=8080
remoteAddr=10.0.1.10   (proxy)
~~~

Trong khi client đang sử dụng:

~~~text
scheme=https
serverPort=443
remoteAddr=địa chỉ của client
~~~

Nếu Tomcat tạo redirect hoặc application dùng request.getScheme(), isSecure(), getServerName(), getServerPort(), getRemoteAddr(), những giá trị backend có thể không khớp URL public khi chưa cấu hình proxy metadata đúng.

## 6. Cấu hình Nginx reverse proxy tối thiểu

Giả sử:

- URL public: **https://shop.example.com/orders/**.
- Nginx và Tomcat cùng máy.
- Tomcat chạy tại **127.0.0.1:8080**.
- WAR **orders.war** triển khai Context **/orders**.

Ví dụ Nginx:

~~~nginx
server {
    listen 443 ssl;
    server_name shop.example.com;

    ssl_certificate     /etc/nginx/tls/shop-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/shop-private.key;

    location /orders/ {
        proxy_pass http://127.0.0.1:8080;

        proxy_http_version 1.1;
        proxy_set_header Host $host;

        # Public edge: ghi đè forwarded headers do client tự gửi.
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-Host $host;
        proxy_set_header X-Forwarded-Port $server_port;

        proxy_connect_timeout 5s;
        proxy_read_timeout 60s;
        proxy_send_timeout 60s;
    }
}
~~~

Đây là cấu hình học tập, chưa bao gồm toàn bộ TLS policy, port 80 redirect, HSTS, rate limits, client size, access log format hoặc chính sách mặc định cho hostname khác. Những phần đó phải được thiết kế theo hệ thống thực tế.

### 6.1. Vì sao proxy_pass không có dấu gạch chéo cuối?

Trong ví dụ:

~~~nginx
location /orders/ {
    proxy_pass http://127.0.0.1:8080;
}
~~~

Không cung cấp URI phía sau upstream, nên Nginx chuyển tiếp request URI theo quy tắc proxy_pass không có phần URI thay thế. Ví dụ path **/orders/api/items** được giữ để Tomcat định tuyến tới Context **/orders**.

Nếu viết:

~~~nginx
location /orders/ {
    proxy_pass http://127.0.0.1:8080/;
}
~~~

Nginx có thể thay phần prefix khớp với location bằng **/** theo quy tắc proxy_pass có URI, khiến backend nhận **/api/items** thay vì **/orders/api/items**. Kết quả thường là HTTP 404 nếu Tomcat chỉ có Context /orders.

Dấu gạch chéo cuối của proxy_pass **không phải chi tiết trang trí**; phải hiểu quy tắc rewrite đường dẫn.

### 6.2. Path /orders và /orders/ cần kiểm tra riêng

Location **/orders/** không nhất thiết xử lý giống **/orders**. Một số cấu hình proxy tự tạo redirect thêm dấu gạch chéo, và HTTP client có thể xử lý redirect khác nhau với request không phải GET.

Nên test cả:

~~~text
GET /orders
GET /orders/
GET /orders/api/items
POST /orders/api/items
~~~

Thiết kế rewrite/redirect phù hợp API contract, tránh chuyển POST thành GET ngoài ý muốn khi redirect.

### 6.3. Host header dùng để làm gì?

~~~nginx
proxy_set_header Host $host;
~~~

Host giúp Tomcat chọn virtual Host và ứng dụng tạo URL đúng tên miền public. Nếu ứng dụng dùng cổng public không mặc định, cần xác định cách chuyển port và tên qua forwarded headers phù hợp.

Không cho phép một Host header tùy ý dẫn đến việc ứng dụng tạo password-reset link, redirect hoặc absolute URL dùng domain do attacker cung cấp. Proxy nên kiểm soát các public hostnames mà nó phục vụ.

## 7. Forwarded headers: tính đúng và ranh giới tin cậy

Những header phổ biến:

| Header | Thông tin |
|---|---|
| X-Forwarded-For | Chuỗi địa chỉ client/proxy theo convention |
| X-Forwarded-Proto | Scheme bên ngoài, ví dụ https |
| X-Forwarded-Host | Hostname bên ngoài |
| X-Forwarded-Port | Cổng public |
| X-Real-IP | Địa chỉ client do proxy ghi |
| Forwarded | Header tiêu chuẩn RFC 7239 với cú pháp riêng, ví dụ for/proto/host |

Không phải mọi client hoặc Tomcat version đều sử dụng tự động tất cả header trên. Cần cấu hình đúng các thành phần tin cậy.

### 7.1. Vì sao không tin trực tiếp X-Forwarded-For?

Một client có thể tự gửi:

~~~http
X-Forwarded-For: 127.0.0.1
X-Forwarded-Proto: https
~~~

Nếu ứng dụng tin các giá trị đó mà không kiểm tra nguồn, attacker có thể giả IP nội bộ, đánh lừa logic rate limit/allowlist hoặc khiến ứng dụng nghĩ request là HTTPS.

**Đúng hướng** là chỉ tin các header do proxy được tin cậy thiết lập và bảo đảm client không truy cập trực tiếp backend.

### 7.2. Chính sách của public edge

Với một Nginx thực sự đứng ở biên Internet và không có proxy phía trước, có thể **ghi đè** X-Forwarded-For bằng địa chỉ mà Nginx thấy:

~~~nginx
proxy_set_header X-Forwarded-For $remote_addr;
proxy_set_header X-Forwarded-Proto $scheme;
proxy_set_header X-Forwarded-Host $host;
proxy_set_header X-Forwarded-Port $server_port;
~~~

Đây là ví dụ bảo thủ: không nối thêm một chuỗi X-Forwarded-For do client tự đưa vào.

Trong hệ thống nhiều hop như CDN → Nginx → Tomcat, biến **$remote_addr** có thể là IP của CDN. Nếu muốn giữ client IP thật, Nginx phải được cấu hình danh sách proxy/CDN tin cậy, xử lý header theo quy tắc riêng và loại bỏ dữ liệu client có thể giả mạo.

**Không sao chép máy móc proxy_add_x_forwarded_for** khi chưa quyết định ranh giới tin cậy và nguồn header ở từng hop. Việc nối chuỗi từ client Internet có thể lưu cả giá trị giả do attacker gửi.

## 8. RemoteIpValve trong Tomcat

Tomcat cung cấp **RemoteIpValve** để điều chỉnh những thuộc tính request dựa trên header proxy **khi request xuất phát từ proxy được tin cậy**.

Ví dụ Context/Host/Engine Valve (đặt đúng vị trí theo kiến trúc):

~~~xml
<Valve
    className="org.apache.catalina.valves.RemoteIpValve"
    remoteIpHeader="x-forwarded-for"
    protocolHeader="x-forwarded-proto"
    protocolHeaderHttpsValue="https"
    hostHeader="x-forwarded-host"
    portHeader="x-forwarded-port"
    internalProxies="10\.0\.1\.10" />
~~~

Giả sử proxy có IP nội bộ **10.0.1.10** và là hop trực tiếp tới Tomcat. Mẫu **internalProxies** được dùng để biểu diễn địa chỉ nguồn được Tomcat tin cậy theo quy tắc của Valve.

Các thông tin có thể được điều chỉnh trên request:

- **request.getRemoteAddr()**: phản ánh client IP phù hợp với policy forwarded chain.
- **request.getScheme()**: https khi proxy cho biết kết nối frontend là HTTPS và request được tin cậy.
- **request.isSecure()**: được đánh dấu tương ứng khi cấu hình hợp lệ.
- **request.getServerName() / getServerPort()**: có thể phản ánh public host/port từ các header đã được chấp nhận.

### 8.1. Quy tắc về internalProxies/trustedProxies

- Chỉ liệt kê đúng các địa chỉ/proxy tin cậy.
- Không dùng regex quá rộng vô tình tin cả mạng mà user không kiểm soát.
- Kiểm tra định dạng và escape của regex theo tài liệu Tomcat.
- Nếu Nginx và Tomcat cùng máy, cấu hình trust nên phản ánh loopback thay vì sao chép IP ví dụ.
- Nếu có thêm proxy hop, phải thiết kế chuỗi tin cậy và cách xử lý X-Forwarded-For ở từng lớp.
- Đảm bảo backend firewall/nghe ở mạng riêng để header giả không đến trực tiếp từ Internet.

Các thuộc tính và default chính xác của RemoteIpValve phụ thuộc phiên bản Tomcat. Hãy dùng tài liệu ứng với version của instance và thử request thực tế.

### 8.2. RemoteIpValve không mã hóa backend

RemoteIpValve chỉ giúp Tomcat hiểu metadata của request. Nó không tạo TLS giữa proxy và Tomcat và không biến một HTTP connection thành HTTPS thực sự.

Trong topology TLS termination, **isSecure=true** phản ánh HTTPS ở chặng frontend *theo lời proxy tin cậy*; kênh backend vẫn có thể dùng HTTP.

### 8.3. Tránh hai tầng cùng diễn giải header sai

Nếu ứng dụng/framework tự đọc X-Forwarded-* trong khi Tomcat đã có RemoteIpValve, có nguy cơ diễn giải trùng hoặc không thống nhất.

Nên xác định **một chiến lược chính** để chuẩn hóa request metadata. Sau đó test những API request.getRemoteAddr/getScheme/getServerName/getServerPort và URL redirect thực tế.

## 9. proxyName, proxyPort, scheme, secure trên Connector

Ngoài RemoteIpValve, Tomcat HTTP Connector có thể được cấu hình với các giá trị public cố định:

~~~xml
<Connector
    address="10.0.1.21"
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    proxyName="shop.example.com"
    proxyPort="443"
    scheme="https"
    secure="true" />
~~~

Cách này phù hợp hơn với một URL public cố định và topology đơn giản. Nó **không xác minh TLS frontend** và không tự xác thực forwarded headers.

| Cách | Khi có thể phù hợp | Hạn chế |
|---|---|---|
| Connector proxyName/proxyPort | Một hostname/cổng public cố định | Khó biểu diễn nhiều host, port và scheme khác nhau |
| RemoteIpValve | Proxy đưa metadata động cho request | Phải thiết kế trusted proxies và sanitize header |
| Xử lý tại framework | Framework có cơ chế forwarded headers riêng | Dễ trùng hoặc sai lệch nếu Tomcat cũng xử lý |
| Proxy chuyển Host + Tomcat Host | Virtual hosting HTTP | Không tự sửa scheme, secure hoặc client IP |

Không bật mọi giải pháp cùng lúc mà không hiểu thứ tự tác dụng. Tài liệu và kiểm thử cần xác nhận request value cuối cùng chính xác.

## 10. Vì sao scheme và hostname sai gây lỗi sản phẩm?

Các triệu chứng thường gặp:

- Redirect từ HTTPS trở về HTTP.
- Location header chứa **localhost:8080** hoặc backend IP.
- Browser báo mixed content khi trang HTTPS tải asset HTTP.
- Cookie session thiếu Secure hoặc bị gửi theo path/domain không phù hợp.
- SSO/OAuth redirect URI mismatch.
- Servlet kiểm tra request.isSecure() và đưa ra quyết định sai.
- Link trong email hoặc password reset trỏ sai public domain.

Ví dụ code ứng dụng:

~~~java
String url = request.getScheme()
        + "://" + request.getServerName()
        + ":" + request.getServerPort()
        + request.getContextPath()
        + "/account";
~~~

Nếu Tomcat nghĩ request là HTTP/8080, URL được tạo có thể sai. Thay vì tự ghép URL ở mọi chỗ, nên dùng URL builder/framework phù hợp và một cấu hình canonical public base URL khi sản phẩm yêu cầu.

### 10.1. Các thuộc tính request cần test

Ví dụ diagnostic trong Servlet của môi trường test:

~~~java
response.setContentType("text/plain;charset=UTF-8");
response.getWriter().println("remote=" + request.getRemoteAddr());
response.getWriter().println("scheme=" + request.getScheme());
response.getWriter().println("secure=" + request.isSecure());
response.getWriter().println("host=" + request.getServerName());
response.getWriter().println("port=" + request.getServerPort());
response.getWriter().println("context=" + request.getContextPath());
~~~

**Không công khai diagnostic endpoint** trong production. Nó có thể làm lộ IP, nội bộ routing hoặc hành vi proxy; chỉ dùng trong môi trường có kiểm soát và loại bỏ sau khi test.

## 11. Định tuyến hostname và Context path

Nhiều tầng có thể cùng dùng tên "host":

- **TLS SNI:** để proxy chọn chứng chỉ/cấu hình TLS.
- **HTTP Host / HTTP/2 :authority:** để proxy và Tomcat chọn virtual host.
- **Tomcat Engine/Host:** định tuyến HTTP hostname tới nhóm Context.
- **Context path:** ứng dụng trong Tomcat, ví dụ /orders hoặc /billing.
- **Servlet mapping:** ánh xạ phần path còn lại tới Servlet.

Ví dụ:

~~~text
https://shop.example.com/orders/api/items
        hostname         context   servlet path
~~~

Nếu proxy chuyển sai Host hoặc xóa nhầm /orders khi rewrite, Tomcat có thể:

- Chọn nhầm Host/defaultHost.
- Không tìm thấy Context.
- Tạo redirect về URL khác.
- Trả 404 dù backend vẫn đang chạy bình thường.

### 11.1. Phân biệt virtual host và backend pool

Một proxy có thể dùng hai public hostnames để trỏ tới hai Context khác nhau:

~~~text
shop.example.com    -> pool/orders -> /orders
admin.example.com   -> pool/admin  -> /admin
~~~

Hoặc cả hai hostname cùng backend pool nhưng Tomcat Engine/Host chịu trách nhiệm chọn ứng dụng.

Chọn một mô hình rõ ràng; tránh cả proxy lẫn Tomcat cùng rewrite path/hostname theo nhiều quy tắc khó kiểm toán.

### 11.2. Không tự động giữ prefix nếu kiến trúc không thiết kế

Nếu public URL dùng **/** nhưng Tomcat thực sự deploy WAR ở **/orders**, proxy cần một cơ chế rewrite thống nhất; ứng dụng cũng cần xử lý generated URL, redirect, session cookie path và form action.

Không chỉ xóa prefix ở một chiều request rồi bỏ qua response/redirect. Đối với ứng dụng Java web truyền thống, giữ Context path tương đương giữa frontend và backend thường dễ vận hành hơn.

## 12. Cân bằng tải giữa nhiều Tomcat instance

Thay vì một upstream, Nginx có thể định nghĩa pool:

~~~nginx
upstream tomcat_orders {
    server 10.0.1.21:8080 max_fails=3 fail_timeout=10s;
    server 10.0.1.22:8080 max_fails=3 fail_timeout=10s;
    keepalive 32;
}

server {
    listen 443 ssl;
    server_name shop.example.com;

    ssl_certificate     /etc/nginx/tls/shop-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/shop-private.key;

    location /orders/ {
        proxy_pass http://tomcat_orders;
        proxy_http_version 1.1;
        proxy_set_header Connection "";

        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-Host $host;
        proxy_set_header X-Forwarded-Port $server_port;
    }
}
~~~

Đây là ví dụ **request distribution**. Không tự giải quyết session stickiness, active health checks hoặc graceful drain.

### 12.1. Round-robin và các thuật toán khác

Load balancer có thể hỗ trợ:

- **Round-robin:** phân phối luân phiên.
- **Least connections:** chọn backend đang có ít kết nối hơn theo thuật toán của LB.
- **Weighted distribution:** chia theo trọng số.
- **Hash-based routing:** cố gắng đưa request có cùng key tới cùng node.
- **Health-aware selection:** không chọn node bị đánh dấu không khỏe.

Không có thuật toán nào tự biến ứng dụng stateful thành stateless. Đặc biệt, số request không tương đương tải CPU, thời gian xử lý Servlet hay lượng session.

### 12.2. Cùng WAR chưa chắc cùng hành vi

Hai node cần thống nhất các phần quan trọng:

- WAR/version và Context path.
- Cấu hình environment cần thiết.
- Secret hoặc key dùng để ký/xác minh token nếu share authentication contract.
- Kết nối DB/cache và schema tương thích.
- Session strategy.
- Timezone, locale, feature flags theo thiết kế.
- Cấu hình HTTP Connector và RemoteIpValve.
- Health/readiness endpoint.

Nếu node A chạy bản mới còn node B chạy bản cũ, phải kiểm tra backward compatibility trong giai đoạn rolling deployment.

## 13. Health check, readiness và failover

Một node có thể mở cổng 8080 nhưng ứng dụng đã lỗi kết nối database hoặc chưa khởi động xong Context. Do đó **TCP port open không đồng nghĩa application ready**.

Thường phân biệt:

| Kiểm tra | Mục đích |
|---|---|
| Liveness | Tiến trình còn sống và có thể phục hồi? |
| Readiness | Node đã sẵn sàng nhận traffic ứng dụng chưa? |
| Startup check | Node đã hoàn tất khởi tạo ban đầu chưa? |
| Dependency health | DB/cache/message broker có dùng được ở mức cần thiết không? |

Ví dụ endpoint:

~~~text
GET /orders/health/live    -> tiến trình/ứng dụng còn hoạt động
GET /orders/health/ready   -> sẵn sàng phục vụ request mới
~~~

Thiết kế những endpoint này theo chính sách hệ thống: trả trạng thái đủ cho LB nhưng không làm lộ secret, connection string hoặc trạng thái nội bộ nhạy cảm.

### 13.1. Passive health checks khác active probes

Một số cấu hình Nginx open-source cơ bản có cơ chế **passive failure detection** theo lỗi khi proxy request và tham số như max_fails/fail_timeout.

Không suy ra rằng ví dụ upstream ở trên đã thực hiện periodic HTTP GET /health/ready. **Active health checks** phụ thuộc phiên bản, sản phẩm hoặc thành phần load balancing cụ thể.

Nếu yêu cầu loại node dựa trên readiness endpoint, phải triển khai một LB/ingress hỗ trợ active HTTP probe hoặc cơ chế orchestration tương ứng.

### 13.2. Điều gì xảy ra khi một node hỏng?

Phụ thuộc thời điểm:

- LB có thể đưa request mới sang node còn khỏe.
- Request đang xử lý trên node lỗi có thể thất bại.
- Session local trên node cũ có thể mất nếu không có cơ chế chia sẻ/phục hồi.
- Các request POST có side effect có thể không an toàn để tự động gửi lại.
- Backend bị đánh dấu down theo policy health của LB, không đồng nghĩa mọi loại lỗi đều là lỗi node.

Không đặt kỳ vọng rằng load balancing luôn bảo đảm zero-error khi một node dừng bất ngờ.

## 14. Session stickiness và state trong ứng dụng web

Mặc định, một HttpSession thường nằm trong bộ nhớ của một Tomcat instance. Nếu request tiếp theo được gửi sang node khác mà không có cơ chế chia sẻ session, người dùng có thể bị mất state.

~~~text
Request 1 -> Tomcat A -> session A được tạo
Request 2 -> Tomcat B -> không thấy session A
~~~

Có ba chiến lược phổ biến:

1. **Sticky session:** LB cố đưa các request của cùng session về đúng node.
2. **Session replication/distributed session:** trạng thái session được nhân bản hoặc lưu qua cơ chế phù hợp.
3. **Giảm state trên server:** thiết kế authentication/session theo hướng phù hợp, dùng shared store hoặc token stateless khi nghiệp vụ cho phép.

### 14.1. jvmRoute của Tomcat

Tomcat có thuộc tính **jvmRoute** trên Engine, ví dụ:

~~~xml
<Engine name="Catalina"
        defaultHost="localhost"
        jvmRoute="node-a">
    <Host name="localhost" appBase="webapps" />
</Engine>
~~~

Khi cấu hình tương ứng, session identifier có thể mang route suffix để một **load balancer hiểu jvmRoute** định tuyến request trở lại node phù hợp.

Ví dụ dạng khái niệm:

~~~text
JSESSIONID=ABCDEF.node-a
~~~

**Cần phân biệt:** chỉ cấu hình jvmRoute trong Tomcat **không làm Nginx upstream round-robin tự đọc suffix và sticky theo route**. LB phải có cơ chế session affinity hỗ trợ đúng strategy đó hoặc dùng giải pháp khác.

### 14.2. Sticky session không phải high availability hoàn chỉnh

Nếu node sở hữu session chết, affinity không thể gửi request tới một node đã chết. Nếu session chỉ nằm trong RAM của node đó, state có thể mất.

Do đó, yêu cầu high availability cần xem xét replication hoặc shared session store và điều kiện session object có thể serialize, tương thích version hay không.

### 14.3. Khi dùng IP hash

Một số LB có chiến lược hash theo client IP để giữ affinity đơn giản, nhưng:

- Nhiều user sau NAT có thể chung IP.
- Client mobile thay IP khi đổi mạng.
- Proxy/CDN có thể khiến LB thấy IP không phải người dùng cuối.
- Thay đổi số node có thể làm phân phối hash thay đổi.

Không coi IP hash là tương đương session ID affinity hoặc giải pháp đúng cho mọi hệ thống.

## 15. TLS termination và HTTPS tới backend

### 15.1. TLS termination ở proxy

~~~text
Client ---HTTPS---> Nginx ---HTTP---> Tomcat
~~~

Ưu điểm: quản lý chứng chỉ public tại proxy, backend đơn giản, dễ gom nhiều service trên một frontend.

Điều kiện: mạng backend được bảo vệ, proxy được tin cậy và các header external scheme/host được thiết lập đúng.

### 15.2. Re-encryption tới Tomcat

~~~text
Client ---HTTPS---> Nginx ---HTTPS---> Tomcat
~~~

Ở đây proxy đóng vai client TLS đối với backend. Nó cần xác minh chứng chỉ Tomcat, không chỉ bật TLS encryption.

Ví dụ Nginx cho một backend tên **tomcat.internal.example**:

~~~nginx
location /orders/ {
    proxy_pass https://tomcat.internal.example:8443;
    proxy_http_version 1.1;

    proxy_ssl_server_name on;
    proxy_ssl_name tomcat.internal.example;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/tls/backend-ca.pem;

    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-For $remote_addr;
    proxy_set_header X-Forwarded-Proto $scheme;
}
~~~

Cần bảo đảm SAN backend certificate có tên **tomcat.internal.example** và CA được Nginx tin cậy. Nếu nhiều backend có certificate khác tên, phải cấu hình SNI/reference hostname và upstream strategy nhất quán.

**Không dùng proxy_ssl_verify off để "giải quyết" lỗi PKIX hoặc SAN mismatch** mà chưa sửa chain/hostname và trust.

### 15.3. HTTPS frontend không đồng nghĩa backend cũng mã hóa

Một Servlet thấy request.isSecure() bằng true qua RemoteIpValve có thể phản ánh trạng thái HTTPS của client ở frontend. Nó không chứng minh kết nối backend hiện dùng TLS.

Khi tuân thủ chính sách bảo mật, phải kiểm tra và ghi nhận chặng nào dùng HTTPS/mTLS.

## 16. WebSocket, SSE và long-running requests

### 16.1. WebSocket Upgrade

WebSocket theo HTTP/1.1 thường yêu cầu các header **Upgrade** và **Connection** được proxy chuyển đúng.

Ví dụ Nginx minh họa; phần **map** thuộc ngữ cảnh http:

~~~nginx
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

server {
    listen 443 ssl;
    server_name ws.example.com;

    ssl_certificate     /etc/nginx/tls/ws-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/ws-private.key;

    location /orders/ws/ {
        proxy_pass http://127.0.0.1:8080;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;

        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_read_timeout 300s;
    }
}
~~~

Đây là ví dụ HTTP/1.1 WebSocket upgrade. Cách chuyển WebSocket qua HTTP/2/HTTP/3 có các yêu cầu khác; không suy ra cấu hình trên là đủ cho mọi phiên bản giao thức.

### 16.2. Timeout cho kết nối lâu

Các ứng dụng dùng WebSocket, Server-Sent Events (SSE), long polling hoặc tải file lâu có thể chịu ảnh hưởng:

- proxy_read_timeout.
- proxy_send_timeout.
- Connector connectionTimeout/asyncTimeout và cấu hình ứng dụng.
- LB idle timeout.
- TCP keepalive hoặc heartbeat nghiệp vụ.
- Response buffering và flush behavior.

Cần xem timeout của **từng hop**. Nếu proxy ngắt kết nối sau 60 giây trong khi Servlet async đang xử lý 120 giây, client có thể nhận 504 hoặc connection close mặc dù Tomcat vẫn đang làm việc.

### 16.3. SSE và buffering

SSE truyền response từng phần. Một proxy đang buffer toàn bộ response có thể khiến client không nhận sự kiện kịp thời.

Nếu ứng dụng dùng streaming, hãy thiết kế response buffering policy theo route và kiểm tra bằng client thực; không tắt buffering toàn bộ trên mọi endpoint khi không cần.

## 17. Upload lớn, request body và giới hạn khác nhau

Reverse proxy có thể chặn body vượt quá kích thước quy định trước khi request tới Tomcat.

Ví dụ Nginx:

~~~nginx
location /orders/upload {
    client_max_body_size 25m;
    proxy_pass http://127.0.0.1:8080;
}
~~~

Tomcat và ứng dụng cũng có các giới hạn riêng:

- maxPostSize trong Tomcat liên quan đến lượng dữ liệu POST được container xử lý khi parse parameters trong những trường hợp áp dụng; **không phải giới hạn chung tuyệt đối cho mọi upload body**.
- MultipartConfigElement / multipart-config của Servlet có thể đặt maxFileSize/maxRequestSize.
- maxSwallowSize ảnh hưởng cách Connector xử lý dữ liệu request còn lại trong một số tình huống.
- Ứng dụng cần kiểm tra file type/content, quyền upload và storage quota.

Đừng đồng nhất **client_max_body_size** của Nginx với **maxPostSize** của Tomcat. Chúng có mục đích và phạm vi khác nhau.

### 17.1. Những timeout và buffer có thể gây nhầm

| Lớp | Cấu hình ví dụ | Triệu chứng khi không phù hợp |
|---|---|---|
| Nginx edge | client_max_body_size | 413 Payload Too Large |
| Nginx → upstream | proxy_connect_timeout | Lỗi kết nối upstream hoặc 502/504 |
| Nginx nhận response | proxy_read_timeout | 504 khi upstream không trả dữ liệu kịp |
| Tomcat Connector | connectionTimeout | Timeout đọc request/connection tùy trạng thái |
| Servlet async | AsyncContext timeout | Request async bị timeout |
| Tomcat multipart | maxRequestSize/maxFileSize | Upload bị từ chối trong ứng dụng |

Khi có lỗi timeout, phải xác định thành phần trả response đầu tiên thay vì tăng mọi timeout cùng lúc.

## 18. Quan sát, logging và correlation ID

Khi có proxy, một request có thể tạo log ở nhiều chặng:

~~~text
Edge access log:
  requestId=abc
  client=198.51.100.40
  path=/orders/api/items
  upstream=10.0.1.21:8080
  status=502

Tomcat access/application log:
  requestId=abc
  context=/orders
  status=...
~~~

Có thể dùng header request ID do proxy tạo hoặc validate, rồi chuyển tiếp tới Tomcat. Nếu client tự chọn request ID, cần kiểm tra format/length và không dùng nó làm khóa tin cậy bảo mật.

Theo dõi:

- Client IP theo nguồn tin cậy.
- Public hostname và Context path.
- Upstream node được chọn.
- HTTP status của proxy và status upstream nếu có.
- Thời gian chờ kết nối, thời gian upstream xử lý và tổng request.
- Tỷ lệ 502/503/504.
- Request đang mở, connection utilization.
- Thread pool Tomcat, latency application và số lượng session.

### 18.1. Access log IP trước/sau RemoteIpValve

Tomcat AccessLogValve có những tùy chọn liên quan request attributes mà RemoteIpValve cung cấp. Cần kiểm tra cấu hình thực tế để access log phản ánh client IP theo policy; nếu chỉ ghi địa chỉ socket có thể log toàn bộ request đến từ IP proxy.

Không dùng địa chỉ trong X-Forwarded-For làm bằng chứng đáng tin cho audit nếu chuỗi proxy chưa được chuẩn hóa.

### 18.2. Không log secret

Không log:

- Authorization header, bearer token.
- Session cookie/JSESSIONID.
- Password hoặc nội dung form login.
- Client certificate/private key.
- Dữ liệu cá nhân trong query/body nếu không có lý do và chính sách rõ ràng.

Việc muốn debug proxy không cho phép mở rộng logging một cách tùy tiện rồi để dữ liệu nhạy cảm tồn tại lâu dài.

## 19. Những lỗi thường gặp khi đặt proxy trước Tomcat

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| 502 Bad Gateway | Backend down, sai port, reset hoặc handshake upstream lỗi | Proxy error log, Tomcat startup, network, TLS backend |
| 504 Gateway Timeout | Upstream không trả dữ liệu kịp hoặc timeout hop nào đó | Timings từng hop, thread pool, DB/GC, proxy timeouts |
| 503 Service Unavailable | Pool hết node ready hoặc policy bảo trì | Health/readiness, node states, LB config |
| 404 khi qua proxy, backend trực tiếp có trang | Path rewrite bỏ /orders, sai Host/Context | proxy_pass URI, Tomcat Context path, Host header |
| Redirect tới localhost:8080 | Tomcat không nhận public scheme/host/port | RemoteIpValve, Connector proxyName/proxyPort |
| Redirect loop HTTP/HTTPS | X-Forwarded-Proto hoặc scheme/secure sai | Proxy trust, TLS termination, redirect rules |
| Session login chập chờn | Round-robin chuyển node, session local | LB affinity, JSESSIONID, session sharing |
| Cookie không được gửi | Secure/Domain/Path/SameSite không phù hợp | Browser devtools, cookie config, public origin |
| WebSocket không kết nối | Thiếu Upgrade/Connection hoặc timeout | Proxy HTTP version/headers, Tomcat endpoint |
| SSE bị trễ | Response buffering | Buffering policy và flush behavior |
| Client IP luôn là proxy | Chưa cấu hình RemoteIpValve hoặc access log | Trusted proxy, RemoteIpValve, AccessLogValve |
| Client có thể giả IP | Backend public hoặc proxy tin header client | Firewall, sanitize forwarded chain, trust regex |
| Upload trả 413 | Proxy body limit | client_max_body_size và policy upload |
| POST bị thực thi lại | Retry không an toàn hoặc client retry | Retry policy, idempotency key, access logs |
| Browser SSL OK, backend TLS fail | CA/SAN/trust khác nhau | proxy_ssl_verify, backend SNI/certificate |
| Chỉ một node lỗi | WAR/config khác hoặc node cũ | Test từng IP, version và health/readiness |

### 19.1. 502, 503 và 504 không giống nhau

- **502:** proxy gặp lỗi giao tiếp hoặc response không hợp lệ từ upstream.
- **503:** dịch vụ không sẵn sàng, có thể do proxy không có upstream tốt hoặc chính ứng dụng trả.
- **504:** một upstream hoặc hop không phản hồi trong thời hạn được phép.

Các status này có thể được trả bởi proxy, LB khác, Tomcat hoặc ứng dụng tùy kiến trúc. Xem **response headers và log tại từng lớp** để xác định nguồn.

### 19.2. Test từng chặng một

Một trình tự chẩn đoán:

1. Xác định URL public, hostname và path được gọi.
2. Kiểm tra DNS và TLS frontend.
3. Gọi proxy qua đúng hostname, xem response/log.
4. Kiểm tra backend Tomcat có lắng nghe đúng IP/port.
5. Từ máy proxy, gọi backend qua mạng nội bộ khi được phép.
6. So sánh Host, path, scheme, client IP được Tomcat nhận.
7. Kiểm tra Context started và Servlet mapping.
8. Kiểm tra DB/cache và metrics nếu request thực sự vào ứng dụng.
9. Nếu có nhiều node, thử từng node và xác định session behavior.
10. Sửa đúng lớp gây lỗi, rồi chạy lại regression tests.

## 20. Kiểm thử trước khi chuyển traffic production

### 20.1. Kiểm tra HTTPS frontend và routing

~~~bash
curl --verbose https://shop.example.com/orders/health/ready
~~~

Cần xác nhận:

- TLS server certificate hợp lệ cho hostname.
- Không bị redirect về backend HTTP/8080.
- Route đúng Context /orders.
- Status và nội dung readiness phản ánh điều kiện thật.

### 20.2. Test proxy tới một IP mới trước khi đổi DNS

~~~bash
curl --verbose \
  --resolve shop.example.com:443:192.0.2.20 \
  https://shop.example.com/orders/health/ready
~~~

Lệnh vẫn dùng hostname cho SNI, HTTP Host và certificate verification, trong khi kết nối đến IP được chỉ định.

Không dùng --insecure/-k làm cách "giải quyết" lỗi chứng chỉ.

### 20.3. Kiểm tra khả năng spoof forwarded headers

Trong môi trường bạn sở hữu và được phép thử:

~~~bash
curl --include \
  -H "X-Forwarded-For: 127.0.0.1" \
  -H "X-Forwarded-Proto: http" \
  https://shop.example.com/orders/health/ready
~~~

Kỳ vọng: public proxy **không** để client tự định nghĩa địa chỉ/secure scheme được Tomcat tin cậy. Không nên công khai diagnostic endpoint để chứng minh điều đó trong production; sử dụng log kiểm thử đã kiểm soát.

### 20.4. Kiểm tra failover và drain

Dùng môi trường staging có hai Tomcat node:

1. Bảo đảm cả hai ready.
2. Gửi traffic thử và ghi node xử lý.
3. Đánh dấu node A not ready hoặc đưa nó ra khỏi pool.
4. Xem LB còn gửi request mới đến A không.
5. Kiểm tra request đang chạy được hoàn tất trong giới hạn nào.
6. Kiểm tra session người dùng khi chuyển sang B.
7. Khôi phục A và kiểm tra không có hiệu ứng bất thường.

Không cố tình tắt node production đang phục vụ request quan trọng nếu chưa có maintenance plan và quyền thực hiện.

### 20.5. Kiểm tra WebSocket/streaming/upload

Nếu ứng dụng có những tính năng này, phải có test riêng cho:

- WebSocket handshake và ping/pong lâu dài.
- SSE nhận từng event ngay khi emit.
- Upload gần giới hạn dung lượng.
- Request chậm và client ngắt kết nối.
- Response lớn hoặc download có nhiều chunk.
- Timeout và retry behavior khi upstream đổi node.

Một GET health check thành công không chứng minh mọi giao thức hoặc loại request đều hoạt động qua proxy.

## 21. Rolling deployment và graceful drain

Khi có nhiều Tomcat instance, có thể nâng cấp từng node thay vì dừng toàn bộ pool:

~~~text
A + B đang phục vụ
  -> đưa A ra khỏi pool
  -> chờ request đang xử lý hoặc session strategy cho phép
  -> deploy/start/health check A phiên bản mới
  -> đưa A trở lại pool
  -> lặp lại với B
~~~

Các điều kiện:

- LB hỗ trợ loại node khỏi routing hoặc readiness check.
- Tomcat dừng nhận request mới theo quy trình, có thời gian xử lý request đang chạy.
- Session state và schema DB hỗ trợ giai đoạn chạy nhiều phiên bản.
- WAR mới tương thích với API và shared dependency đang dùng.
- Có rollback artifact và cấu hình trước đó.

**Drain connections không đồng nghĩa đã giải quyết session affinity.** WebSocket và long-running request có thể giữ kết nối lâu; cần timeout và chính sách bảo trì riêng.

### 21.1. Retry phải xét tính idempotent

Nếu proxy đã gửi POST đến Tomcat A, Tomcat có thể đã ghi database nhưng response bị mất trước khi proxy nhận. Tự động gửi POST sang B có thể tạo giao dịch trùng.

Vì vậy:

- Không retry non-idempotent requests một cách mù quáng.
- Cần idempotency keys hoặc transaction deduplication cho API quan trọng.
- Theo dõi thời điểm connection thất bại so với thời điểm nghiệp vụ commit.
- Phân biệt retry ở client, proxy và application worker.

## 22. Bài thực hành: triển khai Nginx trước hai Tomcat

Bối cảnh:

- URL public: **https://shop.example.com/orders/**.
- Proxy: **10.0.1.10**, nhận TLS trên cổng 443.
- Tomcat A: **10.0.1.21:8080**.
- Tomcat B: **10.0.1.22:8080**.
- WAR orders.war với Context /orders trên cả hai node.

### 22.1. Nhiệm vụ

1. Chạy hai Tomcat instance với cùng phiên bản ứng dụng.
2. Hạn chế cổng 8080 để chỉ proxy truy cập.
3. Tạo Nginx upstream pool với hai node.
4. Chuyển Host, X-Forwarded-Proto, X-Forwarded-For theo chính sách tin cậy.
5. Cấu hình RemoteIpValve ở Tomcat cho địa chỉ proxy.
6. Kiểm tra một Servlet test đọc scheme, secure, host, remote IP.
7. Kiểm tra redirect và cookie session qua HTTPS.
8. Xác định rõ chiến lược session trước khi bật round-robin.
9. Dùng health/readiness để kiểm tra khả năng chuyển traffic.
10. Quan sát access logs ở proxy và từng Tomcat.

### 22.2. Những tình huống phải thử

| Tình huống | Kết quả mong đợi |
|---|---|
| Client truy cập /orders qua HTTPS | Response đúng Context |
| Client tự gửi X-Forwarded-For giả | Tomcat không tin địa chỉ do client giả |
| Proxy chuyển sai /orders prefix | Test phát hiện route 404 |
| Tomcat A dừng | Request mới có thể đi đến B theo LB policy |
| Session local trên A rồi chuyển sang B | Test xác định rõ mất/giữ state theo session strategy |
| Request kéo dài hơn proxy timeout | Test ghi nhận timeout nguồn gốc rõ |
| WebSocket Upgrade | Kết nối duy trì đúng nếu hệ thống hỗ trợ |
| Upload vượt giới hạn proxy | Bị từ chối có kiểm soát |
| Backend HTTPS certificate sai SAN | Proxy từ chối upstream TLS nếu verification bật |

### 22.3. Tiêu chí hoàn thành

- Public endpoint chỉ mở những cổng cần thiết.
- Tomcat backend không bị Internet truy cập trực tiếp.
- Scheme/host/port và client IP được application nhìn thấy đúng theo policy.
- Proxy không chấp nhận forged forwarded headers.
- Context path và redirect hoạt động.
- Session strategy được xác nhận, không chỉ giả định.
- Log cho biết upstream node, lỗi và thời gian xử lý.
- Có test failover, WebSocket/long polling/upload khi ứng dụng sử dụng.
- Có quy trình rollback và release an toàn.

## 23. Checklist vận hành production

- [ ] Xác định rõ topology client → proxy → Tomcat, các chặng dùng HTTP/TLS.
- [ ] Không mở Connector/AJP backend ra mạng không tin cậy.
- [ ] TLS public certificate và hostname verification đạt yêu cầu.
- [ ] Nếu proxy → Tomcat dùng HTTPS, proxy xác minh backend certificate.
- [ ] Host header, Context path và URI rewrite đã được kiểm tra.
- [ ] Không làm mất hoặc thêm sai dấu gạch chéo trong proxy_pass.
- [ ] Có một chiến lược chuẩn hóa forwarded headers rõ ràng.
- [ ] Proxy sanitize header từ client và danh sách trusted proxies được giới hạn.
- [ ] Tomcat RemoteIpValve hoặc Connector proxyName/proxyPort được cấu hình đúng.
- [ ] request.getScheme/getServerName/getServerPort/isSecure/getRemoteAddr đúng.
- [ ] Không có redirect loop hoặc Location header chứa backend hostname.
- [ ] Session cookie có Secure/HttpOnly/SameSite/Path phù hợp.
- [ ] Nếu nhiều node, chiến lược session stickiness/shared state được thiết kế.
- [ ] LB health/readiness biết loại node chưa sẵn sàng.
- [ ] Không giả định passive health check là active HTTP readiness probe.
- [ ] Proxy timeouts và Tomcat async/application timeouts tương thích.
- [ ] WebSocket/SSE/streaming đã được kiểm thử khi sử dụng.
- [ ] Body upload limits có chính sách ở proxy và ứng dụng.
- [ ] Retry được kiểm soát; POST có idempotency khi cần.
- [ ] Log/metrics có request ID và upstream node, không chứa secrets.
- [ ] Có test từng node, từng đường mạng và đường backend.
- [ ] Có kế hoạch drain, rolling deployment và rollback.
- [ ] Proxy không phải điểm lỗi đơn lẻ ngoài yêu cầu availability của hệ thống.

## 24. Tổng kết

**Kiến trúc reverse proxy trước Tomcat** chia hệ thống thành một tầng **frontend giao tiếp với client** và một tầng **backend chạy ứng dụng Servlet**. Proxy có thể đảm nhiệm TLS, định tuyến, cân bằng tải và giới hạn traffic; Tomcat tiếp tục quản lý Context, Servlet, session và các resource của ứng dụng.

Những nguyên tắc quan trọng:

1. **Mỗi hop là một kết nối riêng.** HTTPS client → proxy không tự đảm bảo proxy → Tomcat cũng dùng TLS.
2. **Giữ đúng hostname, path và scheme.** Sai proxy_pass, Host hoặc X-Forwarded-Proto có thể tạo 404, redirect loop, cookie lỗi và URL backend lộ ra.
3. **Chỉ tin forwarded headers từ proxy được kiểm soát.** Sanitize ở edge, giới hạn mạng backend và cấu hình RemoteIpValve theo trusted proxy chain.
4. **Load balancing không tự tạo high availability cho session.** Sticky route, distributed session hoặc thiết kế giảm state phải được lựa chọn chủ động.
5. **Health check, timeout, WebSocket và retry cần được hiểu theo từng lớp.** Một node mở cổng chưa chắc ready; retry POST không kiểm soát có thể tạo dữ liệu trùng.
6. **Quan sát toàn bộ hành trình request.** Dùng log proxy, Tomcat, request ID và test từng chặng để tìm đúng nguyên nhân lỗi.

Một topology tốt không chỉ chuyển được traffic đến Tomcat, mà còn **bảo toàn danh tính client, URL và session theo chính sách, cô lập backend, có thể loại node lỗi, và kiểm chứng được bằng kiểm thử production-like**.

