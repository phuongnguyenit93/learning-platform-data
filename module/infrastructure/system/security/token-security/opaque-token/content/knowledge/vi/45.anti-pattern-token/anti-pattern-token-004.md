# Anti-pattern: Cache opaque token introspection quá lâu

**Chương:** Anti-pattern token  
**Bài học:** Cache quá lâu  
**Mô-đun:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

Opaque access token không chứa claims có thể được Resource Server (RS) tự kiểm tra theo cách JWT thường được xác minh bằng chữ ký. RS cần hỏi Authorization Server (AS) qua **token introspection** để biết token còn active và nhận metadata cần thiết. Để giảm số lần gọi AS, hệ thống có thể cache kết quả introspection. Nhưng cache quá lâu làm cho RS tiếp tục dùng một quyết định authorization cũ sau khi token đã hết hạn, bị thu hồi, client bị disable, tenant bị khóa hoặc policy đã thay đổi.

**Đây là anti-pattern về độ mới của quyết định bảo mật.** Một entry cache có thể đúng lúc được tạo nhưng sai khi được sử dụng. Nếu AS đã revoke token lúc 10:02 mà RS còn positive cache tới 10:10, hệ thống vẫn cho phép request trong khoảng đó. Khi đó, database và revocation endpoint có thể hoàn toàn khỏe; vấn đề nằm ở freshness contract giữa AS và RS.

Bài học này giải thích cách cache introspection có giới hạn, cách tính TTL an toàn, cách tách token decision khỏi transport cache, cách tránh race condition khi revoke và cách chứng minh revoke-to-deny bằng kiểm thử.

> **Nguyên tắc cốt lõi:** Không để thời gian sống của positive cache vượt quá bất kỳ giới hạn nào sau đây: **thời gian token còn hiệu lực**, **freshness allowance do AS công bố**, **revocation freshness SLA**, và **giới hạn staleness được security policy phê duyệt**. Nếu AS yêu cầu `no-store` hoặc phải revalidate, đừng tự ghi kết quả vào cache để tối ưu latency.

Các thời gian và giá trị trong bài là ví dụ minh họa. Hãy thay bằng AS cache contract, revoke SLA và risk policy thực tế của hệ thống.

## 1. Anti-pattern trông như thế nào?

Một RS gọi AS lần đầu và nhận:

```json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["api://orders"],
  "exp": 1796472000,
  "sub": "user-482"
}
```

Ứng dụng cache toàn bộ principal trong Redis với TTL cố định 30 phút. Sau đó, AS revoke token hoặc administrator disable user. RS vẫn lấy entry positive trong Redis và cho phép request tới khi TTL hết.

```text
10:00:00  RS introspects token T -> active=true
10:00:01  RS stores positive result for 30 minutes
10:02:00  AS commits revocation of T
10:02:01  AS/RS invalidation does not reach this cache
10:05:00  Client reuses T; RS serves cached active=true
10:30:01  Cache expires; RS finally introspects again
```

Trong ví dụ, token đã bị revoke nhưng RS tiếp tục chấp nhận thêm gần 28 phút. Thời gian đó là **revocation exposure window**. Một con số TTL tưởng như hợp lý cho hiệu năng có thể vi phạm yêu cầu thu hồi của hệ thống.

### Dấu hiệu nhận biết

- Positive introspection cache có TTL cố định, dài hơn access-token lifetime còn lại.
- Cache TTL không đọc `Cache-Control`/`Expires` của AS.
- AS gửi `no-store` nhưng custom cache vẫn ghi.
- RS dùng stale positive entry khi AS timeout hoặc 503 mà không có policy cho phép.
- Revoke API trả success nhưng RS vẫn chấp nhận token.
- Cache key chỉ là raw token hoặc token hash, không namespace theo issuer/tenant/RS identity.
- TTL được reset mỗi lần cache entry được đọc hoặc sao chép sang tầng cache khác.
- Không đo revoke-to-deny; chỉ đo cache hit ratio và latency.

## 2. Vì sao cache introspection tồn tại?

Một protected API có thể nhận hàng nghìn request dùng cùng một access token. Nếu mỗi request đều gọi AS, chi phí mạng, TLS, AS worker, token store và database tăng theo request rate. Cache có thể giảm:

- Số introspection calls tới AS.
- Network round trips và TLS/HTTP overhead.
- Load trên token store/database.
- Latency của API khi AS khỏe nhưng remote call chậm.
- Khả năng một AS latency spike lan truyền thành thread/connection pool exhaustion tại RS.

Tuy nhiên, cache biến quyết định authorization thành **một quyết định có thời hạn**. Hiệu năng tăng bằng cách chấp nhận một freshness window hữu hạn. Security owner phải biết và phê duyệt giới hạn đó.

### Cache không phải là token validation

Một cache hit chỉ nói rằng RS đang sử dụng kết quả introspection trước đó trong thời gian còn fresh. RS vẫn phải kiểm tra các điều kiện local mỗi request:

- Audience có đúng API/resource không?
- Scope có đủ cho operation không?
- Token có hết hạn theo thời gian hiện tại không?
- Tenant/issuer context có khớp request không?
- Resource/object có thuộc quyền truy cập của subject không?
- DPoP proof hoặc mTLS sender binding có được xác minh cho request hiện tại không?

Không để cache hit bỏ qua authorization policy ở application layer.

## 3. Vòng đời quyết định introspection

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant R as Resource Server
    participant K as Introspection Cache
    participant A as Authorization Server
    participant S as Token State Store
    C->>R: API request + opaque Bearer token
    R->>K: Lookup scoped token decision
    alt Fresh positive entry
        K-->>R: active=true + metadata
    else Cache miss or expired
        R->>A: POST /introspect + RS authentication
        A->>S: Read token state
        S-->>A: Active / revoked / expired
        A-->>R: Introspection response + cache directives
        R->>R: Validate response and compute bounded TTL
        R->>K: Store only if policy permits
    end
    R->>R: Check audience, scope, tenant, expiry, ownership and proof
    R-->>C: API response
