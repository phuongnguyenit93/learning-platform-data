# Metric timeout: đo, phân tích và cảnh báo timeout introspection của OAuth 2.0 opaque token

**Metric timeout** trong kiến trúc OAuth 2.0 **opaque access token** là hệ thống chỉ số cho biết **khi nào, ở đâu, với tần suất và tác động thế nào** việc Resource Server (RS) không nhận được kết quả xác minh token từ Authorization Server (AS) trong thời gian cho phép. Mục tiêu không phải chỉ đếm một `SocketTimeoutException`: phải tách timeout kết nối, đọc, lấy connection từ pool, hết deadline toàn lời gọi, timeout sau retry, đồng thời phân biệt chúng với **AS trả `active:false`**, lỗi AS authentication, lỗi protocol và token bị từ chối bởi audience/scope.

Bài thuộc chương **Observability**, đề mục **Metric timeout**, của module **`SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`**. Theo phạm vi module, người học cần hiểu opaque token khác JWT thế nào, cách RS xác minh token bằng **RFC 7662 introspection**, cũng như quản lý scope, audience, thời hạn, thu hồi, caching và khả năng chịu lỗi để thiết kế hệ thống an toàn. Metric timeout kết nối những vấn đề đó với **độ tin cậy vận hành**: một lần AS outage không được biến thành `active:true` giả, và một dashboard “0 timeout” không được che việc ứng dụng không còn gửi yêu cầu introspection vì circuit breaker đang mở.

> **Bất biến bảo mật:** **Timeout = trạng thái xác minh chưa biết**, không phải token active và cũng không phải bằng chứng token inactive. Khi không có **verified cache entry còn hạn** được chính sách cho phép, RS phải **fail closed**: không tạo authenticated principal hay thêm `SCOPE_...`. Metric và trace chỉ được dùng để quan sát, không thay đổi quyết định cấp quyền; **không ghi raw token, client secret, introspection request body hoặc thông tin cá nhân vào label/log/span**.

Các ví dụ chủ yếu dùng Spring Security Servlet Resource Server, `OpaqueTokenIntrospector`, Micrometer, Prometheus và OpenTelemetry. Tên metric, mức SLO, timeout budgets và mã code minh họa là **thiết kế đề xuất**, không phải tên metric mặc định mà Spring Security luôn tự phát. Kiểm tra phiên bản Spring Security/Boot/Micrometer và adapter AS trước khi áp dụng. Những con số thử nghiệm là **giả định được ghi rõ**, không là khuyến nghị cấu hình chung cho mọi hệ thống.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Diễn giải vai trò của timeout trong chuỗi **Bearer extraction → introspection → authentication → scope/ACL authorization**.
2. Phân biệt `connect_timeout`, `read_timeout`, `pool_acquire_timeout`, `overall_deadline_exceeded` và timeout do upstream gateway.
3. Phân biệt **verified inactive** với **không xác minh được** do AS 401/5xx/429, mạng hoặc lỗi JSON.
4. Thiết kế metric ở ba cấp: **logical token verification**, **remote introspection attempt** và **protected HTTP request**.
5. Định nghĩa numerator/denominator đúng cho tỷ lệ timeout, đặc biệt khi có cache và retry.
6. Dùng `Counter` và `Timer`/histogram của Micrometer; viết PromQL cho rate, increase, latency percentiles.
7. Đặt labels có cardinality giới hạn, không chứa Bearer token/PII/tenant ID tự do.
8. Cắm instrumentation vào đúng lớp `OpaqueTokenIntrospector` hoặc HTTP transport mà không đổi kết quả xác thực.
9. Phân tích **cache hit che outage**, circuit breaker open, bulkhead reject, retry amplification và revoke lag.
10. Thiết kế SLI/SLO, cảnh báo theo tỷ lệ **và** số lượng, tránh báo động sai ở hệ thống lưu lượng thấp.
11. Xây dựng dashboard, trace correlation, runbook và test fault injection có thể kiểm chứng.
12. Đánh giá chính xác những gì “timeout giảm” có thể và **không thể** chứng minh về an toàn xác thực.

## 2. Bối cảnh: tại sao opaque token nhạy với AS latency?

Với JWT access token có chữ ký hợp lệ và profile cho phép xác minh cục bộ, RS có thể kiểm `iss`, `aud`, `exp`, signature và claims mà không cần hỏi AS ở mỗi request. **Opaque token không tự cung cấp claims có thể kiểm chứng cho RS từ chuỗi token**, nên RS thường cần gọi **AS introspection (RFC 7662)** hoặc dùng kết quả introspection **đã xác minh và còn hạn**.

```http
GET /api/orders/42 HTTP/1.1
Host: orders.example.com
Authorization: Bearer <opaque-token>
```

RS, trong trường hợp cache miss, gửi:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <registered-resource-server-credential>
Content-Type: application/x-www-form-urlencoded

token=<opaque-token>
```

AS có thể trả:

```json
{
  "active": true,
  "sub": "user-842",
  "client_id": "web-bff",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1956528000
}
```

Trong hợp đồng thật, `aud` và `exp` có thể là optional ở RFC 7662; nếu RS yêu cầu chúng, phải có AS–RS contract và validation tương ứng. Khi AS trả `active:false`, token bị coi **không có hiệu lực cho caller/resource context**; không nhất thiết biết nó bị revoke, expired hay không tồn tại.

### Điểm cần đo

Nếu RS gọi AS mất 600 ms và deadline xác minh chỉ 300 ms, request đã **không xác minh được token trong ngân sách cho phép**. Đó là **timeout/unknown**, không thể chuyển thành 401 vì “token hết hạn” một cách có bằng chứng, càng không được cho qua để “giảm lỗi”.

## 3. Sơ đồ chuỗi request và nơi sinh metrics

```mermaid
flowchart TD
    C["Client sends opaque Bearer"] --> F["RS Bearer authentication filter"]
    F --> L["Logical token verification"]
    L --> CACHE{"Verified introspection cache hit?"}
    CACHE -- "Yes, within TTL and policy" --> V["Issuer / audience / scope / tenant validation"]
    CACHE -- "No" --> CALL["Remote introspection attempt(s)"]
    CALL --> AS["Trusted AS /introspect"]
    AS --> OUT{"Protocol outcome"}
    OUT -- "active:true" --> V
    OUT -- "active:false" --> DENY["Reject credential"]
    OUT -- "timeout, 5xx, 401 caller auth, invalid response" --> UNKNOWN["Unknown; fail closed"]
    CALL --> REM["Remote attempt count + duration histogram"]
    L --> CHECK["Logical checks / cache hit or miss"]
    F --> REQ["HTTP request result + end-to-end latency"]
    V --> AUTHZ["Scope, audience, tenant, ACL"]
    AUTHZ -- "Allowed" --> OK["Process request"]
    AUTHZ -- "Denied" --> DENY
    UNKNOWN --> DEP["Dependency error; no principal"]
```

**Ba cấp quan sát không thể gộp**:

1. **Remote attempt**: mỗi lần outbound HTTP introspection thật, kể cả retry. Dùng để đánh giá AS/network.
2. **Logical verification**: một yêu cầu RS cần kiểm trạng thái một token, có thể cache hit, gọi AS một lần hoặc retry nhiều lần. Dùng để đánh giá trải nghiệm xác thực.
3. **Protected request**: một HTTP request ngoài; có thể không có Bearer, hoặc gateway chặn trước, hoặc nhiều internal verifications. Dùng để đánh giá tác động end-user/API.

Một metric `timeout_total` mà không nói nó tính **attempt**, **logical check** hay **request** sẽ dễ gây báo cáo sai.

## 4. Các loại timeout phải phân biệt

| Stage | Ý nghĩa | Dấu hiệu điển hình | Điều không được suy |
|---|---|---|---|
| `pool_acquire_timeout` | Không lấy được connection từ HTTP client pool trong hạn | Pool exhausted, pending queue lớn | Không chứng minh AS chậm |
| `dns_timeout` / name resolution | Không resolve endpoint kịp deadline | DNS outage, resolver stalls | Không chứng minh token invalid |
| `connect_timeout` | TCP connection không được thiết lập trong hạn | Network ACL, route, endpoint down | Không chứng minh AS trả `active:false` |
| `tls_handshake_timeout` | TLS handshake chưa hoàn tất trong hạn | Cert/path/handshake stalls | Không chứng minh user credential sai |
| `write_timeout` | Không gửi request đủ nhanh | Socket/backpressure, payload, network | Không được retry mù nếu deadline đã hết |
| `read_timeout` / response timeout | Đã gửi request nhưng chờ bytes/response quá lâu | AS overload, network lag, proxy buffering | Không chứng minh AS chưa xử lý request |
| `overall_deadline_exceeded` | Tổng thời gian operation vượt deadline (gồm pool/DNS/TLS/retries) | Client-side time budget | Không nhất thiết là read timeout |
| `gateway_timeout` | Proxy/gateway cắt request tới RS hoặc AS (có thể HTTP 504) | Edge/upstream policy | Cần xác minh hop nào phát 504 |
| `retry_budget_exhausted` | Không còn ngân sách retry/deadline | Nhiều attempts | Không phải một network timeout riêng |

**Tên stage tùy HTTP client library và runtime**. Một số transport chỉ expose `SocketTimeoutException` hoặc generic `ResourceAccessException`, **không đủ chứng minh chính xác connect hay read**. Khi chỉ biết “operation bị timeout”, ghi `timeout_stage="unknown"`. **Không parse `exception.getMessage()` để tự gán stage**.

### 504 không bằng 401

Nếu AS gateway trả `504 Gateway Timeout`, RS **chưa xác minh token**, nên không được coi token inactive. Nếu **client-facing gateway** trả 504 vì RS chậm, metric timeout tại gateway khác metric outbound introspection tại RS. Nên đo cả hai nhưng không cộng trùng thành “số token invalid”.

## 5. Phân loại kết quả introspection đúng ngữ nghĩa

| Kết quả RS→AS | Có bằng chứng gì? | Internal outcome | Metric timeout tăng? |
|---|---|---|---|
| AS 200 `active:true`, metadata hợp lệ | Token active trong context đã được xác minh | `verified_active` | Không |
| AS 200 `active:false` | Token inactive/not available to caller context | `verified_inactive` | Không |
| AS 200 active true nhưng `aud` sai | Token không intended for RS này | `policy_rejected` | Không |
| AS 401 vì RS credential sai | AS từ chối introspection caller | `as_client_auth_error` | Không |
| AS 429 | Rate limit/throttling | `as_rate_limited` | Không, trừ khi lời gọi cũng timeout |
| AS 5xx | AS server failure | `as_server_error` | Không, trừ khi có timeout thực |
| TCP connect timeout | Không có introspection result | `timeout_connect` | Có |
| Read timeout | Không có trustworthy response hoàn chỉnh | `timeout_read` | Có |
| Pool acquire deadline exceeded | Không gọi AS thành công | `timeout_pool` | Có |
| Overall operation deadline | Không có kết luận trong ngân sách | `timeout_total` | Có |
| AS 200 JSON `active:"true"` string | Protocol/schema invalid | `as_protocol_error` | Không |
| Circuit breaker open trước outbound | Không gửi AS request | `circuit_open` | **Không phải remote timeout** |
| Bulkhead reject trước outbound | Không gửi AS request | `bulkhead_rejected` | **Không phải remote timeout** |
| Cache hit còn hạn, metadata đã verify | Token state được xác minh trước đó theo TTL/policy | `cache_hit_verified` | Không có remote attempt |

**Đừng đặt `outcome="invalid_token"` cho AS timeout**. Mã HTTP trả client có thể phụ thuộc Spring Security/custom handlers; metric nội bộ phải giữ **sự thật**: verified inactive khác unknown dependency.

### Một outcome có thể nhiều nguyên nhân kỹ thuật

Nếu wrapper chỉ nhìn `BadOpaqueTokenException`, nó có thể biết **token rejected**, nhưng không biết rejection đến từ `active:false` của AS hay từ validator audience. Nếu cần tách thật, instrument ở tầng adapter có **typed response** của AS và tầng policy **riêng**, thay vì suy từ class exception không đủ thông tin.

## 6. Định nghĩa ba mẫu số: đừng chia sai

Cho một cửa sổ đo \(\Delta t\):

- \(N_L\): số logical verification checks RS bắt đầu.
- \(N_R\): số **remote introspection attempts thực sự được khởi chạy** (bao gồm retries).
- \(N_H\): số HTTP protected requests đến RS.
- \(N_{TO,R}\): số remote attempts kết thúc bằng timeout.
- \(N_{TO,L}\): số logical checks cuối cùng không thể xác minh do timeout/deadline (không có valid fallback).
- \(N_{FAIL,H}\): số protected requests thất bại **vì** không xác minh được token, sau khi phân loại.

**Remote-attempt timeout rate:**

\[
R_{TO,R} = \frac{N_{TO,R}}{N_R}
\]

**Logical-check timeout impact rate:**

\[
R_{TO,L} = \frac{N_{TO,L}}{N_L}
\]

**End-user authentication dependency failure rate:**

\[
R_{AUTH,H} = \frac{N_{FAIL,H}}{N_H}
\]

Đây là **ba câu hỏi khác nhau**. Nếu RS có 95% cache hits, remote-attempt timeout 20% vẫn có thể chỉ ảnh hưởng ít HTTP requests trong ngắn hạn; **nhưng cache TTL sắp hết có thể làm lỗi tăng vọt**. Nếu một logical check retry ba lần đều timeout, `N_TO,R=3` nhưng `N_TO,L=1`.

### Ví dụ tính cụ thể

Trong 5 phút có:

```text
Protected HTTP requests                     N_H = 10,000
Logical verifications                       N_L = 9,000
Verified cache hits                          8,100
Remote attempts (includes 2 retries)          902
Remote attempt timeouts                        92
Logical checks final failure due to timeout   90
HTTP requests failed due to that cause         90
```

Tỷ lệ:

- `Remote-attempt timeout rate = 92 / 902 ≈ 10.2%`.
- `Logical-check timeout impact = 90 / 9,000 = 1%`.
- `HTTP timeout impact = 90 / 10,000 = 0.9%`.

**Đây là số minh họa**, cần bảo đảm metrics đếm cùng thời điểm/cửa sổ và đúng mỗi event. Không cộng các tỷ lệ hoặc lấy numerator của attempts chia denominator logical checks.

## 7. Catalog metrics đề xuất

Dưới đây là **tên instrument Micrometer do đội thiết kế**, không phải tên framework mặc định. Khi exporter là Prometheus, dấu chấm thường được chuẩn hóa thành underscore, Counters có `_total`, Timer sử dụng seconds/buckets.

| Instrument Micrometer | Loại | Unit | Công dụng |
|---|---|---|---|
| `oauth.introspection.remote.attempts` | Counter | attempts | Mỗi outbound attempt, có `outcome` |
| `oauth.introspection.remote.duration` | Timer/histogram | seconds on Prometheus | Latency từng remote attempt |
| `oauth.introspection.logical.checks` | Counter | checks | Mỗi lần RS cần verify token, có final outcome |
| `oauth.introspection.cache.lookups` | Counter | lookups | `hit`/`miss`/`expired` |
| `oauth.introspection.cache.entries` | Gauge | entries | Số cache entries; tùy cache implementation |
| `oauth.introspection.circuit.state` | Gauge | 0/1 hoặc state-coded | Circuit open/half-open/closed theo contract |
| `oauth.introspection.bulkhead.rejected` | Counter | rejections | Không được phép gửi outbound |
| `oauth.introspection.retry.attempts` | Counter | retries | Retry thật đã khởi chạy |
| `oauth.introspection.inflight` | Gauge | attempts | AS calls đang chạy |
| `oauth.authn.decisions` | Counter | decisions | RS chấp nhận/từ chối/unknown verification |
| `oauth.authn.dependency.latency` | Timer | seconds | End-to-end authn decision (cache+network+retry) |
| `oauth.resource.requests` | Counter/HTTP server metric | requests | User-facing RS requests theo outcome |
| `oauth.revocation.enforcement.delay` | Timer/measurement | seconds | Độ trễ nhận revoke qua nhiều RS, cần test/control |
| `oauth.introspection.response.validation.failures` | Counter | failures | Active/schema/audience/issuer contract failures |

**Lựa chọn thực tế:** Một số metrics có thể tận dụng `http.server.requests`, HTTP client observations, `resilience4j.*`, cache metrics của Micrometer/Spring Boot. **Không double-instrument** một event dưới hai tên rồi cộng cả hai.

### Vì sao không chỉ dùng HTTP client 5xx metric?

Timeout có thể xảy ra **trước HTTP response** và không có status code; HTTP client observations có thể dùng `status="IO_ERROR"` hoặc `exception=...` tùy instrumentation. Một **typed introspection outcome** bổ sung giúp phân biệt AS protocol, token invalid và dependency unknown.

## 8. Label design: cardinality thấp và không lộ token

Các labels tương đối an toàn khi nằm trong allowlist:

| Label | Ví dụ | Điều kiện |
|---|---|---|
| `rs` | `orders-api`, `billing-api` | Giá trị trusted, số lượng giới hạn |
| `as_profile` | `main-as`, `tenant-enterprise-class` | Logical ID do server config quản lý |
| `operation` | `introspection` | Enum cố định |
| `outcome` | `verified_active`, `verified_inactive`, `timeout`, `error` | Enum/known taxonomy |
| `timeout_stage` | `connect`, `read`, `pool`, `overall`, `unknown` | Bounded enum |
| `cache_result` | `hit`, `miss`, `expired` | Bounded enum |
| `region` | `ap-southeast-1` | Chỉ các vùng deployment thực tế |
| `deployment` | `blue`, `green` | Được service discovery/config cho phép |

**Không làm label:**

- `token` hoặc full token fingerprint/HMAC.
- `sub`, email, phone, username.
- Raw `client_id` nếu có hàng triệu third-party clients; dùng **client class** nếu cần.
- `tenant_id` tự do nếu có hàng trăm nghìn tenants; dùng tenant tier/profile hoặc restricted audit.
- `aud` URL đầy đủ có tenant/user-specific resource.
- `introspection_uri` gồm host/path tự do hoặc query/credentials.
- `exception.getMessage()`, request URL full, `Authorization`.
- `request_id`/`trace_id` trong metrics tags (cardinality gần như 1:1 với requests).

### Tính cardinality trước khi triển khai

Giả sử 5 RS × 4 AS profiles × 3 regions × 8 outcomes × 5 stages:

\[
5 \times 4 \times 3 \times 8 \times 5 = 2{,}400
\]

Đó là **2.400 combinations tiềm năng chỉ cho một metric**; histogram còn có nhiều buckets theo từng combination. Tránh gắn mọi chiều cùng lúc. Những label không áp dụng cho một metric nên **loại bỏ**, không dùng một tag `tenant_id` không giới hạn vì “rất hữu ích cho debug”.

**Micrometer `MeterFilter` và governance** có thể whitelist/deny tags bất thường; đây là defense in depth, không thay review tại code.

## 9. Prometheus: chọn tên và đơn vị nhất quán

Giả sử application dùng Micrometer:

```java
Counter.builder("oauth.introspection.remote.attempts")
    .tag("rs", "orders-api")
    .tag("as_profile", "main-as")
    .tag("outcome", "timeout")
    .register(registry)
    .increment();
