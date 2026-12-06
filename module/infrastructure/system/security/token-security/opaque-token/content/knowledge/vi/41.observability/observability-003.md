# Metric token inactive: đo đúng trạng thái opaque access token qua OAuth 2.0 introspection

Trong kiến trúc OAuth 2.0 dùng **opaque access token**, Resource Server (RS) thường không thể tự giải mã token để biết nó còn hiệu lực. RS gửi token đến Authorization Server (AS) qua **RFC 7662 token introspection** và nhận một response như `{"active":true}` hoặc `{"active":false}`. Việc quan sát số lần `active:false` tưởng đơn giản, nhưng một metric đặt tên/đếm sai có thể khiến đội vận hành đánh đồng **token hết hạn**, **token bị thu hồi**, **token không tồn tại**, **RS caller không được biết token** và cả **AS bị mất kết nối** thành một loại lỗi.

Trong hệ có caching, retry, nhiều Resource Servers, nhiều tenant và nhiều AS replicas, một token có thể được gửi trong hàng nghìn HTTP requests nhưng chỉ gây **một lần introspection thật**. Ngược lại, một HTTP request có thể phát sinh **nhiều attempts** do retry. Nếu chỉ nhìn một bộ đếm, người trực ca không biết metric đang biểu diễn **token**, **request**, **verdict** hay **lần gọi mạng**. Sai số này ảnh hưởng trực tiếp đến cảnh báo, rate limiting, điều tra sự cố và chính sách thu hồi.

Bài **“Metric token inactive”** thuộc chương **“Observability”** của mô-đun `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. Mô-đun tìm hiểu opaque access token và JWT trong OAuth 2.0, cách Resource Server xác minh bằng introspection, quản lý scope, audience, expiration, revocation, caching và resilience. Bài này cung cấp một mô hình telemetry **đúng ngữ nghĩa, không lộ token, đo được qua AS/RS/cache/HTTP**, kèm Java, Spring Security, Micrometer/Prometheus, PromQL, kiểm thử, dashboard và runbook.

> **Bất biến quan trọng nhất:** Chỉ gắn nhãn `inactive` cho một **verdict được xác nhận** ở đúng ranh giới instrumentation. **Không suy `expired` hoặc `revoked` từ `active:false`**, và **không biến HTTP 401/429/5xx/timeout của introspection thành verdict `active:false`**. Trong mọi trường hợp, metric không được chứa raw bearer token, refresh token, introspection client secret hay claims định danh không cần thiết.

**Quy ước ví dụ:** Java 17, Spring Boot 3.x, Spring Security 6.5+, Micrometer và Prometheus. Tên metrics, labels, threshold, SLO và mã phân loại trong bài là **đề xuất thiết kế**, không phải tất cả đều có sẵn từ Spring/Micrometer. Những URL `example.test`, subject, tenant và token chỉ là dữ liệu giả. Khi dùng Spring Security 7/Boot 4 hoặc nền tảng quan sát khác, cần đối chiếu API/BOM/version thực tế.

## 1. Metric “token inactive” thực sự đo cái gì?

**`active`** trong RFC 7662 là một **JSON boolean** bắt buộc đối với introspection response thành công:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <RS_CALLER_CREDENTIAL_REDACTED>
Content-Type: application/x-www-form-urlencoded

token=<OPAQUE_ACCESS_TOKEN_REDACTED>
```

Khi AS xác minh token hợp lệ theo policy và RS caller có thẩm quyền, response có thể là:

```json
{
  "active": true,
  "client_id": "storefront-web",
  "sub": "customer-123",
  "scope": "orders:read",
  "aud": "https://api.example.test/orders",
  "exp": 1893456000
}
```

Khi token không active hoặc caller không được biết token cụ thể:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"active":false}
```

Vì vậy, một định nghĩa metric rõ ràng là:

> **`oauth_introspection_verdicts_total{verdict="inactive"}` đếm số lần RS nhận và giải mã thành công một HTTP introspection response có `active` là JSON boolean `false` từ AS đáng tin**, ở đường gọi thật, theo context được định nghĩa. Nó không trực tiếp đếm số token duy nhất, số lần token hết hạn hay số request API bị từ chối.

Định nghĩa khác có thể hợp lệ **nếu được đặt tên khác**: AS tự đếm decision inactive trước khi serialize response; RS đếm Authentication bị reject; hoặc cache đếm hit của verdict inactive. **Không gộp chúng vào cùng một counter không có nhãn nguồn.**

### 1.1. Ba sự thật khác nhau

| Sự thật | Ai có thể biết đáng tin? | Ví dụ |
|---|---|---|
| **AS quyết định token inactive** | Authorization Server | Token record hết hạn hoặc bị revoke theo AS policy |
| **RS đã nhận verdict inactive** | Resource Server HTTP introspection client | HTTP 200 + `{"active":false}` |
| **API request bị từ chối** | RS authentication/authorization layer | HTTP 401 `invalid_token` hoặc 403 `insufficient_scope` |

Giữa ba tầng có mạng, retry, cache, filter, concurrency và business authorization. Không đòi số đếm của chúng phải luôn bằng nhau.

### 1.2. Đếm “lần” không có nghĩa đếm “token duy nhất”

Hai client gửi cùng một AT đã revoke 1.000 lần có thể gây 1.000 `active:false` responses nếu không cache, hoặc chỉ một AS response và 999 **negative-cache hits**. Việc suy ra **1.000 token bị revoke** từ counter là sai.

Nếu sản phẩm cần số **token duy nhất** bị vô hiệu, AS/token store phải có event/state data và deduplication đáng tin; đừng lấy `Prometheus counter` được tăng theo mỗi request làm số token unique.

## 2. Ngữ nghĩa chuẩn RFC 7662: không đoán lý do từ `active:false`

RFC 7662 mô tả: AS có thể trả `active:false` khi token không còn active, không tồn tại, hoặc protected resource đang introspect **không được phép biết token đó**. Response inactive được khuyến nghị **không chứa thêm metadata khác ngoài `active:false`**.

### 2.1. Những nguyên nhân có thể dẫn đến cùng verdict

| Trạng thái thực tế tại AS | RS thường nhìn thấy | RS có kết luận được lý do không? |
|---|---|---|
| AT vượt `exp` | `active:false` | **Không** nếu AS không cung cấp reason riêng |
| AT bị revoke trước `exp` | `active:false` | **Không** |
| AT chưa từng tồn tại | `active:false` | **Không** |
| AT thuộc AS/partition khác | `active:false` hoặc lỗi routing theo hợp đồng | **Không mặc định** |
| RS caller không có quyền introspect AT này | `active:false` | **Không** |
| Grant/user/client bị disable | `active:false` nếu AS policy áp dụng | **Không** |
| AT gửi nhầm resource/caller và AS chủ động ẩn metadata | `active:false` | **Không** |

**Bất biến:** `active:false` không phải API debug lý do nội bộ. Phân loại `expired`, `revoked`, `unknown_token` chỉ có thể thực hiện ở **AS khi có đủ nguồn dữ liệu**, thường phải giữ reason trong telemetry **nội bộ** thay vì response public.

### 2.2. `active:false` khác response có lỗi xác thực RS caller

| AS HTTP outcome | Có verdict `active` hợp lệ? | Cách ghi metric |
|---|---|---|
| HTTP 200, `{"active":false}` | **Có: inactive** | Tăng verdict inactive |
| HTTP 200, `{"active":true,...}` | **Có: active** | Tăng verdict active |
| HTTP 200, `{"active":"false"}` | **Không: sai schema** | Tăng protocol/schema error, không tăng inactive |
| HTTP 200, thiếu `active` | **Không: sai schema** | Tăng protocol/schema error |
| HTTP 401 của `/introspect` | **Không** | Tăng AS caller authentication failure |
| HTTP 403 của `/introspect` | **Không** | Tăng AS caller authorization failure |
| HTTP 429 | **Không** | Tăng AS throttling |
| HTTP 500/503 | **Không** | Tăng dependency server error |
| Connection/TLS/timeout | **Không** | Tăng transport failure |

HTTP 401 do AS trả thường liên quan đến **credential của RS introspection caller**, không phải kết luận token người dùng đã expired. Nếu metric gom tất cả vào `inactive`, một lần rotation secret lỗi có thể trông như hàng nghìn users bị revoke.

### 2.3. `active:true` cũng chưa đồng nghĩa request API được phép

RS vẫn phải kiểm tra đúng **audience, scope, tenant, subject/object authorization**, cũng như sender-constrained proof (DPoP/mTLS) nếu profile yêu cầu. Một token `active:true` nhưng `aud=payments-api` không được cho qua Orders API.

Từ chối do `audience_mismatch` hoặc `insufficient_scope` là **authorization/authentication policy decision riêng**, không được cộng vào `oauth_introspection_verdicts_total{verdict="inactive"}` nếu AS thật sự trả `active:true`.

## 3. Luồng đo trong kiến trúc OAuth 2.0 opaque token

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant R as Resource Server
    participant K as Introspection Cache
    participant A as Authorization Server
    participant T as Token Store
    C->>R: GET /api/orders + Bearer AT
    R->>K: Lookup verified token metadata
    alt Positive/negative cache hit still valid
        K-->>R: Cached decision
        R->>R: Increment cache_hit metric only
    else Cache miss
        R->>A: POST /introspect with RS credential
        A->>T: Evaluate token/grant/caller
        T-->>A: Decision ACTIVE or INACTIVE
        A->>A: Increment AS decision metric
        A-->>R: HTTP 200 active=true/false
        R->>R: Increment HTTP attempt and verdict metrics
        R->>K: Cache if allowed, within TTL/exp policy
    end
    R->>R: Enforce audience/scope/tenant/expiry
    R-->>C: Authorized response or safe denial
```

Sơ đồ phân biệt bốn bộ đếm:

1. **Inbound API requests**: mỗi request client đi vào RS.
2. **Cache events**: hit/miss/evict/expiry, có thể nhiều lần mỗi request tùy implementation.
3. **Outbound HTTP introspection attempts/verdicts**: chỉ phát sinh khi RS gọi AS và nhận response.
4. **Authentication/authorization decisions**: kết quả cuối cùng của request ở filter/domain layer.

Chúng không có quan hệ một-một khi có caching, retry hoặc multiple protected resource checks.

### 3.1. Nên đặt instrumentation ở đâu?

| Tầng đo | Instrumentation point | Có thể biết |
|---|---|---|
| **AS token evaluator** | Sau khi AS quyết định trạng thái token | Lý do nội bộ expired/revoked/unknown/denied tùy policy |
| **AS introspection controller** | Trước khi serialize HTTP response | Kết quả trả về cho RS caller |
| **RS HTTP client** | Sau mỗi HTTP attempt | Status, latency, timeout, transport issue |
| **RS response parser** | Sau khi xác minh schema `active` | Verdict active/inactive có nguồn rõ |
| **RS introspector/provider** | Sau khi trả principal hoặc ném lỗi | Success/rejected/error ở mức API abstraction |
| **RS cache** | Tại hit/miss/invalidation/TTL expiry | Hiệu quả cache và stale-prevention |
| **RS filter/authorization** | Sau quyết định authentication/authorization | 401/403 và các lý do policy nếu có |

**Không đặt cùng một semantic metric ở nhiều tầng rồi cộng lại**. Nếu AS và RS cùng dùng Prometheus, đặt tên rõ `as_*` / `rs_*` hoặc nhãn source có cardinality hữu hạn và query tách biệt.

## 4. Thiết kế từ điển metric trước khi viết code

Một dashboard bền vững bắt đầu từ **metric contract**, không phải sao chép một đoạn `Counter.increment()` vào nhiều chỗ. Với mỗi metric cần quy định:

- **Tên và đơn vị**: counter số sự kiện hay timer seconds?
- **Event boundary**: lúc AS tính verdict, RS parse response, hay lúc API trả 401?
- **Số lần tăng**: một increment cho mỗi response/attempt/request, khi retry tính ra sao?
- **Label schema**: chỉ những giá trị hữu hạn nào được chấp nhận?
- **Source of truth**: AS, RS hoặc cache?
- **Data retention**: giữ aggregate bao lâu, sampling hay toàn bộ?
- **Privacy**: có cần biết user/tenant hay có thể dùng anonymous aggregate?
- **Owner/SLO**: ai chịu trách nhiệm về cảnh báo và runbook?

### 4.1. Bộ metric tối thiểu

| Tên Prometheus được đề xuất | Type | Sự kiện đếm/đo |
|---|---|---|
| `oauth_introspection_http_attempts_total` | Counter | Mỗi outbound HTTP attempt thực từ RS đến AS |
| `oauth_introspection_verdicts_total` | Counter | Mỗi **HTTP 200 schema-valid** có `active:true/false` |
| `oauth_introspection_http_duration_seconds` | Histogram | Thời gian một outbound introspection HTTP attempt |
| `oauth_introspection_errors_total` | Counter | HTTP AS auth/throttle/5xx/transport/protocol error theo class |
| `oauth_introspection_cache_events_total` | Counter | Cache positive/negative hit, miss, eviction/invalidation |
| `oauth_bearer_authentication_decisions_total` | Counter | RS chấp nhận hoặc từ chối Authentication theo reason |
| `oauth_authorization_denials_total` | Counter | Đã authenticated nhưng thiếu aud/scope/tenant/object rule |
| `oauth_introspection_inflight` | Gauge | Số HTTP attempts đang chờ |
| `oauth_revocation_to_denial_seconds` | Histogram | Synthetic/controlled revocation propagation experiment |

Đây là **đề xuất instrumentation mới**, không phải Spring Security tự xuất tất cả. Một metric counter trong Micrometer thường đặt tên **không có `_total`** ở Java; khi export sang Prometheus, Counter thường được chuyển thành metric với hậu tố `_total` theo naming convention của registry.

### 4.2. Hai từ “inactive” cần tách

**`AS inactive decision`:** AS thật sự đánh giá token/caller và quyết định response `active:false`.

**`RS inactive verdict observed`:** RS nhận response hợp lệ `active:false` từ AS.

Một AS có thể đưa ra 10.000 quyết định inactive nhưng chỉ 9.950 response tới RS thành công vì connection bị đứt; hoặc một RS có thể replay response từ cache mà không tạo AS decision mới. **Không so hai counters như thể phải luôn bằng nhau** nếu không xét scope, retries, availability và observation point.

## 5. Định nghĩa nhãn (labels) có cardinality thấp

Prometheus time series được tạo bởi **metric name + tập label values**. Nếu một label có 10.000 giá trị token khác nhau, số series có thể tăng vọt.

Ví dụ **có giới hạn**:

```text
oauth_introspection_verdicts_total{
  resource_server="orders-api",
  issuer_alias="primary-as",
  region="ap-southeast",
  verdict="inactive"
}
```

Ví dụ **không an toàn**:

```text
oauth_introspection_verdicts_total{
  token="RANDOM_BEARER_TOKEN",
  sub="customer-123",
  email="person@example.test",
  tenant_id="arbitrary-tenant-value",
  ip="203.0.113.50",
  verdict="inactive"
}
```

Các labels không an toàn gây hai rủi ro: **leak identity/credential** vào hệ thống metrics và **cardinality explosion** khi token/user/tenant/IP biến động.

### 5.1. Label allowlist đề nghị

| Label | Ví dụ | Quy tắc |
|---|---|---|
| `resource_server` | `orders-api`, `payments-api` | Từ service configuration, allowlist |
| `issuer_alias` | `primary-as`, `legacy-as` | Alias được cấu hình, không URL do client nhập |
| `region` | `ap-southeast`, `eu-west` | Từ deploy metadata, số lượng hữu hạn |
| `verdict` | `active`, `inactive` | Enum, không dùng arbitrary raw text |
| `result` | `success`, `http_401`, `http_429`, `http_5xx`, `timeout` | Enum |
| `cache_event` | `hit_positive`, `hit_negative`, `miss`, `evicted` | Enum |
| `reason_code` | `wrong_audience`, `insufficient_scope`, `dependency_error` | Internal enum đã version |
| `token_profile` | `user_at`, `service_at` | Chỉ khi profile được xác minh, không nhận từ header |
| `route_template` | `/api/orders/:id` | Đã normalize; không dùng raw path/user IDs |

