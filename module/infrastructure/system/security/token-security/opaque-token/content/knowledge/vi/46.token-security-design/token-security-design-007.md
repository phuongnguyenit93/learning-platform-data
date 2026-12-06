# Chọn cache cho OAuth 2.0 opaque access token: cân bằng hiệu năng, freshness và an toàn

**Chọn cache** cho opaque access token là quyết định về kiến trúc xác thực: cache ở đâu, lưu kết quả nào, key theo ngữ cảnh nào, sống bao lâu, invalidation ra sao và hệ thống phải phản ứng thế nào khi cache hoặc Authorization Server (AS) gặp sự cố. Một cache tốt giảm số lần Resource Server (RS) gọi token introspection theo RFC 7662, giảm latency và tải AS. Một cache sai có thể tiếp tục chấp nhận token đã revoke, dùng nhầm audience/tenant, hoặc biến lỗi dependency thành quyền truy cập giả.

Với opaque token, RS không đọc claims từ token string như cách thường làm với JWT. RS hỏi AS về trạng thái token; response có thể chứa active, scope, client_id, sub, aud, exp và metadata theo hợp đồng. Cache chỉ nên lưu **kết quả introspection đã được xác minh**, trong giới hạn thời gian và trust context đã định. Nó không biến token thành hợp lệ vĩnh viễn, không thay thế domain authorization và không phải lý do để bỏ qua AS khi cần revalidation.

Bài này thuộc chương **Thiết kế token security**, đề mục **Chọn cache**, của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. Module giúp hiểu opaque access token trong OAuth 2.0, phân biệt với JWT, cách RS xác minh qua introspection, quản lý scope, audience, thời hạn, thu hồi, caching và khả năng chịu lỗi.

> **Nguyên tắc thiết kế:** Cache metadata đã xác minh, không cache niềm tin vô thời hạn. Positive TTL phải bị chặn bởi token expiry và revocation-freshness policy. Cache key phải cô lập đúng AS/resource-server/audience/tenant context. Timeout, AS error và trạng thái unknown không được biến thành active=false hay active=true.

**Phạm vi:** OAuth 2.0 opaque Bearer access tokens, RFC 7662 introspection, Spring Security Resource Server và cache local/distributed. Các công thức, Java/YAML và metric names là ví dụ; điều chỉnh theo AS, Spring Security/Boot, cache engine và deployment topology thực tế. SPECIAL_NOTE được truyền rỗng nên không có ràng buộc bổ sung.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao RS cần cache kết quả introspection và khi nào không nên cache.
2. Chọn no-cache, local cache, distributed cache hoặc hybrid theo latency, throughput, revocation và topology.
3. Phân biệt cache introspection metadata với cache authorization decisions.
4. Thiết kế cache key có HMAC fingerprint và trust-context isolation.
5. Tính positive TTL từ configured max TTL, token exp và revoke-freshness SLO.
6. Quyết định có dùng negative caching cho verified inactive token hay không.
7. Xử lý timeout, malformed response, HTTP 401/429/5xx và cache outage mà không fail open.
8. Thiết kế invalidation, revocation events, fencing/versioning và multi-region consistency.
9. Ngăn cache stampede bằng singleflight, TTL jitter và concurrency limits.
10. Tích hợp cache với OpaqueTokenIntrospector trong Spring Security.
11. Ước lượng memory, AS QPS, hit ratio, eviction và connection-pool capacity.
12. Xây dựng metrics, test matrix, rollout plan và production checklist.

## 2. Vì sao opaque token thường cần cache?

Nếu mỗi protected API request đều gọi AS introspection, RS thêm một remote dependency vào authentication path.

```mermaid
flowchart TD
    REQ["Protected API request"] --> RS["Resource Server"]
    RS --> CACHE{"Verified introspection cache"}
    CACHE -- "hit and fresh" --> POLICY["Audience / scope / tenant checks"]
    CACHE -- "miss or expired" --> AS["Authenticated AS introspection"]
    AS --> RESULT{"Valid response?"}
    RESULT -- "active true + metadata" --> STORE["Store bounded verified entry"]
    STORE --> POLICY
    RESULT -- "active false" --> DENY["Reject credential"]
    RESULT -- "timeout / 5xx / malformed" --> UNKNOWN["Unknown dependency state"]
    POLICY --> ACL["Domain and object authorization"]
    ACL --> DATA["Business resource"]
```

Cache có thể giúp:

- Giảm AS introspection QPS khi một token được dùng lặp lại.
- Giảm network round-trip và tail latency trên cache hit.
- Giảm tải AS database/token lookup.
- Tăng khả năng phục vụ khi AS chập chờn, **chỉ trong thời hạn verified cache còn hợp lệ theo policy**.
- Giảm burst khi nhiều request dùng chung token nếu có request coalescing.

Nhưng cache cũng tạo chi phí:

- Bộ nhớ, eviction, serialization, network và vận hành cache cluster.
- Freshness window: token có thể đã bị revoke nhưng RS chưa revalidate.
- Invalidation propagation và race condition.
- Rủi ro cache poisoning, key collision, cross-resource/tenant reuse.
- Thêm một dependency nếu dùng Redis/distributed cache.
- Khó quan sát hơn nếu chỉ nhìn API p95 mà không nhìn cache/AS metrics.

**Cache không phải mặc định bắt buộc.** Chọn nó khi lợi ích hiệu năng/availability đáng giá và có thể giữ revoke/authorization freshness trong giới hạn yêu cầu.

## 3. Bắt đầu bằng security requirements, không bắt đầu bằng Redis

Trước khi chọn engine, hãy chốt các yêu cầu:

| Requirement | Câu hỏi cần trả lời |
|---|---|
| Revocation freshness | Sau khi AS revoke, RS được phép tiếp tục accept tối đa bao lâu? |
| Token lifetime | Access token có max lifetime bao lâu? AS có trả exp đáng tin không? |
| Latency | Authentication budget và API p95/p99 là bao nhiêu? |
| Throughput | Protected request rate, unique token rate, checks/request? |
| AS capacity | AS chịu được bao nhiêu introspection attempts/s? |
| Availability | Khi AS/cache down, request cache hit và cache miss xử lý thế nào? |
| Consistency | Invalidation phải lan tới mọi RS/region trong bao lâu? |
| Isolation | Cache có chia theo AS, RS client, audience, tenant, policy không? |
| Privacy | Metadata nào được phép lưu; PII nào phải bỏ? |
| Retention | Cache entry tối đa sống bao lâu; cần xóa khi logout/revoke không? |
| Cost | Memory, Redis nodes, cross-zone traffic và operational burden? |
| Compliance | Region, encryption, access control, audit và deletion requirements? |

### Ví dụ yêu cầu giả định

- Access token max lifetime: 10 phút.
- Revocation-to-deny SLO: tối đa 15 giây.
- API p95 target: 100 ms.
- AS introspection p95: 35 ms.
- Protected traffic: 2.000 requests/s.
- Cache hit target: 90% ở workload steady-state.

Với revoke SLO 15 giây, positive cache TTL 60 giây không đạt nếu không có invalidation đáng tin cậy. Dù token còn hạn 10 phút, cache không được giữ active state quá cửa sổ revocation cho phép. Đây là ví dụ minh họa, không phải cấu hình khuyến nghị chung.

## 4. Phân biệt ba loại cache/decision

Một lỗi thiết kế phổ biến là gọi tất cả là “token cache”, dẫn đến lưu quá nhiều quyền trong một entry.

### A. Introspection metadata cache

Lưu kết quả AS đã xác minh: active state, issuer, audience, scope, expiry, client/subject reference và metadata cần thiết.

- Mục tiêu: giảm remote introspection calls.
- Freshness: token expiry, AS revocation policy, invalidation.
- Key: token fingerprint + AS/RS/resource context.
- Không chứa raw token nếu có thể tránh.

### B. Authentication principal cache

Lưu principal/authorities đã map từ introspection result, để tái sử dụng object đã tạo.

- Mục tiêu: giảm mapping/serialization work.
- Phải đảm bảo principal không chứa raw credential hoặc mutable shared state.
- Authorities chỉ phản ánh token metadata và policy version tại thời điểm xác minh.
- Không cache SecurityContext hoặc Authentication theo user toàn cục mà bỏ qua request/session context.

### C. Authorization decision cache

Lưu quyết định kiểu “subject X được phép đọc order Y”.

- Đây là cache của **domain authorization**, không đơn thuần token introspection.
- Key phải gồm resource/object identity, tenant, action, principal, entitlement/policy revision và context cần thiết.
- Freshness có thể ngắn hơn token metadata vì ownership/membership thay đổi độc lập với token.
- Không suy ra rằng token cache hit thì object ACL cũng được phép cache lâu.

**Khuyến nghị:** Bắt đầu bằng metadata cache. Chỉ thêm principal/authorization caches khi có benchmark và freshness contract riêng. Không gộp token validity với quyền trên object.

## 5. Cache hit không có nghĩa request được phép

Một introspection cache hit chỉ cho biết RS có metadata token đã được xác minh và còn trong freshness window. RS vẫn phải kiểm:

1. Audience/resource có dành cho API hiện tại không?
2. Scope có đủ cho action không?
3. Tenant context có khớp không?
4. Subject/client actor có được phép dùng endpoint này không?
5. Object owner/ACL/domain rule có cho phép không?
6. mTLS/DPoP sender proof của **request hiện tại** có hợp lệ không?
7. Token có còn trong expiry và policy freshness không?

```text
Cache hit:
  active = true
  aud = orders-api
  scope = orders:read

Request:
  GET /api/orders/42
  route tenant = tenant-b
  order owner = tenant-a

Expected:
  introspection metadata may be valid
  tenant/object authorization = DENY
```

Không cache một boolean allowed=true chung cho mọi API chỉ vì introspection trả active=true.

## 6. No-cache, local, distributed và hybrid: bốn lựa chọn chính

| Kiểu | Đặc điểm | Ưu điểm | Chi phí/rủi ro |
|---|---|---|---|
| No-cache | Mỗi request gọi AS (trừ cơ chế khác) | Freshness đơn giản hơn, ít state ở RS | AS QPS, network latency, AS dependency cao |
| Local in-memory | Cache trong từng RS instance | Nhanh, không network cache hop, dễ triển khai | Không share giữa pods, invalidation khó, cold start |
| Distributed | Redis/compatible cache dùng chung | Share entries, tập trung invalidation/visibility | Network dependency, serialization, cluster ops, failure modes |
| Hybrid L1+L2 | Local near-cache + distributed cache | Hit rất nhanh và share across nodes | Invalidation hai tầng, stale races, phức tạp nhất |

