# Triển khai cache L1 và L2 có giới hạn độ cũ

## 1. Bài toán tích hợp: nhanh ở nhiều tầng nhưng dữ liệu không được cũ vô hạn

Trong chương **Thực hành tổng hợp** của **DATA_CACHING**, bài này triển khai cache hai tầng cho một dịch vụ Spring Boot: **L1 Caffeine trong từng JVM** và **L2 Redis dùng chung giữa các JVM**. Mục tiêu của module là giảm độ trễ và tải nguồn dữ liệu mà vẫn kiểm soát **tính đúng đắn, độ mới và dung lượng**. Vì vậy, triển khai phải trả lời được câu hỏi quan trọng: *một giá trị có thể được phục vụ từ cache trong bao lâu, kể cả khi invalidation bị trễ hoặc mất?*

Giả sử dịch vụ quản lý ProductCard cho nhiều tenant:

~~~http
GET /tenants/{tenant}/products/{id}/card
PATCH /tenants/{tenant}/products/{id}/price
~~~

Có ba instance Spring Boot A, B, C. Mỗi instance có Caffeine L1 riêng; cả ba cùng dùng Redis L2 và PostgreSQL là nguồn dữ liệu có revision tăng đơn điệu. Một writer cập nhật sản phẩm và phát sự kiện invalidation sau commit.

~~~mermaid
flowchart TD
    C1["Client request"] --> AUTH["Authenticate / authorize"]
    AUTH --> A["JVM A"]
    AUTH --> B["JVM B"]
    AUTH --> C["JVM C"]
    A --> L1A["Caffeine L1 A"]
    B --> L1B["Caffeine L1 B"]
    C --> L1C["Caffeine L1 C"]
    L1A --> R[("Redis L2 shared")]
    L1B --> R
    L1C --> R
    A --> DB[("PostgreSQL source")]
    B --> DB
    C --> DB
    DB --> O["Transactional outbox"]
    O --> W["Invalidation / generation worker"]
    W --> R
    W --> E["L1 invalidation event"]
    E --> L1A
    E --> L1B
    E --> L1C
~~~

L1 giảm round trip Redis cho các request lặp trên cùng JVM. L2 chia sẻ kết quả giữa các JVM và tránh mỗi instance phải nạp lại nguồn sau cold start. Hai tầng cũng tạo thêm hai nơi có thể giữ dữ liệu cũ, hai chính sách expiration và một bài toán coherence giữa local memory với Redis.

### 1.1. Kết quả cần đạt

Sau bài này, bạn có thể:

1. Viết freshness contract với fresh window, stale grace và hard stale deadline.
2. Phân biệt TTL của storage với giới hạn tuổi dữ liệu nghiệp vụ.
3. Thiết kế cache envelope mang source revision và absolute timestamps qua cả L1/L2.
4. Đọc theo thứ tự L1 → L2 → source mà không reset tuổi dữ liệu khi promote.
5. Cấu hình Caffeine L1, Redis L2 và Spring Cache/cache adapter.
6. Invalidated L1 trên nhiều JVM bằng event, version/generation hoặc bounded local TTL.
7. Ngăn stale-fill ghi đè dữ liệu mới bằng revision/generation guard.
8. Xác định hành vi khi Redis, source hoặc event channel bị lỗi.
9. Giới hạn stampede, fallback concurrency, memory và key cardinality.
10. Đo freshness violations, L1/L2 outcomes, source QPS và API p95/p99.
11. Triển khai rollout, rollback và runbook có thể kiểm chứng.
12. Hoàn thành bài thực hành đa JVM với acceptance criteria rõ ràng.

### 1.2. Không phải mọi dữ liệu đều có cùng freshness contract

Một trang danh mục công khai có thể chấp nhận stale vài giây. Quyền truy cập, trạng thái thanh toán hoặc giá được chốt khi checkout có thể cần kiểm tra authoritative ở mỗi request hoặc fail closed khi không xác nhận được độ mới. Cấu hình cache phải theo **ý nghĩa nghiệp vụ của value**, không chỉ theo tên cache region.

| Loại dữ liệu | Stale có thể chấp nhận? | Cách đọc gợi ý |
| --- | --- | --- |
| Ảnh/metadata catalog công khai | Có thể, trong giới hạn đã công bố | Fresh cache, stale-while-revalidate có hard deadline |
| Search suggestions | Có thể, thường với cửa sổ ngắn | TTL + refresh nền |
| Giá hiển thị trên trang sản phẩm | Tùy hợp đồng | Cache ngắn, revision/freshness gate |
| Giá checkout cuối cùng | Thường không được stale | Authoritative validation trước khi chốt |
| Permission/entitlement | Thường rất nghiêm ngặt | Recheck hoặc fail closed theo revoke SLO |
| Số dư/tồn kho để cam kết giao dịch | Theo consistency contract | Stronger read/conditional write, không stale tùy tiện |

Các ví dụ không thay thế quy định sản phẩm. Hãy xác định freshness và consistency với chủ sở hữu nghiệp vụ trước khi chọn TTL.

## 2. Viết freshness contract trước khi cấu hình TTL

### 2.1. Bốn mốc thời gian cần phân biệt

Một cache entry nên mang thông tin về thời điểm dữ liệu được xác nhận từ nguồn và hai deadline:

~~~text
sourceValidatedAt = thời điểm nguồn có thẩm quyền xác nhận revision
freshUntil        = sourceValidatedAt + freshTTL
staleUntil        = freshUntil + staleGrace
now < freshUntil              -> FRESH
freshUntil <= now < staleUntil -> STALE_BUT_ALLOWED (nếu policy cho phép)
now >= staleUntil              -> EXPIRED / MUST NOT SERVE
~~~

`freshUntil` và `staleUntil` là **absolute instants**. Khi lấy entry từ Redis rồi đưa vào Caffeine, không được tính lại freshTTL từ thời điểm promote; nếu không, mỗi lần đổi tầng sẽ kéo dài tuổi dữ liệu. TTL của Redis/Caffeine chỉ là cơ chế thu hồi storage. Việc có được phục vụ value hay không phải được quyết định bằng envelope và contract.

### 2.2. Bounded staleness không chỉ là TTL

Giả sử cache xác nhận revision 10 tại thời điểm t0 và có freshTTL 30 giây, staleGrace 10 giây. DB commit revision 11 ngay sau t0. Nếu không có invalidation, revision 10 có thể được phục vụ đến gần t0+40 giây. Do đó, bound xấu nhất tính từ một update xảy ra ngay sau lần xác nhận có thể xấp xỉ:

\[
S_{\max} \leq T_{\text{fresh}} + T_{\text{stale-grace}} + L_{\text{source-visibility}}
\]

Trong đó `L_source-visibility` là độ trễ tối đa để bản cập nhật mới nhìn thấy được ở nguồn mà cache loader đọc. Đây là mô hình conservative khi không có invalidation thành công; event invalidation thường rút ngắn khoảng stale thực tế.

Nếu loader đọc read replica hoặc search index có lag không bị giới hạn, TTL đơn thuần **không tạo được bounded staleness end-to-end**. Cần authoritative source, revision/watermark hoặc một bound đã đo và được bảo đảm cho source propagation. Nếu không biết source visibility lag tối đa, không thể tuyên bố một con số staleness chắc chắn.

### 2.3. Định nghĩa các hợp đồng consistency thường gặp

| Hợp đồng | Ý nghĩa | Hành vi cache |
| --- | --- | --- |
| Eventual consistency | Có thể đọc revision cũ trong một khoảng chưa cam kết chính xác | TTL/eventual invalidation, công bố freshness bound |
| Bounded staleness | Không phục vụ dữ liệu cũ hơn bound đã định | Absolute stale deadline + source lag bound + invalidation |
| Read-your-writes | Sau khi caller ghi, lần đọc tiếp theo thấy ít nhất revision vừa ghi | Truyền `requiredRevision`/session watermark và reject entry thấp hơn |
| Monotonic reads | Một caller không thấy revision giảm từ 12 về 11 | Giữ revision watermark theo session/request scope |
| Strong/linearizable read | Đọc phải phản ánh write đã commit theo điểm đồng bộ đã định | Authoritative/consistent read hoặc protocol tương ứng; cache HIT phải qua version validation phù hợp |

Không gọi một cache là “strongly consistent” chỉ vì nó có Pub/Sub. Event có thể mất, đến sai thứ tự hoặc subscriber offline.

### 2.4. Viết contract có thể kiểm thử

Ví dụ cho ProductCard công khai:

~~~text
Freshness contract:
  freshTTL             = 30 seconds
  staleGrace           = 10 seconds
  max source visibility lag = 2 seconds
  invalidation         = after-commit event, best effort
  hard rule            = never serve at/after staleUntil
  source revision      = monotonically increasing per product
  read-your-writes     = caller supplies requiredRevision after write
~~~

