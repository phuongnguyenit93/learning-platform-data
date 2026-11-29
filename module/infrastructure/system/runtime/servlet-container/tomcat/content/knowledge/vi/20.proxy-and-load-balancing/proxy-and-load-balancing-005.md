# proxyName, proxyPort, scheme và secure trong cấu hình phù hợp

Khi đặt Apache Tomcat phía sau Nginx, Apache HTTP Server, ingress controller hoặc một load balancer, kết nối mà Tomcat nhận được **không nhất thiết giống kết nối mà người dùng thực hiện**. Trình duyệt có thể truy cập `https://shop.example.com:443`, trong khi proxy giải mã TLS rồi gửi HTTP tới `127.0.0.1:8080`. Nếu Tomcat chỉ nhìn kết nối backend, ứng dụng có thể tạo liên kết sai hostname, chuyển hướng về cổng 8080, đánh dấu request không an toàn hoặc phát sinh vòng lặp redirect.

Tomcat có bốn thuộc tính trên HTTP Connector thường được sử dụng để mô tả **địa chỉ công khai của kết nối đi qua proxy**: `proxyName`, `proxyPort`, `scheme` và `secure`. Bốn thuộc tính này liên quan nhưng **không tương đương nhau**, và không thuộc tính nào tự thiết lập TLS, kiểm chứng header chuyển tiếp hoặc thay cho cấu hình bảo mật của proxy. Với nhiều hostname hoặc nhiều giao thức công khai, cách đúng thường là sử dụng **RemoteIpValve** cùng một trust boundary được kiểm soát thay vì hard-code một cặp host/port cho mọi request.

Bài học phân tích chính xác giá trị Servlet API sẽ thấy, các mô hình triển khai thường gặp, ví dụ cấu hình có giới hạn an toàn, phương pháp kiểm thử và những lỗi production dễ nhầm lẫn.

## 1. Mô hình đặt Tomcat sau reverse proxy

Ví dụ phổ biến:

~~~text
Client
  |
  | HTTPS: https://shop.example.com/cart
  | TLS tới port 443
  v
Load balancer / Reverse proxy
  |
  | HTTP nội bộ: http://127.0.0.1:8080/cart
  | TCP tới port 8080
  v
Tomcat HTTP Connector
  |
  v
Engine -> Host -> Context -> Servlet
~~~

Ở đây có hai hướng nhìn:

| Thuộc tính | Phía người dùng | Phía Tomcat nhận trực tiếp |
|---|---|---|
| Hostname | `shop.example.com` | Thường IP/hostname backend; có thể nhận header Host gốc nếu proxy chuyển tiếp |
| Port | `443` | `8080` |
| Protocol | `HTTPS` | `HTTP` |
| TLS | Proxy đã thực hiện TLS handshake | Kết nối proxy → Tomcat không nhất thiết được mã hóa |
| Client IP | IP người dùng | Thường là IP của proxy |
| Request path | `/cart` | Có thể giữ nguyên hoặc bị rewrite tùy cấu hình proxy |

Tomcat không tự suy ra mọi thông tin ở cột người dùng chỉ từ socket TCP backend. Proxy và Connector phải thống nhất **ai chịu trách nhiệm** cung cấp địa chỉ, scheme và port công khai.

**Nguyên tắc:** cấu hình phải khớp với topology thực, không đặt `secure=true` chỉ để che một lỗi redirect trong khi cổng backend vẫn truy cập trực tiếp từ mạng không tin cậy.

## 2. Bốn thuộc tính Connector dùng để làm gì?

| Thuộc tính | Mục đích | Ảnh hưởng chính lên Servlet API |
|---|---|---|
| `proxyName` | Khai báo tên server bên ngoài mà Tomcat nên báo cáo | `request.getServerName()` |
| `proxyPort` | Khai báo cổng công khai mà Tomcat nên báo cáo | `request.getServerPort()` |
| `scheme` | Khai báo scheme của request do Connector báo cáo | `request.getScheme()`; ảnh hưởng URL/redirect được tạo theo scheme |
| `secure` | Khai báo cờ kết nối an toàn do Connector báo cáo | `request.isSecure()`; liên quan chính sách transport và logic bảo mật |

Các thuộc tính này phục vụ **metadata request**, không trực tiếp thay đổi socket kết nối:

- `port="8080"` là cổng lắng nghe thật của Connector.
- `proxyPort="443"` là cổng công khai để ứng dụng nhìn thấy; nó **không** làm Tomcat mở cổng 443.
- `proxyName="shop.example.com"` là tên báo cáo cho ứng dụng; nó **không** cấu hình DNS hoặc certificate.
- `scheme="https"` không bật HTTPS trên cổng 8080.
- `secure="true"` không mã hóa kết nối proxy → Tomcat.
- `SSLEnabled="true"` cùng cấu hình TLS hợp lệ mới liên quan việc Connector trực tiếp thực hiện HTTPS.

Không nhầm những thuộc tính Connector này với `proxyName` của một công cụ proxy khác hoặc với tên `Host` của Catalina.

## 3. Cách request.getServerName và getServerPort hoạt động

Servlet API cung cấp:

~~~java
String host = request.getServerName();
int port = request.getServerPort();
~~~

Thông thường, server name/port được suy ra từ request và kết nối phù hợp với HTTP, trong đó header `Host` hoặc HTTP/2 `:authority` có vai trò quan trọng. Khi Connector được cấu hình `proxyName`/`proxyPort`, Tomcat có thể sử dụng các giá trị override đó trong request-facing API.