### Chọn nhanh theo nhu cầu

- Revocation cực chặt, AS nhanh/đủ capacity: no-cache hoặc TTL rất ngắn.
- Một RS instance, traffic vừa, revoke SLO cho phép: local cache bounded.
- Nhiều RS instances cần share và AS QPS lớn: distributed cache.
- Nhiều pods, latency nhạy, invalidation event tin cậy: hybrid.
- Nhiều region, mạng phân vùng: cân nhắc cache per-region với freshness ceiling và consistency contract; đừng giả định distributed cache toàn cầu luôn nhất quán.

Không có lựa chọn nào tự động đúng. Cần test với topology, AS latency, token reuse distribution và revoke SLO thật.


## 7. Local in-memory cache: Caffeine hoặc cache tương đương

Local cache nằm trong bộ nhớ từng RS process. Với Java/Spring, Caffeine là một lựa chọn phổ biến cho bounded in-process caching; các nguyên tắc tương tự áp dụng cho cache local khác.

### Khi phù hợp

- Một instance hoặc số lượng instance nhỏ.
- Token reuse cao trong cùng process.
- Latency budget nhạy với network hop tới Redis.
- Revocation SLO cho phép TTL local ngắn.
- Có thể chấp nhận mỗi pod tự introspect token sau restart/cold start.

### Ưu điểm

- Lookup thường rất nhanh.
- Không cần thêm network dependency cho cache hit.
- Có eviction/maximum size và expiry policy.
- Dễ tích hợp trong một service.
- Không cần serialization qua network nếu lưu immutable in-memory value.

### Giới hạn

- Mỗi pod có cache riêng; một token có thể bị introspect nhiều lần trên các pods.
- Revoke event phải broadcast tới mọi process nếu muốn invalidation nhanh.
- Restart/scale-out tạo cold cache và AS burst.
- Memory pressure/GC tăng khi token cardinality cao.
- Cache local không bảo đảm state đồng nhất giữa regions.
- Nếu app chạy nhiều security chains/contexts, cần kiểm ownership và lifecycle.

### Caffeine example

```java
Cache<CacheKey, CachedIntrospection> cache =
    Caffeine.newBuilder()
        .maximumSize(100_000)
        .expireAfterWrite(Duration.ofSeconds(10))
        .recordStats()
        .build();
```

Đây chỉ là ví dụ bounded local cache với hard cap 10 giây. TTL riêng cho từng token cần variable-expiry API (ví dụ Caffeine Expiry) hoặc lưu expiresAt tuyệt đối và kiểm tra lại mỗi lần đọc; không được chỉ dựa vào expireAfterWrite cố định. Entry không được sống lâu hơn token expiry/revocation SLO. Maximum size phải được sizing theo heap budget và đo thực tế.

## 8. Distributed cache: Redis và lựa chọn tương đương

Distributed cache cho phép nhiều RS instances chia sẻ một kết quả introspection. Redis là một lựa chọn thường gặp, nhưng cần đánh giá cache service như một dependency production.

### Khi phù hợp

- Nhiều RS pods/instances.
- AS introspection có latency/cost đáng kể.
- Token reuse xảy ra trên nhiều nodes.
- Cần cache visibility/invalidation tập trung.
- Có đội vận hành cluster, monitoring, backup/security và capacity.

### Ưu điểm

- Chia sẻ entry giữa instances.
- Có thể giảm duplicate introspection calls.
- Có TTL per key và eviction policy.
- Có thể dùng pub/sub hoặc stream/event để fan-out invalidation (vẫn cần bảo đảm delivery/ordering).
- Dễ đo key count, memory, evictions và latency ở cache tier.

### Chi phí/rủi ro

- Mỗi cache hit có thêm network hop.
- Redis outage/partition làm giảm khả năng cache.
- Serialization/deserialization và schema compatibility.
- Cluster memory pressure/eviction.
- Cross-zone/region latency và data transfer.
- Credential, TLS, ACL, network policy, encryption at rest.
- Pub/sub không nên mặc định coi là durable invalidation log.
- Redis persistence/backup có thể lưu metadata nhạy cảm lâu hơn dự kiến.

### Quy tắc

- Không lưu raw token trong key/value nếu có thể dùng HMAC fingerprint.
- Dùng ACL/service identity riêng; không chia credential cache cho mọi ứng dụng.
- TLS và network isolation.
- Bounded TTL và memory policy.
- Strict serializer/schema allowlist; tránh unsafe polymorphic deserialization.
- Không cache full request/response object.
- Có fallback policy rõ khi cache read/write lỗi.
- Đặt max connection pool, timeout và bulkhead riêng.
- Không coi Redis hit là authorization; vẫn validate resource/domain context.

## 9. Hybrid L1 + L2: nhanh hơn nhưng phải kiểm soát hai tầng

Một mô hình:

```mermaid
flowchart TD
    REQ["RS request"] --> L1{"L1 local cache"}
    L1 -- "hit and fresh" --> CHECK["Resource policy / ACL"]
    L1 -- "miss" --> L2{"L2 distributed cache"}
    L2 -- "hit and fresh" --> FILL["Fill L1 with remaining TTL"]
    FILL --> CHECK
    L2 -- "miss" --> AS["AS introspection"]
    AS --> VALIDATE["Validate strict response"]
    VALIDATE --> WRITE["Write L2 then L1"]
    WRITE --> CHECK
    EVENT["Authenticated revocation event"] --> INVALIDATE["Invalidate L1 and L2"]
```

### Bất biến hai tầng

- L1 TTL không vượt remaining TTL của L2 entry.
- L2 TTL không vượt token expiry/revoke-freshness ceiling.
- Invalidation phải xóa cả L1 và L2; không chỉ Redis.
- Event đến muộn không được để stale active response ghi lại sau revoke.
- Nếu L1 miss nhưng L2 hit, không reset TTL từ đầu; dùng **remaining lifetime**.
- Nếu L2 unavailable, L1 entry chỉ dùng trong giới hạn đã được policy cho phép.
- Nếu invalidation channel down, hard TTL vẫn là freshness ceiling.
- Cold start nhiều pods phải có jitter/coalescing/rate limit để tránh AS spike.
- L1/L2 schema/version phải tương thích khi rolling deployment.

### Vì sao không được reset TTL?

Giả sử L2 entry còn 2 giây nhưng L1 ghi mới với TTL 10 giây. L1 có thể giữ active state thêm 8 giây sau khi L2 hết hạn, vượt revoke policy. Khi promote L2→L1, TTL phải là min(L1 max TTL, L2 remaining TTL, token exp remaining, freshness remaining).

## 10. Không cache: lựa chọn hợp lệ cho yêu cầu freshness cao

No-cache không phải thiết kế kém. Nếu yêu cầu revoke-to-deny rất thấp và AS có đủ capacity/availability, gọi introspection cho mỗi request có thể là lựa chọn phù hợp.

### Khi cân nhắc no-cache

- High-risk operation: money movement, privilege escalation, sensitive admin action.
- AS latency đủ thấp và capacity được dự phòng.
- Revocation freshness quan trọng hơn throughput.
- Token reuse thấp nên cache hit ratio kém.
- Cache invalidation không thể bảo đảm.
- Chính sách yêu cầu revalidation mỗi operation/request.

### Vẫn cần lưu ý

- AS propagation/replication có thể chưa nhất quán ngay cả khi RS không cache.
- Một request có thể bị retry hoặc gọi AS nhiều lần.
- AS outage/cache miss không có cache fallback nên fail closed.
- Có thể cache transport connection/JWKS/config; đó không phải cache active token verdict.
- No-cache có thể tạo latency/availability bottleneck và DoS pressure lên AS.

### Selective caching

| Operation | Policy gợi ý |
|---|---|
| Read-only low-risk, token reuse cao | Positive cache ngắn |
| Standard API | Cache theo revoke SLO |
| Sensitive admin action | TTL rất ngắn hoặc introspect mỗi request |
| Financial write | Revalidation theo risk/business policy, idempotency và domain authorization |
| DPoP/mTLS request | Có thể cache token metadata, luôn kiểm sender proof hiện tại |
| Tenant membership-sensitive | Metadata cache + authoritative tenant/ACL freshness check |

Đừng để route path do caller điều khiển làm thay đổi cache trust profile. Policy chọn theo endpoint/resource configuration ở server.

## 11. Cache key: phải cô lập đúng trust context

Một cache key chỉ dựa trên subject hoặc token suffix là sai. Hai token có cùng subject có thể khác scope, audience, client, expiry hoặc revocation state.

### Thành phần key cho introspection metadata

Một dạng logic:

```text
cache-key =
  schema-version
  + AS-profile-id
  + introspection-client-profile
  + resource/audience-context
  + HMAC(token)
```

Có thể cần thêm tenant hoặc policy context nếu AS trả metadata khác theo tenant/resource hoặc quyết định được cache phụ thuộc context đó. Không thêm raw request attributes một cách tùy tiện; mỗi dimension phải có ý nghĩa bảo mật rõ ràng.

### Vì sao cần AS profile và RS client profile?

- Nhiều issuer có thể dùng cùng một RS.
- AS có thể trả metadata khác tùy introspection caller.
- Một token reference chỉ có nghĩa trong issuer/AS namespace tương ứng.
- Hai RS có quyền introspection/response filtering khác nhau.
- Resource indicator/audience có thể ảnh hưởng verdict.
- Multi-tenant AS có thể scope introspection theo tenant.

**Không dùng một global cache chia sẻ mọi issuer/RS** trừ khi contract chứng minh metadata và quyền caller tương đương, có isolation và review rõ.

## 12. Dùng HMAC fingerprint thay raw token trong cache key

Raw token không nên xuất hiện trong cache key dễ quan sát qua Redis CLI, monitoring, slowlog, keyspace notifications hoặc diagnostic dump.

Có thể tính:

\[
K_{\text{token}} =
\operatorname{HMAC\_SHA256}(K_{\text{cache}}, T)
\]

- T: raw access token nhận từ Authorization header.
- K_cache: secret key riêng cho mục đích cache-key derivation.
- HMAC result: fingerprint ổn định trong phạm vi key version, không phải credential.

### Vì sao HMAC thay plain hash?

Nếu token entropy cao và ngẫu nhiên, plain SHA-256 khó bị brute force hơn; nhưng HMAC thêm secret boundary, giảm khả năng bên chỉ có cache dump tự tạo dictionary fingerprint. Dù vậy HMAC fingerprint vẫn có thể correlate requests và là dữ liệu pseudonymous.

### Quản lý HMAC key

