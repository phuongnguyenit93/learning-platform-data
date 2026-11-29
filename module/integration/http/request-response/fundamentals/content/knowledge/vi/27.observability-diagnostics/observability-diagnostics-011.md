# Lập bảng triệu chứng → lớp gây lỗi → bằng chứng cần thu thập

Ứng dụng Java gọi `GET https://api.example.test/v1/orders/812`. Một người dùng báo “API lỗi”, SDK in `HTTP 504`, trang web hiển thị “Không tải được đơn hàng”. Ba mô tả này **chưa chỉ ra nguyên nhân**. `504 Gateway Timeout` có thể do gateway không nhận upstream response kịp; upstream có thể bị nghẽn, một dependency chậm hoặc đường kết nối có vấn đề. Nhưng nếu chính browser báo `TypeError: Failed to fetch` thì có thể **chưa có HTTP response nào được JavaScript đọc**, ví dụ do TLS, CORS hoặc mạng.

Một cách chẩn đoán đúng là đặt ba cột cạnh nhau:

| Triệu chứng đã quan sát | Lớp **có thể** gây lỗi | Bằng chứng cần thu thập để xác nhận hoặc bác bỏ |
|---|---|---|
| `504` trong response nhận được | Gateway, upstream, mạng giữa các service | Status và response headers, gateway access log, upstream timing/trace, request ID |
| Java ném `SSLHandshakeException` | TLS/certificate/trust/hostname/ALPN | Exception type, SNI/hostname dự kiến, certificate chain, TLS phase, không cần ghi secrets |
| Browser báo “CORS error” | Browser policy, preflight, gateway hoặc origin headers | Browser Network tab, preflight OPTIONS và response, Origin, Access-Control-* đã lọc |
| Body JSON bị cắt dù status `200` | Transfer/framing/stream/encoding, upstream đóng sớm | Bytes nhận được, Content-Length/Content-Encoding, stream reset, timing và gateway logs |

**Không biến cột thứ hai thành kết luận ngay lập tức.** Cột đó là danh sách giả thuyết để kiểm chứng bằng dữ liệu từ các chặng liên quan. Cùng một biểu hiện có thể do nhiều lớp khác nhau; một HTTP status duy nhất hiếm khi đủ để quy kết.

Bài **“Lập bảng triệu chứng → lớp gây lỗi → bằng chứng cần thu thập”** thuộc chương **Quan sát và chẩn đoán**, trong module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Mục tiêu của module là hiểu đầy đủ hành trình HTTP request–response qua **URL, method, status code, header, body, phiên bản giao thức và kết nối**, đồng thời phân tích **cache, redirect, content negotiation và lỗi truyền tải** để giao tiếp client–server đúng ngữ nghĩa. Bài này chuyển kiến thức ấy thành **bảng tra cứu, cây quyết định và quy trình thu thập bằng chứng** có thể áp dụng cho sự cố thực tế.

Các hostname thuộc `example.test`, request ID, giá trị token, log và thời gian là **dữ liệu giả định dùng để học**. Không chạy các lệnh chẩn đoán có side effect trên hệ thống không được phép; không đưa credential thật vào URL, log, trace hoặc ticket.

> **Quy tắc vận hành:** Bắt đầu từ **điều có thể quan sát trực tiếp**, xác định **request đã đi đến lớp nào**, liệt kê **ít nhất hai giả thuyết**, lấy bằng chứng có thể phân biệt chúng, rồi mới chọn cách sửa. “Không thấy log” không tự chứng minh “request chưa tới”; log có thể bị lọc, mất hoặc nằm ở thành phần khác.

## 1. Học cách nói về lỗi: triệu chứng, giả thuyết và nguyên nhân

### 1.1. Ba loại phát biểu không được đánh đồng

```text
Quan sát:
  "Client nhận HTTP 502 và x-request-id=req-2c91."

Giả thuyết:
  "Gateway không đọc được response hợp lệ từ upstream."

Bằng chứng bổ sung:
  "Gateway log upstream_reset_before_headers=true,
   upstream_service=orders-api, upstream_duration_ms=35."

Kết luận có điều kiện:
  "Response 502 này được gateway tạo sau reset từ upstream;
   cần xem service logs / connection lifecycle để tìm nguyên nhân reset."
```

Quan sát là điều đã đo hoặc nhìn thấy; giả thuyết là giải thích có thể đúng; nguyên nhân phải được hỗ trợ bằng **chuỗi bằng chứng nhất quán**. Kể cả khi biết gateway tạo 502, **lỗi gốc** có thể nằm ở ứng dụng, load balancer, timeout configuration, connection reuse hoặc dependency.

### 1.2. Phân biệt lỗi HTTP với lỗi trước HTTP

| Trường hợp | Đã có HTTP response chưa? | Ví dụ |
|---|---|---|
| Client nhận `HTTP/1.1 401 Unauthorized` | Có | Server/gateway đưa ra HTTP authentication challenge |
| Client nhận `:status: 503` qua HTTP/2 | Có | Endpoint hoặc intermediary trả HTTP 503 |
| DNS `NXDOMAIN`, TCP connection refused | Chưa chắc; với request này thường chưa | Không kết nối được host/port |
| TLS certificate verification failed | Thường chưa có response HTTP đáng tin từ đích | Handshake bị từ chối |
| HTTP/2 stream `RST_STREAM` trước response headers | Có thể chưa | Lỗi stream, không được tự gán 500 |
| HTTP/3 QUIC transport reset | Có thể chưa | Lỗi kết nối/stream trước HTTP response |
| Browser `fetch()` reject | JavaScript không có Response để đọc | Cần kiểm tra Network/CORS/TLS, không tự đoán status |

**Cực kỳ quan trọng:** giá trị `000` trong cURL write-out khi không có HTTP response **không phải một HTTP status**. Tương tự, `499` xuất hiện trong một số proxy logs là **mã quan sát không chuẩn HTTP** để biểu diễn client đóng kết nối, không phải status origin nhất thiết đã phát.

### 1.3. Ai phát response?

Một request có thể nhận response từ:

- Browser/network stack hoặc SDK có thể tự trả lỗi/exception **không có HTTP response**.
- Forward proxy có thể trả `407 Proxy Authentication Required` hoặc lỗi egress.
- CDN/WAF/load balancer/API gateway có thể tạo `301/302`, `403`, `429`, `502/503/504`.
- Origin có thể trả `400/401/403/404/409/422/500`.
- Một service downstream có thể phát lỗi mà origin **chuyển thành** mã HTTP khác.
- Cache có thể phục vụ response đã lưu theo freshness/revalidation policy.

Hãy ghi **“response emitter (nếu xác định được)”** và **“upstream response (nếu có)”** riêng. Không dùng tên HTTP status để mặc định lỗi được tạo ở origin.

### 1.4. Một logical operation khác một HTTP attempt

Một click của user có thể tạo:

```text
Click "Cancel order"       -> logical operation OP-812
  Attempt 1 (client)       -> timeout sau khi POST
  Attempt 2 (SDK retry)    -> 409
  Gateway retry (nếu có)   -> có thể còn attempts tới origin
```

Khi điều tra, phải phân biệt:

- **Operation ID**: ý định nghiệp vụ của user.
- **Request ID**: request cụ thể ở ingress.
- **Trace ID**: chuỗi spans khi trace propagation hoạt động.
- **Attempt number**: lần thử/retry thực tế.
- **Idempotency key**: khóa ứng dụng định nghĩa để dedupe cùng logical operation.

Chúng không được mặc nhiên giống nhau. **Không dùng raw token hoặc session ID làm correlation ID.**

### 1.5. Chẩn đoán là tìm “điểm cuối chắc chắn đã đi tới”

Nếu có:

```text
Client logs: request started at 10:00:01
Gateway logs: request id req-9f31 received at 10:00:02
Origin logs: request id req-9f31 entered at 10:00:02
Database trace: query waited 8 seconds
Gateway response: 504 at 10:00:07
Origin job: finished at 10:00:11
```

ta có thể nói request **đã tới origin** và gateway timeout **trước khi origin hoàn thành**. Nếu thao tác là POST có side effect, **không được suy từ 504 rằng database transaction chưa commit**.

## 2. Bản đồ các lớp của một HTTP request–response

### 2.1. Hành trình chuẩn hóa để gắn bằng chứng

```mermaid
flowchart LR
    A["Ứng dụng / Browser"] --> B["URL + DNS / Proxy selection"]
    B --> C["TCP/QUIC + TLS/ALPN"]
    C --> D["Forward proxy / CDN / WAF"]
    D --> E["Gateway / Load balancer"]
    E --> F["Origin HTTP server"]
    F --> G["AuthN/AuthZ + Router + App"]
    G --> H["DB / Cache / Downstream"]
    H --> G
    G --> F
    F --> E
    E --> D
    D --> A
```

Không phải mọi triển khai đều có đủ các hộp, và thứ tự có thể khác (ví dụ TLS termination ở CDN, service mesh hoặc origin). Đây là **mô hình phân lớp để hỏi đúng câu hỏi**, không phải topology bắt buộc.

### 2.2. Bảng lớp gây lỗi và dấu vết phù hợp

| Lớp | Lỗi mẫu | Bằng chứng chủ lực | Lưu ý |
|---|---|---|---|
| **Ứng dụng client** | URL sai, method sai, retry vô hạn, parse JSON sai | Request config đã redact, stack/exception type, attempt log | Không tin UI thông báo “server error” là HTTP 500 |
| **DNS/routing** | Hostname sai, record stale, split-horizon, proxy bypass | Resolver, DNS answer, target IP/host, thời gian, routing/proxy selection | Proxy có thể là bên resolve origin hostname |
| **TCP/QUIC** | Connection refused, reset, packet loss, keepalive stale | Connect phase, network error type, connection ID/timing | Connection failure không có status HTTP mặc định |
| **TLS/ALPN** | Chain/hostname sai, SNI sai, protocol negotiation fail | Certificate metadata, selected ALPN, TLS phase, hostname | Không tắt TLS verification để chẩn đoán |
| **Forward proxy** | `407`, CONNECT bị 403, egress timeout | CONNECT status, `Proxy-Authenticate`, proxy logs, destination | Origin có thể chưa thấy GET |
| **CDN/WAF/LB** | Block, rate limit, redirect, cache stale, upstream 502 | Response headers, cache status, edge request ID, WAF rule ID an toàn | Vendor headers chỉ là dấu hiệu, cần xác minh |
| **Gateway/service mesh** | Deadline, retry storm, identity/header forwarding sai | Ingress/upstream status, retry count, trace, route selection | Gateway có thể tự phát 504 |
| **Origin HTTP stack** | Framing sai, 400/431, stream reset, header too large | Server HTTP parser logs, request size/header summary | Không dump raw credentials |
| **AuthN/AuthZ** | 401, 403, masked 404, tenant deny | Safe auth reason code, principal/key ID an toàn, policy decision | Không ghi Bearer token hay owner PII trong lỗi |
| **Ứng dụng nghiệp vụ** | 409, 412, 422, business status PENDING | Request ID, version/ETag, state transition, validation code | HTTP success có thể khác business completion |
| **DB/cache/downstream** | Pool cạn, slow query, stale data, downstream 503 | Spans, pool metrics, query category, cache hit/miss, breaker state | Không suy từ 500 rằng DB luôn là lỗi gốc |
| **Response/client parsing** | Wrong Content-Type, partial body, invalid encoding | Response headers, bytes, stream completion, parser error | Status 200 vẫn có thể nhận body hỏng |

### 2.3. Vị trí khác nhau tạo “HTTP time” khác nhau

```text
Client:
    DNS -> connect -> TLS -> request send
        -> wait for first response byte -> body receive/parse

Gateway:
    accept -> route -> upstream connect/send
        -> upstream wait/receive -> response send

Origin:
    accept -> auth -> controller -> DB/downstream
        -> serialize -> response flush
```

Nếu client thấy 15 giây nhưng origin xử lý 100 ms, **phần chênh lệch** có thể nằm ở DNS, kết nối mới, proxy, queue, gateway, body transfer, retry, browser scheduling hoặc measurement khác. Cần so sánh **điểm bắt đầu/kết thúc tương ứng**, không trừ bừa hai số đo không cùng định nghĩa.

### 2.4. Dữ liệu từ mỗi hop không mặc nhiên tin cậy

Một client có thể tự đặt:

```http
X-Request-ID: admin-approved
X-Forwarded-For: 127.0.0.1
X-User-ID: admin
```

Gateway cần **validate/overwrite** identity/forwarding metadata theo trust policy, giới hạn length/charset của request IDs để tránh log injection. Không tin tên header tự khai là bằng chứng request đã được xử lý bởi một gateway nào đó.

## 3. Chuẩn hóa một hồ sơ sự cố tối thiểu

Trước khi điều tra sâu, ghi lại các trường giúp cùng một request được nhận diện ở nhiều lớp. **Thu thập càng ít bí mật càng tốt**.

### 3.1. Phiếu thông tin mẫu

```yaml
incident_id: "INC-2026-11-29-042"
first_seen_utc: "2026-11-29T10:01:00Z"
environment: "staging"
client_kind: "Java 11 HttpClient"
logical_operation: "Read order summary"
http_method: "GET"
route_template: "/v1/orders/{orderId}"
target_origin: "https://api.example.test"
expected_protocol: "HTTPS; HTTP/1.1 or HTTP/2"
actual_protocol: "HTTP/2 if negotiated; verify"
observed_http_status: 504
status_origin: "edge-gateway; not yet confirmed"
exception_class: null
request_id: "req-9f31"
trace_id: "2b486c0e..."
attempt_number: 1
start_time_utc: "2026-11-29T10:00:55Z"
end_time_utc: "2026-11-29T10:01:00Z"
client_timeout_ms: 12000
gateway_timeout_ms: "unknown"
response_headers_safe:
  content_type: "text/plain"
  retry_after: null
  cache_control: "no-store"
body_size_bytes: 0
affected_scope: "one route; three sample operations"
secret_values: "[NOT COLLECTED]"
evidence_gaps:
  - "gateway upstream timing"
  - "origin trace for req-9f31"
```

Các tên fields là schema minh họa cho incident record, **không phải chuẩn YAML bắt buộc của OpenTelemetry**. Giá trị `trace_id` ở ví dụ rút gọn để dễ đọc; W3C trace IDs trên wire có định dạng hex và độ dài theo chuẩn. Dùng timestamp có timezone rõ, nếu phân tích theo nhiều hosts cần kiểm tra đồng bộ đồng hồ.

### 3.2. Tập bằng chứng tối thiểu trước khi suy đoán

1. **Thời điểm:** có múi giờ và cửa sổ xảy ra lỗi; tránh nói chung “sáng nay”.
2. **Request:** method, origin (scheme/host/port), route template, query names đã lọc, content type.
3. **Client:** loại client/browser/JDK, proxy selector, timeout/retry config, request attempts.
4. **Response/exception:** HTTP status thực nhận *hoặc* exception category nếu không có response.
5. **Headers an toàn:** `Content-Type`, `Content-Length`, `Content-Encoding`, `Location` đã loại query bí mật, `Retry-After`, `Age`, `Cache-Control` và request IDs được xác minh.
6. **Kết nối:** DNS target, TCP/QUIC, TLS verification, ALPN/HTTP version, connection reuse nếu công cụ cung cấp.
7. **Cross-hop:** gateway ID, trace ID, upstream status/duration, origin log/trace, DB/dependency metrics liên quan.
8. **Ảnh hưởng:** tỷ lệ lỗi, số clients, endpoints, khu vực/zone, thời gian bắt đầu, correlation với deploy/config thay đổi (khi có bằng chứng).
9. **Giả thuyết cần kiểm tra:** ít nhất một giải thích thay thế, và bằng chứng bác bỏ mỗi giả thuyết.

### 3.3. Bằng chứng không nên thu thập hoặc chia sẻ nguyên văn

**Không** đưa vào ticket/chat/log:

- `Authorization` hoặc `Proxy-Authorization` nguyên giá trị.
- Session cookies, `Set-Cookie`, API keys, refresh tokens, private keys.
- Password, OTP, recovery code, client secret.
- Signed URLs hoặc callback URIs có `code`/`state` trong query.
- Request/response bodies chứa PII hoặc dữ liệu tài chính không cần thiết.
- Full packet capture với plaintext credentials nếu không có quy trình được phê duyệt.

Thu thập **field name, sự hiện diện, length band, safe error code, route template, bounded sizes, request ID** thay cho secret. Không hash trần token entropy thấp rồi công khai như thể đã an toàn; nếu cần liên kết, dùng key ID nội bộ hoặc HMAC fingerprint có policy phù hợp.

### 3.4. Khi thiếu request ID hoặc trace

Đừng khẳng định request chưa đến origin chỉ vì không tìm thấy ID. Có thể:

- Gateway sinh ID khác origin.
- Propagation headers bị lọc/sai format.
- Trace sampling khiến không có spans.
- Log ingestion trễ hoặc bị drop.
- Timestamp lệch múi giờ/clock skew.
- Một request đi qua replica/zone khác.

Tạm dùng kết hợp **thời gian hẹp, route, ingress instance, status, client connection metadata và upstream metrics** để định vị, rồi bổ sung propagation an toàn. Không ghép hai requests chỉ vì chúng cùng URL và cùng phút.

## 4. Bảng chẩn đoán chính: triệu chứng → lớp nghi vấn → bằng chứng

Các bảng sau là **bảng lập giả thuyết**. Status/exception và bằng chứng chỉ ra lớp cần điều tra trước, **không tự xác nhận root cause**. Tại mỗi dòng, thu thập tối thiểu dữ liệu được nêu rồi thử bác bỏ các giả thuyết khác.

### 4.1. Chưa có HTTP response: DNS, route, connect, TLS và proxy

| Triệu chứng ở client | Lớp nghi vấn đầu tiên | Bằng chứng cần thu thập | Dấu hiệu phân biệt |
|---|---|---|---|
| `UnknownHostException` / DNS `NXDOMAIN` | DNS hoặc hostname cấu hình sai | Hostname kỳ vọng/được dùng, resolver, DNS result/TTL, môi trường, thời điểm | Nếu dùng proxy, cần xác định **ai resolve origin** |
| DNS timeout / SERVFAIL | Resolver, mạng DNS, split-horizon | Resolver address/config, query latency, DNS errors ở nhiều zones | Không sửa JWT khi chưa resolve được host |
| Connect timeout | TCP/route/firewall/LB hoặc proxy đích | Destination IP/port, connect timing, route, firewall deny, proxy selection | Chưa chắc server nhận request |
| `Connection refused` | Host/port không listen, proxy/firewall reject | IP:port sau DNS, listen state theo ops metrics, LB target health | Khác timeout “không phản hồi” |
| `Connection reset` ngay khi mở | TCP peer/intermediary đóng kết nối | Connection phase, reset timestamp, proxy/LB logs, keepalive state | Không tự biến thành HTTP 500 |
| TLS certificate expired | TLS/trust/PKI | Certificate validity/chain, hostname/SNI, time sync | Không dùng `--insecure` để vượt qua |
| TLS hostname mismatch | Client chọn sai hostname/SNI/proxy interception | Expected host, certificate SAN metadata, proxy path | URL đúng không bảo đảm SNI/config đúng |
| TLS handshake alert | TLS version/cipher/client cert/ALPN/trust | Client TLS error category, server handshake logs, negotiated parameters | Chưa có origin HTTP status |
| ALPN không như mong đợi | Protocol negotiation/client-server support | Selected ALPN, library setting, LB/TLS terminator | Không gán mọi negotiation fallback là lỗi |
| HTTPS proxy CONNECT trả `407` | Forward proxy authentication | CONNECT status, `Proxy-Authenticate` scheme, proxy ID, credential config đã redact | Origin GET có thể chưa được gửi |
| CONNECT trả `403` | Proxy destination/port policy | Proxy policy reason code, target host/port, account class | Không tự là origin thiếu scope |
| Proxy CONNECT `200` rồi TLS fail | Origin TLS bên trong tunnel hoặc interception | CONNECT phase, TLS validation, certificate metadata | `200 Connection Established` không phải API GET success |
| HTTP/2 `RST_STREAM` trước headers | Stream-level protocol/peer/gateway | Error code, stream ID, GOAWAY status, peer logs | Có thể không có HTTP status |
| HTTP/3 QUIC connection close | QUIC/network/TLS/protocol | Transport error, connection/path ID an toàn, handshake phase, H3 logs | Khác `:status: 503` của HTTP/3 |
| Browser `Failed to fetch` | DNS/TLS/CORS/mixed content/redirect/extension | Browser Network/Console, request phase, preflight, response visibility | Không kết luận nguyên nhân chỉ từ TypeError |
| Truy cập API thành công bằng cURL nhưng browser lỗi | CORS/browser credentials/policy/proxy config | So sánh URL, Origin, OPTIONS, cookies, headers, browser policy, proxy route | cURL không thực thi CORS |
| Chỉ thất bại từ CI/container | DNS/proxy/env/trust/firewall của môi trường | ProxySelector/env/NO_PROXY, resolver, CA trust, zone, egress logs | Không giả định laptop và CI chung đường đi |

**Cách sử dụng:** với một `UnknownHostException`, thu thập **hostname và DNS evidence trước**. Chỉ khi host resolve, connect và TLS đã hoàn tất mới có cơ sở điều tra application status.

### 4.2. HTTP 3xx/4xx: status nói gì và không nói gì?

| Quan sát | Lớp nghi vấn | Bằng chứng cần thu thập | Không được suy ra |
|---|---|---|---|
| `301/308` redirect lặp | URI canonicalization, proxy/origin redirect rules | Từng hop `Location` đã lọc, status, method, host/scheme | Mọi redirect đều do app controller |
| `302/303` chuyển đến `/login` | Session/auth flow, redirect policy | Redirect chain, Cookie/session policy, cuối cùng Content-Type | Final `200 HTML` là dữ liệu JSON |
| `400 Bad Request` | HTTP parser/invalid syntax/input validation | Gateway/origin error code, header/body size, media type, parse phase | Chắc chắn JWT sai |
| `401 Unauthorized` + `WWW-Authenticate` | Origin/gateway authentication | Challenge scheme/error code an toàn, issuer/audience policy, nơi phát | User không có business permission |
| `403 Forbidden` | AuthZ/WAF/proxy policy | Request ID, policy deny code, principal scope/tenant metadata, WAF/gateway logs | Chắc chắn access token hết hạn |
| `404 Not Found` | Routing/resource/permission masking | Route match, resource visibility policy, origin logs, tenant-safe lookup | Object chắc chắn chưa từng tồn tại |
| `405 Method Not Allowed` | Router/HTTP method contract | Request method, route method map, `Allow` header | Quyền user với method nằm trong `Allow` |
| `406 Not Acceptable` | Content negotiation | `Accept`, supported media types/variants, route | Credential đã hết hạn |
| `407 Proxy Authentication Required` | Forward proxy | `Proxy-Authenticate`, CONNECT/direct HTTP phase, proxy config | Origin controller từ chối |
| `408 Request Timeout` | Server timeout nhận request | Client send timing, server read timeout, request framing | Client timeout nào cũng mang HTTP 408 |
| `409 Conflict` | Resource state/concurrent business operation | Safe business error code, resource version, operation ID, state transition logs | Token nhất thiết sai |
| `410 Gone` | Tài nguyên không còn được cung cấp | Resource lifecycle policy, route, tombstone/version metadata | Server không có dữ liệu do DB down |
| `411 Length Required` | Framing/request body length policy | Content-Length/transfer mode, proxy behavior, server parser | JSON amount sai |
| `412 Precondition Failed` | Conditional request/ETag | `If-Match`/`If-Unmodified-Since`, current validator, version metadata | User thiếu quyền |
| `413 Content Too Large` | Upload/body limit | Body size, gateway/origin size limits, chunked handling | Server thiếu CPU chắc chắn |
| `414 URI Too Long` | URL length and routing/limit | Sanitized URI length, redirect expansion, proxy/LB limit | Nên bỏ kiểm tra URL |
| `415 Unsupported Media Type` | Request representation | `Content-Type`, supported formats, content coding | Bearer token không được chấp nhận |
| `416 Range Not Satisfiable` | Range/resource size | `Range`/`Content-Range`, representation length, cache | Server chỉ có lỗi auth |
| `421 Misdirected Request` | Origin authority/coalescing/SNI/route | `:authority`/Host, TLS SNI, connection reuse, server virtual host | Network timeout |
| `422 Unprocessable Content` | Semantics của nội dung | Schema/business field code an toàn, media type, validation result | HTTP syntax luôn malformed |
| `425 Too Early` | Early data/replay policy | TLS early-data use, method, replay protection | API token đã hết hạn |
| `428 Precondition Required` | Concurrency control | Missing `If-Match`/policy | Thay password là đủ |
| `429 Too Many Requests` | Rate limit/quotas ở edge/origin | `Retry-After`, throttle policy/key ID an toàn, request rate, emitter | Nên xoay token để lách quota |
| `431 Request Header Fields Too Large` | Header count/size, cookies/token bloat | Header count/size **không ghi raw value**, server limits, gateway logs | Cần thêm Cookie cho đủ auth |
| `451 Unavailable For Legal Reasons` | Legal/policy restriction | Policy response source/code, region scope theo quyền | Luôn là lỗi cấu hình DNS |

**Thứ tự kiểm tra:** xác định status do **intermediary** hay **origin** phát, sau đó lấy policy/reason code an toàn. Một `403` do WAF chặn request **có thể xảy ra trước authentication application**, khác `403 insufficient_scope` của Bearer resource.

### 4.3. HTTP 5xx và status đặc thù từ intermediaries

| Triệu chứng | Lớp nghi vấn | Bằng chứng cần thu thập | Rủi ro suy diễn |
|---|---|---|---|
| `500 Internal Server Error` | Origin application, framework, dependency | Request ID, exception **type** đã redact, trace nơi lỗi phát, DB/downstream spans | 500 không chứng minh DB là thủ phạm |
| `501 Not Implemented` | Server/intermediary không hỗ trợ request functionality | Method/feature, server capability, nơi phát status | Không phải user thiếu role |
| `502 Bad Gateway` | Intermediary/upstream response invalid/reset | Edge upstream failure reason, handshake/result, origin logs, connection reuse | Không nhất thiết origin phát 502 |
| `503 Service Unavailable` | Overload, maintenance, admission control, upstream outage | `Retry-After`, queue/load, pod health, circuit breaker, pool metrics | Không tự là token lỗi |
| `504 Gateway Timeout` | Intermediary không nhận upstream kịp | Gateway timeout config, upstream connect/response timing, trace, origin completion | Không chứng minh POST chưa commit |
| HTTP client timeout nhưng server vẫn ghi `200` | Deadline mismatch, network/body transfer | Client deadline/attempt, server completion/send, bytes transfer, intermediary status | Server 200 không chứng minh client nhận đủ |
| Gateway log `499` | Client-closed-request convention (không chuẩn chung) | Gateway vendor semantics, client cancel/timeout, network close, upstream state | Không có nghĩa origin đã phát HTTP 499 |
| Vendor `52x` hoặc mã lạ | Edge/vendor-specific status | Vendor docs/config, response source, request ID, origin trace | Không gán nghĩa RFC không tồn tại |
| Tỷ lệ 5xx tăng sau deploy | App/gateway/config/traffic/dependency | Deploy timeline, version tags, error rate theo version, upstream telemetry | Tương quan thời gian chưa đủ xác nhận nguyên nhân |
| 5xx chỉ ở một zone | Zone network/replicas/dependency/route | Zone-specific p95, health, route maps, node pool, DNS answer | Không sửa toàn cụm nếu chưa phân vùng |

**Nguồn gốc của một status rất quan trọng**: origin có thể trả 500 nhưng gateway hiển thị 502 vì parse upstream response thất bại; hoặc origin trả 200 nhưng gateway timeout, nên client thấy 504.

### 4.4. HTTP “thành công” nhưng body, headers hoặc nghiệp vụ sai

| Triệu chứng | Lớp nghi vấn | Bằng chứng cần thu thập |
|---|---|---|
| `200` nhưng JSON parser lỗi | Content-Type/encoding/body/partial transfer/client parser | Response headers, byte count, parser exception, frame completion, sample body **đã làm sạch** |
| `200` nhưng body là HTML login | Redirect/session/SSO/gateway | Redirect chain, final URI/path, Content-Type, `Set-Cookie` presence (không ghi giá trị) |
| `200` nhưng `{"success":false}` | API business contract hoặc thiết kế HTTP sai | Real HTTP status, body business code, service contract, handler |
| `202 Accepted` nhưng job không hoàn tất | Async processing/worker/queue | Job ID an toàn, queue lag, worker state, dead-letter/timeout, status endpoint |
| `204 No Content` và client lỗi parse JSON | Client parser/contract | Actual status 204, code nhánh parse, response header interpretation |
| HEAD không có body | HTTP method semantics | Request method HEAD, response headers, client parser |
| `304 Not Modified` và body không có | Cache/conditional semantics | `If-None-Match`/`If-Modified-Since`, current validator, stored representation metadata |
| Body nhỏ hơn `Content-Length` | Connection reset/early close/framing | Declared length, bytes actually received, read error, upstream close |
| `Content-Encoding: gzip` nhưng decompression fail | Compression/incorrect header/corrupt transfer | Content-Encoding, compressed byte count, decompression error, proxy transforms |
| `Content-Type: text/html` dù muốn JSON | Gateway error page/content negotiation/route | `Accept`, actual Content-Type/status, gateway vs origin emitter |
| UTF-8 hiển thị lỗi ký tự | Charset mismatch/representation serialization | Content-Type charset, bytes, decoder config, content source |
| `Location` trỏ sang host lạ | Redirect config/open redirect/route | Source status, sanitized Location origin, redirect rules, trusted host policy |
| `Set-Cookie` không lưu trong browser | Cookie attributes/scope/browser policy | Domain/Path/Secure/SameSite/expiry metadata, browser cookie warnings, HTTPS |
| Cache trả nội dung user khác | Cache key/auth isolation/authorization | `Age`, `Vary`, cache-status, safe principal/tenant partition, cache policy |
| ETag khớp nhưng quyền đã thay đổi | AuthZ/cache revalidation lỗi | Authorization decision, validator, cache partition, token revocation state |
| GET trả representation cũ | Cache freshness/origin replica lag/read-after-write | `Age`/Cache-Control/ETag, replica version, origin read, CDN hit/miss |

**Tách hai điều:** `200` nói request đã được phục vụ thành công theo **HTTP semantics**, không mặc nhiên nói một quá trình nghiệp vụ đã hoàn tất; một response body bị cắt vẫn có thể từng nhận headers `200` trước khi stream fail.

### 4.5. Triệu chứng về thời gian, tải và retry

| Triệu chứng | Lớp nghi vấn | Bằng chứng cần thu thập |
|---|---|---|
| Latency p99 cao, p50 bình thường | Queueing, tail latency, lock, GC, network retransmission | Histogram per-route/per-zone, spans, pool queue time, GC/CPU |
| TTFB cao, download nhanh | Origin compute/upstream wait/gateway queue | Time to first byte, gateway upstream response time, server spans |
| TTFB nhanh, body download chậm | Streaming/network/backpressure/client read | Response size, receive duration, flow-control/consumer rate |
| DNS time cao trên một client | Resolver/cache/IPv4/IPv6 selection | DNS timing, resolver result, host-level config |
| Lỗi tăng khi connection pool đầy | Pool exhaustion/max streams/leak | Active/idle/pending pool, connection reuse, body close metrics |
| Lỗi chỉ với payload lớn | Request size/body streaming/timeout/frame/encoding | Bounded byte size, Content-Length, compression, body publisher, proxy limits |
| 429 tăng khi traffic nhỏ | Retry amplification, shared quota, clock/window policy | Attempts per operation, layers retry count, throttle key ID |
| 503 và CPU bình thường | Dependency/pool/queue/circuit breaker/maintenance | Admission limits, pool wait, upstream metrics, deploy state |
| GET lặp lại sau 401 | Token refresh loop/auth policy | Challenge, retry count, token age/revocation metadata an toàn |
| POST payment xuất hiện hai lần | Client/gateway retry, duplicate operation | Idempotency key fingerprint an toàn, attempts, commit audit, traces |
| Timeout đúng 5 s ở mọi request | Configured deadline của một hop | Client/gateway/service timeout values, span duration, cancellation |
| Latency tăng sau redirect nhiều chặng | Redirect policy/extra TLS/DNS/Auth | Full hop count, sanitized Location origins, connection timing |
| Chỉ lỗi lúc token refresh | Auth server/load/single-flight race | Token endpoint statuses an toàn, refresh concurrency, rotation state |
| Client hủy request nhưng origin vẫn chạy | Cancellation propagation / long-running work | Client cancel time, gateway close, origin work lifetime, transaction state |

### 4.6. Những trường hợp cần ghi “chưa đủ bằng chứng”

Không nên kết luận nguyên nhân nếu chỉ có:

- Một screenshot “Something went wrong”.
- Một `curl: (28) Operation timed out` mà không có phase/timing.
- Một exception message đã bị framework bọc nhiều tầng nhưng không có cause type.
- Chỉ một response status từ CDN, không có request ID hoặc upstream logs.
- Chỉ một p95 tổng hợp cho toàn hệ thống khi lỗi chỉ ở một route.
- Không tìm thấy trace nhưng chưa biết sampling/propagation.
- Không có request body trong server log; **đó có thể là redaction đúng**, không phải request không có body.

