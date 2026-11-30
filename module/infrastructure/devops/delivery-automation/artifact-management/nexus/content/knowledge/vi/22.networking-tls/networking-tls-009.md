# Kiểm chứng các giao thức kho qua cùng hạ tầng mạng

## 1. Mục tiêu: một đường mạng, nhiều giao thức

Một Nexus Repository thường phục vụ nhiều loại client cùng lúc: Maven/Gradle tải dependency, npm tải và publish package, Docker/OCI pull image, curl tải file Raw hoặc Terraform/Helm truy cập registry. Các client này có thể dùng chung hostname HTTPS và reverse proxy, nhưng request path, authentication, upload, redirect và cách định tuyến repository không giống nhau.

Vì vậy, mở được giao diện Nexus qua trình duyệt chưa đủ chứng minh mọi protocol hoạt động. Reverse proxy có thể cho GET trang UI nhưng chặn PUT/POST, làm mất Authorization header, rewrite sai path hoặc timeout khi tải layer lớn. Docker còn cần registry routing riêng qua connector, host mapping hoặc path-based routing.

Bài học thuộc chương **Mạng và TLS** của module vận hành Sonatype Nexus Repository. Mục tiêu là thiết kế và kiểm chứng đường mạng end-to-end cho nhiều repository protocol, bao gồm TLS inbound, TLS outbound, reverse proxy, connector/routing, firewall, DNS và client trust store.

Sau bài này, bạn có thể:

1. Vẽ đường đi request từ client tới Nexus và từ Nexus tới upstream.
2. Phân biệt TLS inbound và TLS outbound.
3. Kiểm tra certificate chain, SAN, expiry, SNI và trust store.
4. Cấu hình reverse proxy và forwarded headers.
5. Phân biệt URL path routing của Maven/npm/Raw với Docker routing.
6. Xác minh HTTP method, body size, timeout, redirect và authentication.
7. Chạy smoke test độc lập cho Maven, npm, Docker và Raw.
8. Chẩn đoán DNS, firewall, TLS, proxy và protocol bằng bằng chứng.

> **Nguyên tắc:** Một endpoint HTTPS có thể phục vụ nhiều format, nhưng từng protocol phải được kiểm thử bằng client thực tế. Xác minh riêng DNS/TCP, TLS, routing, HTTP behavior, authentication, authorization và upload/download.

## 2. Kiến trúc mạng cần phân biệt

Một triển khai phổ biến đặt reverse proxy trước Nexus. Client chỉ biết hostname công khai; reverse proxy kết thúc TLS rồi chuyển tiếp request tới Nexus qua mạng nội bộ. Nexus có thể cần outbound HTTP/HTTPS proxy để truy cập upstream.

~~~mermaid
flowchart LR
  subgraph Clients["Client networks"]
    M["Maven / Gradle"]
    N["npm"]
    D["Docker / OCI"]
    R["curl / Raw"]
  end
  subgraph Edge["Ingress / DMZ"]
    LB["DNS / Firewall"]
    RP["Reverse proxy - TLS termination"]
  end
  subgraph Nexus["Repository network"]
    NX["Nexus Repository"]
    DB["Database"]
    BS["Blob store"]
  end
  subgraph Egress["Outbound network"]
    OP["HTTP / HTTPS proxy"]
    UP["Maven Central / npm / registries"]
  end
  M --> LB
  N --> LB
  D --> LB
  R --> LB
  LB --> RP
  RP -->|HTTP hoặc HTTPS nội bộ| NX
  NX <--> DB
  NX <--> BS
  NX --> OP --> UP
~~~

Có hai luồng TLS độc lập:

- **Inbound TLS:** client → reverse proxy hoặc Nexus. Certificate phải được client tin cậy và hostname phải khớp SAN.
- **Outbound TLS:** Nexus → upstream hoặc TLS-inspecting proxy. Trust store mà Nexus sử dụng phải tin certificate chain của remote/proxy.

Không nhầm certificate công khai của reverse proxy với CA mà Nexus cần cho kết nối outbound. Chúng bảo vệ hai phía khác nhau.

### 2.1. Ma trận kết nối

| Luồng | Source | Destination | Protocol | Cần kiểm tra |
|---|---|---|---|---|
| Client vào Nexus | Developer/CI runner | Reverse proxy | TCP 443/HTTPS | DNS, route, certificate, SNI |
| Reverse proxy vào Nexus | Reverse proxy | Nexus listener | TCP nội bộ | Forwarded headers, path, timeout |
| Docker registry | Docker daemon | Connector hoặc Docker route | HTTPS | Routing, certificate, registry API |
| Nexus ra upstream | Nexus node | Remote registry/repository | HTTPS | Egress firewall, proxy, JVM trust |
| Nexus tới HTTP proxy | Nexus node | Corporate proxy | HTTP/HTTPS | Proxy host/port, auth, bypass list |
| Nexus tới database | Nexus node | Database | TCP/TLS theo cấu hình | Network policy, trust, latency |
| Nexus tới blob store | Nexus node | Storage endpoint | HTTPS/TCP theo backend | Endpoint, credentials, timeout |
| Admin access | Admin workstation | Nexus UI/API | HTTPS | VPN/allowlist, auth, least exposure |