Ví dụ truy cập công khai:

~~~text
https://shop.example.com/cart
~~~

Nếu Connector backend được gắn:

~~~xml
proxyName="shop.example.com"
proxyPort="443"
~~~

thì ứng dụng thường nhìn thấy `getServerName() = shop.example.com` và `getServerPort() = 443`, kể cả socket thực tế kết nối tới `8080`.

**Giới hạn:** nếu cùng một Connector phục vụ `shop.example.com` và `api.example.com` nhưng `proxyName` hard-code là `shop.example.com`, các request của API có thể nhận sai tên server trong những API/URL được tạo dựa trên giá trị này.

## 4. scheme và secure không phải là một thuộc tính

Hai biểu thức sau phải được kiểm tra độc lập:

~~~java
String scheme = request.getScheme();  // "http" hoặc "https"
boolean secure = request.isSecure();  // true hoặc false
~~~

`scheme` là giá trị chữ mô tả protocol trong request metadata; `secure` là cờ bảo mật mà container cung cấp. Chúng thường cùng hướng tới HTTPS, nhưng **cấu hình sai có thể tạo trạng thái mâu thuẫn**.

Ví dụ:

| Scheme | isSecure | Ý nghĩa thực tế |
|---|---|---|
| `http` | `false` | Thường phù hợp với HTTP trực tiếp |
| `https` | `true` | Thường phù hợp với HTTPS trực tiếp hoặc TLS termination đã được tin cậy |
| `https` | `false` | Metadata không nhất quán; URL có thể đúng nhưng security logic sai |
| `http` | `true` | Metadata không nhất quán; cần sửa cấu hình, không dựa vào trạng thái này |

Trong kiến trúc reverse proxy, các giá trị có thể mô tả **kết nối công khai của client** nếu chỉ proxy đáng tin cậy được truy cập Connector. Chúng không chứng minh hop nội bộ là TLS. Nếu backend có thể bị gọi trực tiếp qua HTTP, việc khai báo toàn bộ request là `secure` gây hiểu nhầm nguy hiểm cho policy và kiểm toán.

## 5. Ví dụ tĩnh: một tên miền HTTPS, một backend Tomcat

**Tình huống:** mọi request tới Connector 8080 chỉ đến từ một reverse proxy đã xác thực HTTPS cho `shop.example.com:443`; không có đường HTTP công khai nào dùng chung Connector.

Trích đoạn `server.xml`:

~~~xml
<Connector
    address="127.0.0.1"
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="20000"
    proxyName="shop.example.com"
    proxyPort="443"
    scheme="https"
    secure="true" />
~~~

Ý nghĩa:

- Tomcat lắng nghe HTTP **thật** tại `127.0.0.1:8080`.
- `proxyName`/`proxyPort` thể hiện tên/cổng mà client sử dụng.
- `scheme`/`secure` phản ánh kết nối HTTPS đã được proxy kiểm chứng.
- Connector backend **không thực hiện TLS**; chỉ proxy cùng máy được dự kiến truy cập.

Tại lớp proxy Nginx cùng máy, một cấu hình minh họa:

~~~nginx
server {
    listen 443 ssl;
    server_name shop.example.com;

    ssl_certificate     /etc/nginx/tls/shop-chain.pem;
    ssl_certificate_key /etc/nginx/tls/shop.key;

    location / {
        proxy_pass http://127.0.0.1:8080;
        proxy_set_header Host shop.example.com;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Port 443;
        proxy_set_header X-Forwarded-Host shop.example.com;
        proxy_set_header X-Forwarded-For $remote_addr;
    }
}
~~~

Đây là **mẫu học thuật**, chưa bao gồm đầy đủ chính sách TLS, giới hạn hostname không khớp, timeout, upstream failover và cấu hình bảo mật production. Các header trên được **proxy tạo mới/ghi đè**, không tin nguyên trạng giá trị người dùng tự gửi.

Không đặt thêm `RemoteIpValve` chỉ vì thấy proxy có `X-Forwarded-*` nếu đã chọn override tĩnh và không có yêu cầu client-IP hoặc multi-host: trước tiên xác định đúng nguồn chân lý để tránh metadata mâu thuẫn.

## 6. Kết quả Servlet API trong ví dụ tĩnh

Giả sử client truy cập:

~~~text
https://shop.example.com/orders/42
~~~

Proxy dùng backend HTTP port 8080. Ứng dụng có thể quan sát:

| API | Giá trị mong đợi | Lý do |
|---|---|---|
| `getScheme()` | `https` | Connector `scheme` |
| `isSecure()` | `true` | Connector `secure` |
| `getServerName()` | `shop.example.com` | Connector `proxyName` |
| `getServerPort()` | `443` | Connector `proxyPort` |
| `getLocalPort()` | Cổng backend như `8080` | Thuộc tính của socket mà Tomcat nhận |
| `getRemoteAddr()` | Thường IP reverse proxy | Chưa có xử lý tin cậy địa chỉ client |
| `getContextPath()` | Tùy Context, ví dụ `/orders` | Không bị quyết định bởi bốn thuộc tính |
| `getRequestURI()` | Đường dẫn HTTP theo mapping/rewrite | Không tự thêm hoặc bỏ prefix qua bốn thuộc tính |

`proxyName` và `proxyPort` không tự biến đổi URL path, không sửa `Host` raw header và không giải quyết việc reverse proxy rewrite `/app` thành `/`. Tách vấn đề **public authority/scheme** khỏi **path/mapping**.

