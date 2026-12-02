# Phân biệt TLS phía công cụ khách với TLS đến upstream

## 1. Hai hướng kết nối, hai phạm vi tin cậy

Trong một hệ thống **Sonatype Nexus Repository**, TLS xuất hiện ở hai hướng kết nối:

- **Inbound TLS (client → Nexus):** browser, Maven, Gradle, npm, Docker, NuGet hoặc REST client kết nối vào Nexus để đăng nhập, tải hoặc publish artifact.
- **Outbound TLS (Nexus → upstream):** Nexus kết nối tới remote repository qua HTTPS, LDAP/LDAPS hoặc dịch vụ ngoài khác. Với proxy repository, Nexus là HTTP client của upstream.

Hai hướng có thể cùng dùng HTTPS nhưng sử dụng certificate, trust store, DNS, proxy và cách chẩn đoán khác nhau. Một máy build tin cậy certificate của Nexus không có nghĩa Nexus tin cậy certificate của upstream. Ngược lại, thêm CA của upstream vào trust store JVM của Nexus không làm trình duyệt hoặc Docker client tin cậy certificate inbound của Nexus.

Bài học này nằm trong chương **Mạng và TLS**, thuộc module học vận hành Sonatype Nexus Repository để quản lý, phân phối và kiểm soát artifact trong build/release. Nội dung giúp operator nhận diện đúng luồng TLS, cấu hình trust và chẩn đoán sự cố mà không tắt kiểm tra certificate.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Nhận diện luồng inbound và outbound TLS trong kiến trúc Nexus.
2. Xác định bên nào trình certificate, bên nào phải kiểm tra chain và hostname.
3. Cấu hình TLS termination tại Nexus hoặc reverse proxy phía trước.
4. Tin cậy certificate upstream qua Nexus Repository truststore hoặc JVM truststore khi phù hợp.
5. Dùng openssl, curl, keytool và log để phân biệt lỗi chain, hostname, SNI, proxy và protocol.
6. Kiểm thử riêng client download/publish và Nexus fetch từ upstream mà không tắt certificate validation.

> **Phạm vi:** Bài dùng Nexus Repository 3 self-hosted. Vị trí UI và tính năng truststore có thể khác theo phiên bản/edition. Từ Nexus Repository 3.81, Nexus sử dụng Jetty 12; thay đổi này có thể yêu cầu cập nhật khi Nexus trực tiếp phục vụ HTTPS. Đối chiếu tài liệu cho đúng release đang vận hành.

## 2. Mô hình kết nối tổng thể

~~~mermaid
flowchart LR
    subgraph IN["Inbound TLS: client → Nexus"]
      BROWSER["Browser / REST client"]
      BUILD["Maven / npm / Docker / NuGet"]
      EDGE["Reverse proxy / load balancer"]
      NEXUS["Nexus Repository"]
      BROWSER -->|"HTTPS"| EDGE
      BUILD -->|"HTTPS"| EDGE
      EDGE -->|"HTTP nội bộ hoặc HTTPS"| NEXUS
    end
    subgraph OUT["Outbound TLS: Nexus → upstream"]
      NEXUS2["Nexus Repository"]
      PROXY["Corporate HTTP proxy"]
      UPSTREAM["Remote repository / LDAP / HTTPS service"]
      NEXUS2 -->|"HTTPS / CONNECT"| PROXY
      PROXY -->|"HTTPS tunnel hoặc TLS interception"| UPSTREAM
    end
~~~

Luồng inbound có thể kết thúc TLS trực tiếp tại Jetty/Nexus hoặc tại reverse proxy. Luồng outbound được tạo bởi tiến trình Nexus/JVM khi fetch remote content hoặc gọi hệ thống ngoài. Cấu hình một luồng không tự động cấu hình luồng còn lại.

### 2.1. Ma trận phân biệt

| Thuộc tính | Client → Nexus (inbound) | Nexus → upstream (outbound) |
|---|---|---|
| TLS client | Browser, Maven, Docker, REST tool | Tiến trình Nexus/JVM |
| TLS server | Nexus Jetty hoặc reverse proxy | Remote repository, LDAP/LDAPS hoặc HTTPS service |
| Certificate server | Certificate public/internal của hostname Nexus | Certificate upstream hoặc CA do corporate proxy phát hành |
| Nơi cài certificate server | Reverse proxy/Jetty keystore | Upstream server; operator thường không cài certificate ở Nexus |
| Trust được kiểm tra ở đâu? | Máy client/runner | Nexus Repository truststore hoặc JVM truststore |
| Lỗi thường thấy | Browser/client báo unknown CA, hostname mismatch, expired | Proxy blocked, PKIX path building failed, SSLHandshakeException |
| Kiểm thử | curl/openssl từ máy client | curl/openssl từ host Nexus và kiểm tra proxy repository |

**Câu hỏi đầu tiên khi có lỗi:** request nào thất bại và process nào đang mở kết nối TLS? Nếu Maven báo không tin cậy certificate khi gọi hostname Nexus, đó là inbound. Nếu Nexus báo không xây dựng được certificate path khi proxy tới nuget.org, đó là outbound.