Với các giả định đó, bound conservative xấp xỉ 42 giây nếu event invalidation bị mất. Nếu business chỉ chấp nhận 10 giây stale, cấu hình này **không đạt**, dù phần lớn events được xử lý trong vài milliseconds. Phải giảm TTL/grace, tăng độ tin cậy/visibility của invalidation hoặc đọc authoritative.

### 2.5. Freshness deadline không được reset khi có lỗi

Nếu Redis timeout và ứng dụng fallback sang L1, không sửa `sourceValidatedAt` thành now. Nếu source không truy cập được, không đánh dấu một stale entry là vừa được xác nhận. Chỉ source validation thành công với revision đủ mới mới được cập nhật mốc xác nhận.

### 2.6. Fresh, stale và invalid là ba trạng thái khác nhau

- **Fresh:** tuổi entry còn trong fresh window và revision/scope hợp lệ.
- **Stale but allowed:** đã qua freshUntil, nhưng chưa tới staleUntil và policy cho phép phục vụ trong lúc refresh.
- **Invalid/rejected:** vượt hard deadline, sai tenant/policy, revision thấp hơn requiredRevision, schema không đọc được hoặc integrity check thất bại.

Không gộp `STALE_BUT_ALLOWED` vào `FRESH` trong metrics. Không biến `INVALID` thành `MISS` mà không ghi lý do; scope mismatch/schema error có thể là sự cố cần điều tra.

### 2.7. Freshness contract cần gắn với route và data class

Một cache region có thể được dùng bởi nhiều endpoints nhưng không phải endpoint nào cũng được phép stale như nhau. Nếu ProductCard phục vụ cả trang catalog và checkout, hãy tách policy/representation hoặc yêu cầu caller truyền freshness mode đã được authorize. Không để endpoint nhạy cảm kế thừa stale grace rộng chỉ vì dùng chung DTO.

## 3. Cache envelope: giữ revision và deadline qua các tầng

### 3.1. Value cần metadata, không chỉ payload

Một entry hai tầng có thể dùng envelope:

~~~json
{
  "schemaVersion": 4,
  "tenantScope": "opaque-t17",
  "entityId": "product-42",
  "sourceRevision": 11,
  "generation": 83,
  "sourceValidatedAt": "2026-12-05T04:00:00Z",
  "freshUntil": "2026-12-05T04:00:30Z",
  "staleUntil": "2026-12-05T04:00:40Z",
  "payload": {
    "name": "Mechanical Keyboard",
    "displayPriceMinorUnits": 12900000,
    "currency": "VND"
  }
}
~~~

Đây là dữ liệu minh họa. `tenantScope` có thể là opaque scope fingerprint thay cho raw tenant identifier. `sourceRevision` cần có ordering đáng tin trong phạm vi entity; `generation` đại diện epoch invalidation/query namespace nếu kiến trúc dùng generation. Không đưa secret/token vào envelope.

### 3.2. Envelope bất biến và versioned

Trong JVM, dùng immutable record/value object để L1 và L2 đọc cùng semantics. `schemaVersion` cho biết codec contract. Khi schema đổi, reader phải biết version cũ có đọc được hay không; không deserialize lỗi rồi âm thầm trả default DTO. Có thể dùng versioned cache prefix hoặc dual-reader migration có kế hoạch.

~~~java
public record CacheEnvelope<T>(
    int schemaVersion,
    String tenantScope,
    String entityId,
    long sourceRevision,
    long generation,
    Instant sourceValidatedAt,
    Instant freshUntil,
    Instant staleUntil,
    T payload
) {}
~~~

Ví dụ lược imports và validation constructor. Không cho phép `freshUntil` trước `sourceValidatedAt`, `staleUntil` trước `freshUntil`, revision âm hoặc payload không hợp lệ. Dùng immutable payload/defensive copies để L1 không bị caller mutate sau khi cache trả object.

### 3.3. Kiểm tra envelope trước khi trả

Một validator nên kiểm theo thứ tự:

1. Envelope không null và schema version được hỗ trợ.
2. Tenant/resource scope đúng với request đã authorize.
3. Payload integrity/domain shape hợp lệ.
4. `sourceRevision >= requiredRevision` nếu caller có read-your-writes watermark.
5. `generation` không thấp hơn generation/watermark đang được yêu cầu.
6. `now < staleUntil`.
7. Phân loại FRESH hay STALE_BUT_ALLOWED bằng `freshUntil`.

Nếu scope/version sai, không được phục vụ dù Redis GET trả bytes. Kiểm authorization của caller vẫn phải diễn ra trước cache lookup.

### 3.4. Source revision phải có semantics rõ

Revision có thể là row version, sequence monotonic theo product, event version hoặc source commit position. Timestamp wall-clock không phải lúc nào cũng đủ để so sánh vì clock skew, độ phân giải và nhiều writers. Nếu dùng revision dạng integer, không so sánh revision của hai entities khác nhau. Nếu generation là global/index generation, nó không thay revision của từng entity.

### 3.5. Không tái tạo absolute deadlines khi promote

Ví dụ Redis entry có `freshUntil = 12:00:30`, `staleUntil = 12:00:40`. JVM B lấy entry lúc 12:00:25. L1 chỉ còn tối đa 5 giây fresh và 15 giây đến hard deadline; không được gán thêm 30 giây fresh + 10 giây stale từ 12:00:25.

~~~text
L2 envelope:
  freshUntil = 12:00:30
  staleUntil = 12:00:40

Promoted into L1 at 12:00:25:
  remaining fresh = 5s
  remaining hard lifetime = 15s
  never reset either timestamp
~~~

### 3.6. L1 local expiration là guard phụ

Caffeine có thể evict sớm do capacity hoặc expire theo policy. Nhưng L1 `expireAfterWrite` 5 giây không thay freshness validator: nếu app pause/GC hoặc entry được refresh từ L2 stale, chỉ dựa vào local TTL có thể không phản ánh tuổi nguồn. Mỗi lần read vẫn kiểm absolute `freshUntil`/`staleUntil`.

### 3.7. Phân biệt freshness với retention

Một Redis key có thể được giữ lâu hơn freshUntil để hỗ trợ stale-while-revalidate, nhưng không có nghĩa luôn được phục vụ. Ngược lại, storage TTL có thể ngắn hơn staleUntil để tiết kiệm memory; khi entry bị xóa, ứng dụng phải reload source. TTL vật lý là quyết định capacity, freshness deadline là quyết định correctness.

## 4. Thiết kế luồng đọc L1 → L2 → source

### 4.1. Quy trình read-through có freshness validation

~~~mermaid
flowchart TD
    REQ["Request"] --> AUTH["Authorize + build scoped key"]
    AUTH --> L1{"L1 Caffeine"}
    L1 -- "Fresh + valid" --> HIT1["Return L1"]
    L1 -- "Miss / stale / invalid" --> L2{"L2 Redis"}
    L2 -- "Fresh + valid" --> PROMOTE["Promote with original deadlines"]
    PROMOTE --> HIT2["Return L2 value"]
    L2 -- "Stale but allowed" --> STALE["Serve only if policy allows"]
    STALE --> REFRESH["Trigger bounded refresh"]
    L2 -- "Miss / expired / invalid" --> SRC["Load authoritative source"]
    SRC --> CHECK["Check revision and scope"]
    CHECK --> STORE["Guarded write to L2 then L1"]
    STORE --> RESP["Return response"]
    HIT1 --> RESP
    HIT2 --> RESP
    REFRESH --> RESP
~~~

### 4.2. Pseudocode chi tiết

~~~text
read(key, requiredRevision):
    authorize request before this method

    l1 = localCache.getIfPresent(key)
    if l1 != null:
        result = validate(l1, requiredRevision)
        if result == FRESH:
            return l1.payload
        if result == STALE_BUT_ALLOWED:
            triggerSingleFlightRefresh(key)
            return l1.payload
        localCache.invalidate(key)

    l2 = redis.get(key)
    if l2 is available:
        result = validate(l2, requiredRevision)
        if result == FRESH:
            localCache.put(key, l2, ttl=min(L1_CAP, l2.freshUntil-now))
            return l2.payload
        if result == STALE_BUT_ALLOWED:
            if policy permits stale:
                promoteWithoutExtendingDeadlines(l2)
                triggerSingleFlightRefresh(key)
                return l2.payload

    value = loadFromSourceWithinDeadline(key, requiredRevision)
    validateSourceRevision(value, requiredRevision)
    envelope = createEnvelopeFromSourceValidation(value)
    guardedPutL2(key, envelope)
    localCache.put(key, envelope, ttl=min(L1_CAP, envelope.freshUntil-now))
    return value
~~~

Pseudocode cố ý bỏ qua exception mapping, metrics và cancellation. `redis.get` có thể ERROR riêng với MISS; fallback policy quyết định có dùng source hay stale L1. Nếu source load không đáp ứng requiredRevision, không được trả một giá trị thấp hơn chỉ để hoàn tất request.

### 4.3. Thứ tự L2 và source khi Redis lỗi

