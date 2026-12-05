# Cache stampede khi caching OAuth 2.0 opaque token introspection

> **Chương:** Introspection caching  
> **Bài học:** Cache stampede  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Mục tiêu:** Nhận diện và phòng tránh **cache stampede (thundering herd)** khi nhiều request đồng thời cần kiểm tra **cùng opaque access token** mà cached introspection result không tồn tại, bị evict hoặc vừa hết TTL. Hiểu **single-flight/request coalescing**, cache key theo token và trust context, TTL bị chặn bởi expiration/revocation budget, jitter, negative caching, cache đa replica, Redis distributed lease, preload/refresh và tương tác với **Bulkhead, Timeout, Rate Limiter, Circuit Breaker**. Thực hành Spring Security **OpaqueTokenIntrospector** decorator dùng Caffeine, kiểm thử đồng thời, AS outage và nguyên tắc **fail closed**; phân biệt lỗi token với lỗi xác minh tạm thời và không bỏ qua audience/scope/sender proof.

## 1. Cache stampede là gì?

**Cache stampede** là hiện tượng rất nhiều request đồng thời cùng phát hiện một cache entry không có hoặc vừa hết hạn, sau đó **đồng loạt gọi hệ thống nguồn** để tính/lấy lại cùng một kết quả.

Trong mô hình opaque access token:

- **Resource Server (RS)** nhận HTTP request với access token.
- RS kiểm tra cache kết quả introspection đã xác minh.
- Nếu cache miss, RS thường phải gửi HTTPS request tới **Authorization Server (AS)** qua introspection endpoint theo **RFC 7662**.
- Khi nhiều request cùng dùng **một token** và entry tương ứng không có, tất cả có thể cùng gọi AS, dù một kết quả authoritative có thể phục vụ nhiều request trong freshness budget được phép.

Ví dụ:

~~~text
100 requests đồng thời, cùng mang Token T
       |
       +--> cache miss T --> AS call #1
       +--> cache miss T --> AS call #2
       +--> cache miss T --> AS call #3
       ...
       +--> cache miss T --> AS call #100
~~~

Nếu 100 calls kiểm tra cùng token dùng chung context, đây là **công việc trùng lặp**. Kỹ thuật **single-flight** cho phép một request làm **leader** đi gọi AS, các request khác làm **followers** chờ chung kết quả đã được xác minh:

~~~text
100 requests, cùng Token T
       |
       +--> one in-flight validation for key(T)
                |
                +--> AS introspection 1 call
                |
                +--> verified principal/result
                |
                +--> all waiting requests get result (if still valid)
~~~

**Tuy nhiên, cùng token chỉ có thể chia sẻ kết quả khi các request thuộc cùng ngữ cảnh xác minh**: đúng AS/issuer, introspection caller, resource audience, policy version và thời hạn. Chia sẻ sai ngữ cảnh là lỗi bảo mật, không phải tối ưu.

### 1.1. Cache stampede khác cache miss bình thường

- **Cache miss bình thường:** Một request thiếu cache, gọi AS, lưu kết quả.
- **Cache stampede:** Nhiều request thiếu cùng entry **đồng thời**, tạo nhiều AS calls tương đương.
- **Cache expiry wave:** Nhiều hot entries cùng hết TTL khiến hàng loạt keys miss trong cùng khoảng ngắn.
- **Random-token flood:** Nhiều tokens **khác nhau**, mỗi token tạo một key mới; single-flight theo key **không coalesce được** các calls này.

### 1.2. Tại sao introspection có nguy cơ đặc biệt?

Introspection nằm trên **critical path của authentication**. Nếu AS chậm:

1. Tăng latency của API dù controller chưa chạy.
2. Giữ Servlet worker threads và HTTP client connections.
3. Gây retry hoặc circuit breaker mở.
4. Khi nhiều replicas đồng thời cache miss, tổng tải AS tăng mạnh.
5. Nếu xử lý sai lỗi, có thể gây **authentication bypass** hoặc kéo dài chấp nhận token đã revoke.

Vì vậy **chống stampede phải đi cùng chính sách bảo mật token**, không được xem như tối ưu cache thuần túy.

## 2. Ngữ cảnh OAuth: opaque token được xác minh như thế nào?

Request của Client:

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.vn
Authorization: Bearer <OPAQUE_ACCESS_TOKEN>
~~~

RS trích raw token bằng Bearer token filter/resolver. Với Spring Security Servlet, introspector nhận chuỗi token này:

~~~java
OAuth2AuthenticatedPrincipal introspect(String token);
~~~

Introspector chuẩn thường gọi AS:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.vn
Authorization: Basic <RS_INTROSPECTION_CALLER_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<OPAQUE_ACCESS_TOKEN>&token_type_hint=access_token
~~~

AS có thể phản hồi:

~~~json
{
  "active": true,
  "scope": "orders:read",
  "sub": "user-42",
  "client_id": "orders-web",
  "aud": ["orders-api"],
  "exp": 1893489300
}
~~~

Nếu token không active đối với caller context, AS thường trả:

~~~json
{"active": false}
~~~

### 2.1. Không nhầm access token và RS caller credential

- **Access token** là bearer credential Client dùng khi gọi Resource API.
- **RS introspection caller credential** là bí mật hoặc phương thức xác thực RS dùng khi hỏi AS.

Một cache stampede có thể làm tăng AS authentication workload cho RS caller, không chỉ chi phí lookup token.

### 2.2. Caching cái gì?

Có thể cache:

- **Verified introspection metadata**: active, aud, exp, scope, sub, client_id, token class, confirmation metadata.
- **Verified principal** do OpaqueTokenIntrospector tạo, bao gồm authorities đã ánh xạ.
- Một **validated token state** riêng được thiết kế để kiểm policy tại mỗi request.

Không cache raw HTTP response mà bỏ qua parsing/validation. Không lưu **AS timeout** như một response active=true.

### 2.3. Authentication không dừng tại active=true

RS còn phải bảo đảm:

- Token class là access token được phép.
- AS/issuer và introspection caller đáng tin.
- Audience đúng **orders-api** hoặc AS đã enforce theo contract.
- Token chưa hết hạn, chưa bị revoke theo freshness window.
- Scope phù hợp thao tác.
- Tenant/ownership/domain access được kiểm.
- DPoP/mTLS sender proof được enforce nếu token sender-constrained.

**Cache hit không được bỏ qua các kiểm tra còn phụ thuộc request hiện tại.**

## 3. Bốn nguyên nhân thường tạo stampede

| Nguyên nhân | Ví dụ trong opaque introspection | Khả năng coalesce |
|---|---|---|
| **Cold start** | RS deployment mới, Caffeine trống | Có, các misses cùng key trong một instance |
| **Synchronized expiration** | Nhiều entries được cache cùng TTL cố định 30 s | Có theo key; jitter có thể giãn wave |
| **Cache eviction** | Cache quá nhỏ, hot token bị evict | Có, nhưng cần điều chỉnh admission/capacity |
| **Multi-replica cache misses** | 20 replicas mỗi nơi có cache local riêng | Single-flight local giảm trong replica, chưa giảm giữa replicas |
| **Cache reset/deployment** | Rollout làm mọi replica đồng thời mất entries | Phối hợp rollout, cache topology và rate budget |
| **Burst requests với một service token** | Batch job dùng cùng access token cho nhiều calls | Single-flight rất hiệu quả |
| **Attack unique tokens** | 100.000 token strings giả khác nhau | Không; cần rate limiter/bulkhead/AS quota |
| **AS latency spike** | 30 ms thành 2 s, nhiều requests chồng lên | Coalescing cùng key + bounded concurrency |

### 3.1. Hot service token

Đặc biệt phổ biến ở **machine-to-machine**: nhiều workers cùng dùng một access token do client_credentials grant, gọi API đồng thời. Khi cache entry của token đó hết hạn, hầu hết workers có thể tạo cùng introspection miss.

### 3.2. Người dùng/browser traffic

Mỗi user thường có token riêng, nhưng các HTTP requests song song của một SPA vẫn có thể dùng cùng token. Một trang tải nhiều resources tại một thời điểm làm local cache miss cùng key.

### 3.3. Deploy và rolling restart

Khi tất cả replicas restart cùng lúc, local caches rỗng và AS bị bắn số lượng token verification requests tăng đột ngột. Rolling deployments giúp giãn tải nhưng không thay single-flight hoặc AS quota.

### 3.4. Cập nhật chính sách

Khi tăng **mapping_policy_version** làm cache keys đổi, mọi entries theo version mới đều miss. Nếu deploy đồng loạt, tạo cache cold wave. Cần rollout/rate budget và khả năng phục hồi mà không tái sử dụng quyền cũ quá freshness budget.

## 4. Sơ đồ stampede: không chống và có single-flight

~~~mermaid
sequenceDiagram
    autonumber
    participant A as Request A
    participant B as Request B
    participant C as Request C
    participant K as Introspection Cache
    participant S as Authorization Server

    Note over A,C: Không có single-flight
    par A
      A->>K: Lookup token T
      K-->>A: MISS
      A->>S: introspect(T)
    and B
      B->>K: Lookup token T
      K-->>B: MISS
      B->>S: introspect(T)
    and C
      C->>K: Lookup token T
      K-->>C: MISS
      C->>S: introspect(T)
    end
    S-->>A: active=true
    S-->>B: active=true
    S-->>C: active=true
    Note over A,C: Cùng token, ba calls trùng
~~~

Khi có single-flight:

~~~mermaid
sequenceDiagram
    autonumber
    participant A as Request A
    participant B as Request B
    participant C as Request C
    participant F as Single-flight per key
    participant S as Authorization Server

    A->>F: validate Token T
    F->>F: Create in-flight entry
    F->>S: introspect(T)
    B->>F: validate Token T
    F-->>B: Join pending result
    C->>F: validate Token T
    F-->>C: Join pending result
    S-->>F: Verified metadata
    F-->>A: Principal/policy result
    F-->>B: Same verified result
    F-->>C: Same verified result
    F->>F: Remove in-flight entry
~~~

**Một kết quả chỉ được dùng cho followers nếu policy và thời gian xác minh của họ còn hợp lệ**. Nếu follower đã đợi quá deadline, nó phải được giải phóng/từ chối; không buộc mọi follower chờ vô hạn.

## 5. Mức khuếch đại và tính toán tải AS

Giả sử mỗi RS replica nhận **λ = 200 request/s** dùng **cùng một token**, AS latency trung bình **W = 0,2 s**, cache đang miss.

Không coalescing, số introspection calls có thể chồng nhau khoảng:

\[
L \approx \lambda \times W = 200 \times 0.2 = 40
\]

Đây là **ước lượng in-flight concurrency** theo Little’s Law khi arrival pattern ổn định; burst có thể cao hơn.

### 5.1. Một replica

~~~text
Same-token requests/sec:       200
AS validation latency:         200 ms
Without single-flight:         ~40 concurrent duplicate calls
With single-flight:            ~1 in-flight call per same key
~~~

Sau khi leader trả kết quả, cache còn hạn giảm nhiều AS calls tiếp theo.

### 5.2. Nhiều replicas

~~~text
Number of RS replicas: 12
Same hot token across replicas
Each replica local single-flight

Worst-case synchronized cold miss:
  Up to 12 AS calls (one per replica), not just one globally.
~~~

Giảm từ hàng trăm calls xuống tối đa khoảng số replicas đã là cải thiện lớn, nhưng **không tương đương distributed single-flight toàn cluster**.

### 5.3. Không áp một hệ số tiết kiệm cố định

Single-flight chỉ coalesce **các lời gọi cùng key chồng thời gian**. Nếu mỗi request trình token khác nhau hoặc token không trùng thời điểm, tỷ lệ tiết kiệm có thể gần bằng 0.

### 5.4. Sizing theo actual introspection traffic

Đo:

- API requests/s.
- Tỷ lệ requests cần authentication từ xa.
- Verified cache hit/miss.
- Số concurrent misses trên cùng key.
- AS latency p50/p95/p99.
- Số replicas và per-AS concurrency quota.
- Số AS calls bị loại nhờ single-flight.

Không lấy API RPS làm AS RPS khi caching/single-flight đã hoạt động.

## 6. Trước khi chống stampede: xác định cache key đúng

**Single-flight chỉ an toàn khi các request thực sự chia sẻ cùng quyết định xác minh.** Một key quá rộng có thể **trộn danh tính hoặc quyền** giữa tokens/tenants/issuers.

### 6.1. Không cache theo subject

Sai:

~~~text
cache_key = sub
~~~

Hai access tokens cùng user có thể khác scopes, audience, expiration, Client và sender binding.

~~~text
Token A: sub=user-42, scope=orders:read
Token B: sub=user-42, scope=profile:read
~~~

