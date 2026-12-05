# So sánh cache-aside cục bộ với cache Redis dùng chung

> **Chương:** Thực hành tổng hợp  
> **Module:** DATA_CACHING

Một dịch vụ catalog chạy 8 Spring Boot instances cần đọc thông tin sản phẩm. Nhóm phát triển muốn giảm số lần truy vấn database và cải thiện p95. Lựa chọn đầu tiên là **Caffeine cache-aside trong từng JVM**: mỗi instance tự giữ một bản sao gần ứng dụng. Lựa chọn thứ hai là **Redis cache-aside dùng chung**: các instances cùng truy cập một cache từ xa. Cả hai đều có thể giảm tải nguồn, nhưng cách chúng phân phối dữ liệu, xử lý invalidation, chịu lỗi, dùng bộ nhớ và mở rộng khác nhau.

Khi chỉ chạy một JVM, Caffeine thường đơn giản, nhanh và ít phụ thuộc hạ tầng. Khi có nhiều instances, cache local tạo nhiều bản sao và có thể cho kết quả khác nhau giữa pods. Redis chia sẻ entry giữa các instances, nhưng thêm network hop, serialization, chi phí vận hành và một dependency chung. Lựa chọn không nên dựa vào câu “Redis nhanh hơn database” hoặc “local luôn nhanh hơn remote”; phải xét **reuse pattern, số instances, độ mới dữ liệu, chi phí source MISS, network latency, memory budget và hành vi khi cache mất**.

Bài **“So sánh cache-aside cục bộ với cache Redis dùng chung”** thuộc chương **Thực hành tổng hợp**, module **DATA_CACHING**. Module hướng tới thiết kế cache để giảm độ trễ và tải nguồn dữ liệu mà vẫn kiểm soát **tính đúng đắn, độ mới và dung lượng**; thực hành cache key, TTL, eviction, invalidation, chống cache stampede, cache phân tán, Caffeine, Redis, Spring Cache và đo hiệu quả vận hành.

Trong bài, ta xây cùng một luồng đọc sản phẩm theo ba cách: **Caffeine local cache-aside**, **Redis shared cache-aside**, và **Caffeine L1 + Redis L2**. Sau đó dùng cùng workload để so sánh và quyết định theo yêu cầu. Các số đo, tên service, key và cấu hình là ví dụ; phải hiệu chỉnh theo database, phiên bản Spring/Caffeine/Redis, topology và SLO của hệ thống thật.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích cache-aside và sự khác nhau giữa cache local trong JVM với cache Redis dùng chung.
2. Chọn đúng key/value contract, tenant scope, schema version và TTL cho hai kiểu cache.
3. Triển khai cache-aside với Caffeine và Redis bằng Spring Boot.
4. So sánh latency, hit rate, source QPS, memory, serialization, network và chi phí vận hành.
5. Hiểu invalidation trên một JVM, nhiều JVM và shared Redis sau khi source commit.
6. Phân biệt local single-flight với coordination giữa nhiều instances.
7. Thiết kế fallback khi cache timeout, eviction, failover hoặc toàn bộ keyspace cold.
8. Xây test có cùng fixtures/workload cho local, shared và hybrid cache.
9. Quyết định khi nào chỉ cần Caffeine, khi nào cần Redis và khi nào nên dùng hai tầng.
10. Ghi lại trade-offs, giới hạn consistency và guardrails trước khi triển khai.

## 2. Cache-aside là gì?

Cache-aside (lazy loading) để ứng dụng chủ động kiểm tra cache. Nếu có entry hợp lệ, ứng dụng trả value; nếu không, ứng dụng tải từ nguồn có thẩm quyền, xác nhận kết quả rồi ghi cache:

~~~mermaid
flowchart TD
    R[Read request K] --> C{Cache lookup}
    C -->|HIT hợp lệ| V[Return cached value]
    C -->|MISS| S[Load authoritative source]
    S -->|FOUND| P[Put value with TTL/version]
    P --> V
    S -->|ABSENT| A[Return not found; optional negative cache]
    S -->|ERROR| E[Return bounded error/fallback]
~~~

**Cache-aside là một pattern**, không phải một sản phẩm. Caffeine và Redis có thể đều được dùng theo pattern này:

- **Local Caffeine:** mỗi application instance có cache trong heap của chính JVM.
- **Shared Redis:** nhiều application instances truy cập cùng một Redis namespace/database/cluster.
- **Hybrid L1/L2:** mỗi instance kiểm Caffeine trước, rồi Redis, cuối cùng mới đến source.

Một cache miss không đồng nghĩa dữ liệu không tồn tại. Redis timeout cũng không phải miss; source timeout không phải business not-found. Luồng đọc cần phân biệt **HIT, MISS, ABSENT và ERROR** để không cache lỗi hạ tầng thành dữ liệu rỗng.

## 3. Hai topology chính

### Caffeine local cache-aside

~~~mermaid
flowchart TB
    U[Clients] --> LB[Load balancer]
    LB --> A[App A]
    LB --> B[App B]
    A --> CA[(Caffeine A)]
    B --> CB[(Caffeine B)]
    A --> DB[(Database)]
    B --> DB
~~~

Hai JVM có hai heap cache độc lập. Một lần warm ở A không tự làm B warm.

### Redis shared cache-aside

~~~mermaid
flowchart TB
    U[Clients] --> LB[Load balancer]
    LB --> A[App A]
    LB --> B[App B]
    A --> R[(Redis shared)]
    B --> R
    A --> DB[(Database)]
    B --> DB
~~~

Các JVM chia sẻ keyspace Redis, nhưng phụ thuộc network, Redis topology và serializer.

### Điều topology nói lên

Với Caffeine local, cache hit không cần network tới Redis và không phải serialize qua wire. Đổi lại, một key có thể được load nhiều lần ở nhiều JVM; invalidation cần tới từng local cache hoặc được kiểm soát bằng version/TTL.

Với Redis shared, một instance có thể tận dụng entry do instance khác đã nạp. Redis cũng là một điểm phụ thuộc chung: network latency, connection pool, Redis failover, memory policy và serialization trở thành phần của request path.

**Cả hai đều không tự đảm bảo consistency.** Local cache không tự nhận biết database commit; Redis shared cũng không tự invalidate khi source thay đổi. Cơ chế commit/invalidation/version phải được thiết kế riêng.

## 4. Bảng so sánh nhanh

| Tiêu chí | Caffeine local | Redis shared |
| --- | --- | --- |
| Vị trí | Heap của từng JVM | Redis process/cluster từ xa |
| HIT latency | Thường rất thấp, không có network hop | Có network round trip và decode |
| Chia sẻ giữa pods | Không tự chia sẻ | Có, cùng namespace/topology |
| Memory | Trừ vào heap ứng dụng | Dùng memory Redis riêng |
| Serialization | Thường object trong JVM | Phải serialize/deserialize |
| Eviction | Theo size/weight/expiry của Caffeine | Theo Redis maxmemory/TTL/policy |
| Cold start | Mỗi JVM tự warm | Shared entry có thể được pod khác dùng |
| Invalidation | Phải xóa mọi local copies hoặc gate bằng version | Xóa shared key, nhưng client/local copies khác vẫn có thể còn |
| Failure mode | JVM restart làm mất L1 | Redis/network outage ảnh hưởng nhiều instances |
| Coordination | Local per-key loading | Shared state; lock/lease nếu tự xây |
| Vận hành | Ít hạ tầng, theo dõi heap/GC | Cần vận hành Redis, replication, memory, network |
| Use case thường gặp | Dữ liệu hot, read-heavy, chấp nhận local staleness | Nhiều pods cần reuse cùng entries |

Các từ “thường” và “có thể” rất quan trọng: latency và throughput phụ thuộc phần cứng, kích thước value, network, serializer, cache provider, load và cách đo.

## 5. Xác định workload trước khi chọn

Giả sử dịch vụ catalog có:

~~~text
Application instances: 8
Read traffic: 4,000 requests/s
Hot product IDs: 20,000
Long-tail product IDs: 2,000,000
Product update rate: 150 updates/s
Product response size: median 2 KiB, p99 20 KiB
Source database: PostgreSQL
Freshness requirement: public catalog view may be stale up to 15 s
Read-your-writes: update API must return committed version
~~~

Đây là workload giả định để tính toán. Cần hỏi thêm:

- Một instance nhận bao nhiêu traffic? Load balancer có phân phối đều không?
- Key popularity có Zipf/hot-key skew không?
- Product detail có phụ thuộc locale, currency, tenant, permission hay pricing rule?
- Update một sản phẩm có ảnh hưởng danh sách/search/aggregate entries không?
- Redis ở cùng availability zone hay qua vùng mạng khác?
- Database có chịu được all-cold fallback không?
- Caffeine heap có đủ headroom mà không tăng GC pressure không?

**Không chọn Redis chỉ vì số application instances lớn**, và cũng không chọn Caffeine chỉ vì một HIT local nhanh hơn một Redis GET. Cần so reuse giữa instances với chi phí duy trì và invalidation.

## 6. Chọn key và value contract chung

Để so sánh công bằng, local và shared cache phải dùng cùng semantics:

~~~java
public record ProductKey(
    String tenantId,
    long productId,
    String locale
) {}

public record ProductView(
    long productId,
    String sku,
    String displayName,
    BigDecimal price,
    long sourceVersion
) {}
~~~

Key phải chứa mọi yếu tố làm thay đổi kết quả: tenant, product ID, locale và có thể currency, pricing policy, authorization scope, schema version. Không đưa raw access token/email vào key. Nếu một product view không phụ thuộc user permission thì nên cache một read model không cá nhân hóa và kiểm authorization riêng ở request boundary.

### Canonical key cho Redis

Không nối chuỗi tùy tiện bằng dấu phân cách nếu input có thể chứa chính dấu đó. Ví dụ một factory có length-prefix:

~~~java
@Component
public class ProductCacheKeyFactory {
    public String keyOf(ProductKey key) {
        String tenant = Objects.requireNonNull(key.tenantId());
        String locale = Objects.requireNonNull(key.locale());
        return "catalog:product:v3:"
            + tenant.length() + ":" + tenant + ":"
            + key.productId() + ":"
            + locale.length() + ":" + locale;
    }
}
~~~

