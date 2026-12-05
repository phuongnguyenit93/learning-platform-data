# Đo hiệu quả cache cho OAuth 2.0 Opaque Token Introspection

## 1. Vì sao đo hiệu quả introspection cache khó hơn đo hit ratio?

Một **Resource Server (RS)** nhận OAuth 2.0 **opaque access token** thường cần gọi **Authorization Server (AS)** qua token introspection (RFC 7662) để xác minh trạng thái và metadata. Khi lượt request lớn, gọi HTTP tới AS cho mỗi request có thể tăng độ trễ, tạo áp lực network/CPU/database và khiến API phụ thuộc availability của AS.

Một lớp introspection cache có thể giảm tải: cùng một access token đã được AS xác minh active, RS giữ **verified snapshot** trong thời hạn được policy cho phép và tái sử dụng ở những requests kế tiếp. Câu hỏi quan trọng không phải chỉ là:

> "Cache hit ratio có cao không?"

Mà phải là:

> **"Cache tiết kiệm được bao nhiêu thời gian và chi phí, trong khi vẫn duy trì các ranh giới xác thực, audience/scope, expiry và revocation SLO?"**

Ví dụ đối lập:

- **Cache A:** hit ratio 96%, API p99 giảm rõ; nhưng vẫn chấp nhận token bị thu hồi sau 30 giây, trong khi yêu cầu của sản phẩm là 5 giây → **không đạt**.
- **Cache B:** hit ratio 65%, API p99 cải thiện vừa phải; token bị revoke được từ chối trong 3 giây, không kéo dài `exp`, ít memory và không bị thundering herd → **có thể tốt hơn**.
- **Cache C:** hit ratio 99% vì lưu negative responses từ hàng triệu token giả; AS load không giảm đáng kể cho legitimate traffic, Redis đầy và metrics bị attacker thao túng → **không hiệu quả thực sự**.

Vì vậy, đo cache cần một **scorecard đồng thời về performance, availability, security, correctness, chi phí và vận hành**.

Bài học thuộc chương **Introspection caching**, đề mục **Đo hiệu quả cache**, của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. Phạm vi là opaque access token trong OAuth 2.0, sự khác biệt với JWT, cách Resource Server xác minh bằng introspection và quản lý scope, audience, thời hạn, thu hồi, caching và khả năng chịu lỗi.

> **Quy tắc cốt lõi:** Không được tăng hit ratio bằng cách kéo dài validity của token ngoài `exp`, vượt revocation budget, dùng snapshot sai issuer/audience hoặc cache AS timeout như `active=false`. Mọi "tối ưu" như vậy phải bị tính là **lỗi bảo mật**, không phải thành công về cache.

## 2. Mục tiêu học tập

Sau bài này, người học có thể:

1. Định nghĩa cache hit/miss/bypass/expired/stale/revalidated và điểm đo nhất quán.
2. Tính **positive/negative hit ratios**, effective AS call reduction, avoided call ratio, cache admission và eviction rates.
3. Tính latency p50/p95/p99, end-to-end request latency và time spent ở remote HTTP.
4. Ước lượng network/AS/RS cost, memory và connection-pool savings.
5. Tách ảnh hưởng **workload mix, traffic skew, cache warmup, retries, single-flight** khỏi hiệu ứng cache.
6. Đo riêng L1 local cache, L2 distributed cache và toàn bộ pipeline.
7. Xác định cách đo **revocation effective delay** và **expired-token acceptance**.
8. Thiết kế kiểm thử phân biệt false positive (token không được chấp nhận vẫn qua) với false negative (token hợp lệ bị từ chối).
9. Theo dõi AS outage, stale cache, cache key collisions, multi-tenant/issuer/audience isolation.
10. Dùng Micrometer, Prometheus/Grafana với low-cardinality labels để quan sát production an toàn.
11. Viết PromQL cho hit ratio, AS requests per protected request, failure/latency distributions.
12. Thiết kế controlled experiment baseline → canary → rollout, benchmark/chaos và tiêu chí rollback.
13. Tạo dashboard/on-call alerts cân bằng performance và security.
14. Báo cáo hiệu quả bằng số có mẫu số rõ, khoảng thời gian rõ và assumptions.
15. Hiểu vì sao việc cache thành công không thay thế route/object authorization hoặc sender-constrained proofs.

**Phạm vi phiên bản:** Các snippet minh họa dùng Java 17+, Spring Boot 3.x, Spring Security 6.x, Micrometer/Prometheus theo các API thông dụng. Chúng cần được compile/test theo exact version và không mặc định Spring Security opaque introspection tự có cache. Với WebFlux, stack filter/client là reactive và cần instrumentation tương ứng.

## 3. Bốn câu hỏi cần trả lời trên cùng một dashboard

Một kết luận hữu ích nên trả lời đồng thời:

| Chiều đánh giá | Câu hỏi | Chỉ số trung tâm |
|---|---|---|
| **Tốc độ** | Request của người dùng nhanh lên bao nhiêu, đặc biệt tail latency? | API p50/p95/p99; authn p95/p99; cache-hit latency. |
| **Giảm tải AS** | Bao nhiêu lần introspection thực được tránh? | AS calls/eligible request; absolute AS QPS; saved calls/s. |
| **Hiệu suất tài nguyên** | Cần bao nhiêu RAM/CPU/network/connection/pool cho mức lợi đó? | Hit per MB; eviction/churn; bytes/connection; cost/1k requests. |
| **An toàn/đúng đắn** | Có cấp quyền cho token expired/revoked/sai audience không? | Revocation SLO, stale-accept tests, expired acceptance = 0, trust isolation tests. |

Phải thêm **mức tin cậy số đo**: sampling, thời gian, traffic mix, regions, AS incidents và điều kiện thí nghiệm.

## 4. Luồng request và nơi tạo ra cache outcomes

```mermaid
flowchart TD
    C[OAuth Client: Authorization Bearer T] --> RS[Resource Server]
    RS --> V[Bearer token resolution / authentication]
    V --> POL{Protected route cache-eligible?}
    POL -->|No: fresh-only| AS[Trusted AS /token introspect]
    POL -->|Yes| K[Derive protected cache key from T + trusted context]
    K --> L1{L1 local lookup}
    L1 -->|Usable positive| AUTH[Validate policy then authz]
    L1 -->|Miss| L2{L2 distributed lookup}
    L2 -->|Usable positive| AUTH
    L2 -->|Miss| F{Single-flight / in-flight}
    F -->|Join| WAIT[Wait within deadline]
    WAIT --> AUTH
    F -->|Owner| AS
    AS --> RESP{AS response}
    RESP -->|active=true| META[Check issuer/audience/type/exp and cache TTL]
    META --> PUT[Store verified snapshot, bounded deadline]
    PUT --> AUTH
    RESP -->|active=false| DENY[Deny; negative cache if allowed]
    RESP -->|429/5xx/timeout| ERR[Dependency unavailable; fail closed or permitted verified fallback]
    AUTH --> OBJECT[Scope, tenant, object / sender proof policy]
    OBJECT -->|Allowed| OK[Business API response]
    OBJECT -->|Denied| DENY
```

**Phân biệt nơi phát sinh số đo:**

- Cache lookup ≠ authorization decision.
- L1 hit, L2 hit và effective hit (không gọi AS) không đồng nhất.
- Single-flight waiter không nhất thiết là cache hit.
- AS remote call có thể xảy ra nhiều hơn một lần do bounded retry.
- `active=true` từ AS không tự đủ để cho qua: audience/scope/object policy còn phải đạt.
- Cache stale/revoked snapshot có thể nằm trong store nhưng **không được tính usable hit**.

## 5. Định nghĩa sự kiện đo lường không mơ hồ

| Outcome | Ý nghĩa chính xác | Có dùng cache để authenticate? |
|---|---|---|
| `HIT_POSITIVE_VALID` | Có verified active snapshot, TTL/exp/trust/revoke rules đạt. | Có thể, sau authorization checks. |
| `HIT_NEGATIVE_VALID` | Có confirmed inactive snapshot vẫn trong negative TTL. | Không, chỉ deny nhanh. |
| `MISS_ABSENT` | Chưa có entry cho protected key. | Không. |
| `MISS_EXPIRED` | Entry có nhưng quá `cacheNotAfter` hoặc token `exp`. | Không. |
| `MISS_POLICY_REJECTED` | Entry có nhưng thiếu provenance/sai issuer/aud/type/tenant hoặc freshness tier. | Không. |
| `MISS_REVOKED` | Known revoke/tombstone override cached positive. | Không. |
| `BYPASS_FRESH_REQUIRED` | Route yêu cầu online verification, không được dùng cache. | Không. |
| `BYPASS_NO_TOKEN` | Không có Bearer token. | Không lookup token cache. |
| `BYPASS_MALFORMED` | Bearer header/parser từ chối trước lookup. | Không. |
| `COALESCED_WAIT` | Request chờ in-flight introspection của request khác. | Không phải regular cache hit. |
| `REMOTE_VERIFIED_ACTIVE` | Trusted AS trả active=true đúng schema/policy. | Có thể ghi positive snapshot. |
| `REMOTE_CONFIRMED_INACTIVE` | Trusted AS trả Boolean active=false. | Có thể ghi bounded negative. |
| `REMOTE_DEPENDENCY_ERROR` | AS 429/5xx/timeout/TLS/network lỗi, chưa có token-state result. | Không coi inactive. |
| `FALLBACK_VERIFIED_SNAPSHOT` | Khi remote unavailable, dùng snapshot trước đó còn hạn theo policy. | Có, trong phạm vi giới hạn. |

Đây là **taxonomy nội bộ đề xuất**, không phải error enum chuẩn của Spring.

### 5.1. Hit được tính tại bước nào?

Một request lookup L1 ra entry nhưng **sai audience** hoặc quá `exp` không phải `HIT_POSITIVE_VALID`. Có thể ghi `lookup_found_total` riêng, nhưng quyết định dùng cache phải theo **usable/effective hit**.

### 5.2. Inactive không phải authenticated cache hit

`HIT_NEGATIVE_VALID` thường giảm một AS request bằng cách deny token nhanh, nhưng **không chứng minh xác thực thành công**. Trộn positive và negative hits sẽ khiến hit ratio nhìn cao bất thường trong token-spray attacks.

### 5.3. Cache bypass không phải miss

Fresh-required admin route không được dùng cache, nên tính `BYPASS_FRESH_REQUIRED`. Nếu đưa nó vào mẫu số hit ratio của eligible lookups sẽ khiến cache bị đánh giá thấp không chính đáng; nhưng phải đưa nó vào **overall AS load**.

## 6. Cần cố định mẫu số trước khi viết dashboard

Ký hiệu trong một cửa sổ thời gian cụ thể:

- \(R\): tổng protected requests đi qua RS authentication path.
- \(E\): requests **đủ điều kiện** lookup cache theo policy.
- \(H_p\): usable positive cache hits.
- \(H_n\): usable negative cache hits.
- \(M\): eligible cache misses (gồm absent, expired, policy reject).
- \(B\): bypass vì fresh-only/missing/malformed theo danh mục riêng.
- \(C\): coalesced waiters được phục vụ bằng kết quả chung, nếu metric riêng.
- \(A\): số **outbound HTTP introspection attempts** thực đến AS (gồm retry).
- \(U\): số unique remote verification operations/logical call groups.

Nếu dùng **một outcome chính mỗi eligible request**, cần design accounting sao cho:

\[
E = H_p + H_n + M + C
\]

Ở đây `C` dành cho các requests chờ kết quả in-flight và không lặp lại cache hit/miss nếu chọn mô hình phân loại này. Trong implementation khác có thể đếm `C` như subset của `M`; **phải công khai định nghĩa** và không cộng chồng.

### 6.1. Positive hit ratio

\[
\mathrm{PositiveHitRatio} =
\frac{H_p}{E}
\]

Cho biết xác suất một eligible protected request sử dụng **verified active snapshot**. Đây là số quan trọng đối với genuine API traffic.

### 6.2. Total cache hit ratio

\[
\mathrm{TotalHitRatio} =
\frac{H_p+H_n}{E}
\]

Dùng khi phân tích remote call avoidance, nhưng không được coi như "tỷ lệ requests được xác thực". Nếu có bot token spray, `H_n` có thể chiếm đa số.

### 6.3. Miss ratio

\[
\mathrm{EligibleMissRatio} = \frac{M}{E}
\]

Trong cách hạch toán `C` riêng, \(\mathrm{PositiveHitRatio}+\mathrm{NegativeHitRatio}+\mathrm{EligibleMissRatio}\) có thể nhỏ hơn 1 vì có waiters. Không ép tổng bằng 100% nếu taxonomy không đảm bảo partition.

### 6.4. Effective AS request rate

\[
\mathrm{ASAttemptsPerProtectedRequest} =
\frac{A}{R}
\]

Một cấu hình có retries có thể `A/R > 1`. Đây là phép đo workload thực, không chỉ định hit ratio.

### 6.5. AS call reduction theo baseline

\[
\mathrm{RemoteAttemptReduction} =
1 -
\frac{A_{\mathrm{cache}}/R_{\mathrm{cache}}}
{A_{\mathrm{baseline}}/R_{\mathrm{baseline}}}
\]

Công thức chỉ có ý nghĩa khi **đã chuẩn hóa traffic mix và path/token reuse**, đồng thời baseline policy/AS conditions tương đồng. Không so hai ngày khác nhau mà bỏ qua lượng anonymous/malformed traffic.

### 6.6. Số lần gọi đã tránh được

\[
\mathrm{AvoidedAttemptsPerSecond}
\approx \mathrm{BaselineExpectedAttemptsPerSecond}
-\mathrm{ObservedAttemptsPerSecond}
\]