Không gắn `token`, `Authorization`, `client_secret`, `subject`, `session_id`, `jti`, `email`, arbitrary `tenant_id` hoặc raw `user_agent` vào metric labels.

### 5.2. Số series tăng theo tích cardinality

Giả sử có:

```text
  10 resource_servers
×  3 issuer_aliases
×  4 regions
×  2 verdicts
= 240 series
```

Nếu thêm `tenant_id` với 50.000 giá trị, về mặt tổ hợp có thể lên đến **12 triệu series** cho cùng một metric. Đó là lý do một nhu cầu drilldown theo tenant nên giải bằng **audit/event store được kiểm soát, sampling hoặc aggregate có phân vùng**, không đẩy toàn bộ IDs vào Prometheus.

### 5.3. Multi-tenant observability cần bảo vệ privacy

Tenant ID không phải bearer secret nhưng có thể tiết lộ danh sách khách hàng và mối quan hệ kinh doanh. Nếu cần phân tích theo tenant cho sự cố, có thể dùng:

- Hệ audit riêng có role-based access và retention rõ.
- Aggregate nhóm tenant plan/size **chỉ khi đủ lớn để không tái định danh**.
- Structured logs có kiểm soát quyền đọc/masking và không chứa AT.
- Truy vấn nội bộ dựa request ID, không dùng token fingerprint làm khóa public.

**Không coi hash tenant ID là miễn nhiễm rủi ro privacy**; định danh đã hash vẫn có thể cho phép correlation và tăng cardinality.

## 6. Chọn counter, histogram, gauge và log đúng vai trò

| Telemetry | Dùng khi | Không nên dùng khi |
|---|---|---|
| **Counter** | Đếm số events `active:false`/cache miss/HTTP 429 tích lũy | Muốn “giá trị hiện tại” hoặc token unique |
| **Histogram/Timer** | Đo distribution latency, revocation-to-denial | Dùng raw token làm label |
| **Gauge** | Số introspection calls đang in-flight, connection pool size | Đếm total failures qua thời gian |
| **Structured log/event** | Điều tra một request ID và bounded reason, có access controls | Lưu raw headers/claims |
| **Trace** | Quan sát một AS call trong request path | Gắn raw token/PII vào span attributes |
| **Audit record** | Ai thay đổi grant/revoke, ai được phép thao tác | Thay mọi việc bằng Prometheus counter |

Counter trong Prometheus được query bằng `rate()` hoặc `increase()` trên time window; giá trị counter thô có thể reset khi pod restart. Không lấy chênh lệch số counter thô giữa hai pods để kết luận số lỗi tăng/giảm.

### 6.1. Đừng đo “số token inactive đang tồn tại” bằng counter

Số token **hiện đang inactive trong store** là một câu hỏi **inventory/state query** có thể cần snapshot/gauge/DB reporting, không phải từ số AS responses trong một giờ. Nếu token store cleanup xóa các record cũ, inventory cũng thay đổi; **không lạm dụng gauge quét tất cả bearer tokens** gây tốn tài nguyên và rò metadata.

### 6.2. Mẫu tên cho Micrometer và Prometheus

Trong Java Micrometer:

```java
Counter.builder("oauth.introspection.verdicts")
    .tag("verdict", "inactive")
    .register(meterRegistry)
    .increment();
```

Prometheus output thường có tên quy chuẩn như:

```promql
oauth_introspection_verdicts_total{verdict="inactive"}
```

Exact exporter naming, tags và histogram buckets phụ thuộc Micrometer/registry version; xác minh bằng **`/actuator/prometheus` trong integration/staging** thay vì hardcode tên không được test.

## 7. Xây semantic taxonomy thống nhất giữa AS, RS và API

Một thiết kế vận hành tốt dùng các **enum outcome hữu hạn** thay vì để từng service tự ghép exception message thành label.

### 7.1. Outcome của HTTP attempt

```text
SUCCESS_200
AUTH_401
AUTHZ_403
THROTTLED_429
SERVER_5XX
CLIENT_4XX_OTHER
TIMEOUT
CONNECT_ERROR
TLS_ERROR
OTHER_TRANSPORT_ERROR
```

`SUCCESS_200` chỉ có nghĩa HTTP transport nhận 200, **chưa kết luận token active**. Parser có thể phát hiện JSON không hợp lệ hoặc `active` sai kiểu. Tốt nhất có **metric parser outcome** riêng hoặc classify `protocol_error` tại boundary parser sau khi nhận 200.

### 7.2. Outcome của introspection verdict

```text
ACTIVE       # received active:true, valid boolean
INACTIVE     # received active:false, valid boolean
NO_VERDICT   # not a verdict label; tracked as error instead
```

Đối với counter `oauth_introspection_verdicts_total`, **chỉ tạo series active/inactive**, không tăng `NO_VERDICT` như thể một verdict từ AS. Những lỗi HTTP/schema thuộc `oauth_introspection_errors_total`.

### 7.3. Outcome của Spring introspector

```text
PRINCIPAL_RETURNED
TOKEN_REJECTED
INTROSPECTION_FAILED
```

Lớp `OpaqueTokenIntrospector` có thể bị bọc bởi decorator audience/expiry/tenant hoặc mapper tự định nghĩa. `TOKEN_REJECTED` không tự có nghĩa raw AS response là `active:false`. Chỉ tăng `verdict=inactive` nếu instrumentation thật sự quan sát raw response hợp schema.

### 7.4. Outcome của API request

```text
AUTHENTICATED
UNAUTHENTICATED
INSUFFICIENT_SCOPE
WRONG_AUDIENCE
WRONG_TENANT
OBJECT_ACCESS_DENIED
AUTH_DEPENDENCY_UNAVAILABLE
OTHER_AUTHN_FAILURE
```

Các loại trên có thể thuộc nhiều tầng và có HTTP mapping phụ thuộc chính sách. Một số policy failure xảy ra **sau** `active:true`. Không đưa `WRONG_TENANT` vào counter AS inactive nếu AS không phát verdict đó.

## 8. Đặt metric tại AS: đếm response `active:false` một lần

AS có lợi thế biết trạng thái token, nhưng cần tách **verdict public** khỏi **lý do nội bộ**. Mô hình:

```mermaid
flowchart TD
    R[RS calls introspection] --> C[AS caller authentication]
    C -->|401/403| E[HTTP caller error metric]
    C -->|Allowed| V[Token + grant evaluation]
    V --> D{Decide active?}
    D -->|true| T[Response active=true]
    D -->|false| F[Response active=false]
    T --> M[Increment AS verdict metric]
    F --> M
    M --> H[HTTP 200 response]
    V --> I[Restricted internal reason audit if known]
```

AS có thể tăng counter tại chỗ **decision được xác lập hoặc response được tạo**, nhưng phải chọn và tài liệu hóa một boundary. Nếu tăng trước khi gửi HTTP response thì network disconnect vẫn có thể khiến AS counter tăng, còn RS counter không tăng — **điều đó không nhất thiết là bug**.

### 8.1. Mẫu Java Micrometer: metric recorder phía AS

```java
package com.example.authorization.observability;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;

public final class AsIntrospectionMetrics {

    private final Counter active;
    private final Counter inactive;

    public AsIntrospectionMetrics(
            MeterRegistry registry,
            String stableCallerGroup) {
        // stableCallerGroup phải đến từ server allowlist.
        // KHÔNG lấy trực tiếp từ HTTP body/header do client khai.
        this.active = Counter.builder("oauth.as.introspection.verdicts")
            .description("AS introspection verdicts created")
            .tag("caller_group", stableCallerGroup)
            .tag("verdict", "active")
            .register(registry);

        this.inactive = Counter.builder("oauth.as.introspection.verdicts")
            .description("AS introspection verdicts created")
            .tag("caller_group", stableCallerGroup)
            .tag("verdict", "inactive")
            .register(registry);
    }

    public void record(boolean activeVerdict) {
        if (activeVerdict) {
            active.increment();
        } else {
            inactive.increment();
        }
    }
}
```

Ví dụ code gọi **sau khi AS đã xác định response**:

```java
// AS pseudocode: model nghiệp vụ riêng, không phải method của Spring Security.
IntrospectionDecision decision =
    tokenPolicy.evaluate(rawToken, authenticatedRsCaller);

metrics.record(decision.isActive());
return new IntrospectionResponse(decision.isActive());
```

`IntrospectionDecision`, `tokenPolicy` và `IntrospectionResponse` là **abstractions minh họa của AS**, không phải classes do RFC 7662 hay Spring Boot tự sinh. Quan trọng là code **không gọi `metrics.record(false)` trong exception handler cho HTTP 401/429/500**. Chỉ ghi verdict khi AS thực sự quyết định response `active`.

### 8.2. Có nên gắn `reason=expired|revoked|unknown`?

AS có thể có nội bộ:

```text
token lookup -> EXPIRED
token lookup -> REVOKED
token lookup -> UNKNOWN
caller policy -> NOT_VISIBLE_TO_CALLER
grant policy -> DISABLED
```

Nhưng AS cần đặt câu hỏi trước:

- Reason đó được xác định **chắc chắn** hay là suy đoán?
- Một token có thể **vừa expired vừa revoked**; chọn precedence thế nào?
- Có làm lộ việc token tồn tại khi người dùng xem dashboard/logs?
- Nguyên nhân có cần giữ tách biệt trong internal audit thay vì Prometheus public?
- Việc gom “unknown” có kích hoạt truy vấn token store nhạy cảm không?

Khuyến nghị: public/RS metrics **chỉ có `verdict=inactive`**; nếu AS có source-of-truth và quyền truy cập kiểm soát, có thể thêm **AS-only internal event** với reason enum (không có raw token) và precedence chính thức. Không biến lý do nội bộ thành thêm claims trong `active:false` response chỉ để dashboard đẹp.

### 8.3. Rủi ro đếm trùng tại AS

Một introspection request có thể qua controller, service, cache và repository. Nếu **mỗi tầng đều tăng cùng counter**, một request có thể bị đếm 3–4 lần. Chọn một điểm ghi `as.introspection.verdicts`; các tầng khác chỉ đo **metric khác tên** (lookup/cache/db duration).

## 9. Đặt metric tại RS: phân biệt HTTP 200 và verdict `active:false`

Với Spring Security 6.5, RS thường sử dụng `SpringOpaqueTokenIntrospector`/`OpaqueTokenIntrospector`. Nên thiết kế **hai boundary instrumentation**:

1. **HTTP client/response parser**: nhìn thấy raw status và parsed JSON `active`; ghi exact `verdicts_total`.
2. **OpaqueTokenIntrospector wrapper**: nhìn thấy principal returned, rejected token hoặc introspection failure; ghi **introspector outcome**.

### 9.1. Vì sao wrapper một mình chưa đủ để đếm inactive?

`BadOpaqueTokenException` có thể được ném vì AS trả `active:false`, **nhưng cũng có thể** đến từ một custom decorator kiểm tra `exp`/`aud` hoặc từ logic sai profile. Nếu chỉ:

```java
catch (BadOpaqueTokenException exception) {
    inactiveCounter.increment();
    throw exception;
}
```

thì metric `inactive` đã gộp AS verdict với **local rejection**. Một phiên bản AS đổi audience schema có thể làm counter inactive tăng dù AS vẫn trả `active:true`.

**Cách sửa:** Đặt tên ở wrapper là `introspector_rejected` hoặc `token_rejected`. Muốn biết chính xác AS `active:false`, instrument **phía AS hoặc HTTP parser** đã xác minh response.

### 9.2. Java wrapper: tên metric không suy sai từ exception

```java
package com.example.orders.observability;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import java.util.Objects;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OAuth2IntrospectionException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class MeteredOpaqueTokenIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final Counter principalReturned;
    private final Counter tokenRejected;
    private final Counter introspectionFailed;

    public MeteredOpaqueTokenIntrospector(
            OpaqueTokenIntrospector delegate,
            MeterRegistry registry,
            String stableRsName) {
        this.delegate = Objects.requireNonNull(delegate);
        String metric = "oauth.rs.introspector.outcomes";
        this.principalReturned = Counter.builder(metric)
            .tag("resource_server", stableRsName)
            .tag("outcome", "principal_returned")
            .register(registry);
        this.tokenRejected = Counter.builder(metric)
            .tag("resource_server", stableRsName)
            .tag("outcome", "token_rejected")
            .register(registry);
        this.introspectionFailed = Counter.builder(metric)
            .tag("resource_server", stableRsName)
            .tag("outcome", "introspection_failed")
            .register(registry);
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        try {
            OAuth2AuthenticatedPrincipal principal =
                delegate.introspect(token);
            principalReturned.increment();
            return principal;
        } catch (BadOpaqueTokenException exception) {
            // Không mặc định gọi đây là AS active:false.
            tokenRejected.increment();
            throw exception;
        } catch (OAuth2IntrospectionException exception) {
            introspectionFailed.increment();
            throw exception;
        }
    }
}
```

Ví dụ này đo **kết quả của delegate introspection abstraction**, không đếm HTTP attempts/retries/cache hits hoặc raw AS verdict. Nếu một custom delegate ném runtime exception khác, cần xác định error taxonomy tại HTTP boundary hoặc mở rộng catching có kiểm soát, **không swallow và không tạo principal giả**.

### 9.3. Thứ tự decorators ảnh hưởng metric

```text
Case A:
  Metered(delegate = AudienceGuard(delegate = SpringIntrospector))
  outcome=token_rejected bao gồm local wrong-audience.

Case B:
  AudienceGuard(delegate = Metered(delegate = SpringIntrospector))
  metric có thể ghi principal_returned trước khi audience guard từ chối.
```

Hai cách đặt wrapper đo **những ranh giới khác nhau**, không có nghĩa một cái luôn sai. Định nghĩa chính xác:

- `rs.introspector.outcomes` nếu đo cả policy decorators.
- `rs.raw_introspection_verdicts` chỉ khi thấy `active` JSON hợp lệ từ AS.
- `rs.local_authentication_denials{reason="wrong_audience"}` khi audience guard thực sự từ chối.

Đừng đặt tên metric `authentication_success` tại một lớp **chưa chạy audience/scope/tenant rules**.

## 10. Đo HTTP attempts và parser verdict không can thiệp raw bearer

Nếu cần metrics thật ở transport:

```text
RS receives Bearer AT
    |
    v
Trusted outbound HTTP client -> record attempt start
    |
    +-- timeout/TLS/401/429/5xx --> record error (no verdict)
    |
    +-- HTTP 200 --> strict parse response JSON
                          |
                          +-- active boolean true  -> record active verdict
                          +-- active boolean false -> record inactive verdict
                          +-- invalid JSON/type    -> record protocol error
```

**Không log request body** hoặc expose `token` parameter trong tracing. HTTP client middleware có thể đo status/latency mà không đọc body; **verdict recorder** phải được đặt ở parser đã đọc response **một lần**. Tránh interceptor “đọc thử” body rồi làm downstream parser nhận empty stream.

### 10.1. Pseudocode kiểm soát event boundary

```text
function introspectWithTelemetry(rawToken, trustedAsConfig):
    span = startLowCardinalitySpan("oauth.introspection")
    attempt = metrics.startHttpAttempt(trustedAsConfig.issuerAlias)
    try:
        response = trustedHttpClient.postForm(
            fixedIntrospectionUrl=trustedAsConfig.endpoint,
            rsCallerCredentials=trustedAsConfig.secretRef,
            token=rawToken)

        metrics.recordHttpStatus(classify(response.httpStatus))

        if response.httpStatus != 200:
            raise IntrospectionDependencyError(response.httpStatus)

        parsed = strictParseIntrospectionResponse(response.body)
        if parsed.active is not boolean:
            metrics.recordProtocolError("invalid_active_field")
            raise InvalidIntrospectionResponse()

        metrics.recordVerdict(parsed.active)
        if parsed.active == false:
            raise InvalidToken()

        return verifyAndBuildPrincipal(parsed)
    catch TransportException e:
        metrics.recordTransportError(classify(e))
        raise
    finally:
        metrics.recordAttemptLatency(attempt.elapsed)
        span.end_without_token_or_user_attributes()
```

