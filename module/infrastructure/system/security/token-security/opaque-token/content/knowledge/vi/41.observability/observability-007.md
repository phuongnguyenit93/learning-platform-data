# Trace request validation: truy vết xác minh opaque access token an toàn

> **Chương:** Observability  
> **Bài học:** Trace request validation  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Bối cảnh học:** Hiểu cơ chế opaque access token trong OAuth 2.0, phân biệt với JWT và cách Resource Server xác minh token bằng introspection; quản lý scope, audience, thời hạn, thu hồi, caching và khả năng chịu lỗi.  
> **Mục tiêu:** Thiết kế và kiểm thử distributed tracing cho hành trình xác minh request chứa **opaque access token** qua Gateway, Spring Security Resource Server (RS), cache, Authorization Server (AS), scope/tenant/object policy và business handler. Biết phân loại **invalid token, insufficient scope, AS unavailable, stale cache**, tìm bottleneck và correlation giữa các dịch vụ, mà **không làm lộ bearer token, refresh token, Client secrets hoặc dữ liệu người dùng nhạy cảm**. Nắm mô hình OpenTelemetry (OTel), W3C Trace Context, Micrometer Observation, safe spans/events/attributes, sampling, cardinality, redaction, alerting, test coverage và runbook.

## 1. Vì sao phải trace request validation riêng?

Một Resource API có thể trả **401 Unauthorized**, **403 Forbidden** hoặc **503 Service Unavailable**. Chỉ nhìn HTTP status chưa trả lời được **nó bị từ chối ở bước nào**:

- Gateway không truyền Authorization header?
- Spring Security không trích được Bearer credential?
- AS introspection trả active=false?
- AS đang chậm, rate-limited hoặc bị lỗi TLS?
- Cache introspection có hit nhưng metadata đã quá hạn?
- Token active nhưng sai audience hoặc loại token?
- Token có scope orders:read nhưng endpoint yêu cầu orders:cancel?
- Domain policy từ chối do tenant hoặc ownership?
- Caller gửi DPoP proof sai dù access token còn hiệu lực?
- Request có tới controller không, và có side effect bất hợp pháp không?

**Trace request validation** là truy vết theo thời gian của các giai đoạn trên để phân biệt **authentication failure, authorization failure, dependency failure và application error**, đồng thời cung cấp bằng chứng điều tra mà không phải thu thập raw token.

### 1.1. Tình huống mở đầu

Client gọi:

~~~http
GET /api/orders/123 HTTP/1.1
Host: orders.example.vn
Authorization: Bearer <OPAQUE_ACCESS_TOKEN>
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
~~~

RS có thể gọi AS:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: as.example.vn
Authorization: Basic <RS_INTROSPECTION_CALLER_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<OPAQUE_ACCESS_TOKEN>&token_type_hint=access_token
~~~

AS trả:

~~~json
{
  "active": true,
  "scope": "orders:read",
  "client_id": "orders-web",
  "sub": "user-42",
  "aud": ["orders-api"],
  "exp": 1893489300
}
~~~

Có thể HTTP request thành công nếu audience và expiry phù hợp thời điểm test, scope được cấp và user có quyền xem Order 123. Nhưng một request khác có thể thất bại ngay tại AS, scope check hoặc database policy. Tracing phải cho thấy **nhánh nào** và **mức latency của từng nhánh**.

### 1.2. Hai yêu cầu đối nghịch phải cân bằng

- **Khả năng quan sát:** thấy request đi qua những bước nào, mất bao lâu, lỗi bắt đầu từ đâu và policy nào từ chối.
- **Bảo mật dữ liệu:** không thu bearer tokens, introspection Client secrets, credential headers, raw response body, proof keys, tenant IDs bí mật hoặc PII ngoài policy.

**Trace đầy đủ không có nghĩa thu đầy đủ request/response**. Càng gần đường authentication, thông tin ghi nhận càng cần tối giản.

## 2. Vẽ ranh giới hệ thống và các trust boundaries

~~~mermaid
flowchart LR
    C["OAuth Client"] --> G["Ingress / API Gateway"]
    G --> R["Spring Security Resource Server"]
    R --> F["Bearer credential extraction"]
    F --> Q["Token validation and verified-cache lookup"]
    Q -->|"miss"| A["Authorization Server /introspect"]
    A --> Q
    Q --> V["Audience / exp / token-class checks"]
    V --> Z["Scope / method authorization"]
    Z --> D["Tenant, owner and business policy"]
    D --> B["Order domain operation"]
    R -.-> T["Telemetry pipeline"]
    G -.-> T
    A -.-> T
    D -.-> T
    T --> O["Collector / Backend"]
~~~

### 2.1. Các trust boundaries

| Boundary | Ai có thể kiểm soát dữ liệu | Rủi ro khi trace |
|---|---|---|
| Client → Gateway | Client điều khiển HTTP header, URI, traceparent | Spoofing/correlation, token trong URL |
| Gateway → RS | Proxy có thể rewrite headers/paths | Nguy cơ log Authorization và identity headers |
| RS → Cache | Cache key/token state nhạy cảm | Leak key, scope, tenant, stale decisions |
| RS → AS | RS mang token và introspection caller credential | Leak form body/Basic auth, cross-organization traces |
| RS → Domain service | RS chuyển verified identity/context | Rò subject/tenant và object access details |
| App → Telemetry collector | Auto-instrumentation có thể capture metadata | Tập trung dữ liệu nhạy cảm, retention/export |
| Collector → Vendor/backend | Bên thứ ba hoặc đội vận hành có quyền xem | Data residency, RBAC, leakage, legal hold |

### 2.2. Tại sao AS có thể có trace khác RS?

RS có thể gọi AS do hai nhóm quản trị khác nhau vận hành. Bảo toàn một trace liên thông qua boundary này không phải luôn an toàn hoặc được phép. Có thể:

- Propagate W3C traceparent qua AS theo hợp đồng và access controls;
- Hoặc tạo trace mới ở AS, dùng **correlation ID không chứa credential** để liên hệ có kiểm soát;
- Hoặc giữ trace nội bộ RS và thống kê AS dependency span không có trace phía AS.

Không đưa raw token, token hash hoặc tenant secret vào traceparent/tracestate để đạt tương quan.

### 2.3. AS introspection là request riêng

HTTP 401/403 trên RS → AS có thể nói **RS caller credential không hợp lệ/không có quyền introspect**, không phải end-user token thiếu scope. Trong trace cần ghi boundary và error class, không sao chép AS status thành client-facing error code một cách mù quáng.

## 3. Sơ đồ trình tự xác minh request và spans

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant G as Gateway
    participant R as Resource Server
    participant K as Verified token cache
    participant A as Authorization Server
    participant P as Authorization policy
    participant B as Business service

    C->>G: GET /orders/123 with Bearer token
    G->>R: Forward request and permitted trace context
    R->>R: Extract credential (no secret recorded)
    R->>K: Lookup by protected token identity
    alt Valid cache hit
        K-->>R: Verified metadata within hard TTL
    else Miss / expired
        R->>A: POST /introspect (secret request body)
        A-->>R: active + verified metadata
        R->>K: Cache bounded verified result
    end
    R->>R: Validate aud, exp, token type, binding
    R->>P: Evaluate required scopes
    P->>B: Check tenant and owner
    alt Approved
        B-->>R: Domain result
        R-->>G: 2xx
    else Not authorized
        P-->>R: Deny by policy
        R-->>G: 403 or concealment 404
    end
    G-->>C: HTTP response
~~~

### 3.1. Một trace có thể thiếu spans nào?

Với **cache hit**, không nên có remote introspection HTTP span; đó là dấu hiệu tốt về latency, không phải mất dữ liệu. Với missing Bearer credential, request thường dừng trước cache/AS. Với scope denial, business operation không được chạy. Span graph phải được giải thích theo **đường điều kiện thực thi**, không yêu cầu mọi request đều có cùng danh sách spans.

### 3.2. Sơ đồ không đồng nghĩa AS nhìn thấy token như trace attribute

AS nhận token trong HTTP form body để introspect nhưng telemetry RS/AS không được ghi token raw. Nội dung message trong sơ đồ chỉ mô tả protocol, không là quy định log.

## 4. Định nghĩa “validation” cho opaque token

Một token được coi là usable cho một Resource API khi đủ các kiểm tra mà AS–RS contract yêu cầu:

1. **Bearer credential present and syntactically acceptable:** token đã được trích đúng, không trùng phương thức trình credential.
2. **Introspection trust:** AS hoặc verified cache hợp lệ xác nhận state token.
3. **Active/lifetime:** active=true, exp/nbf và freshness policy thỏa điều kiện profile.
4. **Audience/resource:** token dành cho đúng Resource Server.
5. **Token type:** là access token chấp nhận được, không phải refresh token hoặc ID token lạm dụng.
6. **Sender binding:** DPoP/mTLS proof khớp nếu token thuộc sender-constrained profile.
7. **Scope/authority:** grants đủ cho HTTP/method operation.
8. **Application authorization:** tenant membership, object ownership, business policy cho phép.

### 4.1. active=true chưa phải allow

AS có thể trả active=true cùng orders:read; request POST /orders/123/cancel đòi orders:cancel vẫn phải deny. Trace nên ghi:

~~~text
validation.outcome = "valid" (token accepted for RS)
authorization.outcome = "deny"
authorization.reason = "missing_required_scope"
http.response.status_code = 403
~~~

Trong ví dụ này, các tên validation.* và authorization.* là **application-defined attributes**, không được mô tả là semantic conventions chuẩn của OTel.

### 4.2. active=false khác AS outage

~~~text
AS returned HTTP 200, body {"active": false}
    => authoritative inactive result;
       protected API generally 401 invalid_token.

AS timed out / TLS connection failed
    => validation unavailable;
       fail closed, handle as dependency failure;
       do not record invalid_token without evidence.
~~~

### 4.3. Domain denial khác missing scope

Scope đã đủ nhưng wrong tenant/owner có thể trả 403 hoặc 404 concealment. Trace internal có thể ghi enum reason phù hợp chính sách; external response không tiết lộ tenant/object identity bị bảo vệ.

## 5. Telemetry có ba trụ cột, nhưng không giống nhau

| Dạng | Dùng để trả lời | Ví dụ safe |
|---|---|---|
| **Traces** | Request nào chậm, lỗi phát sinh tại bước nào, dependency nào | Span introspection 240ms, outcome=as_timeout |
| **Metrics** | Tỷ lệ lỗi, p95/p99 latency, xu hướng theo service/route | auth.validation.duration, auth.denial.total |
| **Structured logs** | Sự kiện chi tiết, điều kiện policy đã áp, request ID | reason=audience_mismatch, policy_version=v4 |
| **Security audit** | Ai/quyền gì/việc gì theo yêu cầu kiểm toán | Controlled subject reference, decision, rule version |

**Audit** là dòng dữ liệu có yêu cầu chống sửa đổi, retention và access-control riêng; không mặc định một trace sampled thay thế được audit.

### 5.1. Vì sao không chỉ có log?

Log có thể ghi nhiều sự kiện nhưng thiếu mối liên kết cha-con, thời gian nằm ở network hay DB và route bị chậm vì AS. Trace cho thấy critical path.

### 5.2. Vì sao không chỉ có traces?

Tracing thường được **sampling**; số lần 401/403 trên toàn traffic có thể bị ước lượng sai nếu dùng trace count sampled làm KPI trực tiếp. Metrics đủ coverage và audit riêng là cần thiết.

### 5.3. Tương quan mà không để lộ secrets

Dùng trace_id/span_id và **request ID ngẫu nhiên**. Trace ID không phải access token hay token fingerprint, không được dùng để xác thực user.

## 6. Các khái niệm OpenTelemetry cốt lõi

### 6.1. Trace

Một trace biểu diễn tổng thể công việc liên quan một giao dịch qua nhiều components, theo W3C trace context khi boundary cho phép.

### 6.2. Span

Span là một công việc có tên, start/end time, parent context, attributes, events và status. Ví dụ:

~~~text
SERVER GET /api/orders/{id}                 420 ms
  INTERNAL oauth2.opaque.validation          310 ms
    INTERNAL oauth2.introspection.cache         2 ms
    CLIENT POST /oauth2/introspect           283 ms
    INTERNAL oauth2.token.profile_check       1 ms
  INTERNAL authorization.scope_check           1 ms
  INTERNAL authorization.object_check         14 ms
  CLIENT SELECT orders                        25 ms
~~~

Tên các INTERNAL spans này là tên minh họa do ứng dụng đặt; HTTP CLIENT/SERVER spans có thể do auto-instrumentation tạo.

### 6.3. Span attributes

Metadata có cấu trúc dùng để lọc và nhóm trace: outcome enum, component, route template, status source, cache outcome, policy version. Không phải nơi chứa raw headers/bodies.

### 6.4. Span events

Các mốc quan trọng trong span, ví dụ:

~~~text
cache_miss
introspection_started
introspection_completed
authorization_denied
~~~

Không tạo events chứa token string hoặc entire introspection result. Tránh tạo quá nhiều events trên mọi request.

### 6.5. Span status

OTel SpanStatus là tình trạng của **operation được quan sát**, không phải bản sao HTTP status hay authorization result. Một 403 do policy dự kiến vẫn là request bị từ chối; việc set span ERROR hay không nên theo semantic conventions, framework instrumentation và vận hành, không tự gắn ERROR cho mọi 4xx.

### 6.6. Span links

Links cho phép liên hệ công việc không theo quan hệ parent-child, ví dụ một batch audit/export được kích hoạt bởi nhiều requests. Không sử dụng để chứa bí mật hoặc gán liên hệ sai giữa tenants.