Từ `A` không suy tuyệt đối số lần tránh được nếu baseline chưa chuẩn, retries/single-flight/AS errors khác nhau.

## 7. Ví dụ số: hit ratio cao nhưng phải xem AS và revoke

Giả sử 60 giây có **60.000 protected requests** (trung bình 1.000 RPS). Trong đó:

| Nhóm | Requests | Ghi chú |
|---|---:|---|
| Eligible cache requests `E` | 48.000 | Low-risk routes. |
| Positive usable hits `H_p` | 34.800 | Verified active snapshot. |
| Negative usable hits `H_n` | 1.200 | Confirmed inactive denied. |
| Eligible misses `M` | 9.600 | Có thể phải gọi AS. |
| Coalesced waiters `C` | 2.400 | Chờ 1 remote operation chung. |
| Bypass fresh-required | 12.000 | Critical routes phải gọi AS. |
| **Tổng protected `R`** | **60.000** | 48.000 + 12.000. |

Các số này giả định `E=H_p+H_n+M+C`.

**Positive hit ratio:** \(34800/48000=72{,}5\%\).

**Total hit ratio:** \(36000/48000=75\%\).

**Eligible miss ratio:** \(9600/48000=20\%\).

**Coalesced requests:** \(2400/48000=5\%\).

Nếu remote logical operations thực là `9.600 misses + 12.000 fresh-only = 21.600` và có **432 retry attempts**, tổng HTTP attempts tới AS là **22.032/60s = 367,2 attempts/s**. Đối với baseline "mỗi request gọi AS một lần, không retry" giả định **1.000 attempts/s**, mức giảm tương đối xấp xỉ **63,3%**.

**Nhưng đây mới là hiệu năng:** Nếu 60.000 requests có 1 token vừa revoke bị cache chấp nhận quá SLO, cache **không đạt** yêu cầu bảo mật dù giảm 63,3% AS calls. Và baseline giả định cần được **thẩm định**; thực tế baseline có thể đã có L1 cache hoặc single-flight.

### 7.1. Tại sao cần nhóm theo tenant/route/region?

Con số 72,5% tổng có thể che:

- Tenant A: 95% positive hits, latency rất tốt.
- Tenant B: 20% hits vì token turnover cao, p99 vẫn tệ.
- Admin route: 0% hits theo **thiết kế an toàn**, không phải bug.
- Region 1: L1 warm; Region 2: cache cold sau deploy.

Một dashboard chỉ có global ratio có thể khuyến khích tối ưu sai hướng.

## 8. Thước đo hiệu năng: không dừng ở trung bình

Một số metrics nên thu:

| Chỉ số | Điểm đo | Ý nghĩa |
|---|---|---|
| `authn_total_duration` | Từ khi bắt đầu Bearer authentication tới outcome. | Latency thật người dùng chịu cho authentication stage. |
| `cache_lookup_duration` | L1/L2 lookup và policy validation. | Cache hit có thực sự nhanh? |
| `remote_introspection_duration` | Outbound HTTP tới AS gồm/không gồm retry theo metric. | AS/network latency. |
| `cache_deserialization_duration` | L2 JSON/protobuf → verified snapshot. | Chi phí deserialize, schema compatibility. |
| `policy_validation_duration` | Check exp/issuer/aud/epoch/authorization metadata. | Không bỏ policy chỉ để giảm latency. |
| `api_total_duration` | End-to-end HTTP API request. | Trải nghiệm tổng thể. |
| `connection_acquire_duration` | Pool wait trước remote HTTP. | Pool saturation/cascade. |
| `singleflight_wait_duration` | Time chờ request chung. | Concurrency coordination overhead. |

### 8.1. Quantiles cần ưu tiên

- **p50:** median.
- **p90/p95:** phần lớn người dùng, cảnh báo tail xu hướng.
- **p99/p99.9:** phần đuôi, quan trọng khi AS timeout làm một số requests kéo dài.

Ví dụ:

```text
Authn latency p50:  2 ms
Authn latency p95: 18 ms
Authn latency p99: 410 ms
```

Không báo “cache làm authn chỉ mất 2 ms” mà bỏ qua 1% requests phải đợi 410 ms.

### 8.2. Tránh lấy trung bình của p99

p99 trên từng instance/region rồi tính trung bình **không bằng** p99 toàn bộ requests. Dùng histogram buckets cộng được, với cùng bucket boundaries và window. Client-side precomputed percentiles thường không thể tổng hợp trực tiếp.

### 8.3. Quantile và bucket resolution

`histogram_quantile` trên Prometheus histogram là ước lượng dựa vào bucket boundaries; với buckets thô gần SLO (ví dụ 100ms), p99 có thể không đủ chính xác. Chọn service-level bucket boundaries trước theo latency SLO.

### 8.4. Hiệu ứng Amdahl

Nếu introspection chiếm 5% latency của request vì DB query mất 1s, giảm authn 10ms chưa chắc giảm API p99 đáng kể. Phải đo **end-to-end user-visible latency**, không chỉ cache lookup.

## 9. L1/L2 cache: đo từng tầng và effective hit

Một RS có thể dùng:

```text
Bearer request
    |
    v
L1 in-process cache (microseconds)
    | miss
    v
L2 Redis/cluster cache (network + serialization)
    | miss
    v
AS HTTP introspection
```

Dùng ba nhóm metrics:

- L1: `l1_lookup_total{outcome=hit|miss|expired}` và `l1_lookup_duration`.
- L2: `l2_lookup_total{outcome=hit|miss|expired|error}` và `l2_lookup_duration`.
- Overall: `effective_verified_hit_total` cho requests **không cần AS**, sau full policy validation.

### 9.1. Không cộng L1 hit ratio với L2 hit ratio

L2 chỉ được lookup sau L1 miss. Ví dụ:

```text
100 requests
  L1 hit: 60
  L1 miss: 40
  Trong 40 L1 miss:
    L2 hit: 30
    L2 miss: 10
```

- L1 hit ratio trên tất cả = 60/100 = 60%.
- L2 conditional hit ratio = 30/40 = 75%.
- Effective hit ratio = (60+30)/100 = **90%**.

**60% + 75% = 135%** là phép tính sai.

### 9.2. L2 hit ≠ usable positive hit nếu policy invalid

Nếu Redis trả entry có `exp` đã qua hoặc `aud` không khớp, hãy ghi `l2_lookup_found` nhưng **không cộng `effective_verified_hit`**. Metadata bị cache không tự chứng minh quyền.

### 9.3. Cache promotion có thể kéo dài TTL sai

Khi lấy snapshot từ L2 lên L1, **giữ original immutable deadline**. Không viết lại L1 TTL thành "5 giây từ lúc promote" nếu entry chỉ còn 1 giây.

### 9.4. Cache thừa hai tầng

L1 hit tăng nhưng Redis L2 vẫn bị overload do invalidation cross-node? Đo RPC count, replication traffic, invalidation lag và memory ở từng tầng để biết có đáng giữ L2 không.

## 10. Hit ratio theo token lifecycle và traffic pattern

**Token reuse pattern** quyết định lợi ích cache:

| Workload | Dự kiến hit behavior | Rủi ro đo sai |
|---|---|---|
| Một user gọi 100 API requests trong token TTL. | Nhiều hits nếu cache warm. | Nếu đo tests một token, hit ratio quá đẹp. |
| Hàng triệu máy gọi mỗi token 1 lần. | Hit ratio thấp. | Không phải lỗi cache implementation. |
| SPA refresh token/access token thường xuyên. | Warmup misses theo token đổi mới. | Không tách issuance rate/token churn. |
| M2M Client Credentials token tái sử dụng. | Hit ratio có thể rất cao. | Audience/Client separation quan trọng. |
| Bot gửi random invalid token. | Negative-cache churn cao, ít reuse. | Hit ratio tổng bị ảnh hưởng bởi attack traffic. |
| Rolling deployment restart RS nodes. | L1 cold starts. | So số trước/sau deploy có thể lệch. |
| Region failover hoặc autoscaling. | Cache warm/cold không đều. | Aggregate giấu region kém. |

### 10.1. Đo token churn mà không ghi token

Có thể tính **distinct protected keyed token fingerprints** qua sketch/counters có giới hạn và protected processing, không log raw token/HMAC fingerprint như metric labels. Xem xét privacy, retention, re-identification và độ chính xác của cardinality estimator.

### 10.2. Luật phân phối không đồng đều

Token popularity thường có **heavy hitters**: vài tokens chiếm nhiều requests. Caching có lợi lớn với tập này; nhưng cần rate limit để một token bị lạm dụng không chiếm mọi cache capacity.

### 10.3. Cold-start vs steady-state

Cùng cấu hình TTL, hit ratio 10% trong 60 giây sau rollout và 90% sau 20 phút có thể cùng đúng. Mọi report cần ghi **warmup window** và **steady-state window** riêng.

## 11. Cache miss cost và "đắt" tới mức nào?

Không phải miss nào cũng có cùng cost:

```text
MISS_ABSENT, AS healthy       => ~1 HTTP call
MISS_EXPIRED, AS healthy      => ~1 HTTP call
MISS_POLICY_REJECTED          => ~1 HTTP call hoặc immediate deny theo policy
MISS_ABSENT, AS unhealthy     => retries/timeout hoặc fail-fast
MISS coalesced with inflight  => waiter, không phát thêm HTTP
BYPASS_FRESH_REQUIRED         => ~1 HTTP call theo policy
```

### 11.1. Weighted miss cost

\[
\mathrm{ExpectedAuthnCost} =
P(H)\,C_H +
P(M)\,C_M +
P(C)\,C_C +
P(B)\,C_B
\]

Trong đó \(C_H,C_M,C_C,C_B\) là độ trễ/chi phí được đo cho từng loại; các xác suất phải là **partition của cùng population**. Đây là công thức kỳ vọng, không thể thay p99 bằng phép nhân xác suất đơn giản.

### 11.2. Vì sao cần đo miss latency khi AS outage?

Một cache rất nhanh trên hit nhưng có miss phải chờ 5s có thể làm p99 tăng nặng. Ưu tiên timeout/overall budget/circuit breaker để giới hạn tác động miss, **không tăng TTL vô hạn** để che.

## 12. AS call suppression: tách cache, single-flight và retry

Đo số HTTP requests thực đến AS:

```text
AS HTTP attempts = primary attempts + retries
                   + shadow-validation attempts
                   + explicit probes
```

Có thể các nguồn khác không phục vụ user request trực tiếp; cần phân loại `purpose=production|shadow|probe` bằng low-cardinality labels.

### 12.1. Miss suppression do single-flight

20 requests cùng T đến lúc cache hết TTL:

- Không single-flight: có thể gọi AS 20 lần.
- Có single-flight: 1 request owner gọi AS, 19 waiters chờ.
- Cache hit ratio có thể vẫn 0 trong cold burst, nhưng **AS attempt reduction lớn**.

Vì vậy phải đo `singleflight_join_total` và `logical_remote_verifications_total` riêng, tránh quy toàn bộ kết quả cho cache.

### 12.2. Retry amplification

Nếu AS 503, RS có 2 retries cho mỗi logical call:

```text
logical remote verifications = 100/s
HTTP attempts to AS          = 300/s
retry amplification          = 3.0 attempts/logical verification
```

Cache hit ratio không mô tả được retry storm. Dùng ratio `attempts/logical remote calls` và cảnh báo nếu tăng.

### 12.3. Circuit breaker

Breaker OPEN giảm AS attempts nhưng **không phải cache tiết kiệm thành công** nếu một phần requests bị fail closed. Phân biệt:

- Saved by cache.
- Suppressed by single-flight.
- Suppressed by breaker/load shedding.
- Not attempted because no token/freshness policy.

Nếu chỉ báo "AS traffic giảm 90%" trong AS outage, có thể đó là **không phục vụ được user**, không phải tối ưu cache.

## 13. Đo đúng positive cache và negative cache

### 13.1. Positive caching

`active=true` từ AS, verified context và TTL hợp lệ. Metrics chính:

- `positive_cache_hit_total`.
- `positive_cache_store_total`.
- `positive_cache_expired_total`.
- `positive_cache_policy_rejected_total`.
- `positive_cache_age_seconds` khi hit.
- `positive_cache_ttl_remaining_seconds` khi hit.
- `positive_cache_size`, `evictions_total`.

### 13.2. Negative caching

`active=false` đã được AS xác nhận, lưu bounded TTL/capacity nếu policy cho phép. Metrics:

- `negative_cache_hit_total`.
- `negative_cache_store_total`.
- `negative_cache_evictions_total`.
- `negative_cache_distinct_admissions_total` (coarse).
- `negative_cache_memory_bytes`.

**Không** negative-cache timeout/AS 401 caller/429/5xx thành confirmed inactive. Ngược lại, cache active khi AS trả `active=false` là lỗi nghiêm trọng.

### 13.3. Một số phép đo không được diễn giải nhầm

Negative hit ratio 95% có thể đến từ **một token rác bị spam**, không thể hiện legitimate users được hưởng lợi. Positive hit ratio tăng nhưng denied due to stale token cũng không được xem là tốt.

### 13.4. DoS qua negative cache

Attacker tạo 10 triệu random token strings khiến cache lưu 10 triệu entries. Dù mỗi entry 100 B, 1 GB chỉ là payload sơ bộ, chưa tính overhead/indices/replication. Cần admission filter, max size, bounded TTL, rate limits.

## 14. Revocation correctness: đo khác với latency

Một access token đã bị AS revoke tại thời điểm \(t_c\). RS cuối cùng ngừng chấp nhận token theo chính sách tại \(t_d\).

\[
\Delta_{\mathrm{revoke}} = t_d - t_c
\]

