# TLS kết thúc tại Tomcat hoặc tại reverse proxy

Ứng dụng Java web trên Apache Tomcat thường được công khai qua HTTPS. Nhưng **TLS handshake, chứng thư số và việc giải mã HTTPS** có thể được thực hiện ngay tại **Tomcat**, tại **reverse proxy** như Nginx/HAProxy, hoặc tại cả proxy và Tomcat trên hai kết nối TLS riêng. Việc chọn nơi kết thúc TLS (TLS termination) tác động đến bảo mật từng đoạn đường truyền, vị trí lưu private key, cấu hình Connector, cookie `JSESSIONID`, redirect, client IP và cách giám sát sản phẩm trong production.

Không có một topology tốt nhất cho mọi hệ thống. TLS trực tiếp tại Tomcat hợp lý trong một số trường hợp đơn giản; TLS tại proxy giúp gom chứng thư, điều phối nhiều ứng dụng, xử lý routing và áp bảo vệ ở tầng edge; mô hình **re-encryption** cho phép vẫn mã hóa đường truyền proxy–Tomcat khi cần. Bài học này trình bày nguyên lý, những giới hạn, ví dụ cấu hình và tiêu chí lựa chọn cho hệ thống Tomcat thực tế.

## 1. TLS termination nghĩa là gì?

HTTPS là HTTP chạy qua một kết nối TLS. TLS bảo vệ dữ liệu về tính bí mật và toàn vẹn **trong phạm vi kết nối đó**. Trong TLS handshake, hai bên thương lượng giao thức và khóa, phía máy chủ xuất trình chứng thư; client xác minh danh tính theo hostname và chuỗi CA đáng tin cậy.

**TLS termination** là điểm mà kết nối TLS cụ thể kết thúc, dữ liệu HTTP được giải mã để thành phần nhận có thể xử lý. Nếu request tiếp tục được chuyển qua một hop khác, hop đó **không tự được bảo vệ** bởi TLS của hop trước.

Ví dụ:

```text
Browser --HTTPS/TLS--> Nginx --HTTP--> Tomcat --Servlet--> App
            (mã hóa)          (không TLS)
```

Trình duyệt thấy biểu tượng khóa HTTPS nhưng Nginx → Tomcat là HTTP. Điều đó có thể chấp nhận được trong ranh giới mạng nội bộ được kiểm soát, nhưng không được coi là mã hóa end-to-end qua mọi hop.

## 2. Bốn mô hình triển khai chính

### 2.1. TLS kết thúc trực tiếp tại Tomcat

```mermaid
flowchart LR
    B[Browser] -->|HTTPS| T[Tomcat HTTPS Connector]
    T --> A[Servlet / Filter / WAR]
```

Tomcat giữ certificate và private key cho hostname, trực tiếp bắt tay TLS, rồi phân phối HTTP request tới Context. Nếu không có proxy L7, việc nhận biết `request.isSecure()` thường đơn giản hơn. Phù hợp với môi trường ít thành phần hoặc khi muốn client certificate được Tomcat xác minh trực tiếp.

### 2.2. TLS tại reverse proxy, HTTP backend

```mermaid
flowchart LR
    B[Browser] -->|HTTPS :443| P[Nginx / Edge LB]
    P -->|HTTP :8080| T[Tomcat HTTP Connector]
    T --> A[WAR]
```

Proxy giữ public certificate và giải mã HTTPS; Tomcat chỉ chạy HTTP trong mạng backend. Đây là kiểu **TLS offloading** thường gặp. Tomcat cần được cung cấp thông tin tin cậy về scheme, hostname, port và client IP của request bên ngoài.

### 2.3. TLS ở proxy và mã hóa lại tới Tomcat

```mermaid
flowchart LR
    B[Browser] -->|TLS #1| P[Reverse proxy]
    P -->|TLS #2| T[Tomcat HTTPS Connector]
    T --> A[WAR]
```

Có **hai kết nối TLS độc lập**. Proxy vẫn đọc HTTP và có thể áp WAF/routing, nhưng mở HTTPS tới Tomcat. Proxy cần **xác minh CA và hostname** của backend, không chỉ thiết lập kết nối mã hóa không xác thực.

### 2.4. TLS passthrough

```mermaid
flowchart LR
    B[Browser] -->|TLS bytes| LB[TCP/L4 Load Balancer]
    LB -->|TLS bytes chưa giải mã| T[Tomcat TLS Connector]
    T --> A[WAR]
```

Load balancer tầng 4 không kết thúc TLS và không đọc được URL path, Cookie hay HTTP header để ra quyết định routing. Một số thiết bị có thể định tuyến theo metadata của handshake như SNI nếu được hỗ trợ. Tomcat giữ khóa riêng và xác minh TLS với client.

## 3. So sánh nhanh

