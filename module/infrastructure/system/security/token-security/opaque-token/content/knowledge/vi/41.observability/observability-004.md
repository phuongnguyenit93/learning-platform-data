# Metric latency cho OAuth 2.0 opaque access token: đo, phân tích và bảo vệ độ trễ xác thực

## 1. Tại sao phải đo latency của opaque token?

Một API quản lý thanh toán sử dụng **OAuth 2.0 opaque access token**. Resource Server (RS) không tự đọc và kiểm claims bằng chữ ký như với một JWT access token phù hợp; thay vào đó RS thường gọi **Authorization Server (AS)** qua **token introspection** theo RFC 7662 để nhận trạng thái `active` cùng metadata dùng cho kiểm tra audience, scope, thời hạn và policy. Vì vậy **network latency**, queue, pool, timeout, retry và cache của luồng introspection có thể trực tiếp nằm trên đường đáp ứng HTTP.

```http
GET /api/payments/42 HTTP/1.1
Host: payments.example.com
Authorization: Bearer opq_SYNTHETIC_TOKEN
```

Giả sử RS xử lý một request như sau:

| Thành phần trên đường request | Thời gian minh họa |
|---|---:|
| Trích xuất/kiểm tra Bearer header | 0,3 ms |
| L1 cache lookup, miss | 0,2 ms |
| L2 Redis lookup, miss | 1,5 ms |
| HTTP pool wait | 8 ms |
| Introspection HTTP đến AS (wire + processing) | 35 ms |
| Parse/validate AS metadata | 0,7 ms |
| Tenant/scope/object authorization | 2 ms |
| Business handler + DB | 21 ms |
| Serialization/gửi response | 3 ms |
| **Tổng theo các phần đã tính** | **71,7 ms** |

Nếu hệ thống chỉ ghi `http.server.requests` tổng latency, ta thấy request mất khoảng 72 ms nhưng chưa biết chi phí xác thực nằm ở đâu. Nếu chỉ ghi AS HTTP client latency 35 ms, ta bỏ qua 8 ms chờ pool và những phần authn khác. Nếu chỉ quan sát các request **cache hit**, dashboard có thể cho cảm giác hệ thống rất nhanh dù **cache miss** đang vượt deadline hàng loạt.

**Mục tiêu:** Định nghĩa những **metric latency** có mẫu số, mốc thời gian và ranh giới rõ ràng; diễn giải p50/p95/p99 đúng; liên hệ với timeout, retries, cache, revocation và business SLO; tránh lộ token, user/tenant metadata khi đo.

Bài này thuộc chương **Observability**, đề mục **Metric latency**, module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. Phạm vi module là opaque access token trong OAuth 2.0, khác biệt với JWT, RS introspection, quản lý scope, audience, expiration, revocation, caching và fail-closed resilience.

> **Bất biến:** Metric latency là công cụ quan sát, **không phải chứng cứ một token có quyền**. AS timeout không cho phép tự trả `active=true`; cache nhanh không được vượt `exp` hay revocation SLO; và p99 đẹp không được đánh đổi bằng cách bỏ những request lỗi khỏi phép đo.

## 2. Mục tiêu học tập

Sau bài học, người đọc có thể:

1. Xác định mốc bắt đầu/kết thúc của authentication, introspection và end-to-end API latency.
2. Phân biệt **logical verification operation**, **individual HTTP attempts** và **protected API requests**.
3. Định nghĩa timers, histograms, counters và gauges nhất quán về đơn vị và cardinality.
4. Tách độ trễ L1 hit, L2 hit, miss, negative hit, coalesced waiter, bypass và AS outage.
5. Giải thích p50, p95, p99, tail latency, long tail và tại sao không cộng các p99 để ra p99 tổng.
6. Dùng Prometheus histogram và `histogram_quantile` đúng, biết giới hạn và độ bất định của bucket.
7. Tính average, rate, error ratio và slow-request budget bằng counters/sums phù hợp.
8. Định nghĩa SLI/SLO đo đúng cả **failed/time-out requests**, không chỉ successful AS calls.
9. Tạo Spring Boot 3.x Micrometer instrumentation cho cache, introspection và authorization.
10. Dùng trace spans để tìm queue time, TLS, DNS, retries và remote AS processing.
11. Thiết kế bảo vệ dữ liệu: không ghi raw token, subject, tenant ID, query hoặc credential vào tags.
12. Giải thích sự đánh đổi latency–freshness–revocation của positive introspection cache.
13. Kiểm thử metrics bằng fake Clock/test registry/fake AS, cùng concurrency và chaos tests.
14. Thiết kế dashboard, alerts, runbook khi authentication p99 tăng.
15. Phân biệt HTTP 401 invalid token, HTTP 403 insufficient scope và AS network unavailable khi phân tích độ trễ.

**Phạm vi kỹ thuật:** Java 17+, Spring Boot 3.x, Spring Security 6.x, Micrometer, Prometheus và OpenTelemetry theo triển khai. Metric names/tags và cấu hình trong bài là **đề xuất ứng dụng**, không phải bảo đảm có sẵn ở mọi bản Spring Boot. Công thức sử dụng đơn vị **giây** cho Prometheus và **mili-giây** cho ví dụ minh họa nếu ghi rõ.

## 3. Ba con đường xử lý làm thay đổi latency

```mermaid
flowchart TD
    A[HTTP request arrives at RS] --> B[BearerTokenAuthenticationFilter]
    B --> C{Verified L1 snapshot eligible?}
    C -->|Yes| L1[Use L1 snapshot, validate context/expiry/revoke]
    C -->|No| D{Verified L2 snapshot eligible?}
    D -->|Yes| L2[Use L2 snapshot, validate fixed deadline]
    D -->|No| E{Same token verification in-flight?}
    E -->|Yes| W[Wait for coalesced verification]
    E -->|No| Q[Queue/pool + AS introspection]
    Q --> R{AS result}
    R -->|active true| V[Validate metadata, maybe cache]
    R -->|active false| N[Reject token / bounded negative cache]
    R -->|timeout or failure| F[Fail closed or policy eligible cached snapshot]
    W --> V
    W --> N
    L1 --> P[Scope, audience, tenant and object authorization]
    L2 --> P
    V --> P
    P --> S[Business handler and response]
```

Các nhánh có **latency distribution khác nhau**. Một `p99` gộp mọi request có thể che tình trạng xấu của cache miss nếu miss chỉ chiếm 0,5% tải. Ngược lại, khi cache cold start, latency gộp tăng dù AS xử lý bình thường.

### 3.1. Cache hit không phải bỏ validation

Đọc được verified snapshot không có nghĩa được dùng ngay: phải kiểm issuer/audience, token kind, `exp`, absolute cache deadline, known revocation/tombstone, sender proof từng request nếu cần, scope và downstream tenant/object policy.

### 3.2. Cache miss không có nghĩa luôn một AS HTTP call

Một miss có thể được **single-flight coalescing** (chờ call của request khác), gặp retry sau timeout, hoặc bị circuit breaker chặn; vì vậy `cache_miss` khác `AS_attempt`.

### 3.3. AS trả 200 nhưng token inactive

Theo RFC 7662, `HTTP 200 {"active":false}` là introspection response thành công ở tầng HTTP nhưng **negative token-state result**. Đừng gom vào metric `as_http_5xx`; cũng không coi AS HTTP 401 caller auth là token inactive.

## 4. Phân lớp thời gian: request, authn, verification, HTTP attempt

| Lớp đo | Bắt đầu | Kết thúc | Bao gồm |
|---|---|---|---|
| **Protected request E2E** | RS nhận request (mốc server filter/instrumentation) | RS hoàn tất response theo boundary đã định nghĩa | Authentication + authorization + business + serialization; không nhất thiết bao gồm thời gian client-network bên ngoài. |
| **Authentication latency** | Bắt đầu trích/verify bearer token | Token được chấp nhận hoặc kết luận không thể chấp nhận | Resolver, cache, coalescing, introspection, claim/context validation. |
| **Logical token verification latency** | Bắt đầu một lần RS cần xác minh token | Có verified active/inactive hoặc fail-closed outcome | Cache/miss path, queue, tất cả retries/attempts của operation. |
| **Single AS HTTP attempt latency** | Trước một lần gọi HTTP client | Nhận response hoặc lỗi/timeout của attempt | Tùy measurement boundary có/không pool acquisition và body parse. |
| **HTTP pool acquire latency** | Chờ connection slot | Connection được cấp hoặc timeout | Client-side queue/connection pressure. |
| **AS wire/remote latency** | Bắt đầu network request | Nhận full HTTP response | DNS/connect/TLS và AS processing tùy connection reuse/instrumentation. |
| **Authorization policy latency** | Có authenticated principal | Kết thúc scope/tenant/object policy | IAM/database/ACL queries (nếu có). |
| **Cache lookup latency** | Trước cache `get` | Cache `get` success/miss/error | L1 local hoặc L2 network Redis. |
| **Coalesced wait latency** | Request bắt đầu chờ shared future | Shared verification resolved/timeout | Waiter không tự tạo HTTP attempt mới. |

**Định nghĩa chính xác measurement boundary trong tài liệu vận hành.** Nếu HTTP instrumentation chỉ đo `execute` sau khi pool đã cấp connection, nó sẽ không bao gồm 8 ms chờ pool. Không gắn nhãn `end_to_end` cho metric chỉ đo AS network.

## 5. Một request được tính bao nhiêu lần?

Ví dụ 1.000 protected requests:

```text
700  L1 positive hits
100  L2 positive hits
 50  negative hits (already known inactive)
100  miss leaders (start new remote verification)
 40  coalesced waiters (join leaders)
 10  fail-closed bypass / unavailable outcomes
----
1000 API requests
```

Giả sử 100 remote verification leaders thực hiện 120 HTTP attempts do retries. Khi đó:

| Counter | Giá trị | Ý nghĩa |
|---|---:|---|
| `protected_requests_total` | 1.000 | Tổng incoming API requests. |
| `authn_verifications_total` | 1.000 | Một outcome cho mỗi request nếu instrumentation đặt theo request. |
| `remote_logical_verifications_total` | 100 | Remote logical leaders. |
| `remote_http_attempts_total` | 120 | Outbound attempts, gồm 20 retries. |
| `coalesced_waiters_total` | 40 | Request chờ leader, không tự gọi AS. |
| `cache_l1_hit_total` | 700 | Các request dùng L1 snapshot. |
| `cache_l2_hit_total` | 100 | Các request dùng L2 snapshot. |

**Không cộng `120 attempts` vào số `1.000 requests`.** Chúng thuộc những tổng thể khác nhau. Mọi histogram và denominator trong SLI/SLO phải ghi rõ tầng đo.

### 5.1. Ranh giới outcome

Một `authn_verification` có thể kết thúc `active`, `inactive`, `resource_rejected`, `unavailable`, `protocol_error`. Đừng gộp `401 invalid_token` với `AS timeout` nếu đang muốn biết latency của người dùng thực sự bị xác minh không active.

### 5.2. Một Client retry có thể tạo nhiều protected requests

Nếu Client nhận 503 và retry hai lần, server thấy ba requests. Một *user action* có thể kéo dài hơn 3×; muốn đo user-action latency cần Client/distributed tracing metric riêng, không suy từ per-request p99.

## 6. Metric latency không đồng nhất với throughput

- **Latency:** thời gian thực hiện một operation/request, ví dụ p99 authentication = 120 ms.
- **Throughput:** số requests/operations mỗi giây, ví dụ 4.000 RPS.
- **Concurrency:** số operations đang thực thi/chờ, ví dụ 600 in-flight.
- **Error rate:** tỷ lệ timeout/unavailable/denied theo các nhóm nguyên nhân.
- **Saturation:** connection pool used/waiters, AS request queue, executor exhaustion.

Một hệ thống có average 15 ms lúc 100 RPS nhưng p99 800 ms lúc 5.000 RPS có thể gặp saturation; chỉ theo dõi latency mà không xem queue/concurrency sẽ khó tìm nguyên nhân.

### 6.1. Little's Law như một công cụ ước lượng

Trong trạng thái ổn định và khi các giả định áp dụng:

\[
L = \lambda W
\]

`L` là số operations trung bình đang trong hệ thống, `λ` là throughput trung bình, `W` là latency trung bình. Nếu 200 logical AS verifications/s và latency trung bình 0,1 s, có khoảng 20 logical operations concurrent. **Đây là quan hệ giá trị trung bình, không dùng trực tiếp p99 để thay `W`.**

## 7. Đo p50, p95, p99 và long tail

Với N quan sát latency của một population cụ thể trong một cửa sổ:

- **p50:** khoảng 50% mẫu không vượt giá trị phân vị này.
- **p95:** khoảng 95% mẫu không vượt; 5% có thể chậm hơn.
- **p99:** khoảng 99% mẫu không vượt; 1% chậm hơn.
- **Max:** giá trị lớn nhất quan sát, thường nhiễu và ít ổn định.
- **Mean:** tổng latency / số events, hữu ích cho capacity nhưng có thể che tail.

Ví dụ 10.000 authentication attempts, p99 = 180 ms có nghĩa khoảng 100 quan sát chậm hơn mức này theo định nghĩa/ước lượng percentile, **không phải 99% mọi người đều có SLA dưới 180 ms trên toàn thời gian**.

### 7.1. Tại sao p99 quan trọng cho opaque introspection?

AS network, connection pool, retry và cache miss thường tạo long tail. Những request hiếm chậm 1–2 giây có thể chi phối trải nghiệm người dùng, queue pressure và Client timeout.

### 7.2. Không cộng các p99 thành p99 E2E

`p99(authn) + p99(business)` **không bằng** `p99(total request)`. Percentiles không cộng tuyến tính vì hai biến có tương quan và thứ hạng samples khác nhau. Đo total trực tiếp tại boundary phù hợp.

### 7.3. Không lấy trung bình p99 của pods

`average(p99_podA, p99_podB)` không phải global p99, nhất là pods có request volume khác nhau. Cần **merge histogram buckets** hoặc raw observations theo aggregation semantics phù hợp.

### 7.4. p99 của samples ít có thể nhiễu mạnh

Nếu trong 5 phút chỉ có 40 cache misses, p99 không đáng tin để diễn giải tail. Luôn kèm `count` và cửa sổ; với số mẫu ít, dùng longer window, threshold counts hoặc phân tích traces.

