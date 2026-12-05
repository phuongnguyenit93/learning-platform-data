# TTL cache cho OAuth 2.0 token introspection: giới hạn độ tươi, thời hạn và thu hồi opaque token

**TTL (Time To Live) cache** trong **token introspection** là khoảng thời gian Resource Server (RS) được phép tái sử dụng **kết quả xác minh access token** đã nhận từ Authorization Server (AS), thay vì phải gọi lại endpoint **RFC 7662** cho mọi request. TTL ngắn giúp trạng thái token, scope hoặc quyền gần với AS hơn; TTL dài giảm độ trễ và tải AS nhưng có nguy cơ **tiếp tục chấp nhận token đã bị thu hồi hoặc đổi quyền**.

Đây là bài **“TTL cache”** thuộc chương **Introspection caching**, module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. Nội dung đặt trong toàn cảnh **opaque access token**: RS không tự tin được claims từ token string; nó phải xác minh qua AS hoặc metadata introspection **đã được xác minh** trong phạm vi cache policy. Bài phân biệt opaque với JWT, cùng các yếu tố scope, audience, expiration, revocation, sender constraints và độ bền khi AS gặp sự cố.

> **Bất biến không thể phá:** **Một cache hit chỉ thay thế lời gọi introspection từ xa trong khoảng thời gian đã được cho phép; nó không cấp thêm quyền, không kéo dài hạn access token và không thay thế object-level authorization hoặc sender proof của request hiện tại.** Theo **RFC 7662**, nếu introspection response có `exp` thì **MUST NOT** cache phản hồi vượt quá thời điểm `exp`. Không dùng `stale-while-error` vô hạn để vượt lỗi AS.

**Phạm vi kỹ thuật:** Những đoạn Spring Security dùng Servlet stack, `OpaqueTokenIntrospector` và thư viện Caffeine làm ví dụ. Các số TTL/timeout được gắn nhãn giả định; chúng **không phải** cấu hình bảo mật áp dụng chung. Lớp custom validator, cache wrapper và định dạng metadata thay đổi theo Spring Security, AS và hợp đồng tổ chức; mỗi implementation phải có integration/security tests.

## 1. Mục tiêu học tập

Hoàn thành bài này, bạn sẽ có thể:

1. Giải thích **TTL introspection cache** khác token lifetime, HTTP cache TTL, session lifetime và refresh-token lifetime như thế nào.
2. Dẫn đúng giới hạn bắt buộc trong RFC 7662 đối với `exp`.
3. Tính **positive TTL** có upper bound theo `exp`, max policy TTL, freshness/SLO và safety margin.
4. Nhận biết sai lệch **seconds vs milliseconds**, clock skew, timestamp rỗng/sai kiểu/đã hết hạn và thời gian AS phản hồi chậm.
5. Thiết kế **cache key** không lộ Bearer token, phân vùng theo AS trust domain/RS identity/audience/policy.
6. Phân biệt **positive**, **negative**, **unknown/error** cache; tránh negative cache làm khóa oan và error cache thành fail-open.
7. Tính khoảng trễ cho việc thực thi **revocation**, thay đổi scope/tenant/role và bất cập của TTL cố định.
8. Chọn local vs distributed cache, eviction, single-flight, capacity, concurrency và propagation.
9. Tạo wrapper `OpaqueTokenIntrospector` không cache quá hạn và không tự tạo authenticated principal.
10. Viết tests theo fake clock, boundary `now >= exp`, revoke races, stampede và AS outage.

## 2. Vì sao token introspection cần cache?

Với một API nhận opaque Bearer token:

```http
GET /api/orders/42 HTTP/1.1
Host: api.example.com
Authorization: Bearer <opaque-access-token>
```

Resource Server gọi AS:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <resource-server-credential>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>
```

AS có thể trả:

```json
{
  "active": true,
  "sub": "user-123",
  "client_id": "orders-bff",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"],
  "exp": 1924992000
}
```

Nếu client gửi 100 request liên tiếp, RS gọi AS 100 lần sẽ tạo thêm network latency, tải database/token-state store và khả năng lỗi dây chuyền. Một cache có TTL giới hạn có thể giảm số network calls.

### Giá phải trả

- Khi AS revoke token sau lần introspect, RS có thể tiếp tục tin entry `active:true` cho đến lúc TTL hết.
- Role/scope/tenant metadata thay đổi tại AS nhưng cache chưa cập nhật.
- Cache key sai có thể gây **cross-tenant/cross-resource authorization**.
- Cache quá hạn `exp` có thể cho phép token expired.
- Fail-open trong lúc AS lỗi có thể biến một cache entry cũ thành “vé truy cập vĩnh viễn”.

**Bản chất:** giảm latency và AS load để đổi lấy **giới hạn độ tươi của thông tin bảo mật**. Đây là quyết định security policy, không đơn thuần tuning performance.

## 3. Sơ đồ: cache đứng ở đâu trong đường xác thực?

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant R as Resource Server
    participant K as Verified Introspection Cache
    participant A as Trusted Authorization Server
    participant Z as Authorization / ACL
    C->>R: GET /api/orders + Bearer T
    R->>K: lookup(HMAC(T), AS, RS, policy)
    alt Cache HIT còn TTL và claims hợp lệ
        K-->>R: verified principal metadata
    else MISS / EXPIRED
        R->>A: authenticated POST /introspect, token=T
        A-->>R: active:true, scope, aud, exp, ...
        R->>R: Validate AS + resource policy
        R->>K: store positive with bounded TTL
    end
    R->>Z: Check scope, audience, tenant, sender proof, ACL
    Z-->>R: Allow / Deny
    R-->>C: Authorized response or security failure
```

Nhánh cache hit **không cần AS network call**, nhưng vẫn cần kiểm tra **thời hạn**, policy version và các điều kiện phụ thuộc request nếu chưa được cache key ràng buộc. Nếu AS trả `active:false` hoặc lỗi, không được tạo một positive cache entry.

### Cache placement

| Vị trí | Điều kiện | Rủi ro |
|---|---|---|
| Trong `OpaqueTokenIntrospector` wrapper | Dễ dùng với Spring Security Resource Server | Cần tự xử lý TTL và metadata trust |
| Shared authentication service | Tái sử dụng giữa nhiều APIs | Cross-resource/trust context và single point of failure |
| Gateway trusted boundary | Giảm AS calls đầu vào | Downstream vẫn phải có trust contract và domain ACL |
| Distributed Redis-like cache | Nhiều replicas dùng chung | Network overhead, secret/metadata storage, invalidation |
| Mỗi RS instance (Caffeine) | Đơn giản, độ trễ thấp | Revocation cache diverges, duplicate misses nhiều node |

Không có một nơi đặt cache tốt cho mọi hệ thống. Điểm quyết định là **ai đã xác minh token, policy context là gì, và cache phục vụ ai**.

## 4. RFC 7662 nói gì về caching và `exp`?

**RFC 7662, mục 4 (*Security Considerations*)** cho phép RS cache introspection response, nhưng bắt thiết kế cân bằng load/latency với nguy cơ trạng thái token cũ. Khi phản hồi có tham số `exp`, **không được cache sau thời điểm ấy**.

### Ba mức ràng buộc

1. **Chuẩn bắt buộc:** Nếu có `exp`, cache response **MUST NOT** vượt `exp`.
2. **Policy doanh nghiệp:** Có thể đặt max TTL ngắn hơn nhiều `exp` (ví dụ 15 giây cho route nhạy cảm).
3. **Freshness bổ sung:** Nếu scope/role/tenant thay đổi có thể vô hiệu nhanh, TTL cần thỏa thêm SLO hoặc invalidation.

Không có yêu cầu RFC “phải cache” hoặc “TTL mặc định là 5 phút”. Một RS có thể **không cache gì** để ưu tiên freshness, nếu AS capacity/latency đáp ứng.

### Phân biệt response và authentication

```text
RFC 7662 introspection response
   active: boolean
   scope/aud/sub/exp/other metadata

Resource Server validates + maps
   OAuth2AuthenticatedPrincipal
   SCOPE_orders:read
   local authorization policy

Cache may store:
   verified response/validated principal under exact trust context
```

**Chỉ cache metadata được kiểm chứng với chính sách hiện hành**, không cache một JSON chưa xác minh từ endpoint không tin cậy. `active:true` **không tự thay** issuer/audience/tenant checks nếu resource policy yêu cầu.

## 5. TTL cache khác token expiration và refresh-token lifetime

| Thuật ngữ | Ý nghĩa | Quyết định |
|---|---|---|
| **`exp` của access token** | Token không còn có giá trị sau thời điểm chỉ định | Token validation policy/AS |
| **Cache TTL** | Cache entry được phép tái sử dụng trong bao lâu | RS cache + security policy |
| **Introspection freshness age** | Metadata đã cũ bao lâu kể từ khi xác minh | RS |
| **Refresh-token lifetime** | Credential dùng để xin access token mới còn hạn | AS/token endpoint |
| **Session timeout** | Phiên của browser/BFF còn hiệu lực | Session layer |
| **HTTP response Cache-Control TTL** | Proxy/browser có thể cache HTTP representation | HTTP caching semantics |
| **Cache idle timeout** | Entry bị loại nếu không được truy cập | Cache implementation |
| **Maximum authorization staleness** | Chấp nhận quyền cũ tối đa bao lâu | Security/business policy |

Một access token có `exp` sau 30 phút **không có nghĩa** introspection cache được dùng suốt 30 phút. Ngược lại TTL 15 giây **không làm access token tự hết hạn sau 15 giây**; chỉ yêu cầu RS kiểm tra lại sau lúc đó.

### Ba khái niệm đặc biệt quan trọng

- **Token exp** là upper bound cứng của cache khi AS trả `exp`.
- **Max positive TTL** là upper bound policy cho một lần xác minh.
- **Revocation enforcement delay** là thời gian từ AS revoke tới khi **mọi RS thực tế từ chối**; thường phụ thuộc TTL và propagation/races, không tự bằng TTL một cách tuyệt đối.

## 6. Công thức TTL dương có upper bound

Ký hiệu:

- `t`: thời điểm RS nhận và xác minh xong kết quả introspection, theo đồng hồ đã kiểm soát.
- `E`: token expiration instant đáng tin từ AS `exp`, nếu có.
- `P`: max TTL dương do policy quy định.
- `F`: giới hạn freshness cho dữ liệu nhạy cảm, nếu khác `P`.
- `S`: safety margin không âm dành cho clock skew/processing delay.
- `D`: deadline đã được tính từ policy revocation/authorization, nếu có.

### Công thức triển khai

Nếu `exp` hiện diện và hợp lệ:

\[
TTL_{positive}=\max\big(0,\min(P,F,D,E-t-S)\big).
\]

Nếu `F` hoặc `D` không được dùng thì bỏ chúng khỏi phép `min`. Nếu thiếu `exp`, **không tự đặt E = vô cực**; phải chọn chính sách riêng, ví dụ không cache hoặc dùng một TTL rất nhỏ có AS contract rõ.

```text
valid metadata?
  no -> NO POSITIVE CACHE
is exp present?
  yes:
    exp_limit = exp - verified_now - safety_margin
    ttl = max(0, min(max_positive_ttl, freshness_ttl, exp_limit))
  no:
    ttl = 0, unless a documented AS profile authorizes bounded no-exp caching

return validated principal only when token is valid now;
cache only if ttl > 0
```