Java String length ở đây đếm UTF-16 code units. Nếu nhiều ngôn ngữ/runtime cùng tạo key, hãy định nghĩa canonical byte encoding có version và test interoperability. Opaque identifiers/HMAC có thể giúp giảm lộ danh tính, nhưng không thay authorization hoặc erasure workflow.

### Value cần có metadata

Một shared cache value có thể được bọc:

~~~java
public record CacheEnvelope<T>(
    T value,
    long sourceVersion,
    Instant loadedAt,
    Instant hardDeadline,
    int schemaVersion
) {}
~~~

Local cache cũng nên dùng cùng contract nếu có yêu cầu version/freshness. Không reset `loadedAt` hoặc `hardDeadline` khi promote Redis value lên Caffeine; nếu không một entry đã cũ có thể được “trẻ hóa” qua từng tầng.

## 7. Đường đọc Caffeine local

Caffeine cung cấp cache in-process. Với cache-aside đơn giản:

~~~java
@Service
public class LocalProductReader {
    private final Cache<ProductKey, ProductView> cache;
    private final ProductRepository repository;

    public LocalProductReader(
            Cache<ProductKey, ProductView> cache,
            ProductRepository repository) {
        this.cache = cache;
        this.repository = repository;
    }

    public ProductView get(ProductKey key) {
        ProductView hit = cache.getIfPresent(key);
        if (hit != null) {
            return hit;
        }

        ProductView loaded = repository.findRequired(key);
        cache.put(key, loaded);
        return loaded;
    }
}
~~~

Đây là baseline để minh họa flow. Nó chưa coalesce concurrent MISS, chưa xử lý negative caching, version gate, cache errors hoặc invalidation. Không dùng nguyên xi cho production nếu những yêu cầu đó áp dụng.

### Per-key loading trong một JVM

Nếu muốn gộp các requests cùng key trong cùng Caffeine instance, API `cache.get(key, mappingFunction)` cung cấp atomic computation semantics theo key trong cache instance:

~~~java
public ProductView get(ProductKey key) {
    return cache.get(key, repository::findRequired);
}
~~~

Đây là local coordination. Với 8 JVM, mỗi JVM có thể có một computation cho cùng key; không suy ra chỉ có một database load toàn cụm. Mapping function cần nhanh vừa đủ, không gọi recursive cache operation không hợp lệ và phải propagate loader failure rõ ràng.

## 8. Đường đọc Redis shared

Với Spring Data Redis, có thể xây adapter rõ ràng để phân biệt cache miss với cache error:

~~~java
@Service
public class RedisProductReader {
    private final StringRedisTemplate redis;
    private final ObjectMapper objectMapper;
    private final ProductCacheKeyFactory keyFactory;
    private final ProductRepository repository;

    public RedisProductReader(
            StringRedisTemplate redis,
            ObjectMapper objectMapper,
            ProductCacheKeyFactory keyFactory,
            ProductRepository repository) {
        this.redis = redis;
        this.objectMapper = objectMapper;
        this.keyFactory = keyFactory;
        this.repository = repository;
    }

    public ProductView get(ProductKey key) {
        String redisKey = keyFactory.keyOf(key);
        String json = redis.opsForValue().get(redisKey);

        if (json != null) {
            return decode(json);
        }

        ProductView loaded = repository.findRequired(key);
        redis.opsForValue().set(
            redisKey, encode(loaded), Duration.ofSeconds(60));
        return loaded;
    }

    private ProductView decode(String json) {
        try {
            return objectMapper.readValue(json, ProductView.class);
        } catch (JsonProcessingException error) {
            throw new CacheValueException("Invalid product cache value", error);
        }
    }

    private String encode(ProductView value) {
        try {
            return objectMapper.writeValueAsString(value);
        } catch (JsonProcessingException error) {
            throw new CacheValueException("Cannot encode product cache value", error);
        }
    }
}
~~~

Đoạn code là skeleton: cần imports, cấu hình ObjectMapper/Redis serializer, exception types và policy xử lý lỗi phù hợp. Trong thực tế, không nên lặp code encode/decode ở mọi service; đóng gói thành adapter/provider. Quan trọng là Redis GET timeout **không được coi là null/MISS**. Skeleton ở trên để làm rõ happy path, nên phải bổ sung exception handling và source budget trước production.

### Redis shared không làm mọi request thành cache HIT

Redis chỉ chia sẻ entries đã được ghi. Khi key chưa có, một hoặc nhiều instances vẫn có thể cùng load database. Shared keyspace giúp pod B dùng value do pod A nạp, nhưng không tự đảm bảo distributed single-flight hoặc exactly-once loading.

## 9. Spring Cache: cùng service, đổi provider

Spring Cache abstraction cho phép đặt annotation tại service và cấu hình provider. Ví dụ:

~~~java
@Service
public class CachedProductReader {
    private final ProductRepository repository;

    public CachedProductReader(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "products",
        key = "@productCacheKeyFactory.keyOf(#p0)"
    )
    public ProductView find(ProductKey key) {
        return repository.findRequired(key);
    }
}
~~~

`ProductCacheKeyFactory` phải là Spring bean. Method phải được gọi qua Spring-managed proxy để caching advice chạy trong proxy mode; self-invocation bằng `this.find(key)` không đi qua proxy. Authorization/tenant checks bắt buộc phải chạy trước cached method, vì cache HIT có thể bỏ qua method body.

### Caffeine CacheManager

~~~java
@Configuration
@EnableCaching
public class LocalCacheConfiguration {
    @Bean
    public CacheManager cacheManager() {
        CaffeineCacheManager manager =
            new CaffeineCacheManager("products");
        manager.setCaffeine(Caffeine.newBuilder()
            .maximumSize(100_000)
            .expireAfterWrite(Duration.ofSeconds(60))
            .recordStats());
        return manager;
    }
}
~~~

Đây là cấu hình minh họa cho local Caffeine provider. Mỗi JVM tạo một `CacheManager` và một tập entries riêng. Khi chạy 8 pods, tổng capacity có thể gần **8 × maximumSize** entries nếu mỗi pod đạt giới hạn; `maximumSize(100_000)` không phải quota toàn cụm.

### RedisCacheManager

Với Spring Data Redis, một `RedisCacheManager` dùng Redis connection factory và cache configuration:

~~~java
@Configuration
@EnableCaching
public class SharedRedisCacheConfiguration {
    @Bean
    public RedisCacheManager redisCacheManager(
            RedisConnectionFactory connectionFactory) {
        RedisCacheConfiguration defaults =
            RedisCacheConfiguration.defaultCacheConfig()
                .entryTtl(Duration.ofSeconds(60))
                .disableCachingNullValues();

        return RedisCacheManager.builder(connectionFactory)
            .cacheDefaults(defaults)
            .build();
    }
}
~~~

Ví dụ thể hiện TTL và không cache null; cấu hình production cần chọn **key/value serializers**, key prefix/namespace, schema compatibility, Redis topology, error policy và metrics. API chi tiết có thể khác theo Spring Data Redis version. Không để nhiều ứng dụng không tương thích cùng ghi một namespace/value schema.

### Đổi provider không đổi mọi semantics

Hai `CacheManager` trên cùng có thể chạy `@Cacheable`, nhưng không có nghĩa:

- Local cache chia sẻ dữ liệu giữa pods.
- Redis cache có local in-process HIT latency.
- `sync=true` luôn tạo distributed lock.
- Serialization/TTL/eviction/invalidation giống nhau.
- Cache error được xử lý giống nhau nếu provider và `CacheErrorHandler` khác.

Test Spring integration phải chạy với đúng provider, không chỉ mock cache manager.

## 10. So sánh một request MISS/HIT qua hai provider

### Caffeine local, hai instances

~~~text
Request 1 -> App A:
  Caffeine A MISS -> Database FOUND P18 -> PUT Caffeine A.
Request 2 -> App A:
  Caffeine A HIT P18 -> no Redis/database.
Request 3 -> App B:
  Caffeine B MISS -> Database FOUND P18 -> PUT Caffeine B.
Request 4 -> App B:
  Caffeine B HIT P18.
~~~

Hai source loads có thể xảy ra dù requests 1 và 3 cùng key. Nếu load balancer luôn gửi request về A, ta có thể không nhận ra vấn đề này trong test một pod.

### Redis shared, hai instances

~~~text
Request 1 -> App A:
  Redis MISS -> Database FOUND P18 -> PUT Redis.
Request 2 -> App A:
  Redis HIT P18 -> no database.
Request 3 -> App B:
  Redis HIT P18 -> no database.
Request 4 -> App B:
  Redis HIT P18 -> no database.
~~~

Trong luồng tuần tự, shared Redis giúp App B dùng value do A đã nạp. Nhưng nếu A và B cùng nhận cold MISS đồng thời, cả hai vẫn có thể gọi source trừ khi có coordination/single-flight phù hợp.

### So sánh latency có điều kiện

| Path | Local Caffeine | Shared Redis |
| --- | --- | --- |
| Warm HIT | Heap lookup + value return | Network round trip + decode |
| Cold MISS | Source load + local PUT | Redis GET + source load + Redis SET |
| Pod B sau A warm | B có thể MISS | B có thể Redis HIT |
| Redis outage | Không ảnh hưởng trực tiếp local HIT | Remote cache error; fallback/error |
| JVM restart | Mất local entries | Shared entries vẫn có thể còn |

Đây là cấu trúc path, không phải cam kết số mili giây. Local HIT vẫn có thể bị GC/scheduler contention; Redis HIT có thể nhanh nếu network/Redis gần và serializer hiệu quả.

## 11. Hybrid: Caffeine L1 + Redis L2

Khi cần local HIT nhanh và reuse giữa pods, có thể dùng hai tầng:

~~~mermaid
flowchart TD
    Q[Read request] --> A{Caffeine L1}
    A -->|HIT and fresh| R[Return]
    A -->|MISS or stale| B{Redis L2}
    B -->|HIT and valid| P[Promote to L1 preserving metadata]
    P --> R
    B -->|MISS| S[Authoritative source]
    B -->|ERROR| F[Bounded fallback or explicit error]
    S -->|FOUND| W[Write L2 and L1]
    W --> R
    S -->|ABSENT| N[Not found by domain contract]
    S -->|ERROR| E[Propagate/approved fallback]
~~~

Hybrid có thể giảm Redis GET cho những keys hot trong từng pod, đồng thời chia sẻ kết quả đã nạp giữa pods. Nhưng nó cũng có **nhiều bản sao hơn và invalidation khó hơn**: Redis DEL không tự xóa Caffeine của mọi JVM.

### Đừng giả định CompositeCacheManager là L1/L2

`CompositeCacheManager` chọn một cache phù hợp từ danh sách cache managers; nó không mặc nhiên thực hiện chuỗi lookup “Caffeine MISS → Redis HIT → promote Caffeine”. Muốn có pipeline hai tầng, cần một adapter/cache implementation thực sự định nghĩa:

1. L1 lookup.
2. L1 MISS → L2 lookup.
3. L2 HIT → kiểm version/freshness rồi promote L1.
4. L2 MISS → source load.
5. Source FOUND → write L2 và L1 theo policy.
6. Invalidation/reconciliation trên mọi tầng.

Test phải gọi **đúng adapter production**, không dựng mô hình hai tầng trong tài liệu nhưng triển khai chỉ có một cache manager.

## 12. Khi nào Caffeine local phù hợp?

Caffeine thường là lựa chọn tốt khi:

- Data read-heavy, key hot lặp lại trong **cùng một instance**.
- Dữ liệu nhỏ/vừa, immutable và có thể stale trong khoảng được định nghĩa.
- Không cần các pods thấy cùng một cache entry ngay lập tức.
- Chi phí Redis network/operations lớn hơn lợi ích chia sẻ.
- Có thể xử lý invalidation local bằng event/version hoặc chấp nhận TTL bound.
- Heap/GC budget đã đo và có capacity/weight limit.

### Ví dụ phù hợp

Feature flags công khai ít đổi, metadata sản phẩm theo locale hoặc danh mục tham chiếu có thể cache local ngắn hạn nếu policy cho phép. Request vào pod A hưởng L1; pod B có thể phải warm riêng nhưng source query rẻ/được giới hạn.

### Dấu hiệu Caffeine local chưa phù hợp

- Mỗi pod nạp cùng tập value lớn, lãng phí heap.
- Một write cần mọi pods ngừng dùng value cũ gần như ngay lập tức.
- Dataset vượt headroom heap hoặc gây GC pauses.
- Repeated cold starts làm database quá tải.
- Traffic phân bố rất lệch: một pod hot, pod khác cold.

Có thể vẫn dùng Caffeine với version gate/event invalidation, nhưng phải tính cả chi phí và độ phức tạp đó.

## 13. Khi nào Redis shared phù hợp?

Redis shared thường đáng cân nhắc khi:

- Nhiều instances cần reuse cùng một hot dataset.
- App restart/autoscale không nên làm mọi pods mất cache cùng lúc.
- Object graph lớn hoặc không phù hợp giữ lặp trong heap từng JVM.
- Cần keyspace chung cho nhiều service/worker có contract schema rõ.
- Có năng lực vận hành Redis: memory, replication, failover, network, ACL/TLS, backup/persistence nếu cần.
- Độ trễ Redis/network nằm trong ngân sách request.

### Ví dụ phù hợp

Một catalog chạy nhiều pods và cùng đọc 20.000 product keys phổ biến. Nếu Redis shared đã warm, pod mới có thể dùng entries hiện có mà không query lại toàn bộ database.

### Dấu hiệu Redis shared chưa phù hợp

- Service chỉ có một instance, dữ liệu rất nhỏ và local hit đủ tốt.
- Redis round trip lớn hơn chi phí source query.
- Cache value lớn, serializer/network tốn CPU và băng thông.
- Redis là dependency có availability thấp hơn hoặc khó vận hành hơn source.
- Source fallback không có budget nên Redis outage có thể làm database sập.

Redis không phải “database thứ hai” mặc định cho mọi read model. Nếu cần durable state, transaction semantics hoặc strong consistency, hãy đánh giá data store phù hợp thay vì mở rộng vai trò cache một cách ngẫu nhiên.

## 14. TTL và expiration trên local so với Redis

Cả hai provider đều hỗ trợ expiration, nhưng clock và lifecycle khác nhau:

| Khía cạnh | Caffeine | Redis |
| --- | --- | --- |
| Thời gian | Ticker monotonic của process | TTL do Redis server quản lý |
| Expire after write | Tính từ lần put/write | Tính từ lần set/expire |
| Expire after access | Có thể refresh idle deadline | Phải cấu hình/tự refresh nếu muốn |
| Kiểm thử | Inject Ticker dễ deterministic | Server-side TTL cần integration/polling |
| Mất process | Entries mất cùng JVM | Keys có thể còn sau app restart |
| Cleanup | Maintenance/lazy visibility | Expiration và memory reclamation theo server |

TTL 60 giây chỉ giới hạn thời gian entry được phép tồn tại theo cache policy. Nếu dữ liệu đã bị revoke/update mà không có invalidation, request vẫn có thể đọc stale value trong phần lớn TTL. Nếu request cần source version mới hơn, phải kiểm version/generation thay vì tin TTL.

### TTL khác nhau cho từng loại value

| Dữ liệu | Ví dụ policy | Điều cần cân nhắc |
| --- | --- | --- |
| Public product description | TTL 30–120 s | Update event và stale grace |
| Inventory/availability | TTL ngắn hoặc version gate | Không bán quá tồn kho theo contract |
| Payment/order status | Stronger freshness/read-your-writes | Tránh stale status sau commit |
| Negative lookup | TTL ngắn hơn positive | INSERT phải invalidate |
| Static reference data | TTL dài hơn | Version/schema rollout |

Các khoảng trên chỉ là ví dụ; policy phải đến từ yêu cầu nghiệp vụ.

### Jitter để tránh đồng loạt hết hạn

Nếu nhiều pods nạp cùng key trong cùng thời điểm và dùng TTL cố định, entry có thể hết hạn gần như đồng loạt. TTL jitter phân tán expiration:

~~~java
Duration ttlWithJitter(
        Duration base,
        int jitterPercent,
        RandomGenerator random) {
    long baseMillis = base.toMillis();
    long spread = baseMillis * jitterPercent / 100;
    long offset = random.nextLong(-spread, spread + 1);
    return Duration.ofMillis(Math.max(1, baseMillis + offset));
}
~~~

Đây là helper minh họa; cần giới hạn jitter sao cho **không vượt hard freshness deadline**. Với Caffeine, có thể tạo policy per-entry/custom expiry; với Redis, set TTL theo từng write. Không dùng jitter để kéo dài dữ liệu nhạy cảm quá hạn.

## 15. Eviction và capacity: heap local hay memory shared?

### Caffeine

- `maximumSize` giới hạn số entries, không phải chính xác byte heap.
- `maximumWeight` kết hợp `weigher` giúp ước lượng chi phí entry khác nhau.
- Object graph Java có overhead ngoài serialized payload.
- GC pauses/retained heap cần đo trong ứng dụng thật.
- Mỗi JVM có capacity riêng; tổng cache footprint tăng theo số instances.

Ví dụ cấu hình:

~~~java
Cache<ProductKey, ProductView> cache =
    Caffeine.newBuilder()
        .maximumWeight(64L * 1024 * 1024)
        .weigher((ProductKey key, ProductView value) ->
            estimateWeight(value))
        .expireAfterWrite(Duration.ofSeconds(60))
        .recordStats()
        .build();
~~~

`estimateWeight` là hàm ứng dụng phải triển khai và kiểm chứng. Weight không phải phép đo heap chính xác; profile heap/JFR và GC vẫn cần thiết.

### Redis

Redis có `maxmemory` và các eviction policies như `allkeys-lru`, `allkeys-lfu`, `volatile-ttl`, `noeviction` (chi tiết và hỗ trợ tùy phiên bản/configuration). Khi memory pressure xảy ra, keys có thể bị evict theo policy. Với `noeviction`, writes có thể bị từ chối thay vì tự xóa keys.

Phải đo:

- `used_memory`, memory headroom, fragmentation và replication overhead.
- `evicted_keys`, expired keys, rejected writes/OOM errors.
- Key cardinality, average/p95 value size, serialization bytes.
- TTL distribution và churn do PUT/DELETE.
- Redis memory khi rolling deployment có v2/v3 namespaces cùng tồn tại.

### Capacity không đồng nghĩa cache hit rate

Một local cache có 95% hit nhưng chiếm 2 GiB heap mỗi pod và tăng GC pause có thể kém hơn Redis shared với 90% hit. So sánh cần tính **chi phí tổng**: memory, CPU, network, database load, operations và correctness.

## 16. Invalidation khi source thay đổi

Cache-aside không tự đồng bộ với source. Một write có thể làm value đã cache trở nên stale:

~~~mermaid
sequenceDiagram
    participant W as Writer
    participant DB as Database
    participant C as Cache
    participant R as Reader
    R->>C: GET product:42
    C-->>R: P18
    W->>DB: UPDATE product to P19
    DB-->>W: COMMIT
    W->>C: EVICT or publish version 19
    R->>C: GET product:42
    C-->>R: MISS
    R->>DB: Load current snapshot
    DB-->>R: P19
    R->>C: PUT P19
~~~

**Invalidate sau commit** là nguyên tắc cơ bản: nếu xóa cache trước commit rồi transaction rollback, lần đọc tiếp theo có thể load old source value; tùy timing, nó có thể được cache trở lại. Nhưng chỉ gọi Redis DEL sau commit cũng chưa đủ cho Caffeine L1 ở các pods khác.

### Local Caffeine invalidation

Trong một JVM, có thể gọi `cache.invalidate(key)` sau commit. Nhưng writer ở App A chỉ xóa local cache A; App B/C/D vẫn có bản sao. Các lựa chọn:

1. TTL ngắn đủ với eventual consistency window.
2. Broadcast invalidation event tới từng JVM.
3. Durable event/outbox và consumer checkpoints/reconciliation.
4. Version/generation gate để từ chối entries cũ dù event đến trễ.

Pub/Sub fire-and-forget có thể mất message khi subscriber offline; không dùng một event volatile làm guarantee duy nhất nếu freshness contract nghiêm ngặt.

### Redis shared invalidation

Redis keyspace chung giúp một DEL tác động tới entry shared, nhưng:

- Caffeine L1 ở từng JVM vẫn có thể giữ value cũ.
- Một loader đang chạy có thể ghi lại value cũ sau DEL.
- Redis Cluster/replica/read routing có thể ảnh hưởng thời điểm nhìn thấy write/invalidation.
- Derived query/search/list caches không nhất thiết nằm dưới cùng key.

Với hybrid, cần invalidation tới cả L1 và L2 hoặc version gate chung.

## 17. Race: loader cũ ghi lại value sau invalidation

Một lỗi thường gặp:

~~~text
T1 App A reads source P18 on cache miss.
T2 App B commits P19.
T3 App B invalidates Redis key.
T4 App A finishes late and SETs P18.
T5 Next request gets stale P18.
~~~

Cache-aside kiểu `GET → load → SET` không tự chống race này. Một giải pháp là versioned immutable keys:

~~~text
product:42:v18 -> P18
product:42:v19 -> P19
product:42:current -> version 19
~~~

Hoặc dùng conditional publication/fencing so sánh generation trước khi ghi. Client-side GET generation rồi SET value là hai thao tác riêng, có thể race; cần atomic compare-and-set/Lua/transaction phù hợp topology hoặc một thiết kế version key an toàn.

### Kiểm thử deterministic

1. Chặn loader A **sau khi đã đọc P18**, trước cache PUT.
2. App B commit P19 và công bố generation 19.
3. Release loader A để thử ghi P18.
4. Request có `minVersion=19` phải không nhận P18.
5. Xác minh current pointer/version vẫn là 19 và stale value không thể được chọn.

Không dùng `Thread.sleep` để hy vọng race xảy ra. Dùng barriers/latches và deadline; test phải xác minh loader thực sự đã đọc P18 trước commit.

## 18. Chống cache stampede: phạm vi local và distributed

### Local single-flight với Caffeine

`cache.get(key, mappingFunction)` có thể gộp computation cho cùng key trong **một Caffeine cache instance**. Nếu 100 requests cùng pod A miss, loader có thể chỉ chạy một lần cho key đó theo API semantics. Pod B có Caffeine instance khác và có thể cùng chạy một loader.

### Shared Redis không tự gộp loader

Nếu App A/B cùng thấy Redis MISS, cả hai có thể gọi database rồi cùng SET. Redis shared chỉ chia sẻ value sau khi ghi; không tự tạo distributed single-flight.

### Các lựa chọn distributed coordination

- Chấp nhận duplicate loads nếu source đủ rẻ và có global source budget.
- Distributed lease/lock có owner token, TTL, bounded wait, renewal và fencing.
- Shared in-flight result/future với lifecycle và cleanup rõ.
- Stale-while-revalidate khi business cho phép, nhưng phải có hard deadline.

Không xây distributed lock chỉ để tránh vài duplicate queries nếu chi phí lock/operational risk cao hơn. Một lock hết hạn trong lúc loader vẫn chạy có thể tạo hai owners; **fencing/version checks** cần ngăn owner cũ publish muộn.

### Hot key và wide-key storm

| Loại | Hiện tượng | Cơ chế |
| --- | --- | --- |
| Hot-key stampede | Nhiều requests cùng key miss | Per-key single-flight/lease |
| Wide-key miss storm | Nhiều keys khác nhau cùng cold | Global source rate/concurrency limit |
| TTL wave | Nhiều keys hết hạn cùng lúc | TTL jitter, refresh-ahead, staged warm |
| Retry storm | Cache/source errors khiến retries tăng | Overall deadline, backoff, circuit/bulkhead |

Local single-flight không bảo vệ database khi hàng chục nghìn unique keys cùng miss. Phải có budget toàn cụm hoặc chia quota local bảo thủ theo số instances tối đa.

## 19. Xử lý lỗi: local và shared khác nhau

| Sự cố | Caffeine local | Redis shared |
| --- | --- | --- |
| App JVM restart | L1 mất | Redis entries có thể còn |
| Redis/network down | Không ảnh hưởng trực tiếp local-only path | GET/PUT có thể lỗi |
| Heap pressure | GC/eviction trong JVM | Không trực tiếp tăng Redis memory |
| Redis memory full | Không áp dụng | Eviction hoặc write error theo policy |
| Một pod cold | Chỉ pod đó source-load | Pod có thể HIT shared Redis |
| Tất cả pods cold | Nhiều local misses | Shared entries có thể vẫn warm |
| Cache value corrupt | Entry local cần loại bỏ | Deserialize/error/quarantine |

### Policy cache GET failure

Với best-effort data cache, ứng dụng có thể bỏ qua Redis GET error và load source **nếu còn source permits/deadline**. Khi DB đã quá tải, trả lỗi có kiểm soát tốt hơn flood source. Không chuyển Redis timeout thành `null` rồi trả 404.

### Policy cache PUT failure

Source load thành công nhưng Redis SET fail: có thể trả source value nếu cache là best-effort và authorization/consistency đã đạt. Ghi metric PUT failure; không retry vô hạn.

### Policy invalidation failure

DB đã commit P19 nhưng Redis DEL hoặc L1 invalidation fail có nguy cơ stale read. Không xử lý giống PUT failure. Cần durable retry/outbox, version gate, alert và reconciliation.

### Local cache vẫn có thể phục vụ khi Redis down?

Trong hybrid, Caffeine L1 HIT chỉ được dùng nếu value còn hợp lệ theo hard deadline/sourceVersion/authorization. Redis outage không làm stale L1 tự nhiên trở thành fresh. Với payment/permission/inventory, có thể phải fail closed hoặc kiểm nguồn; với public catalog, stale grace có thể được chấp nhận theo policy.

## 20. Consistency: chọn hợp đồng trước khi chọn provider

| Yêu cầu | Local Caffeine | Redis shared | Thiết kế bổ sung có thể cần |
| --- | --- | --- | --- |
| Eventual freshness vài chục giây | TTL/version phù hợp | TTL/version phù hợp | Invalidation best effort/reconcile |
| Pods nhanh chóng thấy update | Broadcast/event/version | Shared key update | L1 invalidation, generation gate |
| Read-your-writes | Local stale có thể còn | Redis stale/read route có thể còn | minVersion/source watermark |
| Không phục vụ quyền đã revoke | L1 ALLOW rất rủi ro | Redis replica/value cũ cũng rủi ro | Authoritative auth gate/fail closed |
| Transactional state | Không phù hợp làm source | Không phù hợp làm source | Database/transactional store |

**Redis shared không tự biến cache thành strongly consistent.** Nếu app đọc replica lag, dùng local L1 hoặc event mất, vẫn có thể thấy dữ liệu cũ. Với yêu cầu tức thời, phải xác định linearization point và đường kiểm tra authoritative state.

### Version gate

Một request có `minVersion=19` không được nhận value version 18 chỉ vì TTL còn hạn. Envelope có `sourceVersion` cho phép reject stale cache entry và load từ primary/watermark phù hợp hoặc trả lỗi tạm thời nếu không thể xác minh.

### Quyền truy cập

Không cache `ALLOW` rồi bỏ qua authorization ở cache HIT nếu quyền có thể bị thu hồi. Đưa auth check ra facade chạy trước cache lookup hoặc dùng policy epoch/version đủ mới; fail closed khi không thể xác minh theo contract. Shared Redis không giải quyết stale permission nếu entry chưa bị xóa.

## 21. Độ phức tạp invalidation tăng theo số tầng

| Thiết kế | Số bản sao chính | Công việc invalidation |
| --- | --- | --- |
| Local only, 1 JVM | Một heap | Invalidate local |
| Local only, N JVM | N heaps | Broadcast tới N instances hoặc version/TTL |
| Redis only | Shared Redis | Invalidate shared keys, derived entries |
| Caffeine + Redis | N heaps + shared Redis | Shared invalidation + mọi L1 + late loader |

Nếu dùng local cache ở nhiều pods, cần biết pods nào nhận event. Nếu dùng Redis shared, cần biết Redis key/namespace nào bị ảnh hưởng. Hybrid cần cả hai. Với query result phụ thuộc nhiều records, invalidation theo entity ID đơn lẻ có thể không tìm được cached lists/aggregates đã chứa dữ liệu đó; dùng dependency index, group generation hoặc TTL có giới hạn.

### Outbox sau commit

Khi write database và publish invalidation event, một pattern bền hơn là ghi outbox event trong cùng transaction với source change, sau đó relay retry tới Redis/L1 consumers. Event có ID/version để consumer idempotent và xử lý out-of-order. Pub/Sub thuần túy không replay event đã bỏ lỡ; cần durable log/checkpoint hoặc reconciliation.

## 22. Mô hình tải nguồn và hit rate có điều kiện

Gọi:

- \(Q\): requests/s tới read adapter.
- \(h_1\): Caffeine L1 hit probability.
- \(h_2\): Redis L2 hit probability **trên những requests đã L1 miss và thật sự lookup L2**.
- \(m\): source loader executions trung bình cho mỗi L2 miss, trước khi xét source fan-out.

Với hybrid L1 → L2 → source:

\[
Q_{\mathrm{Redis\ lookup}}\approx Q(1-h_1)
\]

\[
Q_{\mathrm{source}}\approx Q(1-h_1)(1-h_2)m
\]

Hai công thức bỏ qua cache error, bypass, retries và nguồn cần kiểm tra mỗi request (ví dụ authorization). Khi có những nhánh đó, phải tính từ trace/metrics thực.

### Ví dụ tính toán

