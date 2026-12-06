# Kiểm thử cache introspection của opaque access token: TTL, thu hồi và ranh giới tin cậy

## Mục tiêu học tập

Bài **“Kiểm thử cache”** thuộc chương **“Testing opaque token”** của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** hướng dẫn thiết kế và kiểm tra các lớp cache khi Resource Server (RS) xác minh **opaque access token** qua **OAuth 2.0 Token Introspection (RFC 7662)**. Sau bài học, bạn có thể:

- Phân biệt cache **kết quả introspection**, cache **quyền ở API**, cache **membership/role**, cache **revocation** và HTTP cache; biết lớp nào được phép lưu và lớp nào không.
- Viết các test **positive cache** (token active), **negative cache** (token inactive), cache miss, hit, expiry, eviction, refresh và cache invalidation.
- Sử dụng **fake clock** để kiểm tra TTL, exp/nbf, biên thời gian, clock skew, TTL chính xác bằng 0, expiration tuyệt đối và không gia hạn TTL khi đọc.
- Bảo đảm cached `active:true` **không được dùng quá token expiration, tenant policy, audience, scope hoặc thời gian hiệu lực được phê duyệt**.
- Chứng minh `active:false` là kết quả hợp lệ của AS nhưng **HTTP 401/403 của introspection caller, 429/5xx, DNS/TLS/timeout và malformed responses** không phải token inactive.
- Đo và giới hạn **revocation lag**, xử lý revoke events, logout, client disable, membership thay đổi, tenant offboarding và policy version.
- Kiểm tra **cache namespace** theo trusted issuer, RS caller, audience/resource, tenant, token profile và policy context; phòng cross-resource/cross-tenant leakage.
- Đánh giá concurrent requests, **single-flight**, cache stampede, race giữa revoke và in-flight introspection, distributed caches, failover AS/RS.
- Dùng Spring Security `OpaqueTokenIntrospector` decorator và JUnit/HTTP stub để có **test thực** thay vì chỉ mock principal bằng `opaqueToken()`.
- Thực hiện load/chaos tests, giám sát hit ratio, latency, cache age, revoke SLO và error classification mà không ghi raw token.

> **Giới hạn phạm vi:** Cache không phải thành phần bắt buộc của RFC 7662; đây là **quyết định triển khai** nhằm giảm độ trễ và tải introspection. Mẫu thời gian, endpoints, scopes, token values và số liệu SLO trong bài chỉ là **fixtures minh họa**, không phải ngưỡng chuẩn. Không giả định Authorization Server (AS) nào cũng trả `exp`, `aud` hay có revoke event; RS phải thỏa thuận profile metadata và hành vi lỗi với AS. Kiểm thử cache **không thay** kiểm thử audience/scope/object authorization tại từng request.

## 1. Vì sao kiểm thử cache là một bài toán bảo mật?

Opaque access token là một handle mà Resource Server thường không thể tự đọc nội dung đáng tin. Với mô hình introspection, RS hỏi AS:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <RS_CALLER_CREDENTIAL_GIA_LAP>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<OPAQUE_ACCESS_TOKEN_GIA_LAP>&token_type_hint=access_token
~~~

AS có thể trả:

~~~json
{
  "active": true,
  "client_id": "shopping-web",
  "sub": "user-42",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1893492600
}
~~~

Để giảm lượt gọi AS, RS có thể cache một phần **metadata đã xác minh**. Nhưng điều đó tạo **hai đồng hồ**:

1. **Đồng hồ của AS/token state:** token có thể hết hạn, bị revoke, grant bị disable hoặc membership thay đổi.
2. **Đồng hồ của RS cache:** metadata `active:true` có thể tồn tại cho tới khi entry hết TTL hoặc nhận invalidation.

Nếu test chỉ assert cache hit ratio tăng, RS có thể nhanh hơn nhưng vẫn chấp nhận token **đã revoke**, sai audience, sai tenant hoặc hết hạn. Vì vậy phải kiểm tra **an toàn đồng thời với hiệu năng**.

### 1.1. Câu hỏi trọng tâm của mỗi test

1. Cache key định danh đúng **token và trust context** chưa?
2. Cached value có thực sự đến từ **introspection response đáng tin** không?
3. Cache entry còn **fresh theo TTL** và token còn **hợp lệ theo exp** không?
4. Request hiện tại có audience, scope, tenant, sender proof và object permission thích hợp không?
5. Khi revoke, policy change hoặc AS unavailable, cached evidence còn dùng được bao lâu?
6. Khi đồng thời nhiều requests, có race khiến token đã bị revoke **được đưa lại vào cache** không?
7. Khi cache miss hoặc invalid, RS có **fail closed** thay vì dùng stale principal không?
8. Log/metrics có làm lộ raw opaque token hoặc PII không?

### 1.2. Ba mục tiêu đánh đổi

| Mục tiêu | Cách cache hỗ trợ | Rủi ro cần test |
|---|---|---|
| **Latency** | Cache hit giảm round-trip tới AS. | Cache hit bỏ qua authorization ở API. |
| **Availability** | Cache hit còn TTL có thể phục vụ khi AS lỗi. | Stale-if-error kéo dài active token ngoài SLO. |
| **Revocation freshness** | TTL ngắn/invalidation rút ngắn thời gian nhận token revoked. | TTL dài hoặc replication lag làm tăng cửa sổ replay. |

Không có TTL “đúng cho mọi hệ thống”. Với API thanh toán nhạy cảm, TTL có thể cần rất ngắn hoặc không cache; public metadata API có thể chấp nhận TTL khác. Quyết định phải nằm trong **threat model và revocation SLO**.

## 2. Xác định chính xác thứ đang được cache

Một hệ thống có thể dùng chữ “token cache” cho nhiều dữ liệu khác nhau:

| Cache | Key logic | Value | Security owner |
|---|---|---|---|
| **Positive introspection** | Token + AS/RS caller/tenant/resource context. | Metadata active đáng tin, thời gian xác minh. | RS/Identity. |
| **Negative introspection** | Token + AS/caller/context. | Kết quả `active:false` đã được AS xác nhận. | RS/Identity. |
| **Token acquisition cache** ở OAuth Client | Client/resource/scope/grant context. | Access token do AS phát cho outbound calls. | OAuth Client team. |
| **Membership/role cache** | Subject/client + tenant + policy version. | Quyền hiện hành, role/entitlement. | Domain authorization. |
| **Object access decision cache** | Principal, action, object, tenant, policy version. | Allow/deny cho object. | API/domain team. |
| **Gateway pre-auth cache** | Token/issuer/audience/caller context. | Trusted identity assertion. | Gateway/platform. |
| **Business data cache** | Tenant + object/resource ID. | Order/payment data. | Data/domain team. |
| **HTTP response cache** | Route/headers/cache policy. | Response body. | API/CDN. |

**Trong bài này, đối tượng chính là kết quả RFC 7662 introspection**, nhưng test phải phát hiện các cache khác có thể tạo bypass. Ví dụ: token metadata còn đúng nhưng membership cache trả role ADMIN của tenant khác.

### 2.1. Không cache raw token như một “giá trị quyền”

Một entry không nên có dạng:

~~~text
cachedToken = "<RAW_BEARER_TOKEN>"
user = lastLoggedInUser
allow = true
~~~

Không dùng raw token làm metric label, log-visible key, trace tag, exception message. Nếu cần lập key, cân nhắc **HMAC với khóa bảo mật** trên token + namespace, rồi chỉ lưu fingerprint trong cache có ACL. HMAC không làm token tự an toàn; secret phải rotate và không lộ trong dumps.

### 2.2. Không cache kết quả `allow` cho mọi route

Cùng token có thể có scope `orders:read` và không có `orders:cancel`. Cache một kết luận “user authenticated” rồi bỏ qua route policy có thể biến GET được phép thành POST hủy đơn không được phép.

Cách an toàn: cache **trusted token metadata**, tiếp tục kiểm tra **route-level scope**, tenant, object/owner/action tại mỗi request; nếu cache cả authorization decision thì key phải gồm đầy đủ context và policy freshness, với threat model riêng.

### 2.3. Positive và negative cache không dùng chung lỗi

- **Positive cache:** Kết quả `active:true` từ AS, thỏa policy và TTL.
- **Negative cache:** Kết quả **HTTP 200 + Boolean `active:false`** từ trusted AS, TTL theo AS contract.
- **Không phải negative cache:** AS HTTP 401 do RS caller secret sai; HTTP 429, 5xx, TLS/DNS failure, timeout, malformed schema.
- **Không phải positive cache:** HTTP 200 với `active="true"` dạng String, thiếu `active`, hoặc response từ endpoint sai.

## 3. Kiến trúc kiểm thử: Client, Resource Server, cache và AS

~~~mermaid
flowchart LR
    C["OAuth Client"] -->|"Bearer opaque token"| F["RS Bearer filter"]
    F --> A["Caching OpaqueTokenIntrospector"]
    A --> K[("Positive / negative cache")]
    A -->|"Cache miss"| B["Bounded AS HTTP client"]
    B -->|"RFC 7662"| AS["Trusted Authorization Server"]
    A --> P["Token metadata / principal"]
    P --> G["Audience + scope + tenant + domain policy"]
    G --> D[("Protected data")]
    AS -.->|"Revocation/invalidation, nếu có"| K
~~~

### 3.1. Đường cache miss

1. Client gửi `Authorization: Bearer tokenO`.
2. RS trích token hợp lệ về syntax.
3. Tính secure cache key gắn trusted issuer, caller và policy context.
4. Cache miss.
5. Gọi AS bằng caller credential của RS, kiểm tra TLS/deadline.
6. AS trả Boolean `active:true` hoặc `active:false` (hoặc technical error).
7. Chỉ cache outcome hợp lệ theo policy/TTL; trả metadata hoặc lỗi phù hợp.
8. API kiểm tra audience, scope và object permissions.

### 3.2. Đường cache hit

1. Nhận token mới trong request, tính cùng key.
2. Cache hit chỉ được sử dụng nếu **entry còn TTL, token chưa quá exp và namespace trùng**.
3. Trả metadata đã xác minh cho authentication provider.
4. API **vẫn kiểm tra** audience, scope, sender binding nếu cần, tenant và object quyền hiện hành.
5. **Không** gọi AS nếu hit hợp lệ, trừ khi policy bắt buộc fresh introspection cho action nhạy cảm.

### 3.3. Đường AS unavailable

- Cache miss hoặc TTL expired: **không có bằng chứng mới**; fail closed.
- Cache hit còn TTL: có thể dùng metadata theo **approved policy**, không bỏ token/route/business checks.
- AS HTTP 401 caller: không tự suy user token inactive.
- AS 5xx/timeout: không cache lỗi thành `active:false` và không tạo default principal.
- Cache hit active nhưng token exp đã qua: reject dù AS không sẵn sàng.

### 3.4. Sơ đồ thời gian

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Resource Server
    participant Cache as Introspection Cache
    participant AS as Authorization Server

    C->>RS: Bearer Token O
    RS->>Cache: lookup(issuer, caller, token)
    Cache-->>RS: MISS
    RS->>AS: POST introspect Token O
    AS-->>RS: active=true exp=... scope=...
    RS->>Cache: put trusted metadata, bounded TTL
    RS-->>C: Response after route/object policy

    C->>RS: Bearer Token O again
    RS->>Cache: lookup(...)
    Cache-->>RS: HIT fresh active
    RS-->>C: Response after route/object policy

    Note over AS,RS: AS may revoke Token O during TTL.
    C->>RS: Bearer Token O after cache expiry
    RS->>Cache: lookup(...)
    Cache-->>RS: EXPIRED
    RS->>AS: POST introspect Token O
    AS-->>RS: active=false
    RS-->>C: 401 invalid_token
~~~

## 4. Chuẩn hóa test fixtures trước khi đo cache

### 4.1. Tokens và context giả lập

| Fixture | AS response | Sử dụng trong test |
|---|---|---|
| `token-active-orders` | active:true, aud=orders-api, scope=orders:read, exp tương lai. | Positive cache, TTL. |
| `token-active-refund` | active:true, aud=payments-api, scope=payments:refund. | Audience isolation, privileged route. |
| `token-revoked` | active:false. | Negative cache, revoke. |
| `token-no-exp` | active:true, không có exp. | TTL policy khi AS không trả exp. |
| `token-near-exp` | active:true, exp chỉ cách hiện tại vài giây. | Không cache vượt exp. |
| `token-tenant-a` | active:true, tenant_id=tenant-a. | Cross-tenant cache isolation. |
| `token-sender-bound` | active:true, sender binding metadata. | DPoP/mTLS proof mỗi request. |
| `token-malformed` | `active="true"` hoặc thiếu active. | Không cache malformed result. |
| `token-unknown` | active:false (caller được phép thấy). | Negative cache. |

Tên tokens chỉ là placeholders. Với AS stub, dùng **test credentials**, không dùng production access token, RS client secret hay PII trong repository.

### 4.2. Cố định clock và tuyệt đối hóa các thời điểm

Ví dụ:

~~~text
T0 = 2030-01-01T00:00:00Z  (fake clock)
approvedPositiveTTL = 30s
approvedNegativeTTL = 5s
token expires at T0 + 12s
AS state initially active=true
~~~

Một test cache tốt **không sleep 30 giây**; thay vào đó dùng fake clock để tiến thời gian xác định, tái lập được ngay trong unit test.

### 4.3. Fake clock là một dependency phải inject

Không viết:

~~~java
// Anti-pattern: unit test khó điều khiển time và dễ flaky.
Instant now = Instant.now();
Thread.sleep(30000);
~~~

