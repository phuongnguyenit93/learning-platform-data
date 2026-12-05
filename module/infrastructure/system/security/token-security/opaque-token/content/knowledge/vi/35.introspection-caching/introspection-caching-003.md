# Cache inactive response trong OAuth 2.0 Token Introspection

**Chương:** Introspection caching  
**Mô-đun:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

Khi Resource Server (RS) nhận **opaque access token**, nó thường không thể tự đọc chuỗi token để xác định token có còn hiệu lực, đã bị thu hồi, thuộc audience nào hoặc có scope gì. RS gửi yêu cầu **token introspection** tới Authorization Server (AS) theo **RFC 7662**. Phản hồi `{"active": false}` cho biết AS **không công nhận token đang active trong ngữ cảnh bên introspect tại thời điểm trả lời**.

**Cache inactive response** (hay *negative caching*) là lưu **tạm thời và có giới hạn** kết luận `active:false` để các lần kiểm lại **cùng token trong cùng ngữ cảnh tin cậy** không phải gọi AS liên tục. Cách làm này có thể giảm tải khi Client vô tình gửi token đã vô hiệu hoặc attacker thử hàng loạt request lặp với một token sai. Tuy nhiên, **negative cache không phải một danh sách token bị thu hồi vĩnh viễn**. Một token đang inactive có thể trở nên active sau đó do `nbf`, độ trễ đồng bộ token mới phát hoặc quy tắc AS cụ thể; việc cache sai sẽ gây **false denial**, phá khả năng phục vụ và thậm chí tạo kênh rò trạng thái.

Bài này thiết kế negative cache từ **hợp đồng phản hồi RFC 7662** tới thực tế **Spring Security `OpaqueTokenIntrospector`**: phân loại đúng `active:false` và lỗi hạ tầng, chọn TTL nhỏ hoặc tắt cache, tôn trọng `Cache-Control`, cô lập cache theo issuer/RS/tenant/audience, bảo vệ key bằng HMAC, phòng cache-exhaustion DoS, xử lý race và có kiểm thử. Các liên hệ với **JWT, scope, expiration, revocation, caching positive, timeout, fail-closed và sender-constrained tokens** được đặt đúng ranh giới tin cậy.

> **Phạm vi:** OAuth 2.0 Token Introspection (**RFC 7662**), Spring Security **Servlet Resource Server 6.5+/7.x**, Java 17+. Ví dụ code minh họa một cache nội bộ quy mô nhỏ bằng Caffeine; một adapter HTTP thực tế phải kiểm JSON schema, quyền của introspection caller, cache-control headers và hợp đồng AS. Không có quy định rằng **mọi response `active:false` đều được cache** hoặc **Spring Security mặc định bật negative caching**.

## 1. Negative cache là gì? Khác positive cache thế nào?

Giả sử Client gửi cùng một token không hợp lệ nhiều lần:

```http
GET /orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opa_DEMO_INVALID_TOKEN
```

RS gọi AS:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <RESOURCE_SERVER_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=opa_DEMO_INVALID_TOKEN&token_type_hint=access_token
```

AS trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

Nếu chính sách AS–RS **cho phép lưu trong cửa sổ rất ngắn**, RS có thể ghi một marker an toàn:

```text
cache key: HMAC(secret, trusted_namespace || token)
cache value: INACTIVE
expires: monotonic_now + permitted_negative_ttl
```

Request tiếp theo với **cùng token và cùng ngữ cảnh** gặp negative-cache hit, RS **từ chối credential** mà không gọi AS lần nữa. Khi marker hết TTL, RS phải **introspect lại** nếu cần biết trạng thái hiện tại.

| Khía cạnh | Positive cache | Negative cache |
|---|---|---|
| Điều được lưu | Kết luận `active:true` cùng metadata cần thiết. | Marker `active:false`, thường **không cần PII hoặc claims**. |
| Ảnh hưởng khi stale | Có thể **cho phép** token đã hết hạn/thu hồi. | Có thể **từ chối** token sau đó đã active. |
| TTL liên quan `exp` | Phải không vượt hạn token và freshness policy. | Thường **không có `exp` đáng tin** từ response inactive để suy TTL. |
| Hợp đồng privacy | Chỉ lưu metadata cần cho RS. | Không lưu `username`/`sub` hay lý do vô hiệu nếu AS không công bố. |
| Rủi ro tải | Positive cache giảm calls từ token hợp lệ. | Negative cache giúp khi **cùng token sai lặp lại**, nhưng token guessing ngẫu nhiên có thể làm đầy cache. |
| Khi AS timeout | Không biến lỗi thành success; dùng entry còn hạn chỉ nếu được phép. | **Không tạo negative entry từ timeout**. |

**Negative caching là tối ưu hiệu năng có rủi ro về freshness/availability**, không phải yêu cầu bắt buộc của OAuth 2.0. **Mặc định an toàn nhất khi chưa có hợp đồng AS–RS là không cache inactive response.**

## 2. RFC 7662: ý nghĩa chính xác của `active:false`

Theo RFC 7662, **`active` là trường Boolean bắt buộc** trong response introspection hợp lệ. Các thông tin `scope`, `sub`, `aud`, `exp`, `client_id`, `iss`... nhìn chung là **optional** và tùy quyền AS cấp cho bên hỏi.

### Token còn active

```json
{
  "active": true,
  "scope": "orders:read",
  "sub": "ord_sub_abc",
  "client_id": "orders-web",
  "aud": ["api://orders"],
  "exp": 2000000600
}
```

### Token inactive

```json
{
  "active": false
}
```

Một response `active:false` **không tiết lộ lý do cụ thể**. AS có thể trả như vậy vì token không tồn tại, đã hết hạn, đã bị revoke, chưa có hiệu lực, hoặc bên hỏi **không được phép nhận thông tin token**. RS không được suy rằng token chắc chắn “bị revoke vĩnh viễn” rồi cache không giới hạn.

### AS HTTP 200 không đồng nghĩa credential hợp lệ

AS có thể xử lý introspection request đúng và trả HTTP 200, trong khi body vẫn có `active:false`. Ngược lại, AS trả HTTP 401 do **credential của RS** sai là một lỗi **RS→AS authentication**, không phải kết luận token của Client `active:false`.

| Kết quả | Bằng chứng RS nhận được | Có phải dữ liệu negative-cache candidate? |
|---|---|---|
| HTTP 200 + `{"active":false}` đúng schema, từ AS đáng tin. | **Kết luận token không active** tại thời điểm/đối với caller đó. | **Có thể**, nếu AS policy và HTTP cache directives cho phép. |
| HTTP 200 + `{"active":true,...}`. | Token active ở thời điểm introspect. | **Không**; thuộc positive path, phải kiểm audience/scope. |
| HTTP 200 + `{"active":"false"}`. | Sai schema (string thay Boolean). | **Không**; lỗi protocol, fail closed. |
| HTTP 200 + body thiếu `active`. | Sai contract. | **Không**. |
| AS HTTP 401/403. | Credential/phân quyền RS sai hoặc request không được chấp nhận. | **Không**. |
| AS HTTP 429. | Rate limit/throttling. | **Không**. |
| AS HTTP 5xx. | AS hoặc dependency không sẵn sàng. | **Không**. |
| DNS/TLS/connect/read timeout. | Không có quyết định token đáng tin. | **Không**. |
| Proxy trả HTML/JSON lỗi, response bị cắt. | Không có introspection body hợp lệ. | **Không**. |
| Local audience validation fail với `active:true`. | Token có thể active nhưng **không dành cho RS này**. | **Không nên** cache như global `active:false`; là policy denial theo audience. |

**Điểm nguy hiểm:** Một `BadOpaqueTokenException` ở Spring Security **không tự chứng minh AS thực sự trả `active:false`** nếu exception có thể do decorator kiểm audience/tenant, custom converter hoặc lỗi metadata. Chỉ tạo negative entry ở **ranh giới đã phân loại chắc chắn kết quả AS**, không bắt chung mọi `AuthenticationException`.

## 3. Luồng xử lý không cache và có negative cache

### Không negative caching

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Resource Server
    participant AS as Authorization Server
    C->>RS: Bearer A (invalid)
    RS->>AS: POST /introspect token=A
    AS-->>RS: active=false
    RS-->>C: 401 invalid_token
    C->>RS: Retry same A
    RS->>AS: POST /introspect token=A
    AS-->>RS: active=false
    RS-->>C: 401 invalid_token
```

### Negative caching có kiểm soát

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Resource Server
    participant N as Negative Cache
    participant AS as Authorization Server
    C->>RS: Bearer A
    RS->>N: lookup(key(A, trusted_context))
    N-->>RS: MISS
    RS->>AS: POST /introspect token=A
    AS-->>RS: active=false; cache permitted
    RS->>N: put INACTIVE with short TTL
    RS-->>C: 401 invalid_token
    C->>RS: Retry A before TTL
    RS->>N: lookup(key(A, same_context))
    N-->>RS: HIT: INACTIVE
    RS-->>C: 401 invalid_token
    Note over RS,N: Khi TTL hết, phải kiểm AS lại