| Tiêu chí | TLS tại Tomcat | Proxy → HTTP | Proxy → HTTPS | TLS passthrough |
|---|---|---|---|---|
| Private key của chứng thư public | Tomcat | Proxy | Proxy | Tomcat |
| Proxy đọc request HTTP | Không có proxy L7 | Có | Có | Không |
| Client → điểm vào được mã hóa | Có | Có | Có | Có |
| Proxy → Tomcat được mã hóa | Không có hop proxy | Không | Có | TLS không bị giải mã |
| Proxy URL routing/WAF | Không áp dụng | Có | Có | Không tại L4 |
| Quản lý TLS nhiều domain | Theo Tomcat/Connector | Tập trung ở edge | Edge + chứng thư backend | Theo backend |
| Client mTLS | Tomcat có thể xác minh | Proxy xác minh | Proxy xác minh client; Tomcat xác minh peer backend riêng | Tomcat xác minh |
| Độ phức tạp vận hành | Thấp với ít ứng dụng | Vừa | Cao hơn | Theo LB/SNI và backend |

Chọn phương án dựa trên topology thực tế, chính sách bảo mật, yêu cầu giám sát, năng lực rotate certificate, hiệu năng và khả năng khôi phục sau lỗi.

## 4. Tomcat tự kết thúc TLS với HTTPS Connector

Bật TLS trực tiếp tại Tomcat bằng HTTPS Connector có `SSLEnabled="true"` và cấu hình chứng thư. Chỉ khai báo `scheme="https"` hoặc `redirectPort="8443"` **không tự bật TLS** trên một HTTP Connector.

Ví dụ `server.xml` dùng certificate và private key PEM:

```xml
<Connector port="8443"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           SSLEnabled="true"
           scheme="https"
           secure="true">
    <SSLHostConfig protocols="TLSv1.2,TLSv1.3">
        <Certificate type="RSA"
                     certificateFile="/etc/tomcat/tls/server.crt"
                     certificateKeyFile="/etc/tomcat/tls/server.key"
                     certificateChainFile="/etc/tomcat/tls/intermediates.pem" />
    </SSLHostConfig>
</Connector>
```

Giải thích:

- `port=8443` là cổng Tomcat nhận TLS; public 443 có thể được ánh xạ vào 8443 qua LB/firewall.
- `SSLEnabled=true` yêu cầu xử lý SSL/TLS thực sự ở Connector.
- `SSLHostConfig` quy định thông số TLS/host; tính khả dụng của TLS 1.3 phụ thuộc phiên bản Tomcat và JDK/TLS provider.
- `certificateFile` là certificate máy chủ; `certificateKeyFile` là private key; `certificateChainFile` mang intermediate CA theo định dạng được bản Tomcat hỗ trợ.
- `scheme`/`secure` tương ứng với tính chất HTTPS của kết nối đang nhận.

Cấu hình certificate có thể dùng PEM hoặc keystore PKCS#12/JKS theo phương thức được Tomcat hỗ trợ. Nếu đã cung cấp full chain trong file certificate theo định dạng phù hợp thì cần tránh khai báo chain trùng/khác thứ tự. Luôn tra cứu schema của **đúng phiên bản Tomcat** trước khi áp dụng các thuộc tính `SSLHostConfig` và `Certificate`.

## 5. Quản lý certificate, private key và PKCS#12

Quyền đọc private key nên giới hạn cho tài khoản chạy Tomcat hoặc nhóm được cấp quyền. Không commit private key, mật khẩu keystore hay secret trực tiếp vào repository. Với PEM key không mã hóa, hạn chế quyền file và bảo vệ host/container là đặc biệt quan trọng.

Nếu dùng PKCS#12:

```bash
openssl pkcs12 -export \
  -in server.crt \
  -inkey server.key \
  -certfile intermediates.pem \
  -out tomcat-https.p12
```

Lệnh tương tác yêu cầu export password. Không đưa password vào shell history hoặc tham số dễ bị lộ qua danh sách tiến trình. Cấu hình mật khẩu trong Tomcat phải dùng cách quản lý secret/property source **thực sự được bật** ở môi trường triển khai; không mặc định rằng cú pháp biến môi trường bất kỳ tự được Tomcat resolve.

Trước khi triển khai, kiểm tra certificate SAN đúng hostname, chain tin cậy, thời hạn, định dạng key, owner/mode của file và cách Connector nạp lại certificate mới sau khi renew.

## 6. TLS termination tại Nginx, Tomcat dùng HTTP nội bộ

Ví dụ dưới đây dành cho **Nginx và Tomcat cùng host**. Nginx xử lý HTTPS tại cổng 443; Tomcat chỉ mở HTTP ở loopback:

```nginx
server {
    listen 443 ssl;
    server_name app.example.com;

    ssl_certificate     /etc/nginx/tls/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/privkey.pem;
    ssl_protocols       TLSv1.2 TLSv1.3;

    location / {
        proxy_pass http://127.0.0.1:8080;

        proxy_set_header Host              app.example.com;
        proxy_set_header X-Forwarded-Host  app.example.com;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Port  443;
        proxy_set_header X-Forwarded-For   $remote_addr;
    }
}
```

Connector ở Tomcat:

```xml
<Connector port="8080"
           address="127.0.0.1"
           protocol="org.apache.coyote.http11.Http11NioProtocol" />
```

Các điểm đáng chú ý:

1. `address="127.0.0.1"` giới hạn port HTTP ở loopback cho ví dụ cùng máy.
2. Proxy dùng hostname public có chủ đích, không cho client tự quyết định backend Host header ngoài chính sách.
3. Proxy ghi đè thông tin `X-Forwarded-Proto`, không giữ giá trị giả mạo từ client.
4. `X-Forwarded-For: $remote_addr` phù hợp khi đây là edge nhận client trực tiếp. Nếu có CDN/LB phía trước, phải xác định lại chuỗi proxy tin cậy và IP client thực.
5. Tomcat phải được cấu hình đọc metadata từ proxy **đúng cách**; việc proxy gửi header chưa đủ.

Khi Tomcat chạy trên host/pod khác, `127.0.0.1` không còn chỉ đúng backend. Hãy dùng địa chỉ riêng phù hợp và hạn chế bằng firewall/Kubernetes NetworkPolicy; nếu mạng nội bộ nằm ngoài ranh giới tin cậy, cân nhắc TLS re-encryption.

Ví dụ Nginx chỉ minh họa TLS và forwarded headers. Hệ thống production còn cần các giới hạn request body/header, timeout, upstream keep-alive, WebSocket upgrade, logging và chính sách bảo vệ khác.

## 7. Vì sao Tomcat có thể tưởng request là HTTP?

Với proxy TLS → HTTP, Tomcat nhận kết nối TCP không mã hóa từ proxy nên nếu không có cấu hình bổ sung, Servlet có thể thấy:

```text
request.getScheme()      -> "http"
request.isSecure()       -> false
request.getServerPort()  -> 8080
request.getRemoteAddr()  -> IP proxy
```

Trong khi browser thật sự truy cập `https://app.example.com/orders` trên cổng 443.

Hậu quả:

- `sendRedirect()` hoặc link tuyệt đối có thể tạo `http://` hoặc cổng 8080.
- OAuth/OIDC/SAML callback URL có scheme, hostname hoặc port sai.
- `JSESSIONID` có thể thiếu attribute `Secure` nếu logic cookie dựa vào `request.isSecure()`.
- Access log, audit hoặc rate limit nhầm mọi client thành một IP proxy.
- Kiểm tra transport guarantee có thể tạo redirect loop.

Phải tách bạch **kết nối nội bộ Tomcat nhìn thấy** và **giao thức HTTPS công khai phía browser**, đồng thời quyết định nguồn metadata nào được tin cậy.

## 8. `RemoteIpValve`: ánh xạ metadata proxy đáng tin cậy

Tomcat có `org.apache.catalina.valves.RemoteIpValve` để xử lý client IP và thông tin protocol từ các HTTP header do proxy được tin cậy gửi tới.

Ví dụ cho proxy và Tomcat cùng host, chỉ tin địa chỉ loopback:

```xml
<Valve className="org.apache.catalina.valves.RemoteIpValve"
       remoteIpHeader="x-forwarded-for"
       protocolHeader="x-forwarded-proto"
       protocolHeaderHttpsValue="https"
       internalProxies="127\.0\.0\.1" />
```

Valve được đặt tại Engine hoặc Host thích hợp theo topology. Khi request đến từ peer đáng tin và forwarded headers được đặt đúng, Tomcat có thể trình bày `getScheme()=https`, `isSecure()=true`, public port và client IP đã được xác định phù hợp.

**Điểm bảo mật quan trọng:** không nên đặt `internalProxies` thành biểu thức quá rộng hoặc tin tất cả private addresses mà không xác định đường mạng thực tế. Nếu client có thể kết nối trực tiếp tới Connector hoặc Nginx không làm sạch forwarded headers, attacker có thể giả mạo scheme/IP. Với nhiều proxy hop, cần xem xét cả `trustedProxies`, `internalProxies` và cách proxy thêm/ghi đè danh sách IP.

Cú pháp regex/địa chỉ IPv6 và cách xử lý header có thể khác theo phiên bản. Hãy kiểm tra chính xác `RemoteIpValve` của Tomcat đang chạy thay vì copy nguyên một regex đơn giản sang nhiều môi trường.

## 9. `proxyName`, `proxyPort`, `scheme` và `secure`

Tomcat cũng cho phép gán metadata **cố định** trên Connector:

```xml
<Connector port="8080"
           protocol="HTTP/1.1"
           proxyName="app.example.com"
           proxyPort="443"
           scheme="https"
           secure="true" />
```

Mô hình này chỉ hợp lý khi Connector **chỉ** nhận request đã đi qua proxy HTTPS cố định. Nếu cùng Connector nhận cả traffic HTTP trực tiếp hoặc nhiều hostname/scheme, giá trị cố định có thể sai và gây redirect/cookie không đúng.

Đừng nhầm `secure="true"` với mã hóa thật: Connector HTTP vẫn truyền byte HTTP thuần trên đoạn backend. Thuộc tính chỉ ảnh hưởng metadata mà container cung cấp cho ứng dụng.

Khi cần xử lý đa hostname hoặc nhiều proxy, `RemoteIpValve` và chính sách proxy rõ ràng thường phù hợp hơn. Tránh cấu hình cả một số cơ chế proxy/framework rewrite mà không biết cơ chế nào có quyền ưu tiên.

## 10. Vì sao không được tin header do client tự gửi?

Client có thể tự gắn:

```http
GET /login HTTP/1.1
Host: app.example.com
X-Forwarded-Proto: https
X-Forwarded-For: 203.0.113.10
```

