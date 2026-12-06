# Chọn cơ chế introspection cho opaque access token

> **Chương:** Thiết kế token security  
> **Bài học:** Chọn cơ chế introspection  
> **Phạm vi:** OAuth 2.0 opaque access token, RFC 7662 Token Introspection, Resource Server (RS), Authorization Server (AS), cache, gateway, push revocation, replicated state, Spring Security và vận hành hệ thống phân tán.
>
> **Mục tiêu:** Chọn được cách RS xác minh opaque token phù hợp với latency, throughput, availability và yêu cầu thu hồi của hệ thống. Biết khi nào gọi introspection đồng bộ, khi nào dùng cache có giới hạn, khi nào cần hybrid hoặc centralized gateway, và vì sao push event/replicated state chỉ an toàn khi có cơ chế xác minh, freshness và reconciliation rõ ràng.

## 1. Bài toán thiết kế: token opaque cần một nguồn xác minh tin cậy

Opaque access token là một credential mà RS không thể tự xác minh bằng cách đọc payload rồi kiểm tra chữ ký như JWT. Token thường là một chuỗi tham chiếu tới state do AS quản lý.

Khi client gửi:

```http
GET /api/orders/123
Authorization: Bearer <opaque-access-token>
```

RS phải có một nguồn tin cậy để biết:
- Token có active không?
- Token thuộc subject/client nào?
- Token được cấp bởi issuer/registration nào?
- Audience/resource có bao gồm API này không?
- Scope/authority nào được cấp?
- Token hết hạn khi nào?
- Grant/session có bị revoke không?
- Sender constraint (nếu có) đã được chứng minh chưa?

RFC 7662 cung cấp giao thức introspection để protected resource hỏi AS. RFC không bắt buộc một kiến trúc duy nhất cho cache, gateway hoặc push distribution. Đây là quyết định thiết kế của hệ thống.

## 2. Introspection không phải chỉ là chọn một HTTP endpoint

Khi nói “chọn cơ chế introspection”, cần chọn cả:
1. **Verification path:** request đi từ RS tới AS trực tiếp, qua gateway, hay đọc verified state đã replicate?
2. **Freshness policy:** một kết quả xác minh được dùng trong bao lâu?
3. **Revocation propagation:** thay đổi trạng thái token đến RS nhanh tới mức nào?
4. **Failure policy:** khi AS/cache/event stream không khả dụng thì request xử lý ra sao?
5. **Trust boundary:** ai được phép hỏi AS, ai được phép ghi cache/state, và downstream có được tin identity assertion không?
6. **Capacity model:** AS chịu bao nhiêu lookups/s, burst và retries?
7. **Operational ownership:** ai vận hành AS, cache, gateway, event bus, keys và alert?

Chọn đúng transport mà sai freshness hoặc trust boundary vẫn tạo ra hệ thống không an toàn.

## 3. Các mô hình phổ biến

<badge color="info">Bốn nhóm kiến trúc chính</badge>

1. **Remote synchronous:** mỗi cache miss/request cần thiết gọi trực tiếp AS introspection.
2. **Local cache + remote fallback:** RS cache verified result với TTL ngắn; miss/expired thì gọi AS.
3. **Centralized gateway introspection:** API gateway thực hiện authentication/introspection rồi truyền identity context đã được bảo vệ tới backend.
4. **Push/replicated state:** AS phát sự kiện token/grant state để RS hoặc một service state đồng bộ; request đọc state local, có pull/reconciliation làm nguồn kiểm chứng.

Có thể kết hợp các mô hình. Ví dụ cache + synchronous fallback là hybrid; push revocation event có thể invalidate cache nhưng vẫn giữ pull introspection khi cache miss.

## 4. Mô hình A: remote synchronous introspection

Luồng cơ bản:

```mermaid
sequenceDiagram
    participant C as Client
    participant R as Resource Server
    participant A as Authorization Server
    C->>R: Bearer opaque token
    R->>A: Authenticated POST /introspect
    A-->>R: active + token metadata
    R->>R: Validate issuer/audience/expiry/scope
    R->>R: Apply tenant and object authorization
    R-->>C: Protected response or deny
```

RS gọi AS cho mỗi request (hoặc mỗi authentication attempt) và dùng response trực tiếp. Nếu không cache, mỗi request cần xác minh mới từ AS.

**Ưu điểm**
- Freshness gần với AS source of truth.
- Revocation có thể có hiệu lực nhanh sau khi AS cập nhật state, tùy consistency của AS.
- Logic token state tập trung.
- Dễ giải thích audit trail: request đã hỏi AS và nhận response nào.

**Chi phí**
- Thêm network latency vào request path.
- AS trở thành runtime dependency của mọi RS.
- AS phải chịu traffic gần bằng protected request volume.
- AS outage có thể làm protected API unavailable.
- Pool, timeout, retry và cross-region latency cần quản lý.

Remote synchronous phù hợp khi revocation nhanh quan trọng, request rate có thể chịu được và AS có availability/capacity đáp ứng.

## 5. Mô hình B: cache kết quả introspection trong RS

RS gọi AS khi cache miss, sau đó giữ projection đã xác minh trong một TTL:

```mermaid
flowchart TD
    A[Bearer token arrives] --> B[Build trusted cache key]
    B --> C{Fresh verified entry?}
    C -->|Yes| D[Use cached projection]
    C -->|No| E[Call AS introspection]
    E --> F{Valid response?}
    F -->|active true| G[Validate profile and store bounded entry]
    F -->|active false| H[Deny token]
    F -->|Dependency failure| I[Unknown state: fail closed]
    G --> D
    D --> J[Scope, tenant and object authorization]
    H --> K[401 token invalid]
    I --> L[502/503/504 by API contract]
    J --> M[Protected response or authorization deny]
```

Cache giúp giảm:
- AS request volume.
- Median/p95/p99 latency sau cache warm-up.
- Tác động của AS latency đối với request path trong freshness window.

Nhưng cache làm giảm freshness. Nếu token bị revoke ngay sau lần introspection thành công, RS có thể tiếp tục chấp nhận projection cũ cho tới khi cache hết hạn hoặc được invalidate.

Vì vậy cache TTL là **security policy**, không chỉ là performance setting.

## 6. Mô hình C: centralized gateway thực hiện introspection

Gateway nhận Bearer token, gọi AS hoặc cache kết quả, sau đó quyết định request có được forward hay không.

Backend có thể nhận:
- Original Bearer token để tự xác minh tiếp.
- A trusted identity assertion/header được gateway ký hoặc bảo vệ bằng mTLS.
- Một token nội bộ có audience riêng cho backend.
- Kết hợp gateway authentication và backend authorization.

**Ưu điểm**
- Tập trung HTTP client, cache, retry và telemetry.
- Backend services ít phải cấu hình AS caller credentials.
- Policy chung có thể được quản trị tại một điểm.
- Giảm số lượng RS trực tiếp gọi AS.