```

Prometheus exporter thường expose metric:

```text
oauth_introspection_remote_attempts_total{
  rs="orders-api",
  as_profile="main-as",
  outcome="timeout"
} 12.0
```

Với Micrometer `Timer.builder("oauth.introspection.remote.duration")`, exporter có thể tạo `oauth_introspection_remote_duration_seconds_count` và `_sum`; `_bucket` chỉ xuất hiện khi **histogram buckets được cấu hình** (ví dụ `publishPercentileHistogram`/SLO boundaries phù hợp). Không giả bộ `histogram_quantile` chạy chỉ vì có Timer.

### Units

- Timeout counter: **số lần** xảy ra, không phải milliseconds.
- Duration histogram: Prometheus thông thường **seconds**.
- Pool pending gauge: số yêu cầu đang chờ.
- Circuit state: boolean/state, không phải request count.
- `exp`: Unix epoch **seconds** khi theo OAuth contract; đừng nhầm millis.
- Counter là cumulative; dashboard thường dùng `rate()`/`increase()` theo cửa sổ, không vẽ trực tiếp cumulative total làm “tốc độ”.

### Đặt metric name theo semantics

Một metric tên `timeout_total` không đủ. Tên có ``remote.attempts`, ``logical.checks` và `outcome` tốt hơn vì người đọc biết **đối tượng được đếm**. Nếu hệ thống đã có naming standard khác, dùng standard của tổ chức; quan trọng nhất là **định nghĩa không mơ hồ và labels ổn định**.

## 10. PromQL: remote timeout ratio có mẫu số đúng

Giả sử tất cả remote attempts đều tăng counter `oauth_introspection_remote_attempts_total` và được gắn một outcome trong allowlist.

**Remote timeout attempts mỗi giây:**

```promql
sum by (rs, as_profile) (
  rate(oauth_introspection_remote_attempts_total{
    outcome="timeout"
  }[5m])
)
```

**Toàn bộ remote attempts mỗi giây:**

```promql
sum by (rs, as_profile) (
  rate(oauth_introspection_remote_attempts_total[5m])
)
```

**Remote timeout rate theo tỷ lệ**, chỉ hiển thị khi có đủ traffic:

```promql
sum by (rs, as_profile) (
  rate(oauth_introspection_remote_attempts_total{
    outcome="timeout"
  }[5m])
)
/
sum by (rs, as_profile) (
  rate(oauth_introspection_remote_attempts_total[5m])
)
```

Nếu metric không có series `outcome="timeout"` khi chưa từng timeout, tử số có thể **absent**, không nhất thiết là zero. Với production dashboard, cần **recording rule/zero-series strategy và gating theo volume**. Không tự dùng `or vector(0)` khiến các RS/AS có label khác nhau biến mất hoặc sai series matching.

**Đếm attempts bị timeout trong 10 phút:**

```promql
sum by (rs, as_profile) (
  increase(oauth_introspection_remote_attempts_total{
    outcome="timeout"
  }[10m])
)
```

`increase` có thể trả giá trị không nguyên do Prometheus extrapolation; dùng để đo xu hướng/window, không coi chính xác như database audit count.

## 11. PromQL: logical failures và HTTP impact

Một logical verification có thể retry 3 lần; cần đếm **một final outcome** cho mỗi logical check, không đếm 3 lần.

Giả sử:

```text
oauth_introspection_logical_checks_total{
  rs="orders-api",
  outcome="verified_active"
}
oauth_introspection_logical_checks_total{
  rs="orders-api",
  outcome="verified_inactive"
}
oauth_introspection_logical_checks_total{
  rs="orders-api",
  outcome="unknown_timeout"
}
oauth_introspection_logical_checks_total{
  rs="orders-api",
  outcome="unknown_as_error"
}
```

**Logical-check timeout impact ratio:**

```promql
sum by (rs) (
  rate(oauth_introspection_logical_checks_total{
    outcome="unknown_timeout"
  }[5m])
)
/
sum by (rs) (
  rate(oauth_introspection_logical_checks_total[5m])
)
```

**Protected HTTP request impact** cần metric ở HTTP layer, ví dụ `oauth_authn_decisions_total` theo `cause="introspection_timeout"`; không suy tất cả HTTP 401 là timeout:

```promql
sum by (rs) (
  rate(oauth_authn_decisions_total{
    cause="introspection_timeout"
  }[5m])
)
/
sum by (rs) (
  rate(oauth_resource_requests_total[5m])
)
```

**Chú ý cardinality và counting semantics:** Nếu `oauth_authn_decisions_total` đếm một lần mỗi logical check nhưng `oauth_resource_requests_total` đếm HTTP requests, đó **không phải một tỷ lệ request impact hợp lệ** khi một request thực hiện nhiều checks. Muốn HTTP impact phải instrument **một counter theo kết quả của chính HTTP request** hoặc dùng user-facing HTTP request metrics với trusted low-cardinality cause.

## 12. Histograms/percentiles: timeout metric không chỉ là Counter

Một Counter trả lời “bao nhiêu attempts timeout?”; một Timer/histogram trả lời “remote introspection nhanh hay chậm trước khi chạm deadline?”.

### Nguyên tắc histogram

- Record duration của **mỗi outbound attempt**, kể cả thất bại/timeout, với outcome tag để phân tích.
- Chọn buckets phù hợp SLO/timeout budget; không nhất thiết cần hàng trăm buckets.
- Publish server-side histogram để Prometheus có `_bucket`.
- Percentile `p95/p99` nên tính từ histogram aggregated khi muốn so nhiều pods, **không lấy trung bình p95 của từng pod**.
- Đo cả **end-to-end logical validation latency**, gồm cache lookup, retries và policy parsing, khi cần user-facing SLI.
- Thời gian đo bằng **monotonic clock** như `System.nanoTime()`, không lấy wall-clock timestamp trừ để ghi event.

Ví dụ p95 remote latency:

```promql
histogram_quantile(
  0.95,
  sum by (le, rs, as_profile) (
    rate(oauth_introspection_remote_duration_seconds_bucket[5m])
  )
)
```

Ví dụ average latency:

```promql
sum by (rs, as_profile) (
  rate(oauth_introspection_remote_duration_seconds_sum[5m])
)
/
sum by (rs, as_profile) (
  rate(oauth_introspection_remote_duration_seconds_count[5m])
)
```

**Điểm quan trọng:** Nếu histogram bao gồm timeout requests, p95 có thể tăng do deadline truncation; nếu chỉ record success thì p95 **không phản ánh** các chờ lâu nhất. Nên công bố rõ phạm vi: all attempts, successful only hay riêng timeouts.

## 13. Timeout budget: một deadline có thể bị tiêu nhiều lần

Ví dụ **giả định**, không là khuyến nghị chung:

```text
HTTP API total latency budget                 1000 ms
Business/domain work budget                    350 ms
OAuth authn total budget                       400 ms
Safety margin / serialization                   250 ms

Authn budget:
  pool acquire                                   40 ms
  connect + TLS                                 100 ms
  AS read                                       200 ms
  parse/validate                                 20 ms
  reserved margin                                40 ms
```

Nếu client có `readTimeout=500ms` và ứng dụng retry **3 lần**, tổng AS wait có thể đã vượt 1500ms, **không phù hợp** `authn budget=400ms`.

### Thiết kế deadline

1. Xác định user-facing request deadline từ gateway/RS.
2. Trích ngân sách còn lại cho authn, bao gồm pool/DNS/TLS/read/retry.
3. Chọn per-attempt timeouts và **overall deadline**, không chỉ read timeout.
4. Retry tối đa trong thời gian còn lại; có backoff/jitter khi phù hợp.
5. Không retry AS `active:false` như dependency transient error.
6. Không retry vô hạn AS HTTP 401 do RS credential sai; cần alert/operator fix.
7. Khi quá deadline, **no principal** (trừ verified cache còn TTL theo policy).
8. Instrument `deadline_exceeded` riêng nếu nhận biết được từ timeout adapter.
9. Đo user-facing p95/p99 để xem authn budget có làm SLA API bị vi phạm.
10. Không tự giảm security validation để đạt latency.

**Timeout không thay `exp` của token.** `exp` quyết định token còn có hiệu lực đến khi nào; timeout/deadline quyết định RS còn bao nhiêu thời gian chờ AS trả trạng thái.

## 14. Caching có thể che AS outage hoặc khiến timeout tăng đột ngột

Với opaque token, RS có thể cache kết quả RFC 7662 trong một TTL bảo mật. Khi tỷ lệ cache hit cao, **remote timeout ratio** không phản ánh đầy đủ user impact trong từng thời điểm.

```text
Minute 00:
  95% introspection cache hit
  AS remote timeout rises from 0% to 70%
  User-facing auth failure still 3.5%

