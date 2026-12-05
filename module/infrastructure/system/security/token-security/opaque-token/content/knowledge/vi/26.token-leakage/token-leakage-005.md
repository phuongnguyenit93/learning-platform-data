# Rò rỉ trong trace: bảo vệ opaque access token trong OAuth 2.0

## Mục tiêu học tập

Sau bài **“Rò rỉ trong trace”** thuộc chương **Token leakage**, bạn có thể:

- Giải thích cách distributed tracing/APM có thể vô tình sao chép opaque Bearer token, refresh token và credential OAuth ra khỏi miền bảo mật ban đầu.
- Nhận diện span attributes, events, exception messages, baggage, HTTP headers/bodies, collector, exporter và logs liên kết với trace là những điểm thu thập nhạy cảm.
- Thiết kế telemetry theo hướng **data minimization, allowlist, redaction tại nguồn và defense in depth**.
- Phân biệt rò access token với rò refresh token, client secret, credential introspection và sender-constrained keys.
- Đánh giá hậu quả theo **active, audience, scope, expiration, revocation, sender binding** và độ trễ của introspection cache.
- Xây dựng code instrumentation mẫu, ma trận kiểm thử, security alert, quy trình xử lý sự cố và chính sách retention.

## 1. Tracing hữu ích nhưng có thể tạo bản sao credential

**Trace** mô tả một yêu cầu đi qua nhiều thành phần; mỗi **span** mô tả một công việc cùng thời gian, thuộc tính, sự kiện và quan hệ với span khác.

~~~text
Trace abc
  gateway: GET /orders/{id}
    orders-api: authorize request
      oauth-client: POST /oauth2/introspect
        auth-server: lookup token store
    orders-api: SELECT orders
~~~

Một trace tốt cho biết thành phần nào chậm hoặc lỗi. Nhưng nếu instrumentation ghi nguyên **Authorization header, token request body, response body, URL query hoặc exception**, bản sao token đi vào hệ thống quan sát.

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.test
Authorization: Bearer <OPAQUE_TOKEN_GIA_LAP>
~~~

Ví dụ span không an toàn:

~~~text
http.request.header.authorization =
    "Bearer <OPAQUE_TOKEN_GIA_LAP>"
~~~

Giá trị token có thể được lưu ở SDK buffer, collector, APM, queue, backup và giao diện tìm kiếm. **TLS bảo vệ đường truyền, không ngăn ứng dụng ghi secret vào trace.**

### 1.1. Opaque token không an toàn khi bị công khai

Opaque access token thường là chuỗi khó đoán, không phải JWT self-contained mà Resource Server (RS) tự giải mã claim. Authorization Server (AS) có thể quản lý trạng thái và trả thông tin qua **RFC 7662 introspection**.

Nhưng người có chuỗi Bearer token **không cần biết nội dung** để thử trình lại token:

- Nếu token còn **active**, đúng **audience**, đủ **scope**, chưa hết hạn và không có sender constraint bắt buộc, attacker có thể gọi đúng RS.
- Nếu token bị thu hồi, expired, sai audience hoặc không có proof bên gửi, RS phải từ chối.
- Nếu token thuộc API A, audience restriction phải ngăn nó bị dùng tại API B, nhưng **không tự ngăn replay tại API A**.
- Nếu token có quyền dữ liệu bị hạn chế, RS còn phải kiểm tra tenant, subject và object-level authorization.

**Opaque nghĩa là không đọc được metadata từ token handle, không có nghĩa token không phải credential.**

### 1.2. Tài sản bị ảnh hưởng có thể nhiều hơn một token

Khi tracer capture cả đường gọi Client→RS→AS:

1. Authorization header của request API có thể chứa access token.
2. Form body introspection chứa raw token.
3. Basic header introspection chứa credential riêng của RS.
4. Token endpoint có thể chứa refresh token, client secret và token response mới.
5. Exception hoặc baggage có thể ghi thêm session cookie, authorization code, PKCE verifier, DPoP proof.
6. Introspection response có thể chứa subject, scope, audience và metadata riêng tư.

**Một sự cố “token trong trace” có thể là sự cố multi-credential, không chỉ một access token đã hết hạn.**

## 2. Các thành phần trace có thể chứa bí mật

| Thành phần | Nội dung thông thường | Nguy cơ |
|---|---|---|
| **Span name** | Tên operation/HTTP route | URL đầy đủ có query chứa code/token. |
| **Span attributes** | Method, route, status, custom fields | Authorization/Cookie, request body, response metadata. |
| **Span events** | Error, retry, custom debug event | Object request/response gắn vào event. |
| **Exception attributes** | Message, type, stacktrace, cause | Exception có token, body hoặc header. |
| **Span links** | Liên kết batch hoặc async work | Custom attributes mang payload ngoài ý muốn. |
| **Baggage** | Context ứng dụng được truyền qua service | Credential hoặc PII bị propagate không cần thiết. |
| **Trace context** | traceparent, tracestate | Không nên dùng làm kho credential; metadata vendor có thể bị quan sát. |
| **Log correlation** | Log có trace_id/span_id | Log thô lộ token dù span đã lọc. |
| **Collector/exporter** | OTLP batches, retry queue | Nhân bản hoặc lưu tạm credential. |
| **APM search/UI/API** | Truy vấn, dashboard, retention, export | Người được cấp quyền quan sát có thể thấy token. |

**Không khẳng định OpenTelemetry hoặc agent nào mặc định thu toàn bộ header/body.** Hành vi phụ thuộc SDK, instrumentation, cấu hình, phiên bản, proxy và custom code. Cần kiểm chứng **dữ liệu thực tế được phát ra**, nhất là debug mode.

### 2.1. Attribute không có chữ token vẫn nguy hiểm

~~~text
request.raw
debug.request
outgoing.http
graphql.variables
auth.context
response.json
exception.details
db.bind_parameters
~~~

Một attribute tên **debug.request** vẫn có thể chứa refresh token. **Lọc theo tên key chưa đủ** khi dữ liệu nhạy cảm nằm trong JSON/string không cấu trúc.

### 2.2. Baggage không được dùng để truyền credential

**Baggage** có thể đi theo các request downstream; một service không ghi baggage nhưng service khác lại đưa nó vào span/log.

~~~text
baggage:
  authorization = "Bearer <OPAQUE_TOKEN_GIA_LAP>"
  refresh_token = "<REFRESH_TOKEN_GIA_LAP>"
  user.email = "example@invalid.test"
~~~

Không đặt secrets, session credentials, dữ liệu cá nhân không cần thiết vào baggage hoặc tracestate. Chỉ cho phép các key không nhạy cảm, giới hạn kích thước và phạm vi propagation.

### 2.3. Sampling không phải hàng rào bảo mật

- **Head sampling** chỉ giữ một phần trace; các trace được giữ vẫn có thể chứa secret.
- **Tail sampling** có thể nhận/buffer toàn bộ span trước khi quyết định giữ hay bỏ.
- Khi có persistent queue/disk spill, một trace bị drop ở backend vẫn có thể tồn tại trong bộ đệm.
- Trace lỗi có thể được ưu tiên giữ lại; chính các đường lỗi có exception chứa request body.

**Redact trước khi tạo span hoặc trước khi dữ liệu rời ứng dụng.** Sampling giảm chi phí, không thay data minimization.

## 3. Danh mục dữ liệu không được xuất hiện nguyên văn trong trace