Nên truyền `Clock` hoặc `Ticker` của cache implementation vào constructor. Nếu cache library dùng **monotonic timer** nội bộ, giả lập monotonic ticker riêng; nếu kiểm tra JWT/introspection `exp` theo UTC, dùng Clock UTC được tiêm. Test phải làm rõ **TTL monotonic** và **Unix timestamp/wall clock** không bị nhầm.

### 4.4. Test tính toán TTL hiệu lực

Với metadata `exp` hợp lệ:

\[
TTL_{effective} = \max(0,\min(TTL_{approved}, exp - now))
\]

Nếu còn các freshness bounds khác:

\[
TTL_{effective} = \max(0, \min(TTL_{approved},exp-now,policyDeadline-now))
\]

Nếu AS không trả `exp`, policy cần TTL hữu hạn đã duyệt và xử lý trạng thái token phù hợp; **không tự coi missing exp là token sống vô hạn**. Nếu `exp ≤ now`, entry không được active/cached dùng lại.

### 4.5. Những kỳ vọng cần định nghĩa rõ

- Cache dùng **absolute TTL từ lúc xác minh**, không gia hạn theo mỗi cache hit, trừ khi có cơ chế revalidation đáng tin được thiết kế.
- TTL và exp dùng **comparison ở biên**: `now == expiresAt` phải coi expired.
- Cache TTL tính theo giây/ms với conversion chính xác; test precision rounding.
- Token exp từ AS phải được parse kiểu integer timestamp hợp lệ; không cast String bừa.
- Store metadata nên có `verifiedAt` và `expiresAt` để quan sát freshness; tránh log token.
- AS HTTP 200 khác `active:true`; schema validation là bước trước cache.

## 5. Phân loại outcome của introspection trước khi cache

Đây là phần quan trọng nhất cho test semantics:

| HTTP/response từ AS | Outcome | Có cache không? | Xử lý RS |
|---|---|---|---|
| 200, `active:true` Boolean, metadata hợp lệ | **ACTIVE** | Có thể positive cache trong TTL/exp. | Vẫn check aud/scope/tenant/object. |
| 200, `active:false` Boolean | **INACTIVE** | Có thể negative cache ngắn. | Reject token, thường 401 invalid_token. |
| 200, `active:"true"` String | **MALFORMED** | Không positive/negative cache. | Fail closed, cảnh báo contract. |
| 200, thiếu `active` | **MALFORMED** | Không cache. | Fail closed, no principal. |
| 200, HTML/login page | **MALFORMED/WRONG ENDPOINT** | Không cache. | Fail closed; chẩn đoán AS/proxy. |
| 401/403 từ AS khi RS caller không hợp lệ | **CALLER AUTH FAILURE** | Không cache thành token inactive. | Fail closed, kiểm tra credential. |
| 429 từ AS | **RATE LIMITED** | Không cache token outcome. | Bounded retry/backoff theo contract. |
| 5xx từ AS | **DEPENDENCY FAILURE** | Không cache token outcome. | Fail closed nếu không có cache còn hạn. |
| DNS/TLS/connect/read timeout | **UNVERIFIABLE** | Không cache token outcome. | Fail closed; không fake active. |
| 200, active:true nhưng aud sai | **TOKEN NOT ALLOWED AT THIS RS** | Không cache như positive authorization cho RS đó; có thể lưu metadata nếu policy tách kiểm tra. | Reject wrong audience. |
| 200, active:true nhưng thiếu required scope | **TOKEN NOT ALLOWED FOR ACTION** | Metadata có thể cache; không cache global allow. | 403 insufficient_scope (khi auth hợp lệ). |
| 200, active:true nhưng tenant mismatch | **CROSS-TENANT DENIAL** | Không dùng response để cấp quyền khác tenant. | Reject cross-tenant; namespace isolation. |

**Lưu ý:** AS có thể trả `active:false` cho token mà caller không được phép tra cứu theo RFC 7662/privacy policy. Negative cache của caller A không được sử dụng như kết quả globally inactive cho caller B.

## 6. Kiểm thử positive cache: miss, hit và revalidation

### 6.1. Test P01 — lần đầu miss, lần sau hit

Fixture:

~~~text
T0 = 2030-01-01T00:00:00Z
Token = token-active-orders
AS: HTTP 200 active=true, aud=orders-api,
    scope=orders:read, exp=T0+120s
Approved positive TTL = 20s
~~~

| Bước | Clock | Request | AS calls cộng dồn | Kỳ vọng |
|---|---|---|---|---|
| 1 | T0 | GET /orders/1, Token O | 1 | Miss → AS active → route/object policy. |
| 2 | T0+1s | GET /orders/2, Token O | 1 | Hit nhưng kiểm tra quyền order 2 riêng. |
| 3 | T0+19.999s | GET /orders/3, Token O | 1 | Hit trong TTL. |
| 4 | **T0+20s** | GET /orders/4, Token O | 2 | Entry expired, introspect lại. |

**Assertions:** AS call count chính xác; cache hit không bỏ domain object checks; ở mốc `now == expiresAt` không còn fresh. Không assert HTTP 200 với object giả nếu domain authorization chưa được thiết lập.

### 6.2. Test P02 — hit không được gia hạn TTL

~~~text
T0:        AS validates token; cache expires at T0+20s
T0+18s:    cache HIT; expiresAt must remain T0+20s
T0+19.9s:  cache HIT; expiresAt remains unchanged
T0+20s:    cache EXPIRED
~~~

Sai lầm phổ biến là **sliding expiration**: mỗi lần hit đặt lại `expiresAt=now+TTL`, làm metadata active có thể tồn tại vô hạn khi token được gọi liên tục. Nếu hệ thống chủ đích có sliding TTL, cần revalidation/absolute maximum age và revocation SLO rõ; không dùng cache hit làm bằng chứng mới từ AS.

### 6.3. Test P03 — cùng token, hai routes, scopes khác nhau

Token có `orders:read` nhưng không có `orders:cancel`. Hai requests:

~~~http
GET /api/orders/123 HTTP/1.1
Authorization: Bearer <TOKEN_O>
~~~

~~~http
POST /api/orders/123/cancel HTTP/1.1
Authorization: Bearer <TOKEN_O>
~~~

AS có thể chỉ được gọi một lần nhờ cache, nhưng GET phải tiếp tục kiểm tra owner/order, và POST **bị từ chối vì scope không đủ**. Không cache một kết luận global “authenticated = allowed for any route”.

### 6.4. Test P04 — active nhưng sai audience

AS trả `active:true` với `aud=["payments-api"]` khi Token O được gửi tới orders-api:

- RS từ chối sai audience dù AS active.
- Không trả principal có quyền orders-api.
- Nếu caching layer lưu **raw verified metadata** thì mọi lần hit vẫn phải check audience; hoặc policy chọn không lưu token không dành cho RS.
- Không biến cached allow ở payments-api thành allow ở orders-api.

### 6.5. Test P05 — membership thay đổi khi token vẫn active

~~~text
T0: user-42 có VIEWER tại tenant-a, token active cached
T0+5s: user-42 bị xóa membership tenant-a
T0+6s: introspection cache HIT active
Expected: domain permission bị từ chối ngay hoặc trong
          membership freshness SLO đã phê duyệt
~~~

Introspection cache không thay membership/role cache. Nếu hệ thống yêu cầu revoke tức thì, cần invalidation hoặc fresh membership check theo business policy.

### 6.6. Test P06 — thay đổi route policy

Ngày đầu endpoint yêu cầu `orders:read`; sau deploy cần `orders:sensitive-read`. Test cached metadata vẫn có `orders:read` nhưng **không** được biến thành quyền mới. Nếu cached authorization decisions tồn tại, chúng cần policy version hoặc invalidation. Test rolling deployment hỗn hợp policy versions.

## 7. Kiểm thử TTL bằng fake clock và các thời điểm biên

### 7.1. Ma trận thời gian

Giả sử TTL=30s và token exp=T0+100s.

| Case | Clock | Kỳ vọng |
|---|---|---|
| T01 | T0 (chưa có entry) | Miss, gọi AS. |
| T02 | T0+1ns | Hit nếu entry còn fresh. |
| T03 | T0+29.999s | Hit. |
| **T04** | **T0+30s** | **Expired** theo mốc bằng nhau. |
| T05 | T0+30.001s | Miss, introspect lại. |
| T06 | Clock wall-time lùi | Không kéo dài TTL nếu dùng monotonic ticker. |
| T07 | TTL=0 | Cache disabled, no positive reuse. |
| T08 | TTL âm | Reject invalid config hoặc clamp theo policy đã ghi rõ. |
| T09 | TTL quá lớn/tràn integer | Reject/clamp, không cache vô hạn. |
| T10 | Đổi timezone | TTL/exp không đổi vì thời gian UTC/monotonic. |
| T11 | Hit liên tục trước TTL | Không gia hạn fixed expiry. |
| T12 | Cache eviction trước TTL | Re-introspection an toàn, không fail-open. |

### 7.2. Inject Clock/Ticker thay vì Thread.sleep

~~~java
Clock base = Clock.fixed(
    Instant.parse("2030-01-01T00:00:00Z"), ZoneOffset.UTC);

// Test pseudocode: MutableClock and IntrospectionCache
// are project-specific test helpers.
MutableClock clock = new MutableClock(base);
IntrospectionCache cache =
    new IntrospectionCache(clock, Duration.ofSeconds(30));

clock.advance(Duration.ofSeconds(30));
assertFalse(cache.hasFreshEntry(cacheKey));
~~~

**`MutableClock`, `IntrospectionCache` là lớp giả định**, không phải built-in Java/Spring classes. Nếu cache library dùng monotonic ticker riêng (như nhiều implementation Caffeine), cần inject ticker hoặc fake time source cho chính cache; application `Clock` riêng **không tự điều khiển** expiration của cache vendor.

Tránh test `Thread.sleep(30_000)` vì chậm, flaky và không kiểm tra được equality boundary. Dùng một số integration tests với TTL ngắn trên Redis/library thật chỉ để kiểm chứng wire behavior.

### 7.3. Wall clock và monotonic duration

- Cache TTL nên đo bằng nguồn thời gian **monotonic** khi thích hợp để tránh clock drift.
- Exp từ introspection là thời điểm tuyệt đối; so bằng UTC `Instant`.
- Test RS clock nhảy lùi/tiến và NTP corrections.
- Không cho clock rollback “hồi sinh” entry expired.
- AS/RS clock skew tolerance là policy phải có giới hạn, không phải cách kéo dài token revoke window.

### 7.4. Response AS chậm và TTL computation

~~~text
T0: request introspection được gửi
T0+3s: AS response active=true tới RS
Token expires at T0+4s
~~~

Nếu RS cache 30s kể từ T0, nó có thể kéo dài hiệu lực ngoài exp. Test tính remaining exp tại thời điểm **nhận/kiểm tra response**, chỉ cache tối đa 1s còn lại, và không cache nếu response tới sau exp. Request đã quá overall deadline không được tự succeed/cache response muộn ngoài recovery policy.

## 8. Kiểm thử exp, nbf, iat và tính hợp lệ theo thời gian

### 8.1. Exp ngắn hơn TTL

~~~text
T0 = 2030-01-01T00:00:00Z
positiveTTL = 30s
exp = T0+12s
effectiveTTL = min(30s,12s) = 12s
~~~

Assertions: T0+10s có thể hit; **T0+12s** bắt buộc hết hạn; T0+13s không được cấp principal, kể cả AS down; positive entry không được sống đến T0+30s.

### 8.2. Exp đã quá hạn

Một response AS có `active:true` nhưng `exp` đã trong quá khứ theo RS Clock. Khi hợp đồng yêu cầu validate exp, RS phải deny, không tạo positive entry với TTL âm/overflow. Test `now == exp` và `now > exp`.

### 8.3. Missing exp

RFC 7662 không bắt buộc `exp` xuất hiện. Test hai chính sách khác nhau:

1. **Strict profile:** AS thiếu `exp` → reject schema/contract.
2. **AS-managed state:** chấp nhận `active:true` không exp, nhưng cache TTL vẫn hữu hạn và được duyệt; revalidate thường xuyên.

Không hiểu `exp=null` là infinite lifetime.

### 8.4. Nbf và negative TTL

~~~text
T0: token not valid until nbf=T0+10s
T0+9s: deny under nbf policy
T0+10s: time condition met; still need active/aud/scope
~~~

Nếu AS trả `active:false` trước nbf, negative cache quá dài có thể từ chối cả khi token đã trở nên hợp lệ; test phù hợp với AS token lifecycle. Không cache “allow” trước nbf để tái sử dụng.

### 8.5. Iat không phải expiration

`iat` là thời điểm phát token theo metadata contract, không thể lấy nó thay `exp` hoặc AS revoke state. Test token còn hạn nhưng iat cũ, token mới iat gần hiện tại nhưng bị revoke, và khác biệt token lifecycle/version.

### 8.6. Seconds so với milliseconds

~~~text
expSeconds = 1893492600        // Unix seconds
nowMillis  = 1893492000000     // Unix milliseconds
~~~

So hai đơn vị sai có thể gây false deny hoặc active vô thời hạn. Test parser integer range và `Instant.ofEpochSecond(...)`, không tùy tiện cast số nguyên sang milliseconds.

## 9. Kiểm thử negative cache và active:false

### 9.1. Negative outcome hợp lệ

AS trả:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
~~~

RS có thể lưu outcome negative trong TTL ngắn đã duyệt, ví dụ 3s. Test:

~~~text
T0:     Token X -> AS active=false, AS call count=1
T0+1s:  Token X -> cached inactive, AS call count=1
T0+3s:  Negative expired -> AS called again
~~~

Response API có thể là 401 `invalid_token`; **không** trả 503 khi đã có kết quả inactive còn fresh.

### 9.2. Negative cache cũng có rủi ro false denial

Nếu AS replica A ban đầu trả `active:false` nhưng sau đó state authoritative chuyển thành `active:true` (ví dụ thời điểm kích hoạt/token replication), negative TTL dài có thể tạm từ chối token hợp lệ. Đây là rủi ro **availability/freshness**, không phải privilege escalation. Test sau khi negative TTL hết thì request được xác minh lại, không deny vĩnh viễn theo fingerprint.

### 9.3. AS HTTP 401 caller **không** thành negative cache

~~~http
HTTP/1.1 401 Unauthorized
Content-Type: application/json

{"error":"invalid_client"}
~~~

Kỳ vọng: không ghi `active:false`, không kết luận user token revoked; báo caller auth/config error, fail closed nếu cache miss. Sau sửa RS caller secret, request tiếp theo **có thể hỏi AS** mà không bị negative cache sai chặn.

### 9.4. 429/5xx/timeout cũng không phải inactive

Với HTTP 429/503, DNS/TLS error, connect/read timeout hoặc malformed HTTP 200 JSON:

- Không cache như token inactive hoặc active.
- Không trả `invalid_token` chỉ vì AS unavailable.
- Bounded retry/backoff có thể áp dụng với transient errors theo policy, nhưng không replay vô hạn.
- AS phục hồi phải có đường introspection mới và breaker recovery.
- Circuit breaker state riêng không được trộn với token cache entries.

### 9.5. AS caller-specific negative results

~~~text
orders-rs introspects Token P -> AS returns active=false
payments-rs introspects Token P -> AS returns active=true
~~~

AS có thể cố ý che trạng thái token ngoài quyền caller. Test negative cache isolation theo **RS caller + issuer**; kết quả orders-rs không được dùng để từ chối globally mọi caller khác.

## 10. Cache key, issuer, tenant và audience isolation

### 10.1. Key gắn trust context

~~~text
namespace = {
    trustedIssuerId,
    introspectionCallerId,
    resourceServerId,
    requestedTenantId,
    tokenTypePolicy,
    validationPolicyVersion
}

key = HMAC_SHA256(cacheSecret, encodeLengthPrefixed(namespace, rawToken))

value = { verifiedMetadata, verifiedAt, expiresAt }
~~~

Đây là schema khái niệm, không phải standard RFC. Nếu chỉ cache **raw verified metadata** và audience được kiểm tra độc lập mỗi request, namespace có thể điều chỉnh theo AS/caller policy; tuyệt đối không cache global `allow=true` dùng chung routes/resources.

### 10.2. Ma trận isolation

| Test | Hai ngữ cảnh cùng raw token | Kỳ vọng |
|---|---|---|
| K01 | Issuer A vs issuer B | Không reuse entry cross-issuer. |
| K02 | orders-rs vs payments-rs | Không dùng metadata cross-caller khi AS policy khác. |
| K03 | tenant-a vs tenant-b | Không nâng quyền cross-tenant. |
| K04 | orders-api vs payments-api | Không dùng cached authorization allow của orders cho payments. |
| K05 | Policy version 1 vs version 2 | Revalidation/invalidation đúng. |
| K06 | GET read vs POST refund | Không dùng cached read allow cho refund. |
| K07 | Same subject, different token/scope | Không key chỉ theo subject. |
| K08 | Raw token prefix trùng | Không prefix matching; hash toàn bộ token. |
| K09 | Empty/malformed token | Không cache shared anonymous/empty token principal. |
| K10 | Case-sensitive opaque token bytes | Không lowercase token. |
| K11 | Cache HMAC secret rotate | Key version/old entries xử lý an toàn. |
| K12 | Tenant suspended/offboarded | Lifecycle denial dù cache active. |

### 10.3. HMAC tests và dữ liệu nhạy cảm

- Identical token + namespace + HMAC secret → stable key.
- Thay đổi một byte token, issuer, caller hoặc tenant → key khác.
- Rotate HMAC secret → digest khác; không phục hồi stale entry ngoài policy.
- Không ghi raw token, HMAC secret hay full introspection principal vào logs.
- Cache value có thể mang subject/client/tenant PII; cần ACL, retention, encryption policy và hạn chế dumps.
- Không đưa token fingerprint vào metric labels tạo high cardinality hoặc khả năng liên kết người dùng.

**HMAC key không mã hóa metadata**. Tách kết quả theo namespace và quản lý secret là hai lớp bảo vệ khác nhau.
## 11. Kiểm thử thu hồi token và revocation lag

### 11.1. Cache hit sau revoke: thời gian phải đo được

~~~text
T0:     AS introspects Token O -> active=true
        RS caches until T0+20s
T0+5s:  AS commits revocation of Token O
T0+6s:  Client presents Token O again
T0+20s: RS cache expires, introspects again
~~~

Nếu không có revoke event và policy cho phép positive cache, RS **có thể vẫn dùng evidence cũ** tới TTL. Đây là **revocation detection lag**, cần được định nghĩa thành security SLO. Test phải đo từ thời điểm AS commit revoke tới khi **tất cả RS instances cần thiết** ngừng chấp nhận token.

### 11.2. R01 — revoke không có event

1. AS stub trả active:true, token có audience/scope/exp đúng.
2. RS cache metadata trong TTL.
3. Đổi AS stub thành active:false ở T0+5s.
4. Kiểm tra response tại T0+6s theo approved cache freshness policy.
5. Tiến fake clock tới chính mốc TTL hết.
6. Gửi request mới, assert AS được hỏi lại và trả inactive.
7. Assert domain service không được gọi sau denial.
8. Assert revocation detection lag trong giới hạn đã phê duyệt.

Không tuyên bố revoke tức thời nếu kiến trúc không có invalidation.

### 11.3. R02 — revoke event

~~~mermaid
sequenceDiagram
    autonumber
    participant AS as Authorization Server
    participant E as Trusted revocation event bus
    participant A as Resource Server A
    participant B as Resource Server B

    AS->>AS: Commit revoke Token O
    AS-->>E: Authenticated revoke event
    E-->>A: Event: issuer/token-id/version
    E-->>B: Event: issuer/token-id/version
    A->>A: Invalidate positive cache
    B->>B: Invalidate positive cache
    Note over A,B: Fresh checks required after invalidation
~~~

Event schema là **kiến trúc tùy chọn**, RFC 7662 không bắt buộc có event. Test events **duplicate, reordered, delayed, missing, malicious**; consumer crash trước/sau ack; mọi pods/regions; issuer/tenant namespace; không đưa raw Bearer token vào event nếu không cần.

### 11.4. R03 — response active đến sau revoke invalidation

~~~text
T0:     Request A starts AS introspection, response blocked.
T0+1s:  AS commits revoke O, invalidation reaches RS.
T0+2s:  RS invalidates O and advances generation/epoch.
T0+3s:  Blocked AS response arrives with old active=true.
BUG:    RS caches old active=true after invalidation.
~~~

Cần test giữ AS response bằng latch, gửi revoke event, rồi release HTTP response. **Không được tái điền positive entry cũ**. Một cơ chế:

~~~text
g = generation(key) before AS call
response = introspect(token)
atomicPutOnlyIfGenerationUnchanged(key, g, response, ttl)
~~~

Vẫn phải giải quyết race giữa **check generation và put**; thao tác nên atomic/CAS hoặc có authoritative version. Fencing local không bảo đảm instantaneous revoke trên mọi region nếu event không tới; TTL bounded vẫn cần.

### 11.5. R04 — AS failover sang replica chưa biết revoke

Revoke tại AS region A, failover introspection sang B chưa đồng bộ. B có thể trả `active:true` dù A vừa revoke. Kiểm thử:

- State lag trong AS cluster.
- Positive cache từ B có TTL/freshness policy phù hợp.
- Không chuyển token issuer A sang issuer lạ C.
- Đo end-to-end max lag qua AS replicas **và** RS caches.
- Health 200 của replica không tự chứng minh revocation consistency.

### 11.6. Membership và token exchange descendants

Revoke Token O **không mặc nhiên** revoke token đã exchange Token I hoặc thay đổi membership cached ở RS. Test grant/session lineage theo AS contract. Nếu user bị xóa khỏi tenant, token metadata còn active có thể không bảo đảm role hiện hành; phải kiểm tra membership authorization freshness hoặc invalidate đúng cache.

## 12. Kiểm thử concurrency và single-flight

### 12.1. C01 — 100 concurrent cache misses cùng token

~~~text
100 concurrent requests for Token O
Cache initially empty
AS stub waits 200ms behind a barrier
Single-flight key = token + trusted issuer/caller/resource context
~~~

Kỳ vọng nếu implementation có single-flight:

- Một in-flight AS call cho mỗi cache key/context, không phải 100.
- Followers chờ outcome cùng deadline/cancellation policy.
- Khi AS active, **mỗi request** tiếp tục route/object authorization riêng.
- Cache put không mất revocation generation.
- In-flight map được cleanup cả khi success, error và cancel.

### 12.2. C02 — không coalesce cross-tenant/caller

Cùng token string nhưng context A là `issuer-A/orders-rs/tenant-a`, B là `issuer-B/payments-rs/tenant-b`. Không được ghép chung một in-flight task, không lấy cached response của A làm evidence cho B. Test hai contexts bằng AS stubs/caller identities độc lập.

### 12.3. C03 — 100 concurrent inactive tokens

Nếu AS trả HTTP 200 active:false:

- Mọi request bị từ chối.
- Negative cache/single-flight có thể giảm tải trong policy TTL.
- Inactive là **valid token denial**, không phải AS technical failure để mở breaker.
- Không leak token/subject qua error body.
- Mỗi caller/issuer context có negative cache riêng.

### 12.4. C04 — concurrent AS outage

Với 100 requests và AS timeout:

- Không cache technical error thành active:false.
- Không tạo default authenticated principal.
- Bounded retry/deadline, connection pool và bulkhead.
- Không nhân attempts vô hạn theo số followers.
- Exception/future được cleanup; khi AS hồi phục có thể xác minh lại.
- Không giữ Servlet threads hoặc memory vô hạn.

### 12.5. C05 — leader cancellation và race

Test leader Client hủy request, follower mới join, AS response tới trễ, cache write xảy ra sau cancel, follower còn deadline, và revoke event tới giữa chừng. Mỗi case phải có lifecycle rõ; **không reuse exception đã cached vĩnh viễn**. Nếu dùng Reactor/WebFlux, test cancellation và non-blocking behavior riêng.

### 12.6. Cache stampede sau khi TTL hết đồng loạt

~~~text
10,000 cached tokens expire near T0+30s.
10,000 clients request again near T0+31s.
AS receives a sudden large revalidation burst.
~~~

Các biện pháp có thể gồm TTL jitter **không vượt exp/revoke bound**, bounded concurrency, coalescing và backpressure. Test jitter bằng deterministic random seed để reproducible; đo AS calls, queue size, p95/p99 và failures, không chỉ hit ratio.

## 13. Kiểm thử cache phân tán nhiều pods/regions

### 13.1. L1/L2 cache tạo rủi ro TTL reset

~~~text
RS Pod A -- L1 cache --+
                       +-- L2 Redis cache -- AS
RS Pod B -- L1 cache --+
~~~

Entry do AS xác minh ở T0, TTL=30s. Pod B đọc L2 tại T0+25s rồi ghi L1 với TTL mới 30s → entry có thể sống đến T0+55s: **sai**.

Test dùng absolute expiry:

~~~text
verifiedAt = T0
expiresAt = T0+30s
L2 -> L1 promotion at T0+25s
L1 expiresAt must be <= T0+30s
~~~

### 13.2. D01 — revoke trên tất cả pods

Pod A/B có entry Token O. AS revoke và gửi event. Pod A invalidate nhanh, B nhận chậm. Test:

- B không chấp nhận vượt approved revocation window.
- B không repopulate stale entry từ L2 sau invalidate.
- Event duplicate/reorder không gây “revive”.
- Tất cả pods có HMAC key/policy version tương thích cho invalidation.

### 13.3. D02 — Redis unavailable

L2 down:

- L1 positive hit còn TTL có thể tiếp tục theo policy.
- L1 miss có thể gọi AS trực tiếp có giới hạn hoặc fail closed.
- Không dùng stale L2 entry ngoài TTL.
- AS calls không tăng vượt capacity; circuit/bulkhead vẫn bounded.
- Redis và AS đều down → fail closed nếu không còn trusted fresh evidence.

### 13.4. D03 — failover AS với token-state replication lag

Chỉ dùng AS replicas trong trusted issuer/token authority, có consistency đủ SLO. Test AS region A revoke, AS B chưa nhận event, RS pods trong hai vùng introspect/cached metadata; đo **worst-case reject latency** chứ không lấy average region tốt nhất.

### 13.5. D04 — rolling deployment cache schema

Version V1 và V2 có thể serialize principal khác nhau:

- Reject cached metadata malformed/unknown schema.
- Cache version/policy namespace được kiểm soát khi rollout/rollback.
- Không dùng V1 cached allow nếu V2 đã thay route scope.
- Không deserialize untrusted cache value thành Java object có nguy cơ gadget.
- V2 không tự thêm default roles khi field vắng mặt.

### 13.6. D05 — eviction và cache-size denial of service