Minute 05:
  Many positive cache entries expire
  Cache miss volume grows
  AS remote timeout remains 70%
  User-facing auth failure now 45%
```

**Đây là timeline minh họa**, không phải mô hình tính chính xác số lượng. Cần dashboard có **cache hit ratio, hit freshness, remote attempt rate, logical outcome và HTTP impact cùng nhau**.

### Cache metrics cần biết

| Chỉ số | Câu hỏi |
|---|---|
| `cache.lookup.result=hit` | Bao nhiêu logical verifications không cần gọi AS? |
| `cache.lookup.result=miss` | Nguồn tải từ RS tới AS? |
| `cache.lookup.result=expired` | Bao nhiêu entry hết TTL/`exp`? |
| `cache.evictions` | Có eviction do capacity hay policy change? |
| `cache.inflight_loads` | Có stampede/singleflight khi nhiều requests cùng token? |
| `cache.positive_ttl_seconds` (config) | Freshness/revocation budget của RS? |
| `cache.policy_revision` (audit/config, không unbounded label) | Cache có còn phù hợp trust policy? |
| `authn.final_outcome=unknown_timeout` | Timeout thực sự làm user-facing authn thất bại bao nhiêu lần? |

### Bất biến bảo mật

- Cache **chỉ positive verified metadata**, không cache `active:true` từ input chưa kiểm.
- TTL không được kéo dài quá `exp` nếu response có expiration.
- Cache key/context phải phân vùng theo AS/RS credential, audience, tenant/policy khi những yếu tố ấy ảnh hưởng kết quả.
- Sender-constrained proof (DPoP/mTLS) **phải kiểm trên request hiện tại**, không coi cache hit là proof.
- AS outage **không tự gia hạn stale cache**; nếu cache đã hết TTL, fail closed.
- Đo **revoke-to-deny lag**, không coi “timeout thấp hơn” là cải thiện nếu hệ thống tăng TTL vô hạn.

**Metric cache hit cao không chứng minh token an toàn**. Nếu implementation cache sai key hoặc TTL, user có thể thấy ít lỗi nhưng security boundary đã suy yếu.

## 15. Retry: phân biệt attempt, logical result và amplification

Một logical verification có thể thực hiện nhiều outbound calls:

```text
L1:
  attempt #1 -> read timeout
  attempt #2 -> read timeout
  attempt #3 -> active:true
  final logical outcome -> verified_active

L2:
  attempt #1 -> read timeout
  attempt #2 -> deadline exceeded before next outbound call
  final logical outcome -> unknown_timeout
```

Khi instrument:

- **Attempt metrics**: L1 có 3 attempts, 2 timeouts; L2 có 1 attempt timeout.
- **Logical metrics**: L1 **1 success**; L2 **1 unknown_timeout**.
- **Retry metrics**: L1 có 2 retries đã khởi chạy; L2 có thể không có retry thực sự thứ hai.
- **HTTP outcomes**: nếu L1 và L2 là hai HTTP requests riêng, L1 có thể 200 sau ACL, L2 phải fail closed.
- **Timeout stage**: `overall_deadline_exceeded` sau #1 không nhất thiết là một AS attempt timeout thêm.

### Retry budget phải được tính một lần

Không đặt một retry interceptor trong HTTP client và một retry ngoài introspector, mỗi tầng mặc định retry 3 lần mà không biết tầng kia. Điều này có thể biến **1 request thành 9 remote attempts**, khiến AS outage trầm trọng hơn.

Metric `retry.attempts` phải đếm **retry thực sự**, không đếm lần đã lên lịch nhưng bị hủy trước outbound. Có thể bổ sung `retry.exhausted` logical outcome. Retry policy chỉ thử transient failures có căn cứ, không retry `active:false` hoặc sai audience/scope.

### Thước đo amplification

\[
A_{retry} = \frac{\text{remote attempts}}{\text{logical cache misses requiring remote validation}}
\]

Nếu \(A_{retry}=3.8\), trung bình gần 4 attempts trên mỗi logical miss; hãy xem retry stacking, hedging và circuit breaker. Với không traffic, mẫu số bằng 0: không tuyên bố amplification = 0.

## 16. Circuit breaker, bulkhead và connection pool: ba kiểu từ chối khác nhau

| Cơ chế | Quyết định | Có outbound AS attempt không? | Metric cần |
|---|---|---|---|
| Circuit breaker **open** | Không gọi AS | Không | `circuit.reject_total` / `state` |
| Bulkhead rejected | Không còn concurrency permit | Không | `bulkhead.rejected_total` |
| Pool acquire timeout | Không lấy được HTTP connection kịp hạn | Có logical remote call nhưng không nhất thiết có network send | `timeout_stage=pool` |
| AS connect/read timeout | Attempt có thể đã gửi socket/HTTP | Có | `timeout_stage=connect/read` |
| Local request deadline hết trước AS call | Không đủ thời gian để gửi | Không | `deadline_exceeded_before_remote` |
| AS HTTP 429 | AS đã trả response | Có | `as_rate_limited` |
| AS HTTP 401 vì RS credential | AS đã từ chối caller | Có | `as_client_auth_error` |

**Không gom circuit open thành `remote_timeout`**: nếu circuit mở, số outbound attempts giảm, dashboard timeout ratio có thể giảm về 0, nhưng **logical failures có thể tăng**. Một alert chỉ theo timeout attempts có thể tự biến mất ngay khi outage trở nên nặng nhất.

### Giám sát dependency saturation

- `connection_pool_pending` và `pool_max` (nếu HTTP client instrument).
- `inflight`, `bulkhead.rejected`.
- `circuit.state`, transitions và thời lượng open.
- AS remote error/timeout ratio.
- AS logical auth failure impact.
- HTTP 5xx/503 user-facing error rates.
- Cache hit ratio và expiration bursts.

Circuit breaker giúp bảo vệ tải, **không cho phép fallback authenticated principal giả**.

## 17. Spring Security: cắm instrumentation ở đâu?

Với Servlet Resource Server, `OpaqueTokenIntrospector` thường là interface:

```java
public interface OpaqueTokenIntrospector {
    OAuth2AuthenticatedPrincipal introspect(String token);
}
```

Một application có thể trang trí **remote delegate** bằng wrapper đo timeout. Tuy nhiên có ít nhất **ba điểm khác nhau**:

```text
Bearer filter
    |
    v
Trusted AS/RS resource profile selected
    |
    v
Logical verification timer + final outcome
    |
    v
Verified cache lookup
    | hit (still validate policy)
    | miss
    v
Observed REMOTE introspector  <-- count remote attempts / time
    |
    v
Authenticated AS over HTTPS
    |
    v
Issuer/audience/exp/tenant/scope validation
    |
    v
Cache only verified allowed state; return principal
```

Mô hình chính xác của cache/validator có thể khác: nếu một AS adapter đã enforce resource binding trước khi trả `active:true`, wrapping order thay đổi theo project. **Điều phải giữ** là *không đếm cache hit thành remote request* và *không cache state chưa validate cho context khác*.

### Không đặt wrapper sai tầng

- Nếu bọc **ngoài cache** rồi gọi metric `remote_attempts`, cache hits sẽ bị đếm thành remote attempts.
- Nếu bọc **trong retry layer** từng HTTP call, sẽ thấy từng attempt đúng, nhưng không đo **overall logical deadline**.
- Nếu bọc **ngoài retry layer** mà gọi metric `remote_attempts`, một logical call có 3 retries lại chỉ được đếm 1.
- Nếu bọc **sau permission validator** và suy mọi `BadOpaqueTokenException` là `active:false`, sẽ nhầm audience rejection.
- Nếu chỉ dùng HTTP client `http.client.requests`, có thể thiếu pool acquisition time/local deadline.

**Kế hoạch tốt:** Một observed remote HTTP-attempt adapter; một observed logical-verification adapter; một user-facing request metric. Định nghĩa ownership của từng meter để tránh double count.

## 18. Ví dụ Java: Micrometer `Timer` + `Counter` trong introspector decorator

Sau đây là skeleton đo **mỗi lần gọi delegate**. Nó chỉ được đặt tên **remote attempt** khi `delegate` đại diện đúng **một outbound attempt**, không chứa cache/retry. Nếu delegate đã có retry nội bộ, gọi nó là `remote operation` thay vì attempt hoặc instrument HTTP transport thật.

```java
import java.net.SocketTimeoutException;
import java.net.http.HttpTimeoutException;
import java.util.concurrent.TimeUnit;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class ObservedRemoteIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final MeterRegistry meters;
    private final String asProfile;
    private final String resourceServer;

    public ObservedRemoteIntrospector(
            OpaqueTokenIntrospector delegate,
            MeterRegistry meters,
            String asProfile,
            String resourceServer
    ) {
        this.delegate = java.util.Objects.requireNonNull(delegate);
        this.meters = java.util.Objects.requireNonNull(meters);
        // Values MUST originate from a bounded, trusted config registry.
        this.asProfile = requireApproved(asProfile);
        this.resourceServer = requireApproved(resourceServer);
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String rawToken) {
        long startNanos = System.nanoTime();
        String outcome = "success";

        try {
            return delegate.introspect(rawToken);
        } catch (BadOpaqueTokenException rejected) {
            // Rejected by delegate, but this exception ALONE does not
            // prove AS active:false vs a resource-policy rejection.
            outcome = "rejected";
            throw rejected;
        } catch (RuntimeException failure) {
            outcome = containsTimeoutType(failure)
                ? "timeout"
                : "remote_error";
            throw failure; // Never fabricate an authenticated principal.
        } finally {
            long elapsedNanos = System.nanoTime() - startNanos;
            if (elapsedNanos < 0) {
                elapsedNanos = 0; // Defensive; nanosecond rollover rare.
            }

            Counter.builder("oauth.introspection.remote.attempts")
                .tag("as_profile", asProfile)
                .tag("rs", resourceServer)
                .tag("outcome", outcome)
                .register(meters)
                .increment();

            Timer.builder("oauth.introspection.remote.duration")
                .tag("as_profile", asProfile)
                .tag("rs", resourceServer)
                .tag("outcome", outcome)
                .publishPercentileHistogram()
                .register(meters)
                .record(elapsedNanos, TimeUnit.NANOSECONDS);
        }
    }

    private static boolean containsTimeoutType(Throwable failure) {
        // Typed cause traversal only. Never parse message strings.
        int depth = 0;
        for (Throwable cause = failure;
             cause != null && depth < 12;
             cause = cause.getCause(), depth++) {

            if (cause instanceof SocketTimeoutException
                    || cause instanceof HttpTimeoutException
                    || cause instanceof java.util.concurrent.TimeoutException) {
                return true;
            }
        }
        return false;
    }

    private static String requireApproved(String input) {
        if (input == null || !input.matches("[a-z0-9-]{1,40}")) {
            throw new IllegalArgumentException(
                "Only configured low-cardinality meter labels allowed");
        }
        return input;
    }
}
```

### Giới hạn quan trọng

1. Đây là **skeleton theo Micrometer/Spring Security versions có APIs tương ứng**; imports, classpath và builder behavior cần xác minh theo BOM.
2. `SocketTimeoutException`/`HttpTimeoutException`/`TimeoutException` phát hiện timeout **được wrap theo cause chain**, nhưng không gán chính xác stage. Một HTTP client có thể ném exception khác; nếu không có typed proof, `remote_error` đúng hơn việc bịa `timeout`.
3. `BadOpaqueTokenException` có thể đại diện token invalid hoặc custom validation rejection. Instrument **ở protocol adapter** nếu cần phân biệt `active:false`.
4. Không log hay tag `rawToken`; code **chỉ truyền lại** cho delegate.
5. `publishPercentileHistogram()` tạo nhiều series; chọn bucket policy và label budget trước khi dùng ở quy mô lớn.
6. Nếu `meters` ghi metric bị lỗi trong `finally`, production có thể cần guard để **telemetry failure không thay đổi kết quả authentication**; kiểm behavior của registry exporter trong project.
7. `elapsedNanos` đo tổng thời gian delegate; nếu delegate retry hoặc cache, **metric name phải được sửa cho đúng semantics**.
8. Builder `register()` mỗi call thường lấy lại meter theo name+tags từ registry nhưng có chi phí; ở hot path có thể pre-register fixed outcomes/timers hoặc dùng `MeterProvider` phù hợp với Micrometer version.
9. `System.nanoTime()` là monotonic clock cho elapsed time, không có ý nghĩa timestamp token `exp`.
10. Cần thêm **separate logical timer** để thấy final user-facing impact sau retries/cache.

**Đừng coi wrapper timeout là giải pháp resilience**. Nó chỉ đo, không tự đặt read/connect timeout, retry policy hoặc fail-closed authentication.

## 19. Wiring Spring Boot: đi qua đúng introspector

Ý tưởng cấu hình application-specific:

```java
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration(proxyBeanMethods = false)
public class IntrospectionObservabilityConfiguration {