Mỗi luồng cần owner, hostname, port, DNS zone, network segment và phương pháp kiểm thử. Không mở database/blob-store port ra client network chỉ để sửa lỗi repository access.

## 3. DNS, route và firewall trước khi kiểm tra TLS

TLS handshake không thể thành công nếu client kết nối nhầm địa chỉ hoặc không tới được port.

### 3.1. DNS

~~~bash
nslookup nexus.example.org
nslookup docker.example.org
~~~

Đối chiếu kết quả từ developer workstation, CI runner, Kubernetes node/container runtime, Nexus server khi gọi upstream và network segment bên ngoài/VPN nếu được hỗ trợ.

Split-horizon DNS có thể trả IP khác nhau giữa nội bộ và bên ngoài. Ghi hostname, resolver và IP trả về; không kết luận từ một máy duy nhất.

### 3.2. Port reachability

Windows PowerShell:

~~~powershell
Test-NetConnection nexus.example.org -Port 443
Test-NetConnection nexus.example.org -Port 18443
~~~

Linux:

~~~bash
nc -vz nexus.example.org 443
nc -vz nexus.example.org 18443
~~~

Port thành công chỉ chứng minh TCP connect tới endpoint. Nó không chứng minh certificate hợp lệ, reverse proxy route đúng hay Nexus trả đúng repository.

### 3.3. Firewall và network policy

Với từng request path, xác minh source CIDR/runner subnet, destination IP/port, reverse proxy tới backend, Nexus egress tới upstream, security group/firewall/Kubernetes NetworkPolicy và đường trả về. Kiểm tra MTU, idle timeout, connection tracking khi upload/download dài.

Không mở cả dải port chỉ để thử. Xác định tuple source/destination/port từ log firewall rồi mở tối thiểu.

## 4. TLS inbound: client tin cậy endpoint nào?

Có hai cách chính để kết thúc TLS inbound:

1. **TLS termination tại reverse proxy:** proxy nhận HTTPS và forward tới Nexus qua HTTP hoặc HTTPS nội bộ.
2. **Nexus tự phục vụ HTTPS:** listener Nexus trực tiếp trình certificate cho client.

Sonatype khuyến nghị reverse proxy trong nhiều production deployment vì tập trung quản lý certificate và giảm công việc tùy biến keystore JVM. Cả hai mô hình đều cần client tin cậy CA chain và hostname khớp certificate.

### 4.1. Certificate phải đáp ứng gì?

| Trường | Ý nghĩa | Lỗi thường gặp |
|---|---|---|
| Subject Alternative Name (SAN) | DNS/IP identity được certificate xác nhận | Hostname client dùng không có trong SAN |
| Not Before / Not After | Thời gian hiệu lực | Certificate chưa có hiệu lực hoặc hết hạn |
| Issuer/chain | CA và intermediate ký certificate | Thiếu intermediate hoặc CA không được tin |
| Key Usage / Extended Key Usage | Mục đích sử dụng certificate | Certificate không phù hợp server authentication |
| SNI | Hostname client gửi trong TLS ClientHello | Proxy chọn nhầm certificate/default vhost |
| Private key | Khóa tương ứng certificate | Key sai hoặc permission không phù hợp |

Certificate cho nexus.example.org không tự động hợp lệ cho docker.example.org. Nếu dùng nhiều subdomain, cần certificate SAN đầy đủ hoặc wildcard được quản lý cẩn thận.

### 4.2. Kiểm tra chain và hostname

~~~bash
openssl s_client \
  -connect nexus.example.org:443 \
  -servername nexus.example.org \
  -showcerts \
  -verify_return_error </dev/null
~~~

Kiểm tra thời hạn và SAN:

~~~bash
openssl s_client -connect nexus.example.org:443 \
  -servername nexus.example.org </dev/null 2>/dev/null |
  openssl x509 -noout -subject -issuer -dates -ext subjectAltName
~~~

Kiểm tra HTTP sau handshake:

~~~bash
curl --fail --show-error --head \
  https://nexus.example.org/
~~~