```

**Cache HIT không đồng nghĩa một lần AS xác minh mới.** Các metric `lastVerifiedAt` và `cacheValidUntil` phải phản ánh thời gian thực, không cập nhật `lastVerifiedAt` mỗi khi hit.

## 4. Vì sao người ta muốn cache inactive response?

### Tình huống A: Client dùng token đã hết hạn lặp lại

Mobile Client gặp lỗi refresh, tiếp tục gửi `Authorization: Bearer A` hàng trăm lần. Mỗi request tới RS có thể tạo một introspection call, gây tải không cần thiết. Negative cache TTL rất ngắn có thể tránh lặp AS check khi **cùng token**.

### Tình huống B: Một token bị revoke vẫn được phát lại

Một Client logout nhưng có request queue cũ hoặc attacker giữ bản sao raw token. AS đã trả `active:false`; negative cache giúp từ chối nhanh những request lặp trong **cửa sổ được chấp thuận**.

### Tình huống C: Load spike hoặc bot thử token

Attacker có thể gửi liên tiếp một token sai. Negative cache giảm remote calls **nếu token giống nhau**; nhưng nếu attacker gửi **hàng triệu chuỗi ngẫu nhiên khác nhau**, mỗi chuỗi là một miss và một candidate cache entry mới.

| Mẫu traffic | Negative cache hữu ích? | Cần thêm biện pháp |
|---|---|---|
| Cùng một expired token gửi 1.000 lần. | **Có thể** giảm số introspection calls đáng kể. | Rate limit Client, fix refresh logic. |
| 1.000 token ngẫu nhiên khác nhau. | Hầu như **không**, hit rate gần 0. | Rate limit, quota, bulkhead, pool cap, bỏ qua insert khi đầy. |
| Request retry do AS timeout. | **Không**, vì timeout không được cache inactive. | Timeout budget, breaker, phân loại dependency errors. |
| Token mới phát nhưng replicas lag. | **Có hại** nếu cache false quá lâu. | Short/zero TTL, issuer consistency và instrumentation. |
| RS introspection credential sai. | **Không**; không phải token inactive. | Alert/configuration fix, tuyệt đối không cache false. |

**Câu hỏi trước khi bật:** Tỷ lệ request dùng **cùng token inactive lặp lại** có cao không? Nếu không, negative cache có thể tiêu bộ nhớ mà không giảm chi phí AS đáng kể.

## 5. Những lý do `active:false` có thể thay đổi theo thời gian

Đừng coi trạng thái inactive như một định luật bất biến với mọi AS. Những tình huống thực tế:

1. **`nbf` trong tương lai:** token chưa có hiệu lực tại `T0`, nhưng có thể active ở `T1` khi qua `nbf`.
2. **Issuance replication lag:** AS primary đã phát token nhưng introspection replica chưa nhìn thấy bản ghi, nên trả false tạm thời.
3. **Grant/Client policy thay đổi:** hệ thống nội bộ có thể có cơ chế khóa/mở lại grant hoặc policy tác động đến active.
4. **Introspection authorization context:** RS A không được quyền xem token nên nhận false; RS B có quyền và nhận metadata active.
5. **Audience/tenant routing thay đổi:** token được AS nhận biết ở một trusted context khác; key chung có thể khiến một response false được áp sai.
6. **Deployment migration / token-store restore:** rollout không đồng bộ có thể gây false negative tạm ở một vùng.
7. **Token string reuse:** trong một hệ thống thiết kế lỗi, token cũ có thể bị tái phát với cùng chuỗi — **không được thiết kế dựa vào token reuse**, nhưng test giúp phát hiện vi phạm.

### Timeline false negative do replication lag

```text
T0: AS primary phát token A -> trả A cho Client.
T0+20ms: Client gọi RS ở region B.
T0+30ms: AS introspection replica B chưa thấy A -> active=false.
T0+35ms: RS cache INACTIVE(A) trong 30 giây.
T0+80ms: Replica B đã nhận token A -> active=true.
T0+100ms: Client retry A, RS cache hit -> vẫn từ chối.
...
T0+30s: Cache hết TTL, RS hỏi AS lại -> active=true.
```

Trong ví dụ, AS chỉ lag **50ms**, nhưng negative cache biến lỗi thoáng qua thành **30 giây mất khả năng truy cập** cho một token hợp lệ. Vì thế **TTL cho inactive thường cần ngắn hơn nhiều so với positive TTL**, hoặc bằng 0 khi consistency chưa được đảm bảo.

### Hậu quả người dùng nhìn thấy

- Login vừa thành công nhưng API liên tục trả 401.
- Client tưởng token invalid, refresh/lặp login nhiều lần, làm AS càng quá tải.
- Các RS node có cache khác nhau, người dùng gặp 401/200 không ổn định.
- Một region bị “mắc kẹt inactive” lâu hơn AS replication delay.

**Không sửa bằng cách trả `active:true` khi cache miss**. Cách đúng là đo consistency, quản lý TTL và kiểm AS có trách nhiệm cho trạng thái active.

## 6. Token revoke và expired: vì sao vẫn không cache vô hạn?

Một token revoked hoặc expired **thường** không trở lại active theo chính sách chuẩn, nhưng response RFC 7662 chỉ cho RS biết `active:false`, **không bắt buộc nói nguyên nhân**. Nếu AS không cung cấp phân biệt, RS không thể biết entry đó thuộc trạng thái terminal hay tạm thời.

Ngay cả khi AS cho biết “revoked” trong một extension được phân quyền, cache vẫn cần xét:

- Token có được bảo đảm **không bao giờ tái cấp với cùng opaque value**?
- AS có quy tắc khôi phục grant/Client hay thay đổi policy ảnh hưởng active?
- Response có `Cache-Control: no-store` hay thời hạn cache tối đa riêng?
- Bên introspection caller được phép dùng thông tin đó cho RS/audience nào?
- Có yêu cầu privacy/xóa dữ liệu hoặc retention đối với marker cache?

**Không dùng positive cache TTL hoặc token `exp` để suy negative TTL** vì inactive response có thể **không có `exp`**. TTL của marker phải được quyết định bằng **một hợp đồng freshness độc lập**.

## 7. Quy tắc chọn TTL: ngắn, bounded hoặc không cache

Một công thức thiết kế thận trọng:

```text
if NOT trusted_AS_response_active_false:
    do_not_negative_cache()

if HTTP_Cache_Control_no_store OR policy_forbids_cache:
    do_not_negative_cache()

if no_explicit_AS_RS_freshness_contract:
    do_not_negative_cache()

negative_ttl = min(
    local_negative_ttl_cap,
    AS_allowed_negative_ttl,
    consistency_freshness_budget
)

if negative_ttl <= 0:
    do_not_negative_cache()
```

Các biến `local_negative_ttl_cap`, `AS_allowed_negative_ttl`, `consistency_freshness_budget` là **giới hạn do hệ thống định nghĩa**, **không phải** trường JSON bắt buộc của RFC 7662. Cần xét cả `max-age` và những directive HTTP khác theo AS contract nếu có.

### Ví dụ số học minh họa

```text
Local maximum negative TTL:          3 seconds
AS permits caching for at most:      2 seconds
Measured issuance consistency SLA:  500 milliseconds

Effective negative TTL:
    min(3s, 2s, 0.5s) = 0.5s
```

Con số trên **không phải best-practice universal**. Nếu AS không cam kết trạng thái inactive ổn định ít nhất 500ms, hoặc AS bắt `no-store`, kết quả là **không cache**. Giá trị “2 giây” trong bài chỉ là **fixture để học**, không phải cấu hình production được khuyến nghị cho mọi dịch vụ.

### So sánh negative TTL với positive TTL

```text
Positive:
    cap by token exp, AS policy, revocation freshness, no-store.
    Main risk if stale: unauthorized access.

Negative:
    cap by AS permission, consistency/future activation budget, no-store.
    Main risk if stale: valid token denied.
```

**Không đặt TTL bằng `expires_in` response token issuance** hoặc `exp` khi đang nhìn một `{"active":false}` không có metadata tương ứng.

## 8. `Cache-Control` và hợp đồng AS–RS

Introspection response có thể đi kèm HTTP cache directives, ví dụ:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"active":false}
```

`no-store` chỉ thị **không lưu response**. Với một cache ứng dụng được suy ra từ response, chính sách an toàn là **không lưu cả derived inactive marker** nếu mục đích là giữ kết luận được AS cấm cache. Không được chỉ “bỏ body nhưng lưu boolean active:false” rồi cho rằng đã tuân thủ.

### Bốn tình huống policy

| AS response/policy | Hành vi nên thực hiện |
|---|---|
| `Cache-Control: no-store` | **Không negative cache** response hoặc marker suy ra từ nó. |
| AS cấm caching trong tài liệu/hợp đồng dù header vắng mặt. | **Không negative cache**. |
| AS cho phép tối đa 1 giây, local cap 3 giây. | TTL **không quá 1 giây**, còn chịu consistency budget. |
| Không rõ AS có cho cache response inactive không. | **Mặc định tắt negative cache**. |

**Quan trọng với Spring Security:** `OpaqueTokenIntrospector.introspect(String)` thường trả **principal** hoặc ném exception; interface này **không trả nguyên HTTP response headers** cho caller. Một wrapper chỉ bắt `BadOpaqueTokenException` không thể tự biết AS có `no-store` hay không. Nếu cần negative caching đúng policy, phải thiết kế **adapter ở tầng HTTP introspection** hoặc có hợp đồng AS đủ rõ và được thực thi ở transport.

### HTTP cache và application cache

Không nên nhầm:

- Reverse proxy/shared cache nhìn HTTP response introspection.
- Local in-memory cache trên RS.
- Distributed Redis/Memcached chứa marker.
- Caching trong AS/Token Store.

Các tầng có **trust boundary** và quyền xem response khác nhau. Một proxy dùng cache key chỉ là URI `/introspect` mà bỏ qua body/token hoặc credential caller có thể **trả nhầm trạng thái giữa token hoặc RS** — một lỗi cực kỳ nghiêm trọng. **Không dựa vào shared HTTP cache** nếu chưa bảo đảm cache key, auth handling và directive.

## 9. Key negative cache: không chỉ là raw token

Một kết luận `active:false` có thể phụ thuộc vào **ai hỏi AS**. Key đúng cần ràng buộc **token và ngữ cảnh tin cậy**:

```text
key = HMAC-SHA256(
    cache_secret,
    encode(
      AS_or_issuer_id,
      resource_server_id,
      introspection_caller_identity,
      audience_or_resource_context,
      trusted_tenant_namespace,
      token_kind_if_semantically_required,
      policy_version,
      raw_token
    )
)
```

### Vì sao cần namespace?

| Thành phần | Nếu bỏ có thể xảy ra gì? |
|---|---|
| AS/issuer | Token được hỏi ở AS A nhận false, làm RS từ chối token cùng chuỗi vốn hợp lệ ở AS B. |
| Introspection client/RS identity | AS trả false vì RS A thiếu quyền, RS B bị dùng chung cache và từ chối nhầm. |
| Audience/resource policy | False cho API A bị áp nhầm sang B hoặc data cache không thuộc route đích. |
| Tenant boundary | Cache cross-tenant tạo denial hoặc lộ metadata theo cách tương quan. |
| Policy version | Quy tắc audience/scope/tenant thay đổi nhưng marker cũ còn hiệu lực không đúng. |
| Raw token | Không phân biệt các credential khác nhau. |