| Tài sản | Đường capture | Hậu quả |
|---|---|---|
| **Raw opaque access token** | Authorization: Bearer hoặc introspection form token | Same-audience Bearer replay nếu còn hiệu lực. |
| **Refresh token** | grant_type=refresh_token form body | Có thể xin access token mới theo grant và Client authentication. |
| **Client secret** | Authorization: Basic hoặc client_secret form | Giả danh confidential Client để xin token theo quyền đăng ký. |
| **RS introspection credential** | Basic/client assertion/mTLS diagnostic | Lạm dụng introspection hoặc xem metadata quá quyền. |
| **Authorization code** | Callback query | Có thể đổi token nếu kẻ tấn công vượt được code/PKCE bindings. |
| **PKCE code_verifier** | Body token endpoint | Cùng authorization code bị lộ có thể phá bảo vệ code exchange. |
| **Session cookie** | Cookie/Set-Cookie | Session hijacking. |
| **DPoP proof, private key** | DPoP header, debug key/keystore | Proof replay khi validation yếu hoặc chiếm khóa dài hạn. |
| **mTLS private key** | Diagnostic/config dump | Nguy cơ chiếm sender-bound identity. |
| **Introspection metadata** | Response body, custom event | Lộ sub/client_id, scope, audience, tenant. |
| **Business payload** | Request/response body | Lộ PII hoặc dữ liệu thanh toán, kể cả khi token không lộ. |

### 3.1. Những trường cần redaction hoặc loại khỏi capture

- Authorization, Proxy-Authorization, Cookie, Set-Cookie.
- Access token, refresh token, client_secret, signed assertion, private key.
- Authorization code, code_verifier, session/CSRF token.
- Token request/response và introspection request body.
- DPoP proof JWT, mTLS key/certificate diagnostic không cần thiết.
- Full URL chứa code, token, email, mã khôi phục hoặc dữ liệu nhạy cảm.
- Exception message chứa HTTP payload hoặc cấu hình secret.

Không phải mọi giá trị **scope**, **client_id** hay **audience** đều là credential. Nhưng metadata này vẫn có thể tiết lộ thông tin người dùng/tổ chức, nên được phân quyền, giảm thiểu và xem xét privacy.

### 3.2. Exception là một tuyến rò rỉ riêng

Antipattern:

~~~text
throw Error("refresh failed: " + rawRequestBody)

exception.message:
  "refresh failed: grant_type=refresh_token&refresh_token=<RT_GIA_LAP>"
~~~

Một SDK ghi exception message có thể tạo bản sao refresh token dù header đã bị xóa. **Không đưa secret vào exception từ đầu**, và kiểm tra cả error cause, stacktrace lẫn log được liên kết với trace.

## 4. Opaque token đi qua những ranh giới tracing nào?

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant G as Gateway
    participant RS as Resource Server
    participant AS as Authorization Server
    participant DB as Token Store
    participant T as Tracing Collector/APM
    C->>G: API request + Bearer opaque token
    G->>RS: Route đã bảo vệ
    RS->>AS: Introspection token + credential RS
    AS->>DB: Lookup state, expiry, revocation
    DB-->>AS: Token metadata
    AS-->>RS: active, aud, scope, exp theo quyền caller
    RS->>RS: Check audience, scope, object authorization
    RS-->>G: Kết quả API
    G-->>C: Response
    G-->>T: Span route/status/latency (không token)
    RS-->>T: Span auth outcome (không token)
    AS-->>T: Span lookup timing (không token)
~~~

Sơ đồ mô tả tuyến **mong muốn**: tracing chỉ giữ metadata vận hành. Nếu một thành phần gửi raw request body/header sang APM, token đã vượt ra ngoài boundary credential gốc.

### 4.1. Bề mặt capture theo lớp

| Lớp | Điểm dễ rò | Biện pháp |
|---|---|---|
| Gateway/service mesh | Access log có headers, URL/query | Không capture credential; route template. |
| HTTP server instrumentation | Request headers/response body | Allowlist, tắt body capture nhạy cảm. |
| HTTP client instrumentation | Outbound token/introspection POST | Không ghi body, form, Basic auth. |
| Custom span/events | setAttribute hoặc addEvent với object | API telemetry an toàn, code review. |
| Exception reporting | Message/cause/stack | Không nhúng secrets trong lỗi. |
| DB tracing | Statement với bind parameters/raw rows | Chỉ operation/latency; tránh token/digest/PII. |
| Queue/baggage | Headers/payload propagated | Không đưa credential vào trace context. |
| Collector | Transform, queued OTLP data | Redaction bổ sung, TLS, auth và retention. |
| APM backend | Search, export, alert payload | RBAC, audit, hạn chế chia sẻ dữ liệu. |

### 4.2. URL query không được thành span name

Không an toàn:

~~~text
GET /oauth/callback?code=<AUTH_CODE>&state=<STATE>
GET /download?access_token=<AT>
POST /oauth2/token?client_secret=<SECRET>
~~~

An toàn hơn:

~~~text
span.name = "GET /oauth/callback"
http.route = "/oauth/callback"
http.request.method = "GET"
http.response.status_code = 302
~~~

Một query có thể chứa PII dù không chứa credential. **Không thu full URL/query chỉ để thuận tiện tìm trace.**

## 5. Span không an toàn và span an toàn hơn

### 5.1. Mẫu không an toàn (toàn bộ token là placeholder giả)

~~~json
{
  "name": "POST /oauth2/introspect",
  "attributes": {
    "http.request.header.authorization": ["Basic <RS_SECRET_GIA_LAP>"],
    "http.request.body": "token=<AT_GIA_LAP>&token_type_hint=access_token",
    "http.response.body": "active=true,sub=user-42,scope=orders:read",
    "exception.message": "debug bearer=<AT_GIA_LAP>"
  }
}
~~~

Có ít nhất bốn vấn đề: lộ credential RS, access token, metadata chủ thể/quyền và bản sao token trong exception.

### 5.2. Mẫu tối thiểu hóa dữ liệu

~~~json
{
  "name": "POST /oauth2/introspect",
  "attributes": {
    "http.request.method": "POST",
    "http.route": "/oauth2/introspect",
    "http.response.status_code": 200,
    "server.address": "auth.example.test",
    "security.token_check.outcome": "active",
    "security.token_check.latency_bucket": "10-50ms",
    "security.resource": "orders-api"
  }
}
~~~

Các trường **security.*** là custom attributes minh họa, không phải semantic convention bắt buộc. Chúng giúp quan sát latency và outcome mà không đưa credential hoặc response body vào span.

**Outcome active không thay kiểm tra RS về audience, scope và quyền object.** Ngay cả tên resource/client/tenant cũng cần được đánh giá privacy theo từng tổ chức.

### 5.3. Ghi reason class, không ghi payload

Không an toàn:

~~~text
auth.request = {token:"<AT>", client_secret:"<SECRET>"}
auth.response = {active:true, sub:"user-42", aud:["orders-api"]}
~~~

An toàn hơn:

~~~text
auth.decision = "deny"
auth.reason_class = "wrong_audience"
auth.dependency = "authorization_server"
auth.latency_bucket = "0-25ms"
~~~

Có thể phân biệt wrong_audience, expired, revoked, insufficient_scope, policy_denied và dependency_unavailable để chẩn đoán. Không mở rộng reason detail ra API công khai khiến kẻ tấn công dễ dò token.

## 6. Các endpoint OAuth cần bảo vệ khỏi capture

### 6.1. Token endpoint và refresh grant

Một confidential Client có thể gửi:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <CLIENT_SECRET_GIA_LAP>
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=<RT_CU_GIA_LAP>
~~~