## 7. Tại sao sai cấu hình tạo redirect loop hoặc URL lỗi?

Giả sử framework tạo URL tuyệt đối từ Servlet request:

~~~java
String externalUrl = request.getScheme()
    + "://"
    + request.getServerName()
    + ":" + request.getServerPort()
    + request.getContextPath()
    + "/login";
~~~

Đây là ví dụ minh họa, chưa xử lý quy tắc bỏ port mặc định/encoding.

Nếu Tomcat nhìn `http`, `backend:8080` thay vì thông tin public, nó có thể trả redirect:

~~~http
HTTP/1.1 302 Found
Location: http://backend.internal:8080/shop/login
~~~

Các hệ quả:

- Trình duyệt đi tới hostname nội bộ không truy cập được.
- Redirect quay về HTTP mặc dù client bắt đầu bằng HTTPS.
- Proxy và ứng dụng mỗi bên cố ép HTTPS dẫn tới vòng lặp.
- OAuth/OIDC callback, SAML ACS URL hoặc link trong email sinh sai host/port.
- Cookie hoặc CSRF/session policy không nhất quán nếu ứng dụng hiểu request sai scheme.

Cần sửa **đúng lớp tạo URL/redirect**. Một số framework có cấu hình public base URL độc lập với Servlet API; cũng cần kiểm tra cấu hình đó. Không cố sửa bằng cách tăng timeout hay tắt HTTPS validation.

## 8. Khi không nên hard-code proxyName/proxyPort

Cấu hình tĩnh dễ kiểm soát khi Connector tương ứng **một địa chỉ public cố định**. Nó không phù hợp nếu:

- Nhiều hostname cùng dùng một Connector (multi-tenant, virtual host).
- Client truy cập qua cả HTTP và HTTPS qua cùng pipeline backend.
- Cổng public thay đổi tùy domain hoặc listener (443, 8443, ...).
- Một số request đi qua LB công khai, số khác vào trực tiếp từ mạng quản trị.
- Cần giữ đúng `Host` và port của mỗi request mà proxy đã kiểm tra.
- Có nhiều lớp proxy, ingress hoặc CDN với trust boundary khác nhau.

Ví dụ `shop.example.com` và `api.example.com` cùng backend nhưng hard-code `proxyName="shop.example.com"` sẽ làm `api.example.com` dễ sinh redirect/link về tên shop. Khi đó cần xem xét `RemoteIpValve` hoặc định tuyến hai domain vào **Connector/instance khác nhau**, tùy kiến trúc.

Đừng nhầm giải pháp “đặt cả hai hostname thành Catalina Host” với sửa `proxyName`: Catalina Host quyết định mapping ứng dụng; proxyName quyết định server name mà API báo cáo.

## 9. Forwarded headers là gì?

Reverse proxy thường truyền metadata về kết nối client bằng các header:

| Header phổ biến | Dữ liệu muốn biểu diễn | Cảnh báo |
|---|---|---|
| `X-Forwarded-For` | Chuỗi địa chỉ client/proxy | Có thể bị giả mạo nếu edge không ghi đè hoặc không thiết lập chain tin cậy |
| `X-Forwarded-Proto` | Scheme client dùng tại proxy đáng tin cậy: `http` hoặc `https` | Không mặc nhiên đáng tin khi đi từ Internet |
| `X-Forwarded-Host` | Hostname public do proxy quan sát/kiểm tra | Có thể gây Host-header injection nếu không validate |
| `X-Forwarded-Port` | Public port của client | Phải là cổng hợp lệ, đến từ proxy tin cậy |
| `Forwarded` (RFC 7239) | Cú pháp chuẩn hóa cho `for`, `proto`, `host`, `by` | Không giả định Tomcat RemoteIpValve mặc định parse tất cả dạng header này |

Giá trị header **là dữ liệu do HTTP peer gửi**, không phải bằng chứng TLS. Nếu client có thể tự gọi Tomcat hoặc proxy chuyển nguyên một `X-Forwarded-Proto: https` từ Internet, ứng dụng có thể nhận metadata sai.

Cần **trust boundary** rõ ràng:

1. Edge proxy nhận kết nối của client.
2. Edge xác minh scheme/hostname và loại bỏ hoặc ghi đè forwarded headers do client khai báo.
3. Các proxy trung gian truyền chuỗi thông tin đã chuẩn hóa theo quy tắc được thỏa thuận.
4. Tomcat chỉ diễn giải header khi request đến từ proxy có IP đáng tin cậy.
5. Backend Connector không được phép truy cập trực tiếp từ mạng không được tin cậy.

## 10. RemoteIpValve khác proxyName tĩnh thế nào?

`org.apache.catalina.valves.RemoteIpValve` là Valve của Tomcat dùng thông tin chuyển tiếp **từ proxy được cấu hình tin cậy** để điều chỉnh metadata của request trong quá trình xử lý. Nó thường được dùng để phục hồi client IP, scheme, cổng, và tùy cấu hình cả hostname.

So sánh:

| Tiêu chí | Connector `proxyName/proxyPort/scheme/secure` | `RemoteIpValve` |
|---|---|---|
| Phạm vi | Giá trị gắn với Connector | Điều chỉnh theo mỗi request được Valve xử lý |
| Nhiều public host | Không tốt khi host thay đổi | Có thể xử lý khi proxy chuyển host hợp lệ và cấu hình `hostHeader` |
| Nhiều scheme/port | Không tốt nếu phải hard-code | Có thể nhận metadata theo request đã chuẩn hóa |
| Client IP | Không xử lý | Có thể xử lý `X-Forwarded-For` theo chuỗi proxy tin cậy |
| Nguồn sự thật | Cấu hình server cố định | Header từ proxy và điều kiện trust network |
| Rủi ro chính | Ép sai thông tin cho tất cả request | Tin header giả mạo/định nghĩa trusted proxies quá rộng |

