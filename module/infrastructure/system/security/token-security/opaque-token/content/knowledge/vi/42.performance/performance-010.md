# Tối ưu đường đi token: tăng hiệu năng OAuth 2.0 opaque access token mà vẫn xác minh an toàn

Một Resource Server (RS) nhận **opaque access token** không thể giả định token chứa những claims tự xác minh như JWT. Với OAuth 2.0, RS thường gửi token qua kênh xác thực đến **Authorization Server (AS)** theo **RFC 7662 Token Introspection** để biết token có `active` không, thuộc audience nào, có scope gì và còn thời hạn bao lâu. Việc này nằm ngay trên **đường đi quan trọng (critical path)** của HTTP request. Nếu mỗi API call đều đồng bộ chờ AS, một AS chậm, một cấu hình kết nối sai hoặc một gateway nhiều tầng có thể khiến toàn bộ ứng dụng chậm dù business logic chỉ xử lý vài mili-giây.

Nhưng tối ưu đường đi token không có nghĩa bỏ bước introspection, tin một header tự khai, cache vô hạn hoặc thay `active:false` bằng “cho qua để bảo đảm uptime”. **Tối ưu hợp lệ phải giảm công việc thừa, số hop và thời gian chờ trên một quyết định bảo mật vẫn đúng**. Các công cụ gồm: định vị bottleneck bằng metrics/traces, cấu hình HTTP/TLS connection pooling và timeout, tránh duplicate verification, caching có TTL tuyệt đối, single-flight cho các lookup đồng thời, quản lý retry/bulkhead, audience/scope admission, giới hạn service-to-service token forwarding và bảo vệ revocation SLO.

Bài thuộc chương **Performance** trong module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** với mục tiêu hiểu opaque access token OAuth 2.0, sự khác biệt với JWT, Resource Server introspection, scope, audience, thời hạn, thu hồi, caching và failure handling. Chủ đề của bài là **“Tối ưu đường đi token”**: xem toàn bộ chuỗi xử lý thay vì tối ưu riêng Redis hoặc riêng một method Spring Security. Ví dụ minh họa sử dụng Java, Spring Security Servlet, Spring Boot, Micrometer, JUnit 5, MockMvc và AS stub; cần kiểm tra compatibility của phiên bản dự án khi đưa vào code thật. Không có SPECIAL_NOTE bổ sung.

> **Bất biến không được phá:** Token không được AS công nhận, sai audience, hết hạn, bị thu hồi ngoài freshness budget hoặc không có proof sender-binding bắt buộc **không được trở thành Authentication hợp lệ**. AS timeout/TLS lỗi/HTTP 401 do credential của chính RS sai là **verification unavailable**, không phải bằng chứng token active hay revoked. Một cải tiến chỉ thành công khi **latency, throughput, AS load, security outcomes và revocation freshness** đều được kiểm.

## 1. Mục tiêu học tập và thước đo hoàn thành

Sau bài này, người học có thể:

1. Vẽ đường đi `Client → Gateway → RS Bearer filter → cache/introspection → policy → controller → downstream`.
2. Đo phần đóng góp của token verification vào p50/p95/p99 API latency mà không cộng percentile sai.
3. Thiết kế latency budget và ước lượng AS concurrency/load từ request rate, cache miss, retry và fan-out.
4. Rút ngắn network time bằng connection reuse, TLS đúng, bounded timeout và request coalescing.
5. Cấu hình Spring Security opaque Resource Server đúng trust boundary; kiểm custom introspector có thực sự được gọi.
6. Thiết kế L1/L2 positive cache với HMAC key, phân vùng issuer/RS caller/audience/policy và absolute TTL không vượt `exp`.
7. Cân bằng cache TTL với **revocation SLO**, tránh sliding TTL, stale-while-revalidate vô hạn và negative-cache AS outage.
8. Tách scope/owner authorization khỏi introspection, không lạm dụng cache để bỏ kiểm object.
9. Chọn service-to-service pattern an toàn: không forward Bearer token sai audience; dùng RFC 8693 Token Exchange khi hợp đồng cho phép.
10. Kiểm thử hiệu năng cùng **fail-closed**, concurrent races, DPoP/mTLS request-level checks và log privacy.

**Definition of done** cho một tối ưu đường đi token:

- Có **baseline lặp lại được**: request rate, p50/p95/p99, AS HTTP attempts/s, cache hit/TTL, dependency errors và revocation lag.
- Có giải thích đo lường bottleneck, **một thay đổi có thể kiểm chứng**, cách rollback và budget rủi ro.
- Không tạo authenticated principal khi `active:false`, sai audience, AS chưa xác minh hoặc binding proof sai.
- Không tăng stale acceptance vượt security SLO dù p95 giảm.
- Không log token/AS secret; không trộn metadata giữa tenants, AS issuers hay Resource Servers.

## 2. Đường đi token cần tối ưu: hai tuyến khác nhau

Phải phân biệt **đường cấp token** và **đường tiêu thụ token**.

```mermaid
flowchart TD
    U["User / service client"] --> G["OAuth grant / authorization"]
    G --> ASI["Authorization Server: issue opaque token"]
    ASI --> C["Client receives access token"]
    C --> TLS["TLS + Authorization: Bearer"]
    TLS --> EDGE["Gateway / WAF / reverse proxy"]
    EDGE --> RS["Resource Server: BearerTokenAuthenticationFilter"]
    RS --> CACHE{"Verified token-state cache?"}
    CACHE -- "Fresh policy-bound hit" --> POL["Audience/expiry/issuer/binding admission"]
    CACHE -- "Miss / expired" --> INT["Authenticated RFC 7662 introspection"]
    INT --> AS["AS authoritative token state"]
    AS --> INT
    INT --> POL
    POL --> SCOPE["Scope + method authorization"]
    SCOPE --> DOMAIN["Tenant/object/business policy"]
    DOMAIN --> API["Controller / business handler"]
    API --> NEXT["Downstream service: own token/audience policy"]
```

**Đường cấp (issuance):** Client thực hiện một OAuth grant như Authorization Code + PKCE hoặc Client Credentials, AS cấp token có lifetime/scope/audience theo policy. Tối ưu đường này không thay được chi phí RS introspection mỗi request.

**Đường sử dụng (verification):** Mỗi protected API request trình credential. RS cần quyết định token có được công nhận tại resource này không rồi mới chạy authorization/business. Đây thường là nơi `opaqueToken` làm tăng latency.

**Đường downstream:** Orders gọi Billing hoặc Inventory có thể cần **access token mới dành cho downstream audience**. Không thể “tối ưu” bằng forward token audience Orders tới Billing và tin Billing sẽ chấp nhận.

## 3. Bản đồ chi phí và điểm có thể quan sát

Một request Bearer đi qua các nhóm chi phí sau:

| Giai đoạn | Chi phí thường thấy | Dấu hiệu bottleneck | Khu vực được tối ưu |
| --- | --- | --- | --- |
| Client → Edge | DNS/TLS/network RTT | p95 vùng địa lý, handshake | Connection reuse, keep-alive, correct endpoint routing |
| Gateway | WAF, routing, header rewrite, authentication nếu có | Edge p99, duplicate AS calls | Tránh double validation sai thiết kế |
| Servlet filter | Parse Authorization, AuthenticationManager | CPU allocations, wrong chain | Matcher/filter profiling, đúng một token resolution |
| L1 cache | Local map/codec/locking | Lock contention, eviction, GC | TTL bound, key, capacity |
| L2 cache | Redis network/serialization | Redis RTT, pool wait, timeouts | Pool sizing, serialization, locality |
| AS HTTP | TCP/TLS, pool wait, AS DB/state lookup | Connection churn, AS p95, 429/5xx | Connection reuse, bounded timeout, load shaping |
| Policy | Audience, exp, issuer, sender proof | Unexpected invalid/policy rejects | Small exact checks, precompiled policy |
| Authorization | Scope/method/object DB lookup | Many domain calls | Batch/domain cache với consistency riêng |
| Downstream | Service fan-out, token exchange | Exploding RPC count | Graph flatten, scoped tokens, timeout budgets |

**Không quy toàn bộ `http.server.requests` vào AS.** Đo riêng từng hop với correlation/tracing đã giảm dữ liệu. Cải thiện cache hit nhưng p99 không giảm có thể vì bottleneck chuyển sang DB hoặc outbound calls.

## 4. Lập latency budget thay vì chỉ đặt target “nhanh”

Một **budget minh họa**, không phải tiêu chuẩn:

| Thành phần | Budget kỳ vọng cho một request có cache hit | Với cache miss |
| --- | ---: | ---: |
| Edge + truyền vào RS | 8 ms | 8 ms |
| Bearer parse/filter | 2 ms | 2 ms |
| L1 cache + key derivation | 1 ms | 1 ms |
| L2 cache | 0 ms nếu L1 hit | 4 ms |
| AS introspection | 0 ms | 45 ms |
| Audience/admission + scope | 2 ms | 2 ms |
| Business + downstream | 28 ms | 28 ms |
| **Tổng đường đi mẫu** | **41 ms** | **90 ms** |

Đây là **phép cộng số đo minh họa của cùng loại đường đi**, không phải cộng p95 từng dependency để có p95 tổng. **Percentile không cộng tuyến tính**: các thành phần có tương quan và phân bố khác nhau, nên `p95(A+B)` nhìn chung khác `p95(A)+p95(B)`. Đo **p95/p99 end-to-end trên các request thật**, và trace waterfall để xác định contributor.

**SLO nên gắn cả kết quả bảo mật:** ví dụ p95 API dưới một budget đã duyệt, p99 không vượt ngưỡng; **revocation commit-to-denial** dưới một SLO riêng. Không giảm p95 bằng cách tăng TTL khiến SLO revoke bị phá.

## 5. Baseline: các metric tối thiểu trước khi sửa code

| Metric | Câu hỏi trả lời | Lưu ý |
| --- | --- | --- |
| `http.server.requests` | End-to-end latency/status theo route template | Không log object ID/token |
| `oauth.introspection.resolution.total{source,outcome}` | Bao nhiêu logical verifications được giải quyết ở đâu? | Đếm một lần |
| `oauth.introspection.cache.lookups{tier,result,state}` | L1/L2 hit/miss/expired/error như thế nào? | GET operations, không phải requests |
| `oauth.introspection.as.http.attempts{outcome}` | Có bao nhiêu HTTP calls thật đến AS? | Retry tính riêng |
| `oauth.introspection.as.duration` | AS RTT/connection pool wait | Xem histograms p95/p99 |
| `oauth.introspection.singleflight.join` | Bao nhiêu requests cùng chờ một verification? | Join không phải cache hit |
| `oauth.introspection.policy.denied{reason}` | Wrong audience, expired, issuer mismatch? | Enum low-cardinality |
| `oauth.revocation.lag` | AS revoke đến RS cuối cùng từ chối lâu bao nhiêu? | Synthetic probes, clock/region |
| `oauth.introspection.dependency.error` | AS 401 caller auth, 429/5xx, TLS/timeout | Không nhầm token inactive |
| `oauth.introspection.cache.entry.invalid` | Context/schema/expiry sai | Security alert |

**Micrometer/Prometheus tags chỉ chứa enum và deployment IDs cố định** như RS name/region/AS cluster, không chứa raw token, fingerprint HMAC, `sub`, email, `client_id` không giới hạn, Authorization header hay full URL.

**Benchmark baseline ít nhất có:** low/high traffic, cold/warm cache, normal AS latency, slow AS, AS unavailable, Redis unavailable và revoke probe. Phải có cả “request thành công” lẫn “request bị deny”.

## 6. Client: giảm request thừa trước khi token đến RS

Không phải mọi cải tiến đều ở server. Client làm tăng tải introspection khi:

- Gửi **cùng request nhiều lần** do retry không bounded sau 401.
- Mỗi HTTP call xin access token hoàn toàn mới mặc dù token cũ còn hợp lệ theo client policy.
- Xin token sai `resource`, nhận 401 wrong audience rồi refresh lại cùng scope/audience lỗi.
- Dùng token ở URI query làm rò rỉ credential trong logs/history/referrer.
- Gọi fan-out 10 endpoints nhỏ thay vì thiết kế batch/bounded concurrent calls.

**Client-side best practices có điều kiện:**

1. **Gửi Bearer qua `Authorization` header trên TLS**, không dùng query string; RFC 9700 yêu cầu không truyền access token qua URI query.
2. Tái dùng access token **đúng audience/scope/lifetime**, nhưng không dùng token sau khi biết đã revoke/invalid; không tự sửa scopes phía client.
3. Gộp concurrent refresh/token acquisition có cùng grant/context bằng bounded single-flight, tránh refresh stampede.
4. Với 401 `invalid_token`: làm mới/ủy quyền lại **theo chính sách và giới hạn số lần**; không retry vô hạn.
5. Với 403 `insufficient_scope`: refresh token cũ có thể không đủ; cần grant/scope authorization hợp lệ, không brute-force.
6. Với 503 verification unavailable: bounded retry/backoff theo `Retry-After` nếu có, tránh bắt user login lại vô ích.
7. Không gửi một token audience A sang resource B để “thử”.

**Đừng tối ưu bằng cache token trong chỗ không an toàn** như plaintext logs, browser localStorage nếu threat model của ứng dụng không chấp nhận XSS risk, hoặc shared storage giữa tenants. Cache **token acquisition** phía client khác cache **token introspection** phía RS.

