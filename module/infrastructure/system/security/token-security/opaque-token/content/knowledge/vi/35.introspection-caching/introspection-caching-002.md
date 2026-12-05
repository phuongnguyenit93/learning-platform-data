# Cache active response trong OAuth 2.0 Token Introspection: hiệu năng, thời hạn và giới hạn an toàn

**Chương:** Introspection caching  
**Bài học:** Cache active response  
**Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
**Ngôn ngữ:** Tiếng Việt

Trong OAuth 2.0, một **opaque access token** thường là chuỗi ký tự mà Resource Server (RS) không thể tự giải mã để xác định trạng thái, quyền và thời hạn. RS gửi token tới **Authorization Server (AS)** thông qua **RFC 7662 Token Introspection**. AS là nguồn xác minh có thẩm quyền đối với trạng thái token. Nếu mọi request đều gọi AS, hệ thống dễ chịu thêm độ trễ, phụ thuộc mạng và áp lực tải. Một cách tối ưu là **cache kết quả introspection tích cực**, tức response cho biết `"active": true`, trong thời gian ngắn có kiểm soát.

Bài này tập trung chính xác vào **cache active response**: khi nào một kết quả `active:true` được lưu, lưu gì, khóa cache ra sao, TTL phải giới hạn bằng gì, vì sao cache có thể tạm chấp nhận token đã bị thu hồi, và làm sao kết hợp Spring Security `OpaqueTokenIntrospector` mà không làm mất cơ chế bảo vệ.

Bối cảnh module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** là hiểu opaque token so với JWT, scope, audience, thời hạn, revocation, caching và khả năng chịu lỗi. Những chủ đề đó xuất hiện ở đây **theo góc nhìn cache**: token `active:true` ở thời điểm introspect **không** đồng nghĩa vĩnh viễn active, không đồng nghĩa đủ quyền cho mọi API và không đồng nghĩa proof-of-possession hợp lệ trên mọi request.

> **Nguyên tắc không được phá:** cached `active:true` chỉ là **bằng chứng xác minh có hạn sử dụng, trong một ngữ cảnh tin cậy xác định**. Nó không thể sống qua token `exp`, không được dùng như quyền vĩnh viễn, không được biến lỗi AS thành “cho qua”, và không thay thế scope/audience/object authorization hay kiểm tra DPoP/mTLS proof của request hiện tại.

**Phạm vi ví dụ:** Spring Boot 3.x, Spring Security 6.x, Java 17+, Servlet Resource Server; HTTP caching và Java Caffeine chỉ là kỹ thuật minh họa. Tên API/constructor có thể khác ở các phiên bản mới; trước triển khai production cần đối chiếu Spring Security/Javadoc và dependency thực tế. Các token, URL, TTL, key và service identities đều là ví dụ.

## Mục tiêu học tập

1. Phân biệt **positive active-response cache** với negative cache, JWT verification cache và HTTP cache thông thường.
2. Đọc `active`, `exp`, `aud`, `scope`, `iss`, `cnf` từ response RFC 7662 và hiểu thời hạn tin cậy.
3. Viết công thức TTL an toàn: giới hạn của AS, RS, token expiry và clock margin.
4. Mô hình hóa cửa sổ chấp nhận token sau revoke, độ trễ AS replicas và cam kết revocation SLA.
5. Thiết kế cache key tránh lộ raw bearer token, tránh dùng lẫn issuer, audience, client và authorization policy.
6. Tách việc cache **token validity evidence** khỏi quyết định authorization trên route/tenant/object.
7. Xây custom `OpaqueTokenIntrospector` decorator và cache Caffeine có expiration theo entry, single-flight và size limits.
8. Xử lý AS unavailable, cache miss, timeout, `active:false`, HTTP 429/503, malformed response theo **fail closed**.
9. Biết giới hạn của cache với sender-constrained mTLS/DPoP, multi-region, multi-tenant và revocation eventing.
10. Đo cache hit/miss, p99, stale revocation, overload, privacy; triển khai test matrix/incident runbook.

---

## 1. Một request introspection diễn ra thế nào?

Client gọi API:

```http
GET /api/orders/123 HTTP/1.1
Host: orders.example.test
Authorization: Bearer <OPAQUE_ACCESS_TOKEN>
```

RS gửi **POST form-urlencoded** đến AS:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <RS_INTROSPECTION_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<FORM_ENCODED_OPAQUE_ACCESS_TOKEN>&token_type_hint=access_token
```

AS có thể phản hồi:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "sub": "subject-orders-42",
  "client_id": "orders-frontend",
  "exp": 1893456900
}
```

`active` là **boolean bắt buộc** trong introspection response theo RFC 7662. `exp`, `scope`, `aud`, `iss`, `sub`, `client_id` là **tùy chọn theo tiêu chuẩn**, nhưng có thể trở thành field bắt buộc theo hợp đồng AS–RS. `exp` khi ở wire là NumericDate tính theo **Unix seconds**, khác với JavaScript milliseconds; Spring adapter có thể chuyển sang `Instant`.

**Đừng dùng status HTTP 200 làm bằng chứng token active**: AS cũng trả HTTP 200 với:

```json
{"active": false}
```

để biểu thị token không hoạt động.

### 1.1. Tại sao cần cache?

Giả sử một RS nhận 1.000 API requests/giây và mỗi request cần introspect. Nếu AS có độ trễ trung bình 50 ms, việc gọi AS sẽ tiêu tốn nhiều kết nối đồng thời, tăng p95/p99 latency và tạo dependency trên mọi request.

Một token được gọi lặp lại 100 lần trong 5 giây có thể sử dụng **một cached active response** nếu contract, TTL và policy cho phép. Tuy nhiên, tối ưu này **chuyển đổi giữa hiệu năng/availability và độ trễ thu hồi quyền**.

### 1.2. Opaque và JWT khác ở đâu trong câu chuyện cache?

| Kiểu token | Phương thức RS xác minh thường gặp | Vấn đề với cache |
| --- | --- | --- |
| **Opaque** | Gọi AS introspection hoặc nguồn tra trạng thái có thẩm quyền | Cache response có thể stale sau revoke |
| **Signed JWT** | Kiểm signature + iss/aud/exp locally; có thể kiểm status bổ sung | JWKS cache khác token-status cache; signature hợp lệ không chứng minh chưa revoked |
| **Opaque sender-constrained** | Introspection **và** proof/certificate của request | Cache token metadata nhưng **không cache proof decision** cho request sau |

Không đồng nhất “cache introspection response” với “cache kết quả JWT signature verification”, và không hạ cấp token mTLS/DPoP thành Bearer vì metadata đã nằm trong cache.

## 2. Active response chứng minh chính xác điều gì?

AS trả `active:true` nghĩa là theo **hợp đồng introspection và trạng thái hiện AS nhìn thấy**, token được coi là active tại thời điểm đó. Nó **không** tự chứng minh:

- RS hiện tại đúng audience.
- Token có đúng scope mà endpoint yêu cầu.
- User có quyền trên `order_id`, tenant hoặc dữ liệu cụ thể.
- Token bound mTLS/DPoP đã được trình bày với proof/certificate hợp lệ trên request hiện tại.
- Token sẽ không bị revoke ngay sau response.
- Token vẫn còn active ở tất cả AS replicas/regions trong sự cố replication.
- Cùng token được phép introspect bởi một RS caller khác hoặc ở tenant khác.

### 2.1. Validity, authorization và proof là ba bước khác nhau

```mermaid
flowchart TD
    R["Request Bearer T"] --> K["Trusted cache key: issuer + RS + policy + HMAC(T)"]
    K --> HIT{"Fresh cached active evidence?"}
    HIT -->|Không| AS["AS Token Introspection"]
    AS --> ACTIVE{"active=true + valid schema?"}
    ACTIVE -->|Không| DENY["Reject / unavailable, no success"]
    ACTIVE -->|Có| SAVE["Validate context, store bounded active evidence"]
    HIT -->|Có| CONTEXT["Re-check current policy / expiry"]
    SAVE --> CONTEXT
    CONTEXT --> POF{"Required sender proof valid on this request?"}
    POF -->|Không| DENY
    POF -->|Có| SCOPE["Check route/method scope"]
    SCOPE --> DOMAIN["Check tenant, ownership and object policy"]
    DOMAIN --> DONE["Authorized business operation"]
```

Trong sơ đồ, “cached active evidence” **không** phải đối tượng `AuthorizationDecision(ALLOW)` toàn cục. Authorization vẫn chạy ở từng request.

### 2.2. Authority từ scope không tự tồn tại mãi

Nếu cache chứa principal có `SCOPE_orders:read`, authority này chỉ được tin **khi token evidence còn hạn và đúng policy version**. Nếu AS revoke token, token expiry tới hạn hoặc RS đổi scope mapping policy, không thể dùng cached authority cũ vô thời hạn.

## 3. Positive cache và negative cache

| Loại | Dữ liệu nguồn | Mục tiêu | Nguyên tắc |
| --- | --- | --- | --- |
| **Positive / active-response cache** | HTTP 200 + `active:true` và metadata đạt contract | Giảm AS calls cho token active lặp lại | TTL chặt, giới hạn `exp`, revocation risk |
| **Negative / inactive cache** | HTTP 200 + `active:false` từ AS đáng tin | Giảm lặp token không hợp lệ | TTL thường rất ngắn, bounded memory |
| **Transport error cache** | Timeout/429/5xx/TLS/error schema | **Không phải token verdict** | Không biến thành active/inactive |
| **Authorization decision cache** | Kết quả `hasAuthority` hoặc object policy | Không đồng nghĩa introspection cache | Nếu tồn tại phải khóa theo resource/action/subject, invalidation riêng |
| **Directory membership cache** | Domain identity/tenant state | Giảm lookup nghiệp vụ | Không cùng source of truth với token status |
| **JWKS cache** | Public keys cho JWT signature | Tối ưu kiểm JWT | Không cung cấp token revocation verdict |

**Phạm vi bài này chỉ lưu verified `active:true`**. Negative cache là một kiến trúc phụ trợ có thể cân nhắc nhưng không nên trộn vào cùng một trạng thái boolean mơ hồ.

### 3.1. Không tạo negative cache từ lỗi AS

```text
AS 200 {"active": false}
    -> verified inactive; deny, optional bounded negative cache.

AS 429 Too Many Requests
    -> verification unavailable; no positive or negative token verdict.

AS 503 / timeout / bad TLS / bad JSON
    -> verification unavailable; fail closed without a fake verdict.
```

Nếu HTTP client chuyển tất cả exception thành `false`, dữ liệu sẽ sai, khách hàng bị từ chối nhầm và outage có thể bị che bởi cache âm dài.

## 4. Điều kiện tối thiểu trước khi cache `active:true`

Một response **chỉ được coi đủ điều kiện cache tích cực** khi:

1. **AS endpoint/caller tin cậy:** HTTPS verified peer, endpoint từ cấu hình server-side, RS caller được AS xác thực/ủy quyền.
2. **Response hợp lệ:** `active` phải là **boolean true**, JSON/protocol đúng, không phải chỉ HTTP 2xx.
3. **Token context đúng:** issuer/audience/token type và metadata bắt buộc theo hợp đồng RS được xác minh.
4. **Expiry biết rõ:** có `exp` tin cậy hoặc hợp đồng TTL riêng; token không ở/qua expiry.
5. **Policy scope đúng:** authorities phát sinh chỉ từ scopes thật và RS allowlist; không tự grant.
6. **Không chứa dữ liệu không được phép:** cached response phải là projection an toàn theo RS caller và privacy contract.
7. **Thời hạn cache hữu hạn:** TTL không vượt token expiry và revocation policy.
8. **Cache key cách ly trust domain:** issuer, RS identity, audience/tenant/policy nếu có thể ảnh hưởng verdict.
9. **Thao tác đọc từ cache vẫn có guard:** expiry/policy version/request proof/route authorization được kiểm.
10. **Có giới hạn tài nguyên:** size, concurrency, memory/serialization, eviction và metrics hợp lý.

Nếu AS trả active true nhưng **audience của token là Billing**, Orders API không được lưu rồi dùng principal ấy như “Orders authorized”. Có thể giữ metadata thô trong một cache cách ly, nhưng **không được phát thành công authentication của Orders**.

### 4.1. RFC 7662 fields optional và contract của RS

| Field | RFC 7662 | Trong cache Orders minh họa | Nếu thiếu |
| --- | --- | --- | --- |
| `active` | Bắt buộc | Phải true | Reject response |
| `iss` | Tùy chọn | Required | Reject theo contract |
| `aud` | Tùy chọn | Required chứa `orders-api` | Reject theo contract |
| `exp` | Tùy chọn | Required để cache | Không cache; nếu Orders bắt buộc exp thì reject |
| `scope` | Tùy chọn | Cần nếu route đòi scope | Không tự grant scope |
| `sub` / `client_id` | Tùy chọn | Cần theo user/workload profile | Reject nếu identity cần cho policy |
| `cnf` | Token profile extension | Required cho bound-token profile | Route bound từ chối khi thiếu |

Không suy từ việc `exp` tùy chọn trong RFC rằng token không có expiry hoặc cached active response được lưu vô hạn.

## 5. Tính TTL cache theo token expiry và chính sách

Đây là **phần quan trọng nhất** của positive caching.

Giả sử:

- `t_now`: thời điểm RS nhận/hoàn tất kết quả introspection theo đồng hồ tin cậy.
- `t_exp`: expiry absolute của token, Unix seconds ở wire.
- `TTL_rs`: giới hạn cache từ chính sách RS, ví dụ 5 giây.
- `TTL_as`: giới hạn cache/response do AS–RS contract quy định, nếu có.
- `margin`: khoảng an toàn trừ clock skew, network delay và timestamp uncertainty.
- `TTL_risk`: thời hạn tối đa do revocation/security policy của resource xác định.

Công thức cận trên:

\[
TTL_{\mathrm{positive}} =
\max\left(0,\min\left(
TTL_{\mathrm{rs}},
TTL_{\mathrm{as}},
TTL_{\mathrm{risk}},
t_{\mathrm{exp}} - t_{\mathrm{now}} - margin
\right)\right)
\]

