# Xóa token khỏi dữ liệu chẩn đoán trong hệ thống OAuth 2.0 dùng opaque token

> **Chương:** Token leakage  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Mục tiêu:** Thiết kế cơ chế **không để opaque access token, refresh token và credential liên quan xuất hiện trong logs, traces, metrics, APM, crash dumps, HAR, support bundles và bản lưu trữ chẩn đoán**. Biết cách phát hiện, cô lập, xóa hoặc che dữ liệu đã lộ, xử lý bản sao, retention, quyền truy cập, cũng như **thu hồi/rotate credential** còn hiệu lực. Hiểu vì sao xóa bản ghi, che trên dashboard và vô hiệu hóa token là những hành động khác nhau.

## 1. Vì sao phải xóa token khỏi dữ liệu chẩn đoán?

Dữ liệu chẩn đoán giúp điều tra sự cố và đo hiệu năng: HTTP access logs, application logs, distributed traces, APM spans, error reports, metrics, crash dumps, packet captures hoặc support bundles. Những dữ liệu này thường được sao chép, lập chỉ mục, giữ lâu và chia sẻ cho nhiều nhóm hơn nội dung request trực tiếp.

Trong OAuth 2.0, một **Bearer access token** là credential cho phép người có chuỗi token trình nó tới Resource Server (RS). Với **opaque access token**, token thường là chuỗi khó đoán; AS quản lý trạng thái còn RS xác minh qua introspection. Nhưng **opaque không có nghĩa là an toàn để công bố**.

Ví dụ log nguy hiểm:

~~~text
2026-12-05T09:00:00Z INFO GET /orders/123
Authorization: Bearer <REAL_OPAQUE_ACCESS_TOKEN>
http_status=200
~~~

Nếu người có quyền đọc log hoặc hệ thống quan sát bị chiếm, họ có thể lấy credential khi còn hiệu lực. Một token ngẫu nhiên entropy cao chống bị đoán, **không chống bản sao bị lấy trực tiếp từ log**.

### 1.1. Ba mục tiêu độc lập

1. **Ngăn rò mới:** không thu credential vào event/trace/dump khi không thật sự cần.
2. **Xử lý dữ liệu đã lộ:** kiểm kê, hạn chế truy cập, xóa hoặc sanitize ở những nơi hỗ trợ, kiểm tra replicas và exports.
3. **Vô hiệu hóa credential nguy hiểm:** đánh giá thu hồi access/refresh token hoặc rotate Client secret/key; thao tác xóa log không lấy lại bản secret mà attacker có thể đã tải về.

### 1.2. Dòng dữ liệu có thể lan rộng

~~~mermaid
flowchart LR
    C["OAuth Client"] -->|"AT trong request"| G["Gateway"]
    G --> R["Resource Server"]
    R -->|"Token introspection + RS credential"| A["Authorization Server"]
    G --> L["Proxy logs"]
    R --> T["App logs / spans"]
    A --> U["AS diagnostics"]
    L --> Q[("Collector / queue")]
    T --> Q
    U --> Q
    Q --> S[("SIEM / APM")]
    S --> B[("Exports / backup")]
    S --> H["Dashboards / support"]
~~~

Nếu token bị ghi ở **Gateway**, chỉ sửa logger của RS không giải quyết. Nếu token đi vào **agent buffer** trước bộ lọc ở collector, dashboard có thể đã được che nhưng dữ liệu gốc vẫn nằm ở tầng trước.

## 2. Hiểu đúng: không ghi, che, xóa và revoke

| Hành động | Mục tiêu | Giới hạn |
|---|---|---|
| **Không thu thập** | Producer không tạo sự kiện chứa raw credential | Cần áp lên mọi producer |
| **Redaction tại nguồn** | Bỏ field hoặc thay bằng [REDACTED] trước khi export | Phải xác minh không có bản gốc trong buffer |
| **Masking giao diện** | Người xem thấy một phần/không thấy giá trị | Raw data có thể vẫn ở storage/API export |
| **Purge/deletion** | Xóa record, field, object đã lưu | Replicas, snapshots, archive có thể còn |
| **Revoke token** | AS làm credential không còn quyền sử dụng | Không xóa bản ghi chẩn đoán |
| **Rotate secret/key** | Phát credential thay thế và vô hiệu hóa cái cũ | Không tự loại bỏ secret khỏi bản export |
| **Giới hạn quyền truy cập** | Giảm khả năng người khác đọc dữ liệu | Secret vẫn tồn tại trong phạm vi được bảo vệ |

**Mục tiêu tốt nhất là không thu thập raw token từ đầu.** Nếu token đã được thu thập, thường phải đồng thời **hạn chế truy cập, purge theo khả năng và đánh giá revoke/rotate**.

### 2.1. Tại sao [REDACTED] trên UI không đủ?

~~~text
Dashboard:
  Authorization: [REDACTED]

Backend raw index:
  Authorization: Bearer <RAW_SECRET>
~~~

Một người có API access hoặc quyền đọc object storage có thể vẫn lấy token. Việc kiểm tra chỉ qua UI **không chứng minh dữ liệu đã được xóa**.

### 2.2. Token hết hạn rồi có cần xóa không?

**Có thể vẫn cần.** Một bản ghi có thể chứa dữ liệu nhạy cảm khác; hơn nữa, chưa chắc giá trị đó chỉ là access token ngắn hạn, có thể là refresh token, session cookie, Client secret hoặc private key. Không nên tạo ngoại lệ log raw token chỉ vì một lần introspection trả active=false.

## 3. Những loại credential phải được bảo vệ

| Credential hoặc dữ liệu nhạy cảm | Nơi thường xuất hiện | Rủi ro |
|---|---|---|
| **Bearer access token** | Authorization header, introspection request | Replay khi token active và đúng quyền |
| **DPoP-bound access token** | Authorization: DPoP | Vẫn là credential, nguy hiểm hơn nếu lộ cùng private key |
| **DPoP proof JWT** | DPoP header | Lộ metadata, có thể bị thử replay trong cửa sổ |
| **Refresh token** | POST /token, Client storage | Xin thêm access token nếu vượt ràng buộc |
| **Client secret** | Client auth, config, HTTP form | Mạo danh confidential Client theo quyền credential |
| **Client assertion** | Token endpoint | Lộ credential/assertion còn hạn |
| **Authorization code** | Redirect callback và token request | Credential single-use, nhạy cảm trước khi tiêu thụ |
| **PKCE code_verifier** | Token request | Rủi ro khi kết hợp authorization code |
| **RS introspection credential** | RS–AS header/mTLS identity | Giả RS truy vấn metadata theo quyền caller |
| **Revocation request token** | POST /revoke body | Lộ credential đang bị thu hồi |
| **Session cookie** | Cookie/Set-Cookie | Chiếm phiên theo cookie policy |
| **API key, workload credential** | Proxy/env/HTTP | Truy cập hệ thống khác |
| **DPoP/mTLS private key** | Keystore, crash dump | Vượt sender constraint nếu có token |

### 3.1. Access token khác refresh token

Access token có thể sống vài phút theo policy nhưng refresh token có thể được dùng để xin nhiều access token mới, trừ khi đã expired, revoked hoặc ràng buộc chống replay ngăn. **Không xử lý vụ lộ RT như vụ lộ một AT hết hạn**.

### 3.2. Không log raw token dù kết quả xác thực thất bại

Ví dụ token sai audience ở orders-api có thể vẫn hợp lệ cho payments-api. Do đó, không ghi:

~~~python
logger.warning("invalid token: %s", raw_authorization_header)
~~~

Chỉ cần:

~~~python
logger.warning(
    "token_validation_denied",
    extra={"reason": "audience_mismatch", "request_id": request_id}
)
~~~

### 3.3. Dữ liệu metadata cũng có thể nhạy cảm

Ngay cả introspection response không có token gốc, trường **sub, client_id, scope, aud, tenant, cnf** có thể làm lộ thông tin khách hàng hoặc kiến trúc hệ thống. Data minimization vẫn áp dụng.

## 4. Threat model của telemetry và log platform

### 4.1. Ai có thể đọc?