Các header này **không chứng minh** kết nối client đã dùng TLS hay IP nguồn là giá trị được khai báo. Nếu ứng dụng tự tin `X-Forwarded-Proto` hoặc `X-Forwarded-For` từ Internet, attacker có thể đánh lừa redirect, rate limit hoặc logic audit.

Quy trình đúng:

1. Chỉ cho proxy đáng tin truy cập Tomcat backend.
2. Ở biên proxy, **xóa hoặc ghi đè** forwarded headers do client gửi; chỉ chuyển thông tin đã xác minh.
3. Cấu hình danh sách trusted proxy tương ứng trong Tomcat.
4. Với chuỗi nhiều hop, phân biệt proxy tin cậy và untrusted addresses.
5. Cho Servlet sử dụng request metadata đã được container xử lý, tránh parse trực tiếp header một cách tùy tiện.

Cần thử giả mạo forwarded headers trên staging để xác nhận client không thể kiểm soát giá trị mà ứng dụng sử dụng làm bằng chứng bảo mật.

## 11. TLS re-encryption: mã hóa proxy → Tomcat

Nếu Nginx và Tomcat nằm trên các node khác nhau hoặc chính sách quy định mọi hop phải mã hóa, dùng HTTPS backend và **kiểm tra certificate của backend**.

```nginx
server {
    listen 443 ssl;
    server_name app.example.com;

    ssl_certificate     /etc/nginx/tls/public-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/public-key.pem;

    location / {
        proxy_pass https://tomcat.internal.example:8443;

        proxy_ssl_server_name on;
        proxy_ssl_name tomcat.internal.example;
        proxy_ssl_verify on;
        proxy_ssl_trusted_certificate /etc/nginx/tls/backend-ca.pem;

        proxy_set_header Host              app.example.com;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-For   $remote_addr;
    }
}
```

Tomcat cần HTTPS Connector phù hợp ở `8443`, chứng thư hợp lệ với hostname `tomcat.internal.example`, và proxy phải tin CA cấp chứng thư đó. Với chứng thư backend dùng private CA, thêm CA đó vào trust store của proxy, không tắt xác minh.

**Không dùng `proxy_ssl_verify off` trong production chỉ để vượt lỗi trust.** Kết nối vẫn mã hóa nhưng proxy không xác thực được đúng backend, làm suy yếu phòng chống man-in-the-middle.

TLS #1 (browser → Nginx) và TLS #2 (Nginx → Tomcat) là hai phiên riêng: certificate, cipher và authentication policy của từng hop có thể khác nhau.

## 12. Passthrough không phải re-encryption

Trong **TLS passthrough**, proxy tầng 4 chuyển TLS byte mà không giải mã HTTP. Tomcat thực hiện TLS handshake với client, có thể xác minh client certificate trực tiếp và giữ private key public.

Trong **re-encryption**, proxy kết thúc TLS client rồi mở TLS mới tới Tomcat. Proxy nhìn thấy request HTTP để route theo path, đặt WAF hoặc giới hạn request.

Các khác biệt thực tế:

- Passthrough không thể đọc cookie `JSESSIONID` hay routing dựa trên HTTP path ở proxy L4.
- Re-encryption cho phép proxy can thiệp HTTP, nhưng cần quản lý hai trust boundary.
- Passthrough không mặc định giữ IP TCP gốc: Tomcat có thể chỉ thấy địa chỉ proxy. Một số LB có PROXY protocol nhưng cần Connector hỗ trợ và cấu hình đồng bộ.
- Với nhiều domain/port, passthrough có thể dựa vào SNI khi LB hỗ trợ; không dùng điều này làm bằng chứng proxy đã giải mã HTTP.

## 13. Cookie `JSESSIONID` khi TLS kết thúc tại proxy

`JSESSIONID` là định danh để Tomcat tìm `HttpSession`. Browser không gửi toàn bộ session data trong cookie. Cookie `Secure` chỉ được browser gửi trên kênh HTTPS phù hợp với chính sách user agent.

Khi Nginx kết thúc TLS và chuyển HTTP tới Tomcat:

- Browser có thể gửi `Secure` cookie trên kết nối HTTPS tới Nginx.
- Nginx chuyển header `Cookie` tới Tomcat theo policy.
- Tomcat phải hiểu đúng HTTPS phía ngoài để tạo redirect và cookie.
- `HttpOnly` và `SameSite` vẫn cần được cấu hình và kiểm tra trên browser.
- `Path`/`Domain` phải phù hợp với public URL, đặc biệt nếu proxy thay đổi prefix.
- Logout cần vô hiệu hóa session ở server, không chỉ xóa cookie browser.

Ví dụ `WEB-INF/web.xml` cho ứng dụng chỉ được công khai qua HTTPS:

```xml
<session-config>
    <cookie-config>
        <http-only>true</http-only>
        <secure>true</secure>
    </cookie-config>
    <tracking-mode>COOKIE</tracking-mode>
</session-config>
```

Cấu hình cookie bảo vệ việc browser gửi token; **nó không mã hóa backend HTTP**. Thuộc tính `SameSite` có thể được cấu hình qua `CookieProcessor` Tomcat hoặc API/framework tương ứng tùy phiên bản, không giả định có cùng một property ở mọi bản Tomcat.

## 14. HTTP → HTTPS redirect và HSTS

