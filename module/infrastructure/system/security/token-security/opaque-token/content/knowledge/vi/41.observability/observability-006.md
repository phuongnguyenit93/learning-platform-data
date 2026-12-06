# Metric cache hit cho OAuth 2.0 opaque token introspection: đo đúng hiệu quả, không che khuất rủi ro bảo mật

**Cache hit rate** là một chỉ số phổ biến khi Resource Server (RS) dùng **opaque access token** và phải gọi **Authorization Server (AS)** qua **RFC 7662 Token Introspection**. Thay vì hỏi AS ở mọi request, RS có thể tái sử dụng kết quả introspection đã xác minh trong **thời gian rất ngắn và theo chính sách an toàn**. Điều này giảm độ trễ, giảm số HTTP calls đến AS và có thể giúp hệ thống chịu tải tốt hơn. Tuy nhiên, **một cache hit không có nghĩa token chắc chắn còn active tại AS ở thời điểm hiện tại**, càng không có nghĩa request đã được phép truy cập tài nguyên.

Một dashboard ghi “**99% cache hit**” có thể che giấu nhiều vấn đề: trả lại principal quá hạn, giữ token đã revoke ngoài SLO, trộn scope giữa các Resource Server, negative cache bị attacker làm đầy, hoặc chỉ tính các request may mắn hit mà loại bỏ toàn bộ error/bypass khỏi mẫu số. Một hệ thống cũng có thể có cache hit rate 55% nhưng **an toàn và hiệu quả**, vì token churn cao và revocation yêu cầu TTL ngắn. Vì vậy, học **Metric cache hit** không phải học cách ép biểu đồ lên 100%, mà là học định nghĩa chính xác, thiết kế instrumentation, đo trade-off giữa **latency, AS load, revocation freshness, availability và security outcome**.

Bài thuộc chương **Observability** của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**: hiểu opaque access token trong OAuth 2.0, khác JWT, xác minh qua introspection, scope, audience, expiration, revocation, caching và khả năng chịu lỗi. Chủ đề trực tiếp là **metric cache hit**; ví dụ dùng Spring Security Servlet, Micrometer/Actuator, Prometheus/Grafana và kiểm thử JUnit. Các URL, token và mã nguồn là ví dụ giáo dục; cần kiểm đúng phiên bản framework và triển khai bảo mật của hệ thống.

> **Nguyên tắc trung tâm:** Cache hit là **sự kiện một truy vấn cache trả được bản ghi có thể sử dụng theo cache contract**; nó **không phải** sự kiện Authorization Server xác nhận token hiện còn active và **không phải** quyết định authorization thành công. Mỗi số liệu phải gắn rõ **tier, kết quả lookup, loại positive/negative, phạm vi RS và thời hạn**. **Không** ghi raw token, fingerprint ổn định, `sub`, client secret hay claims nhạy cảm làm metric label.

## 1. Mục tiêu học tập và tiêu chí đạt

Sau bài học, người học có thể:

1. Định nghĩa `hit`, `miss`, `expired`, `bypass`, `cache_error` và `negative_hit` một cách không chồng lấn.
2. Phân biệt **L1 hit rate**, **L2 hit rate**, **end-to-end cache hit rate**, **positive hit rate** và **AS call reduction**.
3. Xây dựng counter/timer có cardinality hữu hạn, tránh raw token hoặc user ID trong tags.
4. Instrument `OpaqueTokenIntrospector` trong Spring Security mà không thay đổi quyết định xác thực.
5. Tạo các truy vấn PromQL có mẫu số đúng và ghi chú khi dữ liệu không đủ kết luận.
6. Phân tích metric hit cùng với **latency, AS errors, `active:false`, token expiration, revocation lag và cache errors**.
7. Test counter bằng `SimpleMeterRegistry`, fake cache và clock cố định.
8. Phân vùng metric/cached projection theo RS, AS issuer/caller và policy version **không làm lộ danh tính token**.
9. Thiết kế dashboard/alert để phát hiện hit rate thay đổi, stale cache, Redis outage, credential AS sai và rủi ro fail-open.
10. Phân biệt điều kiện **observability** với **bằng chứng security** khi đánh giá revocation SLO.

**Tiêu chí nội dung đạt:** Nếu biết có 1.000 request xác thực token, 640 L1 hits, 210 L2 hits, 25 requests được coalescing và 125 outbound AS calls, người học phải tính đúng từng tỷ lệ; không cộng nhầm lượt lookup thành lượt API request và không gọi các 25 request coalesced là cache hit.

## 2. Đặt cache hit trong sơ đồ opaque token verification

```mermaid
flowchart TD
    C["Client: Authorization Bearer T"] --> RS["Resource Server / Spring Security"]
    RS --> K["Context-bound HMAC cache key"]
    K --> L1{"L1 in-process cache"}
    L1 -- "fresh hit" --> P["Verify current RS token policy"]
    L1 -- "miss / expired" --> L2{"L2 Redis cache"}
    L2 -- "fresh hit" --> P
    L2 -- "miss / expired" --> SF{"Single-flight request in progress?"}
    SF -- "join" --> W["Wait for verified result"]
    SF -- "leader" --> AS["AS /oauth2/introspect HTTPS"]
    AS --> CHECK{"RFC7662 verdict?"}
    CHECK -- "active=true" --> STORE["Cache positive until absolute deadline"]
    STORE --> P
    CHECK -- "active=false" --> DENY["Invalid token; optional bounded negative cache"]
    CHECK -- "AS unavailable" --> FAIL["Fail closed; no default principal"]
    W --> P
    P --> AUTH["Authorization scope + tenant/object"]
    AUTH --> API["Business API"]
```

**Các lớp đo nên tách riêng:**

- **API request counter:** có bao nhiêu request Bearer đi vào protected endpoint.
- **Cache lookup counter:** mỗi request thử đọc L1 và có thể thử L2; một request có thể tạo **hai lookups**.
- **Terminal resolution counter:** nguồn kết luận cho **một lần xác minh logical token** là L1, L2, AS, single-flight hay error.
- **AS HTTP attempt counter:** tổng số request thực sự đi qua network đến AS, có thể cao hơn số logical AS verification do retry.
- **Authorization outcome counter:** sau khi token được chấp nhận, API còn kiểm scope và object; outcome có thể 403 dù cache hit.

**Tách counters từ đầu** để tránh lỗi phổ biến: “L1 miss + L2 miss = 2 request thất bại” trong khi đó chỉ là **một** request cuối cùng cần AS.

## 3. Phân biệt cache L1, L2, AS và negative cache

| Tầng/thành phần | Nhiệm vụ | Điều được đo | Ranh giới tin cậy |
| --- | --- | --- | --- |
| **L1** | Cache trong process RS pod | `hit/miss/expired/error` | Bản ghi verified, TTL ngắn, policy/current RS |
| **L2** | Cache chia sẻ Redis/Memcached | `hit/miss/expired/error` | Namespace issuer/RS caller/resource/policy, TLS/ACL |
| **AS introspection** | Nguồn token-state có thẩm quyền | HTTP attempts, latency, active/inactive, dependency errors | RFC 7662, authenticated caller, TLS |
| **Negative cache** | Lưu kết luận token `active:false` trong TTL ngắn nếu policy cho phép | Negative hit, size/admission, evictions | **Không** cache timeout thành inactive |
| **Single-flight** | Một leader hỏi AS, các requests cùng token chờ kết quả | Joined/wait duration, leader count | Không tự xác minh token, không gia hạn TTL |
| **Token policy** | Audience/expiry/issuer/binding checks | Policy reject counters | Cache hit không bypass policy |
| **Authorization** | Scope, method, tenant, owner | Allowed/denied by operation | Không suy từ cache hit |

**L1/L2 cache hit không tự xác minh “AS hiện tại active”.** Cache chỉ tái sử dụng **bằng chứng đã xác minh còn trong thời hạn cache contract**. Với token bị revoke ở AS, có thể có cửa sổ stale được giới hạn bởi revocation SLO; nếu yêu cầu revoke tức thời, cache-as-optimization cần được điều chỉnh hoặc có invalidation/authoritative ledger phù hợp.

## 4. Một bộ từ vựng metric có thể triển khai

Để tránh mỗi nhóm định nghĩa khác nhau, quy định rõ:

| Kết quả lookup | Định nghĩa đo đếm | Có được tính vào cache hit? |
| --- | --- | --- |
| **`hit` / positive** | Có verified positive entry **còn absolute deadline**, schema/context khớp | Có |
| **`hit` / negative** | Có verified `active:false` entry còn negative TTL, đúng namespace | Có, nhưng **không phải successful authentication** |
| **`miss`** | Không tìm thấy key | Không |
| **`expired`** | Có record nhưng hết absolute TTL/`exp`; không được sử dụng | Không |
| **`invalid_entry`** | Value sai schema, provenance, policy version hoặc integrity | Không, cần alert |
| **`error`** | Cache lookup gặp network/timeout/permission exception | Không; **khác miss** |
| **`bypass`** | Chính sách chủ động không đọc cache (high-risk route/no-cache mode) | Không tạo lookup, đo ở counter riêng |
| **`write_success`** | Lưu entry thành công | Không phải lookup hit |
| **`write_error`** | Ghi cache thất bại | Không tự thành authentication failure nếu cache chỉ optimization |
| **`eviction`** | Cache loại record do capacity/TTL policy | Không phải miss ở thời điểm eviction |
| **`coalesced`** | Request chờ một AS call đang chạy cho cùng key | Không: tránh call AS nhờ single-flight, **không phải cache hit** |

**Một lookup chỉ được phân loại vào một trong các kết quả `hit/miss/expired/invalid_entry/error`** theo thứ tự đánh giá nhất quán. Nếu gặp record expired thì **không cộng vừa miss vừa expired**, trừ khi metric schema **chủ động có hai chiều độc lập** và người dùng biết rõ.

**Sau khi có positive hit, việc token sai audience/current policy** cần được ghi nhận như **`policy_reject`** ở tầng admission, không âm thầm chuyển thành `authorized`. Một cache hit chỉ là dữ liệu được tìm thấy và đã qua cache validation.

## 5. Bộ đếm sự kiện: tránh đếm hai lần trong một request

Thiết kế tối thiểu:

```text
oauth.introspection.cache.lookups
  type: monotonic Counter
  tags: tier=l1|l2, result=hit|miss|expired|invalid_entry|error,
        state=positive|negative|none, resource=bounded-service-id
  increments: EXACTLY once per actual cache GET attempt

oauth.introspection.cache.bypass
  type: Counter
  tags: reason=policy|disabled|unsupported_context

oauth.introspection.resolutions
  type: Counter
  tags: source=l1|l2|as|coalesced|unavailable,
        outcome=positive|negative|error
  increments: EXACTLY once per terminal logical verification

oauth.introspection.as.http.requests
  type: Counter
  tags: outcome=success|client_auth_error|rate_limited|server_error|timeout|tls_error
  increments: once PER outbound HTTP attempt, including retries

oauth.introspection.cache.operations.duration
  type: Timer/Histogram
  tags: tier=l1|l2, operation=get|put, outcome=success|error
```

**Nếu dùng Micrometer**, metric names dạng `oauth.introspection.cache.lookups` thường xuất thành Prometheus `oauth_introspection_cache_lookups_total`; Timer thường xuất dưới dạng `..._seconds_sum/count` (histogram buckets chỉ có nếu bật publish histogram/SLO buckets). **Tên xuất thực tế phụ thuộc registry/naming convention**, cần đối chiếu `/actuator/prometheus` thay vì giả định.

**Không dùng `status=hit` vừa như lookup, vừa như authorization success**. Với mỗi metric, ghi rõ đơn vị (events, requests, seconds), ranh giới đo, labels và khi nào increment.

## 6. Công thức hit rate cho từng tầng

Cho một khoảng thời gian quan sát và cùng bộ labels:

\[
\operatorname{L1HitRate}=
\frac{H_1}{H_1+M_1+E_1+I_1}
\]

Trong đó `H1` là **các lookup hit** (positive + negative), `M1` là miss, `E1` expired, `I1` invalid entry. Định nghĩa này **loại cache transport errors** khỏi mẫu số “successful lookup outcomes”, nhưng cần biểu diễn error rate riêng. Nếu team muốn mẫu số là **mọi attempted lookups** thì thêm `cache_error` vào denominator và **đổi tên metric** cho rõ. Không trộn hai định nghĩa trên cùng dashboard.

Tương tự:

\[
\operatorname{L2HitRate}=
\frac{H_2}{H_2+M_2+E_2+I_2}
\]

L2 hit rate chỉ áp dụng cho **các request đã đi đến L2**, nên có thể khác rất nhiều L1. Nếu L1 hit quá cao, tập request đến L2 thường có token mới/churn cao; L2 hit rate thấp **không nhất thiết** là lỗi.

**Đừng tính hit rate bằng `hit/(hit+miss)` rồi quên `expired/invalid_entry`**, nếu implementation ghi expired thành một outcome độc lập. Ví dụ 80 hit, 10 miss, 10 expired → 80% đúng theo định nghĩa trên, không phải 88,9%.

## 7. Effective cache hit rate và AS call reduction: hai đại lượng khác nhau

Với một request Bearer có thể tra nhiều tầng, **effective cache hit rate** trả lời: **Bao nhiêu logical verifications được giải quyết bằng verified cache thay vì phải chờ AS?**

