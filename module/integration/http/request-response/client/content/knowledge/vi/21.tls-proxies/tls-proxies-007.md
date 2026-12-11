# Xác thực proxy, danh sách bỏ qua proxy và cấu hình môi trường

## 1. Vì sao một HTTP client chạy được ở máy cá nhân nhưng lỗi trong production?

Hãy hình dung một dịch vụ `Order Service` gọi `https://inventory.example.com/v1/stocks/SKU-42`. Trên laptop, request đi thẳng đến Inventory và trả HTTP 200. Khi triển khai vào mạng doanh nghiệp, tất cả outbound HTTP/HTTPS phải đi qua `proxy.corp.example:3128`. Deployment lập tức gặp một trong các tình huống:

- HTTP client nhận **`407 Proxy Authentication Required`** vì chưa gửi credential cho proxy.
- Client báo `407` dù Bearer token của Inventory còn hợp lệ, vì đã gửi **sai loại credential**.
- Client đi thẳng tới Inventory dù policy bắt buộc đi qua proxy, sau đó gặp TCP timeout hoặc egress firewall từ chối.
- Tên host nội bộ `inventory.svc.cluster.local` lại bị đẩy tới proxy Internet do `NO_PROXY` không được thư viện hiểu hoặc không khớp pattern.
- Một client đọc `HTTPS_PROXY` từ môi trường, client khác dùng Java system properties, tạo **hai đường mạng khác nhau trong cùng JVM**.
- HTTPS `CONNECT` thành công nhưng TLS handshake thất bại do truststore, certificate chain hoặc TLS inspection; nhóm vận hành nhầm là lỗi proxy password.
- Để “sửa nhanh”, người triển khai tắt certificate verification, bật direct fallback hoặc log cả `Proxy-Authorization` — gây rủi ro bảo mật.

Vấn đề chính không phải một chuỗi `proxyHost` đơn lẻ. HTTP client đáng tin cậy cần quản lý **routing, proxy authentication, bypass policy, TLS trust, credential scope, timeout, quan sát và kiểm thử theo môi trường** như một hợp đồng thống nhất.

Bài thuộc chương **TLS và proxy**, module **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`**, hướng tới thiết kế HTTP client tích hợp dịch vụ tin cậy: từ URI, headers, methods và response đến xác thực, timeout, retry, connection pooling, Spring RestClient/WebClient, JDK HttpClient, lỗi mạng, quan sát và kiểm thử. Chủ đề trực tiếp của bài là **xác thực proxy, danh sách bỏ qua proxy và cấu hình môi trường**.

Mục tiêu sau bài học:

1. Phân biệt forward proxy, reverse proxy, HTTPS `CONNECT` và vai trò của TLS.
2. Diễn giải đúng `407`/`Proxy-Authenticate`/`Proxy-Authorization` so với `401`/`WWW-Authenticate`/`Authorization` của origin.
3. Hiểu `HTTP_PROXY`, `HTTPS_PROXY`, `NO_PROXY` và sự khác biệt giữa environment variables, Java system properties và cấu hình từng client.
4. Thiết kế bypass cho localhost, service nội bộ, domain suffix, IP và port mà không dựa vào một cú pháp pattern giả định là phổ quát.
5. Cấu hình JDK HttpClient, Spring RestClient, Apache HttpClient 5, OkHttp và WebClient/Reactor Netty đúng phạm vi, đồng thời nhận diện giới hạn theo phiên bản.
6. Giữ proxy credential, token của origin, truststore và request metadata ở **đúng trust boundary**.
7. Kiểm thử 407, CONNECT, bypass, redirects, DNS/TLS, fail-closed và observability bằng các thành phần mạng có kiểm soát.

> **Phạm vi phiên bản:** Ví dụ hướng tới Java 17+, Spring Framework 6.x/Spring Boot 3.x, Apache HttpClient 5.x, OkHttp 4.x/5.x và Reactor Netty 1.x theo các API phổ biến. Không mặc định tất cả phiên bản, container runtime hoặc framework hiểu cùng cú pháp proxy; khi áp vào dự án cần đối chiếu dependency, configuration properties và tài liệu transport thực tế. `example.com` và `corp.example` chỉ là địa chỉ minh họa, không phải proxy hoạt động.

## 2. Phân biệt origin, forward proxy và reverse proxy

**Origin server** là máy chủ mà ứng dụng muốn sử dụng theo URL cuối cùng. **Forward proxy** là trung gian **được client chọn** để gửi request outbound. **Reverse proxy** nằm phía trước server và được client nhìn như endpoint của dịch vụ, không nhất thiết cần thiết lập `HTTP_PROXY` ở caller.

```mermaid
flowchart LR
    A["Order Service / HTTP client"] --> B["Forward proxy\nproxy.corp.example:3128"]
    B --> C["Gateway / reverse proxy\ninventory.example.com"]
    C --> D["Inventory application"]
```

| Thành phần | Ai chủ yếu cấu hình? | Chức năng |
| --- | --- | --- |
| Forward proxy | HTTP client, egress policy hoặc network platform | Chọn đường outbound, xác thực client, áp quota/policy |
| Reverse proxy | Hạ tầng phía Inventory | TLS termination, routing, cache, load balancing, WAF |
| Origin/application | Inventory Service | Xử lý route/authorization/nghiệp vụ |
| API gateway | Có thể ở phía client hoặc origin tùy kiến trúc | Auth, quotas, routing; cần xác định nó đang đóng vai trò nào |
| Service mesh sidecar | Platform/mesh | Có thể intercept egress, định tuyến và mTLS theo policy riêng |

Một `403` từ reverse proxy/WAF không phải `407` từ forward proxy. Một `502` do forward proxy tạo ra cũng không nhất thiết nghĩa Inventory application đã trả `502`. Log cần phân biệt **hop phát sinh lỗi**, không đổ tất cả về origin.

## 3. HTTP qua forward proxy: request đi qua như thế nào?

Đối với HTTP thường, client có thể gửi request-target theo dạng **absolute-form** tới proxy:

```http
GET http://inventory.example.com/v1/stocks/SKU-42 HTTP/1.1
Host: inventory.example.com
Proxy-Authorization: Basic <redacted>
Accept: application/json
```

Proxy nhận URL đích, xác thực client nếu cần rồi mở kết nối tiếp tới Inventory. Dữ liệu HTTP không được TLS bảo vệ trên đoạn client→proxy nếu sử dụng proxy dạng HTTP plain, nên **Basic proxy credentials có nguy cơ bị quan sát trên đường truyền đó**.

**Không truyền credentials trong URL** như `http://user:password@proxy.corp.example:3128` trừ khi một stack có yêu cầu chính thức và secret management kiểm soát rủi ro; URL dễ lọt vào log, process arguments, diagnostics và config dump. Ưu tiên credential provider/secret manager và cơ chế authentication của client.

### 3.1. Host header và proxy hop không giống nhau

HTTP URL quyết định origin; proxy host quyết định **hành trình tới origin**. Một client có thể nối socket tới `proxy.corp.example:3128` nhưng gửi `Host: inventory.example.com`. Đừng sửa origin `Host` thành hostname của proxy để “fix routing”.

### 3.2. Proxy HTTP không tự biến response thành trusted

Một forward proxy có thể trả HTTP status riêng (ví dụ 407, 502, 503), hoặc chuyển tiếp response từ origin. Client vẫn phải validate status, content type, schema, TLS (nếu có) và authorization của endpoint đích.

## 4. HTTPS qua HTTP proxy: CONNECT và hai kết nối logic

Khi gọi **`https://inventory.example.com`** qua một **HTTP forward proxy**, luồng thường gồm:

```mermaid
sequenceDiagram
    participant C as HTTP Client
    participant P as Forward Proxy
    participant O as Inventory Origin
    C->>P: TCP connect tới proxy:3128
    C->>P: CONNECT inventory.example.com:443 HTTP/1.1
    alt Proxy yêu cầu xác thực
        P-->>C: 407 Proxy Authentication Required
        C->>P: CONNECT lại với Proxy-Authorization
    end
    P->>O: TCP connect tới inventory:443
    P-->>C: 200 Connection Established
    Note over C,O: Tunnel TCP đã hình thành
    C->>O: TLS ClientHello qua tunnel
    O-->>C: TLS ServerHello + certificate
    Note over C,O: TLS handshake, hostname + trust verification
    C->>O: GET /v1/stocks/SKU-42 trong TLS
    O-->>C: HTTP 200/401/403/... trong TLS
```

Đây là mô hình **tunnel CONNECT thông thường**, không phải khẳng định mọi gateway/mesh tuân theo đúng transcript này. Với HTTPS proxy (kết nối TLS tới proxy), có thể thêm **TLS từ client tới proxy** trước khi gửi CONNECT; nhiều stack có hỗ trợ/giới hạn khác nhau.

**Hai loại xác thực hoàn toàn khác:**

1. **Proxy auth:** proxy nhận diện/ủy quyền client được tạo tunnel hay không; có thể trả `407` **trước khi TLS tới Inventory diễn ra**.
2. **Origin auth:** Inventory nhận diện/ủy quyền request HTTP sau khi tunnel/TLS tới origin được thiết lập; có thể trả `401` hoặc `403`.

Đừng cố refresh Bearer token của Inventory khi lỗi xảy ra tại bước `CONNECT` `407`, và đừng gửi proxy username/password vào `Authorization` của Inventory.

### 4.1. HTTPS qua proxy có luôn bị đọc nội dung không?

Với **CONNECT tunnel thuần túy** và TLS end-to-end, proxy vận chuyển byte mã hóa, không mặc nhiên nhìn thấy HTTP path/body/token. Proxy thường biết địa chỉ đích `host:port` của CONNECT và metadata kết nối. Một tổ chức có thể triển khai **TLS inspection/termination** bằng CA doanh nghiệp để giải mã và kiểm tra traffic; khi đó mô hình tin cậy thay đổi.

**Không nên phát biểu “HTTPS qua proxy là mất TLS” hoặc “proxy không bao giờ đọc được HTTPS”.** Phải xác định kiểu proxy/tunnel, trust roots được cấu hình, TLS inspection policy và endpoint thực tế.

## 5. 407 Proxy Authentication Required: challenge từ proxy

Khi proxy yêu cầu xác thực:

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="corporate-egress"
Content-Length: 0
```

Client được phép dùng scheme do proxy hỗ trợ và **credential được cấp riêng cho proxy**, rồi gửi:

```http
CONNECT inventory.example.com:443 HTTP/1.1
Host: inventory.example.com:443
Proxy-Authorization: Basic <redacted>
```

Đối với Basic, credential bên trong header là mã hóa Base64 của `username:password`, **không phải mã hóa an toàn**. Muốn bảo vệ trên đường truyền client→proxy, cần security boundary phù hợp, ví dụ **TLS tới proxy** khi stack hỗ trợ, tunnel nội bộ được kiểm soát hoặc cơ chế proxy auth mạnh hơn. **Không tắt TLS verification để Basic hoạt động**.

### 5.1. Bảng phân biệt 401 và 407

| Tiêu chí | Origin 401 | Proxy 407 |
| --- | --- | --- |
| Thành phần yêu cầu credential | Origin/resource server hoặc gateway thay mặt origin | Forward proxy |
| Response challenge | `WWW-Authenticate` | `Proxy-Authenticate` |
| Credential header | `Authorization` | `Proxy-Authorization` |
| Ví dụ | Bearer access token Inventory | Basic/Negotiate/other scheme cho proxy |
| Khi nào xuất hiện | Khi HTTP request tới server được kiểm tra | Khi proxy xét quyền sử dụng dịch vụ/tunnel |
| Cách xử lý | Token manager/authorized client theo origin | Proxy authenticator theo đúng proxy |
| Sai lầm điển hình | Đổi proxy password khi access token bị 401 | Refresh origin token khi proxy trả 407 |

### 5.2. 403 từ proxy có nghĩa gì?

Proxy có thể xác thực credential thành công nhưng **cấm CONNECT tới hostname/port**, trả `403` hoặc lỗi proxy riêng. Thay proxy password nhiều lần không sửa được egress ACL. Cần xác định nguồn phát sinh (proxy log/gateway hop) và kiểm tra policy, không tự bypass proxy để “giải quyết” 403.

### 5.3. Không retry authentication vô hạn

Sau `407`, client có thể dùng credential provider để đáp ứng challenge. Nếu vẫn nhận 407 với credential đã xác minh, phải dừng theo số vòng tối đa, ghi `PROXY_AUTH_REJECTED` và điều tra cấu hình. Không thử random credentials hoặc quay vòng token cho đến khi proxy chấp nhận.

## 6. HTTP proxy auth schemes và những lưu ý triển khai

Các proxy có thể chấp nhận Basic, Digest, Negotiate/Kerberos hoặc scheme riêng. **Hỗ trợ thực tế phụ thuộc HTTP stack, OS, JDK và cấu hình doanh nghiệp**.

| Scheme | Điểm cần lưu ý |
| --- | --- |
| Basic | Dễ tương thích nhưng credentials Base64; cần bảo vệ transport và secrets |
| Digest | Challenge-response, triển khai/algorithm support khác nhau; không mặc định mọi client hỗ trợ |
| Negotiate/Kerberos | Phụ thuộc SPN, principal, credential cache, keytab và máy chủ domain |
| NTLM hoặc scheme doanh nghiệp | Thường phụ thuộc thư viện/vendor; không giả JDK HttpClient luôn có |
| Client certificate/TLS tới proxy | Yêu cầu proxy hỗ trợ TLS/mTLS và trust management; khác Bearer origin |

**Không ép `Proxy-Authorization: Basic` từ code cho mọi host**. Một HTTP client có thể được cấu hình để chỉ cung cấp credential khi challenge đến từ **proxy được tin cậy**, giảm nguy cơ proxy credential bị gửi nhầm hoặc lộ trên đường direct.

## 7. Có ba nguồn cấu hình, không phải một

Khi nói “ứng dụng dùng proxy”, phải chỉ rõ **nguồn nào thực sự được client đọc**:

1. **Environment variables:** `HTTP_PROXY`, `HTTPS_PROXY`, `NO_PROXY` (và biến chữ thường) thường thấy ở shell, container, curl, một số HTTP libraries.
2. **Java system properties:** `http.proxyHost`, `http.proxyPort`, `https.proxyHost`, `https.proxyPort`, `http.nonProxyHosts`, `java.net.useSystemProxies`, và những thuộc tính khác theo JDK.
3. **Per-client/per-transport options:** `ProxySelector`/`Authenticator` cho JDK, route/planner/credentials provider của Apache, `OkHttpClient.proxy(...)`/`proxyAuthenticator(...)`, Reactor Netty `proxy(...)`.

**Không có quy tắc chung rằng JVM tự đọc `HTTP_PROXY` và áp cho mọi client.** Một thư viện có thể dùng system properties, một thư viện dùng environment variables, thư viện khác cần explicit config, và một gateway/mesh có thể intercept traffic ngay cả khi app chọn direct.

### 7.1. Ví dụ environment cho container

```dotenv
HTTP_PROXY=http://proxy.corp.example:3128
HTTPS_PROXY=http://proxy.corp.example:3128
NO_PROXY=localhost,127.0.0.1,.svc.cluster.local,.internal.example
```

**`HTTPS_PROXY=http://...` không phải lỗi đánh máy mặc định:** tên biến nói traffic đích là HTTPS, còn URI value thường mô tả **cách client kết nối tới proxy**; ví dụ HTTP proxy nhận `CONNECT`. Nếu muốn **HTTPS proxy** (TLS từ client đến proxy), URI/config và stack phải hỗ trợ phương án ấy.