### 6.7. Baggage

W3C baggage là dữ liệu **có thể lan truyền sang các dịch vụ** qua header. Không bao giờ chứa access token, raw claims, email, user ID nhạy cảm, tenant membership, refresh token hoặc secret. Traces và baggage có propagation/risk khác nhau.

### 6.8. Tracestate

tracestate có thể mang metadata đặc thù của tracing vendors. Không đưa credentials hay internal authorization decisions vào đó, và không tin tùy ý tracestate từ Client.

## 7. W3C Trace Context: traceparent và tracestate

Ví dụ request:

~~~http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
~~~

W3C traceparent mang version, trace-id, parent-id và flags. Nó **không phải** bearer credential, không xác minh quyền truy cập.

### 7.1. Trace context đến từ Client là untrusted

Một Client có thể tạo traceparent bất kỳ. Gateway/RS phải parse/validate theo W3C, áp policy chấp nhận/tạo trace mới tại trust boundary và giới hạn tracestate/baggage. **Không** dùng trace-id được Client chọn làm user identity hoặc quyền.

### 7.2. Propagation qua RS → AS

Nếu được phép:

~~~text
Incoming CLIENT traceparent
  -> RS SERVER span
     -> RS outbound AS CLIENT span
         -> AS SERVER span (if AS accepts and propagates)
~~~

Đảm bảo AS cũng redacts HTTP bodies/Authorization và chỉ nhận minimal trace context. Không tự động truyền user baggage sang AS đối tác.

### 7.3. Khi không propagate

Một số AS không cho RS hoặc Client liên kết traces. Khi đó RS vẫn có CLIENT span đo thời gian outbound call. AS dùng trace riêng; correlation cần quy trình support có kiểm soát, không yêu cầu raw token trong ticket.

### 7.4. trace_id không phải security context

Trace ID hữu ích để tìm events nhưng không là access grant và có thể được biết hoặc đoán trong các bối cảnh khác nhau. Tránh dùng trace ID làm CSRF token, session key hoặc bearer authentication.

## 8. Thiết kế spans theo stage của request validation

Một bản thiết kế hợp lý:

| Stage | Span name gợi ý | Kind | Ghi gì |
|---|---|---|---|
| HTTP inbound | GET /api/orders/{id} | SERVER | method, route template, response status |
| Bearer extraction | oauth2.bearer.extract | INTERNAL hoặc event | present/absent, malformed enum |
| Verified cache lookup | oauth2.introspection.cache | INTERNAL | hit/miss/expired enum, duration |
| AS HTTP call | POST /oauth2/introspect | CLIENT | endpoint identity an toàn, HTTP status, duration |
| Profile validation | oauth2.token.profile_check | INTERNAL | active/audience/exp outcome enums |
| Sender proof | oauth2.sender_proof.check | INTERNAL | applicable/valid/invalid enum |
| Scope authorization | authorization.scope_check | INTERNAL | allow/deny, policy ID/version |
| Tenant/object policy | authorization.object_check | INTERNAL | allow/deny, rule reason class |
| Business operation | orders.read | INTERNAL | operation and duration, no order ID |
| Error response mapping | http.error_mapping | event | category and final status |

### 8.1. Tránh trùng spans với auto-instrumentation

Spring Boot/Micrometer và OTel Java agent có thể tự tạo SERVER/CLIENT spans. Nếu ta lại tự tạo manual HTTP CLIENT span bọc cùng WebClient call, backend sẽ thấy **double-counting**. Chỉ tạo manual stage spans cho những bước framework không quan sát đầy đủ (cache decision, profile and authorization), giữ đúng parent context.

### 8.2. Stage quá nhỏ có đáng trace?

Nếu mỗi authority string comparison chỉ mất microseconds, tạo span cho từng scope có thể tăng overhead rất lớn. Có thể gắn một event/attribute vào scope_check tổng thể. Đo overhead và sampling trước khi mở rộng.

### 8.3. Không để trace thay security checks

Instrumented code vẫn phải fail closed, không được swallow exception hoặc thay đổi principal. Trace là quan sát **quyết định**, không là nguồn authority.

## 9. Thuộc tính đề xuất: controlled vocabulary và trust

Các attrs **tùy ứng dụng** có thể dùng cho trace request validation:

~~~yaml
# Minh họa attribute schema nội bộ; không phải OpenTelemetry Semantic Conventions.
oauth2.validation.stage: "introspection"
oauth2.validation.outcome: "valid"
oauth2.authn.error_class: "none"
oauth2.introspection.cache_result: "miss"
oauth2.introspection.dependency_outcome: "success"
oauth2.policy.version: "orders-2026-12-v3"
oauth2.authorization.outcome: "allow"
oauth2.authorization.reason: "none"
oauth2.sender_constraint.kind: "bearer"
deployment.environment.name: "staging"
service.name: "orders-api"
~~~

### 9.1. Controlled enums

| Attribute | Safe values ví dụ |
|---|---|
| oauth2.validation.outcome | valid, invalid, unavailable, not_attempted |
| oauth2.authn.error_class | none, missing, malformed, inactive, expired, wrong_audience, wrong_type, proof_invalid |
| oauth2.introspection.cache_result | hit, miss, expired, bypass, unavailable |
| oauth2.introspection.dependency_outcome | success, timeout, connect_error, tls_error, throttled, http_5xx, caller_unauthorized |
| oauth2.authorization.outcome | allow, deny, not_evaluated |
| oauth2.authorization.reason | none, missing_scope, tenant_denied, owner_denied, business_rule, unspecified |
| oauth2.sender_constraint.kind | bearer, dpop, mtls, unknown |

### 9.2. HTTP attributes dùng OTel semantic conventions theo version

Tên phổ biến trong các phiên bản hiện đại gồm http.request.method, http.route, http.response.status_code, server.address và url.scheme. Cấu trúc/chuyển đổi conventions có thể thay đổi theo OTel SDK/instrumentation version; **không tự đặt toàn bộ HTTP attrs nếu auto-instrumentation đã làm**.

### 9.3. Tuyệt đối không gắn raw token

~~~text
DO NOT EMIT:
  oauth2.token = <raw token>
  http.request.header.authorization = "Bearer ..."
  url.full = "https://...?access_token=..."
  http.request.body = "token=..."
  oauth2.introspection.client_secret = "..."
  auth.user.email = "..."
  auth.tenant.name = "..."
~~~

### 9.4. Không ghi full endpoint URL có query sensitive

Introspection URI thường không có token trong query, nhưng một misconfigured Client có thể dùng URI chứa credentials. Ghi template/path an toàn hoặc **target AS ID** từ allowlist thay vì full URL không được kiểm soát.

### 9.5. Những thuộc tính được phép còn tùy chính sách

Ngay cả subject/tenant pseudonyms hoặc policy IDs cũng có thể nhạy cảm tùy ngành/ngữ cảnh. Áp data classification, RBAC và retention với **mọi telemetry sinks**, không mặc định “đã hash thì an toàn”.
## 10. Trace của request thành công: đọc critical path

Một giao dịch được phép có thể tạo trace:

~~~text
trace_id: 4bf92f3577b34da6a3ce929d0e0e4736
SERVER GET /api/orders/{id}                 198 ms
  INTERNAL oauth2.bearer.extract              1 ms
  INTERNAL oauth2.opaque.validation         145 ms
    INTERNAL verified_cache.lookup            1 ms  [miss]
    CLIENT POST /oauth2/introspect          133 ms  [HTTP 200]
    INTERNAL token.profile_check              2 ms  [valid]
  INTERNAL authorization.scope_check          1 ms  [allow]
  INTERNAL authorization.object_check         4 ms  [allow]
  CLIENT SELECT orders                       33 ms
Final HTTP status = 200
~~~

Thời gian minh họa, không phải số đo thực tế.

### 10.1. Giá trị của trace

AS introspection chiếm phần lớn total duration. Khi API p95 tăng, kiểm AS latency/cache-hit ratio trước khi tối ưu authority check chỉ khoảng 1ms.

### 10.2. Với cache hit

~~~text
SERVER GET /api/orders/{id}                  42 ms
  INTERNAL oauth2.opaque.validation           3 ms
    INTERNAL verified_cache.lookup            1 ms [hit]
  INTERNAL authorization.scope_check          1 ms [allow]
  INTERNAL authorization.object_check         4 ms [allow]
  CLIENT SELECT orders                       26 ms
~~~

Không có AS CLIENT span trên cache hit là **expected**, không đồng nghĩa telemetry bị lỗi.

### 10.3. Không dùng span count làm correctness oracle

Cùng một token, request đầu cache miss có AS span; request sau cache hit không AS span. Security vẫn đúng nếu verified cache entry còn hạn và profile/authorization checks được áp.

### 10.4. Durations có thể overlap

Với reactive/parallel work, không cộng tất cả span durations để suy total latency; parent/root duration và critical path khác tổng thời gian của từng child span.

## 11. Missing credential và malformed Bearer

Request protected không có Bearer:

~~~http
GET /api/orders/123 HTTP/1.1
Host: orders.example.vn
~~~

Response điển hình:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
~~~

Trace:

~~~text
SERVER GET /api/orders/{id}
  EVENT authn_rejected: reason=missing_credential
  Final status=401
No AS dependency call.
No domain service call.
~~~

### 11.1. Không gọi AS khi không có token

Không có bearer token thì request bị challenge ngay tại authentication entry point. Nếu AS introspection rate tăng cùng số lượng request không token, có thể có filter/adapter gọi AS thừa.

### 11.2. Malformed Authorization

~~~http
Authorization: Bearer
~~~

Chỉ ghi reason enum như malformed_credential. Không copy cả header, length, prefix/suffix hoặc string đã URL-decode. Với RFC 6750, các kiểu malformed Bearer usage có thể đi nhánh invalid_request/400 tùy tình huống; test đúng framework/contract.

### 11.3. Một token gửi nhiều phương thức

Nếu Client gửi token qua header và query/body đồng thời, Bearer scheme có các quy tắc để từ chối invalid_request. Không bật access log full query để tìm nguyên nhân. Ghi event enum multiple_credential_transports.

### 11.4. Tránh thu HTTP body tự động

Một agent tự capture inbound/outbound bodies có thể làm lộ token ngay cả khi app code không log. Cần tắt body/header capture ở SDK, middleware, proxy và collector paths theo dữ liệu nhạy cảm.

## 12. active=false, expired và wrong audience: traces cần phân loại

AS trả:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
~~~

RS có thể trả:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
~~~

Trace:

~~~text
SERVER GET /api/orders/{id}                     110 ms
  INTERNAL opaque.validation                   105 ms
    CACHE lookup                                 1 ms [miss]
    CLIENT POST /oauth2/introspect             100 ms [HTTP 200]
    EVENT credential_invalid                  [inactive]
  Final HTTP 401
No authenticated principal.
No object lookup.
~~~

### 12.1. AS HTTP 200 không phải token valid

HTTP 200 xác nhận AS endpoint xử lý request. Trường active mới thể hiện token state. Giữ tách biệt dependency_outcome=success và validation.outcome=invalid.

### 12.2. Expiration

Khi active=true nhưng exp không phù hợp contract, RS cần xử lý theo profile không cho phép token expired. Trace reason=expired nhưng không cần log exp timestamp chính xác; dùng histogram/buckets nếu cần phân tích.

### 12.3. Wrong audience

~~~json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["payments-api"],
  "exp": 4102444800
}
~~~

orders-api cần reject credential này nếu aud không cho resource hiện tại. Trace reason=wrong_audience và expected_resource=orders-api từ allowlist; không copy raw audience array vào tags.

### 12.4. Wrong token class

token_type_hint=access_token chỉ là gợi ý cho AS. Nếu ID token/refresh token lọt tới RS, strict token profile phải reject. Trace reason=wrong_token_type là đủ.

### 12.5. Telemetry error status không trùng HTTP errors

Một HTTP 401 do credential invalid là một kết quả mong đợi về chính sách, không nhất thiết biến dependency CLIENT span thành ERROR khi AS HTTP call thực sự thành công. Ghi classification rõ, theo OTel semantic conventions/version khi set span status.

## 13. 403 insufficient_scope và domain authorization denial

Token active=true, đúng aud, có scope orders:read nhưng yêu cầu POST cancel cần orders:cancel.

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope"
Cache-Control: no-store
~~~

Trace:

~~~text
SERVER POST /api/orders/{id}/cancel
  opaque.validation            outcome=valid
  authorization.scope_check   outcome=deny
    EVENT access_denied        reason=missing_scope
  Final status=403
No cancellation side effect.
~~~

### 13.1. Scope đủ, owner sai

~~~text
opaque.validation             valid
authorization.scope_check    allow
authorization.object_check   deny [owner_denied]
Final status                 403 or 404 concealment
~~~

Không gắn insufficient_scope khi token đã có scope. Nếu Spring Security generic AccessDeniedHandler không phân biệt lý do scope/domain, ứng dụng cần typed denial/handler để giữ semantics đúng.

### 13.2. Ghi rule ID thay vì scope tự do

Một scope tên cố định, không nhạy cảm có thể xuất hiện trong telemetry sau review, nhưng an toàn hơn là policy_rule_id=orders.cancel với tập giá trị cố định. Không đưa raw scope strings động theo tenant/client vào labels/baggage.

### 13.3. Tránh resource IDs và PII

Dùng http.route=/api/orders/{id}, không full URL /api/orders/123 nếu order ID là thông tin người dùng. Audit object-specific nên nằm trong security-controlled log riêng.

### 13.4. 403 có thể từ Gateway, WAF hoặc CSRF