## 3. Nền tảng certificate và TLS cần biết

### 3.1. Certificate chain

Certificate server thường được ký bởi intermediate CA, và intermediate CA được ký bởi root CA:

~~~text
Server certificate: nexus.example.com
       │ signed by
       ▼
Intermediate CA
       │ signed by
       ▼
Root CA
       │
       ▼
Client trust store
~~~

Server nên gửi đầy đủ leaf certificate và intermediate certificate cần thiết. Client thường đã có root CA trong trust store. Nếu server bỏ intermediate, một số client có thể xây dựng chain nhờ cache/AIA trong khi client khác thất bại; không nên dựa vào hành vi đó.

### 3.2. Trust store và key store

| Thành phần | Chứa gì | Dùng khi nào |
|---|---|---|
| Trust store | Certificate CA/server mà ứng dụng tin cậy | Kiểm tra certificate từ server đối tác |
| Key store | Private key và certificate identity của chính server/client | Server trình certificate inbound; mTLS nếu được hỗ trợ |
| Server certificate chain | Leaf và intermediate certificate | Cung cấp chain cho client xác minh |

Đừng import private key của Nexus vào trust store. Trust store cần CA/certificate được tin cậy; private key phải được bảo vệ trong keystore/key manager hoặc hệ thống TLS termination.

### 3.3. Hostname verification và SAN

Certificate phải chứa Subject Alternative Name (SAN) phù hợp với hostname client dùng. Ví dụ certificate cho nexus.example.com cần DNS SAN tương ứng. Certificate hợp lệ về chữ ký nhưng chỉ dành cho nexus.internal sẽ không hợp lệ khi client truy cập nexus.example.com.

Hostname verification và chain validation là hai kiểm tra khác nhau:

- Chain validation: certificate được ký bởi CA được tin cậy và còn hiệu lực.
- Hostname verification: certificate dành cho đúng hostname/SAN được client gọi.

Không giải quyết hostname mismatch bằng cách tắt hostname verification. Cấp certificate đúng SAN và bảo đảm URL/DNS/reverse proxy dùng tên tương ứng.

### 3.4. SNI và virtual host

Server có thể phục vụ nhiều certificate trên cùng IP/port. Client gửi Server Name Indication (SNI) trong TLS handshake để server chọn certificate phù hợp hostname. Nếu proxy/load balancer không chuyển SNI đúng hoặc cấu hình virtual host sai, client có thể nhận certificate của hostname khác.

### 3.5. TLS version và cipher

Dùng TLS 1.2 hoặc TLS 1.3 theo khả năng của client, server, JDK và chính sách bảo mật tổ chức. Không bật TLS 1.0/1.1 hoặc cipher yếu chỉ để làm cho một client rất cũ hoạt động; nâng cấp client/JDK hoặc thay đổi endpoint tương thích theo quy trình được duyệt.

## 4. Inbound TLS: client kết nối vào Nexus

### 4.1. Hai mô hình triển khai

**Mô hình A — Nexus kết thúc HTTPS trực tiếp**

- Client kết nối HTTPS tới Jetty/Nexus.
- Nexus lắng nghe HTTPS connector.
- Private key và certificate chain được cấu hình cho Jetty theo tài liệu đúng phiên bản.
- Máy client phải trust CA ký certificate.

**Mô hình B — Reverse proxy kết thúc HTTPS**

- Client kết nối HTTPS tới Nginx/Apache/load balancer.
- Reverse proxy trình certificate công khai hoặc private CA.
- Proxy chuyển tiếp request tới Nexus qua mạng nội bộ; có thể dùng HTTP hoặc HTTPS tùy kiến trúc.
- Certificate inbound được quản lý tại reverse proxy.

Sonatype khuyến nghị phổ biến việc đặt reverse proxy phía trước Nexus để TLS termination, routing, bảo vệ và quản lý certificate tập trung. Khi dùng mô hình này, certificate mà client phải tin cậy là certificate do proxy trình ra, không nhất thiết là certificate của Jetty nội bộ.

### 4.2. DNS, URL và certificate phải nhất quán

Giả sử client sử dụng:

~~~text
https://nexus.example.com/
~~~

Hãy bảo đảm:

- DNS nexus.example.com trỏ tới reverse proxy/load balancer hoặc Nexus trực tiếp theo kiến trúc.
- Certificate có DNS SAN nexus.example.com.
- Reverse proxy chọn đúng virtual host và certificate theo SNI.
- Proxy forward đúng Host và scheme tới Nexus.
- URL repository trong công cụ khách dùng cùng hostname/path đã được công bố.
- Không có redirect về hostname nội bộ hoặc HTTP không mong muốn.

Nếu Nexus chạy dưới context path, proxy phải giữ đúng path hoặc cấu hình base URL tương ứng. Sai path có thể tạo 404/redirect lỗi dù TLS handshake thành công.

### 4.3. Header khi có reverse proxy

Reverse proxy thường chuyển tiếp các thông tin:

~~~text
Host
X-Forwarded-Host
X-Forwarded-Proto
X-Forwarded-For
~~~