Khi chưa đủ bằng chứng, ghi **giả thuyết**, **độ tin cậy**, **bằng chứng cần thu thập tiếp** và **rủi ro khi hành động sớm**, thay vì bịa root cause.

## 5. Cây quyết định chẩn đoán từ góc nhìn client

Để không bỏ qua lớp sớm nhất bị lỗi, dùng một cây quyết định theo **pha thực sự đã hoàn thành**:

```mermaid
flowchart TD
    A["Bắt đầu: operation thất bại"] --> B{"Có HTTP response status thực nhận?"}
    B -- "Không" --> C{"DNS resolution hoàn tất?"}
    C -- "Không" --> D["Kiểm tra DNS/hostname/proxy routing"]
    C -- "Có" --> E{"Connect TCP/QUIC hoàn tất?"}
    E -- "Không" --> F["Kiểm tra IP/port/route/firewall/LB"]
    E -- "Có" --> G{"TLS/ALPN hoàn tất?"}
    G -- "Không" --> H["Kiểm tra certificate/SNI/trust/ALPN"]
    G -- "Có" --> I["Kiểm tra send/stream reset/timeout/cancel"]
    B -- "Có" --> J{"Status class?"}
    J -- "3xx" --> K["Kiểm tra redirect Location/method/auth forwarding"]
    J -- "4xx" --> L["Kiểm tra syntax/authn/authz/method/negotiation/quota"]
    J -- "5xx" --> M["Xác định response emitter và upstream state"]
    J -- "2xx/304" --> N["Kiểm tra body, headers, cache, business result"]
    L --> O["Đối chiếu gateway + origin logs/traces"]
    M --> O
    N --> O
    I --> O
```

**Lưu ý:** Một client có thể không expose từng pha DNS/TCP/TLS riêng (nhất là browser). Khi đó đánh dấu **“not observed”**, không tự điền “passed”. Nếu dùng HTTP proxy, việc DNS origin nằm ở client hay proxy và CONNECT/TLS ở chặng nào cần được mô hình hóa đúng.

### 5.1. Câu hỏi đầu tiên: status có thật không?

**Có response:** ghi status, version, headers an toàn, source nghi vấn, response body size/format. Sau đó tra bảng.

**Không có response:** ghi exception type, request phase, kết nối và timeout. Không tự gán một status 500/504 vào lỗi TCP chỉ vì UI cần mã hiển thị.

Một `IOException` Java có thể bao gồm connection refused, TLS validation, reset trước headers hoặc lỗi khi đọc body **sau khi headers đã đến**; phải phân biệt theo lifecycle.

### 5.2. Câu hỏi thứ hai: request có tới đúng bên không?

Ghi:

```text
scheme=https
host=api.example.test
port=443
method=GET
route=/v1/orders/{orderId}
proxy_selected=proxy.example.test:3128 | DIRECT | unknown
resolved_destination=restricted metadata
tls_peer=verified api.example.test | not verified
http_version=HTTP/1.1 | HTTP/2 | HTTP/3 | unknown
```

Không ghi full raw query nếu có token/code/signed URL. Nếu proxy trả 407 trước CONNECT, origin có thể **chưa nhận GET**; nếu CONNECT thành công mà TLS fail, cũng chưa chắc có origin HTTP request.

### 5.3. Câu hỏi thứ ba: ai phát status?

Tìm bằng chứng ở:

- Gateway access logs: ingress status và upstream status có được ghi riêng không?
- Edge headers: cache hit/miss, vendor request ID, Via hoặc response metadata được phép.
- Origin logs: ingress request ID, route, handler result, status/exception type.
- Traces: spans với caller/callee và kết quả từng hop.
- WAF/rate-limiter logs: rule/policy code an toàn.
- Proxy logs: CONNECT status/target, không cần proxy password.

**Không giả mạo sự chắc chắn từ header tên “Server” hay “Via”**; các headers có thể thiếu, bị thay thế hoặc do intermediary thêm. Xác nhận bằng log nguồn tin cậy cùng request ID/time.

### 5.4. Câu hỏi thứ tư: lỗi do HTTP semantics hay ứng dụng sử dụng sai?

Ví dụ:

```text
Client GET -> HTTP 204 No Content
Client blindly calls JSON parser -> Unexpected end of JSON

HTTP message:
  hợp lệ, không có body theo semantics 204

Bug:
  client parsing/contract assumption
```

Ngược lại:

```text
Client GET -> HTTP 200 OK
Content-Length: 10000
Client receives only 1200 bytes, stream resets

HTTP response:
  headers đã nhận, body không hoàn chỉnh

Investigate:
  transport/stream/response framing, upstream close, proxy transforms
```

Hai tình huống cùng báo “JSON parsing error” nhưng lớp gây lỗi khác hoàn toàn.

### 5.5. Câu hỏi cuối: có an toàn để retry không?

Không retry chỉ vì chưa tìm ra nguyên nhân:

| Operation | Rủi ro khi retry | Bằng chứng cần có |
|---|---|---|
| GET đọc tài nguyên đúng semantics | Thường có thể retry có giới hạn | Deadline, retry budget, cache/conditional semantics |
| HEAD | Không có body, safe semantics | Status/headers, bounded attempts |
| PUT/DELETE | Định nghĩa method idempotent nhưng response có thể khác | Precondition, current state, business side effects |
| POST/PATCH tạo payment, order hoặc event | Có thể lặp side effect | Stable idempotency key, atomic dedupe, operation status lookup |
| Long-running async job | Retry có thể tạo job thứ hai | Job ID/operation key, status endpoint và dedupe policy |

Nếu request **đã có thể tới origin** rồi timeout, phải ghi **operation outcome unknown** cho đến khi kiểm tra được trạng thái; không ghi “failed” như một kết quả chắc chắn.

Ví dụ một API thanh toán **có hỗ trợ idempotency theo contract riêng** có thể nhận:

```http
POST /v1/payments HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN>
Idempotency-Key: "pay-812-operation-7f3e"
Content-Type: application/json

{"orderId":812,"amount":250000,"currency":"VND"}
```

Khi response bị mất và client cần xác minh kết quả, **dùng cùng idempotency key cho cùng logical operation** và tra transaction state theo API contract; không tạo key mới ở từng retry. Một key không tự bảo đảm an toàn nếu server chưa có dedupe/atomic commit và authorization thích hợp.

## 6. Điều tra từng pha DNS → connect → TLS → HTTP

### 6.1. DNS: hostname có phải đúng đích?

Một exception:

```text
java.net.UnknownHostException: api.example.test
```

có thể do:

- URL dùng sai hostname hoặc tên miền không có record.
- DNS resolver không phản hồi hoặc network policy chặn DNS.
- Split-horizon DNS: VPN/corporate DNS khác public DNS.
- Stale caching/TTL hoặc record bị thay đổi.
- IPv4/IPv6 address selection khác giữa client và proxy.
- Proxy routing: client chỉ resolve **proxy hostname**, còn proxy mới resolve origin.

**Bằng chứng tối thiểu:** hostname được dùng (không nguyên signed URL), resolver và timestamp, answer/error code, môi trường/zone, proxy selection. Không kết luận lỗi server HTTP nếu chưa giải quyết DNS.

### 6.2. TCP connect: timeout và refused là các dấu hiệu khác

`Connection refused` thường cho biết một bên trên đường truyền chủ động từ chối việc thiết lập connection ở IP/port được chọn (ví dụ không listen hoặc policy reject). `Connect timeout` cho biết không hoàn tất kết nối trước hạn; nguyên nhân có thể là route, firewall, packet loss, host đích không phản hồi hoặc quá tải.

**Bằng chứng:** IP/port sau resolve, connect duration, connection attempt count, proxy path, LB target health, network error category. **Không cần** ghi full request body hay access token.

### 6.3. TLS: certificate và SNI/ALPN

Lỗi `SSLHandshakeException` cần phân loại:

| Dấu hiệu | Khả năng | Bằng chứng |
|---|---|---|
| Certificate expired | Hết hạn certificate | Validity dates, trusted chain metadata, system clock |
| Hostname mismatch | SNI/hostname/certificate SAN sai | Requested host, selected endpoint, certificate SAN |
| Untrusted issuer | Trust store/PKI/interception | Issuer chain, trust policy, proxy path |
| Client certificate rejected | mTLS config/CA/identity | Server handshake alert/log, client cert metadata **không private key** |
| ALPN negotiation mismatch | HTTP versions không tương thích | Client protocols, server ALPN, selected protocol |
| TLS alert/EOF | Protocol/cipher/network/peer close | Handshake phase, alert category, gateway/LB logs |

**Không dùng trust-all TLS**, `curl -k` hoặc bỏ hostname verification để khắc phục tình huống lỗi. Chúng có thể khiến access token hoặc cookie gửi tới endpoint giả mạo.

### 6.4. Proxy CONNECT là một HTTP exchange riêng

Trước khi client gửi HTTPS GET tới origin, proxy có thể nhận:

```http
CONNECT api.example.test:443 HTTP/1.1
Host: api.example.test:443

HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="corporate-proxy"
Content-Length: 0
```

**Bằng chứng cần thu:** CONNECT status, `Proxy-Authenticate` scheme, proxy hostname/port, proxy authentication policy, routing config. Không log `Proxy-Authorization` nguyên văn. `407` không đồng nghĩa access token origin hết hạn.

Nếu proxy trả:

```http
HTTP/1.1 200 Connection Established

```

điều đó chỉ cho biết **tunnel được chấp nhận**; vẫn cần TLS handshake và HTTP request bên trong tunnel. Một `200` CONNECT không phải response của `GET /orders/812`.

### 6.5. HTTP request đã gửi đầy đủ chưa?

Kể cả khi TLS xong, lỗi có thể xảy ra trong giai đoạn gửi body:

- Client upload 10 MB, gateway chặn do body size limit.
- Client gửi Content-Length không khớp bytes thực.
- Client streaming body không cung cấp data đủ nhanh.
- Proxy buffering/tranformation làm lệch timing.
- HTTP/2/3 stream bị reset trong lúc truyền.
- Client cancel trước khi server đọc hết body.

Thu thập **bytes expected/sent/acknowledged theo khả năng công cụ**, request size bounds, timing và proxy/origin parser metrics; không dump body chứa secrets.

**Lưu ý:** số bytes client “đã viết vào socket” không tự chứng minh ứng dụng origin **đã nhận hoặc commit** dữ liệu. Mạng, TLS buffers, proxies và retries tạo nhiều vùng bất định.

## 7. Chẩn đoán HTTP message: URL, method, header, body và status

### 7.1. URL và request-target

HTTP/1.1 khi gửi trực tiếp tới origin:

```http
GET /v1/orders/812?view=summary HTTP/1.1
Host: api.example.test
Accept: application/json
```

Với request HTTP qua forward proxy, request-target có thể là **absolute-form**:

```http
GET http://public.example.test/docs?lang=vi HTTP/1.1
Host: public.example.test
```

Với CONNECT thường dùng **authority-form**:

```http
CONNECT api.example.test:443 HTTP/1.1
Host: api.example.test:443
```

Khi đường đi khác dự kiến, thu thập **scheme, host, port, path template, query param names, selected proxy**, tránh full URL chứa secret. Sự khác nhau giữa `http://` và `https://` có thể thay TLS, cookie `Secure`, redirect/HSTS và proxy selection.

### 7.2. Method có thể bị sai ngay cả khi URL đúng

```http
PUT /v1/orders/812/cancel HTTP/1.1
Host: api.example.test

HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD, POST
Content-Length: 0
```

Đây là ví dụ **method contract**; không sửa bằng cách refresh Bearer token. `Allow` cho biết methods resource hỗ trợ về HTTP semantics, **không cấp quyền** cho mọi principal dùng chúng.

Nếu endpoint dùng GET nhưng lại tạo payment, API có thể vi phạm **safe semantics**; automated retries/crawlers/prefetchers có thể kích hoạt side effect.

### 7.3. Header triage theo chức năng

| Nhóm header | Câu hỏi chẩn đoán | Cẩn trọng |
|---|---|---|
| `Host` / HTTP/2 `:authority` | Request tới virtual host đúng không? | SNI/Host/authority mismatch |
| `Authorization` | Scheme có được gửi đúng origin? | Không log raw credential |
| `WWW-Authenticate` | Origin yêu cầu scheme nào? | Không coi `401` là business conflict |
| `Proxy-Authenticate` | Proxy cần xác thực gì? | Không gửi origin Bearer token cho proxy |
| `Content-Type` | Request/response body thực thuộc media type nào? | `415` khác 401 |
| `Accept` / `Accept-Language` | Client yêu cầu representation nào? | `406`/fallback content |
| `Content-Length` | Độ dài message content có khớp bytes không? | `Content-Length` không dùng cùng Transfer-Encoding sai quy tắc |
| `Transfer-Encoding` | HTTP/1.1 framing thế nào? | HTTP/2/3 framing khác |
| `Content-Encoding` | Body có nén không? | Gzip/br mismatch có thể gây parse fail |
| `Location` | 3xx/201 trỏ tới đâu? | Redirect có thể đổi host/method/credential scope |
| `Cache-Control`/`Age`/`ETag`/`Vary` | Cache có trả bản đúng variant/principal? | `304` không thay AuthZ |
| `Retry-After` | Khi nào retry được theo server hint? | Deadline/operation safety vẫn cần |
| `Range`/`Content-Range` | Partial content có hợp lệ? | `206`/`416`, resume/download |
| `Origin`/`Access-Control-*` | Browser CORS flow có thành công? | CORS không phải authentication |
| Request/trace IDs | Có nối được các hops không? | Client-provided IDs phải validate |

### 7.4. 1xx, final response và vòng đời header

Một server có thể gửi informational response:

```http
HTTP/1.1 100 Continue

HTTP/1.1 201 Created
Location: /v1/orders/813
Content-Type: application/json
Content-Length: 15

{"orderId":813}
```

Đây là **hai responses theo thứ tự** trong một exchange minh họa: `100 Continue` là informational; `201 Created` là final. SDK không được coi `100` là success business cuối. Những response informational khác như `103 Early Hints` có semantics riêng, không chứa kết quả cuối.

Một response cuối có thể đi qua gateway/caches rồi client mới thấy; khi ghi trace cần phân biệt **first informational headers**, **final response headers**, **first body byte** và **body completion**.

### 7.5. HEAD, 204 và 304 không có content

```http
HEAD /v1/orders/812 HTTP/1.1
Host: api.example.test

HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 842

```

Với HEAD, response **không có content body**, dù có thể có metadata về representation như `Content-Length` của response GET tương ứng theo HTTP semantics. Một parser đòi 842 bytes body từ HEAD là lỗi client.

`204 No Content` và `304 Not Modified` cũng **không chứa response content**. Với 304, client/caching layer cần có stored representation hợp lệ và authorization-aware revalidation; không được tự coi “304 có body rỗng” là dữ liệu JSON bị lỗi.

### 7.6. Content negotiation dẫn đến lỗi phân tích body

Client gửi:

```http
Accept: application/json
Accept-Encoding: gzip, br
```

nhưng nhận:

```http
HTTP/1.1 403 Forbidden
Content-Type: text/html; charset=utf-8

<html><body>Blocked by gateway</body></html>
```

Đây có thể là **gateway-generated HTML error page**. Chẩn đoán bằng status, `Content-Type`, route/source; không buộc client parse HTML thành JSON chỉ vì request có `Accept: application/json`.

Nếu nhận `Content-Encoding: gzip` và giải nén lỗi, xem bytes và compression transform ở gateway; không tự gọi đó là lỗi nghiệp vụ.

### 7.7. Header-only success khác application business status

```http
HTTP/1.1 202 Accepted
Location: /v1/jobs/job-102
Content-Type: application/json

{"state":"QUEUED"}
```

HTTP 202 có thể nghĩa **request đã được chấp nhận để xử lý bất đồng bộ**, không phải job đã xong. Thu thập job ID, queue/worker state và business result **qua endpoint được phân quyền**, không chỉ HTTP status.

## 8. Tìm lỗi do cache, redirect và browser policy

### 8.1. Triệu chứng: GET trả dữ liệu cũ

Giả sử backend vừa đổi trạng thái order thành `SHIPPED`, nhưng client vẫn thấy `NEW`:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: max-age=60
Age: 42
ETag: "order-812-v7"

{"orderId":812,"status":"NEW"}
```

**Giả thuyết:**

1. CDN/shared cache trả bản còn được coi fresh theo TTL.
2. Browser cache giữ representation.
3. Origin/read replica chưa thấy transaction mới.
4. Client state/store chưa cập nhật dù response mới đã nhận.
5. Cache key bỏ qua một variant hoặc tenant boundary.

**Bằng chứng phân biệt:** nguồn response/Cache-Status hoặc header vendor nếu có, `Age`, `Date`, `ETag`, `Cache-Control`, `Vary`, request `If-None-Match`, origin version, DB replication lag và client state timestamp. Một `Age: 42` chỉ là **dấu hiệu freshness của cache đang phục vụ**, không tự chứng minh origin đã sai.

### 8.2. Triệu chứng: 304 nhưng không có dữ liệu hiển thị

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
If-None-Match: "order-812-v7"

HTTP/1.1 304 Not Modified
ETag: "order-812-v7"

```