Không lưu `HTTP_PROXY=http://user:password@proxy...` trong tài liệu cấu hình công khai; secrets phải lấy từ hệ thống bí mật được quản lý. Một số tools có thể in nguyên environment trong diagnostics — tránh phát tán credential.

### 7.2. Uppercase và lowercase không luôn tương đương

Các chương trình/tool khác nhau có quy tắc ưu tiên `http_proxy`/`HTTP_PROXY`, `https_proxy`/`HTTPS_PROXY` và `no_proxy`/`NO_PROXY` khác nhau, thậm chí có tool từ chối `HTTP_PROXY` uppercase trong một số môi trường CGI vì vấn đề bảo mật. **Đừng định nghĩa cả hai với giá trị mâu thuẫn** rồi kỳ vọng mọi runtime chọn giống nhau. Chọn một standard cho từng deployment image, xác minh trực tiếp trên HTTP stack đang dùng.

## 8. Tại sao NO_PROXY không phải một chuẩn cú pháp thống nhất?

`NO_PROXY` hoặc `no_proxy` thường là danh sách các host/domain mà client **không dùng proxy**. Nhưng cú pháp và thuật toán match **khác nhau theo tool và runtime**:

```text
NO_PROXY=localhost,127.0.0.1,.svc.cluster.local,.internal.example
```

| Dạng entry | Ý nghĩa mong muốn | Rủi ro tương thích |
| --- | --- | --- |
| `localhost` | Bỏ qua proxy cho hostname localhost | Có tool match host chính xác, có tool suffix |
| `127.0.0.1` | Bỏ qua proxy với loopback IPv4 | Không tự bao toàn dải 127.0.0.0/8 |
| `.internal.example` | Domain suffix và subdomain | Dấu chấm đầu có semantics khác nhau giữa tools |
| `*.svc.cluster.local` | Wildcard subdomain | Một số tools không hỗ trợ pattern kiểu shell này |
| `inventory.internal.example:8443` | Host+port | Có runtime không hiểu port trong NO_PROXY |
| `10.0.0.0/8` | CIDR của mạng nội bộ | Không phải tool nào hỗ trợ CIDR |
| `*` | Bypass mọi host | Có tool hiểu là direct toàn bộ; rủi ro vi phạm egress policy |
| `[::1]` hoặc `::1` | Loopback IPv6 | Dấu ngoặc, chuẩn hóa IPv6 và port có thể khác |

**Không dùng `NO_PROXY` như một security firewall.** Nó là **gợi ý routing ở client**, không thay egress ACL. Nếu ứng dụng có SSRF hoặc untrusted URL input, một cấu hình bypass quá rộng có thể cho phép truy cập mạng nội bộ trái ý muốn.

### 8.1. Ví dụ cấu hình tưởng đúng nhưng không có hiệu lực

```text
# Kết quả mong muốn: đi thẳng tới *.svc.cluster.local
NO_PROXY=*.svc.cluster.local

# Trên một HTTP client không hiểu wildcard:
GET https://orders.svc.cluster.local/api
  -> vẫn dùng corporate proxy -> proxy không resolve cluster DNS
  -> 502 hoặc timeout
```

Để sửa, phải xem **matcher chính xác của client đó**. Với một tool, có thể dùng `.svc.cluster.local`; với JVM `http.nonProxyHosts` lại dùng dấu `|` và `*`; với Reactor Netty một cấu hình có thể dùng regex. Không thể copy một chuỗi `NO_PROXY` nguyên xi qua mọi HTTP stack.

## 9. Java system properties cho HTTP/HTTPS proxy

Trong môi trường Java, các thuộc tính truyền vào JVM qua `-D` có thể ảnh hưởng default proxy behavior của những client sử dụng Java networking/ProxySelector:

```text
-Dhttp.proxyHost=proxy.corp.example
-Dhttp.proxyPort=3128
-Dhttps.proxyHost=proxy.corp.example
-Dhttps.proxyPort=3128
-Dhttp.nonProxyHosts=localhost|127.*|*.svc.cluster.local|*.internal.example
```

Các giá trị ở trên là **Java system properties**, **không phải shell env variables**. Ví dụ `-D...` phải được truyền cho Java launcher/JVM theo cấu hình triển khai; khi đặt trong shell string, ký tự `|` có thể cần được quote để không bị shell hiểu là pipe.

### 9.1. Sự khác nhau quan trọng của http.nonProxyHosts

`http.nonProxyHosts` dùng **dấu `|`** làm separator và các pattern host có wildcard theo quy tắc của Java. Đây không phải danh sách phân tách bằng dấu phẩy như `NO_PROXY`.

```text
NO_PROXY=localhost,.svc.cluster.local,127.0.0.1
http.nonProxyHosts=localhost|*.svc.cluster.local|127.*
```

Đối với nhiều JDK networking implementations, thuộc tính `http.nonProxyHosts` cũng được dùng cho HTTPS proxy bypass; **phải xác minh JDK/provider đang chạy** thay vì đặt `https.nonProxyHosts` rồi mặc định nó được client hiểu. `http.nonProxyHosts` không được hiểu là một ACL có CIDR chuẩn.

### 9.2. useSystemProxies là một lựa chọn khác

`java.net.useSystemProxies=true` có thể cho phép Java kiểm tra system proxy settings của OS trên các nền tảng được hỗ trợ. Hiệu lực thường liên quan giai đoạn khởi tạo networking/proxy support và khác nhau theo runtime. **Nó không đảm bảo đọc PAC/WPAD hay environment variables giống trình duyệt**. Trong container/headless server, nên ưu tiên cấu hình proxy tường minh và có thể kiểm thử.

### 9.3. Global properties có rủi ro gì?

`System.setProperty("https.proxyHost", ...)` là thay đổi **cấp JVM**, có thể ảnh hưởng các HTTP clients khác đang dùng default ProxySelector. Khi nhiều upstream cần proxy policies khác nhau, ưu tiên **per-client configuration**; không thay global property mỗi khi xử lý một request, vì dễ data race và rò route/credential giữa tenant.

## 10. Quy tắc ưu tiên cấu hình nên do ứng dụng định nghĩa rõ

Một ứng dụng tin cậy không nên để ba nguồn cấu hình “ai thắng tùy runtime”. Hãy chọn một hợp đồng:

```text
Policy minh họa (ứng dụng tự triển khai):

1. Per-client explicit policy trong configuration đã validate
2. Các biến môi trường được deployment cho phép (normalize trước)
3. Java system/OS proxy nếu có chủ đích bật
4. Direct chỉ khi egress policy cho phép

Mọi lựa chọn cần observable và test được.
```

Đây là **một policy thiết kế minh họa**, không phải precedence mặc định của JDK, Spring hay OkHttp. Framework có thể kết hợp các nguồn khác đi; nếu bạn dùng client builder không qua configuration service, thứ tự mong muốn này **không tự xảy ra**.

### 10.1. Fail closed hay direct fallback?

Nếu corporate policy yêu cầu **tất cả external egress đi qua proxy**, khi proxy không resolve hoặc credential hết hạn, **không tự thử direct**. Direct fallback có thể vượt audit/DLP/egress controls, gửi token tới đường mạng chưa được chấp thuận hoặc gặp firewall block.

Chỉ dùng direct fallback khi kiến trúc và chính sách bảo mật **cho phép rõ ràng**, với allowlist origin, TLS verification và metrics riêng; không coi lỗi 407 là một lỗi mạng transient để chuyển sang direct.

## 11. Định nghĩa danh sách bypass theo origin, không theo cảm tính

Một bảng policy ứng dụng có thể là:

| Destination | Route mong muốn | Lý do |
| --- | --- | --- |
| `localhost`, `127.0.0.1`, `::1` | Direct | Test/local loopback |
| `*.svc.cluster.local` | Direct hoặc mesh theo platform | DNS/service discovery nội bộ |
| `*.internal.example` | Direct **nếu egress ACL cho phép** | Internal service domain |
| `inventory.example.com` | Proxy | External origin theo policy |
| `payments.example.com` | Proxy riêng hoặc egress gateway | Có credential/policy nhạy cảm |
| Metadata/link-local IPs | **Block** nếu destination do user kiểm soát | Chống SSRF; bypass proxy không tự cho phép |
| Host không được phân loại | Deny hoặc proxy theo policy | Không âm thầm direct vì config thiếu |

**“Direct” không nhất thiết đồng nghĩa “được phép”.** Một URL user-provided tới `169.254.169.254` hoặc `127.0.0.1` phải chịu SSRF guard/egress policy. `NO_PROXY` chỉ quyết định dùng hay bỏ qua proxy đối với điểm đích, không có chức năng authorize destination.

### 11.1. DNS resolution ảnh hưởng routing

Với HTTP proxy, DNS cho origin có thể được thực hiện ở proxy hoặc ở client tùy scheme/mode; với direct, client cần resolve origin để kết nối. Điều đó ảnh hưởng:

- Internal Kubernetes DNS `*.svc.cluster.local` có thể **không resolve được từ corporate proxy**.
- Một hostname public có thể resolve sang IP private theo split-horizon DNS.
- Domain suffix match trước DNS có thể không bảo vệ trước DNS rebinding.
- IP literal, IPv6 và punycode/IDN cần normalize để áp policy nhất quán.

Không coi một hostname có chữ “internal” là chắc chắn an toàn. Khi URL được xây từ input chưa tin, dùng allowlist hosts/schemes/ports cùng DNS/IP validation và egress controls phù hợp.

## 12. Bypass policy phải áp trên từng outbound request

Một `RestClient` hoặc `WebClient` singleton có thể gọi nhiều upstream khác nhau, nhưng bypass cần được quyết định **theo đích**:

```mermaid
flowchart TD
    A["URI request đã được validate"] --> B{"Allowed scheme/origin?"}
    B -->|Không| X["Reject (SSRF/egress policy)"]
    B -->|Có| C{"Hostname/IP có trong bypass matcher?"}
    C -->|Có| D{"Direct có được ACL cho phép?"}
    D -->|Có| E["DIRECT"]
    D -->|Không| X
    C -->|Không| F{"Proxy configured + permitted?"}
    F -->|Có| G["PROXY + auth nếu cần"]
    F -->|Không| X
```

**Không gắn một biến mutable `currentProxy` vào singleton rồi đổi theo request A/B.** Dưới tải cao, request A có thể chọn proxy của tenant B. Ưu tiên proxy selector/router thread-safe, per-client instance theo trust domain, hoặc gateway policy tập trung.

## 13. JDK HttpClient: cấu hình proxy tường minh

Với `java.net.http.HttpClient`, API `proxy(ProxySelector)` cho phép chọn HTTP proxy. Ví dụ mọi request của client đi qua **một proxy cố định**:

```java
import java.net.InetSocketAddress;
import java.net.ProxySelector;
import java.net.http.HttpClient;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .proxy(ProxySelector.of(
                new InetSocketAddress(
                        "proxy.corp.example", 3128)))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();
```

`ProxySelector.of(...)` đơn giản nhưng **không diễn đạt danh sách bypass tùy chỉnh**. Nó thích hợp khi mọi endpoint của client cần proxy, không phải client chung cho cả services nội bộ và Internet.