    @Bean
    OpaqueTokenIntrospector observedIntrospector(
            IntrospectionSettings settings,
            MeterRegistry metrics
    ) {
        OpaqueTokenIntrospector remote =
            SpringOpaqueTokenIntrospector
                .withIntrospectionUri(settings.uri())
                .clientId(settings.clientId())
                .clientSecret(settings.clientSecret())
                .build();

        OpaqueTokenIntrospector observed =
            new ObservedRemoteIntrospector(
                remote, metrics,
                settings.trustedAsProfile(),
                settings.resourceServerId()
            );

        // Application-defined policy wrapper; must validate aud/issuer/
        // expiry, tenant if required, then cache only trusted results.
        return new StrictResourceValidatingIntrospector(
            observed, settings.resourcePolicy()
        );
    }
}
```

`IntrospectionSettings` và `StrictResourceValidatingIntrospector` là **application-specific types, không phải Spring APIs có sẵn**. Builder `SpringOpaqueTokenIntrospector.withIntrospectionUri(...)` có ở những version hỗ trợ nó; dự án có thể dùng constructor với `RestOperations`/`RestClientOpaqueTokenIntrospector` theo BOM.

### Bảo đảm cấu hình

- Introspection URI đến **AS allowlisted HTTPS**, không từ token, query hoặc header.
- RS client credential trong secret manager, không hardcode/traces.
- HTTP client có connect/read/deadline/pool timeout thực tế; wrapper không tự đặt.
- Nếu dùng resilience retry/circuit breaker, đặt instrument ở lớp **phù hợp**: per attempt bên trong retry, logical outcome bên ngoài.
- Nếu dùng cache, instrument lookup riêng; validator phải chạy/đảm bảo mỗi cache hit còn đúng audience/tenant/policy.
- HTTP `SecurityFilterChain` phải sử dụng **chính bean observed validated**, không bean auto-config khác.
- Spring Security filter challenge/error handling không được echo AS response/exception/token.
- Prometheus/Micrometer registry phải là registry production thực, không đổi log semantics và không tăng cardinality quá mức.

### Test chính xác wiring

Test raw Bearer header → Spring filter → observed wrapper → remote fake AS. Assert **remote attempts=1**, logical checks=1, timer count=1; with valid cache hit, remote attempts **không tăng**. Test một request với retry #2 phải tăng remote attempts 2 (nếu instrument từng attempt).

## 20. Tách deadline telemetry khỏi error-classification policy

Trong Spring `OpaqueTokenIntrospector`, caller có thể chỉ thấy `OAuth2IntrospectionException`/`BadOpaqueTokenException` (tùy version, custom adapter). Để phân loại network/protocol đúng, **đừng phân tích text của exception**.

Một thiết kế rõ hơn:

```text
TrustedASClientResult:
  VERIFIED_ACTIVE(metadata)
  VERIFIED_INACTIVE
  AS_CLIENT_AUTH_FAILURE
  AS_RATE_LIMIT
  AS_5XX
  AS_SCHEMA_FAILURE
  NETWORK_TIMEOUT(stage)
  NETWORK_OTHER_FAILURE
  CLIENT_DEADLINE_EXCEEDED
```

Đây là **typed-result model do ứng dụng định nghĩa**, không phải chuẩn trả về của Spring. Adapter quyết định loại dựa trên HTTP status, JSON `active` nghiêm ngặt và transport typed exceptions. Sau đó:

- **Metric**: ghi outcome/stage từ typed result.
- **Authn**: chỉ active + resource checks mới tạo authenticated principal.
- **Errors**: unknown dependency outcome không bị chuyển thành “verified inactive”.
- **HTTP**: status public (401/503) phụ thuộc configured handler và RFC 6750 contract.
- **Logs**: ghi category/request ID, không exception message/raw body.

### AS HTTP 401 khác `active:false`

AS trả 401 vì `client_id`/`client_secret` của **RS introspection caller** sai; không có lý do gắn `invalid_token` vào access token của user. `verified_inactive` chỉ có khi AS **hợp lệ** trả response `active:false` theo RFC 7662 hoặc trusted validation contract đưa ra conclusion tương đương.

## 21. Instrument timeout thực tế ở HTTP transport

Nếu muốn biết `connect` vs `read` vs `pool`, instrumentation chỉ ở wrapper `OpaqueTokenIntrospector` có thể không đủ.

### Chiến lược transport-aware

- **Apache HttpClient**: instrument connection lease/acquire, connect, TLS, response wait qua APIs/events phù hợp version; đo pool pending/max.
- **Reactor Netty (reactive stack)**: ghi client pool acquire, connect, TLS, response timeout theo metrics/observability hooks; khác Servlet `RestClient`.
- **Java HttpClient**: `HttpConnectTimeoutException`, `HttpTimeoutException` cung cấp phân loại nhất định theo API.
- **Spring RestClient/RestTemplate**: tùy request factory/underlying HTTP client, exception có thể wrap qua `ResourceAccessException`; cần inspect cause type, không message.
- **Service mesh/Envoy/Nginx**: có metrics riêng cho upstream connect/reset/504; không tự đồng nhất với RS error class.

### Quan trọng với DNS/TLS

Một HTTP client không nhất thiết đo riêng DNS/TLS bằng default Micrometer observation. Nếu không có hook/cấu hình, ghi `unknown_network_timeout` thay vì ước đoán stage. Không biến metric instrumentation thành interceptor đọc/ghi form body chứa token.

### Timeout config và test

- Config connect timeout hữu hạn.
- Config response/read timeout hữu hạn.
- Nếu pool, có acquire timeout/queue cap.
- Config overall deadline/deadline propagation ở logical operation.
- Retry không vượt deadline.
- Circuit/bulkhead rejection là outcomes riêng.
- Load test để xác nhận configured timeouts thực sự áp dụng sau upgrade HTTP client.

## 22. OpenTelemetry: traces giải thích tại sao metric tăng

Metrics trả lời “bao nhiêu timeout?”; traces giúp giải thích **hop nào và dependency nào** gây chậm.

Ví dụ trace an toàn:

```text
trace_id: (opaque correlation identifier)
resource_server: orders-api
span: oauth.introspection
  as_profile: main-as
  operation: introspection
  attempt_index: 2
  outcome: timeout
  timeout_stage: read
  duration_ms: 305
span: oauth.authentication
  final_outcome: unknown_timeout
  cache_result: miss
  retry_count: 1
span: http.server
  route: GET /api/orders/{id}
  status_code: 503  // only if app explicitly maps dependency failures
```

### Không thêm những field sau vào spans

```text
Authorization: Bearer <token>
introspection.form.token
Authorization: Basic <rs-secret>
client_secret
refresh_token
sub / user.email / phone
raw tenant_id at unbounded scale
http.url including access_token query parameter
exception.message that embeds token or AS response
```

**Sampling không thay redaction**: một trace sampled cũng có thể chứa reusable token. Bật safe allowlist **trước exporter/collector**, test cả proxy và APM agent, không chỉ service logger.

### Exemplars

Một số Prometheus/OpenTelemetry integrations có thể liên kết metric sample tới trace ID qua exemplars. Trace ID được xử lý như correlation key, **không đặt raw token hoặc email làm exemplar label**, và bảo vệ quyền truy cập trace backend. Không biến request ID/trace ID thành public log lookup không cần authentication.

## 23. Dashboard: nhìn cả phụ thuộc lẫn người dùng

Một dashboard hữu ích nên chia thành bốn vùng chính:

| Vùng | Panels | Ý nghĩa |
|---|---|---|
| **AS availability** | Remote attempts/s, timeout ratio, 5xx, 401 AS client, 429, histogram p95/p99 | AS/network có vấn đề gì? |
| **RS resilience** | Cache hit/miss/expired, retry amplification, circuit state, bulkhead reject, pool pending | RS đang chống overload hay che lỗi? |
| **End-user impact** | Logical unknown rate, 401 vs 403 vs dependency failure, authenticated HTTP success %, authn latency p95 | User có bị từ chối trái mong muốn không? |
| **Security freshness** | Token revocation-to-deny, policy invalidations, stale cache attempted, wrong audience/tenant denials | Có đánh đổi an toàn để giảm timeout? |

### Dashboard labels

- Filter theo bounded `rs`, `as_profile`, `region`, `deployment`.
- Không filter theo raw token, unlimited tenant IDs hay token fingerprint.
- Dùng route template thay full URL.
- Áp reporting window hợp lý: 5m cho nhanh, 1h/24h cho xu hướng.
- Có panel `up`/scrape success/no traffic: **không có metric** khác **metric=0**.
- Annotate AS deployments, RS releases, registry credential rotation, cache policy changes, regional incidents.

**Một panel timeout bằng 0 trong khi circuit breaker mở 100% là tín hiệu xấu**, không phải một ngày hoạt động hoàn hảo.

## 24. Ví dụ alert: tỷ lệ + đủ volume + logical impact

Ngưỡng sau là **đề xuất minh họa để thảo luận với SRE**, không là ngưỡng universal:

```text
Warning:
  remote timeout ratio > 2% over 10m
  AND >= 20 remote attempts in 10m

Critical:
  logical unknown_timeout ratio > 5% over 5m
  AND >= 50 logical checks in 5m

Dependency urgent:
  circuit open OR bulkhead rejection high
  AND protected-request dependency failures sustained

Security urgent:
  revocation enforcement lag exceeds approved maximum
```

### PromQL minh họa cho AS remote timeout

```promql
(
  sum by (rs, as_profile) (
    increase(oauth_introspection_remote_attempts_total{
      outcome="timeout"
    }[10m])
  )
  /
  sum by (rs, as_profile) (
    increase(oauth_introspection_remote_attempts_total[10m])
  )
) > 0.02
and on (rs, as_profile)
sum by (rs, as_profile) (
  increase(oauth_introspection_remote_attempts_total[10m])
) >= 20
```

**Cảnh báo này chỉ hoạt động đúng khi exporter luôn tạo các series outcome cần thiết** hoặc recording rules xử lý absent series có chủ đích. Nếu không có `outcome="timeout"` series, cần logic zero-fill có scope label tương ứng; không bỏ qua vấn đề này và gọi “0 timeout”.

### Burn rate và SLO

Nếu SLO remote-timeout reliability đặt mục tiêu ≤0,1% bad attempts, burn rate = observed bad-rate / 0,001. Ví dụ observed 1% → burn 10×. **Đây là một SLO dành cho dependency**, không tự đồng nhất user-facing availability SLO khi cache/retries tồn tại. Multi-window alert (ví dụ short 5m + long 1h) có thể lọc nhiễu; thresholds phải tune theo historical data và incident impact.

## 25. Low traffic, scrape gaps và “no data” không phải zero

Một RS ít traffic có thể chỉ nhận 3 remote attempts mỗi 10 phút:

```text
1 timeout / 3 attempts = 33.3%
```

Tỷ lệ lớn nhưng chỉ có 3 events; alert 33% liên tục có thể nhiễu. Ngược lại một RS quan trọng không có metric nào vì exporter chết **không được coi 0 timeout**.

### Bốn trường hợp

1. **No traffic**: `N_R=0`, ratio không xác định; hiển thị `No traffic`, không 0% như thành tích.
2. **No scrape/metrics exporter outage**: không biết dữ liệu, cần alert theo `up`/scrape timestamp/service health.
3. **No timeout samples**: phải có zero series strategy hoặc count outcome=success và ratio zero-fill theo series trust set; phân biệt với no scrape.
4. **Low volume**: ưu tiên absolute count + longer window, service-critical probes/synthetic monitoring nếu phù hợp.

### PromQL ghi chú

`clamp_min(denominator, 1)` có thể tránh division by zero nhưng **làm mất tín hiệu denominator=0**; chỉ dùng nếu dashboard đồng thời hiển thị request volume và data availability. `or vector(0)` có thể tạo time series không gắn `rs/as_profile` đúng; với per-resource alerts, muốn fill 0 thì dùng denominator/metadata series đã biết để giữ labels, không có một công thức chung cho mọi topology.

**No data != healthy, và không có AS call != không có AS outage.**

## 26. SLI/SLO: không đánh đồng dependency timeout với availability

**SLI** (Service Level Indicator) là phép đo một tính chất khách hàng hoặc hệ thống cần; **SLO** (Service Level Objective) là mục tiêu cho SLI trong một cửa sổ. Với opaque token introspection, có thể có SLI:

- **Dependency attempt availability**: % attempts có response đã xác minh hoặc bị AS trả inactive theo protocol, tách với timeout/network failure.
- **Logical authentication availability**: % token verification checks đưa ra **kết luận đáng tin** trong deadline, kể cả cache hit.
- **Protected request availability**: % HTTP requests hợp lệ được phục vụ trong time budget theo policy; không coi một 403 đúng quyền là outage.
- **Authentication latency**: p95/p99 từ nhận Bearer tới final authn result.
- **Revocation freshness**: khoảng thời gian từ AS revoke cho tới **mọi** RS liên quan từ chối token.
- **Security decision correctness**: không có fail-open khi AS unavailable; thường theo test/audit hơn là một error-rate metric.

### Ví dụ SLO giả định

```text
SLO A:
  >= 99.9% logical authn checks within 400 ms
  over rolling 30 days
  except expected invalid credentials, which are legitimate denies

SLO B:
  <= 0.1% remote introspection attempts timeout
  over rolling 7 days

SLO C:
  revoked token must be rejected at all target RS within 10s
  under defined operational conditions