```

Điểm quan trọng: cache entry chỉ được tạo **sau một response hợp lệ từ đúng AS**, và chỉ được dùng khi mọi freshness bound còn thỏa mãn. Khi AS không trả lời, không được tạo một positive entry mới từ phỏng đoán.

## 4. Những lớp cache có thể kéo dài quyết định cũ

Cache không nhất thiết chỉ nằm trong Redis. Một deployment có thể có nhiều tầng:

| Tầng | Ví dụ | Rủi ro |
|---|---|---|
| **AS internal cache** | Token-state lookup cache. | AS tự trả trạng thái cũ nếu invalidation/replication lỗi. |
| **RS in-process cache** | Caffeine, local map. | Mỗi pod có freshness và invalidation riêng. |
| **RS distributed cache** | Redis/Memcached. | Nhiều pod dùng chung entry; partition có thể làm invalidation trễ. |
| **API Gateway cache** | Gateway/plugin auth cache. | Request có thể được cho qua trước khi tới RS. |
| **Service mesh/proxy** | HTTP response cache/custom filter. | Cache ngoài ý muốn hoặc không hiểu POST introspection semantics. |
| **Application authorization cache** | Cached principal/permission/tenant context. | Dù introspection fresh, policy cũ vẫn được dùng. |
| **Client/BFF session cache** | Session giữ access token hoặc entitlement. | Client tiếp tục gửi token cũ; RS vẫn phải xác minh. |

**Kiểm tra toàn bộ đường đi.** Nếu RS đã giảm TTL còn 20 giây nhưng Gateway giữ positive decision 5 phút, revoke-to-deny thực tế vẫn có thể là 5 phút.

### TTL qua nhiều tầng

Các tầng cache phải giữ nguyên thời điểm hết hạn tuyệt đối hoặc tính lại **remaining freshness**, không được lấy TTL còn lại từ tầng dưới rồi reset thành TTL đầy đủ ở tầng trên.

```text
AS response at 10:00 with max-age=30s
Gateway stores until 10:00:30
RS receives cached response at 10:00:20

Correct RS remaining freshness: 10 seconds
Incorrect RS TTL reset: another 30 seconds
```

Nếu từng tầng reset freshness khi nhận entry, thời gian chấp nhận stale có thể cộng dồn. Thiết kế tốt nhất thường là **một nơi có quyền cache token decision**, các tầng còn lại không cache authorization decision hoặc tuân theo cùng absolute expiry/Date/Age.

## 5. Freshness khác với cache hit ratio

Cache hit ratio cao không chứng minh cache an toàn. Một cache có thể đạt 99.9% hit ratio bằng cách giữ positive entry nhiều giờ và bỏ qua revocation. Chỉ số cần tối ưu đồng thời:

- Latency p95/p99.
- AS introspection QPS và database load.
- Cache hit/miss/eviction.
- **Maximum positive decision age**.
- **Revocation commit → last RS deny**.
- Expired/revoked token acceptance count, phải bằng 0 trong test.
- Invalidation delivery lag và event loss.

### Các mốc thời gian cần phân biệt

| Mốc | Ý nghĩa |
|---|---|
| `issued_at` | Thời điểm token được AS cấp (nếu metadata có). |
| `exp` | Thời điểm access token hết hạn. |
| `introspected_at` | Thời điểm AS tạo/RS nhận response introspection. |
| `cache_written_at` | Thời điểm entry được ghi vào cache. |
| `cache_expires_at` | Thời điểm entry không còn được dùng. |
| `revoked_at` | Thời điểm AS commit revocation. |
| `invalidated_at` | Thời điểm cache nhận invalidation. |
| `last_rs_denied_at` | Thời điểm RS cuối cùng từ chối token. |

Không dùng `cache_written_at + maxAge` để reset một entry cũ đã được copy từ tầng cache khác. Phải giữ `cache_expires_at` tuyệt đối hoặc tính remaining age theo HTTP caching semantics.

## 6. Công thức tính TTL cho positive introspection result

Không nên đặt một TTL cố định mà không xét token expiry và AS directives. Một policy bảo thủ có thể tính:

\[
TTL_{positive} =
\min(
  TTL_{AS,remaining},
  exp-now-\Delta_{clock},
  TTL_{revoke},
  TTL_{security},
  TTL_{application}
)
\]

Trong đó:

- `TTL_AS,remaining` là freshness còn lại do AS cho phép sau khi tính `Age`/`Date`.
- `exp - now` là thời gian còn lại tới token expiry.
- `Δ_clock` là safety margin cho clock skew, timestamp precision và request/response transit.
- `TTL_revoke` là mức staleness tối đa tương thích revoke freshness SLA.
- `TTL_security` là giới hạn do security policy/tenant risk quy định.
- `TTL_application` là giới hạn kỹ thuật của ứng dụng.

Nếu bất kỳ thành phần bắt buộc nào không xác định được, policy mặc định phải thận trọng: **không cache positive result** hoặc dùng một giới hạn ngắn đã được phê duyệt. Không coi missing `exp` là token sống vô hạn.

### Ví dụ số

Giả sử:

| Thành phần | Giá trị |
|---|---:|
| AS remaining max-age | 45 giây |
| Token còn tới `exp` | 70 giây |
| Clock/transit safety margin | 5 giây |
| Revoke freshness allowance | 20 giây |
| Security policy maximum | 15 giây |
| Application cap | 30 giây |

\[
TTL_{positive} = \min(45,70-5,20,15,30)=15s
\]

Nếu AS trả `no-store`, TTL bằng 0 bất kể phép tính trên. Nếu response đã cũ 35 giây trong max-age 45 giây, AS remaining freshness chỉ còn 10 giây; không được ghi lại 45 giây.

### Quy tắc không được phá vỡ

1. TTL phải dương mới được cache.
2. Không bao giờ cache vượt `exp`.
3. Không bao giờ cache vượt freshness directive của AS.
4. Không bao giờ cache vượt revoke freshness/security policy.
5. Không kéo dài TTL khi đọc, serialize, replicate hoặc re-cache.
6. Khi không thể xác minh thời gian/issuer/response, không tạo positive cache entry.

## 7. HTTP cache directives từ Authorization Server

Introspection response là dữ liệu nhạy cảm và có thể chứa metadata về subject, client, scope, audience. RS phải hiểu cache directives từ AS thay vì tự ý ghi cache.

| Directive | Ý nghĩa thực tế | Xử lý cho introspection |
|---|---|---|
| `Cache-Control: no-store` | Không lưu response theo HTTP caching semantics. | Không ghi response vào cache. |
| `Cache-Control: no-cache` | Có thể lưu nhưng phải revalidate trước khi reuse. | Nếu không có revalidation phù hợp cho endpoint, không reuse cached result. |
| `Cache-Control: private` | Không cho shared cache dùng; private cache có thể được phép. | Chỉ cache riêng cho đúng RS/security context nếu các directive khác cho phép. |
| `Cache-Control: max-age=N` | Freshness lifetime tối đa theo response. | Tính remaining age; còn phải cap theo exp/revoke/security policy. |
| `Cache-Control: s-maxage=N` | Freshness dành cho shared caches. | Không tự áp dụng như max-age cho private cache; tuân đúng HTTP semantics. |
| `must-revalidate` | Khi stale, không được dùng mà không revalidate. | Không stale-serve positive result khi AS unavailable. |
| `Expires` | Freshness expiry theo HTTP date khi không bị directive khác thay thế. | Tính thời gian còn lại có xét Date/Age/clock skew. |
| `Age` | Tuổi response đã trải qua cache trung gian. | Trừ khỏi freshness; không reset tuổi. |
| `Vary` | Nêu request headers ảnh hưởng representation. | Không bỏ qua Vary; cache key cần phản ánh context có liên quan. |

### Ba trường hợp quan trọng

**`no-store`:** response không được lưu. Custom Redis cache không được tự coi đây là “chỉ dành cho HTTP browser cache”.

**`no-cache`:** khác `no-store`. Response có thể được lưu nhưng phải revalidate trước khi sử dụng. Nếu endpoint introspection không hỗ trợ revalidation phù hợp, không dùng cache entry để skip AS call.

**Không có freshness directive:** đừng tự giả định AS cho phép cache 5 phút. Dùng default không cache, trừ khi có contract/profile được AS owner phê duyệt rõ.

### Response directives không thay policy local

Nếu AS cho `max-age=300` nhưng revoke SLA của hệ thống là 15 giây, RS vẫn phải cap ở 15 giây. Nếu AS cho `max-age=5`, RS không được kéo lên 15 giây vì local policy cho phép tối đa 15.

## 8. Cách xử lý `Date`, `Age` và clock skew

HTTP freshness cần tính từ tuổi response, không chỉ từ lúc RS ghi cache.

```http
HTTP/1.1 200 OK
Date: Sat, 05 Dec 2026 10:00:00 GMT
Age: 12
Cache-Control: max-age=30
Content-Type: application/json
```

Response đã già 12 giây. Remaining freshness xấp xỉ 18 giây, sau đó còn phải cap bởi exp/revoke/security policy.

### Đồng hồ

- Đồng bộ AS/RS/Redis/DB bằng NTP hoặc time service được quản lý.
- Theo dõi clock offset; cảnh báo khi vượt safety margin.
- Dùng wall clock UTC để diễn giải `exp`/HTTP date.
- Dùng monotonic clock để đo elapsed time trong process, tránh clock lùi làm TTL dài ra.
- Với distributed cache, lưu absolute expiry/freshness deadline và dùng TTL của cache như một giới hạn bổ sung.
- Không cộng safety margin theo hướng làm token sống lâu hơn; margin phải làm TTL ngắn hơn.

### Ví dụ

Nếu `exp` còn 8 giây nhưng AS max-age còn 60 giây, positive cache TTL tối đa chỉ vài giây sau khi trừ clock/transit margin. Nếu clock uncertainty lớn hơn phần thời gian còn lại, không cache và không chấp nhận token sau expiry.

## 9. Thiết kế cache key đúng trust context

Cache key chỉ dựa vào token string là chưa đủ khi một ứng dụng phục vụ nhiều issuer, tenants, resource servers hoặc audience.

Một key logic nên phân biệt ít nhất:

```text
cache namespace/version
trusted issuer / AS identity
RS introspection caller identity
tenant/security domain
resource server / audience context
token fingerprint
policy or metadata version when relevant
```

### Token fingerprint

Không lưu raw opaque token trong Redis key, log, metric label hoặc trace. Một cách giảm lộ token là tạo HMAC fingerprint:

```text
token_fingerprint = HMAC-SHA-256(cache_key_secret, raw_token)
cache_key = namespace || issuer_id || rs_client_id ||
            tenant_id || audience || token_fingerprint