Khi Redis timeout, L1 vẫn có thể phục vụ nếu envelope còn trong contract. Nếu L1 miss/invalid, fallback source chỉ được phép trong global source budget và request deadline. Không gọi mọi Redis error là MISS rồi để hàng trăm JVM đồng loạt query DB.

### 4.4. L2 HIT cần kiểm deadline trước promote

Redis có thể còn key vì retention TTL chưa hết, nhưng `staleUntil` đã qua do clock/deadline policy hoặc TTL cleanup chậm. Validator từ chối và không promote. Đừng dùng EXISTS/GET success làm bằng chứng freshness.

### 4.5. L1 HIT không được bỏ qua requiredRevision

Sau khi caller ghi revision 12, lần đọc tiếp theo có thể mang `requiredRevision=12`. L1 đang giữ revision 11 phải bị từ chối dù còn fresh theo TTL chung. Đây là cách hỗ trợ read-your-writes nếu caller truyền được watermark từ write response/session. Nếu không có watermark, chỉ có consistency contract eventual/bounded như đã công bố.

### 4.6. Batch reads và multi-key requests

Với API cần nhiều products, có thể batch L1 lookups, Redis MGET/pipeline và source loads. Mỗi entry vẫn phải validate scope/revision/deadline riêng. Một item stale không được làm cả batch bị đánh dấu fresh. Tránh gọi Redis tuần tự cho hàng chục keys; nhưng batch quá lớn cũng có thể tạo payload/latency spike.

### 4.7. Tránh cache recursion và fallback loops

Nếu L1 miss gọi L2, L2 error fallback source; source loader không nên gọi lại facade cache một cách đệ quy. Phân tách `loadFromSource` rõ ràng. Không để source error bị cache như empty/null value rồi lần sau coi là fresh hit.

## 5. Cấu hình L1 Caffeine và L2 Redis

### 5.1. Chọn vai trò cho từng tầng

| Thuộc tính | L1 Caffeine | L2 Redis |
| --- | --- | --- |
| Phạm vi | Một JVM | Chia sẻ giữa các JVM |
| Latency | In-process | Network round trip |
| Dữ liệu | Envelope/immutable DTO | Envelope serialized |
| TTL vật lý gợi ý | Ngắn, ví dụ tối đa 5 giây | Giữ tới stale deadline cộng cleanup margin |
| Capacity | JVM heap/weight | Redis maxmemory/eviction |
| Invalidation | Local event/epoch | Shared key/generation/event |
| Failure | JVM restart/GC/eviction | Network, failover, OOM, outage |

Các con số chỉ là ví dụ để bắt đầu thí nghiệm. L1 thường ngắn hơn L2 để giới hạn thời gian một JVM giữ bản sao riêng, nhưng freshness validator vẫn là hàng rào cuối cùng.

### 5.2. Caffeine L1 với size/weight và local TTL

~~~java
Cache<String, CacheEnvelope<ProductCard>> l1 =
    Caffeine.newBuilder()
        .maximumWeight(64L * 1024 * 1024)
        .weigher((String key, CacheEnvelope<ProductCard> value) ->
            estimateWeightBytes(value))
        .expireAfterWrite(Duration.ofSeconds(5))
        .recordStats()
        .build();
~~~

Ví dụ cần imports và hàm ước lượng weight theo payload/metadata. Caffeine `maximumWeight` dùng integer weight do weigher trả về và là giới hạn theo ước lượng, không phải hard cap heap bytes. Hãy đo retained heap và GC; object graph có thể lớn hơn serialized bytes. `expireAfterWrite` 5 giây giới hạn residence sau khi put, nhưng mỗi read vẫn kiểm absolute deadlines trong envelope.

Nếu L2 trả một entry đã stale nhưng còn trong stale grace, L1 có thể giữ ngắn để tránh repeated Redis calls; validator vẫn chỉ cho phục vụ nếu route policy cho phép và `now < staleUntil`. Không reset `freshUntil` khi put vào L1.

### 5.3. Redis L2 với retention TTL

Một Redis cache có thể cấu hình default retention TTL theo cache region:

~~~java
RedisCacheConfiguration base =
    RedisCacheConfiguration.defaultCacheConfig()
        .entryTtl(Duration.ofSeconds(45))
        .disableCachingNullValues()
        .serializeKeysWith(
            RedisSerializationContext.SerializationPair
                .fromSerializer(new StringRedisSerializer()))
        .serializeValuesWith(
            RedisSerializationContext.SerializationPair
                .fromSerializer(envelopeSerializer));

RedisCacheManager redisCacheManager =
    RedisCacheManager.builder(connectionFactory)
        .cacheDefaults(base)
        .build();
~~~

Ví dụ lược imports, serializer bean và version-specific wiring. TTL 45 giây ở đây là **retention** cho envelope có freshTTL 30 giây và staleGrace 10 giây, cộng 5 giây cleanup margin. Nếu dùng nhiều freshness classes, tạo cache configurations riêng hoặc custom writer/adapter có TTL per entry; đừng dùng một TTL rộng cho mọi dữ liệu.

### 5.4. TTL vật lý cần tương thích deadline trong envelope

| Mốc | Ví dụ | Vai trò |
| --- | ---: | --- |
| Source validation | t0 | Bắt đầu tính tuổi dữ liệu |
| Fresh deadline | t0 + 30 s | Sau đó chỉ stale nếu policy cho phép |
| Hard stale deadline | t0 + 40 s | Không được phục vụ từ thời điểm này |
| Redis retention expiry | t0 + 45 s | Dọn storage sau hard deadline |
| Caffeine local TTL | Tối đa 5 s từ local put | Giới hạn bản sao trong JVM |

Redis retention phải đủ dài để stale grace hoạt động nếu policy cần; nhưng **không bao giờ được dài hơn hard deadline trong logic phục vụ**. Storage còn key không đồng nghĩa entry còn hợp lệ.

### 5.5. Một CacheManager đơn lẻ không tự tạo hai tầng

Spring `CacheManager` thường cung cấp abstraction cho cache region. Chọn `CaffeineCacheManager` hoặc `RedisCacheManager` không tự tạo coherence L1/L2. Có hai cách:

- Dùng explicit `CacheFacade`/repository adapter điều phối L1, L2, validator và source.
- Viết composite `Cache` implementation hoặc decorator để Spring Cache gọi vào facade có semantics hai tầng.

Với freshness deadline per entry, stale-while-revalidate, revision guard và error fallback, explicit facade thường dễ đọc và kiểm thử hơn một `@Cacheable` annotation đơn lẻ.

### 5.6. Không để hai tầng có serializer khác semantics

L1 có thể giữ Java record; L2 lưu serialized envelope. Cả hai phải biểu diễn cùng schema version, tenant scope, revision, generation và deadlines. Golden serialization tests phải xác nhận JVM A ghi và JVM B đọc được. Không để L1 bỏ metadata rồi L2 giữ metadata; khi promote/demote, tuổi dữ liệu sẽ không còn đáng tin.

### 5.7. Namespace và key

~~~text
product-card:v4:{tenant-scope}:{product-id}
product-card-generation:v4:{tenant-scope}:{product-id}
~~~

Dùng tenant scope đã resolve từ authorization. Nếu raw tenant/resource identifiers nhạy cảm, dùng opaque identifiers/fingerprint theo threat model. Prefix schema version để rollout reader/writer tương thích. Không dùng request ID hoặc timestamp vào key; điều đó làm mỗi request thành một entry mới.

### 5.8. Spring Cache facade minh họa

~~~java
public interface ProductCardCache {
    CacheReadResult<ProductCard> read(
        ProductKey key,
        long requiredRevision,
        FreshnessPolicy policy);

    void putAfterSourceValidation(
        ProductKey key,
        CacheEnvelope<ProductCard> envelope);

    void invalidate(
        ProductKey key,
        long newRevision,
        long newGeneration);
}
~~~

Interface minh họa cho explicit cache facade; `CacheReadResult` có thể phân biệt L1_HIT, L2_HIT, STALE_ALLOWED, MISS, INVALID và ERROR. Nếu bọc trong Spring `Cache`, không được để adapter trả raw bytes trước khi freshness/scope validation hoàn tất.

### 5.9. Khi nào dùng @Cacheable?

`@Cacheable` phù hợp cho function cache đơn giản khi key, TTL và cache provider đã giải quyết đầy đủ semantics. Với hai tầng có absolute deadlines, revision watermarks, stale policy khác theo caller, invalidation fan-out và fallback budget, hãy dùng service/facade rõ ràng hoặc custom `Cache` adapter. Đặc biệt, authorization phải chạy trước invocation qua proxy vì method body có thể bị bỏ qua trên HIT.

## 6. Write path và invalidation xuyên JVM

### 6.1. Cache-aside với invalidation sau commit

Writer nên commit DB cùng outbox event trong một transaction:

~~~mermaid
sequenceDiagram
    participant API as Writer
    participant DB as PostgreSQL
    participant O as Outbox worker
    participant R as Redis L2
    participant A as JVM A L1
    participant B as JVM B L1
    API->>DB: Update Product42 revision 12
    API->>DB: Insert ProductChanged event
    API->>DB: COMMIT
    O->>DB: Read committed event
    O->>R: Advance generation / invalidate L2
    O->>A: Publish local invalidation
    O->>B: Publish local invalidation
    A->>A: Evict matching L1 key
    B->>B: Evict matching L1 key
~~~

DB commit là điểm xác nhận write. Không evict cache trước commit rồi để reader MISS, đọc revision cũ và ghi lại. Outbox giúp lưu bền ý định invalidation cùng transaction; worker phải idempotent vì event có thể được giao lại.

### 6.2. Phân biệt event produced, consumed và applied

Ghi các mốc riêng:

- `outbox_created`: transaction đã ghi event.
- `event_published`: worker đã gửi event.
- `l2_generation_advanced`: Redis đã lưu revision/generation mới.
- `l1_invalidation_received`: một JVM nhận event.
- `l1_evicted`: local entry thực sự bị loại bỏ.
- `index_visible`: nếu search/index layer tham gia, bản mới đã được nhìn thấy.

Một event được enqueue không có nghĩa mọi JVM đã invalidated. Theo dõi lag theo từng stage và có alert khi vượt freshness budget.

### 6.3. Redis Pub/Sub và event delivery

Redis Pub/Sub có thể phát thông báo nhanh nhưng subscriber offline không nhận lại lịch sử. Dùng nó như invalidation hint khi TTL/revision checks là safety net; nếu cần replay, cân nhắc Redis Streams hoặc durable event broker. Consumer group của Streams phân phối messages trong một group; nếu mọi JVM phải nhận cùng một invalidation, phải thiết kế consumer topology/broadcast semantics phù hợp, không giả định một group sẽ broadcast cùng event tới mọi consumer.

### 6.4. Version/generation làm guard cho stale-fill

Race điển hình:

~~~text
A reads cache MISS.
A loads source revision 11, then pauses.
B commits revision 12.
B advances generation to 84 and invalidates.
A resumes and tries to SET revision 11.
~~~

Nếu A ghi vô điều kiện, revision 11 có thể hồi sinh sau invalidation. Cần guarded write: chỉ chấp nhận envelope nếu revision/generation của nó vẫn phù hợp với current watermark. Có thể dùng Redis Lua/CAS hoặc transaction/compare-and-set phù hợp với data model. Guard phải atomic với bước ghi; đọc generation rồi SET riêng rẽ vẫn có race giữa hai lệnh.

### 6.5. Generation không thay entity revision

`generation=84` có thể đại diện epoch cache/index; `sourceRevision=12` là version của Product42. Hai giá trị phục vụ mục đích khác nhau. Khi update một product, có thể tăng entity revision mà không bump toàn catalog generation; khi analyzer/schema/ranking thay đổi, bump generation/schema namespace dù product row không đổi.

### 6.6. L1 invalidation phải có recovery path

Khi JVM A offline hoặc subscriber disconnect, A có thể bỏ lỡ event. Khi reconnect:

- Không mặc định mọi local entries vẫn hợp lệ.
- Có thể clear L1 theo cache region/namespace.
- Hoặc reconcile local revision watermark với shared generation.
- Hoặc dựa vào local max TTL rất ngắn như một bound bổ sung.
- Ghi nhận event gap/reconnect và không phục vụ entry vượt stale deadline.

Một periodic reconciliation/clear-on-reconnect có thể đơn giản hơn một protocol phức tạp, tùy QPS và kích thước L1. Nếu local TTL là safety bound, tính nó vào staleness contract.

### 6.7. Không đọc shared generation từ Redis trên mọi L1 HIT nếu không cần

Nếu mỗi L1 HIT lại GET generation Redis, request vẫn có remote round trip và lợi ích L1 giảm mạnh. Có thể cache generation locally trong một cửa sổ ngắn, dùng invalidation event, hoặc dùng source/revision check theo route. Đây là tradeoff giữa freshness bound và latency. Với quyền/giá critical, remote/authoritative validation có thể là yêu cầu đúng.

### 6.8. Invalidation key theo entity và query cache

Evict Product42 entity key không xóa mọi list/search cache có Product42. Nếu cache cả collection/query result, mutation có thể làm thay đổi membership/order/count. Cần generation namespace hoặc dependency-aware invalidation cho collection cache. Đừng dùng entity invalidation như bằng chứng mọi derived views đã mới.

## 7. Chống stampede và giới hạn tải nguồn

### 7.1. Single-flight trong một JVM

Khi hot key hết hạn, nhiều threads cùng có thể MISS. Caffeine có loading API hoặc map future per key để coalesce loader trong cùng process:

~~~java
ProductCard value = loadingCache.get(key, this::loadFromSource);
~~~

Đây chỉ là single-flight trong **một JVM**. A, B và C vẫn có thể cùng chạy loader cho một key nếu cả ba đồng thời MISS L1/L2. Freshness/revision guard phải nằm trong loader và exception không được biến thành empty value.

### 7.2. Per-key coalescing khác global bulkhead

~~~text
Per-key single-flight:
  key Product42 -> one loader in JVM A

Global source bulkhead:
  all keys across A/B/C -> max N concurrent source loads
~~~

Single-flight ngăn duplicate load cùng key; bulkhead giới hạn tổng concurrency khi nhiều keys khác nhau cùng cold. Cần cả hai nếu source có capacity hữu hạn. Có thể thêm rate limiter theo tenant/source, queue có giới hạn và reject nhanh khi quá tải.

### 7.3. Distributed lock là lựa chọn, không phải mặc định

Redis lease có thể giảm duplicate cross-JVM loads cho hot keys, nhưng phải có owner token duy nhất, acquire atomic, lease TTL, bounded loader deadline, release chỉ khi token còn thuộc owner và fencing/generation guard khi loader cũ sống lâu hơn lease. Waiters cần timeout/backoff/jitter. Không tuyên bố exactly-one source load trong mọi crash/failover scenario; correctness đến từ guarded write, không phải niềm tin rằng lock luôn còn hiệu lực.

### 7.4. Stale-while-revalidate có giới hạn

Trong stale grace, request có thể nhận stale value nếu route policy cho phép trong khi refresh chạy nền. Trigger refresh phải coalesce per key và chạy trên executor có queue/concurrency giới hạn. Không tạo một task mới cho mỗi request stale; điều đó biến stale traffic thành refresh stampede.

Nếu refresh thất bại, giữ nguyên `staleUntil`; không cộng thêm stale grace sau mỗi retry. Retry có backoff/jitter, deadline và circuit breaker; failure không được làm tuổi dữ liệu kéo dài vô hạn.

### 7.5. Nhiều keys cùng hết hạn và cache admission

Per-key coalescing không ngăn hàng nghìn keys hết TTL cùng lúc. Dùng TTL jitter trong freshness bound, prewarm có concurrency budget, source rate limiter và cache admission. Bypass one-off/low-value keys, deep offsets hoặc payload quá lớn nếu access pattern chứng minh không có reuse. Bypass vẫn phải tuân thủ authorization/freshness semantics và source bulkhead.

### 7.6. Fallback không được khuếch đại sự cố

Khi Redis outage, nhiều JVM cùng fallback mọi requests xuống PostgreSQL có thể tạo cascading failure. Fallback cần source budget, circuit breaker, request deadlines, bounded retries và rejection. Nếu không có distributed limiter, mỗi JVM cần quota sao cho tổng quota không vượt source capacity khi scale-out; quota phải tính số replicas tối đa.

## 8. Failure modes và chính sách phục vụ stale

### 8.1. Ma trận lỗi theo tầng

| Sự cố | Hành vi ưu tiên | Điều không được làm |
| --- | --- | --- |
| L1 miss/eviction | Thử L2 | Không coi là source outage |
| Redis timeout, L1 fresh | Có thể trả L1 nếu contract cho phép | Không gọi DB vô hạn |
| Redis timeout, L1 stale allowed | Chỉ trả stale nếu route cho phép và trước hard deadline | Không reset stale deadline |
| Redis timeout, L1 miss, source khỏe | Fallback có bulkhead/deadline | Không bỏ limiter |
| Redis và source cùng lỗi | Fail closed hoặc stale trong contract | Không phục vụ quá staleUntil |
| Decode/schema mismatch | Reject/quarantine/namespace migration | Không trả default/corrupt DTO |
| Invalidation subscriber offline | Local TTL/reconciliation/reconnect clear | Không giả định event đã nhận |
| Outbox worker chậm | Theo dõi lag, freshness gate | Không báo invalidation complete khi chỉ enqueue |
| Redis failover/mất generation | Reconcile watermark với durable source | Không tin generation có thể rollback |

### 8.2. Redis timeout không đồng nghĩa MISS