Đọc verify return code, subject/issuer, chain/intermediate, SAN, NotBefore/NotAfter và certificate được trình ra theo đúng SNI. Không dùng tùy chọn bỏ xác minh certificate làm cấu hình production. Trong lab, nếu cần tách lỗi route khỏi trust, dùng CA test đã xác minh qua tùy chọn cacert.

### 4.3. CA nội bộ và client trust store

Nếu tổ chức dùng private CA, cài root/intermediate CA vào trust store của từng client/runtime:

- Browser/OS trust store.
- Java trust store của Maven/Gradle.
- Docker daemon trust configuration.
- Node.js/npm trust configuration.
- Python/pip hoặc curl CA bundle.
- Container runtime trên Kubernetes node.
- Terraform/Helm/Go nếu dùng trust store riêng.

Cài CA vào OS không đảm bảo mọi tool dùng nó. Java process có thể dùng trust store riêng; Docker daemon có thể dùng CA directory riêng theo registry hostname; container build process không nhất thiết thừa hưởng CA của host.

## 5. Reverse proxy: truyền đúng request và response

Reverse proxy phải preserve hostname/path theo thiết kế, chuyển forwarded headers và cho phép HTTP methods cần thiết. Ví dụ Nginx khái niệm:

~~~nginx
server {
    listen 443 ssl;
    server_name nexus.example.org;

    ssl_certificate     /etc/nginx/tls/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/privkey.pem;

    client_max_body_size 4g;

    location / {
        proxy_pass http://nexus-internal:8081;
        proxy_http_version 1.1;

        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Host $host;

        proxy_request_buffering off;
        proxy_buffering off;
        proxy_read_timeout 300s;
        proxy_send_timeout 300s;
    }
}
~~~

Đây là ví dụ định hướng, không phải cấu hình dùng nguyên xi cho mọi deployment. Điều chỉnh body limit, timeout, buffering và upstream TLS theo policy/network. Nếu proxy kết nối backend qua HTTPS, phải xác minh certificate backend và gửi đúng SNI/Host.

### 5.1. Header thường cần kiểm tra

| Header | Mục đích |
|---|---|
| Host | Hostname request mong muốn |
| X-Forwarded-Host | Hostname bên ngoài |
| X-Forwarded-Proto | Scheme bên ngoài, thường là https |
| X-Forwarded-For | IP client qua proxy chain |
| X-Real-IP | IP client theo cấu hình proxy |

Nexus hoặc thành phần phía sau có thể dùng forwarded info để sinh URL tuyệt đối, redirect hoặc metadata. Nếu X-Forwarded-Proto sai, client có thể nhận redirect sang HTTP hoặc URL có hostname nội bộ.

Chỉ tin forwarded headers từ reverse proxy được kiểm soát. Proxy cần ghi đè header từ client thay vì chuyển tiếp nguyên trạng.

### 5.2. Base URL và base path

Khi Nexus publish tại root hostname:

~~~text
https://nexus.example.org/
~~~

Các URL repository thường có dạng:

~~~text
https://nexus.example.org/repository/maven-public/
https://nexus.example.org/repository/npm-group/
https://nexus.example.org/repository/raw-releases/
~~~

Nếu publish dưới base path như /nexus/, kiểm tra Base URL capability/property và reverse proxy rewrite để Nexus sinh đúng URL. Không chỉ rewrite URI ở proxy mà bỏ qua URL Nexus tự sinh trong response, redirect hoặc metadata.

Base path còn ảnh hưởng một số client/format và Docker routing. Xác minh bằng request thật và URL trong metadata.

### 5.3. HTTP method và upload

Reverse proxy có thể cho GET/HEAD nhưng chặn PUT/POST/PATCH/DELETE. Test các method workflow cần:

| Protocol/workflow | Method hay gặp | Mục đích |
|---|---|---|
| Browser/UI | GET/POST | Trang UI/API |
| Maven | GET/HEAD, PUT/POST tùy endpoint/client | Resolve và deploy |
| npm | GET, PUT, POST | Metadata, tarball, publish |
| Docker Registry | GET, HEAD, POST, PATCH, PUT, DELETE tùy flow | Manifest và blob |
| Raw | GET/HEAD, PUT | Download/upload file |
| REST API | GET/POST/PUT/PATCH/DELETE tùy endpoint | Quản trị và component |

Không mở mọi method cho mọi path. Với Docker upload resumable, test POST khởi tạo, PATCH gửi chunk và PUT hoàn tất upload.

### 5.4. Body size, buffering và timeout

- HTTP 413: body size limit.
- HTTP 408/499: request timeout hoặc client ngắt.
- HTTP 502/504: proxy không kết nối/đợi được upstream.
- Upload dừng giữa chừng: buffering, disk temp space, connection reset hoặc idle timeout.
- Download chậm: proxy buffering, storage latency hoặc upstream throttle.