**Chỉ đưa context có nguồn đáng tin vào namespace.** Không lấy `issuer`, `tenant_id` hay `audience` trực tiếp từ header tự khai của Client rồi dùng làm căn cứ routing AS hoặc cấp quyền.

### `token_type_hint` có cần trong key?

Theo RFC 7662, `token_type_hint` là **hint**, không phải chứng cứ token kind. Nếu AS theo chuẩn bỏ qua hint khi cần và kết luận có ngữ nghĩa như nhau, key không nhất thiết cần hint. Nếu hệ thống có **profile/endpoint contract cụ thể** làm kết quả phân biệt token kind/caller, key phải phản ánh **ngữ cảnh thực sự có ảnh hưởng**, không tin một hint tùy ý như bằng chứng đã xác minh.

## 10. Không đưa raw bearer token vào Redis key hoặc log

Opaque access token vẫn là **bearer credential**: ai sở hữu token có thể thử sử dụng nó cho tới lúc hết hạn hoặc bị revoke. Nếu Redis keys, metrics, traces hoặc log ghi raw token, cache có thể trở thành nguồn rò bí mật mới.

### Các lựa chọn biểu diễn key

| Biểu diễn | Tác động |
|---|---|
| Raw token string. | **Không nên** lưu dưới dạng key/label dễ đọc ở logs, metrics hoặc export. |
| `SHA-256(token)` không khóa. | Giảm lộ trực tiếp nhưng token entropy thấp/predictable có thể bị đoán offline; không bảo đảm che được nguồn. |
| **`HMAC-SHA256(secret, context || token)`**. | Keyed lookup tag khó xác minh offline khi không có cache secret; phù hợp hơn để tránh lộ token trong key. |
| Random cache entry ID không gắn token. | Không hỗ trợ lookup ổn định trừ khi có mapping riêng phải bảo vệ. |

### Yêu cầu khi dùng HMAC

1. Key HMAC phải được sinh ngẫu nhiên đủ mạnh, lưu trong **Secret Manager/KMS**.
2. Dùng **framing/length-prefix encoding** để tránh collision do nối các trường không phân ranh.
3. Không đưa HMAC key hoặc raw token vào exception/log.
4. Lên kế hoạch **key rotation**: cache entries key cũ không thể tra bằng key mới; thường flush cache/bắt đầu namespace version mới là chấp nhận được.
5. HMAC tag không thay authorization kiểm scope/audience; nó chỉ là khóa lookup.
6. Bảo vệ Redis/cache service bằng TLS, ACL và encryption phù hợp; **hết TTL và xóa dữ liệu** theo retention.

**Không có hash nào khiến một token bị lộ ngoài cache trở nên vô hại.** Bí mật token gốc phải được bảo vệ ở HTTP header, introspection POST body, memory dumps và telemetry.

## 11. Không cache lỗi: phân loại ở đúng tầng

Một anti-pattern phổ biến:

```text
try:
    introspect(token)
catch (any exception):
    cache.put(token, INACTIVE, ttl=10min)
    deny()
```

**Sai**: AS outage hoặc TLS lỗi bị biến thành “token inactive” được giữ đến 10 phút; kể cả khi AS hồi phục, user hợp lệ vẫn bị khóa trong negative cache.

### Phân loại kết quả thành các lớp riêng

```text
Trusted introspection outcome
  |
  +-- ACTIVE
  |     -> Principal / positive validation path
  |
  +-- INACTIVE (HTTP 200, strict boolean active:false)
  |     -> Deny token
  |     -> Optional short negative cache if explicitly permitted
  |
  +-- AS_AUTH_ERROR (401/403)
  |     -> Dependency/configuration error
  |     -> Never negative-cache token
  |
  +-- AS_RATE_LIMITED (429)
  |     -> Dependency throttling/backoff
  |     -> Never negative-cache token
  |
  +-- AS_UNAVAILABLE (timeout/network/5xx)
  |     -> Fail closed without untrusted state
  |     -> Never negative-cache token
  |
  +-- PROTOCOL_ERROR (malformed JSON or missing active)
        -> Fail closed, surface integration error
        -> Never negative-cache token
```

**Cách an toàn để triển khai:** ở tầng HTTP adapter có thể phân biệt strict `active:false` từ **trusted AS response**, lỗi transport và lỗi policy; sau đó mới quyết định có cache marker hay không. Một decorator `OpaqueTokenIntrospector` bọc bên ngoài tất cả validators có thể **không còn đủ ngữ nghĩa** để cache đúng.

### Không phân loại `401` từ RS là negative response của AS

Một HTTP 401 mà **Resource Server trả về Client** có thể đến từ token invalid, thiếu bearer token, malformed header hoặc policy. Chỉ có **introspection HTTP response body do AS xác thực** mới là nguồn `active:false` cho negative-cache decision. **Không cache tất cả API 401 theo token**.

## 12. Cache key cardinality và DoS

Opaque tokens được thiết kế có entropy cao. Attacker có thể gửi **mỗi request một token khác nhau**, dẫn đến:

```text
1,000 HTTP requests/second
1,000 different fake tokens/second
AS responds active=false
Negative cache attempts 1,000 inserts/second
```

Nếu mỗi entry giữ 256 byte metadata + overhead (chỉ là ví dụ), một cache không giới hạn có thể tiêu nhiều bộ nhớ. Nguy cơ không chỉ là RAM:

- Áp lực GC/CPU cho HMAC, allocations và eviction.
- Cache hit rate gần 0 nhưng mỗi request vẫn gọi AS.
- Eviction của **positive cache hữu ích** nếu dùng chung budget.
- Redis network traffic cao hơn nhờ ghi negative entries cho token chỉ xuất hiện một lần.
- Cache miss storms khi AS chịu token guessing.

### Biện pháp bắt buộc nếu bật negative caching

1. **Maximum entries / memory weight** rõ ràng, TTL ngắn và automatic eviction.
2. **Tách budget** positive và negative caches để token guessing không đẩy hết valid entries.
3. **Rate limit** theo credential source/client/IP/network policy trước hoặc song song introspection, tránh AS bị dùng như token oracle.
4. **Bulkhead/concurrency cap** và queue bounded cho HTTP introspection.
5. **Không cache mọi 401 API**, chỉ AS strict inactive.
6. **Monitor hit rate và unique keys inserted/sec**; tắt negative caching nếu write-amplification cao hơn lợi ích.
7. Có thể dùng **admission policy** chỉ cache sau khi một token lặp lại, nhưng phải đo thêm trạng thái cần lưu và tránh bị attacker lạm dụng.

**Không coi negative cache là biện pháp chính chống token guessing**. Nó hiệu quả nhất khi **token sai lặp lại**, không phải khi attacker gửi vô hạn token ngẫu nhiên.

## 13. Single-flight, cache stampede và đồng thời

Ngay cả khi tất cả request dùng **một** token invalid, nếu chúng đến cùng lúc khi cache miss:

```text
Request 1: cache MISS -> call AS
Request 2: cache MISS -> call AS
Request 3: cache MISS -> call AS
...
Request 200: cache MISS -> call AS

AS replies inactive after 200ms.
All 200 requests have already generated remote calls.
```

Negative cache **một mình không ngăn thác lũ trước khi entry đầu tiên xuất hiện**.

### Single-flight theo key

```text
key = HMAC(context, token)

if negative_cache.contains(key):
    deny
else:
    join_or_create_one_inflight_introspection(key)
    wait_with_deadline()
    if AS says trusted active:false and cache_allowed:
        insert_short_negative_marker(key)
    else if AS says active:true:
        validate_token_and_return_principal()
    else:
        propagate_dependency_error()
```

**Cẩn thận với single-flight kết quả active:** Trong kiến trúc AS trả metadata khác nhau theo Resource Server, không được share in-flight key giữa RS/tenant/audience khác nhau. Và nếu **per-request sender binding** (DPoP/mTLS), có thể chia sẻ **introspection metadata**, nhưng **không chia sẻ kết luận proof validation** của request trước.

### Deadline và cleanup

- Các request tham gia single-flight phải có **deadline riêng**; không chờ vô hạn leader.
- Khi leader timeout/AS lỗi, **xóa in-flight entry** để có thể retry về sau; **không** lưu lỗi thành inactive.
- Tránh một token bị attacker giữ leader sống vô hạn hoặc tạo lock contention toàn hệ thống.
- Nếu cache down, không dùng một “fake negative result” để che lỗi; hoặc gọi AS có bulkhead, hoặc fail closed theo dependency policy.

## 14. Race condition giữa cache và AS

Các yêu cầu đồng thời có thể tạo kết quả ở các mốc thời gian khác nhau:

```text
T0: Request A introspect token X -> AS replica 1 trả inactive.
T1: Replica 2 đã thấy token X newly issued -> active.
T2: Request B introspect X -> active.
T3: Kết quả A đến muộn và ghi negative cache.
T4: Request C nhận negative-cache hit -> 401 dù token active.
```

**Một negative marker cũ không được phép áp đảo bằng chứng active mới hơn**, nếu hệ thống có cơ chế version/order đáng tin để phân biệt. Một số phương án:

- TTL rất ngắn hoặc **zero** khi trạng thái AS có thể thay đổi từ false→true.
- **Single-flight theo token/context** để giảm kết quả trái chiều trong cùng cửa sổ.
- Khi thấy **verified active**, xóa negative marker tương ứng trước khi cho request đi tiếp.
- Nếu AS có **monotonic version/generation** được xác thực và hợp đồng cho phép, gắn version vào cache update bằng compare-and-set.
- Với distributed cache, dùng transaction/CAS hoặc policy chống **late stale write**; test race trong nhiều node.

**Không giải quyết bằng cách “luôn ưu tiên active” bất kể thời gian**: token có thể sau đó bị revoke. Khi positive/negative results cạnh tranh, cần **thứ tự thời gian và thẩm quyền** rõ, không đặt một lựa chọn mặc định có thể tạo fail-open.

## 15. Cô lập multi-tenant, multi-AS và nhiều Resource Server

Trong hệ thống phân tán:

```text
Issuer A / Tenant A --- orders-api --- RS credential orders-rs
Issuer A / Tenant B --- payments-api --- RS credential payments-rs
Issuer B / Tenant A --- reports-api --- RS credential reports-rs
```