Phân biệt HIT, MISS, INVALID và IO_ERROR. Timeout có thể xảy ra trước hoặc sau khi server thực thi lệnh; đối với write, kết quả có thể không xác định. Không retry SET/DEL mù quáng nếu operation không idempotent/guarded. Với GET, có thể fallback theo policy nhưng phải ghi `cache_io_error` riêng.

### 8.3. Khi source cũng không sẵn sàng

Nếu entry còn trong stale grace và loại dữ liệu được phép stale, có thể phục vụ có gắn outcome `stale_allowed` và cảnh báo. Nếu hard deadline đã qua hoặc dữ liệu critical, fail closed/503 theo API contract. Không trả stale vô thời hạn để duy trì availability giả.

### 8.4. Clock skew và absolute deadlines

Các JVM dùng wall clock để so sánh absolute deadlines. Nếu đồng hồ node chậm, nó có thể phục vụ quá hard deadline; nếu nhanh, nó có thể expire sớm. Để bounded staleness có ý nghĩa, cần đồng bộ clock, monitor offset, xác định maximum skew và trừ safety margin khỏi `staleUntil` nếu cần bound cứng. Dùng UTC instants/precision thống nhất; `System.nanoTime()` chỉ dùng đo elapsed time trong một process, không làm timestamp chia sẻ giữa JVMs.

Nếu không có bound cho clock skew, không thể khẳng định absolute-time deadline được thực thi chính xác trên toàn cụm.

### 8.5. Redis failover và generation rollback

Redis replication/failover có thể làm mất các writes gần nhất tùy topology/durability. Nếu generation watermark chỉ tồn tại trong Redis, sau failover nó có thể thấp hơn trạng thái đã phát trước đó. Với invalidation quan trọng, lưu revision/outbox ở durable source và có reconciliation; khi không xác minh được generation, clear L1 hoặc fail closed cho routes cần consistency mạnh.

### 8.6. Corrupt entry và serializer migration

Nếu JVM v4 không đọc được value schema v3, phân loại `decode_error`, không trả object mặc định. Có thể dual-read version cũ/new trong migration window, hoặc bump prefix để tránh cross-version collision. Không để mọi node tự DEL toàn namespace liên tục khi gặp schema mismatch; điều đó gây purge loop và cold-cache storm.

### 8.7. Cache write failure sau source success

Nếu source trả revision mới nhưng Redis SET timeout, request có thể trả kết quả authoritative cho caller nếu policy cho phép; cache write failure phải được đo và L1 promotion phải cân nhắc generation guard. Nếu cache update là một phần bắt buộc của consistency protocol, không trả success trước khi protocol hoàn tất. Định nghĩa rõ cache population là best-effort hay required.

### 8.8. Không phục vụ stale qua quyền đã bị thu hồi

Stale grace cho catalog không được áp dụng mặc định cho authorization/entitlement. Kiểm quyền authoritative trước cache HIT hoặc dùng policy epoch với revoke bound đã chứng minh. Khi không kiểm tra được quyền trong một route cần revoke ngay, fail closed thay vì dùng stale cached permission.

## 9. Observability: chứng minh freshness và hiệu quả hai tầng

### 9.1. Phân biệt lookup outcomes

| Outcome | Ý nghĩa | Có được tính usable HIT? |
| --- | --- | --- |
| L1_HIT_FRESH | L1 value hợp lệ và còn fresh | Có |
| L2_HIT_FRESH | L2 value hợp lệ và còn fresh | Có |
| HIT_STALE_ALLOWED | Stale trong grace, policy cho phép | Tách riêng |
| MISS | Key absent/expired | Không |
| STALE_REJECTED | Vượt hard deadline hoặc policy | Không |
| REVISION_REJECTED | Thấp hơn requiredRevision/watermark | Không |
| SCOPE_MISMATCH | Tenant/authorization scope không khớp | Không; cần cảnh báo |
| DECODE_ERROR | Codec/schema/value lỗi | Không |
| IO_ERROR | Redis/network/auth error | Không |
| SOURCE_FALLBACK | Đã bypass cache để nạp nguồn | Không |

Không gộp IO_ERROR/DECODE_ERROR vào MISS hoặc stale-allowed vào fresh hit. Tỷ lệ HIT phải ghi rõ denominator và tier.

### 9.2. Metrics tối thiểu

~~~text
cache_lookup_total{cache,tier,outcome}
cache_lookup_duration_seconds{cache,tier,outcome}
cache_entry_age_seconds{cache,tier}
cache_stale_served_total{cache,route}
cache_stale_rejected_total{cache,reason}
cache_revision_rejected_total{cache}
cache_invalidation_lag_seconds{cache,stage}
cache_invalidation_event_total{cache,outcome}
cache_l1_entries{cache,instance}
cache_l1_evictions_total{cache,instance}
cache_l2_memory_bytes{cache}
cache_l2_evictions_total{cache}
cache_refresh_inflight{cache}
cache_refresh_waiters{cache}
source_load_total{source,outcome}
source_load_duration_seconds{source}
source_load_inflight{source}
source_fallback_rejected_total{source,reason}
api_request_duration_seconds{route,status}
~~~

Đây là tên metric gợi ý, không phải tên auto-export cố định của Spring Boot/Micrometer. Labels chỉ dùng tập giá trị nhỏ, được kiểm soát như cache region, tier, outcome, route template và reason enum. Không gắn raw key, product ID, tenant ID, user ID, query hoặc token làm label.
Khi xuất sang Prometheus, dùng label allowlist và histogram buckets theo latency SLO; tránh label có cardinality theo từng key hoặc từng request.

### 9.3. Đo tuổi entry thực sự được phục vụ

~~~text
entry_age = now - sourceValidatedAt
~~~

Tách FRESH và STALE_ALLOWED, theo route/data class. Đây là số đo trực tiếp hơn việc nhìn Redis TTL còn bao nhiêu. Một key còn TTL 20 giây vẫn có thể đã quá freshness deadline nếu TTL storage và source validation time không đồng nhất.

### 9.4. Đo invalidation lag theo từng stage

Theo dõi khoảng thời gian từ DB commit/outbox creation tới event được worker consume, generation L2 được advance, mỗi JVM nhận invalidation và L1 key bị evict/revision watermark được cập nhật.

Không chỉ đo average; cần p95/p99 và max lag. Với Pub/Sub best-effort, ghi nhận subscriber disconnect/reconnect và event gap; nếu không thể xác nhận mọi node đã nhận, bounded local TTL/revision checks vẫn phải giữ safety.

### 9.5. L1/L2 hit ratio phải có denominator riêng

~~~text
L1 hit rate:
  L1_HIT_FRESH / L1_LOOKUPS

L2 hit rate:
  L2_HIT_FRESH / L2_LOOKUPS
  (L2_LOOKUPS chỉ gồm requests đã MISS L1 và thực sự thử Redis)

End-to-end usable cache avoidance:
  requests được phục vụ từ L1/L2 và không gọi source
  / eligible requests
~~~

Không cộng L1 và L2 hit rates. L2 denominator có điều kiện. Nếu một request dùng nhiều keys, phân biệt lookup-level ratio với request-level source avoidance.

### 9.6. API latency và source load là kết quả cuối

Dashboard cần API p50/p95/p99/p99.9 theo route/status, L1/L2 lookup latency, Redis connection wait/RTT, source load latency/QPS, queue/pool pending, errors/timeouts, response size và stale served. So sánh cùng traffic mix trước/sau khi bật L1; hit ratio tăng mà API p99 không giảm có thể chỉ chuyển bottleneck sang decode, GC hoặc dependency khác.

### 9.7. Trace waterfall giúp xác định critical path

~~~text
HTTP SERVER GET /products/42/card
  ├─ authorization.check
  ├─ cache.l1.lookup [hit/miss]
  ├─ cache.l2.lookup [hit/miss/error]
  │    └─ redis.command
  ├─ source.load [only on miss/fallback]
  │    └─ jdbc.query
  ├─ cache.populate
  └─ response.serialize
~~~

Instrument cache lookup ở facade/interceptor, không chỉ trong method body của @Cacheable vì body có thể không chạy trên HIT. Metrics đếm mọi observations; sampled traces dùng điều tra đường đi chậm. Không dùng một số ít traces làm mẫu tính p99 toàn hệ.

### 9.8. Freshness violation là metric correctness

Ghi riêng response bị từ chối vì hard deadline, revision thấp hơn requiredRevision, L1 generation thấp hơn watermark, event lag vượt freshness budget và scope/schema mismatch. Một stale response bị từ chối là hành vi an toàn nhưng vẫn có thể ảnh hưởng availability/latency; cần theo dõi. Một stale response đã phục vụ vượt bound là correctness violation, không được tính là cache success.

### 9.9. Alert theo contract, không chỉ theo hit ratio

