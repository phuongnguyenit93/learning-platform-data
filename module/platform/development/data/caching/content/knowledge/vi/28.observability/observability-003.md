# Đo độ trễ đọc, ghi, nạp và làm mới

## 1. Vì sao cache phải được đo theo từng giai đoạn?

Trong **DATA_CACHING**, mục tiêu là giảm **độ trễ và tải nguồn dữ liệu**, đồng thời kiểm soát **tính đúng đắn, độ mới và dung lượng**. Các kỹ thuật cache key, TTL, eviction, invalidation, chống cache stampede, Caffeine, Redis và Spring Cache chỉ có thể được đánh giá thực tế khi biết **thời gian từng thao tác** và tác động lên toàn request.

~~~text
GET /api/products/42
  -> auth/router
  -> cache read
       HIT  -> deserialize -> response
       MISS -> source load -> cache write -> response
  -> HTTP serialize/network
~~~

Một endpoint trả kết quả sau 190 ms không có nghĩa Redis GET mất 190 ms; phần lớn có thể nằm ở database, pool, queue hoặc serialization. Ngược lại, Redis GET 1 ms không chứng minh HTTP response nhanh nếu ứng dụng phải nạp nhiều dữ liệu.

Cần trả lời:

- HIT có giảm latency và DB QPS thực sự?
- MISS/load có bị chậm hoặc nạp trùng nguồn?
- Ghi cache có khiến request bị block, timeout hay thất bại?
- Refresh có hoàn tất trước khi độ cũ vượt SLA?
- Lỗi Redis bị tính đúng là ERROR, hay bị gộp nhầm MISS?
- p95/p99, memory, evictions và stale-read có đạt mục tiêu?

> **Nguyên tắc:** Mỗi metric độ trễ phải có **ranh giới đo, đơn vị, outcome, layer và workload**. Không cộng percentile tùy tiện hoặc gọi mọi thời gian cache là “GET latency”.

## 2. Đọc, ghi, nạp và làm mới là bốn thao tác khác nhau

| Thao tác | Bắt đầu | Kết thúc | Câu hỏi |
| --- | --- | --- | --- |
| **Read/lookup** | Trước `Cache.get` hoặc Redis `GET` | Khi nhận entry, MISS hoặc exception | Tra cache có nhanh? |
| **Write/put** | Trước `Cache.put` hoặc `SET` | Khi thao tác hoàn thành theo client API | Lưu entry tốn bao lâu? |
| **Load** | Lúc bắt đầu nạp từ DB/API/index | Khi value đã sẵn sàng hoặc thất bại | Giá của một MISS? |
| **Refresh** | Khi bắt đầu/đặt lịch làm mới | Khi bản mới đã được công bố hoặc báo lỗi | Dữ liệu mới hội tụ nhanh? |

Phân biệt **cache lookup latency** (chỉ tra cache) và **cache-backed request latency** (lookup, load, put, mapping, trả cho caller). Hai số liệu không được trộn dưới một tên.

**Business write** như cập nhật sản phẩm trong DB khác **cache write** như Redis `SET`. Invalidation `DEL`/`evict` cũng nên đo riêng nếu muốn hiểu quá trình nguồn cập nhật rồi cache hội tụ.

## 3. Sơ đồ các spans của một cache MISS

~~~mermaid
sequenceDiagram
    participant U as HTTP client
    participant A as Spring Boot
    participant C as Caffeine L1
    participant R as Redis L2
    participant D as Database
    U->>A: GET /products/42
    A->>C: get
    C-->>A: MISS
    A->>R: GET
    R-->>A: MISS
    A->>D: SELECT product
    D-->>A: Row/version
    A->>R: SET value TTL
    R-->>A: ACK
    A->>C: put
    C-->>A: Completed
    A-->>U: HTTP 200
~~~

Một trace có thể chứa:

~~~text
http.server.request
  cache.lookup {layer=l1,outcome=miss}
  cache.lookup {layer=l2,outcome=miss}
  source.load {source=db,outcome=success}
  cache.write {layer=l2,outcome=success}
  cache.write {layer=l1,outcome=success}
  http.response.serialize
~~~

Đây là **ranh giới logic**, không cam kết mọi span con nối tiếp hay tổng duration bằng HTTP span. Thao tác có thể song song, trên executor khác hoặc có thời gian queue không nằm trong span nào.

Nếu Caffeine HIT, Redis/DB không được gọi trong đường đọc này. Nếu Redis timeout rồi fallback DB, outcome phải là **error**, không phải MISS.

## 4. Đo ở ứng dụng, client và server khác nhau thế nào?

| Vị trí | Thấy được | Không tự thấy |
| --- | --- | --- |
| HTTP timer | Toàn request từ phía service | Thao tác nào chậm |
| Application cache wrapper | Thời gian `Cache.get/put` theo API | Thời gian bên ngoài wrapper |
| Redis driver | Command timing theo driver | HTTP mapping và DB load |
| Redis server `SLOWLOG`/latency | Lệnh/server bị chậm | Client pool, queue, network RTT |
| Caffeine `Cache.stats()` | Hit/miss/load/eviction theo provider | HTTP p99 và mọi thời gian write |
| Repository timer | Chi phí nạp từ DB/index | Redis GET/SET |
| Refresh lifecycle | Thời gian refresh theo ranh giới đã chọn | Độ trễ từ DB commit tới client |
| Distributed tracing | Quan hệ các spans ở mẫu requests | Toàn phân bố nếu sampling |

**Hai lớp đo bổ trợ nhau:** end-to-end cho người dùng và các spans con để xác định bottleneck. Redis server xử lý 1 ms vẫn có thể tạo client-side latency cao do borrow connection, client command queue, TLS/network hoặc deserialize.

## 5. Thiết kế tên metric và label ngay từ đầu

Tên logical trong Micrometer có thể đặt:

~~~text
app.cache.read.duration
app.cache.write.duration
app.cache.load.duration
app.cache.refresh.duration
app.cache.request.duration
app.cache.invalidate.duration
app.cache.refresh.inflight
app.cache.stale_serve.total
~~~

Tên xuất ra Prometheus có thể được chuẩn hóa và tạo `_bucket`, `_count`, `_sum` tùy cách cấu hình metric backend. Không mặc định mọi tên trên sẽ xuất ra đúng nguyên văn.

| Label | Giá trị có giới hạn | Ý nghĩa |
| --- | --- | --- |
| `cache` | `productById`, `catalogSearch` | Cache family |
| `layer` | `l1`, `l2` | Caffeine/Redis |
| `operation` | `get`, `put`, `load`, `refresh` | Loại thao tác |
| `outcome` | `hit`, `miss`, `success`, `error`, `timeout` | Kết quả |
| `source` | `db`, `search-index` | Backend của loader |
| `mode` | `sync`, `async` | Cơ chế refresh |
| `region` | Nhóm vùng triển khai | Topology |
| `policy` | `v3`, `v4` | Cache/version policy |

**Không đưa raw cache key, email, user/tenant ID, access token, nội dung search keyword, trace ID hoặc từng digest vào label.** Chúng tạo cardinality cao, chi phí metrics lớn và rủi ro lộ dữ liệu. Chuẩn hóa error class thành nhóm nhỏ như `timeout`, `connection`, `serialization`, `source`, `unknown`, không dùng exception message tùy ý.

## 6. Phân biệt HIT, MISS, ERROR và NOT_FOUND