~~~text
Q = 4,000 requests/s
L1 Caffeine hit h1 = 0.75
L2 Redis conditional hit h2 = 0.80
Average source loader executions per miss m = 1

Redis lookups = 4,000 * (1 - 0.75) = 1,000/s
Source loads = 1,000 * (1 - 0.80) = 200/s
~~~

Nếu dùng Caffeine local-only với cùng \(h_1=0.75\), source loads có thể gần 1.000/s trong mô hình đơn giản. Redis shared có thể hạ xuống 200/s nhờ pod khác đã warm, nhưng phải trả thêm Redis lookups và vận hành L2.

Nếu Redis L2 cold (\(h_2=0\)), source load trở lại khoảng 1.000/s khi L1 còn warm. Nếu L1 cũng cold, source load tiềm năng gần 4.000/s trước coalescing và admission. **Đây là lý do phải benchmark cold cache**, không chỉ warm hit.

## 23. So sánh latency theo đường thực thi

Đặt \(t_1\) là L1 lookup time, \(t_2\) Redis lookup/decode, \(t_s\) source load, \(t_p\) cache put. Với path tuần tự đơn giản:

\[
\mathbb{E}[T_{\mathrm{hybrid}}]\approx
t_1+(1-h_1)t_2+(1-h_1)(1-h_2)(t_s+t_p)
\]

Với local-only:

\[
\mathbb{E}[T_{\mathrm{local}}]\approx
t_1+(1-h_1)(t_s+t_{p1})
\]

Với Redis-only:

\[
\mathbb{E}[T_{\mathrm{redis}}]\approx
t_2+(1-h_2)(t_s+t_{p2})
\]

Đây là mô hình trung bình cho path tuần tự, không dự đoán p95/p99, queueing hoặc overlap. Trong thực tế cần đo latency distribution riêng cho **L1 HIT, Redis HIT, source MISS, cache ERROR và fallback**.

### Ví dụ số minh họa

~~~text
L1 lookup/decode: 0.2 ms
Redis GET + decode: 2.5 ms
Source load: 40 ms
L1 hit: 75%
L2 conditional hit: 80%

Local-only average lookup component:
  0.2 + 0.25 * 40 = 10.2 ms

Redis-only average lookup component (h2=0.80):
  2.5 + 0.20 * 40 = 10.5 ms

Hybrid average lookup component:
  0.2 + 0.25 * 2.5 + 0.25 * 0.20 * 40
  = 2.825 ms
~~~

Ví dụ giả định source path giống nhau, không tính PUT/serialization details và không có queueing. **Không dùng phép tính này để tuyên bố hybrid luôn nhanh hơn**: local hit ratio, Redis network, source latency và L2 hit conditional thực tế quyết định kết quả.

### p99 không thể suy từ average

Nếu 95% requests L1 HIT trong 0,2 ms nhưng 5% requests MISS và chờ database 400 ms, p95 có thể chạm nhánh MISS tùy phân vị chính xác và phân bố thực. Phải đo p95/p99 theo từng path và toàn endpoint. Không lấy weighted average của p99 mỗi tầng để tính p99 tổng.

## 24. Đo Caffeine, Redis và source bằng cùng workload

Một benchmark công bằng cần ít nhất bốn cấu hình:

| Run | Cache | Topology | Câu hỏi |
| --- | --- | --- | --- |
| A | Off | Source only | Baseline query cost và DB capacity |
| B | Caffeine | Local per JVM | Local reuse và heap cost |
| C | Redis | Shared L2 | Cross-pod reuse và network cost |
| D | Caffeine + Redis | L1/L2 | Incremental benefit và invalidation cost |

### Workload phải tương đương

- Cùng dataset, query shape, DB indexes và connection pool.
- Cùng request rate, concurrency, tenant/key popularity và payload size.
- Cùng auth/version checks và response semantics.
- Ghi rõ warm-up duration, measurement window và background tasks.
- Test hot-key, long-tail, empty/negative keys và high-cardinality queries.
- Tách cache warm, cache cold, L1 cold/L2 warm và Redis unavailable.
- Không để một run chỉ nhận hot traffic còn run khác nhận toàn bộ cold traffic.

### Metrics bắt buộc

| Metric | Local Caffeine | Redis shared | Source |
| --- | --- | --- | --- |
| Hits/misses/errors | Per JVM | Shared/provider/client | N/A |
| Lookup latency | Heap lookup | Network + server + decode | N/A |
| Load count | Per JVM | Per app/aggregate | Actual source executions |
| Entry count/size | Per JVM heap estimate | Redis keys/memory | N/A |
| Evictions/expiry | Caffeine stats | Redis evicted/expired | N/A |
| CPU/GC | App JVM | Redis + app serializer | DB CPU/IO |
| Network bytes | Minimal cache wire traffic | Redis request/response | DB traffic |
| p50/p95/p99 | By path | By path | Query/pool spans |
| Stale/version rejects | Local values | Shared values | Source watermark |

Không gắn raw key, tenant ID hoặc PII vào metric labels. Dùng cache region, result type, operation, provider, outcome và query shape có cardinality được kiểm soát.

## 25. Đo source path riêng để tránh “hit rate che query”

Khi dùng Spring Cache, method body được skip trên HIT. Vì vậy cần hai nhóm metric:

1. **Cache lookup:** hit/miss/error, provider, key namespace/region.
2. **Source loader:** invocations, duration, exception category, query count và DB resource.

Ví dụ với Micrometer:

~~~java
Timer.Sample sample = Timer.start(registry);
String outcome = "success";
try {
    return repository.findRequired(key);
} catch (RuntimeException error) {
    outcome = "error";
    throw error;
} finally {
    sample.stop(registry.timer(
        "product.source.load",
        "outcome", outcome,
        "queryShape", "product_by_tenant_id"));
}
~~~

Snippet cần imports và `MeterRegistry` được inject. Tags phải là tập giá trị nhỏ, không đưa product ID hoặc customer ID vào metric labels.

### Số lần repository method không phải số SQL statements

Một method `findRequired` có thể chạy N+1 queries, join nhiều bảng hoặc gọi API khác. Kết hợp:

- JDBC/DataSource instrumentation để đếm statements.
- DB query statistics/fingerprints để đo total execution.
- Pool acquisition time để tách chờ connection khỏi query.
- Trace spans để ghép request → cache → source → mapping → response.

Một cache hit rate 99% có thể che một source path vẫn chạy 51 SQL statements trên mỗi MISS. Hãy đo cả **chi phí mỗi MISS** và **tần suất MISS**.

## 26. Memory, network và tổng chi phí

### Local Caffeine cost

Mỗi pod giữ object graph Java riêng. Nếu 8 pods cùng giữ 100.000 entries, footprint tổng có thể gần 8 lần một instance trong trường hợp các cache đều đạt capacity. Heap pressure/GC có thể tăng dù Redis không được dùng.

### Redis shared cost

Redis giữ một bản shared entry (trừ replication/cluster copies) nhưng mỗi HIT cần network, server processing và deserialize ở app. Cần tính key/value overhead, allocator fragmentation, replication buffers, persistence và egress.

### Hybrid cost

Hybrid giữ cả local object graph và Redis serialized copy, cộng thêm invalidation/event traffic. Nó có thể giảm Redis GET và source load nhưng tăng tổng memory footprint và consistency work.

### Scorecard tổng chi phí

| Hạng mục | Caffeine local | Redis shared | Hybrid |
| --- | --- | --- | --- |
| App heap | Cao hơn khi nhiều keys | Thấp hơn | Có L1 footprint |
| Redis memory | Không | Có | Có |
| Network | Không có Redis hop | Mỗi remote HIT | L2 MISS/refresh |
| Serialization | Ít/không qua wire | Mỗi read/write cần codec | L2 read/write cần codec |
| Invalidation | N instances | Shared keyspace | Shared + L1 |
| Operational burden | App heap/GC | Redis operations | Cả hai |
| Cold-start load | Mỗi JVM tự warm | Shared có thể còn warm | L1 warm qua L2 |

Đừng chọn dựa trên số entries hoặc hit rate riêng lẻ; quy đổi sang memory/CPU/DB QPS/latency và chi phí vận hành thực tế.

## 27. Unit test cho Caffeine local

Test nên xác minh cả result và số source loads:

~~~java
@Test
void localCacheMissThenHit_loadsSourceOnce() {
    ProductRepository repository = mock(ProductRepository.class);
    Cache<ProductKey, ProductView> cache =
        Caffeine.newBuilder().maximumSize(100).build();
    ProductKey key = new ProductKey("tenant-a", 42, "vi");
    ProductView expected = new ProductView(
        42, "SKU-42", "Sản phẩm 42",
        new BigDecimal("99000"), 18L);
    when(repository.findRequired(key)).thenReturn(expected);

    LocalProductReader reader =
        new LocalProductReader(cache, repository);

    assertEquals(expected, reader.get(key)); // MISS
    assertEquals(expected, reader.get(key)); // HIT

    verify(repository, times(1)).findRequired(key);
}
~~~

Test chứng minh hai calls tuần tự trong **một cache instance** chỉ gọi loader một lần. Nó không chứng minh multi-JVM coordination, Redis serialization, invalidation hoặc behavior khi source lỗi.

### Test HIT bắt đầu từ cache đã warm

~~~java
@Test
void localHit_doesNotCallRepository() {
    ProductRepository repository = mock(ProductRepository.class);
    Cache<ProductKey, ProductView> cache =
        Caffeine.newBuilder().maximumSize(100).build();
    ProductKey key = new ProductKey("tenant-a", 42, "vi");
    ProductView expected = fixtureProduct(42, 18L);
    cache.put(key, expected);

    LocalProductReader reader =
        new LocalProductReader(cache, repository);

    assertEquals(expected, reader.get(key));
    verifyNoInteractions(repository);
}
~~~

Trong test production, nếu authorization/source watermark vẫn cần query mỗi request, chỉ verify **expensive product loader** bằng zero; không xóa security/freshness check để test hit trông đẹp.

## 28. Test TTL Caffeine bằng Ticker thay vì sleep