Chỉ dùng `TTL_as` nếu hợp đồng thật sự có giới hạn đó; **không invent value từ một header không có hiệu lực trong app**. Các giới hạn còn lại cũng phải không âm, hữu hạn.

### 5.1. Ví dụ 1 — token còn lâu, cache tối đa 5 giây

```text
now:             12:00:00 UTC
token expires:   12:15:00 UTC
RS max TTL:      5 seconds
AS contract TTL: 10 seconds
risk max TTL:    8 seconds
safety margin:   1 second

effective positive TTL: min(5,10,8,899) = 5 seconds
```

Đây là quyết định **cache 5 giây**, không phải kéo dài token đến 12:00:05 nếu token đã revoked tại AS trước đó. Cache chỉ có nghĩa RS có thể không hỏi lại AS trong 5 giây được cho phép.

### 5.2. Ví dụ 2 — token sắp hết hạn

```text
now:             12:00:00 UTC
token expires:   12:00:04 UTC
RS max TTL:      30 seconds
AS contract TTL: 30 seconds
risk max TTL:    10 seconds
safety margin:   1 second

effective positive TTL: min(30,30,10,3) = 3 seconds
```

**Sai:** lưu token 30 giây chỉ vì cấu hình cache là 30s.  
**Đúng:** cache tối đa 3 giây, và kiểm `now < exp` trên mỗi lần dùng.

### 5.3. Ví dụ 3 — expiry đã tới

```text
now = 12:00:00 UTC
exp = 12:00:00 UTC

TTL_positive = 0
=> Không phục vụ cached active; token đã hết hạn.
```

Không dùng `<=` hoặc khoảng grace bừa bãi để nhận token tại `now == exp`. Nếu AS và RS có lệch đồng hồ, đồng bộ NTP và trừ safety margin; **không cộng thời gian sau expiry** chỉ để giảm lỗi.

### 5.4. Không nhầm Unix seconds với JavaScript milliseconds

```json
{"active":true,"exp":1893456900}
```

Đây là Unix seconds. Trong Java:

```java
Instant expiry = Instant.ofEpochSecond(1893456900L);
```

Trong JavaScript:

```javascript
const expiryMs = expSeconds * 1000;
const expiresAt = new Date(expiryMs);
```

Nếu đọc `exp` là milliseconds, hệ thống sẽ tính expiry sai nghiêm trọng. Cần test số liệu và boundary.

### 5.5. `exp` vắng mặt: cache hay không?

RFC 7662 không bắt buộc `exp`, vì vậy có hệ thống hợp lệ trả `active:true` không có `exp`.

Hai chính sách:

- **Khuyến nghị cho API nhạy cảm:** nếu thiếu `exp`, **không positive-cache**; nếu hợp đồng yêu cầu expiry, **reject token**.
- **Chỉ khi có AS–RS contract rõ:** cho phép very-short TTL dựa trên nguồn authoritative khác, biết token type/lifecycle, revocation window và loại route; có security review/test. Không coi token “active vô thời hạn”.

**Không dùng một số mặc định 24 giờ** chỉ để lấp chỗ thiếu `exp`.

## 6. Đồng hồ, deadline và tính thời hạn tin cậy

Một hệ thống phân tán có **wall clock** và **monotonic clock**:

- `Instant.now()`/Unix seconds dùng để so với `exp` tuyệt đối.
- Monotonic time dùng để đo khoảng TTL, timeout, latency và cache eviction mà ít chịu ảnh hưởng thay đổi wall-clock.
- Caffeine dùng ticker monotonic cho expiration nội bộ; vẫn nên kiểm **absolute expiry** của token khi trả cached evidence.

### 6.1. Vấn đề clock skew

Nếu AS và RS lệch đồng hồ 2 giây, cached token gần expiry có thể bị nhận quá hạn. Margin 1 giây **không đủ** nếu skew 2 giây. Chọn margin từ SLO về clock sync/delay, không chọn tùy hứng.

### 6.2. Response transit time

AS có thể introspect tại `t1`, RS nhận response tại `t2` sau network latency. Nếu TTL được tính từ `t1` nhưng cache entry tạo ở `t2`, cần trừ elapsed transit (hoặc dùng `exp-now` tại thời điểm cache insertion). Không kéo dài “đã được xác minh cách đây 2 giây” thành “mới được xác minh ngay bây giờ” nếu revocation freshness nghiêm ngặt.

### 6.3. Giới hạn response lifetime bằng timestamp tuyệt đối

Thay vì lưu mỗi `duration=5s`, nên giữ:

```text
verified_at = 2026-12-05T03:00:00Z
cache_until = 2026-12-05T03:00:05Z
token_exp   = 2026-12-05T03:01:00Z
policy_version = v7
trusted_as = auth-prod
rs_identity = orders-rs
```

Trên cache hit, kiểm `now < cache_until` và `now < token_exp`, cache key đúng context. Điều này làm guard rõ ràng ngay cả khi cache backend chưa dọn entry.

## 7. Revocation làm cache active trở nên stale ra sao?

Giả sử token T active lúc 10:00:00, RS lưu verdict trong 10 giây. AS revoke T lúc 10:00:03. Nếu RS nhận request thứ hai lúc 10:00:05, **cached `active:true` còn hạn theo cache policy nhưng khác nguồn trạng thái mới của AS**.

```mermaid
sequenceDiagram
    autonumber
    participant CL as Client
    participant RS as Resource Server
    participant AS as Authorization Server
    participant DB as Token State

    CL->>RS: Bearer T (10:00:00)
    RS->>AS: POST introspect T
    AS->>DB: Read T
    DB-->>AS: active=true
    AS-->>RS: active=true, exp=10:15
    Note over RS: Cache positive TTL = 10s
    AS->>DB: Revoke T (10:00:03)
    DB-->>AS: Commit revoked
    CL->>RS: Bearer T (10:00:05)
    Note over RS: Cached active still fresh until 10:00:10
    RS-->>CL: Có thể authorize nếu mọi policy khác đạt
    CL->>RS: Bearer T (10:00:11)
    RS->>AS: Re-introspect sau TTL
    AS-->>RS: active=false
    RS-->>CL: Reject token
```

**Ý nghĩa:** cache `active:true` có thể làm **revocation enforcement trễ tối đa xấp xỉ TTL** trong điều kiện AS consistency tốt và thời điểm revoke ngay sau lần introspect. Thực tế độ trễ còn có **AS read replica lag, event propagation, clock error, network/retry, RS instances/regions và queue processing**.

### 7.1. Không hứa “revoke ngay lập tức” nếu dùng positive cache

Nếu chính sách yêu cầu revoke dưới 1 giây, cache 30 giây **mâu thuẫn** trừ khi có **invalidation push** đáng tin cậy và enforcement chặt. Chọn TTL theo business/security risk appetite, không chỉ theo p99.

### 7.2. Mô hình độ trễ thu hồi

Một cận trên thực nghiệm có thể mô tả:

\[
L_{\mathrm{revoke}} \approx
L_{\mathrm{AS\ state}} +
L_{\mathrm{replica}} +
L_{\mathrm{RS\ cache}} +
L_{\mathrm{invalidation}}
\]

Đây là **khung phân tích**, không phải công thức tổng quát có thể cộng mọi thành phần một cách máy móc: propagation/caching có thể diễn ra song song, và phân phối độ trễ phụ thuộc topology. Phải **đo end-to-end từ lúc commit revoke đến lúc mọi RS từ chối**.

### 7.3. AS replica stale

Dù RS cache chỉ 2 giây, nếu AS replica trả `active:true` thêm 60 giây sau revoke, RS có thể tiếp tục “refresh” cache stale verdict. **Giảm RS TTL không tự giải quyết AS consistency**. Đối với revocation nhạy cảm, AS phải có read-after-write/strong-consistency hoặc invalidation design phù hợp.

## 8. Chọn TTL theo loại API và nguy cơ

Không có một con số chung cho mọi API.

| Mô hình/route | TTL positive minh họa | Rủi ro cần đánh giá |
| --- | --- | --- |
| Nội dung read-only ít nhạy cảm | Ngắn, có thể vài giây đến hàng chục giây nếu policy cho phép | Cache giảm tải, revoke lag lớn hơn |
| Orders chứa dữ liệu khách hàng | TTL thấp hơn, kiểm ownership độc lập | Token bị lộ còn usable trong cache window |
| Billing/payment initiation | Very short TTL hoặc introspect thường xuyên | AS latency/availability phải đáp ứng |
| Endpoint đổi mật khẩu hoặc quyền | Có thể yêu cầu fresh check/reauthorization | Revocation/suspension có hiệu lực kịp thời |
| mTLS/DPoP-bound token | Có thể cache metadata `cnf` theo TTL | **Vẫn kiểm proof/cert từng request** |
| Machine-to-machine high-throughput | TTL theo access-token lifecycle và revoke SLA | Single-flight/capacity/AS quotas |
| Multi-region deployment | TTL và invalidation xuyên regions theo SLA | Split brain, stale replicas, async events |

Những giá trị là **minh họa chính sách**, không phải tiêu chuẩn. Một route có `risk max TTL = 0` không nên positive-cache, dù các route khác dùng 5 giây.

## 9. Cache key: cùng token nhưng khác ngữ cảnh phải khác entry

Một key chỉ là raw token:

```text
redis["tok_ABC123"] = {"active": true, "scope": "orders:read"}
```

là **không phù hợp** vì raw bearer token bị lộ qua key listing, monitoring, backup, logs hoặc incident dumps.

Một key là `SHA256(raw_token)` giảm nhìn thấy trực tiếp nhưng vẫn có rủi ro liên kết/correlation và có thể không đủ khi token entropy thấp. Nên sử dụng **HMAC-SHA256 với secret riêng**, cùng trusted namespace:

```text
cache_key =
    trusted_issuer_id + ":" +
    resource_server_identity + ":" +
    expected_audience + ":" +
    token_profile + ":" +
    policy_version + ":" +
    HEX(HMAC_SHA256(local_cache_secret, raw_opaque_token))
```

### 9.1. Vì sao có các thành phần namespace?

| Thành phần | Ngăn lỗi gì? |
| --- | --- |
| Trusted issuer ID | Không dùng token của AS A ở AS B |
| RS introspection caller identity | AS có thể trả metadata khác theo caller authorization |
| Expected audience/resource | Không dùng verdict Orders tại Billing |
| Tenant/profile context | Không reuse principal user ở workload hoặc tenant khác |
| Validator/policy version | Không dùng authorities đã map theo chính sách cũ |
| HMAC token digest | Không lộ raw token qua cache key |
| Deployment/environment | Không dùng cache dev/staging ở production |

**Không lấy issuer/tenant/audience cho cache key từ header chưa kiểm chứng**. Giá trị namespace phải đến từ server-side trusted routing/config hoặc policy đã xác minh.

### 9.2. HMAC key cũng cần bảo vệ và rotation

Cache HMAC secret phải được giữ trong secret manager, có ACL, rotation và domain separation. Không dùng client secret của AS làm HMAC secret chỉ vì tiện. Khi thay HMAC secret, old entries có thể trở thành unreachable; cần cơ chế flush/rolling cutover kiểm soát, không fallback sang raw token keys.

### 9.3. Không lưu full token trong entry

Ngay cả khi key được HMAC, value:

```json
{
  "raw_token": "<OPAQUE_TOKEN>",
  "active": true
}
```

vẫn làm lộ credential. Chỉ cache **verified minimal metadata** cần dùng; đừng cache HTTP Authorization headers, Basic caller credential, request logs hoặc full PII/AS response nếu không cần.

## 10. Nên cache metadata nào?

Một RS Orders cần các dữ liệu sau theo AS contract:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "sub": "orders-subject-42",
  "exp": 1893456900
}
```

Trong cache, có thể giữ một **immutable verified snapshot**:

```text
CachedActiveEvidence:
    issuer              = trusted AS issuer
    audience            = orders-api
    subject             = resource-scoped subject ID
    scopes              = [orders:read]
    tokenExpiresAt      = Instant(1893456900 seconds)
    verifiedAt          = trusted timestamp
    cacheUntil          = verifiedAt + effective TTL
    validationPolicy    = v7
```

Không nhất thiết phải lưu lại `active:true` như một field riêng nếu type cache entry **chỉ đại diện verdict positive đã được xác minh** và không thể được tạo từ errors.

### 10.1. Metadata tối thiểu không có nghĩa cắt bỏ kiểm bảo mật

Nếu token profile là mTLS/DPoP, `cnf` cần được giữ/cung cấp để **request-level sender proof verifier** so sánh. Không được xóa `cnf` rồi chấp nhận token như Bearer thuần để “giảm dữ liệu”.

### 10.2. Tránh mutable principal dùng chung

Một `OAuth2AuthenticatedPrincipal` có thể chứa mutable nested maps/collections. Nếu cache giữ reference và một component downstream sửa attributes, request khác có thể nhận dữ liệu đã bị thay đổi. Tạo snapshot với **defensive copies** cho collections/nested structures hoặc immutable type-safe model.

### 10.3. Scope và quyền nghiệp vụ

Cache `scope=orders:read` không cấp quyền đọc mọi order. `hasAuthority("SCOPE_orders:read")` chạy tại route, còn kiểm order owner/tenant nằm ở business service. Nếu policy mapping scope thay đổi, cache key phải chứa policy version hoặc áp validation/mapping mới trên mỗi cache hit.

## 11. Ba chiến lược đặt cache trong Spring Security

```text
Strategy A — cache AS-backed introspection result only:
    AS-backed Introspector -> Caching decorator -> Policy validator
    Pros: metadata cache reusable khi policy cập nhật
    Cons: phải validate policy trên mỗi cache hit

Strategy B — cache validated principal theo resource:
    AS-backed Introspector -> Policy validator -> Caching decorator
    Pros: cache hit nhanh hơn
    Cons: cache key/version phải phản ánh policy; token-profile constraints riêng

Strategy C — cache final "ALLOW" authorization decision:
    Not equivalent to introspection caching
    High risk: action/resource/tenant/ownership/revocation changes
    Avoid unless mô hình hóa đầy đủ context và invalidation.