Thiết lập body limit và timeout theo artifact lớn nhất, số concurrent upload và băng thông. Không đặt vô hạn nếu có thể tạo rủi ro DoS hoặc cạn disk.

## 6. HTTPS outbound: Nexus kết nối upstream

Proxy repository cần Nexus truy cập remote host. Mạng outbound có thể đi trực tiếp hoặc qua corporate HTTP/HTTPS proxy. Đây là luồng khác với reverse proxy inbound.

### 6.1. Cấu hình HTTP/HTTPS proxy của Nexus

Trong HTTP/Proxy Settings của Nexus:

1. Enable HTTP Proxy hoặc HTTPS Proxy theo network.
2. Nhập hostname/IP proxy vào trường Host, không nhập nguyên URL.
3. Nhập port.
4. Cấu hình authentication nếu proxy yêu cầu.
5. Cấu hình Hosts to exclude để Nexus kết nối trực tiếp tới đích phù hợp.
6. Lưu và kiểm tra upstream cụ thể.

Phân biệt:
- Reverse proxy: nhận request client và chuyển tới Nexus.
- Outbound proxy: nhận request do Nexus phát ra để đi upstream.

Một server có thể vừa nằm sau reverse proxy vừa dùng outbound proxy, nhưng logs và cấu hình của hai luồng cần tách riêng.

### 6.2. TLS-intercepting proxy và lỗi PKIX

Corporate proxy có thể giải mã HTTPS và ký lại certificate bằng internal CA. Nexus mặc định tin các CA trong JVM cacerts; certificate do proxy nội bộ phát hành có thể không được tin.

Lỗi thường gặp:

~~~text
PKIX path building failed
unable to find valid certification path to requested target
SunCertPathBuilderException
~~~

Cách xử lý:

1. Xác minh HTTPS proxy có intercept TLS không.
2. Lấy root/intermediate CA chính thức từ đội network/security.
3. Xác minh fingerprint và nguồn CA qua kênh tin cậy.
4. Thêm CA vào trust store mà Nexus sử dụng theo tài liệu version/deployment.
5. Kiểm tra outbound request và nexus.log.
6. Ghi owner, expiry và quy trình rotate CA.

Không tải certificate tùy tiện từ kết nối lỗi rồi tin cậy mà không xác minh fingerprint. Tin cậy một CA nội bộ rộng là quyết định security, không đơn thuần là sửa lỗi.

### 6.3. Nexus trust store và JVM trust store

Nexus có giao diện quản lý SSL Certificates/Trust Store tùy phiên bản. Khi cài CA:

- Xác định đúng trust store mà outbound feature sử dụng.
- Xác minh CA chain và hostname remote.
- Không thêm leaf certificate thay cho CA nếu remote cert rotate thường xuyên.
- Theo dõi expiry của internal CA.
- Không ghi đè Java cacerts bằng file không rõ nguồn.
- Sau upgrade, xác minh trust store/custom JVM options còn được áp dụng.

## 7. Docker là ngoại lệ quan trọng về routing

Maven, npm và Raw thường dùng URL HTTP path có tên repository:

~~~text
https://nexus.example.org/repository/maven-public/
https://nexus.example.org/repository/npm-group/
https://nexus.example.org/repository/raw-releases/
~~~

Docker client không dùng cùng kiểu path /repository/<repo-name> trong image reference truyền thống. Docker image reference có hostname:port và namespace/image. Nexus vì vậy cần phương pháp routing Docker riêng.

### 7.1. Các phương pháp Docker routing

| Phương pháp | Cách hoạt động | Điểm cần chú ý |
|---|---|---|
| Reverse proxy | Map port/subdomain tới base path Docker repository | Không cần connector port cho từng repo; mapping nằm ở proxy |
| Path-based routing | Repository name nằm trong URL path | Mới từ Nexus 3.83.0; xác minh version và client |
| Port connectors (legacy) | Gán HTTP/HTTPS port cho từng Docker repository | Nên hạn chế số connector; Sonatype khuyến nghị dưới 20 |

Theo tài liệu Docker Registry, chỉ dùng một routing method tại một thời điểm. Không trộn port connector, reverse proxy và path routing ngoài thiết kế hỗ trợ/migration guide.

### 7.2. Docker qua reverse proxy

Ví dụ host mapping:

~~~text
https://docker.example.org
        |
        v
Reverse proxy
        |
        v
http://nexus-internal:8081/repository/docker-hosted
~~~

Client:

~~~bash
docker login docker.example.org
docker pull docker.example.org/team-a/payment-api:4.8.1
docker push docker.example.org/team-a/payment-api:4.8.2
~~~

