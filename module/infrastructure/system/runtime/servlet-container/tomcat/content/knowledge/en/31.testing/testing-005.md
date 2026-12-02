# Kiểm thử TLS, mTLS và hoạt động sau reverse proxy

Một ứng dụng Java Servlet chạy trên **Apache Tomcat** thường không nhận kết nối Internet trực tiếp. Phía trước có thể là CDN, API Gateway, ingress controller, Nginx, HAProxy hoặc load balancer. Người dùng truy cập `https://app.example.test` trong khi Tomcat phục vụ nội bộ bằng HTTP hoặc HTTPS trên một cổng khác. Nếu cần **mutual TLS (mTLS)**, một trong các chặng còn phải xác thực chứng chỉ của **phía client**, không chỉ chứng chỉ của máy chủ.

Điều này làm cho việc kiểm thử khác hẳn câu hỏi “`curl -k` có trả 200 không?”. Một HTTP 200 với TLS verification bị tắt **không chứng minh kết nối an toàn**, một chứng chỉ hợp lệ tại reverse proxy **không chứng minh hop từ proxy tới Tomcat đã được mã hóa**, và `request.isSecure()==false` ở Tomcat **không nhất thiết có nghĩa người dùng đang truy cập HTTP**. Để tìm lỗi chính xác, phải biết TLS kết thúc ở đâu, ai xác thực ai, header chuyển tiếp được tạo ở đâu, hệ thống có chặn đường truy cập bỏ qua proxy hay không và các tính năng ứng dụng (redirect, cookie, login, WebSocket, HTTP/2, access log) còn đúng sau khi đi qua nhiều tầng.

Bài học tập trung xây dựng **chiến lược kiểm thử có bằng chứng** cho Tomcat standalone và Tomcat nhúng trong Spring Boot: kiểm tra chứng chỉ, CA chain, hostname/SNI, TLS protocol và ALPN; kiểm thử mTLS ở edge hoặc giữa proxy–Tomcat; xác minh forwarding headers, RemoteIpValve và cookie/redirect behavior; thực hành với `curl`, `openssl s_client`, logs và các bài negative tests; cuối cùng lập quy trình kiểm thử staging, canary, rotation và xử lý sự cố production.

> Phạm vi: các domain `*.example.test`, địa chỉ IP nội bộ và tên file chứng chỉ trong bài đều **minh họa**. Không sử dụng chứng chỉ/private key thật trong tài liệu, không chạy các lệnh chủ động làm gián đoạn production. Syntax Nginx, Tomcat Connector/SSLHostConfig, Spring Boot và các công cụ có thể thay đổi theo phiên bản; đối chiếu đúng phiên bản JDK, Tomcat và ingress đang triển khai. Với Servlet của Tomcat 9 dùng `javax.servlet.*`; với Tomcat 10.1/11 dùng `jakarta.servlet.*`.

## 1. Phân biệt TLS, HTTPS, mTLS và reverse proxy

### 1.1. TLS xác thực những gì?

Trong HTTPS thông thường, **client** xác minh **server** bằng cách kiểm tra chứng chỉ, đường tin cậy tới CA, tên DNS trong Subject Alternative Name (SAN), tính hợp lệ theo thời gian và các chính sách xác minh liên quan. Sau handshake, dữ liệu HTTP được mã hóa và kiểm tra toàn vẹn **trên chặng TLS đó**.

Trong **mTLS**, server đồng thời yêu cầu và xác minh **client certificate** trong quá trình TLS handshake. Vì vậy, mTLS có hai chiều xác thực **trên cùng một TLS connection**:

- Client xác minh server certificate/identity.
- Server xác minh client certificate/identity qua trust anchors và chính sách tương ứng.

**mTLS không tự động là authorization.** Một client có chứng chỉ do CA tin cậy cấp chưa chắc có quyền gọi API thanh toán, đọc dữ liệu tenant khác hoặc truy cập admin. Ứng dụng vẫn cần ánh xạ identity từ chứng chỉ sang principal/role và kiểm tra quyền nghiệp vụ.

### 1.2. Reverse proxy chia đường truyền thành các hop

~~~mermaid
flowchart LR
    C[Client / browser] -->|Hop 1: HTTPS / optional mTLS| E[CDN / Nginx / Ingress]
    E -->|Hop 2: HTTP hoặc HTTPS / optional mTLS| T[Apache Tomcat]
    T --> S[Servlet / Spring Boot app]
    E --> L[(Edge access logs)]
    T --> A[(Tomcat access logs)]
~~~

**Hop 1 và Hop 2 là hai kết nối khác nhau.** Proxy có thể decrypt HTTP ở edge rồi tạo HTTP connection mới đến backend. Khi đó:

- Trình duyệt thấy HTTPS nếu Hop 1 dùng TLS hợp lệ.
- `HttpServletRequest` trong Tomcat có thể nhận scheme `http` nếu không có cơ chế forwarding đáng tin.
- Tomcat không nhận được chứng chỉ client thực sự của Hop 1 theo Servlet TLS API, trừ khi ứng dụng/edge thiết kế chuyển danh tính đã xác thực qua kênh đáng tin.
- Chứng chỉ server của Tomcat không xuất hiện trong TLS handshake giữa browser và proxy.
- Nếu Hop 2 cũng dùng TLS, Tomcat chỉ thấy **peer của Hop 2** là proxy, không phải browser.

Không kiểm thử một hop rồi kết luận các hop còn lại đã an toàn.

### 1.3. Ma trận topology cần phân biệt

| Mô hình | Client → Edge | Edge → Tomcat | Ai xác thực client certificate? | Điều cần kiểm thử |
|---|---|---|---|---|
| TLS termination cơ bản | HTTPS, server cert ở edge | HTTP trong trusted network | Không có mTLS | SAN/CA ở edge; forwarded headers; backend isolation |
| TLS re-encryption | HTTPS | HTTPS | Không có mTLS | Cả hai server cert, upstream hostname verification |
| mTLS tại edge | mTLS | HTTP/HTTPS | Edge | Truststore client CA tại edge; identity forwarding boundary |
| mTLS giữa edge–Tomcat | HTTPS | mTLS | Tomcat xác thực **proxy** | Tomcat trust proxy cert; proxy verify backend cert |
| mTLS cả hai hop | mTLS | mTLS | Edge xác thực client; Tomcat xác thực proxy | Hai trust boundaries, mapping identity, policy ở cả hai hop |
| TLS passthrough | TLS từ client tới Tomcat (proxy có thể chỉ route ở TCP/SNI) | Không có TLS termination ở L7 proxy | Tomcat nếu yêu cầu client cert | SNI/routing, Tomcat SSLHostConfig và direct TLS tests |

**mTLS tại edge và mTLS giữa edge–Tomcat bảo vệ những danh tính khác nhau.** Ở hop backend, Tomcat thường xác thực **chứng chỉ của proxy**, không phải chứng chỉ người dùng cuối. Nếu muốn Tomcat trực tiếp xác thực chứng chỉ của người dùng, phải thiết kế TLS passthrough hoặc một cơ chế identity propagation có trust/security model rõ, không chỉ bật `certificateVerification="required"` trên backend.

## 2. Những thuộc tính TLS phải hiểu trước khi viết test

### 2.1. Certificate chain và trust store

Server certificate thường được ký bởi intermediate CA; client cần xây được chain hợp lệ tới trust anchor trong CA store của nó. Khi server chỉ gửi leaf certificate nhưng thiếu intermediate cần thiết, một số client có thể vẫn hoạt động nhờ cached intermediate trong khi client khác fail.

**Kiểm thử đúng** phải thực hiện trên client sạch hoặc CA bundle có kiểm soát, không dựa vào việc trình duyệt developer đã cache intermediate. Ngoài ra:

- Chứng chỉ phải đúng thời hạn sử dụng (`notBefore`/`notAfter`).
- Tên DNS cần có trong **SAN**, không chỉ dựa vào Common Name cũ.
- Certificate chain và key phải phù hợp; không dùng private key sai với server cert.
- CA root/intermediate được tin vì chính sách; không đưa một CA bất kỳ vào truststore để “fix nhanh”.
- Certificate revocation/OCSP/CRL là chính sách riêng; không được suy “TLS library kiểm tra chain = luôn kiểm tra revocation trong mọi môi trường”.

### 2.2. Hostname verification và SNI

**SNI (Server Name Indication)** cho phép client báo hostname trong TLS handshake để server hoặc TLS proxy chọn chứng chỉ phù hợp. **Hostname verification** là bước client kiểm tra chứng chỉ đó có hợp lệ cho hostname mình định truy cập không.

Hai cơ chế liên quan nhưng không đồng nhất:

- Một TLS server có thể trả đúng certificate theo SNI nhưng certificate vẫn không thuộc trust CA hợp lệ.
- Một kết nối bằng IP có thể không gửi SNI tương đương kết nối bằng hostname.
- `curl --resolve` giúp kết nối đến IP chỉ định **vẫn giữ hostname URL** cho SNI và việc xác minh certificate.
- Kiểm thử backend qua proxy cần phân biệt `Host` HTTP header với SNI của TLS: một proxy có thể gửi HTTP Host đúng nhưng dùng SNI sai khi kết nối upstream.
- SNI routing theo hostname không tự xác thực identity của server; client còn phải xác minh SAN/CA.

### 2.3. TLS version, cipher suites và ALPN

Với JDK/Tomcat được cấu hình đúng và policy hiện đại, TLS 1.2/TLS 1.3 thường là các phiên bản đáng kiểm thử. Nhưng hỗ trợ thực tế phụ thuộc JDK provider, TLS implementation, cấu hình Connector, certificate algorithms và client.

ALPN cho phép thỏa thuận giao thức ứng dụng như `h2` hoặc `http/1.1` trong TLS handshake. **HTTP/2 tại edge không tự động đồng nghĩa Tomcat cũng dùng HTTP/2 ở hop backend.** Một Nginx frontend có thể nhận h2 từ browser nhưng proxy tới Tomcat bằng HTTP/1.1. Hãy kiểm tra ALPN ở đúng hop nếu HTTP/2 là yêu cầu.

### 2.4. TLS hợp lệ không đồng nghĩa cấu hình vận hành đúng

Một TLS handshake có thể hoàn tất nhưng:

- HTTP `Host`/context path sai nên trả `404`.
- Redirect từ Tomcat đi tới `http://`.
- Session cookie thiếu Secure hoặc có Domain/Path/SameSite sai.
- Nginx gửi header do client giả mạo và Tomcat ghi sai IP/scheme.
- WebSocket Upgrade hoặc SSE buffering hỏng.
- mTLS xác minh certificate thành công nhưng authorization mapping thiếu.
- Access logs ở proxy và Tomcat không tương quan được request ID.

Vì vậy, bộ test phải có cả **kết nối/cryptography**, **HTTP semantics**, **security boundary** và **nghiệp vụ người dùng**.

## 3. Chuẩn bị test plan và chứng cứ

Trước khi test, ghi một bảng môi trường tối thiểu:

| Thông tin | Ví dụ minh họa | Vì sao cần |
|---|---|---|
| Public URL | `https://app.example.test/orders/healthz` | Kiểm tra SAN, Host, scheme, redirect và path |
| Edge endpoint | Nginx ingress tại `edge.example.test:443` | Xác định hop 1 và certificate owner |
| Tomcat endpoint | `tomcat-backend.internal.example:8080` hoặc `:8443` | Xác định Hop 2 HTTP hay HTTPS |
| Client CA bundle | `./test-ca/public-root.pem` | Kiểm tra trust chain chủ động |
| Backend CA bundle | `./test-ca/internal-root.pem` | Kiểm tra proxy verify Tomcat |
| Client cert/key cho mTLS | `./test-ca/client-valid.crt`, `client-valid.key` | Tài khoản test được phép, không dùng prod private key |
| Tomcat version/JDK | Tomcat 10.1, JDK 17 (minh họa) | Biết Connector, JSSE, Servlet namespace |
| Proxy version | Nginx version được deploy | Kiểm tra directives/ALPN/HTTP2 support |
| Correlation ID | ID do edge tạo và overwrite | Nối logs hai hop |
| Test identity/permissions | Test subject được phép/không phép | Tách xác thực và phân quyền |