## 8. Tracing và metrics là hai mặt bổ sung

Metrics trả lời: “p99 authn đã tăng bao nhiêu? Tỷ lệ timeout/remote attempts là gì?” Traces trả lời: “Request 73 chậm do queue, DNS, AS, Redis hay DB?”

```mermaid
sequenceDiagram
    autonumber
    participant RS as Resource Server
    participant L1 as L1 Cache
    participant L2 as Redis L2
    participant Pool as HTTP Pool
    participant AS as Authorization Server
    participant Policy as Tenant/Scope Policy

    Note over RS: Start authn span and timer
    RS->>L1: cache.get(HMAC(token))
    L1-->>RS: miss
    RS->>L2: lookup verified snapshot
    L2-->>RS: miss
    RS->>Pool: acquire connection
    Note over Pool: 8 ms queue
    Pool->>AS: POST /introspect over HTTPS
    Note over AS: 35 ms remote attempt
    AS-->>RS: active=true + trusted metadata
    RS->>Policy: validate exp/aud/scope/tenant
    Policy-->>RS: allow
    Note over RS: Stop authn timer after validation
```

### 8.1. Đừng đưa raw token vào spans

`Authorization: Bearer T`, AS form `token=T`, raw token hash, `sub`, email, tenant ID tùy ý và Client secret có thể là dữ liệu nhạy cảm. Không đưa chúng vào span attributes/URL query/trace baggage.

### 8.2. Trace sampling có thể bỏ rơi slow outliers

Head-based sampling 1% có thể không thu đúng request p99. Cân nhắc tail-based sampling theo latency/error **có bảo vệ dữ liệu và overhead budget**, nhưng metrics histogram đầy đủ vẫn là nguồn SLI chính.

### 8.3. Correlation an toàn

Dùng request/trace ID ngẫu nhiên với retention/access controls. Nếu cần liên kết token trong restricted forensic, keyed HMAC fingerprint chỉ trong hệ thống audit được phê duyệt, không metric labels và không public errors.

## 9. Phân biệt opaque và JWT khi đo latency

| Đặc điểm | Opaque access token, RS introspects | Signed JWT access token, RS locally validates |
|---|---|---|
| Token validation path | Có thể cần AS HTTP/introspection cache. | Crypto signature/key/claims validation local (có thể fetch/cache JWK). |
| Network dependency trên mỗi miss | Thường có. | Thường không cần trên mỗi request nếu keys sẵn. |
| Revocation freshness | Có thể online nhanh nếu policy và AS availability phù hợp; cache gây staleness. | Offline validation thường phụ thuộc expiry hoặc supplemental revoke check. |
| Latency components | L1/L2, queue, AS HTTP, JSON metadata, authz. | Parsing, crypto, key lookup, claims and authz. |
| DoS bottleneck | AS capacity và pool/connection concurrency. | CPU/key lookup, crypto/claims path. |

**Không so “JWT p99 = 1 ms” với “Opaque p99 = 40 ms” nếu đo khác boundary hoặc chỉ chọn successful fast paths.** Cùng route/action/load/issuer/audience/policy và cùng request population mới có so sánh có ý nghĩa.

## 10. Đơn vị, tên và nguyên tắc đo đáng tin

Prometheus histograms cho duration thường dùng **seconds**; application logs có thể dùng **milliseconds**. Tránh viết nhãn `latency_ms` nhưng ghi seconds hoặc ngược lại.

Quy ước metric đề xuất:

```text
oauth_opaque_authn_duration_seconds
oauth_opaque_verification_duration_seconds
oauth_opaque_as_http_attempt_duration_seconds
oauth_opaque_cache_lookup_duration_seconds
oauth_opaque_coalesced_wait_duration_seconds
oauth_opaque_authorization_duration_seconds
oauth_opaque_as_pool_wait_duration_seconds
```

Đây là tên Prometheus sau khi export; **Micrometer meter names có thể dùng dot notation** như `oauth.opaque.authn.duration`, và Prometheus registry đổi dấu chấm thành underscore, có thể thêm hậu tố `_seconds` theo meter type/version. **Kiểm tên thực bằng `/actuator/prometheus` trên version triển khai**.

### 10.1. Đặt tên theo measured boundary

`oauth_opaque_as_http_attempt_duration_seconds` đo từng HTTP attempt; không gán nó là end-to-end authentication. `oauth_opaque_authn_duration_seconds` bắt đầu từ Bearer processing và kết thúc sau verified principal/denial theo contract.

### 10.2. Timestamps monotonic

Elapsed duration cần monotonic timer (Micrometer `Timer` dùng clock registry phù hợp). Wall-clock timestamps dùng cho epoch `exp`/audit; không trừ `System.currentTimeMillis()` qua thay đổi NTP/clock jump để tính latency nếu có lựa chọn monotonic.

## 11. Xây taxonomy metric latency theo operation, không theo token string

Một bộ schema nền tảng:

| Meter gợi ý (Micrometer) | Type | Sample population | Low-cardinality labels |
|---|---|---|---|
| `oauth.opaque.authn.duration` | Timer/histogram | Mọi protected requests đi vào authn boundary | `result`, `route_tier`, `issuer_alias` (trusted). |
| `oauth.opaque.verify.duration` | Timer/histogram | Logical verification per request | `path`=l1/l2/remote/coalesced/bypass, `result`. |
| `oauth.opaque.as.attempt.duration` | Timer/histogram | Mỗi HTTP introspection attempt | `as_alias`, `outcome`=http2xx/http4xx/http5xx/timeout/tls. |
| `oauth.opaque.as.pool.wait.duration` | Timer | Mỗi lần acquire connection | `as_alias`, `result`. |
| `oauth.opaque.cache.lookup.duration` | Timer | L1/L2 lookup từng lần | `layer`=l1/l2, `result`=hit/miss/error. |
| `oauth.opaque.singleflight.wait.duration` | Timer | Các coalesced waiters | `result`=resolved/timeout/cancelled. |
| `oauth.opaque.authz.duration` | Timer | Post-authn policy evaluations | `policy_class`, `result`. |
| `oauth.opaque.as.http.attempts` | Counter | Một outbound HTTP attempt | `as_alias`, `status_class`/`failure_class`. |
| `oauth.opaque.authn.results` | Counter | Một authn outcome trên protected request | `result`. |
| `oauth.opaque.inflight` | LongTaskTimer hoặc gauge | Đang xác minh/chờ | `stage`, `as_alias`. |

Các tên/tags là **ví dụ hợp đồng instrumentation**, không phải metrics mặc định của Spring Security.

### 11.1. Không gắn “tenant_id” làm label bừa bãi

Nếu có 100.000 tenants và 50 scopes, `tenant_id × scope × route × pod` tạo hàng triệu series. Dùng `route_tier`, allowlisted `as_alias`, bounded `policy_class` và `result`; khi thật cần điều tra tenant cụ thể, dùng restricted audit/traces được kiểm soát.

### 11.2. Không gắn error message hoặc URI nguyên gốc

`error=IOException: Connect timed out to 10.1.2.3` có cardinality cao và lộ topology. `uri=/api/documents/9f...` làm lộ resource ID. Dùng cố định `failure_class=timeout|tls|connection|protocol|caller_auth|none` và templated route.

### 11.3. Metric schema phải ổn định

Đừng đổi `result=error` từ “AS timeout” sang “token inactive” qua deploy mà giữ tên metric; SLO sẽ không còn ý nghĩa. Version/contract review các thay đổi semantic.

## 12. Kết quả token và kết quả AS HTTP phải được phân loại riêng

| Sự kiện | AS HTTP | Token outcome | SLI availability/authn interpretation |
|---|---|---|---|
| Token active | 200 | `active` | Authn có thể thành công sau context checks. |
| Token inactive | 200 | `inactive` | AS token verification thành công, credential bị reject. |
| RS introspection Client secret lỗi | 401 | `unavailable/caller_auth_error` | Dependency/config failure, không coi token revoked. |
| AS rate-limited | 429 | `unavailable/rate_limited` | Dependency availability failure. |
| AS lỗi nội bộ | 5xx | `unavailable/server_error` | Dependency availability failure. |
| TCP/TLS/timeout | Không có HTTP response | `unavailable/transport_error` | Dependency/trust failure. |
| AS trả `"active":"true"` | 200 | `protocol_error` | Không tạo principal, fail closed. |
| Active nhưng audience sai | 200 | `resource_rejected` | Security validation reject, không đo như AS outage. |
| Active nhưng scope thiếu | 200 | `active`, sau đó `authz_denied` | Token state valid, authorization result deny. |

### 12.1. Invalid token có thể rất nhanh

AS có thể trả `active=false` nhanh hơn valid token, nên nếu chỉ đo successful tokens, mean/p99 sẽ thiên lệch. Với API SLI, theo dõi **cả request outcome và latency**, nhưng có thể tách SLO cho authenticated valid traffic vs abuse token spray.

### 12.2. Timeout không tự sinh ra một observation “3 ms”

Nếu AS call timeout sau 500 ms, Timer phải ghi ~500 ms đến timeout point ở attempt metric (nếu boundary phù hợp), và logical verification phải ghi cả thời gian queue/retry. Nếu instrumentation chỉ record trong `onSuccess`, dashboard p99 sẽ **giảm giả tạo** khi hệ thống đang lỗi nặng.

### 12.3. Không gọi HTTP 200 là validation successful

AS HTTP status 200 với `active=false` là request transport success nhưng invalid bearer result. Hai chiều này cần metrics riêng.

## 13. Histograms vs summaries vs percentiles

Micrometer/Prometheus có nhiều cách đo distribution:

| Cách | Ưu điểm | Hạn chế |
|---|---|---|
| **Timer count + totalTime** | Tính mean/throughput, ít series hơn histograms. | Không suy p95/p99 chỉ từ count+sum. |
| **Classic histogram buckets** | Aggregate across pods/regions bằng bucket counts rồi `histogram_quantile`. | Kết quả percentile xấp xỉ theo bucket, tăng cardinality. |
| **Client-side percentile summary** | Hiển thị local quantile theo instance. | Không thể aggregate percentiles giữa pods đúng cách. |
| **Native histogram** (nếu stack hỗ trợ) | Buckets động, có thể hiệu quả hơn cho distribution. | Prometheus/remote write/query/migration compatibility cần xác minh. |
| **Trace samples** | Giải thích request tail cụ thể. | Sampling không thay SLI population đầy đủ. |

### 13.1. Vì sao histograms thường thích hợp cho SLO nhiều pods?

Classic Prometheus `_bucket` counters theo `le` cho phép cộng buckets giữa instances **trước khi** tính quantile. Các quantiles tạo riêng trong Java rồi lấy `avg()` là sai.

### 13.2. Percentile estimation phụ thuộc bucket width

Nếu p99 nằm trong bucket 100–250 ms, `histogram_quantile` nội suy trong khoảng đó. Không diễn giải “p99 chính xác tới 1 ms” chỉ từ một bucket rộng 150 ms.

### 13.3. Publish histograms có overhead

Mỗi dimension combination tạo nhiều bucket series, cộng `_sum` và `_count`. Chọn buckets theo latency range/SLO, hạn chế tag cardinality, đo memory/scrape size/remote write volume.

### 13.4. Đổi histogram config phá so sánh?

Nếu buckets khác nhau giữa instances, cộng classic buckets có thể tạo kết quả khó diễn giải/missing buckets. Rollout có version compatibility và chuyển SLO queries cẩn trọng.

## 14. Prometheus classic histogram semantics

Giả sử meter `oauth_opaque_authn_duration_seconds` được expose thành:

```text
oauth_opaque_authn_duration_seconds_bucket{le="0.005",result="active"} 12000
oauth_opaque_authn_duration_seconds_bucket{le="0.01",result="active"} 22000
oauth_opaque_authn_duration_seconds_bucket{le="0.025",result="active"} 28000
oauth_opaque_authn_duration_seconds_bucket{le="0.05",result="active"} 29500
oauth_opaque_authn_duration_seconds_bucket{le="+Inf",result="active"} 30000
oauth_opaque_authn_duration_seconds_count{result="active"} 30000
oauth_opaque_authn_duration_seconds_sum{result="active"} 480.0
```

Các `_bucket` counters là **cumulative**: bucket `le="0.05"` gồm mọi quan sát latency ≤ 0,05 s, không phải chỉ range 0,025–0,05 s. `+Inf` bucket bằng count.

### 14.1. Mean từ `_sum` và `_count`

Tổng duration 480 seconds / 30.000 operations = 0,016 s = **16 ms**. Mean không nói được tail; hai hệ thống mean 16 ms có thể có p99 rất khác.

### 14.2. Đọc bucket coverage

`29.500/30.000 = 98,33%` các observations ≤50 ms. **Đây là tỷ lệ threshold chính xác theo buckets đã đo**, khác p99 nội suy. Nếu SLO là 99% ≤50 ms, ví dụ này chưa đạt.

### 14.3. Buckets cho negative result

Không gộp `result=inactive` với `result=active` nếu cần biết normal user path; nhưng dashboard tổng vẫn nên báo **all outcomes** để phát hiện timeout/circuit breaker. Phân lớp chứ không xóa mẫu khó khỏi metric.

## 15. PromQL: p50, p95, p99 đúng cho nhiều instances

Giả sử classic histogram `oauth_opaque_authn_duration_seconds_bucket` và `route_tier` được gắn bounded:

```promql
histogram_quantile(
  0.95,
  sum by (le, route_tier) (
    rate(oauth_opaque_authn_duration_seconds_bucket[5m])
  )
)
```

p99:

```promql
histogram_quantile(
  0.99,
  sum by (le, route_tier) (
    rate(oauth_opaque_authn_duration_seconds_bucket[5m])
  )
)
```

p50:

```promql
histogram_quantile(
  0.50,
  sum by (le, route_tier) (
    rate(oauth_opaque_authn_duration_seconds_bucket[5m])
  )
)
```

### 15.1. `le` là bắt buộc khi aggregate classic histograms

`sum by (le, route_tier)` giữ upper bucket bound; bỏ `le` khiến mất bucket distribution và `histogram_quantile` không có dữ liệu hợp lệ.

### 15.2. Dùng `rate` cho counters