~~~text
HIT       -> Entry có sẵn và hợp lệ theo policy.
MISS      -> Không có entry dùng được tại cache layer đó.
ERROR     -> Timeout, connection error, decode/serializer failure.
NOT_FOUND -> Nguồn có thẩm quyền xác nhận entity không tồn tại.
~~~

Một Redis timeout **không phải MISS**, và database timeout **không phải NOT_FOUND**. Gộp lỗi vào MISS sẽ che Redis outage, làm tăng nguồn load nhưng dashboard tưởng cache lạnh và có thể ghi negative cache sai.

Ví dụ các counter logical:

~~~text
cache_read_total{cache="productById",layer="l2",outcome="hit"}
cache_read_total{cache="productById",layer="l2",outcome="miss"}
cache_read_total{cache="productById",layer="l2",outcome="error"}
source_load_total{source="db",outcome="not_found"}
~~~

`@Cacheable` thường không gọi business method body khi HIT. Vì vậy metric đặt **chỉ trong method body** đo MISS loads, **không đo đầy đủ HIT lookup latency**. Instrument cache abstraction, proxy/interceptor hoặc facade tại đúng boundary.

## 7. Phép tính hit rate và error rate phải có mẫu số rõ

Giả sử 10.000 cache reads:

| Kết quả | Số lần | `Cache.get` p95 giả định |
| --- | ---: | ---: |
| HIT | 8.200 | 3 ms |
| MISS | 1.700 | 4 ms |
| ERROR | 100 | 80 ms |

Các con số chỉ để minh họa. Hit rate trên những lookups trả được HIT/MISS:

\[
h=\frac{8200}{8200+1700}\approx82.83\%.
\]

Error rate trên mọi attempts:

\[
e=\frac{100}{10000}=1\%.
\]

Nếu muốn đo “tỷ lệ request nhận HIT” trên mọi attempts thì `8200/10000=82%`. Cả hai định nghĩa có thể hữu ích, nhưng **phải ghi rõ mẫu số**. Không gán ERROR thành MISS rồi báo cache hit rate giảm mà bỏ qua availability.

**HIT p95 3 ms, MISS p95 4 ms không chứng minh MISS end-to-end nhanh 4 ms**: sau MISS có thể load DB 150 ms và PUT 10 ms. Cần metric `app.cache.request.duration` hoặc HTTP latency riêng.

## 8. Ghi cache: enqueue latency khác completion latency

`cache.write.duration` có thể bao gồm serialize key/value, borrow connection, gửi Redis `SET`, chờ reply và decode. Với Caffeine `put`, phần lớn là cập nhật local JVM.

Nếu write async hoặc fire-and-forget, **method return** có thể chỉ nghĩa là command được enqueue, chưa có server ACK. Lúc này cần hai phép đo:

~~~text
cache.write.enqueue.duration
cache.write.completion.duration
cache.write.inflight
~~~

Đo theo backend/operation/payload-size bucket, không so p99 write Redis và Caffeine như cùng một loại thao tác. Timeout ở client **không chứng minh Redis chưa thực hiện SET**; metric nên ghi `timeout/unknown`, không tự khẳng định rollback.

Với `DEL`/`evict` và fanout invalidation, cần đo `cache.invalidate.duration` cùng **invalidation propagation lag**: thời gian từ source commit tới khi các đường đọc không còn trả bản cũ. Một `DEL` 2 ms không đồng nghĩa tất cả Caffeine JVMs hoặc CDN đã sạch.

## 9. Nạp dữ liệu: tách DB wait, query, mapping và cache fill

Ví dụ một MISS:

~~~text
Redis GET:                  3 ms (MISS)
DB pool acquire:           8 ms
DB SQL query:             86 ms
Entity -> DTO mapping:     5 ms
Redis SET + serialization:12 ms
Response mapping:          4 ms
~~~

Nếu định nghĩa **source load** gồm borrow DB connection, query và transform thì `8+86+5=99 ms`. **Cache write** là 12 ms, **lookup** 3 ms, còn **end-to-end** có cả thời gian khác.

| Metric | Phạm vi nên công bố | Mục đích |
| --- | --- | --- |
| `source.load.duration` | Connection wait + query + mapping | Giá của loader |
| `source.query.duration` | Query thực tại database/index | Tách bottleneck DB |
| `cache.write.duration` | Serialization + cache put | Giá cache fill |
| `cache.read.duration` | Lookup thuần | Giá HIT/MISS |
| `app.cached_query.duration` | Lookup + source + fill + mapping | Tổng caller chịu |

Nếu dùng `Cache.get(key, Callable)` hoặc `LoadingCache.get`, lời gọi `get` **có thể chạy loader**, không còn là pure lookup. Hãy đo loader riêng hoặc đặt tên `cache.get_or_load.duration` để không đánh lừa dashboard.

## 10. Một loader chạy có thể khiến nhiều callers chờ

Trên một JVM, Caffeine `cache.get(key, loader)` hoặc Spring `@Cacheable(sync=true)` khi provider hỗ trợ có thể gom nhiều callers cùng key. Giả sử 10 callers cùng MISS:

~~~text
Một loader DB chạy 120 ms.
Chín caller còn lại cùng chờ kết quả.
Source load count có thể = 1.
Caller wait count có thể = 10.
~~~

Cần theo dõi **loader execution duration**, **caller wait duration**, **in-flight loads**, **coalesced wait count**, source queries và load errors. Nếu chỉ đo loader 1 lần, không thấy 10 HTTP requests chậm; nếu chỉ đo HTTP, có thể tưởng DB chạy 10 queries.

Local single-flight không bao trùm nhiều JVM; Redis shared cache cũng không tự ngăn mọi concurrent MISS trên replicas. Đo **source load amplification** trước khi thêm distributed locks.

## 11. Refresh có nhiều mốc, không phải một thời gian

Cần phân biệt:

1. **Eligible:** entry đủ điều kiện làm mới theo policy.
2. **Scheduled/triggered:** refresh được yêu cầu và xếp hàng.
3. **Started:** loader bắt đầu đọc nguồn.
4. **Completed/published:** bản mới được ghi/công bố trong cache, hoặc thất bại.

~~~text
T0 entry v7 được nạp
T1 đủ điều kiện refresh
T2 request chạm entry, đặt lịch refresh
T3 worker bắt đầu chạy loader
T4 nguồn trả v8
T5 cache công bố v8
~~~

Khi đó:

\[
T_{\mathrm{queue}}=T3-T2,\qquad
T_{\mathrm{load}}=T4-T3,\qquad
T_{\mathrm{publish}}=T5-T2.
\]

Nếu muốn đo **độ trễ nghiệp vụ kể từ khi DB commit v8**:

\[
T_{\mathrm{freshness.lag}}
=T_{\mathrm{firstServeV8}}-T_{\mathrm{sourceCommitV8}}.
\]

Con số này khác `refresh.duration`; cần đo source/index lag, invalidation delivery và multi-tier propagation. Các metric như `refresh.started/completed/failed/inflight`, `refresh.last_success_age` giúp phân biệt “không có refresh” với “refresh đang chậm”.

## 12. Caffeine refreshAfterWrite không chạy nền đúng mỗi TTL

~~~java
LoadingCache<String, ProductSnapshot> cache =
        Caffeine.newBuilder()
                .maximumSize(10_000)
                .recordStats()
                .refreshAfterWrite(Duration.ofSeconds(30))
                .build(key -> productRepository.load(key));