Khi reverse proxy là public HTTPS endpoint, có thể chuyển hướng HTTP tại proxy:

```nginx
server {
    listen 80;
    server_name app.example.com;
    return 301 https://app.example.com$request_uri;
}
```

Không để proxy và Tomcat redirect qua lại do hiểu scheme khác nhau; nếu request gốc HTTPS nhưng Tomcat thấy backend HTTP, ứng dụng có thể lặp `Location: http://...` và proxy lại chuyển sang HTTPS.

**HSTS** yêu cầu browser ghi nhớ chỉ truy cập HTTPS sau khi nhận header trên một HTTPS response hợp lệ. Ví dụ:

```nginx
add_header Strict-Transport-Security "max-age=31536000" always;
```

Thận trọng trước khi bật `includeSubDomains` hoặc `preload` vì ảnh hưởng nhiều hostname và không thể xóa ngay policy đã được browser cache. HSTS không thay thế certificate đúng và không bảo vệ đường HTTP proxy–Tomcat.

Nếu Tomcat kết thúc TLS trực tiếp, HSTS có thể được đặt ở ứng dụng/Filter/Valve phù hợp. Tránh hai tầng gửi các HSTS header mâu thuẫn.

## 15. IP client và log qua proxy

Trong kết nối backend, `request.getRemoteAddr()` có thể là IP proxy. Nếu ứng dụng dùng nó cho rate limit, audit hoặc quyền theo mạng, cần xác định liệu container đã áp `RemoteIpValve` chưa.

```text
Client 198.51.100.50
  -> CDN 192.0.2.20
  -> Nginx 10.0.0.10
  -> Tomcat 10.0.0.15

TCP peer của Tomcat: 10.0.0.10
Client IP mong muốn: 198.51.100.50
```

Không tự lấy phần tử đầu của `X-Forwarded-For` nếu client có thể chèn header. Hãy thiết kế chuỗi proxy tin cậy và kiểm thử IP spoofing.

Proxy access log và Tomcat AccessLogValve quan sát các giai đoạn khác nhau. Dùng correlation/request ID qua các hop, giữ log IP đã được xác minh và không log toàn bộ `Cookie`, token, password hay private key.

## 16. mTLS: chứng thư client được kiểm tra ở đâu?

**Mutual TLS** yêu cầu client có certificate hợp lệ được máy chủ xác minh. Cần xác định **máy chủ** nào kiểm tra certificate:

- **TLS/mTLS tại Tomcat:** Tomcat có thể trực tiếp xác thực certificate của TLS peer client và cung cấp thông tin certificate qua cơ chế Servlet/container phù hợp.
- **TLS/mTLS tại proxy:** Nginx/LB xác thực certificate của browser. Tomcat trên kết nối HTTP backend không tự nhìn thấy certificate browser ở TLS layer.
- **TLS re-encryption với mTLS backend:** Tomcat có thể xác minh client certificate của **proxy** trên TLS #2. Certificate này không mặc nhiên là certificate browser trên TLS #1.

Nếu cần chuyển danh tính client mTLS từ proxy tới ứng dụng, phải có hợp đồng truyền identity an toàn, proxy xóa header giả mạo, backend mạng hạn chế và chính sách xác thực rõ ràng. **Không xem `X-Client-Cert` do client bất kỳ gửi là bằng chứng mTLS.**

## 17. SNI, HTTP/2 và WebSocket

**SNI (Server Name Indication)** cho phép endpoint TLS chọn certificate theo hostname mà client thông báo trong handshake. Tomcat và reverse proxy đều hỗ trợ các hình thức cấu hình certificate theo host tùy phiên bản; phải xác minh chứng thư thực sự trả về cho từng hostname.

**HTTP/2** trên HTTPS thường dùng ALPN để thương lượng protocol. Khi TLS kết thúc tại Nginx, browser có thể dùng HTTP/2 đến Nginx, nhưng proxy dùng HTTP/1.1 tới Tomcat. Mỗi hop có thể dùng giao thức khác nhau mà Servlet không nhất thiết biết chi tiết của hop trước.

Nếu TLS kết thúc tại Tomcat và muốn HTTP/2, cần Connector/UpgradeProtocol và TLS/JDK phù hợp; không chỉ chỉnh `scheme`.

**WebSocket** thường cần proxy chuyển HTTP Upgrade/Connection headers và timeout hợp lý trong chế độ HTTP/1.1. TLS termination không tự cấu hình WebSocket hoặc mọi loại streaming. Kiểm tra `wss://`, SSE và các request lâu ở topology thật.

## 18. Bảo mật đoạn HTTP nội bộ khi proxy offload TLS

Nếu chọn HTTP backend, hãy giữ ranh giới tin cậy rõ ràng:

1. Dùng loopback nếu proxy cùng host; nếu khác host, dùng private address và firewall/NetworkPolicy.
2. Không mở port HTTP Tomcat ra Internet để client bypass proxy.
3. Chỉ cho phép proxy được duyệt kết nối Connector backend.
4. Proxy loại bỏ/ghi đè header forwarded của client.
5. Cân nhắc mức độ nhạy cảm của cookie, credential và body vì chúng hiện diện ở dạng HTTP trên đoạn backend.
6. Không coi “mạng nội bộ” luôn an toàn, đặc biệt ở môi trường multi-tenant hoặc qua nhiều vùng mạng.
7. Nếu cần bảo mật dữ liệu qua toàn bộ hop, triển khai re-encryption hoặc passthrough theo threat model.