RemoteIpValve là một lựa chọn của Tomcat. `RemoteIpFilter` có vai trò tương tự ở lớp ứng dụng; không nên cấu hình cả hai để xử lý lại cùng header mà không kiểm tra thứ tự và tác động. Framework cũng có thể tự xử lý forwarded headers, nên cần xác định **một chiến lược thống nhất**.

## 11. Ví dụ RemoteIpValve với proxy cùng máy

Giả sử một Nginx cùng máy là upstream duy nhất tới Tomcat. Nginx nhận HTTPS, xác minh virtual host và ghi đè các header chuyển tiếp.

Connector backend:

~~~xml
<Connector
    address="127.0.0.1"
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="20000" />
~~~

Đặt Valve theo cấu trúc Host/Engine thích hợp trong `server.xml`:

~~~xml
<Valve
    className="org.apache.catalina.valves.RemoteIpValve"
    remoteIpHeader="x-forwarded-for"
    protocolHeader="x-forwarded-proto"
    protocolHeaderHttpsValue="https"
    hostHeader="x-forwarded-host"
    portHeader="x-forwarded-port"
    internalProxies="127\.0\.0\.1|::1" />
~~~

Trong mô hình này:

- Valve chỉ xử lý chuỗi proxy theo chính sách được cấu hình; `internalProxies` được giới hạn đúng loopback.
- `X-Forwarded-Proto` do Nginx ghi là `https` cho public HTTPS, giúp Tomcat diễn giải scheme/secure tương ứng.
- `X-Forwarded-Port` mang cổng public.
- `X-Forwarded-Host` cung cấp host public, cần được Nginx kiểm tra/ghi đè.
- `X-Forwarded-For` được xây dựng bởi proxy; Valve diễn giải theo IP của hop trực tiếp và các proxy tin cậy.

**Chú ý:** ví dụ này chỉ dành cho proxy trực tiếp qua loopback. Nếu Nginx chạy trên host khác, hãy cấu hình regex tin cậy cho IP/subnet **thực tế của proxy** và áp dụng firewall. Không thay bằng `.*` cho tiện: khi đó request giả mạo có thể làm sai địa chỉ client hoặc scheme.

Các tên tham số Valve cần đối chiếu với phiên bản Tomcat đang dùng; không dựa vào ví dụ như một cấu hình chung cho mọi nhánh.

## 12. Ví dụ proxy phía trước Valve: làm sạch header

Trong cùng mô hình Nginx/Tomcat trên một host, endpoint công khai HTTPS có thể khai báo:

~~~nginx
server {
    listen 443 ssl;
    server_name shop.example.com;

    ssl_certificate     /etc/nginx/tls/shop-chain.pem;
    ssl_certificate_key /etc/nginx/tls/shop.key;

    location / {
        proxy_pass http://127.0.0.1:8080;
        proxy_set_header Host shop.example.com;
        proxy_set_header X-Forwarded-Host shop.example.com;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Port 443;
        proxy_set_header X-Forwarded-For $remote_addr;
    }
}
~~~

Vì chỉ minh họa **một HTTPS virtual host**, các forwarded host/scheme/port được đặt cố định, không sử dụng header do client khai báo. `$remote_addr` phản ánh IP peer mà Nginx thấy; nếu Nginx cũng nằm sau một load balancer, giá trị này có thể là IP của load balancer và cần thiết kế chuỗi real-IP tin cậy riêng.

Cần có cấu hình Nginx từ chối host ngoài danh sách được cấp phép, certificate hợp lệ và chính sách không cho request đi vòng qua proxy đến backend. Không đặt mọi cấu hình proxy về giá trị cố định nếu thực tế đang phục vụ nhiều public host/protocol.

Nếu host/domain có thể thay đổi, proxy phải **validate host** rồi mới chuyển vào `X-Forwarded-Host`. Giá trị `$host` hoặc `$http_host` không tự chứng minh hostname thuộc danh sách cho phép.

## 13. Nhiều proxy trong chuỗi và X-Forwarded-For

Trong thực tế có thể có CDN → external load balancer → ingress → Tomcat.

~~~text
Client
  |
  v
CDN (public edge)
  |
  v
Load balancer
  |
  v
Ingress / Nginx
  |
  v
Tomcat
~~~

`X-Forwarded-For` có thể chứa một chuỗi IP. Không được mặc định rằng **IP đầu tiên bên trái** là client thật, vì các hop không tin cậy có thể đã thêm giá trị trước khi proxy ghi nhận request.

Quy trình thiết kế:

- Xác định **immediate peer** mà Tomcat trực tiếp kết nối.
- Xác định danh sách proxy nội bộ và trusted proxies theo chính sách.
- Tại trust boundary đầu tiên, ghi đè hoặc lọc các forwarded headers do client gửi.
- Tại các proxy tiếp theo, chỉ bổ sung IP và metadata theo quy tắc nhất quán đã được phê duyệt.
- Cấu hình `internalProxies`/`trustedProxies` của RemoteIpValve đúng IP thực tế, không dùng wildcard tin mọi nguồn.
- Kiểm thử cả request bình thường, chain có proxy hợp lệ và header giả mạo từ client.