- Key riêng, không reuse signing/encryption/client secret.
- Lưu trong secret manager/KMS, không source code.
- Có key version prefix trong cache key.
- Rotation có kế hoạch: dual-read hoặc chấp nhận cold cache sau rotation.
- Không log HMAC key hoặc fingerprint vào metrics.
- Restrict cache dump/key listing access.
- Truncate fingerprint chỉ sau collision/risk analysis; giữ đủ entropy.
- Không dùng fingerprint để authenticate/revoke token hoặc làm public identifier.

### Không đưa token vào key bằng cách “base64 encode”

Base64 không phải hash hay encryption. Encoding raw token chỉ che hình thức, người đọc có thể decode lại. Không dùng reversible encoding làm redaction.

## 13. Cache metadata tối thiểu cần thiết

Không cache nguyên response nếu RS chỉ cần một phần nhỏ.

### Có thể cần

- Verified active state (positive entries).
- Issuer/AS profile đã xác minh.
- Audience/resource identifiers.
- Scope/authorities cần cho RS.
- Subject/client reference nếu authorization cần.
- Expiration timestamp.
- Sender-binding metadata như certificate thumbprint nếu profile yêu cầu.
- Schema/policy version và verified-at time.
- Revocation/version marker nếu có.

### Thường không cần

- Raw access token.
- Full introspection HTTP request/response.
- Unused PII như email/phone/address.
- Internal AS database identifiers.
- Debug payloads.
- Arbitrary custom claims không được RS sử dụng.
- HTTP headers, client secret hoặc transport details.

**Data minimization:** Cache không phải lý do để lưu thêm claims “biết đâu sau này cần”. Nếu một attribute không cần cho authentication/resource policy hiện tại, đừng đưa vào cache object.

## 14. Cache value và serialization

Local cache có thể lưu immutable DTO. Distributed cache cần schema ổn định và serializer được kiểm soát.

### Khuyến nghị

- DTO rõ field, explicit types, bounded string/list sizes.
- Schema version để nâng cấp rolling deployment.
- Timestamp chuẩn UTC/epoch với đơn vị xác định.
- Authorities là danh sách bounded strings đã normalize.
- Không deserialize arbitrary Java class/polymorphic type từ cache không tin cậy.
- Không Java native serialization nếu không cần và chưa đánh giá gadget/deserialization risks.
- Redis ACL chỉ cho service được phép đọc key namespace.
- Encrypt transport; đánh giá encryption-at-rest theo platform.
- Không serialize HttpServletRequest, Authentication, SecurityContext, HTTP response hoặc token client object.
- Không dùng mutable collections chia sẻ giữa threads/requests.

### Cache value example

```json
{
  "schema_version": 2,
  "verified": true,
  "issuer_profile": "main-as",
  "audiences": ["orders-api"],
  "scopes": ["orders:read"],
  "subject_ref": "sub-ref-7d2",
  "client_profile": "orders-bff",
  "expires_at_epoch_seconds": 1956528000,
  "verified_at_epoch_millis": 1956527900000,
  "policy_revision": 12
}
```

Đây là ví dụ minh họa. subject_ref là reference giả lập, không phải raw PII; chỉ lưu nếu cần. verified=true không thay thế kiểm expiry, audience và authorization khi đọc entry.


## 15. Positive TTL: lấy giới hạn nhỏ nhất, không lấy con số dễ nhớ

Positive cache entry nghĩa là AS đã trả active true và RS đã validate metadata cần thiết. TTL không nên được chọn chỉ dựa trên cache hit target.

Một giới hạn an toàn tổng quát:

\[
TTL_{\text{effective}} =
\min(TTL_{\text{configured}},
     T_{\text{exp remaining}},
     T_{\text{revocation freshness}},
     T_{\text{policy freshness}})
\]

Trong đó:

- Configured TTL: maximum do vận hành đặt.
- Exp remaining: thời gian còn lại tới token expiration theo AS contract.
- Revocation freshness: cửa sổ chấp nhận tối đa sau revoke.
- Policy freshness: thời gian metadata/entitlement được phép cũ theo policy.

### Ví dụ

Giả sử:

- Configured max TTL = 30 giây.
- Token còn 8 phút.
- Revocation SLO = 10 giây.
- Policy metadata freshness = 20 giây.

Effective TTL tối đa là 10 giây. Nếu token chỉ còn 4 giây trước exp, TTL tối đa là 4 giây. Không được dùng cache entry sau expiry dù AS introspection trước đó active true.

### Nếu AS không trả exp?

RFC 7662 không bắt buộc mọi metadata ngoài active phải có trong mọi response. Nếu RS cần expiration để quyết định, AS contract phải cung cấp field đáng tin. Nếu không có exp nhưng vẫn có policy cho phép introspection, positive TTL phải được chặn bởi một hard maximum ngắn và revoke SLO đã phê duyệt; nếu không thể chứng minh validity window, không cache positive verdict hoặc không accept profile đó.

## 16. Expiration, clock skew và boundary conditions

Token expiration và cache TTL là hai mốc khác nhau. Cache không được gia hạn token.

### Quy tắc

- Đọc exp theo unit/format contract; RFC 7662 thường biểu diễn NumericDate dạng epoch seconds.
- Không nhầm seconds với milliseconds.
- Dùng clock có đồng bộ và có policy skew rõ.
- Tính remaining TTL từ trusted clock và verified exp.
- Nếu remaining TTL ≤ 0, không cache/không accept.
- Có thể trừ safety margin cho clock skew/network delay.
- Không cộng skew margin để kéo dài beyond expiration.
- TTL tính ở lúc write; cache read vẫn kiểm expiry.
- Không reset TTL khi promote L2 sang L1.
- Kiểm biên exp−1s, exp đúng thời điểm, exp+1s.

### Ví dụ pseudocode

```java
Duration effectiveTtl(
        Instant now,
        Instant tokenExpiresAt,
        Duration configuredMax,
        Duration revokeBudget,
        Duration policyFreshness,
        Duration safetyMargin) {

    Duration untilExpiry =
        Duration.between(now, tokenExpiresAt).minus(safetyMargin);

    return Stream.of(
            configuredMax,
            untilExpiry,
            revokeBudget,
            policyFreshness
        )
        .min(Duration::compareTo)
        .filter(ttl -> !ttl.isNegative() && !ttl.isZero())
        .orElse(Duration.ZERO);
}
```

Đây là pseudocode. Production code cần xử lý overflow, null/missing exp, trusted clock, monotonic duration và policy-specific leeway. Duration.ZERO có nghĩa không lưu entry, không phải một TTL cache hợp lệ.

## 17. Revocation freshness: TTL là cửa sổ stale tối đa

Nếu RS cache active true trong 30 giây, token bị revoke ngay sau cache fill có thể còn được chấp nhận trong gần 30 giây (cộng thêm propagation/processing nếu hệ thống khác cũng cache).

### Định nghĩa

\[
L_{\text{revoke}} =
t_{\text{last RS deny}} - t_{\text{AS revoke effective}}
\]

Cần đo maximum/percentile theo RS, region và resource profile; không chỉ average.

### Hai mô hình

**TTL-only:**

- RS không nhận revoke events.
- Mọi positive cache entry hết hạn trong giới hạn revoke SLO.
- Đơn giản, nhưng AS QPS cao hơn và revoke không tức thời.

**Event invalidation + TTL ceiling:**

- AS phát event đã authenticate tới RS/cache invalidation channel.
- RS xóa entry khi event đến.
- TTL vẫn là hard ceiling khi event bị mất/lag.
- Cần ordering, replay protection, idempotency, retry và reconciliation.

### Không tuyên bố immediate revocation nếu

- RS local caches không nhận invalidation.
- Gateway/mesh có cache riêng.
- Multi-region propagation không có upper bound.
- Cache stale-on-error cho phép tiếp tục dùng entry quá TTL.
- Delayed active response có thể ghi đè tombstone revoke.

## 18. Invalidation event và race condition

Một event revoke có thể tới trước hoặc sau một introspection response đang bay trên mạng.

### Race minh họa

```mermaid
sequenceDiagram
    participant RS as Resource Server
    participant AS as Authorization Server
    participant EVT as Revocation Event Bus
    RS->>AS: Introspect token T
    AS-->>RS: active=true (delayed)
    AS->>EVT: Revoke token T, version 8
    EVT-->>RS: Revocation version 8
    Note over RS: Cache tombstone version 8
    RS->>RS: Delayed active response arrives
    Note over RS: Must not overwrite newer revoke version
```

### Fencing/version strategy

- AS gắn version/sequence/revocation timestamp cho token/family hoặc event stream nếu implementation hỗ trợ.
- RS lưu tombstone/revocation version có thời hạn phù hợp.
- Khi active response về, chỉ ghi nếu không cũ hơn version đã thấy.
- Invalidation event authenticated, integrity-protected và replay-safe.
- Event consumer idempotent.
- Có reconciliation để phát hiện event gap.
- TTL hard ceiling vẫn áp dụng nếu event bus outage.

Nếu AS không cung cấp monotonic version hoặc ordering guarantee, cần một cơ chế tương đương được thiết kế rõ. Không tự tạo timestamp local để giả định thứ tự toàn hệ thống.

## 19. Negative caching: chỉ cache kết quả inactive đã xác minh

Negative cache có thể giảm AS load khi token không tồn tại hoặc đã revoke bị gửi lặp lại. Nhưng nó cần chính sách riêng.

### Có thể cache

- AS trả HTTP 200 với JSON hợp lệ và active false.
- RS xác minh response thuộc đúng AS profile/caller.
- Negative TTL ngắn và bounded.
- Key context giống positive cache.
- AS contract đảm bảo inactive result không chuyển active trong khoảng TTL hoặc chấp nhận false-negative window.

### Không được cache như inactive

- Connect/read timeout.
- DNS/TLS failure.
- AS HTTP 401 do RS credential.
- AS HTTP 429/5xx.
- Malformed JSON/schema.
- Circuit breaker open.
- Cache backend error.
- Unknown issuer/profile.

Các trường hợp này là **unknown/dependency error**, không phải token inactive.

### Rủi ro negative TTL

Token mới vừa được phát có thể chưa đồng bộ tới AS replica; một inactive response từ replica lag có thể tạo false negative. Negative TTL dài làm token active bị từ chối lâu hơn. Mặc định có thể không negative-cache, hoặc chỉ dùng TTL rất ngắn sau khi đánh giá consistency.

## 20. Unknown state: không được biến thành positive hoặc negative cache

Ba outcome cần tách:

| Outcome | Có verified verdict? | Cache? | Authentication |
|---|---|---|---|
| active true, schema/policy valid | Có | Positive TTL bounded | Có thể tạo principal |
| active false, response hợp lệ | Có | Optional short negative TTL | Reject token |
| timeout/5xx/401 caller/protocol error | Không | Không | No principal on cache miss |