```

HMAC secret cần được quản lý/rotate như key nhạy cảm. Version key namespace khi rotate để không trộn entries cũ/mới. Hash/HMAC không biến token thành dữ liệu công khai; fingerprint vẫn có thể được dùng để correlate nên không log tùy tiện.

### Vì sao phải namespace?

- Một token string không được thử với issuer khác khi cache miss hoặc inactive.
- Response có thể phụ thuộc RS caller permission hoặc resource context.
- Tenant A không được dùng cache entry của tenant B.
- Audience của API Orders không tự động cấp quyền cho API Payments.
- Khi client registration/policy thay đổi, entry cũ có thể không còn phù hợp.

**Không đưa user-controlled Host, X-Issuer, X-Tenant hoặc URL vào key để quyết định trust.** Context phải được resolve từ trusted routing/authentication layer.

## 10. Chỉ lưu metadata tối thiểu cần dùng

Một positive entry có thể chứa:

- `active` result đã được xác minh.
- `exp` và AS freshness deadline.
- Scope/authorities cần thiết cho RS.
- Audience/resource identifiers cần kiểm.
- Issuer/tenant namespace.
- Subject/client identifier chỉ khi business policy cần.
- Confirmation/sender-binding metadata như `cnf` nếu profile sử dụng.
- Policy/config version để phát hiện entry cũ sau policy update.

Không lưu raw token, refresh token, client secret, private key hoặc full request/response body nếu không cần thiết. PII trong principal cần có data minimization, encryption/access control và retention.

### Không nhầm hai client identity

- **OAuth Client ID trong token metadata** xác định client được AS cấp token.
- **RS introspection caller ID** xác định service đang hỏi AS.

Hai giá trị này không giống nhau. Cache namespace cần phân biệt RS caller context; không lấy token's `client_id` thay cho identity xác thực của RS.

## 11. Positive cache và negative cache là hai quyết định khác nhau

| Kết quả | Ý nghĩa | Cache policy |
|---|---|---|
| `active:true` | AS xác nhận token active tại thời điểm lookup. | Có thể cache nếu directives/policy cho phép; TTL bị cap nghiêm ngặt. |
| `active:false` | AS xác nhận token inactive. | Thường không cache hoặc dùng TTL rất ngắn theo contract để tránh stale negative sau issuance/state change. |
| HTTP 401 `invalid_client` | RS caller authentication lỗi. | Không cache như token inactive. |
| HTTP 403 | RS caller thiếu quyền. | Không cache như token inactive. |
| HTTP 429 | AS rate limit. | Không cache như token inactive; xử lý quota/backpressure. |
| HTTP 5xx/timeout/network error | Không có token decision. | Không cache như active hoặc inactive. |
| Malformed response/missing active | Protocol error. | Fail closed; không cache. |

### Vì sao negative cache cũng cần giới hạn?

Một entry inactive có thể trở nên stale nếu AS vừa cấp token hoặc token state vừa được cập nhật. Negative caching dài có thể làm user bị từ chối dù token mới hợp lệ. Do đó negative TTL phải có policy riêng, freshness contract và invalidation khi issuance/state transition; nếu không, không cache.

### Không dùng boolean default

Nếu parser không tìm thấy `active`, không map null thành false rồi cache như token inactive. Đây là protocol error. Tương tự, không map exception thành active để giữ availability.

## 12. Không cache lỗi hạ tầng thành quyết định token

Các lỗi dưới đây không chứng minh token inactive:

- Connection timeout hoặc pool lease timeout.
- DNS resolution failure.
- TLS certificate/hostname validation failure.
- HTTP 429, 500, 502, 503 hoặc 504.
- AS HTTP 401 do RS caller `invalid_client`.
- AS HTTP 403 do RS introspection permission.
- Response body malformed hoặc JSON parse error.

**Tách ba trạng thái trong code và telemetry:**

```text
TOKEN_ACTIVE
TOKEN_INACTIVE
INTROSPECTION_UNAVAILABLE_OR_PROTOCOL_ERROR
```

Không lưu trạng thái thứ ba vào cache token decision. Nếu có circuit breaker, circuit open chỉ nói AS dependency đang bị chặn tạm thời; nó không nói token active hay inactive.

## 13. Stale-while-revalidate và stale-if-error

HTTP cache hỗ trợ một số cơ chế phục vụ response stale trong khi refresh hoặc khi origin lỗi. Với authorization decision, đây là lựa chọn nhạy cảm.

### Stale-while-revalidate

Một RS có thể tiếp tục trả cached positive decision trong lúc background introspection đang chạy. Nếu token bị revoke ngay sau lần introspection trước, các request trong stale window vẫn được chấp nhận.

### Stale-if-error

AS unavailable và RS tiếp tục dùng positive result đã stale. Đây chính là hành vi fail-open theo một cửa sổ thời gian, dù code không gọi nó là fail-open.

### Chính sách an toàn

- Mặc định không stale-serve positive authorization result.
- Không dùng `stale-if-error`/`stale-while-revalidate` để vượt `must-revalidate`, `no-cache` hoặc security freshness policy.
- Chỉ cho phép stale positive nếu có risk acceptance rõ ràng, thời gian tối đa, loại API/tenant được giới hạn và security owner phê duyệt.
- Stale window phải được tính vào revoke-to-deny SLA và audit.
- Với dữ liệu nhạy cảm/high-risk, yêu cầu introspection fresh hơn hoặc không cache.

**Đừng nhầm “AS outage thì người dùng không làm được việc” với “nên cho qua token cũ”.** Availability fallback phải được thiết kế và chấp thuận rõ, không phát sinh ngầm từ cache library.

## 14. Revocation propagation và cache invalidation

Khi AS revoke token, cần một đường đi để các positive cache entry không còn được dùng. Có thể dùng:

1. TTL ngắn như fallback.
2. Event/push invalidation từ AS.
3. Polling/reconciliation định kỳ.
4. Cache namespace/policy version bump khi thay đổi lớn.
5. RS introspection không cache cho loại token/operation cần freshness cao.

### Event invalidation flow

```mermaid
sequenceDiagram
    autonumber
    participant Admin as Admin / Client
    participant AS as Authorization Server
    participant DB as Token Store
    participant Bus as Revocation Event Bus
    participant RS1 as RS Pod A
    participant RS2 as RS Pod B
    Admin->>AS: Revoke token/grant
    AS->>DB: Commit revoked state
    DB-->>AS: Commit acknowledged
    AS->>Bus: Publish revocation event
    Bus-->>RS1: Token/namespace invalidation
    Bus-->>RS2: Token/namespace invalidation
    RS1->>RS1: Remove matching positive entry
    RS2->>RS2: Remove matching positive entry
    RS1-->>Admin: Subsequent request denied
    RS2-->>Admin: Subsequent request denied