### 13.1. Gửi HTTP request

```java
import java.net.URI;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create(
            "https://inventory.example.com/v1/stocks/SKU-42"))
        .timeout(Duration.ofSeconds(4))
        .GET()
        .build();

HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());

System.out.println("Origin/proxy HTTP status: "
        + response.statusCode());
```

Đoạn này minh họa cách gửi, **chưa có parser/schema validation, error classification hay credential**. Với HTTPS origin và HTTP proxy, HTTP client có thể dùng CONNECT và TLS tới origin. Nếu nhận `407` cần phân biệt giai đoạn CONNECT với HTTP response từ origin; cách thư viện biểu diễn lỗi CONNECT/auth có thể thay đổi theo phiên bản JDK. Đừng giả định mọi 407 sẽ được trả nguyên dưới dạng `HttpResponse<String>`.

### 13.2. Per-client quan trọng hơn global System.setProperty

Một `HttpClient` được tạo với `ProxySelector` rõ ràng làm giảm phụ thuộc môi trường JVM và giúp test. Nếu cần hai chính sách proxy khác nhau cho Inventory và Payment, tạo/đăng ký **hai shared clients theo trust domain**, không đổi `System.setProperty("https.proxyHost", ...)` theo từng request.

## 14. JDK ProxySelector tự viết cho danh sách bypass

Để cấu hình bypass chính xác, có thể dùng `ProxySelector` riêng. Ví dụ này **chỉ xử lý** HTTP/HTTPS, hostname đã qua validation, một HTTP proxy cố định và ba nhóm bypass. Không xem đây là engine đầy đủ cho wildcard/CIDR/PAC.

```java
import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.Proxy;
import java.net.ProxySelector;
import java.net.SocketAddress;
import java.net.URI;
import java.util.List;
import java.util.Locale;
import java.util.Set;

public final class EgressProxySelector extends ProxySelector {
    private final Proxy corporateProxy;
    private final Set<String> exactHosts;
    private final List<String> domainSuffixes;

    public EgressProxySelector(
            String proxyHost, int proxyPort,
            Set<String> exactHosts,
            List<String> domainSuffixes) {
        this.corporateProxy = new Proxy(
                Proxy.Type.HTTP,
                InetSocketAddress.createUnresolved(
                        proxyHost, proxyPort));
        this.exactHosts = exactHosts.stream()
                .map(h -> h.toLowerCase(Locale.ROOT))
                .collect(java.util.stream.Collectors.toUnmodifiableSet());
        this.domainSuffixes = domainSuffixes.stream()
                .map(s -> s.toLowerCase(Locale.ROOT))
                .toList();
    }

    @Override
    public List<Proxy> select(URI uri) {
        if (uri == null || uri.getHost() == null) {
            throw new IllegalArgumentException("URI host không hợp lệ");
        }
        String scheme = uri.getScheme();
        if (!"http".equalsIgnoreCase(scheme)
                && !"https".equalsIgnoreCase(scheme)) {
            throw new IllegalArgumentException(
                    "Scheme không được phép");
        }

        String host = uri.getHost()
                .toLowerCase(Locale.ROOT);
        boolean bypass = exactHosts.contains(host);
        if (!bypass) {
            for (String suffix : domainSuffixes) {
                // suffix gồm leading dot, ví dụ ".svc.cluster.local".
                if (host.endsWith(suffix)) {
                    bypass = true;
                    break;
                }
            }
        }
        return List.of(bypass
                ? Proxy.NO_PROXY
                : corporateProxy);
    }

    @Override
    public void connectFailed(
            URI uri, SocketAddress address,
            IOException failure) {
        // Ghi metric/log đã redact, không tự chuyển direct.
    }
}
```

Sử dụng:

```java
ProxySelector selector = new EgressProxySelector(
        "proxy.corp.example", 3128,
        Set.of("localhost", "127.0.0.1", "::1"),
        List.of(".svc.cluster.local", ".internal.example"));

HttpClient client = HttpClient.newBuilder()
        .proxy(selector)
        .connectTimeout(Duration.ofSeconds(2))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();
```

**Các giới hạn phải hiểu trước khi dùng production:**

1. `select(...)` **chọn đường**, không tự kiểm tra host có được phép egress. Chặn SSRF/port/scheme ngoài proxy selector hoặc bổ sung allowlist có kiểm soát.
2. Matcher `host.endsWith(".internal.example")` không match chính apex `internal.example`; nếu cần match apex, thêm nó vào `exactHosts`. Việc dùng dấu chấm đầu giúp tránh match `evilinternal.example`.
3. Client có thể truyền IPv6 hostname ở dạng chuẩn hóa khác; test IPv6 literal thực tế, không chỉ `::1` mong muốn.
4. `InetSocketAddress.createUnresolved(...)` tránh resolve proxy host ngay lúc tạo object; kết nối vẫn cần resolve proxy khi thực thi.
5. Nếu proxy host không khả dụng, selector **không tự trả direct fallback**.
6. DNS rebinding, CIDR policy và HTTPS-to-HTTP redirect vẫn cần lớp bảo vệ ngoài.
7. Không cho caller tự thay `exactHosts`/`domainSuffixes` từ untrusted request headers.
8. Việc dùng `.toList()` yêu cầu Java đủ mới (Java 17 phù hợp).

### 14.1. Tại sao không dùng một regex tùy ý từ người dùng?

Một regex kiểu `.*internal.*` có thể match `evil-internal.attacker.example` hoặc host không mong muốn. Tạo bypass từ **danh sách do deployment/egress owner quản lý**, chuẩn hóa domain và có test trường hợp biên. Với host do người dùng cung cấp, nên **kiểm tra allowlist đích trước**, thay vì hỏi “có bypass hay không” như tiêu chí cấp quyền.

## 15. JDK Authenticator: credentials của proxy tách khỏi origin

JDK `HttpClient.Builder.authenticator(...)` nhận `java.net.Authenticator` để xử lý authentication được client hỗ trợ. **Chỉ trả proxy credential khi requestor type là `PROXY` và proxy host/port đúng**:

```java
import java.net.Authenticator;
import java.net.PasswordAuthentication;
import java.util.Locale;

public final class CorporateProxyAuthenticator
        extends Authenticator {
    private final String expectedHost;
    private final int expectedPort;
    private final String username;
    private final char[] password;

    public CorporateProxyAuthenticator(
            String expectedHost, int expectedPort,
            String username, char[] password) {
        this.expectedHost = expectedHost
                .toLowerCase(Locale.ROOT);
        this.expectedPort = expectedPort;
        this.username = username;
        this.password = password.clone();
    }

    @Override
    protected PasswordAuthentication
            getPasswordAuthentication() {
        if (getRequestorType() != RequestorType.PROXY
                || getRequestingHost() == null
                || !expectedHost.equalsIgnoreCase(
                        getRequestingHost())
                || getRequestingPort() != expectedPort) {
            return null;
        }
        return new PasswordAuthentication(
                username, password.clone());
    }
}
```

Ghép client:

```java
HttpClient client = HttpClient.newBuilder()
        .proxy(selector)
        .authenticator(new CorporateProxyAuthenticator(
                "proxy.corp.example", 3128,
                proxyUsername, proxyPassword))
        .connectTimeout(Duration.ofSeconds(2))
        .build();
```

`proxyUsername` và `proxyPassword` phải đến từ secret provider của deployment, không hardcode. Trường `password` bên trong ví dụ là `char[]` nhưng bản sao vẫn tồn tại trên heap; quản lý lifecycle của secret, không bao giờ log chuỗi/array và không giả `char[]` bảo đảm xóa sạch mọi bản sao của credentials trong thư viện.

### 15.1. Lưu ý đặc biệt: Basic trên HTTPS CONNECT của JDK

Trong nhiều JDK, **Basic proxy authentication bị vô hiệu hóa mặc định cho HTTPS tunneling qua CONNECT** để tránh lộ username/password trên kết nối proxy không được bảo vệ. Thuộc tính JDK liên quan là `jdk.http.auth.tunneling.disabledSchemes`; một thuộc tính tương tự tồn tại cho proxying schemes (`jdk.http.auth.proxying.disabledSchemes`) tùy runtime.

Vì vậy có thể gặp:

```text
Client đã cấu hình Authenticator
  -> CONNECT inventory.example.com:443
  -> Proxy trả 407 Basic challenge
  -> Client không gửi Basic credentials qua tunnel
  -> Lỗi auth/CONNECT vẫn xảy ra
```

**Không vội đặt `-Djdk.http.auth.tunneling.disabledSchemes=` (rỗng) trong production để vượt hạn chế.** Hành động này có thể hạ bảo vệ bảo mật. Phải làm rõ cơ chế proxy (HTTP hay HTTPS), yêu cầu doanh nghiệp, mức bảo vệ của đoạn client→proxy và scheme thay thế, rồi mới quyết định cấu hình sau security review. Trên các bản JDK/scheme khác nhau, hành vi và property có thể thay đổi; integration test với proxy thật mới xác nhận được.

### 15.2. Khi authentication không có tác dụng

`Authenticator` không có nghĩa client tự hỗ trợ mọi scheme như NTLM/Kerberos. Nếu proxy chỉ hỗ trợ một scheme client không biết, cần chọn transport/SDK có khả năng hoặc giải pháp egress platform được phê duyệt. Không tự gửi `Authorization` của origin để chữa `407`.

## 16. Spring RestClient với JDK request factory

Spring `RestClient` là façade synchronous. Proxy, TLS và phần lớn timeout nằm ở **ClientHttpRequestFactory**/HTTP transport:

```java
import java.net.http.HttpClient;
import java.time.Duration;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

HttpClient javaClient = HttpClient.newBuilder()
        .proxy(selector)
        .authenticator(proxyAuthenticator)
        .connectTimeout(Duration.ofSeconds(2))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

JdkClientHttpRequestFactory requestFactory =
        new JdkClientHttpRequestFactory(javaClient);
requestFactory.setReadTimeout(Duration.ofSeconds(3));

RestClient restClient = RestClient.builder()
        .baseUrl("https://inventory.example.com")
        .requestFactory(requestFactory)
        .build();

Stock stock = restClient.get()
        .uri("/v1/stocks/{sku}", "SKU-42")
        .retrieve()
        .body(Stock.class);
```

`Stock` là DTO của ứng dụng; `selector`/`proxyAuthenticator` được tạo từ configuration đã validate. Mã chỉ minh họa wiring, chưa có auth token cho Inventory hay handling HTTP 4xx/5xx; đừng copy nguyên vào production mà bỏ qua response validation.

**Nếu proxy trả 407 ở CONNECT, `RestClient.retrieve()` có thể ném exception của underlying client chứ không luôn là `HttpClientErrorException.ProxyAuthenticationRequired`**. Cần kiểm tra cause chain/CONNECT phase theo JDK và request factory version.

### 16.1. Không cho interceptor copy proxy credentials sang origin

`ClientHttpRequestInterceptor` dùng để set `Authorization: Bearer ...` cho Inventory theo contract **khác với** proxy `Authenticator`. Không thêm `Proxy-Authorization` thành default headers của RestClient rồi gửi trong mọi request, vì nó có thể bị gửi sai scope hoặc hiển thị trong diagnostics khi client chuyển direct.

### 16.2. Spring RestTemplate

`RestTemplate` cũng phụ thuộc request factory. Tùy factory (`SimpleClientHttpRequestFactory`, `JdkClientHttpRequestFactory` không áp dụng như nhau cho mọi phiên bản, `HttpComponentsClientHttpRequestFactory`), proxy và authentication được cấu hình ở transport tương ứng. Không giả một property Spring `proxy.host` tự động tác dụng lên mọi `RestTemplate` bean.

## 17. Apache HttpClient 5: route planner và credentials provider

Với hệ thống cần pooling, pool lease timeout và proxy authentication riêng, Apache HttpClient 5 thường được dùng phía dưới Spring RestClient. Một ví dụ **HTTP proxy cố định**, chưa có bypass:

```java
import org.apache.hc.client5.http.auth.AuthScope;
import org.apache.hc.client5.http.auth.UsernamePasswordCredentials;
import org.apache.hc.client5.http.impl.auth.BasicCredentialsProvider;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.routing.DefaultProxyRoutePlanner;
import org.apache.hc.core5.http.HttpHost;

HttpHost proxy = new HttpHost(
        "http", "proxy.corp.example", 3128);

BasicCredentialsProvider credentials =
        new BasicCredentialsProvider();
credentials.setCredentials(
        new AuthScope(proxy),
        new UsernamePasswordCredentials(
                proxyUsername, proxyPassword.clone()));

CloseableHttpClient apache = HttpClients.custom()
        .setRoutePlanner(
                new DefaultProxyRoutePlanner(proxy))
        .setDefaultCredentialsProvider(credentials)
        .build();
```

`proxyUsername`/`proxyPassword` đến từ secret manager theo lifecycle ứng dụng. `AuthScope(proxy)` giới hạn credential theo target/proxy scope mà provider dùng; phải xác minh implementation không dùng một credentials provider **chung cho nhiều origins với scope quá rộng**.

### 17.1. Cần bypass thì đổi routing strategy

