# Cấu hình HTTP proxy cho kết nối ra ngoài

## Mục tiêu bài học

Nexus Repository thường chạy trong mạng doanh nghiệp không được phép kết nối Internet trực tiếp. Khi developer tải dependency từ Maven Central, npm registry hoặc PyPI qua repository proxy/group của Nexus, request ra upstream được thực hiện bởi **máy chủ Nexus**. Nếu firewall chỉ cho phép Internet qua proxy tập trung, Nexus cần được cấu hình outbound HTTP/HTTPS proxy để tải metadata và artifact từ remote repository.

Cấu hình đúng giúp Nexus kết nối upstream theo chính sách mạng, dùng xác thực proxy khi cần, bỏ qua proxy cho host nội bộ, tin cậy chứng thư TLS của proxy inspection và có log để điều tra. Cấu hình sai thường biểu hiện thành timeout, 407 Proxy Authentication Required, 403, DNS failure hoặc lỗi PKIX certificate.

Bài thuộc chương **Mạng và TLS** trong module vận hành Sonatype Nexus Repository để quản lý và phân phối artifact trong build/release. Sau bài học, bạn có thể:

- Phân biệt outbound proxy của Nexus với reverse proxy phía trước Nexus, proxy của Maven/npm client và proxy của hệ điều hành.
- Xác định luồng request từ consumer qua Nexus group/proxy tới upstream.
- Cấu hình riêng HTTP proxy, HTTPS proxy, host/port và proxy authentication trong Nexus UI.
- Khai báo host bypass proxy và hiểu rủi ro wildcard.
- Dùng HTTP Configuration REST API để đọc/cập nhật outbound settings trên bản self-hosted hỗ trợ API.
- Cấu hình proxy có TLS inspection và thêm CA proxy vào trust store phù hợp.
- Kiểm tra DNS, route, firewall, CONNECT, authentication, timeout và redirect allowlist.
- Dùng outbound-request.log và logger chẩn đoán để tìm remote request gây lỗi.
- Kiểm thử proxy bằng repository proxy thực tế và xây runbook vận hành/rollback.
- Tránh lộ proxy credential và áp dụng least privilege cho người quản trị settings.

> **Phạm vi:** Sonatype Nexus Repository 3.x self-hosted. Menu, REST API, security realm và chi tiết xác thực proxy tùy phiên bản/edition. Theo tài liệu Sonatype hiện hành, outbound HTTP settings nằm ở Settings → HTTP; REST API HTTP Configuration áp dụng cho Self-Hosted. Các hostname, tài khoản và địa chỉ trong ví dụ là giá trị giả định. Không ghi credential thật vào bài, Git hoặc log.

## 1. Phân biệt các loại proxy trong kiến trúc

Từ “proxy” được dùng ở nhiều vị trí. Cần xác định đúng thành phần đang mở kết nối trước khi thay đổi cấu hình.

| Loại proxy | Vị trí | Ai sử dụng? | Mục đích |
|---|---|---|---|
| **Nexus outbound HTTP/HTTPS proxy** | Giữa Nexus server và Internet/upstream | Tiến trình Nexus | Cho Nexus truy cập remote repository qua cổng mạng được kiểm soát |
| **Reverse proxy** | Phía trước Nexus (Nginx, Apache, load balancer) | Developer/CI truy cập Nexus | Công bố URL, TLS inbound, routing, load balancing |
| **Client proxy** | Trên máy developer hoặc CI runner | Maven, Gradle, npm, pip, Docker client | Cho client đi tới Nexus hoặc Internet |
| **OS/JVM proxy** | Môi trường máy chủ/container | Các ứng dụng hoặc thư viện tùy cấu hình | Proxy cho một số tiến trình; không mặc định thay thế HTTP settings của Nexus |

**Bài này cấu hình outbound proxy do Nexus dùng.** Cấu hình reverse proxy inbound không thay đổi outbound route của Nexus. Cấu hình HTTP_PROXY trên laptop cũng không chứng minh tiến trình Nexus đã dùng proxy.

### 1.1. Luồng request qua Nexus

~~~mermaid
flowchart LR
    Client["Maven / npm / pip client"] -->|"GET repository URL"| Nexus["Nexus group"]
    Nexus --> Hosted["Hosted member"]
    Nexus --> ProxyRepo["Nexus proxy repository"]
    ProxyRepo -->|"HTTP/HTTPS via outbound proxy"| Egress["Enterprise HTTP proxy"]
    Egress -->|"Allowed upstream traffic"| Remote["Maven Central / npm / PyPI"]
    Remote --> Egress
    Egress --> ProxyRepo
    ProxyRepo --> Nexus
    Nexus --> Client