Nexus cần nhận diện đúng host/scheme public để tạo link và redirect đúng. Nếu client truy cập HTTPS nhưng Nexus nghĩ request là HTTP, response/redirect có thể phát sinh URL HTTP, hostname nội bộ hoặc port sai.

Chỉ tin forwarded headers từ reverse proxy được kiểm soát; không để client bên ngoài tự giả mạo giá trị forwarding header. Cấu hình proxy và Nexus theo hướng dẫn Sonatype cho mô hình triển khai hiện tại.

### 4.4. Ví dụ Nginx TLS termination

Đoạn minh họa dưới đây cần được điều chỉnh theo DNS, port, TLS policy và context path của môi trường:

~~~nginx
server {
    listen 443 ssl;
    server_name nexus.example.com;

    ssl_certificate     /etc/nginx/tls/nexus-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/nexus-private-key.pem;

    location / {
        proxy_pass http://nexus.internal:8081;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Host $host;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_http_version 1.1;
        client_max_body_size 0;
        proxy_read_timeout 300s;
        proxy_send_timeout 300s;
    }
}
~~~

Các điểm cần lưu ý:

- File certificate nên gồm leaf và intermediate chain theo yêu cầu Nginx.
- Private key có quyền filesystem hạn chế và không được commit vào Git.
- Upload artifact/image có thể lớn; giới hạn body và timeout phải phù hợp định dạng/workload.
- Proxy phải hỗ trợ request/response lớn và streaming nếu client cần.
- HTTP giữa proxy và Nexus chỉ dùng trên mạng nội bộ được kiểm soát. Nếu cần HTTPS nội bộ, cấu hình trust và verify certificate của Nexus backend ở proxy.
- Không sao chép nguyên ví dụ vào production mà bỏ qua TLS policy, header trust, access log và cấu hình upload.

### 4.5. HSTS

HTTP Strict Transport Security (HSTS) yêu cầu browser đã nhận policy chỉ dùng HTTPS cho hostname trong thời gian được chỉ định. Với Nexus kết thúc HTTPS trực tiếp qua Jetty, HSTS được bật mặc định trong cấu hình được Sonatype công bố. Nếu HTTPS kết thúc ở reverse proxy, proxy phải cấu hình HSTS header phù hợp.

HSTS chủ yếu bảo vệ browser; build tools không phải client nào cũng xử lý HSTS như browser. HSTS không thay certificate validation, không sửa certificate chain và không biến HTTP nội bộ thành HTTPS.

Không đặt includeSubDomains hoặc preload nếu chưa xác minh mọi subdomain liên quan đã phục vụ HTTPS ổn định.

## 5. Outbound TLS: Nexus kết nối tới upstream

### 5.1. Trường hợp sử dụng

Nexus tạo kết nối outbound HTTPS khi:

- Proxy repository lấy metadata/package từ remote storage HTTPS.
- Nexus kết nối đến LDAP qua LDAPS.
- Plugin/capability hoặc integration gọi dịch vụ HTTPS bên ngoài.
- Nexus đi ra Internet qua corporate HTTP/HTTPS proxy.

Trong các luồng này, **Nexus là TLS client**. Nó phải kiểm tra certificate chain và hostname của server đích. Certificate inbound của nexus.example.com không liên quan tới trust decision này.

### 5.2. Truststore của Nexus

Trong Nexus Repository 3, quản lý trust certificate của remote SSL có thể được thực hiện tập trung tại **Settings → SSL Certificates**. Với HTTPS proxy repository, phần cấu hình repository có tùy chọn **Use the Nexus Repository truststore** và **View certificate** (tên hiển thị có thể khác theo release).

Quy trình điển hình:

1. Xác minh đúng remote URL và hostname upstream.
2. Từ Nexus UI, mở SSL certificate của remote repository.
3. Kiểm tra subject/SAN, issuer, validity và chain.
4. So fingerprint/chain với nguồn xác nhận đáng tin cậy nếu là CA nội bộ hoặc certificate private.
5. Chỉ sau khi xác nhận đúng identity, thêm CA/certificate vào Nexus Repository truststore.
6. Bật Use the Nexus Repository truststore cho proxy repository nếu trường này có trong phiên bản.
7. Thử fetch metadata/package qua proxy và kiểm tra trạng thái repository.

Không thêm certificate chỉ vì browser hiển thị cảnh báo hoặc nút Add certificate có sẵn. Trước hết phải xác minh certificate đó thuộc endpoint/upstream tổ chức muốn tin cậy.

### 5.3. Khi nào cần JVM truststore?

Nếu cần tin cậy CA dùng chung cho nhiều kết nối outbound, hoặc luồng integration không dùng được Nexus Repository truststore riêng, có thể cần cấu hình JVM truststore theo hướng dẫn Sonatype.

Ví dụ cấu hình custom truststore:

~~~text
-Djavax.net.ssl.trustStore=/absolute/path/nexus-custom-truststore.jks
-Djavax.net.ssl.trustStorePassword=<secret-from-secure-config>
~~~