```

### Event không thay TTL bound

Push invalidation giảm thời gian revoke-to-deny khi hoạt động. Nhưng event có thể bị mất khi consumer offline, partition, queue backlog hoặc dead-letter. Vì vậy, **positive TTL vẫn phải bị cap bởi revoke freshness SLA** để có giới hạn an toàn khi event path hỏng.

### Event cần có

- Issuer/tenant namespace đã xác thực.
- Token identifier/fingerprint được AS phát hành cho invalidation, không phải raw token.
- Event type: token revoke, grant revoke, client disable, user/tenant disable, policy version change.
- Event ID/sequence/version, commit timestamp và source of truth.
- Schema version và replay/idempotency semantics.

Không đưa raw token/refresh token vào event bus hoặc logs. Nếu AS không cung cấp token identifier phù hợp, dùng namespace invalidation/epoch strategy thay vì tự phát minh token mapping yếu.

## 15. Race condition: revoke và introspection xảy ra đồng thời

Một lỗi khó phát hiện:

1. RS cache miss và gửi introspection.
2. AS đọc token state active.
3. Administrator revoke token và AS commit.
4. Invalidation event đến RS, cache entry chưa tồn tại nên không xóa được gì.
5. Response introspection cũ về sau và RS ghi `active=true` vào cache.

Kết quả: entry positive được ghi **sau** invalidation dù quyết định được tạo trước revocation.

### Cách phòng vệ

- Gắn version/epoch/sequence cho token/grant/policy state.
- Cache write phải kiểm tra invalidation generation mới nhất; không ghi nếu response cũ hơn revoke event.
- Invalidation tombstone có TTL đủ dài để chặn in-flight stale writes trong cửa sổ cần thiết.
- Có thể kiểm tra revocation version trước/sau write bằng atomic compare-and-set/Lua script.
- Đảm bảo event consumer xử lý idempotent và có replay khi reconnect.
- Dù có versioning, vẫn giữ TTL fallback ngắn theo SLA.

### Mô hình generation

```text
token generation at introspection: 41
revocation event generation:      42

cache write arrives with generation 41
current invalidation generation is 42