Một token có thể **inactive khi một RS không được phép introspect**, nhưng AS vẫn có trạng thái active cho một RS khác. Nếu cache key chỉ là `HMAC(token)` và dùng chung cache, negative marker của RS A có thể gây **cross-service denial** tại RS B.

### Hợp đồng isolation tối thiểu

| Chiều | Cách cô lập |
|---|---|
| AS/issuer | Namespace và credential riêng theo AS, không gửi token sai AS. |
| Resource Server identity | RS có quyền introspection riêng; cache marker scope đúng caller. |
| Audience | Policy của route/RS đích; không lấy audience tự khai từ Client. |
| Tenant | Namespace hoặc cache instance riêng theo trust boundary. |
| Token kind | Nếu AS/contract phân biệt ngữ nghĩa kết quả theo loại, có context đã xác minh. |
| Policy version | Flush/rotate key khi validation policy thay đổi làm kết quả cũ không còn hợp lệ. |

**Không đẩy raw token của AS A sang AS B chỉ để xem bên nào trả active**. Với opaque token, issuer routing phải dựa vào cấu hình và trust boundary đáng tin, tránh SSRF và tiết lộ bearer credential.

## 16. Spring Security: nên đặt negative cache ở tầng nào?

Trong Spring Security Servlet, đường đi điển hình:

```mermaid
flowchart TD
    A["Client: Authorization Bearer A"] --> B["BearerTokenAuthenticationFilter"]
    B --> C["OpaqueTokenAuthenticationProvider"]
    C --> D["OpaqueTokenIntrospector"]
    D --> E{"Negative cache HIT?"}
    E -->|"Có"| F["Deny token: BadOpaqueTokenException"]
    E -->|"Không"| G["Trusted AS HTTP introspection client"]
    G --> H{"Kết quả đã phân loại"}
    H -->|"active=true"| I["Principal -> audience/scope validation"]
    H -->|"active=false, caching allowed"| J["Insert negative marker, deny"]
    H -->|"active=false, caching forbidden"| K["Deny, không cache"]
    H -->|"HTTP error/timeout/protocol"| L["Fail closed, không cache"]
```

Có hai cách tích hợp:

| Vị trí | Ưu điểm | Rủi ro/phạm vi |
|---|---|---|
| **Bên trong HTTP introspection adapter**, ngay sau khi parse response. | Có HTTP status, body và headers `Cache-Control` để phân loại chính xác. | Phải viết/configure adapter đúng RFC 7662, xác thực RS và giới hạn HTTP client. |
| Wrapper `OpaqueTokenIntrospector` bên ngoài adapter. | Dễ tái dùng Spring Security pipeline và truyền qua DSL/bean. | **Không nhìn trực tiếp HTTP response headers** và dễ nhầm exception từ audience decorator với AS `active:false`. |

**Khuyến nghị kiến trúc:** Việc xác định **“có được negative-cache không”** nên nằm ở tầng **đủ thông tin về AS HTTP response và policy**. Lớp cache bên ngoài chỉ nhận **kết quả đã phân loại**; nó không tự suy từ mọi `BadOpaqueTokenException`.

### Một sơ đồ đặt policy

```text
Spring Security Resource Server
  |
  +-- OpaqueTokenIntrospector
         |
         +-- negative-cache lookup (scoped key)
         |
         +-- trusted introspection transport
         |      +-- HTTPS + RS credential
         |      +-- strict active Boolean parser
         |      +-- HTTP Cache-Control and AS policy
         |      +-- distinguish inactive / AS auth error / timeout
         |
         +-- only confirmed inactive may insert marker
         |
         +-- confirmed active -> principal
                |
                +-- audience/issuer/tenant validations
                +-- authorities/scope
                +-- request and object authorization
```

**Quan trọng:** Nếu audience validation nằm trước một wrapper cache và tự ném `BadOpaqueTokenException`, wrapper bắt mọi `BadOpaqueTokenException` có thể cache một token **đang active** thành “inactive”. Hãy giữ ranh giới **AS inactive vs local policy denial** riêng biệt.

## 17. Định nghĩa typed outcome để không nhầm inactive với lỗi

Một thiết kế Java an toàn là cho HTTP adapter trả **outcome được phân loại**, thay vì ép tất cả trạng thái thành một exception không có ngữ nghĩa nguồn.

```java
import java.time.Duration;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;

public sealed interface VerifiedIntrospectionOutcome
        permits VerifiedActive, VerifiedInactive {
}

public record VerifiedActive(OAuth2AuthenticatedPrincipal principal)
        implements VerifiedIntrospectionOutcome {
}

public record VerifiedInactive(Duration allowedCacheTtl)
        implements VerifiedIntrospectionOutcome {
}
```

**Ý nghĩa của `VerifiedInactive.allowedCacheTtl()`:**

- `Duration.ZERO`: không được cache (ví dụ AS trả `no-store`, `no-cache` yêu cầu revalidate hoặc không có AS–RS contract).
- Duration dương: **thời hạn tối đa đã được transport/policy xác minh**; lớp cache còn phải cap theo local budget.
- Không bao giờ là giá trị “mặc định tự đặt” sau khi bắt exception.

### Kết quả lỗi không thuộc `VerifiedInactive`

Nếu AS HTTP 401, TLS lỗi, timeout, JSON sai schema hoặc AS 500, adapter **ném một exception dependency/protocol thích hợp**. Nó **không** trả `VerifiedInactive(Duration.ZERO)` chỉ để dễ lập trình, vì điều đó làm telemetry và HTTP error classification nhầm lẫn.

Một HTTP transport thật cần xử lý:

1. HTTP POST form-urlencoded đúng `token` và credential RS.
2. Kiểm TLS/certificate, HTTP status và quyền introspection.
3. Giới hạn connect/read/total timeout, response size và concurrency.
4. Strict JSON schema: `active` phải Boolean; không dùng string truthiness.
5. Chỉ khi `active:false` từ AS đáng tin mới tạo `VerifiedInactive`.
6. Đọc **HTTP Cache-Control và policy** trước khi cấp `allowedCacheTtl`.
7. Với `active:true`, xây `OAuth2AuthenticatedPrincipal` theo mapping/hợp đồng, không tự tin claims Client gửi.

**Đây là một abstraction minh họa do ứng dụng định nghĩa**, không phải class có sẵn trong Spring Security hoặc RFC 7662. Mã triển khai negative cache ở mục sau sử dụng abstraction này để **không thể cache nhầm một timeout thành inactive** chỉ vì chung exception type.

**Khi đưa vào dự án Java thực:** mỗi `public` top-level type (`VerifiedIntrospectionOutcome`, `VerifiedActive`, `VerifiedInactive`) cần được khai báo trong **tệp `.java` riêng phù hợp với tên type** hoặc điều chỉnh thành các nested types theo convention dự án. Đoạn mã trên trình bày ba type cạnh nhau để dễ hiểu, không có nghĩa đặt ba khai báo `public` vào một source file duy nhất.

## 18. Mẫu Java: negative-cache wrapper có HMAC và TTL giới hạn

Ví dụ sử dụng **Caffeine** để minh họa bounded cache. Trong Gradle Spring Boot:

```gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")
    implementation("com.github.ben-manes.caffeine:caffeine")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
```

Giữ versions tương thích BOM của dự án. Nếu Spring Boot BOM không quản lý một dependency cụ thể thì pin phiên bản có kiểm soát, không tự sao chép số version từ hướng dẫn cũ.

### Lớp wrapper: một marker ngắn, không có PII

```java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.time.Duration;
import java.util.HexFormat;
import java.util.Objects;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

import com.github.benmanes.caffeine.cache.Cache;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class NegativeCachingIntrospector
        implements OpaqueTokenIntrospector {

    @FunctionalInterface
    public interface TrustedTransport {
        VerifiedIntrospectionOutcome inspect(String rawToken);
    }

    private static final Duration LOCAL_MAX = Duration.ofSeconds(2);

    private final TrustedTransport transport;
    private final Cache<String, Boolean> negatives;
    private final byte[] hmacKey;
    private final String trustedNamespace;

    public NegativeCachingIntrospector(
            TrustedTransport transport,
            Cache<String, Boolean> negatives,
            byte[] hmacKey,
            String trustedNamespace) {
        this.transport = Objects.requireNonNull(transport);
        this.negatives = Objects.requireNonNull(negatives);
        if (hmacKey == null || hmacKey.length < 32) {
            throw new IllegalArgumentException("HMAC key must be >= 32 bytes");
        }
        this.hmacKey = hmacKey.clone();
        this.trustedNamespace = Objects.requireNonNull(trustedNamespace);
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String rawToken) {
        if (rawToken == null || rawToken.isBlank()) {
            throw new BadOpaqueTokenException("Missing access token");
        }

        String key = cacheKey(rawToken);
        if (Boolean.TRUE.equals(negatives.getIfPresent(key))) {
            throw new BadOpaqueTokenException("Inactive access token");
        }

        // Transport MUST return typed results ONLY for trusted AS replies.
        VerifiedIntrospectionOutcome outcome = transport.inspect(rawToken);

        if (outcome instanceof VerifiedActive active) {
            // An active reply can supersede an older local negative marker.
            negatives.invalidate(key);
            return active.principal();
        }

        if (outcome instanceof VerifiedInactive inactive) {
            Duration permitted = inactive.allowedCacheTtl();

            // Demo uses a FIXED 2s Caffeine TTL. Insert ONLY if the verified
            // AS/policy allows at least that entire duration.
            if (permitted != null
                    && !permitted.isNegative()
                    && permitted.compareTo(LOCAL_MAX) >= 0) {
                negatives.put(key, Boolean.TRUE);
            }

            throw new BadOpaqueTokenException("Inactive access token");
        }

        // No implicit fall-through to authenticated success.
        throw new IllegalStateException("Unrecognized introspection outcome");
    }

    private String cacheKey(String token) {
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(hmacKey, "HmacSHA256"));

            byte[] namespace =
                    trustedNamespace.getBytes(StandardCharsets.UTF_8);

            // Length-prefix prevents ambiguous concatenation of namespace/token.
            mac.update(ByteBuffer.allocate(Integer.BYTES)
                    .putInt(namespace.length).array());
            mac.update(namespace);
            mac.update(token.getBytes(StandardCharsets.UTF_8));

            return HexFormat.of().formatHex(mac.doFinal());
        }
        catch (GeneralSecurityException ex) {
            throw new IllegalStateException("HMAC is unavailable", ex);
        }
    }
}
```