Đây là **pseudocode kiến trúc**, không phải một API Spring/Micrometer sẵn có. Cần bảo đảm `raise InvalidToken()` xảy ra **sau** khi verdict đã được ghi, nhưng trước khi tạo authenticated principal. Khi custom implementation áp **local audience/exp guard**, đo thêm outcome riêng.

### 10.2. Lưu ý về retry

Nếu HTTP client retry 3 attempts cho một request logical:

```text
HTTP attempt 1 -> 503
HTTP attempt 2 -> 503
HTTP attempt 3 -> 200 {"active":false}
```

Metrics có thể là:

```text
oauth_introspection_http_attempts_total += 3
oauth_introspection_errors_total{error="server_5xx"} += 2
oauth_introspection_verdicts_total{verdict="inactive"} += 1
oauth_rs_introspector_outcomes_total{outcome="token_rejected"} += 1
```

Đó là **đúng**, nếu mỗi counter giữ boundary của mình. Không tăng inactive 3 lần hay tính AS 503 thành inactive.

### 10.3. Không để instrumentation phá chức năng

Việc export metrics chậm, collector lỗi hay cardinality cap không đủ **không được làm authentication fail-open**. Instrumentation phải thất bại an toàn, không chứa raw credential và không sinh network call đến telemetry backend trong synchronous security critical path nếu không có bounded behavior. Metric nên được local buffer/registry thu thập theo architecture đã phê duyệt.

## 11. Micrometer registry: cấu hình trong Spring Boot

Ví dụ dependencies Gradle Groovy:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-security'
    implementation 'org.springframework.boot:spring-boot-starter-oauth2-resource-server'
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
}
```

Với Spring Boot, nên để **BOM quản lý phiên bản Micrometer/Actuator** tương thích. Không ghép exporter khác major version với runtime chỉ để làm dashboard.

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  endpoint:
    prometheus:
      enabled: true
  metrics:
    tags:
      application: orders-api
```

**Security note:** `/actuator/prometheus` có thể tiết lộ tên services, endpoints, versions và metric values. Giới hạn endpoint vào **management network/port, authentication/authorization, scraper allowlist và TLS** theo tổ chức. Không công khai nó chỉ vì metric không chứa token. Tránh label `application` do client cung cấp.

### 11.1. Spring Security và Actuator là hai security domains

Khi khai báo custom `SecurityFilterChain` cho business APIs, phải kiểm tra management endpoints được bảo vệ đúng trên management port/dispatcher. Không cấu hình `anyRequest().permitAll()` cho cả ứng dụng để Prometheus scrape cho dễ. Hãy định nghĩa **scraper identity** riêng và test anonymous không được truy cập ngoài chính sách.

### 11.2. Metrics không có sẵn nếu chưa instrument

Spring Boot có một số HTTP server/client observations tùy version/config, nhưng **`oauth_introspection_verdicts_total` không tự xuất hiện chỉ vì đã thêm Micrometer dependency**. Cần code ở AS/RS parser hoặc custom metrics provider, sau đó integration test kiểm tra đúng names/labels.

## 12. Histogram độ trễ và mối liên hệ với inactive rate

Một chuỗi bất thường có thể là:

```text
AS latency p95 rises
   -> RS timeouts / HTTP 429 rise
   -> verdict counter rate drops (few responses arrive)
   -> request 401/503 distribution changes
```

Nếu nhìn mỗi `inactive rate`, dashboard có thể **giảm về 0 khi AS hỏng** — không phải vì tokens bỗng hợp lệ, mà vì **không có response để tạo verdict**.

### 12.1. Metrics latency đề nghị

```text
oauth_introspection_http_duration_seconds_bucket
oauth_introspection_http_duration_seconds_sum
oauth_introspection_http_duration_seconds_count
```

Prometheus histogram buckets có thể cấu hình theo AS SLO, ví dụ `0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2` giây nếu traffic đủ lớn và retention/cardinality chịu được. Đây là **ví dụ buckets**, không phải chỉ số mặc định của mọi AS.

### 12.2. Vì sao phải nhìn latency cùng verdict?

- `inactive tăng + latency bình thường`: có thể client gửi expired token, attacker spray, grant revocation hoặc policy.
- `inactive giảm + latency tăng/timeout tăng`: AS có thể không trả verdict; **không kết luận cải thiện**.
- `active/inactive đều tăng`: đơn giản là lượng introspection tăng.
- `verdicts giảm + cache positive hits tăng`: có thể caching hiệu quả hơn, không phải traffic giảm.
- `AS decisions tăng + RS observed verdicts giảm`: nghi ngờ network/disconnect/response parse errors.

### 12.3. P95/P99 không thay throughput/errors

Latency percentile chỉ đo phân bố duration của **những attempts được quan sát**. Nếu client timeout, cần bảo đảm timer đo cả failed attempts chứ không chỉ HTTP 200; không để p95 trông đẹp vì tất cả requests chậm đã bị drop khỏi histogram.

## 13. PromQL: đếm lượng verdict inactive theo thời gian

Với counter export thành `oauth_introspection_verdicts_total`, query phổ biến:

```promql
sum by (resource_server) (
  rate(oauth_introspection_verdicts_total{verdict="inactive"}[5m])
)
```

**Kết quả có đơn vị “verdicts/giây”** trung bình qua 5 phút, không phải tổng token inactive duy nhất.

### 13.1. Đếm số verdict trong 15 phút

```promql
sum by (resource_server) (
  increase(oauth_introspection_verdicts_total{verdict="inactive"}[15m])
)
```

`increase()` trên counter là **ước lượng/extrapolation theo scrape samples**. Giá trị có thể không nguyên dù đếm sự kiện vốn là số nguyên; không dùng nó để audit chính xác “n token đã bị revoke”. Dùng AS event ledger hoặc datastore cho audit/inventory.

### 13.2. Tổng active và inactive

```promql
sum by (resource_server, verdict) (
  rate(oauth_introspection_verdicts_total{
    verdict=~"active|inactive"
  }[5m])
)
```

Mẫu query này giúp thấy **inactive tăng vì traffic tăng** hay tỷ lệ inactive thực sự khác.

### 13.3. Cẩn thận khi tổng hợp nhiều RS

Nếu một token được introspect bởi Orders và Payments, nó tạo **hai verdict events**. Query `sum(...)` qua mọi RS là tổng **observations**, không phải số token duy nhất của toàn hệ. Với AS caller-filtering, cùng raw token thậm chí có thể `active:true` cho một RS và `active:false` cho RS khác theo policy.

## 14. PromQL: tỷ lệ inactive có mẫu số đúng

Định nghĩa tỷ lệ theo **validated introspection verdicts**:

\[
\text{inactive\_ratio} =
\frac{\text{RS observed verdict active=false}}
{\text{RS observed verdict active=true} + \text{RS observed verdict active=false}}
\]

Ví dụ PromQL:

```promql
100 *
sum by (resource_server) (
  rate(oauth_introspection_verdicts_total{verdict="inactive"}[5m])
)
/
sum by (resource_server) (
  rate(oauth_introspection_verdicts_total{
    verdict=~"active|inactive"
  }[5m])
)
```

**Tỷ lệ này không phải authentication failure rate của API**, cũng không phải phần trăm users bị logout. Mẫu số là **các HTTP 200 responses đã parse thành boolean active**, loại khỏi mẫu số: AS 401/429/5xx, transport failures, schema errors, cache hits, hoặc API requests không cần introspection.

### 14.1. Khi traffic quá thấp, phần trăm dễ gây báo động giả

```text
Window A:
  active=9, inactive=1 -> inactive ratio 10%

Window B:
  active=1, inactive=1 -> inactive ratio 50%
```

Window B **không đủ mẫu** để kết luận tỷ lệ inactive toàn hệ bỗng tăng năm lần. Quy tắc alert có thể yêu cầu đồng thời `total verdict count > 100/5m` (ngưỡng minh họa, tùy traffic) và tỷ lệ vượt baseline.

PromQL có volume gate:

```promql
(
  100 *
  sum by (resource_server) (
    rate(oauth_introspection_verdicts_total{verdict="inactive"}[5m])
  )
  /
  sum by (resource_server) (
    rate(oauth_introspection_verdicts_total{
      verdict=~"active|inactive"
    }[5m])
  )
)
and on (resource_server)
(
  sum by (resource_server) (
    increase(oauth_introspection_verdicts_total{
      verdict=~"active|inactive"
    }[5m])
  ) > 100
)
```

Đây là **query gợi ý cho dashboard/alert**, không phải quy chuẩn traffic toàn ngành. Với nhiều instances/region, hãy xác nhận việc aggregate cùng tên `resource_server` có đúng phạm vi SLO hay không.

### 14.2. Không “ép mẫu số = 1” rồi kết luận no traffic = 0%

Một số query dùng `clamp_min(denominator,1)` để tránh chia 0, nhưng khi AS outage khiến **không có verdict**, kết quả 0% trông như hệ rất khỏe. Tốt hơn hiển thị **No Data/Insufficient Traffic** và có alert riêng cho `http_attempts`, `errors`, `up` và scrape health.

### 14.3. Tỷ lệ theo 5 phút và 1 giờ cho biết điều khác nhau

- `[5m]` phát hiện spike nhưng nhạy với biến động ngắn.
- `[1h]` mượt hơn, hữu ích xem xu hướng baseline.
- So theo **giờ trong ngày / ngày trong tuần / API client release window** vì inactive rate có thể có chu kỳ từ token expiry.

Không dùng một tỷ lệ cố định cho mọi API, vì Payments yêu cầu TTL ngắn có thể có tỷ lệ inactive khác Orders.

## 15. PromQL: đo lỗi AS riêng khỏi inactive

Giả sử error counter có `error_class` đã chuẩn hóa. Ví dụ:

```promql
sum by (resource_server, error_class) (
  rate(oauth_introspection_errors_total[5m])
)
```

**Không** đổi label `error_class="http_503"` thành `verdict="inactive"` để dễ truy vấn.

### 15.1. Tỷ lệ HTTP attempts lỗi

```promql
100 *
sum by (resource_server) (
  rate(oauth_introspection_errors_total[5m])
)
/
sum by (resource_server) (
  rate(oauth_introspection_http_attempts_total[5m])
)
```

Giả định mỗi failed attempt được tăng đúng **một lần** trong `errors_total`. Nếu một attempt có nhiều error metrics (ví dụ HTTP 503 vừa được đếm ở HTTP layer vừa được ghi lỗi JSON), phải chuẩn hóa **primary error class** cho query ratio hoặc sử dụng request-level outcome counter riêng.

### 15.2. Cảnh báo AS caller credential bị rotate sai

```promql
sum by (resource_server) (
  rate(oauth_introspection_errors_total{
    error_class="as_http_401"
  }[5m])
)
```

Khi counter này tăng mạnh **sau rotation secret**, nghi ngờ RS credential không khớp/AS caller policy. Không kết luận hàng loạt user tokens hết hạn.

### 15.3. Khi AS lỗi, `inactive_ratio` không đáng tin

Ví dụ:

```text
Before AS incident (5 minutes):
  8,000 active + 2,000 inactive verdicts
  0 HTTP errors
  inactive ratio = 20%

During AS incident:
  100 active + 0 inactive verdicts
  9,900 HTTP 503/timeout
  inactive ratio among received verdicts = 0%
```

**Hệ không trở nên an toàn hơn chỉ vì metric inactive là 0%.** Dashboard cần hiển thị **verdict coverage** và dependency errors song song.

## 16. Verdict coverage: bao nhiêu attempts có kết quả hợp lệ?

Một chỉ số hữu ích:

\[
\text{verdict\_coverage} =
\frac{\text{received valid active/inactive verdicts}}
{\text{HTTP introspection attempts}}
\]

Ví dụ PromQL:

```promql
100 *
sum by (resource_server) (
  rate(oauth_introspection_verdicts_total[5m])
)
/
sum by (resource_server) (
  rate(oauth_introspection_http_attempts_total[5m])
)
```

**Giới hạn ngữ nghĩa:** Vì có retries và attempts đang in-flight, ratio này đo **coverage per attempt trong một cửa sổ** và có thể lệch nhất thời, không phải xác suất thành công của **logical authentication request**. Trong hệ dùng retries, nên thêm counter riêng `oauth_introspection_logical_calls_total` và `oauth_introspection_logical_results_total` để tính **logical success rate**.

### 16.1. Tại sao logical-call success quan trọng?

```text
One API request:
    Attempt 1 => HTTP 503
    Attempt 2 => HTTP 200 active=true

Per-attempt success rate: 1/2 = 50%
Per-logical-call success rate: 1/1 = 100%
```

Cả hai số đều đúng **nếu được đặt tên và giải thích đúng**, nhưng giải đáp hai câu hỏi khác nhau:

- Per-attempt: AS/network hiện có đáng tin hay không, retry tốn bao nhiêu?
- Per-logical-call: RS có xác minh được credential sau retry budget hay không?

Không dùng logical-call ratio để che retry storm; luôn theo dõi **attempts per logical call**.

## 17. Ví dụ diễn giải số liệu: tăng inactive có phải tấn công?

Giả sử hai khoảng 5 phút liên tiếp:

| Chỉ số | Bình thường | Bất thường |
|---|---:|---:|
| Received `active:true` | 9.500 | 3.000 |
| Received `active:false` | 500 | 7.000 |
| Valid verdicts | 10.000 | 10.000 |
| Inactive ratio | 5% | 70% |
| AS HTTP 429 | 0 | 10 |
| AS latency p95 | 35 ms | 40 ms |
| Cache miss rate | 40% | 95% |

Tăng inactive thật, nhưng **chưa đủ chứng minh attacker**. Có thể:

- Mobile/SPA release làm client tiếp tục gửi AT hết hạn.
- Refresh token flow hỏng, client retry AT cũ.
- AS vừa revoke một grant family lớn vì incident.
- Một load test hoặc synthetic probe gửi AT test inactive hàng loạt.
- Token-spray attack với random bearer strings.
- Cache rollout làm tăng AS calls cho cùng tokens.

### 17.1. Triangulation (đối chiếu nhiều dấu hiệu)

```text
Inactive spike
  + Cache miss spike
  + High unique request rate
  + Auth 401 spike
  + No AS latency increase
    => investigate client retry/token spraying.

Inactive spike
  + AS revoke events spike
  + No unusual HTTP request flood
    => investigate security/admin revocation rollout.

Inactive spike
  + Deployment start time matches
  + Client refresh errors/429
    => investigate client release and grant handling.
```

**Không log raw tokens để xác minh giả thuyết.** Dùng versioned client release, bounded reason codes, request IDs và AS revocation audit có quyền kiểm soát.

### 17.2. Dựa vào `inactive` không phát hiện được mọi tấn công

Khi attacker đã đánh cắp **token vẫn active**, AS có thể trả `active:true` cho attacker. Inactive metric không chứng minh absence of token theft/replay. Cần kết hợp sender binding (DPoP/mTLS nếu áp dụng), anomaly detection, audit, resource policy và revocation controls.

## 18. Token spraying và cost của metric collection

Attacker có thể gửi mỗi request một random Bearer string để ép RS gọi AS, tạo `active:false` và tiêu tốn AS token-store lookups.

```text
Attacker:
  10,000 unique random Bearer strings / second

RS without protection:
  10,000 introspection HTTP calls / second
  10,000 active:false observations

Naive metrics with token label:
  up to 10,000 new time series / second
```

**Observability không được trở thành DDoS amplifier**:

- Không gắn token/fingerprint/subject/URL raw làm label.
- Giới hạn kích thước Bearer header ở gateway/RS.
- AS/RS rate-limit và concurrency limits theo trusted caller/service, không theo một cache bucket duy nhất cho mỗi random token.
- Dùng HTTP connection/read timeout, bounded retry/jitter và circuit breaker fail closed.
- Đo `rate_limit_rejections_total` tách với `active:false`, vì request bị rate-limit **chưa chắc đã được AS đánh giá**.
- Dùng bounded negative cache theo risk policy; random token spray có thể tạo **cache key cardinality/memory exhaustion** dù không đụng Prometheus.

### 18.1. Đừng gắn source IP trực tiếp vào time-series labels

IP do proxy cung cấp có thể là shared NAT, có header spoofing hoặc thuộc user cá nhân. Nếu cần phân tích abuse, thu thập trong **security event pipeline** có bảo vệ quyền, rate limit ở edge và có retention policy. Prometheus aggregate có thể dùng `ingress_zone`/`client_type_allowlisted` nếu grounded, không dùng IP mỗi request.

### 18.2. Exemplar không phải ngoại lệ cho secrets

Prometheus/OTel exemplars có thể liên kết metric với trace ID, nhưng **không được đưa raw AT/RT/subject/tenant membership vào exemplar labels**. Trace ID chỉ là công cụ điều tra, không xác minh danh tính hoặc quyền.

## 19. Cache: cách tránh metric inactive đếm sai

Một RS có positive/negative introspection cache:

```mermaid
flowchart TD
    A[Incoming API request] --> B[Token fingerprint + trusted cache context]
    B --> C{Cache entry available?}
    C -->|No| M[cache miss]
    M --> H[AS HTTP introspection]
    H --> P[Record genuine HTTP verdict]
    C -->|Yes, active| D[cache hit_positive]
    C -->|Yes, inactive| E[cache hit_negative]
    D --> F[Verify expiry/context/PoP + authorization]
    E --> G[Reject without AS network attempt]
    P --> F
    P --> G
```

### 19.1. Không coi negative cache hit là AS response mới

```text
1 invalid AT:
    first request -> AS active:false
    next 999 requests -> negative-cache hit

Expected counters:
    rs_verdict_inactive_received += 1
    cache_hit_negative += 999
    API authn denied += 1000
```

Nếu một counter `inactive` tăng 1.000, trong khi AS chỉ trả một verdict, **nó đang đếm request-level rejection chứ không phải received introspection verdict**. Không sai nếu đặt tên `api_auth_denied`, nhưng sai nếu gọi đó là `introspection_responses_inactive`.

### 19.2. Positive cache và expiration

RFC 7662 quy định nếu `exp` có mặt thì cached introspection response **không được giữ quá thời điểm token hết hạn**. Test:

```text
AS returned active=true at t0
token exp = t0+2s
configured positive-cache TTL = 30s

effective TTL <= 2s
at t0+3s: no stale cache acceptance
```

**Một cached active:true quá `exp` là security failure**, dù inactive metric thấp đẹp. Vì vậy dashboard còn cần **cache TTL boundary probes và synthetic token expiry-to-denial**; không suy cache đúng chỉ từ inactive ratio.

### 19.3. Negative cache cần TTL và không biến lỗi AS thành inactive

Chỉ cân nhắc cache `active:false` khi đã có **verdict hợp lệ**. Không lưu HTTP 429/timeout/503 như negative verdict. Nếu AS có replica lag, negative-cache quá dài có thể làm AT vừa phát hành vẫn bị từ chối sau khi trạng thái đã đồng bộ.

### 19.4. Cache key phải theo trust context

Cache key không chỉ là `sub` hoặc token hash đơn giản khi nhiều issuers/RS callers/audiences chia sẻ cache. Mô hình:

```text
cache_namespace =
    issuer_alias
  + rs_introspection_caller_identity
  + expected_resource_audience
  + policy_version
  + HMAC_k("introspection:v1:" || raw_access_token)
```

Đây là **conceptual cache key**: HMAC key bảo mật cần quản lý riêng, không log key/raw token và không dùng client-provided issuer/audience làm trusted context. Với DPoP/mTLS, cached introspection metadata **không thay proof verification từng request**.

## 20. Retry, single-flight và metric double counting

Ba cơ chế có tác động khác nhau:

| Cơ chế | Kết quả | Metric cần quan sát |
|---|---|---|
| **Retry** | Một logical call có nhiều HTTP attempts | attempts, errors, final logical outcome |
| **Single-flight** | Nhiều requests cùng token chia sẻ một in-flight HTTP call | waiters/coalesced, one HTTP attempt/verdict |
| **Cache hit** | Không có HTTP attempt mới | cache_event + API decision |

### 20.1. Một HTTP attempt nhận `active:false`, 20 waiters cùng token

```text
20 API requests concurrently
  => 1 shared introspection call
  => AS returns active:false
  => 20 requests denied

Counters:
  http_attempts += 1
  received_inactive_verdict += 1
  requests_coalesced += 19
  api_authentication_denied += 20
```

Nếu một implementation ghi verdict trong callback cho **mỗi waiter**, counter sẽ tăng 20 dù chỉ có một AS response. Điều này **phải được test** và metric contract cần nêu rõ.

### 20.2. Một HTTP attempt bị timeout rồi retry nhận inactive

```text
attempt=1 timeout    -> errors{timeout} +1
attempt=2 HTTP 200   -> verdicts{inactive} +1
final logical result -> token_rejected +1
```

Không ghi `verdict=inactive` cho timeout đầu tiên. Một timeout chưa chứng minh token tồn tại, active, hết hạn hay bị revoke.

### 20.3. Không retry `active:false` vô hạn

RFC 7662 trả inactive verdict có ngữ nghĩa xác nhận token không active/không được phép introspect. Retry khi đã có verdict thường không giúp, có thể gây storm. Nếu client muốn xin AT mới bằng refresh token theo grant, đó là **workflow khác**; không phải cứ retry cùng raw AT cho đến lúc AS trả active.

## 21. Tỷ lệ inactive cần đặt cạnh protected request volume

Giả sử:

```text
RS incoming private API requests: 100,000 / 5m
Cached positive requests:        90,000
Cached negative requests:         5,000
Fresh AS active verdicts:         4,000
Fresh AS inactive verdicts:       1,000
```

Từ fresh verdicts, inactive ratio là **1.000 / 5.000 = 20%**. Nhưng từ total private API requests, tỷ lệ **có verified inactive từ AS mới** chỉ **1%**. Nếu API rejection tính thêm negative cache hits, có thể là **6.000 / 100.000 = 6%**. **Cả ba con số đúng cho ba câu hỏi khác nhau**:

- **20%**: trong những fresh AS verdicts, bao nhiêu là inactive?
- **1%**: trong mọi private requests, bao nhiêu vừa tạo fresh inactive verdict?
- **6%**: trong mọi private requests, bao nhiêu bị từ chối do inactive (fresh hoặc cached) theo ví dụ?

Không đặt tiêu đề dashboard đơn giản là “Token inactive percentage” mà không ghi mẫu số và tầng đo.

## 22. SLO: đo chất lượng introspection thay vì cố giảm mọi inactive

**`active:false` là hành vi đúng và cần thiết** đối với revoked/expired/unknown tokens. Không đặt SLO “inactive rate phải luôn dưới 1%” như một mục tiêu an ninh toàn cục; nó có thể khuyến khích giảm kiểm soát hoặc làm thay đổi cách đếm để đạt chỉ số.

Thay vào đó, đặt các chỉ số **mà AS/RS có khả năng kiểm soát**:

| SLO / invariant | Cách đo | Ý nghĩa |
|---|---|---|
| **Trusted-introspection availability** | Logical calls có verdict schema-valid / logical calls cần xác minh | RS có thể nhận quyết định đáng tin |
| **Introspection latency** | P95/P99 duration của HTTP attempts/logical calls | Chi phí xác thực |
| **Fail-closed invariant** | Synthetic requests với token chưa verified khi AS outage | Không tạo principal nếu chưa có verdict hợp lệ |
| **Expiration-to-denial** | Synthetic token đã hết hạn, đo RS reject ở mọi replica | Không sử dụng AT quá hạn |
| **Revocation-to-denial** | AS revoke test AT, đo đến khi mọi RS deny | Cửa sổ cache/replication |
| **Metric correctness** | HTTP stub fixtures → exact counter deltas | Không đếm AS errors thành inactive |
| **Telemetry privacy** | Canaries/sentinel scans trong logs/metrics/traces | Không rò raw credential |

Các ngưỡng ví dụ:

```text
SLO: >= 99.95% trusted introspection logical calls per 30 days
SLO: introspection p99 < 250ms for a defined service/region
SLO: revoked synthetic AT is denied by all RS <= 5s
Invariant: active=false never produces authenticated principal
Invariant: no raw bearer token in telemetry
```

**Đây là ngưỡng giả định để minh họa**; cần đo baseline, threat model và chi phí hệ thống trước khi áp. Nếu dùng positive cache, revocation SLO phải tương thích TTL, event invalidation, AS replication và consistency.

### 22.1. Một 401 token inactive có phải downtime?

Thường **không**. Khi client đưa một token revoked/hết hạn, RS từ chối là **availability của cơ chế bảo mật đang hoạt động đúng**. Nếu đánh các request 401 đó vào “Service availability errors” như HTTP 500, có thể tạo pager storm và động lực bỏ kiểm soát token.

Tuy nhiên, tăng 401 bất thường có thể gây **UX/client correctness issue** và đáng điều tra. Dùng dashboard/alert **triage** theo baseline và volume, không coi mọi inactive là AS outage.

### 22.2. Availability của API và availability của introspection

Opaque RS có thể fail closed khi AS unavailable. Kết quả có thể là API **không phục vụ** request hợp lệ — security policy đúng nhưng availability giảm. Theo dõi cả:

- AS caller HTTP connection/latency/error rates.
- Tỷ lệ private API requests có verified result (cache hoặc fresh).
- HTTP 503/401 distribution theo error mapping đã kiểm thử.
- Cảnh báo quá tải cache/AS và client retries.

**Không đổi fail-closed thành fail-open để đạt availability SLO.** Thay vào đó cải thiện AS HA, bounded cache TTL, rate limits và retry budgets.

## 23. Thiết kế cảnh báo với ngưỡng, baseline và traffic floor

Một inactive spike cần ít nhất **hai điều kiện**:

1. Tỷ lệ hoặc tốc độ `active:false` vượt baseline.
2. Có **đủ volume** và AS còn đủ healthy để đo verdict đáng tin.

### 23.1. Ví dụ Prometheus alert cho inactive spike

```yaml
groups:
  - name: oauth-opaque-introspection
    rules:
      - alert: OpaqueTokenInactiveSpike
        expr: |
          (
            (
              sum by (resource_server) (
                rate(oauth_introspection_verdicts_total{
                  verdict="inactive"
                }[10m])
              )
              /
              sum by (resource_server) (
                rate(oauth_introspection_verdicts_total{
                  verdict=~"active|inactive"
                }[10m])
              )
            ) > 0.30
          )
          and on (resource_server)
          (
            sum by (resource_server) (
              increase(oauth_introspection_verdicts_total{
                verdict=~"active|inactive"
              }[10m])
            ) > 200
          )
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Unexpected increase in inactive introspection verdicts"
          description: "Check client refresh, AS revocations and token spraying."
```

**`0.30`, `200/10m` và `for:10m` chỉ minh họa**, không phải recommended universal thresholds. Threshold dùng thực tế cần dựa baseline theo service/region/client releases. Với AS đang 503, cần alert riêng; tỷ lệ inactive có thể không đo được.

### 23.2. Cảnh báo lỗi AS riêng

```yaml
- alert: OpaqueIntrospectionDependencyFailure
  expr: |
    (
      sum by (resource_server) (
        rate(oauth_introspection_errors_total[5m])
      )
      /
      sum by (resource_server) (
        rate(oauth_introspection_http_attempts_total[5m])
      )
    ) > 0.05
  for: 5m
  labels:
    severity: critical
  annotations:
    summary: "Introspection dependency errors exceed the configured budget"
```

Mẫu này giả định `oauth_introspection_errors_total` **mỗi failed attempt tăng đúng một lần**. Thêm traffic floor và gating scrape health trong production để tránh lỗi số lượng ít; **không dùng threshold 5% vô điều kiện**.

### 23.3. Alert fatigue và expected security events

Inactive có thể tăng trong:

- Planned AS grant/session revocation.
- Rotation hoặc logout-all incident response.
- Expiration policy thay đổi theo thông báo.
- Synthetic load/chaos test được phê duyệt.
- Client rollout/rollback.

Hệ alert nên có **maintenance/change context** và escalation hợp lý. Đừng suppress mọi inactive spike quanh deploy; hãy phân biệt expected change với unexplained abuse bằng evidence.

### 23.4. Tránh alert theo raw client ID không giới hạn

Với hệ nhiều OAuth clients, có thể chỉ alert theo `client_tier` hoặc `app_family` đã allowlist, hoặc tập client IDs có cardinality được quản lý và privacy review. Không tự thêm `client_id` từ arbitrary token metadata vào mọi metric; khi inactive, metadata này có thể **không tồn tại**.

## 24. Dashboard: sắp xếp từ health đến nguyên nhân

Một dashboard hữu ích có các vùng theo thứ tự điều tra:

| Vùng | Panel chính | Câu hỏi |
|---|---|---|
| **A. Traffic** | Private API RPS, AS introspection calls, cache hit/miss | Có tăng traffic hay chỉ tăng misses? |
| **B. Verdicts** | Active/inactive per second, inactive ratio, 5m/1h baseline | AS đang trả nhiều inactive hơn không? |
| **C. Availability** | AS HTTP 401/403/429/5xx, timeout, TLS failures | Có đang thiếu trusted verdict? |
| **D. Latency** | HTTP attempt p50/p95/p99, inflight calls, pool wait | AS/network có chậm không? |
| **E. Security decisions** | RS token rejects, wrong audience, insufficient scope, tenant denials | Lỗi nằm ở token hay ở policy sau introspection? |
| **F. Cache** | Positive/negative hits, TTL cap, evictions, stale-hit prevented | Cache có thay đổi cách quan sát không? |
| **G. Freshness** | Synthetic expiry/revoke-to-denial, AS replica lag | Token hết hạn/thu hồi có bị chặn đúng không? |
| **H. Changes** | AS/RS/client deployment marker, key rotation, grant revocation event counts | Có change nào trùng thời điểm? |

### 24.1. Dashboard phải ghi đơn vị và tên chính xác

Không dùng panel `“Token inactive: 10.000”` mà không giải thích 10.000 là:

- 10.000 AS inactive **responses**,
- 10.000 API **requests** bị reject,
- 10.000 negative-cache **hits**,
- hay 10.000 distinct tokens.

Đặt tên rõ: **“RS-observed inactive introspection verdicts / 5m (not unique tokens)”**. Nếu cần hội tụ AS/RS, cho thấy cả hai panels song song với logic đo khác nhau.

### 24.2. No-data khác zero

Nếu Prometheus mất scrape, AS 503 liên tục hoặc RS không gọi introspection do cache:

- Metric không xuất hiện **không đồng nghĩa số inactive bằng 0**.
- Dashboard cần `up`/scrape health và expected-traffic panel.
- Khi không đủ samples, hiển thị **No Data / Insufficient Volume** thay vì “0% inactive”.

### 24.3. Dùng annotation deployment thay label version không giới hạn

Phiên bản deploy có thể nhiều, tăng time series. Ưu tiên dashboard event/annotation với rollout timestamp hoặc label deployment group hữu hạn; không gắn Git commit SHA vào mọi counter vĩnh viễn nếu không có budget.

## 25. Traces: kết nối một request với introspection call mà không lộ token

Một trace cho protected API request có thể gồm:

```text
Trace root: GET /api/orders/:orderId
  Span: Bearer authentication
    Span: AS introspection HTTP call
      attributes:
        oauth.resource_server = "orders-api"
        oauth.issuer_alias = "primary-as"
        oauth.introspection.http_result = "200"
        oauth.introspection.verdict = "inactive"
        oauth.introspection.cache_state = "miss"
  Span: Authorization decision
    attributes:
        auth.decision = "deny"
        auth.reason_code = "token_inactive"
```

Đây là **đề xuất custom tracing attributes**, không phải tất cả đều là OTel semantic convention chuẩn. **Không** ghi:

- `http.request.header.authorization` hoặc form body `token=...`.
- Full introspection JSON (có thể có `sub`, `aud`, `tenant_id`).
- Client secret, mTLS key/certificate private material, RT.
- Raw user ID, tenant membership list, email hoặc token fingerprint vào span attrs.

### 25.1. Span correlation bằng trace ID

`trace_id`/`request_id` có thể nối metrics ↔ logs ↔ traces **trong hệ thống kiểm soát truy cập**, không cần log bearer token. Trace ID có cardinality cao nên **không dùng làm Prometheus metric label**. Một số dashboards hỗ trợ exemplars an toàn nếu hạ tầng được cấu hình; chỉ liên kết trace ID, không kèm user/token.

### 25.2. Không tin thông tin identity từ `traceparent`

W3C `traceparent` và custom headers của client có thể dùng cho distributed tracing, **không phải nguồn chứng thực user/tenant**. Một trace hiển thị “caller=orders-rs” trong header do client tự nhập không cấp quyền introspection.

### 25.3. Traces sampling có thể làm lệch đếm

Sampling 1% traces có thể đủ chẩn đoán latency, nhưng **không được lấy số spans sampled làm counter inactive toàn hệ** nếu không có statistical accounting đúng. Metrics counters nên ghi ở local registry theo mọi events, còn tracing sampling là quyết định riêng.

## 26. Structured logs: một reason code vừa đủ, không có credential

Một event API auth failure:

```json
{
  "timestamp": "2030-01-01T00:05:00Z",
  "request_id": "req-test-123",
  "resource_server": "orders-api",
  "trusted_issuer_alias": "primary-as",
  "route_template": "/api/orders/:orderId",
  "authentication_decision": "deny",
  "reason_code": "TOKEN_INACTIVE",
  "http_status": 401
}
```

Nếu AS trả HTTP 401, event nên khác:

```json
{
  "request_id": "req-test-124",
  "resource_server": "orders-api",
  "authentication_decision": "deny",
  "reason_code": "AS_CALLER_AUTH_FAILED",
  "dependency_status": 401
}
```

**Không gán `reason_code="EXPIRED"` khi RS chỉ thấy `active:false`**. Vì cả token unknown/revoked/blocked caller có thể trả inactive, reason `TOKEN_INACTIVE` là đủ đúng ở RS. Nếu AS có internal audit biết chính xác, giữ record đó ở nơi được phân quyền.

### 26.1. Log correlation không cần token fingerprint

Request ID từ trusted middleware + AS caller alias + normalized route + timestamp có thể giúp tìm incident. Nếu AS/RS thực sự cần liên kết từng token cho forensics, cân nhắc **short-lived keyed HMAC token fingerprint** trong audit storage riêng, có rotation/retention/access controls, không dùng raw token hay plain SHA-256 và **không đưa fingerprint lên metrics labels**. Không triển khai token fingerprint chỉ vì dashboard có thể drilldown đẹp hơn.

### 26.2. Không log exception message mù quáng

HTTP libraries/debuggers có thể đưa Authorization header, query string hoặc request form vào exception. Khi ghi `exception.getMessage()` hoặc logger HTTP wire debug, phải kiểm tra redaction. Nên log **error class enum**, status và request ID, không log payload bearer hoặc credentials.

## 27. Metrics từ AS có thể chứa lý do nội bộ — phải quản trị truy cập

Một AS source-of-truth có thể dùng:

```text
as_token_lifecycle_denials_total{
  reason="expired|revoked|unknown|grant_disabled|caller_not_allowed"
}
```

Nhưng metrics này có **security/privacy sensitivity** cao hơn RS aggregate vì nó có thể tiết lộ sự kiện revoke, policy và đôi khi loại token tồn tại. Chỉ xuất ở **internal observability realm** có RBAC, mTLS/network isolation và retention rõ; không forward cho tenant/customer dashboard một cách tự động.

### 27.1. Reason precedence không phải chân lý duy nhất

Một token vừa hết hạn, vừa revoked, và caller không được phép introspect. Nếu AS chỉ ghi một reason, phải có **thứ tự evaluation ổn định** và tên `primary_reason`, không quảng cáo đó là nguyên nhân duy nhất. Nếu AS không muốn tiết lộ token existence cho caller, nó có thể intentionally phân loại `not_visible` trước khi lookup, theo threat model.

### 27.2. Reason labels không nên dựa trên raw exception class name

Exception names có thể thay theo framework/SDK version và chứa tình trạng nhạy cảm. Dùng enum ổn định như `expired`, `revoked`, `invalid_caller` khi có nguồn sự thật, và kiểm tra mapping bằng tests. Không dùng `exception.toString()` làm label.

## 28. Multi-tenant: tại sao không thể luôn đếm inactive theo tenant?

Một response inactive theo RFC 7662 thường chỉ có:

```json
{"active":false}
```

**Không có `tenant_id`, `sub` hay `aud` đáng tin để RS gắn nhãn**, bởi AS có thể chủ động không tiết lộ metadata của token. RS cũng không thể giải mã raw opaque token để biết tenant.

### 28.1. Không suy tenant từ URL/header để gắn lên token verdict

Client có thể gửi:

```http
GET /api/tenants/tenant-red/orders HTTP/1.1
X-Tenant-ID: tenant-red
Authorization: Bearer <AT_UNKNOWN>
```

Nếu token inactive, route tenant là **client-selected target**, không phải verified tenant identity. Gắn `tenant_id="tenant-red"` vào inactive-token metric dễ khiến người đọc tin token thuộc Red dù có thể là random token/attacker spray.

### 28.2. Nếu cần telemetry theo tenant

Tách:

- `requested_tenant_context` (untrusted, không cho metrics label không giới hạn);
- `verified_tenant_id` (chỉ sau AS active:true và domain validation);
- `AS-authoritative token tenant` nếu AS biết và privacy policy cho phép internal audit.

**Không trộn ba trường này**; dữ liệu không được kiểm chứng không tự trở thành identity nhờ được ghi vào dashboard.

### 28.3. Tenant-specific policy denies khác AS inactive

Một AT active nhưng chỉ được phép Blue; user gửi request đến Red. RS reject `WRONG_TENANT`, **không tăng `verdict="inactive"`** nếu introspection trả active:true.

## 29. Nhiều Resource Servers và nhiều Authorization Servers

```text
Orders RS  --introspection--> Primary AS
Payments RS --introspection--> Primary AS
Inventory RS --introspection--> Regional AS
```

Cùng client/AT có thể tạo observations khác nhau do:

- Audience restriction khác nhau.
- AS per-RS caller authorization và caller-specific introspection visibility.
- Regional replication/token state lag.
- Cache TTL khác nhau.
- Distinct secrets và rotation deadlines của RS callers.

### 29.1. Nhãn `issuer_alias` từ trusted config

Không để client truyền `X-Issuer: https://attacker.example.test` rồi RS chọn endpoint và gắn label arbitrary. Với opaque token, không tự tin decode issuer từ token string. Chỉ gọi AS endpoints nằm trong trusted registry, phân quyền client/tenant routing; label là **alias bounded** của registry.

### 29.2. AS và RS counts không nên cộng nếu chúng có overlap

Nếu AS ghi 100 inactive decisions và RS ghi 100 received inactive verdicts cho cùng 100 calls, **tổng không phải 200 tokens inactive**. Dashboard có thể so độ lệch nếu có cùng time window/topology (AS sent vs RS observed), nhưng phải chú thích asynchronous scrape delays và connection loss.

### 29.3. Bảo vệ số liệu khỏi collisions

Hai AS có thể phát hành bearer strings trông giống nhau hoặc subjects trùng nhau; telemetry không dùng raw token/sub để tự join. Cần issuer namespace/RS caller context trong hệ event analytics được kiểm soát, và **không suy issuer từ client header**.

## 30. Unit test metric recorder phía AS với Micrometer

Metric correctness cần **assert increment chính xác**, không chỉ kiểm tra code không ném exception. `SimpleMeterRegistry` hữu ích vì giữ counters trong bộ nhớ, không cần Prometheus server.

### 30.1. JUnit 5: mỗi verdict tăng đúng một lần

```java
package com.example.authorization.observability;

import static org.junit.jupiter.api.Assertions.assertEquals;

import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class AsIntrospectionMetricsTest {

    @Test
    void countsExactlyOneOutcomeForEachCreatedVerdict() {
        try (var registry = new SimpleMeterRegistry()) {
            var metrics = new AsIntrospectionMetrics(
                registry, "orders-rs");

            metrics.record(false);
            metrics.record(true);
            metrics.record(false);

            assertEquals(2.0,
                registry.get("oauth.as.introspection.verdicts")
                    .tags("caller_group", "orders-rs",
                          "verdict", "inactive")
                    .counter().count());

            assertEquals(1.0,
                registry.get("oauth.as.introspection.verdicts")
                    .tags("caller_group", "orders-rs",
                          "verdict", "active")
                    .counter().count());
        }
    }
}
```

Đây là test **recorder** đã định nghĩa ở mục 8, không tự tạo AS token/grant evaluation. Test AS business flow phải bảo đảm `metrics.record(false)` chỉ được gọi khi **trả response active:false**, không gọi trong HTTP 401/429/5xx exception paths.

### 30.2. Test không ghi reason khi AS không biết

```text
Given:
  unknown token
When:
  AS returns {"active":false}
Then:
  as_introspection_verdict{inactive} increments 1
  no fabricated reason "expired"
  no token identifier in labels
```

Nếu AS có internal reason recording, unit test cần mô phỏng token **vừa revoked vừa expired** và assert precedence được document, không để mỗi refactor chuyển reason ngẫu nhiên.

## 31. Unit test RS wrapper: rejected không phải AS inactive

`MeteredOpaqueTokenIntrospector` ở mục 9 chỉ biết outcome của delegate.

```java
package com.example.orders.observability;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OAuth2IntrospectionException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class MeteredOpaqueTokenIntrospectorTest {

    private static final String METRIC =
        "oauth.rs.introspector.outcomes";

    @Test
    void successfulDelegateProducesPrincipalReturnedNotInactive() {
        try (var registry = new SimpleMeterRegistry()) {
            OpaqueTokenIntrospector trustedFake = token ->
                new DefaultOAuth2AuthenticatedPrincipal(
                    "customer-123",
                    Map.of("sub", "customer-123"),
                    List.of());

            var metered = new MeteredOpaqueTokenIntrospector(
                trustedFake, registry, "orders-api");

            metered.introspect("AT_TEST_ONLY");

            assertEquals(1.0,
                registry.get(METRIC)
                    .tags("resource_server", "orders-api",
                          "outcome", "principal_returned")
                    .counter().count());
        }
    }

    @Test
    void badOpaqueTokenCountsAsRejectionNotProvenAsInactive() {
        try (var registry = new SimpleMeterRegistry()) {
            OpaqueTokenIntrospector delegate = token -> {
                throw new BadOpaqueTokenException("invalid_token");
            };

            var metered = new MeteredOpaqueTokenIntrospector(
                delegate, registry, "orders-api");

            assertThrows(BadOpaqueTokenException.class,
                () -> metered.introspect("AT_TEST_INVALID"));

            assertEquals(1.0,
                registry.get(METRIC)
                    .tags("resource_server", "orders-api",
                          "outcome", "token_rejected")
                    .counter().count());
        }
    }

    @Test
    void dependencyErrorIsNotTokenInactive() {
        try (var registry = new SimpleMeterRegistry()) {
            OpaqueTokenIntrospector delegate = token -> {
                throw new OAuth2IntrospectionException("AS unavailable");
            };

            var metered = new MeteredOpaqueTokenIntrospector(
                delegate, registry, "orders-api");

            assertThrows(OAuth2IntrospectionException.class,
                () -> metered.introspect("AT_TEST_ANY"));

            assertEquals(1.0,
                registry.get(METRIC)
                    .tags("resource_server", "orders-api",
                          "outcome", "introspection_failed")
                    .counter().count());

            assertEquals(0.0,
                registry.get(METRIC)
                    .tags("resource_server", "orders-api",
                          "outcome", "token_rejected")
                    .counter().count());
        }
    }
}
```

**Đây là unit test của wrapper**, không kiểm tra HTTP AS status, parsed `active` hoặc production OAuth policy. Delegate fake chỉ giúp xác định **counter đúng loại exception và không swallow lỗi**. Những tests chạy trên version thực tế còn phải xét subclass/wrapped exceptions do HTTP client/proxy library đưa ra.

### 31.1. Khi custom audience decorator cũng ném `BadOpaqueTokenException`

Test:

```text
AS response: 200 active=true, aud=payments
RS: orders-api expected aud=orders
Audience guard: reject

Expected:
  raw AS verdicts{active} +1
  RS local_denials{wrong_audience} +1
  wrapper token_rejected +1 (if wrapper surrounds guard)
  raw AS verdicts{inactive} +0
```

Nếu test chỉ assert `token_rejected == 1`, nó chưa chứng minh hệ đã phân biệt local policy với AS inactive. Đây là case nên có để phát hiện double counting.

## 32. Kiểm thử strict parser `active`: boolean, không ép kiểu

Một telemetry parser cần **phân biệt JSON boolean `false`** với các dạng sai:

```json
{"active":false}
```

```json
{"active":"false"}
```

```json
{"active":0}
```

```json
{"error":"temporarily_unavailable"}
```

Nếu dùng Jackson, một lớp **đọc response body đã được HTTP client xác minh** có thể:

```java
package com.example.orders.observability;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;

public final class IntrospectionVerdictRecorder {

    private final ObjectMapper json;
    private final Counter active;
    private final Counter inactive;
    private final Counter invalidSchema;

    public IntrospectionVerdictRecorder(
            ObjectMapper json,
            MeterRegistry registry) {
        this.json = json;
        String verdictMetric = "oauth.introspection.verdicts";
        this.active = Counter.builder(verdictMetric)
            .tag("resource_server", "orders-api")
            .tag("verdict", "active")
            .register(registry);
        this.inactive = Counter.builder(verdictMetric)
            .tag("resource_server", "orders-api")
            .tag("verdict", "inactive")
            .register(registry);
        this.invalidSchema =
            Counter.builder("oauth.introspection.protocol.errors")
                .tag("resource_server", "orders-api")
                .tag("error_class", "invalid_active_type")
                .register(registry);
    }

    // Chỉ gọi sau HTTP 200 từ trusted introspection endpoint.
    public boolean parseAndRecord(String responseBody)
            throws JsonProcessingException {

        JsonNode root = json.readTree(responseBody);
        JsonNode flag = root == null ? null : root.get("active");

        if (root == null || !root.isObject()
                || flag == null || !flag.isBoolean()) {
            invalidSchema.increment();
            throw new IllegalArgumentException(
                "Invalid introspection response");
        }
        boolean verdict = flag.booleanValue();
        if (verdict) {
            active.increment();
        } else {
            inactive.increment();
        }
        return verdict;
    }
}
```

**Giới hạn mẫu code:** Đây là **parser/telemetry component minh họa**, không phải replacement cho Spring `SpringOpaqueTokenIntrospector`. Chỉ gọi trong **trusted HTTP 200 response handling** sau khi endpoint/TLS/RS caller contract được xác minh, và chỉ **một lần cho mỗi response**. Chưa xử lý size/depth limits, duplicate JSON keys, invalid UTF-8, streaming body hay toàn bộ metadata claims; production AS parser cần kiểm tra những điều đó. Nếu Jackson ném `JsonProcessingException` trước schema validation, integration layer phải ghi `protocol_error` **một lần**, không bỏ qua và không gộp vào inactive. Không log `responseBody`.