\[
\operatorname{EffectiveCacheHitRate}
=\frac{H_{\mathrm{L1,final}}+H_{\mathrm{L2,final}}}{N_{\mathrm{eligible}}}
\]

`N_eligible` là các logical verifications **đủ điều kiện cache theo policy**, đếm **một lần cho mỗi lần xác minh**, không phải số cache gets. Nếu không cho phép negative cache tính vào hiệu quả tích cực, hãy tách:

\[
\operatorname{PositiveCacheHitRate}
=\frac{H_{\mathrm{L1,positive}}+H_{\mathrm{L2,positive}}}{N_{\mathrm{eligible}}}
\]

**Outbound AS attempts** đo tải thực lên AS, còn **single-flight join** có thể làm requests không có cache hit nhưng cũng **không tạo HTTP AS request mới**. Vì vậy:

\[
\operatorname{ASAttemptsPerVerification}
=\frac{N_{\mathrm{AS,HTTP\ attempts}}}{N_{\mathrm{eligible}}}
\]

Đừng gọi `1 - ASAttemptsPerVerification` là hit rate: nó bao gồm hiệu ứng single-flight, policy bypass, retries và lỗi. Nếu muốn gọi “AS offload”, phải ghi baseline giả định **không cache và không coalescing**, tách retry và traffic mix. Độ giảm **outbound HTTP attempts** có thể đến từ nhiều nguồn khác cache.

### Những denominator không thể thay nhau

- Tổng `HTTP 2xx/4xx/5xx requests`: có thể bao gồm public endpoints, request không token và auth failures trước cache.
- Tổng `Bearer authentication attempts`: có thể bao gồm malformed tokens bị chặn trước cache hoặc bypass.
- Tổng **cache GET operations**: một request có thể tạo hai GET (L1 rồi L2).
- Tổng **eligible logical verifications**: thích hợp cho effective cache hit, miễn instrumentation đếm đúng một lần.
- Tổng **AS HTTP attempts**: mỗi retry là một attempt riêng, không đồng nhất logical verification.

## 8. Ví dụ số học: 1.000 lượt xác minh, đừng cộng nhầm L1/L2

Giả sử trong 5 phút có **1.000 eligible logical verifications**, tất cả đi vào L1:

L1: 640 hit (580 positive, 60 negative), 360 miss.
L2 chỉ nhận 360 L1-misses: 210 hit (195 positive, 15 negative), 150 miss.
Trong 150 L2-misses, 25 requests JOIN single-flight đang diễn ra.
125 requests trở thành AS leaders, mỗi leader gọi AS đúng 1 lần.
Giả định không retry và không lookup errors/expired/bypass.

| Đại lượng | Phép tính | Kết quả |
| --- | --- | --- |
| **L1 hit rate** | 640 / 1.000 | **64%** |
| **L2 hit rate** | 210 / 360 | **58,33%** |
| **End-to-end cache hit rate** | (640 + 210) / 1.000 | **85%** |
| **Positive cache hit rate** | (580 + 195) / 1.000 | **77,5%** |
| **Negative cache hit contribution** | (60 + 15) / 1.000 | **7,5%** |
| **Single-flight join share** | 25 / 1.000 | **2,5%** |
| **Outbound AS attempts per verification** | 125 / 1.000 | **12,5%** |

**Sai lầm A:** tính (640+210)/(1.000+360) = **62,5%** và gọi đó là end-to-end hit rate. Phép tính này đo **hit per cache lookup across all tiers**, không phải **per logical verification**.

**Sai lầm B:** tính trung bình (64%+58,33%)/2 = 61,17% và gọi đó là effective hit rate. Hai tầng có denominator khác nhau; trung bình không trọng số không có ý nghĩa này.

**Sai lầm C:** 1.000−125=875 và tuyên bố **875 cache hits**. Chỉ **850 cache hits**; 25 requests tránh một AS call nhờ **coalescing**.

**Sai lầm D:** xem 850 hits là 850 **API requests được authorize**. Trong đó 75 negative hits phải **deny authentication**; positive hits vẫn có thể bị audience/scope/tenant/object authorization từ chối.

## 9. Negative cache hit không phải “token hợp lệ”

**RFC 7662** trả `HTTP 200 {"active":false}` khi token không được AS công nhận theo query và caller policy. RS có thể lưu denial trong negative cache ngắn tùy threat model. Khi token tiếp tục được gửi:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client/attacker
    participant RS as Resource Server
    participant CACHE as Negative cache
    participant AS as Authorization Server
    C->>RS: Bearer T_INVALID
    RS->>CACHE: Lookup T_INVALID
    CACHE-->>RS: Miss
    RS->>AS: introspect(T_INVALID)
    AS-->>RS: HTTP 200 active=false
    RS->>CACHE: Store bounded negative verdict
    RS-->>C: 401 invalid_token
    C->>RS: Retry same T_INVALID
    RS->>CACHE: Lookup T_INVALID
    CACHE-->>RS: Hit negative (still valid)
    RS-->>C: 401 invalid_token, no AS call
```

**Metric phải phân loại**:

- `result=hit, state=negative`: cache giúp **từ chối nhanh**, không tạo `Authentication`.
- `result=hit, state=positive`: cache có verified metadata còn hạn, nhưng **vẫn áp policy**.
- `outcome=negative` trong terminal resolution không đồng nghĩa `result=miss`.

Nếu trộn positive và negative, kẻ tấn công spam cùng token sai có thể làm “hit rate 99%” nhưng business latency/success rate không tốt hơn, hoặc negative cache trở thành công cụ tấn công memory. Đo **negative cache size, eviction pressure, unknown-token rate và rate limiting**. Không đưa token fingerprint/ID vào labels.

**Không được negative-cache** AS timeout, HTTP 401 do credential của RS sai, HTTP 429/5xx hay lỗi TLS dưới dạng `active:false`. Đây là **verification unavailable**, không có token verdict.

## 10. TTL, `exp` và revocation: hit rate cao đi kèm freshness budget

Một token opaque có thể được AS revoke **trong lúc** L1/L2 vẫn có `active:true`. Positive cache tạo độ trễ nhận biết revoke, cần đo cùng SLO.

```text
t0  AS trả active=true, exp=T_exp
t1  RS cache positive với absolute deadline D
t2  AS commit revoke token (D có thể chưa tới)
t3  RS positive cache hit còn hạn theo policy -> có thể stale
t4  TTL/invalidation hết hiệu lực cache -> RS hỏi AS
t5  AS trả active=false -> RS 401 invalid_token
```

**RFC 7662 không cho cache introspection response vượt `exp` khi `exp` hiện diện**. Trong hệ thống có AS revoke/replica lag, cacheDeadline thực tế cần sớm hơn:

```text
cacheDeadline = MIN(
    AS exp - allowedClockSkew,
    firstVerifiedAt + maxPositiveTtl,
    firstVerifiedAt + cachePortionOfRevocationSlo
)
```

**Không reset `firstVerifiedAt` hoặc absolute deadline mỗi lần cache hit**. Một hit vẫn có thể bị từ chối do current audience/scope/issuer/DPoP/object policy. **Độ trễ revoke thực tế** bao gồm cache, AS replica lag, event invalidation, clock/network và request in-flight; không suy SLO chỉ từ TTL.

### Những metric đo cùng hit rate

| Metric | Lý do |
| --- | --- |
| Positive cache TTL/remaining TTL distribution | Nhìn thấy record đang được tái sử dụng gần deadline |
| Expired lookup counter | Biết miss do token/cache hết hạn thay vì chưa từng cache |
| Revocation commit-to-last-RS-denial latency | Đo SLO bảo mật thực, không chỉ hit rate |
| Invalidation events received/failed/lag | Bắt mất event revoke |
| Stale-fill blocked by generation/CAS | Đo race cache write sau revoke |
| Clock skew budget / AS replication lag | Giải thích chênh giữa exp/revoke và RS decision |
| Positive hit authentication denied by new policy | Phát hiện key/policy projection không phù hợp |

**Metric “cache hit” một mình không thể chứng minh token còn active tại AS**; thực tế nó thường đo chính **độ tin vào bản xác minh cũ**.

## 11. Không cố tối đa hóa hit rate bằng mọi giá

| Cách tăng cache hit | Hiệu quả trước mắt | Rủi ro |
| --- | --- | --- |
| Tăng positive TTL từ 5s lên 60s | Ít AS calls, latency thấp hơn | Revoke phát hiện chậm hơn |
| Sliding TTL khi hit | Hit rate cao về lâu dài | Token có thể sống quá `exp`/revocation SLO |
| Cache theo `sub` thay token | Nhiều hits hơn | Trộn token khác aud/scope/binding |
| Share cache giữa Orders và Billing | Ít miss hơn | Caller-scoped metadata/policy bleed |
| Cache AS timeout thành negative | Ít AS calls | 401 giả, che sự cố AS |
| Cache AS timeout thành positive | Ít AS calls | **Fail-open** nghiêm trọng |
| Cho phép stale positive khi Redis/AS down | Availability tốt hơn | Token revoked/expired tiếp tục vào API |
| Bỏ cache trên high-risk endpoints | Hit rate thấp đi | Revocation freshness có thể tốt hơn |
| Single-flight cùng token | Ít AS calls mà không kéo TTL | Có wait latency/head-of-line cần đo |

**Recommendation về kỹ thuật đo:** đặt mục tiêu **hit rate cùng với** latency SLO, AS capacity, revoke freshness SLO và **zero unauthorized acceptance**; không có một con số “80% là an toàn” áp dụng cho mọi hệ thống.

## 12. Thiết kế metric naming và tags có tính ổn định

Đề xuất một contract observability:

| Tên Micrometer | Kiểu | Tags có giới hạn | Ghi nhận lúc nào |
| --- | --- | --- | --- |
| `oauth.introspection.cache.lookups` | Counter | tier, result, state, resource | Một GET attempted → một terminal lookup outcome |
| `oauth.introspection.cache.writes` | Counter | tier, outcome, state | Sau mỗi PUT attempt |
| `oauth.introspection.cache.bypass` | Counter | resource, reason | Chủ động không lookup |
| `oauth.introspection.resolutions` | Counter | source, outcome, resource | Một logical verification cuối |
| `oauth.introspection.as.http.requests` | Counter | as_cluster, outcome | Mỗi outbound HTTP attempt |
| `oauth.introspection.as.duration` | Timer | as_cluster, outcome | HTTP AS round-trip |
| `oauth.introspection.cache.duration` | Timer | tier, operation, outcome | GET/PUT latency |
| `oauth.introspection.cache.entries` | Gauge | tier, state | Estimated positive/negative entries nếu truy cập được |
| `oauth.introspection.cache.evictions` | Counter | tier, cause | TTL/size/policy eviction |
| `oauth.introspection.singleflight.join` | Counter | resource | Mỗi follower join |
| `oauth.introspection.singleflight.wait` | Timer | resource, outcome | Thời gian follower chờ |
| `oauth.introspection.policy.denied` | Counter | resource, reason | Wrong audience/issuer/exp/binding |
| `oauth.introspection.revocation.lag` | Timer/Histogram | resource, region | Test/probe có trusted commit timestamp |

**Không dùng `oauth.cache.hit_rate` làm counter**: tỷ lệ là **derived metric** tính từ counters trong cửa sổ thời gian. Precomputed Gauge hit rate có thể reset/đứng yên/không có denominator; PromQL dựa trên `rate(...)` thường đáng tin hơn khi scrape liên tục.

**Tách AS HTTP result với AS token-state verdict**: HTTP `200` có thể chứa `active:false`; HTTP `401` do RS caller credential sai **không phải** token inactive. Hai metric riêng sẽ giúp dashboard không gộp nhầm.

## 13. Tag cardinality: chỉ dùng tập giá trị đã kiểm soát

Prometheus và Micrometer tạo time series cho mỗi tổ hợp tags. Ví dụ:

```text
2 tiers
  x 5 lookup results
  x 3 cache states
  x 8 Resource Server ids
= 240 possible series for lookup metric alone
```

240 series có thể quản lý, nhưng nếu thêm `tokenId` với hàng triệu giá trị, mỗi request có thể tạo một time series mới. Cùng rủi ro với `sub`, email, IP đầy đủ, request ID, `jti`, `client_id` không giới hạn hoặc URL chứa object ID.

| Tag | Có nên dùng? | Điều kiện |
| --- | --- | --- |
| `tier=l1/l2` | **Có** | Enum tĩnh |
| `result=hit/miss/expired/invalid_entry/error` | **Có** | Enum cố định |
| `state=positive/negative/none` | **Có** | Enum cố định |
| `resource=orders-api/billing-api` | **Có nếu giới hạn** | ID từ config trusted, số lượng bounded |
| `as_cluster=auth-a/auth-b` | **Có nếu giới hạn** | Không nhận URL từ user |
| `region=apac-a/eu-b` | **Có nếu giới hạn** | Theo deployment |
| `cache_policy=v1/v2` | Cân nhắc | Không gắn commit SHA ngẫu nhiên liên tục |
| `route=/api/orders/{id}` | Cân nhắc | Route template, không full request path |
| `token`, `token_digest`, `sub`, `email` | **Không** | Credential/PII và high-cardinality |
| `client_id` từ token | Tránh theo mặc định | Có thể có hàng nghìn client, policy riêng nếu aggregation |
| `user_ip`, `user_agent` | Không làm cache-hit label | High-cardinality/privacy |
| `error_description`, exception message | **Không** | Có thể chứa secret/token/host |

**Quy tắc thực dụng:** tag values phải đến từ **allowlist hoặc enum**, không nội suy request header, token attributes hay error strings. Cardinality budget cần tính **tích số tổ hợp** cho từng metric, nhân với pods/instances, regions và các biến thể sau deploy.

### Ví dụ anti-pattern

```java
// TUYỆT ĐỐI TRÁNH: metrics có một series cho mỗi token.
registry.counter(
    "oauth.introspection.cache.lookups",
    "token", rawOpaqueToken,
    "result", "hit").increment();