Tham số có thể được đặt trong nexus.vmoptions theo cách tài liệu hóa cho phiên bản đang vận hành. Cấu hình JVM trustStore tùy chỉnh có thể làm thay thế default JVM cacerts thay vì tự động cộng thêm. Nếu truststore tùy chỉnh chỉ chứa CA nội bộ mà thiếu public root CA, các kết nối đến host dùng public CA có thể hỏng.

Trước khi áp dụng:

- Copy default truststore được JDK của Nexus sử dụng rồi import thêm CA cần thiết, hoặc thiết kế truststore đầy đủ theo chính sách.
- Bảo đảm Nexus process user có quyền đọc file.
- Bảo vệ truststore password và quyền ghi.
- Ghi nhận JDK/JRE và Nexus version.
- Thực hiện change window và restart nếu cách cấu hình yêu cầu.
- Kiểm thử nhiều remote repository, không chỉ một host.

Không sửa cacerts của một JDK khác với JDK thực sự dùng để chạy Nexus. Xác định process, service environment và java.home trước khi chỉnh trust store.

### 5.4. Corporate HTTP proxy có TLS interception

Một số doanh nghiệp dùng HTTP proxy để quan sát/chặn traffic TLS. Khi đó proxy có thể phát hành certificate mới cho nuget.org hoặc remote host khác bằng **internal corporate CA**.

~~~text
Nexus ──TLS──> Corporate proxy ──TLS──> Upstream
       certificate do corporate CA ký
~~~

Nexus nhận certificate được proxy phát hành thay cho certificate chain gốc. JVM mặc định có thể không trust corporate CA, dẫn tới lỗi:

~~~text
PKIX path building failed
SunCertPathBuilderException:
unable to find valid certification path to requested target
~~~

Giải pháp đúng là lấy root/intermediate CA của corporate proxy từ đội network/security, xác minh fingerprint qua kênh tin cậy và đưa CA vào trust store phù hợp. Không chỉ import leaf certificate ngẫu nhiên, vì proxy có thể phát hành lại leaf thường xuyên.

Nếu proxy chỉ dùng HTTP CONNECT tunnel và không giải mã TLS, Nexus thường thấy certificate gốc của upstream. Nếu proxy thực hiện TLS interception, chain mà Nexus nhìn thấy được ký bởi corporate CA. Phải xác định đúng chế độ proxy trước khi xử lý.

