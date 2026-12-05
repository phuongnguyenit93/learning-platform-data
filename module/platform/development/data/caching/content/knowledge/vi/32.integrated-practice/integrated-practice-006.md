# Gộp yêu cầu đồng thời và kiểm chứng giảm tải nguồn

> **Học phần:** DATA_CACHING · **Chương:** Thực hành tổng hợp

Một nền tảng học trực tuyến mở đăng ký cho một khóa học rất phổ biến. Trong vài phút đầu, API chi tiết khóa học nhận 8.000 request/giây. Redis và PostgreSQL vẫn hoạt động, nhưng cache key của một số request không canonical, nhiều JVM cùng miss một key sau khi TTL hết hạn, và mỗi request đều tự gọi database. Database phải chạy hàng nghìn truy vấn giống nhau; p99 tăng từ 35 ms lên hơn 1 giây. Nhóm đã tăng Redis capacity nhưng source load vẫn cao vì cache miss được tạo đồng thời ở nhiều application instances.

Trong bài thực hành này, ta xây một đường đọc có thể đo được:

1. Tạo **cache key đúng semantics** để các request thực sự tương đương dùng chung một entry.
2. Dùng **Caffeine L1** để phục vụ các lần đọc lặp trong từng JVM.
3. Dùng **Redis L2** để chia sẻ cache giữa các JVM.
4. Dùng **single-flight** để gộp những lần load đồng thời cho cùng key trong một JVM.
5. Dùng **global/group bulkhead** để giới hạn tải nguồn khi nhiều keys khác nhau cùng miss.
6. Dùng TTL jitter, invalidation và version fencing để giữ độ mới.
7. Đo số source loads, concurrency, latency, hit ratio và correctness trước/sau.
8. Chạy test có kiểm soát và một thử nghiệm tải đủ đại diện để chứng minh giảm tải database.

Đây là bài thực hành tích hợp của module **DATA_CACHING**: học thiết kế cache để giảm độ trễ và tải nguồn dữ liệu mà vẫn kiểm soát tính đúng đắn, độ mới và dung lượng; thực hành cache key, TTL, eviction, invalidation, chống cache stampede, cache phân tán; áp dụng Caffeine, Redis và Spring Cache rồi đo hiệu quả vận hành.

## 1. Kết quả cần đạt

Sau bài này, bạn có thể:

- Mô tả request path từ HTTP endpoint qua key factory, Caffeine L1, Redis L2 đến database.
- Xác định những request nào được phép gộp và những request nào bắt buộc tách key theo tenant, locale, projection, filter hoặc revision.
- Triển khai single-flight theo key trong một JVM và phân biệt nó với giới hạn tổng source loads.
- Giới hạn source concurrency bằng bulkhead, deadline và bounded queue/rejection.
- Tổ chức Redis L2 để các JVM dùng chung value mà không nhầm cache name, key prefix hoặc serializer.
- Thiết kế TTL, jitter, source revision, invalidation và stale-fill protection.
- Viết test concurrency xác nhận loader thực sự được gộp, không chỉ cache hit tuần tự.
- Đo source load reduction bằng counters ở source boundary, đồng thời kiểm tra p95/p99, lỗi, freshness và resource usage.
- So sánh baseline và phương án mới bằng cùng workload, cùng cache state và cùng cửa sổ đo.
- Đưa ra quyết định rollout/rollback dựa trên số liệu và correctness.

## 2. Bối cảnh và yêu cầu của lab

Ta giả định service quản lý khóa học có endpoint:

~~~http
GET /api/tenants/17/courses/735?locale=vi-VN&view=public
~~~

Nguồn dữ liệu là PostgreSQL. Một khóa học phổ biến được đọc nhiều lần, trong khi writes xảy ra khi cập nhật tiêu đề, giá, trạng thái xuất bản hoặc lịch học.

### 2.1. Hệ thống ban đầu

| Thành phần | Hành vi hiện tại |
| --- | --- |
| Spring Boot | 12 JVM instances |
| API | 8.000 GET/s trong giờ cao điểm |
| PostgreSQL | Mỗi cache miss gọi query chi tiết course |
| Cache | Chưa có L1/L2 thống nhất hoặc key không canonical |
| TTL | Không đồng nhất giữa các call sites |
| Invalidation | Một số writer chỉ xóa local cache |
| Observability | Chỉ có API latency và DB CPU tổng |

### 2.2. Mục tiêu thực hành

Các ngưỡng sau là **mục tiêu giả định của lab**, không phải SLO mặc định cho mọi hệ:

| Chỉ số | Baseline giả định | Mục tiêu sau tối ưu |
| --- | ---: | ---: |
| Source reads/s cho workload này | 8.000 | Dưới 500 ở steady state |
| API p95 | 180 ms | Dưới 50 ms |
| API p99 | 900 ms | Dưới 120 ms |
| Max source loads cùng key/JVM | Hàng trăm | 1 |
| Max source loads toàn JVM | Không giới hạn rõ | 24 |
| Stale response sau publish | Không đo được | 0 trong correctness test |
| Tenant/locale collision | Có rủi ro | 0 |
| In-flight/permit leak | Không đo | 0 sau test |

Không kết luận đạt chỉ vì source QPS giảm. Một hệ có thể giảm DB load bằng cách trả dữ liệu stale hoặc nhầm tenant; điều đó là **thất bại**.

### 2.3. Giới hạn của giả định

- Một HTTP request trong lab cần một course detail lookup; hệ thật có thể đọc nhiều cache keys.
- Một source loader thực hiện một query trong phép tính đơn giản; hệ thật có thể chạy nhiều SQL statements hoặc retry.
- TTL không phải freshness guarantee duy nhất; writes/invalidation và source revisions quyết định dữ liệu nào được phép phục vụ.
- Single-flight trong một JVM không tự đảm bảo một loader cho toàn bộ 12 JVM.

## 3. Kiến trúc mục tiêu

~~~mermaid
flowchart TD
    Client["HTTP clients"] --> API["Spring Boot API"]
    API --> Auth["Authenticate / authorize"]
    Auth --> Key["Canonical key factory"]
    Key --> L1["Caffeine L1"]
    L1 -->|"MISS"| SF["Local single-flight"]
    SF --> L2["Redis L2"]
    L2 -->|"MISS / valid error policy"| Bulk["Source bulkhead"]
    Bulk --> DB["PostgreSQL"]
    DB --> Validate["Validate revision / projection"]
    Validate --> L2
    L2 --> L1
    L1 --> API
    Writer["Course writer"] --> DB
    Writer --> Outbox["Transactional outbox"]
    Outbox --> Invalidate["Versioned invalidation"]
    Invalidate --> L2
    Invalidate --> L1
    API --> Metrics["Metrics / traces"]
    SF --> Metrics
    Bulk --> Metrics
~~~

**Lưu ý về thứ tự:** sơ đồ là luồng khái niệm. Trong implementation, single-flight có thể bao quanh cả L2 lookup và source fallback để các callers cùng JVM không đồng thời thực hiện nhiều Redis GET/source loads cho một cold L1 key. Khi thiết kế, phải chỉ rõ flight được tạo ở boundary nào và kết quả nào được chia sẻ.

### 3.1. Vai trò từng lớp

| Lớp | Vai trò | Không nên chịu trách nhiệm duy nhất |
| --- | --- | --- |
| Key factory | Xác định identity của representation | Authorization |
| Caffeine L1 | Giảm latency và Redis reads trong một JVM | Đồng bộ tự động giữa pods |
| Single-flight | Gộp computations cùng key đang chạy trong JVM | Giới hạn mọi keys/toàn cluster |
| Redis L2 | Chia sẻ cache values giữa instances | Tự phân loại query group nếu app không instrument |
| Bulkhead | Giới hạn tải source | Đảm bảo cache correctness |
| PostgreSQL | Source of truth | Chịu fallback không giới hạn |
| Outbox/invalidation | Phát tín hiệu thay đổi bền vững | Instantaneous propagation tới mọi L1 |
| Metrics/tracing | Chứng minh hiệu quả và chẩn đoán | Thay thế correctness tests |

### 3.2. Vì sao không chỉ dùng một @Cacheable?

Spring Cache abstraction thuận tiện cho cache-aside, nhưng bài lab cần quan sát và kiểm soát rõ:

- L1 hit khác L2 hit.
- Redis timeout khác cache miss.
- Source loader starts khác số cache lookup misses.
- Single-flight khác bulkhead.
- Invalidation phải mang source revision/generation.

Có thể dùng `@Cacheable(sync=true)` nếu cache provider hỗ trợ semantics cần thiết; nhưng **không mặc định** annotation đó tạo một L1 Caffeine → L2 Redis pipeline hoặc distributed lock giữa mọi JVM. Bài lab dùng một facade tường minh để làm rõ các boundary; phần cuối sẽ nối với Spring Cache.

## 4. Định nghĩa key đúng trước khi tối ưu

Một key chỉ được chia sẻ khi mọi input ảnh hưởng kết quả đều tương đương. Trong ví dụ này:

~~~text
tenantId
courseId
locale
projection
source generation/revision requirement
~~~

Key logical:

~~~text
course-detail:v5:t17:c735:locale=vi-VN:projection=public:g43
~~~

Không đưa raw email, token hoặc session ID vào key. Với tenant identifiers nhạy cảm, dùng alias có quản lý hoặc cấu trúc key phù hợp chính sách.

### 4.1. Java record làm key bất biến

~~~java
public record CourseCacheKey(
    long tenantId,
    long courseId,
    String locale,
    String projection,
    long generation
) {}
~~~

Record giúp `equals()`/`hashCode()` dựa trên components. Chuẩn hóa locale, projection và các defaults **trước** khi tạo key; không dùng mutable objects làm key.

### 4.2. Key factory

~~~java
public final class CourseCacheKeyFactory {
    public CourseCacheKey create(
            long tenantId,
            long courseId,
            String locale,
            String projection,
            long generation) {
        String canonicalLocale =
            Locale.forLanguageTag(locale).toLanguageTag();
        String canonicalProjection =
            projection.trim().toLowerCase(Locale.ROOT);

        return new CourseCacheKey(
            tenantId,
            courseId,
            canonicalLocale,
            canonicalProjection,
            generation
        );
    }

    public String redisKey(CourseCacheKey key) {
        return "course-detail:v5:t" + key.tenantId()
            + ":c" + key.courseId()
            + ":l" + key.locale()
            + ":p" + key.projection()
            + ":g" + key.generation();
    }
}
~~~