```

Không “chữa” bằng hash token rồi dùng làm tag: hash/fingerprint ổn định vẫn là định danh high-cardinality và có khả năng liên kết request giữa thời điểm/hệ thống.

## 14. Privacy và data minimization của observability

**Access token là bearer credential**: ai sở hữu token có thể thử trình nó cho RS tương thích. Logging token qua ứng dụng, Redis dump, traces, `Authorization` header capture hoặc metric exemplars có thể dẫn đến replay. “Opaque” chỉ có nghĩa chuỗi không tự mô tả claims; **không có nghĩa token an toàn khi công khai**.

Phân biệt rõ:

- **Metric tags:** chỉ dùng outcome/tier/resource/AS cluster/region từ trusted configuration.
- **Traces:** có thể dùng correlation/trace ID ngẫu nhiên, nhưng **không** gắn raw token/`sub`, client secret, request form body hoặc full principal attributes làm span attributes.
- **Security audit:** có thể cần actor ID/tenant theo quyền và retention policy, nhưng đặt ở hệ riêng bảo vệ dữ liệu, không sao chép hết vào metrics.
- **Cache keys:** dùng HMAC token fingerprint với secret và namespace theo RS/issuer/caller/policy; **đừng xuất key ra metric label hay log phổ thông**.
- **AS HTTP client:** redact `Authorization: Basic ...`, form `token=...`, query, mTLS material và response metadata.

Một metric tốt không cần biết **token nào** được cache hit. Nếu cần debug một request riêng, dùng **correlation ID** ở kênh log hạn chế quyền, đừng đưa token vào URL hoặc hỗ trợ “debug by raw token”.

## 15. Spring Boot / Micrometer / Actuator: chuẩn bị đường xuất metric

Dependencies thường dùng với Spring Boot:

```xml
<!-- Dùng BOM của dự án: không tự chốt version Spring/Micrometer. -->
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<dependency>
  <groupId>io.micrometer</groupId>
  <artifactId>micrometer-registry-prometheus</artifactId>
  <scope>runtime</scope>
</dependency>
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
</dependency>
```

Một cấu hình `application.yml`:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-rs-introspection
          client-secret: ${ORDERS_RS_INTROSPECTION_SECRET}

management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  metrics:
    tags:
      application: orders-api
    distribution:
      percentiles-histogram:
        oauth.introspection.delegate.duration: true
        oauth.introspection.cache.duration: true

app:
  security:
    expected-audience: orders-api
    cache:
      max-positive-ttl: PT5S
```

**Chú ý cấu hình:** `application` là một tag bounded từ deployment config. Nếu muốn Prometheus scrape histogram, verify `/actuator/prometheus` có buckets/seconds count phù hợp. **Tên property và cách binding histogram có thể phụ thuộc Spring Boot/Micrometer version**; cần test triển khai thực, không tuyên bố các dòng trên bảo đảm mọi registry đều xuất cùng series.

**Bảo vệ Actuator:** Không tùy tiện expose tất cả management endpoints ra Internet. `/actuator/prometheus` nên nằm trên management network/port với network ACL hoặc auth phù hợp; **không biến `permitAll()` toàn bộ management routes chỉ để Prometheus lấy metric**. Scrape target config cũng phải redact credentials.

## 16. Micrometer: xây dựng counter từ enums/allowlist

Một helper tập trung giúp ngăn caller tùy tiện gắn token vào metric:

```java
package example.observability;

import io.micrometer.core.instrument.MeterRegistry;
import java.util.Set;

public final class CacheMetrics {
    private static final Set<String> RESULTS =
        Set.of("hit", "miss", "expired", "invalid_entry", "error");
    private static final Set<String> STATES =
        Set.of("positive", "negative", "none");
    private static final Set<String> TIERS =
        Set.of("l1", "l2");

    private final MeterRegistry registry;
    private final String resource; // Trusted bounded deployment config.

    public CacheMetrics(MeterRegistry registry, String resource) {
        if (resource == null ||
            !Set.of("orders-api", "billing-api", "inventory-api")
                .contains(resource)) {
            throw new IllegalArgumentException("Unexpected resource tag");
        }
        this.registry = java.util.Objects.requireNonNull(registry);
        this.resource = resource;
    }

    public void lookup(String tier, String result, String state) {
        if (!TIERS.contains(tier) ||
                !RESULTS.contains(result) ||
                !STATES.contains(state)) {
            throw new IllegalArgumentException("Unbounded metric tag");
        }
        registry.counter(
            "oauth.introspection.cache.lookups",
            "tier", tier,
            "result", result,
            "state", state,
            "resource", resource
        ).increment();
    }

    public void write(String tier, String outcome) {
        if (!TIERS.contains(tier) ||
            !Set.of("success", "error", "skipped").contains(outcome)) {
            throw new IllegalArgumentException("Unbounded write tag");
        }
        registry.counter("oauth.introspection.cache.writes",
            "tier", tier, "outcome", outcome, "resource", resource)
            .increment();
    }
}
```

**Metric value và metric name cố định; chỉ tags enum.** `resource` nhận từ trusted configuration, không nhận `X-Audience`/`Host`. Mã helper cố tình cho ba resources minh họa; triển khai production có thể dùng **validated service catalog**, không hardcode rồi mở rộng theo request.

**Không gọi `Counter.builder(...)` với token string trong tên, tags hoặc description.** Không tạo một counter `cache_hit_<resource>_<user>` cho mỗi user.

## 17. Chọn chính xác “measurement boundary” trước khi viết code

Giả sử một custom cache decorator gọi:

```text
GET L1
  -> L1 hit positive -> validate audience/current deadline -> return principal
  -> L1 miss -> GET L2
      -> L2 hit negative -> reject token
      -> L2 miss -> AS introspection -> active true or false
```

Nếu instrument ở **`OpaqueTokenIntrospector.introspect(...)` ngoài cùng** và chỉ đếm “success/exception”, sẽ không biết:

- Token được xác minh từ cache hay AS.
- Một L1 miss có đi đến L2 hay không.
- 401 đến từ **negative cache** hay AS `active:false`.
- Caching có lỗi network hay chủ động bypass.
- AS HTTP 401 do RS caller credentials sai có bị ghi thành negative hay không.

**Vì vậy:**

1. **Đo `cache.lookups` tại điểm GET thực**, sau khi kết quả được phân loại.
2. Đo `cache.writes` sau PUT result.
3. Đo `resolutions` **một lần** sau khi có terminal verification decision.
4. Đo **AS HTTP attempts** trong HTTP client/adapter, không suy từ delegate invocation nếu adapter có retry/circuit breaker.
5. Đo **authorization outcome** ở SecurityFilterChain/Method Security, không ép chung vào cache-hit.
6. Đo cache expiry/revoke freshness bằng policy clock/event stream riêng, không suy từ `result=hit`.

**Một request có thể tạo nhiều observability events nhưng chỉ có một terminal resolution**. Documentation/dashboards phải nói rõ measure unit ở mỗi dòng.

## 18. Java minh họa: observed positive cache decorator an toàn về ngữ nghĩa

Ví dụ sau chỉ triển khai **L1 positive caching** với **trusted context-bound key**, không triển khai negative cache, Redis, single-flight hoặc AS retries. Mục đích là minh họa **nơi ghi metric** và cách dùng `Clock`, `exp`, audience và absolute TTL. Các interface cache/keyer cần implementation production an toàn.

```java
package example.security;

import example.observability.CacheMetrics;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Collection;
import java.util.Objects;
import java.util.Optional;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OAuth2IntrospectionException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class ObservedCachingIntrospector implements OpaqueTokenIntrospector {

    public record PositiveEntry(
            OAuth2AuthenticatedPrincipal principal, Instant deadline) {
        public PositiveEntry {
            Objects.requireNonNull(principal);
            Objects.requireNonNull(deadline);
        }
    }

    public interface PositiveCache {
        Optional<PositiveEntry> get(String opaqueHmacKey);
        void put(String opaqueHmacKey, PositiveEntry entry);
    }

    public interface ScopedKeyer {
        String keyFor(String rawOpaqueToken);
    }

    private final OpaqueTokenIntrospector asDelegate;
    private final PositiveCache cache;
    private final ScopedKeyer keyer;
    private final CacheMetrics cacheMetrics;
    private final MeterRegistry registry;
    private final Clock clock;
    private final Duration maxPositiveTtl;
    private final String expectedAudience;

    public ObservedCachingIntrospector(
            OpaqueTokenIntrospector asDelegate,
            PositiveCache cache,
            ScopedKeyer keyer,
            CacheMetrics cacheMetrics,
            MeterRegistry registry,
            Clock clock,
            Duration maxPositiveTtl,
            String expectedAudience) {
        this.asDelegate = Objects.requireNonNull(asDelegate);
        this.cache = Objects.requireNonNull(cache);
        this.keyer = Objects.requireNonNull(keyer);
        this.cacheMetrics = Objects.requireNonNull(cacheMetrics);
        this.registry = Objects.requireNonNull(registry);
        this.clock = Objects.requireNonNull(clock);
        if (maxPositiveTtl == null || maxPositiveTtl.isZero()
                || maxPositiveTtl.isNegative()) {
            throw new IllegalArgumentException("Positive TTL required");
        }
        if (expectedAudience == null || expectedAudience.isBlank()) {
            throw new IllegalArgumentException("Expected aud required");
        }
        this.maxPositiveTtl = maxPositiveTtl;
        this.expectedAudience = expectedAudience;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        // ScopedKeyer phải dùng HMAC + issuer/RS-caller/resource/policy
        // và KHÔNG lưu raw token trong key.
        String key = keyer.keyFor(token);
        try {
            Optional<PositiveEntry> found = cache.get(key);
            if (found.isPresent()) {
                PositiveEntry entry = found.get();
                if (clock.instant().isBefore(entry.deadline())) {
                    try {
                        verifyAdmission(entry.principal());
                    } catch (BadOpaqueTokenException badCacheEntry) {
                        cacheMetrics.lookup("l1", "invalid_entry", "none");
                        throw badCacheEntry; // Không fail-open.
                    }
                    cacheMetrics.lookup("l1", "hit", "positive");
                    return entry.principal();
                }
                cacheMetrics.lookup("l1", "expired", "none");
            } else {
                cacheMetrics.lookup("l1", "miss", "none");
            }
        } catch (CacheTransportException unavailable) {
            // Chỉ hợp lệ nếu cache là optimization,
            // KHÔNG phải authoritative revocation ledger.
            cacheMetrics.lookup("l1", "error", "none");
        }

        OAuth2AuthenticatedPrincipal principal = introspectAtAs(token);
        verifyAdmission(principal);
        Instant deadline = cacheDeadline(principal);
        if (deadline != null && clock.instant().isBefore(deadline)) {
            try {
                cache.put(key, new PositiveEntry(principal, deadline));
                cacheMetrics.write("l1", "success");
            } catch (CacheTransportException unavailable) {
                cacheMetrics.write("l1", "error");
                // AS đã xác minh thành công; cache optional được bỏ qua.
            }
        } else {
            cacheMetrics.write("l1", "skipped");
        }
        return principal;
    }

    private OAuth2AuthenticatedPrincipal introspectAtAs(String token) {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "error";
        try {
            OAuth2AuthenticatedPrincipal p = asDelegate.introspect(token);
            if (p == null) {
                throw new OAuth2IntrospectionException(
                    "AS delegate returned no verified principal");
            }
            outcome = "active";
            return p;
        } catch (BadOpaqueTokenException inactive) {
            outcome = "inactive";
            throw inactive;
        } finally {
            sample.stop(Timer.builder(
                    "oauth.introspection.delegate.duration")
                .tag("outcome", outcome)
                .register(registry));
        }
    }

    private void verifyAdmission(OAuth2AuthenticatedPrincipal p) {
        Object aud = p.getAttribute("aud");
        boolean matches = false;
        if (aud instanceof String one) {
            matches = expectedAudience.equals(one);
        } else if (aud instanceof Collection<?> many && !many.isEmpty()) {
            matches = many.stream().allMatch(v ->
                v instanceof String s && !s.isBlank())
                && many.contains(expectedAudience);
        }
        if (!matches) {
            throw new BadOpaqueTokenException("Invalid token for resource");
        }
        Instant exp = parseExp(p.getAttribute("exp"));
        if (exp != null && !clock.instant().isBefore(exp)) {
            throw new BadOpaqueTokenException("Expired token");
        }
    }

    private Instant cacheDeadline(OAuth2AuthenticatedPrincipal p) {
        Instant now = clock.instant();
        Instant exp = parseExp(p.getAttribute("exp"));
        if (exp == null) return null; // Chưa có expiry contract: skip cache.
        Instant maxTtlDeadline = now.plus(maxPositiveTtl);
        return exp.isBefore(maxTtlDeadline) ? exp : maxTtlDeadline;
    }

    private static Instant parseExp(Object raw) {
        if (raw == null) return null;
        if (raw instanceof Instant instant) return instant;
        if (raw instanceof Long seconds) {
            return Instant.ofEpochSecond(seconds);
        }
        if (raw instanceof Integer seconds) {
            return Instant.ofEpochSecond(seconds.longValue());
        }
        throw new OAuth2IntrospectionException("Invalid exp metadata");
    }
}

// Project-specific, ví dụ này chỉ định nghĩa loại lỗi cache.
// Viết thành file riêng khi triển khai thực tế.
class CacheTransportException extends RuntimeException {
    CacheTransportException(String message) { super(message); }
}
```