- Developers, operators, support và incident responders.
- Quản trị log platform, SIEM, APM và tracing.
- Vendors/third parties nhận data export.
- CI/CD agents và service accounts truy cập logs.
- Backup administrators và người đọc object storage.
- Attacker chiếm dashboard, log export API hoặc endpoint.

**Quyền đọc telemetry thường rộng hơn quyền sử dụng token**. Nếu đưa token vào telemetry, ranh giới bí mật OAuth bị mở rộng đáng kể.

### 4.2. Các kịch bản nguy cơ

| Kịch bản | Hậu quả có thể xảy ra |
|---|---|
| Token trong reverse proxy access log | Người đọc proxy logs lấy được AT |
| Refresh token trong APM body capture | Bị lộ RT hoặc RT kế tiếp sau rotation |
| Authorization header trong exception | Secret đi vào error reporter/vendor |
| Token dùng làm metric label | Secret xuất hiện ở time-series DB, alerts, exports |
| Full HAR trong support ticket | Token, cookie, code hoặc PII bị chia sẻ |
| Heap dump trong incident storage | Secrets và dữ liệu ứng dụng có thể xuất hiện |
| Tracing baggage chứa token | Secret lan qua nhiều services |
| Collector scrub sau khi agent spill-to-disk | Raw token còn trong buffer hoặc archive |

### 4.3. Security objective

~~~text
Mục tiêu:
  Raw access/refresh token và secrets không được đi vào
  các diagnostic sinks theo logging contract.

Có thể quan sát:
  request_id, route, status, latency, auth outcome,
  issuer/resource category, cache hit/miss.

Không cần quan sát:
  Authorization, DPoP proof, refresh_token,
  client_secret, token request/response bodies.
~~~

## 5. Nguyên tắc thiết kế: data minimization và schema allowlist

### 5.1. Chỉ ghi field đã được duyệt

Sai:

~~~python
logger.info("http_request=%s", request)
logger.debug("headers=%s", dict(request.headers))
logger.error("token_response=%s", token_response)
~~~

Tốt hơn:

~~~python
logger.info(
    "request_completed",
    extra={
        "request_id": server_generated_request_id,
        "method": trusted_method,
        "route_template": trusted_route_template,
        "status_code": response_status,
        "duration_ms": duration_ms,
    },
)
~~~

Không truyền nguyên đối tượng request/response cho formatter hoặc serialization library: phương thức **repr/toString/toJSON** có thể đưa raw credential vào event.

### 5.2. Vì sao allowlist thường mạnh hơn denylist?

Một denylist nhận diện **authorization, access_token** nhưng có thể bỏ sót tên mới như **service_credential** hoặc field lồng nhau. Một allowlist chỉ chứa fields phi bí mật mà ứng dụng chủ động tạo giúp hạn chế lớp lỗi đó.

Denylist vẫn có ích như **lớp bảo vệ bổ sung** ở collector khi dữ liệu bất ngờ đi qua.

### 5.3. Tuy nhiên, field allowlisted cũng cần kiểm tra

Một field có tên **route** không an toàn nếu lấy từ raw URL chứa token. Một **request_id** do Client tự khai có thể chứa control characters hoặc secret. Validate độ dài, ký tự, source và cardinality cho từng field.

## 6. Authorization, DPoP và các HTTP headers

Một request Resource API:

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.vn
Authorization: Bearer <OPAQUE_ACCESS_TOKEN>
~~~

Với DPoP:

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.vn
Authorization: DPoP <OPAQUE_ACCESS_TOKEN>
DPoP: <SIGNED_DPOP_PROOF_JWT>
~~~

Headers cần không xuất hiện nguyên văn trong logs:

~~~text
Authorization
Proxy-Authorization
Cookie
Set-Cookie
DPoP
X-API-Key
X-Auth-Token
X-Access-Token
X-Refresh-Token
X-Client-Secret
~~~

**Danh sách không bao phủ mọi ứng dụng**. Custom headers cũng có thể chứa credential; tốt nhất là **không capture headers trừ những field được allowlist**.

### 6.1. Header names không phân biệt chữ hoa/thường

~~~text
Authorization
authorization
AUTHORIZATION
aUtHoRiZaTiOn
~~~

Sanitizer phải xử lý mọi biến thể và các trường hợp nhiều giá trị. Không dựa vào casing cụ thể của một framework.

### 6.2. Không dump headers khi status 401/403/500

Nhiều SDK tăng mức debug khi request thất bại. Nhưng request bị 401 tại một RS vẫn có thể mang token hợp lệ cho RS khác. **Không có ngoại lệ redaction ở nhánh lỗi**.

### 6.3. Không echo token trong API error

Sai:

~~~json
{"error": "invalid_token", "presented_token": "<RAW_ACCESS_TOKEN>"}
~~~

Vì Client có thể log body này, việc echo tạo thêm một bản sao credential. Dùng **error category + request_id**, không raw secret.

## 7. Full URL, query, callback và Referer

Query string thường đi vào reverse proxy logs, analytics, browser history hoặc APM URL span.

Không nên truyền Bearer token trong URL:

~~~http
GET /orders?access_token=<OPAQUE_ACCESS_TOKEN> HTTP/1.1
Host: api.example.vn
~~~

Một access log có thể tự lưu nguyên request line. Nên ghi **route template** và fields giới hạn:

~~~text
method=GET
route_template=/orders/{order_id}
status=200
duration_ms=31
~~~

### 7.1. Callback URL của authorization code flow

Callback có thể có code và state:

~~~text
/callback?code=<AUTHORIZATION_CODE>&state=<STATE_VALUE>
~~~

Không gửi full callback URL tới third-party analytics, error reporters hoặc tracing khi không có sanitization; authorization code là credential ngắn hạn/single-use. PKCE code_verifier xuất hiện tại token endpoint cũng phải được bảo vệ.

### 7.2. Query, path và fragment

- Query có thể có token hoặc code.
- Path segment có thể bị Client cố tình đặt secret.
- Browser fragment có thể đi vào JavaScript telemetry ở legacy flows.
- Redirect/Referer có thể phát tán URL không đúng thiết kế.

**Ghi template của route, không ghi URL raw**, và tránh chuyển credential qua cross-host redirect.

## 8. Token endpoint: form body và response JSON

Refresh request:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.vn
Authorization: Basic <CLIENT_AUTH_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=<REFRESH_TOKEN>
~~~

Response minh họa:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<OPAQUE_ACCESS_TOKEN>",
  "token_type": "Bearer",
  "expires_in": 900,
  "refresh_token": "<NEW_REFRESH_TOKEN>"
}
~~~

Nếu bật request/response body capture để debug **token endpoint**, hệ thống có thể ghi cả **RT đã dùng, RT kế tiếp và AT mới**.

### 8.1. Những fields cần bảo vệ

~~~text
access_token
refresh_token
client_secret
client_assertion
code
code_verifier
assertion
password (nếu legacy flow tồn tại)
Authorization / DPoP headers
~~~

Một policy an toàn thường **không log raw body của token endpoint**, thay vì cố xóa từng field sau khi body đã được capture.

### 8.2. Log kết quả cấp token theo schema riêng

~~~json
{
  "event": "oauth_token_issued",
  "grant_type": "refresh_token",
  "client_category": "confidential",
  "token_type": "Bearer",
  "access_token_ttl_seconds": 900,
  "result": "success",
  "latency_ms": 34
}
~~~

Metadata cũng cần được duyệt và giới hạn quyền đọc; ví dụ không phải mọi user-facing dashboard đều cần thông tin Client/grant.

### 8.3. Hạn chế debug trực tiếp

Không sử dụng **curl -v** hoặc HTTP wire logging với production secrets nếu output được lưu vào shell history, CI logs hoặc support tickets. Sử dụng test credentials, rate/timeout metrics và correlation IDs.

## 9. Introspection của opaque token cũng có hai đường rò

Introspection request RS → AS:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.vn
Authorization: Basic <RS_INTROSPECTION_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<OPAQUE_ACCESS_TOKEN>&token_type_hint=access_token
~~~

Response theo [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662):

~~~json
{
  "active": true,
  "client_id": "order-web",
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893489300
}
~~~

### 9.1. Request introspection

Có hai credential:

- Raw access token cần xác minh.
- Credential của **RS gọi AS**.

Không log request body, Authorization header hoặc toàn bộ HTTP object ở phía AS/RS.

