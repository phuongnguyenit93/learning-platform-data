# Khác biệt giữa curl, Postman và ứng dụng do proxy, TLS hoặc header

Một API đối tác trả `200 OK` khi kỹ sư chạy `curl` trên laptop và khi thử trong Postman. Thế nhưng service Java triển khai trong container lại nhận `407 Proxy Authentication Required`, `SSLHandshakeException` hoặc `403 Forbidden`. Có lúc cả ba công cụ đều trả `200` nhưng body khác nhau. Kết luận vội rằng “API lúc được lúc không” thường khiến nhóm sửa sai chỗ: tăng timeout, tắt kiểm tra chứng chỉ hoặc retry một lỗi cấu hình vĩnh viễn.

**Các lệnh nhìn giống nhau không nhất thiết tạo cùng một HTTP exchange.** Kết quả chịu ảnh hưởng của proxy, DNS và network namespace, TLS trust, SNI, ALPN/HTTP version, client certificate, headers, cookies, redirect, body encoding, connection reuse và cả identity mà công cụ đang mang theo. Muốn chẩn đoán chính xác, phải so sánh **request thực tế trên cùng đường mạng và cùng cơ chế xác thực**, không chỉ so URL hiển thị.

Bài thuộc chương **Vận hành và sự cố** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Phạm vi module là thiết kế HTTP client tin cậy cho tích hợp dịch vụ — URI, header, phương thức, phản hồi, authentication, timeout, retry, quản lý kết nối, quan sát và kiểm thử các tình huống mạng bất thường với JDK `HttpClient`, Spring `RestClient`/`WebClient`. Bài này xây dựng quy trình điều tra sự khác biệt giữa `curl`, Postman và ứng dụng, sử dụng Java 17 và ví dụ Spring Boot 3.x/Spring Framework 6.x với lưu ý về khác biệt phiên bản. Không có yêu cầu `SPECIAL_NOTE` bổ sung.

> **Nguyên tắc xử lý:** Không sửa production chỉ vì một tool khác gọi được API. Trước hết xác minh **nơi thực thi → route/proxy → TLS → request bytes/headers → redirect/auth → response/error mapping**. Giữ nguyên bảo vệ TLS và bí mật; thay đổi từng giả thuyết một.

## 1. Ba công cụ, ba môi trường, ba đường thực thi

| Thành phần | curl trong shell | Postman | Ứng dụng Java/Spring |
| --- | --- | --- | --- |
| Nơi thực thi | Máy/container nơi lệnh `curl` được chạy | Desktop application, agent hoặc runtime khác tùy chế độ | JVM process, container/pod/VM thật |
| Proxy | Proxy options và environment variables phù hợp curl | Proxy settings, system proxy hoặc agent settings | `ProxySelector`, JVM properties, client connector/request factory |
| TLS trust | Backend TLS của bản curl, OS store/CA bundle tùy build | Trust settings và custom CA/certs theo Postman runtime | JSSE default/custom `SSLContext`, truststore, Java security providers |
| Client certificate | `--cert`/`--key` hoặc OS key store tùy build | Client certificates theo host/runtime | KeyManager/keystore/SSLContext, SSL bundle theo framework |
| Headers/cookies | Flags và cookie jar nếu bật | Collection headers, authorization helpers, cookie jar, scripts | Client defaults, interceptors/filters, security context |
| Redirect | Theo `--location` và các tùy chọn | Postman settings/runtime | `HttpClient.Redirect`, connector/client settings |
| HTTP version | Theo build và options `--http1.1`/`--http2` | Tùy runtime và settings | JDK/Apache/Reactor Netty, ALPN, origin support |
| Timeout/retry | Flags hoặc gọi shell wrapper | Runtime/collection scripts | Policy app, SDK, gateway, pool, transport |
| Quan sát | Verbose/trace, timings, response metadata | Postman Console và response details | Metrics/traces/logs, request interceptors, network diagnostics |

Không áp dụng một giả định cho mọi phiên bản công cụ. Một bản curl Windows có thể dùng Schannel và Windows certificate store, trong khi bản khác dùng OpenSSL với CA bundle. Postman desktop và cloud/agent runtime có thể có network settings khác nhau. JVM trong pod **không tự kế thừa** proxy hay root CA mà browser hoặc terminal của laptop đang sử dụng.

### 1.1. Sơ đồ đường mạng cần tái dựng

```mermaid
flowchart LR
    A["curl shell<br/>laptop"] --> P1["Shell proxy config"]
    B["Postman / agent"] --> P2["App/agent proxy config"]
    C["Java JVM<br/>container"] --> P3["ProxySelector / HTTP connector"]
    P1 --> N["Corporate proxy?"]
    P2 --> N
    P3 --> N
    N --> T["TLS handshake / possible TLS inspection"]
    T --> O["Origin API"]
```

Các mũi tên là **đường có thể có**, không khẳng định cả ba luôn qua cùng proxy. Nếu không có proxy, client có thể kết nối trực tiếp đến origin. Corporate proxy có thể chỉ tunnel TLS bằng `CONNECT` hoặc thực hiện TLS interception với CA doanh nghiệp. Hai chế độ này dẫn tới yêu cầu trust khác nhau.

### 1.2. Chọn cùng một vantage point trước khi so sánh

So sánh “curl laptop thành công” với “Java trong Kubernetes thất bại” đang so hai biến một lúc: **client implementation** và **network environment**. Nên thực hiện bốn phép đo nếu được phép:

1. Curl ngay trong **cùng runtime/container/network namespace** với ứng dụng hoặc debug container được ủy quyền có đường mạng tương đương.
2. Java client tối giản chạy trong môi trường tương tự, dùng đúng proxy/trust settings.
3. Curl và Postman trên máy phát triển, ghi rõ runtime/proxy/CA.
4. Request thực từ application cùng thời điểm tới cùng API endpoint/tenant đã xác thực.

Nếu không thể chạy curl trong production pod vì image không có công cụ hoặc quyền hạn, dùng staging cùng egress policy và server-side network telemetry; **không cài thêm binary vào production** trái quy trình chỉ để thử.

## 2. “Cùng request” nghĩa là những gì?

Đối chiếu request ở ít nhất các lớp:

| Lớp | Cần khớp | Ví dụ lệch |
| --- | --- | --- |
| Logical operation | Business action, tenant, caller, time window | Postman dùng admin token; Java dùng service account |
| URI | Scheme, authority, path, query names/values và encoding | `/a%2Fb` khác `/a/b` |
| Method | GET/POST/PUT/PATCH/DELETE/HEAD | Curl `--data` làm request thành POST |
| Headers | Accept, Content-Type, Authorization, Host/authority, Cookie, custom headers | Postman thêm Cookie hoặc header script |
| Body | Exact payload semantics, charset, JSON structure, compression | Java gửi form; curl gửi raw JSON |
| Routing | DNS answer, proxy/no-proxy, IPv4/IPv6, source IP | Partner allowlist chỉ chấp nhận egress IP laptop |
| TLS | SNI, CA trust, hostname, mutual TLS, TLS version, ALPN | Java truststore thiếu corporate CA |
| Redirect | Follow/stop, origin changes, header forwarding | Postman follow 302; Java dừng |
| HTTP protocol | HTTP/1.1 vs HTTP/2, transfer encoding | Proxy không hỗ trợ H2 upstream |
| Lifecycle | Connection reuse, timeouts, retries, concurrency | Java timeout do pool pending, curl thử đơn lẻ |

Một screenshot cho thấy `GET https://api.partner.example/orders/42` ở cả ba công cụ **không chứng minh** request body/headers/token, đường proxy hay TLS trust giống nhau.

### 2.1. Định nghĩa request fingerprint an toàn

Để so sánh mà không lộ secret, có thể ghi:

```text
operation       = get-order
method          = GET
scheme          = https
authority       = api.partner.example:443
uri_template    = /v1/orders/{id}
query_keys      = [include]
accept          = application/json
content_type    = absent
authorization   = bearer-present (do not log token)
cookie          = absent/present only
body_bytes      = 0
proxy_mode      = direct / corporate-http-proxy
http_version    = h1 / h2
tls_sni         = api.partner.example
trace_id        = internal trace context (not a metrics label)
```

Không log full URL có signed query, raw Bearer token, `Cookie` hoặc request body nhạy cảm. Hash cũng không tự làm PII an toàn; token/IDs có thể bị dò đối chiếu hoặc tạo high-cardinality telemetry. Dùng allowlisted route templates và header-presence indicators khi cần chẩn đoán.

## 3. Tách triệu chứng ngay từ đầu

| Triệu chứng | Lớp nghi vấn chính | Chưa nên kết luận |
| --- | --- | --- |
| `UnknownHostException` hoặc resolution failure | DNS/resolver/network namespace | Chứng chỉ TLS sai |
| `ConnectException: Connection refused` | TCP/proxy/port | HTTP 500 từ API |
| Connection timeout | Route/firewall/proxy/connect budget | Server đã xử lý request |
| `407 Proxy Authentication Required` | HTTP proxy authentication | Bearer token cho origin sai |
| `PKIX path building failed` | Certificate chain/truststore/interception | HTTP Authorization sai |
| `No subject alternative DNS name` | TLS hostname verification | Bị rate limit |
| `bad_certificate`/TLS alert | Peer/client cert, protocol/cipher, trust | Body JSON sai |
| `401 Unauthorized` | Origin/gateway authentication | Proxy 407 hoặc TLS handshake |
| `403 Forbidden` | Permission, WAF, allowlist, policy | Chỉ là token hết hạn |
| `400/404` chỉ ở Java | URI encoding, Host, API version, request semantics | API intermittent |
| `406`/`415` | Accept/Content-Type/body | Socket/network lỗi |
| `429` | Rate limits, identity or IP quota | Transport timeout |
| `301/302/307/308` | Redirect target/policy | “Tool tự xử lý giống nhau” |
| `200` nhưng body khác | Accept-Language, cookies, identity, Accept-Encoding, cache | Dữ liệu upstream ngẫu nhiên |
| Read timeout sau khi có TCP | Origin/proxy/response body stall, pool/wait policy | Connect timeout |
| Chỉ fail khi concurrent | Pool saturation, token refresh race, rate limit, retry storm | “curl luôn đúng” |

Lỗi TLS thường xảy ra **trước khi có origin HTTP response**. Không gán TLS/DNS/connect failures thành `status=500` chỉ để metric có số; ghi error category/exception và status unknown theo convention.

### 3.1. Lược đồ triage theo lớp

```mermaid
flowchart TD
    A["Ứng dụng khác kết quả curl/Postman"] --> B{"Đã kết nối TCP / proxy chưa?"}
    B -->|Không| C["Kiểm tra DNS, egress, proxy, port, timeout"]
    B -->|Có| D{"TLS handshake hoàn tất?"}
    D -->|Không| E["CA/truststore, hostname/SNI, mTLS, TLS version/ALPN"]
    D -->|Có| F{"Có origin HTTP response?"}
    F -->|Không| G["Proxy tunnel, read timeout, reset, stream"]
    F -->|Có| H["So method/URI/query/headers/cookies/auth/body/redirect"]
    H --> I["So status, Content-Type, JSON và error mapping"]
```

Trong thực tế một proxy có thể trả HTTP response **trước TLS tới origin**, ví dụ `407` khi thiết lập CONNECT tunnel. Vì vậy log response code phải gắn **nguồn**: proxy hay origin.

## 4. Proxy: “cùng URL” có thể đi hai con đường hoàn toàn khác

**Forward proxy** nhận request thay cho client. Với HTTP origin, client có thể gửi URL dạng absolute-form tới proxy; với HTTPS origin, proxy HTTP thông thường nhận `CONNECT host:443` để mở tunnel TCP, sau đó client tiến hành TLS tới origin bên trong tunnel.

```text
HTTP through forward proxy:
  client --HTTP GET http://api.partner.example/v1/orders/42-->
  proxy  --HTTP GET /v1/orders/42---------------------------> origin

HTTPS through HTTP proxy:
  client --CONNECT api.partner.example:443------------------> proxy
  client <--HTTP/1.1 200 Connection Established-------------- proxy
  client ==TLS handshake / encrypted HTTP stream============> origin
```

Trong trường hợp TLS interception, doanh nghiệp có thể chấm dứt TLS ở proxy, kiểm tra nội dung và thiết lập TLS riêng tới origin. Khi đó certificate **mà Java nhìn thấy** có thể do corporate CA ký, không phải chain public của origin. Cần trust CA theo chính sách tổ chức, không tắt certificate verification.

### 4.1. Các dạng cấu hình proxy thường gặp

| Kiểu | Ví dụ | Lưu ý |
| --- | --- | --- |
| Explicit HTTP proxy | `http://proxy.corp.example:8080` | HTTP và HTTPS-origin có thể qua một forward proxy |
| HTTPS proxy | HTTPS *kết nối tới proxy* | Khác “dùng HTTP proxy để truy cập HTTPS origin” |
| SOCKS5 | `socks5://...` | DNS resolution ở client hay proxy tùy biến thể/implementation |
| System proxy/PAC | OS/browser tự chọn theo URL | Không bảo đảm JVM hoặc CLI tự theo |
| Transparent proxy | Network route intercept | Client có thể không biết; certificate/policy vẫn ảnh hưởng |
| No-proxy/bypass | Host/domain/IP được đi trực tiếp | Cú pháp khác giữa curl, JVM, Netty và Postman |

Từng client có quy tắc chọn proxy khác nhau. Một wildcard hay CIDR match trong biến `NO_PROXY` không phải luôn được tất cả tools hiểu giống nhau. Khi cần bypass mạng nội bộ hoặc metadata endpoint, phải kiểm thử bằng **địa chỉ/host đích cụ thể** thay vì suy từ một chuỗi pattern.

### 4.2. Environment variables của curl không phải cấu hình JVM

Các biến thường gặp:

```text
http_proxy=http://proxy.corp.example:8080
HTTPS_PROXY=http://proxy.corp.example:8080
ALL_PROXY=socks5://proxy.corp.example:1080
NO_PROXY=localhost,127.0.0.1,.svc.cluster.local
```