**Không dán private key hoặc secret vào ticket/chat/log.** Chứng chỉ công khai có thể phân tích, nhưng private keys phải ở secret store hoặc vùng test có quyền hạn thích hợp. Với mTLS production, ưu tiên dùng một test principal và CA chain thử nghiệm được cho phép, không copy kho khóa của người dùng thật.

### 3.1. Định nghĩa positive và negative tests

**Positive**: đúng CA, đúng hostname, chứng chỉ chưa hết hạn, client certificate hợp lệ (nếu mTLS), đúng endpoint và quyền → TLS thành công, HTTP status/response đúng.

**Negative**: CA không tin cậy, SAN sai, chứng chỉ hết hạn, thiếu client cert, client cert ký bởi CA khác, quyền bị từ chối, spoofed forwarded headers → **bị chặn ở đúng tầng**. Với lỗi handshake mTLS, có thể **không có HTTP status nào** vì giao thức HTTP chưa bắt đầu; test nên xác minh TLS failure, không ép kỳ vọng mọi trường hợp trả `401` hay `403`.

### 3.2. Những phép thử cần tách

1. Public HTTPS tới edge.
2. Client certificate auth tại edge, nếu áp dụng.
3. Proxy HTTPS tới Tomcat và backend cert verification, nếu áp dụng.
4. Proxy client certificate tới Tomcat, nếu áp dụng.
5. Header forwarding/trusted peers và direct backend bypass.
6. Servlet/Tomcat observed request attributes, redirect/cookies.
7. HTTP/2/WebSocket/SSE, load và shutdown/reconnect khi được yêu cầu.
8. Renewal, rollback, revocation policy và observability.

Một test trả 200 ở public URL **không** thay thế tám phép thử trên.

## 4. Mô hình A: TLS kết thúc tại Nginx, Tomcat nhận HTTP nội bộ

Một cấu hình Nginx đơn giản để học trust boundary:

~~~nginx
# Chỉ minh họa; certificate/key phải được mount bằng secret được quản lý.
server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate     /etc/nginx/tls/edge-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/edge-private.key;
    ssl_protocols TLSv1.2 TLSv1.3;

    location / {
        proxy_pass http://127.0.0.1:8080;
        proxy_http_version 1.1;

        # Edge ghi đè headers; không chuyển nguyên giá trị do client tự gửi.
        proxy_set_header Host              $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-Host  $host;
        proxy_set_header X-Forwarded-Port  $server_port;
        proxy_set_header X-Forwarded-For   $remote_addr;
        proxy_set_header X-Request-ID      $request_id;
    }
}
~~~

Giả định Nginx và Tomcat cùng host. Nếu khác máy hoặc Pod, dùng upstream DNS/IP được quản lý, firewall/NetworkPolicy và transport policy tương ứng. Các directives trên **không phải cấu hình Nginx production hoàn chỉnh**: cần thêm host allowlist, timeouts, body limits, access logging, upstream health, TLS/ciphers, rate limits, routing và security headers theo chính sách.

**Vì sao `X-Forwarded-For $remote_addr`?** Trong ví dụ chỉ có **một edge đáng tin đứng ngay trước Tomcat**, ta dùng peer IP mà Nginx nhìn thấy và bỏ giá trị client tự cung cấp để minh họa việc sanitize. Nếu Nginx còn đứng sau một LB/CDN đáng tin, cần cấu hình `real_ip`/trusted proxy chain đúng để lấy client IP thật từ hop hợp lệ trước khi forward. Không copy cách này để kết luận luôn có client IP thật trong hệ thống nhiều proxy.

### 4.1. Tomcat backend phải được bảo vệ khỏi bypass

Nếu Tomcat HTTP `:8080` public, một client độc hại có thể:

- Gọi trực tiếp backend, bỏ qua TLS của Nginx.
- Gửi `X-Forwarded-Proto: https` hoặc `X-Forwarded-For` giả.
- Bypass giới hạn body/rate limit/auth kiểm soát tại edge.
- Tấn công những endpoints không được proxy route bình thường.

**Cần firewall, bind interface, security groups hoặc NetworkPolicy** bảo đảm chỉ các proxy/backends được phép mới kết nối tới Tomcat. Nếu môi trường cần mã hóa cả traffic nội bộ, chọn HTTPS/mTLS cho hop backend thay vì HTTP. Không dùng trust-on-header để thay network isolation.

### 4.2. Spring Boot forwarding headers

Với embedded Tomcat trong Spring Boot Servlet stack, có cấu hình forwarding như:

~~~properties
# Chỉ bật sau khi xác định rõ trusted proxy.
server.forward-headers-strategy=native

# Ví dụ tách ứng dụng dưới context /orders.
server.servlet.context-path=/orders
~~~

`native` thường cho phép web server xử lý các forwarded headers bằng cơ chế container phù hợp (ví dụ RemoteIpValve ở Tomcat). Có thể có chiến lược `framework` xử lý ở tầng Spring. **Không cấu hình đồng thời nhiều cơ chế xử lý cùng header** nếu chưa kiểm thử; double transformation có thể gây redirect loop và sai client IP.

### 4.3. Tomcat standalone với RemoteIpValve

Tomcat có `org.apache.catalina.valves.RemoteIpValve` để xử lý thông tin IP/scheme gốc khi request đến qua proxy. Một cấu hình minh họa:

~~~xml
<Engine name="Catalina" defaultHost="localhost">
    <Valve className="org.apache.catalina.valves.RemoteIpValve"
           remoteIpHeader="x-forwarded-for"
           protocolHeader="x-forwarded-proto"
           protocolHeaderHttpsValue="https"
           hostHeader="x-forwarded-host"
           portHeader="x-forwarded-port"
           internalProxies="127\.0\.0\.1|::1" />
    <Host name="localhost" appBase="webapps"
          unpackWARs="true" autoDeploy="false" />
</Engine>
~~~

**Chỉ là đoạn minh họa Engine/Valve, không phải toàn bộ `server.xml`.** Giá trị `internalProxies` là regex Java áp dụng cho địa chỉ proxy nhìn thấy; ở topology thật, danh sách trusted/internal peers phải phản ánh chính xác mạng, IPv4/IPv6, các hop và quy định security. Đừng đặt regex `.*` để tin mọi nguồn. Nếu nginx ở Pod IP thay đổi, phải dùng cơ chế mạng/trust được quản lý, tránh cho phép toàn Internet.

`RemoteIpValve` có logic riêng cho proxies đáng tin và chuỗi `X-Forwarded-For`, khác với chỉ lấy header và tự parse bằng `String.split(",")`. Theo dõi bản Tomcat/Boot và cách proxy chuẩn hóa header, không nhân đôi Valve trong Tomcat standalone và Spring Boot embedded context.

### 4.4. Không nhầm `scheme="https" secure="true"` với TLS thực

Một số Connector nội bộ có thể được cấu hình `scheme="https" secure="true"` khi Tomcat nằm sau TLS-terminating proxy. Hai thuộc tính này chỉ định metadata mà Servlet nhìn thấy; **chúng không bật TLS encryption trên đường proxy→Tomcat**.

Ngược lại, TLS trên Connector thật sự cần cấu hình `SSLEnabled`, SSLHostConfig, certificate/key material và các TLS settings khác. Test phải phân biệt **HTTP metadata** với **bytes trên đường truyền**; một `request.isSecure()` true không chứng minh Hop 2 được mã hóa.

## 5. Mô hình B: HTTPS/mTLS trực tiếp trên Tomcat

Khi Tomcat là TLS endpoint (public trong mạng phù hợp hoặc backend nhận HTTPS từ proxy), Tomcat Connector cần cấu hình SSLHostConfig và certificate.

Ví dụ minh họa với NIO HTTP Connector và keystore PKCS#12:

~~~xml
<Connector port="8443"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           SSLEnabled="true"
           scheme="https"
           secure="true">
    <SSLHostConfig protocols="TLSv1.2,TLSv1.3">
        <Certificate certificateKeystoreFile="conf/backend-server.p12"
                     certificateKeystorePassword="REPLACE_FROM_SECRET"
                     certificateKeystoreType="PKCS12"
                     type="RSA" />
    </SSLHostConfig>
</Connector>
~~~

**Không copy mật khẩu placeholder vào production.** Quản lý keystore/truststore password qua secret mechanism có hỗ trợ của runtime, giới hạn file permissions và rotation. `type="RSA"` chỉ phù hợp chứng chỉ RSA trong ví dụ; nếu dùng EC/ECDSA, cần điều chỉnh theo khóa và Tomcat TLS implementation. Cú pháp/cấu hình giữa JSSE/OpenSSL hoặc Tomcat major có khác biệt; cần xác minh startup logs của SSLHostConfig thực tế.

### 5.1. Bật mTLS yêu cầu chứng chỉ client trên Connector

Khi **Tomcat trực tiếp xác thực peer TLS certificate**, SSLHostConfig có cấu hình client certificate verification/truststore, ví dụ:

~~~xml
<Connector port="8443"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           SSLEnabled="true"
           scheme="https"
           secure="true">
    <SSLHostConfig protocols="TLSv1.2,TLSv1.3"
                   certificateVerification="required"
                   truststoreFile="conf/trusted-client-cas.p12"
                   truststorePassword="REPLACE_FROM_SECRET"
                   truststoreType="PKCS12">
        <Certificate certificateKeystoreFile="conf/backend-server.p12"
                     certificateKeystorePassword="REPLACE_FROM_SECRET"
                     certificateKeystoreType="PKCS12"
                     type="RSA" />
    </SSLHostConfig>
</Connector>
~~~

Ý nghĩa:

- Tomcat gửi server certificate để peer TLS xác thực server.
- `certificateVerification="required"` yêu cầu client certificate và thực hiện xác minh theo trust anchors/chính sách TLS tương ứng.
- `truststoreFile` chứa CA đáng tin để xác minh **peer certificate**. Truststore khác với server keystore.
- Một client thiếu chứng chỉ hoặc gửi chain không hợp lệ thường bị lỗi TLS handshake; không kỳ vọng `401` của Servlet trong mọi trường hợp.
- Nếu hop này là proxy→Tomcat, **proxy là TLS client** và certificate Tomcat xác minh là **chứng chỉ của proxy**.

**Chỉ chấp nhận client certificate ở tầng TLS không tự đặt quyền truy cập nghiệp vụ.** Muốn dùng `CLIENT-CERT` authentication của Servlet, cần cấu hình container Realm/login configuration và identity mapping tương ứng. Muốn app tự map certificate, phải có chính sách principal, issuer/SAN và authorization; không chỉ lấy subject DN rồi mặc định có quyền admin.

### 5.2. Tomcat có phải luôn xác thực revocation?

Không. Việc certificate chain hợp lệ **không có nghĩa mọi triển khai mặc định đều kiểm tra CRL/OCSP**. Revocation checking phụ thuộc TLS provider, Tomcat SSLHostConfig settings, trust policies và dịch vụ OCSP/CRL có sẵn. Nếu mTLS là yếu tố bảo mật bắt buộc, test phải có kế hoạch cho certificate bị revoke, CA rotation và cache/retry behavior, thay vì giả định `certificateVerification="required"` đã bao trọn mọi quy tắc danh tính.

### 5.3. Servlet nhìn thấy client certificate nào?

Khi Tomcat trực tiếp terminate mTLS và yêu cầu client certificate, với Jakarta Servlet có thể truy cập certificate chain theo request attribute chuẩn tương ứng, ví dụ:

~~~java
var chain = (java.security.cert.X509Certificate[])
        request.getAttribute("jakarta.servlet.request.X509Certificate");
~~~

Với Tomcat 9/Javax Servlet dùng tên attribute tương ứng `javax.servlet.request.X509Certificate`. Nhưng:

- Attribute thường đại diện **chứng chỉ của TLS peer mà Tomcat trực tiếp xác thực**.
- Nếu TLS chỉ terminate tại Nginx rồi proxy HTTP tới Tomcat, attribute này **không tự chứa** certificate trình duyệt.
- Nếu Nginx terminate client mTLS và mở mTLS mới tới backend, certificate ở Tomcat là **certificate proxy**, không phải browser cert.
- Không trực tiếp đọc header do client gửi như `X-Client-Cert` rồi coi nó tương đương một TLS peer certificate đã xác minh.
- Chỉ log metadata đã được phép; không xuất whole certificate/key hoặc personal details ra access log rộng rãi.

## 6. Mô hình C: mTLS ở reverse proxy cho user/client devices

Khi Nginx là TLS endpoint public, có thể yêu cầu chứng chỉ client tại edge:

~~~nginx
server {
    listen 443 ssl;
    server_name api.example.test;

    ssl_certificate     /etc/nginx/tls/edge-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/edge-private.key;

    # CA tin cậy dùng để xác thực client certificates.
    ssl_client_certificate /etc/nginx/tls/trusted-client-ca.pem;
    ssl_verify_client on;
    ssl_verify_depth 2;

    location / {
        proxy_pass http://127.0.0.1:8080;
        proxy_set_header Host              $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For   $remote_addr;

        # Chỉ edge được phép sinh ra các headers danh tính này.
        proxy_set_header X-MTLS-Verified   $ssl_client_verify;
        proxy_set_header X-MTLS-Subject    $ssl_client_s_dn;
    }
}
~~~

Cấu hình chỉ minh họa và phải bổ sung network isolation/identity policy. Với `ssl_verify_client on`, Nginx yêu cầu certificate ở TLS handshake. `$ssl_client_verify` chứa kết quả xác minh ở proxy; nếu proxy từ chối handshake/client không hợp lệ, backend không nên nhận request.

**Không đưa nguyên private key của client lên server.** Client giữ private key của mình; proxy chỉ nhận client certificate và bằng chứng sở hữu key qua TLS handshake. `ssl_client_certificate` là CA bundle dùng để xác minh client, không phải key của client.

### 6.1. Identity forwarding phải là một hợp đồng bảo mật riêng

Header `X-MTLS-Subject` hoặc `X-MTLS-Verified` chỉ an toàn khi:

1. Proxy **xóa/ghi đè** mọi bản sao do client tự gửi.
2. Tomcat chỉ nhận request từ proxy đáng tin, hoặc hop backend được bảo vệ bằng authenticated mTLS.
3. Ứng dụng chỉ đọc identity header từ đường ingress được ủy quyền, không tin request trực tiếp.
4. Subject DN/serial/SAN được canonicalize và map sang identity/role qua allowlist/policy.
5. Chứng chỉ còn hiệu lực và revocation policy được thực thi tại điểm TLS termination.
6. Có auditing về CA/truststore version, client identity, authorization decision và key rotation.

**Đừng chọn một Subject DN chung và coi mọi chứng chỉ cùng CN là cùng quyền.** CN có thể trùng, format DN thay đổi, encoding có nhiều biểu diễn; nên ánh xạ dựa trên định danh được cấp có kiểm soát (chẳng hạn SAN hoặc một registry ánh xạ issuer/subject/serial theo policy) và RBAC/ABAC. Một header subject là **assertion từ proxy** về kết quả TLS đã được verify; nó không tự là bằng chứng cryptographic tại Tomcat.

### 6.2. Test bypass bằng request trực tiếp

Một negative test trên **môi trường thử nghiệm được phép**:

~~~bash
# Bypass thử nghiệm qua backend nội bộ chỉ khi có quyền và mạng cho phép.
curl -i http://127.0.0.1:8080/secure-resource \
  -H 'X-MTLS-Verified: SUCCESS' \
  -H 'X-MTLS-Subject: CN=admin'
~~~

Nếu backend chấp nhận header này và cấp quyền admin, hệ thống có **authentication bypass**. Hành vi đúng là backend **không được truy cập trực tiếp** từ client không tin cậy hoặc application/middleware không tin header khi hop chưa được xác thực; request phải bị chặn ở network/auth layer.

Không dùng test này để tìm/khai thác backend của bên thứ ba. Trong production nên có kiểm chứng từ network/security policy và có thể chạy simulation ở staging thay vì mở cổng backend công khai.

## 7. Mô hình D: proxy→Tomcat HTTPS và mTLS ở backend

Khi policy yêu cầu mã hóa và xác thực backend, Nginx có thể tạo kết nối HTTPS tới Tomcat và xác minh certificate backend. Nếu bật mTLS ở backend, Nginx đồng thời cung cấp một client certificate của **proxy** cho Tomcat.

Ví dụ upstream Nginx (một proxy, một backend):

~~~nginx
upstream tomcat_backend {
    server 10.10.0.20:8443;
}

server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate     /etc/nginx/tls/edge-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/edge-private.key;

    location / {
        proxy_pass https://tomcat_backend;
        proxy_http_version 1.1;

        # Xác thực server certificate của Tomcat.
        proxy_ssl_server_name on;
        proxy_ssl_name tomcat-backend.internal.example;
        proxy_ssl_trusted_certificate /etc/nginx/tls/internal-server-ca.pem;
        proxy_ssl_verify on;
        proxy_ssl_verify_depth 2;

        # Chứng chỉ Nginx sử dụng để xác thực với Tomcat (mTLS hop 2).
        proxy_ssl_certificate /etc/nginx/tls/proxy-client.crt;
        proxy_ssl_certificate_key /etc/nginx/tls/proxy-client.key;

        proxy_set_header Host              $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For   $remote_addr;
    }
}
~~~

Yêu cầu tương ứng:

- Tomcat `:8443` phục vụ server cert có SAN bao gồm `tomcat-backend.internal.example`, được ký bởi CA trong `internal-server-ca.pem`.
- Nếu Tomcat mTLS `certificateVerification="required"`, truststore Tomcat phải tin CA cấp **`proxy-client.crt`**, không tự động tin mọi Internet client cert.
- Private key `proxy-client.key` phải được bảo vệ như secret, chỉ mount vào proxy với quyền tối thiểu.
- Nginx `proxy_ssl_verify on` là bước thiết yếu: nếu tắt, Hop 2 được mã hóa nhưng proxy có thể không xác thực đúng server.
- `proxy_ssl_name` chỉ rõ hostname TLS cần verify/SNI; không nhầm hostname public trong HTTP `Host` với tên server cert của Tomcat.
- Khi backend IP/DNS thay đổi, cert SAN và DNS/Service routing cần tiếp tục khớp theo cơ chế có kiểm soát.

**Không cấu hình `proxy_ssl_verify off` như bản sửa production cho lỗi SAN/CA.** Đó là bỏ kiểm tra danh tính backend, có thể làm tăng nguy cơ man-in-the-middle. Sửa chain, SAN, SNI, truststore và clock/renewal thay vì tắt xác minh.

### 7.1. Hai bộ chứng chỉ của hai chặng phục vụ vai trò khác nhau

~~~mermaid
flowchart TD
    B[Browser/Client] -->|Verify edge server cert| E[Nginx edge]
    E -->|Present proxy-client cert| T[Tomcat TLS Connector]
    E -->|Verify Tomcat backend server cert| T
    C1[(Public/server CA trust)] -.-> B
    C2[(Internal backend CA)] -.-> E
    C3[(Trusted proxy-client CA)] -.-> T
~~~

Nếu mTLS cũng diễn ra ở Hop 1, Nginx còn cần **client-CA truststore khác** để xác thực browser/device. Không mặc định cùng một CA được dùng cho cả browser clients, reverse proxy clients và backend servers. Việc phân tách trust roots theo mục đích giảm phạm vi cấp quyền nếu một CA hoặc private key gặp sự cố.

### 7.2. TLS passthrough khác TLS termination

Nếu network proxy hoạt động ở TCP layer và chuyển TLS trực tiếp tới Tomcat mà không giải mã, Tomcat có thể nhận cert browser thật. Nhưng proxy TCP passthrough không thể áp dụng các thao tác HTTP L7 giống một TLS-terminating Nginx `http { location ... }`: route theo path, đặt `X-Forwarded-*` HTTP headers hoặc inspect HTTP body đều không khả thi nếu proxy không decrypt.

Một thiết kế TLS passthrough cần kiểm tra SNI routing, L4 load balancing, certificate SAN và Tomcat mTLS trực tiếp. Đừng copy nguyên proxy HTTP config vào một TCP passthrough topology.

## 8. Bộ công cụ kiểm thử: dùng đúng mục đích

Bốn nguồn bằng chứng thường bổ sung cho nhau:

| Công cụ | Phạm vi kiểm chứng | Không nên kết luận |
|---|---|---|
| `curl` | TLS verification mặc định, HTTP status, headers, redirects, client cert, timing | HTTP 200 chứng minh toàn bộ mTLS/authorization của các hop |
| `openssl s_client` | TLS handshake, peer cert chain, SAN/hostname khi yêu cầu verify, SNI, ALPN, protocols | Handshake thành công nghĩa là endpoint nghiệp vụ hoạt động |
| Tomcat/Nginx logs | Lỗi certificate/handshake, upstream failures, HTTP status, request ID | Một dòng log ở edge đã quan sát toàn bộ backend |
| App diagnostics/metrics | `isSecure()`, scheme/port/remote IP, cookies, authorization, latencies | Metadata ứng dụng chứng minh TLS mã hóa tại mọi hop |
| Network policy/controlled connectivity | Client có bypass được edge hay không | Chặn cổng backend tự động đảm bảo CA/identity đúng |

Trước khi chạy, kiểm tra thời gian hệ thống của client/proxy/backend, DNS, certificate files và trust bundle. Một lỗi do clock lệch hoặc proxy dùng hostname khác có thể trông giống lỗi ứng dụng nếu chỉ xem HTTP status.

### 8.1. Test public HTTPS với curl

Giả sử public endpoint dùng CA thử nghiệm:

~~~bash
# Bật xác minh CA và hostname bình thường, không dùng -k.
curl --fail-with-body --show-error -i \
  --cacert ./test-ca/public-root.pem \
  https://app.example.test/orders/healthz
~~~

Kỳ vọng gồm:

- TLS handshake thành công với chain đáng tin và SAN khớp `app.example.test`.
- HTTP status theo hợp đồng (ví dụ `200` cho health endpoint có sẵn).
- Response không chứa stack trace/secrets.
- Nếu có `Location` và `Set-Cookie`, giá trị phản ánh HTTPS/host/path đúng.
- Request ID có thể tìm trong edge/Tomcat logs theo cơ chế của hệ thống.

**Lưu ý `--fail-with-body`:** các bản curl cũ có thể không hỗ trợ; khi đó dùng `-i`/`--write-out '%{http_code}'` và kiểm tra status theo cách tương thích. Đừng dựa vào error code của curl duy nhất: một server có thể trả HTTP `404` sau khi TLS hoàn toàn đúng, và một ứng dụng có thể trả HTTP `200` dù không thực hiện authorization phù hợp.

### 8.2. Test SNI/hostname trong khi cố định địa chỉ IP

Khi DNS hoặc LB routing đang được thử, dùng:

~~~bash
# 203.0.113.10 là IP ví dụ dùng trong tài liệu, không phải server thật.
curl -v --cacert ./test-ca/public-root.pem \
  --resolve app.example.test:443:203.0.113.10 \
  https://app.example.test/orders/healthz
~~~