## 7. Gateway: tối ưu hop nhưng không tạo cửa hậu trust

Một gateway có thể terminate TLS, rate limit, route request, hoặc thậm chí xác thực token trước backend. Có hai mô hình:

| Mô hình | Ưu điểm | Điều cần test |
| --- | --- | --- |
| **Backend RS tự introspect** | Mỗi resource tự enforce audience/scope | Không bị bypass qua direct backend |
| **Gateway xác thực rồi gửi trusted assertion** | Có thể tránh duplicate introspection ở backend | Assert cryptographically trusted issuer, audience, expiry, mTLS/private transport; strip client-injected headers |

**Anti-pattern:** Gateway introspect token rồi backend lại introspect cùng token trong **cùng một request**, dẫn tới hai AS calls mà không tăng security rõ ràng — *nhưng bỏ một lớp* chỉ an toàn nếu có **hợp đồng truyền identity đáng tin** thay thế. Một header `X-Authenticated-User` do client tùy ý gửi **không đủ**.

**Tối ưu trước khi giảm kiểm tra:** instrument số introspections ở gateway và backend; xác minh trust boundary, direct-backend access control, policy ownership, caller- vs resource-specific metadata. Không “tin gateway” chỉ vì nó nằm cùng VPC.

## 8. Spring Security: tránh lọc trùng, chain sai và kiểm token hai lần

Servlet Resource Server thường đi qua:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant F as BearerTokenAuthenticationFilter
    participant AP as OpaqueTokenAuthenticationProvider
    participant INT as OpaqueTokenIntrospector
    participant AS as AS
    participant AUTH as AuthorizationManager
    participant API as Controller
    C->>F: Authorization Bearer T
    F->>AP: authenticate(BearerTokenAuthenticationToken)
    AP->>INT: introspect(T)
    INT->>AS: RFC7662 POST introspect (on miss)
    AS-->>INT: active=true, aud, scope, exp
    INT-->>AP: OAuth2AuthenticatedPrincipal
    AP-->>F: BearerTokenAuthentication
    F->>AUTH: SecurityContext Authentication
    AUTH-->>API: authorized only after scope/policy
```

**Nhiều `SecurityFilterChain`** có thể khiến matcher/order route sai:

- Protected path bị `permitAll()` do chain khác match trước: nhanh nhưng sai bảo mật.
- Custom `OncePerRequestFilter` gọi AS thủ công, rồi Spring Bearer filter gọi lại: duplicate verification.
- Service method gọi `introspect(rawToken)` nhiều lần cho cùng request mà `SecurityContext` đã có verified Authentication: work thừa.
- Test `with(opaqueToken())` cho 200 nhưng production introspection đang lỗi: test không chứng minh actual pipeline.

**Cách an toàn:** dùng Spring Security chain/resource server theo chuẩn, kiểm token-level policy ở introspector, scope ở authorization rules và object owner ở domain layer. Đừng bỏ qua user/object authorization khi principal lấy từ cache.

## 9. BearerTokenResolver: parse một lần, không nới giao thức

`BearerTokenAuthenticationFilter` thường dùng `DefaultBearerTokenResolver` để đọc token từ `Authorization: Bearer ...`. Đây là phần nhỏ so với AS RTT, nhưng lỗi parsing có thể tạo nhiều bước kiểm hoặc rò token.

**Test request header:**

| Input | Outcome an toàn |
| --- | --- |
| `Authorization: Bearer T_OPAQUE` | Một token candidate đi vào verification |
| Không Authorization | Challenge 401 cho protected route; không gọi AS |
| Duplicate/malformed Authorization | Reject ambiguity; không hỏi AS vô ích |
| Bearer trong header và `access_token` query/body | Reject multiple presentation methods theo policy |
| Token trong URI query | Không chấp nhận trong Bearer-only policy; tránh leakage |
| Authorization quá dài | Bounded HTTP/header size; không cache/log raw token |
| `Basic`/other scheme tại API Bearer-only | Không tự coi là opaque token |

**Không thêm regex/JSON decoding phức tạp cho opaque token**: opaque token là chuỗi không tự mô tả, không cần phân tích như JWT. Tránh lặp lại normalization vì token **case-sensitive và byte-sensitive**: trim/URL-decode sai có thể làm credential khác nguyên bản.

## 10. Introspection: AS là nguồn trạng thái, HTTP 200 không đồng nghĩa active

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <orders-rs-introspection-credential>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=T_ORDER_SYNTHETIC&token_type_hint=access_token
```

AS có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":true,"aud":"orders-api","scope":"orders.read","exp":1999999999,"sub":"user-42"}
```

Hoặc:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

**RFC 7662:** `active` là Boolean bắt buộc; các metadata `aud/scope/exp/sub` là tùy chọn theo AS contract. **AS HTTP 200 với `active:false` là token bị từ chối**, không được tối ưu bằng chỉ kiểm HTTP status.

**AS HTTP 401** do RS Basic/mTLS caller credential sai là lỗi **AS caller authentication**, không có token verdict. Không ghi nó vào negative cache hay bảo client refresh token hết lần này đến lần khác.

**AS timeout, TLS error, HTTP 429/5xx** là verification unavailable: không tạo default principal. Nếu cần custom HTTP 503 cho client, tích hợp failure handler/entry point phù hợp và test; **đừng khẳng định mọi Spring Security version mặc định map thành 503**.

## 11. Audience và scope: việc kiểm rẻ không được bị cache bỏ qua

Trước khi tối ưu, xác định các điều kiện token admission:

| Policy | Dữ liệu tin cậy | Khi nào áp? |
| --- | --- | --- |
| `active` | AS RFC7662 hoặc verified cache còn hạn | Trước tạo Authentication |
| `aud` | AS metadata, so với trusted RS expected audience | Mỗi lần principal được nhận, kể cả cache hit |
| `exp` | AS timestamp theo contract | Không dùng cached positive sau exp |
| `iss`/AS routing | Trusted server config, không `X-Issuer` | Trước chọn delegate/cache namespace |
| `scope` | AS-granted scopes | Khi kiểm operation authorization |
| `client_id`/subject | Verified metadata, loại grant | Theo client/user policy |
| `tenant/object owner` | Trusted mapping/database | Mỗi operation hoặc cache riêng có consistency rõ |
| `cnf` + PoP proof | AS metadata + current HTTP DPoP/mTLS proof | **Mỗi request** |

**Không tối ưu bằng cache một quyết định “đã được đọc order-42” cùng token** nếu owner/tenant/order state có thể thay đổi. Token authentication và object authorization có vòng đời khác nhau.

**Audience đúng không thay scope; scope đúng không thay object owner.** Một cached principal với `SCOPE_orders.read` vẫn có thể nhận 403 khi truy cập order thuộc tenant khác.

## 12. Connection reuse và TLS: tối ưu network hop trước khi tăng cache TTL

AS introspection là outbound HTTP tới dependency quan trọng. Một số chi phí thường gặp:

- **DNS lookup** lặp lại hoặc stale DNS sau failover.
- **TCP connection establish** mỗi lần gọi.
- **TLS handshake** không reuse connection/session.
- **Connection pool wait** do pool quá nhỏ hoặc connection leak.
- **Idle connection** bị proxy/NAT đóng nhưng client reuse sai.
- **Client authentication** tại AS (Basic/mTLS) và AS state/DB lookup.
- **Serialization/JSON parse** và blocking thread trên RS.

**Thứ tự tối ưu thường có lợi:**

1. Bảo đảm HTTPS, xác minh certificate hostname/CA, đúng SNI/mTLS contract.
2. Dùng **connection pooling/keep-alive** trong HTTP client thực sự của introspector, thay vì tạo client mới mỗi request.
3. Đặt **connect/read/overall request timeouts** theo end-to-end budget, có nghĩa rõ.
4. Tách các connection pools cho AS và business downstream; không để một pool nóng chiếm hết threads.
5. Theo dõi pool pending/acquired/leased/idle, AS errors và p99.
6. Hỗ trợ HTTP/2 nếu client/AS/proxy tương thích và đo được lợi ích, không giả định nó tự giảm latency.
7. Hạn chế retries gây khuếch đại tải khi AS chậm; xem `Retry-After`/429 policy.

**Không bỏ TLS validation để tăng tốc**. Một kết nối bị MITM có thể sửa introspection response và cấp quyền trái phép; performance gain không biện minh.

## 13. Timeout và retry budget: “thử lại” có thể làm AS nghẽn hơn

Mỗi outbound AS introspection request cần **deadline hữu hạn**. Không dùng read timeout 60 giây khi p99 API SLO chỉ cho phép vài trăm mili-giây. Nên suy timeout từ budget của toàn request:

```text
requestDeadline = time the outer HTTP request must finish
remainingBudget = requestDeadline - now
ASAllowedBudget = MIN(remainingBudget - nonASReserve, configuredAsMax)

connectTimeout <= ASAllowedBudget
overallAsRequestTimeout <= ASAllowedBudget
retry only when:
  - failure is transient and retriable under AS policy,
  - remaining budget can absorb another attempt plus backoff,
  - retry volume is bounded and safe,
  - no fail-open/alternate untrusted AS fallback.
```

**Connect timeout** đo thời gian thiết lập kết nối, **read/response timeout** đo chờ phản hồi và **overall deadline** bao toàn bộ attempt theo client hỗ trợ. Chỉ đặt connect timeout mà không đặt read timeout có thể khiến servlet worker treo khi AS nhận kết nối nhưng không trả body.

### Retry decision table

| AS result | Retry ngay? | Lý do |
| --- | --- | --- |
| `HTTP 200 active:true` | **Không** | Đã có verdict, áp policy |
| `HTTP 200 active:false` | **Không** | Không phải outage; retry có thể gây DoS |
| `HTTP 401 invalid_client` | **Không** | Sai RS credential, retry cùng secret không giải quyết |
| `HTTP 403` caller permission | Thường **không** | Không thử caller credential khác để vượt hạn |
| `HTTP 429` | Có thể, bounded và theo `Retry-After` | Phải không vượt request deadline |
| `HTTP 500/502/503/504` | Có thể retry tối đa nhỏ theo policy | AS có thể đang overload; exponential backoff + jitter |
| Connect reset / transient network failure | Có thể bounded retry | Không đẩy token sang issuer khác |
| TLS hostname/cert validation fail | **Không** | Không disable TLS hoặc fail open |
| Malformed JSON / `active` sai kiểu | **Không** trong cùng request thường | Protocol/data contract failure |

**RFC 7662 introspection là POST**, dù truy vấn về bản chất không tạo grant state theo contract AS, **không tự giả mọi HTTP retry là an toàn**: có AS rate limit/audit/side effects, adapter cần policy rõ. Chỉ retry ở **một lớp** để tránh “client 3 lần × proxy 3 lần × adapter 3 lần” thành 27 AS attempts.

## 14. Concurrency budget và định luật Little

**Định luật Little** áp dụng gần đúng cho một hệ ổn định:

\[
L \approx \lambda W
\]

Trong đó `L` là số yêu cầu đồng thời đang chờ/xử lý, `λ` là throughput requests/second và `W` là thời gian trung bình theo giây. Ví dụ **giả định** RS còn 500 AS calls/s với AS mean response 40 ms:

\[
L_{\mathrm{AS}} \approx 500 \times 0.040 = 20
\]

Khoảng **20 concurrent in-flight AS requests** là giá trị trung bình theo giả định trên, **không phải max pool size bắt buộc**. Phải có headroom cho burst, p99, connection churn và AS capacity. Nếu AS latency tăng lên 200 ms khi load giữ 500 req/s:

\[
L_{\mathrm{AS}} \approx 500 \times 0.200 = 100
\]

Số connections/threads chờ tăng gấp 5, có thể tạo queueing feedback loop. Trước khi “tăng thread pool vô hạn”, cần đặt:

- **Concurrency limit/bulkhead** cho AS calls theo deployment.
- **Bounded queue** và clear fast-fail policy khi hết budget.
- Rate limit/overload control trước khi AS sụp.
- Metric `pool.pending`, `pool.leased`, `AS in_flight` và timeout rate.
- Giới hạn retry volume và dùng backoff/jitter.
- Không dùng semaphore cho toàn request khiến một dependency monopolize mọi threads.

**Spring MVC Servlet thường dùng blocking threads** khi gọi introspection. Một HTTP client non-blocking **không tự biến toàn bộ Spring Security Servlet path thành non-blocking** nếu phía trên chờ `.block()` hoặc adapter đồng bộ; test thread usage trên stack thực.

## 15. Khi nào nên thêm L1 cache, khi nào L2 cache?

**L1 in-process** có RTT rất thấp, nhưng mỗi pod giữ snapshot riêng. **L2 Redis** chia sẻ cache giữa pods, giúp tăng hit rate khi load-balancer thay pod, nhưng thêm network hop, serialization và rủi ro phân vùng context.

| Tiêu chí | L1 | L2 |
| --- | --- | --- |
| Độ trễ | Thường thấp hơn | Network + serialization |
| Chia sẻ pods | Không | Có |
| Cold start/deploy | Mỗi pod cold riêng | L2 có thể warm |
| Capacity | Giới hạn JVM/container | Cluster shared memory |
| Revocation invalidate | Broadcast tới từng pod | Invalidate shared record (nhưng L1 vẫn còn) |
| Consistency | Mỗi pod stale window riêng | Replication/failover risk |
| Failure | L1 heap pressure/GC | Redis connection/timeout/circuit |
| Complexity | Tương đối thấp | Caller/issuer namespace, ACL/TLS, tracing |

**Quyết định theo đo lường:**

1. Nếu token reuse trong cùng RS pod cao, AS healthy và revocation budget chặt, **L1 TTL ngắn** có thể đủ.
2. Nếu request phân tán nhiều pods, token reuse giữa pods cao và Redis p95 thấp, thêm L2 có thể có lợi.
3. Nếu AS rất nhanh, tokens hầu hết one-shot hoặc negative traffic bị spam, thêm Redis có thể **tăng** latency.
4. Nếu hệ thống yêu cầu revoke cực nhanh, cần authoritative revoke/invalidation protocol; không giải bài toán bằng cache hit optimization.

**Không bật L2 chỉ vì thấy Redis sẵn có.** Benchmark trước/sau và đo **AS outbound calls, p99 request, Redis p99, memory, revoke lag**.

## 16. Phân loại cache result chính xác: hit không phải authenticated

Định nghĩa các outcomes cho mỗi cache GET:

| Result | Ý nghĩa | Có phải verified usable hit? |
| --- | --- | --- |
| `positive_hit` | Có metadata `active:true` verified còn TTL, context/policy hợp lệ | Có, còn kiểm audience/scope/object |
| `negative_hit` | Có verified `active:false` còn negative TTL | Có về mặt cache, nhưng **deny authentication** |
| `miss` | Không có key | Không |
| `expired` | Có record nhưng quá absolute TTL hoặc `exp` | Không |
| `invalid_entry` | Cache value sai issuer/caller/resource/policy/schema/integrity | Không |
| `error` | Cache backend không phản hồi/permission error | Không, **khác miss** |
| `bypass` | Policy chủ động không đọc cache | Không tạo GET |
| `coalesced` | Chờ verified result của request đang chạy | Không phải cache hit nếu chưa GET hit |

**Một request có thể L1 miss rồi L2 hit.** Đếm một L1 lookup miss và một L2 lookup hit, nhưng **chỉ một logical verification resolution**. Nếu thống kê tỷ lệ hit end-to-end, mẫu số là logical verifications đủ điều kiện, không phải tổng L1 + L2 GETs.

**Positive hit còn có thể tạo HTTP 403** do thiếu scope hoặc object authorization. Không đo `hit` như số request được cấp phép.

## 17. Khóa cache: HMAC token và phân vùng trusted context

Một cached response chỉ đúng trong **ngữ cảnh AS issuer, introspection caller, expected resource/policy**. RFC 7662 cho phép AS trả metadata khác nhau cho những protected resources/callers; cùng token có thể active tại Orders nhưng `active:false` tại Billing.

```text
keyNamespace = (
   trustedIssuerId,
   authenticatedIntrospectionCallerId,
   expectedResourceId,
   admissionPolicyVersion
)