write rejected: response is older than revocation state
```

Không phải mọi AS đều cung cấp generation/version. Nếu thiếu, không thể giả định invalidation race đã được giải quyết; dùng TTL cap ngắn, synchronization phù hợp hoặc bỏ positive cache cho yêu cầu freshness cao.

## 16. Multi-region và distributed cache

Một RS fleet nhiều region có thể có cache local ở mỗi region và Redis cluster riêng. Revocation event có thể đến các region ở thời điểm khác nhau.

### Rủi ro

- Event bus cross-region lag.
- Consumer restart làm mất subscription/offset.
- Redis replica promotion làm mất invalidation write gần nhất.
- Regional failover khôi phục cache snapshot cũ.
- Clock skew giữa regions làm entry sống lâu hơn.
- Region B dùng cache namespace hoặc issuer config của region A.

### Thiết kế

1. Mỗi cache key mang issuer/tenant/RS/resource namespace.
2. Dùng durable event stream/offset hoặc cơ chế replay được kiểm chứng.
3. Theo dõi invalidation lag theo region.
4. TTL fallback không vượt revoke SLA kể cả khi event path chết.
5. Khi failover cache/AS, invalidate namespace liên quan hoặc tăng epoch/version.
6. Không restore positive cache snapshot cũ nếu không thể chứng minh freshness.
7. Chạy synthetic revoke-to-deny qua từng region và gateway.

### Region không nhận được event

Nếu region offline hoặc lag vượt SLA:

- Đánh dấu region degraded và ngừng phục vụ protected requests nếu không có fresh decision theo policy.
- Có thể route sang trusted region/AS theo issuer registry đã phê duyệt, nhưng không đổi issuer.
- Khi reconnect, replay invalidation events trước khi mở traffic hoặc invalidate namespace.
- Xác minh token revoked không bị active lại sau cache restore.

## 17. Cache key khi có nhiều audience và nhiều RS

Một token có thể có nhiều audience; mỗi RS chỉ được sử dụng nó trong phạm vi resource đã được cấp. Nếu introspection result được cache mà bỏ qua audience/resource context, một RS có thể dùng principal metadata được lấy trong context khác.

### Key dimensions đề xuất

| Dimension | Vì sao cần |
|---|---|
| Issuer/AS identity | Cùng token string không chứng minh cùng trust domain. |
| RS caller identity | Introspection permission/metadata có thể khác theo caller. |
| Tenant/security domain | Chặn cross-tenant cache reuse. |
| Resource/audience context | Chặn response reuse cho API/resource khác. |
| Token HMAC fingerprint | Xác định token mà không lưu raw string. |
| Policy/version epoch | Invalidate khi registration/authorization policy đổi. |

Nếu response hoàn toàn độc lập với một dimension theo contract, vẫn cần chứng minh điều đó trước khi bỏ dimension khỏi key. Đừng tối ưu key bằng cách xóa issuer/tenant context rồi hy vọng token entropy giải quyết isolation.

## 18. Authorization phải chạy trên mỗi request

Cache introspection không nên cache luôn quyết định của mọi tầng authorization.

```text
Cached introspection metadata:
    active
    exp
    scope
    aud
    issuer
    tenant binding
    cnf (if applicable)

Per-request checks:
    exact issuer and audience
    required scope/authority
    token expiry at current time
    tenant context
    resource/object ownership
    DPoP proof or mTLS sender binding
    application policy and current account state where required
```

Nếu subject bị disable, role bị thu hồi hoặc ownership đổi, positive token cache không tự phản ánh thay đổi đó trừ khi AS/policy event invalidation có thiết kế. Các quyền động cần freshness policy riêng; không dùng token cache TTL làm thời gian sống của mọi authorization decision.

## 19. DPoP và mTLS-bound tokens

Introspection response có thể chứa sender-binding metadata như `cnf`. Cache metadata này không đồng nghĩa đã xác minh proof của request hiện tại.

- DPoP proof phải được kiểm trên mỗi request: signature, method, URI, time, nonce, replay controls theo profile.
- mTLS-bound token phải được ràng buộc với certificate identity của kết nối hiện tại.
- Không cache kết quả proof validation như token active result.
- Cache key cần phân biệt issuer/RS/resource context; sender binding vẫn được kiểm riêng.
- Khi certificate/key bị rotate hoặc compromise, xử lý cache metadata và token revocation theo incident policy.

## 20. Spring Security: vị trí cache nằm ở đâu?

Trong Spring Security Resource Server, `OpaqueTokenIntrospector` là extension point thực hiện introspection. Một ứng dụng có thể wrap introspector bằng cache decorator, nhưng phải hiểu rõ:

- Default introspector có thể không expose toàn bộ HTTP response headers/Cache-Control cho wrapper.
- Principal/attributes đã map có thể không giữ nguyên raw HTTP cache metadata.
- Nếu cache decorator chỉ nhìn principal, không thể tự suy ra AS đã cho phép caching bao lâu.
- Cấu hình cache TTL local không được ghi đè `no-store`/`no-cache` từ AS.
- Cần xác định cache thực tế ở RS, Gateway, AS client, proxy hay service mesh.

### Ba cách triển khai

| Cách | Khi phù hợp | Lưu ý |
|---|---|---|
| **Không cache tại RS** | Freshness/revocation yêu cầu cao, AS đủ capacity. | Đơn giản nhất, nhưng tăng AS QPS/latency. |
| **Cache-aware custom introspection client** | Cần tôn trọng headers, status và response metadata đầy đủ. | Phải tự kiểm protocol, TLS, caller auth, TTL, errors và privacy. |
| **Bounded principal cache decorator** | AS contract cho phép một TTL cứng đã được phê duyệt và response metadata đủ để cap theo exp. | Không được giả vờ tuân Cache-Control nếu decorator không đọc được headers. |

**Không cắm cache decorator chỉ để đạt hit ratio.** Trước tiên xác định AS cache contract, revoke SLA và error semantics.

## 21. Pseudocode: chỉ cache khi response cho phép

Ví dụ sau mô tả policy; đây là pseudocode độc lập với cache library, không phải drop-in Spring bean:

```text
function introspectWithBoundedCache(requestContext, rawToken):
    issuer = trustedIssuerRegistry.resolve(requestContext)
    rsIdentity = authenticatedResourceServerIdentity()
    tenant = trustedTenantContext(requestContext)
    audience = expectedResourceForThisRoute(requestContext)

    fingerprint = HMAC(cacheKeySecret, rawToken)
    key = version + issuer + rsIdentity + tenant + audience + fingerprint

    entry = cache.get(key)
    if entry exists and now < entry.absoluteExpiry:
        if entry.issuer == issuer and entry.tenant == tenant:
            return entry.metadata

    response = trustedAS.introspect(rawToken, rsIdentity)
    validateHTTPStatusAndProtocol(response)
    validateIssuerAndResponseShape(response)

    if response.active is not true:
        maybeCacheNegativeOnlyIfExplicitlyAllowed(response)
        rejectToken()

    validateAudienceAndTokenMetadata(response, audience, tenant)
    ttl = computeRemainingFreshness(response, now, policy)
    if ttl <= 0 or response.noStore or response.requiresRevalidation:
        return response.metadata without storing

    cache.put(key, minimizedMetadata(response), absoluteExpiry=now + ttl)
    return response.metadata