Ghi deny_source enum khi biết thực tế; không suy từ status duy nhất. Trace chỉ có Gateway span nhưng không RS span có thể cho thấy request bị chặn upstream.

## 14. Trace lỗi AS timeout, TLS và caller credentials

Khi AS chưa trả lời:

~~~text
Client -> RS: Bearer T
RS -> AS /introspect: timeout
RS verified cache: no acceptable entry
~~~

Không có bằng chứng token inactive, cũng không có bằng chứng token hợp lệ.

### 14.1. Phân loại tại đúng boundary

| AS observation | Validation meaning | Safe outcome enum |
|---|---|---|
| HTTP 200, active=true | Tiếp tục profile checks | success |
| HTTP 200, active=false | Credential inactive | inactive |
| HTTP 401/403 | RS caller auth/permission issue có thể xảy ra | caller_unauthorized |
| HTTP 429 | AS throttling | throttled |
| HTTP 500/503 | Dependency failure | http_5xx |
| Connection/read timeout | Không có authoritative response | timeout |
| TLS trust/handshake failure | Không tin cậy connection | tls_error |
| Malformed JSON/missing active | Vi phạm AS–RS response contract | invalid_response |
| Circuit breaker open | Không gửi AS request | circuit_open |
| Bulkhead limit reached | Chưa có capacity | capacity_rejected |

### 14.2. 503 là application-specific HTTP mapping

Một API có thể trả 503 khi không xác minh được token, nhưng Spring không mặc định bảo đảm mọi exception của introspector thành 503. Test error boundary. **Không tạo principal mới**, không chạy domain side effect, không biến lỗi thành 403 insufficient_scope.

### 14.3. Không fallback principal từ subject hoặc Client

Sai:

~~~java
return delegate.introspect(token)
    .onErrorResume(error ->
        Mono.just(lastKnownPrincipalForSubject()));
~~~

Với một token chưa verified, lookup theo sub/client_id có thể mượn quyền từ token khác: authentication bypass.

### 14.4. Không ghi exception message tùy tiện

Một HTTP client exception có thể bao gồm URI/header/response body, đôi khi chứa secrets do lỗi cấu hình. Khi cần trace event, dùng enum safeCategory(error); hạn chế recordException/error.getMessage nếu không có sanitizer được kiểm chứng.

### 14.5. Phân biệt dependency success và token validity

AS HTTP 200 active=false có dependency_outcome=success, validation_outcome=invalid. AS timeout có dependency_outcome=timeout, validation_outcome=unavailable. Hai failure classes khác nhau cho alerts/incident response.

## 15. Introspection cache: hit/miss/stale risk

Caching tích cực (positive) giúp giảm AS latency nhưng có nguy cơ giữ scopes cũ sau revoke/grant change.

### 15.1. Cache outcomes

~~~text
hit         verified positive entry within hard TTL
miss        no entry
expired     entry exists but security TTL elapsed
bypass      policy disables caching
unavailable cache backend failed
~~~

Nếu negative-cache token invalid, chỉ dựa trên **authoritative active=false** trong khoảng ngắn có kiểm soát. Timeout không phải inactive và không được cache negative cùng một category.

### 15.2. Token fingerprint không phải trace attribute an toàn mặc định

Một cache key có thể dùng:

~~~text
fingerprint = HMAC-SHA256(cacheSecret, rawAccessToken)

cacheKey = encodeUnambiguously(
    trustedAS,
    introspectionCaller,
    expectedAudience,
    mappingPolicyVersion,
    fingerprint
)
~~~

HMAC secret phải được bảo vệ. **Không** log raw token, fingerprint, cache key hay secret trong trace/metric labels; chúng vẫn có nguy cơ liên kết các requests và tạo high cardinality.

### 15.3. Hard TTL và revoke lag

~~~text
t0 AS active=true with orders:cancel
t3 AS revokes token
t4 RS cache hit, may use cached authority
t8 cache hard TTL expires
t9 RS must revalidate
~~~

Việc dùng stale cached authority trong một **bounded positive TTL** có thể là tradeoff theo risk budget. Nhưng cache không được trượt deadline vô hạn theo mỗi hit.

### 15.4. Trace không cần raw exp

Một event cache_result=expired và metric cache_age_seconds buckets thường đủ cho chẩn đoán. Dùng token exp trực tiếp trong trace chỉ khi được phê duyệt, nhưng vẫn cần cân nhắc fingerprinting/privacy.

### 15.5. Cache hit không có remote CLIENT span

Đây là đặc điểm bình thường. Có thể tạo một span cache.lookup với outcome=hit hoặc record event, không bắt buộc tất cả requests đều có POST /introspect.

### 15.6. Cache không thay authorization

Cached verified scope vẫn phải đi qua tenant/owner/business policy hiện tại. Trace nên có authorization stage sau cache hit, không diễn dịch cache hit thành allow.

## 16. Latency breakdown và SLO investigation

| Signal | Nơi đo | Giúp trả lời |
|---|---|---|
| HTTP request duration | RS SERVER | API p95/p99 ra sao? |
| Bearer extraction duration | Authn filter | Parsing có bất thường? |
| Verified cache lookup duration | Cache decorator | Cache có chậm? |
| AS HTTP duration | CLIENT span | AS network/dependency có chậm? |
| Token profile check duration | Validation | aud/exp/type checks tốn bao nhiêu? |
| Scope/tenant authorization duration | Policy | Policy DB/delegation bị nghẽn? |
| AS dependency errors | AS client adapter | Timeout/TLS/429/5xx rates? |
| Validation outcomes | RS token stage | Invalid vs unavailable? |
| Cache hit ratio | Cache metrics | AS load tiết kiệm bao nhiêu? |

### 16.1. Minh họa hai nhóm latency

~~~text
Cache-hit traffic:
  API p95 = 52 ms
  AS calls = none on hits

Cache-miss traffic:
  API p95 = 224 ms
  AS HTTP p95 = 178 ms
~~~

Số đo giả định để giải thích, không phải SLO mặc định.

### 16.2. Cần phân biệt total latency và sum spans

Spans có thể overlap, đặc biệt trong reactive pipelines. Không cộng sum để giải thích total duration nếu không có critical-path analysis.

### 16.3. Deadline và timeout budgets

AS call có connect/response timeout và có thể có bounded retries. RS phải có tổng request deadline; không cấu hình các tầng chờ lâu hơn Client deadline. Khi outage, trace nên thấy timeout budget sớm, không sinh retry storm.

### 16.4. Metrics không lấy từ sampled trace counts một cách mù quáng

Trace sampling thường bỏ nhiều requests. KPI tỉ lệ 401/403, invalid/unavailable và p95 cần metrics/histograms có độ phủ đo phù hợp, không chỉ đếm traces trong UI.

## 17. ReactiveOpaqueTokenIntrospector decorator với Micrometer Observation

Spring Boot + Micrometer có thể đưa Observations thành traces khi tracing bridge/exporter được cấu hình. Một custom decorator đo validation stage mà **không ghi token**.

### 17.1. Mã Java minh họa

~~~java
package example.security.observability;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.ReactiveOpaqueTokenIntrospector;
import reactor.core.publisher.Mono;

public final class ObservedReactiveIntrospector
        implements ReactiveOpaqueTokenIntrospector {

    private final ReactiveOpaqueTokenIntrospector delegate;
    private final ObservationRegistry registry;

    public ObservedReactiveIntrospector(
            ReactiveOpaqueTokenIntrospector delegate,
            ObservationRegistry registry) {
        this.delegate = delegate;
        this.registry = registry;
    }

    @Override
    public Mono<OAuth2AuthenticatedPrincipal> introspect(String token) {
        return Mono.defer(() -> {
            Observation observation = Observation.createNotStarted(
                "oauth2.opaque.validation", registry);
            observation.lowCardinalityKeyValue(
                "oauth2.component", "introspector");
            observation.start();

            return Mono.defer(() -> delegate.introspect(token))
                .doOnSuccess(principal -> {
                    observation.lowCardinalityKeyValue(
                        "oauth2.validation.outcome",
                        principal != null ? "valid" : "empty");
                })
                .doOnError(error -> {
                    observation.lowCardinalityKeyValue(
                        "oauth2.validation.outcome", "failed");
                    observation.lowCardinalityKeyValue(
                        "oauth2.error.class", safeCategory(error));
                })
                .doOnCancel(() -> observation.lowCardinalityKeyValue(
                    "oauth2.validation.outcome", "cancelled"))
                .doFinally(signal -> observation.stop());
        });
    }

    private static String safeCategory(Throwable error) {
        // Explicit allowlist: do not emit error.getMessage()
        // or the raw token.
        if (error instanceof org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException) {
            return "invalid_token";
        }
        return "validation_failure";
    }
}
~~~

### 17.2. Giá trị và giới hạn

- Mono.defer ngoài tạo một Observation trên mỗi subscription; Mono.defer trong chuyển cả lỗi đồng bộ từ delegate.introspect(token) thành reactive onError để doFinally vẫn có thể stop observation.
- doFinally dừng observation trên success, error hoặc cancel.
- Dữ liệu chỉ chứa enums/constant attrs, không token.
- Không catch lỗi rồi trả default principal.
- Mono.empty được ghi outcome=empty nhưng **không được mặc định thành authenticated principal**; strict higher-level contract nên xử lý.
- **Parent span trong Reactor Context không tự đúng trong mọi environment.** Muốn parent-child chuẩn cần kiểm context propagation bridge/observation integration theo Spring Boot/Micrometer version và test trace tree thực.

### 17.3. Không nên recordException vô điều kiện

Không gắn error.getMessage hoặc full stacktrace vào span trên các paths nhạy cảm nếu ứng dụng/library có thể ném exception chứa token/URI. Typed categories là phòng tuyến mặc định an toàn hơn.

### 17.4. Không tạo trùng HTTP spans

Spring WebClient hoặc OTel Java agent có thể tự tạo CLIENT POST /introspect span. Decorator chỉ nên quan sát custom stage. Tránh một request AS có hai identical CLIENT spans do auto + manual instrumentation.

### 17.5. Bản Servlet dùng interface khác

Servlet Resource Server dùng OpaqueTokenIntrospector đồng bộ, không phải ReactiveOpaqueTokenIntrospector. Có thể đo trong try/finally và Observation scope tương ứng; không copy Mono.defer code vào Servlet.

### 17.6. Scope của observed operation

Nếu decorator nằm **sau cache** (cache ngoài), mỗi cache hit có thể bỏ qua decorator và không tạo validation span. Nếu muốn quan sát cả cache hit/miss, vị trí decorator so với cache rất quan trọng; test cả hai nhánh theo thứ tự composition thực tế.

## 18. AS HTTP instrumentation: không capture credentials

Outbound introspection:

~~~http
POST /oauth2/introspect HTTP/1.1
Authorization: Basic <RS_CALLER_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<OPAQUE_ACCESS_TOKEN>&token_type_hint=access_token
~~~

### 18.1. Safe attributes

~~~text
span.kind = CLIENT
http.request.method = POST
server.address = as.example.vn (trusted allowlist)
url.path = /oauth2/introspect (if allowed by policy)
http.response.status_code = 200
oauth2.introspection.dependency_outcome = success
duration = 124ms
~~~

OTel HTTP attrs phụ thuộc semantic conventions/version; oauth2.* là custom fields.

### 18.2. Unsafe captures

~~~text
http.request.header.authorization = "Basic ..."
http.request.body = "token=opaque-token"
http.response.body = full AS introspection JSON
http.request.header.cookie = sensitive session
url.full = "https://as/?token=..."
exception.message = "request failed for Bearer ... "
~~~

### 18.3. AS trả 401/403

Ghi dependency_outcome=caller_unauthorized và HTTP status, không ghi Client secret hoặc trả nguyên AS response cho Client. Không suy end-user token thiếu scope.

### 18.4. AS HTTP 200 với active=false

Outbound HTTP span success, token validation stage invalid. Không được ghi AS availability incident vì active=false authoritative và endpoint vẫn chạy tốt.

### 18.5. Collector redaction không thay never-collect

Ưu tiên **không thu thập** sensitive headers/bodies ngay từ SDK/agent. Collector sanitizer chỉ là phòng tuyến bổ sung; raw data có thể đã vào memory buffers, queues, crash dumps hoặc exporter trước khi đến collector.

## 19. Propagation từ Gateway đến AS: xác định ai được tin

Một trace có thể bắt đầu từ Client, Gateway hoặc RS. W3C Trace Context hỗ trợ liên kết kỹ thuật; nó không tự cung cấp authentication.

### 19.1. Client-supplied traceparent

~~~http
GET /api/orders/123 HTTP/1.1
Authorization: Bearer <OPAQUE_TOKEN>
traceparent: 00-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa-bbbbbbbbbbbbbbbb-01
tracestate: vendor=opaque-value
~~~

Client có thể tạo trace IDs và tracestate tùy ý. Không tin traceparent như Client ID, tenant ID, user session, role hoặc bằng chứng token hợp lệ.

### 19.2. Gateway policy

Tùy mức trust:

- **Trusted internal callers:** Gateway có thể tiếp nhận valid traceparent rồi tạo child span.
- **Untrusted Internet callers:** Gateway có thể tạo root trace mới; vẫn giữ một external request ID an toàn phục vụ support nếu cần.
- **Cross-organization AS:** propagate context khi contract, privacy và sampling policy cho phép; nếu không, dùng isolated trace.

Không có quy tắc chung bắt buộc cứ nhận valid traceparent thì phải tiếp tục nó. Cần threat model và policy cho tracestate/baggage.

### 19.3. Không propagate user-derived baggage sang AS