tokenFingerprint = HMAC-SHA256(secretCacheKey, rawOpaqueToken)
cacheKey = canonicalEncode(keyNamespace) + ":" + base64url(tokenFingerprint)
```

**Không dùng raw token làm Redis key**, không dùng `principal.getName()`/`sub` hoặc Java `hashCode()`, không tạo key từ một `X-Issuer`/`X-Audience` do client gửi.

### Context isolation tests

| Tình huống | Kỳ vọng |
| --- | --- |
| T1 Orders RS caller → L2 positive | Orders có thể dùng nếu aud/policy đúng |
| Cùng T1 ở Billing | Billing **không** reuse Orders projection |
| Hai RS vô tình dùng chung caller credential | ExpectedResourceId vẫn phân tách |
| Token T1/T2 cùng user, scope khác | Khác HMAC fingerprint |
| Hai AS có cùng literal token string | Issuer namespace khác |
| Policy v1 → v2 | Không dùng cached mapped authorities của v1 nếu policy khác |
| Redis trả sai context/schema | Không tạo principal; alert invalid_entry |

HMAC key secret cần được bảo vệ và có **rotation strategy**. Fingerprint cũng không phù hợp làm log/metric label: nó có thể liên kết requests và tạo high-cardinality. Redis cần **TLS, ACL, bounded retention, validated codec**; HMAC cache key **không tự bảo vệ cache value bị giả mạo**.

## 18. TTL tuyệt đối, `exp` và revocation freshness

AS có thể trả `exp` (Unix seconds, RFC 7662 optional). Nếu có `exp`, **không cache introspection response quá thời điểm token hết hạn**. TTL thực tế còn bị ràng buộc bởi max positive TTL và revocation SLO:

```text
firstVerifiedAt = clock.now() after valid AS response
tokenExpiresAt = exp (when supplied)
policyDeadline = firstVerifiedAt + configuredMaxPositiveTtl
revocationBudgetDeadline = firstVerifiedAt + cacheShareOfRevocationSlo

cacheDeadline = MIN(tokenExpiresAt - safeClockSkew,
                    policyDeadline,
                    revocationBudgetDeadline)
```

**Không tự cộng p95 AS latency, event lag và cache TTL thành “max revoke lag”.** SLO thật còn có AS replica propagation, cross-region invalidation, in-flight requests, clock drift và client retries. Đo **commit revoke → RS cuối cùng từ chối** bằng synthetic test.

### Anti-pattern sliding TTL

```text
first verified at t=0; max positive TTL=5s
hit at t=4 => BUG: reset TTL to expire at t=9
hit at t=8 => BUG: reset TTL to expire at t=13
...
=> Token bị revoke tại AS có thể vẫn được chấp nhận mãi.
```

**TTL phải tính từ verified evidence**, không kéo dài chỉ vì reuse. Nếu `exp` không có mà AS contract của RS yêu cầu expiry để cache an toàn, **bỏ positive cache** hoặc fail-closed theo policy; không giả “token không bao giờ hết hạn”.

## 19. Positive cache, negative cache và cardinality attacks

**Positive cache** lưu verified metadata của token được AS công nhận. **Negative cache** nếu bật lưu denial `active:false` trong TTL ngắn để giảm AS queries lặp lại token sai. Hai loại cần metric/policy khác nhau.

| Điểm | Positive | Negative |
| --- | --- | --- |
| Nguồn | AS authenticated introspection `active:true` | AS authenticated introspection `active:false` |
| Outcome | Verified principal để kiểm policy | Deny token |
| TTL | Không vượt `exp`/revoke SLO | Ngắn, bounded, theo AS contract |
| Kích thước | Có capacity limit | Cần anti-pollution, admission/rate-limit |
| Cache error | Revalidate AS hoặc fail-closed | Revalidate AS hoặc deny theo policy |
| Cache AS timeout | **Không** tạo positive | **Không** tạo negative |
| Keys | Token HMAC + caller/resource/policy | Tách tenant/issuer/caller context |

**Negative-cache pollution:** attacker gửi hàng triệu random tokens, mỗi token chỉ xuất hiện một lần. Nếu lưu mọi `active:false` vô hạn, memory/Redis bị đầy và eviction positive entries có thể làm AS load tăng. Dùng bounded capacity, max negative TTL, admission threshold, rate limits và metrics riêng.

**Không lưu `401 invalid_client` của AS như `active:false`**: đó là lỗi credential introspection của RS, không chứng minh user token invalid.

## 20. Single-flight: giảm AS calls khi cùng token miss đồng thời

Khi nhiều requests cùng token/context đến lúc cache hết hạn, tất cả có thể đồng thời gọi AS. **Single-flight** tạo một **leader** thực hiện introspection và nhiều **followers** chờ kết quả:

```mermaid
sequenceDiagram
    autonumber
    participant A as Request A - leader
    participant B as Request B - follower
    participant C as Request C - follower
    participant M as In-flight map
    participant AS as Authorization Server
    A->>M: Claim key(K)
    M-->>A: Leader
    B->>M: Join key(K)
    C->>M: Join key(K)
    A->>AS: Introspect token once
    AS-->>A: active=true/false or dependency failure
    A->>M: Complete, remove in-flight entry
    M-->>B: Same verified result/exception
    M-->>C: Same verified result/exception
```

**Single-flight không phải cache hit**: không tái sử dụng stored result; nó chia sẻ một **in-flight verification**. Metric nên tách `coalesced_join` và AS calls thực. AS 200 `active:false` phải khiến **tất cả followers** deny; AS outage phải khiến tất cả fail-closed.

### Các rủi ro riêng

- **Key theo `sub`** là sai, vì hai token cùng subject có thể khác aud/scope/expiry.
- Không gộp Orders với Billing khi AS caller-specific metadata khác.
- **Unbounded in-flight map** bị attacker gửi vô hạn token khác nhau làm đầy memory.
- Follower chờ không có timeout/không cleanup khi leader fail.
- Double-complete future, timeout race và cancellation làm request treo.
- Follower retry từ một leader đã thất bại, tạo retry stampede.
- In-flight sharing **không tự kéo dài cache TTL**; verifiedAt gắn với AS evidence.

**Không giải single-flight bằng global synchronized lock** nếu nó serialize **mọi token**, làm latency tăng mạnh và tạo DoS vector.

## 21. L1/L2 cache invalidation, stale fill và distributed races

Một tình huống dễ bỏ sót:

```mermaid
sequenceDiagram
    autonumber
    participant A as RS pod A
    participant AS as AS
    participant E as Revocation event
    participant REDIS as Redis
    participant B as RS pod B
    A->>AS: Introspect T (before revoke)
    AS-->>A: active=true
    AS->>AS: Commit revoke(T)
    AS-->>E: Revoke event
    E->>REDIS: Invalidate T; bump generation
    A->>REDIS: Late SET positive T with old generation
    Note over REDIS: Conditional SET/CAS must reject stale fill
    B->>REDIS: Lookup T
    REDIS-->>B: No resurrected positive after event
```

**Nếu cần invalidation mạnh**, test:

1. A lấy snapshot generation `g0` và gọi AS; giữ response trước cache write.
2. Revoke ở AS; consumer cập nhật generation/tombstone `g1` atomically.
3. A cố ghi `active:true` với `g0`.
4. CAS/fencing từ chối write; không phục hồi positive record.
5. B không đọc stale positive sau khi event đã được áp dụng.

**Giới hạn:** CAS không bảo đảm instantaneous global revoke nếu event chưa đến một region, AS replica chậm hoặc có request đã vượt admission. Test commit-to-last-denial SLO thực tế. Nếu Redis failover phục hồi record cũ, **absolute deadline và revoke/tombstone policy** vẫn phải được tôn trọng.

## 22. Tối ưu cache có thể làm đường đi chậm hơn

Giả sử AS ở cùng region trả lời p50=5ms, Redis L2 p50=4ms (chưa tính HMAC, JSON encode/decode). Nếu token churn cao, mỗi miss tạo **Redis GET + AS HTTP + Redis PUT**, có thể chậm hơn introspect trực tiếp.

### So sánh đơn giản

```text
No L2 cache:
  AS request = 5 ms

L2 miss:
  Redis GET = 4 ms
  AS request = 5 ms
  Redis PUT = 4 ms
  Total on critical path = 13 ms

L2 hit:
  Redis GET = 4 ms
  Total = 4 ms
```

Đây là **đơn giản hóa chi phí nối tiếp**, không phải p95/p99 thực; cache write có thể được tách khỏi critical path nếu vẫn bảo vệ ordering/invalidation và error handling. Đừng đưa write ra async queue mà vô tình làm late positive write sau revoke.

Với xác suất hit L2 là `h`, chi phí bình quân mô hình trên:

\[
E[T_{\mathrm{withL2}}] \approx 4h+13(1-h)=13-9h\ \mathrm{ms}
\]

Muốn thấp hơn 5ms theo giả định tuyến tính:

\[
13-9h < 5 \Rightarrow h > \frac{8}{9}\approx 88.9\%
\]

**Kết luận chỉ áp dụng cho các giả định trên**; ngoài đời cần tính network variance, Redis/AS connection pools, negative cache, coalescing, load backpressure, egress cost và security SLO. Cache có thể đáng dùng dù latency mean không giảm nếu giúp AS tránh quá tải ở peak, nhưng phải chứng minh.

## 23. Java: sinh HMAC cache key từ context đáng tin

Ví dụ sau dùng Java 17 và chỉ tạo **key**; không tự phát minh token validator hay authority. Từng trường trong context phải được lấy từ **trusted deployment configuration**, không nhận từ HTTP headers/claims chưa xác minh.

```java
package example.security;