```

Bài này ưu tiên **Strategy B** cho một Orders RS có issuer/audience/profile/policy cố định: cache principal **đã validate** nhưng **luôn** chạy route/method/object checks và sender proof checks mỗi request. Khi policy đổi, tăng `policyVersion` hoặc invalidate tất cả entries.

### 11.1. Không dùng một property không tồn tại như biện pháp bảo vệ

Ví dụ dưới đây **không phải một property caching built-in bảo đảm có hiệu lực** cho mọi Spring Boot/Spring Security:

```properties
spring.security.oauth2.resourceserver.opaquetoken.cache-ttl=30s
```

Spring Boot có built-in keys tiêu biểu để cấu hình AS introspection URI, client-id và client-secret. Positive caching cần **cache decorator/adapter cụ thể** hoặc cơ chế caching do ứng dụng thực sự wire. Không chỉ khai báo `cache-ttl` trong YAML rồi tưởng đã có revocation SLA.

### 11.2. Cache theo một `OpaqueTokenIntrospector` decorator

```mermaid
flowchart TD
    F["BearerTokenAuthenticationFilter"] --> P["OpaqueTokenAuthenticationProvider"]
    P --> C["CachedActiveIntrospector"]
    C --> CACHE[("Bounded Caffeine cache")]
    CACHE -->|hit, fresh| PRINCIPAL["Verified minimal principal"]
    CACHE -->|miss| D["Trusted AS-backed delegate"]
    D -->|"RFC 7662 POST"| AS["Authorization Server"]
    AS --> D
    D --> V["Validate active + issuer + aud + exp + profile + scopes"]
    V -->|success| CACHE
    V -->|failure| DENY["Throw; no positive cache"]
    PRINCIPAL --> P
    P --> AUTHZ["Route/method/object policy per request"]
```

Ưu tiên để Spring Security xử lý HTTP token extraction, authentication provider và `SecurityContext`. Custom decorator chỉ bổ sung **cache active evidence**; không tự viết lại toàn bộ security filter.

## 12. Thêm thư viện cache và các property ứng dụng

Một lựa chọn phổ biến là **Caffeine** cho cache cục bộ trong JVM. Đây là thư viện bổ sung; Spring Boot/Security **không tự cache mọi introspection active response** chỉ nhờ ba properties opaque-token.

Ví dụ dependency Maven:

```xml
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-security</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
  </dependency>
  <dependency>
    <groupId>com.github.ben-manes.caffeine</groupId>
    <artifactId>caffeine</artifactId>
  </dependency>
</dependencies>
```

Sử dụng phiên bản Caffeine do dependency management phù hợp với ứng dụng quản lý. Với Java 17+, Caffeine 3.x là một lựa chọn, nhưng nên đối chiếu API cụ thể của phiên bản đã khóa.

### 12.1. application.yml

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-rs
          client-secret: ${OAUTH2_RS_INTROSPECTION_SECRET}

app:
  security:
    introspection-cache:
      enabled: true
      max-ttl: 5s
      safety-margin: 1s
      max-entries: 10000
      expected-issuer: https://auth.example.test
      expected-audience: orders-api
      policy-version: v7
      # Cache HMAC key lấy riêng từ secret manager, không commit key.
```

**`app.security.introspection-cache.*` là namespace TỰ ĐỊNH NGHĨA của ứng dụng**. Những keys này **không có hiệu lực** cho đến khi có `@ConfigurationProperties`/validator, bean và Caffeine wiring thực sự sử dụng chúng. `enabled:true` không phải “Spring tự bật cache”.

### 12.2. Mục tiêu của cache entry

Một entry tốt cần đủ thông tin để đánh giá lại trên cache hit:

```java
import java.time.Instant;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;

record ActiveEvidence(
    OAuth2AuthenticatedPrincipal principal,
    Instant tokenExpiresAt,
    Instant cacheUntil,
    boolean cacheable
) {}
```

- `principal` là một snapshot đã validate và tối thiểu dữ liệu.
- `tokenExpiresAt` dùng bảo vệ expiry tuyệt đối.
- `cacheUntil` là deadline của **bằng chứng active**; không nhất thiết bằng `exp`.
- `cacheable` chỉ ra entry có đủ TTL dương để giữ lại hay không. Một token gần expiry vẫn có thể được xác minh **cho request hiện tại** nhưng không đáng cache.

Không để entry chứa raw bearer token hoặc AS client secret.

## 13. Java: cache decorator `OpaqueTokenIntrospector`

Đây là **một implementation hướng dẫn có thể điều chỉnh** cho Servlet Spring Security 6.x và Caffeine 3.x. Nó chủ động chọn hợp đồng Orders:

- Delegate là **AS-backed introspector** đã xác minh `active:true`; AS 429/503/`active:false` gây exception, **không trả principal hợp lệ**.
- Token phải có `iss` đúng, `aud` chứa Orders và `exp` ở tương lai.
- Ví dụ chỉ chấp nhận **Bearer-only**; nếu `cnf` hiện diện, từ chối để không bỏ sender-binding proof.
- Scope được parse, intersection với Orders allowlist; không copy roles từ delegate.
- `maxTtl` đã là **giá trị nhỏ nhất** giữa AS contract limit, RS cache budget và risk limit.
- Cache local bounded, per-key load qua Caffeine `Cache.get`; exceptions không thành cached active entry.
- HMAC secret được inject riêng, đủ entropy, không xuất hiện trong logs.
- Clock guard vẫn kiểm khi cache hit, kể cả cache engine chưa evict entry.

### 13.1. Mã Java

```java
import java.security.GeneralSecurityException;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.DateTimeException;
import java.util.ArrayList;
import java.util.Base64;
import java.util.Collection;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.Expiry;

import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class CachedActiveOrdersIntrospector
        implements OpaqueTokenIntrospector {

    private static final Set<String> ALLOWED_SCOPES =
        Set.of("orders:read", "orders:write");

    private final OpaqueTokenIntrospector delegate;
    private final Cache<String, ActiveEvidence> cache;
    private final Clock clock;
    private final Duration maxTtl;
    private final Duration safetyMargin;
    private final String expectedIssuer;
    private final String expectedAudience;
    private final String cacheNamespace;
    private final byte[] hmacKey;

    public CachedActiveOrdersIntrospector(
            OpaqueTokenIntrospector delegate,
            Clock clock,
            String expectedIssuer,
            String expectedAudience,
            String rsCallerIdentity,
            String policyVersion,
            Duration maxTtl,
            Duration safetyMargin,
            long maxEntries,
            byte[] hmacKey) {

        this.delegate = Objects.requireNonNull(delegate);
        this.clock = Objects.requireNonNull(clock);
        this.expectedIssuer = Objects.requireNonNull(expectedIssuer);
        this.expectedAudience = Objects.requireNonNull(expectedAudience);
        this.maxTtl = Objects.requireNonNull(maxTtl);
        this.safetyMargin = Objects.requireNonNull(safetyMargin);
        this.hmacKey = Objects.requireNonNull(hmacKey).clone();

        if (expectedIssuer.isBlank() || expectedAudience.isBlank()
                || rsCallerIdentity == null || rsCallerIdentity.isBlank()
                || policyVersion == null || policyVersion.isBlank()) {
            throw new IllegalArgumentException(
                "Trusted issuer, audience, caller and policy required");
        }
        if (maxTtl.isNegative()
                || maxTtl.compareTo(Duration.ofHours(1)) > 0
                || safetyMargin.isNegative()
                || maxEntries <= 0 || this.hmacKey.length < 32) {
            throw new IllegalArgumentException(
                "Invalid cache bounds or HMAC key");
        }

        // Các phần namespace từ trusted SERVER configuration,
        // không lấy từ X-Issuer, X-Tenant hay raw client headers.
        this.cacheNamespace = String.join(":",
            expectedIssuer, rsCallerIdentity,
            expectedAudience, "bearer-only", policyVersion);

        this.cache = Caffeine.newBuilder()
            .maximumSize(maxEntries)
            .expireAfter(new Expiry<String, ActiveEvidence>() {

                @Override
                public long expireAfterCreate(
                        String key, ActiveEvidence value,
                        long currentTime) {
                    if (!value.cacheable()) {
                        return 0L;
                    }
                    Duration remaining = Duration.between(
                        clock.instant(), value.cacheUntil());
                    return remaining.isNegative()
                        ? 0L : remaining.toNanos();
                }

                @Override
                public long expireAfterUpdate(
                        String key, ActiveEvidence value,
                        long currentTime, long currentDuration) {
                    // Cache example không refresh entry khi read/update.
                    return currentDuration;
                }

                @Override
                public long expireAfterRead(
                        String key, ActiveEvidence value,
                        long currentTime, long currentDuration) {
                    // Sliding TTL sẽ kéo dài stale verdict: KHÔNG làm.
                    return currentDuration;
                }
            })
            .build();
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        if (token == null || token.isBlank()) {
            throw new BadOpaqueTokenException("Empty access token");
        }

        String cacheKey = cacheNamespace + ":" + hmacDigest(token);

        // Caffeine Cache.get() tải một key atomically trong
        // cùng JVM, giúp gom đồng thời cùng-token cache misses.
        // AS errors/active:false khiến delegate throw; KHÔNG cache.
        ActiveEvidence entry = cache.get(
            cacheKey, ignored -> loadVerifiedActive(token));

        Instant now = clock.instant();

        // Bảo vệ tuyệt đối dù Caffeine eviction có delay.
        if (!now.isBefore(entry.tokenExpiresAt())) {
            cache.asMap().remove(cacheKey, entry);
            throw new BadOpaqueTokenException("Token expired");
        }

        // Nếu wall clock đổi hoặc entry stale bất thường,
        // remove và yêu cầu AS xác minh LẠI; không dùng cached active.
        if (entry.cacheable() && !now.isBefore(entry.cacheUntil())) {
            cache.asMap().remove(cacheKey, entry);
            ActiveEvidence fresh = loadVerifiedActive(token);
            if (!clock.instant().isBefore(fresh.tokenExpiresAt())) {
                throw new BadOpaqueTokenException("Token expired");
            }
            return fresh.principal();
        }

        // Nếu TTL quá ngắn để cache, entry.cacheable=false.
        // expireAfterCreate=0, nhưng request vừa được AS xác minh
        // vẫn dùng principal miễn token chưa hết hạn.
        return entry.principal();
    }

    private ActiveEvidence loadVerifiedActive(String token) {
        // Delegate chỉ trả principal nếu RFC 7662 active=true.
        OAuth2AuthenticatedPrincipal verified =
            delegate.introspect(token);

        if (verified == null) {
            throw new BadOpaqueTokenException("No verified principal");
        }

        Object rawIssuer = verified.getAttribute("iss");
        if (!(rawIssuer instanceof String issuer)
                || !expectedIssuer.equals(issuer)) {
            throw new BadOpaqueTokenException("Wrong issuer");
        }

        if (!audienceMatches(
                verified.getAttribute("aud"), expectedAudience)) {
            throw new BadOpaqueTokenException("Wrong audience");
        }

        Instant expiresAt = parseExpiry(
            verified.getAttribute("exp"));

        Instant now = clock.instant();
        if (expiresAt == null || !now.isBefore(expiresAt)) {
            throw new BadOpaqueTokenException(
                "Missing or expired exp");
        }

        // Bearer-only illustrative contract.
        // mTLS/DPoP require another proof-aware pipeline.
        if (verified.getAttribute("cnf") != null) {
            throw new BadOpaqueTokenException(
                "Bound token requires sender proof");
        }

        String subject = stringOrNull(verified.getAttribute("sub"));
        String clientId = stringOrNull(
            verified.getAttribute("client_id"));
        String name = subject != null ? subject : clientId;

        if (name == null) {
            throw new BadOpaqueTokenException(
                "Principal identity unavailable");
        }

        Set<String> granted = parseScopes(
            verified.getAttribute("scope"));

        Set<String> resourceScopes = new LinkedHashSet<>();
        List<GrantedAuthority> authorities = new ArrayList<>();
        for (String scope : ALLOWED_SCOPES) {
            if (granted.contains(scope)) {
                resourceScopes.add(scope);
                authorities.add(
                    new SimpleGrantedAuthority("SCOPE_" + scope));
            }
        }

        // Immutable-value projection. Không copy full AS JSON,
        // email, username, jti hay delegate ROLE_ADMIN.
        Map<String, Object> attrs = new LinkedHashMap<>();
        attrs.put("iss", expectedIssuer);
        attrs.put("aud", List.of(expectedAudience));
        attrs.put("exp", expiresAt);
        attrs.put("scope", String.join(" ", resourceScopes));
        if (subject != null) {
            attrs.put("sub", subject);
        } else {
            attrs.put("client_id", clientId);
        }

        OAuth2AuthenticatedPrincipal minimal =
            new DefaultOAuth2AuthenticatedPrincipal(
                name, attrs, authorities);

        // Validity của token và cache là hai thời hạn KHÁC nhau.
        Duration leftMinusMargin = Duration.between(
            now, expiresAt.minus(safetyMargin));

        boolean eligible = !leftMinusMargin.isNegative()
            && !leftMinusMargin.isZero();

        Duration ttl = eligible
            ? minDuration(maxTtl, leftMinusMargin)
            : Duration.ZERO;

        Instant cacheUntil = now.plus(ttl);
        return new ActiveEvidence(
            minimal, expiresAt, cacheUntil, !ttl.isZero());
    }

    private static Duration minDuration(Duration a, Duration b) {
        return a.compareTo(b) <= 0 ? a : b;
    }

    private static String stringOrNull(Object value) {
        return value instanceof String s && !s.isBlank()
            ? s : null;
    }

    private static boolean audienceMatches(
            Object raw, String expected) {
        if (raw instanceof String s) {
            return expected.equals(s);
        }
        if (raw instanceof Collection<?> values) {
            return values.stream().anyMatch(
                v -> v instanceof String s && expected.equals(s));
        }
        return false;
    }

    private static Instant parseExpiry(Object raw) {
        if (raw instanceof Instant instant) {
            return instant;
        }
        try {
            if (raw instanceof Long seconds) {
                return Instant.ofEpochSecond(seconds);
            }
            if (raw instanceof Integer seconds) {
                return Instant.ofEpochSecond(seconds.longValue());
            }
        } catch (DateTimeException e) {
            throw new BadOpaqueTokenException(
                "Invalid expiry");
        }
        return null;
    }

    private static Set<String> parseScopes(Object raw) {
        if (raw == null) {
            return Set.of();
        }
        Set<String> result = new LinkedHashSet<>();
        if (raw instanceof String s) {
            if (s.isBlank()) {
                return result;
            }
            for (String part : s.trim().split(" +")) {
                checkScope(part);
                result.add(part);
            }
            return result;
        }
        if (raw instanceof Collection<?> values) {
            for (Object item : values) {
                if (!(item instanceof String part)) {
                    throw new BadOpaqueTokenException(
                        "Invalid scope representation");
                }
                checkScope(part);
                result.add(part);
            }
            return result;
        }
        throw new BadOpaqueTokenException(
            "Unsupported scope type");
    }

    private static void checkScope(String scope) {
        // Hẹp theo naming contract Orders, KHÔNG phải
        // toàn bộ cú pháp scope-token hợp lệ RFC 6749.
        if (!scope.matches("[A-Za-z0-9:._-]+")) {
            throw new BadOpaqueTokenException(
                "Invalid scope syntax");
        }
    }

    private String hmacDigest(String rawToken) {
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(hmacKey, "HmacSHA256"));
            byte[] digest = mac.doFinal(
                rawToken.getBytes(java.nio.charset.StandardCharsets.UTF_8));
            return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(digest);
        } catch (GeneralSecurityException e) {
            // Không log rawToken hoặc secret.
            throw new IllegalStateException(
                "Cache key derivation unavailable", e);
        }
    }
}
```

