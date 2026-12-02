# Sự khác biệt khi gọi trực tiếp máy chủ và gọi qua gateway

Bạn thử cùng một API bằng hai cách. Từ mạng nội bộ, `GET https://orders.internal:8443/orders/42` trả JSON sau 40 ms. Từ trình duyệt, `GET https://api.example/v1/orders/42` qua gateway mất 300 ms, đôi lúc trả `503`, có thêm các header bảo mật, và khi tải lặp lại có thể thấy response nhanh bất thường. Liệu origin đã đổi code, HTTP bị chậm đi hay gateway làm sai? **Không thể kết luận chỉ từ hai phép gọi khác đường đi.**

Gọi trực tiếp máy chủ (*direct-to-origin*) và gọi qua gateway (*gateway-mediated*) có thể cùng thực hiện một nghiệp vụ, nhưng **không phải hai HTTP exchange hoàn toàn giống nhau**. Khác biệt có thể xuất hiện trước khi gửi request (DNS/TLS), ở lúc tạo target (Host, path, scheme), trong quá trình xử lý (authentication, quota, WAF, routing, buffering), hoặc lúc trả về (cache, compression, cookies, redirects, streaming, retry và error mapping). Một gateway còn có thể tạo response **mà origin không hề nhận request hiện tại**.

Bài này thuộc chương **Trung gian HTTP**, mô-đun **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Phạm vi mô-đun là hiểu hành trình request–response qua URL, method, status, header, body, phiên bản giao thức và kết nối, đồng thời thực hành đọc thông điệp, phân tích cache, redirect, content negotiation và lỗi truyền tải để client–server giao tiếp đúng ngữ nghĩa. Ta sẽ dùng kiến thức đó để **so sánh hai đường gọi một cách công bằng**, tìm nơi phát sinh sự khác biệt và tránh bỏ qua các ranh giới bảo mật.

Sau khi học, bạn có thể:

1. Vẽ hai hành trình **client→origin** và **client→gateway→origin**, phân biệt số HTTP exchanges và connections.
2. Giải thích DNS, public/internal URLs, HTTP authority, `Host`, `:authority`, TLS/SNI/ALPN và việc gọi bằng IP có thể làm test không tương đương.
3. Theo dõi rewrite path/query/method, header normalization, public scheme, `Forwarded`/`X-Forwarded-*` và các giới hạn tin cậy.
4. Phân biệt nơi xác thực, rate limit, WAF, request size policy, CORS, redirects và cookie scope.
5. Lý giải cache hit, `304`, content negotiation, compression, request/response buffering và SSE/gRPC streaming.
6. Phân tích timeout, `502`/`503`/`504`, health checks, connection pools, load balancing, retries và idempotency.
7. Thiết kế test có kiểm soát để so sánh HTTP request/response **cùng semantics** trên hai đường, thay vì chỉ so URL hoặc duration.
8. Đọc ví dụ Java 11 mô phỏng hành vi gateway trong bộ nhớ **không mở kết nối mạng**, và giải 24 tình huống thực tế.

## 1. Hai đường đi: cùng nghiệp vụ, khác topology

### 1.1. Gọi trực tiếp origin

~~~mermaid
flowchart LR
    C["HTTP client"] -->|"HTTPS request"| O["Origin service"]
    O -->|"HTTP response"| C
~~~

Client mở kết nối tới endpoint của origin, gửi HTTP request, rồi nhận response. **“Trực tiếp” chỉ có nghĩa không đi qua gateway đang được so sánh**, không bảo đảm giữa client và origin không tồn tại DNS resolver, NAT, firewall, TLS terminator của host hoặc load balancer ở lớp khác.

### 1.2. Gọi qua gateway

~~~mermaid
flowchart LR
    C["HTTP client"] -->|"Public HTTPS"| E["CDN / edge"]
    E -->|"Upstream HTTP"| G["API gateway"]
    G -->|"Internal HTTP"| O["Origin"]
    O --> G
    G --> E
    E --> C
~~~

Đường qua gateway có nhiều **HTTP hops**. Tại mỗi hop, intermediary có thể đóng vai **server đối với upstream caller** và **client đối với backend tiếp theo**, có connection pool, HTTP version, TLS context và timeout riêng.

### 1.3. Cùng status cuối không chứng minh cùng xử lý

| Client nhìn thấy | Direct origin | Qua gateway |
|---|---|---|
| `200 OK` | Origin có thể tạo response | Origin có thể tạo; CDN/cache cũng có thể trả một bản hợp lệ |
| `401 Unauthorized` | Origin có thể yêu cầu auth | Gateway có thể chặn trước hoặc forward origin 401 |
| `404 Not Found` | App origin không có resource trên target đó | Route/prefix rewrite hoặc origin đều có thể khiến 404 |
| `429 Too Many Requests` | Origin có thể rate-limit | Edge/gateway có thể rate-limit trước origin |
| `502 Bad Gateway` | Chỉ phù hợp nếu endpoint gọi trực tiếp đang đóng vai gateway đối với dependency | Một intermediary có thể tạo 502 vì upstream problem |
| `503 Service Unavailable` | Origin có thể không sẵn sàng | Origin hoặc gateway/edge có thể tạo response |
| `504 Gateway Timeout` | Có thể do origin cũng là gateway gọi dependency | Gateway/edge có thể timeout chờ upstream |

Không có quy tắc “qua gateway luôn chậm hơn” hoặc “gọi thẳng luôn nhanh hơn”: cache hit có thể nhanh hơn, gateway gần client hơn, origin direct route có thể qua WAN, hoặc test direct đã bỏ qua một số policy xử lý đắt tiền.

### 1.4. Sơ đồ một lần gọi có thể thành nhiều lần gọi

~~~text
Client request #42
  → Edge request #42
      → Gateway upstream attempt A
          → Origin instance 1: connection reset
      → Gateway upstream attempt B
          → Origin instance 2: 200 OK
  ← Client chỉ thấy 200 OK
~~~

Nếu gateway retry đúng chính sách, **một request logic từ client có thể tạo nhiều upstream attempts**. Direct-to-origin test không nhất thiết tái hiện retry, load balancer, cache hoặc circuit breaker của production path. Muốn so sánh, cần log attempts theo từng hop.

## 2. URL, DNS và địa chỉ thật được kết nối

### 2.1. Public URL và internal URL khác nhau

Ví dụ kiến trúc:

~~~text
Public:
  https://api.example/v1/orders/42

Internal:
  https://orders.internal:8443/orders/42
~~~

Hai URL **không phải cùng một HTTP target URI**: khác host, port và path. Chúng chỉ có thể tương ứng cùng một nghiệp vụ nếu gateway có routing/rewrite contract cho phép:

~~~text
Host api.example + path /v1/orders/*
     → upstream orders.internal:8443
     → path /orders/*
~~~

Nếu direct test gọi `/v1/orders/42` trên origin nhưng gateway thực tế chuyển thành `/orders/42`, thì kết quả khác nhau chưa chứng minh gateway bug; hai đường đang gọi **hai endpoint ứng dụng khác**.

### 2.2. DNS resolution là một phần của hành trình

~~~text
Public DNS:
  api.example → edge IP / traffic management

Private DNS/service discovery:
  orders.internal → one or more origin endpoints
~~~

DNS có thể trả các địa chỉ khác nhau theo mạng, vùng địa lý, private/public split-horizon và policy. Edge còn có thể chọn backend qua service discovery thay vì chỉ dựa vào DNS. Một test “direct origin” cần ghi **địa chỉ IP thực sự được kết nối**, không chỉ hostname hiển thị.

### 2.3. Gọi bằng IP không tương đương gọi bằng hostname

~~~bash
# Gọi theo hostname đã được cấu hình:
curl -v https://api.example/health

# Thay URL thành IP sẽ thay URI host và có thể thay SNI/Host behavior:
curl -v https://203.0.113.10/health
~~~

Địa chỉ `203.0.113.10` là IP tài liệu minh họa (không phải một endpoint cần gọi). Khi dùng IP làm URL host, `Host`/`:authority` thay đổi và certificate của virtual host có thể không khớp. Do đó một lỗi `404`/`421`/TLS khi gọi IP **không chứng minh** API hostname sẽ gặp cùng lỗi.

### 2.4. Test một địa chỉ với hostname vẫn giữ nguyên

Trong **môi trường được phép và do bạn sở hữu**, có thể dùng:

~~~bash
# Chỉ minh họa: pin api.example:443 tới một IP thử nghiệm.
# Giữ URL host, HTTP Host và TLS hostname validation của api.example.
curl --resolve api.example:443:203.0.113.10 \
  https://api.example/health
~~~

`--resolve` cho curl sử dụng địa chỉ chỉ định cho hostname/port trong request. Tuy nhiên **điều đó không bảo đảm certificate của origin thử nghiệm hợp lệ cho `api.example`**, cũng không bảo đảm firewall/route cho phép direct access. Không dùng `-k`/`--insecure` như cách “sửa” test: nó bỏ qua kiểm chứng TLS identity và làm so sánh bảo mật không tương đương.

### 2.5. `--connect-to` đổi connection destination, không tự đổi URL identity

~~~bash
# Minh họa trên hạ tầng test được cấp quyền.
curl --connect-to api.example:443:origin.test.internal:8443 \
  https://api.example/health
~~~

Mục đích là kết nối tới một destination khác trong khi giữ public URL semantics do curl cung cấp, theo quy tắc của công cụ. Nó vẫn phụ thuộc DNS/TLS/certificate/route/network; không phải “bật chế độ bỏ gateway” bất kể kiến trúc. **Không thử bypass production gateway** nếu policy chỉ cho phép public ingress.

### 2.6. DNS cache và connection reuse có thể che thay đổi

HTTP clients và proxies có thể cache DNS hoặc tái sử dụng connection đã mở. Đổi DNS record không buộc mọi request kế tiếp lập tức dùng IP mới. Khi test, ghi:

- Resolved IP và nguồn DNS.
- Local/remote socket endpoints khi có.
- TLS SNI/certificate identity.
- HTTP version thực tế của connection.
- Connection mới hay đã reuse.

Không suy “DNS đã cập nhật nên mọi backend instance nhận traffic ngay” khi connection pools/TTL/service discovery còn giữ trạng thái cũ.

## 3. Host, authority, virtual hosting và route selection

### 3.1. H1 request target và Host

Public request:

~~~http
GET /v1/orders/42 HTTP/1.1
Host: api.example
Accept: application/json

~~~

Gateway chọn service dựa trên validated target/route context. Upstream H1 có thể là:

~~~http
GET /orders/42 HTTP/1.1
Host: orders.internal:8443
Accept: application/json

~~~

Điều này có thể **đúng** nếu route rewriting được cấu hình như vậy. Gọi direct tới `orders.internal` mà lại gửi `Host: api.example` có thể khiến origin virtual host từ chối, dù gateway path bình thường hoạt động.

### 3.2. H2/H3 dùng pseudo-headers

~~~text
Request inbound H2 (decoded field representation):
  :method: GET
  :scheme: https
  :authority: api.example
  :path: /v1/orders/42
  accept: application/json
~~~

Đây là mô tả logic, **không phải wire format H2/H3**. Gateway có thể tạo H1 origin-form request hoặc H2/H3 upstream request theo protocol đích. `:authority` và `Host` không được chọn tùy tiện từ các header mâu thuẫn; cần validation để tránh host confusion, cache poisoning và routing sai tenant.

### 3.3. Virtual host và TLS SNI không hoàn toàn là một thứ

Một connection TLS có **SNI** được cung cấp trong quá trình handshake; HTTP request có `Host` hoặc `:authority` xác định target authority. Certificate/connection có thể phục vụ nhiều hosts trong điều kiện phù hợp, nhưng **HTTP authority vẫn phải được kiểm tra cho mỗi request**.

Ví dụ direct route có thể fail:

~~~text
SNI = api.example
HTTP Host = orders.internal
Origin certificate chỉ hợp lệ cho orders.internal
~~~

Muốn biết thất bại ở TLS hay HTTP routing, xem TLS handshake/peer validation riêng và response status nếu có. `421 Misdirected Request` là một tín hiệu có thể xuất hiện khi server không thể phục vụ target origin trên connection hiện tại.

### 3.4. Origin cần public host để sinh absolute URLs

Ứng dụng backend có thể sinh:

~~~http
HTTP/1.1 302 Found
Location: https://orders.internal:8443/login
Content-Length: 0

~~~

Nếu response này đi ra Internet, internal host bị lộ và redirect có thể không truy cập được. Backend/gateway cần một hợp đồng đáng tin về **public scheme/host** để tạo `Location` và cookies đúng; không giải quyết bằng cách mù quáng tin `X-Forwarded-Host` do client tự gửi.

### 3.5. Route match có thể xét nhiều yếu tố

Gateway có thể match:

| Thành phần | Ví dụ |
|---|---|
| Host / authority | `api.example` |
| Path prefix | `/v1/orders/` |
| Method | `GET` vs `POST` |
| Header đã xác thực | Tenant/locale theo contract |
| Query | `include=items` |
| Version/path convention | `/v2/...` |
| Weight/experiment | Chọn backend A/B khi policy cho phép |

Direct call bỏ qua routing table này; việc chọn instance origin trực tiếp không chứng minh gateway đang chọn **cùng instance** hay **cùng API version**.

## 4. TLS, ALPN và HTTP version có thể khác ở từng chặng

### 4.1. So sánh kết nối

~~~text
Direct path:
  Client --TLS/TCP (H1 hoặc H2)--> Origin

Gateway path:
  Client --QUIC/TLS (H3)--> CDN
  CDN --TLS/TCP (H2)--> Gateway
  Gateway --TLS/TCP (H1)--> Origin
~~~

Một public HTTPS call không đảm bảo backend cũng đang dùng HTTPS; đó là quyết định architecture/security. Trong một hệ thống bảo mật, từng hop phải có xác thực peer và transport protection thích hợp, đặc biệt khi có credentials và dữ liệu riêng.

### 4.2. HTTP protocol version là **per-hop**

| Kết nối | Ví dụ version | Ai xác nhận? |
|---|---|---|
| Browser↔CDN | H3 | QUIC/ALPN/connection telemetry tại edge/client |
| CDN↔gateway | H2 | CDN outbound + gateway inbound telemetry |
| Gateway↔origin | H1 | Gateway outbound + origin inbound logs |
| Client↔origin direct | H2 hoặc H1 | Client/Origin ở direct test |

Không suy version gateway→origin từ `Via` của request client hoặc từ cờ `curl --http2` gọi public endpoint. H2 dùng HPACK/binary frames và DATA streams; H3 dùng QPACK/QUIC; H1 dùng text start-line và content framing riêng.

### 4.3. TLS termination khác TCP passthrough

Một API gateway L7 HTTP-aware có thể đọc fields, kiểm tra auth, route và phát outbound HTTP request. Một L4 load balancer **pass-through encrypted traffic** không thể tự đọc HTTP content bên trong TLS để rewrite path hoặc add headers nếu nó không thực hiện termination/decryption phù hợp.

Không gọi mọi proxy hoặc load balancer là HTTP gateway. Nếu không biết tầng hoạt động, dễ đổ nhầm lỗi TLS hoặc routing cho ứng dụng.

### 4.4. mTLS nội bộ không thay public user authentication

Gateway có thể dùng mTLS để chứng minh **gateway service identity** với origin. Điều đó không có nghĩa mọi end-user được phép thực thi tất cả API. Origin/gateway vẫn cần hợp đồng xác thực/ủy quyền user/tenant hoặc service-to-service policy phù hợp.

### 4.5. Direct TLS failure có thể xuất hiện trước HTTP

Client direct origin mà không tin origin certificate có thể báo TLS exception, **không có status `502`**. Trong đường qua gateway, gateway có thể gặp chính lỗi TLS đó trên upstream hop rồi trả một HTTP 5xx tới client (mapping tùy implementation). Hai quan sát khác nhau vì **bên phát hiện lỗi và khả năng tạo HTTP response khác nhau**.

### 4.6. H3 discovery và fallback

Public edge có thể quảng bá `Alt-Svc` hoặc được khám phá qua cơ chế phù hợp để client dùng H3/QUIC. Nếu QUIC không sẵn sàng, client có thể fallback H2/H1 theo policy. Điều này không tự thay đổi origin backend. Phân biệt “client fallback public protocol” với “gateway downgrade upstream protocol” khi đọc logs.

## 5. Gateway thay đổi request như thế nào?

### 5.1. Các bước thường gặp

~~~mermaid
flowchart TD
    A["Nhận request public"] --> B["Validate HTTP syntax, authority, headers"]
    B --> C["TLS/identity/auth/rate/WAF policy"]
    C --> D["Match route và chọn upstream"]
    D --> E["Rewrite path/authority nếu contract cho phép"]
    E --> F["Chuyển version & hop-by-hop headers"]
    F --> G["Đọc/buffer/stream request body"]
    G --> H["Gửi request upstream"]
~~~

Đây là sơ đồ **logic**, không áp đặt thứ tự nội bộ giống nhau cho mọi sản phẩm. Một số policy hoạt động theo từng chunk hoặc sau khi routing. Quan trọng là từng bước có thể **dừng request trước origin** hoặc đổi representation của request mà origin nhận.

### 5.2. Path prefix stripping

~~~text
Client:
  GET /api/v1/products/123

Gateway:
  match prefix /api
  upstream request path: /v1/products/123

Origin controller:
  GET /v1/products/{id}
~~~

Nếu direct request lại gọi `/api/v1/products/123`, origin có thể trả 404 dù gateway trả 200. Phải xem **upstream request path** của gateway, không giả định public path và app route giống nhau.

### 5.3. Query preservation và encoding

~~~text
Public:   /search?q=a%2Bb&sort=new
Upstream: /search?q=a%2Bb&sort=new
~~~

`a%2Bb` chứa dấu cộng đã percent-encode. Nếu proxy decode rồi encode lại không đúng hoặc normalize path/query không cẩn thận, downstream application có thể nhận giá trị khác. Test không chỉ so string hiển thị; cần biết parsing/encoding rule, duplicate query parameters và order có ý nghĩa ở ứng dụng không.

### 5.4. Method không được tự đổi tùy ý

~~~http
POST /v1/orders HTTP/1.1
Host: api.example
Content-Type: application/json
Content-Length: 17

{"amountCents":1}
~~~

Gateway chuyển H1→H2 hoặc rewrite path **không được tự đổi POST thành GET**. Những thay đổi method có thể xảy ra khi client follow một số redirect theo semantics riêng, nhưng đó là **một HTTP request khác**, không phải thuộc tính mặc định của gateway protocol translation.

### 5.5. Hop-by-hop fields phải được xử lý

~~~http
Connection: keep-alive, X-Debug-Hop
X-Debug-Hop: only-on-this-connection
Keep-Alive: timeout=5
~~~

Gateway phải xử lý `Connection` options và loại các fields chỉ có ý nghĩa trên hop đó khi forward; không chuyển chúng thẳng thành regular H2/H3 fields. `Authorization`, `Accept`, `Content-Type`, `Cache-Control` có thể giữ semantics end-to-end theo quy tắc/chính sách, nhưng **không nhất thiết phải copy nguyên tất cả** nếu gateway thực hiện authentication/transform có hợp đồng rõ.

### 5.6. Response cũng có thể được biến đổi

Gateway có thể:

- Thêm security/correlation headers.
- Rewrite `Location` sang public origin có chủ đích.
- Thêm hoặc bỏ headers theo policy.
- Nén/giải nén response body.
- Bật cache hoặc trả stale response khi được phép.
- Thay error body format khi nó **tự tạo** error response.

Nếu thay body, cần cập nhật `Content-Length`, `Content-Encoding`, `Vary`, validators/ETags và byte-range semantics khi liên quan. Không gửi length cũ vì chỉ đổi content mà quên metadata.

## 6. Forwarded, X-Forwarded-*, Via và ranh giới tin cậy

### 6.1. Origin trực tiếp thường thấy peer là client (hoặc NAT)

Direct call:

~~~text
Client connection → Origin
Observed peer ở origin = IP của kết nối inbound
~~~

IP mà origin thấy có thể là địa chỉ NAT/proxy mạng, không tự là địa chỉ thiết bị người dùng gốc. Với gateway path:

~~~text
Client → CDN → Gateway → Origin
Observed peer ở origin = Gateway hoặc sidecar peer
~~~

Do đó **peer IP trực tiếp tại origin khác “end-user original IP”**. Nếu ứng dụng rate-limit hay log dựa trên socket remote address mà không hiểu topology, kết quả direct và gateway có thể khác.

### 6.2. `Forwarded` theo RFC 7239

~~~http
Forwarded: for=198.51.100.77;proto=https;host=api.example
~~~

Field có thể ghi lại những thuộc tính được intermediary khai về phía trước nó. `proto=https` là scheme, **không** chứng minh HTTP/2 hay H3; `host=api.example` có thể giúp backend biết public authority khi được truyền bởi trusted ingress.

### 6.3. X-Forwarded-* là convention phổ biến

~~~http
X-Forwarded-For: 198.51.100.77
X-Forwarded-Proto: https
X-Forwarded-Host: api.example
~~~

Những tên này được nhiều hệ thống dùng nhưng **không có một thuật toán trust thống nhất cho mọi product**. Một client Internet có thể tự gửi các fields đó; edge phải strip/normalize hoặc áp trust-chain policy rõ trước khi backend dựa vào chúng.

### 6.4. `Via` không phải remote IP hay trace ID

~~~http
Via: 3 cdn-edge, 2 api-gateway
~~~

`Via` mô tả forwarding intermediaries và **received protocol** theo HTTP semantics, không tự chứng minh service identity hoặc IP origin của caller. Entries có thể dùng pseudonyms để giữ riêng tư topology; request và response có thể có Via khác thứ tự.

### 6.5. Trusted proxy chain

| Dữ liệu | Có thể dùng cho việc gì? | Điều kiện tin cậy |
|---|---|---|
| Socket peer address | Địa chỉ peer của hop hiện tại | Có transport/socket context |
| TLS client certificate | Identity của mTLS peer | Validation/authorization đúng |
| `Forwarded: for` | Thông tin prior client node | Chỉ qua proxy chain đáng tin và policy |
| `X-Forwarded-For` | Conventional prior-IP chain | Cần ingress normalization và trusted hops |
| `Via` | Thông tin forwarding/received protocol | Không phải authentication |
| `traceparent` | Correlate distributed spans | Không phải bearer token |
| `X-Request-ID` | Correlation theo convention | Validate/replace input không đáng tin |

### 6.6. Một lỗi security rất thực tế

~~~http
GET /admin HTTP/1.1
Host: api.example
X-Forwarded-For: 127.0.0.1
X-Forwarded-Host: admin.internal
X-Forwarded-Proto: https

~~~

Nếu gateway/backend tin những fields do client tự khai để cho rằng request từ localhost hoặc có quyền admin, attacker có thể vượt security boundary. **Gọi qua gateway chỉ giúp bảo vệ nếu gateway thực sự thiết lập trust policy**; việc có thêm một proxy không tự tạo ra tính xác thực.

## 7. Authentication và authorization: kiểm tra ở đâu?

### 7.1. Direct origin có thể dùng cơ chế khác public API

Ví dụ:

~~~text
Direct:
  Developer → orders.internal
  Auth: mTLS service identity / internal token

Gateway:
  Browser → api.example → gateway → orders.internal
  Auth: public OAuth/Bearer token tại gateway
  Upstream: service credential hoặc trusted principal assertion
~~~

Hai đường có thể có **hợp đồng authentication khác nhau**. Một token dùng cho public audience `api.example` không mặc nhiên được origin chấp nhận; một internal service token cũng không nên được lộ cho browser. Kết quả `401` khi gọi direct nhưng `200` qua gateway **không chứng minh gateway bỏ auth**.

### 7.2. `Authorization` và challenge `401`

~~~http
GET /v1/orders/42 HTTP/1.1
Host: api.example
Authorization: Bearer REDACTED_TOKEN

~~~

Gateway có thể xác minh token (issuer, audience, expiry, scope, signature) rồi:

1. Forward token nếu origin được phép và có hợp đồng nhận token.
2. Thay bằng service credential cho upstream theo policy.
3. Truyền principal/claims assertion thông qua kênh đáng tin, được bảo vệ và origin có validation.
4. Từ chối request trước origin nếu token invalid.

Một response minh họa:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Content-Length: 0

~~~

`401` có thể do origin hoặc gateway tạo. Cần biết **response producer** trước khi sửa mật khẩu/token. Với policy resource đã hiểu identity nhưng từ chối quyền, `403 Forbidden` có thể phù hợp, song không nên suy ranh giới 401/403 chỉ từ tên middleware.

### 7.3. `407 Proxy Authentication Required` không giống `401`

Forward proxy có thể yêu cầu `Proxy-Authorization` và trả `407`/`Proxy-Authenticate` theo HTTP semantics. Điều đó khác việc reverse API gateway kiểm tra Bearer token dành cho resource server. Không tự copy `Proxy-Authorization` qua mọi upstream hop như token đăng nhập của end user.

### 7.4. Gateway có thể thêm service identity, nhưng phải chống spoof

Ví dụ một gateway xác thực user rồi truyền:

~~~http
X-Authenticated-Subject: user-42
~~~

Đây là **header minh họa**, không phải header chuẩn có quyền tự động. Nếu client được tự gửi header này, một backend tin nó sẽ bị impersonation. Public edge phải xóa input giả, gateway chỉ phát assertion qua **connection/channel đã xác thực**, origin xác minh đúng trust boundary.

### 7.5. Security context của redirect

Nếu public API trả `307`/`308` tới một origin khác, client có thể tạo request mới giữ method/body. Không tự forward Bearer token/cookies sang hostname mới nếu không có chính sách credentials thích hợp. Việc direct endpoint được phép nhận token không có nghĩa redirect qua gateway cũng an toàn với token ấy.

### 7.6. Cách debug khác biệt auth

| Direct vs gateway | Giả thuyết cần kiểm tra |
|---|---|
| Direct `401`, gateway `200` | Gateway đã xác thực user và dùng upstream service credential |
| Direct `200`, gateway `401` | Public token thiếu/sai audience/scope hoặc gateway yêu cầu auth riêng |
| Direct `403`, gateway `200` | Policy/identity/route không giống nhau; cần xác minh, không mặc định bypass |
| Gateway `403` nhưng origin không có log | WAF/access policy có thể chặn trước upstream |
| Cùng token nhưng kết quả khác | Audience, issuer, clock skew, proxy stripping, casing/encoding, scope |

Đừng sửa bằng cách tắt auth ở gateway để “khớp direct”; mục đích của gateway có thể chính là áp security boundary cho public clients.

## 8. Rate limit, WAF, kích thước và các chính sách admission khác

### 8.1. Gateway có thể từ chối khi origin vẫn khỏe

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant O as Origin
    C->>G: POST /v1/orders
    Note over G: Rate limit / WAF / body cap
    G-->>C: 429 / 403 / 413 theo tình huống
    Note over O: Không nhận request
~~~

Direct origin call có thể thành công vì **không đi qua cùng policy gateway**. Điều này có thể là hành vi mong muốn. Nếu yêu cầu bảo mật buộc mọi external traffic qua gateway, khả năng gọi direct từ Internet chính là điểm cần kiểm soát.

### 8.2. `429 Too Many Requests`

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Length: 0

~~~

Gateway có thể áp quota theo authenticated API key, tenant, route hoặc peer source đã xác minh. Direct origin có thể không áp quota đó. `Retry-After: 30` là gợi ý delay 30 giây; **không có nghĩa mọi request, đặc biệt POST có side effects, được phép replay tự động**.

### 8.3. `413`/`414`/`431` ở các tầng

| Status | Loại giới hạn | Vì sao direct và gateway khác? |
|---|---|---|
| `413 Content Too Large` | Request content | Edge body limit 10 MiB, origin 100 MiB |
| `414 URI Too Long` | Request-target URI | Gateway route thêm prefix hoặc edge giới hạn ngắn hơn |
| `431 Request Header Fields Too Large` | Header section | Cookie/JWT/trace baggage quá lớn; H2 field size khác |
| `429 Too Many Requests` | Quota/rate | Gateway áp tenant quota, direct origin không áp |
| `503 Service Unavailable` | Service unavailable/overload | Gateway no healthy upstream/queue full hoặc origin tự trả |

Không gộp mọi tình huống “request quá lớn” thành `413`. HTTP header compression HPACK/QPACK cũng không tự loại bỏ decoded header size limits.

### 8.4. WAF inspection và body buffering

Một gateway cần quét toàn request body trước khi origin nhận có thể buffer body vào RAM/disk rồi mới forward. Khi gọi direct:

~~~text
Client → Origin: body stream bắt đầu ngay
~~~

Qua gateway:

~~~text
Client → Gateway: nhận đủ body + WAF scan
                      ↓
                 Origin nhận sau
~~~

Vì thế origin log xuất hiện muộn không nhất thiết origin bị chậm. Nhưng gateway phải có body caps, disk quota, timeout và xử lý nội dung nhạy cảm an toàn.

### 8.5. WAF có thể đổi response status và body

WAF có thể trả `403` hoặc error response đặc thù khi rule bị kích hoạt; không có bảo đảm nó dùng cùng status cho mọi loại block. Một HTML challenge/error page từ CDN thay cho JSON của origin khiến client parse lỗi dù HTTP status có thể là 4xx/5xx. Cần đo **response Content-Type/producer**, không chỉ đọc body như JSON.

### 8.6. Firewall, allowlist và mTLS ở tầng mạng

Origin internal có thể chỉ cho phép gateway IP/mTLS identity. Developer direct bị TCP refused/TLS failure trong khi public gateway hoạt động tốt. Đó có thể là thiết kế đúng, không nhất thiết lỗi origin. Không phá allowlist hoặc xuất origin ra Internet chỉ để làm direct debugging tiện hơn.

## 9. Cache/CDN: khi gateway trả response mà origin không biết

### 9.1. Hai đường với các kết quả khác nhau

~~~mermaid
flowchart TD
    C["Client GET /docs"] --> E["CDN"]
    E --> H{"Cache entry dùng được?"}
    H -->|"Fresh hit"| R["CDN trả cached response"]
    H -->|"Miss / cần validation"| G["Gateway"]
    G --> O["Origin"]
    O --> G
    G --> E
    E --> R
    R --> C
~~~

Một client nhận `200` từ cache hit trong lúc origin đang trả `503` cho requests mới **có thể là kết quả hợp lệ** theo HTTP caching rules. Cần phân biệt request đã thực sự đến origin chưa.

### 9.2. `Cache-Control`, `Vary` và representation variants

~~~http
GET /docs HTTP/1.1
Host: docs.example
Accept-Language: vi
Accept-Encoding: gzip

~~~

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Content-Encoding: gzip
Cache-Control: public, max-age=120
Vary: Accept-Language, Accept-Encoding

~~~

Cache cần xét target URI, method, freshness và các fields trong `Vary` khi chọn representation. Direct test có thể gửi headers khác browser qua gateway, nên nhận body khác **dù đều là `200`**. Không coi đây là cache poisoning khi hai request chỉ khác ngôn ngữ/encoding hợp lệ.

### 9.3. `304 Not Modified` và conditional request

~~~http
GET /docs HTTP/1.1
Host: docs.example
If-None-Match: "v42"

~~~

~~~http
HTTP/1.1 304 Not Modified
ETag: "v42"

~~~

Gateway/cache có thể validation dựa vào `ETag`, `Last-Modified` và policy. Một client có cached representation có thể hiển thị nội dung 200 logic dù network exchange là 304. Vì thế khi so direct/gateway, cần phân biệt **network status**, **cache state** và **application body**.

### 9.4. Cache hit phải xem authorization

Các response cho user/tenant riêng không được shared-cache reuse trái `Cache-Control`, HTTP caching rules và auth scope. `private`/`no-store` có ý nghĩa riêng; một CDN không được tự trả order của user A cho user B chỉ vì request URL giống nhau.

### 9.5. Stale-if-error khi upstream lỗi

Một response cacheable có thể chứa extension:

~~~http
Cache-Control: public, max-age=60, stale-if-error=300
~~~

Cache hỗ trợ và đủ điều kiện có thể dùng stale response trong cửa sổ lỗi. Browser nhận 200 dù origin đang 503 **không tự chứng minh lỗi biến mất**. Không mặc định mọi CDN hỗ trợ `stale-if-error` hoặc mọi response đều được phép cache.

### 9.6. `Age` và `Cache-Status`

`Age` theo RFC 9111 và `Cache-Status` theo RFC 9211 khi được triển khai có thể giúp nhận diện cache behavior. Tuy nhiên các response fields có thể bị intermediary thay đổi hoặc lược bỏ; **trusted CDN logs** và việc đối chiếu origin request ID mới là bằng chứng mạnh hơn một field đơn lẻ.

### 9.7. Buffering không đồng nghĩa caching

Gateway có thể buffer response để compress/quét mà **không lưu dùng cho request sau**. Ngược lại, cache hit có thể cung cấp response rất nhanh mà không đi tới origin. `Cache-Control: no-cache` không phải một lệnh chung bắt mọi proxy tắt response buffering; nó có HTTP caching semantics cụ thể.

## 10. Content negotiation, compression và response transformation

### 10.1. Client gửi các điều kiện lựa chọn representation

~~~http
GET /reports/42 HTTP/1.1
Host: api.example
Accept: application/json
Accept-Encoding: gzip, br
Accept-Language: vi

~~~

Origin có thể chọn representation dựa trên `Accept`, `Accept-Encoding` và `Accept-Language` theo hợp đồng. Khi gọi direct từ curl không có cùng headers, kết quả có thể khác về **content type, ngôn ngữ, content encoding**, thậm chí status `406` nếu không có representation acceptable theo policy.

### 10.2. Gateway có thể nén response

Direct origin:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 9

{"id":42}
~~~

Qua gateway:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept-Encoding

~~~

Trong ví dụ thứ hai, body thực phải là **gzip-encoded bytes hợp lệ** nếu header nói gzip. Vì compressed content bytes khác raw JSON, không được giữ nguyên `Content-Length: 9` nếu nó không còn đúng. Một HTTP client có thể tự decompress, nên UI vẫn hiển thị JSON giống nhau dù network bytes khác.

### 10.3. H1 chunked khác `Content-Encoding`

~~~http
Transfer-Encoding: chunked
Content-Encoding: gzip
~~~

`chunked` là HTTP/1.1 transfer framing; `gzip` là representation coding. Một gateway đổi H1→H2 sẽ **dechunk rồi gửi DATA** theo H2 nhưng vẫn có thể giữ gzip content nguyên vẹn. Không tự bỏ `Content-Encoding` khi chỉ đổi protocol version.

### 10.4. Gateway giải nén hoặc đổi charset

Nếu proxy thực sự decompress, recompress hoặc transform representation:

- `Content-Encoding` phải đúng content outbound.
- `Content-Length` phải tính lại hoặc bỏ theo protocol/framing phù hợp.
- `Content-Type`/charset phải phản ánh dữ liệu thực.
- Strong `ETag`/digest và byte-range semantics có thể phải cập nhật.
- `Vary` và shared cache behavior phải còn đúng.

Không tự cho rằng response byte-for-byte phải giống nhau mới gọi là cùng nghiệp vụ; cần so **decoded semantic content** và metadata/representation contract.

### 10.5. Nhầm lẫn thường gặp với JSON parsing

Client nhận `200` nhưng JSON parser báo unexpected token `<`. Gateway/WAF/CDN có thể đã trả **HTML error/challenge page** thay vì origin JSON hoặc client đã decode content encoding sai. Xem `Content-Type`, actual decoded body, source of response và network status; đừng quy ngay cho application JSON serializer.

### 10.6. Header name case và duplicate fields

HTTP field names không phân biệt hoa–thường; H2/H3 truyền lowercase. Một gateway có thể normalize `Content-Type` thành `content-type` mà không đổi semantics. Nhưng nó **không được tự lowercase token credentials**, tự gộp `Set-Cookie` sai hoặc diễn giải duplicate `Content-Length` mâu thuẫn tùy ý; những lỗi đó có thể dẫn đến auth failures và message desynchronization.

## 11. Request buffering và upload behavior khác nhau

### 11.1. Direct request có thể đến origin theo từng phần

~~~mermaid
sequenceDiagram
    participant C as Client
    participant O as Origin
    C->>O: POST headers + chunk A
    O->>O: Bắt đầu đọc/validate body
    C->>O: Chunk B
    C->>O: Chunk C (end)
    O-->>C: Final response
~~~

Client direct upload có thể giúp origin bắt đầu đọc byte đầu trước khi client gửi hết tệp. Nhưng streaming không phải bảo đảm của mọi framework/client: một ứng dụng cũng có thể tự buffer toàn body trước handler.

### 11.2. Qua gateway có thể buffer toàn request

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant O as Origin
    C->>G: Headers + chunk A
    C->>G: Chunk B, C ... EOF
    Note over G: Buffer body + WAF/quota/checksum
    G->>O: Bắt đầu forward request sau khi nhận đủ
    O-->>G: Response
    G-->>C: Response
~~~

Thanh upload trên browser đạt 100% **không chứng minh backend đã nhận 100%**. Nó có thể chỉ phản ánh byte progress tới public edge, chưa tính WAF/disk spooling/upstream delivery.

### 11.3. `Expect: 100-continue` và upload lớn

~~~http
POST /uploads HTTP/1.1
Host: api.example
Content-Length: 52428800
Expect: 100-continue

~~~

Một sender có thể dùng `Expect: 100-continue` để hạn chế upload thừa trong tình huống phù hợp, nhưng interim `100 Continue` **không bảo đảm final success**. Client cũng có thể bắt đầu body sau thời gian chờ theo HTTP implementation. Gateway vẫn phải áp limit/timeout, không tin một client luôn chờ 100.

### 11.4. Chunked H1 không phải resumable upload

`Transfer-Encoding: chunked` chỉ đóng khung H1 message theo từng chunk. Nó không tạo upload session ID, offset/checkpoint hay xác nhận từng phần ở application. Nếu muốn resume sau network failure, cần giao thức upload ứng dụng rõ ràng và idempotency/integrity checks.

### 11.5. `413` ở gateway nhưng không ở origin

Edge cho tối đa 20 MiB, origin cho 100 MiB. Một upload 30 MiB có thể bị edge chặn bằng `413` **trước khi origin nhận request**, dù direct origin cho phép. Cần ghi **ngưỡng của từng hop** và đại lượng được đếm (encoded/decoded bytes) — không tăng origin limit rồi mong edge thay đổi.

### 11.6. Request body được giải nén ở tầng nào?

Một compressed body nhỏ có thể bung rất lớn khi backend giải nén. Gateway có thể quét compressed hoặc decoded content theo policy; origin có decoded body cap riêng. Khác biệt direct/gateway có thể do **độ dài trước/sau decompression**, không phải chỉ khác số byte `Content-Length`.

## 12. Response buffering, SSE và streaming ở nhiều tầng

### 12.1. Origin phát sớm nhưng client nhận muộn

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant O as Origin
    C->>G: GET /events
    G->>O: GET /events
    O-->>G: Response headers + event A
    O-->>G: Event B sau 1 giây
    O-->>G: Event C sau 1 giây
    Note over G: Gom response theo policy
    G-->>C: A, B, C cùng lúc
~~~

Gọi trực tiếp origin có thể thấy event A/B/C ngay từng giây; qua gateway có thể thấy ba event đến một lượt vì **response buffering**. Tuy nhiên đây là giả thuyết, không phải kết luận chắc chắn: application flush, compression, client parser và network backpressure cũng có thể tạo hiện tượng tương tự. Đo timestamps tại **origin, gateway, edge và client**.

### 12.2. SSE với `text/event-stream`

~~~http
HTTP/1.1 200 OK
Content-Type: text/event-stream
Cache-Control: no-cache
Transfer-Encoding: chunked

~~~

Sau khi decode H1 framing, body SSE logic có thể gồm:

~~~text
event: progress
data: {"percent":25}

event: progress
data: {"percent":50}

: keepalive

~~~

SSE event boundaries không đồng nghĩa H1 chunk boundaries. `Cache-Control: no-cache` có cache semantics; nó **không tự tắt response buffering ở mọi proxy**. Gateway cần chính sách flush phù hợp với response stream.

### 12.3. gRPC streaming

gRPC tiêu chuẩn thường dùng HTTP/2; response có thể bao gồm H2 `:status: 200`, DATA chứa gRPC-framed messages và trailing metadata:

~~~text
grpc-status: 0
~~~

Gọi trực tiếp gRPC backend qua H2 có thể thành công, nhưng gọi qua gateway chuyển sang H1 không hỗ trợ gRPC streaming/trailers có thể fail hoặc mất metadata. Không suy “HTTP 200 == RPC success” nếu gRPC status/trailers chưa được xử lý; không copy raw H2 frames thành H1 response body rồi cho là translation hợp lệ.

### 12.4. WebSocket và CONNECT

H1 WebSocket dùng handshake `Upgrade`/`101 Switching Protocols`, trong khi H2/H3 có extended CONNECT khi hỗ trợ. Gateway cần tunnel/upgrade semantics thích hợp. Một direct WebSocket chạy nhưng public gateway trả `400`/`404`/`502` có thể vì route, WebSocket capability, header policy hoặc idle timeout, không phải chỉ WebSocket application code.

### 12.5. Timeout của stream cần tách rõ

| Timeout | Ý nghĩa | Direct/gateway có thể khác? |
|---|---|---|
| Time to response headers | Chờ status/headers đầu tiên | Có, do thêm queue/upstream connect |
| Time to first body/event | Chờ dữ liệu nghiệp vụ đầu | Có, do buffering/flush/compression |
| Response body idle | Khoảng không có activity được tính | Có, do mỗi hop áp riêng |
| Absolute request deadline | Tổng thời gian request | Có, gateway có timer riêng |
| Connection idle/keepalive | Quản lý connection rảnh | Có, vì pool khác nhau |

Heartbeat có thể giữ idle timeout nếu heartbeat thực sự được forward, nhưng **không vượt qua absolute deadline**. Nếu gateway đã gửi `200` và một phần body rồi upstream reset, nó không thể tự thay final status thành `504` trên cùng response; client có thể chỉ thấy incomplete/reset stream.

### 12.6. Backpressure trên đường response

~~~text
Origin tạo 10 MB/s
      ↓
Gateway nhận 10 MB/s
      ↓
Client chỉ đọc 1 MB/s
~~~

Gateway phải điều tiết producer bằng network/HTTP flow control hoặc có bounded buffers; nếu cứ gom không giới hạn, memory/disk có thể đầy. HTTP/2 flow-control windows và QUIC/H3 flow control giúp điều tiết dữ liệu theo stream/connection nhưng **không bảo đảm application event nào cũng được flush ngay**.

## 13. Connection pools, multiplexing, load balancing và health checks

### 13.1. Direct client chọn một origin; gateway có thể chọn nhiều origin instances

~~~mermaid
flowchart LR
    C["Client"] --> G["Gateway"]
    G --> A["Origin A"]
    G --> B["Origin B"]
    G --> D["Origin C"]
~~~

Một test direct tới instance A không đại diện cho gateway đang phân phối requests tới A/B/C. Nếu chỉ instance B sai config, public route có thể thất bại một phần trong khi test direct A luôn 200. Cần ghi **selected upstream instance**, không chỉ cluster name.

### 13.2. Healthy khác reachable và khác ready

Một origin có thể:

- TCP port mở nhưng HTTP handler chưa ready.
- Readiness false do DB/dependency.
- TLS certificate không khớp gateway SNI.
- Health check path được yêu cầu auth hoặc Host khác.
- Đang graceful drain và không nhận request mới.

Gateway có thể coi mọi endpoints unavailable và trả local `503`, dù bạn gọi direct health endpoint khác được 200. Phải so **health-check protocol/Host/path/credentials** và actual routing, không chỉ CPU.

### 13.3. Gateway có connection pool riêng

~~~text
Client → Gateway:
  1 HTTP/2 connection, nhiều concurrent streams

Gateway → Origin:
  10 H1 keep-alive connections (ví dụ)
~~~

H2/H3 multiplex nhiều streams; H1 persistent connection reuse nhiều requests theo thời gian, nhưng không có multiplexed streams giống H2/H3. Gateway cần quản lý queue, pool limit, active requests, per-stream flow control. Một `max_connections=10` không tương đương 10 requests/s hoặc 10 users.

### 13.4. Long-lived streams chiếm slots

SSE/gRPC streaming/WebSocket có thể giữ connection/stream slots lâu hơn unary JSON APIs. Gateway có thể áp concurrent stream quotas và graceful drain khác direct origin. Kết quả `503` ở public path có thể do queue/concurrency saturation mà origin worker CPU vẫn thấp.

### 13.5. Circuit breaker và outlier ejection

Gateway có thể tạm loại một backend khỏi pool khi health/error policy đánh giá không tốt. Nếu tất cả bị ejected hoặc circuit open, gateway có thể trả `503` không gửi request upstream. Direct call tới một instance vẫn có thể trả 200 trong cùng thời điểm; hai test đang đi qua **hai quyết định khác nhau**.

### 13.6. Load balancing và session affinity

Một ứng dụng lưu session state trong memory một instance có thể hoạt động khi gọi direct A nhưng mất session khi gateway chuyển A→B. Giải pháp bền vững là session/shared state đúng thiết kế hoặc affinity có hiểu giới hạn, **không kết luận gateway đổi Cookie ngẫu nhiên** khi chưa xem connection/user/session routing.

### 13.7. Graceful shutdown và deployment

Khi origin drain, gateway nên ngừng tạo requests mới tới endpoint tương ứng và xử lý in-flight requests trong budget. H2 `GOAWAY`, H3 GOAWAY/QUIC close hoặc H1 connection-close có semantics khác nhau. Một direct test có thể đang dùng connection cũ tới instance sắp tắt, trong khi gateway đã chọn instance mới.

## 14. Timeout và độ trễ: gateway thêm hop nhưng cũng có thể giảm latency

### 14.1. Tách các pha thay vì nhìn một con số

~~~text
Direct:
  DNS → TCP/QUIC connect → TLS → send request → origin → response

Gateway:
  DNS → client-edge TLS → edge queue/validation
      → edge-gateway connect/TLS → gateway routing/WAF
      → gateway-origin connect/TLS → origin
      → gateway response transform/cache → edge → client
~~~

Gateway path có thể thêm thời gian ở nhiều pha, nhưng **connection reuse, edge proximity, cache hit và compression** có thể giảm tổng thời gian một số requests. Không nói “cứ qua gateway là chậm hơn” một cách tuyệt đối.

### 14.2. Một timeline minh họa

~~~text
Client t=0 ms: bắt đầu public request
Edge   t=20 ms: nhận request headers
Gateway t=35 ms: nhận request
Gateway t=45 ms: chọn upstream
Origin  t=75 ms: bắt đầu xử lý
Origin  t=120 ms: response sẵn sàng
Edge    t=145 ms: có response
Client  t=170 ms: nhận response
~~~

Direct test cùng origin xử lý từ t=0 đến t=45 ms **không chứng minh gateway làm chậm 125 ms do bug**; hai test có network paths, TLS/queue, origin instance và cache conditions khác nhau. Chỉ khi đo **cùng điều kiện** và per-hop spans mới phân bổ được phần chênh lệch.

### 14.3. Timeout nào hết hạn?

| Timeout | Nơi áp | Quan sát thường gặp |
|---|---|---|
| Client connect timeout | Client→public hoặc client→origin | Local exception, có thể không có HTTP status |
| Edge request body read timeout | Edge đọc upload | Client có thể bị cắt/chặn trước origin |
| Gateway upstream connect timeout | Gateway→origin | Gateway có thể tạo 5xx theo policy |
| Gateway response-header timeout | Gateway chờ origin headers | Có thể tạo `504` nếu chưa commit |
| Response body idle timeout | Origin→gateway→edge→client | Stream reset/close sau headers |
| Absolute deadline | Một hop hoặc end-to-end | Hết hạn dù có activity |
| Pool queue timeout | Gateway chờ slot | `503`/timeout theo chính sách |

### 14.4. `408` khác `504`

`408 Request Timeout` được dùng khi server không nhận được một complete request message kịp thời theo nghĩa HTTP. `504 Gateway Timeout` nói về gateway không nhận timely response từ upstream cần thiết. Client-local timeout trước khi có HTTP response **không tự biến thành một 504 trên wire**.

### 14.5. Hậu quả của timeout ở tầng ngoài ngắn hơn tầng trong

~~~text
Client total deadline = 6 giây
Edge wait gateway = 8 giây
Gateway wait origin = 10 giây
Origin handler deadline = 12 giây
~~~

Client có thể hủy ở giây thứ 6, trong khi origin vẫn chạy. Nếu origin đã commit một POST có side effects, caller chỉ có kết quả **unknown** từ góc nhìn của nó. Cần cancellation propagation và transaction status/idempotency, không tự retry ngay.

### 14.6. Không tăng mọi timeout để “xóa 504”

Gateway queue dài, DB pool cạn hoặc backend xử lý rất chậm sẽ giữ in-flight requests lâu. Tăng upstream timeout có thể giảm một số 504 nhưng làm tăng memory/pool pressure, giảm thông lượng và làm retry storms nặng hơn. Hãy đo queue wait, connect/TLS, header wait, body idle, retries và saturation trước khi sửa.

## 15. Đọc mã lỗi và xác định response producer

### 15.1. So sánh các response producer

| Hiện tượng | Direct origin | Qua gateway |
|---|---|---|
| Backend chủ động `503` | Client thấy origin 503 | Gateway có thể forward 503 |
| Gateway không có healthy upstream | Không xảy ra trên **đường direct này** | Gateway có thể tự tạo 503 |
| Origin response malformed | Client có thể báo parse/protocol error | Gateway có thể tạo 502 trước khi commit |
| Gateway chờ origin quá hạn | Không có gateway đó trên direct path | Có thể tạo 504 |
| CDN chờ gateway quá hạn | Không có CDN đó trên direct path | CDN có thể tự tạo timeout response |
| TLS error trước HTTP | Client có thể chỉ có TLS exception | Gateway có thể map upstream TLS error thành 5xx |
| Rate limit tại gateway | Direct không chịu gateway quota | Client có thể thấy 429 |
| Cached response hợp lệ | Direct có thể không qua CDN cache | Client có thể nhận 200 từ cache |

### 15.2. `502 Bad Gateway`

Theo RFC 9110, `502` có ngữ nghĩa gateway/proxy nhận response **không hợp lệ** từ upstream khi thực hiện request. Nhiều implementations còn map một số lỗi TCP/TLS/connect/reset thành `502`, nhưng **không có bảng exception→status bắt buộc cho mọi sản phẩm**. Kiểm tra actual upstream error phase và response commit.

### 15.3. `503 Service Unavailable`

`503` có thể do origin overload/maintenance, hoặc gateway không có upstream healthy, circuit open, queue full theo policy. Origin không có request log trong trường hợp gateway local-reply `503` là điều có thể xảy ra. `Retry-After` có thể cho biết khoảng đợi phù hợp nhưng không bảo đảm retry thành công.

### 15.4. `504 Gateway Timeout`

`504` do một gateway/proxy không nhận timely upstream response. Nếu CDN chờ gateway 5 giây còn gateway chờ origin 10 giây, CDN có thể hết hạn trước. Cần xác định **proxy nào phát 504**, không tự đặt mọi lỗi tại origin.

### 15.5. Response đã commit thì không thể đổi status ngược

Nếu gateway đã gửi final `200 OK` và một phần body cho client, upstream connection reset không cho phép gateway tự phát một `502` mới thay `200` trên cùng exchange. H1 có thể close connection; H2/H3 có thể reset stream. Client có thể chỉ thấy **incomplete body/stream error**, không phải một final HTTP 502.

### 15.6. Không chỉ đọc `Server`/`Via`

`Server: edge-proxy` hoặc `Via: 2 edge` không tự chứng minh edge là **response producer**; intermediary có thể thay header/trang lỗi khi forward. Trusted logs cần có `upstream_status`, `downstream_status`, `response_source`, `error_phase` và số attempts, chứ không chỉ final status.

### 15.7. Status khác với lỗi network

Client gọi origin IP trực tiếp nhận certificate error **không phải `502`** nếu không có HTTP response. Client gọi public gateway nhận 502 vì gateway upstream TLS validation fail là một exchange HTTP có error response. Số “502” ở tầng gateway không chứng minh client-facing TLS hỏng.

## 16. Retries, failover, redirect và kết quả nghiệp vụ

### 16.1. Gateway có thể retry khi direct test không retry

~~~text
Direct:
  Client → Origin A → timeout (1 attempt)

Gateway:
  Client → Gateway
       → Origin A → timeout
       → Origin B → 200, nếu policy cho phép
~~~

Client có thể thấy direct fail và gateway success vì retry/failover. Nhưng không dùng ví dụ này làm cớ retry mọi `POST`: phải xét method semantics và idempotency contract.

### 16.2. GET và POST có rủi ro khác nhau

`GET` là safe/idempotent theo HTTP semantics (khi ứng dụng tuân thủ), nên một số transient retries có thể phù hợp. `POST /payments` có thể đã commit dù response mất:

~~~text
t=0  Gateway forward POST
t=1  Origin commit payment
t=3  Gateway timeout, client nhận 504
t=4  Origin response đến quá muộn
~~~

Nếu gateway hoặc client phát lại POST mà không có idempotency key/deduplication, có nguy cơ duplicate charge. Buffering toàn request body chỉ giúp gateway **có bytes để gửi lại**, không cấp quyền nghiệp vụ để retry.

### 16.3. Timeout không chứng minh backend rollback

Client hủy connection hoặc gateway trả 504 không tự dừng một database transaction đã commit. Thiết kế cần:

1. Idempotency key và deduplication tại origin.
2. Transaction/order status lookup.
3. Bounded retries, backoff/jitter, remaining deadline.
4. Correlation giữa original request và attempts.
5. Cancellation propagation có kiểm soát; không hứa rollback nếu contract không hỗ trợ.

### 16.4. Redirect là request mới

~~~http
HTTP/1.1 307 Temporary Redirect
Location: https://api.example/v2/orders
Content-Length: 0

~~~

Khi client follow, nó tạo **request mới** có thể dùng DNS/host/TLS/protocol/route khác. `307`/`308` giữ method semantics khi follow; body replayability và credential scope cần kiểm tra. Nếu direct origin không redirect nhưng gateway trả redirect, so sánh phải ghi **redirect chain**, không chỉ final URL.

### 16.5. Retry và cache có thể tương tác

Một CDN cache hit có thể không gọi origin, trong khi cache miss gateway thực hiện nhiều attempts. Đừng dùng số GET mà origin nhận làm số request users đã gửi. Có thể cần log cache hit/miss cùng attempt count để hiểu tải và kết quả.

### 16.6. Retry storm

Nếu HTTP client, CDN và gateway đều retry nhiều lần do timeout, một yêu cầu của user có thể thành nhiều upstream attempts. Cần thống nhất retry ownership/budget và tránh nhân traffic khi backend đang overload, đặc biệt khi một số requests streaming/long-lived và connections đang bão hòa.

## 17. Trình duyệt, CORS, cookie và an toàn của đường direct

### 17.1. CORS là kiểm soát của browser, không phải lỗi mọi HTTP client

Một frontend ở `https://app.example` gọi API `https://api.example` là **cross-origin** vì origin trên web được xác định bởi scheme, host và port. Browser có thể áp Cross-Origin Resource Sharing (CORS). Một công cụ như curl không tuân thủ browser CORS enforcement, nên:

~~~text
curl direct origin: HTTP 200 + JSON
Browser qua gateway: fetch rejected by CORS
~~~

không có nghĩa gateway hoặc origin chắc chắn trả HTTP 5xx. Browser có thể nhận một response HTTP nhưng **JavaScript không được truy cập nội dung** do CORS policy.

### 17.2. Preflight OPTIONS là request thật, không phải API POST đã chạy

Một request với headers/method không thuộc nhóm đơn giản theo CORS có thể có preflight:

~~~http
OPTIONS /v1/orders HTTP/1.1
Host: api.example
Origin: https://app.example
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization, content-type

~~~

Một preflight response hợp lệ theo cấu hình có thể chứa:

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example
Access-Control-Allow-Methods: GET, POST, OPTIONS
Access-Control-Allow-Headers: authorization, content-type
Vary: Origin

~~~

Nếu gateway chặn OPTIONS hoặc route không đúng, browser có thể **không gửi POST thực tế**. Origin không có POST log trong tình huống này là bình thường. Chẩn đoán phải đọc **network preflight exchange**, không chỉ application POST handler logs.

### 17.3. Credentials và wildcard origin

Khi browser gửi credentialed cross-origin requests theo CORS, response cần policy chính xác, gồm `Access-Control-Allow-Credentials` khi phù hợp và origin được phép; `Access-Control-Allow-Origin: *` **không tương thích** với credentialed access trong các điều kiện CORS tương ứng. Không tự thêm headers “cho mọi origin” ở gateway để sửa lỗi trước mắt nếu API có dữ liệu riêng tư.

### 17.4. Cookie scope thay đổi khi URL host khác

Cookie được browser quản lý theo domain/path, `Secure`, `SameSite` và các thuộc tính khác. Một cookie cho `api.example` không mặc nhiên được gửi khi request direct `orders.internal`. Ngược lại, backend qua gateway có thể phát:

~~~http
Set-Cookie: sid=REDACTED; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Gateway/public scheme cần được hiểu đúng. Nếu backend dựa vào internal `http` scheme để tạo cookie thiếu `Secure` hoặc redirect sang internal URL, browser có thể biểu hiện khác curl direct. Cần xem actual `Set-Cookie`, request cookie và public origin, không chỉ status.

### 17.5. Redirect, cookie và URL normalization

Một gateway có thể rewrite `Location` để giữ user ở public host; client có thể follow redirect và gửi cookie theo target mới. Direct origin path không phải cùng redirect chain. Khi so, ghi **cả intermediate 3xx statuses** thay vì chỉ final `200`, và tránh để credentials bị gửi sang host lạ.

### 17.6. Gateway có thể là security boundary bắt buộc

Một backend có thể được thiết kế **không phơi ra Internet**. Public gateway cung cấp authentication, rate limiting, WAF, audit và routing. Cố “chứng minh direct nhanh hơn” bằng cách mở firewall hoặc tắt gateway sẽ tạo nguy cơ bypass:

- Không còn kiểm tra access token/public policy.
- Mất rate limit và WAF.
- Có thể nhận internal-only API.
- Mất audit/correlation.
- Không có DDoS controls tại edge.

Chỉ thực hiện direct tests trên **môi trường được phép**, không thay security controls production để lấy một số liệu hiệu năng.

### 17.7. SSRF và Host confusion khi proxy bị cấu hình sai

Nếu gateway cho caller tự chỉ định upstream host qua query/header mà không allowlist, attacker có thể cố biến gateway thành HTTP client tới dịch vụ nội bộ không được phép. Một gateway public phải có route allowlist, validation target URI/authority, trusted proxy metadata và kiểm soát redirects đến địa chỉ nhạy cảm khi thực hiện server-side fetch.

### 17.8. SameSite và CORS là hai cơ chế khác nhau

`SameSite` giúp hạn chế tình huống browser gửi cookie qua site boundaries; CORS quyết định khi nào browser cho JavaScript cross-origin truy cập response (và khi nào cần preflight). **Bật CORS không tự cho browser gửi mọi cookie**, và `SameSite=None; Secure` không tự cấp quyền JavaScript đọc response cross-origin. Khi so direct/gateway, cần xét cả hai độc lập.

### 17.9. Lỗi không có HTTP status

Browser console báo “CORS error”, “mixed content”, TLS certificate invalid hoặc DNS failure có thể khiến request không có final HTTP status usable bởi ứng dụng. Không ghi chúng thành `502` nếu server không hề phát status đó. Dùng network inspector và trusted edge logs để biết **HTTP request đã đi xa tới đâu**.

## 18. Quy trình chẩn đoán hai đường gọi và ví dụ Java 11

### 18.1. Nguyên tắc so sánh công bằng

Trước khi kết luận direct khác gateway, hãy cố gắng giữ giống nhau những gì **cần giống theo hợp đồng**:

| Cần so | Lý do |
|---|---|
| Method và target resource logic | Tránh GET/POST hoặc path khác nhau |
| Query, content bytes và Content-Type | Backend có thể xử lý payload khác |
| Authorization context / principal | Gateway có thể dùng upstream service credential |
| Accept / Accept-Encoding / Accept-Language | Tránh so representation variants |
| Cache conditions và validators | Đừng so cache hit với origin miss |
| Redirect follow policy | Final status có thể che các 3xx |
| DNS/IP, TLS/SNI, HTTP version | Phân biệt protocol/network differences |
| Origin instance và route | Direct A khác gateway B |
| Concurrency/load và thời điểm test | Tránh tải hệ thống không tương đương |
| Timeout và retry budgets | Một bên có retry, một bên chỉ một attempt |
| Response headers/body/trailers | Không chỉ xem status |

**Không phải mọi field nhất thiết có thể giống nhau**; ví dụ public token và internal mTLS identity có thể khác có chủ đích. Khi không thể giữ tương đương, ghi rõ khác biệt đó là một biến trong thí nghiệm.

### 18.2. Cây quyết định để tìm nơi khác biệt

~~~mermaid
flowchart TD
    A["Direct khác gateway"] --> B{"Có actual HTTP status ở cả hai đường?"}
    B -->|"Không"| N["DNS/TCP/TLS/QUIC/client CORS/local error"]
    B -->|"Có"| C{"Gateway có forward request tới origin?"}
    C -->|"Không"| D["Auth, WAF, quota, cache, route, health, queue"]
    C -->|"Có"| E{"Origin nhận cùng method/target/body?"}
    E -->|"Không"| F["Rewrite, Host, encoding, body buffering"]
    E -->|"Có"| G{"Origin response giống về semantics?"}
    G -->|"Không"| H["Instance, auth context, state, negotiation, timing"]
    G -->|"Có"| I["Gateway/cache/response transform/streaming/timeout"]
~~~

Đây là **quy trình suy luận**, không chứng minh mọi khác biệt sẽ có đúng một nguyên nhân. Có thể đồng thời có route rewrite, cache hit và timeout khác nhau. Hãy dùng log/traces theo từng hop.

### 18.3. Các log/metrics cần có ở từng phía

~~~text
request_id=req-example-42
public_method=GET
public_target=https://api.example/v1/orders/42
edge_cache=miss
gateway_route=orders-v1
gateway_received_http_version=2
gateway_upstream_http_version=1.1
gateway_upstream_authority=orders.internal:8443
gateway_upstream_path=/orders/42
gateway_selected_origin=orders-a
gateway_upstream_attempts=1
gateway_upstream_status=200
gateway_downstream_status=200
gateway_response_source=origin
origin_request_id=req-example-42
~~~

Đây là **log minh họa**, không phải một schema có sẵn. Một system thực có thể không lưu đủ các trường; khi thiếu bằng chứng hãy ghi **unknown**. Tránh log raw bearer tokens/cookies, confidential query params và request bodies có PII.

### 18.4. Phân tích bốn hướng byte

~~~text
Client --request--> Gateway --request--> Origin
               A nhận       B gửi

Client <--response-- Gateway <--response-- Origin
               D gửi        C nhận
~~~

Nếu A tăng nhưng B chưa bắt đầu, kiểm tra request buffering/WAF/pool/route. Nếu C tăng nhưng D đứng yên, kiểm tra response buffering/compression/downstream slow-client backpressure. Nếu request không đi upstream vì **cache hit**, B và C có thể không tồn tại hợp lệ. Đừng kết luận lỗi từ một counter mà không xét policy.

### 18.5. Lệnh kiểm thử an toàn, không thực thi trong bài

Các lệnh chỉ là ví dụ cho **endpoint/môi trường mà người vận hành được cấp quyền**:

~~~bash
# Public route, ghi HTTP headers và HTTP version.
curl -v https://api.example/v1/orders/42

# Gọi origin internal trực tiếp khi được phép, với đúng target của backend.
curl -v https://orders.internal:8443/orders/42

# So thời gian kết nối, byte đầu và toàn request của public route.
curl -sS -o /dev/null \
  -w 'code=%{http_code} version=%{http_version} connect=%{time_connect} tls=%{time_appconnect} first=%{time_starttransfer} total=%{time_total}\n' \
  https://api.example/health

# Test public protocol mà client có thể chọn.
curl --http1.1 -v https://api.example/health
curl --http2 -v https://api.example/health

# Chỉ khi bản curl và hạ tầng hỗ trợ HTTP/3.
curl --http3 -v https://api.example/health

# SSE: -N chỉ tắt buffering stdout của curl, không tắt proxy buffer.
curl -N https://api.example/events
~~~

Lưu ý: `curl -v` có thể in request/response headers chứa secrets nếu đưa token vào lệnh. Hãy che dữ liệu nhạy cảm trong logs/terminal capture. `curl --http2` chỉ nói về **client→public endpoint**, không ép gateway→origin dùng H2. Với stream không kết thúc, duration tổng chỉ có khi dừng test.

### 18.6. Java 11: mô phỏng direct vs gateway trong bộ nhớ

Mục tiêu ví dụ là cho thấy **same logical resource** có thể cho status khác do **auth, route và gateway admission**, ngay cả khi origin behavior không đổi. Code **không mở socket, không sử dụng HttpClient.send, không chạy network hoặc HTTP parser thật**. Các request/response là objects giả lập; các status là kết quả *policy demo* chứ không phải đo hệ thống thật.

~~~java
import java.util.Objects;

public final class DirectVsGatewayDemo {
    static final class Request {
        final String method;
        final String host;
        final String path;
        final String bearer;

        Request(String method, String host, String path, String bearer) {
            this.method = method;
            this.host = host;
            this.path = path;
            this.bearer = bearer;
        }
    }

    static final class Response {
        final int status;
        final String producer;
        final String body;
        final String upstreamPath;

        Response(int status, String producer, String body,
                 String upstreamPath) {
            this.status = status;
            this.producer = producer;
            this.body = body;
            this.upstreamPath = upstreamPath;
        }

        @Override
        public String toString() {
            return "status=" + status + " producer=" + producer
                + " upstreamPath=" + upstreamPath + " body=" + body;
        }
    }

    // Mô phỏng origin chỉ biết internal host và app path.
    static Response origin(Request r) {
        if (!Objects.equals(r.host, "orders.internal")) {
            return new Response(400, "origin", "invalid host", r.path);
        }
        if (!Objects.equals(r.method, "GET")) {
            return new Response(405, "origin", "method not allowed", r.path);
        }
        if (Objects.equals(r.path, "/orders/42")) {
            return new Response(200, "origin", "{\"id\":42}", r.path);
        }
        return new Response(404, "origin", "not found", r.path);
    }

    // Gateway ở đây chỉ nhận public Host api.example và GET.
    static Response gateway(Request publicRequest,
                            boolean quotaExceeded,
                            boolean noHealthyUpstream) {
        if (!Objects.equals(publicRequest.host, "api.example")) {
            return new Response(
                400, "gateway", "invalid public host", "not forwarded");
        }
        if (!Objects.equals(publicRequest.bearer, "demo-token")) {
            return new Response(
                401, "gateway", "public auth required", "not forwarded");
        }
        if (quotaExceeded) {
            return new Response(
                429, "gateway", "demo rate limit", "not forwarded");
        }
        if (noHealthyUpstream) {
            return new Response(
                503, "gateway", "no healthy origin", "not forwarded");
        }
        if (!publicRequest.path.startsWith("/v1/orders/")) {
            return new Response(
                404, "gateway", "no route", "not forwarded");
        }

        // Route rewrite /v1/orders/* -> /orders/*.
        String internalPath = publicRequest.path.substring(3);
        Request upstream = new Request(
            publicRequest.method, "orders.internal",
            internalPath, null);

        // Proxy forwards a response created by origin.
        return origin(upstream);
    }

    public static void main(String[] args) {
        Request direct = new Request(
            "GET", "orders.internal", "/orders/42", null);
        Request throughGateway = new Request(
            "GET", "api.example", "/v1/orders/42", "demo-token");

        System.out.println(origin(direct));
        // status=200 producer=origin upstreamPath=/orders/42 ...

        System.out.println(
            gateway(throughGateway, false, false));
        // status=200 producer=origin upstreamPath=/orders/42 ...

        System.out.println(gateway(new Request(
            "GET", "api.example", "/v1/orders/42", null),
            false, false));
        // status=401 producer=gateway; origin chưa được gọi

        System.out.println(
            gateway(throughGateway, true, false));
        // status=429 producer=gateway; origin chưa được gọi

        System.out.println(
            gateway(throughGateway, false, true));
        // status=503 producer=gateway; origin chưa được gọi

        System.out.println(origin(new Request(
            "GET", "orders.internal", "/v1/orders/42", null)));
        // status=404 producer=origin; direct path khác upstream path
    }
}
~~~

### 18.7. Diễn giải những kết quả mô phỏng

| Case | Đường đi | Status | Response producer | Origin có nhận request? |
|---|---|---|---|---|
| Direct đúng internal path | Direct | 200 | origin | Có |
| Gateway token hợp lệ | Qua gateway với rewrite | 200 | origin | Có |
| Thiếu public token | Qua gateway | 401 | gateway | Không |
| Vượt quota | Qua gateway | 429 | gateway | Không |
| Gateway no healthy upstream | Qua gateway | 503 | gateway | Không |
| Direct dùng nhầm public prefix | Direct | 404 | origin | Có, nhưng sai app path |

**Điểm rút ra:** Chênh lệch direct/gateway có thể đến từ một bước **trước** khi origin controller chạy. Và cùng 200 không chứng minh gateway không làm gì: nó đã authenticate, route, rewrite host/path và có thể đã chọn upstream.

### 18.8. Những điều demo cố ý không làm

- Không mô phỏng HTTP/1.1 start-line, H2/H3 pseudo-headers/framing hoặc QUIC.
- Không có TLS, mTLS, DNS, ALPN/SNI, IP, auth token validation thật.
- Không có cache, retries, body buffering, compression hoặc response streaming.
- Không áp CORS/browser cookie behavior, WAF rules hoặc rate limit theo thời gian.
- Không có timeout, concurrency/connection pools, circuit breakers hoặc transactions.
- Không có HTTP error body/content negotiation đầy đủ; các status chỉ để minh họa logic.
- Không thay thế test production qua ingress được phép và không cấp quyền bỏ qua gateway.

Để triển khai thật phải dùng một HTTP server/proxy framework đã được kiểm chứng, kiểm soát security boundaries và quan sát cả upstream/downstream connections. Mô phỏng này dạy **sự khác nhau giữa route/application behavior và gateway policy**, không cung cấp gateway có thể đưa vào vận hành.

## 19. Bài tập tình huống có lời giải

### Bài A — Cùng API nhưng hai đường khác nhau

~~~text
Public:   https://api.example/v1/orders/42
Internal: https://orders.internal:8443/orders/42
~~~

Gateway strip prefix `/v1` và route tới internal service.

**Hỏi:** Gọi direct `/v1/orders/42` rồi nhận 404 có chứng minh gateway làm sai không?

**Lời giải:** Không. Backend controller có thể chỉ đăng ký `/orders/42`. Direct test đang gọi path không tương đương route mà gateway thực sự forward. Cần xem upstream path trong gateway log và gọi **đúng internal path** trong môi trường được phép.

### Bài B — Một URL dùng HTTPS nhưng không biết version

Browser gọi `https://api.example/orders`.

**Hỏi:** Có thể suy gateway→origin dùng H2 vì browser mở HTTPS không?

**Lời giải:** Không. Scheme HTTPS không xác định phiên bản của từng hop. Browser–CDN có thể H3, CDN–gateway H2, gateway–origin H1; cần TLS/ALPN/HTTP connection telemetry riêng.

### Bài C — Direct gọi IP bị lỗi certificate

Client gọi `https://203.0.113.10/health` bị TLS hostname mismatch, nhưng `https://api.example/health` thành công.

**Lời giải:** IP trong URL có thể đổi hostname dùng cho certificate validation/SNI và HTTP authority. Không suy API bị hỏng. Khi được phép, dùng phép thử giữ nguyên hostname/authority như `curl --resolve`, đồng thời **giữ TLS validation bật**.

### Bài D — Host public khác Host nội bộ

Gateway nhận `Host: api.example` rồi gửi upstream H1 `Host: orders.internal:8443` theo route contract.

**Hỏi:** Đây có nhất thiết là lỗi HTTP không?

**Lời giải:** Không. Reverse proxy có thể rewrite target authority outbound theo cấu hình; public origin và upstream service có các hosts khác nhau. Cần validate cả hai authority và không cho client tự chỉ định internal host.

### Bài E — Direct 401, gateway 200

Origin yêu cầu service-to-service mTLS identity. Gateway xác thực user Bearer token rồi gọi origin với service identity. Một developer direct bằng token public bị 401; public route trả 200.

**Lời giải:** Có thể đúng: public auth và upstream service auth là hai hợp đồng. Không tự kết luận gateway bỏ qua auth. Xem audit/credential flow, issuer/audience, gateway decision và origin peer identity.

### Bài F — Gateway 401, origin direct 200

Gateway từ chối vì thiếu Bearer token; developer được phép gọi health/test endpoint direct và nhận 200.

**Lời giải:** Gateway có thể là public security boundary, nên từ chối trước khi forward. Direct endpoint public hay internal có thể có policy khác. Không tắt gateway auth để cố làm hai đường cho cùng status.

### Bài G — Gateway 403 nhưng origin không có log

Browser gửi request với payload bị WAF policy chặn. Gateway/edge phát 403.

**Lời giải:** Không có origin log là hợp lý nếu request bị chặn trước upstream. Đọc WAF rule ID, safe audit log, response source và route. Không mặc định origin trả 403 hoặc “mất request do mạng”.

### Bài H — Direct upload 30 MiB thành công, gateway 413

Origin cho tối đa 100 MiB body; edge cho tối đa 20 MiB.

**Lời giải:** Edge có thể phát `413 Content Too Large` vì 30 MiB vượt 20 MiB, dù origin chấp nhận direct. Thống nhất upload contract/limits theo route; tăng origin limit không làm edge tự đổi.

### Bài I — Direct 200, gateway 429

Caller đã gửi vượt quota 100 requests/phút tới public gateway nhưng chỉ test direct một request.

**Lời giải:** `429 Too Many Requests` ở gateway có thể đúng do quota/rate. Direct test không chịu cùng policy. Kiểm tra authenticated quota key và `Retry-After` nếu có; không dùng spoofed `X-Forwarded-For` làm key.

### Bài J — Origin direct 200, gateway 503

Gateway đang không có healthy upstream vì readiness của các instances false, còn developer direct instance A và nhận 200.

**Lời giải:** Gateway có thể tự phát `503 Service Unavailable` theo policy khi không có backend selectable. Direct health/test không đảm bảo **gateway readiness check** đang dùng cùng scheme, path, Host, credentials hoặc port.

### Bài K — Nhiều origin instances

Gateway phân traffic tới A/B/C; A và C trả 200, B luôn trả 500. Developer direct A thấy 200.

**Lời giải:** Direct test A không đại diện cluster. Phải thu logs selected_upstream_instance, attempts, load-balancer weights, version/config từng instance. Nếu gateway retry thành công có thể che lỗi B; cần attempt-level metrics.

### Bài L — Gateway 200, origin không có log hiện tại

CDN có fresh cache entry của một GET public và trả response hợp lệ.

**Lời giải:** Cache hit là giải thích hợp lý. Kiểm tra CDN cache status, `Age`/`Cache-Status` khi có, `Cache-Control`, `Vary`, cache key và authorization. Không kết luận log pipeline origin hỏng chỉ từ một hit.

### Bài M — Direct nhận tiếng Anh, gateway nhận tiếng Việt

Direct curl không khai `Accept-Language`; browser qua gateway gửi `Accept-Language: vi`. Origin hỗ trợ cả hai representation.

**Lời giải:** Content negotiation có thể chọn khác. So cùng request headers/target, kiểm tra `Content-Language` và `Vary: Accept-Language`. Không kết luận gateway tự dịch văn bản nếu chưa biết origin selection behavior.

### Bài N — Response có gzip qua gateway

Origin direct trả JSON `{"id":42}` với `Content-Length: 9`. Gateway nén body gzip rồi trả `Content-Encoding: gzip`.

**Lời giải:** Đây có thể là transform hợp lệ. Compressed body không dài 9 byte nên gateway phải cập nhật `Content-Length` nếu gửi field ấy, hoặc dùng framing phù hợp khi chưa biết trước. Client có thể auto-decompress và hiển thị JSON y hệt.

### Bài O — Upload xong nhưng backend chưa bắt đầu

Client upload 100 MiB xong tới edge; origin chỉ nhận request sau khi WAF scan đầy đủ.

**Lời giải:** Có thể là request buffering. “Upload 100% tại client” không chứng minh origin đã nhận body. Đo bytes received at edge, upstream-forward start, temp storage/WAF time và origin first byte timestamp.

### Bài P — SSE event bị gom

Direct `GET /events` cho từng SSE event mỗi giây; qua gateway ba event đến cùng lúc sau ba giây.

**Lời giải:** Kiểm tra response buffering, flush, compression, client-side reader và từng hop. `Cache-Control: no-cache` không tự tắt buffering. Dùng per-event timestamps, không chỉ status `200`.

### Bài Q — gRPC HTTP 200 nhưng lỗi RPC

Qua gateway, client thấy HTTP/2 `:status: 200` nhưng `grpc-status` là mã lỗi; direct gRPC thành công.

**Lời giải:** HTTP status không thay thế gRPC status. Kiểm tra H2 support, trailers, deadline, message framing và gateway translation. Nếu một hop H1 không hỗ trợ gRPC contract, cần routing/protocol-aware gateway phù hợp.

### Bài R — WebSocket direct chạy, public gateway lỗi

Origin H1 chấp nhận `Upgrade: websocket`/`101`; public gateway trên H2 không hỗ trợ WebSocket extended CONNECT.

**Lời giải:** Đây có thể là thiếu capability/routing của gateway, không phải lỗi WebSocket handler. H2/H3 WebSocket cần cơ chế extended CONNECT phù hợp khi hỗ trợ; không copy nguyên H1 `Connection: Upgrade` sang H2.

### Bài S — Browser CORS error, curl direct 200

Frontend `https://app.example` gọi `https://api.example` có preflight `OPTIONS`, gateway không route OPTIONS.

**Lời giải:** Browser có thể không gửi POST thực nếu preflight fail. Curl không áp browser CORS policy. Kiểm tra `Origin`, `Access-Control-Request-Method`, gateway OPTIONS route và response CORS headers; không gán lỗi thành origin 500 nếu origin không nhận request.

### Bài T — Cookie không đến direct origin

Browser có cookie `Domain=api.example`; test direct dùng `orders.internal`.

**Lời giải:** Cookie scope theo domain/path, `Secure`, `SameSite` và browser rules. Cookie cho public host không mặc nhiên được gửi tới internal host. Hai test không cùng authentication context, nên status/body có thể khác.

### Bài U — Spoofed Forwarded header

Client public tự gửi:

~~~http
X-Forwarded-For: 127.0.0.1
X-Forwarded-Host: admin.internal
~~~

Backend dùng chúng để bypass auth và chọn admin route.

**Lời giải:** Đó là lỗi trust boundary. Trusted edge phải strip/normalize fields từ nguồn không tin và origin chỉ tin metadata từ mTLS/authenticated proxy peers theo hợp đồng. Peer socket address khác client-supplied prior-IP claim.

### Bài V — Gateway 504 sau POST đã commit

Gateway đã forward `POST /payments`, origin commit thanh toán rồi response về chậm, gateway trả `504`.

**Lời giải:** `504` không chứng minh chưa thanh toán. Caller cần tra cứu transaction theo ID/idempotency key, không auto-retry tạo duplicate charge. Bounded retries và remaining deadline vẫn quan trọng.

### Bài W — Direct TLS exception, gateway 502

Direct client không tin certificate của origin nên không nhận HTTP status. Gateway cũng không xác minh được upstream certificate nhưng trả HTTP `502` cho public client theo policy.

**Lời giải:** Hai triệu chứng khác nhau là hợp lý: direct lỗi trước HTTP; gateway nhận HTTP public request rồi ánh xạ upstream TLS error thành HTTP 5xx. Kiểm tra upstream TLS SNI, SAN/trust và peer identity; không tắt TLS verification để làm cả hai đường “pass”.

### Bài X — Phân tích tổng hợp

Hệ thống giả định:

~~~text
Public browser → CDN → Gateway → Origin A/B
  Public URL: https://api.example/v1/orders/42
  Gateway rewrite: /v1/orders/* → /orders/*
  Gateway requires public bearer token
  Edge max request body: 20 MiB
  CDN caches eligible public GET responses
  Origin direct URL: https://orders.internal:8443/orders/42
~~~

Tình huống:

1. Developer direct `/v1/orders/42` nhận 404.
2. Browser thiếu token qua gateway nhận 401, origin không có request log.
3. Một GET public cacheable đã được cache hit, client nhận 200, origin không có request log mới.
4. Upload 30 MiB qua edge nhận 413, direct origin cho 100 MiB.
5. Một POST đã tới origin, commit xong nhưng client nhận 504.

**Lời giải:**

1. Direct đang gọi **sai internal path**; phải thử `/orders/42` khi được phép.
2. Gateway có thể tạo `401` trước upstream; đây là public auth boundary.
3. CDN cache hit có thể giải thích origin không có log; xác minh cache semantics và dữ liệu không riêng tư.
4. 20 MiB edge cap chặn trước origin; sửa đúng tầng/chính sách chứ không chỉ tăng origin cap.
5. Client không thể suy outcome từ 504; cần idempotency/transaction status lookup, không replay POST vô điều kiện.

**Bài học:** Muốn so direct và gateway, phải đối chiếu **HTTP target và request semantics, identity, route, policy, cache state, upstream attempts và response producer**. Hai lời gọi “cùng API” không tự tương đương chỉ vì tên nghiệp vụ giống nhau.

## 20. Checklist thực hành, kết luận và nguồn tham khảo

### 20.1. Checklist cho developer khi kiểm thử direct vs gateway

1. **Viết rõ hai đường đi** trên sơ đồ: public URL, gateway, selected upstream service, internal URL.
2. Xác định **đường direct có được phép không**; không bypass production firewall, mTLS, WAF hoặc public authentication chỉ để debug.
3. Ghi public và upstream **method, target path/query, Host/`:authority`, scheme**; đừng giả định rewrite không tồn tại.
4. Ghi DNS-resolved address, TLS peer/certificate/SNI, ALPN/QUIC và HTTP version của **từng** kết nối.
5. So sánh identity/auth context: end-user token, service credentials, mTLS principal, cookie và scope.
6. So `Accept`, `Accept-Encoding`, `Accept-Language`, `Content-Type` và payload bytes.
7. Kiểm tra gateway admission/WAF/quotas/body/header size policy trước khi truy vấn application logs.
8. Phân biệt **cache hit/miss/validation**, freshness/`Vary`/private response và origin attempts.
9. Đo request bytes received/forwarded và response bytes received/sent trên từng hop khi có buffering/streaming.
10. Ghi connect/TLS, queue, response-header timeout, body-idle timeout và total deadline riêng.
11. Với 5xx, xác định **response producer, upstream_status, downstream_status, attempt_count, error_phase**.
12. Với browser, kiểm tra CORS preflight, cookies, `SameSite`, `Secure`, redirect chain và local network/TLS errors.
13. Với SSE/gRPC/WebSocket, đo time to first event/message, trailers/stream status và connection resets.
14. Không auto-retry POST gây side effects nếu transaction outcome chưa rõ; dùng idempotency key/status lookup.
15. Kết luận bằng bằng chứng về **sự khác biệt cụ thể ở bước nào** thay vì “gateway chậm/hỏng” chung chung.

### 20.2. Checklist cho người vận hành gateway/CDN

1. Công bố rõ public API routes, internal destination và prefix rewriting conventions.
2. Xác thực `Host`/`:authority`/SNI, tránh user-supplied upstream target và open proxy/SSRF.
3. Strip/normalize `Forwarded`, `X-Forwarded-*`, client identity assertions từ nguồn không tin; bảo vệ upstream bằng mTLS/service identity thích hợp.
4. Phân biệt public token authentication với backend authorization, không tin header “đã đăng nhập” giả.
5. Áp WAF, rate limits và byte quotas theo tenant/route với counters và lý do từ chối có thể theo dõi.
6. Hỗ trợ các HTTP versions/ALPN/QUIC cần thiết; xử lý H1 chunked, H2/H3 DATA, hop-by-hop fields, trailers và stream lifecycle đúng.
7. Cấu hình request và response buffering **theo route**, không áp full buffering cho mọi SSE/gRPC/WebSocket.
8. Giới hạn memory/disk buffers, connection pools, active streams, queues, body read deadlines và downstream slow clients.
9. Đồng bộ gateway/origin readiness/health checks, timeouts, retry ownership và graceful drain.
10. Chỉ cache theo RFC 9111/route contract, đúng `Cache-Control`, `Vary` và auth/private data; ghi cache hit/miss/stale rõ.
11. Ghi upstream attempts, selected instance, response source, upstream/downstream statuses và error phases.
12. Khi body đã stream và final status commit, xử lý lỗi bằng reset/close/contract, không cố phát một final status khác.
13. Không tắt TLS peer validation hoặc expose origin direct ra Internet để “giảm lỗi 502”.
14. Cung cấp một public correlation ID an toàn; che internal hostnames, secrets và PII trong error page/logs.

### 20.3. Checklist cho origin/backend

1. Xác định đúng internal routes và virtual hosts mà gateway sẽ gọi; không assume public path luôn giống upstream path.
2. Chỉ tin trusted proxy peer và metadata đã được xác minh; không dùng client-supplied `X-Forwarded-For` để cấp quyền.
3. Ghi inbound method, scheme/host context đáng tin, body bytes, auth principal, request ID và selected application handler.
4. Thiết kế authorization độc lập với việc inbound là gateway hoặc direct test; internal mTLS không thay user/tenant policy.
5. Hỗ trợ representation negotiation, conditional requests/`ETag`, đúng `Content-Encoding`/`Content-Length` và error schemas.
6. Với streaming, flush đúng định dạng, áp backpressure và hỗ trợ cancellation; không buffer response vô hạn.
7. Xử lý health/readiness/drain khác liveness, để gateway không chọn instance chưa sẵn sàng.
8. Có idempotency/transaction status API nếu POST tạo tác dụng phụ và client có thể timeout.
9. Ghi transaction commit và response write/stream completion **riêng**, không cho rằng “client không nhận response” nghĩa chưa commit.
10. Kiểm thử qua public gateway path sau khi đã kiểm thử nội bộ — cần cả hai để xác nhận end-to-end behavior.

### 20.4. Bảng quyết định nhanh khi sự cố

| Direct | Gateway | Kiểm tra trước tiên |
|---|---|---|
| 200 | 404 | Prefix/path rewrite, Host/authority, route |
| 404 | 200 | Direct nhầm internal path; gateway đã strip prefix |
| 200 | 401/403 | Public auth, WAF, tenant policy |
| 401 | 200 | Internal vs public auth credential/identity |
| 200 | 413/431/414 | Gateway body/header/URI caps |
| 200 | 429 | Gateway quota/rate key |
| 200 | 503 | No healthy upstream, circuit, queue, route |
| 200 | 504 | Gateway/edge upstream timeout, phase |
| TLS failure | 502 | Upstream TLS mapping vs direct client cert validation |
| 200 fresh | 200 stale/fresh cache | `Age`, `Cache-Status`, cache correctness |
| 200 body A | 200 body B | Accept/Vary, content encoding, route/instance, transforms |
| SSE realtime | SSE dồn event | Buffer/flush/compression/client parser |
| gRPC OK | gRPC error | H2 support, trailers/`grpc-status`, deadline |
| cURL 200 | Browser CORS failure | Preflight/`Origin`, credentials policy |
| POST committed | Client 504 | Idempotency/transaction outcome |

Mỗi ô là **đầu mối điều tra**, không phải phép suy nguyên nhân chắc chắn. Đặc biệt khi test hai đường không cùng caller identity, route/instance hoặc thời điểm load, cần ghi **biến gây nhiễu**.

### 20.5. Quy trình năm câu hỏi

~~~mermaid
flowchart TD
    A["Hai đường cho kết quả khác"] --> B{"1. Cùng resource logic/identity?"}
    B -->|"Không"| T["Căn chỉnh method/path/authority/auth"]
    B -->|"Có"| C{"2. Gateway có gửi request upstream?"}
    C -->|"Không"| P["Policy, cache, route, health, queue"]
    C -->|"Có"| D{"3. Origin nhận cùng nội dung?"}
    D -->|"Không"| R["Rewrite, headers, encoding, body buffering"]
    D -->|"Có"| E{"4. Origin trả cùng response semantics?"}
    E -->|"Không"| O["Instance/state/negotiation/deadlines"]
    E -->|"Có"| F["5. Response có bị cache/transform/timeout?"]
    F --> G["Khoanh vùng hop và phase bằng logs"]
~~~

### 20.6. Mười nguyên tắc ghi nhớ

1. **Gọi direct khác đường qua gateway ở topology**, không nhất thiết khác nghiệp vụ.
2. **Public URL khác internal URL**: hãy kiểm tra route, prefix, query và authority.
3. **Hostname khác IP**: SNI, certificate và HTTP Host/`:authority` có thể thay đổi khi test bằng IP.
4. **TLS/HTTP version là per-hop**: H3 tại browser không buộc origin dùng QUIC.
5. **Gateway có thể tự từ chối** bằng auth/WAF/quota/health/queue trước khi origin thấy request.
6. **Origin direct 200 không chứng minh gateway bug**; có thể gateway đang thực thi một chính sách đúng.
7. **Gateway 200 không chứng minh origin vừa nhận request**; cache hit hoặc retry có thể che đường xử lý.
8. **Content có thể khác byte-for-byte nhưng đúng semantics** do content negotiation/compression; ngược lại body giống nhau chưa chắc auth/cache đúng.
9. **Timeout và retry ở nhiều hop có thể làm outcome không rõ**, nhất là POST có side effects.
10. **So bằng evidence theo hop**: received/sent bytes, route/identity, response producer, cache status, attempt IDs và timestamps.

**Kết luận:** Sự khác biệt giữa gọi trực tiếp máy chủ và gọi qua gateway không chỉ là “thêm một hop”. Gateway là nơi có thể **xác thực, giới hạn, route, rewrite, nén, cache, buffer, điều tiết kết nối, retry hoặc tự phát HTTP response**. Để đánh giá đúng, phải xác định **request nào thực sự đã được gửi tới origin, đúng target và identity nào, response từ đâu, và điều gì đã thay đổi trên đường trở về**. Một hệ thống tốt thường chủ động yêu cầu mọi traffic công khai đi qua gateway; direct access khi được phép là công cụ chẩn đoán, **không phải đường vòng thay thế các biện pháp bảo mật**.

### 20.7. Nguồn quy phạm và tài liệu đọc thêm

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): target URI, methods, status, intermediary, `Host`/authority, `Via`, `Authorization` và `Retry-After`.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112.html): start-line, request-target forms, `Host`, `Content-Length`, `Transfer-Encoding`, hop-by-hop connections.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html): pseudo-headers, streams, flow control, header field restrictions, trailers và resets.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): HTTP over QUIC, request/response streams và H3 framing.
- [RFC 9000 — QUIC Transport](https://www.rfc-editor.org/rfc/rfc9000.html): connection/stream flow control, transport errors, QUIC idle timeout.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): freshness, `Cache-Control`, `Vary`, validators, authenticated/shared-cache restrictions.
- [RFC 5861 — HTTP Cache-Control Extensions for Stale Content](https://www.rfc-editor.org/rfc/rfc5861.html): `stale-if-error` và `stale-while-revalidate`.
- [RFC 9211 — Cache-Status HTTP Response Header Field](https://www.rfc-editor.org/rfc/rfc9211.html): cache behavior diagnostics khi proxy hỗ trợ.
- [RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239.html): `Forwarded`, client node, prior scheme/host và trust/privacy considerations.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585.html): `429 Too Many Requests` và `431 Request Header Fields Too Large`.
- [RFC 8441 — Bootstrapping WebSockets with HTTP/2](https://www.rfc-editor.org/rfc/rfc8441.html): extended CONNECT cho WebSocket qua H2 khi được hỗ trợ.
- [RFC 9220 — Bootstrapping WebSockets with HTTP/3](https://www.rfc-editor.org/rfc/rfc9220.html): WebSocket trên H3.
- [RFC 7838 — HTTP Alternative Services](https://www.rfc-editor.org/rfc/rfc7838.html): `Alt-Svc` và lựa chọn alternative service.
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446.html): handshake, certificate validation và per-hop TLS.
- [WHATWG Fetch Standard](https://fetch.spec.whatwg.org/): browser request model, CORS/preflight, redirects và credentials.
- [WHATWG HTML — Server-sent events](https://html.spec.whatwg.org/multipage/server-sent-events.html): EventSource/`text/event-stream`, event formatting và connection handling.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/): distributed trace identifiers, không phải authentication.
- [gRPC Core Concepts](https://grpc.io/docs/what-is-grpc/core-concepts/): unary, server/client/bidirectional streaming, deadlines và cancellation.
- [gRPC over HTTP/2 Protocol](https://github.com/grpc/grpc/blob/master/doc/PROTOCOL-HTTP2.md): gRPC message framing, trailers và `grpc-status`.
- [Java 11 `java.net.http.HttpClient` API](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html): client HTTP versions, timeouts và response handling; ví dụ Java trong bài **chỉ mô phỏng object trong bộ nhớ**.