**Giới hạn và điều cần kiểm của ví dụ:**

- Đoạn trên **không tạo cache key an toàn**: `ScopedKeyer` cần implementation HMAC và namespace (mục tiếp theo). Không dùng `token` làm key trực tiếp.
- Khi `exp` thiếu, code **không cache positive**, nhưng có thể chấp nhận token `active:true` do AS verified nếu RS policy cho phép thiếu `exp`. Nếu ứng dụng yêu cầu `exp` để authn, thay bằng fail-closed; không giả định RFC 7662 bắt buộc field.
- Mọi truy cập cache phải tôn trọng **absolute TTL**, cache size limit, schema/codec validation và evictions. Một implementation thực cần ràng buộc `maxPositiveTtl` với **revocation SLO/AS lag**.
- Chỉ bắt **`CacheTransportException`** khi cache là optional. Không bắt mọi `RuntimeException` rồi fallback AS: bug/integrity failure cần được điều tra, và Redis làm revocation ledger bắt buộc **không thể bypass**.
- `verifyAdmission` minh họa audience/expiry; chưa kiểm issuer, client/tenant policy, DPoP/mTLS sender proof, scope/object. Các lớp đó cần test riêng.
- `OAuth2AuthenticatedPrincipal` và attributes/authorities trong cache cần một **projection bất biến (deep-enough immutable)**, đã validate schema/nguồn gốc, không tái sử dụng bản ghi mutable rồi cho một request sửa quyền của request khác. Cache payload phải được giới hạn field và bảo vệ confidentiality.
- Timer `oauth.introspection.delegate.duration` đo **delegate invocation**, **không nhất thiết** là một AS HTTP attempt; adapter có retry thì số outbound calls khác. Các metrics L2, negative cache, single-flight và terminal resolution cần instrument tại nơi thực có chúng.
- `CacheTransportException` và record là phần code ví dụ trong cùng listing để giải thích hợp đồng; dự án cần chia file/class và xử lý `Instant` overflow, null, AS schema malformed theo chuẩn triển khai.
- **Không coi code này là cache production sẵn sàng triển khai**; nó làm rõ measurement boundary và error classification, không thay test/QA security chuyên môn.

## 19. HMAC cache key: giảm rò rỉ credential, không làm metric cardinality tăng

Một key cần gồm **trusted namespace** và fingerprint có secret, ví dụ:

```text
namespace = (trustedIssuerId,
             authenticatedIntrospectionCallerId,
             expectedResourceId,
             policyProjectionVersion)
fingerprint = HMAC-SHA256(cacheKeySecret, rawOpaqueToken)
cacheKey = encode(namespace) + ":" + base64url(fingerprint)
```

Để minh họa cơ chế fingerprint, Java:

```java
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

final class TokenFingerprint {
    static String hmacSha256(byte[] keySecret, String rawToken) {
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(keySecret, "HmacSHA256"));
            byte[] digest = mac.doFinal(
                rawToken.getBytes(StandardCharsets.UTF_8));
            return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(digest);
        } catch (java.security.GeneralSecurityException ex) {
            throw new IllegalStateException("HMAC unavailable", ex);
        }
    }
}
```

**Khóa HMAC phải được bảo quản như secret**, có kế hoạch rotation/cache invalidation; không dùng hardcoded key. `Mac` không thread-safe: tạo instance theo invocation hoặc quản lý một cách đúng. Hàm chỉ sinh fingerprint; **caller phải bổ sung namespace trusted** (issuer/RS caller/resource/policy) bằng encoding không mơ hồ, và cache value phải được bảo vệ bằng TLS/ACL/integrity.

**Không ghi `fingerprint` vào tags, log request hoặc trace attributes**. HMAC chỉ giảm nguy cơ raw token xuất hiện trong cache key; nó không biến key thành thông tin có thể công bố công khai hoặc thành một access token validator.

## 20. Prometheus và Micrometer: tên metric thực tế phải được xác nhận

Sau khi ứng dụng instrument và expose management endpoint an toàn, output Prometheus có thể tương tự:

```text
# HELP oauth_introspection_cache_lookups_total ...
# TYPE oauth_introspection_cache_lookups_total counter
oauth_introspection_cache_lookups_total{tier="l1",result="hit",state="positive",resource="orders-api"} 580
oauth_introspection_cache_lookups_total{tier="l1",result="hit",state="negative",resource="orders-api"} 60
oauth_introspection_cache_lookups_total{tier="l1",result="miss",state="none",resource="orders-api"} 360

oauth_introspection_cache_lookups_total{tier="l2",result="hit",state="positive",resource="orders-api"} 195
oauth_introspection_cache_lookups_total{tier="l2",result="hit",state="negative",resource="orders-api"} 15
oauth_introspection_cache_lookups_total{tier="l2",result="miss",state="none",resource="orders-api"} 150
```

Đây là **synthetic snapshot** cho ví dụ mục 8; không phải output đã chạy từ app. Trong Prometheus, tên metric có thể được suffix/normalize tùy Micrometer version và naming convention. Nếu đang dùng Micrometer `Counter` với tên kết thúc `.total`, hãy **kiểm xem registry có thêm `_total` nữa hay không**, tránh đặt tên nhầm.

**Counter là cumulative**, không nên trừ hai mốc tùy ý có thể vượt restart; dùng `rate(...)` hoặc `increase(...)` trên cửa sổ thích hợp để xử lý counter resets. Thêm recording rules có tên rõ cho tỷ lệ, không tự lưu snapshot “hit rate = 0.85” vào counter.

## 21. PromQL: hit rate L1/L2 với mẫu số đã định nghĩa

Giả sử exporter có tên `oauth_introspection_cache_lookups_total`, các result là `hit/miss/expired/invalid_entry/error` và mỗi lookup ghi **đúng một** result.

### L1 hit rate — chỉ các lookup xử lý được

```promql
sum(rate(oauth_introspection_cache_lookups_total{
  tier="l1",result="hit"
}[5m]))
/
clamp_min(
  sum(rate(oauth_introspection_cache_lookups_total{
    tier="l1",result=~"hit|miss|expired|invalid_entry"
  }[5m])),
  1e-9
)
```

### L2 hit rate — chỉ những lượt thực sự tra L2

```promql
sum(rate(oauth_introspection_cache_lookups_total{
  tier="l2",result="hit"
}[5m]))
/
clamp_min(
  sum(rate(oauth_introspection_cache_lookups_total{
    tier="l2",result=~"hit|miss|expired|invalid_entry"
  }[5m])),
  1e-9
)
```

**Không nhân trung bình L1 và L2**. Nếu muốn hiệu quả end-to-end, cần metric terminal resolution đếm theo **logical verification**, không dùng tổng cache-GET denominator.

### Positive hit share trong mọi lookup L1

```promql
sum(rate(oauth_introspection_cache_lookups_total{
  tier="l1",result="hit",state="positive"
}[5m]))
/
clamp_min(
  sum(rate(oauth_introspection_cache_lookups_total{
    tier="l1",result=~"hit|miss|expired|invalid_entry"
  }[5m])),
  1e-9
)
```

### Cache error rate — **mẫu số gồm error**

```promql
sum(rate(oauth_introspection_cache_lookups_total{
  tier="l2",result="error"
}[5m]))
/
clamp_min(
  sum(rate(oauth_introspection_cache_lookups_total{
    tier="l2",result=~"hit|miss|expired|invalid_entry|error"
  }[5m])),
  1e-9
)
```

**Lưu ý `clamp_min(...,1e-9)`** tránh chia cho zero trong demo; nó **không biến no traffic thành đủ dữ liệu**. Dashboard phải hiện trạng thái **no data/low sample volume**, đặc biệt ở RS mới triển khai hoặc khi mất scrape target.

## 22. PromQL: effective hit rate, negative share và AS load

**Điều kiện trước:** ứng dụng instrument `oauth.introspection.resolutions` **đúng một lần cho mỗi eligible logical verification**; `source` có thể là `l1`, `l2`, `as`, `coalesced`, `unavailable` và `outcome` là `positive`, `negative` hoặc `error`.

### Effective hit rate từ cache, gồm positive và negative

```promql
sum(rate(oauth_introspection_resolutions_total{
  source=~"l1|l2",outcome=~"positive|negative"
}[5m]))
/
clamp_min(
  sum(rate(oauth_introspection_resolutions_total{
    source=~"l1|l2|as|coalesced|unavailable"
  }[5m])),
  1e-9
)
```

### Positive cache hit share, không bị negative attempts làm đẹp biểu đồ

```promql
sum(rate(oauth_introspection_resolutions_total{
  source=~"l1|l2",outcome="positive"
}[5m]))
/
clamp_min(
  sum(rate(oauth_introspection_resolutions_total{
    source=~"l1|l2|as|coalesced|unavailable"
  }[5m])),
  1e-9
)
```

### Negative cache contribution

```promql
sum(rate(oauth_introspection_resolutions_total{
  source=~"l1|l2",outcome="negative"
}[5m]))
/
clamp_min(
  sum(rate(oauth_introspection_resolutions_total{
    source=~"l1|l2|as|coalesced|unavailable"
  }[5m])),
  1e-9
)
```

### AS HTTP attempts per eligible verification

```promql
sum(rate(oauth_introspection_as_http_requests_total[5m]))
/
clamp_min(
  sum(rate(oauth_introspection_resolutions_total[5m])),
  1e-9
)
```

**Cảnh báo với truy vấn cuối:** nếu HTTP client phát sinh retries, numerator có thể lớn hơn số logical verifications; nếu có bypass cache hoặc requests bị reject trước bước introspection, hãy bảo đảm denominator và phạm vi instrumentation tương đương. Tỷ số có thể **lớn hơn 1**, không phải lỗi Prometheus.

### Phân tích theo resource, không “join” sai labels

```promql
sum by (resource) (
  rate(oauth_introspection_resolutions_total{
    source=~"l1|l2",outcome="positive"
  }[5m])
)
/
clamp_min(
  sum by (resource) (
    rate(oauth_introspection_resolutions_total[5m])
  ),
  1e-9
)
```

**Tính theo resource đúng chỉ khi cả numerator/denominator đều cùng `resource` label**. Nếu L2 lookup có resource tag nhưng terminal resolution không có, không thể chia per resource bằng PromQL tùy tiện. Đừng “sửa” bằng cách gắn raw token/client_id làm join key.

## 23. AS latency, cache latency và end-to-end authentication latency

Một cache hit giảm **số network hops**, nhưng thời gian thực của Bearer authentication có nhiều thành phần:

```text
Bearer HTTP request
  -> HTTP header parsing
  -> L1 lookup (local)
  -> L2 lookup (network, optional)
  -> single-flight wait (optional)
  -> AS TLS/HTTP introspection (optional)
  -> JSON decoding + metadata policy
  -> Spring Authentication conversion
  -> scope/object authorization
  -> application handler
```

### Phân biệt timers

| Timer | Bắt đầu/kết thúc | Không bao gồm |
| --- | --- | --- |
| `cache.duration{tier=l1,operation=get}` | L1 GET đến nhận result | HTTP AS, business handler |
| `cache.duration{tier=l2,operation=get}` | Redis GET round-trip | AS call |
| `delegate.duration{outcome}` | Lời gọi delegate `introspect()` | Có thể gồm nhiều HTTP attempts nếu delegate retry |
| `as.http.duration` | Mỗi outbound HTTP request AS | Local cache |
| `singleflight.wait` | Follower chờ verified result | Không chứng minh cache hit |
| `http.server.requests` | HTTP server request end-to-end | Cần tách authentication vs business để quy nguyên nhân |