### 13.2. Những điều code này **cố ý không làm**

- Không đọc HTTP token từ request; Spring Security Bearer filter làm việc đó.
- Không tự tạo một **AuthorizationManager** mặc định allow nếu cache hit.
- Không lưu raw bearer token trong cache key/value.
- Không cache `active:false`, HTTP 429/503/timeout hoặc exception.
- Không coi token thiếu `exp` hợp lệ để cache; theo **hợp đồng Orders** của ví dụ, token thiếu `exp` bị từ chối.
- Không triển khai distributed cache/AS replica consistency; đây là **in-process** Caffeine.
- Không validate mTLS/DPoP proof; bound token bị **từ chối** trong Bearer-only profile.
- Không có caller/transport timeouts vì chúng thuộc AS-backed delegate HTTP client.
- Không dùng Caffeine cache của một RS khác hoặc một issuer khác.
- Không định nghĩa policy theo mỗi URL/object trong cache; route/object authorization tiếp tục chạy mỗi request.
- Không log HMAC digest như token fingerprint.
- Không claim interface/constructor tương thích mọi Spring Security phiên bản.
- Khi `maxTtl=Duration.ZERO`, đây là **chế độ không positive-cache**: delegate vẫn xác minh token cho request hiện tại, nhưng entry có expiration bằng 0 và không được giữ để sử dụng ở request sau. Không nhầm tắt cache với cho phép token không cần introspection.

### 13.3. Mã này không giả định Caffeine tự hiểu token expiry

`expireAfterCreate` nhận entry đã có `cacheUntil`, rồi biến thành nanoseconds cho ticker nội bộ. `expireAfterRead` **không gia hạn TTL**. Nếu cache API version đổi, không thay bằng `expireAfterAccess(30s)` bừa bãi: **sliding expiration** có thể kéo dài một verdict active rất lâu chỉ vì token được dùng liên tục.

### 13.4. Cạnh tranh giữa cache eviction và đồng hồ

Ngay cả sau khi Caffeine trả entry, code kiểm lại `now < exp` và `now < cacheUntil`. Nếu entry không còn hợp lệ, remove theo **key + value** và gọi lại delegate khi thích hợp. Một token gần expiry có thể dùng cho request vừa introspect nhưng **không được giữ làm cached active** khi TTL không còn dương.

### 13.5. Khi AS không trả `exp`

Code ví dụ **reject** vì Orders contract bắt buộc expiry; đây **không phải yêu cầu bắt buộc của mọi RFC 7662 response**. Nếu kiến trúc cho phép token không có `exp`, nên tách:
- Lớp xác thực token theo AS response (có thể thành công cho request hiện tại).
- Lớp cache policy trả `no-cache` khi không có bằng chứng expiry.
- Không dùng expiry mặc định vô hạn.

### 13.6. Ưu tiên structured type và input bounds

Code tập trung vào cache semantics, không trình bày mọi hardening. Production cần thêm: token/header length bounds trước introspection; JSON response maximum size; strict metadata schema normalization; audience/issuer allowlist; trust CA; AS caller auth; metric-safe errors; cache/clock test, dependency resilience và lifecycle của cache-HMAC key.

## 14. Đăng ký decorator trong Spring Security

Khi dùng custom `OpaqueTokenIntrospector`, một số Spring Boot auto-configuration sẽ **rút lui** đối với bean cùng kiểu. Vì vậy hãy **tạo AS-backed delegate rõ ràng**.

Ví dụ dành cho **những bản Spring Security 6.x còn hỗ trợ constructor sau**:

```java
import java.time.Clock;
import java.time.Duration;
import java.nio.charset.StandardCharsets;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.NimbusOpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

@Configuration
class OpaqueIntrospectionConfig {

    @Bean
    OpaqueTokenIntrospector opaqueTokenIntrospector(
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
            String endpoint,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String clientId,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String clientSecret,
            @Value("${OAUTH2_CACHE_HMAC_SECRET}")
            String cacheKeySecret) {

        OpaqueTokenIntrospector delegate =
            new NimbusOpaqueTokenIntrospector(
                endpoint, clientId, clientSecret);

        // Mã demo: secret phải được cấp từ secret manager;
        // không commit literal, phải đủ entropy thực và rotation.
        byte[] hmacKey = cacheKeySecret.getBytes(
            StandardCharsets.UTF_8);

        return new CachedActiveOrdersIntrospector(
            delegate,
            Clock.systemUTC(),
            "https://auth.example.test",
            "orders-api",
            clientId,
            "v7",
            Duration.ofSeconds(5),
            Duration.ofSeconds(1),
            10_000L,
            hmacKey);
    }
}
```

**Lưu ý compatibility:** một số phiên bản mới có thể thay thế/deprecate `NimbusOpaqueTokenIntrospector` bằng implementation/builder khác. Kiểm Javadoc của phiên bản chính xác; **không** coi một constructor ví dụ là hợp đồng API vĩnh viễn.

**Lưu ý secret:** biến `OAUTH2_CACHE_HMAC_SECRET` phải là secret **ngẫu nhiên đủ entropy, tối thiểu 32 bytes sau decode** và khác AS caller secret. Nếu secret được cung cấp dưới dạng Base64, **decode Base64 trước**, không dùng nguyên textual Base64 như key mà không xem xét key management.

### 14.1. SecurityFilterChain dùng `SCOPE_*`

```java
@Bean
SecurityFilterChain api(
        HttpSecurity http,
        OpaqueTokenIntrospector opaqueTokenIntrospector)
        throws Exception {

    return http
        .securityMatcher("/api/orders/**")
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders:read")
            .requestMatchers(HttpMethod.POST, "/api/orders/**")
                .hasAuthority("SCOPE_orders:write")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(opaque ->
                opaque.introspector(opaqueTokenIntrospector)))
        .build();
}
```

Đây là method đặt trong configuration class có imports `HttpSecurity`, `HttpMethod` và `SecurityFilterChain`. Phải có **chain khác hoặc default deny** cho routes nằm ngoài matcher; và kiểm CSRF/session policy theo mô hình bearer-only hay browser cookie. Không chỉ có một test `@WithMockUser` rồi khẳng định introspection cache đã hoạt động.

### 14.2. Tách cache bean khỏi AS caller credentials

Nếu nhiều RS cùng dùng AS, mỗi RS nên có introspection caller identity/secret và policy namespace riêng. AS có thể trả **metadata projection khác nhau theo caller**, vì vậy không reuse một cached full principal giữa Orders và Billing.

### 14.3. Không tạo circular dependency

Sai:

```java
@Bean
OpaqueTokenIntrospector custom(OpaqueTokenIntrospector delegate) {
    return token -> cacheOrDelegate(delegate, token);
}
```

Nếu đó là bean duy nhất, dependency có thể tự trỏ vào chính nó. Tạo delegate tường minh hoặc đặt qualifier rõ, rồi kiểm actual filter chain wiring.

## 15. Cache hit vẫn phải chạy authorization của request

Điểm phân ranh rất dễ nhầm:

```text
Authenticated token cache hit:
    "AS từng xác minh token còn active cho đúng issuer/audience
     và evidence này vẫn trong khoảng TTL đã duyệt."

Authorization của request:
    "Request này có đúng scope, tenant, object, method, action
     và sender proof tại thời điểm xử lý không?"
```

Một token `scope="orders:read"` dù active cache hit 1000 lần cũng không được POST route cần `SCOPE_orders:write`.

### 15.1. Object-level policy không phải token cache

```text
Token:
    active=true
    scope=orders:read
    sub=user-42

Request:
    GET /api/orders/123

Authorization:
    has SCOPE_orders:read?
    Does user-42 own order 123 or have tenant delegation?
```

Nếu user bị xóa membership/owner mapping, cached token status **không đảm bảo** quyền vẫn còn. Phải đọc/kiểm domain authorization nguồn có thẩm quyền, hoặc cache riêng với SLA/invalidation tương ứng.

### 15.2. Role/authority mapping policy đổi

Nếu hôm nay `orders:read` có một cách diễn giải, ngày mai quyền scope thay đổi, cached principal cũ có thể giữ `SCOPE_*` đã map từ policy cũ. Giải pháp: `policyVersion` trong cache namespace và invalidation; không cố giữ cache qua deployment security policy change.

### 15.3. Data minimization không thay proof

Nếu route cần `cnf` để kiểm mTLS/DPoP, không được xóa `cnf` trong projection rồi xem “scope đúng” là đủ. Ví dụ code phần 13 **cố tình reject bound token**; với profile bound thật phải có pipeline riêng giữ metadata và kiểm request proof.

## 16. Single-flight: chống nhiều introspection đồng thời cho cùng token

Khi 1.000 request cùng token T tới RS vào đúng lúc cache hết hạn, nếu implementation làm:

```text
if cache miss:
    call AS
    cache result
```

mà không đồng bộ, có thể tạo **1.000 AS requests trùng nhau**.

Caffeine `Cache.get(key, mappingFunction)` hỗ trợ tính toán mapping theo key một cách atomic trong phạm vi **cùng cache instance/JVM**, giúp chỉ một thread thực hiện loader cho cùng key trong thời điểm contention.

### 16.1. Điều single-flight giải quyết

```mermaid
sequenceDiagram
    participant A as Request A (Token T)
    participant B as Request B (Token T)
    participant C as Request C (Token T)
    participant Cache as Caffeine
    participant AS as Authorization Server

    A->>Cache: get(key T)
    B->>Cache: get(key T)
    C->>Cache: get(key T)
    Cache->>AS: Một introspection in-flight
    AS-->>Cache: verified active response
    Cache-->>A: entry T
    Cache-->>B: entry T
    Cache-->>C: entry T
```

Cơ chế giảm duplicate work, **không** tự tạo rate limit cho requests với **khác key**, và **không** đảm bảo cross-pod single-flight.

### 16.2. 1.000 token khác nhau thì sao?

```text
Attacker sends T1...T1000, each unique.
Cache hit ratio ~0, no same-key coalescing.
=> AS still sees many introspection calls.
```

Cần pre-auth request size/rate limits, per-AS/RS caller concurrency quota, timeouts, bounded retries, AS fairness và admission control. **Không bỏ xác minh token** khi overload.

### 16.3. Trong multi-pod deployment

Local Caffeine chỉ single-flight **từng pod**. Với 10 pods, cùng token có thể gây tới 10 concurrent AS introspections khi cold. Distributed lease/lock có thể giảm trùng request nhưng làm tăng complexity và failure modes. Không dùng lock distributed chưa có timeout/owner fencing; khi lock service lỗi, **không** chuyển thành accept.

## 17. Load shedding, timeout, retry và circuit breaker

Positive cache có thể giúp khi AS chậm, nhưng **không được che một sự cố bằng stale active quá TTL**.

Các controls cần thiết:

- HTTP connect/read deadline có giới hạn.
- Connection pool và max in-flight introspection.
- Retry budget, exponential backoff/jitter nếu phù hợp AS error contract.
- Circuit breaker/throttling để không đẩy thêm tải khi AS quá tải.
- Single-flight cùng key để giảm duplicate lookups.
- Rate limit ở gateway/RS cho token spraying.
- AS per-RS caller quota/fair-share.
- Metrics cho cache miss, in-flight, AS p95/p99 và fail-open audit.

### 17.1. Không retry `active:false`

Verified inactive là verdict, không phải timeout. Retry mỗi token inactive nhiều lần sẽ khuếch đại tải cho token spraying.

### 17.2. Không cache `503` như `active:true` hoặc `active:false`

```text
AS timeout / HTTP 503:
    if fresh positive cache and policy permits:
        serve within its existing TTL (not extended).
    else:
        fail closed; return configured temporary error.

Never:
    extend TTL by 5 minutes because AS is down.
    synthesize principal with SCOPE_orders:read.
    convert AS outage to "active:false" negative cache forever.
```

### 17.3. Circuit breaker không được thay token verifier

Circuit breaker chỉ có thể quyết định **có thử gọi AS ngay không** hoặc “dependency unavailable”; nó không có thẩm quyền trả `active:true`. Một healthy circuit cũng không chứng minh token active.

### 17.4. Return codes theo API contract

