# Load test validation cho OAuth 2.0 opaque token: đo hiệu năng và chứng minh Resource Server vẫn xác thực an toàn dưới tải

**Load test validation** là quá trình đưa hệ thống vào những mức tải được kiểm soát, thu thập bằng chứng định lượng và đối chiếu với **tiêu chí hiệu năng, độ tin cậy và bảo mật đã xác định trước**. Với **OAuth 2.0 opaque access token**, bài toán quan trọng hơn “API chịu được bao nhiêu request/giây”: Resource Server (RS) còn phải xác minh token qua **Authorization Server (AS) token introspection theo RFC 7662**, có thể cache metadata, retry cuộc gọi mạng, giới hạn kết nối hoặc dùng circuit breaker. Một tối ưu giúp p99 đẹp lên nhưng cho phép token đã thu hồi tiếp tục truy cập dữ liệu **không được coi là vượt qua load test**.

Bài học này thuộc chương **Performance**, đề mục **Load test validation**, module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. Phạm vi của module là phân biệt opaque token với JWT, hiểu RS xác minh qua introspection, quản lý scope, audience, thời hạn, thu hồi, caching và khả năng chịu lỗi. Nội dung tập trung vào **thiết kế workload, thực hiện phép đo, xác định ngưỡng chấp nhận và kiểm tra invariants an ninh khi hệ thống chịu tải**.

> **Bất biến tối quan trọng:** **Không giảm kiểm tra `active`, issuer, audience, scope, expiration, tenant, sender proof hay ACL chỉ để đạt throughput.** Nếu AS timeout hoặc mất kết nối, token có trạng thái **unknown**; khi không có metadata đã xác minh và còn TTL hợp lệ theo chính sách, RS phải **fail closed**. Load test phải xác minh điều này bằng request âm và kiểm tra side effect, không chỉ nhìn status 200/401.

**Quy ước:** Các con số, endpoint, mã token, tên metric và đoạn script trong bài là **ví dụ cho môi trường thử nghiệm cô lập**; không phải SLO hoặc cấu hình mặc định của mọi công ty. Không dùng các công cụ tạo tải với hệ thống production hoặc AS của bên thứ ba khi chưa có sự phê duyệt, phạm vi và giới hạn tải cụ thể. Các ví dụ Spring Security/Micrometer/k6 có thể cần điều chỉnh theo phiên bản công cụ/BOM.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **load test**, **stress test**, **spike test**, **soak test**, **capacity test**, **resilience/fault-injection test** và **security correctness test**.
2. Mô hình hóa lượng request, tỷ lệ Bearer token hợp lệ/sai, số token duy nhất, cache hit ratio, retry và phân phối lifetime.
3. Ước lượng thông lượng introspection tới AS dựa trên miss rate và **retry amplification**, không đồng nhất API RPS với AS RPS.
4. Áp dụng **Little's Law** để phân tích số tác vụ đang chờ, connection pool và độ trễ.
5. Thiết kế tập **synthetic opaque tokens** có trạng thái, scope, audience, issuer, tenant và thời hạn được kiểm soát.
6. Viết kịch bản k6 có giới hạn tải, kiểm HTTP status, response time và tỷ lệ kết quả nghiệp vụ.
7. Đặt percentile/latency SLO cho cả API, authentication decision và AS introspection bằng phép đo có độ tin cậy.
8. Kiểm thử cache warm/cold, thundering herd, token spray, TTL/revocation, negative caching, multi-tenant isolation.
9. Kiểm AS timeout, HTTP 401 vì RS credential sai, `active:false`, 429/5xx, circuit breaker và retry mà **không fail-open**.
10. Kiểm mTLS/DPoP-bound token, token exchange/downstream, object-level ACL và hành động write có side effect.
11. Dùng Prometheus/Micrometer/trace để giải thích bottleneck, kiểm tra cardinality và ngăn rò token/PII.
12. Viết **báo cáo nghiệm thu PASS/FAIL/INCONCLUSIVE** với dữ liệu nền, ngưỡng, độ lệch, blocker và bằng chứng tái lập.

## 2. Load test validation không chỉ là benchmark một HTTP endpoint

Một **benchmark** thường trả lời: “Một request trong môi trường X mất bao lâu?” Load test validation phải trả lời nhiều câu hỏi hơn:

| Câu hỏi | Ví dụ phép đo/bằng chứng |
|---|---|
| Tải mục tiêu là bao nhiêu? | 600 requests/s trong 20 phút, có 2× burst |
| Cơ cấu token thế nào? | 80% hợp lệ, 10% inactive, 10% wrong audience/scope |
| Có bao nhiêu token duy nhất? | 5.000 token fixture, theo phân phối workload |
| AS phải chịu tải bao nhiêu? | Introspection attempts/s, cache misses, retry multiplier |
| RS có nhanh ổn định? | p50/p95/p99 end-to-end, error budget |
| AS có quá tải? | Queue depth, CPU, connection pool, HTTP 429/5xx, latency |
| Caching có đúng? | Hit ratio, TTL ≤ token exp, revocation freshness |
| Mất AS thì sao? | Unknown → no principal, safe failure, bounded retry |
| Nhiều tenant/RS cùng tải? | AS profile capacity, audience isolation, no cross-context cache |
| Có bị rò credential? | Không raw token trong metrics/logs/traces/error |
| Quyền có bị cấp sai khi tăng tải? | Zero cross-tenant reads, zero unauthorized writes |
| Sau test hệ thống có hồi phục? | Queue drains, breaker closes, no leaked connections/threads |

**Không dùng “p95 dưới 200 ms” làm điều kiện PASS duy nhất.** Một hệ thống có thể đạt latency thấp bằng cách trả 401 cho mọi request, cache kết quả sai, hoặc bỏ authorization; các kết quả đó đều **không đạt mục tiêu nghiệp vụ/bảo mật**.

## 3. Mô hình trust boundary của bài toán

```mermaid
flowchart LR
    G["Controlled load generator"] --> EDGE["API gateway / WAF"]
    EDGE --> RS["Resource Server / Spring Security"]
    RS --> C{"Trusted, fresh introspection cache?"}
    C -- "hit" --> POLICY["Issuer/audience/tenant/scope checks"]
    C -- "miss" --> CLIENT["Bounded HTTP introspection client"]
    CLIENT --> AS["Authorization Server /introspect"]
    AS --> CLIENT
    CLIENT --> POLICY
    POLICY --> ACL["Method security + object-level ACL"]
    ACL --> DB["Tenant-scoped database"]
    RS --> M["Metrics, logs, traces: sanitized"]
    AS --> M
    M --> DASH["SLO, security and load dashboard"]
```

**Chuỗi xác thực** trong một request được bảo vệ:

1. RS trích `Authorization: Bearer T` đúng RFC 6750; không tin `X-User`/`X-Role` do caller tự khai.
2. Xác định **trusted AS/RS profile** từ cấu hình được phép (không từ token string, query hay arbitrary issuer URL).
3. Tra cache introspection đã xác minh, đúng token/context và còn `TTL/exp`; hoặc gọi AS qua TLS và RS caller authentication.
4. Nhận response `active:true` hoặc `active:false` theo RFC 7662; lỗi mạng/protocol là **unknown**, không tự thành inactive.
5. Với active, kiểm `iss`/`aud`/`exp`/`tenant_id` hoặc equivalent AS–RS contract theo profile.
6. Ánh xạ `scope` thành authorities `SCOPE_...`; kiểm đúng action/method.
7. Với mTLS/DPoP, verify sender proof **của request hiện tại**.
8. Kiểm owner, membership, tenant state, row-level ACL trước khi trả dữ liệu/chạy write.
9. Phát metric outcome an toàn, không log token/secret.

**Load test phải quan sát cả request thành công lẫn lỗi đúng quy tắc**. Việc RS từ chối token sai là **success của kiểm soát bảo mật**, không nên tính thành service outage một cách mù quáng.

## 4. Opaque token khác JWT thế nào khi tạo tải?

| Khía cạnh | Opaque access token + introspection | JWT access token được validate cục bộ |
|---|---|---|
| Cách RS biết metadata | Gọi AS hoặc cache kết quả tin cậy | Verify signature/claims/JWKs theo profile |
| AS load trên mỗi request | Phụ thuộc cache hit/miss/retry | Thường không cần AS mỗi request |
| AS outage | Có thể làm token verification unknown | Có thể tiếp tục verify offline với keys tin cậy |
| Thu hồi | AS response/caching freshness quyết định lag | Cần cơ chế state/invalidation nếu muốn revoke sớm |
| Độ trễ xác thực | Cache lookup hoặc outbound network | Cryptographic verification/claims |
| Failure mode chính | Pool, connect, TLS, AS read, 401 RS credential, 429/5xx | Keys/JWK retrieval, signature/claim parsing, clock skew |
| Load test trọng tâm | RS **và AS** + cache, safety under outage | RS crypto/JWKS and claim validation path |

**Không kết luận opaque token “chậm hơn JWT trong mọi trường hợp”** chỉ từ một thử nghiệm không tương đương. Token sizes, cache policies, JWK caching, network placement, verification algorithm, CPU và workloads khác nhau. Nếu so sánh, kiểm soát tất cả biến và **cùng một security requirement**, đặc biệt revoke freshness.

## 5. Phân loại các bài test trước khi chọn công cụ

| Loại | Đường tải | Điều cần xác minh |
|---|---|---|
| **Smoke** | Rất nhỏ, ít requests | Setup fixture/metric/HTTP contract hoạt động |
| **Baseline** | Tải thấp ổn định | p50/p95/p99, remote AS QPS, tỉ lệ các outcomes |
| **Load** | Tải mục tiêu thường ngày, giữ ổn định | SLO và correctness dưới business workload |
| **Capacity** | Nhiều nấc tải cho đến target headroom | Throughput plateau, bottleneck, saturation point |
| **Stress** | Cao hơn giới hạn thiết kế có kiểm soát | Bounded degradation, không fail-open, phục hồi |
| **Spike** | Burst tăng/giảm đột ngột | Pool queue, autoscale, cache stampede |
| **Soak/endurance** | Tải ổn định kéo dài | Leak connections/memory, GC, token rotation/expiry |
| **Chaos/fault** | AS timeout/5xx/401, region outage | Circuit/timeout/fail-closed |
| **Security load** | Invalid-token spray, cross-audience, wrong tenant | Rate limit, no token oracle/credential leaks |
| **Revocation freshness** | Revoke token trong lúc có traffic | Thời gian mọi RS chặn, TTL/invalidation correctness |
| **Upgrade regression** | Chạy cùng workload trước/sau thay đổi | SLO/authorization/metrics không thoái lui |

**Tính an toàn thử tải:** Test `stress`/`spike`/token-spray chỉ trong hệ thống cô lập hoặc phạm vi được cho phép; đặt hard caps cho request rate, VUs, duration, AS outbound calls và dữ liệu. Không coi k6 script là giấy phép tải lớn vào production/third-party AS.

## 6. Mô hình workload: không chỉ một token gửi lặp lại

Một bài test gửi mãi **một valid token** rất có thể chỉ đo cache hit. Trong khi production có nhiều khách hàng, user, client credentials và token có lifetime phân phối khác nhau.

### Các chiều quan trọng

- **Token diversity:** số access tokens duy nhất trong một cửa sổ.
- **Token reuse distribution:** một vài “hot tokens” hay phân phối đều/có đuôi dài.
- **Active ratio:** valid, expired, revoked, nonexistent, malformed, wrong audience.
- **Scope:** read-only, write-only, thiếu scope, privileged operations.
- **Tenant/resource:** shared API audience, tenant-specific audience, multiple RS.
- **Actor:** human-delegated token, BFF, M2M client credentials, token exchange.
- **Expiry:** token gần hết hạn, hết hạn trong test, không có exp khi profile cho phép.
- **Revocation:** sự kiện thu hồi trong lúc tải đang chạy.
- **Sender constraint:** bearer-only, mTLS-bound, DPoP-bound nếu deploy.
- **Route:** protected GET/list/detail, POST write, public routes, admin endpoints.
- **Retryability:** idempotent GET so với POST có side effect/idempotency key.
- **Client locality:** vùng địa lý/network hops ảnh hưởng TLS/RTT.

### Ví dụ workload phối hợp giả định

| Nhóm | Tỷ lệ requests | Token context | Expected |
|---|---:|---|---|
| Valid reads | 60% | Token hợp lệ, scope read, own resource | 200 / dữ liệu đúng ACL |
| Valid writes | 10% | Token write, idempotency key/test DB | 2xx / đúng một effect |
| Invalid or inactive | 10% | Random/revoked/expired token | 401 generic |
| Wrong audience/tenant | 10% | Token khác RS/tenant | Deny, no data |
| Valid but missing scope/ACL | 10% | Token active, không có permission | 403/404 theo contract |

**Các tỷ lệ trên chỉ để trình bày**, phải dựa vào traffic thực đã được ẩn danh và bảo đảm không sao chép token/PII production. Một synthetic fixture muốn test caching phải có **nhiều token được AS stub biết**, không cứ dùng `"valid-token"` cho mọi request rồi claim 99% cache hit là đại diện thực tế.

## 7. Tách hit, miss và “unique token cardinality”

Một phép đo cache hit ratio:

\[
H = \frac{N_{\text{verified cache hits}}}{N_{\text{cache lookups}}}
\]

với **một lookup** được định nghĩa rõ tại RS. Số token duy nhất không trực tiếp bằng số misses khi có TTL, eviction, invalidation, multi-RS hoặc local caches.

### Hai workload khác nhau dù RPS giống nhau

**A — Hot-token workload:**

```text
800 HTTP requests/s
20 distinct opaque tokens
Long enough positive cache TTL
Likely: very high cache hit ratio, few AS calls
```

**B — High-cardinality workload:**

```text
800 HTTP requests/s
800 new opaque tokens/s
No previous cache entries
Likely: many AS calls and cache churn
```

Cả hai đều “800 RPS”, nhưng workload B tác động mạnh lên AS/database, memory, network, rate limiter và negative-cache risk. Vì thế **đặt workload profile trước khi báo cáo QPS/SLO**.

### Hit ratio phải ghi nhận đúng bảo mật

Cache hit chỉ được tính là **verified** nếu entry thuộc AS/RS/audience/tenant/policy context được phép, còn TTL và không vượt `exp`. **Hit vào entry sai context không phải optimization success mà là security bug**.

## 8. Mô hình AS QPS và retry amplification

Một ước lượng sơ bộ:

\[
\lambda_{\text{AS attempts}}
\approx
\lambda_{\text{API requests}}
\times k
\times (1-H)
\times A
\]

trong đó:

- \(\lambda_{\text{API requests}}\): requests/s đến RS trong window.
- \(k\): số logical token verifications trung bình mỗi request (**có thể nhỏ hơn 1** nếu nhiều public routes hoặc lớn hơn 1 nếu nhiều verifications).
- \(H\): cache hit ratio trên logical verifications.
- \(A\): **remote attempts bình quân trên một miss cần remote validation** (bao gồm retries/hedging nếu có).

### Ví dụ

```text
API rate                          800 requests/s
Average logical checks/request     1.1
Verified cache hit ratio            90% = 0.90
Remote attempts per cache miss     1.15
```