~~~

Khi artifact đã nằm trong cache, Nexus có thể phục vụ consumer mà không fetch upstream cho request đó. Khi cache miss hoặc cần cập nhật metadata, Nexus proxy repository mới cần đi ra ngoài. Một lần curl từ laptop thành công không chứng minh server Nexus có cùng route, credential, DNS hay CA trust.

### 1.2. Ví dụ mạng

~~~text
Developer / CI
    |
    | HTTPS: https://nexus.example.org/
    v
Reverse proxy / Load balancer
    |
    | Internal HTTP/TLS
    v
Nexus Repository :8081
    |
    | Outbound HTTP/HTTPS
    v
Enterprise proxy: proxy.corp.example.org:8080
    |
    | Allowlisted destinations
    v
Remote repositories
    - repo.maven.apache.org
    - registry.npmjs.org
    - pypi.org / index.crates.io
~~~

Các host upstream minh họa. Firewall/network team phải cung cấp danh sách domain, port, DNS resolver và phương thức proxy thực tế. Không suy ra allowlist production từ ví dụ.

## 2. Chuẩn bị thông tin trước khi cấu hình

Thu thập các thông tin sau từ network/security team:

| Thông tin | Ví dụ minh họa | Cần xác minh |
|---|---|---|
| Proxy hostname | proxy.corp.example.org | DNS phân giải từ máy/container Nexus |
| Proxy port | 8080 | TCP listener và firewall |
| Proxy protocol | HTTP hoặc HTTPS proxy | Proxy endpoint hỗ trợ loại nào |
| Authentication | Không auth, Basic hoặc NTLM | Scheme, username, domain/host |
| Non-proxy hosts | nexus.internal.example.org, *.corp.example.org | Host thực sự cần kết nối trực tiếp |
| Upstream destinations | Maven Central, npm, PyPI | FQDN, port, redirects/CDN |
| TLS inspection | Có hoặc không | CA chain cần tin cậy |
| CONNECT policy | Tunnel tới 443 | Proxy có hỗ trợ HTTPS tunnel |
| Logging/retention | Proxy access log, Nexus outbound log | Owner và thời gian giữ log |

### 2.1. Xác định proxy host và port

Trường Host của Nexus nhận hostname hoặc địa chỉ IP, không điền URL đầy đủ:

~~~text
Host: proxy.corp.example.org
Port: 8080
~~~

Không nhập http://proxy.corp.example.org:8080/ vào trường Host nếu UI yêu cầu host riêng. Protocol và port được cấu hình riêng.

Không dùng localhost trừ khi proxy thực sự chạy trong cùng network namespace với Nexus. Trong container/Kubernetes, localhost thường chỉ chính container/pod Nexus.

### 2.2. Quyền quản trị