```

### Những kiểm tra không được bỏ qua

- `trustedIssuerRegistry` phải lấy từ config/tenant binding tin cậy.
- RS identity phải lấy từ workload authentication, không từ request header của Client.
- `validateHTTPStatusAndProtocol` phải tách active false khỏi invalid_client/403/429/5xx.
- `computeRemainingFreshness` phải xét Date/Age/Cache-Control, exp, revoke SLA và policy.
- Cache write cần chống invalidation race.
- Authorization checks vẫn chạy sau cache hit.

## 22. Ví dụ hàm tính TTL bảo thủ

Đây là ví dụ Java cho phần **policy arithmetic**. Việc parse HTTP headers, verify AS response, resolve issuer/tenant, cache key và invalidation phải được triển khai riêng theo contract thực tế.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.Optional;

record CachePolicy(
        Duration maxLocalStaleness,
        Duration revokeFreshness,
        Duration clockSafetyMargin) {}

record FreshnessMetadata(
        boolean noStore,
        boolean requiresRevalidation,
        Optional<Duration> remainingAsFreshness,
        Optional<Instant> expiresAt) {}

final class IntrospectionTtl {

    static Optional<Duration> positiveTtl(
            Instant now,
            FreshnessMetadata metadata,
            CachePolicy policy) {

        if (metadata.noStore()) {
            return Optional.empty();
        }

        if (metadata.requiresRevalidation()) {
            return Optional.empty();
        }

        if (metadata.remainingAsFreshness().isEmpty()
                || metadata.expiresAt().isEmpty()) {
            return Optional.empty();
        }

        Duration untilExpiry = Duration.between(
            now, metadata.expiresAt().get())
            .minus(policy.clockSafetyMargin());

        Duration ttl = min(
            metadata.remainingAsFreshness().get(),
            min(untilExpiry,
                min(policy.revokeFreshness(),
                    policy.maxLocalStaleness())));

        if (ttl.isNegative() || ttl.isZero()) {
            return Optional.empty();
        }

        return Optional.of(ttl);
    }

    private static Duration min(Duration left, Duration right) {
        return left.compareTo(right) <= 0 ? left : right;
    }
}
```

### Giới hạn của ví dụ

- `remainingAsFreshness` phải được tính đúng từ Cache-Control/Expires/Date/Age; không truyền nguyên max-age nếu response đã cũ.
- Nếu AS response không có `exp`, ví dụ chọn không cache positive result. Một deployment có thể có contract khác nhưng phải đặt hard cap được phê duyệt.
- `requiresRevalidation` bao gồm `no-cache` và `must-revalidate` theo policy parser; ví dụ bảo thủ này không cache các response đó.
- Một implementation có revalidation protocol phù hợp có thể lưu response nhưng phải revalidate trước mỗi lần reuse; behavior đó nằm ngoài ví dụ TTL đơn giản này.
- Không được cache response nếu AS yêu cầu no-store, kể cả khi exp còn nhiều giờ.
- TTL phải còn được cap bởi tenant/resource-specific risk policy.

## 23. Race-safe cache write và invalidation

Một cache implementation có thể dùng per-token generation:

```text
On introspection response:
    observedGeneration = current token generation
    fetch AS response
    compute bounded TTL
    atomically:
        if observedGeneration == current token generation:
            write positive entry with generation
        else:
            discard response (a newer invalidation happened)

On revocation event:
    atomically increment token generation
    delete positive entry
```

Đây là mô hình logic. Trong Redis có thể dùng Lua/transaction/compare-and-set để thao tác generation và entry atomically. Phải xử lý trường hợp event đến trước khi generation key tồn tại, key hết TTL quá sớm hoặc event replay; tombstone/version retention phải đủ cho maximum in-flight request duration và event delay budget.

### Nếu không có generation

Đừng giả định `DEL cacheKey` giải quyết race. Một request introspection đã chạy có thể ghi lại active sau khi `DEL` hoàn tất. Các lựa chọn:

- Không cache positive result.
- Dùng short TTL và chấp nhận bound đã duyệt.
- Dùng invalidation epoch/version theo namespace.
- Đồng bộ write/invalidation bằng lock/fencing token nếu hệ thống hỗ trợ và có kiểm thử.

## 24. Cache stampede không phải lý do để kéo dài TTL

Khi hàng triệu entries cùng hết hạn, RS pods có thể đồng loạt gọi AS. Điều đó gây thundering herd. Cách xử lý:

- TTL jitter **chỉ được trừ xuống** trong giới hạn đã tính, không cộng thêm để kéo dài freshness.
- Single-flight theo đúng cache key và trust context.
- Bounded concurrency/queue, per-AS circuit breaker và rate limit.
- Prewarm chỉ với synthetic/approved workload; không introspect token tùy ý.
- Stagger rollout/restart để không làm mọi local cache cold cùng lúc.
- AS autoscaling và DB capacity cần được load test.

Không dùng stale positive để che cache stampede nếu policy không cho phép.

## 25. Ví dụ TTL đúng và sai

Giả sử:

- AS trả `Cache-Control: max-age=60`.
- `Age: 20`.
- Token `exp` còn 25 giây.
- Clock safety margin 3 giây.
- Revoke freshness SLA 10 giây.
- Local policy cap 15 giây.

Remaining AS freshness = 40 giây. Token còn 22 giây sau safety margin. TTL thực:

\[
\min(40,22,10,15)=10\text{ giây}
\]

| Cách làm | TTL | Đánh giá |
|---|---:|---|
| Cache đúng theo min bounds. | 10 giây | Đạt các giới hạn giả định. |
| Dùng nguyên max-age. | 60 giây | Vượt Age, exp, revoke SLA và local cap. |
| Chỉ cap theo exp. | 22 giây | Vẫn vượt revoke SLA và local cap. |
| Dùng local fixed 5 phút. | 300 giây | Sai nghiêm trọng. |
| AS trả no-store, local TTL 1 giây. | 1 giây | Vẫn sai: no-store nghĩa không lưu. |
| AS trả no-cache, local TTL 10 giây không revalidate. | 10 giây | Sai semantics. |

## 26. Kiểm thử freshness và revocation

Unit test cho hàm TTL cần bao phủ:

| Test | Input | Kỳ vọng |
|---|---|---|
| **T01** | no-store | Không cache. |
| **T02** | no-cache, không có revalidation | Không reuse cache. |
| **T03** | Không có freshness directive | TTL 0 theo default policy. |
| **T04** | max-age còn nhiều, exp còn ít | TTL bị cap bởi exp margin. |
| **T05** | exp đã qua | Không cache/deny. |
| **T06** | AS Age gần max-age | TTL chỉ còn phần freshness thực. |
| **T07** | Revoke SLA nhỏ hơn max-age | TTL bị cap bởi revoke SLA. |
| **T08** | Clock skew lớn | TTL giảm hoặc không cache. |
| **T09** | Missing exp | Không dùng TTL vô hạn. |
| **T10** | must-revalidate không có revalidation | Không stale-serve. |
| **T11** | TTL âm/zero | Không ghi cache. |
| **T12** | AS response malformed/missing active | Protocol error, không cache. |
| **T13** | HTTP 401 invalid_client | Caller auth error, không negative-cache. |
| **T14** | HTTP 429/503/timeout | Dependency error, không token decision. |
| **T15** | Cache read sau absolute expiry | Miss/deny; không reset TTL. |

### Integration test

1. Cấp synthetic token T.
2. Introspect T active; xác nhận cache entry có bounded absolute expiry.
3. Gửi nhiều API requests; xác nhận cache hit nhưng authorization vẫn chạy.
4. Revoke T ở AS.
5. Phát invalidation event tới RS/Gateway.
6. Gửi request ngay sau revoke; mọi node phải deny trong policy.
7. Lặp test khi event bus chậm/mất, consumer restart, Redis failover và request introspection đang in-flight.
8. Xác nhận không có stale positive write sau invalidation.

### Test AS unavailable

- Cache entry còn fresh và policy cho phép dùng: behavior đúng contract đã duyệt.
- Cache entry đã stale: deny/dependency error; không stale-serve mặc định.
- Không có entry: không tạo principal.
- AS trả 503: không cache 503 như active hoặc inactive.

## 27. Đo revoke-to-deny thay vì chỉ đo TTL

Định nghĩa:

\[
T_{revoke\_to\_deny} =
last\_RS\_deny\_time - AS\_revocation\_commit\_time
\]

Đo end-to-end:

1. AS commit revocation và ghi event/audit timestamp.
2. Event bus publish/consume timestamps.
3. Cache invalidation timestamps ở mỗi RS/Gateway region.
4. Synthetic protected request từ mỗi region.
5. Ghi thời điểm request cuối cùng còn bị chấp nhận và request đầu tiên bị từ chối.
6. So với SLA và maximum TTL.

### Metrics đề xuất

| Metric | Ý nghĩa |
|---|---|
| `oauth.introspection.cache.hit` | Cache hit count theo bounded AS/RS alias. |
| `oauth.introspection.cache.miss` | Cache miss count. |
| `oauth.introspection.cache.entry_age` | Age của positive entry lúc sử dụng. |
| `oauth.introspection.cache.positive_ttl` | TTL được cấp khi ghi entry. |
| `oauth.introspection.cache.stale_reject` | Entry bị từ chối vì hết freshness. |
| `oauth.revocation.event_lag` | Commit tới event delivery. |
| `oauth.revocation.invalidation_lag` | Event tới cache invalidation. |
| `oauth.revocation.to_deny` | Commit tới RS deny. |
| `oauth.introspection.outcome` | active/inactive/invalid_client/forbidden/rate_limited/unavailable. |

Không dùng raw token, token fingerprint, subject hoặc arbitrary tenant IDs làm labels. Dùng histograms và bounded aliases.

## 28. Incident response khi phát hiện cache quá lâu

### Xác nhận

- Cache nào đang giữ positive decision: AS, RS local, Redis, Gateway, mesh hay application?
- TTL cấu hình và **remaining TTL** của entry hiện tại?
- AS directives và `exp` của token?
- Entry có được re-cache/reset age ở tầng khác?
- Có revocation event, replica lag hoặc invalidation failure?
- Blast radius theo issuer/tenant/RS/resource nào?

### Containment

1. Kích hoạt incident theo security impact; nếu revoked token được chấp nhận vượt policy, xem xét SEV-1.
2. Dừng tạo positive entries vượt freshness bound; triển khai config change có owner/approval.
3. Nếu cần, disable positive cache theo từng namespace/RS sau khi kiểm AS capacity.
4. Invalidate entries theo issuer/tenant/RS namespace đúng phạm vi; không flush mù quáng mọi cache.
5. Revoke token/grant liên quan theo incident policy.
6. Chạy synthetic revoke-to-deny ở mọi RS/Gateway region.
7. Bảo toàn evidence/audit, không log raw token để điều tra.

### Khôi phục

- TTL được tính từ AS freshness còn lại, exp, revoke SLA và local cap.
- no-store/no-cache được tuân thủ.
- Invalidation race được xử lý hoặc positive cache được tắt.
- AS/DB có capacity sau khi cache TTL giảm.
- Active/inactive/error outcomes được phân biệt.
- Negative tests chứng minh revoked/expired/cross-tenant token bị từ chối.

## 29. Anti-pattern thường gặp

| Anti-pattern | Hậu quả | Cách đúng |
|---|---|---|
| Positive cache TTL cố định 5–30 phút. | Token revoke/expire vẫn active. | Min of AS freshness, exp, revoke SLA, policy caps. |
| Không đọc Cache-Control. | Bỏ qua no-store/no-cache. | Cache-aware introspection client hoặc không cache. |
| Dùng nguyên max-age dù response đã có Age. | Entry sống quá freshness. | Tính remaining freshness. |
| TTL reset mỗi cache layer. | Staleness cộng dồn. | Absolute expiry/Age propagation. |
| Stale-while-revalidate positive. | Request được phép sau revoke. | Revalidate trước reuse hoặc không stale-serve. |
| Stale-if-error khi AS down. | Ngầm fail-open. | Fresh cache only nếu policy cho phép. |
| Cache key chỉ theo token. | Cross-issuer/tenant/RS contamination. | Namespace theo trust context + HMAC fingerprint. |
| Lưu raw token trong Redis key. | Credential exposure qua dump/metrics/log. | HMAC fingerprint, access controls. |
| Cache active nhưng bỏ exp. | Token sống quá expiry. | Require exp hoặc explicit hard cap contract. |
| Cache errors thành inactive. | False denial, che AS outage. | Error state riêng, không cache. |
| Cache negative dài hạn. | Token mới/được khôi phục bị false deny. | No cache hoặc short explicit negative policy. |
| DEL key khi revoke rồi bỏ qua in-flight request. | Stale response ghi lại active. | Generation/fencing/tombstone hoặc short TTL. |
| Dựa vào push invalidation nhưng không có TTL bound. | Event loss khiến stale active vô hạn. | TTL fallback theo revoke SLA. |
| Flush toàn bộ cache khi một token revoke. | Stampede/AS overload. | Scoped invalidation. |
| Cache cả DPoP proof result. | Replay proof hoặc bỏ qua request binding. | Verify sender proof per request. |
| Cache luôn object-level authorization. | Ownership/policy thay đổi không phản ánh. | Local authorization per request hoặc policy cache riêng. |
| Tăng TTL khi AS overload. | Che latency bằng cách mở revocation window. | Backpressure, capacity, circuit breaker. |
| Chỉ đo hit ratio. | Không biết stale exposure. | Đo entry age và revoke-to-deny. |