`304` không có body. Một client có cache adapter bị lỗi có thể **không tìm được stored representation** để ghép với metadata đã revalidate. Khi đó giao diện trắng dù HTTP response đúng semantics.

**Bằng chứng:** request validator, stored cache entry, cache key, representation identity, authorization state, response headers và client cache logs. Không quy lỗi 304 thiếu JSON body cho origin.

Với tài nguyên riêng, cache phải kiểm tra **quyền hiện tại**; ETag không cấp quyền cho user đã logout hoặc bị revoke.

### 8.3. Triệu chứng: request mang Authorization nhưng cache trả dữ liệu khác user

Đây có thể là sự cố nghiêm trọng:

```text
Alice GET /v1/orders/812 -> 200 Alice body
Bob   GET /v1/orders/812 -> 200 Alice body (cached)
```

**Lớp cần xem:** CDN/cache key + origin cache controls + authorization partition. Không ghi token để “phân biệt Alice/Bob”; dùng safe principal/key identifiers trong audit được bảo vệ, kiểm tra response chứa private data, cache directives và các rule shared cache với `Authorization` theo RFC 9111.

Nếu xác nhận rò dữ liệu, cần áp dụng quy trình xử lý sự cố và ngăn cache tiếp tục phục vụ sai, không chỉ bảo user “xóa cache trình duyệt”.

### 8.4. Redirect loop: một URL thành nhiều attempts

Một chuỗi:

```text
GET http://app.example.test/account
  -> 301 Location: https://app.example.test/account
GET https://app.example.test/account
  -> 302 Location: /login
GET https://app.example.test/login
  -> 302 Location: /account
GET https://app.example.test/account
  -> 302 Location: /login
...
```

**Lớp nghi vấn:** cookie/session policy, HTTPS termination/forwarded scheme, auth middleware, reverse proxy rewrite, misconfigured redirect URI.

**Bằng chứng:** danh sách hop gồm status, request method, sanitized Location origin/path, cookie presence/scope (không raw values), forwarded-proto trust config, host/scheme sau TLS termination.

Một `200 text/html` cuối khi SDK mong JSON có thể là **trang login sau redirect**, không phải response API thành công.

### 8.5. Redirect làm đổi method và body

`301/302/303/307/308` có semantics và thực tế client behavior khác nhau. Với `303` sau POST, user agent thường chuyển sang GET theo protocol semantics; `307/308` giữ method và body. Khi POST có side effect:

- Thu thập **status, method trước/sau, destination host/scheme, body replayability**.
- Không auto-follow redirect đưa `Authorization`/Cookie/body secret tới origin lạ.
- Không mặc định retry nếu body streaming đã bị tiêu thụ.
- Xác định origin/gateway nào đã xử lý POST đầu tiên trước redirect.

Một lỗi “server không nhận JSON” có thể thực ra vì **POST đã bị chuyển thành GET** sau chuỗi redirect do client behavior/config.

### 8.6. Browser báo CORS error: tách preflight và actual request

Cross-origin request có `Authorization` thường dẫn tới preflight:

```http
OPTIONS /v1/orders/812 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: GET
Access-Control-Request-Headers: authorization

```

Browser cần response phù hợp:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET
Access-Control-Allow-Headers: Authorization
Vary: Origin

```

Nếu gateway trả `401` cho OPTIONS preflight hoặc thiếu `Access-Control-Allow-Headers`, browser có thể **không gửi GET thật**, và JS chỉ nhận network/CORS-style error.

**Bằng chứng:** có preflight không, status/header của preflight (theo DevTools), actual request có được gửi không, origin và allowlist. Không refresh token chỉ vì CORS error.

### 8.7. Browser chặn vì mixed content hoặc cookie policy

- HTTPS page yêu cầu active resource qua HTTP có thể bị browser chặn theo mixed-content policy.
- Cookie `Secure` không được gửi qua insecure request theo cookie policy.
- `SameSite`/Domain/Path/expiry khác dự kiến có thể làm session cookie thiếu.
- Browser privacy settings có thể hạn chế third-party cookies.
- CORS credentials mode ảnh hưởng cross-origin cookies và response exposure.

**Bằng chứng:** browser Console/Network, cookie warnings, request URL scheme, actual `Cookie` presence **chỉ ở mức có/không**, server session lookup, `Origin` và CORS response headers. Không ghi giá trị session ID vào ticket.

### 8.8. Vary và content negotiation

Một CDN có thể phục vụ sai language/encoding nếu cache policy không phân biệt variants phù hợp:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept-Encoding, Accept-Language

<COMPRESSED_BYTES>
```

Nếu client nhận compressed bytes nhưng không giải nén hoặc gateway sai `Vary`/encoding, JSON parser có thể thất bại.

**Bằng chứng:** `Accept-Encoding`, `Accept-Language`, `Content-Encoding`, `Content-Type`, cache key/variant, decompression error, body length/truncation. Không in raw body có dữ liệu riêng nếu không cần.

## 9. Đo latency đúng pha và tránh kết luận từ một con số

### 9.1. Các mốc đo phổ biến

```text
t0  client bắt đầu logical operation
t1  DNS lookup done (nếu thực hiện)
t2  TCP/QUIC connected
t3  TLS handshake done / ALPN chosen
t4  Request headers/body sent
t5  Final response headers / first byte observed
t6  Response body complete
t7  Application parsed/finished

Client network time ~ t6 - t0
Application-visible total ~ t7 - t0
TTFB thường ~ t5 - t0 hoặc từ mốc khác theo tool
Download time ~ t6 - t5
```

**Cảnh báo:** công cụ khác nhau định nghĩa `time_starttransfer`, TTFB, queue, connect và reused connections khác nhau. Nếu dùng keep-alive hoặc HTTP/2 multiplexing, DNS/connect/TLS có thể bằng 0 **do kết nối tái sử dụng**, không phải mọi request không sử dụng TLS.

### 9.2. Bảng bằng chứng cho latency

| Dữ liệu | Giúp phân biệt | Khi thiếu có thể nhầm |
|---|---|---|
| DNS/connect/TLS timing | Lỗi trước HTTP và handshake cost | Gán tất cả latency cho app |
| Gateway ingress/upstream durations | Gateway queue vs upstream wait | Đổ lỗi origin khi edge tự queue |
| Origin request duration | Application compute/load | Cho rằng 200 ở origin là client đã nhận |
| DB query/pool wait spans | Slow query vs pool congestion | Tuning SQL khi chỉ thiếu connections |
| HTTP response size + bytes/sec | Body transfer/backpressure | Tưởng TTFB cao |
| Retry count/time spent backoff | Nhiều attempts trong một operation | Tưởng một server call mất 30 giây |
| Client processing time | JSON parse/UI rendering | Tưởng network rất chậm |
| Per-zone/per-version histograms | Hotspots, deployments | Dùng average che tail |

### 9.3. Percentiles và histogram

Giả sử trong một phút:

```text
9.000 requests < 100 ms
900 requests   100-500 ms
100 requests   5-10 s
```

Average có thể không phản ánh trải nghiệm của nhóm 1% chậm nhất. Theo dõi **p50, p90, p95, p99**, request rate, error rate theo **route/method/status/version/zone**, và latency histogram nếu có.

**Không** tạo label chứa full URL, token, order ID, session ID hoặc trace ID trong metrics; cardinality explosion và rò thông tin có thể xảy ra. Dùng route templates và tập labels có giới hạn.

### 9.4. “Từ client 10 s, server 50 ms”: điều tra phần ngoài server

Các giả thuyết hợp lý:

1. DNS/TCP/TLS/proxy connect tốn thời gian.
2. Gateway queue / WAF / rate limit / retry trước origin.
3. Response body download chậm.
4. Client đã retry nhiều lần nhưng server log chỉ một attempt.
5. Client parser hoặc browser main thread block.
6. Clock mismatch khiến phép trừ timestamp sai.
7. Server duration đo từ controller entry, bỏ qua thời gian trước đó ở accept queue.

**Bằng chứng chọn lọc:** client phase timings, gateway timestamps/durations, connection reuse, attempt IDs, response size, UI parse timing, time sync. Không kết luận “server không có lỗi” chỉ vì controller span 50 ms.

### 9.5. Timeout ở mỗi tầng

```text
Client overall deadline:        12 s
Edge gateway upstream timeout:   8 s
Origin HTTP timeout:            15 s
DB query timeout:               20 s
```

Nếu edge timeout 8 giây nhưng origin vẫn chạy 15 giây, client có thể nhận 504 trong khi origin **chưa hủy** work. Với POST, đây là rủi ro double side effect khi retry.

**Bằng chứng:** timeout config theo từng hop, actual elapsed, cancellation propagation, origin transaction/commit state, request IDs. **Không chữa bằng tăng mọi timeout lên rất lớn** nếu nguyên nhân là queue/retry storm hoặc resource exhaustion.

### 9.6. Retry amplification và jitter

Giả sử SDK, gateway và downstream client mỗi tầng cho tối đa 3 attempts:

```text
SDK: 3
  Gateway: 3 per inbound attempt
    Downstream: 3 per gateway upstream attempt
Worst-case possible downstream requests: 3 × 3 × 3 = 27
```

Con số 27 là **kịch bản biên nếu tất cả lớp thực hiện đủ attempts**; không phải mọi request chắc chắn tạo 27 calls. Thực tế còn phụ thuộc method, status, timeout, retry policies và circuit breakers.

Thu thập **attempt count ở từng tầng**, idempotency key/operation ID, backoff intervals, `Retry-After`, concurrent in-flight requests và queue metrics. Chọn retry owner/budget rõ, exponential backoff với jitter, deadline và cancellation; **không retry POST có side effect một cách mù quáng**.

### 9.7. Rate limit không mặc định là lỗi authentication

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Length: 0

```

`Retry-After` có thể là **delay-seconds hoặc HTTP-date**. Đọc đúng grammar; không dùng `split(",")` với HTTP-date chứa dấu phẩy. Nếu overall deadline chỉ còn 5 giây, client có thể **dừng** thay vì đợi 30 giây. Không đổi API key/token để lách quota.

### 9.8. Khi client cancel, origin có dừng không?

Một user đóng tab hoặc HTTP client timeout có thể hủy chờ response. Nhưng job/DB transaction có thể tiếp tục nếu hệ thống không propagate cancellation hoặc side effect đã được commit.

Đừng tự ghi “cancelled” là “rolled back”; hãy tách:

```text
client_wait_cancelled = true
gateway_downstream_stream_closed = true
origin_handler_cancelled = unknown
db_transaction_committed = unknown
```

Chỉ ghi trạng thái business cuối khi có dữ liệu kiểm chứng từ origin/operation record.

## 10. HTTP/1.1, HTTP/2 và HTTP/3: khi lỗi nằm ở framing/stream

Các HTTP versions chia sẻ **method, URI semantics, status code và phần lớn field semantics**, nhưng cách truyền thông điệp khác nhau. Bằng chứng “wire-level” vì thế cũng khác.

### 10.1. Bảng so sánh bằng chứng

| Khía cạnh | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Request/response start | Textual request/status line | Pseudo-headers như `:method`, `:status` | Pseudo-headers, QPACK |
| Framing/body | Content-Length, chunked, connection close theo quy tắc | Binary frames, DATA/END_STREAM | HTTP/3 frames qua QUIC streams |
| Multiplexing | Thường tuần tự/pipelining có giới hạn | Nhiều streams trên một connection | Nhiều streams trên QUIC connection |
| Transport | TCP, thường TLS với HTTPS | TCP+TLS cho HTTPS | QUIC+TLS 1.3 |
| Connection/stream errors | TCP reset/close, parser errors | RST_STREAM, GOAWAY, flow control | QUIC/H3 stream/connection errors |
| Status quan sát | `HTTP/1.1 502 Bad Gateway` | `:status: 502` | `:status: 502` |
| Chẩn đoán header size | Header count/length/431 | Header-list size/HPACK, stream error | Header-list size/QPACK, H3 error |

Một `HTTP/2 RST_STREAM` không phải HTTP status `500`. Client có thể nhận stream reset **trước khi có `:status`**, hoặc sau khi đã nhận final headers. Cần phân biệt **“đã có response headers”** và **“response body hoàn tất”**.

### 10.2. HTTP/1.1: Content-Length và chunked framing

Ví dụ response có length:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 30

{"orderId":812,"status":"NEW"}
```

Nếu header khai 28 bytes nhưng server gửi ít hơn, client có thể phát hiện **premature EOF/truncated body** theo framing. Điều tra:

- Actual bytes và declared Content-Length.
- Connection close trước khi body hoàn chỉnh.
- Gateway/body transformation.
- Compression làm thay đổi content length nhưng header không cập nhật.
- HTTP parser behavior, request smuggling risk nếu framing headers mâu thuẫn.

**Không tự xây request có cả Content-Length và Transfer-Encoding mâu thuẫn**. Ở HTTP/1.1, các quy tắc framing cần được triển khai chính xác; request smuggling có thể khai thác sự khác nhau giữa frontend/backend parsers.

### 10.3. HTTP/1.1: chunked không có Content-Length bắt buộc

```http
HTTP/1.1 200 OK
Transfer-Encoding: chunked
Content-Type: text/plain

5
hello
0

```

Đây là ví dụ minh họa đơn giản một chunk 5 bytes và zero-size final chunk (trên wire dùng CRLF theo grammar). Nếu stream kết thúc trước chunk cuối hoặc trailer xử lý sai, client có thể nhận lỗi framing.

Không lấy “không có Content-Length” làm bằng chứng response bị lỗi; một response HTTP/1.1 có thể có framing hợp lệ khác.

### 10.4. HTTP/2: GOAWAY và retry có điều kiện

Khi server gửi GOAWAY, client cần xét **last stream ID** và trạng thái streams để biết request nào đã hoặc chưa thể được xử lý theo protocol. Không tự phát lại mọi POST đang pending.

**Bằng chứng:** GOAWAY error code, last stream ID, stream state, request method, body replayability, logical operation ID, server-side commit status. Với GET safe/idempotent có thể retry bounded; với POST side effect cần idempotency/reconciliation.

### 10.5. HTTP/2 stream reset sau response headers

```text
Client sees :status: 200
Client receives 1500 bytes of DATA
Stream receives RST_STREAM
JSON expected 10000 bytes
```

Vấn đề là **response representation chưa hoàn chỉnh**, dù client đã nhận status 200. Không lưu body một phần như JSON hợp lệ vào cache hoặc business state.

Nếu client parser lỗi, điều tra stream reset/flow control/connection churn trước khi sửa serializer của origin.

### 10.6. HTTP/3: QUIC không làm 5xx biến mất

HTTP/3 chạy trên QUIC, có QUIC/TLS handshake, loss recovery và stream mechanics khác TCP. Các tình huống:

```text
QUIC handshake failure         -> có thể chưa có HTTP response
HTTP/3 :status: 503            -> có HTTP response
HTTP/3 stream reset after 200  -> body có thể bị cắt
```

**Bằng chứng:** protocol selected, QUIC transport error, HTTP/3 stream state, response status nếu có, origin/gateway logs và retry attempts.

Đừng bảo rằng 503 là “lỗi QUIC” chỉ vì client đang dùng HTTP/3; 503 vẫn là HTTP semantics.

### 10.7. 421 Misdirected Request và connection coalescing

Một client HTTP/2 có thể tái sử dụng connection cho nhiều authorities khi được phép theo security/protocol rules. Nếu server không thể phục vụ authority của request trên connection đó, có thể trả:

```text
:status: 421
```

**Bằng chứng:** `:authority`/Host, TLS SNI, negotiated protocol, certificate authority coverage, connection reuse/coalescing decision và route tại LB. Không tự suy JWT sai.

### 10.8. Headers trong HTTP/2/3 không giống HTTP/1.1 text

Ví dụ logic:

```text
:method: GET
:scheme: https
:authority: api.example.test
:path: /v1/orders/812
authorization: Bearer <REDACTED>
```

Trên wire, HTTP/2 dùng **HPACK** và HTTP/3 dùng **QPACK** cho field sections, không có textual request line nguyên dạng này. Một packet capture encrypted cũng **không tự nhìn thấy header values** mà không có quy trình giải mã hợp pháp/trust phù hợp.

Không bật TLS key logging hoặc decrypt production traffic tùy tiện để điều tra một status; ưu tiên logs/traces đã redact và metadata protocol.

### 10.9. Connection pool, keep-alive và stale connection

Sau một thời gian idle, server/LB có thể đóng connection trong khi client tưởng nó còn reuse được. Attempt tiếp theo có thể reset trước headers; một HTTP client có thể retry theo policy.