Một attacker gửi nhiều random token values để tạo cache misses/negative entries. Test max cache entries, memory pressure, eviction, HTTP size limits, AS request throttling, negative TTL và key length. Eviction chỉ tăng revalidation load, **không thay đổi quyền truy cập**. Không dùng token fingerprints làm metric labels high-cardinality.

## 14. Spring Security: thiết kế CachingOpaqueTokenIntrospector

### 14.1. Vị trí trong filter chain

~~~mermaid
flowchart TD
    A["Authorization: Bearer token"] --> B["BearerTokenAuthenticationFilter"]
    B --> C["OpaqueTokenAuthenticationProvider"]
    C --> D["CachingOpaqueTokenIntrospector"]
    D --> E{"Cache entry fresh?"}
    E -->|"Hit"| F["Trusted metadata"]
    E -->|"Miss"| G["Delegate OpaqueTokenIntrospector"]
    G --> H["Trusted AS RFC 7662 HTTP"]
    H --> I["Validate active and profile"]
    I --> J["Put positive/negative under policy"]
    J --> F
    F --> K["Audience, scope, tenant, sender and object policy"]
~~~

Cách hiện thực cụ thể là **ứng dụng hoặc thư viện được phê duyệt**, không phải RFC 7662 tự định nghĩa cache. Spring Security dùng interface `OpaqueTokenIntrospector` với method:

~~~java
OAuth2AuthenticatedPrincipal introspect(String token);
~~~

### 14.2. Pseudocode decorator

~~~text
function introspect(rawToken, trustedContext):
    reject missing or malformed Bearer credential
    require trusted issuer/RS caller/resource policy
    key = hmacCacheKey(trustedContext, rawToken)
    now = clock.instant()

    entry = cache.get(key)
    if entry != null AND entry.expiresAt > now:
        if entry.active:
            return validateTrustedMetadata(entry, trustedContext, now)
        else:
            throw InvalidAccessToken

    generation = invalidationFence.current(key)
    result = boundedTrustedASIntrospection(rawToken, trustedContext)

    if result is timeout, caller401, AS5xx or malformed:
        throw AuthorizationDependencyUnavailable

    if result.active == false:
        putNegativeIfAllowed(key, generation, negativeTTL)
        throw InvalidAccessToken

    require result.active is Boolean true
    metadata = validateIssuerAudienceTenantTokenTypeAndTime(result)
    expiresAt = min(now + approvedTTL, expIfKnown, otherFreshnessLimits)

    if expiresAt <= now:
        throw InvalidAccessToken

    cache.atomicPutIfGenerationUnchanged(key, generation,
        Positive(metadata, expiresAt))
    return validateTrustedMetadata(metadata, trustedContext, now)
~~~

Đây là **mã giả**, không phải Spring Java API có sẵn. Cần kiểm tra metadata schema, TLS, concurrency, HMAC key secret, negative TTL và invalidation atomicity cụ thể.

### 14.3. Đừng cache SecurityContext của request

Cache **token metadata bất biến** thay vì lưu toàn bộ `SecurityContext`, `HttpServletRequest` hoặc mutable `Authentication` gắn request. Cùng token ở hai routes/objects khác nhau vẫn cần scope, tenant, object authorization; dùng object request cũ có thể gây cross-thread hoặc cross-tenant identity leakage.

### 14.4. Exception semantics

- Token thật sự inactive/invalid → authentication denied, thường 401 `invalid_token`.
- Token active, scope thiếu → 403 `insufficient_scope` theo Bearer policy.
- AS caller HTTP 401, 429/5xx/timeout → **unverifiable**, fail closed, có thể 503 theo custom mapping.
- **Ném custom RuntimeException không tự bảo đảm Spring trả 503**; test filter/entry point thật.

### 14.5. Servlet khác Reactive

Servlet dùng `OpaqueTokenIntrospector`; WebFlux dùng `ReactiveOpaqueTokenIntrospector`. Reactor non-blocking HTTP/cancel/virtual time cần test riêng; không chạy blocking HTTP client trên event loop và không dùng Servlet ThreadLocal để truyền tenant context trong reactive pipeline.

## 15. Thiết kế test seams: Clock, AS stub và cache adapter

### 15.1. Những dependency phải kiểm soát được

Một cache khó kiểm thử nếu implementation tự gọi `Instant.now()`, tự tạo HTTP client đến AS thật, tự truy cập Redis production hoặc dùng static singleton principal. Tách tối thiểu:

| Dependency | Test double | Đo được |
|---|---|---|
| Clock hoặc monotonic ticker | MutableClock / FakeTicker | TTL, exp, equality boundaries. |
| Delegate introspector | Mock `OpaqueTokenIntrospector` | Call counts, positive/negative/outage. |
| RFC 7662 HTTP | WireMock/MockWebServer hoặc AS stub | Basic caller credential, form fields, status/schema, timeout. |
| Cache store | Test in-memory, Redis test instance | Eviction, TTL, serialization, failures. |
| Revocation event consumer | Trusted fake event publisher | Invalidation, duplicate/reorder/loss. |
| Tenant/issuer registry | Immutable test config | Namespace/isolation và URL allowlist. |
| Authorization service | Fake membership/object policy | Không dùng metadata cache làm route allow. |
| Metrics sink | In-memory meter/spy | Hit/miss, errors, age mà không lộ token. |

**Không dùng một mock duy nhất** để tuyên bố cả network, Spring filters, cache policy, Redis TTL, revocation và concurrency đều đã được kiểm thử.

### 15.2. Một MutableClock thực sự điều khiển được trong JUnit

Ví dụ Java 17 test helper:

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

public final class MutableClock extends Clock {
    private final AtomicReference<Instant> current;
    private final ZoneId zone;

    public MutableClock(Instant start) {
        this(new AtomicReference<>(Objects.requireNonNull(start)),
             ZoneOffset.UTC);
    }

    private MutableClock(
            AtomicReference<Instant> current, ZoneId zone) {
        this.current = current;
        this.zone = zone;
    }

    public void advance(Duration amount) {
        current.updateAndGet(value -> value.plus(amount));
    }

    @Override
    public ZoneId getZone() {
        return zone;
    }

    @Override
    public Clock withZone(ZoneId newZone) {
        return new MutableClock(current, newZone);
    }

    @Override
    public Instant instant() {
        return current.get();
    }
}
~~~

Đây là **test helper có thể tự định nghĩa**. Trong production, nếu cache vendor dùng nano-time/monotonic ticker, cần inject **chính timer của cache vendor**, không chỉ `Clock` của application.

### 15.3. JUnit/Mockito: xác minh cache hit không gọi delegate

Bản minh họa dưới đây dùng `CachingOpaqueTokenIntrospector` và `InMemoryCacheStore` là **các lớp ứng dụng cần tự hiện thực**, vì vậy không phải đoạn code copy/paste chạy ngay nếu dự án chưa có hai lớp đó.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class IntrospectionCacheUnitTest {

    @Test
    void secondRequestHitsCacheWithoutCallingAsAgain() {
        Instant start = Instant.parse("2030-01-01T00:00:00Z");
        MutableClock clock = new MutableClock(start);

        OpaqueTokenIntrospector delegate =
                mock(OpaqueTokenIntrospector.class);

        OAuth2AuthenticatedPrincipal active =
                new DefaultOAuth2AuthenticatedPrincipal(
                    "user-42",
                    Map.of(
                        "sub", "user-42",
                        "aud", List.of("orders-api"),
                        "scope", "orders:read",
                        "exp", start.plusSeconds(120).getEpochSecond()),
                    List.of(new SimpleGrantedAuthority(
                        "SCOPE_orders:read")));

        when(delegate.introspect("test-token-o"))
                .thenReturn(active);

        // These are project-specific components, not Spring APIs.
        var cache = new CachingOpaqueTokenIntrospector(
            delegate,
            new InMemoryCacheStore(),
            clock,
            Duration.ofSeconds(20),
            TestTrustedContext.ordersIssuerAndCaller());

        cache.introspect("test-token-o");
        clock.advance(Duration.ofSeconds(1));
        cache.introspect("test-token-o");

        verify(delegate, times(1)).introspect("test-token-o");
    }
}
~~~

**Caveat:** Nếu cache implementation uses a different time source, một `clock.advance(...)` ở test trên chưa tác động TTL. Cần xác minh dependency injection/caching adapter. Class `TestTrustedContext` cũng là fixture ứng dụng phải định nghĩa.

### 15.4. JUnit test expiration tại đúng biên

Ý tưởng unit test:

~~~java
// Pseudocode using the same test setup:
cache.introspect("test-token-o"); // T0 => AS call #1

clock.advance(Duration.ofSeconds(19));
cache.introspect("test-token-o"); // HIT => still call #1

clock.advance(Duration.ofSeconds(1));
cache.introspect("test-token-o"); // T0+20s => call #2

verify(delegate, times(2)).introspect("test-token-o");
~~~

Nếu implementation dùng `now > expiresAt` thay vì `now >= expiresAt`, test ở đúng T0+20s sẽ phát hiện extra hit.

### 15.5. Unit tests khi principal thiếu attributes

Tạo principal/AS metadata không có `exp`, có `aud` sai, scope rỗng, `sub` thiếu hoặc field sai kiểu. Xác nhận:

- Implementation **không thêm default roles/scopes**.
- Missing exp được xử lý theo AS profile contract.
- Audience/tenant validation vẫn chạy khi cache hit.
- Không xuất raw token/claims trong exception logs.
- Map/list attributes được snapshot/immutable hoặc deep-copied phù hợp khi cache nếu upstream có mutable container.
- Không để thread A sửa authorities của cached principal được thread B dùng.

### 15.6. Test tránh lỗi time-of-check/time-of-use

Một request có thể được kiểm tra cache ở T0+19.999s, nhưng business action commit tại T0+20.1s sau khi TTL hết. TTL là thời gian **bằng chứng auth được xem là fresh tại kiểm tra**, không phải transaction authorization tự động.

Với tác vụ nhạy cảm, có thể cần reauthorization tại commit/transaction boundary. Test policy **theo action**, không hứa mọi request đang chạy tự bị hủy ngay khi token TTL hoặc revoke xảy ra.

## 16. HTTP integration: AS stub và RFC 7662 responses

### 16.1. Vì sao mock delegate chưa đủ?

Khi mock `OpaqueTokenIntrospector`, test chưa chứng minh:

- HTTP POST đúng introspection URI.
- `Content-Type: application/x-www-form-urlencoded` và field `token` đúng.
- RS caller Basic/mTLS/private_key_jwt credential hợp lệ.
- AS response `active:false` được parse chính xác.
- HTTP 401 caller khác Bearer invalid_token.
- HTTP 429/5xx/timeout được phân loại đúng.
- TLS, redirects, schema, connection pool deadline có giới hạn.

Cần **HTTP stub** chạy ở endpoint test để kiểm wiring.

### 16.2. AS stub cần các response mẫu

**Active token:**

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "aud": ["orders-api"],
  "scope": "orders:read",
  "sub": "user-test",
  "exp": 1893492600
}
~~~

**Inactive token:**

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
~~~

**Caller credential sai:**

~~~http
HTTP/1.1 401 Unauthorized
Content-Type: application/json

{"error":"invalid_client"}
~~~

**AS outage:**

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json

{"error":"temporarily_unavailable"}
~~~

`exp` trong test nên được sinh bằng **Clock fixture** hoặc thời gian tương đối, không hardcode một timestamp đã hết hạn tại ngày chạy test. Không dùng token/credentials thật.

### 16.3. Expected HTTP calls: positive cache

~~~text
Given:  Active token O, positive TTL=20s.
When:   Send request O at T0; again at T0+5s.
Then:   AS stub receives exactly ONE POST introspection.
        Both requests still run route/object authorization.
When:   Advance clock to T0+20s, send O again.
Then:   AS stub receives the SECOND POST.
~~~

Nếu AS calls vẫn bằng 2 trước TTL, có thể cache key context không ổn định, TTL tính sai hoặc cache chưa được wiring. Nếu AS calls vẫn bằng 1 sau TTL, có thể stale cache bug.

### 16.4. Expected HTTP calls: negative cache

~~~text
Given:  AS returns HTTP 200 active=false for Token X.
When:   Send X twice inside approved negative TTL.
Then:   Both are denied; AS calls according to negative caching policy.
When:   Negative TTL expires, AS state changes to active=true.
Then:   RS revalidates (not permanently globally denied).
~~~

### 16.5. Test AS 401 caller

~~~text
Given:  Cache miss, AS rejects RS caller Basic secret with HTTP 401.
When:   Request with syntactically valid Bearer Token O.
Then:   RS creates no authenticated principal.
        No cache entry active:false is stored.
        AS caller error is recorded as dependency/config failure.
When:   Caller secret fixed and AS returns active=true.
Then:   New request can introspect and be assessed normally.
~~~

Đừng assert `invalid_token` với lỗi AS caller HTTP 401 nếu API contract phân biệt dependency outage.

### 16.6. Test timeout thật và deadline

Một HTTP stub cố tình trì hoãn response lâu hơn configured timeout:

- Capture elapsed client-visible latency.
- Count AS calls/retry attempts.
- Ensure no principal/route domain action when unknown.
- Ensure connection/threads/futures are released.
- Ensure no cached positive/negative token outcome from timeout.
- After AS recovery, verify new introspection is possible.
- For HTTP 429, respect retry budget/Retry-After when applicable; do not overload AS.

### 16.7. Tách introspection cache và HTTP caching