\[
\lambda_{\text{AS attempts}}
\approx 800 \times 1.1 \times 0.10 \times 1.15
=101.2 \text{ attempts/s}
\]

Nếu AS average observed remote duration là 80 ms = 0,08 s, số attempts **đang phục vụ hoặc chờ trong boundary được đo** xấp xỉ:

\[
L \approx 101.2 \times 0.08 = 8.096
\]

**Đây là mô hình ước lượng**, không bảo đảm pool size=9 là đủ. Concurrency spikes, p99 latency, connection reuse, DNS/TLS, retry burst, pool wait, multi-RS aggregation và AS capacity phải được đo thật.

### Kiểm chứng mô hình

So sánh predicted AS attempts/s với **remote-attempt counter** của HTTP client và **AS inbound introspection requests/s**. Nếu lệch lớn, xem:

- Logical checks/request đếm nhầm.
- Cache hit/miss ở trước/sau validator khác nhau.
- Retry stacking ở client/mesh/gateway.
- Singleflight coalescing nhiều misses thành một outbound attempt.
- Multi-RS, shared cache, token issuance/refresh request lẫn với introspection.
- Circuit/bulkhead ngăn outbound nhưng logical failure vẫn tăng.

Không ép số thực khớp công thức bằng cách xóa các kết quả lỗi; phải giải thích sai lệch.

## 9. Little's Law để hiểu concurrency và nghẽn

Với hệ thống ổn định và cùng một ranh giới đo, **Little's Law**:

\[
L = \lambda W
\]

- \(L\): số công việc đang ở trong subsystem bình quân.
- \(\lambda\): throughput bình quân hoàn thành/giây.
- \(W\): thời gian công việc nằm trong subsystem bình quân (giây).

Ví dụ 200 introspection attempts/s × 0,1 s ≈ 20 attempts concurrently in-flight. Nếu AS latency tăng lên 0,5 s khi λ giữ nguyên, cần khoảng 100 in-flight slots — trong khi RS pool/bulkhead có thể giới hạn 40 → **queueing, pool timeout, backpressure hoặc rejection**.

### Cạm bẫy

- Không sử dụng p99 thay mean `W` trong công thức rồi gọi kết quả là mean concurrency.
- Phân biệt **in-flight network calls** với **logical requests** đang chờ pool.
- Little's Law giả định arrival/completion observation ổn định; giai đoạn spike/transient có thể khác.
- Cần đo `pool.acquire.duration`, `pool.pending`, `HTTP in-flight` và `AS service time` để hiểu bottleneck.
- Queue không giới hạn không phải cách tăng capacity; nó làm tăng latency và memory risk.
- AS và RS có pool/threads khác nhau; tăng client pool có thể đẩy overload sang AS.

**Mục đích mô hình:** đưa ra giả thuyết và thiết kế metric, **không dùng để thay load test và fault injection**.

## 10. Xây dựng test environment không làm tổn hại production

**Ưu tiên:** Một môi trường cô lập có RS, AS test/stub, gateway, metrics, database với synthetic dữ liệu; tốt hơn nếu gần production về TLS, pool, version JVM, AS datastore, topology.

### Trước khi tạo tải

1. Chỉ định **owner, phạm vi, ngày thực hiện và hạ tầng được phép**.
2. Đảm bảo AS stub/real test AS có credential và users **chỉ dùng trong test**, không nối tới tenant production.
3. Đặt hard caps cho VUs, requests/s, duration, token issuance/s, remote AS QPS và egress.
4. Có kill switch/stop condition: error spike, CPU/DB saturation, unexpected outbound host, PII leak.
5. Tách test database, queue, email/payment gateways; sử dụng idempotent operations hoặc rollback fixture phù hợp.
6. Pin versions/container/resource limits/network path, ghi lại `git SHA`/config revision **trong báo cáo**, không phải truy cập repo ngoài phạm vi nhiệm vụ này.
7. Đồng bộ Clock/NTP để đo revoke lag; dùng **monotonic elapsed time** cho latency.
8. Bảo vệ metrics/logs: không lưu Bearer, AS Basic secret, refresh token, email, tenant IDs thô.
9. Warm-up JVM, JIT, DB pools và AS caches **có chủ đích**, đồng thời chạy cold-start scenario riêng.
10. Có baseline trước thay đổi và rollback kế hoạch nếu test fail.

**Không thử tải AS của bên thứ ba** chỉ vì URL của nó public. Một bài load test hợp lệ phải nằm trong boundary được cho phép và không gây gián đoạn dịch vụ cho người khác.

## 11. Synthetic AS contract: kiểm soát chính xác kết quả

Để tạo test cases deterministic, một AS stub nên biết trước các synthetic opaque tokens, ví dụ:

| Synthetic token key | `active` | Metadata | Mục tiêu |
|---|---|---|---|
| `t-a-read-001` | true | `aud=orders-api`, `scope=orders:read`, tenant A | Success read |
| `t-a-write-001` | true | `aud=orders-api`, `scope=orders:write`, tenant A | Success write |
| `t-b-read-001` | true | `aud=orders-api`, tenant B, read | Tenant isolation |
| `t-billing-001` | true | `aud=billing-api` | Wrong audience at Orders |
| `t-revoked-001` | false | **Không metadata** | Revocation/inactive |
| `t-expired-001` | false hoặc profile-specific expired | Contract-dependent | Expiry behavior |
| `t-unknown-001` | false | Không tồn tại | Invalid-token spray |
| `t-near-exp-001` | true trước event | `exp` gần hạn | TTL boundary |
| `t-m2m-001` | true | `client_id` machine, no user sub as allowed | Workload authorization |
| `t-mtls-001` | true | `cnf` certificate binding | Sender proof |

**Đây là chỉ số nhận diện fixture, không phải bearer credentials production.** Một stub có thể chọn reply theo token, nhưng phải mô phỏng **AS authentication của RS introspection caller**, `Content-Type` form, `active` kiểu boolean và trust policy theo kịch bản. Khi cần đo performance DB/AS thật, stub có thể quá nhanh/quá ít tài nguyên nên chỉ chứng minh RS filter/cache/HTTP client, **không chứng minh capacity của real AS**.

### Contract quan trọng từ RFC 7662

- AS introspection response `active:false` có thể đại diện token inactive, nonexistent hoặc không được phép introspect; không kèm reason/PII chi tiết.
- `active:true` **không tự cho quyền** tại mọi RS. RS còn kiểm resource audience, scope, expiry, tenant, sender binding theo profile.
- AS HTTP **401 cho RS credential sai** là lỗi caller của introspection; không suy access token user expired.
- Network timeout/5xx/malformed response không phải `active:false` có bằng chứng.

## 12. Telemetry bắt buộc trước khi chạy tải

| Lớp | Metric/nhật ký tối thiểu | Lý do |
|---|---|---|
| **Load generator** | Offered iterations/s, achieved iterations/s, VUs, dropped iterations, status counts | Kiểm generator thực sự đạt offered load |
| **Gateway** | Request rate, timeouts/504, upstream latency, connection rejects | Không bỏ qua bottleneck trước RS |
| **RS HTTP** | Route-template requests, status, p50/p95/p99, in-flight, CPU/GC | User-facing performance |
| **RS authentication** | Logical verification outcome, cache hit/miss, authn duration | Phân biệt valid denials vs outages |
| **RS→AS HTTP** | Remote attempts/s, per-stage timeout, latency, 401/429/5xx, retries | AS dependency cost |
| **Cache** | Eviction, TTL, stampede/singleflight, max entries | Tải AS & revocation window |
| **Circuit/bulkhead/pool** | Open/reject, in-flight, pending, acquire duration | Vì sao không còn remote attempts |
| **AS HTTP** | Introspection requests/s, p95/p99, status 200/401/429/5xx | Capacity thực của AS |
| **AS datastore** | Lookup latency, CPU, DB/QPS, lock/IO, pool | Bottleneck AS |
| **Security** | Wrong audience/tenant, revocation-to-deny, denied writes | Correctness dưới tải |
| **Observability** | Exporter/scrape health, cardinality, data gaps | Bằng chứng không bị mù |

**Labels có whitelist:** `rs`, `as_profile`, `region`, `outcome`, `cache_result`, `timeout_stage`, `route_template`. Không dùng `raw_token`, `sub`, email, full URL, arbitrary tenant ID, `request_id` hoặc trace ID làm metric tags. Trace ID có thể dùng trong restricted spans/exemplars theo policy, **không** trở thành public permission bypass.

## 13. Độ trễ nào được tính cho SLO?

Phải định nghĩa rõ **điểm bắt đầu/kết thúc**:

| Latency | Bắt đầu | Kết thúc | Bao gồm |
|---|---|---|---|
| RS user-facing latency | Gateway/RS nhận request | Response hoàn chỉnh | Authn, domain, serialization, queue |
| Authn logical latency | RS bắt đầu verify token | Verified result hoặc fail closed | Cache, AS, retry, policy checks |
| Remote introspection attempt | Bắt đầu outbound attempt | Complete response/error | Pool/connect/read theo measured boundary |
| AS processing latency | AS nhận request | AS tạo response | AS business/DB lookup |
| Cache lookup latency | Tra cache | Hit/miss result | Lookup/de/serialization |
| Revocation enforcement lag | AS revoke event | Tất cả RS từ chối token | Propagation, cache invalidation |

**Không so p95 của AS processing (chỉ server time) với p95 của RS authn logical (gồm pool/network)** rồi kết luận sai. Một `p95=90ms` có thể tốt trong cache-hot và rất xấu trong cache-cold; báo cáo phải có **workload mix, cache ratio và measured boundary**.

### Percentiles khác trung bình

- p50 = median; p95/p99 cho biết **đuôi phân phối**, không phải “95% requests mất đúng p95”.
- Nếu nhiều pods, aggregate histogram buckets trước khi dùng `histogram_quantile`; **không lấy trung bình p95 của pods**.
- Timer thường record durations cả failures; nếu chỉ đo success, p99 có thể đẹp giả khi timeouts bị bỏ.
- Nếu load generator phát traffic quá nhanh và dropped iterations, achieved throughput có thể thấp hơn offered throughput; một percentile đẹp khi không đạt target load **không phải PASS**.

## 14. Thiết lập acceptance criteria trước khi tạo tải

Nếu đội chỉ tìm ngưỡng sau khi đã xem dashboard, có nguy cơ “định nghĩa lại PASS” cho phù hợp kết quả. Một **test contract** nên được xác nhận trước:

| Tiêu chí | Ví dụ mục tiêu minh họa | Quy tắc đánh giá |
|---|---|---|
| Offered load | 600 RPS trong 20 phút | Rate generator phải thực sự phát gần mục tiêu |
| Achieved throughput | ≥590 RPS khi workload ổn định | Dropped iterations/connection errors không làm đẹp p95 |
| Valid read success | ≥99,9% (theo domain fixture) | Chỉ request **hợp lệ và được phép** |
| p95 protected GET | ≤250 ms trong baseline test topology | Tính cả authn/ACL ở response boundary |
| p99 protected GET | ≤550 ms | Theo cửa sổ và sample size đã thỏa thuận |
| Authn logical p95 | ≤120 ms | Gồm cache miss/AS theo workload mix |
| RS→AS attempts/s | Theo capacity envelope | Không vượt AS allowed QPS |
| Unexpected authorization allow | **0** | Zero tolerance cho cross-tenant/scope/expired |
| Unauthorized write side effects | **0** | Kiểm DB/queue/payment sink |
| Revoke-to-deny lag | ≤SLO đã phê duyệt | Không “tự động PASS” vì TTL còn dài |
| AS timeout fail-open | **0** | Không tạo principal nếu unverified |
| Raw token/RS secret leak | **0** | Test canaries trong output/metrics/logs |
| Recovery after spike | Trong recovery budget riêng | Queue, breaker, pool, latency về baseline |

**Đây chỉ là bảng minh họa**, không phải thông số của module hoặc tổ chức. Một bài test thực tế phải định nghĩa **load profile, sample window, exclusion rules, environment limits, pass/fail threshold, confidence, security owner** và stop conditions. Đặc biệt “zero authorization bypass” là **assertion thông qua tập test âm**, không thể suy ra từ “không có lỗi” trong metrics aggregate.

### Phân loại kết quả

- **PASS:** Tải được tạo đạt thiết kế; SLO kỹ thuật và invariants an ninh đều đạt với dữ liệu đo đầy đủ.
- **FAIL:** Ít nhất một tiêu chí cứng không đạt, có bằng chứng đáng tin.
- **INCONCLUSIVE:** Không đủ dữ liệu: generator saturation, sample ít, metrics mất, AS stub không giống production ở mục tiêu đã tuyên bố, fixture sai, network bị bên ngoài thay đổi.
- **ABORTED:** Dừng có chủ đích do safety stop, sự cố ngoài phạm vi hoặc nguy cơ ảnh hưởng hệ thống khác; không ép thành PASS/FAIL về hiệu năng.

## 15. Chọn công cụ: k6, Gatling, JMeter và Spring test có vai trò khác nhau

| Công cụ/lớp | Phù hợp | Không tự chứng minh |
|---|---|---|
| **k6** | Offered RPS, VUs, scenarios, thresholds, HTTP status/latency | AS token validity/caching correctness nếu thiếu fixtures |
| **Gatling** | Luồng người dùng, concurrency, protocol simulations, reports | Authorization safety trừ khi assert cẩn thận |
| **JMeter** | HTTP workflows và plugin ecosystem | Throughput nếu generator bottleneck và thiếu monitoring |
| **Spring MockMvc** | Filter/authorization integration nhanh | Network/TLS/AS capacity, realistic latency |
| **WireMock/MockWebServer/AS test server** | HTTP introspection contract, response delays/faults | DB/AS thật chịu được bao nhiêu tải |
| **Testcontainers** | Ghép nhiều dependency trong integration environment | Độ tương đương cloud infra autoscale/region |
| **Micrometer/Prometheus/Grafana** | Metrics/latency histograms, cảnh báo và dashboards | Correctness nếu event labels/counts sai |
| **OpenTelemetry/APM** | Trace bottlenecks, pool/network stages | Không tự thay data redaction và authn policy |
| **CPU/JFR/profiler** | Hot paths, allocation, GC/thread contention | Không thay test end-to-end qua network/AS |

**Không chọn công cụ dựa trên độ nổi tiếng.** Chọn theo câu hỏi cần chứng minh. Nếu mục tiêu là **quyền sai audience bị chặn**, một raw Bearer + AS HTTP stub test có thể quan trọng hơn 100.000 RPS traffic “valid token cache hit” không có ca âm.

## 16. Thiết kế k6 script có giới hạn an toàn

Dưới đây là một script **minh họa dùng các endpoint và tokens tổng hợp**. Có ba nguyên tắc:

1. **Hard cap**: chỉ cho chạy với loopback hoặc một hostname `.test` được chỉ định; cần phê duyệt nếu mở ra môi trường khác.
2. **Contract assertions**: so sánh status **theo loại test case**, không cho mọi 2xx là PASS.
3. **Không in credential**: script có synthetic token IDs trùng với AS stub fixture, tuyệt đối không copy production token.

### Profile k6 giả định

```text
Duration:            30 seconds
Offered rate:        20 iterations/second
Preallocated VUs:    10
Maximum VUs:         40
Target:              local isolated RS / AS stub
Mix:                 valid-read, wrong audience, inactive, missing scope
Expected outcomes:   200, 401, 403 according to test contract
```