`DefaultProxyRoutePlanner(proxy)` hướng tất cả target qua proxy mặc định. Nếu muốn bypass theo destination, có thể dùng route planner dựa trên `ProxySelector` được cấu hình, ví dụ `SystemDefaultRoutePlanner` theo API HC5 tương thích, hoặc custom route planner đã test.

```java
import org.apache.hc.client5.http.impl.routing.SystemDefaultRoutePlanner;

CloseableHttpClient apacheWithSelector = HttpClients.custom()
        .setRoutePlanner(
                new SystemDefaultRoutePlanner(selector))
        .setDefaultCredentialsProvider(credentials)
        .build();
```

`selector` ở đây chính là bộ chọn proxy được kiểm thử ở mục 14. **Tương thích chính xác giữa loại ProxySelector, AuthScope, route planner và việc cấp proxy credentials phải được kiểm tra trên Apache HttpClient 5 minor version đang khóa.** Một route planner có thể dẫn request đi direct, nhưng egress ACL vẫn phải quyết định direct có được phép hay không.

### 17.2. Spring RestClient dùng Apache transport

```java
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

var factory = new HttpComponentsClientHttpRequestFactory(
        apacheWithSelector);

RestClient client = RestClient.builder()
        .baseUrl("https://inventory.example.com")
        .requestFactory(factory)
        .build();
```

Trong production, cấu hình thêm:

- `PoolingHttpClientConnectionManager` với max total/per route phù hợp.
- Pool acquisition/connection request timeout.
- Connect, TLS handshake và response/read timeouts theo transport version.
- Retry và redirect policy riêng, không tự retry POST không idempotent.
- HTTP client và connection manager có lifecycle bean, **chỉ đóng khi ứng dụng shutdown**, không đóng sau một request lỗi.
- Response/body được consume/release theo contract của RestClient/Apache, kiểm tra pool leased/pending trong test.

### 17.3. Bỏ qua proxy không có nghĩa bỏ qua TLS

Khi một hostname được route direct, Java/Apache vẫn phải xác minh TLS certificate, hostname, trust chain và mTLS nếu origin yêu cầu. Không buộc trust-all SSL strategy chỉ để “cho internal services chạy được”.

## 18. OkHttp: proxySelector và proxyAuthenticator

OkHttp có các API tách biệt: `proxy(...)` cho proxy cố định, `proxySelector(...)` chọn proxy theo URL, và `proxyAuthenticator(...)` đáp ứng challenge `407`.

Ví dụ dùng selector có bypass:

```java
import okhttp3.OkHttpClient;
import okhttp3.Credentials;

OkHttpClient client = new OkHttpClient.Builder()
        .proxySelector(selector)
        .proxyAuthenticator((route, response) -> {
            // Không tạo vòng retry proxy auth vô hạn.
            if (response.request()
                    .header("Proxy-Authorization") != null) {
                return null;
            }
            return response.request().newBuilder()
                    .header("Proxy-Authorization",
                            Credentials.basic(
                                    proxyUsername, proxyPasswordText))
                    .build();
        })
        .connectTimeout(
                java.time.Duration.ofSeconds(2))
        .readTimeout(
                java.time.Duration.ofSeconds(3))
        .callTimeout(
                java.time.Duration.ofSeconds(5))
        .build();
```

Trong ví dụ `proxyPasswordText` được lấy từ secret provider; không log hoặc hardcode. **Lambda này giả định proxy Basic đã được phê duyệt về bảo mật; với scheme khác phải dùng handler phù hợp.** Kiểm tra loại challenge và route/proxy trước khi cấp credential, không phát Basic cho một proxy ngoài allowlist. Code rút gọn chưa thực hiện kiểm tra đó, nên **không phải authenticator bảo mật hoàn chỉnh**.

### 18.1. Tại sao không dùng .proxy(...) và mong NO_PROXY tự hoạt động?

Khi cấu hình một `Proxy` cố định bằng `.proxy(proxy)`, OkHttp có thể không dùng `ProxySelector` để chọn direct theo host. Với nhu cầu bypass, dùng selector thay vì ép mọi call vào một proxy.

```java
import java.net.Proxy;

// Cố định một proxy: KHÔNG phù hợp khi một số host phải direct.
OkHttpClient fixedProxy = new OkHttpClient.Builder()
        .proxy(new Proxy(
                Proxy.Type.HTTP,
                new java.net.InetSocketAddress(
                        "proxy.corp.example", 3128)))
        .build();
```

### 18.2. Giải phóng Response trên mọi nhánh

```java
import okhttp3.Request;
import okhttp3.Response;

Request request = new Request.Builder()
        .url("https://inventory.example.com/v1/stocks/SKU-42")
        .get()
        .build();

try (Response response =
        client.newCall(request).execute()) {
    if (!response.isSuccessful()) {
        throw new IllegalStateException(
                "HTTP status " + response.code());
    }
    // Parse/validate response body với giới hạn kích thước.
}
```

Lỗi `407` khi tạo tunnel có thể được OkHttp xử lý bởi `proxyAuthenticator` hoặc trả lỗi nếu challenge không thể đáp ứng. `Response.close()` giải phóng body của response được giao cho caller; **nó không có nghĩa proxy credential đã đúng**. Đừng retry ngay với cùng credential khi đã bị proxy từ chối.

## 19. Spring WebClient và Reactor Netty: proxy cùng nonProxyHosts

`WebClient` chạy trên Reactor Netty có thể được cấu hình từ `reactor.netty.http.client.HttpClient` rồi truyền vào `ReactorClientHttpConnector`:

```java
import java.time.Duration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import reactor.netty.transport.ProxyProvider;

HttpClient netty = HttpClient.create()
        .proxy(spec -> spec
                .type(ProxyProvider.Proxy.HTTP)
                .host("proxy.corp.example")
                .port(3128)
                .nonProxyHosts(
                    "(?i)(?:localhost|127\\.0\\.0\\.1|"
                    + "(?:.*\\.)?svc\\.cluster\\.local|"
                    + "(?:.*\\.)?internal\\.example)")
                .username(proxyUsername)
                .password(user -> proxyPasswordText))
        .responseTimeout(Duration.ofSeconds(3));

WebClient client = WebClient.builder()
        .clientConnector(
                new ReactorClientHttpConnector(netty))
        .baseUrl("https://inventory.example.com")
        .build();
```

**Lưu ý quan trọng về pattern:** tham số `nonProxyHosts(...)` của Reactor Netty theo các dòng hỗ trợ được hiểu là **Java regular expression**, **không phải `NO_PROXY` comma-separated** hay `http.nonProxyHosts` phân tách bằng `|`. Trong Java source, để biểu diễn regex khớp dấu chấm literal, phải dùng hai dấu backslash trước dấu chấm trong Java string, để regex engine nhận một dấu backslash. Mẫu minh họa match hostname có/chưa có subdomain; không thay thế matcher IPv6/IP/CIDR hoàn chỉnh. **Kiểm chứng behavior với Reactor Netty version thực tế** vì hostname normalization, matching và proxy type có thể thay đổi.

`proxyUsername` và `proxyPasswordText` lấy từ secret provider do ứng dụng quản lý. Callback `password(user -> ...)` không nên truy cập kho bí mật bằng I/O blocking trên event loop; cung cấp credential sẵn sàng/refresh có kiểm soát theo lifecycle.

### 19.1. Tránh lẫn Reactor Context và proxy context

`Reactor Context` mang metadata subscription/tracing; cấu hình `HttpClient.proxy(...)` là **cấu hình transport**. Không đặt password proxy của từng tenant vào `Reactor Context` và hy vọng connector tự lựa chọn proxy theo request, trừ khi bạn chủ động triển khai cơ chế đã kiểm chứng. Với nhiều trust domains, có thể tạo **WebClient beans riêng** hoặc một egress gateway tập trung theo policy.

### 19.2. WebClient dùng connector khác sẽ có cấu hình khác

`WebClient` không đồng nghĩa “mọi instance dùng Reactor Netty” trong mọi ứng dụng. Nếu connector là JDK, Apache async hoặc vendor connector, proxy setup phải theo transport tương ứng. `HTTPS_PROXY` từ container **không chứng minh** Reactor Netty đang sử dụng nó nếu client không có hook/cấu hình đọc biến ấy.

## 20. So sánh nhanh cấu hình của các HTTP stacks

| Client/transport | Proxy routing | Proxy authentication | Bypass host | Cần kiểm chứng |
| --- | --- | --- | --- | --- |
| JDK `java.net.http.HttpClient` | `ProxySelector` qua builder | `Authenticator` | Custom `ProxySelector` hoặc default theo JDK | Basic CONNECT restrictions, redirect, TLS |
| JDK `HttpURLConnection` | Default networking/system props hoặc per connection `Proxy` | `Authenticator` | JVM `http.nonProxyHosts` theo provider | Global properties và thread safety |
| Spring `RestClient` với JDK factory | Qua underlying JDK client | Qua underlying JDK authenticator | Theo selector JDK | Request factory/version/timeout |
| Spring `RestClient` với Apache HC5 | Route planner | Credentials provider/strategy | Route planner/selector | Pool, auth scope, CONNECT handling |
| OkHttp | `proxy` hoặc `proxySelector` | `proxyAuthenticator` | Selector nếu không ép proxy cố định | 407 loop, scheme, per-call body |
| Reactor Netty `HttpClient` | `proxy(...)` và transport config | Proxy provider config | `nonProxyHosts` theo regex/version | Pattern matching, TLS, connection pool |
| Spring `WebClient` | Theo connector thực tế | Theo connector/auth filters | Theo connector | Context, cancellation, subscription |
| Feign | Theo HTTP client backend | Theo backend và Feign configs | Theo backend | Backend chọn JDK/Apache/OkHttp, Retryer |

**Không có một `application.yml` proxy property phổ quát tự hoạt động với tất cả client**. Nếu dự án dùng nhiều HTTP stacks, cần config adapter tường minh và integration test cho từng stack đang thực sự chạy.

## 21. Cấu hình theo môi trường: local, CI, staging và production

Khi cùng code được triển khai ở nhiều mạng, cấu hình proxy nên được **externalize** nhưng vẫn có schema và validation. Một ví dụ application-specific config, **không phải property tự động của Spring**:

```yaml
integration:
  inventory:
    base-url: https://inventory.example.com
    proxy:
      mode: REQUIRED
      scheme: http
      host: proxy.corp.example
      port: 3128
      username-secret-ref: inventory-egress-username
      password-secret-ref: inventory-egress-password
      bypass-exact:
        - localhost
        - 127.0.0.1
        - "::1"
      bypass-suffix:
        - ".svc.cluster.local"
        - ".internal.example"
    connect-timeout: 2s
    response-timeout: 3s
    overall-deadline: 5s
```

Một `@ConfigurationProperties` class có thể map cấu trúc này thành typed config rồi tạo JDK `ProxySelector`, Apache route planner hoặc Reactor Netty `proxy(...)` tương ứng. **Không giả Spring Boot sẽ đọc các trường `integration.inventory.proxy.*` và cấu hình HTTP client nếu chưa có code/wiring riêng**.

### 21.1. Mode nên nêu rõ thay vì một Boolean

Một enum có ý nghĩa hơn `proxyEnabled=true/false`:

| Mode | Ý nghĩa | Khi nên sử dụng |
| --- | --- | --- |
| `REQUIRED` | Host không bypass phải đi qua proxy; proxy lỗi thì fail closed | External egress bắt buộc |
| `OPTIONAL` | Proxy là một đường được phép, direct fallback phải có policy cụ thể | Môi trường thực sự cho phép |
| `DIRECT_ONLY` | Chỉ gọi direct tới allowlisted destinations | Internal service mesh/loopback theo policy |
| `SYSTEM` | Chủ động dùng system proxy selector/runtime | Desktop/host-managed environments, đã test |

Đây là **các tên mode do ứng dụng định nghĩa**, không phải enum có sẵn trong Java, Spring hay Reactor Netty. Mỗi mode phải có **validation và test**; không tự fallback từ REQUIRED sang DIRECT_ONLY khi 407.

### 21.2. Local development và production không nên có security gap

Local có thể dùng direct cho `localhost`, còn staging dùng proxy thật. Test không nên ép developer **tắt TLS verification** để qua proxy. Nếu môi trường nội bộ có CA riêng, phân phối truststore phù hợp; nếu dùng proxy TLS inspection, ghi rõ trust boundary đã được tổ chức phê duyệt.

## 22. Docker/Kubernetes: env variables chưa chắc tới được HTTP stack

Trong container, biến môi trường thường được inject qua deployment:

```yaml
# Đoạn minh họa từ phần env của một container; không phải Deployment hoàn chỉnh.
env:
  - name: HTTPS_PROXY
    value: "http://proxy.corp.example:3128"
  - name: HTTP_PROXY
    value: "http://proxy.corp.example:3128"
  - name: NO_PROXY
    value: "localhost,127.0.0.1,.svc.cluster.local,.internal.example"
  - name: PROXY_USERNAME
    valueFrom:
      secretKeyRef:
        name: inventory-egress
        key: username
  - name: PROXY_PASSWORD
    valueFrom:
      secretKeyRef:
        name: inventory-egress
        key: password
```

**YAML ở trên chỉ mô tả cách đưa values vào process environment**. Nó **không chứng minh JDK HttpClient, Reactor Netty hoặc Apache HttpClient sẽ tự đọc những biến ấy**. Ứng dụng cần adapter chuyển env sang config đúng backend hoặc sử dụng hỗ trợ có chứng cứ của client đã chọn.