**Timer histogram bucket** cần được bật nếu muốn Prometheus p95/p99 kiểu `histogram_quantile`:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(oauth_introspection_delegate_duration_seconds_bucket{
      outcome="active"
    }[5m])
  )
)
```

Nếu bucket metric không tồn tại, cần bật publish histogram/SLO trong Micrometer; **không áp `histogram_quantile` cho `_sum`/`_count` một cách tùy tiện**. Quantile không thể cộng/trung bình theo pods như ordinary sums; bucket aggregation theo `le` mới phù hợp.

**p95 auth latency có thể giảm trong khi revoke SLO tệ đi** nếu TTL tăng. Cần quan sát **cả latency và freshness**, không chốt tuning chỉ theo performance.

## 24. Dashboard: một trang không chỉ có một tỷ lệ cache

Gợi ý bố cục dashboard phân tích opaque token introspection:

| Nhóm panel | Biểu đồ | Câu hỏi vận hành |
| --- | --- | --- |
| **Traffic** | Eligible verifications/s; Bearer auth failures/s | Traffic mix có đổi không? |
| **L1/L2 cache** | L1/L2 hit rate; miss/expired/error; positive vs negative | Cấp cache nào giúp? |
| **Effective hit** | Positive/effective hit per logical verification | Có bị double-count không? |
| **AS dependency** | HTTP attempts/s; active:false ratio; HTTP 401 caller error; 429/5xx | AS bị quá tải hay token sai nhiều? |
| **Latency** | L1/L2 p95, delegate p95, AS HTTP p95, authn end-to-end | Cache giảm delay ở đâu? |
| **Cache health** | Entries count, evictions, memory, connection-pool errors, saturation | Cache khỏe hay chỉ đang bị bỏ qua? |
| **Security freshness** | Remaining TTL, revoke lag p95/p99/max, invalidation event failures | Token revoked có bị giữ quá SLO không? |
| **Policy** | Audience mismatch, expired local denial, insufficient scope | Cache hit có dẫn tới authorization denial? |
| **Privacy/quality** | Sensitive logging violations, unexpected cardinality/series churn | Có lộ dữ liệu hoặc instrumentation bug? |

**Mỗi panel quan trọng nên có breakdown theo RS/region/AS cluster** với tags đã giới hạn. Dashboard “all services sum” có thể che một cluster Billing đang lỗi khi Orders có traffic lớn.

### Hướng dẫn đọc đồng thời ba đường

1. **Hit rate giảm + AS calls tăng + AS latency tăng:** cache miss/churn/TTL đổi có thể gây AS load, cần điều tra.
2. **Hit rate cao + negative hit tăng + 401 tăng:** có thể client retry token invalid hoặc attacker probing, không phải auth success.
3. **Hit rate cao + revoke lag tăng:** cache quá lâu hoặc invalidation hỏng, có thể là incident bảo mật.
4. **Hit rate bằng 0 + cache error tăng + AS calls không tăng:** có thể circuit breaker/AS cũng lỗi hoặc metric bị đứt, không kết luận “không ai dùng API”.
5. **Hit rate nhảy 100% + eligible traffic giảm đột ngột:** mẫu số ít, không đủ bằng chứng cải thiện.

## 25. Alerting: dùng ngưỡng có điều kiện, tránh chỉ báo sai

Một số **nguyên tắc alert**, không phải threshold áp dụng cho mọi tổ chức:

- **Data-quality guard:** thiếu metric/scrape, counter ngừng tăng trong lúc traffic vẫn có, outcome enum lạ, cardinality bùng nổ.
- **Cache degradation:** L2 error ratio vượt baseline **và** đủ lượt lookup để có ý nghĩa; đối chiếu Redis health.
- **AS pressure:** outbound AS attempts/s tăng cùng cache miss và p95 AS latency.
- **Credential rotation:** AS HTTP 401 cho RS caller tăng, thường là lỗi cấu hình/secret chứ không phải user token expired.
- **Security SLO:** revoke commit-to-last-RS-denial vượt approved budget **bất kể hit rate tốt đến đâu**.
- **Unexpected negative hits:** tỷ trọng negative hit tăng mạnh, số token unknown tăng hoặc eviction pressure cao.
- **Policy anomaly:** cached positive bị guard reject do sai audience/issuer/policy version, cần điều tra cache namespace/integrity.
- **Fail-open signal:** bất kỳ unauthorized business access sau AS/Redis outage là severity cao; metrics nên kết hợp synthetic E2E audit, không chỉ nhìn tỷ lệ.

### Ví dụ PromQL alert có điều kiện đủ lưu lượng

```promql
(
  sum(rate(oauth_introspection_cache_lookups_total{
    tier="l2",result="error"
  }[10m]))
  /
  clamp_min(
    sum(rate(oauth_introspection_cache_lookups_total{
      tier="l2",result=~"hit|miss|expired|invalid_entry|error"
    }[10m])),
    1e-9
  )
) > 0.02
and
sum(increase(oauth_introspection_cache_lookups_total{
  tier="l2"
}[10m])) > 200
```

Trong ví dụ, **2% và 200 lookups/10 phút chỉ là thông số minh họa**; cần hiệu chỉnh bằng baseline, AS dependency impact và SLO tổ chức. **Nếu metric có labels resource/region, muốn alert per resource phải giữ `by(resource)` nhất quán hai vế**, không dùng tổng toàn hệ để che vùng lỗi.

**Alert “cache hit rate thấp” đơn độc không nên paging sự cố bảo mật**. Một chính sách giảm TTL để tăng revoke freshness có thể cố ý làm hit rate thấp. Alert phải có impact + đủ sample volume.

## 26. Single-flight và retry: vì sao AS offload không bằng cache hit

**Single-flight/coalescing** gom nhiều requests đồng thời cùng context token vào một HTTP AS call:

```mermaid
sequenceDiagram
    autonumber
    participant A as RS request A (leader)
    participant B as RS request B (follower)
    participant C as RS request C (follower)
    participant AS as Authorization Server
    A->>AS: Introspect T1
    B->>A: Join in-flight verification T1
    C->>A: Join in-flight verification T1
    AS-->>A: active=true, aud=orders-api
    A-->>B: Verified result within policy
    A-->>C: Verified result within policy
```

**Số liệu đúng:** A, B, C đều có thể **L1/L2 miss** nhưng chỉ **1 AS HTTP attempt**. Hai follower nên tăng `singleflight.join` và terminal resolution `source=coalesced`; không tăng `cache.hit` nếu chúng không nhận bản ghi từ cache.

**Retry của HTTP client** làm điều ngược lại: một logical verification có thể tạo **2 hoặc 3 AS HTTP attempts** vì timeout/429/5xx. Không thể tính hit rate bằng `1 - as_http_attempts/requests` nếu retry không được đo và loại trừ.

**Security của single-flight:** key phải tách issuer, RS caller, expected audience, policy/binding context. Không coalesce token verification giữa Orders và Billing nếu caller-specific metadata khác nhau. Khi leader thất bại vì AS outage, followers **không nhận fallback principal**; mọi request phải fail closed.

## 27. Multi-RS cache metric: tránh “hit” nghĩa là dùng dữ liệu RS khác

**RFC 7662** cho phép AS trả introspection metadata theo caller. Cùng opaque token T có thể:

```text
Orders RS caller -> AS: active=true, aud=orders-api
Billing RS caller -> AS: active=false

Hoặc:
Billing RS caller -> AS: active=true, aud=orders-api
Billing vẫn phải reject wrong audience!
```

**Cache key an toàn** cần ít nhất phân tách:

```text
trustedIssuerId
authenticatedIntrospectionCallerId
expectedResourceId
policyProjectionVersion
HMAC(cacheSecret, token)
```

**Metric chỉ ghi `resource=orders-api/billing-api` từ server config**. Không gắn key, raw token, `sub` hoặc `aud` nhận từ client vào tags.

### Các tình huống phải giám sát

| Tình huống | Cần đo | Ý nghĩa |
| --- | --- | --- |
| Orders L2 hit nhiều | Hit per resource | Bình thường nếu TTL/metadata đúng |
| Billing L2 hit với Orders positive record | `invalid_entry`/policy reject, security alert | Cache context isolation lỗi |
| Orders và Billing dùng chung caller credential | Tag resource tách, cache namespace vẫn tách | Caller trùng không được dẫn đến cache projection trùng |
| Multi-AS cluster rotation | AS cluster/issuer bounded dimension | Không cross-issuer cache reuse |
| Redis failover rollback dữ liệu cũ | Expired/invalid record, revoke probes | TTL/invalidation có bị vượt? |
| Policy version rollout | Cache invalid entries tăng | Cần schema migration/invalidate, không cứ cho dùng |

**Hit rate cao không phải dấu hiệu tốt nếu kết quả cache bị dùng sai resource.** Instrumentation nên **đếm security rejection** và nâng alert, không ghi “cache hit thành công” rồi che việc token audience sai.

## 28. AS `active:false`, revocation và sự cố AS: ba outcome khác nhau

Một observability pipeline phải phân biệt:

| AS interaction | Có verdict token? | Outcome metric | Client-visible status gợi ý |
| --- | --- | --- | --- |
| HTTP 200 `active:true` | Có, token được AS công nhận tại thời điểm gọi | `active` | Tiếp tục aud/scope/object |
| HTTP 200 `active:false` | Có, token không được AS công nhận với caller | `inactive` | 401 `invalid_token` |
| HTTP 401 do introspection caller Basic/mTLS sai | **Không có user token verdict** | `client_auth_error` | Fail-closed, custom 5xx/503 |
| HTTP 429/503 | Không | `rate_limited/server_error` | Fail-closed, bounded retry/backoff |
| Timeout/TLS validation lỗi | Không | `timeout/tls_error` | Fail-closed, không tắt TLS |
| Negative cache hit | Có cached denial theo contract | `negative_hit` | 401, không gọi AS |
| Positive cache hit | Có cached previous positive evidence còn hạn | `positive_hit` | Vẫn cần token/resource authorization |

**Không biến AS HTTP 401 thành negative cache hit** để dashboard trông tốt hơn. AS caller auth failure cần alert **secret rotation/configuration**, không khiến client refresh OAuth token hàng loạt.

**Metric AS HTTP 200 chỉ đo network success**, không phản ánh token `active`: cần đo parser/verdict sau khi đọc JSON. RFC 7662 response field `active` có type Boolean, các field khác theo contract; malformed JSON là protocol/error, không phải token revoked.

## 29. Kiểm thử counter bằng SimpleMeterRegistry

Micrometer có `SimpleMeterRegistry` để unit test **increment đúng số lần** mà không cần chạy Prometheus.

```java
package example.observability;

import static org.junit.jupiter.api.Assertions.*;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class CacheMetricsTest {
    @Test
    void eachLookupHasExactlyOneOutcome() {
        try (var registry = new SimpleMeterRegistry()) {
            var metrics = new CacheMetrics(registry, "orders-api");

            metrics.lookup("l1", "miss", "none");
            metrics.lookup("l1", "hit", "positive");
            metrics.lookup("l1", "hit", "negative");
            metrics.lookup("l2", "error", "none");

            assertEquals(1.0, registry.get(
                "oauth.introspection.cache.lookups")
                .tags("tier", "l1", "result", "miss",
                      "state", "none", "resource", "orders-api")
                .counter().count());

            assertEquals(1.0, registry.get(
                "oauth.introspection.cache.lookups")
                .tags("tier", "l1", "result", "hit",
                      "state", "positive", "resource", "orders-api")
                .counter().count());

            assertEquals(1.0, registry.get(
                "oauth.introspection.cache.lookups")
                .tags("tier", "l1", "result", "hit",
                      "state", "negative", "resource", "orders-api")
                .counter().count());

            assertEquals(1.0, registry.get(
                "oauth.introspection.cache.lookups")
                .tags("tier", "l2", "result", "error",
                      "state", "none", "resource", "orders-api")
                .counter().count());
        }
    }

    @Test
    void rejectsUnknownUnboundedTagValues() {
        try (var registry = new SimpleMeterRegistry()) {
            var metrics = new CacheMetrics(registry, "orders-api");
            assertThrows(IllegalArgumentException.class,
                () -> metrics.lookup("l1", "T_RAW_TOKEN", "none"));
            assertThrows(IllegalArgumentException.class,
                () -> metrics.lookup("l3", "hit", "positive"));
            assertThrows(IllegalArgumentException.class,
                () -> new CacheMetrics(registry, "user-supplied-resource"));
        }
    }
}
```

**Điều unit test helper này chưa chứng minh:** production cache instrument ở đúng vị trí; việc gọi `metrics.lookup(...)` thủ công chỉ kiểm metric API/tags. Phải thêm test **ObservedCachingIntrospector** thật và kiểm số lần cache/AS được gọi.

## 30. JUnit: cache miss → write → hit, và cache expiry không bị đếm hit

Ví dụ fake in-memory positive cache cho test (cùng package với `ObservedCachingIntrospector`):

```java
package example.security;

import example.observability.CacheMetrics;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

import static org.junit.jupiter.api.Assertions.*;

class ObservedCachingIntrospectorTest {
    static final class FakeCache
            implements ObservedCachingIntrospector.PositiveCache {
        final Map<String, ObservedCachingIntrospector.PositiveEntry> entries =
            new ConcurrentHashMap<>();

        @Override
        public Optional<ObservedCachingIntrospector.PositiveEntry> get(String key) {
            return Optional.ofNullable(entries.get(key));
        }

        @Override
        public void put(
                String key, ObservedCachingIntrospector.PositiveEntry entry) {
            entries.put(key, entry);
        }
    }

