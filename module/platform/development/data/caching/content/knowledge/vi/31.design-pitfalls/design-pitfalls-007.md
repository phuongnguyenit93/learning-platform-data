# Giữ lỗi tạm thời quá lâu bằng cache kết quả âm

> **Chương:** Lỗi thiết kế  
> **Module:** DATA_CACHING  
> **Chủ đề:** Giữ lỗi tạm thời quá lâu bằng cache kết quả âm

Cache giúp giảm độ trễ và tải nguồn dữ liệu, nhưng mỗi entry phải giữ đúng ngữ nghĩa, độ mới và giới hạn dung lượng. Bài này phân tích lỗi thiết kế khi ứng dụng biến một sự cố tạm thời thành kết quả âm (negative result), lưu nó quá lâu rồi tiếp tục trả lỗi dù nguồn đã phục hồi.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt NOT_FOUND có căn cứ với timeout, 503, connection pool exhaustion và circuit breaker OPEN.
2. Giải thích vì sao cache lỗi tạm thời trong TTL dài kéo dài outage sau khi source phục hồi.
3. Phân loại positive, confirmed negative, transient failure, authorization denial, rate limit và unknown.
4. Chọn negative TTL theo semantics và freshness contract.
5. Kết hợp retry/backoff, jitter, single-flight, circuit breaker và source budget.
6. Xử lý null, Optional.empty, 404, 429, 5xx và exception đúng trong Spring Cache.
7. Thiết kế key scope tránh trộn kết quả giữa tenant/user/locale.
8. Ngăn NOT_FOUND cũ được ghi vào cache sau khi entity đã tạo.
9. Đo negative hit, transient failure, stale negative và source fallback.
10. Kiểm thử outage recovery, concurrent requests và invalidation.

## 1. Cache kết quả âm là gì?

Cache kết quả âm lưu lại việc một lookup không trả về đối tượng hoặc không tạo ra kết quả dương. Ví dụ:

- Product ID p17 không tồn tại tại thời điểm truy vấn.
- Username không có trong directory.
- DNS resolver trả NXDOMAIN cho tên miền.
- Source xác nhận resource đã bị xóa.
- Một truy vấn hợp lệ không có bản ghi thỏa điều kiện.

Nó hữu ích khi cùng một key không tồn tại bị hỏi lặp lại. Nếu mỗi request đều truy vấn DB, client có thể tạo tải lớn chỉ bằng cách hỏi liên tục một ID không có thật.

```text
GET product:p17
  -> DB: NOT_FOUND
  -> cache negative result for 20 seconds

GET product:p17 (within 20s)
  -> negative cache HIT
  -> return 404 without DB query
```

Tuy nhiên, **không phải mọi lần lookup thất bại đều chứng minh đối tượng không tồn tại**. DB timeout, Redis lỗi, dependency trả 503 hoặc circuit breaker OPEN đều có nghĩa là ứng dụng chưa xác định được kết quả.

## 2. “Không có kết quả” khác “không thể xác định kết quả”

| Outcome | Ý nghĩa | Có thể negative-cache? |
| --- | --- | --- |
| CONFIRMED_NOT_FOUND | Source có thẩm quyền xác nhận resource không tồn tại | Có, TTL/scope phù hợp |
| CONFIRMED_DELETED | Source xác nhận đã xóa | Có thể, cần xử lý recreate/tombstone |
| EMPTY_RESULT | Truy vấn hợp lệ không có kết quả | Có thể, nếu query identity đầy đủ |
| DB_TIMEOUT | Không nhận kết quả trước deadline | Không |
| DB_CONNECTION_ERROR | Không kết nối được source | Không |
| HTTP_503 | Dependency tạm không phục vụ | Không |
| HTTP_429 | Bị rate limit | Không cache như NOT_FOUND |
| CIRCUIT_OPEN | Client ngăn gọi dependency | Không |
| AUTHZ_DENIED | Caller không có quyền | Chỉ qua policy riêng, key scope và TTL chặt |
| UNKNOWN | Không đủ bằng chứng kết luận | Không |

**NOT_FOUND là kết quả nghiệp vụ; timeout là trạng thái vận hành.** Gộp chúng vào null/false/empty làm mất thông tin cần thiết để retry, cảnh báo và phục hồi.

## 3. Failure mode: lỗi tạm thời bị biến thành NOT_FOUND

Một anti-pattern phổ biến:

```java
public Product findProduct(String id) {
    try {
        return repository.findById(id).orElse(null);
    } catch (DataAccessException ex) {
        log.warn("lookup failed", ex);
        return null; // Sai: timeout bị biến thành "không tồn tại"
    }
}
```

Rồi method được cache:

```java
@Cacheable(cacheNames = "products", key = "#id")
public Product findProduct(String id) {
    return service.findProduct(id);
}
```

Tùy provider và null-value configuration, null có thể được lưu. Khi đó:

1. DB tạm mất kết nối.
2. Method bắt exception và trả null.
3. Cache ghi negative entry.
4. DB phục hồi.
5. Request tiếp theo vẫn HIT null tới khi entry hết TTL.
6. Người dùng tiếp tục nhận 404 dù product đã tồn tại.

Nếu DB lỗi 20 giây nhưng negative TTL là 30 phút, ứng dụng tự kéo dài tác động thêm gần 30 phút.

**Không dùng null để biểu diễn cả NOT_FOUND lẫn source failure.** Hãy giữ exception hoặc trả một kiểu kết quả phân biệt rõ.

## 4. Vì sao negative TTL quá dài nguy hiểm?

Negative cache TTL dài có thể gây:

- **Recovery lag:** source đã phục hồi nhưng người dùng vẫn nhận kết quả âm cũ.
- **Create-after-miss:** entity vừa được tạo nhưng cache tiếp tục trả NOT_FOUND.
- **Replica lag:** read replica chưa thấy row; cache giữ absence cũ.
- **Permission drift:** denial cũ vẫn được trả sau khi quyền đã cấp.
- **DNS recovery delay:** tên miền vừa được tạo/sửa nhưng NXDOMAIN cũ còn hiệu lực.
- **Stale search results:** index cập nhật nhưng cache giữ kết quả rỗng.
- **Operational masking:** DB khỏe lại nhưng negative-hit ratio che khuất lỗi trước đó.
- **Retry burst at expiry:** nhiều negative entries hết TTL cùng lúc, requests quay lại source đồng loạt.

Negative caching giảm lookup trong trạng thái ổn định, nhưng TTL quá dài làm hệ thống phản ứng chậm với thay đổi thật.

## 5. Timeline: DB lỗi ngắn, 404 kéo dài

Giả sử DB timeout 45 giây, ứng dụng chuyển timeout thành null và cache null trong 15 phút, dù product p17 thực tế tồn tại.

```text
10:00:00  DB bắt đầu timeout.
10:00:02  GET p17 -> timeout -> null -> negative cache.
10:00:45  DB phục hồi.
10:01:00  GET p17 -> negative cache HIT -> 404.
10:05:00  GET p17 -> negative cache HIT -> 404.
10:14:59  GET p17 -> negative cache HIT -> 404.
10:15:02  Negative TTL hết.
10:15:03  GET p17 -> DB -> 200.
```

Người dùng bị ảnh hưởng gần 15 phút dù source chỉ gián đoạn 45 giây. Nếu hot key nhận 1.000 requests/s, negative entry sai còn làm 404 được phục vụ nhanh, khiến latency dashboard trông tốt trong lúc correctness hỏng.