~~~java
@Test
void localCacheEntryExpiresAtConfiguredDeadline() {
    AtomicLong nanos = new AtomicLong();
    Cache<String, String> cache = Caffeine.newBuilder()
        .ticker(nanos::get)
        .expireAfterWrite(Duration.ofSeconds(10))
        .build();

    cache.put("K", "value");
    assertEquals("value", cache.getIfPresent("K"));

    nanos.addAndGet(TimeUnit.SECONDS.toNanos(9));
    assertEquals("value", cache.getIfPresent("K"));

    nanos.addAndGet(TimeUnit.SECONDS.toNanos(2));
    assertNull(cache.getIfPresent("K"));
}
~~~

Đây là test visibility qua lookup, không khẳng định entry đã được dọn vật lý đúng nanosecond. Với `expireAfterAccess`, deadline được tính từ lần access gần nhất. Redis TTL chạy theo server clock; Java fake Ticker không điều khiển Redis.

## 29. Redis integration test phải dùng Redis thật

Mockito RedisTemplate chỉ kiểm lời gọi method, không kiểm network, Redis TTL, key serializer hay value codec. Một integration test có thể dùng Testcontainers:

~~~java
@Testcontainers
@SpringBootTest
class RedisProductReaderIntegrationTest {
    @Container
    static GenericContainer<?> redis =
        new GenericContainer<>(DockerImageName.parse("redis:7-alpine"))
            .withExposedPorts(6379);

    @DynamicPropertySource
    static void redisProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.data.redis.host", redis::getHost);
        registry.add("spring.data.redis.port",
            () -> redis.getMappedPort(6379));
    }

    // Autowire Spring-managed Redis reader and source mock/spy.
    // Verify MISS -> source -> SET, then HIT -> no source.
}
~~~

Snippet cần dependencies/imports phù hợp Spring Boot/Testcontainers version; pin Redis image theo version tương thích môi trường triển khai. Test dùng namespace riêng và cleanup keys thuộc test-run, không dùng `FLUSHALL` trên Redis dùng chung.

### Assertions cho Redis

- Key prefix/namespace đúng và không collision giữa tenants/services.
- Value deserialize đúng fields, schema và sourceVersion.
- TTL dương và nằm trong range cấu hình; không assert chính xác từng millisecond.
- Lần hai HIT không gọi expensive source loader.
- Redis GET timeout khác Redis NIL/MISS.
- SET/DEL failures có policy/metrics riêng.
- Value schema cũ được reject/reload theo compatibility policy, không trả null/404 giả.

## 30. Kiểm thử hai JVM để chứng minh shared cache

Một Spring Boot test có hai threads vẫn chia cùng heap và Caffeine instance. Muốn chứng minh Redis dùng chung giữa pods, cần hai app processes độc lập:

~~~mermaid
flowchart TB
    H[Test harness] --> A[Spring Boot A JVM]
    H --> B[Spring Boot B JVM]
    A --> CA[(Caffeine A if enabled)]
    B --> CB[(Caffeine B if enabled)]
    A --> R[(Redis test)]
    B --> R
    A --> DB[(Database test)]
    B --> DB
~~~

### Test shared reuse

~~~text
1. Verify App A and App B have different instance IDs.
2. Clear the owned Redis test namespace; both L1 caches cold.
3. GET K through App A -> Redis MISS -> source load -> Redis SET.
4. GET K through App B -> Redis HIT -> no source load.
5. Restart App A only.
6. GET K through App A -> Redis HIT if key remains valid.
~~~

Nếu chỉ dùng Redis-only cache thì bỏ bước kiểm Caffeine. Nếu hybrid, test cần chứng minh App B L1 cold và L2 shared HIT. Route HTTP trực tiếp từng app; không để load balancer âm thầm gửi cả hai calls tới A.

### Không suy exactly-once từ test tuần tự

Test trên chứng minh **reuse sau khi key đã được ghi**. Nó không chứng minh A/B cùng MISS đồng thời chỉ có một loader. Cần concurrency test riêng.

## 31. Test invalidation local, Redis shared và hybrid

| Kịch bản | Local-only | Redis-only | Hybrid |
| --- | --- | --- | --- |
| Writer A commit P19 | Invalidate local A | DEL shared key | DEL L2 + invalidate all L1 |
| Reader B sau commit | Có thể còn P18 | MISS/load P19 nếu key đã DEL | Có thể còn L1 P18 |
| B offline khi event | Local entry không đổi | Redis key đã đổi nếu DEL thành công | L1 B có thể cũ |
| Loader cũ hoàn tất muộn | Có thể put P18 vào A | Có thể SET P18 vào Redis | Có thể stale ở cả hai tầng |
| Event out-of-order | Watermark local cần monotonic | Shared generation cần monotonic | Cả hai tầng cùng gate |

### Bài test có barrier

1. App A đọc source P18 và dừng trước cache PUT.
2. App B commit P19, invalidates theo thiết kế.
3. Release A để nó thử PUT P18.
4. Request `minVersion=19` phải không trả P18.
5. Kiểm version/current pointer, Redis và L1 state theo topology.

Một test chỉ verify Redis DEL trả số 1 chưa chứng minh mọi local copies đã mất hoặc loader cũ không ghi lại.

## 32. Kiểm thử concurrency và stampede

### Local Caffeine

Dùng `cache.get(key, loader)` và barrier để chạy nhiều callers cùng key trong **một JVM**. Verify loader count theo semantics của Caffeine, tất cả callers nhận cùng version và lỗi loader được fan-out đúng. Thêm test với nhiều keys khác nhau để tránh global lock ngoài ý muốn.

### Redis shared

Hai JVM cùng miss một Redis key có thể cùng load source. Test:

~~~text
Given Redis key K is absent.
Start 20 concurrent callers across App A and B.
Block source loader with a barrier.
Release source once.
Measure total loader executions across both JVMs.
Assert result/version and source load budget.
~~~

Nếu muốn one-loader toàn cụm, phải có distributed coordination riêng. Nếu không, chấp nhận duplicate loads trong budget và kiểm source capacity. Không tuyên bố `sync=true` hoặc Caffeine single-flight là distributed lock.

### Wide-key miss storm

Một nghìn keys khác nhau không được coalesce theo cùng key. Cần global source QPS/concurrency limiter, bounded queue, deadlines và load shedding. Test tổng source loads trên tất cả instances, không chỉ limiter của một pod.

## 33. Kiểm thử failure matrix

| Fault | Local Caffeine | Redis shared | Hybrid |
| --- | --- | --- | --- |
| App restart | L1 cold, source load | Redis có thể warm | L1 cold, L2 có thể HIT |
| Redis timeout | Không áp dụng nếu local-only | Cache ERROR | L1 HIT có thể dùng nếu valid; L1 MISS gặp L2 ERROR |
| Redis data loss | Không áp dụng | Cold shared cache | L2 cold, local L1 còn một phần |
| Heap pressure | Caffeine eviction/GC | Không ảnh hưởng trực tiếp heap cache | L1 eviction/GC |
| Redis memory full | Không áp dụng | Eviction hoặc write error | L2 PUT fail, L1 policy cần rõ |
| Source timeout | MISS không có value | MISS không có value | Cả hai tầng miss |
| Invalidation event lost | Local stale | Shared DEL có thể đã xảy ra | L1 stale dù L2 mới |
| Serializer mismatch | Không có wire codec | Decode failure | L2 decode failure |

Với mỗi fault, assert:

- Không biến cache error thành business ABSENT/404.
- Không trả stale value dưới minVersion/hardDeadline bắt buộc.
- Source fallback có rate/concurrency/deadline budget.
- Cache PUT/EVICT errors được phân loại riêng.
- Recovery không tạo retry storm hoặc stale repopulation.
- Metrics phản ánh đúng L1/L2/source paths.

## 34. Benchmark có kiểm soát

Một phép đo thực hành nên chạy nhiều lần và ghi rõ cấu hình:

~~~text
Warm-up: 2 minutes
Measurement: 5 minutes per configuration
Traffic: fixed 4,000 requests/s, same key distribution
Concurrency: bounded and recorded
Dataset: fixed synthetic snapshot
Runs: A source-only, B Caffeine, C Redis, D hybrid
Variants: warm, cold, L1 cold/L2 warm, Redis unavailable
~~~

Đây là protocol minh họa; điều chỉnh theo thời lượng/traffic an toàn. Benchmark cần tránh so sánh một run có JIT/DB cold với run khác đã warm. Dùng cùng request replay/seed và báo median qua nhiều runs cùng variance.

### Kết quả phải bao gồm

- API p50/p95/p99, throughput và errors.
- L1/L2 hits/misses/errors, source loader calls và SQL statements.
- DB CPU/IO/pool wait/locks và source concurrency.
- Caffeine heap/GC/evictions; Redis memory/evictions/command latency.
- Network bytes, serialization CPU, value size distribution.
- Stale/version rejects và read-your-writes correctness.
- Recovery behavior khi cold cache hoặc provider unavailable.

Không dùng JMH microbenchmark cho kết luận end-to-end về Redis network/database. JMH có thể đo isolated in-process operations; system/load tests mới đo full path.

## 35. Spring Cache error handling phải theo operation

Spring Cache có `CacheErrorHandler` để xử lý lỗi GET/PUT/EVICT/CLEAR. Policy không nên nuốt mọi exception giống nhau:

| Operation | Ví dụ lỗi | Hướng xử lý cần đánh giá |
| --- | --- | --- |
| GET | Redis timeout | Bounded source fallback hoặc 503; phân loại CACHE_ERROR |
| GET | Deserialize lỗi | Reject entry/schema, reload hoặc fail |
| PUT | Redis SET timeout | Có thể trả source value nếu best-effort |
| EVICT | Redis DEL timeout sau DB commit | Durable retry/version gate/alert |
| CLEAR | Partial failure | Không báo đã clear hoàn toàn |

### Vì sao PUT và EVICT khác nhau?

Source load thành công nhưng cache PUT fail thường làm request kế tiếp phải load lại; đó có thể là performance issue. Ngược lại, source commit P19 nhưng cache EVICT fail có thể khiến request kế tiếp trả P18; đó là consistency risk. Một handler “ignore all Redis exceptions” có thể che stale reads.