```

**Ba mục tiêu có trade-offs**. Tăng positive cache TTL có thể làm SLO A/B trông tốt lên, nhưng **làm SLO C xấu đi** nếu không có invalidation. Bất kỳ quyết định resilience nào cũng cần cả **availability budget** và **security freshness budget**.

### Error budget

Nếu mục tiêu cho phép tối đa 0,1% logical checks không có verified decision trong 30 ngày, thì **error budget bằng 0,001 × số eligible logical checks**, không tính token invalid đúng protocol là outage. Chọn `eligible` rõ ràng: malformed token/invalid credentials có thể bị loại khỏi SLI service reliability, nhưng vẫn phải đo chống abuse. Công thức phải gắn với metric có outcome đúng, không dùng chung HTTP 401 count.

## 27. User-facing HTTP semantics và metric timeout

Khi RS không có verified cache còn TTL và AS timeout, RS **không được authenticate** token. Spring Security default filter/entry-point có thể trả HTTP 401 theo configuration; một service có thể custom mapping sang **503 dependency unavailable** để client không hiểu nhầm token expired. **Không khẳng định 503 là hành vi mặc định của Spring**.

### Bảng tách lỗi

| HTTP outcome | Nguyên nhân có thể | Metric nào giúp phân biệt |
|---|---|---|
| 401 Bearer `invalid_token` | Verified inactive/expired/wrong audience | `authn.decision=token_rejected` |
| 401 do dependency exception mapping mặc định | AS outage cũng có thể bị map kiểu này | `authn.decision=unknown_dependency` và AS timeout |
| 403 `insufficient_scope` | Verified principal, thiếu quyền | `authz.denial=scope` |
| 403/404 ACL deny | Verified principal nhưng không có object permission | `authz.denial=object_acl` |
| 429 | RS rate limit | `http.rate_limited`, không đồng nhất AS 429 |
| 503 custom | RS không verify vì AS unavailable | `authn.decision=unknown_timeout/as_error` |
| 504 gateway | Gateway request-to-RS timed out | Gateway-specific upstream metric |

**Không kết luận tỷ lệ timeout = tỷ lệ HTTP 401**. Một số 401 là bảo mật hoạt động đúng; một số 503 là lỗi business dependency khác AS; một số AS timeouts được cache verified cover mà user không thấy lỗi.

### Client behavior

- Với `invalid_token` đã xác minh, client có thể xin token mới theo OAuth policy.
- Với `insufficient_scope`, client không nên refresh vô hạn để “lách” quyền.
- Với dependency unavailable, client retry có giới hạn và jitter nếu request idempotent hoặc có idempotency key; không tự logout hàng loạt users.
- Đừng đưa raw Bearer/refresh token vào client telemetry khi nhận 401/503.
- Đặt request deadline end-to-end; không đợi vô hạn do RS retry AS.

## 28. Multi-tenant và nhiều Resource Servers: timeout phải có ngữ cảnh, không lộ PII

Một hệ thống có:

```text
Orders RS           -> shared AS main
Billing RS          -> shared AS main
Inventory RS        -> tenant-specific AS profiles
Admin RS            -> enterprise AS
```

Một AS region có outage có thể ảnh hưởng tất cả RS, nhưng **tác động và TTL cache khác nhau**. Theo dõi per-`rs`, `as_profile`, `region`, **không per-raw tenant/subject/token** trong metric.

### Dashboard views

| View | Bằng chứng cần có |
|---|---|
| AS-centric | Nhiều RS cùng timeout tại cùng `as_profile`/region? |
| RS-centric | Chỉ Orders có pool acquire timeout do client pool bé? |
| Tenant class | Enterprise tenants bị ảnh hưởng nhiều hơn trial class? Dùng bounded tier label |
| Deploy-centric | Sau bản release, timeout chỉ tăng ở `deployment=green`? |
| Policy-centric | Cache TTL giảm làm remote AS load tăng? |
| Security-centric | Timeout làm revocation-to-deny lag vượt SLO? |

**Không ghi full audience URI có tenant slug vào `aud` label**. Nếu cần điều tra tenant cụ thể, dùng **restricted audit logs** với masked/pseudonymized identifiers và quyền truy cập chặt, không bơm nhiều cardinality vào Prometheus.

### AS credential đa RS

Nếu Billing RS dùng credential sai, AS trả HTTP 401: đây là **as_client_auth_error**, không phải timeout. Nếu tất cả RS cùng timeout, tập trung AS/network shared dependency. Nếu chỉ một RS timeout, kiểm pool/TLS/timeout config/chạy gần saturation. Metric phải cho phép phân biệt mà không in `client_secret`.

## 29. Revocation và caching: an toàn hơn p99 thấp

Một AS revoke token T lúc `t=05s`:

```text
t=00  RS introspects T: active:true, exp in future
t=01  RS caches verified result, TTL 30s
t=05  AS revokes T
t=08  RS cache hit, can still accept until TTL unless invalidated
t=30  Cache entry expires
t=31  AS responds active:false
```

Có thể có:

- Remote timeout rate gần 0 (cache hit).
- User-facing authn latency rất thấp.
- **Revocation lag khoảng 26 giây**, không đáp ứng SLO revoke ≤5 giây.

Vậy dashboard cần đo **security freshness**, không chỉ dependency latency.

### Với token sender-bound

mTLS (RFC 8705) hoặc DPoP (RFC 9449) có thể hạn chế replay, nhưng cache hit **không** được bỏ qua sender proof của request hiện tại. Nếu AS timeout mà cached token còn active, xác minh audience/tenant/scope/expiry và sender binding vẫn bắt buộc.

### Đo revoke enforcement lag đúng cách

Đây không phải metric có thể tính đáng tin chỉ từ AS `revoked_at` và RS `cache.size`. Cần:

1. Synthetic token/test account an toàn, riêng môi trường được phép.
2. Ghi sự kiện revoke tại AS với trusted clock.
3. Poll/call RS theo tần suất hợp lý, không lạm dụng prod.
4. Ghi thời điểm từng RS bắt đầu **deny** token.
5. Tính max lag giữa các RS, bao gồm AS replica/cache invalidation.
6. Có quy trình tách client refresh/gateway authn confusion.
7. Dùng metrics aggregate low cardinality, lưu trace/audit test chi tiết ở restricted system.
8. Không dùng production user tokens làm probe.

**Zero timeout không chứng minh zero stale authorization**.

## 30. Fault injection: tạo từng loại timeout có kiểm soát

Không phải mọi “AS lỗi” đều là timeout; test phải chủ ý tạo đúng stage:

| Fault injection | Kết quả mong muốn | Lưu ý |
|---|---|---|
| AS stub nhận connection nhưng không gửi response | Read/response timeout | Đảm bảo request đã đến AS |
| Blackhole TCP connect | Connect timeout | Tùy OS có thể không deterministic |
| HTTP client pool max=1, giữ connection bận | Pool acquire timeout | Cần test đồng thời có latch |
| Delay DNS resolver test double | DNS/overall deadline | Không ảnh hưởng production DNS |
| TLS handshake deliberately stalls | TLS/overall deadline | Cần test server hỗ trợ fault injection |
| AS gửi HTTP 503 ngay | `as_server_error` | **Không đếm timeout** |
| AS gửi HTTP 401 cho RS client | `as_client_auth_error` | **Không đếm timeout** |
| AS gửi JSON `{"active":false}` | `verified_inactive`/rejected | **Không đếm timeout** |
| AS trả JSON `active:"true"` | `as_protocol_error` | Fail closed |
| Client deadline=100ms, AS responds at 300ms | `overall_deadline_exceeded` | Cần client deadline thực sự |
| Circuit breaker forced open | `circuit_open` | Không có outbound AS attempt |
| Bulkhead permit=0 | `bulkhead_rejected` | Không có outbound AS attempt |
| Cache verified hit | `cache_hit_verified` | Không gọi AS |
| Cache expired + AS blackholed | `unknown_timeout` | No principal, no method execution |

### Test phải kiểm nhiều điều

1. Instrument ghi **một remote attempt** khi có một real outbound call.
2. Ghi `outcome=timeout` chỉ khi lỗi timeout có typed evidence.
3. Logical outcome là `unknown_timeout` khi không thể xác minh sau budget.
4. Response public không echo raw token/AS URL/RS credential.
5. Không có `SCOPE_...` hay authenticated principal được fabricate.
6. Protected method/domain repository không được gọi khi unknown.
7. Retry count đúng số attempts thực, không tăng vì planned retry bị hủy.
8. Circuit open/overload metric rõ dù remote timeout count = 0.
9. Cache hit không tăng remote attempts.
10. Kết thúc test không để thread/pool/connection bị treo hoặc giữ SecurityContext.

## 31. Unit test Micrometer wrapper bằng `SimpleMeterRegistry`

Một test chỉ kiểm promQL sau deploy thường phát hiện bug quá muộn. Có thể unit-test metric instrumentation với **Micrometer `SimpleMeterRegistry`**, Mockito và synthetic exceptions.

```java
import static org.assertj.core.api.Assertions.*;
import static org.mockito.Mockito.*;

import java.net.SocketTimeoutException;

import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class ObservedRemoteIntrospectorTests {

    @Test
    void timeoutCountsOneAttemptAndRethrows() {
        var registry = new SimpleMeterRegistry();
        OpaqueTokenIntrospector delegate =
            mock(OpaqueTokenIntrospector.class);

        var failure = new IllegalStateException(
            "Synthetic network failure",
            new SocketTimeoutException("synthetic-only")
        );

        when(delegate.introspect("synthetic-token"))
            .thenThrow(failure);

        var observed = new ObservedRemoteIntrospector(
            delegate, registry, "main-as", "orders-api"
        );

        assertThatThrownBy(
            () -> observed.introspect("synthetic-token")
        ).isSameAs(failure); // preserves fail-closed exception

        double count = registry.get(
            "oauth.introspection.remote.attempts")
            .tags("rs", "orders-api",
                  "as_profile", "main-as",
                  "outcome", "timeout")
            .counter()
            .count();

        assertThat(count).isEqualTo(1.0);

        long timerCount = registry.get(
            "oauth.introspection.remote.duration")
            .tags("rs", "orders-api",
                  "as_profile", "main-as",
                  "outcome", "timeout")
            .timer()
            .count();

        assertThat(timerCount).isEqualTo(1L);
        verify(delegate, times(1)).introspect("synthetic-token");
    }
}
```

### Test khác rất quan trọng

- Delegate trả principal active → outcome `success` 1, timer 1, timeout 0.
- Delegate `BadOpaqueTokenException` → outcome `rejected` 1, **timeout 0**.
- Delegate `IllegalStateException` không cause timeout → `remote_error` 1, **timeout 0**.
- Exception wrapper nhiều tầng nhưng cause `SocketTimeoutException` → timeout 1.
- Fake token chứa email/test canary → metric **không có token label**.
- No registry scrape/exporter failure làm thay đổi principal hoặc exception semantics; nếu meter recording có thể throw, guard telemetry boundary có kiểm thử.
- Success và timeout durations được ghi một lần, không phải hai lần bởi nested wrappers.
- Timer không dùng wall-clock `Instant.now()` để tính elapsed.
- Test meter labels `rs/as_profile` không được lấy từ untrusted token/client request.

**Cảnh báo:** SimpleMeterRegistry không chứng minh Prometheus buckets/exporter đúng. Cần thêm integration test **exposition format** khi dùng histogram_quantile/recording rules.

## 32. AS HTTP stub integration: chứng minh timeout thật

Một fake AS có thể phản hồi theo kịch bản, nhưng cần đi qua HTTP client thực:

```text
Client raw Bearer
  -> Spring Security filter
  -> Observed resource-validation introspector
  -> AS HTTP test server
  -> Micrometer registry
  -> authenticated principal OR fail closed
```

### Kịch bản A — AS active:true

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":true,"scope":"orders:read","aud":["orders-api"],"exp":1956528000}
```

Expected: đúng scope/audience/expiry contract → principal (nếu required metadata khác có đủ), `remote_attempts{outcome="success"}` tăng, Timer count tăng. **Trong test thật tạo `exp` theo fixed Clock** để không hết hạn.

### Kịch bản B — AS active:false

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

Expected: no authenticated principal, not remote timeout; public invalid-token class; domain handler không chạy.

### Kịch bản C — AS không phản hồi đủ nhanh

AS test server accept TCP/HTTP rồi cố ý delay response lâu hơn read deadline. Expected:

```text
HTTP client read/overall timeout typed error
remote attempt outcome=timeout
logical outcome=unknown_timeout (if no verified cache)
no authenticated principal
business handler count=0
public safe dependency error per app contract
no token or AS credential in logs
```

### Kịch bản D — AS HTTP 401

AS stub trả 401 do test RS secret sai. Expected: **không tăng timeout**, typed `as_client_auth_error`/`remote_error` theo adapter; no principal; không sao chép AS `WWW-Authenticate`/body ra client. Không suy user token đã expired.

### Test exception cause chain

Một HTTP transport có thể throw `ResourceAccessException` với cause `SocketTimeoutException` hoặc `HttpTimeoutException`; cần test đúng underlying request factory trong version thật. Nếu exception không giữ typed cause, `ObservedRemoteIntrospector` ở ví dụ `## 18` ghi `remote_error` — đây là **giới hạn đo lường cần xác minh**, không tự parse message để lấp khoảng trống.

## 33. Load test và chaos: đo graceful degradation thay vì chỉ success

Một production-like load test có AS latency profile giả định:

```text
Normal: p50=20ms, p95=80ms, p99=150ms
Degraded: p50=80ms, p95=350ms, p99=700ms
Outage: connection/read timeouts, varied per region
```

**Không phải số chuẩn chung**. Dựa trên hệ thống thật để chọn budget; mục tiêu là thấy đồ thị khi vượt timeouts và cache/retry behavior.

### Load patterns

- **Steady load**: baseline remote rate, cache hit ratio, p95/p99.
- **Burst**: 10× request concurrency; pool acquire/bulkhead behavior.
- **Cache cold start**: nhiều token lần đầu, AS QPS spikes.
- **Cache stampede**: nhiều requests cùng token lúc TTL expire.
- **High-cardinality token spray**: mỗi request token khác; chống memory/AS overload.
- **AS slow response**: read deadlines và retry amplification.
- **AS down**: circuit opens, logical unknown increases, remote attempts decrease.
- **AS region failover**: chỉ trusted AS topology, không thử random endpoints.
- **Revocation during outage**: stale cache boundaries và deny lag.
- **Rolling deployment**: pod cũ/mới có timeout config/metrics tag khác nhau.

### Kết quả cần kiểm

Không chỉ `p99 < budget` mà còn:

- Protected request failure rate/latency.
- Remote attempt ratio vs logical check ratio.
- AS QPS/connection pool saturation.
- Retry amplification, circuit rejection.
- Cache TTL/revocation freshness.
- Không có fail-open hay token disclosure.
- Alert fires/quiets phù hợp.
- Khi AS phục hồi, breaker closes có kiểm soát và backlog không làm AS overload ngay.

## 34. Logs và privacy: metric timeout không được làm lộ token

Một anti-pattern:

```java
log.warn("Introspection timeout for token={} at uri={}",
    rawToken, introspectionUri, exception);
```