## 6. Không cache lỗi tạm thời như kết quả nghiệp vụ

Quy tắc thiết kế:

- Cache **confirmed absence** nếu source đủ thẩm quyền.
- Cache **successful value** theo freshness/TTL policy.
- Không cache **transport/dependency failure** thành NOT_FOUND.
- Không cache timeout, 429, 5xx hoặc circuit-open bằng negative TTL của resource.
- Không chuyển exception thành null chỉ để tránh lỗi hiển thị.
- Khi cần giảm retry lúc dependency down, dùng circuit breaker, backoff, coalescing và bounded stale fallback có điều kiện.

Có thể có một state riêng để tạm giảm retry vào dependency đang lỗi, ví dụ breaker OPEN trong 5 giây. Nhưng đó là **failure suppression/backoff state**, không phải cache kết quả “resource không tồn tại”. Nó cần semantics, metrics và TTL riêng; không được trả 404 vì breaker đang OPEN.



## 7. Negative cache và read replica lag

Một truy vấn NOT_FOUND từ read replica chưa chắc là absence có thẩm quyền. Ví dụ:

```text
t0: Product p17 committed on primary.
t1: API reads replica before replication catches up.
t2: Replica returns no row.
t3: Application caches NOT_FOUND for 5 minutes.
t4: Replica catches up.
t5: Cache still returns NOT_FOUND.
```

Đây là lỗi biến **replication lag** thành negative result kéo dài.

Các lựa chọn:

- Đọc primary cho read-after-write hoặc critical lookups.
- Kiểm replica applied LSN/revision trước khi xem absence là authoritative.
- Gắn negative result với source epoch/revision phù hợp.
- Dùng negative TTL ngắn và invalidation theo durable CREATE event.
- Khi source chưa đủ freshness, trả retryable/temporarily unavailable thay vì NOT_FOUND.
- Không coi query chạy thành công về SQL là đủ; phải biết consistency của replica.

**NOT_FOUND chỉ có giá trị khi nguồn được hỏi đủ thẩm quyền cho câu hỏi đó.**

## 8. HTTP status và cache semantics

Không phải HTTP error status nào cũng nên được ứng dụng cache như negative resource:

- 404 có thể là absence, nhưng cũng có thể do route/version/authz mapping sai.
- 410 Gone có semantics resource đã biến mất; nếu resource có thể restore, vẫn cần invalidation.
- 429 Too Many Requests là throttling, không phải absence; tôn trọng `Retry-After`.
- 500/502/503/504 thường là server/gateway/dependency failure; không chuyển thành NOT_FOUND.
- 401/403 liên quan identity/authorization, có nguy cơ cache nhầm giữa principals.
- 204 No Content có thể là thành công không payload, khác NOT_FOUND.

Nếu dùng HTTP cache/CDN, đặt `Cache-Control` rõ ràng theo loại response; không dựa vào heuristic caching cho error response. Kiểm tra provider có cache status đó hay không, cache key variants, `Vary`, ETag và purge behavior. **Application negative cache và HTTP shared cache là hai tầng độc lập**: sửa Redis không tự xóa CDN 404.

## 9. Spring Cache: bẫy null và exception

`@Cacheable` có thể cache giá trị trả về theo semantics của Cache implementation; hỗ trợ null tùy provider/configuration. Một số provider không lưu null trực tiếp, Spring có thể dùng sentinel nếu cache cho phép null values.

Ví dụ nguy hiểm:

```java
@Cacheable(cacheNames = "products", key = "#id")
public Product find(String id) {
    try {
        return repository.findById(id).orElse(null);
    } catch (DataAccessException ex) {
        return null; // Exception bị biến thành null và có thể bị cache
    }
}
```

Một cách phân biệt đơn giản hơn:

```java
@Cacheable(
    cacheNames = "products",
    key = "#id",
    unless = "#result == null"
)
public Product find(String id) {
    return repository.findById(id).orElse(null);
}
```

`unless` ngăn lưu null theo điều kiện này, nhưng **không tự tạo negative cache có chủ đích**. Nó cũng không thay việc phân loại lỗi. Nếu method vẫn bắt timeout và trả null, người gọi vẫn nhận 404 sai dù null không được cache.

### Thiết kế rõ hơn

- Repository trả `Optional<Product>` chỉ cho absence đã xác nhận; exception source được propagate.
- Service quyết định HTTP 404/503 riêng.
- Nếu muốn negative-cache, dùng cache region/entry riêng với TTL riêng và `NotFound` marker.
- Cấu hình TTL theo cache name/provider hoặc custom cache resolver.
- Kiểm `CacheErrorHandler`: lỗi Redis cache không được bị chuyển thành NOT_FOUND.
- Test actual Spring proxy và provider, không chỉ unit-test method.

## 10. Phân biệt Optional.empty và lỗi nguồn

`Optional.empty()` thường biểu diễn “không có giá trị”. Nó không có chỗ lưu reason như timeout hay 503. Nếu repository bắt exception rồi trả `Optional.empty()`, tầng trên không thể biết đó là absence thật.

```java
public Optional<Product> findById(String id) {
    try {
        return dao.findById(id);
    } catch (DataAccessException ex) {
        return Optional.empty(); // Sai semantics
    }
}
```

Giữ exception hoặc dùng result type phân biệt. **Không biến lỗi vận hành thành Optional.empty chỉ để code caller gọn hơn.**

## 11. Negative TTL riêng cho Caffeine và Redis

Caffeine L1 và Redis L2 có cơ chế expiry riêng:

- Caffeine có thể dùng `expireAfterWrite`, `expireAfterAccess` hoặc `Expiry` theo entry.
- Redis thường dùng TTL/PTTL per key hoặc cấu hình qua cache manager/provider.
- Spring Cache abstraction không tự quy định một TTL duy nhất cho mọi provider.
- Null-value marker và negative marker có thể được serialize khác nhau.
- L1 có thể sống lâu hơn L2 nếu TTL không đồng bộ.
- Một negative HIT ở L1 có thể che invalidation trễ từ Redis.

Nên định nghĩa **negative TTL contract** cho từng region, sau đó cấu hình provider-specific và test thực tế. Không giả định TTL trong annotation hoặc YAML tự áp dụng đồng nhất cho mọi cache tier.



## 12. Phân loại outcome bằng kiểu dữ liệu rõ ràng

Ví dụ Java:

```java
public sealed interface LookupResult
        permits Found, NotFound, TemporarilyUnavailable {}

public record Found(Product product) implements LookupResult {}

public record NotFound(String reasonCode) implements LookupResult {}

public record TemporarilyUnavailable(
    String dependency,
    String reasonCode,
    Duration retryAfter
) implements LookupResult {}
```

Repository/service chỉ tạo `NotFound` khi source thực sự xác nhận absence. Timeout phải được giữ thành `TemporarilyUnavailable` hoặc exception có kiểu.

Caller xử lý tường minh:

```java
if (result instanceof Found found) {
    return ResponseEntity.ok(found.product());
}
if (result instanceof NotFound) {
    return ResponseEntity.notFound().build();
}
if (result instanceof TemporarilyUnavailable) {
    return ResponseEntity.status(503).build();
}
throw new IllegalStateException("Unhandled lookup outcome");
```

Ví dụ dùng Java 17; các record/sealed types cần compiler/runtime phù hợp. Với codebase cũ hơn có thể dùng class hierarchy hoặc enum + payload. Điều quan trọng là **không nhập nhằng outcome**.