`_bucket` là monotonically increasing counter theo process, cần `rate(...[5m])` hoặc `increase(...[window])` cho windowed distributions. Đừng tính quantile trực tiếp trên cumulative counters kể từ lúc pod khởi động nếu muốn p99 5 phút gần nhất.

### 15.3. `rate` trước rồi `sum`

Prometheus counter reset được xử lý chính xác hơn khi `rate` từng series trước khi aggregate, thay vì `rate(sum(...))` làm mất thông tin reset của từng pod.

### 15.4. Bản native histogram khác cú pháp

Nếu đã xác minh toàn stack hỗ trợ native histograms, cú pháp có thể là `histogram_quantile(0.99, sum by (route_tier) (rate(metric[5m])))` **không có `le`**. Không trộn query classic và native khi chưa kiểm types/backends.

## 16. PromQL: traffic, mean, timeout và remote attempt amplification

Số logical authn operations/s:

```promql
sum(rate(oauth_opaque_authn_duration_seconds_count[5m]))
```

Mean authentication latency (seconds):

```promql
sum(rate(oauth_opaque_authn_duration_seconds_sum[5m]))
/
clamp_min(
  sum(rate(oauth_opaque_authn_duration_seconds_count[5m])),
  1e-9
)
```

AS HTTP attempt rate:

```promql
sum(rate(oauth_opaque_as_http_attempts_total[5m]))
```

Attempts per protected authentication operation:

```promql
sum(rate(oauth_opaque_as_http_attempts_total[5m]))
/
clamp_min(
  sum(rate(oauth_opaque_authn_duration_seconds_count[5m])),
  1e-9
)
```

Lưu ý attempts/request bao gồm **cache hit** và có thể thấp hơn 1; attempts per **remote leader** nên chia cho `remote_leaders_total` nếu bạn muốn biết retry amplification trên remote work.

### 16.1. `clamp_min` không thay “no data” thành “healthy”

Khi denominator thực sự không có traffic, biểu thức dùng `clamp_min` có thể tạo zero/NaN-like signal khó hiểu; thêm traffic gate cho alerts. Không kết luận p99 đạt SLO khi không có samples.

### 16.2. Success-only metric cần counter timeout riêng

Nếu một AS client Timer chỉ record successful calls, `_count` không bằng attempts_total. Thiết kế Timer trong `finally`/completion handler để record timeout elapsed time và tag safe outcome; kiểm bằng fault-injection tests.

### 16.3. Không cộng sum duration với queue nếu overlap

AS HTTP Timer có thể bao gồm pool waiting, tùy client instrumentation. Khi phân rã latency, kiểm boundary để tránh double-count `HTTP duration + pool wait` nếu HTTP Timer đã bao gồm wait.

## 17. PromQL: tỷ lệ dưới threshold thay vì chỉ percentile

Một SLO: **99% protected authn operations hoàn tất trong 50 ms** (giả định nội bộ). Với bucket `le="0.05"`:

```promql
sum(rate(
  oauth_opaque_authn_duration_seconds_bucket{le="0.05"}[5m]
))
/
clamp_min(
  sum(rate(oauth_opaque_authn_duration_seconds_count[5m])),
  1e-9
)
```

### 17.1. Threshold phải khớp bucket thực

Nếu không có `le="0.05"`, query không xuất dữ liệu; đừng tùy ý chọn bucket `le="0.1"` rồi gọi đó là 50 ms. Cấu hình histograms service-level objectives hoặc buckets phù hợp từ đầu.

### 17.2. Result segmentation

Một `result=inactive` có thể nhanh hơn `active`; SLO authenticated application workload có thể tính chỉ `result="active"` (với phụ lục availability/error SLIs), nhưng đồng thời phải theo dõi **all requests** để tránh che lỗi.

### 17.3. Nếu SLO đo completed under 50 ms, timeout là “bad”

Nếu operation timeout sau 500 ms và Timer vẫn record 0,5 s, threshold SLI sẽ tính nó ở denominator mà không ở bucket 50 ms. Nếu không record timeout, SLI bị tô hồng. Dùng counter success/fail và independent availability SLI để ngăn missing timeout samples.

## 18. Latency SLO và availability SLO phải cùng tồn tại

Ví dụ các mục tiêu **do doanh nghiệp tự chọn**, không phải OAuth RFC mandate:

| SLI | Định nghĩa | Mục tiêu minh họa |
|---|---|---|
| Authn p95 | p95 của logical authn duration trên protected requests | ≤30 ms trong 30 ngày. |
| Authn p99 | p99 trên cùng population | ≤100 ms. |
| Fast-authn ratio | Phần authn ≤50 ms, gồm những timeout recorded | ≥99%. |
| AS success transport | AS HTTP attempts có response hợp lệ/trustworthy (không đồng nhất `active=true`) | ≥99,95%. |
| Dependency-unavailable rate | Protected authn outcomes unavailable / authn outcomes | ≤0,1%. |
| Revocation effective delay | AS authoritative revoke commit → last RS deny | ≤5 s ở risk tier nhất định. |
| Critical fresh path | High-risk route luôn fresh introspect theo policy | 100% không dùng stale fallback. |

### 18.1. p99 đẹp chưa đảm bảo đúng revocation

Tăng cache TTL có thể giảm p99 nhưng kéo dài thời gian token revoked vẫn được chấp nhận. **Đánh giá latency cùng revocation SLO và unauthorized acceptance probes.**

### 18.2. Fail-open làm metric đẹp giả

Nếu AS outage và RS “cho phép mọi Bearer request” trong 1 ms, p99 có thể cải thiện nhưng hệ thống mất bảo mật. Security correctness là invariant, không đưa vào trade-off tùy tiện.

### 18.3. SLO đặt theo operation tier

`read_public_summary` có thể chấp nhận verified cache 5 s; `admin_change_roles` yêu cầu fresh evidence. Không ép một target/strategy cho mọi route nếu risk khác nhau, nhưng labels `route_tier` phải bounded và được quản trị.

## 19. Chọn bucket boundaries theo latency budget và thực tế workload

Một cấu hình cho authn có latency khoảng 1–500 ms:

```text
1ms, 2ms, 5ms, 10ms, 20ms, 30ms, 50ms,
75ms, 100ms, 150ms, 250ms, 500ms, 1s, +Inf
```

Bucket `50ms` là điểm gốc nếu SLO là 99% dưới 50 ms. Thêm buckets quanh p95/p99 mong đợi để `histogram_quantile` ước lượng tốt hơn. Không nhất thiết dùng dày đặc mọi millisecond.

### 19.1. Theo stage sẽ khác bucket

- L1 lookup: 10–500 microseconds có thể phù hợp.
- L2 lookup: 0,2–20 ms.
- Remote AS HTTP: 5–2.000 ms.
- Total authn: 1–3.000 ms.

Không bắt một bộ buckets siêu rộng cho tất cả metrics nếu tốn series và giảm resolution vùng quan trọng.

### 19.2. Multi-tenancy và histogram cardinality

100 buckets × 20 routes × 15 regions × 6 outcomes × 100 tenants = **180 triệu** potential bucket series, chưa gồm `_count/_sum`. Không gắn tenant IDs raw; nhóm theo risk tier/region, số labels bounded.

### 19.3. Histogram enablement phải kiểm thực tế

Có `Timer` trong Micrometer không tự đồng nghĩa Prometheus exporter đã có các bucket đúng `le`; cấu hình histogram/`serviceLevelObjectives`, metrics export và verify scrape.

## 20. Đo thời gian cẩn trọng với async/thread pools

Với Servlet `MockMvc`/Spring Security, introspection có thể blocking; nhưng một số AS clients/caches là async hoặc dùng `CompletableFuture`.

### 20.1. Timer scope qua async không được dừng quá sớm

Nếu đo từ trước `future = introspectAsync()` tới ngay lúc future được trả về, metric chỉ đo scheduling latency, **không** đo completion. Dừng Timer trong `whenComplete` hoặc lifecycle callback tại completion/failure.

### 20.2. Đừng dừng Timer hai lần

Một `Timer.Sample` dừng khi cả response success và finally gây count double nếu code thiếu guard. Chỉ record **một outcome** trên mỗi logical operation; tests nên assert `count==1`.

### 20.3. HTTP cancellation và client disconnect

Client ngắt kết nối không có nghĩa AS attempt biến mất. Định nghĩa cancellation outcome và đo đến cancellation deadline/cleanup theo boundary; tránh leak in-flight gauge nếu callback không chạy.

### 20.4. Queue wait cần riêng

Queue trước HTTP pool hoặc thread semaphore có thể chiếm 90% p99 khi AS saturated. Nếu metric chỉ đo sau khi đã có connection, AS latency trông bình thường nhưng authn E2E chậm.

## 21. Micrometer trong Spring Boot 3: các dependency cần thiết

Một ví dụ `build.gradle.kts` (Spring Boot quản lý versions theo BOM):

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
```

`Actuator` giúp expose registry nếu được cấu hình. Không dùng Prometheus scrape endpoint như public diagnostics không có access control.

### 21.1. Ví dụ application YAML cho metrics và introspection

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: ${OAUTH2_INTROSPECTION_URI}
          client-id: ${OAUTH2_INTROSPECTION_CLIENT_ID}
          client-secret: ${OAUTH2_INTROSPECTION_CLIENT_SECRET}

management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  metrics:
    distribution:
      percentiles-histogram:
        "oauth.opaque.authn.duration": true
        "oauth.opaque.as.attempt.duration": true
      slo:
        "oauth.opaque.authn.duration": 5ms,10ms,20ms,30ms,50ms,100ms,250ms,500ms,1s
        "oauth.opaque.as.attempt.duration": 10ms,25ms,50ms,100ms,250ms,500ms,1s,2s
```

Đây là **cấu hình minh họa**: key naming/properties phù hợp với Spring Boot/Micrometer version cần được xác nhận trên ứng dụng đang dùng. Việc cấu hình `slo` hoặc `percentiles-histogram` có thể tạo thêm buckets/series và chi phí. Export/prometheus access phải giới hạn qua network/authenticated monitoring role; không lộ Client secrets qua `/actuator/env`.

### 21.2. Không giả định metric tự được sinh

`http.server.requests` hoặc một số HTTP client meters có thể được Spring Boot/Micrometer instrument theo version, nhưng **custom `oauth.opaque.authn.duration` không tự xuất hiện** nếu app không đặt Timer. Cần đúng implementation và test scrape.

### 21.3. Đơn vị ở Prometheus

Micrometer `Timer` nhận Duration bằng `TimeUnit` tại API, nhưng Prometheus duration meter thường export seconds. Test `/actuator/prometheus` để xác nhận tên `_seconds`, `_bucket`, `_sum` và `_count` thực tế.

### 21.4. Prometheus endpoint là hạ tầng nhạy cảm

Dashboard có thể tiết lộ cấu trúc route/service. Dùng monitoring ingress đã xác thực và allowlist, TLS, scrape permissions, retention. Không công khai endpoint rồi tin metric labels hoàn toàn vô hại.

## 22. Java: timer có low-cardinality outcomes cho logical verification

Một helper Spring bean đơn giản:

```java
package example.security.metrics;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;

@Component
public final class OpaqueLatencyMetrics {

    private final MeterRegistry registry;

    public OpaqueLatencyMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public Timer.Sample start() {
        return Timer.start(registry);
    }

    public void stop(
        Timer.Sample sample,
        String path,
        String result
    ) {
        // Chỉ nhận values đã chuẩn hóa từ enum/allowlist.
        Timer timer = Timer.builder(
                "oauth.opaque.authn.duration"
            )
            .description(
                "Elapsed bearer authentication duration"
            )
            .tag("path", path)
            .tag("result", result)
            .register(registry);

        sample.stop(timer);
    }

    public void recordAttempt(
        java.time.Duration elapsed,
        String asAlias,
        String outcome
    ) {
        Timer.builder("oauth.opaque.as.attempt.duration")
            .description(
                "Single introspection HTTP attempt duration"
            )
            .tag("as_alias", asAlias)
            .tag("outcome", outcome)
            .register(registry)
            .record(elapsed);
    }
}
```

**Đây là helper minh họa.** Nó chỉ đo đúng khi caller bắt đầu/dừng ở boundary đã định nghĩa và **không gọi `stop` hai lần**. Histogram buckets phải được cấu hình qua registry settings hoặc builder phù hợp; `Timer.builder(...).register(...)` tự nó **không bảo đảm** Prometheus classic histograms xuất đủ buckets theo SLO.

### 22.1. Chặn tag cardinality trong code thật

`path` và `result` phải lấy từ enum:

```java
enum AuthPath {
    L1, L2, REMOTE, COALESCED, BYPASS
}

enum AuthResult {
    ACTIVE, INACTIVE, RESOURCE_REJECTED,
    UNAVAILABLE, PROTOCOL_ERROR
}
```

Không truyền `path=tokenValue`, `result=e.getMessage()`, raw tenant ID hoặc URL path có resource ID.

### 22.2. Outcome khi exception

Trong caller phải ghi timer với `result=UNAVAILABLE` hoặc `PROTOCOL_ERROR` khi remote AS fail. Một `finally` có thể bảo đảm record một lần, nhưng phải giữ đúng outcome ở catch và không rò raw exception:

```java
Timer.Sample sample = metrics.start();
String result = "unavailable";
String path = "remote";

try {
    VerifiedPrincipal principal = verifyOpaqueToken(token);
    result = "active";
    return principal;
} catch (KnownInactiveToken ex) {
    result = "inactive";
    throw ex;
} catch (ResourceContextMismatch ex) {
    result = "resource_rejected";
    throw ex;
} finally {
    metrics.stop(sample, path, result);
}
```

`VerifiedPrincipal`, `verifyOpaqueToken`, `KnownInactiveToken`, `ResourceContextMismatch` là **các types minh họa do ứng dụng định nghĩa**. Quan trọng là `finally` dừng Timer khi success **và** failure; code production cần type-safe outcomes và correlation, không catch rồi cho phép.

### 22.3. Timer.Sample đo cả đoạn gì?

Nếu `verifyOpaqueToken` gọi cache, HTTP AS, parse và policy, timer tổng sẽ gồm các bước đó. Nếu caller start sau cache lookup, metric **không** đo cache latency; đặt boundary từ đầu request theo contract.

### 22.4. Giữ metric registry overhead thấp