Response có thể gồm:

~~~json
{
  "access_token": "<AT_MOI_GIA_LAP>",
  "token_type": "Bearer",
  "expires_in": 600,
  "refresh_token": "<RT_MOI_GIA_LAP>"
}
~~~

Trace capture headers, request body và response body có thể **đồng thời làm lộ client secret, refresh token cũ, access token mới và refresh token mới**. Refresh token rotation không xóa bản sao RT mới đã nằm trong trace.

Cần tắt capture body/header tại token endpoint và cả HTTP client gọi endpoint; chỉ ghi grant type, duration, status và error code đã chuẩn hóa. Khi refresh timeout sau khi gửi request, không tự retry RT cũ nếu AS có thể đã tiêu thụ nó trong quá trình rotation.

### 6.2. Introspection theo RFC 7662

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <RS_CREDENTIAL_GIA_LAP>
Content-Type: application/x-www-form-urlencoded

token=<OPAQUE_TOKEN_GIA_LAP>&token_type_hint=access_token
~~~

Ở đây có **hai credential riêng biệt**: raw access token của Client và credential của RS để xác thực với AS. Nếu body và header bị capture, cả hai lộ.

Response hợp lệ có thể là:

~~~json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["orders-api"],
  "sub": "user-42",
  "exp": 1893492600
}
~~~

Introspection response có metadata chủ thể/quyền nhạy cảm; telemetry thường chỉ cần outcome và latency. **active là Boolean bắt buộc; HTTP 200 không tự chứng minh token active**.

### 6.3. Authorization callback, token exchange và DPoP

~~~text
GET /oauth/callback?code=<CODE_GIA_LAP>&state=<STATE_GIA_LAP>
~~~

Nếu span lưu full URL, authorization code xuất hiện. PKCE ràng buộc code exchange nhưng không cho phép log code hoặc code_verifier.

Cũng cần kiểm tra:

- **RFC 7009 revocation:** body có token cần thu hồi.
- **RFC 8693 token exchange:** body có subject_token/actor_token.
- **Client credentials:** Basic header, Client assertion.
- **RFC 9449 DPoP:** header proof JWT nhạy cảm.
- **BFF/session:** Cookie, Set-Cookie và CSRF token.
- **OIDC:** ID token và metadata danh tính.

Cập nhật chính sách telemetry khi thêm grant, endpoint, middleware hoặc auto-instrumentation mới.

### 6.4. Phân loại lỗi thay vì in nguyên request

| Tín hiệu | Ghi trong trace | Không ghi |
|---|---|---|
| Token endpoint invalid_client | error_class=invalid_client | Client secret. |
| Token endpoint invalid_grant | error_class=invalid_grant | Refresh token/code. |
| Introspection active=false | token_check=inactive | Form token. |
| RS 401 invalid_token | auth_reason=invalid_token | Bearer header. |
| RS 403 insufficient_scope | auth_reason=insufficient_scope | Profile user/grant. |
| AS introspection 401 vì RS credential sai | dependency=rs_auth_failure | RS credential. |
| AS timeout/5xx | dependency=unverifiable | Exception chứa payload thô. |

**Lỗi AS không xác minh được token khác với token inactive.** RS phải fail closed nếu không có cache tin cậy còn hạn; một lỗi phụ thuộc như HTTP 503 thường phù hợp.

## 7. Token có thể tồn tại trong nhiều bản sao tracing

~~~mermaid
flowchart LR
    A["App / Instrumentation"] --> SDK["Tracing SDK"]
    SDK --> B["Buffer / Batch"]
    B --> C["OTel Collector / Agent"]
    C --> Q["Exporter / Retry Queue"]
    Q --> P["APM Storage / Search"]
    P --> U["Operators / Integrations"]
    C --> D["Disk spool nếu cấu hình"]
~~~

Các vị trí có thể chứa bản sao span:

- SDK memory, process crash dump.
- Collector/tail-sampling buffer.
- Persistent queues, disk spool, message broker.
- APM primary indexes, caches, replicas, archives.
- SIEM, ticket, email/chat alert, webhook và external integrations.
- Backup, snapshot và logs liên kết trace ID.

**Xóa span trên UI không chứng minh đã xóa mọi bản sao**. Incident response phải liệt kê luồng xuất, retention và khả năng purge thực tế.

### 7.1. Collector là lớp thứ hai

Collector có thể drop sensitive attributes, sanitize exceptions, giới hạn field và phân vùng tenant. Nhưng token đã có thể nằm trong SDK buffer hoặc đi qua exporter khác **trước collector**.

Phòng vệ nhiều lớp:

1. Không tạo span chứa secret tại nguồn.
2. Tắt HTTP header/body capture nhạy cảm trong ứng dụng và agent.
3. Lọc bổ sung tại SDK/collector.
4. Dùng TLS, authentication và queue encryption/retention.
5. Giới hạn quyền truy cập APM, export và dashboard.
6. Kiểm thử dữ liệu thực ở đầu ra các lớp được phép.

### 7.2. Sampling, TTL và encryption không thay redaction

| Cơ chế | Hữu ích | Giới hạn |
|---|---|---|
| Head sampling | Giảm số trace. | Trace được giữ vẫn có token. |
| Tail sampling | Giữ trace lỗi/chậm. | Có thể buffer dữ liệu trước khi drop. |
| Short retention | Giảm thời gian lưu. | Attacker có thể đọc token ngay sau capture. |
| Encryption at rest | Bảo vệ ổ đĩa/backup. | User có quyền APM vẫn đọc được span. |
| TLS OTLP | Bảo vệ đường truyền. | Không ngăn capture tại nguồn. |
| UI masking | Giảm hiển thị thông thường. | API/export và bản sao khác có thể còn. |

**Không chấp nhận capture Authorization chỉ vì sampling thấp.** Ở quy mô lớn, một tỷ lệ nhỏ vẫn tạo ra nhiều bản sao credential.

## 8. Telemetry theo allowlist, không theo raw payload

### 8.1. Dữ liệu phù hợp hơn cho trace

| Mục tiêu | Trường gợi ý theo policy | Tránh |
|---|---|---|
| HTTP | Method, route template, status, duration. | Full URL/query/header/body. |
| Introspection | Outcome, latency bucket, dependency status. | Token/RS credential, nguyên response. |
| Token issuance | Grant type, error class, duration. | AT/RT/client secret. |
| API authorization | Reason class, policy version. | Subject/profile và Bearer token. |
| Cache | Hit/miss, TTL bucket. | Raw token key. |
| Database | Query category, duration. | Bind parameters, token digest, PII. |
| Exception | Stable code/type. | Message gắn request/response thô. |

Với client_id, tenant, scope hoặc audience, phải xem xét nhu cầu observability và chính sách privacy; **không tự mặc định chúng luôn công khai**.

### 8.2. Mã giả tạo span an toàn

~~~text
introspectWithTrace(rawToken, rsCredential):
    span = startSpan("POST /oauth2/introspect")
    span.setAttribute("http.route", "/oauth2/introspect")
    span.setAttribute("http.request.method", "POST")

    result = trustedIntrospectionCall(rawToken, rsCredential)

    span.setAttribute("http.response.status_code", result.httpStatus)
    span.setAttribute("security.outcome", classify(result))
    span.end()
    return result
~~~

Không setAttribute với rawToken, rsCredential, form body, response JSON hoặc exception message chứa token.

### 8.3. TypeScript wrapper với dữ liệu có kiểu rõ

~~~typescript
type SafeOutcome =
  "active" | "inactive" | "unverifiable" | "invalid_client" | "invalid_grant";