Tài liệu Sonatype nêu người dùng cần privilege nx-settings để xem/chỉnh HTTP settings. REST API có quyền riêng nexus:settings:read và nexus:settings:update. Chuẩn bị tài khoản quản trị tối thiểu, lưu cấu hình hiện tại vào change record trước khi đổi egress route. (Sonatype: https://help.sonatype.com/en/http-request-and-proxy-settings.html; https://help.sonatype.com/en/http-configuration-api.html)

## 3. Cấu hình outbound proxy trong Nexus UI

### 3.1. Mở HTTP settings

1. Đăng nhập bằng tài khoản có quyền nx-settings.
2. Mở **Settings → HTTP** (một số UI/phiên bản hiển thị dưới Server Administration/System).
3. Xem phần **Proxy Settings**.
4. Ghi lại trạng thái và giá trị hiện tại trước khi sửa.
5. Cấu hình HTTP, HTTPS, authentication và host bypass theo thông tin network team.
6. Save rồi chạy kiểm thử bằng repository proxy.

Tên/nhóm trường có thể khác giữa Nexus One UI và Classic UI; sử dụng tài liệu đúng phiên bản đang cài.

### 3.2. Cấu hình HTTP proxy

Trong HTTP Configuration:

- Chọn **Enable HTTP Proxy**.
- Nhập IP hoặc DNS name vào **HTTP Proxy Host** (không phải URL).
- Nhập **HTTP Proxy Port**.
- Nếu proxy yêu cầu xác thực, bật **Enable HTTP Authentication** và cung cấp credential.

Ví dụ:

| Field | Giá trị minh họa |
|---|---|
| Enable HTTP Proxy | Bật |
| HTTP Proxy Host | proxy.corp.example.org |
| HTTP Proxy Port | 8080 |
| Enable HTTP Authentication | Theo policy |
| Username / Password | Lấy từ secret vault |
| NTLM Host / Domain | Chỉ dùng khi proxy yêu cầu NTLM |

Một HTTP proxy thường nhận request HTTP trực tiếp và có thể xử lý HTTPS bằng CONNECT tunnel. Khả năng cụ thể phụ thuộc proxy server và policy doanh nghiệp.

### 3.3. Cấu hình HTTPS proxy

Nếu môi trường có HTTPS proxy endpoint riêng:

- Chọn **Enable HTTPS Proxy**.
- Nhập HTTPS Proxy Host và port.
- Nếu endpoint yêu cầu auth, bật Enable HTTPS Authentication và nhập thông tin.
- Xác nhận proxy endpoint có TLS certificate hợp lệ và Nexus tin cậy CA cấp chứng thư đó.

HTTP proxy và HTTPS proxy có thể là hai máy chủ/port khác nhau. Sonatype cho phép cấu hình riêng; trường Host là IP/DNS, không phải URL. (https://help.sonatype.com/en/http-request-and-proxy-settings.html)

### 3.4. Proxy authentication

Tùy proxy và Nexus version, tài liệu Sonatype mô tả xác thực bằng username/password hoặc NTLM hostname/domain. Không giả định mọi proxy hỗ trợ cùng cơ chế:

- **No authentication:** chỉ dùng nếu network team xác nhận proxy cho phép nguồn Nexus.
- **Basic:** dùng username/password; bảo vệ credential bằng TLS trên mạng không tin cậy.
- **NTLM:** cần đúng username, host và domain.
- **Proxy policy theo IP:** có thể không cần credential ứng dụng nhưng phải allowlist IP egress Nexus.

Không dùng tài khoản cá nhân làm proxy credential cho server chạy lâu dài. Tạo service identity có owner, quyền tối thiểu, expiry/rotation và audit.

## 4. Cấu hình host bypass proxy

### 4.1. Non-proxy hosts

Trường **Hosts to exclude from HTTP/HTTPS Proxy** cho phép Nexus kết nối trực tiếp tới host được khai báo. Request này bỏ qua proxy.

Ví dụ:

~~~text
nexus-metadata.internal.example.org
*.corp.example.org
mirror.infra.example.net
~~~

Sonatype cho phép thêm hostname và dùng ký tự wildcard *; ví dụ *.example.com. Xác nhận cách match của phiên bản thực tế và kiểm thử hostname gốc lẫn subdomain. (https://help.sonatype.com/en/http-request-and-proxy-settings.html)

### 4.2. Khi nào nên bypass?

Có thể bypass cho internal mirror, host quản trị nội bộ hoặc endpoint monitoring đã được phê duyệt. Không bypass host công cộng chỉ để “sửa nhanh” lỗi proxy.

Nếu đưa * hoặc suffix quá rộng vào non-proxy list, request có thể bỏ qua kiểm soát egress và firewall logging. Áp dụng allowlist nhỏ, có owner và review định kỳ.

### 4.3. Kiểm tra host bypass

| Host | Kỳ vọng | Bằng chứng |
|---|---|---|
| repo.maven.apache.org | Qua proxy | Proxy access log có request |
| registry.npmjs.org | Qua proxy | Proxy access log có request |
| mirror.infra.example.net | Direct nếu approved | Nexus outbound log và network flow |
| unknown-public.example | Theo default route/policy | Không tự thêm bypass |

Một request thành công nhưng không xuất hiện trong proxy log có thể do cache hit, non-proxy rule hoặc route khác. Dùng outbound-request log và proxy access log cùng thời điểm để phân biệt.

## 5. Timeout, retry và User-Agent

HTTP settings ngoài proxy còn kiểm soát request tới remote repositories. Theo tài liệu HTTP settings hiện hành của Sonatype, UI nêu các mặc định:

| Setting | Giá trị mặc định trong UI docs | Ý nghĩa |
|---|---:|---|
| Connection/Socket Retry Attempts | 2 | Số lần Nexus tự retry request thất bại |
| Connection/Socket Timeout | 20 giây | Chờ thiết lập kết nối ban đầu |
| Request Timeout | 20 giây | Chờ response sau khi kết nối |
| Keep Alive Duration | 30 giây | Giữ kết nối để tái sử dụng |
| Buffer Size | 8 KB | Kích thước buffer đọc/ghi |

HTTP Configuration API docs hiện hành có thể liệt kê default connection/socket timeout khác với trang UI; hãy đọc effective settings của instance thay vì hardcode giá trị tài liệu. (https://help.sonatype.com/en/http-request-and-proxy-settings.html; https://help.sonatype.com/en/http-configuration-api.html)

### 5.1. Timeout không chữa firewall deny

Tăng timeout chỉ hữu ích nếu remote/proxy phản hồi chậm nhưng có thể truy cập. Nếu DNS sai, proxy port đóng, route không tồn tại hoặc firewall drop request, tăng timeout chỉ làm chậm lỗi.

### 5.2. Retry không thay thế xử lý lỗi

Nexus tự retry một số lỗi I/O. Một số lỗi như UnknownHostException, ConnectException, SSLException hoặc NoRouteToHostException có thể không được retry cùng cơ chế. Xem log trước khi tăng retries; retry nhiều lần với lỗi cấu hình cố định chỉ tạo thêm lưu lượng và thời gian chờ.

### 5.3. User-Agent customization

Một số firewall/proxy yêu cầu hoặc phân loại request theo User-Agent. Nexus có setting append chuỗi tùy chỉnh vào User-Agent. Dùng giá trị ngắn, không chứa secret, ký tự điều khiển hoặc thông tin nhạy cảm. Trao đổi với network team trước khi thay đổi.

## 6. HTTP Configuration REST API

Với Nexus Repository **Self-Hosted**, Sonatype cung cấp HTTP Configuration API quản lý outbound HTTP settings. Đây là API cấu hình outbound, không phải repository component API.

### 6.1. Đọc cấu hình hiện tại

Endpoint:

~~~http
GET /service/rest/v1/http
~~~

Quyền cần có là nexus:settings:read. Ví dụ:

~~~bash
curl --fail --silent --show-error \
  --user "$NEXUS_ADMIN_USER:$NEXUS_ADMIN_PASSWORD" \
  -H "Accept: application/json" \
  "https://nexus.example.org/service/rest/v1/http"
~~~

Password fields trong response được redacted. Không coi giá trị redacted là credential cần gửi lại; quản lý secret qua vault và schema của instance.

### 6.2. Cập nhật cấu hình

Endpoint:

~~~http
PUT /service/rest/v1/http
Content-Type: application/json
~~~

Quyền cần có là nexus:settings:update. Body API có các phần nonProxyHosts, userAgent, timeout, retries, httpProxy và httpsProxy. Payload minh họa:

~~~json
{
  "nonProxyHosts": [
    "nexus-metadata.internal.example.org",
    "*.corp.example.org"
  ],
  "userAgent": "nexus-egress-prod",
  "timeout": 30,
  "retries": 2,
  "httpProxy": {
    "enabled": true,
    "host": "proxy.corp.example.org",
    "port": "8080",
    "authInfo": {
      "enabled": true,
      "username": "<PROXY_SERVICE_USER>",
      "password": "<INJECT_FROM_SECRET_STORE>",
      "ntlmHost": "",
      "ntlmDomain": ""
    }
  },
  "httpsProxy": {
    "enabled": true,
    "host": "proxy.corp.example.org",
    "port": "8080",
    "authInfo": {
      "enabled": true,
      "username": "<PROXY_SERVICE_USER>",
      "password": "<INJECT_FROM_SECRET_STORE>",
      "ntlmHost": "",
      "ntlmDomain": ""
    }
  }
}
~~~

Đây là payload minh họa theo schema tài liệu; field bắt buộc, empty/null và credential cần xác nhận với OpenAPI của instance. Trước khi PUT:

1. GET cấu hình hiện tại.
2. Lưu bản cấu hình đã redacted vào change record.
3. Chuẩn bị payload đầy đủ theo schema.
4. Xác nhận timeout/retry/non-proxy values cần được giữ.
5. Inject password từ secret manager trong môi trường automation an toàn.
6. PUT trong change window rồi GET lại để xác nhận.
7. Kiểm thử outbound request và ghi kết quả.

Không PUT payload rút gọn nếu API yêu cầu toàn bộ model; có thể làm mất non-proxy host, timeout hoặc User-Agent đang dùng. Không lưu body có password vào Git, ticket hoặc log.

### 6.3. Xóa HTTP settings

Tài liệu API có endpoint DELETE để xóa outbound HTTP settings và yêu cầu nexus:settings:update. Thao tác này có thể làm Nexus không còn đi qua proxy; không dùng làm cách reset thử nghiệm production. Nếu rollback, khôi phục cấu hình trước theo change record rồi xác minh kết nối upstream. (Sonatype: https://help.sonatype.com/en/http-configuration-api.html)

## 7. TLS inspection và trust certificate của proxy

### 7.1. Vì sao HTTPS lỗi PKIX sau khi bật proxy?

Một số enterprise proxy thực hiện TLS inspection: proxy kết thúc TLS tới client và tạo lại certificate cho hostname upstream bằng CA nội bộ. Nexus nhìn thấy certificate do proxy ký, không phải chain công khai ban đầu của remote host.

Nexus Repository mặc định tin các CA trong JVM cacerts; nếu CA proxy không có trong trust store Nexus sử dụng, request có thể lỗi:

~~~text
PKIX path building failed
SunCertPathBuilderException:
unable to find valid certification path to requested target
~~~

Sonatype Support cập nhật hướng dẫn trường hợp này ngày 24-03-2026 và đề xuất tin cậy CA của proxy theo trust store thay vì liên tục thêm từng leaf certificate upstream. (https://support.sonatype.com/hc/en-us/articles/23899141705363-Repository-How-to-trust-the-SSL-certificate-issued-by-the-HTTP-proxy-server-in-Nexus-Repository-3)

### 7.2. Lấy và xác minh CA certificate

Network/security team phải cung cấp CA certificate chính thức của TLS inspection proxy qua kênh được xác thực. Không lấy certificate bất kỳ từ kết nối rồi tin nó mà không xác minh issuer/fingerprint.

Hướng dẫn Sonatype minh họa dùng keytool qua proxy để in certificate chain:

~~~bash
keytool \
  -J-Dhttps.proxyHost=proxy.corp.example.org \
  -J-Dhttps.proxyPort=8080 \
  -printcert -rfc \
  -sslserver repo.maven.apache.org:443
~~~

Kết quả có thể chứa nhiều certificate. Xác minh certificate proxy CA với network/security team, đối chiếu fingerprint và issuer trước khi import. Phân biệt proxy CA với leaf certificate của repo.maven.apache.org.

### 7.3. Thêm CA vào Nexus trust store

Theo hướng dẫn Sonatype:

1. Mở **Server Administration → Security → SSL Certificates**.
2. Chọn **Add Certificate**.
3. Chọn **Paste PEM** hoặc chức năng import của phiên bản.
4. Paste PEM certificate đã xác minh.
5. Chọn **Load Certificate**.
6. Kiểm tra Issuer/Subject và nội dung.
7. Chỉ khi đúng CA đã phê duyệt mới chọn **Add Certificate to Truststore**.
8. Thử lại proxy repository qua HTTPS.

Không import certificate chỉ vì copy từ log lỗi; đây là thay đổi trust boundary. Nếu doanh nghiệp xoay CA định kỳ, cần lịch rotation, overlap, audit và quy trình gỡ CA cũ.

### 7.4. Nếu proxy không TLS inspection

Khi proxy chỉ tunnel HTTPS bằng CONNECT, Nexus xác thực certificate upstream theo trust chain bình thường. Không cần import CA proxy chỉ vì đã dùng HTTP proxy. Xác định proxy đang tunnel hay terminate/re-sign TLS trước khi thay trust store.

Không tắt SSL validation hoặc chuyển remote URL sang HTTP để né PKIX.

## 8. DNS, firewall và CONNECT

### 8.1. Kiểm tra từ đúng network namespace

Kiểm tra trên máy/container/pod đang chạy Nexus, không chỉ trên laptop:

- DNS phân giải proxy hostname.
- TCP tới proxy host/port thành công.
- Route tới proxy và upstream được policy cho phép.
- Firewall outbound của subnet/NAT IP Nexus được mở.
- Proxy cho phép nguồn Nexus và destination FQDN cần thiết.
- HTTPS proxy hỗ trợ CONNECT tới port 443 nếu dùng tunnel.

Ví dụ Linux:

~~~bash
getent hosts proxy.corp.example.org
nc -vz proxy.corp.example.org 8080
~~~

Kiểm tra HTTP proxy bằng curl:

~~~bash
curl -I \
  --proxy http://proxy.corp.example.org:8080 \
  https://repo.maven.apache.org/maven2/
~~~

Nếu proxy cần auth, sử dụng credential an toàn cho phép thử. Không dùng -k để bỏ certificate validation.

### 8.2. CONNECT và whitelist

Khi client truy cập HTTPS qua HTTP proxy, client thường gửi CONNECT để tạo tunnel. Proxy/firewall phải cho phép destination host:port. Repository có thể redirect sang CDN hoặc hostname khác; cần đọc outbound request log và proxy log để bổ sung allowlist đúng đích.

Không chỉ whitelist hostname ban đầu nếu redirect sang hostname khác. Không mở *.com hoặc * để giải quyết redirect; yêu cầu network team cung cấp FQDN đã quan sát và phê duyệt.

### 8.3. Kiểm tra proxy policy và egress IP

Nếu proxy chỉ allowlist IP nguồn, kiểm tra IP thực tế Nexus dùng khi outbound, NAT gateway và node failover. Trong HA/Kubernetes, từng node/pod có thể đi qua route/NAT khác nhau. Một node thành công không chứng minh mọi node có cùng egress policy.

## 9. Kiểm thử end-to-end bằng Nexus proxy repository

Kiểm tra cấu hình không dừng ở UI Save. Cần tạo request thực tế đi qua proxy.

### 9.1. Chuẩn bị repository proxy thử nghiệm

Dùng proxy repository đã cấu hình remote URL đúng format, ví dụ Maven Central proxy. Xác nhận repository online, remote URL chính xác, HTTP request settings riêng không override global ngoài dự kiến, cache test có thể làm cache miss và role người kiểm thử có read.

### 9.2. Kiểm thử cache miss

Chọn artifact/version chưa có trong proxy cache hoặc dùng test coordinate riêng. Từ client tải qua Nexus:

~~~bash
mvn -U dependency:get \
  -Dartifact=org.apache.commons:commons-lang3:3.17.0 \
  -DremoteRepositories=nexus-test::default::https://nexus.example.org/repository/maven-central-proxy/
~~~

Ví dụ coordinate và lệnh minh họa; dùng repository ID/URL phù hợp môi trường. Đối chiếu:

1. Client request đến Nexus.
2. Nexus outbound-request.log có URL upstream.
3. Enterprise proxy access log có request từ egress IP Nexus.
4. Nexus trả artifact cho client.
5. Lần tải thứ hai có thể là cache hit nên không phát sinh outbound request.

Cached artifact có thể khiến kiểm thử thành công dù outbound proxy đang sai. Phải xác định chắc request có cache miss và quan sát outbound log.

### 9.3. Kiểm thử HTTPS và authentication

Kiểm tra riêng upstream HTTP, upstream HTTPS, proxy auth, host bypass, redirect/CDN và TLS inspection/CA trust. Ghi status, latency, bytes, request ID/thread ID và thời điểm để đối chiếu log.

## 10. Chẩn đoán outbound request

### 10.1. outbound-request.log

Sonatype ghi nhận từ Nexus Repository **3.59.0**, file outbound-request.log được dùng để theo dõi outbound HTTP requests. Log ghi method, URL, status code, bytes gửi/nhận, response time và thread context. Theo hướng dẫn Sonatype, log xoay vòng hằng ngày và mặc định giữ 90 ngày compressed logs. Đây là log quan trọng để nối inbound request với outbound request của proxy repository. (https://support.sonatype.com/hc/en-us/articles/115015441707-How-to-Debug-Outbound-HTTP-Requests-in-Repository-3)

Ví dụ mẫu:

~~~text
[time] - "GET https://repo.maven.apache.org/maven2/... HTTP/1.1" 200 ...
[time] - "GET https://repo.maven.apache.org/maven2/... HTTP/1.1" 407 ...
~~~

407 thường là tín hiệu proxy authentication. 3xx cho biết redirect; 403 có thể đến từ proxy policy hoặc upstream. Xem proxy access log để xác định nơi tạo response.

### 10.2. Logger outbound chi tiết

Có thể bật logger org.sonatype.nexus.httpclient.outbound ở DEBUG thông qua Logging Configuration để xem request/response summary. Tài liệu Sonatype từ 3.59.0 ưu tiên outbound-request.log cho tracing cơ bản; chỉ bật DEBUG ngắn hạn khi cần thêm dữ liệu.

Nếu bật detailed header logging, kiểm tra nguy cơ log header nhạy cảm như Authorization/cookies/proxy auth. Hạn chế thời gian, quyền đọc log và retention. Trả logger về INFO sau điều tra. (Sonatype: https://support.sonatype.com/hc/en-us/articles/115015441707-How-to-Debug-Outbound-HTTP-Requests-in-Repository-3)

### 10.3. Ghép inbound và outbound

Dùng timestamp/thread ID/URL để nối request.log hoặc inbound log, outbound-request.log, proxy access log, firewall/NAT flow log và upstream response. Nếu inbound GET group không có outbound request, có thể artifact được phục vụ từ hosted/cache hoặc request bị từ chối trước fetch. Nếu có outbound URL nhưng proxy log không có, kiểm tra non-proxy hosts, routing và node egress.

## 11. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| 407 Proxy Authentication Required | Credential/NTLM sai hoặc proxy yêu cầu auth khác | Xác minh secret, domain/host và scheme |
| 403 từ proxy | User/IP/URL không allowlist, policy chặn CONNECT | Đọc proxy access/security log |
| UnknownHostException cho proxy | DNS không phân giải hostname | Kiểm tra DNS từ container/pod Nexus |
| Connection refused | Port sai, proxy listener down hoặc firewall reject | Kiểm tra TCP host/port |
| Connect timed out | Firewall drop, route/NAT hoặc proxy quá tải | Kiểm tra route, firewall flow, proxy load |
| NoRouteToHostException | Mạng không có route hoặc router/firewall chặn | Kiểm tra subnet, gateway, egress |
| PKIX path building failed | Nexus không tin CA proxy TLS inspection/upstream | Xác minh CA và import truststore |
| HTTP 502/504 | Proxy không kết nối upstream hoặc timeout | Kiểm tra DNS, route, proxy health |
| Redirect 3xx rồi fail | Host redirect/CDN chưa allowlist hoặc TLS khác | Xem outbound URL chain |
| Maven proxy không tải nhưng UI online | Cache hit, credential/HTTP setting riêng, upstream path | Kiểm thử cache miss và outbound log |
| Một số node lỗi, node khác tốt | Egress IP, DNS, CA trust hoặc config khác nhau | So từng node/pod và proxy/firewall log |
| Bypass host vẫn đi qua proxy | Pattern không match hoặc URL dùng alias khác | Kiểm tra hostname thực trong outbound log |
| Request chậm rồi timeout | Socket/request timeout thấp hoặc proxy/upstream chậm | Phân biệt connect time và response time |

### 11.1. Phân biệt 407, 403 và 502

- **407:** proxy yêu cầu xác thực hoặc credential không hợp lệ.
- **403:** proxy hoặc upstream từ chối theo policy/identity. Kiểm tra response header/body và log nơi phát sinh.
- **502/504:** proxy gateway không lấy được response hợp lệ từ upstream hoặc chờ quá timeout.

Không xử lý cả ba bằng cách tăng timeout hoặc mở firewall rộng. Xác định response do proxy hay upstream tạo trước.

### 11.2. PKIX và certificate chain

Khi có TLS inspection, xác minh CA proxy. Nếu không có inspection, kiểm tra certificate chain upstream, hostname/SAN, expiry và JVM trust store. Không import leaf certificate tùy tiện và không tắt trust validation.

### 11.3. Proxy chạy được nhưng repository vẫn offline

Có thể remote repository bị block, remote URL sai hoặc lỗi nằm ở credential/format-specific HTTP settings chứ không phải global proxy. Kiểm tra trạng thái proxy repository, URL, block outbound option, authentication của remote và outbound-request.log.

## 12. Vận hành an toàn và quản lý thay đổi

### 12.1. Bảo vệ proxy credential

- Dùng service account riêng cho Nexus outbound proxy.
- Lưu password/token trong secret manager hoặc cơ chế cấu hình được bảo vệ.
- Không commit JSON payload có password vào Git.
- Không ghi Authorization/proxy credential vào log.
- Cấp quyền sửa HTTP settings chỉ cho platform/network admin.
- Rotate credential theo lịch và sau incident.
- Kiểm thử credential mới trước khi revoke credential cũ nếu cần chuyển đổi không gián đoạn.

### 12.2. Least privilege cho egress

Outbound proxy tạo đường ra Internet tập trung cho Nexus; proxy policy cần giới hạn IP/NAT identity, FQDN/port upstream, CONNECT destinations, user/service được phép, TLS inspection/CA và logging/alert. Không mở toàn bộ Internet chỉ vì Nexus cần lấy dependency; xây allowlist theo format/upstream thực sự dùng.

### 12.3. Rollback

1. Ngừng thay đổi tiếp theo và giữ log.
2. Xác định request nào lỗi, từ node nào, response do proxy hay upstream.
3. Nếu cần, khôi phục outbound settings trước change.
4. Xác minh DNS/firewall/auth/CA trước khi thử lại.
5. Chạy cache miss test và kiểm tra proxy/outbound log.
6. Ghi nguyên nhân, scope, remediation và owner.

Không xóa cache/blob store để chữa lỗi mạng. Cache hit có thể che lỗi tạm thời; cần xác minh cache miss sau rollback.

## 13. Bài tập thực hành

### Bài 1 — Cấu hình outbound HTTP proxy

Network team cung cấp proxy proxy.corp.example.org:8080, yêu cầu Basic authentication:

1. Xác nhận DNS/TCP từ host/pod Nexus.
2. Cấu hình HTTP Proxy trong Settings → HTTP.
3. Điền credential service account từ secret store.
4. Save và xác minh settings.
5. Thực hiện cache miss tới Maven proxy và kiểm tra outbound/proxy logs.

**Kết quả:** Nexus gửi request qua proxy, xác thực thành công và artifact được phục vụ qua repository URL.

### Bài 2 — Cấu hình HTTPS proxy và non-proxy host

Cấu hình HTTPS proxy riêng, thêm mirror.infra.example.net vào bypass. Kiểm thử một host public qua proxy và một host nội bộ direct. Lưu bằng chứng network/proxy log.

### Bài 3 — Sửa lỗi 407

Một Maven proxy trả 407 sau khi bật outbound proxy. Xác định credential thiếu/sai hay dùng sai NTLM domain. Phân biệt proxy authentication với remote repository HTTP authentication.

### Bài 4 — Sửa lỗi PKIX do TLS inspection

Proxy thực hiện TLS inspection và Nexus báo PKIX path building failed. Lập quy trình nhận CA từ security team, xác minh fingerprint/issuer, import Nexus SSL Truststore và kiểm tra HTTPS. Giải thích vì sao không dùng curl -k hoặc tắt certificate validation.

### Bài 5 — Điều tra redirect 302

Proxy log cho thấy Nexus truy cập repo.maven.apache.org, nhận redirect sang CDN rồi bị 403. Dùng outbound-request.log để tìm URL redirect, trao đổi allowlist, test lại và lưu bằng chứng.

### Bài 6 — HTTP Configuration API

Dùng GET /service/rest/v1/http lưu cấu hình hiện tại; soạn PUT payload có proxy, timeout, retry và nonProxyHosts; kiểm tra password redaction; cập nhật trên staging; GET lại và test. Nêu rủi ro nếu PUT payload bỏ sót field hiện có.

## 14. Checklist nghiệm thu

- [ ] Đã phân biệt outbound proxy, reverse proxy và client proxy.
- [ ] Proxy hostname/port và protocol được network team xác nhận.
- [ ] DNS/TCP/route/firewall từ đúng node/pod Nexus đã kiểm tra.
- [ ] HTTP và HTTPS proxy được cấu hình theo kiến trúc thực tế.
- [ ] Proxy authentication dùng service credential/NTLM đúng yêu cầu.
- [ ] Non-proxy hosts là allowlist nhỏ, có owner và review.
- [ ] Không dùng wildcard bypass quá rộng.
- [ ] Timeout/retry phù hợp; không dùng timeout để che firewall deny.
- [ ] User-Agent chỉ thêm khi firewall/proxy yêu cầu.
- [ ] REST API GET/PUT có quyền settings phù hợp và payload đầy đủ.
- [ ] Password không lưu Git/ticket/log và được redaction khi read-back.
- [ ] TLS inspection CA nhận qua kênh tin cậy, xác minh fingerprint/issuer rồi mới import.
- [ ] Không tắt certificate validation hoặc chuyển HTTP để né lỗi TLS.
- [ ] Cache miss test chứng minh request thực sự đi qua proxy.
- [ ] Outbound-request.log và proxy access log được đối chiếu.
- [ ] Redirect/CDN host đã được kiểm tra và allowlist có kiểm soát.
- [ ] Có runbook 407/403/502/504, DNS, route, PKIX và node-specific failure.
- [ ] Có rollback, credential rotation và owner rõ ràng.

## Tài liệu tham khảo chính thức

1. [Sonatype — HTTP Request and Proxy Settings](https://help.sonatype.com/en/http-request-and-proxy-settings.html): HTTP/HTTPS proxy, authentication, bypass hosts, timeout/retry và User-Agent.
2. [Sonatype — HTTP Configuration API](https://help.sonatype.com/en/http-configuration-api.html): GET/PUT/DELETE outbound settings và quyền nexus:settings:read/update.
3. [Sonatype Support — Trust the SSL certificate issued by the HTTP proxy server](https://support.sonatype.com/hc/en-us/articles/23899141705363-Repository-How-to-trust-the-SSL-certificate-issued-by-the-HTTP-proxy-server-in-Nexus-Repository-3): TLS inspection CA và SSL trust store.
4. [Sonatype Support — Debug outbound HTTP requests in Repository 3](https://support.sonatype.com/hc/en-us/articles/115015441707-How-to-Debug-Outbound-HTTP-Requests-in-Repository-3): outbound-request.log, logger và tracing redirect.
5. [Sonatype Support — NXRM 3 in restricted/firewalled networks](https://support.sonatype.com/hc/en-us/articles/360049884673-Considerations-For-NXRM-3-Inside-Air-Gapped-Restricted-Firewalled-and-DMZ-Networks): egress/network considerations.
6. [Sonatype — Install Self-Hosted Nexus Repository](https://help.sonatype.com/en/install-nexus-repository.html): initial setup gồm outbound HTTP/HTTPS proxy.