Code minh họa; production cần validate `tenantId`, `courseId`, locale hợp lệ, giới hạn độ dài, escape delimiter hoặc encode components không mơ hồ. Nếu Redis Cluster dùng hash tags, quyết định tag dựa trên nhu cầu multi-key atomicity và phân phối tải; không gom mọi keys vào một tag tenant lớn nếu sẽ tạo hot slot.

### 4.3. Test key identity

~~~java
@Test
void keyMustSeparateTenantLocaleAndProjection() {
    CourseCacheKeyFactory factory = new CourseCacheKeyFactory();

    var a = factory.create(17, 735, "vi-VN", "public", 43);
    var same = factory.create(17, 735, "vi-vn", "public", 43);
    var otherTenant = factory.create(18, 735, "vi-VN", "public", 43);
    var otherLocale = factory.create(17, 735, "en-US", "public", 43);
    var privateView = factory.create(17, 735, "vi-VN", "private", 43);

    assertEquals(a, same);
    assertNotEquals(a, otherTenant);
    assertNotEquals(a, otherLocale);
    assertNotEquals(a, privateView);
}
~~~

Test này chỉ kiểm tra các dimensions minh họa. Nếu response còn phụ thuộc currency, audience, feature policy hoặc filter, phải thêm chúng vào identity và tests.

### 4.4. Authorization chạy trước cache lookup

Key đúng không thay authorization. Request phải được xác thực và kiểm tra quyền trước khi trả L1/L2 hit. Với private projection, phải bảo đảm key chứa đủ scope và policy; không cho một shared cache hit bỏ qua kiểm tra quyền cần thiết.

## 5. Value envelope: phân biệt format, source revision và tuổi dữ liệu

Cache value cần mang metadata để reader biết value có được phục vụ không:

~~~java
public record CacheEnvelope<T>(
    int formatVersion,
    String projectionSchema,
    long sourceRevision,
    long generation,
    Instant loadedAt,
    Instant hardExpiresAt,
    T value
) {}

public record CourseView(
    long id,
    String title,
    String status,
    long sourceRevision
) {}
~~~

`formatVersion` là phiên bản bytes/codec; `projectionSchema` là schema DTO; `sourceRevision` là phiên bản nguồn; `generation` là epoch invalidation. Chúng có thể tăng độc lập.

### 5.1. Điều kiện một value hợp lệ

~~~text
tenant scope matches request
projection matches request
format/schema is supported by this reader
sourceRevision >= requiredMinRevision (if required)
generation == selected current generation
now < hardExpiresAt
semantic validation succeeds
~~~

Nếu entry không đạt điều kiện, không trả như HIT. Phân loại thành EXPIRED, STALE, UNSUPPORTED_FORMAT, INVALID_ENVELOPE hoặc ERROR để dashboard không gộp tất cả thành MISS.

### 5.2. Không làm mới tuổi khi copy L2 sang L1

Nếu Redis trả entry đã 50 giây tuổi, Caffeine L1 phải giữ cùng hard deadline còn lại. Không đặt TTL L1 60 giây mới rồi vô tình kéo tuổi dữ liệu lên 110 giây. Dùng `hardExpiresAt` trong envelope để kiểm tra trên hit, và đặt physical TTL không vượt remaining lifetime.

## 6. L1 Caffeine: cấu hình và thống kê

Một cấu hình cơ bản:

~~~java
Cache<CourseCacheKey, CacheEnvelope<CourseView>> l1 =
    Caffeine.newBuilder()
        .maximumSize(100_000)
        .expireAfterWrite(Duration.ofSeconds(20))
        .recordStats()
        .build();
~~~

TTL 20 giây và size 100.000 là **giá trị lab**. Chọn thật dựa trên working set, object weight, heap headroom, GC và freshness contract.

### 6.1. Những gì cần đo ở L1

- Hit/miss theo cache family.
- Eviction và estimated entry count.
- Load success/failure và load duration nếu dùng loading API.
- JVM heap, allocation rate, GC pause.
- L1 age/freshness khi trả entry.

`recordStats()` cung cấp statistics cho cache instance; không tự biết tenant/category group và không đo Redis L2. Đặt instrumentation tại cache facade nếu cần group classification.

### 6.2. L1 phải bounded

Không dùng unbounded map làm cache. Với DTO có kích thước khác nhau, cân nhắc `maximumWeight` và `weigher` thay vì chỉ `maximumSize`. Cẩn thận không gọi serializer tốn CPU trên mọi hit chỉ để đo weight; dùng estimate hợp lý và ghi rõ semantics.

## 7. L2 Redis: key namespace, serializer và TTL

Redis L2 giúp 12 JVM chia sẻ value. Một physical key ví dụ:

~~~text
lp:course-detail:v5:t17:c735:lvi-VN:ppublic:g43
~~~

Serializer phải thống nhất giữa mọi readers/writers của namespace v5. Đổi JSON field types, compression hoặc serializer defaults cần versioned namespace hoặc compatibility contract đã test bằng bytes thực.

### 7.1. Spring Data Redis configuration minh họa

~~~java
RedisCacheConfiguration v5Config =
    RedisCacheConfiguration.defaultCacheConfig()
        .computePrefixWith(name -> "lp:" + name + "::")
        .entryTtl(Duration.ofMinutes(2))
        .serializeValuesWith(
            RedisSerializationContext.SerializationPair
                .fromSerializer(v5Serializer));

Map<String, RedisCacheConfiguration> configs =
    Map.of("courseDetailV5", v5Config);

RedisCacheManager redisCacheManager =
    RedisCacheManager.builder(connectionFactory)
        .withInitialCacheConfigurations(configs)
        .build();
~~~

Đây là cấu hình khung, giả định `v5Serializer` và `connectionFactory` đã được khai báo. Kiểm tra physical Redis key sau khi cấu hình vì cache name prefix và key expression có thể được ghép cùng nhau. Đừng giả định `CompositeCacheManager` tự tạo read-through Caffeine L1 → Redis L2.

### 7.2. Redis GET outcome

| Outcome | Ý nghĩa | Xử lý |
| --- | --- | --- |
| HIT | Có bytes và decode/validate thành công | Kiểm tra hard age/revision rồi trả |
| MISS | Key không tồn tại | Có thể load nguồn theo budget |
| ERROR | Timeout/connection/cluster error | Circuit breaker/fallback policy |
| UNSUPPORTED_FORMAT | Reader không hỗ trợ format | Alert, không thử decode tùy tiện |
| INVALID_VALUE | Bytes/envelope hỏng | Quarantine/evict có scope, fallback có kiểm soát |

Redis timeout không chứng minh key vắng mặt. Không tính ERROR thành MISS để làm hit ratio sai lệch.

## 8. Single-flight: gộp các load cùng key trong một JVM

Single-flight giữ một computation đang chạy cho key; các callers khác tham gia chờ kết quả. Nó ngăn 100 callers trong cùng JVM cùng thực hiện một source load cho cùng key.

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant C as Request C
    participant SF as Single-flight
    participant R as Redis
    participant DB as PostgreSQL
    A->>SF: cold key K
    SF->>R: GET K
    R-->>SF: MISS
    SF->>DB: one source load
    B->>SF: same K, join
    C->>SF: same K, join
    DB-->>SF: value v43
    SF->>R: conditional/versioned PUT
    SF-->>A: value v43
    SF-->>B: shared result
    SF-->>C: shared result
~~~

### 8.1. Local registry minh họa

~~~java
public final class SingleFlight<K, V> {
    private final ConcurrentHashMap<K, CompletableFuture<V>> flights =
        new ConcurrentHashMap<>();
    private final Consumer<K> onFollowerJoined;

    public SingleFlight(Consumer<K> onFollowerJoined) {
        this.onFollowerJoined = onFollowerJoined;
    }

    public V execute(K key, Callable<V> loader) throws Exception {
        CompletableFuture<V> mine = new CompletableFuture<>();
        CompletableFuture<V> existing = flights.putIfAbsent(key, mine);

        if (existing != null) {
            onFollowerJoined.accept(key);
            try {
                return existing.get();
            } catch (ExecutionException ex) {
                Throwable cause = ex.getCause();
                if (cause instanceof Exception e) throw e;
                if (cause instanceof Error e) throw e;
                throw new IllegalStateException(cause);
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                throw ex;
            }
        }

        try {
            V result = loader.call();
            mine.complete(result);
            return result;
        } catch (Throwable error) {
            mine.completeExceptionally(error);
            if (error instanceof Exception e) throw e;
            if (error instanceof Error e) throw e;
            throw new IllegalStateException(error);
        } finally {
            flights.remove(key, mine);
        }
    }
}
~~~

Đây là skeleton để học state management, chưa phải implementation production hoàn chỉnh: cần deadline cho waiter, cancellation isolation, metrics, reentrancy protection, bounded executor, source bulkhead và version fencing. Loader phải **ghi cache thành công hoặc xác nhận publish policy trước khi hoàn tất/cleanup flight**, nếu không request đến đúng khoảng trống giữa cleanup và cache put có thể mở loader thứ hai.

Đoạn code cần `java.util.concurrent.*` và `java.util.function.Consumer`; bỏ qua imports không liên quan trong ví dụ.

### 8.2. Kiểm tra cache trước và trong flight

Luồng thực tế:

~~~text
1. Authenticate/authorize.
2. Build canonical key K.
3. Read L1; if valid HIT -> return.
4. Enter single-flight(K).
5. Leader rechecks L1 (request có thể vừa fill).
6. Leader reads Redis L2; if valid HIT -> fill L1 with remaining hard age -> return.
7. On L2 MISS, acquire source bulkhead permit.
8. Load authoritative source; validate tenant/revision/status.
9. Publish Redis value conditionally for active generation.
10. Fill L1 with remaining hard age.
11. Complete shared result; remove flight in finally.
~~~

Recheck L1/L2 sau khi trở thành leader giúp tránh load nguồn nếu một writer khác vừa fill key trước lúc leader chạy. Cần quyết định rõ behavior khi Redis ERROR: fallback hay fail theo policy; không mặc định mọi lỗi Redis đều tương đương MISS.

### 8.3. Caffeine get(mappingFunction)