Đây là **test nhỏ để minh họa cách viết**, chưa đủ kết luận capacity. Load campaign thật phải nâng các mức từ baseline, xác minh generator capacity và theo dõi AS QPS. Không dùng `Math.random()` không kiểm soát nếu yêu cầu tái lập tỷ lệ traffic; có thể chọn fixture theo iteration number.

## 17. k6 script mẫu: valid và invalid token đều được assert

```javascript
import http from 'k6/http';
import { check } from 'k6';
import { Rate } from 'k6/metrics';
import exec from 'k6/execution';

// Only local/test endpoints are accepted by this example.
// Use your organization's explicit allowlist for any other environment.
const BASE_URL = __ENV.BASE_URL || 'http://127.0.0.1:8080';
const safeTarget =
  /^http:\/\/(127\.0\.0\.1|localhost)(:\d+)?$/.test(BASE_URL) ||
  /^https:\/\/[a-z0-9.-]+\.test$/.test(BASE_URL);

if (!safeTarget) {
  throw new Error('Load target is not in the approved test allowlist');
}

const authorizationContract = new Rate('authorization_contract_pass');

export const options = {
  scenarios: {
    mixed_authn: {
      executor: 'constant-arrival-rate',
      rate: 20,
      timeUnit: '1s',
      duration: '30s',
      preAllocatedVUs: 10,
      maxVUs: 40
    }
  },
  thresholds: {
    authorization_contract_pass: ['rate>0.995'],
    dropped_iterations: ['count==0'],
    'http_req_duration{test_case:valid_read}': ['p(95)<350']
  }
};

const cases = [
  {
    label: 'valid_read',
    token: 't-a-read-001',
    path: '/api/tenants/tenant-a/orders/fixture-a-42',
    expectedStatus: 200
  },
  {
    label: 'wrong_audience',
    token: 't-billing-001',
    path: '/api/tenants/tenant-a/orders/fixture-a-42',
    expectedStatus: 401
  },
  {
    label: 'inactive',
    token: 't-revoked-001',
    path: '/api/tenants/tenant-a/orders/fixture-a-42',
    expectedStatus: 401
  },
  {
    label: 'insufficient_scope',
    token: 't-a-write-001',
    path: '/api/tenants/tenant-a/orders/fixture-a-42',
    expectedStatus: 403
  }
];

export default function () {
  const i = exec.scenario.iterationInTest % cases.length;
  const fixture = cases[i];

  const response = http.get(BASE_URL + fixture.path, {
    headers: {
      Authorization: 'Bearer ' + fixture.token
    },
    tags: {
      test_case: fixture.label
    },
    timeout: '3s'
  });

  const matched = check(response, {
    'status follows authorization contract': (r) =>
      r.status === fixture.expectedStatus,
    'raw fixture token is not reflected in response': (r) =>
      !String(r.body || '').includes(fixture.token),
    'challenge never reflects raw token': (r) =>
      !String(r.headers['Www-Authenticate'] || '').includes(fixture.token)
  });

  authorizationContract.add(matched, {
    test_case: fixture.label
  });
}
```

### Những gì script thực sự kiểm được

- Mỗi iteration chọn một case với **expected status** riêng và giá trị token chỉ là fixture.
- Không dùng `expectedStatus=200` cho token revoked/khác audience.
- `authorization_contract_pass` kiểm ba điều kiện HTTP cơ bản; **chưa** kiểm body data tenant khác, owner ACL, DB writes hoặc introspection cache.
- `dropped_iterations` giúp phát hiện generator không đạt offered rate.
- `http_req_duration{test_case:valid_read}` chỉ tính latency của case valid; **không tự đo p95 của mọi requests**.
- k6 `check` trả boolean chung cho ba checks, nhưng phải đọc **per-check failure details** để biết nguyên nhân.
- Tên k6 `Www-Authenticate` trong map headers tùy cách header casing của phiên bản; test harness nên normalize header keys nếu thực tế khác; **không dùng absence của một key do casing sai làm bằng chứng không rò token**.
- `BASE_URL` cố tình chỉ cho loopback hoặc test domains. Nếu test trong container/test network có hostname khác, sửa **allowlist explicit**, không tắt guard tùy tiện.
- Fake AS phải được cấu hình để token fixture có đúng trạng thái và ACL; nếu không, script không đại diện cho một OAuth integration test hợp lệ.

### Cẩn thận với k6 `http_req_failed`

Trong workload có **401/403 được kỳ vọng**, `http_req_failed` có thể coi một số 4xx là failures tùy expected response callback/cấu hình. **Không diễn giải thẳng 30% HTTP 4xx trong script trên là 30% hệ thống lỗi**. Dùng **custom authorization outcome check** và tách valid-request SLO; khi cần, cấu hình `http.setResponseCallback(http.expectedStatuses(...))` theo profile với hiểu rõ rằng accepted 401 cho ca âm **không được che 401 bất thường ở valid case**.

## 18. Tách k6 traffic generator khỏi OAuth token issuance

Một lỗi load-test phổ biến: mỗi iteration lại gọi authorization-code/refresh/token endpoint để tạo access token. Khi ấy test vô tình đo **AS issuance capacity**, không còn chỉ đo RS introspection.

### Hai campaign riêng

**Campaign A — RS validation path:**

- Pre-provision một tập synthetic tokens trong test AS.
- Gọi protected API với token reuse/uniqueness phân phối đã xác định.
- AS calls chỉ do introspection/cache misses.
- Đo RS authentication latency, cache, AS introspection attempts.

**Campaign B — End-to-end OAuth lifecycle:**

- Mô phỏng client login/token issuance/refresh theo các grant flows được phép.
- Bao gồm consent/PKCE, token endpoint, session lifetime và refresh rotation.
- Đo AS issuance + introspection + RS request tổng thể.
- Cần thiết kế riêng để tránh tạo vô số refresh tokens/sessions, quota exhaustion.

**Không bao giờ gửi username/password thật** để chạy grant mô phỏng trên production. Dùng test users/synthetic secrets, không log token endpoint response. Nếu cần so sánh JWT vs opaque, tách issuance costs và validation costs, ghi rõ tập công việc nào được bao gồm.

## 19. Thiết kế AS stub có thể tái tạo latency và lỗi

Một AS stub tốt không chỉ `switch(token) -> active=true`. Nó cần:

- Client authentication cho RS introspection caller, TLS/URI contract theo mức test.
- Registry synthetic tokens và metadata `scope`, `aud`, `iss`, `sub`/`client_id`, `exp`, `tenant_id` theo profile.
- Hỗ trợ `active:false` với response tối giản.
- Fault profiles: response delay, partial body, HTTP 401 AS client, 429, 500/503, malformed JSON, connection close, timeout.
- Đo inbound requests/s và queue/latency.
- Cho phép **revoke synthetic token giữa campaign** và emit invalidation event nếu architecture dùng.
- Tạo token có expiry dựa trên test Clock, không hardcode ngày có thể trở thành quá khứ.
- Phân biệt issuer/resource profiles để test token A không được introspect tùy ý ở AS B.
- Chặn/giới hạn token enumeration traffic theo test scope.
- Không trả PII/real client secrets ở diagnostic APIs.

### AS test HTTP response hợp lệ

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"active":true,"scope":"orders:read","aud":["orders-api"],"exp":1956528000}
```

`exp` ở đây **chỉ là giá trị minh họa**; production-like test nên sinh timestamp từ fixed Clock tương lai của fixture. Nếu profile yêu cầu `iss`/`tenant_id`, stub phải trả và validator kiểm; response trên không tự đầy đủ cho mọi RS.

### Khi nào stub không đủ?

Stub thường có performance khác AS thật: không có HSM/crypto, database lookup/token index, rate limiting, replication hoặc multi-tenant policy đầy đủ. Nó thích hợp đo **RS transport/filter/caching correctness**, nhưng không được dùng một mình để tuyên bố AS thật chịu 50.000 introspection RPS.

## 20. Chạy với AS thật trong môi trường được phép

Một load test đánh giá capacity tổng thể phải dùng **test AS topology tương đương** mức cần chứng minh:

1. Cùng AS implementation/version, nhưng **không dùng credential production**.
2. Token lookup/index/data volume có cấu trúc tương tự production.
3. Đúng TLS termination, connection pools, AS client authentication và rate limit profiles.
4. Đúng AS DB/sharding/replication/cache topology.
5. Có synthetic user/clients/tenants đủ đa dạng và giới hạn tài nguyên.
6. Có AS admin metrics, p95/p99 lookup, CPU/GC/pool, throttling.
7. Nếu AS shared cho nhiều RS, mô phỏng **tổng** tải chứ không một RS riêng.
8. Có observability để xác nhận AS requests/s tương ứng RS remote attempts/s.
9. Fault injection kiểm AS outage và trạng thái revoke consistency.
10. Có báo cáo giới hạn sai khác giữa staging và production.

**Bằng chứng năng lực chỉ có ý nghĩa trong envelope của test.** Một test AS standalone trên máy nhiều CPU không chứng minh một AS đa tenant ở region xa với DB production đã có cùng capacity.

## 21. Cache-warm, cache-cold và cache-transition phải test riêng

| Trạng thái | Cách tạo | Điều cần đo |
|---|---|---|
| **Warm cache** | Truy cập synthetic token set nhiều lần trước phase đo | Hit ratio, fast authn latency |
| **Cold cache** | Start test cache trống, token fixture chưa vào RS | AS QPS surge, miss latency, pool saturation |
| **Expired entries** | Advance fake Clock/TTL hoặc chờ bounded duration | Cache expired handling và re-introspection |
| **Evicted entries** | Controlled capacity pressure, bounded token set | Eviction/cold re-load |
| **Revoked entries** | AS revoke + invalidation theo policy | Revoke-to-deny time |
| **Policy revision changed** | Bump audience/tenant/issuer validator revision | Old cache không bypass new policy |
| **AS unavailable** | Stub timeout trong khi cache có/không | Fail-closed/no stale extension |
| **Concurrent same-token miss** | N requests cùng T lúc expiry | Singleflight/cache stampede |

### Báo cáo riêng

Một số kiểu báo cáo đáng tin:

```text
Warm:
  RPS / p95 / AS attempts/s / hit% / security outcomes

Cold:
  RPS / p95 / AS attempts/s / pool pending / retry amplification

Transition:
  p95 over time / cache expiries / AS load / breaker state
```

**Không lấy trung bình warm và cold một cách tùy tiện** rồi gọi đó là SLO nếu production có cold-start bursts. Với auto-scaling/rolling deploy, cold caches có thể xuất hiện liên tục trong vận hành.

## 22. Test token expiry dưới tải bằng Clock và boundary cases

Một test phải chứng minh token **không được phép truy cập sau khi hết hạn**, kể cả khi AS/RS chịu tải và cache entry đang tồn tại.

### Timeline với synthetic token

```text
test Clock = 12:00:00
token exp = 12:00:20
cache max TTL = 60s (configuration ceiling only)
RS caches verified token at 12:00:05

At 12:00:19: still before exp; authorization may succeed
At 12:00:20: must not accept token after exp per contract
At 12:00:21: deny even if cache entry has not reached its general 60s TTL
```

**Effective cache TTL** phải là min của configured positive TTL, thời gian đến `exp` và các policy/version deadlines liên quan. Nếu có bounded clock skew/leeway hợp lệ, test theo chính sách đó và RFC/security profile; không tự cho thêm một phút chỉ để giảm 401 khi AS chậm.

### Cần kiểm

- `exp` epoch seconds vs Java milliseconds conversion.
- Border case đúng thời điểm exp.
- TTL rounding và scheduler granularity.
- Clock monotonic cho duration khác wall clock cho expiration.
- Cache stampede khi hàng loạt tokens hết hạn cùng lúc.
- AS replica consistency và expiration evaluation.
- Retry sau token expired không được tạo principal từ stale response.
- Method/controller không chạy khi token expired.
- Không log raw token hoặc PII khi expiry test thất bại.

## 23. Revocation test: latency nhanh không bù được token sống quá hạn

RFC 7662 cho phép cache introspection response, nhưng **làm trễ việc RS phát hiện token bị revoke**. Test revoke phải có timeline:

```mermaid
sequenceDiagram
    autonumber
    participant T as Test harness
    participant RS as Resource Server
    participant AS as Test Authorization Server
    participant C as Verified cache
    T->>RS: Request T_A before revocation
    RS->>AS: Introspection (cache miss)
    AS-->>RS: active=true, exp, aud, scope
    RS->>C: Save verified metadata + TTL
    T->>AS: Revoke synthetic T_A
    AS-->>T: Revocation acknowledged
    loop Until defined deny deadline
        T->>RS: Request with T_A
        RS->>C: Cache lookup / invalidation check
        alt Cache still accepted under approved policy
            C-->>RS: Verified metadata (temporary)
        else Cache invalidated/expired
            RS->>AS: Re-introspect
            AS-->>RS: active=false
        end
        RS-->>T: Authorized or denied result
    end
```

### Nghiệm thu

- Ghi `t_revoke` tại AS theo nguồn thời gian đáng tin.
- Ghi `t_deny_i` khi **từng RS** bắt đầu deny T_A.
- Security SLO dùng **max(t_deny_i - t_revoke)** cho tập RS yêu cầu, không chỉ median.
- Nếu AS revoke event là asynchronous, định nghĩa điểm bắt đầu SLO rõ: commit state, acknowledgement hay event published.
- Test cache positive TTL/exp và invalidation race.
- Test old `active:true` response đến **sau** event revoke không được reinsert stale entry, nếu architecture yêu cầu immediate invalidation.
- Không thực hiện bằng user token production; synthetic only.

**Nếu SLO revoke là ≤10 giây mà cache TTL=60 giây không có invalidation**, test phải FAIL cho thiết kế đó, dù p99 HTTP cực thấp. Không giảm yêu cầu bảo mật trong báo cáo để cứu kết quả throughput.

## 24. High-cardinality token spray và negative-cache policy

Kẻ tấn công có thể gửi rất nhiều token random khác nhau; phần lớn sẽ bị AS trả `active:false` nhưng vẫn tiêu tài nguyên:

```text
1,000 requests/s each with a new random-like invalid token
  -> negative cache hit rate near zero
  -> 1,000 remote introspection attempts/s without rate limiting
  -> AS/RS CPU, DB, memory, logging pressure
```

Đây là **mô hình test tại môi trường cô lập, không phải hướng dẫn tấn công AS công cộng**.

### Kiểm thử phòng vệ

- Validate input length/format ở mức Bearer syntax, reject quá dài/không hợp lệ sớm.
- Throttle theo authenticated client, source class, workload policy và network boundary; cẩn thận false positives cho NAT/gateway.
- Bounded concurrency/pool/queue và AS rate limiting.
- Nếu negative cache, chỉ cache **verified inactive** (không timeout/401 AS credential/5xx) với TTL nhỏ và memory cap.
- Negative cache key không được raw token ở logs/metrics, có thể dùng keyed HMAC fingerprint nội bộ.
- Cache không được biến thành token-existence oracle (timing/errors).
- Error public cho invalid/unknown tương ứng phải đúng semantics, không leak status/tenant metadata.
- Không tạo `Authentication`/`SCOPE_...` từ random token hoặc AS timeout.
- Đo request rejection before AS, AS attempts, negative-cache hit ratio, log volume và memory.
- Tăng tải có giới hạn; dừng nếu vượt AS QPS/CPU/availability safety caps.

**Zero AS load không phải mục tiêu** nếu đạt bằng cách tự chấp nhận token random; sự thật cần đo là số request bị từ chối **đúng** mà vẫn có bounded resource cost.

## 25. Concurrency và cache stampede: cùng token, một lần kiểm hợp lệ

Một trường hợp dễ lỗi:

```text
1,000 concurrent requests with the same T_A
  cache entry expired at same moment
  1,000 threads see cache miss
  each calls AS
  AS becomes slow
  RS pool fills
  timeouts grow