### 22.1. Cẩn thận với environment chứa secrets

Biến môi trường có thể lộ qua diagnostics, crash reports, process inspection hoặc quyền truy cập container. `valueFrom.secretKeyRef` giúp tránh hardcode trong manifest, nhưng không tự biến env thành nơi lưu bí mật an toàn tuyệt đối. Một số deployment thích hợp sử dụng file/secret volume hoặc workload identity thay vì password tĩnh.

**Không in toàn bộ `System.getenv()`** khi debug. Log chỉ tên cấu hình được dùng, proxy host/port nếu policy cho phép, bypass decision và secret reference/version **không chứa giá trị credential**.

### 22.2. java_TOOL_OPTIONS và JVM properties

Biến `JAVA_TOOL_OPTIONS` có thể dùng để truyền JVM options trong một số môi trường/container; cách launcher xử lý và tính hiển thị trong process/log có thể khác. Ví dụ đặt Java system properties cho proxy:

```text
JAVA_TOOL_OPTIONS="-Dhttp.proxyHost=proxy.corp.example -Dhttp.proxyPort=3128 -Dhttps.proxyHost=proxy.corp.example -Dhttps.proxyPort=3128"
```

Không thêm username/password vào JVM command line vì chúng có thể bị hiển thị trong process listing, diagnostics hoặc deployment metadata. `http.nonProxyHosts` có ký tự `|` phải được escape/quote đúng qua shell, YAML và launcher khi được truyền; test giá trị JVM thực nhận thay vì nhìn chuỗi cấu hình ban đầu.

### 22.3. Proxy của build tool khác proxy của ứng dụng đang chạy

Maven, Gradle, npm, Docker build và Java HTTP client có thể sử dụng **các cấu hình proxy riêng**. Việc image build tải dependency thành công qua Maven proxy **không chứng minh** HTTP client của application runtime đang sử dụng đúng proxy. Tách test CI/build networking khỏi application outbound connectivity.

## 23. Khởi tạo cấu hình có validation, không “đợi request lỗi rồi sửa”

Một config loader nên kiểm tra:

1. `mode=REQUIRED` thì proxy host/port phải có và hợp lệ.
2. Scheme proxy phải thuộc danh sách transport hỗ trợ; không coi `socks5://` và `http://` thay thế nhau.
3. Username/password/credential provider phải có nếu proxy yêu cầu auth.
4. Bypass entries được normalize, không có `*` toàn bộ nếu egress owner không cho phép.
5. Chặn host rỗng, URI có userinfo, IP/port ngoài allowlist khi áp yêu cầu bảo mật.
6. Không có secret trong URL, logs hoặc metric labels.
7. Timeout của connect, pool acquire, TLS handshake và response được đặt hữu hạn.
8. Proxy selector và credential provider được đăng ký vào **đúng HTTP client instance**, không chỉ vào một config bean chưa dùng.

### 23.1. Parse URL của proxy có kiểm soát

Một helper cho URL proxy HTTP đơn giản:

```java
import java.net.URI;
import java.util.Locale;

public record ProxyEndpoint(
        String scheme, String host, int port) {

    public static ProxyEndpoint from(String raw) {
        URI uri = URI.create(raw);
        String scheme = uri.getScheme();
        String host = uri.getHost();
        int port = uri.getPort();

        if (scheme == null || host == null
                || port < 1 || port > 65535
                || uri.getRawUserInfo() != null
                || uri.getRawQuery() != null
                || uri.getRawFragment() != null
                || (uri.getRawPath() != null
                    && !uri.getRawPath().isEmpty())) {
            throw new IllegalArgumentException(
                    "Proxy URI không hợp lệ");
        }
        scheme = scheme.toLowerCase(Locale.ROOT);
        if (!scheme.equals("http")
                && !scheme.equals("https")) {
            throw new IllegalArgumentException(
                    "Proxy scheme không được hỗ trợ");
        }
        return new ProxyEndpoint(
                scheme, host.toLowerCase(Locale.ROOT), port);
    }
}
```

**Quan trọng:** helper chấp nhận `https://` về mặt cú pháp nhưng **không chứng minh transport được chọn hỗ trợ TLS tới HTTPS proxy**. Phải validate **capabilities** riêng cho từng stack, nếu không hỗ trợ thì fail configuration thay vì âm thầm gửi plain HTTP đến port của HTTPS proxy.

### 23.2. Không tự suy port mặc định từ origin

`https://inventory.example.com` thường có origin port 443, nhưng proxy có thể lắng nghe 3128, 8080 hoặc một port khác. Khi thiết lập proxy URI, port là port của proxy, **không phải port của Inventory**. Trộn hai port dẫn tới connection refused và khiến người vận hành sửa nhầm TLS trust.

## 24. Tránh nhầm bypass theo tên host với allowlist bảo mật

Một host có dạng `orders.svc.cluster.local` thường cần direct vì proxy bên ngoài cluster không biết DNS của cluster. Nhưng danh sách bypass **không phải** danh sách những host được phép truy cập.

Các lớp bảo vệ cần tách:

```mermaid
flowchart TD
    A["Outbound URL"] --> B["Validate URI / origin / scheme / port"]
    B --> C{"Origin được phép?"}
    C -->|Không| X["Reject SSRF / policy"]
    C -->|Có| D["Select proxy hay direct theo route policy"]
    D --> E{"Route được phép bởi egress ACL?"}
    E -->|Không| X
    E -->|Có| F["DNS + TCP + TLS theo route"]
    F --> G["Auth proxy/origin riêng"]
    G --> H["HTTP response + body validation"]
```

Một URL do user điều khiển có thể dùng IP literal, hostname đổi DNS, IDN/punycode hoặc redirects để lách danh sách. Nếu ứng dụng có khả năng tải URL tùy ý (webhook/test URL/image fetcher), cần biện pháp **SSRF guard chuyên dụng**:

- Chỉ cho schemes HTTP/HTTPS đã phê duyệt.
- Host/port allowlist và validation sau canonicalization.
- Xử lý IP private/link-local/loopback theo security policy, không chỉ string suffix.
- Giới hạn redirects và đánh giá lại origin/IP sau mỗi redirect.
- Egress firewall/network policies độc lập với lựa chọn `NO_PROXY`.
- Không sử dụng origin token cho redirect sang host chưa được cho phép.

**Không thêm `169.254.169.254` vào NO_PROXY rồi nghĩ nó bị chặn:** bypass có thể khiến client **đi direct tới metadata endpoint**, điều ngược lại với mục tiêu chống SSRF.

## 25. Proxy TLS inspection, CA doanh nghiệp và truststore

Khi gặp lỗi HTTPS chỉ trong môi trường có corporate proxy, đừng lập tức kết luận proxy username/password sai. Một số tổ chức có policy **TLS inspection**:

```mermaid
sequenceDiagram
    participant C as JVM HTTP Client
    participant P as Inspection proxy
    participant O as Inventory Origin
    C->>P: CONNECT inventory.example.com:443
    P-->>C: 200 Connection Established
    Note over C,P: TLS phía client được terminates bởi proxy theo policy
    P->>O: Kết nối TLS riêng tới origin
    O-->>P: Certificate/response từ origin
    P-->>C: Certificate do CA doanh nghiệp ký cho origin hostname
    Note over C: JVM kiểm tra trust chain + hostname
```

Với TLS inspection, JVM có thể thấy leaf certificate được ký bởi **CA doanh nghiệp** thay vì CA public thường gặp. Nếu CA chưa được trust, client có thể báo `PKIX path building failed`, `SSLHandshakeException` hoặc lỗi validation khác.

**Đây là thay đổi trust boundary quan trọng**, không chỉ “thêm một flag cho TLS chạy được”. Chỉ cài CA tổ chức khi đã được phê duyệt, phân phối đúng môi trường, có lifecycle/rotation và giới hạn trust scope nếu cần.

### 25.1. Không dùng trust-all hoặc NoopHostnameVerifier

Anti-pattern:

```text
trustAllCertificates = true
disableHostnameVerification = true
```

Hai lựa chọn này vô hiệu hóa phần cốt lõi của TLS server authentication, tạo nguy cơ MITM và credential disclosure. **Không áp dụng trong production**, kể cả khi lỗi chỉ xuất hiện sau khi đi qua proxy.

### 25.2. Truststore của JVM khác client certificate

| Thành phần | Chức năng | Khi cần |
| --- | --- | --- |
| Truststore / TrustManager | Xác minh certificate chain của bên kia | TLS tới origin hoặc proxy TLS |
| Keystore / KeyManager | Cung cấp client cert/private key | mTLS khi server/proxy yêu cầu |
| Proxy username/password | Xác thực với proxy ở HTTP level | 407 Basic/Negotiate tương ứng |
| Origin Bearer token | Xác thực HTTP với resource server | 401 Bearer theo contract |
| TLS hostname verification | Kiểm đúng identity hostname | Mọi TLS connection có hostname |

Sửa truststore không tự giải quyết 407; thêm proxy password không giải quyết certificate không tin cậy. Nếu mTLS thất bại **trước HTTP**, client có thể không nhận `401/407` nào.

## 26. Cấu hình TLS trust mà không làm yếu validation

JVM có thể cấu hình truststore theo các thuộc tính chuẩn tùy transport/JSSE:

```text
-Djavax.net.ssl.trustStore=/run/secrets/company-truststore.p12
-Djavax.net.ssl.trustStoreType=PKCS12
```

Password của truststore (nếu cần) nên được cung cấp qua một cơ chế secret-aware, không đặt rõ trong tài liệu, source hoặc JVM args dễ lộ. Cấu hình trên có tác dụng global với các consumer của JSSE default context, **không bảo đảm mọi HTTP transport/vendor connector sử dụng cùng truststore mặc định**.

Một số client cho phép cung cấp **`SSLContext`** hoặc SSL provider/TrustManager riêng, giúp chia trust theo domain thay vì mở rộng trust cho toàn JVM. Khi cần tin một CA cho inspection proxy nhưng không muốn cho các origins khác, thiết kế per-client trust policy theo security review và phiên bản transport.

### 26.1. HTTPS proxy và HTTPS origin: có thể có hai TLS layers

Nếu proxy endpoint là `https://proxy.corp.example:8443` và origin là `https://inventory.example.com`, client có thể cần:

1. TLS connection **đến proxy** với hostname/certificate của `proxy.corp.example`.
2. HTTP `CONNECT` trong connection tới proxy.
3. TLS connection **tới Inventory qua tunnel** (trừ khi có TLS inspection theo policy).

Không phải mọi HTTP client/transport/version đều hỗ trợ nested TLS như nhau. **Kiểm chứng capability**, không đơn giản đổi `http://proxy...` thành `https://proxy...` rồi giả kết nối sẽ thành công.

### 26.2. Certificate pinning và inspection có thể xung đột

Nếu client pin public key/certificate của Inventory, corporate TLS inspection có thể thay certificate chain và làm pinning thất bại. Đây có thể là **hành vi bảo vệ đúng**, không phải bug. Không xóa pinning hoặc hạ hostname verification tùy tiện; cần thống nhất kiến trúc trusted egress với security owner.

## 27. Giai đoạn timeout qua proxy

Một request HTTPS qua proxy có thể đi qua nhiều giai đoạn:

```text
Queue / bulkhead / pool acquire
  -> DNS proxy host
  -> TCP connect tới proxy
  -> TLS handshake tới proxy (nếu HTTPS proxy)
  -> HTTP CONNECT + proxy authentication (có thể nhiều challenge)
  -> TCP connect từ proxy tới origin
  -> TLS handshake tới origin
  -> HTTP request headers/body
  -> response headers/body
  -> decode/validate + release connection
```

| Giai đoạn | Triệu chứng phổ biến | Kiểu giới hạn cần xem |
| --- | --- | --- |
| Chờ queue hoặc pool | Pending tăng, timeout trước khi socket được cấp | Pool lease/queue timeout |
| DNS proxy | Unknown host hoặc resolver timeout | DNS/cache/resolver policy |
| TCP tới proxy | Connection refused/connect timeout | Connect timeout |
| Proxy auth | 407 hoặc CONNECT/auth exception | Auth rounds, credentials/scheme, overall deadline |
| Proxy→origin | 502/503/504 do proxy phát hoặc CONNECT fail | Proxy timeout/policy, caller deadline |
| TLS tới origin | Handshake/PKIX/hostname mismatch | TLS handshake timeout và truststore |
| Origin HTTP response | 401/403/429/5xx | HTTP error classification/retry policy |
| Streaming body | Body bị cắt, byte nhỏ giọt | Read timeout, total duration, max bytes |

**Connect timeout không đồng nghĩa timeout cho toàn bộ chuỗi CONNECT + TLS + HTTP body**. Read timeout có thể liên quan từng khoảng I/O, không tự bảo đảm overall deadline cho một stream liên tục. Cần truyền **remaining budget** xuyên qua queue, proxy, auth rounds, retry và response processing.

### 27.1. Proxy auth challenge không được cấp deadline mới

Nếu một request đã dùng 800 ms để kết nối proxy rồi nhận 407, request có thể chỉ còn 700 ms theo SLA 1,5 giây. Đừng restart timeout 1,5 giây cho vòng CONNECT/auth thứ hai. Nếu transport tự xử lý challenge, phải có overall operation deadline ở bên ngoài.