**Lưu ý:** `TTL=0` có nghĩa **không lưu cache**, không phải tự động coi token inactive. Nếu hợp đồng RS yêu cầu `exp` mà AS không cung cấp, chính sách có thể **từ chối token**; điều này khác với “không cache nhưng chấp nhận token active trong request hiện tại”.

## 7. Ví dụ tính TTL: bốn trường hợp

Giả sử max positive TTL = **30 giây**, margin = **2 giây**:

| Thời gian token còn trước `exp` | Công thức | TTL lưu cache |
|---:|---:|---:|
| 600s | `min(30, 600−2)` | **30s** |
| 27s | `min(30, 27−2)` | **25s** |
| 3s | `min(30, 3−2)` | **1s** |
| 1s | `max(0, min(30, 1−2))` | **0s**, không cache |
| 0s hoặc âm | Token không còn hợp lệ theo `exp` | **Không xác thực** |

**Hai điểm khác nhau:** Khi còn 1 giây mà margin là 2 giây, cache TTL bằng 0; policy có thể chọn **không cache nhưng vẫn xử lý request** nếu `now < exp`, hoặc từ chối nếu margin là yêu cầu validation. Phải phân biệt **cache safety margin** với **token validity leeway**; tuyệt đối không dùng leeway để lưu cache qua `exp`.

## 8. Cách lấy `exp`: NumericDate giây, không phải mili giây

RFC 7662 mô tả `exp` là thời điểm expiration theo **giây từ Unix epoch**. Ví dụ:

```json
{
  "active": true,
  "exp": 1924992000
}
```

`1924992000` là **seconds**, không phải milliseconds. Đoạn code tự làm:

```java
// KHÔNG AN TOÀN: nếu exp đang là seconds mà coi như milliseconds.
Instant expiry = Instant.ofEpochMilli(expSeconds);
```

sẽ tính sai ngày rất xa, có thể ảnh hưởng TTL/denial. Lỗi khác là nhân `exp` với `1000` hai lần hoặc dùng `System.currentTimeMillis()` để so với seconds.

### Metadata trong Spring Security

`OAuth2AuthenticatedPrincipal#getAttribute("exp")` có thể được normalize thành `Instant` trong implementation hiện đại hoặc có kiểu khác trong test/custom introspector. Vì vậy không cast mù:

```java
Object exp = principal.getAttribute("exp");

if (exp instanceof Instant t) {
    // Ưu tiên Instant đã normalize.
} else if (exp instanceof Number seconds) {
    // Chỉ đổi từ epoch seconds nếu AS adapter contract xác nhận.
} else {
    // Missing/wrong type: chính sách rõ, không tự lấy số tùy ý.
}
```

**Không chấp nhận chuỗi `"1924992000"` bằng cách parse mềm vô hạn nếu schema AS yêu cầu number.** Reject malformed metadata trước khi tạo một entry lâu hạn.

## 9. Boundary: `now >= exp` thì không được xác thực

Để tránh off-by-one:

```text
if now < exp:  token MAY be valid, subject to all other checks
if now == exp: token is expired
if now > exp:  token is expired
```

Trong Java:

```java
if (!clock.instant().isBefore(exp)) {
    throw new BadOpaqueTokenException("Token is expired");
}
```

**Không dùng `now <= exp` để allow ở mốc đúng expiration**, và không thêm một giây cache vì “làm tròn” TTL.

### Khi AS vẫn trả `active:true` gần mốc expiration

- RS vẫn phải áp resource policy và kiểm `exp` đáng tin.
- Cache TTL không được vượt `exp` dù AS response đến trễ.
- Test đúng boundary với fake clock.
- Nếu clock skew khiến kiểm tra mâu thuẫn, xử lý skew bằng policy/time sync và margin bảo thủ, không kéo cache qua expiration.

## 10. Đồng hồ wall clock, monotonic time và clock skew

Hai loại thời gian khác nhau:

| Đồng hồ | Dùng cho | Cần cẩn thận |
|---|---|---|
| **Wall clock** (`Clock.instant()`, UTC) | So với `exp`/`nbf`, thời điểm revoke | NTP adjustment/clock skew |
| **Monotonic ticker** (`System.nanoTime()`, Caffeine Ticker) | Đếm thời lượng TTL đã trôi | Không trực tiếp so với Unix epoch |
| **AS clock** | Quyết định active và phát `exp` | Có thể lệch với RS |
| **Cache server clock** | Expiration ở Redis/distributed store | Có thể khác RS wall clock |

**Không so `nanoTime()` với `exp` epoch seconds**. Hãy quy đổi expiry thành TTL duration tại thời điểm đã xác minh, để cache backend đếm bằng monotonic timer; đồng thời kiểm tra `exp` theo wall clock trên cache hit nếu policy đòi tránh clock jumps.

### Clock skew tình huống

```text
AS clock = 10:00:00
RS clock = 09:59:55 (-5s skew)
exp       = 10:00:10

RS tính remaining = 15s, nhưng thực tế chỉ còn ~10s.
```

Nếu cache TTL = remaining mà không margin, RS có thể tiếp tục sử dụng cache **sau `exp` thật**. Cần đồng bộ NTP và safety margin/clock-drift monitoring. **Không có margin nào bảo vệ được khỏi clock skew không giới hạn**; nếu lệch vượt ngưỡng, cân nhắc fail closed.

## 11. Tính TTL tại thời điểm nhận kết quả, không phải trước khi gọi AS

Một lời gọi introspection có thể mất 400 ms, 2 giây hoặc lâu hơn. Nếu lấy `now` **trước khi** gọi AS để tính TTL, phần thời gian network đã trôi vẫn bị cộng vào cache lifetime.

```text
t0 = 10:00:00  RS bắt đầu introspection
t1 = 10:00:02  AS response active:true, exp=10:00:10
Wrong remaining from t0 = 10s
Correct remaining from t1 = 8s
```

**Policy nên tính TTL sau khi delegate xác minh xong**, với timestamp đó. Nếu có cache propagation bất đồng bộ tới Redis/replicas, tính lại khoảng sống còn lại tại lúc store hoặc lưu **absolute expiresAt** có kiểm soát. Không gửi một duration 30 giây đi qua queue 10 giây rồi set TTL 30 giây khi viết cache.

### In-flight validation và race

Ngay cả khi response ban đầu là active, token có thể hết hạn **trong lúc request xử lý**. Tùy mức nhạy cảm:

- Kiểm tra `exp` tại lúc nhận response và khi đọc cache.
- Có thể tái kiểm `exp` ngay trước domain action quan trọng.
- Với stream/long-running job, xác định policy reauthorization riêng.
- Không coi TTL cache là bằng chứng vĩnh viễn cho một job kéo dài nhiều giờ.

## 12. `exp` thiếu: không có TTL mặc định đáng tin

RFC 7662 không bắt AS luôn trả `exp` cho mọi token. Một response có thể hợp lệ về mặt schema:

```json
{
  "active": true,
  "scope": "orders:read",
  "client_id": "orders-bff"
}
```

Điều này **không cho RS biết thời điểm token sẽ hết hạn**. Các lựa chọn:

1. **Strict contract**: Orders API bắt buộc `exp`; thiếu → reject authentication.
2. **No-cache fallback**: AS đảm bảo validity nhưng không cung cấp expiry; dùng principal cho request hiện tại, **không lưu cache**.
3. **Profile-bound TTL**: AS/RS có hợp đồng rõ rằng token lifetime hoặc max caching duration an toàn, chọn TTL rất ngắn theo policy và monitoring.
4. **Không chấp nhận**: Coi token thiếu `exp` là “không bao giờ hết hạn” rồi cache vài giờ.

**Đừng suy TTL từ `expires_in`** nếu đó chỉ là giá trị OAuth token response ở client và không phải metadata introspection đã xác thực. `exp`, `iat`, `nbf` và `expires_in` có semantics khác nhau.

### Cân nhắc độ tươi của scope/tenant

Ngay cả khi AS nói token không hết hạn, quyền của user có thể thay đổi. Caching không dựa trên hạn token mà bỏ qua quyền cũng có nguy cơ stale privilege. AS contract phải bao gồm khi nào scope/roles/tenant metadata được cập nhật và có event invalidation không.

## 13. `iat` và `nbf` không quyết định TTL trực tiếp

- `iat` (*issued at*) là thời điểm token được phát hành.
- `nbf` (*not before*) là thời điểm token bắt đầu có thể dùng theo profile.
- `exp` (*expiration*) là mốc hết hạn.
- TTL cache là khoảng sống **từ khi xác minh thành công đến khi cần kiểm tra lại**.

```text
issued_at ---- not_before ---- introspected_at ---- cache_expires ---- token_exp
  iat             nbf               t0                  t1              E
```

**Không tính TTL = `exp - iat`**: đó gần với lifetime toàn phần của token, không phải remaining lifetime khi RS nhận response. Với `nbf` ở tương lai, token không hợp lệ **hiện tại** nếu profile yêu cầu kiểm trường này; không cache `active:true` và chờ sau `nbf` để tự cho phép.

## 14. Positive cache: cache được cái gì?

Một positive cache entry có thể chứa:

```text
CacheKey:
  token_hmac_fingerprint
  trusted_as_id
  resource_server_id
  policy_version
  audience_or_trust_context

VerifiedEntry:
  principal_attributes (minimal, validated)
  authorities (scope mapping)
  checked_at
  token_expires_at
  cache_expires_at
  policy_revision
```

**Đừng lưu raw OAuth token** bên trong entry nếu không cần; introspector cache wrapper chỉ cần trả metadata/principal cho Spring Security. Cache nội bộ cũng không nên trở thành nguồn export user PII vô hạn.

### “Cache authentication” vs “Cache verified metadata”

- **Cache metadata/principal được AS và RS xác minh**, rồi mỗi request xây authentication theo Spring Security flow.
- **Không cache `SecurityContext` toàn cục** để dùng lại giữa users/threads.
- **Không copy `BearerTokenAuthentication` từ request A sang request B**.
- Nếu token sender-constrained, cached metadata không thay **proof of possession của request hiện tại**.
- Nếu policy dựa trên `client_ip`/device/request method, không dùng entry theo token đơn lẻ trừ khi context đã được bind/verified an toàn.

## 15. Negative cache: `active:false` có nên cache không?

AS có thể trả:

```json
{"active":false}
```

Về vận hành, negative caching ngắn có thể giảm số lần gửi lại một token đã bị xác minh inactive, nhưng rủi ro:

- Một token vừa phát hành chưa được replica biết lúc đầu có thể sau đó trở thành active.
- AS response `active:false` có thể phản ánh caller/resource context, không có nghĩa token globally invalid ở mọi RS.
- AS có thể sửa replication/state lag; negative TTL dài dẫn đến denial of service cho token hợp lệ.
- Nếu caching failures/malformed bị coi là negative result, outage có thể khiến hệ thống “nhớ” invalid vô căn cứ.
- Negative cache key/volume có thể bị attacker flood bằng token ngẫu nhiên.

### Policy minh họa

```text
positive TTL: 0..max_positive_ttl based on exp and freshness
negative TTL: OPTIONAL, very short, bounded, capacity-limited
unknown/error TTL: NEVER treated as a verified negative/positive result
```

**Không xây negative cache từ bất kỳ exception nào**. Nếu Spring introspector ném `BadOpaqueTokenException`, cần phân loại chắc chắn nó đến từ kết luận `active:false`/invalid đã xác minh hay từ local policy; tránh dùng một catch-all để cache `active:false`. Những hệ thống nhạy cảm có thể chọn **không negative-cache** cho đơn giản và chính xác.