**Revocation effective delay** là thời gian từ authoritative AS commit đến **RS denial cuối cùng** trong phạm vi cần bảo vệ. Nếu một RS không hề nhận request sau revoke, không thể suy "ngừng chấp nhận" chỉ từ log im lặng; cần synthetic probes hoặc xác minh state/TTL hợp lý.

### 14.1. Ví dụ SLO minh họa

Sản phẩm giả định yêu cầu:

> 99,9% revocations có hiệu lực trên mọi RS trong **5 giây** từ AS authoritative commit.

Đây là **SLO nội bộ giả định**, không phải default của RFC 7662 hoặc Spring Security. Cần kiểm cả **độ bao phủ nodes/regions, percentiles và worst-case bound**.

### 14.2. Khi nào cache vi phạm SLO?

- Positive cache TTL 30s, accepted revoke staleness budget 5s.
- L1 TTL được gia hạn từ L2 khi promote.
- Revoke invalidation event mất, TTL không đủ ngắn.
- AS replica lag, vẫn trả active=true sau commit.
- In-flight introspection trả state cũ và repopulate cache sau revoke.
- Clock skew khiến expired snapshot sống thêm.
- Cache key trộn tenant/issuer/recipient gây bypass invalidation.

### 14.3. Đo từ AS commit, không từ HTTP response

`POST /revoke` trả HTTP 200 không nhất thiết phản ánh thời điểm mọi RS đã nhận revoke, và việc AS trả 200 cũng không nói token trước đó có tồn tại hay không (RFC 7009 chú ý privacy/idempotency). Thu authoritative commit timestamp từ AS audit hoặc test harness được kiểm soát.

### 14.4. Đừng log raw token để đo

Synthetic test có thể giữ token test-only trong harness an toàn; production metrics nên ghi revoke latency theo **region, issuer partition và risk tier** với labels cardinality thấp, không đính token string vào metric.

## 15. False acceptance và false denial trong caching

Một cache có thể gây hai loại lỗi khác nhau:

| Lỗi | Mô tả | Mức độ |
|---|---|---|
| **False acceptance** | RS permit request mà policy hiện tại đòi deny (ví dụ expired/revoked/wrong aud). | **Security incident**. |
| **False denial** | RS deny token mà AS/policy thực tế chấp nhận. | Availability/correctness issue; có thể do stale negative cache. |
| **Excessive permission** | RS cấp authority rộng hơn metadata/role được phép. | **Privilege escalation**. |
| **Cross-domain cache reuse** | Snapshot AS-A/aud Billing dùng ở AS-B/Tasks. | **Trust isolation breach**. |
| **Stale but budget-allowed** | AS revoke gần đây, RS chưa biết nhưng trong bounded policy. | Một rủi ro đã chấp nhận; vẫn phải đáp ứng SLO. |
| **Stale beyond budget** | RS accept sau deadline/SLO. | **Violation**, dù token trước đó active. |

### 15.1. Không thể phát hiện mọi false acceptance từ chính cache logs

Nếu RS dùng cached `active=true`, nó không biết AS vừa revoke T **trừ khi có authoritative signal**. Vì vậy, không được nói "metrics false acceptance = 0" chỉ vì không thấy warning. Cần test có ground truth, AS audit correlation, revocation probes và consistency mechanisms.

### 15.2. Shadow introspection giúp gì?

Một phần cache hits có thể được kiểm lại **ngoài đường quyết định** để ước lượng độ mới của metadata. Nhưng:

- Shadow request cần bị rate-limit và không dùng live token ngoài trusted AS.
- AS policy trả `active=false` có thể do caller khác nhau; đảm bảo same caller/trust context.
- Shadow response không nên tự thay đổi authorization decision đã hoàn tất; nếu phát hiện revoke, cần invalidate/cảnh báo theo security policy.
- Shadow calls ảnh hưởng AS QPS và có privacy/cost; tách traffic `purpose=shadow`.
- Sampling có thể bỏ sót lỗi hiếm; không coi shadow validation là bảo đảm formal.

### 15.3. Token hết hạn là lỗi có thể test chủ động

Nếu `now >= exp` mà RS vẫn permit do cache, đó là lỗi xác định được không cần hỏi AS. Viết property tests cho boundary `now==exp`, skew và L1/L2 promotions.

## 16. SLO vận hành: một đề xuất scorecard có guardrails

Ví dụ các **ngưỡng giả định** cho Tasks API (phải hiệu chỉnh theo workload):

| Mục | SLO/guardrail giả định | Tại sao |
|---|---|---|
| Positive usable hit ratio | ≥ 70% ở low-risk eligible traffic steady-state. | Bảo đảm cache có ích cho workload mục tiêu. |
| AS HTTP attempts reduction | ≥ 50% so với baseline traffic-normalized. | Giảm tải thực cho AS. |
| Authn p99 | ≤ 100 ms khi AS healthy và cache warm. | Người dùng bớt tail latency. |
| API p99 | Không tăng so với baseline; mục tiêu giảm ≥ 10%. | End-to-end outcome. |
| Cache lookup p99 | ≤ 10 ms cho L1/L2 combined trong region. | Cache không tạo bottleneck mới. |
| Revocation effective delay | ≤ 5s theo risk policy đã duyệt. | Staleness không vượt budget. |
| Expired token acceptance | **0** trong deterministic tests. | Security correctness. |
| Cross-audience/issuer acceptance | **0** trong negative tests. | Trust isolation. |
| Known-revoked token acceptance | **0** sau authoritative tombstone visible. | Không override revoke. |
| Cache key/metric secret leakage | **0** theo scanning/tests. | Bảo vệ bearer credentials. |
| AS outage cache miss behavior | **Fail closed**, không tạo principal. | Không cấp quyền từ lỗi dependency. |
| Memory per cache instance | Trong capacity budget, không OOM. | Availability. |

**Một bài toán nhiều mục tiêu:** Nếu hit ratio cao nhưng revocation SLO fail, không được trade security để tiếp tục rollout chỉ vì latency tốt. Security guardrails là **gating criteria**, không phải thứ có thể bù bằng điểm performance.

## 17. Đo cache size, entry weight và eviction

Cần biết cache tốn bao nhiêu memory để đạt mỗi 1% hit gain.

### 17.1. Thành phần memory

```text
Total cache memory ≈
    serialized metadata bytes
  + cache key/digest bytes
  + entry objects / map indices
  + TTL/expiry structures
  + allocator/GC overhead
  + replication/L1 copies
```

Không lấy `JSON payload length * entry count` rồi coi đó là RSS thực tế.

### 17.2. Metrics memory

- `cache_estimated_size`: số entries.
- `cache_weighted_size_bytes`: ước lượng weight nếu implementation hỗ trợ.
- `cache_eviction_total{cause=capacity|expired|manual}`.
- JVM heap usage / GC pause với L1 cache.
- Redis used_memory/evicted_keys/expired_keys cho L2.
- Network egress L2 và connection pool health.

### 17.3. Eviction do capacity khác expire do TTL

Nếu cache có TTL 5s nhưng memory thiếu, các entries bị eviction sau 1s → hit ratio thấp; tăng TTL lúc này không giúp nếu capacity/eviction policy chưa sửa. Ngược lại tăng capacity có thể giảm eviction nhưng **không được kéo dài deadline**.

### 17.4. Hit per MB

Một chỉ số phân tích:

\[
\mathrm{HitsPerMBMinute} =
\frac{\mathrm{EffectivePositiveHitsInWindow}}
{\mathrm{AverageResidentMemoryMB}\times \mathrm{WindowMinutes}}
\]

Đây là chỉ số efficiency **tham khảo**, không phải bảo mật policy. Nó không thay revocation/expiry checks.

## 18. AS dependency cost và ngân sách vận hành

AS introspection có thể gồm:

```text
TLS + HTTP client processing
  -> AS authn of introspection caller
  -> token state DB/cache lookup
  -> grant/issuer/tenant/scope/expiry policy
  -> response JSON
```

Việc tránh 1 AS request không chỉ tiết kiệm network; có thể tiết kiệm database read, CPU, connection pool và autoscaling capacity.

### 18.1. Ước lượng chi phí

Giả sử:

- Trước cache: 1.000 AS attempts/s.
- Sau cache: 370 AS attempts/s ở traffic tương đồng.
- Mỗi AS attempt có average server-side CPU time = 3ms (giả định).

```text
CPU-seconds avoided per second
  = (1000 - 370) * 0.003
  = 1.89 CPU-seconds per second
```

Đây là ước lượng **mức CPU demand**, không tương đương giảm chính xác 1,89 CPU cores/bill vì caching, idle capacity, instance sizes, DB, queueing và autoscaling có tính phi tuyến.

### 18.2. Tính cả chi phí cache

Cache thêm:

- Redis instance/network.
- L1 heap và GC.
- Serialization/deserialization.
- Invalidation/event bus.
- Security operations cho key/secret/cache ACL.
- Observability/alerts/testing.
- Operational complexity và incident risk.

Một thiết kế hiệu quả phải cho thấy **net gain** ở latency/AS cost với security guarantees vẫn đúng.

### 18.3. Điểm hòa vốn

Nếu AS đã có highly optimized local token status cache và RTT thấp, một distributed L2 call có thể **chậm hơn trực tiếp introspection** ở một số regions. Benchmark thực thay vì mặc định "có Redis là nhanh hơn".

## 19. Thiết kế metrics contract trước khi instrument

Một metric contract cần xác định **tên, đơn vị, event boundary, labels, mẫu số và owner**. Không nên tạo counter tên `cache_hit` mà không biết nó biểu diễn L1 hit, Redis found, hay validated positive snapshot được sử dụng.

| Logical metric | Loại | Điểm ghi |
|---|---|---|
| `security.opaque.protected.requests` | Counter | Mỗi protected request vào authentication path. |
| `security.opaque.cache.decision` | Counter | Mỗi eligible request một outcome: positive_hit/negative_hit/miss/coalesced. |
| `security.opaque.cache.bypass` | Counter | Fresh-only/no-token/malformed. |
| `security.opaque.cache.layer.lookups` | Counter | L1/L2 lookup hit/miss/expired. |
| `security.opaque.cache.snapshot.age` | DistributionSummary/seconds | Age tại thời điểm valid snapshot được dùng. |
| `security.opaque.cache.snapshot.remaining` | DistributionSummary/seconds | Time đến fixed deadline lúc hit. |
| `security.opaque.cache.entries` | Gauge/entries | Số entries ở từng layer. |
| `security.opaque.cache.evictions` | Counter | TTL/capacity/manual invalidation causes. |
| `security.opaque.as.logical.verifications` | Counter | Mỗi lần thực hiện remote verification logic, không tính retries. |
| `security.opaque.as.attempts` | Counter | Mỗi outbound HTTP attempt thật sự, gồm retries. |
| `security.opaque.as.duration` | Timer/seconds | Mỗi outbound attempt, cả lỗi. |
| `security.opaque.authn.duration` | Timer/seconds | Authentication path cache/AS/policy. |
| `security.opaque.singleflight.joins` | Counter | Request join một in-flight verification. |
| `security.opaque.singleflight.wait` | Timer/seconds | Wait latency của coalesced requests. |
| `security.opaque.fallback.uses` | Counter | Verified cache được dùng khi AS outage. |
| `security.opaque.fallback.denied` | Counter | Deadline/route trust requirements không đạt. |
| `security.opaque.revocation.probe.delay` | Timer | Synthetic revoke commit → final RS denial. |
| `security.opaque.revocation.probe.failure` | Counter | Ground-truth probe vi phạm SLO. |
| `security.opaque.as.caller.auth.errors` | Counter | AS HTTP 401/403 của RS caller context. |

Đây là **application-specific metric names**, không phải built-in Spring metrics được đảm bảo tồn tại. Khi export với Prometheus, Micrometer có thể chuyển dấu chấm thành gạch dưới và thêm suffix `_total`/`_seconds`. Kiểm endpoint `/actuator/prometheus` thực của deployment.

### 19.1. Một eligible request chỉ có một final cache decision

Nếu pipeline L1 miss rồi L2 hit, không ghi hai outcomes `MISS` + `HIT` vào **same final-decision counter**. Để giữ mẫu số:

```text
One eligible request:
  L1 outcome = miss           -> layer lookups
  L2 outcome = valid positive -> layer lookups
  Final cache decision        -> positive_hit (count once)
```

Nếu request chờ single-flight, định nghĩa `coalesced` hoặc `miss+coalesced` nhất quán; không tự cộng chồng.

### 19.2. Labels nào được phép?

```text
service      = tasks-api | billing-api
issuer_alias = auth-main | auth-legacy
region       = ap-southeast-1 | eu-central-1
cache_layer  = l1 | l2 | effective
outcome      = positive_hit | negative_hit | miss | coalesced
route_tier   = read_bounded | fresh_only | public
reason_class = expired | policy_reject | absent | capacity
```

Tất cả values phải là **allowlisted enums/trusted deployment values**, không lấy từ unverified OAuth claims hoặc client headers.

### 19.3. Labels cấm dùng

Raw token, token prefix/suffix, `sub`, email, `client_secret`, user ID, HMAC token fingerprint, full path có object ID, arbitrary IP, exception text. Những giá trị này có thể lộ dữ liệu và gây nổ cardinality.

## 20. Micrometer instrumentation cho cache decision và AS HTTP attempts

Một helper Spring/Micrometer tối giản:

```java
package example.tasks.security.metrics;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

import java.util.Set;
import java.util.concurrent.TimeUnit;

public final class OpaqueCacheMetrics {

    private static final Set<String> ALLOWED_OUTCOMES = Set.of(
        "positive_hit", "negative_hit", "miss", "coalesced"
    );

    private final MeterRegistry registry;

    public OpaqueCacheMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void recordEligibleDecision(
        String outcome, String routeTier
    ) {
        if (!ALLOWED_OUTCOMES.contains(outcome)) {
            throw new IllegalArgumentException("Unknown outcome");
        }
        if (!Set.of("read_bounded", "fresh_only")
                .contains(routeTier)) {
            throw new IllegalArgumentException("Unknown tier");
        }

        registry.counter(
            "security.opaque.cache.decision",
            "outcome", outcome,
            "route_tier", routeTier
        ).increment();
    }

    public void recordHttpAttempt(
        long elapsedNanos,
        boolean receivedHttpResponse
    ) {
        String result = receivedHttpResponse
            ? "http_response" : "transport_failure";

        registry.counter(
            "security.opaque.as.attempts",
            "purpose", "production",
            "result", result
        ).increment();

        Timer.builder("security.opaque.as.duration")
            .description("Outbound introspection HTTP attempt")
            .tag("result", result)
            .publishPercentileHistogram()
            .register(registry)
            .record(elapsedNanos, TimeUnit.NANOSECONDS);
    }
}
```

**Điểm giới hạn:** helper không tự cung cấp cache, policy, HTTP client, authorization hay bảo đảm security; nó chỉ là instrumentation. `receivedHttpResponse=true` **không chứng minh `active=true`**, vì AS có thể HTTP 200 `active=false` hoặc HTTP 500. Để biết token state, cần metric kết quả parser/authentication riêng.

### 20.1. Đo bằng monotonic clock

```java
long start = System.nanoTime();
boolean receivedResponse = false;
try {
    // asClient là transport giả định, không phải Spring built-in.
    HttpResult result = asClient.postIntrospection(token);
    receivedResponse = true;
    return result;
} finally {
    metrics.recordHttpAttempt(
        System.nanoTime() - start,
        receivedResponse
    );
}
```

`HttpResult`/`asClient` là các types minh họa. Nếu HTTP client ném exception hoặc timeout, vẫn ghi timing trong `finally`. Với security expiry, sử dụng trusted timestamps/`Clock`, không lấy duration monotonic thay epoch `exp`.

### 20.2. Record exactly once

Một eligible request nếu đi qua L1, L2 và remote call vẫn **chỉ tăng final decision counter một lần**. Mỗi HTTP retry phải tăng AS attempt counter riêng. Nếu wrapper được gọi lặp ở subfilters, phải xử lý double-counting.

### 20.3. Không tự đặt label token

Đừng thêm `.tag("token", rawToken)` hoặc `.tag("sub", principal.getName())`; vừa rò bearer credential/PII vừa gây hàng triệu time series.

### 20.4. Histograms có chi phí

`publishPercentileHistogram()` tạo thêm series. Chọn buckets phù hợp SLO và kiểm storage/cardinality. Không bật full histogram theo hàng nghìn tenants arbitrary.

## 21. PromQL: truy vấn trực tiếp từ counters có mẫu số đúng

Các queries dưới đây giả định Prometheus registry chuyển metric names như mô tả. **Tên thực tế cần kiểm** vì phụ thuộc Micrometer/Prometheus version và custom naming convention.

### 21.1. Positive hit ratio trên eligible read routes

```promql
sum(rate(security_opaque_cache_decision_total{
  route_tier="read_bounded",
  outcome="positive_hit"
}[5m]))
/
clamp_min(
  sum(rate(security_opaque_cache_decision_total{
    route_tier="read_bounded"
  }[5m])),
  1e-9
)
```

Đúng khi mỗi eligible read request ghi **một outcome**. Nếu có thiếu instrumentation, ratio có thể sai mà biểu đồ không báo lỗi.

### 21.2. Negative hit ratio

```promql
sum(rate(security_opaque_cache_decision_total{
  route_tier="read_bounded",
  outcome="negative_hit"
}[5m]))
/
clamp_min(
  sum(rate(security_opaque_cache_decision_total{
    route_tier="read_bounded"
  }[5m])),
  1e-9
)
```

Đừng gộp với positive ratio để tuyên bố “tỷ lệ token hợp lệ qua cache”, vì negative cache chỉ dùng để deny.

### 21.3. HTTP attempts tới AS trên mỗi protected request

```promql
sum(rate(security_opaque_as_attempts_total{
  purpose="production"
}[5m]))
/
clamp_min(
  sum(rate(security_opaque_protected_requests_total[5m])),
  1e-9
)
```

Đây không phải miss ratio: remote attempts còn phụ thuộc retries, fresh-only routes, single-flight và circuit breaker.

### 21.4. AS attempts/s phân theo trusted issuer

```promql
sum by (issuer_alias) (
  rate(security_opaque_as_attempts_total{
    purpose="production"
  }[5m])
)
```

Chỉ áp dụng nếu application **đã instrument label `issuer_alias`** từ trusted config. Helper ở mục 20 chưa khai báo label này nên phải bổ sung có kiểm soát nếu cần.

### 21.5. Retry amplification

Nếu có `security_opaque_as_logical_verifications_total`:

```promql
sum(rate(security_opaque_as_attempts_total{
  purpose="production"
}[5m]))
/
clamp_min(
  sum(rate(security_opaque_as_logical_verifications_total[5m])),
  1e-9
)
```

Một logical verification có thể có nhiều HTTP attempts; ratio >1 không mặc nhiên là lỗi, nhưng tăng đột ngột trong AS outage là dấu hiệu retry storm.

### 21.6. Authn latency p99

```promql
histogram_quantile(
  0.99,
  sum by (le) (
    rate(security_opaque_authn_duration_seconds_bucket[5m])
  )
)
```

Cần `security.opaque.authn.duration` instrument dưới dạng Timer với histogram buckets. `_bucket` chỉ tồn tại khi registry/exporter được cấu hình cho histogram đúng.

### 21.7. Authn latency p95 theo region

```promql
histogram_quantile(
  0.95,
  sum by (region, le) (
    rate(security_opaque_authn_duration_seconds_bucket[5m])
  )
)
```

Cần region label từ infrastructure config, không từ untrusted request.

### 21.8. Revocation probe violations

```promql
sum(increase(
  security_opaque_revocation_probe_failure_total[10m]
)) > 0
```

Metric này chỉ đáng tin khi ground-truth probes thực sự chạy và có coverage. “0 violations” khi probes ngừng chạy không chứng minh an toàn.

### 21.9. Không có mẫu số thì N/A

`clamp_min` tránh division-by-zero nhưng có thể hiển thị 0% khi không có eligible traffic; nên kết hợp panel sample count và trạng thái **insufficient sample / no traffic**. Đừng dùng 0% thay khẳng định “cache kém”.

## 22. Histogram: đo p99 đúng, không lấy trung bình của p99

Ví dụ cần đo:

- Cache L1/L2 lookup latency.
- AS outbound HTTP attempt latency.
- Total authentication latency.
- Total API latency.
- Single-flight wait latency.
- Snapshot age/remaining TTL histograms.

### 22.1. Công thức SLO latency với classic histogram

Nếu SLO 99% authn requests dưới **100ms**, và có bucket `le="0.1"`:

```promql
1 -
(
  sum(rate(security_opaque_authn_duration_seconds_bucket{
    le="0.1"
  }[5m]))
  /
  clamp_min(
    sum(rate(security_opaque_authn_duration_seconds_count[5m])),
    1e-9
  )
)
```

Kết quả là ước lượng tỷ lệ **requests vượt 100ms**; bucket đúng là điều kiện quan trọng. Nếu dùng native histogram hoặc buckets không có boundary 100ms, query/cách nội suy thay đổi.

### 22.2. Không tổng hợp percentiles bằng trung bình

Lấy p99 từng pod rồi average **không bằng** p99 toàn cluster. Sử dụng histogram buckets được cộng theo `le`, với cùng bucket scheme và window.

### 22.3. Tail latency có thể xấu dù hit ratio tăng

Nếu L2 Redis p99=300ms vì hot shard, hit ratio tăng nhưng request vẫn chậm. Đo connection pool, serialization, GC và request total. Không nhìn cache hit một cách cô lập.

### 22.4. Sample size

Nếu chỉ có 10 requests trong 5 phút, p99 gần bằng giá trị lớn nhất, không ổn định. Hiển thị request count, cùng 5m/1h windows hoặc phù hợp workload.

## 23. Đo snapshot age và TTL remaining

Giả sử:

```text
verified_at:     10:00:00.000
cache_not_after: 10:00:05.000
hit_time:        10:00:04.998

snapshot_age:    4.998s
remaining_ttl:   0.002s
```

Một cache có positive hit ratio 80% nhưng p99 snapshot age 29s là rủi ro lớn hơn cache có hit ratio 70%, p99 age 2s nếu revocation SLO là 5s.

### 23.1. Đo gì?

- `snapshot_age_seconds` p50/p95/p99 khi **usable positive hit**.
- `cache_ttl_remaining_seconds` distribution.
- Fraction hits trong 10% thời gian TTL cuối.
- Proportion miss vì token `exp` vs policy TTL.
- Ratio fallback uses trong AS outage và age của chúng.

### 23.2. Không tính mean age là đủ

Average age 1s vẫn có thể che một tail 30s. Policy phải enforce **absolute deadline** thay vì dựa vào metric alert.

### 23.3. Không reset TTL khi promote L2→L1

Nếu L2 entry còn 2ms và L1 đưa TTL mới 5s, đó là bug. Test original fixed `cacheNotAfter` và ghi expiry-related rejection.

## 24. Negative caching và token spray

Negative cache chỉ giúp tránh AS lookups nếu **cùng invalid token** được trình lại. Với hàng trăm nghìn random tokens mỗi phút, có thể không có reuse.

| Metric | Tín hiệu |
|---|---|
| `negative_cache_hits_total` | Tránh lặp AS lookups cho confirmed inactive. |
| `negative_cache_admissions_total` | Tần suất thêm negative entries mới. |
| `negative_cache_evictions_total` | Cache churn/capacity pressure. |
| `negative_cache_bytes` | Chi phí memory. |
| `as_confirmed_inactive_total` | Số kết luận active=false đáng tin. |
| `as_dependency_failure_total` | Không trộn với inactive. |
| `distinct_invalid_tokens_estimate` | Phát hiện token spray qua bounded sketch/sampling. |

### 24.1. DoS qua cache

Attacker gửi `T1, T2, ..., T1000000`, buộc cache thêm nhiều keys. Cần max size/admission policy, low TTL, rate limit, không dùng raw token làm Redis key.

### 24.2. Không cache outage thành inactive

AS HTTP 500/429/timeout không phải confirmed `active=false`. Cache lỗi này thành negative token state làm metrics và user experience sai sau outage.

### 24.3. Privacy của sketches

Count-Min Sketch/HyperLogLog hoặc keyed hashes có thể ước lượng token reuse mà không giữ raw values, nhưng vẫn là processing liên quan credentials; bảo vệ secret hash key, retention và không đưa fingerprint vào metrics labels.

## 25. Shadow introspection: so cached result với AS ground truth

Để đánh giá data staleness, có thể chọn một tỷ lệ rất nhỏ **verified cache hits** và gửi introspection thêm tới **trusted AS** nhằm so active/metadata.

```mermaid
flowchart LR
    REQ[Bearer request] --> HIT[Cache verified hit]
    HIT --> AUTH[Authorization decision theo policy]
    HIT --> SAMPLE{Selected for bounded shadow check?}
    SAMPLE -->|No| DONE[Normal metrics]
    SAMPLE -->|Yes| AS[Trusted AS introspection]
    AS --> COMPARE[Compare active/scope/aud/exp]
    COMPARE --> OBS[Sanitized mismatch metrics]
    COMPARE --> REVOKE[Invalidate/escalate if trusted revoke learned]
```

### 25.1. Shadow mismatch không phải AS dependency error

Nếu AS trả HTTP 200 `active=false` cho token cache đang ghi active, đây là **staleness signal**. Nếu AS timeout, không có truth để so, nên ghi dependency error, **không suy token stale**.

### 25.2. Shadow checking không phải bảo đảm formal

Sampling 1% có thể bỏ sót rare violations. Báo sampling fraction, matched requests, coverage và uncertainty. Đối với revocation SLO, cần synthetic probes/authoritative events.

### 25.3. Shadow calls có cost

Ví dụ 800 cached hits/s, shadow sample 1% = 8 extra AS calls/s. Đếm `purpose="shadow"` riêng; không giấu traffic khi capacity planning.

### 25.4. Không lộ token sang bên thứ ba

Shadow must use same trust domain/client auth context. Không gửi raw bearer token cho analytics vendor hoặc debug server; log sanitized outcomes only.

## 26. Synthetic revoke probes: đo được độ trễ thực

Một probe có ground truth nên:

1. Phát synthetic opaque access token từ AS test-enabled.
2. RS introspect và cache `active=true`.
3. AS commit revoke; thu **authoritative commit timestamp** qua audit/test hook được bảo vệ.
4. Gọi safe/no-side-effect protected probe endpoint qua từng RS node/region.
5. Xác định node cuối cùng dừng chấp nhận T.
6. Tính delay, ghi histogram/violations, không ghi raw token trong metrics.
7. Kiểm cache TTL, AS replication, invalidation và tombstones khi trễ quá SLO.

### 26.1. Không dùng AS HTTP 200 revoke làm chứng cứ RS đã deny

AS `/revoke` hoàn tất không chứng minh mọi RS đã nhìn trạng thái mới; đo end-to-end.

### 26.2. Probe resolution

Nếu probe mỗi 500ms, kết quả chỉ chính xác trong khoảng đó, không nên quảng cáo độ phân giải 1ms. Giữ thời gian synchronized và report sampling interval.

### 26.3. Không dùng payment/admin mutation để probe

Dùng safe endpoint riêng không side effect. Tính chuyện routing đến từng node hoặc sticky sessions để tránh một node không được probe rồi tuyên bố cluster SLO đạt.