Một baggage được Client gửi:

~~~http
baggage: tenant=beta,user_email=example%40invalid.test,access_token=SECRET
~~~

không phải metadata đáng tin và có thể bị chép sang AS/vendor. Chặn hoặc scrub từ edge; tốt nhất **không gửi baggage nhạy cảm** ra khỏi trust boundary, đặc biệt tokens, email, custom user claims, IP đặc thù và grant details.

### 19.4. Khi AS không hỗ trợ traceparent

RS vẫn có outbound CLIENT span theo thời gian request/response; không cần AS trả lại trace ID để biết latency. Chỉ thiếu AS-internal spans; có thể phối hợp với AS qua request-ID không mang credentials.

### 19.5. Không dùng trace ID làm cache key token

Trace context là metadata chẩn đoán và có thể thay đổi giữa requests cùng token. Cache verified introspection phải key theo token identity bảo vệ và trust context, không theo traceparent.

### 19.6. Trace propagation có thể ảnh hưởng sampling

Untrusted incoming sampled flag không có quyền buộc backend lưu mọi trace. Collector/SDK phải áp sampling/rate limits riêng theo security/privacy policy.

## 20. Sensitive-data inventory: dữ liệu nào tuyệt đối tránh?

Trước khi bật tracing, xác định mỗi loại thông tin có thể xuất hiện ở đâu:

| Dữ liệu | Điểm xuất hiện thường gặp | Chính sách mặc định |
|---|---|---|
| Raw opaque access token | Authorization header, introspection form | Never collect |
| Refresh token | Token endpoint, session/client store | Never collect |
| Authorization code / PKCE verifier | OAuth redirect/token exchange | Never collect |
| Introspection caller secret | Authorization Basic/private_key_jwt | Never collect |
| DPoP proof/JWK private material | DPoP header/key store | Do not capture raw proof/private key |
| mTLS private key/cert identifiers | TLS/handshake context | Never collect private key, limit cert metadata |
| Cookies/session IDs | Browser/session middleware | Never collect |
| Full introspection response | AS HTTP response | Do not collect wholesale |
| Subject/email/phone | AS attributes | Minimize; controlled audit only |
| Tenant memberships | Verified metadata/policy | Enum/allowlisted policy status, not raw list |
| OAuth scopes | AS/RS grants | Prefer policy ID/outcome; reviewed fixed scope IDs only |
| Audience/issuer | AS/RS profile | Prefer static configured resource/AS ID |
| Resource ID (order/user) | URL/path/database | Route template, not full path |
| Client IP | HTTP transport | Privacy classification, minimize/retention policy |
| Exception stacktrace/message | Failures | Sanitized category unless reviewed |
| Trace ID/span ID | Telemetry metadata | Allowed for correlation, not as credentials |

### 20.1. Một lỗi phổ biến: HTTP body capture

RS gửi POST /introspect với form body chứa raw token. Bật HTTP client body capture dù chỉ “để debug 401” có thể sao chép credential sang tracer, collector, queue, vendor, backups và support bundles.

### 20.2. Header names có thể được tự động normalize

Cấu hình redaction phải xử lý mọi dạng chữ hoa/thường: Authorization, authorization, AUTHORIZATION. Ngoài HTTP, token còn có thể ở WebSocket handshake, exception context, query/body hoặc URL fragment trong Client logs.

### 20.3. Span events không phải vùng an toàn mặc định

Một event có thể chứa error.description, db.statement, message.payload, request.headers. Những trường auto-added cũng phải đi qua data classification; không chỉ review attributes do developer đặt.

### 20.4. HMAC fingerprint không biến telemetry thành anonymous

Một fingerprint HMAC token có thể bảo vệ giá trị token trước brute force tốt hơn hash thông thường, nhưng vẫn có thể **link tất cả requests của một credential**. Chỉ dùng trong internal cache nếu cần, không mặc định xuất lên trace hay dashboard.

### 20.5. Đặc biệt lưu ý sampled error traces

Error traces thường được giữ lâu và được nhiều người chia sẻ hơn success traces. Không được nghĩ “chỉ capture full headers khi lỗi” là an toàn; đó là lúc credentials có nguy cơ vào tickets/incident threads.

## 21. Sampling: giữ đủ tín hiệu mà không lưu credentials

Sampling quyết định **trace nào được giữ**, không thay quyết định phải redact dữ liệu.

### 21.1. Head sampling

Quyết định sớm khi tạo trace, trước khi biết request có lỗi hay không. Ưu điểm: giảm CPU/telemetry volume ở source; nhược điểm: có thể bỏ sót rare AS timeout/validation bugs.

### 21.2. Parent-based sampling

Có thể kế thừa sampled flag từ trusted caller hoặc root sampler. Với untrusted Internet traffic, phải cân nhắc policy để caller không ép mọi request thành sampled=1 và gây tracing cost/DDoS.

### 21.3. Tail sampling

Collector quyết định giữ trace dựa vào kết quả: latency, error category, span attributes. Ví dụ ưu tiên **AS timeout**, **scope policy regression** và p99 latency. Nhưng tail sampling phải buffer spans tạm thời, tăng memory/retention và data exposure; redaction tại source vẫn thiết yếu.

### 21.4. Không coi HTTP 401/403 đều là errors cần giữ 100%

Một service có thể có lượng lớn requests invalid token hoặc bị WAF chặn từ scanners. Giữ tất cả traces sẽ làm chi phí lớn và tăng risk, trong khi metrics thống kê vẫn cung cấp signal. Áp bounded sampling theo reason/rate, không để attacker điều khiển trace cardinality.

### 21.5. Gợi ý policy minh họa

~~~yaml
trace_sampling_policy_concept:
  successful_low_latency: "low probability"
  unexpected_dependency_errors: "higher bounded probability"
  validation_unavailable: "higher bounded probability"
  scope_denials: "bounded sampling + unsampled counter"
  invalid_random_tokens: "aggressively bounded"
  security_audit: "separate controlled pipeline"
~~~

Đây là mô tả logic, **không phải** cấu hình SDK/Collector chạy được; thresholds phụ thuộc traffic, cost, privacy và SLO.

### 21.6. Sampling coverage phải đo được

Nếu chỉ 1% traces được giữ, dashboard đếm “2 invalid tokens” không cho biết thật có 2 hay 200. Dùng metrics cho số lượng/tỉ lệ; có thể dùng exemplar/trace link để mở một sample khi cần.

### 21.7. Sampling và compliance

Nếu quy định kiểm toán đòi lưu đủ security decisions, không dùng sampling traces làm audit. Ghi audit events độc lập qua hệ thống với RBAC, retention và tamper-evidence phù hợp.

## 22. Cardinality, cost và privacy trên mỗi attribute

Một attribute có hàng triệu values khác nhau sẽ làm search/metrics/backend tốn kém, tăng rò dữ liệu và có thể thành tín hiệu attacker-controlled.

### 22.1. Low-cardinality attributes tốt

~~~text
service.name = orders-api
http.route = /api/orders/{id}
oauth2.validation.outcome = valid|invalid|unavailable
oauth2.authorization.reason = missing_scope|tenant_denied|owner_denied
oauth2.introspection.cache_result = hit|miss|expired
oauth2.policy.version = v4
~~~

### 22.2. High-cardinality attributes nên tránh

~~~text
http.target = /api/orders/123456789
oauth2.access_token = opaque-random-abc123
oauth2.subject = user-42
oauth2.tenant = arbitrary-tenant-id
oauth2.token_hash = HMAC(... raw token ...)
http.request.header.user-agent = arbitrary entire string
http.request.header.x-request-id = untrusted long string
~~~

Với request ID, chỉ dùng trong limited trace correlation nếu policy cho phép, không làm **metric label** hoặc baggage tới mọi dịch vụ.

### 22.3. Cardinality đúng khác số lượng spans

Một trace với 12 spans có thể rẻ hơn một trace với 3 spans chứa megabyte HTTP bodies/stacktraces. Chặn value length, attribute count, event count và payload size ở SDK/collector.

### 22.4. Rate limiting untrusted requests

Attacker có thể gửi vô số malformed tokens để ép tạo invalid-token traces. Giới hạn instrumentation overhead và trace ingestion; authentication denial phải tiếp tục fail closed khi telemetry pipeline chậm.

### 22.5. Avoid per-tenant dashboards without controls

Nếu ops muốn breakdown theo tenants, dùng separate approved analytics/audit data với field-level controls hoặc aggregated groups; không tùy tiện gắn tenant IDs vào mọi span và metrics labels.

## 23. Collector pipeline, sanitization và access controls

Một mô hình phòng thủ nhiều lớp:

~~~mermaid
flowchart LR
    A["App instrumentation: safe allowlist"] --> B["OTel SDK buffers"]
    B --> C["Collector receiver"]
    C --> D["Attribute filter/transform"]
    D --> E["Sampling & batching"]
    E --> F["Export to approved backend"]
    F --> G["RBAC, retention, audit access"]
    H["Sensitive headers/bodies"] -.-> X["Never collect at source"]
~~~

### 23.1. Chặn tại nguồn

- Không capture Authorization/Cookie/Set-Cookie headers.
- Không capture introspection POST body hoặc AS response body.
- Không ghi raw token vào exception text.
- Không ghi URL query chứa token.
- Không dùng telemetry request decorators để inject bearer secrets vào span.
- Không expose token fingerprints qua span attrs.

### 23.2. Collector defense-in-depth

Collector có thể dùng filter/transform processors để xóa các keys nhạy cảm nếu lọt vào. Trước khi áp dụng cần kiểm cú pháp **OpenTelemetry Collector phiên bản thực tế** (OTTL syntax, processor IDs, pipeline order) và chạy synthetic canaries; không coi mọi tên attr đều giống nhau ở các SDK versions.

### 23.3. Pseudoconfig processor có điều kiện

~~~yaml
# PSEUDOCONFIG — review against deployed Collector version.
collector_sanitization_policy:
  remove_attributes:
    - "http.request.header.authorization"
    - "http.request.header.cookie"
    - "http.response.header.set_cookie"
    - "http.request.body"
    - "http.response.body"
    - "oauth2.token"
    - "oauth2.client_secret"
  deny_dynamic_prefixes:
    - "oauth2.raw_claim."
    - "auth.user."
  retain_only_approved_attributes_for_sensitive_spans: true
  avoid_export_on_sanitization_failure: true
~~~

Không đưa pseudoconfig này trực tiếp vào OTel Collector config production; phải chuyển sang processors thực mà project hỗ trợ, viết test chứng minh chúng chạy trong trace pipeline.

### 23.4. Collector không thể chữa mọi leak

Nếu SDK đã đưa token vào in-memory batch, local spool, crash dump hoặc debug endpoint trước Collector, xóa ở Collector không loại bỏ những bản sao đó. Audit cả diagnostics, support bundles, HAR, CI artifacts và vendor exports.

### 23.5. Quyền truy cập telemetry

Giới hạn ai có thể xem raw traces, query hoặc export; tách dev/staging/prod; dùng retention tối thiểu, data residency theo tổ chức, access audit và reauthorization thường xuyên.

### 23.6. Trường hợp phát hiện token đã xuất sang telemetry

Đây là **credential leakage incident**, không chỉ data quality issue. Cần ngừng nguồn capture, hạn chế truy cập, đánh giá phạm vi/token TTL, revoke/rotate thích hợp, purge theo lineage/retention limits, điều tra AS/RS cache lag và xác minh mọi sinks đã ngừng leak.

## 24. Spring Security và Micrometer: vị trí nào gắn instrumentation?

Ứng dụng có thể sử dụng Spring Boot Actuator + Micrometer Observation + OpenTelemetry bridge/SDK, hoặc OTel Java agent. Phải hiểu **auto-instrumented spans** và **manual security spans** để không double-count.

### 24.1. Các điểm có sẵn telemetry

- Inbound HTTP SERVER span.
- Outbound WebClient/RestClient CLIENT spans (nếu auto instrumented).
- Database CLIENT spans.
- Caching observations tùy adapter.
- Exception/status theo HTTP instrumentation.

### 24.2. Các điểm cần application-defined events

- Why Bearer token extraction failed.
- Cache verified result hit/miss/expired.
- AS authoritative active=false vs AS unavailable.
- Audience/expiration/token type rule failed.
- Scope authorization denied vs tenant/owner denial.
- Revocation freshness budget considered.
- Sender-bound proof failure.
- Policy version/rule used.

### 24.3. Không phụ thuộc controller-only tracing

Bearer authentication có thể fail **trước Controller**. Nếu instrumentation chỉ nằm ở @RestController, trace 401 invalid token sẽ không có stage details. Gắn an toàn ở filter/introspector/authorization handler hoặc Observation instrumentation đủ sớm.

### 24.4. Vị trí decorator so với cache thay đổi spans

~~~text
Option A:
  ObservationDecorator(
      CacheDecorator(
          RemoteIntrospector))
  => Every request has validation observation, cache hit included.

Option B:
  CacheDecorator(
      ObservationDecorator(
          RemoteIntrospector))
  => Cache hit bypasses ObservationDecorator.
~~~

Hai cách không hoàn toàn giống nhau. Chọn theo mục tiêu đo; test hit/miss spans và tránh tạo span trùng quanh remote HTTP auto instrumentation.

### 24.5. Reactive context propagation

Trong WebFlux, Reactor Context truyền security và tracing context, không được giả định ThreadLocal luôn đúng. Observation.start()/stop() không tự bảo đảm child span nằm dưới incoming SERVER span nếu SDK/bridge không được cấu hình context propagation đúng; kiểm context graph qua integration tests.

### 24.6. Blocking là lỗi vận hành