    @Test
    void firstMissThenFreshHitWithoutSecondAsCall() {
        Instant now = Instant.parse("2026-12-05T10:00:00Z");
        Clock clock = Clock.fixed(now, ZoneOffset.UTC);
        AtomicInteger calls = new AtomicInteger();
        OpaqueTokenIntrospector as = token -> {
            calls.incrementAndGet();
            return new DefaultOAuth2AuthenticatedPrincipal(
                "user-42",
                Map.of("sub", "user-42", "aud", "orders-api",
                       "exp", now.plusSeconds(60)),
                List.of());
        };

        try (var meter = new SimpleMeterRegistry()) {
            var cache = new FakeCache();
            var observed = new ObservedCachingIntrospector(
                as,
                cache,
                // Chỉ cho test: key tổng hợp; production phải dùng HMAC.
                token -> "test-only-key-1",
                new CacheMetrics(meter, "orders-api"),
                meter, clock, Duration.ofSeconds(5), "orders-api");

            observed.introspect("T_TEST_SYNTHETIC");
            observed.introspect("T_TEST_SYNTHETIC");

            assertEquals(1, calls.get());
            assertEquals(1.0, meter.get(
                "oauth.introspection.cache.lookups")
                .tags("tier","l1","result","miss","state","none",
                      "resource","orders-api").counter().count());
            assertEquals(1.0, meter.get(
                "oauth.introspection.cache.lookups")
                .tags("tier","l1","result","hit","state","positive",
                      "resource","orders-api").counter().count());
            assertEquals(1.0, meter.get(
                "oauth.introspection.cache.writes")
                .tags("tier","l1","outcome","success",
                      "resource","orders-api").counter().count());
        }
    }

    @Test
    void expiredEntryNeverCountsAsHit() {
        Instant now = Instant.parse("2026-12-05T10:00:10Z");
        Clock clock = Clock.fixed(now, ZoneOffset.UTC);
        AtomicInteger asCalls = new AtomicInteger();
        OpaqueTokenIntrospector as = token -> {
            asCalls.incrementAndGet();
            return new DefaultOAuth2AuthenticatedPrincipal(
                "user-42",
                Map.of("aud", "orders-api", "exp", now.plusSeconds(60)),
                List.of());
        };
        var cache = new FakeCache();
        cache.entries.put("test-only-key-1",
            new ObservedCachingIntrospector.PositiveEntry(
                new DefaultOAuth2AuthenticatedPrincipal(
                    "user-42",
                    Map.of("aud","orders-api",
                           "exp",now.minusSeconds(1)), List.of()),
                now.minusMillis(1)));

        try (var meter = new SimpleMeterRegistry()) {
            var observed = new ObservedCachingIntrospector(
                as, cache, token -> "test-only-key-1",
                new CacheMetrics(meter,"orders-api"), meter,
                clock, Duration.ofSeconds(5), "orders-api");
            observed.introspect("T_TEST_SYNTHETIC");

            assertEquals(1, asCalls.get());
            assertEquals(1.0, meter.get(
                "oauth.introspection.cache.lookups")
                .tags("tier","l1","result","expired","state","none",
                      "resource","orders-api").counter().count());
            assertEquals(0, meter.find(
                "oauth.introspection.cache.lookups")
                .tags("tier","l1","result","hit","state","positive",
                      "resource","orders-api")
                .counters().size());
        }
    }
}
```

**Đây là test bằng fake cache và Clock**, không dùng Redis/TLS/production AS. Nó kiểm **đúng thứ tự GET → AS → PUT → GET hit** và không biến expired record thành hit. **Cần bổ sung** test cache transport exception/AS outage, wrong audience cache entry, invalid `exp` và nhiều token không được dùng cùng test key.

**Quan trọng về `Clock.fixed`:** Trong test đầu, thời gian không tự trôi nên hit còn hạn. Test thứ hai tạo expired record **có chủ đích**. Với test expiry sau một chu kỳ sống, dùng mutable injected clock hoặc tạo record với deadline trước `now`; đừng phụ thuộc `Thread.sleep`/clock CI.

## 31. Integration test: metric hit phải khớp Bearer HTTP filter và AS stub

**Unit cache counter không chứng minh Spring Security sử dụng đúng cache decorator.** Một `@Bean` có thể tồn tại nhưng `SecurityFilterChain` đang dùng một `OpaqueTokenIntrospector` khác. Để kiểm end-to-end, dùng:

1. SpringBootTest + MockMvc với **`Authorization: Bearer T_SYNTHETIC`** thay vì `with(opaqueToken())`.
2. WireMock làm AS stub, trả `active:true` hoặc `active:false` theo token.
3. Cache adapter được inject vào **actual Spring `OpaqueTokenIntrospector` bean**.
4. `MeterRegistry` của app/test, đọc counters sau request.
5. Positive companion route và negative route, xác minh không có business side effect khi token sai.

### Một kịch bản HTTP-to-metric tối thiểu

```mermaid
sequenceDiagram
    autonumber
    participant T as MockMvc test
    participant F as Spring Security filters
    participant CACHE as Observed cache
    participant AS as WireMock AS
    participant MET as MeterRegistry
    T->>F: GET /api/orders/42 + Bearer T1
    F->>CACHE: introspect(T1)
    CACHE->>MET: L1 miss +1
    CACHE->>AS: POST /introspect token=T1
    AS-->>CACHE: HTTP 200 active=true aud=orders-api
    CACHE->>MET: write success +1
    CACHE-->>F: verified principal
    F-->>T: Result theo scope/owner
    T->>F: Request lần hai cùng Bearer T1
    F->>CACHE: introspect(T1)
    CACHE->>MET: L1 positive hit +1
    CACHE-->>F: cached verified principal
    F-->>T: Result theo scope/owner
    T->>AS: Verify exactly ONE introspection call
```

### Test fragment trên ứng dụng đã wire đúng cache

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

import io.micrometer.core.instrument.MeterRegistry;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class CacheHitHttpContractTest {
    @Autowired MockMvc mvc;
    @Autowired MeterRegistry meter;

    private double positiveL1Hits() {
        var counter = meter.find("oauth.introspection.cache.lookups")
            .tags("tier","l1","result","hit","state","positive",
                  "resource","orders-api")
            .counter();
        // Counter chưa được đăng ký trước request đầu tiên là bình thường.
        return counter == null ? 0.0 : counter.count();
    }

    @Test
    void cacheHitIsObservedOnlyAfterFirstVerifiedMiss() throws Exception {
        // Setup required: isolated cache and a WireMock AS stub that
        // answers active=true, aud=orders-api for T_SYNTHETIC.
        // This is an integration fragment, not a standalone test fixture.

        double before = positiveL1Hits();

        mvc.perform(get("/api/orders/42")
                .header("Authorization", "Bearer T_SYNTHETIC"))
            .andExpect(status().isOk());
        mvc.perform(get("/api/orders/42")
                .header("Authorization", "Bearer T_SYNTHETIC"))
            .andExpect(status().isOk());

        double after = positiveL1Hits();
        assertEquals(before + 1.0, after);

        // WireMock stub must verify exactly one AS request.
        // Also verify expected resource, RS caller and no raw-token logging.
    }
}
```

**Giới hạn quan trọng:** Đây là **integration fragment**, không tự thiết lập WireMock, cache state và controller. Hàm `positiveL1Hits()` xử lý trường hợp series chưa tồn tại bằng giá trị 0; không dùng `meter.get(...)` trước request đầu nếu counter chưa được đăng ký. Mọi test phải isolate cache namespace và reset AS stub, nếu không first request có thể hit từ test trước.

**Không dùng `with(opaqueToken())`** trong test muốn chứng minh AS/cache: helper đó tạo Authentication synthetic và có thể **bỏ qua introspector hoàn toàn**. Khi đó metric vẫn bằng 0 dù controller trả 200.

## 32. Kiểm thử AS HTTP errors và metric phân loại đúng

AS stub nên có các response tách biệt:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

```http
HTTP/1.1 401 Unauthorized
Content-Type: application/json

{"error":"invalid_client"}
```

**Chúng không tương đương.** AS `200 active:false` nghĩa token không được công nhận với RS caller; AS `401` có thể do **RS client secret/certificate** sai và không mang verdict cho user access token.

| Stub response | `as.http.requests` | `resolutions` | Cache expectation |
| --- | --- | --- | --- |
| AS 200 active:true | `success` | `source=as,outcome=positive` | Có thể positive cache theo exp/TTL |
| AS 200 active:false | `success` + verdict inactive riêng | `source=as,outcome=negative` | Có thể negative cache TTL ngắn nếu policy cho phép |
| AS HTTP 401 caller auth | `client_auth_error` | `source=unavailable,outcome=error` | Không negative-cache |
| AS HTTP 429 | `rate_limited` | `unavailable/error` nếu retry không thành công | Không negative-cache |
| AS HTTP 500/503 | `server_error` | `unavailable/error` nếu không verify được | Không negative-cache |
| AS timeout | `timeout` | `unavailable/error` | Không cache token verdict |
| AS TLS hostname/cert validation fail | `tls_error` | `unavailable/error` | Không disable TLS |
| AS 200 malformed `active` | HTTP success, parser/protocol error | `unavailable/error` hoặc policy-specific reject | Không tạo principal |

**Các labels outcome phải đến từ code adapter/tầng xử lý**, không parse exception message tự do để làm tag. AS HTTP 200 có thể trả payload malformed, nên **“success transport” không đồng nghĩa “verified token”**. Kiểm cả số lượng HTTP requests và counter increment để tránh double counting khi retry/circuit breaker.

## 33. Test security metrics: không thưởng cho cache entry không hợp lệ

Một cache record có thể tồn tại nhưng **không được phép dùng**:

```json
{
  "verified_issuer": "as-a",
  "introspection_caller": "billing-rs",
  "expected_resource": "billing-api",
  "policy_version": "v1",
  "expiry": "2026-12-05T10:00:00Z",
  "attributes": {
    "aud": "billing-api",
    "scope": "billing.read"
  }
}
```

Nếu Orders nhận record này khi tìm cache key của mình, **không ghi positive hit hợp lệ**. Có thể ghi `invalid_entry` + `policy.denied{reason="wrong_context"}` và alert cache isolation; dù Redis key “hit”, record **không usable theo security cache contract**.

### Negative test mạnh

- Warm Orders positive cache T1.
- Tạo lookup từ Billing với **cùng token string** và RS caller/policy khác.
- Verify Billing **không** reuse Orders record.
- Nếu simulator cố trả Orders record cho Billing: phải **reject**, không tạo principal.
- Verify `hit` metric của Billing **không tăng** khi entry sai context; tăng `invalid_entry` hoặc metric security-specific.
- Verify không có invoice/order side effect.

**Tương tự:** cached positive record đã quá `exp` hoặc policy TTL, issuer khác, record schema sai, HMAC key version sai hoặc revocation tombstone present **không được tính usable hit**. Dashboard cần phản ánh **đúng quyết định cache**, không chỉ “Redis GET có bytes”.

## 34. Metric freshness: test revocation SLO thay vì chỉ theo hit rate

**RFC 7009 revoke** có thể làm AS token inactive, nhưng cache có thể giữ positive trong TTL được thiết kế. Một synthetic E2E probe:

```text
t0   AS test issuer cấp token T1, kiểm đúng audience/scope
t1   RS gọi AS -> active=true -> positive cache
t2   Revoke T1 tại AS; ghi trusted commit timestamp t_revoke
t3   Gửi T1 định kỳ theo bounded polling đến các RS regions
t4   RS cuối cùng trả 401 invalid_token theo contract
lag = t4 - t_revoke

assert lag <= approvedRevocationSlo
assert T1 không được chấp nhận sau absolute cache deadline
assert AS outage không làm positive TTL tự kéo dài
```

**Quan trọng:** Một probe không chứng minh tuyệt đối không có stale request giữa hai mốc poll. Hãy đo polling interval/error bars, AS replica lag, Redis invalidation queue và request in-flight. Nếu cần guarantee mạnh hơn, dùng ledger/invalidation protocol phù hợp và integration test race.

### Các metrics bổ sung

| Metric | Cách dùng |
| --- | --- |
| `oauth.revocation.commit_to_denial.seconds` | End-to-end stale acceptance window (test probe) |
| `oauth.cache.invalidation.events_total{result}` | Delivered/failed/duplicate events |
| `oauth.cache.stale_fill_blocked_total` | CAS/generation chặn late positive write |
| `oauth.cache.positive.ttl_remaining.seconds` | Distribution khi hit / sample hợp lệ |
| `oauth.cache.entry_expired_total` | Expired lookup volume |
| `oauth.policy.cached_positive_rejected_total{reason}` | Wrong audience/issuer/exp/binding tại cache hit |

**Không gắn token ID/fingerprint hoặc `sub` vào labels của những metrics này.** Để liên hệ E2E probe với token synthetic cụ thể, dùng test harness private logging có kiểm soát, không publish trong public metrics.

## 35. Ảnh hưởng của DPoP/mTLS đến ý nghĩa cache hit

Một opaque token có thể được sender-constrained:

- **DPoP (RFC 9449):** AS introspection metadata có thể chứa `cnf.jkt`, nhưng mỗi HTTP request vẫn cần proof JWT được xác minh (`htm`, `htu`, `iat`, `jti`, `ath`, nonce theo profile).
- **mTLS certificate-bound (RFC 8705):** token có `cnf["x5t#S256"]`, phải đối chiếu certificate thật được TLS stack/trusted gateway xác minh.

**Cache hit positive chỉ có nghĩa metadata token được tái sử dụng hợp lệ theo TTL**, không có nghĩa proof của request **đã được kiểm**.