### 9.2. Response introspection

Có metadata nhạy cảm như **sub, client_id, scope, aud**, có thể có confirmation binding cho DPoP/mTLS. Không ghi tràn lan response body vào logs.

Nên ghi:

~~~json
{
  "event": "introspection_completed",
  "request_id": "req-8f1d",
  "issuer_id": "trusted-as",
  "resource_id": "orders-api",
  "result": "active",
  "latency_ms": 21,
  "cache_hit": false
}
~~~

### 9.3. active=false không khiến raw token công khai

AS có thể trả active=false do token thật sự inactive, vì caller không được phép introspect token hoặc theo policy AS. **Không dùng trạng thái ấy làm lý do ghi raw token**.

### 9.4. Token class cần được kiểm soát

Một raw refresh token không được dùng như access token tại RS. Ghi **validation reason** ở log; không ghi nội dung credential để phân tích loại token.

## 10. Distributed traces và OpenTelemetry

Traces có thể mang full URL, headers, body, exception details và **baggage** từ service này sang service khác.

Các thuộc tính rủi ro:

~~~text
url.full
http.request.header.authorization
http.request.header.cookie
http.request.header.dpop
http.response.header.set-cookie
http.request.body
http.response.body
exception.message
tracestate / baggage values
~~~

Tên semantic attributes phụ thuộc phiên bản SDK/collector; kiểm tra cấu hình thực tế thay vì giả định tất cả instrumenters dùng một schema.

### 10.1. Một span có thông tin đủ chẩn đoán

~~~json
{
  "name": "GET /orders/{order_id}",
  "attributes": {
    "http.request.method": "GET",
    "http.route": "/orders/{order_id}",
    "http.response.status_code": 200,
    "auth.outcome": "allowed",
    "introspection.cache_hit": true
  }
}
~~~

Không ghi raw URL, Authorization, DPoP proof, token response hoặc payload user.

### 10.2. Token trong baggage nguy hiểm

Một giá trị baggage có thể được truyền xuyên service boundaries. Nếu token bị thêm vào baggage, nó có thể đi qua nhiều process, edge services và vendor endpoints. **Tracestate/baggage không phải nơi giữ credential**.

### 10.3. Bộ lọc ở collector chưa đủ

~~~mermaid
flowchart LR
    A["Application instrumentation"] --> B["SDK batch queue"]
    B --> C["Agent/sidecar buffer"]
    C --> D["Collector scrubber"]
    D --> E["APM/SIEM"]
~~~

Nếu app đã capture token ở A, dữ liệu có thể lưu tại B/C trước bước D. **Ưu tiên vô hiệu hóa capture ngay ở SDK/producer**, rồi đặt collector scrubber làm guardrail.

## 11. Exception, stack trace và APM error reporting

Các SDK error reporting đôi khi tự đính kèm:

- Request headers/body.
- Response từ token endpoint.
- Environment variables và local stack variables.
- URL chứa code/secret.
- HTTP client exceptions có full request.
- Cookies, DPoP proof hoặc introspection credentials.

Sai:

~~~python
try:
    info = introspect(raw_token)
except Exception as exc:
    logger.exception("introspection failure %s token=%s", exc, raw_token)
    raise
~~~

Tốt hơn:

~~~python
try:
    info = introspect(raw_token)
except IntrospectionTimeout:
    logger.warning(
        "introspection_unavailable",
        extra={"request_id": request_id, "reason": "timeout"}
    )
    raise TokenValidationUnavailable()
~~~

### 11.1. Không chỉ sửa message

Một APM agent có thể tự thu **local variables** từ stack frame; raw_token vẫn có thể xuất hiện. Tắt hoặc kiểm soát tính năng này theo data policy.

### 11.2. Exception text không mặc định an toàn

HTTP client, database driver hoặc proxy library có thể đưa URL, request body hoặc headers vào exception message. Không ghi **str(exc)** bừa bãi khi nó do thư viện xử lý credential tạo ra. Ghi mã lỗi/loại lỗi đã được chuẩn hóa.

### 11.3. Không bật debug toàn production không giới hạn

Cơ chế diagnostic nâng cao cần owner, approval, thời hạn, audit và **vẫn phải cấm raw secrets**. Khi debug, tăng các trường phi bí mật: route, status, latency, cache hit/miss, auth result.

## 12. Metrics và nhãn có độ phân tách cao

Sai:

~~~text
oauth_request_total{access_token="<RAW_TOKEN>",status="401"} 1
~~~

Hậu quả:

- Token nằm trong time-series DB và alerts.
- Cardinality tăng vì mỗi token khác nhau.
- Dữ liệu có thể được xuất sang vendor.
- Metrics trở thành nơi tra cứu credential.

Tốt:

~~~text
oauth_auth_decision_total{
  service="orders-api",
  result="denied",
  reason="expired"
} 1
~~~

### 12.1. Các nhãn phải được giới hạn

Dùng các giá trị có tập hợp hữu hạn: **service, route category, outcome, reason, environment**. Hạn chế token ID, user ID, session ID hoặc raw tenant ID theo mức nhạy cảm và cardinality.

### 12.2. Alert không nên đính kèm full event

Nếu alert gửi nguyên access log line tới email/chat, token đã bị sao chép tới một hệ thống nữa. Alert nên chứa **safe event ID, service, route, status, thời điểm, dashboard link** có kiểm soát quyền.

## 13. Crash dumps, heap snapshots và profiler

Crash dump có thể chứa plaintext tokens, Client secrets, private keys, session cookies và dữ liệu khách hàng trong memory.

### 13.1. Vì sao khó xác minh đã xóa hết?

Secrets có thể nằm trong binary buffers, dữ liệu phân mảnh, object đã được GC nhưng memory chưa ghi đè, hoặc nhiều bản sao/encoding.

**Regex scanning không thể chứng minh mọi raw token đã bị loại khỏi một dump.**

### 13.2. Kiểm soát phù hợp

- Hạn chế hoặc tắt tạo dump mặc định ở production.
- Nếu bắt buộc phải có dump, cần approval và restricted storage.
- Mã hóa khi lưu/truyền, giới hạn IAM, audit người truy cập.
- Không upload dump vào ticket/chat thông thường.
- Kiểm kê nơi crash dumps được sinh: host, container, orchestrator, profiler và vendor.
- Quy định retention, purge và cách giữ evidence hợp lệ.

### 13.3. Zeroization là phụ trợ

Xóa buffer chứa token sau khi sử dụng có thể giảm bản sao còn sót, nhưng garbage collector/framework có thể đã tạo các bản khác. **Không xem zeroization là thay thế cho chính sách dump và access controls.**

## 14. Gateway, CDN, WAF, service mesh và packet capture

| Tầng | Điểm dễ lộ | Biện pháp |
|---|---|---|
| **Reverse proxy** | Request line, query, headers | Safe log format và header redaction |
| **CDN/WAF** | Request samples, security analytics | Bảo vệ exports và không capture secrets |
| **API Gateway** | HTTP body/header debug | Tắt full capture ở routes OAuth |
| **Service mesh** | Access logs, tracing baggage | Safe telemetry policy ở proxy |
| **HTTP client SDK** | Wire logs và exception dumps | Không bật verbose secret logging |
| **Packet capture** | Payload plaintext sau TLS termination | Chỉ capture khi được duyệt |
| **Browser HAR** | Cookies, headers, token responses | Sanitize trước khi gửi support |
| **Load balancer** | Full URL/query | Log route/category thay raw URL |

### 14.1. TLS không che token khỏi logger của endpoint

TLS bảo vệ kết nối. Sau TLS termination, application/proxy có thể thấy Authorization header để xử lý request. Vì vậy log policy phải bao phủ **bên trong trusted endpoints**, không chỉ network.

### 14.2. Bảo vệ cả inbound lẫn outbound

~~~text
Client -> RS:
  Authorization: Bearer <AT>

RS -> AS introspection:
  Authorization: Basic <RS_CREDENTIAL>
  token=<AT>
~~~

Một RS có thể không log ingress headers nhưng vẫn log full **outbound HTTP request** khi AS trả 500. Cả hai hướng đều cần redaction.

## 15. Browser HAR, screenshots và support bundles