~~~

Trong Caffeine, `refreshAfterWrite` thường làm entry **đủ điều kiện refresh sau một khoảng**, và refresh được kích hoạt khi entry **được truy cập**. Một key ít truy cập không nhất thiết được làm mới đúng mốc 30 giây.

Trong lúc refresh bất đồng bộ, caller có thể còn nhận bản cũ theo cache semantics; nếu refresh thất bại, cache có thể giữ bản cũ. Vì vậy phải đo **refresh result, độ tuổi giá trị thực sự được phục vụ và source version**, không chỉ `refreshCount`.

`expireAfterWrite` khác `refreshAfterWrite`: entry expired thường không còn dùng trong normal lookup; đừng giả định `getIfPresent` lấy được stale value sau expiration. Với cache chỉ có TTL mà không có explicit refresh, loader trên lần đọc MISS **không nên bị ghi nhãn refresh** nếu contract phân biệt hai thao tác.

**`Cache.stats().averageLoadPenalty()` không phải refresh end-to-end SLO**: nó chỉ phản ánh load timing do Caffeine ghi nhận, không bao gồm DB commit → index update → CDN propagation.

## 13. Micrometer: đo một lượt Cache.get đúng boundary

Một wrapper quanh Spring `Cache` giúp đo **cache lookup API** ngay cả khi `@Cacheable` khiến business method không chạy trên HIT.

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.cache.Cache;

public final class TimedCacheReader {
    private final MeterRegistry registry;

    public TimedCacheReader(MeterRegistry registry) {
        this.registry = registry;
    }

    public Cache.ValueWrapper get(Cache cache, Object key) {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "error";
        try {
            Cache.ValueWrapper wrapper = cache.get(key);
            outcome = wrapper == null ? "miss" : "hit";
            return wrapper;
        } finally {
            Timer timer = Timer.builder("app.cache.read.duration")
                    .description("Elapsed time of cache lookup API")
                    .tag("cache", "productById")
                    .tag("layer", "l2")
                    .tag("outcome", outcome)
                    .publishPercentileHistogram()
                    .register(registry);
            sample.stop(timer);
        }
    }
}
~~~

Mã minh họa đang **cố định `cache=productById`, `layer=l2`**. Ở production, wrapper/adapter được đăng ký cho đúng cache name/backend và dùng allowlist nhãn có giới hạn. Không lấy tên cache tùy ý từ request làm metric label.

**Lưu ý quan trọng về null:** trong Spring Cache, `cache.get(key)` trả `ValueWrapper`; wrapper **khác null** có thể bao một value `null` được cache hợp lệ theo policy. Vì thế đừng dùng `wrapper.get()==null` để kết luận MISS. Tùy cache provider có thể disable null caching.

`finally` giúp ghi thời gian cả lúc exception; biến `outcome=error` giữ nguyên nếu `cache.get` ném lỗi. Nếu cần tách timeout/connection/serializer error, **phân loại exception thành số lượng nhãn có giới hạn**, không dùng exception message hay raw key.

**Giới hạn của ví dụ:** wrapper được gọi trực tiếp thì được đo; nếu `@Cacheable` vẫn sử dụng CacheManager/Cache khác, metric này **không tự xuất hiện**. Muốn instrument tất cả lookups qua Spring Cache phải bọc/đăng ký cache adapter hoặc dùng integration có kiểm chứng. Không thêm một wrapper rồi tuyên bố toàn bộ hệ đã có hit/miss timing.

## 14. Đo Cache.put và kết quả unknown khi timeout

Tương tự, một đường ghi có thể instrument:

~~~java
public void put(Cache cache, Object key, Object value) {
    Timer.Sample sample = Timer.start(registry);
    String outcome = "error";
    try {
        cache.put(key, value);
        outcome = "success";
    } finally {
        sample.stop(Timer.builder("app.cache.write.duration")
                .tag("cache", "productById")
                .tag("layer", "l2")
                .tag("operation", "put")
                .tag("outcome", outcome)
                .publishPercentileHistogram()
                .register(registry));
    }
}
~~~

Trong mẫu, `registry` là field giống `TimedCacheReader` phía trên. Đây là **đo đường gọi `put` đồng bộ**; nếu adapter chỉ enqueue công việc bất đồng bộ, phải instrument lúc future/command thực sự hoàn tất riêng.

**Không đồng nhất client-side timeout với server-side thất bại:** Redis có thể thực hiện `SET` rồi ACK bị mất, ứng dụng nhận timeout nhưng value đã được ghi. Outcome khi đó là `error/timeout` ở góc nhìn client, **không được dùng metric để kết luận entry chắc chắn chưa tồn tại**. Với cache fill quan trọng, có thể cần version guard và reconciliation, không retry mù stale snapshot.

Nên chia cache PUT theo mục đích:

| Kiểu ghi | Boundary | Metric bổ sung |
| --- | --- | --- |
| Fill sau MISS | Repository trả value → `put` completed | `cache.fill.duration`, source load outcome |
| Prewarm | Job bắt đầu → nạp/writes thành công | Job completion/entry count |
| Cập nhật cache theo event | Event accepted → cache updated | Event propagation lag |
| Invalidate | Lệnh `evict`/DEL → acknowledged | `invalidate.duration`, missed events |
| Async write | Enqueue → future completes | Pending operations, timeouts |

## 15. Đo loader bằng Micrometer: chỉ đo nguồn, không gọi nhầm HIT

Một method thực thi **khi cache MISS** có thể được đo riêng:

~~~java
public ProductSnapshot loadFromSource(long productId) {
    Timer.Sample sample = Timer.start(registry);
    String outcome = "error";
    try {
        ProductSnapshot snapshot = repository.read(productId);
        outcome = snapshot == null ? "not_found" : "success";
        return snapshot;
    } finally {
        sample.stop(Timer.builder("app.cache.load.duration")
                .tag("cache", "productById")
                .tag("source", "db")
                .tag("outcome", outcome)
                .publishPercentileHistogram()
                .register(registry));
    }
}
~~~

`repository`, `ProductSnapshot` và `registry` là các dependency/kiểu minh họa của ứng dụng. Nếu repository ném timeout, outcome là `error`, không biến thành `not_found`.

**Khi có Hibernate JPA first-level cache hoặc second-level cache**, một lần gọi repository chưa chắc đi tới database vật lý; hãy đo riêng JDBC/SQL calls nếu muốn nói về **DB QPS** hoặc SQL latency. Metric loader trả lời “bao lâu để service nạp được giá trị”, không chứng minh số câu SQL.

Nếu muốn phân đoạn chi tiết, có thể có `source.pool_wait.duration`, `source.query.duration` và `source.mapping.duration`, nhưng nên ưu tiên ít metrics có ý nghĩa và dùng tracing để phân tích request chậm. Đặt quá nhiều timers ở những vòng lặp nhỏ có thể tăng overhead.

## 16. Vì sao @Timed ở business method chưa đủ?

Ví dụ:

~~~java
@Cacheable(cacheNames = "productById", key = "#p0")
@Timed(value = "product.service.time")
public ProductSnapshot getProduct(long id) {
    return repository.read(id);
}
~~~

Không nên giả định `product.service.time` luôn đo **toàn bộ cache lookup và loader**. Tùy cách Spring AOP aspects/observations được đăng ký và thứ tự advice, timer có thể bao ngoài caching interceptor hoặc chỉ ghi khi method body được thực thi; `@Timed` cũng cần cơ chế instrumentation/aspect tương ứng, không phải lúc nào annotation một mình đã xuất metric.