### Vì sao mã cố tình chỉ cache khi AS cho phép ít nhất 2 giây?

Ở ví dụ, cache Caffeine có **một TTL cố định là 2 giây**. Nếu AS chỉ cho phép 500ms thì **không thể** lưu marker 2 giây mà vẫn đúng hợp đồng. Do đó mẫu chọn **không cache** khi `allowedCacheTtl < 2s`.

Đây là **tradeoff minh họa để code dễ kiểm tra**. Trong production, muốn tận dụng TTL động nhỏ hơn, hãy dùng **per-entry expiration** (ví dụ `Caffeine Expiry` hoặc entry có thời hạn monotonic riêng) và tính:

```text
effective_ttl = min(
    AS_allowedCacheTtl,
    local_negative_ttl_cap,
    consistency_freshness_budget
)
```

**Không nhân `LOCAL_MAX` với số lần cache hit và không reset TTL khi có hit**. Nếu dùng sliding expiration và mỗi hit gia hạn thêm 2 giây, một token bị gửi liên tục có thể bị khóa mãi không được introspect lại.

### Giới hạn cố ý của code

- `TrustedTransport` là một **HTTP adapter do ứng dụng phải triển khai**; không tự suy `VerifiedInactive` từ `catch (Exception)`.
- Mẫu giả định `allowedCacheTtl` đã xét **`no-store`, `no-cache`, AS policy và local consistency** trước khi tới cache wrapper.
- `trustedNamespace` phải là cấu hình nội bộ, gồm trusted issuer/AS, RS identity, caller permission, audience/tenant scope và policy version khi cần; không dùng raw header do Client tự khai.
- Cache phải được tạo **`maximumSize` + `expireAfterWrite(2s)`**, không dùng cache vô hạn.
- Mẫu chưa xử lý **distributed race / stale late write** đầy đủ; cần single-flight, version/CAS hoặc tắt cache với AS eventual consistency.
- Mẫu không che giấu HMAC key khỏi memory dump; trong production cần Secret Manager, key rotation và bảo vệ runtime.
- Đây là **mã bài học**, không phải một security library hoàn chỉnh, chưa bao gồm authorization/sender binding/HTTP transport.

## 19. Tạo cache bounded và cấu hình Spring Resource Server

`Caffeine` được dùng để giới hạn negative entries theo **size** và **TTL tính từ lúc ghi**:

```java
import java.time.Duration;

import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;

Cache<String, Boolean> negativeCache = Caffeine.newBuilder()
        .maximumSize(10_000)
        .expireAfterWrite(Duration.ofSeconds(2))
        .build();
```

**`10_000` entries và `2 giây` chỉ là ví dụ**, không phải mặc định Spring Security hoặc khuyến nghị universal. Chọn từ traffic thực tế, cùng xác nhận AS cho cache đủ 2 giây. Nếu AS trả `no-store`, `TrustedTransport` phải cho `allowedCacheTtl=Duration.ZERO` và wrapper **không insert**, bất kể cache instance có cấu hình gì.

### Tích hợp qua `OpaqueTokenIntrospector` bean

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

@Configuration
public class IntrospectionCacheConfiguration {

    @Bean
    OpaqueTokenIntrospector introspector(
            NegativeCachingIntrospector.TrustedTransport transport,
            Cache<String, Boolean> negativeCache,
            IntrospectionCacheSecrets secrets) {

        return new NegativeCachingIntrospector(
                transport,
                negativeCache,
                secrets.hmacKey(),
                "as=auth-primary|caller=orders-rs|aud=api://orders|policy=v1");
    }
}
```

`IntrospectionCacheSecrets` là một **interface/collaborator do ứng dụng định nghĩa** có phương thức `byte[] hmacKey()` và được cấu hình qua Secret Manager. `TrustedTransport` là adapter tự viết từ mục 17; phải **được đăng ký thành Spring bean** và thực hiện đúng RFC 7662, HTTPS, RS authentication, response parsing và `Cache-Control`. Code trên là **wiring fragment**, không tự hoạt động nếu chưa xây những beans đó.

### Cấu hình ứng dụng: mặc định tắt negative cache

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: ${OAUTH_INTROSPECTION_URI}
          client-id: ${OAUTH_INTROSPECTION_CLIENT_ID}
          client-secret: ${OAUTH_INTROSPECTION_CLIENT_SECRET}

app:
  introspection:
    negative-cache:
      enabled: false
      max-size: 10000
      local-max-ttl: 2s
```

**Phân biệt rõ:** `spring.security.oauth2.resourceserver.opaquetoken.*` là nhóm properties Spring Boot hỗ trợ cho cấu hình opaque introspection. `app.introspection.negative-cache.*` là **properties mẫu do ứng dụng phải tự định nghĩa và kết nối với bean/config logic**; Spring Security **không tự nhận các field `enabled`, `max-size`, `local-max-ttl` ở đây**. Giá trị `enabled: false` thể hiện default an toàn khi chưa có AS–RS agreement. Nếu bật, vẫn phải yêu cầu AS cho phép caching và tuân thủ `no-store`, không chỉ đổi flag.

### Không nhân đôi introspection

Khi ứng dụng cấu hình `oauth2ResourceServer(...opaqueToken(...))`, Spring Security tự đưa `OpaqueTokenIntrospector` vào authentication pipeline. **Không viết thêm một `HandlerInterceptor` tự gọi AS trên mỗi request** rồi lấy kết quả không đồng bộ; dễ có hai lần gọi, hai policy khác nhau và stale-state disagreement.

### Khi nào không nên triển khai cache này?

Không bật negative cache nếu:

- AS luôn trả `Cache-Control: no-store` hoặc hợp đồng cấm caching.
- RS không thể phân biệt **strict inactive HTTP response** với AS failures.
- AS phát token có replication lag/phụ thuộc `nbf` và không có freshness budget rõ.
- Traffic toàn token guessing một lần, hit rate gần 0.
- Không có giới hạn RAM/entries/rate limit và test concurrency.
- Nhiều RS/tenant share cache mà chưa có namespace và trust-policy isolation.

## 20. Vì sao không nên chỉ `catch (BadOpaqueTokenException)` để cache?

Một wrapper ngắn nhưng nguy hiểm:

```java
// ANTI-PATTERN: Không sao chép vào production.
try {
    return delegate.introspect(rawToken);
}
catch (BadOpaqueTokenException ex) {
    cache.put(hmacKey(rawToken), true);
    throw ex;
}
```

Lý do: `delegate` có thể là một **chain**, không phải adapter HTTP trực tiếp:

```text
NegativeCacheWrapper
  -> AudienceCheckingIntrospector
      -> SpringOpaqueTokenIntrospector
          -> AS response active=true, aud=payments

AudienceCheckingIntrospector throws BadOpaqueTokenException
  -> Wrapper sees exception
  -> Wrapper caches "inactive" without AS ever returning active=false
```

**Hậu quả:** Token active dành cho RS khác bị đánh dấu `active:false` chung trong cache, và nếu key thiếu audience/RS context sẽ gây lỗi liên dịch vụ. Ngoài audience, một validation decorator khác có thể từ chối `scope`, `tenant`, `exp` hoặc malformed metadata theo cách tương tự.

**Giải pháp:** Chỉ cache khi một **transport/parser** đã thấy **HTTP 200 + strict Boolean `active:false` từ AS đáng tin**, đồng thời đã kiểm cache-control/TTL policy. Với implementation Spring adapter có thể phân biệt một `BadOpaqueTokenException` từ AS, cần **khóa chính xác vị trí decorator và exception contract theo version**, không bắt chung ở ngoài mọi validators.

## 21. Unit test: cache hit, TTL và no-store với fake outcome

Mã test dưới đây dùng `VerifiedIntrospectionOutcome` và `NegativeCachingIntrospector` ở mục 17–18. Nó kiểm **logic cache**, **không gọi HTTP AS thật**.

### Test cache lặp một token inactive

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import com.github.benmanes.caffeine.cache.Caffeine;

class NegativeCachingIntrospectorTest {

    private static byte[] demoKey() {
        byte[] key = new byte[32];
        java.util.Arrays.fill(key, (byte) 7); // ONLY for unit tests.
        return key;
    }

