# Cấu hình HTTPS, chứng chỉ và chuỗi tin cậy

> **Chương:** Mạng và TLS  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS  
> **Phạm vi:** Bảo vệ kết nối vào/ra của Sonatype Nexus Repository bằng HTTPS/TLS; quản lý certificate, private key, CA, truststore, reverse proxy, outbound proxy, client trust, gia hạn và xử lý lỗi TLS. Hostname, IP, port và certificate trong ví dụ là giả định.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt TLS inbound (client kết nối vào Nexus) và TLS outbound (Nexus kết nối tới upstream).
2. Mô tả certificate, private key, CA, root/intermediate chain, SAN và truststore.
3. Chọn kiến trúc TLS termination tại reverse proxy hoặc HTTPS connector trực tiếp của Nexus.
4. Cấu hình reverse proxy đúng Host, scheme, context path và giới hạn upload/timeout.
5. Bật HTTPS trực tiếp cho Nexus khi kiến trúc cần.
6. Cài trust cho upstream HTTPS, LDAP/LDAPS và HTTPS proxy có TLS inspection.
7. Cấu hình client Maven, npm, Docker, Helm, curl và CI runner tin cậy CA của Nexus.
8. Kiểm tra certificate chain, hostname, thời hạn và kết nối bằng OpenSSL, curl, keytool.
9. Lập kế hoạch gia hạn, rotation, backup và rollback certificate.
10. Xử lý lỗi handshake, hostname mismatch, unknown CA, incomplete chain, 502/504 và lỗi reverse proxy.

**Nguyên tắc:** HTTPS phải được xác minh ở cả hai chiều. Client phải tin certificate của Nexus; Nexus phải tin certificate của remote upstream. Cài certificate ở một phía không tự sửa trust ở phía còn lại.

## 2. TLS bảo vệ những gì?

TLS tạo kênh mã hóa giữa hai endpoint, xác thực server theo certificate và bảo vệ tính toàn vẹn dữ liệu trong phiên kết nối. Với Nexus, cần phân biệt:

- **Inbound TLS:** browser, Maven, npm, Docker, Helm, script hoặc REST client kết nối tới Nexus.
- **Outbound TLS:** Nexus proxy tải artifact từ upstream HTTPS, kết nối LDAPS, OIDC hoặc dịch vụ HTTPS khác.
- **Reverse-proxy TLS:** client mã hóa tới reverse proxy; proxy có thể chuyển tiếp HTTP hoặc HTTPS tới Nexus.
- **End-to-end TLS:** client mã hóa tới reverse proxy và proxy tiếp tục mã hóa kết nối tới Nexus.

```mermaid
flowchart LR
  C["Maven / npm / Docker / Browser"] -->|"Inbound HTTPS"| RP["Reverse proxy / TLS terminator"]
  RP -->|"HTTP nội bộ hoặc HTTPS"| N["Nexus Repository"]
  N -->|"Outbound HTTPS"| U["Upstream repositories"]
  N -->|"LDAPS / HTTPS"| I["LDAP / Identity / Other services"]
```

TLS không thay authentication và authorization. Kết nối HTTPS hợp lệ không chứng minh người dùng có quyền publish; nó chỉ bảo vệ kênh tới endpoint có certificate được client tin cậy.

## 3. Kiến thức certificate và chuỗi tin cậy

### 3.1. Các thành phần

| Thành phần | Ý nghĩa |
|---|---|
| Server certificate | Certificate X.509 chứa public key và danh tính server |
| Private key | Khóa bí mật tương ứng public key; phải được bảo vệ |
| Root CA | CA gốc được truststore tin cậy |
| Intermediate CA | CA trung gian ký server certificate hoặc CA cấp dưới |
| Certificate chain | Server certificate và intermediate(s) dẫn tới trusted root |
| SAN | Subject Alternative Name; chứa DNS/IP identity client cần kiểm tra |
| Keystore | Kho chứa private key và certificate chain cho inbound TLS |
| Truststore | Kho CA/certificate mà TLS client dùng để quyết định tin server nào |

Server thường gửi leaf/server certificate và intermediate certificate cần thiết. Root CA thường đã có trong truststore client và không nhất thiết phải gửi trong handshake.

### 3.2. SAN và hostname

Certificate phải xác thực đúng hostname mà client truy cập:
- Client gọi repo.example.com thì SAN phải có DNS repo.example.com.
- Client gọi nexus.internal.example thì certificate phải có DNS đó.
- Truy cập bằng IP yêu cầu SAN dạng IP Address tương ứng; SAN DNS không thay thế SAN IP.
- Wildcard chỉ khớp theo quy tắc wildcard certificate; không giả định *.example.com khớp nhiều tầng như a.b.example.com.