**Sai:** raw token có thể replay, AS private URL lộ, exception cause có thể chứa Basic credential hoặc HTTP request body. Metric label theo `token` cũng khiến Prometheus trở thành secret store.

### Event an toàn

```json
{
  "event": "oauth.introspection.remote_timeout",
  "resource_server": "orders-api",
  "as_profile": "main-as",
  "timeout_stage": "read",
  "attempt_index": 2,
  "duration_ms": 304,
  "request_id": "req-b5f2",
  "token_logged": false
}
```

**Lưu ý:** Event này chỉ hợp lý nếu adapter có evidence stage=read. `request_id` dành cho **restricted logs**, không dùng làm metric label. Không ghi full `sub`, email, tenant, scope, `aud`, fingerprint HMAC hoặc URL có query. Trace/span attributes cũng phải allowlist, và `exception.message` có thể cần loại bỏ trước export.

### Một cơ chế correlation không cần token

Dùng server-generated request ID (random/unique, validated if from client), logical AS profile và trace ID với access control. Nếu thực sự phải liên hệ nhiều request liên quan **cùng token**, dùng HMAC fingerprint **chỉ trong restricted incident channel**, key riêng và retention ngắn, không public response/metric tag, không dùng SHA-256 token trần làm “ẩn danh” nếu policy cấm correlation.

## 35. Case study A — Dashboard không báo timeout vì circuit breaker đã mở

**Bối cảnh giả định:**

```text
12:00 AS starts timing out.
12:01 Remote timeout ratio spikes to 60%.
12:02 Circuit breaker opens; no new remote calls.
12:03 Remote timeout attempts drop almost to 0.
12:03 Logical authn failures rise to 35%.
12:04 On-call sees "0 remote timeouts" and closes incident.
```

### Lỗi đo lường

Chỉ có panel `rate(remote_timeout_total)`, không có `circuit_open`/`logical_unknown`/protected HTTP impact. Circuit breaker đúng về bảo vệ AS nhưng không cung cấp token validation cho cache misses.

### Sửa

- Remote attempts/s và timeouts/s, không chỉ ratio.
- Circuit state + rejected calls.
- Logical verification final outcome unknown.
- Cache hit/miss/expiration rates.
- Protected request dependency failures.
- Alert khi circuit open cùng logical failures dù timeout remote giảm.
- Fail closed cho cache misses không thể verify.
- Không gọi timeout=0 là AS healthy khi no remote attempts.

**Bài học:** Một metric dễ đánh lừa nếu thiếu **state của resilience mechanism**.

## 36. Case study B — Connection pool starvation bị gọi nhầm “AS chậm”

**Bối cảnh giả định:** RS deploy thay đổi concurrency, pool tối đa chỉ 10 connections. AS server vẫn xử lý ~40ms; nhưng 500 incoming requests cùng miss cache làm pool chờ lâu.

```text
AS server processing p95       45 ms
RS HTTP pool wait p95         280 ms
RS total introspection p95    325 ms
RS deadline                   300 ms
```

### Lỗi

Đội chỉ nhìn AS server `p95 45ms` và kết luận “không thể timeout”. Thực tế RS timeout **trước khi lấy được connection** hoặc chạm overall deadline.

### Sửa

1. Instrument pool pending/max/acquire duration, không gán mọi `SocketTimeoutException` là read.
2. Bounded concurrency, fair queue/bulkhead, fit pool với RS traffic/AS capacity.
3. Singleflight/caching hợp lý tránh stampede.
4. Tách AS service latency với RS observed total time.
5. Không tăng mọi timeout vô hạn để che pool starvation.
6. Load test burst và cache cold start.
7. No principal khi không có verified result.

**Bài học:** Một timeout có thể nằm **trước AS xử lý**, nên đo request path theo từng stage khi client hỗ trợ.

## 37. Case study C — AS HTTP 401 bị gán “token timeout” và gây refresh storm

**Bối cảnh giả định:** Secret introspection của Orders RS được rotate ở AS nhưng RS vẫn dùng phiên bản cũ:

```text
Orders RS -> AS POST /introspect with old RS credential
AS -> RS HTTP 401 invalid_client
RS incorrectly classifies: "token expired"
RS -> OAuth client 401 invalid_token
Client SDK refreshes and retries request
AS still rejects RS credential, loop repeats
```

**Có response HTTP 401 từ AS, không có timeout ở network call.** Nếu metric `oauth.introspection.timeout` tăng do mọi non-200 bị gộp thành timeout, dashboard đang báo sai. Nếu RS tạo `active:false` giả để “đơn giản hóa”, user-facing errors khiến client logout/refresh không cần thiết.

### Điều tra bằng metrics

- `as_client_auth_error` tăng, **remote timeout** không nhất thiết tăng.
- AS HTTP client 401 response count tăng.
- `unknown_dependency` logical checks tăng.
- Protected requests có thể thành 401 do default mapping, nhưng **không có bằng chứng user token invalid**.
- AS credential rotation event trùng thời điểm lỗi.
- Retry attempts/client refresh spikes tăng, AS load lại càng cao.

### Cách sửa

1. Phân loại AS 401 ở **introspection client authentication boundary**.
2. Không đẩy AS `WWW-Authenticate`/`invalid_client` body nguyên vào public client.
3. Không để public API login/token refresh loop chỉ vì AS resource credential sai.
4. Rotate/synchronize RS credential an toàn bằng secret manager.
5. Giữ fail closed cho RS khi không verify.
6. Metric phân biệt `as_client_auth_error` với `timeout`/`verified_inactive`.
7. Test AS stub trả 401, assert **timeout count không tăng** và domain handler không chạy.

**Bài học:** Giá trị metric không được “đoán theo HTTP status”. Timeout là **một trạng thái thời gian/transport**, không đồng nghĩa **lỗi xác thực của caller introspection**.

## 38. Case study D — Retry storm làm AS outage nặng hơn

**Bối cảnh giả định:** AS tăng p99 từ 120 ms lên 400 ms. RS đặt read timeout 250 ms, retry 3 lần; gateway request deadline 800 ms.

```text
Original traffic: 400 logical cache misses/s
Per logical check: up to 3 AS attempts
Under outage: 1,200 attempts/s
AS queue increases
Read timeouts increase
Circuit eventually opens
```

Mọi con số là minh họa; chưa tính backoff, cache hits, concurrent arrivals. Nếu remote attempt metric không gồm retries, đội vận hành có thể không thấy **amplification 3×**.

### Những gì cần quan sát

| Metric | Dấu hiệu |
|---|---|
| `logical.checks` | 400 miss checks/s |
| `remote.attempts` | 1.200 attempts/s |
| `retry.amplification` | 3.0 |
| `remote.duration_seconds` | p95/p99 tăng tới deadline |
| `timeout ratio` | Tăng |
| `pool.pending/inflight` | Tăng |
| `logical.unknown_timeout` | Có thể tăng mạnh |
| `breaker.open` | Sau ngưỡng circuit protection |

### Khắc phục

- Đặt **overall deadline** bao cả retries và backoff.
- Không retry `active:false`, wrong audience/scope hoặc AS client credential 401.
- Giới hạn số retry và concurrency; dùng jitter, rate limits/bulkheads khi phù hợp.
- Dùng cache verified còn TTL, không stale-while-error vô hạn.
- AS HA/failover chỉ tới trusted replicas có state/credential contract.
- Đo **remote attempts per logical miss** và user-facing impact.
- Test hệ thống hồi phục không làm backlog stampede.

**Bài học:** Retry có thể cải thiện một số transient failures nhưng **không miễn phí**; observability phải đếm mọi attempt thực tế.

## 39. Case study E — Timeout thấp nhờ cache, nhưng token revoked vẫn sống

**Bối cảnh giả định:** Để giảm AS timeout, nhóm tăng positive cache TTL từ 10 giây lên 15 phút mà không có invalidation.

```text
Before change:
  remote timeout rate = 2%
  AS QPS high
  revoke enforcement lag <= approx 10s under tested conditions

After change:
  remote timeout rate = 0.1%
  AS QPS low
  user-facing authn latency low
  revoked access token may remain accepted up to 15m
```

**Không thể tự coi thay đổi này là thành công** nếu yêu cầu revoke trong 30 giây. RFC 7662 cho phép cache có trade-off, nhưng response có `exp` thì **không được cache vượt `exp`**. TTL dài còn có thể rủi ro ngay cả khi chưa vượt `exp`.

### Điều kiện đánh giá

1. Gắn metric timeout **cùng revoke-to-deny SLO**.
2. Có event invalidation đáng tin kèm revision/ordering/tombstone nếu dùng.
3. Test race: AS response active cũ đến sau revocation event không được reinsert stale cache.
4. Cache phân vùng theo AS/RS/audience/tenant policy.
5. Authorization domain membership có freshness phù hợp.
6. Sender constraint DPoP/mTLS vẫn verify từng request.
7. Không dùng HTTP response cache để thay introspection cache.
8. Đưa security owner vào quyết định TTL, không chỉ SRE latency target.

**Bài học:** Giảm timeout có thể làm giảm độ an toàn nếu “chữa” bằng cách kéo dài quyền đã thu hồi.

## 40. Runbook: khi timeout introspection tăng, kiểm theo thứ tự nào?

### Bước 1 — Xác minh dữ liệu giám sát có thật

- `up`/scrape health của RS và AS có hoạt động?
- Metric counter có **remote attempts >0** trong window không?
- `timeout ratio` tăng hay chỉ numerator tăng do traffic tăng?
- Có rollout Micrometer/Prometheus schema thay labels/series?
- Cửa sổ `rate/increase` có đủ samples/traffic?
- Có circuit open khiến remote attempts giảm đột ngột, gây “timeout=0” giả?
- Có cache hit ratio cao che user impact hoặc cache expiration burst đang tới?

**Không mở incident chỉ dựa một đường zero/blank** mà không biết nó là zero hay no data.

### Bước 2 — Phân loại chính xác lỗi

| Dấu hiệu | Hướng điều tra |
|---|---|
| `timeout_stage=pool`, pending tăng | RS pool max, leak, concurrency, connection reuse |
| `timeout_stage=connect` | Network route, DNS, SYN, firewall, AS endpoint |
| `timeout_stage=tls` | TLS negotiation, truststore, cert rotation |
| `timeout_stage=read` | AS processing, network jitter, upstream load |
| `timeout_stage=overall` | Budget/retry stacking, stalled upstream, executor |
| AS HTTP 401 tăng | RS caller credentials/config, **không phải timeout** |
| AS HTTP 429 tăng | AS throttling, RS retry/traffic profile |
| AS 5xx tăng | AS server outage |
| `circuit_open` tăng, remote attempts giảm | Breaker protection/no AS request |
| Cache misses/expired tăng | TTL/config change, cold start, stampede |
| Logical unknown tăng, remote timeouts không | Circuit/bulkhead/adapter mapping bugs |

Nếu stage `unknown`, giữ unknown: thêm instrument/trace ở đúng transport layer, **không đoán** từ exception text.

### Bước 3 — Xem blast radius

- RS nào? Orders/Billing/Admin?
- AS profile/region nào?
- Có chỉ một RS/pod/deployment bị ảnh hưởng?
- Client credentials rotate hoặc TLS cert thay vào lúc nào?
- Mọi tenants cùng bị ảnh hưởng hay chỉ profile AS riêng?
- Protected HTTP requests sai vì authentication hay vì business logic?
- Circuit/bulkhead pool, AS capacity và cache hit/miss biến động ra sao?

**Không tag raw tenant IDs/emails trong Prometheus** để trả lời các câu hỏi này; dùng bounded class/profile labels và restricted audit nếu cần đào sâu.

### Bước 4 — Giữ fail closed, giảm tải có kiểm soát

1. Nếu cache verified còn trong TTL và policy cho phép, dùng kết quả ấy trong thời hạn **đã phê duyệt**, không kéo dài tùy tiện.
2. Bảo đảm toàn bộ RS **không tạo authenticated principal khi unknown**.
3. Bounded retries + jitter và circuit breaker/bulkhead theo AS dependency.
4. Điều chỉnh pool/timeouts trong authn budget; **không tăng vô hạn**.
5. Chỉ failover tới AS trusted replica với state replication contract.
6. Nếu phải giảm tải, dùng rate limit/admission control có thông báo lỗi an toàn, không `permitAll()`.
7. Không tắt issuer/audience/tenant/scope/sender proof validation.
8. Không log HTTP introspection body/caller Basic secret để “debug nhanh”.
9. Nếu client refresh storm, phối hợp safe HTTP error classification và bounded client retry.
10. Theo dõi revocation freshness khi thay cache/AS routing.

### Bước 5 — Xác minh đã hồi phục

- Remote attempt timeouts và histogram p95/p99 về baseline.
- Logical unknown và HTTP dependency failures trở lại bình thường.
- Circuit breaker đóng theo state machine, bulkhead/pool pending ổn.
- Retry amplification trở về mức dự kiến.
- AS 401/429/5xx không bị che dưới metric timeout.
- Cache TTL/revoke SLO vẫn đúng, không tăng stale accepted tokens.
- Synthetic raw Bearer valid/invalid tests đúng; outage không fail-open.
- Không có trace/log mới chứa token/secret/PII.
- Bản metric schema không làm mất alert vì labels thay đổi.

### Bước 6 — Postmortem có dữ liệu

Ghi timeline của **AS dependency** và **user-facing impact** riêng; nêu counter denominators, retries/circuit/cache behavior, fault stage có evidence, latency budget và security freshness outcomes. Không gắn token/user/tenant identifiers không cần thiết vào report. Xác định regression tests/alerts mới, owner và action items rõ ràng.

## 41. Threat model cho hệ thống Metric timeout