HAR export có thể ghi token endpoint response, Authorization headers, Cookies, callback code, DPoP proof và API responses.

### 15.1. Tiếp nhận HAR an toàn

1. Không yêu cầu người dùng gửi full HAR qua kênh rộng quyền.
2. Có hướng dẫn sanitized HAR export.
3. Tạo upload channel bảo vệ với quyền đọc/retention.
4. Scan/sanitize trước khi support xem.
5. Không dùng extension/tool chưa được phép để mở file nhạy cảm.
6. Nếu HAR có live credentials, đánh giá revocation/rotation theo risk.
7. Xóa file cục bộ và attachments theo retention policy.

### 15.2. Bundle chẩn đoán phải có manifest

~~~yaml
support_bundle:
  include:
    - service_version
    - safe_route_statistics
    - status_code_counts
    - latency_histograms
    - sanitized_request_ids
  exclude:
    - authorization_headers
    - dpop_headers
    - cookies
    - token_endpoint_bodies
    - introspection_request_bodies
    - private_keys
    - environment_secrets
    - raw_heap_dumps
~~~

**Schema chỉ minh họa**, không phải cấu hình chuẩn của framework. Ảnh chụp DevTools hoặc browser console cũng có thể chứa tokens và cần được che trước khi upload.

## 16. CI/CD, test output và local debugging

### 16.1. Test failure snapshots

Một test có thể vô tình in:

~~~text
Expected: {"status":"success"}
Actual:   {"access_token":"<RAW_AT>","refresh_token":"<RAW_RT>"}
~~~

Test chỉ nên assert kiểu/field presence và trạng thái cần thiết, không snapshot toàn bộ token response.

### 16.2. Shell verbose mode

Không in command chứa secret hoặc full HTTP request từ **curl -v** trong CI logs. Masking CI là guardrail phụ trợ; nhiều định dạng/encoding có thể vượt mask.

### 16.3. Không dùng live production token để reproduce bug

Sử dụng staging AS và test credentials có audience/scope thấp. Không dán token thật vào issue trackers, chat, paste services hoặc công cụ không được tổ chức cho phép.

### 16.4. Build artifacts và test reports cũng là sinks

Xét cả screenshots, test attachments, XML reports, debug artifacts, pipeline console logs và local files. Những nơi này có thể có retention dài và quyền đọc khác với production logs.

## 17. Thiết kế pipeline phòng vệ nhiều lớp

~~~mermaid
flowchart TD
    A["Request có token"] --> B["Ứng dụng tạo safe structured event"]
    B --> C["SDK: bỏ unsafe attributes"]
    C --> D["Collector: schema/secret guard"]
    D --> E["Log/APM: RBAC, encryption, retention"]
    E --> F["UI/export: secondary masking"]
    F --> G["Sanitized support output"]
    A -.-> H["Cấm raw dump mặc định"]
~~~

| Lớp | Kiểm soát | Vì sao vẫn cần lớp khác? |
|---|---|---|
| Producer | Không emit secret fields | Instrumentation mới có thể thêm data |
| SDK | Sensitive attribute filtering | Collector có thể nhận producer khác |
| Collector | Reject/scrub unsafe events | Agent có thể đã lưu buffer trước scrub |
| Storage | RBAC, encryption, retention | Gốc đã bị lộ vẫn cần purge |
| Dashboard/export | Secondary masking | Không chứng minh raw store sạch |
| Incident response | Purge và revoke/rotate | Không ngăn rò mới nếu producer còn sai |

### 17.1. Fail-safe khi sanitizer lỗi

Không có cơ chế **“scrubber lỗi thì ghi raw event cho dễ debug”**. Có thể drop event nguy hiểm, giữ safe counters và cảnh báo sanitizer failure.

### 17.2. Những nơi dễ bị bỏ sót

- SDK batching queue.
- Sidecar/local agent spill-to-disk.
- Dead-letter queue khi collector lỗi.
- Retry buffers và exporter backpressure.
- Object storage archive và snapshots.
- Vendor telemetry ingestion.
- Alert/ticket/email/chat attachments.
- Demo/test dashboards và data exports.

**Phải kiểm tra đường dữ liệu thực tế, không chỉ producer và màn hình cuối.**

## 18. Allowlist, denylist và dữ liệu lồng nhau

**Allowlist** chỉ cho phép các trường được duyệt trong event; **denylist** xóa những trường nguy hiểm đã biết. Ưu tiên allowlist tại producer, sau đó dùng denylist/secret detection ở các tầng khác như guardrail.

### 18.1. Các trường chẩn đoán thường có ích

~~~text
event_name
timestamp
request_id
trace_id
service_name
environment
http_method
route_template
http_status
duration_ms
auth_outcome
auth_reason_category
introspection_cache_hit
introspection_latency_ms
~~~

Cần validate từng trường: raw route có thể chứa secret; request_id do Client tự khai có thể mang control characters; auth_reason không được là exception text tùy ý.

### 18.2. Danh sách từ chối bổ sung

~~~text
authorization
proxy-authorization
cookie
set-cookie
dpop
access_token
refresh_token
client_secret
client_assertion
code
code_verifier
assertion
password
api_key
x-api-key
private_key
~~~

Denylist đơn thuần có thể bỏ sót **nested request.headers.Authorization** hoặc field name mới, nên không thay thế schema allowlist.

### 18.3. JSON lồng nhau

~~~json
{
  "request": {
    "headers": {"Authorization": "Bearer <SECRET>"},
    "body": {"refresh_token": "<SECRET>"}
  },
  "response": {
    "body": {"access_token": "<SECRET>"}
  }
}
~~~

Một filter chỉ xóa trường access_token tại top-level không xử lý đúng payload trên. Nếu bắt buộc scrub nested structures, cần parser có giới hạn độ sâu/kích thước, nhưng tránh dùng free-text regex làm chứng cứ “đã xử lý mọi token”.

Opaque tokens có thể là chuỗi tùy định dạng AS cấp, có thể nằm ở URL encoding, JSON strings, form values hoặc buffers. **Không có một regex phổ quát nhận diện mọi opaque token.**

### 18.4. Không log raw payload khi sanitizer lỗi

Sai: parser error → logger.dump(original_payload). Điều này khiến chính nhánh lỗi ghi secret. Nên log **error category, schema version, bounded payload size**, không raw body.

## 19. Pseudocode: structured safe logging ở Resource Server

~~~python
SAFE_AUTH_OUTCOMES = {"allowed", "denied", "unavailable"}
SAFE_REASONS = {
    "ok",
    "inactive",
    "expired",
    "audience_mismatch",
    "insufficient_scope",
    "sender_proof_invalid",
    "introspection_timeout",
    "internal_error",
}

def safe_enum(value, allowed, fallback="unknown"):
    return value if value in allowed else fallback

def build_safe_resource_event(request, response, auth_decision):
    method = safe_enum(
        request.method,
        {"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"},
    )

    return {
        "event": "resource_request_completed",
        "request_id": trusted_server_request_id(),
        "http_method": method,
        "route_template": trusted_router_template(request),
        "http_status": int(response.status_code),
        "auth_outcome": safe_enum(
            auth_decision.outcome, SAFE_AUTH_OUTCOMES
        ),
        "auth_reason": safe_enum(
            auth_decision.reason, SAFE_REASONS
        ),
        "duration_ms": bounded_duration_ms(request),
    }

def log_safe_resource_event(logger, request, response, auth_decision):
    event = build_safe_resource_event(request, response, auth_decision)

    # KHÔNG thêm:
    # request.headers, request.url, request.body, response.body,
    # access_token, refresh_token, introspection request/response.
    logger.info("resource_request_completed", extra=event)
~~~

### 19.1. Vì sao cách này hiệu quả?

Vẫn có thể trả lời:

- HTTP status, route và thời gian xử lý?
- Token bị từ chối do expired, inactive hay audience mismatch?
- Tỷ lệ lỗi thay đổi sau deploy không?

Không cần raw token. Đoạn mã chỉ minh họa, chưa thay một middleware production hoàn chỉnh.

### 19.2. Formatter hoặc agent có thể phá bảo đảm

Một event an toàn vẫn có thể bị bổ sung full request object bởi middleware/APM instrumentation. Kiểm tra cả logging formatters, automatic exception capture và HTTP clients.

