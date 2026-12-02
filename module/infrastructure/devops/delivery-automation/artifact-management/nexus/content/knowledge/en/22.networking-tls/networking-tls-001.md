# Đặt Nexus sau reverse proxy và xác định URL công khai

## 1. Mục tiêu và phạm vi

Trong production, Sonatype Nexus Repository thường chạy ở mạng nội bộ và được công bố ra ngoài qua reverse proxy như NGINX, Apache HTTP Server hoặc load balancer. Reverse proxy nhận HTTPS từ client, áp dụng TLS policy, sau đó chuyển request tới Nexus ở application port nội bộ.

Bài học thuộc chương **Mạng và TLS**, tập trung **đặt Nexus sau reverse proxy và xác định URL công khai**. Người vận hành cần thiết kế topology, chọn URL canonical, cấu hình Base URL/context path, chuyển tiếp header đúng, xử lý HTTPS termination, Docker routing, SSO callback, giới hạn upload/timeout và xác minh client thực tế.

Sau bài học, bạn có thể phân biệt URL công khai, URL backend và URL upstream; thiết kế reverse proxy cho root/subpath; cấu hình TLS và forwarded headers; xác định Base URL, application port và nexus-context-path; chọn Docker routing; tránh redirect sai host/HTTP downgrade/SSO callback lỗi; kiểm thử Maven, npm, Docker, REST API, UI và health endpoint.

> **Mốc đối chiếu:** 30/11/2026. Nội dung dựa trên tài liệu Sonatype về reverse proxy, runtime environment, Base URL, Docker routing và SSL. Menu/field có thể khác giữa Nexus One UI, Classic UI, edition và deployment; xác minh trên đúng build trước khi triển khai.

## 2. Topology: client → reverse proxy → Nexus

~~~mermaid
flowchart LR
    C["Browser / Maven / npm / Docker / CI"] -->|"HTTPS :443"| RP["Reverse Proxy / Load Balancer"]
    RP -->|"HTTP nội bộ :8081"| N["Nexus Repository"]
    N --> BS["Blob Store"]
    N --> DB["Database"]
    N -->|"HTTPS outbound"| UP["Remote registries / repositories"]
~~~

Reverse proxy có thể terminate TLS ở biên, quản lý chứng chỉ tập trung, giữ Nexus application port không public, giới hạn truy cập qua DNS/firewall/WAF, chuẩn hóa URL qua port 443 hoặc path, cân bằng tải trong deployment HA được cấp phép và áp dụng request size/timeout/rate-limit/access-log policy.

Sonatype khuyến nghị đặt Nexus sau proxy trong nhiều môi trường production. Proxy phải giữ đúng thông tin origin của request; nếu không, Nexus có thể sinh URL redirect/link sai scheme hoặc host.

### 2.1. Ba URL cần phân biệt

| Giá trị | Ví dụ | Được dùng bởi |
|---|---|---|
| **Public Base URL** | https://repo.example.com/ | Browser, Maven/npm/Docker/REST client |
| **Backend URL** | http://nexus01.internal:8081/ | Reverse proxy gọi Nexus |
| **Remote Storage URL** | https://repo.maven.apache.org/maven2/ | Nexus Proxy gọi upstream |

Không đặt backend URL làm public Base URL. Cũng không dùng Base URL thay Remote Storage URL của Proxy repository.

### 2.2. Chuẩn hóa public hostname

Chọn một URL canonical, ví dụ https://repo.example.com/. Quyết định DNS public/private, TLS SAN, split-horizon DNS cho CI runners, context path (root hay /nexus), và topology single node/HA. Đừng tạo nhiều public hostname cùng trỏ một Nexus nếu không có mục đích rõ ràng; mỗi hostname bổ sung kéo theo certificate, callback, token audience, Docker login và troubleshooting riêng.

## 3. URL công khai, Base URL và context path

### 3.1. Base URL

Base URL là URL Nexus dùng để tạo link ra bên ngoài. Nó quan trọng khi Nexus đứng sau proxy và application server chỉ nhìn thấy request nội bộ như HTTP hoặc hostname backend.

Ví dụ:

~~~text
Client -> https://repo.example.com/
Proxy  -> http://nexus.internal:8081/
~~~

Nếu Nexus tạo link từ backend request mà không nhận đúng forwarded headers/Base URL, client có thể nhận redirect tới http://nexus.internal:8081/ thay vì https://repo.example.com/.