AS HTTP endpoint có thể trả `Cache-Control: no-store`. RS application vẫn có thể tự quản lý một **cache in-memory metadata** theo policy bảo mật riêng; HTTP response cache của proxy không được tự trộn token introspection responses giữa callers.

Test:

- No public/shared CDN cache lưu introspection response.
- HTTP client/proxy không log body `token=...`.
- Credentialed POST không bị một intermediate proxy reuse response của caller khác.
- Nếu AS/proxy directives hoặc contract cấm caching hoàn toàn, tôn trọng chúng.
- Cache design review xác định rõ **ở tầng nào** cache tồn tại và ai được quyền đọc.

## 17. Spring Security filter integration: vẫn phải kiểm tra authorization

### 17.1. Test gửi Bearer header thật

Một test kiểu MockMvc:

~~~java
mvc.perform(get("/api/orders/123")
        .header("Authorization", "Bearer test-token-o"))
   .andExpect(status().isOk());
~~~

Chỉ assert 200 khi AS stub, scope, audience và domain ownership fixtures đã được thiết lập. Test phải đảm bảo **chính OpaqueTokenIntrospector được Resource Server filter chain dùng** là decorator có cache.

### 17.2. Kiểm tra scope sau cache hit

~~~text
AS returns active=true, aud=orders-api, scope=orders:read

Request #1: GET /api/orders/123
  -> introspection miss, may return 200 if object authorized

Request #2: POST /api/orders/123/cancel
  -> introspection cache HIT
  -> 403 insufficient_scope
  -> no order cancellation service call
~~~

Test này bắt lỗi cache “authenticated once → allow all routes”.

### 17.3. Kiểm tra audience sau cache hit

Token P active với aud=payments-api, scope=orders:read (cố tình conflict). Gửi tới orders-api hai lần, assert **cả hai denied**, không có cached allow. Đừng để một lần sai audience được xử lý đúng nhưng lần sau cache hit bỏ check.

### 17.4. Kiểm tra tenant/object sau cache hit

~~~text
Token A: tenant_id=tenant-a, scope=orders:read
Request #1: /t/tenant-a/orders/1 -> authorized object
Request #2: /t/tenant-b/orders/1 -> must deny
Request #3: /t/tenant-a/orders/2 (owned by other user) -> deny
~~~

Nếu cache key chỉ theo subject hoặc authentication state, dễ bị cross-tenant/IDOR. Test response không tiết lộ object existence qua error details.

### 17.5. MockMvc `opaqueToken()` helper không test cache

~~~java
mvc.perform(get("/api/orders/123")
        .with(opaqueToken().authorities(
            new SimpleGrantedAuthority("SCOPE_orders:read"))));
~~~

Helper này có thể **đưa Authentication giả trực tiếp**, bỏ qua Bearer extraction và AS HTTP introspection. Nó hữu ích cho route authorization tests nhưng **không chứng minh cache hit/miss/TTL/AS caller/timeout**.

Hãy giữ hai test suites độc lập:

1. **Mock principal tests:** rule scope/object có đúng không?
2. **Bearer HTTP + AS stub tests:** filter/introspector/cache có hoạt động thật không?

### 17.6. No Bearer token không có cache lookup hợp lệ

~~~http
GET /api/orders/123 HTTP/1.1
Host: orders.example.test
~~~

Protected Bearer-only route cần 401 Bearer challenge; **không gọi AS và không dùng “token gần nhất” trong cache**. Test reset/request isolation trên reused Servlet threads và HTTP connections để bảo đảm không có cached principal cross-request.


## 18. Load testing: đo hiệu năng cùng security invariants

### 18.1. Hit ratio là chỉ số hỗ trợ, không phải tiêu chí duy nhất

~~~text
hit_ratio = cache_hits / (cache_hits + cache_misses)
as_calls_per_request = total_introspection_calls / protected_requests
~~~

Một hit ratio 99% có thể cho throughput tốt nhưng **không an toàn** nếu token revoked vẫn được chấp nhận lâu hơn policy. Vì vậy mỗi performance run phải theo dõi cả:

- Tỷ lệ request unauthorized bị cho qua (**security failures**, mục tiêu 0 trong test).
- Revocation propagation p95/p99/worst case.
- Max cache metadata age/TTL compliance.
- Cache hit/miss per **approved context**, không theo token label.
- AS request rate/caller 401/429/5xx, timeout, retry amplification.
- RS p50/p95/p99 latency, threads, connection pools, queues.
- Distributed cache memory, eviction, hit ratio theo outcome active/inactive.
- Single-flight coalesces, active in-flight tasks, cancellations.
- AS recovery time và burst sau circuit half-open.

### 18.2. Kịch bản tải RPS có kiểm soát

Ví dụ giả định:

~~~text
600 protected requests/second
1,000 distinct active tokens
Positive TTL 20s
AS p95 response latency 100ms
10% requests target privileged endpoints requiring fresh validation
~~~

Không thể suy AS traffic chỉ từ RPS và TTL: **phân bố token reuse**, route policy, cache size, negative rates, concurrency và privileged fresh-check tỷ lệ quyết định tải.

Load test phải ghi **token cardinality**, request mix và chính sách cache. Dùng generated token fixtures / test AS, không dùng production traffic chứa raw user tokens ngoài môi trường được phê duyệt.

### 18.3. Cách tính retry amplification

Nếu RS có một retry bổ sung cho transient AS errors:

~~~text
1 API request with cold token:
    attempt #1 -> 503
    attempt #2 -> 503
Total AS calls = 2
~~~

Nếu Gateway, RS, HTTP client đều retry độc lập, số attempts có thể nhân nhau. Test hệ thống liên tầng để bảo đảm **một retry owner hoặc shared budget**, overall deadline hữu hạn; positive cache không được “chữa” lỗi bằng cách accept token chưa từng được xác minh.

### 18.4. Test attack với high-cardinality random tokens

Attacker gửi 20,000 random Bearer strings, tất cả AS trả active:false:

- Negative cache không được tạo memory unbounded.
- AS throttling và request rate limiting không tạo global outage.
- Circuit breaker không xem active:false là AS technical failure.
- Một token invalid không được giữ lock cho mọi tokens khác.
- Metrics labels không dùng raw tokens hoặc HMAC fingerprints.
- CPU HMAC/JSON parser/timeouts bounded.
- Cache eviction không chuyển invalid thành valid.

### 18.5. Cache warmup khi deploy

Khi rolling deploy 20 RS pods, L1 caches mới cold. Kịch bản cần test:

1. Pod mới nhận traffic theo canary/ramp.
2. AS load tăng có kiểm soát, không 20× ngay tức thì.
3. Hạ tầng Redis L2 (nếu có) được kiểm tra TTL/namespace.
4. Breaker/bulkhead không làm toàn hệ thống lock.
5. New pods không bypass validation để đạt SLO.
6. Cache entries cũ của deploy V1 không được dùng theo policy V2 sai.

### 18.6. Cache metrics nên có low-cardinality labels

Ví dụ event có thể ghi:

~~~json
{
  "component": "opaque_introspection_cache",
  "resource_server": "orders-api",
  "as_cluster": "auth-production",
  "outcome": "miss",
  "introspection_result_class": "active",
  "latency_bucket": "50-100ms",
  "cache_age_bucket": "0-5s",
  "policy_version": "v3"
}
~~~

Không đưa token, subject, email, RS Basic secret, raw `tenant_id` nhạy cảm hay full AS response vào metrics. Nếu cần tracking incident dùng correlation IDs/secure audit log với retention/ACL, không dùng token làm correlation key.

## 19. Chaos/fault-injection: phá dependency nhưng không phá authorization

### 19.1. Ma trận sự cố

| Fault injection | Đường kiểm thử | Kết quả an toàn |
|---|---|---|
| AS read timeout | Cold cache miss | Không cấp quyền; deadline bounded. |
| AS 503 | Positive cache fresh | Có thể tiếp tục đúng policy, vẫn kiểm aud/scope/object. |
| AS 503 | Cache expired | Fail closed, không stale-if-error mặc định. |
| AS caller 401 | Cache miss | Phân loại caller auth error, không active:false. |
| AS HTTP 200 malformed | Cache miss | Không cache positive/negative. |
| Redis unavailable | L1 fresh | Chỉ dùng entry còn hạn theo policy. |
| Redis unavailable | L1 miss | AS call bounded hoặc fail closed. |
| Event bus partition | Revoke event delay | TTL/revocation SLO kiểm soát worst case. |
| AS replica stale | AS failover | Đo revoke consistency, không trust issuer khác. |
| Pod killed mid-request | Single-flight/locks | Cleanup/retry bounded, không stale principal reuse. |
| Clock rollback | TTL/exp checks | Monotonic TTL, không hồi sinh expired entry. |
| DB membership service unavailable | Domain authorization | Không suy cached token active là quyền tenant hiện hành. |

### 19.2. Không dùng chaos để thay logic tests

Một chaos test tổng thể trả 503 đúng lúc outage chưa chứng minh:

- Active:false không bị cache thành lỗi.
- Cache TTL equality boundary đúng.
- Cache key tách issuer/tenant/caller.
- Revoke event race không tái tạo positive stale.
- DPoP/mTLS proof vẫn được kiểm mỗi request.
- Wrong audience token chưa từng được chấp nhận.

Do đó test pyramid gồm **unit deterministic**, **HTTP integration**, **Spring filter/domain integration**, **concurrency/distributed**, **chaos staging**. Mỗi tầng có trách nhiệm riêng.

### 19.3. Không gây gián đoạn production để chứng minh cache

Chạy controlled faults trên test/staging environment với generated tokens. Nếu tổ chức có production game day, phải có owner/change control và safety safeguards; không chủ động revoke production user tokens hoặc làm AS không sẵn sàng ngoài phê duyệt vận hành.

### 19.4. AS dependency budget và fail closed

Khi cache miss, một RS có thể gọi AS với:

~~~text
connect timeout <= configured budget
read timeout <= configured budget
overall deadline = bounded API auth budget
retry count = bounded and classification-aware
circuit/bulkhead = bounded
~~~

Số cụ thể phải lấy từ SLO/load profile, không mặc định “3 retries × 3 seconds”. Nếu budget hết, **không** tạo principal từ unauthenticated request; error translation có thể dùng 503 theo API contract.

### 19.5. Recovery testing

1. AS outage kéo dài hơn cache TTL.
2. RS requests cold/expired fail closed.
3. AS service phục hồi, breaker half-open probe limited.
4. Cache entries mới chỉ được tạo từ valid introspection responses.
5. No stampede khi hàng nghìn requests cùng resume.
6. Previously inactive tokens vẫn bị từ chối.
7. Wrong audience/tenant/scope được check sau cache hit.
8. Metrics/lats trở về SLO; không có credentials trong logs.

## 20. Case study A: thu hồi token khi cache còn 30 giây

### 20.1. Bối cảnh

Một `orders-api` cache successful introspection trong 30 giây để giảm AS load. Token O có:

~~~text
aud = orders-api
scope = orders:read
exp = T0 + 600 seconds
Cache entry lifetime = 30 seconds
~~~

User logout hoặc AS revoke token tại T0+5s.

### 20.2. Timeline

~~~text
10:00:00   Request #1 Token O, AS active=true, RS caches to 10:00:30.
10:00:05   AS revoke commits.
10:00:06   Request #2 Token O, RS cache hit.
10:00:30   Cache expired; request #3 introspects.
10:00:30   AS active=false, RS returns invalid_token denial.
~~~

### 20.3. Một lỗi nghiêm trọng

Developer triển khai sliding TTL: mỗi cache hit thêm 30s. Nếu user gọi API mỗi 10s, cache active có thể sống tới hết exp (hoặc lâu hơn nếu quên exp), khiến logout/revoke lag lớn.

Test phải đo cả **fixed expiresAt** và **end-to-end revocation SLO**. Nếu sản phẩm yêu cầu logout dừng ngay, cần event invalidation/short TTL/fresh validation policy thích hợp.

### 20.4. Tiêu chí kiểm thử

- Có đúng 1 AS call cho Token O trong 30s nếu no fresh-required route.
- Cache hit không gia hạn expiresAt.
- Sau mốc expiresAt, RS hỏi AS hoặc fail closed.
- Nếu AS trả active:false, token bị từ chối.
- Nếu event invalidation có, entry bị xóa/tombstone và race không repopulate.
- Không dùng HMAC/Redis key chung với payments-api.
- Order object authorization vẫn chạy trên mọi cache hit.
- Log không ghi raw Token O.

### 20.5. Bài học

**Caching không chỉ là tối ưu tốc độ: nó đặt cận trên cho độ trễ phát hiện revoke khi không có invalidation**. Test phải chứng minh tổ chức hiểu và chấp nhận cận trên đó.

## 21. Case study B: AS outage bị cache thành inactive và refresh storm

### 21.1. Bối cảnh

RS có custom wrapper bắt mọi exception khi introspect:

~~~java
// ANTIPATTERN: gộp lỗi dependency với token inactive.
try {
    return delegate.introspect(token);
} catch (Exception error) {
    negativeCache.put(key, "inactive");
    throw new BadOpaqueTokenException("Token revoked");
}
~~~

Một lần AS HTTP 401 do RS caller secret rotate chưa đồng bộ khiến mọi token được cache negative 5 phút.

### 21.2. Hệ quả

- User tokens vẫn active nhưng API trả 401 invalid_token.
- Client SDK refresh/login nhiều lần vì hiểu token revoked.
- AS token issuance nhận tải dư trong lúc caller credential chưa sửa.
- Negative cache giữ denial sau khi secret đã được cập nhật.
- Monitoring đếm inactive tăng, trong khi nguyên nhân thật là caller auth failure.