| Tình huống | Ý nghĩa | Hành vi RS |
| --- | --- | --- |
| `active:false` từ AS | Token verified inactive | 401/`invalid_token` khi phù hợp |
| `active:true` đúng context nhưng thiếu scope | Đã xác thực, thiếu quyền | 403/`insufficient_scope` khi phù hợp |
| Wrong audience/issuer | Token không hợp lệ với RS | Reject authentication |
| HTTP 429/503/timeout từ AS | Không thể xác minh token | Fail closed; lỗi tạm thời nếu custom handler hỗ trợ |
| Cache hit fresh, còn `exp`, policy đúng | Bằng chứng active còn trong TTL | Tiếp tục authorization |
| Cache expired, AS unavailable | Không có bằng chứng mới | Không cấp quyền |
| TLS trust mismatch | Kết nối AS không đáng tin | Không fallback sang HTTP hoặc host khác |

**Mã 503 từ Resource Server không phải mặc định bảo đảm cho mọi lỗi introspection trong mọi Spring Security version**; phải viết exception translation và test HTTP response phù hợp. Không làm vậy bằng cách cho request vào business handler.

## 18. Multi-issuer, multi-tenant và caller-specific introspection

Một token opaque không nhất thiết chứa issuer parse được. RS có thể phục vụ nhiều AS, nhưng việc chọn AS phải dựa trên **server-side trusted routing/registry**.

### 18.1. Ví dụ route-based trust

```text
/api/orders/**  -> AS A, rsCaller orders-rs, aud orders-api
/api/billing/** -> AS B, rsCaller billing-rs, aud billing-api
```

Có thể dùng SecurityFilterChains hoặc AuthenticationManagerResolver theo route do server kiểm soát. Không lấy `X-Issuer` hay `X-Introspection-URI` do client đưa rồi gửi raw token và client secret tới endpoint mới.

### 18.2. AS có thể trả metadata theo RS caller

Ngay cả khi token T giống nhau, AS có thể giới hạn `scope`, `sub` hoặc thuộc tính khác theo quyền của caller A/B. Cache key phải phân biệt **authenticated RS caller** để tránh rò metadata cross-service.

### 18.3. Tenant isolation

Tenant có thể là thuộc tính domain thay đổi theo request/resource, không nhất thiết được xác định chỉ từ token. Nếu caching token validity chung trong RS rồi dùng ở nhiều tenant, **không** cache quyết định truy cập tenant A như quyền tenant B. Tenant/object policy phải kiểm riêng; nếu cache projection theo tenant, key phải gắn trusted tenant context và policy.

## 19. Sender-constrained tokens trên cache hit

### 19.1. mTLS certificate-bound opaque token

AS có thể trả:

```json
{
  "active": true,
  "aud": ["billing-api"],
  "scope": "payments:read",
  "cnf": {"x5t#S256": "BASE64URL_SHA256_DER_CLIENT_CERT"}
}
```

Cache có thể giữ `cnf.x5t#S256` để RS so sánh với **verified TLS client certificate của request hiện tại**. Nếu cert khác, deny ngay cả khi `active:true` vẫn fresh.

### 19.2. DPoP-bound opaque token

```json
{
  "active": true,
  "aud": ["reports-api"],
  "scope": "reports:read",
  "cnf": {"jkt": "BASE64URL_RFC7638_JWK_THUMBPRINT"}
}
```

Mỗi request phải kiểm signature, key thumbprint, `htm`, `htu`, `iat`, `jti` replay prevention, `ath` access-token hash và nonce nếu profile yêu cầu. Cached verdict `active:true` **không** chứng minh proof của request mới.

### 19.3. `introspect(String token)` không có request context

Spring `OpaqueTokenIntrospector` chỉ nhận token string, không nhận certificate/DPoP header mặc định. Do đó token cache và proof verifier cần **được phối hợp ở request pipeline**. Không tự đặt `proof_verified=true` trong cached principal khi không có proof hiện tại.

### 19.4. Gateway TLS termination

Nếu TLS kết thúc ở gateway, chỉ tin client certificate assertion từ gateway/mesh đã xác thực qua protected hop; mọi `X-Client-Cert` public phải sanitize. Không cache một header do client tự gửi làm binding evidence.

## 20. Đặt HTTP Cache-Control ra sao?

Một vấn đề hay nhầm: **RFC 7662 cho phép RS cân nhắc cache introspection result theo chính sách**, nhưng HTTP caching semantics (`Cache-Control`, `no-store`, `private`, `max-age`) có thể ràng buộc việc lưu response ở proxy/HTTP cache.

- `Cache-Control: no-store` nói rằng HTTP caches không được lưu response như HTTP cache thông thường; không tự bỏ qua chỉ vì application code có Caffeine.
- Nếu AS contract **cấm lưu introspection metadata**, không được xây application cache bất chấp hợp đồng.
- Nếu AS cho phép RS giữ một verified result ngắn hạn, phải có **policy rõ** tách authorized RS in-process evidence cache với HTTP intermediary; xem xét đầy đủ HTTP cache directives và data handling requirements.
- Không cho CDN/shared proxy cache introspection JSON theo raw token URL/query, hoặc phục vụ response cho RS caller khác.
- HTTP header `max-age` không được dùng để kéo dài cached result quá `exp`/revocation SLA.
- Khi không rõ contract, chọn **không cache**, xác minh lại với AS và làm việc với chủ AS để xác định caching policy.

### 20.1. Token trong POST form và intermediaries

Dù request dùng POST, HTTP traffic có thể bị ghi bởi WAF, reverse proxy, service mesh hoặc APM. Phải mask form parameter `token` và caller credentials. Đừng coi “chỉ nội bộ” là đủ bảo vệ.

### 20.2. Không coi `Cache-Control` là revocation push

Một `max-age=5` chỉ mô tả freshness cho caching phù hợp; AS vẫn có thể revoke token trước 5 giây. Nếu yêu cầu revoke ngay, cần invalidation/consistency design, không chỉ HTTP headers.

## 21. Unit test thời hạn cache trước khi test Spring

Khi làm security caching, hãy kiểm **công thức và các mốc thời gian** độc lập trước khi test Spring filters.

### 21.1. Các boundary cases cần có

| Giả định | TTL tối đa được phép | Lý do |
| --- | ---: | --- |
| Max TTL 5s, exp còn 900s, margin 1s | 5s | RS limit chặt nhất |
| Max TTL 30s, exp còn 4s, margin 1s | 3s | Không vượt exp |
| Max TTL 30s, exp còn 1s, margin 1s | 0s | Không cache |
| Max TTL 5s, exp đúng now | 0s | Token hết hạn |
| Max TTL 5s, exp trong quá khứ | 0s | Không cache |
| AS cho TTL 2s, RS cho 5s | 2s | AS contract chặt hơn |
| Risk max TTL 0s | 0s | Route yêu cầu fresh AS check |
| `exp` vắng mặt, contract yêu cầu exp | Reject | Không có bằng chứng theo policy |
| `exp` vắng mặt, AS policy cho phép | 0s nếu chọn no-cache | Không suy token vô hạn |
| Cache hit sau `cacheUntil` | Fresh introspection hoặc fail closed | Không dùng stale active |
| Token `exp` trước `cacheUntil` do bug | Reject | Absolute expiry guard |
| Clock nhảy ngược | Không kéo dài expiry theo wall clock bất thường | Clock health + monotonic TTL |
| Token revoked sau cache insert | Cache còn TTL có thể stale | Đo/kiểm revocation SLA |

### 21.2. Java: hàm tính TTL thuần

Tách TTL policy thành hàm dễ unit test giúp giảm lỗi sau này.

```java
import java.time.Duration;
import java.time.Instant;

static Duration positiveTtl(
        Instant now,
        Instant exp,
        Duration maxTtl,
        Duration safetyMargin) {

    if (now == null || exp == null || maxTtl == null
            || safetyMargin == null
            || maxTtl.isNegative()
            || safetyMargin.isNegative()) {
        throw new IllegalArgumentException("Invalid cache policy");
    }

    Duration timeToExpiryMinusMargin =
        Duration.between(now, exp).minus(safetyMargin);

    if (timeToExpiryMinusMargin.isZero()
            || timeToExpiryMinusMargin.isNegative()) {
        return Duration.ZERO;
    }
    return maxTtl.compareTo(timeToExpiryMinusMargin) <= 0
        ? maxTtl : timeToExpiryMinusMargin;
}
```

**Lưu ý:** đây là utility minh họa, không bao gồm AS-specific TTL, risk TTL khác nhau theo route hoặc kiểm `exp` sai schema. Khi tích hợp, truyền **minimum của các giới hạn hợp lệ** vào `maxTtl`. Không chấp nhận các giới hạn âm và không làm tròn phút khiến TTL vượt expiry.

### 21.3. JUnit kiểm boundary

```java
import java.time.Duration;
import java.time.Instant;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class ActiveTtlPolicyTest {
    private static final Instant NOW =
        Instant.parse("2030-01-01T00:00:00Z");

    @Test
    void respectsMaxTtlWhenTokenLongLived() {
        assertEquals(
            Duration.ofSeconds(5),
            positiveTtl(NOW, NOW.plusSeconds(900),
                Duration.ofSeconds(5), Duration.ofSeconds(1)));
    }

    @Test
    void shortensTtlNearTokenExpiry() {
        assertEquals(
            Duration.ofSeconds(3),
            positiveTtl(NOW, NOW.plusSeconds(4),
                Duration.ofSeconds(30), Duration.ofSeconds(1)));
    }

    @Test
    void doesNotCacheAfterExpiryBoundary() {
        assertEquals(
            Duration.ZERO,
            positiveTtl(NOW, NOW,
                Duration.ofSeconds(30), Duration.ofSeconds(1)));
    }

    @Test
    void doesNotCacheWithinMargin() {
        assertEquals(
            Duration.ZERO,
            positiveTtl(NOW, NOW.plusMillis(900),
                Duration.ofSeconds(30), Duration.ofSeconds(1)));
    }
}
```

Đặt utility và test trong cùng class/package hoặc bổ sung static import theo project. Đây là code minh họa chính sách TTL, không phải một class đã được build/compile trong workspace.

## 22. Unit test cache decorator với synthetic principal

Unit test quan trọng nhất của positive cache: **hai lần introspect cùng token, trong cùng ngữ cảnh và TTL còn hạn, chỉ có một AS delegate invocation**.

### 22.1. Fixed clock fixture

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.Duration;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

import static org.junit.jupiter.api.Assertions.*;

class CachedActiveOrdersIntrospectorTest {

    static final Instant NOW =
        Instant.parse("2030-01-01T00:00:00Z");

    static OAuth2AuthenticatedPrincipal active() {
        return new DefaultOAuth2AuthenticatedPrincipal(
            "subject-42",
            Map.of(
                "iss", "https://auth.example.test",
                "aud", List.of("orders-api"),
                "exp", NOW.plusSeconds(300),
                "scope", "orders:read",
                "sub", "subject-42"),
            List.of());
    }

    static CachedActiveOrdersIntrospector wrapper(
            OpaqueTokenIntrospector delegate) {
        byte[] syntheticCacheKey = new byte[32];
        java.util.Arrays.fill(syntheticCacheKey, (byte) 7);
        // TEST ONLY. Production secret must be random and protected.
        return new CachedActiveOrdersIntrospector(
            delegate,
            Clock.fixed(NOW, ZoneOffset.UTC),
            "https://auth.example.test", "orders-api",
            "orders-rs", "test-policy-v1",
            Duration.ofSeconds(5), Duration.ofSeconds(1),
            100L, syntheticCacheKey);
    }

    @Test
    void twoCallsShareFreshActiveEvidence() {
        AtomicInteger calls = new AtomicInteger();
        OpaqueTokenIntrospector delegate = token -> {
            calls.incrementAndGet();
            return active();
        };

        var cache = wrapper(delegate);
        assertNotNull(cache.introspect("synthetic-token-T"));
        assertNotNull(cache.introspect("synthetic-token-T"));

        assertEquals(1, calls.get());
    }

    @Test
    void differentTokensDoNotShareAnEntry() {
        AtomicInteger calls = new AtomicInteger();
        var cache = wrapper(token -> {
            calls.incrementAndGet();
            return active();
        });

        cache.introspect("synthetic-token-A");
        cache.introspect("synthetic-token-B");
        assertEquals(2, calls.get());
    }

    @Test
    void invalidAudienceIsNotCachedAsActive() {
        AtomicInteger calls = new AtomicInteger();
        var badPrincipal = new DefaultOAuth2AuthenticatedPrincipal(
            "subject-42",
            Map.of(
                "iss", "https://auth.example.test",
                "aud", List.of("billing-api"),
                "exp", NOW.plusSeconds(300),
                "scope", "orders:read",
                "sub", "subject-42"),
            List.of());

        var cache = wrapper(token -> {
            calls.incrementAndGet();
            return badPrincipal;
        });

        assertThrows(BadOpaqueTokenException.class, () ->
            cache.introspect("synthetic-token-A"));
        assertThrows(BadOpaqueTokenException.class, () ->
            cache.introspect("synthetic-token-A"));
        assertEquals(2, calls.get()); // lỗi không tạo active entry
    }
}
```

**Giới hạn unit test:** `token -> active()` giả định delegate đã xác minh token, nên không kiểm HTTP RFC 7662, AS caller identity, `active:false` parsing hay TLS. Cần AS contract tests ở phần 23. Test HMAC key synthetic **không** là mẫu secret production.

### 22.2. Test clock advance và stale cache

Để test `cacheUntil`, dùng `Clock` có thể điều khiển trong unit test (test-only), song song với ticker Caffeine hoặc guard wall-clock:

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZoneOffset;

final class MutableTestClock extends Clock {
    private Instant now;

    MutableTestClock(Instant start) {
        this.now = start;
    }

    void advance(Duration delta) {
        this.now = this.now.plus(delta);
    }

    @Override
    public ZoneId getZone() {
        return ZoneOffset.UTC;
    }

    @Override
    public Clock withZone(ZoneId zone) {
        return this; // TEST ONLY, không phải general-purpose Clock.
    }

    @Override
    public Instant instant() {
        return now;
    }
}
```

Mẫu assertion:

```text
Given AS returned active at t0, cacheUntil=t0+5s
When fixed/test clock moves to t0+6s
Then cached active must not be returned without a new AS verdict.
If AS is unavailable, protected request must not succeed.
```

Khi dùng Caffeine ticker riêng để điều khiển tests, không nhầm **time-to-evict** với **token absolute expiry**; cả hai đều cần guard. Một test chỉ chờ `Thread.sleep(6000)` chậm, flaky và không đủ chứng minh boundary.