## 16. Unknown, AS outage và quy tắc fail closed

Khi RS gọi AS và gặp:

- TCP connect/read timeout.
- DNS/TLS/certificate failure.
- AS HTTP 5xx hoặc 429.
- RS introspection credential failure.
- Response JSON malformed/`active` sai kiểu.
- Cache miss sau khi positive entry hết TTL.

thì **chưa có kết quả xác minh mới đáng tin**.

```mermaid
flowchart TD
    T["Incoming Bearer token"] --> C{"Verified cache entry fresh?"}
    C -- "Có" --> P["Use only within TTL, exp, policy"]
    C -- "Không" --> A["Call trusted AS introspection"]
    A --> Q{"Verified active result?"}
    Q -- "active:true + policy valid" --> S["Store bounded positive entry"]
    Q -- "active:false" --> D["Deny invalid token"]
    Q -- "Transport / AS / protocol failure" --> U["Unknown"]
    U --> F["FAIL CLOSED: no authenticated principal"]
    P --> Z["Check request proof + scope + ACL"]
    S --> Z
```

**Không làm:** `catch (Exception) return cachedPrincipalEvenIfExpired()`, `return principalWithReadScope()`, hoặc `anyRequest().permitAll()` khi AS outage.

### Cache còn hạn trong outage

Có thể tiếp tục dùng positive cache **đã xác minh và vẫn còn TTL** nếu security policy chấp nhận; nhưng không tự gia hạn, không cache `active:true` từ một phản hồi chưa đầy đủ, và không bỏ qua `exp`/sender proof.

## 17. Chọn TTL dựa trên độ nhạy, không chỉ theo throughput

Không có một con số TTL chung đúng cho mọi Resource Server. Ví dụ **giả định để thảo luận**, không phải khuyến nghị chuẩn:

| Nhóm API | Cân nhắc TTL | Cơ chế bổ sung |
|---|---|---|
| Public catalog cá nhân hóa nhẹ | Có thể chấp nhận một TTL nhỏ theo threat model | Không lưu metadata quá cần thiết |
| Read-only orders của user | TTL giới hạn, có object ACL mỗi request | Audience, tenant, owner |
| Thanh toán/chuyển tiền | TTL rất ngắn hoặc không cache | Step-up, risk/transaction policy |
| Admin thay role/disable user | TTL rất ngắn, invalidation chủ động | Role revision, privileged session state |
| Máy gọi máy với scope hẹp | TTL theo SLA và revoke policy | Client identity và work-load scope |
| Data-plane hàng triệu RPS | Cache cần thiết nhưng phải có freshness contract | Sharding, push revocation, resource capacity |

**Điểm cần nêu rõ với bên sở hữu rủi ro:** “TTL = 30 giây” không có nghĩa token revoked sẽ bị từ chối trong **chính xác** 30 giây ở mọi instance, vì có AS propagation, request đang chạy và đồng hồ phân tán. TTL là **một thành phần** của trễ thực thi.

### Policy theo route hoặc scope

Nếu `/api/payments/transfer` yêu cầu thông tin mới hơn `/api/orders` thì **một positive cache chung 60 giây** có thể không đáp ứng cả hai.

Các lựa chọn:

1. Đặt TTL chung theo route nhạy cảm nhất: đơn giản nhưng tăng tải AS.
2. Tách cache/policy context theo resource và risk tier, không dùng cache cũ từ policy lỏng.
3. Với thao tác nhạy cảm, yêu cầu introspection mới ngay ở decision point hoặc thêm authorization verification riêng.

**Không tin một claim `risk_tier` từ client để quyết định kéo TTL**. Risk tier phải đến từ policy đáng tin của Resource Server.

## 18. TTL ảnh hưởng thế nào tới revocation enforcement lag?

```mermaid
sequenceDiagram
    autonumber
    participant RS as Resource Server
    participant K as Cache
    participant AS as Authorization Server
    RS->>AS: t=00 introspect(T)
    AS-->>RS: active=true, exp=t+600s
    RS->>K: cache positive TTL 30s
    Note over AS: t=05 revoke T
    RS->>K: t=15 lookup T
    K-->>RS: verified active=true still fresh
    Note over RS: Có thể allow nếu policy chấp nhận freshness window
    RS->>K: t=31 lookup T
    K-->>RS: MISS (expired)
    RS->>AS: re-introspect(T)
    AS-->>RS: active=false
    RS-->>RS: deny
```

Giả sử AS revoke token lúc `r` và RS đã cache tại `t0` với TTL `P`:

```text
cache expiry time (idealized) = t0 + P
revoke time                  = r
remaining cache window       = max(0, (t0 + P) - r)
```

**Đây là upper-bound gần đúng cho một cache entry riêng lẻ**, không bao gồm propagation, in-flight calls, clock drift và request processing. Tại thời điểm r ngay sau t0, window gần bằng P.

### Độ trễ thực thi toàn hệ thống

```text
enforcement_delay ≈
  AS revocation visibility lag
  + worst remaining cache TTL across RS
  + bounded in-flight/race window
  + other authorization data freshness
```

Các thành phần **không nhất thiết cộng tuần tự**; công thức là mô hình thận trọng. Một hệ thống cần revoke nhanh hơn max TTL thì **TTL cache một mình không đủ**: phải có invalidation, event stream, online check, very short TTL hoặc thiết kế stateful policy riêng.

## 19. Revocation push/invalidation không thay thế TTL bảo thủ

AS có thể phát sự kiện:

```json
{
  "event": "access_token.revoked",
  "token_ref": "opaque-event-reference",
  "revision": 1042
}
```

Đây là **schema minh họa**, không phải định dạng chuẩn RFC 7009. Một số tổ chức sử dụng back-channel/event bus để RS vô hiệu cache.

### Cần thiết kế

- Event được xác thực, có provenance và authorization cho subscriber.
- `token_ref` được ánh xạ tới cache fingerprint mà **không tiết lộ raw token**.
- Có thứ tự/revision hoặc idempotency để chống replay và out-of-order.
- Event bị mất thì TTL vẫn là **fallback freshness bound**.
- RS nodes và các tầng cache phải đều được invalidating.
- AS replicas có cùng trạng thái revoke hoặc có lag được đo.
- Không để event đến trễ ghi đè entry mới theo policy cũ.
- Có resynchronization khi subscriber restart/offline.

**Push invalidation chỉ cải thiện freshness khi delivery hoạt động**, không cho phép đặt TTL vô hạn. Nếu revoke SLO là 2 giây mà event bus mất 10 giây, cache 30 giây vẫn có thể giữ token bị revoke đến TTL end.

## 20. Cache key không được là raw access token

Ví dụ không an toàn:

```java
cache.put(token, principal);               // Token có thể lộ qua heap/debugger
redis.get("opaque-token:" + token);         // Raw token xuất hiện trong key/monitoring
metrics.tag("token", token);                // Cardinality và credential leak
```

**Access token là Bearer credential**: ai nắm được có thể tái sử dụng cho tới khi bị chặn theo policy. Tránh lưu token dạng plain text trong key, log, metrics, exception hoặc APM.

### HMAC fingerprint

```text
cache_digest = HMAC-SHA-256(secret_cache_key, raw_access_token)
cache_key    = trusted_context + ":" + hex(cache_digest)
```

Tại sao HMAC tốt hơn `SHA-256(token)` thuần?

- Có secret key riêng của RS/cache domain, khó tạo liên kết giữa môi trường nếu khóa khác.
- Giảm rủi ro precomputed guessing/linkability khi token entropy không đạt mong muốn.
- Không để digest của cùng token trùng nhau ở nhiều trust domains ngoài chủ đích.

**HMAC fingerprint không phải access token**, nhưng vẫn có thể là **dữ liệu có khả năng liên kết hoạt động**; phải bảo vệ quyền truy cập, lifecycle và retention. Nếu key bị lộ, rotate và invalidate cache theo kế hoạch. Không dùng cùng key HMAC cho ký JWT, mã hóa dữ liệu hay mục đích khác.

### Mã minh họa

```java
import java.nio.charset.StandardCharsets;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.SecretKey;

public final class CacheTokenFingerprint {

    private final SecretKey hmacKey;

    public CacheTokenFingerprint(SecretKey hmacKey) {
        this.hmacKey = hmacKey;
    }

    public String fingerprint(String rawToken) {
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(hmacKey);
            return HexFormat.of().formatHex(
                mac.doFinal(rawToken.getBytes(StandardCharsets.UTF_8))
            );
        } catch (java.security.GeneralSecurityException ex) {
            throw new IllegalStateException(
                "HMAC fingerprint unavailable", ex);
        }
    }
}
```

**Java 17+** có `HexFormat`. Key phải lấy từ KMS/secret manager và có entropy cao; snippet chưa định nghĩa key lifecycle/rotation. Không log exceptions chứa raw token.

## 21. Cache key phải có trust và authorization context

Fingerprint của token **không luôn đủ**. Theo RFC 7662, AS có thể xác định `active` trong **ngữ cảnh resource server đang introspect**. AS khác hoặc RS credential khác có thể nhận đáp án khác cho cùng token string.

### Ví dụ phân vùng

```text
Key = (
  as_trust_domain,
  rs_client_identity,
  intended_audience,
  tenant_or_resource_policy_scope,
  policy_version,
  HMAC(token)
)
```

Không nhất thiết mọi deployment cần đủ mọi field; **phải đưa những yếu tố có thể làm thay đổi kết quả xác minh hoặc quyền**.

### Bảng rủi ro

| Thiếu yếu tố key | Rủi ro |
|---|---|
| AS/issuer trust domain | Token collision hoặc kết quả AS-A dùng ở AS-B |
| RS caller identity | AS có thể trả `active:true` với RS-A nhưng `active:false` với RS-B |
| Audience/resource | Token cho Billing được tái dùng ở Orders |
| Tenant security context | Mapping roles/membership giữa tenant bị dùng chéo |
| Policy version | Entry cũ có quyền vượt policy mới |
| Token fingerprint | Principal của một token bị áp cho token khác |
| Actor/session binding khi contract yêu cầu | Session hoặc proof context bị dùng sai |

**Không lấy tenant/audience từ header chưa xác thực** để tạo key nhằm “chọn” principal. Cache key phải dựa vào **cấu hình nguồn tin cậy hoặc context đã được xác minh**. Với request-context-specific introspection, nên thiết kế cache chỉ dùng sau khi metadata/binding được kiểm tra đầy đủ.

### Cẩn thận với key đổi trong thời gian thực

Nếu RS đổi policy từ v1 sang v2, mọi entry của v1 phải trở thành miss/invalidate. Không đặt `policy_version` dựa trên timestamp ngẫu nhiên khiến hit ratio bằng 0, nhưng cũng đừng giữ version cũ sau policy deployment.

## 22. Local Caffeine và distributed Redis: chọn kiến trúc nào?

| Tiêu chí | Local in-memory Caffeine | Distributed cache Redis-like |
|---|---|---|
| Latency | Rất thấp, không thêm network hop | Thêm network dependency |
| Hit ratio ở nhiều RS replicas | Mỗi node riêng, dễ duplicate misses | Có thể dùng chung |
| Invalidation | Broadcast tới mọi node hoặc TTL | Central invalidation dễ hơn tương đối |
| Memory | RAM của RS process | Cache service RAM |
| Fault isolation | Lỗi cache thường ở riêng node | Cache outage có thể ảnh hưởng cả hệ thống |
| Data exposure | Heap dump, debug, crash report | Redis ACL, transport encryption, persistence |
| Time semantics | Monotonic in-process expiry | TTL/clock/replication semantics của server |
| Rate-limit/token spray | Mỗi node cần bounded entries | Cần bounded keys/memory policies |
| Multi-region | Không chia sẻ | Chia sẻ có latency/consistency trade-off |