### 27.2. Caller timeout chưa chắc network đã dừng

`CompletableFuture.get(timeout)` ngừng đợi ở caller nhưng không bảo đảm HTTP socket đã đóng. Với JDK `sendAsync`, OkHttp `Call.cancel()` hoặc Reactor subscription, cần cơ chế cancellation thật và kiểm tra response/body release. Nếu proxy đang giữ tunnel, zombie call có thể giữ connection pool và thread thêm một thời gian.

## 28. Pooling: proxy connection và origin connection có thể khác

Khi mọi external origin đi qua cùng proxy, HTTP client có thể giữ các connection tới proxy, CONNECT tunnels tới từng origin và nhiều streams nếu HTTP/2 phù hợp. **Không suy ra một HTTP request tương đương một TCP connection**.

Một pool được cấu hình sai có thể gặp:

- Pool size thấp khiến nhiều request chờ connection lease dù proxy/origin vẫn khỏe.
- Connection reuse sai hoặc body không được đóng khiến `leased` tăng mãi.
- Proxy giới hạn số tunnels/connections hoặc áp quota theo client identity.
- Nhiều authentication retries làm tăng HTTP attempts và giữ socket lâu hơn.
- Route per proxy/origin khiến max-per-route khác max-total.
- Khi bypass host nội bộ, có pool route direct khác route qua proxy.

### 28.1. Không đóng shared client khi một request gặp 407

Nếu một `RestClient`/Apache/OkHttp/WebClient bean dùng chung cho 500 requests, một 407 của request A **không phải lý do đóng toàn bộ client/connection pool**. Request A cần kết thúc và release response/connection; shared client được đóng theo **application lifecycle**. Việc update proxy credential cũng nên có policy rotation/warm-up chứ không đập bỏ mọi connection không kiểm soát.

### 28.2. Connection credentials và HTTP request credentials

Một proxy có thể có authentication gắn với **connection** hoặc với **request/tunnel** tùy scheme. Đừng tự cache state auth ở application singleton theo tenant nếu transport dùng shared connections và auth scheme không an toàn cho multiplexing. Khi nhiều tenants/workloads cần proxy identities khác nhau, nên tách clients/pools hoặc sử dụng egress gateway identity theo chính sách.

## 29. Retry 407 có an toàn không?

Một vòng `407 → Proxy-Authorization → thử lại` cần được phân biệt với retry vì network/5xx:

1. Chỉ đáp ứng challenge từ **proxy đã được cấu hình và tin cậy**.
2. Chỉ dùng scheme mà client hỗ trợ và security policy cho phép.
3. Không quay vòng username/password trong một request để dò quyền.
4. Có giới hạn số vòng authentication và overall deadline.
5. Với HTTP request có body, cần biết transport đã gửi gì trước khi retry.
6. Với POST/PUT/PATCH hoặc upload stream, kiểm tra **body replayability và idempotency**; không gửi lại tùy tiện khi trạng thái xử lý không rõ.
7. Không dùng origin Bearer token làm proxy credential.
8. Khi một proxy báo 407 lặp, **dừng** và báo lỗi có nguồn, không chuyển direct nếu policy REQUIRED.

Với HTTPS `CONNECT` thông thường, proxy có thể challenge **trước khi client gửi encrypted request body tới origin**, nhưng client vẫn phải kiểm tra contract của HTTP stack/replay và side effects ở những attempts khác. Không suy “một 407 nghĩa origin chắc chắn chưa từng nhận bất kỳ attempt nào” trong một logical operation có nhiều hops/retries.

### 29.1. Rebuild headers khi retry

Nếu proxy challenge làm request được gửi lại, cần đảm bảo:

- `Proxy-Authorization` dành cho proxy; `Authorization` dành cho origin.
- Không duplicate/forward sensitive headers qua redirect cross-origin.
- Không giữ nonces/signatures đã hết hạn khi scheme yêu cầu tạo lại.
- Body publisher/source có thể phát lại hoặc replay bị chặn rõ.
- Trace ID của logical operation giữ nhất quán, attempt metadata được phân biệt.

## 30. Khi proxy không sẵn sàng: fail closed, fallback hay đổi proxy?

Giả sử `proxy.corp.example` không resolve hoặc proxy trả `503`. Có một số chiến lược, nhưng **không chiến lược nào được tự mặc định**:

| Chính sách | Cách xử lý | Điều kiện |
| --- | --- | --- |
| Fail closed | Trả dependency/egress unavailable, không direct | Proxy bắt buộc/egress kiểm soát |
| Secondary proxy | Chuyển sang proxy khác được allowlist | Credentials, trust, quota và routing phù hợp |
| Direct | Bypass proxy khi nó lỗi | Chỉ với destinations và use cases đã được security phê duyệt |
| Queue/retry | Lùi thời điểm gọi lại có giới hạn | Task còn deadline hoặc là job bền vững, có idempotency |
| Degraded/cache | Trả dữ liệu ít nhạy cảm theo freshness policy | Không làm giả tồn kho/giá/thanh toán |

**Không dùng một `ProxySelector.select(...)` trả cả proxy và `Proxy.NO_PROXY` như “fallback danh sách” nếu muốn fail closed**; tùy HTTP client, nó có thể thử direct sau khi proxy thất bại. Với `REQUIRED`, chỉ trả proxy(s) được phép và kết thúc operation khi tất cả không sẵn sàng.

### 30.1. Circuit breaker đặt cho ai?

Proxy là một dependency mạng **khác với Inventory**. Nếu proxy 407/503 hoặc proxy pool bão hòa, một breaker chỉ cho Inventory có thể mở nhầm và chặn các calls direct còn khỏe. Có thể cần quan sát/bulkhead riêng theo proxy route, đồng thời vẫn bảo vệ từng upstream theo business SLO. Đừng gom `PROXY_AUTH_REJECTED` và `ORIGIN_503` vào một error category duy nhất.

## 31. Lỗi proxy, TLS và origin: phân loại theo nguồn

Một bảng phân loại lỗi có thể giúp adapter, log, dashboard và retry policy nói cùng ngôn ngữ:

| Dấu hiệu | Nguồn có thể | Có HTTP response thật? | Hành động chính |
| --- | --- | --- | --- |
| `407` + `Proxy-Authenticate` | Forward proxy | Có response từ proxy | Kiểm tra proxy auth scheme/credential, không refresh origin token |
| `401` + `WWW-Authenticate` | Origin hoặc gateway origin | Có response HTTP | Xử lý origin authentication |
| `403` từ proxy ACL | Forward proxy | Có thể có response của proxy | Xem egress policy, không bypass mù |
| `403` từ Inventory | Resource server/WAF | Có response của origin/hop | Xem authorization/resource policy |
| `502` sau CONNECT thất bại | Proxy/gateway | Có thể là response của proxy | Kiểm tra proxy→origin DNS/connect |
| `503` từ proxy | Proxy quá tải/maintenance | Có response | Giảm outbound load, proxy failover nếu được phép |
| `504` từ gateway/proxy | Hop trung gian hết thời gian | Có response | Phân biệt thời gian chờ ở hop |
| `SSLHandshakeException` | TLS tới proxy hoặc origin | Có thể chưa có HTTP status | Kiểm certificate/trust/SNI/mTLS |
| `UnknownHostException` | Resolver của proxy hoặc direct origin | Không có HTTP response | Kiểm host nào được resolve ở hop nào |
| `ConnectException` | TCP tới proxy hoặc origin | Không có HTTP response | Kiểm route/port/firewall |
| Proxy pool pending/acquire timeout | HTTP client transport | Không nhất thiết | Kiểm pool/release/concurrency |
| `407` lặp nhiều vòng | Proxy credentials không được chấp nhận | Có proxy response hoặc exception | Dừng auth attempts, alert |
| Deadline hết khi chờ proxy | Client logical operation | Không nhất thiết | Cancel/cleanup, không retry sau expiry |

**Không gán status 407 cho request không có response chỉ vì log nói “proxy auth failed”.** Một số clients diễn đạt 407 của `CONNECT` bằng exception; telemetry cần giữ cả **auth stage** và **transport failure** thay vì tạo HTTP status giả trong mọi trường hợp.

### 31.1. Origin headers không phải proxy headers

Đối với response 401 từ Inventory, hãy xem `WWW-Authenticate` của origin. Đối với 407 từ proxy, xem `Proxy-Authenticate`. Không copy các challenge từ proxy tới public HTTP response nguyên trạng — chúng có thể tiết lộ realm, proxy hostname hoặc cơ chế authentication nội bộ.

### 31.2. Tránh retry amplification

Nếu JDK/OkHttp/Apache tự thử proxy credentials, application retry HTTP ba lần và service mesh retry hai lần, **một logical call có thể tạo nhiều lần mở tunnel/CONNECT/HTTP attempts**. Đặt overall deadline, max attempts, backoff có jitter và ghi rõ “attempt” ở từng tầng. 407 sai password không phải transient network error để retry liên tục.

## 32. Unit test ProxySelector: chứng minh host nào direct

Test proxy bypass **không cần Internet**: gọi trực tiếp `select(URI)` rồi kiểm tra loại `Proxy`. Với `EgressProxySelector` ở mục 14:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.net.Proxy;
import java.net.URI;
import java.util.List;
import java.util.Set;
import org.junit.jupiter.api.Test;

class EgressProxySelectorTest {

    private EgressProxySelector selector() {
        return new EgressProxySelector(
                "proxy.corp.example", 3128,
                Set.of("localhost", "127.0.0.1", "::1"),
                List.of(".svc.cluster.local", ".internal.example"));
    }

    @Test
    void localhostAndClusterServiceAreDirect() {
        assertEquals(
                Proxy.NO_PROXY,
                selector().select(
                        URI.create("http://localhost:8080/ready"))
                        .get(0));

        assertEquals(
                Proxy.NO_PROXY,
                selector().select(URI.create(
                        "https://inventory.svc.cluster.local/api"))
                        .get(0));
    }

    @Test
    void externalHostGoesThroughProxy() {
        Proxy selected = selector().select(URI.create(
                "https://inventory.example.com/v1/stocks"))
                .get(0);

        assertEquals(Proxy.Type.HTTP, selected.type());
        assertNotEquals(Proxy.NO_PROXY, selected);
    }

    @Test
    void lookalikeDomainMustNotBypass() {
        Proxy selected = selector().select(URI.create(
                "https://evilinternal.example/v1/stocks"))
                .get(0);
        assertEquals(Proxy.Type.HTTP, selected.type());
    }

    @Test
    void unsupportedSchemeMustBeRejected() {
        assertThrows(
                IllegalArgumentException.class,
                () -> selector().select(
                        URI.create("file:///etc/passwd")));
    }
}
```

**Vì sao test `evilinternal.example`?** Một matcher quá rộng như `endsWith("internal.example")` có thể cho host giả mạo bypass; dùng leading dot `".internal.example"` chỉ nhận đúng subdomain suffix. Nếu muốn cho apex `internal.example`, thêm nó vào exact-host set một cách rõ ràng.

### 32.1. Bộ test bypass nên rộng hơn vài trường hợp đẹp

| URI | Kỳ vọng trong policy minh họa | Ghi chú |
| --- | --- | --- |
| `http://localhost:8080` | Direct | Exact host |
| `http://127.0.0.1:9090` | Direct | Exact IPv4 loopback |
| `https://inventory.svc.cluster.local` | Direct | Cluster subdomain |
| `https://svc.cluster.local` | Proxy hoặc deny theo policy này | Apex chưa được allowlist |
| `https://orders.internal.example` | Direct | Suffix nội bộ |
| `https://internal.example` | Proxy hoặc deny | Không match suffix có leading dot |
| `https://evilinternal.example` | Proxy hoặc deny | Không được match suffix giả |
| `https://inventory.example.com` | Proxy | External host |
| `ftp://inventory.example.com` | Reject | Scheme bị chặn |
| `http://[::1]:8080` | Kiểm chứng IPv6 normalization | Tránh phụ thuộc cách URI/JDK biểu diễn literal |
| `http://169.254.169.254` | **Reject bằng SSRF guard** | ProxySelector đơn thuần chưa làm reject |
| `http://user:pass@example.com` | **Reject ở URI validation** | ProxySelector đơn thuần chưa chặn userinfo |

Một kết quả “Proxy” trong test này **không đồng nghĩa target được phép truy cập**: SSRF guard/egress allowlist nằm ngoài selector và cần kiểm thử riêng.

## 33. Integration test: bypass thực sự bỏ qua proxy

Unit test selector không chứng minh HTTP client **đã được gắn đúng selector**. Dùng một local origin và một fake proxy trên hai ports khác nhau để kiểm request thực sự đi đâu.

Ví dụ với MockWebServer 4.x và JDK HttpClient:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.net.ProxySelector;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.List;
import java.util.Set;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;

class ProxyBypassIntegrationTest {