Tài liệu Sonatype mô tả Base URL capability cho trường hợp Nexus đứng sau proxy; với release cũ trước 3.87, cấu hình Base URL được yêu cầu. Từ release mới hơn, Nexus có thể dựa trên forwarded headers khi Base URL không được đặt, nhưng vẫn phải bảo đảm proxy gửi headers đúng và capability không bị disable.

### 3.2. Cấu hình Base URL

Trong Nexus UI, tìm Settings/Administration → System → Base URL theo giao diện của build. Đặt URL public canonical:

~~~text
https://repo.example.com/
~~~

Nếu Nexus được expose dưới subpath:

~~~text
https://repo.example.com/nexus/
~~~

Base URL cần phản ánh URL client thực sự sử dụng, gồm scheme, hostname, port nếu không phải 443, và context path nếu có. Sau thay đổi, lưu cấu hình và kiểm tra link/redirect từ browser và REST API.

Không đặt Base URL là URL backend, IP node, hostname chỉ tồn tại nội bộ hoặc URL có port không được public.

### 3.3. Application context path

Mặc định Nexus context path là /. Có thể đổi trong file:

~~~text
<data-dir>/etc/nexus.properties
~~~

Ví dụ:

~~~properties
nexus-context-path=/nexus
application-port=8081
~~~

Sau thay đổi context path, restart Nexus theo quy trình. Reverse proxy cũng phải map chính xác /nexus/ tới cùng context path ở backend hoặc rewrite nhất quán theo hướng dẫn Sonatype.