Thu thập **connection age, idle duration, max idle, LB idle timeout, pool pending/active**, số requests per connection và stream reset codes. Nếu chỉ request đầu tiên sau một khoảng idle dài bị lỗi, stale connection là giả thuyết đáng ưu tiên hơn nhận định “toàn bộ order service hỏng”.

**Không tự mở hàng nghìn connections mới** để khắc phục khi pool đã cạn; cần điều chỉnh lifecycle/timeouts và stream/body cleanup.

## 11. Ghi log, metrics và distributed traces có thể đối chiếu

Ba tín hiệu trả lời câu hỏi khác nhau:

- **Logs:** sự kiện rời rạc cụ thể, reason code, request ID, policy/exception category.
- **Metrics:** tỷ lệ, phân phối, xu hướng, saturation theo thời gian và các phân nhóm hữu hạn.
- **Traces:** đường đi qua services/hops, timing và quan hệ cha–con của các operations khi propagation hoạt động.

Không có một tín hiệu nào đơn lẻ giải thích mọi sự cố.

### 11.1. Log event an toàn

```json
{
  "timestamp": "2026-11-29T10:01:00Z",
  "event": "http_request_complete",
  "service": "orders-api",
  "route": "GET /v1/orders/{orderId}",
  "method": "GET",
  "httpVersion": "2",
  "status": 504,
  "durationMs": 8002,
  "requestId": "req-9f31",
  "traceId": "example-trace-ref",
  "errorClass": "upstream_timeout",
  "proxyOrGateway": "edge-a",
  "attempt": 1
}
```

Đây là schema minh họa, không phải các tên thuộc tính bắt buộc trong một chuẩn observability cụ thể. `traceId` ở đây là placeholder, không phải W3C trace ID hợp lệ.

**Không** log raw `Authorization`, `Cookie`, `Proxy-Authorization`, request body, signed URL hay query chứa credentials. Với error exceptions, cân nhắc log **exception class và safe code** trước khi ghi `message`/stack trace có thể chứa URL/secret.

### 11.2. Metrics nên phản ánh tỷ lệ và phân bố

Ví dụ tập metrics logic:

```text
http_requests_total{
  service="orders-api",
  route="/v1/orders/{orderId}",
  method="GET",
  status_class="5xx"
}

http_request_duration_seconds_bucket{
  service="orders-api",
  route="/v1/orders/{orderId}",
  le="1.0"
}

http_client_retry_attempts_total{
  dependency="inventory-api",
  reason="timeout"
}

http_client_connection_pool_pending{
  dependency="inventory-api"
}
```

Nhãn/tên metrics trên là ví dụ cho bài học. Với công cụ đo thực tế, chọn names/units và semantic conventions của phiên bản thư viện đang dùng, không coi chúng là tên API cố định.

**Không đưa user ID, order ID, raw URL, token, IP riêng hoặc trace ID thành nhãn metrics có cardinality cao**. Dùng route templates, service/region/status class và nhóm lỗi có giới hạn.

### 11.3. RED và USE theo đúng vị trí

Đối với request-serving services có thể theo dõi:

- **R — Rate:** requests/second theo route, method, region.
- **E — Errors:** tỷ lệ lỗi theo status, reason code/exception, bỏ qua hoặc tách các `4xx` do client/policy khi phân tích reliability theo SLO.
- **D — Duration:** latency histograms và percentiles.

Đối với resources:

- **Utilization:** CPU, memory, pool occupancy, queue capacity.
- **Saturation:** pending work, blocked threads, connection waits, rejected jobs.
- **Errors:** I/O errors, out-of-memory, rejected connections, parse failures.

Không gom mọi 4xx vào “server down”: 401 do client thiếu credential hoặc 422 input sai cần được nhìn khác 5xx do lỗi hạ tầng. Tùy SLO, một số 4xx từ WAF/proxy policy có thể là sự cố người dùng; phải định nghĩa counting rules nhất quán.

### 11.4. W3C Trace Context và parent–child spans

Một HTTP request có thể mang:

```http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
tracestate: vendor=opaque-value
```

`traceparent` gồm version, trace-id, parent-id và flags theo **W3C Trace Context**; ví dụ trên minh họa cú pháp. Client/server middleware cần validate/sanitize và có thể sinh context mới theo trust policy, không tin mọi trace context từ Internet như identity đã xác minh.

Trace có thể gồm:

```text
trace=4bf92f...
  Client GET orders                  10.0 s
    Edge gateway                     8.0 s
      Orders service                 7.9 s
        Inventory service            7.7 s
          DB connection pool wait    7.4 s
```

Nếu spans chính xác, đây là bằng chứng giả thuyết **chờ DB pool** mạnh hơn “JSON serialization chậm”. Tuy nhiên cần đối chiếu logs/metrics vì spans có thể thiếu do sampling, context propagation mất hoặc instrumentation bắt đầu/kết thúc ở nơi khác.

### 11.5. Trace không được trở thành đường rò secret

Không đưa vào span attributes hoặc baggage:

```text
http.url=https://api.example.test/orders?token=<SECRET>
http.request.header.authorization=Bearer <SECRET>
http.response.header.set_cookie=__Host-session=<SESSION_ID>
```

Nên dùng:

```text
http.request.method=GET
http.route=/v1/orders/{orderId}
http.response.status_code=504
server.address=api.example.test
error.type=upstream_timeout
```

Các tên attributes thay đổi theo semantic conventions thực tế, nhưng **mục đích không thay**: giữ metadata phân biệt nguyên nhân, không thu thập credentials hoặc PII không cần thiết.

### 11.6. Sampling làm biến mất một phần bằng chứng

Trace sampling có thể:

- Bỏ một request cụ thể khỏi trace store.
- Giữ một số spans ở gateway nhưng mất propagation sang service.
- Ưu tiên errors hoặc slow traces nếu được cấu hình.
- Không thu được work bất đồng bộ xảy ra sau response.

Đừng kết luận “không có dependency call” chỉ vì không thấy span downstream. Kiểm tra sampling decision, instrumentation coverage, trace context propagation và metrics/logs bổ sung.

### 11.7. Clock skew và timestamp normalization

```text
Gateway timestamp: 10:00:00.100Z
Origin timestamp: 09:59:59.900Z
```

Nếu đồng hồ không đồng bộ, trừ hai timestamps có thể tạo “negative latency”. Dùng **monotonic duration đo trong cùng process** cho latency của span; dùng timestamp UTC có timezone cho correlation cross-host, và giám sát NTP/time sync.

Không chỉnh sửa log timestamps để chúng “trông khớp”; ghi rõ uncertainty.

### 11.8. Correlation ID và idempotency key không có cùng nhiệm vụ

```text
trace_id:      nối các spans của một trace
request_id:    định danh request ở một ingress/hop
operation_id:  định danh ý định business logic
idempotency:   server dedupe cùng logical operation
```

Một 504 có thể đi kèm request ID ở gateway và một payment đã commit ở origin. Nếu có operation/idempotency record, ta mới biết **kết quả business**. Trace ID một mình **không phải** mã xác nhận thanh toán hay quyền đọc tài nguyên.

## 12. Mười ca điều tra từ triệu chứng tới bằng chứng

Mỗi ca dưới đây trình bày **điều quan sát được**, những **giả thuyết cạnh tranh**, bằng chứng phân biệt và cách viết kết luận **không vượt quá dữ liệu đã có**.

### Ca 1 — Browser “CORS error”, origin không có GET

**Quan sát:**

```text
Frontend fetch() rejects: TypeError: Failed to fetch
Network tab: OPTIONS /v1/orders/812 -> 401
Network tab: no actual GET /v1/orders/812
Origin controller logs: no GET entry
```

**Giả thuyết:** preflight bị gateway authentication chặn, hoặc CORS response thiếu allow headers.

**Bằng chứng:** OPTIONS response status và `Access-Control-Allow-*`, gateway rule logs, request `Origin`, `Access-Control-Request-*` và browser console. Ở đây đã thấy **OPTIONS 401** và **GET không được gửi**; không nên gọi đó là “Orders API GET trả 401 vì token hết hạn”.

**Kết luận trong phạm vi ca giả định:** preflight bị từ chối trước GET; cần sửa chính sách CORS/preflight của gateway theo yêu cầu bảo mật, không làm mới access token của GET một cách mù quáng.

### Ca 2 — 504 ở edge nhưng payment đã commit

**Quan sát:**

```text
Client POST /v1/payments operation=pay-812
Edge gateway: status=504, elapsed=8.000 s
Origin: request accepted, DB commit at 9.200 s
Client: timeout/504, no payment ID in response
```

**Giả thuyết:** edge upstream timeout ngắn hơn thời gian xử lý thực tế; origin tiếp tục chạy sau khi client không còn chờ.

**Bằng chứng:** correlation request/operation IDs, gateway timeout configuration, origin transaction audit, database commit record và idempotency key.

**Kết luận:** **HTTP 504 ở client không đồng nghĩa payment thất bại**. Nếu retry POST với một key mới, có nguy cơ tạo payment thứ hai. Cần reconcile operation qua một status endpoint/record đáng tin, áp dụng idempotency và đánh giá deadline/cancellation.

### Ca 3 — 401 lặp lại dù đã refresh token

**Quan sát:**

```text
GET /orders/812 -> 401 invalid_token
Token manager refresh -> access token T2
GET with T2 -> 401 invalid_token
```

**Giả thuyết:**

- Token T2 sai audience cho Orders API.
- Proxy/CDN/gateway còn cache 401 sai policy.
- Authorization server và resource server cấu hình issuer/key không khớp.
- Client thực tế vẫn gửi token cũ do race/stale state.

**Bằng chứng:** challenge error code, sanitized token metadata/issuer/audience **đã được verify ở hệ thống tin cậy**, token family/generation ID an toàn, Authorization presence tại gateway (không raw value), cache-status/response source và request IDs.

**Kết luận hợp lý:** một vòng refresh không giải quyết được; **dừng vòng 401**, điều tra token usage/caching/issuer. Không log token để “so sánh T1/T2”.

### Ca 4 — 403 chỉ xảy ra với một order

**Quan sát:**

```text
Alice GET /orders/812 -> 200
Alice GET /orders/913 -> 403 or masked 404
Same valid Bearer token
```

**Giả thuyết:** object-level/tenant authorization khác nhau, hoặc WAF route-specific rule.

**Bằng chứng:** trusted policy decision reason code, route/resource tenant metadata có kiểm soát, gateway emitter logs, resource ownership **chỉ trong audit được phép**.

**Kết luận:** không mặc định token hết hạn vì một endpoint bị từ chối. **Không trả email chủ sở hữu object 913 cho Alice** chỉ để giải thích.

### Ca 5 — HTTP 200 nhưng parser báo “Unexpected end of JSON”

**Quan sát:**

```text
HTTP status: 200
Content-Type: application/json
Content-Length: 30000
Bytes received: 4000
Connection reset during body read
```

**Giả thuyết:** truncated response do origin/intermediary close, body streaming failure hoặc size/timeout constraints.

**Bằng chứng:** declared/received bytes, stream completion/error, gateway upstream bytes, origin response flush/exception logs, Content-Encoding và connection lifecycle.

**Kết luận:** đây không phải “JSON schema không hợp lệ” đơn thuần; **representation chưa đến đủ**. GET đúng safe semantics có thể retry bounded, nhưng không cache JSON một phần.

### Ca 6 — Chỉ HTTP/2 có lỗi, HTTP/1.1 không

**Quan sát:**

```text
HTTP/1.1 GET -> 200
HTTP/2 GET -> stream RST_STREAM before response body complete
Same endpoint, similar payload and client network
```

**Giả thuyết:** HTTP/2 flow control, stream limit, gateway translation, connection reuse hoặc implementation bug ở một hop.

**Bằng chứng:** actual negotiated ALPN/HTTP version, RST_STREAM error code, stream ID, GOAWAY events, proxy/LB HTTP/2 settings, affected payload sizes và connection pool telemetry.

**Kết luận:** có bằng chứng phân vùng theo protocol version; chưa đủ để kết luận chính xác hop nào tạo reset khi chưa đối chiếu gateway/origin logs.

### Ca 7 — GET cũ qua CDN, origin đã cập nhật

**Quan sát:**

```text
Origin order 812 state = SHIPPED, version v8
Client GET -> 200 state NEW, ETag "v7", Age: 43
CDN cache hit record exists
```

**Giả thuyết:** cache vẫn phục vụ bản còn fresh hoặc invalidation/TTL cấu hình không đúng kỳ vọng của sản phẩm.

**Bằng chứng:** `Cache-Control` TTL, Age, ETag, cache hit/miss, origin response version, invalidation timeline, tenant/auth isolation.

**Kết luận:** cache là lớp cần sửa chính nếu policy yêu cầu gần-real-time; không sửa database update hoặc browser JSON parser khi dữ liệu mới đã có ở origin.

### Ca 8 — `200 HTML` thay cho API JSON

**Quan sát:**

```text
Client requested Accept: application/json
GET /api/orders/812 -> 302 Location: /login
Client automatically follows
Final response -> 200 Content-Type: text/html
JSON parser -> invalid character '<'
```

**Giả thuyết:** session expired/SSO redirect hoặc routing/gateway rewrite sang login page.

**Bằng chứng:** redirect chain, final URL/path, session cookie presence (không giá trị), source of 302, content type.

**Kết luận:** final HTTP 200 là login page, **không phải order JSON**. Cần client/API contract rõ về authentication failure và redirect handling.

### Ca 9 — 429 tăng mạnh nhưng lượng người dùng không tăng

**Quan sát:**

```text
External traffic: roughly stable
Gateway counted requests: 6x normal
SDK release includes 3 retries on all 4xx/5xx
Downstream client also retries transient errors
```

**Giả thuyết:** retry amplification khiến origin/gateway bị rate-limit dù số người dùng không tăng.

**Bằng chứng:** attempts per logical operation theo các tầng, status sequences, retried methods, backoff/jitter, Retry-After, idempotency keys, release timeline.

**Kết luận:** cần **giới hạn retry owner/budget**, không xoay API keys để vượt quota; đánh giá tác động với POST side effects.

### Ca 10 — Ước đoán sai do trace sampling

**Quan sát:**

```text
Gateway: requestId req-9f31 status=500
Origin service logs: error=DEPENDENCY_TIMEOUT
Trace UI: no dependency span shown
Sampling rate: 1%
```

**Giả thuyết cạnh tranh:** dependency không được instrument, context không propagate, span không sampled hoặc exception xảy ra trước span creation.

**Bằng chứng:** sampling policy, trace flags, service logs quanh request ID, dependency error metrics, instrumentation coverage.

**Kết luận:** “không thấy dependency span” **không đủ phủ nhận** service log về dependency timeout. Cần corroboration bằng metrics/logs; nếu production tracing thiếu coverage, đó là **bằng chứng còn thiếu**, không phải chứng cứ dependency không được gọi.

### 12.1. Mẫu viết kết luận sau mỗi ca

Một báo cáo tốt có thể dùng:

```text
Quan sát:
  [đường dẫn template, method, status/exception, cửa sổ thời gian]

Bằng chứng khớp:
  [client log, gateway log, origin span, response metadata]

Bằng chứng chưa có:
  [sampling gap, dependency status, exact commit time]

Giả thuyết được ưu tiên:
  [xảy ra ở hop nào; vì sao]

Giả thuyết bị bác bỏ:
  [bằng chứng cho thấy không khớp]

Ảnh hưởng:
  [user/route/zone/attempt rate]

Hành động an toàn:
  [rollback/policy/config fix/mitigation nếu đã được phê duyệt]

Kiểm chứng sau sửa:
  [status/latency/error rate, trace evidence, idempotency]
```

**Tránh:** “Đã tìm ra root cause” khi bằng chứng chỉ xác nhận lớp phát lỗi trung gian. Có thể kết luận “gateway timeout confirmed; upstream saturation under investigation” để phản ánh chính xác mức chắc chắn.

## 13. Dụng cụ thực hành: cURL và cách đọc output không lộ secret

Các lệnh dưới đây dùng cú pháp shell Unix và domains giả định. Chỉ chạy trên môi trường được phép; không dùng production token trong CLI trace. Một số tùy chọn/write-out variables phụ thuộc **phiên bản cURL**, nên kiểm tra help của bản đang sử dụng.

### 13.1. Lấy status, HTTP version và thời gian tổng

```bash
curl --http1.1 --max-time 15 \
  -sS -o /dev/null \
  -w 'status=%{http_code} version=%{http_version} total=%{time_total}\n' \
  'https://api.example.test/v1/orders/812'
```

Nếu nhận:

```text
status=401 version=1.1 total=0.132
```

thì có response 401, không phải transport timeout. Muốn xem challenge header, dùng một môi trường test và **lọc/redact** các headers nhạy cảm trước khi chia sẻ.

### 13.2. Phân rã DNS, connect, TLS, first byte và total