### 32.1. JUnit kiểm tra counter delta

```java
package com.example.orders.observability;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import com.fasterxml.jackson.databind.ObjectMapper;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class IntrospectionVerdictRecorderTest {

    @Test
    void countsOnlyActualBooleanFalseAsInactive() throws Exception {
        try (var registry = new SimpleMeterRegistry()) {
            var recorder = new IntrospectionVerdictRecorder(
                new ObjectMapper(), registry);

            recorder.parseAndRecord("{\"active\":false}");
            assertThrows(IllegalArgumentException.class,
                () -> recorder.parseAndRecord("{\"active\":\"false\"}"));
            assertThrows(IllegalArgumentException.class,
                () -> recorder.parseAndRecord("{\"active\":0}"));

            assertEquals(1.0,
                registry.get("oauth.introspection.verdicts")
                    .tags("resource_server", "orders-api",
                          "verdict", "inactive")
                    .counter().count());
            assertEquals(2.0,
                registry.get("oauth.introspection.protocol.errors")
                    .tag("error_class", "invalid_active_type")
                    .counter().count());
        }
    }
}
```

Test này chứng minh **boolean parsing + metric deltas**. Để chứng minh **HTTP 401/429/5xx không đi qua parser**, cần integration test HTTP transport với AS stub/MockWebServer; không gọi parser trực tiếp trên HTTP 401 rồi coi đó là network test.

### 32.2. Không cho parser mở rộng quyền

`parseAndRecord` trả boolean **không tự tạo OAuth principal**. Khi nó trả true, Resource Server còn phải kiểm tra `aud`, `scope`, `exp` (theo contract), `tenant_id` và sender binding. Parser trả false → tuyệt đối không tạo Authentication. Nếu serializer của AS trả malformed body, fail closed.

## 33. HTTP integration tests: một matrix phân biệt các loại outcome

Với Spring Boot/Spring Security, nên dùng **real Bearer header + real Resource Server filter/provider**, và **mock AS qua HTTP** (WireMock/MockWebServer), không chỉ `MockMvc.with(opaqueToken())`.

### 33.1. Fixtures và expected counter deltas

| AS stub response | Received verdict inactive | Error metric | API behavior |
|---|---:|---|---|
| `200 {"active":true,...}` | +0 | Không | Có thể 200 sau aud/scope/object checks |
| `200 {"active":false}` | **+1** | Không | Không tạo principal; thường 401 |
| `200 {"active":"false"}` | +0 | `protocol_error +1` | Fail closed |
| `200 {}` | +0 | `protocol_error +1` | Fail closed |
| `200` malformed JSON | +0 | `json_parse_error +1` | Fail closed |
| AS HTTP `401` | +0 | `as_http_401 +1` | Fail closed; lỗi RS caller |
| AS HTTP `403` | +0 | `as_http_403 +1` | Fail closed |
| AS HTTP `429` | +0 | `as_http_429 +1` | Fail closed |
| AS HTTP `500` | +0 | `as_http_5xx +1` | Fail closed |
| AS HTTP `503` | +0 | `as_http_5xx +1` | Fail closed |
| Connect timeout | +0 | `timeout +1` | Fail closed |
| TLS hostname verification fail | +0 | `tls_error +1` | Fail closed |

**Expected deltas chỉ áp dụng cho instrumentation đã nối đúng transport/parser**, không phải metrics Spring mặc định. Nếu custom Java `IntrospectionVerdictRecorder` được gọi một lần trên HTTP 200, test có thể assert đúng deltas; nếu wrapper only đo `token_rejected` thì không được tự đòi `raw inactive verdict` counter xuất hiện.

### 33.2. Bước test cụ thể

1. Khởi động test AS stub ở loopback với response đã định.
2. Cấu hình RS introspection URI/RS test credential trỏ vào stub.
3. Gửi request `Authorization: Bearer AT_TEST_INACTIVE`, **không dùng `with(opaqueToken())`**.
4. Assert stub nhận `POST /introspect` và form có test token; **không in token ra logs**.
5. Assert HTTP status của protected API theo `AuthenticationEntryPoint` thực.
6. Assert controller/DB mutation không được gọi khi inactive.
7. Assert **in-memory `MeterRegistry`** có delta đúng 1 inactive verdict, nếu parser instrumentation được nối.
8. Đổi stub sang HTTP 401, 429, 503 và timeout; assert **inactive delta = 0**, error delta = 1.
9. Thử HTTP retry; assert attempt count tăng theo attempts, verdict count chỉ tăng theo real parsed responses.
10. Assert raw token/RS secret không xuất hiện trong telemetry.

### 33.3. Test đã bật cache

Chạy hai request cùng `AT_TEST_INACTIVE`:

```text
first request:
  cache miss
  AS response active:false
  verdict inactive +1
  API denied +1

second request within approved negative-cache TTL:
  cache hit_negative +1
  AS no new HTTP request
  verdict inactive +0
  API denied +1
```

Nếu token không được cache negative theo policy, second request có thể gọi AS lần nữa. Test expectation phải phản ánh cache implementation đang chạy; không giả định Spring Security mặc định cache introspection.

### 33.4. Cẩn thận với test `opaqueToken()`

`SecurityMockMvcRequestPostProcessors.opaqueToken()` tạo preauthenticated `BearerTokenAuthentication` cho test authorization. Nó không buộc HTTP `/introspect` chạy; do đó **không dùng helper này để assert AS inactive metric**. Dùng nó để test mapping scope/tenant, rồi test AS metrics ở HTTP layer riêng.

## 34. Test giới hạn cardinality và không ghi raw token

Không đủ nếu code có `MeterRegistry` và label tưởng chừng an toàn. Cần thử **dữ liệu attacker-controlled** để chứng minh series count vẫn bị chặn.

### 34.1. Định nghĩa ngân sách series

Giả sử service cho:

```text
resource_server: 5 values
issuer_alias:    3 values
region:          4 values
verdict:         2 values

Expected upper bound for this metric:
    5 × 3 × 4 × 2 = 120 series
```

Đó là **budget ví dụ**. Khi thêm labels, tính lại số combinations và chi phí histogram buckets, process replicas, retention, scrape interval.

### 34.2. Negative test cố tình đưa 10.000 tokens khác nhau

```text
Given:
  10,000 fake bearer strings, each unique
  one RS name, one trusted issuer alias
  2 allowed verdict values

When:
  10,000 responses are classified/instrumented

Then:
  verdict series count remains <= 2
  no time series includes token value or token fingerprint
  app memory does not grow linearly with unique token strings
```

Nếu code dùng `Counter.builder(...).tag("token",rawToken)`, test phải FAIL vì tạo metric series cho từng token. Đừng cố “fix” bằng plain SHA-256 token làm label: nó vẫn tạo series theo token và có thể cho phép correlation.

### 34.3. Bảo vệ bằng MeterFilter và allowlist

Micrometer `MeterFilter` có thể giúp đặt upper bound cho tags hoặc từ chối meters, nhưng **nên thiết kế code không bao giờ nhận untrusted label trước**. MeterFilter không làm lộ token đã bị đưa vào instrumentation biến mất khỏi source logs/traces, và cap đầy có thể làm mất khả năng quan sát. Cần test **both label hygiene and series budget**, không chỉ cardinality cap.

### 34.4. Test telemetry privacy bằng token sentinel

Trong CI/staging, gửi một credential giả có chuỗi dễ nhận biết:

```text
AT_TEST_SENTINEL_MUST_NOT_APPEAR_41A3
```

Sau test, kiểm tra:

- `/actuator/prometheus` không chứa sentinel.
- Structured logs và traces không chứa sentinel.
- AS HTTP request body không được dump trong debug/error logs.
- `AuthenticationEntryPoint`/error body không phản chiếu token.
- Không có token/secret trong annotations/exemplars.

Đừng dùng raw production bearer AT hoặc client secret làm sentinel.

## 35. Unit test kết hợp: một API request có thể tạo nhiều loại metric

Lập **event accounting table** trước khi viết integration tests:

| Scenario | HTTP attempts | Valid verdicts | Cache hits | API denied | Local authorization deny |
|---|---:|---:|---:|---:|---:|
| Một AT active, cache miss, request được cho qua | 1 | 1 active | 0 | 0 | 0 |
| Một AT inactive, cache miss, request bị từ chối | 1 | 1 inactive | 0 | 1 | 0 |
| Một AT inactive, negative-cache hit | 0 | 0 | 1 negative | 1 | 0 |
| AS 503, không retry, không cache | 1 | 0 | 0 | 1 do dependency | 0 |
| AS 503 rồi retry 200 inactive | 2 | 1 inactive | 0 | 1 | 0 |
| AS 200 active, sai audience | 1 | 1 active | 0 | 1 local authn/policy | 1 wrong-audience |
| AS 200 active, thiếu scope | 1 | 1 active | 0 | 1 authorization | 1 insufficient-scope |
| 20 concurrent requests single-flight, inactive | 1 | 1 inactive | 0 | 20 | 0 |

**Số đếm là mong đợi của mô hình cụ thể**, giả định một lần xác minh per request, không có requests ẩn hoặc middleware khác. Nếu Spring filter thực tế có nhiều security chains/dispatches, test phải đo đúng boundary và không lặng lẽ tăng mỗi metric khi exception được xử lý lại.

### 35.1. Không dùng metric AS inactive làm đại diện HTTP 401 của API

Một API request có thể bị 401 **trước introspection** vì thiếu Authorization header. `API 401` có thể lớn hơn `AS inactive` mà không có lỗi. Ngược lại, một AS introspection result có thể được reuse cho nhiều API requests do single-flight; đếm hai tầng không bằng nhau là bình thường.

### 35.2. Không dùng số lỗi HTTP thay cho số requests thất bại

Một request có 3 retries lỗi rồi cuối cùng thành công:

```text
http_errors += 3
logical_authentication_failure += 0
logical_authentication_success += 1
```

Nếu dashboard nói “300% request failure” khi tính 3 failed attempts / 1 logical request, đó là **sai mẫu số**. Có thể báo **3 errors per logical call**, nhưng không gọi đó là 300% failed user requests.

## 36. Synthetic probe kiểm tra expiration-to-denial và revoke-to-denial

Inactive metric chỉ đo AS verdict được quan sát, không chứng minh hết hạn/revocation được áp kịp ở mọi RS. Dùng **synthetic credentials** được tạo trong test tenant/account tách khỏi production data.

### 36.1. Expiration-to-denial probe

```mermaid
sequenceDiagram
    autonumber
    participant P as Synthetic Probe
    participant A as Authorization Server
    participant R as Resource Server
    P->>A: Obtain test opaque AT, short configured lifetime
    A-->>P: AT_TEST with expiration known to test framework
    P->>R: Request before expiration
    R-->>P: Allowed if valid grant/policy
    Note over P: Controlled wait/clock advancement in test environment
    P->>R: Request at/after expiration
    R-->>P: Denied
    P->>P: Record expiration-to-denial safety result
```

Với AS tự xây có injectable `Clock`, kiểm thử exact `exp-ε`/`exp`/`exp+ε` bằng test clock. Với external AS không có test clock, có thể dùng short-lived test AT trong môi trường thử nghiệm hợp lệ, **không đổi giờ OS của production/CI shared host**.

**Quan trọng:** Probe phải xác định **thời điểm authentication được thực hiện**, không chỉ nhìn request kết thúc sau expiration. Một request bắt đầu hợp lệ trước exp có thể hoàn tất sau exp nếu policy không yêu cầu transaction-level recheck.

### 36.2. Revocation-to-denial probe

```text
1. AS issues AT_PROBE with correct audience/scope.
2. Probe confirms RS initially accepts it.
3. AS revokes AT_PROBE at timestamp T0.
4. Probe sends safe idempotent requests via each RS replica/region.
5. Record earliest denial and latest acceptance.
6. Assert all instances deny within approved SLO.
7. Never reuse test AT for production business actions.
```

Không coi **HTTP 503/AS outage** là bằng chứng đúng rằng revocation đã được AS áp: RS có thể fail closed do dependency error, chứ chưa phản ánh revoke. Probe cần phân biệt **token verdict inactive** và **không verify được**.

### 36.3. Probe không được làm tăng cảnh báo giả

Đánh dấu synthetic clients ở **allowlisted test profile** của AS/RS, có metric namespace/label nhóm hữu hạn để filter trong dashboard nếu được phép. Không gắn raw AT hoặc arbitrary test-run ID thành label; chạy probe với rate/limits an toàn và ghi rõ planned test window.

### 36.4. Khi AS trả active:false do caller không được phép

Nếu probe mất RS caller permission rồi nhận inactive, nó có thể “pass” revoke-to-denial giả. Cần kiểm tra probe có **healthy authorization path** trước revoke, và AS status/caller policy vẫn khỏe sau đó. Khi đo revocation SLO, phân biệt từ chối bởi **target token state** và từ chối do **dependency/caller**.

## 37. Runbook: inactive verdict đột ngột tăng

Một playbook nên đi từ **định nghĩa metric → tính hợp lệ của mẫu → xác minh nguyên nhân**.

### 37.1. Bước 1 — Xác minh bộ đếm

1. Xác định metric là **AS decision**, **RS received verdict**, hay **API rejection**.
2. Kiểm tra labels `verdict=inactive` chỉ tăng khi nhận JSON boolean false.
3. Kiểm tra scrape health, counter resets, deployment/restart timestamps.
4. Kiểm tra traffic floor và denominator có đủ samples.
5. Kiểm tra có rollout cache/retry/single-flight làm thay đổi số AS calls không.

### 37.2. Bước 2 — Kiểm tra AS health và dependency errors

6. Xem HTTP 401/403/429/5xx/timeout và p95/p99.
7. Nếu AS caller 401 tăng, kiểm tra secret rotation và RS caller permissions.
8. Nếu 429/5xx tăng, điều tra AS quota, pool limits, retry storms.
9. Nếu ít valid verdicts vì AS outage, **không gọi tỷ lệ inactive thấp là khỏe**.

### 37.3. Bước 3 — Đối chiếu hành vi client và AS lifecycle

10. Có client release, logout-all, forced revocation hoặc key/secret rotation không?
11. Có tăng protected API RPS hoặc 401 `invalid_token` không?
12. Có refresh token rotation/reuse detection khiến client dùng AT cũ liên tục không?
13. Có synthetic probes hoặc load test được lên lịch không?
14. AS có internal aggregate revoke/expired events tăng không? **Đừng dùng RS inactive làm lý do chính xác**.

### 37.4. Bước 4 — Tìm dấu hiệu abuse mà không lộ secrets

15. Kiểm tra edge rate limit, bot/token spray signals theo **aggregate an toàn**.
16. Kiểm tra HTTP attempts per logical call và cache miss rate.
17. Kiểm tra AS token-store lookup latency/DB CPU/network.
18. Nếu nghi token bị lộ, chuyển sang incident-response workflow; kiểm tra revocation, sender-constrained token, DPoP/mTLS và audit bằng quyền phù hợp.
19. Không tăng debug logging full `Authorization`/`token` form body để “biết chính xác ai”.

### 37.5. Bước 5 — Đánh giá khắc phục

20. Sau khi sửa client/AS/rate limiting, theo dõi **inactive ratio + AS errors + cache hits** cùng lúc.
21. Chạy smoke test AS `active:false` và dependency HTTP 401/429 classification.
22. Kiểm tra authentication fail closed và không có protected side effects.
23. Xác nhận telemetry không chứa token sau khi bật các debug flags tạm thời.

## 38. Kịch bản sự cố A: mobile app tiếp tục dùng access token hết hạn

### 38.1. Triệu chứng

```text
13:00 Mobile client release vNext
13:05 RS observed inactive verdict rate x8
13:06 API 401 invalid_token rate x7
13:07 AS latency/p95 normal, AS 429 near zero
13:10 Mobile refresh/token endpoint error rate increased
```