Reverse proxy phải map đúng base repository path và giữ headers cần thiết. Nhiều repository cần hostname/subdomain hoặc port mapping duy nhất, có quản lý tập trung.

### 7.3. Docker qua port connector

Ví dụ:

~~~text
docker-hosted: 18443
docker-proxy: 18444
docker-group: 18445
~~~

Client:

~~~bash
docker login registry.example.org:18445
docker pull registry.example.org:18445/team-a/payment-api:4.8.1
~~~

Nexus connector có thể lắng nghe HTTPS trực tiếp hoặc HTTP sau reverse proxy SSL termination. Nếu proxy kết thúc TLS, Docker client vẫn kết nối HTTPS tới proxy; proxy forward HTTP tới connector nội bộ.

### 7.4. Docker certificate trust

Docker daemon cần tin certificate của hostname và port mà client dùng. Với Linux engine, thư mục CA có thể theo dạng:

~~~text
/etc/docker/certs.d/registry.example.org:18445/ca.crt
~~~

Trên Windows/macOS Docker Desktop, vị trí và cách trust CA theo phiên bản/engine khác nhau; làm theo tài liệu Docker tương ứng. Cài CA vào browser/OS không chứng minh Docker daemon đã tin certificate.

### 7.5. Kiểm thử Docker Registry API

~~~bash
curl --fail --show-error --include \
  https://docker.example.org/v2/
~~~

Endpoint có thể trả 200 hoặc 401 kèm WWW-Authenticate challenge tùy authentication. Điều quan trọng là TLS/route đúng và challenge URL/realm truy cập được. Nếu realm trả hostname nội bộ hoặc HTTP không đúng scheme, Docker login có thể lỗi dù /v2/ trả response.

Test thêm:

~~~bash
docker login docker.example.org
docker pull docker.example.org/team-a/network-smoke-test:0.1.0
docker push docker.example.org/team-a/network-smoke-test:0.1.1
~~~

Dùng image/tag lab; không ghi đè release thật.

## 8. Smoke test qua cùng hạ tầng

Một bộ kiểm thử phải chứng minh read và write cho từng format.

### 8.1. Maven

Resolve dependency qua group:

~~~bash
mvn -U dependency:get \
  -Dartifact=com.acme:network-smoke-test:1.0.0 \
  -DremoteRepositories=nexus::default::https://nexus.example.org/repository/maven-public/
~~~

Để test deploy, dùng hosted lab và server credential đã cấu hình; không dùng release repository production nếu chưa có artifact/version dành cho smoke test.

### 8.2. npm

Kiểm tra metadata:

~~~bash
npm view @acme/network-smoke-test version \
  --registry=https://nexus.example.org/repository/npm-group/
~~~

Publish package lab vào hosted endpoint:

~~~bash
npm publish --registry=https://nexus.example.org/repository/npm-hosted/
~~~

npm có thể dùng auth token trong .npmrc. Redact output và không in file cấu hình có secret.

### 8.3. Docker

~~~bash
docker login docker.example.org
docker pull docker.example.org/team-a/network-smoke-test:0.1.0
docker push docker.example.org/team-a/network-smoke-test:0.1.1
~~~

Kiểm tra manifest digest sau push và pull lại theo digest.

### 8.4. Raw

~~~bash
curl --fail --show-error --head \
  https://nexus.example.org/repository/raw-releases/network-smoke-test/manifest.json

curl --fail --show-error \
  --upload-file ./manifest.json \
  https://nexus.example.org/repository/raw-releases/network-smoke-test/manifest.json
~~~

Upload cần credential nếu repository private. Sau upload, download lại và so SHA-256.

### 8.5. Ma trận end-to-end

| Protocol | DNS/TLS | Read | Write | Bằng chứng |
|---|---|---|---|---|
| Maven | Hostname/chain hợp lệ | Resolve qua group | Deploy vào hosted lab | Artifact resolved/deployed |
| npm | Hostname/chain hợp lệ | Metadata/tarball | Publish package lab | Version trong hosted |
| Docker | Registry hostname/port và challenge hợp lệ | Pull image | Push image | Manifest/layer digest |
| Raw | HTTPS/path đúng | GET/HEAD file | PUT file | SHA-256 khớp |
| Terraform/Helm/khác | Hostname/CA/protocol riêng | Client command | Publish nếu workflow hỗ trợ | Client output/server logs |

Nếu một protocol lỗi, không kết luận cả hạ tầng TLS hỏng. Phân loại theo tầng: DNS, TCP, TLS, HTTP, reverse proxy route, Nexus repository mapping, authentication, authorization, format semantics hoặc storage.

## 9. Redirect, URL và response headers