Alert khi API good-event SLO/burn rate xấu, stale violations xuất hiện, invalidation lag vượt bound, source in-flight gần capacity, Redis IO errors tăng hoặc L1 heap/GC vượt budget. Hit rate giảm có thể chỉ phản ánh cold deploy hoặc traffic mix; đánh giá cùng API latency và source load.

## 10. Capacity, eviction và TTL budget

### 10.1. Tính memory cho từng tầng

Ước lượng ban đầu:

\[
M_{\text{L1 per JVM}} \approx N_{\text{entries}} \times
(\text{payload bytes} + \text{object overhead})
\]

\[
M_{\text{L1 cluster}} \approx M_{\text{L1 per JVM}} \times
N_{\text{JVMs}}
\]

L1 copy value trên từng instance; tăng từ 3 lên 12 JVM có thể tăng tổng heap giữ cache gần bốn lần nếu working set giống nhau. Redis L2 lưu một shared copy (cộng replication/fragmentation/metadata tùy topology).

Ví dụ minh họa: 20.000 entries, mỗi entry 2 KiB payload + 0,5 KiB overhead, tương đương khoảng 48,8 MiB ước lượng cho mỗi L1. Ba JVM giữ khoảng 146,5 MiB tổng L1, chưa kể overhead runtime/GC. Đây không phải số đo; dùng heap histogram/JOL/profiling và Redis memory metrics để xác nhận.

### 10.2. Caffeine maximumSize/maximumWeight

`maximumSize` giới hạn số entries theo policy; `maximumWeight` giới hạn tổng estimated weight do weigher trả về. Weight không phải phép đo chính xác mọi object graph. Chọn weight theo payload, nested collection và metadata; cập nhật khi value thay đổi (tốt nhất cache immutable envelope). Theo dõi eviction rate, hit rate sau eviction và JVM retained heap.

### 10.3. Redis maxmemory và eviction policy

Redis có thể dùng policy như `allkeys-lru`/`allkeys-lfu` hoặc volatile policies tùy workload. Chọn policy dựa trên việc instance Redis có chứa key ngoài cache hay không, TTL coverage và mục tiêu giữ hot set. `noeviction` có thể làm writes trả lỗi khi chạm maxmemory; đó phải là failure path được test, không phải bất ngờ production.

Không dùng Redis cache instance chung với dữ liệu critical khác mà không thống nhất memory/eviction ownership. Đo used_memory, fragmentation, evicted_keys, expired_keys, keyspace hits/misses và write errors.

### 10.4. Eviction khác expiration

- **Expiration:** key hết TTL theo policy.
- **Eviction:** key bị loại vì capacity/memory pressure.
- **Invalidation:** key bị loại vì source/policy thay đổi.
- **Rejection:** value tồn tại nhưng validator không cho phục vụ.

Metrics phải phân biệt các nguyên nhân. Eviction không có nghĩa dữ liệu đã cũ; expiration không có nghĩa source đã thay đổi. Khi eviction tăng, source load có thể tăng ngay cả khi TTL dài.

### 10.5. Fresh TTL, stale grace và storage TTL

Ví dụ:

| Chính sách | Thời gian |
| --- | ---: |
| Fresh window | 30 s |
| Stale grace (public catalog only) | 10 s |
| Hard serve deadline | 40 s từ source validation |
| Redis retention TTL | 45 s |
| L1 local residence cap | 5 s từ put |

L1 residence cap không thay absolute deadline. Redis retention 45 giây chỉ giữ envelope qua stale grace và cleanup margin; validator cấm phục vụ sau 40 giây. Nếu freshness class khác, dùng TTL/cache region khác hoặc per-entry expiry.

### 10.6. TTL jitter phải nằm trong contract

Jitter giúp phân tán expirations, ví dụ randomize fresh TTL quanh một target. Nhưng nếu contract đặt maximum fresh age 30 giây, jitter chỉ được rút ngắn hoặc dao động trong bound đã định; không được cộng thêm thời gian vượt bound. `staleUntil` cũng phải tính từ `sourceValidatedAt` và không reset qua refresh fail.

### 10.7. Đừng cache payload quá lớn một cách mặc định

Có thể cache immutable projection nhỏ thay vì toàn entity graph. Kiểm serialized bytes p50/p95/p99, compression CPU, Redis network egress, decode allocations và L1 object overhead. Một value 5 MiB có thể làm một HIT tốn hơn source query nhỏ; giới hạn size/admission và tách payload theo access pattern.

### 10.8. Capacity headroom và scale-out

Capacity phải tính peak entries, replica count, rolling deployment overlap, warmup, stale grace retention và failover. Khi scale-out, L1 cold làm Redis QPS tăng; khi scale-in, L1 working set biến mất. Giữ headroom cho cache warmup và source budget, không sizing chỉ theo steady-state average.

## 11. Rollout, schema migration và vận hành production

### 11.1. Reader/writer compatibility trước khi đổi namespace

Khi envelope schema đổi từ v3 sang v4, các JVM cũ và mới có thể cùng chạy trong rolling deployment. Chọn một chiến lược rõ:

- **Versioned namespace:** v4 ghi/đọc prefix mới; v3 tiếp tục dùng prefix cũ tới khi rút hết instances.
- **Dual reader:** v4 đọc v3 và v4, nhưng chỉ ghi v4 trong migration window.
- **Expand/contract:** triển khai reader tương thích trước, sau đó bật writer format mới, cuối cùng loại reader cũ.

Không để v3 đọc value v4 mà không hiểu schema; cũng không để v3 tự xóa mọi key v4 khi deserialize thất bại. Version prefix giúp tránh collision nhưng tạo cold namespace và tăng memory tạm thời.

### 11.2. Thứ tự rollout đề xuất

~~~text
1. Deploy code that can read old/new envelope safely.
2. Verify Redis serializer and key schema compatibility.
3. Enable generation/invalidation consumer and observe lag.
4. Enable L2 read/write for a small canary.
5. Enable L1 with short local residence cap.
6. Compare source QPS, API p99, freshness and memory.
7. Increase traffic gradually.
8. Retire old namespace after retention/rollback window.
~~~

Trình tự cụ thể tùy deployment system. Không bật L1 trên toàn fleet trước khi xác nhận invalidation/reconnect behavior và stale deadline enforcement.

### 11.3. Cold-start và warmup budget

L1 của instance mới luôn cold. L2 có thể đã warm; do đó cold start thường làm Redis GET tăng trước, chưa chắc source QPS tăng. Nếu Redis namespace cũng mới, source QPS có thể tăng mạnh. Prewarm chỉ các hot keys/query classes đã biết, giới hạn concurrency/rate và deadline; không quét toàn bộ keyspace.

Đo cold-start p95/p99, Redis GET/s, source calls/s, warmup duration và peak memory. Khi scale-out, autoscaler không nên tạo số replicas khiến source warmup vượt capacity.

### 11.4. Rollback phải tương thích freshness

Nếu rollback về v3, v3 không được đọc nhầm v4. Giữ namespace cũ trong retention window nếu cần rollback; hoặc clear/bypass cache và đọc source trong bounded budget. Không rollback serializer bằng cách ghi value v3 vào cùng key prefix mà v4 vẫn đang đọc.

### 11.5. Configuration flags và staged enablement

Có thể dùng feature flags để bật L2, L1, stale grace và event invalidation độc lập. Mỗi flag cần owner, default an toàn, rollout scope, metric và rollback procedure. Không để stale grace bật mặc định cho mọi data class chỉ vì một route public dùng được.

### 11.6. Operational checklist trước production

- Freshness contract và source visibility lag đã được chủ sở hữu xác nhận.
- Hard stale deadline được kiểm trên mọi read path L1/L2/fallback.
- L1 invalidation event gap/reconnect đã có recovery.
- Stale-fill guard đã kiểm thử race.
- Redis memory/eviction/timeout/failover có alert.
- Source fallback có bulkhead/deadline và tested rejection.
- Serializer/key schema tương thích trong rolling deploy.
- Logs/metrics không chứa PII/raw keys/tokens.
- Runbook, rollback owner và error-budget alert đã sẵn sàng.

## 12. Chiến lược kiểm thử nhiều tầng

### 12.1. Unit tests cho freshness validator

Dùng clock injectable/fake clock để kiểm boundary:

| Thời điểm | Expected |
| --- | --- |
| now < freshUntil | FRESH nếu scope/revision đúng |
| now = freshUntil | STALE_BUT_ALLOWED nếu grace > 0 |
| freshUntil < now < staleUntil | STALE_BUT_ALLOWED theo policy |
| now = staleUntil | REJECTED |
| sourceRevision < requiredRevision | REVISION_REJECTED |
| generation thấp hơn watermark | INVALID/REJECTED |
| tenant scope khác | SCOPE_MISMATCH |

Kiểm inclusive/exclusive boundary rõ ràng. Chọn một convention nhất quán, ví dụ fresh khi `now.isBefore(freshUntil)` và stale chỉ khi `now.isBefore(staleUntil)`.

### 12.2. Unit tests cho canonical envelope và promotion