```bash
curl --http1.1 --max-time 20 \
  -sS -o /dev/null \
  -w 'dns=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total}\n' \
  'https://api.example.test/v1/orders/812'
```

Các biến thời gian này theo định nghĩa của cURL thường là **mốc tích lũy từ đầu transfer**, không phải luôn là duration riêng của từng pha. Ví dụ:

```text
dns=0.015 connect=0.044 tls=0.138 ttfb=1.450 total=1.510
```

Từ đó có thể ước tính:

```text
DNS completion at 0.015s
TCP connect completion at 0.044s
TLS complete at 0.138s
First byte at 1.450s
Transfer total at 1.510s
```

Nhưng với proxy/redirect/connection reuse, các mốc này không nhất thiết mô tả một kết nối đơn giản; đọc documentation của đúng cURL build trước khi kết luận pha chậm.

### 13.3. Kiểm tra Content-Type mà không in body

```bash
curl --http1.1 --max-time 10 \
  -sS -o /dev/null \
  -w 'status=%{http_code} content_type=%{content_type} bytes=%{size_download}\n' \
  'https://api.example.test/v1/orders/812'
```

Nếu output:

```text
status=200 content_type=text/html; charset=utf-8 bytes=1850
```

trong khi client mong JSON, cần kiểm tra redirect/route/gateway, không chỉ sửa JSON parser.

### 13.4. HEAD, không yêu cầu JSON body

```bash
curl --http1.1 --max-time 10 -I \
  'https://api.example.test/v1/orders/812'
```

`-I` gửi HEAD; response không có content body theo HTTP semantics. Một endpoint có thể trả 401 cho HEAD, và headers vẫn mang challenge đúng policy. Không ghi `Authorization` hoặc `Set-Cookie` khi copy output sang ticket.

### 13.5. So sánh HTTP/1.1 và HTTP/2 khi được hỗ trợ

```bash
curl --http1.1 --max-time 10 \
  -sS -o /dev/null \
  -w 'h1 status=%{http_code} version=%{http_version}\n' \
  'https://api.example.test/v1/orders/812'

curl --http2 --max-time 10 \
  -sS -o /dev/null \
  -w 'h2 status=%{http_code} version=%{http_version}\n' \
  'https://api.example.test/v1/orders/812'
```

`--http2` yêu cầu hỗ trợ HTTP/2 ở build, và ALPN/server negotiation mới xác định HTTP version thực nhận. Không mặc định một flag bảo đảm HTTP/2 trên mọi môi trường. Với HTTP/3, cần build và network hỗ trợ QUIC; không tự tạo giả thiết lỗi nếu bản cURL không hỗ trợ.

### 13.6. Không vô tình follow redirect khi muốn đo hop đầu

```bash
curl --http1.1 --max-time 10 \
  -sS -o /dev/null \
  -w 'first_hop_status=%{http_code}\n' \
  'https://api.example.test/v1/orders/812'
```

Không thêm `-L` trong phép đo **first hop**. Nếu đang điều tra redirect chain, dùng một công cụ/harness được phép ghi **status + sanitized Location host/path** cho từng hop. Không in signed URL/query có token.

### 13.7. Proxy CONNECT status khác final HTTP status

Một số phiên bản cURL cung cấp `%{http_connect}` để quan sát CONNECT:

```bash
curl --http1.1 --max-time 15 \
  --proxy http://proxy.example.test:3128 \
  -sS -o /dev/null \
  -w 'connect=%{http_connect} final=%{http_code}\n' \
  'https://api.example.test/v1/orders/812'
```

Nếu CONNECT trả 407, cần điều tra **proxy authentication**, không mặc định GET tới Orders API đã được gửi. Cấu hình proxy credentials theo policy; **không** đưa origin Bearer token vào `Proxy-Authorization`.

### 13.8. Tránh leak khi dùng cURL

Không thực hiện:

```bash
# CỐ Ý SAI: secret có thể vào URL, history, logs, process arguments.
curl 'https://api.example.test/orders?access_token=<REAL_TOKEN>'

# CỐ Ý KHÔNG KHUYẾN NGHỊ: bỏ xác minh chứng chỉ.
curl --insecure 'https://api.example.test/orders'
```

Khi phải thử Bearer sandbox token theo API contract, dùng `Authorization` header, token provider được kiểm soát và **không chia sẻ `-v`/`--trace` thô**. Với shell environment/process arguments, vẫn có rủi ro lộ, nên không coi header truyền qua CLI là biện pháp bảo vệ tuyệt đối.

### 13.9. cURL exit code tách khỏi HTTP status

```text
curl: (6) Could not resolve host  -> DNS
curl: (7) Failed to connect      -> connect
curl: (28) Operation timed out   -> timeout; cần biết phase
curl: (35) SSL connect error     -> TLS/connect
curl: (60) Certificate problem   -> certificate verification
```

Đây là các nhóm thông điệp thường gặp, nội dung cụ thể thay đổi theo build/platform. Nếu dùng `--fail` hoặc `--fail-with-body`, cURL có thể đổi exit code cho HTTP error; không trộn **CLI exit code** với **HTTP response status** trong incident record.

### 13.10. Một phép thử cURL không đại diện toàn bộ user population

cURL chạy trên server/terminal có thể dùng DNS, proxy, CA trust, IPv4/IPv6 path, HTTP version và credentials khác browser. Khi cURL thành công nhưng browser lỗi, **so sánh môi trường** thay vì kết luận browser sai. Khi staging thành công nhưng production lỗi, so sánh network zones, configs, deploy versions và traffic shapes.

## 14. Java 11 HttpClient: ghi status/exception và elapsed time một cách an toàn

Java `java.net.http.HttpClient` cho phép thu thập **HTTP status khi có response** và phân loại **transport exceptions** khi request không hoàn thành. Mẫu sau chỉ gọi GET tới tên miền giả định và **không ghi token/URL query/body** vào log. Token nếu cần được lấy từ môi trường sandbox theo chính sách riêng.

### 14.1. Mã minh họa

```java
import java.io.IOException;
import java.net.ConnectException;
import java.net.URI;
import java.net.UnknownHostException;
import java.net.http.HttpClient;
import java.net.http.HttpConnectTimeoutException;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import java.util.UUID;
import javax.net.ssl.SSLHandshakeException;

public final class SafeHttpTriage {
    private static final String ROUTE =
            "GET /v1/orders/{orderId}";

    static String elapsedMs(long beginNanos) {
        long millis = Duration.ofNanos(
                System.nanoTime() - beginNanos).toMillis();
        return Long.toString(millis);
    }

    static void record(
            String requestId, String outcome,
            String statusOrError, long beginNanos) {
        System.out.println(
                "requestId=" + requestId
                + " route=" + ROUTE
                + " outcome=" + outcome
                + " result=" + statusOrError
                + " durationMs=" + elapsedMs(beginNanos));
    }

    public static void main(String[] args) {
        String sandboxAccessToken = System.getenv("ACCESS_TOKEN");

        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest.Builder builder = HttpRequest.newBuilder()
                .uri(URI.create(
                        "https://api.example.test/v1/orders/812"))
                .timeout(Duration.ofSeconds(10))
                .header("Accept",
                        "application/json, application/problem+json")
                .GET();

        // Header này chỉ được thêm khi đã có sandbox token phù hợp.
        // Không bao giờ log token hoặc request.headers().
        if (sandboxAccessToken != null
                && !sandboxAccessToken.isBlank()) {
            builder.header("Authorization",
                    "Bearer " + sandboxAccessToken);
        }

        HttpRequest request = builder.build();
        String requestId = UUID.randomUUID().toString();
        long started = System.nanoTime();

        try {
            // Tiêu thụ response body hữu hạn, không dump body ra logs.
            HttpResponse<Void> response = client.send(
                    request, HttpResponse.BodyHandlers.discarding());

            int status = response.statusCode();
            String contentType = response.headers()
                    .firstValue("Content-Type").orElse("none");
            // Ví dụ log Content-Type; production cần giới hạn
            // độ dài/chars nếu server/header không tin cậy.
            if (contentType.length() > 80) {
                contentType = "overlong";
            }

            record(requestId, "http_response",
                    "status_" + status, started);
            System.out.println(
                    "requestId=" + requestId
                    + " contentTypePresent="
                    + !"none".equals(contentType));

            if (status == 401) {
                System.out.println("Investigate origin authentication");
            } else if (status == 403) {
                System.out.println("Investigate policy/authorization");
            } else if (status == 429) {
                System.out.println("Investigate quota/retry budget");
            } else if (status == 502 || status == 504) {
                System.out.println("Correlate gateway/upstream evidence");
            } else if (status == 200) {
                System.out.println("HTTP success; body still needs contract validation");
            }
        } catch (HttpConnectTimeoutException ex) {
            record(requestId, "transport_failure",
                    "connect_timeout", started);
        } catch (HttpTimeoutException ex) {
            record(requestId, "transport_failure",
                    "request_timeout", started);
        } catch (UnknownHostException ex) {
            record(requestId, "transport_failure",
                    "dns_resolution", started);
        } catch (SSLHandshakeException ex) {
            record(requestId, "transport_failure",
                    "tls_handshake", started);
        } catch (ConnectException ex) {
            record(requestId, "transport_failure",
                    "connect_failure", started);
        } catch (IOException ex) {
            // Thư viện có thể wrap cause; production classifier
            // cần duyệt exception chain đã kiểm soát.
            // Không in ex.getMessage() hoặc request object.
            record(requestId, "transport_failure",
                    "io_" + ex.getClass().getSimpleName(), started);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            record(requestId, "cancelled",
                    "interrupted", started);
        }
    }
}
```

### 14.2. Ý nghĩa của mẫu và những giới hạn

- Java 11 `HttpClient.send()` thường trả `HttpResponse` cho status `401/403/500`; các status đó **không tự ném IOException**.
- `HttpConnectTimeoutException` là một dạng timeout thuộc quá trình connect, khác timeout toàn request.
- `UnknownHostException`, `SSLHandshakeException` hoặc `ConnectException` có thể được **thư viện wrap trong IOException khác**, nên sample không bảo đảm classifier lúc nào cũng bắt loại exception chuyên biệt.
- `HttpResponse.BodyHandlers.discarding()` đọc/bỏ body mà không parse JSON; vì vậy ví dụ **không phát hiện JSON malformed/truncated ở tầng ứng dụng**. Muốn đo bytes/body completeness cần body subscriber có giới hạn và lifecycle rõ.
- `Duration.ofNanos(System.nanoTime()-start)` thích hợp cho elapsed time trong process; không dùng wall clock để đo latency nếu đồng hồ có thể đổi.
- `Redirect.NEVER` giúp không tự chuyển Bearer credential qua Location sang host khác.
- Không lưu `Authorization` hoặc raw URL/body vào diagnostics; bản thân URL hiện tại không có secret, nhưng thiết kế log vẫn dùng **route template**.
- Production cần đo phase timings/connection details từ instrumentation HTTP client/network stack nếu thật sự cần. Mẫu này đo **total elapsed time**, không biết DNS/TCP/TLS riêng.

### 14.3. Có thể log response headers nào?

Không dump:

```java
// CỐ Ý KHÔNG KHUYẾN NGHỊ:
// System.out.println(request.headers().map());
// System.out.println(response.headers().map());
```

Vì headers có thể chứa `Authorization`, `Cookie`, `Set-Cookie`, `Location` chứa signed URL hoặc dữ liệu riêng. Chỉ log **safe allowlist** như status, content type đã chuẩn hóa, payload size, retry hint (khi không nhạy cảm) và request ID.

Một hostname/request ID tự khai cũng có thể chứa ký tự điều khiển hoặc quá dài; hạn chế length/charset, structured logging và escaping để tránh log injection.

### 14.4. Không làm cho request mang side effect chỉ để “đo thử”

Ví dụ chỉ dùng GET. **Không đổi thành POST /payments rồi tự retry vài lần** trong môi trường thật. Nếu phải test failure after commit, dùng sandbox có idempotency key và side-effect isolation, hoặc harness giả lập gateway/origin.

### 14.5. HTTP/2 negotiation không phụ thuộc chỉ vào Java version

Java `HttpClient` có khả năng sử dụng HTTP/2 khi cấu hình/hạ tầng hỗ trợ; protocol thực có thể là HTTP/1.1 do negotiation/proxy. Khi điều tra, ghi `response.version()` nếu đã nhận response và cần biết version:

```java
// Có thể thêm bên trong nhánh đã có HttpResponse:
// System.out.println("version=" + response.version());
```

Không tự ghi “HTTP/2” chỉ vì builder mặc định hoặc client được cấu hình request HTTP/2.

## 15. Browser DevTools: tách lỗi mạng, preflight, redirect và JavaScript

Browser không phải một raw HTTP client thông thường: có **CORS, cookie policy, service worker, mixed content, cache, extensions và network stack**. Người điều tra phải xác định **phần nào được JavaScript nhìn thấy** so với những gì browser network layer đã xử lý.

### 15.1. Hướng dẫn xem Network không cần chụp secret

Khi user cho phép kiểm tra DevTools:

1. Mở **Network**, xác định request theo **method + route + thời gian**.
2. Xem status trong công cụ và **loại resource type** (fetch, document, preflight).
3. Tìm redirect chain nếu request đã đổi URL.
4. Xem Timing để phân biệt queuing, DNS, connect, SSL, waiting, download nếu browser cung cấp.
5. Xem response Content-Type, cache indicators và size; **không export nguyên headers/body chứa cookies/tokens**.
6. Kiểm tra OPTIONS preflight có được gửi và trả về đúng CORS headers không.
7. Kiểm tra Console cho TLS, mixed content, CORS, content-security-policy và JavaScript exception.
8. Kiểm tra service worker/cache behavior nếu request được xử lý local.

Tùy browser/version, tên tab và timing breakdown có thể khác. **HAR export thường có thể chứa URL, cookies, Authorization và response body**, nên phải được làm sạch theo quy trình bảo mật trước khi chia sẻ.

### 15.2. “Failed to fetch” không chứng minh HTTP 401

```javascript
async function readOrder() {
  try {
    const response = await fetch("/v1/orders/812", {
      method: "GET",
      headers: { "Accept": "application/json" },
      redirect: "error"
    });

    if (response.status === 401) {
      return { kind: "auth_failure" };
    }
    if (response.status === 403) {
      return { kind: "permission_denied" };
    }
    if (response.status === 204) {
      return { kind: "no_content" };
    }
    if (!response.ok) {
      return { kind: "http_error", status: response.status };
    }

    const mediaType = (response.headers.get("Content-Type") || "")
      .split(";", 1)[0].trim().toLowerCase();
    if (mediaType !== "application/json") {
      return { kind: "wrong_representation", mediaType };
    }
    return { kind: "ok", data: await response.json() };
  } catch (error) {
    // Có thể là CORS/network/TLS/redirect/abort hoặc parse error.
    // Không in raw request credentials/cookies vào console.
    return { kind: "network_or_processing_failure" };
  }
}
```

**Cẩn trọng:** nhánh `catch` gom cả lỗi `response.json()` vào một kết quả để đơn giản; production cần tách **fetch rejection** (trước Response) và **body parse failure** (sau khi có Response) để không gọi một JSON error là network error.

### 15.3. Service worker và browser cache

Nếu Service Worker intercept request, response có thể được trả từ cache hoặc logic offline mà không đi đến origin. **Không có server log** khi offline cache hit là bình thường.

**Bằng chứng:** DevTools “from service worker/cache” indicators, service worker scope/version, cache storage keys, request mode, origin traffic metrics. Đừng sửa API gateway vì browser đang phục vụ representation cũ trong offline cache.

### 15.4. Navigation request khác XHR/fetch

Một trang web có thể redirect login về HTML document, trong khi fetch API cần JSON. Khi client nhận `200 text/html`:

- Tìm xem đó là navigation hay fetch.
- Xác định có redirect từ 401/session check không.
- Kiểm tra Accept/Content-Type, route và cookie policy.
- Không coi final 200 là API data success.

### 15.5. Preflight không mang quyền nghiệp vụ

`OPTIONS` CORS preflight thành công chỉ cho phép browser **thực hiện actual request theo CORS policy**. Origin vẫn cần AuthN/AuthZ khi nhận GET/POST thực.

Không gửi real access token vào preflight chỉ để “qua CORS”, và không dùng `Access-Control-Allow-Origin: *` cho mọi credentialed request. CORS response phải theo security policy cụ thể.

### 15.6. Browser timing không luôn bao gồm backend processing

DevTools timing là góc nhìn browser; một service worker, cache, proxy, HTTP/2 stream prioritization hoặc connection reuse có thể ảnh hưởng timing. Để xác nhận origin chậm, cần **gateway/origin spans** hoặc request-specific logs, không chỉ thanh “Waiting (TTFB)”.

## 16. Runbook điều tra sự cố HTTP theo mức ưu tiên