Caffeine synchronous `Cache.get(key, mappingFunction)` có cơ chế tính toán cho cùng key theo provider semantics. Có thể dùng thay registry custom nếu đủ contract. Tuy nhiên nó không tự giới hạn source loads cho **các keys khác nhau**, và không tạo distributed single-flight giữa 12 JVM. Test trên version/provider thực tế.

### 8.4. Spring @Cacheable(sync=true)

`@Cacheable(sync=true)` yêu cầu provider đồng bộ việc tính toán khi cache miss cùng key theo khả năng provider. Cần gọi qua Spring proxy, cấu hình CacheManager đúng và kiểm thử thực tế. Nó không tự bảo đảm một source load toàn Redis Cluster hoặc tạo L1/L2 hai tầng.

## 9. Global và group bulkhead: bảo vệ nguồn khi nhiều keys miss

Per-key single-flight không đủ nếu hàng nghìn keys khác nhau cùng cold. Thêm giới hạn:

~~~text
per-key active loaders <= 1
per-group active loaders <= 8
global source loaders per JVM <= 24
bounded queue <= 100 leaders
wait deadline <= remaining request budget
~~~

Các con số là lab settings. `global=24` trên mỗi JVM với 12 JVM có thể cho tới 288 source loads toàn cụm. Nếu database cần global cap, cần capacity allocation/coordination ở cấp service/cluster hoặc tính tổng budgets theo autoscaling.

### 9.1. Bulkhead dùng semaphore minh họa

~~~java
public final class SourceBulkhead {
    private final Semaphore permits;

    public SourceBulkhead(int maxConcurrent) {
        this.permits = new Semaphore(maxConcurrent);
    }

    public <T> T execute(
            Duration maxWait,
            Callable<T> sourceCall) throws Exception {
        boolean acquired = permits.tryAcquire(
            maxWait.toMillis(), TimeUnit.MILLISECONDS);
        if (!acquired) {
            throw new SourceCapacityExceededException();
        }
        try {
            return sourceCall.call();
        } finally {
            permits.release();
        }
    }
}
~~~

`SourceCapacityExceededException` là loại lỗi do ứng dụng định nghĩa. Production nên dùng remaining deadline thay một timeout cố định, và xác định policy queue/reject/stale. Permit phải được release trong `finally`, kể cả source throw/cancel.

### 9.2. Permit chỉ do leader giữ

Thứ tự:

~~~text
Request -> single-flight registry -> leader -> bulkhead -> source
                               \-> followers wait
~~~

Không bắt từng follower giữ source permit trước khi join. Nếu 100 callers cùng key chiếm 100 permits, hệ đã lãng phí bulkhead cho những callers không mở source query.

### 9.3. Group cap

Một category có thể có hàng nghìn keys (page/sort/filter). Per-key single-flight chỉ gộp trong từng key; group cap giới hạn tổng loaders của dependency group đó. Group classifier phải dùng enum/typed query, không tạo metric label theo từng raw query hoặc user.

## 10. TTL jitter và cache refresh

TTL đồng bộ có thể tạo expiry cliff. Thêm jitter để dàn đều thời điểm hết hạn:

~~~java
Duration ttlWithJitter(Duration base, double jitterFraction) {
    long baseMillis = base.toMillis();
    long spread = (long) (baseMillis * jitterFraction);
    long offset = ThreadLocalRandom.current()
        .nextLong(-spread, spread + 1);
    return Duration.ofMillis(Math.max(1, baseMillis + offset));
}
~~~

Ví dụ TTL base 120 giây, jitter ±10% tạo khoảng 108–132 giây. Đây là jitter thời gian lưu vật lý; vẫn cần **hard freshness deadline** trong envelope. Không để jitter cộng thêm vượt hard age đã cam kết.

### 10.1. TTL và invalidation giải quyết hai vấn đề khác nhau

- TTL giới hạn tuổi tối đa theo policy khi không có event.
- Invalidation phản ánh một thay đổi đã biết.
- Source revision/generation ngăn loader cũ ghi lại dữ liệu sau invalidation.
- Single-flight giảm duplicate loads trong một đợt miss.
- Bulkhead giới hạn số loads đồng thời trên nhiều keys.

Không dùng TTL dài thay invalidation nếu business cần thấy update ngay.

## 11. Invalidation và version fencing

Giả sử reader A đọc course revision 42 và bị pause. Writer B commit revision 43, phát event invalidation, sau đó A tiếp tục ghi value 42 vào cache. Nếu chỉ `DEL K` mà không có generation/version fence, cache có thể được điền lại bằng snapshot cũ.

~~~mermaid
sequenceDiagram
    participant A as Loader A
    participant DB as PostgreSQL
    participant W as Writer
    participant C as Cache
    A->>DB: Read course revision 42
    DB-->>A: v42, pause before publish
    W->>DB: Commit revision 43
    W->>C: Advance generation to 8
    A->>C: Attempt publish v42 under generation 7
    C-->>A: Reject stale publish
~~~

### 11.1. Writer dùng transactional outbox

~~~sql
BEGIN;

UPDATE course
SET title = :title,
    source_revision = source_revision + 1
WHERE tenant_id = :tenant_id
  AND id = :course_id;

INSERT INTO outbox_event(event_id, event_type, aggregate_id, payload)
VALUES (:event_id, 'CourseChanged', :course_id, :payload);

COMMIT;
~~~

SQL chỉ minh họa. Outbox event được commit cùng transaction với domain update; consumer có thể retry nếu Redis/L1 notification lỗi. Outbox **không** đảm bảo mọi cache được cập nhật tức thời, vì vậy phải đo consumer lag và enforce freshness/version policy khi đọc.

### 11.2. Invalidation event

~~~json
{
  "eventId": "evt-opaque-1008",
  "eventType": "CourseChanged",
  "tenantId": 17,
  "courseId": 735,
  "sourceRevision": 43,
  "occurredAt": "2026-12-05T04:00:00Z"
}
~~~

Payload là ví dụ; production cần schema version, authentication/trust boundary, deduplication và retention phù hợp. Không dùng raw email/token trong event. Event consumer phải xử lý duplicate/out-of-order mà không làm generation giảm.

### 11.3. Versioned key thay vì chỉ xóa

Giả sử current generation của course 735 là 8:

~~~text
course-detail:v5:t17:c735:lvi-VN:ppublic:g8
~~~

Khi writer advance generation lên 9, readers mới chọn key g9. Loader cũ mang g8 chỉ có thể ghi vào key g8; reader đã chọn g9 sẽ không lấy value đó. Old key có thể còn trong Redis đến TTL, nên cần memory/retention budget. Active generation pointer phải có source of truth/version monotonic; không reset về số cũ khi rollback code.

### 11.4. Conditional publish

Khái niệm:

~~~text
publish(candidate):
  read/check active generation and required source revision
  if candidate.generation != activeGeneration:
      reject stale fill
  if candidate.sourceRevision < requiredMinRevision:
      reject stale fill
  atomically publish only if conditions still hold
~~~

Check và write phải được thực hiện theo cơ chế không có TOCTOU gap (ví dụ Lua/Redis Function trên các keys cùng slot, hoặc immutable versioned key + authoritative pointer). Đọc generation rồi PUT bằng hai round trips không nguyên tử có thể race giữa hai lệnh. Redis atomicity không tạo transaction xuyên PostgreSQL; source revision vẫn phải đến từ nguồn đáng tin.

### 11.5. Invalidation test bắt buộc

~~~text
1. Loader A reads source v42 and blocks before publish.
2. Writer commits v43 and outbox advances generation 8.
3. Reader B requests minRevision=43 and obtains v43.
4. Release A; it attempts to publish v42/generation7.
5. Assert stale publish rejected.
6. Assert subsequent reads cannot select v42.
~~~

Test này chứng minh race cụ thể. Cần thêm duplicate event, out-of-order event, Redis timeout và replica lag; một happy path không đủ.

## 12. Redis L2 và nhiều JVM

Local single-flight giảm tối đa một source load cho cùng key **trên mỗi JVM**. Với 12 JVM độc lập, một key cold có thể tạo tới 12 local leaders nếu tất cả cùng miss Redis gần như đồng thời. Redis L2 chia sẻ value sau khi một loader publish, nhưng không tự gộp những GETs đã bắt đầu cùng lúc.

### 12.1. Các mức bảo đảm

| Cơ chế | Phạm vi | Guarantee chính |
| --- | --- | --- |
| Caffeine `get(key, loader)` | Một cache instance/JVM | Coalesce theo provider semantics |
| Local single-flight map | Một JVM | Một in-flight computation/key |
| Redis L2 | Nhiều JVM đọc cùng value | Shared cached value |
| Redis lease/lock | Nhiều JVM nếu dùng chung coordinator | Hạn chế leaders trùng nhau |
| Source bulkhead per JVM | Một JVM | Giới hạn local source concurrency |
| Cluster-wide source budget | Toàn hệ | Giới hạn tổng tải nguồn nếu coordinator đúng |

Không gọi local single-flight là “exactly once toàn cluster”.

### 12.2. Distributed lease là lựa chọn có tradeoff

Một pattern phổ biến:

~~~text
SET lock:{keyDigest} ownerToken NX PX leaseMillis
~~~

Chỉ owner được thực hiện source load; waiters poll có backoff hoặc chờ notification, luôn theo request deadline. Khi release, dùng compare-and-delete nguyên tử để chỉ owner hiện tại mới xóa lock.

~~~lua
if redis.call('GET', KEYS[1]) == ARGV[1] then
    return redis.call('DEL', KEYS[1])
else
    return 0
end
~~~

`ownerToken` phải là giá trị ngẫu nhiên duy nhất cho từng lần acquire. Không dùng `DEL lock` vô điều kiện vì lease cũ có thể đã hết hạn và một owner mới đã acquire.

### 12.3. Lease không tự bảo vệ stale writes

~~~text
A acquires lease, reads v42, then pauses.
Lease expires.
B acquires lease, reads and publishes v43.
A resumes and attempts to publish v42.
~~~

Compare-and-delete chỉ bảo vệ thao tác release lock. Để chặn A ghi v42, cần fencing token/epoch/sourceRevision được kiểm tra tại publish path. Random owner token không phải monotonic fencing token. Nếu Redis failover có thể làm sequence lùi, cần recovery protocol đáng tin; không mặc định một `INCR` là durable/linearizable qua mọi cấu hình failover.

### 12.4. Khi nào chưa cần distributed lock?

Nếu duplicate source loads trong một đợt miss vẫn nằm trong source budget, local single-flight + global per-instance bulkhead có thể đơn giản và bền hơn. Chỉ thêm distributed coordination khi:

- Một key rất đắt và nhiều JVM cùng miss.
- Source capacity không chịu được số leaders tối đa theo fleet.
- Đã đo được duplicate cross-instance loads đáng kể.
- Có owner/fencing/timeout/failover tests và chi phí vận hành chấp nhận được.

Distributed lock có thể tạo contention, latency, lease expiry races và một dependency mới; không thêm chỉ vì “cache phân tán thì phải có lock”.

## 13. Facade tích hợp: luồng đọc có thể kiểm thử

Một interface giúp tách service khỏi chi tiết Caffeine/Redis:

~~~java
public interface CourseCacheFacade {
    CourseView get(CourseCacheKey key, long requiredMinRevision);
}

public interface CourseSource {
    CourseView load(CourseCacheKey key);
}

public interface L2CourseCache {
    Optional<CacheEnvelope<CourseView>> get(CourseCacheKey key);
    boolean putIfCurrent(
        CourseCacheKey key,
        CacheEnvelope<CourseView> value);
}
~~~

Các interface là contract lab. `putIfCurrent` đại diện cho conditional publish có fencing; implementation phải thật sự atomic theo consistency contract, không chỉ check-then-set.

### 13.1. Pseudocode của facade

~~~text
get(key, minRevision):
  authorize already completed by caller

  l1Result = L1.get(key)
  if valid(l1Result, minRevision):
      record L1 HIT
      return value

  return singleFlight.execute(key):
      recheck L1
      if valid:
          return value

      l2Result = Redis.GET(key)
      classify HIT / MISS / ERROR / INVALID
      if valid(l2Result, minRevision):
          L1.put(value, remainingHardAge)
          return value

      acquire source bulkhead permit using remaining deadline
      sourceValue = source.load(key)
      validate sourceValue and minRevision
      envelope = create with current generation and hard deadline
      if L2.putIfCurrent(key, envelope):
          L1.put(envelope, remainingHardAge)
          return sourceValue
      else:
          reread current generation/value or retry boundedly
~~~

Đây là pseudocode để xác định responsibilities; code thật cần typed outcomes, timeout/error paths, sourceRevision lookup, retry budget, executor và metrics. Nếu Redis ERROR, quyết định fallback phải dựa trên policy, không mặc định tiếp tục DB load cho mọi request.

### 13.2. Recheck cache trong leader

Một request có thể miss L1 rồi chờ scheduler trước khi trở thành leader. Trong lúc đó request khác có thể fill L1/Redis. Leader nên recheck theo contract để tránh load nguồn thừa. Test phải tạo race: A misses, B fills, A enters loader; A không được gọi source nếu value B còn valid.

### 13.3. Khi publish bị từ chối vì generation đổi

Không trả candidate stale chỉ vì source query thành công. Có thể reread current value hoặc load lại từ nguồn với budget; nếu request deadline hết, trả lỗi consistency/timeout theo API contract. Không loop retry vô hạn khi writer liên tục update.

## 14. Spring integration và @Cacheable(sync=true)

Nếu dùng Spring Cache cho một cache level:

~~~java
@Cacheable(
    cacheNames = "courseDetailV5",
    key = "@courseCacheKeyFactory.redisKey(#key)",
    sync = true
)
public CourseView loadCourse(CourseCacheKey key) {
    return repository.loadCourse(
        key.tenantId(), key.courseId(), key.locale());
}
~~~

Ví dụ giả định `CourseCacheKeyFactory` được expose dưới tên bean `courseCacheKeyFactory`; Spring expression phải được kiểm tra với cấu hình thực. `sync=true` phụ thuộc cache provider, không đảm bảo distributed single-flight xuyên nhiều JVM. Method cần được gọi qua Spring proxy; self-invocation có thể bypass caching advice.

### 14.1. Khi nào dùng facade thay annotation?

- Cần phân biệt L1/L2 metrics và error outcomes.
- Cần kiểm soát fallback khi Redis lỗi.
- Cần version/generation fencing khi publish.
- Cần group/global bulkhead và deadline.
- Cần test race giữa cache tiers.

Annotation vẫn hữu ích khi logic đơn giản và provider contract đủ rõ. Có thể dùng Spring Cache bên trong một adapter; không nên nhét mọi consistency policy vào SpEL hoặc annotation flags.

### 14.2. Không để cache hit bỏ qua authorization

Nếu authorization nằm trong method được `@Cacheable` và hit khiến method không chạy, quyền có thể không được kiểm tra. Xác thực/ủy quyền phải ở tầng luôn thực thi; cache key cũng phải chứa scope làm thay đổi representation. Test cross-tenant/cross-user khi cache warm.

## 15. Kiểm thử single-flight có kiểm soát

Một test concurrency cần điều khiển được lúc các callers bắt đầu và lúc source được phép hoàn tất. Không dùng `Thread.sleep()` để hy vọng các luồng va vào nhau.

### 15.1. Fake source có latch

~~~java
public final class GateCourseSource {
    private final CountDownLatch entered = new CountDownLatch(1);
    private final CountDownLatch release = new CountDownLatch(1);
    private final AtomicInteger starts = new AtomicInteger();

    public CourseView load(CourseCacheKey key) {
        starts.incrementAndGet();
        entered.countDown();
        try {
            if (!release.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("source gate timeout");
            }
            return new CourseView(
                key.courseId(), "Redis cơ bản", "PUBLISHED", 43);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("source interrupted", ex);
        }
    }

    public boolean awaitEntered() throws InterruptedException {
        return entered.await(5, TimeUnit.SECONDS);
    }

    public void release() {
        release.countDown();
    }

    public int starts() {
        return starts.get();
    }
}
~~~

Imports chính gồm `CountDownLatch`, `TimeUnit`, `AtomicInteger`. Fake source có timeout để test không treo nếu assertion thất bại; `release()` vẫn phải được gọi trong `finally`.

### 15.2. 32 callers cùng một key

~~~java
@Test
void sameColdKeyStartsOneLoaderAndCompletesEveryCaller() throws Exception {
    int callers = 32;
    ExecutorService pool = Executors.newFixedThreadPool(callers);
    CountDownLatch ready = new CountDownLatch(callers);
    CountDownLatch start = new CountDownLatch(1);
    CountDownLatch followersJoined = new CountDownLatch(callers - 1);
    GateCourseSource source = new GateCourseSource();
    SingleFlight<CourseCacheKey, CourseView> singleFlight =
        new SingleFlight<>(key -> followersJoined.countDown());
    CourseCacheKey key =
        new CourseCacheKey(17, 735, "vi-VN", "public", 8);
    List<Future<CourseView>> futures = new ArrayList<>();

    try {
        for (int i = 0; i < callers; i++) {
            futures.add(pool.submit(() -> {
                ready.countDown();
                if (!start.await(5, TimeUnit.SECONDS)) {
                    throw new IllegalStateException("start gate timeout");
                }
                return singleFlight.execute(key, () -> source.load(key));
            }));
        }

        assertTrue(ready.await(5, TimeUnit.SECONDS));
        start.countDown();
        assertTrue(source.awaitEntered());
        assertTrue(followersJoined.await(5, TimeUnit.SECONDS));
        assertEquals(1, source.starts());

        source.release();
        for (Future<CourseView> future : futures) {
            CourseView value = future.get(5, TimeUnit.SECONDS);
            assertEquals(735, value.id());
            assertEquals(43, value.sourceRevision());
        }
        assertEquals(1, source.starts());
    } finally {
        source.release();
        start.countDown();
        futures.forEach(f -> f.cancel(true));
        pool.shutdownNow();
        assertTrue(pool.awaitTermination(5, TimeUnit.SECONDS));
    }
}
~~~

Đây là ví dụ JUnit 5 với `SingleFlight` ở phần 8 đã thêm `onFollowerJoined` hook. Imports còn lại gồm `ExecutorService`, `Executors`, `Future`, `List`, `ArrayList`, `CountDownLatch`, `TimeUnit`, `assertTrue`, `assertEquals`. Test giả định mỗi caller đều vào đúng registry và source leader giữ ở trạng thái in-flight cho tới khi 31 followers join. Callback chỉ đếm latch, không log hoặc block.

### 15.3. Điều kiện để test có ý nghĩa

- Cache phải cold, key chưa tồn tại trong L1/L2.
- Executor có đủ workers để tất cả callers đi qua start gate.
- Source loader thực sự bị giữ in-flight trong thời gian followers đến.
- Test đếm source starts **bên trong source boundary**, không đếm số lần facade được gọi.
- Tất cả futures phải có outcome trong timeout.
- Sau success/failure, flight registry phải được cleanup.
- Test khác key riêng để phát hiện một lock global vô tình serialize toàn bộ cache.

Nếu bỏ `followersJoined` và chỉ assert source starts=1, test có thể qua vì những callers đến sau khi source đã hoàn tất chỉ hit cache. Hook giúp chứng minh đúng hành vi **join in-flight**.

### 15.4. Test nhiều keys cùng lúc

~~~text
K1: 20 callers -> one leader
K2: 20 callers -> one leader
K3: 20 callers -> one leader

Expected:
  source starts per key <= 1
  K1/K2/K3 can overlap within global bulkhead
  one slow key does not block unrelated keys
~~~

Không chỉ kiểm tra số loader; xác minh các keys khác nhau có thể tiến triển đồng thời khi còn permits.

## 16. Kiểm thử bulkhead và fairness

Single-flight theo key không ngăn 1.000 distinct keys mở 1.000 source loads. Dàn dựng nhiều cold keys và source gate để giữ loaders cùng chạy:

~~~text
64 distinct keys
64 concurrent callers
global source cap = 8
source fake blocks accepted calls

Assert:
  peak global active == 8 (test đã chạm cap)
  active never exceeds 8
  remaining calls are queued/rejected by policy
  after release, active returns to 0
  permits can be acquired by a later request
~~~

Nếu test chỉ tạo 4 workers với cap=8, `peak<=8` luôn đúng nhưng không kiểm tra saturation. Phải tạo pressure **lớn hơn cap** và chứng minh cap thực sự được chạm.

### 16.1. Test không leak permit

~~~text
1. Fill all 8 permits with blocked source loads.
2. Make one loader throw.
3. Assert active count decreases.
4. Assert a new loader can acquire the released permit.
5. Complete remaining loads.
6. Assert active=0 and all permits returned.
~~~