type SafeAuthTelemetry = {
  route: "/oauth2/token" | "/oauth2/introspect";
  statusCode: number;
  outcome: SafeOutcome;
  latencyBucket: "0-25ms" | "25-100ms" | "100ms+";
};

type Span = {
  setAttribute(name: string, value: string | number | boolean): void;
  end(): void;
};

function recordSafeAuthSpan(span: Span, info: SafeAuthTelemetry): void {
  span.setAttribute("http.route", info.route);
  span.setAttribute("http.response.status_code", info.statusCode);
  span.setAttribute("security.outcome", info.outcome);
  span.setAttribute("security.latency_bucket", info.latencyBucket);
  span.end();
}
~~~

Hàm này không nhận token, body hoặc headers. **TypeScript type không chặn một auto-instrumentation khác** ghi raw HTTP data; phải kiểm tra cấu hình và output thực tế.

### 8.4. Quy tắc phòng vệ theo thứ tự

1. **Không capture** headers/body/form nhạy cảm.
2. **Không tạo** custom events có secret.
3. **Allowlist** thuộc tính và enum outcome.
4. **Sanitize** ở SDK/collector như defense in depth.
5. **Giới hạn** quyền, retention và dữ liệu gửi vendor.
6. **Test** trace thực, không chỉ kiểm tra file cấu hình.

Keyword/regex có thể bỏ sót Base64 Basic, URL-encoded form, JSON lồng nhau hoặc error được format tùy ý. **Không tin regex sẽ cứu toàn bộ dữ liệu đã bị capture.**

## 9. Kiểm soát HTTP auto-instrumentation và log tương quan

### 9.1. Header phải có chính sách explicit

Không capture nguyên văn:

~~~text
Authorization
Proxy-Authorization
Cookie
Set-Cookie
DPoP
X-API-Key
X-Auth-Token
X-Session-Token
~~~

Cần kiểm kê cả header riêng của doanh nghiệp; đây không phải danh sách đầy đủ.

### 9.2. Form body và các kiểu encode

~~~text
grant_type=refresh_token&refresh_token=<RT>
token=<OPAQUE_AT>&token_type_hint=access_token
client_id=billing-worker&client_secret=<SECRET>
subject_token=<AT>&requested_token_type=<TYPE>
~~~

Không tắt capture chỉ ở HTTP server; **outgoing HTTP client** tại gateway/RS/BFF cũng có nguy cơ. Khi lỗi 4xx/5xx, không tự bật body capture để debug production.

### 9.3. URL query, DB, GraphQL và gRPC

- Dùng HTTP route template, không full URL/query trong span name.
- DB tracing có thể lộ bind parameters gồm token digest, subject hoặc metadata.
- GraphQL variables có thể chứa PII/token do thiết kế ứng dụng.
- gRPC metadata có thể chứa Authorization, như HTTP headers.
- WebSocket handshake có thể chứa session credential.
- Queue propagation/baggage có thể mang credential tới downstream.
- Exception logging có thể serialize nguyên request object.

**Áp dụng chính sách theo dữ liệu nhạy cảm trên mọi protocol, không chỉ REST.**

## 10. Xem APM backend như một kho dữ liệu có rủi ro bảo mật

Ngay cả khi tracing được thiết kế tốt, vẫn cần dự phòng lỗi cấu hình hoặc một custom span vô tình gửi dữ liệu nhạy cảm.

### 10.1. Phân quyền truy cập và xuất dữ liệu

- Phân quyền theo team, role, environment và tenant nếu nền tảng hỗ trợ.
- Production traces không mặc định mở cho mọi developer, contractor hoặc vendor.
- Giới hạn API token của APM, quyền export/bulk download, public share link.
- SSO/MFA cho quản trị, theo dõi truy vấn và thay đổi policy.
- Hạn chế alert/webhook có thể gửi toàn span sang email, ticket hoặc chat.
- Đánh giá data residency, nhà thầu xử lý dữ liệu, retention và khả năng xóa.
- Tách production/staging và kiểm tra không gửi telemetry nhầm endpoint.

**Hiding field trong UI không đủ nếu raw API/export vẫn trả giá trị**. Phải ưu tiên ngăn capture và có quyền truy cập phù hợp ở tầng storage.

### 10.2. Bảo vệ đường truyền và bản sao lưu

- TLS và authentication trên đường ứng dụng → collector → APM.
- Encryption at rest cho trace storage, persistent queue và backup.
- Egress allowlist, endpoint/collector cấu hình từ nguồn tin cậy.
- Kiểm soát quyền xem queue, crash dump và disk spool.
- Retention hữu hạn theo mục đích, xóa/đóng vòng đời dữ liệu sau đó.
- Audit những người hoặc service đã truy xuất trace.

Những control này **giảm rủi ro đọc trái phép**, nhưng không biến một Bearer token đã được ghi vào trace thành dữ liệu an toàn.

### 10.3. Không dùng traceparent/tracestate làm chứng cứ xác thực

Trace ID chỉ phục vụ correlation, **không chứng minh user đã xác thực hay được cấp quyền**. Không chấp nhận trace ID như session token, không để Client tự điền scope/subject qua baggage rồi coi là identity.

Khi nhận trace context từ ngoài, hãy coi custom baggage/tracestate là dữ liệu chưa đáng tin; service nào cần authorization phải dùng token/session/identity context được kiểm chứng riêng.

## 11. Kịch bản rò trace liên quan expiration, revocation và cache

### 11.1. Token bị lộ khi còn active

Giả sử:

~~~text
10:00  AS cấp Token A, aud=orders-api, scope=orders:read, exp=10:10.
10:03  Gateway trace ghi Bearer Token A.
10:04  Người có quyền xem trace trái mục đích đọc Token A.
10:05  Attacker thử gọi orders-api bằng Token A.
10:06  AS thu hồi Token A sau khi phát hiện.
10:10  Token A hết hạn dự kiến dù chưa cleanup record.
~~~

Nếu Token A là Bearer và còn active, attacker có thể thử replay tại orders-api. **Audience restriction** chặn token orders-api khi trình sang payments-api, nhưng không đủ chặn same-audience replay.

### 11.2. RS phải kiểm tra các thuộc tính độc lập

~~~text
trustedIntrospection.active == true
AND expectedResourceServerIsInAudience
AND endpointRequiredScopesSatisfied
AND expiryAndRevocationPolicySatisfied
AND senderConstraintProofValidIfRequired
AND subjectTenantObjectAuthorizationGranted
~~~

Không coi một token hợp lệ là được quyền đọc mọi đơn hàng. **Trace không được trở thành cơ sở cấp quyền**; trace chỉ ghi các kết quả quan sát cần thiết.

### 11.3. Introspection cache làm tăng cửa sổ sau thu hồi

Giả sử RS cache active trong 30 giây. AS thu hồi sau 5 giây. RS có thể còn chấp nhận trong khoảng 25 giây tới, nếu không có invalidation sớm.

~~~text
remainingLifetime = max(0, exp - nowUnixSeconds)
positiveCacheTTL = min(configuredMaximumTTL, remainingLifetime)
~~~

TTL phải không quá expiration khi có exp. Nếu AS không cung cấp exp, RS phải dùng TTL hữu hạn theo hợp đồng. Không giữ cache stale vô hạn vì AS lỗi.

### 11.4. Khi AS hoặc introspection credential bị lỗi

Phân biệt ba trường hợp:

| Tình huống | Ý nghĩa | Quyết định RS |
|---|---|---|
| HTTP 200, active=false | AS cho biết token inactive. | Thường từ chối bằng 401 invalid_token. |
| HTTP 401 từ AS vì credential RS sai | RS không được xác thực/ủy quyền introspection. | Không có kết luận token; fail closed khi thiếu cache hợp lệ. |
| AS timeout, 429 hoặc 5xx | Chưa xác minh được. | Dùng cache hợp lệ theo policy, nếu không có trả lỗi phụ thuộc như 503. |

**Telemetry phải phân biệt inactive với unverifiable** mà không in nguyên request form. Một lỗi 401 từ AS introspection **không chứng minh access token Client bị thu hồi**.

### 11.5. Sender-constrained token không miễn rủi ro trace leakage

Nếu Token A là DPoP-bound hoặc mTLS-bound, một token string bị lộ đơn lẻ có thể khó dùng hơn khi attacker thiếu khóa/chứng chỉ phù hợp.

Tuy nhiên:

- DPoP proof trong trace có thể bị replay khi RS thiếu kiểm tra jti/thời gian/nonce theo profile.
- Nếu private key bị lộ qua diagnostic hoặc attacker điều khiển môi trường ký, sender binding suy yếu.
- mTLS client certificate header do proxy gán cần tính toàn vẹn, không tin header spoofed.
- Scope, audience và object authorization vẫn phải thực thi.
- Token/refresh token/PII lộ ra trace vẫn là sự cố bảo mật, dù access token bị sender-bound.

## 12. Nhận diện token leakage bằng kiểm thử an toàn

### 12.1. Canary credential phải là dữ liệu giả, không có quyền

Không nên đưa secret production vào test chỉ để xem nó có xuất hiện trong trace. Thay vào đó dùng **chuỗi canary không được AS công nhận**, khác biệt rõ và có thể tìm kiếm:

~~~text
CANARY_ACCESS_TOKEN_NOT_VALID_6d74bca8
CANARY_REFRESH_TOKEN_NOT_VALID_84a2db19
CANARY_CLIENT_SECRET_NOT_VALID_f7b01e53
CANARY_SESSION_COOKIE_NOT_VALID_1ea82f94
~~~

Các chuỗi trên **không phải credential thật và không có quyền truy cập**. Test nên chạy ở môi trường kiểm soát, gắn trace ID, có thời gian bắt đầu/kết thúc và quyền đọc telemetry được cấp phép.

**Không sử dụng canary giả như một Bearer token thực để đo các luồng cấp quyền thành công**. Một số điểm tracing chỉ xảy ra sau authorization thành công; nên dùng mock/test integration có dữ liệu giả hoặc môi trường staging với token test hạn chế và đã được phê duyệt.

### 12.2. Kiểm tra từng đường capture

1. Gửi request API với canary trong Authorization header giả, nếu environment thử nghiệm cho phép.
2. Gửi request đến mock introspection endpoint với form token canary và credential RS canary.
3. Mô phỏng refresh grant tới mock token endpoint với form canary.
4. Mô phỏng error paths: invalid_grant, invalid_client, timeout, 5xx, exception.
5. Gửi callback code/state canary và kiểm tra route span.
6. Kiểm tra baggage/context propagation ở các service downstream.
7. Xem output **trước collector**, sau processor và trên APM ở nơi được phép.
8. Tìm canary trong span attrs/events/logs, persistent queues/alert payload nếu phù hợp.
9. Đảm bảo test không chứa credential hoặc dữ liệu khách hàng thật.
10. Lưu bằng chứng test đã giảm nhạy cảm cùng cấu hình/phiên bản instrumentation.

### 12.3. Kịch bản redaction âm tính và dương tính

Một test tốt không chỉ xác nhận token bị chặn mà còn xác nhận dữ liệu quan sát hợp lệ được giữ lại.

~~~text
Input:
    Authorization: Bearer CANARY_ACCESS_TOKEN_NOT_VALID_6d74bca8
    Path: /orders/123
    Response: 401
Expected span:
    name = "GET /orders/{id}"
    http.response.status_code = 401
    auth.reason_class = "invalid_token"
    no span attribute/event/log contains "CANARY_ACCESS_TOKEN"
~~~

Với URL callback chứa code canary, expected span chỉ có route template, không có query. Với exception, expected chỉ có error code/type an toàn, không serialize request payload.

### 12.4. Độ phủ test phải bao gồm production-like configuration

| Thay đổi | Cần chạy regression |
|---|---|
| Nâng phiên bản OTel SDK/agent. | Có thu header/body thêm theo cấu hình mới không? |
| Bật HTTP debug/tracing nâng cao. | Có phát request/response payload không? |
| Thay API Gateway/proxy/service mesh. | Access log hoặc header capture có thay đổi không? |
| Thêm OAuth grant/endpoint. | Body có credential loại mới không? |
| Thay Collector processor/exporter. | Redaction trước export có còn đúng không? |
| Bật tail sampling/persistent queue. | Dữ liệu bị drop có được lưu tạm không? |
| Thêm third-party APM integration. | Có phát tán raw span sang vendor khác không? |
| Thay exception middleware. | Có ghi URL/headers/body vào error message không? |

**Không chỉ kiểm thử dashboard cuối cùng**. Một Collector có thể drop ở tuyến APM nhưng vẫn giữ bản sao tại queue hoặc export sang một đích khác.

## 13. Quy trình ứng phó khi phát hiện raw token trong trace

### 13.1. Mục tiêu

Có ba dòng công việc phải chạy phối hợp:

1. **Ngăn rò rỉ tiếp diễn** ở code/instrumentation/pipeline.
2. **Giảm khả năng lạm dụng credential đã bị lộ** bằng revoke/rotate theo rủi ro.
3. **Khoanh vùng và xử lý bản sao telemetry**, đồng thời lưu chứng cứ điều tra phù hợp.

Không chỉ xóa attribute rồi coi incident hoàn tất: token có thể đã được đọc/export, trong khi Client secret/refresh token vẫn còn dùng được.

### 13.2. Runbook từng bước

1. **Xác nhận và phân loại:** đó là access token, refresh token, Client secret, RS introspection credential, code/PKCE, private key hay PII? Không copy raw giá trị vào ticket/chat.
2. **Ghi thời điểm và pipeline:** service, environment, trace/span ID, instrumentation version, collector/exporters và APM destination.
3. **Ngắt nguồn capture:** tắt debug/header/body capture, sửa custom span, cấu hình lại agent; ưu tiên cách không cần in lại token.
4. **Hạn chế quyền xem/export** liên quan đến trace bị lộ, bảo vệ evidence, phối hợp Security Operations.
5. **Xác định khoảng thời gian rò rỉ** từ khi instrumentation bắt đầu capture đến khi được xác minh đã dừng, không chỉ lúc phát hiện.
6. **Đánh giá credential còn hoạt động:** AS token lifetime, active/revoked, scope/audience, Client/grant, session và sender constraint.
7. **Thu hồi/xoay phù hợp:** access token, refresh token family, Client secret, RS credential và key nếu có dấu hiệu compromise.
8. **Đánh giá token đã cấp:** sau client secret leak, attacker có thể đã xin access token khác; đổi secret không tự revoke chúng.
9. **Đánh giá cache:** cửa sổ chấp nhận token revoked tại gateway/RS; dùng invalidation nếu được thiết kế và đo lag thực.
10. **Khoanh vùng bản sao:** APM primary, queue, archive, alert, SIEM, vendor, backup; dùng quy trình purge/retention được hỗ trợ.
11. **Audit truy cập:** tài khoản nào có thể đọc/download/export, có dấu hiệu sử dụng credential bất thường không.
12. **Regression test:** xác nhận canary không còn xuất hiện ở mọi tuyến export và quyền API vẫn fail closed.
13. **Hậu kiểm:** owner, root cause, control gap, SLO, thay đổi mặc định instrumentation và deadline remediation.