### Guardrails khi fallback

- Source rate/concurrency budget toàn cụm.
- Overall request deadline và retry budget.
- Bounded queue và load shedding.
- Metrics riêng cho GET/PUT/EVICT/CLEAR errors.
- Không biến network/serializer error thành ABSENT.
- Không phục vụ stale value vượt hard deadline/minVersion.

Với local-only Caffeine, Redis error không thuộc path. Nhưng source failure và local eviction vẫn cần policy tương ứng.

## 36. Ma trận chọn kiến trúc theo yêu cầu

| Yêu cầu chính | Caffeine local | Redis shared | Hybrid |
| --- | --- | --- | --- |
| HIT latency tối thiểu | Rất phù hợp | Phụ thuộc network | L1 đáp ứng hot hits |
| Chia sẻ giữa nhiều pods | Cần broadcast/reload | Phù hợp | L2 chia sẻ, L1 cần invalidate |
| Heap app hạn chế | Có thể khó | Giảm local object copies | Vẫn giữ L1 subset |
| App restart không muốn cold | Mất L1 | L2 có thể warm | L2 warm lại L1 |
| Strong freshness | Cần gate/invalidation | Cần gate/invalidation | Phức tạp nhất |
| Source load protection | Per-pod local single-flight | Shared value nhưng miss có thể trùng | Cần local + distributed/global budget |
| Ít vận hành hạ tầng | Đơn giản hơn | Cần Redis ops | Cần cả hai |
| Value schema phức tạp | Không wire serialization | Cần serializer/versioning | Cần serializer cho L2 |

### Quy tắc lựa chọn thực dụng

- Chọn **Caffeine-only** nếu một pod có reuse cao, heap đủ, local staleness chấp nhận được và source load khi các pods cold nằm trong budget.
- Chọn **Redis-only** nếu reuse xuyên pods quan trọng, Redis network cost chấp nhận được và đội ngũ vận hành Redis tốt.
- Chọn **hybrid** nếu L1 hot hits mang lại lợi ích đo được và shared L2 giảm cold misses giữa pods đủ lớn để bù invalidation complexity.
- Chọn **không cache** nếu source query đã đủ rẻ, reuse thấp, dữ liệu cần freshness quá chặt hoặc cache maintenance cost lớn hơn lợi ích.

## 37. Case study: catalog 8 pods

Giả định workload:

~~~text
Requests: 4,000/s
Instances: 8
Source query duration: 40ms
Database safe budget: 500 source loads/s
Caffeine L1 hit: 75%
Redis conditional hit: 80%
Product freshness window: 15s
~~~

### Local-only

Với \(h_1=0.75\):

\[
Q_{\mathrm{source,local}}
=4000(1-0.75)=1000\ \mathrm{loads/s}
\]

Con số 1.000/s vượt safe budget giả định 500/s nếu toàn bộ request distribution dẫn tới tỷ lệ hit đó. Local-only có thể không phù hợp nếu pods nhận nhiều cold keys khác nhau hoặc cùng key bị warm riêng.

### Redis-only

Giả định Redis conditional hit \(h_2=0.80\):

\[
Q_{\mathrm{source,redis}}
=4000(1-0.80)=800\ \mathrm{loads/s}
\]

Vẫn vượt safe budget 500/s. Shared cache giảm source load nhưng chưa đủ; cần tăng hit hiệu quả, tối ưu source, admission hoặc điều chỉnh workload.

### Hybrid

Với \(h_1=0.75\), \(h_2=0.80\):

\[
Q_{\mathrm{source,hybrid}}
=4000(1-0.75)(1-0.80)=200\ \mathrm{loads/s}
\]

Mô hình cho thấy hybrid nằm trong safe budget giả định. Nhưng cần kiểm tra:

- L1/L2 hit rates có được đo đúng mẫu số không?
- Redis conditional hit 80% có giữ khi pod restart/traffic shift?
- 200 source loads/s có phải actual loader calls hay mỗi loader fan-out nhiều SQL?
- L1 invalidation có bảo đảm stale window 15s không?
- Redis outage/L2 cold có làm source load vượt 500/s không?
- Memory/serialization/network costs có hợp lý không?

### Quyết định không dựa riêng vào phép nhân

Có thể chọn hybrid nếu đo được lợi ích và có invalidation/reconciliation. Nhưng nếu L1 hit rate thực tế thấp hoặc Redis latency cao, Redis-only với query tối ưu và source budget có thể đơn giản hơn. Phải chạy bốn benchmark A/B và cold/failure variants trước khi chốt.

## 38. Các lỗi thiết kế thường gặp khi so sánh

1. **So local warm với Redis cold:** workload không tương đương.
2. **Chỉ đo một pod:** không thấy local cache duplication hoặc cross-pod reuse.
3. **Gọi CompositeCacheManager là L1/L2:** abstraction không tự tạo cascading adapter.
4. **Tưởng Redis shared có distributed single-flight:** cùng cold MISS vẫn có thể load trùng.
5. **Chỉ đo average/hit rate:** p99 source miss bị che.
6. **Không đo serialization:** Redis HIT vẫn có thể tốn CPU/bytes.
7. **Bỏ qua invalidation:** TTL dài che stale values.
8. **Cache null cho mọi lỗi:** timeout thành 404 giả.
9. **Bỏ tenant/filter khỏi key:** HIT nhanh nhưng sai dữ liệu.
10. **Không giới hạn source fallback:** Redis outage kéo DB sập.
11. **Coi Redis DEL xóa mọi L1:** local copies vẫn tồn tại.
12. **Loader cũ ghi lại sau DEL:** cache stale quay trở lại.
13. **Capacity tính theo số key mà bỏ payload:** memory/GC/eviction vượt budget.
14. **Không tính rolling deploy:** hai schema/namespace cùng tồn tại.
15. **Đánh đồng cache với source of truth:** mất cache phải có thể tái tạo từ nguồn.

## 39. Bài tập thực hành

### Bài A — Tính source loads

Q=4.000 requests/s, Caffeine L1 hit 75%, Redis conditional hit 80%. Source loads gần bao nhiêu nếu không retry/coalescing?

**Gợi ý:** \(4000(1-.75)(1-.80)=200\) loads/s.

### Bài B — Caffeine local trên 8 pods

App A warm key K, App B nhận request K nhưng cache B cold. Có phải Caffeine bị lỗi?

**Gợi ý:** không. Hai JVM có hai cache instances; B phải load riêng hoặc dùng một shared L2.

### Bài C — Redis shared

App A đã ghi P18 vào Redis. App B L1 cold đọc K. Điều gì xảy ra?

**Gợi ý:** Redis HIT có thể trả P18 mà không gọi source, nếu key/value/version hợp lệ.

### Bài D — Hai pod cùng MISS

A và B cùng Redis MISS trong cùng thời điểm. Có thể có hai source loads không?

**Gợi ý:** có. Shared keyspace không tự tạo distributed single-flight.

### Bài E — Redis outage và local HIT

Hybrid App A có Caffeine P18 còn hard deadline; Redis down; request yêu cầu minVersion19. Có trả P18 không?

**Gợi ý:** không. Version contract phải thắng availability của cache.

### Bài F — Invalidation local

Writer ở App A gọi `cache.invalidate(K)`. App B có Caffeine riêng. B có tự mất key không?

**Gợi ý:** không; cần broadcast/reconcile/version gate hoặc TTL bound.

### Bài G — Redis DEL

Redis DEL trả thành công. Có chứng minh Caffeine L1 của mọi pods đã mất không?

**Gợi ý:** không. Redis không trực tiếp sửa heap của JVM khác.

### Bài H — CompositeCacheManager

Một cấu hình CompositeCacheManager chứa Caffeine rồi Redis. Có chắc Caffeine MISS sẽ tự đi Redis?

**Gợi ý:** không. Cần adapter thực hiện cascade lookup/promote.

### Bài I — TTL

Caffeine `expireAfterWrite` 60s và Redis TTL 60s có đồng bộ chính xác cùng thời điểm không?

**Gợi ý:** không. Mỗi tầng có clock/lifecycle riêng; cần freshness metadata/generation và không reset age khi promote.

### Bài J — Negative cache

Redis GET timeout được map thành `Optional.empty()` và cache 30s. Sai ở đâu?

**Gợi ý:** timeout là CACHE_ERROR, không phải source-confirmed ABSENT.

### Bài K — Source PUT thành công, Redis SET fail

Có thể trả source value không?

**Gợi ý:** có thể với best-effort cache nếu policy cho phép; phải đo lỗi PUT và không retry vô hạn.

### Bài L — Source commit, Redis DEL fail

Có thể bỏ qua giống SET fail không?

**Gợi ý:** không mặc nhiên. Stale value có thể tiếp tục được trả; cần outbox/version gate/reconciliation.

### Bài M — Caffeine single-flight

100 requests cùng key trong App A được coalesce. Điều đó có bảo đảm App B không gọi source?

**Gợi ý:** không. Single-flight chỉ trong cache instance A.

### Bài N — Wide-key storm

1.000 keys khác nhau cùng MISS; per-key single-flight vẫn chạy. DB có thể quá tải không?

**Gợi ý:** có. Cần global source QPS/concurrency budget.

### Bài O — Source version

Cache có P18 còn TTL, request yêu cầu minVersion19. Có thể trả P18 vì cache HIT?

**Gợi ý:** không. Version gate từ chối stale entry.

### Bài P — Cache value mutable

Một caller sửa object lấy từ Caffeine; caller tiếp theo thấy object đã sửa. Cần làm gì?

**Gợi ý:** cache immutable DTO, defensive copy hoặc serialization boundary; test mutation isolation.

### Bài Q — Key encoding

Key nối tenant và locale bằng dấu phân cách, input có thể chứa chính dấu đó. Rủi ro?

**Gợi ý:** delimiter collision; dùng canonical length-prefix/encoding có version và test uniqueness.

### Bài R — Redis serializer

Redis GET trả bytes nhưng deserialize lỗi. Có coi là MISS và trả 404?