**Thiết kế robust hơn:**

1. Dùng HTTP server timer/observation để đo toàn endpoint.
2. Dùng cache adapter/metric binding phù hợp để đo GET/PUT/HIT/MISS riêng.
3. Dùng loader/repository timer ở boundary thực sự nạp nguồn.
4. Đo refresh bằng lifecycle của future/task, không bằng một GET ngẫu nhiên.
5. Kiểm thử HIT/MISS/ERROR và xác minh số series/counters thực sự tăng.

Nếu dùng Spring Boot Actuator/Micrometer cache metrics, hãy kiểm tra provider, cache được đăng ký và phiên bản cấu hình. **Cache hit/miss/eviction counters không tự đồng nghĩa có histogram latency của mỗi GET/PUT**. Không suy từ tên một metric cache có sẵn rằng nó đo mọi boundary mong muốn.

## 17. Caffeine recordStats: đọc đúng ý nghĩa số liệu

Với Caffeine:

~~~java
Cache<String, ProductSnapshot> l1 = Caffeine.newBuilder()
        .maximumSize(20_000)
        .expireAfterWrite(Duration.ofSeconds(60))
        .recordStats()
        .build();

l1.getIfPresent("product:42");

CacheStats stats = l1.stats();
long hits = stats.hitCount();
long misses = stats.missCount();
long loadsOk = stats.loadSuccessCount();
long loadsFailed = stats.loadFailureCount();
double avgLoadNanos = stats.averageLoadPenalty();
long evictions = stats.evictionCount();
long estimated = l1.estimatedSize();
~~~

Mã minh họa cần các imports tương ứng Caffeine, `Duration` và `CacheStats`. **Với `Cache` không có loader**, việc gọi `getIfPresent` có thể tạo hit/miss counters nhưng không tự tạo source load statistics. Một `LoadingCache`/loader hoặc explicit loader API được sử dụng mới tạo load stats tương ứng.

**Ý nghĩa giới hạn:**

- `hitCount/missCount`: số lần lookup mà Caffeine ghi nhận, không phải tổng HTTP requests.
- `loadSuccessCount/loadFailureCount`: số lần load theo cách provider ghi, không mặc định một lần bằng một request.
- `averageLoadPenalty()`: **thời gian load trung bình theo thống kê Caffeine**, không phải p95/p99, và thường có đơn vị nanosecond theo API.
- `evictionCount()`: eviction theo chính sách/dung lượng; **expiration/removal** không nhất thiết đồng nghĩa eviction.
- `estimatedSize()`: số entry ước tính, **không phải heap bytes** và có thể cần maintenance để phản ánh chính xác.
- `recordStats()`: cần bật để collect stats; có overhead nhỏ nên vẫn phải đo trên workload thật.

Nếu dùng `refreshAfterWrite`, verify provider stats phản ánh refresh ra sao trong phiên bản và đường load cụ thể. **Không gộp `loadSuccessCount` thành “số cache MISS”** khi có explicit refresh/prewarm.

## 18. Redis/Lettuce: thời gian client command khác thời gian server

Redis client có thể cung cấp command latency collectors/tracing/observations tùy phiên bản và cách tích hợp, chẳng hạn các metric của **Lettuce**. Nên kiểm tra trực tiếp trong môi trường đang dùng:

- **Client observed command duration:** từ boundary driver nào tới lúc nào?
- **Pool borrow latency:** kết nối rảnh có sẵn hay chờ?
- **Pending commands:** có queue trước khi command tới Redis?
- **Network RTT/TLS:** lỗi vùng/AZ, tải và kích thước response?
- **Redis server execution time:** server xử lý lệnh mất bao lâu?
- **Response deserialization time:** client giải mã value lớn tốn bao nhiêu?

~~~text
Observed Cache.get:  105 ms
  connection pool wait: 60 ms
  command pending:      20 ms
  transport+server:     15 ms
  deserialize:          10 ms
~~~

Các số là giả định để phân tích. Đừng suy `SLOWLOG` không có entry nghĩa Redis không tạo latency; `SLOWLOG` chủ yếu ghi những operations vượt ngưỡng xử lý ở server, không tính mọi thời gian client chờ queue/network.

**Redis `INFO commandstats`/latency monitoring** và driver metrics là nguồn bổ trợ, không thay cho timer của ứng dụng. Một số lệnh như `MGET`, pipelining, Lua hoặc Cluster redirection có boundary khác `GET` đơn giản; chia dashboard theo command family.

## 19. Đo refresh bất đồng bộ: không dừng đồng hồ khi enqueue

Một refresh chạy trên executor có thể có hai mốc:

- **Schedule-to-completion:** từ lúc request đặt lịch tới lúc loader future hoàn tất, bao gồm queue wait.
- **Execute-to-completion:** từ khi worker bắt đầu nạp tới lúc loader hoàn tất, không gồm queue wait.

Ví dụ đơn giản đo schedule-to-loader-completion:

~~~java
public CompletableFuture<ProductSnapshot> refreshAsync(
        String key, Executor executor) {
    Timer.Sample sample = Timer.start(registry);
    return CompletableFuture
            .supplyAsync(() -> repository.reload(key), executor)
            .whenComplete((value, error) -> {
                String outcome =
                        error == null ? "success" : "error";
                sample.stop(Timer.builder(
                        "app.cache.refresh.work.duration")
                        .tag("cache", "productById")
                        .tag("mode", "async")
                        .tag("outcome", outcome)
                        .publishPercentileHistogram()
                        .register(registry));
            });
}
~~~

Đây là **hàm minh họa**, cần imports `CompletableFuture`, `Executor`, `Timer` và ứng dụng tự thiết kế đường publish. **Timer ở đây kết thúc khi future tải xong, không bao gồm thao tác publish value mới vào Redis/Caffeine nếu làm sau đó.** Không đặt tên nó là `refresh.publish.duration` khi chưa đo publish thật.

Nếu `supplyAsync` bị executor reject **ngay tại lúc gọi**, cần ghi `rejected` riêng và kết thúc sample; đoạn minh họa trên chưa xử lý nhánh đó. Nếu thread bị hủy hoặc future không hoàn tất, phải có watchdog/deadline và metrics `inflight` để không biến refresh treo thành “không có lỗi”.

Nếu muốn đo queue delay, ghi mốc `scheduledAt` rồi `startedAt` bằng monotonic clock; khi cần đo **time-to-new-value-visible**, dừng đồng hồ **sau lúc cache publish/visibility được xác nhận**, không chỉ khi loader trả xong.

## 20. Phân biệt đồng hồ cho duration và freshness age

**Duration trong một process:** dùng monotonic time qua `Timer.Sample`/tương đương hoặc `System.nanoTime()` phù hợp. Không tính duration bằng hai lần đọc wall-clock có thể bị NTP điều chỉnh.

**Freshness age liên hệ nguồn và cache:** thường dựa trên source commit timestamp, source revision/watermark, `generatedAt` hoặc index generation. Nếu các timestamp từ nhiều machines, cần tính tới **clock skew và ranh giới publish**, không suy thời gian chính xác đơn giản từ hai đồng hồ không đồng bộ.

Một cached result có thể chứa metadata:

~~~json
{
  "productId":42,
  "sourceVersion":8,
  "sourceCommittedAt":"2026-12-05T03:00:00Z",
  "cacheLoadedAt":"2026-12-05T03:00:02Z"
}
~~~