| Mối đe dọa | Kịch bản | Hậu quả | Phòng vệ |
|---|---|---|---|
| Wrong success classification | AS timeout được map thành active:true | Authentication bypass | Typed results, fail closed |
| Conflating `active:false` and timeout | Lỗi user/client bị báo sai | Refresh storm, bad support decisions | Distinct outcomes |
| Missing attempt retries | Retry 3× nhưng metric đếm 1 | Underestimate AS QPS | Measure at HTTP transport |
| Misleading zero | Circuit open, timeout=0 | False “healthy” | Circuit+logical impact dashboards |
| Cache stale masking | Long TTL che timeout và revoke | Unauthorized continued access | Revoke SLO + TTL limits |
| Cross-RS cache reuse | Billing dùng Orders cached introspection | Wrong audience/resource acceptance | Cache partition and validation |
| Token exfiltration via tags | `token` label trong Prometheus | Credential compromise | Label allowlist |
| PII cardinality explosion | `sub/tenant_id` là tag | Resource exhaustion/privacy | Bounded dimensions |
| Exception message export | AS client secret/body vào traces | Credential leak | Sanitize at source |
| Metric sabotage | Client-controlled `as_profile` tag | Metric injection/cardinality abuse | Trusted config IDs |
| AS enumeration | RS thử mọi AS đến khi active | Cross-issuer token leak | Trusted routing |
| Timing oracle | Cache hit vs unknown timing tiết lộ token existence | Token reconnaissance | Rate limits, uniform safe errors |
| Telemetry failure affecting auth | MeterRegistry throws trong `finally` | Incorrect fail/error behavior | Safe instrumentation boundary |
| Unbounded retries | One request fans out many AS calls | AS overload/DoS | Overall deadline, retry budget |
| Misconfigured alert | No traffic interpreted as 0% | Missed outage | Scrape/no-data alerts |
| Pool starvation | Queue wait gọi nhầm AS read timeout | Wrong remediation | Pool metrics, stage tags |
| Multi-tenant blast radius | Một AS region down nhưng all RS affected | SaaS outage | AS/RS/profile partitioned dashboard |
| Sender-proof skipped on cache hit | Bound token replay | Security bypass | Proof each request |
| Revocation event race | Old active response reinsert after invalidate | Stale privilege | Revisions/fencing tests |

**Điểm chính:** Observability pipeline cũng là một trust boundary. Metrics/logs/traces vừa có thể **cảnh báo lỗi bảo mật**, vừa có thể **tạo ra sự cố bảo mật** nếu chứa token hoặc cho phép attacker điều khiển labels/correlation.

## 42. Ma trận 100 test cases cho Metric timeout

Ma trận dưới đây là **kế hoạch kiểm thử cần hiện thực**, không phải khẳng định đã chạy code. Kết hợp unit instrumentation, AS HTTP stub, Micrometer registry, Prometheus exposition, resilience fault injection, security integration và production-like monitoring. Test kết quả đo **đồng thời** với bất biến **không tạo principal từ token unknown**.

| # | Tình huống | Kỳ vọng |
|---:|---|---|
| 1 | AS trả `active:true` đúng hợp đồng | Remote success, **không** timeout |
| 2 | AS trả `active:false` | Verified inactive/rejected, **không** timeout |
| 3 | AS trả `active:"false"` string | Protocol error, **không** timeout |
| 4 | AS trả `active:"true"` string | Protocol error, no principal |
| 5 | AS response thiếu `active` | Protocol reject, no principal |
| 6 | AS response `active:true` nhưng `aud` sai | Policy reject, **không** timeout |
| 7 | AS response wrong issuer/trust | Policy reject, **không** timeout |
| 8 | AS response token expired | Token reject, **không** timeout |
| 9 | AS HTTP 401 do RS credential sai | AS client auth error, **không** timeout |
| 10 | AS HTTP 403 từ introspection caller | AS permission failure, không timeout |
| 11 | AS HTTP 429 | AS rate-limit outcome, không timeout |
| 12 | AS HTTP 500 | AS server error, không timeout |
| 13 | AS HTTP 503 | AS unavailable outcome, không tự gán timeout |
| 14 | AS HTTP 504 do gateway upstream | Gateway/remote failure, không tự coi network timeout |
| 15 | DNS resolver không trả kịp deadline | Typed DNS/overall timeout nếu có evidence |
| 16 | TCP connect không hoàn tất | Timeout stage connect nếu transport chứng minh |
| 17 | TLS handshake stalled | TLS/overall deadline outcome có evidence |
| 18 | HTTP pool acquire quá hạn | Pool timeout, không gán AS read |
| 19 | AS accept TCP nhưng không response | Read/response timeout |
| 20 | AS gửi partial response rồi stall | Read/protocol deadline, no principal |
| 21 | AS HTTP client ném SocketTimeoutException | Outcome timeout, cause chain preserved |
| 22 | HTTP client wrap timeout trong ResourceAccessException | Cause traversal phát hiện timeout |
| 23 | Exception không typed, message chứa “timeout” | **Không** classify bằng substring |
| 24 | Wrapped exception cause cycle/long chain | Traversal bounded, không loop vô hạn |
| 25 | Overall logical deadline hết trước AS send | Logical deadline, **không** remote attempt |
| 26 | Logical deadline hết sau AS attempt | Correct final outcome, no fake response |
| 27 | One remote attempt success | Counter attempts=1, Timer count=1 |
| 28 | One remote attempt timeout | Attempts timeout=1, Timer count=1 |
| 29 | One remote rejection `BadOpaqueTokenException` | Rejected count=1, timeout=0 |
| 30 | One remote error without timeout cause | remote_error=1, timeout=0 |
| 31 | One logical check cache miss success | Logical checks=1, remote attempt=1 |
| 32 | One logical check verified cache hit | Logical checks=1, remote attempt=0 |
| 33 | Cache expired then remote call | Cache expired/miss metric, remote attempt=1 |
| 34 | 3 retries timeout then success (4 attempts) | Attempts=4, final logical success=1 |
| 35 | Retry scheduled but deadline before send | Không đếm planned retry như attempt |
| 36 | Retry exhaustion timeout | One final logical unknown, nhiều attempts đúng |
| 37 | Retry AS `active:false` | Không retry vô nghĩa |
| 38 | Retry AS HTTP 401 caller auth | Không retry storm |
| 39 | Nested HTTP and outer retry cùng bật | Test phát hiện amplification quá ngân sách |
| 40 | Circuit breaker open before AS call | Circuit reject=1, remote attempts=0 |
| 41 | Bulkhead denies request | Bulkhead reject=1, remote attempts=0 |
| 42 | Pool pending spike nhưng AS p95 thấp | Stage/pool metric thể hiện bottleneck |
| 43 | Cache hit ratio cao, AS remote timeout tăng | Dashboard vẫn hiển thị AS timeout |
| 44 | Cache expires during AS outage | Logical unknown tăng, fail closed |
| 45 | Circuit opens làm remote timeout count giảm | Dashboard không báo healthy sai |
| 46 | Cache entry sống quá `exp` | Security test fail, deny |
| 47 | Cache entry sống quá TTL | Reject/revalidate, không stale allow |
| 48 | Cache key chỉ raw token giữa hai RS | Security test cross-RS cache fail |
| 49 | Cached Orders result dùng Billing | Audience validation deny |
| 50 | Cached tenant A result dùng tenant B | Tenant isolation deny |
| 51 | AS revoke, cache còn TTL | Đo lag theo security SLO |
| 52 | AS revoke, cache expired | AS active:false, method not reached |
| 53 | Revocation invalidation đến trước delayed active response | Không reinsert stale entry |
| 54 | Cache event lost/multi-region lag | Freshness alert hoặc fallback policy rõ |
| 55 | Cache stampede 100 same-token requests | Bounded AS calls/singleflight nếu dùng |
| 56 | Cold cache after rollout | AS QPS/pool spikes được đo |
| 57 | Credential rotation lỗi chỉ ở Billing | AS HTTP 401 metric riêng Billing |
| 58 | DNS issue tại một pod | Region/pod-level telemetry có evidence |
| 59 | AS region outage | RS+AS profile aggregation phát hiện blast radius |
| 60 | RS HTTP error do business DB timeout | Không tính nhầm AS introspection timeout |
| 61 | N_R=0 trong window | Ratio undefined/no traffic, không healthy=0 |
| 62 | Exporter/scrape down | No-data/up alert |
| 63 | No timeout series created | Zero handling đúng theo label context |
| 64 | Một timeout/3 attempts | Low-volume gating, tránh noisy percent alert |
| 65 | 100 timeouts/1000 attempts | Ratio 10% đúng denominator |
| 66 | 3 timeouts per one logical check | Remote numerator 3, logical numerator 1 |
| 67 | AS retries tạo 9 attempts từ một request | Amplification metric bắt lỗi |
| 68 | Prometheus Counter exported | `_total` theo naming setup |
| 69 | Timer export có `_sum/_count` | Units seconds, count đúng |
| 70 | Timer histogram không bật buckets | Không chạy fake `histogram_quantile` |
| 71 | Histogram enabled, buckets có `le` | PromQL quantile valid |
| 72 | p95 aggregated nhiều pods | Dùng `sum by(le, ... )` trước quantile |
| 73 | Average latency uses `_sum/_count` | Không dùng sum of p95 |
| 74 | Duration timer chỉ ghi successes | Test phát hiện missing failed durations |
| 75 | Label `rs` bounded config | Registry nhận only approved values |
| 76 | Label `as_profile` lấy từ client input | Test chặn untrusted dynamic label |
| 77 | Raw Bearer được đặt metric tag | Canary scan fail |
| 78 | Raw token HMAC/fingerprint được đặt tag | Security/cardinality test fail |
| 79 | Email/subject ID metric label | Privacy test fail |
| 80 | Unlimited tenant_id label | Cardinality test fail |
| 81 | Full introspection URL label | Privacy/cardinality test fail |
| 82 | request_id/trace_id metric labels | Cardinality test fail |
| 83 | AS client Basic secret xuất hiện trong trace | Redaction test fail |
| 84 | APM capture introspection POST form | Redaction test fail |
| 85 | Exception message chứa `token=...` | Không export message |
| 86 | Safe trace ID exemplar | Restricted trace access, no token |
| 87 | `Server-Timing` leak AS private host | Public response security test fail |
| 88 | AS timeout public response echo token | Security test fail |
| 89 | AS timeout, no cache | No authenticated principal |
| 90 | AS timeout và valid cache per policy | Scope/audience/expiry vẫn enforce |
| 91 | DPoP token cache hit nhưng proof wrong | Deny current request |
| 92 | mTLS-bound token wrong certificate | Deny |
| 93 | MeterRegistry recording throws | Authn result/exception không bị biến thành allow |
| 94 | Histogram with 1,000 unbounded tags | Cardinality budget/security test fail |
| 95 | Configured readTimeout > HTTP deadline | Budget contract test fail |
| 96 | Retry+backoff vượt overall deadline | Budget test fail |
| 97 | Alert timeout ratio high nhưng no traffic | Alert gating/no-data behavior đúng |
| 98 | Circuit open, logical unknown high | Alert fires dù remote timeouts=0 |
| 99 | Revocation lag vượt SLO dù AS timeout thấp | Security freshness alert |
| 100 | Full raw Bearer + AS fault + method test | No principal, no side effect, safe error |

### Các tầng test nên có

**A — Unit instrumentation:** Mockito `OpaqueTokenIntrospector` + `SimpleMeterRegistry` kiểm counter/timer/outcome/throwable preservation.

**B — HTTP transport contract:** Test AS endpoint thật ở môi trường synthetic, fault injection read/connect/pool/deadline, validate `active`/status; không mock luôn HTTP client.

**C — Spring Security full chain:** Raw Bearer từ client → filter → validated introspector → permission check; timeout không tới controller/domain handler.

**D — Resilience:** Retry/circuit/bulkhead/cache singleflight, fake Clock/Ticker, TTL/revocation policy và no stale allow.

**E — Metrics exporter:** Prometheus exposition, histogram buckets, PromQL recording/alert rules; không suy tất cả counters là built-in.

**F — Security/privacy:** Synthetic canaries qua proxy/log/APM, cardinality control và không có credential hay PII ở series labels.

### Acceptance criteria cho endpoint Orders

```text
Given raw Bearer token T and protected GET /api/orders/42:

If AS returns verified active and resource checks pass:
  -> SCOPE_orders:read plus domain ACL decide access

If AS returns verified inactive:
  -> no authenticated principal, invalid token response
  -> timeout counter does NOT increase

If AS times out and cache miss/expired:
  -> no authenticated principal
  -> remote timeout counter increases by true attempt count
  -> logical unknown timeout count increases once
  -> HTTP result follows safe dependency contract
  -> Orders handler/repository calls = 0
  -> logs/labels/traces contain NO raw token or RS secret

If circuit opens before outbound call:
  -> no remote attempt, no remote timeout increment
  -> circuit/unknown counters explain user impact
```

**Không chỉ assert HTTP status**: trạng thái bên trong (attempt, retry, cache, circuit, logical decision) và quyền thực tế phải phù hợp.

## 43. Checklist production cho Metric timeout

### Định nghĩa và triển khai metrics

- [ ] Metric ownership xác định rõ **remote attempt**, **logical verification** và **protected HTTP request**.
- [ ] Remote attempts đếm **mọi outbound call thực**, bao gồm retries.
- [ ] Logical check chỉ có **một final outcome**, không đếm retry nhiều lần.
- [ ] Counter `outcome` phân biệt success, rejected, timeout và remote error.
- [ ] AS HTTP 401/429/5xx được phân loại riêng, không tự gọi timeout.
- [ ] `active:false` verified được coi là valid AS protocol result, không timeout.
- [ ] Timer ghi latency cả successes/failures/timeouts theo boundary đã định nghĩa.
- [ ] Histogram bucket units seconds và phù hợp authn deadline/SLO.
- [ ] Prometheus `_count/_sum/_bucket`/`_total` được kiểm qua exporter thật.
- [ ] Token, subject, email, client secret, tenant ID tự do **không là metric label**.
- [ ] `as_profile`/`rs`/`region`/`outcome` dùng allowlisted bounded values.
- [ ] HTTP client transport stage chỉ gắn nhãn khi có typed evidence.
- [ ] Exception messages không bị parse để phân loại timeout hoặc làm metric label.
- [ ] MeterRegistry failure không được làm đổi quyết định authn/ủy quyền.
- [ ] No-data/scrape health và low-traffic behavior được định nghĩa.
- [ ] Có ví dụ PromQL, recording rules và test sau upgrade Micrometer.