## 30. Checklist review thiết kế cache introspection

### AS contract

- [ ] AS có quy định Cache-Control/Expires rõ ràng?
- [ ] no-store, no-cache, private, max-age, Age, Date được xử lý đúng?
- [ ] Khi không có freshness directive, default có phải no-cache?
- [ ] AS response có exp hoặc hard lifetime được định nghĩa?
- [ ] Token inactive và lỗi hạ tầng được phân biệt?

### TTL/freshness

- [ ] Positive TTL bị cap bởi AS remaining freshness?
- [ ] TTL không vượt exp trừ safety margin?
- [ ] TTL không vượt revoke freshness SLA?
- [ ] Clock skew/transit margin được tính?
- [ ] TTL không bị reset qua layers/restarts/replication?
- [ ] No-store response không được cache ở bất kỳ tầng custom nào?
- [ ] Stale-if-error/stale-while-revalidate bị cấm mặc định?

### Key/isolation

- [ ] Cache key có issuer/AS identity?
- [ ] Có RS caller identity và tenant/resource context khi cần?
- [ ] Token raw không được lưu/log?
- [ ] HMAC key có version/rotation?
- [ ] Cache namespace không phụ thuộc header user-controlled?
- [ ] Response metadata tối thiểu và protected at rest?

### Revocation/invalidation

- [ ] Có revoke-to-deny SLA đo được?
- [ ] Event invalidation durable/replay/idempotent?
- [ ] In-flight introspection response không ghi đè revoke event mới?
- [ ] Có TTL fallback khi event bus/consumer hỏng?
- [ ] Cache failover/restore không hồi sinh revoked entry?
- [ ] Mọi RS/Gateway regions đều được test?

### Authorization và resilience

- [ ] Scope/audience/tenant/object ownership vẫn kiểm mỗi request?
- [ ] DPoP/mTLS proof được verify per request?
- [ ] Timeout/401/403/429/5xx không bị cache như token decision?
- [ ] AS outage không tự kích hoạt stale positive?
- [ ] AS capacity được load test khi TTL giảm/cache disabled?
- [ ] Logs/metrics không lộ token, fingerprint hoặc PII?

## 31. Câu hỏi ôn tập

**1. Vì sao cache introspection quá lâu là security anti-pattern?**  
Vì một positive decision cũ có thể tiếp tục được dùng sau khi token bị revoke, hết hạn hoặc policy/tenant đã đổi. Cache hit không chứng minh trạng thái token hiện tại.

**2. TTL positive cache phải bị giới hạn bởi những yếu tố nào?**  
AS remaining freshness, token exp còn lại trừ safety margin, revoke freshness SLA, security policy và application cap. Chọn giá trị nhỏ nhất.

**3. no-store khác no-cache thế nào?**  
no-store cấm lưu response. no-cache cho phép lưu nhưng phải revalidate trước khi reuse; nếu không có revalidation phù hợp, không dùng cache entry để bỏ qua AS.

**4. Tại sao không dùng nguyên max-age từ response?**  
Response có thể đã có Age hoặc được lấy từ cache trung gian. Cần tính remaining freshness và còn cap theo exp/revoke SLA.

**5. Vì sao HTTP 503 không được cache thành active:false?**  
503 nói AS dependency unavailable, không phải token decision. Cache nó như inactive tạo false denial; cache như active tạo fail-open.

**6. Vì sao push invalidation không đủ một mình?**  
Event có thể mất, trễ hoặc consumer offline. Positive TTL ngắn vẫn là fallback bound khi invalidation path hỏng.

**7. Race condition sau revoke có thể xảy ra thế nào?**  
Một introspection response active được tạo trước revoke nhưng về sau event invalidation, rồi response cũ mới ghi cache. Generation/epoch/fencing hoặc TTL fallback giúp ngăn/giới hạn.

**8. Vì sao cache key cần issuer, tenant và RS context?**  
Để tránh reuse quyết định giữa trust domains, caller permissions, resource audiences và tenant khác nhau.

**9. Có thể cache DPoP proof cùng introspection metadata không?**  
Không. Proof gắn với từng request và phải kiểm signature, method, URI, time/nonce/replay theo profile mỗi lần.

**10. Cache hit có cho phép bỏ qua scope/audience/object authorization không?**  
Không. Introspection cache chỉ lưu metadata token trong freshness bound; policy và resource ownership vẫn được kiểm theo request.

**11. Khi AS outage, có thể dùng stale positive không?**  
Mặc định không. Chỉ nếu security policy/AS contract cho phép rõ ràng, bounded staleness và có risk acceptance; nếu không có fresh evidence thì fail closed.

**12. Chỉ số nào chứng minh revocation thực sự có hiệu lực?**  
Revoke-to-deny từ AS commit tới RS/Gateway cuối cùng từ chối token, đo trên mọi region/cache path; hit ratio không đủ.

**Ghi nhớ cốt lõi:** Cache introspection là tối ưu hóa có giới hạn thời gian. **Một quyết định active=true chỉ fresh trong khoảng AS cho phép và security policy chấp nhận.** TTL phải bị cap bởi exp, AS cache directives, revoke freshness và local risk bound; không reset age qua nhiều tầng; không stale-serve khi dependency lỗi nếu chưa được duyệt; không dùng key thiếu issuer/tenant/RS context; và phải kiểm thử revoke/invalidation race ở mọi region. Khi không chứng minh được freshness, đừng biến một kết quả cũ thành quyền truy cập hiện tại.

## 32. Tài liệu tham khảo chính thức

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110)
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [Spring Security — OAuth 2.0 Resource Server Opaque Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html)
- [Spring Security — OpaqueTokenIntrospector API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html)
- [Redis — EXPIRE command and key expiration](https://redis.io/docs/latest/commands/expire/)
- [Redis — EVAL command and Lua scripting](https://redis.io/docs/latest/commands/eval/)
- [Micrometer — Gauges and timers](https://docs.micrometer.io/micrometer/reference/concepts/gauges.html)
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/)