Nếu cache theo user-42, Token B có thể thừa hưởng SCOPE_orders:read từ Token A: **authorization bypass**.

### 6.2. Không dùng raw token làm key công khai

Sai:

~~~text
redis-key = "Bearer:" + raw_access_token
metric_label = raw_access_token
log_token = raw_access_token
~~~

Bearer token là bí mật; cache keys có thể xuất hiện trong Redis diagnostics, tracing, slow logs hoặc hỗ trợ sự cố.

### 6.3. Cache key có fingerprint được bảo vệ

Một cấu trúc khái niệm:

~~~text
token_fingerprint = HMAC-SHA256(cache_secret, raw_access_token)

cache_key = encode_unambiguously(
    trusted_issuer_id,
    introspection_caller_identity,
    expected_audience,
    token_policy_version,
    mapping_policy_version,
    token_fingerprint
)
~~~

**HMAC-SHA256** giúp không để raw token trong key; secret HMAC phải được quản lý như bí mật nội bộ. **encode_unambiguously** là phép mã hóa cấu trúc với độ dài/kiểu rõ, không phải Java/Spring API có sẵn.

### 6.4. Context nào cần vào key?

| Thành phần | Vì sao |
|---|---|
| **Token fingerprint** | Phân biệt access tokens |
| **Trusted issuer/AS** | Không gộp token namespaces khác AS |
| **RS introspection caller** | AS có thể trả metadata khác tùy caller |
| **Expected audience/resource** | Không dùng verified result của payments-api tại orders-api |
| **Policy version** | Tránh tái sử dụng result/authorities theo policy cũ |
| **Tenant/profile context** | Chỉ khi thực sự ảnh hưởng verification và đã trusted |

**Không** lấy context từ header tùy ý do Client gửi để tự mở vô hạn cache partitions.

### 6.5. Token case và encoding

Không lowercase raw token, không Base64-decode hoặc trim theo suy đoán trước HMAC. Token là opaque credential có ý nghĩa byte/character exact theo AS contract. Những biến đổi khác nhau ở proxy/cache/RS có thể gây key collision hoặc cache miss giả.

### 6.6. HMAC key rotation

Khi đổi cache-secret, fingerprints cũng đổi và cache trở nên cold. Cần kế hoạch rollout/AS capacity cho cold wave; không giữ raw token để “giữ cache key cũ”. Có thể dùng key identifier và namespace có kiểm soát nếu cần migration.

## 7. TTL của cached introspection result: giới hạn an toàn

Một positive cache entry có thể chứa principal được AS xác minh, nhưng quyền dùng nó chỉ tồn tại trong **freshness window được phê duyệt**.

Các mốc khác nhau:

- **exp**: token expiration do AS cấp.
- **AS active**: trạng thái ở thời điểm introspection.
- **Cache TTL**: thời gian RS sẵn sàng tái dùng kết quả đó.
- **Revocation lag budget**: độ trễ tối đa chấp nhận giữa AS revoke và RS ngừng chấp nhận token.
- **Mapping policy freshness**: thời gian authority mapping được phép giữ.
- **Sender proof**: điều kiện phải kiểm trên request mới, không được cache như đã xảy ra mãi mãi.

### 7.1. Công thức TTL dương

Một quy tắc minh họa:

\[
TTL_{positive} =
\max\left(0,\;\min(TTL_{policy},\;exp-now-safetyMargin,\;TTL_{revocationBudget})\right)
\]

Không lấy TTL lớn hơn thời gian token còn hợp lệ. **TTL của cache không phải token TTL mới**.

### 7.2. Nếu AS không trả exp?

RFC 7662 yêu cầu **active**, các metadata khác có thể không được trả trong mọi hệ thống. Nếu RS policy bắt buộc exp thì **reject response thiếu exp**. Nếu hệ thống có contract khác, phải định nghĩa cache TTL chặt và cơ sở tin cậy; không mặc định token sống thêm 24 giờ.

### 7.3. Trường hợp now = exp

Theo quy tắc expiration thường dùng, tại **now >= exp**, token không còn hợp lệ. Nếu một cached principal trả lại đúng lúc exp vừa tới, RS phải kiểm lại expiration tại thời điểm sử dụng; không tin rằng cache tự evict đúng từng nanosecond.

### 7.4. TTL có thể cần ngắn hơn revocation budget

Ví dụ:

~~~text
Token còn sống: 15 phút
AS/RS chấp nhận độ trễ revoke tối đa: 10 giây
Cache safety margin: 2 giây
=> Positive cache TTL không quá 10 giây,
   và không vượt (exp - now - 2 giây).
~~~

Các con số chỉ minh họa, không phải OAuth quy định cache 10 giây.

### 7.5. Jitter không được kéo TTL quá hạn

Nếu muốn giảm wave khi nhiều keys hết TTL cùng lúc, hãy dùng **negative jitter** hoặc random TTL **ngắn hơn** TTL an toàn.

~~~text
safe_ttl = min(policy_cap, until_exp, revocation_budget)
effective_ttl = safe_ttl - random(0, jitter_window)
~~~

Phải bảo đảm effective_ttl không âm, không mở rộng exp hoặc revocation window. Đặc biệt, không tự +random để đặt TTL vượt safe cap.

## 8. Revocation: ràng buộc cần nhớ trước mọi tối ưu

**Positive introspection cache** luôn có thể tạo khoảng lệch giữa trạng thái AS và quyết định RS.

~~~text
09:00:00 AS trả active=true, RS cache T trong 8 giây.
09:00:03 AS revoke T.
09:00:04 RS cache hit có thể vẫn cho T qua.
09:00:08 Cache hết TTL.
09:00:09 RS introspect, AS trả active=false.
~~~

Đây là **revocation lag**. Single-flight không làm cửa sổ này biến mất; nó chỉ giảm concurrent redundant lookups.

### 8.1. Không gia hạn TTL vì quá tải

Sai:

~~~text
AS timeout -> extend cached active=true by 60 seconds
Bulkhead full -> refresh expiry of old entry
Circuit breaker open -> keep old principal forever
~~~

Đây là **fail-open qua cache**. Khi entry hết TTL bảo mật, không còn đủ bằng chứng để xác thực request mới.

### 8.2. Revalidation không đủ nếu bị revoke ngay sau đó

Introspection trả active=true là ảnh chụp trạng thái ở thời điểm AS trả kết quả. Revoke có thể xảy ra sau đó; cần lựa chọn TTL theo risk, có event invalidation/near-real-time revocation cho API nhạy cảm nếu contract hỗ trợ.

### 8.3. Role/scope thay đổi

Nếu AS rút scope hoặc app đổi role mapping, cached principal chứa authorities cũ có thể tồn tại tới TTL hoặc tới khi invalidate. Policy version và source-of-truth role check rất quan trọng.

### 8.4. Không coi exp là chỉ báo duy nhất

Token chưa hết hạn nhưng bị revoke vẫn không được chấp nhận sau khi freshness budget cho phép. Chỉ kiểm exp tại cache hit mà không bao giờ tái introspect là sai.

## 9. Single-flight: coalescing cho cùng cache key

**Single-flight** là cơ chế đảm bảo trong một phạm vi phối hợp (thường **một JVM instance**) chỉ có tối đa một **loader đang chạy cho mỗi cache key**.

### 9.1. Phân biệt ba trạng thái

~~~text
1. CACHE HIT:
   return verified cached result if still valid.

2. CACHE MISS, NO LOADER:
   register in-flight loader -> call AS once -> publish result.

3. CACHE MISS, LOADER EXISTS:
   join the same in-flight result -> no extra AS call.
~~~

### 9.2. Cần remove in-flight khi xong

Bảng in-flight state không được phình vô hạn. Khi leader thành công hoặc thất bại, phải hoàn tất followers và dọn entry phù hợp, tránh future treo hoặc stale failed result tồn tại mãi.

### 9.3. Failure sharing không phải positive caching

Nếu một AS call trả active=false, những followers cùng key có thể nhận chung lỗi invalid trong khoảng flight đang diễn ra; nhưng không mặc định cache lỗi đó lâu dài.

Nếu AS timeout, mọi followers của flight nhận lỗi unavailable, **không** được tạo principal và cũng không negative-cache timeout như token invalid.

### 9.4. Không chờ vô hạn

Follower chờ leader cũng tiêu request thread/context. Phải gắn deadline và đặt bulkhead/timeout cho leader; không tạo hàng nghìn followers chờ vô hạn khi AS treo.

### 9.5. Scope của single-flight

- **Per process/JVM:** Dễ triển khai, không cần distributed lock.
- **Per RS replica:** Mỗi replica có leader riêng cho cùng token.
- **Cross-replica:** Cần shared coordination/cache, phức tạp hơn; không có sẵn khi chỉ dùng Caffeine local.

### 9.6. Tại sao một mutex global là sai?

Nếu khóa toàn bộ introspection bằng một mutex, Token A đang chờ AS có thể chặn Token B hoàn toàn khác. Single-flight phải **theo key**, kết hợp global concurrency cap để chống nhiều distinct keys.

## 10. Caffeine: cache.get atomic loading và request coalescing

**Caffeine** là thư viện in-memory cache cho Java. Khi dùng **Cache.get(key, mappingFunction)**, mapping function được thực hiện atomically cho key và các callers cùng key có thể cùng chờ một computation, tránh nhiều loader đồng thời trên một key trong **một cache instance**.

### 10.1. Anti-pattern check-then-act

Sai:

~~~java
CachedPrincipal entry = cache.getIfPresent(key);
if (entry == null) {
    CachedPrincipal loaded = introspectAndVerify(rawToken);
    cache.put(key, loaded);
    return loaded;
}
return entry;
~~~

Hai hay nhiều threads có thể cùng nhìn thấy null rồi đồng loạt gọi AS, tạo stampede.

### 10.2. Dùng atomic get

~~~java
CachedPrincipal entry = cache.get(
    key,
    ignored -> introspectAndVerify(rawToken)
);
~~~

Các callers dùng **cùng key** trên cùng Caffeine cache thường chỉ chạy loader một lần tại thời điểm cache miss. Lưu ý:

- **Loader phải có timeout**, nếu không followers có thể bị giữ lâu.
- **Không re-enter cùng key** từ mapping function, vì có thể gây deadlock/undefined recursive update.
- Không làm cache key phụ thuộc raw token hoặc untrusted caller context sai.
- Trả result chỉ sau verification; exception không được biến thành positive entry.
- Cache size/TTL hữu hạn và security policy áp lại khi dùng result.

### 10.3. Single-flight không tự giảm tổng distinct-key load

Nếu 10.000 requests mang 10.000 tokens khác nhau, có 10.000 keys và tối đa 10.000 loaders nếu không có giới hạn khác. Cần **Bulkhead**, **Rate Limiter**, request budgets và AS quota để ngăn overload.

### 10.4. Caffeine không tự là distributed cache

Mỗi JVM có Caffeine cache riêng. Các replicas cùng cold miss một token vẫn có thể cùng gọi AS. Muốn coalesce cluster-wide cần shared topology/coordination khác, nhưng tăng độ phức tạp và rủi ro về trust context.

## 11. Thiết kế Caffeine caching decorator an toàn

Để chống cache stampede trong Spring Security, ta có thể bọc **OpaqueTokenIntrospector** chuẩn bằng một lớp có Caffeine cache. Khi nhiều requests cùng token và cache miss, lớp này chỉ để **một loader theo cache key** gọi AS; followers cùng chờ kết quả.

~~~text
Resource Server
  -> Cache key = HMAC token fingerprint + trusted context
  -> Caffeine Cache.get(key, mappingFunction)
       -> HIT: trả verified entry còn hạn
       -> MISS:
            Caffeine phối hợp một loader theo key
            -> delegate.introspect(rawToken)
            -> validate aud, exp, token class/policy
            -> cache principal với TTL giới hạn
  -> re-check exp tại thời điểm trả
  -> scope/domain authorization vẫn áp
~~~

### 11.1. Những bất biến

1. **Delegate là nơi xác minh authoritative state**: không tự quyết token active bằng token format.
2. **Cache key mang đủ trust context**, không theo subject đơn thuần.
3. **Không ghi raw token** vào cache key, metrics hoặc logs.
4. **Only positive validated entries** được lưu; AS lỗi không được coi token valid.
5. **Caffeine instance phải được dùng chung** giữa requests của cùng RS instance.
6. **Per-key atomic loading** tránh các AS calls trùng cho cùng token/context.
7. **TTL có hard cap** từ exp, policy cap và revocation budget.
8. Cache hit vẫn cần kiểm expiration theo thời gian hiện tại.
9. Cache không thay scope, tenant, ownership và sender proof.
10. Những request có keys khác nhau vẫn cần Bulkhead/Rate Limiter.

### 11.2. Entry chứa gì?

Một representation:

~~~java
record CachedPrincipal(
    OAuth2AuthenticatedPrincipal principal,
    Instant expiresAt,
    long cacheTtlNanos
) {}
~~~

Không lưu raw token. Tuy nhiên principal attributes có thể chứa **sub, client_id, tenant_id, roles**, nên cũng phải có chính sách data retention, heap dumps, serialization và access control.

### 11.3. Không chỉ cache active=true

Nếu chỉ giữ Boolean true, một module có thể vô tình bỏ qua audience, exp, scope và token class. Cache phải phục vụ **quyết định xác minh có đủ metadata**, rồi domain authorization vẫn phải áp trên request mới.

## 12. Code Java: Caffeine cache.get atomic loading

Ví dụ dưới đây dành cho **synchronous Spring Security Servlet OpaqueTokenIntrospector**, dùng Caffeine Cache.get(key, mappingFunction) để gộp các misses cùng key **trong một JVM**.

### 12.1. Implementation minh họa

~~~java
package example.security;

import java.time.Clock;
import java.time.DateTimeException;
import java.time.Duration;
import java.time.Instant;
import java.util.Collection;
import java.util.Objects;
import java.util.function.Function;

import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.Expiry;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class CachingOpaqueTokenIntrospector
        implements OpaqueTokenIntrospector {

    public record CacheKey(
        String trustedAsId,
        String introspectionCallerId,
        String resourceAudience,
        String policyVersion,
        String tokenFingerprint) {}

    public record CachedPrincipal(
        OAuth2AuthenticatedPrincipal principal,
        Instant expiresAt,
        long ttlNanos) {}

    private final OpaqueTokenIntrospector delegate;
    private final Cache<CacheKey, CachedPrincipal> cache;
    private final Function<String, String> fingerprinter;
    private final Clock clock;
    private final String asId;
    private final String callerId;
    private final String audience;
    private final String policyVersion;
    private final Duration maxPositiveTtl;
    private final Duration revocationBudget;
    private final Duration safetyMargin;

    public CachingOpaqueTokenIntrospector(
        OpaqueTokenIntrospector delegate,
        Function<String, String> fingerprinter,
        Clock clock,
        String asId,
        String callerId,
        String audience,
        String policyVersion,
        Duration maxPositiveTtl,
        Duration revocationBudget,
        Duration safetyMargin,
        long maximumEntries) {

        this.delegate = Objects.requireNonNull(delegate);
        this.fingerprinter = Objects.requireNonNull(fingerprinter);
        this.clock = Objects.requireNonNull(clock);
        this.asId = requireText(asId);
        this.callerId = requireText(callerId);
        this.audience = requireText(audience);
        this.policyVersion = requireText(policyVersion);
        this.maxPositiveTtl = positiveBounded(maxPositiveTtl);
        this.revocationBudget = positiveBounded(revocationBudget);
        this.safetyMargin = Objects.requireNonNull(safetyMargin);

        if (safetyMargin.isNegative() || maximumEntries <= 0) {
            throw new IllegalArgumentException("Invalid cache policy");
        }

        this.cache = Caffeine.newBuilder()
            .maximumSize(maximumEntries)
            .expireAfter(new Expiry<CacheKey, CachedPrincipal>() {
                @Override
                public long expireAfterCreate(
                    CacheKey key, CachedPrincipal value,
                    long nowNanos) {
                    return value.ttlNanos();
                }

                @Override
                public long expireAfterUpdate(
                    CacheKey key, CachedPrincipal value,
                    long nowNanos, long currentDuration) {
                    return currentDuration;
                }

                @Override
                public long expireAfterRead(
                    CacheKey key, CachedPrincipal value,
                    long nowNanos, long currentDuration) {
                    return currentDuration;
                }
            })
            .build();
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String rawToken) {
        // All context fields are trusted service configuration.
        CacheKey key = new CacheKey(
            asId, callerId, audience, policyVersion,
            fingerprinter.apply(rawToken)
        );

        // Atomic mapping per key in this cache instance.
        CachedPrincipal entry = cache.get(
            key,
            ignored -> loadAndValidate(rawToken)
        );

        // Defense in depth: use-time expiration check.
        if (!clock.instant().isBefore(entry.expiresAt())) {
            cache.invalidate(key);
            throw new BadOpaqueTokenException("Token expired");
        }

        return entry.principal();
    }

    private CachedPrincipal loadAndValidate(String rawToken) {
        OAuth2AuthenticatedPrincipal verified =
            delegate.introspect(rawToken);

        if (!hasAudience(verified.getAttribute("aud"), audience)) {
            throw new BadOpaqueTokenException("Wrong resource audience");
        }

        Instant expiresAt = toInstant(verified.getAttribute("exp"));
        Instant now = clock.instant();
        if (expiresAt == null || !now.isBefore(expiresAt)) {
            throw new BadOpaqueTokenException(
                "Missing or expired access token"
            );
        }

        Duration remaining = Duration.between(now, expiresAt);
        Duration usableWindow = remaining.minus(safetyMargin);

        long ttlNanos = 0L;
        if (!usableWindow.isNegative() && !usableWindow.isZero()) {
            Duration ttl = minimum(
                maxPositiveTtl, revocationBudget, usableWindow
            );
            ttlNanos = ttl.toNanos();
        }

        // TTL=0 means no reusable positive entry.
        return new CachedPrincipal(
            verified, expiresAt, ttlNanos
        );
    }

    private static boolean hasAudience(Object raw, String expected) {
        if (raw instanceof String value) {
            return expected.equals(value);
        }
        if (raw instanceof Collection<?> values) {
            return values.stream().anyMatch(expected::equals);
        }
        return false;
    }

    private static Instant toInstant(Object raw) {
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
        } catch (DateTimeException invalid) {
            return null;
        }
        return null;
    }

    private static Duration minimum(
        Duration a, Duration b, Duration c) {
        Duration result = a.compareTo(b) <= 0 ? a : b;
        return result.compareTo(c) <= 0 ? result : c;
    }

    private static String requireText(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing cache context");
        }
        return value;
    }

    private static Duration positiveBounded(Duration value) {
        Objects.requireNonNull(value);
        if (value.isNegative() || value.isZero()
                || value.compareTo(Duration.ofHours(1)) > 0) {
            throw new IllegalArgumentException(
                "Cache cap must be positive and bounded"
            );
        }
        return value;
    }
}
~~~

### 12.2. Vì sao ví dụ này chống stampede?

Lệnh then chốt:

~~~java
CachedPrincipal entry = cache.get(
    key, ignored -> loadAndValidate(rawToken));
~~~

**Caffeine Cache.get(key, mappingFunction)** áp phép tính atomically theo key trong cùng instance. Nhiều threads cùng key không đồng loạt gọi loader trong một đợt miss, thay vì **getIfPresent + manual call + put** dễ tạo race.

### 12.3. Các giả định bắt buộc

- Delegate chuẩn thực sự xác minh **AS active state** qua introspection và bảo đảm **access token class** theo hợp đồng AS–RS.
- RS policy **bắt buộc aud và exp**; RFC 7662 không yêu cầu hai field này có mặt trong mọi response.
- Các kiểu aud/exp được ví dụ chấp nhận là **String/Collection** và **Instant/Long/Integer epoch seconds**; claim converter khác phải được hỗ trợ có kiểm thử.
- Cache này **không được dùng để thay DPoP/mTLS proof validation trên mỗi HTTP request**.
- Caffeine sống trong **một JVM**; nhiều replicas vẫn có thể gọi AS đồng thời.
- **Không có negative cache** trong ví dụ; errors không trở thành cached principals.
- Config maxEntries/TTL phụ thuộc memory/AS budget; các con số không phải OAuth defaults.

### 12.4. TTL=0 không phải invalid token

Một token có exp trong tương lai nhưng không đủ safety margin để cache có thể vẫn hợp lệ tại thời điểm hiện tại. Loader trả entry có TTL 0, Caffeine không duy trì nó lâu; phương thức introspect kiểm now < exp trước khi trả principal.

Nếu chính sách token yêu cầu **reject sớm trước exp**, thực thi một policy riêng và kiểm cả trên cache hit.

### 12.5. Vì sao expireAfterRead không gia hạn TTL?

Nếu mọi hit làm TTL mới tăng thêm 10 giây, token hot có thể tồn tại trong cache mãi sau revoke. Trong mẫu này, expireAfterRead giữ **currentDuration** (thời gian còn lại), không tự mở rộng freshness window.

### 12.6. Tại sao còn cần Bulkhead?

Single-flight giúp **same key**; attacker có thể gửi 10.000 unique tokens tương đương 10.000 keys. Cần giới hạn AS in-flight calls và request rates, không chỉ atomic cache loads.

### 12.7. Một giới hạn về performance

Caffeine Cache.get với loader đồng bộ có thể giữ **followers chờ loader** trong khi AS chậm. Điều này là bình thường với Servlet-style API; cần request deadlines, HTTP timeout và bounded worker threads. Không coi Caffeine là giải pháp non-blocking tự động.

## 13. HMAC-SHA256 token fingerprinter cho cache key

**Raw access token là Bearer secret**. Redis/cache key được log hoặc truy vấn bởi hệ thống vận hành có thể trở thành nguồn rò rỉ.

Một helper Java minh họa:

~~~java
package example.security;

import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacTokenFingerprinter {

    private final SecretKeySpec key;

    public HmacTokenFingerprinter(byte[] secret) {
        if (secret == null || secret.length < 32) {
            throw new IllegalArgumentException(
                "HMAC secret is missing or too short"
            );
        }
        this.key = new SecretKeySpec(
            secret.clone(), "HmacSHA256"
        );
    }

    public String fingerprint(String rawToken) {
        try {
            // Mac is mutable; create per invocation.
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(key);
            return HexFormat.of().formatHex(
                mac.doFinal(rawToken.getBytes(StandardCharsets.UTF_8))
            );
        } catch (GeneralSecurityException error) {
            throw new IllegalStateException(
                "Unable to generate cache fingerprint", error
            );
        }
    }
}
~~~

### 13.1. Secret từ đâu?

Lấy secret từ trusted secret manager/KMS hoặc môi trường cấu hình được bảo vệ. Không hardcode một byte array cố định cho mọi deployment. HMAC key **khác** AS introspection caller credential.

### 13.2. Thread safety

**javax.crypto.Mac** là mutable object không mặc định thread-safe. Ví dụ tạo Mac mới cho từng lần để tránh races. Một cơ chế pooling có thể tối ưu nhưng thêm complexity/key rotation semantics.

### 13.3. Fingerprint có nên log?

HMAC fingerprint không chứa raw token, nhưng vẫn là stable pseudonymous ID của token. Không đưa vào public logs/metrics labels, trừ khi có quy trình audit chặt với retention, access control và lý do chính đáng.

### 13.4. HMAC rotation tạo cold cache

Khi đổi secret, cùng token có fingerprint mới, dẫn tới cache miss. Dự tính AS capacity cho rollout, đặc biệt khi đổi key trên toàn cluster cùng thời điểm. Không giữ raw tokens để “khôi phục” keys cũ.

## 14. Spring Boot wiring: bọc introspector chuẩn

### 14.1. Maven dependencies

~~~xml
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
~~~

Dùng Spring Boot dependency management/BOM phù hợp Java và Spring Security version.

### 14.2. application.yml minh họa

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.vn/oauth2/introspect
          client-id: orders-rs
          client-secret: REPLACE_WITH_SECRET_REFERENCE

security:
  introspection-cache:
    max-entries: 50000
    max-positive-ttl: 8s
    revocation-budget: 8s
    safety-margin: 2s
    expected-audience: orders-api
    policy-version: orders-v3
~~~

**security.introspection-cache** là namespace do ứng dụng định nghĩa, **không phải property mặc định** của Spring Security. Cần tạo @ConfigurationProperties binding/validation, nạp secrets từ nơi an toàn và không đưa credential thật vào source.

### 14.3. Bean wiring

~~~java
@Configuration
class OpaqueResourceSecurityConfig {

    @Bean
    Clock tokenClock() {
        return Clock.systemUTC();
    }

    @Bean
    OpaqueTokenIntrospector opaqueTokenIntrospector(
            IntrospectionSettings settings,
            Clock tokenClock,
            HmacTokenFingerprinter fingerprinter) {

        OpaqueTokenIntrospector standard =
            SpringOpaqueTokenIntrospector
                .withIntrospectionUri(settings.uri())
                .clientId(settings.clientId())
                .clientSecret(settings.clientSecret())
                .build();

        return new CachingOpaqueTokenIntrospector(
            standard,
            fingerprinter::fingerprint,
            tokenClock,
            settings.trustedAsId(),
            settings.callerId(),
            settings.audience(),
            settings.policyVersion(),
            Duration.ofSeconds(8),
            Duration.ofSeconds(8),
            Duration.ofSeconds(2),
            50_000
        );
    }
}
~~~