Với curl, `http_proxy` dạng chữ thường được dùng; nhiều bản curl cố ý không chấp nhận `HTTP_PROXY` chữ hoa cho HTTP scheme vì lịch sử rủi ro CGI/header injection. `HTTPS_PROXY`/`https_proxy` và `ALL_PROXY` được hỗ trợ theo logic curl/version. `NO_PROXY`/`no_proxy` chỉ định bypass; mức hỗ trợ wildcard/CIDR/phân biệt case thay đổi theo tool và phiên bản.

**Không suy ra** một JVM `HttpClient.newHttpClient()`, Reactor Netty hoặc Apache HttpClient tự đọc các env vars này giống curl. JVM thường dùng `ProxySelector`, system properties hoặc connector config; một số framework/platform có cơ chế chuyển env vars sang cấu hình riêng, cần xác minh thực.

### 4.3. Hành vi 407 khác 401

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="corporate-egress"
```

`407` là proxy yêu cầu xác thực; `401` với `WWW-Authenticate` thường từ origin/gateway. Cách sửa sai là thêm `Authorization: Bearer ...` cho origin hoặc copy token API sang `Proxy-Authorization`. Hai loại credentials thuộc **hai trust boundaries khác nhau**, và proxy credential chỉ được gửi tới proxy đã xác thực.

Nếu xảy ra `407` trong `CONNECT` trước TLS, client có thể không nhận origin status; framework có thể báo proxy tunnel failure thay vì `RestClientResponseException` 407, tùy transport. Đừng dựa duy nhất vào exception class mà bỏ qua proxy logs.

### 4.4. Sự khác biệt do môi trường triển khai

| Môi trường | Điều cần kiểm chứng |
| --- | --- |
| Laptop shell | `curl` binary nào, proxy env của shell và CA bundle |
| Postman desktop | Proxy của Postman hoặc system proxy; certificate settings riêng |
| Docker container | Env thực trong process, resolv.conf, CA/JVM truststore |
| Kubernetes Pod | Egress network policy, service mesh sidecar, DNS search domains |
| CI runner | Proxy env, trust CA, network ACL và ephemeral credentials |
| Cloud runtime | NAT egress IP, firewall, private endpoint, DNS split-horizon |

Đôi khi laptop/Postman đi qua proxy doanh nghiệp có IP trong allowlist của partner, nhưng pod trên cloud đi bằng NAT IP khác nên bị `403`. Đây là **egress/authorization policy**, không phải Spring bug. Không sửa bằng cách giả mạo `X-Forwarded-For`: upstream có thể bỏ qua hoặc coi đó là header không đáng tin.

## 5. curl: chẩn đoán có chủ đích, không biến verbose thành lộ token

`curl` hữu ích vì có thể tách nhiều biến thử nghiệm. Trước khi so sánh, xác minh đúng executable/backend:

```bash
curl --version
```

Output cho biết curl version, TLS backend (OpenSSL, Schannel hoặc backend khác), HTTP/2 capability và các protocol features được build. Hai machines đều có lệnh `curl` nhưng không có nghĩa hai TLS stacks giống nhau.

### 5.1. Kiểm tra request không mang secret

```bash
curl --http1.1 \
  --request GET \
  --header 'Accept: application/json' \
  --connect-timeout 3 \
  --max-time 10 \
  --output /dev/null \
  --write-out 'status=%{http_code} remote_ip=%{remote_ip} dns=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total}\n' \
  'https://api.partner.example/v1/health'
```

Đây là lệnh minh họa cho **endpoint an toàn đã được cấp phép**, không thay vì request có token/PII. `/dev/null` là đường output kiểu Unix; trên Windows điều chỉnh cho shell/environment (ví dụ `NUL` ở cmd) hoặc ghi vào tệp tạm được kiểm soát. `http_code=000` thường biểu thị curl không nhận được HTTP response; **không** phải status HTTP 000 từ origin.

Các trường thời gian là cumulative milestones theo semantics curl, không phải phép tách hoàn hảo từng tầng trong mọi trường hợp, nhất là khi kết nối được reuse, dùng HTTP proxy, DNS cached hoặc redirect. `time_appconnect` thường phản ánh thời điểm hoàn thành TLS handshake; với HTTP plain text có thể bằng 0. Dùng chúng như bằng chứng định hướng rồi kiểm tra transport logs và backend.

### 5.2. So sánh proxy và bypass

```bash
# Đi qua proxy HTTP được phép sử dụng:
curl --proxy 'http://proxy.corp.example:8080' \
  --connect-timeout 3 --max-time 10 \
  --output /dev/null --write-out '%{http_code}\n' \
  'https://api.partner.example/v1/health'

# Thử kết nối trực tiếp, chỉ trong môi trường được phép bypass:
curl --noproxy '*' \
  --connect-timeout 3 --max-time 10 \
  --output /dev/null --write-out '%{http_code}\n' \
  'https://api.partner.example/v1/health'
```

Khi direct bị firewall chặn còn proxy thành công, đó là thông tin về **đường egress**, không phải lý do để production tự bỏ proxy. Nếu cả hai thành công nhưng certificate chains khác, nghi ngờ TLS interception hoặc khác DNS/edge. Không nhúng `--proxy-user user:password` trực tiếp trong shell history/process args; dùng cơ chế credential management được tổ chức cho phép.

### 5.3. `-v` và `--trace` có thể chứa bí mật

```bash
# Chỉ dùng với endpoint/data thử nghiệm, đã được phê duyệt:
curl --verbose --request GET \
  'https://api.partner.example/v1/health'
```

Verbose/trace có thể bộc lộ headers, cookies, URL query, proxy credentials, payload và redirect destinations. Một số curl versions che bớt sensitive headers, **nhưng không được coi đó là bảo đảm redaction toàn diện**. Không tải trace raw lên tickets hoặc chat; chỉ chia sẻ bản đã lọc token, cookie, URL secrets và PII. `--trace-ascii`/`--trace` có rủi ro còn lớn hơn do ghi nội dung gửi/nhận.

### 5.4. Dùng `--resolve` để kiểm tra DNS, nhưng vẫn giữ hostname

```bash
curl --resolve 'api.partner.example:443:192.0.2.10' \
  --connect-timeout 3 --max-time 10 \
  'https://api.partner.example/v1/health'
```

Địa chỉ `192.0.2.10` thuộc dải ví dụ tài liệu, **không phải IP thực**; chỉ thay bằng IP được phê duyệt. Với **kết nối trực tiếp**, `--resolve` cung cấp địa chỉ cho tên host trong URL mà vẫn giữ Host/SNI và hostname verification dựa trên `api.partner.example`. Đây là cách cô lập giả thuyết DNS mà **không tắt TLS verification**.

Khi dùng HTTP proxy, proxy có thể là bên phân giải DNS origin; `--resolve` của client không nhất thiết quyết định IP origin được proxy dùng. Không suy kết quả của `--resolve` trong proxy mode giống direct mode. Với CDN/multi-region/load balancing, pin IP có thể bỏ qua chính sách routing và không đại diện production.

### 5.5. Kiểm tra HTTP version

```bash
curl --http1.1 --max-time 10 \
  'https://api.partner.example/v1/health'

# Chỉ khi curl build hỗ trợ HTTP/2:
curl --http2 --max-time 10 \
  'https://api.partner.example/v1/health'
```

`--http2` với HTTPS thường cho phép thương lượng HTTP/2 qua ALPN; không bảo đảm peer sẽ chấp nhận H2. Phải kiểm tra **protocol negotiated thực tế** và response, không kết luận theo flag. Nếu một đường H2 thất bại còn H1 thành công, xem proxy/ALPN/server support, stream resets và HTTP/2-specific policies.

## 6. Postman: cấu hình ẩn dễ tạo “thành công giả”

Postman có nhiều nơi điều chỉnh request:

- Environment/collection variables có thể thay URL, token, query hoặc headers.
- Authorization helper có thể chèn Bearer/Basic/OAuth headers.
- Cookie jar có thể gửi session cookie tích lũy từ lần thử trước.
- Pre-request scripts có thể thêm chữ ký, timestamp, body hoặc header.
- Auto redirect có thể đưa request qua nhiều URLs.
- Proxy settings, system proxy và runtime/agent có thể chọn egress khác shell/JVM.
- SSL certificate verification và client certificate settings có thể thay đường TLS.

### 6.1. Checklist kiểm tra một request Postman

1. Xác nhận đúng **environment đang active** và giá trị resolved của base URL/path/query.
2. Kiểm tra inherited authorization ở collection/folder/request, không chỉ tab Headers.
3. Kiểm tra cookies hiện có cho hostname và login flow trước đó.
4. Xem pre-request scripts và collection-level scripts có đổi payload/token không.
5. Xác minh auto redirect và số hops; so response cuối với **response đầu**.
6. Xem Postman Console để xác định request method/URL và các headers có thể hiển thị an toàn.
7. Kiểm tra network/runtime agent đang dùng và proxy của chính runtime đó.
8. Xác minh SSL certificate verification **đang bật** và custom CA/certificate đúng scope.
9. Ghi response status, headers `Content-Type`, `Location`, `WWW-Authenticate` và body đã redact.
10. Thử một request mới trong session không mang cookie, rồi đối chiếu có/không cookie.

**Không chia sẻ Postman Console export chứa secrets** trước khi rà soát/redact. Mục tiêu là lấy bằng chứng request semantics, không phải chép nguyên session authentication vào ticket.

### 6.2. Vì sao Postman `200` chưa chứng minh Java trust đúng?

Ví dụ Postman đã tắt certificate verification từ phiên thử một server self-signed. Nó có thể tiếp tục hiển thị response `200` dù Java từ chối certificate chain. **Cách sửa là khôi phục verification và trust đúng CA** cho đúng môi trường, không copy một trust-all SSLContext vào Java cho “cùng kết quả”.

Tương tự, Postman giữ cookie đã đăng nhập, còn service dùng client-credentials token. Một response thành công nhờ cookie **không chứng minh** service token có quyền; phải so identity/scopes theo contract.

## 7. TLS: certificate chain, truststore, SNI, mTLS và ALPN

Trong HTTPS, TLS handshake xảy ra trước khi ứng dụng trao đổi HTTP request/response thông thường. Một lỗi TLS có thể khiến Java không bao giờ gửi `GET /v1/orders/42` tới origin, mặc dù cùng hostname được mở thành công trên browser hoặc Postman.

### 7.1. Năm câu hỏi TLS cần trả lời

| Câu hỏi | Ý nghĩa | Bằng chứng cần |
| --- | --- | --- |
| Server nào thực sự trả certificate? | Origin hay TLS-inspecting proxy? | Certificate chain và kết nối/egress path |
| Certificate chain có được tin cậy? | Root/intermediate CA có ở truststore không? | PKIX trust path, issuer, trust anchor |
| Hostname có khớp SAN? | `api.partner.example` có nằm trong DNS SAN? | Requested hostname, SNI, SAN |
| Có mTLS không? | Origin có yêu cầu client certificate hợp lệ? | Client key material, TLS alerts, server logs |
| Protocol có tương thích? | TLS version, cipher, ALPN/H1/H2 | Negotiated TLS/HTTP version, protocol errors |

### 7.2. Truststore khác keystore

**Truststore** chứa trust anchors/certificates dùng để xác minh peer, ví dụ public roots hoặc corporate/private CA theo chính sách. **Keystore/key material** chứa client private key và certificate chain khi ứng dụng cần mutual TLS. Tên file đuôi `.p12` hay `.jks` không tự nói được vai trò; cần xem thành phần và cách nó được cấu hình trong `SSLContext`.

Ví dụ:

```text
Java client:
  TrustManager -> verify server certificate chain + hostname
  KeyManager   -> offer appropriate client cert/private key for mTLS

Server:
  TrustManager -> verify client certificate (if mutual TLS)
  KeyManager   -> serve server certificate/private key
```

Không “sửa” lỗi `PKIX` bằng cách nhập nguyên client private key vào truststore hoặc đặt `X509TrustManager` luôn return success. Thay vào đó xác minh certificate chain, trust anchors, validity, SAN và network path. Trong môi trường doanh nghiệp có TLS interception, thêm corporate CA vào **trust configuration được phê duyệt**, không copy bừa toàn bộ CA từ máy cá nhân.

### 7.3. SNI và hostname verification không phải một thứ

- **SNI (Server Name Indication):** client gửi tên host trong TLS handshake để server/load balancer chọn certificate/virtual host phù hợp.
- **Hostname verification:** client kiểm tra certificate được trình bày có hợp lệ cho hostname trong URL kết nối không.
- **HTTP Host/`:authority`:** tên authority ở tầng HTTP, có thể dùng routing sau TLS.

Cả ba thường dùng cùng hostname, nhưng là **những bước khác nhau**. Việc tự đặt header `Host: api.partner.example` không tự thay đổi SNI hoặc hostname verification khi client thực chất kết nối tới `https://192.0.2.10`. SNI sai có thể nhận “default certificate” của gateway và gây `No subject alternative DNS name`.

**Không tắt endpoint identification/hostname verification** để dùng IP thay hostname; dùng URL hostname đúng và DNS/route mapping trong môi trường test được phép.

### 7.4. Phân loại lỗi TLS

| Biểu hiện | Nguyên nhân thường gặp | Hướng kiểm tra |
| --- | --- | --- |
| `PKIX path building failed` | Thiếu issuer/root, chain không đầy đủ, TLS interception | Peer chain, JVM truststore, CA chính sách |
| `certificate expired/not yet valid` | Certificate validity hoặc clock sai | Cert notBefore/notAfter, system time/NTP |
| `No subject alternative DNS name matching` | URL hostname khác SAN | Host, SNI, SAN, redirect target |
| `Received fatal alert: bad_certificate` | Có thể mTLS/client certificate bị peer từ chối | Client keystore, issuer, EKU, server auth logs |
| `handshake_failure` | TLS versions/ciphers, cert/mTLS, policy | Handshake transcript và server logs |
| `protocol_version` | Client/server không tương thích TLS version | Negotiated/supported protocol versions |
| `ALPN negotiation failed`/H2 failure | HTTP version policy, proxy/LB | ALPN offer/selection, H1 comparison |
| Certificate đúng trên laptop, sai trong pod | Different CA store/proxy/DNS/edge | Runtime trust and egress |