URL HTTPS phía browser **không chứng minh** toàn bộ đường truyền nội bộ đã được mã hóa.

## 19. Hiệu năng và chi phí vận hành

| Yếu tố | TLS tại Tomcat | TLS tại reverse proxy |
|---|---|---|
| CPU TLS | JVM/TLS implementation của Tomcat xử lý | Tập trung tại proxy/LB |
| Quản lý certificate | Mỗi Connector/instance | Tập trung edge; backend TLS nếu re-encrypt |
| Connection reuse | Client kết nối trực tiếp Tomcat | Proxy có thể giữ pool kết nối backend |
| Routing/WAF | Cần thêm tầng nếu muốn chính sách L7 ở edge | Có thể triển khai tại proxy |
| HTTP/2 public | Tomcat hỗ trợ và được cấu hình phù hợp | Proxy xử lý HTTP/2 public |
| Độ trễ | Ít hop hơn nếu không proxy | Có thể thêm hop, buffer hoặc queue |
| Mã hóa backend | Không có hop proxy | Tùy HTTP backend hoặc HTTPS re-encryption |

Không có quy luật “proxy TLS luôn nhanh hơn”. Kết quả phụ thuộc TLS handshake rate, session resumption, keep-alive, thuật toán mật mã, HTTP/2, kích thước request, proxy buffering và CPU/JVM tuning.

Benchmark trên topology thật với p50/p95/p99 latency, throughput, CPU, handshake failure, TLS handshake rate, số kết nối, thời gian chờ, lỗi upstream và GC. Khi proxy là điểm nghẽn mới, giảm CPU Tomcat không đồng nghĩa toàn hệ thống nhanh hơn.

## 20. Quản lý chứng thư và rotate không gián đoạn

**TLS tại Tomcat:** mọi instance phục vụ HTTPS cần certificate/private key và quy trình thay thế được kiểm soát. Cần biết liệu phiên bản/Connector có hỗ trợ reload cert theo cơ chế đang sử dụng hay phải restart Connector/instance.

**TLS tại reverse proxy:** public certificate nằm ở proxy; các Tomcat backend HTTP không cần public certificate. Nếu re-encrypt, certificate và backend CA cần quản lý riêng.

Checklist:

- Certificate còn hạn, SAN đúng hostname, chain đầy đủ.
- Private key nằm trong secret store hoặc file có quyền tối thiểu.
- Không commit key/password vào Git hoặc log.
- Có cảnh báo trước ngày hết hạn và kiểm thử auto-renew.
- Có cách phân phối cert lên mọi node và xác minh cert đang phục vụ trên **cổng thật**.
- Có quy trình rollback và tránh tải lỗi cấu hình mới lên toàn bộ fleet cùng lúc.

Chỉ thay file certificate trên disk không chắc chắn Connector đang sử dụng bản mới; hãy kiểm tra TLS handshake của từng endpoint.

## 21. Kiểm tra bằng `curl` và `openssl`

```bash
# Kiểm tra TLS và HTTP header qua endpoint công khai.
curl -Iv https://app.example.com/

# Xem certificate chain và SNI tại public endpoint.
openssl s_client \
  -connect app.example.com:443 \
  -servername app.example.com \
  -showcerts </dev/null

# Nếu Tomcat trực tiếp lắng nghe TLS trên 8443.
openssl s_client \
  -connect tomcat.internal.example:8443 \
  -servername tomcat.internal.example \
  -showcerts </dev/null
```

Cần xem certificate SAN, issuer/chain, expiration, protocol, cipher và verification status. Lệnh `openssl s_client` cơ bản **không thay thế một phép thử hostname verification đầy đủ**; tùy bản OpenSSL cần thêm tùy chọn kiểm tra hostname và CA. `curl` không tắt verify là phép thử hữu ích từ phía client.

Không dùng `curl -k` như tiêu chí nghiệm thu TLS hoặc đặt `proxy_ssl_verify off` để né lỗi trust. Các cách ấy loại bỏ kiểm tra danh tính máy chủ.

## 22. Kiểm tra metadata request trong Servlet

Trong staging, có thể tạo một Servlet chỉ dùng để kiểm tra scheme và địa chỉ sau proxy:

```java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

@WebServlet("/internal/request-info")
public class RequestInfoServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) throws IOException {
        response.setContentType("text/plain;charset=UTF-8");
        response.getWriter().println("scheme=" + request.getScheme());
        response.getWriter().println("secure=" + request.isSecure());
        response.getWriter().println("host=" + request.getServerName());
        response.getWriter().println("port=" + request.getServerPort());
        response.getWriter().println("remoteAddr=" + request.getRemoteAddr());
    }
}
```

Nếu browser đi qua HTTPS proxy đúng cấu hình, giá trị mong đợi thường là `scheme=https`, `secure=true`, hostname public và cổng 443. Địa chỉ client phải là IP được chuỗi proxy tin cậy cung cấp, **không phải IP do client tùy ý tự khai báo**.