### 21.3. Sửa thiết kế

Phân loại:

~~~text
RFC 7662 HTTP 200, active=false  -> Valid inactive, optional negative cache.
RFC 7662 HTTP 200, active=true   -> Valid active, bounded positive cache.
AS HTTP 401/403 caller           -> Caller authentication/config error.
AS HTTP 429/5xx                  -> Technical dependency error.
DNS/TLS/timeout                  -> Technical dependency error.
Malformed JSON / active type     -> Contract error.
~~~

Chỉ negative-cache active:false hợp lệ. Với dependency error, fail closed nhưng **không giả mạo token state**; HTTP response có thể 503 nếu error mapper của API được thiết kế đúng.

### 21.4. Test tái hiện

1. AS stub trả HTTP 401 `invalid_client`.
2. Gửi Token O, assert no principal/no negative entry.
3. Thay AS stub thành HTTP 200 active:true, giữ nguyên Token O.
4. Gửi lại, assert AS được gọi và token có thể qua policy.
5. Với `active:false` hợp lệ, assert negative TTL đúng.
6. Kiểm Client retry/refresh budget, không tạo storm.
7. Test RS caller secret rotation chỉ ở một pod, đo impact riêng.
8. Đo metrics `as_caller_auth_failure` khác `token_inactive`.

### 21.5. Bài học

**“Fail closed” không có nghĩa “mọi lỗi đều là token invalid”.** Cache giữ sai phân loại lỗi có thể kéo dài outage sau khi AS đã phục hồi.

## 22. Case study C: cache multi-tenant dùng sai namespace

### 22.1. Bối cảnh

Shared AS phục vụ tenant-a và tenant-b, cùng `orders-api`. User-42 có role:

~~~text
tenant-a: ORDER_ADMIN
tenant-b: ORDER_VIEWER
~~~

RS dùng một global cache theo `sub=user-42` với value `role=ORDER_ADMIN` sau request tenant-a.

### 22.2. Đường tấn công

~~~text
Request A: Token A, tenant-a, ADMIN -> cache allow for user-42
Request B: Token B, tenant-b, VIEWER -> cache hit "user-42 ADMIN"
BUG:       Request B can perform tenant-b admin action
~~~

Đây là **authorization cache contamination**, không chỉ introspection cache bug. Token B có thể vẫn hoàn toàn active/đúng tenant, nhưng **role từ tenant khác** không được phép dùng.

### 22.3. Bảo vệ và test

- Introspection metadata keyed token + issuer/RS caller/tenant context.
- Membership/role cache keyed **subject + tenant + policy version**.
- Object permission cache keyed subject/tenant/object/action/policy version.
- RS kiểm tra audience/scope và tenant binding ở mỗi request.
- Test cùng subject ở hai tenants, hai tokens, roles khác nhau; chạy cả tuần tự và song song.
- Không dùng global static/ThreadLocal principal còn sót.
- Khi role tenant-a thay đổi, invalidation không xóa/lộ quyền tenant-b sai cách.
- Tenant offboarding khiến cached active token không được bypass tenant lifecycle policy.

### 22.4. Bài học

**Đúng token cache TTL chưa đủ nếu authorization cache key sai**. Một bài kiểm thử cache hoàn chỉnh phải kiểm ranh giới giữa token metadata, membership và domain object permission.


## 23. Ma trận kiểm thử cache opaque token từ unit tới chaos

**Quy ước:** Các mức thời gian, HTTP response và cache policy dưới đây là kỳ vọng **minh họa** để biến thành test cases. Mã lỗi cụ thể của Spring Security phụ thuộc cấu hình/phiên bản; luôn kiểm thử không cấp quyền sai, không rò dữ liệu và AS outcome classification.

### 23.1. Positive cache và thời gian

| ID | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| **CP01** | Token active, cache lạnh. | AS gọi 1 lần, lưu metadata trong approved TTL. |
| **CP02** | Cùng token/context gọi lần hai trong TTL. | Cache hit; AS call count không tăng. |
| **CP03** | Cache hit nhưng route khác thiếu scope. | 403 insufficient_scope, không bypass. |
| **CP04** | Cache hit nhưng object khác owner/tenant. | Domain deny 403/404; không leak. |
| **CP05** | Cache hit ngay trước TTL boundary. | Hit nếu entry còn thời gian. |
| **CP06** | **now == expiresAt**. | Expired, không hit. |
| **CP07** | now vượt TTL. | Introspect lại hoặc fail closed nếu AS down. |
| **CP08** | Cache hit nhiều lần liên tiếp. | Không tự reset fixed expiresAt. |
| **CP09** | Approved TTL=0. | Không positive cache reuse. |
| **CP10** | TTL config âm/overflow. | Reject/clamp theo documented safe policy. |
| **CP11** | Cache bị eviction trước TTL. | Revalidate; không tự cấp quyền. |
| **CP12** | Cache library ticker khác application Clock. | Test tương tác đúng nguồn thời gian. |
| **CP13** | RS wall clock nhảy lùi. | Không hồi sinh expired entry. |
| **CP14** | Timezone thay đổi. | Không đổi absolute TTL/exp behavior. |
| **CP15** | Token exp=T0+12s, TTL=30s. | Cache expiry không vượt T0+12s. |
| **CP16** | now==token exp. | Reject expired token. |
| **CP17** | AS active:true nhưng exp đã quá. | Reject theo temporal contract. |
| **CP18** | Response AS tới sau token exp. | Không cache positive entry. |
| **CP19** | Missing exp khi strict profile đòi exp. | Contract deny, no positive cache. |
| **CP20** | Missing exp khi AS-managed profile cho phép. | TTL hữu hạn đã duyệt; không vô hạn. |
| **CP21** | exp là String/NaN/out-of-range. | Không unsafe coercion, reject malformed contract. |
| **CP22** | Exp dùng Unix seconds nhưng code hiểu milliseconds. | Test bắt conversion bug. |
| **CP23** | Nbf tương lai. | Không cấp quyền trước nbf theo policy. |
| **CP24** | Iat mới nhưng token revoked. | Không suy iat là bằng chứng active. |

### 23.2. Negative cache và error classification

| ID | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| **CN25** | AS HTTP 200, Boolean active:false. | Optional negative cache với TTL riêng. |
| **CN26** | Active:false trong negative TTL. | Deny, AS call count theo policy. |
| **CN27** | Đúng mốc negative TTL hết. | Re-introspect hoặc deny theo fresh policy, không giữ stale. |
| **CN28** | Token chuyển active:true sau negative TTL. | Revalidation phát hiện, không deny vô hạn. |
| **CN29** | AS HTTP 200 active:"false" String. | Invalid schema; không negative-cache. |
| **CN30** | AS HTTP 200 thiếu active. | Invalid schema; không positive/negative-cache. |
| **CN31** | AS HTTP 200 HTML/login page. | Reject wrong endpoint/schema. |
| **CN32** | AS HTTP 401 caller invalid_client. | Fail closed; **không** negative-cache token. |
| **CN33** | AS HTTP 403 caller unauthorized. | Fail closed, không gán inactive. |
| **CN34** | AS HTTP 429. | Rate-limit classification, bounded retry, no token-state cache. |
| **CN35** | AS HTTP 500/502/503/504. | Technical error, no token-state cache. |
| **CN36** | DNS/TLS/connect/read timeout. | Unverifiable, fail closed, no token-state cache. |
| **CN37** | Negative cache caller A được truy cập bởi caller B. | Không reuse cross-caller. |
| **CN38** | Active:false bị tính breaker error. | Regression test phát hiện classifier sai. |
| **CN39** | Cache technical errors 5 phút như inactive. | Regression test phát hiện outage amplification. |
| **CN40** | AS phục hồi sau caller secret rotation. | Có thể introspect lại, không bị sticky cached error. |

### 23.3. Trust boundaries và authorization

| ID | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| **CK41** | Cùng opaque bytes ở issuer A/B. | Không reuse cross-issuer. |
| **CK42** | Cùng token với orders-rs/payments-rs callers. | Không reuse metadata khi policy caller khác. |
| **CK43** | Token aud=payments-api gửi orders-api. | Reject dù cached active. |
| **CK44** | Token tenant-a gửi route tenant-b. | Reject dù cached active. |
| **CK45** | Token scope=orders:read dùng route cancel. | Scope deny dù cache hit. |
| **CK46** | Token tenant đúng, object thuộc tenant khác. | Domain/RLS deny. |
| **CK47** | Same subject, role ADMIN tenant-a, VIEWER tenant-b. | Không reuse admin role. |
| **CK48** | Policy version đổi giữa hits. | New policy được áp dụng hoặc invalidate. |
| **CK49** | Token type refresh đưa tới Resource Server. | Không coi là access token active. |
| **CK50** | Sender-constrained token thiếu DPoP proof. | Deny; không dùng cached binding để bỏ proof. |
| **CK51** | mTLS-bound token dùng cert khác. | Deny binding. |
| **CK52** | Cache key chỉ theo subject, không token. | Regression test phát hiện contamination. |
| **CK53** | Empty/malformed Bearer header. | Không đọc last token cache hay tạo principal. |
| **CK54** | Opaque token bytes bị lowercase/trim. | Không biến đổi token identity. |
| **CK55** | HMAC key rotate. | Key/version behavior an toàn, old stale entry không revive. |
| **CK56** | Logs/metrics chứa raw token hoặc secret. | Redaction test FAIL nếu phơi nhiễm. |

### 23.4. Revoke, invalidate và race

| ID | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| **CR57** | AS revoke trong positive TTL, không event. | Đo lag không vượt approved SLO. |
| **CR58** | Revoke event tới mọi RS pods. | Cache entries bị invalidate đúng namespace. |
| **CR59** | Event tới một pod trễ. | Worst-case lag đo được. |
| **CR60** | Duplicate revoke event. | Idempotent, không crash/revive entry. |
| **CR61** | Out-of-order revoke events. | Version/generation không đảo trạng thái sai. |
| **CR62** | Forged revoke event. | Reject event provenance hoặc fail safe. |
| **CR63** | Event bus mất message. | TTL hữu hạn vẫn bảo vệ upper bound. |
| **CR64** | Introspection active response tới sau revoke event. | Không repopulate stale positive entry. |
| **CR65** | Race giữa generation check và cache put. | CAS/atomic fence bảo vệ. |
| **CR66** | Token family/grant revoked nhưng exchanged descendant. | Tuân AS lineage policy, không suy tự invalidate. |
| **CR67** | Membership revoked nhưng token cache active. | Membership freshness policy vẫn deny trong SLO. |
| **CR68** | Tenant offboarded nhưng cache active. | Tenant lifecycle deny. |

### 23.5. Concurrency, distributed cache và recovery

| ID | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| **CC69** | 100 requests cùng token, cold cache. | Single-flight theo policy, AS calls bounded. |
| **CC70** | 100 requests cùng token active:false. | No principal, no breaker technical-error count. |
| **CC71** | 100 requests cùng token khi AS timeout. | No sticky cached error, bounded retry/deadline. |
| **CC72** | Same raw token, 2 callers/issuers. | Không coalesce tasks cross-context. |
| **CC73** | Leader cancel khi followers chờ. | Cleanup và consistency đúng. |
| **CC74** | Revoke trong in-flight single-flight. | No stale cache repopulation. |
| **CC75** | 10k entries hết TTL cùng lúc. | Bounded stampede/AS load. |
| **CC76** | L2 entry còn 5s, promote sang L1. | L1 không reset TTL thành full 30s. |
| **CC77** | Redis down nhưng L1 còn TTL. | Có thể dùng fresh entry theo policy. |
| **CC78** | Redis down và L1 miss. | AS bounded call hoặc fail closed. |
| **CC79** | AS down và positive cache expired. | Fail closed, không stale-if-error. |
| **CC80** | AS region failover với replica revoke lag. | Revocation propagation worst-case đo được. |
| **CC81** | Rolling deploy V1/V2 cache schema khác. | Versioned decode/invalidate, không cấp quyền từ schema sai. |
| **CC82** | Cache max-size/eviction dưới token flood. | Memory bounded, no privilege change. |
| **CC83** | Cache entry metadata bị sửa từ bên ngoài. | Reject tampered/untrusted value; no principal. |
| **CC84** | AS hồi phục sau outage. | Bounded half-open probes, no recovery stampede. |

### 23.6. HTTP/Spring Security end-to-end

| ID | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| **CE85** | No Authorization trên protected route. | 401 Bearer challenge; zero cache/AS token lookup. |
| **CE86** | Bearer active Token O, cache miss. | AS stub nhận POST form và RS credential đúng. |
| **CE87** | Bearer Token O, cache hit. | AS stub call count không tăng. |
| **CE88** | Bearer Token O, route thiếu scope. | 403 theo scope policy dù cache hit. |
| **CE89** | AS caller Basic secret sai. | Dependency error; không biến thành invalid_token. |
| **CE90** | AS HTTP 200 active:false. | 401 invalid_token, không caller-error. |
| **CE91** | AS unavailable, cache miss. | Fail closed; HTTP dependency mapping theo contract. |
| **CE92** | Spring MockMvc opaqueToken() pass nhưng cache bean chưa wired. | HTTP Bearer + AS stub test phải phát hiện. |
| **CE93** | Gateway cache token O nhưng backend dùng token P. | Không parser/identity confusion; đúng trust contract. |
| **CE94** | Public health route không Bearer. | Public route hoạt động đúng; protected API không fail open. |
| **CE95** | L1 cache hit nhưng current order permission bị revoke. | Object-domain authorization deny. |
| **CE96** | AS redirect sang untrusted host. | Không gửi raw token/RS caller secret; fail closed. |