**IntrospectionSettings** là application-defined configuration bean/record, không phải built-in Spring type. Các imports thuộc Spring Context, Java Time, Spring Security introspection package. **SpringOpaqueTokenIntrospector.withIntrospectionUri** tùy version: dùng Javadoc/BOM thực tế.

### 14.4. HmacTokenFingerprinter bean

Bean này phải nhận cache HMAC secret từ secret manager; không log secret hoặc toàn bộ configuration object. Nếu thay secret, lên kế hoạch cold cache rollout và xóa/rotate cache entries cũ có kiểm soát.

### 14.5. SecurityFilterChain

~~~java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(authz -> authz
            .requestMatchers(HttpMethod.GET, "/orders/**")
                .hasAuthority("SCOPE_orders:read")
            .anyRequest().authenticated()
        )
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(Customizer.withDefaults()))
        .build();
}
~~~

Cần kiểm Spring Resource Server thực sự chọn **caching wrapper bean** ở route /orders/**. Nếu nhiều beans/FilterChains hoặc profile test khác, có nguy cơ bypass wrapper. Scope/tenant/object-level authorization vẫn cần được thực thi.

### 14.6. Caching không tự tạo web login session

Cache verified introspection result chỉ giúp RS tái sử dụng token verification trong thời gian hợp lệ. Client vẫn phải trình Bearer access token trên mỗi protected request; cache không biến token thành web cookie hay session vô hạn.

## 15. Caffeine local và giới hạn trên nhiều replicas

Một Caffeine cache trong JVM chỉ coalesce các loader cùng key **trong JVM đó**:

~~~mermaid
flowchart TD
    C["OAuth Clients"] --> G["API Gateway"]
    G --> R1["RS replica 1 / Caffeine local"]
    G --> R2["RS replica 2 / Caffeine local"]
    G --> R3["RS replica 3 / Caffeine local"]
    R1 --> A["Authorization Server"]
    R2 --> A
    R3 --> A
~~~

Nếu ba replicas đều cold miss Token T cùng lúc, mỗi replica có thể tạo **một leader riêng**, tổng ba AS calls.

### 15.1. Vẫn là cải thiện lớn

Với 100 đồng thời cùng token trên mỗi replica, local coalescing có thể giảm từ 300 duplicate calls xuống khoảng 3 calls; nhưng không đạt đúng một call trên toàn cluster.

### 15.2. Những phương án giảm stampede cross-replica

- Rolling deployments thay vì restart tất cả replicas đồng loạt.
- Shared distributed cache chứa verified metadata theo key đúng context.
- Distributed single-flight/lease khi đo được nhu cầu thực.
- AS-side caching/rate/concurrency budgets.
- Local Caffeine + Bulkhead + positive TTL giới hạn.
- Pacing batch workers dùng cùng service token.

### 15.3. Không cần distributed lock trong mọi hệ thống

Nếu local single-flight đã giảm tải AS dưới capacity, thêm Redis lock có thể tăng latency, fault modes, coordination overhead và nguy cơ sai freshness policy mà lợi ích nhỏ. Quyết định dựa trên AS QPS, peak misses và incident data.

### 15.4. Shared cache có thể lan sai quyền

Nếu một entry sai audience, hết exp hoặc giữ role đã revoke được chia sẻ cho mọi RS replicas, lỗi bảo mật lan rộng hơn local cache. Shared cache cần integrity, access control, TTL, context namespace và kiểm lại policy.

## 16. Distributed single-flight với Redis lease

Khi nhiều replicas cùng kiểm một hot key, có thể dùng Redis cache và một **distributed lease** chỉ định leader.

### 16.1. Quy trình minh họa

~~~text
Replica A:
  L1 local verified cache MISS
  L2 Redis verified cache MISS
  Try acquire lease(T)
  Lease acquired -> leader -> AS call

Replica B:
  L1 MISS, L2 MISS
  Lease held by A -> follower
  Bounded backoff/poll -> L2 re-read

Leader A:
  AS validates active token
  RS checks aud/exp/policy
  Write positive entry with bounded TTL
  Release lease safely if still owner

Follower B:
  See verified entry
  Revalidate context/exp and request-specific policy
  Use only if still within freshness budget
~~~

### 16.2. Redis SET NX PX

Lệnh minh họa:

~~~text
SET intro:lease:<HMAC_CONTEXT_FINGERPRINT> <RANDOM_OWNER_ID> NX PX 3000
~~~

- **NX** chỉ tạo lease nếu key chưa tồn tại.
- **PX 3000** dùng expiration 3 giây cho lease (minh họa).
- **RANDOM_OWNER_ID** phân biệt leader hiện tại với leader cũ.
- Key không chứa raw access token.

**Lease TTL là giới hạn phối hợp, không phải OAuth token TTL hoặc cached principal TTL.**

### 16.3. Chỉ owner mới được release

Không xóa lease bằng DEL vô điều kiện. Nếu A bị pause khiến lease hết hạn và B trở thành owner mới, A không được xóa lease của B.

Một đoạn Lua compare-and-delete:

~~~lua
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
end
return 0
~~~

Việc so sánh và xóa phải atomically được thực thi trên Redis. Nhưng đây **chưa phải distributed coordination protocol đầy đủ**; còn cần write ordering, lock ownership và failure handling.

### 16.4. Follower phải có deadline

Khi leader crash hoặc Redis/AS timeout, follower không được đợi mãi. Dùng bounded polling, jitter, overall HTTP deadline và policy fail-closed. Không tạo principal từ thông tin “đang có lease”.

### 16.5. Redis là một dependency mới

Nếu Redis down, caching/locking có thể bị lỗi. Thiết kế quyết định có cho phép fallback sang **bounded direct introspection** với local Bulkhead không; nếu không còn xác minh được phải fail closed. Không bao giờ trả active=true chỉ vì cache service unavailable.

## 17. Stale leader, fencing tokens và stale-write

TTL của distributed lease không đảm bảo chỉ có một leader trong toàn bộ duration của AS call. Một lời gọi có thể kéo dài hơn lease.

### 17.1. Race nguy hiểm

~~~text
t0 A lấy lease cho Token T, bắt đầu introspect.
t1 AS trả active=true nhưng response tới A chậm.
t2 Lease A hết hạn.
t3 B lấy lease mới và gọi AS.
t4 Token T đã bị revoke; AS trả active=false cho B.
t5 A hoàn thành muộn và ghi positive active=true.
~~~

Nếu store không kiểm thứ tự write, **kết quả positive cũ có thể ghi đè trạng thái mới**.

### 17.2. Fencing token / generation

Một hướng bảo vệ:

1. Mỗi leader được một **generation tăng đơn điệu**.
2. Cache store chấp nhận write **chỉ khi generation phù hợp**.
3. Compare generation và write phải có tính atomic.
4. Khi có revocation/invalidation event, dùng barrier/version phù hợp để ngăn old positive state tái xuất hiện.
5. Có TTL ngắn và expiration checks trên mỗi request dù coordination tốt.

### 17.3. Fencing không bảo đảm revoke tức thời

Ngay cả khi chỉ có một writer, AS có thể trả active=true lúc t0 và token revoke lúc t1. Cached result sẽ stale tới TTL/invalidation. Fencing ngăn **older writer overwrite newer state**; nó không thay revocation mechanism.

### 17.4. Điều kiện để dùng trong production

Cần review cả Redis failover, network partitions, monotonic versions, lease renewals, cancel/outage behavior, unauthorized cache clients, serialization và data confidentiality. Không xem ba dòng SET/GET/DEL là distributed lock hoàn chỉnh.

## 18. TTL jitter giúp giảm expiry waves

Nếu rất nhiều keys được tạo cùng tick và TTL luôn 30 giây, chúng có thể hết hạn đồng thời:

~~~text
t0: create entries A, B, C, D with TTL=30s
t30: all expire -> burst of AS lookups
~~~

**TTL jitter** làm lệch thời điểm hết hạn mỗi entry, giảm tập trung tải.

### 18.1. Tính jitter bên trong safe TTL

~~~text
safeTTL = min(
    maxPositiveTTL,
    exp - now - safetyMargin,
    revocationBudget
)

jitter = uniformRandom(0, jitterRange)
effectiveTTL = max(0, safeTTL - jitter)
~~~

Dùng **negative jitter** để không bao giờ kéo dài expiration/revocation window.

### 18.2. Ví dụ

~~~text
Policy cap:        20 giây
Jitter:             0..4 giây
Effective TTL:     16..20 giây
~~~

Đây là số minh họa. Không lấy “20 giây” làm RFC/Spring Security default.

### 18.3. Jitter không thay single-flight

Một **hot Token T** hết hạn vẫn có thể nhận 100 requests đồng thời trong 50 ms; jitter chỉ thay đổi lúc hết hạn, không gộp 100 cache misses cùng key. Vẫn cần single-flight.

### 18.4. Jitter không xử lý unique-key flood

Mỗi request có token khác nhau khiến key luôn mới; không có expiration wave để phân tán. Giải pháp là admission control, rate limits, bounded cache và Bulkhead.

## 19. Refresh-ahead: chủ động tái introspect hot entries

Để tránh cache miss tại đúng thời điểm TTL hết, có thể **refresh trước hard expiry**, nhưng cần chính sách bảo mật nghiêm ngặt.

### 19.1. Soft refresh khác hard expiry

~~~text
AS verifies T at t0.
Entry valid until t0+10s.

At t0+7s:
  start one bounded background refresh.

During refresh:
  serve existing entry only while within original hard TTL.

If refresh succeeds:
  replace with newly verified entry and bounded new TTL.

If refresh fails:
  do not extend original hard TTL.
~~~

### 19.2. Refresh cùng key cũng phải coalesce

Nếu mọi request nhìn thấy “refresh due” và tự gọi AS, sẽ tạo **refresh stampede**. Cần một in-flight refresh marker/future theo key, capped concurrency và timeout.

### 19.3. Chỉ refresh hot keys

Không lập lịch refresh cho từng token rác được attacker gửi. Chọn keys theo access frequency có bounds; không tạo background jobs vô hạn.

### 19.4. Không refresh để kéo dài chính token

**Introspection chỉ kiểm trạng thái**, không phát hành access token mới. Nếu token hết hạn, OAuth Client cần access token mới qua grant/refresh flow đúng. Không cho cached principal sống dài hơn exp.

### 19.5. Refresh tác động revocation lag

Nếu AS trả active=false trong background refresh, entry positive cũ phải được invalidated nhanh và không tiếp tục dùng. Nếu AS timeout, entry chỉ có thể tồn tại đến **hard security expiry cũ**.

## 20. Stale-while-revalidate: phân biệt “stale mềm” và “stale bảo mật”

Caching web content hay dùng **stale-while-revalidate (SWR)**: phục vụ dữ liệu hết TTL rồi refresh ngầm. Với access token, một entry đã vượt **security TTL** có thể đại diện token bị revoke, hết hạn hoặc mất quyền.

### 20.1. Một thiết kế hợp lệ có thể có hai mốc

~~~text
softRefreshAt < hardSecurityExpiresAt

Before soft refresh:
  use verified entry normally.

Between soft and hard:
  initiate bounded refresh once;
  use existing entry only while hard TTL still valid.

At/after hard:
  do not reuse entry without new authoritative verification.
~~~

Đây là **refresh-ahead trong thời hạn bảo mật** chứ không phải stale sau hard expiry.

### 20.2. Những fallback nguy hiểm

~~~text
AS timeout -> extend positive cache entry for 60 seconds
Circuit breaker open -> serve last known principal forever
Bulkhead full -> return cached principal by subject
~~~

Các lựa chọn này có thể trở thành **fail-open authentication bypass**.

### 20.3. Nếu yêu cầu availability cực cao

Cần thiết kế AS HA, introspection topology và risk-based caching, hoặc cân nhắc token validation architecture khác; không tùy tiện bỏ xác thực trong code ứng dụng.

## 21. Stampede do nhiều tokens khác nhau: cần thêm Bulkhead/Rate Limiter

**Single-flight không phải Rate Limiter.** Một attacker có thể gửi 50.000 opaque token strings ngẫu nhiên; mỗi token tạo một HMAC key khác nhau và mỗi key có một leader riêng.

### 21.1. Các lớp bổ sung

| Cơ chế | Giải quyết |
|---|---|
| **Single-flight** | Trùng calls cùng token/context |
| **Bulkhead** | Giới hạn concurrent AS calls của các keys khác nhau |
| **Rate Limiter** | Giới hạn số attempts đi vào theo thời gian |
| **Timeout** | Giới hạn thời gian call/leader/follower chờ |
| **Circuit Breaker** | Ngừng gọi dependency đang lỗi tạm thời |
| **Bounded Cache** | Ngăn memory DoS từ keys vô hạn |
| **AS-side quota** | Bảo vệ AS từ tất cả RS replicas |
| **Request/header size limit** | Chặn token strings quá lớn trước parsing/AS |

### 21.2. Thứ tự decorator minh họa

~~~text
AudienceExpiryPolicy(
    CaffeineCacheWithSingleFlight(
        CircuitBreaker(
            SemaphoreBulkhead(
                TimedStandardOpaqueTokenIntrospector
            )
        )
    )
)
~~~

Đây là **sơ đồ kiến trúc**, không phải một API built-in. Cache chỉ chứa results đã verified và RS policy phải recheck trên hits. Tùy vị trí breaker/bulkhead, error predicates, AS quota và retries, behavior có thể khác; test thay vì giả định chain nào cũng đúng.

### 21.3. Cache trước Bulkhead

Đặt Bulkhead **bên trong** cache giúp những cache hits không chiếm AS permits. Bulkhead **bên ngoài** cache có thể hữu ích nếu bạn muốn giới hạn toàn bộ token-verification work, nhưng sẽ tốn permits cho cache hits.

### 21.4. Retry phải tránh bão tải

Không retry **BadOpaqueTokenException/active=false**, sai audience hoặc thiếu scope. Với AS timeout, nếu retry, phải có total deadline, backoff/jitter và giới hạn attempts/capacity. Trong nhiều authentication paths, **không retry** là lựa chọn đơn giản hơn.

### 21.5. Circuit breaker không tính invalid tokens như AS failures

AS trả active=false là một kết quả hợp lệ về trạng thái token. Nếu attacker gửi nhiều token giả, không nên làm breaker mở như thể AS đang chết. Phân loại credential-invalid vs transport/AS-unavailable thật.

### 21.6. Scale cluster cần budget chung

Nếu mỗi RS replica cho 24 AS calls đồng thời và có 20 replicas, aggregate max có thể lên tới 480. AS quotas và cluster capacity plan phải xét điều đó; local single-flight không thay tổng ngân sách.

## 22. Follower cancellation, deadline và synchronous blocking

Với **synchronous Cache.get**, các threads cùng key có thể chờ loader hoàn thành. Số AS calls giảm, nhưng **số threads đang chờ** vẫn có thể lớn.

### 22.1. Leader phải có bounded HTTP timeouts

Cần connect timeout, response/read timeout và total validation deadline. Nếu HTTP client treo vô hạn, một leader có thể làm tất cả followers chờ vô hạn.

### 22.2. Follower có deadline riêng

Trong mô hình async/future tự xây, followers nên có deadline độc lập với leader. Follower hết deadline không nhất thiết phải cancel leader (vì các followers khác vẫn cần kết quả).

### 22.3. Cancellation không được phá shared result

Nếu một Client đóng kết nối, cancel tác vụ của riêng nó không nên tùy tiện hủy shared in-flight AS call mà 30 Clients khác đang chờ. Cần refcount/owner semantics hoặc coalescer abstraction có lifecycle rõ.

### 22.4. Coalescing không phải queue vô hạn

Cần ingress rate limits, max pending callers, bounded HTTP request threads và backpressure. Nếu một hot token có một leader và 100.000 followers trong Servlet, AS chỉ nhận một call nhưng RS vẫn có thể cạn threads.

### 22.5. Thread-pool bulkhead không tự biến introspector thành non-blocking

Nếu submit AS call lên executor rồi gọi **Future.get()** đồng bộ trong servlet filter, request thread vẫn chờ. Muốn giải phóng caller threads phải thiết kế async/reactive pipeline end-to-end, với policy/security context propagation đúng.

## 23. WebFlux/reactive: khác Servlet caching

Spring Security **OpaqueTokenIntrospector** là synchronous contract. WebFlux dùng **ReactiveOpaqueTokenIntrospector** và reactive security chain.

### 23.1. Không block Reactor event loop

Không gọi **blocking Caffeine loader + HTTP delegate synchronous** trực tiếp trên Reactor event loop. Cần reactive introspection client và single-flight/cache abstraction hỗ trợ non-blocking, hoặc scheduler strategy có kiểm soát.

### 23.2. Reactive coalescing phải quản lý lỗi

Một **Mono cache** hoặc memoized pending signal có thể chia sẻ completion, nhưng phải quyết định rõ:

- Thời hạn cache success.
- Có cache error signal hay không (thường **không** cache unavailable như token invalid).
- Cancel one subscriber có ảnh hưởng others không.
- Bounded entries và refresh.
- Token/issuer/audience/policy key.
- Revocation/expiration checks.
- Context propagation qua Reactor.

### 23.3. Không dùng .cache() vô hạn

Nếu cache một reactive signal mãi mãi cho access token, token có thể bị revoke/hết hạn mà cached principal vẫn dùng. Cần TTL dynamic theo exp/security budget và invalidation; không mặc định phương thức cache() không tham số an toàn.

### 23.4. Test bằng WebTestClient

Tách tests về mock authenticated principal với tests gọi **ReactiveOpaqueTokenIntrospector** thực hoặc stub AS. Đặc biệt kiểm concurrency same key, cancellation, timeout và invalid-token handling.

### 23.5. Servlet và reactive khác nơi giữ SecurityContext

Servlet thường dựa trên SecurityContextHolder; reactive dùng Reactor Context. Không dùng ThreadLocal token/principal cache tự phát làm cầu nối rồi tạo rò lẫn identity giữa requests.

## 24. Unit test: nhiều requests cùng token chỉ có một loader

Một test đúng cho cache stampede cần xác minh **số loader thực sự chạy trong tình huống concurrent miss**, không chỉ kiểm cache hit sau khi một request đã hoàn thành.

### 24.1. Môi trường test

- **Clock.fixed** để kiểm exp có thể lặp lại.
- **Synthetic access token** không có quyền thực.
- **CountDownLatch** tạo một leader đang chờ.
- **AtomicInteger** đếm số AS delegate calls.
- **ExecutorService** mô phỏng đồng thời.
- **Future.get(timeout)** để CI không treo vô hạn.

### 24.2. JUnit 5 minh họa

~~~java
import java.nio.charset.StandardCharsets;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.Test;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

import static org.junit.jupiter.api.Assertions.*;

class CachingOpaqueTokenIntrospectorTest {

    private static final Clock CLOCK = Clock.fixed(
        Instant.parse("2030-01-01T00:00:00Z"),
        ZoneOffset.UTC
    );

    static OAuth2AuthenticatedPrincipal principal() {
        return new DefaultOAuth2AuthenticatedPrincipal(
            "user-42",
            Map.of(
                "sub", "user-42",
                "aud", List.of("orders-api"),
                "exp", Instant.parse("2030-01-01T00:05:00Z")
            ),
            List.of(new SimpleGrantedAuthority(
                "SCOPE_orders:read"
            ))
        );
    }

    static CachingOpaqueTokenIntrospector subject(
            OpaqueTokenIntrospector delegate) {

        byte[] secret = (
            "test-only-secret-at-least-32-bytes-long"
        ).getBytes(StandardCharsets.UTF_8);

        HmacTokenFingerprinter hmac =
            new HmacTokenFingerprinter(secret);

        return new CachingOpaqueTokenIntrospector(
            delegate, hmac::fingerprint, CLOCK,
            "test-as", "orders-rs",
            "orders-api", "policy-test-v1",
            Duration.ofSeconds(8),
            Duration.ofSeconds(8),
            Duration.ofSeconds(1),
            1000
        );
    }

    @Test
    void twentyConcurrentSameTokenRequestsLoadOnce()
            throws Exception {

        AtomicInteger delegateCalls = new AtomicInteger();
        CountDownLatch loaderEntered = new CountDownLatch(1);
        CountDownLatch finishLoader = new CountDownLatch(1);
        CountDownLatch start = new CountDownLatch(1);

        OpaqueTokenIntrospector delegate = token -> {
            delegateCalls.incrementAndGet();
            loaderEntered.countDown();
            try {
                if (!finishLoader.await(3, TimeUnit.SECONDS)) {
                    throw new IllegalStateException(
                        "Loader test timeout");
                }
            } catch (InterruptedException error) {
                Thread.currentThread().interrupt();
                throw new IllegalStateException(
                    "Loader interrupted", error);
            }
            return principal();
        };

        var cachingIntrospector = subject(delegate);
        ExecutorService pool = Executors.newFixedThreadPool(20);
        List<Future<OAuth2AuthenticatedPrincipal>> futures =
            new ArrayList<>();

        try {
            for (int i = 0; i < 20; i++) {
                futures.add(pool.submit(() -> {
                    if (!start.await(3, TimeUnit.SECONDS)) {
                        throw new IllegalStateException(
                            "Task start timeout");
                    }
                    return cachingIntrospector.introspect(
                        "TEST_SAME_TOKEN");
                }));
            }

            start.countDown();
            assertTrue(loaderEntered.await(
                2, TimeUnit.SECONDS));

            finishLoader.countDown();

            for (Future<OAuth2AuthenticatedPrincipal> future
                    : futures) {
                assertEquals(
                    "user-42",
                    future.get(3, TimeUnit.SECONDS).getName()
                );
            }

            assertEquals(1, delegateCalls.get());
        } finally {
            start.countDown();
            finishLoader.countDown();
            pool.shutdownNow();
        }
    }
}
~~~

### 24.3. Ý nghĩa test

Test dùng **cùng cache instance** và cùng synthetic token trong 20 requests. Nếu tất cả dùng Cache.get atomic loading, dự kiến **delegateCalls = 1** trong một cache miss flight.

Nếu tạo caching introspector mới cho từng request, chúng không chia sẻ cache và có thể tạo 20 calls. Trong production cần một bean/registry với lifecycle đúng.

### 24.4. Unit test chưa chứng minh gì?

Nó không test HTTP introspection thật, TLS/caller credentials, AS active=false, cluster-wide coordination hoặc gateway. Các lớp đó cần integration/chaos tests.

### 24.5. Test token A khác token B

Hai synthetic tokens khác nhau cần **HMAC fingerprints khác nhau**; trả hai principals với scopes khác nhau, assert không nhầm identities/authorities. Một fingerprinter trả cùng fingerprint cho mọi token là thiết kế nguy hiểm nếu dùng production.

## 25. Unit tests cho lỗi AS, audience, expiration và TTL

### 25.1. Invalid token không được positive cache

Một test minh họa:

~~~java
AtomicInteger calls = new AtomicInteger();

OpaqueTokenIntrospector invalid = token -> {
    calls.incrementAndGet();
    throw new BadOpaqueTokenException("inactive");
};

CachingOpaqueTokenIntrospector cache = subject(invalid);

assertThrows(BadOpaqueTokenException.class,
    () -> cache.introspect("TEST_INVALID"));

assertThrows(BadOpaqueTokenException.class,
    () -> cache.introspect("TEST_INVALID"));

assertEquals(2, calls.get());
~~~

Các calls trên là **tuần tự**, nên khi loader thất bại và không tạo positive cache entry, lần sau gọi delegate lại. Một nhóm lỗi đồng thời **không mặc nhiên luôn đồng quy thành đúng một failed call**, vì loader fail có thể cho các callers sau bắt đầu retry loading.

### 25.2. AS timeout không là token invalid

~~~java
OpaqueTokenIntrospector unavailable = token -> {
    throw new OAuth2IntrospectionException(
        "AS temporarily unavailable");
};

assertThrows(OAuth2IntrospectionException.class,
    () -> subject(unavailable).introspect("TEST_ONLY"));
~~~

Không cache exception này như active=true và không tự tạo principal fallback. Phân loại unavailable khác BadOpaqueTokenException.

### 25.3. Wrong audience

Delegate trả principal có **aud=["payments-api"]** trong khi decorator yêu cầu orders-api. Wrapper phải reject và không cache verified-positive entry cho orders-api.

### 25.4. Fixed Clock và exp boundary

Với now=2030-01-01T00:00:00Z:

- exp trước now → reject.
- exp bằng now → reject.
- exp sau now → có thể valid.
- exp missing/wrong type → reject nếu required theo policy.
- Cache TTL không vượt exp-now-safetyMargin.
- Khi cache hit nhưng đồng hồ đã qua exp → reject.

### 25.5. Test cache expiration không dùng Thread.sleep

Caffeine expiration dùng **Ticker/monotonic time**, còn exp security policy dùng **Clock**. Để kiểm deterministic TTL, có thể refactor constructor cho phép inject **Caffeine Ticker** và fake ticker trong test, rồi assert:

~~~text
t=0s:  delegate called -> entry stored.
t=3s:  same token cache hit -> no second call.
t=TTL: next request -> new delegate call.
t>exp: reject even if storage entry somehow exists.
~~~

Tránh Thread.sleep nhiều giây trong CI; dễ flakiness.

### 25.6. Test multi-context

Giống token fingerprint nhưng khác **issuer**, **resource audience**, **introspection caller** hoặc **policy version** không được tái sử dụng entry sai context. Nếu app chạy nhiều AS trong cùng process, test positive/negative isolation cụ thể.

### 25.7. Test HMAC rotation

Đổi HMAC secret làm cache key mới khác key cũ và tạo cold misses; xác minh không có raw token/secret trong logs, metrics và Redis keys.

## 26. MockMvc: cần test HTTP Authorization thật

### 26.1. Helper opaqueToken() không test introspection cache

~~~java
mvc.perform(get("/orders/123")
    .with(opaqueToken().authorities(
        new SimpleGrantedAuthority("SCOPE_orders:read")
    )))
    .andExpect(status().isOk());
~~~

Test helper từ Spring Security Test tạo test Authentication/principal, **không tự gọi real OpaqueTokenIntrospector**. Nó phù hợp kiểm method/HTTP authorization đã có authority, không đủ để test cache stampede.

### 26.2. Gửi raw header với filter chain thật

~~~java
mvc.perform(get("/test/me")
    .header(HttpHeaders.AUTHORIZATION,
        "Bearer TEST_ONLY_OPAQUE_TOKEN"))
    .andExpect(status().isOk());
~~~

Dùng Spring Security FilterChain thật và test bean caching introspector bọc fake delegate/AS stub. Gửi cùng token lần hai và verify delegate calls vẫn 1 trong TTL.

### 26.3. Negative cases cần có

- Thiếu Authorization: không lấy cached principal của request trước.
- Token khác: không thừa hưởng authorities của token cũ.
- active=false: không authenticated.
- AS unavailable: fail closed.
- Wrong aud hoặc exp: reject.
- Cache hit token expired: reject.
- Scope thiếu: protected route deny.
- Domain tenant/ownership sai: deny.
- DPoP/mTLS sender proof sai: reject nếu token profile áp dụng.

### 26.4. Status mapping phải test trên đúng Spring version

AS timeout có thể được xử lý bởi **authentication filter/AuthenticationEntryPoint**, không đi qua @ControllerAdvice. Muốn 503 cho validation unavailable, phải thiết kế/test end-to-end, không chỉ ném RuntimeException rồi mặc định Spring hiểu đúng.

### 26.5. Dữ liệu test

Dùng synthetic token hoặc AS staging quyền thấp; không đưa live tokens, Client secret hoặc nguyên Authorization header vào CI logs/support exports.

## 27. AS HTTP integration và chaos tests

### 27.1. Mỗi nhánh AS response cần fixture

| AS response | Điều phải kiểm |
|---|---|
| 200 active=true, aud/exp đúng | Cache validated positive entry |
| 200 active=false | Không tạo principal |
| 200 active=true nhưng aud sai | RS reject |
| 200 nhưng exp missing khi required | RS reject |
| 200 malformed JSON | Không tạo trusted cache entry |
| 401/403 RS introspection caller | Caller authentication/config error |
| 429 rate-limited | Bounded retry/AS quota, fail closed |
| 500 | Infrastructure failure, no positive cache |
| Timeout/connect reset | No principal fallback |
| TLS cert/hostname invalid | Không tin AS |
| Token revoked trong cache TTL | Stale window trong budget |
| Sender proof sai | Không bypass binding |

### 27.2. Chaos AS slow

Giả lập AS latency 50 ms tăng lên 2 giây, gửi burst requests cùng token. Kiểm actual AS calls giảm, nhưng đồng thời giám sát **Servlet threads đang chờ leader** để thấy hệ thống có cần admission control không.

### 27.3. Rolling cold-start

Restart RS replicas theo thứ tự; kiểm cross-replica misses, AS connection pool, caller quota và cache warm-up. Local single-flight không bảo đảm toàn cluster chỉ một AS call.

### 27.4. AS outage sau cache hit

Nếu entry còn **security TTL** có thể tái dùng theo policy; hết TTL thì không kéo dài tự động. Token mới chưa xác minh phải fail closed. Error metrics phân biệt AS unavailable và inactive token.

### 27.5. Redis failover

Nếu dùng distributed cache/lock, test Redis unavailable, failover, lost lease và fallback sang bounded direct introspection. Nếu cả Redis và AS không đủ để xác minh, **không cấp Authentication**.

### 27.6. Stale leader race

Cho leader A bị pause qua lease expiry, B lấy lease mới rồi A resume. Kiểm fencing/write ordering ngăn positive cũ overwrite state mới; chỉ TTL không bảo đảm an toàn.

## 28. Observability: đo stampede không làm lộ token

Mục tiêu không chỉ là tăng cache hit rate. Cần chứng minh **actual AS calls giảm** mà không làm mất khả năng thu hồi token hoặc cấp quyền sai.

### 28.1. Metrics đề xuất

| Metrics / event | Ý nghĩa |
|---|---|
| introspection_cache_hit_total | Requests dùng cached verified entries |
| introspection_cache_miss_total | Requests không có entry hợp lệ |
| introspection_loader_started_total | Số lần thực sự chạy cache loader |
| introspection_singleflight_join_total | Requests chờ chung một loader |
| introspection_loader_duration_ms | Độ trễ AS validation leader |
| introspection_inflight_keys | Số distinct keys đang loading |
| introspection_waiters | Số followers đang chờ |
| introspection_as_requests_total | Số HTTP calls tới AS |
| introspection_as_latency_ms | p50/p95/p99 AS latency |
| introspection_cache_evictions_total | Cache churn và capacity pressure |
| introspection_invalid_token_total | Token bị AS báo inactive |
| introspection_unavailable_total | AS timeout/5xx/TLS/caller auth errors |
| introspection_bulkhead_rejected_total | Unique-key overload được từ chối |
| introspection_expired_at_use_total | Entry bị reject ở use-time exp check |
| introspection_policy_version | Theo dõi rollout |
| introspection_revocation_lag_ms | Độ trễ quan sát sau revoke |

Tên là **metric design đề xuất**, không khẳng định Caffeine/Spring/Micrometer tự có sẵn mọi metric.

### 28.2. Đo single-flight savings

~~~text
coalescing_savings =
    same_key_miss_attempts - actual_loader_starts
~~~

Nếu có 1.000 đồng thời misses nhưng chỉ 50 leaders, khoảng 950 requests không tạo loader riêng. Phải định nghĩa rõ metric để không tính cache hits hoặc retries vào miss attempts sai.

### 28.3. Safe structured event

~~~json
{
  "event": "introspection_singleflight_join",
  "service": "orders-api",
  "trusted_as_id": "primary-as",
  "policy_version": "orders-v3",
  "request_id": "req-a792",
  "wait_ms": 18,
  "outcome": "verified"
}
~~~

Không log raw token, HMAC secret, full principal attributes, Authorization header, AS Client secret hoặc DPoP proof.

### 28.4. Cardinality phải hữu hạn

Không dùng raw token, token fingerprint, sub, arbitrary tenant header hoặc full introspection URL làm labels. Dùng trusted AS ID, policy version, route template và enum outcome.

### 28.5. Dấu hiệu stampede

- Cache misses tăng đúng nhịp TTL và giảm ngay sau fill.
- AS QPS tăng bất thường trong khi unique-token rate không tăng tương ứng.
- P99 RS/AS latency tăng quanh cache expiry.
- Cache evictions xảy ra ngay trước burst misses.
- Nhiều requests cùng key nhưng loader count lớn hơn dự kiến trong một process.
- Requests joined per leader cao, follower wait duration tăng.

Nếu phần lớn keys khác nhau, có thể là unique-token flood chứ không phải cùng-key stampede.

## 29. Capacity planning: request rate, misses và AS calls khác nhau

Ví dụ giả định:

~~~text
API requests/sec:                    3000
Requests needing token validation:   2700
Verified cache hit ratio:            90%
Miss attempts/sec:                   ~270
Actual AS calls/sec:                 <= miss attempts/sec
~~~

AS calls thực tế còn phụ thuộc single-flight joins, positive/negative caching, retries và error paths. Không áp hệ số tiết kiệm cố định cho mọi workload.

### 29.1. Little's Law cho actual AS loaders

Nếu actual AS calls **λ=80 calls/s** và mean latency **W=0,1s**:

\[
L \approx \lambda W = 8 \text{ in-flight calls}
\]

Khi AS chậm lên 0,8s và arrival rate không đổi, nhu cầu trung bình có thể khoảng 64 concurrent calls nếu không giới hạn. Bulkhead ngăn in-flight unlimited; single-flight giảm redundant same-key calls.

### 29.2. Cluster budget

~~~text
AS per-caller budget: 400 introspection calls/s
RS max replicas:       10
Initial average:      ~40 AS calls/s per replica
Headroom:              required for bursts/failover
~~~

Con số chỉ là điểm bắt đầu. Phải test p95/p99, burstiness, retries, replicas và quota thực AS.

### 29.3. Maximum cache size

Cache quá nhỏ → hot entries eviction và thường xuyên stampede. Cache quá lớn → heap/GC pressure hoặc lộ metadata trong heap dumps. Đo **cache entry weight**, churn và capacity; tránh tăng maximumSize vô hạn.

### 29.4. AS bottleneck vẫn cần sửa

RS caching không thay việc tối ưu AS persistence/index, TLS/session reuse, caller authentication, HA và network. Nếu introspection endpoint quá chậm, mọi cold miss vẫn bị ảnh hưởng.

### 29.5. Rollout policy version và HMAC secret

Đổi policy version hoặc HMAC secret làm cache keys đổi và tạo **cold wave**. Deploy theo từng nhóm, canary, quan sát AS QPS và có plan rollback; không dùng authorities theo policy cũ vượt freshness budget để tránh cold start.

## 30. DPoP/mTLS: cache token state không cache proof cho mọi request

Opaque access token có thể là sender-constrained, không phải Bearer thuần.

### 30.1. DPoP-bound access token

~~~http
Authorization: DPoP <DPOP_BOUND_ACCESS_TOKEN>
DPoP: <SIGNED_PROOF_JWT>
~~~

AS introspection có thể trả:

~~~json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["orders-api"],
  "cnf": {
    "jkt": "<JWK_THUMBPRINT>"
  }
}
~~~

Theo **RFC 9449**, RS cần xác minh DPoP proof signature, key thumbprint, htm, htu, ath, iat, jti/nonce và replay policy.

### 30.2. Cache hit không thể bỏ proof

Ngay cả khi token T có cached active=true, request mới **vẫn phải chứng minh key possession**. Nếu bỏ kiểm proof vì cache hit, sender constraint bị vô hiệu hóa.

### 30.3. mTLS-bound access token

Nếu AS trả **cnf.x5t#S256**, RS cần xác minh Client certificate trên kết nối tin cậy và so thumbprint. Cached principal không chứng minh certificate được trình trên request mới.

### 30.4. Cache key và sender context

AS token metadata có thể được coalesce theo token và trusted AS/resource/caller context, nhưng **sender proof của từng request** phải được xác minh riêng. Nếu introspection result phụ thuộc sender identity, key phải phân vùng theo trusted sender context hoặc không chia sẻ.

### 30.5. Không downgrade DPoP thành Bearer

Không coi DPoP-bound token là Bearer đơn giản vì introspection trả active=true. Spring opaque Bearer defaults không đồng nghĩa hỗ trợ đầy đủ DPoP proof theo RFC 9449.

## 31. Case study 1: một service token rất nóng

### 31.1. Bối cảnh

Một batch service có 100 workers cùng dùng **một opaque access token** của workload batch-order-sync. Mỗi worker gửi 10 requests/s tới orders-api.

~~~text
Workers:                   100
Requests/worker/s:          10
Total API requests/s:     1000
Shared token:                T
RS replicas:                 5
AS introspection latency:  150 ms
Positive cache TTL:          8 s
~~~

### 31.2. Nếu không có single-flight

Trong lúc cùng Token T cache miss, mỗi replica có thể nhận khoảng 200 requests/s. Ở AS latency 150 ms, nhiều duplicate calls cho Token T có thể tồn tại đồng thời.

### 31.3. Khi dùng Caffeine per replica

Mỗi replica có một Caffeine instance với Cache.get atomic loader; cùng một key trong một instance có **một pending load**. Nếu cả năm replicas cold miss đúng lúc, có thể vẫn có năm AS calls — **không bảo đảm đúng một trên cluster**.

### 31.4. Followers vẫn tiêu tài nguyên

AS QPS có thể giảm mạnh nhưng hàng trăm Servlet threads vẫn phải chờ pending loader. Cần request thread budgets, HTTP timeouts, backpressure, connection limits và đo p99 latency.

### 31.5. Nếu AS revoke Token T

Một cached active=true entry còn trong security TTL có thể tiếp tục được chấp nhận tới khi TTL hết; phải đo và phê duyệt revocation-lag budget. Không refresh TTL vô hạn vì token hot.

### 31.6. Bài học

Đây là **cùng-key stampede** đúng nghĩa: single-flight rất hữu ích nhưng không thay availability, sender proof, authorization hay revocation controls.

## 32. Case study 2: attacker dùng nhiều token giả khác nhau

### 32.1. Bối cảnh

Một attacker gửi nhiều request với token strings khác nhau:

~~~http
GET /orders/123 HTTP/1.1
Authorization: Bearer random-token-001

GET /orders/123 HTTP/1.1
Authorization: Bearer random-token-002
~~~

Với 50.000 tokens khác nhau, hệ thống có thể tạo 50.000 **cache keys độc lập**.

### 32.2. Vì sao single-flight không cứu được?

Mỗi key có tối đa một leader, nhưng không có followers cùng key để coalesce. Nếu không có Bulkhead/Rate Limiter, 50.000 loaders có thể làm AS hoặc RS quá tải.

### 32.3. Thiết kế phòng vệ

- Limit HTTP Authorization header size.
- Rate limits theo trusted Client/source/IP và chống spoofing.
- Per-AS Bulkhead giới hạn concurrent introspection calls.
- Timeouts + connection pools có giới hạn.
- AS-side caller quotas.
- Cache maximumSize/weight, admission policy.
- Cân nhắc negative caching rất ngắn và bounded **chỉ với active=false authoritative**.
- Không retry invalid token.
- Theo dõi distinct-key miss rate, AS QPS và rejection metrics.

### 32.4. Negative caching có giúp không?

Nếu attacker luôn dùng **token mới chưa từng xuất hiện**, negative cache gần như không giúp vì không có hits. Ngược lại nó có thể gây memory churn/DoS. Dùng negative cache khi đã chứng minh patterns có lặp và có bounds.

### 32.5. Bài học

**Single-flight = loại công việc trùng cùng key. Bulkhead/Rate Limiter = kiểm soát số công việc mới.** Hai cơ chế giải quyết các threat khác nhau.

## 33. Case study 3: Redis lease cũ ghi positive cache sau revocation

### 33.1. Kịch bản

~~~text
t0 Replica A lấy lease(T), gọi AS.
t1 AS trả active=true; A bị pause trước khi ghi cache.
t2 Lease A hết hạn.
t3 Replica B lấy lease mới, hỏi AS.
t4 AS đã revoke T; B nhận active=false.
t5 A resume, ghi active=true cũ vào Redis.
~~~

### 33.2. Nguyên nhân

Lease TTL hết không tự ngăn writer cũ tiếp tục ghi. Nếu shared cache không kiểm generation, **positive result cũ có thể xuất hiện sau một lần quan sát inactive mới**.

### 33.3. Cơ chế giảm rủi ro

- Generation/fencing token tăng đơn điệu.
- Atomic compare-write theo generation.
- Revocation barrier/invalidation event nếu có.
- TTL bounded và check exp tại lúc dùng.
- Kiểm lease ownership mà không xóa lease của owner khác.
- Chaos test tạm dừng leader qua lease timeout rồi cho resume.
- Giới hạn trust context theo issuer/audience/caller.

### 33.4. Giới hạn của fencing

Fencing chỉ chống **stale leader write ordering** trong cơ chế thiết kế đúng. Nếu AS trả active=true rồi token revoke ngay sau đó, result vẫn có thể stale trong cache TTL. Không hứa revocation tức thời nhờ distributed lock.

### 33.5. Bài học

Distributed coalescing có thể giảm AS calls trên toàn cluster, nhưng **một bug coordination hoặc cache freshness có thể thành authentication bypass**. Nếu chưa có yêu cầu hiệu năng đủ lớn, local single-flight thường dễ kiểm soát hơn.

## 34. Bảng các lỗi thiết kế thường gặp

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| getIfPresent rồi AS call rồi put | Nhiều threads cùng miss và gọi AS | Atomic loading/single-flight |
| Tạo cache mới mỗi HTTP request | Không coalesce, không có hit | Shared singleton/registry |
| Global mutex cho mọi token | Token A chặn token B | Coalesce per key |
| Cache key theo sub | Token ít scope mượn quyền token nhiều scope | Per-token fingerprint + context |
| Cache key = raw token | Credential leak qua Redis/metrics | HMAC-SHA256, secret riêng |
| Dùng SHA256 không khóa làm public token ID | Có thể bị correlate/guessed | HMAC + hạn chế log |
| Bỏ issuer/audience/caller khỏi key | Cross-resource verification reuse | Key context rõ |
| Bỏ policy version khỏi key | Authorities cũ sau deployment | Invalidate/version |
| Lowercase token trước hashing | Token collision/sai lookup | Giữ nguyên token value |
| Lưu active=true không có aud/exp | Thiếu policy, dễ cấp thừa quyền | Validated metadata/principal |
| Cache expiration trượt theo mỗi hit | Hot revoked token tồn tại quá lâu | Hard non-sliding TTL |
| TTL vượt exp | Token expired vẫn authenticated | TTL min bound + use-time check |
| TTL vượt revoke budget | Thu hồi chậm không được duyệt | Short max TTL/invalidation |
| Positive cache AS timeout | Chấp nhận token chưa xác minh | Fail closed |
| Negative-cache timeout như inactive | Từ chối token hợp lệ vì outage | Phân loại AS error |
| Cache failed loader như principal | Authentication bypass | Không cache errors như success |
| Followers chờ leader vô hạn | Thread exhaustion | Deadlines + bounded load |
| Mọi follower cancel leader | Hủy công việc chung của requests khác | Shared cancellation policy |
| Không dùng Bulkhead cho distinct tokens | Unique-token flood làm AS sập | Per-AS concurrency cap |
| Negative cache mọi random token | Memory churn/DoS | Bounded, justified negative caching |
| Positive cache không maximumSize | OOM/capacity leak | Weighted/size-bounded cache |
| Jitter cộng thêm TTL vượt safe cap | Kéo dài token validity | Negative jitter only |
| Refresh-ahead vô hạn jobs | Refresh stampede | Per-key in-flight + quotas |
| SWR sau hard security TTL | Chấp nhận revoked token | No serve past security deadline |
| Dùng Redis SET NX như toàn bộ protocol | Stale leader race | Owner check + fencing/write order |
| Redis down thì active=true fallback | Authentication bypass | Bounded direct verify or reject |
| Mọi replicas cùng restart | Cross-cluster cold wave | Rolling rollout/quota |
| DPoP token cache hit bỏ proof | Sender binding bypass | Verify proof every request |
| mTLS token không đối chiếu cert | Key binding bypass | Check certificate per connection/request |
| Chỉ dùng MockMvc opaqueToken() | Không test real introspector | Raw-header/filter tests |
| Log token hoặc principal nguyên vẹn | Credential/PII leakage | Safe structured telemetry |
| Không phân biệt AS 500 và active=false | Breaker/retry/client behavior sai | Error taxonomy |
| Tăng TTL khi AS bị chậm | Tăng revocation lag | Tối ưu AS/HA, không fail open |

### 34.1. Một lời khuyên để review code

Khi review caching introspection, hỏi ba câu độc lập:

1. **Key:** Hai request được phép chia sẻ entry này thật không?
2. **Freshness:** Tại thời điểm dùng, token và policy còn đủ bằng chứng hợp lệ không?
3. **Concurrency:** Khi 1.000 requests cùng miss, actual AS calls/threads/queues bị giới hạn thế nào?

Chỉ khi cả ba có câu trả lời rõ, cache mới an toàn và có hiệu quả.

## 35. Ma trận kiểm thử cache stampede và token security

| Kịch bản | Kết quả mong đợi |
|---|---|
| Một token miss ở một request | Gọi AS qua delegate một lần |
| 20 requests cùng token/context đồng thời | Một in-flight loader trong một cache instance |
| 20 requests dùng hai tokens khác nhau | Hai keys độc lập, không nhầm principals |
| Một token có 2 audiences khác nhau | Không chia sẻ verified entry sai audience |
| Một token qua hai introspection callers khác nhau | Cache keys tách theo caller context |
| Hai AS cùng chuỗi token | Không dùng chung result nếu trust domain khác |
| Đổi mapping policy version | Không dùng principal cũ nếu policy không tương thích |
| HMAC secret rotation | Tạo new cache key; không log raw token |
| Missing Authorization | Không lấy cached principal của request trước |
| Raw token khác casing | Không tự lower/upper-case token |
| Cache.get cùng key | Atomic loader không nhân bản AS calls |
| getIfPresent + put không đồng bộ | Stress test phát hiện duplicate calls |
| Fake delegate luôn active=true trong test | Không được deploy vào production |
| AS active=true và aud/exp đúng | Cache validated principal với bounded TTL |
| AS active=false | Không tạo positive cache entry |
| AS timeout | Không tạo positive cache entry |
| AS 500 | Không tạo principal fallback |
| AS trả malformed JSON | Không trusted cache entry |
| AS caller credential 401/403 | Không nhầm end-user token invalid |
| AS TLS verification fail | Không tin response |
| Wrong audience | Reject, không cache valid cho resource này |
| Missing exp khi RS require | Reject |
| exp=now | Reject |
| exp sau now nhưng gần safety margin | Có thể dùng hiện tại, không cache vượt safe window |
| Cache hit sau exp | Use-time check reject |
| Cache hit sau positive TTL | New verification required |
| Cache entry vừa expire nhiều requests | Same-key single-flight |
| Nhiều entries cùng TTL | Jitter giảm expiry wave |
| Jitter vượt safe TTL | Test phải fail |
| Sliding TTL làm hot token tồn tại quá lâu | Test phải fail |
| Refresh-ahead một hot key | Chỉ một in-flight refresh |
| Refresh-ahead AS active=false | Invalidate previous positive entry |
| Refresh-ahead AS timeout | Không extend hard security TTL |
| Cache hết TTL khi AS outage | Fail closed |
| Verified cache còn hạn khi AS outage | Có thể dùng theo policy, check exp |
| AS revocation trong TTL | Stale window nằm trong budget |
| Scope/role policy change | Versioned cache hoặc recheck policy |
| Token A cùng sub với Token B nhưng scope khác | Không mượn authorities |
| Token DPoP-bound và cache hit | Vẫn check DPoP proof mỗi request |
| DPoP proof sai/jti replay | Reject |
| mTLS-bound token sai cert | Reject |
| 10.000 unique random tokens | Bulkhead/rate limiter bảo vệ AS |
| Negative caching unique invalid strings | Không OOM/cache churn vô hạn |
| Negative cache AS unavailable | Không đánh dấu inactive |
| Leader AS call timeout | Followers không chờ vô hạn |
| Follower timeout | Không hủy leader nếu others vẫn cần |
| Leader lỗi thì retry wave | Bounded retry/backoff, không loop |
| Một replica hot-key miss | Một loader per key ở replica |
| Nhiều replicas cùng cold miss | AS calls trong quota cluster |
| Redis shared entry wrong audience | Reject |
| Redis lease hết trước AS call | Owner/fencing handling chính xác |
| Old leader write sau new leader | Reject stale positive overwrite |
| Redis unavailable | Bounded verification hoặc fail closed |
| AS unavailable + Redis unavailable | Không tạo principal giả |
| SecurityFilterChain dùng nhầm bean | Integration test phát hiện |
| MockMvc opaqueToken() helper | Chỉ coi là authorization test |
| MockMvc raw Authorization | Filter và caching introspector được gọi |
| WebFlux loader blocking trên event loop | Test/config review phát hiện |
| Metrics labels chứa token/fingerprint | Privacy/security test fail |
| Logs dump Authorization/principal | Security test fail |
| Cache maximumSize quá lớn | Memory/capacity test phát hiện |
| Rollout đồng loạt đổi policy version | Cold-wave load test/AS quota |
| AS khôi phục sau timeout | Verified fresh state và throughput hồi phục |

### 35.1. Ba cấp kiểm thử

~~~text
Unit tests:
  Caffeine atomic loader,
  HMAC cache keys,
  TTL/Clock boundaries,
  false positives and error propagation.

Spring integration:
  Bearer filter + raw Authorization header,
  custom OpaqueTokenIntrospector bean,
  scope/audience/exp/ownership authorization,
  HTTP exception mapping.

AS/infrastructure/chaos:
  HTTP introspection, TLS, caller auth,
  AS slow/timeout/revocation,
  Redis failover/lease fencing,
  multi-replica cold wave and unique-token flood.
~~~

### 35.2. Không bỏ qua concurrency assertions

Một test chỉ gọi token T hai lần tuần tự rồi thấy delegate calls=1 **không chứng minh chống stampede**. Phải tạo requests đồng thời khi loader đang chờ và assert actual number of AS calls.

### 35.3. Không dùng production secrets

Dùng synthetic tokens hoặc AS staging quyền thấp; không chép access token thật vào fixtures, screenshots, test logs hoặc issue trackers.

## 36. Checklist triển khai production

### 36.1. Token verification boundary

- [ ] OpaqueTokenIntrospector chuẩn thực sự xác minh token qua AS.
- [ ] Introspection caller credential và AS TLS endpoint được bảo vệ.
- [ ] AS active state và token class được xác minh.
- [ ] Resource audience/issuer/expiration được enforce theo AS–RS contract.
- [ ] Không cấp principal khi AS timeout hoặc token invalid.
- [ ] Scope và domain ownership vẫn được kiểm tại authorization layer.
- [ ] DPoP/mTLS sender proof còn được kiểm trên request mới.

### 36.2. Cache key và dữ liệu

- [ ] Cache key dựa trên **token fingerprint bằng HMAC** thay raw token.
- [ ] HMAC secret dùng nguồn an toàn và có kế hoạch rotation.
- [ ] Cache key phân vùng theo trusted AS/issuer.
- [ ] Cache key phân vùng theo introspection caller/resource audience.
- [ ] Mapping/token policy version được xét trong key/invalidation.
- [ ] Không dùng sub/client_id làm cache key đại diện token.
- [ ] Giữ token value nguyên dạng, không lowercase/decode đoán.
- [ ] Không dùng untrusted HTTP headers làm trusted cache partition.
- [ ] Principal attributes trong memory/cache được bảo vệ.
- [ ] Cache có maximumSize/weight và eviction policy rõ.

### 36.3. TTL, revocation và refresh

- [ ] Positive TTL bị chặn bởi exp, policy TTL và revocation budget.
- [ ] Không có sliding TTL vô hạn theo cache hits.
- [ ] Cache hits được kiểm exp tại thời điểm dùng.
- [ ] Missing required exp không được tự tạo giá trị.
- [ ] Jitter không kéo TTL vượt safe bound.
- [ ] AS timeout không bị negative-cache như inactive token.
- [ ] Không kéo dài stale positive entry sau hard security TTL.
- [ ] Refresh-ahead chỉ cho hot entries có giới hạn.
- [ ] Refresh dùng single-flight, không tạo background stampede.
- [ ] Revoke/role changes có invalidation hoặc freshness budget rõ.
- [ ] Cache policy rollout có versioning/canary.

### 36.4. Chống stampede/overload

- [ ] Atomic per-key cache loading hoặc single-flight được test thực.
- [ ] Dùng chung cache instance trên mỗi RS replica.
- [ ] Leader có AS HTTP connect/read/total timeout.
- [ ] Followers có deadline, không chờ vô hạn.
- [ ] Follower cancellation không tùy tiện hủy shared leader.
- [ ] Rate limits giới hạn traffic unique-token flood.
- [ ] Bulkhead giới hạn concurrent AS calls từ keys khác nhau.
- [ ] Circuit breaker không tính active=false như AS outage.
- [ ] Retry có total deadline, không retry invalid tokens.
- [ ] AS-side caller quota và cluster-wide concurrency budget được đo.
- [ ] Rolling deployment tránh synchronized cold-cache wave.
- [ ] Redis coordination nếu có được kiểm lease/fencing/races.
- [ ] Redis outage không làm system fail open.

### 36.5. Kiểm thử và vận hành

- [ ] Unit test 20 requests cùng key đồng thời chỉ một loader.
- [ ] Unit test hai tokens không chia sẻ principal.
- [ ] Test active=false, wrong audience, expired và missing metadata.
- [ ] Test TTL bằng fake ticker/Clock, không dựa vào sleep dài.
- [ ] Test MockMvc raw header gọi đúng caching introspector.
- [ ] Test AS HTTP stub 200/401/429/500/timeout/TLS.
- [ ] Load test cold start, synchronized expiry, multiple replicas.
- [ ] Stress test unique random tokens và memory limits.
- [ ] Chaos test revoke khi cache còn positive entry.
- [ ] Chaos test Redis lease stale leader/fencing.
- [ ] Monitoring cache hit, loader starts, joins, AS QPS, waiters.
- [ ] Logs/metrics không chứa raw token, RS secret hoặc principal dump.
- [ ] Có runbook giảm load/rollback khi AS bị stampede.
- [ ] Kiểm Javadoc Spring Security/Caffeine theo version dự án.

## 37. Câu hỏi và bài tập tự kiểm tra

### 37.1. Câu hỏi khái niệm

1. Cache stampede là gì và vì sao thường xuất hiện khi cache entry hết hạn?
2. Một cache miss đơn lẻ khác cùng-key cache stampede ra sao?
3. Cold start khác synchronized expiry wave như thế nào?
4. Tại sao same-token miss trên nhiều replicas vẫn có nhiều AS calls?
5. Single-flight là gì? Leader/follower trong cơ chế này làm gì?
6. Tại sao single-flight phải theo cache key chứ không khóa global?
7. Cache.get(key, loader) có lợi gì so với getIfPresent rồi put?
8. Một Caffeine cache instance có tạo distributed single-flight không?
9. Tại sao many-unique-token flood không được single-flight giải quyết?
10. Rate Limiter khác Bulkhead khi AS latency tăng ra sao?
11. Cache key cần những trusted-context dimensions nào?
12. Tại sao cache theo sub có thể gây privilege escalation?
13. Vì sao HMAC fingerprint an toàn hơn raw token key?
14. HMAC secret rotation tác động cold cache như thế nào?
15. RFC 7662 có yêu cầu AS luôn trả aud/exp không?
16. Caching principal và caching raw introspection metadata khác nhau thế nào?
17. Positive TTL có quan hệ thế nào với exp và revocation budget?
18. Vì sao now=exp phải bị từ chối theo expiration policy?
19. Vì sao sliding cache expiration có thể làm token revoke vẫn dùng lâu?
20. Negative-cache active=false khác negative-cache AS timeout thế nào?
21. TTL jitter có thể thay single-flight được không?
22. Refresh-ahead khác serve-stale-after-hard-expiry thế nào?
23. Vì sao follower deadline và cancellation cần thiết?
24. DPoP/mTLS proof có thể được cache như đã xác minh mãi không?
25. Redis SET NX PX có đủ bảo đảm không có stale writer không?
26. Fencing token giải quyết vấn đề gì và không giải quyết gì?
27. Khi AS active=false nhưng client liên tục retry, circuit breaker có nên mở vì đó là AS outage không?
28. Tại sao MockMvc opaqueToken() không chứng minh cache stampede được xử lý?
29. Cần những metrics nào để chứng minh actual AS calls giảm?
30. Nếu cache hit tăng nhưng stale-revoked-token acceptance tăng, có được coi tối ưu thành công không?

### 37.2. Bài tập tính concurrency

Một RS replica nhận 600 requests/s, trong đó 50% cần token verification. Cache hit ratio là 80%; AS latency trung bình 250 ms. Giả sử chưa có retries.

Hãy:

1. Ước lượng số miss attempts/s.
2. Tính concurrency theo Little’s Law nếu mọi miss thành AS call.
3. Giả sử 50% misses là concurrent duplicates của cùng hot keys và single-flight gộp chúng, thảo luận vì sao actual AS call rate có thể giảm nhưng không nhất thiết giảm đúng 50% trong mọi timeline.
4. Chọn một Bulkhead cap và giải thích cách test p95/p99 thay vì lấy kết quả trung bình làm default.
5. Nêu khả năng xảy ra khi AS latency tăng lên 2 giây.

**Gợi ý:** 600 × 50% × 20% = 60 miss attempts/s; nếu đều gọi AS thì average L≈60 × 0,25 = 15 concurrent calls.

### 37.3. Bài tập phát hiện authentication bypass

~~~java
OAuth2AuthenticatedPrincipal validate(String rawToken) {
    CachedPrincipal old = cache.getIfPresent(key(rawToken));
    if (old != null) {
        return old.principal();
    }

    try {
        return delegate.introspect(rawToken);
    } catch (Exception asUnavailable) {
        return mostRecentPrincipalForSameUser();
    }
}
~~~

Hãy tìm ít nhất bốn lỗi:

- getIfPresent/loader không atomic nên dễ stampede.
- Không kiểm exp/TTL/aud ở cache hit.
- Most recent principal theo user có thể thuộc **token khác scopes/audience**.
- AS timeout đã biến thành authenticated principal giả.
- Không lưu verified result hoặc cache policy/version rõ.
- Error taxonomy invalid token vs unavailable bị che.

**Cách sửa:** dùng atomic cache loading theo token/context, bounded verified TTL, use-time exp check, fail closed và không có fallback principal.

### 37.4. Bài tập distributed lock

Giả sử leader A lấy lease, sau đó pause. Lease hết hạn, leader B nhận active=false cho token đã revoke. A resume và ghi active=true cũ.

Hãy vẽ timeline, đề xuất generation/fencing + atomic compare-write, và chỉ ra vì sao ngay cả khi fencing đúng **revocation lag trong positive TTL** vẫn còn.

### 37.5. Bài tập thiết kế monitoring

Một system có AS QPS tăng cao. Viết ba giả thuyết và metrics kiểm chứng:

- Same-key stampede do synchronized TTL.
- Unique-token flood do attacker.
- Cache churn vì maximumSize quá nhỏ.

Đừng dùng raw token/subject làm labels. Có thể đo distinct-key counts theo aggregation hoặc privacy-preserving telemetry.

**Ghi nhớ:** **Cache stampede là nhiều requests đồng thời làm trùng công việc tái xác minh một cache key.** Với OAuth 2.0 opaque access token, stampede gây bùng nổ lời gọi **RS → AS introspection**, tăng API latency và làm cạn threads/connections. **Single-flight/Caffeine atomic loading** chỉ nên cho một leader trên mỗi token/context trong một instance; followers dùng chung kết quả đã được xác minh còn hạn. **Cache key phải an toàn và đủ ngữ cảnh**, TTL không vượt exp/revocation budget, lỗi AS không được coi token valid, và cached principal không thay domain authorization hoặc per-request DPoP/mTLS proof. Với nhiều unique tokens, dùng **Bulkhead/Rate Limiter/timeouts**; với nhiều replicas, cân nhắc cluster budget và chỉ dùng distributed coordination khi đã kiểm lease/fencing/freshness đầy đủ. Khi không còn bằng chứng xác thực hợp lệ, **fail closed**, không dùng principal dự phòng hay stale result quá security deadline.

## Tài liệu tham khảo chính thức

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): active và metadata response, caller authorization.
- [RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer credential và token security considerations.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): OAuth access token, Client/RS/AS.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): target resource/audience restriction.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender constraint và DPoP proof.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): certificate-bound access tokens.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth security recommendations.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): cấu hình introspection/principal.
- [Spring Security — OpaqueTokenIntrospector API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html): contract introspect(String).
- [Spring Security — SpringOpaqueTokenIntrospector API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/SpringOpaqueTokenIntrospector.html): standard HTTP introspection.
- [Spring Security — Spring MVC OAuth 2.0 Testing](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): fake opaqueToken test principal và giới hạn kiểm thử.
- [Spring Security — Reactive Opaque Token Resource Server](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/opaque-token.html): ReactiveOpaqueTokenIntrospector.
- [Caffeine Wiki — Population](https://github.com/ben-manes/caffeine/wiki/Population): atomic cache loading và cache.get.
- [Caffeine Wiki — Eviction](https://github.com/ben-manes/caffeine/wiki/Eviction): expiration và bounded cache policies.
- [Caffeine — Expiry Java API](https://www.javadoc.io/doc/com.github.ben-manes.caffeine/caffeine/latest/com.github.benmanes.caffeine/com/github/benmanes/caffeine/cache/Expiry.html): variable expiration per entry.
- [Redis — SET command](https://redis.io/docs/latest/commands/set/): NX/PX lease primitives.
- [Resilience4j — Bulkhead](https://resilience4j.readme.io/docs/bulkhead): bounded AS concurrency.
- [OWASP API Security Top 10 (2023)](https://owasp.org/API-Security/editions/2023/en/0x11-t10/): access-control risks.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): tránh log credentials.

**Lưu ý phiên bản:** Java/Spring Security/Caffeine/Redis APIs thay đổi theo BOM và runtime. Ví dụ trình bày kiến trúc và contract trên Spring Security hiện đại; khi triển khai cần kiểm Javadoc/versions cụ thể, xây AS–RS metadata contract, kiểm cache settings, timeout/error mapping và chạy concurrency + integration/chaos tests. Bài viết này chỉ hoàn tất STEP 4 về nội dung, không thay vòng Content QA chuyên môn STEP 6.