**Không có cache thì AS traffic = cache misses**. Nếu 12 RS replicas cùng không có entry T, có thể xảy ra 12 lần introspection đồng thời. Distributed cache giảm duplicate, nhưng không tự giải quyết **stampede của token mới** hoặc việc AS trả stale state.

### Lựa chọn thực dụng

- Bắt đầu từ no-cache hoặc local cache ngắn khi security yêu cầu và capacity cho phép.
- Bổ sung distributed cache khi đã có **trust partition, TTL contract, revocation SLO và security controls**.
- Không đưa token metadata nhạy cảm vào shared cache công khai.
- Dù Redis trả entry, RS vẫn phải enforce audience/scope/ACL/sender constraints.

## 23. Fixed TTL vs per-entry dynamic TTL

**Sai phổ biến:**

```java
Caffeine.newBuilder()
    .expireAfterWrite(Duration.ofMinutes(10))
    .build();
```

Với token chỉ còn 5 giây trước `exp`, cố định 10 phút có nguy cơ vi phạm RFC 7662 nếu cache được sử dụng quá `exp`. Có thể thêm runtime exp check để không **dùng** entry expired, nhưng cache vẫn **lưu response** quá `exp`, trái ràng buộc “MUST NOT be cached beyond exp”. Do đó nên tính TTL mỗi entry và xóa đúng hạn.

### Per-entry expiry

```text
token A: exp in 8s  -> TTL at most ~8s minus margin
token B: exp in 1h  -> TTL at most policy maximum, e.g. 30s
token C: exp absent -> no-cache by default, or contract-specific
```

Thư viện Caffeine có `Expiry<K,V>` để đặt **duration theo entry**, và `expireAfterRead` có thể giữ nguyên remaining duration để **tránh sliding TTL**.

### Sliding TTL nguy hiểm

Nếu mỗi lần dùng token lại refresh TTL 30 giây:

```text
t=00 AS verifies active:true
t=20 cache read -> extends expiry to t=50
t=40 cache read -> extends expiry to t=70
...
```

AS có thể đã revoke token lúc `t=05` mà RS vẫn kéo dài cache theo lưu lượng đến `t=70` hoặc lâu hơn. **Positive introspection TTL phải có upper bound từ thời điểm validation**, không gia hạn mỗi lần cache hit. Nếu cache library có `expireAfterAccess`, đừng dùng nó làm freshness rule chính cho auth token.

## 24. Read path phải kiểm tra expiration và policy version

Ngay cả khi backend cache tự expire, một đường đọc an toàn vẫn có thể kiểm:

```text
entry = cache.get(key)
if entry absent:
    introspect again
else if now >= entry.token_exp:
    invalidate; DENY
else if now >= entry.cache_deadline:
    invalidate; re-introspect (or fail closed)
else if entry.policy_version != current:
    invalidate; re-introspect
else:
    return verified attributes, then apply request-specific policy
```

**Không để TTL backend là lớp bảo vệ duy nhất**: TTL tính từ một thư viện, negative duration/overflow, đồng hồ nhảy hoặc stale replication có thể khiến entry tồn tại lâu hơn mong muốn. Defense-in-depth check giúp tránh cấp quyền từ entry quá hạn.

### Không dùng TTL tối thiểu ép dương

```java
// NGUY HIỂM: làm token chỉ còn 1ms được cache ít nhất 5s.
long ttlMs = Math.max(5000, calculatedTtlMs);
```

Thay bằng zero khi negative và **bỏ lưu entry**. Đồng hồ `exp` vẫn kiểm tại lúc yêu cầu sử dụng.

## 25. Stampede và single-flight theo fingerprint

Khi entry T hết hạn và 500 requests dùng T đến cùng lúc, cache misses có thể làm phát sinh 500 AS calls.

```mermaid
flowchart LR
    R1["Request 1"] --> K["Key HMAC(T), context"]
    R2["Request 2"] --> K
    R3["Request 3"] --> K
    K --> S{"Single-flight for verified key?"}
    S -- "Có" --> I["1 introspection in flight"]
    S -- "Không" --> N["N concurrent introspection calls"]
    I --> A["Trusted AS"]
    N --> A
```

**Single-flight**/coalescing có thể làm nhiều callers chờ cùng một result, nhưng:

- Chỉ coalesce khi **token và trust/policy context tương đương**.
- Phải có overall deadline cho từng waiter.
- Một AS timeout không được chuyển thành authenticated principal.
- Khóa single-flight phải có cardinality limit để ngăn token spray.
- Không giữ global synchronized lock cho mọi token.
- Nếu AS trả `active:false`, tất cả waiters phải bị từ chối.
- Token bị revoke trong lúc một load cũ còn chạy có thể tạo race với invalidation; cần epoch/fencing hoặc đảm bảo load không reinsert stale sau revoke.

**Thư viện cache atomic `get(key, loader)`** thường giảm stampede **trên một node/key**, không giải quyết nhiều replicas và token unique flood.

## 26. Token spray: cache không thay rate limit và capacity controls

Một attacker có thể gửi hàng triệu chuỗi Bearer khác nhau để làm miss mọi cache entry:

```text
Authorization: Bearer random-token-0001
Authorization: Bearer random-token-0002
Authorization: Bearer random-token-0003
...
```

Với token ngẫu nhiên unique, single-flight **không giúp**. Nếu cache vô hạn theo token, bạn còn có nguy cơ memory exhaustion.

### Cần ít nhất

- Giới hạn token length và định dạng đầu vào hợp lý trước khi HMAC/call AS.
- Rate limiting theo client/network/API policy, không chỉ theo HMAC token.
- `maximumSize`/memory budget cho cache, không tạo key không giới hạn.
- Concurrent call cap/bulkhead tới AS, queue bounded.
- Timeout/retry budget cho introspection.
- Không negative-cache mỗi token random suốt nhiều giờ.
- Cách đo hit/miss, unique-key rate, eviction rate.
- Không log raw invalid token hay HMAC fingerprint full để debug token spray.

**Cache dương cho những token verified active** ít bị key flood hơn negative cache, nhưng vẫn cần quota và bounded capacity.

## 27. Ví dụ Spring Security: wrapper Caffeine có TTL theo `exp`

Mục tiêu: cache **chỉ principal đã được delegate xác minh**, gắn TTL với `exp`, **không sliding TTL**, có maximum size, không dùng raw token làm key. Ví dụ này sử dụng **Java 17+** và thư viện **Caffeine** được cung cấp qua dependency của ứng dụng.

### Phụ thuộc

```xml
<!-- Chọn version thông qua BOM hoặc dependency management của dự án. -->
<dependency>
  <groupId>com.github.ben-manes.caffeine</groupId>
  <artifactId>caffeine</artifactId>
</dependency>
```

Đây là một **implementation mẫu có giới hạn**: chỉ cho phép token có `exp` dạng `Instant`/`Long`/`Integer` theo contract, có namespace đáng tin cố định trong bean. Những field audience/issuer phải được validate **trong delegate chain trước khi cache**; request-specific sender proof và ACL cần kiểm lại **sau cache hit**.

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.Expiry;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class BoundedTtlOpaqueIntrospector
        implements OpaqueTokenIntrospector {

    private record Key(String policyNamespace, String tokenHmac) {}

    private record Entry(
        OAuth2AuthenticatedPrincipal principal,
        Instant tokenExpiresAt,
        Instant cacheDeadline,
        long ttlNanos
    ) {}

    private final OpaqueTokenIntrospector validatedDelegate;
    private final CacheTokenFingerprint fingerprint;
    private final Clock clock;
    private final String trustedPolicyNamespace;
    private final Duration maxPositiveTtl;
    private final Duration safetyMargin;
    private final Cache<Key, Entry> cache;

    public BoundedTtlOpaqueIntrospector(
        OpaqueTokenIntrospector validatedDelegate,
        CacheTokenFingerprint fingerprint,
        Clock clock,
        String trustedPolicyNamespace,
        Duration maxPositiveTtl,
        Duration safetyMargin
    ) {
        this.validatedDelegate = Objects.requireNonNull(validatedDelegate);
        this.fingerprint = Objects.requireNonNull(fingerprint);
        this.clock = Objects.requireNonNull(clock);
        this.trustedPolicyNamespace =
            Objects.requireNonNull(trustedPolicyNamespace);

        if (trustedPolicyNamespace.isBlank()
                || maxPositiveTtl.isNegative()
                || maxPositiveTtl.compareTo(Duration.ofHours(1)) > 0
                || safetyMargin.isNegative()) {
            throw new IllegalArgumentException("Invalid cache policy");
        }

        this.maxPositiveTtl = maxPositiveTtl;
        this.safetyMargin = safetyMargin;

        this.cache = Caffeine.newBuilder()
            .maximumSize(50_000)
            .expireAfter(new Expiry<Key, Entry>() {
                @Override
                public long expireAfterCreate(
                    Key key, Entry value, long currentTime
                ) {
                    return value.ttlNanos();
                }

                @Override
                public long expireAfterUpdate(
                    Key key, Entry value,
                    long currentTime, long currentDuration
                ) {
                    return value.ttlNanos();
                }

                @Override
                public long expireAfterRead(
                    Key key, Entry value,
                    long currentTime, long currentDuration
                ) {
                    // No sliding TTL on repeated reads.
                    return currentDuration;
                }
            })
            .build();
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        if (token == null || token.isBlank()) {
            throw new BadOpaqueTokenException("Missing Bearer token");
        }

        Key key = new Key(
            trustedPolicyNamespace,
            fingerprint.fingerprint(token)
        );

        // Atomic per-key loading helps on-node stampede.
        // Delegate exception is propagated; no positive cache on failure.
        Entry entry = cache.get(key, ignored -> loadValidated(token));

        Instant now = clock.instant();
        if (!now.isBefore(entry.tokenExpiresAt())) {
            cache.invalidate(key);
            throw new BadOpaqueTokenException("Expired Bearer token");
        }

        // Additional wall-clock deadline check, besides Caffeine Ticker.
        // ttl=0 means load is allowed for the current request, not retained.
        if (entry.ttlNanos() > 0L
                && !now.isBefore(entry.cacheDeadline())) {
            cache.invalidate(key);
            return loadValidated(token).principal(); // no stale reuse
        }

        return entry.principal();
    }

    private Entry loadValidated(String token) {
        // Must validate active + trusted AS + resource policy in delegate.
        OAuth2AuthenticatedPrincipal principal =
            validatedDelegate.introspect(token);

        Instant now = clock.instant(); // AFTER remote validation
        Instant exp = requiredExpiration(principal);

        if (!now.isBefore(exp)) {
            throw new BadOpaqueTokenException("Expired Bearer token");
        }

        Instant conservativeExpiry = exp.minus(safetyMargin);
        Duration remaining = Duration.between(now, conservativeExpiry);
        Duration ttl = remaining.isNegative()
            ? Duration.ZERO
            : remaining.compareTo(maxPositiveTtl) < 0
                ? remaining
                : maxPositiveTtl;

        return new Entry(
            principal,
            exp,
            now.plus(ttl),
            ttl.toNanos()
        );
    }

    private static Instant requiredExpiration(
        OAuth2AuthenticatedPrincipal principal
    ) {
        Object raw = principal.getAttribute("exp");

        if (raw instanceof Instant instant) {
            return instant;
        }
        if (raw instanceof Long seconds) {
            return Instant.ofEpochSecond(seconds);
        }
        if (raw instanceof Integer seconds) {
            return Instant.ofEpochSecond(seconds.longValue());
        }

        throw new BadOpaqueTokenException(
            "Required exp metadata missing or wrong type"
        );
    }
}
```

### Đọc mẫu này đúng cách

- `validatedDelegate` phải là introspector thực sự gọi AS và kiểm **active, issuer, audience và metadata bắt buộc**; **không** truyền một delegate trả principal tùy ý.
- `Cache.get(key, mappingFunction)` của Caffeine thực hiện atomic load cho key trong một instance, giúp giảm stampede cục bộ. **Không** giảm token-spray unique keys hoặc stampede giữa nhiều RS replicas.
- `expireAfterCreate` dùng duration từ metadata được xác minh **sau** network call.
- `expireAfterRead` trả `currentDuration` nên **không kéo dài TTL theo lượt đọc**.
- `TTL=0` tạo entry không được giữ, nhưng **request hiện tại** vẫn có thể dùng principal nếu `now < exp`. Nếu policy muốn từ chối trước expiration một khoảng, cần explicit validator khác.
- `tokenExpiresAt` và `cacheDeadline` được kiểm lại trên path trả principal.
- Không có một catch-all trả principal trong trường hợp AS lỗi; lỗi từ delegate **lan truyền** và fail closed.

### Các giới hạn còn phải hoàn thiện

1. Mã này **bắt buộc có `exp`**. Nếu AS profile không có, phải quyết định reject/no-cache một cách tường minh, không copy mẫu rồi bỏ kiểm tra.
2. `maxPositiveTtl` bị giới hạn 1 giờ trong ví dụ để tránh `toNanos()` overflow; **1 giờ không phải TTL khuyến nghị**. Production thường dùng policy ngắn hơn nhiều.
3. Không hỗ trợ distributed invalidation, AS event ordering/fencing, cross-node cache.
4. Không tự xác minh mTLS/DPoP sender proof ở từng HTTP request.
5. Không thay domain ACL, tenant membership hoặc policy bị thay đổi giữa requests.
6. Không tự áp retry, HTTP timeout, overall deadline, circuit breaker/bulkhead.
7. `Instant#minus` có thể overflow với timestamp bất thường; validator production cần upper/lower bounds cho `exp`, sane token lifetime và exception mapping.
8. Chỉ dùng HMAC key riêng và namespace **được kiểm soát**; không cho user tự chọn AS/policy namespace.
9. Caffeine giữ metadata trong RAM: đặt `maximumSize`, giám sát memory/evictions, tránh credentials/PII không cần thiết.
10. Production phải có test giả lập thời gian, token revoke, concurrent loads và bean wiring.