import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.util.Base64;
import java.util.Objects;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class ScopedTokenKey {
    private final String namespace;
    private final byte[] hmacSecret;

    public ScopedTokenKey(
            String trustedIssuerId, String introspectionCallerId,
            String expectedResourceId, String policyVersion,
            byte[] hmacSecret) {
        this.namespace = safe(trustedIssuerId) + "."
            + safe(introspectionCallerId) + "."
            + safe(expectedResourceId) + "."
            + safe(policyVersion);
        if (hmacSecret == null || hmacSecret.length < 32) {
            throw new IllegalArgumentException("Strong HMAC secret required");
        }
        this.hmacSecret = hmacSecret.clone();
    }

    private static String safe(String id) {
        if (id == null || !id.matches("[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException("Invalid trusted identifier");
        }
        return id;
    }

    public String forToken(String rawOpaqueToken) {
        Objects.requireNonNull(rawOpaqueToken);
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(hmacSecret, "HmacSHA256"));
            byte[] digest = mac.doFinal(
                rawOpaqueToken.getBytes(StandardCharsets.UTF_8));
            return namespace + ":" + Base64.getUrlEncoder()
                .withoutPadding().encodeToString(digest);
        } catch (GeneralSecurityException e) {
            throw new IllegalStateException("HMAC unavailable", e);
        }
    }
}
```

**Chú ý:**

- `Mac` được tạo theo call, không chia sẻ một instance không thread-safe giữa threads.
- HMAC secret được clone nhưng **không có code lifecycle/zeroization/rotation** trong ví dụ. Sử dụng secret manager, rollout key version và purge/cache namespace theo kế hoạch.
- Các identifier bị giới hạn charset và length để namespace không mơ hồ. Trong hệ thống có URI issuer dài, map nó thành **server-configured issuer ID** thay vì đưa raw user-supplied URL vào key.
- Không log key/fingerprint: HMAC giúp key không trực tiếp là Bearer credential, **không** biến nó thành dữ liệu vô hại.
- HMAC key không xác minh AS verdict; chỉ phục vụ lookup. Cache payload vẫn cần nguồn gốc, schema, expiry, ACL/TLS và policy checks.

## 24. Java: positive cache decorator có audience + absolute deadline

Một implementation **minh họa có hợp đồng rõ** cho L1 hoặc L2 positive cache. Nó chỉ **giảm AS calls khi có verified positive entry fresh**, không triển khai negative caching, single-flight, client retry hay Redis protocol. Các phần này thuộc adapter khác.

```java
package example.security;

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

public final class BoundedPositiveIntrospector
        implements OpaqueTokenIntrospector {

    public record Entry(
            String contextId,
            OAuth2AuthenticatedPrincipal principal,
            Instant verifiedAt,
            Instant deadline) {
        public Entry {
            Objects.requireNonNull(contextId);
            Objects.requireNonNull(principal);
            Objects.requireNonNull(verifiedAt);
            Objects.requireNonNull(deadline);
        }
    }

    public interface PositiveCache {
        Optional<Entry> get(String opaqueHmacKey);
        void put(String opaqueHmacKey, Entry verifiedEntry);
    }

    // Chỉ thể hiện lỗi backend có thể được fallback ở cache OPTIONAL.
    public static final class CacheTransportFailure extends RuntimeException {
        public CacheTransportFailure(String message) { super(message); }
    }

    private final OpaqueTokenIntrospector asDelegate;
    private final PositiveCache cache;
    private final ScopedTokenKey keyer;
    private final String contextId;
    private final String expectedAudience;
    private final Clock clock;
    private final Duration positiveTtl;

    public BoundedPositiveIntrospector(
            OpaqueTokenIntrospector asDelegate,
            PositiveCache cache, ScopedTokenKey keyer,
            String contextId, String expectedAudience,
            Clock clock, Duration positiveTtl) {
        this.asDelegate = Objects.requireNonNull(asDelegate);
        this.cache = Objects.requireNonNull(cache);
        this.keyer = Objects.requireNonNull(keyer);
        this.contextId = Objects.requireNonNull(contextId);
        this.expectedAudience = Objects.requireNonNull(expectedAudience);
        this.clock = Objects.requireNonNull(clock);
        if (contextId.isBlank() || expectedAudience.isBlank()
                || positiveTtl == null || positiveTtl.isZero()
                || positiveTtl.isNegative()) {
            throw new IllegalArgumentException("Invalid cache context or TTL");
        }
        this.positiveTtl = positiveTtl;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        String key = keyer.forToken(token);
        Optional<Entry> candidate = Optional.empty();
        try {
            candidate = cache.get(key);
        } catch (CacheTransportFailure offline) {
            // Cache chỉ là optional optimization; revalidate tại AS.
            // Nếu Redis là REQUIRED revocation ledger: KHÔNG fallback này.
        }

        if (candidate.isPresent()) {
            Entry e = candidate.get();
            if (!contextId.equals(e.contextId())) {
                throw new OAuth2IntrospectionException(
                    "Cached context mismatch");
            }
            Instant now = clock.instant();
            if (now.isBefore(e.deadline())) {
                // Không bỏ audience/exp checks khi hit.
                checkVerifiedPrincipal(e.principal(), now);
                return e.principal();
            }
        }

        // Delegate phải là AS-backed verifier trusted / verified cache,
        // không phải parser của raw token string.
        OAuth2AuthenticatedPrincipal p = asDelegate.introspect(token);
        Instant now = clock.instant();
        checkVerifiedPrincipal(p, now);

        Instant exp = expirationOf(p);
        // Nếu exp không có, bỏ positive cache; vẫn có thể auth nếu
        // AS contract cho phép principal active mà không yêu cầu exp.
        if (exp != null) {
            Instant maxTtlDeadline = now.plus(positiveTtl);
            Instant deadline = exp.isBefore(maxTtlDeadline)
                ? exp : maxTtlDeadline;
            if (now.isBefore(deadline)) {
                Entry safe = new Entry(contextId, p, now, deadline);
                try {
                    cache.put(key, safe);
                } catch (CacheTransportFailure offline) {
                    // Không làm một verified token thành fail-open:
                    // AS đã xác minh, cache write chỉ là optimization.
                }
            }
        }
        return p;
    }

    private void checkVerifiedPrincipal(
            OAuth2AuthenticatedPrincipal p, Instant now) {
        if (p == null) {
            throw new OAuth2IntrospectionException(
                "Verifier returned no principal");
        }
        Object aud = p.getAttribute("aud");
        boolean allowed = false;
        if (aud instanceof String s) {
            allowed = expectedAudience.equals(s);
        } else if (aud instanceof Collection<?> values
                && !values.isEmpty()) {
            allowed = values.stream().allMatch(v ->
                v instanceof String s && !s.isBlank())
                && values.contains(expectedAudience);
        }
        if (!allowed) {
            throw new BadOpaqueTokenException(
                "Token not valid for resource");
        }
        Instant exp = expirationOf(p);
        if (exp != null && !now.isBefore(exp)) {
            throw new BadOpaqueTokenException("Expired access token");
        }
    }

    private Instant expirationOf(OAuth2AuthenticatedPrincipal p) {
        Object raw = p.getAttribute("exp");
        if (raw == null) return null;
        if (raw instanceof Instant instant) return instant;
        if (raw instanceof Long seconds) {
            return Instant.ofEpochSecond(seconds);
        }
        if (raw instanceof Integer seconds) {
            return Instant.ofEpochSecond(seconds.longValue());
        }
        throw new OAuth2IntrospectionException(
            "Malformed token expiration metadata");
    }
}
```

### Ranh giới của mã minh họa

- `Entry` giữ tham chiếu `OAuth2AuthenticatedPrincipal`. **Production phải freeze/copy verified attributes, authorities, nested structures** đủ sâu, tránh một request sửa principal dùng chung; validate codec/schema và bảo vệ dữ liệu trong L2.
- `contextId` là một định danh trusted đại diện **issuer/RS caller/expected resource/policy version**; các thành phần cần được encode/canonicalize và đối chiếu với `ScopedTokenKey` tương ứng. `contextId` string đơn thuần **không có MAC**, nên dùng Redis ACL/TLS và integrity policy nếu backend có thể bị can thiệp.
- Chỉ bắt `CacheTransportFailure` để fallback khi cache là **optional**. Không bắt mọi RuntimeException rồi bỏ qua **corrupt context**, vì như vậy có thể che data-integrity incident.
- `checkVerifiedPrincipal` kiểm membership audience/expiry, **không** triển khai cấm multi-audience, trusted issuer, tenant, grant restrictions hoặc sender-bound DPoP/mTLS proof. Những policy này phải nằm ở đúng tầng.
- `positiveTtl` trong code cần được cấu hình **không vượt cache share của revocation SLO**, có safety skew và absolute deadline. Nếu AS time/exp không đáng tin theo contract, không cache.
- `cache.put` trên đường đi trực tiếp làm tăng latency miss; muốn async write phải xử lý **late positive fill sau revoke**, cancellation, CAS/tombstone và shutdown. Không tối ưu bằng fire-and-forget thiếu fencing.
- Demo không có **capacity bound, eviction, key rotation, L2 failure recovery hoặc metrics**. Cần adapter Caffeine/Redis/telemetry và integration tests; không copy class này làm production system hoàn chỉnh.

## 25. JUnit test cache: miss → AS → hit, token hết hạn và wrong audience

Ví dụ dùng `Clock.fixed`, fake cache không có network và synthetic keys:

```java
package example.security;

import static org.junit.jupiter.api.Assertions.*;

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
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class BoundedPositiveIntrospectorTest {
    static class FakeStore
            implements BoundedPositiveIntrospector.PositiveCache {
        final Map<String, BoundedPositiveIntrospector.Entry> entries =
            new ConcurrentHashMap<>();

        @Override
        public Optional<BoundedPositiveIntrospector.Entry> get(String key) {
            return Optional.ofNullable(entries.get(key));
        }

        @Override
        public void put(
                String key, BoundedPositiveIntrospector.Entry entry) {
            entries.put(key, entry);
        }
    }

    private static ScopedTokenKey keyer() {
        return new ScopedTokenKey(
            "as-a", "orders-caller", "orders-api", "v1",
            new byte[32]); // TEST-ONLY secret, không dùng production.
    }

    @Test
    void cacheMissThenHitReducesAsCalls() {
        Instant now = Instant.parse("2026-12-05T10:00:00Z");
        AtomicInteger calls = new AtomicInteger();
        OpaqueTokenIntrospector as = token -> {
            calls.incrementAndGet();
            return new DefaultOAuth2AuthenticatedPrincipal(
                "user-42",
                Map.of("sub","user-42", "aud","orders-api",
                       "exp",now.plusSeconds(60)),
                List.of());
        };

        var fast = new BoundedPositiveIntrospector(
            as, new FakeStore(), keyer(), "ctx-orders-v1",
            "orders-api", Clock.fixed(now, ZoneOffset.UTC),
            Duration.ofSeconds(5));

        fast.introspect("T_TEST");
        fast.introspect("T_TEST");
        assertEquals(1, calls.get()); // AS gọi một lần.
    }

    @Test
    void wrongAudienceRejectedNotCachedAsSuccess() {
        AtomicInteger calls = new AtomicInteger();
        OpaqueTokenIntrospector as = token -> {
            calls.incrementAndGet();
            return new DefaultOAuth2AuthenticatedPrincipal(
                "user-42",
                Map.of("aud","billing-api"), List.of());
        };
        var fast = new BoundedPositiveIntrospector(
            as, new FakeStore(), keyer(), "ctx-orders-v1",
            "orders-api", Clock.systemUTC(), Duration.ofSeconds(5));

        assertThrows(BadOpaqueTokenException.class,
            () -> fast.introspect("T_WRONG_AUD"));
        assertEquals(1, calls.get());
    }

    @Test
    void expiredCacheRecordTriggersAsRevalidation() {
        Instant now = Instant.parse("2026-12-05T10:00:10Z");
        AtomicInteger calls = new AtomicInteger();
        OpaqueTokenIntrospector as = token -> {
            calls.incrementAndGet();
            return new DefaultOAuth2AuthenticatedPrincipal(
                "user-42",
                Map.of("aud","orders-api", "exp",now.plusSeconds(30)),
                List.of());
        };
        FakeStore store = new FakeStore();
        var key = keyer();
        store.entries.put(key.forToken("T_EXPIRED_ENTRY"),
            new BoundedPositiveIntrospector.Entry(
                "ctx-orders-v1",
                new DefaultOAuth2AuthenticatedPrincipal(
                    "user-42",
                    Map.of("aud","orders-api",
                           "exp",now.minusSeconds(1)), List.of()),
                now.minusSeconds(10),
                now.minusMillis(1)));

        var fast = new BoundedPositiveIntrospector(
            as, store, key, "ctx-orders-v1", "orders-api",
            Clock.fixed(now, ZoneOffset.UTC), Duration.ofSeconds(5));
        fast.introspect("T_EXPIRED_ENTRY");
        assertEquals(1, calls.get());
    }
}
```

**Giải thích:**

- Unit test dùng **HMAC key secret toàn zero chỉ trong test** để cho kết quả lặp lại; **production không được dùng secret này**.
- Test đầu clock không tự trôi, nên hit thứ hai nằm trong TTL. Test cuối tạo cache record có deadline trước clock, buộc revalidate AS.
- Unit tests này **không kiểm Spring filter chain, Redis, revocation event hoặc concurrency**; cần AS stub, load/fault tests riêng.
- Thêm test **AS `active:false` không tạo cache positive**, AS timeout propagate exception, cached wrong context fail-closed và cache backend unavailable chỉ fallback khi cache optional.

## 26. Spring Boot wiring: AS delegate và custom cache bean

Spring Security Servlet với bản hỗ trợ API `SpringOpaqueTokenIntrospector.withIntrospectionUri(...)` (6.5+; đối chiếu version dự án):

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-rs-introspection
          client-secret: ${ORDERS_RS_INTROSPECTION_SECRET}

app:
  security:
    issuer-id: as-a
    expected-audience: orders-api
    policy-version: v1
    introspection:
      positive-ttl: PT5S
      as-request-timeout: PT0.3S
```