### 26.4. Privacy

Dùng synthetic test tokens, lưu an toàn trong harness; không đưa values vào app logs, dashboard hoặc ticket.

## 27. Baseline: không có cache nhưng vẫn phải có security

Khi đo “cache đã tiết kiệm được bao nhiêu”, baseline là **mỗi eligible request vẫn đi qua trusted AS introspection và đầy đủ audience/scope/object checks**, không phải tắt toàn bộ authentication.

### 27.1. Các biến phải giữ giống nhau

- Route/method distribution.
- Positive/negative token rate, token reuse và churn.
- Traffic rate/concurrency và client retry pattern.
- AS health/region/network RTT.
- Token TTL, revocation/security policy.
- RS/AS instance CPU, memory, connection pools.
- TLS session reuse, AS DB/cache conditions.
- Rolling deployments, autoscaling and cache warmup.

### 27.2. Before/after chưa đủ

Một ngày 1.000 RPS và một ngày 200 RPS không thể so raw AS QPS. Chuẩn hóa attempts/protected request, stratify theo route tier và dùng matched test/canary.

### 27.3. Đừng lấy baseline là `permitAll`

Một endpoint trả 200 không xác thực chỉ nhanh hơn vì **bỏ security**, không phải cache tốt hơn. Cả control và treatment phải có cùng security contract.

## 28. Canary/A-B: cô lập hiệu quả thực của cache

Triển khai cache theo các giai đoạn thay vì bật cho mọi RS:

```mermaid
flowchart TD
    BASE[Baseline cùng security policy] --> TEST[Staging + functional/negative tests]
    TEST -->|Pass| CANARY[Canary 1–5% hoặc selected pods]
    TEST -->|Fail| STOP[Block rollout]
    CANARY --> EVAL{Latency/AS savings cải thiện?}
    EVAL -->|Không| STOP
    EVAL -->|Có| SEC{Expiry/revocation/trust guardrails đạt?}
    SEC -->|Không| STOP
    SEC -->|Có| RAMP[Gradual rollout + dashboards]
    RAMP --> REVIEW[Compare equal route/region/token mix]
    REVIEW --> FINAL[Adopt policy or rollback]
```

### 28.1. Công bằng giữa hai cohort

Control và treatment phải giữ **cùng scope/audience/issuer/object authorization**. Nếu treatment bỏ validation để nhanh hơn, đây không phải A/B cache mà là bypass.

### 28.2. Interference

Canary pods dùng cache có thể giúp AS bớt tải và khiến **control pods cũng nhanh hơn**. Redis/AS là tài nguyên chung, nên A/B estimate có thể bị interference; cần ghi nhận architecture và tránh kết luận hiệu quả tuyệt đối từ chênh lệch giữa cohorts.

### 28.3. Cohort selection và privacy

Chọn cohort theo deployment pod/route tier hoặc một stable trusted assignment. Không gắn raw token/fingerprint/user ID vào metric labels. Với sticky sessions, đảm bảo cohorts có traffic mix tương đương và không bias vào hot clients.

### 28.4. Rollback criteria

Dừng rollout ngay khi phát hiện:

- Token expired/revoked/wrong issuer/audience được chấp nhận.
- Revocation SLO vi phạm.
- L1/L2 cache key isolation hoặc policy validation lỗi.
- AS attempts không giảm sau khi chuẩn hóa traffic.
- p99/GC/Redis/connection pool xấu hơn đáng kể.
- False denial hoặc availability regressions tăng.

## 29. Load test: mô phỏng nhiều kiểu token thay vì chỉ một token hot

| Tình huống | Workload minh họa | Điều cần đo |
|---|---|---|
| Hot token | 10 active tokens, 10.000 RPS. | L1 hits, lock contention, CPU. |
| Warm realistic | 10.000 tokens, Zipf-like popularity. | Hit ratio và p95/p99 thực tế. |
| One-shot | 100.000 tokens, mỗi token 1 request. | Miss overhead, cost, churn. |
| Invalid spray | 100.000 random invalid tokens. | Negative cache admission/DoS, AS load. |
| Token rotation | Access token thay liên tục. | Warmup/miss rate vs issuance. |
| Mixed risk tiers | Read bounded + admin fresh-only. | Bypass accounting và security. |
| Multi-region | Một region cache cold, một region warm. | L1/L2/AS RTT p99. |
| Revoke storm | Nhiều tokens revoked cùng lúc. | Invalidation throughput và lag. |
| AS 429/5xx | Throttling và temporary errors. | Retry/circuit/capacity, no false inactive. |
| AS slow tail | 1% calls bị delay nhiều giây. | API p99, pool wait, single-flight. |
| Redis outage | L2 unreachable. | Stampede lên AS hoặc controlled shedding. |
| AS stale replica | Failover tới replica chưa thấy revoke. | Wrongly active responses/SLO. |

Những số workload là ví dụ kiểm thử, không phải mức tải thực của người dùng.

### 29.1. Open-loop vs closed-loop

Closed-loop generator đợi response rồi mới gửi request kế tiếp có thể **che backlog khi server chậm** (coordinated omission). Nếu muốn đánh giá capacity/tail latency, thử open-loop hoặc constant-arrival-rate với recorded offered/completed traffic.

### 29.2. Warm-up và steady-state

Ghi rõ thời điểm bắt đầu đo, thời điểm cache đạt ổn định và đợt deploy/eviction/GC. Không so cold start 1 phút đầu với warm 1 giờ sau rồi kết luận cache cải thiện 100 lần.

### 29.3. Chạy trên đường API thực

Synthetic endpoint trả 200 cố định dễ làm authn chiếm tỷ lệ latency lớn hơn production. Thử song song realistic business path, database latency và object authorization.

### 29.4. Không dùng live token vào load-test artifacts

Mock AS có thể phát synthetic tokens; không đưa production access/refresh token, RS client secret hoặc introspection body vào k6/JMeter logs và CI reports.

## 30. Tối ưu TTL theo security-constrained frontier

Ví dụ bảng kết quả **giả định** cho cùng workload:

| Positive TTL | Positive hit ratio | AS attempts/1.000 req | Snapshot age p99 | Worst revoke-probe delay |
|---|---:|---:|---:|---:|
| 0 giây | 0% | 1.000 | N/A | 0,8s |
| 1 giây | 38% | 640 | 0,98s | 1,7s |
| 2 giây | 58% | 450 | 1,96s | 2,7s |
| 3 giây | 71% | 330 | 2,94s | 3,8s |
| 5 giây | 79% | 240 | 4,88s | 6,1s |
| 10 giây | 86% | 180 | 9,6s | 11,0s |

Nếu yêu cầu revoke SLO tối đa **5 giây**, phương án TTL 5s/10s ở bảng **không đạt**. Chọn TTL 3s dù hit ratio không cao nhất.

### 30.1. Điều chỉnh TTL không đồng nghĩa thay token lifetime

Token `exp` là upper bound khác. Cache không được sống qua `exp` dù TTL policy lớn.

### 30.2. Marginal benefit

Từ TTL 3s lên 5s, hit tăng 8 điểm phần trăm nhưng revoke delay tăng 2,3s và vượt SLO. Đó là một trade-off **không được chấp nhận** nếu security guardrail cố định.

### 30.3. Không kéo dài TTL khi AS outage

Một adaptive policy `if AS timeout then TTL += 30s` có thể làm token revoked sống lại ngoài budget. Deadline phải immutable từ verified result hoặc bị clamp bởi upper bound được phê duyệt.

## 31. Đánh giá memory và chi phí cache

Một cache tích cực hơn có thể giảm AS calls nhưng tốn L1 heap/L2 Redis và event bus:

```text
Memory ≈
  verified metadata + protected key + entry/header overhead
  + allocator/index/TTL structure + replicas + L1 copies
```

### 31.1. Metrics memory/capacity

- Cache entry count, bytes/weight.
- Eviction do capacity vs TTL.
- JVM heap, GC pauses và CPU cho L1.
- Redis used_memory, evicted_keys, fragmentation, network traffic.
- Serialization/deserialization duration và failure.
- Connection pool/acquisition time nếu L2 network.
- Invalidation queue lag/backlog.

### 31.2. Hit per MB

\[
\mathrm{EffectiveHitsPerMBMinute}
= \frac{\mathrm{EffectivePositiveHits}}
{\mathrm{AverageMemoryMB}\times\mathrm{Minutes}}
\]

Chỉ là efficiency signal, **không phải security objective**. Đừng tăng TTL trái SLO để cải thiện chỉ số này.

### 31.3. Chi phí nhân lực và incident

Cache làm hệ thống phức tạp hơn: versioned schema, key rotation, cache ACL/TLS, invalidation delivery, observability, on-call và disaster recovery. ROI cần tính cả chi phí duy trì và rủi ro vận hành.

### 31.4. Một L2 cache có thể chậm hơn AS

Nếu AS đã chạy sát RS và có token store cache rất nhanh, Redis cross-region thêm RTT có thể không đáng. Benchmark end-to-end với region topology thật.

## 32. Capacity planning cho AS từ actual miss rate

Giả sử peak load dự kiến:

```text
Protected requests/s     = 5,000
Eligible share           = 80% => 4,000/s
Usable cache hits        = 75% of eligible
Coalesced waiters        = 5% of eligible
Fresh-only requests      = 1,000/s

Remote logical operations/s:
  4,000 * (1 - 0.75 - 0.05) + 1,000
  = 1,800

Retry amplification = 1.1 attempts/logical operation
AS outbound HTTP attempts/s = 1,980
```

Giả định các nhóm mutually exclusive và mỗi logical operation liên quan một attempt trước retries.

### 32.1. Little's Law

Nếu AS average in-flight time là 50 ms:

\[
L = \lambda W = 1980 \times 0,05 = 99
\]

99 là **concurrency trung bình lý tưởng**, không phải pool size cho peak; p99/bursts/retries có thể khiến max concurrency lớn hơn nhiều.

### 32.2. Worst-case khi cache mất hoàn toàn

L1 cold start, Redis outage và traffic burst có thể khiến 5.000 requests/s đều cần AS. Nếu AS không đủ capacity, RS cần bounded queues/circuit breakers/fail-closed shedding. Không thiết kế AS chỉ đủ 1.980 attempts/s mà thiếu disaster scenarios.

### 32.3. Single-flight tránh miss stampede

Khi 500 requests cho cùng token cùng miss, single-flight giảm remote calls nhưng thêm waiter delay và owner risk. Đo `coalesced_count`, `max_inflight`, `wait_duration` và timeouts.

## 33. Tỷ lệ hit theo operation/risk tier

Ví dụ:

```text
Read bounded routes:
  90% traffic
  eligible hit ratio = 85%

Fresh-only admin/financial routes:
  10% traffic
  intended cache hit = 0%
```

Global positive hit ratio trên protected requests = 76,5%, **không** có nghĩa eligible caching chỉ đạt 76,5%. Cần hiển thị hai denominator rõ.

### 33.1. Không mặc định GET là low risk

Một `GET /api/export-all-customers` có thể nhạy cảm hơn nhiều POST. Risk tier dựa trên dữ liệu/side effects/consistency, không chỉ HTTP verb.

### 33.2. Scope không thay object authorization

Token active có `SCOPE_tasks:read` vẫn không được đọc task của tenant khác. Đo route-level authorization denial riêng và giữ object checks ngay cả khi cache hit.

### 33.3. Fresh-only operation không phải cache miss

`POST /api/admin/rotate-keys` cần online verification theo policy thì phải ghi `BYPASS_FRESH_REQUIRED`, không dùng nó để hạ eligible hit ratio và không mở fallback bằng token cache.

## 34. Multi-region: aggregate dễ che vấn đề

Ví dụ:

```text
Region A:
  positive hit ratio = 90%
  AS p99 = 80 ms
  revoke delay = 2 s

Region B:
  positive hit ratio = 30%
  AS p99 = 500 ms
  revoke delay = 7 s
```

Nếu revoke SLO 5s, region B vi phạm. Global average không bù được.

### 34.1. Metrics theo region và trusted issuer alias

Dùng deployment-controlled labels, không lấy issuer string từ raw client request. Tách AS caller identity/endpoint cluster theo trusted config.

### 34.2. Failover sang stale replica

AS backup có thể trả `active=true` sau AS primary revoke commit. Cache mới có thể được ghi từ stale response. Đo AS replication lag/version/tombstone consistency theo khả năng AS, không giả định failover luôn đúng.

### 34.3. L2 Redis cross-region

Global Redis có thể khiến L2 p99 cao. So local L1 hit, L2 network hit và direct AS request theo cùng region.

### 34.4. Cache warmup sau rolling deploy

Một region vừa scale thêm nodes có L1 misses lớn; đánh dấu deployment events trên dashboard và so warmed windows.

## 35. Đo resilience khi AS outage mà không thưởng cho fail-open

Trong outage, AS attempts có thể giảm 100% vì circuit breaker mở, trong khi hầu hết protected requests bị fail closed. **Giảm QPS không chứng minh cache hiệu quả**.

### 35.1. Metrics bổ sung

| Metric | Nghĩa |
|---|---|
| `fallback_verified_uses_total` | Verified snapshot còn hạn được dùng khi AS unavailable. |
| `fallback_denied_total` | Không có snapshot phù hợp hoặc fresh-only policy. |
| `as_dependency_failure_total` | Timeout/429/5xx/TLS phân loại. |
| `breaker_open_seconds` | Thời gian ngừng gọi AS. |
| `bulkhead_rejected_total` | Calls bị từ chối vì resource bounds. |
| `authn_unavailable_total` | Không thể xác minh, protected request deny/unavailable. |
| `snapshot_deadline_exceeded_total` | Cached evidence hết hạn, không được gia hạn. |
| `api_authorized_success_total` | Business operations được phục vụ sau **đủ authz**, không phải mọi HTTP 200. |