### 23.7. Tiêu chí nghiệm thu tổng quát

Một test suite chỉ có thể được xem là đạt khi:

- **Không có credential nào được cấp quyền ngoài issuer/audience/scope/tenant/expiry/sender/object policy**.
- Cache hit/miss và AS call count được đo chính xác ở các thời điểm biên.
- Technical errors không bị biến thành positive hoặc negative token outcomes.
- Revocation lag đo được, có owner và nằm trong approved SLO.
- Concurrent races không tái tạo stale positive cache sau invalidation.
- Cross-caller/issuer/tenant/RS contamination bằng **0** trong test.
- AS outage/Redis outage không dẫn đến fail-open.
- Metrics/logs không làm lộ Bearer, caller secrets hoặc PII không cần thiết.
- Quy trình CI chạy các lớp test có thể tái lập, không chỉ dựa vào ngủ thật/chờ sự cố ngẫu nhiên.


## 24. Runbook: khi cache introspection gây lỗi bảo mật hoặc availability

### 24.1. Phân loại triệu chứng

| Triệu chứng | Nguyên nhân có thể | Ưu tiên điều tra |
|---|---|---|
| Token revoked vẫn gọi API thành công | TTL quá dài, sliding expiry, AS replica lag, event invalidation mất. | Đo entry age/exp và revoke→reject timeline. |
| Token expired vẫn có principal | Không cap TTL theo exp, seconds/ms bug, clock rollback. | Fake clock/temporal tests và code cache put. |
| Scope thiếu nhưng POST thành công sau GET cache hit | Cached global authenticated/allow decision. | Route policy sau cache; cached authorities. |
| Token tenant-a được dùng tại tenant-b | Cache key thiếu tenant, shared role cache theo subject, route validator sai. | Cache namespace/tenant binding/DB RLS. |
| AS caller 401 nhưng Clients nhận invalid_token | Technical error bị negative-cache hoặc exception mapper sai. | Outcome classifier/RS secret rotation. |
| AS outage xong hồi phục nhưng token vẫn bị deny | Cached AS failure/negative TTL quá dài. | Negative cache entries/caller-specific namespace. |
| Mỗi request đều gọi AS dù cache bật | Key encoding không ổn định, TTL=0, key version drift hoặc bean chưa wired. | Cache hit metrics/call counts/RS filter wiring. |
| AS load tăng đột biến sau deploy | L1 cold caches, mass expiry, missing coalescing. | Cache population/single-flight/AS capacity. |
| HTTP threads bị đầy khi AS slow | Timeout/retry/pool/bulkhead không bounded. | Connection pool, deadlines và queue metrics. |
| Redis đã invalidate nhưng một pod vẫn nhận token | L1 stale, event lỡ, TTL reset, race repopulation. | Pod-specific cache age/event offset/generation. |
| Cache memory tăng theo random invalid tokens | Negative cache unbounded, high-cardinality keys. | Capacity limits/eviction/rate limit. |
| Logs chứa Bearer token hoặc caller secret | HTTP debug/cache tracing, Redis key logging. | Security incident/rotation/redaction. |

### 24.2. Quy trình 16 bước

1. **Khoanh vùng ảnh hưởng:** RS/service, API route/action, tenant, issuer/AS cluster, region, thời điểm và release.
2. **Xác định loại cache:** positive/negative introspection, membership, authorization decision, gateway, L1/L2.
3. **Không tự bật fail-open:** giữ Bearer validation, audience, scope, tenant/object policy ngay cả khi AS/Redis lỗi.
4. **Kiểm tra HTTP outcome từ AS:** `active:true/false` đúng Boolean hay caller 401, 429/5xx, timeout, malformed?
5. **Kiểm tra cache key namespace:** issuer, RS caller, tenant, resource, policy version và token type.
6. **Kiểm tra entry timestamps:** verifiedAt, expiresAt, approved TTL, exp, clock source.
7. **Kiểm tra negative entries:** có ai cache technical error thành inactive không?
8. **Kiểm tra revoke commit và propagation:** event logs (không có raw token), AS replicas, L1/L2 invalidation.
9. **Kiểm tra race:** AS response active đến sau revoke event, check/put có atomic fence không?
10. **Kiểm tra Spring wiring:** SecurityFilterChain có dùng đúng custom CachingOpaqueTokenIntrospector bean không?
11. **Kiểm tra domain policy:** scope/tenant/object decisions có chạy trên cache hit không?
12. **Kiểm tra AS traffic:** hit/miss/coalescing, retries, breaker/bulkhead, stampede sau TTL/deploy.
13. **Canary bằng test tokens:** active/false/wrong audience/missing scope/expired/AS outage.
14. **Nếu có credential leak:** chặn log/egress, đánh giá rotate/revoke và bản sao trong cache/backups.
15. **Khôi phục có kiểm soát:** invalidate affected namespaces/keys, kiểm tra AS HA consistency, rollout canary.
16. **Hậu kiểm:** security impact, detection lag SLO, regression tests, owners và thay đổi quy trình.

### 24.3. Khi cache nhận token đã revoke

Hành động ưu tiên:

- Nếu có dấu hiệu unauthorized data access hoặc token replay, xử lý theo security incident plan.
- Tạm **tắt cache** hoặc giảm TTL qua change control nếu AS capacity cho phép; không giả định disable cache vô hại ở tải lớn.
- Invalidate positive entry liên quan bằng key/fingerprint bảo mật, không paste raw token vào incident ticket.
- Kiểm tra pod/region nào còn entry, AS replica nào vẫn trả active.
- Nếu revoke event consumer lỗi, khôi phục event delivery/fencing và replay có kiểm soát.
- Kiểm tra cache key HMAC version; khi rotate key, entries cũ có thể còn trong L1/Redis.
- Đo từ revoke commit tới **last accept**, không chỉ thời điểm một pod đã deny.
- Thêm test tái hiện root cause (sliding TTL, TTL reset, race, namespace, replica lag).

### 24.4. Khi cache làm từ chối token hợp lệ

Nếu AS trả 401 caller hoặc 503 rồi wrapper cache negative:

1. Phân biệt **AS HTTP status** với `active:false` trong response.
2. Kiểm tra RS caller secret/cert/registration.
3. Loại bỏ false-negative cache entries bằng namespace/version có kiểm soát.
4. Bảo đảm technical error không bị ghi thành `inactive` nữa.
5. Test sau AS hồi phục, token hợp lệ được xác minh lại.
6. Kiểm Client refresh/login storm, giảm retry amplification.
7. Đừng chuyển exception thành `active:true` chỉ để khôi phục 200.

### 24.5. Khi Redis unavailable

- Nếu L1 cache còn fresh theo TTL/exp, có thể xử lý request theo policy.
- Nếu cache miss và AS available, gọi AS với bounded deadlines/capacity; cân nhắc AS overload.
- Nếu cả Redis và AS down, protected cache-miss requests phải fail closed.
- Không dùng stale entries từ backup/restore vượt expiresAt.
- Không đặt `permitAll` hoặc fixed default principal.
- Khôi phục Redis với clock/TTL integrity tests và versioned cache format.
- Gradual traffic recovery tránh stampede.

### 24.6. Khi phát hiện lộ raw opaque token trong cache/log

Opaque Bearer token bị lộ vẫn có thể bị replay tới đúng audience trong lifetime. Đánh giá:

- Những token/callers/tenants nào bị phơi nhiễm, thời điểm và retention.
- Access token còn active/exp bao lâu, AS có thể revoke không.
- RS introspection caller Basic/mTLS/private_key_jwt secrets có bị lộ cùng token không.
- Logs, APM, Redis snapshots, heap dumps, queues, exports và backups.
- Có sender-bound tokens (DPoP/mTLS) không và proof keys có bị lộ không.
- Cần rotate/revoke theo incident policy nào, ảnh hưởng revocation cache ra sao.
- Phạm vi replay: đúng issuer/audience/tenant, không mặc định token dùng được mọi API.
- Lưu evidence bằng correlation ID/secured access, không thêm raw token vào báo cáo.

## 25. Checklist thiết kế, triển khai và kiểm thử cache

### 25.1. Hợp đồng introspection

- [ ] AS và RS đã thống nhất introspection URI, auth method, metadata profile và lỗi.
- [ ] Cache chỉ dùng kết quả **đến từ trusted AS** qua TLS/issuer/caller đúng.
- [ ] `active` được kiểm tra đúng Boolean, không ép String.
- [ ] HTTP 200 `active:false` khác HTTP 401 caller/429/5xx/timeout.
- [ ] `aud`, `scope`, `iss`, `exp`, token type và tenant claims được xử lý theo contract.
- [ ] Không chấp nhận refresh token làm Bearer access token ở RS.
- [ ] Sender-bound token DPoP/mTLS có proof check mỗi request theo profile.
- [ ] No-Bearer request không gọi AS hoặc lấy cached principal trước đó.

### 25.2. Positive cache

- [ ] Positive entries chỉ lưu metadata/token evidence hợp lệ.
- [ ] TTL hữu hạn, phù hợp revocation SLO và loại API.
- [ ] TTL không vượt token `exp` hoặc freshness bound đã được phê duyệt.
- [ ] `now == expiresAt` được coi expired.
- [ ] Cache hit không tự reset fixed expiry.
- [ ] Missing `exp` được xử lý theo explicit AS contract.
- [ ] Token exp/nbf/iat được parse đúng loại và đơn vị.
- [ ] Cache hit vẫn kiểm scope, audience, tenant, object và current membership.
- [ ] Không cache `allow=true` cho mọi routes/actions.
- [ ] Mutable principal/metadata không bị cross-thread mutation.
- [ ] Cache value chứa PII được minimization/ACL/retention theo policy.

### 25.3. Negative cache và technical error

- [ ] Chỉ cache kết quả `active:false` hợp lệ khi policy cho phép.
- [ ] Negative TTL và max size riêng, bounded.
- [ ] Không cache timeout, AS caller 401/403, 429/5xx hay malformed thành inactive.
- [ ] Negative cache key tách issuer/RS caller/tenant context.
- [ ] AS hồi phục có đường revalidation ngay khi negative TTL kết thúc.
- [ ] Token inactive hợp lệ không bị tính là AS technical failure trong breaker.
- [ ] Client-visible error classification không gây refresh/login storm.

### 25.4. Cache key và trust isolation

- [ ] Key phân biệt raw token đầy đủ, không prefix/subject-only key.
- [ ] Trusted issuer/AS caller/resource/tenant/policy context phù hợp được encode không mơ hồ.
- [ ] Không dùng cache của caller A làm bằng chứng của caller B khi AS policy khác.
- [ ] Cache metadata orders-api không tự cấp quyền payments-api.
- [ ] Token tenant-a không được dùng tại tenant-b dù cùng subject/AS.
- [ ] HMAC secret/key version được bảo vệ và rotate có test.
- [ ] Không có raw token hoặc high-cardinality token fingerprint trong log/metric labels.
- [ ] Redis/shared cache có ACL/serialization/retention phù hợp.
- [ ] Policy version/tenant offboarding invalidate cached permission stale.

### 25.5. Revocation và concurrency

- [ ] Có approved revoke freshness SLO và đo max lag.
- [ ] Revoke tests có cả trường hợp no-event, event nhanh và event trễ/mất.
- [ ] Invalidation gửi đúng mọi pods/regions/caches.
- [ ] Event duplicate/reorder/forged được xử lý an toàn.
- [ ] In-flight AS response active không repopulate stale entry sau revoke.
- [ ] Generation/version fence và cache put atomicity được kiểm thử.
- [ ] Single-flight chỉ coalesce đúng issuer/caller/token namespace.
- [ ] Followers/leader cancellations, errors và timeouts cleanup in-flight state.
- [ ] Thundering herd sau TTL và rolling deploy có load tests.
- [ ] L1/L2 cache promotion không reset absolute expiry.
- [ ] Redis unavailable/AS unavailable không tạo fail-open.
- [ ] AS replica failover được kiểm tra token state consistency.

### 25.6. Spring Security và HTTP tests

- [ ] `OpaqueTokenIntrospector` decorator thực sự được SecurityFilterChain sử dụng.
- [ ] Unit tests dùng fake Clock/Ticker cho boundary, không sleep thật lâu.
- [ ] HTTP AS stub test POST form, RS caller secret và active false/errors.
- [ ] Spring MockMvc gửi `Authorization: Bearer test-token` qua filter thật.
- [ ] `opaqueToken()` helper chỉ được coi là authorization test, không phải HTTP/cache test.
- [ ] Token active đúng scope/aud được phép nếu object policy đạt.
- [ ] Cache hit thiếu scope → 403, không business side effect.
- [ ] Cache hit wrong audience/tenant → deny.
- [ ] Expired token → deny dù cache còn value.
- [ ] AS HTTP 401 caller/503/timeout → fail closed, error contract đúng.
- [ ] Custom exception 503 mapping được integration test theo version.
- [ ] WebFlux nếu có dùng reactive cache/client, không block event loop.

### 25.7. CI/CD, monitoring và vận hành