### 38.2. Diễn giải

Đây **có thể** là lỗi client refresh/lifetime logic, chẳng hạn client đọc `expires_in` (giây) nhầm thành milliseconds, hoặc refresh token rotation concurrency làm AT cũ được retry nhiều lần. Nhưng `active:false` vẫn không tự nói token nào expired.

### 38.3. Điều tra an toàn

- So tỷ lệ 401/inactive theo **application family/release channel đã allowlist**, không theo raw device IDs.
- Xem AS token issuance/grant-refresh aggregate errors.
- Kiểm tra client có retry cùng AT cũ vô hạn không.
- Test với fixed AS clock và token có TTL ngắn trong test environment.
- Nếu client token cache dùng `audience`/tenant sai, tách policy errors khỏi inactive.

### 38.4. Khắc phục

Sửa refresh coordination, `expires_in` units và retry budget. Không kéo dài AT TTL một cách mù quáng hoặc tắt revocation/introspection để làm inactive ratio giảm.

## 39. Kịch bản sự cố B: token spray gây ồ ạt `active:false`

### 39.1. Triệu chứng

```text
Inbound protected requests:      +1000%
AS fresh introspection attempts: +1500%
AS active:false verdicts:        +1700%
Positive cache hit ratio:        -80%
AS HTTP 429:                      rising
```

### 39.2. Những gì metric có thể và không thể nói

Số liệu gợi ý **nhiều tokens không được chấp nhận**, có thể do random token spray, bug client hoặc load test. Metrics aggregate **không chứng minh danh tính attacker** và không cho biết chính xác số token unique.

### 39.3. Hành động

1. Giới hạn request/header size và rate tại ingress.
2. Giảm retry amplification bằng bounded deadlines/circuit breaker.
3. Áp per-RS caller quotas tại AS.
4. Kiểm tra AS token-store CPU/DB pool và latency.
5. Phân tích abuse qua protected security event logs với privacy controls, không đưa raw tokens vào Prometheus.
6. Xác nhận RS fail closed khi bị AS throttle và không tạo principal từ cached stale result.
7. Sau mitigation, kiểm tra traffic và data plane errors cùng inactive metrics.

## 40. Kịch bản sự cố C: rotation introspection secret gây lỗi 401

### 40.1. Dấu hiệu

```text
AS HTTP 401 -> spikes to 80% attempts
RS valid verdicts -> near zero
RS API authentication errors -> spike
RS observed inactive verdicts -> may drop
```

### 40.2. Điểm dễ hiểu sai

**Không có 80% token user bị revoke.** AS HTTP 401 là **caller authentication failure**; chưa có verdict về bearer AT. Nếu hệ đặt counter mọi exception là `inactive`, dashboard sẽ nói sai.

### 40.3. Khắc phục

- Kiểm tra RS `client-id`/`client-secret` trong secret manager, secret version và rollout order.
- Kiểm tra AS caller permissions/introspection endpoint allowlist.
- Rotate/rollback riêng credential của RS bị ảnh hưởng; không lấy secret Payments dùng cho Orders để chữa nhanh.
- Xác minh TLS và per-RS routing trước khi quay lại normal.
- Test metric `AS_HTTP_401` tăng nhưng `verdict=inactive` **không tăng** khi chỉ có 401.
- Không hướng người dùng refresh/login lại như giải pháp cho RS secret lỗi.

## 41. Kịch bản sự cố D: token revoked nhưng RS vẫn trả 200

### 41.1. Quan sát có thể gây hiểu lầm

```text
AS revoke event was recorded at T0
AS test introspection returns active:false at T0+1s
RS positive cache TTL is 30s
At T0+5s, RS still accepts AT_PROBE from cache

RS received inactive verdict metric: 0 during the cache window
```

**`inactive=0` không có nghĩa token còn hợp lệ.** Nó cho thấy **không có introspection response mới** tại RS trong window đang đo.

### 41.2. Chỉ số thực sự cần

- Positive cache hits và remaining TTL.
- Synthetic revoke-to-denial từ AS revoke timestamp.
- AS current `active:false` state tại trusted caller.
- RS instances/regions còn accepting requests.
- Cache policy version/invalidation event delivery.

### 41.3. Hành động

Rà cache TTL, event invalidation, `exp` bound và replication lag. Nếu policy cần revoke-to-denial ≤5 giây mà cache TTL=30 giây **không có invalidation đáng tin**, thiết kế chưa đáp ứng SLO. **Không kéo dài cache stale** để “giữ availability” trong AS outage.

## 42. Kịch bản sự cố E: multi-region RS/AS cho kết quả không đồng nhất

```text
RS ap-southeast -> AS replica A -> active:false
RS eu-west      -> AS replica B -> active:true
For same controlled test AT and equivalent allowed caller policy
```

Khác biệt có thể từ:

- AS token-store replication lag.
- AS caller authorization khác nhau theo region.
- Clock skew ảnh hưởng expiration.
- Region-specific policy/code version.
- Cache positive ở một RS và fresh AS response ở RS khác.

Không lấy tổng inactive toàn hệ để chẩn đoán. So **region + issuer alias + RS caller group** (labels hữu hạn), thực hiện synthetic probe an toàn, đối chiếu AS state và cache freshness. Không gửi raw AT/AS secret vào ticket; giữ correlation bằng request ID và audit truy cập hạn chế.

## 43. Ma trận kiểm thử Metric token inactive

Một metric security quan trọng phải được test về **semantic correctness**, **negative/fault behavior**, **cardinality/privacy** và **sự nhất quán giữa các tầng**. Ma trận sau phân loại theo điểm đo và kết quả cần bảo đảm.

| Test case | Điểm đo | Expected behavior |
|---|---|---|
| AS response `active:true` | AS verdict recorder | Increment `active` đúng một lần |
| AS response `active:false` | AS verdict recorder | Increment `inactive` đúng một lần |
| AS unknown token | AS decision | Có thể inactive; không tự log `expired` nếu chưa biết |
| AS expired token | AS internal evaluator | Inactive; internal reason expired nếu AS thực sự kiểm tra |
| AS revoked token | AS internal evaluator | Inactive; internal reason revoked nếu có nguồn sự thật |
| AS token vừa expired vừa revoked | AS internal evaluator | Stable primary-reason precedence nếu có reason |
| AS caller không được biết token | AS privacy policy | Có thể inactive, không leak token existence |
| AS caller không được authenticate | AS HTTP 401 | **Không tăng verdict inactive** |
| AS caller không được authorize endpoint | AS HTTP 403 | **Không tăng verdict inactive** |
| AS throttle trước đánh giá token | AS HTTP 429 | **Không tăng verdict inactive** |
| AS internal exception | AS HTTP 5xx | **Không tăng verdict inactive** |
| AS tạo response rồi kết nối đứt | AS vs RS counters | AS response decision có thể tăng, RS không có verdict |
| AS callback ghi counter hai lần | AS instrumentation | Test phát hiện duplicate increment |
| HTTP 200 `active:true` | RS parser | Increment received-active, không inactive |
| HTTP 200 `active:false` | RS parser | Increment received-inactive, không error |
| HTTP 200 `active:"false"` | RS parser | Protocol error, inactive +0 |
| HTTP 200 `active:0` | RS parser | Protocol error, inactive +0 |
| HTTP 200 `active:null` | RS parser | Protocol error, inactive +0 |
| HTTP 200 thiếu `active` | RS parser | Protocol error, inactive +0 |
| HTTP 200 body không phải JSON object | RS parser | Protocol error, inactive +0 |
| HTTP 200 malformed JSON | RS parser | Parse error, inactive +0 |
| HTTP 200 duplicate `active` keys | RS parser | Reject/handle theo strict agreed JSON contract |
| HTTP 200 oversized/deep body | RS parser | Bounded rejection; no principal |
| HTTP 401 từ introspection | RS HTTP client | AS caller auth error, no verdict |
| HTTP 403 từ introspection | RS HTTP client | AS caller policy error, no verdict |
| HTTP 429 từ introspection | RS HTTP client | Throttled error, no verdict |
| HTTP 500/503 | RS HTTP client | Dependency error, no verdict |
| Connect timeout | RS HTTP client | Transport error, no verdict |
| TLS certificate/hostname failure | RS HTTP client | TLS error, no verdict |
| DNS failure | RS HTTP client | Transport error, no verdict |
| HTTP retry 503 rồi 200 inactive | Attempts + verdicts | Attempts +2, error +1, inactive +1 |
| HTTP retry 429 rồi timeout | Attempts + errors | Attempts +2, inactive +0 |
| Một request dùng single-flight | RS concurrency | One HTTP attempt/verdict, N request decisions |
| Cache positive hit | RS cache | Cache hit +1, fresh AS verdict +0 |
| Cache negative hit | RS cache | Negative hit +1, received-inactive +0 |
| Cache miss | RS cache | Miss +1; AS attempt khi có permit |
| Cache TTL vượt `exp` | RS cache | Test FAIL nếu serve stale positive |
| Cache entry hết TTL, AS timeout | RS cache/RS auth | Fail closed; not fake inactive verdict |
| Revocation event trong positive TTL | Synthetic probe | Denial trong approved freshness budget |
| AS replica lag AT vừa cấp | Negative cache | Không giữ false verdict quá policy |
| Token active nhưng wrong audience | RS local guard | AS active +1, wrong-audience deny +1, inactive +0 |
| Token active nhưng insufficient scope | RS authorization | AS active +1, scope deny +1, inactive +0 |
| Token active nhưng wrong tenant | RS authorization | AS active +1, tenant deny +1, inactive +0 |
| Token active nhưng wrong owner | RS domain authorization | AS active +1, object deny +1, inactive +0 |
| Expired AT + correct scope | AS/RS | Inactive reject, không vào controller |
| Revoked AT + future exp | AS/RS | Inactive reject, không vào controller |
| Refresh AT cũ bằng RT | AS/client | AT cũ không “sống lại”; đo token mới riêng |
| `opaqueToken()` MockMvc helper | Test layer | Không có HTTP introspection metric nếu chỉ fake principal |
| Real Bearer HTTP test | Filter/provider integration | Stub AS được gọi, đúng response metrics |
| AS secret rotation sai | Dependency | AS 401 errors tăng, inactive verdict không suy tăng |
| Synthetic expiry probe | RS/AS | Deny sau exp; metric reason đúng nếu được quan sát |
| Synthetic revoke probe | AS/RS | Deny sau revoke trong SLO, không nhầm AS outage |
| 10.000 random bearer strings | Load test | Bounded CPU/memory/series; no user/AT labels |
| Authorization header quá lớn | Gateway/RS | Reject trước costly AS call theo limit |
| High-cardinality tenant header | Label hygiene | No tenant-based metric series explosion |
| DPoP proof thiếu nhưng token active | RS sender guard | Local reject, AS inactive không tự tăng |
| mTLS cert mismatch nhưng token active | RS sender guard | Local reject, AS inactive không tự tăng |
| Multi-issuer same `sub` | RS/AS identity | Không join identity bằng subject đơn thuần |
| Client `X-Issuer` tùy ý | Security routing | Không gọi attacker AS endpoint |
| Duplicate app metric registration | Micrometer config | Không nhân đôi count trên một event |
| Application restart resets counter | PromQL | `rate`/`increase` xử lý reset hợp lý |
| Prometheus scrape missing | Observability | No Data thay vì “0% inactive” |
| AS timeout khiến verdicts ≈0 | Dashboard | Alert AS outage, không báo tokens đều hợp lệ |
| Metrics export endpoint public | Security integration | Không truy cập trái policy |
| Fake token sentinel | Log/trace/metrics scan | Không lộ raw token/secret |
| Trace sampled 1% | Aggregation | Counter không bị nhân chia sai vì trace sampling |
| HTTP 200 nhưng parser chưa chạy | Instrumentation | Không tăng active/inactive tại HTTP middleware đơn thuần |
| Multiple security chains | Spring Security | Chỉ boundary đúng tăng metric |
| Same token sent to Orders/Payments | AS caller policy | Tách resource/caller context, không coi là unique |
| Many RS pods, AS regional replicas | E2E | Tách region/issuer alias và phát hiện split brain |
| AS authoritative reason unavailable | AS internal telemetry | Không điền reason theo phỏng đoán |
| Prometheus histogram stale/absent buckets | Dashboard | Hiển thị unconfigured metric, không báo p99 bằng 0 |

### 43.1. Tiêu chí PASS theo năm invariants

```text
Verdict invariant:
  only parsed HTTP 200 "active": boolean contributes to RS verdict counter.

Classification invariant:
  AS transport/authentication errors never count as token inactive.

Accounting invariant:
  retries/cache/single-flight are tracked independently without double count.

Security invariant:
  inactive token does not create an authenticated principal or protected action.

Privacy invariant:
  raw AT/RT, secrets and arbitrary identities never enter metric labels.
```

### 43.2. Test trên mức nào để có bằng chứng?

| Level | Công cụ | Bằng chứng |
|---|---|---|
| Pure Java recorder | JUnit + `SimpleMeterRegistry` | Exact counter deltas |
| Parser | JUnit + Jackson malformed fixtures | Boolean-only semantics |
| RS HTTP transport | Spring Boot + AS HTTP stub | AS 401/429/5xx khác 200 inactive |
| RS security filter | MockMvc real Bearer header | Inactive không vào controller |
| AS contract | Test AS/token-store with controllable clock | Expired/revoked → `active:false` |
| Cache | Fake ticker / Redis test environment | Negative/positive hits không đếm verdict giả |
| Prometheus exporter | `/actuator/prometheus` in staging | Exported name/label/type chính xác |
| Multi-pod/region | Synthetic probe | Freshness và consistency |
| Security/privacy | Sentinel scan + access test | Không leak credential/sensitive claims |

## 44. Những hiểu lầm thường gặp về metric inactive

**“`active:false` nghĩa token chắc chắn hết hạn.”** Sai. Có thể revoked, unknown hoặc RS caller không được phép biết token.

**“`active:false` nghĩa AS đang lỗi.”** Không. Đó có thể là một response HTTP 200 hoàn toàn hợp lệ.

**“AS HTTP 401 nghĩa access token user invalid.”** Không nhất thiết. Thường là credential của **RS introspection caller** sai.

**“HTTP 429 của `/introspect` cũng là inactive.”** Sai. AS đang rate-limit, chưa có token verdict.

**“HTTP 200 tự động nghĩa token active.”** Sai. Phải parse JSON boolean `active`.

**“`active:"false"` string cũng là boolean false.”** Không theo RFC 7662. Parser strict phải reject sai kiểu.

**“Một counter inactive đếm số token duy nhất bị revoke.”** Sai. Nó thường đếm **lần nhận response/decision**, có thể lặp nhiều lần cho một token.

**“AS và RS cùng thấy 100 inactive nên tổng là 200.”** Không. Hai tầng có thể đang quan sát cùng 100 events.

**“Một API request chỉ có một introspection attempt.”** Không nếu có retry hoặc nhiều security checks.

**“Mỗi failed HTTP attempt đều là một failed logical authentication request.”** Không nếu retry sau đó thành công.

**“Negative-cache hit chính là một AS response mới.”** Sai. Nó không tạo HTTP request.

**“Cache hit không cần telemetry.”** Sai. Nó thay đổi mẫu số và có thể che sự cố stale grant.

**“Positive cache không cần ràng buộc `exp` nếu TTL nhỏ.”** Sai. TTL 5 giây vẫn vượt exp nếu token chỉ còn 1 giây.

**“`active:false` và HTTP 401 của API có thể cộng vào cùng counter.”** Không nếu metric được định nghĩa là introspection verdict.

**“`BadOpaqueTokenException` luôn có nghĩa AS trả active:false.”** Không với custom audience/expiry/tenant decorators.

**“`active:true` luôn dẫn đến API 200.”** Không. Scope/audience/tenant/object policy có thể từ chối.

**“`scope` thiếu có nghĩa token inactive.”** Không. Token có thể active nhưng scope không đủ.