### 35.2. AS 401 khác RS 401

AS HTTP 401 cho RS introspection client do credential rotate không chứng minh bearer token invalid. Ghi `as_http_status` và `rs_status` riêng theo stage/outcome. Không negative-cache AS caller errors như `active=false`.

### 35.3. Fail closed là invariant

Cache miss/expired khi AS outage → không tạo authenticated principal. Verified snapshot chỉ được dùng trong immutable deadline, đúng issuer/audience/expiry/revoke policy và route được phê duyệt.

### 35.4. Recovery time

Đo từ AS khỏe trở lại tới khi circuit breaker half-open và token verification hoạt động bình thường; kiểm không có negative-cache outage entries hay positive sliding TTL còn lại.

## 36. Revocation event lag và stale-write race

Một trường hợp đặc biệt:

```text
T0: RS bắt đầu introspection T, AS replica version=4 trả active=true.
T1: AS commit revoke(T), version=5.
T2: Invalidation event xóa cache(T).
T3: In-flight response từ T0 về.
T4: RS ghi lại active=true/version=4 nếu không có fencing.
```

Đây là **stale write** có thể hồi sinh token. Không chỉ đo hit ratio; cần đo invalidation age, authoritative version mismatches và acceptance-probe failures.

### 36.1. Security counter cho known revocation conflicts

Một counter `cache_stale_write_blocked_total` là tín hiệu version fencing hoạt động; **không được suy counter=0 nghĩa không có race**. Test bằng deterministic barriers/concurrency harness.

### 36.2. Event lost và tombstone retention

Nếu event bị mất hoặc tombstone bị purge trước stale responses, TTL vẫn phải bound staleness. Đo backlog, queue failure, propagation lag và multi-region behavior.

### 36.3. Không cần raw token để log invalidation

Dùng protected token/grant IDs hoặc HMAC fingerprints trong restricted security audit, không đưa bearer string vào message/event bus toàn hệ thống hoặc metrics labels.

## 37. Alert: ưu tiên security correctness trước cache performance

| Alert | Mức đề xuất | Hành động |
|---|---|---|
| Synthetic expired token được accepted. | **Security page**. | Disable affected cache path; kiểm expiry guard. |
| Known-revoked token được accepted sau authoritative tombstone. | **Security page**. | Kiểm stale write/version/caches. |
| Wrong issuer/audience accepted. | **Security page**. | Kiểm trust partition và policy; invalidate affected entries. |
| Revoke delay vượt security SLO. | **Security high**. | AS replica/invalidation TTL diagnosis. |
| AS caller HTTP 401/403 spike. | **Config/security high**. | Kiểm secret rotation/Client permissions. |
| AS 429/5xx/timeout spike. | **SRE availability high**. | Rate limits, breaker, fail-closed outcome. |
| Positive hit ratio giảm mạnh. | Performance warning. | Churn/cold start/evictions. |
| AS attempts per protected request tăng. | Capacity warning. | Retry storm, misses, bypass changes. |
| API p99 tăng dù cache hit cao. | Performance warning. | Redis/network/GC/pool. |
| Cache memory/evictions tăng liên tục. | Capacity warning. | Entry weight/admission/TTL policy. |
| Negative token admission flood. | Abuse warning. | Rate limit/size bounds. |
| Probe coverage bị mất. | Observability high. | Không coi zero violations là an toàn. |

### 37.1. Alert theo volume và traffic mix

Hit ratio biến động do không có traffic hoặc token churn hợp lệ; đặt minimum sample count, compare theo route tier/region và annotate deployments. Không page vì p99 trên 3 samples.

### 37.2. Không chờ nhiều security breaches

Một ground-truth expired/revoked/wrong-audience acceptance test xác nhận có thể đủ để dừng rollout. Không đòi cùng lỗi xuất hiện 100 lần chỉ để vượt metric threshold.

## 38. Dashboard bố cục ba lớp

Một dashboard hiệu quả có thể chia:

### Lớp 1 — Tình trạng hiện tại

- API traffic RPS và authorized success rate.
- Effective positive hit ratio, negative hit ratio.
- AS attempts per protected request, AS dependency failures.
- Authn p95/p99 và API p95/p99.
- Security guardrails: expired accept, wrong audience accept, revoke probe SLO.

### Lớp 2 — Tìm nguyên nhân

- L1/L2 lookup outcome và latency.
- Cache memory, eviction, admission rate.
- Single-flight join/wait, retries amplification.
- AS HTTP 200 active/inactive, AS 401 caller, 429/5xx/timeout.
- Cache snapshot age/TTL remaining.
- Circuit breaker/bulkhead state.
- Route tier, trusted issuer alias, region breakdown.

### Lớp 3 — Cost và security assurance

- AS saved calls/s và capacity model vs baseline.
- Cache infrastructure cost/resident memory.
- Revocation effective delay histogram theo region.
- Failover/stale replica warnings.
- Probe run coverage, integrity mismatch results.
- Token/secret logging scans và key lifecycle indicators.

**Không dùng badge “Cache Healthy” khi latency tốt nhưng probes không hoạt động hoặc revoke SLO fail.** Security guardrails phải ở cùng trang với performance KPIs.

## 39. Báo cáo kết quả với caveats đúng mực

Một báo cáo kỹ thuật có thể ghi:

```text
Analysis window (illustrative):
  2026-12-05 09:00–10:00 UTC
  service/region: tasks-api / ap-southeast-1
  route tier: read_bounded
  eligible requests: 2.4 million
  positive usable hits: 73%
  negative hits: 2%
  AS attempts per protected request: 0.31
  authn p99 baseline/cache: 280 ms / 96 ms
  API p99 baseline/cache: 550 ms / 370 ms
  revoke SLO: 5 s
  observed synthetic worst delay: 3.8 s
  probe coverage: all 3 serving regions
  expired-token acceptance negative tests: 0 failures
  added L1 heap: 300 MB per pod
  added L2 Redis memory: 2 GB
  caveats: AS healthy, warm cache, matched canary,
           synthetic probe sampling interval 500 ms
```

**Tất cả số liệu ở đây đều giả định**, không phải số đo người dùng hay production thật.

### 39.1. Absolute và relative gain

Authn p99 giảm `280−96=184ms`; tương đối `(280−96)/280 ≈ 65,7%`. API p99 giảm `550−370=180ms`; tương đối `≈32,7%`. Các percentiles **không cộng tuyến tính** giữa stages; đây là hai số đo riêng, không suy một từ số kia.

### 39.2. Không tuyên bố zero incidents nếu không quan sát đầy đủ

`0 probe failures` chỉ đúng cho những synthetic probes đã chạy với coverage và resolution đã công bố; không chứng minh có zero false acceptances cho mọi token/region/time.

### 39.3. Net benefit cần cost thật

Đếm saved calls không đồng nghĩa hóa đơn AS giảm ngay; cần xem autoscaling thresholds, instance reservations, DB load, Redis cost và maintenance overhead.

## 40. Runbook khi hit ratio giảm đột ngột

### Bước 1 — Kiểm số đo có đáng tin

Kiểm exporter, sample count, counter reset, missing pods, labels, rate window. Dashboard 0% vì no traffic không phải cache outage.

### Bước 2 — Phân tích mẫu số

Kiểm eligible traffic ratio vs fresh-only bypass. Một thay đổi routing làm nhiều admin requests hơn có thể giảm global hit ratio dù cache read vẫn tốt.

### Bước 3 — So positive và negative

Positive hit giảm vì token churn hay negative admissions tăng do bot? Tránh gộp hai loại; check legitimate traffic.

### Bước 4 — L1/L2 phân tầng

L1 misses tăng do rolling restart, L2 evictions tăng do memory, hay Redis latency/network issue? Đọc layer-specific metrics, không chỉ effective hits.

### Bước 5 — Kiểm TTL/policy change

Có đổi `max-cache-ttl`, token `exp`, revoke staleness budget, issuer/audience/trust policy hoặc route risk tiers không? Không tăng TTL vượt SLO để “sửa metric”.

### Bước 6 — Kiểm AS attempts và retries

Nếu hit giảm nhưng AS calls không tăng, có thể circuit breaker open hoặc single-flight suppressing; kiểm logical verifications, attempts, error outcomes.

### Bước 7 — Kiểm AS health

Phân biệt AS `active=false` spike, caller HTTP 401, 429, 5xx và network timeouts. AS credential rotation lỗi không phải token revocation.

### Bước 8 — Kiểm correctness

Kiểm revoked/expired probes và trust isolation trước khi tối ưu lại TTL. Nếu security fail, disable affected fallback/cache policy theo incident response.

### Bước 9 — Kiểm capacity

L1 heap/GC, Redis memory/evictions, connection pools, serialization time và hot keys. Có thể cache hit cao nhưng p99 xấu.

### Bước 10 — Kiểm traffic shifts

Login storms, refresh-token rotation, tenant/region changes, edge load redistribution, user behavior. Baseline phải normalize traffic mix.

### Bước 11 — Thử khôi phục an toàn

Rollback deployment/config đã làm correctness fail; giữ AS remote verification hoặc fail closed. Không mở `permitAll`, không disable TLS hoặc nâng TTL bất chấp revoke SLO.

### Bước 12 — Kết luận và regression

Ghi root cause, điều kiện tái hiện, metric contract change, tests mới và owner. Khi cải thiện performance, xác minh lại revocation/expiry/audience guardrails.

## 41. Ma trận kiểm thử đo hiệu quả cache: 80 tình huống

Các bài kiểm thử phải đánh giá **metric chính xác và security behavior**, không chỉ xác nhận một endpoint trả HTTP 200.

| # | Nhóm | Tình huống | Kỳ vọng kiểm thử |
|---|---|---|---|
| 1 | Accounting | Eligible request L1 positive hit. | Ghi một final `positive_hit`. |
| 2 | Accounting | L1 miss, L2 positive hit. | Final positive hit một lần; layer counters riêng. |
| 3 | Accounting | L1 miss, L2 miss, AS active. | Final miss một lần; AS attempt một lần. |
| 4 | Accounting | AS `active=false` được negative-cache. | Future negative hit deny, không tính positive. |
| 5 | Accounting | Request missing Bearer. | Bypass/no-token, không eligible miss. |
| 6 | Accounting | Malformed Bearer request. | Parser deny; không lookup token cache. |
| 7 | Accounting | Admin route fresh-only. | Bypass fresh_required; không tính eligible. |
| 8 | Accounting | Single-flight waiter. | Coalesced accounting không double-count miss. |
| 9 | Accounting | AS HTTP attempt retry 2 lần. | Attempts=3, logical verification=1. |
| 10 | Accounting | Circuit breaker open. | No AS attempt, no cache success giả. |
| 11 | Math | Positive hit = 70/100 eligible. | Dashboard hiển thị 70%, không 70/total API. |
| 12 | Math | Negative hit = 20/100 eligible. | Không báo 90% authenticated. |
| 13 | Math | L1 hit=60/100, L2 hit=30/40. | Effective hit=90/100, không 135%. |
| 14 | Math | Denominator bằng 0. | N/A/no sample, không hiểu lầm 0%. |
| 15 | Math | Counter reset sau pod restart. | `rate` xử lý reset, không negative RPS. |
| 16 | Math | Một pod mất metrics export. | Coverage alert; không tính toàn cluster mù. |
| 17 | Math | Region mix thay đổi. | Stratified ratios không gán cho cache. |
| 18 | Math | Fresh-only share tăng 20%. | Eligible hit metric không bị bóp méo. |
| 19 | Math | Retry storm khi AS 503. | Attempts/logical ratio tăng và alert. |
| 20 | Math | Shadow calls 1% hits. | Count `purpose=shadow` riêng. |
| 21 | Performance | Warm L1 hit. | Authn stage latency thấp, no AS call. |
| 22 | Performance | Cold L1 + warm L2. | L2 latency và L1 promotion measured. |
| 23 | Performance | Cold L1/L2, AS healthy. | Miss latency/AS attempt measured. |
| 24 | Performance | Redis p99 cao dù hit ratio cao. | API p99 degradation detected. |
| 25 | Performance | AS p99 3s trên 1% requests. | Authn p99/overall deadline measured. |
| 26 | Performance | Single-flight owner chậm. | Waiter latency tracked. |
| 27 | Performance | Pool acquisition timeout. | Correct error class và duration. |
| 28 | Performance | Histogram bucket thiếu 100ms. | SLO metric validation phát hiện. |
| 29 | Performance | P99 pod values average. | Review/test từ chối aggregation sai. |
| 30 | Performance | Only 20 samples/5m. | Insufficient-sample warning. |
| 31 | Token | Active T có metadata đúng. | Cache hit chỉ khi full validation đạt. |
| 32 | Token | T expired, entry vẫn tồn tại. | Deny; `MISS_EXPIRED`, zero false accept. |
| 33 | Token | T ở boundary `now==exp`. | Deny. |
| 34 | Token | Cache deadline đúng bằng now. | Deny. |
| 35 | Token | AS trả confirmed `active=false` sau cache active. | Invalidate positive, deny. |
| 36 | Token | AS HTTP 500 bị negative-cache. | Negative-cache policy test fail. |
| 37 | Token | AS HTTP 401 RS caller credentials sai. | Caller-auth error riêng, không inactive. |
| 38 | Token | AS HTTP 429. | Throttled, bounded retry, không inactive. |
| 39 | Token | AS HTTP 200 thiếu Boolean `active`. | Malformed; không positive-cache. |
| 40 | Token | AS HTTP 200 `"active":"true"`. | Reject schema, không coerce. |
| 41 | Trust | Token Billing tại Tasks RS. | Exact audience reject dù cache present. |
| 42 | Trust | Token AS-A tại RS trust AS-B. | Reject cross-issuer. |
| 43 | Trust | Cache key thiếu issuer namespace. | Negative test detect trust mix-up. |
| 44 | Trust | Cache key chỉ dùng `sub`. | Reject token cross-scope/expiry reuse. |
| 45 | Trust | Tenant A token request tenant B object. | Business authorization deny. |
| 46 | Trust | Snapshot thiếu `exp` khi contract yêu cầu. | No indefinite positive fallback. |
| 47 | Trust | Refresh token trình như access token. | Reject token-type confusion. |
| 48 | Trust | DPoP-bound token thiếu current proof. | Deny, cache không thay sender binding. |
| 49 | Trust | mTLS-bound token thiếu cert binding. | Deny. |
| 50 | Trust | Cache digest key leak qua metrics labels. | Privacy/security test fail. |
| 51 | Revocation | AS commit revoke T. | Probe RS cuối cùng deny trong accepted SLO. |
| 52 | Revocation | L1 cache chưa nhận invalidation. | TTL/version controls bound staleness. |
| 53 | Revocation | L2 invalidated, L1 vẫn cached. | No unauthorized acceptance beyond SLO. |
| 54 | Revocation | Stale active write sau tombstone. | CAS/version fencing rejects write. |
| 55 | Revocation | Revoke event bị mất. | TTL vẫn bound worst staleness. |
| 56 | Revocation | AS replica stale active sau revoke. | Ground-truth probes phát hiện violation. |
| 57 | Revocation | Clock skew giữa RS nodes. | Expiry/revocation guardrails vẫn hiệu lực. |
| 58 | Revocation | Backup restore cache cũ. | Không hồi sinh token expired/revoked. |
| 59 | Revocation | Positive TTL > revoke budget. | Config validation/test fail. |
| 60 | Revocation | Emergency disable cached fallback. | Fresh-only có hiệu lực và được audit. |
| 61 | Capacity | Redis memory gần maximum. | Eviction/bytes alerts. |
| 62 | Capacity | L1 GC pause tăng sau cache rollout. | Cost/latency panel phản ánh. |
| 63 | Capacity | Random invalid token flood. | Bounded negative cache/admission. |
| 64 | Capacity | 500 requests cùng T cache miss. | Single-flight tránh stampede, bounded waiters. |
| 65 | Capacity | 500 requests token khác nhau. | AS bulkhead/rate limit hoạt động. |
| 66 | Capacity | L2 outage. | AS overload không tạo fail-open. |
| 67 | Capacity | AS circuit OPEN. | Saved calls do breaker không tính cache hit. |
| 68 | Capacity | Token churn sau login wave. | Hit ratio change có giải thích workload. |
| 69 | Capacity | Rolling deploy cold L1. | Warmup window được annotate. |
| 70 | Capacity | Region B high RTT. | Region metrics và p99 thấy vấn đề. |
| 71 | Observability | Labels chứa raw token. | Reject instrumentation/deploy. |
| 72 | Observability | Labels chứa `sub`/email. | Reject privacy/cardinality breach. |
| 73 | Observability | Untrusted tenant header làm label. | Reject unbounded tag values. |
| 74 | Observability | HTTP body `token=...` vào logs. | Redaction test fail. |
| 75 | Observability | AS response JSON chứa PII được log. | Redaction test fail. |
| 76 | Observability | Metrics pipeline outage. | Không tự suy zero security failures. |
| 77 | Experiment | Control không cache nhưng vẫn authn. | Same security policy; baseline valid. |
| 78 | Experiment | Treatment cache bỏ audience check. | Rollout blocked do security divergence. |
| 79 | Experiment | Canary p99 tốt nhưng revoke SLO fail. | Rollback, không claim success. |
| 80 | E2E | Issue → cache → revoke/outage → deny. | Policy correctness + latency/cost reported. |