Một thay đổi về topology (thêm CDN, đổi subnet ingress, NAT) có thể đòi hỏi cập nhật danh sách proxy tin cậy. Nếu không, địa chỉ trong access log và logic IP-based ACL/rate limiting có thể trở nên sai.

## 14. hostHeader, portHeader và nhiều domain

Khi một Connector phục vụ cả:

~~~text
https://shop.example.com
https://api.example.com
~~~

có thể cấu hình proxy ghi đè `X-Forwarded-Host` và `X-Forwarded-Port` theo hostname/port đã được xác minh trong từng virtual host. RemoteIpValve dùng `hostHeader` và `portHeader` để cập nhật metadata request tương ứng nếu phiên bản Tomcat hỗ trợ các tham số đó.

Đừng đồng thời hard-code:

~~~xml
proxyName="shop.example.com"
proxyPort="443"
~~~

trên **mọi** request khi cần bảo toàn tên `api.example.com`. Nếu kiến trúc thực sự chỉ có một public endpoint, override tĩnh có thể đơn giản và đáng tin cậy hơn việc đọc header động.

Cần phân biệt:

- `X-Forwarded-Host` là metadata về tên được proxy chuyển tiếp.
- HTTP `Host`/`:authority` vẫn liên quan tới định tuyến Catalina Host/virtual host.
- TLS SNI chọn chứng thư ở proxy hoặc ở Tomcat HTTPS Connector, không cùng khái niệm với `proxyName`.
- Không nên xây redirect nhạy cảm từ hostname chưa được allowlist.

Một ứng dụng multi-tenant nên có danh sách canonical host được phép tại proxy và ứng dụng, đặc biệt với link reset password hoặc OAuth redirect URI.

## 15. redirectPort và transport-guarantee: một cơ chế khác

Tomcat Connector còn có `redirectPort`. Thuộc tính này thường dùng khi security constraint yêu cầu transport bảo mật và container cần tạo redirect tới một cổng HTTPS.

Ví dụ HTTP Connector có:

~~~xml
<Connector
    port="8080"
    protocol="HTTP/1.1"
    redirectPort="8443" />
~~~

**`redirectPort` không biến cổng 8080 thành HTTPS Connector.** Nó chỉ là một tham số cho redirect trong các tình huống liên quan security constraint. Trong mô hình TLS termination tại proxy, redirect về backend `8443` có thể sai hoàn toàn nếu public endpoint là `443`.

Nếu app được truy cập công khai qua HTTPS nhưng Servlet API lại báo `isSecure() = false`, một security constraint hoặc framework có thể liên tục yêu cầu chuyển sang HTTPS, tạo vòng lặp: client đã vào HTTPS, proxy chuyển HTTP, backend lại yêu cầu HTTPS.

Giải pháp phải phản ánh topology:

- Proxy bảo đảm public request thực sự qua HTTPS.
- Backend chỉ nhận từ proxy tin cậy.
- Connector metadata tĩnh hoặc RemoteIpValve phản ánh scheme/secure công khai một cách hợp lệ.
- Chính sách redirect HTTP → HTTPS thường được thực hiện tại edge, kiểm tra Host và port.
- Thử lại `getScheme()/isSecure()` và URL `Location` trên chính luồng request đi qua LB.

**Đừng sửa vòng lặp bằng cách đặt `secure=true` cho một Connector HTTP đang mở public.** Khi đó container có thể coi request HTTP không mã hóa là request bảo mật.

## 16. request.isSecure, cookie Secure và chính sách xác thực

Một session có thể dùng cookie `JSESSIONID` và ứng dụng/framework dựa vào trạng thái transport khi quyết định cookie attributes hoặc redirect authentication. Nếu request không được nhận diện đúng là HTTPS, có thể gặp:

- Cookie session không được cấu hình Secure như chính sách mong muốn.
- Login framework hoặc CSRF protection đưa ra quyết định không nhất quán.
- Redirect URL trỏ sang `http`.
- Callback/absolute link bị hỏng.

Ứng dụng nên cấu hình cookie rõ ràng theo chính sách:

~~~xml
<session-config>
    <cookie-config>
        <http-only>true</http-only>
        <secure>true</secure>
    </cookie-config>
</session-config>
~~~

Cấu hình trên yêu cầu cookie session có cờ Secure cho ứng dụng phù hợp mô hình HTTPS. Có thể cần `SameSite` qua CookieProcessor/framework theo phiên bản và luồng đăng nhập. Cờ Secure **không mã hóa session ID** trong backend; nó là chỉ dẫn để browser gửi cookie qua HTTPS.

Nếu proxy terminate TLS rồi gửi HTTP nội bộ, phải bảo vệ hop proxy → Tomcat bằng mạng/ACL thích hợp hoặc HTTPS re-encryption/mTLS theo yêu cầu. Không coi `request.isSecure() = true` là bằng chứng hop nội bộ cũng được mã hóa.

## 17. Servlet API kiểm chứng trạng thái public và backend

Có thể tạo Servlet chẩn đoán **chỉ trong staging hoặc sau lớp xác thực nội bộ**, để thấy metadata đang được Tomcat đưa cho ứng dụng.

~~~java
package com.example.web;

import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;

@WebServlet("/internal/request-meta")
public class RequestMetaServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws IOException {
        response.setContentType("text/plain;charset=UTF-8");
        response.getWriter().println(
            "scheme=" + request.getScheme());
        response.getWriter().println(
            "secure=" + request.isSecure());
        response.getWriter().println(
            "serverName=" + request.getServerName());
        response.getWriter().println(
            "serverPort=" + request.getServerPort());
        response.getWriter().println(
            "remoteAddr=" + request.getRemoteAddr());
        response.getWriter().println(
            "localPort=" + request.getLocalPort());
        response.getWriter().println(
            "contextPath=" + request.getContextPath());
    }
}
~~~