Một wrapper sử dụng synchronous HTTP introspection, Mono.block() hoặc Thread.sleep() trên event loop có thể làm throughput sụp. Instrument async latency mà không block; dùng StepVerifier/virtual time và load tests phù hợp.

## 25. Trace error mapping và response semantics

RS thường phải phân loại:

| Validation state | Authorization state | Final response thường gặp | Trace reason |
|---|---|---|---|
| No credential | Not evaluated | 401 challenge | missing |
| Inactive/expired/revoked | Not evaluated | 401 invalid_token | inactive/expired |
| Wrong audience/type | Not evaluated | 401 invalid_token contract | wrong_audience/type |
| Valid token | Missing required scope | 403 insufficient_scope | missing_scope |
| Valid token | Wrong tenant/owner | 403 hoặc 404 | tenant_denied/owner_denied |
| AS unavailable | Not evaluated | 5xx theo API contract | dependency_unavailable |
| All checks pass | Allowed | 2xx / domain outcome | allow |

### 25.1. Chọn status đúng nguồn thất bại

AS caller HTTP 401/403 là RS→AS integration failure. Không copy nguyên mã AS vào Client HTTP response và không gắn invalid_token hoặc insufficient_scope nếu AS chưa xác minh token.

### 25.2. Test response và trace đồng thời

Một regression test có thể khẳng định HTTP 403 + reason=missing_scope, no controller invocation. Nếu reason khác dù status đúng (ví dụ CSRF), test cần fail để cảnh báo policy chưa được thực thi.

### 25.3. Response body không phải nơi để debug AS nội bộ

External errors nên dùng message trung tính, optional Problem Details với type/status an toàn. Trace internal dùng enums/IDs; không tiết lộ AS hostname, private policy, token grants hoặc user/tenant IDs trong response.

### 25.4. Không auto retry khi nhận 403

Một OAuth Client refresh token vô hạn sau 403 thiếu scope sẽ gây load mà không giải quyết grant. Trace correlation có thể phát hiện client_retry_loop với bounded metrics, không cần lưu access token identity.

## 26. Unit test instrumentation: đúng outcome, không lộ token

Một test chỉ assert introspector trả Principal đúng chưa chứng minh trace có dữ liệu an toàn.

### 26.1. Những invariant cần kiểm

~~~text
Given synthetic raw token = "TEST_ONLY_SECRET_LIKE_TOKEN"
When observed introspector returns verified principal
Then:
  trace has operation oauth2.opaque.validation
  outcome = valid
  no attribute contains synthetic token
  no event contains synthetic token
  no stacktrace contains synthetic token
  no Authorization header appears
  Mono completes normally
~~~

### 26.2. Kiểm success và failure riêng

| Delegate behavior | Expected observation |
|---|---|
| Returns verified principal | validation.outcome=valid |
| Throws BadOpaqueTokenException | validation.outcome=failed, error.class=invalid_token |
| AS HTTP client times out | validation.outcome=failed, error.class=dependency_unavailable nếu mapper phân loại |
| Mono.empty() | validation.outcome=empty; higher layer rejects per contract |
| Subscription cancelled | validation.outcome=cancelled |
| Retry then succeeds | Đếm child AS calls, nhưng không double-count business operation |

### 26.3. Dùng test ObservationRegistry và exporter phù hợp

Micrometer ObservationRegistry có thể được gắn TestObservationRegistry hoặc OTel SDK in-memory exporter trong unit/integration test tùy dependency/BOM. Tránh assert class riêng của vendor nếu project có thể đổi tracing backend.

Mô hình khái niệm:

~~~java
// PSEUDOCODE: adapt APIs to Micrometer/OTel version used by project.
TestObservationRegistry registry =
    TestObservationRegistry.create();

var observed = new ObservedReactiveIntrospector(
    token -> Mono.just(verifiedReadPrincipal()),
    registry);

StepVerifier.create(
    observed.introspect("TEST_ONLY_SECRET_LIKE_TOKEN"))
    .expectNextCount(1)
    .verifyComplete();

// Assert captured observation:
// name = oauth2.opaque.validation
// outcome = valid
// attributes/events contain no raw token.
// Add a test tracer/exporter when verifying actual spans.
~~~

Tên verifiedReadPrincipal() là test fixture, không phải Spring built-in.

### 26.4. Test cancellation và cleanup

Một reactive Publisher có thể bị cancel bởi Client timeout. Nếu Observation không stop ở cancel, exporter có incomplete spans hoặc memory leak. doFinally xử lý nhiều signal types; test với Reactor StepVerifier cancellation.

### 26.5. Test nested AS spans không double-count

Khi delegate dùng WebClient có auto-instrumentation, assert đúng **một HTTP CLIENT span** tương ứng một AS request, cộng một validation stage span nếu được thiết kế. Nếu retry xảy ra, có thể có một CLIENT span cho mỗi actual HTTP attempt; validation stage vẫn là một logical operation.

### 26.6. Test tag low-cardinality

Dùng nhiều random synthetic tokens, tất cả phải cho cùng enum outcome/route labels khi điều kiện giống nhau. Không có token, subject hoặc order ID biến thành tag value mới. Về metric labels, số tổ hợp phải có upper bound rõ.

## 27. WebFlux end-to-end test: HTTP status, spans và no side effects

Một test hữu ích gửi **raw Bearer header** qua Spring Security WebFlux Resource Server và dùng AS HTTP stub/fake introspector theo mức bảo đảm cần kiểm.

### 27.1. Sơ đồ test

~~~mermaid
flowchart TD
    T["WebTestClient with synthetic Authorization: Bearer"] --> F["SecurityWebFilterChain"]
    F --> I["ReactiveOpaqueTokenIntrospector"]
    I --> A["Mock AS HTTP /introspect"]
    A --> V["Verified metadata"]
    V --> P["Scope/tenant/owner policy"]
    P --> C["Controller / Domain"]
    F --> R["In-memory trace exporter / test registry"]
    I --> R
    P --> R
    T --> X["Assert status, headers, body"]
    R --> Y["Assert spans, safe attrs, parent-child links"]
    C --> Z["Assert side effects only when authorized"]
~~~

### 27.2. Test inactive token

~~~java
// Test outline using WebTestClient and an AS stub.
client.get()
    .uri("/api/orders/123")
    .header(
        HttpHeaders.AUTHORIZATION,
        "Bearer TEST_ONLY_INACTIVE")
    .exchange()
    .expectStatus().isUnauthorized();

// Then examine captured telemetry through test exporter:
//  - AS returned HTTP 200, active=false
//  - Validation outcome = invalid
//  - Reason = inactive
//  - No business call
//  - No raw token anywhere
~~~

Dùng synthetic marker và config AS stub active=false. WebTestClient mockOpaqueToken() không phù hợp test đường HTTP introspection vì nó bypass authn.

### 27.3. Test insufficient scope

~~~java
client.post()
    .uri("/api/orders/123/cancel")
    .header(
        HttpHeaders.AUTHORIZATION,
        "Bearer TEST_ONLY_READ_TOKEN")
    .exchange()
    .expectStatus().isForbidden();

// After controlling CSRF and domain fixtures:
// trace: token.valid, scope.denied, no business mutation.
~~~

Nếu CSRF đang bật, request có thể bị CSRF 403 **trước scope guard**. Cần valid CSRF fixture hoặc production-equivalent stateless API config; positive control với cancel scope phải pass.

### 27.4. Test AS unavailable

Mock AS trì hoãn quá timeout hoặc trả 5xx. Assert request không đạt business controller, validation outcome=unavailable; HTTP status theo application contract; không có valid principal/fallback và không có token leak.

### 27.5. Kiểm parent-child IDs thực

Nếu yêu cầu có liên kết trace chính xác, dùng test exporter kiểm HTTP SERVER span là parent của validation/internal stage, và outbound AS HTTP CLIENT span có đúng context. Với Reactor Context propagation, test này đặc biệt quan trọng; chỉ thấy spans tồn tại không chứng minh chúng thuộc cùng trace.

### 27.6. Sampling trong test

Để kiểm full graph, dùng SDK/test configuration với sampling phù hợp (ví dụ always-on trong isolated test environment). Không bật production always-on chỉ để tests dễ assert, và không gán 100% volume là target production.

## 28. Test leak-proof traces bằng synthetic canaries

Một test bảo mật trực tiếp: dùng token/secret synthetic có giá trị dễ nhận diện và kiểm **không có giá trị ấy ở bất kỳ telemetry sink được phép kiểm tra**.

### 28.1. Ví dụ canary

~~~text
Synthetic token: TEST_ONLY_DO_NOT_EXPORT_AT_7fa2
Synthetic RS client secret: TEST_ONLY_RS_SECRET_94cd
Synthetic refresh token: TEST_ONLY_REFRESH_3c19
Synthetic DPoP marker: TEST_ONLY_PROOF_MARKER_af08
~~~

Không dùng live token, Client secret hoặc private key thật làm canary.

### 28.2. Kiểm những nơi dễ rò

- Traces in-memory sau SDK instrumentation.
- OTel Collector receiver/export test backend.
- Attribute keys/values, span events, status descriptions.
- Auto-captured HTTP request/response headers and bodies.
- Exception event/error fields.
- Gateway access logs, Envoy/Nginx telemetry.
- APM trace details và vendor exports.
- Sampling/tail buffers, queue/spool files nếu môi trường test truy cập được.
- CI build/test output và HTTP HAR/support bundles.

### 28.3. Unit redaction không đủ

Một custom span không ghi token nhưng HTTP client instrumentation có thể tự capture Authorization header. Test phải chạy qua **whole pipeline** với app + auto-agent + collector configuration tương đương production.

### 28.4. Kiểm canonicalized variants

Test token có thể xuất hiện dưới dạng raw, URL-encoded, Base64 (RS Basic credentials), case-changed header keys hoặc nested JSON fields. Không tạo những chuỗi đã mã hóa trong logs; test chúng như patterns nhạy cảm trong isolated environment.

### 28.5. Nếu phát hiện leak

Không tiếp tục “fix” bằng chỉ xóa field ở dashboard UI. Cần ngừng producer, kiểm lineage all sinks, ngăn access, revoke/rotate impacted secrets theo exposure window và kiểm purge/retention/backups. Dashboard masking không đồng nghĩa xóa khỏi storage.

### 28.6. Canary là chứng cứ có giới hạn

Không thấy synthetic marker trong test environment chưa chứng minh không bao giờ có leak với mọi framework version/rare exception paths. Có negative tests cho unusual headers, errors và sampling, cộng config review, least privilege và periodic checks.

## 29. Sampling/Collector integration tests

Trace tại source an toàn chưa chắc Collector xử lý đúng; ngược lại, Collector drop một attr trong happy path chưa chắc mọi export paths an toàn.

### 29.1. Những bài test cần có

| Test | Expected |
|---|---|
| Success trace through collector | Safe attrs remain, no credentials |
| Error 401/403 trace | Classified, no token/PII |
| AS timeout trace | Dependency unavailable, not invalid_token |
| Incoming baggage contains fake secret | Secret stripped/not propagated |
| Incoming tracestate unusually long | Parsed/limited according to W3C policy |
| Auto-captured Authorization header | Excluded at source and/or scrubbed |
| Response body contains AS metadata | Not exported |
| Queue/export retry | No secret in retries/logs |
| Collector transform fail | Safe failure behavior; no unfiltered export |
| Tail-sampling burst | Bounded buffers/memory |
| Untrusted sampled flag 01 flood | Rate/sampling policy still enforced |
| Exporter unavailable | App authn remains fail closed, request handling independent |

### 29.2. Tracing failure không được ảnh hưởng security decision

Nếu Collector unreachable, RS vẫn phải xác minh opaque access token bình thường và từ chối invalid token. Telemetry exporting nên bất đồng bộ/bounded và không tạo fail-open; tùy app có thể giảm/đóng telemetry export để bảo vệ latency.

### 29.3. Không lưu credentials trong test artifacts

Nếu test phát hiện secret, kết quả báo pass/fail + sanitized explanation, không in toàn bộ span payload có secret lên CI output. Một pipeline test bí mật cũng có thể trở thành leak.

### 29.4. Đo memory/throughput khi tail sampling

Tail sampling giữ traces để ra quyết định sau; cần test peak memory, number of trace buffers, pressure khi 401 flood và exporter backpressure. Security telemetry không được trở thành DDoS vector.

### 29.5. Các giới hạn của backend vendor

Mỗi backend có cách giữ spans, indexing, retention, RBAC khác nhau; không mặc định transform/ingestion giống nhau. Có thể cần synthetic end-to-end query assertion trên backend thật trong staging với quyền hạn phù hợp.

## 30. Dashboards: ghép traces và metrics để đọc đúng vấn đề

Một dashboard tốt phân biệt authentication với authorization và dependency health.

### 30.1. Bảng điều khiển tối thiểu

| Nhóm | Signal | Câu hỏi |
|---|---|---|
| API latency | p50/p95/p99 by route template | API nào chậm? |
| Validation success | valid / total attempts | Credential usable rate là bao nhiêu? |
| Invalid token | inactive, expired, wrong_audience | Authentication failures là gì? |
| Validation unavailable | timeout, TLS, AS 429/5xx | Không thể kiểm token mới ở mức nào? |
| Authorization denials | missing_scope, tenant/owner denied | Policy đang chặn những gì? |
| AS dependency | request rate, latency, errors | AS có đang bottleneck? |
| Verified cache | hit ratio, hard-TTL expirations | AS load có hợp lý, revoke lag được kiểm? |
| Saturation | Bulkhead rejects, queue depth | RS có overload? |
| Distributed traces | Representative sampled traces | Critical path của request bất thường ở đâu? |
| Security | Credential leak canary alerts | Telemetry có chứa dữ liệu nhạy cảm không? |