### 41.1. Không kiểm chỉ một HTTP status

Một test phải xác nhận:
- Có principal được tạo không, với đúng authorities?
- Controller/business side effects có xảy ra khi deny không?
- AS HTTP call count và retry count đúng không?
- Cache hit/miss/bypass/coalesced metrics có cộng trùng không?
- Time-to-deny sau revoke có ground truth không?
- Logs/traces/metrics có rò token hoặc RS Client secret không?

### 41.2. Sử dụng fake clock thay vì sleep kéo dài

Các test expiry cần inject `Clock`/monotonic time abstraction. Không nên `Thread.sleep(6000)` cho hàng trăm test, vừa chậm vừa flakey.

## 42. Ví dụ kiểm thử boundary bằng Java Clock

Một cấu trúc test tối giản:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class SnapshotDeadlineTest {

    static boolean usable(Instant now,
                          Instant cacheNotAfter,
                          Instant tokenExpiresAt) {
        return now.isBefore(cacheNotAfter)
            && now.isBefore(tokenExpiresAt);
    }

    @Test
    void deadlineIsExclusive() {
        Instant verifiedAt =
            Instant.parse("2030-01-01T00:00:00Z");
        Instant deadline = verifiedAt.plusSeconds(3);
        Instant tokenExp = verifiedAt.plusSeconds(30);

        Clock before = Clock.fixed(
            deadline.minusNanos(1), ZoneOffset.UTC
        );
        Clock atDeadline = Clock.fixed(
            deadline, ZoneOffset.UTC
        );

        assertTrue(usable(
            before.instant(), deadline, tokenExp
        ));
        assertFalse(usable(
            atDeadline.instant(), deadline, tokenExp
        ));
    }

    @Test
    void expiredTokenCannotBeUsedEvenIfCacheStillLives() {
        Instant now = Instant.parse("2030-01-01T00:00:05Z");
        Instant cacheNotAfter = now.plusSeconds(10);
        Instant tokenExp = now.minusSeconds(1);

        assertFalse(usable(now, cacheNotAfter, tokenExp));
    }
}
```

Đây chỉ là **boundary test của TTL/expiry**, chưa kiểm issuer/aud/scope/revoke/sender proof. Production eligibility phải áp thêm tất cả security constraints và test races ở distributed cache.

### 42.1. Assertions cho security policy

Với synthetic T:

```text
when AS returns active=false:
  principal NOT created
  previous positive snapshot NOT accepted
  cache result = deny / invalidated

when AS times out and no verified snapshot:
  principal NOT created
  no fabricated negative active=false result

when AS times out and snapshot is within deadline:
  only allowed low-risk route may use it
  still check aud/scope/tenant/object
  cache deadline MUST NOT move forward