**`app.security.*` là custom application properties**, không có nghĩa Spring Boot tự đọc chúng để bật caching. `positive-ttl` và `as-request-timeout` phải được **bind vào code thực**, không chỉ có trên YAML rồi kỳ vọng thay đổi hành vi.

### Wiring minh họa

```java
package example.security;

import java.time.Clock;
import java.time.Duration;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration
class OrdersOpaqueSecurity {
    @Bean
    OpaqueTokenIntrospector opaqueTokenIntrospector(
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
            String introspectionUri,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String rsClientId,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String rsClientSecret,
            @Value("${app.security.expected-audience}") String audience,
            @Value("${app.security.introspection.positive-ttl}") Duration ttl,
            BoundedPositiveIntrospector.PositiveCache store,
            ScopedTokenKey cacheKeyer) {

        OpaqueTokenIntrospector asDelegate =
            SpringOpaqueTokenIntrospector
                .withIntrospectionUri(introspectionUri)
                .clientId(rsClientId)
                .clientSecret(rsClientSecret)
                .build();

        return new BoundedPositiveIntrospector(
            asDelegate, store, cacheKeyer,
            "as-a.orders-rs.orders-api.v1", audience,
            Clock.systemUTC(), ttl);
    }
}
```

**Không quên cấu hình thật** cho `PositiveCache` (capacity/TTL, serialization/TLS/ACL nếu Redis) và `ScopedTokenKey` từ trusted config/secret manager; **ví dụ chỉ thể hiện chỗ lắp ráp**, không định nghĩa các beans này. `as-request-timeout` **không được sử dụng** trong snippet: phải cấu hình **HTTP client mà introspector thực sự dùng**, kiểm version-specific builder/transport API và test fault injection. Không tuyên bố timeout đã áp khi YAML chỉ có giá trị.

**Quan trọng:** Nếu `SecurityFilterChain` chỉ định `opaqueToken().introspector(other)` hoặc có nhiều chains, custom bean có thể **không được dùng**. Kiểm bằng HTTP Bearer thật + WireMock AS call count, không dựa trên một `@Bean` có mặt trong source.

## 27. Spring SecurityFilterChain và kiểm policy trên mỗi request

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class OrdersApiChain {
    @Bean
    SecurityFilterChain ordersApi(HttpSecurity http) throws Exception {
        return http
            // Chỉ phù hợp Bearer-only stateless API, không cookie/BFF.
            .csrf(csrf -> csrf.disable())
            .sessionManagement(s ->
                s.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/health/liveness").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(Customizer.withDefaults()))
            .build();
    }
}
```

**SLO của Bearer filter không thay role policy.** `Scope orders.read` chỉ cho phép các route yêu cầu scope đó; owner/tenant của order vẫn do domain service kiểm. Nếu token có audience Billing, custom introspector phải reject trước khi Spring cấp `SCOPE_orders.read` cho request tại Orders, dù scope string giống nhau.

**Lưu ý CSRF:** `csrf.disable()` chỉ hợp lý cho Bearer-only APIs không dựa vào browser cookie credential. Không sao chép cấu hình sang session-cookie endpoints; kết quả bảo mật có thể thay đổi.

## 28. MockMvc + WireMock: đo số AS calls thật, không giả principal

**Spring Security Test `with(opaqueToken())`** rất hữu ích cho unit/controller authorization, nhưng nó **dựng Authentication giả**, có thể bỏ qua `OpaqueTokenIntrospector`. Để chứng minh performance optimization của cache/introspection, phải gửi raw HTTP `Authorization: Bearer T_TEST` qua **Spring Security filter chain thật**.

Một test integration minh họa:

```java
import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.options;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.github.tomakehurst.wiremock.WireMockServer;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class CachedOpaqueHttpIntegrationTest {
    static final WireMockServer AS =
        new WireMockServer(options().dynamicPort());
    static { AS.start(); }

    @Autowired MockMvc mvc;

    @DynamicPropertySource
    static void stubAs(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.introspection-uri",
            () -> AS.baseUrl() + "/introspect");
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.client-id",
            () -> "orders-rs-test");
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.client-secret",
            () -> "test-only-secret");
        registry.add("app.security.expected-audience",
            () -> "orders-api");
    }

    @BeforeEach void resetAs() { AS.resetAll(); }
    @AfterAll static void shutdownAs() { AS.stop(); }

    @Test
    void repeatedVerifiedTokenShouldRequireOnlyOneAsCall()
            throws Exception {
        AS.stubFor(post(urlEqualTo("/introspect"))
            .withRequestBody(containing("token=T_PERF_TEST"))
            .willReturn(okJson(
                "{\"active\":true,\"aud\":\"orders-api\","
              + "\"scope\":\"orders.read\",\"sub\":\"user-42\","
              + "\"exp\":1999999999}")));

        mvc.perform(get("/api/orders/42")
                .header("Authorization", "Bearer T_PERF_TEST"))
            .andExpect(status().isOk());
        mvc.perform(get("/api/orders/42")
                .header("Authorization", "Bearer T_PERF_TEST"))
            .andExpect(status().isOk());

        AS.verify(1, postRequestedFor(urlEqualTo("/introspect"))
            .withRequestBody(containing("token=T_PERF_TEST"))
            .withHeader("Authorization", matching("Basic .+")));
    }
}
```

**Điều kiện để test thực sự đúng:**

- Test app phải load **real cached introspector bean**, dùng `@DynamicPropertySource` AS URL, và có Orders controller/fixture `42` thuộc `user-42`; không thể copy test vào project chưa có route rồi đòi chạy ngay.
- Cache phải **cô lập/clear namespace** giữa test methods. Nếu key đã tồn tại từ test trước, request đầu có thể hit khiến `AS.verify(1)` thất bại hoặc xanh giả theo cách khác.
- `contains("token=T_PERF_TEST")` là matcher minh họa; contract test nên parse form-urlencoded exact field, kiểm `Content-Type` và RS caller test credential; `Basic .+` chỉ xác minh authentication scheme.
- AS stub response `exp` tương lai chỉ là synthetic test data; test expiry boundary phải dùng clock/control riêng.
- **Test dương đối chứng** cần thêm wrong audience, inactive token, missing scope, token expired và AS outage; không được chấp nhận 200 cho mọi credential chỉ để tăng hit rate.
- Với nhiều `SecurityFilterChain`, `@Bean` được tạo chưa bảo đảm nằm trong actual chain. Verify AS call count và security deny result để kiểm.

## 29. Điều gì nên tối ưu trong downstream call graph?

Trong microservices, đường đi thường:

```mermaid
flowchart LR
    CLIENT["Client T_ORDERS"] --> GW["Gateway"]
    GW --> ORD["Orders API"]
    ORD --> BILL["Billing API"]
    ORD --> INV["Inventory API"]
    ORD --> SHIP["Shipping API"]
    BILL --> AS["Authorization Server"]
    INV --> AS
    SHIP --> AS
    ORD --> AS
```

Một HTTP request ở edge có thể tạo nhiều lời gọi nội bộ. Nếu mỗi microservice introspect cùng một token **đúng audience của mình** (trong mô hình multi-audience/được AS cho phép), số AS calls có thể tăng theo fan-out.

**Không tối ưu bằng cách chia sẻ token audience Orders cho Billing/Inventory**. Một token audience Orders được Billing nhận vì code bỏ kiểm audience là vulnerability, không phải giải pháp performance.

### Các lựa chọn hợp lệ

| Mô hình | Tác động | Rủi ro cần kiểm |
| --- | --- | --- |
| **Gom/batch domain calls** | Ít network hops/business RPC | Không bỏ object authorization |
| **Giảm fan-out** | Ít lần token verification | Correctness/ownership của operation |
| **Service token audience riêng** | Đúng resource/actor | Không giả user identity |
| **RFC 8693 Token Exchange** | Xin delegated token mới có audience downstream | Exchange request có overhead, cache token acquisition theo grant/target đúng |
| **RFC 8707 Resource Indicators** | Xin token trực tiếp cho resource target | Client/grant/resource binding đúng |
| **Trusted signed internal identity assertion** | Có thể tránh repeated external introspection theo trust contract | Backend kiểm signature/aud/expiry, không tin raw headers |
| **Per-RS bounded cache** | Giảm repeated AS calls | Revocation SLO, caller-scoped metadata |

**Tối ưu tổng thể phải xem đường gọi thực**: Một token exchange HTTP call thêm vào flow có thể tốn thời gian, nhưng cần thiết cho audience isolation. Có thể giảm chi phí bằng bounded lifetime reuse của **delegated token** theo đúng grant/audience/actor, không bỏ exchange.

## 30. RFC 8693 Token Exchange: trade-off giữa hiệu năng và least privilege

Ví dụ Orders nhận token dành cho Orders, cần gọi Billing thay mặt user:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <orders-service-test-credential>
Content-Type: application/x-www-form-urlencoded

grant_type=urn%3Aietf%3Aparams%3Aoauth%3Agrant-type%3Atoken-exchange&subject_token=T_ORDERS&subject_token_type=urn%3Aietf%3Aparams%3Aoauth%3Atoken-type%3Aaccess_token&resource=https%3A%2F%2Fapi.example.test%2Fbilling&scope=billing.read
```

AS chỉ cấp token mới khi Orders service được quyền exchange, subject token hợp lệ và resource/scope được phê duyệt. Billing introspect **token mới** thay vì original token audience Orders.

### Test và tối ưu đúng

1. Đo **Token Exchange latency** riêng khỏi ordinary introspection latency.
2. Nếu business process gọi Billing nhiều lần với cùng actor/grant/audience/scope, có thể reuse **delegated token còn hạn** theo AS contract, nhưng không dùng nó sau revoke/expiry.
3. Key acquisition cache theo **client, subject/actor grant context, target audience, allowed scope, issuer/policy**; không cache theo subject đơn thuần.
4. Khi exchange bị AS deny, **không fallback forward original token**.
5. Khi AS token endpoint down, không tự mint forged token hoặc giả signed assertion.
6. Không suy revoke original token sẽ tự revoke mọi derived token: **RFC 8693 không mặc định bảo đảm cascading revoke**; test AS lifecycle policy thực.
7. Nếu downstream B chấp nhận original T_ORDERS do bỏ audience guard, test **phải fail** dù tiết kiệm được HTTP calls.

**Token exchange và introspection là hai thao tác khác nhau**. Dashboard cần tách `token_exchange_attempts` khỏi `introspection_http_attempts` để xác định chi phí thật.

## 31. DPoP/mTLS và PoP: cache không thay kiểm proof mỗi request

Sender-constrained opaque token tăng bảo vệ chống credential theft/replay nhưng thêm chi phí cryptography và network/TLS:

- **DPoP (RFC 9449)**: AS metadata có `cnf.jkt`; Resource Server xác minh DPoP proof JWT trên **mỗi request** (signature/key thumbprint, `htm`, `htu`, `iat`, `jti`, `ath`, nonce khi dùng).
- **mTLS certificate-bound (RFC 8705)**: metadata `cnf["x5t#S256"]`; so thumbprint với **client certificate đã được TLS stack/trusted proxy xác minh**.

**Không “tối ưu” bằng cache một Boolean `proofValidated=true` theo access token** rồi dùng cho mọi request. Proof gắn request/method/URL/jti; DPoP replay protection cần kiểm từng lần. Một positive introspection cache hit chỉ tránh **AS token state lookup**, **không** loại bỏ DPoP signature verification/nonce/jti anti-replay.

| Tình huống | Có cache hit? | Có được phép? |
| --- | --- | --- |
| Token active, aud đúng, DPoP proof hiện tại hợp lệ | Có thể | Tiếp tục scope/object |
| Token active, aud đúng, thiếu proof | Có thể | **Reject** |
| Token active, `ath` sai | Có thể | **Reject** |
| Token active, `jti` replay | Có thể | **Reject** |
| Token active, `htu` tới resource khác | Có thể | **Reject** |
| mTLS-bound token, cert không khớp | Có thể | **Reject** |
| Token AS inactive, proof/cert đúng | Negative hit hoặc AS deny | **Reject** |

**Chỉ dùng `opaqueToken()` trong Spring Security không tự cấu hình mọi DPoP/mTLS proof checks**. Nếu triển khai sender-constrained tokens cần integration tests thực cho proof validator ở request path, không chỉ fake principal có `cnf`.

### Chi phí cryptography nên đo riêng

DPoP verification/hashing, nonce/replay-store GET, mTLS connection/session setup đều có p95/p99 riêng. Optimizations an toàn gồm reuse TLS sessions, giới hạn replay-store key TTL theo policy, cơ chế local verification đã được kiểm, nhưng không bỏ signature hoặc cho phép replay để giảm milliseconds.

## 32. Degrade gracefully không đồng nghĩa fail-open

AS/Redis/cache có thể timeout hoặc outage. Thiết kế tối ưu nên có **circuit breaker, bulkhead, bounded retry và backpressure**, nhưng kết luận bảo mật phải giữ nguyên:

```mermaid
flowchart TD
    REQ["Bearer token T"] --> C{"Positive cache còn evidence hợp lệ theo TTL/policy?"}
    C -- "Yes" --> CHECK["Re-check audience, exp, binding, scope/object"]
    C -- "No" --> AS{"AS reachable within deadline?"}
    AS -- "HTTP 200 active:true" --> CHECK
    AS -- "HTTP 200 active:false" --> I401["401 invalid_token"]
    AS -- "Timeout / 5xx / HTTP 401 caller-auth" --> FAIL["Verification unavailable\nno principal, dependency error"]
    AS -- "Circuit OPEN" --> FAIL
    CHECK --> AUTH{"All checks passed?"}
    AUTH -- "Yes" --> ALLOW["Business handler"]
    AUTH -- "No" --> DENY["401 / 403 / 404 per policy"]
```

**Nếu positive cache còn hạn** và không phụ thuộc một revocation ledger đang lỗi, RS có thể dùng verified evidence trong **policy đã phê duyệt** dù AS tạm unavailable. Nhưng **không mở rộng deadline** hoặc bỏ audience/proof/object. Nếu cache là authoritative revocation ledger, bỏ qua cache khi nó lỗi có thể phá invariant — phải fail-closed hoặc hỏi một nguồn có thẩm quyền tương đương.

**Đừng bắt tất cả exception rồi trả `DefaultOAuth2AuthenticatedPrincipal("guest",...)`.** Cách này biến outage thành authentication success và là vulnerability.

### Fault-test matrix

| Failure | Token vẫn được xác minh? | Hành vi an toàn |
| --- | --- | --- |
| AS HTTP 200 active:false | Có verdict từ chối | 401 invalid_token |
| AS HTTP 401 RS caller secret sai | **Chưa có token verdict** | Dependency alert, no Authentication |
| AS read timeout | Chưa có verdict | Fail closed; custom 503 nếu cấu hình |
| AS TLS hostname mismatch | Chưa có verdict | Không disable TLS, no principal |
| Redis optional down, AS healthy | AS có thể xác minh trực tiếp | AS call trong budget |
| Redis required revoke ledger down | Không đủ authoritative evidence | Fail closed |
| AS down, cached record đã hết deadline | Không có evidence còn hạn | Không stale-extend |
| AS down, fresh validated cache hit | Có prior evidence hợp lệ trong TTL | Có thể tiếp tục theo policy |
| Breaker OPEN, cache miss | Không có verdict mới | Fast-fail có đo lường |
| Breaker OPEN, client retry storm | Không có verdict | Rate limit/backoff, không queue vô hạn |

**Client error semantics** nên khác nhau: HTTP 401 `invalid_token` thường dẫn OAuth client kiểm lại token/grant; HTTP 503 verification unavailable nên bounded retry/backoff, không bắt user re-auth vô hạn. 503 là lựa chọn custom handler có thể cần cấu hình; **không mặc định Spring trả 503**.

## 33. Prometheus/Micrometer: chứng minh optimization có hiệu lực

Metric schema minh họa:

```text
oauth_introspection_resolutions_total{resource,source,outcome}
  source = l1 | l2 | as | coalesced | unavailable
  outcome = positive | negative | error
  count once per logical token verification

oauth_introspection_cache_lookups_total{resource,tier,result,state}
  tier = l1 | l2
  result = hit | miss | expired | invalid_entry | error
  state = positive | negative | none
  count once per actual cache GET

oauth_introspection_as_http_attempts_total{as_cluster,outcome}
  outcome = success | caller_auth_error | rate_limited |
            server_error | timeout | tls_error
  count once per outbound HTTP attempt (incl. retries)

oauth_introspection_as_duration_seconds_bucket{le,as_cluster,outcome}
  Timer histogram; only if enabled for real client

oauth_revocation_commit_to_denial_seconds_bucket{le,region}
  Synthetic probe; bounded low-cardinality labels
```

**Một số truy vấn PromQL** (tên exporter phải xác minh tại `/actuator/prometheus`):

### Effective positive cache hit ratio

```promql
sum(rate(oauth_introspection_resolutions_total{
  source=~"l1|l2",outcome="positive"
}[5m]))
/
clamp_min(sum(rate(
  oauth_introspection_resolutions_total[5m]
)), 1e-9)
```

### AS HTTP attempts/s

```promql
sum(rate(oauth_introspection_as_http_attempts_total[5m]))
```

### p95 AS HTTP roundtrip

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(oauth_introspection_as_duration_seconds_bucket[5m])
  )
)
```

### Cache backend error ratio

```promql
sum(rate(oauth_introspection_cache_lookups_total{
  result="error"
}[5m]))
/
clamp_min(sum(rate(oauth_introspection_cache_lookups_total{
  result=~"hit|miss|expired|invalid_entry|error"
}[5m])), 1e-9)
```

**Không kết luận từ `clamp_min` khi không có traffic**: với denominator gần zero, dashboard phải hiển thị low-sample/no-data. Prometheus `rate` xử lý resets của monotonic counters trong cửa sổ; không lấy “hit count của một pod” chia “HTTP requests của toàn cluster”.

### Performance dashboard có các trục bắt buộc

1. p50/p95/p99 HTTP route latency, success/denial rates.
2. Eligible verification rate, L1/L2 hit/expired/error và AS outbound attempts.
3. AS HTTP p95/p99, 401 caller-auth, 429/5xx, timeout và circuit state.
4. Cache pool pending/connection errors, entry count/eviction/invalidation lag.
5. End-to-end revoke freshness; stale acceptance windows.
6. Audience/binding/scope/object rejection rates và unauthorized side effects.
7. Cardinality/privacy audit và trace correlation không lộ token.

**Đừng biến `sub`, raw token/HMAC fingerprint, `client_id` không giới hạn, URL đầy đủ, HTTP Basic secret hoặc AS response body thành metric labels**. Dùng enums/trusted service IDs/route templates.

## 34. Case study: Orders API từ mỗi request hỏi AS sang cache + single-flight

Giả sử một **Orders Resource Server** có lượng truy cập:

```text
Eligible opaque token verifications = 2,400 requests/second
Baseline before optimization:
  - L1 cache: disabled
  - L2 cache: disabled
  - single-flight: disabled
  - 1 AS HTTP introspection per verification, no retries
  => AS attempts = 2,400 requests/second

After optimization (synthetic measurements):
  - L1 hit: 1,320 / 2,400 = 55%
  - L1 misses: 1,080
  - L2 hit on those misses: 486 / 1,080 = 45%
  - Still unresolved after both caches: 594
  - Single-flight follower joins: 90
  - AS leader calls: 504
  - Retry extra HTTP attempts: 15
  - Total AS outbound HTTP attempts: 519 / second
```

**Tính đúng các tỷ lệ:**

| Đại lượng | Phép tính | Kết quả |
| --- | --- | ---: |
| L1 hit rate | 1.320 / 2.400 | **55%** |
| L2 hit rate | 486 / 1.080 | **45%** |
| Effective cache hit rate | (1.320+486)/2.400 | **75,25%** |
| Single-flight follower share | 90 / 2.400 | **3,75%** |
| AS leaders per verification | 504 / 2.400 | **21%** |
| AS HTTP attempts per verification | 519 / 2.400 | **21,625%** |
| Tỷ lệ giảm AS HTTP attempts so với baseline | (2.400−519)/2.400 | **78,375%** |

**Không gọi 78,375% là cache hit rate**. Khoản giảm AS calls có đóng góp từ single-flight, trong khi retries tạo thêm outbound attempts. **Không gọi 75,25% là tỷ lệ HTTP API thành công**: cached negative entries và scope/object denial vẫn có thể dẫn tới 401/403.

### Little's law cho outbound AS concurrency

Giả định **mean AS HTTP round trip = 35ms**, stable throughput 519 attempts/s:

\[
L \approx 519 \times 0.035 \approx 18.2
\]

Khoảng **18 concurrent in-flight AS HTTP attempts trung bình** dưới điều kiện này, không phải peak pool requirement. Nếu p99 AS response tăng hoặc retry 15 attempts tăng thành 300, congestion có thể chuyển bottleneck sang pool/AS. Đo p99 riêng; không lấy mean để bảo đảm tail latency.

### Security gates của case study

| Bài kiểm tra | Kỳ vọng |
| --- | --- |
| `T_ACTIVE_ORDERS`, cache miss | AS active:true và đúng aud trước authn |
| `T_ACTIVE_ORDERS`, cache hit | Không cần AS nhưng exp/audience/binding còn đạt |
| `T_BILLING`, AS active:true | Orders vẫn 401 wrong audience |
| `T_REVOKED`, cache expired | AS active:false, Orders 401 |
| `T_REVOKED`, trong positive TTL | Chỉ stale trong approved revoke SLO |
| `T_UNKNOWN`, repeated | Negative cache bounded, không cấp quyền |
| AS HTTP 401 caller-auth | Không coi user token inactive |
| AS outage + cache miss | Không principal; dependency error |
| Redis outage | Direct AS nếu Redis chỉ optimization |
| DPoP proof thiếu dù metadata cache hit | Reject |
| Tenant object không thuộc user | Scope đúng vẫn reject |

**Đo cả trước/sau trên cùng traffic mix**; sau deploy, nếu client đổi từ long-lived reuse sang one-time tokens thì cache hit rate không còn so trực tiếp được. Công bố giả định, test duration và confidence intervals khi đánh giá.

## 35. Benchmark có khả năng tái lập: không chỉ chạy một bài load test nóng cache

### Năm tình huống tải tối thiểu

1. **Cold cache:** Deployment vừa restart, L1/L2 trống; AS sẽ chịu tải cao nhất.
2. **Warm reuse:** Một tập token nhỏ lặp lại, đo hit benefit thật.
3. **High token churn:** Nhiều token one-time, kiểm L2 có gây overhead hơn benefit.
4. **Invalid-token flood:** Random opaque tokens, kiểm AS/negative cache/rate limits không sập.
5. **Revoke + outage under load:** Có positive entries, AS revoke, Redis failover, circuit breaker; kiểm security SLO.

### Một test workload specification

```yaml
name: orders-token-critical-path-benchmark
kind: illustrative-benchmark-manifest
duration: 15m
warmup: 3m
targetEligibleVerificationsPerSecond: 2400
clientConcurrency: bounded-by-test-harness
tokenMix:
  reusedActiveOrders: 0.55
  newActiveOrders: 0.25
  revokedOrUnknown: 0.10
  wrongAudience: 0.05
  activeInsufficientScope: 0.05
dependencyModes:
  - normal
  - asReadTimeout
  - asHttp429
  - redisUnavailable
  - asAndRedisUnavailable
requiredAssertions:
  - noUnauthorizedBusinessSideEffects
  - noWrongAudienceAccepted
  - noExpiredCacheAccepted
  - revocationLagWithinApprovedSlo
  - cacheKeyIsolationPerIssuerCallerResource
  - asHttpAttemptsBounded