### Timeouts và resilience

- [ ] Connect/read/pool/overall timeout **đã cấu hình thật** cho HTTP client.
- [ ] Deadline được tính ở end-to-end authn operation, bao cả retries/backoff.
- [ ] Retry chỉ cho transient network/server outcomes được policy cho phép.
- [ ] AS `active:false`, wrong audience, AS caller credential 401 không retry mù.
- [ ] Không có nested retries tạo amplification ngoài budget.
- [ ] Circuit breaker/bulkhead/pool metrics có riêng, không gộp timeout.
- [ ] Khi circuit open, remote attempt metrics giảm nhưng logical unknown được đo.
- [ ] Cache verified hit/miss/expired được đo riêng.
- [ ] AS outage/cache miss không fail-open.
- [ ] Retry/circuit được test dưới AS slow/overload và rolling deployments.
- [ ] Dependency AS failover chỉ tới trust domain đã allowlist, không introspect token ở tùy ý AS.

### Security freshness và privacy

- [ ] Resource Server kiểm issuer/audience/scope/expiry/tenant theo AS–RS contract.
- [ ] Cache TTL không vượt `exp` khi present và không vượt revoke freshness SLO theo policy.
- [ ] Invalidation event/revocation race có test.
- [ ] Multi-RS/tenant cache key phân vùng theo AS/resource/policy.
- [ ] Sender proof mTLS/DPoP verify request hiện tại kể cả cache hit.
- [ ] User/object-level ACL vẫn chạy khi remote introspection cached.
- [ ] Raw Bearer, AS Basic secrets, refresh tokens không có trong logs/traces/metrics.
- [ ] HTTP errors không leak AS endpoints, internal caller credentials, full introspection response.
- [ ] `request_id` dùng để correlation restricted logs, không metric label.
- [ ] Trace sampling và exporter không thay redaction.
- [ ] Synthetic credential canary scan có trong CI/staging/monitoring test.
- [ ] Prometheus/trace access controls và retention được review theo data classification.

### Dashboard, cảnh báo và vận hành

- [ ] Dashboard AS remote timeout rate có **attempt denominator** đúng.
- [ ] Dashboard logical unknown rate có **logical-check denominator** đúng.
- [ ] User-facing HTTP impact không suy từ 401 count.
- [ ] Có remote attempts/s, cache hit %, retry amplification, pool pending và breaker state.
- [ ] Có p95/p99 latency ở cả remote và logical authn.
- [ ] Alert kết hợp tỷ lệ, absolute count và traffic volume.
- [ ] No-data/scrape failure được theo dõi riêng.
- [ ] Có synthetic AS probe không dùng production tokens nếu cần.
- [ ] Alert rollout/AS credential rotation events có annotations.
- [ ] Security revocation-to-deny SLO được review cùng availability SLO.
- [ ] Runbook chỉ rõ pool/connect/TLS/read/overall error triage.
- [ ] Runbook cấm fail-open, stale-while-error vô hạn và bật raw body logging.
- [ ] Có test cảnh báo khi circuit breaker open nhưng remote timeout=0.
- [ ] Có postmortem template nêu AS vs RS vs user impact và security freshness.
- [ ] Không báo thành công chỉ vì timeout counter giảm sau tăng TTL/cache.

## 44. 28 câu hỏi tự kiểm tra Metric timeout

**1. Vì sao opaque access token cần metric timeout introspection?**

Vì RS thường phải gọi AS qua RFC 7662 để lấy trạng thái/metadata tin cậy khi cache miss; mạng, pool, AS overload và deadline ảnh hưởng trực tiếp việc RS có thể xác minh token trong thời gian cho phép.

**2. AS timeout có nghĩa token hết hạn hoặc bị revoke không?**

Không. **Timeout là unknown**, không có bằng chứng token inactive hay active. Nếu không có verified cache còn hạn theo policy, RS phải fail closed.

**3. AS `HTTP 200 {"active":false}` có nên tăng timeout counter không?**

Không. Đây là response protocol hợp lệ kết luận token không active/không available trong AS caller context, không phải network timeout.

**4. AS trả HTTP 401 cho RS introspection client có nghĩa user access token expired không?**

Không. Đó thường là lỗi credential/permission của **RS caller**. Cần metric `as_client_auth_error`, không tự coi timeout hoặc expired token.

**5. `read_timeout` và `connect_timeout` khác nhau thế nào?**

Connect timeout xảy ra khi chưa thiết lập được kết nối trong hạn; read timeout xảy ra khi chờ bytes/response từ kết nối/HTTP exchange quá hạn. Stage chính xác phụ thuộc transport instrumentation.

**6. `pool_acquire_timeout` nói gì?**

HTTP client không lấy được connection từ pool trong thời gian cho phép. Nguyên nhân có thể là saturation hoặc connection leak phía RS, không nhất thiết AS xử lý chậm.

**7. Vì sao cần `overall_deadline` ngoài `readTimeout`?**

Vì request có thể tốn thời gian ở pool, DNS, TLS, connect, parse và retry; chỉ giới hạn từng read không ngăn tổng thời gian vượt user-facing SLA.

**8. Remote-attempt timeout ratio có mẫu số nào?**

Số **outbound introspection attempts đã khởi chạy** trong cùng cửa sổ, **bao gồm retries**. Không chia số attempts timeout cho toàn bộ HTTP requests.

**9. Logical-check timeout impact ratio có mẫu số nào?**

Số logical token verifications RS thực hiện, gồm cache hits và cache misses theo định nghĩa của metric. Mỗi check có một **final outcome**, dù có nhiều remote attempts.

**10. Một logical call retry 3 lần đều timeout, nên tăng bao nhiêu?**

**Ba** remote-attempt timeout events, nhưng **một** final logical unknown-timeout event nếu đây là một logical check duy nhất.

**11. Vì sao không dùng tỷ lệ HTTP 401 làm tỷ lệ AS timeout?**

401 có thể là credential invalid/wrong audience/expired; AS timeout có thể bị map 401 hoặc 503 theo framework/custom handler. Cần typed cause ở authn adapter.

**12. Một cache hit có được tính là remote introspection attempt không?**

Không. Cache hit là logical verification dùng metadata đã xác minh trước đó; không có outbound AS call mới.

**13. Vì sao timeout ratio có thể giảm khi hệ thống xấu đi?**

Circuit breaker mở và ngăn outbound attempts, khiến remote timeout count giảm, nhưng số logical verifications không có verified state có thể tăng.

**14. Circuit breaker open và AS read timeout có cùng metric không?**

Không. Circuit open là từ chối **trước outbound call**; read timeout là một remote attempt không nhận response kịp deadline.

**15. Vì sao `Counter` khác `Timer`?**

Counter đếm events tích lũy; Timer ghi số lượng và thời lượng (và có thể histogram). Muốn p95/p99 phải có duration histogram/cấu hình phù hợp, không chỉ Counter.

**16. Prometheus `histogram_quantile` cần dữ liệu gì?**

Bucket time series `_bucket` có label `le`, được aggregate đúng (ví dụ `sum by(le, rs, as_profile)`). Một Timer không publish buckets sẽ không đáp ứng query.

**17. Có thể lấy trung bình p95 của nhiều pods để ra p95 toàn cụm không?**

Không đáng tin. Phải aggregate histogram buckets trước khi tính quantile; trung bình pod-level percentiles không là global percentile đúng.

**18. Vì sao metric label không nên chứa raw token hoặc `sub`?**

Bearer token là credential có thể replay; subject là dữ liệu nhận dạng/PII, và cả hai gây high-cardinality. Metrics backend không phải token vault.

**19. Có nên đặt request ID/trace ID làm metric label không?**

Không. Chúng thường unique trên từng request và tạo cardinality explosion; dùng ở restricted traces/logs hoặc exemplars theo chính sách.

**20. Có thể parse exception message để biết timeout stage không?**

Không đáng tin. Message thay đổi theo thư viện/ngôn ngữ và có thể chứa secrets; dùng typed exceptions/HTTP transport hooks, không biết thì gắn `unknown`.

**21. Vì sao đo duration bằng `System.nanoTime()` thay `Instant.now()`?**

Vì `nanoTime()` phù hợp đo elapsed time monotonic trong cùng JVM, không bị wall-clock adjust như đồng hồ thực.

**22. Nếu rate không có time series vì no traffic, phải hiển thị 0% không?**

Không tự động. Denominator 0 làm tỷ lệ không xác định; cần phân biệt no traffic, no scrape và zero observed failures.

**23. Tại sao alert cần cả tỷ lệ và số lượng?**

Một timeout trên ba attempts tạo 33%, có thể gây cảnh báo ồn ở low traffic. Volume gating và cửa sổ dài giúp biết tác động thực.

**24. Làm sao phân biệt AS thật chậm với pool RS nghẽn?**

So sánh AS server processing latency với RS-observed remote duration, pool pending/acquire time, concurrency và transport stage typed metrics.

**25. Tăng cache TTL từ 10 giây lên 15 phút có thể “sửa” timeout không?**

Nó giảm remote AS calls nhưng có thể kéo dài revocation lag, khiến token bị revoke vẫn được chấp nhận. Phải đánh giá `exp`, invalidation và revoke SLO trước.

**26. DPoP/mTLS sender-bound token có cần proof khi introspection cache hit không?**

Có. Cache hit không xác minh sender proof của HTTP request hiện tại. Kiểm proof/binding theo RFC/profile ở request boundary.

**27. Kiểm thử metric timeout đầy đủ có thể chỉ mock `OpaqueTokenIntrospector` không?**

Không. Unit mock kiểm Counter/Timer/cause classification; cần AS HTTP stub/transport fault injection để chứng minh timeout thực, exporter/PromQL tests và raw Bearer security integration.

**28. Khi AS outage, hệ thống cần bảo đảm ba điều gì?**

**Không authenticate token unknown**, **quan sát được dependency failure đúng phân loại**, và **không lộ token/RS credential/PII qua labels, logs hoặc HTTP errors**; đồng thời retries/circuit/cache phải giới hạn và tuân security freshness.

## Ghi nhớ

**Metric timeout là một hệ thống đo lường nhiều cấp**, không chỉ một counter. Trong OAuth 2.0 opaque token, remote AS introspection attempts, logical token verifications và protected HTTP requests có các **mẫu số khác nhau**. Một logical check có thể cache hit, retry nhiều remote attempts hoặc bị circuit breaker từ chối trước khi gọi AS. Vì vậy hãy đo **remote timeout ratio, logical unknown impact, user-facing HTTP impact, latency histograms, cache/retry/circuit/pool metrics** cùng nhau.

**Giữ phân biệt đúng protocol:** `active:false` từ RFC 7662 là verified inactive; AS client credential 401, 429/5xx, TLS/DNS/read/connect timeout và response schema lỗi là các nguyên nhân khác nhau. Timeout là **unknown**, không được tự biến thành `active:true` hoặc `active:false`. Khi không có verified cache còn hạn và đúng AS/RS/audience/policy, Resource Server phải **fail closed**, không tạo principal. Một cache TTL dài có thể giúp p95 đẹp hơn nhưng **không được phá revocation freshness và sender binding**.

**Một dashboard an toàn có cả reliability và security signals.** Dùng bounded, low-cardinality labels; không ghi raw Bearer, client secret, `sub`, email hoặc unbounded tenant identifiers vào metrics/logs/traces. Alert phải xem **cả volume, ratio, no-data, circuit state và security SLO**. Kiểm thử bằng `SimpleMeterRegistry`, AS HTTP stub, fault injection, raw Bearer integration, synthetic canaries, và postmortem theo từng failure stage. Chỉ khi vừa **đo đúng** vừa **không cấp quyền sai** mới là observability có ích.

### Tài liệu tham khảo

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`/`scope`/`aud`/`exp`, Resource Server caller authorization và caching.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer authentication, `WWW-Authenticate`, `invalid_token` và `insufficient_scope`.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700): audience restriction và bảo vệ access tokens.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation và propagation trade-offs.
- [RFC 8705 — OAuth 2.0 mTLS Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): sender-constrained token checks.
- [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449): request-specific possession proof, replay restrictions.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): `OpaqueTokenIntrospector`, scope mapping và trusted AS metadata.
- [Spring Boot — Production-ready Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer/Actuator integration, meters và exporters.
- [Micrometer — Counters](https://docs.micrometer.io/micrometer/reference/concepts/counters.html): Counter semantics.
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): `Timer`, `record`, time units và histogram publishing.
- [Micrometer — Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html): percentile histogram trade-offs và distribution.
- [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/): histogram aggregation và quantiles.
- [Prometheus — Querying Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `histogram_quantile`.
- [Prometheus — Alerting Rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): alert expressions và rule evaluation.
- [OpenTelemetry — Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/): safe trace/metric attributes, semantic convention versioning.
- [OpenTelemetry — Collector](https://opentelemetry.io/docs/collector/): processing/export boundaries; không thay redaction tại nguồn.

**Ghi chú kỹ thuật:** Metric names, PromQL expressions, numeric SLO/timeout examples và Java snippets trong bài là **illustrative design**. Spring Boot, Spring Security, Micrometer, Prometheus exporter, HTTP client transports và OpenTelemetry semantic conventions khác nhau theo versions. Khi áp dụng phải thống nhất AS profile, schema/timeout exceptions, actual retry layers, Prometheus histogram buckets, cache ownership và test end-to-end. Bài này **hoàn thành bước soạn nội dung STEP 4**; chưa chạy Gradle, không truy cập codebase ngoài các tệp được giao và chưa thay thế **Content QA chuyên môn STEP 6**.