`register(registry)` theo mỗi request với cùng meter ID thường reuse meter đã tồn tại, nhưng vẫn có overhead lookup. Với hot paths có thể cache timers theo enums/tags bằng bounded map hoặc pre-register hợp lý; không cache theo raw token.

## 23. Đo AS HTTP attempt, pool wait và retry như thế nào?

Một logical introspection leader có thể thực hiện:

```text
Logical verification v1:
  wait for HTTP pool: 10 ms
  HTTP attempt #1:   100 ms (read timeout)
  backoff:           20 ms
  wait pool again:    5 ms
  HTTP attempt #2:    30 ms (HTTP 200 active=true)
  parse/validate:     1 ms
  total:             166 ms
```

**Metric breakdown đúng:**

- `remote_logical_verify_duration` ~166 ms (bao gồm cả attempts + backoff).
- `as_http_attempt_duration`: 100 ms và 30 ms nếu đo attempt **không** gồm pool wait.
- `as_pool_wait_duration`: 10 ms và 5 ms.
- `retry_backoff_duration`: 20 ms nếu có.
- `as_attempts_total` tăng **2**, `remote_leaders_total` tăng **1**.
- `authn_result=active` chỉ được xác định sau attempt 2 và metadata validation.

### 23.1. Không ghi metric “AS 200 latency = 30ms” như total

Request vừa phải chờ 166 ms để được xác thực, không thể báo p99 authn 30 ms chỉ vì attempt cuối nhanh. Logical Timer phải bao toàn bộ retry chain.

### 23.2. Connection pool queue là latency của Client

AS team có thể thấy handler p95 20 ms, RS đo p95 400 ms. Chênh lệch có thể do RS-side pool starvation, TLS handshake, networking hoặc proxy, không nhất thiết AS business logic chậm.

### 23.3. Retry không được thêm quyền

Retry after timeout vẫn phải fail closed nếu không có active verified result; một attempt AS 5xx không tự chuyển thành token active. Các retry metrics phải phân biệt transport failures và known `active=false`, không retry confirmed inactive tùy tiện.

### 23.4. Deadline phải bao cả retries

Nếu authn deadline 200 ms, không thể chạy 3 attempts mỗi cái timeout 200 ms rồi còn backoff 500 ms. Đo latency đến overall deadline và số attempts; nếu bị vượt, operation phải kết thúc đúng policy.

## 24. Đo cache lookup latency riêng L1, L2 và single-flight

Một wrapper cache có thể instrument:

```java
Timer.Sample l1Sample = Timer.start(registry);
CacheLookupResult l1Result = null;
String l1Outcome = "error";

try {
    l1Result = l1.lookup(protectedTokenKey);
    l1Outcome = l1Result.hit() ? "hit" : "miss";
} finally {
    l1Sample.stop(registry.timer(
        "oauth.opaque.cache.lookup.duration",
        "layer", "l1",
        "result", l1Outcome
    ));
}
```

`CacheLookupResult` và `l1.lookup` là application-specific; `protectedTokenKey` nên là server-keyed HMAC digest không chứa raw access token. Đo L2 bằng `layer="l2"` và loại outcomes bounded.

### 24.1. Cache hit ratio và latency là hai chỉ số khác nhau

Một cache có 99% hits nhưng `p99 L1 lookup` 50 ms vì lock contention; ngược lại hit ratio 50% nhưng AS cực nhanh vẫn có p99 tốt. Đo cả hit/eligible rate và latency.

### 24.2. Negative cache hit

`active=false` đã được AS xác nhận có thể cached bounded ngắn hạn để giảm token spray. Nhưng một `negative hit` không phải authenticated success; request trả 401 nhanh vẫn nên nằm trong all-outcomes authn distribution.

### 24.3. Single-flight waiter

Waiter latency là thời gian chờ shared leader; không tính nó là L1/L2 hit hoặc một HTTP attempt. Số waiter và waiter p99 giúp phát hiện hot token contention/cancellation.

### 24.4. Bypass/fresh-only

Admin actions có thể yêu cầu fresh AS validation và cố tình bỏ positive cache. `path="bypass"` hoặc `route_tier="critical"` giúp tách performance; không giảm thời gian đo bằng việc tắt fresh-only khi dashboard đỏ.

## 25. Tracing: span boundaries và controlled attributes

Một trace schema tham khảo:

```text
HTTP SERVER /api/documents/{id}
  security.bearer.resolve
  security.opaque.authn
    cache.l1.lookup
    cache.l2.lookup
    as.pool.acquire
    as.introspection.http
      HTTP CLIENT POST /oauth2/introspect
    security.opaque.metadata.validate
  security.authorization
    tenant.policy.check
    object.acl.check
  business.document.read
```

Không nhất thiết phải tạo mọi span cho mọi request (instrument overhead); với một số high-QPS caches có thể chỉ đo Timer và dùng sampled traces.

### 25.1. Nhãn span được phép

- `as_alias="primary"` (trusted alias), `auth_path="remote"`, `outcome="timeout"`.
- `http.route="/api/documents/{id}"`, không dùng raw URI path.
- `retry_attempt_index` là số nhỏ và **không** làm Prometheus label arbitrary.

### 25.2. Nhãn cấm/nhạy cảm

- Raw `Authorization` header hoặc `token=...` introspection form.
- Client secret, TLS private key, DPoP private key.
- `sub`/email/usernames nếu không có privacy controls.
- Raw tenant/customer IDs, resource IDs, session IDs trong public telemetry.
- Raw cache key/digest như trace link across users.

### 25.3. AS và RS trace linking có thể khác trust domain

Không phải AS nào cũng chấp nhận/inherit trace context từ RS; nếu gửi distributed headers vào AS, kiểm policy có cho phép correlation metadata không. Không đẩy token fingerprint vào baggage để “ghép trace”.

## 26. Một dashboard latency hữu ích nên có gì?

**Tầng 1: toàn cảnh** — E2E p50/p95/p99 cho protected APIs, authn p95/p99, RPS, 401/403 vs 5xx/unavailable, AS HTTP attempts/s, circuit breaker state và AS error ratio.

**Tầng 2: phân rã** — distributions theo `route_tier`, `auth_path`=l1/l2/remote/coalesced/bypass; AS HTTP attempt latency & HTTP status; pool wait p95/p99; L2 Redis lookup p95/p99; retry count/operation.

**Tầng 3: correctness guardrails** — known revoked token acceptance alarms, `exp` boundary probes, invalid audience/issuer acceptance, membership-removal SLO, no raw-token leakage, fresh-only route compliance.

### 26.1. Không dùng một biểu đồ p99 gộp làm tất cả

Nếu cache hit chiếm 99,9% và remote misses 0,1%, p99 tổng có thể toàn cache hit, trong khi remote p99 = 2s. Hiển thị **remote path** riêng và % traffic của mỗi path.

### 26.2. Hiển thị sample counts cạnh p99

Trong dashboard, p99 của 30 samples không nên trông có ý nghĩa ngang p99 của 3 triệu samples. Dùng `count/rate`, alert gating và annotation khi traffic thấp.

### 26.3. Annotate deploy và policy changes

Khi phát hành cache TTL mới, tăng AS retry budget, chuyển traffic sang region khác hay thay Client credential, annotate thời điểm đó để giải thích thay đổi latency. Không suy causal link chỉ từ đồ thị trùng thời điểm.

## 27. Ví dụ PromQL cho dashboard theo auth path

p99 từng đường:

```promql
histogram_quantile(
  0.99,
  sum by (le, path) (
    rate(oauth_opaque_authn_duration_seconds_bucket[5m])
  )
)
```

Tỷ lệ traffic từng đường (nếu Timer dùng `path` label):

```promql
sum by (path) (
  rate(oauth_opaque_authn_duration_seconds_count[5m])
)
/
clamp_min(
  sum(
    rate(oauth_opaque_authn_duration_seconds_count[5m])
  ),
  1e-9
)
```

AS attempt p99 theo outcome class:

```promql
histogram_quantile(
  0.99,
  sum by (le, outcome) (
    rate(
      oauth_opaque_as_attempt_duration_seconds_bucket[5m]
    )
  )
)
```

**Yêu cầu:** App phải record labels `path`, `outcome` và cấu hình histogram. Nếu naming exporter khác, queries phải sửa theo tên scrape thực. Không dùng `instance` là dimension mặc định cho SLO global nếu mục tiêu là toàn service.

### 27.1. Mọi attempts hay chỉ successful?

p99 AS successful calls cho thấy AS normal performance; **all attempts p99** giúp phản ánh timeout/circuit issues. Dashboard nên có cả hai để không bỏ qua failures.

### 27.2. Labels có rủi ro cardinality

`outcome` nên enum như `http2xx`, `http4xx_caller`, `http5xx`, `timeout`, `tls`, `connection`, `protocol`. Không dùng raw exception class with dynamic message/URLs.

## 28. Alert p99 cao: đừng dùng một luật duy nhất

Một alert minh họa (recording rule nên aggregate đủ traffic và đúng route tier):

```yaml
groups:
  - name: opaque-authn-latency
    rules:
      - alert: OpaqueAuthnP99High
        expr: |
          histogram_quantile(
            0.99,
            sum by (le) (
              rate(oauth_opaque_authn_duration_seconds_bucket[5m])
            )
          ) > 0.1
          and
          sum(rate(
            oauth_opaque_authn_duration_seconds_count[5m]
          )) > 10
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Opaque authentication p99 > 100ms"
```

Đây là **ví dụ nội bộ**: 100 ms/10 RPS/10 phút phải được chọn theo workload và risk tier. Percentiles từ histograms là ước lượng; bổ sung threshold SLI/errors, AS availability và freshness guardrails.

### 28.1. Multi-window burn-rate alert

Với SLO threshold-based như 99% authn ≤50ms, đo **bad fraction** từ bucket và `_count`; dùng short/long windows để tránh alert chỉ vì spike nhỏ hoặc bỏ lỡ sustained degradation. Prometheus recording rules sẽ giúp giảm chi phí query.

### 28.2. Alert không được biến no-traffic thành OK

No data khi Prometheus scrape/exporter hỏng hoặc lưu lượng thấp cần alert riêng (telemetry missing, scrape down); không coi histogram absent là p99=0.

### 28.3. Root-cause alerts

- AS HTTP 429/5xx/caller auth failures.
- HTTP pool queue p99 high, waiters/in-flight high.
- Redis L2 timeout/error.
- Remote miss share tăng sau cache eviction.
- Retry amplification và circuit breaker OPEN.
- Revocation SLO violated hoặc fresh-only bypass.

### 28.4. Đừng dùng p99 làm “SLO error budget” đơn giản

SLO định nghĩa theo p99 có cách giải thích khác fraction-of-requests threshold; nếu muốn burn rate, tốt nhất mô hình hóa **bad events / total events** với histogram bucket threshold. Ghi rõ SLI và alert semantics.

## 29. Độ trễ khi AS timeout: phản ánh failure trong histogram

Một kịch bản:

```text
Successful AS attempt #1: 25 ms
Successful AS attempt #2: 28 ms
Timeout attempt #3:       500 ms
Successful AS attempt #4: 24 ms
```

Nếu Timer chỉ record successes, mean = (25+28+24)/3 = 25,67 ms, khiến người vận hành thấy “AS đang nhanh”, trong khi 25% attempts timeout sau 500 ms. Ghi elapsed time của timeout attempt **và** outcome tag `timeout`; logical authn request cũng phải ghi completion đến fail-closed.

### 29.1. Censored observations

Nếu timeout đặt ở 500 ms, giá trị elapsed ~500 ms chỉ biết operation chưa hoàn tất trước deadline; không biết nếu chờ tiếp AS sẽ mất bao lâu. Đây là **censored latency** trong thống kê, cần báo timeout rate thay vì coi 500 ms là latency hoàn thành thành công.

### 29.2. Timeout threshold thấp làm p99 đẹp giả

Giảm timeout từ 500 xuống 50 ms có thể làm latency tối đa trông ngắn hơn, nhưng unavailable rate tăng. Không tối ưu metric bằng cách fail nhanh khi user cần authn thành công; xem availability/UX/SLO cùng nhau.

### 29.3. Không record zero duration cho rejected requests

Khi AS dependency lỗi, một metric wrapper bị exception trước khi Timer.stop có thể thiếu sample hoặc dùng 0 ms. Đảm bảo stop-on-all-outcomes, không drop failures.

## 30. Latency và revocation: ranh giới không được phá

Một quyết định cache có hai mục tiêu:

- Giảm `authn p95/p99` và AS HTTP attempts.
- Không chấp nhận token beyond **security freshness/revocation policy**.

Giả sử policy yêu cầu RS ngừng chấp nhận token bị revoke trong ≤5 giây kể từ authoritative AS commit. Nếu positive cache TTL 60 giây và không có guaranteed invalidation/online check, **latency đẹp không biện minh được rủi ro**.

### 30.1. Đo cả latency và revocation effective delay

```text
Revocation commit at AS:       12:00:00.000
RS-1 denies T from:            12:00:01.100
RS-2 denies T from:            12:00:02.400
RS-3 denies T from:            12:00:03.200

Last known acceptance boundary: before all nodes deny
Observed effective delay: 3.2s (within polling resolution)
```

Đo trên **mọi serving nodes/regions**, dùng synthetic tokens và safe endpoints. Không ghi raw token trong metric label.

### 30.2. Hạn cache cố định

`cacheNotAfter` tính từ lần AS verification đáng tin gần nhất, kẹp `exp`, revocation budget, policy epoch. L1/L2 promotion không reset deadline. AS timeout không tự gia hạn TTL.

### 30.3. Critical fresh path

Một endpoint quản trị key/role có thể yêu cầu fresh introspection; p99 cao hơn cache paths là chấp nhận được nếu SLO đã được đặt theo risk tier. Không để optimization tự tắt fresh-only.

### 30.4. Authn latency không thể hiện authorization correctness

Một token `active=true`, scope rộng nhưng sai audience hoặc tenant phải bị reject. Nếu bỏ những checks đó làm timer giảm, đây là security regression, không phải performance win.

## 31. So sánh cache configurations: chọn theo Pareto, không chỉ p99

Một thử nghiệm giả định cùng workload:

| Cấu hình | Positive cache TTL | Overall authn p99 | AS attempts / 1.000 requests | Revoke effective delay p99 |
|---|---:|---:|---:|---:|
| A: No cache | 0 s | 125 ms | 1.000 | 0,8 s |
| B: Short cache | 2 s | 80 ms | 220 | 2,1 s |
| C: Medium cache | 5 s | 30 ms | 110 | 4,8 s |
| D: Long cache | 60 s | 9 ms | 30 | 58 s |

**Các số liệu chỉ là giả lập phục vụ lập luận, không phải benchmark Spring/AS.** Nếu security requirement là revoke ≤5 s, cấu hình D không đạt dù có latency tuyệt vời. Trong số các cấu hình đạt security constraints, chọn theo latency, AS capacity, availability và chi phí vận hành.

### 31.1. Phân tích cả miss tail

Nếu TTL dài khiến miss chỉ 0,1% request, overall p99 có thể hoàn toàn là cache hit. Tuy vậy các miss vẫn mất ~125 ms; dùng `path="remote"` p95/p99 và miss traffic share.

### 31.2. Positive cache và negative cache có khác TTL

Negative confirmed-inactive cache có thể cần TTL ngắn và admission bounded trước random token spray. Đừng lấy latency saving của negative cache để suy rằng AS negative state an toàn cache lâu vô hạn.

### 31.3. Multi-region variation

Region gần AS có RTT 10 ms, region xa 120 ms. Overall latency có thể đẹp nếu region gần chiếm 95% traffic, nhưng region xa p99 cực xấu. Phân đoạn theo trusted `region` và traffic share.

## 32. Một mô hình toán học giúp hiểu hit ratio và latency

Gọi:

- `h` = tỷ lệ request dùng **usable positive cache hit**.
- `L_hit` = latency trung bình trên hit path.
- `L_remote` = latency trung bình trên remote path (sau all retries).
- `L_other` = latency trung bình nhóm negative hit/coalesced/failures nếu tách thêm.

Trong mô hình **chỉ gồm hai nhóm hit/remote**, kỳ vọng tổng:

\[
E[L] = h \cdot E[L_{\text{hit}}] + (1-h) \cdot E[L_{\text{remote}}].
\]

Ví dụ `h=0,8`, `E[L_hit]=2ms`, `E[L_remote]=50ms`:

\[
E[L] = 0,8 \cdot 2 + 0,2 \cdot 50 = 11,6 \text{ ms}.
\]

Đây là **weighted mean**, không áp dụng công thức tương tự cho p99.

### 32.1. Tại sao p99 không suy đơn giản từ h?

Nếu `h=0,99` và remote requests chậm, p99 nằm gần ngưỡng phân phối giữa hit và remote; kết quả phụ thuộc đúng shapes và quantile convention. Không dùng `p99 = 0,99*p99_hit + 0,01*p99_remote`.

### 32.2. Thực nghiệm hơn mô hình

Dùng cùng token popularity, request rate, time window, AS state/latency, cache cold/warm condition để đo configurations. Nếu user load khác nhau, so sánh không phản ánh cache effect một cách công bằng.

### 32.3. Cache hit ratio cao không đủ đánh giá

Một token reused hàng triệu lần có thể tăng hit ratio, còn 10.000 tokens unique từ khách hàng nhỏ vẫn remote mỗi request. Tách load/population theo Client type/risk tier mà không làm lộ individual clients/tenants.

## 33. Coordinated omission: load test bỏ qua lúc hệ thống bị kẹt

Một benchmark loop gửi request kế tiếp **chỉ sau khi request trước kết thúc**. Khi server bị kẹt 2 giây, generator cũng ngừng tạo requests trong 2 giây; những request mà người dùng thực sẽ gửi trong lúc đó không được đo. `p99` có thể thấp hơn trải nghiệm thực.

### 33.1. Closed-loop vs open-loop load

- **Closed-loop:** mỗi virtual user gửi request sau phản hồi trước; thực tế với một số interaction flows, nhưng có thể che queuing ở request rate cố định.
- **Open-loop:** arrivals theo schedule/rate độc lập completion; thể hiện saturation và backlog khi tải thực có nhịp tới độc lập.
- **Mixed workload:** mô phỏng token popularity (heavy reuse + unique tokens), L1/L2 cache, multiple regions.

### 33.2. Đo cả client-side latency

Server-side Timer bắt đầu sau khi request được chấp nhận vào server boundary; nếu load generator socket wait/network queue đã cao, server metric có thể không thấy. Dùng load test Client metrics và trace network path bổ sung.

### 33.3. Corrected latency không phải con số chuẩn cho mọi workload

Các công cụ có phương pháp corrected histogram/coordinated omission compensation, cần mô tả arrival model và assumptions; không tự cộng “fixed delay” khi không có bằng chứng.

## 34. Cold start, warmup và deployment rollouts

Cache warmup có thể thay đổi latency ngay sau deploy:

```text
00:00 new RS pods start, L1 empty
00:01 remote AS introspection calls spike, p99 rises
00:02 L2 cache warmed, p99 falls
00:05 steady state reached
```

### 34.1. Không xóa cold-start khỏi tất cả SLO

Nếu người dùng thực vẫn bị chậm trong rollout, cold start là một phần trải nghiệm. Có thể tạo segmented dashboard cold/warm để hiểu nguyên nhân, nhưng **SLO public/all-traffic** phải theo hợp đồng và không cherry-pick chỉ steady-state.

### 34.2. Cache stampede trên rollout

Hàng trăm pods cùng miss khi restart có thể bão AS. Kết hợp request coalescing, jittered refresh ahead (nếu policy cho), bounded concurrency, AS capacity planning; không dùng cache expiry extension beyond security budget.

### 34.3. AS rate limiting trong warming

Khi AS trả 429, logical latency có thể tăng và fail-closed requests xuất hiện. Metrics cần `as_attempts_total{outcome="rate_limited"}` và authn availability SLI, không giảm count vì requests bị throttle.

## 35. Từng loại latency cho AS multi-region

Giả sử một RS ở vùng HN và AS ở vùng SG:

```text
RS request:
    route selection 0.2ms
    local L1 lookup 0.1ms
    cross-region RTT + AS processing 95ms
    validate scope 0.5ms
```

### 35.1. Đo trusted AS alias và region

`as_alias="primary_sg"`, `rs_region="hn"` là bounded tags; không tag arbitrary AS URL do Client đưa. Tách client pool, network, AS server handler span nếu AS cho phép. Không log hostname nội bộ trong public error.

### 35.2. Fallback giữa AS replicas

Failover replica có thể stale revocation state. Latency giảm nhờ gần hơn nhưng phải đáp ứng authoritative issuer/revocation consistency. Đừng chọn AS replica lạ chỉ vì phản hồi nhanh.

### 35.3. DNS/TLS mới vs pooled connections

Khi keep-alive bị mất hoặc certificate rotate, DNS/connect/TLS handshake tăng p99. Timer HTTP client có thể che hoặc gộp các bước; dùng instrument connection establishment và network telemetry.

## 36. Pool starvation, thread starvation và downstream latency

Một RS Servlet có 200 request threads nhưng HTTP introspection pool chỉ 10 connections. Khi 150 requests đồng thời cache miss:

- 10 attempts được gửi.
- 140 requests có thể chờ pool.
- AS handler latency vẫn ~15 ms.
- RS authn p99 tăng do queue, đôi khi timeout trước khi được cấp connection.

### 36.1. Metric riêng cho pool wait/in-use

Ghi `http_pool_wait_duration`, `pool_pending`, `pool_in_use`, `pool_max` và queue rejection. Bounded gauges tránh tạo series theo connection ID.

### 36.2. Capacity planning

Giới hạn concurrency/queue size phù hợp; load shed fail-closed khi không thể verify trước deadline. Bỏ kiểm token để giảm queue là không được phép.

### 36.3. Không nhầm executor duration với AS processing

Nếu AS xử lý trong 10 ms nhưng thread bị chờ 500 ms mới xử lý completion callback, client-observed duration vẫn dài. Instrument event-loop/executor scheduling delay khi dùng async IO.

## 37. Error latency: nhanh nhưng có thể xấu

Một circuit breaker OPEN có thể trả fail-closed trong 1 ms. Nếu nhiều requests trước đây được AS xác minh thành công giờ đều unavailable:

- `p99 authn` có thể **giảm**.
- `availability SLI` giảm mạnh.
- `business 2xx throughput` giảm.
- `circuit_breaker_open` tăng.
- User experience tệ hơn dù p99 nhanh.

### 37.1. Gắn nhãn outcome vào Timer

`result="unavailable"` là sample cần giữ, không cộng nó vào “successful authentication p99” rồi tuyên bố performance cải thiện. Hiển thị latency của successful verified requests **và** tất cả completed outcomes cạnh nhau.

### 37.2. Fail-fast là hợp lệ nhưng phải diễn giải đúng

Fail-closed nhanh giúp bảo vệ tài nguyên, nhưng chưa phải user action success. Một hệ thống có p99 2 ms và 99% 503 không thể đạt user-facing availability SLO.

### 37.3. Error budget burn khi AS outage

Latency SLO threshold riêng chưa thể hiện unavailable fraction nếu các errors rất nhanh. Kết hợp availability good/bad events với latency threshold để phát hiện đầy đủ.

## 38. Budget latency theo route: thiết kế SLI không trộn policy khác nhau

Một ví dụ phân bổ **mang tính minh họa**:

| Route tier | AS verification strategy | Authn p99 target | Security constraint |
|---|---|---:|---|
| Public GET requiring token | L1/L2 short cache allowed | 30 ms | Verified token, scope, exp. |
| Standard account write | Short cache/fresh per policy | 80 ms | Tenant/object ACL, revoke ≤5 s. |
| Critical role change | Fresh-only introspection | 180 ms | No stale fallback, step-up/audit. |
| Emergency admin | Fresh + higher assurance | 250 ms | Sender proof, approval, no fail-open. |

### 38.1. Không dùng route path chứa IDs làm label

Tag `route_tier` là enum, không `http.path=/api/accounts/123/roles/456`. HTTP server observations có thể cung cấp route templates; verify metric cardinality.

### 38.2. Weighted company-wide p99 có thể che critical path

Critical role change chỉ 0,01% traffic; p99 global thường không thấy. Dashboard riêng tier, cảnh báo threshold và error budget riêng.

### 38.3. SLO phải đi kèm route compliance

Một route fresh-only đột nhiên p99 giảm 150→10 ms có thể do security filter bị bypass. Theo dõi `fresh_verification_required` vs actual remote attempts, security tests và known revoked-token probes.

## 39. Ưu tiên phân tích nguyên nhân theo symptoms

| Symptom | Kiểm tra đầu tiên | Khả năng nguyên nhân |
|---|---|---|
| Authn p99 tăng, AS handler p99 không tăng. | Pool wait, client HTTP, DNS/TLS, Redis. | RS-side queue/network. |
| Authn p99 tăng cùng AS attempt p99. | AS server load, replica, retries. | AS capacity/network slowdown. |
| Overall p99 tăng sau rollout. | Cold cache, hit ratio, pods/region distribution. | Cache warmup/cold starts. |
| Remote p99 tăng, overall p99 không đổi. | Remote path share, p99 threshold position. | Rare misses hidden in aggregate. |
| Overall p99 giảm, authn unavailable tăng. | Circuit breaker/fast failures. | Fail-closed faster, availability worse. |
| AS attempts/request tăng. | Retry counts, cache miss, single-flight. | Retry amplification/cache breakdown. |
| L2 p99 tăng, L1 normal. | Redis network, pool, bandwidth/evictions. | L2 saturation. |
| Revoke SLO violation, p99 tốt. | TTL/invalidation/event lag. | Unsafe cache freshness. |
| One region p99 cao. | Cross-region RTT, AS endpoint, routing. | Geography/network. |
| Grafana p99 giảm sau histogram change. | Buckets/schema/exporter data. | Measurement artifact. |

### 39.1. Không kết luận nhân quả chỉ từ correlation

AS CPU tăng và RS authn p99 tăng có thể cùng bị một traffic spike tác động. Dùng traces, staged experiments, load tests và AS logs để xác minh critical path.

### 39.2. Latency có thể đến từ business authz

Một AS p95 20 ms nhưng tenant policy gọi database mất 200 ms. Cần `authz_duration` timer riêng để không đổ lỗi cho AS.

## 40. Performance test protocol và điều kiện so sánh công bằng

Trước khi chạy benchmark cache vs no-cache:

1. Khóa version Spring Boot/Security, Micrometer, AS client, JVM.
2. Khóa test token distribution, active/inactive ratio, repeat/unique mix, scope/audience/tenant categories.
3. Khóa route mix, request sizes, region, AS backend state, TLS/pool settings.
4. Mô phỏng realistic arrival rate và burstiness; phân biệt open/closed loop.
5. Ghi cold-start, warmup, steady-state windows.
6. Đo cả cache hit/miss/negative/coalesced, AS attempts/retries, authn p99, E2E p99, errors.
7. Chạy revoke synthetic tokens để kiểm freshness SLO trước và sau optimization.
8. Dùng nhiều repetitions/seeds khi có thể, báo confidence/variability thay vì một số p99 duy nhất.
9. Cùng clock/timeouts/overall deadline; không đo “cấu hình nhanh” bằng cách bỏ failure observations.
10. Ghi overhead của telemetry/exporter/trace sampling; instrumentation có thể tác động performance.

**Không công bố benchmark kết quả từ một tình huống không so sánh được.** “Cache giảm p99 5×” chỉ có ý nghĩa khi security, workload và đo lường tương đương.

## 41. Ma trận kiểm thử Metric latency: 100 tình huống

Mỗi case xác định rõ population, start/stop boundary, tags, expected counts/durations, histogram/SLO semantics và privacy guardrails. Dùng `SimpleMeterRegistry` và fake Clock cho unit tests, fake AS/Redis và concurrency harness cho integration tests, load/chaos + synthetic revoke probes cho E2E.