**Không tự coi đoạn code minh họa là một sản phẩm bảo mật đã QA**. Nó cung cấp một cấu trúc để review; cần hoàn thiện, compile và test theo API của version dự án.

## 28. Wiring wrapper vào Spring Security: một bean đúng, không tạo vòng phụ thuộc

Spring Boot có thể cung cấp `OpaqueTokenIntrospector` mặc định khi không có custom bean. Khi bạn tạo wrapper, **đừng tự inject chính wrapper vào factory của nó**, và đừng giả định `@Primary` thắng một `.introspector(explicitBean)` trong DSL.

### Bean graph được đặt tên rõ

```java
@Configuration(proxyBeanMethods = false)
public class CachedIntrospectionConfiguration {

    @Bean("remoteIntrospector")
    OpaqueTokenIntrospector remote(
        IntrospectionSettings settings
    ) {
        return SpringOpaqueTokenIntrospector
            .withIntrospectionUri(settings.uri().toString())
            .clientId(settings.clientId())
            .clientSecret(settings.clientSecret())
            .build();
    }

    @Bean("cachedIntrospector")
    OpaqueTokenIntrospector cached(
        @Qualifier("remoteIntrospector")
        OpaqueTokenIntrospector remote,
        CacheTokenFingerprint fingerprint,
        Clock clock,
        IntrospectionSettings settings
    ) {
        // remote phải được bọc thêm validator issuer/audience trước đây
        // hoặc validator được tích hợp vào delegate chain tương ứng.
        OpaqueTokenIntrospector validatedDelegate =
            resourceBoundValidator(remote, settings);

        return new BoundedTtlOpaqueIntrospector(
            validatedDelegate,
            fingerprint,
            clock,
            settings.trustedPolicyNamespace(),
            settings.maxPositiveTtl(),
            settings.safetyMargin()
        );
    }

    @Bean
    SecurityFilterChain api(
        HttpSecurity http,
        @Qualifier("cachedIntrospector")
        OpaqueTokenIntrospector introspector
    ) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(opaque ->
                    opaque.introspector(introspector)
                )
            )
            .build();
    }
}
```

`IntrospectionSettings` và `resourceBoundValidator(...)` là **application-specific placeholders**, cần được implement với config validation, HTTPS/trust, required AS metadata và tests. Imports đã lược để tập trung bean wiring; không xem đây là class có thể compile độc lập.

### Configuration properties gợi ý

```yaml
security:
  opaque-introspection:
    uri: https://auth.example.com/oauth2/introspect
    client-id: orders-rs
    client-secret: ${RS_INTROSPECTION_SECRET}
    trusted-policy-namespace: "as-main:orders-rs:orders-api:policy-v3"
    max-positive-ttl: 20s
    safety-margin: 2s
    max-cache-entries: 50000
```

Phía production cần bind `@ConfigurationProperties` có type `Duration`, validate các giá trị dương, HTTPS URI và secrets. **Tham số `client-secret` chỉ là environment placeholder**, không lưu literal secret.

**Hai introspectors cùng type** trong bean graph phải được chọn bằng `@Qualifier`/DSL rõ ràng. Integration test gửi raw Bearer qua filter để xác minh **cached bean thật sự được dùng**, không chỉ có mặt trong ApplicationContext.

## 29. Multi-tenant/multi-AS: có thể cache chung không?

Ví dụ một Resource Server phục vụ tenant A/B với Authorization Servers khác nhau:

```text
tenant-a -> AS-A, issuer A, scope orders:read
tenant-b -> AS-B, issuer B, scope orders:read
```

Opaque token **không tự khai issuer được tin cậy**. Không được:

1. Đọc `iss` từ chuỗi opaque chưa xác minh để chọn cache.
2. Thử token lần lượt vào mọi AS cho tới khi một AS trả `active:true`.
3. Cache theo token HMAC mà không phân vùng AS/tenant/resource.
4. Nhận `X-Tenant=tenant-b` rồi tái sử dụng authentication của tenant A.
5. Dùng scope `orders:read` của AS-A như quyền với tenant B.

### Chiến lược an toàn

- Xác định trust domain từ route/host/client registration/gateway context **được xác minh**, không phải header tùy ý.
- Có introspector/AS credential riêng cho trust domain.
- Cache namespace gồm **AS ID, RS identity, audience, tenant policy version**, nếu kết quả phụ thuộc chúng.
- Kiểm `aud`, issuer/trust anchor và tenant tại thời điểm xác minh.
- Nếu share distributed cache, áp ACL/keys/expiration theo tenant.
- Khi đổi AS, invalidate cache namespace cũ; đừng coi cache AS-A là “bằng chứng” của AS-B.
- Có integration tests cho token string trùng hoặc test HMAC collisions giả lập qua test adapter.

**Đừng tối ưu hit ratio bằng cách gộp trust domains**; đó là cách tạo credential confusion.

## 30. Redis TTL: “lưu được” khác “được phép dùng”

Với một distributed cache, thường có:

```text
HMAC token fingerprint -> key
validated metadata      -> value
TTL seconds/milliseconds -> backend expiry
```

### Ghi TTL theo bounded duration

```text
after trusted AS response:
  now = trusted RS clock
  exp = trusted response exp
  ttl = min(policy_max, exp-now-safety)
  if ttl <= 0: do not write
  else SET key value PX ttlMillis
```

**Đây là pseudocode Redis**, không phải lệnh cần chạy thủ công. TTL conversion cần tránh rounding **lên**: nếu còn 501 ms, không lưu 1 giây do làm tròn. Không dùng `SET key value EX 1` theo ceil khi token chỉ còn 300 ms.

### Quy tắc trên cache hit

Ngay cả Redis trả value:
- Kiểm `tokenExpiresAt` và `cacheDeadline` từ entry theo đồng hồ RS.
- Kiểm AS/RS/policy namespace và integrity của value.
- Không tin cache record do một tenant/service ít quyền có thể ghi.
- Không nhận `exp`/authority từ caller-controlled value.
- Không dùng `PEXPIRE` trên mỗi read để tạo sliding TTL.
- Nếu entry metadata mã hóa, xác thực integrity/AEAD và quản lý keys.
- Khi Redis unavailable, RS có thể dùng local cache verified còn hạn nếu policy cho phép; **không tự tạo principal**.

### Replication, eviction và consistency

Redis replica có thể trễ hoặc failover; một entry đã invalidated ở primary có thể còn ở replica theo topology. Nếu revoke requires strong enforcement, cần thiết kế **revocation tombstones/revision/fencing** hoặc tránh distributed cache cho những decision đặc biệt nhạy cảm.

**TTL không giải quyết được toàn bộ consistency**. Một entry bị evict sớm chỉ tạo extra AS traffic, nhưng một entry lưu quá lâu hoặc bị “hồi sinh” sau invalidation có thể cấp quyền sai.

## 31. Cache invalidation race và stale write resurrection

Một cuộc đua cần test:

```text
t=00  Request A gọi AS cho T; AS thấy active=true
t=05  AS revoke T
t=06  Event revocation tới RS; RS invalidate key T
t=10  Response cũ của A đến RS; A cache active=true
t=12  Request B cache hit từ entry A => nguy cơ sử dụng token revoked
```

**Chỉ `cache.invalidate(key)` không đủ** nếu một in-flight request cũ có thể đưa lại entry positive sau khi invalidation.

### Biện pháp

1. Mỗi token/context có **epoch/revision hoặc generation** do invalidation cập nhật.
2. Trước khi gửi AS, ghi nhận generation `g0`.
3. Sau khi nhận `active:true`, chỉ store nếu generation vẫn bằng `g0`.
4. Nếu AS cung cấp token-state/revocation revision, dùng điều kiện không nhận state cũ hơn.
5. Một revocation tombstone phải tồn tại đủ thời gian để chặn in-flight stale writes, không được có TTL nhỏ hơn race window.
6. Nếu không có ordering guarantee, chọn TTL thật ngắn hoặc verify lại khi có nghi ngờ.
7. Test A/B request + revoke event theo lịch cố định, không dựa vào sleep ngẫu nhiên.

### Lưu ý multi-node

Epoch cục bộ chỉ chặn race trong một node. Với distributed cache cần atomic compare-and-set hoặc script có kiểm soát, cùng event ordering/replication semantics phù hợp. **Không mở rộng lời bảo đảm “revocation ngay lập tức” chỉ vì code có invalidation callback**.

## 32. Scope, role và tenant metadata thay đổi độc lập với `exp`

Một token có thể còn 30 phút trước `exp` nhưng quyền `admin` vừa bị thu hồi tại business directory. AS có thể:

- Trả `active:false` sau thay đổi, nếu token policy cho phép.
- Tiếp tục trả `active:true` nhưng giảm scope hoặc extension role.
- Chỉ cập nhật role/membership ở một service khác mà introspection không biết.

**Vì vậy `cache_expiresAt < token_exp` là cần nhưng chưa đủ.**

### Hai lớp freshness

| Quyết định | Nguồn cập nhật | Freshness strategy |
|---|---|---|
| Token active/expired/revoked | AS token store | Introspection TTL / revocation event |
| Token scope (nếu thay đổi được) | AS policy | TTL / version + introspection |
| User role/tenant membership | IAM/domain directory | Independent ACL cache + revision/TTL |
| Object owner/ACL | Domain database | Query-time check / domain cache policy |
| mTLS/DPoP proof | Request hiện tại | Verify mỗi request, không cache proof toàn cục |
| Risk/transaction approval | Transaction service | Fresh decision theo risk tier |

**Không map mọi extension claim `role=admin` thành `ROLE_ADMIN` vô điều kiện**, và đừng cho một role đã bị thu hồi còn kéo dài nhờ cache introspection.

## 33. Caching với sender-constrained access token

OAuth 2.0 có thể dùng **mTLS certificate-bound token** (RFC 8705) hoặc **DPoP** (RFC 9449). AS introspection có thể trả `cnf`:

```json
{
  "active": true,
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1924992000,
  "cnf": {
    "x5t#S256": "<certificate-thumbprint>"
  }
}
```

Cache hit chỉ nói **token T trước đó đã được AS xác minh**; không chứng minh HTTP request hiện tại đến từ đúng sender.

### Mỗi request vẫn cần

- mTLS: xác minh TLS client certificate thật, so thumbprint với token `cnf.x5t#S256`.
- DPoP: xác minh proof signature, `htu`/`htm`, `iat`, `jti`, nonce khi yêu cầu và `cnf.jkt`.
- Không tin `X-Client-Cert`/`X-DPoP` do Internet client tự khai nếu gateway chưa xác thực/strip headers.
- Không cache một kết quả “sender check OK” cho mọi HTTP requests chỉ từ token HMAC.
- Nếu AS response thay đổi `cnf` hoặc binding policy, TTL/invalidation cần phản ánh.

**`OpaqueTokenIntrospector#introspect(String)` không nhận trực tiếp đầy đủ request certificate/DPoP context**, nên proof verification phải ở filter/gateway/authorization integration phù hợp.

## 34. Caching và long-running request/stream

Một request `GET /api/export` có thể bắt đầu lúc 10:00 với token valid, nhưng job chạy đến 12:00; token hết hạn lúc 10:10.

Câu hỏi:

- Kiểm token trước khi **đưa job vào queue** có đủ không?
- Ai là chủ job sau khi token expire/revoke?
- Có cần re-authorization trước khi phát file/export?
- Downstream workers có workload identity/authorization contract riêng không?
- Nếu streaming WebSocket/SSE kéo dài, có quy định reauth/token expiry không?

**Không dùng một cache hit tại thời điểm bắt đầu làm giấy phép vô thời hạn**. Một job có thể có authorization grant riêng, audit/provenance và lifecycle riêng. Nếu domain policy muốn job hoàn thành ngay cả khi access token đã hết hạn sau lúc enqueue, đó phải là **quyết định được ghi rõ**, không phải hệ quả phụ của cache TTL.

## 35. Observability: phải đo freshness, không chỉ cache hit ratio

`hitRatio=99%` là một metric tốt về performance nhưng chưa nói cache có **đang chấp nhận token revoked** hoặc metadata vượt `exp` hay không. Theo dõi cả hoạt động cache và giới hạn bảo mật.

| Metric đề xuất | Mục đích |
|---|---|
| `introspection_cache_hit_total` | Số verified cache hits |
| `introspection_cache_miss_total` | Miss vì chưa có/hết hạn/policy đổi |
| `introspection_cache_eviction_total` | Pressure của maximum size/memory |
| `introspection_cache_entry_ttl_seconds` | Phân phối TTL được cấp khi insert |
| `introspection_cache_entry_age_seconds` | Metadata đã cũ bao lâu khi hit |
| `introspection_cache_expired_rejected_total` | Số entry quá hạn bị chặn |
| `introspection_as_requests_total` | AS calls thật, phân loại trust domain |
| `introspection_as_latency_seconds` | Latency p50/p95/p99 |
| `introspection_as_errors_total` | Timeout/DNS/TLS/5xx/protocol errors |
| `introspection_singleflight_waiters` | Mức coalescing theo key |
| `introspection_unique_token_rate` | Dấu hiệu token spray |
| `introspection_revocation_enforcement_lag_seconds` | Revoke → RS deny |
| `cache_invalidation_lag_seconds` | Event → mọi RS nodes nhận và loại entry |
| `authz_domain_denied_total` | Scope đạt nhưng domain ACL deny |

Đây là **metric names gợi ý**, không phải tính năng có sẵn toàn bộ của Spring Security. Thống kê theo **AS logical ID, resource, policy version, region, outcome**; không gắn raw token, HMAC fingerprint đầy đủ, `sub`, email hoặc full URLs làm labels.

### Event audit tối giản

```json
{
  "event": "oauth.introspection.cache",
  "resource_server": "orders-api",
  "as_id": "auth-main",
  "outcome": "verified_hit",
  "policy_version": "v3",
  "entry_age_ms": 1200,
  "remaining_ttl_ms": 8800,
  "request_id": "req-a531"
}
```

**Alert quan trọng:** Cache hit sau token `exp` hoặc cache deadline phải bằng 0; positive TTL vượt policy, invalidation lag hoặc revocation enforcement delay vượt SLO là security incident tiềm tàng, ngay cả khi 5xx của API bằng 0.

## 36. Kiểm thử TTL bằng fake Clock và fake Ticker

**Không test TTL bằng `Thread.sleep(30_000)`**: vừa chậm vừa dễ flaky. Một cache hiệu lực cần hai loại thời gian:

- **Wall clock** `Clock`: so `exp`, tính TTL sau introspection, kiểm absolute deadline.
- **Monotonic ticker** `Caffeine Ticker`: đếm duration expiration trong cache.

### Test kịch bản

```text
Given:
  fake wall clock = 2027-01-01T10:00:00Z
  fake ticker = 0 ns
  AS returns active:true, exp at 10:00:20Z
  maxPositiveTtl = 30s
  safetyMargin = 2s

First introspect T:
  computed TTL = 18s, AS calls = 1

Advance Clock and Ticker by 17s:
  introspect T -> cache hit
  AS calls = 1

Advance both by 1s:
  introspect T -> cache miss; AS called again

At exact token exp (10:00:20Z):
  reject even if cache backend has stale metadata
```

Tùy version thư viện, dùng `FakeTicker`/`Ticker` test implementation hoặc ticker có khả năng điều khiển. **Không phải tên API `FakeTicker` luôn có trong production artifact**; có thể dùng test fixture của Caffeine hoặc tự tạo `Ticker`.

### Boundary

| Clock khi RS nhận token | exp | Kết quả |
|---|---|---|
| `now < exp−margin` | Tương lai | Positive cache bounded |
| `now == exp−margin` | Tương lai rất gần | TTL=0 |
| `now < exp` nhưng trong margin | Tương lai gần | Không cache; request theo validation policy |
| `now == exp` | Bằng nhau | Reject |
| `now > exp` | Quá khứ | Reject |
| `exp` sai type | Unknown | Reject/no-cache theo profile |
| `exp` thiếu | Unknown lifetime | Reject/no-cache theo hợp đồng |
| Wall clock nhảy lùi | Không ổn định | Detect skew; không kéo TTL theo đồng hồ bị lỗi |

**Đừng chỉ advance fake Clock mà kết luận Caffeine expired:** backend expiration dựa vào ticker. Ngược lại, một cache entry còn tồn tại khi Clock vượt exp phải bị reject bởi runtime check.

## 37. Integration tests với raw Bearer và AS stub

Một test `MockMvc` dùng `opaqueToken()` tạo principal giả để test authorization; **nó không gọi introspection**. Để test TTL cache đúng:

1. Gửi `Authorization: Bearer opaque-test-T` **thật qua Spring filter chain**.
2. Dùng `OpaqueTokenIntrospector` hoặc AS HTTP stub với `active:true`, `aud`, `scope`, `exp` rõ.
3. Wiring đúng custom cache wrapper và clock/ticker fake.
4. Assert AS call count; cache hit phải giảm remote call.
5. Assert issuer/audience/tenant/ACL, không chỉ 200.
6. Sau TTL, AS stub đổi `active:false` → request denied.
7. Test AS outage với cache hit còn hạn và cache miss hết hạn, không fail-open.
8. Test invalidation race và cross-node cache nếu có.

### Kịch bản A — Hit rồi expire

```text
t=0:
  GET /api/orders/42 with Bearer T
  AS returns active:true; exp in 600s
  store positive cache for 20s
  AS calls = 1

t=5:
  same request, same trust context
  cache HIT -> AS calls still 1
  domain ACL still runs

t=21:
  cache expired
  AS returns active:false
  request denied, no handler side effect
  AS calls = 2
```

### Kịch bản B — AS outage

```text
t=0:  AS active:true, verified cache until t=20
t=10: AS unavailable; if cache policy permits, entry is usable
t=21: cache expired; no verified fresh response
       => FAIL CLOSED, no authenticated principal
```

**Không tự thay 401/503 thành 200 để “tăng availability”**. HTTP status cụ thể khi AS timeout phụ thuộc entry point/handler, nhưng không có principal hợp lệ thì domain handler không chạy.

### Kịch bản C — Revocation SLO

```text
t=0:  cache T positive for 20s
t=2:  AS revokes T
t=5:  RS may still accept cached T if policy permits 20s window
t=21: RS MUST not reuse the old cache entry
       AS active:false -> deny
```

Nếu security requirement là revoke trong 2 giây, **TTL 20 giây không phù hợp** trừ khi có cơ chế invalidation mạnh thực sự đạt SLO.

## 38. Ma trận 80 test cases cho TTL introspection cache

Đây là **test plan** cần implement ở tầng unit/HTTP integration/fault injection phù hợp. Mã HTTP phụ thuộc application contract; invariant là không cấp sai quyền, không rò token và không dùng entry ngoài deadline.