| Trường hợp | Cache token metadata | Sender proof | HTTP authorization |
| --- | --- | --- | --- |
| DPoP active, aud đúng, fresh cache hit | Có | Hợp lệ | Có thể tiếp tục scope/object |
| DPoP active, fresh cache hit | Có | **Không có proof** | Reject, không downgrade sang Bearer |
| DPoP active, fresh cache hit | Có | `jti` replay | Reject |
| DPoP active, fresh cache hit | Có | `ath` sai | Reject |
| DPoP active, fresh cache hit | Có | `htu` trỏ RS khác | Reject |
| mTLS-bound token, fresh cache hit | Có | Client cert không khớp `cnf` | Reject |
| Token inactive tại AS nhưng cache quá hạn | Không | Proof đúng | Reject, không gia hạn TTL |

**Instrumentation nên tách** `cache.hit` và `sender_proof_failure_total`. Một dashboard chỉ đếm successful cache-hit lookups có thể tăng trong khi API trả nhiều 401 do DPoP proof thiếu; đây là **hai lớp khác nhau**, không phải cache bị hỏng.

## 36. Ma trận kiểm thử âm và metric regression (65 trường hợp)

| ID | Tình huống test | Kết quả phải bảo đảm |
| --- | --- | --- |
| **MCH-01** | L1 lookup trả positive entry fresh | `hit,positive` tăng đúng 1 |
| **MCH-02** | L1 lookup trả negative fresh | `hit,negative` tăng 1; không tạo Authentication |
| **MCH-03** | L1 không có key | `miss,none` tăng 1 |
| **MCH-04** | L1 record hết deadline | `expired` tăng; **không** tăng hit |
| **MCH-05** | L1 record sai schema/integrity | `invalid_entry` hoặc security-denial; không hit |
| **MCH-06** | L1 GET throw cache transport error | `error`, không đồng thời miss |
| **MCH-07** | L1 GET lỗi nhưng cache optional, AS khỏe | Direct AS, no fail-open |
| **MCH-08** | L1 GET lỗi và Redis là mandatory revoke ledger | Không bypass ledger |
| **MCH-09** | L1 miss → L2 hit | L1 miss 1, L2 hit 1, terminal source L2 |
| **MCH-10** | L1 miss → L2 miss → AS | Hai lookup misses; **một** logical AS resolution |
| **MCH-11** | L1 hit → không lookup L2 | L2 denominator không tăng |
| **MCH-12** | L1 expired → L2 hit | L1 expired, L2 hit, không L1 hit |
| **MCH-13** | L2 Redis timeout | L2 error, không giả L2 miss |
| **MCH-14** | L2 wrong caller/resource record | Không usable hit; security alert |
| **MCH-15** | L2 hit negative | Cache giúp deny; không gắn thành successful auth |
| **MCH-16** | L1 hit positive, scope thiếu | Cache hit vẫn có thể HTTP 403 |
| **MCH-17** | L1 hit positive, owner/tenant sai | Domain authorization vẫn reject |
| **MCH-18** | Cache hit của DPoP token, thiếu proof | Reject PoP, cache hit không cho phép API |
| **MCH-19** | Cache hit của mTLS token, wrong cert | Reject sender binding |
| **MCH-20** | Token active:false từ AS | Không positive cache; có thể negative theo policy |
| **MCH-21** | AS HTTP 401 vì RS caller credential sai | Không negative-cache như invalid user token |
| **MCH-22** | AS 429/5xx/timeout | Dependency error, không cache token verdict |
| **MCH-23** | AS HTTP 200 malformed JSON/`active` | Không principal; protocol-error metric |
| **MCH-24** | Retry một logical verification hai lần | AS HTTP attempts tăng 2, resolution chỉ 1 |
| **MCH-25** | Single-flight có 1 leader + 2 followers | AS attempts 1, join 2, cache hits 0 nếu đều miss |
| **MCH-26** | Coalescing key trộn Orders/Billing | Test fail cross-RS isolation |
| **MCH-27** | L1/L2 hits là hai operations trên cùng request | Không cộng hai lookup totals thành requests |
| **MCH-28** | Eligible requests 1.000, L1 640, L2 210 | Effective hit đúng 85% |
| **MCH-29** | Cùng dữ liệu, L2 denominator 360 | L2 hit đúng 58,33% |
| **MCH-30** | Positive hits 580+195 | Positive cache share đúng 77,5% |
| **MCH-31** | Negative hits 60+15 | Negative contribution đúng 7,5% |
| **MCH-32** | AS 125 calls + 25 coalesced | Không gọi 875 là cache hits |
| **MCH-33** | Counter reset khi pod restart | `rate/increase` không vẽ negative deltas giả |
| **MCH-34** | No traffic trong 5 phút | Dashboard hiển thị low/no data, không khẳng định 100% |
| **MCH-35** | Cache error rate tính với errors | Mẫu số có `error` |
| **MCH-36** | Cache hit rate tính successful lookups | Mẫu số hit+miss+expired+invalid_entry rõ |
| **MCH-37** | Public request không có token | Không đưa vào eligible opaque cache lookups |
| **MCH-38** | Token transport malformed reject trước cache | Không tạo “cache miss” giả |
| **MCH-39** | Route chủ động bypass cache | `bypass` riêng, không gọi miss |
| **MCH-40** | Negative cache bị spam random tokens | Bounded size/admission, pressure metric |
| **MCH-41** | Cache write fail sau AS active true | `write_error`; cache optional có thể vẫn trả verified principal |
| **MCH-42** | Cache write fail khi cache là revoke ledger | Không silently bypass security |
| **MCH-43** | Cache TTL bị reset trên mỗi hit | Test fail: absolute deadline không đổi |
| **MCH-44** | Cache lifetime vượt AS `exp` | Test fail |
| **MCH-45** | Cache lifetime vượt revoke SLO budget | Test fail |
| **MCH-46** | AS revoke token nhưng cache còn fresh trong allowed TTL | Đo stale acceptance window trong SLO |
| **MCH-47** | Revoke event đến rồi late positive PUT | CAS/tombstone chặn resurrect nếu thiết kế strong invalidation |
| **MCH-48** | Redis failover đưa record cũ trở lại | Deadline/provenance/revoke controls chặn stale |
| **MCH-49** | Hai tokens cùng `sub`, khác aud/scope | Key không theo subject; không reuse principal |
| **MCH-50** | Same raw token, hai AS issuers | Cache namespace tách |
| **MCH-51** | Same raw token, Orders/Billing callers | Namespace tách |
| **MCH-52** | Same caller credential, khác expected resource | Namespace **vẫn** tách |
| **MCH-53** | Policy projection version thay đổi | Không reuse cached authority cũ |
| **MCH-54** | Cache key dùng raw Bearer token | Security test fail, chuyển HMAC |
| **MCH-55** | Metrics label dùng raw token/fingerprint/`sub` | Privacy/cardinality test fail |
| **MCH-56** | Trace ghi Basic RS secret hoặc introspection form | Privacy test fail |
| **MCH-57** | Client gửi `X-Audience` thành resource metric tag | Reject untrusted label |
| **MCH-58** | Unbounded client_id/route-id tags | Series budget test fail |
| **MCH-59** | Probe gọi `with(opaqueToken())` thay Bearer header | Test không được coi là AS/cache integration |
| **MCH-60** | Bean observability decorator không được chain dùng | AS request/metric integration test phát hiện |
| **MCH-61** | Actuator Prometheus endpoint lộ Internet | Security exposure test fail |
| **MCH-62** | Cache hit rate cao, revoke lag vượt SLO | Security alert, không coi dashboard xanh |
| **MCH-63** | Cache hit cao do negative token retry loop | Dashboard phân biệt negative vs positive |
| **MCH-64** | Cache hits tăng, AS HTTP caller auth errors cũng tăng | Không giả AS errors là token inactive |
| **MCH-65** | AS + Redis outage đồng thời | Fail closed; 0 unauthorized business side effects |

**Hãy biến mỗi case thành assertion định lượng**: counter nào tăng, counter nào **không** tăng, number of AS calls, state of cache, exception, HTTP outcome và business side effect. Không có một `@Test` duy nhất nào có thể bao phủ đủ 65 biến cố; chia unit, component, AS-stub, Redis integration, gateway/E2E và chaos.

## 37. Đo metric cho policy bypass, unknown token và traffic thay đổi

**Không phải mọi HTTP request đều đi đến opaque token cache.** Ví dụ:

- `GET /health/liveness` không cần Bearer token theo public policy.
- Một request thiếu `Authorization` bị Spring Security trả 401 trước introspection.
- Một request có `Authorization` malformed bị BearerTokenResolver reject.
- Một operation yêu cầu **fresh introspection** có thể chủ động bypass cache.
- Một request có DPoP/mTLS proof sai có thể bị reject ở một filter khác trước cache hoặc sau token admission tùy architecture.
- Một request được gateway bảo vệ bằng **trusted identity assertion** có thể không dùng Bearer introspection ở backend.

**Vì vậy đặt hai counters bổ sung**:

```text
oauth.bearer.authentication.attempts
  Count requests attempting Bearer auth, with bounded result categories.

oauth.introspection.cache.bypass
  Count deliberate bypass (policy/disabled/unsupported_context).
  Do not increment miss if cache GET never happened.
```

### Nếu eligible traffic giảm nhưng hit rate tăng?

Ví dụ route được thay từ `authenticated()` sang `permitAll()` sai cấu hình: cache không còn được hỏi, `N_eligible` giảm và những request còn lại đều là token quen thuộc → hit rate có thể **100%**. Kết luận đúng không phải “cache tối ưu hơn”, mà là **số request đi qua authentication có thể đã thay đổi**.

Dashboard nên đặt cạnh nhau:

1. HTTP protected route request rate.
2. Bearer authentication attempts rate.
3. Eligible logical verifications rate.
4. Cache lookups/hits/misses rate.
5. AS HTTP attempts rate.
6. Authentication/authorization denied rate.

**Bất kỳ thay đổi đột ngột giữa các tầng** cần được giải thích bằng deployment/config/traces đã giảm dữ liệu. Chỉ tính cache hit rate từ những sự kiện còn lại có thể che **filter-chain bypass**.

## 38. OpenTelemetry tracing và exemplars: liên kết request mà không lộ token

Micrometer có thể tích hợp OpenTelemetry tracing qua Spring Boot, nhưng **tracing không được biến thành kênh xuất Bearer credentials**.

Một trace hợp lý:

```text
HTTP GET /api/orders/{id}
  └── bearer.authentication
      ├── opaque.cache.lookup  tier=l1, result=miss
      ├── opaque.cache.lookup  tier=l2, result=miss
      ├── oauth.introspection.http  as_cluster=auth-a,
      │                           http.status=200, verdict=active
      ├── opaque.cache.write  outcome=success
      └── token.admission  outcome=accepted
  └── authorization  scope=allowed, object=denied
```

**Không ghi raw `token`, token fingerprint, Basic authorization, `sub`, `client_id`, AS request body, full URL chứa query token, mTLS private key hoặc DPoP proof JWT vào span attributes/baggage**. Nếu cần phân tích một request, dùng trace ID sinh độc lập và route template.

### Sampling và metric consistency

- Metrics counters **phải đếm toàn bộ sự kiện** (bất cứ khi nào có thể), không suy hit rate từ **sampled traces**. Sampling 1% có thể bỏ sót burst của cache errors.
- Tracing có thể sample nhiều hơn ở dependency failures theo policy, nhưng **không** tự gắn thông tin nhạy cảm để dễ debug.
- Prometheus exemplar (nếu bật) có thể dẫn tới trace; phải áp privacy/ACL, không chứa token/user ID trong exemplar labels.
- Không kết luận `http.status=200` ở AS span nghĩa `active:true`; verdict cần một attribute **enum đã giảm dữ liệu** sau khi parser xác minh.
- Nếu telemetry backend down, **authentication policy vẫn phải đúng**; metrics/tracing không được kích hoạt fallback principal hoặc làm rơi revocation check.

**Observability phải ở vị trí phụ trợ; nó không phải nguồn quyết định token active**. Code nên tách side effects của metrics khỏi kết quả `OAuth2AuthenticatedPrincipal`, fail safe về bảo mật khi collector mất kết nối.

## 39. Runbook khi hit rate giảm hoặc tăng bất thường

### Bước 1 — Kiểm xem metric còn đáng tin

Xác minh scrape target đang online, counter không bị double instrumentation, naming convention sau upgrade, tags `tier`/`result` hợp lệ, denominator đủ lượt lookup, series không vừa reset do rolling deploy. Đọc cả raw counter rates lẫn ratios.

### Bước 2 — Đối chiếu traffic và token churn

Traffic có tăng, client có phát nhiều token một lần dùng, AS có thay TTL, token expiry, refresh rotation hoặc client behavior không? Một số OAuth flows có nhiều short-lived tokens nên hit rate thấp là hệ quả mong đợi.

### Bước 3 — Kiểm L1 vs L2

L1 thấp nhưng L2 cao có thể do rollout/pod churn, memory eviction; L1 và L2 đều thấp có thể do invalidation/TTL ngắn, cold cache hoặc cache keys thay theo policy version. L2 error tăng là câu chuyện Redis riêng, không gọi mọi error là miss.

### Bước 4 — Kiểm AS load và failure