    @Test
    void localhostRequestNeverReachesProxy() throws Exception {
        try (MockWebServer origin = new MockWebServer();
             MockWebServer fakeProxy = new MockWebServer()) {
            origin.start();
            fakeProxy.start();
            origin.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .setBody("origin-ok"));

            ProxySelector selector = new EgressProxySelector(
                    "127.0.0.1", fakeProxy.getPort(),
                    Set.of("localhost", "127.0.0.1"),
                    List.of(".internal.example"));
            HttpClient client = HttpClient.newBuilder()
                    .proxy(selector)
                    .build();

            URI target = URI.create(
                    origin.url("/check").toString());
            HttpResponse<String> response = client.send(
                    HttpRequest.newBuilder(target).GET().build(),
                    HttpResponse.BodyHandlers.ofString());

            assertEquals(200, response.statusCode());
            assertEquals("origin-ok", response.body());
            assertEquals(1, origin.getRequestCount());
            assertEquals(0, fakeProxy.getRequestCount());
        }
    }
}
```

Trong phiên bản MockWebServer 4.x, `url(...)` thường tạo loopback host, phù hợp exact bypass; **test phải xác minh URI host thực nhận** nếu harness/runtime khác. Mẫu này test **HTTP localhost**, không kiểm HTTPS CONNECT/TLS proxy.

### 33.1. Đảo test: external host phải đến proxy

Cho target URL là `http://external.example.invalid/resource` và fake proxy ghi lại request. Nếu client dùng HTTP proxy đúng, proxy có thể trả một response giả **mà không cần resolve hostname origin**. Assert:

- Fake proxy nhận request.
- Client không mở connection direct tới `external.example.invalid`.
- Request-target/Host đúng contract của HTTP proxy.
- Nếu proxy trả 407, client phân loại là proxy auth, không gọi token provider của origin.

Không đặt test lên Internet thật: hostname test `.invalid` giúp nhận diện việc client có cố resolve origin ngoài mong muốn. Với HTTPS, cần test harness có hỗ trợ **CONNECT tunnel** và TLS, không chỉ MockWebServer giả trả 200.

## 34. Integration test HTTP proxy 407 bằng server kiểm soát

Để kiểm challenge/credentials theo đúng implementation, có thể thiết lập fake **HTTP forward proxy** trên local port:

```text
Client -> FakeProxy
  GET http://upstream.example.invalid/check

FakeProxy response #1:
  HTTP/1.1 407 Proxy Authentication Required
  Proxy-Authenticate: Basic realm="test-egress"

Client gửi lại theo Authenticator nếu scheme/version hỗ trợ:
  Proxy-Authorization: Basic <test-credential>

FakeProxy response #2:
  HTTP/1.1 200 OK
  Content-Type: text/plain
  proxy-ok
```

**Assertion tối thiểu:**

1. Không có proxy credential trong **`Authorization` của origin**.
2. `Proxy-Authorization` chỉ được phát tới proxy test đã định.
3. Khi test credential sai, không có vòng lặp vô hạn.
4. HTTP request count/CONNECT count có upper bound; client có timeout.
5. Không log giá trị Basic header hoặc password.
6. Nếu cấu hình proxy REQUIRED mà 407 không giải quyết được, client **không tự fallback direct**.

### 34.1. Thận trọng với HTTPS CONNECT Basic của JDK

Một fake proxy chỉ trả `407` rồi `200` cho HTTP thường **không chứng minh** JDK có thể dùng Basic proxy auth khi tạo HTTPS tunnel. JDK có thể chặn scheme Basic trong CONNECT theo `jdk.http.auth.tunneling.disabledSchemes`. Cần integration test riêng:

```text
HTTP Client (JDK version đang chạy)
  -> HTTP proxy hỗ trợ CONNECT + auth
  -> TLS origin test với cert được trust

Check:
  CONNECT có được phép theo scheme an toàn?
  407 được xử lý hay bị reject?
  TLS handshake tới origin có xác thực hostname?
  Origin nhận đúng request sau CONNECT?
  Response/body/pool có cleanup trên failure?
```

**Không đổi global security property cho toàn CI/production chỉ để test Basic thành công**. Nếu cơ chế Basic CONNECT bị vô hiệu hóa vì lý do bảo mật, test nên xác nhận **lỗi được báo rõ** hoặc kiểm proxy auth mechanism khác đã được phê duyệt.

## 35. Test TLS và certificate ở đúng hop

Nên có ít nhất các bài test:

| Fixture | Kỳ vọng |
| --- | --- |
| Proxy HTTP tunnel, origin TLS cert trusted | CONNECT + TLS thành công |
| Proxy CONNECT trả 407 | Không cố parse `407` thành origin token expired |
| Origin cert expired | TLS authentication fail, không tự tắt verify |
| Origin hostname mismatch | Fail handshake/hostname verification |
| TLS inspection cert ký bởi CA chưa trust | Fail vì trust, không đoán proxy password sai |
| CA doanh nghiệp đã được phê duyệt và đúng truststore | Handshake có thể thành công với hostname validation |
| HTTPS proxy với cert invalid | Fail ở TLS tới proxy trước CONNECT |
| mTLS origin thiếu client cert | Fail theo TLS/mTLS policy, không gửi Bearer retry vô hạn |
| Proxy scheme/client không hỗ trợ HTTPS proxy | Fail config hoặc connection rõ, không gửi HTTP plain sai cổng |

### 35.1. Đọc nguyên nhân từ exception chain

`SSLHandshakeException` có thể chứa `CertPathValidatorException`, `CertificateException` hoặc hostname error. **Không phải mọi SSLHandshakeException đều do truststore**: protocol/cipher/SNI/mTLS và server behavior cũng quan trọng. Ghi **error category/phase** thay vì log raw request hoặc tắt SSL verification.

### 35.2. Test TLS inspection chỉ trong môi trường được phép

Nếu tổ chức cho phép inspection, tạo test CA được kiểm soát, cert có hostname/SAN đúng và inject truststore **riêng cho test client**. Không xuất private key hoặc CA nội bộ vào tài liệu/CI logs. Nếu policy cấm TLS interception cho một API có pinning, test nên chứng minh **client từ chối** inspection thay vì “lách” verification.

## 36. Ma trận lỗi và hành vi mong đợi

| Kịch bản | Cách mô phỏng | Điều phải chứng minh |
| --- | --- | --- |
| Proxy down | Fake proxy không listen | Connect timeout, không direct fallback nếu REQUIRED |
| Proxy DNS fail | Host proxy không resolve | Error phase là proxy DNS, không gọi origin token refresh |
| Proxy 407 Basic | Fake proxy yêu cầu auth | Challenge được xử lý theo credential policy |
| Proxy 407 lặp | Credential sai | Bounded auth rounds, không spam |
| Proxy cấm CONNECT port 443 | Proxy trả 403 | Egress policy error, không bypass direct |
| Proxy 502 | Không nối tới origin từ proxy | Phân biệt proxy gateway failure với origin 502 |
| Origin 401 Bearer | Tunnel/TLS thành công, origin trả 401 | Không đổi proxy password |
| Origin 403 scope | Origin trả 403 | Không retry proxy auth |
| Proxy 429 | Proxy áp quota | Retry/backoff theo deadline, không token storm |
| HTTPS proxy không được client hỗ trợ | Config `https://proxy` | Fail rõ, không downgrade |
| `NO_PROXY` sai separator | JDK nhận chuỗi comma thay vì `|` | Test route thực, sửa converter/config |
| Domain suffix gần giống | `evilinternal.example` | Không bypass |
| Host nội bộ | `*.svc.cluster.local` | Direct tới cluster network nếu ACL cho phép |
| Loopback IPv4/IPv6 | `127.0.0.1`/`::1` | Direct đúng theo matcher; không tự cấp quyền |
| CIDR trong NO_PROXY | `10.0.0.0/8` | Test support; không giả mọi stack hiểu |
| Proxy environment khác JVM props | Hai giá trị mâu thuẫn | Ghi nhận effective source theo config |
| Redirect cross-origin | Origin redirect sang host khác | Không forward Bearer/Proxy-Authorization sai host |
| HTTPS downgrade redirect | `https` → `http` | Chặn credentials leak |
| TLS cert invalid | Test server cert sai | Không trust-all |
| Response body không close | Giữ stream sau response | Pool leased/pending bất thường được phát hiện |
| Request body one-shot + 407 | Streaming upload | Không replay thiếu contract |
| Deadline hết khi retry auth | Giữ challenge response | Không tạo attempt mới |
| Nhiều replicas auth proxy | Gửi burst CONNECT | Có quota/rate/circuit policy, không storm |
| Multiple proxy identities | Hai workloads/tenants | Không lẫn credentials/pools |

**Mỗi test cần xác minh cả route và resource cleanup.** Chỉ `assertThrows(...)` không đủ để chứng minh socket/connection pool không bị giữ khi proxy/auth/connect thất bại.

## 37. Observability: nhìn được proxy route nhưng không lộ credentials

Trong production, lỗi proxy thường bị che bởi một exception cấp cao như `ResourceAccessException`, `WebClientRequestException` hoặc `IOException`. Nên gắn metadata **đúng nguồn và đúng giai đoạn**:

| Tín hiệu | Mục đích |
| --- | --- |
| `outbound_route=PROXY/DIRECT` | Biết lựa chọn routing thật của request |
| `proxy_identity` hoặc proxy alias | Phân biệt các proxy được phê duyệt, không chứa password |
| `proxy_auth_challenge_total` | Đo số 407/challenge per proxy |
| `proxy_auth_failure_total` | Phát hiện credential/scheme lỗi kéo dài |
| `proxy_connect_duration` | Đo thời gian tới proxy/CONNECT |
| `tls_handshake_duration` | Phân biệt TLS với response latency |
| `origin_http_status` | Ghi status từ origin khi có |
| `proxy_http_status` | Ghi status từ proxy khi xác định được |
| `egress_bypass_decisions_total` | Phát hiện thay đổi bất thường trong bypass |
| `proxy_pool_leased/pending` | Tìm saturation/leak |
| `request_total_duration` | Overall deadline của logical operation |
| `outbound_attempts_per_operation` | Phát hiện auth/retry amplification |
| `redirect_cross_origin_block_total` | Phát hiện lộ credentials tiềm tàng |
| `tls_validation_failure_total` | Phân loại certificate/hostname/trust issues |

Đây là **tên tín hiệu gợi ý**, không phải tên metric tự động do JDK/Apache/OkHttp/Reactor Netty bảo đảm cung cấp. Khi dùng Micrometer/Observation/OpenTelemetry, ưu tiên naming đã có và thêm nhãn có **cardinality hữu hạn**. Không dùng IP động, raw URI, tenant ID hoặc token value làm metric label.

### 37.1. Structured log mẫu

```json
{
  "client": "inventory-gateway",
  "method": "GET",
  "route": "/v1/stocks/{sku}",
  "outboundRoute": "PROXY",
  "proxyAlias": "corporate-egress-1",
  "proxyScheme": "http",
  "proxyAuthScheme": "Basic",
  "phase": "CONNECT_AUTH",
  "proxyHttpStatus": 407,
  "originHttpStatus": null,
  "retryCount": 0,
  "elapsedMs": 138,
  "outcome": "PROXY_AUTH_REJECTED"
}
```

**Không log:** `Proxy-Authorization`, `Authorization`, username/password, `Set-Cookie`, refresh token, proxy URL chứa userinfo, raw error body có PII, full URI chứa query nhạy cảm, hoặc toàn bộ environment variables.

### 37.2. Một số metric dễ khiến đội vận hành hiểu nhầm

- `originHttpStatus=null` khi bị 407 ở CONNECT là hợp lý; không ép thành `401` hay `500`.
- `http.client.requests` có thể tính cả proxy/auth retries theo cách khác nhau tùy instrumentation; cần đếm **logical calls** và **transport attempts** riêng.
- Khi request bị bypass direct, proxy không có log tương ứng **không phải bằng chứng request bị mất**. Cần quan sát route decision của client và request count ở origin.
- TCP connection pool leased có thể còn >0 khi request đang streaming hợp lệ; so sánh xu hướng và cleanup sau timeout/cancel, không kết luận leak từ một snapshot.

## 38. Chẩn đoán: bước nào lỗi khi chỉ production dùng proxy?

Một quy trình chẩn đoán theo thứ tự:

```mermaid
flowchart TD
    A["HTTP client gặp lỗi"] --> B{"Effective route là gì?"}
    B -->|DIRECT ngoài policy| C["Kiểm selector/env/JVM props"]
    B -->|PROXY| D{"Đã connect TCP tới proxy?"}
    D -->|Không| E["Proxy DNS/TCP/firewall"]
    D -->|Có| F{"Có 407/403 trước tunnel?"}
    F -->|407| G["Proxy credentials/scheme"]
    F -->|403| H["Proxy egress ACL"]
    F -->|Không| I{"CONNECT được thiết lập?"}
    I -->|Không| J["Origin route/DNS/port từ proxy"]
    I -->|Có| K{"TLS handshake đúng?"}
    K -->|Không| L["Truststore/hostname/mTLS/inspection"]
    K -->|Có| M["Origin HTTP status/body"]
    M --> N["Auth origin, timeout, schema, retries"]
```

### 38.1. Triệu chứng → kiểm tra đúng lớp