Đoạn code dùng Jakarta Servlet, phù hợp với Tomcat 10.1 trở lên; Tomcat 9 dùng `javax.servlet`. Một endpoint như vậy **không được mở công khai trên production**, vì có thể lộ thông tin routing, mạng nội bộ và topology. Không in Cookie, Authorization hoặc session ID để debug.

Ví dụ kiểm tra khi truy cập qua public HTTPS:

~~~text
scheme=https
secure=true
serverName=shop.example.com
serverPort=443
remoteAddr=203.0.113.25
localPort=8080
contextPath=/shop
~~~

Đây là **output minh họa** khi RemoteIpValve đã nhận client IP hợp lệ. Nếu chỉ dùng override tĩnh mà chưa xử lý địa chỉ nguồn, `remoteAddr` thường là IP proxy. `203.0.113.25` thuộc dải tài liệu ví dụ, không phải địa chỉ client thật.

## 18. Bảng lựa chọn: Connector tĩnh, RemoteIpValve hay TLS trực tiếp?

| Kiến trúc | Cách cấu hình thường hợp lý | Điểm cần lưu ý |
|---|---|---|
| Một public HTTPS hostname → một backend HTTP Connector dành riêng | `proxyName`, `proxyPort`, `scheme`, `secure` cố định | Backend phải chỉ reachable từ proxy được tin cậy |
| Nhiều hostname/scheme/port tới cùng backend | RemoteIpValve và forwarded headers đã kiểm tra | Không hard-code một hostname/port cho mọi request |
| Proxy chỉ chuyển TCP/TLS passthrough | HTTPS Connector trực tiếp xử lý TLS | Tomcat dùng TLS thực, SNI/certificate thuộc Tomcat |
| Proxy terminate TLS rồi HTTPS tới Tomcat | HTTPS Connector backend và trust policy | Phân biệt metadata của public hop với backend hop |
| Ứng dụng/framework tự hỗ trợ forwarded headers | Một chiến lược ở container **hoặc** framework | Tránh xử lý trùng và bất đồng metadata |
| Mô hình chỉ một HTTP backend nội bộ, không HTTPS public | Metadata mặc định HTTP phù hợp | Không giả mạo HTTPS nếu không có TLS |

Nếu cần cả client IP thực, thường RemoteIpValve phù hợp hơn override tĩnh vì nó có cơ chế giải chuỗi proxy tin cậy. Nếu chỉ cần địa chỉ canonical và một upstream cố định, cấu hình tĩnh dễ hiểu hơn. Quyết định phải dựa trên topology và yêu cầu thay đổi hostname.

## 19. Các lỗi khi kết hợp nhiều lớp xử lý forwarded headers

Một số hệ thống có cả reverse proxy, RemoteIpValve, framework Java và Filter tự đọc `X-Forwarded-*`. Nếu mỗi lớp biến đổi một lần, có thể dẫn đến:

- Hostname được override khác nhau giữa Servlet API và framework.
- Port bị bỏ/đổi khiến redirect tới địa chỉ không tồn tại.
- Scheme bị set `https` dù ingress nhận HTTP.
- Remote IP bị chọn từ một header giả mạo.
- Cookie Secure được quyết định khác với logic login.
- Log ghi địa chỉ đã chuẩn hóa nhưng ứng dụng lại tin trực tiếp header gốc.

Nguyên tắc quản trị:

1. Mô tả rõ proxy nào đặt/ghi đè từng header.
2. Chỉ định một tầng trong Tomcat/framework chịu trách nhiệm khôi phục request metadata.
3. Tránh cùng lúc dùng Connector static overrides và RemoteIpValve dynamic cho cùng metadata nếu không có thiết kế/kiểm thử rõ ràng.
4. Dùng IP trust boundary chính xác, không cấp trust cho mọi nguồn.
5. Kiểm tra cả HTTP redirect, cookie, login callback và access logs sau thay đổi.

Không nên tự viết Servlet Filter dùng trực tiếp `request.getHeader("X-Forwarded-Proto")` rồi xem giá trị là đã xác thực. Một header có thể được client gắn tùy ý nếu proxy không loại bỏ.

## 20. Reverse proxy rewrite path không được giải bằng bốn thuộc tính

Ví dụ public URL:

~~~text
https://shop.example.com/store/products
~~~

Nhưng Nginx rewrite trước khi chuyển request tới backend:

~~~text
http://127.0.0.1:8080/products
~~~

Khi đó `proxyName`, `proxyPort`, `scheme` và `secure` chỉ xử lý **tên, cổng, scheme và cờ secure**. Chúng không khiến `request.getContextPath()` tự trở thành `/store`.

Nếu ứng dụng tạo absolute URLs dựa trên context path backend, có thể mất prefix `/store` ở redirect hoặc liên kết tài nguyên.

Giải pháp phải thuộc thiết kế routing:

- Tốt nhất dùng context path nhất quán ở proxy và Tomcat nếu phù hợp.
- Nếu cần strip/add prefix, cấu hình framework public base path hoặc hỗ trợ forwarded prefix theo cơ chế đã kiểm chứng.
- Chỉ dùng các header như `X-Forwarded-Prefix` khi proxy kiểm soát chúng và framework có hỗ trợ rõ ràng.
- Kiểm tra cả response `Location`, asset URLs, WebSocket upgrade và authentication callback.