**Rủi ro**
- Gateway thành critical dependency và bottleneck.
- Backend có thể tin header giả nếu gateway không strip client-supplied identity headers.
- Identity assertion có thể bị replay hoặc dùng sai audience.
- Gateway authentication không thay object-level authorization trong backend.
- Một gateway decision có thể không đủ thông tin về tenant/owner/business policy.
- Backend bypass được gateway nếu network policy không chặn.

Gateway phù hợp khi platform có gateway mạnh, trust propagation được thiết kế rõ và backend vẫn kiểm tra authorization theo domain.

## 7. Mô hình D: push/replicated token state

AS có thể phát sự kiện khi token/grant/session được revoke hoặc thay đổi. Một state service/RS consumer nhận sự kiện và cập nhật local state/cache.

Luồng minh họa:

```mermaid
flowchart LR
    A[Authorization Server] --> E[Durable event stream]
    E --> C[Consumer / state projector]
    C --> R1[RS region A state]
    C --> R2[RS region B state]
    R1 --> Q1[Local verification lookup]
    R2 --> Q2[Local verification lookup]
    A --> P[Periodic pull reconciliation]
    P --> C
```

**Ưu điểm**
- Request path có thể local và nhanh.
- Giảm synchronous dependency call tới AS.
- Revocation event có thể invalidate nhiều cache/regions.
- Hữu ích khi request volume cao hoặc AS không thể phục vụ một introspection call cho mỗi request.

**Chi phí/rủi ro**
- Event có thể trễ, mất, duplicate hoặc đến sai thứ tự.
- Consumer có thể lag hoặc offline.
- State local có thể thiếu token mới được cấp.
- Event schema/version và replay cần quản lý.
- Multi-region propagation tạo revocation delay.
- RS cần xác minh provenance, integrity và tenant/issuer context của state.

Push state không tự động tương đương introspection. Chỉ dùng nếu có authoritative event contract, durable delivery, replay, reconciliation, freshness limit và fail-closed behavior khi state quá cũ.

## 8. So sánh nhanh các mô hình

| Tiêu chí | Remote synchronous | RS cache + fallback | Central gateway | Push/replicated state |
| --- | --- | --- | --- | --- |
| Request latency | Cao hơn do remote call | Thấp khi cache hit | Phụ thuộc gateway/cache | Thấp khi local state fresh |
| AS load | Cao | Giảm theo cache hit | Tập trung, có thể giảm trùng lặp | Thấp hơn trên request path |
| Revocation freshness | Gần AS state | Bị giới hạn bởi TTL/invalidation | Theo gateway cache/event | Theo propagation lag |
| AS outage | Request cần introspection bị ảnh hưởng | Fresh cache có thể phục vụ trong budget | Gateway vẫn phụ thuộc AS/cache | Có thể tiếp tục nếu replica fresh |
| Complexity | Thấp-vừa | Vừa | Vừa-cao | Cao |
| Multi-region | Remote call cross-region | Cache local + fallback | Gateway topology | Event replication/reconciliation |
| Failure modes | AS/network/pool | AS + cache + stale entry | Gateway + trust propagation | Event lag/loss/state drift |
| Best fit | Revocation nhanh, tải vừa | Phần lớn API cần cân bằng | Platform có gateway chuẩn hóa | Tải lớn, local latency, event platform trưởng thành |

Không có mô hình tốt nhất cho mọi hệ thống. Quyết định phụ thuộc vào freshness/revocation budget, latency SLO, AS capacity, topology và khả năng vận hành.

## 9. Bắt đầu từ yêu cầu revocation, không bắt đầu từ Redis

Hãy hỏi:
- Sau khi revoke, tối đa bao lâu một RS được phép tiếp tục chấp nhận token?
- Revocation phải có hiệu lực đồng bộ trên tất cả regions không?
- Có chấp nhận một request đang chạy hoàn tất sau revoke không?
- Token lifetime tối đa là bao lâu?
- Cache có thể dùng trong AS outage bao lâu?
- Revocation event có SLA propagation và replay không?
- Nếu event stream lag, có phải dừng dùng local state?
- Có token/session/grant revoke theo user/client/tenant không?

Nếu không xác định được các câu trả lời này, chưa thể chọn TTL hay push architecture có trách nhiệm.

## 10. Xác định revocation visibility budget

Gọi:
- \(B_r\): độ trễ tối đa chấp nhận từ revoke tới lúc RS từ chối.
- \(T_c\): positive cache TTL tối đa.
- \(T_p\): event propagation delay tối đa.
- \(T_d\): detection/reconciliation delay.
- \(T_s\): state/cache update delay.

Với cache pull-only, gần đúng \(B_r \leq T_c + T_d + T_s\) tùy cache invalidation và consistency. Với push invalidation, gần đúng \(B_r \leq T_p + T_s\), nhưng nếu event bị mất thì cần fallback reconciliation/freshness timeout.

Đây là budget kiến trúc cần đo, không phải đảm bảo tự động của RFC. Hãy đặt alert khi propagation vượt budget và fail closed khi state vượt maximum age.

## 11. Freshness budget phải tính cả token expiry

Positive cache TTL không được dài hơn:
- Configured maximum freshness window.
- Thời gian còn lại tới exp.
- Các giới hạn claim/policy freshness khác.
- Revocation budget của resource.
- Sender-binding/session policy nếu áp dụng.

Ví dụ:

\[
TTL_{\text{effective}} =
\min(TTL_{\text{configured}}, exp-now, B_r)
\]

Công thức này là khung thiết kế; cần thêm safety margin cho clock skew, processing delay và invalidation propagation. Không reset TTL khi copy L2 cache sang L1.

## 12. Caching không thể cung cấp revocation tức thời nếu không có invalidation

Giả sử:
- 10:00:00 RS introspect token, nhận active.
- 10:00:01 AS revoke token.
- 10:00:02 RS nhận request khác và dùng cache positive còn TTL 30 giây.

RS có thể accept token dù AS đã revoke. Nếu yêu cầu revoke-to-deny dưới 2 giây, TTL 30 giây không đáp ứng.

Các cách giảm lag:
- Giảm positive TTL.
- Push invalidation có durable/replay semantics.
- Dùng revoke epoch/fence trong cache.
- Query online cho operations nhạy cảm.
- Token lifetime ngắn hơn (giảm cửa sổ cuối cùng, không thay thế revoke).
- Tách resource có risk/freshness requirement khác nhau.

Không tuyên bố “có cache và revoke endpoint” đồng nghĩa revocation tức thời.

## 13. Chọn theo risk class của operation

Không phải mọi endpoint có cùng yêu cầu freshness:

| Operation | Gợi ý freshness |
| --- | --- |
| Read catalog công khai cho user đã login | Có thể chấp nhận cache ngắn nếu policy cho phép |
| Read dữ liệu cá nhân | Cache phải tính tenant/owner context và revoke budget |
| Update profile | Freshness và session revoke cần rõ |
| Chuyển tiền/thay đổi quyền | Có thể cần online verification hoặc stronger transaction authorization |
| Admin/security settings | Fresh verification, MFA/step-up và policy chặt |
| Logout/revoke management | Cần cập nhật revoke state và invalidation nhanh |
| Long-running job | Re-check state trước action nhạy cảm hoặc theo checkpoint |

Đây là gợi ý risk-based, không phải quy tắc RFC. Token active không tự động authorize object-level action; backend vẫn phải kiểm owner/ACL/business policy.

## 14. Không nhầm introspection freshness với authorization freshness

Introspection trả token metadata tại thời điểm AS xử lý. Nhưng authorization có thể đổi độc lập:
- User bị remove khỏi tenant.
- Role/group membership thay đổi.
- Resource ownership đổi.
- Account bị suspend.
- Consent bị rút.
- Policy version thay đổi.
- Client registration bị disable.

Nếu RS cache toàn bộ principal/authority quá lâu, nó có thể giữ quyền cũ dù token vẫn active. Cần quyết định claim nào thuộc token snapshot, claim nào phải lấy từ domain authorization source, và freshness budget của từng nguồn.

## 15. Xác định threat model và trust boundaries trước khi chọn

Mô hình cần xét:
- Bearer token bị đánh cắp/replay.
- RS introspection client secret bị lộ.
- AS endpoint/issuer bị giả mạo hoặc DNS/TLS bị lỗi.
- Cache key collision/context confusion.
- Cross-tenant cache reuse.
- Event injection/replay/out-of-order.
- Gateway header spoofing.
- Stale replica sau region partition.
- Log/APM token leakage.
- Internal service bypass gateway.

Mỗi kiến trúc có một attack surface khác. Chọn theo threat model và control hiện có, không chỉ latency benchmark.

## 16. Spring Security: remote opaque introspection là cấu hình chuẩn dễ bắt đầu

Với Servlet Resource Server, cấu hình opaque token có thể khai báo trong SecurityFilterChain:

```java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/health").permitAll()
            .anyRequest().authenticated())
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(Customizer.withDefaults()))
        .build();
}
```

Spring Boot có thể cấu hình introspection URI và client credentials bằng properties phù hợp với version đang dùng. Ví dụ minh họa:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://as.example.com/oauth2/introspect
          client-id: orders-resource-server
          client-secret: $ORDERS_RS_INTROSPECTION_SECRET