## 23. HTTP integration test: cache miss phải introspect thật

Unit tests không chứng minh Spring HTTP client gửi token đúng AS. Dùng WireMock/MockWebServer hoặc một AS test cô lập để mô phỏng RFC 7662.

### 23.1. Kiểm request

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.test.example.test
Authorization: Basic <SYNTHETIC_RS_INTROSPECTION_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<FORM_ENCODED_SYNTHETIC_TOKEN>
```

Phải xác nhận:

1. URI từ trusted config, không từ token/query/header.
2. RS caller authentication theo AS contract; credential không phải Bearer của API client.
3. POST form, không truyền token trong URL query.
4. HTTPS, trusted CA/hostname verification và redirect policy.
5. HTTP 200 + `active:true` đúng metadata → positive cache nếu TTL cho phép.
6. HTTP 200 + `active:false` → không tạo authenticated principal.
7. HTTP 401 do RS caller credential sai → không suy token inactive có thẩm quyền.
8. HTTP 429/503, timeout và malformed response → no positive entry.
9. Token scope/audience/exp sai → no positive entry cho Orders.
10. Request/response logs không chứa raw token, secret hay full profile.

### 23.2. Active response AS test

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":true,"iss":"https://auth.example.test","aud":["orders-api"],"scope":"orders:read","exp":1893456900,"sub":"subject-42"}
```

### 23.3. Inactive response AS test

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

### 23.4. AS overloaded response

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 3
```

AS overload **không phải `active:false`**. Nếu cache miss, deny/unavailable; nếu có fresh positive evidence được phép dùng, không được gia hạn TTL dựa trên lỗi này.

### 23.5. AS response không có `exp`

Trong hợp đồng Orders dùng code phần 13, token bị reject trước cache. Một hợp đồng khác có thể cho phép token dùng một lần mà **không positive-cache** khi exp thiếu. Test phải phản ánh contract rõ, không tự tạo `exp`.

## 24. Spring MVC/MockMvc: chứng minh cache không bypass scope

Với Spring Security Servlet, dùng HTTP test đi qua `BearerTokenAuthenticationFilter`, không chỉ test bean.

```java
// PSEUDOCODE: cần MockMvc với Spring Security filters,
// AS test stub, Orders controller, business policy fixtures.

mockMvc.perform(get("/api/orders/123"))
    .andExpect(status().isUnauthorized());

mockMvc.perform(get("/api/orders/123")
        .header("Authorization", "Bearer synthetic-read-token"))
    .andExpect(status().isOk());

mockMvc.perform(post("/api/orders/123")
        .header("Authorization", "Bearer synthetic-read-token"))
    .andExpect(status().isForbidden());

mockMvc.perform(post("/api/orders/123")
        .header("Authorization", "Bearer synthetic-write-token"))
    .andExpect(status().isOk());
```

**Quan trọng:** scope denial phải được kiểm đúng nguyên nhân. POST 403 có thể do CSRF khi app bật CSRF protection, hoặc do object ownership. Để kiểm `insufficient_scope`, hãy dùng fixtures có token active, aud/exp hợp lệ, CSRF phù hợp và object policy không chặn trước.

### 24.1. `@WithMockUser` không kiểm caching

`@WithMockUser` tạo sẵn authentication context trong test; nó có thể **bỏ qua token introspection hoàn toàn**. Để chứng minh `Cache.get` được gọi và AS call giảm, test phải có `Authorization: Bearer ...`, AS test server và counter requests/latency.

### 24.2. Kiểm nhiều filter chains

Nếu `securityMatcher("/api/orders/**")` chỉ bảo vệ Orders, mọi route khác cần chain phù hợp. Test không được có `permitAll` chain rộng bắt trước rồi khiến logic cached introspection không chạy.

### 24.3. Không trả cached principal ra response

Một controller không nên echo toàn bộ `OAuth2AuthenticatedPrincipal.getAttributes()` vì có thể lộ `sub`, audience, scope/tenant metadata. Dùng business DTO theo authorization policy.

## 25. Test lỗi hạ tầng, revocation và response semantics

Đừng đánh giá an toàn cache chỉ bằng hit ratio. Cần kiểm negative và chaos scenarios:

| Lỗi | Kết quả bắt buộc |
| --- | --- |
| AS trả `active:false` sau revoke | Không cache active mới; deny |
| Token đã revoke nhưng entry còn TTL | Ghi nhận enforcement lag theo policy; không kéo dài TTL |
| Token đã revoke, cache hết TTL | Introspect lại, deny nếu AS cập nhật |
| AS replica stale sau revoke | Phát hiện qua end-to-end test/metrics |
| AS timeout, cache miss | Không cấp quyền |
| AS timeout, fresh active cache hit | Dùng chỉ trong TTL đã duyệt, vẫn chạy authorization |
| AS timeout, cache expired | Không dùng stale active |
| AS HTTP 429/503 | Không ghi positive/negative token verdict |
| AS trả `active:"true"` kiểu chuỗi | Reject schema |
| AS trả HTTP 200 thiếu `active` | Reject |
| HMAC secret không hợp lệ | Fail startup/key generation; không chuyển raw token thành key |
| Cache backend unavailable | Fail closed hoặc gọi AS trực tiếp trong deadline, không grant fake |
| Caffeine eviction delay | Absolute `now < exp/cacheUntil` guard vẫn từ chối |
| Policy version đổi | Cache old version không được dùng |
| RS caller credential rotate | Cũ bị retire đúng thời điểm, không reuse projection |
| Clock skew vượt margin | Security monitor/test phát hiện |
| mTLS/DPoP proof sai trên cache hit | Request vẫn bị từ chối |
| OAuth scope đúng nhưng order sai tenant | Business authorization vẫn deny |

### 25.1. Không có “stale-while-revalidate” mặc định cho authorization

Với public CDN content, serving stale có thể chấp nhận. Với **token active verdict**, cách “stale-while-revalidate” cho protected API thường **không phù hợp** vì có thể cho token bị revoke đi qua. Chỉ một security policy rõ ràng và mô hình risk được phê duyệt mới có thể xem xét các ngoại lệ; ví dụ trong bài **không cho phép serving stale**.

### 25.2. Negative cache khi `active:false`

Đây là bài positive cache, nhưng phải đảm bảo negative cache nếu có **không làm sai semantics**: `active:false` có thể cache ngắn và bounded theo AS contract; `503` không phải `active:false`. Token rác gần như vô hạn có thể làm negative cache thành vector memory DoS.

## 26. Performance test: cache hit ratio không phải chỉ số duy nhất

### 26.1. Những metric quan trọng

- AS introspection QPS trước/sau caching.
- Positive cache hit/miss, eviction, size, TTL distribution.
- AS p50/p95/p99 latency, timeout/error rate.
- RS p50/p95/p99 latency (route-specific).
- Number of in-flight introspections và cache-key contention.
- AS caller credential auth failures, 429/5xx.
- Rate of rejected wrong audience/issuer/expired/schema.
- End-to-end revocation enforcement lag theo resource/region.
- DPoP/mTLS proof failure không bị giảm sau bật caching.
- JVM heap usage/GC pressure do cache values.
- CPU overhead của HMAC keying, JSON normalization và policy validation.

### 26.2. Hiểu hit ratio đúng

```text
1000 requests/s
800 safe positive-cache hits/s
200 misses/s