## 20. Pseudocode: chỉ log headers an toàn

~~~python
SAFE_HEADER_NAMES = {
    "accept",
    "content-type",
}

def diagnostic_headers(headers):
    safe = {}

    for name, values in headers.items():
        normalized_name = str(name).strip().lower()

        if normalized_name not in SAFE_HEADER_NAMES:
            continue

        cleaned_values = []
        for value in normalize_multivalue_header(values):
            if is_bounded_printable_text(value, max_chars=128):
                cleaned_values.append(value)

        if cleaned_values:
            safe[normalized_name] = cleaned_values

    return safe
~~~

Vẫn cần chống duplicate headers, encoding bất thường, log injection và untrusted values. **Không tự cho phép toàn bộ User-Agent hoặc X-Request-ID**, vì chúng có thể chứa dữ liệu do Client tự khai.

### 20.1. Vì sao không mask một vài ký tự token?

~~~text
Bearer **************9A2C
~~~

Dù ít nguy hiểm hơn token nguyên vẹn, suffix/prefix vẫn tạo correlation ngoài dự kiến. Tốt nhất là **không log field** hoặc ghi giá trị cố định **[REDACTED]**.

## 21. Khi cần tương quan theo token: fingerprint có kiểm soát

Đôi khi đội vận hành cần biết hai sự kiện có liên quan cùng token hay không mà không giữ raw token. Một thiết kế có thể dùng HMAC dưới key riêng:

~~~text
token_ref = HMAC-SHA256(
    diagnostic_correlation_secret,
    raw_access_token
)

safe_event:
  request_id=req-123
  token_ref=<RESTRICTED_PSEUDONYMOUS_ID>
  auth_result=expired
~~~

### 21.1. HMAC có giải quyết tất cả không?

Không. Nó giúp người chỉ biết log khó đối chiếu token ngoài hệ thống nếu không biết HMAC key, nhưng token_ref vẫn là định danh pseudonymous có thể liên kết hoạt động. Nó cần RBAC, mục đích rõ, retention phù hợp.

Plain hash của token entropy cao có thể khó đảo ngược, nhưng cho phép người đã có token tự tính digest để dò log. HMAC hạn chế đường liên kết này khi key được bảo vệ.

### 21.2. Thiết kế token_ref

- Chỉ tạo nếu nghiệp vụ điều tra thật sự cần.
- Không dùng raw token, token prefix hoặc refresh token làm log ID.
- HMAC secret tách khỏi lookup key và signing keys.
- Bảo vệ, rotate key và domain separation theo hệ thống/tenant nếu cần.
- Không phát fingerprint ra dashboard/vendor rộng quyền.
- Không dùng fingerprint làm bằng chứng authorization.
- Không tự log token trong lúc tính fingerprint.

### 21.3. Fingerprint không xác minh token

Một token_ref tồn tại trong log không chứng minh token còn active. RS vẫn cần AS introspection, expiration, audience, scope và sender proof.

## 22. Phát hiện dữ liệu chẩn đoán có credential

### 22.1. Những lớp phát hiện

- Schema validator chặn fields không được phép.
- Detector nhận diện những trường HTTP/OAuth nhạy cảm.
- Secret scanner kiểm tra một số pattern đã biết.
- Canary test với chuỗi giả định danh duy nhất.
- Config review phát hiện bật raw header/body capture.
- Audit quyền export và thay đổi logging instrumentation.

**Scanner theo regex/entropy là phụ trợ**, không chứng minh mọi opaque token được phát hiện.

### 22.2. Metrics phù hợp

| Metric | Ý nghĩa |
|---|---|
| **telemetry_unsafe_field_blocked_total** | Producer/collector cố ghi field cấm |
| **diagnostic_canary_detected_total** | Canary xuất hiện tại sink không mong muốn |
| **sanitizer_error_total** | Scrubber/validator lỗi |
| **raw_http_capture_enabled** | Cấu hình capture headers/body |
| **sensitive_export_job_total** | Đang có export log cần kiểm soát |
| **purge_verification_pending** | Bản sao chưa xử lý xong |
| **credential_exposure_incident_total** | Sự cố đã ghi nhận |
| **revocation_after_leak_total** | Hành động đối với credentials |
| **agent_spill_to_disk_total** | Agent phải lưu buffer lên disk |

Không đưa raw secret vào metric label hoặc alert body.

### 22.3. Canary không có quyền OAuth

~~~text
TEST_ONLY_OPAQUE_CANARY_ACCESS_74A1D
TEST_ONLY_OPAQUE_CANARY_REFRESH_82E6F
~~~

Các giá trị giả này **không do AS cấp** và không được dùng làm token production. Mục đích là kiểm tra SDK, collector, SIEM và support export có vô tình capture raw credential-shaped input hay không.

Không thấy canary trên dashboard chưa đủ; cần kiểm tra raw ingestion, agent buffers và exports trong phạm vi được phép.

### 22.4. Không tạo thêm bản sao khi tìm token bị lộ

Tránh paste raw token vào SIEM search, ticket, email hoặc chat: query history và notifications có thể tiếp tục giữ secret. Ưu tiên **event ID, time range, field path hoặc HMAC reference trong workflow hạn chế**.

## 23. Khi token đã có trong log

Ví dụ incident report đã được sanitize:

~~~text
2026-12-05T10:05Z
service=orders-api
Authorization: Bearer <REDACTED_IN_REPORT>
~~~

Lúc này sửa logger mới chỉ ngăn bản sao mới. Event cũ có thể đã được gửi qua nhiều nơi.

### 23.1. Data lineage

~~~mermaid
flowchart LR
    A["App stdout"] --> B["Agent / node buffer"]
    B --> C["Message queue"]
    C --> D["Central SIEM index"]
    D --> E["Exported reports"]
    D --> F["Backups / snapshots"]
    D --> G["Alert / ticket copies"]
    C --> H["Dead-letter queue"]
    E --> I["Vendor / support"]
~~~

Cho từng nơi, ghi lại owner, data class, exposure window, quyền đọc/export, retention, replicas và khả năng purge.

### 23.2. Không tìm lỗi bằng cách dán token vào nơi khác

~~~text
Không paste full leaked token vào:
  - Search bar của SIEM
  - Support ticket rộng quyền
  - Team chat
  - Email hoặc external portal
~~~

Thao tác này có thể nhân bản bí mật. Dùng correlation IDs và secure incident evidence workflow.

## 24. Playbook xử lý token leakage

### 24.1. Bước 1 — phân loại

- Token class: Bearer AT, DPoP-bound AT, refresh token, Client secret, RS introspection secret, cookie hay key?
- Resource audience, scope và expiration?
- Credential có còn active, có sender-binding không?
- Token xuất hiện lần đầu khi nào?
- Logs/traces đã được export tới đâu?
- Có bằng chứng token bị sử dụng trái phép không?

### 24.2. Bước 2 — ngừng rò mới

- Tắt raw headers/body capture ở producer.
- Chặn outbound exporter đang phát tán secret.
- Hạn chế truy cập dataset, dashboards và exports.
- Chặn alert gửi full raw event.
- Sửa source logging và test lại bằng canary.

### 24.3. Bước 3 — đánh giá credential response

- Với active Bearer AT: cân nhắc revoke token/grant theo rủi ro.
- Với RT: revoke/rotate refresh family, rà soát reuse detection.
- Với Client/RS secret: rotate/revoke credential và giới hạn scope.
- Với DPoP/mTLS private key: xử lý key compromise và bound tokens.
- Với session cookie: invalidate session theo chính sách.

### 24.4. Bước 4 — kiểm kê và purge

- Lập manifest producer → agent → collector → store → vendor → backups.
- Xử lý raw logs, queues, dead-letter, exports, tickets và support bundles.
- Giữ evidence tối thiểu được bảo vệ nếu IR/legal hold cần.
- Ghi kết quả verified/pending/technical limit cho từng nơi.
- Không để truy vấn kiểm tra phát sinh bản sao token mới.

### 24.5. Bước 5 — xác minh phục hồi