**“Metric inactive càng thấp càng an toàn.”** Không. Hệ fail-open hoặc AS không trả response cũng có thể khiến inactive thấp.

**“Inactive ratio 0% khi AS 503 nghĩa mọi token đều hợp lệ.”** Không. Hầu như không có verdict.

**“Nếu inactive rate cao, tắt introspection caching sẽ luôn giảm tải.”** Không. Tắt cache có thể tăng AS calls và làm tình hình xấu hơn.

**“Nếu inactive rate cao, kéo dài token lifetime là giải pháp tốt nhất.”** Không. Có thể tăng replay window và che bug refresh.

**“Một label `token_hash` không còn nhạy cảm.”** Không chắc. Nó có correlation risk và high cardinality.

**“Tenant ID không phải secret nên làm metric label thoải mái.”** Không. Nó có thể là business-sensitive và làm nổ series.

**“Tenant trong URL là tenant đã được token cấp quyền.”** Không. URL do client chọn; inactive response thường không có tenant verified.

**“Dùng email/`sub` để phân tích inactive sẽ chính xác hơn.”** Không nên ở Prometheus labels; đồng thời inactive verdict có thể không cung cấp subject.

**“Có trace ID thì có thể bỏ request ID và AS event context.”** Không. Trace sampling và privacy/access controls khác nhau.

**“Traces sampled 1% có thể cộng lên thành inactive count chính xác đơn giản.”** Không nếu không có sampling design/trọng số hợp lệ.

**“Prometheus counter sau pod restart giảm nghĩa AS ít lỗi hơn.”** Không. Counters reset; dùng `rate/increase` phù hợp.

**“`increase()` luôn là số nguyên đúng tuyệt đối.”** Không. Đây là ước lượng trên scrape samples.

**“`clamp_min(denominator,1)` khiến no-data dashboard chính xác.”** Có thể tạo 0% giả khi AS không có verdict.

**“Alert inactive 10% phù hợp mọi service.”** Không. Baseline theo API, token TTL, client version và traffic khác nhau.

**“Thấy một token accepted sau revoke nhưng inactive metric bằng 0 tức AS không revoke.”** Không. RS có thể dùng stale positive cache và không hỏi AS.

**“Synthetic probe chỉ cần thấy HTTP 503 sau revoke để PASS.”** Không. Đó là dependency failure, chưa chứng minh AS revoke được áp.

**“AS có thể trả internal revoke reason cho mọi RS để dễ debug.”** Không mặc định. RFC 7662 inactive response bảo vệ token existence/metadata.

**“Bật HTTP client wire logging giúp điều tra an toàn.”** Nguy hiểm nếu body chứa `token=...` hoặc Basic credentials.

**“Micrometer tự có metric token inactive khi thêm Actuator.”** Không. Cần instrumentation theo outcome.

**“Metric phải đo càng nhiều thông tin user càng tốt.”** Không. Nguyên tắc data minimization giúp bảo mật và giữ chi phí ổn định.

**“Metrics bị hỏng thì có thể cho request qua để tránh gián đoạn.”** Không. Authentication và telemetry cần decouple, luôn giữ fail-closed policy.

**“Thấy AS internal reason `expired` ở một event nghĩa RS cũng đã biết expired.”** Không nếu response RS chỉ có `active:false`. Không tự tạo lý do phía RS.

## 45. Lộ trình bổ sung metric inactive vào hệ đang chạy

Nếu hệ đang có Spring Boot Resource Server dùng `SpringOpaqueTokenIntrospector` nhưng chưa có metric chuyên biệt, tránh bắt đầu bằng cách **bắt mọi exception rồi tăng counter inactive**. Nên triển khai theo các giai đoạn có kiểm chứng.

### 45.1. Giai đoạn 1 — Chốt semantic contract

1. Quyết định `inactive` nghĩa là **AS response created** hay **RS parsed response received**.
2. Tách ba nhóm: verdict, transport/dependency errors, local authentication/authorization failures.
3. Chọn **một instrumentation point** cho mỗi semantic counter.
4. Liệt kê allowed labels và ngân sách cardinality.
5. Chọn ownership: AS team chịu `as_verdicts`, RS team chịu `rs_verdicts` và `api_auth_denials`.
6. Xác định cache có tồn tại không, retry có nhiều attempts không, metric nào đo logical calls.

### 45.2. Giai đoạn 2 — Instrument tối thiểu, không thay authentication behavior

- Thêm `MeterRegistry` và một `AsIntrospectionMetrics` recorder tại AS decision boundary nếu sở hữu AS.
- Với RS, thêm metrics ở HTTP client/strict parser hoặc decorator outcome nhưng **đặt tên đúng semantics**.
- Chỉ xuất low-cardinality labels từ trusted configuration/enum.
- Không log raw Bearer headers, token request bodies, Basic credentials hoặc full introspection responses.
- Dùng buffered/local registry; nếu exporter không chạy, authentication path vẫn giữ nguyên.

**Không refactor hoặc nới quyền security chain chỉ để có metrics**. Một metric không được làm token invalid trở thành active.

### 45.3. Giai đoạn 3 — CI và staging contract tests

Tối thiểu:

```text
AS 200 active:false   => inactive verdict +1
AS 200 active:true    => active verdict +1
AS 200 malformed      => protocol error +1, inactive +0
AS 401/429/503        => dependency error +1, inactive +0
Cache hit_negative    => cache metric +1, fresh verdict +0
HTTP retry 503 -> 200 false:
    http_attempts +2
    http_errors +1
    verdict_inactive +1
```

Test còn phải bảo đảm protected controller không chạy khi token inactive, counters không double count và test sentinel không lộ ra logs/metrics/traces.

### 45.4. Giai đoạn 4 — Kiểm tra exporter và metrics cardinality

1. Xác minh `/actuator/prometheus` hoặc endpoint exporter trong staging.
2. Xác minh Counter có hậu tố `_total` đúng và Timer histogram có buckets thực nếu dashboard truy vấn.
3. Chạy load test fake invalid tokens với giới hạn an toàn.
4. Assert số series không tăng theo số token/subjects/tenants.
5. Kiểm tra metrics endpoint được bảo vệ và scraper identity không có business privileges.
6. Xem Prometheus scrape/remote write capacity và retention.

### 45.5. Giai đoạn 5 — Shadow dashboard trước pager

- Theo dõi metric trong một khoảng đủ có **weekday/weekend, token TTL cycle, deploy windows**.
- So AS vs RS observations có xét retries, cache và scrape delays.
- Thiết lập traffic floor, baseline và dashboard No Data.
- Tạm dùng warning/triage thay pager critical cho inactive spike chưa có baseline.
- Chỉ kích hoạt on-call khi runbook, alert owners và error budget đã rõ.

### 45.6. Giai đoạn 6 — Vận hành liên tục

- Review sau mỗi lần thay AS introspection semantics, cache policy hoặc client refresh.
- Kiểm tra metrics contract khi nâng Spring Boot/Security/Micrometer/BOM.
- Thực hiện synthetic expiry/revocation probes.
- Rà soát telemetry access control và retention định kỳ.
- Duy trì các negative tests chống phân loại sai AS HTTP 401/429/5xx thành inactive.
- Theo dõi cost/capacity để tránh metric collection gây DoS khi token spray.

## 46. Checklist Metric token inactive cho production

1. **Định nghĩa chính xác event `inactive`**: AS decision hay RS received verdict.
2. Ghi rõ metric **đếm observations, không đếm unique tokens**.
3. Phân biệt **AS response `200 active:false`** với API HTTP 401.
4. Không coi `active:false` chắc chắn là expired/revoked.
5. Không coi AS HTTP 401 là invalid user AT.
6. Không coi AS HTTP 429/503/timeout là inactive verdict.
7. Strict parser yêu cầu `active` là JSON boolean.
8. Trường `active` thiếu/sai type/malformed body → protocol error.
9. Với `active:false`, không yêu cầu AS trả `sub`/`exp`/reason để metric hoạt động.
10. Với `active:true`, RS vẫn kiểm tra audience/scope/expiry/tenant/domain policy.
11. AS ghi verdict ở **một boundary duy nhất**.
12. RS parser ghi received verdict **một lần mỗi parsed HTTP response**.
13. RS `OpaqueTokenIntrospector` wrapper không suy inactive chỉ từ `BadOpaqueTokenException`.
14. Phân biệt `token_rejected` với `introspection_failed`.
15. Phân biệt local `wrong_audience`/`insufficient_scope`/`wrong_tenant` với AS inactive.
16. Đếm outbound HTTP attempts riêng với logical introspection calls.
17. Retry phải tăng attempts nhưng không double count verdict.
18. Single-flight nhiều waiters chỉ có một HTTP verdict nhận được.
19. Cache positive hit không tự tăng fresh AS verdict.
20. Cache negative hit không tự tăng fresh AS inactive verdict.
21. Không negative-cache HTTP timeout/429/503 như token inactive.
22. Positive cache TTL **không vượt `exp`** nếu introspection response có `exp`.
23. Có synthetic expiration-to-denial và revocation-to-denial probes.
24. Không coi dependency 503 là bằng chứng token đã revoke.
25. Metric names, units, types được ghi trong contract.
26. Micrometer Counter names và Prometheus `_total` được kiểm tra trên exporter thật.
27. Histograms/Timer đo cả successful và failed HTTP attempts.
28. Gauge in-flight calls có cleanup đúng khi timeout/cancellation.
29. Dùng `rate()/increase()` với counters, không so counter thô qua pod restart.
30. Tính inactive ratio bằng **inactive / (active + inactive) valid verdicts**.
31. Không gộp AS errors vào mẫu số valid verdicts.
32. Không dùng inactive ratio thấp để suy AS healthy nếu verdict coverage thấp.
33. Có separate AS dependency error ratio và latency p95/p99.
34. Có logical-call success metric nếu retries làm per-attempt ratio khó diễn giải.
35. Alert có baseline, traffic floor và `for` phù hợp.
36. Dashboard hiển thị **No Data** khác **0% inactive**.
37. Alert inactive spike và alert AS outage/HTTP 401 secret rotation tách biệt.
38. Có dashboard cache hit/miss, in-flight, retries và revocation freshness.
39. Không tạo label từ raw AT, RT, client secret hoặc Authorization header.
40. Không tạo label từ `sub`, email, session ID, `jti` hoặc token fingerprint.
41. Không gắn tenant ID chưa verified từ URL/header lên token verdict.
42. Dùng resource server/issuer/region aliases từ trusted allowlist.
43. Không nhận arbitrary issuer endpoint từ token/header để gửi raw AT.
44. Có metric cardinality budget và test 10.000 fake unique tokens.
45. Có retention/RBAC/network/TLS bảo vệ exporter/metrics backend.
46. Không phản chiếu introspection response JSON vào logs/traces.
47. Không dùng raw exception messages làm labels.
48. Traces chỉ chứa trusted metadata đủ cho correlation, không raw credential.
49. Audit nội bộ nguyên nhân expired/revoked nếu AS thực sự có source-of-truth và privacy control.
50. Không đưa AS internal revoke/unknown-token reason ra dashboard khách hàng không được phân quyền.
51. Test `SimpleMeterRegistry` đúng increment active/inactive/errors.
52. Test parser reject string/number/null/missing `active`.
53. HTTP AS stub test 200 active:false khác 401/429/5xx/timeout.
54. Test Bearer real filter path, không dùng `opaqueToken()` để đo AS inactive.
55. Test scope/audience/tenant wrong policy không làm AS inactive tăng giả.
56. Test token spray không làm AS/RS threads, DB pools hoặc metrics series tăng vô hạn.
57. Test credential sentinel không xuất hiện trong metrics/logs/traces.
58. Test AS/RS counters với cache/retry/single-flight theo accounting table.
59. Có runbook phân biệt client refresh bug, token spray, secret rotation và cache revocation lag.
60. Khi thấy số liệu bất thường, **điều tra bằng request IDs, aggregate errors và secured audit**, không bằng cách bật raw-token logging.

## 47. Kết luận

**Metric token inactive** là một phần của quan sát bảo mật cho OAuth 2.0 opaque access token, nhưng chỉ có giá trị khi **ngữ nghĩa của nó được định nghĩa và kiểm chứng rõ ràng**. RFC 7662 `active:false` cho biết AS không xác nhận token active hoặc không cho caller introspect token đó; nó không mặc nhiên nêu token đã hết hạn, bị revoke, thuộc user/tenant nào hay có bị attacker sử dụng hay không.

Vì vậy, hệ thống tốt nên đo **nhiều ranh giới bổ sung nhau**: AS verdict, RS observed HTTP verdict, HTTP attempts/errors, caching, final Authentication/Authorization decisions và synthetic expiration/revocation freshness. Một access token inactive có thể tạo nhiều API 401, một AS outage có thể tạo ít verdict mà rất nhiều dependency errors, và một positive-cache bug có thể khiến revoked token còn được dùng dù inactive ratio gần 0. **Không có một counter nào diễn đạt đầy đủ tất cả tình huống**.

Về triển khai, cần **instrument ở nơi thực sự parse `active` boolean**, đặt tên khác cho local `BadOpaqueTokenException` rejections, giữ số đếm nhất quán khi cache/retry/single-flight, sử dụng PromQL với mẫu số/traffic floor đúng và kết hợp histogram/error metrics. Về bảo mật, **không đưa raw bearer token, secrets hoặc tenant/user identity tùy ý vào labels/traces/logs**, không biến AS errors thành inactive verdict, và không thay authentication behavior để phục vụ telemetry.

Khi các tiêu chí đó được chứng minh bằng **JUnit `SimpleMeterRegistry`, AS HTTP stub integration, cache/chaos tests và synthetic revocation probes**, “metric token inactive” trở thành công cụ đáng tin cho on-call, phân tích client lỗi, phòng chống abuse và xác nhận fail-closed policies, thay vì một con số dễ gây hiểu nhầm trên dashboard.

## 48. Tài liệu tham khảo

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): `active` boolean, AS caller authorization, response inactive, optional metadata, caching/privacy.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): Bearer `invalid_token`, 401/403 và `WWW-Authenticate`.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): AS, RS, OAuth client, grants, scopes và access/refresh tokens.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): revocation không đồng nghĩa expiration.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): audience/resource restriction.
- [RFC 8705 — Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705.html): mTLS sender constraint.
- [RFC 9449 — Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449.html): proof validation và replay controls.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): OAuth security best practices và token protections.
- [Micrometer — Counters](https://docs.micrometer.io/micrometer/reference/concepts/counters.html): `Counter`, rate và phân biệt với Timer.
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): `Timer`, duration, counts và distribution statistics.
- [Micrometer — Gauges](https://docs.micrometer.io/micrometer/reference/concepts/gauges.html): current-state measurements.
- [Micrometer — Meter Filters](https://docs.micrometer.io/micrometer/reference/concepts/meter-filters.html): tag filtering, cardinality controls và metric registration.
- [Spring Boot — Metrics and Observability](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Actuator và Micrometer integration.
- [Spring Boot — Prometheus endpoint](https://docs.spring.io/spring-boot/reference/actuator/metrics.html#actuator.metrics.export.prometheus): registry/exporter trong Spring Boot.
- [Spring Security 6.5 — Servlet OAuth2 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/6.5/servlet/oauth2/resource-server/opaque-token.html): `OpaqueTokenIntrospector`, AS verification và principal mapping.
- [Spring Security — OpaqueTokenIntrospector API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html): `introspect(String)` contract.
- [Prometheus — PromQL functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `histogram_quantile`.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): naming, units và low-cardinality label conventions.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `for`, expression rules và alerts.
- [OpenTelemetry — Metrics](https://opentelemetry.io/docs/concepts/signals/metrics/): metric signals và instrumentation concepts.
- [OpenTelemetry — Traces](https://opentelemetry.io/docs/concepts/signals/traces/): span context và trace correlation.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): logging an toàn, data minimization và sensitive-data protection.