`--resolve` chỉ định đích IP cho hostname/port; URL vẫn là `https://app.example.test` nên SNI và hostname verification bám theo tên đúng. Cách này khác với việc gọi `https://203.0.113.10` rồi đặt `Host: app.example.test`: HTTP `Host` không tự thay hostname kiểm tra của TLS.

Không nhầm lệnh thử của ví dụ với quyền scan địa chỉ không thuộc sở hữu. Chỉ dùng IP thực do team vận hành cung cấp và trong phạm vi test được phép.

### 8.3. Dùng OpenSSL để nhìn handshake và chứng chỉ

~~~bash
openssl s_client \
  -connect app.example.test:443 \
  -servername app.example.test \
  -verify_hostname app.example.test \
  -verify_return_error \
  -CAfile ./test-ca/public-root.pem \
  -showcerts \
  -alpn h2,http/1.1 \
  </dev/null
~~~

Đọc các trường:

- Certificate subject/issuer, chain mà peer gửi và quá trình verify.
- `Verify return code: 0 (ok)` khi certificate validation thành công trong trường hợp cụ thể.
- TLS version, cipher suite và ALPN protocol được thương lượng.
- Nếu lỗi hostname/CA/expiration, OpenSSL thông báo chứng cứ ở giai đoạn handshake/verify.
- SNI `-servername` quyết định edge chọn certificate nào khi có nhiều virtual hosts.

Một số OpenSSL versions có output/option differences; `-verify_hostname` và `-verify_return_error` nên được dùng khi phiên bản hỗ trợ. Không chỉ grep `CONNECTED` rồi kết luận an toàn: TLS handshake có thể kết nối TCP nhưng verification thất bại, hoặc tool tiếp tục kết nối dù không bật chế độ fail on verify error.

### 8.4. Đọc ngày hết hạn và SAN của certificate file

~~~bash
# Chỉ đọc public certificate của môi trường thử.
openssl x509 -in ./test-ca/edge-fullchain-leaf.crt \
  -noout -subject -issuer -dates -ext subjectAltName
~~~

Kiểm tra SAN có chứa hostname cần dùng và notAfter chưa quá hạn. Bản fullchain có thể chứa leaf + intermediates; một lệnh `openssl x509` thường xử lý chứng chỉ đầu tiên, nên phải kiểm tra **cả chain** bằng công cụ phù hợp, không chỉ một file mà giả định mọi intermediate hợp lệ. Kế hoạch rotation phải tính certificate của **cả hai hop** và client certs dùng cho mTLS.

### 8.5. Test TLS 1.2 và TLS 1.3 riêng

Với chính sách cho phép TLS 1.2/1.3 và client hỗ trợ:

~~~bash
openssl s_client -connect app.example.test:443 \
  -servername app.example.test \
  -tls1_2 \
  -verify_hostname app.example.test \
  -verify_return_error \
  -CAfile ./test-ca/public-root.pem </dev/null

openssl s_client -connect app.example.test:443 \
  -servername app.example.test \
  -tls1_3 \
  -verify_hostname app.example.test \
  -verify_return_error \
  -CAfile ./test-ca/public-root.pem </dev/null
~~~

Kỳ vọng TLS versions được tổ chức cho phép hoạt động, những protocol versions bị cấm **không được thỏa thuận**. Không tuyên bố TLS 1.3 là bắt buộc cho mọi client nếu chính sách vẫn cần TLS 1.2. Một handshake fail ở một phiên bản có thể do client OpenSSL/JDK không hỗ trợ hoặc cipher/cert constraints, không tự chứng minh server “chặn đúng” cho toàn bộ hệ thống.

### 8.6. Kiểm tra HTTP/2 negotiation ở edge

~~~bash
curl --http2 -v \
  --cacert ./test-ca/public-root.pem \
  https://app.example.test/orders/healthz
~~~

Kiểm tra output của curl/libcurl có hỗ trợ HTTP/2 và giao thức được thương lượng thực tế. `--http2` có thể có hành vi khác theo bản build của curl; nếu client được build không có HTTP/2, test này không có ý nghĩa. Có thể kiểm tra ALPN bằng OpenSSL `-alpn h2,http/1.1` như ở mục 8.3.

**HTTP/2 ở browser/edge không đòi HTTP/2 ở Tomcat backend** nếu proxy đã terminate L7 và tạo HTTP/1.1 connection mới. Không dùng lỗi HTTP/2 ở edge để vội sửa Tomcat Connector mà chưa xem ingress config.

## 9. Kiểm thử mTLS: đúng certificate và những trường hợp phải từ chối

### 9.1. Positive: client certificate hợp lệ tại edge

Với Nginx yêu cầu mTLS từ `client→proxy`:

~~~bash
curl -v --fail-with-body \
  --cacert ./test-ca/public-root.pem \
  --cert ./test-ca/client-valid.crt \
  --key ./test-ca/client-valid.key \
  https://api.example.test/orders/secure-resource
~~~

Bài test cần xác nhận hai lớp:

1. **TLS:** Edge chứng thực chứng chỉ client từ đúng CA, client chứng thực certificate server.
2. **HTTP/application:** Principal/test identity này có quyền gọi route `/orders/secure-resource` và response đúng.

`--cert`/`--key` cung cấp client certificate/private key ở bên thực hiện TLS handshake (ở đây là curl/browser). Không cấu hình `--cacert` thay cho `--cert`: `--cacert` là CA **client tin để kiểm tra server**, còn `--cert` là certificate **client trình cho server**.

### 9.2. Negative: thiếu client certificate

~~~bash
curl -v --cacert ./test-ca/public-root.pem \
  https://api.example.test/orders/secure-resource
~~~

Với `ssl_verify_client on` ở Nginx, request phải bị chặn tại edge. Tùy TLS version, client, Nginx và cấu hình error pages, có thể là **TLS alert/handshake failure** hoặc edge HTTP error response. Không viết test assert cứng rằng mọi trường hợp thiếu cert bắt buộc trả HTTP `401` — đôi khi HTTP chưa bắt đầu.

### 9.3. Negative: certificate do CA khác ký

~~~bash
curl -v --cacert ./test-ca/public-root.pem \
  --cert ./test-ca/client-untrusted.crt \
  --key ./test-ca/client-untrusted.key \
  https://api.example.test/orders/secure-resource
~~~

Kỳ vọng proxy/Tomcat không chấp nhận client identity này, trừ khi CA đó **cố ý** thuộc trust bundle theo policy. Bài test nên có dữ liệu CA thử nghiệm được thiết kế rõ, không dùng ngẫu nhiên một chứng chỉ production không thuộc quyền.

### 9.4. Negative: đúng CA nhưng không có quyền nghiệp vụ

Có certificate hợp lệ không đồng nghĩa có quyền:

~~~bash
curl -i --cacert ./test-ca/public-root.pem \
  --cert ./test-ca/client-low-privilege.crt \
  --key ./test-ca/client-low-privilege.key \
  https://api.example.test/orders/admin
~~~

Kỳ vọng handshake mTLS thành công nhưng **authorization** trả một phản hồi từ chối phù hợp (thường HTTP `403` khi đã xác thực nhưng không có quyền). Nếu certificate hợp lệ cho mTLS mà không được map vào principal, ứng dụng có thể chọn kết quả authentication khác theo framework. Phải tách test case **TLS identity** khỏi test case **RBAC/ABAC policy**.

### 9.5. Negative: expired, not-yet-valid, revoked và sai usage

Một bộ test bảo mật có thể có certificates được cấp cho staging với các thuộc tính:

- `notAfter` đã qua hoặc `notBefore` ở tương lai.
- Chain do untrusted CA ký.
- KeyUsage/ExtendedKeyUsage không phù hợp chính sách clientAuth khi yêu cầu.
- Certificate bị revoke trong hệ thống có CRL/OCSP policy đã bật.
- Certificate của danh tính đã mất quyền, dù chứng chỉ chưa hết hạn.

Cần biết **điểm nào áp dụng policy**. Không tự kỳ vọng cert bị revoke luôn fail nếu hệ thống chưa cấu hình revocation checking; đó có thể là lỗ hổng chính sách cần xử lý. Ghi rõ kết quả mong muốn của revocation test theo implementation và yêu cầu tổ chức.

### 9.6. Positive/negative mTLS ở hop proxy→Tomcat

Đây là **một bộ test khác**, không thay bằng `curl` đến URL public.

Nếu có một môi trường mạng nội bộ được phép truy cập Tomcat test endpoint trực tiếp:

~~~bash
# Xác thực server của Tomcat và trình cert của proxy-like test client.
curl -v --fail-with-body \
  --cacert ./test-ca/internal-server-ca.pem \
  --resolve tomcat-backend.internal.example:8443:10.10.0.20 \
  --cert ./test-ca/proxy-client-valid.crt \
  --key ./test-ca/proxy-client-valid.key \
  https://tomcat-backend.internal.example:8443/healthz
~~~

Kỳ vọng certificate của Tomcat được client verify theo SAN/CA, và Tomcat xác thực client cert được phép. Sau đó thử **không có `--cert`** và với `proxy-client-untrusted.crt` để xác nhận Tomcat từ chối theo TLS policy.

Nhưng để kiểm chứng **end-to-end proxy setup**, còn phải thử qua Nginx và xác nhận Nginx thực sự bật `proxy_ssl_verify on`, dùng CA bundle đúng, cung cấp cert client đúng và không fallback sang HTTP không bảo vệ. Chỉ kiểm chứng direct curl tới backend chưa chứng minh Nginx đã được cấu hình đúng.

## 10. Test sai hostname, CA, SNI và đường đi bảo mật

### 10.1. Sai hostname: không dùng `--insecure` để “đạt test”

Nếu certificate được cấp cho `app.example.test`, client gọi `https://other.example.test` sẽ bị từ chối hostname verification, trừ khi cert SAN cũng có tên đó.

Một bài test thực tế cần định tuyến tới cùng edge IP nhưng dùng **URL hostname khác** (được phép trong staging). Kiểm tra thất bại hostname nếu cert không khớp. Lỗi `SSL: no alternative certificate subject name matches target host name` ở curl cho biết vấn đề SAN/hostname, không phải lỗi Controller.

Không sửa bằng cách:
- Bật `curl -k` trong ứng dụng.
- Tắt hostname verification trong Java HTTP client.
- Bật `proxy_ssl_verify off` ở Nginx.
- Tạo wildcard certificate rộng quá mức mà không review key exposure.

Sửa đúng là certificate SAN/hostnames, SNI, DNS/routing và trust bundle.

### 10.2. Sai CA: test fail-closed

Dùng một CA bundle cố tình **không chứa CA phù hợp**:

~~~bash
curl -v --cacert ./test-ca/unrelated-root.pem \
  https://app.example.test/orders/healthz
~~~

Kỳ vọng client không tin server certificate. Lỗi có thể là `unable to get local issuer certificate`, `self-signed certificate in certificate chain` hoặc thông báo khác tùy implementation. Không cần chuẩn hóa toàn bộ text của lỗi theo một phiên bản OpenSSL/curl; test nên assert **verification failure** và không gửi HTTP request nghiệp vụ thành công.

### 10.3. SNI sai: tách lỗi certificate selection

Với nhiều virtual hosts trên một IP, hãy so sánh:

~~~bash
# Có SNI đúng:
openssl s_client -connect app.example.test:443 \
  -servername app.example.test \
  -showcerts </dev/null

# SNI khác: chỉ dùng trên endpoint staging được phép.
openssl s_client -connect app.example.test:443 \
  -servername other.example.test \
  -showcerts </dev/null
~~~

Nếu server chọn certificate khác theo SNI, đó có thể là expected behavior. Khi dùng Nginx upstream với backend IP và certificate SAN là hostname, phải đặt `proxy_ssl_name`/SNI đúng; đừng nhầm `Host` header với SNI. Với test xác minh thực, thêm `-verify_hostname`, `-CAfile` và `-verify_return_error` như đã trình bày.

### 10.4. Client spoof forwarding headers