```

Tên properties và behavior cần kiểm theo Spring Boot/Spring Security version của ứng dụng. Secret phải đến từ secret manager/environment injection; không commit vào YAML.

Đây là baseline remote introspection. Khi thêm cache, retry hoặc custom error mapping, giữ rõ semantics của delegate và kiểm thử qua filter chain thật.

## 17. Spring Security: custom OpaqueTokenIntrospector cho cache decorator

Có thể bọc introspector chuẩn bằng decorator để cache verified projection:

```java
final class CachingOpaqueTokenIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final VerifiedPrincipalCache cache;

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        CacheKey key = cache.keyForTrustedContext(token);

        OAuth2AuthenticatedPrincipal cached = cache.getFresh(key);
        if (cached != null) {
            return cached;
        }

        OAuth2AuthenticatedPrincipal verified =
            delegate.introspect(token);

        validateRequiredAttributes(verified);
        cache.putIfStillFresh(key, verified);
        return verified;
    }
}
```

Đây là **skeleton**, không phải implementation production hoàn chỉnh. Cần:
- Constructor/dependency injection.
- HMAC key derivation và canonical context.
- TTL từ exp và freshness/revocation policy.
- Conditional write/revocation fence.
- Negative-cache policy.
- Serialization allowlist.
- Metrics/logging/redaction.
- Concurrency/single-flight.
- Error taxonomy giữ nguyên dependency failures.

Đừng cache exception thành principal. Đừng cache raw token. Nếu delegate throw vì AS outage, decorator phải propagate typed dependency failure hoặc giữ cause để handler phân loại.

## 18. Spring Security: cache projection phải giữ đúng authorities

Nếu cache chỉ lưu attributes mà bỏ authorities, có thể thay đổi authorization behavior giữa cache hit và miss. Nếu cache giữ authorities nhưng bỏ policy version, role/scope mapping mới có thể không áp dụng.

Định nghĩa projection:
- Principal name ổn định.
- Attributes allowlist.
- Authorities đã map từ scope/claim được xác minh.
- Issuer/resource registration.
- Audience validation context.
- Expiry/notAfter.
- Mapper/policy version.
- Revocation fence.

Khi mapper version thay đổi, invalidate namespace hoặc re-project theo policy; không dùng authorities cũ vô thời hạn.

## 19. Spring Security: không để gateway và RS cùng xác thực theo hai policy khác nhau

Nếu gateway đã introspect:
- Backend có thể xác minh lại original Bearer token.
- Hoặc backend tin assertion/token nội bộ được gateway cấp theo trust contract.
- Hoặc gateway chỉ thực hiện coarse authentication, backend vẫn introspect/authorize.

Không vừa bỏ authentication ở backend vừa để backend reachable từ internet/internal untrusted network.

Nếu dùng identity headers:
- Gateway phải strip headers cùng tên do client gửi.
- Assertion phải integrity-protected (signed token hoặc mutually authenticated trusted channel).
- Có issuer, audience, expiry, request context và anti-replay strategy.
- Backend chỉ trust gateway identity theo network/certificate/issuer allowlist.
- Không cho một service tự tạo header X-Authenticated-User để vượt auth.
- Object/tenant/business authorization vẫn ở backend.

## 20. Gateway pattern: identity assertion có audience và lifetime riêng

Một identity assertion nội bộ nên:
- Được ký bằng key riêng của gateway/identity broker.
- Có iss, aud, exp, subject và minimal authorities.
- Có token-use/profile riêng, không nhầm với end-user access token.
- Có rotation/key discovery và revocation/short lifetime policy.
- Chỉ được backend audience cụ thể chấp nhận.
- Không chứa toàn bộ introspection response hoặc PII không cần thiết.

Nếu assertion là bearer token, nó cũng có replay risk. Dùng mTLS-bound token hoặc sender-constrained mechanism nếu threat model cần.

## 21. Capacity planning: tính AS lookup rate

Gọi:
- \(\lambda_r\): incoming protected requests/second.
- \(h\): effective positive cache hit ratio.
- \(\lambda_m\): introspection misses/second.
- \(a\): average HTTP attempts per miss (bao gồm retry).
- \(\lambda_a\): AS HTTP attempts/second.

Xấp xỉ:

\[
\lambda_m = \lambda_r(1-h)
\]

\[
\lambda_a = \lambda_m \times a
\]

Ví dụ:
- 4.000 requests/s.
- Cache hit ratio 90%.
- 1,1 attempts/miss.

\[
\lambda_m = 4.000 \times 0,10 = 400
\]

\[
\lambda_a = 400 \times 1,1 = 440\ \text{AS attempts/s}
\]

Remote synchronous không cache có h=0, nên gần 4.000 attempts/s trước retry. Con số thực còn phụ thuộc token reuse, single-flight, route mix và AS behavior.

## 22. Capacity planning: burst và cold start quan trọng hơn average

Đừng chỉ dimension theo average:
- Rolling restart làm L1 cache lạnh.
- Redis failover làm tăng miss rate.
- TTL đồng loạt expire.
- Batch jobs bắt đầu cùng thời điểm.
- AS recovery kéo theo client retries.
- Một issuer/tenant hot tạo skew.
- Autoscaling tăng pods nhưng cache local rỗng.

Kiểm:
- Peak misses/s.
- Burst duration.
- Max in-flight AS requests.
- Connection pool size.
- AS quota/rate limit.
- Queue wait/acquire timeout.
- Retry budget.
- Cold-start behavior.
- Cache stampede protection.

Load test phải mô phỏng cold cache, AS slow/503 và nhiều pods cùng phục hồi; warm-cache benchmark không đủ.

## 23. Latency budget: cộng cả cache, network và authorization

Một request path có thể gồm:

\[
T_{\text{request}} =
T_{\text{cache}} +
T_{\text{introspection}} +
T_{\text{profile}} +
T_{\text{authorization}} +
T_{\text{business}}
\]

Remote synchronous làm \(T_{\text{introspection}}\) nằm trên critical path. Cache hit giảm phần này nhưng vẫn có cache lookup và policy validation.

Đo p50/p95/p99 cho:
- Cache lookup.
- AS connection/acquire.
- AS response.
- End-to-end introspector.
- Authorization policy.
- Protected API.

Không dùng average latency để quyết định; tail latency và timeout correlation thường quyết định user impact.

## 24. Multi-region: chọn nơi introspection và cache sống

Các pattern:
- RS gọi AS cùng region.
- RS gọi một AS global endpoint.
- Regional AS replicas đọc shared token state.
- Regional cache nhận push invalidation.
- Gateway regional introspection.

Cần kiểm:
- AS replicas có consistent token state không?
- Revoke event cross-region lag bao lâu?
- Region failover có thể dùng state cũ không?
- Cache namespace/issuer registration có giống nhau?
- Clock skew giữa regions?
- Secret/key rotation propagation?
- DNS/failover có thể route tới issuer khác?
- Region partition có default fail closed không?

Nếu revoke phải global trong 1 giây, phải đo p99 propagation toàn region và test partition. Không suy ra từ event broker publish latency.

## 25. Token lifetime là lớp bảo vệ bổ sung, không thay introspection design

Access token lifetime ngắn giúp giới hạn thời gian token tồn tại nếu không revoke được. Nhưng:
- Short lifetime không ngăn replay trong thời gian token active.
- Không sửa wrong audience.
- Không sửa AS outage/error mapping.
- Không thay sender constraint.
- Không xóa cache stale nếu cache TTL vượt exp.
- Refresh token/session lifecycle vẫn phải quản lý.

Thiết kế TTL/cache/revocation cùng token lifetime; không chọn cache dài chỉ vì token “sắp hết hạn” nếu còn security-sensitive operations.

## 26. Decision matrix: chấm điểm theo constraint của hệ thống

Có thể chấm từng phương án theo trọng số 1–5:

| Tiêu chí | Trọng số gợi ý | Remote sync | Cache + fallback | Gateway | Push state |
| --- | ---: | ---: | ---: | ---: | ---: |
| Revocation freshness | 5 | 5 | 2–4 | 2–4 | 3–5 |
| Request latency | 4 | 2 | 5 | 3–4 | 5 |
| AS load reduction | 3 | 1 | 4 | 3–4 | 5 |
| Operational simplicity | 3 | 4 | 3 | 3 | 1–2 |
| Multi-region scale | 3 | 2–3 | 3–4 | 3–4 | 4–5 |
| Dependency isolation | 4 | 1 | 3 | 2–3 | 4 |
| Event-platform dependency | 2 | 5 (none) | 4 | 4 | 1 |

Các điểm trên chỉ là starting assumptions. Điều chỉnh theo:
- Required revoke-to-deny budget.
- API p99 SLO.
- AS throughput/availability.
- Cache hit ratio dự kiến.
- Regions/tenants.
- Team operational maturity.
- Gateway/event platform hiện có.
- Security incident tolerance.

Không cộng điểm cơ học nếu một hard security requirement không đạt. Một phương án vi phạm revoke budget phải bị loại dù tổng điểm cao.

## 27. Quy tắc loại phương án trước khi chấm điểm

Loại một phương án nếu:
- Không thể chứng minh token issuer và audience.
- Có fail-open khi AS/replica unavailable.
- Cache/event có thể hồi sinh token revoked.
- Gateway header có thể bị client spoof.
- Backend có đường bypass gateway không kiểm soát.
- Event state không có provenance/reconciliation.
- Freshness vượt budget mà không có owner/alert.
- Không có capacity budget cho AS/cold-start/retry.
- Không thể redaction token/credentials.
- Không có cách test negative cases.

Hard security invariants là gate; latency score không bù được một trust failure.

## 28. Ví dụ quyết định cho API nội bộ có tải vừa

Giả định:
- 600 request/s peak.
- Một AS cùng region.
- Revocation budget 5 giây.
- Token lifetime 10 phút.
- Phần lớn token reuse nhiều lần.
- API p99 budget 250ms.
- Redis HA có sẵn.

Một thiết kế có thể:
1. RS local L1 + Redis L2 positive cache.
2. Effective TTL tối đa 2 giây, hard-bound bởi exp và revoke policy.
3. Push invalidation event khi grant/token revoke.
4. Cache miss gọi AS synchronous với timeout nằm trong API budget.
5. Không fresh cache + AS unavailable thì trả dependency error và fail closed.
6. Reconciliation kiểm event lag.
7. High-risk admin/money endpoints online introspect hoặc re-check authorization.
8. Load test cold cache và AS outage.

Đây chỉ là ví dụ. TTL 2 giây chỉ phù hợp nếu measured event/clock/cache behavior chứng minh revoke-to-deny 5 giây; nếu không, phải giảm TTL hoặc thay architecture.

## 29. Ví dụ quyết định cho platform nhiều region, traffic rất lớn

Giả định:
- Hàng chục nghìn requests/s.
- Nhiều RS services và regions.
- AS introspection không thể phục vụ từng request.
- Event platform durable, replay và có operational owner.
- Revocation budget được định nghĩa theo risk class.

Có thể:
1. AS phát authoritative revocation/change events.
2. Regional projector cập nhật local verified state/tombstones.
3. Mỗi region có watermark và max state age.
4. Push event invalidates local caches.
5. Pull reconciliation đối chiếu authoritative source.
6. Local verification chỉ chạy khi watermark fresh.
7. Nếu watermark vượt budget, route sang pull introspection hoặc fail closed.
8. High-risk actions yêu cầu online verification/step-up.
9. Event schema có version, integrity và idempotent generation.
10. Test broker outage, region partition, replay và out-of-order delivery.

Không dùng event bus best-effort làm nguồn auth local cho mọi request nếu không có consistency controls.

## 30. ADR: ghi quyết định kiến trúc introspection

Một Architecture Decision Record nên có:

```markdown
# ADR: Opaque token introspection strategy