Package manager có thể theo redirect hoặc nhận metadata chứa URL khác. Vì vậy UI hoạt động nhưng client vẫn gọi host/port không được allowlist.

~~~bash
curl -sS -D - -o /dev/null \
  https://nexus.example.org/repository/npm-group/
~~~

Theo dõi status code, Location, Content-Type, Content-Length, WWW-Authenticate, hostname/port trong absolute URL, scheme redirect và URL nội bộ có bị lộ hay không.

Không dùng curl -k làm kết luận certificate hợp lệ. Để tách route khỏi trust trong lab, dùng CA test đã xác minh qua tùy chọn cacert.

## 10. Quan sát và log

Khi client thất bại, thu thập cùng timestamp/timezone từ tất cả lớp:

| Lớp | Dữ liệu |
|---|---|
| Client | Command, version, endpoint, exit code, sanitized stderr |
| DNS | Resolver, hostname, IP |
| TCP/firewall | Source/destination IP, port, allow/deny/reset |
| TLS | SNI, issuer/SAN/expiry, handshake error |
| Reverse proxy | Access/error logs, upstream status/time, method/path |
| Nexus | nexus.log, request/access/audit logs theo cấu hình |
| Outbound proxy | CONNECT, upstream host, proxy auth, TLS inspection |
| Upstream | HTTP status, rate limit, availability, redirect |
| Storage | Blob store latency/capacity, IO error |

Bảo vệ log khỏi secret exposure. Authorization header, npm token, Docker credential và query parameter có thể chứa credential. Redact trước khi đính kèm incident/ticket.

### 10.1. Phân biệt mã lỗi

| Lỗi | Gợi ý tầng điều tra |
|---|---|
| DNS NXDOMAIN | DNS record/resolver |
| Connection refused | Service không listen hoặc port mapping sai |
| Timeout | Firewall drop, route, overloaded upstream hoặc proxy |
| TLS unknown CA / PKIX | Trust chain hoặc TLS inspection |
| Hostname mismatch | SAN/SNI/certificate |
| HTTP 301/302 | Base URL, forwarded scheme/host, redirect |
| HTTP 401 | Authentication/realm/credential |
| HTTP 403 | Authorization, repository policy hoặc WAF |
| HTTP 404 | Path/repository routing hoặc artifact absent |
| HTTP 413 | Proxy/request body limit |
| HTTP 429 | Rate limit ở proxy/upstream |
| HTTP 502/504 | Reverse proxy không kết nối/đợi được Nexus |
| Docker unauthorized | Registry challenge/realm/connector/auth |
| Maven PKIX | Java trust store/JVM egress path |
| npm ECONNRESET | Proxy, TLS, connection reuse hoặc network reset |

Status HTTP là manh mối, không phải kết luận nguyên nhân. So sánh client response, reverse proxy và Nexus logs để tìm nơi request dừng.

## 11. Certificate rotation và thay đổi mạng

TLS hoạt động hôm nay không đảm bảo certificate tiếp tục hợp lệ sau rotate. Lập inventory hostname/SAN, issuer/intermediate, NotAfter, private key owner, endpoint/client, trust store, người chịu trách nhiệm và thời gian overlap/rollback.

### 11.1. Quy trình rotate certificate

1. Phát hành certificate mới với SAN/chain hợp lệ.
2. Xác minh certificate/key pair và expiry.
3. Cài vào reverse proxy hoặc Nexus listener theo kiến trúc.
4. Reload service theo quy trình của sản phẩm/proxy.
5. Kiểm tra SNI và certificate endpoint thật đang trình ra.
6. Test browser, Maven, npm, Docker và curl.
7. Xác minh upstream trust nếu CA outbound cũng thay đổi.
8. Sau khi mọi client pass, thu hồi/bỏ certificate cũ theo policy.

Với private CA, phân phối CA mới trước khi server đổi certificate. Không xóa trust anchor cũ trước khi mọi endpoint đã chuyển xong.

### 11.2. Thay đổi reverse proxy hoặc hostname

Khi đổi hostname, port, base path hoặc routing, cập nhật DNS và SAN; Maven settings/POM, .npmrc, Docker daemon trust và registry address; CI variables; firewall allowlists; Docker routing; redirect và metadata URL. Ghi endpoint cũ/mới và rollback map.

## 12. Checklist triển khai production