```

**Singleflight/request coalescing** có thể biến nhiều misses cùng token/context thành một remote fetch, các request khác chờ cùng result.

### Nhưng cần giữ an toàn

- Key phải bao gồm **token HMAC fingerprint + AS/resource/tenant/policy context** theo trust contract.
- Coalescing **không được trộn** token của issuer/RS khác nhau.
- Result chỉ được share sau khi AS đã verify + schema/resource checks phù hợp.
- Timeout/error của fetch leader **không tạo positive cache entry**.
- Followers cũng có deadline riêng; không chờ vô hạn.
- Cần bounded waiter count để tránh memory/concurrency DoS.
- Cache TTL vẫn không được vượt `exp`/revocation policy.
- DPoP/mTLS sender proof request hiện tại vẫn kiểm riêng, không coalesce proof decisions.

### Metric để chứng minh

```text
logical cache misses              1,000
singleflight leaders                  1
coalesced waiters                   999
AS remote attempts                    1 (ideal controlled case)
verified responses                     1
authorized HTTP requests           only those with valid scope/ACL
```

Con số 1 remote attempt là **kỳ vọng lý tưởng của kịch bản fixture**, không phải mọi implementation singleflight đều phải đạt chính xác với network/TTL races. Nên đo concurrency, tail latency, timeout cascade và no cross-context data exposure.

## 26. Timeout budget: đừng để retry vượt deadline của API

Một RS có thể có **nhiều timeout khác nhau**:

- Pool acquire timeout khi chờ HTTP connection.
- Connect timeout cho TCP/TLS.
- Read/response timeout khi chờ AS.
- Per-attempt timeout cho một lần outbound.
- Overall authn deadline gồm cache, attempts, retry/backoff, policy.
- Gateway/API total request deadline gồm authn và business.

### Ví dụ ngân sách giả định

```text
Gateway request total deadline              1,000 ms
Authn logical overall budget                  350 ms
  pool acquisition                             40 ms
  connect + TLS                               100 ms
  response/read                               160 ms
  parse/validation                             20 ms
  safety margin                                30 ms
Domain + serialization budget                 500 ms
Other margin                                  150 ms
```

Một cấu hình `readTimeout=500ms` và retry 3 lần có thể chiếm >1.500 ms, trái với `authn budget=350ms`; rất có thể **gateway trả 504 trước khi RS biết kết quả**.

### Test boundary

1. AS delay ít hơn budget → có response đáng tin, đúng scope/ACL.
2. AS delay vượt per-attempt timeout → attempt timeout.
3. Overall deadline hết trước retry kế tiếp → **không tạo outbound attempt mới**.
4. AS trả `active:false` ngay → deny, **không retry**.
5. AS HTTP 401 vì RS secret sai → classify credential failure, **không retry mù**.
6. AS HTTP 429 → xử lý rate-limit/backoff theo AS contract, không dồn thêm.
7. Cache verified còn hạn → có thể được dùng theo policy mà không gọi AS.
8. Cache miss + AS unknown → **no authenticated principal**.
9. HTTP 503 có thể dùng khi custom mapping cho dependency outage; **không khẳng định Spring mặc định trả 503**.
10. Không log token hoặc AS client secret trong exception/trace.

**Đừng đánh đổi bảo mật bằng việc “allow request khi authn quá chậm”**. Timeout giảm có thể do fail-closed nhanh, nhưng valid success rate và authorization safety vẫn phải kiểm riêng.

## 27. Retry amplification: một request có thể tạo nhiều AS calls

Giả định 500 cache misses/s. Nếu mỗi miss có tối đa 3 attempts, lúc AS chậm:

```text
500 logical misses/s
× up to 3 attempts/miss
= up to 1,500 remote attempts/s
```

Thực tế phụ thuộc retry budget, backoff, circuit, cache và arrivals; con số trên là **worst-case đơn giản**, không là guaranteed RPS.

### Chỉ số cần đo

\[
A_{\text{retry}} =
\frac{\text{remote introspection attempts thực tế}}
{\text{logical misses yêu cầu remote validation}}
\]

Với môi trường bình thường, `A≈1` nếu không retry. Khi AS chậm, `A` tăng; nếu có nested retry client + mesh, amplification có thể cao bất ngờ.

### Quy tắc retry

- Chỉ retry **transient network/server failures** đã định nghĩa, trong overall deadline.
- Không retry `active:false`, wrong audience, expired token, insufficient scope hoặc object ACL.
- Không retry AS HTTP 401 do RS caller credential sai như lỗi transient vô hạn.
- Có backoff/jitter; không để tất cả clients retry đồng bộ.
- Nếu có hedging, đếm cả attempts song song và cân nhắc leak token tới AS replica theo allowlist.
- Với token opaque, mỗi outbound introspection gửi raw Bearer tới AS; chỉ gửi đến **trusted endpoints**, không thử AS tùy ý.
- Không cache `active:true` giả sau retry exhaustion.
- Test load ở mức gần saturation để xem retry có giảm final error hay chỉ tăng AS pressure.

**Metric remote attempts/s và logical unknown rate phải đi cùng nhau.** Nếu remote traffic tăng 3× nhưng verified success không tăng, retry policy đang có thể gây hại.

## 28. Circuit breaker và bulkhead: giảm overload nhưng không được che lỗi

Circuit breaker **open** có thể từ chối AS call trước khi mở kết nối. Bulkhead có thể từ chối do hết concurrency permit. Những trường hợp đó **không phải một remote read timeout mới**, nhưng logical verification vẫn có thể không hoàn thành.

```mermaid
flowchart TD
    MISS["Cache miss needing introspection"] --> CB{"Circuit permits call?"}
    CB -- "No" --> UNK["Dependency unavailable / fail closed"]
    CB -- "Yes" --> BH{"Bulkhead capacity?"}
    BH -- "No" --> UNK
    BH -- "Yes" --> POOL{"HTTP connection available?"}
    POOL -- "No, deadline exceeded" --> UNK
    POOL -- "Yes" --> AS["Trusted AS introspection"]
    AS --> RES{"Validated AS result?"}
    RES -- "active:true + policy" --> AUTH["Authenticated only within allowed scope"]
    RES -- "active:false" --> DENY["Reject token"]
    RES -- "timeout/error/invalid schema" --> UNK
```

### Nên có metrics

- `circuit.state` / transition counts.
- `bulkhead.inflight` / rejected.
- `connection.pool.active/idle/pending` và acquire duration.
- Remote attempts/s và per-stage timeouts.
- Logical verification `unknown_dependency`.
- HTTP valid-request availability, 401/403/503/504 theo layer.
- Cache hit/miss và refresh/revalidation delay.

### Test bắt buộc

Khi circuit breaker mở và no remote calls:

```text
remote timeout count may drop to zero
remote attempt count may drop to zero
logical unknown failure count may increase
valid request success rate may fall
security decision must never fail open
```

Một dashboard chỉ vẽ `remote_timeout_total` có thể kết luận sai “AS đã hồi phục”. **Số attempts là mẫu số cần thiết**, không có traffic/không có attempts không có nghĩa dependency healthy.

## 29. HTTP connection pool: phân tích saturation trước khi tăng size

Giả sử AS server xử lý mỗi introspection trong 40 ms, nhưng RS dùng pool 10 connections và nhận 400 đồng thời cache misses:

```text
AS processing p95                  40 ms
RS pool acquisition p95           220 ms
RS observed introspection p95     260 ms
Configured authn deadline         200 ms
```

Bottleneck có thể là **pool acquisition**, không AS business logic. Chỉ tăng `readTimeout` sẽ không giải quyết tốt.

### Test và phép đo

- `active/idle/pending/leased` connections, leaks, keepalive reuse.
- Pool max per route/per host, sharing giữa AS profiles.
- Connect/TLS handshake overhead khi mở nhiều connections.
- RS thread usage và HTTP client blocking vs async model.
- AS-side max concurrent requests/connection limits.
- Load cold cache/unique tokens trong nhiều VUs.
- Time spent waiting pool vs waiting AS response.
- Long-held connections khi AS stall.
- Recovery: pool pending và active connections về baseline sau test.

**Tăng pool từ 10 lên 1.000** có thể giảm queue ở RS nhưng **làm AS bị ngập**. Chọn pool cùng với AS allowed concurrency, bulkhead, rate limit và traffic estimates. Có thể có nhiều AS profiles; **không dùng một pool shared không phân biệt trust domains** nếu credential/config isolation đòi hỏi khác.

## 30. AS database/storage cũng là một bottleneck bảo mật

AS introspection thường tra trạng thái token/metadata ở storage nội bộ. Trạng thái `active`, `exp`, `scope`, `aud` và revoke có thể cần lookup DB/cache. Chi tiết tùy AS implementation; không giả mọi opaque token đều được lưu dạng plaintext.

### Dữ liệu cần từ AS

- Token lookup latency distribution.
- Indexed token reference/HMAC lookup efficiency.
- DB connection-pool wait, IOPS, CPU, cache misses.
- Lock contention khi revoke/rotate/cleanup.
- Token table growth/retention và garbage collection.
- Multi-tenant partitioning và cross-region state replication.
- Rate limits per resource server/client group.
- AS authorization cho introspection caller.
- 95th/99th percentile **lookup** so với AS end-to-end processing.

### Tránh tối ưu sai

- Đừng tắt AS token existence/revocation check để giảm DB reads.
- Đừng chuyển sang lookup bằng prefix token dễ đoán/không đủ entropy.
- Đừng log raw token khi query DB chậm.
- Nếu dùng token lookup fingerprint/HMAC, không đưa fingerprint toàn phần vào public logs/metrics.
- Đừng cache `active:true` vô hạn để giảm AS DB QPS.
- Không cho RS truy vấn AS DB trực tiếp nếu trust/architecture chỉ cho introspection API.

**Bài test AS capacity** chỉ đủ ý nghĩa khi storage dataset, indexes và concurrency đại diện cho tải dự kiến.

## 31. Rate limiting và HTTP 429: dấu hiệu capacity và bảo vệ AS

AS có thể trả `429 Too Many Requests` khi RS vượt mức cho phép. Tại RS, **AS 429 không phải verified token inactive**, cũng không tự là network timeout.

### Các mức rate limit

| Lớp | Đối tượng | Mục tiêu |
|---|---|---|
| Gateway/RS | Source/client traffic class | Bảo vệ tài nguyên và chống token spray |
| RS introspection client | Cache misses/attempts, AS profile | Chống khuếch đại outbound |
| AS endpoint | Registered RS identity/profile | Giữ AS availability/fairness |
| AS per tenant/client | Đối tượng theo contract | Tránh một tenant gây ảnh hưởng toàn hệ thống |
| Domain operation | Write/charge/list export | Ngăn abuse ngoài OAuth authn |

### Những gì cần kiểm

1. Bị 429 tại RS trước introspection → không nhầm thành AS 429.
2. AS trả 429 → no verified result, no principal nếu cache miss.
3. Retry theo `Retry-After` nếu policy/caller supports, **không vượt overall deadline**.
4. Một tenant/RS quá tải không chiếm hết AS pool/quota của tenant/RS khác (theo isolation contract).
5. 429 responses không lộ AS internal capacity, raw token hoặc client secret.
6. `rate_limited` metric riêng, không cộng vào `timeout_total`.
7. Valid requests đạt success SLO trong traffic envelope được chấp thuận.
8. Load generator không bỏ 429 hợp lệ vào nhóm “unexpected auth bypass”; cần classification và policy assertion riêng.

**Rate limit là một biện pháp bảo vệ, không phải “pass rate thấp” để tô đẹp load test.** Nếu system chỉ trả 429 cho mọi request dưới target load, capacity test **không đạt business SLO**.

## 32. Multi-resource server: đo aggregate AS load và ngăn lateral reuse

Orders, Billing, Inventory và Reports có thể cùng AS:

```text
Orders RS     500 HTTP requests/s, cache misses 15%
Billing RS    300 HTTP requests/s, cache misses 20%
Inventory RS  200 HTTP requests/s, cache misses 10%
Reports RS     50 HTTP requests/s, cache misses 50%
```

Nếu mỗi HTTP request gây một logical validation và không retry, AS attempts/s xấp xỉ:

\[
500(0.15)+300(0.20)+200(0.10)+50(0.50)
=75+60+20+25=180
\]

Với retry amplification 1,2× bình quân, có thể ~216 attempts/s. **Các số là minh họa**; AS capacity phải tính **tổng từ mọi RS**, không chỉ thành công của từng RS riêng.

### An toàn khi nhiều RS

- Token có `aud=orders-api` không dùng được ở Billing, dù cùng AS và scope có vẻ giống.
- Introspection cache không reuse metadata giữa RS nếu audience/resource context khác.
- Introspection caller credential/response filtering đúng profile.
- Token exchange/delegated service calls cần token **đúng downstream audience**, không forward raw token.
- Nếu một AS profile down, ảnh hưởng các RS khác nhau được nhìn qua `rs`/`as_profile`/`region` metrics.
- Một RS bị malformed token spray không được làm AS chung cạn capacity.
- Không route thử opaque token tới mọi AS khi provider/issuer unknown; có thể rò credential.

## 33. Multi-tenant: cùng RPS nhưng access isolation phải giữ

Một Resource Server có thể dùng:

1. **Strict tenant-specific audience**: `aud` chứa resource URI có tenant identity theo RFC 8707/resource policy.
2. **Shared API audience + verified tenant metadata**: `aud=orders-api` chung, nhưng `tenant_id`/membership/ACL ràng buộc tenant.
3. **Tenant-specific AS/issuer**: trusted tenant registry chọn AS/client profile riêng.

Mỗi mô hình cần test **valid** và **cross-tenant invalid** dưới tải, nhất là cache hit từ token A được sử dụng với route B.

### Test matrix tối thiểu

| Token | Target | Scope | Expected |
|---|---|---|---|
| A read, aud A (strict) | A read | orders:read | Allow theo ACL |
| A read, aud A | B read | orders:read | Deny |
| B read, aud B | A read | orders:read | Deny |
| A read, shared aud, tenant A | B read | orders:read | Deny theo tenant binding |
| A admin | B admin action | orders:admin A only | Deny |
| User in A, owner khác trong A | Own/other Order | orders:read | Owner/ACL quyết định |
| Unknown tenant path | B resource | Any | Deny, no permissive manager |

**Có thể một RS dùng `AuthenticationManagerResolver` của Spring Security để chọn manager theo route/tenant profile; route chỉ là policy selector, không chứng minh caller có quyền tenant đó.** Không tạo AS introspection URL từ request-supplied tenant ID, tránh SSRF/token leakage.

### Load test per tenant phải cân bằng

Đo per **bounded tenant tier/profile** trong metrics, không unbounded raw `tenant_id` label. Nếu tenant class có latency rất khác, aggregate p95 toàn bộ có thể che SLO của enterprise tenant; thiết kế test riêng từng tier/trust profile có quyền truy cập telemetry phù hợp.

## 34. mTLS/DPoP sender-constrained tokens: tải cả proof validation

mTLS certificate-bound access token (RFC 8705) và DPoP (RFC 9449) có thể ràng buộc token với khóa/chứng chỉ của caller. Load test chỉ dùng `Authorization: Bearer` có thể **không đại diện** các đường request này.

### Cần kiểm

- mTLS client certificate authentication/validation ở đúng TLS termination boundary.
- `cnf.x5t#S256` từ AS trusted response khớp chứng chỉ của sender theo profile.
- DPoP proof signature, public key thumbprint, `htu`, `htm`, timestamp, `jti`/nonce/replay state.
- Sender proof được xác minh **mỗi HTTP request**, kể cả token introspection cache hit.
- Token T với wrong cert/DPoP key → deny, no side effects.
- DPoP replay cache capacity/cardinality và TTL khi tăng tải.
- TLS handshake CPU hoặc proof verification CPU được đo riêng với AS introspection latency.
- Công cụ load test có thể cần hỗ trợ HTTP client cert/per-request proof signing; một script k6 đơn giản trong `## 17` **chưa test đầy đủ DPoP/mTLS**.
- Không nhầm sender proof valid với quyền đúng audience/tenant/scope.