    @Test
    void sameInactiveTokenCallsAsOnlyOnceWhileMarkerIsFresh() {
        AtomicInteger calls = new AtomicInteger();

        NegativeCachingIntrospector.TrustedTransport fake = token -> {
            calls.incrementAndGet();
            return new VerifiedInactive(Duration.ofSeconds(3));
        };

        var cache = Caffeine.newBuilder()
                .maximumSize(100)
                .expireAfterWrite(Duration.ofSeconds(2))
                .<String, Boolean>build();

        var inspector = new NegativeCachingIntrospector(
                fake, cache, demoKey(), "as=A|rs=orders|policy=v1");

        assertThrows(BadOpaqueTokenException.class,
                () -> inspector.introspect("opaque-test-token"));
        assertThrows(BadOpaqueTokenException.class,
                () -> inspector.introspect("opaque-test-token"));

        assertEquals(1, calls.get());
        assertEquals(1, cache.estimatedSize());
    }
}
```

**Không dùng khóa `(byte)7` trong production**; nó chỉ bảo đảm unit test deterministic. Fake trả `VerifiedInactive(3s)` để giả lập **AS đã cho phép caching >=2s**; đây **không phải bằng chứng từ HTTP headers**.

### Test `no-store` không tạo marker

```java
@Test
void cacheForbiddenResponsesAreNotStored() {
    AtomicInteger calls = new AtomicInteger();

    NegativeCachingIntrospector.TrustedTransport fake = token -> {
        calls.incrementAndGet();
        // Trusted transport mapped AS no-store to ZERO allowed TTL.
        return new VerifiedInactive(Duration.ZERO);
    };

    var cache = Caffeine.newBuilder()
            .maximumSize(100)
            .expireAfterWrite(Duration.ofSeconds(2))
            .<String, Boolean>build();

    var inspector = new NegativeCachingIntrospector(
            fake, cache, demoKey(), "as=A|rs=orders|policy=v1");

    assertThrows(BadOpaqueTokenException.class,
            () -> inspector.introspect("opaque-test-token"));
    assertThrows(BadOpaqueTokenException.class,
            () -> inspector.introspect("opaque-test-token"));

    assertEquals(2, calls.get());
    assertEquals(0, cache.estimatedSize());
}
```

Đây là **method bổ sung trong cùng test class** ở đoạn trước; import `AtomicInteger`, `Duration`, `Caffeine` và JUnit được tái sử dụng. **Test độc lập cho HTTP adapter** còn phải chứng minh chính nó thực sự chuyển `Cache-Control: no-store` thành `Duration.ZERO`.

### Test AS timeout không tạo negative entry

```java
@Test
void dependencyTimeoutDoesNotBecomeNegativeCacheHit() {
    AtomicInteger calls = new AtomicInteger();

    NegativeCachingIntrospector.TrustedTransport fake = token -> {
        calls.incrementAndGet();
        throw new IllegalStateException("Simulated AS timeout");
    };

    var cache = Caffeine.newBuilder()
            .maximumSize(100)
            .expireAfterWrite(Duration.ofSeconds(2))
            .<String, Boolean>build();
    var inspector = new NegativeCachingIntrospector(
            fake, cache, demoKey(), "as=A|rs=orders|policy=v1");

    assertThrows(IllegalStateException.class,
            () -> inspector.introspect("opaque-test-token"));
    assertThrows(IllegalStateException.class,
            () -> inspector.introspect("opaque-test-token"));

    assertEquals(2, calls.get());
    assertEquals(0, cache.estimatedSize());
}
```

Ở đây `IllegalStateException` chỉ là **fixture timeout giả** để chứng minh wrapper không catch rồi lưu negative entry. Trong HTTP adapter thật, loại exception có thể là `OAuth2IntrospectionException` hoặc wrapper network tùy version. **Không cố định mọi timeout vào `IllegalStateException` trong production**.

## 22. Kiểm TTL bằng fake ticker, tránh `Thread.sleep`

Nếu TTL chỉ vài giây, không cần bắt test chờ thật. Caffeine hỗ trợ `Ticker` tùy biến; inject ticker theo thời gian monotonic giả:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;

import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;

import com.github.benmanes.caffeine.cache.Caffeine;

class NegativeTtlTest {

    @Test
    void expiredMarkerMustBeRevalidated() {
        AtomicLong nanos = new AtomicLong(0L);
        AtomicInteger remoteCalls = new AtomicInteger();

        var negatives = Caffeine.newBuilder()
                .ticker(nanos::get)
                .expireAfterWrite(Duration.ofSeconds(2))
                .maximumSize(100)
                .<String, Boolean>build();

        NegativeCachingIntrospector.TrustedTransport remote = token -> {
            remoteCalls.incrementAndGet();
            return new VerifiedInactive(Duration.ofSeconds(3));
        };

        byte[] testKey = new byte[32];
        java.util.Arrays.fill(testKey, (byte) 7);

        var inspector = new NegativeCachingIntrospector(
                remote, negatives, testKey, "as=A|rs=orders|policy=v1");

        assertThrows(BadOpaqueTokenException.class,
                () -> inspector.introspect("opaque-A"));
        assertEquals(1, remoteCalls.get());

        nanos.addAndGet(TimeUnit.MILLISECONDS.toNanos(900));
        assertThrows(BadOpaqueTokenException.class,
                () -> inspector.introspect("opaque-A"));
        assertEquals(1, remoteCalls.get()); // cache HIT

        nanos.addAndGet(TimeUnit.MILLISECONDS.toNanos(1_200));
        assertThrows(BadOpaqueTokenException.class,
                () -> inspector.introspect("opaque-A"));
        assertEquals(2, remoteCalls.get()); // cache expired -> AS call
    }
}
```

**Lý do dùng fake ticker:** cache TTL là khoảng thời gian elapsed, không phụ thuộc wall clock/`Instant.now()` và không cần `Thread.sleep` khiến test flaky. Trong thực tế, clock lệch vẫn ảnh hưởng `exp` của positive cache; negative TTL thường không dựa trên `exp` vì response inactive thiếu thời hạn có thẩm quyền.

### Các test TTL cần thêm

- `allowedCacheTtl=1s` nhưng cache implementation cố định 2s → **không insert**.
- `allowedCacheTtl=Duration.ZERO` do `no-store` → **không insert**.
- Khi đổi `trustedNamespace`, token cùng chuỗi không hit entry namespace cũ.
- Khi rotate HMAC key, cache miss dự kiến; không gửi old cache marker sang namespace mới.
- Nếu token active sau khi negative marker hết hạn, RS nhận principal đúng và không tiếp tục deny.
- Check không có **sliding TTL** khi liên tục cache hit.

## 23. Test HTTP thật: bắt buộc phân biệt AS inactive và AS error

Unit test fake outcome **không chứng minh** HTTP adapter đã phân loại đúng response. Cần fake AS (ví dụ WireMock/MockWebServer) để trả các tình huống giao thức.

### Contract test cho inactive

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=2

{"active":false}
```

Giả định AS contract cho phép application cache theo caller và **tối đa 2 giây**, thì adapter có thể tạo `VerifiedInactive(Duration.ofSeconds(2))`. Nếu AS không cho phép caching bất kể header thế nào, adapter phải trả TTL 0. **`private` không có nghĩa mọi RS đều được chia sẻ entry**, và một cache phân tán phải tuân thủ phân quyền riêng.

### Contract test cho no-store

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"active":false}
```

Kỳ vọng: **deny token nhưng không insert cache entry**. Request lần hai phải gọi AS lại, trừ một optimization khác được hợp đồng cho phép mà không lưu kết luận bị cấm.

### Contract test cho AS failure

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json
Retry-After: 1

{"error":"temporarily_unavailable"}
```

Kỳ vọng: **không tạo negative marker**, không giả định token inactive. RS protected request vẫn **fail closed** nếu không có dữ liệu xác minh hợp lệ; HTTP status của RS tùy exception mapping thực tế, không mặc định mọi Spring Security version tự trả 503.

### Những assert nên có

1. AS nhận **POST form-urlencoded** với `token`; không gửi token qua URL.
2. RS dùng credential introspection **riêng**, không dùng bearer token làm client secret.
3. `active` strict Boolean; `"false"` string hoặc body thiếu `active` không cache.
4. AS HTTP 401 (RS auth fail) không cache inactive.
5. 429/5xx/timeout/TLS failure không cache inactive.
6. No-store/no-cache directives được tôn trọng theo hợp đồng.
7. AS trả `active:true` sau negative TTL hết hạn → có thể xác thực bình thường và xóa marker nếu còn.
8. Cache được namespace theo AS/RS/tenant/audience; không cross-resource denial.

## 24. Race tests: ACTIVE mới hơn không bị INACTIVE cũ ghi đè

Một test concurrency nên cố ý điều khiển **thứ tự trả response**, không dựa hoàn toàn vào ngẫu nhiên timing:

```text
Thread A:
    request introspection token X
    AS result = inactive at version 10
    pause before cache insert

Thread B:
    request introspection token X
    AS result = active at version 11
    invalidate negative marker
    complete

Thread A:
    resume and attempts to write inactive(version 10)

Expected if AS provides authenticated versions:
    stale write rejected by compare-and-set / version policy

If AS has no comparable versions:
    avoid concurrent misleading writes with single-flight,
    use tiny/zero TTL or do not cache inactive under lag.