Không nên dùng Common Name cũ làm giải pháp thay SAN. Cấu hình URL, DNS và certificate phải thống nhất.

### 3.3. Certificate chain và trust

Ví dụ:

```text
Root CA: Example Corporate Root CA
  └── Intermediate CA: Example TLS Issuing CA
        └── Server certificate: repo.example.com
              SAN: DNS:repo.example.com
```

Client xác minh:
1. Certificate còn trong thời hạn Not Before/Not After.
2. Hostname trong URL khớp SAN.
3. Chữ ký certificate nối được tới CA được trust.
4. Certificate usage/EKU phù hợp TLS server authentication.
5. Certificate chain không bị revoke theo PKI policy áp dụng.

Nếu thiếu intermediate certificate, một số client có thể tải AIA hoặc có intermediate trong cache, nhưng client khác sẽ lỗi. Server/reverse proxy nên phục vụ full chain theo hướng dẫn CA.

### 3.4. Keystore và truststore không giống nhau

| Store | Chứa | Ai dùng |
|---|---|---|
| Inbound keystore | Private key + server certificate chain | Nexus Jetty hoặc reverse proxy |
| Outbound truststore | Trusted CA/certificate | Nexus khi kết nối remote TLS |
| Client truststore | CA/certificate được client tin | Maven/Java, OS, Docker, Node hoặc process cụ thể |

Không copy private key của server vào truststore client. Không phát tán private key tới developer/runner; chỉ phân phối CA certificate public khi cần trust nội bộ.

## 4. Chọn kiến trúc HTTPS inbound