Không giả định RemoteIpValve tự hiểu `X-Forwarded-Prefix` như một Context path mới.

## 21. Kiểm thử sau khi thay đổi Connector/proxy

Một quy trình kiểm tra cơ bản trên staging:

1. Xác nhận proxy, LB và Tomcat instance thực tế sẽ tiếp nhận request.
2. Rà soát `server.xml` và proxy config, bảo đảm backend không mở public ngoài chủ đích.
3. Chạy kiểm tra cấu hình Tomcat trước khi khởi động lại:

~~~bash
"$CATALINA_HOME/bin/catalina.sh" configtest
~~~

4. Kiểm tra Nginx config nếu dùng Nginx:

~~~bash
nginx -t
~~~

5. Gọi qua hostname và đường public thực sự:

~~~bash
curl -sS -D - -o /dev/null \
  https://shop.example.com/shop/health
~~~

6. Gọi endpoint metadata **nội bộ** được bảo vệ, xác minh `scheme`, `secure`, `serverName`, `serverPort`.
7. Thử redirect login hoặc một URL tuyệt đối sinh bởi ứng dụng; xem header `Location`.
8. Kiểm tra cookie session có `Secure`, `HttpOnly` và phạm vi `Path` theo chính sách.
9. Kiểm tra `remoteAddr`/access log nếu phải xử lý client IP; so với log proxy.
10. Thử từ các hostname/scheme/port công khai hợp lệ khác nếu có.
11. Kiểm tra trên mọi node, không chỉ một backend; áp dụng rolling change và theo dõi 4xx/5xx.

**Configtest chỉ kiểm tra một phần cú pháp/cấu hình**. Nó không chứng minh forwarded headers được xử lý an toàn, certificate public đúng, DNS chính xác hoặc redirect không lặp. Cần HTTP test qua chuỗi proxy thật.

## 22. Kiểm thử chống giả mạo forwarded headers

Trong staging đã được phép kiểm tra, thử gửi header do client tự đặt:

~~~bash
curl -i \
  -H "X-Forwarded-Proto: http" \
  -H "X-Forwarded-Host: attacker.invalid" \
  -H "X-Forwarded-Port: 12345" \
  https://shop.example.com/shop/health
~~~

Mục tiêu kiểm thử: public edge phải **bỏ qua hoặc ghi đè** các header không đáng tin. URL redirect, metadata ứng dụng hoặc email/callback không được dùng hostname `attacker.invalid` từ client.

Đây là bài test **phòng thủ trên hệ thống do bạn quản lý**, không phải bằng chứng mọi header trong request đều không độc hại. Nên kiểm tra thêm:

- Host lạ trong HTTP request có bị từ chối theo policy không?
- Có thể đi thẳng tới backend port 8080 từ mạng ngoài không?
- Có proxy nào append dữ liệu client vào `X-Forwarded-For` mà không chuẩn hóa không?
- RemoteIpValve có trust rộng hơn tập proxy được phép không?
- Framework có đọc header raw thay vì metadata đã được container chuẩn hóa không?

Nếu phát hiện host injection trong link reset password hoặc redirect, phải sửa cả edge validation lẫn cách ứng dụng tạo canonical URL.

## 23. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Hướng kiểm tra |
|---|---|---|
| Redirect tới `http://backend:8080` | Servlet API thấy backend host/scheme/port | Connector static override hoặc RemoteIpValve, proxy headers |
| Redirect HTTPS lặp vô hạn | Backend báo `isSecure=false` dù public HTTPS | `scheme`, `secure`, `X-Forwarded-Proto`, trust boundary |
| Link trong email về sai hostname | `proxyName` hard-code cho multi-domain hoặc host header sai | `getServerName`, allowlist host, public base URL |
| Link chứa `:8080` | `proxyPort`/forwarded port chưa đúng | `getServerPort`, `X-Forwarded-Port` |
| Cookie không có Secure | App/container hiểu request chưa secure hoặc chưa có cookie policy | `isSecure`, cookie-config, framework settings |
| Client IP luôn là proxy | Chỉ cấu hình 4 thuộc tính; chưa có xử lý forwarded IP | RemoteIpValve, proxy chain, access log |
| Client IP có thể bị giả mạo | Edge không làm sạch `X-Forwarded-For`, trustedProxies quá rộng | Firewall, proxy rewrite, RemoteIpValve regex |
| Sai hostname chỉ trên một node | Cấu hình Connector/proxy giữa các node lệch nhau | Inventory, deployment diff, smoke test từng node |
| Chạy HTTP public nhưng `isSecure=true` | Static metadata áp dụng sai cho request không qua HTTPS | Tách Connector, đóng backend public, kiểm tra policy |
| SSL certificate đúng nhưng HTTP route vào ứng dụng khác | SNI và HTTP Host/Catalina Host không nhất quán | SSLHostConfig/SNI, Host/Alias, proxy host policy |
| URL mất prefix `/store` | Proxy rewrite path, không liên quan 4 thuộc tính | Context path, rewrite, public base path |
| Tomcat không khởi động sau sửa XML | Thuộc tính XML sai vị trí/cú pháp hoặc port conflict | catalina configtest, startup log |
| Thay đổi `X-Forwarded-*` không có tác dụng | RemoteIpValve chưa bật, đặt sai phạm vi hoặc peer không trusted | Valve config, immediate peer IP, proxy chain |
| X-Forwarded-Proto bị đặt thành `http` sau TLS | Có nhiều proxy, upstream không bảo toàn public scheme | Header normalization tại edge, cấu hình LB/ingress |