TLS alerts không luôn có một nguyên nhân duy nhất; `handshake_failure` chỉ là tín hiệu ở tầng protocol. Kết hợp TLS debug logs đã được kiểm soát với chứng cứ từ phía proxy/server.

### 7.5. Diagnostic commands cho môi trường được phép

```bash
# Quan sát TLS chain với SNI đúng (không đòi token HTTP):
openssl s_client \
  -connect api.partner.example:443 \
  -servername api.partner.example \
  -showcerts -verify_return_error

# Xem metadata/trust entries trong truststore do tổ chức sở hữu:
keytool -list -keystore /secure/path/client-truststore.p12 \
  -storetype PKCS12
```

`openssl s_client` đang kết nối theo đường mạng nơi lệnh được chạy; nó **không mặc định đi qua HTTP proxy của curl**. Một số bản OpenSSL có option proxy, nhưng phải kiểm tra version và thực sự tái hiện proxy path. Lệnh `keytool` thường hỏi mật khẩu bằng prompt; tránh đưa password vào command line hoặc log. Không đưa toàn bộ truststore/keystore, private key hoặc raw handshake logs lên ticket.

Với Java 17, có thể bật JSSE diagnostics **tạm thời**:

```text
-Djavax.net.debug=ssl,handshake,trustmanager
```

Chỉ bật trong staging/canary có quyền kiểm soát, đặt thời hạn và giới hạn log volume; TLS debug có thể bộc lộ metadata, certificate chains, hostname, peer details và gây tốn CPU/đĩa. Tắt sau khi lấy bằng chứng. Không chạy debug toàn bộ traffic production trong nhiều giờ.

### 7.6. Những gì `curl -k` không chứng minh

`curl -k`/`--insecure` cho phép tiếp tục khi không xác minh certificate server đúng cách. Nếu kết nối chỉ thành công khi bật flag này, điều đó là **dấu hiệu kiểm tra TLS đang thất bại**, không phải giải pháp. Postman tắt SSL verification có vấn đề tương tự. Hành động đúng: kiểm tra hostname, CA chain, corporate proxy, client cert và truststore theo hướng dẫn bảo mật.

Không đề xuất trust-all SSLContext hoặc tắt hostname verification trong ứng dụng thật. Việc đó có thể cho phép man-in-the-middle lấy token, cookie hoặc payload nhạy cảm.

## 8. JDK HttpClient: proxy, TLS và redirects phải cấu hình ở đúng client

JDK `java.net.http.HttpClient` có builder riêng, không phải Spring Boot-configured `RestClient.Builder`. Không giả định biến `HTTPS_PROXY` của shell đã được JDK đọc với cùng cú pháp và bypass rules như curl. Muốn chọn explicit HTTP proxy có thể dùng `ProxySelector`:

### 8.1. Java 17: cấu hình proxy theo client instance

```java
import java.net.InetSocketAddress;
import java.net.ProxySelector;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class PartnerJdkClient {
    private final HttpClient http;

    public PartnerJdkClient(String proxyHost, int proxyPort) {
        if (proxyHost == null || proxyHost.isBlank()
                || proxyPort < 1 || proxyPort > 65535) {
            throw new IllegalArgumentException("Invalid proxy");
        }
        this.http = HttpClient.newBuilder()
            .proxy(ProxySelector.of(
                new InetSocketAddress(proxyHost, proxyPort)))
            .connectTimeout(Duration.ofSeconds(2))
            .followRedirects(HttpClient.Redirect.NEVER)
            .version(HttpClient.Version.HTTP_1_1)
            .build();
    }

    public HttpResponse<String> get(URI validatedUri)
            throws Exception {
        // validatedUri phải đến từ allowlisted HTTPS origin.
        HttpRequest request = HttpRequest.newBuilder(validatedUri)
            .timeout(Duration.ofSeconds(5))
            .header("Accept", "application/json")
            .GET()
            .build();
        return http.send(request,
            HttpResponse.BodyHandlers.ofString());
    }
}
```

`ProxySelector.of(...)` điều hướng requests theo proxy được cấu hình, không tự áp dụng quy tắc `NO_PROXY` của curl. Nếu cần bypass cho hosts nhất định, dùng `ProxySelector` policy có kiểm soát và kiểm thử với URI thật; không áp dụng “host string contains trusted” để bypass. `HttpClient.Version.HTTP_1_1` là cách **cô lập biến protocol khi chẩn đoán**, không phải luôn tối ưu production.

`connectTimeout` giới hạn connect khi kết nối mới cần thiết; `HttpRequest.timeout` áp dụng theo semantics của JDK cho một HTTP request. Tổng logical operation gồm queue/retry/backoff có thể dài hơn. `Redirect.NEVER` tránh tự chuyển request sang origin khác khi chưa kiểm tra auth scope; nếu ứng dụng cần redirect, triển khai và test rõ policy.

### 8.2. Nếu không cần proxy

Đừng “fix” bằng cách bỏ proxy mà không xác minh egress policy. Với kết nối trực tiếp được phép, cấu hình một `ProxySelector` trả `Proxy.NO_PROXY` cho các hosts đã duyệt; tránh thay JVM-wide proxy properties từ một test vì có thể ảnh hưởng các clients khác.

```java
import java.io.IOException;
import java.net.Proxy;
import java.net.ProxySelector;
import java.net.SocketAddress;
import java.net.URI;
import java.util.List;

ProxySelector directOnly = new ProxySelector() {
    @Override
    public List<Proxy> select(URI uri) {
        return List.of(Proxy.NO_PROXY);
    }

    @Override
    public void connectFailed(
            URI uri, SocketAddress address, IOException error) {
        // Report redacted proxy failure if appropriate.
    }
};

HttpClient direct = HttpClient.newBuilder()
    .proxy(directOnly)
    .followRedirects(HttpClient.Redirect.NEVER)
    .build();
```

Đoạn này là **minh họa policy direct-only cho test hoặc môi trường đã cho phép**, không phải lời khuyên bỏ corporate proxy. Đừng để external client lấy `URI` từ user rồi gọi thẳng private/internal addresses; kiểm soát SSRF, redirects và DNS rebinding ở kiến trúc egress.

### 8.3. Xác minh phiên bản TLS từ HttpResponse

```java
HttpResponse<String> response = http.send(
    request, HttpResponse.BodyHandlers.ofString());

System.out.println("HTTP version = " + response.version());
response.sslSession().ifPresent(session -> {
    System.out.println(
        "TLS protocol = " + session.getProtocol());
    System.out.println(
        "TLS cipher = " + session.getCipherSuite());
});
```

Ví dụ chỉ in **metadata protocol** trong môi trường debug được kiểm soát. `sslSession()` là `Optional` và có thể rỗng cho HTTP không TLS. Không in token/headers/full body; tránh thêm các log này vào mọi request production. Khi HTTPS kết thúc ở một proxy TLS-intercepting, phiên TLS nhìn thấy từ client là tới bên interceptor, không nhất thiết end-to-end tới origin.

## 9. Spring RestClient: giữ cấu hình Boot nhưng xác định đúng transport

Trong Spring Boot 3.2+/Spring Framework 6.1+, nên inject `RestClient.Builder` do Boot cấu hình. Builder có thể nhận customizers, message converters và `ObservationRegistry`. Tuy nhiên **request factory thực sự** có thể khác giữa environments tùy dependencies và auto-configuration. Hai services cùng viết `RestClient` nhưng dùng Apache HC5, JDK HttpClient hoặc factory khác có thể khác proxy/TLS/redirect/pool behavior.

### 9.1. RestClient dùng JDK request factory có explicit proxy

```java
import java.net.InetSocketAddress;
import java.net.ProxySelector;
import java.net.http.HttpClient;
import java.time.Duration;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Configuration(proxyBeanMethods = false)
class PartnerRestClientConfig {

    @Bean("partnerOrdersRestClient")
    RestClient partnerOrdersRestClient(
            RestClient.Builder bootBuilder,
            @Value("${partners.orders.base-url}") String baseUrl,
            @Value("${partners.orders.proxy-host:}") String proxyHost,
            @Value("${partners.orders.proxy-port:0}") int proxyPort) {

        HttpClient.Builder jdk = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .followRedirects(HttpClient.Redirect.NEVER);

        if (!proxyHost.isBlank()) {
            if (proxyPort < 1 || proxyPort > 65535) {
                throw new IllegalArgumentException(
                    "Invalid proxy port");
            }
            jdk.proxy(ProxySelector.of(
                new InetSocketAddress(proxyHost, proxyPort)));
        }

        return bootBuilder
            .baseUrl(baseUrl)
            .requestFactory(
                new JdkClientHttpRequestFactory(jdk.build()))
            .defaultHeader(
                HttpHeaders.ACCEPT, MediaType.APPLICATION_JSON_VALUE)
            .build();
    }
}
```

Mục đích là làm **proxy và transport được nhìn thấy rõ trong cấu hình**, không phải khuyên mọi hệ thống thay factory mặc định. Khi tự `requestFactory(...)`, bạn có thể bỏ qua pool/SSL bundle/timeouts hoặc customizers của Boot đang được gắn vào factory khác. Cần so sánh dependency/Boot version và kiểm thử đúng bean trong context.

Trường hợp `proxyHost` rỗng, code không tự dựng bypass policy; JDK HttpClient có thể sử dụng default `ProxySelector` của runtime. Nếu yêu cầu production là “không qua proxy”, phải diễn đạt **policy direct** tường minh và kiểm thử theo environment; đừng suy ra từ chuỗi config rỗng. Ngược lại, trong các hệ có service mesh, HTTP request có thể đi qua sidecar ngay cả khi Java không cấu hình explicit proxy.

### 9.2. Đoạn service giữ URI template và HTTP status

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.http.HttpStatusCode;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestClient;

@Service
public class PartnerOrdersGateway {
    private final RestClient partner;

    public PartnerOrdersGateway(
            @Qualifier("partnerOrdersRestClient") RestClient client) {
        this.partner = client;
    }

    public String fetchOrder(String orderId) {
        return partner.get()
            .uri("/v1/orders/{id}", orderId)
            .retrieve()
            .onStatus(
                status -> status.value() == 429,
                (request, response) -> {
                    throw new PartnerRateLimitedException();
                })
            .body(String.class);
    }
}

class PartnerRateLimitedException extends RuntimeException {}
```

`onStatus` ở ví dụ tách `429` thành domain exception, nhưng không tự retry. Trên Spring `RestClient.retrieve()`, default status handling cho 4xx/5xx có thể ném `RestClientResponseException`; adapter của bạn có thể ánh xạ lỗi cụ thể trước khi gửi upstream result về service. Không coi `404` hoặc `429` là “không kết nối được HTTP” chỉ vì application nhận exception.

### 9.3. Vì sao `RestClient.create()` đôi khi cho kết quả khác?

`RestClient.create()` và `RestClient.builder()` trực tiếp của Framework **không mặc nhiên nhận** toàn bộ customizers/`ObservationRegistry`/SSL settings của Boot-managed builder. Chúng có thể dùng request factory và codecs khác ứng dụng production. Nếu triage bằng một Java snippet tạo `RestClient.create()` rồi thấy thành công, vẫn cần test **đúng bean do production inject**.

### 9.4. Phân biệt ba cách cấu hình proxy trong Java

| Đường cấu hình | Phạm vi | Lưu ý |
| --- | --- | --- |
| `ProxySelector` trên `HttpClient.Builder` | Một JDK HttpClient instance | Kiểm soát rõ routing trong client |
| JVM system properties như `https.proxyHost` | JVM/network stack và clients có hỗ trợ | Không phải mọi thư viện đều đọc giống nhau; global process scope |
| Spring/Apache/Netty request factory/connector | Client cụ thể/transport | Có API proxy, TLS, pool riêng theo version |

Không dùng `System.setProperty("https.proxyHost", "...")` giữa hai JUnit tests chạy song song; property là process-wide và có thể làm test khác đổi đường egress. Ưu tiên per-client configuration có thể inject.

## 10. Spring WebClient/Reactor Netty: proxy nằm ở connector, không ở URL

`WebClient` là HTTP abstraction reactive; trong nhiều ứng dụng Spring Boot nó dùng Reactor Netty. Cấu hình proxy cho một JDK HttpClient **không làm WebClient qua proxy đó**.

### 10.1. Boot-managed WebClient.Builder với Reactor Netty connector

```java
import java.time.Duration;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import reactor.netty.transport.ProxyProvider;

@Configuration(proxyBeanMethods = false)
class PartnerWebClientConfig {

    @Bean("partnerOrdersWebClient")
    WebClient partnerOrdersWebClient(
            WebClient.Builder bootBuilder,
            @Value("${partners.orders.base-url}") String baseUrl,
            @Value("${partners.orders.proxy-host:}") String proxyHost,
            @Value("${partners.orders.proxy-port:0}") int proxyPort) {

        HttpClient transport = HttpClient.create()
            .responseTimeout(Duration.ofSeconds(5));

        if (!proxyHost.isBlank()) {
            if (proxyPort < 1 || proxyPort > 65535) {
                throw new IllegalArgumentException(
                    "Invalid proxy port");
            }
            transport = transport.proxy(proxy ->
                proxy.type(ProxyProvider.Proxy.HTTP)
                    .host(proxyHost)
                    .port(proxyPort));
        }

        return bootBuilder
            .baseUrl(baseUrl)
            .clientConnector(
                new ReactorClientHttpConnector(transport))
            .build();
    }
}
```

`ProxyProvider.Proxy.HTTP` ở đây là **forward proxy type**, không có nghĩa upstream chỉ dùng HTTP không TLS. Với `https://api.partner.example`, Reactor Netty có thể tunnel HTTPS qua HTTP proxy theo connector semantics. Kiểm tra `CONNECT`, CA trust, auth và redirects trong integration test thực. Code không cấu hình credentials cho proxy; nếu proxy yêu cầu 407, phải dùng provider/secret mechanism được phép, không hardcode secret.