## 13. Biểu diễn negative result có chủ đích

Khi source xác nhận không tồn tại, có thể lưu một envelope riêng:

```java
public record NegativeEntry(
    String outcome,
    String sourceRevision,
    Instant confirmedAt,
    Instant validUntil
) {}
```

Ví dụ:

```json
{
  "outcome": "NOT_FOUND",
  "sourceRevision": "catalog-epoch-81",
  "confirmedAt": "2026-12-05T04:00:00Z",
  "validUntil": "2026-12-05T04:00:20Z"
}
```

Reader cần kiểm outcome, region/key/tenant/entity, hard expiry, generation/source revision và business contract. Metadata trong cache không thay source-of-truth hoặc authorization check.

## 14. Taxonomy vận hành cho lookup

Một ứng dụng có thể chuẩn hóa outcomes:

```text
POSITIVE_HIT
NEGATIVE_HIT_CONFIRMED
CACHE_MISS
CACHE_ENTRY_EXPIRED
SOURCE_NOT_FOUND_CONFIRMED
SOURCE_TIMEOUT
SOURCE_UNAVAILABLE
SOURCE_RATE_LIMITED
CIRCUIT_OPEN
SOURCE_RESPONSE_INVALID
AUTHZ_DENIED
AUTHZ_UNKNOWN
STALE_REJECTED
FALLBACK_DENIED_BY_BUDGET
```

| Outcome | Cache write | Hướng xử lý |
| --- | --- | --- |
| SOURCE_NOT_FOUND_CONFIRMED | Có thể negative TTL | 404/empty theo contract |
| SOURCE_TIMEOUT | Không ghi negative | Retry có budget hoặc 503 |
| SOURCE_UNAVAILABLE | Không ghi negative | Breaker/backoff |
| SOURCE_RATE_LIMITED | Không ghi NOT_FOUND | Tôn trọng `Retry-After` |
| CIRCUIT_OPEN | Không ghi NOT_FOUND | Fail-fast/fallback an toàn |
| SOURCE_RESPONSE_INVALID | Không ghi | Alert/repair/5xx |
| AUTHZ_DENIED | Policy-specific cache riêng | Không rò existence |
| AUTHZ_UNKNOWN | Không cache ALLOW/DENY tùy tiện | Fail closed khi cần |
| STALE_REJECTED | Không dùng value cũ | Reload nếu có budget |

Tên enum/metric có thể khác nhưng semantics phải nhất quán. Đừng dùng một `null` để đại diện toàn bộ bảng.

## 15. TTL của negative cache phải theo loại dữ liệu

| Loại lookup | Ví dụ | Chính sách gợi ý |
| --- | --- | --- |
| Public immutable identifier | ID không thể tạo lại | TTL có thể dài hơn |
| Product/catalog | Có thể được tạo/publish | TTL ngắn, invalidate khi CREATE |
| Username/directory | Account có thể provision | TTL ngắn-vừa, scope rõ |
| Search empty result | Query/index có thể đổi | TTL ngắn, gắn index generation |
| DNS NXDOMAIN | Tên miền có thể xuất hiện | Theo negative TTL có thẩm quyền |
| Permission denial | Quyền có thể thay đổi | Freshness/revocation contract chặt |
| Rate limit | Retry-After thay đổi | Không cache như absence |
| Dependency unavailable | DB/Redis/HTTP outage | Breaker/backoff riêng |
| Validation error | Request không hợp lệ | Có thể cache metadata nếu key đầy đủ, không phải resource absence |

TTL phản ánh **khả năng thay đổi của sự thật** và mức chấp nhận stale. Một resource “không tồn tại” có thể xuất hiện ngay sau CREATE; TTL 1 giờ có thể không phù hợp dù source khỏe.

## 16. Chọn TTL từ freshness contract

Hãy hỏi:

- Source có thể thay đổi khi nào?
- CREATE/RESTORE event có invalidation đáng tin không?
- Request sau khi tạo có yêu cầu read-your-writes không?
- Replica lag tối đa bao lâu?
- Bao lâu negative entry phải tự hết hạn kể cả event bị mất?
- Người dùng có thể chấp nhận absence cũ thêm bao nhiêu giây?
- Source có chịu được miss rate khi TTL ngắn không?

Nếu hợp đồng yêu cầu resource mới được nhìn thấy trong 10 giây, negative TTL không thể là 10 phút trừ khi có đường invalidation đồng bộ, bền vững và đã được kiểm chứng.

### Hard maximum age

Ngay cả khi dùng sliding expiration hoặc refresh-on-access, negative entry cần **hard maximum age**. Không để request liên tục gia hạn một absence đã cũ vô hạn.

```text
soft refresh after: 5 seconds
hard expiry:        20 seconds
maximum negative age: 20 seconds from confirmation
```

Các số chỉ minh họa, không phải giá trị mặc định.

## 17. TTL ngắn không thay thế invalidation

Negative TTL 10 giây giảm recovery lag, nhưng request ngay sau CREATE vẫn có thể nhận 404 trong tối đa 10 giây nếu không có invalidation.

Khi CREATE/RESTORE:

1. Source commit thành công.
2. Publish durable invalidation event.
3. Xóa negative cache đúng key/variants.
4. Tăng entity revision/generation nếu có.
5. Đảm bảo Caffeine L1 và Redis L2 nhận event hoặc read path reject generation cũ.
6. Nếu CDN cache 404, purge/revalidate HTTP representation theo policy.
7. Probe read-after-create bằng source revision mới.

**TTL là safety net; event invalidation là đường cập nhật nhanh.** Cả hai phải được kiểm thử vì event có thể trễ hoặc mất.



## 18. Key của negative cache phải chứa đủ ngữ cảnh

Negative result chỉ đúng với truy vấn đã tạo ra nó. Nếu key thiếu dimension quan trọng, kết quả âm có thể áp dụng nhầm sang request khác.

Ví dụ key quá rộng:

```text
not-found:product:p17
```

Nhưng source query thực tế phụ thuộc tenant, locale và catalog generation. Một tenant không có p17 không chứng minh tenant khác cũng không có p17.

Key logical có thể là:

```text
cache:negative:catalog:tenant=t42:locale=vi:product=p17:generation=81
```

Kiểm tra:

- Tenant/organization scope.
- Resource type và ID.
- Locale, currency, API version hoặc query filters nếu ảnh hưởng kết quả.
- Authorization subject/scope nếu kết quả thực sự phụ thuộc caller.
- Source/index generation.
- Environment và service namespace.
- Canonicalization, escaping và collision.

Không đưa raw email, token hoặc PII vào key nếu không cần; dùng opaque identifiers và codec chuẩn. **Negative cache key thiếu scope có thể làm lộ existence hoặc che mất resource hợp lệ.**

## 19. Không cache authorization denial chung với NOT_FOUND

Một API có thể cố ý trả 404 thay cho 403 để không tiết lộ resource có tồn tại. Điều đó không có nghĩa mọi 404 đều là NOT_FOUND có thể cache dài.

Ví dụ:

- User A không được xem p17.
- User B có quyền xem p17.
- Một shared cache key chỉ chứa product ID lưu 404 từ A.
- User B nhận negative HIT dù được phép.

Hoặc key cache denial không có principal/role revision khiến một user bị từ chối mãi sau khi quyền được cấp.

Cách thiết kế:

1. Tách lookup existence khỏi authorization decision khi business/security model cho phép.
2. Luôn áp dụng authorization hiện hành trước khi trả private cached projection.
3. Nếu cache decision, scope key theo principal/role/policy generation đúng contract.
4. TTL của permission denial phải phù hợp revocation/grant latency.
5. Khi policy thay đổi, invalidation hoặc generation switch.
6. Khi authorization dependency UNKNOWN, không biến thành NOT_FOUND hoặc stale ALLOW.
7. Test cross-user, cross-tenant và permission grant/revoke.

**Cache denial là một bài toán policy cache riêng**, không phải cách tận dụng negative cache của entity.

## 20. TTL jitter và retry backoff là hai cơ chế khác nhau

TTL jitter phân tán thời điểm expiry của nhiều entries để tránh avalanche. Retry backoff điều chỉnh thời gian thử lại sau lỗi dependency. Chúng không thay thế nhau.

Ví dụ negative TTL cơ sở 20 giây có jitter ±20%:

```text
effective TTL = base TTL * random(0.8, 1.2)
range = 16..24 seconds
```

Jitter giúp nhiều negative entries không hết hạn cùng thời điểm. Nhưng **không nên cộng jitter làm vượt hard freshness bound**. Nếu contract yêu cầu tối đa 20 giây, effective TTL phải luôn ≤20 giây.

Retry sau 503 có thể dùng exponential backoff + jitter:

```text
retry delay = min(cap, base * 2^attempt) + bounded jitter
```

Không ghi response 503 thành negative product entry để “chờ retry delay”. Lịch retry là trạng thái điều phối dependency, không phải sự thật resource absence.

## 21. Negative TTL dài có thể che lỗi và tạo burst khi hết hạn

Giả sử 100.000 invalid IDs bị hỏi trong lúc DB timeout. Nếu tất cả được cache âm 30 phút:

- Trong 30 phút, dashboard source QPS giảm và API trả 404 nhanh.
- DB phục hồi nhưng cache không tự được kiểm tra lại.
- Hết 30 phút, nhiều entries cùng expire.
- Bot/client tiếp tục request các IDs đó.
- DB nhận burst lớn cùng lúc.

Do đó negative TTL có hai mặt: giảm repeated source reads khi absence là thật, nhưng có thể **trì hoãn nhận biết phục hồi và đồng bộ hóa lần lookup tiếp theo**.

Guard:

- TTL jitter trong hard bound.
- Bounded source QPS và concurrency.
- Request coalescing cho cùng key.
- Admission control/load shedding.
- Metrics negative expiry/source retry.
- Không gia hạn negative TTL khi request chỉ đọc lại entry.
- Rate-limit abusive random-ID traffic ở edge/API.

## 22. Single-flight cho cùng một key

Khi negative entry hết TTL, 1.000 concurrent requests cho p17 có thể cùng gọi DB. Single-flight/coalescing cho phép chỉ một loader thực hiện, các request còn lại đợi chung kết quả trong một khoảng giới hạn.

```text
1000 requests for key K
       |
       v
  per-key single-flight
       |
       +--> one authoritative source lookup
       |
       +--> share confirmed result with waiters
```

Cần kiểm:

- Coalescing theo canonical full key, gồm tenant/scope.
- Waiter timeout/deadline không kéo dài loader vô hạn.
- Loader exception được truyền là transient failure, không chuyển thành NOT_FOUND.
- Không cache timeout khi một waiter hết deadline.
- Giới hạn số in-flight keys để tránh memory exhaustion.
- Cancel một waiter không hủy loader nếu còn waiter khác.
- Distributed single-flight cần coordination cẩn thận; local lock không bảo vệ toàn fleet.

Single-flight giảm duplicate loads, nhưng không thay global source budget khi nhiều keys khác nhau cùng miss.

## 23. Circuit breaker không được giả làm negative cache

Circuit breaker OPEN thường ngăn gửi request đến dependency vì lỗi liên tiếp. Nó không có bằng chứng resource vắng mặt.

Sai:

```java
if (redisBreaker.isOpen()) {
    return Optional.empty(); // Bị hiểu thành NOT_FOUND
}
```

Đúng hơn là trả outcome tạm thời riêng hoặc kích hoạt fallback có giới hạn:

```java
if (redisBreaker.isOpen()) {
    throw new CacheDependencyUnavailableException("redis");
}
```

Sau đó service có thể:
- Dùng Caffeine L1 nếu value còn hợp lệ.
- Đọc source trong budget nếu Redis chỉ là cache dependency và DB khỏe.
- Dùng bounded stale-if-error nếu data class cho phép.
- Trả 503/controlled failure nếu không có đường an toàn.

Breaker state có thời gian OPEN/HALF_OPEN do breaker policy quản lý. Không ghi `NOT_FOUND` cho key để thay cho breaker. Khi breaker phục hồi, request mới phải có cơ hội thử lại dependency theo half-open policy.

## 24. Stale-if-error chỉ phù hợp cho dữ liệu được phép stale

Một số public data có thể dùng stale-if-error: khi source tạm lỗi, phục vụ cached positive value cũ trong một giới hạn đã duyệt. Điều này khác với cache một negative result được tạo từ lỗi.

| Dữ liệu | Stale-if-error |
| --- | --- |
| Public product description | Có thể trong freshness window |
| Public image metadata | Có thể nếu không ảnh hưởng quyền |
| Display price | Tùy hợp đồng; không dùng stale để chốt thanh toán |
| Inventory/availability | Cần giới hạn chặt, tránh oversell |
| Permission/authorization | Không dùng stale ALLOW nếu revoke cần tức thì |
| Private profile | Chỉ khi authorization vẫn được xác minh |
| Billing/financial state | Theo correctness contract nghiêm ngặt |

Stale fallback phải có source revision/age, hard max age, metrics và explicit business policy. **Không phục vụ stale NOT_FOUND hoặc stale DENY/ALLOW mặc định để giảm lỗi.**

## 25. Negative cache và HTTP/CDN error caching

Application cache và HTTP cache có thể giữ lỗi ở hai nơi:

```text
Client -> CDN -> Spring API -> Redis/Caffeine -> DB
          404 HIT?              NOT_FOUND HIT?
```

Nếu Spring trả 404 với cache headers cho phép shared caching, CDN có thể lưu 404 độc lập. Khi product được tạo:

- Invalidate application negative key.
- Purge/revalidate CDN URL/tag.
- Kiểm `Cache-Control`, `s-maxage`, `Vary`, ETag và stale directives.
- Kiểm browser/private cache max-age nếu client lưu response.
- Probe edge và origin riêng.

Với error responses, đặt cache directives rõ ràng. Không mặc định mọi 404 phải `no-store`, cũng không mặc định 404 nào cũng nên cache; semantics endpoint và khả năng CREATE/RESTORE quyết định. Đặc biệt không cache 429/503 như absence.

## 26. Redis: lưu negative marker với TTL per key

Một Redis negative entry nên có type/format phân biệt, TTL rõ ràng và không dùng cùng giá trị sentinel mơ hồ với lỗi source.

Ví dụ command khái niệm:

```text
SET cache:negative:catalog:t42:p17 <encoded-NOT_FOUND> PX 20000
```

Cần lưu ý:

- `PX` dùng millisecond TTL; verify đơn vị ở client wrapper.
- Không `SET` negative marker khi source timeout/exception.
- Không `PERSIST` negative key vô tình làm mất expiry.
- `PTTL` là metadata expiry của key, không phải source freshness proof.
- Khi CREATE/RESTORE, invalidate đúng key/generation.
- Nếu value bị deserialize lỗi, không map thành NOT_FOUND.
- Có key prefix riêng để quan sát và dọn đúng region.
- Redis eviction có thể xóa negative entry sớm; đây là MISS, không phải absence mới.
- Cluster/replica lag có thể làm invalidation propagation chưa đồng bộ.

Redis TTL là giới hạn sống của entry, không bảo đảm event invalidation và source revision đúng.

## 27. Caffeine: local negative entry và đồng bộ giữa pods

Caffeine L1 thường giữ negative marker trong JVM. Khi một product được tạo:

- Pod A nhận invalidation và xóa marker.
- Pod B không nhận event do consumer offline.
- Pod B tiếp tục trả NOT_FOUND cho đến TTL.
- Redis L2 đã đúng nhưng L1 negative entry che Redis.

Vì vậy:

- Dùng durable event/replay hoặc generation/version guard cho L1.
- Negative TTL L1 có thể ngắn hơn L2 nếu freshness contract yêu cầu.
- Không dùng `expireAfterAccess` để gia hạn absence vô hạn.
- Local cache stats phải phân biệt negative HIT với positive HIT.
- Restart pod có thể xóa L1, gây source refill; cần budget.
- Invalidation event chỉ được coi là applied khi consumer thực sự xử lý, không phải chỉ publish.

**L1 process-local nên không thể dựa vào xóa một pod để tuyên bố mọi pod đã hết negative cache.**

## 28. Spring Cache: thiết kế cache region riêng cho negative entries

Một số ứng dụng đặt positive và negative values trong cùng region. Điều đó có thể làm TTL, serializer và metrics khó phân biệt.

Có thể tách region logic:

- `product-positive`: payload ProductSummary, TTL theo freshness.
- `product-negative`: typed NOT_FOUND marker, TTL ngắn hơn.
- `product-failure`: không phải resource cache; nếu dùng để suppress retries, phải là breaker/backoff state riêng và không trả 404.

Cần kiểm:

- `CacheResolver` chọn đúng region.
- Negative region không chứa positive DTO.
- `CacheManager` cấu hình TTL khác nhau cho mỗi region.
- Serializer chỉ cho phép marker/schema mong đợi.
- `@CacheEvict` sau CREATE xóa cả negative key lẫn variants.
- `unless`/`condition` không vô tình cache null từ exception.
- `CacheErrorHandler` phân biệt cache store failure với source NOT_FOUND.

Không phải lúc nào cũng cần hai physical regions; có thể dùng một region với typed envelope và per-entry expiry. Chọn thiết kế dễ enforce semantics nhất.

## 29. Invalidation race: NOT_FOUND cũ được ghi sau CREATE

Một race khó thấy:

```mermaid
sequenceDiagram
    participant A as Request A
    participant DB as Source DB
    participant W as Create flow
    participant C as Negative cache
    A->>DB: Lookup p17
    Note over DB: Snapshot says NOT_FOUND
    DB-->>A: NOT_FOUND
    W->>DB: INSERT p17, commit rev82
    W->>C: Invalidate negative key
    A->>C: SET NOT_FOUND (late)
    Note over C: Old negative resurrected
```

Dù CREATE flow đã invalidate đúng key, loader cũ có thể ghi negative sau invalidation.

Biện pháp:

- Source revision/generation fencing khi publish.
- Conditional cache put chỉ nếu generation vẫn hiện hành.
- Negative marker chứa source epoch và confirmation time.
- Read path reject negative entry nếu generation thấp hơn floor.
- Transactional outbox để event không mất, nhưng outbox một mình không ngăn late writer.
- Single-flight/coordination giúp giảm race nhưng không thay fencing.
- Test deterministic race bằng latch/barrier thay `Thread.sleep`.

**DEL sau khi create không đủ nếu old lookup vẫn có thể SET negative sau đó.**

## 30. Xử lý DELETE và RESTORE khác CREATE

Negative result có thể là tombstone cho entity đã xóa. Nếu entity có thể restore cùng ID:

- DELETE tạo tombstone/revision rõ.
- RESTORE tăng generation/incarnation.
- Negative entry gắn generation cũ không được áp vào generation mới.
- Source revision phải monotonic hoặc có incarnation để không so nhầm revision reset.
- Caffeine, Redis, search index và CDN phải invalidated theo dependency.
- Nếu read replica chưa thấy RESTORE, không cache NOT_FOUND mới.

Đừng dùng một negative TTL dài để thay tombstone chính thức khi hệ thống cần biết trạng thái xóa/restore chính xác.



## 31. Metrics: phân biệt negative HIT với transient failure

Nếu dashboard chỉ có các counters cache hit và cache miss, team khó biết negative entries có đang che source failure hay không.

Metric logical nên có:

```text
cache_lookup_total{
  service, region, outcome
}

cache_negative_entry_write_total{
  service, region, reason
}

cache_negative_hit_total{
  service, region, reason
}

cache_negative_age_seconds{
  service, region
}

cache_transient_failure_total{
  service, dependency, reason
}

cache_source_fallback_total{
  service, region, reason, outcome
}

cache_negative_stale_rejected_total{
  service, region
}
```

`reason` phải là enum cardinality thấp như `confirmed_not_found`, `confirmed_deleted`; không dùng exception message hoặc raw resource ID.

### Những tỷ lệ cần quan sát

- Negative HIT / eligible lookups.
- Confirmed NOT_FOUND / source lookups.
- Transient source failure / source attempts.
- Decode failure / cache reads.
- Source fallback denied / desired fallback.
- Negative entry age distribution.
- Time từ source recovery đến first successful positive response.
- CREATE/RESTORE event đến khi negative marker biến mất ở L1/L2/CDN.

**Negative HIT cao không nhất thiết xấu** nếu resource thật sự không tồn tại. Cần so với source confirmation, CREATE rate, stale-negative probes và business traffic.

## 32. SLI và alert: phát hiện người dùng bị giữ ở trạng thái âm cũ

Một SLI có thể đo read-after-create:

> Sau khi source commit CREATE/RESTORE, tỷ lệ read requests qua các route đại diện nhìn thấy entity mới trong vòng 5 giây đạt 99,9%.

Metrics gợi ý:

- `entity_create_to_visible_seconds`.
- `negative_hit_after_create_total`.
- `negative_generation_mismatch_total`.
- `source_not_found_confirmed_total`.
- `negative_cache_hit_total`.
- `api_404_after_create_probe_total`.

Không nên page chỉ vì negative hit ratio tăng; đó có thể là traffic hỏi IDs không tồn tại. Alert có ý nghĩa hơn khi:

- Synthetic probe xác nhận entity đã commit nhưng response vẫn NOT_FOUND.
- Negative HIT xảy ra sau source revision/generation mới.
- CREATE/RESTORE event lag vượt freshness SLO.
- API 404 tăng ở route có business traffic hợp lệ.
- Source failure được chuyển thành negative result.
- Negative TTL/age vượt hard bound.

Với authorization, dùng security/correctness alert riêng; không đợi availability error budget burn.

## 33. Logging và tracing để tìm nguyên nhân

Một trace hữu ích:

```text
GET /products/p17
  cache.l1.lookup outcome=NEGATIVE_HIT
  cache.l1.entry_age=612s
  cache.l1.source_revision=81
  current_generation=82
  result=STALE_REJECTED
  source.lookup outcome=FOUND revision=82
```