Không làm:

- Timeout → cache inactive.
- Timeout → cache active để “giữ availability”.
- AS 401 → invalid user token.
- AS 503 → skip introspection.
- Malformed response → trust fields parse được một phần.
- Circuit open → return anonymous principal nhưng permit protected route.

### Cache hit khi AS unknown

Một positive entry đã xác minh có thể được dùng khi AS down **chỉ trong TTL/freshness policy đã duyệt**. Đây là quyết định availability/security trade-off được xác định trước. Không được kéo dài TTL hoặc stale-while-error ngoài hard ceiling khi AS unavailable.

## 21. TTL jitter và cache stampede

Nhiều entries cùng được tạo trong một đợt hoặc có TTL giống nhau có thể hết hạn cùng lúc, làm AS nhận burst introspection.

### TTL jitter

Có thể giảm TTL ngẫu nhiên trong một khoảng nhỏ, ví dụ:

```text
base_ttl = min(configured_max, exp_remaining, revoke_budget)
effective_ttl = base_ttl * random(0.80, 1.00)
```

Jitter ở đây **chỉ rút ngắn TTL**, không cộng thêm thời gian vượt freshness ceiling. Không randomize theo cách làm entry tồn tại lâu hơn max.

### Singleflight/request coalescing

Nhiều request đồng thời cùng miss một key có thể chờ chung một introspection request:

- Key phải là HMAC fingerprint + trust context.
- Chỉ một leader gọi AS cho một key trong một process/coordination scope.
- Followers chờ có deadline.
- Kết quả được publish sau strict validation.
- Leader failure không tạo cached success.
- Follower timeout không dùng stale entry ngoài TTL.
- Giới hạn số in-flight keys và waiters.
- Không giữ lock lâu trong khi gọi AS nếu có thể dùng async coordination.
- Distributed lock cần lease/fencing và failure recovery; không giả định Redis lock đơn giản luôn an toàn.

### Khi singleflight không đủ

Singleflight local chỉ coalesce trong một JVM. Nếu nhiều pods cùng miss, mỗi pod vẫn gọi AS. Có thể dùng distributed request coalescing, nhưng độ phức tạp lock/lease có thể lớn hơn lợi ích; đôi khi AS capacity/rate limit và short TTL jitter là lựa chọn tốt hơn.

## 22. Cache refresh-ahead và stale-while-revalidate

Refresh-ahead có thể lấy introspection mới trước khi entry hết hạn để giảm request latency. Nhưng phải giữ validity boundary.

### Refresh-ahead

- Chỉ refresh entry active trước expiry khi có traffic/priority rõ.
- Background refresh có concurrency/rate limits.
- Entry cũ chỉ dùng tới original hard expiry.
- Response mới phải qua cùng strict validation.
- Revoke event/tombstone thắng delayed active refresh.
- Không tạo token metadata nếu request không còn hợp lệ theo exp.
- Không refresh mọi key đồng loạt sau restart.

### Stale-while-revalidate

Cho phép dùng entry cũ trong khi AS unavailable hoặc refresh chậm có thể cải thiện availability, nhưng với revocation-sensitive access token nó kéo dài cửa sổ chấp nhận revoked credential.

Chỉ cân nhắc nếu security owner chấp nhận **một stale window được định lượng**, có max-stale tuyệt đối, risk-class restriction, alert và audit. Không dùng stale-while-error vô hạn. Với admin/financial/high-risk operations, nên fail closed khi hết freshness deadline.

## 23. Cache eviction và memory sizing

Cache phải bounded. Nếu không, token spray hoặc unique-token workload có thể làm RS heap/Redis memory tăng không giới hạn.

### Ước lượng entry count

Một mô hình đơn giản:

\[
N \approx \lambda_{\text{unique token}} \times TTL_{\text{effective}}
\]

Nếu có 300 unique tokens/s và TTL trung bình 10 giây, steady-state khoảng 3.000 entries, trước khi cộng burst/headroom. Đây là ước lượng; token issue/reuse và eviction distribution thực tế khác nhau.

### Ước lượng memory

\[
M \approx N \times (S_{\text{key}} + S_{\text{value}} + S_{\text{overhead}})
\]

- Tính cả object headers, hash table/Redis metadata, allocator fragmentation, replication và serialization.
- Dùng representative scope/audience/claim sizes.
- Đo heap retained và Redis memory thực; không chỉ đo JSON bytes.
- Dành headroom cho burst, deployment overlap và replica.
- Đặt maximum entries/bytes và eviction policy.
- Theo dõi evictions, rejected writes, OOM, GC pause và hit ratio.

### LRU hay LFU?

- LRU phù hợp nếu recent reuse quan trọng.
- LFU có lợi khi hot tokens lặp lại ổn định.
- TTL expiry vẫn là security boundary; eviction policy không thay TTL.
- Eviction sớm chỉ làm tăng AS calls, không được làm thay đổi authorization.
- Đừng cache negative/high-cardinality random tokens lâu đến mức attacker chiếm cache.

## 24. Cache stampede, token spray và admission control

Một attacker có thể gửi nhiều opaque strings khác nhau để ép RS introspect AS cho mỗi request. Cache không giúp nếu mọi key đều unique.

### Controls

- Request rate limits trước introspection.
- Max token length và strict Bearer parsing.
- Per-RS/per-client AS quotas.
- Bounded in-flight introspection concurrency.
- Circuit breaker/bulkhead và short overall deadline.
- Cache only after verified response.
- Negative cache short only for verified inactive, nếu policy cho phép.
- Không tạo cache entry cho timeout/unknown.
- Admission control cho low-trust/anonymous sources.
- AS-side rate limiting và anomaly detection.
- Không log raw token khi phát hiện token spray.

### Phân biệt token spray với traffic bình thường

Dùng bounded metrics như invalid-token outcome rate, unique fingerprint count trong restricted telemetry nếu được duyệt, request rate theo client/network class và AS attempts/s. Không dùng raw token hoặc fingerprint làm Prometheus label.


## 25. Cache outage: phân biệt read failure và write failure

Cache backend có thể lỗi theo nhiều cách. Không nên có một catch-all fallback giống nhau cho mọi tình huống.

| Tình huống | Xử lý có thể chấp nhận | Điều không được làm |
|---|---|---|
| Cache read timeout | Gọi AS trực tiếp nếu còn authn budget và AS bulkhead cho phép | Chờ vô hạn hoặc tự tạo active |
| Cache connection refused | AS direct fallback có rate limit; nếu AS lỗi thì no principal | Bypass AS validation |
| Cache write failure sau AS active response hợp lệ | Có thể dùng kết quả vừa xác minh cho request hiện tại; không cache | Biến write failure thành token invalid |
| Cache read trả entry expired | Bỏ entry, introspect lại | Dùng stale entry |
| Cache deserialize/schema error | Evict/quarantine entry, revalidate với AS | Tin một phần field parse được |
| Cache cluster partition | Theo policy từng region; direct AS có budget hoặc fail closed | Dùng stale beyond ceiling |
| Cache credentials/TLS error | Alert/security incident; fallback có kiểm soát | Tắt TLS/ACL để tiếp tục |

### Hai câu hỏi khác nhau

1. **Cache có sẵn không?** Đây là availability của cache backend.
2. **Có verified token state không?** Đây là authentication decision.

Cache down không làm token tự invalid, nhưng cũng không làm token tự active. Nếu không lấy được cache entry và không gọi được AS, state là unknown và RS không tạo principal.

## 26. AS outage khi cache hit và cache miss

Một positive cache hit đã xác minh có thể cho phép tiếp tục trong thời hạn freshness được phê duyệt. Cache miss cần AS để biết trạng thái.

| AS state | Cache state | Kết quả |
|---|---|---|
| Healthy | Fresh verified positive | Dùng cache, tiếp tục resource checks |
| Healthy | Miss | Introspect, validate, cache bounded result |
| Healthy | Expired | Re-introspect |
| Down | Fresh positive within policy | Có thể dùng theo approved availability policy |
| Down | Miss | Unknown, fail closed |
| Down | Expired positive | Không dùng stale |
| Down | Verified inactive negative | Reject theo negative-cache policy |
| Down | Unknown/error record | Không dùng như verdict |

### Không kéo dài cache khi outage

Một anti-pattern là khi AS down, tăng TTL tạm thời hoặc bỏ qua expiry để duy trì availability. Cách này làm revoke SLO biến mất đúng lúc hệ thống ít khả năng kiểm soát nhất.

Nếu business yêu cầu một degraded mode, phải xác định trước:
- Resource/action nào được phép.
- Max stale age tuyệt đối.
- Những scopes/tenants/clients nào được áp dụng.
- Ai phê duyệt và audit.
- Cách disable tự động khi vượt deadline.
- Security owner chấp nhận risk nào.

Mặc định cho protected API là **fail closed khi cache miss/expired và AS không thể xác minh**.

## 27. Multi-Resource Server: cache không được chia nhầm trust boundary

Một token có thể được dùng bởi nhiều RS nếu AS cấp multi-audience token, nhưng không được giả định metadata/authorization context giống nhau.

### Ví dụ

- Orders RS introspection client có thể được phép xem metadata A.
- Billing RS introspection client có thể nhận metadata B.
- AS policy có thể filter claims theo caller/resource.
- Orders token không mặc nhiên dùng được ở Billing.
- Cùng token string trong hai AS namespaces không có cùng meaning.

### Cache isolation

- Namespace theo AS/issuer profile.
- Namespace theo introspection client/RS profile nếu AS response phụ thuộc caller.
- Gắn resource/audience context khi metadata hoặc decision phụ thuộc resource.
- Không share cache entry giữa environments (dev/staging/prod).
- Không share giữa tenants nếu AS policy tách token state/metadata.
- Không để service account của RS A đọc cache namespace RS B nếu không có approval.
- Cache key/value schema có version.

**Một global Redis cluster vẫn có thể chứa nhiều namespace**, nhưng access control, key prefix, ACL và serializer phải enforce isolation. Cluster chung không có nghĩa trust chung.

## 28. Multi-tenant: tách token metadata và tenant authorization

Một token có thể đại diện user thuộc nhiều tenants hoặc client của một tenant. Tenant context phải được xác minh theo contract.

### Hai kiểu

**Tenant-specific audience/resource:**
- Token audience/resource chỉ rõ API hoặc tenant-specific resource.
- Cache key/validation context phải giữ đúng resource.
- Token của tenant A không dùng tại tenant B.