| # | Nhóm | Tình huống | Kết quả bắt buộc |
|---|---|---|---|
| 1 | Boundary | Valid token có L1 positive hit. | Một authn sample, path=l1. |
| 2 | Boundary | L1 miss, L2 positive hit. | Hai lookup durations riêng, path=l2. |
| 3 | Boundary | L1/L2 miss, remote AS active. | Logical latency gồm queue và HTTP. |
| 4 | Boundary | AS HTTP 200 active=false. | Timer vẫn record, result=inactive. |
| 5 | Boundary | AS HTTP 401 caller auth. | Unavailable/config, không inactive. |
| 6 | Boundary | AS HTTP 429. | Timer record rate limit elapsed. |
| 7 | Boundary | AS HTTP 503. | Fail-closed outcome vẫn có duration. |
| 8 | Boundary | AS timeout sau 500ms. | Duration ~500ms, không 0/missing. |
| 9 | Boundary | AS TLS hostname mismatch. | Trust error, không tạo principal. |
| 10 | Boundary | AS JSON `active` sai Boolean. | Protocol error, no positive cache. |
| 11 | Units | Timer ghi Duration 25ms. | Prometheus seconds ~0.025. |
| 12 | Units | Java log ms, Prometheus seconds. | Không nhầm 1.000×. |
| 13 | Units | `now==exp` mà cache còn. | Token expired, deny. |
| 14 | Units | NTP rollback đồng hồ. | Monotonic elapsed không âm. |
| 15 | Units | Timer stopped hai lần. | Regression phát hiện count=2. |
| 16 | Units | Async future trả về trước completion. | Dừng timer lúc complete. |
| 17 | Units | Cancel request trong introspection. | Ghi cancelled duration và dọn gauge. |
| 18 | Units | HTTP attempt duration không có pool wait. | Đo pool riêng. |
| 19 | Units | HTTP duration đã gồm pool wait. | Không double count khi phân rã. |
| 20 | Units | Một logical verify có 2 retries. | Leaders=1, attempts=3. |
| 21 | Histogram | Classic bucket quantile p95. | `sum by(le) rate(bucket)`. |
| 22 | Histogram | Trung bình p99 của hai pods. | Không coi là global p99. |
| 23 | Histogram | Bỏ `le` khỏi `sum by`. | Query không tính quantile hợp lệ. |
| 24 | Histogram | `rate(sum(bucket))` qua pod resets. | Sửa thành rate trước sum. |
| 25 | Histogram | SLO 50ms nhưng bucket 50ms thiếu. | Config/query test fail. |
| 26 | Histogram | Threshold 50ms có bucket đúng. | Tính good/count chính xác. |
| 27 | Histogram | 5 phút chỉ 20 samples. | Gating low volume p99. |
| 28 | Histogram | Pod lớn p99 khác pod bé. | Aggregate buckets theo volume. |
| 29 | Histogram | Bucket config khác khi rollout. | Compatibility review. |
| 30 | Histogram | Native histogram được bật. | Dùng native query semantics. |
| 31 | Cache | L1 hit nhiều nhưng p99 chậm. | L1 lookup Timer phát hiện lock. |
| 32 | Cache | L2 Redis lookup timeout. | L2 error duration ghi lại. |
| 33 | Cache | Negative confirmed inactive hit. | Deny token, latency vẫn được ghi. |
| 34 | Cache | AS timeout bị ghi negative inactive. | Security+metric regression fail. |
| 35 | Cache | L2→L1 promotion reset TTL. | Immutable deadline test fail. |
| 36 | Cache | Hot token reuse nhiều lần. | Hit ratio đúng, không tag token. |
| 37 | Cache | Unique-token spray. | Negative entries bounded, AS rate visible. |
| 38 | Cache | 50 requests same token miss. | Single-flight leader=1, waiters=49 nếu policy. |
| 39 | Cache | Waiter timeout, leader vẫn chạy. | Wait latency và cancellation được ghi. |
| 40 | Cache | Raw token nằm trong Redis key. | Redaction/security test fail. |
| 41 | AS | Pool wait 200ms, AS handler 10ms. | Authn p99 quy về pool wait. |
| 42 | AS | DNS lookup chậm khi connect mới. | Transport stage visible. |
| 43 | AS | TLS handshake chậm. | HTTP client network overhead visible. |
| 44 | AS | Attempt 1 timeout, attempt 2 success. | Logical count=1, attempt count=2. |
| 45 | AS | Retries vượt overall deadline. | Bounded termination, fail closed. |
| 46 | AS | HTTP 200 active=false rất nhanh. | Không đếm như AS 5xx. |
| 47 | AS | HTTP 401 caller credentials. | Caller-auth class riêng với inactive. |
| 48 | AS | 429 trong cold start. | Rate-limit và failure latency visible. |
| 49 | AS | Circuit breaker OPEN, failure 1ms. | Availability red dù p99 giảm. |
| 50 | AS | Replica failover stale revoked token. | Không phá revocation SLO. |
| 51 | Authz | Token active, audience sai. | Reject, measure validation outcome. |
| 52 | Authz | Token active, issuer sai. | Reject; không dynamic AS từ Client. |
| 53 | Authz | Scope read, route write. | 403 và authz duration. |
| 54 | Authz | Alpha token vào tenant Beta. | Tenant deny, data isolation. |
| 55 | Authz | Đúng scope/tenant, object private. | ACL deny, no data leak. |
| 56 | Authz | DPoP token thiếu proof. | Reject, không cache bypass. |
| 57 | Authz | mTLS token sai certificate. | Reject, không fallback. |
| 58 | Authz | Critical route fresh-only. | AS verified mỗi request theo policy. |
| 59 | Authz | Critical route AS outage, cache active. | Deny, no stale acceptance. |
| 60 | Authz | Tenant policy DB chậm 300ms. | Authz timer tăng, AS timer không. |
| 61 | Privacy | Path chứa document ID. | Templated route, không raw ID label. |
| 62 | Privacy | Raw token dùng làm tag. | Test cấm metric label. |
| 63 | Privacy | Token HMAC digest làm tag. | Không public label stable token key. |
| 64 | Privacy | 100k tenant IDs làm tags. | Cardinality guardrail. |
| 65 | Privacy | Exception message dùng outcome. | Map to bounded enum. |
| 66 | Privacy | Trusted AS alias là tag. | Allowlisted stable value. |
| 67 | Metric | Timer có nhưng histogram chưa enable. | Scrape thiếu bucket, detect. |
| 68 | Metric | Histogram config khác per pod. | Alert/schema review. |
| 69 | Metric | Pod không được scrape. | `up`/telemetry-missing alert. |
| 70 | Metric | Registry lookup tốn CPU. | Instrumentation overhead benchmark. |
| 71 | PromQL | p99 toàn pods theo route tier. | Rate rồi sum buckets by `le`. |
| 72 | PromQL | Aggregate per-pod summary quantiles. | Test bác bỏ phương pháp. |
| 73 | PromQL | Mean từ sum/count. | Numerator, denominator labels hợp. |
| 74 | PromQL | Cửa sổ không traffic. | Không coi p99=0 là healthy. |
| 75 | PromQL | `clamp_min` che no samples. | Add traffic/no-data condition. |
| 76 | PromQL | AS attempts khác protected requests. | Denominator đúng population. |
| 77 | PromQL | Retry rate tăng 3×. | Amplification alert. |
| 78 | PromQL | Bucket quá rộng quanh p99. | Nêu approximation/threshold ratio. |
| 79 | PromQL | Window 10s ở low RPS. | Noise/sample gate. |
| 80 | PromQL | Scrape interval > query window. | Query cảnh báo thiếu samples. |
| 81 | Load | Cache cold start sau deploy. | p99 và AS attempts spike visible. |
| 82 | Load | Open-loop arrivals saturate AS. | Queue/p99/errors cả backlog. |
| 83 | Load | Closed-loop generator giảm load lúc chậm. | Coordinated omission risk. |
| 84 | Load | Region traffic mất cân bằng. | Segmented p99 + traffic share. |
| 85 | Load | 99,9% hits che remote slow tail. | Remote path p99 dashboard riêng. |
| 86 | Load | Timeout hạ 500→50ms. | Availability loss không bị che. |
| 87 | Load | Active/inactive token mix thay. | Cohort composition annotate. |
| 88 | Load | Critical route share tăng. | Route-tier stratification. |
| 89 | Load | Trace sampling 1% bỏ rare slow. | Histogram all-traffic SLI vẫn đúng. |
| 90 | Load | 100k RPS và nhiều tags. | CPU/scrape/cardinality bounded. |
| 91 | Security | Token revoked sau positive cache. | Mọi RS deny đúng SLO. |
| 92 | Security | Old active write sau tombstone. | Fencing ngăn resurrection. |
| 93 | Security | `exp` hết mà cache entry còn. | Deny dù cache hit nhanh. |
| 94 | Security | AS outage, cache miss. | Fail closed, duration recorded. |
| 95 | Security | Membership bị gỡ, token active. | Freshness/revoke measured. |
| 96 | Security | AS Client secret lộ trong trace. | Privacy regression detected. |
| 97 | Security | Full introspection PII vào logs. | Data-minimization test fail. |
| 98 | E2E | Issue→verify→revoke→all nodes deny. | Revoke-to-deny SLO measured. |
| 99 | E2E | AS outage→recovery, mixed cache paths. | No fail-open/false negative cache. |
| 100 | E2E | Cache TTL giảm p99 nhưng phá revoke SLO. | Deployment bị security gate từ chối. |

### 41.1. Unit, integration và E2E

- **Unit:** Timer count/duration, fixed deadlines, label enums, fake Clock, calculations.
- **Integration:** Spring Boot registry + fake AS, Prometheus exposition, cache lookup, HTTP pool/failures.
- **Concurrency:** single-flight, cancellation, stale-write fencing.
- **Load/chaos:** open-loop, 429/503/timeout, cold starts, region failover.
- **E2E:** serving RS nodes, AS revocation, authenticated scrape, TLS/gateway.

### 41.2. Chống “đạt latency nhờ bỏ request lỗi”

Khi một authn operation timeout/fail closed, vẫn có một Timer sample đến điểm kết thúc. Không ghi 0 ms, không bỏ mẫu vì exception và không count hai lần.

### 41.3. Test denominator

`AS HTTP attempts`, `remote leaders`, `coalesced waiters` và `protected requests` là populations khác nhau. Các dashboards/SLIs phải lấy mẫu số cùng population với tử số.

## 42. Case study A — AS timeout tăng nhưng p99 dashboard lại giảm

### 42.1. Bối cảnh

Một RS ghi Timer chỉ trong nhánh `try` khi introspection thành công:

```java
try {
    Principal p = introspector.introspect(token);
    timer.record(System.nanoTime() - started, TimeUnit.NANOSECONDS);
    return p;
} catch (Exception e) {
    throw e; // No timer sample!
}
```

AS bắt đầu timeout 500 ms với 20% traffic. 80% attempts thành công ~20 ms, metrics chỉ ghi 20 ms. Dashboard p99 vẫn đẹp, user bắt đầu thấy 503/timeout.

### 42.2. Sai ở đâu?

Instrumentation **lọc bỏ failed attempts**. Population của histogram không còn là tất cả verification attempts, mà chỉ completed successful attempts. p99 của successful-only không cho thấy degradation.

### 42.3. Sửa

- Record Timer trong `finally`/completion handler, gắn `result=timeout`.
- Đo logical end-to-end duration và single HTTP attempt duration.
- Dashboard hiển thị p99 **all outcomes**, p99 successful outcomes, timeout rate, availability SLI.
- Regression test AS timeout, assert `Timer.count==1` và elapsed ≈ overall deadline.

### 42.4. Bài học

**Không quan sát failure latency có thể khiến metric “cải thiện” ngay khi hệ thống xấu nhất.**

## 43. Case study B — Average p99 theo pods làm che region chậm

### 43.1. Bối cảnh

Pod A nhận 99.000 requests, p99 = 15 ms. Pod B nhận 1.000 requests, p99 = 700 ms. Một dashboard tính:

```promql
avg(instance:oauth_authn:p99_5m)
```

Kết quả 357,5 ms là trung bình hai số percentile, **không phải p99 toàn service**. Nếu đảo tỷ lệ traffic, con số dashboard không thay dù trải nghiệm global thay đổi lớn.

### 43.2. Root cause

Quantile không có tính kết hợp theo cách average; các pods có khối lượng request khác nhau, distributions khác nhau.

### 43.3. Sửa

Dùng classic histogram:

```promql
histogram_quantile(
  0.99,
  sum by (le) (
    rate(oauth_opaque_authn_duration_seconds_bucket[5m])
  )
)
```

Đồng thời xem p99 từng region và traffic shares để không che outlier population. Không dùng mean of p99 cho SLO.

### 43.4. Bài học

**Percentiles phải tính trên phân phối samples đã gộp, không gộp những con số percentile đã tính riêng.**

## 44. Case study C — Pool wait bị bỏ qua khiến AS bị đổ lỗi

### 44.1. Bối cảnh

AS thực hiện introspection trong 12 ms. RS có HTTP connection pool 10 slots, trong giờ cao điểm nhiều remote misses làm requests chờ pool 300 ms.

```text
RS authn p99:    360 ms
AS handler p99:   12 ms
HTTP attempt p99: 15 ms (timer begins after pool acquire)
Pool wait p99:   320 ms
```

### 44.2. Sai lầm

Nếu chỉ xem `AS handler p99`, team sẽ kết luận “AS bình thường nên request latency không do authn”. Nếu chỉ xem `http_client duration`, team cũng không thấy queue trước acquire.

### 44.3. Sửa

- Instrument pool wait, pending connections và in-flight logical verifications.
- Đo authn E2E boundary.
- Single-flight repeated tokens, bounded concurrency, AS/pool capacity planning.
- Load test realistic open-loop bursts và cache miss mix.
- Không tăng connection pool vô hạn nếu AS capacity không đáp ứng.

### 44.4. Bài học

**RS-side queue có thể lớn hơn AS processing time nhiều lần; metric phải có các boundary phù hợp.**

## 45. Case study D — Cache TTL 60 giây giúp p99 9 ms nhưng làm chậm revoke

### 45.1. Bối cảnh

Để giảm AS HTTP calls, nhóm tăng positive cache TTL từ 2s lên 60s. p99 authn giảm từ 80ms xuống 9ms, nhưng AS revoke tokens không có guaranteed push invalidation đến mọi RS.

### 45.2. Tác động

Một token bị revoke có thể tiếp tục được chấp nhận trên RS cache tới TTL, vi phạm security requirement 5s. Dashboard chỉ có latency, không có revoke-to-deny probes.