Nguồn: [Sonatype Support – Trust the SSL certificate issued by the HTTP proxy](https://support.sonatype.com/hc/en-us/articles/23899141705363-Repository-How-to-trust-the-SSL-certificate-issued-by-the-HTTP-proxy-server-in-Nexus-Repository-3).

## 6. Cấu hình outbound HTTP proxy và remote repository

### 6.1. HTTP Proxy Settings

Nếu Nexus server không được phép truy cập Internet trực tiếp, cấu hình proxy ở **Settings → HTTP** theo chính sách mạng:

- Proxy host và port.
- HTTP proxy hoặc HTTPS proxy tùy hệ thống.
- Authentication nếu proxy yêu cầu.
- Non-proxy hosts cho domain nội bộ cần đi trực tiếp nếu được duyệt.
- Timeout/retry phù hợp với remote repository và artifact size.

Đây là cấu hình outbound của Nexus. Nó không thay đổi proxy setting của Maven/Gradle/Docker chạy trên máy developer.

### 6.2. Remote Storage URL

Trong proxy repository, remote storage URL cần đúng protocol và endpoint của upstream. Ví dụ:

~~~text
https://repo.example.org/maven2/
~~~

Nexus có thể sử dụng HTTP proxy toàn cục để đi tới remote storage. Kiểm tra DNS resolution từ host Nexus, route/firewall, proxy allowlist và TLS trust. Việc browser trên laptop mở được upstream không chứng minh server Nexus có đường mạng tương tự.

### 6.3. Auto-blocking

Proxy repository có thể tự động block remote khi upstream không khả dụng. Khi remote TLS trust lỗi hoặc kết nối thất bại, trạng thái có thể hiển thị **Remote Automatically Blocked and Unavailable**. Cache cục bộ có thể vẫn phục vụ component đã tải, trong khi component mới không lấy được.

Trước khi un-block:

1. Kiểm tra log lỗi gốc.
2. Xác minh DNS/TCP/proxy và certificate chain.
3. Sửa trust hoặc network issue.
4. Kiểm tra remote URL bằng client từ host Nexus.
5. Sau đó mới un-block/kiểm tra proxy repository theo quy trình.

Un-block khi certificate vẫn sai chỉ khiến lỗi lặp lại; không phải cách sửa trust.

### 6.4. Timeout và retry

Timeout ngắn có thể làm remote request thất bại khi upstream chậm hoặc file lớn. Timeout quá cao có thể giữ connection/worker lâu và gây áp lực tài nguyên. Sonatype có HTTP connection/socket timeout và retry settings cho outbound request; điều chỉnh dựa trên latency, artifact size và giới hạn tài nguyên, không tăng tùy tiện để che lỗi route hoặc TLS handshake.

Nguồn: [Sonatype – HTTP Request and Proxy Settings](https://help.sonatype.com/en/http-request-and-proxy-settings.html), [Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html).

## 7. Công cụ kiểm tra TLS từ hai phía

### 7.1. Kiểm tra inbound từ máy client

Từ máy build/developer:

~~~bash
curl --verbose --fail \
  https://nexus.example.com/service/rest/v1/status
~~~

Nếu endpoint status bị chặn bởi permission/reverse proxy, dùng endpoint GET public phù hợp hoặc URL repository read-only. Mục đích của bước này là quan sát handshake và certificate, không nhất thiết lấy HTTP 200 từ endpoint này.

Kiểm tra chain và SAN:

~~~bash
openssl s_client \
  -connect nexus.example.com:443 \
  -servername nexus.example.com \
  -showcerts \
  -verify_return_error </dev/null
~~~

Xem subject, issuer và SAN:

~~~bash
openssl s_client -connect nexus.example.com:443 \
  -servername nexus.example.com -showcerts </dev/null 2>/dev/null |
  openssl x509 -noout -subject -issuer -dates -ext subjectAltName
~~~

Nếu dùng port connector khác 443, thay bằng port public thực tế. Dùng đúng SNI; kiểm tra Verify return code: 0 (ok) và SAN khớp hostname.

### 7.2. Kiểm tra từ host Nexus tới upstream

Chạy trên host Nexus hoặc trong container/network namespace tương ứng:

~~~bash
curl --verbose --fail \
  https://repo.example.org/maven2/
~~~

Nếu Nexus dùng HTTP proxy, phải kiểm tra cùng đường proxy mà process Nexus sử dụng. Một curl mặc định từ shell có thể không dùng cùng proxy setting nội bộ của Nexus; đối chiếu proxy environment và Settings → HTTP.

Kiểm tra certificate upstream:

~~~bash
openssl s_client \
  -connect repo.example.org:443 \
  -servername repo.example.org \
  -showcerts \
  -verify_return_error </dev/null
~~~

Nếu outbound đi qua HTTP proxy, cần sử dụng tùy chọn proxy của openssl phù hợp phiên bản hoặc thử curl với proxy endpoint đã được cấu hình. Kết quả direct connection không đại diện cho TLS chain sau interception.

### 7.3. Kiểm tra truststore bằng keytool

Liệt kê certificate trong truststore:

~~~bash
keytool -list -keystore nexus-custom-truststore.jks
~~~

Import CA sau khi đã xác minh fingerprint:

~~~bash
keytool -importcert \
  -alias corporate-proxy-root \
  -file corporate-proxy-root-ca.pem \
  -keystore nexus-custom-truststore.jks
~~~

Không import leaf certificate không rõ nguồn. Không chấp nhận certificate chỉ vì một kết nối đang lỗi; xác minh fingerprint/issuer qua kênh độc lập trước.

### 7.4. Kiểm tra bằng client thật

Sau khi handshake hoạt động:

- Inbound: dùng Maven/Gradle/npm/Docker/NuGet client kết nối vào Nexus, thực hiện restore/pull và publish trong repository test.
- Outbound: dùng proxy repository fetch một package/version chưa cache từ upstream; kiểm tra Browse, proxy status và remote request log.

TLS handshake thành công mới xác minh transport. Nó không chứng minh client auth, repository privilege, format metadata hoặc artifact integrity đều đúng.

## 8. Quy trình xử lý lỗi certificate

### 8.1. Inbound: browser/build tool không tin Nexus

Triệu chứng phổ biến:

- unable to find valid certification path
- PKIX path building failed từ client Java.
- certificate verify failed từ curl/Python.
- Browser cảnh báo certificate không đáng tin.
- hostname mismatch hoặc certificate is not valid for requested name.

Trình tự:

1. Xác định hostname/port mà client thật sự gọi.
2. Kiểm tra DNS trỏ tới đúng reverse proxy/Nexus.
3. Dùng openssl với SNI để xem certificate và full chain.
4. Kiểm tra SAN có hostname public.
5. Kiểm tra thời hạn certificate và clock của client.
6. Kiểm tra intermediate chain và CA trong trust store của client.
7. Kiểm tra TLS termination đang ở proxy hay Jetty.
8. Cập nhật certificate/chain ở đúng endpoint; sau đó thử client thật.

Nếu chỉ một máy bị lỗi, kiểm tra trust store/JDK của máy đó. Nếu mọi client đều lỗi cùng lúc, kiểm tra certificate/chain ở reverse proxy hoặc Nexus.

### 8.2. Outbound: Nexus không trust remote

Triệu chứng:

- Proxy repository chuyển sang Remote Automatically Blocked and Unavailable.
- Log có SSLHandshakeException.
- Log có PKIX path building failed hoặc SunCertPathBuilderException.
- Chỉ remote đi qua corporate proxy bị lỗi; remote public khác hoạt động.

Trình tự:

1. Lấy remote URL từ proxy repository.
2. Kiểm tra host/port/DNS và proxy route từ server Nexus.
3. Xác định remote certificate gốc hay certificate do corporate TLS interception phát hành.
4. Kiểm tra chain, SAN, issuer, validity và fingerprint.
5. Cập nhật Nexus Repository truststore hoặc JVM truststore đúng phạm vi.
6. Thử fetch metadata/component qua proxy.
7. Xác nhận trạng thái không còn auto-block và xem log lần fetch mới.

Nếu JDK cũ thiếu public root CA, nâng cấp lên JDK được Nexus version hỗ trợ trước khi tự import thủ công từng public certificate. Trust store cũ có thể gây lỗi với nhiều upstream khác nhau.

### 8.3. Bảng phân biệt nhanh

| Dấu hiệu | Khả năng | Nơi sửa |
|---|---|---|
| Browser báo certificate của nexus.example.com | Inbound chain/SAN/expiry | Reverse proxy hoặc Jetty keystore |
| Maven báo PKIX khi gọi Nexus | Inbound trust trong JDK của runner | CA/JDK truststore trên runner |
| Nexus proxy log PKIX khi gọi nuget.org | Outbound trust của Nexus/JVM | Nexus Repository truststore/JVM truststore |
| Chỉ lỗi khi đi qua corporate proxy | Proxy TLS interception CA chưa trusted | Outbound truststore của Nexus |
| Certificate đúng nhưng hostname mismatch | SAN hoặc URL/DNS sai | Certificate/SAN hoặc public URL |
| Chỉ một upstream bị lỗi | Remote certificate/chain riêng | Trust remote đó sau khi xác minh |
| Mọi upstream HTTPS cùng lỗi | JVM truststore/JDK/proxy config | JDK, custom truststore hoặc proxy |
| TLS handshake thành công nhưng HTTP 403 | Authorization/policy | Nexus role/privilege; không sửa certificate |

### 8.4. Không tắt TLS verification

Không dùng giải pháp tạm như:

- curl -k hoặc --insecure trong pipeline.
- pip --trusted-host để bỏ kiểm tra TLS mà không xử lý CA.
- JVM trust-all, permissive hostname verifier hoặc trust manager tùy biến.
- Tắt SSL verification của Docker/registry.
- Chấp nhận mọi certificate trong trust store.

Các biện pháp này che khuất lỗi và cho phép kẻ trung gian giả mạo endpoint, đánh cắp credential hoặc thay artifact. Khắc phục bằng certificate chain đúng, hostname đúng và trust anchor đã xác minh.

## 9. TLS và các yếu tố mạng thường bị nhầm

### 9.1. DNS và route

TLS không thể bắt đầu nếu DNS không phân giải hoặc TCP không kết nối. Kiểm tra:

~~~bash
nslookup nexus.example.com
nslookup repo.example.org
curl --connect-timeout 5 -v https://repo.example.org/
~~~

Nếu lỗi là timeout/refused/no route, giải quyết firewall, routing, proxy hoặc service listener trước khi sửa truststore.

### 9.2. Firewall và outbound allowlist

Máy Nexus có thể chỉ được truy cập upstream qua corporate proxy. Mở đúng outbound destination/port theo yêu cầu, không mở unrestricted Internet access nếu kiến trúc yêu cầu egress control. Với proxy server, cần allowlist host/port của upstream và endpoint CONNECT nếu dùng HTTPS tunnel.

### 9.3. SNI, Host và reverse proxy path

SNI được gửi trong TLS handshake; Host header nằm trong HTTP sau handshake. SNI sai có thể nhận sai certificate. Host/path sai có thể nhận sai virtual host, redirect hoặc repository. Đừng thay Host header để chữa certificate SAN mismatch.

### 9.4. Đồng hồ hệ thống

Certificate validation phụ thuộc thời gian hiện tại. Clock lệch có thể làm certificate trông như chưa có hiệu lực hoặc đã hết hạn. Đồng bộ NTP trên host Nexus, reverse proxy, runner và máy client trước khi thay certificate.

### 9.5. TLS không thay thế xác thực repository

HTTPS bảo vệ kênh và xác minh server identity. Sau đó Nexus vẫn xử lý Basic/Bearer token, anonymous access, user/role và repository privilege. Một kết nối TLS hợp lệ vẫn có thể trả 401/403 nếu credential/authorization sai.

Mutual TLS (mTLS) yêu cầu client trình certificate identity và server kiểm tra certificate đó. Đừng giả định bật HTTPS inbound đồng nghĩa Nexus đã bật authentication bằng client certificate; đó là một cơ chế xác thực riêng cần kiểm tra hỗ trợ và cấu hình theo phiên bản/kiến trúc.

## 10. Ảnh hưởng của Nexus version và triển khai

### 10.1. Nexus 3.81+ và Jetty 12

Sonatype ghi nhận Nexus Repository 3.81 và các bản sau dùng Jetty 12. Nếu Nexus trực tiếp terminate HTTPS, thay đổi Jetty có thể yêu cầu cập nhật cấu hình keystore/connector/protocol so với hướng dẫn cũ. Không copy nguyên cấu hình Jetty từ Nexus 3.7x hoặc Nexus 2 sang release mới.

Trước khi thay:

1. Xác định phiên bản Nexus và JDK được hỗ trợ.
2. Xác định TLS terminate ở reverse proxy hay Jetty.
3. Đối chiếu cấu hình chính thức cùng release.
4. Backup file cấu hình và certificate/keystore theo quy trình an toàn.
5. Thử trên staging; kiểm tra port, chain, protocol và client.
6. Lên lịch restart/change window nếu cần.

### 10.2. Self-hosted và cloud

Ở self-hosted, operator thường quản lý reverse proxy, Jetty, JDK truststore và network egress. Với dịch vụ cloud do Sonatype quản lý, người dùng không quản lý trực tiếp Jetty keystore hoặc JVM truststore như self-hosted; cần theo tài liệu cloud và escalation path hỗ trợ.

### 10.3. TLS certificate lifecycle

Certificate inbound và CA outbound đều có vòng đời:

- Owner và hostname/upstream.
- Issuer/CA và fingerprint.
- Not Before/Not After.
- Nơi cài và phạm vi ứng dụng.
- Renewal/rotation date.
- Người xác nhận và kế hoạch rollback.

Gia hạn certificate trước expiry, kiểm thử chain từ client và upstream sau khi thay. Nếu certificate được cấp lại với chain khác, cập nhật trust anchor hợp lệ trước khi remote endpoint đổi certificate.

## 11. Lab: kiểm tra riêng inbound và outbound

### Điều kiện

- Nexus staging/self-hosted hoặc môi trường lab được phép.
- Có hostname public test và certificate chain hợp lệ.
- Có một proxy repository HTTPS tới upstream test.
- Có quyền xem SSL Certificates, repository status và log.
- Có host/client test với openssl, curl và keytool.

### Bước 1 — Kiểm tra inbound

Từ máy client chạy openssl s_client với đúng hostname/SNI và cổng public. Ghi SAN, issuer, validity và verify return code. Dùng curl hoặc package client để GET repository/index và tải một artifact test.

Kết quả mong đợi: chain hợp lệ, hostname khớp, client không cần bypass TLS verification.

### Bước 2 — Kiểm tra outbound

Từ Nexus kiểm tra remote URL và proxy route. Trong Nexus UI, mở certificate của remote HTTPS repository; kiểm tra issuer/SAN/validity. Nếu cần CA private, xác minh fingerprint với network/security rồi thêm vào Nexus truststore và bật tùy chọn truststore trên proxy repository.

Kết quả mong đợi: Nexus lấy được metadata và package chưa cache từ upstream.

### Bước 3 — Thử phân loại lỗi (trong staging)

Tạo các ca test có kiểm soát:

- Client không trust inbound CA.
- Certificate hostname không khớp test hostname.
- Nexus không trust CA của upstream test.
- Outbound bị chặn bởi firewall/proxy.

Quan sát log và xác định lỗi thuộc đúng luồng. Không tạo lỗi trên production hoặc làm thay đổi truststore production để thử.

### Bước 4 — Kiểm tra sau khắc phục

- Inbound client GET/restore/pull thành công.
- Outbound proxy lấy metadata/component thành công.
- Không còn lỗi PKIX/hostname/handshake tương ứng.
- Repository proxy không còn auto-block do TLS.
- HTTP 401/403 nếu có được điều tra riêng ở lớp authentication/authorization.

### Mẫu ghi nhận

| Trường | Inbound | Outbound |
|---|---|---|
| TLS client | Maven/Browser/REST | Nexus/JVM |
| TLS server | Reverse proxy/Jetty | Upstream/proxy |
| Hostname | nexus.example.com | repo.example.org |
| Certificate issuer | CA của Nexus endpoint | CA của upstream/proxy |
| Trust location | OS/JDK truststore của client | Nexus truststore/JVM truststore |
| TLS protocol | | |
| Chain/SAN | | |
| Verification result | | |
| HTTP/client result | | |
| Corrective action | | |

## 12. Troubleshooting checklist

### Client không truy cập được Nexus HTTPS

- [ ] DNS và TCP port public hoạt động.
- [ ] TLS terminate ở đúng nơi (reverse proxy hoặc Nexus).
- [ ] Certificate còn hạn và SAN khớp hostname.
- [ ] Server gửi đủ intermediate chain.
- [ ] SNI/virtual host chọn đúng certificate.
- [ ] JDK/OS truststore trên runner có CA cần thiết.
- [ ] Proxy forwarding Host/X-Forwarded-Proto đúng.
- [ ] Redirect không chuyển client sang HTTP hoặc hostname nội bộ.
- [ ] Kiểm thử bằng client package thật sau curl/openssl.

### Nexus không lấy được upstream HTTPS

- [ ] Remote URL và hostname đúng.
- [ ] Nexus host phân giải DNS và có route tới upstream/proxy.
- [ ] Corporate proxy mode (CONNECT hay TLS interception) đã xác định.
- [ ] Certificate issuer/chain/SAN/validity đã kiểm tra.
- [ ] CA cần thiết nằm trong Nexus truststore/JVM truststore đúng nơi.
- [ ] Custom JVM truststore không vô tình loại bỏ public CA.
- [ ] Nexus version/JDK tương thích và root CA còn mới.
- [ ] Auto-blocking/remote status được kiểm tra sau khắc phục.
- [ ] Fetch package chưa cache thành công.

### Tránh thao tác nguy hiểm

- [ ] Không dùng curl -k, trust-all hoặc tắt hostname verification trong CI.
- [ ] Không import certificate chưa xác minh fingerprint.
- [ ] Không sửa truststore của JDK không chạy Nexus.
- [ ] Không sửa Jetty config cũ trên Nexus 3.81+ mà chưa đọc tài liệu release.
- [ ] Không restart Nexus hoặc thay certificate production mà thiếu kế hoạch rollback.

## 13. Câu hỏi tự kiểm tra

**Câu 1.** Maven báo không tin cậy certificate khi tải dependency từ nexus.example.com. Bạn cần kiểm tra truststore nào trước?

*Gợi ý:* Truststore của máy/JDK chạy Maven vì client đang xác minh certificate inbound của Nexus hoặc reverse proxy.

**Câu 2.** Nexus proxy báo PKIX path building failed khi lấy package từ upstream HTTPS. Lỗi thuộc luồng nào?

*Gợi ý:* Outbound TLS; tiến trình Nexus/JVM không xây dựng được chain tới CA của upstream hoặc corporate proxy.

**Câu 3.** Đã thêm CA upstream vào Nexus truststore nhưng browser vẫn cảnh báo certificate Nexus. Vì sao?

*Gợi ý:* Đã sửa trust outbound của Nexus; browser dùng truststore của client và certificate inbound ở reverse proxy/Jetty.

**Câu 4.** Corporate proxy giải mã HTTPS và cấp certificate mới cho upstream. Nexus cần trust certificate nào?

*Gợi ý:* Trust root/intermediate CA nội bộ dùng để ký certificate do proxy phát hành; xác minh fingerprint qua kênh độc lập.

**Câu 5.** Certificate chain hợp lệ nhưng client báo hostname mismatch. Cần thay đổi gì?

*Gợi ý:* Sửa SAN hoặc URL/DNS để hostname client gọi khớp SAN. Không tắt hostname verification.

**Câu 6.** HTTPS handshake thành công nhưng upload package trả 403. Có nên thay truststore không?

*Gợi ý:* Không. Transport TLS đã qua; kiểm tra Nexus authentication, role, repository privilege, deployment policy và endpoint.

**Câu 7.** Vì sao không nên giữ nguyên hướng dẫn Jetty cũ khi nâng Nexus lên 3.81 hoặc mới hơn?

*Gợi ý:* Nexus 3.81+ dùng Jetty 12 và có thay đổi cấu hình cho trường hợp HTTPS được terminate trực tiếp tại Nexus.

### Ghi nhớ cuối bài

Luôn xác định **ai đang mở kết nối TLS và ai đang trình certificate** trước khi sửa. Client → Nexus là inbound: certificate được trình bởi Jetty hoặc reverse proxy và được trust trên máy client. Nexus → upstream là outbound: certificate được trình bởi remote/proxy và được trust trong Nexus Repository hoặc JVM truststore. Kiểm tra chain, SAN, SNI, thời hạn, DNS, proxy route và TLS version; xác minh CA trước khi import; kiểm thử bằng client thật. Không tắt certificate/hostname validation để né lỗi, và không nhầm lỗi TLS với 401/403 ở lớp authentication/authorization.

## 14. Tài liệu tham khảo

1. [Sonatype – Configuring SSL](https://help.sonatype.com/en/configuring-ssl.html): inbound/outbound SSL, Nexus Repository truststore và JVM truststore.
2. [Sonatype – Run Behind a Reverse Proxy](https://help.sonatype.com/en/run-behind-a-reverse-proxy.html): TLS termination, reverse proxy và forwarded headers.
3. [Sonatype – Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html): trust certificate của HTTPS proxy repository và auto-blocking.
4. [Sonatype – HTTP Request and Proxy Settings](https://help.sonatype.com/en/http-request-and-proxy-settings.html): outbound HTTP/HTTPS proxy, timeout và retry.
5. [Sonatype Support – Trust SSL certificate issued by HTTP proxy](https://support.sonatype.com/hc/en-us/articles/23899141705363-Repository-How-to-trust-the-SSL-certificate-issued-by-the-HTTP-proxy-server-in-Nexus-Repository-3): corporate proxy TLS interception.
6. [Sonatype Support – Troubleshooting PKIX path building failed](https://support.sonatype.com/hc/en-us/articles/23781539530387-Repository-Troubleshooting-PKIX-path-building-failed-from-proxy-repository-remote-with-https): lỗi trust outbound từ proxy repository.
7. [Sonatype – Securing Nexus Repository](https://help.sonatype.com/en/securing-nexus-repository-manager.html): bảo vệ cấu hình, network và kết nối.
8. [Sonatype Support – HTTPS Protocols Used by Nexus Repository](https://support.sonatype.com/hc/en-us/articles/213465098-How-to-Configure-HTTPS-Protocols-Used-By-Nexus-Repository): TLS protocol và cipher.
9. [Sonatype Support – HSTS in Nexus Repository 3](https://support.sonatype.com/hc/en-us/articles/39045726831507-HTTP-Strict-Transport-Security-HSTS-in-Nexus-Repository-3): HSTS khi TLS termination trực tiếp hoặc qua reverse proxy.