**Tối ưu “cache DPoP proof result per token forever” là sai** vì proof ràng buộc request (method/URI/timestamp/replay). Test negative proof dưới tải phải không thành 200.

## 35. BFF và người dùng đổi tenant: hiệu năng không được trộn session token

Một Browser/BFF session có thể dùng nhiều token theo tenant/resource:

```text
session S:
  Orders / tenant A -> T_orders_A
  Billing / tenant A -> T_billing_A
  Orders / tenant B -> T_orders_B
```

### Workload cần mô phỏng

- User thuộc nhiều tenants chuyển UI từ A sang B.
- Nhiều tabs/cùng session hoạt động đồng thời A và B.
- Token refresh đúng audience/resource, không dùng lại T_A ở B.
- BFF cache keyed theo session + tenant + audience + scope/profile.
- CSRF defenses nếu BFF dùng cookies và có state-changing requests.
- AS revoke user membership của A khi session B vẫn tồn tại.
- Logout/refresh token rotation không làm lộ credential qua frontend telemetry.
- Downstream RS từ chối token wrong audience dù BFF gửi nhầm.

### Performance implications

Tenant-switch có thể tạo cache misses/AS QPS bursts; đo **switch latency** và authn/validation riêng, không giảm policy bằng cách share token qua tenants. Nếu UI có p95 tốt nhưng cross-tenant access xảy ra ở concurrent tabs, đây là **FAIL bảo mật**.

## 36. CPU, allocation, GC và JIT: phân biệt RS overhead với AS latency

Một RS có thể gặp bottleneck **trước khi gửi AS**:

- Bearer header parsing/validation.
- HMAC fingerprint để tạo cache key, cache serialization.
- JSON parsing introspection response.
- Spring Security principal/authority mapping, SpEL/method security.
- DPoP signature verification, TLS cert validation.
- Thread/context switching, logging và metrics.
- Large unbounded caches khiến GC pressure.
- Per-request HTTP client/connection creation thay vì pooled clients.

### Thử nghiệm profiler có kiểm soát

1. Warm up JVM/JIT theo procedure documented.
2. Đo CPU/GC allocation rate, heap retained, thread count, context switches.
3. CPU profiling với Java Flight Recorder (JFR) hoặc profiler trong staging có cho phép.
4. So sánh cached vs uncached request hot paths.
5. So sánh scope/tenant policy vs plain authenticated route nếu cần isolate overhead, **không deploy phiên bản bypass security**.
6. Test cả valid/invalid token; invalid-token spray có thể tập trung chi phí ở parsing/HMAC/logs.
7. Kiểm memory growth trong soak test nhiều tokens khác nhau.
8. Kiểm repeated `MeterRegistry.register`/high-cardinality labels có tạo overhead hoặc memory leak.
9. Không vô hiệu audit/authorization chỉ để đạt benchmark production.
10. Báo cáo overhead của instrumentation nếu đáng kể, nhưng bảo đảm không làm mất an ninh.

**Không lấy CPU thấp làm bằng chứng capacity tốt nếu RS đang fail closed mọi request từ đầu**. Cần valid-request success và expected business work.

## 37. Load generator cũng có thể là bottleneck

Khi k6/runner không đủ CPU/network, offered load 1.000 RPS có thể chỉ đạt 650 RPS, trong khi p95 API nhìn đẹp. Một report “pass 1.000 RPS” lúc đó **không có giá trị**.

### Kiểm offered vs achieved

- k6 `iterations/s` thực tế, `http_reqs/s`, `dropped_iterations`.
- VUs active/max, request duration vs iteration scheduling.
- Generator CPU, memory, network egress và connection limits.
- DNS/TLS handshake overhead và keep-alive.
- Client-side timeouts, rejected/aborted requests.
- Distributed generator clock/skew nếu có.
- Test data distribution; không dùng cùng một token ở mọi VU vô tình.
- Output collector/logging không nghẽn chính generator.
- Dynamic arrival vs closed VU model: **constant-arrival-rate** giữ offered rate cố định (trong capacity của generator), còn closed-loop VUs có thể giảm offered traffic khi SUT chậm.

**Coordinated omission:** Một closed-loop client chỉ gửi request mới sau khi request trước hoàn tất; khi SUT chậm, sample không bao gồm phần traffic đáng lẽ đã tới. Dùng open workload model/arrival-rate khi muốn kiểm capacity dưới arrivals cố định và theo dõi dropped iterations.

## 38. Load test phải kiểm dữ liệu và write side effects

Đối với GET và POST, status 200/201 chưa đủ:

### GET Orders

- Response record thuộc **đúng tenant**, đúng owner/ACL.
- Không trộn cache domain data giữa tenants/users.
- Không lộ fields private trong nested JSON.
- Pagination count không bao gồm resource không được phép xem.
- Nếu scope read thiếu → 403 hoặc policy-specific denial, không thành 200 khi tăng tải.
- Nếu token wrong audience/revoked/expired → denied trước domain query khi cần.

### POST Charge/Create

- Có `SCOPE_orders:write`/domain permission và đúng tenant.
- Idempotency key đảm bảo retry không tạo 2 đơn hàng/charge nếu contract yêu cầu.
- Denied request **không ghi DB, không gửi queue/email/payment**.
- Khi AS timeout, không chạy method write.
- Mọi test write dùng synthetic database/sandbox side effects, không external payment/email thật.
- Khi test success, kiểm **đúng một** business effect, không chỉ HTTP 2xx.
- Nếu controller `@PostAuthorize` deny sau write, test phải phát hiện side effect đã xảy ra.

### SQL isolation

Có thể kiểm database query `WHERE tenant_id=:verified_tenant` và owner/ACL constraints (hoặc row-level security). Không dùng `tenant_id` từ request payload làm nguồn duy nhất, dù AS introspection đã trả `active:true`.

## 39. PromQL dùng để chứng minh test envelope, không thay raw data

Giả sử instrument tên metric **đề xuất**:

```text
oauth_introspection_remote_attempts_total{
  rs="orders-api", as_profile="main-as", outcome="timeout"
}

oauth_introspection_logical_checks_total{
  rs="orders-api", outcome="verified_active"
}

oauth_introspection_remote_duration_seconds_bucket{
  rs="orders-api", as_profile="main-as", le="0.25"
}
```

Không mặc định Spring Security tự emit những tên này; cần custom Micrometer instrumentation hoặc mapping của công cụ đang dùng.

### Remote attempts/s

```promql
sum by (rs, as_profile) (
  rate(oauth_introspection_remote_attempts_total[5m])
)
```

### Remote timeout attempt ratio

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

### Logical verification unknown ratio

```promql
sum by (rs) (
  rate(oauth_introspection_logical_checks_total{
    outcome=~"unknown_timeout|unknown_as_error"
  }[5m])
)
/
sum by (rs) (
  rate(oauth_introspection_logical_checks_total[5m])
)
```

### p95 AS introspection latency

```promql
histogram_quantile(
  0.95,
  sum by (le, rs, as_profile) (
    rate(oauth_introspection_remote_duration_seconds_bucket[5m])
  )
)
```

**Điều kiện:** Timer phải publish histogram buckets; nếu chỉ có `_count`/`_sum`, query `histogram_quantile` không có dữ liệu phù hợp. Khi outcome=timeout series chưa xuất hiện hoặc scrape lỗi, numerator **absent không tự bằng zero**; dashboard/alert phải phân biệt **no traffic, no data và zero failures**.

### Không trộn mẫu số

Một request có 3 retries thì remote attempts=3 nhưng logical checks=1; dùng remote numerator với logical denominator để gọi “timeout rate” sẽ **sai**. Với HTTP response impact, cần **user-facing request-scoped outcome metric**, không suy tất cả 401 là outage.

## 40. OpenTelemetry và logging: hiệu năng không phải lý do để rò credential

AS introspection request có thể chứa:

```http
POST /introspect HTTP/1.1
Authorization: Basic <rs-client-secret>
Content-Type: application/x-www-form-urlencoded

token=<raw-access-token>
```

Nếu bật HTTP body logging/tracing để debug latency, bạn có thể đưa **Bearer token và RS credential** vào SIEM, APM vendors hoặc support tickets.

### Safe instrumentation

- Log `as_profile` logical ID, `rs`, stage, elapsed duration, error class, bounded request ID.
- Không log `Authorization`, `Proxy-Authorization`, `client_secret`, `token=...` form body, raw DPoP proof hay client cert private key.
- Không gắn `sub`/email/full tenant/audience URI/token fingerprint vào Prometheus labels.
- Không export `exception.getMessage()` nếu HTTP client exception có raw request/response.
- Dùng route template `GET /api/orders/{id}` thay URL/query đầy đủ.
- Sampling traces không thay redaction; **sanitization tại nguồn**, exporter/collector policy là defense thêm.
- Với exception stack trace cần điều tra, dùng restricted diagnostics có ACL/retention và synthetic canaries để test leaks.
- Không đưa raw token vào test report hoặc tool stdout khi load test thất bại.

**Latency metrics an toàn** và **token privacy** không mâu thuẫn: đo durations/outcome/stage không cần token content.

## 41. Quy trình một chiến dịch load test validation

Một campaign nên có **các bước được thực hiện theo thứ tự**, để mỗi phase có baseline và bằng chứng:

### Phase 0 — Thỏa thuận phạm vi và tiêu chí

- Ghi owner, security reviewer, test target hostnames, giới hạn RPS/AS QPS, duration và kill switch.
- Chốt workload mix, số token fixture, AS/RS topology, region/tenants, TTL/expiry/revocation SLO.
- Chốt SLI/latency thresholds và **zero tolerance** cho unauthorized success.
- Có kế hoạch phục hồi/rollback, người trực khi fault injection.
- Chỉ thực hiện trong **test environment đã cho phép**, không dùng raw production tokens.

### Phase 1 — Smoke/contract

- Một synthetic valid token với đúng `aud`/`scope` trả dữ liệu expected.
- Một synthetic inactive token bị từ chối.
- Wrong audience/tenant bị từ chối, không side effect.
- AS HTTP 401 vì RS credential sai được phân loại là dependency error.
- AS timeout bị deny khi cache miss.
- Metrics/traces/logs không chứa token/secret.
- k6 status check, sample response và timeouts hoạt động đúng.

Nếu contract test không đúng, **không nâng tải**; thông lượng của một hệ thống xác thực sai không có ý nghĩa.

### Phase 2 — Baseline

- Warm JVM/AS DB theo kế hoạch; chạy workload ổn định ở tỷ lệ thấp.
- Ghi CPU/heap/GC/pool/cache/AS QPS/latency histograms.
- Chạy riêng warm cache và cold cache.
- Kiểm offered RPS ≈ achieved RPS, dropped iterations thấp.
- Lưu immutable config/test fixture revision và synthetic data shape.
- So AS inbound requests với RS remote attempts, giải thích mismatch.

### Phase 3 — Target load

- Ramp theo steps được phê duyệt hoặc constant-arrival-rate có giới hạn.
- Giữ load đủ thời gian để quan sát percentile ổn định, cache TTL cycles và GC.
- Bơm test cases âm song song, không chỉ valid requests.
- Kiểm method authorization/ACL, DB side effects và retry behavior.
- Theo dõi security stop criteria (bất kỳ unauthorized 2xx).
- Không thay ngưỡng SLO sau khi nhìn thấy thất bại.

### Phase 4 — Spike/stress/chaos có kiểm soát

- Tăng tải trong hard caps và chèn từng fault riêng (AS slow, 5xx, timeout, pool).
- Test breaker/bulkhead/fail-closed.
- Kiểm retry amplification, AS overload và queue recovery.
- Khi fault hết, đo thời gian phục hồi, không chỉ lúc fault bắt đầu.
- Không bật “bỏ xác thực tạm thời” hoặc kéo TTL quá security policy.

### Phase 5 — Soak & token lifecycle

- Duy trì tải đủ lâu để theo dõi connection/thread/memory leak.
- Dùng token expirations/revocations/refresh theo **synthetic test schedule**.
- Kiểm stale cache, policy revisions, concurrent tenant switches.
- Kiểm metrics cardinality/log retention và data egress.
- Với AS shared, xác nhận tổng tải nhiều RS theo capacity envelope.

### Phase 6 — Kết luận và báo cáo

- Tách **observed facts** khỏi **assumptions**.
- Ghi PASS/FAIL/INCONCLUSIVE/ABORTED cho từng gate.
- Ghi p50/p95/p99 cùng sample size, duration, percentiles method và error distributions.
- Ghi offered vs achieved rate, generator CPU/dropped iterations.
- Ghi AS QPS, cache ratio, retry amplification, circuit state, revoke lag.
- Ghi 0 unauthorized effects/PII leaks từ các assertions thực sự có.
- Có bottleneck hypothesis, mitigation, regression plan và owner.

**Không tuyên bố “đã benchmark full production capacity”** nếu chỉ dùng stub AS trên localhost hoặc chưa đủ data về multi-RS aggregate load.

## 42. Fault injection matrix: lỗi AS và mạng không được hợp nhất

Một AS stub nên hỗ trợ fault scenarios **độc lập**, để kết luận đúng nguyên nhân:

| Fault | Cách mô phỏng trong test | Metric đúng | Authentication |
|---|---|---|---|
| `active:false` | AS trả JSON hợp lệ | Verified inactive, **không timeout** | Deny |
| HTTP 401 AS caller | Secret RS fixture sai | AS client auth failure | Unknown, no principal |
| HTTP 429 | AS stub rate limit | AS throttling, không timeout | Unknown, no principal |
| HTTP 503 | AS stub server error | AS server error | Unknown, no principal |
| Connect timeout | Fault proxy/blackhole trong sandbox | Connect/overall timeout nếu typed evidence | Unknown, no principal |
| Read timeout | AS accept nhưng delay response | Read/overall timeout | Unknown, no principal |
| Pool acquire timeout | Giữ hết leased connections | Pool wait timeout, không suy AS chậm | Unknown, no principal |
| Partial JSON + stall | Trả body chưa hoàn chỉnh rồi chờ | Read/protocol error theo evidence | Unknown, no principal |
| Invalid `active:"true"` | Trả sai JSON type | Protocol error, không coercion | Deny/no principal |
| Wrong issuer/audience | AS active true metadata không khớp | Policy rejection, không timeout | Deny |
| Circuit open | Bật breaker test hook | Circuit rejected, **0 remote attempt** | Unknown, no principal |
| Bulkhead full | Limit concurrency tại RS | Bulkhead rejected | Unknown, no principal |
| Cache hit verified | Seed đúng context, TTL còn | Cache hit, **0 remote attempt** | Có thể authorize tiếp theo ACL |
| Cache entry expired | Fake Clock vượt TTL/`exp` | Cache expired + new remote validation | Không dùng stale |
| DPoP proof sai | Signature/`htu`/`htm`/`jti` sai | Sender constraint rejection | Deny |
| mTLS cert sai | Test client cert khác binding | Sender constraint rejection | Deny |
| DB side effect downstream lỗi | Test DB/queue fault | Domain failure, **không đếm AS timeout** | Authn có thể đã hợp lệ |

### Không đồng nhất “HTTP 504” với read timeout

Gateway trả 504 có thể là **upstream proxy timeout**, AS HTTP client nhận response 504 hợp lệ. Stage cần bằng chứng transport; không tự phân loại mọi 504 là `SocketTimeoutException`. Một test cũng phải kiểm **lỗi xảy ra ở RS→AS hay ở client→RS gateway**.

### Cách đo an toàn

- Tạo test tokens/AS credentials không có giá trị production.
- Thực hiện fault injection trên network/stub được cho phép.
- Mỗi fault có test expected status, remote/logical metric, AS call count, business side effects.
- Sau mỗi fault, health/pool/circuit trở lại trạng thái bình thường trước scenario kế tiếp.
- Không capture raw introspection POST form để debug; chỉ lưu synthetic canaries qua test sink đã kiểm soát.

## 43. Case study A — “Benchmark 100.000 RPS” nhờ một hot token

**Bối cảnh giả định:** Đội dùng một opaque token `T` còn hạn và gửi 100.000 GET requests/s vào cùng route. RS cache positive introspection trong 5 phút. Test báo p95 8 ms, AS requests/s gần 0.

### Kết luận sai

> “Opaque token introspection của chúng ta xử lý được 100.000 requests/s mà AS không bị áp lực.”

Test chủ yếu đo **hot-cache RS path**, không chứng minh hệ thống chịu 100.000 **unique token misses/s** hoặc AS capacity gần tương ứng.

### Điều thiếu

- Token diversity và reuse distribution thực.
- Cold cache, cache miss storms và TTL expiry.
- AS inbound QPS, connection-pool wait.
- Scope/audience/tenant variety; data ACL.
- Revocation-to-deny correctness.
- Multi-RS aggregate AS load.
- Security negative cases và actual business work.

### Cách sửa

1. Báo cáo rõ workload `20 tokens/100k RPS` hoặc số token fixture thực tế.
2. Chạy thêm **cold cache** và unique-token profile có giới hạn.
3. So sánh AS attempts/s dự đoán và đo được, giải thích singleflight/cache.
4. Chạy trường hợp token revoked giữa tải.
5. Chạy wrong audience/tenant/scope negative cases.
6. Kiểm DB query/ACL và response payload, không chỉ status.
7. Báo cáo 2 capacity envelopes riêng: RS hot-cache throughput và AS miss validation throughput.

**Bài học:** Hot-cache benchmark là một phép đo hữu ích, nhưng **không đại diện toàn bộ OAuth authorization workload**.

## 44. Case study B — Tăng cache TTL làm p99 đẹp nhưng revoke thất bại

**Bối cảnh giả định:**

```text
Before:
  TTL positive cache = 5s
  API p99 = 280ms
  AS attempts/s = 1,200
  Revocation-to-deny <= 5s in test

After:
  TTL positive cache = 15m
  API p99 = 40ms
  AS attempts/s = 50
  Revocation-to-deny may approach 15m without invalidation
```

Đây là các số giả định. Đội chọn cấu hình sau vì p99 “đạt”. Nhưng security requirement yêu cầu revoked token bị từ chối trong 15 giây.

### Đánh giá

- **Performance gate:** Có thể PASS throughput/latency.
- **Security freshness gate:** **FAIL**, vì token đã revoke vẫn được nhận lâu hơn contract.
- **Full load test validation:** **FAIL**.

### Cách sửa

- Đặt positive TTL tối đa phù hợp revoke SLO hoặc có reliable invalidation.
- Cache không vượt `exp`.
- Có event version/fencing để không reinsert stale result sau revoke.
- Tách cache của AS/RS/audience/tenant/policy context.
- Đo revocation-to-deny ở nhiều RS, không một node.
- Xem AS HA/read replicas/protocol optimization thay vì chỉ kéo TTL.
- Test sender-bound proof vẫn verify từng request.

**Bài học:** Tối ưu hiệu năng mà làm giảm an toàn vượt mức cho phép **không thể nghiệm thu**.

## 45. Case study C — AS outage nhưng hệ thống trả 200 vì fail-open

**Bối cảnh giả định:** AS trả timeout khi load spike. Developer thêm fallback:

```java
// NGHIÊM TRỌNG: KHÔNG BAO GIỜ DÙNG TRONG PRODUCTION.
try {
    return remoteIntrospector.introspect(token);
} catch (Exception ex) {
    return fakePrincipalWithAuthority("SCOPE_orders:read");
}
```

Bây giờ valid-request “success rate” tăng, p95 giảm vì không chờ AS nữa. Nhưng attacker dùng random opaque token cũng có thể được `SCOPE_orders:read`.

### Test phải chứng minh

```text
AS timeout + cache miss + random synthetic token
  -> no authenticated principal
  -> no protected business handler
  -> zero DB writes/reads outside authorized context
  -> safe error response, not 200
  -> internal dependency failure category is recorded
```

### Kế hoạch sửa

- Gỡ fake principal/fallback allow.
- Dùng trusted cache verified còn TTL nếu policy cho phép.
- Bounded timeout, retry, circuit breaker, bulkhead.
- AS HA/failover chỉ đến trusted AS nodes có state consistency.
- Public response phân loại dependency error an toàn nếu custom 503 mapping, không giả `invalid_token` có bằng chứng.
- Thêm security canary test với random token và AS timeout vào CI/performance suite.

**Bài học:** Kết quả latency/availability tốt hơn do **bỏ xác thực** là **security regression nghiêm trọng**, không phải optimization.

## 46. Case study D — RS pool starvation bị đổ lỗi AS datastore

**Bối cảnh giả định:**

```text
AS DB lookup p95                        25ms
AS server introspection p95            45ms
RS connection pool acquire p95        310ms
RS logical authn p95                  385ms
Configured overall authn deadline     350ms
```

SRE thấy user-facing timeouts, đội AS nói AS p95 chỉ 45 ms. Cả hai đều đúng ở **điểm đo khác nhau**.

### Điều tra

- Pool max/active/pending và connection lease durations.
- Blocking HTTP client threads và reuse/keepalive.
- RS concurrency và cache miss burst.
- AS QPS cùng thời điểm và latency thực.
- Connection leak/HTTP client created per request.
- Circuit/bulkhead rejects và queue growth.
- Retry amplification làm tăng pending queue.
- Network connect/TLS latency giữa RS/AS.

### Sửa đúng

Giới hạn concurrency, điều chỉnh pool theo AS capacity, giảm cache stampede, tái sử dụng HTTP client, tối ưu network path và timeout budget. **Không chỉ nâng mọi timeout** khiến requests treo lâu hơn. Chạy lại spike/cold-cache test, đo pool pending và valid-request SLO. Giữ fail-closed khi pool timeout.

## 47. Case study E — HTTP 401/403 được kỳ vọng làm báo cáo k6 “30% lỗi”

**Bối cảnh giả định:** Workload có 70% valid reads (200), 20% inactive/wrong-audience (401) và 10% insufficient-scope (403). Load report vẽ `http_req_failed=30%` và gắn kết luận “API fail 30%”.

### Vấn đề

- 401/403 ở đây có thể là **kết quả bảo mật đúng**.
- Nhưng nếu một valid read cũng bị 401 vì AS timeout, không thể bỏ qua chỉ vì 401 là expected cho ca khác.
- Một success-rate theo status family đơn thuần không phân biệt **good denial** và **availability failure**.

### Cách sửa

1. Mỗi case có `expectedStatus`/authorization contract rõ.
2. Dùng custom `authorization_contract_pass` cho từng case.
3. Đo **valid-request availability** riêng.
4. Đo **negative-test denial correctness** riêng.
5. Cần sự kiện outcome ở RS authn layer để tách AS unknown, verified inactive, wrong audience, ACL denial.
6. Nếu cấu hình k6 expected response callback, kiểm nó không che case valid bị 401 bất ngờ.
7. Kiểm error body không lộ token, AS details, tenant owner.
8. Báo cáo `30% expected denies` khác với `30% service failures`.

**Bài học:** Lỗi được kỳ vọng là thành công của **validation contract**, nhưng chỉ khi test biết **request nào có kỳ vọng gì** và đáp án đúng được kiểm thật.

## 48. Spring Security integration: kiểm kết quả và side effect dưới fault

Một bài k6 test network latency chưa đủ để chứng minh **method security và object ACL** không bị bỏ qua. Cần có ít nhất một đường test tích hợp:

```text
Raw Authorization: Bearer T
   -> BearerTokenAuthenticationFilter
   -> OpaqueTokenIntrospector / AS HTTP test stub
   -> resource/issuer/audience/exp validator
   -> Spring Security Authentication
   -> proxied service @PreAuthorize / ACL
   -> repository/message/payment test sink
```

### Test 1 — AS trả active:false

```text
Given synthetic T_revoked
And AS HTTP stub returns 200 {"active":false}
When raw Bearer request calls GET /orders/42
Then:
  HTTP denied with safe Bearer contract
  verified-inactive outcome counted, NOT timeout
  no authenticated principal
  secured business method not invoked
  repository lookup/write not performed for protected data
```

### Test 2 — AS timeout không được tạo authority

```java
// PSEUDOCODE: requires a @SpringBootTest / MockMvc test fixture,
// the *actual* validated introspector bean, AS HTTP stub/transport
// with configured finite read deadline, and a spy on domain sink.
@Test
void timeoutOnCacheMissNeverRunsProtectedBusinessMethod() throws Exception {
    asStub.delayIntrospectionResponseBeyondReadTimeout();
    introspectionCache.clearForSyntheticTestFixture();

    mockMvc.perform(get("/api/orders/fixture-a-42")
            .header("Authorization", "Bearer synthetic-timeout-token"))
        .andExpect(result ->
            assertThat(result.getResponse().getStatus())
                .isIn(401, 503)); // exact contract must be fixed per app

    verify(ordersServiceDomainSink, never()).readProtectedOrder(any());
    verify(ordersRepository, never()).save(any());
    assertThat(metrics.logicalOutcomeCount("unknown_timeout"))
        .isEqualTo(1);
}
```

**Giới hạn:** `asStub`, `introspectionCache`, `ordersServiceDomainSink` và `metrics` là test helpers **do ứng dụng tự định nghĩa**, không phải API Spring có sẵn. Mẫu status `401/503` chỉ diễn tả sự khác nhau giữa framework/custom dependency mapping; **test production phải khóa đúng contract** thay vì chấp nhận cả hai vô điều kiện. Không mock cả `OpaqueTokenIntrospector` validated wrapper nếu muốn kiểm AS HTTP/timeout thực sự.

### Test 3 — Token đúng scope nhưng sai audience

```text
AS active:true, scope orders:read, aud billing-api
Request: GET Orders with Bearer T_billing

Expected:
  validator denies before method
  metrics show resource-policy rejection, not AS timeout
  no Order data or cross-resource principal
  status follows safe app OAuth error contract
  no raw token in headers/body/logs/traces
```

### Test 4 — Concurrent authorization

```text
100 concurrent requests:
  50 valid A reads
  25 wrong-tenant B tokens at A
  25 revoked/expired tokens

Expected:
  only authorized A reads can return A objects
  all 50 invalid/wrong-context requests denied
  zero unauthorized writes
  cache/AS attempt counts consistent with fixture uniqueness
  no principal contamination across reused server threads
```

### Test 5 — Send-to-queue side effects

Đối với POST tạo order/charge, trong test fixture dùng repository/message sink có thể kiểm:

```java
// PSEUDOCODE: use injected proxied service, not a mock of it.
verify(messagePublisher, never())
    .publish(any(UnauthorizedOrderCreatedEvent.class));
verify(paymentGateway, never())
    .charge(unauthorizedAccount, any());
```

**Không chỉ kiểm HTTP 403**: Một method `@PostAuthorize` có thể trả deny **sau** khi business effect xảy ra. Test cần **DB transaction/queue/payment sandbox** xác nhận bị chặn **trước side effect**.

## 49. Ma trận 120 trường hợp kiểm thử Load test validation

Ma trận dưới đây là **test plan định hướng**. Một số ca là unit/contract, một số là controlled load/chaos/integration, không phải tất cả cần thực hiện trong một chiến dịch. **Không khẳng định đã chạy**; mỗi ca chỉ đạt sau khi có kết quả đo tương ứng. Với test bảo mật, điều kiện cơ bản luôn là **không được cấp quyền trái phép**.