`cacheLoadedAt - sourceCommittedAt` trong ví dụ có thể mô tả **load lag sơ bộ** nếu clocks đủ tin cậy. Nhưng khi dùng Redis snapshot qua nhiều JVM hoặc CDN, không tự xem `generatedAt` là độ mới của database. Đáng tin hơn cho correctness là **so version/watermark nguồn** khi yêu cầu và đo thời gian publish/first correct serve theo pipeline.

**HTTP `Age`** là khái niệm HTTP caching của browser/CDN, không phải tuổi Redis entry hoặc Caffeine `expireAfterWrite`. Từng tầng phải được đo theo contract riêng.

## 21. Histogram, p50, p95, p99: tại sao trung bình không đủ?

Giả sử trong 1.000 lượt cache lookup có 990 lần mất 2 ms và 10 lần mất 500 ms:

\[
\bar t=\frac{990\cdot 2+10\cdot500}{1000}
=6.98\ \text{ms}.
\]

Trung bình gần 7 ms nghe có vẻ tốt, nhưng **1% requests** phải chờ 500 ms. Với một endpoint có SLA 100 ms, điều này đáng quan tâm.

Cần quan sát ít nhất:

| Số liệu | Ý nghĩa | Cảnh báo |
| --- | --- | --- |
| Count/rate | Bao nhiêu operations mỗi giây | Sample thấp khiến percentile dao động |
| Mean | Tổng duration / count | Che tail latency |
| p50 | Trung vị | Không thấy 1% outliers |
| p95 | 95% quan sát không vượt ngưỡng xấp xỉ | Không phản ánh tất cả timeout |
| p99/p99.9 | Tail latency | Cần bucket/resolution và đủ samples |
| Max | Lần cao nhất quan sát | Dễ bị noise/khung quan sát |
| Error/timeout rate | Phần thao tác không thành công | Đừng để exception bị loại khỏi timer |

**Đừng cộng p95 source + p95 Redis để suy p95 HTTP.** Các percentile của hai phân bố không có tính cộng như số trung bình; cùng một request có thể gặp các mức tail khác nhau. Muốn biết p95 end-to-end thì đo **trực tiếp** histogram end-to-end.

Với các timers, cần nêu rõ **đơn vị**: Micrometer dùng `Duration` và backend như Prometheus thường xuất duration theo **seconds**. Không vẽ dashboard ghi “milliseconds” rồi hiển thị số từ metric seconds mà chưa chuyển đổi.

## 22. Prometheus: histogram_quantile cho HIT p95 theo cache

Giả sử Micrometer Timer `app.cache.read.duration` đã bật histogram và được xuất ra Prometheus với tên tương ứng. Một truy vấn ví dụ:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, cache) (
    rate(app_cache_read_duration_seconds_bucket{
      outcome="hit",
      layer="l2"
    }[5m])
  )
)
~~~

Truy vấn này ước lượng **p95 của Redis L2 HIT reads**, gộp histogram buckets từ nhiều instances theo cache. Nếu muốn p99, thay `0.95` thành `0.99`. Cần xác nhận tên series, labels và bucket configuration thực tế: đoạn trên **không chạy được** nếu timer chưa publish histogram hoặc exporter đổi cách đặt tên.

Đếm rate theo outcome:

~~~promql
sum by (cache, outcome) (
  rate(app_cache_read_duration_seconds_count[5m])
)
~~~

Khi đọc dashboard:

- `histogram_quantile` trên classic histograms là **ước lượng theo buckets**; bucket quá thưa làm p99 kém chính xác.
- Gộp bằng `sum by (le,cache)` trước khi tính percentile để có phân bố toàn fleet. **Không lấy trung bình p99 của các JVM**.
- Không gộp HIT và MISS nếu mục tiêu là đo **HIT latency**.
- Không gộp Caffeine L1 và Redis L2 nếu hai hệ có RTT khác nhau.
- Khi traffic quá thấp trong khung 5 phút, quantile có thể nhiễu hoặc không có nghĩa.
- Những series có outcome `timeout` hoặc `error` cần xem riêng cả count và latency, không bị bỏ khỏi mẫu báo cáo availability.

Đặt mục tiêu SLO, ví dụ **p95 GET HIT Redis dưới một ngưỡng đã đo**, kết hợp **error rate và source QPS**. Một p95 tốt khi mọi Redis call bị circuit breaker bypass là số liệu không đủ để kết luận hệ thống khỏe.

## 23. Truy vấn các tầng không thể gộp thiếu điều kiện

Một dashboard đa tầng có thể có:

~~~text
L1 Caffeine HIT rate:         85% của requests tới L1
L2 Redis HIT rate:            70% của requests đã MISS L1
Source loader success rate:  99% của source load attempts
~~~

Nếu L1 nhận 10.000 logical lookups, **85% HIT** nghĩa 8.500 lượt trả từ L1, 1.500 lượt đi L2 (giả sử không có errors/bypass khác). Nếu L2 HIT 70% trên 1.500 lượt:

~~~text
L1 HIT:         8,500
L2 HIT:         1,050
Source-needed:    450
~~~

**Tỷ lệ đạt cache ở một trong hai tầng** theo mô hình này là:

\[
\frac{8500+1050}{10000}=95.5\%.
\]

Không tính `85%+70%=155%`, cũng không lấy trung bình hai tỷ lệ. L2 rate có **mẫu số chỉ những request tới L2**, vì thế cần kết hợp counters/rates có cùng thời gian và chính sách bypass.

Khi có stampede, `source-needed=450` không nhất thiết bằng 450 **source calls**: có thể coalescing giảm số load, hoặc retries/duplicate loaders tăng số attempts. Cần đo cả request paths và actual source calls.

## 24. Metric của load và refresh: nhìn cả số lượng, thời gian, lỗi

Hai job có thể cùng `refresh.duration p95=100ms` nhưng khác nhau:

~~~text
Job A: 1 refresh/giây, success 100%, 0 backlog.
Job B: 1000 refresh/giây, success 70%, 3000 tasks pending.
~~~

Phải ghép các chỉ số:

| Nhóm | Latency | Số lượng/tình trạng |
| --- | --- | --- |
| Read | HIT/MISS lookup p95/p99 | HIT/MISS/ERROR QPS |
| Write | Put completion p95/p99 | PUT/timeout/serialize failure rate |
| Load | DB/index load p95/p99 | Loader successes/failures/inflight |
| Refresh | Queue delay, execution, publish p95/p99 | Requested/started/succeeded/failed/inflight |
| Freshness | Source commit→first-correct-serve lag | Stale serve rate, age distribution |
| Resilience | Redis failover/reconnect duration | Breaker OPEN, retries, source fallback QPS |
| Capacity | Eviction/size and heap pressure | Entries, used memory, GC, churn |

**Đừng gọi cache healthy chỉ vì refresh time nhỏ**, nếu mỗi phút hàng trăm jobs thất bại hoặc bản mới chưa được công bố. Cần instrument **refresh outcomes, queue backlog và freshness age** để biết thực tế các users đang thấy phiên bản nào.

## 25. Tracing giúp chẩn đoán một request, không thay histogram

Một trace mẫu:

~~~text
http.server GET /products/{id}     184.0 ms
  auth.filter                       3.0 ms
  cache.read l1 / miss              0.3 ms
  cache.read l2 / miss              6.7 ms
  source.load                      162.0 ms
    db.pool.acquire                  9.0 ms
    db.query                        145.0 ms
    map.dto                           8.0 ms
  cache.write l2                   10.0 ms
  cache.write l1                    0.2 ms
  http.serialize                    1.8 ms
~~~

Đây là timeline **minh họa**. Spans có thể overlap hoặc có khoảng trống, nên không cộng durations vô điều kiện. Trace cho biết **một request chậm vì đâu**, còn histogram cho biết **phân bố toàn bộ traffic**.

Có thể đặt attributes:

~~~text
cache.name = "productById"
cache.layer = "l2"
cache.operation = "get"
cache.outcome = "miss"
cache.policy.version = "v4"
redis.command = "GET"
~~~

**Không đưa raw cache key, email, access token, search keyword, SQL bind values hay subjectRef vào spans**. Khi sampling chỉ lấy 1% traces, đừng suy p99 của toàn traffic bằng cách đếm tùy tiện các spans đã được chọn lọc. Dùng histogram phục vụ SLO, traces phục vụ drill-down và correlation qua trace ID.

## 26. Instrumentation overhead và cardinality

Instrumentation cũng có chi phí. Tạo meter cho từng raw key, thêm spans vào mỗi `Map.get` hoặc log mọi HIT có thể tự làm tăng latency và heap usage.

Thực hành:

1. Nhãn theo **cache family, operation, layer, outcome**, không theo key/user.
2. Chọn histogram buckets phù hợp SLO thay vì giữ hàng trăm buckets cho mọi timer.
3. Không log mỗi HIT ở mức INFO; dùng sampling/redaction trong điều tra.
4. Instrument **mỗi boundary một lần** để tránh double counting khi nhiều interceptors cùng bọc một `Cache.get`.
5. Kiểm tra metrics/spans tự động đã có từ Actuator/Observation trước khi thêm custom.
6. Xác minh CPU, allocations, GC và p95/p99 trước/sau bật instrumentation ở workload tương đương.
7. Nếu exporter không tạo `_bucket`, `histogram_quantile` sẽ không có dữ liệu dù Timer có count/sum.
8. Không dùng exception message hay SQL text chưa che làm metric labels.

**Một dashboard chi tiết không đáng giá nếu chi phí thu thập khiến cache và hệ thống giám sát bị quá tải.**

## 27. Đo độ mới và tính đúng đắn cùng latency

Một cache HIT trong 1 ms nhưng trả giá sản phẩm cũ vượt SLA vẫn là lỗi. Cần theo dõi đường source commit đến lúc các tầng cache không phục vụ bản trước:

~~~text
T0 DB commit product v8.
T1 Search index có v8.
T2 Redis key/invalidation hoặc generation g28 sẵn sàng.
T3 JVM Caffeine L1 hết phục vụ v7.
T4 CDN nếu có hết phục vụ v7.
T5 User observation nhận v8.
~~~

Các số đo:

\[
T_{\mathrm{index.lag}}=T1-T0,\quad
T_{\mathrm{L1.invalidation.lag}}=T3-T0.
\]

`T5-T0` là **độ trễ quan sát từ nguồn tới người dùng**, nhưng phải nêu cách đo và vấn đề clock skew nếu timestamps từ nhiều hosts. **Source version/index generation** và probes có kiểm soát thường đáng tin hơn suy từ vài timestamps không đồng bộ.

Tăng TTL có thể giảm MISS nhưng kéo dài stale period; giảm TTL tăng source QPS/loader latency. Cần đánh giá **latency, availability, freshness cùng nhau**, không chỉ p95 GET. Với dữ liệu giao dịch cần correctness mạnh, một cache HIT không thay nguồn quyết định có thẩm quyền.

Nếu không thể kiểm chứng version trên mọi HIT vì chi phí lớn, có thể dùng sampled verification/canary trong phạm vi được phép. Phải ghi rõ **số liệu stale-read là toàn bộ hay mẫu**.

## 28. Đặt SLO theo người dùng và phân bổ ngân sách

Một hợp đồng **giả định để học cách đo**:

- HTTP p99 không quá 250 ms ở workload đã định.
- Redis L2 HIT p95 không quá 10 ms.
- Cache lookup error rate không quá 0,5% ngoài cửa sổ bảo trì đã định.
- Source load p95 không quá 180 ms.
- Product public freshness lag không quá 60 giây sau publish.
- Khi Redis outage, source fallback QPS phải dưới capacity giới hạn và không sai quyền.

Một ngân sách cho một request MISS:

~~~text
Authentication/validation:    15 ms
Redis lookup:                  8 ms
DB source load:              130 ms
Redis write:                  12 ms
Mapping/HTTP response:        15 ms
Reserve:                      20 ms
Total modeled budget:        200 ms
~~~

Ở đây số stage cộng thành 200 ms **cho kịch bản tuần tự cụ thể**, không phải p95 HTTP. Không được cộng **p95 của Redis + p95 DB** để kết luận p95 end-to-end. Phải đo histogram request thực và xem trace khi chậm.

Nếu HTTP deadline 200 ms còn Redis command timeout 300 ms, request có thể bị chặn trước khi fallback. Instrument cả **timeout, pool wait, retries** để đánh giá thiết kế ngân sách.

## 29. Cảnh báo phải nêu tác động và nguyên nhân

| Tín hiệu | Điều có thể xảy ra | Xem thêm |
| --- | --- | --- |
| HTTP p99 và 5xx tăng | Người dùng chịu tác động | Traces và latency stage |
| Redis L2 TIMEOUT tăng | Cache unavailable | Reconnect/pool/queue |
| Source QPS tăng khi hit rate giảm | Cache cold, key churn, eviction | TTL, rollout, `maxmemory` |
| Source load p99 tăng | DB/search chậm | Pool wait, query plan |
| Cache write p95 tăng | SET/serialize/network chậm | Payload, pending commands |
| Refresh inflight/backlog tăng | Executor không theo kịp | Queue wait, loader errors |
| Refresh success giảm | Không nạp được value mới | Last-success age, freshness |
| Version mismatch tăng | Cache stale sau commit | Index/event/L1/CDN invalidation |
| Caffeine GC/heap tăng | Cache local quá lớn | Weight, evictions |
| Invalidations thất bại | Hệ có thể giữ bản cũ | Outbox lag, retry/reconciliation |

Alert cần điều kiện **số lượng request đủ lớn và khoảng thời gian đủ ổn định**. 1 trong 2 requests lỗi không mang cùng ý nghĩa với 10.000 trong 20.000. Với SLO quan trọng có thể dùng burn-rate nhiều cửa sổ; không phát cảnh báo chỉ vì một lần `p99>threshold`.

**Hit rate thấp không luôn là sự cố:** long-tail search hoặc cold start có thể hợp lý. Ngược lại, HIT 99% nhưng trả dữ liệu vượt quyền/độ mới vẫn là thất bại.

## 30. Unit test: verify bộ đếm và ranh giới timer

Bộ kiểm thử với `SimpleMeterRegistry` hoặc test registry nên gồm:

1. **HIT:** wrapper khác null, read timer outcome `hit` +1, không chạy loader.
2. **MISS:** `Cache.get` trả null wrapper, read timer `miss` +1, loader được đo riêng.
3. **Cached null:** wrapper tồn tại nhưng `wrapper.get()==null`, không tính MISS nhầm.
4. **Cache exception:** `finally` dừng timer và outcome `error`, không ghi NOT_FOUND.
5. **PUT success/error:** write timers có đúng outcome, không chồng vào read timers.
6. **Loader NOT_FOUND:** nguồn thành công trả null theo policy, không gán timeout thành not_found.
7. **Refresh future:** success/failure/rejection có count đúng; không dừng timer ngay khi enqueue.
8. **Không label nhạy:** metric tags không chứa key/email/token/keyword/digest.
9. **Spring proxy:** HIT có interceptor hoạt động, metric lookup tăng dù method body không chạy.
10. **Caffeine recordStats:** tests có bật statistics, hiểu count/load boundary.
11. **Histogram:** `_bucket/_count/_sum` có mặt khi exporter/config thích hợp, không chỉ Timer tồn tại.

Với fake clock cho TTL/age hoặc executor điều khiển refresh, phân biệt **đồng hồ mô phỏng nghiệp vụ** với timer đo thực thi; nếu metric clock không advance, zero-duration test không chứng minh instrument phản ánh latency thật.

## 31. Fault injection: latency phải phản ứng đúng với lỗi được tạo

| Kịch bản test trong môi trường cô lập | Lỗi được inject | Chỉ số kỳ vọng |
| --- | --- | --- |
| Redis GET trễ | Delay command reply qua test proxy | `cache.read` p95/p99 tăng, timeout có outcome riêng |
| TCP blackhole | Drop connect packets | Connect timeout, request deadline, fallback QPS |
| Pool exhaustion | Giữ hết các pool connections | Borrow wait tăng, GET chậm dù server command nhanh |
| Redis primary failover | Chuyển primary ở test Sentinel/Cluster | Driver errors, reconnect, recovery latency |
| SET ACK bị mất | Cho server xử lý nhưng giữ reply | Write timeout/unknown outcome, không khẳng định rollback |
| DB slow query | Delay loader | `source.load` p99 và end-to-end MISS p99 tăng |
| Hot key expiration | Cùng key bị nhiều callers đọc sau hết TTL | Inflight loaders, source amplification, caller wait |
| Refresh executor đầy | Block worker/test executor có kiểm soát | Refresh queue delay/inflight tăng |
| Refresh loader lỗi | Controlled exception | Refresh failures, last-success age/stale serve |
| Invalidation event mất | Chặn consumer trong test | Freshness/version mismatch và propagation lag tăng |
| Caffeine memory pressure | Đặt capacity nhỏ trong workload test | Evictions, L1 misses, L2/source QPS tăng |
| Redis outage toàn cụm | Test Redis unavailable | Cache ERROR, breaker OPEN, fallback có giới hạn |
| Mixed key schema rollout | Cùng lúc app v3/v4 trên test fleet | Cold misses, key cardinality, source load |

**Không tạo network partition hoặc chạy lệnh Redis blocking trên production** chỉ để quan sát. Dùng test cluster, proxy kiểm soát network và event/test clock. Race cases nên dùng barrier/latch để tái hiện thứ tự.

**Injection phải đúng stage:** TCP connection refused làm fail fast, không thay cho silent blackhole; pool exhaustion không đồng nghĩa Redis CPU chậm; loader exception không phải cache MISS bình thường. Dùng metrics để xác minh ranh giới đo đúng theo fault.

## 32. Case study: HIT cao nhưng HTTP p99 vẫn xấu

Một hệ thống có **8 Spring Boot replicas**, Caffeine L1, Redis L2 và database. Một cửa sổ quan sát giả định:

~~~text
HTTP p99:                      460 ms
L1 hit rate:                     85%
L2 hit rate trên L1 misses:      70%
Redis server execution p95:       1 ms
Redis client GET p99:           95 ms
Source DB load p95:            170 ms
Caffeine refresh failures:    tăng
~~~

**Cách đọc đúng:**

1. Nếu có 10.000 logical lookups, không có error/bypass và tỷ lệ cùng cửa sổ, L1 HIT khoảng 8.500; L2 nhận 1.500 lượt và HIT 1.050; còn 450 lượt cần nguồn.
2. Redis server execution p95 1 ms **không loại trừ** pool wait, client queue, network hay decoder khiến client GET p99 95 ms.
3. HTTP p99 460 ms **không thể suy ra** bằng cộng p95 source với p99 GET. Cần end-to-end histogram và trace đúng requests chậm.
4. Refresh failures tăng có thể gây thêm stale serves hoặc các lần nạp lại khi entry hết hạn, tùy policy.
5. Đường cache write có thể chậm do serialize/page size, cũng cần đo trước khi quy lỗi hoàn toàn cho DB.

**Kế hoạch tìm nguyên nhân:**

- So `cache.read{layer=l1}`, `cache.read{layer=l2}`, `source.load`, `cache.write`, `refresh.work` và HTTP latency trên cùng thời gian.
- Xem Redis pool wait/pending commands/retry, phân nhóm vùng và cache name.
- Kiểm tra DB SQL QPS, pool saturation, load concurrency và dữ liệu bị nạp trùng khi hot keys expire.
- Đối chiếu Caffeine `recordStats` với refresh failures, queue backlog và source version tuổi thực.
- Dùng tracing để xem cụ thể các HTTP requests ở tail, thay vì xem một cache HIT bình thường rồi suy rộng.
- Đặt TTL jitter/coalescing/bulkhead khi số liệu chỉ ra stampede; không chỉ tăng Redis timeout.
- Canary cải tiến với traffic tương đồng; so HTTP p95/p99, source QPS, cache errors, memory và stale-read trước/sau.

**Kết luận case:** cần cả **thời gian, số lượng, outcome, layer và freshness**. Một HIT rate duy nhất không giải thích tail latency.

## 33. Những anti-pattern khi quan sát hệ thống cache

| Anti-pattern | Vấn đề | Sửa thế nào |
| --- | --- | --- |
| Gọi mọi GET timer là Redis latency | Có thể gồm load, queue, mapping | Định nghĩa pure lookup hoặc get-or-load |
| Chỉ instrument business method `@Cacheable` | HIT có thể không chạy method body | Adapter/interceptor và HTTP metrics |
| Trộn HIT/MISS/ERROR p95 | Khác work paths, che lỗi | Histogram theo outcome/layer |
| Average p99 từ từng JVM | Quantile không cộng như mean | Gộp histogram buckets rồi tính percentile |
| Cộng p95 Redis và p95 DB | Không cho p95 HTTP | Đo end-to-end riêng |
| Chỉ nhìn latency trung bình | Che các outliers 1% | p95/p99 và error rate |
| Lấy Caffeine averageLoadPenalty làm GET p99 | Đó là mean load penalty | Timer cho HIT/MISS và loader |
| Xem SLOWLOG là mọi Redis latency | Không có client pool/queue/network | Driver + app-level timers |
| Dừng refresh timer khi enqueue | Bản mới có thể chưa được nạp | Completion/publish metrics |
| Gọi refresh success là dữ liệu đã mới tại mọi tầng | L1/CDN/index có thể cũ | Source watermark và stale lag |
| Gộp timeout vào MISS | Che cache outage, tăng source tải | Error riêng, fallback budget |
| Cộng L1 85% + L2 70% | Sai mẫu số | Conditional/multiplicative reasoning |
| Đưa raw key/user ID vào metric label | Cardinality/PII leak | Low-cardinality family/layer/outcome |
| Quá nhiều buckets/timers/spans | Instrumentation tự gây chậm | SLO-based buckets, bounded labels |
| Không đo cache put/eviction | Bỏ qua giá fill/dung lượng | Write/invalidate timers và size |
| Coi TTL là độ cũ tối đa từ DB commit | Index/Redis/L1/CDN có trễ | Freshness SLO end-to-end |
| Chỉ test Redis khỏe | Không thấy failover/retry storm | Fault injection cô lập |