### 30.2. Metric denominator rõ ràng

Nếu validation_success_rate chỉ tính những requests có credential và đi đến introspector, không được chia cho toàn traffic bao gồm public health/404. Định nghĩa numerators/denominators theo chính xác stage.

Ví dụ:

~~~text
validation_success_rate =
  count(validation_outcome="valid")
  /
  count(validation_outcome in {"valid", "invalid", "unavailable"})

dependency_availability =
  AS_calls_without_transport_or_server_failure
  /
  total_AS_calls
~~~

Các công thức mô tả nguyên tắc; cần điều chỉnh theo cache-hit requests, AS active=false responses, retry-attempt vs logical operation và traffic sampling.

### 30.3. Không gộp invalid token vào AS failure

Nếu attacker gửi 1000 fake tokens, AS có thể trả active=false thành công. Đó không phải availability incident của AS. Tách HTTP CLIENT error rate từ RS validation invalid rate.

### 30.4. Hỗ trợ drill-down

Từ spike AS latency metric → lọc representative traces với cache_result=miss → xem outbound AS CLIENT duration. Không cần xem raw token để chẩn đoán.

### 30.5. An toàn khi chia sẻ dashboard

Dashboard có thể chia sẻ rộng; hạn chế subject/tenant-level drilldown theo RBAC và avoid public links chứa trace IDs nếu trace detail có sensitive metadata.

## 31. Alerting: cảnh báo đúng tín hiệu và giảm nhiễu

Ví dụ alert definitions **minh họa**, phải hiệu chỉnh theo SLO/traffic thực.

### 31.1. AS dependency outage

~~~text
WHEN:
  AS timeout/HTTP 5xx rate significantly above baseline
AND:
  validation_unavailable_total is increasing
FOR:
  sustained observation window
ACTION:
  page on-call for AS/RS dependency chain
~~~

Không trigger “AS down” chỉ vì invalid token tăng trong khi AS HTTP 200 active=false bình thường.

### 31.2. Authz denials tăng sau deploy

~~~text
WHEN:
  403 missing_scope increases sharply after policy version change
AND:
  401 invalid_token and AS dependency errors remain stable
CHECK:
  route matcher and SCOPE_ mapping regressions
~~~

### 31.3. High cache miss ratio

~~~text
WHEN:
  cache misses increase + AS request volume increases
AND:
  API p95 latency increases
CHECK:
  cache evictions, key cardinality, hard TTL policy,
  new token burst, AS throttling
~~~

### 31.4. High revoked-token acceptance lag

Không có metric trực tiếp cho every revoked token nếu AS/RS không phối hợp. Dùng synthetic revoke probes và tests đo worst-case lag theo TTL contract; không coi absence of traces là chứng minh revoke tức thời.

### 31.5. Privacy alert

Nếu synthetic canary xuất hiện trong trace backend hoặc Collector queue, cần security incident response chứ không chỉ tăng sampling. Alert chỉ cần chỉ ra sink + class, **không gửi giá trị credential vào alert message**.

### 31.6. Noise control

Authentication failures từ random token scanners có thể rất lớn; alert theo rates, baselines, service-level consequences và threat intel thay vì paging mỗi 401. Không làm yếu security denial để giảm alert volume.

## 32. Runbook điều tra request validation thất bại

Một quy trình on-call chuẩn:

1. Nhận request ID/trace ID an toàn; không yêu cầu người dùng gửi raw Bearer token.
2. Xác định HTTP status ở Gateway và RS; có RS SERVER span không?
3. Kiểm token extraction enum: missing/malformed/present.
4. Kiểm cache result: hit/miss/expired. Nếu hit, xem freshness budget/TTL.
5. Nếu miss, kiểm AS CLIENT span và HTTP status/latency.
6. AS HTTP 200: phân biệt active=false với active=true, không log raw response.
7. Nếu active=true, kiểm validation outcome: aud/exp/token class/sender proof.
8. Kiểm scope authorization rule ID và policy version.
9. Kiểm tenant/owner/business domain denial nếu scope pass.
10. Xác nhận HTTP error mapping đúng 401/403/404/5xx.
11. So metrics trước/sau deploy, AS latency, cache ratio, Bulkhead rejects.
12. Tái hiện bằng synthetic tokens ở staging, không sử dụng production secrets.
13. Kiểm no side effects trong denied path.
14. Nếu telemetry leak, phân loại incident riêng, stop collection/contain/revoke/purge phù hợp.
15. Ghi remediation/test regression và dashboard link có access controls.

### 32.1. Cây chẩn đoán ngắn

~~~mermaid
flowchart TD
    A["Unexpected 401/403/5xx"] --> B{"Reached RS?"}
    B -->|"No"| C["Gateway/WAF/CORS/route"]
    B -->|"Yes"| D{"Credential parsed?"}
    D -->|"No"| E["Missing/malformed Bearer: 401/400"]
    D -->|"Yes"| F{"Verified cache hit?"}
    F -->|"No"| G{"AS call successful?"}
    G -->|"No"| H["Timeout/TLS/429/5xx/caller credentials"]
    G -->|"Yes"| I{"AS active and profile valid?"}
    F -->|"Yes"| I
    I -->|"No"| J["401 invalid_token/profile failure"]
    I -->|"Yes"| K{"Scope granted?"}
    K -->|"No"| L["403 insufficient_scope"]
    K -->|"Yes"| M{"Tenant/owner allowed?"}
    M -->|"No"| N["403 or 404 domain denial"]
    M -->|"Yes"| O["Application/DB/business layer"]
~~~

### 32.2. Trường hợp trace thiếu

Trace có thể không được sampled hoặc bị Collector/exporter drop. Dùng metrics/logs an toàn và kiểm sampling/collector health; đừng kết luận request không xảy ra chỉ vì không tìm thấy trace.

### 32.3. Kỹ thuật correlation khi hai hệ thống có trace độc lập

Nếu AS không nhận traceparent, RS có outbound AS request ID nội bộ, AS có request ID riêng. Có thể đối chiếu timestamp/AS request metadata qua support workflow theo chính sách, không gửi tokens hay secrets làm correlation key.

### 32.4. Kết quả cần có

Một incident report nên phân biệt: root cause ở AS/RS/Gateway/domain, impacted routes, khoảng thời gian, error class, side effects/data leakage risk, fixes, test chứng minh và chính sách thông báo/revocation khi cần.

## 33. Case study 1: HTTP 401 tăng nhưng AS vẫn khỏe

### 33.1. Bối cảnh

Sau deploy orders-api, tỷ lệ 401 tăng gấp nhiều lần. On-call nghi Authorization Server bị lỗi.

~~~text
API GET /api/orders/{id}: 401 rate up
AS POST /introspect HTTP 200 rate stable
AS latency p95 normal
Validation inactive count rising
~~~

### 33.2. Trace điển hình

~~~text
SERVER GET /api/orders/{id}             121 ms
  verified_cache.lookup                miss
  CLIENT POST /oauth2/introspect        98 ms [HTTP 200]
  token.validation.outcome              invalid
  token.validation.reason               inactive
  Final HTTP status                    401
~~~

### 33.3. Chẩn đoán

AS hoạt động và trả authoritative active=false. Nguyên nhân có thể là Client gửi token cũ/refresh token nhầm chỗ, AS vừa revoke tokens, hoặc RS/AS route tới issuer/caller context không đúng.

### 33.4. Nếu chỉ dùng final status

Một dashboard gộp tất cả 401 thành AS failure sẽ khiến đội ops mở rộng AS vô ích. Trace cho thấy network đúng, token bị xem là inactive.

### 33.5. Các phép kiểm an toàn

- So AS ID/introspection caller configuration bằng static config, không dump secrets.
- Xem change logs của AS token policy/revocation.
- Dùng synthetic token để kiểm token class, audience, issuer route.
- Đo invalid token rate theo service/route, không token/user/tenant IDs.
- Kiểm Client refresh/retry loop qua aggregate metrics.
- Không yêu cầu người dùng gửi raw access token để debug.

### 33.6. Bài học

**HTTP 401 không tự chứng minh AS outage**. Cần phân biệt AS HTTP status với token active và profile validation outcome.

## 34. Case study 2: AS outage tạo latency và validation unavailable

### 34.1. Bối cảnh

Kết nối RS→AS chậm. Cache hit vẫn phục vụ một số requests, nhưng tokens mới hoặc cache expired phải introspect.

~~~text
API p95 rises on cache miss
verified_cache.hit_ratio = 0.72
AS timeout increases
validation_unavailable increases
invalid_token remains stable
~~~

### 34.2. Trace cache miss

~~~text
SERVER GET /api/orders/{id}              1050 ms
  opaque.validation                     1010 ms
    verified_cache.lookup                  2 ms [miss]
    CLIENT POST /oauth2/introspect      1000 ms [timeout]
  validation.outcome                   unavailable
  Final HTTP status                    503 [custom API contract]
  No domain operation
~~~

### 34.3. Sai lầm

Một catch-all đổi timeout thành AccessDeniedException, dẫn đến HTTP 403 insufficient_scope. Client có thể refresh/retry vô hạn dù thiếu quyền không phải vấn đề.

### 34.4. Hướng xử lý

- Phân loại timeout/TLS/AS HTTP 5xx là dependency unavailable.
- Không tạo principal nếu thiếu verified cache entry còn hard TTL.
- Giới hạn deadline, retries, backoff và Bulkhead.
- Circuit breaker có outcome enum riêng: circuit_open.
- Chỉ dùng cache entry còn security TTL theo revocation risk budget.
- Khi AS hồi phục, kiểm expired/revoked tokens theo fresh state.
- Alert validation_unavailable cùng AS CLIENT latency/error, không dựa final status đơn thuần.

### 34.5. Kiểm thử no bypass

AS stub trì hoãn vượt timeout; assert không có authenticated principal mới, không gọi controller/DB mutate, không raw token xuất trong trace và không gia hạn stale cache.

### 34.6. Bài học

**Outage của AS là validation unavailable**, không phải 403 do thiếu quyền. Sự sẵn sàng không được đổi lấy authentication bypass.

## 35. Case study 3: 403 tăng sau đổi quyền scope

### 35.1. Bối cảnh

Trước migration, app cho phép POST cancel với orders:write; phiên bản mới yêu cầu orders:cancel. AS vẫn cấp tokens chỉ có orders:write cho nhiều Clients.

### 35.2. Traces trước/sau

~~~text
Before:
  token.valid = true
  policy.version = v3
  scope_check = allow
  POST cancel = 200

After:
  token.valid = true
  policy.version = v4
  scope_check = deny
  reason = missing_scope
  POST cancel = 403
~~~

AS latency và active rate vẫn bình thường, nên đây không phải AS outage.

### 35.3. Không cần full granted scope list

Một attribute policy_rule_id=orders.cancel và reason=missing_scope đủ để tìm rule thay đổi. Danh sách capabilities/tenant-specific grants của user không nên được phổ biến trong telemetry.

### 35.4. 403 domain khác gì?

Token có đúng scope nhưng order thuộc tenant khác: scope_check=allow, object_check=deny, reason=tenant_denied; external 403 hoặc 404 concealment. Đừng gắn insufficient_scope cho một domain ownership failure.

### 35.5. Remediation

- So code policy v3/v4 và AS client allowed/granted scope.
- Xây migration/consent/admin grant flow hợp lệ nếu cần.
- Không tự gán thêm scopes để hết 403.
- Kiểm cache principal có mapping policy version cũ.
- Test read-only/write-only/cancel-only, tenant/owner.
- Alert 403 missing_scope theo policy_version sau release.

### 35.6. Bài học

**Authz policy regression có chữ ký trace khác token invalid hoặc AS outage**. Phân loại chính xác giúp sửa đúng chỗ.

## 36. Case study 4: Token lộ trong APM trace dù app không log

### 36.1. Bối cảnh

Developer không log Authorization header trong controller. Nhưng HTTP instrumentation mới được bật capture outbound POST bodies để debug latency, khiến form introspection có raw token xuất tới APM vendor.

### 36.2. Dòng rò

~~~mermaid
flowchart LR
    R["RS introspection body: token=secret"] --> A["Auto HTTP body capture"]
    A --> B["SDK span buffer"]
    B --> C["Collector queue"]
    C --> D["APM backend raw storage"]
    D --> E["Dashboard / support export"]
~~~

### 36.3. Dashboard masking chưa giải quyết

Credential có thể nằm trong SDK buffers, Collector queues, raw storage, backups và support exports. UI masking chỉ ẩn hiển thị, không xóa các bản sao.

### 36.4. Phản ứng incident

1. Stop producer capture và chặn exporter nếu cần.
2. Hạn chế RBAC/access và xác định exposure window.
3. Inventory tokens/Client secrets class bị ảnh hưởng.
4. Đánh giá revoke access/refresh tokens và rotate RS introspection caller secret.
5. Xem RS positive introspection cache TTL/revoke lag.
6. Purge theo data lineage, làm rõ giới hạn backup/immutable/legal hold.
7. Thêm synthetic canary tests qua toàn telemetry pipeline.
8. Review collector/vendor config và secure incident evidence.

### 36.5. Never collect hơn redaction

Collector redaction chỉ là defense-in-depth. Nếu token từng được capture tại source, không thể kết luận nó chưa bị lưu ở chỗ khác.

### 36.6. Bài học

**Tracing token validation không được tạo thêm điểm rò bearer token.** Dùng safe enum attributes và spans, không HTTP body/headers.