Approximate AS calls/s after cache ≈ 200,
assuming no retries, no other RS instances and no background refresh.
```

Đây là **ước tính minh họa**, không phải số đo thật. Nếu 10 pods đều cold hoặc delegate retry, AS load có thể cao hơn.

### 26.3. Hit ratio cao nhưng security sai

Một cache lưu `active:true` một giờ có thể đạt hit ratio 99.9% nhưng giữ token revoked quá lâu. **Không tối ưu hit ratio bằng cách bỏ TTL/revocation requirements.**

### 26.4. Cache value và privacy budget

AS response có PII. Giữ càng nhiều fields và entries càng tăng exposure surface trong heap snapshots, support dumps và distributed cache backups. Tính memory budget/retention, không chỉ số entry.

## 27. Multi-region/distributed cache: độ trễ và trust boundaries

### 27.1. Local cache vs shared Redis

| Kiến trúc | Ưu điểm | Rủi ro / điều kiện |
| --- | --- | --- |
| **Local Caffeine per RS instance** | Fastest cache hit, không network, dễ TTL | Duplicate misses qua pods, invalidation khó |
| **Shared Redis / distributed cache** | Có thể giảm duplicate AS calls, tập trung invalidation | Network dependence, credentials/data at rest, tenant isolation |
| **Hybrid local + distributed** | Latency tốt + chia sẻ metadata | Hai tầng TTL, consistency/invalidation phức tạp |
| **No positive cache** | Fresh AS check mỗi request, revoke lag nhỏ hơn nếu AS nhất quán | AS QPS/latency/availability phụ thuộc mạnh hơn |

Nếu distributed cache, encryption at rest/in transit, RBAC, namespaces, key rotation, deletion và retention policy là bắt buộc. **HMAC key không tự mã hóa cached value**; nếu value chứa PII, cần controls riêng.

### 27.2. TTL không được refresh khi một pod đọc từ pod khác

Một common bug:

```text
Pod A caches active at t0, absolute deadline t0+5s.
Pod B reads at t0+4s and sets its own TTL to 5s.
=> Evidence now lives until t0+9s (WRONG).
```

Khi dùng multi-level caches, giữ **absolute cacheUntil** từ lần introspection gốc; tầng khác chỉ được dùng remaining TTL = `cacheUntil-now`. Không reset từ 5 giây sau mỗi hop.

### 27.3. Invalidation events có thể mất/thứ tự sai

AS có thể publish “revoked T” event. RS invalidate HMAC-keyed entry nếu mapping event→cache key đáng tin và đúng token ID/context. Nhưng:
- event delivery có thể trễ/mất/trùng;
- các RS instances/regions có thể chưa nhận;
- grant revoke có thể ảnh hưởng nhiều access tokens;
- old/new token rotations xảy ra gần nhau;
- cache eviction không thay AS state consistency.

Vì vậy cần **TTL như một giới hạn an toàn độc lập**, không chỉ dựa vào event bus.

### 27.4. Cross-region failover

Nếu một region dùng AS read replica stale, cache hit/miss behavior có thể khác region khác. Test revoke ở nguồn có thẩm quyền, sau đó gửi token tới từng RS region và đo thời điểm chúng từ chối. Không gọi “global revoke immediate” nếu chưa có bằng chứng.

## 28. Privacy, logging và secret management

### 28.1. Mối nguy lớn nhất: token leakage qua observability

Không log:

- Raw `Authorization: Bearer` header.
- `token=...` trong introspection POST form body.
- AS `Authorization: Basic` caller credential.
- Raw opaque token làm Redis key, trace span attribute hoặc error message.
- `sub`, `jti`, email, DPoP `jti` hoặc HMAC token fingerprint dưới dạng metric labels.
- Full `OAuth2AuthenticatedPrincipal` khi cache miss/hit.
- Full AS introspection JSON không qua field allowlist.

### 28.2. Log an toàn

```json
{
  "event": "oauth.introspection_cache",
  "service": "orders-rs",
  "route_group": "orders-read",
  "outcome": "positive_hit",
  "as_alias": "auth-prod",
  "policy_version": "v7",
  "request_id": "req-782"
}
```

Outcome reason enums có thể gồm `positive_hit`, `positive_miss`, `inactive`, `wrong_audience`, `expired`, `as_timeout`, `as_429`, `cache_error`. Không gắn token/subject ID để phân biệt requests.

### 28.3. Secret rotation và cache clear

Cache HMAC key là secret riêng. Khi rotate:
- Old keys có thể không map tới new keys; flush old entries hoặc dùng bounded dual-read có governance nếu thật cần.
- Không fallback sang `SHA256(raw_token)` hoặc raw token key để tránh miss.
- Không dùng RS client secret làm HMAC key khi rotation có thể làm mất dữ liệu bí mật hoặc kéo dài quyền ngoài dự kiến.
- Khi rotate AS caller credential, ensure every RS instance switched before retire old credential; cache hit có thể **che một pod còn dùng caller credential cũ**. Test cache miss theo từng instance để xác minh AS caller mới hoạt động.

### 28.4. Không coi cache tách khỏi authentication audit

Nếu positive cache hit, RS có thể không gọi AS trên request đó. Security audit phải ghi nhận **cached evidence** và policy version đủ để điều tra, mà không lưu raw token. AS audit chỉ thấy cache misses, không thể coi mỗi API request được introspect.

## 29. Ma trận 80 tình huống kiểm thử cache active response

Các mục dưới đây là **test cases cần hiện thực**, không phải tuyên bố đã chạy tự động. Mỗi ID nên có test name, evidence, owner và kết quả tại CI/staging.

| # | Tình huống kiểm thử | Kết quả bắt buộc |
| ---: | --- | --- |
| 1 | AS HTTP 200 + `active:true` đúng context | Có thể tạo positive entry |
| 2 | AS HTTP 200 + `active:false` | Không tạo positive entry |
| 3 | AS HTTP 200 thiếu `active` | Reject protocol |
| 4 | AS `active:"true"` kiểu String | Reject, không ép bool |
| 5 | AS trả malformed JSON | Không tạo active entry |
| 6 | AS HTTP 401 do RS caller credential sai | Không cấp quyền; alert caller auth |
| 7 | AS HTTP 403 do caller không được quyền introspect | Không rò metadata; fail closed |
| 8 | AS HTTP 429 | Không cache thành active/inactive |
| 9 | AS HTTP 503 | Không tạo verdict giả |
| 10 | AS timeout | Không tạo cached principal giả |
| 11 | AS TLS hostname mismatch | Không gửi secret tới peer không tin |
| 12 | AS redirect tới host lạ | Không gửi raw token/caller secret |
| 13 | Token issuer đúng | Continue nếu metadata khác đạt |
| 14 | Token issuer sai | Reject; no positive cache cho RS |
| 15 | `iss` thiếu khi contract bắt buộc | Reject |
| 16 | Token audience chứa Orders | Continue |
| 17 | Token audience chỉ có Billing | Reject trước cache |
| 18 | `aud` sai kiểu | Reject |
| 19 | `exp` là Instant tương lai | Tính TTL đúng |
| 20 | `exp` là Unix seconds tương lai | Normalize đúng đơn vị |
| 21 | `exp` là Unix milliseconds bị dùng như seconds | Test bắt đơn vị sai |
| 22 | `exp` thiếu trong contract Orders | Reject / no positive cache |
| 23 | `exp` đúng `now` | Reject/token expired |
| 24 | `exp` trước now | Reject/token expired |
| 25 | `exp` còn 4s, margin 1s, max TTL 30s | Cache tối đa 3s |
| 26 | `exp` còn 1s, margin 1s | TTL 0, no positive caching |
| 27 | `exp` còn 900s, max TTL 5s | TTL 5s |
| 28 | AS cache limit 2s, RS max 5s | TTL tối đa 2s |
| 29 | Risk policy max TTL 0 | Không positive-cache |
| 30 | Negative/invalid max TTL config | Startup validation reject |
| 31 | Cache entry còn TTL, exp tương lai | Cache hit có thể dùng |
| 32 | Cache entry hết `cacheUntil` | Không dùng stale |
| 33 | Cache entry còn TTL nhưng `exp` qua | Không dùng |
| 34 | Clock nhảy ngược | Không kéo dài token expiry trái policy |
| 35 | Clock skew vượt margin | Alert/test fail; cải thiện sync |
| 36 | Cache đọc thường xuyên | Không reset sliding TTL |
| 37 | Token dùng ở hai resource khác nhau | Cache namespace tách biệt |
| 38 | Same token string ở hai issuer | Không cross-issuer hit |
| 39 | RS caller A và B có metadata projection khác | Không chia cache entry |
| 40 | Policy version v7 → v8 | Không reuse v7 authority |
| 41 | Scope `orders:read` | Map `SCOPE_orders:read` |
| 42 | Scope `orders:reader` | Không map thành read |
| 43 | Scope `payroll:admin` tại Orders | Không cấp authority Payroll |
| 44 | Delegate trả `ROLE_ADMIN` ngoài policy | Không copy đặc quyền |
| 45 | Token đúng scope nhưng sai tenant | Domain authorization deny |
| 46 | Token đúng scope nhưng sai owner | Domain authorization deny |
| 47 | Token read gọi POST cần write | 403 thiếu scope dù cache hit |
| 48 | Token hết quyền theo domain policy mới | Authorization kiểm policy hiện hành |
| 49 | Token bị revoke ngay sau cache insert | Đo cửa sổ stale theo SLA |
| 50 | Token revoked và cache expired | AS active=false → deny |
| 51 | AS replica stale sau revoke | Test ghi nhận end-to-end lag |
| 52 | AS revoke event bị mất | TTL vẫn giới hạn exposure |
| 53 | AS revoke event trùng | Invalidation idempotent |
| 54 | Distributed cache copy entry sang pod khác | Không reset absolute `cacheUntil` |
| 55 | Cache memory capacity vượt bound | Eviction hoạt động |
| 56 | Attacker gửi nhiều token random | Rate/inflight limits bảo vệ AS |
| 57 | 100 requests cùng token trên một pod | Single-flight giảm duplicate AS calls |
| 58 | N pods cùng token cold cache | Đo duplicate AS calls across pods |
| 59 | Cache-key HMAC secret sai độ dài | Fail fast, không dùng raw token key |
| 60 | Cache key chứa raw token | Privacy test fail |
| 61 | Cache entry lưu raw Authorization header | Privacy test fail |
| 62 | Cache value chứa full AS PII không cần | Projection policy test fail |
| 63 | Raw token trong logs/traces | Secret redaction test fail |
| 64 | Token hash/HMAC fingerprint làm metric label | Privacy/cardinality test fail |
| 65 | Cache backend unavailable, AS reachable | AS fallback theo deadline nếu thiết kế |
| 66 | Cache backend unavailable, AS unreachable | Không cấp quyền |
| 67 | Fresh cache hit khi AS đang down | Chỉ dùng trong TTL/policy, không kéo dài |
| 68 | Cache expired và AS down | Deny/unavailable |
| 69 | AS Retry-After 429 | Bounded backoff theo deadline |
| 70 | AS active false bị retry liên tục | Test ngăn retry amplification |
| 71 | mTLS token active nhưng cert khác | Request binding reject |
| 72 | mTLS token active, cert thiếu | Bound route reject |
| 73 | DPoP token active nhưng proof thiếu | Bound route reject |
| 74 | DPoP proof `ath` sai | Reject dù cache hit |
| 75 | DPoP `jti` replay across pods | Replay check reject |
| 76 | Client spoof `X-Client-Cert` | Không tin public header |
| 77 | Client tự khai `X-Introspection-URI` | Không SSRF/token exfiltration |
| 78 | `@WithMockUser` pass nhưng Bearer filter sai | HTTP integration phát hiện |
| 79 | Spring Security/Caffeine upgrade thay API/TTL behavior | Regression tests phát hiện |
| 80 | Incident revoke cần purge cache nhiều regions | Runbook và telemetry xác nhận hoàn tất |

### 29.1. Test coverage cần đa tầng

- **Unit TTL policy:** time boundaries, no sliding TTL, seconds/milliseconds, invalid config.
- **Unit decorator:** cache hit/miss, fixed clock, HMAC key namespace, negative exceptions không cache, scope projection.
- **AS contract integration:** RFC 7662 HTTP POST, caller credentials, active true/false, schema, TLS, response cache policy.
- **Spring MVC/E2E:** Bearer filter thật, 401/403, chain ordering, method/object authorization.
- **Concurrent/load:** duplicate token, random token spraying, AS retry budget, max entries, cross-pod cold cache.
- **Chaos/revocation:** AS DB/replica lag, regional outages, lost invalidation event, revoke enforcement lag.
- **Privacy/security:** raw token và PII không vào logs, metrics, cache keys, snapshots, traces.
- **Sender proof:** mTLS/DPoP request validation vẫn chạy mỗi cache hit.

## 30. Given–When–Then cho positive cache

```gherkin
Feature: Cache verified active token introspection response an toàn

  Scenario: Cache active response trong TTL
    Given AS xác nhận token T active cho orders-api
    And T có issuer đúng và exp còn 15 phút
    And RS cấu hình positive TTL 5 giây
    When client gửi T hai lần trong 5 giây
    Then AS chỉ cần được gọi một lần trên cùng cache instance
    And cả hai request vẫn phải qua scope và object authorization

  Scenario: Không cache inactive response như active
    Given AS trả HTTP 200 với {"active": false}
    When RS introspect token T
    Then RS từ chối token
    And không có positive cache entry cho T

  Scenario: TTL không vượt expiry
    Given T được AS xác minh active
    And T còn 4 giây trước exp
    And RS safety margin là 1 giây
    And RS max positive TTL là 30 giây
    When RS cache active evidence
    Then cache lifetime không vượt 3 giây

  Scenario: Revoke sớm có cửa sổ stale giới hạn
    Given T vừa được AS xác minh active và cache trong 5 giây
    When AS revoke T ngay sau đó
    Then hệ thống ghi nhận revocation enforcement lag
    And RS không phục vụ cached evidence sau cacheUntil
    And lần introspection mới sau revoke trả inactive

  Scenario: AS down và cache hết hạn
    Given T từng được cache active nhưng entry đã hết TTL
    And AS HTTP 503
    When client dùng lại T
    Then RS không tạo authenticated principal
    And business handler không chạy

  Scenario: AS down nhưng evidence vẫn fresh
    Given T có positive cache entry còn trong TTL policy
    And T chưa qua exp
    And AS đang unreachable
    When client dùng lại T
    Then RS chỉ có thể dùng fresh evidence trong TTL hiện tại
    And RS vẫn kiểm scope, tenant và object ownership

  Scenario: Cache không dùng lẫn issuer
    Given AS A và AS B có trust contexts khác nhau
    And một token string trùng nhau xuất hiện ở cả hai contexts
    When RS của AS B xác minh token
    Then RS không dùng active entry thuộc AS A

  Scenario: Cache không gia hạn khi đọc liên tục
    Given T có cacheUntil tại 10:00:05
    When T được đọc liên tục trước 10:00:05
    Then cacheUntil vẫn là 10:00:05
    And request lúc 10:00:06 cần evidence mới

  Scenario: DPoP proof vẫn được kiểm mỗi request
    Given T active cache hit với cnf.jkt đã xác minh
    And DPoP proof trên request mới có ath sai
    When RS xử lý request
    Then request bị từ chối dù token metadata còn fresh

  Scenario: Token bị chặn theo object policy dù cache hit
    Given T active có scope orders:read
    And T có positive cache entry hợp lệ
    And order 123 thuộc tenant khác
    When client đọc order 123
    Then object authorization từ chối

  Scenario: Cache không làm lộ credentials
    Given RS có HMAC key riêng để tạo cache key
    When T được cache rồi truy xuất
    Then cache key và logs không chứa raw bearer token
    And cache value không chứa RS caller secret
```

Gherkin là **đặc tả hành vi**; cần thêm fixtures, AS stub, clock/ticker test harness và assertions mới trở thành test executable.

## 31. Case study: Orders, Billing và Reports dùng chung AS

**Giả định kiến trúc:**

- AS tại `https://auth.example.test` xác minh opaque access token qua RFC 7662.
- Orders API có `aud=orders-api`, scopes `orders:read/orders:write`.
- Billing API có `aud=billing-api`, scopes `payments:read/payments:approve` và mTLS-bound token.
- Reports API có `aud=reports-api`, scope `reports:read`, Client Credentials flow.
- Mỗi RS có **introspection caller credentials riêng**; AS có thể chỉ trả metadata phù hợp caller.
- AS có thể revoke token trước `exp`. Resource Servers chạy nhiều pods/regions.

### 31.1. Ba cấu hình minh họa khác nhau

| RS | Max positive TTL minh họa | Context key | Kiểm bổ sung |
| --- | --- | --- | --- |
| Orders | 5s | issuer + orders-rs + orders-api + policy v7 | Order owner/tenant |
| Billing | 0–2s tùy security risk | issuer + billing-rs + billing-api + policy v12 | mTLS cert proof từng request, transaction policy |
| Reports | 10s nếu revoke SLA cho phép | issuer + reports-rs + reports-api + policy v3 | Workload identity/quota |

Các TTL là **giả định để giảng giải**, không phải khuyến nghị chung cho mọi production system.

### 31.2. Tình huống A — Orders cache hit đúng

Client gửi token Orders có `scope=orders:read`, AS trả active true với `exp` tương lai. Orders cache 5 giây, cache key dùng HMAC và Orders trust context. Request thứ hai trong TTL **không cần gọi AS**, nhưng route `hasAuthority("SCOPE_orders:read")` và order tenant policy vẫn chạy.

### 31.3. Tình huống B — Billing token dùng tại Orders

Billing token còn active và có scope mạnh của Billing. Nếu Orders dùng cached verdict `active:true` từ Billing mà không kiểm `aud`, đây là **cross-resource token substitution**. Tách cache namespace và kiểm audience trước khi tạo principal.

### 31.4. Tình huống C — Billing cache hit nhưng certificate sai

Billing cached metadata `cnf.x5t#S256` hợp lệ. Request sau dùng certificate khác. **Không** được chấp nhận chỉ vì `active:true` còn cache. Verify certificate binding trên mỗi request.

### 31.5. Tình huống D — Reports token revoke và AS replica stale

Reports dùng cache 10s. AS revoke token; sau 10s RS cache miss nhưng AS replica còn stale, trả active true. RS lại cache verdict sai. Giảm cache xuống 5s chưa chắc giải quyết. Cần AS state consistency/invalidation và đo revocation lag end-to-end.

### 31.6. Tình huống E — Token spraying gây cache miss 100%

Attacker gửi hàng nghìn random token, mỗi token khác nhau nên Caffeine không hit và single-flight không gộp được. AS bị overload, có thể kéo Billing và Reports xuống. Cần pre-auth admission, per-RS caller fairness, concurrency cap, rate limiting, bounded retries và AS capacity; **không tắt introspection**.

### 31.7. Tình huống F — Policy đổi trong deployment

Orders cho scope `orders:read` semantics mới hoặc đổi authority mapping. Nếu cache key không mang policy version, cached principals cũ có thể tiếp tục cấp quyền theo semantics cũ. Cập nhật version và invalidate, đồng thời test trên từng instance. Không chỉ restart một pod.

### 31.8. Acceptance criteria cho rollout cache

- AS calls thực giảm với traffic token lặp lại mà không làm sai 401/403.
- Tất cả positive entries có bounded TTL, không qua `exp`.
- Cache active của một RS/issuer không phục vụ RS/issuer khác.
- Wrong issuer/audience/invalid schema không cache.
- AS outage + expired entry không vào handler.
- Revoke enforcement lag phù hợp risk SLA trên mọi region.
- mTLS/DPoP proof vẫn chạy trên cache hit.
- Logs/traces/cache keys không lộ bearer token hoặc AS caller credential.

## 32. Các anti-pattern về positive cache