- [ ] CI chạy unit boundary tests và HTTP AS stub tests.
- [ ] Staging chạy concurrency/Redis/chaos theo định kỳ đã phê duyệt.
- [ ] Regression tests cố tình tạo cross-issuer/cross-tenant contamination.
- [ ] Load tests báo AS calls per request, hit/miss, p95/p99, memory/queue.
- [ ] Metrics tách `active:false`, technical dependency errors và caller auth failure.
- [ ] SLO đo revoke commit→last RS reject, không chỉ average.
- [ ] Không dùng raw Bearer, secret hoặc PII trong dashboards/traces.
- [ ] Có runbook cho stale active cache, false negative cache, Redis/AS outage và credential leak.
- [ ] Secret rotation, policy version bump và cache invalidation có canary/rollback.
- [ ] Cache size, key length và negative entry budgets giới hạn token guessing DoS.


## 26. Những hiểu nhầm và anti-pattern thường gặp

| Hiểu nhầm | Cách hiểu đúng |
|---|---|
| “RFC 7662 bắt buộc RS phải cache introspection.” | Cache là quyết định triển khai, không bắt buộc theo RFC. |
| “Token active một lần thì sẽ active tới exp.” | Có thể revoke/disable grant trước exp. |
| “AS trả HTTP 200 nghĩa token active.” | RFC 7662 có HTTP 200 với `active:false`. |
| “Có cache thì không cần kiểm exp.” | Cache positive không được dùng vượt expiry theo profile. |
| “Cache TTL=30s nghĩa token exp còn 30s.” | TTL cache và token lifetime là hai bounds khác nhau. |
| “Cache hit càng nhiều thì càng an toàn.” | Hit cao không chứng minh revocation freshness hay scope/tenant policy. |
| “Mỗi cache hit có thể gia hạn expiry 30s.” | Sliding TTL không có revalidation có thể kéo dài stale active. |
| “No exp trong AS response nghĩa token không bao giờ hết hạn.” | Exp tùy chọn; AS profile/RS caching policy phải bounded. |
| “Nbf và iat có thể dùng thay exp.” | Nbf là not-before, iat là issued-at; không thay expiry. |
| “Unix timestamp seconds và milliseconds là một.” | Sai đơn vị có thể tạo lỗi bảo mật nghiêm trọng. |
| “Test TTL bằng Thread.sleep là đủ.” | Slow/flaky, khó test equality boundary; nên fake Clock/Ticker. |
| “Fake Clock application tự điều khiển mọi Redis/Caffeine TTL.” | Phải kiểm soát đúng time source của cache implementation. |
| “Cache active metadata là quyền cho mọi route.” | Scope/object/tenant policy vẫn cần tại mỗi request. |
| “Token có scope read thì được cancel nếu cache hit.” | Missing scope phải deny dù metadata cache fresh. |
| “Audience không cần check trên cache hit.” | Cached active không biến token payments thành token orders. |
| “AS chung nên mọi RS dùng chung cache key theo token.” | Caller/issuer/audience/tenant boundaries có thể khác. |
| “Key theo sub là đủ vì một user chỉ có một identity.” | User có nhiều tokens/tenants/roles/scopes và sessions. |
| “Hash raw token là encryption.” | Hash/HMAC không bảo vệ cache metadata value; cần ACL/retention. |
| “Opaque token khó đoán nên log hash/token fingerprint thoải mái.” | Log/metrics có thể tạo correlation/PII risks, raw tokens là credentials. |
| “HTTP 401 từ introspection nghĩa token inactive.” | Có thể RS caller credential sai, chưa xác minh được token. |
| “AS timeout thì negative-cache active:false.” | Timeout là technical error, không có evidence token inactive. |
| “AS 503 nên positive-cache active=true để tăng availability.” | Đây là fail-open security bypass. |
| “Fail closed nghĩa mọi lỗi đều là invalid_token.” | Fail closed là không cấp quyền; technical outage có error semantics riêng. |
| “active:false là AS failure cho circuit breaker.” | Đây là valid denial, nếu tính error có thể bị token guessing DoS. |
| “Negative cache vô hại vì nó chỉ deny.” | TTL dài có thể gây false denials sau AS/replica hồi phục. |
| “Mọi caller thấy cùng active response cho một token.” | AS có thể che metadata/token state theo caller authorization. |
| “Revoke commit ở AS nghĩa mọi RS đã deny.” | Replica/cache/event lag tạo detection window. |
| “Invalidation event đến thì chắc chắn không còn stale entry.” | In-flight response active có thể repopulate sau event nếu không fencing. |
| “Chỉ cần delete key, không cần atomicity.” | Check-then-put race có thể revive stale cache. |
| “Một revoke event chỉ gửi đến pod A là đủ.” | Mọi relevant pods/caches/regions cần policy propagation. |
| “L1 cache có thể reset TTL khi lấy từ L2.” | Không được vượt absolute freshness từ lần AS validation. |
| “Redis down, dùng stale entry vô thời hạn là ổn.” | Nếu TTL hết, thiếu bằng chứng; fail closed. |
| “Circuit breaker mở thì bỏ kiểm token.” | Breaker giảm AS calls, không tạo authentication evidence. |
| “Single-flight theo raw token là đủ.” | Phải bao gồm issuer/caller/tenant/resource trust context. |
| “100 concurrent cache misses bình thường tạo 100 AS calls.” | Có thể coalesce/bulkhead; test đúng capacity policy. |
| “Coalescing thành công nghĩa mọi requests được phép cùng action.” | Chỉ chia sẻ introspection, không chia sẻ object authorization. |
| “Cache eviction là lỗi bảo mật vì mất token.” | Eviction làm revalidate, không cấp quyền mới; tải AS mới là rủi ro vận hành. |
| “JWT test và opaque test giống hệt nhau.” | JWT local validation khác opaque remote introspection/caller errors/cache. |
| “MockMvc opaqueToken() đủ chứng minh caching.” | Helper có thể inject principal, không gọi AS và không đo cache. |
| “Nếu test có AS stub, không cần kiểm Spring filter chain.” | Bean có thể chưa wired, Bearer resolver có thể bị bypass. |
| “HTTP 503 tự phát sinh khi introspector ném RuntimeException.” | Mapping/entry point/filters phải được triển khai/test theo version. |
| “Một GET read-only không cần object policy khi cache hit.” | GET vẫn có thể đọc PII hoặc dữ liệu người khác. |
| “DPoP/mTLS proof đã được cache khi token active một lần.” | Sender proof/binding cần validate theo profile và request hiện tại. |
| “Cached role user ở tenant-a dùng được cho tenant-b.” | Role cache phải gắn tenant/policy, không lấy max role toàn cục. |
| “Không có token thì dùng last cached principal.” | Đây là authentication bypass/cross-request leakage. |
| “AS failover replica trả 200 là đủ bảo đảm revocation.” | Cần token-state consistency và revoke lag tests. |
| “Load test chỉ cần latency và hit ratio.” | Phải đo unauthorized accept, revoke SLO, AS errors và no-leakage. |
| “Thêm retry luôn cải thiện AS outage.” | Retry storm có thể làm AS/RS quá tải; bounded budget. |
| “Cache no-store của HTTP là cùng một thứ với application introspection cache.” | Cần phân biệt HTTP intermediaries, app cache và AS/RS contract. |
| “Một lần test cache trước deploy là đủ.” | Secret rotation, AS policy, schema, multi-region và concurrency thay đổi hành vi. |

## 27. Câu hỏi tự kiểm tra

1. Vì sao opaque access token thường cần RFC 7662 introspection tại Resource Server?
2. Cache introspection có phải yêu cầu bắt buộc của RFC 7662 không?
3. Positive introspection cache khác negative cache thế nào?
4. Vì sao HTTP 200 của introspection chưa đủ chứng minh token active?
5. Khi AS trả `active:false`, cache được phép xử lý ra sao?
6. Khi AS trả HTTP 401 caller, vì sao không được negative-cache token?
7. AS timeout khác token revoked như thế nào?
8. Vì sao cache hit cần tiếp tục kiểm tra audience và scope?
9. Khi token chỉ có orders:read, tại sao cache hit không cho phép orders:cancel?
10. Khi token audience payments-api được dùng ở orders-api, kết quả đúng là gì?
11. Vì sao membership/role cache không nên key chỉ theo user subject?
12. Cache token metadata và cache business authorization decision khác gì nhau?
13. Hãy giải thích approved positive TTL và token expiration bằng ví dụ số.
14. Với TTL 30s, exp chỉ còn 12s, effective expiration nên là gì?
15. Ở `now == expiresAt`, cache có được coi fresh không?
16. Vì sao sliding cache TTL có thể kéo dài revocation lag?
17. Làm sao thiết kế test chứng minh hit không reset absolute expiresAt?
18. Fake Clock và monotonic Ticker khác nhau trong kiểm thử cache ở điểm nào?
19. Tại sao `Thread.sleep(30000)` không phù hợp cho boundary unit test?
20. Nếu AS response active tới sau token exp, RS nên xử lý gì?
21. Khi AS không trả exp, hai policy hợp lệ cần phân biệt là gì?
22. Sai đơn vị Unix seconds/milliseconds gây những rủi ro nào?
23. Khi AS trả nbf trong tương lai, cache phải tôn trọng condition nào?
24. Iat có thể thay thế active/revocation state không?
25. Vì sao AS `active:false` có thể được cache ngắn nhưng vẫn gây false denials?
26. Nếu AS caller A trả inactive, caller B có được reuse negative entry không?
27. Kể các thành phần nên có trong cache key namespace.
28. Vì sao chỉ dùng raw token làm key có thể gây issuer/caller confusion?
29. HMAC token fingerprint bảo vệ gì và không bảo vệ gì?
30. Khi HMAC secret rotate, cache cũ và invalidation nên được kiểm thử thế nào?
31. Nếu một token xuất hiện tại hai tenants, chính sách caching nào ngăn cross-tenant acceptance?
32. Token revoke lúc T0+5s nhưng cache hết lúc T0+30s: revocation lag có thể là bao nhiêu?
33. Vì sao một positive cache hit sau revoke không tự chứng minh AS revoke thất bại?
34. Event invalidation phải đến các thành phần nào trong distributed RS architecture?
35. Tái tạo timeline in-flight active response đến **sau** revoke event.
36. Generation/version fencing có thể ngăn stale repopulation ra sao?
37. Vì sao chỉ check generation rồi put không atomic vẫn có race?
38. Một token gốc bị revoke có tự revoke token exchange descendant không?
39. Tại sao phải đo last RS reject thay vì first RS reject khi báo revocation SLO?
40. Single-flight là gì và nó giảm AS load ở cold cache ra sao?
41. Vì sao single-flight key phải bao gồm trust context, không chỉ token string?
42. 100 concurrent requests cùng inactive token có nên mở circuit breaker không?
43. Nếu leader request bị cancel, implementation single-flight cần cleanup gì?
44. AS outage có nên được cache như `active:false` không?
45. Cache stampede có thể xảy ra khi rolling deploy hoặc 10k entries hết TTL như thế nào?
46. TTL jitter có những giới hạn bảo mật nào?
47. Trong L1/L2 architecture, vì sao promoting entry tại giây 25 không được reset TTL full 30 giây?
48. Redis down nhưng AS khỏe, có những lựa chọn fail-safe nào?
49. Cả Redis và AS down, RS được phép dùng metadata nào để xử lý request?
50. Khi AS failover sang replica chưa nhận revoke, cần test gì?
51. Một JUnit fake Clock có những method nào để điều khiển thời gian?
52. Vì sao Mockito mock introspector chưa kiểm thử HTTP caller authentication?
53. AS stub cần những response nào để phân loại active/false/401/503/timeout?
54. Test Spring Security filter chain thật khác helper `opaqueToken()` thế nào?
55. Một request không có Bearer có được sử dụng cached principal của request trước không?
56. Khi RS cache hit active nhưng domain object bị chuyển owner, quyền truy cập được quyết định ở đâu?
57. Sender-bound DPoP/mTLS access token có thể bỏ proof check khi introspection cache hit không?
58. Những metrics nào chứng minh cache vừa hiệu quả vừa không kéo dài revoke quá SLO?
59. Khi phát hiện AS caller error bị negative-cache, runbook nên xử lý theo thứ tự nào?
60. Hãy soạn acceptance criteria cho một opaque-token introspection cache: TTL boundary, exp, negative errors, issuer/tenant isolation, revoke race, AS outage, 100 concurrent requests và Redis L2 expiration.

**Ghi nhớ:** Kiểm thử cache cho **opaque access token** không chỉ chứng minh giảm số lần gọi **RFC 7662 introspection**. Bài test đúng phải bảo đảm **cached active metadata có TTL hữu hạn, không vượt exp/revocation freshness, không trộn issuer/RS caller/audience/tenant và không bỏ route/domain authorization**. Chỉ response **HTTP 200 + Boolean active:false** từ AS tin cậy mới có thể làm cơ sở cho negative cache; **AS caller 401, 429/5xx, TLS/DNS/timeout hoặc malformed JSON không được biến thành token inactive**. Sử dụng **fake Clock/Ticker**, AS HTTP stub, Spring Security Bearer filter integration, revocation race tests, concurrency/single-flight, L1/L2 TTL và chaos tests. Khi thiếu bằng chứng còn hạn thì **fail closed**, không dùng stale principal, không log raw token và đo revoke propagation SLO end-to-end.

## Tài liệu tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414)
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [Spring Security Reference — OAuth 2.0 Resource Server, Opaque Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html)
- [Spring Security Reference — OAuth 2.0 Resource Server, Bearer Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html)
- [Spring Security Reference — Testing OAuth 2.0 Resource Servers](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html)
- [Spring Security Reference — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html)
- [Spring Security Reference — Reactive Opaque Tokens](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/opaque-token.html)
- [Spring Boot Reference — Security and OAuth 2.0 Resource Server](https://docs.spring.io/spring-boot/reference/web/spring-security.html)