| Nhóm | Điều kiện đạt |
|---|---|
| DNS | Endpoint resolve đúng từ mọi network cần dùng |
| Firewall | Chỉ mở source/destination/port cần thiết |
| Inbound TLS | SAN, chain, expiry và SNI hợp lệ |
| Client trust | Browser, Java, Docker, Node và tool khác tin CA |
| Reverse proxy | Preserve Host, forwarded headers và path |
| Request methods | GET/HEAD/PUT/POST/PATCH được kiểm tra theo workflow |
| Upload | Body limit, buffering, timeout phù hợp artifact size |
| Docker routing | Chọn một routing method và test |
| Outbound proxy | Nexus tới upstream qua egress path đúng |
| Outbound TLS | Nexus trust store tin upstream/proxy CA |
| Auth | Challenge/realm/redirect hoạt động, secret không lộ |
| Read/write | Maven/npm/Docker/Raw smoke tests đều thành công |
| Observability | Có client, proxy, Nexus và firewall logs |
| Certificate lifecycle | Owner, expiry monitor, rotation và rollback |
| Recovery | Có endpoint/route rollback và người phụ trách |

## 13. Troubleshooting theo tình huống

### 13.1. Browser mở Nexus nhưng Maven báo PKIX

Maven có thể dùng Java trust store khác browser. Kiểm tra JVM Maven thực tế, trust store được cấu hình, CA chain và TLS inspection. Import CA vào đúng trust store JVM sử dụng; không chỉ cài CA trên OS.

### 13.2. npm GET được nhưng publish thất bại

Có thể proxy chỉ cho GET/HEAD hoặc chặn body lớn, token bị loại bỏ, path publish không được route hoặc hosted role thiếu quyền. So sánh method/path/status ở proxy và Nexus; test PUT/POST bằng package lab.

### 13.3. Docker /v2/ có response nhưng login thất bại

Kiểm tra WWW-Authenticate challenge, realm URL, scheme, hostname, connector/routing và Docker CA trust. Realm có thể trả URL nội bộ hoặc HTTP; client sẽ thất bại khi không tới được token endpoint.

### 13.4. Docker pull được nhưng push timeout

Push layer lớn và resumable. Kiểm tra POST/PATCH/PUT, request buffering, body size, idle timeout, connector và blob store throughput. Kiểm tra từng upload route thay vì chỉ /v2/.

### 13.5. Nexus proxy không tải được upstream nhưng curl trên máy admin được

Nexus process có egress context riêng. Kiểm tra HTTP/HTTPS proxy settings, proxy auth, Hosts to exclude, JVM trust store, DNS/network policy của node và nexus.log. Curl trên workstation không chứng minh Nexus server có cùng route/trust.

### 13.6. Client nhận redirect sang HTTP hoặc hostname nội bộ

Kiểm tra X-Forwarded-Proto, X-Forwarded-Host, Host preservation, Nexus Base URL và base path. Xác minh proxy ghi đè forwarded headers từ client và Nexus sinh absolute URL đúng.

### 13.7. Một format hoạt động, format khác không

So sánh routing method, connector, HTTP method, body size, auth realm và client trust. Docker có routing riêng; Maven/npm/Raw thường dùng repository path. Không dùng test curl trang chủ thay tất cả smoke tests.

## 14. Bài thực hành: kiểm chứng nhiều protocol qua cùng hạ tầng

### Bài A — Kiểm tra TLS inbound

1. Xác định hostname Nexus và Docker endpoint.
2. Chạy DNS lookup từ workstation và CI runner.
3. Kiểm tra port 443 và connector port nếu có.
4. Chạy OpenSSL/curl với SNI chính xác.
5. Ghi SAN, issuer, expiry và verify result.
6. Xác nhận Java và Docker daemon tin CA.

### Bài B — Kiểm tra reverse proxy

1. Xem reverse proxy log cho GET UI.
2. Gửi GET repository endpoint.
3. Thử PUT/POST trên repository lab.
4. Xác minh Host, X-Forwarded-Proto và path.
5. Thử upload file nhỏ và file gần giới hạn dự kiến.
6. Kiểm tra timeout, 413, 502 và 504.
7. Đối chiếu proxy upstream status với Nexus logs.

### Bài C — Kiểm tra outbound proxy/TLS

1. Cấu hình outbound proxy trong Nexus lab.
2. Xác minh DNS và TCP từ Nexus tới proxy.
3. Yêu cầu component chưa có trong cache qua proxy repository.
4. Nếu TLS interception bật, thêm CA đã xác minh vào trust store phù hợp.
5. Kiểm tra nexus.log và upstream response.
6. So sánh khi hostname nằm trong Hosts to exclude.

### Bài D — Smoke test từng protocol

1. Maven resolve qua group và deploy vào hosted lab.
2. npm view metadata qua group và publish package lab.
3. Docker login/pull/push qua routing method đã chọn.
4. Raw GET/HEAD/PUT manifest lab.
5. Download lại và so checksum/digest.
6. Ghi kết quả theo protocol, endpoint, client version và timestamp.