### 13.3. Xử lý bằng chứng mà không lan truyền secret thêm lần nữa

Trong incident report nên ghi:

~~~text
incident_id      = INC-TRACING-042
service          = orders-api
environment      = production
span_id          = <internal-span-id>
asset_type       = opaque_access_token
exposure_window  = <start>..<end>
credential_state = revoked_or_under_investigation
collector_route  = telemetry-prod
remediation      = disable_header_capture
evidence_ref     = <restricted-evidence-reference>
~~~

**Không chèn raw Bearer token, refresh token hay Client secret vào report**, dù report được đánh dấu nội bộ. Dùng định danh nội bộ và liên kết chứng cứ hạn quyền.

### 13.4. Xử lý dữ liệu đã lưu và backup

Việc xóa cần tuân thủ chức năng của APM/collector/vendor, retention, backup và yêu cầu pháp lý. Nếu không thể purge tức thời mọi bản sao, phải **vô hiệu credential có nguy cơ khi phù hợp**, hạn quyền đọc, ghi nhận thời hạn tồn tại còn lại và theo dõi khả năng lạm dụng.

Một token expired có thể không còn được RS chấp nhận, nhưng **PII, refresh token hoặc Client secret** trong cùng trace có thể còn rủi ro. Đánh giá từng loại tài sản, không chỉ dựa vào exp của access token.

### 13.5. Ưu tiên khắc phục theo tài sản lộ

| Tài sản lộ | Phản ứng kỹ thuật quan trọng |
|---|---|
| Access token Bearer | Revoke token/grant khi cần; theo dõi API use, cache lag. |
| Refresh token | Revoke/rotate family/grant, hạn nguy cơ cấp token tương lai. |
| Confidential Client secret | Disable/rotate secret, rà soát token đã phát hành trong cửa sổ lộ. |
| RS introspection credential | Rotate, giới hạn caller rights, điều tra introspection abuse. |
| DPoP/mTLS private key | Rotate/rebind keys, revoke affected tokens, kiểm tra sender binding. |
| Session cookie | Invalidate sessions có nguy cơ, cải thiện cookie handling. |
| PII/Business data | Thực hiện quy trình bảo vệ dữ liệu và thông báo theo nghĩa vụ áp dụng. |

**Không mặc định cùng một thao tác thu hồi phù hợp mọi loại credential.** Ví dụ đổi Client secret không xóa refresh token bị lộ, còn refresh token rotation không tự xóa dữ liệu riêng tư trong APM.

## 14. Case study: gateway gửi Bearer token vào APM

### 14.1. Bối cảnh

Một hệ thống gồm:

- Client shopping-web gọi orders-api.
- AS auth.example.test phát opaque Bearer access token 10 phút.
- Token audience orders-api, scope orders:read.
- RS xác minh bằng RFC 7662 introspection, cache positive response tối đa 15 giây.
- Gateway vừa bật tùy chọn capture request headers để chẩn đoán lỗi.
- APM được nhiều nhóm đọc qua giao diện và API search.

**Các thông số chỉ phục vụ học tập**, không phải cấu hình bắt buộc của OAuth.

### 14.2. Dòng thời gian

| Thời điểm | Sự kiện | Rủi ro |
|---|---|---|
| 10:00 | AS phát Token A. | Token active, có quyền đọc đơn. |
| 10:01 | Gateway capture Authorization: Bearer A vào span. | APM nhận một bản sao Bearer token. |
| 10:02 | Người có quyền APM ngoài nhu cầu đọc span. | Token có thể bị sao chép. |
| 10:03 | Attacker thử dùng Token A tại orders-api. | Same-audience replay có thể xảy ra. |
| 10:04 | Security phát hiện capture. | Ngăn tiếp tục ghi header. |
| 10:05 | AS revoke Token A. | RS có thể đang cache active cũ. |
| 10:05:15 | RS cache tối đa 15 giây đã hết nếu không được nạp lại. | RS hỏi AS và từ chối nếu state đã được cập nhật. |
| 10:10 | Token hết hạn tự nhiên nếu trước đó chưa revoke. | Replay token cũ bị chặn bởi expiry. |

**Không kết luận chính xác độ trễ thu hồi chỉ từ TTL**. Phải tính thời điểm cache gần nhất, AS cache, replica và các request đã vượt kiểm tra trước khi revoke.

### 14.3. Những phép thử phải từ chối

**Sai audience:**

~~~text
Token A: aud=orders-api
Request: GET /payments/456
Expected: payments-api từ chối Token A
~~~

**Thiếu scope:**

~~~text
Token A: scope=orders:read
Request: POST /orders/123/cancel
Expected: 403 insufficient_scope nếu chỉ thiếu scope
~~~

**Đã thu hồi:**

~~~text
Token A: revoked_at được AS ghi nhận
Request: GET /orders/123
Expected: RS từ chối sau cửa sổ cache/SLO
~~~

**Không có sender proof trong API yêu cầu sender constraint:**

~~~text
Token A: DPoP-bound
Request: không có DPoP proof hợp lệ
Expected: RS từ chối
~~~

### 14.4. Hậu kiểm cho case study

- Mặc định gateway **không capture Authorization/Cookie/DPoP**.
- Trace chỉ có route, status, error class và latency.
- APM production được phân quyền, không có public share/export rộng.
- Vendor/backup/queue được kiểm tra về bản sao dữ liệu.
- Security có playbook revoke và kiểm thử độ trễ introspection.
- CI có canary test chống tái xuất hiện secret khi nâng agent/version.

## 15. Case study: token endpoint response bị ghi trong exception

Một BFF sử dụng refresh token rotation. Khi AS trả 200, thư viện xử lý response nhưng một bước persist session thất bại và middleware tạo exception:

~~~text
Error: persist refresh bundle failed
debug_response = {
  access_token: "<AT_MOI_GIA_LAP>",
  refresh_token: "<RT_MOI_GIA_LAP>"
}
~~~

Nếu tracing SDK ghi message, **AT mới và RT mới** có thể bị export. Ngay cả khi Client giữ AT/RT trong secret manager, middleware exception đã nhân bản chúng sang APM.

### 15.1. Biện pháp phòng ngừa

1. Exception chỉ có stable code như token_bundle_persist_failure và correlation ID.
2. Không serialize token bundle để debug; masked object ở SDK không đủ nếu exception khác vẫn chứa payload.
3. Xử lý trạng thái refresh rotation không rõ khi AS đã cấp RT mới nhưng Client chưa persist.
4. Theo dõi error bằng outcome/latency/generation, không bằng giá trị credential.
5. Test các nhánh lỗi sau issuance, persist failure, retries và process crash.

### 15.2. Phân tích hậu quả

Nếu Client secret hoặc refresh token bị lộ cùng access token, incident nghiêm trọng hơn rò AT ngắn hạn. **RT mới có thể tiếp tục cấp AT sau khi AT cũ hết hạn**, tùy chính sách AS. Cần cân nhắc revoke grant/family và yêu cầu ủy quyền lại.

### 15.3. Quan sát vận hành sau sửa

Một safe event có thể là:

~~~json
{
  "event": "oauth_refresh_persist_failure",
  "client_class": "confidential_bff",
  "grant_type": "refresh_token",
  "session_generation_bucket": "rotated",
  "error_class": "storage_unavailable",
  "retry_policy": "recovery_required"
}
~~~

Event không chứa session ID thô, subject, token hoặc HTTP payload. Những field custom như session_generation_bucket phải được thiết kế và kiểm soát cardinality/privacy phù hợp.

## 16. Ma trận kiểm thử chống rò rỉ trong trace

Ma trận dưới đây cần được thực hiện bằng **canary giả, token test được phê duyệt hoặc mock**, tuyệt đối không dùng secret production để thử capture.

| ID | Tình huống | Kết quả cần đạt |
|---|---|---|
| T01 | Gateway nhận Authorization: Bearer CANARY. | Raw canary không xuất hiện trong span, event, log hoặc APM export. |
| T02 | HTTP client RS gọi introspection với form token CANARY. | Không capture form token, Basic RS credential. |
| T03 | HTTP server AS nhận introspection. | Chỉ ghi route, duration, outcome; không ghi body. |
| T04 | Confidential Client gọi token endpoint với Basic auth giả. | Không ghi Authorization header hoặc giá trị Base64. |
| T05 | Refresh grant gửi RT cũ. | RT không xuất hiện trong span, exception hoặc logging. |
| T06 | AS cấp AT và RT mới trong response. | Không ghi token response payload. |
| T07 | Token endpoint trả invalid_grant. | Ghi error class; không serialize request. |
| T08 | Introspection trả active:false HTTP 200. | Outcome inactive, không coi token active vì HTTP status. |
| T09 | AS timeout hoặc 503 trong introspection. | Outcome unverifiable; RS không fail open. |
| T10 | AS trả 401 vì credential RS sai. | Ghi rs_auth_failure; không kết luận Bearer token bị revoked. |
| T11 | RS trả 401 invalid_token. | Ghi error class, không ghi Bearer value. |
| T12 | RS trả 403 insufficient_scope. | Ghi reason class, không ghi full subject/grant. |
| T13 | OAuth callback chứa query code/state canary. | Span name là route template; không có full query. |
| T14 | Token exchange gửi subject_token. | Không capture request body/token. |
| T15 | Revocation endpoint nhận token. | Không capture body chứa token cần revoke. |
| T16 | DPoP-bound API request có DPoP proof giả. | Không ghi proof JWT trong span/header logs. |
| T17 | Cookie và Set-Cookie trong request/response. | Không capture session values. |
| T18 | Exception chứa HTTP payload trong cause. | Instrumentation không ghi secret; kiểm tra event và linked logs. |
| T19 | Service A propagate baggage sang B. | Không truyền secret/PII ngoài allowlist được phê duyệt. |
| T20 | Database query có token digest/bind parameter. | Trace không có digest và bind values nhạy cảm. |
| T21 | GraphQL request có PII trong variables. | Không capture variables nguyên vẹn. |
| T22 | gRPC metadata chứa Authorization. | Interceptor không ghi metadata nhạy cảm. |
| T23 | Auto-instrumentation agent được nâng phiên bản. | Cấu hình capture không rộng thêm trái ý muốn. |
| T24 | Bật debug mode trong staging. | Không làm xuất hiện credential ở APM. |
| T25 | Tail sampler drop một trace. | Không có credential được giữ trong đường spool/export sai; test theo khả năng hạ tầng. |
| T26 | Collector có nhiều exporter. | Tất cả đích đều tuân thủ privacy/redaction; không chỉ APM chính. |
| T27 | APM alert gửi webhook/ticket. | Alert payload không mang raw span/credential. |
| T28 | User APM không được phép export production trace. | RBAC/API ngăn export. |
| T29 | Rò token A, audience orders-api, thử payments-api. | Payments-api từ chối vì wrong audience. |
| T30 | Rò Token A, thử orders-api khi active. | Threat model nhận diện nguy cơ same-audience replay; có biện pháp phù hợp. |
| T31 | Token A revoked nhưng RS cache active cũ. | Chặn theo TTL/invalidation SLO đã thiết kế. |
| T32 | Cache active vượt expiration của token. | RS từ chối sau exp, không kéo dài vì cache. |
| T33 | DPoP-bound token thiếu hoặc sai sender proof. | RS từ chối theo RFC 9449. |
| T34 | Credential introspection RS bị rotate mà một node chưa cập nhật. | Node fail closed, không bỏ qua introspection. |
| T35 | Xóa một trace từ APM UI. | Quy trình xác định các bản sao còn ở queue/export/backup, không tuyên bố xóa toàn bộ khi chưa xác minh. |
| T36 | Mô phỏng incident chứa canary. | Runbook hoạt động, xác định owner và các tuyến rò, không mở rộng bản sao canary. |

### 16.1. Cách kiểm tra tính đầy đủ của redaction

Một quy trình test đơn giản:

~~~text
1. Sinh canary vô hại, có prefix dễ nhận diện.
2. Chạy request kiểm soát tại staging/mock, ghi trace_id.
3. Truy vấn chính trace_id ở các backend được phép.
4. Đối chiếu mọi span attributes, events, links, exceptions.
5. Kiểm tra linked logs, alerts, exporter output nếu có quyền.
6. PASS khi không có giá trị canary nhạy cảm; các trường route/status/latency vẫn hiện.
7. Lưu bằng chứng đã redacted và version cấu hình.
~~~

**Test không nên tạo credential thật có khả năng dùng lại.** Nếu có điều kiện yêu cầu end-to-end với token test hợp lệ, phải dùng môi trường/phạm vi quyền hạn chế được phê duyệt, không đưa token test vào báo cáo.

### 16.2. Cần test các nhánh lỗi lẫn nhánh thành công

Token thường lộ trong các tình huống:

- Token endpoint request timeout.
- 401 invalid_client hoặc invalid_grant có debug payload.
- Introspection parse JSON lỗi.
- BFF persist refresh token rotation thất bại.
- Gateway retry lỗi upstream.
- Hệ thống ghi toàn request trong exception ở HTTP 5xx.
- Sự kiện cảnh báo APM bị forward sang notification.

**Chỉ test happy path khi token được cấp thành công là chưa đủ.**

## 17. Checklist vận hành bảo vệ trace

### 17.1. Tại ứng dụng và HTTP instrumentation

- [ ] Route span dùng **template** thay full URL/query.
- [ ] Không capture Authorization, Cookie, Set-Cookie, DPoP hoặc header secret tùy chỉnh.
- [ ] Không capture body của token/introspection/revocation/token-exchange endpoints.
- [ ] Không ghi raw access token, refresh token, Client secret hay PKCE verifier trong span.
- [ ] Custom events chỉ nhận các trường thuộc allowlist.
- [ ] Exception/stack/error cause không serialize credential.
- [ ] Database tracing không xuất bind parameters chứa token/digest hoặc PII.
- [ ] Baggage và tracestate không mang secrets hay identity claim chưa được xác minh.
- [ ] HTTP client tracing được kiểm soát như HTTP server tracing.
- [ ] Agent/SDK debug mode có rào chắn và không thể vô tình bật capture production.

### 17.2. Tại collector/exporter/APM