**Shared API audience + tenant membership:**
- Token audience chung cho API.
- Tenant membership/entitlement được kiểm từ metadata AS hoặc authoritative domain source.
- Có thể phải re-check membership mỗi request hoặc dùng một cache domain riêng với freshness SLO.
- Token introspection cache không thay membership cache.

### Không làm

- Lấy tenant từ URL/header và coi nó là token tenant.
- Cache một principal theo subject rồi dùng cho mọi tenant.
- Cache boolean allowed cho tenant A rồi reuse ở tenant B.
- Bỏ tenant khỏi key khi AS introspection result caller/tenant-specific.
- Đưa raw tenant ID cardinality cao vào metric labels.

### Test bắt buộc

Dùng cùng token T_A:
- Request tenant A + đúng ACL: allow nếu mọi policy đạt.
- Request tenant B: deny.
- Cache hit tại tenant A không thay đổi kết quả tại tenant B.
- Tenant membership revoke được enforce trong freshness SLO.
- Cache invalidation của tenant A không xóa/ghi đè metadata tenant khác sai cách.

## 29. Multi-region: latency thấp không đồng nghĩa consistency tốt

Distributed cache toàn cầu có thể tăng latency và có replication lag. Local cache từng region giảm round-trip nhưng làm invalidation khó hơn.

### Các lựa chọn

| Topology | Ưu điểm | Rủi ro |
|---|---|---|
| Một cache region trung tâm | Một nơi quản lý state | Cross-region latency/availability |
| Cache độc lập mỗi region | Low latency, fault isolation | Revoke event fan-out và state divergence |
| Global distributed cache | Chia sẻ keyspace | Replication consistency/partition complexity |
| Regional L1 + regional L2 | Local latency, bounded blast radius | Cần invalidation/versioning từng region |

### Cần quyết định

- AS revoke event được publish ở đâu?
- Event đến mọi region trong bao lâu?
- Region partition thì TTL hard ceiling nào áp dụng?
- Cache failover có thể đọc replica stale không?
- Clock skew giữa regions được đo thế nào?
- Có một token family/version sequence toàn cục không?
- Revoke SLO đo ở từng region hay aggregate?
- Khi region mất kết nối, high-risk routes có fail closed không?

Không giả định Redis replication hoặc pub/sub mang lại global linearizability. Đọc tài liệu consistency/HA của engine cụ thể và test failover thật.

## 30. Spring Security: đặt cache ở đâu?

Trong Spring Security Resource Server, opaque-token validation được tích hợp qua OpaqueTokenIntrospector. Có thể bọc introspector gốc bằng decorator/cache adapter, hoặc dùng implementation do ứng dụng quản lý.

### Flow gợi ý

```mermaid
flowchart TD
    FILTER["BearerTokenAuthenticationFilter"] --> INTROSPECTOR["Caching OpaqueTokenIntrospector"]
    INTROSPECTOR --> KEY["Build context-bound HMAC key"]
    KEY --> CACHE{"Cache lookup"}
    CACHE -- "fresh hit" --> PRINCIPAL["Rebuild immutable principal"]
    CACHE -- "miss" --> DELEGATE["Delegate to trusted AS introspector"]
    DELEGATE --> VALIDATE["Strict response and resource validation"]
    VALIDATE --> SNAPSHOT["Minimal immutable cache DTO"]
    SNAPSHOT --> STORE["Bounded TTL cache"]
    STORE --> PRINCIPAL
    PRINCIPAL --> AUTHZ["Spring authorization + domain ACL"]
```

### Những điểm cần giữ

- Cache ở tầng introspection, trước khi tạo Authentication/principal cho request.
- Không cache SecurityContext, servlet request hoặc mutable Authentication object dùng chung.
- Decorator gọi delegate khi miss và chỉ cache sau strict validation.
- Inactive token exception không được bắt chung với dependency exceptions.
- Cache key được tạo từ token HMAC và trust context.
- Cache value là immutable DTO/allowlisted attributes, không raw token.
- Authorities được map nhất quán và policy version được kiểm.
- Domain authorization vẫn chạy theo request/object context.

### Spring API/version caveat

Tên class, constructor, default HTTP client và DSL thay đổi theo Spring Security version. Xác minh API thật trong version của ứng dụng. Không giả định framework tự cung cấp distributed cache với đúng TTL/revocation semantics cho mọi deployment.

## 31. Pseudocode cho Caching OpaqueTokenIntrospector

Ví dụ minh họa decorator local-cache. Đây là **pseudocode**, cần hoàn thiện concurrency, TTL, metrics, exception mapping, immutable principal và cache backend theo ứng dụng.

```java
final class CachingOpaqueTokenIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final Cache<CacheKey, CachedMetadata> cache;
    private final CacheKeyFactory keyFactory;
    private final Clock clock;

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        CacheKey key = keyFactory.from(token);

        CachedMetadata cached = cache.getIfPresent(key);
        if (cached != null && cached.isFresh(clock.instant())) {
            return cached.toPrincipal();
        }

        OAuth2AuthenticatedPrincipal principal =
            delegate.introspect(token);

        ValidatedMetadata metadata =
            validateAndSnapshot(principal, clock.instant());

        Duration ttl = calculateEffectiveTtl(metadata);
        if (!ttl.isZero() && !ttl.isNegative()) {
            cache.put(key, CachedMetadata.from(metadata, ttl));
        }

        return principal;
    }
}
```

### Những gì pseudocode chưa giải quyết

- Spring exception types cho inactive vs AS dependency errors theo version.
- Singleflight cho concurrent misses.
- Cache key HMAC secret/version rotation.
- Multi-tenant/resource context.
- Atomic revoke tombstone/fencing.
- L1/L2 remaining TTL.
- Distributed serialization/schema.
- Cache read/write failure policy.
- Metrics/tracing redaction.
- Sender proof per request.

Không copy pseudocode vào production mà bỏ qua các mục này. Đặc biệt không bắt exception tổng quát rồi trả principal giả.

## 32. Cache key factory: pseudocode

```java
CacheKey from(String rawToken) {
    byte[] fingerprint = hmacSha256(cacheKeySecret, rawToken);

    return new CacheKey(
        schemaVersion,
        asProfileId,
        introspectionClientProfile,
        resourceContext,
        keyVersion,
        base64UrlNoPadding(fingerprint)
    );
}
```

- HMAC secret lấy từ secret manager/KMS.
- rawToken chỉ tồn tại tạm trong memory để gửi AS/tạo HMAC; không log.
- Fingerprint không lưu ở metric labels.
- Key prefix có version để rotation/migration.
- resourceContext là server-side configured value, không trực tiếp lấy untrusted header.
- Nếu response/decision phụ thuộc tenant/policy, thêm context tương ứng hoặc tách domain authorization cache.
- Không dùng raw subject làm key thay token fingerprint.

## 33. Invalidation integration trong Spring application

Nếu AS có revocation events, ứng dụng cần adapter xử lý event và invalidation.

### Event contract cần xác định

- Issuer/AS profile.
- Token reference hoặc keyed fingerprint có thể map tới cache key.
- Token family/session reference nếu revoke theo family.
- Event ID, version/sequence, effective time.
- Integrity/authentication của producer.
- Replay protection và idempotency.
- Ordering guarantee/partition key.
- Retry/dead-letter/reconciliation.
- Event retention và consumer lag SLO.

### Cẩn trọng với raw token trong event

Không đưa raw bearer token vào event bus nếu không cần. Có thể dùng AS internal token reference hoặc một keyed fingerprint contract được bảo vệ. RS phải biết cách map reference tới cache key mà không biến event bus thành credential distribution channel.

### Nếu không có event support

TTL-only vẫn có thể dùng nếu revoke SLO cho phép. Nếu SLO yêu cầu nhanh hơn hard TTL khả thi, cần thay đổi AS/RS architecture hoặc bỏ positive cache ở route đó.


## 34. Observability: đo cache và AS cùng một lúc

Chỉ nhìn API latency hoặc cache hit ratio không đủ. Cần thấy toàn bộ đường xác thực:

| Metric | Ý nghĩa | Label bounded gợi ý |
|---|---|---|
| Introspection cache requests | Tổng cache lookups | RS profile, cache tier |
| Cache hits | Entry fresh được dùng | RS profile, tier |
| Cache misses | Cần AS revalidation | RS profile, AS profile |
| Cache expired | Entry tồn tại nhưng quá TTL/exp | RS profile |
| Cache evictions | Entry bị loại trước expiry | Cache tier, reason |
| Cache read/write errors | Backend availability | Cache tier, error class |
| Introspection remote attempts | AS calls thực tế, gồm retry | RS profile, AS profile, outcome |
| Logical token checks | Kết quả cuối mỗi validation | active/inactive/unknown |
| Introspection duration | Latency outbound tới AS | AS profile, outcome |
| Cache lookup duration | Latency local/distributed | Tier |
| Effective TTL | TTL thực tế khi insert | TTL bucket, không token ID |
| Revoke-to-deny lag | Freshness thực tế | RS/region bounded profile |
| Singleflight waiters | Coalescing pressure | RS profile |
| In-flight introspection | Concurrency AS calls | AS profile |
| Cache memory/entries | Capacity và growth | Cache tier |
| Circuit/bulkhead state | Failure containment | AS profile |

### Tách logical checks và remote attempts

Một logical check có thể tạo nhiều remote attempts do retry. Cache hit không tạo remote attempt. Dashboard cần hai mẫu số riêng:

- Remote attempt error ratio = remote failed attempts / remote attempts.
- Logical unknown ratio = final unknown checks / logical checks.
- User-facing valid-request availability = valid test requests served / valid requests offered.

Không dùng remote timeout count bằng 0 để kết luận AS healthy nếu circuit open và không có calls.

### Metric names minh họa

```promql
sum by (rs, as_profile) (
  rate(oauth_introspection_remote_attempts_total[5m])
)

sum by (rs, cache_tier) (
  rate(oauth_introspection_cache_requests_total{result="hit"}[5m])
)

histogram_quantile(
  0.95,
  sum by (le, rs, as_profile) (
    rate(oauth_introspection_duration_seconds_bucket[5m])
  )
)
```

Tên metric là custom examples, không khẳng định Spring Security tự phát ra. Histogram query chỉ hoạt động khi instrument/export buckets đúng. Không tạo label từ token, fingerprint, subject, email, request ID hoặc tenant cardinality cao.

## 35. Capacity planning: tính AS QPS từ cache miss

API RPS không bằng AS introspection RPS. Ước lượng ban đầu:

\[
\lambda_{AS} \approx
\lambda_{API} \times k \times (1-H) \times A
\]

Trong đó:

- \(\lambda_{API}\): protected API requests mỗi giây.
- \(k\): logical token checks trung bình mỗi request.
- \(H\): verified introspection cache hit ratio.
- \(A\): remote attempts trung bình trên một cache miss, bao gồm retry.

### Ví dụ

Giả sử:

- 2.000 protected API requests/s.
- 1,0 token check/request.
- Cache hit ratio 92%.
- Retry amplification 1,1 attempts/miss.

\[
2.000 \times 1,0 \times 0,08 \times 1,1 = 176
\]

AS nhận khoảng 176 remote attempts/s trong steady-state profile này. Đây chỉ là ước lượng; cold cache, unique tokens, expiry bursts, multiple RS và retries có thể làm tải cao hơn.

### Capacity cần tính

- AS token lookup QPS và database/index latency.
- Cache read/write QPS và p95/p99.
- Cache memory theo entry size và active unique-token count.
- RS HTTP connection pool, pending acquire và in-flight attempts.
- Network RTT/TLS handshake.
- Singleflight efficiency và duplicate misses across pods.
- Retry amplification và rate limits.
- Multi-region replication/invalidation traffic.
- Rolling deployment/cold-start burst.
- Headroom khi một RS/region failover sang phần còn lại.

**Không tăng positive TTL vượt revoke SLO để giảm AS QPS.** Hãy scale AS, tối ưu lookup/index, cải thiện cache topology, giới hạn retries và điều chỉnh workload.

## 36. Đo hiệu quả cache: hit ratio không phải mục tiêu duy nhất

Cache hit ratio cao có thể giảm latency nhưng làm revoke freshness xấu nếu TTL dài. Hit ratio thấp có thể đúng với workload token unique hoặc yêu cầu freshness cao.

### Cần đo đồng thời

- Hit ratio theo token reuse profile và cache tier.
- AS remote attempts/s và AS p95/p99.
- End-to-end authentication latency.
- Cache memory/evictions.
- Revocation-to-deny max lag.
- Valid request availability khi AS outage.
- Unknown outcomes và cache errors.
- Unauthorized success/side effects.
- Cross-tenant/resource isolation.
- Cost per verified request.

### Ví dụ so sánh

| Cấu hình | Hit ratio | API auth p95 | AS attempts/s | Revoke-to-deny | Kết luận |
|---|---:|---:|---:|---:|---|
| A: no-cache | 0% | 55 ms | 2.000 | Theo AS propagation | Freshness cao hơn, AS tải lớn |
| B: local TTL 5s | 80% | 14 ms | 400 | Tối đa khoảng TTL + propagation | Có thể đạt SLO 10s nếu propagation nằm trong budget |
| C: Redis TTL 60s | 95% | 22 ms | 100 | Có thể gần 60s + propagation | Không đạt revoke SLO 10s nếu không có invalidation |
| D: L1+L2 event invalidation | 94% | 8 ms | 120 | Theo event delivery + hard TTL | Phức tạp; cần chứng minh event reliability |

Các số giả định để minh họa trade-off, không phải benchmark. Không chọn C chỉ vì hit ratio cao nhất nếu security freshness yêu cầu 10 giây.

## 37. Test matrix cho cache correctness

| # | Scenario | Expected |
|---:|---|---|
| 1 | Fresh positive cache hit | No AS call, resource checks vẫn chạy |
| 2 | Cold miss + AS active true | Strict validation, bounded positive entry |
| 3 | AS active false | Deny, optional short negative entry |
| 4 | AS timeout + miss | Unknown, no principal, no cache |
| 5 | AS HTTP 401 caller credential | Caller/config error, no negative cache |
| 6 | AS HTTP 429 | Rate-limited unknown, bounded retry policy |
| 7 | AS HTTP 5xx | Unknown, no principal on miss |
| 8 | Malformed JSON | Protocol error, no cache |
| 9 | Active response missing required audience | Deny, no positive cache |
| 10 | Exp exactly now | Expired, no cache |
| 11 | Exp remaining shorter than configured TTL | TTL capped to remaining expiry |
| 12 | Clock skew at expiry boundary | Safety margin enforced |
| 13 | TTL-only revoke | Deny within configured freshness ceiling |
| 14 | Revoke event invalidates L1 and L2 | No later cache hit |
| 15 | Event arrives before delayed active response | Stale response cannot overwrite tombstone |
| 16 | Duplicate revoke event | Idempotent invalidation |
| 17 | Event gap/consumer lag | Alert/reconcile; TTL ceiling remains |
| 18 | Cache read timeout | AS direct fallback only within budget |
| 19 | Cache write failure after active AS result | Current verified request can proceed by policy; no cache |
| 20 | Cache deserialize error | Evict/revalidate, never partial trust |
| 21 | Redis outage + fresh local L1 | Use only within approved L1 TTL |
| 22 | Redis outage + L1 miss | AS direct fallback or fail closed |
| 23 | AS outage + fresh verified cache | Use within hard TTL if policy permits |
| 24 | AS outage + expired cache | Fail closed |
| 25 | L2 hit promoted to L1 | Preserve remaining TTL; do not reset |
| 26 | L1 invalidation event lost | Hard TTL still bounds stale state |
| 27 | Same token, two AS profiles | Separate keys |
| 28 | Same token, two RS client identities | Separate unless contract explicitly equivalent |
| 29 | Same token, two audiences | Correct resource context enforced |
| 30 | Same token, tenant A then tenant B | Deny B if not authorized |
| 31 | Singleflight same key, 100 callers | Remote calls bounded; followers deadline-bound |
| 32 | Singleflight leader fails | No fabricated success |
| 33 | High-cardinality random tokens | Memory/in-flight/AS calls bounded |
| 34 | Cache eviction before TTL | Re-introspect, no authorization change |
| 35 | HMAC key rotation | No cross-version collision/trust confusion |
| 36 | Cache schema rolling upgrade | Unknown schema rejected/revalidated |
| 37 | DPoP proof replay with cache hit | Deny replay |
| 38 | mTLS certificate mismatch with cache hit | Deny sender binding |
| 39 | Tenant membership revoked while token cache hit | Domain freshness policy denies |
| 40 | Metrics/logs during token spray | No raw token/fingerprint label or log |

### Test assertion quan trọng

- Không chỉ kiểm status code; kiểm principal, authority, AS call count và business side effects.
- Cache hit không được bỏ qua method security, tenant ACL hoặc sender proof.
- Cache outage không được tạo active principal.
- Expected inactive không bị đếm nhầm là timeout.
- Timeout không bị cache như inactive.
- Revocation race phải có test concurrency, không chỉ test tuần tự.

## 38. Load, soak và chaos tests cho cache

### Load profiles

1. Warm cache, hot-token reuse.
2. Cold cache, unique tokens.
3. Mixed hot/cold theo distribution thực.
4. Token expiry burst.
5. Rolling restart làm L1 cold.
6. Cache cluster failover.
7. AS slow/timeout/429/5xx.
8. Revocation event burst.
9. Multi-RS aggregate traffic.
10. High-cardinality invalid token spray trong test environment được phép.

### Soak

- Cache memory/entry count có bounded không?
- Eviction có ổn định hay tăng liên tục?
- Redis connection pool có leak/pending growth không?
- Local cache có gây GC pause không?
- Invalidation consumer lag có tích lũy không?
- HMAC key rotation/schema deployment có tạo cold burst?
- Revocation-to-deny max lag có giữ SLO?
- AS QPS có ổn định qua nhiều TTL cycles?

### Chaos

- Drop cache network packets.
- Delay invalidation events.
- Restart Redis primary/replica theo test plan.
- Delay AS response.
- Partition một region.
- Reorder/deliver duplicate revocation events.
- Expire HMAC key version trong controlled rotation.
- Inject malformed cache payload.

Không thực hiện chaos/token spray trên production hoặc endpoint ngoài phạm vi cho phép. Dùng synthetic tokens, approved targets và hard stop conditions.

## 39. Decision matrix: chọn cache theo risk profile

| Điều kiện | No-cache | Local | Distributed | Hybrid |
|---|---|---|---|---|
| Revocation SLO rất chặt | **Phù hợp nếu AS đủ capacity** | Chỉ TTL rất ngắn/event đáng tin | Cần invalidation mạnh | Cần invalidation mạnh cả L1/L2 |
| Một RS instance | Có thể | **Thường đơn giản nhất** | Có thể quá mức | Thường không cần |
| Nhiều RS pods | AS QPS cao | Mỗi pod duplicate | **Share entries** | Share + fast L1 |
| Latency rất thấp | Phụ thuộc AS RTT | **Rất tốt** | Cache network hop | **Tốt nhất nếu event ổn định** |
| AS capacity hạn chế | Không phù hợp nếu mọi request | Giảm load per pod | **Giảm duplicate across pods** | Có thể giảm thêm |
| Multi-region | Revalidate qua AS | Local region cache | Cần hiểu replication | Phức tạp nhất |
| Ops maturity thấp | Đơn giản về cache, nhưng AS dependency lớn | **Ít vận hành hơn** | Cluster ops cần kinh nghiệm | Ops phức tạp |
| Cache invalidation không có | Freshness rõ theo AS | TTL hard ceiling | TTL hard ceiling | L1/L2 TTL hard ceiling |

### Cách ra quyết định

1. Chốt revoke-to-deny SLO và risk classes.
2. Đo AS latency/capacity khi không cache.
3. Đo token reuse/hit ratio thực.
4. Tính memory/AS QPS với TTL candidate.
5. Chọn topology nhỏ nhất đáp ứng SLO và capacity.
6. Test outage, invalidation, cross-context và cold start.
7. Chỉ tăng độ phức tạp khi số liệu chứng minh cần thiết.


## 40. Anti-pattern khi chọn và vận hành cache