## 37. Anti-patterns trong trace request validation

| Anti-pattern | Hậu quả | Cách làm tốt |
|---|---|---|
| Log Authorization: Bearer vào span | Lộ access token | Never collect |
| Capture toàn body POST /introspect | Lộ opaque token | Disable HTTP body capture |
| Record AS Basic credentials | Lộ RS Client secret | Chỉ ghi caller auth outcome |
| Record full AS JSON response | Lộ sub/scope/tenant/metadata | Safe enums |
| Ghi raw token suffix/prefix | Correlation/credential leak | Không ghi bất kỳ phần raw token |
| Dùng plain SHA-256(raw token) làm trace ID | Link credential requests | Random trace ID riêng |
| Đưa HMAC token fingerprint lên metrics | High cardinality/privacy | HMAC chỉ trong internal cache nếu cần |
| Truyền token qua baggage | Lan truyền bí mật xuyên dịch vụ | Baggage allowlist |
| Tin traceparent như user identity | Trace spoofing | AS verified authentication |
| Cho Client quyết định sampling=100% | Telemetry DoS | Trusted sampling policy |
| Đặt tenant/owner IDs vào tracestate | Rò data cross-boundary | Không dùng tracestate chứa PII |
| Auto-capture HTTP Cookie | Session hijacking risk | Header exclusion |
| Full URL with token query vào span | Credential leak | Token in header; route template |
| Ghi arbitrary error.getMessage | Exception có thể chứa secret | Safe error category |
| Set trace attrs từ X-Role/X-Tenant-ID | Fake diagnostic/metadata | Trusted decision only |
| Tạo spans cho mọi scope/role string | CPU/backend overload | Một authorization span/event |
| Duplicate AS HTTP CLIENT spans | False latency/call count | Dùng auto HTTP span + custom stage |
| Chỉ trace controller | Bỏ sót 401 từ auth filter | Instrument security boundary |
| Không đo cache hit | Nhầm missing AS span là bug | Cache outcome stage |
| Gộp AS HTTP 200 active=false thành AS outage | Alert giả | Separate dependency/validation |
| Gộp AS timeout thành invalid_token | Sai root cause | validation_unavailable |
| AS caller 403 => end-user insufficient_scope | Sai trust boundary | RS–AS integration error |
| Mọi 403 => scope thiếu | Che CSRF/WAF/tenant deny | Denial-source enum |
| Mọi HTTP 4xx span ERROR | Nhiễu operations | Follow semantic conventions |
| Catch-all rồi trả principal dự phòng | Authentication bypass | Fail closed |
| Cache hit => authorization allow | Bỏ tenant/owner | Apply authorization separately |
| Cache verified principal theo subject | Authority bleed giữa tokens | Per-token trust-context key |
| Sliding positive cache TTL vô hạn | Revoked scope tồn tại mãi | Hard TTL |
| AS outage kéo dài cache hết hạn | Fail-open | No stale extension |
| Sampled traces dùng làm audit toàn bộ | Mất mandatory events | Separate audit pipeline |
| Capture 100% invalid-token flood | Cost/memory DoS | Bounded sampling + counters |
| Chỉ scrub dashboard UI | Raw storage vẫn có secrets | Never collect + collector defense |
| Collector exporter failure làm tắc RS | Observability outage lan sang authn | Async bounded telemetry |
| Không kiểm Reactor tracing context | Orphan spans | Test parent-child graph |
| Không test auto-agent headers | Credential leak ngoài app logs | End-to-end canaries |
| Label metrics theo token/user/order | Cardinality và privacy | Enums/route templates |
| Lưu mọi trace vô hạn | Privacy/retention risk | RBAC + retention policy |
| Public dashboard trace detail | Sensitive metadata disclosure | Controlled access |
| Token xuất hiện trong alert message | Credential leak lan rộng | Alert về sink/class, không value |

### 37.1. Review checklist ở mức thiết kế

Trước production, người review phải trả lời:

1. Có thể giải thích AS timeout mà không thu token không?
2. AS HTTP 200 active=false có đang bị tính là AS error không?
3. Một request cache hit có vẫn kiểm audience/expiry và scope/tenant/owner không?
4. Credential có thể vào auto-instrumentation, debug HTTP client hoặc agent không?
5. AS được phép nhìn traceparent/baggage nào của Client?
6. Traces có đi sang vendor/region nào, và ai có quyền truy cập?
7. Metrics có còn đúng khi sampling rate thay đổi không?
8. Telemetry failure có làm authn fail open, request hang hoặc bypass rule không?
9. Những negative tests nào kiểm trường hợp không có spans do sampling?
10. Có thể thu hồi/purge leaked token khỏi toàn pipeline đến mức nào?

## 38. Ma trận kiểm thử trace request validation

| Tình huống | Trace / behavior cần kiểm |
|---|---|
| Request protected không Bearer | 401; missing_credential; không AS call |
| Bearer malformed | Error category, không raw header |
| Bearer dùng nhiều phương thức | invalid_request semantics, không log token |
| Credential present, active=false | AS HTTP 200; token invalid; 401 |
| Token revoked | 401 sau freshness policy |
| Token expired | invalid profile; không authorize |
| Token wrong audience | reason=wrong_audience; không trả data |
| Token type refresh/ID token | Reject as invalid for RS |
| Token active, đúng scope/tenant | Validation allow, policy allow, business response |
| Token active nhưng thiếu scope | 403 insufficient_scope, no operation |
| Scope đủ nhưng wrong tenant | 403/404 domain denial |
| Scope đủ, tenant đúng, owner sai | Domain owner denied |
| Scope đủ nhưng business-state invalid | Domain error classification đúng |
| AS HTTP 200 active=true | Dependency success; profile checks tiếp |
| AS HTTP 200 active=false | Dependency success; validation invalid |
| AS HTTP 401 vì RS caller bad secret | caller_unauthorized, not user invalid |
| AS HTTP 403 vì RS caller forbidden | caller_unauthorized, not insufficient_scope |
| AS HTTP 429 | throttled/unavailable, bounded retries |
| AS HTTP 500/503 | dependency error, no principal |
| AS DNS/connection timeout | validation_unavailable |
| AS TLS verification failed | tls_error, not accepted |
| AS malformed JSON | invalid_response, no principal |
| AS circuit breaker open | circuit_open, no remote call |
| Bulkhead capacity full | capacity_rejected, fail closed |
| Cache miss | Cache event plus AS CLIENT span |
| Cache hit | Cache hit, no AS CLIENT span expected |
| Cache expired | Fresh validation required |
| Cache stale extends after revoke | Security test must fail |
| Cache key by same sub/different tokens | Must not share authorities |
| Cache context wrong audience/AS | Must not share principal |
| Policy version changes | Current policy applied |
| DPoP proof invalid | proof_invalid, not scope missing |
| DPoP replay jti | Reject with sender-proof policy |
| mTLS cert mismatch | Reject despite active token |
| Client traceparent invalid | Safe reject/new root behavior |
| Untrusted incoming sampled flag | Cannot force unlimited storage |
| Incoming baggage contains fake token | No onward propagation |
| AS does not accept trace context | RS outbound CLIENT span still present |
| Cross-organization AS trace | Trust policy respected |
| Auto-captured Authorization header | Synthetic canary must not export |
| Introspection form body captured | Synthetic canary must not export |
| AS response full JSON captured | Sensitive fields absent from trace |
| Error exception message contains token marker | Safe category only |
| Long URL/query token marker | Not in url.full/span names |
| Different auth header casing | Redaction remains effective |
| Token HMAC fingerprint as trace attr | Test fails |
| Object ID as metric label | Test fails |
| Dynamic tenant ID metric label | Bounded cardinality / privacy policy |
| Duplicate HTTP CLIENT spans | Test detects double instrumentation |
| HTTP AS span on cache hit | Test detects incorrect instrumentation |
| Controller-only 401 | Test detects missing security tracing |
| Reactive parent-child propagation | Same correct trace and hierarchy |
| Mono cancellation | Observation finished without leak |
| AS response delayed | Duration captures timeout budget |
| Three concurrent tokens | No cross-principal context |
| Many unique fake tokens | Bounded trace/export and Bulkhead |
| Sampling 1% | Aggregate counters remain accurate |
| Tail sampler full queue | Bounded memory, redaction before buffering |
| Collector transform disabled | Synthetic canary test fails |
| Collector exporter unavailable | Authn remains fail closed, no hang |
| Vendor raw trace export | No canary/secret |
| Security audit events | Separate from sampled traces |
| AS 401 spike after deploy | Diagnosis distinguishes inactive from AS outage |
| 403 spike after policy v4 | reason=missing_scope; policy ID |
| AS outage + cache hit | Allowed only within verified hard TTL |
| AS outage + cache expired | No fresh principal, fail closed |
| WAF 403 before RS | Gateway source identifiable |
| CSRF 403 before authorization | Not wrongly classified missing_scope |
| HTTP response 401/403/5xx | Consistent trace reason and external contract |
| Denied business write | No DB update/outbound event |

### 38.1. Tầng test và chứng cứ

~~~text
UNIT / MICROMETER:
  observation name, outcome enum, no token tags,
  Mono success/error/cancel and cleanup.

SPRING SECURITY INTEGRATION:
  raw Bearer header through Resource Server,
  active=false, insufficient_scope, audience, tenant,
  HTTP status + internal policy outcome + no side effect.

AS HTTP STUB:
  AS call status, form body redaction, active response,
  timeout, 429/5xx, bad caller credentials, cache miss path.

COLLECTOR / EXPORT:
  synthetic canary does not reach any approved sink,
  drop unsafe headers/bodies, correct bounded sampling.

RUNTIME / INCIDENT:
  W3C propagation across trust boundaries, AS latency,
  cache TTL/revoke lag, vendor access, SLO dashboard and alerts.
~~~

### 38.2. Negative controls

Một test thành công phải chứng minh điều muốn kiểm **thực sự được kích hoạt**. Ví dụ test 403 thiếu scope phải có valid token, đúng audience, hợp lệ CSRF nếu cần và domain fixture cho phép action, để tránh 403 do CSRF làm test false positive.

### 38.3. Không xuất canary trong test failures

Test có thể assert sự vắng mặt của secret marker trong spans, nhưng khi thất bại đừng dump raw span JSON chứa marker vào CI logs. Thay bằng report tên sink/attribute class, redacted diff, và xem chi tiết trong môi trường restricted.

## 39. Checklist triển khai trace request validation trong production

### 39.1. Thiết kế và trust boundaries

- [ ] Xác định rõ RS, AS, Gateway, cache, domain service và telemetry sinks.
- [ ] Có threat model cho Client-supplied traceparent/tracestate/baggage.
- [ ] Không dùng trace ID làm user identity, token ID hoặc access grant.
- [ ] Có propagation policy cho RS → AS, đặc biệt khi khác tổ chức.
- [ ] Không gửi subject/tenant/credentials vào baggage/tracestate.
- [ ] Mọi Client-supplied headers được parse/limit theo W3C policy.
- [ ] Có static, allowlisted AS/resource IDs khi cần tags.
- [ ] Aud/exp/token type/sender binding checks vẫn độc lập tracing.
- [ ] Không có instrumentation làm thay đổi principal hoặc authorization decision.
- [ ] Trace của unknown token không bắt buộc phải gọi AS nếu request malformed.

### 39.2. Span graph và outcome taxonomy

- [ ] Có HTTP SERVER span cho protected requests theo instrumentation setup.
- [ ] Có HTTP CLIENT span cho AS introspection calls thực.
- [ ] Có validation stage hoặc event đủ phân biệt invalid/unavailable.
- [ ] Cache hit/miss/expired có outcome an toàn.
- [ ] Không yêu cầu AS span ở cache hit.
- [ ] Không double-instrument AS CLIENT spans.
- [ ] Scope check và tenant/object policy có safe decision reason.
- [ ] Missing Bearer cho 401, active=false cho 401 invalid_token, thiếu scope cho 403.
- [ ] AS caller HTTP 401/403 được phân biệt với Client-facing statuses.
- [ ] AS HTTP 200 active=false không bị tính AS unavailable.
- [ ] AS timeout/TLS/429/5xx không bị tính invalid_token.
- [ ] Span parent-child relationship được test qua Reactor Context nếu WebFlux.
- [ ] Mono completion/error/cancel đều kết thúc Observation.
- [ ] Error attrs dùng enum, không raw exception message.
- [ ] Route tags là templates, không có object IDs.

### 39.3. Sensitive data, privacy và retention

- [ ] Không thu raw bearer access token.
- [ ] Không thu refresh token, authorization code, PKCE verifier.
- [ ] Không thu introspection caller Client secret/Basic Authorization.
- [ ] Không thu private key hoặc raw sender proof.
- [ ] Không capture introspection form body hoặc complete AS JSON.
- [ ] HTTP Cookie/Set-Cookie/Authorization headers bị loại trừ ở source.
- [ ] Exception message/stacktrace capture được kiểm về secret leakage.
- [ ] Full URL/query chứa token không vào span names/tags.
- [ ] Không đưa token fingerprint, user ID, tenant ID vào metrics labels.
- [ ] Auto-instrumentation/agents được kiểm ngoài custom code.
- [ ] Collector có sanitization defense-in-depth và regression tests.
- [ ] SDK buffers/collector queues/vendor raw exports đều nằm trong kiểm soát.
- [ ] Có retention/data residency phù hợp legal/privacy policy.
- [ ] RBAC và access audit bảo vệ trace query/export.
- [ ] Synthetic canary tests không dump secret trong CI khi fail.
- [ ] Có incident runbook revoke/rotate/purge nếu phát hiện leak.