AS HTTP attempts/s và p95 latency tăng bao nhiêu? Có retries/coalescing không? AS có trả `active:false` nhiều do token thật sự inactive, hay HTTP 401 caller-auth sau secret rotation? **Không gộp AS 401 với Bearer user token 401**.

### Bước 5 — Kiểm an toàn cache

Record có hết `exp`/TTL không? Có sliding TTL sai? Cache namespace có issuer, caller, resource, policy version không? AS revoke lag và invalidation queue có tăng không? Negative cache bị spam token ngẫu nhiên không?

### Bước 6 — Kiểm giả thuyết “metric đẹp nhưng service sai”

Kiểm protected route vẫn qua SecurityFilterChain, không có `permitAll()`/trusted-header bypass; kiểm positive cache hit vẫn áp audience/scope/object; DPoP/mTLS proof chưa bị bỏ qua. Gửi synthetic wrong-audience/inactive token và kiểm **HTTP denial + no business side effect**.

### Bước 7 — Khôi phục có kiểm soát

Điều chỉnh TTL/capacity sau khi đánh giá revoke SLO; sửa key/invalidations khi cần, nhưng không tăng TTL chỉ để đưa hit rate lên. Nếu AS outage, giữ fail-closed, áp bounded retry/bulkhead. Nếu nghi có token leakage, xử lý revoke/rotate theo AS policy.

### Bước 8 — Regression và cập nhật baseline

Viết test tái hiện case, cập nhật định nghĩa counters/recording rules và mô tả khi có thay đổi measurement boundary. Không so baseline hit rate của hai versions khi một version tính negative hit còn version kia không tính.

### Ví dụ phân loại sự cố

| Quan sát | Giả thuyết cần xác minh trước | Hành động đầu tiên |
| --- | --- | --- |
| L1 hit 80% → 10%, L2 hit 70%, AS calls không tăng | Pod churn/L1 cache flush | Kiểm rollout, L1 memory |
| L1 80% → 10%, L2 70% → 5%, AS calls tăng | Redis/key-version/TTL change | Kiểm cache errors, namespaces |
| Hit 95%, Bearer invalid_token tăng | Negative hit loop/token churn | Tách positive/negative; kiểm client retry |
| Hit 99%, revoke SLO vượt | TTL/invalidation stale | Ưu tiên giảm stale acceptance |
| Hit 0%, AS 401 caller auth tăng | RS introspection secret/config sai | Kiểm AS caller credential rotation |
| Hit 95%, wrong-audience principal được accepted | Cache isolation/guard bypass | Security incident, chặn cross-RS |
| Hit thay đổi sau nâng Micrometer | Metric schema/naming thay | So raw series và scrape config |
| Không có metrics nhưng API vẫn nhận token | Collector/scrape/tracing outage | Giữ authn; điều tra telemetry path riêng |

## 40. CI quality gates cho metric cache hit

Chia các mức kiểm thử:

```text
Fast PR tests:
  1. CacheMetrics enum/tags validation
  2. SimpleMeterRegistry: one lookup -> one result
  3. In-memory cache miss -> write -> hit
  4. Clock boundary: expired != hit
  5. Negative hit != authenticated principal
  6. Cache error != miss

Integration on PR:
  7. Spring raw Bearer header through filter chain
  8. WireMock AS active=true, active=false, caller-auth HTTP401
  9. L1/L2 resolution counters, single-flight and retry accounting
 10. Prometheus endpoint and metric labels/naming schema
 11. No controller side effects on invalid/wrong-aud token
 12. No raw token/PII/secret in metrics/traces/logs

Release / nightly:
 13. Redis TTL, capacity eviction and cache cold start
 14. Revoke event, stale positive race, Redis failover
 15. Multi-RS/caller/issuer partition test
 16. AS+Redis outages / circuit breaker
 17. DPoP/mTLS sender-proof negative suite
 18. Revocation SLO probes and dashboard query regression
 19. Load tests with bounded tags/cardinality
```

**Đừng chỉ test “metric có tồn tại”**. Test phải assert **số đếm chính xác**, mẫu số, field enumeration, tương quan với AS call count và **không chấp nhận token trái policy**. Một metric counter có thể tăng chính xác nhưng SecurityFilterChain lại dùng bean khác; integration test cần chứng minh cả behavior lẫn instrumentation đang ở đường thực.

## 41. Checklist triển khai Metric cache hit trước production

- [ ] Có định nghĩa chính thức **hit/miss/expired/invalid_entry/error/bypass/coalesced**, không đếm đôi lookup.
- [ ] Có phân biệt `positive_hit` và `negative_hit`, không xem negative hit là auth success.
- [ ] Có **L1 hit rate**, **L2 hit rate**, **effective cache hit rate** theo logical verification.
- [ ] Mẫu số và điều kiện eligible được ghi rõ, không dùng tổng HTTP requests tùy tiện.
- [ ] Có metric `AS HTTP attempts` và `single-flight joins` để tách hiệu quả cache khỏi retry/coalescing.
- [ ] Counters là monotonic, dashboard dùng `rate/increase` với counter reset handling.
- [ ] Histogram buckets được bật nếu dùng `histogram_quantile`; AS, cache, end-to-end latency được phân biệt.
- [ ] Có error rate cho Redis/cache và AS, không ghi cache error thành miss.
- [ ] AS `HTTP 200 active:false` khác AS HTTP 401 caller-auth và HTTP timeout/5xx.
- [ ] Record positive không sống quá `exp`/absolute TTL/revocation budget.
- [ ] Không reset positive TTL trên mỗi hit, không stale-extend khi AS down.
- [ ] Negative cache nếu có phải bounded và không cache outage thành inactive.
- [ ] Cache namespace tách trusted issuer/AS, introspection caller, expected RS resource và policy version.
- [ ] Cache keys không chứa raw token; fingerprint dùng HMAC và key secret được quản lý an toàn.
- [ ] Metric tags chỉ từ enums/trusted service catalogue; không có raw token, fingerprint, `sub`, email hoặc client secret.
- [ ] Trace spans/exemplars không chứa Bearer/Basic headers, introspection form body hoặc full principal.
- [ ] Actuator/Prometheus endpoint không expose công khai nếu chưa có network/auth controls.
- [ ] Có unit tests `SimpleMeterRegistry` và fake Clock cho miss/hit/expired/error.
- [ ] Có WireMock + real Spring Bearer HTTP test để chứng minh cache decorator được filter chain sử dụng.
- [ ] Mỗi cache hit vẫn qua current audience, expiry, scope, tenant/object authorization.
- [ ] DPoP/mTLS sender proof được kiểm mỗi request nếu token sender-bound.
- [ ] Có revocation SLO probe, đo commit-to-last-RS-denial, không suy từ TTL đơn lẻ.
- [ ] Có alert cache errors, AS credential error, stale record, cardinality và security bypass.
- [ ] Dashboards cảnh báo low/no traffic và scrape failures; không hiện 100% khi thiếu mẫu số.
- [ ] Có runbook điều tra hit-rate change, cache partitions, AS outages, credential rotation.

## 42. Câu hỏi tự kiểm tra và bài tập

1. **Cache hit** của opaque token introspection có chứng minh token hiện tại chưa bị revoke ở AS không?
2. **Negative hit** khác positive hit ở kết quả authentication như thế nào?
3. Tại sao L1 miss và L2 miss **không phải hai API requests**?
4. Vì sao tỷ lệ L2 hit phải chia theo **lượt lookup đến L2**, không chia tổng Bearer requests?
5. Cho 1.000 eligible verifications, L1 hit 640, L2 hit 210, single-flight join 25, AS HTTP attempts 125. Tính L1, L2, end-to-end cache hit, single-flight share và AS attempts per verification.
6. Tại sao không thể tính effective hit rate bằng trung bình đơn giản L1 và L2 hit rates?
7. Tại sao `1 - ASAttempts/Eligible` không phải cache hit rate thuần?
8. Một request có cache hit positive nhưng API trả 403 có mâu thuẫn không?
9. Những trường hợp nào cần đo `expired`/`invalid_entry` thay vì `miss`?
10. Khi Redis timeout, có nên tăng `miss` không? Vì sao?
11. Một cache lookup GET bị lỗi, nhưng AS còn khỏe và Redis chỉ là optimization, RS có thể làm gì?
12. Vì sao không được negative-cache AS timeout/HTTP 401 introspection caller thành `active:false`?
13. Theo RFC 7662, cache result có `exp` có được vượt thời điểm `exp` không?
14. Nếu AS revoke token nhưng positive entry còn TTL, metric nào đo rủi ro thực?
15. Điều gì xảy ra khi mỗi cache hit reset TTL?
16. Cache key theo `sub` thay vì HMAC token/context có nguy cơ bảo mật gì?
17. Tại sao `expectedResourceId` cần nằm trong namespace ngay cả khi Orders và Billing dùng chung RS caller credential?
18. Vì sao token fingerprint HMAC không phù hợp làm Prometheus label?
19. Kể tên năm tag có thể dùng và năm tag tuyệt đối không nên dùng cho cache metrics.
20. Metrics hay tracing có được phép lưu `Authorization` headers để debug không?
21. `SimpleMeterRegistry` có thể kiểm những điều gì mà HTTP integration test không trực tiếp thay thế được?
22. `with(opaqueToken())` có chứng minh cache decorator/AS HTTP client được gọi không?
23. Vì sao cần ghi terminal resolution một lần mỗi logical verification, tách khỏi cache GET events?
24. Khi AS HTTP 200 `active:false`, metric transport success và token verdict nên thể hiện ra sao?
25. Khi DPoP-bound token được cache hit, RS còn cần kiểm những gì ở request hiện tại?
26. Khi hit rate tăng 99% đồng thời revoke lag vượt SLO, team nên ưu tiên gì?
27. Vì sao cần so cache-hit rate với Bearer authentication attempts và protected route request rate sau deploy?
28. Khi dashboard không có traffic, `clamp_min` có chứng minh hit rate đủ dữ liệu không?
29. Hãy đề xuất 3 metrics phát hiện AS secret rotation sai mà không lộ secret.
30. Trong một mutation test bỏ audience guard, metric nào có thể vẫn đẹp nhưng security invariant nào sẽ fail?

**Ghi nhớ:** **Metric cache hit là phép đo hiệu quả tái sử dụng kết quả xác minh opaque token**, không phải thước đo token hiện còn active hoặc request được authorize. Tách L1/L2 `hit/miss/expired/error`, positive/negative hit, effective hit per logical verification, single-flight, AS HTTP attempts, auth latency và revocation freshness. Instrument tại **cache operation thực**, dùng tags **low-cardinality đã kiểm soát**, không log token/PII/secret; dùng Spring/Micrometer tests, Prometheus và synthetic revoke probes để bảo đảm **cache nhanh hơn nhưng không làm giảm an toàn**. **Hit rate cao chỉ tốt khi đúng TTL/issuer/RS/audience policy và không có unauthorized acceptance.**

**Tài liệu tham khảo tiêu chuẩn và công cụ:**

- RFC 7662 — *OAuth 2.0 Token Introspection*, mục 2.2, 2.3, 4 và 5: https://www.rfc-editor.org/rfc/rfc7662.html
- RFC 6750 — *OAuth 2.0 Bearer Token Usage*: https://www.rfc-editor.org/rfc/rfc6750.html
- RFC 7009 — *OAuth 2.0 Token Revocation*: https://www.rfc-editor.org/rfc/rfc7009.html
- RFC 6749 — *The OAuth 2.0 Authorization Framework*: https://www.rfc-editor.org/rfc/rfc6749.html
- RFC 8705 — *OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens*: https://www.rfc-editor.org/rfc/rfc8705.html
- RFC 8707 — *Resource Indicators for OAuth 2.0*: https://www.rfc-editor.org/rfc/rfc8707.html
- RFC 9449 — *OAuth 2.0 Demonstrating Proof of Possession (DPoP)*: https://www.rfc-editor.org/rfc/rfc9449.html
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*: https://www.rfc-editor.org/rfc/rfc9700.html
- Spring Security — *Servlet OAuth 2.0 Resource Server Opaque Token*: https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html
- Spring Security — *Bearer Token Authentication*: https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html
- Spring Boot Actuator — *Metrics*: https://docs.spring.io/spring-boot/reference/actuator/metrics.html
- Spring Boot Actuator — *Endpoints / Prometheus*: https://docs.spring.io/spring-boot/reference/actuator/endpoints.html
- Micrometer — *Counters*: https://docs.micrometer.io/micrometer/reference/concepts/counters.html
- Micrometer — *Timers*: https://docs.micrometer.io/micrometer/reference/concepts/timers.html
- Micrometer — *Meters and Registries*: https://docs.micrometer.io/micrometer/reference/concepts/registry.html
- Prometheus — *Query Functions*, `rate`, `increase`, `histogram_quantile`: https://prometheus.io/docs/prometheus/latest/querying/functions/
- Prometheus — *Histograms and Summaries*: https://prometheus.io/docs/practices/histograms/
- Prometheus — *Metric and Label Naming*: https://prometheus.io/docs/practices/naming/
- OpenTelemetry — *Semantic Conventions for HTTP*: https://opentelemetry.io/docs/specs/semconv/http/
- WireMock — *Request Matching*: https://wiremock.org/docs/request-matching/
- JUnit 5 — *User Guide*: https://docs.junit.org/current/user-guide/