### 16.2. Test fairness giữa nhóm

Giữ một hot key/group liên tục gửi requests, đồng thời gửi request tới một key quan trọng khác. Nếu policy yêu cầu fairness, key thứ hai phải có cơ hội lấy permit trong deadline. Theo dõi wait duration và rejection theo **group class**; tổng source concurrency thấp không chứng minh các keys quan trọng không bị starvation.

### 16.3. Deadline và bounded queue

Không xếp vô hạn các cold-key leaders vào queue. Test queue capacity, max wait, rejected count và deadline propagation. Khi request đã hết deadline, không nên bắt đầu source query tốn kém chỉ để hoàn tất sau khi client đã rời đi.

## 17. Kiểm thử L1/L2 theo từng nhánh

| Scenario | L1 | Redis L2 | Source | Kỳ vọng |
| --- | --- | --- | --- | --- |
| Warm hit | HIT | Không gọi | Không gọi | L1 trả nhanh |
| L1 cold, L2 warm | MISS | HIT | Không gọi | Fill L1 với remaining hard age |
| Cả hai cold | MISS | MISS | Một leader trong scope | Fill L2 rồi L1 |
| Redis timeout | MISS | ERROR | Theo fallback policy | Không tính ERROR thành MISS |
| Invalid bytes | MISS | INVALID_VALUE | Có thể fallback có giới hạn | Alert và quarantine đúng scope |
| Hard-expired envelope | Vật lý còn entry | Vật lý còn entry | Load/reject theo policy | Không serve stale |
| Generation changed | Entry cũ | Entry cũ | Recheck/fence | Không chọn generation cũ |
| L1 stale, L2 fresh | STALE | HIT | Không gọi | Replace L1 đúng age |
| L1 fresh, L2 evicted | HIT | Không cần gọi | Không gọi | L1 hợp lệ vẫn phục vụ |

Test phải quan sát số lệnh Redis thực, không chỉ số `get()` ở facade. Nếu L1 HIT, Redis command count nên không tăng. Nếu L2 HIT, source loader count không tăng.

### 17.1. Kiểm thử cache error

Redis connection timeout khác key miss. Với `ERROR`, có thể:

- Fail request nhanh theo policy.
- Fallback nguồn nếu bulkhead còn capacity.
- Dùng stale-if-error chỉ cho family được cho phép và chưa quá hard deadline.

Không được mở fallback vô hạn cho mọi request khi Redis down; đó là cách chuyển một cache outage thành database outage.

### 17.2. Kiểm thử negative caching

`NOT_FOUND` chỉ được cache khi source xác nhận không tồn tại và policy cho phép. `TIMEOUT`/`SOURCE_UNAVAILABLE` không phải negative result. Test create course sau negative cache và xác minh invalidation làm value mới xuất hiện.

## 18. Đo baseline và kết quả sau tối ưu

Đo trước khi thêm cơ chế, sau đó đo từng thay đổi để biết thành phần nào tạo hiệu quả.

### 18.1. Ba cấu hình thử nghiệm

| Run | Cấu hình | Mục tiêu |
| --- | --- | --- |
| A — baseline | Không cache hoặc cache không gộp miss | Đo source demand và latency ban đầu |
| B — L1/L2 | Caffeine + Redis, chưa có single-flight | Đo lợi ích hit steady-state và miss storm |
| C — integrated | L1/L2 + single-flight + bulkhead + invalidation | Đo giảm duplicate loads và giới hạn peak |

Dùng cùng workload, cùng key distribution, cùng source dataset, cùng số JVM, cùng request deadlines và cùng thời lượng warmup/measurement. Không so một run warm cache với một run cold cache.

### 18.2. Counters phải đặt ở đúng boundary

~~~text
http_requests_total
cache_l1_lookup_total{outcome}
cache_l2_lookup_total{outcome}
singleflight_leader_started_total
singleflight_follower_join_total
source_loader_started_total
source_query_total
source_loader_inflight
source_bulkhead_rejected_total
source_pool_wait_seconds
cache_stale_publish_rejected_total
cache_invalidation_lag_seconds
~~~

Các tên là đề xuất. Không đưa raw key, email, user ID hoặc dynamic tenant ID vào metric labels. Dùng bounded cache family, tier, outcome, query class và group class.

### 18.3. Định nghĩa các chỉ số

**End-to-end cache hit ratio** trong mô hình một lookup L1 → L2:

\[
h_{end}=\frac{L1Hits+L2Hits}{EligibleLookups}.
\]

Nếu \(h_1\) là L1 hit ratio và \(h_2\) là L2 conditional hit ratio:

\[
h_{end}=h_1+(1-h_1)h_2.
\]

**Source load reduction** so với baseline:

\[
Reduction=1-\frac{SourceLoads_{after}}{SourceLoads_{baseline}}.
\]

Chỉ so trong cùng workload/window và cùng semantics. Nếu after có nhiều requests bị reject hơn, cần báo **offered/admitted/successful requests**; không tuyên bố giảm tải là thành công nếu chỉ do từ chối user.

**Coalescing ratio** trong một cửa sổ tương đương:

\[
Coalescing=1-\frac{SourceLoaderStarts}{EligibleColdLoadRequests}.
\]

Đây là chỉ số gần đúng, cần ghi rõ cách xử lý retries, fallback, negative cache và errors. Follower joins/leader starts nên được đo riêng.

### 18.4. Đo latency đúng cách

- API p50/p95/p99: toàn request path.
- L1 lookup duration: chỉ L1 operation.
- Redis client duration: gồm client/network round trip.
- Source loader duration: DB work của loader.
- Follower wait duration: thời gian chờ shared computation.
- DB pool wait: thời gian đợi connection.

Không cộng parent/child durations có overlap. Không lấy trung bình p99 của từng pod để suy p99 toàn fleet; aggregate histogram observations/buckets tương thích.

## 19. Tính toán hiệu quả với workload lab

Giả sử workload có 8.000 GET/s. Sau khi cache ổn định:

- L1 hit ratio \(h_1=85\%\).
- Trong các L1 misses, L2 conditional hit ratio \(h_2=90\%\).
- Mỗi L2 miss hợp lệ cần một source loader, nếu không có retries/bypass.

Source load rate dự kiến:

\[
8{,}000\times(1-0.85)\times(1-0.90)=120/s.
\]

End-to-end hit ratio:

\[
0.85+0.15\times0.90=0.985=98.5\%.
\]

Trong mô hình đơn giản, source loads giảm từ 8.000/s xuống 120/s:

\[
1-\frac{120}{8{,}000}=98.5\%.
\]

Đây là **ước lượng steady state**, không phải kết quả đo. Nó không dự báo đợt cold start, cache expiry đồng bộ, Redis outage hoặc nhiều key variants.

### 19.1. Stampede sau khi một hot key hết hạn

Giả sử một key nhận 4.000 request/s, source loader mất 150 ms. Nếu không coalesce:

\[
4{,}000\times0.15=600
\]

requests có thể đến trong khoảng thời gian một source load còn chạy. Số source executions thực tế phụ thuộc concurrency, cache fill timing và application scheduling; phép tính chỉ cho thấy quy mô áp lực tiềm tàng.

Với local single-flight:

- Một JVM có thể chỉ mở một loader cho key đó trong một flight.
- 12 JVM có thể mở tới 12 loaders nếu không có cross-instance coordination.
- Redis L2 giúp những requests đến sau khi fill thấy value; nó không tự hủy các loaders đã bắt đầu trước đó.

### 19.2. Source concurrency và Little's Law

\[
L=\lambda W
\]

Nếu 120 source loads/s có mean duration 100 ms, số loaders in-flight trung bình khoảng 12 trong trạng thái ổn định. Đây không phải peak concurrency hoặc capacity guarantee; query duration tail, burst và DB pool contention có thể làm peak cao hơn.

### 19.3. Giới hạn theo JVM không phải giới hạn toàn cụm

Nếu global bulkhead là 24 trên mỗi JVM và có 12 JVM, lý thuyết tổng có thể tới:

\[
24\times12=288
\]

source loads đồng thời. HPA tăng replicas cũng tăng tổng budget. Nếu database cần giới hạn toàn fleet, phải thiết kế capacity allocation/coordination ở cấp cụm hoặc chia budget per-instance theo số replicas dự kiến.

### 19.4. Không để waiters làm nghẽn thread pool

Gộp 600 callers vào một future giảm source executions, nhưng nếu 600 servlet threads bị block chờ `Future.get()` thì HTTP thread pool vẫn có thể cạn. Đo active threads, queue, waiter count và memory. Với workload lớn, cân nhắc async/non-blocking waiting và deadline riêng cho mỗi caller.

## 20. Quy trình lab từng bước

Thực hiện theo thứ tự để mỗi lần thay đổi có thể đo riêng.

### Bước 1 — dựng source counter và baseline

Thêm counter tại source repository/adapter, ngay trước khi query database:

~~~java
public CourseView loadCourse(CourseCacheKey key) {
    sourceLoads.increment();
    return repository.findCourse(
        key.tenantId(), key.courseId(), key.locale());
}
~~~

`sourceLoads` là counter minh họa (ví dụ Micrometer `Counter`). Không đặt nó ở controller hoặc cache facade vì những nơi đó đếm requests/lookup, không phải source executions.

Ghi baseline tối thiểu:

- Offered/admitted/completed HTTP requests/s.
- Source loads/s và SQL queries/s.
- DB pool active/wait/timeout.
- API p50/p95/p99 và error rate.
- CPU/heap/GC của JVM, CPU/network/memory Redis.

### Bước 2 — thêm canonical key factory

Viết key factory và test tenant/locale/projection/generation. Chạy cùng request variants:

~~~text
locale=vi-VN vs vi-vn -> cùng canonical key nếu policy quy định
tenant=17 vs tenant=18 -> khác key
projection=public vs private -> khác key
generation=8 vs generation=9 -> khác key
~~~

Đếm số logical requests và số distinct canonical keys trong workload. Nếu key normalization giảm distinct keys, phải xác minh query semantics không thay đổi.

### Bước 3 — thêm Caffeine L1

Warm cache với workload đại diện. Xác minh:

- L1 hits tăng.
- Redis operations giảm tương ứng.
- Source loads giảm.
- Heap/GC và eviction vẫn trong budget.
- L1 entries không vượt hard freshness deadline.

Chạy test cold start riêng; không chỉ benchmark warm cache.