## Context
- Resource servers:
- Issuers / AS registrations:
- Peak requests per second:
- Regions / tenants:
- API latency SLO:
- Revocation-to-deny budget:
- Token lifetime:
- Availability requirements:

## Options considered
- Remote synchronous introspection
- RS cache + remote fallback
- Centralized gateway
- Push / replicated state
- Hybrid by risk class

## Decision
- Selected pattern:
- Cache/freshness policy:
- Event/reconciliation policy:
- Failure behavior:
- Trusted caller and audience model:

## Consequences
- AS capacity:
- Request latency:
- Revocation visibility:
- Operational owners:
- Failure modes:
- Residual risks:

## Validation
- Load tests:
- Revocation tests:
- AS outage tests:
- Multi-region tests:
- Security approval:
```

ADR cần ghi assumptions và evidence. Nếu AS capacity, token reuse hoặc revoke budget thay đổi, revisit decision thay vì chỉ tăng cache TTL.

## 31. Test matrix cho lựa chọn introspection

| # | Kịch bản | Điều phải chứng minh |
| --- | --- | --- |
| 1 | Remote sync, token active | Đúng caller/issuer/audience và allow |
| 2 | Remote sync, active false | Deny, không coi là AS outage |
| 3 | AS timeout, no cache | Fail closed, dependency error |
| 4 | AS 401 caller auth | Phân loại RS credential failure |
| 5 | AS 429/503 | Bounded retry, không fail open |
| 6 | Cache fresh positive | Hit trong context đúng |
| 7 | Cache expired | Remote introspection hoặc deny khi AS down |
| 8 | Cache entry sau exp | Deny |
| 9 | Revoke trong cache TTL | Deny trong revoke budget |
| 10 | Invalidation event duplicate | Idempotent |
| 11 | Event out-of-order | Không rollback revoke generation |
| 12 | Event stream lag | Watermark cảnh báo/deny theo policy |
| 13 | Lost event + reconciliation | State được sửa |
| 14 | L1 cold start | Không AS stampede |
| 15 | Redis unavailable | L1/AS fallback theo budget |
| 16 | AS và cache cùng down | No principal/no protected side effect |
| 17 | Cross-RS cache lookup | Không reuse context |
| 18 | Wrong audience | Deny |
| 19 | Cross-tenant request | Deny theo membership/ACL |
| 20 | Gateway identity header spoof | Client header bị strip/reject |
| 21 | Backend direct bypass | Network/policy ngăn bypass |
| 22 | Assertion wrong audience/expired | Backend reject |
| 23 | DPoP/mTLS binding mismatch | Deny request proof |
| 24 | Multi-region partition | Freshness gate/fail closed |
| 25 | Secret/key rotation | Caller/issuer trust liên tục |
| 26 | Policy mapper version change | Cache projection invalidated/rebuilt |
| 27 | Retry storm | Global attempt budget giữ |
| 28 | Full load + cold cache | AS pool/latency không vượt budget |

Kiểm status, principal, authorities, side effects, cache state, event offsets và AS attempts. Test một response 200 không đủ chứng minh architecture.

## 32. Rollout và migration theo từng bước

1. Ghi ADR, owners, SLO và revocation budget.
2. Đăng ký RS caller riêng tại AS với quyền tối thiểu.
3. Triển khai remote introspection baseline.
4. Test issuer/audience/scope/expiry/tenant và AS failure semantics.
5. Đo AS calls/s, latency và token reuse.
6. Thêm cache namespace/schema có version, TTL hard bound.
7. Canary cache và so sánh decisions với remote introspection trong shadow mode nếu có thể.
8. Thêm push invalidation sau khi event contract/replay/reconciliation được kiểm.
9. Kiểm mixed-version/region behavior.
10. Chỉ tăng traffic sau positive/negative gates.
11. Giữ rollback path tương thích với token đã phát.
12. Ghi nhận residual risk và vận hành dashboard/alerts.

Shadow comparison phải tránh gửi raw token sang nơi không được phép. Không để shadow path thực hiện business side effects.

## 33. Runbook: AS introspection unavailable

1. Phân loại AS timeout/5xx, caller 401/403, 429, TLS, DNS và protocol failure.
2. Kiểm AS attempts/s, p99, pool pending và retry ratio.
3. Kiểm cache age, hit ratio và remaining notAfter.
4. Dùng fresh verified cache chỉ trong policy budget.
5. Cache miss/expired không được tạo principal.
6. Hạ retry amplification, mở circuit breaker và bounded concurrency.
7. Kiểm AS deployment, caller credentials và network path.
8. Nếu gateway/push state được dùng, kiểm freshness watermark.
9. Không tắt audience/tenant/scope validation để giảm lỗi.
10. Khi hồi phục, verify active/inactive, revoked-to-deny và cache reconciliation.

## 34. Runbook: revocation propagation vượt budget

1. Xác định thời điểm AS commit revoke.
2. Trace event publish, broker offset, consumer apply, cache invalidation và RS region.
3. Kiểm event lag, duplicate, out-of-order và dead-letter queue.
4. Kiểm cache entry age và in-flight writes.
5. Bật deny/online-check cho affected issuer/resource nếu policy yêu cầu.
6. Reconcile authoritative revoke state.
7. Scoped invalidate entries theo generation/namespace.
8. Chạy synthetic revoked-token tests ở mọi region.
9. Ghi incident impact và thời gian revoke-to-deny thực tế.
10. Chỉ khôi phục local verification khi watermark và reconciliation pass.

Không coi event publish thành công là bằng chứng tất cả RS đã từ chối token.

## 35. Observability: metrics cho cơ chế đã chọn

Custom metrics gợi ý:

```text
oauth_introspection_lookups_total{path,outcome}
oauth_introspection_http_attempts_total{issuer_group,outcome}
oauth_introspection_duration_seconds{path}
oauth_token_cache_requests_total{layer,result}
oauth_token_cache_entry_age_seconds
oauth_revocation_event_lag_seconds{region}
oauth_replica_watermark_age_seconds{region}
oauth_revocation_to_deny_seconds{region}
oauth_introspection_inflight
oauth_introspection_pool_pending
oauth_introspection_retry_attempts_total{reason}
oauth_gateway_authentication_results_total{outcome}
```

Labels phải bounded: không dùng token, subject, email, raw tenant ID hoặc arbitrary issuer URL làm label.

Theo dõi riêng:
- Cache hit ratio.
- Logical lookups so với HTTP attempts.
- AS p95/p99 và error categories.
- Revocation event end-to-end lag.
- Oldest replica watermark.
- Unauthorized success/security canaries.
- Multi-region consistency.
- Client-visible API availability.

## 36. Các anti-pattern khi chọn introspection

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| Chọn TTL theo benchmark latency | Revocation lag vượt policy | Bắt đầu từ revoke budget |
| Cache key chỉ có token | Context/tenant confusion | HMAC + issuer/RS/audience/tenant |
| Cache positive không hard exp | Token hết hạn vẫn active | Absolute notAfter |
| Cache stale-if-error vô hạn | AS outage biến thành fail-open | Freshness cap, fail closed |
| Cache dependency exception như inactive | Token state bị phân loại sai | Typed outcomes |
| Gateway tin X-User từ client | Identity spoofing | Strip, signed assertion, mTLS |
| Backend bỏ auth vì có gateway | Bypass path | Network isolation + trust validation |
| Push event best-effort | Missed revocation | Durable replay + reconciliation |
| Replica không có watermark | Không biết state stale | Freshness gate |
| Event cũ ghi đè revoke mới | Token hồi sinh | Monotonic generation/CAS |
| Retry vô hạn khi AS down | Retry storm | Budget/backoff/bulkhead |
| Một policy cho mọi endpoint | High-risk endpoint quá stale | Risk-based verification |
| Chỉ test cache hit | Bỏ sót outage/race | Cold-cache/fault-injection tests |

## 37. Checklist chọn cơ chế introspection

### Security and freshness
- [ ] Có revoke-to-deny budget theo risk class.
- [ ] Có issuer, RS caller và audience allowlist.
- [ ] Có scope/tenant/object authorization sau introspection.
- [ ] Cache TTL bị hard-bound bởi exp và policy.
- [ ] Push state có provenance, integrity, sequence và replay.
- [ ] Có watermark/max state age và fail-closed rule.
- [ ] Không có fail-open khi AS/cache/event state unavailable.
- [ ] Sender constraint được verify mỗi request.

### Performance and availability
- [ ] Đã đo peak miss rate và AS attempts/s.
- [ ] Có p95/p99 latency budget.
- [ ] Có pool, timeout, retry budget, jitter và bulkhead.
- [ ] Có cold-start/cache stampede plan.
- [ ] AS capacity được kiểm bằng load test.
- [ ] Có multi-region/failover tests.
- [ ] Cache/event outages có degraded mode rõ ràng.

### Operations and governance
- [ ] Có ADR và owner cho AS/cache/gateway/event projector.
- [ ] Có dashboard/alerts cho cache age, AS errors và revoke lag.
- [ ] Có reconciliation và disaster recovery.
- [ ] Có secret/key rotation.
- [ ] Có test matrix negative/positive và fault injection.
- [ ] Có client-facing error contract.
- [ ] Có rollback path tương thích với tokens đang tồn tại.

## 38. Câu hỏi tự kiểm tra

**1. RFC 7662 có bắt buộc cache hay push event không?**  
Không. RFC định nghĩa giao thức introspection; cache và event distribution là lựa chọn kiến trúc.

**2. Remote synchronous có lợi thế gì?**  
Freshness gần source of truth và ít cache consistency complexity, đổi lại latency/AS dependency.

**3. Cache positive làm yếu điều gì?**  
Revocation freshness; RS có thể chấp nhận token tới khi TTL hết hoặc invalidation đến.

**4. Vì sao cache TTL là security policy?**  
Nó xác định cửa sổ tối đa RS có thể dùng một quyết định active cũ.

**5. Push event có tự động bảo đảm revocation tức thời không?**  
Không. Cần durable delivery, propagation measurement, replay và reconciliation.

**6. Invalidation event khác full state projection thế nào?**  
Invalidation chỉ xóa cache; full projection cho phép local decision nhưng có nhiều yêu cầu integrity/schema/freshness hơn.

**7. Vì sao cần watermark?**  
Để RS biết replica/event consumer có đang theo kịp source hay state đã quá cũ.

**8. Cache key nên gồm những context nào?**  
Token fingerprint, issuer, RS caller, audience/resource và tenant/policy context nếu có.

**9. Có thể cache DPoP proof result không?**  
Không dùng proof của request này cho request khác; proof phải được verify theo request.

**10. Gateway introspection có thay object authorization không?**  
Không. Backend vẫn phải kiểm tenant, owner, ACL và business rules.

**11. Vì sao backend cần chống gateway bypass?**  
Nếu backend reachable trực tiếp, attacker có thể bỏ qua gateway authentication.

**12. Positive cache và negative cache có cùng TTL không?**  
Không. Risk và semantics khác nhau; negative cache thường cần TTL ngắn hoặc không dùng.

**13. Khi AS và cache cùng down, xử lý thế nào?**  
Không có verified fresh state thì fail closed, không tạo principal.

**14. Vì sao cần capacity test cold cache?**  
Cold start có thể làm miss rate và AS attempts tăng đột biến.

**15. Tại sao average latency không đủ?**  
Tail latency p95/p99 chi phối API SLO và timeout behavior.

**16. Có nên dùng một cơ chế cho mọi API?**  
Không nhất thiết; có thể phân loại theo risk/freshness budget.

**17. Khi nào push/replicated state phù hợp?**  
Khi throughput/local latency quan trọng và event platform có durable replay, watermark, reconciliation và owner.

**18. Khi nào chọn remote synchronous?**  
Khi freshness rất quan trọng, AS đủ capacity/availability và remote latency nằm trong budget.

**19. Vì sao cần ADR?**  
Để lưu assumptions, alternatives, trade-offs, owners, residual risk và evidence kiểm chứng.

**20. Nguyên tắc cốt lõi?**  
**Chọn cơ chế introspection từ revocation budget, latency/availability SLO và trust boundaries. Cache, gateway và push state chỉ giảm chi phí remote call khi vẫn giữ issuer/audience/scope/tenant validation, freshness cap, failure semantics và đường reconciliation. Không có verified fresh state thì không cấp quyền.**

## 39. Mô hình hybrid thường là lựa chọn cân bằng

Một hybrid điển hình:
1. RS kiểm tra local positive cache.
2. Cache hit chỉ được dùng nếu context đúng và entry còn trong freshness budget.
3. Cache miss/expired gọi AS introspection đồng bộ.
4. AS `active:false` tạo negative outcome ngắn hoặc không cache tùy policy.
5. AS dependency failure không biến thành inactive; nếu không có fresh verified entry thì fail closed.
6. Push revocation event invalidates cache nhanh hơn TTL.
7. Background reconciliation phát hiện event lag/loss.

Hybrid giữ AS là nguồn xác minh khi cache miss, đồng thời giảm tải/latency khi cache hit. Độ phức tạp cao hơn remote-only vì phải quản lý cache correctness và invalidation races.

## 40. Khi nào chọn remote synchronous?

Chọn remote synchronous khi:
- Revocation visibility budget rất ngắn và không có event infrastructure đủ tin cậy.
- Request rate vừa phải hoặc AS có capacity dư.
- Cross-region latency chấp nhận được.
- AS availability đáp ứng SLO của API.
- Token metadata/authorization state thường thay đổi và cần freshness cao.
- Team muốn giảm cache consistency complexity.

Không chọn nếu AS không thể chịu request volume, AS outage không được phép ảnh hưởng API hoặc remote call làm vượt p99 latency budget.

## 41. Khi nào chọn RS cache + remote fallback?

Chọn cache + fallback khi:
- Cùng token được dùng nhiều lần trong TTL.
- AS call latency/cost đáng kể.
- Có thể định lượng revoke-to-deny window.
- Có nơi lưu cache tin cậy và bảo vệ đúng context.
- Có capacity plan cho cache miss, cold start và AS outage.
- Security owner chấp nhận freshness window.

Không chọn positive caching nếu requirement bắt buộc mọi request thấy revoke ngay lập tức mà không có push invalidation hoặc online check.

## 42. Khi nào chọn centralized gateway?

Gateway có lợi khi:
- Nhiều backend cùng dùng một identity policy.
- Platform đã có gateway HA, autoscaling và observability.
- Trust propagation tới backend được bảo vệ bằng mTLS/signed assertion hoặc token exchange.
- Network policy chặn backend bypass gateway.
- Backend vẫn có domain authorization riêng.
- Gateway team có ownership, on-call và capacity budget.

Không chọn gateway chỉ để “đỡ phải thêm Spring Security” nếu backend vẫn có thể truy cập trực tiếp hoặc phải tự tin một header do client cung cấp.

## 43. Khi nào chọn push/replicated state?

Push/replication phù hợp khi:
- Throughput rất lớn, local read latency quan trọng.
- AS có thể phát event authoritative và durable.
- Có event sequence/version, replay, idempotent consumer và reconciliation.
- Có freshness watermark/heartbeat để RS biết replica lag.
- Có thể fail closed khi state quá cũ hoặc consumer mất đồng bộ.
- Có owner vận hành event bus và state projector 24/7.

Không chọn nếu event stream best-effort, không có replay, không có cách phát hiện mất event hoặc không thể xác minh replica provenance.

## 44. Push revocation event nên là invalidation signal hay full token state?

Hai lựa chọn khác nhau:

**Invalidation event**
- Event báo token/grant/session bị revoke hoặc generation tăng.
- RS xóa positive cache hoặc ghi revoke tombstone.
- Khi cần principal/claims, RS vẫn gọi AS.
- Payload ít metadata nhạy cảm hơn.

**Full state projection**
- Event mang trạng thái/token metadata đủ cho RS xác minh local.
- Giảm remote introspection nhiều hơn.
- Cần schema version, integrity, ordering, replay, retention và reconciliation chặt.
- Sai projection có thể cấp quyền trên nhiều RS/regions.

Bắt đầu bằng invalidation thường đơn giản hơn. Chỉ dùng full projection nếu throughput/freshness requirements thực sự cần và event platform bảo đảm semantics.

## 45. Event delivery: at-least-once, duplicate và ordering

Event consumer nên giả định:
- Message có thể được giao nhiều lần.
- Consumer restart có thể replay.
- Events có thể đến out-of-order.
- Partition/region có thể lag.
- Event schema có thể đổi version.
- Một event có thể được publish nhưng projection chưa commit.

Dùng event ID/idempotency key, entity generation/version và monotonic update. Event cũ không được ghi đè trạng thái revoke mới hơn.

Không giả định broker acknowledgement đồng nghĩa mọi RS region đã apply event. Cần đo end-to-end propagation tới state store/consumer watermark.

## 46. Heartbeat và freshness watermark cho replicated state

Một local replica cần biết mình đang theo kịp AS/event stream đến đâu.

Có thể theo dõi:
- Last successful event offset/sequence.
- Last heartbeat từ publisher.
- Last reconciliation success.
- Oldest unapplied event age.
- Projection schema version.
- Per-issuer/tenant stream watermark.

Nếu watermark quá cũ, local state không còn đủ freshness để authenticate theo policy. Khi đó:
- Ngừng positive local decisions cho scope bị ảnh hưởng.
- Dùng pull introspection nếu còn khả năng.
- Nếu pull cũng unavailable, fail closed.
- Alert owner và ghi degraded mode.

Một replica “process healthy” chưa chắc data fresh.

## 47. Pull reconciliation là safety net, không phải việc tùy chọn

Push event có thể bị mất do lỗi publisher, broker, consumer hoặc projection. Reconciliation định kỳ giúp:
- So sánh state/version theo source of truth.
- Phát hiện missing sequence.
- Rebuild projection sau consumer bug.
- Kiểm token/grant revoke chưa tới region.
- Xác minh disabled issuer/client registrations.

Reconciliation phải có bounded load và không quét toàn bộ token store không kiểm soát. Có thể dùng partitioned cursor, change log hoặc revocation generation.

Nếu không có authoritative pull/rebuild path, state drift có thể tồn tại mãi mà không ai biết.

## 48. Thiết kế cache key tránh context confusion

Không key cache chỉ bằng token string hoặc subject.

Cache key cần cô lập tối thiểu:
- Token fingerprint bằng HMAC (không log raw token).
- Issuer/trusted registration.
- RS/client registration gọi introspection.
- Resource/audience context nếu kết quả phụ thuộc resource.
- Tenant/security domain nếu AS semantics phân tách tenant.
- Policy/schema version nếu projection thay đổi.

Ví dụ conceptual:

```text
cacheKey = HMAC(
    cacheKeySecret,
    issuerId || resourceServerId || audience || tenantId || rawToken
)
```

Dùng delimiter/length-prefix canonical encoding để tránh ambiguity; key secret phải có rotation plan. Không dùng raw token làm Redis key có thể xuất hiện trong monitoring/debug output.

## 49. Cache projection: lưu tối thiểu cần thiết

Positive entry có thể gồm:
- `active=true` đã được xác minh.
- Issuer/resource registration identity.
- Subject/principal identifier cần cho API.
- Audience/resource.
- Scope/authorities đã map.
- Tenant context đã được xác minh.
- `exp`/absolute `notAfter`.
- `validatedAt`.
- Policy/cache schema version.
- Revocation generation/fence.
- Sender-binding metadata nếu architecture hỗ trợ.

Không lưu toàn bộ introspection body nếu API chỉ cần vài fields. Không đưa PII hoặc claims nhạy cảm vào cache không mã hóa/không kiểm soát access.

## 50. Positive cache và negative cache có risk khác nhau

**Positive cache**
- Giảm AS calls.
- Có thể giữ quyền sau revoke tới TTL/invalidation.
- Cần TTL ngắn hơn expiry và revoke budget.
- Cần invalidation race handling.

**Negative cache**
- Giảm repeated introspection cho token inactive/unknown.
- Có thể gây false denial nếu token vừa được cấp nhưng AS replica/eventual-consistency chưa thấy token.
- Có thể giữ token inactive sau khi AS state thay đổi theo implementation-specific behavior.
- Nên có TTL rất ngắn hoặc không dùng nếu không có use case rõ.

Không dùng cùng TTL cho positive và negative entries. Không cache dependency failures như inactive result.

## 51. Cache stampede và single-flight

Khi cache expire hoặc Redis cold start, nhiều requests cùng token có thể cùng gọi AS.

Giải pháp:
- Single-flight/coalescing per cache key.
- Bounded concurrency và semaphore.
- Jitter TTL để tránh expiry đồng loạt.
- Pre-warm có giới hạn cho hot tokens nếu an toàn.
- Request deadline và cancellation.
- Admission control khi AS error rate tăng.

Single-flight không được chia sẻ kết quả giữa issuer/audience/tenant contexts khác nhau. Một request caller timeout cũng không nên khiến response late ghi entry stale.

## 52. Cache invalidation race với in-flight introspection

Tình huống:
1. RS bắt đầu introspection, AS trả active.
2. AS revoke token và phát invalidation event.
3. Consumer ghi revoke fence.
4. Response active cũ đến trễ và cố ghi positive cache.

Nếu cache write không kiểm generation/version, active response cũ có thể hồi sinh token.

Cần:
- Monotonic generation/revocation epoch.
- Compare-and-set hoặc conditional cache write.
- Kiểm revoke fence mới nhất trước khi commit.
- Event sequence ordering.
- Negative test cho race.
- Absolute notAfter, không cấp TTL mới.

Nếu không có primitive bảo vệ race, dùng invalidation strategy an toàn hơn và giảm positive TTL.

## 53. Multi-resource servers: cache không được làm lẫn audience

Một token có thể được introspect bởi nhiều RS với visibility/metadata khác nhau. AS có thể áp dụng caller-specific disclosure hoặc resource-specific active semantics.

Do đó:
- Cache namespace phải bao gồm trusted AS registration và RS caller context.
- Validate audience/resource ở từng RS.
- Không copy principal projection từ Orders API sang Billing API.
- Không giả định active với một RS đồng nghĩa active cho mọi resource.
- Nếu AS response có aud array, kiểm member/resource match đúng policy.
- Scope mapping có thể khác theo API; map qua resource-specific mapper.

Token active không thay thế audience validation.

## 54. Multi-tenant: tenant context phải có nguồn tin cậy

Tenant có thể được xác định từ:
- Trusted issuer/AS registration.
- Token metadata đã verify.
- Resource registration/host routing được server allowlist.
- Membership/tenant authorization source.

Không lấy tenant từ untrusted header rồi dùng làm cache key/authz decision. Nếu tenant context không rõ hoặc mâu thuẫn, deny.

Nếu cùng token có quyền ở tenant A và B, policy phải biểu diễn rõ membership và resource access. Cache entry không được mang tenant A authority sang tenant B.

## 55. Sender-constrained tokens ảnh hưởng lựa chọn introspection

Nếu token có sender constraint (ví dụ mTLS-bound hoặc DPoP):
- Introspection có thể trả binding metadata như cnf.
- RS phải xác minh proof/certificate binding theo profile.
- Cache principal không được bỏ qua proof check ở request sau.
- Cache token active không đồng nghĩa request hiện tại có proof hợp lệ.
- Gateway phải giữ/verify binding đúng hop; không chỉ forward một boolean authenticated.
- Nếu backend cần verify proof, nó phải nhận đủ trusted evidence hoặc token nội bộ có semantics rõ.

Không cache kết quả proof của một request rồi dùng cho request khác.

## 56. Tài liệu tham khảo

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): introspection request, response, active state và implementation considerations.
- [RFC 7662 section 2.1 — Introspection Request](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.1): POST form và protected-resource authentication.
- [RFC 7662 section 2.2 — Introspection Response](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.2): active, scope, audience, expiry metadata.
- [RFC 7662 section 4 — Implementation Considerations](https://www.rfc-editor.org/rfc/rfc7662.html#section-4): response caching and security considerations.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): token revocation endpoint semantics.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): Bearer token usage and error semantics.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700.html): OAuth security guidance.
- [RFC 8707 — OAuth 2.0 Resource Indicators](https://www.rfc-editor.org/rfc/rfc8707.html): resource-specific access token audience.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession](https://www.rfc-editor.org/rfc/rfc9449.html): DPoP sender-constrained tokens.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705.html): mTLS binding.
- [Spring Security — Servlet OAuth2 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): OpaqueTokenIntrospector and opaque resource server.
- [Spring Security — Servlet OAuth2 Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/index.html): bearer filter/provider and configuration.
- [Spring Security — Multi-tenancy](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/multitenancy.html): trusted AuthenticationManagerResolver patterns.
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): secure configuration injection.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): deny by default, least privilege and object-level authorization.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): secret lifecycle and rotation.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): sensitive credential redaction.
- [Google SRE Book — Handling Overload](https://sre.google/sre-book/handling-overload/): load shedding, overload and retries.
- [Google SRE Workbook — Canarying Releases](https://sre.google/workbook/canarying-releases/): staged rollout and comparison.

> **Ghi nhớ:** **Không có một cơ chế introspection tối ưu cho mọi hệ thống.** Remote synchronous tối ưu freshness nhưng đặt latency và availability lên AS; cache giảm tải nhưng tạo revocation window; gateway tập trung policy nhưng cần trust propagation và chống bypass; push/replicated state giảm remote calls nhưng đòi hỏi event durability, watermark và reconciliation. Hãy bắt đầu từ revoke-to-deny budget, API p99, AS capacity, multi-region topology và threat model. Mọi positive cache phải có absolute expiry/freshness bound; event phải có provenance, ordering, replay và recovery; backend vẫn kiểm audience, tenant, scope và object authorization. **Khi không có verified fresh state, fail closed và không thực hiện protected side effect.**