| Anti-pattern | Hậu quả | Cách sửa |
|---|---|---|
| Chọn TTL chỉ để đạt hit ratio | Revoked token còn được accept | TTL theo exp/revoke/policy freshness |
| Cache raw token làm key | Credential xuất hiện trong Redis tooling/dump | Keyed HMAC fingerprint |
| Key chỉ theo subject | Scope/audience/token khác nhau bị gộp | Key theo token fingerprint + trust context |
| Cache active true vô hạn | Token không bao giờ revalidate | Hard TTL và exp ceiling |
| Timeout cache thành inactive | AS outage gây false negative | Unknown là outcome riêng, không cache |
| Timeout cache thành active | Fail-open authentication | No principal khi cache miss/AS unknown |
| Cache full Authentication/SecurityContext | Mutable state/cross-request leakage | Cache immutable metadata DTO |
| Cache authorization boolean toàn cục | Cross-tenant/object privilege leak | Tách authorization cache và key đầy đủ context |
| Reset TTL khi L2→L1 | Stale window dài hơn policy | Copy remaining TTL |
| Chỉ invalidate Redis, quên L1 | Pod tiếp tục dùng stale positive | Invalidate all tiers + TTL ceiling |
| Pub/sub được coi là durable | Mất event không được phát hiện | Durable stream/reconciliation nếu cần |
| Stale-while-error vô hạn | Revoked token tiếp tục được accept | Max stale absolute hoặc fail closed |
| Negative-cache timeout | AS recovery vẫn deny token | Cache only verified inactive |
| Cache mọi random token | Memory/AS pressure qua token spray | Admission control, bounded cache |
| Dùng plain Base64 token làm key | Có thể decode lại raw credential | HMAC, no reversible encoding |
| Log cache key/fingerprint | Correlation/privacy/cardinality leak | Không log key; bounded metrics |
| Dùng một cache global mọi RS | Cross-issuer/RS metadata confusion | Namespace/ACL/profile isolation |
| Không test cold start | AS burst sau deployment | Cold-cache load tests |
| Bỏ sender proof khi cache hit | DPoP/mTLS binding bypass | Verify proof per request |
| Cache hit bỏ qua tenant ACL | Cross-tenant access | Domain authorization vẫn chạy |

## 41. Case study A — TTL 5 phút làm revoke SLO 15 giây thất bại

**Bối cảnh giả định:** API p95 giảm mạnh sau khi thêm Redis cache với positive TTL 5 phút. Token bị revoke nhưng một RS tiếp tục dùng cached active metadata.

### Vì sao

TTL được chọn theo latency/AS QPS, không dựa trên revoke-to-deny requirement. Invalidation event chưa có hoặc không tới tất cả pods/regions.

### Cách xử lý

1. Đặt hard positive TTL không vượt revoke SLO còn lại sau propagation budget.
2. Nếu cần TTL dài hơn, triển khai authenticated invalidation có delivery/ordering/reconciliation.
3. Giữ TTL hard ceiling ngay cả khi có event.
4. Test revoke trong khi có request và introspection response đang in-flight.
5. Đo max revoke-to-deny ở từng RS/region.
6. Kiểm gateway/mesh/local caches khác ngoài Redis.

**Bài học:** Cache hit ratio và p95 đẹp không chứng minh revocation correctness.

## 42. Case study B — Redis key chứa raw opaque token

**Bối cảnh giả định:** Team dùng raw token làm Redis key vì đơn giản. Trong incident, operator chạy key scan/slowlog/debug dump và token xuất hiện trong output.

### Vì sao

Cache key thường bị lộ qua CLI, diagnostics, monitoring, support screenshots và backup. Opaque token vẫn là bearer credential.

### Cách xử lý

- Thay key derivation bằng HMAC-SHA-256 với dedicated secret.
- Thêm key version prefix.
- Xóa/expire old raw-token keys theo incident/data policy.
- Rotate/revoke token nếu có khả năng credential đã bị đọc.
- Hạn chế Redis ACL/command access và key listing.
- Canary scan Redis diagnostics và logs bằng synthetic token.
- Không log fingerprint như metric label.

**Bài học:** Key cũng là dữ liệu; không giả định cache key luôn bí mật.

## 43. Case study C — Multi-tenant cache collision cho phép dùng nhầm quyền

**Bối cảnh giả định:** Một ứng dụng dùng cache key theo subject בלבד. User có tenant A và B, nhưng authority cache entry từ A được reuse trong B.

### Nguyên nhân

Cache trộn identity, token metadata và tenant authorization. Cùng subject không có nghĩa cùng token, audience, tenant hay policy.

### Cách xử lý

- Dùng token fingerprint + AS/RS/resource context cho introspection metadata.
- Tenant membership/ACL là cache riêng với key/freshness contract riêng.
- Route tenant chỉ là requested context, không là nguồn identity.
- Không reuse boolean allow giữa tenants.
- Test cùng token ở A/B qua cache miss và hit.
- Kiểm DB query/row-level security có tenant predicate.

**Bài học:** Cache isolation là một phần của authorization security.

## 44. Case study D — Cache timeout bị ghi thành inactive

**Bối cảnh giả định:** Adapter bắt mọi exception từ cache/AS rồi lưu negative entry. Khi Redis hoặc AS chập chờn, token active bị từ chối suốt negative TTL.

### Nguyên nhân

Implementation gộp cache backend failure, AS timeout, malformed response và AS active false vào một exception path.

### Cách xử lý

- Tách verified inactive khỏi unknown/dependency errors.
- Chỉ negative-cache HTTP 200 response có active false và schema hợp lệ.
- Không cache cache read/write failure hoặc AS timeout.
- Có bounded AS direct fallback khi cache read lỗi và còn deadline.
- Đo cache_error, AS_error, inactive và unknown riêng.
- Test AS recovery sau outage để token active được xác minh lại.

**Bài học:** Inactive là verdict; timeout là không biết. Hai trạng thái không thể dùng chung.

## 45. Case study E — L1 local cache không nhận revoke event

**Bối cảnh giả định:** Redis L2 được invalidate đúng, nhưng một pod giữ L1 active entry thêm 20 giây. Team nghĩ đã có pub/sub nên revoke là tức thời.

### Nguyên nhân

L1 invalidation subscriber bị disconnect hoặc rolling deployment làm mất event. Không có reconciliation; L1 TTL dài hơn revoke SLO.

### Cách xử lý

- L1 TTL ngắn hơn hard revoke freshness ceiling.
- Event consumer có reconnect/replay/reconciliation.
- Invalidation event idempotent, authenticated và versioned.
- L1 entry không được reset TTL khi refill từ L2.
- Monitor consumer lag/disconnect và stale entry count.
- Test pod partition, restart và missed-event recovery.

**Bài học:** Event invalidation là tối ưu freshness, hard TTL mới là giới hạn cuối khi event thất bại.

## 46. Runbook khi cache hoặc introspection gặp sự cố

### Tình huống A — Cache hit ratio đột ngột giảm

1. Kiểm deployment/restart/cold-start và cache eviction.
2. Kiểm token issuance/reuse distribution.
3. Kiểm key schema/HMAC key version rotation.
4. Kiểm cache TTL/exp boundary và policy revision.
5. Kiểm Redis connectivity, latency, memory và evictions.
6. Kiểm singleflight/coalescing và request concurrency.
7. Kiểm AS attempts/s, pool pending, 429/5xx.
8. Giảm cohort/load nếu AS vượt capacity.
9. Không tăng TTL vượt revoke SLO để che hit ratio.
10. Không bật stale fallback ngoài policy.

### Tình huống B — Revoked token vẫn được chấp nhận

- Xác định revoke effective time và last RS accept/deny time.
- Kiểm L1, L2, gateway, mesh và authorization caches.
- Kiểm event delivery, ordering, consumer lag và tombstone.
- Kiểm delayed active introspection response có reinsert cache không.
- Kiểm TTL có reset khi L2→L1 không.
- Kiểm token family/descendant tokens và multi-region.
- Giữ/giảm rollout; dừng high-risk routes nếu freshness SLO fail.
- Revoke/invalidate theo incident plan.
- Thêm regression test concurrency.
- Chỉ resume khi chứng minh max revoke-to-deny đạt SLO.

### Tình huống C — Redis outage

1. Phân biệt cache read vs write error.
2. Kiểm local L1 entry còn fresh không.
3. Nếu L1 miss, gọi AS direct chỉ khi có budget/bulkhead/quota.
4. Nếu AS không xác minh được, fail closed.
5. Giới hạn direct fallback để tránh AS overload.
6. Không dùng stale entry quá hard TTL.
7. Không tắt Redis ACL/TLS để chữa cháy.
8. Theo dõi AS QPS, circuit, unknown logical checks và valid-request availability.
9. Khôi phục cache cluster và verify schema.
10. Không warm cache bằng raw tokens/log dumps.

### Tình huống D — Cache key/serializer deployment lỗi

- Xác định schema/key version của từng RS release.
- Không deserialize payload không hiểu.
- Evict/quarantine malformed entry.
- Fallback AS direct trong budget hoặc fail closed.
- Không parse một phần rồi tin active/audience.
- Rollback code/config compatible, giữ key versions còn cần.
- Đo cold-start AS QPS và cache miss burst.
- Kiểm HMAC key rotation có làm keyspace thay đổi.
- Canary test cả old/new schema.
- Xác nhận no raw token trong diagnostics.

### Tình huống E — AS outage và positive cache còn hạn

- Dùng entry đã verified chỉ trong approved freshness window.
- Không kéo dài TTL hoặc bật stale-while-error mới.
- Cache miss/expired fail closed.
- High-risk operation có thể yêu cầu revalidation dù entry còn fresh.
- Alert AS dependency và logical unknown outcomes.
- Khi AS hồi phục, revalidate theo controlled rate để tránh thundering herd.
- Không xóa cache toàn bộ cùng lúc nếu sẽ tạo AS burst.
- Xác nhận invalidation events backlog được replay/reconciled.


## 47. Checklist production khi chọn cache

### Security requirements và contract

- [ ] Có revoke-to-deny SLO được security owner phê duyệt.
- [ ] Có max access-token lifetime và exp contract rõ.
- [ ] Biết AS trả những metadata nào; required fields được kiểm.
- [ ] Phân biệt active false với timeout/AS caller 401/429/5xx/malformed.
- [ ] Xác định resource/audience, issuer, client, scope và tenant context.
- [ ] Sender-bound mTLS/DPoP proof vẫn được verify mỗi request nếu dùng.
- [ ] Domain/object authorization không bị thay bằng token cache hit.
- [ ] Cache không được làm authorization decision stale vượt policy.

### Cache architecture

- [ ] Đã so sánh no-cache, local, distributed và hybrid theo số liệu.
- [ ] Chọn cache tier theo topology, latency, AS capacity và ops maturity.
- [ ] Cache chỉ lưu verified metadata tối thiểu.
- [ ] Không lưu raw token trong key/value/logs.
- [ ] Cache key có HMAC fingerprint và AS/RS/resource trust context.
- [ ] HMAC key riêng, versioned, stored in secret manager/KMS.
- [ ] Cache namespace/ACL tách environments, RS profiles và trust domains.
- [ ] Cache value immutable, schema-versioned, bounded và strict-serialized.
- [ ] Cache maximum size/memory/eviction được sizing và monitor.
- [ ] Local/distributed/hybrid TTL không reset khi promote entry.

### TTL, invalidation và failure