Attributes nên là enum/metadata an toàn:

- cache tier, region, outcome, schema version.
- negative reason code và TTL bucket.
- source dependency/retry class.
- source revision/generation mismatch (opaque/low cardinality).
- request route template, caller cohort nếu được phép.
- fallback permitted/denied và correlation ID.

Không log raw email, token, full cache value hoặc PII. Không đưa product/user IDs và exception messages vào Prometheus labels; dùng trace/log với quyền truy cập và retention phù hợp.

## 34. Test unit: outcome classification

Unit test cần chứng minh:

1. Source trả Optional.empty/confirmed absence → NotFound.
2. Source timeout → exception/TemporarilyUnavailable.
3. Connection pool exhausted → transient failure, không negative write.
4. HTTP 503 → transient failure.
5. HTTP 429 → rate-limited, giữ Retry-After nếu có.
6. Circuit OPEN → dependency unavailable.
7. Source trả malformed payload → invalid source response, không NOT_FOUND.
8. Authorization denied → policy outcome riêng.
9. Authorization service unavailable → AUTHZ_UNKNOWN/fail-closed theo contract.
10. Query hợp lệ trả empty list → empty-result semantics đúng query key.

Một test chỉ assert `find()` trả null sau timeout là **đang khóa chặt bug**, không phải xác minh correctness.

## 35. Test negative TTL bằng clock giả

Tránh `Thread.sleep(10000)` trong unit tests. Dùng ticker/clock controllable của cache provider hoặc abstraction thời gian của ứng dụng.

Ví dụ pseudocode:

```java
FakeClock clock = new FakeClock();
NegativeCache cache = new NegativeCache(clock, Duration.ofSeconds(20));

cache.putConfirmedNotFound(key, sourceRevision);
assertEquals(NOT_FOUND, cache.get(key).outcome());

clock.advance(Duration.ofSeconds(19));
assertTrue(cache.contains(key));

clock.advance(Duration.ofSeconds(2));
assertFalse(cache.contains(key));
```

Test thêm:

- Negative age không được gia hạn bởi read access.
- Hard max age giữ đúng giới hạn khi refresh.
- Jitter không vượt freshness bound.
- TTL zero/negative được reject hoặc xử lý rõ.
- Clock skew không làm entry sống vô hạn.
- Expiry chính xác ở boundary.
- Eviction sớm trả MISS chứ không tạo NOT_FOUND mới.

## 36. Test integration Caffeine/Redis/Spring Cache

Một bộ integration tests nên kiểm:

- Caffeine L1 negative marker TTL và invalidation.
- Redis L2 raw bytes, TTL/PTTL và serializer.
- Spring `CacheManager` thực tế có cache null hay không.
- `@Cacheable` proxy và `unless` behavior.
- `@CacheEvict` sau CREATE/RESTORE xóa negative marker.
- Redis timeout không bị `CacheErrorHandler` biến thành NOT_FOUND.
- Negative marker V1 được V2 reader xử lý đúng.
- Caffeine pod offline không giữ negative entry quá hard bound.
- Redis key bị eviction là MISS, không phải confirmed absence.
- CDN cache 404 được purge/revalidate độc lập.

Dùng Testcontainers hoặc Redis test instance cô lập theo môi trường CI. Không chạy integration tests trên Redis production/shared.

## 37. Test outage recovery và concurrent traffic

Kịch bản:

```text
1. DB healthy; p17 exists.
2. Inject DB timeout for 30 seconds.
3. Send repeated GET p17 requests.
4. Recover DB.
5. Send GET p17 immediately.
6. Assert success is visible within freshness bound.
7. Assert no negative entry was created from timeout.
8. Assert source QPS stayed within test budget.
```

Biến thể:

- Redis down nhưng Caffeine L1 còn positive hit.
- DB down trong lúc negative key vừa hết TTL.
- 1.000 requests đồng thời cùng một absent key.
- CREATE xảy ra trong lúc old NOT_FOUND lookup chưa ghi cache.
- CREATE event bị trễ/mất; hard TTL vẫn đảm bảo recovery bound.
- Read replica lag trả absence trong khi primary có row.
- Negative cache key bị truy vấn từ tenant khác.
- Permission grant/revoke trong lúc cached denial tồn tại.

Assert cả correctness và operational effects: source QPS, waiters, fallback denied, API latency, error rate.

## 38. Property-based/fuzz tests cho outcome và key

Sinh ngẫu nhiên combinations của:

- Tenant, resource ID, locale, query filters.
- Source result: found, absent, timeout, malformed, rate limit.
- Revision/generation và thời điểm CREATE/DELETE.
- TTL, jitter, clock skew và event lag.
- Concurrent writer/reader interleavings.
- Null/missing/empty response.
- Redis nil, bytes hỏng, unsupported schema.

Các invariant:

1. Transient failure không bao giờ tạo confirmed-negative entry.
2. Negative hit chỉ áp dụng đúng canonical key/scope.
3. Entry quá hard age luôn bị reject.
4. Source generation mới làm negative generation cũ vô hiệu.
5. Authorization unknown không trở thành public/allow hoặc false NOT_FOUND.
6. Cache eviction không tạo ra negative result.
7. Một loader lỗi không ghi đè positive value mới hơn.
8. Decode failure không làm source fallback vượt global budget.
9. Read-after-create đạt freshness bound theo model.
10. Fuzzed input không làm decoder crash/treo hoặc log payload nhạy cảm.

## 39. Load test: negative cache có đang che outage?

Một load test cần ít nhất ba workload:

- **True negative-heavy:** phần lớn IDs thật sự không tồn tại, source khỏe.
- **Transient outage:** IDs tồn tại nhưng source timeout/503.
- **Mixed recovery:** source lỗi rồi phục hồi trong khi traffic vẫn tiếp tục.

Đo:

- Source query rate.
- Negative writes/hits và negative age.
- API 404/503 ratio.
- Time to recover positive reads.
- DB pool wait/CPU.
- Redis memory/evictions.
- Caffeine hit/miss.
- Single-flight waiters and collapsed loads.
- TTL expiry burst.
- Number of source fallback denials.

Một thiết kế tốt giảm DB traffic trong true-negative workload, nhưng không biến transient outage thành 404 dài hạn.



## 40. Case study A: DB timeout bị cache thành 404

Bối cảnh:

- Product p17 tồn tại.
- DB primary timeout 40 giây.
- Service catch DataAccessException và return null.
- Spring Cache lưu null 10 phút.
- DB phục hồi nhanh, Redis vẫn giữ negative sentinel.

Tác động:

- Người dùng tiếp tục thấy 404 gần 10 phút.
- API latency thấp nên latency dashboard không cảnh báo.
- DB QPS giảm khiến dashboard nguồn trông có vẻ ổn.
- Ticket bị hiểu nhầm là product publishing issue.

Khắc phục:

1. Giữ exception, không chuyển timeout thành null.
2. Phân loại source outcomes.
3. Dùng negative marker chỉ khi source xác nhận NOT_FOUND.
4. Dọn các negative entries đã ghi sai trong scope cụ thể.
5. Kiểm tra CREATE/read-after-create và revision guard.
6. Thêm test DB timeout không tạo negative write.
7. Theo dõi source recovery-to-positive latency.

## 41. Case study B: CREATE xong vẫn 404 vì race