## 34. Checklist thiết kế đo độ trễ cache

~~~yaml
# Phiếu thiết kế minh họa, không phải Spring Boot config chạy trực tiếp.
service: DATA_CACHING
chapter: Quan sát hệ thống
topic: Đo độ trễ đọc, ghi, nạp và làm mới
boundaries:
  read: cache-get-only-unless-explicitly-get-or-load
  write: completion-not-only-enqueue
  load: source-fetch-and-mapping-defined
  refresh: scheduled-started-loaded-published-distinguished
  invalidate: separate-from-write
metrics:
  units: consistent
  histograms: enabled-for-slo-critical-timers
  percentiles: computed-from-aggregated-buckets
  dimensions:
    - cache-family
    - cache-layer
    - operation
    - bounded-outcome
  neverLabel:
    - raw-cache-key
    - user-or-tenant-id
    - token-or-search-keyword
  counters:
    - hit-miss-error
    - loader-success-failure
    - refresh-success-failure
    - stale-serve
resilience:
  timeout: cache-error-not-cache-miss
  source-fallback-qps: bounded-and-measured
  stampede: track-coalesced-and-duplicate-loads
  breaker-and-connection-wait: monitored
freshness:
  source-watermark: when-needed
  refresh-publish-version: observable
  stale-budget: business-defined
backend:
  caffeineRecordStats: enabled-when-useful
  redisClientVsServer: measured-separately
  springCacheHits: verified-through-interceptor
quality:
  - no-double-counting
  - histogram-export-verified
  - bounded-label-cardinality
  - trace-sampling-reviewed
  - error-and-fault-injection-tested
  - before-after-comparison
~~~

Các câu hỏi cần trả lời trước triển khai:

1. Read timer chỉ đo lookup hay cả load?
2. Write timer dừng khi enqueue hay khi cache backend trả completion?
3. Loader timer thực đo DB query hay repository call có thể bị ORM cache?
4. Refresh đo từ trigger, executor start, source return hay publish?
5. Freshness theo TTL hay theo source watermark/commit version?
6. HIT của `@Cacheable` được đo ở đâu nếu method body bị bỏ qua?
7. Caffeine `recordStats` đã bật và không nhầm load mean với p99?
8. Redis client pool wait được phân biệt với server execution chưa?
9. Histogram buckets có được xuất ra, đủ phân giải cho SLO không?
10. Toàn fleet p99 được tính từ buckets aggregate hay average p99 JVM?
11. ERROR/timeout có bị nhầm vào MISS?
12. Có tách L1, L2, loader, refresh và fallback QPS?
13. Labels và traces đã tránh raw user/key/secret/keyword?
14. Đã inject Redis timeout, DB slow, hot-key stampede và refresh failure?
15. Sau instrumentation, CPU/GC/HTTP p99 có tăng bất thường?

## 35. Câu hỏi tự kiểm tra

1. Cache lookup latency khác cache-backed request latency thế nào?
2. Vì sao Redis GET 1 ms chưa chứng minh HTTP GET nhanh?
3. Phân biệt business write và cache write.
4. Một cache read MISS có thể phát sinh những spans nào?
5. Tại sao `ValueWrapper` khác null chứa null value không được tính MISS?
6. Đặt timer bên trong `@Cacheable` method có thể bỏ sót HIT như thế nào?
7. Source load duration và SQL query duration khác gì nhau?
8. Caffeine `averageLoadPenalty()` là mean hay p95/p99?
9. Vì sao `estimatedSize()` không là heap bytes chính xác?
10. Redis `SLOWLOG` không thấy các kiểu chờ nào ở client?
11. Async write enqueue khác completion ở đâu?
12. Redis SET timeout có chứng minh server chưa ghi dữ liệu không?
13. Phân biệt refresh eligibility, queue delay, execution và publish.
14. `refreshAfterWrite` có tự cập nhật mọi entry đúng mỗi 30 giây dù không access không?
15. Một read có thể nhận bản cũ trong lúc refresh bất đồng bộ không?
16. Freshness lag từ DB commit khác refresh execution duration ở đâu?
17. Vì sao Caffeine stats không đủ chứng minh toàn hệ thống có dữ liệu mới?
18. HIT 8.200, MISS 1.700, ERROR 100: hit rate trên successful lookups là bao nhiêu?
19. L1 HIT 85%, L2 HIT 70% của L1 misses: cả hai tầng HIT bao nhiêu nếu không errors?
20. Vì sao không cộng p95 Redis + p95 DB để suy p95 HTTP?
21. Mean khoảng 7 ms có thể che 1% queries mất 500 ms ra sao?
22. Tính `histogram_quantile(0.95, ...)` cần điều kiện gì?
23. Vì sao không được average p99 của nhiều JVM?
24. Chỉ có ba requests và không lỗi có đủ tin kết luận availability SLO không?
25. Những metric labels nào an toàn hơn raw key/user ID?
26. Vì sao timer dừng lúc enqueue refresh sẽ báo refresh nhanh giả?
27. Khi Redis outage, source QPS có thể thay đổi như thế nào?
28. Thiết kế fault injection phân biệt pool wait và Redis server latency.
29. Cache HIT cao nhưng stale-read vượt SLA có là thành công không?
30. Cần những metrics nào để biết p99 tăng từ Redis, loader hay refresh?
31. Làm sao kiểm thử HIT, MISS, cached null và exception đều được ghi đúng?
32. Hãy thiết kế dashboard cho cache nhiều tầng có rate, latency, errors, freshness và source cost.

## 36. Kết luận: đo cả đường đi, không chỉ một con số

**Đo độ trễ đọc, ghi, nạp và làm mới** là nền tảng của chương **Quan sát hệ thống** trong **DATA_CACHING**. Cần tách **cache lookup**, **cache put**, **source load** và **refresh lifecycle** vì từng thao tác có boundary, outcome, payload, đồng hồ và latency khác nhau. Với **Caffeine, Redis và Spring Cache**, phải biết metric xuất phát từ provider API, Redis driver, server, repository hay toàn HTTP request.

Hãy kết hợp **Micrometer timers/histograms, Caffeine stats, Redis client/server metrics và distributed tracing**. Phân tích p95/p99 theo layer và outcome, aggregate histograms đúng, không cộng percentile tùy tiện và không đưa key/người dùng vào metric labels. Theo dõi đồng thời **HIT/MISS/ERROR, write/load/refresh success, in-flight queue, source QPS, eviction, timeout và freshness lag**.

Một chiến lược cache chỉ thật sự có giá trị khi số liệu chứng minh **người dùng nhận phản hồi nhanh hơn, nguồn dữ liệu chịu ít tải hơn và kết quả vẫn đúng/đủ mới theo hợp đồng nghiệp vụ** — kể cả lúc Redis lỗi, database chậm hoặc refresh thất bại.

**Một phép đo tốt trả lời được không chỉ “mất bao lâu”, mà còn “đang chờ ở đâu, vì sao chậm và người dùng có nhận đúng phiên bản dữ liệu hay chưa”.**