- [ ] Positive TTL là min(config max, exp remaining, revoke freshness, policy freshness).
- [ ] Missing/untrusted exp được xử lý theo explicit contract.
- [ ] Clock skew/safety margin được xác định; không kéo dài beyond exp.
- [ ] Negative cache chỉ dùng cho verified inactive và TTL ngắn nếu được duyệt.
- [ ] Timeout/AS error/cache error không cache active hoặc inactive.
- [ ] Unknown state trên cache miss không tạo principal.
- [ ] Revocation event authenticated, idempotent, replay-safe và có ordering/reconciliation.
- [ ] Delayed active response không ghi đè tombstone/version mới.
- [ ] TTL vẫn là hard ceiling khi invalidation channel down.
- [ ] L1 và L2 đều được invalidate; L1 TTL không vượt L2 remaining TTL.
- [ ] Stale-while-error không vượt max-stale được phê duyệt.
- [ ] Cache outage có bounded AS direct fallback hoặc fail closed.
- [ ] Circuit/bulkhead/retry budget bảo vệ AS khỏi fallback storm.

### Hiệu năng và observability

- [ ] Đo cache hit/miss/expired/eviction/read/write errors.
- [ ] Đo logical checks tách remote attempts/retries.
- [ ] Đo AS QPS/p95/p99, cache latency và API authn latency.
- [ ] Đo revoke-to-deny max lag theo RS/region.
- [ ] Đo cache memory, entry count, pool pending và in-flight.
- [ ] Metric labels bounded; không token/fingerprint/sub/email/request ID.
- [ ] Không log cache key/HMAC fingerprint hoặc raw introspection body.
- [ ] Có dashboard/alert cho event lag, circuit open và unknown outcome.
- [ ] Có capacity headroom cho cold start, token spray và multi-RS load.

### Kiểm thử và vận hành

- [ ] Test fresh hit, miss, expiry, inactive và unknown.
- [ ] Test revocation race và L1/L2 invalidation.
- [ ] Test cache backend outage, AS outage và recovery.
- [ ] Test HMAC key rotation/schema rolling upgrade.
- [ ] Test singleflight, stampede, eviction và high-cardinality tokens.
- [ ] Test cross-AS/RS/audience/tenant isolation.
- [ ] Test DPoP/mTLS proof trên cache hit.
- [ ] Test no unauthorized side effects khi AS/cache unknown.
- [ ] Có synthetic token canaries cho logs/traces/metrics.
- [ ] Có runbook, rollback, owner và security release gate.
- [ ] Đã đo cold/warm/soak/spike/chaos trong approved environment.
- [ ] Có bằng chứng cache TTL không phá revoke SLO.

## 48. 30 câu hỏi tự kiểm tra

**1. Vì sao opaque-token introspection thường dùng cache?**

Để giảm remote AS calls, network latency và AS load khi token được dùng lặp lại; cache phải giữ freshness policy.

**2. Cache hit có nghĩa request được phép không?**

Không. Nó chỉ cung cấp metadata token đã xác minh; audience, scope, tenant, sender proof và object ACL vẫn phải kiểm.

**3. Khi nào no-cache là lựa chọn hợp lệ?**

Khi revoke freshness rất chặt, AS đủ capacity/availability và revalidation mỗi request đáng giá hơn latency/throughput.

**4. Local cache có ưu điểm gì?**

Lookup nhanh, không có network hop cache, vận hành đơn giản; đổi lại entries không được share giữa pods và invalidation khó.

**5. Distributed cache có lợi ích gì?**

Nhiều RS instances share entries và invalidation/visibility; đổi lại thêm network dependency, serialization và cluster operations.

**6. Hybrid L1/L2 cần giữ bất biến nào?**

L1 TTL không vượt L2 remaining TTL; cả hai tiers phải invalidated; TTL không reset khi promote.

**7. Cache metadata khác authorization decision cache ra sao?**

Metadata cache giữ kết quả introspection; authorization cache giữ quyết định theo resource/action/tenant/ACL và có freshness contract riêng.

**8. Positive TTL nên được tính thế nào?**

Lấy min của configured max TTL, token exp remaining, revoke-freshness budget và policy-freshness budget.

**9. Nếu token còn 5 phút nhưng revoke SLO 10 giây thì TTL tối đa là bao nhiêu?**

Không quá 10 giây trừ khi có invalidation tin cậy làm freshness nhanh hơn; hard ceiling vẫn phải được định nghĩa.

**10. Nếu AS không trả exp thì sao?**

Yêu cầu contract bổ sung hoặc không cache/không accept profile nếu không chứng minh được validity window; nếu policy cho phép thì dùng hard maximum rất ngắn.

**11. Vì sao không reset TTL khi chuyển L2 sang L1?**

L1 có thể giữ active state lâu hơn remaining freshness của L2, vượt exp/revoke ceiling.

**12. Cache key chỉ theo subject có đúng không?**

Không. Cùng subject có thể có nhiều token, scope, audience, client và expiry khác nhau.

**13. Vì sao HMAC fingerprint tốt hơn raw token key?**

Raw token không xuất hiện trong Redis key diagnostics; HMAC dùng secret riêng giúp chống dictionary từ cache dump, dù fingerprint vẫn pseudonymous.

**14. Base64 token có phải redaction không?**

Không. Base64 là reversible encoding; người đọc có thể decode lại token.

**15. Có nên cache full Authentication hoặc SecurityContext không?**

Không mặc định. Nên cache immutable verified metadata DTO; Authentication/SecurityContext gắn với request context và có thể chứa sensitive state.

**16. active false khác timeout thế nào?**

active false là verdict hợp lệ từ AS; timeout là unknown dependency state. Chỉ inactive có thể được negative-cache theo policy.

**17. Có nên negative-cache AS HTTP 401/429/503 không?**

Không. Đây là caller/dependency/rate-limit errors, không phải verified inactive token.

**18. Khi AS down và cache hit còn fresh thì sao?**

Có thể dùng trong approved TTL/freshness policy; không được stale beyond hard ceiling.

**19. Khi AS down và cache miss thì sao?**

Không có verified state; fail closed, no principal.

**20. Singleflight giải quyết vấn đề gì?**

Gộp concurrent misses cùng key thành một remote introspection call trong coordination scope, giảm stampede.

**21. Singleflight local có coalesce giữa pods không?**

Không. Nó chỉ trong process; cross-pod coordination cần cơ chế khác hoặc chấp nhận duplicate calls.

**22. TTL jitter phải theo hướng nào?**

Có thể rút ngắn TTL để phân tán expiry; không được cộng thời gian vượt max TTL/revoke/exp.

**23. Vì sao event invalidation cần fencing/version?**

Để delayed active introspection response không ghi đè một revoke event mới hơn.

**24. Pub/sub event mất thì hệ thống dựa vào gì?**

TTL hard ceiling, event lag monitoring, durable replay/reconciliation nếu yêu cầu freshness cao.

**25. Cache outage có được bypass AS validation không?**

Không. Có thể gọi AS trực tiếp trong bounded budget; nếu AS không xác minh được thì fail closed.

**26. Vì sao không share global cache giữa mọi RS?**

AS response/caller permissions/resource audience có thể khác; phải namespace và ACL theo trust context.

**27. Tenant membership cache có giống introspection cache không?**

Không. Membership/ACL là domain state thay đổi độc lập với token validity, cần key và freshness riêng.

**28. DPoP proof có được bỏ qua khi introspection cache hit không?**

Không. Proof ràng buộc request hiện tại nên vẫn phải kiểm mỗi request.

**29. Metric nào cần tách riêng?**

Cache hits/misses, logical checks, remote attempts/retries, unknown outcomes, AS latency/errors, revoke lag và cache backend errors.

**30. Điều kiện để chọn cache production là gì?**

Cache topology đạt latency/capacity, key isolation đúng, TTL/invalidation đạt revoke SLO, outage fail closed, không cross-tenant access và tests/observability chứng minh hành vi.

## Ghi nhớ

**Chọn cache cho opaque token là chọn một freshness contract.** No-cache giảm state ở RS nhưng tăng AS QPS/latency; local cache nhanh và đơn giản nhưng mỗi pod giữ state riêng; distributed cache share entries nhưng thêm network/cluster dependency; hybrid L1/L2 nhanh hơn nhưng phức tạp invalidation. Chọn topology nhỏ nhất đáp ứng revoke SLO, capacity, latency và vận hành.

**Cache chỉ lưu kết quả introspection đã xác minh, có context và TTL giới hạn.** Positive TTL không vượt configured maximum, token expiration, revoke freshness và policy freshness. Key phải phân biệt AS/RS/resource/audience/tenant context và dùng HMAC fingerprint thay raw token. Negative cache chỉ dành cho verified inactive; timeout, HTTP 401 caller, 429/5xx, malformed response và cache errors là unknown, không được biến thành active hoặc inactive.

**Cache hit không phải authorization.** RS vẫn kiểm audience, scope, tenant, owner/ACL và sender proof hiện tại. Revocation events cần authentication, ordering, idempotency, replay protection, fencing và reconciliation; TTL vẫn là hard ceiling. Khi cache miss/expired và AS không thể xác minh, fail closed. Đánh giá cache bằng latency, AS attempts, memory, revocation lag và security correctness cùng lúc.

### Tài liệu tham khảo

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): introspection metadata, active state, caller authorization và caching considerations.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer credential handling và token protection.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation endpoint semantics.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700): token audience, replay and OAuth security recommendations.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource/audience restriction.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS-bound tokens.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained proof validation.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): OpaqueTokenIntrospector and resource-server integration.
- [Spring Security — Authorization](https://docs.spring.io/spring-security/reference/servlet/authorization/index.html): request/method authorization.
- [Caffeine Cache](https://github.com/ben-manes/caffeine/wiki): local bounded cache, eviction and expiration.
- [Redis Documentation](https://redis.io/docs/latest/): distributed cache, persistence, ACL, eviction and cluster operations.
- [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/): latency distributions and aggregation.
- [Micrometer — Cache Instrumentation](https://docs.micrometer.io/micrometer/reference/reference/cache.html): cache metrics integration.
- [OWASP Caching](https://cheatsheetseries.owasp.org/cheatsheets/): general application security guidance; apply cache-specific controls in conjunction with OAuth standards.

**Ghi chú kỹ thuật:** Công thức sizing, TTL values, sample cache key, Java pseudocode, metric names và topology trong bài là ví dụ, không phải benchmark/config production đã chạy. Xác minh cache API/serializer, Spring Security version, AS response contract, event consistency, Redis/Caffeine behavior và deployment topology thực tế. Bài hoàn tất **soạn nội dung STEP 4**; chưa thay thế **Content QA chuyên môn STEP 6**.