### 39.4. Sampling, performance và resilience

- [ ] Sampling head/tail policy có budget rõ theo traffic.
- [ ] Untrusted sampled flag không ép unlimited trace storage.
- [ ] Invalid-token flood không khiến memory/trace cost tăng vô hạn.
- [ ] Collector tail-sampling buffers được giới hạn.
- [ ] Metrics để đếm lỗi có coverage độc lập sampling.
- [ ] Audit events cần đầy đủ được lưu pipeline riêng.
- [ ] Telemetry exporter failure không chặn token validation.
- [ ] AS dependency có timeout/bounded retries/Bulkhead phù hợp.
- [ ] No blocking HTTP/Mono.block trên WebFlux event loop.
- [ ] Cache hard TTL không vượt exp/revoke lag budget.
- [ ] Cache không tự gia hạn stale authority khi AS outage.
- [ ] Cache key theo token/trusted AS/caller/resource/policy context.
- [ ] Có tests concurrent same token và unique-token flood.
- [ ] High-cardinality attrs/count/size bị giới hạn.
- [ ] SLO latency được đo theo hit/miss và route.

### 39.5. Tests, dashboards và vận hành

- [ ] Có unit test decorator valid/invalid/unavailable/cancelled outcomes.
- [ ] Có integration test raw Authorization header qua RS.
- [ ] Có AS HTTP stub test active=true/false, 429/5xx/timeout.
- [ ] Có 401 vs 403 vs 404 vs 5xx semantics tests.
- [ ] Có no-side-effects assertions với denied business writes.
- [ ] Có collector/vendor synthetic canary smoke test.
- [ ] Có parent-child trace propagation test.
- [ ] Có test Gateway WAF/CSRF denial source khi áp dụng.
- [ ] Dashboard phân biệt AS health với invalid-token rate.
- [ ] Có missing_scope spike metrics theo policy version.
- [ ] Có cache hit ratio và AS HTTP latency metrics.
- [ ] Có alert dependency unavailable với threshold/baseline hợp lý.
- [ ] Có alert token leakage không phát credential value.
- [ ] On-call runbook không yêu cầu người dùng gửi token thật.
- [ ] Có process review SDK/instrumentation/collector changes.
- [ ] Với mỗi deploy authn/authz, regression suite chạy trong CI.
- [ ] Các tài liệu API/OTel/Spring áp dụng theo version/BOM đang triển khai.

## 40. Câu hỏi tự kiểm tra và bài tập thực hành

### 40.1. Câu hỏi lý thuyết

1. Trace request validation của opaque token khác một HTTP access log như thế nào?
2. Vì sao không nên ghi Authorization header vào span?
3. Opaque token introspection tạo dependency call ở boundary nào?
4. AS HTTP 200 có chứng minh access token active không?
5. active=false khác AS timeout thế nào trên trace?
6. Token active=true nhưng sai audience có được xử lý như valid không?
7. Vì sao 403 missing_scope khác 403 tenant_denied?
8. Tại sao không cần AS CLIENT span trên positive cache hit?
9. Một cache hit có thay thế object/tenant authorization check không?
10. W3C traceparent dùng để chứng minh identity không?
11. Tracestate và baggage có thể mang PII hoặc token không?
12. Khi nào nên tạo trace root mới tại Gateway?
13. Khi AS không nhận trace context, RS có đo được latency không?
14. Trace và audit events khác nhau thế nào khi có sampling?
15. Một sampled trace count có đo chính xác tổng số 401 không?
16. Tail sampling có nguy cơ nào về memory và data exposure?
17. Trace attrs nào là application-defined và attrs nào thuộc OTel HTTP conventions?
18. Vì sao route template tốt hơn full URL path?
19. Vì sao token HMAC fingerprint cũng không nên xuất sang traces?
20. Một AS caller HTTP 403 có nghĩa Client thiếu OAuth scope không?
21. Khi nào cần tách validation_outcome và dependency_outcome?
22. Vì sao HTTP 4xx không nên tự làm mọi dependency span thành ERROR?
23. Trên Spring WebFlux, tại sao Reactor Context propagation quan trọng?
24. Mono.defer và doFinally giúp instrument reactive introspection như thế nào?
25. Vì sao một AS HTTP call có thể xuất hiện hai spans trùng?
26. Khi nào nên dùng internal event thay vì tạo span cho từng scope?
27. Điều gì xảy ra nếu Collector exporter bị unavailable?
28. Collector redaction có bảo đảm token chưa từng bị collect không?
29. Khi nào cần revoke/rotate secret nếu thấy token trong APM trace?
30. Cache positive hard TTL liên quan gì đến revocation lag?
31. Vì sao cache principal theo sub/client_id có thể là lỗ hổng?
32. Trace nào giúp phân biệt AS outage với policy scope migration?
33. Cách kiểm telemetry leak bằng synthetic canary là gì?
34. Vì sao test canary phải kiểm vendor raw export chứ không chỉ dashboard UI?
35. Một request trả 403 mà domain vẫn mutate DB có phải security bug không?
36. Metric cardinality bị ảnh hưởng thế nào nếu label chứa token/user ID?
37. Khi thay head sampling từ 10% sang 1%, metric nào vẫn cần ổn định?
38. Privacy/retention/RBAC của trace backend quan trọng ở chỗ nào?
39. Khi cache hit không có outbound AS span, on-call cần điều tra như thế nào?
40. Ai quyết định trace context được propagate qua một AS khác tổ chức?

### 40.2. Bài tập 1 — dựng span graph đúng

Resource API GET /api/orders/123 nhận valid Bearer token. Cache miss, AS HTTP 200 active=true, aud đúng, scope đúng, tenant/owner policy pass, database query success.

Hãy dựng graph gồm SERVER, INTERNAL và CLIENT spans theo thứ tự. Với mỗi span ghi một **outcome enum và duration**; không ghi token, full URL chứa order ID hoặc subject identity. Sau đó thay cache miss bằng cache hit và chỉ ra span nào biến mất.

### 40.3. Bài tập 2 — phân loại lỗi

Cho:

~~~text
A. AS HTTP 200, active=false.
B. AS HTTP 401 do RS caller Client secret sai.
C. AS read timeout.
D. Token valid, scope chỉ orders:read, route cần orders:cancel.
E. Token có scope đúng nhưng Order thuộc tenant khác.
F. Gateway/WAF từ chối request trước khi tới RS.
~~~

Hãy đặt: token validation outcome, dependency outcome, authorization reason (nếu có), HTTP status theo API contract và các spans không được xuất hiện. Không gọi B/C là end-user insufficient_scope.

### 40.4. Bài tập 3 — sửa trace leaking tokens

Giả sử HTTP client instrumentation ghi:

~~~text
span.name=POST /oauth2/introspect
http.request.header.authorization="Basic TEST_ONLY_RS_SECRET"
http.request.body="token=TEST_ONLY_OPAQUE_ACCESS"
as.response.body={"active":true,"sub":"user-42"}
~~~

Hãy:

1. Xác định từng sensitive field.
2. Xóa capture tại producer và thêm collector defense-in-depth.
3. Thay bằng HTTP method/path static, HTTP status, duration và outcome enums.
4. Thiết kế synthetic canary test qua exporter/collector/vendor.
5. Mô tả incident plan nếu field đã vào APM storage, không in giá trị token trong alert.

### 40.5. Bài tập 4 — triển khai Observation decorator

Viết ReactiveOpaqueTokenIntrospector decorator:

- Một Observation cho mỗi subscription.
- No token/credential attrs.
- Outcome valid khi delegate trả trusted Principal.
- Outcome invalid cho authoritative inactive exception.
- Outcome unavailable cho typed AS timeout/TLS/HTTP 5xx.
- Stop observation trên success/error/cancel.
- Không fallback principal.
- Đặt collector/exporter test để chứng minh parent-child trace đúng và no duplicate AS CLIENT span.

### 40.6. Bài tập 5 — trace cache revocation

AS xác nhận Token T có cancel scope, RS cache 8 giây. AS revoke lúc t=3. Hãy thiết kế trace từ t=0 đến t=9 cho cache fill, hit, expired, fresh introspection và authorization denial. Dùng fake Clock/Ticker, kiểm không sliding TTL và không dùng principal cũ nếu AS outage sau hard TTL.

### 40.7. Bài tập 6 — sampling và cardinality

Một RS nhận 2 triệu requests/ngày, trong đó nhiều random invalid tokens. Hãy đề xuất:

- Metrics đủ coverage để tính 401/403 và AS unavailable rates.
- Bounded head/tail tracing policy, ưu tiên AS timeout.
- Cardinality budget và route template conventions.
- Không capture raw token/user/tenant IDs.
- Backend retention/RBAC phù hợp.
- Tests với untrusted incoming sampled flag, high-rate invalid tokens và Collector queue failure.

Không cần tính giá tiền giả định; chỉ trình bày trade-offs và risk boundaries.

### 40.8. Bài tập 7 — dựng incident runbook từ trace

Khi vừa deploy, 403 tăng nhanh, AS HTTP 200 active=true ổn định. Dùng trace outcome/decision reasons/policy_version tìm whether:

- Scope mapping bị đổi.
- Một Gateway route matcher rewrite sai.
- CSRF chặn POST trước OAuth scope check.
- Tenant/owner domain policy thay đổi.
- Cache đang giữ old mapped authorities.

Đưa một test synthetic tái hiện cho mỗi giả thuyết, kiểm no business side effects và không yêu cầu raw credential.

### 40.9. Bài tập 8 — kiểm traceparent/baggage trust

Một anonymous Client gửi traceparent có sampled flag 01 và baggage chứa fake token/email/tenant. Hãy mô tả cách Gateway/RS parse/reject/rotate context theo policy; kiểm baggage không được gửi sang AS và telemetry exporter; chứng minh không có user identity/grant nào lấy từ trace headers.

### 40.10. Bài tập 9 — thiết kế dashboards và alerts

Đề xuất dashboard gồm API p95 theo route, AS HTTP latency, validation valid/invalid/unavailable, missing_scope/tenant_denied, cache hit/miss, Bulkhead rejection, error budget. Phân biệt:

- Tăng invalid_token với AS khỏe.
- Tăng validation_unavailable do AS network.
- Tăng missing_scope sau policy deploy.
- Tăng cache miss và AS load do eviction.

Viết ngưỡng thử nghiệm với giải thích cách điều chỉnh theo baseline thật, không giả định một giá trị phù hợp mọi hệ thống.

**Ghi nhớ:** Trace request validation tốt phải chỉ ra **đường đi và quyết định đã xảy ra**, không thu thập raw credential. Với opaque access token, phân biệt **AS HTTP call**, **token state active/invalid/unavailable**, **audience/expiry/token type checks**, **scope authorization** và **tenant/owner domain authorization**. Kết hợp spans/traces cho critical path, metrics cho tỷ lệ và latency, logs/audit có kiểm soát; bảo vệ W3C trace propagation, sampling, collector, retention và RBAC. Dùng safe enum attributes, route templates, synthetic canaries, test no side effects và fail closed nếu không có verified token state. **Observability không được trở thành một cách vượt qua authentication hay một kho lưu bearer tokens.**

## Tài liệu tham khảo và tiêu chuẩn

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): active, scopes, token metadata và RS–AS trust boundary.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Authorization Bearer, WWW-Authenticate, invalid_token và insufficient_scope.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): OAuth Clients, tokens, scopes và grants.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoke tokens và ảnh hưởng đến cache/validation.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): audience/resource binding.
- [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449): sender proof và token binding.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS bound access tokens.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): current OAuth security guidance.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP status và request semantics.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): safe structured error responses.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/): traceparent và tracestate.
- [W3C Baggage](https://www.w3.org/TR/baggage/): baggage propagation và các vấn đề data sharing.
- [OpenTelemetry — Traces](https://opentelemetry.io/docs/concepts/signals/traces/): traces, spans, events, attributes.
- [OpenTelemetry — Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/): propagation across process boundaries.
- [OpenTelemetry — Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/): standards for span/metric attributes; version-specific.
- [OpenTelemetry — Sampling](https://opentelemetry.io/docs/concepts/sampling/): head/tail sampling concepts and trade-offs.
- [OpenTelemetry Collector](https://opentelemetry.io/docs/collector/): receiving, processing, exporting telemetry.
- [Micrometer — Observation](https://docs.micrometer.io/micrometer/reference/observation.html): ObservationRegistry và observation lifecycles.
- [Project Reactor — Testing](https://projectreactor.io/docs/core/release/reference/testing.html): StepVerifier and reactive tests.
- [Spring Security — Reactive OAuth2 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/opaque-token.html): ReactiveOpaqueTokenIntrospector và scopes.
- [Spring Framework — WebTestClient](https://docs.spring.io/spring-framework/reference/testing/webtestclient.html): in-process and HTTP integration tests.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): masking, logging controls, sensitive data.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): handling credentials and rotation.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): least privilege and domain authorization.

**Lưu ý phiên bản và phạm vi:** Các thuộc tính oauth2.* và tên custom spans trong bài là **đề xuất nội bộ**, không phải các trường OTel Semantic Conventions bắt buộc. OTel/Micrometer/Spring Boot/Spring Security APIs, semantic conventions, SDK sampling, Collector processor syntax và Reactor context propagation có thể thay đổi theo phiên bản. Kiểm Javadoc, BOM và test exporter/Collector thật trước production. Đoạn Java và sơ đồ minh họa không mặc định tạo sẵn đủ trace hierarchy nếu chưa cấu hình tracing bridge. Đây là bài Knowledge được viết tại **STEP 4**; Content QA/refactor chuyên môn của STEP 6 chưa được thực hiện.