Tương tự phần `RestClient`, thay `clientConnector` có thể làm thay đổi SSL bundles, connection pool hoặc transport metrics mà Boot vốn cấu hình. Nếu production có custom connection provider, proxy bypass hoặc mTLS, cần bổ sung **trên đúng transport**. Đừng bật `InsecureTrustManagerFactory` hoặc tắt hostname verification.

### 10.2. Reactive lifecycle và lỗi connection

```java
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

Mono<String> result = partnerWebClient.get()
    .uri("/v1/orders/{id}", "42")
    .retrieve()
    .bodyToMono(String.class);
```

Đoạn này chỉ tạo `Mono`; HTTP thường được gửi khi subscription xảy ra. Nếu debugging bằng cách gọi method mà không subscribe, sẽ không có request để tìm trong proxy logs. Với reactive errors, phân biệt:

- `WebClientRequestException`: transport/connection/protocol problem, thường không có origin HTTP response.
- `WebClientResponseException`: HTTP error response/status theo `retrieve()` default handling.
- Decode errors khi body không khớp JSON/codec dù HTTP status có thể `200`.

`.timeout(Duration)` trên Reactor publisher có semantics khác network `responseTimeout` và **khác hoàn toàn** proxy connect timeout. Nếu một request chờ connection pool lâu trước khi gửi bytes, cần outer operation deadline.

### 10.3. Không quy mọi lỗi `WebClient` cho TLS

Một common failure mode: servlet service gọi `webClient.get()...block()` đồng thời hàng trăm requests, pool queue dài. Curl đơn lẻ vẫn nhanh nhưng app timeout. Khi đó nguyên nhân có thể là **concurrency/pool saturation** thay vì TLS. Quan sát active/pending pool, request count, operation latency, retries và upstream 429/503.

## 11. Headers: các mặc định ít thấy làm thay đổi phản hồi

### 11.1. Bảng so sánh có ích nhất

| Header/thuộc tính | curl | Postman | Java/Spring | Khác biệt có thể gây |
| --- | --- | --- | --- | --- |
| `User-Agent` | curl/version tùy build | PostmanRuntime/version theo runtime | Java/Apache/Netty có thể khác hoặc không đặt | WAF, bot rules, routing |
| `Accept` | Có thể mặc định `*/*` | Theo cấu hình request | Codec/interceptor của app | `406`, representation khác |
| `Content-Type` | `--data` có default; `--json` thiết lập JSON | Raw JSON thường chọn JSON content-type | Cần đặt `contentType`/media type cho body | `415`, parse khác |
| `Authorization` | `-H`/auth flags | Inherited auth, scripts, OAuth helper | Token provider, interceptor/filter | `401/403`, scope khác |
| `Cookie` | Chỉ khi cookie options/headers được dùng | Cookie jar tự duy trì | Cookie store/filter nếu cấu hình | Session người dùng khác |
| `Accept-Encoding` | Có thể gửi khi `--compressed` | Runtime có compression negotiation | HTTP client/transport tùy cấu hình | Gzip/br response, decode khác |
| `Host`/`:authority` | Suy từ URL hoặc override | Suy từ URL/hidden headers | HTTP transport suy từ URI | Virtual-host routing, SNI mismatch |
| `Content-Length` / `Transfer-Encoding` | Theo body mode/transport | Theo runtime | Publisher/streaming | Chunked không được upstream hỗ trợ |
| `Expect: 100-continue` | Có thể bật/được thêm theo trường hợp | Tùy runtime | JDK có `expectContinue` | Proxy/server 417 hoặc chờ |
| `Accept-Language` | Theo flags | Có thể thừa hưởng collection | Service thường không đặt | Locale/representation khác |
| `X-Correlation-ID` | Nếu thêm | Scripts/environment | Interceptor/filter | Routing/log correlation |
| `Idempotency-Key` | Nếu thêm | Script/random value | Per-logical-operation policy | Duplicate mutation khi retry |

Các defaults có thể thay đổi theo phiên bản, HTTP version và API call. **Đừng viết test dựa vào phỏng đoán.** Ghi nhận `RecordedRequest` ở server stub hoặc dùng server-side request metadata được kiểm soát.

### 11.2. `Host`, URI và SNI

Với HTTP/1.1, `Host` header đại diện target authority; với HTTP/2, `:authority` pseudo-header đảm nhận vai trò tương ứng. Không tự gắn `Host`/`:authority` vào Spring client tùy tiện để “bắt chước curl” nếu URL/TLS host khác: server routing có thể thay đổi nhưng hostname verification vẫn dựa trên TLS host/URL.

**Ví dụ nguy hiểm:**

```text
URL actual:   https://192.0.2.10/v1/orders
Host header:  api.partner.example
TLS cert SAN: api.partner.example
```

URL dùng IP có thể làm hostname verification thất bại ngay cả khi Host header đúng. Cách an toàn là dùng URL hostname chuẩn và giải quyết DNS/proxy/routing ở tầng phù hợp.

### 11.3. Header names không phân biệt hoa thường

`Authorization` và `authorization` là cùng tên header theo HTTP semantics. Proxy hoặc gateway có thể normalize cases và HTTP/2 yêu cầu lowercase names trong wire format. Không sửa lỗi dựa riêng vào case khác nhau trong log. **Header values** và repeated header semantics mới thường quan trọng hơn.

Đặc biệt `Set-Cookie` có thể xuất hiện nhiều lần; không ghép bằng dấu phẩy thành một header duy nhất. `Vary`, `Cache-Control` và `ETag` ảnh hưởng cache; nếu Postman dùng cookie/session cache mà Java không dùng, body khác có thể là đúng theo negotiation/security context.

## 12. Body, query và Content-Type: lỗi HTTP giả dạng lỗi dữ liệu

Hai clients đều gửi `POST /v1/orders`, nhưng:

```bash
# curl --data-raw mặc định có thể set x-www-form-urlencoded
# dù nội dung trông giống JSON:
curl --data-raw '{"amount":125.50}' \
  'https://api.partner.example/v1/orders'

# Chỉ trên curl đủ mới hỗ trợ --json (curl 7.82.0+):
curl --json '{"amount":125.50}' \
  'https://api.partner.example/v1/orders'
```

Ở ví dụ đầu, nếu không chỉ định `Content-Type`, curl `--data`/`--data-raw` thường sử dụng `application/x-www-form-urlencoded`; partner JSON endpoint có thể trả `415 Unsupported Media Type` hoặc parse sai. Với `--json`, curl đặt header `Content-Type: application/json` và `Accept: application/json` theo semantics option. Kiểm tra `curl --version` trước khi copy lệnh.

### 12.1. Spring RestClient gửi JSON có media type

```java
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

record CreateOrderRequest(
    java.math.BigDecimal amount, String currency) {}

RestClient client = bootRestClientBuilder
    .baseUrl("https://api.partner.example")
    .build();

String response = client.post()
    .uri("/v1/orders")
    .contentType(MediaType.APPLICATION_JSON)
    .accept(MediaType.APPLICATION_JSON)
    .body(new CreateOrderRequest(
        new java.math.BigDecimal("125.50"), "VND"))
    .retrieve()
    .body(String.class);
```

Đoạn này là **mảnh ví dụ**, giả định `bootRestClientBuilder` đã được inject đúng trong Spring Boot context và credentials được gắn qua provider riêng. Không hardcode Bearer token. Jackson có thể serialize field names/BigDecimal theo cấu hình converters, không giống việc gửi `String` raw. Trong test hãy so sánh **JSON structure** thay vì raw string property order.

### 12.2. Form-encoded, raw JSON và multipart là ba contract khác

| Body mode | Media type thường gặp | Nội dung được gửi |
| --- | --- | --- |
| Form URL-encoded | `application/x-www-form-urlencoded` | `a=1&b=2` với encoding form |
| Raw JSON | `application/json` | JSON object/array/string |
| Multipart | `multipart/form-data; boundary=...` | Nhiều parts với metadata/boundaries |
| Binary | `application/octet-stream` hoặc loại cụ thể | Bytes raw |
| Streaming JSON/NDJSON | `application/x-ndjson` hay contract cụ thể | Một hoặc nhiều records theo stream |

Nếu Postman chọn `form-data` nhưng Java gửi JSON, `415`/`400` là khác biệt contract, không phải thiếu proxy. Tương tự, dấu `+` trong query/form có semantics encoding khác nhau; `%2F` là slash được percent-encode trong một segment, không tự tương đương slash phân tách path segments.

### 12.3. UTF-8, Content-Length, streaming và chunked

Một số gateway cũ không hỗ trợ request body streaming/chunked như một server hiện đại. Curl có thể gửi body cố định với `Content-Length`, còn Java publisher streaming có thể gửi `Transfer-Encoding: chunked` dưới HTTP/1.1. HTTP/2 không dùng chunked transfer coding theo cách HTTP/1.1. Khi request chỉ lỗi trên Java với body lớn, kiểm tra:

- Length biết trước hay unknown.
- Body publisher có thể phát lại (replayable) khi retry/redirect không.
- Charset và Unicode normalization.
- Compression, buffering limits, backpressure và proxy caps.
- `Expect: 100-continue`/`417 Expectation Failed`.
- Remote 413 Payload Too Large, 415 Unsupported Media Type.

Không sửa bằng cách tự gắn `Content-Length` sai thực tế hoặc disable toàn bộ TLS/proxy. Chọn body publisher/connector phù hợp contract và test với local HTTP stub có ghi actual wire request.

## 13. Redirect và xác thực: response cuối có thể che bước đi sai

Giả sử `https://api.partner.example/v1/orders/42` trả:

```http
HTTP/1.1 302 Found
Location: https://login.partner.example/session
```

Postman có thể tự follow redirect tới trang login rồi hiển thị `200` và body HTML. Java `HttpClient.Redirect.NEVER` có thể trả nguyên status `302`. Curl không tự follow redirect nếu không dùng `--location` hoặc cơ chế khác. Ba kết quả khác nhau nhưng **origin ban đầu đã làm cùng một việc**.

### 13.1. Các status redirect quan trọng

| Status | Ý nghĩa ngắn | Cẩn trọng khi có body |
| --- | --- | --- |
| 301 Moved Permanently | URI đã chuyển lâu dài | Một số clients đổi POST sang GET theo historical behavior |
| 302 Found | URI hiện chuyển tạm | Một số clients đổi POST sang GET |
| 303 See Other | Theo Location bằng GET ở trường hợp thông thường | Không tự gửi lại body POST như cũ |
| 307 Temporary Redirect | Giữ method và body semantics | Body phải replayable; credential scope |
| 308 Permanent Redirect | Giữ method và body semantics | Body phải replayable; credential scope |

Redirect handling còn phụ thuộc library, version, same-origin/cross-origin, HTTP→HTTPS downgrade và security policies. Không coi `302` với `POST` tương đương `307`. Một body stream một lần có thể **không thể replay** nếu client cố follow 307/308.

### 13.2. Hai trust boundaries phải kiểm tra

- **Proxy authentication:** `Proxy-Authorization` chỉ gửi tới forward proxy được xác thực.
- **Origin authentication:** `Authorization`/`Cookie` chỉ gửi tới origin/scope được phép.

Đừng gắn một Bearer token vào default headers trên client dùng để theo mọi `Location` không kiểm soát. Nếu phải follow redirects, kiểm tra scheme, hostname, port, allowlist, path, credential forwarding và method/body replayability **trước mỗi hop**.

### 13.3. Test redirect bằng hai local servers

```text
Server A (approved origin):
  GET /v1/orders/42 -> 302 Location: http://127.0.0.1:<port-B>/capture

Server B (unapproved origin):
  Record request count and headers.

Expected for a credential-bearing client with Redirect.NEVER:
  A receives exactly one request.
  B receives zero requests.
  Caller sees 302 or a controlled redirect policy error.
```

Một exception được ném **sau** khi token đã gửi sang server B không phải security success. Test cần assert chính B không nhận token/request. Không dùng external hosts thực để thử lộ token; dùng hai local servers/ports và synthetic credentials.

### 13.4. Token, cookie, identity và scopes khác nhau

Một response 401/403 có thể do:

- Postman dùng OAuth token của user có quyền; Java dùng client-credentials token ít scope.
- Token khác `audience` hoặc `issuer`, expired, clock skew.
- Cookie của Postman đại diện một browser session đã đăng nhập.
- Partner có tenant/role mapping khác giữa tokens.
- WAF áp chính sách theo source IP, TLS client certificate, header hoặc User-Agent.
- Auth header mất trên redirect, bị override bởi interceptor hoặc chưa refresh.

Không so response body bằng cách dùng chung credential từ Postman cá nhân đưa vào production service. Hãy dùng test principals/credentials do tổ chức cấp, kiểm tra scopes/claims **không xuất secret ra log**, và phân biệt `401` với `403` theo API contract.

## 14. HTTP version, compression, connection reuse và proxy intermediaries

Cùng một URL có thể dùng HTTP/1.1 hoặc HTTP/2:

| Chủ đề | Khác biệt có thể thấy |
| --- | --- |
| HTTP/1.1 | Header text, `Host`, có thể `Transfer-Encoding: chunked` |
| HTTP/2 | Binary framing, pseudo headers `:authority`/`:method`, multiplex streams |
| ALPN | Negotiates protocol trong TLS handshake |
| Proxy tunnel | Có thể terminate/chuyển đổi protocol hoặc chặn H2 |
| Compression | gzip/br/deflate tùy `Accept-Encoding` và client support |
| Connection reuse | DNS/handshake không lặp cho mỗi request, pool có thể stale |
| Idle eviction | Proxy/LB đóng idle connection khác client biết |
| HTTP/2 stream reset | Lỗi một stream không nhất thiết đóng connection |