### Bước 4 — thêm Redis L2

Kiểm tra physical key, serializer, TTL, `formatVersion`, source revision và generation. Chạy 2+ JVM độc lập:

1. JVM A nạp key K.
2. JVM B yêu cầu K.
3. Xác nhận B nhận L2 HIT và không gọi source.
4. Kiểm tra Redis bytes có thể decode bởi mọi readers đang chạy.

### Bước 5 — thêm local single-flight

Dùng latch test 32/100 callers cùng key. Xác nhận:

- Một leader trong JVM.
- Các followers join cùng flight.
- Source starts giảm.
- Tất cả callers nhận đúng revision.
- Exception/timeout vẫn dọn flight.

Chạy thêm 100 distinct keys để chứng minh single-flight không vô tình khóa mọi keys bằng một monitor global.

### Bước 6 — thêm bulkhead

Chọn global cap dựa source headroom, không chọn theo cảm tính. Tạo nhiều cold keys hơn cap, giữ source loads bằng gate và assert peak concurrency. Thử source exception, cancellation, queue overflow và deadline hết.

### Bước 7 — thêm TTL jitter và invalidation

Dàn dựng nhiều keys cùng thời điểm expiry; so miss spikes trước/sau jitter. Sau đó writer commit revision mới, outbox phát event, invalidation consumer advance generation. Kiểm thử old loader không publish stale value.

### Bước 8 — chạy full workload

Chạy Run A/B/C với cùng workload, warmup và duration. Lưu dashboard snapshots/CSV đã aggregate, deployment markers và cấu hình từng run để so sánh được.

### Bước 9 — quyết định

Chỉ mở rollout nếu source load reduction đi cùng:

- p95/p99 đạt SLO.
- Error/rejection không tăng ngoài budget.
- Không có cross-tenant/projection collision.
- Không có stale revision/hard-age violation.
- DB, Redis và JVM còn headroom.
- In-flight/permit registry không leak.

## 21. Ma trận kiểm thử tích hợp

| Ca | Dàn dựng | Kết quả mong đợi |
| --- | --- | --- |
| Warm L1 hit | Cache đã có value hợp lệ | Không gọi Redis/DB |
| L1 miss, L2 hit | Xóa L1, giữ Redis | Không gọi DB, fill L1 |
| Cold L1/L2 | Cả hai không có key | Source load theo single-flight |
| Same key burst | 32/100 callers đồng thời | Một leader/JVM |
| Distinct keys burst | Nhiều keys khác nhau | Global cap không vượt |
| Two-key concurrency | K1 loader block, K2 request | K2 tiến triển khi còn permit |
| Tenant isolation | Hai tenant cùng course ID | Không chia sẻ nhầm value |
| Locale isolation | vi và en | Đúng representation |
| Projection isolation | Public và private | Không leak private fields |
| Query canonicalization | Tags cùng semantics khác thứ tự | Cùng key nếu policy cho phép |
| Query difference | Sort/filter/page khác | Key khác khi output khác |
| Redis timeout | L2 không trả lời | ERROR, fallback bounded |
| Redis decode error | Bytes hỏng/format lạ | INVALID/UNSUPPORTED, không gọi là MISS |
| Source timeout | Loader không hoàn tất | Waiters timeout theo deadline, cleanup |
| Source exception | Leader throw | Followers nhận error outcome |
| Retry after failure | Source phục hồi | Flight mới được tạo theo retry budget |
| Negative cache | Confirmed NOT_FOUND | Negative TTL theo policy |
| Timeout vs NOT_FOUND | Source timeout | Không cache như absent |
| L1 expiry | Entry qua TTL | Miss/refresh đúng policy |
| TTL jitter | Nhiều keys cùng createdAt | Expiry không đồng bộ quá mức |
| Hard expiry | Entry còn vật lý nhưng hết hard age | Không serve |
| L2-to-L1 copy | L2 value đã già | L1 giữ remaining hard age |
| Invalidation | Writer commit revision mới | Generation/revision tiến |
| Stale fill | Loader cũ hoàn tất sau invalidate | Publish bị reject |
| Duplicate event | Cùng event gửi hai lần | Idempotent |
| Out-of-order event | Rev44 đến trước rev43 | Revision không lùi |
| Replica lag | Primary v43, replica v42 | Không publish v42 dưới requirement43 |
| Bulkhead throw | Loader ném exception | Permit được release |
| Bulkhead cancel | Source task cancelled | Permit/gauge cleanup theo contract |
| Queue full | Nhiều leaders distinct keys | Reject/degrade bounded |
| Fairness | Hot group và cold group | Không starvation trái policy |
| Multi-JVM | 12 process cùng cold key | Đo local leaders và duplicate cross-node |
| Redis lease expiry | Owner A pause, B acquire | A không xóa lock B |
| Fencing | A v42 hoàn tất sau B v43 | A không overwrite |
| Rolling restart | Nhiều L1 cold cùng lúc | Source cap bảo vệ DB |
| Telemetry outage | Collector down | Cache hot path không block vô hạn |
| Metrics cardinality | Hàng triệu keys | Labels vẫn bounded |

## 22. Đo kết quả và cách đọc dashboard

Một dashboard cho lab cần có bốn nhóm:

### 22.1. Trải nghiệm request

| Panel | Dimension | Câu hỏi |
| --- | --- | --- |
| HTTP RPS | Route template | Offered load bao nhiêu? |
| HTTP p50/p95/p99 | Route | Người dùng chờ bao lâu? |
| 2xx/4xx/5xx/timeout | Route/outcome | Có reject/fail nhiều hơn? |
| Request concurrency | Route/instance | Thread/async saturation? |

### 22.2. Cache tiers và gộp tải

| Panel | Dimension | Câu hỏi |
| --- | --- | --- |
| L1 hit/miss/error | Cache family | Caffeine hấp thụ bao nhiêu? |
| L2 hit/miss/error | Cache family | Redis có giảm source load? |
| Single-flight leaders | Family/group class | Có bao nhiêu computations? |
| Follower joins | Family/group class | Bao nhiêu requests được gộp? |
| Waiter duration p95/p99 | Family | Coalescing có làm chậm callers? |
| In-flight keys/waiters | Family | Có leak hoặc quá nhiều waiters? |
| Bulkhead active/rejected | Source class | Đạt cap, reject bao nhiêu? |

### 22.3. Source và hạ tầng

| Panel | Dimension | Câu hỏi |
| --- | --- | --- |
| Source loads/s | Query class | Database bị gọi bao nhiêu? |
| SQL queries/s | Statement class | Mỗi loader thực hiện mấy query? |
| DB pool wait/active | Pool | Có contention? |
| DB CPU/IO | Database | Tải thực giảm không? |
| Redis operations/latency | Node/command class | L2 có nóng? |
| Redis memory/evictions | Node | Có đủ headroom? |
| JVM heap/GC | Instance | L1 có tạo memory pressure? |

### 22.4. Correctness và freshness

~~~text
stale_read_detected_total
stale_publish_rejected_total
source_revision_below_requirement_total
hard_age_violation_total
invalidation_lag_seconds
outbox_backlog
cross_tenant_guard_failure_total
~~~

Các counters vi phạm correctness phải được kiểm tra như **release blockers**, không chỉ hiển thị ở một dashboard ít người xem.

### 22.5. Metric labels có giới hạn

Nhãn hợp lý: `cache_family`, `tier`, `operation`, `outcome`, `group_class`, `query_class`, `error_class`. Tránh `raw_key`, `user_id`, `email`, `full_query`, dynamic tenant IDs và source revision duy nhất trên từng record. Dữ liệu top-K cụ thể nếu cần điều tra phải nằm trong diagnostic path có sampling, RBAC, retention và alias phù hợp.

## 23. Đọc kết quả: giảm tải nguồn có thật không?

Ví dụ bảng kết quả **minh họa**, giả sử cùng 8.000 offered GET/s:

| Chỉ số | Run A baseline | Run B L1/L2 | Run C integrated |
| --- | ---: | ---: | ---: |
| Offered HTTP GET/s | 8.000 | 8.000 | 8.000 |
| Successful HTTP GET/s | 7.850 | 7.980 | 7.998 |
| Source loads/s | 8.000 | 420 | 120 |
| Source peak in-flight | 1.400 | 180 | 24 |
| API p95 | 180 ms | 55 ms | 32 ms |
| API p99 | 900 ms | 240 ms | 85 ms |
| L1 hit ratio | 0% | 85% | 85% |
| L2 conditional hit ratio | 0% | 65% | 90% |
| Source bulkhead rejects/s | 0 | 0 | 2 (brief burst) |
| Freshness violations | 0 observed | 0 observed | 0 observed |

Đây chỉ là ví dụ để học đọc số liệu; không phải kết quả benchmark thực của repository.

### 23.1. Run B giảm nguồn nhờ cache hits

Run B source reads gần 420/s như công thức \(8{,}000\times0.15\times0.35\). Khi key distribution có nhiều variants/cold keys, L2 conditional hit có thể thấp hơn steady-state target. Trong expiry cliff, nhiều JVM vẫn có thể đồng thời mở loaders cho cùng key.

### 23.2. Run C giảm peak concurrency

Single-flight gộp duplicate loads trong JVM; bulkhead giới hạn tổng active source calls. Source loads trung bình có thể không giảm nhiều so Run B khi cache warm, nhưng **peak in-flight** giảm rõ trong miss storm. Hai chỉ số đo hai tác động khác nhau.

### 23.3. Đừng bỏ qua rejection

Run C có 2 rejected/s trong một burst. Kiểm tra chúng có nằm trong policy, API có trả response hợp đồng, retries có gây vòng lặp và nhóm key nào bị ảnh hưởng. Không giấu rejection khỏi successful throughput.

### 23.4. Chứng minh bằng nhiều lần chạy

Chạy nhiều iterations với cùng seed/workload profile, báo median và range hoặc confidence intervals phù hợp. Một lần chạy có thể bị ảnh hưởng bởi JIT warmup, GC, noisy neighbor hoặc Redis background tasks. Ghi rõ run duration, warmup, dataset size và topology.

## 24. Tạo workload đại diện

Một workload chỉ dùng một key sẽ kiểm tra hot-key stampede, nhưng không kiểm tra key distribution hoặc source budget cho nhiều keys. Tách các profile:

| Profile | Phân phối | Điều muốn chứng minh |
| --- | --- | --- |
| Hot key | 90% request cùng K, 10% keys khác | Single-flight có gộp đúng không? |
| Zipf-like | Một nhóm nhỏ keys nhận phần lớn traffic | Top keys và L1 absorption |
| Uniform | Nhiều keys tương đương | Global bulkhead và memory |
| Cold-start | Cache rỗng, nhiều JVM khởi động | Source budget khi warmup |
| Expiry cliff | Nhiều keys gần cùng TTL | Jitter và refresh capacity |
| Invalidation burst | Một group bị update liên tục | Generation churn/stale fill |
| Mixed | Hot + cold + absent + write events | Hành vi gần production hơn |

### 24.1. k6 script minh họa

~~~javascript
import http from 'k6/http';
import { check } from 'k6';
import { Counter, Trend } from 'k6/metrics';

const successful = new Counter('course_detail_success');
const duration = new Trend('course_detail_duration', true);

export const options = {
  scenarios: {
    hot_key: {
      executor: 'constant-arrival-rate',
      rate: 1000,
      timeUnit: '1s',
      duration: '3m',
      preAllocatedVUs: 100,
      maxVUs: 500,
    },
  },
  thresholds: {
    http_req_failed: ['rate<0.01'],
    http_req_duration: ['p(95)<100', 'p(99)<200'],
  },
};

export default function () {
  const baseUrl = __ENV.BASE_URL;
  const response = http.get(
    `${baseUrl}/api/tenants/17/courses/735?locale=vi-VN&view=public`
  );
  duration.add(response.timings.duration);
  if (check(response, { 'status is 200': (r) => r.status === 200 })) {
    successful.add(1);
  }
}
~~~

Đây là profile **một hot key** và rate 1.000/s để minh họa. Tăng rate chỉ trong môi trường test đã cấp capacity; không chạy script vào production tùy tiện. Với nhiều keys, thay URL theo phân phối được kiểm soát và tránh ghi raw identifiers nhạy cảm. k6 đo HTTP latency/throughput; source load counters, Redis metrics và DB pool wait phải lấy từ hệ thống ứng dụng/hạ tầng.

### 24.2. Không dùng load generator làm source counter

k6 biết số HTTP requests đã gửi, không biết có bao nhiêu SQL statements được thực thi. Một request có thể hit L1, hit L2, bị reject, retry hoặc thực hiện nhiều SQL queries. `source_loader_started_total` phải nằm trong source adapter; `sql query count` có thể đến từ DB telemetry.

### 24.3. Đo đúng cold-start

Cold-start profile cần xác định rõ:

- Redis namespace test có thực sự cold không?
- Caffeine cache có được tạo mới trên từng process không?
- Bao nhiêu instances bắt đầu cùng lúc?
- Prewarm có chạy trước hoặc song song với traffic không?
- Source load budget có được giữ nguyên khi HPA scale?

Không flush Redis dùng chung để tạo cold cache; dùng isolated namespace/test cluster hoặc fixture cleanup theo key test-owned.

## 25. Runbook khi source load không giảm

### 25.1. Xác minh số liệu trước

1. So offered, admitted, completed và rejected HTTP requests.
2. Kiểm tra source counter đặt tại repository/adapter thật.
3. Phân biệt loader starts với SQL statements và retry attempts.
4. So L1/L2 hit/miss/error/bypass theo cùng cache family.
5. Kiểm tra key cardinality và distribution của workload.

### 25.2. Cây chẩn đoán

~~~text
Source loads gần bằng cache miss requests?
  -> single-flight không hoạt động, key không canonical,
     hoặc source load xảy ra ngoài flight.

Source loads xấp xỉ số JVM cho một hot key?
  -> local single-flight có thể đang hoạt động;
     duplicate cross-instance cần đánh giá.

Source loads thấp nhưng SQL queries cao?
  -> mỗi loader chạy nhiều SQL statements hoặc retries.

L1 hit thấp, L2 hit cao?
  -> L1 TTL/eviction/instance churn; kiểm tra heap và key identity.

L1 miss cao, L2 miss cao?
  -> cold namespace, key fragmentation, TTL hoặc invalidation churn.

L2 errors tăng?
  -> Redis/network/connection pool; không gộp error thành miss.

Source peak vẫn cao dù average thấp?
  -> expiry cliff, bursts, distinct keys; cần bulkhead và jitter.

Source load giảm nhưng p99 tăng?
  -> follower wait, slow leader, blocking thread pool hoặc queue.

Cache hit tăng nhưng stale reads xuất hiện?
  -> generation/version/invalidation correctness bị phá.
~~~

### 25.3. Biện pháp theo nguyên nhân

| Nguyên nhân | Hướng xử lý |
| --- | --- |
| Key không canonical | Sửa key factory và contract tests |
| Key thiếu tenant/locale/projection | Thêm identity dimensions; invalidate namespace lỗi |
| Same-key duplicate trong JVM | Single-flight hoặc provider loading API |
| Cross-JVM duplicate | Shared L2, cân nhắc distributed coordination nếu đo thấy cần |
| Nhiều distinct cold keys | Global/group bulkhead, bounded queue, admission |
| TTL synchronized | Jitter và refresh scheduling |
| Invalidation quá rộng | Dependency/group scope chính xác |
| Stale loader ghi lại | Source revision/generation fencing |
| Redis outage fallback storm | Circuit breaker, source budget, controlled degradation |
| L1 churn do pod restart | Rolling warmup có budget, capacity/TTL tuning |
| Follower wait quá lâu | Deadline-aware wait, stale-if-error có hard age hoặc rejection |

Không tăng TTL cho tất cả keys như một phản xạ; trước tiên xác minh freshness contract và lý do miss.

## 26. Kế hoạch rollout và rollback

### 26.1. Rollout theo cohort

~~~text
Stage 0: baseline metrics + source counter
Stage 1: canonical key factory + tests
Stage 2: Caffeine L1 on canary
Stage 3: Redis L2 versioned namespace
Stage 4: local single-flight + bulkhead
Stage 5: TTL jitter + versioned invalidation
Stage 6: increase traffic 1% -> 5% -> 20% -> 50% -> 100%
~~~

Các tỷ lệ là ví dụ; mỗi bước phải đủ sample và có thời gian quan sát. Nếu một thay đổi làm sai semantics hoặc freshness, dừng rollout ngay cả khi hit ratio đẹp.

### 26.2. Rollback gates

**Dừng ngay** nếu phát hiện:

- Cross-tenant/private projection response.
- Source revision thấp hơn mức caller yêu cầu.
- Permission/security decision stale ngoài policy.
- Serializer decode ra giá trị sai semantics (ví dụ sai giá/đơn vị).

**Dừng mở rộng và điều tra** nếu:

- API p95/p99 vượt SLO liên tục.
- Source reads/s vượt headroom.
- Redis error/timeout hoặc memory/eviction tăng bất thường.
- Invalidation lag vượt freshness budget.
- Single-flight waiter/flight/permit không cleanup.

### 26.3. Rollback không đồng nghĩa clear cache

Nếu key schema/serializer thay đổi, dùng versioned namespace để reader cũ không đọc nhầm bytes mới. Khi rollback:

1. Dừng reader/writer mới theo feature flag đã test.
2. Định tuyến sang namespace cũ chỉ khi value còn đúng scope/revision/hard age.
3. Nếu namespace cũ không đáng tin, dùng authoritative source có giới hạn.
4. Giữ outbox/invalidation hoạt động cho mọi namespaces còn có readers.
5. Không `FLUSHALL` hoặc quét/xóa toàn Redis để xử lý một cache family.

### 26.4. Rollback phải tính cold-start

Nếu old namespace đã hết TTL hoặc không được invalidate trong rollback window, quay lại code cũ có thể tạo source stampede. Giữ global bulkhead, single-flight và staged prewarm trong đường rollback.

## 27. Bài tập thực hành cho người học

### Bài 1 — key identity

Thiết kế key cho:

~~~text
tenant=17
course=735
locale=vi-VN
projection=public
generation=8
~~~

Viết ít nhất 8 test cho tenant, locale, projection, generation, defaults và query canonicalization. Chứng minh không có collision giữa public/private.

### Bài 2 — cùng key cold miss

Tạo 32 hoặc 100 callers cùng key. Dùng `CountDownLatch` để đồng bộ start, giữ source loader trong flight, xác nhận số leader bằng 1/JVM và tất cả followers nhận đúng revision.

### Bài 3 — nhiều keys cold miss

Tạo 64–100 distinct keys, global source cap 8. Chứng minh peak active không vượt 8, có rejection/queue đúng policy và không leak permit.

### Bài 4 — Caffeine + Redis

Warm L2, xóa L1, gửi request. Chứng minh L1 MISS, L2 HIT, DB không được gọi. Sau đó xóa cả hai namespace test-owned và kiểm tra cold path.

### Bài 5 — invalidation race

Giữ loader v42 trước publish; writer commit v43 và bump generation; thả loader cũ. Chứng minh v42 không thể trở thành current value.

### Bài 6 — load test

Chạy ba profiles: hot key, Zipf-like và uniform. So source QPS, peak in-flight, p95/p99, rejection và freshness violations. Nêu profile nào single-flight giúp nhiều nhất và tại sao.

### Bài 7 — Redis outage

Giả lập L2 timeout. Chứng minh ERROR không bị tính thành MISS, fallback nguồn có bulkhead, request deadline được tôn trọng và database không vượt budget.

### Bài 8 — phân tích kết quả

Tính source load reduction:

~~~text
Baseline source loads = 6,000/s
After source loads    = 180/s
~~~

Giải thích vì sao cần thêm offered/admitted request rates và freshness/correctness metrics trước khi kết luận.

Đáp án phép tính:

\[
1-\frac{180}{6{,}000}=0.97=97\%.
\]

Đây là mức giảm source loader starts theo cửa sổ giả định. Nếu after từ chối 80% request, hoặc trả dữ liệu stale, con số 97% không chứng minh hệ đã tốt hơn.

## 28. Ma trận nghiệm thu cuối lab