- Dùng synthetic traffic qua success/error paths.
- Kiểm tra raw export, không chỉ viewer.
- Xác nhận AS/RS authz vẫn đúng sau đổi logging.
- Đo revocation propagation và dấu hiệu replay.
- Ghi closure report phân biệt **credential invalidation** và **data purge**.

## 25. Xóa dữ liệu tồn tại và giới hạn của purge

| Nơi lưu | Cách xử lý điển hình | Giới hạn |
|---|---|---|
| Searchable log index | Delete/reindex sanitized records | Segments/replicas có thể còn tạm |
| Object storage | Delete/rewrite objects | Versioning và object lock |
| Message/dead-letter queue | Purge theo manifest | Consumers có thể đã sao chép |
| Agent local buffer | Stop producer và xử lý buffer | Dữ liệu trên node/sidecar |
| APM/SIEM vendor | Purge API hoặc support ticket | Cần vendor confirmation |
| Support/HAR attachment | Delete/sanitize, restrict access | Email/download copies |
| Backup/snapshot | Restrict/lifecycle/crypto erase khi phù hợp | Không luôn xóa chọn lọc |
| Immutable audit/WORM | Access restriction và retention handling | Không thể/không được phép xóa ngay |

### 25.1. Không tuyên bố “đã xóa sạch” nếu thiếu bằng chứng

~~~text
PRODUCER_FIXED=VERIFIED
SEARCH_INDEX_PURGED=VERIFIED
COLLECTOR_BUFFERS=VERIFIED
VENDOR_PURGE=AWAITING_CONFIRMATION
BACKUPS=RESTRICTED_UNTIL_RETENTION_END
EXPORTED_COPIES=UNDER_INVESTIGATION
CREDENTIALS=REVOKED_OR_ROTATED_PER_ASSESSMENT
~~~

Một deletion job thành công **không chứng minh mọi replicas/snapshots/downloads đã biến mất**. Báo cáo rõ phần giới hạn.

### 25.2. Immutable logs và legal hold

Nếu bản ghi nằm trong immutable audit, retention hoặc legal hold, không tự phá bằng chứng. Cần phối hợp policy bảo mật/pháp lý, hạn chế quyền đọc/export, đánh giá crypto erase nếu được phép, đặt thời hạn xử lý và **thu hồi credential có nguy cơ**.

### 25.3. Không dùng production secret để thử purge

Tạo synthetic record chứa canary không có quyền OAuth, chạy test trong môi trường được ủy quyền. Không sao chép production tokens sang test dataset.

## 26. Vì sao purge log không thay thế token revocation?

Giả sử:

~~~text
09:00  AS cấp opaque Bearer access token, exp=09:15.
09:02  Proxy vô tình ghi token trong access log.
09:03  Một người không được phép tải bản log.
09:05  Đội bảo mật phát hiện sự cố.
09:08  Log index đã được purge.
09:09  Bản token đã tải vẫn tồn tại ngoài hệ thống.
09:15  Token hết hạn nếu chưa bị revoke sớm.
~~~

**Xóa log lúc 09:08 không thể thu hồi bản sao đã tải lúc 09:03.** Khả năng token tiếp tục được dùng phụ thuộc trạng thái AS, thời hạn, audience, scope và sender constraint.

### 26.1. Introspection và revocation

Với opaque token, RS thường hỏi AS theo [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662). Nếu AS thu hồi token, introspection mới có thể trả:

~~~json
{"active": false}
~~~

Nhưng RS có thể cache positive result trong một khoảng ngắn. Positive cache TTL cần được giới hạn theo exp và revocation-lag budget. **Purge log không tự invalidation introspection cache**, và việc AS đã revoke không chứng minh mọi RS đã lập tức nhận được trạng thái mới.

### 26.2. Ưu tiên theo credential class

| Credential đã lộ | Hành động cần đánh giá |
|---|---|
| Bearer AT còn hạn | Revoke token/grant theo scope, audience và risk |
| DPoP-bound AT lộ riêng | Đánh giá giảm rủi ro khi private key chưa lộ; vẫn xử lý leak |
| Refresh token | Revoke family/rotation, rà soát active descendants |
| Client secret | Rotate/revoke và đánh giá quyền issuance |
| RS introspection credential | Rotate/revoke, AS authorization hạn chế caller |
| Session cookie | Invalidate session theo policy |
| DPoP/mTLS private key | Key compromise response và reauthorization/bound token revocation |

Không để việc purge kéo dài trở thành lý do trì hoãn xử lý credential đang active có tác động cao.

### 26.3. Không mặc định mọi token cùng một hạn

Access token có thể sống vài phút, nhưng refresh token và Client secrets có lifecycle khác. Một bản ghi diagnostic có cả token response **AT mới và RT mới** có thể vẫn rủi ro sau khi AT cũ hết hạn.

## 27. Sender-constrained tokens và nội dung phải che

### 27.1. DPoP-bound opaque token