Một runbook tốt có thể được dùng ngay khi người vận hành chưa biết nguyên nhân. Nó phải có **các bước an toàn và kết quả quan sát được**, không phải “thử restart tất cả”.

### 16.1. Bước 0 — Xác định ảnh hưởng và an toàn trước

Ghi:

- **Ảnh hưởng:** bao nhiêu users/requests, routes, tenants, zones, versions?
- **Rủi ro dữ liệu:** có thể lộ dữ liệu cá nhân hoặc sai quyền qua cache không?
- **Rủi ro side effect:** có POST/payment/booking/operation được gửi lại nhiều lần không?
- **Mức độ khẩn cấp:** lỗi liên tục, tăng đột biến, chỉ ở sandbox hay production?
- **Thẩm quyền:** ai có quyền xem logs, thay đổi policy, thu hồi token, rollback?

Nếu có nghi vấn **data leakage, credential exposure hoặc duplicate payments**, áp dụng quy trình incident response có chủ sở hữu rõ. Không tái hiện bằng tài khoản/tokens thật nếu có thể dùng sandbox.

### 16.2. Bước 1 — Đặt một dòng mô tả có thể kiểm chứng

**Chưa đạt:**

```text
API chậm, có vẻ database lỗi.
```

**Đạt hơn:**

```text
Từ 10:00Z đến 10:15Z, GET /v1/orders/{id} tại zone-b
  trả 504 ~8% request, p95 ~8s;
  gateway x-request-id đã thu thập;
  các zone khác chưa thấy tăng lỗi tương tự.
```

Tránh nhập “root cause = database” trước khi có DB spans/metrics.

### 16.3. Bước 2 — Khoanh một mẫu tối thiểu, không chứa credential

Chọn một hoặc vài request IDs thuộc lỗi và một mẫu **control** thành công cùng route/client/zone gần thời điểm đó. So sánh:

```text
Failed:  req-9f31 zone-b GET /v1/orders/{id} 504 8s
Success: req-24bd zone-a GET /v1/orders/{id} 200 120ms
```

Một control tốt giúp phân biệt **điều gì thay đổi**: route, zone, HTTP version, proxy, payload size, token type, deployment version, cache hit.

### 16.4. Bước 3 — Chia lớp theo evidence

Trả lời:

1. DNS resolution có hoàn tất không?
2. Kết nối TCP/QUIC/TLS tới đúng endpoint có hoàn tất không?
3. Có forward proxy/CONNECT? Status của proxy là gì?
4. Có HTTP response status cuối không?
5. Status do edge/gateway hay origin tạo ra?
6. Origin có trace/log tương ứng không, và sampling/propagation hoạt động không?
7. Request đi đến app handler, DB, downstream nào?
8. HTTP response đã truyền **đủ body** tới client chưa?
9. Client có redirect/retry/cache parse behavior nào khác?
10. Business outcome có xác nhận được không?

Chỉ đi sâu một nhóm khi đã xác định lớp có bằng chứng mạnh.

### 16.5. Bước 4 — Chọn bằng chứng phân biệt hai giả thuyết

Ví dụ `504`:

```text
H1: Origin xử lý quá chậm.
H2: Gateway timeout ngắn và origin xử lý xong sau đó.

Evidence:
  Gateway upstream timeout=8s
  Origin handler elapsed=10s
  Origin completion after gateway deadline

Inference:
  H2 được củng cố; H1 có thể vẫn đúng ở mức
  "origin xử lý lâu hơn timeout".
```

Ví dụ 401 lặp:

```text
H1: Access token hết hạn.
H2: Gateway đang dùng token audience sai.
H3: Cached 401 không được phân biệt theo auth state.

Evidence:
  Token verifier reason code (an toàn)
  Gateway cache status + response source
  Client token generation identifier (không raw token)
```

Không lấy một phép đo vừa củng cố H1 làm bằng chứng rằng H2/H3 chắc chắn sai nếu chúng chưa được kiểm tra.

### 16.6. Bước 5 — Mitigation có ranh giới và rollback

Các hành động phụ thuộc bằng chứng:

| Xác nhận | Mitigation có thể cân nhắc | Tránh |
|---|---|---|
| Proxy 407 do account config | Sửa proxy credential/provider đúng policy | Gửi Bearer origin token tới proxy |
| TLS certificate lỗi | Sửa certificate/chain/SNI/trust | Tắt verification |
| CORS preflight 401 | Sửa route OPTIONS/preflight policy đúng security model | Cho phép mọi cross-origin credentials vô điều kiện |
| Gateway upstream timeout | Điều chỉnh deadline sau khi xử lý nguyên nhân chậm | Tăng tất cả timeouts vô hạn |
| Retry amplification | Giảm duplicate retries, budget/jitter, idempotency | Tăng retry count |
| Cache trả private data sai user | Ngăn phục vụ sai cache, sửa isolation và ứng cứu | Chỉ yêu cầu user xóa browser cache |
| 409 business conflict | Sửa UI/workflow, đọc trạng thái mới | Refresh token để ép thành 204 |
| DB pool saturation | Điều tra query/connection leak/limits | Tăng pool không giới hạn |

Chỉ thực hiện thay đổi vận hành khi có thẩm quyền; ghi **trước/sau**, phạm vi và kế hoạch rollback. Một restart có thể xóa cache/connection pool làm lỗi tạm biến mất nhưng **chưa xác nhận root cause**.

### 16.7. Bước 6 — Kiểm chứng sau sửa

Không kết luận “đã xử lý” chỉ vì một request thành công:

- Tỷ lệ lỗi theo route/zone/version trở về mức mục tiêu chưa?
- p95/p99 latency và queue/pool metrics ổn định chưa?
- Retry attempts per logical operation có giảm chưa?
- Không có data leakage/cross-tenant response qua cache?
- POST có side effect không tạo duplicate operation?
- Browser và server-to-server clients đều hoạt động theo policy?
- Có log/traces đủ phân biệt các lớp nếu lỗi tái diễn?
- Rollback/mitigation có gây lỗi status khác không?

### 16.8. Bước 7 — Báo cáo hậu kiểm theo dữ liệu

Một báo cáo hoàn chỉnh nên có:

```text
Sự cố:
  INC-... route/method, window UTC, impacted population

Quan sát:
  status/exception, latency/error rate, scope

Lớp gây lỗi được xác nhận:
  ingress/gateway/origin/dependency/client

Root cause:
  proven | probable | unknown

Bằng chứng:
  sanitized request IDs, traces, metrics, config/release correlation

Mitigation:
  hành động, chủ sở hữu, thời điểm, rollback plan

Kết quả:
  error-rate/latency/retry count trước-sau

Bài học:
  test gap, observability gap, contract changes
```

**Không** đưa secrets, PII hoặc raw request bodies vào incident document chỉ để làm báo cáo “đầy đủ hơn”.

## 17. Mẫu bảng phân công thu thập bằng chứng giữa các nhóm

Khi sự cố trải dài nhiều hop, phải có chủ sở hữu cho **dữ liệu cần tìm**, tránh việc mỗi nhóm chỉ bảo “phía tôi 200”.

| Triệu chứng | Nhóm đầu tiên cần nhờ | Bằng chứng cần họ cung cấp | Kết quả có ích |
|---|---|---|---|
| DNS thất bại một zone | Network/DNS ops | Resolver result/zone, TTL, routing | Xác nhận name resolution |
| TLS validation error | Security/PKI + ingress | Certificate chain metadata/SNI/trust | Xác định cert/trust sai tại hop nào |
| Proxy 407 | Network egress/proxy ops | CONNECT/access policy log đã redact | Xác nhận proxy account/scheme |
| Edge 403/429 | Security edge/WAF + API owner | Rule/throttle reason code, scope, request ID | Phân biệt policy với origin |
| Gateway 502/504 | Platform/API gateway | Upstream connect/status/timing/retry | Xác định upstream failure phase |
| Origin 500 | Service owner | Exception type, safe handler log, trace | Phân biệt app vs dependency |
| DB pool wait | DB/platform + service | Pool active/pending, query timings, saturation | Xác định queue vs query |
| Body parse failure | Client + service/gateway | Headers, received bytes, encoding/stream state | Tìm truncation/format |
| CORS browser-only | Frontend + gateway | OPTIONS/actual request, CORS headers | Phân biệt browser policy |
| Cache trả sai user | CDN/cache + security + service | Cache key/headers/partition, audit | Ngăn rò data và xác định isolation |
| POST duplicate | Business service + SRE | Idempotency/operation audit, attempts, commit | Xác nhận side effects |

**Nguyên tắc bàn giao:** yêu cầu dữ liệu **cụ thể** theo request ID/time/route, không yêu cầu “bật log debug toàn bộ traffic và gửi cho tôi” vì vừa rò secret vừa làm nhiễu bằng chứng.

## 18. Bài tập: điền ba cột “triệu chứng → lớp → bằng chứng”

Mỗi tình huống dưới đây yêu cầu nêu **ít nhất một lớp có thể gây lỗi** và **một bằng chứng phân biệt**; tránh trả lời “server lỗi” mà không chỉ ra hop/phase. Phần đáp án phía sau chỉ đưa một hướng hợp lý, không phải tất cả khả năng.

### A — Không resolve được hostname

```text
Java GET https://api.example.test/v1/orders/812
throws UnknownHostException.
No response.statusCode() available.
```

**Hỏi:** Lớp điều tra đầu tiên và bằng chứng cần thu là gì? Có thể nói origin đã trả 500 không?

### B — Connect timeout sau DNS thành công

```text
DNS answer received.
TCP connect to selected IP:443 exceeds 5s deadline.
```

**Hỏi:** Phân biệt với HTTP 504 bằng bằng chứng nào?

### C — TLS certificate mismatch

```text
TCP connected.
TLS fails: hostname does not match certificate.
```

**Hỏi:** Cần xem hostname/SNI/SAN ở đâu? Có nên tắt certificate verification?

### D — Proxy 407 trước CONNECT thành công

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="corp"
Content-Length: 0
```

**Hỏi:** Đây thuộc proxy hay origin? Có cơ sở tìm JWT parser của OrdersController không?

### E — CONNECT 200 rồi API 401

```text
Proxy CONNECT -> 200
TLS to origin -> success
GET /orders/812 -> 401 WWW-Authenticate: Bearer
```

**Hỏi:** Cần kiểm tra proxy password hay origin access token?

### F — Browser fetch reject, cURL GET thành công

```text
curl GET -> 200 JSON
browser fetch -> TypeError: Failed to fetch
```

**Hỏi:** Những bằng chứng browser-specific nào nên thu trước?

### G — OPTIONS 401, GET không xuất hiện

```text
Browser Network:
  OPTIONS /orders/812 -> 401
  actual GET absent
```

**Hỏi:** GET có chắc đã bị Orders API từ chối token không?

### H — 403 từ WAF, controller không có log

```text
Client response 403.
WAF request ID matched a blocking rule.
Orders service has no matching controller log.
```

**Hỏi:** Lớp nào phát response và nên hỏi nhóm nào?

### I — 404 với token Alice

```text
GET /orders/913 -> 404.
Token Alice valid, order may belong to another tenant.
```

**Hỏi:** Có thể khẳng định order chưa bao giờ tồn tại không? Bằng chứng nào được phép kiểm tra?

### J — 405 và Allow

```http
HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD, PATCH
Content-Length: 0
```

**Hỏi:** Đây có phải credential expiry? `Allow` có cấp quyền PATCH cho mọi user không?

### K — 409 với order đã SHIPPED

```text
AuthN PASS, AuthZ PASS.
POST /orders/812/cancel -> 409 ORDER_STATE_CONFLICT.
```

**Hỏi:** Thu bằng chứng lớp nghiệp vụ nào?

### L — 412 với If-Match stale

```http
PATCH /orders/812
If-Match: "v3"

HTTP/1.1 412 Precondition Failed
```

**Hỏi:** Phân biệt optimistic concurrency với 403 như thế nào?

### M — 415 Unsupported Media Type

```text
Endpoint supports JSON only.
Request sends Content-Type: application/xml.
Response 415.
```

**Hỏi:** Thu bằng chứng request/route contract nào?

### N — 429 và Retry-After

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Length: 0
```

**Hỏi:** Có nên đổi token để gọi lại ngay? Cần thu metrics nào?

### O — 502 nhưng origin không thấy request

```text
Edge returns 502.
Upstream connection refused in edge log.
Origin app access log has no request.
```

**Hỏi:** Lớp gây lỗi gần nhất ở đâu? Có thể kết luận app handler đã crash không?

### P — 504 và origin hoàn tất muộn

```text
Gateway timeout=8s, returns 504.
Origin commits payment at 9s.
```

**Hỏi:** Điều gì đặc biệt nguy hiểm nếu client tự retry POST?

### Q — 503 nhưng CPU thấp

```text
GET -> 503.
Origin CPU=20%.
DB connection pool pending=300, active=max.
```

**Hỏi:** Bằng chứng gợi ý lớp nào? Vì sao không cứ tăng CPU?

### R — 200 và JSON parse fail do body thiếu

```text
HTTP 200 Content-Length=8000
bytes received=1200
stream reset
```

**Hỏi:** Đây là parser/schema problem hay incomplete transfer? Cần thêm gì?

### S — HEAD có Content-Length nhưng không có body

```http
HEAD /v1/orders/812 HTTP/1.1
Host: api.example.test

HTTP/1.1 200 OK
Content-Length: 842
```

**Hỏi:** Client phải chờ 842 bytes body không?

### T — 204 rồi app báo “JSON EOF”

```text
POST /orders/812/cancel -> 204 No Content.
Client blindly calls response.json().
```

**Hỏi:** Lỗi nằm ở server hay parsing assumption của client?

### U — 304 làm UI trắng

```text
Client sends If-None-Match.
Origin returns 304.
Client has no stored representation for matching cache key.
```

**Hỏi:** Cần kiểm tra điều gì?

### V — 200 text/html từ login

```text
Initial /orders request -> 302 /login.
Client follows -> final 200 text/html.
SDK expects application/json.
```

**Hỏi:** Bằng chứng nên gồm những hop và header nào?

### W — Content-Encoding sai

```text
HTTP 200
Content-Encoding: gzip
Body cannot be decompressed.
```

**Hỏi:** Cần so sánh dữ liệu nào trước khi đổ lỗi JSON serializer?

### X — Shared cache làm lộ dữ liệu

```text
Alice and Bob GET same URI.
CDN returns Alice's private order body to Bob.
```

**Hỏi:** Đây là sự cố ở lớp nào? Bằng chứng nào cần thu mà không log token?

### Y — Chỉ một zone tăng 5xx

```text
zone-a error_rate=0.2%
zone-b error_rate=18%
zone-c error_rate=0.1%
```

**Hỏi:** Vì sao một tỷ lệ lỗi chung toàn hệ thống chưa đủ?

### Z — HTTP/2 stream reset

```text
Client receives HTTP/2 RST_STREAM before :status.
HTTP/1.1 version of same GET succeeds.
```

**Hỏi:** Đây có phải HTTP 500? Bằng chứng protocol nào cần xem?

### AA — HTTP/3 connection close

```text
QUIC connection closes during handshake.
No HTTP/3 :status field observed.
```

**Hỏi:** Có thể nói origin trả 503 không?

### AB — 421 Misdirected Request

```text
HTTP/2 response :status: 421.
Client coalesced connections across authorities.
```

**Hỏi:** Cần xem những trường authority/SNI/certificate nào?

### AC — GOAWAY rồi POST retry

```text
HTTP/2 connection receives GOAWAY.
POST /payments was in flight.
Client wants to retry automatically.
```

**Hỏi:** Cần chứng minh những gì trước khi retry?

### AD — Lỗi chỉ sau idle 60s

```text
First GET after long idle fails with connection reset.
Second GET immediately succeeds.
```

**Hỏi:** Vì sao keep-alive/connection pool là giả thuyết đáng kiểm tra?

### AE — p99 cao nhưng p50 thấp

```text
p50=70ms, p99=9s.
Only a small fraction of requests affected.
```

**Hỏi:** Nên thu histogram theo dimensions nào?

### AF — Client 10s, controller 50ms

```text
Browser network total=10s.
Origin controller log elapsed=50ms.
```

**Hỏi:** Có thể khẳng định browser hoặc origin sai không?

### AG — Timeout lặp đúng 8s

```text
All 504 responses at gateway appear near 8s.
Origin timeout is configured to 15s.
```

**Hỏi:** Bằng chứng cấu hình nào cần đối chiếu?

### AH — Retry amplification

```text
SDK retries 3x, gateway retries 3x, downstream 3x.
429 requests increase after client release.
```

**Hỏi:** Worst-case downstream attempts là bao nhiêu và cần thu metrics gì?

### AI — Trace mất span downstream

```text
Application log says dependency timeout.
Trace viewer shows no dependency span.
Sampling rate=1%.
```