Nếu curl `--http1.1` thành công còn Java HTTP/2 có `GOAWAY` hoặc stream reset, thử Java `HttpClient.Version.HTTP_1_1` **để cô lập giả thuyết**, rồi kiểm tra upstream/proxy H2 support. Không kết luận HTTP/2 luôn lỗi hoặc tắt H2 vĩnh viễn chỉ vì một lần thử.

### 14.1. Compression và body sai tưởng như JSON lỗi

`Accept-Encoding: gzip` có thể khiến server trả `Content-Encoding: gzip`. Các transports có khả năng tự giải nén và giới hạn body khác nhau. Khi API trả binary bytes chưa decompress nhưng ứng dụng dùng `BodyHandlers.ofString()`, body có thể trông như ký tự lỗi. Test:

1. Request `Accept-Encoding` thực gửi là gì?
2. Response `Content-Encoding` và `Content-Type` là gì?
3. Transport/decode layer nào chịu trách nhiệm decompress?
4. Có double-decompression hoặc mismatch `Content-Length` không?
5. Body-size/decompression-bomb limits có được đặt không?

Không log full compressed body vào telemetry; giới hạn payload sizes và kiểm tra với synthetic fixture.

### 14.2. Một curl chạy đơn lẻ không đại diện pool của service

Curl một lần thường có rất ít concurrency, còn JVM production có thể có hundreds of in-flight requests, connection pooling và retries. Những lỗi chỉ xảy ra khi load:

- Pool pending acquisition vượt giới hạn.
- Proxy connection limit bị chạm.
- Remote gửi `429` do chung egress identity.
- Stale keep-alive connections bị peer reset.
- Token provider race, cache lock hoặc refresh storm.
- Reactor event-loop bị block; servlet worker thread exhaustion.

Cần xem p95/p99, pool pending, active connections, per-origin rate limit, error taxonomy và operation deadline. “Curl chạy được” chỉ chứng minh **một đường đi tại một thời điểm** hoạt động.

## 15. Những sai lệch request rất nhỏ nhưng đủ gây lỗi

### 15.1. Percent encoding và path segments

`/orders/A%2FB` biểu diễn một ID có slash encoded trong một segment, còn `/orders/A/B` có thêm path segment. Một số gateways decode trước routing, một số từ chối encoded slash hoặc double decoding. Nếu Java nối `"/orders/" + id` với `id="A/B"`, route có thể thay đổi so với Postman dùng encoded path.

Dùng URI template/builder theo semantics của library và kiểm tra **actual request-target** ở server:

```java
String orderId = "A/B";
String result = restClient.get()
    .uri("/v1/orders/{id}", orderId)
    .retrieve()
    .body(String.class);
```

Không assume mọi URI builder encode giá trị path template theo cùng một chiến lược, đặc biệt với `/`, `+`, `%` và Unicode. Trong Spring, URI construction mode và việc truyền pre-encoded `URI` có thể ảnh hưởng; test actual path bytes và upstream contract mới là tiêu chuẩn.

### 15.2. Query parameters thiếu, rỗng và lặp

`?filter=` khác không có `filter`; `?tag=a&tag=b` khác `?tag=a,b` trừ khi server contract nói tương đương. Một client có thể bỏ null query values, client khác truyền `"null"` như chuỗi. Nếu partner ký HMAC trên canonical query, **thứ tự và encoding** có thể quan trọng dù HTTP routing thông thường coi query multimap là tập.

Khi kiểm tra chữ ký:

- Canonical path/query/headers phải dựa đúng thuật toán contract.
- So byte sequence/hash của **synthetic** payload trong môi trường test, không đưa production API key vào ticket.
- Tách timestamp skew và nonce replay khỏi TLS/proxy failures.
- Không tự sắp xếp query/headers nếu HMAC contract không yêu cầu.

### 15.3. Header trùng lặp hoặc bị gateway sửa

Một interceptor có thể thêm `Authorization` trong khi application đã đặt header; proxy/gateway có thể normalize hoặc từ chối duplicate values. Header `Content-Type` có thể mang charset khác, và một `X-Tenant-ID` bị sai dễ tạo 403 hơn là lỗi JSON.

Ghi số lượng/giá trị **không nhạy cảm** của headers liên quan. Với Authorization/Cookie, chỉ ghi loại và hiện diện/không hiện diện; xác thực scope qua test fixtures và server-side metadata được phân quyền.

## 16. Khi có lỗi, phân biệt response do proxy, origin hay ứng dụng tạo

Một status 503 có thể đến từ:

- Reverse proxy/load balancer không kết nối được upstream.
- Forward proxy khi egress route thất bại.
- API gateway hoặc service mesh sidecar.
- Chính origin service quá tải.
- Ứng dụng nhận `RejectedExecutionException` rồi tự map thành HTTP 503 ở inbound.

Không gán mọi 503 là “partner down” dựa vào status duy nhất. Phân tích response headers/trace metadata, upstream logs và request correlation theo sự cho phép; các headers kiểu `Via`, `Server`, `X-...` có thể hữu ích nhưng **có thể bị thiếu, bị sửa hoặc giả mạo**, không là bằng chứng duy nhất.

### 16.1. Bảng quy chiếu lỗi theo tầng

| Tầng | Ví dụ | Có origin HTTP status? | Hướng khắc phục |
| --- | --- | --- | --- |
| DNS | NXDOMAIN/SERVFAIL | Không | Resolver, namespace, split DNS |
| Network/TCP | Connect refused/timeout | Không | Route, firewall, port, proxy |
| Forward proxy | 407 | Chưa chắc | Proxy credentials/settings |
| TLS | PKIX/hostname/handshake | Không | CA/trust/SNI/mTLS/version |
| Origin/gateway HTTP | 401/403/404/415/429/503 | Có response từ tầng HTTP nào đó | Auth/URI/body/quota/upstream policy |
| Content decoding | HTTP 200 + invalid JSON | Có thể 200 | Codec, Content-Type, charset |
| Domain mapping | DTO hợp lệ nhưng state lạ | Có thể 200 | Contract/validation |
| Local overload | Bulkhead reject trước request | Không | Concurrency/queue/deadline |
| Client retry/redirect | Nhiều attempts/hops | Tùy hop | Policy/idempotency/security |

### 16.2. Khi nào retry sẽ làm tình hình tệ hơn?

Không retry tự động:

- Certificate/hostname verification failure.
- Proxy authentication 407 với credentials chưa được sửa.
- Origin `401/403` do policy hoặc scope sai.
- Request `400/415` do body/media type sai.
- Redirect loop hoặc URL không trong allowlist.

`429`/`503` có thể retry có điều kiện cho safe/idempotent requests, tôn trọng `Retry-After`, remaining deadline, backoff+jitter và retry budget. POST có outcome uncertain không được retry bừa; dùng idempotency key ổn định/reconciliation theo contract. Lỗi trên được **phân loại** trước, không gom thành `IOException -> retry 3 lần`.

## 17. Quy trình đối chứng A/B: thay từng biến, giữ cùng đường mạng

Mục tiêu của đối chứng không phải khiến cả ba tools trả `200` bằng mọi giá, mà là xác định **biến nào làm kết quả khác**. Một chuỗi thử nghiệm hợp lý:

| Vòng | Giữ nguyên | Chỉ thay | Bằng chứng |
| --- | --- | --- | --- |
| A | URI/method/headers, cùng host | Curl laptop → curl trong runtime app | Network namespace/egress |
| B | Cùng runtime và URL | Direct → explicit proxy | Proxy routing, 407, DNS |
| C | Cùng proxy/host | TLS trust settings đúng phiên bản | Certificate chain/CA |
| D | Cùng TLS và route | HTTP/1.1 → HTTP/2 | ALPN/protocol issue |
| E | Cùng URL/protocol | Synthetic auth identity A → B | Auth/scopes/cookie |
| F | Cùng identity | Accept/Content-Type/body | Negotiation/serialization |
| G | Cùng request | Redirect disabled → policy-approved redirects | Hops/credential forwarding |
| H | Cùng client config | Concurrency 1 → realistic workload | Pool/quota/retry races |

Mỗi vòng cần một kết quả có timestamp, environment và error category. Không đồng thời đổi proxy, truststore, token, hostname và HTTP version rồi tuyên bố “đã sửa TLS”.

### 17.1. Phiếu so sánh có thể đưa vào incident ticket

```text
Incident: outbound-orders-api-incident
Start/observation time: [UTC timestamp]
Application: [service + version + runtime]
Target route: GET /v1/orders/{id}
Data: synthetic or approved redacted order fixture

Client A: curl  / location: [same pod? laptop?]
Client B: Postman / runtime: [desktop agent?]
Client C: Java   / client library + request factory: [name/version]

Scheme/host/port: [normalized]
DNS answers / egress IP: [approved metadata]
Proxy mode: [direct / HTTP CONNECT / TLS-inspecting]
Proxy auth status: [not required / 407 / successful]
TLS: [issuer fingerprint, SAN matching, TLS version, ALPN]
Mutual TLS: [client certificate configured? yes/no]
Redirect hops: [count + sanitized destinations]
Request: [method, route template, query keys, header presence]
Response: [status source, content type, length, error category]
Client timing: [connect, TLS, total; with definition]
Next single-variable test: [specific hypothesis]
```

Không điền raw Bearer tokens, cookies, keystore passwords, signed URLs, private key hoặc PII vào ticket. Fingerprint của certificate chỉ hữu ích nếu biết **bên nào trình bày cert** và chain nào được kiểm tra; không coi fingerprint một mình là chứng minh hợp lệ.

### 17.2. Chuẩn hóa request trước khi so sánh

Đối với mỗi client:

1. Chỉ định rõ method (không phụ thuộc `--data` làm đổi POST).
2. Dùng cùng scheme/hostname/path, query encoding và API version.
3. Đặt `Accept`/`Content-Type` tường minh theo contract.
4. Dùng **credential thử nghiệm tương đương quyền**, không lấy token cá nhân đưa cho service.
5. Chọn cùng policy redirect (thường disable trong triage đầu).
6. Chọn HTTP/1.1 trước để cô lập, sau đó thử H2 có kiểm soát nếu liên quan.
7. Xác nhận TLS verification bật, cùng CA policy được phê duyệt.
8. Ghi rõ proxy mode và runtime location.
9. Dùng fresh session/isolated cookie jar nếu cần.
10. Đo cả response và số actual HTTP hops/attempts.

Nếu API có signature phụ thuộc timestamp/nonce, phải tạo chữ ký hợp lệ riêng cho từng request theo canonicalization contract. Không copy nguyên chữ ký đã hết hạn từ Postman sang Java rồi kết luận Java signing library sai.

### 17.3. Đừng ép kết quả phải giống nhau khi identity khác nhau

Một API có thể hợp pháp trả `200` cho admin token và `403` cho read-only service principal. Chẩn đoán cần hỏi **hợp đồng của mỗi identity là gì**, không coi việc làm service nhận cùng quyền admin như mục tiêu. Với auth issues, liên hệ owner để cấp đúng scopes/roles hoặc cập nhật API contract, không nới quyền production tùy tiện.

## 18. JUnit + MockWebServer: kiểm tra request trên wire bằng dữ liệu giả

`MockRestServiceServer` của Spring Test có thể chặn HTTP exchange ở request factory mà không mở socket; phù hợp test URI/header/status mapping của Spring. Để kiểm tra **HTTP thực** và ghi request-target/headers trên wire, dùng `MockWebServer` hoặc WireMock listening server ở loopback. Một bài có `@SpringBootTest` không tự bảo đảm HTTP được gửi qua socket nếu request factory đã bị mock.

### 18.1. Dependency minh họa

```xml
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
  </dependency>
  <dependency>
    <groupId>com.squareup.okhttp3</groupId>
    <artifactId>mockwebserver</artifactId>
    <version>4.12.0</version>
    <scope>test</scope>
  </dependency>
</dependencies>
```

API `MockWebServer` dưới đây tương ứng kiểu OkHttp 4.x; version khác có thể đổi package/API. Dùng dependency management nhất quán với build hiện tại. Không thêm mock server vào production runtime chỉ để debug.

### 18.2. JDK HttpClient gửi đúng request-target và header

```java
import static org.junit.jupiter.api.Assertions.*;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;

class JdkClientWireContractTest {
    @Test
    void sendsExpectedPathQueryMethodAndAcceptHeader()
            throws Exception {
        MockWebServer origin = new MockWebServer();
        origin.enqueue(new MockResponse()
            .setResponseCode(200)
            .addHeader("Content-Type", "application/json")
            .setBody("{\"id\":\"ord-test-42\"}"));
        origin.start(); // OS cấp ephemeral port.

        try {
            HttpClient client = HttpClient.newBuilder()
                .followRedirects(HttpClient.Redirect.NEVER)
                .connectTimeout(Duration.ofSeconds(2))
                .build();
            HttpRequest request = HttpRequest.newBuilder(
                    origin.url(
                        "/v1/orders/ord-test-42?include=items").uri())
                .timeout(Duration.ofSeconds(3))
                .header("Accept", "application/json")
                .header(
                    "Authorization", "Bearer synthetic-test-token")
                .GET()
                .build();

            HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());

            assertEquals(200, response.statusCode());
            assertTrue(response.body().contains("ord-test-42"));

            RecordedRequest sent = origin.takeRequest(
                2, TimeUnit.SECONDS);
            assertNotNull(sent);
            assertEquals("GET", sent.getMethod());
            assertEquals(
                "/v1/orders/ord-test-42?include=items",
                sent.getPath());
            assertEquals("application/json",
                sent.getHeader("Accept"));
            assertEquals("Bearer synthetic-test-token",
                sent.getHeader("Authorization"));
            assertEquals(1, origin.getRequestCount());
        } finally {
            origin.shutdown();
        }
    }
}
```