- L2 envelope promote sang L1 giữ nguyên sourceValidatedAt/freshUntil/staleUntil.
- L1 TTL được cap theo local policy và remaining deadline.
- Refresh failure không thay staleUntil.
- Serializer round-trip không mất revision/generation/timezone/precision.
- Unknown schema bị reject rõ ràng.
- Mutating returned DTO không thay value đã cache.

### 12.3. Integration tests với Redis thật

Dùng Testcontainers Redis hoặc instance test cô lập để kiểm:

- Redis GET/SET, TTL retention và serializer.
- L2 value được JVM B đọc sau khi JVM A ghi.
- TTL storage hết hạn và envelope hard deadline được enforce.
- Redis timeout/OOM/write error được phân loại IO_ERROR.
- Generation guarded PUT reject stale writer.
- Failover/restart scenario nếu topology production có hỗ trợ.

Không dùng Redis production hoặc shared development instance cho fault injection.

### 12.4. Multi-JVM tests chứng minh L1/L2 coherence

Chạy ít nhất hai Spring Boot processes/container độc lập:

~~~text
A: cold L1/L2 -> source load rev10 -> populate L2 and L1.
B: cold L1 -> L2 HIT rev10 -> promote to B L1.
B: second request -> local L1 HIT.
Writer: commit rev11, advance L2 generation, publish invalidation.
A/B: L1 entries invalidated or rejected by watermark.
A/B: next read cannot serve rev10 outside contract.
~~~

Dùng shared source counter, barriers và instance IDs. Một test nhiều threads trong cùng JVM không chứng minh cross-process invalidation.

### 12.5. Deterministic stale-fill race

~~~text
A begins source read and receives rev10.
Pause A before guarded cache PUT.
B commits rev11 and advances generation.
B invalidates L1/L2.
Release A.
Assert guarded PUT rejects rev10.
Assert A's final HTTP response also obeys freshness contract.
~~~

Nếu chỉ assert Redis state, loader A vẫn có thể trả rev10 từ memory. Phải assert response cuối và source revision.

### 12.6. Event loss/reconnect tests

Ngắt subscriber của JVM A, commit rev11, publish event, rồi reconnect A. Kiểm clear-on-reconnect hoặc reconciliation/watermark khiến A không phục vụ rev10 ngoài bound. Thử duplicate/out-of-order events; generation/revision phải monotonic, consumer idempotent.

### 12.7. Stampede và source budget tests

- N requests cùng hot key chia qua A/B/C.
- N distinct keys cùng MISS.
- Loader leader crash hoặc lease expire.
- Redis outage làm fallback đồng thời.
- Source trả chậm/429/timeout.

Assert duplicate source loads/key, global max in-flight, waiter duration, rejected fallbacks và API p99. Không kỳ vọng exactly-one source call nếu protocol không bảo đảm; kiểm contract thực tế.

### 12.8. Clock skew và boundary tests

Unit test fake clock cho validator. Integration test dùng clock skew simulation nếu môi trường hỗ trợ; nếu không, test safety margin calculation và alert offset. Redis TTL dùng server clock, Caffeine ticker/clock có thể khác; không giả định advance fake JVM clock sẽ làm Redis key hết hạn.

### 12.9. Load tests giữ cùng workload

So sánh no-cache, Redis-only và Caffeine+Redis với cùng request mix, source dataset, concurrency, payload sizes, tenant distribution và write rate. Report offered/completed QPS, API p50/p95/p99/p99.9, errors/timeouts, source QPS, Redis RTT/bytes, JVM heap/GC, memory/eviction và stale violations.

### 12.10. Acceptance không được chỉ dựa vào hit rate

Một thay đổi chỉ pass khi API SLO/cost/source budget cải thiện hoặc giữ trong mục tiêu, không có stale vượt bound, không có cross-tenant/permission leak, L1/L2 invalidation có recovery và memory/GC/Redis capacity trong budget. Hit rate chỉ là chỉ số hỗ trợ.

## 13. Runbook: API chậm hoặc dữ liệu stale khi dùng L1/L2

### 13.1. Tín hiệu khởi phát

Tình huống giả định:

~~~text
Alert: GET /products/{id}/card p99 > 300 ms.
Dashboard: L1 hit rate = 98%, L2 hit rate = 95%.
Users: một số requests trả giá cũ.
Redis: p50 bình thường, client p99 tăng.
Outbox: invalidation lag tăng.
~~~

Không kết luận cache đang tốt chỉ vì hit rate cao. Phải xác định route, tier, revision và deadline của response bị ảnh hưởng.

### 13.2. Quy trình điều tra

~~~mermaid
flowchart TD
    ALERT["API latency / freshness alert"] --> SCOPE["Xác định route, JVM, tenant class, window"]
    SCOPE --> OUTCOME["Tách L1/L2/source/error outcomes"]
    OUTCOME --> FRESH{"Revision và deadline hợp lệ?"}
    FRESH -- No --> CORRECT["Contain stale/scope violation"]
    FRESH -- Yes --> LATENCY["Tìm critical path bằng trace"]
    LATENCY --> L1["L1 heap/GC/lookup"]
    LATENCY --> L2["Redis pool/RTT/decode"]
    LATENCY --> SRC["Source QPS/queue/retries"]
    CORRECT --> RECOVER["Reconcile generation / clear affected L1"]
    L1 --> FIX["Canary mitigation"]
    L2 --> FIX
    SRC --> FIX
    RECOVER --> FIX
    FIX --> VERIFY["Verify API SLO, freshness, source budget"]
~~~

### 13.3. Bước 1 — Xác minh outcome và denominator

Kiểm tra metric HIT thuộc L1 hay L2; denominator là lookups nào; stale-allowed, decode error và IO error có bị gộp sai không; cửa sổ metrics có khớp API alert không; request dùng một hay nhiều keys. So instance/build version và L1 warm/cold state.

### 13.4. Bước 2 — Kiểm tra freshness trước latency

Với một response nghi stale, xác minh source revision trong envelope và requiredRevision, sourceValidatedAt/freshUntil/staleUntil, generation/watermark được JVM nhìn thấy, outbox produced/consumed và L2 generation update, L1 invalidation receipt/reconnect gap, cùng source/index visibility lag.

Nếu stale vượt hard deadline hoặc scope sai, coi là correctness/security incident. Tạm ngừng stale serving hoặc clear namespace bị ảnh hưởng theo runbook; không chờ latency dashboard xanh.

### 13.5. Bước 3 — Tách latency theo tier

So API p99 với L1 lookup, Redis connection wait/RTT, decode, source load và response serialization. Nếu L1 HIT chậm, kiểm heap/GC/CPU; nếu Redis HIT chậm, kiểm pool/network/bytes; nếu MISS chậm, kiểm source query, queue, retries và stampede. Trace chỉ ra critical path; histogram xác định tần suất.

### 13.6. Bước 4 — Kiểm invalidation và stale-fill

Kiểm generation có monotonic không, worker có retry/duplicate không, subscriber nào disconnect, local cache có clear/reconcile khi reconnect không. Reproduce race bằng barrier: pause loader cũ trước PUT, commit revision mới, invalidation rồi release loader. Assert guarded PUT và final HTTP response đều không regress.

### 13.7. Bước 5 — Containment khi Redis hoặc source lỗi

- Redis lỗi, L1 fresh: có thể phục vụ L1 theo contract.
- Redis lỗi, L1 stale: chỉ phục vụ trong stale grace nếu route cho phép.
- Redis lỗi, L1 miss: fallback source qua bulkhead/deadline.
- Source cũng lỗi: fail closed hoặc trả stale còn hợp lệ; không vượt staleUntil.
- Source budget đầy: reject nhanh/503 theo API contract thay vì tạo queue vô hạn.

Không bật fallback toàn fleet mà không tính tổng quota của mọi JVM.

### 13.8. Bước 6 — Mitigation có thể rollback

Canary một thay đổi: source limiter, prewarm rate, L1 clear/reconcile, TTL jitter, cache bypass cho query class hiếm hoặc Redis pool adjustment. Giữ freshness checks và authorization. So cùng offered load; rollback nếu correctness, source budget, memory hoặc SLO xấu đi.

### 13.9. Incident report

~~~text
Impact:
  routes, versions, time window, user/tenant classes
  API p99/5xx and freshness violations

Cache state:
  L1/L2 outcomes, entry age, source revision
  invalidation stage lag and generation watermark

Root cause:
  measured trace/metrics evidence

Mitigation:
  exact change, scope, rollback condition

Validation:
  API good-event SLO
  stale/scope violations
  source QPS/in-flight
  Redis memory/latency
  JVM heap/GC

Follow-up:
  deterministic regression and alert
~~~

Không ghi raw cache keys, tenant identifiers, tokens hoặc payload nhạy cảm vào incident logs.

## 14. Bài thực hành tích hợp: ProductCard trên ba JVM

### 14.1. Kiến trúc và freshness contract mẫu