Không expose endpoint này trong production hoặc gỡ nó sau khi kiểm thử; thông tin kết nối và địa chỉ hạ tầng có thể nhạy cảm. Với Tomcat 9/Servlet API cũ, namespace tương ứng là `javax.servlet.*` thay vì `jakarta.servlet.*`.

## 23. Troubleshooting: sự cố thường gặp

| Triệu chứng | Nguyên nhân có thể | Cần kiểm tra |
|---|---|---|
| Browser báo certificate invalid | Cert hết hạn, SAN không khớp, thiếu intermediate CA | Certificate tại **điểm TLS public** và SNI |
| Handshake HTTPS thất bại | Sai port/Connector/TLS version/cipher hoặc JDK | TLS log, listener và `openssl s_client` |
| Tomcat thấy `http` sau HTTPS proxy | Proxy header thiếu hoặc `RemoteIpValve` chưa đúng | `X-Forwarded-Proto`, trusted proxies |
| Redirect loop HTTP ↔ HTTPS | Proxy và ứng dụng hiểu scheme khác nhau | Header `Location` từng hop, `isSecure()` |
| Redirect lộ `:8080`/hostname nội bộ | Host/port metadata sai | `proxyName`, forwarded headers, absolute URLs |
| `JSESSIONID` không có `Secure` | Session cookie settings hoặc nhận thức TLS sai | `web.xml`, Servlet config, response thật |
| Browser không gửi lại cookie | Cookie Path/Domain/SameSite/Secure sai | Browser DevTools và public URL |
| Mọi client có cùng IP trong Tomcat log | `getRemoteAddr()` trả IP proxy | RemoteIpValve/AccessLogValve và proxy trust |
| Rate limit bị vượt qua header | Tin `X-Forwarded-For` giả | Strip headers và giới hạn source IP |
| Proxy trả 502 với upstream HTTPS | Certificate backend/CA/SAN/handshake sai | Proxy error log, `proxy_ssl_name` và upstream cert |
| OAuth/OIDC callback mismatch | Scheme/host/port khác public URL | Forwarded metadata, redirect URI |
| WebSocket không kết nối | Proxy thiếu Upgrade/timeout hoặc upstream policy | WebSocket config, log và thời gian chờ |
| Cert file đã đổi nhưng client thấy cert cũ | Chưa reload hoặc nhiều endpoint/node | Kết nối từng node, kiểm tra cert thực đang phục vụ |
| Security audit báo backend plaintext | TLS chỉ tại proxy, HTTP backend | Network topology và re-encryption |

Vẽ chuỗi **client → edge → proxy/LB → Connector → Context**, đánh dấu đúng nơi TLS kết thúc, nguồn certificate và nơi header/port/IP được biến đổi. Không quy tất cả lỗi HTTPS cho Tomcat nếu certificate public đang ở proxy.

## 24. Quy trình chọn topology cho production

### Bước 1: Thu thập ràng buộc

- Có bao nhiêu domain, ứng dụng và Tomcat instance?
- Có yêu cầu routing theo path/host, WAF, caching, rate limiting không?
- Đường backend có nằm trong mạng nội bộ tin cậy hay vượt qua vùng mạng khác?
- Có yêu cầu mTLS, end-to-end encryption hay compliance?
- Ai quản lý certificate, private key và cảnh báo hết hạn?
- Có WebSocket, HTTP/2, upload lớn, SSE hoặc OAuth callback không?

### Bước 2: Chọn mô hình

- **Tomcat direct TLS:** ít thành phần, chứng thư được quản lý ở Tomcat, client TLS cần đến container.
- **Proxy TLS → HTTP:** muốn routing/tập trung chứng thư, backend nằm trong ranh giới tin cậy được chấp nhận.
- **Proxy TLS → HTTPS:** muốn L7 ở edge đồng thời mã hóa và xác minh backend.
- **Passthrough:** muốn TLS/mTLS trực tiếp tại Tomcat nhưng không cần proxy đọc HTTP.

### Bước 3: Đặt ranh giới bảo vệ

Giới hạn Connector, cấu hình certificate/CA, làm sạch forwarded headers, danh sách proxy tin cậy và quyền private key. Không cho client bypass edge nếu mọi request phải qua chính sách edge.

### Bước 4: Kiểm tra end-to-end

Xác minh TLS handshake, chain, scheme, host, port, IP, `JSESSIONID`, redirect, OIDC callback, WebSocket và HTTP/2 nếu sử dụng. Kiểm thử request giả mạo `X-Forwarded-Proto`/`X-Forwarded-For`.

### Bước 5: Theo dõi và chuẩn bị rollback

Thiết lập log/metric ở proxy và Tomcat, cảnh báo cert expiry, handshake errors, 502/503/504, latency, connection pool, TLS renew failure và session loss. Có quy trình rollback cả proxy config và Tomcat Connector.

## 25. Lab: so sánh Tomcat direct TLS và Nginx offloading