```

**Không dùng “active luôn thắng” một cách vô điều kiện**. Nếu token sau đó thật sự bị revoke, một `active:true` cũ có thể nguy hiểm hơn `active:false` mới. Phải phân biệt **mốc xác minh** và version AS có thẩm quyền, nếu có.

### Single-flight test

Gửi 100 concurrent requests cùng một token khi cache miss. Nếu có single-flight:

- Chỉ **một** AS request cho cùng `(token, trusted context)`, hoặc một số rất nhỏ có giới hạn theo policy.
- Các waiters có deadline độc lập, không chờ leader vô hạn.
- Nếu AS trả inactive và cho phép cache, marker được ghi một lần.
- Nếu AS timeout, tất cả request protected bị từ chối **nhưng không tạo negative marker**.
- Nếu AS trả active, các request được kiểm audience/scope/tenant/ownership **từng request**.

Với 100 token **khác nhau**, single-flight không giúp; cần bulkhead/rate limit và giới hạn cache size.

## 25. Nếu cache hỏng thì hệ thống phải làm gì?

Cache có thể bị Redis unavailable, pool exhausted, eviction, serialization error, mạng chập chờn hoặc HMAC key rotation.

| Tình huống | Phương án an toàn |
|---|---|
| Negative cache MISS. | Introspect AS theo deadline và rate/bulkhead policy. |
| Cache read timeout. | Có thể bỏ qua cache và gọi AS nếu còn budget, hoặc fail closed; **không kết luận token active**. |
| Cache write timeout sau `active:false`. | **Vẫn từ chối token**; marker cache chỉ là tối ưu, không bắt buộc. |
| Cache mất toàn bộ sau restart. | Chấp nhận cache MISS; không khôi phục bằng raw token log. |
| Cache đạt maximumSize. | Evict/không insert thêm theo policy; tránh OOM. |
| Cache metadata sai schema/namespace. | Bỏ entry, không cấp quyền dựa vào dữ liệu không đáng tin. |
| AS cũng unavailable. | Fail closed nếu không có positive cache còn hạn được phép. |
| Thay HMAC key. | Miss entry cũ và introspect lại; không làm AS outage bằng retry storm. |

**Khác biệt:** Hỏng **negative cache** không nên làm token invalid được phép truy cập, vì token vẫn phải được kiểm qua AS hoặc nguồn xác minh hợp lệ. Hỏng cache có thể **tăng tải AS**; circuit breaker, concurrency limit và retry budget phải sẵn sàng.

### Distributed cache có cần không?

Không bắt buộc. In-memory negative cache:

- Đơn giản, latency thấp, không cần Redis round trip.
- Mỗi RS node có marker/TTL khác nhau; denial có thể không đồng nhất ngắn hạn.
- Restart node mất cache; chấp nhận được nếu cache chỉ tối ưu.

Distributed cache:

- Có thể tăng hit rate giữa nhiều nodes cho token sai lặp lại.
- Thêm dependency, ACL/privacy/trust boundary, TTL/CAS/race và chi phí network.
- Có thể biến một false negative cục bộ thành **denial trên toàn cluster**.

**Chọn distributed negative cache chỉ khi lợi ích thực sự vượt rủi ro.** Với TTL cực ngắn và cache hit rate thấp, local cache hoặc **không cache** có thể an toàn và đơn giản hơn.

## 26. Quan sát vận hành: đo đúng negative cache

Một cache không có metrics dễ che khuất false negatives và token guessing. Các metric gợi ý:

| Metric | Ý nghĩa |
|---|---|
| `introspection_negative_cache_hit_total` | Số request bị từ chối từ marker còn TTL. |
| `introspection_negative_cache_miss_total` | Số request không có marker; cần xác minh AS. |
| `introspection_negative_cache_insert_total` | Số marker được lưu sau trusted inactive response. |
| `introspection_negative_cache_admission_rejected_total` | Số marker không được lưu do policy/TTL/quota/no-store. |
| `introspection_negative_cache_eviction_total` | Entries bị evict do size/TTL. |
| `introspection_negative_cache_entry_age_seconds` | Tuổi marker tại hit. |
| `introspection_http_outcome_total` | `active`, `inactive`, `timeout`, `as_error`, `protocol_error` riêng. |
| `introspection_http_duration_seconds` | Latency AS khi cache miss. |
| `introspection_inflight` / `bulkhead_rejected_total` | Tải network và giới hạn concurrency. |
| `newly_issued_token_false_denial_total` | Chỉ dùng khi có cơ chế xác minh hậu kiểm đáng tin, không tự đoán từ HTTP 401. |

**Những metric này là đề xuất tự triển khai**, không phải hứa hẹn có sẵn trong Spring Security/Caffeine.

### Không gắn nhãn raw token

Không dùng `raw_token`, `sub`, username, email, `jti` hay `request_id` làm metric labels. Chúng gây **cardinality explosion** và rò dữ liệu. Dùng nhãn hữu hạn:

```text
service = {orders-api, payments-api}
as_cluster = {auth-primary, auth-secondary}
result = {hit, miss, insert, rejected}
reason = {no_store, insufficient_ttl, max_size, policy_disabled}
```

Để audit một tình huống cụ thể, dùng request ID/trace ID ngẫu nhiên trong log có quyền và retention phù hợp; **không cần ghi raw bearer credential**.

### KPI để quyết định giữ hay bỏ negative cache

```text
remote_introspection_calls_saved
    = negative_cache_hits_that_would_have_required_AS_call

negative_cache_hit_ratio
    = negative_hits / (negative_hits + negative_misses)

write_amplification
    = negative_inserts / negative_hits