| Nhóm | Điều kiện PASS |
| --- | --- |
| Key identity | Không collision tenant/locale/projection/filter/version |
| L1 | Bounded size/weight, hit path không gọi Redis, hard age được giữ |
| L2 | Shared value đúng namespace/serializer, lỗi được phân loại |
| Single-flight | N callers cold cùng key join một flight/JVM |
| Different keys | Có thể chạy song song trong global/group budgets |
| Bulkhead | Peak source concurrency không vượt cap |
| Waiters | Deadline, cancellation và completion có outcome rõ |
| TTL | Jitter không vượt hard freshness deadline |
| Invalidation | Commit/update được phản ánh, event retry/dedup an toàn |
| Stale fill | Loader cũ không ghi đè generation/revision mới |
| Multi-JVM | Local vs cluster guarantee được đo và mô tả đúng |
| Source protection | Redis outage/cold start không gây fallback vô hạn |
| Performance | Source QPS và peak in-flight giảm theo mục tiêu |
| Latency | API p95/p99 đạt SLO, waiter p99 không quá cao |
| Correctness | Không cross-tenant, stale revision hoặc projection leak |
| Operations | Dashboard, alert, runbook và rollback gates sẵn sàng |

### 28.1. Điều kiện dừng ngay

Không rollout tiếp khi có một trong các lỗi:

- Trả sai tenant, user scope hoặc projection.
- Trả source revision thấp hơn required minimum.
- Phục vụ value quá hard freshness deadline.
- Loader cũ publish thành current value sau invalidation.
- Permission/security decision stale ngoài policy.

Các lỗi này không được bù bằng hit ratio hoặc p99 đẹp.

### 28.2. Điều kiện cần điều tra trước khi mở rộng

- Source loads giảm nhưng HTTP rejects/timeouts tăng.
- Follower wait p99 cao dù source QPS giảm.
- Redis memory/evictions tăng khi warm cả hai tiers.
- DB pool wait vẫn cao hoặc query count/loader không tương xứng.
- Một group/tenant class bị starvation.
- Invalidation lag hoặc outbox backlog tăng dần.

## 29. Câu hỏi tự đánh giá

1. Vì sao hai request cùng `courseId` chưa chắc được phép dùng chung cache key?
2. `Caffeine Cache.get(key, mappingFunction)` giúp gì và giới hạn ở đâu?
3. Vì sao 100 callers cùng key trong một JVM vẫn có thể tạo tới 12 source loads trên 12 JVM?
4. Single-flight khác global bulkhead như thế nào?
5. Tại sao phải lấy source permit sau khi đã xác định caller là leader?
6. Vì sao `Redis timeout` không thể tính là `MISS`?
7. Nếu Redis L2 hit, Caffeine L1 nên giữ TTL mới hay remaining hard age?
8. Vì sao TTL jitter không thay thế invalidation?
9. Tại sao `DEL K` không ngăn loader cũ ghi lại value stale?
10. Owner token của Redis lease khác fencing token ra sao?
11. Vì sao source loader starts có thể khác số SQL statements?
12. Vì sao cache hit ratio 98,5% không đủ chứng minh correctness?
13. Một test gọi service hai lần tuần tự có chứng minh single-flight không?
14. Làm sao chứng minh 31 followers đã join cùng một flight?
15. Vì sao test `peak <= 8` với chỉ 4 worker không kiểm tra được bulkhead cap 8?
16. Khi follower timeout, có nhất thiết hủy shared source load không?
17. Vì sao một shared `CompletableFuture` có thể làm cancellation của caller này ảnh hưởng callers khác?
18. `@Cacheable(sync=true)` có mặc nhiên tạo distributed lock toàn Redis Cluster không?
19. Nếu source loads giảm nhưng 80% requests bị reject, có thể kết luận giảm tải thành công không?
20. Cần những metric nào để phân biệt duplicate loads, slow source và waiter saturation?

### 29.1. Gợi ý trả lời

**1.** Kết quả có thể phụ thuộc tenant, locale, projection, permissions, filter, sort, page hoặc source generation. Key phải chứa mọi dimension ảnh hưởng representation.

**2.** Caffeine có thể coalesce computation cho cùng key trong một cache instance theo provider semantics. Nó không giới hạn các keys khác nhau và không điều phối 12 JVM.

**3.** Mỗi JVM có local cache và local single-flight riêng; nếu cả 12 JVM miss trước khi L2 được fill, mỗi JVM có thể có một leader.

**4.** Single-flight gộp nhiều callers cùng key thành một computation; global bulkhead giới hạn tổng source loaders trên nhiều keys.

**5.** Followers không mở source query. Nếu họ giữ permits, hệ sẽ lãng phí capacity và có thể reject leaders khác.

**6.** Timeout không cho biết server có key hay không. Đó là provider error; fallback phải theo policy và budget.

**7.** Remaining hard age. Không reset tuổi khi copy L2 sang L1.

**8.** Jitter dàn thời điểm expire; invalidation phản ánh update đã biết. TTL dài/jitter không thay correctness khi source đổi.

**9.** Loader đã đọc trước invalidation có thể hoàn tất sau `DEL`; cần source revision/generation fence tại publish.

**10.** Owner token xác định ai đang sở hữu lock để compare-and-delete; fencing token/epoch có thứ tự đáng tin để chặn owner cũ publish.

**11.** Một loader có thể chạy nhiều SQL statements hoặc retry. Đo cả loader starts và query count.

**12.** Hit ratio không nói value có đúng tenant, đúng revision, đúng permission hoặc còn trong hard age hay không.

**13.** Không. Lần đầu miss/fill, lần hai hit; không có cạnh tranh.

**14.** Instrument callback sau khi follower tìm thấy existing in-flight future, giữ leader blocked đến khi latch báo đủ followers.

**15.** Test không tạo đủ áp lực để chạm cap. Cần số callers lớn hơn cap và source gate giữ accepted calls.

**16.** Không. Follower có thể chỉ hủy response stage của riêng mình; leader còn phục vụ các waiters khác.

**17.** Vì mọi caller nhận cùng future; một caller cancel có thể cancel shared object. Dùng wrapper/stage per-subscriber hoặc contract cancellation phù hợp.

**18.** Không. Semantics phụ thuộc provider; cần integration test trên cache implementation thật. Annotation không tự bảo đảm cross-JVM lock.

**19.** Không. Phải báo offered/admitted/successful rates và error/rejection, đồng thời đảm bảo user contract.

**20.** Leader starts, follower joins, source starts/query count, in-flight per key/group/global, waiter p95/p99, bulkhead rejects, DB pool wait, API latency/errors, freshness violations và invalidation lag.

## 30. Checklist trước khi đưa cơ chế vào production

~~~text
KEY AND VALUE CONTRACT
Cache key có đủ tenant/locale/projection/filter/sort/page/generation?
Key factory canonicalize input theo semantics và có unit tests?
Key object immutable, equals/hashCode ổn định?
Serializer/version envelope có contract rõ và golden bytes tests?
HardExpiresAt/sourceRevision được giữ khi copy L2 -> L1?
Authorization được thực hiện trên mọi đường cache hit?

L1 AND L2
Caffeine có maximumSize/maximumWeight và recordStats phù hợp?
L1 hit không phát Redis command?
Redis namespace/prefix/serializer/TTL đã được kiểm tra bằng integration test?
Redis GET HIT/MISS/ERROR/INVALID được phân biệt?
Redis Cluster hash tags có tránh hot slot không?
Redis timeout không biến thành fallback vô hạn?

SINGLE-FLIGHT AND BULKHEAD
Single-flight key tương đương cache/source identity?
Same-key callers thật sự join một in-flight computation?
Loader recheck cache trước khi gọi source?
Cache publish/version validation hoàn tất trước khi flight cleanup?
Follower timeout/cancel không phá shared source cho callers khác?
Exception/timeout luôn complete shared future và cleanup registry?
Global/group bulkhead chỉ do leaders giữ permits?
Source concurrency cap được tính theo số JVM/HPA?
Queue bounded, deadline-aware và có reject policy?
Hot groups không starve nhóm khác?

TTL AND INVALIDATION
TTL jitter không vượt hard freshness deadline?
Expiry/eviction được phân biệt explicit invalidation?
Writer có outbox/durable invalidation intent?
Duplicate/out-of-order events không làm revision/generation lùi?
Stale loader bị fence khi publish?
Replica lag không bị hiểu nhầm là fresh read?
Negative cache chỉ dùng cho confirmed NOT_FOUND?
Permission/security data không dùng stale-if-error trái policy?

MEASUREMENT
Baseline và after dùng cùng workload, key distribution, topology?
Source loader counter nằm ở source boundary thật?
Có đo source SQL query count riêng loader starts?
Offered/admitted/completed/rejected request rates đều được báo?
Có L1/L2 hit/miss/error, leaders/followers và waiter latency?
Có peak in-flight per key/group/global và DB pool wait?
Có API p95/p99, Redis CPU/memory/network, JVM heap/GC?
Metrics labels bounded; không có raw keys/PII/user IDs?
Freshness/correctness violations có alert riêng?

TEST AND OPERATIONS
Cold same-key concurrency test dùng latch/barrier và source gate?
Different-key concurrency test chạm bulkhead cap?
Test Redis timeout, source exception, timeout và cancellation?
Test stale fill sau invalidation/generation bump?
Test multi-JVM không nhầm với nhiều beans trong một JVM?
Load test có hot-key, Zipf-like, uniform và cold-start profiles?
Runbook có source fallback budget và rollback path?
Canary có abort thresholds và owner?
Đã chứng minh giảm source load mà không tăng rejects/stale results?
~~~

## 31. Kết luận

**Gộp yêu cầu đồng thời và kiểm chứng giảm tải nguồn** là một bài toán end-to-end. Key phải đúng trước khi có thể gộp; Caffeine L1 và Redis L2 phải có namespace/serializer nhất quán; single-flight phải gộp đúng những callers cùng key; bulkhead phải bảo vệ nguồn khi nhiều keys khác nhau cùng miss; TTL, invalidation và version fencing phải ngăn stale data.

Để chứng minh hiệu quả, đo **source loader starts tại đúng boundary**, SQL query count, max in-flight, L1/L2 hits, follower wait, API p95/p99, DB pool wait và freshness violations. So sánh baseline với phương án tích hợp bằng cùng workload, cùng topology và cùng cache state. Báo offered/admitted/successful requests để tránh nhầm việc từ chối traffic với tối ưu cache.

Một thiết kế đạt yêu cầu khi **giảm trùng lặp source loads và giới hạn peak concurrency**, trong khi mọi callers vẫn nhận đúng tenant, projection, source revision và hard freshness; lỗi Redis, source timeout, invalidation hoặc rolling restart không làm rò rỉ dữ liệu hay đẩy database vào stampede mới.