Một request A đọc replica và nhận NOT_FOUND. Request B tạo p17 trên primary, commit và invalidate negative key. Request A hoàn tất chậm rồi ghi NOT_FOUND vào cache.

Nếu chỉ test CREATE flow gọi `@CacheEvict`, test sẽ xanh nhưng race vẫn tồn tại.

Khắc phục:

- Source revision/generation fencing tại cache publication.
- Conditional put dựa trên current generation.
- Read path kiểm negative marker với source revision floor.
- Durable outbox để phát lại invalidation event.
- Deterministic concurrency test bằng latches/barriers.
- Bounded fallback và single-flight khi negative marker bị reject.

## 42. Case study C: tenant A làm tenant B nhận NOT_FOUND

Key hiện tại:

```text
negative:product:p17
```

Tenant A không có product p17 nên ghi negative. Tenant B có p17 nhưng dùng chung key, nhận NOT_FOUND.

Khắc phục:

- Thêm tenant scope vào canonical key.
- Kiểm tenant lấy từ authenticated context, không chỉ request body.
- Test cross-tenant positive/negative coexistence.
- Xóa entries sai scope theo plan có giới hạn.
- Không expose existence qua response timing hoặc debug endpoint.
- Thêm metric mismatch/rejected-scope với labels cardinality thấp.

**Key thiếu tenant không chỉ là lỗi hit ratio; đó là lỗi isolation.**

## 43. Case study D: permission denial được giữ sau khi user được cấp quyền

Một cached 403/404 gắn với user role cũ tồn tại 30 phút. Admin cấp quyền mới, nhưng API tiếp tục trả denial.

Đây không phải negative cache của entity. Đây là policy decision stale.

Khắc phục:

- Policy generation/version trong cache key/value.
- Invalidate theo grant/revoke event.
- TTL theo authorization freshness contract.
- Current authorization check trên sensitive paths.
- Fail-closed khi authz dependency UNKNOWN.
- Synthetic test cho grant và revoke.
- Không cache decision user-specific trong shared region không có principal scope.

## 44. Runbook: negative cache giữ lỗi sau khi source phục hồi

Khi phát hiện users tiếp tục nhận NOT_FOUND dù source đã có entity:

1. Xác minh source primary/revision và read replica lag.
2. Xác định route, tenant, key dimensions và cache tiers.
3. Kiểm outcome thực tế lúc cache write: confirmed absence hay timeout/503/unknown.
4. Xem negative TTL, age, generation và writer versions.
5. Kiểm Caffeine L1, Redis L2 và CDN 404 riêng.
6. Tạm dừng writer đang biến transient failure thành negative.
7. Dùng source budget khi reload; không xóa toàn region theo phản xạ.
8. Invalidate exact negative keys/variants hoặc chuyển generation theo plan.
9. Kiểm old loaders có thể ghi negative lại sau invalidate.
10. Probe read-after-create/read-after-recovery qua route thực.
11. Theo dõi API 404/503, source QPS, negative hits và DB headroom.
12. Ghi audit/ticket, thêm regression tests và sửa semantics.

Nếu đây là permission/security incident, containment/fail-closed theo incident policy được ưu tiên; không trả stale ALLOW chỉ để giảm lỗi.

## 45. Runbook: dọn negative entries đã ghi sai

Không xóa mọi negative entries một cách tự động khi phát hiện lỗi classifier. Trước tiên phải biết:

- Những writer versions nào đã ghi outcome sai?
- Thời gian bắt đầu/kết thúc lỗi và TTL tối đa?
- Region/tenant/keys nào bị ảnh hưởng?
- Positive entries có bị ghi đè hoặc mất không?
- Có key scope collision hoặc authz data trong cùng region không?
- Source đã khỏe và authoritative chưa?
- Có old writer vẫn tiếp tục ghi sai không?

Quy trình:

1. Dừng hoặc disable writer lỗi bằng feature/config có kiểm soát.
2. Xác định key namespace và affected time range.
3. Ước lượng count/hotness bằng metadata an toàn.
4. Tạo dry-run plan và source QPS estimate.
5. Xin approval theo risk/tenant/region.
6. Dọn exact negative keys hoặc switch generation theo plan.
7. Dùng bounded batches và source budget.
8. Verify positive reads, API 404/503, DB load và invalidation propagation.
9. Theo dõi late writers và old L1 entries.
10. Đóng operation với audit, evidence và regression tests.

Nếu không phân biệt được negative với positive entries trong một region, **không chạy wildcard delete trước khi thiết kế lại scope**. Cần đánh giá rủi ro mất positive cache và cold-source load.

## 46. Runbook: khi source vẫn đang lỗi

Nếu DB/API dependency vẫn chưa phục hồi:

1. Không xóa negative cache chỉ để buộc mọi request thử source lại liên tục.
2. Sửa classifier để transient failures không tạo negative entries mới.
3. Giữ circuit breaker/backoff và global source budget.
4. Dùng stale-if-error chỉ cho positive data được phép stale.
5. Fail closed cho authorization/security-critical data.
6. Giới hạn retry và coalesce same-key requests.
7. Trả 503/controlled degraded response nếu không có nguồn authoritative.
8. Sau recovery, ramp traffic và prewarm hot keys trong budget.
9. Verify negative markers tạo nhầm đã hết/được dọn.
10. Kiểm CREATE/read-after-recovery và source revision.

**Không tạo một cache layer mới để lưu 404 chỉ vì DB đang down**; điều đó biến dependency outage thành dữ liệu nghiệp vụ giả.

## 47. Bài tập: chọn outcome và TTL

Một catalog API có các tình huống sau:

1. Product p17 không có trong primary DB; query dùng đúng tenant và source revision mới.
2. Product p18 có trong primary nhưng read replica chưa replicate.
3. Product p19 lookup timeout sau 2 giây.
4. Product p20 nhận HTTP 429 từ upstream.
5. User A không có quyền xem p21, user B có quyền.
6. Product p22 vừa CREATE, nhưng Caffeine pod B vẫn giữ negative marker.
7. Redis GET trả bytes hỏng khi đọc negative marker.
8. Circuit breaker OPEN do DB timeout.
9. Search query hợp lệ trả empty result theo index generation 90.
10. Product p23 bị DELETE rồi RESTORE cùng ID với generation mới.

### Câu hỏi

- Outcome đúng là gì?
- Có được negative-cache không?
- Nếu có, key cần những dimension nào?
- TTL/freshness/invalidation policy nào cần?
- Có cần source fallback hoặc security guard không?

## 48. Gợi ý đáp án bài tập

| # | Outcome | Negative cache? | Hành động |
| --- | --- | --- | --- |
| 1 | CONFIRMED_NOT_FOUND | Có thể | TTL ngắn theo CREATE contract; key tenant/entity/generation |
| 2 | SOURCE_NOT_FRESH/REPLICA_LAG | Không | Đọc primary hoặc chờ revision floor |
| 3 | SOURCE_TIMEOUT | Không | Retry có budget/503 |
| 4 | SOURCE_RATE_LIMITED | Không | Tôn trọng Retry-After, backoff |
| 5 | AUTHZ_DENIED theo principal | Chỉ qua policy cache riêng | Scope principal/policy generation; không shared negative |
| 6 | NEGATIVE_STALE_REJECTED | Không tiếp tục dùng | L1 invalidation/replay/generation guard |
| 7 | INVALID_CACHE_PAYLOAD | Không | Reject/quarantine, source fallback bounded |
| 8 | CIRCUIT_OPEN | Không | Fail-fast hoặc fallback an toàn |
| 9 | CONFIRMED_EMPTY_RESULT | Có thể | Key phải chứa canonical query + index generation |
| 10 | Tombstone cũ/RESTORED | Không dùng generation cũ | Incarnation/generation mới, invalidate tiers |