1. Chuẩn bị Tomcat staging có một Servlet `/internal/request-info` như ví dụ, bảo vệ bằng mạng thử nghiệm.
2. Cấu hình HTTPS Connector Tomcat `8443` với certificate test hợp lệ cho hostname lab.
3. Gọi `curl -Iv` tới Tomcat; xác nhận chứng thư, `scheme=https` và `secure=true`.
4. Bật Nginx HTTPS `443`, chuyển tới Tomcat HTTP `8080` qua loopback.
5. Khi chưa xử lý forwarded metadata ở Tomcat, quan sát scheme/remoteAddr và ghi lại sự khác biệt với public URL.
6. Đặt Nginx forwarded headers và `RemoteIpValve` giới hạn loopback; kiểm tra scheme/host/port/IP đã được chuẩn hóa.
7. Thử giả mạo forwarded headers từ client; xác minh proxy không cho header client chi phối giá trị Tomcat tin.
8. Cấu hình một endpoint test thật sự tạo session và kiểm tra `Set-Cookie` có `Secure`/`HttpOnly`/SameSite phù hợp.
9. Nếu có lab HTTPS backend, bật Nginx `proxy_ssl_verify on`, cấu hình CA/hostname backend; xác nhận fail khi certificate backend sai.
10. Thử redirect, request lâu, WebSocket nếu ứng dụng dùng; sau đó gỡ endpoint và chứng thư test không còn cần thiết.

Không chạy bài lab trên production chứa dữ liệu người dùng thật, không dùng certificate/key production làm dữ liệu thử nghiệm và không public các endpoint chẩn đoán.

## 26. Checklist production

- Sơ đồ thể hiện chính xác TLS kết thúc ở Tomcat, proxy, cả hai hop hay passthrough.
- Không nhầm `scheme="https"`/`secure="true"` với mã hóa trên HTTP Connector.
- Chứng thư và chain đúng hostname/SAN; private key được bảo vệ.
- TLS version/cipher đáp ứng chính sách và tương thích JDK/SSL implementation.
- Rotate certificate có kiểm tra endpoint/node đang thực sự dùng cert mới.
- Connector HTTP backend chỉ cho mạng/proxy được duyệt truy cập.
- Đoạn HTTP nội bộ được đánh giá theo threat model; cần bảo vệ thêm thì bật TLS backend.
- Proxy HTTPS backend **xác minh CA/hostname**, không tắt verify.
- Forwarded headers được strip/overwrite; `RemoteIpValve` chỉ tin đúng proxy.
- `getScheme()`, `isSecure()`, serverName/serverPort và remote IP đúng public request.
- Cookie `JSESSIONID` có `Secure`/`HttpOnly` và `SameSite`/Path/Domain phù hợp.
- Redirect và HSTS không tạo loop, không lộ cổng/hostname nội bộ.
- mTLS được xác thực ở đúng TLS endpoint, không tin header client giả mạo.
- Log/trace phân biệt hop và không ghi nguyên cookie/token/secret.
- Kiểm thử WebSocket, HTTP/2, request lớn, timeout và các kịch bản lỗi nếu liên quan.
- Có quan sát hiệu năng/handshake failure và phương án rollback.

## 27. Câu hỏi tự kiểm tra

1. TLS termination là gì và vì sao HTTPS tới proxy không mã hóa tự động đoạn proxy–Tomcat?
2. Phân biệt TLS offloading, re-encryption và passthrough.
3. Tomcat cần cấu hình những gì để trực tiếp kết thúc TLS?
4. Vì sao chỉ đổi `scheme="https"` trên HTTP Connector không tạo HTTPS?
5. Tại sao Servlet có thể thấy `getScheme()=http` khi browser đang dùng HTTPS?
6. `RemoteIpValve` làm gì và tại sao `internalProxies` phải giới hạn?
7. Vì sao không được tự tin `X-Forwarded-Proto` từ client?
8. Trong re-encryption, tắt `proxy_ssl_verify` làm giảm bảo mật như thế nào?
9. Client certificate xác thực ở proxy và mTLS backend khác nhau thế nào?
10. Cookie `JSESSIONID` có `Secure` sẽ được browser gửi trong điều kiện gì?
11. Tại sao redirect loop xảy ra khi scheme bị hiểu sai giữa proxy và Tomcat?
12. HSTS có tác dụng gì và tại sao `includeSubDomains` cần thận trọng?
13. Khi certificate file mới được chép vào disk nhưng client còn thấy cert cũ, kiểm tra gì?
14. Khi nào bạn chọn Tomcat direct TLS thay vì TLS tại reverse proxy?

## 28. Kết luận

TLS có thể kết thúc tại **Tomcat HTTPS Connector**, tại **reverse proxy** rồi chuyển HTTP tới Tomcat, tại proxy rồi thiết lập **TLS mới tới Tomcat**, hoặc xuyên qua proxy tầng 4 đến backend. Mỗi phương án có ranh giới bảo mật, vị trí chứng thư và trách nhiệm vận hành riêng. Khi dùng TLS offloading, phần khó không chỉ là cấu hình certificate trên proxy mà còn là bảo vệ backend, xử lý forwarded headers tin cậy, cung cấp đúng scheme/IP cho Servlet và bảo đảm cookie, redirect, đăng nhập hoạt động đúng. Khi cần mã hóa cả proxy–Tomcat, hãy dùng TLS backend **có xác minh certificate**. Chỉ khi kiểm tra toàn bộ đường đi request, quản trị chứng thư và giám sát từng hop thì HTTPS mới vận hành an toàn và ổn định trong production.