**Không chỉ sửa proxy location thành /nexus mà để Nexus vẫn chạy context /** nếu không có rewrite/cấu hình được Sonatype hỗ trợ. Sai lệch thường gây redirect loop, 404 ở static assets, sai REST endpoint hoặc SSO callback.

### 3.4. Root path hay subpath?

| Mô hình | Public URL | Đánh giá |
|---|---|---|
| Root | https://repo.example.com/ | Đơn giản nhất, ít rewrite |
| Subpath | https://example.com/nexus/ | Có ích khi cùng hostname phục vụ nhiều app; cần đồng bộ context path/proxy |
| Subdomain | https://nexus.example.com/ | Tách DNS/TLS/app boundary rõ |

Ưu tiên root hoặc subdomain nếu có thể. Dùng subpath khi có lý do kiến trúc và đã test mọi client/format.

## 4. Forwarded headers: bảo toàn thông tin origin

Nexus cần biết client gọi vào scheme/host/port nào. Reverse proxy nên chuyển tiếp:

| Header | Ý nghĩa | Ví dụ |
|---|---|---|
| Host | Host header được giữ theo public hostname | repo.example.com |
| X-Forwarded-Host | Public host ban đầu | repo.example.com |
| X-Forwarded-Proto | Scheme client dùng | https |
| X-Forwarded-Port | Port public | 443 |
| X-Forwarded-For | Chuỗi client/proxy IP | IP client và proxy chain |
| X-Real-IP | Client IP proxy quan sát | 203.0.113.10 |

Tài liệu Sonatype gọi capability này là **HTTP Forwarded Headers**. Khi Nexus chạy sau reverse proxy, giữ capability enabled để Nexus sử dụng forwarded headers nhằm xác định request origin. Nếu disable, Nexus không dùng những giá trị proxy gửi để xác định nguồn request.

### 4.1. Trust boundary

Forwarded headers chỉ đáng tin khi request tới Nexus bắt buộc đi qua proxy được kiểm soát:

- Chặn client truy cập trực tiếp backend port từ mạng không tin cậy.
- Reverse proxy phải ghi đè hoặc chuẩn hóa forwarded headers nhận từ client; không chuyển nguyên header do Internet gửi vào.
- Nếu có nhiều proxy/load balancer, xác định proxy nào được tin và cách append/overwrite IP chain.
- Không dùng X-Forwarded-For chưa kiểm chứng làm định danh duy nhất cho security decision.

Nếu attacker gọi trực tiếp backend và tự gửi X-Forwarded-Proto: https hoặc X-Forwarded-Host, URL được tạo ra có thể bị giả mạo. Firewall và proxy trust boundary là phần bắt buộc của thiết kế.

## 5. HTTPS termination và TLS giữa các hop

### 5.1. TLS termination tại reverse proxy

~~~text
Browser/CLI --HTTPS--> Reverse Proxy --HTTP--> Nexus:8081
~~~

Ưu điểm: chứng chỉ public được quản lý ở proxy/load balancer; tập trung renew certificate và TLS policy; Nexus tập trung xử lý repository traffic; backend có thể chỉ bind/private-network.

Rủi ro: đoạn proxy → Nexus là HTTP nên phải nằm trong network segment tin cậy; forwarded headers phải được set chính xác; Nexus không được sinh link HTTP ra client; firewall chỉ cho proxy gọi application port.

### 5.2. TLS re-encryption hoặc end-to-end TLS

~~~text
Browser/CLI --HTTPS--> Reverse Proxy --HTTPS--> Nexus HTTPS connector
~~~

Đây là lựa chọn khi policy yêu cầu mã hóa cả đoạn nội bộ. Proxy phải trust certificate backend; Nexus phải có inbound HTTPS connector/certificate hợp lệ theo tài liệu. Không dùng certificate self-signed mà không cấu hình trust tương ứng ở proxy.

### 5.3. TLS passthrough

TLS passthrough để proxy/load balancer chuyển TCP TLS tới Nexus mà không terminate. Nexus phải sở hữu HTTPS connector/certificate và proxy chỉ routing theo khả năng hỗ trợ (ví dụ SNI/TCP load balancing).

Không nhầm TLS passthrough với termination. Với passthrough, proxy không thể chỉnh HTTP headers hoặc inspect HTTP path; forwarded headers không thể được thêm nếu chưa giải mã HTTP.

### 5.4. Chọn mô hình

| Mô hình | Khi phù hợp | Kiểm tra chính |
|---|---|---|
| Termination + HTTP backend | Backend private, network segment tin cậy | Firewall, forwarded headers, Base URL |
| Termination + HTTPS backend | Policy yêu cầu mã hóa cả hai hop | Backend certificate trust, hostname |
| TLS passthrough | Muốn giữ TLS tới Nexus | SNI/routing, cert Nexus, không chỉnh HTTP header |

## 6. Ví dụ NGINX cho Nexus ở root path

Ví dụ tham khảo cho public URL https://repo.example.com/, backend Nexus http://nexus.internal:8081/:

~~~nginx
server {
    listen 443 ssl;
    server_name repo.example.com;

    ssl_certificate     /etc/nginx/tls/repo.example.com.crt;
    ssl_certificate_key /etc/nginx/tls/repo.example.com.key;

    client_max_body_size 0;
    proxy_read_timeout 300s;
    proxy_send_timeout 300s;
    proxy_connect_timeout 60s;

    location / {
        proxy_pass http://nexus.internal:8081;
        proxy_http_version 1.1;

        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Host $host;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Port 443;

        proxy_request_buffering off;
    }
}
~~~

Đây là cấu hình tham khảo, không phải file production hoàn chỉnh. Thêm HTTP→HTTPS redirect, TLS protocol/cipher policy, access/error logs, HSTS nếu policy phù hợp, rate limit và security headers theo chuẩn tổ chức. Test NGINX config trước reload.

### 6.1. HTTP redirect sang HTTPS

~~~nginx
server {
    listen 80;
    server_name repo.example.com;
    return 301 https://$host$request_uri;
}
~~~

Không redirect Docker/CLI request sang host/path khác ngoài dự kiến. Kiểm tra Location header trong response.

### 6.2. Subpath mapping

Nếu public URL dùng /nexus/, cả NGINX và Nexus context path phải đồng bộ. Ví dụ minh họa khi Nexus được cấu hình context path /nexus:

~~~nginx
location /nexus/ {
    proxy_pass http://nexus.internal:8081/nexus/;
    proxy_http_version 1.1;

    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Host $host;
    proxy_set_header X-Forwarded-Proto https;
    proxy_set_header X-Forwarded-Port 443;
    proxy_request_buffering off;
}
~~~

Lưu ý dấu slash ở location và proxy_pass; NGINX URI replacement semantics có thể thay đổi path. Trước production, xác minh UI static resources, /service/rest/, repository paths, redirects, SSO ACS/callback và Docker API.

## 7. Upload lớn, buffering và timeout

Artifact upload có thể lớn và kéo dài hơn request UI thông thường. Reverse proxy phải hỗ trợ kích thước và thời gian upload phù hợp:

- client_max_body_size: giới hạn body NGINX nhận; 0 nghĩa không giới hạn ở directive này, nhưng không thay thế quota/policy ở tầng khác.
- proxy_request_buffering off: chuyển request body tới upstream khi nhận thay vì phải buffer toàn bộ trước; kiểm thử theo workload/storage.
- proxy_read_timeout: khoảng chờ đọc response từ upstream.
- proxy_send_timeout: khoảng chờ gửi request tới upstream.
- proxy_connect_timeout: thời gian thiết lập kết nối tới Nexus.

Sonatype Docker reverse-proxy examples dùng timeout dài hơn request UI cơ bản và tắt request buffering ở một số cấu hình. Không sao chép máy móc giá trị 300 giây; đo upload artifact lớn, tốc độ mạng, backend load và timeout của client/ingress.

### 7.1. Vì sao upload bị 413/502/504?

| HTTP status | Nguyên nhân phổ biến | Kiểm tra |
|---|---|---|
| 413 Request Entity Too Large | Body vượt giới hạn NGINX/WAF/load balancer | client_max_body_size, ingress body-size, WAF policy |
| 502 Bad Gateway | Backend đóng kết nối, sai upstream hoặc TLS handshake backend lỗi | proxy error log, backend health, DNS/port/certificate |
| 504 Gateway Timeout | Backend hoặc upload quá thời gian proxy chờ | timeout từng hop, Nexus task/load, client timeout |

Một request có thể qua nhiều lớp (CDN → WAF → LB → NGINX → Nexus). Kiểm tra giới hạn nhỏ nhất trên toàn tuyến.

## 8. Docker Registry: routing qua reverse proxy

Docker client yêu cầu registry endpoint theo chuẩn /v2/. Nexus hỗ trợ nhiều routing mode để chọn Docker repository tương ứng.

### 8.1. Các routing mode

| Routing mode | Ví dụ client address | Phạm vi |
|---|---|---|
| Path-based | repo.example.com/docker-hosted/my-image:1.0 | Từ **3.83**, hỗ trợ self-hosted và Cloud; Cloud chỉ dùng mode này |
| Subdomain | docker-hosted.repo.example.com/my-image:1.0 | Self-hosted Pro theo entitlement/configuration |
| Port connector | repo.example.com:18079/my-image:1.0 | Self-hosted; không hỗ trợ Cloud |
| Reverse-proxy mapping | docker.example.com → /repository/docker-hosted | Map ở proxy; không cần connector port riêng trong Nexus cho use case này |

**Chỉ dùng một routing method tại một thời điểm** theo tài liệu Docker. Nếu đổi mode, làm theo quy trình migrate routing method, cập nhật client config/DNS/cert và kiểm thử tag/manifest.

### 8.2. Path-based routing

Path-based routing được giới thiệu **New in 3.83.0**. Docker client đưa tên repository vào URL path:

~~~bash
docker login repo.example.com
docker pull repo.example.com/docker-proxy/library/alpine:3.20
docker tag app:1.0 repo.example.com/docker-hosted/team-a/app:1.0
docker push repo.example.com/docker-hosted/team-a/app:1.0
~~~

Đường dẫn chính xác phụ thuộc routing setting, repository name và image namespace. Reverse proxy phải giữ /v2/ và các URL path theo Docker Registry API; không strip repository segment ngoài ý muốn.

### 8.3. Reverse-proxy mapping

Sonatype mô tả cách map hostname/port công khai tới base path của Docker repository, thay cho tạo nhiều connector ports. Ví dụ:

~~~text
https://project-push.example.com
    -> http://nexus.internal:8081/repository/docker-hosted-project
~~~

Docker repository không cần cấu hình connector trong trường hợp mapping hoàn toàn tại reverse proxy. Host/subdomain hoặc port phải map rõ tới đúng repository base path. Wildcard TLS certificate có thể cần nếu có nhiều subdomain. Mapping ở proxy có thể khó quản lý/debug nếu không có inventory rõ ràng. Forwarded Host/Proto/Port phải tương ứng public endpoint.

### 8.4. Port connectors

Nexus khuyến nghị **giới hạn dưới 20 Docker port connectors** trên một instance do mỗi connector giữ tài nguyên để lắng nghe. Dùng reverse-proxy path/host mapping hoặc subdomain connector thay cho tăng connector vô hạn.

Tài liệu Docker có trường **Select Connector Port**, giới thiệu từ **3.94.0**, để gợi ý port còn trống tại thời điểm cấu hình. Port được gợi ý vẫn phải được xác minh network/firewall và không bảo đảm vẫn trống sau thời điểm check.

### 8.5. Docker TLS

Docker yêu cầu registry truy cập qua HTTPS với certificate hợp lệ hoặc được client tin cậy. Tài liệu Sonatype khuyến nghị quản lý SSL qua reverse proxy bên ngoài Nexus; Nexus không mặc định bật HTTPS connector vì cần cấu hình certificate.

Tránh hướng dẫn client dùng insecure registry trong production. Nếu môi trường lab buộc phải HTTP, giới hạn mạng và ghi rõ đây là cấu hình thử nghiệm.

## 9. SAML/OIDC và reverse proxy

SSO phụ thuộc callback URL, scheme, hostname, context path và cookie. Reverse proxy phải chuyển tiếp cùng context path giữa public proxy và Nexus instance. Sonatype cảnh báo nếu context path không nhất quán, SSO host headers có thể bị từ chối.

Kiểm tra SAML Entity ID và ACS URL dùng public hostname/scheme; OIDC Redirect URI trùng chính xác public callback URL; Forwarded Host/Proto phản ánh HTTPS public; cookie Secure/SameSite/Domain/Path phù hợp; reverse proxy không strip Set-Cookie, Cookie, query parameters hoặc POST body; và nếu SAML từ 3.89.0-09, cookie SAML2_AUTH_REQUEST được giữ trong browser flow.

Không đăng ký callback tới backend http://nexus.internal:8081 nếu người dùng truy cập public qua https://repo.example.com.

## 10. Reverse proxy cho REST API và health checks

Nexus REST API thường được expose cùng public Base URL, ví dụ:

~~~text
https://repo.example.com/service/rest/v1/status
~~~

Health endpoint dùng bởi load balancer phải được chọn theo tài liệu Nexus/build và quyền truy cập. Không expose mọi actuator/admin/debug endpoint ra Internet chỉ để LB health check.

Tách liveness (process có phản hồi), readiness (node đủ điều kiện nhận traffic: database/blob store/repository state) và external synthetic check (từ mạng client kiểm tra TLS, DNS, public URL và một thao tác read-only).

Không dùng request tải artifact lớn làm health check; điều này tạo tải và false alarm.

## 11. DNS, firewall và network segmentation

| Source | Destination | Port | Mục đích |
|---|---|---:|---|
| Client network/CI | Public proxy/LB | 443 | HTTPS tới Nexus |
| Proxy/LB | Nexus application | 8081 hoặc port cấu hình | Forward request nội bộ |
| Nexus | Upstream repositories | 443 (thường) | Proxy fetch |
| Nexus | LDAP/IdP | 636/443 theo endpoint | Outbound authentication/trust |
| Admin network | Nexus management path | Theo policy | Quản trị có kiểm soát |

Không public trực tiếp application port nếu reverse proxy là điểm kiểm soát được thiết kế. Backend Nexus chỉ nhận traffic từ proxy/load balancer và admin network phù hợp.

Nếu proxy chạy trên host khác, dùng DNS name ổn định; tránh hardcode node IP vào client config. Với HA, public LB phải health-check đúng backend và không route tới node đang maintenance.

## 12. Kiểm thử URL công khai end-to-end

### 12.1. DNS và TLS

~~~bash
nslookup repo.example.com
curl -I https://repo.example.com/
openssl s_client -connect repo.example.com:443 -servername repo.example.com
~~~

Xác minh DNS trả về endpoint dự kiến, certificate có SAN hợp lệ, chain được trust, expiry còn hạn và response không redirect sang backend URL.

### 12.2. Kiểm tra forwarded headers và Base URL

Thử login UI, mở repository link và gọi REST endpoint. Response Location hoặc URL trong nội dung không được chứa backend hostname, internal IP, application port không public hoặc scheme HTTP khi client dùng HTTPS.

Xác minh scheme public vẫn HTTPS và hostname canonical.

### 12.3. Client format smoke tests

| Client | Kiểm thử |
|---|---|
| Maven | Resolve dependency qua Group, deploy thử vào Hosted test |
| npm | npm install qua Group, publish package canary vào Hosted |
| Docker | docker login, pull qua Group, push image test qua Hosted |
| PyPI | pip install, Twine upload canary |
| APT/Yum | apt update hoặc dnf makecache qua endpoint dự kiến |
| REST | GET status/repository endpoint theo quyền read |

Thực hiện bằng client ở cùng vị trí network với consumer thật. UI login thành công không chứng minh Docker /v2/ hoặc Maven deploy route đúng.

## 13. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Nexus redirect về hostname nội bộ | Base URL sai hoặc forwarded Host thiếu | Đặt Base URL public, set Host/X-Forwarded-Host |
| HTTPS public nhưng link HTTP | X-Forwarded-Proto thiếu/sai hoặc capability disabled | Set proto=https, giữ HTTP Forwarded Headers enabled |
| URL có :8081 | Host/port backend bị dùng làm origin | Sửa forwarded host/port và Base URL |
| UI load nhưng CSS/JS 404 ở /nexus | Context path và proxy rewrite lệch | Đồng bộ nexus-context-path, location và proxy_pass |
| SSO callback bị từ chối | ACS/redirect URI dùng backend hoặc sai context path | Dùng public URL canonical; giữ cookie/body |
| Maven upload 413 | Proxy/WAF body-size limit | Tăng limit theo artifact size policy |
| Upload lớn 504 | Read/send timeout ngắn hoặc upstream chậm | Đo từng hop, chỉnh timeout; xem Nexus task/load |
| Docker /v2/ trả 404 | Routing mode, path rewrite hoặc repository connector sai | Kiểm tra routing method và proxy mapping |
| Docker login được nhưng push fail | Host/port/path mapping, permissions hoặc TLS | Kiểm tra registry URL và repository write privileges |
| Docker manifest/blob URL sai | Proxy rewrite/forwarded headers không nhất quán | Kiểm tra response headers và Docker reverse proxy rules |
| Nhiều connector làm Nexus chậm | Quá nhiều Docker connectors | Giảm dưới 20; chuyển sang proxy mapping/path-based |
| Backend TLS handshake fail | Nexus certificate hoặc proxy trust sai | Kiểm tra certificate chain, SAN, truststore |
| Client certificate verify failed | Client không trust public CA/chain thiếu | Sửa certificate chain; không tắt verification |
| Client dùng LAN được nhưng lỗi ngoài LAN | Split DNS, proxy path, firewall/NAT | So DNS, route, header và URL client |
| Forwarded IP sai | Header client không được proxy overwrite hoặc chain sai | Chuẩn hóa trust boundary và IP chain |

### 13.1. Debug theo từng hop

1. **Client → DNS:** hostname và IP có đúng không?
2. **Client → TLS endpoint:** certificate, SNI và HTTPS chain có hợp lệ không?
3. **Proxy → Nexus:** backend reachable, HTTP status và path có đúng không?
4. **Headers:** Host/Proto/Port có thể hiện public origin không?
5. **Nexus → repository:** route đúng format/repository và quyền không?
6. **Response:** Location, download URL, Docker manifest/layer URL có public URL không?

Thu thập timestamp, client version, hostname/path đã loại thông tin nhạy cảm, HTTP status, proxy access/error logs và Nexus request logs. Không gửi bearer token, cookie session hoặc Authorization header vào ticket.

## 14. Bài thực hành: expose Nexus qua HTTPS

**Bối cảnh:** Nexus self-hosted chạy ở nexus01.internal:8081. Công ty muốn public một URL https://repo.example.com/ cho browser, Maven, npm và REST API; Docker cần pull/push qua registry path-based.

### Nhiệm vụ A — lập topology

1. DNS repo.example.com trỏ tới reverse proxy/LB.
2. Proxy terminate TLS trên 443 bằng certificate được client trust.
3. Proxy forward tới Nexus application port 8081 trong private network.
4. Firewall chặn client truy cập trực tiếp Nexus backend.
5. Nexus Base URL đặt đúng public URL; HTTP Forwarded Headers enabled.
6. Xác định proxy có rewrite context path không; bài thực hành chọn root path.

### Nhiệm vụ B — cấu hình proxy

1. Cấu hình NGINX server name repo.example.com và TLS certificate.
2. Forward Host, X-Forwarded-Host, X-Forwarded-Proto, X-Forwarded-Port, X-Real-IP và X-Forwarded-For.
3. Tắt request buffering hoặc điều chỉnh theo upload profile.
4. Đặt body-size/timeout theo artifact size và SLA.
5. Reload NGINX sau khi kiểm tra syntax.

### Nhiệm vụ C — Docker path-based

1. Tạo Docker Hosted và Docker Group test theo routing path-based.
2. Dùng Docker client login qua public host.
3. Pull image từ Group và push image canary vào Hosted.
4. Kiểm tra /v2/ request, manifest và layer URLs.
5. Không thêm connector port nếu routing path-based đang được dùng.

### Nhiệm vụ D — kiểm tra lỗi

| Thử nghiệm | Kết quả mong đợi |
|---|---|
| Truy cập HTTPS UI | Thành công, certificate hợp lệ |
| Redirect sau login | Vẫn dùng https://repo.example.com |
| REST status endpoint | Trả response theo quyền |
| Maven resolve | Dependency tải qua public URL |
| Upload artifact lớn | Không bị 413/504 ngoài policy |
| Docker pull/push | Đúng repository và registry path |
| Gọi backend trực tiếp từ client | Bị firewall chặn |
| Giả X-Forwarded-Host từ client | Proxy ghi đè, không ảnh hưởng public origin |

**Tiêu chí đạt:** mọi client dùng một URL canonical, Nexus tạo link công khai chính xác, upload/download qua proxy hoạt động, Docker routing đúng, backend không public và logs đủ để trace từng hop.

## 15. Checklist production

- [ ] Đã chốt public canonical URL và DNS.
- [ ] Public Base URL phản ánh đúng scheme/host/port/context path.
- [ ] nexus-context-path và reverse proxy path nhất quán.
- [ ] HTTP Forwarded Headers capability được giữ enabled.
- [ ] Proxy overwrite forwarded headers từ nguồn không tin cậy.
- [ ] Backend application port chỉ nhận traffic từ proxy/admin network.
- [ ] HTTPS certificate, SAN, chain, expiry và renewal được kiểm tra.
- [ ] TLS termination/re-encryption/passthrough có trust boundary rõ.
- [ ] Upload body-size, buffering và timeout đáp ứng artifact lớn.
- [ ] Docker chỉ dùng một routing method; connectors được giới hạn.
- [ ] Docker /v2/, manifest/layer URLs và auth flow đã test.
- [ ] SAML ACS/OIDC redirect URI dùng public URL và cookie được giữ.
- [ ] REST/UI/repository client paths không redirect về backend.
- [ ] Health check không gây tải hoặc expose admin/debug endpoint.
- [ ] DNS, firewall, HA health check và split-horizon được ghi rõ.
- [ ] Có proxy access/error logs và Nexus logs tương quan timestamp.
- [ ] Có rollback config, certificate renewal và change owner.

## 16. Nguồn tham khảo chính thức

1. [Sonatype — Run Behind a Reverse Proxy](https://help.sonatype.com/en/run-behind-a-reverse-proxy.html): TLS termination, forwarding, Base URL, restricted ports, SSO và HA.
2. [Sonatype — Base URL Capability](https://help.sonatype.com/en/base-url-capability.html): public Base URL và forwarded headers.
3. [Sonatype — Configuring the Runtime Environment](https://help.sonatype.com/en/configuring-the-runtime-environment.html): application port và nexus-context-path trong nexus.properties.
4. [Sonatype — Docker Reverse Proxy Strategies](https://help.sonatype.com/en/docker-repository-reverse-proxy-strategies.html): Docker host/port mapping và reverse proxy examples.
5. [Sonatype — Docker Registry](https://help.sonatype.com/en/docker-registry.html): path-based routing từ 3.83, port/subdomain connectors và SSL.
6. [Sonatype — Configuring SSL](https://help.sonatype.com/en/configuring-ssl.html): inbound/outbound TLS và Jetty 12 từ 3.81.
7. [Sonatype — HTTP Request and Proxy Settings](https://help.sonatype.com/en/http-request-and-proxy-settings.html): outbound proxy/timeouts của Nexus.
8. [Sonatype — High Availability Deployments](https://help.sonatype.com/en/high-availability-deployments.html): load balancing và HA topology.

**Ghi nhớ:** reverse proxy là public entry point; Nexus application port nằm trong mạng nội bộ. Chọn một URL canonical, đồng bộ Base URL/context path, giữ HTTP Forwarded Headers enabled và chỉ tin headers do proxy kiểm soát. Docker cần routing mode riêng và chỉ dùng một mode mỗi lần. Luôn kiểm thử HTTPS, redirects, SSO, REST, upload lớn, Docker /v2/ và download URLs từ góc nhìn client thực tế trước khi cutover.