### Luận giải

- Tình huống 1 là negative result có căn cứ; TTL phải phù hợp tần suất CREATE và freshness target.
- Tình huống 2 không phải absence; replica chưa đủ mới.
- Tình huống 3–4 là trạng thái dependency, không phải resource absence.
- Tình huống 5 phụ thuộc caller; cache scope thiếu principal có thể làm rò dữ liệu hoặc giữ denial cũ.
- Tình huống 6 cần invalidation L1 thực sự hoặc read-time generation check.
- Tình huống 7 không chứng minh resource vắng mặt; decode failure là lỗi cache payload.
- Tình huống 8 là state của breaker, không phải kết quả lookup.
- Tình huống 9 có thể cache nếu query canonical và index generation rõ.
- Tình huống 10 cần incarnation để old tombstone không che entity mới.

## 49. Anti-pattern thường gặp

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| Catch mọi exception rồi return null | Timeout thành NOT_FOUND | Giữ exception/result type |
| Cache null không phân biệt nguyên nhân | Source outage bị giữ thành 404 | Typed negative marker |
| Negative TTL dài cho mọi region | Recovery lag | TTL theo freshness contract |
| Dùng một key chỉ có resource ID | Cross-tenant/locale collision | Canonical scoped key |
| Cache 403/404 authorization chung | Stale denial hoặc existence leak | Policy cache riêng |
| Replica NOT_FOUND coi là authoritative | Negative false do lag | Source revision/primary |
| Circuit OPEN trả Optional.empty | Breaker thành false absence | Dependency failure outcome |
| Cache 429/503 như NOT_FOUND | Giữ lỗi quá lâu | Retry-After/backoff/breaker |
| Sliding TTL gia hạn absence vô hạn | Negative entry không tự phục hồi | Hard maximum age |
| Chỉ dùng TTL, không invalidate CREATE | Read-after-create bị 404 | Durable invalidation |
| DEL rồi old loader SET negative | Stale negative resurrected | Generation/revision fencing |
| Redis xóa nhưng bỏ Caffeine | Pod còn negative HIT | L1 event/replay/version guard |
| App negative cache sửa nhưng CDN vẫn 404 | Edge giữ lỗi | HTTP purge/revalidation |
| Deserialize failure thành NOT_FOUND | False 404, source load sai | Typed decode failure |
| Negative expiry đồng loạt | Source avalanche | TTL jitter trong hard bound |
| Nhiều requests cùng key sau expiry | DB duplicate loads | Single-flight |
| Nhiều keys khác nhau cùng miss | DB overload | Global source budget |
| Negative HIT cao được xem là luôn tốt | Che source recovery | Compare với source/CREATE metrics |
| Dùng sleep trong TTL tests | Test flaky/chậm | Fake clock/ticker |
| Chỉ test unit, không test Redis/Spring | Provider semantics khác | Integration/Testcontainers |
| Log raw key/value | PII/secrets/cardinality | Opaque refs/redaction |

## 50. Checklist thiết kế và vận hành negative cache

### Semantics

- [ ] NOT_FOUND chỉ được tạo khi source đủ thẩm quyền xác nhận.
- [ ] Timeout/503/429/circuit-open/decode error không thành NOT_FOUND.
- [ ] Positive, negative, empty result, authz denial và unknown outcomes phân biệt rõ.
- [ ] Null/Optional.empty không che exception.
- [ ] Negative entry có reason, source revision/generation và hard expiry.
- [ ] Delete/restore/incarnation semantics được định nghĩa.

### TTL và invalidation

- [ ] TTL theo data class/freshness contract, không dùng một giá trị chung.
- [ ] Có hard maximum age; access không gia hạn absence vô hạn.
- [ ] Jitter không vượt hard freshness bound.
- [ ] CREATE/RESTORE invalidates negative keys/variants.
- [ ] Durable event/replay hoặc generation guard cho multi-pod L1.
- [ ] Replica lag được xét trước khi cache absence.
- [ ] Old loader không thể ghi negative cũ sau CREATE.
- [ ] CDN/browser error caching được kiểm riêng.
- [ ] Redis eviction sớm được coi là MISS.

### Scope và security

- [ ] Key gồm tenant/resource/query dimensions cần thiết.
- [ ] Authorization denial được cache theo policy riêng.
- [ ] Không shared-cache user-specific negative decision sai scope.
- [ ] Authorization hiện hành vẫn được kiểm cho private response.
- [ ] Unknown authz không biến thành allow hoặc false absence.
- [ ] Logs/metrics không chứa PII/raw values/tokens.
- [ ] Key/region cleanup có dry-run và hard limits.

### Resilience và observability

- [ ] Source fallback có QPS/concurrency budget.
- [ ] Single-flight cho hot keys.
- [ ] Retry/backoff tách khỏi negative TTL.
- [ ] Circuit breaker state không giả làm NOT_FOUND.
- [ ] Stale-if-error chỉ áp dụng cho positive data được phép.
- [ ] Metrics tách negative HIT/write với transient failures.
- [ ] Có alert cho negative hit sau CREATE và recovery lag.
- [ ] Theo dõi DB QPS, pool wait, fallback denied và API 404/503.
- [ ] Có runbook dừng writer lỗi và dọn exact affected keys.

### Kiểm thử

- [ ] Unit tests phân loại absence vs exception.
- [ ] Fake-clock tests TTL, jitter và hard expiry.
- [ ] Redis/Caffeine/Spring Cache integration tests.
- [ ] Test DB outage rồi recovery.
- [ ] Test replica lag và read-after-create.
- [ ] Test tenant isolation và permission grant/revoke.
- [ ] Test late negative writer race.
- [ ] Test CDN 404 propagation.
- [ ] Load test true-negative, transient outage và recovery.
- [ ] Test source budget/denial và single-flight.
- [ ] Fuzz malformed cache values và key dimensions.
- [ ] Test không có raw PII/secrets trong telemetry.

## 51. Kết luận

**Negative caching chỉ đúng khi kết quả âm phản ánh một sự thật đã được xác nhận tại đúng scope và trong một khoảng thời gian có giới hạn.** Khi ứng dụng chuyển timeout, 503, 429, circuit breaker hoặc lỗi giải mã thành NOT_FOUND rồi lưu quá lâu, cache đã biến sự cố tạm thời thành lỗi nghiệp vụ kéo dài sau khi source phục hồi.

Trong DATA_CACHING, hãy phân biệt **confirmed absence** với **transient failure**, dùng typed outcomes, TTL theo freshness contract, hard maximum age và invalidation khi CREATE/RESTORE. Giữ tenant/authz/query scope trong key, dùng revision/generation fencing để ngăn negative writer cũ, và bảo vệ source bằng single-flight, backoff cùng global QPS budget. Theo dõi negative HIT cùng source recovery và user-visible 404; kiểm thử cả outage lẫn phục hồi.

Một negative cache tốt giảm truy vấn vô ích cho những resource thực sự không tồn tại. Nó không được quyền biến một dependency tạm thời không trả lời thành lời khẳng định rằng resource sẽ không bao giờ xuất hiện trong suốt TTL.