DPoP-bound token gắn với public key; RS cần kiểm tra proof JWT theo [RFC 9449](https://www.rfc-editor.org/rfc/rfc9449). Nếu chỉ raw AT bị lộ nhưng Client private key vẫn an toàn, attacker khó tạo proof đúng key binding để dùng token trên RS độc lập.

Tuy nhiên:

- Raw access token **vẫn là dữ liệu nhạy cảm**.
- DPoP proof JWT trong header không nên được log.
- Proof có thể bị thử replay trước khi hết hạn/chưa bị đánh dấu jti used.
- Private key trong dump/bundle có thể phá bảo đảm sender constraint.
- DPoP không tự giải quyết lỗi scope, audience hay tenant authorization.

### 27.2. mTLS-bound token

mTLS certificate-bound access token có thể ràng buộc với thumbprint chứng thư. Việc lộ token riêng lẻ có thể ít nguy hiểm hơn Bearer token, nhưng **private key/chứng thư và workload identity** vẫn cần được bảo vệ.

Không export private keys, Client credentials hoặc raw TLS debugging dumps trong support bundle.

### 27.3. Không log DPoP proof vì nó “chỉ là JWT”

Ví dụ claims của proof:

~~~json
{
  "jti": "proof-unique-id",
  "htm": "GET",
  "htu": "https://api.example.vn/orders/123",
  "iat": 1893488460,
  "ath": "<HASH_OF_ACCESS_TOKEN>"
}
~~~

Một proof có chữ ký và thời gian chấp nhận ngắn nhưng vẫn có thể bị thử replay trong những điều kiện nhất định. Log nó làm tăng bề mặt phát tán và metadata nhạy cảm.

## 28. Policy-as-code cho dữ liệu chẩn đoán

Đây là schema **minh họa**, không phải cấu hình chính thức của AS/SDK cụ thể.

~~~yaml
diagnostics_security_policy:
  default:
    capture_request_headers: false
    capture_request_body: false
    capture_response_headers: false
    capture_response_body: false
    capture_full_url: false
    capture_stack_local_variables: false

  http:
    allowed:
      - method
      - route_template
      - response_status
      - duration_ms
      - server_generated_request_id
    forbidden:
      - authorization
      - proxy_authorization
      - cookie
      - set_cookie
      - dpop
      - api_key

  oauth:
    log_access_token_value: false
    log_refresh_token_value: false
    log_client_secret: false
    log_introspection_raw_request: false
    log_token_endpoint_raw_response: false
    log_authorization_code_and_verifier: false
    log_safe_result_categories: true

  telemetry:
    use_event_allowlist: true
    block_sensitive_fields: true
    forbid_token_metric_labels: true
    forbid_credential_in_baggage: true

  support:
    require_sanitized_bundle: true
    restrict_memory_dumps: true

  incident:
    require_credential_exposure_assessment: true
    require_data_lineage_inventory: true
    require_purge_verification: true
~~~

### 28.1. Owner theo tầng

| Tầng | Owner thường phù hợp |
|---|---|
| AS token endpoint, introspection logs | Identity/OAuth team |
| RS authentication middleware | API/service team |
| Gateway, WAF, CDN, proxy logs | Platform/Network team |
| SDK, APM, tracing, collector | Observability team |
| SIEM, secret detection, incident coordination | Security operations |
| HAR, support bundles, ticket attachments | Support/security |
| Backup, export, retention, vendor contracts | Infrastructure/privacy |
| Token revoke/Client credential rotation | AS/Client owner phối hợp IR |

Policy không có owner, kiểm thử và enforcement là một khoảng trống quản trị thực sự.

## 29. Case study 1: sửa debug 401 ở orders-api

### 29.1. Trước khi sửa

~~~text
ERROR GET /orders/123?debug=true
Authorization: Bearer <RAW_ACCESS_TOKEN>
introspection_request: token=<RAW_ACCESS_TOKEN>
introspection_response: {"active":false}
status=401
~~~

Một request đã tạo ít nhất hai bản sao AT trong cùng event; còn có thể xuất hiện tại Gateway, HTTP client logs và APM.

### 29.2. Sau khi sửa

~~~json
{
  "event": "oauth_authorization_denied",
  "service": "orders-api",
  "request_id": "req-54f9",
  "route_template": "/orders/{id}",
  "http_status": 401,
  "auth_result": "inactive",
  "issuer_id": "trusted-as",
  "introspection_duration_ms": 18,
  "cache_hit": false
}
~~~

Đủ để trả lời AS trả inactive, route nào lỗi và introspection có chậm không.

### 29.3. Không thay đổi ý nghĩa authorization

~~~text
AS returns active=false      -> reject.
Missing or wrong audience    -> reject.
Insufficient scope           -> reject operation.
AS timeout with no valid cache -> fail closed.
~~~

Xóa token khỏi log là thay đổi **diagnostics**, không được làm suy yếu các kiểm tra active, exp, audience, scope hoặc quyền tài nguyên.

## 30. Case study 2: refresh token trong APM response capture

### 30.1. Bối cảnh

Một confidential OAuth Client gửi:

~~~text
POST /oauth2/token
grant_type=refresh_token
refresh_token=RT-1
~~~

AS có thể trả AT-2 và RT-2 theo refresh token rotation policy. APM tự capture request/response body để debug token endpoint.

### 30.2. Điểm nguy hiểm

RT-1 sau refresh có thể đã được đánh dấu USED; nhưng **RT-2 trong response vừa cấp** vẫn đang active. Nếu APM log cả response, attacker có thể có credential mới nhất. Chỉ revoke RT-1 **không đủ**.

### 30.3. Phản ứng

1. Tắt raw body capture ở token endpoint và agents.
2. Cô lập log/APM index và hạn chế export.
3. Kiểm kê response bodies, refresh families và exposure window.
4. Revoke/rotate RT family và Client credentials theo risk assessment.
5. Xử lý vendor/export/backup copies.
6. Chạy synthetic refresh canary kiểm tra fix.
7. Theo dõi refresh reuse/invalid_grant và khả năng reauthorization.

**Bài học:** với token rotation, log response có thể làm lộ **refresh token kế tiếp**, không chỉ credential cũ đã dùng.

## 31. Ma trận kiểm thử loại bỏ token khỏi dữ liệu chẩn đoán

| Kịch bản | Kết quả mong đợi |
|---|---|
| RS nhận Authorization: Bearer | Raw token không vào app log |
| RS nhận Authorization: DPoP | Không ghi raw AT/proof |
| authorization viết thường hoặc hoa hỗn hợp | Được redaction như nhau |
| HTTP header duplicate/multi-value | Không có giá trị nào bị lộ |
| Cookie và Set-Cookie chứa credential | Không ghi |
| Custom X-API-Key/X-Access-Token | Không ghi theo policy |
| AS POST token refresh body | Không log raw RT |
| AS trả response access_token/refresh_token | Không log body thô |
| Token endpoint trả 400/500 | Không tự bật raw request dump |
| Client assertion và code_verifier | Không xuất hiện trong diagnostics |
| Introspection request có token | Không log token |
| Introspection Authorization Basic | Không log RS caller credential |
| Introspection active=false | Không log raw presented token |
| Introspection active=true | Metadata theo allowlist |
| Bearer token trong URL query | Không log full URL |
| OAuth callback có code/state | Không ghi raw query |
| Percent-encoded token query | Không lọt qua raw URL capture |
| Untrusted token trong route path | Chỉ ghi trusted route template |
| Error reporter capture local variables | Tắt hoặc kiểm soát đúng |
| HTTP exception có full request | Không log raw exception dump |
| APM auto header capture | Sensitive attributes bị tắt |
| Trace url.full chứa query | Không export raw URL |
| Baggage có token canary | Bị loại |
| Metrics có token label | Không emit |
| Alert từ authentication 401 | Không đính kèm raw event/secret |
| Gateway/WAF request sample | Không chứa raw credentials |
| Service mesh access log | Không chứa token |
| SDK batching queue | Không có raw token theo chuẩn |
| Collector dead-letter queue | Không giữ raw secret |
| Agent spill-to-disk | Cấu hình bảo vệ và kiểm thử |
| Support HAR file | Sanitized trước khi upload |
| Screenshot browser network tab | Token được che |
| Crash dump | Hạn chế quyền, mã hóa, retention |
| CI test failure | Không in token response |
| SDK/agent version upgrade | Canary regression test PASS |
| Nested JSON token field | Không vượt event allowlist |
| New custom secret field | Không tự được log |
| Sanitizer lỗi/timeout | Không fallback emit raw event |
| Payload có newline/control characters | Không tạo log injection |
| UI hiện [REDACTED] | Kiểm tra raw export cũng sạch |
| HMAC token_ref được sử dụng | Không log raw token/key |
| HMAC key rotation | Không tạo raw token events |
| Purge SIEM index | Verify query/export và replicas |
| Object store versioning | Đánh giá versions/archives |
| Vendor purge request | Theo dõi confirmation |
| Backup không xóa chọn lọc được | Hạn chế quyền và ghi residual risk |
| Raw AT còn active trong log | Đánh giá revocation |
| Refresh token trong APM | Đánh giá family/rotation |
| RS introspection credential lộ | Rotate/revoke tại AS |
| Private key trong dump | Key compromise response |
| AS revoked token nhưng RS cache cũ | Giới hạn revocation lag |
| Sau deploy fix producer | Synthetic traffic không tạo raw secrets |

### 31.1. Synthetic canary end-to-end

~~~text
Given:
  TEST_ONLY_CANARY_ACCESS_74A1D
  TEST_ONLY_CANARY_REFRESH_82E6F
  Không token nào được AS cấp hoặc có quyền truy cập.

When:
  Gửi requests staging qua Gateway -> RS -> AS.
  Chạy paths thành công, 401, 403 và 5xx.
  Thu logs, traces, APM, alerts, queues, exports,
  bundle và buffers được phép kiểm tra.

Then:
  Không có raw canary tại sinks được quản lý.
  Safe diagnostic fields vẫn đầy đủ.
  Không chỉ dựa vào UI masking.
~~~

### 31.2. Test purge synthetic data

~~~text
Given:
  Synthetic event chứa test-only canary đã được ingest.

When:
  Chạy approved purge workflow ở test environment.

Then:
  Event không còn query/export ở stores hỗ trợ.
  Replicas/buffers/archives được kiểm kê.
  Backup/immutable retention limitations được ghi minh bạch.
~~~

**Không dùng production access/refresh token thật để thử pipeline hoặc deletion.**

## 32. Monitoring, SLO và review định kỳ

Ví dụ mục tiêu nội bộ:

- Không chủ động ghi raw credentials trong các approved diagnostic event schemas.
- Token-bearing endpoints đều có redaction regression tests.
- CI chặn release khi canary leak test thất bại.
- Mỗi producer/destination có owner và access/retention policy.
- Debug mode có approval, time limit và không bypass secret policy.
- Mỗi incident token leakage có quyết định revoke/rotate được ghi.
- Purge status được phân thành verified, pending, technically unavailable.

### 32.1. Sau nâng cấp SDK/collector

Kiểm tra lại:

- Header/body capture có bật lên không?
- Exception reporter thu local variables không?
- Agent buffers và dead-letter queues có raw events không?
- APM/vendor exports và support bundles có an toàn không?
- Canary xuất hiện ở đâu trong success/error paths?

### 32.2. Không suy “0 alerts = sạch”

Nếu scanner bị tắt hoặc không nhận diện opaque token, 0 alerts không chứng minh hệ thống an toàn. Cần **positive canary tests, schema validation và periodic data lineage audits**.

## 33. Những sai lầm phổ biến

| Sai lầm | Vì sao không đủ? | Cách khắc phục |
|---|---|---|
| Che token ở dashboard | Raw index/API export có thể còn | Chặn tại nguồn, kiểm tra sinks |
| Chỉ lọc regex Bearer | Opaque/custom credentials bỏ sót | Allowlist schema |
| Log full request khi HTTP lỗi | Tăng lộ token khi 401/500 | Safe error category |
| Log vài ký tự token để debug | Tạo correlation identifier ngoài ý định | Server request ID |
| Dùng token làm metric label | Lộ token, cardinality cao | Enum labels |
| Đưa token vào tracing baggage | Lan qua nhiều services | Safe trace context |
| Collector scrub nhưng agent lưu trước | Buffer còn raw event | Chặn producer/SDK |
| Quên outbound introspection logging | Lộ AT và RS credential | Bảo vệ cả ingress/egress |
| Error reporter dump local variables | Token trong stack frame | Tắt/giới hạn capture |
| HAR chưa sanitize vào support | Lộ cookie/code/token | Secure sanitized upload |
| APM log token response mới | Refresh token active bị lộ | Cấm response capture |
| Regex scan heap dump rồi tuyên bố sạch | Binary copies khó phát hiện | Restrict dump access |
| Xóa index rồi tuyên bố purge hoàn toàn | Có backup/exports/replicas | Manifest và verification |
| Purge nhưng không revoke AT/RT | Attacker có bản sao | Credential response độc lập |
| Dán token vào search/ticket | Tạo thêm bản sao | Safe identifiers |
| Legal-hold logs bị xóa tùy tiện | Mất evidence | Restricted retention handling |
| Chỉ API team chịu trách nhiệm | Gateway/APM/support bị bỏ sót | End-to-end ownership |

## 34. Checklist phòng ngừa và ứng cứu

### 34.1. Trước triển khai

- [ ] Inventory tất cả producer/sink có thể capture token.
- [ ] AS không log raw token endpoint requests/responses.
- [ ] AS không log raw introspection token hoặc caller credential.
- [ ] RS không log Authorization, DPoP, Cookie và raw body.
- [ ] Gateway, CDN/WAF, proxy, service mesh áp safe log formats.
- [ ] Structured logging dùng allowlist, không serialize full HTTP objects.
- [ ] Không lưu raw callback query, code/verifier hoặc token trong URL.
- [ ] Error reporting không capture stack local variables nhạy cảm.
- [ ] APM/SDK/collector không lưu sensitive attributes.
- [ ] Trace baggage, metrics và alerts không chứa token.
- [ ] Crash/heap dumps chỉ được phép theo chính sách chặt.
- [ ] HAR và support bundles được sanitize.
- [ ] CI/debug artifacts không chứa production credentials.
- [ ] Synthetic canary tests bao phủ success và error paths.
- [ ] Sanitizer lỗi không khiến hệ thống log raw payload.
- [ ] Log storage có RBAC, encryption, retention và audit.
- [ ] Vendor exports/backup có owner và deletion policy.
- [ ] Nếu dùng HMAC fingerprint, có mục đích/retention/key protection rõ.

### 34.2. Khi phát hiện lộ credential

- [ ] Phân loại credential, thời hạn, audience/scope, mức tác động.
- [ ] Ngừng producer tạo secret events.
- [ ] Cô lập diagnostic datasets và exports liên quan.
- [ ] Không chép raw token vào query history/chat/ticket.
- [ ] Đánh giá AT revocation, RT family, Client secret/key rotation.
- [ ] Đo AS/RS revocation propagation và cache lag.
- [ ] Lập data lineage qua buffers, queues, SIEM, vendor, backup.
- [ ] Purge/sanitize theo khả năng từng hệ thống.
- [ ] Không phá evidence/retention obligations tùy tiện.
- [ ] Ghi rõ phần chưa thể xóa và quyền hạn chế còn áp dụng.
- [ ] Test lại bằng canary không có quyền thật.
- [ ] Theo dõi token replay/refresh reuse sau incident.
- [ ] Closure report tách riêng **credential invalidation** và **data purge**.

## 35. Câu hỏi tự kiểm tra

1. Vì sao opaque token khó đoán vẫn là credential cần bảo mật?
2. Không thu thập, redaction, masking, purge và revocation khác nhau thế nào?
3. Vì sao dashboard [REDACTED] chưa bảo đảm raw storage sạch?
4. Những nơi nào có thể ghi token ngoài application logger?
5. Vì sao cần bảo vệ cả token endpoint response và introspection request?
6. Introspection request chứa những credential nào?
7. Vì sao active=false không cho phép log raw token?
8. Vì sao nhánh 401/500 vẫn phải tuân redaction?
9. Query callback có thể chứa credential gì?
10. DPoP header cần che dù proof là JWT có chữ ký vì sao?
11. Trace baggage làm token lan truyền thế nào?
12. Vì sao token không được dùng làm metric label?
13. Một exception reporter có thể thu local variables bằng cách nào?
14. Vì sao regex không đủ để xác nhận heap dump sạch?
15. Gateway có thể lộ token ngay cả khi RS logging an toàn không?
16. Vì sao allowlist thường vững hơn denylist?
17. Route template có thể không an toàn trong điều kiện nào?
18. Vì sao response mới trong refresh rotation đặc biệt nhạy cảm?
19. HMAC token fingerprint mang lại lợi ích và residual risk gì?
20. HMAC fingerprint có thay introspection không?
21. Vì sao không paste raw token vào SIEM search?
22. Data lineage của diagnostic event gồm những lớp nào?
23. Vì sao index purge không chứng minh backups đã biến mất?
24. Immutable audit chứa secret cần xử lý thế nào?
25. Vì sao revoke và purge cần được làm độc lập?
26. Nếu attacker tải Bearer token trước purge, điều gì còn có thể xảy ra?
27. DPoP token lộ riêng khác token + private key lộ ra sao?
28. Introspection cache ảnh hưởng revocation lag như thế nào?
29. Synthetic canary token có nên là production token hợp lệ không?
30. Vì sao kiểm thử UI khác kiểm thử raw agent buffers?
31. Nâng SDK APM có thể phá redaction như thế nào?
32. Nên dùng metric nào để phát hiện sanitizer failure?
33. Incident closure report cần ghi những trạng thái nào?
34. Ai sở hữu AS, RS, Gateway, SIEM, support và backup controls?
35. Vì sao bảo vệ dữ liệu chẩn đoán không phải việc của riêng API team?

**Ghi nhớ:** **Xóa token khỏi dữ liệu chẩn đoán** trước hết nghĩa là **không để raw token đi vào logs, traces, metrics, APM, dumps và support exports**. Với opaque access token, credential có thể xuất hiện ở Client, Gateway, RS, AS token endpoint và introspection. Hãy dùng **safe event allowlist, source-level redaction, kiểm soát telemetry pipeline và canary tests**. Nếu đã lộ, cần **ngừng nguồn rò, đánh giá và thu hồi credential còn hiệu lực, kiểm kê mọi bản sao, purge theo khả năng và xác minh bằng chứng**. **Che trên UI không phải xóa raw storage; xóa log không làm token mất quyền; và token hết hạn không tự làm mọi dữ liệu chẩn đoán trở nên an toàn.**

## Tài liệu tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): token endpoint, access token, refresh token và metadata.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): rủi ro lộ Bearer access token, bảo vệ trên TLS và token transmission.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): introspection request/response, caller authentication và token metadata.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): thu hồi credential trước expiration.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): bảo mật OAuth, refresh token và sender constraints.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): DPoP proof, key binding và replay handling.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): ràng buộc chứng thư.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): không log credential/PII, bảo vệ nhật ký.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): lifecycle, rotation và secret handling.
- [OWASP API Security Top 10 (2023)](https://owasp.org/API-Security/editions/2023/en/0x11-t10/): những rủi ro API và dữ liệu.
- [OpenTelemetry Documentation](https://opentelemetry.io/docs/): observability, instrumentation và collectors.
- [NIST SP 800-61 Rev. 3 — Incident Response Recommendations and Considerations for Cybersecurity Risk Management](https://csrc.nist.gov/pubs/sp/800/61/r3/final): incident handling và bảo vệ bằng chứng.