| # | Tình huống | Kỳ vọng |
|---:|---|---|
| 1 | Active token, exp còn 600s, max TTL 30s | TTL ≤30s |
| 2 | Exp còn 10s, max TTL 30s, margin 2s | TTL ≤8s |
| 3 | Exp còn 2s, margin 2s | TTL=0, không cache |
| 4 | Exp còn 1ms, margin 2s | TTL=0; request hiện tại theo policy |
| 5 | `now == exp` | Reject |
| 6 | `now > exp` | Reject |
| 7 | `exp` NumericDate epoch seconds | Parse đúng |
| 8 | `exp` bị hiểu milliseconds | Test phát hiện |
| 9 | `exp` là `Instant` normalized | Parse đúng |
| 10 | `exp` là string sai schema | Reject |
| 11 | `exp` number fractional | Reject theo strict contract |
| 12 | Thiếu `exp`, AS profile strict | Reject |
| 13 | Thiếu `exp`, AS profile no-cache | Không store |
| 14 | `exp` cực xa và tràn `toNanos` | Bounded TTL/validation |
| 15 | Expire trong khi AS response chậm | Không xác thực khi response về |
| 16 | TTL tính từ trước network call | Test fail, phải tính sau validate |
| 17 | AS response quá hạn | Không insert |
| 18 | Clock advance, ticker đứng yên | Wall-clock guard chặn |
| 19 | Ticker advance, Clock đứng yên | Caffeine eviction đúng |
| 20 | Clock RS chậm 5s so AS | Safety/skew policy |
| 21 | Clock RS nhảy lùi | Không kéo TTL vô hạn |
| 22 | Safety margin làm TTL âm | Clamp về 0 |
| 23 | TTL=0 trong khi `now < exp` | Request có thể valid, nhưng không cache |
| 24 | Fixed TTL 10m khi token exp trong 5s | Security test fail |
| 25 | Sliding `expireAfterAccess` kéo TTL | Security test fail |
| 26 | `expireAfterRead` trả currentDuration | Không gia hạn TTL |
| 27 | AS `active:false` | Không positive cache |
| 28 | AS `active:"true"` sai kiểu | Reject |
| 29 | AS HTTP 500 | Unknown, fail closed |
| 30 | AS timeout | Không cache auth positive giả |
| 31 | AS HTTP 401 vì RS credential | Không suy token expired |
| 32 | AS malformed JSON | Không cache |
| 33 | Missing Bearer | Không introspect, không key null |
| 34 | Malformed Bearer | Không tạo principal |
| 35 | Token scope Orders read | Authority đúng |
| 36 | Scope thiếu ở GET Orders | Authorization deny |
| 37 | Token đúng scope nhưng audience Billing | Deny |
| 38 | Issuer không tin | Deny |
| 39 | Tenant sai | Domain policy deny |
| 40 | Order khác tenant | Không rò data dù cache hit |
| 41 | Raw Bearer token làm key Redis | Security test fail |
| 42 | HMAC fingerprint + trusted namespace | Không lộ token |
| 43 | Rotate HMAC key | Entry cũ không dùng sai |
| 44 | Cùng token AS-A vs AS-B | Namespace tách |
| 45 | Token/AS giống nhau, RS client khác | Không reuse sai context |
| 46 | Orders/Billing audience khác | Không dùng chéo |
| 47 | Policy version v3→v4 | Entry v3 invalid/miss |
| 48 | Client gửi `X-Tenant` tùy ý | Không chọn cache quyền khác |
| 49 | Client gửi `X-Issuer` tùy ý | Không chọn AS khác |
| 50 | 100 requests cùng token trên một node | Bounded single-flight |
| 51 | 100 requests trên 10 nodes | Đo cross-node duplicate misses |
| 52 | AS active:false trong coalesced load | Mọi callers denied |
| 53 | AS timeout trong coalesced load | Không caller có principal giả |
| 54 | 1 triệu token ngẫu nhiên | Rate limit, capacity bounded |
| 55 | Negative cache 1h mọi token rác | Test DoS/policy fail |
| 56 | AS replication lag gây `active:false` tạm | Negative TTL không khóa oan lâu |
| 57 | Unknown error cache như `active:false` | Classification fail |
| 58 | Stale positive khi AS down | Không tự gia hạn |
| 59 | Verified entry còn TTL khi AS down | Dùng theo policy |
| 60 | Revoke trong TTL | Đo enforcement lag |
| 61 | Invalidation tới trước delayed active response | Không stale reinsert |
| 62 | Invalidation event bị mất | TTL vẫn bound |
| 63 | Events đến out of order | Revision/fencing |
| 64 | Redis replica còn entry invalidated | Không khẳng định immediate revoke |
| 65 | Redis trả cache entry quá deadline | RS rejects |
| 66 | Redis PX TTL bị làm tròn lên | Test phát hiện quá `exp` |
| 67 | Redis PEXPIRE mỗi read | Không sliding TTL |
| 68 | Redis outage | Không fake authentication |
| 69 | Cache memory eviction sớm | Chỉ tăng AS miss |
| 70 | RS restart, local cache empty | AS validation bình thường |
| 71 | mTLS-bound token, cert khác | Deny dù cache hit |
| 72 | DPoP proof sai/missing | Deny dù cache hit |
| 73 | Serialize nguyên principal trong `/me` | Privacy test fail |
| 74 | Logs ghi raw token/full fingerprint | Redaction test fail |
| 75 | Metrics tag theo access token | Security/cardinality fail |
| 76 | Job dài hơn access token lifetime | Reauthorization policy |
| 77 | `MockMvc.opaqueToken()` pass nhưng introspector hỏng | Raw Bearer test phát hiện |
| 78 | DSL chain dùng introspector khác cached bean | Wiring test fail |
| 79 | Framework/cache upgrade đổi expiry behavior | Regression fake clock/ticker |
| 80 | Production bật `allowAllIntrospector` | Startup/security test fail |

### Tiêu chí nghiệm thu

```text
For every protected HTTP request:
  no principal from unknown/malformed/inactive credential
  no positive cache usage at/after exp or cache_deadline
  issuer/audience/scope/tenant requirements preserved
  sender proof checked for each bound-token request
  domain ACL/ownership still enforced
  errors/AS outage do not fail-open
  raw tokens and RS credentials absent from logs and responses
```

Test cache phải assert **AS call count, TTL duration, decision và business side effects**, không chỉ một HTTP 200/401. Với quyền thay đổi nhanh, cần đo revocation/authorization freshness ở **từng RS replica**.

## 39. Case study: cache TTL 5 phút làm thu hồi token đến muộn

### Bối cảnh

Một Resource Server dùng opaque token để đọc thông tin đơn hàng. AS hỗ trợ RFC 7662 và cho phép revoke token ngay qua admin console. RS được cấu hình cố định:

```text
Positive cache TTL: 300 seconds
Access token lifetime: 900 seconds
Max acceptable revocation enforcement delay: 15 seconds
Instances: 10 RS replicas
```

**Tất cả số liệu là giả định minh họa.**

### Timeline

```text
10:00:00  RS-1 introspects T: active=true; exp=10:15:00
10:00:00  RS-1 caches T with TTL 300s
10:00:05  Security admin revokes T
10:01:00  Client reuses T, RS-1 cache HIT; request may still succeed
10:03:00  Client reuses T, RS-1 cache HIT; request may still succeed
10:05:00  Cache expires
10:05:01  RS-1 introspects T, AS returns active=false
```

**Tính toán:**

```text
Configured positive TTL:          300s
Revocation at +5s
Potential stale window:           300 - 5 = 295s
Required revoke enforcement SLO:  15s

RESULT: design VIOLATES revoke SLO even if token exp is 15 minutes.
```

### Vì sao `exp` không cứu được?

Token còn 15 phút trước expiration, và cache TTL 5 phút **không vượt `exp`**. Theo giới hạn RFC 7662, điều đó có thể không vi phạm ràng buộc `exp`; **nhưng vẫn vi phạm yêu cầu kinh doanh thu hồi trong 15 giây**. Chuẩn cho phép caching không có nghĩa mọi thời lượng cache đều đáp ứng threat model.

### Cách sửa có căn cứ

1. Chọn positive TTL **≤ một phần của 15s**, trừ ngân sách cho AS propagation và in-flight races; ví dụ chỉ cân nhắc 5s **sau khi đo**.
2. Nếu AS capacity không đáp ứng TTL thấp, thiết kế push invalidation có auth và revision/tombstone, **không** mặc định tăng TTL.
3. Phân loại routes nhạy cảm để dùng shorter/no-cache policy.
4. Xác minh nhiều replicas đồng thời, không chỉ RS-1.
5. Ghi lại scope/audience/tenant context và event-state revision.
6. Test AS state replication: event revoke đã thấy ở primary nhưng replica khác còn active thì TTL ngắn cũng chưa đủ.
7. Alert `revocation_enforcement_delay` vượt SLO, không chỉ AS p99 latency.
8. Không để `refreshAfterWrite` hoặc stale-while-error kéo dài quyền sau revoke.

**Kết luận:** `TTL ≤ exp` là một **giới hạn tối thiểu bắt buộc**, không phải toàn bộ định nghĩa “an toàn”.

## 40. Case study: tối ưu tải AS bằng TTL 20 giây nhưng giữ fail closed

Một hệ thống API nhận **12.000 requests/giây**. Trung bình 15% request thuộc các token chưa có verified cache entry hoặc hết TTL.

```text
API incoming RPS:                 12,000
Cache misses:                     15%
Estimated AS introspection RPS:   1,800
AS baseline capacity:             2,500 RPS
Positive cache TTL cap:           20s
```

Đây là **minh họa capacity**, không phải dự báo chính xác; workload/key reuse, parallel requests, retries, local vs distributed caches và AS service time làm thực tế thay đổi.

### Vấn đề mới: AS outage

AS không khả dụng trong 45 giây. Một số cache entries còn TTL 20 giây, sau đó hết hạn.

**Sai lầm** là bổ sung:

```text
if AS unavailable:
    extend cached active result by 5 minutes
```

Điều này tạo quyền truy cập dựa trên stale metadata nhiều lần dài hơn policy, đặc biệt nếu token bị revoke trong outage.

### Thiết kế đúng hơn

- Cache hit còn trong TTL: có thể sử dụng theo policy.
- Cache miss hoặc entry đã hết hạn: **fail closed**, không tạo principal.
- Circuit breaker và bounded timeout giảm tải AS khi outage.
- Bulkhead/rate limit chống token spray làm AS recovery thất bại.
- Distinguish `dependency_unavailable` với `active:false` trong metrics/client error mapping.
- Khi AS phục hồi, mở lại requests bằng half-open concurrency hạn chế, không dồn backlog retries.
- Cache TTL phải dựa trên `exp` và trusted policy; không dùng maxPositiveTtl cố định nếu token còn vài giây.
- Revalidate domain ACL ở mọi request.
- Đặt AS capacity/HA tương ứng với miss rate mục tiêu trong outage/recovery.

### Bảng so sánh

| Quyết định | Availability | Security correctness |
|---|---|---|
| Cache verified còn TTL | Giảm AS load | Chấp nhận revocation lag có giới hạn |
| Dùng stale cache sau TTL khi AS down | Tăng 200 responses | Có thể fail-open và vượt SLO |
| Fail closed với cache miss | Có thể trả nhiều 5xx/401 | Không cấp quyền thiếu bằng chứng |
| Giảm TTL về 0 | Tăng tải AS | Freshness cao hơn, AS phải đủ capacity |
| Cache + secure invalidation event | Có thể cân bằng tốt hơn | Phụ thuộc event delivery/revision correctness |
| Offline JWT thay opaque | Ít per-request AS call | Revocation/claims freshness có trade-off khác |

**Không có lựa chọn miễn phí**: tăng cache TTL vì availability phải được phê duyệt như một thay đổi threat model, không phải config tuning không cần review.

## 41. Checklist triển khai TTL cache cho introspection

### Authentication và hợp đồng AS

- [ ] Xác định endpoint RFC 7662 và client authentication RS→AS được bảo vệ TLS.
- [ ] Không tự parse opaque token lấy claims để bỏ introspection.
- [ ] Chỉ positive-cache khi AS verified `active:true` và resource policy đạt.
- [ ] Required issuer/trust anchor, audience, exp, scope, tenant được validate trước khi store.
- [ ] Phân biệt token active, inactive, missing, malformed và AS unknown/network errors.
- [ ] `exp` được parse đúng NumericDate seconds hoặc schema normalized có kiểm tra.
- [ ] `now >= exp` từ chối token; không chấp nhận cache qua `exp`.
- [ ] Thiếu `exp` có contract strict/no-cache rõ; không suy infinite lifetime.
- [ ] Kiểm `nbf`/`iat` theo AS profile nếu liên quan.
- [ ] Không gọi AS introspection khi Bearer token không tồn tại.