Thử qua public edge ở môi trường được phép:

~~~bash
curl -i --cacert ./test-ca/public-root.pem \
  -H 'X-Forwarded-Proto: http' \
  -H 'X-Forwarded-For: 192.0.2.123' \
  -H 'X-MTLS-Verified: SUCCESS' \
  -H 'X-MTLS-Subject: CN=admin' \
  https://app.example.test/orders/_diag/request
~~~

Điều kiện đầu tiên: endpoint `/_diag/request` **chỉ có ở staging và bị hạn chế truy cập**, không public thông tin request metadata/identity cho người dùng bình thường. Kỳ vọng: edge phải **ghi đè/xóa giá trị giả mạo** và app chỉ tin identity từ chain đã xác thực. Dù client gửi `X-Forwarded-Proto: http`, server phải nhận scheme gốc `https` (nếu edge thực sự nhận HTTPS) và không trao quyền từ fake mTLS headers.

Với một proxy chain nhiều hop, `X-Forwarded-For` có thể chứa danh sách proxies thật; test phải xác minh thuật toán trusted hop chứ không nhất thiết đòi một IP duy nhất. **Đừng dùng giá trị của header thô thay cho `getRemoteAddr()` sau trusted RemoteIpValve rồi khẳng định an toàn**.

### 10.5. Backend bypass test

Dùng từ một network vantage point được phép bên ngoài trusted proxy subnet. Kỳ vọng network policy hoặc mTLS của backend từ chối direct connections; không chấp nhận bypass chỉ vì biết IP nội bộ.

Nếu chính sách cho phép một đường bypass vận hành đặc biệt, phải có authentication/mTLS và audit riêng — không để public backend áp dụng quyền chỉ dựa trên headers vốn do proxy sinh ra.

## 11. Quan sát Tomcat/Servlet nhận được thông tin gì?

Khi Nginx đã terminate TLS, `HttpServletRequest` nhìn thấy một connection HTTP nội bộ; các method ở Servlet sau `RemoteIpValve` hoặc framework forwarding có thể được điều chỉnh để phản ánh request public.

Để chẩn đoán, có thể xây một endpoint **chỉ dùng ở staging, bật bằng test profile và có network/auth restriction**:

~~~java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

@WebServlet("/_diag/request")
public final class RequestMetadataServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws IOException {
        response.setContentType("text/plain;charset=UTF-8");

        // Chỉ log/xuất thông tin này trong staging được kiểm soát.
        var writer = response.getWriter();
        writer.println("scheme=" + request.getScheme());
        writer.println("secure=" + request.isSecure());
        writer.println("serverName=" + request.getServerName());
        writer.println("serverPort=" + request.getServerPort());
        writer.println("remoteAddr=" + request.getRemoteAddr());
        writer.println("contextPath=" + request.getContextPath());
    }
}
~~~

Đây là mẫu cho **Tomcat 10+**; với Tomcat 9 cần đổi imports sang `javax.servlet.*`. Nếu security policy không cho endpoint diagnostics, có thể dùng test Filter/application instrumentation chỉ ghi metadata đã được kiểm soát vào logs trong staging. Không cho người dùng ngoài Internet truy cập endpoint trên vì metadata có thể giúp suy đoán cấu trúc hạ tầng.

### 11.1. Bảng kết quả kỳ vọng sau proxy

Giả sử client truy cập `https://app.example.test/orders/_diag/request`, Nginx terminate TLS rồi proxy HTTP tới Tomcat:

| Thông tin tại Servlet | Trường hợp chưa xử lý forwarding | Khi trusted forwarding được cấu hình đúng |
|---|---|---|
| `getScheme()` | Thường `http` | `https` |
| `isSecure()` | Thường `false` | `true` |
| `getServerName()` | Có thể nhận Host theo proxy hoặc backend hostname | Public host được kiểm soát phù hợp |
| `getServerPort()` | Thường backend port | Public port `443` nếu cấu hình đúng |
| `getRemoteAddr()` | IP của reverse proxy | IP client theo **trusted proxy chain**, nếu có |
| `getContextPath()` | Context thực của Tomcat | Context thực; proxy rewrite phải tương thích |
| `jakarta.servlet.request.X509Certificate` | Không có cert browser nếu Hop 2 là HTTP | Không tự xuất hiện chỉ vì forwarded headers |

Những mô tả “thường” là quan sát phổ biến, không phải contract cho mọi proxy/Valve config. Cần ghi actual settings và kết quả test trong môi trường thật. Đặc biệt, `getServerName()` vẫn có thể bị ảnh hưởng bởi client-controlled Host nếu proxy không áp dụng host allowlist; không dùng nó để xây redirect nhạy cảm mà không chuẩn hóa/validate.

### 11.2. Kiểm tra ở Spring Boot

Nếu dùng Spring Boot embedded Tomcat, `server.forward-headers-strategy=native` hoặc `framework` có thể ảnh hưởng đến các method ở Servlet và URL generation. Với Spring MVC, test thêm:

- `HttpServletRequest.isSecure()` và scheme.
- `ServletUriComponentsBuilder`/redirect URL nếu ứng dụng dùng.
- Security filter chain nhận secure channel đúng.
- Cookie `Secure`, `HttpOnly`, `SameSite` theo browser context.
- OAuth/OIDC callback `redirect_uri` hoặc SAML ACS URL chính xác theo public scheme/host/path.
- Actuator/management endpoints không vô tình public khi đổi proxy/port.

Đừng tắt security redirects để che lỗi forwarded headers; hãy sửa trust boundary và request metadata nguồn.

## 12. Kiểm thử redirect, session cookie và OAuth callback

TLS thành công mà application tạo URL sai vẫn có thể gây mất đăng nhập hoặc downgrade sang HTTP.

### 12.1. Redirect Location

Với endpoint login/route có redirect:

~~~bash
curl -sS -D - -o /dev/null \
  --cacert ./test-ca/public-root.pem \
  https://app.example.test/orders/login
~~~

Kiểm tra `Location`:

- Dùng `https://` nếu là absolute URL tới chính dịch vụ public.
- Hostname khớp allowlist; không chứa tên backend `tomcat-01.internal.example` hoặc port `8080`.
- Context path `/orders` và proxy prefix đúng.
- Không tạo redirect loop HTTP↔HTTPS.
- Không tạo open redirect bằng `Host` hoặc `X-Forwarded-Host` do client giả.

Với test flow nhiều redirects, giới hạn số redirect và **không tự động gửi credential tới host bất kỳ**. Khi dùng `curl -L` phải kiểm soát domain đích, cookies và test accounts. Một response 302 từ login chưa chứng minh chuỗi OAuth/OIDC callback hoàn tất đúng.

### 12.2. Cookie flags

Ví dụ HTTP response header dự kiến trong ứng dụng dùng HTTPS và browser session:

~~~http
Set-Cookie: JSESSIONID=REDACTED; Path=/orders; Secure; HttpOnly; SameSite=Lax
~~~

Ý nghĩa:

- `Secure`: cookie chỉ được gửi qua secure contexts theo browser rules.
- `HttpOnly`: hạn chế browser JavaScript đọc cookie.
- `SameSite`: kiểm soát cross-site cookie behavior; chọn `Lax`/`Strict`/`None` theo flow login/CSRF.
- `SameSite=None` trong các browser hiện đại thường cần `Secure`.
- `Path`/`Domain`: phải phù hợp public host/Context, không gắn sai backend domain.

**Không khuyến nghị một giá trị SameSite duy nhất cho mọi ứng dụng.** OAuth/OIDC, SAML, iframe hoặc cross-site POST login có requirements khác nhau; test trên browser thật và policy CSRF/security framework. Không log giá trị `JSESSIONID` thật hoặc chia sẻ cookie chứa thông tin xác thực trong test report.

### 12.3. Test sau khi đổi proxy hoặc certificate

Các lỗi cần tái kiểm:

1. Login/logout, cookie rotation, session fixation protection.
2. OAuth/OIDC/SAML callback với scheme/host/path public.
3. CSRF protection khi thay SameSite/Secure flags.
4. Absolute URL trong email/webhook/redirect.
5. Cookie ở nhiều subdomain và proxy layers.
6. Expired session/reauth flows qua rolling deployment.
7. Backend không tin forged `Host`/`X-Forwarded-Host` hoặc `X-Forwarded-Proto`.

TLS verification ở `curl` không thể thay thế toàn bộ browser behavior của SameSite và cross-site cookies.

## 13. Kiểm thử HTTP/2, WebSocket và SSE sau reverse proxy

### 13.1. HTTP/2 phải được đo ở đúng hop

Một reverse proxy có thể:

- Thỏa thuận HTTP/2 qua ALPN với browser.
- Chuyển request tới Tomcat bằng HTTP/1.1.
- Gộp/nén headers, quản lý streams và keep-alive khác client expectations.
- Timeout/reset một stream theo policy của proxy ngay cả khi Tomcat vẫn khỏe.

Vì thế đo `curl --http2 -v` tới edge và nếu có yêu cầu HTTP/2 backend thì kiểm tra riêng cấu hình upstream/Tomcat. Đừng bật/disable Tomcat HTTP/2 connector chỉ vì browser báo HTTP/2 mà không nhìn topology.

### 13.2. WebSocket cần Upgrade/Connection xử lý đúng

Với HTTP/1.1 WebSocket qua Nginx, có thể cần cấu hình các hop-by-hop headers rõ:

~~~nginx
# Đặt trong nginx http context theo cấu trúc config thật.
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

server {
    listen 443 ssl;
    server_name ws.example.test;

    ssl_certificate     /etc/nginx/tls/edge-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/edge-private.key;

    location /ws/ {
        proxy_pass http://127.0.0.1:8080;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_read_timeout 3600s; # Ví dụ; cần cân đối resource/heartbeat.
    }
}
~~~

Chỉ minh họa cho một route WebSocket. Kiểm tra:

- Browser mở `wss://ws.example.test/ws/...`, không phải `ws://` nếu trang public dùng HTTPS.
- TLS certificate và SNI ở WebSocket public endpoint hợp lệ.
- HTTP/1.1 Upgrade trả `101 Switching Protocols` ở trường hợp giao thức cho phép.
- Sau handshake, **gửi/nhận message thật** bằng WebSocket client, không chỉ kiểm tra status 101.
- Cookie/token authentication và Origin validation theo chính sách.
- Ping/pong, idle timeout, disconnect và reconnect khi node drain.
- Không tăng proxy timeout lên nhiều giờ mà không đo số concurrent sockets/memory.

`curl` có thể dùng để chẩn đoán phần HTTP Upgrade ở một số trường hợp nhưng không thay WebSocket client kiểm thử protocol frames. Với HTTP/2 WebSocket, cơ chế extended CONNECT có yêu cầu khác HTTP/1.1 Upgrade; không suy từ config này rằng mọi HTTP/2 websocket path sẽ hoạt động.

### 13.3. SSE và response buffering

Server-Sent Events (SSE) gửi dữ liệu dạng `text/event-stream`, thường theo thời gian thực. Nếu proxy response buffering bật, client có thể nhận nhiều events dồn thành một đợt dù Servlet đã flush.

Test:

~~~bash
curl -N -v --max-time 20 \
  --cacert ./test-ca/public-root.pem \
  https://app.example.test/orders/events
~~~

`-N` yêu cầu curl không tự buffer output. Kiểm tra timestamps của events/heartbeats **từ client**, không chỉ logs server. Với Nginx, có thể cần `proxy_buffering off` cho riêng SSE route khi use case yêu cầu. Không tắt buffering toàn bộ site chỉ để sửa một SSE endpoint chưa điều tra.

### 13.4. Large uploads và streaming after proxy

Một proxy có thể buffer toàn bộ request body trước khi chuyển tới Tomcat hoặc stream dần. Điều này thay đổi timeout và thời gian backend phải giữ connections. Test upload qua HTTPS/mTLS nên thêm:

- File vừa dưới/vừa trên body-size policy.
- Request chunked/Content-Length khi client tương ứng hỗ trợ.
- Slow upload và client abort.
- Proxy request buffering on/off theo route.
- Mã `413` hoặc TLS/network reset khi request bị chặn.
- Temp disk quota của proxy và Tomcat.
- Tomcat `maxPostSize` với form parsing **khác** raw body-limit.
- Truyền đúng status/headers tới client khi Tomcat từ chối.

**Một upload bị chặn là kết quả bảo vệ hợp lệ** nếu policy giới hạn kích thước — đừng tắt TLS verify hoặc nâng vô hạn request/body limits chỉ để test trả 200.

## 14. Ma trận kiểm thử end-to-end có tiêu chí PASS/FAIL

Một ma trận tốt phải cho biết **điểm kiểm tra** và **kết quả mong đợi**. Nếu không, một request trả `502` có thể bị hiểu sai là TLS client certificate fail, trong khi nguyên nhân thực tế là proxy không kết nối được Tomcat.

| ID | Hop/tính năng | Test dương tính hoặc âm tính | PASS kỳ vọng | FAIL đáng chú ý |
|---|---|---|---|---|
| T01 | Public HTTPS | CA đúng, SAN đúng, DNS/SNI đúng | Handshake/HTTP response đúng | `-k` mới hoạt động |
| T02 | Public HTTPS | CA không tin cậy | Client từ chối certificate | Client tiếp tục thành công khi verify bật |
| T03 | Public HTTPS | Hostname không thuộc SAN | Hostname verification từ chối | Client bỏ kiểm tra hostname |
| T04 | Public HTTPS | Cert hết hạn/not-yet-valid | Validation từ chối | Clock không đúng, fail-open |
| T05 | Public HTTPS | TLS 1.2/1.3 theo policy | Chỉ protocols được phép hoạt động | Protocol cấm vẫn đàm phán |
| T06 | Edge mTLS | Client cert hợp lệ từ đúng CA | Handshake thành công | Edge yêu cầu nhầm CA |
| T07 | Edge mTLS | Không có client cert | Bị từ chối tại edge | Proxy chuyển tới backend như đã xác thực |
| T08 | Edge mTLS | Client cert CA lạ/sai usage | TLS/policy từ chối | Truststore quá rộng |
| T09 | Authorization | Cert hợp lệ, vai trò không được phép | App trả authz deny | Chỉ kiểm tra `ssl_client_verify=SUCCESS` rồi cho quyền |
| T10 | Backend HTTPS | Nginx verify Tomcat SAN/CA | Backend TLS thành công | `proxy_ssl_verify off` mới chạy |
| T11 | Backend HTTPS | Tomcat cert sai CA/hostname | Nginx từ chối upstream | Nginx gửi dữ liệu đến peer chưa xác thực |
| T12 | Backend mTLS | Proxy client cert hợp lệ | Tomcat xác thực proxy | Tomcat dùng sai truststore |
| T13 | Backend mTLS | Proxy không có cert/cert CA lạ | Tomcat từ chối TLS | Client không xác thực vẫn vào backend |
| T14 | Forwarding | Proxy ghi đè `X-Forwarded-*` | App thấy đúng scheme/IP qua trusted path | Client sửa được `getRemoteAddr()`/scheme |
| T15 | Bypass | Direct backend từ mạng không tin | Bị network/mTLS policy chặn | Truy cập không qua edge và giả identity |
| T16 | Redirect | Login và redirect từ HTTPS public | `Location` đúng https/host/context | HTTP downgrade, redirect loop |
| T17 | Session | Login và session cookie | Secure/HttpOnly/SameSite/Path đúng policy | Cookie insecure hoặc domain sai |
| T18 | Host header | Giả `Host`/`X-Forwarded-Host` | Không tạo open redirect/host injection | URL sinh theo host không tin cậy |
| T19 | HTTP/2 | Client và edge hỗ trợ ALPN h2 | Negotiated h2 nếu yêu cầu | Client không hỗ trợ nhưng test vẫn ghi PASS |
| T20 | WebSocket | `wss://`, auth, Upgrade/messages | Connect/gửi/nhận/reconnect đúng | Chỉ thấy HTTP 101 nhưng frames lỗi |
| T21 | SSE | Event stream qua edge | Client nhận events đúng lúc | Proxy buffer hoặc timeout sai |
| T22 | Upload | Trong/vượt size, chậm, ngắt giữa chừng | Limit và cleanup đúng | 413 sai tầng, temp disk tăng |
| T23 | Certificate rotation | Cert mới có CA/SAN đúng | Không gián đoạn vượt SLO | Một node giữ cert hết hạn |
| T24 | Monitoring | Request ID, TLS/5xx logs, metrics | Phân biệt client/proxy/backend errors | Logs thiếu hop/identity/routing |

Không phải mọi ứng dụng bắt buộc hỗ trợ T19–T22; đánh dấu **N/A có lý do** thay vì cho PASS khi chưa triển khai tính năng. Nếu topology không dùng backend mTLS, T12/T13 không áp dụng nhưng T10/T11 vẫn cần khi Hop 2 dùng HTTPS.

### 14.1. Vì sao “TLS thất bại” không phải một HTTP status duy nhất?

- **Handshake fail trước HTTP:** client có thể nhận TLS alert, SSL error hoặc connection reset; chưa có status HTTP do ứng dụng trả.
- **Nginx đã nhận HTTP nhưng upstream TLS fail:** edge có thể trả `502 Bad Gateway` hoặc lỗi upstream tương ứng.
- **TLS thành công nhưng app chưa xác thực:** app có thể trả `401` theo framework.
- **TLS thành công, principal không có quyền:** app có thể trả `403`.
- **Chứng chỉ đúng nhưng route sai:** app có thể trả `404`.
- **Proxy body limit:** edge có thể trả `413` mà Tomcat chưa thấy request.

Một bài test chỉ assert status `403` cho mọi trường hợp mTLS fail có thể bỏ sót lỗi ngay tại TLS boundary. Cần assert **loại lỗi/tầng phát sinh** và xác nhận request có tới backend hay không.

## 15. Kiểm thử trust boundary đối với forwarded headers

Header forwarding là một trong các nguy cơ bảo mật lớn nhất khi Tomcat đặt sau proxy. Một ứng dụng có thể dùng scheme/client IP để:

- Sinh absolute redirect URL.
- Đánh dấu Secure cookie.
- Ghi audit/access log.
- Áp IP-based rate limiting hoặc allowlist.
- Tính URL OAuth callback.
- Xây link trong emails/webhooks.

Nếu client có thể tự đặt giá trị mà server tin, hậu quả có thể là bypass allowlist, redirect injection hoặc sai danh tính trong audit.

### 15.1. Chỉ có một proxy edge

Với một Nginx public đứng ngay trước Tomcat:

1. Nginx nhận TLS, xác minh server cert đối với client theo chiều client→server.
2. Nginx có thể mTLS-verify client khi policy yêu cầu.
3. Nginx **overwrite** các `X-Forwarded-*` và identity headers nó sở hữu.
4. Tomcat chỉ nhận từ source Nginx được kiểm soát, qua network isolation hoặc mTLS.
5. Tomcat RemoteIpValve/Boot framework hiểu các headers **vì peer tin cậy**, không vì nội dung string.
6. Business app không đọc trực tiếp header chưa được normalize cho quyết định bảo mật.

Test phải gọi hai đường: qua Nginx với spoofed headers, và direct backend từ nguồn **được phép test** để xác định bypass bị chặn.

### 15.2. Nhiều proxy: chuỗi địa chỉ client

Giả sử Cloud LB → Nginx → Tomcat. Nếu LB forward `X-Forwarded-For`, Nginx không thể mặc nhiên coi giá trị header do client gửi là đáng tin. Nginx phải tin **chính xác LB source IP/CIDR**, rồi dùng module/cơ chế real IP với chain được định nghĩa. Khi forward sang Tomcat, HTTP peer của Tomcat là Nginx; `RemoteIpValve` cũng cần được cấu hình trusted peers đúng.

Không dùng regex `internalProxies=".*"` để “tạm cho chạy” trên một backend có thể truy cập từ ngoài. Không đặt `remoteIpHeader` nhưng quên config network security. Không tự suy “địa chỉ đầu danh sách XFF luôn là client thật”; trusted proxies có thể append/overwrite theo các quy tắc khác nhau.

### 15.3. Host header injection và absolute redirects

Gửi public request với `Host` không thuộc allowlist và `X-Forwarded-Host` giả. Kỳ vọng:

- Edge reject hoặc route theo virtual host đã cấu hình; không forward host không hợp lệ tới app nhạy cảm.
- Application không sinh absolute URL sang host độc hại.
- OAuth/OIDC redirect URI luôn match danh sách được phép.
- Password reset/email link không lấy nguyên header chưa tin cậy.
- Logs có record do trusted edge tạo và không bị user-controlled newline/log injection.

Đây là negative test đặc biệt quan trọng sau khi đổi `RemoteIpValve`, ingress controller hoặc `server.forward-headers-strategy`.

## 16. Chứng chỉ và cấu hình khi rotation

Certificate rotation là một ca kiểm thử quan trọng vì **cấu hình đang chạy hôm nay có thể fail khi cert/key/CA được thay tuần tới**. Trong hệ thống có cả Hop 1 và Hop 2, phải biết **certificate nào được deploy ở đâu**.

### 16.1. Inventory chứng chỉ theo hop

| Certificate/CA | Chủ sở hữu | Endpoint | Ai xác minh? | Cần kiểm soát |
|---|---|---|---|---|
| Public server cert | Edge/proxy | `app.example.test:443` | Browser/curl/API clients | SAN, chain, expiry, key, SNI |
| Client cert cho edge mTLS | Device/service client | Hop 1 | Edge trust client CA | Identity mapping, validity, clientAuth, revocation |
| Backend server cert | Tomcat | `tomcat-backend:8443` | Nginx upstream TLS client | Internal SAN, CA, expiry, SNI |
| Proxy client cert | Nginx/ingress | Hop 2 | Tomcat mTLS truststore | Identity “proxy”, permissions, key rotation |
| Root/intermediate CA | PKI/security team | Trust stores | Theo từng hướng xác minh | Rotation, overlap, revoke, CA scope |

Một chứng chỉ vừa hết hạn ở backend có thể làm edge trả 502 trong khi public certificate ở browser **vẫn hoàn toàn hợp lệ**. Đừng kiểm tra public `notAfter` rồi kết luận mọi TLS certificates trong pipeline đều còn hạn.

### 16.2. Các giai đoạn rotation an toàn

~~~mermaid
flowchart TD
    I[Inventory certificates, CAs, SAN, expiry] --> P[Chuẩn bị cert/key/chain và trust policy mới]
    P --> T[Staging: verify hostname, CA, clientAuth/roles]
    T --> O[Trust overlap nếu cần CA rotation]
    O --> C[Canary one proxy / one Tomcat instance]
    C --> V{TLS errors, 5xx, user SLO đạt?}
    V -->|Có| R[Rolling update toàn cụm]
    V -->|Không| B[Rollback / sửa chain, SNI, truststore]
    R --> A[Verify từ client và backend hops]
    A --> X[Thu hồi CA/cert cũ sau overlap policy]
~~~

**Không tự động tin rằng thay file certificate trên disk làm Tomcat/JVM dùng file mới ngay.** Việc hot reload certificate có hỗ trợ hay không phụ thuộc Tomcat/Connector/config/management API và runtime. Kế hoạch an toàn mặc định là **canary + controlled reload/restart** theo khả năng được xác minh, đồng thời kiểm tra certificate thực tế trên socket sau rollout. Nginx reload cũng cần xác minh workers mới đã nhận key/cert, không chỉ thấy file đổi mtime.

### 16.3. Test CA rotation không gây downtime