### 45.3. Sửa

- Quay về cấu hình đáp ứng revocation SLO hoặc triển khai trusted invalidation/epoch.
- `cacheNotAfter` kẹp exp/revoke budget; no sliding extension.
- Tombstone/version fencing ngăn stale writes.
- Test trên mọi serving nodes/regions với synthetic revoke tokens.
- Đưa effective revoke delay và unauthorized acceptance vào release gate bên cạnh p99.

### 45.4. Bài học

**Không tối ưu latency bằng cách kéo dài quyền của token vượt giới hạn thu hồi đã chấp nhận.**

## 46. Case study E — Circuit breaker trả lỗi 1ms tạo ảo tưởng hiệu năng tốt

### 46.1. Bối cảnh

AS outage kéo dài. Circuit breaker OPEN; RS không verify được token và fail closed nhanh trong 1 ms. p99 authn giảm từ 120 ms xuống 1 ms.

### 46.2. Vì sao sai khi báo “tăng tốc 120×”?

Hầu hết requests thất bại, user không có response business thành công. Latency của failure-fast chỉ phản ánh thời gian để deny, không phải time-to-success.

### 46.3. Sửa

Theo dõi đồng thời:
- All-outcome authn p99 và result breakdown.
- `authn_unavailable_ratio`, API 503/5xx và business success rate.
- Circuit breaker state, AS pool timeouts, retries.
- Verified cache fallback policy nếu được phê duyệt; không fail-open.
- Distinct SLO latency và availability, cùng security correctness.

### 46.4. Bài học

**Nhanh chóng trả lỗi không phải hoàn thành công việc nhanh chóng.**

## 47. Case study F — High-cardinality token tags làm Prometheus quá tải

### 47.1. Bối cảnh

Developer muốn tìm slow tokens và thêm:

```java
Timer.builder("oauth.opaque.authn.duration")
    .tag("token", rawOpaqueAccessToken)
    .register(registry);
```

Mỗi token trở thành series riêng; scrape size tăng, Prometheus và JVM memory bị bão, thậm chí lộ Bearer credentials qua metric endpoint/remote write.

### 47.2. Root cause

Token là secret, có cardinality rất cao. Một HMAC digest làm tag vẫn có cardinality lớn và tạo stable linkable identifier, nên không phải giải pháp label an toàn.

### 47.3. Sửa

- Dùng `path`, `result`, `route_tier`, `as_alias`, `region` theo allowlist.
- Không tag user ID, tenant ID arbitrary, Client secret, raw token/digest.
- Khi cần điều tra request, dùng restricted trace/request ID, không đưa credentials vào traces.
- Limit cardinality, scrape size và alert `SeriesCreated`/meter count growth.
- Scan telemetry configuration và historical data theo incident response nếu đã lộ token.

### 47.4. Bài học

**Latency metric không được tạo một hệ thống thu thập và phân phối Bearer secrets.**

## 48. Case study G — Histogram bucket 50ms vắng mặt làm SLO query vô nghĩa

### 48.1. Bối cảnh

SLO quy định 99% authn ≤50ms. Metric registry chỉ export buckets 25ms, 100ms, +Inf. Dashboard dùng:

```promql
sum(rate(
  oauth_opaque_authn_duration_seconds_bucket{le="0.05"}[5m]
))
/
sum(rate(
  oauth_opaque_authn_duration_seconds_count[5m]
))
```

Vì không có bucket `0.05`, query trả no-data. Một dashboard biến no-data thành zero và báo sai.

### 48.2. Sửa

- Cấu hình Micrometer SLO histogram bucket 50ms; verify `/actuator/prometheus` thực.
- Gắn alert no-series/scrape-health độc lập.
- Dùng `_count` và `le="0.05"` nhất quán.
- Bổ sung tests kiểm histogram bucket labels trước release.

### 48.3. Bài học

**Một threshold SLO muốn đo chính xác bằng classic histogram cần bucket đúng ngưỡng.**

## 49. Case study H — Load test closed-loop bỏ sót queueing tail

### 49.1. Bối cảnh

Một load tool có 100 virtual users, mỗi user chờ request trước hoàn thành mới gửi request tiếp. Khi AS bị nghẽn, generator tự giảm arrival rate, làm các khoảng peak queue ít được quan sát.

### 49.2. Sai ở đâu?

Nếu production traffic đến theo external schedule/bursts, closed-loop benchmark không đủ tái hiện; coordinated omission làm p99 được diễn giải quá lạc quan.

### 49.3. Sửa

- Dùng open-loop hoặc mô hình arrival rate phù hợp production khi stress capacity.
- Đo cả client-side end-to-end latency, in-flight requests, timeouts, queue.
- Ghi acceptance/rejected requests và latency của failed calls.
- Benchmark A/B với cùng token reuse patterns, AS state và route mix.
- Không hy sinh revoke/freshness security constraints để giảm queue.

### 49.4. Bài học

**P99 chỉ có nghĩa khi mẫu quan sát phản ánh workload và các request bị chậm thực sự.**

## 50. Runbook: khi authentication latency p99 tăng

### Bước 1 — Xác nhận tên metric và đơn vị

Kiểm `/actuator/prometheus`/Prometheus TSDB xem meter là `_seconds`, có `_bucket`/`_sum`/`_count` không, sampling windows và nhãn có đúng không. Nếu query thay đổi sau deploy, đừng vội kết luận performance regression.

### Bước 2 — Kiểm traffic volume và telemetry health

Kiểm `up`, scrape interval, missing pods, error/timeout counts, tổng request rate. P99 của 20 samples hoặc không có samples không đáng được tin như p99 1 triệu samples.

### Bước 3 — Phân biệt latency thành công và failure-fast

Authn unavailable tăng mà p99 giảm? Có thể circuit breaker OPEN. Xem `result` outcome segmentation, HTTP 503/401/403 và business success rate; không tuyên bố cải thiện vì trả lỗi nhanh.

### Bước 4 — So E2E và authn

Nếu API E2E p99 tăng nhưng authn p99 bình thường, ưu tiên DB/business/serialization. Nếu authn tăng, đi tiếp AS, cache, pool, policy.

### Bước 5 — Tách L1, L2, remote và coalesced

Kiểm `auth_path` distribution và count. Miss share tăng hay L2 latency tăng? Single-flight waiter chậm? Nếu có cold start, phân biệt warmup và steady-state nhưng không loại user-facing impact khỏi SLO.

### Bước 6 — Kiểm remote AS HTTP attempts

Xem p95/p99 per-attempt, AS HTTP 2xx/401/403/429/5xx, timeouts và retry attempts. Nhắc lại **AS 200 inactive khác AS 401 caller credentials**.

### Bước 7 — Kiểm pool waiting và queue

Nếu AS handler nhanh nhưng RS authn chậm, đo pool-acquire p99, active/pending connections, executor scheduling, DNS/TLS handshake và proxy. Kiểm saturation thay vì chỉ tăng timeouts.

### Bước 8 — Kiểm overall deadlines và retries

Một operation có bao nhiêu HTTP attempts, backoff/timeout tổng bao nhiêu? Có attempts tiếp tục sau client cancellation không? Ghi logical operation time cả retry.

### Bước 9 — Kiểm AS health và region routing

Xem AS capacity, CPU, store latency, replica lag, route tới primary/failover, cross-region RTT. Không chọn AS không tin cậy để giảm latency hoặc chấp nhận replica stale revocation.

### Bước 10 — Kiểm caching safety constraints

Dù hit ratio giảm, không kéo dài positive cache quá `exp`/revoke budget; kiểm TTL, immutable deadline, invalidation lag, tombstones và current membership epoch. Security correctness là release gate.

### Bước 11 — Kiểm authz policy latency

Nếu AS p95 không đổi nhưng authn+authz tăng, xem IAM/tenant DB/object ACL/policy queries. Không gọi toàn bộ security overhead là “AS latency”.

### Bước 12 — Kiểm abnormal Client traffic

Random-token spray, wrong audience/issuer, Client refresh storms, repeated 401, retries from upstream hoặc high-cardinality token population có thể tăng load. Limit abuse mà không fail-open.

### Bước 13 — Điều tra traces sampled an toàn

Mở trace của slow requests theo request ID, xem queue/AS/Redis spans. Không copy raw token/Client secret/tenant PII vào ticket. Sampling có thể không bắt p99 request nên metrics vẫn là thống kê chính.

### Bước 14 — Chạy synthetic probes

Kiểm active/expired/revoked/wrong-audience token, AS outage fail-closed, fresh-only routes và revoke-to-last-RS-deny. Nếu latency fix làm sai validation, rollback.

### Bước 15 — Giảm tải theo cách được phép

Có thể điều chỉnh bounded concurrency, single-flight, connection reuse, retry budget, AS capacity hoặc cache lookup implementation. Những thay đổi TTL/freshness cần security review và đạt revoke SLO.

### Bước 16 — Xác minh sau thay đổi

Theo dõi cùng SLI definitions, traffic mix, AS attempts/request, p99 remote vs aggregate, 401/403/503, revocation delay, scrape health và cardinality. Đừng đổi bucket config giữa so sánh mà không ghi chú.

### Bước 17 — Postmortem và bổ sung regression

Tài liệu hóa critical path chậm, boundary bị bỏ sót, hypothesis/evidence, mitigation, affected tenant tiers, kết quả benchmark, SLO/revoke compliance, owner và test matrix bổ sung.

## 51. Checklist thiết kế, triển khai và review metric latency

### 51.1. Định nghĩa metrics và population

1. Có định nghĩa mốc bắt đầu/kết thúc của authn latency?
2. Có phân biệt protected request E2E và authn latency?
3. Có phân biệt logical verification và individual AS HTTP attempt?
4. Có phân biệt cache L1/L2/negative/coalesced/bypass?
5. Có đo pool acquire wait và HTTP attempt separately?
6. Có đo authorization policy latency nếu domain policy có I/O?
7. Mỗi Timer record đúng một observation cho mỗi operation?
8. Failed/timeout/cancelled operations có được record?
9. Timeouts có ghi đúng elapsed đến deadline, không zero?
10. Có dùng monotonic elapsed time, không wall-clock subtraction?
11. Có ghi rõ đơn vị seconds/milliseconds và validate exporter?
12. Counters AS attempts, leaders, waiters, requests có population rõ?
13. Retry/queue/backoff có nằm trong logical duration?
14. Không cộng các duration spans bị overlap khi phân rã?
15. Có test traffic zero/low-volume không báo healthy giả?

### 51.2. Histograms, PromQL và SLO

16. Timer quan trọng có histograms được enable đúng version?
17. `/actuator/prometheus` thực có `_bucket`/`_sum`/`_count`?
18. Bucket ở đúng ngưỡng SLO (ví dụ 50ms)?
19. `histogram_quantile` dùng `rate` rồi aggregate `sum by(le,...)`?
20. Không average per-instance p95/p99?
21. Không cộng p99 của AS, cache, business để thành E2E p99?
22. Mean dùng consistent `rate(_sum)/rate(_count)`?
23. Không nhầm percentile estimation với exact threshold ratio?
24. Có sample-count/traffic gate cho alerts?
25. Có separate no-data/scrape-health alert?
26. Native vs classic histogram queries không bị trộn?
27. Bucket config tương thích qua pods/rollout?
28. Không đổi metric semantics/labels âm thầm?
29. Có reporting p50/p95/p99 và slow fraction, not just average?
30. Có SLO riêng theo route risk tier khi cần?

### 51.3. Caching, security và availability

31. Token `active=false` không bị coi AS HTTP transport failure?
32. AS HTTP 401 caller không bị negative-cache inactive?
33. AS 429/5xx/timeout không bị biến thành active=false/active=true?
34. Cache hit luôn kiểm exp/aud/issuer/tenant/revocation policy?
35. CacheNotAfter là immutable deadline không bị reset qua promotion?
36. Known revoke/tombstone thắng cached active snapshot?
37. In-flight stale write bị version/fencing?
38. Fresh-only critical routes không dùng stale fallback?
39. Cache TTL optimization không phá revocation SLO?
40. Fail-closed khi AS unavailable và cache miss?
41. DPoP/mTLS sender proof vẫn được kiểm mỗi request nếu yêu cầu?
42. Retry budget không vượt overall deadline?
43. AS caller credential/TLS trust failures có alert riêng?
44. Multi-region AS failover tôn trọng issuer/revocation consistency?
45. Có synthetic revoke-to-deny probes trên mọi serving RS?

### 51.4. Performance operations và privacy

46. Metrics không có raw Bearer token hoặc Client secret?
47. HMAC token fingerprint không làm public label?
48. Không tag `sub`, email, tenant IDs arbitrary, document IDs?
49. Route names dùng templates/tiers, không raw path?
50. Outcomes, issuer aliases và error classes được allowlist?
51. Có cardinality/scrape size/registry overhead budget?
52. Trace baggage/HTTP client request body đã được redact?
53. Trace sampling không thay histogram SLI đầy đủ?
54. Có segmented dashboard all/active/inactive/unavailable?
55. Có tách region/pod/as alias nhưng không mất aggregate semantics?
56. Có đo cold starts, connection pool/Redis latency và retries?
57. Có open-loop/arrival-correct load tests khi cần?
58. Có controlled A/B benchmark cùng token mix/route mix?
59. Có rollback gates cho security correctness và availability?
60. Runbook/alert owners được định nghĩa và thử qua game day?

### 51.5. Quy tắc PASS của latency dashboard

Dashboard chỉ đáng tin khi **cùng lúc** trả lời được:

- Có bao nhiêu events trong population/cửa sổ?
- Những events nào bị failure/timeout/cancelled?
- p99 được aggregate từ buckets như thế nào, đơn vị gì?
- Bottleneck nằm ở cache, pool, AS, retries hay authorization?
- Tăng tốc có làm phá scope, audience, expiration hoặc revocation constraints?
- Instrumentation có giữ an toàn credential và bounded cardinality không?

## 52. Câu hỏi tự kiểm tra và đáp án

**1. Vì sao opaque token authentication có thể chậm hơn JWT local validation?**  
Vì RS thường cần AS introspection qua mạng trên cache miss; JWT đã ký có thể kiểm offline nếu RS có keys và config phù hợp. Nhưng cả hai còn phải áp audience/scope/expiry/object authorization và có security trade-offs riêng.