| Triệu chứng | Kiểm tra đầu tiên | Tránh làm gì |
| --- | --- | --- |
| 407 chỉ khi vào corporate network | Proxy challenge, credential provider, Basic CONNECT policy | Refresh Inventory Bearer token liên tục |
| 401 sau khi CONNECT xong | Origin `WWW-Authenticate` và token audience/scope | Đổi proxy password |
| 403 ở proxy gateway | Egress ACL/host/port restriction | Bật direct fallback ngoài chính sách |
| `UnknownHostException: proxy.corp.example` | DNS của proxy, config hostname | Sửa Inventory certificate |
| DNS `inventory.svc.cluster.local` lỗi ở proxy | Bypass/cluster DNS routing | Cho wildcard `*` bypass tất cả |
| PKIX sau proxy inspection | TLS trust chain, CA policy | Dùng trust-all SSL |
| Hostname mismatch | SAN/SNI/hostname định gọi | Bỏ hostname verification |
| Proxy 502/504 | Proxy→origin reachability, timeout, upstream health | Gán ngay lỗi cho Order API auth |
| Một bean RestClient chạy, WebClient không | Underlying connector/config/NO_PROXY semantics | Giả một env tác dụng cho cả hai |
| Curl chạy, Java lỗi | Curl env semantics khác JVM ProxySelector | Coi curl là test kết luận Java |
| Proxy pool chờ lâu | Pool size/per-route, body leaks, slow streams | Tăng max connections vô hạn |
| User A log request B proxy identity | Mutable shared client state/ThreadLocal leak | Bỏ tenant isolation |

### 38.2. “Curl chạy được” không xác nhận JVM đúng

`curl` có thể hiểu `https_proxy`, `no_proxy` theo cú pháp riêng, còn Java networking có thể đang dùng `https.proxyHost` và `http.nonProxyHosts` hoặc một selector riêng. Do đó, xác minh:

1. Effective endpoint/port và proxy route của **Java process**.
2. Loại HTTP client/connector mà request thật đang sử dụng.
3. Cấu hình auth scheme và restrictions của JDK/transport.
4. Certificate chain được trình bày **cho JVM**, không chỉ truststore của shell tool.
5. Status/headers được trả tại proxy hay origin.

Không chạy test bằng một công cụ rồi tuyên bố mọi client cùng cấu hình đã hoạt động.

## 39. Bảo mật: những anti-pattern cần loại bỏ

| Anti-pattern | Nguy cơ | Mẫu thay thế |
| --- | --- | --- |
| `trustAll` hoặc `NoopHostnameVerifier` | MITM, lộ token/body | Truststore/hostname policy đúng |
| Proxy password trong URL | Lộ qua log/config/process | Credential provider/secret manager |
| Dùng `Authorization` thay `Proxy-Authorization` | Gửi sai credential cho origin | Tách authenticator theo proxy |
| Dùng origin Bearer để trả 407 | Lộ token hoặc loop lỗi | Proxy auth challenge handler |
| Copy toàn bộ inbound headers sang outbound | Lộ cookies/token, hop-by-hop headers | Explicit allowlist |
| `NO_PROXY=*` để “sửa” timeout | Bypass egress audit/control | Matcher tối thiểu, verify |
| Direct fallback khi proxy REQUIRED hỏng | Vi phạm DLP/egress policy | Fail closed/proxy dự phòng được phép |
| Chấp nhận untrusted host vào bypass list | SSRF truy cập nội bộ | Destination allowlist và policy owner |
| Một singleton `currentProxyPassword` theo user | Data race, lẫn credentials | Per-client trust domain/immutable settings |
| Tắt CONNECT Basic restriction không review | Credential disclosure | Scheme/transport được phê duyệt |
| Dùng cùng token cho proxy và origin | Sai audience/credential boundary | Identity riêng theo hop |
| Log `Proxy-Authorization` khi debug | Lộ bí mật dưới dạng Base64 | Redaction, metric by category |
| Đặt CA tùy ý vào truststore toàn JVM | Mở rộng trust không cần thiết | Scope trust và phân phối có kiểm soát |
| Tạo client mới mỗi HTTP request | Socket/TLS/pool thrash | Shared managed clients + per-request headers |
| Giữ response body không đóng sau lỗi | Pool cạn, timeout dây chuyền | Consume/close/release mọi nhánh |
| Retry POST/upload mù sau 407 | Duplicate side effects hoặc stream lỗi | Replay policy/idempotency |
| Dùng `System.setProperty` trên mỗi request | Race giữa requests/tenants | Per-client ProxySelector/route planner |

### 39.1. Header khác nhau về trust boundary

`Proxy-Authorization` nhắm tới **proxy hop**; `Authorization` nhắm tới **origin authentication**. `X-Correlation-Id` phục vụ observability nhưng không phải credential. `Forwarded`/`X-Forwarded-*` do proxy/gateway đặt không tự đáng tin từ Internet client; downstream phải có trust chain và policy chống header spoofing.

### 39.2. Không bỏ qua CONNECT status và TLS errors

Một CONNECT trả `200 Connection Established` không có nghĩa origin TLS đã hợp lệ. Một HTTP response 200 từ origin cũng không chứng minh response body đúng schema hoặc dữ liệu được phép tiết lộ. Duy trì kiểm tra ở từng lớp.

## 40. Runbook vận hành khi proxy lỗi

**Tình huống:** Deployment mới làm Inventory GET tăng timeout, một số requests trả 407 còn những requests gọi localhost chạy bình thường. Trước khi rollback hoặc đổi global settings:

1. **Xác định effective HTTP client:** JDK HttpClient, Apache RestClient, Reactor Netty WebClient, OkHttp hay Feign backend? Đừng suy chỉ từ API facade.
2. **Xác định route decision:** target hostname/port, route PROXY hay DIRECT, bypass matcher đã apply chưa?
3. **So config sources:** container env, JVM properties, per-client config; tìm các giá trị mâu thuẫn, không in secrets.
4. **Xác minh proxy TCP:** DNS, IP/port, firewall, service discovery và IPv4/IPv6.
5. **Xác minh challenge:** response 407/`Proxy-Authenticate`, scheme, số auth rounds và identity mà proxy mong đợi.
6. **Kiểm basic CONNECT restrictions:** JDK policy và proxy transport/TLS requirement; không tự tắt restrictions.
7. **Kiểm CONNECT ACL:** proxy có cho host:443, domain nội bộ/ngoại bộ theo policy không?
8. **Kiểm TLS:** truststore/CA, certificate hostname/SAN, mTLS và TLS inspection theo security policy.
9. **Kiểm origin HTTP:** sau TLS, Inventory có 401/403/429/5xx thật không; có body/contract lỗi không?
10. **Kiểm tài nguyên:** active calls, leased/pending connections, executor queue và response body cleanup.
11. **Áp sửa có phạm vi:** đúng per-client config/secret rotation/bypass pattern, không reset global JVM props tùy tiện.
12. **Chạy regression test:** external qua proxy, internal direct, sai credential 407, TLS invalid, redirect cross-origin, deadline/cancellation.
13. **Quan sát sau rollout:** lỗi giảm, không tăng 407 retries, không bypass ngoài policy, không lộ credentials trong logs.
14. **Ghi incident record:** proxy alias, nguồn config, transport version, nguyên nhân gốc và những thay đổi bảo mật được phê duyệt.

### 40.1. Khi credential proxy được rotate

- Không in secret cũ/mới ra terminal/log.
- Xác định proxy authentication được cache theo connection hay request.
- Các clients dùng chung có thể cần reinitialize/reload theo cơ chế transport hỗ trợ; làm theo rollout có kiểm soát, không đóng pool của mọi request cùng lúc.
- Đo 407 trước/sau rotation và đảm bảo mọi replica dùng cùng chính sách.
- Không dùng credential của môi trường staging để “test nhanh” production proxy.

### 40.2. Khi danh sách NO_PROXY thay đổi

- Test exact host, suffix/apex, tương tự `evilinternal.example`, IPv6, IP literal, port và redirects.
- Xem những hosts có thể direct bypass proxy nhưng **chưa được egress ACL cấp quyền**.
- Cập nhật converter/config cho **từng HTTP stack**, không chỉ một env var.
- Rollout theo canary/limited clients và quan sát `outboundRoute`, DNS/errors và proxy request count.

## 41. Bài tập tình huống

**Bối cảnh:** `Order API` chạy 15 pods. Mọi request tới `https://inventory.example.com` phải đi qua `http://egress.corp.example:3128`; mọi `*.svc.cluster.local` phải đi direct trong cluster. Proxy yêu cầu authentication nhưng không cho Basic qua HTTPS CONNECT trên JDK đang dùng. Một số pods chạy Spring RestClient với Apache HC5, những pod khác chạy WebClient/Reactor Netty. Deployment cấu hình:

```dotenv
HTTPS_PROXY=http://egress.corp.example:3128
NO_PROXY=localhost,*.svc.cluster.local
```

Sau rollout, Inventory bị timeout, service discovery của cluster có lúc đi qua proxy và access logs của egress có `407`.

**Yêu cầu:**

1. `HTTPS_PROXY` có bảo đảm cả Apache RestClient và Reactor Netty WebClient cùng đi qua proxy không?
2. Vì sao `*.svc.cluster.local` có thể không được hiểu giống nhau ở mọi client?
3. Với Java `http.nonProxyHosts`, dùng delimiter nào? Có copy nguyên chuỗi `NO_PROXY` không?
4. Với Reactor Netty `nonProxyHosts`, vì sao cần một Java regex đúng?
5. Proxy 407 có liên quan đến Bearer token `inventory.read` của Inventory không?
6. Nếu JDK chặn Basic CONNECT, có nên tắt global disabledSchemes để “fix nhanh” không?
7. Khi corporate proxy dùng TLS inspection CA, cách xử lý `PKIX path building failed` là gì?
8. Nếu egress proxy không hoạt động, có nên direct tới Inventory dù policy yêu cầu proxy?
9. Vì sao 15 pods cùng retry 407 có thể tạo traffic storm?
10. Những test nào chứng minh internal service direct, external qua proxy, auth 407 và TLS trust đều đúng?

**Gợi ý lời giải:**

- Không có guarantee các HTTP stacks đọc chung environment. Cấu hình **đúng backend** và có integration test route thực tế.
- `NO_PROXY` comma-separated không thể copy nguyên sang `http.nonProxyHosts` phân tách bằng `|`, hoặc `nonProxyHosts` regex của Reactor Netty. Với domain suffix, cần match host/apex theo policy cụ thể và test hostname tương tự để tránh bypass quá rộng.
- `407` là proxy authentication; Bearer access token của origin giải quyết `401` từ Inventory, không phải CONNECT challenge.
- JDK Basic CONNECT restriction là vấn đề bảo mật/transport capability; chọn proxy scheme/transport đã được phê duyệt, không tắt bảo vệ toàn JVM tùy tiện.
- `PKIX` yêu cầu xác minh trust chain/hostname/truststore và chính sách CA inspection; không trust-all.
- Nếu policy bắt buộc proxy, **fail closed**, không tự direct fallback.
- Bounded retry/auth rounds và jitter/rate control ngăn 15 pods đồng thời spam CONNECT, trong khi overall deadlines và pool cleanup bảo vệ thread/socket.
- Test `ProxySelector` + local HTTP origin/proxy khác ports, fake proxy 407, HTTPS CONNECT TLS harness, redirect cross-origin, pool leaks và source-of-truth config thực sự dùng trong mỗi pod.

## 42. Tổng kết

**Proxy configuration là một phần của security boundary và HTTP request lifecycle**, không chỉ là hostname và port.

- **`407 Proxy Authentication Required`** đến từ forward proxy: `Proxy-Authenticate`/`Proxy-Authorization` dùng credential **riêng**. **`401 Unauthorized`** của origin dùng `WWW-Authenticate`/`Authorization`; không chuyển đổi hai loại credentials.
- **HTTPS qua HTTP proxy** thường dùng `CONNECT` rồi TLS tới origin. CONNECT thành công chưa chứng minh TLS trust hoặc response hợp lệ; Basic CONNECT có thể bị JDK hạn chế vì rủi ro lộ credential.
- **`HTTP_PROXY`/`HTTPS_PROXY`/`NO_PROXY`**, JVM `http.proxyHost`/`https.proxyHost`/`http.nonProxyHosts` và cấu hình per-client **không có một semantics/precedence phổ quát**. Mỗi HTTP stack cần cấu hình/routing test riêng.
- **Bypass** chỉ quyết định direct/proxy, không phải quyền truy cập. Áp allowlist, DNS/IP validation, egress ACL, SSRF guard và redirect policy theo trust boundary.
- Với **JDK HttpClient**, dùng `ProxySelector` và `Authenticator`; với **RestClient/Apache HC5**, dùng request factory, route planner và credentials provider; với **OkHttp**, dùng `proxySelector`/`proxyAuthenticator`; với **WebClient/Reactor Netty**, dùng `proxy(...)`/`nonProxyHosts` đúng pattern. Mỗi stack có lifecycle và TLS capabilities riêng.
- Đặt **connect/TLS/response/overall timeouts**, retry budget, connection pooling, cancellation/cleanup và observability theo từng hop. Proxy lỗi không được làm ứng dụng bypass egress security hoặc lưu credentials sang host khác.
- **Kiểm thử thực tế** phải chứng minh request nào đi direct, request nào qua proxy, authentication 407 dừng đúng lúc, TLS validation không bị hạ và connection/body được thu hồi.

Trong module **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`**, HTTP client chỉ thực sự đáng tin cậy khi **định tuyến đúng, xác thực đúng hop, bảo vệ TLS, không rò bí mật và có thể chẩn đoán lỗi theo từng giai đoạn**. Xây một hợp đồng proxy/bypass/tin cậy rõ ràng cho từng môi trường sẽ ngăn những lỗi chỉ xuất hiện ở production và tránh các “cách sửa nhanh” làm suy yếu bảo mật.