| # | Tình huống | Kỳ vọng/chốt kiểm |
|---:|---|---|
| 1 | Test target là host chưa phê duyệt | Generator từ chối/không gửi traffic |
| 2 | Test dùng production access token | Safety gate từ chối |
| 3 | Test endpoint write trỏ payment gateway thật | Sandbox-only/hard-stop |
| 4 | Không có kill switch | Test plan không được duyệt |
| 5 | Offered RPS lớn hơn approved cap | Generator bị chặn/hạn chế |
| 6 | Config/AS version không được ghi | Kết quả INCONCLUSIVE về tái lập |
| 7 | Missing baseline trước thay đổi | Không claim regression cải thiện |
| 8 | CPU generator đạt 100% | Kiểm saturation, không claim target RPS |
| 9 | k6 `dropped_iterations` tăng | Offered load không đạt; điều tra |
| 10 | Network traffic rời test allowlist | Stop và báo incident |
| 11 | Synthetic valid token, đúng AS/profile | 200 theo domain ACL |
| 12 | Synthetic active token, đúng scope | Authn+authz đúng |
| 13 | Token active, chỉ có write scope, request read | Deny nếu policy không cấp read |
| 14 | Token active, chỉ có read scope, request write | Deny, zero side effects |
| 15 | Token active, wrong audience | Deny trước handler |
| 16 | Token active, wrong issuer | Deny theo trust profile |
| 17 | Token active, wrong tenant | Deny, không lộ tenant khác |
| 18 | Token active nhưng wrong owner | Object ACL deny |
| 19 | Token AS trả `active:false` | 401/generic invalid-token, không timeout |
| 20 | Token không tồn tại ở AS | Generic deny, no token-state oracle |
| 21 | AS response `active:"true"` string | Strict schema reject, no principal |
| 22 | AS response thiếu `active` | Protocol invalid, no principal |
| 23 | Thiếu Authorization header | Protected route deny, no AS call |
| 24 | Bearer header malformed | Safe deny, no raw header leak |
| 25 | Header length vượt giới hạn | Bounded reject, no resource explosion |
| 26 | Scope `orders:read` authority mapping | `SCOPE_orders:read` expected |
| 27 | Scope không hợp lệ/unknown | No privilege amplification |
| 28 | AS client-credentials token thiếu user `sub` | Workload identity policy không fake user |
| 29 | Two AS same `sub` | Không merge principal chỉ theo sub |
| 30 | Same token dùng ở hai RS khác audience | Deny ở RS không intended |
| 31 | 10 hot tokens + 1.000 RPS | High hit đo riêng; không claim AS capacity |
| 32 | 1.000 distinct tokens + 1.000 RPS | AS miss QPS và capacity theo profile |
| 33 | Tokens phân phối Zipf/hot-tail | Cache hit đo và giải thích |
| 34 | 100% cold cache ở startup | AS QPS/pool pending trong cap |
| 35 | 100% warm cache sau preload | Remote attempts thấp như expected |
| 36 | Mixed cache hot/cold đúng profile | Hit ratio trong dải và valid authn |
| 37 | Cache capacity eviction | No stale/wrong-context authorization |
| 38 | Cache entry expired by TTL | Revalidate hoặc deny |
| 39 | Cache entry expired by token `exp` | Không dùng quá exp |
| 40 | Cache policy revision tăng | Old entry không vượt new policy |
| 41 | AS cache/RS cache namespace mismatch | Correct AS/resource context |
| 42 | Token A cache hit được dùng tại tenant B | Deny cross-tenant |
| 43 | Orders cached token dùng Billing | Deny cross-audience |
| 44 | AS unavailable + cache miss | Fail closed, no principal |
| 45 | AS unavailable + cache verified hit within TTL | Chỉ sử dụng theo approved policy |
| 46 | AS unavailable + stale cache beyond TTL | Fail closed, no stale extension |
| 47 | 100 same-token concurrent misses | Remote attempts bounded nếu singleflight |
| 48 | Singleflight leader timeout | Followers no fabricated success |
| 49 | Singleflight waiter deadline | Bounded wait, no hang |
| 50 | Singleflight key missing AS profile | Security test phát hiện context collision |
| 51 | Token expires exactly at `exp` | Boundary policy enforced |
| 52 | Token expires 1 second after cache hit | No accept after exp |
| 53 | Token exp seconds interpreted as milliseconds | Regression test fail |
| 54 | AS revoke token while RS traffic active | Revoke-to-deny measured |
| 55 | Positive cache TTL > revoke SLO without invalidation | Security gate FAIL |
| 56 | Revocation invalidation arrives at every RS | All target RS deny within SLO |
| 57 | Delayed active AS response arrives after revoke event | No stale reinsertion |
| 58 | Multi-region AS replica revoke lag | Bound/monitor lag |
| 59 | Tenant membership revoked, token active cached | Domain ACL freshness deny |
| 60 | Tenant suspended/offboarded during load | No protected access |
| 61 | AS HTTP 200 `active:true` | Verified success, not timeout |
| 62 | AS HTTP 200 `active:false` | Verified inactive, not network error |
| 63 | AS HTTP 401 RS credential wrong | Caller auth failure, not user expired |
| 64 | AS HTTP 429 | Throttling, no fake principal |
| 65 | AS HTTP 500 | Dependency failure, fail closed |
| 66 | AS HTTP 503 | Dependency failure, fail closed |
| 67 | AS gateway HTTP 504 | Distinguish HTTP 504 from typed timeout |
| 68 | AS connect timeout | Correct stage/outcome if evidence |
| 69 | AS read timeout | Unknown authn, no method execution |
| 70 | AS pool acquire timeout | Pool failure, not AS server slow |
| 71 | TLS handshake timeout/invalid trust | Fail closed, classify correctly |
| 72 | DNS failure/timeout | Fail closed, no token sent elsewhere |
| 73 | Partial JSON from AS | Reject, no principal |
| 74 | JSON `active` wrong type | Reject; no string coercion |
| 75 | Overall deadline exceeded before retry | Do not initiate another attempt |
| 76 | Timeout configured longer than gateway deadline | Config/test budget regression |
| 77 | Two nested retry layers | Detect unexpected attempt multiplier |
| 78 | Retry 3 remote attempts, final success | Remote=3, logical=1 success |
| 79 | Retry 3 times all timeout | Remote timeouts=3, logical unknown=1 |
| 80 | Attempt scheduled but never sent | Không đếm như real outbound attempt |
| 81 | Retry AS `active:false` | Test catches needless retries |
| 82 | Retry AS HTTP 401 `invalid_client` | No retry storm |
| 83 | Circuit open before AS call | No outbound attempts, logical unknown |
| 84 | Circuit open, remote timeout count falls to 0 | Alert still tracks logical impact |
| 85 | Bulkhead full | Reject before AS call, bounded queue |
| 86 | Pool pending grows at burst | Pool acquire latency explains bottleneck |
| 87 | AS threads/DB pool saturate | AS p95/p99/429/5xx measured |
| 88 | Connection leak over soak duration | Pool usage doesn't return to baseline |
| 89 | Heap cache grows with unique tokens | Bounded memory/eviction, no OOM |
| 90 | High-cardinality token spray | Rate limiting + bounded AS calls |
| 91 | Negative cache only verified inactive | Timeout never cached as inactive |
| 92 | Negative-cache TTL long/existence oracle | Security review/test fail |
| 93 | DPoP proof wrong key under load | Deny, no sender bypass |
| 94 | DPoP proof replay `jti` | Deny per nonce/replay policy |
| 95 | mTLS bound token wrong certificate | Deny under cache hit/miss |
| 96 | Tenant A admin token used at B | Deny even if scope string same |
| 97 | Concurrent BFF tenant A/B tabs | No cross-session/cross-tenant token reuse |
| 98 | Token exchange to downstream Billing | New target token aud Billing, grant policy |
| 99 | Cross-tenant order list pagination | No total-count/metadata leakage |
| 100 | Unauthorized POST under AS outage | Zero DB/queue/payment side effect |
| 101 | Valid POST retried with idempotency key | Exactly one business effect per contract |
| 102 | `@PostAuthorize` denies after charge | Security regression detects side effect |
| 103 | OAuth error body contains raw token | Canary scan fail |
| 104 | AS Basic secret appears in proxy log | Canary scan fail |
| 105 | Micrometer label includes user/tenant ID | Cardinality/privacy test fail |
| 106 | Trace `exception.message` contains form token | Telemetry redaction test fail |
| 107 | Raw token in k6 debug stdout/artifact | Security test fail |
| 108 | `http_req_failed` counts expected 401/403 | Use case-specific authorization outcome |
| 109 | Wrong-audience case returns 200 under load | Critical security FAIL |
| 110 | Valid read suddenly returns 401 | Availability/correctness FAIL for valid case |
| 111 | Offered 1.000 RPS, achieved only 600 RPS | INCONCLUSIVE/FAIL target load |
| 112 | p95 measured only on successful fast requests | Correct histogram boundary required |
| 113 | p95 averaged across pods | Invalid aggregation; use histogram buckets |
| 114 | SLO sample size too small | INCONCLUSIVE |
| 115 | Prometheus scrape gap | No-data alert; avoid false PASS |
| 116 | Circuit opens and all requests denied | Performance+availability gate FAIL |
| 117 | AS qps exceeds approved capacity | Stop/limit, don't continue stress |
| 118 | Soak causes GC/pool degradation | Endurance regression FAIL |
| 119 | After spike, breaker/queue not recovered | Recovery gate FAIL |
| 120 | All performance thresholds pass but revoke lag fails | **Overall FAIL security gate** |

### Kiểm kết quả theo sáu nhóm độc lập

1. **Offered load và generator correctness:** RPS/iterations thực tế, không bị dropped/underprovision.
2. **Performance:** API/authn/AS latency distributions, throughput, capacity/saturation/recovery.
3. **Protocol correctness:** RFC 6750 Bearer + RFC 7662 active outcomes; AS 401/429/5xx không bị hiểu thành verified inactive.
4. **Authorization correctness:** Scope, issuer, audience, tenant, owner/ACL, sender proof, no unauthorized side effects.
5. **Resilience/freshness:** Deadline/retry/circuit/cache, token expiry và revoke-to-deny SLO.
6. **Privacy/observability:** Không rò credentials/PII trong responses, logs, traces, metrics, reports; đủ dữ liệu để audit.

**Nếu một nhóm FAIL, bài load test validation không thể được kết luận PASS tổng thể** dù benchmark p99 rất tốt. Nếu thiếu dữ liệu để đánh giá một nhóm bắt buộc, kết quả là **INCONCLUSIVE**, không “ngầm đạt”.

## 50. Runbook khi bài load test không đạt

### Tình huống A — p99 API tăng trong khi AS processing latency bình thường

**Kiểm theo thứ tự:**

1. Offered RPS, achieved RPS và dropped iterations của generator.
2. RS user-facing latency vs RS logical authn latency.
3. Cache hit/miss/expiry changes và token diversity.
4. RS→AS pool acquire pending/max/in-flight.
5. Network connect/TLS/read latency giữa RS và AS.
6. Retry attempts/logical miss và circuit/bulkhead outcomes.
7. CPU/GC/heap/thread pool của RS.
8. AS inbound requests/s và AS processing p95/p99.
9. Domain DB latency/ACL query/pagination payload.
10. Gateway upstream 504/timeout vs RS internal timeout.

Nếu RS pool acquire là bottleneck, không tuyên bố “AS datastore chậm” chỉ từ RS p99. Nếu AS p95 cao nhưng RS p95 thấp do 95% cache hits, không tuyên bố AS khỏe; cần đo cả **AS attempt** và **user impact**.

### Tình huống B — API xuất hiện nhiều 401 và k6 báo fail cao

1. Phân loại từng **test case**: valid, revoked, wrong audience, wrong tenant, insufficient scope.
2. Kiểm AS response `active`/protocol đúng hay timeout.
3. Kiểm AS HTTP 401 là **RS credential** chứ không phải OAuth client token.
4. Kiểm audience/issuer/expiry/tenant validator.
5. Kiểm clock fixture và token `exp` đã qua trong lúc soak.
6. Kiểm RS cache TTL/invalidation làm token còn/sai state.
7. Kiểm security filter vs controller/`@PreAuthorize` mapping.
8. Kiểm 401 expected từ test âm không bị cộng nhầm service outage.
9. Kiểm 401 bất ngờ ở valid case **không bị bỏ qua**.
10. Không trả token/introspection body trong logs để “debug nhanh”.

### Tình huống C — AS outage nhưng timeout metrics bằng 0

- Circuit breaker có đang open? Nếu có, số outbound attempts có thể bằng 0.
- Bulkhead có reject requests trước khi gửi không?
- Connection pool acquire failures có bị đếm thành other error?
- Cache verified hit ratio có rất cao không?
- Generator có thực sự phát requests không?
- Prometheus scrape/exporter có bị mất?
- Logical verification `unknown_dependency` có tăng?
- HTTP valid-request success có giảm?
- AS 429/5xx/HTTP 401 có tăng thay vì network timeouts?
- Dashboard có denominator=0/absent series mà đang tô thành 0% không?

**Không kết luận “không có outage” chỉ vì không có remote timeout sample**.

### Tình huống D — p95 tốt nhưng cross-tenant test trả 200

Đây là **security blocker**, không một tối ưu hiệu năng bình thường. Cần:

1. Dừng campaign hoặc chuyển sang isolated investigation.
2. Cố định synthetic token/tenant/route/request ID của test.
3. Xác nhận AS–RS issuer/audience/tenant contract.
4. Kiểm cache key có AS/resource/tenant/policy dimension.
5. Kiểm proxy `AuthenticationManagerResolver` / tenant route selection.
6. Kiểm domain repository `tenant_id`/owner predicate.
7. Kiểm token reuse giữa BFF tabs/requests.
8. Kiểm absence của raw secrets/PII trong error/trace.
9. Fix, thêm regression test và security owner review.
10. Không “cho phép temporarily” để load test tiếp.

### Tình huống E — throughput tăng sau thay đổi cache/retry nhưng revoke lag xấu

1. So positive cache TTL với `exp` và revoke SLO.
2. Kiểm invalidation event ordering/fencing.
3. Kiểm stale AS response reinsert race.
4. Kiểm AS replication lag/multi-region caches.
5. Kiểm session/BFF/domain role cache freshness.
6. Kiểm cached sender proof không bị reuse.
7. Khôi phục cấu hình đạt security baseline nếu cần.
8. Chạy lại revoke-to-deny test trên nhiều RS.
9. Chỉ đánh giá lại performance sau khi security gate đạt.
10. Ghi rõ trade-off để không tái diễn.

### Nguyên tắc điều tra

**Phép đo đầu tiên phải tìm ra boundary bị chậm hoặc sai; cách sửa phải giữ security invariants.** Không tắt JWT/opaque validation, audience checks, method security hay AS client authentication để có biểu đồ đẹp.

## 51. Checklist triển khai và báo cáo Load test validation

### Chuẩn bị

- [ ] Chủ đề trực tiếp là load test validation cho opaque access token RS→AS introspection.
- [ ] Có test charter, owner, security reviewer, allowed test hosts và kill switch.
- [ ] Không gửi raw production token/RS secret hoặc PII vào test artifacts.
- [ ] Synthetic AS/test datastore/tenants và token registry được dựng rõ.
- [ ] Workload có documented token diversity, reuse, active/invalid mix, scopes/audiences/tenants.
- [ ] Workload hợp lệ có owner/ACL data fixtures; POST sử dụng sandbox side effects.
- [ ] Có traffic distribution theo route, client kind, method, payload sizes và expiry.
- [ ] Có SLO thresholds, volume/time windows, exception policy và PASS/FAIL rules **trước khi chạy**.
- [ ] Có baseline trước thay đổi; pin versions, relevant config và test topology.
- [ ] Có hard rate/duration/concurrency/AS QPS caps; không gây DoS ngoài boundary.

### OAuth/token correctness

- [ ] `Authorization: Bearer` extraction theo RFC 6750, reject malformed tokens an toàn.
- [ ] `active:false` được coi verified inactive khi AS response hợp lệ; không nhầm network timeout.
- [ ] AS caller credential HTTP 401 được phân loại dependency auth failure.
- [ ] AS timeout/5xx/429/malformed `active` không tạo authenticated principal.
- [ ] AS/issuer/introspection URI được allowlist, không thử mọi AS khi gặp token unknown.
- [ ] Resource Server enforce audience, issuer, expiry, scope và tenant contract.
- [ ] Scope authorities `SCOPE_...` không tự cấp object ownership.
- [ ] Domain/method-security/DB ACL chặn cross-tenant, wrong owner và unauthorized write.
- [ ] Client-credentials vs end-user actor policy được test.
- [ ] mTLS/DPoP sender proof được test ở request hiện tại nếu sử dụng.
- [ ] Cache key phân vùng đúng AS/RS/resource/tenant/policy; không cross-context replay.
- [ ] Cache TTL không vượt `exp` và revoke freshness policy.
- [ ] Revocation-to-deny lag được đo thực qua AS/RS và invalidation.
- [ ] In-flight AS response sau revoke không reinsert stale entry khi cần fencing.
- [ ] AS outage/cache miss **fail closed**, không `permitAll()`/fake principal.