**Hỏi:** “Không có span” đã chứng minh không gọi dependency chưa?

### AJ — Gateway và origin timestamp lệch

```text
Gateway request entry: 10:00:00.500Z
Origin request entry: 10:00:00.100Z
```

**Hỏi:** Có thể suy ra latency âm không? Cần kiểm tra gì?

### AK — Browser service worker trả cache cũ

```text
DevTools says "from ServiceWorker".
Origin receives no request.
UI displays old order state.
```

**Hỏi:** Lớp cần chẩn đoán đầu tiên là gì?

### AL — App trả 202 nhưng job không hoàn thành

```http
HTTP/1.1 202 Accepted
Location: /v1/jobs/job-102

{"state":"QUEUED"}
```

**Hỏi:** HTTP response này chứng minh job hoàn tất chưa? Bằng chứng còn thiếu?

### AM — User gửi screenshot “Something went wrong”

```text
No request ID, no timestamp, no method, no status, no environment.
```

**Hỏi:** Tối thiểu nên xin/thu thêm gì trước khi kết luận root cause?

### AN — Request ID do client tự khai

```http
X-Request-ID: arbitrary-client-controlled-value
```

**Hỏi:** Vì sao không tự tin ID này là chứng cứ identity/hop hoặc ghi log nguyên văn?

### AO — Cần điều tra 401 nhưng có token thật

```text
Support asks user to paste Authorization header into ticket.
```

**Hỏi:** Cần thay bằng bằng chứng nào để tránh lộ secret?

### Đáp án và diễn giải

1. **A:** Ưu tiên DNS/hostname/resolver, lấy DNS result, thời điểm, môi trường và proxy selection. Chưa có HTTP response nên **không được nói origin đã trả 500**.
2. **B:** Connect timeout thuộc pha thiết lập kết nối; cần connect timing, IP/port/firewall/LB logs. HTTP `504` là **một response của intermediary** nếu đã nhận được status.
3. **C:** Kiểm tra requested hostname, SNI, certificate SAN/chain và proxy TLS interception policy. **Không tắt certificate verification**.
4. **D:** 407 + `Proxy-Authenticate` thuộc forward proxy. Nếu CONNECT chưa mở, origin có thể chưa nhận GET; kiểm tra proxy scheme/account/routing trước.
5. **E:** Proxy tunnel đã thành công. `401 + WWW-Authenticate: Bearer` cần kiểm tra origin access token/session/issuer/audience; không nhập lại proxy password.
6. **F:** Kiểm tra CORS OPTIONS, `Origin`/allow headers, browser Console, cookie/mixed-content/service-worker, proxy config và actual request có được gửi không. cURL không thực thi CORS.
7. **G:** Không. OPTIONS preflight 401 có thể chặn browser gửi GET thật. Xác nhận gateway/preflight policy, không suy GET đã bị origin auth từ chối.
8. **H:** WAF/gateway là response emitter theo bằng chứng rule ID. Thu rule/policy code, request ID và hỏi nhóm edge/security, không đổ lỗi controller khi chưa thấy ingress.
9. **I:** Không. 404 có thể mask object ngoài quyền. Kiểm tra authorization decision và resource existence **trong hệ thống audit được phép**, không lộ owner cho Alice.
10. **J:** 405 là method contract; `Allow` không cấp quyền user. Xác minh router/route method map và privacy policy, không refresh token.
11. **K:** Lỗi business state. Thu resource version, trạng thái SHIPPED đáng tin, transition rules, correlation operation ID; không ghi Bearer token.
12. **L:** `412` là failed precondition. So sánh `If-Match: "v3"` với validator hiện tại; `403` là policy deny. Quyền và version là hai phép kiểm tra độc lập.
13. **M:** Thu `Content-Type`, payload format và route accepted media types. `415` thuộc representation contract, không phải AuthN.
14. **N:** Không xoay token để lách quota. Thu throttle key ID an toàn, request rate, retries, gateway/origin issuer và `Retry-After` cùng deadline.
15. **O:** Gateway upstream connect là lớp đã có bằng chứng lỗi (connection refused). Cần xem LB target health và origin listener; **chưa chứng minh handler đã chạy hay crash**.
16. **P:** Origin đã commit payment sau gateway deadline; retry POST có thể tạo **hai payments**. Cần idempotency key/status lookup/reconciliation trước khi quyết định retry.
17. **Q:** Pool saturation/queue wait là giả thuyết mạnh. Thu pool active/pending, DB query timings, connection leaks. CPU thấp không bác bỏ dependency bottleneck.
18. **R:** Incomplete transfer. Cần declared/received bytes, stream reset/close, Content-Encoding và upstream flush logs; JSON parser fail chỉ là hệ quả.
19. **S:** Không. HEAD response **không có content body** theo HTTP semantics; Content-Length có thể mô tả representation GET, không buộc HEAD truyền bytes body.
20. **T:** Client parse assumption sai: 204 không chứa content. Đọc status trước khi gọi JSON parser.
21. **U:** Kiểm tra cache key/validator, stored representation, revalidation adapter. 304 không có body; không có cached body thì client cần xử lý theo contract và cache policy.
22. **V:** Thu toàn chuỗi 302→200, sanitized Location, Cookie/session presence và Content-Type cuối. `200 text/html` có thể là login page.
23. **W:** So sánh `Content-Encoding`, compressed bytes, proxy/gateway transforms, response size và decompression error; chưa chắc lỗi JSON serializer.
24. **X:** Authorization-aware cache/data isolation; xử lý incident, cache key/partition, `Vary`/Cache-Control, audit decision, không cần log raw token.
25. **Y:** Aggregate có thể che zone-b đang hỏng. Thu error rate/latency/route/version/zone và health/deploy metrics từng zone.
26. **Z:** Không có `:status` nên không có HTTP 500 được xác nhận. Thu RST_STREAM code/stream ID, GOAWAY, ALPN, gateway HTTP/2 logs và connection reuse.
27. **AA:** Không. QUIC handshake lỗi trước HTTP/3 status; cần transport/TLS/QUIC evidence, không gán 503.
28. **AB:** Kiểm tra HTTP/2 `:authority`, TLS SNI, certificate coverage, virtual host, connection coalescing và LB route; 421 không mặc định JWT failure.
29. **AC:** Xem GOAWAY last stream ID/stream state, request đã gửi/chấp nhận chưa, body replayability, idempotency key và commit audit. Không auto retry payment mù.
30. **AD:** Stale keep-alive/idle timeout là khả năng; thu connection age/idle, LB timeout, pool reuse/reset metrics. Không kết luận trước khi so sánh hops.
31. **AE:** Thu histograms theo route, method, status class, zone, deployment version, connection type nếu phù hợp; kiểm tra tail spans/pool waits và tránh labels cardinality cao.
32. **AF:** Chưa thể khẳng định. So sánh client DNS/connect/TLS/TTFB/download/parse, gateway queue/upstream và controller timing boundaries cùng attempts.
33. **AG:** Có thể gateway timeout 8 giây. Thu timeout config/route, upstream duration, origin completion/cancel state, metric số 504; không chỉ tăng timeout.
34. **AH:** Worst-case **27 downstream attempts** nếu cả ba tầng dùng đủ 3 attempts. Thu attempts per operation/tầng, throttle/error rate, backoff/jitter và idempotency.
35. **AI:** Chưa. Trace có thể không sampled, propagation mất hoặc instrumentation thiếu. Kiểm tra sampling/trace flags, service logs và dependency metrics.
36. **AJ:** Không diễn giải latency âm. Kiểm tra NTP/timezone/clock skew; dùng monotonic duration trong process, ghi uncertainty cross-host.
37. **AK:** Browser Service Worker/cache là nghi vấn đầu tiên. Thu SW scope/version, cache keys, offline policy và request có thực ra mạng hay không.
38. **AL:** Chưa. 202 = accepted, `QUEUED` chưa hoàn tất. Cần job status/worker/queue/commit evidence, endpoint trạng thái có AuthZ.
39. **AM:** Cần timestamp UTC, environment/client, method + route template, status/exception, request ID, request attempts, affected scope và sample đối chứng nếu có.
40. **AN:** Client-provided ID có thể giả/độc hại, dài hoặc chứa log injection. Trusted ingress validate/replace; dùng ID để correlate **không làm bằng chứng identity**.
41. **AO:** Không yêu cầu raw Authorization. Thu request ID, route, thời điểm, challenge scheme/error code an toàn, token issuer/audience/expiry metadata qua hệ thống tin cậy và verifier decision logs đã redact.

## 19. Checklist áp dụng bảng triệu chứng–lớp lỗi–bằng chứng

### 19.1. Nhận diện điều thực sự đã quan sát

1. **Ghi rõ triệu chứng** kèm method, route template, client, môi trường, thời gian UTC.
2. **Phân biệt HTTP status đã nhận với exception trước response**.
3. **Không coi cURL 000 là status HTTP** do server phát.
4. **Không coi vendor 499/52x là mã RFC có semantics chung** nếu chưa xem tài liệu provider.
5. **Ghi request ID/trace ID/operation ID/attempt** nhưng không đánh đồng chúng.
6. **Phân biệt informational 1xx với final response**.
7. **Phân biệt 200 CONNECT tunnel với 200 của origin GET**.
8. **Không suy từ không có log rằng origin không nhận request** khi chưa kiểm tra sampling/ingestion.
9. **Luôn có ít nhất một giả thuyết thay thế** trước khi khẳng định root cause.
10. **Ghi những bằng chứng còn thiếu** và mức chắc chắn của kết luận.

### 19.2. Xác định lớp lỗi trước khi sửa

11. **Kiểm tra DNS hostname/resolver/proxy routing** khi chưa connect được.
12. **Phân biệt connection refused và connect timeout** bằng IP/port và network evidence.
13. **Kiểm tra TLS trust/hostname/SNI/ALPN** trước khi điều tra HTTP auth.
14. **Không tắt certificate verification** để “đi qua” lỗi handshake.
15. **Xác định proxy CONNECT/407/403** và bên được yêu cầu credential.
16. **Ghi response emitter**: proxy, edge, WAF, gateway, origin hay cache.
17. **Phân biệt 401 và 403**, không refresh token khi policy thiếu quyền.
18. **Phân biệt 404 thật và masked 404** theo privacy/authorization audit.
19. **Phân biệt 405/406/415** với auth failures.
20. **Phân biệt 409/412/422** theo business state/precondition/input semantics.
21. **Phân biệt 429/503 với 401**; áp quota/retry policy đúng.
22. **Phân biệt 502/504 của intermediary với 500 origin** qua upstream logs.
23. **Không suy từ 504 rằng POST chưa commit**.
24. **Không suy từ 202 rằng async job đã hoàn tất**.

### 19.3. Đọc thông điệp HTTP đầy đủ

25. **Ghi scheme/host/port/route template** thay full URL có secret.
26. **Ghi method chính xác và các lần redirect/retry**.
27. **Kiểm tra request-target** origin-form/absolute-form/authority-form khi có proxy.
28. **Đọc status trước khi parse response body**.
29. **Kiểm tra Content-Type và Content-Encoding thực nhận** thay vì chỉ Accept.
30. **Đo expected/received bytes** nếu nghi body bị cắt.
31. **Không coi thiếu Content-Length là lỗi framing** nếu protocol cho phép cách khác.
32. **Kiểm tra HTTP/1.1 Transfer-Encoding/chunked và Content-Length conflicts**.
33. **Không parse JSON từ HEAD/204/304**.
34. **Kiểm tra cache Age/ETag/Vary/Cache-Control/key** khi dữ liệu cũ/sai user.
35. **Không để 304/ETag bỏ qua AuthN/AuthZ**.
36. **Ghi Location đã loại secrets** theo từng redirect hop.
37. **Kiểm tra Authorization forwarding qua redirects**, nhất là cross-origin.
38. **Hiểu HEAD response metadata không có nghĩa có response body**.

### 19.4. Phiên bản giao thức, kết nối và retry

39. **Ghi HTTP version thực tế** sau negotiation, không tự suy từ client config.
40. **Với HTTP/2, phân biệt :status, RST_STREAM và GOAWAY**.
41. **Với HTTP/3, phân biệt QUIC transport error và HTTP status**.
42. **Theo dõi connection reuse/idle timeout/pool saturation**.
43. **Giải phóng response streams đúng lifecycle** để không cạn pool.
44. **Thu DNS/connect/TLS/TTFB/download timings** khi công cụ hỗ trợ và định nghĩa rõ.
45. **Dùng monotonic elapsed time trong process**, đồng bộ timestamps giữa services.
46. **Có overall deadline, bounded attempts và jitter** thay retry vô hạn.
47. **Tính retry amplification xuyên SDK/gateway/downstream**.
48. **Đọc Retry-After đúng delay-seconds/HTTP-date** và tôn trọng deadline.
49. **Không retry POST/PATCH có side effect thiếu idempotency/reconciliation**.
50. **Phân biệt client cancel với transaction rollback thực tế**.

### 19.5. Observability và bảo vệ dữ liệu

51. **Có log events theo allowlist**: route, method, status, duration, safe error code, request ID.
52. **Không log Authorization/Proxy-Authorization/Cookie/Set-Cookie/API keys**.
53. **Không log signed URL, OAuth callback code, password hoặc raw request body**.
54. **Metrics label dùng route templates và low-cardinality dimensions**.
55. **Theo dõi rate/error/duration và saturation**, không chỉ average latency.
56. **Đối chiếu traces với logs/metrics**, hiểu sampling/propagation gaps.
57. **Không tin traceparent/X-Request-ID do client tự khai là identity đã xác minh**.
58. **Kiểm tra clocks/timezone khi trừ timestamps cross-host**.
59. **Bảo vệ HAR, packet capture và trace exports**, redact trước chia sẻ.
60. **Không bật verbose production logging không kiểm soát secrets**.

### 19.6. Browser, cache và incident workflow

61. **Kiểm tra preflight OPTIONS và actual request riêng** khi browser báo CORS.
62. **CORS không phải authentication hay object authorization**.
63. **Kiểm tra service worker/browser cache** nếu origin không thấy request.
64. **Kiểm tra cookie scope/SameSite/Secure** bằng metadata, không copy session ID.
65. **So sánh một request lỗi với một request thành công** có môi trường tương đồng.
66. **Chia số liệu theo route/zone/version/status** để tìm phạm vi thực.
67. **Yêu cầu từng nhóm cung cấp bằng chứng cụ thể theo ID/time**, không yêu cầu dump toàn traffic.
68. **Trước mitigation, xác định data leakage/credential exposure/side-effect risk**.
69. **Sau mitigation, theo dõi error rate/p99/retry count và tác động business**.
70. **Trong hậu kiểm, phân biệt proven root cause, probable cause và evidence gaps**.

### 19.7. Mẫu quyết định 30 giây

```text
1. Có HTTP response status thật?
   Không -> DNS / connect / TLS / proxy / stream / cancel.
   Có    -> ghi status, response source, Content-Type, ID.

2. HTTP 4xx?
   401/407 -> authentication ở đúng bên.
   403/404 -> policy, WAF, resource visibility.
   409/412/422 -> business state, condition, content.
   429 -> rate limit + Retry-After + retry budget.

3. HTTP 5xx?
   500 -> origin/framework/dependency, xem exception safe code.
   502 -> intermediary/upstream invalid or reset.
   503 -> overload/maintenance/admission.
   504 -> gateway waited too long; origin may still commit.

4. HTTP 2xx/304 nhưng app lỗi?
   Kiểm tra redirect, final URI, Content-Type/Encoding,
   bytes received, bodyless rules, cache/ETag, business state.

5. Bằng chứng nào ở hop kế tiếp có thể bác bỏ giả thuyết?
   Client -> edge -> gateway -> origin -> downstream,
   kèm logs, metrics, traces, attempt/operation IDs.
```

**Kết luận:** Một bảng **“triệu chứng → lớp gây lỗi → bằng chứng cần thu thập”** giúp biến câu báo lỗi mơ hồ thành một cuộc điều tra có thể kiểm chứng. Hãy phân biệt **lỗi chưa có HTTP response** (DNS/TCP/TLS/QUIC/proxy/stream) với **HTTP status đã nhận**, xác định **response do ai phát**, đọc đúng **URL, method, headers, body, protocol version, cache và redirect**, rồi đối chiếu **log–metric–trace** giữa client, gateway, origin và downstream. Với `504` hoặc timeout sau POST, luôn xem **business outcome có thể chưa rõ**; với `200` nhưng JSON hỏng, kiểm tra **body completion và content type**; với CORS, kiểm tra **OPTIONS preflight riêng**; với cache, kiểm tra **freshness và authorization isolation**. Chỉ khẳng định root cause khi có bằng chứng phù hợp, không thu thập bí mật không cần thiết, và luôn kiểm chứng lại bằng **error rate, latency, retries, tính đúng đắn nghiệp vụ và trạng thái bảo mật** sau khi sửa.