Chạy ba Spring Boot JVM A/B/C, một Redis dùng chung và PostgreSQL test source. Mỗi JVM có Caffeine L1. Source revision tăng theo product. Dùng contract mẫu:

~~~text
freshTTL                    = 30 seconds
staleGrace                  = 10 seconds
sourceVisibilityLagBound    = 2 seconds
Redis retention TTL         = 45 seconds
Caffeine residence cap      = 5 seconds
invalidation                = transactional outbox + L1 event
hard rule                   = never serve at/after staleUntil
read-your-writes            = requiredRevision supplied after write
~~~

Với invalidation mất, bound conservative xấp xỉ 42 giây từ update xảy ra ngay sau source validation, giả sử source visibility lag thực sự được giới hạn 2 giây. Đây là fixture để học; nếu business cần 10 giây, phải đổi contract/config và chứng minh bằng test.

### 14.2. Nhiệm vụ A — Warm và reuse hai tầng

1. Đặt Product42 source revision 10.
2. Gọi A lần đầu: L1 MISS, L2 MISS, source load rev10, populate L2 và L1.
3. Gọi A lần hai: L1 HIT_FRESH, không có Redis/source call.
4. Gọi B lần đầu: L1 MISS, L2 HIT_FRESH, promote giữ nguyên timestamps.
5. Gọi B lần hai: L1 HIT_FRESH.
6. Assert source counter toàn hệ chỉ tăng đúng số lần load theo test contract.
7. Assert B không reset freshUntil/staleUntil khi promote.

### 14.3. Nhiệm vụ B — Đo giới hạn độ cũ

1. Đọc envelope và ghi sourceValidatedAt/freshUntil/staleUntil.
2. Dùng fake clock để kiểm FRESH, STALE_BUT_ALLOWED và REJECTED.
3. Tăng clock tới đúng staleUntil; value phải bị từ chối.
4. Thử refresh fail nhiều lần; staleUntil không đổi.
5. Promote L2 sang L1 ở gần freshUntil; remaining freshness phải ngắn.
6. Thử node clock chậm trong giới hạn skew; safety margin phải ngăn serve quá bound.

### 14.4. Nhiệm vụ C — Invalidation và read-your-writes

1. Warm rev10 trên A/B/C.
2. Writer commit rev11 cùng outbox event.
3. Worker advance generation và phát invalidation.
4. Assert L1 entries bị evict hoặc reject bởi watermark.
5. Gọi read với requiredRevision=11; không node nào trả rev10.
6. Gọi request eventual không có watermark; outcome vẫn phải nằm trong contract.
7. Ngắt subscriber A trước rev12, commit/publish rev12 rồi reconnect A.
8. Assert A clear/reconcile và không phục vụ rev11 ngoài bound.

### 14.5. Nhiệm vụ D — Stale-fill race

1. A MISS và đọc source rev10.
2. Pause A sau source read nhưng trước cache PUT.
3. B commit rev11 và advance generation.
4. B invalidates L1/L2.
5. Resume A.
6. Assert guarded PUT reject rev10.
7. Assert response cuối của A không trả rev10 nếu contract cấm.
8. Assert Redis/L1 không bị regression.

### 14.6. Nhiệm vụ E — Redis/source failures

Chạy các case trong môi trường cô lập: Redis GET timeout khi A có L1 fresh; Redis timeout khi B chỉ có stale-allowed L1; Redis outage khi C L1 miss và source khỏe; Redis và source cùng lỗi; Redis SET timeout sau source success; Redis restart/failover làm mất generation gần nhất; source replica trả revision thấp hơn requiredRevision; codec schema v3/v4 không tương thích.

Assert outcome đúng, fallback bounded, no stale beyond hard deadline, no silent empty DTO và generation reconciliation.

### 14.7. Nhiệm vụ F — Stampede và capacity

1. 100 requests cùng Product42 qua A/B/C.
2. 100 requests cho 100 products khác nhau cùng cold.
3. Một loader giữ lâu hơn lease TTL.
4. Redis outage làm fallback đồng thời.
5. Scale từ 3 lên 10 JVM với L1 cold.
6. Tạo payload size p50/p95/p99 khác nhau và đẩy Redis/Caffeine gần capacity.

Đo duplicate source loads/key, global max in-flight, queue/rejections, L1 heap/GC, Redis memory/evictions và p99. Không giả định per-key single-flight bảo vệ được 100 distinct keys.

### 14.8. Nhiệm vụ G — Đo no-cache, Redis-only và two-tier

Giữ cùng request mix/source dataset/concurrency:

| Metric | No cache | Redis L2 | Caffeine L1 + Redis L2 |
| --- | --- | --- | --- |
| API p50/p95/p99/p99.9 | Đo | Đo | Đo |
| L1/L2 usable HIT | N/A | L2 | L1 + L2 |
| Source calls/s | Đo | Đo | Đo |
| Redis GET p95/p99/bytes | N/A | Đo | Đo |
| Caffeine heap/GC | N/A | N/A | Đo |
| Invalidation lag | Đo | Đo | Đo |
| Stale served/rejected | Đo | Đo | Đo |
| Memory/eviction | Đo | Đo | Đo |
| Errors/timeouts | Đo | Đo | Đo |
| Estimated total cost | Ước lượng | Ước lượng | Ước lượng |

Không điền số giả. Tách cold start, steady state, expiry burst và recovery; không gộp thành một average duy nhất.

### 14.9. Acceptance criteria

Bài thực hành chỉ pass khi L1/L2 dùng cùng envelope semantics và giữ nguyên absolute deadlines; L2 promotion không kéo dài freshness/stale window; authorization/scope và requiredRevision được kiểm trước khi phục vụ; L1 invalidation event loss có reconnect/reconciliation hoặc local TTL bound; stale-fill guard reject loader cũ và response cuối không regress; Redis/source failures có bounded fallback và fail-closed behavior phù hợp; global source concurrency, Redis memory, L1 heap/GC trong budget; API latency/SLO, source calls và freshness được đo trên cùng workload.

## 15. Câu hỏi tự đánh giá

- Vì sao TTL Redis và Caffeine không tự tạo bounded staleness end-to-end?
- freshUntil khác staleUntil và Redis retention TTL như thế nào?
- Tại sao promotion từ L2 sang L1 không được reset sourceValidatedAt?
- Source replica lag ảnh hưởng staleness bound ra sao?
- Khi nào cần requiredRevision cho read-your-writes?
- Một Pub/Sub event bị mất có thể làm L1 stale như thế nào?
- Vì sao transactional outbox chỉ lưu intent chứ không chứng minh mọi JVM đã invalidated?
- Redis Streams consumer group có broadcast cùng event cho mọi JVM không?
- Generation khác sourceRevision ở điểm nào?
- Tại sao guarded PUT phải atomic với generation check?
- Caffeine single-flight có phối hợp JVM khác không?
- Per-key coalescing có đủ giới hạn 100 distinct misses không?
- Khi Redis timeout, vì sao không được ghi outcome MISS?
- Khi source outage, stale grace có thể phục vụ đến thời điểm nào?
- Clock skew có thể làm node phục vụ quá staleUntil ra sao?
- Vì sao System.nanoTime không phải timestamp chia sẻ giữa JVMs?
- Redis failover có thể làm generation rollback thế nào?
- Tại sao schema mismatch không nên kích hoạt purge toàn namespace?
- maximumWeight của Caffeine có phải hard heap cap không?
- L1 memory tăng theo số replicas như thế nào?
- Eviction khác expiration và invalidation thế nào?
- Khi nào stale-while-revalidate không được phép?
- Vì sao authorization phải chạy trước cache HIT?
- Metrics nào phân biệt L1 HIT, L2 HIT, stale và IO_ERROR?
- Làm sao chứng minh API p99 cải thiện chứ không chỉ hit rate tăng?
- Những failure tests nào chứng minh fallback không gây cascading failure?
- Acceptance criteria nào đủ để kết luận cache hai tầng có giới hạn độ cũ?

**Kết luận:** Triển khai L1 Caffeine và L2 Redis có giới hạn độ cũ đòi hỏi một freshness contract rõ ràng, envelope giữ source revision cùng absolute deadlines, và read/write paths kiểm tra scope, generation, requiredRevision trước khi phục vụ. L1 giúp giảm network round trip; L2 chia sẻ dữ liệu giữa các JVM; invalidation sau commit rút ngắn stale window; TTL và deadline vẫn là safety net khi event bị trễ hoặc mất. Không reset tuổi dữ liệu khi promote, không xem Redis timeout là MISS, không tin Pub/Sub là bảo đảm delivery và không để fallback vượt source budget. Chỉ khi **freshness violations, API p95/p99, source QPS, invalidation lag, Redis memory/latency và JVM heap/GC** cùng nằm trong contract/budget, cache hai tầng mới giúp DATA_CACHING giảm độ trễ và tải nguồn mà vẫn kiểm soát tính đúng đắn, độ mới và dung lượng.