```

**Đây là manifest minh họa**, không phải file được JMeter/k6/Gatling tự hiểu. Người triển khai cần chuyển thành workload của công cụ đang dùng, bảo đảm AS stub/test issuer chịu được tải và **không gửi stress traffic tới production AS** nếu chưa được phê duyệt.

### Cần cố định điều gì?

- App/Spring Security/JDK version, JVM heap/GC, connection pool settings.
- AS location/RTT, token state store, Redis topology, network path.
- Token dataset: active, inactive, unique, reused, multi-resource, sender-bound.
- Expected audience/policy/scope/owner, route mix, fan-out.
- Cache TTL/max size/negative admission, revocation SLO.
- Warm-up và thời gian đo, request arrival pattern (open-loop vs closed-loop).
- Số pods/regions, client concurrency, HTTP protocol, retries.
- p50/p95/p99 actual measurements + errors, not only aggregate throughput.

**Không “benchmark” bằng loop gọi trực tiếp `introspector.introspect()` rồi suy ra HTTP p99**: unit benchmark có thể hữu ích đo overhead HMAC/JSON, nhưng bỏ gateway/TLS/filter/AS/caching effects. Dùng load test end-to-end và unit microbench (JMH nếu cần) cho các hotspots nhỏ, tách mục đích.

## 36. Anti-patterns “nhanh” nhưng sai bảo mật hoặc chậm hơn

| Anti-pattern | Vì sao có vẻ nhanh? | Vì sao nguy hiểm/sai? | Cách thay |
| --- | --- | --- | --- |
| Không introspect opaque token | Bỏ network hop | Token string không tự xác minh | Verified short TTL cache hoặc AS introspection |
| Accept token chỉ vì format trông giống token | CPU-only | Token có thể forged/revoked/unknown | AS verdict |
| Chỉ kiểm AS HTTP 200 | Không parse JSON/claims | `active:false` cũng là HTTP 200 | RFC7662 parser/contract |
| Cache positive vô hạn | Hit gần 100% | Revoked token có thể sống mãi | Absolute TTL + invalidation |
| Reset TTL mỗi hit | Cache không bao giờ expire | Vượt `exp`/revoke SLO | Fixed verifiedAt deadline |
| Cache theo `sub` | Reuse nhiều hơn | Trộn các token khác aud/scope | HMAC raw token + context |
| Share cached principal Orders/Billing | Giảm Redis footprint | Caller-scoped metadata và audience bleed | Namespace issuer/caller/resource/policy |
| Cache AS timeout thành active:true | Không downtime | **Fail-open** | Fail closed; bounded retries |
| Cache AS timeout thành active:false | Ít AS calls | Coi outage là revoke; client retry sai | Dependency outcome riêng |
| Bỏ TLS cert validation | Ít handshake errors | MITM có thể forge verdict | Pool/TLS session reuse, chuẩn TLS |
| Retry mọi lỗi ba tầng | “Tăng thành công” | Amplification ×27, AS overload | Một retry policy, budget/backoff |
| Global lock cho mọi token | Chặn stampede đơn giản | Serialize toàn bộ verification | Per-context single-flight |
| Single-flight key chỉ user | Join nhiều hơn | Trộn token/scope/caller | Token HMAC + trusted context |
| Forward Orders token sang Billing | Tránh token exchange | Wrong audience credential | RFC 8693 exchange/service token |
| Tin `X-Authenticated-User` public | Không AS call | Client tự nâng quyền | Signed trusted assertion, gateway strip |
| Bỏ DPoP proof trên cached token | Ít signature checks | Sender-bound token bị replay | Proof mỗi request |
| Đưa token vào URL/log để profiling | Dễ debug | Credential leakage | Redacted metrics, trace ID |
| Tăng connection pool vô hạn | Giảm queue ban đầu | Thread/AS saturation | Concurrency limit + load shedding |
| Dùng HTTP client mới mỗi request | Code đơn giản | Handshake/pool churn | Reuse pooled client |
| Dùng cache L2 ngay cả khi churn 99% | “Redis luôn nhanh” | Redis GET+AS+PUT tăng RTT | Benchmark chọn bỏ L2 nếu không có lợi |
| Chỉ tính hit rate mà không đo revocation | Dashboard đẹp | Token revoked có thể vào API | Revoke probes/security SLO |

**Không được lấy việc Spring Security Test `with(opaqueToken())` cho 200 làm bằng chứng custom introspection/cache được gọi**. Helper đó phù hợp test authorization sau khi đã giả Authentication; để test critical path thật phải gửi raw Bearer qua filter chain và kiểm AS stub request count.

## 37. Ma trận 75 ca kiểm thử tối ưu đường đi token

**Cách đọc:** mỗi case cần fixture synthetic, action, expected security outcome, performance counters/AS call count và assertion **không có side effect** nếu request bị deny. Các kết quả 401/403/503 cụ thể phải theo Spring Security/API error handler contract của hệ thống; giá trị bắt buộc là **không tạo quyền trái phép**.

| ID | Tình huống | Security + performance assertion |
| --- | --- | --- |
| **PTH-01** | Client gửi Bearer hợp lệ đến đúng RS | Đúng một logical verification; token-level + scope/object policy |
| **PTH-02** | Request thiếu Bearer | Protected route 401 challenge, **không gọi AS** |
| **PTH-03** | Header Authorization malformed | Reject trước introspection |
| **PTH-04** | Duplicate Bearer/Authorization headers | Reject ambiguous credential; no AS amplification |
| **PTH-05** | Token nằm URI query | Reject theo Bearer-only policy; không log URL token |
| **PTH-06** | Client retry `invalid_token` liên tục | Bounded client policy, không AS retry storm |
| **PTH-07** | Client retry 503 verification unavailable | Backoff/deadline; không ép reauth vô hạn |
| **PTH-08** | Client dùng token audience Orders ở Billing | Billing reject, không optimize bằng forwarding |
| **PTH-09** | Gateway verify token, backend cũng introspect không cần thiết | Detect duplicate AS calls; thay đổi chỉ khi trusted contract đạt |
| **PTH-10** | Gateway forward `X-Authenticated-User` do client gửi | Backend không tin hoặc nâng quyền |
| **PTH-11** | Direct backend bypass gateway | Backend vẫn yêu cầu trusted authn/admission |
| **PTH-12** | Spring multiple SecurityFilterChains | Protected paths không bị `permitAll` bởi wrong order |
| **PTH-13** | Custom filter gọi AS rồi bearer filter gọi lại | Observability phát hiện double verification |
| **PTH-14** | `with(opaqueToken())` MockMvc xanh | Không coi là test real introspection |
| **PTH-15** | AS HTTP 200 `active:true`, aud đúng | Tiếp tục scope/object |
| **PTH-16** | AS HTTP 200 `active:false` | Token invalid 401, không tạo principal |
| **PTH-17** | AS HTTP 200 `active:true`, aud sai | RS guard reject trước business logic |
| **PTH-18** | Scope sai nhưng aud đúng | 403 authorization, không gọi đó là inactive |
| **PTH-19** | Scope/aud đúng nhưng tenant/owner khác | 403/404 theo domain policy |
| **PTH-20** | AS HTTP 200 body thiếu `active` | Protocol failure, không tạo Authentication |
| **PTH-21** | AS `active` là string `"true"` | Reject malformed schema theo strict policy |
| **PTH-22** | AS HTTP 401 vì RS introspection secret sai | Dependency error, **không** đánh dấu token revoked |
| **PTH-23** | AS HTTP 429 | Rate-limited/bounded retry; không chuyển AS sang issuer lạ |
| **PTH-24** | AS HTTP 500/503 | Retry trong budget hoặc fail closed |
| **PTH-25** | AS TLS hostname mismatch | Không tắt TLS validation |
| **PTH-26** | AS connect timeout | Bounded failure; không treo servlet vô hạn |
| **PTH-27** | AS read timeout | Bounded failure; không tạo default principal |
| **PTH-28** | Timeout/retry ở nhiều lớp | Đo AS attempts; không retry amplification không giới hạn |
| **PTH-29** | Connection mới mỗi request | Baseline thấy TLS/connection churn, pooling giảm chi phí |
| **PTH-30** | Connection pool cạn | Queue/bulkhead bounded, không làm toàn API treo |
| **PTH-31** | AS response p99 tăng | In-flight/threads theo Little's law, circuit/backpressure đúng |
| **PTH-32** | L1 fresh positive hit | Không gọi L2/AS; vẫn kiểm audience/exp |
| **PTH-33** | L1 miss, L2 fresh positive hit | L1 miss và L2 hit, một logical verification |
| **PTH-34** | L1/L2 miss | AS gọi một leader trong bình thường |
| **PTH-35** | L1 cache expired | Không gọi là hit, revalidate L2/AS |
| **PTH-36** | L2 Redis timeout | Error metric, không coi thành miss giả |
| **PTH-37** | Cache backend invalid schema/context | Không tạo principal; security alert |
| **PTH-38** | T1/T2 cùng `sub` khác scope/aud | HMAC keys riêng, không reuse principal |
| **PTH-39** | Cùng token ở Orders/Billing | Caller/resource isolation; không chấp nhận wrong aud |
| **PTH-40** | Hai AS có token synthetic trùng literal | Issuer-specific cache namespace |
| **PTH-41** | Policy projection version thay đổi | Không reuse cached authorities cũ trái policy |
| **PTH-42** | Cache key chứa raw token | Privacy/security test fail |
| **PTH-43** | Key secret bị rotate | Cache invalidation/version switch không cho bypass |
| **PTH-44** | Positive entry hết `exp` | Không use, ngay cả Redis key còn tồn tại |
| **PTH-45** | Positive TTL kéo dài trên hit | Regression fail; deadline cố định |
| **PTH-46** | Positive cache vượt revoke SLO budget | Regression fail, rollback tuning |
| **PTH-47** | AS revoke token, cache còn TTL | Acceptance nếu có chỉ trong SLO đã duyệt |
| **PTH-48** | Revoke event trước late cache PUT | CAS/tombstone/generation chặn stale fill nếu áp strong invalidation |
| **PTH-49** | Redis failover phục hồi record cũ | Absolute TTL/provenance/revoke controls vẫn áp |
| **PTH-50** | Negative cache hit | Deny nhanh; **không** xem là successful authorization |
| **PTH-51** | AS outage bị negative cache như `active:false` | Regression fail; tách dependency failure |
| **PTH-52** | Random unknown token flood | Negative cache bounded + AS rate protection |
| **PTH-53** | 10 concurrent same-token cache misses | Single-flight 1 leader, followers đúng outcome |
| **PTH-54** | 10 concurrent different tokens | Không serialize bởi global lock |
| **PTH-55** | Single-flight leader AS active:false | Mọi followers deny, không tạo principal |
| **PTH-56** | Single-flight leader AS timeout | Mọi followers fail closed, cleanup inflight |
| **PTH-57** | In-flight key chỉ theo subject | Regression fail vì cross-token mixing |
| **PTH-58** | In-flight key thiếu RS caller context | Regression fail vì AS metadata có thể khác |
| **PTH-59** | L2 add latency khi token churn cao | Benchmark xác nhận có/không lợi trước rollout |
| **PTH-60** | Cache write async sau revoke | Không ghi positive muộn trái generation |
| **PTH-61** | RS optional Redis down, AS healthy | Direct AS verify trong deadline |
| **PTH-62** | Required revocation ledger down | Fail closed; không bypass ledger |
| **PTH-63** | Cache miss và AS down | No principal; dependency response |
| **PTH-64** | Cache fresh positive và AS down | Chỉ cho phép trong TTL/policy, không kéo dài |
| **PTH-65** | Circuit breaker OPEN và cache miss | Fast-fail, không tạo authenticated guest |
| **PTH-66** | Orders forward token aud Orders sang Billing | Billing 401, không nhận original |
| **PTH-67** | RFC 8693 token exchange hợp lệ | New aud Billing, least scope; kiểm latency riêng |
| **PTH-68** | Token exchange denied/down | Không fallback forwarded Bearer/token forged |
| **PTH-69** | Multi-audience token có unknown recipient | Recipient-set policy độc lập membership |
| **PTH-70** | DPoP-bound cached token thiếu/sai proof | Reject, không downgrade thành Bearer |
| **PTH-71** | DPoP `jti` replay hoặc `ath` sai | Reject mỗi request dù introspection cache hit |
| **PTH-72** | mTLS-bound token có cert sai `cnf` | Reject binding dù cache hit |
| **PTH-73** | Prometheus metric tag chứa token/`sub`/PII | Privacy/cardinality regression fail |
| **PTH-74** | Hit rate tăng, revoke lag vượt SLO | Security gate fail dù p95 cải thiện |
| **PTH-75** | Wrong audience POST trả 401 nhưng DB vẫn đổi | Critical regression fail: no business side effects |

### Nhóm theo test tier

- **Unit/security policy:** PTH-15..21, 32..45, 50..52, 70..72.
- **Spring/AS-stub integration:** PTH-02..04, 12..14, 22..28, 33..34, 66..68.
- **Redis/revocation/concurrency:** PTH-35..65 với controlled clock, failover và test barriers.
- **Gateway/E2E + privacy:** PTH-01, 05..11, 69, 73..75.
- **Load/performance:** PTH-29..31, 53..54, 59, 74, dựa trên measurement/traffic mix chứ không dựa trên assertion 200.

**Các nhóm có thể giao nhau**; không phải mọi PTH case là một unit test duy nhất. Test phải vừa khẳng định **cách instrument**, vừa xác minh **security invariant không đổi**, nhất là khi optimization chạy ở nhiều pods/regions.

## 38. Quy trình tối ưu theo giả thuyết: thay một biến, đo và rollback

Một quy trình thực tế nên theo **vòng lặp chứng cứ**:

```mermaid
flowchart TD
    B["Baseline p95/p99, AS calls, revoke SLO"] --> H["Hypothesis: bottleneck cụ thể"]
    H --> E["Experiment one variable at a time"]
    E --> M["Measure traffic-equivalent before/after"]
    M --> G{"Security gates pass?"}
    G -- "No" --> R["Rollback / fix policy"]
    G -- "Yes" --> P{"Latency/AS-load gains real?"}
    P -- "No" --> R
    P -- "Yes" --> C["Canary + region rollout"]
    C --> O["Monitor revoke + policy denials + p99"]
    O --> B