- [ ] Collector có redaction/allowlist bổ sung, được test trên output thực.
- [ ] Không có exporter không được phép gửi raw spans ra ngoài.
- [ ] OTLP dùng TLS và authentication, endpoint được quản lý tin cậy.
- [ ] Retry queue, disk spool và backup được mã hóa, phân quyền, retention hợp lý.
- [ ] Tail sampling không bị coi là biện pháp bảo vệ credential.
- [ ] APM RBAC/SSO/MFA và quyền export/search được xem xét.
- [ ] Production/staging và tenant được phân tách theo chính sách.
- [ ] Alert/webhook/dashboard không chép nguyên credential vào ticket/chat/email.
- [ ] Có audit truy cập trace và quy trình purge/retention với vendor nếu cần.

### 17.3. Tại lớp OAuth/RS security

- [ ] Access token được bảo vệ như secret dù có định dạng opaque.
- [ ] Introspection credential của RS không chia sẻ với Client/browser.
- [ ] AS/RS kiểm tra active, audience, scope, expiry và quyền object độc lập với telemetry.
- [ ] Positive introspection cache có TTL hữu hạn, không quá expiration.
- [ ] Nếu AS không xác minh được và không có cache tin cậy còn hạn, RS fail closed.
- [ ] Có quy trình revoke access/refresh token, rotate Client/RS secrets và sender keys khi bị lộ.
- [ ] Độ trễ thu hồi qua AS cache, replica, gateway và RS được đo/kiểm thử.
- [ ] Có bài test phát hiện token sai audience và same-audience replay risk.
- [ ] Có incident runbook để đánh giá tất cả bản sao trace và credential liên quan.

## 18. Những nhầm lẫn phổ biến

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Opaque token không có payload nên log được.” | Raw Bearer handle vẫn là credential có thể replay. |
| “Trace chỉ dành cho kỹ sư, không cần phân quyền mạnh.” | APM là kho dữ liệu có thể chứa secrets/PII, cần RBAC và audit. |
| “Dùng TLS là token không lộ.” | TLS không ngăn application instrumentation ghi token. |
| “Lọc Authorization là đủ.” | Secret có thể nằm trong form body, exception, baggage hoặc DB query. |
| “Sampling 1% thì an toàn.” | Các trace được sample vẫn có raw token; tail sampler có thể buffer. |
| “Token expired nên không cần điều tra trace.” | Refresh token, Client secret và PII có thể còn nguy cơ. |
| “Client secret đổi là mọi access token cũ inactive.” | Access token có trạng thái riêng; cần revoke nếu yêu cầu. |
| “Xóa span trên APM UI là xóa toàn bộ.” | Queue, backups, alerts và exports có thể còn bản sao. |
| “Redaction tại collector bảo vệ hoàn toàn.” | Dữ liệu có thể đã nằm trong SDK buffer hoặc exporter khác. |
| “HTTP 200 introspection nghĩa token active.” | Cần kiểm tra trường active Boolean. |
| “AS timeout thì coi token active để giữ uptime.” | Phải fail closed nếu thiếu cache tin cậy còn hạn. |
| “401 từ introspection nghĩa token đã bị thu hồi.” | Có thể credential RS sai; đó là lỗi xác minh dependency. |
| “Audience chặn mọi replay.” | Không chặn Bearer replay tại đúng audience. |
| “DPoP có chữ ký nên ghi proof nguyên vào trace được.” | Proof có thể là dữ liệu nhạy cảm; cần chống replay và giữ riêng. |
| “Có masking trên UI là dữ liệu đã được làm sạch.” | Raw API/export/backend có thể vẫn giữ secrets. |
| “Exception message là dữ liệu debug vô hại.” | Exception có thể chứa token endpoint body hoặc request headers. |
| “Client ID, scope, subject luôn là dữ liệu công khai.” | Metadata có thể tiết lộ quyền hoặc PII; cần phân quyền và minimization. |
| “Chỉ cần test requests thành công.” | Nhiều rò rỉ xảy ra trên retry, timeout, 4xx/5xx, crash. |
| “Trace ID chứng minh user đã xác thực.” | Trace context chỉ để correlation, không phải authorization evidence. |
| “Security hoàn thành khi đã tắt một cờ capture.” | Cần kiểm tra mọi tuyến export, retention, incident response và regression tests. |

## 19. Câu hỏi tự kiểm tra

1. Vì sao opaque access token bị ghi vào trace vẫn có thể bị replay dù không thể decode claim?
2. Phân biệt trace, span, attribute, event, exception và baggage bằng một yêu cầu introspection.
3. Những tài sản nào bị lộ nếu trace ghi đồng thời body và Authorization header của token endpoint?
4. Vì sao RS introspection credential khác Client secret của ứng dụng xin token?
5. So sánh nguy cơ lộ access token với refresh token trong cùng trace.
6. Vì sao lọc tên Authorization không loại hết secrets?
7. Full URL của callback OAuth có thể tiết lộ gì?
8. Tail sampling có thể lưu dữ liệu ở đâu dù cuối cùng trace bị drop?
9. Tại sao source-level redaction được ưu tiên hơn collector-only redaction?
10. Một span an toàn cho introspection cần những trường quan sát nào để debug latency và lỗi?
11. Vì sao không nên truyền raw token hoặc user email trong baggage?
12. Kể tên những đường ngoài APM UI có thể giữ bản sao span đã bị xóa trên UI.
13. Vì sao RBAC và encryption at rest không thay được data minimization?
14. Điều gì xảy ra nếu một BFF ghi refresh token mới vào exception sau khi rotation?
15. Khi AS trả active=false HTTP 200, nên ghi outcome gì trong trace?
16. Khi introspection trả HTTP 401 vì credential RS sai, sao không coi Bearer token inactive?
17. Rò Token O audience orders-api; payments-api và orders-api cần kiểm tra những gì?
18. Vì sao DPoP-bound token bị lộ vẫn cần incident response?
19. Nếu RS cache active 30 giây và AS revoke sau 5 giây, cửa sổ nhận biết có thể còn bao lâu?
20. Hãy đề xuất quy trình canary test để chứng minh Authorization header không xuất hiện trong telemetry.
21. Những thay đổi SDK/agent/collector nào bắt buộc chạy regression redaction?
22. Khi thông báo sự cố, vì sao không dán raw token vào ticket dù ticket là nội bộ?
23. Nếu APM SaaS không thể xóa backup ngay, cần làm gì để giảm rủi ro credential đã lộ?
24. Hãy thiết kế safe telemetry schema cho token endpoint và introspection endpoint, phân biệt error class và dependency outage.
25. Nếu application đã redact nhưng exporter khác vẫn gửi raw span ra vendor, control nào đang thiếu?

**Ghi nhớ:** **Rò rỉ trong trace** xảy ra khi một credential hoặc metadata nhạy cảm vượt khỏi phạm vi xử lý OAuth ban đầu và được sao chép vào span, event, exception, baggage, log, collector, queue hoặc APM. **Opaque access token vẫn là Bearer credential**; việc không đọc được payload không ngăn replay. Phòng vệ hiệu quả là **không capture secret tại nguồn, chỉ ghi dữ liệu quan sát cần thiết, redaction nhiều lớp, bảo vệ pipeline/APM và kiểm thử canary**. Khi đã lộ, phải **ngăn tiếp tục ghi, đánh giá mọi bản sao, revoke/rotate đúng loại credential, đo revocation lag và kiểm tra RS fail closed**. Tracing phục vụ quan sát, không bao giờ thay thế token validation và authorization.

## Tài liệu tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [OpenTelemetry Documentation — Security](https://opentelemetry.io/docs/security/)
- [OpenTelemetry Documentation — Context Propagation and Baggage](https://opentelemetry.io/docs/concepts/context-propagation/)
- [OpenTelemetry Collector — Configuration](https://opentelemetry.io/docs/collector/configuration/)