### TTL và thời gian

- [ ] Max positive TTL có chủ sở hữu policy, không phải random default.
- [ ] TTL tính **sau** khi AS validation hoàn tất, không trước network call.
- [ ] TTL ≤ remaining `exp` trừ safety margin.
- [ ] TTL cũng tuân freshness/authorization/revocation constraints.
- [ ] TTL âm được clamp 0; không ép min positive TTL.
- [ ] Có fake clock tests cho exact `exp` và gần expiration.
- [ ] Có monotonic ticker tests cho cache expire.
- [ ] Không dùng sliding `expireAfterAccess`/`refreshAfterWrite` để gia hạn kết quả cũ vô hạn.
- [ ] Runtime check `cacheDeadline`/`tokenExpiresAt` và policy version trên cache hit.
- [ ] Có drift monitoring và clock synchronization; xử lý clock skew quá ngưỡng.

### Cache key và lưu trữ

- [ ] Không dùng raw Bearer token làm Redis/cache key/metric label.
- [ ] HMAC fingerprint bằng key riêng có lifecycle/rotation.
- [ ] Namespace có AS trust domain, RS/audience/policy context cần thiết.
- [ ] Không lấy context quan trọng từ header/client input chưa xác thực.
- [ ] Entry chỉ giữ metadata đã xác minh và cần thiết, hạn chế PII.
- [ ] Local/distributed cache có size/memory/TTL bounds.
- [ ] Redis dùng ACL, TLS, integrity/encryption theo threat model.
- [ ] Không có cache global giữ `SecurityContext`/Authentication của request cũ.
- [ ] Không serialize nguyên principal ra endpoint `/me`.
- [ ] Có kế hoạch invalidation khi AS secret/key, policy hoặc metadata contract thay đổi.

### Revocation và authorization

- [ ] Có SLO về **revocation enforcement lag**, kiểm nhiều RS replicas.
- [ ] Push invalidation có authenticated provenance và revision/tombstone.
- [ ] Có test stale in-flight response sau revoke event không reinsert.
- [ ] Scope/role/tenant changes có freshness/invalidation policy riêng.
- [ ] Domain ACL/ownership được check ở request hiện tại.
- [ ] mTLS/DPoP sender proof được verify cho request hiện tại dù cache hit.
- [ ] Background jobs/streaming có reauthorization policy rõ.
- [ ] Không coi AS outage là `active:false`/expired nếu không có bằng chứng.
- [ ] Không tạo principal/`SCOPE_...` từ catch-all exceptions.
- [ ] Không tự gia hạn stale cache do outage.

### Tải và vận hành

- [ ] Single-flight hạn chế cache stampede theo token/context trên node.
- [ ] Cross-node duplicate miss rate được đo/giới hạn.
- [ ] Token spray được chống bằng rate limit, bounded queue và capacity.
- [ ] HTTP client có connect/read/overall timeout và circuit breaker/bulkhead có hạn.
- [ ] Negative caching là policy riêng, ngắn/bounded nếu dùng.
- [ ] Unknown/error caching **không trở thành verified positive**.
- [ ] Metrics theo outcome, TTL, age, eviction, cache miss và AS latency.
- [ ] Không log raw token, RS secret, `token=...` introspection body hoặc full cache fingerprints.
- [ ] Có dashboard/alerts cho TTL vượt policy, revoke lag và cache stale access.
- [ ] Có runbook rollback cache config về **deny-safe** behavior.

### Kiểm thử

- [ ] Unit test công thức `min(P, exp−now−S)` với fake clock.
- [ ] Test `exp` absent/sai kiểu/giây vs milliseconds/near boundary.
- [ ] Test cache hit/miss/expiry và no-sliding TTL.
- [ ] Test AS `active:false` không tạo positive entry.
- [ ] Test AS timeout/HTTP 5xx và cache expiry fail closed.
- [ ] Test local concurrency single-flight và token spray unique keys.
- [ ] Test multi-AS/RS/audience/tenant/policy namespace isolation.
- [ ] Test revoke event loss/delay/race/out-of-order.
- [ ] Test Redis TTL precision/replication nếu dùng distributed cache.
- [ ] Test proof-of-possession cho mTLS/DPoP-bound token.
- [ ] Test Raw Bearer → `SecurityFilterChain` → cached introspector → AS stub.
- [ ] Test tenant/object ACL và không business side effect trên request bị từ chối.
- [ ] Test Caffeine/Spring Boot/Security version upgrade bằng regression suite.

## 42. 20 câu hỏi tự kiểm tra

**1. TTL introspection cache có nghĩa token sẽ hết hạn sau TTL không?**

Không. TTL chỉ cho biết RS được phép reuse kết quả introspection bao lâu; `exp` là thời điểm token hết hạn do AS cấp.

**2. RFC 7662 bắt buộc gì nếu introspection response có `exp`?**

Không được cache phản hồi **vượt thời điểm `exp`**. Cache ngắn hơn có thể cần vì revocation/role freshness.

**3. Công thức positive TTL nên xét những yếu tố nào?**

Max TTL theo policy, remaining lifetime tới `exp`, safety margin, freshness và revocation SLO; clamp về 0 khi không còn duration.

**4. Nếu token còn 5 giây trước exp mà max TTL là 60 giây, được cache 60 giây không?**

Không. TTL phải ngắn hơn khoảng còn lại tới exp, trừ safety margin theo policy.

**5. Vì sao phải tính TTL sau khi introspection trả về?**

Thời gian network/AS processing đã trôi. Tính từ trước gọi làm cache sống lâu hơn thông tin đã xác minh.

**6. AS trả `active:true` nhưng không có `exp` thì làm gì?**

Áp AS–RS contract: reject nếu exp required hoặc không cache nếu token active vẫn được chấp nhận. Không suy infinite TTL.

**7. Vì sao `scope` không thể thay domain ACL?**

`SCOPE_orders:read` chỉ là coarse-grained access; không chứng minh caller được đọc mọi order của mọi tenant.

**8. Có nên lưu raw access token làm Redis key không?**

Không. Raw Bearer token là credential; dùng HMAC fingerprint và namespace đáng tin, bảo vệ key/secrets.

**9. Vì sao HMAC(token) đơn lẻ có thể chưa đủ làm cache key?**

Kết quả introspection có thể phụ thuộc AS trust domain, RS caller, resource audience, tenant và policy version.

**10. Positive cache và negative cache khác nhau thế nào?**

Positive chỉ lưu kết quả token verified active trong TTL; negative có thể lưu `active:false` ngắn theo policy, nhưng phải tránh denial oan/DoS và không cache unknown errors.

**11. AS timeout có nghĩa token `active:false` không?**

Không. Token state là **unknown**; fail closed nếu không có verified entry còn hạn được policy cho phép.

**12. Có được gia hạn TTL mỗi lần cache hit không?**

Không cho freshness của introspection. Sliding TTL có thể giữ trạng thái cũ vô hạn và làm revocation không được nhìn thấy.

**13. Nếu cache TTL 30 giây, revoke sẽ được enforce chính xác trong 30 giây không?**

Không bảo đảm. Còn AS propagation, multiple RS replicas, clock skew, in-flight race và domain metadata freshness.

**14. Push invalidation có cho phép cache không có TTL không?**

Không nên. Event loss/delay/reordering có thể làm stale entry; TTL vẫn là fallback bound quan trọng.

**15. Vì sao cache phải chống stale write sau revoke event?**

Một request introspection bắt đầu trước revoke có thể trả `active:true` muộn và ghi lại entry sau khi cache đã invalidate.

**16. Khi token mTLS/DPoP được cache, có thể bỏ kiểm proof request mới không?**

Không. Cached metadata không chứng minh sender hiện tại sở hữu key/certificate.

**17. Caffeine `expireAfterAccess` có phù hợp làm freshness rule chính không?**

Không. Nó có thể kéo dài hạn theo số lượt đọc; dùng fixed-after-verification hoặc per-entry expiry không sliding.

**18. Vì sao fake `Clock` và fake `Ticker` đều cần trong tests?**

`Clock` dùng so wall-clock `exp`; `Ticker` đếm monotonic TTL trong cache backend. Chỉ điều khiển một có thể bỏ sót bug.

**19. `MockMvc.opaqueToken()` có test cache/introspection network thật không?**

Không. Nó tạo principal giả. Cần raw Bearer header + real filter/cache wrapper + mock AS/test introspector.

**20. Metrics quan trọng ngoài hit ratio là gì?**

TTL cấp thực tế, entry age, AS miss/call rates, invalid/unknown outcomes, eviction, stale cache rejections và revocation enforcement delay.

## Ghi nhớ

**TTL cache là giới hạn độ tươi của kết quả xác minh opaque token, không phải hạn sử dụng token hay một cơ chế tự cấp quyền.** RS có thể cache introspection theo RFC 7662 để giảm AS calls nhưng phải **không cache phản hồi vượt `exp`**, tính TTL từ **thời điểm đã xác minh**, đặt max TTL phù hợp security SLO, quản lý clock skew và **không gia hạn TTL theo mỗi cache hit**.

**Chỉ cache dữ liệu đã xác minh từ AS đáng tin, dưới đúng AS/RS/audience/policy context.** Cache key nên dùng HMAC fingerprint thay raw token, local/distributed cache cần size/TTL/invalidation bounds, và expired/unknown results không được biến thành authenticated principal. Revoke/role/tenant changes cần **freshness policy và kiểm thử propagation/races**; request-specific sender proof và domain ACL vẫn phải kiểm riêng.

**Khi AS không khả dụng**, chỉ sử dụng verified entry **còn TTL** nếu policy cho phép; miss/expired entry phải **fail closed**. Một thiết kế đúng được kiểm bằng fake clock/ticker, raw Bearer integration tests, 80 test cases, revocation lag telemetry và business side-effect assertions — không chỉ tỷ lệ cache hit.

### Tài liệu tham khảo

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): Security Considerations, caching stale information, yêu cầu `exp` cache upper bound.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token (Servlet)](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): `OpaqueTokenIntrospector`, principal, scope và custom bean.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token (Reactive)](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/opaque-token.html): `ReactiveOpaqueTokenIntrospector` và reactive integration.
- [Caffeine — Official Repository](https://github.com/ben-manes/caffeine): `Caffeine`, maximum size, variable expiration.
- [Caffeine — `Expiry<K,V>` Java API](https://www.javadoc.io/doc/com.github.ben-manes.caffeine/caffeine/latest/com.github.benmanes.caffeine/com/github/benmanes/caffeine/cache/Expiry.html): `expireAfterCreate`, `expireAfterRead`, `expireAfterUpdate`.
- [Spring Security — HTTP Authorization](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): `SecurityFilterChain`, `hasAuthority`.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation semantics.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer credential protection.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth token security.
- [RFC 8705 — OAuth 2.0 Mutual-TLS / Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705).
- [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449).

**Ghi chú triển khai:** Các ví dụ Java/Caffeine là minh họa kiến trúc, cần dependencies, imports, typed settings, trusted policy validators, key management, test harness và exception mapping phù hợp phiên bản trước khi chạy trong production. Đây là bài học kỹ thuật **STEP 4**, chưa phải vòng **Content QA chuyên sâu STEP 6**.