### Tiêu chí PASS

| Tiêu chí | Bằng chứng |
|---|---|
| Network path | DNS, TCP và firewall route xác minh |
| Inbound TLS | Chain/SAN/SNI/expiry hợp lệ |
| Client trust | Java/Node/Docker/curl tin CA |
| Reverse proxy | Headers, path, method và body size đúng |
| Outbound TLS | Nexus tin upstream/proxy CA |
| Docker routing | Connector/reverse proxy/path routing đúng version |
| Maven/npm/Raw | Read và write smoke tests thành công |
| Observability | Log các lớp có timestamp tương quan |
| Certificate lifecycle | Rotation/rollback plan có owner |
| Security | Secret được redacted, không tắt TLS verification |

## 15. Câu hỏi tự kiểm tra

1. **Inbound TLS và outbound TLS khác nhau gì?** Inbound bảo vệ client tới Nexus; outbound bảo vệ Nexus tới upstream/proxy.
2. **Browser mở UI có chứng minh Maven/Docker hoạt động không?** Không; phải test client/protocol riêng.
3. **TLS termination tại reverse proxy cần client tin certificate nào?** Certificate proxy trình cho hostname client dùng.
4. **Vì sao Maven có thể PKIX dù browser không lỗi?** JVM Maven có thể dùng trust store khác OS/browser.
5. **TLS-inspecting proxy gây PKIX thế nào?** Proxy ký lại certificate bằng CA nội bộ Nexus chưa trust.
6. **X-Forwarded-Proto dùng làm gì?** Truyền scheme bên ngoài để backend sinh URL/redirect đúng.
7. **Docker dùng path /repository/<name> như Maven không?** Không; Docker cần connector, reverse proxy mapping hoặc path-based routing.
8. **Docker port connectors nên mở bao nhiêu?** Sonatype khuyến nghị dưới 20 connector/repository cho instance; cân nhắc reverse proxy.
9. **Docker path-based routing mới từ version nào?** 3.83.0 theo tài liệu hiện hành.
10. **Có thể dùng đồng thời mọi Docker routing method không?** Không; tài liệu chỉ cho phép một method tại một thời điểm.
11. **Vì sao GET thành công nhưng PUT thất bại?** Proxy/WAF có thể chặn method, body hoặc timeout upload.
12. **Outbound proxy khác reverse proxy thế nào?** Outbound đưa Nexus ra upstream; reverse proxy đưa client vào Nexus.
13. **HTTP 413 thường chỉ điều gì?** Body/request size limit ở proxy/gateway.
14. **Docker /v2/ trả 401 có nhất thiết là lỗi?** Không; có thể là challenge hợp lệ nếu realm truy cập được.
15. **Sau rotate certificate cần test gì?** SNI, SAN, chain, client trust và smoke tests mọi protocol.

## Tài liệu tham khảo chính thức

- [Sonatype – Configuring SSL](https://help.sonatype.com/en/configuring-ssl.html): TLS inbound và SSL termination.
- [Sonatype – Run Behind a Reverse Proxy](https://help.sonatype.com/en/run-behind-a-reverse-proxy.html): reverse proxy, forwarded headers, base URL và production considerations.
- [Sonatype – Docker Registry](https://help.sonatype.com/en/docker-registry.html): Docker routing methods, path-based routing từ 3.83.0 và port connectors.
- [Sonatype – Docker Repository Reverse Proxy Strategies](https://help.sonatype.com/en/docker-repository-reverse-proxy-strategies.html): port mapping, host mapping và giới hạn routing.
- [Sonatype – HTTP Request and Proxy Settings](https://help.sonatype.com/en/http-request-and-proxy-settings.html): outbound HTTP/HTTPS proxy, authentication và excluded hosts.
- [Sonatype – Trust SSL Certificate Issued by HTTP Proxy](https://support.sonatype.com/hc/en-us/articles/23899141705363-Repository-How-to-trust-the-SSL-certificate-issued-by-the-HTTP-proxy-server-in-Nexus-Repository-3): TLS interception và PKIX, cập nhật 24-03-2026.
- [Sonatype Support – Docker Repository Configuration and Client Connection](https://support.sonatype.com/hc/en-us/articles/115013153887-Docker-Repository-Configuration-and-Client-Connection): Docker connector, TLS trực tiếp và TLS termination ở reverse proxy.

*Hostname, port, repository, certificate path, artifact và credential trong ví dụ là giả định. Kiểm tra UI/API, routing options và trust-store behavior theo đúng Nexus version/edition và Docker client version. Trước production, chạy đầy đủ smoke tests bằng client thực tế trong từng network segment và lưu evidence đã redacted.*