Test này chứng minh Java tạo được HTTP/1.x request tới một stub và body/headers đúng theo expected contract. Nó **không** kiểm tra corporate proxy, truststore production, real partner auth hoặc mTLS. Khi cần xác minh Spring production wiring, dùng bean `RestClient`/`WebClient` do Spring context cấu hình rồi trỏ base URL sang mock server bằng dynamic test property.

### 18.3. So `Content-Type` qua POST JSON thực

```java
import static org.junit.jupiter.api.Assertions.*;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.math.BigDecimal;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

record SyntheticOrder(BigDecimal amount, String currency) {}

class SpringJsonWireContractTest {
    @Test
    void sendsJsonMediaTypeAndExpectedBody() throws Exception {
        MockWebServer origin = new MockWebServer();
        origin.enqueue(new MockResponse().setResponseCode(201));
        origin.start();
        try {
            RestClient http = RestClient.builder()
                .baseUrl(origin.url("/").toString())
                .build();
            var result = http.post()
                .uri("/v1/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .body(new SyntheticOrder(
                    new BigDecimal("125.50"), "VND"))
                .retrieve()
                .toBodilessEntity();
            assertEquals(201, result.getStatusCode().value());

            var sent = origin.takeRequest(2, TimeUnit.SECONDS);
            assertNotNull(sent);
            assertEquals("POST", sent.getMethod());
            assertTrue(sent.getHeader("Content-Type")
                .startsWith("application/json"));

            var tree = new ObjectMapper().readTree(
                sent.getBody().readUtf8());
            assertEquals("VND", tree.get("currency").asText());
            assertEquals(
                0, tree.get("amount").decimalValue()
                    .compareTo(new BigDecimal("125.50")));
        } finally {
            origin.shutdown();
        }
    }
}
```

Trong integration test cần dùng codec/`ObjectMapper` do Boot cấu hình nếu chính vấn đề nằm ở naming/date/time modules. JSON object member order không mang ý nghĩa; assert tree/body semantics thay vì so raw string.

## 19. JUnit: chứng minh Java gửi request qua proxy trước khi nói “proxy lỗi”

HTTP forward proxy cho một **HTTP origin** dùng request-target dạng absolute-form. Có thể dựng một MockWebServer làm **proxy giả** mà không cần gọi origin thật:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.net.InetSocketAddress;
import java.net.ProxySelector;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;

class JdkForwardProxyTest {
    @Test
    void httpRequestGoesToSelectedProxyNotRealOrigin()
            throws Exception {
        MockWebServer fakeProxy = new MockWebServer();
        fakeProxy.enqueue(new MockResponse()
            .setResponseCode(407)
            .addHeader(
                "Proxy-Authenticate", "Basic realm=\"synthetic\""));
        fakeProxy.start();

        try {
            HttpClient client = HttpClient.newBuilder()
                .proxy(ProxySelector.of(new InetSocketAddress(
                    "127.0.0.1", fakeProxy.getPort())))
                .connectTimeout(Duration.ofSeconds(2))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

            HttpRequest request = HttpRequest.newBuilder(
                    URI.create(
                        "http://api.partner.example/v1/health"))
                .timeout(Duration.ofSeconds(3))
                .GET()
                .build();

            HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());

            assertEquals(407, response.statusCode());
            var recorded = fakeProxy.takeRequest(
                2, TimeUnit.SECONDS);
            assertNotNull(recorded);
            assertEquals("GET", recorded.getMethod());
            assertTrue(recorded.getRequestLine().contains(
                "http://api.partner.example/v1/health"));
            assertEquals(1, fakeProxy.getRequestCount());
        } finally {
            fakeProxy.shutdown();
        }
    }
}
```

`MockWebServer` trong test **không forward tới api.partner.example**; nó chỉ giả lập proxy và nhận request. Kết quả cho thấy HTTP request được gửi tới proxy đã chọn và 407 được phân loại là phản hồi proxy. Host `api.partner.example` ở đây là hostname **ví dụ**; nó không được phân giải/gọi trực tiếp khi proxy đã nhận request.

### 19.1. HTTPS qua proxy phải kiểm tra CONNECT riêng

```text
For HTTPS origin:
  Client -> proxy: CONNECT api.partner.example:443 HTTP/1.1
  Proxy -> client: 407 Proxy Authentication Required
  TLS to origin: NOT STARTED
  Origin HTTP GET: NOT SENT
```

Muốn kiểm tra bằng local stub, tạo proxy responder có khả năng ghi `CONNECT` và trả 407, assert `CONNECT host:443` đã tới proxy. **Không bắt buộc JDK HttpClient trả `HttpResponse` status 407** cho tunnel failure; tùy implementation, nó có thể trả transport/tunnel exception. Test nên assert **proxy recorded CONNECT** và final error category thay vì cố ép mọi TLS/proxy failures vào một `RestClientResponseException`. Với HTTP proxy hỗ trợ tunnel đầy đủ, bổ sung test CA/TLS đã được cấp phép để kiểm tra end-to-end handshake.

### 19.2. Proxy authentication test không dùng credential thật

Nếu cấu hình `Authenticator` cho JDK:

- Dùng scoped instance theo client, không gọi `Authenticator.setDefault` trong test song song.
- Chỉ trả proxy credentials khi `RequestorType.PROXY` và proxy host/port thuộc allowlist.
- Dùng synthetic username/password trong test; production dùng secret provider được phê duyệt.
- Kiểm tra behavior khi proxy trả `Proxy-Authenticate` scheme, vì một số JDK policies vô hiệu hóa Basic tunneling theo mặc định.
- Không nới rộng security setting toàn JVM chỉ để test pass nếu chính sách của tổ chức cấm scheme yếu.

HTTP proxy credentials khác Bearer token API. Không copy `Authorization` sang `Proxy-Authorization` để “thử xem có chạy không”.

## 20. JUnit HTTPS đúng: test CA riêng, không trust-all

Để tái hiện sự khác biệt CA/truststore an toàn, dùng HTTPS stub với **certificate test-only** và truststore chỉ trust certificate đó. Cách này chứng minh JDK client thực hiện handshake và xác minh trust chain trong môi trường kiểm soát.

### 20.1. Dependencies kiểm thử TLS

Ngoài `mockwebserver`, OkHttp 4.x có module `okhttp-tls` cho test fixtures:

```xml
<dependency>
  <groupId>com.squareup.okhttp3</groupId>
  <artifactId>okhttp-tls</artifactId>
  <version>4.12.0</version>
  <scope>test</scope>
</dependency>
```

### 20.2. HTTPS stub với SAN localhost

```java
import static org.junit.jupiter.api.Assertions.*;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.security.KeyStore;
import java.security.SecureRandom;
import java.time.Duration;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.tls.HandshakeCertificates;
import okhttp3.tls.HeldCertificate;
import org.junit.jupiter.api.Test;

class JdkTlsTrustTest {
    @Test
    void succeedsWithExplicitTestTrustAnchorAndCorrectHost()
            throws Exception {
        HeldCertificate serverIdentity =
            new HeldCertificate.Builder()
                .commonName("localhost")
                .addSubjectAlternativeName("localhost")
                .build();
        HandshakeCertificates serverTls =
            new HandshakeCertificates.Builder()
                .heldCertificate(serverIdentity)
                .build();

        MockWebServer origin = new MockWebServer();
        origin.useHttps(serverTls.sslSocketFactory(), false);
        origin.enqueue(new MockResponse().setBody("secure"));
        origin.start();

        try {
            KeyStore trust = KeyStore.getInstance("PKCS12");
            trust.load(null, null);
            trust.setCertificateEntry(
                "local-stub", serverIdentity.certificate());

            TrustManagerFactory managers =
                TrustManagerFactory.getInstance(
                    TrustManagerFactory.getDefaultAlgorithm());
            managers.init(trust);

            SSLContext ssl = SSLContext.getInstance("TLS");
            ssl.init(
                null, managers.getTrustManagers(),
                new SecureRandom());

            HttpClient client = HttpClient.newBuilder()
                .sslContext(ssl)
                .connectTimeout(Duration.ofSeconds(2))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();
            HttpRequest request = HttpRequest.newBuilder(
                    origin.url("/health").uri())
                .timeout(Duration.ofSeconds(3))
                .GET()
                .build();

            HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());

            assertEquals(200, response.statusCode());
            assertEquals("secure", response.body());
            assertTrue(response.sslSession().isPresent());
        } finally {
            origin.shutdown();
        }
    }
}
```

Ví dụ dùng CA/trust anchor **nội bộ của bài test**, không làm yếu hostname verification và không dùng `InsecureTrustManagerFactory`. Khi muốn test hostname mismatch, cấu hình certificate chỉ có SAN khác `localhost` và assert handshake fail; không tắt verification rồi coi đó là pass. Các chi tiết API của `okhttp-tls` có thể thay đổi theo major version; khóa versions trong test build.

### 20.3. Đừng dùng test CA này cho production

Không export private key/certificate tự ký của test sang global truststore production. Để cấu hình doanh nghiệp, dùng corporate CA được cấp có approval, truststore scoped tới app/partner, xoay certificates và mã hóa secrets bằng secret management. Test above chỉ xác nhận **cơ chế trust đúng** trên JVM, không xác nhận partner certificate thật được tin cậy.

### 20.4. mTLS phải được test ở cả hai phía

Test server-only TLS thành công **không chứng minh mTLS**:

1. Server bật yêu cầu client authentication.
2. Server trust đúng test client CA.
3. Java client có `KeyManager` chứa client certificate/private key synthetic và truststore đúng server CA.
4. Gửi request thành công khi cert client đúng.
5. Gửi request thất bại khi không có cert/sai cert.
6. Không ghi private key, keystore password hoặc credential blobs vào CI logs.

Nếu Postman thành công vì đã cấu hình client certificate theo host nhưng Java không có keystore/client key, lỗi có thể là mTLS thiếu — không phải thiếu Bearer token. Client certificate và application authorization có thể **cả hai** được yêu cầu.

## 21. Runbook sự cố: curl 200, Postman 200, Java lỗi

Quy trình dưới đây được thiết kế để giảm số thay đổi production và giữ bằng chứng an toàn. **Bắt đầu từ lỗi chính xác**, không bắt đầu bằng giải pháp.

### Bước 1. Thu thập triệu chứng không lộ bí mật

Ghi:

- Timestamp UTC và service version/deployment.
- URI template, method, scheme/host/port, HTTP version nếu biết.
- Nơi chạy từng client (laptop, Postman runtime, container/pod).
- Mã lỗi: exception class + root cause redacted, origin/proxy response status nếu có.
- Số attempts/hops, timeouts, redirects, connection pool saturation.
- Trace ID (dùng trong tracing/logs, **không** đưa vào metrics labels).
- Egress IP/proxy mode/DNS outcomes đã được cho phép công bố.

Đừng copy toàn bộ `application.yml` chứa credentials hoặc dump request headers; những bí mật đó thường là dữ liệu không cần thiết cho triage.

### Bước 2. Xác định đã tới tầng nào

```text
DNS query/answer?
    -> TCP connect to proxy/direct target?
        -> (if HTTPS via HTTP proxy) CONNECT accepted?
            -> TLS handshake, certificate verified?
                -> HTTP request sent?
                    -> HTTP response received?
                        -> body decoding/domain mapping complete?
```

Nếu root cause là `SSLHandshakeException` trước HTTP, dừng thử đổi `Accept` hay DTO mapper. Nếu Java nhận `415` từ origin, không ưu tiên sửa truststore vì TLS đã đủ để server trả response.

### Bước 3. Xác định proxy thực tế

1. Kiểm tra network policy/egress path của runtime application, không chỉ shell env.
2. Xác định request factory/connector đang dùng thực sự.
3. Xác minh explicit proxy, default ProxySelector, system proxy và no-proxy rules.
4. Kiểm tra 407, CONNECT, proxy authentication scheme và proxy logs.
5. Kiểm tra proxy có TLS interception không; so peer certificate chain.
6. Khi được phép, thử direct/bypass như một **đối chứng** rồi khôi phục policy.

Không để diagnostic change bypass corporate security proxy được deploy vĩnh viễn.

### Bước 4. Kiểm tra TLS mà không tắt bảo vệ

- SNI hostname có đúng URL host không?
- SAN/cert chain có match và trong validity period không?
- JVM truststore có trust anchors được phê duyệt không?
- Curl/Postman có verify cert thật sự không?
- Có mTLS và client certificate đúng identity/scopes không?
- Proxy có chấm dứt TLS hay chỉ tunnel?
- TLS versions/ciphers/ALPN có tương thích với peer không?

Nếu cần thêm CA, dùng truststore scoped và quy trình certificate management; không dùng `curl -k` như chuẩn production.

### Bước 5. Chuẩn hóa HTTP request semantics

Tại server stub/approved echo endpoint, so:

| Nhóm | Các trường cần so |
| --- | --- |
| Method/URI | GET/POST, path template, encoded path, query repeated params |
| Negotiation | Accept, Accept-Language, Accept-Encoding |
| Body | Content-Type, bytes, JSON structure, charset, transfer encoding |
| Auth | Authorization presence/type, token audience/scope **qua secure inspection** |
| Cookies | Cookies có được gửi từ session jar không |
| Redirect | Status đầu, Location, hops, method change, target origin |
| Protocol | HTTP/1.1 vs H2, Host/:authority, Expect |
| Timing | DNS/connect/TLS/TTFB/total và pool acquire |

Nếu request có credential, chỉ dùng synthetic test account tại echo endpoint. Không gửi production token đến service “request bin” công cộng để xem headers; nó có thể thu và lưu toàn bộ bí mật.

### Bước 6. Reproduce ở tầng gần nhất và viết regression test

- Proxy routing/407 → local forward proxy stub, assert request đi qua proxy và 407 classification.
- Missing CA/SAN → local HTTPS stub với test CA, negative trust/hostname case.
- Missing Authorization → MockWebServer recorded header assertion với synthetic token.
- `415` → test POST `Content-Type` và JSON body thực.
- Unexpected redirect → hai local servers, assert credential không rò origin.
- Wrong URI encoding → RecordedRequest path/query.
- HTTP/2/proxy issue → H1/H2 A/B có controlled server/proxy.
- Only-under-load failures → concurrency test cho pool, auth refresh và retry budget.

Chỉ sau khi có regression ở đúng tầng mới coi nguyên nhân đã được đóng. Một mapper unit test không chứng minh proxy CONNECT hoạt động; một local HTTP stub không chứng minh corporate CA được deploy đúng trong pod.

### Bước 7. Khắc phục với blast radius nhỏ

Hành động ưu tiên:

1. Sửa config proxy/CA/request factory của **đúng client**.
2. Sửa token audience/scope hoặc origin policy, không lấy credential cá nhân.
3. Sửa Content-Type/URI encoding/redirect theo contract.
4. Giữ timeouts/retries có bound, không retry lỗi TLS/auth cấu hình.
5. Test canary hoặc staging trên đúng egress path.
6. Theo dõi response success, handshake errors, 407, 401/403, p95 và retries.
7. Rollback nếu metrics xấu hoặc phát sinh credential leakage.

Không thay global JVM proxy/security properties cho mọi outbound partners chỉ vì một partner bị lỗi, trừ khi tổ chức chủ ý chuẩn hóa và đã test toàn bộ tác động.

### Bước 8. Chốt incident bằng bằng chứng

Một báo cáo root cause tốt có cấu trúc:

```text
Symptom:
  Java pod failed with SSLHandshakeException; curl on laptop 200.