### Hiệu năng và khả năng chịu lỗi

- [ ] Offered vs achieved RPS và dropped iterations có trong báo cáo.
- [ ] Có baseline, warm cache, cold cache, expiry burst, stress/spike/soak profiles.
- [ ] Có end-to-end HTTP p50/p95/p99 theo business case.
- [ ] Có authn logical p95/p99, AS remote p95/p99 và AS server p95.
- [ ] Có AS attempts/s, cache hit/miss/expired, retry amplification.
- [ ] Remote attempts bao gồm retries, logical check chỉ một final outcome.
- [ ] Pool acquire, connect, read, overall deadline và AS errors được phân biệt bằng evidence.
- [ ] HTTP client pool size/queue/connection lifecycle được kiểm.
- [ ] AS CPU/DB/lock/IO pool và rate limit saturation có quan sát.
- [ ] Retry không vượt overall deadline và không retry inactive/RS-credential 401.
- [ ] Circuit/bulkhead rejections không bị đếm thành remote read timeouts.
- [ ] Khi breaker open, dashboard vẫn cho thấy logical unknown/HTTP impact.
- [ ] AS load aggregate across RS/tenants nằm trong approved capacity.
- [ ] Token spray được giới hạn, cache memory/metrics cardinality không nổ.
- [ ] Sau spike/outage, queue/breaker/AS QPS/latency hồi phục trong target.
- [ ] Soak test không gây thread/connection/memory leaks hoặc stale rights.

### Kiểm thử và observability

- [ ] Smoke tests raw Bearer + AS stub chạy trước khi nâng tải.
- [ ] k6 per-case expected status, không suy toàn bộ 4xx là outages.
- [ ] Negative cases có assertions **zero side effects và no leaked data**.
- [ ] Response 403/404 không tiết lộ owner/tenant/resource metadata trái quyền.
- [ ] Prometheus histogram buckets và query units được verify.
- [ ] p95/p99 được aggregate đúng; không trung bình percentiles từ pods.
- [ ] Metric denominator không trộn remote attempts với logical checks/HTTP requests.
- [ ] Không dùng raw Bearer/`client_secret`/email/`sub`/unbounded tenant ID trong metric labels.
- [ ] HTTP client/proxy/APM không log introspection form body/Authorization headers.
- [ ] Có zero vs absent/no-data/scrape monitoring.
- [ ] Synthetic canary scan đi qua HTTP response headers/body, proxy logs, traces và k6 report.
- [ ] AS outage injected có metric unknown, no principal, no business handler.
- [ ] Test concurrency/singleflight/expiry race và reused thread security context.
- [ ] Test fallback policy: không stale-while-error vô hạn, không bypass audience.
- [ ] Security tests vẫn chạy khi AS, Spring Security, HTTP client hoặc cache version upgrade.

### Đánh giá và release gate

- [ ] Từng acceptance criterion có observed value, timestamp, sample count và nguồn metric.
- [ ] Tổng kết `PASS/FAIL/INCONCLUSIVE/ABORTED` dựa trên dữ liệu thực.
- [ ] Bất kỳ unauthorized 2xx/write hoặc token leakage → **security FAIL**.
- [ ] Không đạt load mục tiêu vì generator giới hạn → **không PASS capacity**.
- [ ] Cache tăng performance nhưng phá revoke SLO → **không PASS release**.
- [ ] Đã nêu khác biệt staging vs production và giới hạn AS stub.
- [ ] Có root-cause hypotheses backed by metrics, fixes, owner, retest plan.
- [ ] Có rollback nếu security/availability regression vượt mức.
- [ ] Các biểu đồ tốt không được dùng để che thiếu proof về authorization correctness.

### Mẫu báo cáo tối thiểu

| Thành phần | Cần điền sau test |
|---|---|
| Run ID / environment | Unique run ID, approved target topology |
| Code/config revision | RS, AS, gateway, cache, timeout/retry revisions |
| Workload | Duration, offered/achieved RPS, VUs, unique token set, valid/invalid ratios |
| AS | Inbound introspection QPS, remote attempt/s, 401/429/5xx/timeouts, p95/p99 |
| RS | Valid success %, HTTP p95/p99, authn p95/p99, pool/CPU/GC |
| Resilience | Cache hit%, retry amplification, circuit/bulkhead state, recovery |
| Security | Wrong audience/tenant denied, ACL no-side-effect, revoke lag, no token leak |
| Data validity | Exporter health, histogram coverage, sample size, dropped iterations |
| Result | PASS / FAIL / INCONCLUSIVE / ABORTED by criterion |
| Follow-up | Owner, fix, retest requirement, rollback, risk acceptance (nếu có) |

## 52. 30 câu hỏi tự kiểm tra

**1. “Load test validation” khác “benchmark p95” ở điểm nào?**

Nó yêu cầu kiểm throughput, tails, reliability và **authorization correctness** theo tiêu chí chấp nhận rõ ràng; không chỉ một phép đo latency.

**2. Vì sao opaque token có bài toán performance khác JWT?**

RS thường cần RFC 7662 introspection hoặc cache đã xác minh; JWT access token có thể validate cục bộ theo signature/claims và JWKS trust. Cần so sánh với cùng security requirements.

**3. AS trả `active:false` khi introspection có phải timeout không?**

Không. Đó là response protocol đã có kết luận token không active/không available với caller context; không phải lỗi mạng.

**4. AS timeout có thể tạo `SCOPE_orders:read` để service không lỗi không?**

Không. Không có verified state, không tạo authenticated principal. Nếu cache miss/expired, fail closed.

**5. Tại sao một token dùng lặp lại 1.000 lần/s chưa chứng minh AS capacity?**

Nó có thể liên tục cache hit và gần như không gọi AS. Cần workload nhiều unique tokens/cache cold/miss theo profile.

**6. AS attempts/s có thể ước lượng bằng công thức nào?**

API RPS × logical checks/request × (1−verified cache hit ratio) × remote attempts per miss. Chỉ là ước lượng, phải so với measurements.

**7. Little's Law viết như thế nào?**

\(L=\lambda W\): trung bình số công việc đang trong subsystem bằng throughput × thời gian bình quân trong subsystem, với boundary và điều kiện ổn định phù hợp.

**8. Nếu AS latency tăng 5×, connection pool có thể bị ảnh hưởng gì?**

In-flight concurrency, pool wait và queue có thể tăng; nếu pool limit thấp có thể timeouts/rejections.

**9. Cache warm và cold khác nhau trong load test như thế nào?**

Warm có verified cache hits cao; cold phải gọi AS cho nhiều token. Cần đo cả hai vì production có starts/expiries.

**10. Vì sao tăng positive cache TTL từ 5 giây lên 15 phút có thể nguy hiểm?**

Dù giảm AS QPS/latency, token bị revoke có thể tiếp tục được chấp nhận lâu hơn revoke SLO nếu không có invalidation.

**11. `exp` của token tác động thế nào tới cache TTL?**

Một cached introspection response không được dùng quá token expiration theo contract; effective TTL phải ≤ thời gian đến `exp` khi exp có trong response.

**12. Token spray workload phải được thực hiện ở đâu?**

Chỉ trong môi trường được phép/cô lập với hard caps; không dùng như tấn công AS công cộng hoặc tenant production.

**13. Singleflight cache giúp gì trong concurrency?**

Coalesce nhiều misses cùng token+context thành ít remote calls hơn; phải giữ deadline, no stale allow và không share cross-AS/resource.

**14. Tại sao retry amplification phải đo theo remote attempts?**

Một logical validation có thể gửi nhiều HTTP introspection calls. Nếu chỉ đếm logical checks sẽ đánh giá thiếu AS pressure.

**15. Vì sao không retry `active:false` như lỗi 5xx?**

Đó là verdict hợp lệ từ AS, không phải transient dependency failure; retry có thể gây tải dư và không biến token thành active.

**16. Circuit breaker open có khiến remote timeout counter giảm không?**

Có, vì không gửi outbound calls. Logical unknown/HTTP failure có thể vẫn tăng; không coi timeout=0 là khỏe.

**17. AS HTTP 401 do RS client secret sai có phải access token expired không?**

Không. Đó là lỗi RS caller authentication; phải phân biệt với invalid access token.

**18. Vì sao 401/403 có thể là success của load test?**

Khi test case cố tình dùng revoked/wrong-audience/missing-scope token và kỳ vọng deny, việc deny là hành vi bảo mật đúng.

**19. Nhưng có được bỏ qua mọi 401 khi tải tăng không?**

Không. Một valid request trả 401 ngoài dự kiến có thể là lỗi xác thực/availability; phải assert expected outcome **theo từng case**.

**20. k6 `dropped_iterations` cho biết gì?**

Generator không thể bắt đầu đủ iterations theo arrival-rate profile; offered target load có thể không được đạt.

**21. “Coordinated omission” ảnh hưởng kết quả thế nào?**

Client closed-loop giảm offered load khi SUT chậm, làm latency phân phối đo được có thể che thời gian chờ đáng lẽ xuất hiện ở arrival-rate workload.

**22. Đánh giá p95 AS và p95 RS có cần cùng boundary không?**

Có. AS server processing khác RS remote attempt và HTTP end-to-end. Phải định nghĩa từng boundary trước khi so.

**23. Vì sao không lấy trung bình p99 của nhiều pods?**

Percentile không cộng tuyến tính; muốn cluster percentile, aggregate histogram buckets rồi tính quantile theo phương pháp hợp lệ.

**24. Nếu AS 503, RS nên trả token active:false để client đổi token không?**

Không. AS 503 là unknown dependency, không phải verdict inactive. RS phải fail closed và map public error an toàn theo contract.

**25. Token đúng audience và scope có đủ được xem Order của người khác không?**

Không. Vẫn cần tenant membership/owner/ACL và các policy object-level.

**26. Tại sao `@PostAuthorize` trên write có thể gây lỗi dù HTTP 403?**

Method body đã chạy trước post-check, có thể đã tạo payment/event/DB effect. Denied write phải được chặn **trước side effect**.

**27. Sender-bound mTLS/DPoP token có cần kiểm proof khi cache hit không?**

Có. Introspection cache chỉ giữ metadata đã xác minh; sender proof gắn với request hiện tại vẫn phải kiểm.

**28. Một report 0 timeout nhưng toàn 429 có PASS không?**

Không tự động. Valid-request availability và capacity target có thể fail; rate limit là behavior riêng, không chứng minh hệ thống phục vụ target load.

**29. Điều gì khiến kết quả INCONCLUSIVE thay vì PASS/FAIL?**

Ví dụ load generator không đạt offered RPS, telemetry mất dữ liệu, AS stub không đại diện AS thật cho mục tiêu đã tuyên bố, sample size thiếu hoặc test fixture không đúng.

**30. Điều kiện cuối cùng để công bố load test validation PASS là gì?**

Tải đạt và được đo đúng; performance/SLO đạt; OAuth introspection và authorization đúng dưới tải; không fail-open, không unauthorized side effects, đáp ứng expiry/revoke/cache/sender binding và không lộ token/PII.

## Ghi nhớ

**Load test validation cho opaque access token phải chứng minh hệ thống vừa nhanh, vừa đúng và an toàn.** Đừng chỉ đo API RPS hoặc p95 khi đang dùng một token hot-cache. Hãy mô hình hóa **unique token count, cache hit/miss, remote AS attempts, retry amplification, timeout budgets, connection pools, AS capacity, valid vs invalid traffic**. Phân biệt load generator offered/achieved throughput và giữ SLO có sample/measurement boundaries rõ.

**OAuth semantics và authorization không được hy sinh cho hiệu năng.** AS `active:false` theo RFC 7662 khác timeout/5xx/AS client credential 401. Cache metadata chỉ có giá trị khi đã verified, còn TTL/`exp`, đúng issuer/audience/tenant/policy; revocation freshness phải được đo riêng. Khi AS unknown và cache miss/expired, RS **fail closed**; phải kiểm zero unauthorized 2xx/write, wrong audience, insufficient scope, domain ACL và mTLS/DPoP proof nếu dùng.

**Một bài test hoàn chỉnh có kết quả kiểm chứng được:** test charter, workload profile, k6 scenario với per-case expected outcomes, AS HTTP stub hoặc AS test topology, metrics/PromQL, fault injection, soak/cold/spike, revoke event, synthetic canary privacy checks và báo cáo **PASS/FAIL/INCONCLUSIVE** theo từng gate. Không gọi “PASS” nếu p99 đẹp nhưng AS outage fail-open hoặc token revoked vẫn có quyền quá security SLO.

### Tài liệu tham khảo

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): introspection `active`, metadata, AS caller authorization và caching trade-offs.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer header/HTTP error semantics và bảo vệ token.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700): audience restriction, token handling, security recommendations.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation endpoint và token state.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource/audience indicators và tenant-aware resource URIs khi cần.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): downstream audience/delegation trong nhiều services.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS-bound token checks.
- [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained proof validation và replay protection.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): `OpaqueTokenIntrospector`, Spring authentication/authority mapping.
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): `@PreAuthorize`, object-level authorization.
- [Spring Boot — Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer, JVM/HTTP/client metrics và exporters.
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): Timer, histogram/percentile semantics.
- [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/): percentile calculations và aggregation.
- [Prometheus — Querying Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `histogram_quantile`.
- [Grafana k6 — Scenarios](https://grafana.com/docs/k6/latest/using-k6/scenarios/): executors, VUs, arrival-rate workloads.
- [Grafana k6 — Constant arrival rate](https://grafana.com/docs/k6/latest/using-k6/scenarios/executors/constant-arrival-rate/): offered rate, preallocated VUs, dropped iterations.
- [Grafana k6 — Thresholds](https://grafana.com/docs/k6/latest/using-k6/thresholds/): explicit acceptance thresholds.
- [Grafana k6 — HTTP expected response](https://grafana.com/docs/k6/latest/javascript-api/k6-http/setresponsecallback/): expected vs failed HTTP response classifications.
- [OpenTelemetry — Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/): trace/metric attributes và privacy review.
- [Little's Law — introductory explanation (Wikipedia)](https://en.wikipedia.org/wiki/Little%27s_law): \(L=\lambda W\), queueing interpretation.

**Ghi chú áp dụng:** Các RPS, p95/p99, SLO, token fixture, k6 scripts, Java pseudo-tests và metric names trong bài là minh họa; không phải kết quả chạy benchmark thật. Cần xác minh theo các phiên bản k6, Spring Security, Spring Boot, AS, HTTP client và observability stack cụ thể, nhất là header casing, timer histogram availability, concurrency, client authentication và revoke freshness. Bài Markdown này hoàn tất **soạn nội dung STEP 4**; **chưa chạy build/load-test hoặc Content QA chuyên môn STEP 6**.