```

### 42.2. Integration tests phải đi qua Bearer filter

Spring Security Test `opaqueToken()` giúp giả lập principal trong MockMvc, **không chứng minh HTTP introspection/cache được gọi**. Dùng raw synthetic Bearer header và fake AS (WireMock/MockWebServer/tương đương) cho HTTP/cache integration.

## 43. Case study A — Hit ratio 98% nhưng token revoked vẫn hoạt động

### 43.1. Tình huống

Tasks RS giữ positive introspection snapshots 30s. Dashboard `cache.hit=98%`, AS QPS giảm mạnh. Nhưng incident runbook đo thấy một revoked token tiếp tục được chấp nhận 22s sau AS commit.

### 43.2. Vấn đề

Security policy yêu cầu revoke delay tối đa 5s; cache đạt performance nhưng **vi phạm correctness/security**.

### 43.3. Khắc phục

Giới hạn TTL theo revocation budget, thêm authoritative invalidation/version fencing, test mất event và replica lag. Chạy ground-truth revocation probes theo region, không chỉ theo trung bình cluster.

### 43.4. Bài học

**Hit ratio cao không bù được một cửa sổ chấp nhận token bị thu hồi vượt SLO.**

## 44. Case study B — Cache hit ratio tăng vì bot gửi token rác

### 44.1. Tình huống

API nhận lặp lại nhiều invalid tokens. Negative cache hit ratio tăng từ 10% lên 90%. Dashboard dùng tổng positive+negative hit ratio, tuyên bố cache thành công.

### 44.2. Vấn đề

Legitimate active-token hit ratio không đổi, còn invalid-token spray làm tăng Redis entries/evictions. Một số clients hợp lệ bị ảnh hưởng p99.

### 44.3. Khắc phục

Tách positive và negative hits, đo admission cardinality/capacity và AS confirmed inactive rate. Rate limit abuse, bounded negative cache. Báo metrics theo eligible legitimate population có định nghĩa và không dùng raw token labels.

### 44.4. Bài học

**Một cache từ chối nhanh token rác không đồng nghĩa user requests được xác thực hiệu quả.**

## 45. Case study C — L1 60% + L2 75% bị báo thành 135%

### 45.1. Tình huống

SRE cộng `L1_hit_ratio=60%` với `L2_hit_ratio=75%` vì cả hai đều là "cache layers".

### 45.2. Vấn đề

Mẫu số của L2 chỉ gồm **40% requests đã L1 miss**.

### 45.3. Tính đúng

Trong 100 requests, L1 hit 60; L1 miss 40; L2 hit 30 trong 40. Effective hit = `(60+30)/100=90%`. L2 conditional hit = 75%, không cộng trực tiếp.

### 45.4. Bài học

**Mẫu số khác nhau không thể cộng percentages**. Dùng final effective-hit counter một lần/request để báo toàn pipeline.

## 46. Case study D — Cache hit 95% nhưng p99 API chậm hơn

### 46.1. Tình huống

RS thêm distributed Redis L2 ở region xa. Cache hit ratio tăng, nhưng p99 L2 lookup 350ms. Direct AS introspection tại region gần chỉ p99 120ms.

### 46.2. Vấn đề

L2 làm request path thêm RTT/serialization/pool wait; hit ratio không mô tả response-time value.

### 46.3. Khắc phục

Đo L1/L2 latency tách biệt, AS latency, authn/API end-to-end. Xem local Redis/near-cache hoặc direct AS khi miss theo policy. Không tăng TTL để che network.

### 46.4. Bài học

**Hit không chắc rẻ hơn miss**; phải đo latency và resource cost thực.

## 47. Case study E — AS outage làm giảm attempts 99%, dashboard tưởng tối ưu

### 47.1. Tình huống

AS gặp outage, circuit breaker OPEN. Outbound AS attempts giảm 99%. Cùng lúc, phần lớn API requests không có cached verified evidence nên bị fail closed.

### 47.2. Vấn đề

Grafana hiển thị "AS cost saving 99%" nhưng authorized success rate giảm rất mạnh. Đây là **suppression do outage/breaker**, không phải caching success.

### 47.3. Khắc phục

Tách `saved_by_cache`, `suppressed_by_breaker`, `authn_unavailable` và `verified_fallback_uses`. Đặt API success SLI và security guardrails cạnh AS QPS trên dashboard.

### 47.4. Bài học

**Ít gọi AS không phải là thành công nếu Resource Server không xác minh được token hoặc phục vụ người dùng.**

## 48. Case study F — Stale-write hồi sinh token sau invalidation

### 48.1. Tình huống

AS commit revoke T, RS nhận event xóa cache key. Một introspection request đã bắt đầu trước revoke trả kết quả active=true cũ và ghi lại cache.

### 48.2. Vấn đề

Xóa Redis key không đủ khi có in-flight writes. Cache hit ratio không phát hiện unauthorized acceptance, vì entry trông giống positive hit bình thường.

### 48.3. Khắc phục

Atomic version/tombstone/CAS fencing theo trusted AS state, TTL bound, revoke synthetic race tests, alert on known-revoked acceptance. Đo last RS denial sau commit.

### 48.4. Bài học

**Kiểm correctness của cache writes quan trọng ngang với đo tốc độ của cache reads.**

## 49. Case study G — Rolling deploy làm hiệu quả cache giảm giả

### 49.1. Tình huống

Triển khai 50 pods mới vào giờ cao điểm; L1 cache tất cả cold, Redis L2 vẫn khỏe. Trong 10 phút đầu, L1 hit ratio giảm mạnh.

### 49.2. Vấn đề

Dashboard lấy 5 phút cold-start rồi so với steady state hôm trước. Không có thay đổi TTL/policy, nhưng kết luận cache vừa bị regression.

### 49.3. Khắc phục

Annotate deployment, phân tách warmup windows, xem L2 conditional hit và effective overall hit, AS QPS, cache memory. So các cohorts cùng trạng thái warm/cold.

### 49.4. Bài học

**Hiệu quả cache phụ thuộc workload và giai đoạn vòng đời của instances**, không thể đọc khỏi một con số snapshot.

## 50. Checklist triển khai đo cache an toàn

1. Đã định nghĩa `eligible request` và `protected request` riêng?
2. Có phân biệt positive/negative hit, miss, bypass, coalesced?
3. Mỗi eligible request có đúng một final decision event?
4. Có tách layer lookups và effective usable hits?
5. Positive hit có thật sự qua exact audience/issuer/expiry/tenant policy?
6. Các event `active=false` không bị coi authenticated hit?
7. Timeout/429/5xx/AS caller 401 có bị phân loại thành inactive không?
8. AS attempts và logical verifications có đo riêng?
9. Retry attempts được tính chính xác trong AS QPS?
10. Circuit-open suppression không bị tính saved_by_cache?
11. Hit ratio có mẫu số và window rõ?
12. Dashboard hiển thị sample count/N/A khi ít traffic?
13. p95/p99 dùng histogram có bucket đủ resolution?
14. Không average percentiles giữa pods/regions?
15. Có authn total và API end-to-end latency?
16. Có L1/L2 lookup latency, pool wait và serialization duration?
17. Có cache snapshot age và fixed-deadline remaining metrics?
18. Có false-acceptance ground-truth synthetic tests?
19. Có AS authoritative revoke commit timestamp?
20. Revocation SLO đo tới RS cuối cùng deny?
21. Có kiểm TTL không vượt `exp` và accepted revocation budget?
22. Có kiểm stale write/invalidation races với version/tombstone?
23. Có tests L1/L2 shared cache invalidation?
24. Cache key có HMAC/trusted issuer/recipient isolation?
25. Sender proof DPoP/mTLS có vẫn được kiểm mỗi request?
26. Object/tenant authorization có chạy khi cache hit?
27. Có negative cache capacity/admission limits chống flood?
28. Logs và metrics có tránh raw token/secret/PII/fingerprints?
29. Micrometer tags có bounded enum/trusted values?
30. Redis/heap/GC/eviction/cost có được đo?
31. Có baseline với cùng security policy, không `permitAll`?
32. Có canary/controlled rollout và matched workload?
33. Có load test cold/warm, hot/one-shot và invalid spray?
34. Có game day AS outage, Redis outage, revoke storm?
35. Có nhiều TTL points và security-constrained ROI?
36. Có per-region/issuer/route-tier breakdown?
37. Có alert khi synthetic probes ngừng chạy?
38. Có rollback policy khi expired/revoked/wrong-audience accepted?
39. Có runbook phân biệt AS HTTP 401 caller với token invalid?
40. Có owner chịu trách nhiệm metric contract và risk acceptance?

## 51. Câu hỏi tự kiểm tra và đáp án

**1. Vì sao hit ratio 95% chưa đủ khẳng định introspection cache tốt?**  
Vì cần biết hit có usable/trusted không, API p99/AS attempts giảm bao nhiêu và revocation/expiry/trust SLO còn đạt hay không.

**2. Positive hit ratio và total hit ratio khác gì?**  
Positive hit là cached verified active dùng cho authentication; total hit có thể cộng negative cache dùng để deny. Hai nhóm không có cùng ý nghĩa về user success.

**3. Cache bypass do admin route fresh-required có tính là miss không?**  
Không. Route không được phép cache theo policy; ghi bypass riêng và vẫn tính AS outbound attempts của fresh verification.

**4. Nếu L1 hit 60/100, L2 hit 30/40 L1 misses thì effective hit bao nhiêu?**  
90/100 = 90%; L2 conditional hit 75%, không được cộng 60%+75%.

**5. Tại sao một request có cache hit và một request có L2 lookup found chưa chắc tương đương?**  
L2 entry có thể expired, wrong audience/issuer hoặc bị revoke, không usable. Chỉ tính effective hit sau policy validation.

**6. AS HTTP 200 mang `{"active":false}` có được tính cache authentication success không?**  
Không. Đây là confirmed inactive, RS phải deny; negative cache có thể giảm remote calls nhưng không cấp principal.

**7. AS HTTP 401 của introspection caller là gì?**  
Có thể RS Client ID/secret/permission sai, chưa có kết quả về token state. Phân loại caller-auth error, không tạo negative active=false.

**8. Vì sao AS HTTP 429/5xx/timeout không được negative-cache như `active=false`?**  
Vì đó là dependency error, không có bằng chứng token inactive. Cache sai tạo false denials và che sự cố.

**9. HTTP attempts/protected request có thể lớn hơn 1 không?**  
Có, khi retries nhiều lần cho một logical verification hoặc instrument thêm calls sai population. Phải tách retries, probes, shadow traffic.

**10. Circuit breaker open làm AS calls giảm 90% có chứng minh cache tránh được 90% requests không?**  
Không. Có thể requests đang fail closed và không được phục vụ. Đo fallback verified uses, authn unavailable và actual authorized success.

**11. Vì sao dùng p99 thay chỉ average?**  
AS/cache stalls, connection pool exhaustion và tail retries ảnh hưởng một tỷ lệ nhỏ requests nhưng tác động lớn tới API SLO.

**12. Có thể lấy p99 trên từng pod rồi average ra p99 cluster?**  
Không. Cần aggregate histograms hoặc dùng phân phối requests toàn cluster, với bucket strategy tương thích.

**13. Khi histogram không có bucket 100ms, có đo chính xác SLO 100ms bằng đếm bucket không?**  
Không. Cần bucket đúng hoặc phương pháp khác; histogram quantile là ước lượng theo bucket resolution.

**14. Token `exp` đã qua nhưng cache còn TTL, có thể dùng không?**  
Không. Token expiration luôn là upper bound, và `now==exp` cũng là expired.

**15. Revocation SLO đo từ điểm nào tới điểm nào?**  
Từ AS authoritative revoke commit tới thời điểm mọi RS được bao phủ trong yêu cầu không còn chấp nhận token, với probe/ground-truth evidence.

**16. AS trả HTTP 200 cho `/revoke` có chứng minh tất cả RS đã chặn token không?**  
Không. RS caches/AS replicas/events có propagation lag; cần đo protected requests đến từng RS/region.

**17. Một cache có TTL 30s nhưng revocation SLO 5s có ổn không?**  
Không thể đảm bảo chỉ bằng TTL. Nếu dựa vào invalidation nhất quán mạnh phải chứng minh end-to-end; nếu không, TTL vượt budget là rủi ro.

**18. Vì sao chỉ xóa Redis key khi revoke chưa đủ?**  
In-flight introspection active cũ có thể ghi lại entry sau xóa; cần version/tombstone/CAS hoặc consistency tương đương.

**19. Đo false acceptance từ cache hits logs đã đủ không?**  
Không. Cache không tự biết AS đã revoke. Cần authoritative events, synthetic probes và/hoặc shadow checks có kiểm soát.

**20. Shadow introspection có thể xác nhận 0% errors tuyệt đối không?**  
Không. Sampling có thể bỏ sót rare cases và làm tăng AS load. Phải công bố coverage/uncertainty.

**21. Tại sao negative-cache random tokens có nguy cơ DoS?**  
Attacker tạo nhiều keys duy nhất khiến memory/Redis entries tăng dù ít hit. Cần bounded size, admission policy và rate limit.

**22. Có nên đặt raw token/HMAC fingerprint thành Prometheus label?**  
Không. Token là credential, fingerprint có thể liên kết danh tính và gây cardinality cao. Dùng issuer alias/route tier low cardinality.

**23. API p99 giảm 20% nhưng authn p99 giảm 60% có mâu thuẫn không?**  
Không. End-to-end latency còn business DB/network và các quantiles không cộng tuyến tính.

**24. Vì sao cache warmup phải được đánh dấu khi so before/after?**  
Cold cache sau pod restart/deploy có miss ratio cao, so với warm cache không công bằng.

**25. Điều kiện quan trọng nhất để tuyên bố cache hiệu quả?**  
**Lợi ích latency/AS cost được đo trên đúng traffic population, và tất cả security correctness guardrails (expiry, revocation, issuer/audience/scope/object rights, sender proof) vẫn đạt.**

## 52. Bài thực hành có thể áp dụng ngay

### 52.1. Thực hành A — Xây metric contract

Tạo một bảng với tất cả outcomes: positive_hit, negative_hit, miss, coalesced, bypass. Xác định denominator cho mỗi ratio. Viết test chứng minh một eligible request chỉ ghi một final decision metric.

### 52.2. Thực hành B — Tính tay L1/L2

Cho 10.000 requests, L1 hit 6.000; trong 4.000 misses, L2 hit 3.000; trong 1.000 misses L2 có 200 coalesced. Tính effective hit ratio, L2 conditional hit, AS logical verifications dự kiến. So kết quả với dashboards.

*Gợi ý:* Effective hit = (6.000 + 3.000)/10.000 = 90%; L2 conditional = 3.000/4.000 = 75%; nếu 200 waiters không tạo HTTP riêng, remote logical verifications còn khoảng 800, trước fresh-only bypass/retry.

### 52.3. Thực hành C — Micrometer + PromQL

Instrument cache-decision counter và AS HTTP attempts, kiểm actual naming từ `/actuator/prometheus`, viết positive hit query trên 5m, p99 authn latency và attempts/protected request. Thêm sample count/N/A guard.

### 52.4. Thực hành D — TTL frontier

Dùng cùng workload kiểm TTL 0/1/2/3/5s với synthetic tokens. Đo hit ratio, AS calls, authn p99, snapshot age p99 và revoke-probe worst delay. Chọn TTL tối ưu **trong giới hạn SLO**, không chọn hit cao nhất.

### 52.5. Thực hành E — Revocation probe đa node

AS commit revoke T tại timestamp có thẩm quyền; poll protected endpoint trên 3 RS nodes dùng fixed synthetic T. Ghi node cuối cùng deny, sampling interval và mỗi region's delay. Không in token lên dashboard.

### 52.6. Thực hành F — Stale-write race

Dùng concurrency barriers:
1. Remote introspection T active từ replica cũ bắt đầu.
2. AS revoke T và phát tombstone version lớn hơn.
3. Release old response trả về.
4. Assert cache atomic write fencing từ chối snapshot cũ.
5. Assert protected API deny T.

### 52.7. Thực hành G — Negative cache flood

Gửi hàng chục nghìn synthetic random inactive tokens vào mock AS. Đo cache admissions, size, eviction rate, CPU/heap và AS request count. Bảo đảm max size/rate limit và không raw token leakage.

### 52.8. Thực hành H — AS outage và circuit breaker

Mock AS lần lượt 429/503/timeout; RS phải phân loại dependency, không negative-cache như inactive. Với verified snapshot còn hạn, only approved route may use bounded fallback; cache miss/expired/fresh-only phải fail closed.

### 52.9. Thực hành I — A/B và warmup

Chạy control không cache và treatment có cache trên cùng phân phối tokens/routes với sticky cohorts. Đánh dấu cold-start, warm-up, steady-state, so sánh p99/AS calls/revoke SLO. Xác định nguy cơ ảnh hưởng chéo do chia sẻ tài nguyên AS/Redis.

### 52.10. Thực hành J — Privacy regression

Tạo tests quét log/tracing/metric labels khi gặp invalid token, AS 401/429/5xx và Redis failures. Không được chứa raw `Authorization` header, `token=` body, Client secret, email, subject hoặc token fingerprint.

## 53. Tài liệu tham khảo

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`/metadata, introspection caller authentication và privacy implications.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): access token Bearer transport và `invalid_token`/`insufficient_scope` semantics.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): AS/Client/RS, token expiration/refresh và scopes.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation behavior và propagation considerations.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): token leakage, refresh token rotation, audience/sender constraints.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource/audience scoping.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT local verification và đối chiếu với opaque introspection.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS token binding.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender constraints/replay proof; cached token status không miễn proof.
- [Spring Security Reference — Servlet OAuth 2.0 Resource Server, Opaque Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): Resource Server introspection, principal/authorities, customization.
- [Spring Security Reference — Servlet Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html): `SecurityFilterChain` và authentication filter context.
- [Spring Boot Reference — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer instrumentation.
- [Micrometer Documentation](https://docs.micrometer.io/micrometer/reference/): counters, timers, gauges, distributions và meter filters.
- [Prometheus Documentation — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/): histogram quantiles, bucket aggregation và SLO calculation.
- [Prometheus Documentation — Querying Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `histogram_quantile`.
- [Prometheus Documentation — Instrumentation](https://prometheus.io/docs/practices/instrumentation/): metric types, cardinality và label discipline.
- [Resilience4j Documentation](https://resilience4j.readme.io/docs): retry/circuit breaker/bulkhead, phân biệt load suppression với cache hits.
- [OWASP Cheat Sheet — Logging](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): security logging, token/PII redaction và safe audit.
- [OWASP Cheat Sheet — Authorization](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): object/tenant authorization không bị thay bởi authenticated cache.

Các tham khảo giúp kiểm framework/API theo version cụ thể; những tên metrics, TTL và SLO trong bài là **ví dụ thiết kế**, không phải hành vi tự động của Spring Security hay yêu cầu bắt buộc của RFC.

## 54. Kết luận: đánh giá cache bằng nhiều ràng buộc, không bằng một chỉ số

Khi đo hiệu quả **opaque token introspection caching**, cần thống nhất:

1. **Định nghĩa đúng hit/miss/bypass:** positive usable hits, negative hits, coalesced requests, L1/L2 conditional hits và real outbound AS attempts có mẫu số rõ.
2. **Đo hiệu năng thực:** cache lookup, AS latency, authentication p50/p95/p99, API end-to-end p99, CPU/memory/Redis và connection pool.
3. **Đo hiệu quả AS:** attempts/protected request, retry amplification, avoided calls normalized against baseline, chứ không lấy cache hit ratio thay tải thực.
4. **Bảo đảm security:** `active=false` phải deny; never permit token expired/revoked/sai issuer/audience/type; TTL cố định không vượt token `exp`/revocation budget; sender proof và object authorization vẫn cần.
5. **Có ground truth:** synthetic revoke/expiry tests, shadow sampling có giới hạn, per-region probes, stale-write/failover tests; không suy an toàn chỉ vì không có warnings.
6. **Thử nghiệm công bằng:** baseline cùng security policy, load test realistic token distributions, canary/A-B matched cohorts, kiểm warmup, outage và data staleness.
7. **Observability bảo mật:** Micrometer/PromQL low-cardinality metrics, không log bearer tokens, RS secrets, PII hoặc HMAC fingerprint trong labels.
8. **Ưu tiên guardrails:** một security violation thực sự có thể là lý do rollback ngay, cho dù hit ratio hoặc AS cost rất đẹp.

**Một introspection cache tốt không phải cache có nhiều hit nhất. Đó là cache giúp Resource Server phục vụ người dùng nhanh hơn, giảm các HTTP calls tới Authorization Server một cách đo đếm được, và vẫn giữ nguyên giới hạn xác thực, quyền truy cập, thời hạn và thu hồi của opaque access token.**