Scope:
  Only partner orders from namespace integration-prod; synthetic replay.
Root cause:
  Pod Java truststore lacked approved TLS-inspection CA on egress proxy.
Evidence:
  Proxy CONNECT succeeded; proxy-presented chain issuer differs;
  direct path not permitted; new scoped truststore validates chain.
Change:
  Deploy approved CA via secret/config lifecycle; no trust-all.
Validation:
  JDK client on same egress path 200, mTLS/auth unchanged,
  error-rate and retry counts return to baseline.
Prevention:
  Startup truststore inventory, test-CA TLS integration test,
  release gate for proxy/CA changes, certificate rotation runbook.
```

Tất cả ví dụ là synthetic. Nếu certificate nằm trên network path ngoài quyền kiểm soát của service, cần phối hợp network/security team và giữ log retention/privileges phù hợp.

## 22. Các tình huống thực tế và cách phân biệt

### Tình huống A — Laptop thành công, Kubernetes pod báo PKIX

**Quan sát:** Curl từ laptop trả 200. Java chạy trong pod báo `SunCertPathBuilderException: unable to find valid certification path to requested target`.

**Giả thuyết cạnh tranh:**

- Laptop đi qua corporate TLS inspection và tin corporate CA; pod có truststore khác.
- Proxy egress pod khác route nên peer chain khác.
- Pod dùng JDK base image khác, thiếu root/intermediate CA.
- Host/SNI được resolve khác.

**Phép kiểm chứng:** cùng egress path thu peer chain/issuer và TLS protocol, so JVM truststore với CA được phê duyệt, thử test truststore scoped. **Không** dùng `--insecure`/trust-all làm fix. Sau sửa, assert hostname verification vẫn bật và response thuộc đúng identity.

### Tình huống B — Curl qua proxy trả 200, Java báo 407

**Quan sát:** Curl dùng proxy auth do shell/credential manager cấu hình; Java chỉ có Bearer token cho origin.

**Nguyên nhân hợp lý:** HTTP proxy cần `Proxy-Authorization` trước khi tạo CONNECT tunnel, Java không có proxy Authenticator hoặc dùng auth scheme bị security policy cấm.

**Phép kiểm chứng:** proxy log + CONNECT 407 và `Proxy-Authenticate` scheme; local proxy stub cho synthetic credentials. Không copy origin Bearer token thành proxy password. Giải pháp đi qua approved proxy credentials/policy.

### Tình huống C — Postman 200 nhờ session cookie, Java 403

**Quan sát:** Postman đã đăng nhập bằng interactive browser flow, cookie jar chứa phiên quản trị. Java gọi bằng client-credentials token với read-only scope.

**Nguyên nhân:** Hai requests dùng **identity và authorization scope khác nhau**. Postman `200` không chứng minh Java token sai nếu API contract chỉ cho admin.

**Phép kiểm chứng:** thử Postman với session/cookie sạch và test service identity được cấp đúng scope, kiểm tra `WWW-Authenticate`/authorization logs an toàn. Không dùng cookie admin trong JVM production.

### Tình huống D — Curl 201, Java 415 Unsupported Media Type

**Quan sát:** Curl dùng `--json`, Spring Java gửi `String` body không đặt `Content-Type` hoặc gửi form encoding.

**Phép kiểm chứng:** RecordedRequest `Content-Type` và body. Sửa thành `contentType(MediaType.APPLICATION_JSON)` với DTO/codec đúng. Không thay proxy vì Java đã nhận HTTP response từ origin.

### Tình huống E — Postman 200 nhưng Java thấy 302

**Quan sát:** Postman auto follow redirect tới `login.partner.example`; Java cấu hình `Redirect.NEVER`.

**Phép kiểm chứng:** Tắt auto-follow trong Postman, ghi **response đầu** gồm status và Location, so auth identity. Java không nhất thiết phải bật auto redirect; có thể 302 đang chỉ ra missing auth/session. Đặc biệt không forward Bearer token sang host khác.

### Tình huống F — Curl HTTP/1.1 ổn, WebClient HTTP/2 reset stream

**Quan sát:** Chỉ lỗi qua một corporate proxy/LB và khi concurrent load cao; H1 qua cùng đường đi có thể bình thường.

**Giả thuyết:** ALPN/H2 compatibility, stream concurrency limit, proxy idle timeout hoặc connection pool behavior.

**Phép kiểm chứng:** so negotiated protocols, H2 stream reset reasons và pool metrics. Chạy A/B H1/H2 với cùng identity/route/headers. Không ghi kết luận “Java bug” nếu thực tế proxy H2 upstream behavior khác.

### Tình huống G — Java chỉ fail khi chạy nhiều requests đồng thời

**Quan sát:** Curl đơn lẻ thành công; app 500 in-flight calls bắt đầu timeout hoặc 429.

**Giả thuyết:** pool acquire queue, thread/event-loop starvation, remote quota, retry amplification hoặc token refresh race. **Không** mặc định proxy/TLS sai vì request đơn lẻ đã thành công.

**Phép kiểm chứng:** đo pending connections, total logical deadline, HTTP attempts/operation, remote rate limit headers, p95/p99 và cache/token refresh concurrency.

### Tình huống H — Curl connect trực tiếp được, container không tới hostname

**Quan sát:** Curl laptop bypass proxy với `NO_PROXY`; pod dùng split DNS và network policy, resolution trả private IP không được phép route.

**Phép kiểm chứng:** so DNS answers, resolver, network namespace, proxy bypass matching và egress policy. `curl --resolve` trên laptop chỉ giúp phân biệt DNS nếu chạy direct; nó không chứng minh pod route giống laptop. Không tự chỉnh `/etc/hosts` production hay pin IP CDN không kiểm soát.

## 23. Observability: bằng chứng nào đủ để đối chiếu ba công cụ?

Một incident cần correlating evidence từ **client**, **proxy/gateway** và **origin**. Không phải tool nào cũng có Micrometer, nhưng mỗi phía có thể xuất status, timing và protocol metadata theo chính sách.

### 23.1. Bảng dữ liệu nên thu thập

| Nguồn | Dữ liệu an toàn và hữu ích | Không nên ghi |
| --- | --- | --- |
| curl | Exit code, redacted URL, HTTP status, remote IP, connect/TLS/TTFB/total timings | Raw `--trace` chứa credentials và PII |
| Postman | Runtime/agent type, status, redirect hops, resolved request metadata | Cookie jar, access/refresh tokens, client key |
| JVM application | Exception root cause, HTTP status/source, request route template, method, protocol, attempt count | Authorization, raw full URI signed query, payload nhạy cảm |
| HTTP proxy | CONNECT target, proxy status, auth success/failure category, upstream route | Password, Proxy-Authorization, decrypted body |
| Service mesh/LB | Inbound/outbound status, upstream connection failure, retry count | Unbounded per-user tags |
| Origin | Received method/route, request ID, auth decision category, body content type | Secrets, full token claims nếu không cần |
| TLS diagnostics | TLS version, cipher, certificate issuer/SAN, chain verification category | Private keys/session keys |
| Connection pool | Active, idle, pending acquire, timeout, rejected | Per-request secret/ID labels |

Đừng dùng `trace_id`, `orderId` hoặc raw hostname do user nhập làm low-cardinality label của metrics. Với Spring Boot/Micrometer, HTTP client observations thường có tên `http.client.requests`, nhưng meter names/tags khác theo version và exporter. Route template như `/v1/orders/{id}` giúp bảo vệ metrics cardinality.

### 23.2. Phân biệt span và operation

Một logical operation có thể retry ba lần, tạo **ba HTTP client exchanges** và chỉ **một business operation**. Nếu Java gặp proxy CONNECT failure trước HTTP, bạn có thể không thấy span/status origin như mong đợi. Khi triage, cần:

- Logical operation result/error/deadline.
- HTTP attempt count/status/error.
- Proxy CONNECT/407 logs.
- TLS handshake failure category.
- Pool pending/acquisition time.
- Any redirect hops and their target trust boundaries.

Không kết luận “không có client span thì không có network attempt”. Sampling/exporter/handler configuration có thể làm spans không xuất hiện; cần proxy/server logs và connection telemetry.

### 23.3. Đặt correlation ID an toàn

Với test synthetic hoặc giao tiếp đã được phê duyệt, có thể gửi header `X-Correlation-ID` hữu hạn và đọc tương ứng ở gateway/origin logs. Đừng dùng ID này làm metrics dimension hoặc nhúng PII vào giá trị. Nếu hệ thống propagate `traceparent` theo W3C Trace Context, cần bảo đảm policy trust boundary/baggage; không gửi dữ liệu nhạy cảm trong baggage.

### 23.4. SSL debug/HTTP wire logging chỉ trong cửa sổ nhỏ

Diagnostics có thể bao gồm:

```text
JVM/TLS debug -> controlled staging/canary -> short retention
curl -v       -> synthetic request only      -> redact before sharing
Postman log   -> inspect metadata            -> never export cookie secrets
HTTP proxy    -> approved access logs        -> correlate CONNECT/status
Packet capture-> explicitly authorized       -> encrypted traffic by default
```

Packet capture có thể chứa IPs, SNI/DNS metadata, HTTP plain-text hoặc mTLS handshake information; không tiến hành và phát tán tùy tiện. TLS encrypted traffic không cho phép đọc raw request body từ packet capture nếu không có key material, và **không** nên thu khóa phiên chỉ để “debug nhanh” khi chưa có phê duyệt bảo mật.

## 24. Những sai lầm thường làm incident kéo dài

| Sai lầm | Hệ quả | Thay bằng |
| --- | --- | --- |
| “Curl chạy được, API không lỗi” | Bỏ qua khác egress/identity/TLS | So cùng runtime/network path |
| “Postman 200, Java phải 200” | Bỏ qua cookie/session/auto redirect | So request thực và hops |
| Dùng `HTTP_PROXY` trong shell rồi mặc định JVM nhận | Java đi direct hoặc proxy khác | Explicit ProxySelector/connector config |
| Không kiểm tra `NO_PROXY` matching | Host nội bộ bị gửi qua proxy hoặc ngược lại | Kiểm tra per-tool bypass policy |
| Dùng wildcard bypass quá rộng | Egress không qua proxy bảo vệ | Policy theo allowlist và test |
| Gán 407 thành lỗi Bearer origin | Sửa sai loại credentials | Phân biệt Proxy-Authorization vs Authorization |
| Copy token API vào proxy auth | Lộ secret không đúng trust boundary | Scoped proxy credential provider |
| Dùng `curl -k` làm cách sửa CA | Bỏ TLS peer verification | Sửa truststore/chain đúng |
| Tắt Postman SSL verify rồi coi 200 là bằng chứng | Che certificate mismatch | Bật verify, bổ sung CA đúng |
| Trust-all X509TrustManager | MITM dễ lấy token/body | Trust CA có kiểm soát |
| Tắt hostname verification khi dùng IP | Che SNI/SAN/URL mismatch | Dùng URL hostname chuẩn |
| Chỉ đổi header Host để sửa cert | Không đổi TLS SNI/hostname verify | Tách TLS và HTTP authority |
| Nhập client private key vào truststore | Nhầm vai trò trust và identity | KeyManager vs TrustManager |
| Debug TLS bằng log mọi request production | Log storm và lộ metadata | Canary/staging, bounded duration |
| Tạo RestClient trực tiếp khác production bean | Bypass customizers/request factory | Inject Boot-managed client |
| Nghĩ HTTPS_PROXY chắc chắn áp dụng cho Netty | Proxy selector khác curl | Configure Reactor Netty connector |
| Thay transport mà không giữ SSL bundle | mTLS/trust behavior khác | Kiểm thử actual client/factory |
| Coi `curl --resolve` qua proxy là pin IP origin | Proxy có thể tự resolve origin | Xác nhận direct vs proxy |
| Coi `--http2` chắc chắn đã negotiate H2 | ALPN có thể chọn H1 | Đo actual protocol |
| Chỉ nhìn HTTP status cuối Postman | Bỏ sót redirect đầu và Location | Tắt follow khi triage |
| Gửi Bearer token tự động qua cross-origin redirect | Credential leakage | Per-hop allowlist và auth scope |
| POST `--data` nhưng nghĩ là JSON media type | `415`/misparse | Đặt Content-Type đúng |
| Gắn `Content-Length` thủ công sai | Body parsing/proxy failure | Để transport tính theo publisher |
| Nhầm `GET /a%2Fb` với `GET /a/b` | Route/authorization thay đổi | Test actual encoded path |
| Dùng raw URL query làm metric label | High cardinality, secrets | Route templates và allowlist |
| Coi `ConnectException` là origin HTTP 500 | Sai taxonomy và retry | Transport error category |
| Retry mọi `IOException` kể cả TLS cert error | Storm, che lỗi cấu hình | Error classification và retry budget |
| Coi proxy 503 là partner down | Sai owner/root cause | Log nguồn phản hồi và proxy state |
| Bỏ qua connection pool trong load-only errors | Local saturation bị đổ lỗi network | Pool active/pending/acquire |
| Dùng service credential cá nhân từ Postman | Vi phạm least privilege | Đúng service identity/scope |
| Gọi public request-bin bằng production token | Bị thu thập bí mật | Local/approved echo server + synthetic token |
| So raw headers bằng case/ordering | False diffs giữa H1/H2 | Semantic comparison |
| Chỉ test mapper sau lỗi 407/PKIX | Không chạm lỗi thực | Proxy/TLS integration test |
| Bật JVM proxy properties trong JUnit parallel | Nhiễu tests khác | Per-client config |
| Không có evidence trước khi sửa | Không chứng minh root cause | Một biến đổi mỗi vòng A/B |

## 25. Bài tập tình huống và đáp án

**Tình huống 1.** Curl trong terminal của laptop trả 200, Java pod báo `UnknownHostException`. Có phải API server đã trả lỗi HTTP không?

**Đáp án:** Không. Java chưa resolve được host để nhận origin response. Kiểm tra resolver, namespace, DNS search domains, proxy policy và source network; so từ cùng runtime.

**Tình huống 2.** Curl dùng `HTTPS_PROXY` thành công, Java JDK HttpClient không cấu hình proxy báo connect timeout. Điều đầu tiên cần xác minh?

**Đáp án:** JVM đang dùng `ProxySelector`/system properties nào và có egress direct route không. Không giả định JDK tự đọc `HTTPS_PROXY` giống curl. Nếu cần proxy, cấu hình và test scoped instance.

**Tình huống 3.** JVM nhận `407` khi gọi `https://api.partner.example`, Postman 200. Có nên đổi Bearer token của origin?