Khi thay CA ký client cert hoặc backend cert:

1. Chuẩn bị truststore có giai đoạn overlap nếu chính sách cho phép.
2. Deploy trust roots mới trước khi phát hành cert mới, theo thứ tự tương thích.
3. Test client cert cũ và mới trong giai đoạn overlap.
4. Test server cert mới với Nginx verify on và hostname/SNI đúng.
5. Kiểm tra từng node/proxy instance, không chỉ một node sau LB.
6. Sau khi xác nhận đủ client đã chuyển, gỡ trust roots cũ theo lịch và security policy.
7. Thử cert cũ **phải bị từ chối** nếu chính sách đã thu hồi quyền/trust đó.
8. Ghi CA bundle version, cert serial/fingerprint đã làm sạch và thời gian rollout trong change record.

Không giữ root CA cũ mãi chỉ để tránh failover. Mỗi trust anchor thêm vào đều mở rộng phạm vi certificate mà hệ thống có thể chấp nhận.

### 16.4. HSTS và cache trong browser

Nếu public edge dùng HTTP Strict Transport Security (`Strict-Transport-Security`), browser có thể ghi nhớ HTTPS requirement theo `max-age`; điều này có lợi khi cấu hình đúng nhưng có thể làm sai configuration khó rollback cho người dùng thật. Kiểm thử:

- Header chỉ được phát trên HTTPS endpoint phù hợp.
- Domain/subdomain scope và `includeSubDomains` đúng policy.
- `max-age` và preload decision được review kỹ; không bật preload tùy tiện trên domain đang dùng nhiều subservices.
- Các redirect HTTP→HTTPS đúng, không tạo loop.
- Không coi HSTS thay certificate validity/CA trust: browser vẫn cần xác minh certificate.

## 17. TLS/mTLS observability: đo đúng tầng lỗi

Khi xảy ra sự cố, cần phân biệt bốn nguồn lỗi:

~~~mermaid
flowchart TD
    U[User báo không kết nối / 5xx] --> H{TLS handshake với edge thành công?}
    H -->|Không| E[Kiểm tra edge cert/SNI/CA/client mTLS]
    H -->|Có| B{Edge có kết nối backend?}
    B -->|Không| T[Upstream DNS, TCP/TLS verify, proxy cert, Tomcat listener]
    B -->|Có| F{HTTP metadata/identity đúng?}
    F -->|Không| X[RemoteIpValve, X-Forwarded trust, Host, redirects]
    F -->|Có| A[Servlet authn/authz, session, route, app/downstream]
~~~

### 17.1. Những logs/metrics cần tương quan

| Tầng | Dữ liệu hữu ích | Cảnh báo nên phân loại |
|---|---|---|
| Client/API synthetic | TLS verification result, HTTP status, total time, hostname/SNI | CA/SAN/expiry failure, public unavailability |
| Nginx edge | TLS handshake errors, client-cert verify failures, `$ssl_protocol`, upstream status/time | Client cert reject vs upstream TLS mismatch |
| Backend proxy upstream | `proxy_ssl_verify` errors, connect failures, request ID, target | Internal CA/SNI/trust/port errors |
| Tomcat Connector | TLS handshake failures, SSLHostConfig startup errors, 4xx/5xx/access logs | Certificate/keystore/truststore vs request parsing |
| Servlet/Spring | `isSecure`, mapped principal, redirect/cookie behavior, auth decisions | Identity mismatch, insecure redirect, app 401/403 |
| JVM/OS | Clock skew, file permissions, keystore load, JDK TLS errors | Certificate load failure, resource/network issues |
| Deployment | Image/build ID, config hash, CA bundle revision, cert expiration | One node on stale cert/config after rollout |

**Không log raw client certificates, full subject DN nếu chứa PII, private key, Authorization header hoặc session cookies một cách vô tội vạ.** Thay bằng metadata tối thiểu theo audit policy, ví dụ short fingerprint/serial đã được kiểm soát, trust-policy version và request correlation ID.

### 17.2. Request ID qua hai hop

Một request ID nên được **tạo hoặc chuẩn hóa ở trusted edge** và forward tới Tomcat, rồi đưa vào app logs qua MDC/Filter. Giá trị phải có giới hạn độ dài và ký tự cho phép để chống header/log injection. Không dùng request ID làm chứng thực. Nếu một proxy khác trước Nginx đã cấp ID, xác định rõ đâu là nguồn tin cậy.

Nếu request bị từ chối ở mTLS handshake tại edge, **không có Servlet request** để ghi app log. Lúc đó edge log/metrics là nguồn bằng chứng chính. Nếu upstream TLS fail, Tomcat có thể chỉ thấy handshake từ Nginx hoặc không thấy HTTP access log, nên phải đọc proxy error logs.

### 17.3. Dashboard không chỉ theo HTTP 5xx

Một sự cố certificate expired khiến **mọi HTTPS handshake thất bại trước HTTP**, trong khi backend application 5xx có thể bằng 0. Monitoring nên có synthetic TLS probe thực sự bật verification, cert expiry horizon và TLS failure counters ở edge/backend. Không chỉ dựa vào CPU/heap hoặc Spring Actuator `/health` trả 200 trên loopback.

## 18. Kiểm thử hiệu năng TLS sau reverse proxy

TLS có CPU/bộ nhớ và handshake cost, nhưng không nên quy mọi latency tăng cho encryption mà không đo. Một benchmark có nghĩa cần giữ cùng workload và cấu hình khi so sánh:

- TLS version/cipher/ALPN đã thỏa thuận.
- Full handshake so với resumed session/ticket.
- Keep-alive connection reuse, HTTP/1.1 vs HTTP/2 multiplexing.
- mTLS client cert verification cost và CA chain length.
- Proxy buffering, connection pools, network RTT và downstream latency.
- Session caching/ticket rotation và TLS termination placement.
- Tomcat busy threads, GC, CPU, NIC bandwidth và OS socket metrics.

### 18.1. Test handshake latency khác HTTP processing latency

Khi so sánh, ít nhất phân biệt:

1. DNS lookup.
2. TCP connection time.
3. TLS handshake time.
4. TTFB khi app bắt đầu trả response.
5. Total request time.
6. HTTP status/authz outcome.

Curl có hỗ trợ `--write-out` cho các mốc như `time_namelookup`, `time_connect`, `time_appconnect`, `time_starttransfer` và `time_total`, tùy client/build. Ví dụ:

~~~bash
curl --silent --output /dev/null \
  --cacert ./test-ca/public-root.pem \
  --write-out 'dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total} status=%{http_code}\n' \
  https://app.example.test/orders/healthz
~~~

Mốc `time_appconnect` là thời điểm hoàn tất handshake của TLS/SSH/QUIC tùy protocol; trong TLS HTTPS, dùng nó để hiểu khoảng thời gian từ kết nối TCP tới TLS sẵn sàng, nhưng không trừ các trường và gọi chênh lệch là “CPU TLS” trực tiếp. `time_total` còn gồm network, proxy và app processing. Cần đo nhiều mẫu/percentiles dưới tải có kiểm soát, không dựa vào một request đầu tiên.

### 18.2. Không tắt TLS security để “tăng benchmark”

Không dùng `-k`/`--insecure`, tắt client cert verification hoặc chuyển backend sang plaintext để kết luận TLS bottleneck khi không có test/threat model rõ. Nếu muốn đo chi phí của TLS theo mô hình nghiên cứu staging, cần test controls được duyệt và bảo vệ network, sau đó **khôi phục policy bảo mật** và xác minh lần cuối. Hiệu năng không phải lý do để bỏ xác thực danh tính TLS.

## 19. Runbook chẩn đoán sự cố TLS/mTLS/proxy

### 19.1. Bước 1 — Khoanh vùng điểm lỗi

Trả lời theo thứ tự:

1. Client có resolve hostname đúng và kết nối được edge TCP port 443 không?
2. TLS ở Hop 1 có verify thành công không (SAN, CA, SNI, expiry, protocol)?
3. Với mTLS ở edge: client cert có được yêu cầu, tin cậy và còn hiệu lực không?
4. Edge đã nhận HTTP request và định tuyến tới upstream nào?
5. Nếu proxy→Tomcat HTTPS: upstream TLS có verify SAN/CA đúng và proxy có trình client cert không?
6. Tomcat Connector đã mở port, nạp keystore/truststore, nhận request chưa?
7. `RemoteIpValve`/forwarded headers có đúng trust boundary không?
8. Ứng dụng có authentication, authorization, context path, cookie/redirect đúng không?
9. Việc đổi cert/config vừa diễn ra ở những nodes nào và còn node nào stale?

### 19.2. Bước 2 — Chọn phép thử tương ứng

- **Client báo certificate warning:** ưu tiên `openssl s_client`/`curl --cacert` với SNI và SAN.
- **Nginx 502 sau bật upstream TLS:** kiểm tra `proxy_ssl_verify`, internal CA, `proxy_ssl_name`, Tomcat certificate, port và firewall.
- **mTLS client bị reject:** kiểm tra clientAuth/EKU/CA chain, validity, revocation policy và truststore của **đúng hop**.
- **App trả 401/403 sau handshake tốt:** kiểm tra principal mapping, authz, role/tenant — không vội thay certificate.
- **Redirect HTTP hoặc loop:** kiểm tra trusted forwarded headers, scheme, Host allowlist, duplicate RemoteIpValve.
- **Cookie/login lỗi:** kiểm tra TLS scheme, Secure/SameSite/Path, proxy rewrite và framework session policy.
- **WebSocket/SSE lỗi:** kiểm tra HTTP Upgrade, buffering, idle timeouts, HTTP version ở từng hop.
- **Một node lỗi ngẫu nhiên:** kiểm tra cert/key/CA/config version và release drift theo instance.

### 19.3. Bước 3 — Ghi bằng chứng thay vì che lỗi

Một incident report nên ghi:

~~~text
Public hostname and intended path:
Observed client TLS error / HTTP status:
Edge selected certificate SAN, issuer and notAfter:
Client mTLS test identity (redacted):
Upstream target/port:
Upstream TLS verify enabled and configured SNI:
Tomcat connector/SSLHostConfig version:
Forwarded headers and trusted proxy rules:
Edge and Tomcat request IDs / timestamps:
Affected nodes and release/config versions:
Immediate mitigation and security impact:
Validation tests repeated after fix:
~~~

Không đưa private keys, full headers chứa Authorization/cookies, dump của user hoặc nội dung request nhạy cảm vào ticket chung.

## 20. Tình huống production: sau khi bật HTTPS upstream, Nginx trả 502

Một hệ thống chuyển từ `proxy_pass http://tomcat:8080` sang `proxy_pass https://tomcat_backend`. Public browser vẫn thấy certificate `app.example.test` hợp lệ, nhưng requests bắt đầu trả `502 Bad Gateway`.

Triệu chứng minh họa:

~~~text
Browser -> Nginx: TLS 1.3 verified, HTTP 502
Nginx error log: upstream SSL certificate verify error
Tomcat backend: listener :8443, SAN=tomcat-backend.internal.example
Nginx proxy_ssl_name=tomcat_backend (tên alias, không nằm trong SAN)
~~~

Phân tích:

1. TLS Hop 1 hoàn toàn hợp lệ; không phải browser certificate issue.
2. Nginx là TLS client ở Hop 2 và phải verify certificate của Tomcat.
3. Nginx dùng SNI/hostname verify theo alias chưa nằm trong certificate SAN.
4. Nếu `proxy_ssl_verify on`, upstream bị từ chối; HTTP 502 là phản hồi ở edge khi không lấy được response ứng dụng.

Cách xử lý:

- Đặt `proxy_ssl_name tomcat-backend.internal.example` và `proxy_ssl_server_name on` theo certificate backend thực tế.
- Kiểm tra `proxy_ssl_trusted_certificate` chứa CA đúng và Tomcat gửi chain cần thiết.
- Xác nhận network/port 8443, thời gian hệ thống và TLS versions tương thích.
- Kiểm tra `curl --resolve`/`openssl s_client` trực tiếp trong mạng được phép.
- Canary một instance, quan sát upstream TLS failures, 502 rate và user-facing latency.
- Không chấp nhận workaround `proxy_ssl_verify off` hoặc để CA wildcard không cần thiết.

Sau khi sửa, yêu cầu PASS cả hai: **public HTTPS** thành công và **proxy→Tomcat HTTPS** xác thực hostname/CA thật.

## 21. Tình huống production: mTLS tại edge nhưng backend tin header giả

Một công ty yêu cầu thiết bị mang client certificate hợp lệ mới được gọi API. Nginx bật `ssl_verify_client on`, backend Tomcat đọc header `X-MTLS-Subject` do Nginx thêm và dùng CN làm quyền.

Tuy nhiên, Tomcat `:8080` cũng đang được expose trong một security group rộng. Một client trong mạng có thể kết nối trực tiếp và tự gửi:

~~~http
GET /orders/admin HTTP/1.1
Host: app.example.test
X-MTLS-Verified: SUCCESS
X-MTLS-Subject: CN=administrator
~~~

Nếu ứng dụng **tin header khi request không qua proxy**, mTLS tại edge đã bị bypass. Đây là lỗi **trust boundary**, không phải lỗi thuật toán TLS.

Biện pháp:

1. Đóng đường truy cập backend từ nguồn không đáng tin: bind/network policy/security groups.
2. Nếu cần hop bảo mật riêng, dùng proxy→Tomcat mTLS với danh tính proxy được xác thực.
3. Chỉ cho phép ingress đáng tin đặt identity headers; strip/overwrite các bản sao do client gửi.
4. Map identity certificate vào principal/permissions theo registry/policy riêng; không dùng CN như quyền trực tiếp.
5. Test negative direct backend và spoofed forwarding headers trong staging có kiểm soát.
6. Kiểm tra access logs, audit decisions và những yêu cầu đã qua đường bypass trước fix.
7. Có khả năng revoke/rotate affected identities khi security team xác định cần thiết.

Bài học: **mTLS là bảo vệ một TLS hop; ứng dụng chỉ được tin lời khẳng định danh tính từ proxy khi chính đường kết nối tới proxy đã được bảo vệ và kiểm chứng**.

## 22. Tình huống production: sau migration ingress, login bị redirect loop

Một dịch vụ Spring Boot chạy trên Tomcat trước đây ở `https://app.example.test/orders`. Sau khi thay ingress, proxy nhận HTTPS từ browser nhưng chuyển HTTP tới backend. Servlet nhận scheme `http` nên framework redirect tới HTTPS, trong khi browser vốn đã dùng HTTPS. User thấy vòng lặp hoặc cookie/session không được dùng đúng.

Các khả năng:

- Ingress không ghi `X-Forwarded-Proto` đúng.
- Tomcat/Boot chưa bật handling forwarding đáng tin.
- Hai RemoteIpValve/ForwardedHeaderFilter cùng xử lý hoặc ghi đè lẫn nhau.
- Forwarded host/port thiếu nên absolute redirects có backend port.
- Proxy cho client tự truyền `X-Forwarded-Proto` rồi app tin header spoofed.
- Context path hoặc `X-Forwarded-Prefix` không khớp routing.

Hướng kiểm thử:

1. Gọi public URL bằng `curl -D - -o /dev/null` và ghi `Location`, `Set-Cookie`.
2. So sánh Servlet `getScheme()`, `isSecure()`, `getServerName()`, `getServerPort()` ở staging.
3. Xem proxy effective config và trust chain, bảo đảm headers được overwrite.
4. Loại bỏ duplicate forwarding processing; chọn một chiến lược đúng cho Boot/Tomcat version.
5. Verify cookie Secure/SameSite/Path và OAuth callback qua browser.
6. Test spoof `Host`/`X-Forwarded-*` và direct backend bị chặn.
7. Rollout canary rồi đo login success, redirect count và error rate.

Không giải quyết bằng cách tắt HTTPS redirect trong security framework hoặc gỡ Secure cookie để làm login “tạm chạy”; hai cách đó có thể làm suy giảm bảo mật public endpoint.

## 23. Kịch bản lab/staging đầy đủ

Một thực hành có thể chia thành bốn vòng, chỉ dùng certificate/identities dành cho thử nghiệm:

### Vòng A — TLS public, HTTP backend

1. Cấp certificate test đúng SAN `app.example.test`.
2. Bật HTTPS Nginx và HTTP Tomcat trên private network.
3. `curl --cacert` và `openssl s_client -verify_hostname` → handshake PASS.
4. Sai CA/hostname → phải từ chối.
5. Đọc Servlet scheme/IP qua trusted forwarding, kiểm tra redirects/cookies.
6. Spoof `X-Forwarded-*` và Host → không thay đổi trust-based behavior.
7. Direct backend từ mạng không tin → bị chặn.

### Vòng B — mTLS client ở edge

1. Bật `ssl_verify_client on` với test client CA.
2. Test client cert hợp lệ, không có cert và cert từ CA lạ.
3. Test cert hợp lệ nhưng role không có quyền.
4. Kiểm tra proxy overwrite identity headers.
5. Thực hiện bypass simulation với test backend trong mạng cho phép.
6. Kiểm tra audit/log không chứa private key hoặc thông tin nhạy cảm quá mức.

### Vòng C — HTTPS/mTLS giữa Nginx và Tomcat

1. Bật Tomcat SSLHostConfig và server certificate có SAN cho internal backend.
2. Bật Nginx `proxy_ssl_verify on`, trusted CA và `proxy_ssl_name` đúng.
3. Bật Tomcat client cert verification nếu policy yêu cầu mTLS.
4. Cho Nginx trình `proxy_ssl_certificate`/`proxy_ssl_certificate_key`.
5. Test CA/SNI sai có kiểm soát, phải fail closed.
6. Kiểm tra Servlet cert attribute phản ánh **proxy peer** chứ không nhầm browser cert.
7. Xác nhận không có fallback sang HTTP hoặc upstream không xác thực.

### Vòng D — Vận hành, compatibility và recovery

1. Login/redirect/cookie/SameSite/CSRF flow qua public HTTPS.
2. HTTP/2/WebSocket/SSE hoặc upload nếu app dùng.
3. Rolling restart backend với active traffic, đo 5xx/latency.
4. Rotation certificate/CA có giai đoạn overlap, xác nhận node mới thực sự phục vụ cert mới.
5. Thử một certificate mới sai SAN ở canary: release gate phải fail và rollback.
6. Tổng hợp logs edge/Tomcat, certificate inventory, trust boundaries và runbook.

### 23.1. Điều kiện PASS cuối cùng

Một hệ thống chỉ được coi là đạt khi:

- Cả server và client (khi mTLS được yêu cầu) xác minh certificate/identity **ở đúng hop**.
- Các test sai CA, sai SAN, thiếu certificate, unauthorized principal và header spoofing thất bại đúng tầng.
- Proxy verify backend certificate thay vì tắt xác minh.
- Tomcat không bị truy cập bỏ qua ingress policy.
- Scheme/host/port/remote IP sau forwarding đúng và không bị giả mạo.
- Redirect/cookie/session, OAuth callbacks và các giao thức ứng dụng cần thiết hoạt động đúng.
- Monitoring phân biệt lỗi TLS handshake với lỗi HTTP/backend và alert trước certificate expiry.
- Rollout/rotation/rollback có thể thực hiện mà user-facing SLO không bị vi phạm vượt ngưỡng đã định.

## 24. Checklist trước production

### A. Trust và certificate

- [ ] Đã vẽ rõ Hop 1/Hop 2, các TLS termination points và client/server identities.
- [ ] Public certificate có CA chain, SAN, expiry, SNI đúng và key được bảo vệ.
- [ ] Backend TLS được verify với CA/SAN/SNI thật, không bật `proxy_ssl_verify off`.
- [ ] Tomcat SSLHostConfig được kiểm chứng theo đúng Connector/Tomcat/JDK version.
- [ ] Client mTLS chỉ tin CA cần thiết; clientAuth/revocation policy rõ ràng.
- [ ] Test thiếu cert, sai CA/hostname, expired/not-yet-valid, wrong role và cert revoked khi policy hỗ trợ.
- [ ] Có certificate inventory/expiry alert, trust rotation plan và canary kiểm chứng cert đang phục vụ.

### B. Reverse proxy/trust boundary

- [ ] Tomcat backend không public hoặc có mTLS/auth kiểm soát direct access.
- [ ] Edge strip/overwrite các `X-Forwarded-*` và mTLS identity headers do client gửi.
- [ ] `RemoteIpValve`/Boot forwarding có trusted proxy policy chính xác; không duplicate handlers.
- [ ] `Host`/`X-Forwarded-Host` được kiểm soát để chống open redirects.
- [ ] HTTP/HTTPS scheme và port mà Servlet nhìn thấy được kiểm tra qua public URL.
- [ ] Không coi `scheme="https"` là bằng chứng Hop 2 được mã hóa.
- [ ] Không sử dụng raw certificate headers để cấp quyền khi hop tới Tomcat chưa được xác thực.

### C. Ứng dụng và giao thức

- [ ] Login/session/CSRF/OAuth callbacks, redirects, cookie flags và context path đúng.
- [ ] Phân biệt TLS client certificate auth với role/tenant authorization.
- [ ] HTTP/2 ALPN, WebSocket Upgrade và SSE buffering được test nếu sử dụng.
- [ ] Upload body limits, timeouts, temp disk và streaming behavior được test ở cả proxy và Tomcat.
- [ ] Các endpoint chẩn đoán certificate/request metadata chỉ ở staging hoặc có bảo vệ.
- [ ] Không lộ client private keys, Authorization headers, session cookies hay PII trong logs.

### D. Quan sát, triển khai và rollback

- [ ] Có synthetic TLS checks bật verification; không chỉ health HTTP trên loopback.
- [ ] Có lỗi handshake ở edge/backend, upstream 502, app 401/403 và HTTP SLI riêng.
- [ ] Log correlation ID, build version và certificate/truststore revision theo instance.
- [ ] Negative tests được chạy trong staging với danh tính, CA và phạm vi được phép.
- [ ] Rolling certificate rotation và backend rollout có canary gate/SLO.
- [ ] Test từ cả public client và trusted backend vantage points; không suy từ một chiều.
- [ ] Runbook có đường phân biệt SAN/SNI/CA, client mTLS failure, proxy upstream failure và forwarding/cookie lỗi.

## Kết luận

**Kiểm thử TLS, mTLS và reverse proxy cho Apache Tomcat phải được thiết kế theo từng TLS hop và từng trust boundary.** HTTPS giữa browser và ingress không chứng minh proxy→Tomcat đã được mã hóa. mTLS tại Nginx xác thực **user/client certificate tại edge**, trong khi mTLS giữa Nginx và Tomcat thường xác thực **proxy identity tại backend**. Chỉ khi hiểu rõ ai xác thực ai, certificate nào nằm ở đâu và header assertion được bảo vệ như thế nào mới có thể đánh giá hệ thống một cách chính xác.

Bộ test tốt luôn gồm **positive và negative cases**: CA/SAN/SNI/expiration/TLS protocols, client certificate, authorization, backend verification, spoofed forwarding headers và direct bypass. Sau handshake, phải tiếp tục kiểm tra **Servlet request metadata, redirects, cookie/session, OAuth callback, HTTP/2/WebSocket/SSE** và khả năng quan sát lỗi ở cả edge lẫn Tomcat. Để đưa vào production, hãy duy trì kiểm thử certificate rotation, canary/rollback và cảnh báo hết hạn; **không bao giờ lấy `curl -k`, tắt hostname verification hoặc tin header chưa được xác thực làm tiêu chuẩn PASS**.