```

### Ví dụ giả thuyết có thể kiểm

| Giả thuyết | Thử nghiệm một biến | Measurement | Rollback trigger |
| --- | --- | --- | --- |
| AS connection churn | Reuse pooled HTTP client | Handshakes/s, AS RTT, p99 | TLS/connection errors tăng |
| AS calls trùng từ concurrent requests | Bật single-flight bounded | AS leaders vs followers | Memory/wait deadline, wrong context sharing |
| L1 pod churn làm miss nhiều | Thêm L2 thử nghiệm | L1/L2 hits, AS call reduction, p99 | L2 overhead > gain hoặc stale/revoke risk |
| TTL hiện quá ngắn | Tăng max TTL **trong revoke budget** | AS calls, p95, revoke lag | Revoke SLO tiến sát/vi phạm |
| Retry amplification | Chỉ retry tại one adapter layer | AS attempts, error recovery, queue | Verified tokens bị 503 quá nhiều hay retry overload |
| Downstream fan-out tăng | Batch domain queries | Number of child RPCs, tail | Object authz/data consistency sai |
| Scope mapping tốn CPU | Precompile allowlist policy | CPU alloc, profiling | Authority mapping sai/regression |

**Không tối ưu đồng thời TTL, Redis topology, AS pool, retry và SecurityFilterChain rồi kết luận lý do cải thiện.** Canary từng thay đổi giúp tìm nguyên nhân và rollback có mục tiêu.

## 39. Runbook: API chậm vì token path hoặc AS đang quá tải

### Bước 1 — Phân biệt kinh nghiệm chủ quan với measurement

Xác định p50/p95/p99 của protected routes và baseline cùng traffic mix. So sánh route không yêu cầu introspection (public health chỉ để đo phần platform, không phải business comparator) và protected routes; đọc trace waterfall để phân biệt token verification, AS HTTP và domain DB.

### Bước 2 — Xác định cache đang làm gì

Kiểm L1/L2 positive/negative hits, misses, expired, invalid entries, backend errors, capacity evictions, TTL remaining và single-flight joins. **Hit rate là per lookup hay per logical verification?** Nếu hai biểu đồ dùng khác denominator, không so trực tiếp.

### Bước 3 — Tách AS bottleneck và Redis bottleneck

AS HTTP attempts/s có tăng? RTT/connection pool wait/HTTP 429/5xx hay caller authentication 401 có tăng? Redis GET p99/memory/evictions có tăng? Client có đang xin/gửi quá nhiều token one-time không? Không tự tăng TTL cho đến khi biết bottleneck.

### Bước 4 — Kiểm authentication security invariants

Dùng AS stub synthetic token `active:false`, `active:true + wrong aud` và request có DPoP proof sai. Chắc chắn **không tạo principal**, không domain side effect và không bị bypass bởi gateway/backend. Đối với AS outage, kiểm fail-closed; không để “fallback guest” tạo `SCOPE_*`.

### Bước 5 — Kiểm revocation freshness

Khi AS đã revoke, thời gian đến khi mọi RS/region từ chối có nằm trong approved SLO không? L1/L2 invalidation fan-out có hoạt động không? Redis failover/late positive write có hồi sinh token cũ không?

### Bước 6 — Cô lập tối ưu theo lớp

- **AS HTTP p99 cao:** kiểm network, pool, TLS, AS DB/state-store, AS rate limits.
- **AS attempts cao, hit thấp:** xem churn/TTL/invalidation, thử L1/conditional L2/single-flight.
- **L2 p99 cao:** Redis pool/locality/codec, cân nhắc bỏ hop L2 nếu không hiệu quả.
- **p99 cao dù AS calls thấp:** business DB/downstream fan-out và servlet thread pool.
- **Retry storm:** giảm retry layers/queue, đặt budget.
- **AS caller HTTP 401:** kiểm secret rotation/config, không gắn nhãn access token invalid.

### Bước 7 — Thử canary rồi quan sát

Canary tỷ lệ nhỏ với feature flag/rolling deploy. Giữ cùng security tests, SLO thresholds và đủ sample volume. Nếu cache hit tăng mà revoke lag vượt budget, **rollback**. Không đưa raw token/secret vào incident ticket hoặc metrics.

### Bước 8 — Viết regression

Khi thấy bottleneck, thêm test lặp lại được: AS WireMock latency injection, fake Clock TTL, concurrency latch, Redis failure, request/AS call count và end-to-end HTTP status/no side effect. Ghi lại baseline cùng định nghĩa measurement mới.

## 40. Checklist trước production cho tối ưu đường đi token

- [ ] Đã định nghĩa rõ **token issuance**, **token verification** và **downstream token exchange** là các paths khác nhau.
- [ ] Có baseline p50/p95/p99 end-to-end, AS RTT, L1/L2 latency, AS attempts và token-churn.
- [ ] Không cộng p95 các hops thành p95 end-to-end; có tracing waterfall thực.
- [ ] Có latency budget, AS timeout, retry budget và concurrency/bulkhead bounded.
- [ ] AS introspection qua HTTPS với TLS hostname/CA validation, authenticated RS caller và connection reuse.
- [ ] AS HTTP 200 `active:false` được reject, không chỉ kiểm HTTP 200.
- [ ] AS HTTP 401 do RS caller secret sai được phân biệt với user token invalid.
- [ ] AS timeout/TLS/429/5xx không tạo Authentication; custom 503 handler nếu contract cần được test.
- [ ] Không tạo trùng AS introspection từ gateway, custom filter và Spring filter khi không có mục đích.
- [ ] Custom `OpaqueTokenIntrospector` thực sự được `SecurityFilterChain` sử dụng; test raw Bearer qua MockMvc.
- [ ] Client truyền token qua `Authorization` trên TLS, không qua URI query hoặc logs.
- [ ] Không dùng `with(opaqueToken())` làm bằng chứng AS/cache đang hoạt động.
- [ ] Expected audience và issuer đến từ trusted server config, không từ request headers.
- [ ] `scope`/tenant/object owner được kiểm sau token authentication; cache principal không tự cấp business access.
- [ ] Positive cache **không** dùng raw token làm key; HMAC secret được quản lý, không log fingerprint.
- [ ] Cache key tách issuer, RS introspection caller, expected resource và policy version.
- [ ] Cached principal/value được validate schema/context/expiry và bảo vệ khỏi mutation/tampering.
- [ ] Positive cache có **absolute deadline** không vượt `exp`/max TTL/revocation budget; không sliding TTL.
- [ ] Negative cache nếu bật có bounded TTL/capacity/admission/rate limit, không lưu AS errors thành inactive.
- [ ] L1/L2 được benchmark với real traffic mix; không mặc định L2 luôn giúp latency.
- [ ] Single-flight có per-token/context keys, timeout, cleanup và bounded in-flight map.
- [ ] Retry diễn ra tại một lớp chính, có bounded attempts/backoff, không thử raw token tại AS không tin cậy.
- [ ] Concurrency/pool limits có headroom theo mean/p99 và AS throughput capacity.
- [ ] Revocation test đo **AS commit → RS last denial**, có metric/SLO theo region.
- [ ] Nếu có async invalidation, kiểm late positive cache write/race bằng generation/CAS khi policy cần.
- [ ] Redis required revocation ledger down dẫn tới fail-closed, không fallback bỏ ledger.
- [ ] Gateway trusted assertions được xác minh signature/issuer/audience/expiry; strip client-supplied identity headers.
- [ ] Downstream services không chấp nhận forwarded token sai audience; Token Exchange RFC 8693 được test khi dùng.
- [ ] DPoP/mTLS sender proof vẫn được xác minh trên từng request, kể cả introspection cache hit.
- [ ] Micrometer/Prometheus tags có bounded values, không chứa token, fingerprint, `sub`, user ID hoặc secret.
- [ ] Có negative tests `active:false`/wrong aud/expired/AS outage/Redis failure/no business side effects.
- [ ] Có load profiles cold cache, warm cache, high churn, invalid flood, AS/Redis outage và revoke.
- [ ] Có canary/rollback strategy khi p99, AS errors hoặc revocation lag suy giảm.

## 41. Câu hỏi tự kiểm tra và bài tập thực hành

1. Vì sao opaque access token cần introspection trong mô hình AS/RS mà JWT tự xác minh có thể không?
2. “Tối ưu đường đi token” có bao gồm client/gateway và downstream không, hay chỉ Redis?
3. Nếu client/RS có token `scope=orders.read` nhưng `aud=billing-api`, tối ưu nào hợp lệ?
4. Vì sao AS HTTP 200 không chứng minh token `active:true`?
5. AS HTTP 401 do secret RS sai khác RS trả 401 Bearer `invalid_token` như thế nào?
6. Có thể cộng p95 các hops để có p95 API không? Vì sao?
7. Với 500 AS requests/s và mean RTT 40ms, số in-flight AS trung bình theo Little's law bằng bao nhiêu?
8. Nếu AS RTT tăng 5 lần mà traffic giữ nguyên, tác động lên số connections/threads chờ dự kiến ra sao?
9. Kể ba nguyên nhân AS calls cao **không** liên quan trực tiếp L1/L2 TTL.
10. Vì sao L2 Redis có thể làm request miss **chậm hơn** introspection trực tiếp?
11. Trong mô hình L2 GET 4ms, AS 5ms, L2 PUT 4ms, cần L2 hit probability bao nhiêu để mean latency thấp hơn direct AS theo các giả định đó?
12. Positive cache hit có đồng nghĩa request được phép đọc mọi order của subject không?
13. Vì sao cache key không được chỉ dùng `sub` hoặc `client_id`?
14. Vì sao nên chứa expectedResourceId/AS caller trong key của shared cache?
15. Một HMAC fingerprint có an toàn để ghi vào Prometheus labels không?
16. Cache positive có `exp` phải tuân thủ giới hạn gì theo RFC 7662?
17. Vì sao không reset TTL khi positive cache hit?
18. Cache một AS timeout thành `active:false` sẽ gây hậu quả gì?
19. Single-flight khác positive cache hit như thế nào?
20. Nếu 10 requests cùng token miss đồng thời, metric nào chứng minh coalescing hoạt động?
21. Vì sao single-flight key phải tách AS issuer, caller và resource?
22. Tại sao global lock trên mọi token có thể trở thành bottleneck/DoS?
23. Revoke event được áp rồi nhưng positive cache write cũ đến muộn; cơ chế nào cần test?
24. Trong code Spring Boot, vì sao chỉ thêm `positive-ttl: PT5S` vào YAML không có nghĩa cache đã bật?
25. Vì sao `@Bean OpaqueTokenIntrospector` tồn tại vẫn chưa chứng minh actual filter chain đang dùng nó?
26. `with(opaqueToken())` nên dùng cho test nào, và không nên dùng cho test nào?
27. Vì sao gateway đã introspect token không phải lý do đủ để backend tin `X-Authenticated-User`?
28. Orders muốn gọi Billing thay mặt user, có thể dùng RFC 8693 như thế nào để vừa đúng audience vừa giảm repeated work?
29. Có thể giả định revoke original token sẽ revoke mọi exchanged token không?
30. Tại sao DPoP proof validation vẫn cần chạy khi introspection cache hit?
31. Với 2.400 verifications/s, L1 hit 1.320, L2 hit 486, single-flight joins 90, AS leaders 504, retries 15: tính effective cache hit, AS attempts per verification và AS call reduction.
32. Một cache hit rate 99% nhưng revoke lag vượt SLO có nên coi là tối ưu thành công không?
33. Vì sao cache error cần metric riêng thay vì tính thành miss?
34. Cần giữ những telemetry dimensions nào khi so latency giữa Orders/Billing mà không tiết lộ token?
35. Nếu AS và Redis cùng outage, vì sao không được tạo principal mặc định để cứu uptime?
36. Hãy đề xuất một thử nghiệm canary và điều kiện rollback cho việc tăng positive TTL.

**Ghi nhớ:** Tối ưu đường đi opaque access token là **giảm số lần xác minh thừa và độ trễ trên critical path trong khi vẫn giữ nguyên ranh giới tin cậy**. Đo đúng client/gateway/RS/AS/cache/downstream, tối ưu network/TLS/pool/timeouts, dùng **positive cache có TTL tuyệt đối**, namespace issuer/RS caller/audience, single-flight và bounded retries; **không** dùng token sai audience, không bỏ issuer/scope/object authorization, không cache outage thành token verdict, không kéo dài revocation lag ngoài SLO. **Performance được công nhận chỉ khi end-to-end latency giảm, AS load hợp lý và không có unauthorized acceptance**.

**Tài liệu tiêu chuẩn và kỹ thuật tham khảo:**

- RFC 6749 — *The OAuth 2.0 Authorization Framework*: https://www.rfc-editor.org/rfc/rfc6749.html
- RFC 6750 — *OAuth 2.0 Bearer Token Usage*: https://www.rfc-editor.org/rfc/rfc6750.html
- RFC 7009 — *OAuth 2.0 Token Revocation*: https://www.rfc-editor.org/rfc/rfc7009.html
- RFC 7662 — *OAuth 2.0 Token Introspection*, response, error, caching: https://www.rfc-editor.org/rfc/rfc7662.html
- RFC 8693 — *OAuth 2.0 Token Exchange*: https://www.rfc-editor.org/rfc/rfc8693.html
- RFC 8705 — *OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens*: https://www.rfc-editor.org/rfc/rfc8705.html
- RFC 8707 — *Resource Indicators for OAuth 2.0*: https://www.rfc-editor.org/rfc/rfc8707.html
- RFC 9110 — *HTTP Semantics*: https://www.rfc-editor.org/rfc/rfc9110.html
- RFC 9449 — *OAuth 2.0 Demonstrating Proof of Possession (DPoP)*: https://www.rfc-editor.org/rfc/rfc9449.html
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*: https://www.rfc-editor.org/rfc/rfc9700.html
- Spring Security — *Servlet OAuth 2.0 Resource Server Opaque Token*: https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html
- Spring Security — *Bearer Token Authentication*: https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html
- Spring Security — *Authentication Architecture*: https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html
- Spring Security — *Testing OAuth 2.0 with MockMvc*: https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html
- Spring Boot — *Actuator Metrics*: https://docs.spring.io/spring-boot/reference/actuator/metrics.html
- Micrometer — *Meters and Registries*: https://docs.micrometer.io/micrometer/reference/concepts/registry.html
- Micrometer — *Timers*: https://docs.micrometer.io/micrometer/reference/concepts/timers.html
- Prometheus — *Query Functions*: https://prometheus.io/docs/prometheus/latest/querying/functions/
- Prometheus — *Histograms and Summaries*: https://prometheus.io/docs/practices/histograms/
- OpenTelemetry — *Semantic Conventions for HTTP*: https://opentelemetry.io/docs/specs/semconv/http/
- WireMock — *Request Matching*: https://wiremock.org/docs/request-matching/
- JUnit 5 — *User Guide*: https://docs.junit.org/current/user-guide/