Sonatype mô tả hai lựa chọn chính: reverse proxy phía trước Nexus xử lý HTTPS, hoặc cấu hình Nexus/Jetty tự nhận HTTPS. Reverse proxy là cách phổ biến được khuyến nghị cho nhiều triển khai production. [Sonatype — Configuring SSL](https://help.sonatype.com/en/configuring-ssl.html)

| Tiêu chí | Reverse proxy TLS termination | HTTPS trực tiếp tại Nexus |
|---|---|---|
| Certificate/private key đặt ở đâu | Reverse proxy/load balancer | Nexus keystore/Jetty |
| Quản lý certificate | Tập trung ở tầng edge | Theo cấu hình Nexus/Jetty |
| TLS tới Nexus | Có thể HTTP nội bộ hoặc HTTPS | HTTPS từ client tới Nexus |
| Phù hợp | Hạ tầng có ingress/load balancer chuẩn | Cài đặt đơn giản, không có edge proxy |
| Rủi ro cần quản lý | Header forwarding, backend network, timeout | Keystore, Jetty version/configuration, restart |

### 4.1. Mô hình reverse proxy

Khuyến nghị:
- Chỉ expose reverse proxy ra mạng client.
- Giới hạn Nexus HTTP backend vào private network/interface; không để port backend mở công khai.
- Proxy giữ nguyên Host và forward scheme/IP headers theo cấu hình.
- Nếu yêu cầu end-to-end encryption, dùng HTTPS cả từ proxy tới Nexus và xác minh certificate backend.
- Cấu hình upload body size/timeout đủ cho artifact lớn.
- Chỉ tin forwarded headers từ proxy đã kiểm soát; không để client ngoài tự giả mạo header.
- Dùng DNS hostname ổn định và certificate SAN khớp hostname.

### 4.2. Mô hình HTTPS trực tiếp

Dùng khi Nexus cần trực tiếp serve HTTPS:
- Tạo keystore chứa private key và certificate chain.
- Cấu hình Jetty HTTPS connector theo phiên bản Nexus.
- Chọn port HTTPS và firewall phù hợp.
- Cấu hình Base URL thành HTTPS.
- Kiểm thử browser, Maven/npm/Docker và REST client sau restart.
- Nếu có SNI/multiple certificates, làm theo hướng dẫn Jetty/Nexus đúng phiên bản.

**Chú ý phiên bản:** Nexus Repository 3.81 trở lên dùng Jetty 12. Cấu hình HTTPS trực tiếp cũ có thể cần cập nhật. Không sao chép file Jetty XML từ bản cũ sang bản mới mà không đối chiếu tài liệu release/configuration. [Sonatype — Configuring SSL](https://help.sonatype.com/en/configuring-ssl.html)

## 5. Cấu hình reverse proxy với Nginx

Ví dụ minh họa Nginx TLS termination tại repo.example.com, chuyển tiếp tới Nexus nội bộ đang nghe HTTP port 8081. Tùy triển khai, port/context path có thể khác.

```nginx
server {
    listen 443 ssl;
    server_name repo.example.com;

    ssl_certificate     /etc/nginx/tls/repo-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/repo-private.key;

    # Dung lượng upload tối đa cần phù hợp artifact lớn.
    client_max_body_size 1g;

    proxy_send_timeout 120s;
    proxy_read_timeout 300s;
    proxy_request_buffering off;
    proxy_buffering off;

    location / {
        proxy_pass http://127.0.0.1:8081/;

        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto https;

        proxy_pass_header Server;
    }
}
```

Điểm cần xác minh trước khi dùng:
- repo-fullchain.pem chứa server certificate và intermediate chain theo format Nginx yêu cầu.
- Private key khớp public key trong certificate.
- Nginx được build với SSL module và protocol/cipher theo baseline bảo mật hiện hành của tổ chức.
- Nexus backend port chỉ được reverse proxy và host nội bộ cần thiết truy cập.
- client_max_body_size và timeout đủ cho upload image/layer/archive lớn.
- Không thêm slash/context path khác với URI mapping Nexus.
- Nếu triển khai subpath như /nexus, proxy_pass và Nexus context path phải khớp.
- Nginx config cần kiểm tra bằng nginx -t rồi mới reload.

Sonatype cung cấp ví dụ reverse proxy Nginx/Apache, gồm Host, X-Forwarded-For, X-Forwarded-Proto, timeout và xử lý upload lớn. Cấu hình thật phải dựa trên topology và version đang chạy. [Sonatype — Run Behind a Reverse Proxy](https://help.sonatype.com/en/run-behind-a-reverse-proxy.html)

### 5.1. Vì sao cần forwarded headers?

Khi TLS kết thúc ở proxy, Nexus backend có thể chỉ nhìn thấy HTTP. Header X-Forwarded-Proto cho biết client ban đầu dùng HTTPS; Host giữ hostname public; X-Forwarded-For ghi lại địa chỉ client qua chain proxy.

Sai header hoặc Base URL có thể gây:
- Link trong UI tạo ra scheme http.
- Redirect tới URL sai.
- Callback/REST endpoint sai hostname.
- Cookie hoặc authentication redirect không đúng.
- Một số client nhận URL tải artifact không nhất quán.

Nexus phải chỉ tin forwarded headers từ reverse proxy đáng tin. Firewall backend và cấu hình proxy cần ngăn client bên ngoài gửi trực tiếp header giả.

### 5.2. Base URL

Sau khi public endpoint hoạt động:
1. Vào cấu hình Base URL theo UI/version.
2. Đặt URL public đầy đủ, ví dụ https://repo.example.com.
3. Nếu dùng context path, phản ánh path thật.
4. Kiểm tra link UI, redirect, email link và URL repository.
5. Kiểm tra Maven/npm/Docker/Helm endpoint từ mạng consumer.

Base URL không thay reverse proxy routing; cả hai phải thống nhất.

## 6. HTTPS trực tiếp với Nexus/Jetty

Dùng direct HTTPS khi không có reverse proxy hoặc architecture yêu cầu Nexus terminate TLS.

Quy trình tổng quát:
1. Tạo private key và CSR trong quy trình PKI đã duyệt.
2. Nhận server certificate từ CA cùng intermediate chain.
3. Đóng gói private key và chain thành keystore định dạng Nexus/Jetty hỗ trợ.
4. Đặt file ở vị trí bảo vệ; quyền đọc chỉ cho user chạy Nexus.
5. Cấu hình HTTPS connector theo tài liệu của đúng Nexus release.
6. Chọn port HTTPS và cập nhật firewall.
7. Restart theo change window.
8. Đặt Base URL thành HTTPS.
9. Test handshake, hostname, chain, browser và repository client.
10. Lập lịch gia hạn trước ngày hết hạn.

Ví dụ kiểm tra Java keystore:

```bash
keytool -list -v \
  -keystore /path/to/nexus-inbound-keystore.p12 \
  -storetype PKCS12
```

Lệnh chỉ đọc nội dung keystore; không ghi password trực tiếp vào shell history hoặc command log. Kiểm tra private key alias, chain length và validity.

Sonatype hướng dẫn direct Jetty HTTPS sử dụng keystore và cấu hình SSL connector trong Nexus properties/Jetty. Parameter cụ thể phụ thuộc version; từ Nexus 3.81 Jetty 12 có thay đổi so với cấu hình Jetty cũ. [Sonatype — Configuring SSL](https://help.sonatype.com/en/configuring-ssl.html)

## 7. Outbound TLS: để Nexus tin upstream

Inbound certificate giúp client tin Nexus. Outbound trust giúp Nexus tin remote HTTPS servers khi proxy fetch artifact, kết nối LDAPS, authentication realm hoặc service HTTPS khác.

### 7.1. Truststore trong Nexus UI

Sonatype hỗ trợ quản lý remote SSL certificates tập trung:
1. Mở **Settings → SSL Certificates**.
2. Account cần privilege nx-ssl-truststore.
3. Chọn **Add Certificate**.
4. Dùng **Load from server** với remote HTTPS URL hoặc **Paste PEM** theo quy trình PKI.
5. Xem Subject, Issuer và certificate details.
6. Xác minh certificate/CA với owner hoặc kênh PKI độc lập.
7. Chỉ sau khi xác minh mới chọn Add Certificate.
8. Thử proxy request hoặc outbound connection và theo dõi log.

Nexus có thể load certificate trực tiếp từ remote server và dùng HTTP proxy settings nếu cấu hình. Với TLS inspection, proxy doanh nghiệp thường ký lại certificate bằng CA nội bộ; cần trust CA inspection theo policy. [Sonatype — Configuring SSL](https://help.sonatype.com/en/configuring-ssl.html)

### 7.2. Trust CA hay trust leaf certificate?

Ưu tiên trust CA nội bộ được quản lý và có rotation process nếu mô hình PKI cho phép. Trust riêng leaf/server certificate có thể buộc cập nhật truststore mỗi lần certificate được renew. Không import root CA rộng hơn nhu cầu; trust anchor rộng làm tăng blast radius nếu CA bị xâm phạm.

Không nhập certificate chỉ vì trình duyệt hiển thị cảnh báo hoặc vì lệnh download certificate chạy thành công. Trước khi trust, kiểm tra fingerprint và issuer qua kênh độc lập.

### 7.3. Custom Java truststore

Quản lý trust bằng keytool/JVM property là phương án nâng cao. Ví dụ import CA vào truststore:

```bash
keytool -importcert \
  -alias internal-upstream-ca \
  -file internal-upstream-ca.pem \
  -keystore /data/nexus/custom-truststore.p12 \
  -storetype PKCS12
```

Sau khi tạo:
- Bảo vệ file và password.
- Cấu hình JVM trustStore/trustStorePassword theo tài liệu Nexus/runtime.
- Đảm bảo Nexus process có quyền đọc.
- Restart nếu thay đổi JVM startup properties yêu cầu.
- Test remote proxy repository.
- Ghi alias, fingerprint, CA owner và expiration.

Đừng đặt custom truststore rỗng/thay thế default truststore rồi vô tình loại bỏ public CA cần cho upstream khác. Cần hiểu cách runtime kết hợp trust anchor trước khi thay JVM defaults.

## 8. Outbound HTTP/HTTPS proxy

Nhiều môi trường chặn truy cập Internet trực tiếp. Nexus cần proxy server để tải Maven Central, npm registry, Docker Hub hoặc upstream khác.

Cấu hình qua **Settings → HTTP** theo UI/version:
- Bật HTTP Proxy hoặc HTTPS Proxy phù hợp.
- Nhập hostname/IP và port; host field không phải URL đầy đủ.
- Nếu proxy cần authentication, cấu hình credential phù hợp.
- Khai báo Hosts to Exclude nếu upstream phải đi trực tiếp.
- Cấu hình connection/socket timeout theo latency.
- Kiểm thử từng proxy repository từ Nexus server.

Nexus sử dụng HTTP(S) outbound cho remote repositories; Settings → HTTP quản lý global proxy, timeout, retries và user-agent customization. Người cần sửa cài đặt cần privilege nx-settings. [Sonatype — HTTP Request and Proxy Settings](https://help.sonatype.com/en/http-request-and-proxy-settings.html)

### 8.1. TLS-intercepting proxy

Một số proxy giải mã rồi mã hóa lại HTTPS bằng certificate do CA doanh nghiệp phát hành. Luồng:

```mermaid
flowchart LR
  N["Nexus outbound client"] -->|"TLS to corporate proxy"| P["TLS inspection proxy"]
  P -->|"TLS with upstream"| U["Public upstream"]
  CA["Corporate inspection CA"] -. "must be trusted by Nexus" .-> N
```

Nexus cần tin CA dùng để ký lại certificate. Nếu chỉ cấu hình HTTP proxy mà không trust CA, có thể gặp PKIX path building/unknown CA hoặc SSLHandshakeException.

Không tắt kiểm tra certificate để bỏ qua lỗi. Lấy CA từ đội network/PKI, verify fingerprint, import vào Nexus truststore và kiểm thử remote repository.

### 8.2. Auto-blocking proxy repository

Nexus có thể tự block proxy repository khi remote không khả dụng nếu Auto Blocking Enabled bật. Khi bị block, nội dung trong cache vẫn có thể phục vụ, nhưng Nexus không truy xuất remote để tìm component mới. Sau khi sửa network, kiểm tra trạng thái Blocked/Auto Blocking và remote status. [Sonatype — Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html)

## 9. Client trust: Maven, npm, Docker, Helm và curl

Certificate của Nexus phải được client tin. Trust trong Nexus server không tự cài CA vào laptop developer hoặc CI runner.

### 9.1. Maven/Java

Maven thường chạy trên Java runtime. Nếu Nexus dùng internal CA:
- Cài corporate CA vào OS/JVM truststore theo policy.
- Hoặc cấu hình truststore riêng qua JVM options cho Maven process.
- Kiểm tra Maven đang dùng JDK nào; không giả định JDK shell giống runtime trong runner.
- Giữ settings.xml/server credentials tách biệt khỏi truststore.

Kiểm tra:

```bash
keytool -printcert -sslserver repo.example.com:443
mvn -U dependency:get -Dartifact=org.example:demo:1.0.0
```

Maven debug có thể in URL hoặc cấu hình nhạy cảm; chỉ bật trong lab/log được kiểm soát và che credential trước khi lưu.

### 9.2. npm/Node.js

Node.js có thể dùng trust store khác OS tùy bản build/runtime và cấu hình. Cài CA nội bộ cho runner theo chính sách Node/OS đang dùng; xác minh đúng phiên bản Node và certificate behavior. Không dùng strict-ssl=false hoặc cấu hình bỏ xác minh TLS để chữa lỗi CA.

Kiểm tra từ cùng môi trường chạy npm:

```bash
npm config get registry
npm ping --registry=https://nexus.example.com/repository/npm-group/
```

Nếu dùng scope registry, kiểm tra URL đúng host/path và credential. TLS trust và npm authentication là hai lớp riêng.

### 9.3. Docker/OCI

Docker client/daemon phải tin CA của registry endpoint:
- Cài CA vào trust location mà Docker Engine/daemon trên OS hỗ trợ.
- Restart/reload daemon theo hướng dẫn platform.
- Nếu registry dùng port hoặc subdomain riêng, SAN phải khớp hostname client dùng.
- Với TLS termination tại reverse proxy, certificate phải phù hợp registry hostname và Docker routing.
- Không dùng insecure registry làm production workaround.

Kiểm tra login/pull từ đúng host:

```bash
docker login repo.example.com
docker pull repo.example.com/docker-group/library/alpine:3.20
```

Docker daemon có thể chạy trên host khác Docker CLI; trust certificate cần cài ở daemon host theo platform.

### 9.4. Helm OCI

Helm OCI dùng registry host và HTTP(S) trust của runtime/client. Xác minh CA trong trust store môi trường chạy Helm và kiểm tra login/pull từ đúng runner.

```bash
helm registry login repo.example.com \
  --username "$NEXUS_USER" \
  --password "$NEXUS_TOKEN"
```

Không nhầm lỗi certificate với 401/403. Nếu TLS handshake chưa thành công, Nexus chưa xử lý authorization ở tầng repository.

### 9.5. curl

```bash
curl --fail --show-error \
  --cacert ./corporate-root-ca.pem \
  https://repo.example.com/
```

Tùy chọn --cacert chỉ áp dụng cho lệnh curl này. Với public CA OS đã tin cậy, không cần tùy chọn. Tránh -k/--insecure vì nó tắt xác minh certificate và hostname.

## 10. Kiểm tra certificate và handshake

### 10.1. Kiểm tra từ client

```bash
openssl s_client \
  -connect repo.example.com:443 \
  -servername repo.example.com \
  -showcerts \
  -verify_return_error
```

- -connect: địa chỉ và port TCP.
- -servername: gửi SNI; quan trọng khi reverse proxy có nhiều hostname/certificate.
- -showcerts: hiển thị chain server gửi.
- -verify_return_error: làm test thất bại nếu verify có lỗi.

Xem leaf subject/SAN, issuer, validity, chain và verify return code. Chỉ nhìn CONNECTED không đủ kết luận certificate hợp lệ.

### 10.2. Kiểm tra certificate file

```bash
openssl x509 -in repo-server.pem -noout \
  -subject -issuer -dates -ext subjectAltName

openssl x509 -in repo-server.pem -noout -fingerprint -sha256
```

Đối chiếu fingerprint với giá trị từ CA/PKI owner qua kênh độc lập.

### 10.3. Kiểm tra trust Java

```bash
keytool -list -v \
  -keystore /path/to/truststore.p12 \
  -storetype PKCS12
```

Xác nhận alias, owner/issuer, validity và fingerprint. Đừng chỉ thấy alias tồn tại rồi coi trust đúng; alias có thể chứa nhầm certificate hoặc certificate hết hạn.

### 10.4. Kiểm tra HTTP sau TLS

```bash
curl -sS -D - -o /dev/null https://repo.example.com/
curl -sS -D - -o /dev/null \
  https://repo.example.com/repository/maven-public/
```

TLS có thể đã thành công nhưng HTTP vẫn trả 401/403/404 do authentication, authorization hoặc repository path. Tách handshake result khỏi HTTP response.

## 11. Quản lý certificate lifecycle

### 11.1. Trước khi triển khai

Kiểm tra:
- SAN có mọi hostname client dùng.
- Not Before/Not After hợp lệ.
- Key algorithm/size và signature algorithm theo PKI baseline.
- Server Authentication EKU phù hợp.
- Private key có quyền file hạn chế, không gửi qua chat/email.
- Intermediate chain đầy đủ.
- Fingerprint được xác nhận.
- DNS/load balancer trỏ đúng endpoint.
- Certificate store format/alias đúng.

### 11.2. Gia hạn và rotation

1. Theo dõi ngày hết hạn tự động.
2. Xin certificate mới trước hạn theo SLA PKI.
3. Xác minh SAN, issuer, chain và fingerprint.
4. Cập nhật certificate/keystore tại reverse proxy hoặc Nexus.
5. Kiểm tra private key match và file permissions.
6. Test config (ví dụ nginx -t) trước reload.
7. Reload/restart theo phương thức được hỗ trợ.
8. Kiểm tra từ nhiều loại client và runner.
9. Theo dõi handshake/HTTP error.
10. Thu hồi hoặc loại certificate cũ theo policy sau khi chuyển đổi ổn định.

Nếu dùng load balancer nhiều node, cập nhật mọi listener/backend cần thiết và kiểm tra từng endpoint. Certificate mới ở một node không có nghĩa toàn cluster đã cập nhật.

### 11.3. Backup và secret handling

- Backup keystore/private key được mã hóa và access controlled.
- Lưu CA chain/public certificate và thông tin renewal.
- Backup cấu hình reverse proxy và Nexus properties đã thay đổi.
- Lưu password keystore trong secret manager, không cùng chỗ với file backup.
- Kiểm thử restore.
- Giữ audit record người thay certificate và thời điểm.

Không chia sẻ private key để debug. Khi certificate/key bị lộ, revoke/rotate và điều tra theo incident procedure.

### 11.4. Nâng cấp Nexus và Java

Nexus 3.87.x trở lên chuyển sang bundled Java 21; truststore Java mặc định từ cài đặt trước không tự được tái sử dụng. Nếu đã thêm CA vào Java cacerts cho proxy repository, LDAP hoặc SAML, cần cấu hình lại certificate trust theo cách hỗ trợ của release mới. Nexus 3.81+ dùng Jetty 12, nên direct HTTPS connector cần được review khi upgrade. [Sonatype — Upgrade Nexus Repository](https://help.sonatype.com/en/upgrade-nexus-repository.html) [Configuring SSL](https://help.sonatype.com/en/configuring-ssl.html)

Không giả định upgrade giữ nguyên custom JVM truststore hoặc Jetty XML. Đưa certificate/trust configuration vào runbook upgrade và test inbound/outbound TLS sau upgrade.

## 12. Chẩn đoán lỗi HTTPS/TLS

| Lỗi/triệu chứng | Nguyên nhân có thể | Kiểm tra |
|---|---|---|
| PKIX path building failed | Client/Nexus không trust CA chain | Issuer, chain, truststore process |
| unable to find valid certification path | Thiếu CA/intermediate hoặc truststore sai | Full chain và alias |
| certificate_unknown / unknown_ca | Peer không trust certificate | Xác định lỗi ở client hay Nexus outbound |
| hostname mismatch | SAN không khớp hostname URL | URL, DNS, SAN và SNI |
| certificate has expired | Leaf/intermediate/root hết hạn | Kiểm tra từng certificate |
| handshake_failure | TLS protocol/cipher/SNI/client cert mismatch | OpenSSL, proxy/server log, client version |
| Browser chạy, Maven fail | JVM truststore khác OS/browser | JAVA_HOME/process runtime |
| Maven chạy, Docker fail | Docker daemon trust khác JVM | Cài CA ở daemon host |
| TLS inspection proxy lỗi | Nexus chưa trust inspection CA | Settings → SSL Certificates |
| UI trả URL http sau HTTPS | Forwarded proto/Base URL sai | Proxy headers và Base URL |
| Upload artifact lớn bị 413 | Reverse proxy body size thấp | Nginx client_max_body_size/load balancer |
| Upload timeout | Proxy timeout/buffering/connection limit | proxy_send/read timeout và Nexus logs |
| Reverse proxy 502 | Backend down, sai port/context hoặc TLS upstream lỗi | Curl từ proxy tới Nexus, proxy log |
| 404 sau TLS thành công | Sai repository path/base path | HTTP route và repo URL |
| Remote proxy bị block | Auto-blocking sau remote outage | Proxy status, remote health, cache |
| Sau upgrade lỗi outbound TLS | Java runtime/truststore thay đổi | Cấu hình lại CA và test remote |
| Certificate mới chỉ hoạt động một lúc | Node/replica chưa đồng bộ | Kiểm tra từng IP/backend |

### 12.1. Cây chẩn đoán

```mermaid
flowchart TD
  A["Client request tới Nexus"] --> B{"TCP connect được?"}
  B -->|No| C["DNS, route, firewall, listener, port"]
  B -->|Yes| D{"TLS handshake thành công?"}
  D -->|No| E["SAN, SNI, chain, expiry, truststore, protocol"]
  D -->|Yes| F{"HTTP status?"}
  F -->|401/403| G["Credential, realm, privilege"]
  F -->|404| H["Repository path, routing, context path"]
  F -->|413/502/504| I["Proxy body limit, backend, timeout"]
  F -->|2xx| J["Kiểm tra artifact/hash và client workflow"]
```

Với outbound proxy:
1. Kiểm tra Nexus kết nối được proxy host/port.
2. Kiểm tra proxy authentication.
3. Kiểm tra TLS inspection CA trong Nexus truststore.
4. Kiểm tra remote repository status và Auto Blocking.
5. Kiểm tra hostname/SNI, chain và validity certificate upstream.
6. Test request từ chính Nexus host/network path.

Không dùng curl insecure, tắt hostname verification hoặc tắt TLS validation làm biện pháp sửa lâu dài.

## 13. Checklist production

### Inbound
- [ ] Public hostname có DNS ổn định.
- [ ] Certificate SAN khớp hostname/port client dùng.
- [ ] Full chain được cấu hình.
- [ ] Private key được bảo vệ.
- [ ] TLS protocol/cipher theo baseline tổ chức.
- [ ] Backend Nexus không public bypass reverse proxy.
- [ ] Host/X-Forwarded-Proto/X-Forwarded-For đúng.
- [ ] Base URL và context path khớp.
- [ ] Body limit/timeout đủ artifact lớn.
- [ ] HTTP redirect/disable policy được kiểm tra.
- [ ] Maven/npm/Docker/Helm/REST client đã test.

### Outbound
- [ ] Nexus truy cập được remote qua network/proxy.
- [ ] Remote certificate chain được trust.
- [ ] TLS inspection CA được xác minh trước import.
- [ ] Credential proxy được lưu an toàn.
- [ ] Auto Blocking và cache behavior được hiểu.
- [ ] LDAPS/OIDC/remote repository được test.
- [ ] Upgrade Java/Nexus có truststore migration step.

### Lifecycle
- [ ] Có certificate owner và expiry monitoring.
- [ ] Có lịch renewal/rotation.
- [ ] Keystore/private key backup được mã hóa.
- [ ] Có rollback certificate/config.
- [ ] Có log/audit và runbook sự cố.
- [ ] Test certificate mới từ nhiều client.

## 14. Lab: HTTPS cho Nexus qua Nginx

**Mục tiêu:** client truy cập Nexus qua HTTPS; Nexus backend chỉ truy cập từ proxy; client trust CA; outbound proxy remote cũng hoạt động.

### Phần A — chuẩn bị certificate

1. Tạo CA lab và server certificate cho DNS repo.lab.example.
2. Đảm bảo SAN chứa đúng hostname.
3. Cung cấp intermediate chain nếu CA có intermediate.
4. Lưu private key ở vị trí hạn chế quyền.
5. Kiểm tra subject, issuer, SAN, dates và SHA-256 fingerprint.

### Phần B — Nginx termination

1. Cài full chain và private key vào Nginx.
2. Tạo server block HTTPS, proxy tới Nexus backend.
3. Forward Host, X-Real-IP, X-Forwarded-For và X-Forwarded-Proto.
4. Set upload size/timeout phù hợp.
5. Chạy nginx -t, reload.
6. Chặn truy cập trực tiếp backend từ mạng client.

### Phần C — client trust

1. Cài CA lab vào trust store của runner test.
2. Dùng OpenSSL s_client kiểm tra chain/SNI.
3. Dùng curl --cacert GET UI và repository URL.
4. Thử Maven/npm/Docker client trong môi trường lab.
5. Xác nhận client không cần bỏ certificate verification.

### Phần D — outbound trust

1. Tạo Raw/Maven proxy tới upstream HTTPS lab có CA nội bộ.
2. Thử request và ghi lỗi khi Nexus chưa trust CA.
3. Thêm CA qua Settings → SSL Certificates sau khi verify fingerprint.
4. Request lại artifact.
5. Kiểm tra remote status/log và tải artifact readback.

### Phần E — rotation

1. Cấp certificate mới có SAN giống endpoint.
2. Cập nhật reverse proxy.
3. Reload và kiểm tra chain/fingerprint mới.
4. Test browser, Java/Maven và Docker client.
5. Thu hồi certificate cũ theo policy.
6. Ghi change, expiry và rollback steps.

## 15. Câu hỏi tự kiểm tra

1. Inbound TLS và outbound TLS khác nhau ở endpoint nào?
2. Vì sao trust CA trong Nexus không tự làm laptop tin Nexus?
3. SAN khác Common Name thế nào?
4. Leaf certificate, intermediate và root CA liên kết ra sao?
5. Keystore khác truststore ở dữ liệu và mục đích nào?
6. Vì sao reverse proxy TLS termination thường được dùng trước Nexus?
7. Header X-Forwarded-Proto giúp Nexus nhận biết điều gì?
8. Vì sao cần giữ Host header và thống nhất Base URL?
9. HTTPS trực tiếp qua Jetty cần loại file/key nào?
10. Nexus 3.81+ thay đổi Jetty nào cần lưu ý?
11. Nexus outbound trust certificate tại UI nào?
12. Khi nào cần trust CA của TLS inspection proxy?
13. Vì sao không import certificate khi chưa kiểm fingerprint?
14. Maven truststore có thể khác browser/OS ở đâu?
15. Docker CLI và daemon có thể dùng trust context khác nhau thế nào?
16. Vì sao curl -k không phải cách sửa production?
17. 401/403 sau handshake khác PKIX failure ra sao?
18. Khi nào cần kiểm tra Nginx 413, 502 và 504?
19. Upgrade Nexus 3.87+ ảnh hưởng custom Java truststore thế nào?
20. Checklist nào cần hoàn tất trước khi rotate certificate?

## 16. Tài liệu chính thức

1. [Sonatype — Configuring SSL](https://help.sonatype.com/en/configuring-ssl.html) — inbound/outbound TLS, trust remote certificates, HTTPS trực tiếp và reverse proxy.
2. [Sonatype — Run Behind a Reverse Proxy](https://help.sonatype.com/en/run-behind-a-reverse-proxy.html) — Nginx/Apache, TLS termination, forwarded headers, upload/timeout và context path.
3. [Sonatype — HTTP Request and Proxy Settings](https://help.sonatype.com/en/http-request-and-proxy-settings.html) — outbound HTTP/HTTPS proxy, timeout và authentication.
4. [Sonatype — Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html) — truststore cho HTTPS proxy, blocked và auto-blocking.
5. [Sonatype — Upgrade Nexus Repository](https://help.sonatype.com/en/upgrade-nexus-repository.html) — Java runtime/truststore và HTTPS configuration khi nâng cấp.
6. [Sonatype — Docker Registry](https://help.sonatype.com/en/docker-registry.html) — Docker port connectors và reverse proxy SSL.
7. [OpenSSL — s_client](https://docs.openssl.org/master/man1/openssl-s_client/) — kiểm tra TLS handshake và certificate chain.
8. [Java keytool](https://docs.oracle.com/en/java/javase/21/docs/specs/man/keytool.html) — xem/import certificate và quản lý keystore/truststore.
9. [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446) — giao thức TLS 1.3.

> **Tiêu chí hoàn thành:** client kết nối HTTPS tới đúng hostname và xác minh full chain; reverse proxy hoặc Jetty cấu hình đúng; Nexus trust được upstream HTTPS; Maven/npm/Docker/Helm/REST clients hoạt động không tắt verification; certificate có owner, expiry monitoring, rotation, backup và rollback; lỗi TLS được phân biệt với lỗi HTTP/auth/repository.