**2. AS HTTP 200 `active=false` được tính là AS transport success hay user authentication success?**  
Là HTTP introspection transport/protocol success nhưng token-state negative. Không tạo principal.

**3. RS nhận AS HTTP 401 khi gọi introspection có nghĩa token bị revoke?**  
Không. Có thể RS caller credentials hoặc permission sai, chưa có token-state result.

**4. Vì sao cần timer riêng cho logical verification và từng AS HTTP attempt?**  
Một logical operation có thể gồm pool wait, retries, backoff và nhiều HTTP attempts. Timer attempt cuối không phản ánh total authn delay.

**5. Single-flight waiter có tính là AS HTTP call?**  
Không. Nó chờ shared verification leader; có request latency nhưng không tạo attempt riêng.

**6. L1 cache hit có phải luôn được permit ngay không?**  
Không. Verified snapshot vẫn phải tôn trọng exp, immutable deadline, revoke/issuer/aud/scope, current sender proof và downstream authz policy.

**7. Percentile p99 có thể cộng từ các stage không?**  
Không. p99 các stages không cộng tuyến tính thành p99 total; đo total trên request population.

**8. Tại sao không lấy trung bình p99 của pods?**  
Vì percentiles không có phép aggregate theo average, traffic/distributions giữa pods khác nhau. Cần gộp histogram buckets đúng.

**9. `histogram_quantile` với classic histogram giữ nhãn nào?**  
Giữ `le` khi `sum by(...)`, ví dụ `sum by(le,route_tier)(rate(..._bucket[5m]))`.

**10. Trong Prometheus, latency histogram thường dùng đơn vị gì?**  
Seconds. 0,05 s = 50 ms; verify exported metric và không nhầm với application logs.

**11. `_sum/_count` tính được gì?**  
Mean duration trên cùng population/window; không suy p95/p99 chính xác chỉ từ sum/count.

**12. Muốn biết 99% operations ≤50ms, đo bằng gì?**  
Nếu classic histogram có bucket `le="0.05"`, lấy rate của bucket đó chia rate `_count` cùng labels/window.

**13. Nếu bucket 50ms không tồn tại thì sao?**  
Không thể query threshold ratio chính xác bằng bucket đó. Cấu hình bucket đúng; no-data không được biến thành healthy.

**14. Vì sao p99 của 25 samples không đáng tin như p99 của 1 triệu samples?**  
Rất ít samples trong tail; percentile estimate có phương sai lớn. Kèm count, windows và traffic gates.

**15. Timeout có phải một latency observation không?**  
Có ở mức elapsed đến failure/deadline; nhưng là censored completion time, phải báo timeout rate riêng. Không loại khỏi all-outcome duration metric.

**16. Circuit breaker OPEN có thể làm p99 giảm nhưng hệ thống xấu đi?**  
Có. Fail-closed trả lỗi nhanh làm latency giảm, trong khi unavailable rate tăng và business success giảm.

**17. Vì sao không dùng raw access token làm metric label?**  
Đó là Bearer credential nhạy cảm, cardinality cao và có thể bị lộ qua telemetry; keyed HMAC digest vẫn không thích hợp làm public label.

**18. Có nên tag tenant ID lên mọi metric không?**  
Không. Arbitrary tenants gây series explosion và privacy issues; dùng bounded tiers/regions, restricted audit khi thật cần.

**19. Traces có thay được metric latency SLI không?**  
Không. Traces thường sampled, có thể bỏ rare p99; histograms đầy đủ phù hợp để đo SLI population, traces để tìm nguyên nhân.

**20. Pool wait cần đo riêng dù AS handler nhanh không?**  
Có. RS có thể mất hàng trăm ms chờ connection trước khi AS xử lý 10ms.

**21. Vì sao không dùng cache TTL 60s chỉ để giảm p99?**  
Nếu token revoked có thể vẫn được accept tới TTL, phá revocation SLO. TTL phải nằm trong verified security budget hoặc có guaranteed invalidation.

**22. Khi AS timeout và RS chưa có verified snapshot thì sao?**  
Fail closed; không fabricate active principal, dù latency SLO bị ảnh hưởng.

**23. L1→L2 hoặc L2→L1 cache promotion có được reset TTL?**  
Không. Absolute deadline phải được giữ; promotion không làm token sống lâu hơn verified validity.

**24. Tại sao AS attempts/request có thể `<1`?**  
Vì nhiều protected requests dùng cache hoặc chờ single-flight, không tự gửi AS HTTP attempt.

**25. Tại sao remote verification leaders và HTTP attempts không bằng nhau?**  
Retries có thể làm nhiều attempts cho một leader; circuit breaker/cancellations có thể không tạo HTTP attempt.

**26. Vì sao load test closed-loop có thể báo p99 đẹp giả?**  
Load generator dừng gửi request khi server chậm, bỏ qua arrivals đáng lẽ xuất hiện trong queue; gọi là coordinated omission theo workload assumptions.

**27. Khi rollout restart pods, latency có thể tăng vì đâu?**  
L1/L2 cache cold, TLS connection setup, AS call stampede, Redis/pool saturation. Dùng segmented cold/warm metrics và annotations.

**28. Khi authn p99 tăng nhưng AS handler p99 không tăng, xem gì?**  
Pool wait, client network/DNS/TLS, local cache contention, retries, authz policy và executor scheduling.

**29. Một metric tốt có chứng minh authentication an toàn?**  
Không. Phải có security tests/probes cho issuer/audience, scope, exp, revoke, sender proof và tenant/object policy.

**30. Quy tắc cốt lõi của Metric latency cho opaque token là gì?**  
**Đo đúng population, mốc thời gian và failures; tính percentile đúng từ distribution; tối ưu độ trễ mà không phá token validity, revocation và privacy constraints.**

## 53. Bài thực hành theo cấp độ

### 53.1. Lab A — Timer cho một request xác minh

Dùng Spring Boot + Micrometer `SimpleMeterRegistry`, implement `OpaqueLatencyMetrics`. Một fake verified principal qua `verifyOpaqueToken` phải record count=1, duration>0; test exception `KnownInactiveToken` vẫn count=1.

**Đầu ra:** Unit tests chứng minh `Timer.Sample` stopped exactly once và bounded `result` enums.

### 53.2. Lab B — Histograms và Prometheus exposition

Cấu hình `management.metrics.distribution.slo` cho 5, 10, 25, 50, 100, 250ms. Đăng ký Timers, sinh synthetic durations, scrape `/actuator/prometheus` và xác nhận `_bucket{le="0.05"}`, `_sum`, `_count`.

**Đầu ra:** Test histogram bucket contract và conversion milliseconds→seconds.

### 53.3. Lab C — PromQL p95/p99 aggregate qua pods

Tạo two synthetic histogram groups có volumes khác nhau; so `avg(per_pod_p99)` với `histogram_quantile(0.99,sum by(le)(rate(bucket)))`. Giải thích vì sao chỉ cách thứ hai ước lượng đúng global distribution.

**Đầu ra:** Recording/query rule dùng rate trước sum, giữ `le`.

### 53.4. Lab D — Độ trễ timeout được record

Fake AS trả HTTP 200 active=true trong 20ms, sau đó read timeout 500ms. Assert `as.attempt.duration{outcome=timeout}` có observation khoảng 500ms và `authn.duration{result=unavailable}` có duration đúng; không ghi 0/missing.

**Đầu ra:** Integration test all-outcome latency.

### 53.5. Lab E — Phân rã L1, L2 và remote

Tạo test cache L1 hit (1ms), L2 hit (5ms), remote leader (50ms), single-flight waiter (45ms). Verify Timer count/path và AS attempts tương ứng; **coalesced waiter không phải cache hit**.

**Đầu ra:** Bảng thời gian theo paths và counters hợp lý.

### 53.6. Lab F — Pool wait + retry amplification

Mock client pool chỉ một connection, tạo 10 concurrent cache misses. Đo pool wait, attempt duration, logical verification và AS attempts/leader; test overall deadline 200ms.

**Đầu ra:** p99 queue growth và no unbounded retry.

### 53.7. Lab G — Revocation SLO vs TTL

Benchmark TTL 0s, 2s, 5s, 60s với same token popularity. Đo p99 và AS calls, đồng thời revoke synthetic token T rồi poll toàn bộ RS. Loại mọi config không đạt revoke-to-last-deny SLO.

**Đầu ra:** Pareto table latency/AS capacity/revocation correctness.

### 53.8. Lab H — Fast failure gây latency illusion

Cho circuit breaker OPEN, fail-closed sau 1ms trên 80% traffic. So all-outcome p99, successful-only p99, unavailable rate và business success rate.

**Đầu ra:** Dashboard không kết luận “improved” khi success rate sụp.

### 53.9. Lab I — Low-cardinality labels

Tạo 100.000 synthetic token values, instrument metrics. Assert registry meter cardinality vẫn bounded theo enums; không dùng raw token, HMAC digest, arbitrary tenant IDs hoặc URI path làm labels.

**Đầu ra:** Cardinality security test và registry count budget.

### 53.10. Lab J — Censored timeout và histogram buckets

Tạo samples successful ở 10/20ms và timeout ở 500ms. So successful-only p99 với all-outcome p99, timeout ratio và threshold SLO ≤50ms; mô tả ý nghĩa censored sample.

**Đầu ra:** Report có denominators không bị lọc bỏ timeout.

### 53.11. Lab K — Cold start / open-loop load

Khởi động RS L1 trống, AS có rate limit, tạo open-loop synthetic arrivals. Đo warming, cache stampede, queue, 429, errors và p99 theo paths. So với closed-loop generator và nêu khác biệt.

**Đầu ra:** Load report có arrival model, sample counts và AS attempts.

### 53.12. Lab L — Dashboard & incident game day

Tạo dashboard authn p95/p99, AS HTTP attempt p99, pool wait, cache hits/misses, unavailable, `revoke_delay` và synthetic probe status. Mô phỏng AS timeout, Client secret rotation, Redis outage, revoked-token stale cache, rồi thực hiện runbook 17 bước.

**Đầu ra:** Dashboard + incident checklist chứng minh performance và security guardrails đồng thời.

## 54. Tài liệu tham khảo

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): AS trả trạng thái `active`, metadata, caller authentication và caching/privileged context.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer usage/error semantics `invalid_token`/`insufficient_scope`.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): AS/RS/Client, scopes, grant model.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation và propagation.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): audience/resource restrictions.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): khác biệt xác minh JWT/JWK với opaque access token.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700): hiện đại hóa bảo mật OAuth, sender constraints và rủi ro token leakage.
- [RFC 8705 — OAuth 2.0 Mutual-TLS](https://www.rfc-editor.org/rfc/rfc8705): certificate-bound access tokens và mTLS caller auth.
- [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449): sender proof, `jti` replay, per-request verification.
- [Micrometer Reference — Concepts](https://docs.micrometer.io/micrometer/reference/concepts.html): meters, timers, distribution statistics, histograms và naming.
- [Micrometer Reference — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): Timer recording và durations.
- [Micrometer Reference — Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html): percentile histograms và service-level objective buckets.
- [Spring Boot Reference — Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): MetricRegistry, Timers, distribution properties và exporters.
- [Spring Security Reference — Opaque Token Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): RS introspection và custom validation.
- [Prometheus Documentation — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/): classic histograms, summaries và aggregation caveats.
- [Prometheus Documentation — Querying Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `histogram_quantile`, `rate`, `clamp_min` và histogram querying.
- [Prometheus Documentation — Alerting Rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `for`, alert conditions và labels.
- [OpenTelemetry Documentation — Traces](https://opentelemetry.io/docs/concepts/signals/traces/): spans, trace linking và context propagation.
- [OpenTelemetry Documentation — Metrics](https://opentelemetry.io/docs/concepts/signals/metrics/): metric aggregation và telemetry signals.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): tránh ghi secrets/PII trong logs/traces.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): authz correctness/least privilege.

**Ghi chú thực thi:** Các metric names, SLO targets, cache TTL, Spring Boot/Micrometer configuration và Java snippets trong bài là **mô hình học thuật minh họa**, chưa phải kết quả benchmark hoặc code đã chạy trên repository. Cần đối chiếu exact versions và xác minh Prometheus exposition/naming/buckets trên hệ thống thật; audit privacy, security và load impact trước khi bật rộng.

## 55. Kết luận: Metric latency có ý nghĩa khi không làm sai lệch tính an toàn

Một chương trình quan sát **opaque OAuth 2.0 access token** đáng tin phải đồng thời bảo đảm:

1. **Đo đúng ranh giới:** từ request authentication tới verified outcome, tách cache L1/L2, logical verification, coalesced waiters, pool queues, HTTP attempts, retries và authorization policies.
2. **Giữ đầy đủ population:** active/inactive, denied, timeout, AS 429/5xx và cancellations đều được record theo boundary; không chỉ đếm successful AS calls.
3. **Tính distribution đúng:** Prometheus classic histograms với `rate` và `sum by(le,...)`, không average pod percentiles, không cộng p99 từng stage; threshold SLI có bucket đúng.
4. **Đặt SLO có ngữ cảnh:** p50/p95/p99, sample counts, availability và revoke-to-deny SLO theo route risk tier, không đánh giá cache miss qua overall hit-heavy p99.
5. **Tìm nguyên nhân qua instrumentation:** pool wait, AS handler, remote client, Redis, retries, cold start và region phân biệt rõ; traces sampled hỗ trợ tìm request tail.
6. **Bảo vệ đúng quyền:** cache hit nhanh không thay kiểm issuer, audience, scope, expiration, revocation, tenant/object ACL hoặc DPoP/mTLS sender proof; AS outage vẫn fail closed.
7. **Giữ dữ liệu riêng tư:** không log/tag raw Bearer token, RS Client secret, user/tenant IDs tùy ý hoặc full introspection response; giới hạn metric cardinality và bảo vệ endpoints.
8. **Test với fault injection:** AS timeout, caller HTTP 401, negative inactive, queue saturation, stale cache write, revoked token probe, cold-start và load generator open-loop.

**Một dashboard p99 đẹp chỉ có giá trị khi được đo trên tập request đúng, không bỏ sót lỗi và không được “mua” bằng việc chấp nhận opaque token sai audience, hết hạn hoặc đã bị thu hồi.**