**Gợi ý:** không. Đây là cache value/schema error; reject/reload theo policy, không domain ABSENT.

### Bài S — Caffeine capacity

Mỗi pod giữ 100.000 entries, có 8 pods. Có thể coi tổng quota chỉ 100.000?

**Gợi ý:** không. Mỗi JVM có capacity riêng; footprint aggregate có thể gần 8 lần.

### Bài T — Redis memory

Redis shared có 90% hit nhưng eviction/OOM tăng. Có thể kết luận cache tốt?

**Gợi ý:** không. Hit rate phải cân với memory, write failures, network, source fallback và correctness.

### Bài U — Benchmark

Local run warm 5 phút, Redis run cold 5 phút. Kết quả so sánh có hợp lệ?

**Gợi ý:** không; phải cùng warm/cold state, dataset, traffic mix và measurement window.

### Bài V — Hybrid benefit

Redis-only p95 4ms, hybrid p95 1ms nhưng stale invalidation tăng và GC pauses cao. Có nên tự động chọn hybrid?

**Gợi ý:** không. Cần đánh giá correctness, total cost, p99, memory/GC và invalidation complexity.

### Bài W — Read-your-writes

Update trả version19, request ngay sau đó vào pod B đọc Caffeine P18. Cần contract nào?

**Gợi ý:** minVersion/source watermark hoặc invalidation/reconciliation đủ mạnh; không dựa TTL.

### Bài X — Redis restart

App A/B restart, Redis vẫn warm. Khác gì với Caffeine-only?

**Gợi ý:** Redis shared entries có thể được tái sử dụng sau app restart; local-only phải warm lại từng JVM.

### Bài Y — Quyết định cuối

Source query 5ms, chỉ một pod, data cần freshness tức thời, hit rate dự kiến 20%. Có nên thêm Redis?

**Gợi ý:** thường không có cơ sở rõ; tính tổng chi phí và độ phức tạp trước, có thể giữ source path đơn giản.

### Bài Z — Cache mất toàn bộ

Redis keyspace cold, 8 pods cùng nhận 4.000 requests/s. Những gì cần có trước production?

**Gợi ý:** đo source capacity, global rate/concurrency budget, bounded queue/deadline, load shedding, selective warm-up, observability và correctness tests.

## 40. Checklist review kiến trúc trước production

### Workload và mục tiêu

- [ ] Có request rate, concurrency, hot/cold key distribution và tenant skew.
- [ ] Có source query cost, DB QPS budget và query fan-out/statement count.
- [ ] Có freshness window, read-your-writes và authorization requirements.
- [ ] Có API p50/p95/p99 SLO và source fallback/degraded-mode contract.
- [ ] Baseline source-only được đo trên dataset đại diện.

### Caffeine local

- [ ] Cache key bao gồm tenant/filter/locale/version fields cần thiết.
- [ ] Value immutable hoặc có defensive copy.
- [ ] TTL/expiry và maximumSize/maximumWeight phù hợp heap budget.
- [ ] Đo heap retained size, allocation rate, GC pause và evictions.
- [ ] Biết rõ mỗi JVM có cache instance/capacity riêng.
- [ ] Có invalidation/version strategy cho writes từ pods khác.
- [ ] Local single-flight không bị hiểu là distributed coordination.
- [ ] Cold start/rolling restart không làm source vượt budget.

### Redis shared

- [ ] Key namespace/schema version rõ và không collision giữa apps/tenants.
- [ ] Key/value serializer tương thích, có migration/rolling deploy plan.
- [ ] TTL, maxmemory, eviction policy và memory headroom đã được kiểm.
- [ ] Network latency, connection pool, timeout/retry và Redis failover được đo.
- [ ] GET MISS phân biệt với GET ERROR/deserialize error.
- [ ] PUT failure và EVICT failure có policy riêng.
- [ ] Source fallback có global rate/concurrency/queue budget.
- [ ] Redis không bị coi là source of truth nếu chỉ là cache.

### Hybrid L1/L2

- [ ] Có adapter thực hiện đúng Caffeine → Redis → source; không dựa giả định về CompositeCacheManager.
- [ ] L2 promotion giữ nguyên loadedAt/sourceVersion/hardDeadline.
- [ ] Redis DEL không bị hiểu là tự invalidate mọi Caffeine L1.
- [ ] Có broadcast/outbox/reconciliation hoặc version gate cho L1.
- [ ] Có test loader cũ publish sau invalidation.
- [ ] Có đo L1 hit, L2 conditional hit và source load với mẫu số đúng.
- [ ] Memory/GC tổng của L1 và Redis L2 nằm trong budget.

### Correctness và resilience

- [ ] Không cache source timeout thành ABSENT/empty result.
- [ ] Negative caching chỉ áp dụng khi source xác nhận absent.
- [ ] Read-your-writes/minVersion không trả version cũ.
- [ ] Authorization chạy trước cache HIT khi cần.
- [ ] Hot-key và wide-key miss storms đều được test.
- [ ] Redis unavailable/cold và JVM restart có bounded fallback.
- [ ] Invalidation out-of-order/lost events có reconciliation.
- [ ] Cache loss không tạo DB overload; warm-up có rate/priority/deadline.
- [ ] Rollback/disable cache không tạo all-MISS storm ngoài capacity.

### Đo và quyết định

- [ ] Cùng workload cho source-only, Caffeine, Redis và hybrid.
- [ ] Cùng warm/cold states, dataset, concurrency và measurement window.
- [ ] Đo p50/p95/p99 theo path, source QPS, DB CPU/IO/pool waits.
- [ ] Đo serialization/network, memory, GC, Redis eviction và invalidation traffic.
- [ ] Có hai JVM độc lập để kiểm shared cache/cross-pod behavior.
- [ ] Có Redis integration tests; topology failover tests nếu production dùng Sentinel/Cluster.
- [ ] Có canary, source-budget guardrails và rollback path.
- [ ] ADR ghi lý do chọn provider, alternatives, risks và trigger review.

## 41. Runbook khi cache không đáp ứng kỳ vọng

### Nếu Caffeine hit rate thấp

1. Kiểm key cardinality và traffic distribution theo từng pod.
2. Kiểm load balancing có dồn traffic hoặc key vào một số instances không.
3. Kiểm TTL/eviction/capacity và value weight.
4. Đo source query cost; nếu source rẻ, có thể không cần cache.
5. Nếu cần cross-pod reuse, benchmark Redis shared trước khi thêm tầng.

### Nếu Redis hit rate thấp

1. Tách Redis MISS khỏi GET ERROR/serializer error.
2. Kiểm key canonicalization, namespace, TTL và eviction.
3. Kiểm app instances có cùng key/value schema không.
4. Kiểm workload có reuse thật hay mostly unique keys.
5. Đo source fallback và Redis command latency.

### Nếu stale reads xuất hiện

1. Ghi value sourceVersion/loadedAt và request minVersion.
2. Xác định stale đến từ L1, L2, replica lag hay loader cũ.
3. Kiểm after-commit invalidation/outbox delivery và consumer lag.
4. Kiểm generation/fencing và race giữa read-source với cache PUT.
5. Tạm fail closed hoặc bypass cache theo contract; không chỉ tăng TTL.

### Nếu Redis outage làm DB quá tải

1. Kích hoạt source bulkhead/rate limit và bounded queue.
2. Dừng warm jobs/retries không cần thiết.
3. Chỉ dùng stale L1 nếu hardDeadline/permission/freshness cho phép.
4. Trả bounded 503 cho traffic vượt capacity.
5. Phục hồi Redis, warm hot keys có ngân sách và theo dõi p99/source QPS tới khi ổn định.

## 42. Tổng kết

**Cache-aside cục bộ với Caffeine** và **cache Redis dùng chung** cùng thực hiện một pattern đọc qua cache trước rồi mới tải source khi MISS, nhưng khác nhau ở nơi giữ value và phạm vi chia sẻ. Caffeine cho HIT rất gần ứng dụng, ít network/serialization và đơn giản khi một JVM; đổi lại, mỗi pod có heap cache độc lập, cold start riêng và invalidation cần tới từng instance hoặc version gate. Redis chia sẻ entries giữa pods, giảm việc lặp source loads sau khi một pod đã warm; đổi lại, mỗi remote HIT có network/codec cost và hệ thống phụ thuộc Redis memory, availability, topology và operations.

**Hybrid Caffeine L1 + Redis L2** có thể kết hợp local latency với shared reuse, nhưng tạo nhiều bản sao và tăng độ phức tạp invalidation, versioning, capacity và failure handling. `CompositeCacheManager` không tự tạo một pipeline L1/L2; cần adapter có semantics rõ. Local single-flight cũng không phải distributed single-flight; Redis shared không tự ngăn nhiều pods cùng load một key đang cold.

Quyết định cần dựa trên **workload và phép đo cùng điều kiện**: source-only, Caffeine, Redis, hybrid; warm/cold; p50/p95/p99; L1/L2 conditional hit; actual source executions; DB QPS/pool/CPU/IO; heap/GC; Redis memory/network/serialization; invalidation lag và stale reads. Cùng lúc phải kiểm source budget khi Redis mất hoặc mọi pods cold, vì hit rate cao có thể che một fallback không chịu nổi.

Hãy chọn Caffeine khi reuse local và heap budget phù hợp; chọn Redis khi cross-pod reuse mang lại lợi ích đủ lớn và đội ngũ vận hành được shared cache; chọn hybrid khi lợi ích L1 đo được bù được consistency/operations cost; và không thêm cache nếu source đã đủ nhanh hoặc reuse thấp. Dù chọn cách nào, **source vẫn là nơi có thẩm quyền**, cache chỉ là bản sao có giới hạn tuổi/version.

**Nguyên tắc cuối:** cache tốt không chỉ làm HIT nhanh; nó phải trả đúng value, có đường MISS/ERROR an toàn, invalidation có thể kiểm chứng, memory nằm trong budget và hệ thống vẫn sống khi cache lạnh hoặc mất. Chọn provider sau khi đã hiểu những điều đó, không chọn theo tên công nghệ.