**Đáp án:** Không vội. `407` là proxy authentication; kiểm tra `CONNECT`, `Proxy-Authenticate` và proxy credential policy. Bearer token của origin không giải quyết proxy 407.

**Tình huống 4.** Java lỗi `PKIX path building failed`, nhưng curl `-k` chạy được. Kết luận?

**Đáp án:** Khi vô hiệu hóa kiểm tra certificate thì kết nối đi qua; chứng cứ chỉ ra trust/chain/hostname issue, **không** chứng minh endpoint an toàn. Sửa CA/truststore/SNI đúng, không trust-all.

**Tình huống 5.** Postman tắt SSL verification, service Java vẫn verify TLS. Postman 200, Java handshake fail. Cách khắc phục đúng?

**Đáp án:** Bật Postman verification và kiểm tra chain/hostname; trust đúng CA đã được phê duyệt trong JVM. Không copy cài đặt insecure.

**Tình huống 6.** API yêu cầu mTLS. Postman có certificate theo hostname, Java chỉ có truststore CA. Điều còn thiếu?

**Đáp án:** Java thiếu client certificate/private key qua `KeyManager`/client keystore (và có thể credential authorization riêng). Truststore server không thay được client identity.

**Tình huống 7.** Curl `--data-raw '{"x":1}'` trả 415 trong khi `--json` thành công. Nguyên nhân có thể?

**Đáp án:** Media type khác: `--data-raw` có thể mặc định `application/x-www-form-urlencoded`; `--json` thiết lập `application/json`. Ghi nhận Content-Type và body qua stub.

**Tình huống 8.** Java nối `/orders/` + `id="A/B"`, trong Postman path dùng `A%2FB`. Có tương đương?

**Đáp án:** Không bảo đảm. Slash literal có thể phân tách segment; encoded slash có thể là một phần ID hoặc bị gateway reject. Test request-target và URI encoding contract.

**Tình huống 9.** Postman hiển thị 200 HTML, Java trả 302. API có chắc một client sai?

**Đáp án:** Chưa. Postman có thể auto-follow 302 tới trang login. Tắt redirects và so response đầu/Location, auth scope và cookie.

**Tình huống 10.** Java kết nối `https://192.0.2.10` và đặt `Host: api.partner.example` nhưng bị hostname mismatch. Vì sao?

**Đáp án:** TLS hostname verification/SNI dựa trên TLS peer/hostname URI, không được sửa chỉ bằng HTTP Host header. Dùng URL hostname đúng và route mapping theo policy.

**Tình huống 11.** Curl `--http2` và `--http1.1` đều thành công nhưng Java H2 fail khi concurrent. Có nên loại TLS khỏi điều tra?

**Đáp án:** Không hẳn. Cần xem ALPN negotiated thực, H2 stream limits, proxy/LB H2 implementation, pool và reset reasons. Thử H1/H2 trong cùng runtime/egress path với các variables khác cố định.

**Tình huống 12.** Java client nhận `200` nhưng body unreadable và `Content-Encoding: gzip`. Có thể là gì?

**Đáp án:** Compression/decoder mismatch hoặc body bytes bị xử lý sai. So Accept-Encoding, Content-Encoding, transport decompression và charset; không tự retry/tắt TLS.

**Tình huống 13.** Một request Java `GET` qua proxy nhận 407 trước TLS. Test nhất định phải assert `RestClientResponseException` status 407?

**Đáp án:** Không. Với HTTPS CONNECT, JDK/transport có thể ném proxy tunnel exception mà không tạo origin HTTP response. Assert proxy CONNECT và error source/category.

**Tình huống 14.** Postman có cookie session admin nhưng Java dùng client-credentials scope đọc. Java 403. Có nên cấp quyền admin cho service?

**Đáp án:** Không tự động. Phải xác định API contract và service principal được cấp quyền tối thiểu; Postman admin session không phải bằng chứng quyền service bị lỗi.

**Tình huống 15.** Thay Spring `RestClient.Builder` do Boot inject bằng `RestClient.create()` làm hết timeout trong test. Có chứng minh production client đúng?

**Đáp án:** Không. Thay builder có thể bỏ request factory, proxy, TLS, timeout và ObservationRegistry khác nhau. Test đúng bean production với local test URL.

**Tình huống 16.** Curl từ pod khi dùng `--resolve` tới IP origin vẫn timeout vì đang đi qua corporate proxy. Tại sao?

**Đáp án:** Proxy có thể tự resolve hostname/route origin; `--resolve` trên client không nhất thiết quyết định IP upstream khi proxy mode. Cần xác minh DNS/routing của proxy.

**Tình huống 17.** Java báo connect timeout chỉ khi 500 concurrent requests; curl đơn lẻ luôn nhanh. Chẩn đoán ở đâu?

**Đáp án:** Pool pending/acquire, thread/event-loop saturation, proxy concurrency limits, remote 429/503, retry amplification và deadline. Không mặc định lỗi DNS/TLS.

**Tình huống 18.** Origin trả `503` có header `Via` trông như từ proxy. Có chắc proxy là nguyên nhân?

**Đáp án:** Không. Header có thể bị thêm/sửa, và nhiều tiers có thể trả 503. Correlate request IDs, proxy access logs và origin telemetry; xác minh source của response.

**Tình huống 19.** Một nhóm muốn in full `Authorization`/`Cookie` trên production logs để so Postman. Nên làm gì?

**Đáp án:** Không log secrets. Dùng synthetic test principals, header-presence/type và redacted metadata tại approved echo endpoint. Dùng secure debug procedure nếu cần xác minh scopes.

**Tình huống 20.** Service nhận `SSLHandshakeException`, retry ba lần mỗi request. Có cải thiện được lỗi không?

**Đáp án:** Thường không nếu certificate/trust/SNI/config sai. Retry lặp lại handshake làm tốn CPU/connection và che root cause; sửa TLS configuration đúng và đặt retry policy theo error classification.

## 26. Checklist vận hành: chứng minh tương đương hoặc chỉ ra khác biệt

### Bối cảnh và network path

- [ ] Đã ghi rõ **nơi chạy** curl, Postman runtime/agent và JVM service.
- [ ] Đã ghi versions: curl/TLS backend, Postman/runtime, JDK, Spring Boot/Framework, Apache/Netty transport.
- [ ] API hostname/scheme/port, environment và UTC time window khớp khi so sánh.
- [ ] Đã xác minh DNS answers, resolver, IPv4/IPv6 và network namespace liên quan.
- [ ] Đã xác minh source/egress IP và partner allowlist policy.
- [ ] Đã xác định direct, explicit proxy, service mesh hay TLS-inspecting proxy.
- [ ] `http_proxy`/`HTTPS_PROXY`/`NO_PROXY` được kiểm tra trên đúng runtime, không giả định cú pháp thống nhất.
- [ ] JVM `ProxySelector`, system properties và request factory/connector thực được ghi nhận.
- [ ] No-proxy matching được kiểm tra cho hosts được phép; không có bypass ngoài policy.
- [ ] `407`, `CONNECT` và proxy auth được tách khỏi origin HTTP auth.
- [ ] Không dùng `Proxy-Authorization`/Bearer token sai trust boundary.

### TLS, certificate và identity

- [ ] TLS peer được xác định: origin hay TLS-intercepting proxy.
- [ ] Certificate chain/issuer/trust anchor được xác minh trên **đúng đường egress**.
- [ ] JVM truststore/`SSLContext` đúng policy và không trust-all.
- [ ] Hostname verification bật; SAN/SNI đúng URL hostname.
- [ ] Validity dates và clock/NTP không có lỗi skew đáng kể.
- [ ] Khi yêu cầu mTLS, client key material/KeyManager đúng, bảo vệ private key và password.
- [ ] TLS versions, ciphers, ALPN và HTTP protocol negotiated được quan sát thực tế.
- [ ] Postman SSL verification không bị tắt để tạo thành công giả.
- [ ] Không dùng `curl -k` như phương án khắc phục.
- [ ] Diagnostics TLS chỉ bật ngắn hạn, logs được kiểm soát/redact.

### HTTP semantics và dữ liệu

- [ ] Cùng logical operation, service identity và scopes theo contract.
- [ ] Method, URI template, encoded path, query keys/repeated values đã đối chiếu.
- [ ] `Accept`, `Content-Type`, charset và JSON/form/multipart body tương thích.
- [ ] Authorization được cấp qua provider đúng, không sao chép secret vào script/ticket.
- [ ] Cookie jar/session state của Postman đã được kiểm tra; không dùng cookie admin cho service.
- [ ] `Host`/`:authority` không bị dùng để che lỗi hostname TLS.
- [ ] Redirect status đầu, `Location` và các hops được kiểm tra; không rò token cross-origin.
- [ ] Compression `Accept-Encoding`/`Content-Encoding` và body decode đúng.
- [ ] HTTP/1.1 vs HTTP/2 được so theo negotiated protocol, không chỉ flag.
- [ ] `Content-Length`/chunked/body replayability và `Expect: 100-continue` được test khi liên quan.
- [ ] Body/error decoding và domain mapping được tách khỏi network failures.

### Ứng dụng, quan sát và regression

- [ ] Đang kiểm tra **client bean/request factory/connector production**, không chỉ snippet tạo builder khác.
- [ ] JDK HttpClient, RestClient, WebClient và các SDK khác có proxy/TLS settings scoped đúng.
- [ ] Connect timeout, response timeout, pool acquisition và operation deadline được phân biệt.
- [ ] Đã kiểm tra concurrency/pool/rate limit nếu chỉ lỗi khi tải cao.
- [ ] Phân loại lỗi: DNS, TCP, proxy 407, TLS, HTTP response, decoder, domain, local overload.
- [ ] Không gán HTTP 500 cho transport error không có origin response.
- [ ] Không retry cấu hình TLS/proxy/auth thất bại; safe retries có bounded budget/jitter.
- [ ] Có local MockWebServer/WireMock test cho URI/header/body/status nếu nghi vấn ở request.
- [ ] Có local proxy test kiểm tra forward proxy/`CONNECT` khi cần.
- [ ] Có HTTPS stub với test CA/hostname verification nếu nghi vấn TLS.
- [ ] Có test cross-origin redirect và credential isolation khi sử dụng authorization.
- [ ] Traces/metrics/logs tương quan qua approved IDs, không biến raw IDs thành metric tags.
- [ ] TTR, p95 và error rate không được dùng để che việc authentication/SSL verification bị nới lỏng.

### Đóng incident và ngăn tái diễn

- [ ] Giả thuyết root cause có **bằng chứng định lượng hoặc recorded request**, không chỉ nhận định.
- [ ] Mỗi thí nghiệm A/B thay một biến, cùng identity/route/network policy.
- [ ] Đã xác nhận fix trên đúng environment/egress path.
- [ ] Đã kiểm tra regression cho clients/partners khác khi thay global security/proxy config.
- [ ] Đã có rollback/canary và giám sát 407/TLS failures/401/403/415/429/503 sau deploy.
- [ ] Secret, cookie, client key và raw PII không bị lưu trong ticket hoặc CI artifacts.
- [ ] Đã ghi owner của proxy/CA/token/connector và lịch certificate rotation nếu liên quan.
- [ ] Đã bổ sung test ở đúng tầng để lỗi tương tự không tái diễn.

**Ghi nhớ:** `curl`, Postman và Java/Spring có thể dùng **khác runtime, proxy, CA trust, SNI, client certificate, redirect, cookie và headers** ngay cả khi cùng một URL hiện trên màn hình. Hãy bắt đầu ở **đường mạng thực** rồi đi từ DNS/TCP → proxy/CONNECT → TLS → HTTP request/response → decode/domain; thu thập bằng chứng bằng synthetic request, local proxy/HTTPS stub và logs được redact. `407` không phải `401`, TLS handshake failure không phải HTTP 500, và `200` sau redirect/cookie không bảo đảm service identity có quyền. Khắc phục bằng **proxy, truststore, authentication scope và request construction đúng**, không tắt TLS verification, forward token sang origin lạ hoặc tăng retry cho lỗi cấu hình.