| Anti-pattern | Rủi ro | Biện pháp |
| --- | --- | --- |
| Chỉ kiểm HTTP 200 rồi cache active | HTTP 200 có `active:false` | Parse boolean `active` |
| Cache token không có `exp` vô hạn | Revocation/expiry bypass | No-cache hoặc contract rõ |
| Cache TTL 1 giờ vì hit ratio cao | Revoke lag lớn | Risk/AS/expiry upper bound |
| Dùng `expireAfterAccess` và refresh mỗi hit | Có thể giữ stale active mãi | Absolute cacheUntil |
| Cache 503 như `active:true` | Fail-open | Unavailable ≠ verified |
| Cache 503 như `active:false` | False negative/outage masking | Phân loại lỗi |
| Khi AS down, tự gia hạn cacheUntil | Stale token accepted | Không extend |
| Reset TTL khi copy Redis→local | Evidence sống quá hạn | Preserve absolute deadline |
| Cache key chỉ raw token | Credential leak | HMAC + namespace |
| Dùng plain token fingerprint làm log label | Correlation/privacy leak | Safe reason enums |
| Dùng chung một cache cho mọi issuer | Cross-AS confusion | Issuer separation |
| Dùng chung caller projections | Metadata leak | RS caller namespace |
| Bỏ audience validation vì AS đã trả active | Cross-resource substitution | Verify aud |
| Copy delegate `ROLE_ADMIN` | Privilege elevation | Scoped authority mapping |
| Cache final `ALLOW` cho mọi object | BOLA/IDOR | Authorization per request |
| Cắt `cnf` khỏi cached entry ở bound route | DPoP/mTLS downgrade | Preserve/check proof |
| Coi `cnf` trong cache là proof hiện tại | Replay bypass | Request-level verification |
| Không giới hạn cache entry size | Memory DoS | Bounds/eviction |
| Không giới hạn cache misses | Token spraying | Rate/concurrency cap |
| Retry `active:false` liên tục | AS load amplification | Không retry inactive |
| Dùng AS caller secret làm HMAC key | Key coupling/rotation issues | Separate cache key secret |
| Bật cache chỉ bằng property tự chế | False assurance | Actual bean + integration test |
| Custom bean tự inject vào chính nó | Circular dependency/wrong wiring | Explicit delegate |
| Dùng `@WithMockUser` để đo introspection | Không chạy bearer filter | Real Bearer integration |
| Test POST 403 do CSRF nhưng kết luận scope deny | False confidence | Kiểm đúng reason |
| Log full cached principal | PII/credential disclosure | Minimal projection |
| Không đo revoke lag sau rollout | Không biết security trade-off | End-to-end telemetry |

## 33. Runbook khi bật/thay đổi positive cache

### 33.1. Trước khi triển khai

1. Xác nhận AS–RS contract, introspection endpoint/caller authorization, fields và token profiles.
2. Định nghĩa resource-by-resource **revoke SLA**, risk TTL và AS caching permissions.
3. Xác nhận `exp` representation/clock accuracy/safety margin.
4. Chọn metadata cần cache; bỏ PII/secret không cần.
5. Thiết kế cache key theo issuer, RS, audience, profile, policy version và HMAC.
6. Quyết định local vs distributed/hybrid cache, capacity/eviction/invalidation.
7. Đảm bảo request-level mTLS/DPoP proof và domain authorization độc lập.
8. Xác nhận AS replica consistency và cách đo revoke propagation.
9. Thiết kế timeout, retry budget, rate/concurrency guards và error taxonomy.
10. Review secret manager, HMAC rotation, logging/metrics privacy.

### 33.2. Unit và integration trước rollout

1. Test TTL min/expiry/clock skew; test no sliding expiration.
2. Test active true/false/malformed responses từ AS HTTP stub.
3. Test cache hit/miss cùng token và token khác nhau.
4. Test wrong issuer/audience/scope/policy version.
5. Test AS 401, 429, 503, timeout/TLS và cache expired.
6. Test Bearer filter + SecurityFilterChain + 401/403.
7. Test token revoke + AS replica lag và cache invalidation.
8. Test Redis/local tier absolute cacheUntil khi cần.
9. Test mTLS/DPoP proof trên cache hit.
10. Test raw token/PII không xuất hiện trong logs, traces, cache keys.

### 33.3. Canary production

1. Bật cache trên một phần RS instances/traffic.
2. So p50/p95/p99, AS QPS, cache hit/miss, error rates, heap usage.
3. Chạy synthetic active/inactive/wrong-audience tokens.
4. Thử AS outage ngắn trong môi trường test/staging hoặc controlled fault, không phá production tùy tiện.
5. Đo revocation lag trên từng region, so ngưỡng chấp nhận.
6. Kiểm các pods dùng đúng AS caller secret và HMAC key revisions.
7. Theo dõi số cache entries/evictions, cache miss storms, auth failure taxonomy.
8. Tăng rollout chỉ sau khi security và performance criteria đều đạt.

### 33.4. Khi có incident cần revoke khẩn cấp

- AS revoke token/grant có thẩm quyền; không chỉ xóa một cache entry.
- Invalidate local/distributed cache ở các RS liên quan bằng cơ chế có chứng cứ.
- Nếu không thể bảo đảm invalidation, tạm **tắt positive cache hoặc đặt TTL về 0** tại các resources bị ảnh hưởng (qua config/deploy đã kiểm).
- Đảm bảo AS replicas/regions đã hội tụ, không còn phát active true cho token revoked.
- Test synthetic token hoặc token test đặc biệt để xác nhận enforcement path, không dùng raw victim token trong logs.
- Không giữ `stale-while-revalidate` cho token status.
- Ghi incident timeline, affected regions, revoke commit time, deny time và corrective actions.

### 33.5. Rollback

Rollback phiên bản cache không được đồng nghĩa mở quyền: có thể quay về **uncached introspection** nếu AS đủ capacity. Nếu rollback binary và HMAC secret/caller credentials không tương thích, phối hợp secret rotation và cache invalidation. Không phục vụ cached active bằng code cũ đã thiếu audience/expiry validation.

## 34. Checklist triển khai

### Token và AS

- [ ] AS endpoint cố định và TLS trust đúng, caller credential bảo vệ.
- [ ] `active` phải boolean true trước khi positive-cache.
- [ ] Wrong issuer/audience/expired/invalid response không tạo positive entry.
- [ ] `exp` có contract rõ; không bao giờ cache vô hạn.
- [ ] AS read replica lag và revoke SLA được hiểu/đo.
- [ ] HTTP caching directives và AS caching policy được tôn trọng.

### TTL và cache engine

- [ ] Effective TTL là min của RS, AS, risk và `exp-now-margin`.
- [ ] `cacheUntil` là deadline tuyệt đối, không refresh theo access.
- [ ] Positive TTL không vượt `exp`, kể cả khi clock drift.
- [ ] Caffeine/Redis max entries/size, eviction, TTL đều có test.
- [ ] Cache key không chứa raw bearer token; có HMAC secret riêng.
- [ ] Cache namespace cách ly issuer, RS caller, audience/profile/policy.
- [ ] Policy version/secret rotation có invalidate/rollout plan.
- [ ] Cache misses có concurrency/rate limits.
- [ ] Single-flight chỉ được coi phạm vi instance trừ khi có distributed coordination.

### Authentication và authorization

- [ ] Spring Security Bearer filter dùng đúng custom introspector.
- [ ] Scope authorities chỉ từ AS-verified grants + RS allowlist.
- [ ] `SCOPE_*`/route/method checks vẫn chạy trên mỗi request.
- [ ] Tenant/object ownership vẫn được kiểm độc lập.
- [ ] mTLS/DPoP proof không được cache “pass” cho request sau.
- [ ] Multi-issuer/tenant/trust boundaries không bị gộp bởi cache.

### Resilience, privacy và vận hành

- [ ] `active:false` khác AS/transport unavailable.
- [ ] AS 429/503/timeout không sinh cached active/inactive giả.
- [ ] Cache expired + AS outage luôn fail closed.
- [ ] Có metrics AS QPS, p99, cache hit, eviction và revoke enforcement lag.
- [ ] Logs/traces/metrics không có raw token, HMAC fingerprint, PII, caller secret.
- [ ] Có fault-injection và E2E tests đúng 401/403 reason.
- [ ] Có incident revoke invalidation runbook và rollout rollback plan.
- [ ] Có regression tests cho Spring Security/Caffeine upgrades.

## 35. Câu hỏi tự kiểm tra

1. Vì sao RS phải gọi introspection cho opaque token?
2. `active:true` chứng minh điều gì và **không** chứng minh điều gì?
3. Positive cache khác negative cache và JWT JWKS cache ra sao?
4. HTTP 200 + `active:false` có được positive-cache không?
5. RFC 7662 bắt buộc field nào, và `exp` có bắt buộc không?
6. Vì sao token active tại 10:00:00 vẫn có thể revoked tại 10:00:01?
7. TTL positive cache cần lấy minimum của những giới hạn nào?
8. Vì sao không được cache qua `exp` dù configured TTL còn dài?
9. Khi `exp` chỉ còn 4 giây và margin 1 giây, TTL tối đa là bao nhiêu?
10. Cache key vì sao phải dùng HMAC thay raw token?
11. Plain SHA-256 token có giới hạn gì về privacy/correlation?
12. Vì sao issuer/RS caller/audience/policy version cần xuất hiện trong cache key?
13. Vì sao không lấy `X-Issuer` do client tự khai để chọn AS/cache namespace?
14. Cached `SCOPE_orders:read` có cho phép đọc mọi order không?
15. Khi policy scope mapping đổi, cached principal cũ cần xử lý gì?
16. Sliding TTL/`expireAfterAccess` có rủi ro thế nào với active verdict?
17. Caffeine dùng monotonic ticker nhưng vì sao vẫn cần kiểm `now < exp`?
18. Nếu AS trả `active:true` không có `exp`, khi nào được cache?
19. AS HTTP 503 khác `active:false` thế nào?
20. Vì sao AS outage không được tạo `Authentication` thành công giả?
21. Khi cache entry hết TTL mà AS đang down, RS phải làm gì?
22. Cache hit vẫn cần kiểm audience/scope/tenant/proof không?
23. `cnf.x5t#S256` trong cached response cần đối chiếu với cái gì?
24. DPoP proof phải được kiểm mỗi request ở những trường nào?
25. Single-flight giúp khi 500 request cùng token thế nào?
26. Single-flight có ngăn 500 token ngẫu nhiên khác nhau không?
27. Khi dùng 10 pods local cache, có còn duplicate AS calls không?
28. Tại sao giảm RS TTL chưa chắc giảm revoke lag khi AS replica stale?
29. Distributed cache vì sao phải giữ absolute `cacheUntil` qua các tầng?
30. Nếu invalidate event bị mất, thành phần nào giới hạn stale exposure?
31. HMAC secret rotation có thể làm gì với cache entries cũ?
32. Vì sao không log full introspection response hoặc raw `Authorization` header?
33. Chỉ số nào dùng để đo performance và chỉ số nào bắt buộc để đánh giá security?
34. Vì sao một cache hit ratio 99.9% có thể là dấu hiệu cấu hình không an toàn?
35. `@WithMockUser` có chứng minh introspection cache hoạt động không?
36. Làm sao test 403 do insufficient_scope thay vì 403 do CSRF?
37. AS HTTP caching directives ảnh hưởng application cache policy như thế nào?
38. Kế hoạch rollback an toàn khi positive cache gây rủi ro revoke lag là gì?
39. Khi chọn TTL cho Billing và Reports, yếu tố nào có thể khiến chúng khác nhau?
40. Thế nào là một positive introspection cache vừa nhanh vừa fail closed?

## 36. Ghi nhớ

**Cache active response là tối ưu có điều kiện**, không phải thay thế xác minh OAuth. Với opaque access token, RS có thể ghi nhớ AS đã trả `active:true` **cho token và trust context cụ thể**, nhưng chỉ trong TTL ngắn được kiểm soát.

**Những bất biến quan trọng nhất:**

- Positive-cache **chỉ** kết quả active đã được AS-backed delegate xác minh và metadata/context đã validate.
- `TTL` phải không vượt `exp`, AS/RS/risk policy; không có sliding expiration làm kéo dài verdict.
- Cache key phải HMAC token và cách ly issuer, RS caller, audience/profile, policy version.
- Không cache `active:false` như active; không cache timeout/429/503 thành token verdict.
- AS revoke có thể làm cached `active:true` stale. Cần thiết kế/đo revocation lag end-to-end, kể cả AS replicas và multi-region.
- Cache hit không bỏ scope/route, tenant/object authorization hoặc mTLS/DPoP proof của request hiện tại.
- Cache hit ratio và latency cải thiện chỉ là **một nửa** thành công; nửa còn lại là đúng quyền, privacy, fail-closed và đáp ứng revoke SLA.

Mô hình ngắn gọn:

```text
Bearer opaque token
    -> trusted scoped/HMAC positive-cache lookup
         -> FRESH verified active evidence ? use within TTL
         -> MISS ? AS RFC 7662 introspection
                    -> active=true + trusted metadata => cache within limits
                    -> active=false => reject
                    -> unavailable => fail closed
    -> current token/context/expiry safeguards
    -> request sender proof when required
    -> scope/method + tenant/object authorization
    -> protected business operation
```

**Đừng tối ưu hóa bằng cách cấp quyền khi nguồn sự thật không thể xác minh được.** Một cache an toàn phải biết **khi nào không được tin cache nữa**.

### Tài liệu chuẩn và tham khảo

**OAuth / token standards:**

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, metadata, `exp`, bảo vệ caller và caching security considerations.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): thu hồi token trước expiry.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access token, scope, grants và token endpoint.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer header, `invalid_token` và `insufficient_scope`.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource/audience restrictions.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS client authentication và sender constraint.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): DPoP binding, proof và replay prevention.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth threat mitigation.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): `Cache-Control`, `no-store` và HTTP cache semantics.

**Spring Security / Spring Boot / Caffeine:**

- [Spring Security Reference — Servlet OAuth 2.0 Resource Server, Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): introspection, principal và custom introspector.
- [Spring Security Reference — Authentication Architecture](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html): provider, `SecurityContext` và authentication.
- [Spring Security Reference — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): scope authorities và route authorization.
- [Spring Boot Reference — Spring Security](https://docs.spring.io/spring-boot/reference/web/spring-security.html): configuration/autoconfiguration.
- [Spring Boot Reference — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): properties và secrets.
- [Caffeine GitHub — High Performance Java Caching Library](https://github.com/ben-manes/caffeine): cache API, size limits và eviction.
- [Caffeine Wiki — Expiration](https://github.com/ben-manes/caffeine/wiki/Eviction): time-based expiration và size-based eviction.

*Các URI, tokens, identities, số giây TTL, Java/Caffeine code và metrics trong bài chỉ là ví dụ. Phải đối chiếu AS caching contract, Spring Security/Caffeine API của phiên bản triển khai, chạy các tests trong môi trường test và tiếp tục Content QA/refactor chuyên môn tại STEP 6. Bước hiện tại chỉ là soạn nội dung STEP 4.*