Một sai lầm phổ biến là tăng `maxThreads`, đổi `redirectPort` hoặc bật HTTPS trực tiếp trên backend khi nguyên nhân chỉ là metadata công khai bị sai. Cần phân tích từ **TLS termination → proxy headers → trust boundary → Connector/Valve → Servlet API → URL/redirect do framework tạo**.

## 24. Thực hành tổng hợp: từ cấu hình sai tới cấu hình đúng

**Bối cảnh:** hai Tomcat instance chạy ứng dụng `/shop` sau một load balancer. Public endpoint là `https://shop.example.com`, LB giải mã TLS và chuyển HTTP đến mỗi Tomcat trên cổng 8080. Ứng dụng có `/login`, session cookie và redirect sau đăng nhập.

**Hiện tượng ban đầu:** redirect sang `http://tomcat-a.internal:8080/shop/login`, một số cookie không theo chính sách Secure, và người dùng đôi khi bị chuyển tới node khác.

Tiến hành:

1. Xác định IP/port backend và xem cổng Tomcat có bị mở trực tiếp không.
2. Ghi nhận vị trí TLS termination, tên miền public, port public và proxy chain.
3. Chọn một trong hai chiến lược metadata: **static Connector overrides** nếu tất cả traffic qua đúng một public endpoint, hoặc **RemoteIpValve** nếu cần xử lý theo request.
4. Nếu chọn static, cấu hình trên **cả hai** instance cùng `proxyName=shop.example.com`, `proxyPort=443`, `scheme=https`, `secure=true`.
5. Nếu chọn dynamic, xác minh LB ghi đè header và Valve chỉ tin IP của LB/ingress.
6. Triển khai thử trên một node staging, xem `getServerName`, `getServerPort`, `getScheme`, `isSecure`.
7. Kiểm tra login redirect, cookie `Secure`, callback URL, Host validation và access logs.
8. Thử header giả mạo ở edge, xác minh ứng dụng không chấp nhận giá trị tùy ý.
9. Kiểm tra sticky session/session store **riêng**: bốn thuộc tính Connector không tạo session replication.
10. Rollout có kiểm soát trên node còn lại, theo dõi 5xx, redirect loops, failed login, session loss và latency.
11. Nếu bản mới gây lỗi, rollback cấu hình proxy/Connector đã duyệt theo runbook.
12. Ghi lại sơ đồ trust boundary để lần nâng cấp ingress sau không tái tạo lỗi.

**Bài học quan trọng:** sửa đúng public request metadata là cần thiết, nhưng nó không thay thế cấu hình load balancing, health check, sticky sessions, failover hay session persistence. Đây là các lớp khác nhau trong kiến trúc Tomcat production.

## 25. Checklist production

- [ ] Biết rõ điểm TLS termination và từng hop proxy → Tomcat.
- [ ] Biết chính xác public hostname, scheme và port cho mỗi route.
- [ ] Không nhầm `port` thật của Connector với `proxyPort` được báo cáo.
- [ ] Không hiểu `scheme=https`/`secure=true` là mã hóa TCP backend.
- [ ] Chỉ dùng override tĩnh nếu Connector phục vụ một public identity cố định.
- [ ] Với nhiều host/port/scheme, có chiến lược forwarded headers động được kiểm chứng.
- [ ] Header `X-Forwarded-*` từ client không tin cậy được edge bỏ hoặc ghi đè.
- [ ] `internalProxies`/`trustedProxies` phản ánh đúng các hop đã tin cậy, không wildcard mở rộng.
- [ ] Backend Connector được bind/firewall, không có đường đi vòng từ Internet.
- [ ] RemoteIpValve/RemoteIpFilter/framework không xử lý trùng metadata ngoài ý muốn.
- [ ] `getScheme`, `isSecure`, `getServerName` và `getServerPort` chính xác qua public URL.
- [ ] Redirect `Location` và absolute URLs không lộ hostname/port backend.
- [ ] Cookie Secure/HttpOnly/SameSite và login callback được thử thực tế.
- [ ] Hành vi HTTP security constraint/redirectPort không tạo redirect loop.
- [ ] Các Host/Alias, DNS, SNI và public domain allowlist tương thích.
- [ ] Reverse proxy path rewrite được giải quyết riêng, không kỳ vọng `proxyName` đổi Context path.
- [ ] Session affinity/failover được kiểm thử độc lập với request metadata.
- [ ] Có test chống header spoofing và Host header injection trên staging.
- [ ] Cấu hình áp dụng nhất quán cho mọi Tomcat instance, có change log/rollback.
- [ ] Có giám sát 3xx/4xx/5xx, lỗi cookie/login, forwarding metadata và drift của proxy.

**Kết luận:** `proxyName` và `proxyPort` giúp ứng dụng thấy **tên/cổng công khai**; `scheme` và `secure` giúp ứng dụng thấy **scheme/cờ bảo mật** theo cấu hình. Chúng rất hữu ích khi một Connector backend chỉ được proxy tin cậy sử dụng cho một public endpoint cố định, nhưng không bật TLS và không khôi phục IP client. Khi có nhiều tên miền hoặc chuỗi load balancer phức tạp, hãy dùng chiến lược forwarded headers/RemoteIpValve có trust boundary rõ ràng, kiểm tra Servlet API và URL/redirect thực tế, đồng thời bảo vệ backend khỏi truy cập trực tiếp.