```

Các phép đo là **khái niệm**, cần định nghĩa counter chính xác khi có coalescing/single-flight. Nếu hit ratio thấp và số inserts cao, negative cache có thể **không đáng** so với memory/consistency risk.

### Cảnh báo quan trọng

Theo dõi:

- Tỷ lệ 401 tăng đột ngột **ngay sau token issuance**.
- AS replication lag hoặc rollout authentication DB.
- Negative cache hit tuổi cao ngay sát TTL.
- Cache insert cao nhưng hit thấp (token guessing).
- RS regions có tỷ lệ negative-hit khác biệt.
- Invalid token errors tăng cùng AS 5xx: có khả năng **một tầng nhầm AS error thành inactive**.

## 27. Privacy, timing side channels và token enumeration

AS nên tránh tiết lộ lý do `active:false` hoặc metadata token khi bên hỏi không được phép biết. Negative cache cần giữ tinh thần đó:

- **Không cache username/email** hoặc “reason=revoked/user-suspended” nếu response inactive không có quyền công bố.
- **Không phân biệt HTTP error body** giữa token đã tồn tại và token chưa tồn tại, trừ contract được bảo vệ.
- **Không gửi `X-Negative-Cache: HIT` ra Client** hoặc expose marker qua debug endpoint.
- Nếu cache hit nhanh hơn miss, có thể tạo **timing signal** cho token/caller có thể bị probe lặp. Với token entropy cao rủi ro đoán giá trị thấp hơn, nhưng vẫn phải đánh giá **token oracle, leakage và rate limit**.
- Không ghi token HMAC tag vào log thông thường nếu nó có thể trở thành **persistent correlator** xuyên người dùng/requests.
- Không chia sẻ distributed cache key giữa RS với quyền introspection khác nhau.

**Không nên tự “làm response chậm ngẫu nhiên”** để che side-channel nếu chưa có threat model; nó làm tăng latency và không giải quyết đúng nguồn. Ưu tiên che dữ liệu trong response/log, bảo vệ quyền truy vấn, rate limit và isolation.

## 28. Ma trận kiểm thử đầy đủ cho inactive caching

| ID | Kịch bản | Kỳ vọng |
|---|---|---|
| **N01** | AS HTTP 200, `active:false`, caching được phép >= local TTL. | Cache marker ngắn, từ chối token. |
| **N02** | Cùng token/context lặp trước TTL. | Cache hit, không gọi AS thêm. |
| **N03** | Cùng token/context sau TTL. | Cache miss, introspect lại. |
| **N04** | AS `Cache-Control: no-store`. | Deny token nhưng không insert marker. |
| **N05** | AS `Cache-Control: no-cache` yêu cầu revalidation. | Không reuse marker trái policy. |
| **N06** | AS cho phép TTL 500ms, local cache fixed 2s. | Không insert theo mẫu fixed TTL hoặc dùng per-entry <=500ms. |
| **N07** | Không có hợp đồng AS–RS cho negative caching. | Cache disabled. |
| **N08** | AS trả `active:true`. | Không negative-cache; principal vẫn phải qua authorization. |
| **N09** | AS trả `"active":"false"` dạng string. | Protocol error, không cache. |
| **N10** | AS body thiếu `active`. | Protocol error, không cache. |
| **N11** | AS HTTP 401 do RS credential sai. | Dependency auth error, không cache token. |
| **N12** | AS HTTP 429. | Backoff/fail-closed, không negative-cache. |
| **N13** | AS HTTP 500/503. | Không tạo marker, không cấp quyền. |
| **N14** | DNS/TLS/connect/read timeout. | Không tạo marker. |
| **N15** | Audience decorator từ chối token `active:true`. | Không cache thành generic inactive. |
| **N16** | Token có `nbf` tương lai, AS trả inactive trước `nbf`. | Không bị từ chối sai lâu sau khi token active. |
| **N17** | Token vừa phát nhưng AS replica chưa đồng bộ. | Negative TTL đủ ngắn/disabled; kiểm consistency SLA. |
| **N18** | Cùng raw token ở hai AS. | Namespace tách biệt. |
| **N19** | RS A không có quyền introspect token của RS B. | False của A không gây denial ở B. |
| **N20** | Token tenant A/tenant B có namespace khác. | Không trộn cache entries. |
| **N21** | Rotate HMAC key hoặc validation policy version. | Cache miss/invalidate đúng, không rò raw token. |
| **N22** | 100 requests đồng thời cùng token invalid. | Single-flight/concurrency limit ngăn 100 AS calls nếu có cấu hình. |
| **N23** | 100 requests với token random khác nhau. | Max size/rate limit/bulkhead giới hạn tải và memory. |
| **N24** | Một response inactive cũ tới sau active mới. | Race policy không tạo denial kéo dài trái hợp đồng. |
| **N25** | Cache Redis down nhưng AS còn hoạt động. | Bypass cache có kiểm soát hoặc fail closed; không cấp quyền giả. |
| **N26** | Cache write fail sau `active:false`. | Vẫn deny, marker chỉ là optimization. |
| **N27** | AS down cùng lúc cache unavailable. | Fail closed, không coi token active. |
| **N28** | Token revoked, positive cache ở node khác còn TTL. | Đo revocation freshness; negative marker không sửa positive cache sai một cách tự động. |
| **N29** | Token expired, AS trả inactive. | Từ chối; negative TTL độc lập với `exp` không được trả. |
| **N30** | HMAC key/opaque token xuất hiện trong log. | Security test phát hiện và redaction. |
| **N31** | Token DPoP-bound có proof sai. | Binding validator từ chối, không coi đây là AS inactive. |
| **N32** | API route có scope đúng nhưng sai owner/tenant. | Object authorization từ chối dù introspection active. |
| **N33** | Client được trả header debug báo cache hit. | Không lộ nội bộ/correlator. |
| **N34** | Token guessing làm cache inserts cao nhưng hits thấp. | Alert và disable/admission-policy nếu cần. |
| **N35** | Dữ liệu cache có marker cũ hơn policy cập nhật. | Versioned namespace/CAS hoặc invalidate. |
| **N36** | Spring Security đổi version mapping exceptions. | Integration test chứng minh chỉ HTTP strict inactive có thể tạo marker. |

### Test đặc biệt nên ưu tiên

Ít nhất phải kiểm **N04–N07, N09–N18, N22–N25, N30 và N36**. Đây là những chỗ dễ biến một optimization thành **false denial, outage amplification, cross-resource cache confusion hoặc lưu dữ liệu trái policy**.

## 29. Runbook khi negative-cache hit gây 401 bất thường

Triệu chứng điển hình: Client vừa nhận token mới nhưng API trả 401 liên tục trong một thời gian cố định.

### Bước 1: Xác định nguồn 401

- RS trả 401 từ **cached inactive marker** hay vừa gọi AS?
- AS đã thực sự trả `active:false` hay RS lẫn HTTP 429/500/timeout?
- AS response có `Cache-Control: no-store` hoặc policy cấm cache?
- Negative-cache TTL đang là fixed, sliding hay per-entry?
- Có AS issuance/replication lag, token `nbf` tương lai hoặc rollout vừa thay đổi?

### Bước 2: Khoanh vùng trust namespace

- Chỉ một RS/tenant/audience gặp lỗi hay toàn cluster?
- Có shared Redis cache giữa các introspection clients với quyền khác nhau?
- Một audience decorator có thể ném `BadOpaqueTokenException` bị cache nhầm?
- Có HMAC key rotation hoặc policy version thay đổi?

### Bước 3: Khắc phục an toàn

1. **Tắt negative cache hoặc giảm TTL về 0** khi nghi có false negative.
2. **Không tắt AS introspection** và không cấp quyền cho token chưa được xác minh.
3. Invalidate namespace liên quan nếu đã xác định cache polluted; tránh xóa rộng ngoài phạm vi cần thiết khi dữ liệu khác vẫn còn hợp lệ.
4. Giới hạn AS load bằng rate limit/bulkhead nếu bỏ cache làm tăng miss rate.
5. Chẩn đoán AS replication lag/clock/permission issues và sửa nguồn trạng thái.
6. Xác minh lại token hợp lệ qua AS từ đúng RS caller, không công bố token raw trong log/ticket.

### Bước 4: Xác nhận đã khôi phục

- Token vừa phát được RS chấp nhận khi AS công nhận active.
- Token revoked/expired vẫn bị từ chối.
- AS outage không sinh marker inactive mới.
- Cache hit/miss/insert giảm về mức mong đợi, không có anomalous denial.
- Privacy audit không thấy raw bearer token hoặc user PII trong logs.

**Không “fix” bằng cách chấp nhận một token sau 401 mà bỏ qua AS**. Khi negative cache sai, lời giải là **bỏ cache tạm và kiểm AS lại**, không phải bypass security.

## 30. Những anti-pattern thường gặp

| Sai lầm | Hậu quả | Cách làm đúng |
|---|---|---|
| Cache `active:false` vĩnh viễn. | Token có thể active sau `nbf`/replica lag nhưng bị deny mãi. | TTL ngắn hoặc tắt nếu không có guarantee. |
| Tự quyết negative TTL từ `exp` vắng mặt. | TTL vô căn cứ. | Contract freshness riêng, default zero. |
| Bỏ qua `Cache-Control: no-store`. | Lưu response/marker trái AS policy. | Không cache. |
| Catch tất cả exceptions rồi cache inactive. | AS outage bị biến thành credential denial kéo dài. | Chỉ strict AS `active:false`. |
| Catch mọi `BadOpaqueTokenException` từ toàn decorator chain. | Cache nhầm audience/policy denial thành AS inactive. | Typed outcome từ AS transport. |
| Dùng key chỉ là raw token không namespace. | False ở RS/tenant này áp sai sang nơi khác. | Trusted context + HMAC. |
| Redis key là raw Bearer token. | Token leak qua Redis/log/export. | Keyed HMAC lookup và secret management. |
| Dùng SHA-256 trần và gọi là tuyệt đối không đoán được. | Nguy cơ với token entropy thấp, correlation. | HMAC + entropy cao + privacy controls. |
| Cho token guessing ghi vô hạn cache entries. | Memory/CPU/Redis DoS. | MaximumSize/admission/rate limit. |
| Chỉ thêm negative cache mà không single-flight. | Concurrent cache misses vẫn spam AS. | Coalesce theo key và deadline. |
| Cache hit tự gia hạn TTL. | Negative marker tồn tại vô hạn khi token lặp. | Expire-after-write hoặc TTL absolute. |
| Cache inactive của AS A dùng ở AS B. | Cross-AS/cross-tenant denial. | Issuer/RS caller namespace. |
| Coi `active:false` là revoked chắc chắn. | Chẩn đoán sai, privacy leak. | Không suy nguyên nhân khi AS không công bố. |
| Coi mọi 401 của RS là AS active false. | Lẫn malformed Bearer, missing auth và dependency failures. | Cache chỉ AS strict inactive. |
| Coi cache hit là AS validation mới. | Sai freshness/revocation metrics. | Last-verified timestamp tách biệt. |
| Đổi cache policy nhưng không invalidate old entries. | Marker cũ không còn đúng quyền. | Policy version namespace/flush. |
| Cache proof DPoP để bỏ kiểm mỗi request. | Replay sender-bound token. | Proof binding/replay kiểm độc lập. |
| Chỉ test mocked principal, không test AS headers. | Không phát hiện no-store/HTTP failure mapping. | HTTP contract + integration tests. |
| Log cache keys liên kết user lâu dài. | Privacy leak và side-channel. | Low-cardinality metrics, audit có kiểm soát. |

## 31. Checklist triển khai và câu hỏi ôn tập

Trước khi bật cache `active:false` trong một opaque-token Resource Server:

1. **Nguồn dữ liệu:** marker chỉ từ HTTP 200 `active:false` Boolean do **AS tin cậy** xác nhận với credential của RS.
2. **Phân biệt lỗi:** HTTP 401/429/5xx, timeout/TLS/schema lỗi và local authorization denial **không** trở thành negative marker.
3. **Cho phép caching:** có AS–RS contract rõ; `Cache-Control: no-store` hoặc revalidation policy phải được tôn trọng.
4. **TTL:** ngắn, cố định/absolute hoặc per-entry đúng policy; **không cache** khi thiếu freshness guarantee.
5. **Tính chuyển trạng thái:** xét `nbf`, issuance replication lag và khả năng false→true; không kết luận permanently invalid.
6. **Key:** HMAC-SHA256 keyed secret, namespace theo trusted AS/issuer, RS caller, audience, tenant và policy khi cần.
7. **Privacy:** không log raw token, không lưu PII hay lý do inactive nhạy cảm, không expose cache-hit header ra Client.
8. **Dung lượng:** maximum entries/weight, TTL, eviction, quota và admission rules chống token guessing.
9. **Concurrency:** single-flight/bulkhead và xử lý race active/inactive; không để stale late write áp đảo thông tin mới.
10. **Cache failure:** marker là optimization; lỗi cache không tạo authenticated principal.
11. **Spring Security:** wrapper đúng tầng `OpaqueTokenIntrospector`, typed AS outcome; không catch exception mơ hồ từ ngoài decorator chain.
12. **Authorization:** positive path vẫn kiểm `active`, scope, audience, tenant, ownership, expiration/revocation và DPoP/mTLS proof nếu có.
13. **Metrics:** hit/miss/insert/quota/no-store, AS outcomes và age; không gắn raw token/user IDs vào labels.
14. **Tests:** fake ticker, AS HTTP protocol, no-store, 401/429/timeout, tenant isolation, race, cache flooding và restart/rotation.
15. **Vận hành:** có kill switch để tắt negative caching mà **vẫn giữ introspection/authorization** khi phát hiện false denials.

### Câu hỏi ôn tập

**1. `active:false` có nghĩa token chắc chắn đã bị revoke vĩnh viễn?**  
Không. RFC 7662 không bắt buộc công bố nguyên nhân; token có thể unknown, expired, revoked, chưa active hoặc RS không được quyền biết thông tin.

**2. Có được cache AS timeout thành `INACTIVE` để bảo vệ hệ thống?**  
Không. Timeout nghĩa là **không có kết luận hợp lệ**; cache lỗi đó như inactive tạo false denial và che sự cố hạ tầng.

**3. Negative cache tốt nhất cho traffic nào?**  
Nhiều request **lặp đúng cùng token inactive trong cùng trust context**. Token ngẫu nhiên luôn khác nhau làm hit rate gần 0 và tăng memory writes.

**4. Vì sao TTL âm nên ngắn hoặc bằng 0?**  
`active:false` có thể thay đổi thành true do `nbf`, replication lag hoặc chính sách AS; cache false lâu kéo dài sự cố xác thực cho token hợp lệ.

**5. AS trả `Cache-Control: no-store` nhưng wrapper chỉ lưu boolean false, có được không?**  
Không nên. Marker false vẫn là dữ liệu suy ra từ response bị cấm lưu; phải tuân thủ cache directives và hợp đồng AS.

**6. Vì sao cache key cần Resource Server identity?**  
AS có thể trả false vì RS A không được phép xem token, trong khi RS B có quyền. Cache chung sẽ tạo cross-resource denial.

**7. Vì sao không cache mọi `BadOpaqueTokenException`?**  
Nó có thể đến từ audience/tenant validator hoặc custom logic chứ không chỉ HTTP AS `active:false`. Phải phân loại tại nguồn đáng tin.

**8. `SHA-256(token)` có đủ để bảo vệ cache key?**  
Không phải trong mọi threat model. HMAC có secret và namespace giúp giảm khả năng đoán/correlate, nhưng vẫn cần token entropy cao, cache ACL và không log.

**9. Token active nhưng thiếu `orders:read` có nên được cache thành inactive?**  
Không. Nó **đang active** nhưng thiếu authorization đối với hành động này; lưu thành global inactive có thể làm sai các route/RS khác.

**10. Nếu tắt negative cache khi sự cố, có phải tắt bảo mật?**  
Không. RS vẫn introspect token với AS và kiểm quyền như bình thường; chỉ bỏ một optimization có nguy cơ gây false denial.

**Ghi nhớ cốt lõi:** **Cache inactive response là bộ nhớ tạm của một kết luận `active:false` đã được AS tin cậy đưa ra, không phải nguồn thẩm quyền mới về token.** Chỉ cache **strict inactive**, **khi AS cho phép**, với **TTL ngắn hoặc bằng 0**, **namespace/HMAC**, bounded capacity và concurrency controls. **Không cache timeout, HTTP errors, malformed JSON hoặc local audience/scope denial như inactive.** Bất kỳ negative-cache miss, TTL expiry hoặc policy change nào cũng phải quay lại **xác minh có thẩm quyền**; mọi successful authentication vẫn cần đúng **scope, audience, thời hạn, trạng thái thu hồi và quyền đối tượng**, cùng sender binding nếu áp dụng.

### Tài liệu tham khảo

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [Spring Security — Opaque Token Resource Server (Servlet)](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html)
- [Spring Security API — OpaqueTokenIntrospector](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html)
- [Spring Security API — SpringOpaqueTokenIntrospector](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/SpringOpaqueTokenIntrospector.html)
- [Spring Security API — BadOpaqueTokenException](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/BadOpaqueTokenException.html)
- [Caffeine — Java in-memory caching library](https://github.com/ben-manes/caffeine)
- [Caffeine — Expiration and Eviction](https://github.com/ben-manes/caffeine/wiki/Eviction)
- [Spring Security — OAuth2 MockMvc Tests](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html)

