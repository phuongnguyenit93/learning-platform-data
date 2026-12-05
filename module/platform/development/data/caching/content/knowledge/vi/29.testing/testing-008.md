# Kiểm thử nhiều tiến trình với cache dùng chung

## 1. Vì sao kiểm thử nhiều tiến trình khác kiểm thử nhiều luồng?

Trong chương **Kiểm thử** của **DATA_CACHING**, cache được thiết kế để giảm độ trễ và tải nguồn nhưng vẫn kiểm soát **tính đúng đắn, độ mới và dung lượng**. Khi một hệ sử dụng Redis dùng chung giữa nhiều Spring Boot JVM, phép thử chạy hai thread trong cùng JVM thường chưa đủ: hai thread vẫn chia sẻ heap, singleton beans, Caffeine L1, Java `synchronized` và các biến `static`.

Hãy xét một hệ thực tế:

~~~mermaid
flowchart TD
    T["Test driver"] --> A["JVM A / Spring Boot"]
    T --> B["JVM B / Spring Boot"]
    T --> C["JVM C / Spring Boot"]
    A --> LA["Caffeine L1 A"]
    B --> LB["Caffeine L1 B"]
    C --> LC["Caffeine L1 C"]
    A --> R[("Redis L2 dùng chung")]
    B --> R
    C --> R
    A --> DB[("DB / mock upstream chung")]
    B --> DB
    C --> DB
~~~

Ba tiến trình có memory và thread pools riêng. Chúng chỉ phối hợp thông qua network, Redis, database, broker hoặc test protocol. Nhờ vậy phép thử nhiều tiến trình mới phát hiện được:

- JVM A populate Redis, JVM B có HIT mà không query nguồn hay không?
- JVM A invalidate sau commit, JVM B có còn Caffeine L1 stale không?
- Hai JVM đồng thời MISS một hot key có tạo **cache stampede** không?
- `synchronized` hoặc `@Cacheable(sync = true)` có thực sự đồng bộ giữa JVM không?
- Loader của A lấy revision cũ trước khi B commit bản mới có ghi đè cache không?
- Khi một JVM crash/restart hoặc bỏ lỡ Pub/Sub, hệ có thể phục hồi đúng không?
- Serialization/schema version, key prefix và scope theo tenant có tương thích khi rolling deploy không?

**Luận điểm chính:** chạy nhiều requests song song không đồng nghĩa đang chạy nhiều **tiến trình**. Test một JVM chỉ kiểm được một phần concurrency trong process.

### 1.1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Thiết lập ít nhất hai **OS processes/JVMs hoặc containers độc lập** cùng truy cập Redis test và một nguồn test dùng chung.
2. Kiểm tra cross-process HIT/MISS, TTL, PUT, eviction, invalidation, Redis outage và schema compatibility.
3. Ép xảy ra race giữa loader, DB commit, invalidation và cache PUT bằng barrier có điều khiển, không dựa vào may mắn.
4. Phân biệt local single-flight với distributed locking, lease, fencing và version guards.
5. Kiểm xử lý lost/duplicated/out-of-order events, network partition, crash/restart và cache warmup.
6. Assert tính đúng đắn, độ mới, quyền truy cập tenant và global source call budget.
7. Đo p95/p99, source QPS, Redis RTT, duplicate loads, memory/eviction và stale violations.
8. Thiết kế suite có tính cô lập, cleanup và timeouts, an toàn để chạy CI.
9. Hiểu giới hạn của fake Redis, một Spring context, sampled traces và các load tests không kiểm correctness.
10. Lập runbook điều tra một kiểm thử đa tiến trình thất bại.

### 1.2. Phép thử quen thuộc nhưng chưa chứng minh hệ phân tán

~~~java
@Test
void concurrentReads() throws Exception {
    ExecutorService pool = Executors.newFixedThreadPool(2);
    Future<ProductCard> a = pool.submit(() -> service.getCard(42L));
    Future<ProductCard> b = pool.submit(() -> service.getCard(42L));
    assertEquals(a.get(), b.get());
}
~~~

Hai tasks có thể dùng **cùng singleton Spring CacheManager, cùng Caffeine entry và cùng local lock**. Nếu service dùng `synchronized`, test pass dù A và B là hai JVM riêng vẫn có thể nạp nguồn đồng thời. Test còn chưa assert source-call count, Redis state, freshness hoặc response khi quyền thay đổi.

### 1.3. Dấu hiệu của một phép thử đúng ranh giới tiến trình

~~~text
Process A:
    PID = 1031
    independent JVM heap and Spring context
    shared Redis = redis-test:6379

Process B:
    PID = 1044
    independent JVM heap and Spring context
    shared Redis = redis-test:6379

Shared source:
    Product42 revision = 10

Test driver:
    request A -> warm Redis
    request B -> verify shared HIT
    commit revision 11 -> invalidate/version guard
    request A and B -> verify freshness and tenant scope
~~~

PIDs và names chỉ minh họa. Cốt lõi là **isolation bộ nhớ**, **Redis và nguồn thực sự chung**, cùng **bộ điều khiển/đo đếm độc lập** với hai JVM.

## 2. Định nghĩa consistency contract trước khi viết assertions

### 2.1. Redis shared không tự tạo consistency mạnh

Luồng cache-aside:

~~~text
Redis GET -> MISS
DB SELECT Product42 rev10
Redis SET cached Product42 rev10
~~~

gồm nhiều bước. Một transaction khác có thể commit rev11 giữa `SELECT` và `SET`. Redis atomic commands không làm **toàn bộ DB+cache transaction** trở thành nguyên tử. Hơn nữa Caffeine L1 và invalidation events là các thành phần độc lập.

Cần xác định mỗi loại dữ liệu được phép stale tới mức nào:

| Dữ liệu | Mức độ stale cho phép | Cần assert |
| --- | --- | --- |
| Public product description | Có trong freshness bound | TTL và invalidation window |
| Danh mục tham khảo | Theo hợp đồng | Source revision/version |
| Giá chỉ để hiển thị | Có giới hạn nghiệp vụ | Currency/tenant/revision |
| Giá chốt checkout | Không dùng cache cũ để chốt | Authoritative quote |
| Authorization/entitlement | Thường rất chặt | Revoke, fail closed |
| Idempotency/payment record | Không xem như disposable cache | Durable business recovery |

Không viết test “cache luôn fresh” nếu thiết kế chủ động chọn eventual consistency. Kiểm **đúng hợp đồng về độ trễ cập nhật** đã cam kết.

### 2.2. Chuyển hợp đồng thành invariants

~~~text
S1. Không response nào trả payload tenant t18 cho caller tenant t17.

S2. Khi nguồn không đổi, sau khi A populate Redis và L1 B cold,
    B đọc được cache chung mà không thêm một source request.

S3. Nếu contract yêu cầu read-after-invalidation,
    sau khi commit rev11 và có ACK của ranh giới xác định,
    subsequent reads không được trả rev10.

S4. Loader mang generation cũ không được overwrite bản mới
    khi writer đã advance required generation.

S5. Nếu hệ công bố distributed coalescing cho một hot key,
    global source loads/key/burst không vượt designed budget.

S6. Redis lỗi hoặc cache payload invalid không tạo
    unlimited DB/vendor fallback calls.
~~~

Ở S3 phải ghi rõ **ACK gì**. Redis `DEL` ACK không đồng nghĩa tất cả JVM Caffeine L1 đã nhận event. Nếu contract cho phép stale tối đa 3 giây, test cần đo bound đó; nếu không cho stale, phải có barrier/stronger read path.

### 2.3. Ba loại thành công cần kiểm độc lập

| Khía cạnh | Câu hỏi | Bằng chứng |
| --- | --- | --- |
| **Storage correctness** | Redis có đúng key/value/schema/TTL không? | Raw Redis inspection trong test |
| **Read correctness** | API trả đúng scope/revision/permission không? | HTTP assertions ở A và B |
| **Hiệu quả vận hành** | Có giảm source calls/latency trong budget không? | Global source counter, p99, QPS |

Một test chỉ assert Redis `GET` có value **không chứng minh** response không stale. Một test chỉ assert response đúng có thể pass vì ứng dụng query DB ở mọi request, hoàn toàn không tận dụng Redis.

### 2.4. Đúng dữ liệu không đồng nghĩa chống stampede

Nếu A và B cùng MISS và gọi DB hai lần, cả hai có thể trả rev10 đúng. Correctness test pass, nhưng hiệu quả tải nguồn có thể fail. Tách assertions:

~~~text
Correctness:
    authorized, correct tenant, revision >= required threshold

Efficiency:
    source request count <= expected budget
    shared cache HIT after warm-up
    p95/p99/queue wait within target
~~~

Không hy sinh validation hoặc quyền truy cập chỉ để giảm source calls. Metrics source loads phải được ghi từ **nguồn chung**, không phải biến đếm trong JVM A.

## 3. Thiết kế test harness gồm các tiến trình độc lập

### 3.1. Bốn thành phần tối thiểu

Một suite đa tiến trình cần **test driver**, ít nhất hai **Spring Boot JVM/containers** độc lập, **một Redis test chung** và **một nguồn authoritative/test stub chung** có source revision cùng request counter. Có thể bổ sung broker/outbox, Redis Cluster, network fault proxy và telemetry Collector tùy điều kiện.

Trong container, `localhost` trỏ vào chính container, không phải Redis ở host hay container khác. Vì vậy kiểm tra DNS alias, mapped port và cross-process write/read trước khi thử concurrency.

### 3.2. Docker Compose minh họa

~~~yaml
# Cần Dockerfile và source-test-stub riêng của dự án.
services:
  redis:
    image: redis:7.4-alpine
    networks: [cache-it]

  source-stub:
    image: local/cache-source-stub:test
    networks: [cache-it]

  app-a:
    image: local/product-api:test
    environment:
      SPRING_PROFILES_ACTIVE: integration-test
      SPRING_DATA_REDIS_HOST: redis
      SPRING_DATA_REDIS_PORT: "6379"
      PRODUCT_SOURCE_URL: http://source-stub:8080
      INSTANCE_ID: app-a
      CACHE_PREFIX: it-72:productCard::
    ports: ["18081:8080"]
    depends_on: [redis, source-stub]
    networks: [cache-it]

  app-b:
    image: local/product-api:test
    environment:
      SPRING_PROFILES_ACTIVE: integration-test
      SPRING_DATA_REDIS_HOST: redis
      SPRING_DATA_REDIS_PORT: "6379"
      PRODUCT_SOURCE_URL: http://source-stub:8080
      INSTANCE_ID: app-b
      CACHE_PREFIX: it-72:productCard::
    ports: ["18082:8080"]
    depends_on: [redis, source-stub]
    networks: [cache-it]

networks:
  cache-it: {}
~~~

Đây là **topology dạy học**, hai images `local/...` là images phải tự build và source-stub phải cung cấp endpoints điều khiển; không phải một Compose file tự chạy được nếu chưa chuẩn bị. `depends_on` không luôn bảo đảm app dependencies đã **ready**. Driver phải đợi Redis PING, source health và hai app readiness rồi xác minh A/B thực sự dùng cùng Redis.

### 3.3. Một namespace riêng cho mỗi run

~~~text
Redis prefix = it:<runId>:productCard:v4::
Source fixture = test run <runId>
INSTANCE_ID = app-a / app-b (phân biệt)
App source/Redis endpoints giống nhau giữa hai JVM
Cache codec/prefix/TTL version giống nhau khi test compatibility
~~~

Ưu tiên một Redis container riêng cho suite. Không dùng `FLUSHALL` hoặc `KEYS *` với Redis production/shared, không chỉnh Redis `CONFIG` và không xoá các keys ngoài namespace test. Cleanup containers, child processes và network fault rules kể cả khi assertion fail.

### 3.4. Nguồn chung cần một global counter

Một `static AtomicInteger` trong app A không nhìn thấy calls do app B tạo. Test nên đếm qua source-stub chung, DB audit hoặc coordinator nhận events từ **cả hai processes**.

API stub tự thiết kế:

~~~text
PUT  /__test/products/42
     {"revision":10,"priceMinorUnits":129000}
POST /__test/counters/reset
GET  /__test/counters
     {"product42Loads":1}
POST /__test/gates/product42/block-after-load
POST /__test/gates/product42/release
~~~

Các endpoints `/__test` **không phải Spring/Redis API mặc định**, chỉ bật trên isolated test network với test profile/ACL. Source counter phải phân biệt requests success, retries và conditional reads theo hợp đồng.

### 3.5. Readiness và process identity

~~~text
Start Redis -> PING ready.
Start source-stub -> /health ready.
Start app A and B -> health readiness and process IDs.
Verify A can populate a sentinel test value via Redis.
Verify B can read same sentinel.
Only then execute assertions.
~~~

Một `Thread.sleep(2000)` không phải điều kiện readiness: CI tải nặng sẽ gây flaky tests. Đặt deadline rõ và lưu logs của child processes khi timeout. PID trong các container namespaces có thể trùng giá trị số; dùng container identity/build instance label và chứng cứ independent runtime.

### 3.6. Lựa chọn orchestration

| Cách | Phù hợp | Giới hạn |
| --- | --- | --- |
| `ProcessBuilder` chạy hai JAR | Debug local JVMs và ports | Cần cleanup và đọc logs |
| Docker Compose | Topology rõ, dễ chạy thủ công | Build images/readiness/config |
| Testcontainers `GenericContainer` | Ownership theo JUnit, isolated dependencies | Cần Docker và app image |
| Kind/Kubernetes test cluster | Kiểm routing/pod lifecycle giống production | CI tốn tài nguyên |
| Two ApplicationContexts một JVM | Kiểm Spring wiring nhanh | Không chứng minh process isolation |
| In-memory fake Redis | Unit test policy | Không chứng minh Redis TTL/Lua/IO/failover |

Chạy unit tests trước, multi-process integration sau, và fault/load tests có kiểm soát riêng. Không dùng production data để chứng minh behavior test.

## 4. Kiểm thử nền tảng: A ghi, B đọc shared Redis

### 4.1. Fixture ProductCard

~~~json
{
  "tenantId": "test-t17",
  "productId": 42,
  "name": "Bàn phím",
  "currency": "VND",
  "priceMinorUnits": 129000,
  "sourceRevision": 10
}
~~~

Hai JVM phải cùng Redis endpoint, cache name, prefix, key/value serializers và TTL contract. Caller dùng **trusted tenant context** từ test auth; không lấy raw tenant query param làm quyền.

### 4.2. Luồng đo cross-process HIT

~~~text
GIVEN:
    Redis test namespace sạch.
    Caffeine A/B empty.
    Source Product42 rev10; source counter 0.

WHEN A GET /products/42/card:
    HTTP 200 rev10.
    Source counter == 1.
    Shared Redis key populated.

WHEN B GET /products/42/card:
    HTTP 200 rev10.
    Source counter STILL == 1.

WHEN B GET lần nữa:
    B có thể local HIT; source counter STILL == 1.
~~~

Nếu B không gọi DB, điều này chứng minh **đã tái sử dụng shared entry**, miễn rằng source-stub không tự cache và test thực sự gửi request tới B với L1 cold.

### 4.3. Local L1 và shared L2 là hai lớp độc lập

~~~text
A L1 HIT -> không cần Redis.
B L1 MISS -> Redis L2 HIT.
A local invalidate -> B L1 không tự bị xóa.
Redis DEL -> B L1 có thể vẫn giữ stale nếu thiếu coherence.
~~~

Do đó kiểm qua API read path tại cả hai JVM, không chỉ Redis CLI `GET`. Nếu Caffeine local TTL khác Redis TTL, test cần kiểm từng tầng.

### 4.4. Không nhầm negative cache với lỗi

| Outcome | Ý nghĩa |
| --- | --- |
| `HIT_VALID` | DTO decode/validate đúng scope và revision |
| `NEGATIVE_HIT` | NOT_FOUND được nguồn xác nhận và policy cho phép |
| `MISS` | Key vắng hoặc TTL hết |
| `CACHE_IO_ERROR` | Redis timeout/connection error |
| `DECODE_ERROR` | Bytes tồn tại nhưng codec/schema invalid |
| `HIT_STALE` | Bytes hợp lệ nhưng vượt freshness bound |

Một `404` từ nguồn do permission có thể là private denial, không được dùng làm global negative cache cho nhiều tenants.

### 4.5. Kiểm phiên bản serializer và prefix

~~~text
cache.name = productCard
prefix = it-72:productCard:v4::
key = trustedTenant:productId:locale:currency
value = typed ProductCard DTO schema v4
TTL = 120 seconds (ví dụ)
~~~

Không đủ chỉ so cấu hình string: cần chứng minh **A ghi thực sự đọc được ở B**; lỗi serializer giữa hai processes có thể khiến Redis GET thành công nhưng B parse thất bại.

### 4.6. Spring self-invocation có thể bypass @Cacheable

~~~java
@Service
class ProductService {
    public ProductCard getCard(long id) {
        return this.cachedLoad(id); // Có thể bypass Spring proxy.
    }

    @Cacheable("productCard")
    public ProductCard cachedLoad(long id) {
        return repository.load(id);
    }
}
~~~

Trong Spring proxy mode, lời gọi `this.cachedLoad` không đi qua caching advisor như khi gọi qua proxy. Test phải gọi qua Spring-managed service và không nhầm việc self-invocation gọi DB liên tục với Redis shared lỗi.

### 4.7. @Cacheable(sync = true) không mặc định là distributed lock

`@Cacheable(sync = true)` phụ thuộc cache provider/capabilities. Một Caffeine local single-flight phối hợp các threads trong JVM đó, **không khóa loader trên JVM khác**. Không mặc định Spring RedisCacheManager cung cấp distributed single-flight chỉ vì annotation. Kiểm bằng burst requests từ A/B và source counter toàn hệ.

### 4.8. Negative control giúp kiểm năng lực phát hiện

Chạy hai cấu hình đối chứng:

- **Cache bị vô hiệu / chỉ local:** B sau khi A warm phải gọi nguồn → tổng source count 2.
- **Redis shared đúng:** B sau A dùng Redis, tổng source count 1.

Nếu hai cấu hình đều count=1, test có thể bị lỗi (cùng process, counter sai, B chưa thực thi, hoặc nguồn stub tự cache). Test tốt phải **thất bại khi cố tình bỏ tính năng nó tuyên bố kiểm**.

## 5. Kiểm đúng hành vi Spring Cache trên hai JVM

### 5.1. Cấu hình RedisCacheManager rõ ràng

~~~java
@Configuration
@EnableCaching
public class ProductCacheConfig {
    @Bean("productCacheManager")
    RedisCacheManager manager(
            RedisConnectionFactory connectionFactory) {
        RedisCacheConfiguration cfg =
            RedisCacheConfiguration.defaultCacheConfig()
                .entryTtl(Duration.ofSeconds(120))
                .disableCachingNullValues()
                .computePrefixWith(
                    name -> "product:cache:v4:" + name + "::")
                .serializeValuesWith(
                    RedisSerializationContext.SerializationPair
                        .fromSerializer(
                            new Jackson2JsonRedisSerializer<>(
                                ProductCard.class)));

        return RedisCacheManager.builder(connectionFactory)
            .withInitialCacheConfigurations(
                Map.of("productCard", cfg))
            .disableCreateOnMissingCache()
            .build();
    }
}
~~~

Đây là ví dụ cho các phiên bản Spring Data Redis có DSL/constructor tương ứng; cần imports, DTO, Redis connection settings và **test run namespace** được inject từ cấu hình riêng ở môi trường test. Không copy prefix tĩnh của ví dụ cho CI jobs chạy song song. Typed serializer không tự đọc mọi schema cũ; test A ghi/B đọc phải có assertion cả ở serializer.

### 5.2. Authorization nằm ngoài cacheable method

~~~java
@Service
public class ProductReader {
    private final ProductCardCacheService cacheService;
    private final AuthorizationService auth;

    public ProductReader(ProductCardCacheService cacheService,
                         AuthorizationService auth) {
        this.cacheService = cacheService;
        this.auth = auth;
    }

    public ProductCard read(AuthenticatedUser user, long productId) {
        String tenant = auth.requireCanViewProduct(user, productId);
        return cacheService.cachedCard(tenant, productId);
    }
}

@Service
public class ProductCardCacheService {
    private final ProductRepository repository;

    public ProductCardCacheService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheManager = "productCacheManager",
        cacheNames = "productCard",
        key = "#p0 + ':' + #p1")
    public ProductCard cachedCard(String trustedTenant, long productId) {
        return repository.loadCard(trustedTenant, productId);
    }
}
~~~

Ví dụ lược imports/classes. Caller phải được kiểm quyền **trước** cache HIT; Spring có thể không chạy method body khi cache HIT. Key thực tế phải có mọi chiều ảnh hưởng representation (locale/currency/role hoặc projection) và validate freshness theo contract.

### 5.3. Không test bằng cách new đối tượng rồi gọi annotation

Sai:

~~~java
ProductCardCacheService svc =
    new ProductCardCacheService(fakeRepository);
svc.cachedCard("t17", 42L);
svc.cachedCard("t17", 42L);
// Không đi qua Spring caching proxy.
~~~

Đúng: gọi HTTP endpoint của A/B, hoặc một Spring-managed proxy trong integration test, và assert source counter từ nguồn chung. `@Cacheable` chỉ là metadata nếu proxy/cache manager chưa hoạt động.

### 5.4. @CacheEvict không tự tạo transaction liên hệ DB và Redis

Một service có thể update DB rồi evict cache:

~~~java
@Transactional
public void changePrice(long productId, long price) {
    repository.updatePrice(productId, price);
    cache.evict(productKey(productId));
}
~~~

Lệnh evict ở method body có thể chạy **trước DB commit**; ngay cả `@CacheEvict` trên một method transactional có thứ tự advisor và timing cần xác minh. Không coi DB+Redis là một transaction nguyên tử. Tùy correctness contract, cần after-commit synchronization, transactional outbox, revision/generation guard và test rollback.

### 5.5. Hai tầng cache không tự đồng bộ

Nếu A và B có Caffeine L1 và cùng Redis L2:

~~~text
A L1 HIT -> không gọi Redis.
B L1 HIT -> không gọi Redis.
Redis DEL sau DB commit -> không tự xóa L1 của A/B.
Lost invalidation -> B có thể giữ stale đến TTL/coherence gate.
~~~

Vì vậy phải có test đi qua API của từng JVM sau invalidation, không chỉ assert Redis key đã bị xóa.

### 5.6. CacheErrorHandler có thể biến Redis outage thành DB flood

Khi handler bỏ qua lỗi `GET` để method chạy xuống source, mọi JVM có thể fallback cùng lúc. Test cần assert:

- `CACHE_IO_ERROR` khác `MISS` và decode invalid.
- Source fallback bị giới hạn concurrency/rate/deadline.
- Không lưu HTTP 500/Redis exception thành ProductCard hợp lệ.
- Redis `PUT` lỗi được báo riêng theo policy.
- `EVICT`/`CLEAR` error sau commit không âm thầm bị che nếu dữ liệu cũ không được phép phục vụ.

### 5.7. @Cacheable(sync=true) không bảo đảm distributed single-flight

`sync=true` phụ thuộc cache provider. Nó có thể phối hợp load cùng key trong một JVM, nhưng **không được suy có mutex giữa các JVM**. RedisCacheWriter locking/non-locking options cũng không mặc định đồng nghĩa một distributed loader lock đủ mạnh cho mọi race; phải xem version và kiểm **actual global source call count** khi A/B đồng thời MISS.

### 5.8. Schema migration là test interoperability

Nếu A chạy reader/writer v3, B chạy v4:

~~~text
A writes namespace productCard:v3.
B reads namespace productCard:v4.
B may be cold and load authoritative source.

Alternatively:
B explicitly supports v3 reader and validated migration.
~~~

Không sửa suite để “pass” bằng cách xóa mọi v4 keys khi v3 reader không hiểu. Kiểm keyspaces, serializers, rollback plan, bounded source prewarm và invalidation cho các versions vẫn có traffic.

## 6. Orchestration bằng Testcontainers hoặc ProcessBuilder

### 6.1. Testcontainers với hai app images

Một khung Java:

~~~java
class MultiProcessCacheIT {
    static final Network NETWORK = Network.newNetwork();

    static GenericContainer<?> redis() {
        return new GenericContainer<>(
                DockerImageName.parse("redis:7.4-alpine"))
            .withNetwork(NETWORK)
            .withNetworkAliases("cache-redis")
            .withExposedPorts(6379)
            .waitingFor(Wait.forListeningPort());
    }

    static GenericContainer<?> app(String instanceId) {
        return new GenericContainer<>(
                DockerImageName.parse("local/product-api:test"))
            .withNetwork(NETWORK)
            .withEnv("SPRING_PROFILES_ACTIVE", "integration-test")
            .withEnv("INSTANCE_ID", instanceId)
            .withEnv("SPRING_DATA_REDIS_HOST", "cache-redis")
            .withEnv("PRODUCT_SOURCE_URL",
                     "http://source-stub:8080")
            .withEnv("CACHE_TEST_NAMESPACE", "run-72")
            .withExposedPorts(8080)
            .waitingFor(Wait.forHttp("/actuator/health/readiness")
                            .forPort(8080).forStatusCode(200));
    }

    // Trên test setup: start Redis và source-stub trước.
    // Sau đó start app("app-a"), app("app-b").
    // Test driver dùng app.getHost() và getMappedPort(8080).
    // On teardown: stop các containers rồi close NETWORK.
}
~~~

Đây là **khung hướng dẫn**, cần JUnit lifecycle, imports, một source-stub container có network alias, app images thực và proper teardown. Chỉ khi A/B là containers/processes thật mới chứng minh independent JVM. Hai `ApplicationContext` trong cùng `@SpringBootTest` vẫn thuộc một OS process.

### 6.2. ProcessBuilder chạy hai JAR riêng biệt

~~~java
ProcessBuilder a = new ProcessBuilder(
    "java", "-jar", "product-api-test.jar",
    "--spring.profiles.active=integration-test",
    "--server.port=18081",
    "--instance.id=app-a");

ProcessBuilder b = new ProcessBuilder(
    "java", "-jar", "product-api-test.jar",
    "--spring.profiles.active=integration-test",
    "--server.port=18082",
    "--instance.id=app-b");

Process processA = a.start();
Process processB = b.start();

// Cần:
 // stdout/stderr redirection hoặc draining,
 // Redis/source configuration được inject,
 // health checks và timeout,
 // destroy()/destroyForcibly() trong teardown.
~~~

Ví dụ chưa gồm all required config và imports. Trên CI, nên dùng allocated ports thay vì cố định `18081/18082` để tránh conflicts. `ProcessBuilder` có thể bị deadlock khi child output pipe đầy nếu không drain; cần quản lý stdout/stderr.

### 6.3. Mạng nội bộ khác host mapped ports

~~~text
Inside Docker network:
    app-a -> cache-redis:6379
    app-b -> source-stub:8080

On test host:
    appA.getHost():appA.getMappedPort(8080)
    appB.getHost():appB.getMappedPort(8080)
~~~

Không đưa host mapped port vào nơi client bên trong container đã có network alias. Không kỳ vọng `localhost:6379` bên app-a là Redis container.

### 6.4. Chờ readiness thay vì sleep đoán mò

Trình tự:

1. Start Redis, wait PING.
2. Start source, wait health và reset counters.
3. Start A/B, wait readiness.
4. Assert distinct process/container identities.
5. Verify cả hai kết nối cùng Redis và source.
6. Warm one test sentinel qua A rồi verify tại B.
7. Chạy tests có deadline và cleanup qua `finally`/teardown.

Nếu lệnh chờ vượt deadline, fail có diagnostics chứ không tiếp tục test với một JVM chưa sẵn sàng.

### 6.5. Coordinator dùng chung cho synchronization

Trong một JVM có thể dùng `CountDownLatch`. Nhưng A/B khác JVM không chia sẻ Java object này. Dùng test coordinator qua network:

~~~text
A reaches test hook "afterLoad" -> signals coordinator.
Driver waits /gate/reached with timeout.
B commits new source revision and signals success.
Driver releases gate.
A continues cache.put.
~~~

Các test hooks chỉ được expose ở isolated test profile/network, không tạo debug endpoint mà user production có thể điều khiển transaction. Chọn release order dựa trên explicit events, không dựa vào `Thread.sleep(50)`.

### 6.6. Observability từ nơi độc lập với các JVM

Đếm source calls qua source-stub hoặc database audit, không qua `static AtomicInteger` của A. Các metrics bổ sung nên ghi instance ID hữu hạn để phân biệt B/C; sampled traces chỉ hỗ trợ điều tra, **không phải bộ đếm request đáng tin**.

### 6.7. Fault injection đúng phạm vi

Muốn thử Redis timeout, dùng network fault proxy như Toxiproxy trong sandbox hoặc disconnect interface của test container phù hợp. Để thử JVM crash, kill **chỉ app-a test process**. Muốn thử Redis failover, phải có Redis replica/Sentinel/Cluster topology; kill một Redis node độc lập chỉ mô phỏng **outage**, không chứng minh failover có HA.

### 6.8. Giữ diagnostics có giới hạn

Lưu logs đã redact của cả hai JVM, build/version IDs, test random seed, barrier checkpoint, source revisions, Redis TTL/key count trong test, fault proxy settings và thời điểm assertion fail. Không lưu secret/PII, không đưa test-run random ID thành metric label production, và phải cleanup containers/child processes sau cả test pass lẫn fail.

## 7. TTL, eviction và các đường HIT/MISS khi nhiều JVM

### 7.1. TTL của Redis và TTL Caffeine có thể khác nhau

Ví dụ:

~~~text
Redis L2 TTL: 120 giây
Caffeine L1 expireAfterWrite: 15 giây

T0 A populates Redis and local A.
T1 B reads Redis, populates local B.
T2 A L1 expires; B L1 may still be present.
T3 Redis entry expires; A/B may still have L1 values depending timing.
~~~

Với TTL local và Redis được cấu hình riêng, không thể suy “Redis key hết hạn” đồng nghĩa mọi JVM ngay lập tức MISS. Kiểm **từng tầng** qua API read path và bằng Caffeine/Redis metrics hoặc test hooks. Với business freshness chặt, value metadata như `sourceRevision` hoặc `freshUntil` phải được kiểm khi phục vụ.

### 7.2. Test TTL không nên phụ thuộc mili giây chính xác

Sai:

~~~java
Thread.sleep(2000);
assertNull(redis.get(key)); // Rất dễ flaky khi CI tải cao.
~~~

Nên:

~~~text
GIVEN Redis test key TTL ~2s.
ASSERT key tồn tại và TTL > 0 ngay sau put.
POLL đến deadline tối đa 5s:
    key absent -> PASS về expiration.
    deadline -> FAIL với observed TTL/metrics.
ASSERT next request goes to source nếu L1 cũng đã hết hạn
       hoặc được bypass trong test.
~~~

Đặt deadline có slack vì Redis TTL resolution, scheduling và network timing. Phân biệt `TTL -1` (key không có expiry) và `-2` (key không tồn tại) khi dùng Redis TTL command. Không dùng virtual JVM clock để kỳ vọng Redis server TTL tự chạy nhanh; hai đồng hồ thuộc hai hệ khác nhau.

### 7.3. Cache TTL không chứng minh dữ liệu nguồn còn mới

~~~text
T0 ProductCard source rev10 được cache TTL=120s.
T1 DB commit rev11.
T2 Redis key còn TTL 100s.
T3 B GET -> rev10 nếu không có invalidation/coherence policy.
~~~

Redis TTL chỉ giới hạn **tuổi kể từ lần ghi**; nó không biết DB đã update. Test cần kiểm invalidation/version hoặc đo maximum stale lag theo contract. Đừng viết một assertion “TTL chưa hết thì rev10 được phép” cho dữ liệu buộc read-after-write.

### 7.4. Test về expireAfterAccess và expireAfterWrite

Caffeine có thể cấu hình:

- `expireAfterWrite`: dựa trên thời điểm tạo/thay value.
- `expireAfterAccess`: có thể kéo dài thời gian tồn tại khi tiếp tục truy cập.
- `refreshAfterWrite`: là **điều kiện đủ để khởi động refresh theo provider semantics**, không mặc định xóa ngay entry hoặc đồng nghĩa TTL.

Nếu dùng expireAfterAccess cho data có freshness bound tuyệt đối, một hot key có thể được truy cập mãi và vẫn chứa revision cũ nếu không có cơ chế refresh/invalidation. Test hai JVM với reads liên tục để kiểm stale age, không chỉ test idle key hết hạn.

### 7.5. TTL jitter và dồn hết hạn

Nhiều keys được populate cùng đợt có thể hết TTL đồng thời:

~~~text
10.000 keys inserted at T0
fixed TTL = 300s
T0+300s: burst of misses -> Redis/DB/vendor spike
~~~

Để test phòng tránh stampede/cold-expiry:

1. Seed 1.000 keys với TTL cùng giá trị và tải đọc có kiểm soát.
2. Đo MISS/s, source QPS và API p99 quanh expiry.
3. Bật TTL jitter hoặc admission/refresh policy **không vượt freshness contract**.
4. Chạy cùng offered load và random seed, so peak QPS/p99.
5. Ghi global duplicate loads và rejected fallback, không chỉ aggregate hit rate.

TTL jitter không thay tính đúng đắn: nếu data chỉ được phép stale tối đa 60 giây, không kéo TTL vượt 60 giây chỉ để giảm nguồn tải.

### 7.6. Eviction do dung lượng khác expiration do TTL

Redis `maxmemory` có thể evict keys theo policy, trong khi TTL là thời hạn. Redis metrics như `evicted_keys` và `expired_keys` có ý nghĩa khác nhau. Một test memory pressure cần **Redis container test riêng** với cấu hình được phép, không thay maxmemory trên production/shared.

Không assert “key số 42 chắc chắn bị evict đầu tiên” nếu policy gần đúng hoặc dùng sampling; thay vào đó kiểm memory cap, eviction counters, access pattern, source load budget và correctness của các requests sau eviction.

### 7.7. Local eviction tạo khác biệt giữa các JVM

Caffeine A có working set lớn có thể evict Product42, trong khi Caffeine B còn giữ. Sau đó:

~~~text
A GET Product42:
    L1 MISS -> Redis L2 HIT.

B GET Product42:
    L1 HIT, không có Redis GET.

Redis key expired:
    A may load source;
    B may still serve L1 under its independent TTL.
~~~

Một test chỉ đọc Redis `PTTL` không xác nhận app B đã ngừng phục vụ value. Đo via API và thêm cache tier outcomes.

### 7.8. Test cache clear/purge không tự chứng minh consistency

Một lần `Redis DEL` có thể làm Redis MISS nhưng không clear mọi Caffeine L1. Nếu bài test để app A tự evict local cache rồi gọi lại A, nó có thể pass dù B giữ stale. Luôn thực hiện **cross-process post-invalidation read** với ít nhất một node không tham gia write.

### 7.9. Giá trị stale hợp lệ cần chính sách riêng

Một result có thể được phục vụ theo `stale-if-error` khi source lỗi nếu **đã được xác thực, thuộc đúng tenant và chưa vượt stale absolute bound**. Không có quyền áp policy này cho authorization, checkout price hoặc dữ liệu đã bị thu hồi quyền nếu contract không cho. Test cả source healthy, source outage và elapsed stale bound; không dựa vào Redis TTL còn là bằng chứng được phép stale.

## 8. Invalidation sau commit và lan truyền giữa các tiến trình

### 8.1. Write path và read path phải cùng được kiểm

~~~mermaid
sequenceDiagram
    participant B as JVM B writer
    participant DB as Database
    participant R as Shared Redis
    participant A as JVM A reader
    B->>DB: BEGIN, UPDATE product rev11
    DB-->>B: COMMIT success
    B->>R: Invalidate or version advance
    R-->>B: ACK
    A->>R: Redis GET or version check
    R-->>A: MISS / rev11 required
    A->>DB: Load rev11 if required
~~~

Sơ đồ là đường **lý tưởng**. Trong hệ thật, A có thể HIT Caffeine L1 mà không GET Redis; B có thể crash giữa DB commit và Redis invalidation; hoặc một event invalidation có thể trễ. Test cần mô tả ranh giới commit/ACK và điều kiện freshness.

### 8.2. Test sau commit thành công

~~~text
Given:
    A and B have cached Product42 rev10.
    DB source has rev10.

When:
    B PATCH Product42 -> DB commit rev11.
    Wait until chosen invalidation ACK/requiredRevision visible.

Then:
    Redis or version gate no longer accepts rev10.
    A GET and B GET respect configured freshness contract.
    Source call counts and resulting cache revisions are recorded.
~~~

Nếu contract cho phép stale 2 giây, test đo **lag bound**, không assert ngay trên mọi nanosecond. Nếu contract yêu cầu read-after-commit mạnh, chọn read path/ack đủ đảm bảo, không chỉ asynchronous best-effort event.

### 8.3. Test DB rollback

~~~text
A caches rev10.
B starts transaction intended to produce rev11.
B UPDATEs but transaction ROLLBACKs.
A/B read again.
Expected: no phantom rev11 served or persisted.
~~~

Nếu `@CachePut` đã ghi rev11 trước commit rồi DB rollback, cache có dữ liệu không tồn tại ở nguồn. Test cố ý inject exception/rollback và kiểm Redis+HTTP results. Đây là lỗi có thể tồn tại dù Redis GET/SET đều thành công.

### 8.4. Evict trước commit có thể bị nạp lại bản cũ

~~~text
T0 B updates DB but not yet committed rev11.
T1 B invalidates Redis rev10.
T2 A GET Redis MISS.
T3 A reads source committed rev10.
T4 A SET Redis rev10.
T5 B commits rev11.
T6 Redis still rev10 unless a later invalidate/guard exists.
~~~

Bài test điều khiển barrier ở T1/T4 và commit ở T5 để chứng minh race. Giải pháp thường gồm invalidation sau commit, outbox và **revision/generation guard**, nhưng lựa chọn cụ thể tùy business contract.

### 8.5. Post-commit event có thể trễ hoặc mất

Transactional outbox có thể làm:

~~~text
DB transaction:
    UPDATE Product42 rev11
    INSERT outbox ProductChanged(rev11)
    COMMIT

Worker:
    read durable outbox event
    invalidate Redis/version watermark
    propagate L1 invalidation
    mark event processed when required steps durable
~~~

Outbox giảm mất event giữa DB và queue nhưng **không loại bỏ delivery lag** hay đảm bảo tất cả local L1 đã invalidate ngay. Test consumer delayed, worker killed after Redis DEL but before ACK, event replay và Caffeine subscriber offline.

### 8.6. Pub/Sub không bảo đảm offline node nhận replay

Redis Pub/Sub truyền messages theo cơ chế không lưu lịch sử để replay cho subscriber vắng mặt. Kịch bản test:

~~~text
A caches rev10 in Caffeine L1.
A disconnects from invalidation Pub/Sub.
B commits rev11 and publishes invalidation.
A reconnects.
A attempts GET Product42.
~~~

Nếu A chỉ phụ thuộc Pub/Sub, nó có thể tiếp tục HIT rev10. Test phải chứng minh một trong các chiến lược đã thiết kế: clear/revalidate on reconnect, short safe L1 TTL, requiredRevision check, broker có durable log/checkpoint hoặc fail closed nếu không chắc.

### 8.7. Redis Streams consumer group không mặc định broadcast cho mọi JVM

Trong một consumer group, một message thường được phân công cho một consumer thành viên; **không tự suy mỗi JVM trong group đều nhận invalidation**. Nếu mọi JVM cần xóa L1, cần topology fan-out/broadcast hoặc coherence/version gate phù hợp. Test với A/B/C để bắt trường hợp chỉ một node nhận event.

### 8.8. Replay/out-of-order/duplicate events

~~~text
Source commits: rev10 -> rev11 -> rev12.
Consumer receives: event rev12, then rev11, then rev12 again.

Expected:
    cache must not regress from rev12 to rev11;
    processing duplicate rev12 idempotent;
    requiredRevision watermark monotonic.
~~~

Không chỉ assert worker “đã xử lý ba messages”. Xác minh **API response revision** ở A/B sau từng bước và Redis version state. Nếu event chỉ dùng để `DEL` key, out-of-order events không nhất thiết gây regress tự động; nguy cơ chính xuất hiện khi consumer nạp/ghi snapshot hoặc khi loader race. Phân biệt các implementation.

### 8.9. Crash sau commit và trước invalidation

Một failure injection:

~~~text
B COMMIT DB rev11.
B crashes before publishing invalidation.
A GET Product42.
Outbox/repair worker later resumes.
~~~

Nếu chưa có outbox hoặc periodic reconciliation, Redis/Caffeine có thể stale đến TTL. Test phải đo bound và recovery path; không đưa kết quả “A trả rev10 một lần” thành pass nếu contract cấm stale.

### 8.10. Không đồng nhất Redis invalidation với HTTP/CDN invalidation

Nếu ứng dụng còn HTTP Cache-Control/CDN, Redis key eviction **không tự xóa** cached HTTP response. Bài test cần tách tầng: backend DTO cache và shared HTTP response cache có key/purge/policy riêng. Với private/tenant data, không dùng shared CDN cache response cá nhân hóa để thay cơ chế phân quyền.

## 9. Cache stampede và phối hợp loader giữa các JVM

### 9.1. Hai loại burst cần thử

**Một hot key:** 100 requests Product42 đồng thời, 50 vào A và 50 vào B, cả L1/L2 đều cold. **Nhiều keys:** 100 requests vào 100 Product IDs khác nhau, trong khi source chỉ cho phép 20 calls song song.

Single-flight per-key có thể xử lý trường hợp đầu mà vẫn quá tải nguồn ở trường hợp hai. Test phải đo **global source calls, max in-flight, rejected fallback, p95/p99**, không chỉ Redis hit rate.

### 9.2. Đồng bộ hai JVM mà không tự gây deadlock

~~~text
Driver starts 50 calls to A and 50 to B.
Every call signals "entered read path" at a test gateway.
Source stub blocks actual loaders, not all incoming requests.
Driver waits for at least one loader and concurrent arrivals.
Driver releases source gate and collects responses/counters.
~~~

Nếu đợi **100 source calls** mới mở gate, một implementation single-flight đúng có thể chỉ gửi 1 source call và test sẽ bị treo. Tách gateway arrival barrier khỏi source loader gate; dùng deadline.

### 9.3. Phân biệt local và distributed single-flight

~~~text
JVM A: 50 same-key calls -> local single-flight -> 1 loader.
JVM B: 50 same-key calls -> local single-flight -> 1 loader.

Total source calls = 2.
~~~

Đây có thể đúng nếu hệ chỉ hứa single-flight trong từng JVM. Nếu yêu cầu **distributed coalescing**, assertion phải kiểm số source requests xuyên các JVM. `synchronized` hoặc `@Cacheable(sync=true)` không tự là distributed lock.

### 9.4. Redis lease là một phương án, không phải phép màu

~~~text
SET lock:Product42 ownerToken NX PX 3000
  acquired: source load, validate, guarded cache PUT
  not acquired: bounded wait, re-read cache, limited fallback
~~~

Dùng unique owner token và release so sánh token:

~~~lua
if redis.call('GET', KEYS[1]) == ARGV[1] then
    return redis.call('DEL', KEYS[1])
end
return 0
~~~

Một Redis lease TTL **không chặn** worker chậm tiếp tục ghi sau khi lease hết. Với writes nhạy cảm, cần generation/source revision guard hoặc fencing token được nguồn thực thi. Đừng dùng cache lock thay idempotency cho payment/side effects.

### 9.5. Kịch bản lease expiry bắt buộc

~~~text
A gets lock tokenA, loads rev10, then pauses.
A lease expires.
B gets lock tokenB, loads rev11.
A resumes and releases/puts.
~~~

Kỳ vọng: A không xóa lock B; A không được put rev10 khi requiredRevision là 11; cache và final responses tuân thủ freshness. Vì lease hết, test có thể thấy **hai source calls** mà không thể coi đó là lỗi nếu contract chỉ nói bounded retries, không phải at-most-one forever.

### 9.6. Crash và follower timeout

Các ca kiểm:

- Leader success → waiters re-read valid result.
- Leader failure → controlled error hoặc bounded retry.
- Leader crash → lock expires, B được tiếp quản trong timeout.
- Redis unavailable → không có unlimited DB/vendor calls.
- Follower wait quá deadline → không chờ vô hạn.
- Cả A/B cùng đọc nhiều keys → global bulkhead chặn source overload.

Một source QPS thấp nhưng HTTP p99 cực xấu cũng không đạt mục tiêu. Đo `singleflight_wait_seconds` và retries cùng source QPS.

### 9.7. TTL avalanche và rolling deploy

~~~text
V3 namespace warm.
V4 rollout changes namespace.
V4 starts with cold hot-set.
A/B/C generate high concurrent MISS rate.
~~~

Test cold-start, warm steady-state và TTL expiry burst riêng. Nếu prewarm, dùng bounded rate/concurrency; không populate 10.000 keys cùng lúc và không tăng TTL vượt freshness contract. Theo dõi Redis memory peak khi hai namespaces cùng tồn tại.

### 9.8. Chỉ số tối thiểu

| Chỉ số | Giải thích |
| --- | --- |
| `source_calls_total` | Calls tại nguồn từ mọi JVM |
| `source_max_inflight` | Peak concurrent calls |
| `cache_miss_total` per tier | L1/L2 có thật sự MISS? |
| `loader_role=leader/waiter` | Coordination có tác dụng? |
| `lock_acquired/expired/rejected` | Lease behavior |
| `fallback_rejected_total` | Source overload protection |
| API p95/p99, 5xx | Ảnh hưởng user và budget |

Các tên là minh họa, không phải auto-export names mặc định. Không gắn raw cache key/user ID vào production metric labels.

## 10. Stale-fill race: loader cũ ghi sau writer mới

### 10.1. Race không thể chứng minh bằng sleep ngẫu nhiên

~~~mermaid
sequenceDiagram
    participant A as JVM A loader
    participant DB as Database
    participant B as JVM B writer
    participant C as Redis
    A->>C: GET Product42 -> MISS
    A->>DB: SELECT Product42 rev10
    DB-->>A: rev10
    Note over A: Pause before cache PUT
    B->>DB: UPDATE + COMMIT rev11
    B->>C: Invalidate and advance generation
    A->>C: PUT Product42 rev10
    Note over C: Stale fill if no version guard
~~~

Một test ngẫu nhiên lặp 1.000 lần có thể vẫn không chạm thứ tự này. Dùng test gate **sau khi A đã nhận rev10 nhưng trước khi PUT**, rồi cho B commit rev11 trước khi release A.

### 10.2. Giao thức barrier nhiều tiến trình

~~~text
A:
  load Product42 rev10
  notify coordinator "A_LOADED_REV10"
  wait before Redis PUT

Driver:
  wait A_LOADED_REV10 with deadline

B:
  commit rev11
  apply requiredRevision/generation advance
  acknowledge chosen consistency point

Driver:
  release A

A:
  attempt guarded PUT
  return according to read freshness contract
~~~

Không pause trước A SELECT, vì nếu A query **sau** B commit, nó có thể nhận rev11 và test không còn kiểm stale-fill. Coordinator cần timeout và tránh endpoint test tồn tại trên production.

### 10.3. Generation và revision không cùng khái niệm

Ví dụ:

~~~text
product:{t17:42}:generation = 8
product:{t17:42}:minimumRevision = 11
product:{t17:42}:value = ProductCard rev11

A observed generation=7 before fetching rev10.
B committed rev11 and advanced generation to 8.
A PUT with observed 7 -> REJECT.
~~~

Check generation cùng PUT phải **atomic** trong Redis khi nhiều JVM thao tác. Trong Redis Cluster, các keys cần được kiểm trong cùng Lua/multi-key operation phải ở cùng hash slot (ví dụ cùng `{t17:42}`); không gộp tất cả products vào một hash tag khiến single hot shard.

Nếu source có nhiều DB replicas, read replica có thể trả rev10 **ngay sau commit rev11**; minimum revision check vẫn cần thiết, không chỉ so wall-clock.

### 10.4. Test PUT rejected chưa chứng minh response an toàn

Một loader A nhận rev10, PUT bị từ chối vì generation thay, nhưng vẫn có thể trả object rev10 trong HTTP 200. Nếu business contract cấm stale sau commit, test phải assert **response cuối cùng**, không chỉ Redis cache content:

- Redis không regress về rev10.
- HTTP A không trả rev10 ngoài allowed stale bound.
- HTTP B/C subsequent GET đọc revision đủ mới.
- A retry/revalidate/fail trong request deadline.
- Source call count và retry budget không bùng nổ.

### 10.5. Kiểm rollback và commit boundary

Ép:

~~~text
A loads rev10 and pauses.
B starts transaction, writes rev11 but ROLLBACKs.
A resumes.
Expected: no cache entry rev11 from aborted transaction.
~~~

Một cache PUT/EVICT quá sớm có thể khiến hệ trả dữ liệu không tồn tại trong DB. Test DB rollback, writer crash after commit, consumer delayed và race với nạp từ replica stale.

### 10.6. Compare-and-delete khi một entry hỏng được sửa đồng thời

~~~text
A Redis GET -> corrupt bytes X.
B SET same key -> valid bytes Y.
A DEL key unconditionally -> destroys Y (wrong).
~~~

Redis Lua so raw bytes:

~~~lua
local current = redis.call('GET', KEYS[1])
if current and current == ARGV[1] then
    return redis.call('DEL', KEYS[1])
end
return 0
~~~

`ARGV[1]` phải là exact raw binary bytes, không phải JSON đã được reserialize. Test A nhìn X, B thay bằng Y, A compare-and-delete X trả 0 và Y vẫn còn. Lỗi reader v3 không hiểu schema v4 cũng **không đồng nghĩa** value v4 corrupt cần xóa.

### 10.7. CAS-delete không thay guarded PUT

Nếu A xóa đúng bytes hỏng X rồi reload rev10 từ replica và SET vô điều kiện, nó vẫn có thể ghi đè rev11 của B. Hãy thử cùng một workflow:

~~~text
decode fail -> targeted CAS-delete
bounded source load
source revision validation
atomic generation guarded PUT
validate response freshness
~~~

Cần cả hai cơ chế vì chúng bảo vệ **hai operations khác nhau**.

### 10.8. Bảng giới hạn cơ chế

| Kỹ thuật | Bảo vệ | Không tự bảo vệ |
| --- | --- | --- |
| Local mutex/single-flight | Duplicate loads trong JVM | Cross-JVM |
| Redis lease | Coordination trong thời gian lease | Stale worker sau expiry |
| Fencing/epoch check | Stale writer khi source/cache thực thi check | DB+Redis atomic transaction |
| Source revision check | Cache không ghi revision thấp hơn yêu cầu | Caller authorization |
| After-commit invalidation | Không invalidate trước commit | Lost events và L1 coherence |
| Transactional outbox | Durable event publication intent | Instant cross-JVM propagation |
| CAS-delete exact bytes | Không xóa bản mới đã được thay | Stale refill sau đó |

Một test riêng cho Redis lock pass không có nghĩa toàn bộ cache consistency đạt yêu cầu; cần kết hợp correctness, liveness và tải nguồn.

## 11. Fault injection: lỗi Redis, network và tiến trình chết

### 11.1. Phân biệt lỗi cache và lỗi nguồn

| Lỗi | Tín hiệu chính | Không được kết luận |
| --- | --- | --- |
| Redis GET timeout | Cache IO error | Key MISS hoặc corrupt |
| Redis SET timeout | Unknown write result nếu request timeout | PUT chắc chắn thất bại |
| Redis OOM/`noeviction` | SET có thể bị từ chối | DB/source đã rollback |
| Redis connection refused | Cache unavailable | Dữ liệu cache đã bị xóa |
| DB timeout | Source unavailable | Negative-cache NOT_FOUND |
| JSON decode failure | Bytes tồn tại nhưng không đọc được | Redis server hỏng |
| L1 stale | Local value lỗi freshness/coherence | Redis shared data cũng stale |
| Broker/PubSub disconnect | Invalidation event có thể mất | Redis key chắc đã hết hạn |

Một request Redis `SET` timeout có thể đã được Redis thực thi nhưng response không tới client. Nếu downstream logic retry, phải thiết kế idempotency/version guard thay vì giả định “timeout nghĩa lệnh không xảy ra”. Test cả state cuối và retry behavior.

### 11.2. Redis bị cắt kết nối riêng cho A

~~~text
Given:
    A and B share healthy Redis, Product42 rev10 cached.

Fault:
    Cut A -> Redis network only.
    Keep B -> Redis healthy.

Actions:
    A GET Product42.
    B GET Product42.

Expected:
    A follows bounded bypass/fail policy.
    B still can HIT Redis.
    A source fallback does not flood DB.
    No unauthorized/stale value from A.
~~~

Dùng một network proxy hoặc network rule tại **test network**; không chặn Redis production. Đây là phép thử partition ứng dụng–Redis, **khác Redis server outage**. Sau reconnect, A phải kiểm trạng thái L1/invalidation/revision phù hợp.

### 11.3. Redis server down và phục hồi

~~~text
T0: Redis responds, keys warm.
T1: Stop isolated Redis test node.
T2: Both A/B GET and handle cache error according to policy.
T3: Restart Redis test node (state may or may not persist).
T4: Retry with bounded reconnect/backoff.
T5: Cache HIT/MISS/source QPS stabilize.
~~~

Nếu Redis container được cấu hình không persistence, restart có thể làm mất data; nếu có AOF/RDB, còn phụ thuộc durability semantics. Đừng dự đoán chính xác mọi key tồn tại sau restart. Assert **read correctness và liveness**, rồi đo warming/source load.

### 11.4. Failover khác restart single-node Redis

Muốn test **Redis failover** cần topology tương ứng (replica + Sentinel hoặc Redis Cluster) và client cấu hình đúng. Stop một single-node Redis **chỉ** test outage, không chứng minh HA.

Các điều kiện cần kiểm:

- Client phát hiện master change/redirect và reconnect.
- GET/SET retry theo deadline; tránh retry storm.
- Không ghi source revision thấp hơn minimum sau failover.
- Replica có thể chưa nhận write mới do asynchronous replication.
- `MOVED`/`ASK`, socket reconnect, connection pool metrics được theo dõi.
- Không tuyên bố Redis failover có zero data loss nếu replication contract không bảo đảm.

### 11.5. Test OOM và eviction policy trong Redis cô lập

~~~text
Redis test maxmemory set low.
Policy A: noeviction -> some SET fail with OOM.
Policy B: allkeys-lru or appropriate policy -> eviction occurs.
A and B generate cache writes under controlled load.
~~~

Kỳ vọng:

- Không báo cache PUT thành công khi Redis đã từ chối.
- Source data vẫn được validate nếu endpoint cho phép trả không cache.
- `evicted_keys`/`expired_keys` phân biệt.
- Không infinite warmup/retry khi Redis gần đầy.
- Backend source QPS và p99 được giữ trong budget.
- Memory limits không gây OOMKilled của process một cách vô kiểm soát.

**Chỉ thay `maxmemory` trong Redis container do test sở hữu**, không dùng `CONFIG SET` trên Redis shared thật.

### 11.6. Kill JVM A khi đang giữ lock hoặc đang load nguồn

~~~text
A acquired distributed loader lease for Product42.
Source stub pauses A after load starts.
Driver forcibly kills process A.
B begins same-key read.
~~~

B phải hồi phục sau lease timeout/retry policy và không dùng một L1 value từ A (A đã chết). Global source counter có thể ghi source request từ A dù A chưa trả response. Test không trông đợi exactly-once network calls nếu protocol chỉ đảm bảo bounded duplicate load.

### 11.7. Kill consumer sau Redis DEL nhưng trước event ACK

~~~text
B commit rev11 + durable outbox event.
Consumer C executes Redis DEL.
C crashes before ACK.
Worker restarts, replays event.
~~~

Một event được xử lý hai lần phải không làm cache regress; invalidation `DEL` thường idempotent với cùng key, nhưng logic refresh/SET/version không mặc định như vậy. Kiểm Caffeine L1 subscriber behavior, event dedupe và required revision monotonicity.

### 11.8. Nguồn lỗi cùng lúc với cache

Test ma trận:

| Redis | Source | Policy giả định | Kỳ vọng |
| --- | --- | --- | --- |
| Healthy/HIT | Down | Cached data valid và còn fresh | Có thể trả HIT |
| Healthy/MISS | Down | Không có fallback | Controlled 503/5xx |
| Timeout | Healthy | Bounded bypass được phép | Trả source data hoặc fail nếu hết budget |
| Timeout | Down | Không có validated stale | Fail closed, không bịa DTO |
| Healthy/stale | Down | Stale-if-error được phép | Chỉ trả trong absolute stale bound |
| Healthy/corrupt bytes | Down | Decode fail | Không thể serve corrupted value |
| Healthy/HIT | Auth revoked | Quyền cần xác minh ngay | Không dùng cached ALLOW |
| Redis fails during PUT | Source healthy | Cache là performance copy | Có thể trả source DTO nếu policy cho phép |

Không dùng một global `catch(Exception) { return null; }` để biến tất cả lỗi thành MISS, và không dùng stale cho payment/permission state khi contract cấm.

### 11.9. Network fault test phải có rollback

Test script cần tự khôi phục blocked connections, restarted containers và network proxy settings trong `finally`. Nếu không, test kế tiếp có thể fail do fault của test trước, tạo flaky tests khó điều tra. Timeouts phải đủ để phân biệt **test fixture chưa ready** với ứng dụng thực sự deadlock.

### 11.10. Tính đúng đắn sau khôi phục quan trọng hơn chỉ hết lỗi

Sau outage, assert:

- B/A GET trả đúng source revision và tenant.
- Cache lỗi phục hồi mà không đột biến source load vượt budget.
- Redis reconnect không tái dùng cached security decision đã bị revoke.
- Traces/metrics phản ánh error→fallback→healthy transitions.
- Không có lock mồ côi không hết hạn và pending repair queue vô tận.
- TTL/eviction/invalidation behavior trở lại contract.

## 12. Rolling deploy, multi-tenancy và an toàn dữ liệu trong shared cache

### 12.1. Hai release cùng truy cập Redis là điều kiện bình thường

~~~text
A: product-api v3, JSON ProductCard schema v3
B: product-api v4, JSON ProductCard schema v4
Both use one Redis server.
~~~

Nếu dùng **cùng physical namespace** nhưng hai serializers không tương thích, B có thể GET bytes do A ghi rồi decode fail; A có thể hiểu schema v4 là corrupt và xóa nhầm key mới. Đây là lỗi **reader/writer compatibility**, không nhất thiết bytes bị hỏng.

### 12.2. Ma trận reader–writer

| Reader | Writer v3 bytes | Writer v4 bytes | Kỳ vọng theo thiết kế |
| --- | --- | --- | --- |
| v3 | Valid | Có thể unsupported | Tách namespace, không xóa v4 |
| v4 chỉ hiểu v4 | Unsupported | Valid | Cold v4 namespace hoặc migrate |
| v4 dual reader | Decode/migrate nếu hợp lệ | Valid | Validate schema và revision |
| v4 reader với unknown v5 | Không liên quan | Unknown future | Không auto-delete future key |

Một integration suite dùng **hai images khác versions** mới thấy lỗi deployment skew; chạy hai instances cùng v4 không đủ.

### 12.3. Namespace versioned và cold-start cost

~~~text
shop:cache:v3:productCard::t17:42
shop:cache:v4:productCard::t17:42
~~~

Tách namespace giảm codec collision và giúp rollback, nhưng có thể nhân memory trong rolling deploy và tạo v4 MISS storm. Test:

- V3 vẫn đọc v3 và không xóa v4.
- V4 warm v4 trong source budget.
- DB commit/invalidation áp dụng đủ các namespaces đang phục vụ.
- Old prefix có TTL/retention/cleanup plan.
- Sau rollback, user response vẫn đúng, không âm thầm dùng data từ incompatible codec.

### 12.4. Shared key không đủ tenant dimension gây leak

Hai tenants có cùng Product ID:

~~~text
Tenant t17, Product42 -> price=129000 VND
Tenant t18, Product42 -> price=99000 VND

Incorrect key:
    product:42

Correctly scoped key:
    product:<trustedTenant>:42:<locale>:<currency>
~~~

Test:

~~~text
A GET Product42 as test tenant t17.
B GET Product42 as test tenant t18.
Assert B never receives price/name/security scope of t17.
Reverse order B then A.
Try same user switching tenants after membership check.
~~~

Đừng chỉ thay `X-Tenant-Id` do client tự gửi rồi coi nó là trusted. Hệ phải xác thực tenant membership và object authorization trước cache HIT. Key có tenant ID cũng không thay authorization khi quyền bị thu hồi.

### 12.5. Cache access không được bỏ qua authorization trên HIT

~~~java
@Cacheable(cacheNames = "orderSummary", key = "#orderId")
public OrderDto getOrder(long orderId, Authentication caller) {
    authorization.requireCanRead(caller, orderId);
    return repository.load(orderId);
}
~~~

Ví dụ này có rủi ro: trên HIT, `@Cacheable` method body có thể không chạy. Dữ liệu order thuộc user/tenant khác có thể bị trả ra. Test API A/B khi đã warm cache với cùng ID và với quyền vừa bị thu hồi. Sửa bằng boundary authentication/authorization **trước caching proxy** và scoped key/invalidation theo policy.

### 12.6. Invalidation khi chuyển tenant hoặc revoke entitlement

~~~text
T0 A has permission to document42.
T1 A caches document summary in JVM A/Redis.
T2 Admin revokes permission.
T3 A reads through JVM B, then JVM A.
~~~

Với contract no-stale authorization, cả hai responses phải fail closed/deny sau điểm cam kết tương ứng. Test lost event, L1 offline và stale-fill để xác minh. Không coi Redis DEL một key là bằng chứng mọi permissions ở mọi JVM đã thay.

### 12.7. Không đưa PII/token vào test logs hoặc cache key không kiểm soát

Với test users:

- Dùng synthetic user IDs/tenant IDs, không dùng production PII.
- Không log bearer tokens, session cookies, raw Redis values/keys nếu chứa secrets.
- Không tạo metrics có label user ID hoặc hàng triệu random keys.
- Dùng opaque test correlation IDs có retention ngắn.
- Kiểm Redis ACL/test credentials không mở ra host public.
- Không dùng HTTP shared CDN cache cho personalized response khi test backend Redis scoped cache.

### 12.8. Negative cache và lỗi auth phải phân biệt

Một user không có quyền có thể nhận `404` để tránh tiết lộ resource tồn tại. Không cache global NOT_FOUND dưới `product:42` rồi áp cho mọi user. Test response sau các thứ tự:

~~~text
B unauthorized -> receives 404 (private decision).
A authorized -> must still receive 200 own data.
A authorized warm -> B unauthorized must not receive A's data.
~~~

Nếu negative caching theo tenant/permission thật sự được phép, cần key/freshness và permission revision riêng; không coi timeout/403/5xx là authoritative absence.

### 12.9. Redis Cluster và multi-key atomicity khi nhiều JVM

Nếu cache dùng Redis Cluster, Lua/multi-key operations có hash-slot constraints. Test riêng:

- Generation key và value key có cùng hash tag nếu cần atomic script.
- Slot migration/redirect không làm client lặp PUT stale.
- Batch MGET/MSET đúng client/topology semantics.
- Retries sau timeout không thay thứ tự revision.
- Không tự cho rằng `MULTI/EXEC` xuyên DB và Redis là transaction end-to-end.

Cluster test tốn hạ tầng hơn single Redis container, nên dùng một suite riêng khi production thực sự có Redis Cluster.

### 12.10. Redis Pub/Sub invalidation và durable event log có contract khác nhau

Nếu dùng Pub/Sub, offline node không có lịch sử để replay. Nếu dùng Redis Streams, **consumer group load-balances messages giữa members**, không mặc định broadcast một event đến từng JVM local cache. Test phải phản ánh fan-out architecture thực tế, tránh tạo bài test “A nhận event” rồi suy B cũng nhận.

### 12.11. Rolling deploy test cần cả rollback

~~~text
Start all v3.
Roll B to v4, A remains v3.
Update Product42 to rev11.
Verify both readers obey contract.
Roll A to v4.
Roll B back to v3.
Verify no decode-purge loop, stale leak or uncontrolled source load.
~~~

Các bước rollback là test compatibility, không phải khuyến khích downgrade trên production thiếu planning. Đo memory/eviction khi hai namespaces cùng tồn tại và lỗi decode theo app version.

### 12.12. Không chỉ test cùng vùng mạng

Một deployment multi-AZ có Redis/DB RTT khác single Docker bridge. CI same-host giúp kiểm protocol/concurrency, **không chứng minh production cross-AZ latency**. Sau khi correctness tests pass, chạy latency/fault/load tests gần network topology thực và đo p95/p99; không giả định một Redis GET local 1ms nghĩa production cũng vậy.

## 13. Đo hiệu năng và correctness ở cấp toàn cụm

### 13.1. Một cache test có ít nhất ba nhóm số đo

| Nhóm | Metric hoặc invariant | Câu hỏi |
| --- | --- | --- |
| API | p50/p95/p99, throughput, 5xx, timeout | Request thực có nhanh/ổn định? |
| Cache | Usable HIT/MISS/ERROR, stale/invalid outcomes | Value cache có dùng được không? |
| Cache tiers | Caffeine L1, Redis L2 HIT/latency/evictions | Tầng nào gây hiệu quả hoặc lỗi? |
| Source | Global calls, duplicate loads/key | Có giảm DB/vendor calls? |
| Source capacity | Max in-flight, pool wait, 429, retry | Có vượt source budget? |
| JVM | Heap, allocations, GC pause | Cache L1 có tốn RAM/CPU? |
| Redis | Used memory, RSS, expired/evicted keys | Cache shared có vừa capacity? |
| Consistency | Revision mismatch, stale violations | Có giữ freshness contract? |
| Security | Cross-tenant/scope violation | Có leak dữ liệu? |
| Invalidation | Commit-to-invalidation lag, missed events | Có coherence đúng bound? |
| Recovery | Reconnect/reload time, queue backlog | Có phục hồi sau fault? |

Các tên metric triển khai tùy thư viện và registry. **Trace được sampling không được dùng làm source-call counter chính thức.** Nên lấy counters/histograms độc lập và traces để giải thích một số request bất thường.

### 13.2. Raw Redis HIT và usable HIT không giống nhau

~~~text
usable_hit_rate
  = validated_authorized_fresh_cache_hits_served
    / logical_cache_lookup_attempts

raw_redis_hit_rate
  = Redis GETs returning bytes
    / Redis GET attempts

source_requests_avoided
  = baseline_actual_source_calls - cached_actual_source_calls
~~~

Một Redis GET trả bytes nhưng schema hỏng/tenant sai/revision cũ **không phải usable HIT**. Không cộng mẫu số L1+L2 một cách mù quáng thành “hit rate toàn hệ” khi mỗi request có thể nhìn hai tiers.

### 13.3. Ví dụ tính giảm source calls

Giả định 10.000 read requests trong test cố định:

~~~text
Không cache:
    actual source calls = 10,000

Redis shared, ba JVM:
    usable cache hits = 9,200
    actual source calls = 950
    (gồm retries, refresh, duplicate loads, prewarm)

Source calls avoided = 10,000 - 950 = 9,050
Observed call reduction = 90.5%
~~~

Đây là **phép tính minh họa**, không phải benchmark. Cache HIT/MISS counters không thay actual outbound calls khi có retries/refresh. Với vendor tính phí, đo chargeable calls theo hợp đồng, kể cả conditional `304` nếu provider tính quota.

### 13.4. Percentile của cluster không bằng trung bình các percentiles

~~~text
A p99 = 200ms (100 requests)
B p99 = 50ms (100,000 requests)

(200+50)/2 = 125ms != cluster p99
~~~

p99 của toàn cluster phải lấy từ histograms/observations theo request distribution cùng route/status/window, không tính trung bình p99 mỗi JVM hoặc cộng p99 Redis + p99 DB. Một vài MISS chậm có thể quyết định p99 dù HIT rate cao.

### 13.5. Tách workload windows

Đo riêng:

1. Cold start sau deploy/key version switch.
2. Warm steady state.
3. TTL expiry burst.
4. Invalidation/write burst.
5. Redis timeout/failover.
6. Source 429/retry và DB pool saturation.
7. Rolling schema migration.
8. Restart/recovery/re-warm.

Không lấy latency trung bình gộp các giai đoạn để tuyên bố tất cả trường hợp đã cải thiện.

### 13.6. Offered load khác completed throughput

Khi overload, một closed-loop load generator có thể tự giảm request rate vì phải chờ response, che queueing. Ghi cả **offered requests/s**, completed/s, queued/rejected, timeouts và latency distribution. Một nguồn có source max inflight 20 nhưng queue backlog 10.000 vẫn có thể vi phạm API SLO.

### 13.7. Traffic distribution quyết định kết quả cache

Test với một hot key, 100 hot keys, 10.000 keys có skew, cold keys, write-heavy workload và payload p99 lớn. Đặt seed cố định và giữ source RTT, số JVM, TTL, DB capacity, auth context nhất quán khi so hai chiến lược. Một suite chỉ đọc Product42 có thể có HIT 99% nhưng không dự đoán hiệu quả trên long-tail traffic.

### 13.8. Memory L1 nhân theo số JVM

Nếu mỗi JVM giữ 100 MiB Java live payload, 20 JVM có thể giữ tổng khoảng 2 GiB payload chưa kể object/metadata overhead. Redis có additional key memory/fragmentation, replica buffers và snapshots. Đo per-node Caffeine estimatedSize/GC, Redis memory/evictions và payload size distribution, không chỉ entry count × average bytes.

### 13.9. HIT tốt nhưng sai dữ liệu vẫn fail

~~~text
Redis GET p99: 4ms
Usable HIT: 97%
Source QPS: low
Stale-read violations: >0
Cross-tenant violations: >0
~~~

Đây là **correctness/security FAIL** dù hiệu năng đẹp. Test phải ưu tiên các invariants mà sản phẩm cam kết, không cho cache hit rate che stale hoặc data leakage.

### 13.10. Bảng điền kết quả đo thật

| Metric | Không cache | Caffeine local | Redis shared | L1+L2 có coherence |
| --- | --- | --- | --- | --- |
| API p95/p99 | Đo | Đo | Đo | Đo |
| Source calls/s | Đo | Đo | Đo | Đo |
| Duplicate source loads/key | Đo | Đo | Đo | Đo |
| Usable cache HIT | Không áp dụng | Đo | Đo | Đo |
| Redis RTT | Không áp dụng | Không áp dụng | Đo | Đo |
| JVM heap/GC | Đo | Đo | Đo | Đo |
| Redis memory/eviction | Không áp dụng | Không áp dụng | Đo | Đo |
| Invalidation lag | Không áp dụng | Nếu có | Đo | Đo |
| Fallback errors | Đo | Đo | Đo | Đo |
| Stale/scope violations | Đo | Đo | Đo | Đo |

Không tự điền số benchmark không được đo. Test correctness nên giữ traffic fixture và yêu cầu dữ liệu ổn định; load test performance nên có baselines/uncertainty và cả failure outcomes.

## 14. CI và kiểm thử deterministic: tránh flaky tests

### 14.1. Deterministic nghĩa là thứ tự race được kiểm chứng

~~~text
A reached after-load-before-put.
B committed revision 11.
B completed chosen invalidation/version step.
Driver released A.
A PUT was rejected.
Final API response satisfied freshness contract.
~~~

Một test chỉ gọi `Thread.sleep(100)` rồi update DB không bảo đảm thứ tự; CI khác CPU load có thể pass/fail ngẫu nhiên. Tạo test gates/barriers với **timeout và acknowledgment**; xác nhận thứ tự bằng event log/test coordinator.

### 14.2. Barrier phải có deadline và diagnostics

Ví dụ logic:

~~~text
waitUntil("A_LOADED_REV10", deadline=5s)
waitUntil("B_COMMITTED_REV11", deadline=5s)
release("A_BEFORE_PUT")
awaitResponses(deadline=10s)
~~~

Các số là ngưỡng minh họa. Khi timeout, báo barrier đang chờ, A/B health, source counter, Redis state và redacted logs; luôn release/cleanup để không giữ JVM treo sau fail.

### 14.3. Fake JVM clock không điều khiển Redis TTL

Clock injection rất hữu ích với unit test Java TTL/freshness policy. Redis server dùng thời gian của nó, không tự tăng theo `Clock.fixed` trong JVM test. Redis TTL integration test phải dùng TTL ngắn thật và bounded polling có slack, không assert một giá trị TTL chính xác đến 1ms.

### 14.4. Cô lập state giữa các tests

Mỗi test cần:

- Source fixture/revision và global counter đã reset.
- Redis namespace test mới hoặc targeted cleanup được xác minh.
- Caffeine L1 **trên mọi JVM** được reset khi điều kiện test yêu cầu cold start.
- Pending invalidation events/repair jobs đã drain theo policy.
- Test gates/coordinator được đưa về trạng thái ban đầu.
- Network proxy/fault injection đã restore.
- Container startup/health đã xác minh.

Nếu test A trước đó đã warm Product42, test B có thể pass vì cache có sẵn. Tách test-run prefix/database giúp tránh false positives và collisions khi CI chạy song song.

### 14.5. Reuse containers có tradeoff

Testcontainers reuse có thể giảm startup cost, nhưng Redis/service stub state còn sót sẽ làm tests phụ thuộc nhau. Nếu reuse, cần namespace/run ID, cleanup/fixture reset và không để một test kill Redis đang được suite khác dùng. Với chaos/failover tests, isolated containers thường dễ xác minh hơn.

### 14.6. Phân lớp CI để không bỏ correctness quan trọng

| Suite | Nội dung | Tần suất gợi ý |
| --- | --- | --- |
| Unit | Key canonicalization, TTL/freshness, codec, generation logic | Mỗi commit |
| Single-process Spring | Cache proxy, Redis serializer, CacheErrorHandler | Mỗi commit |
| Two-process smoke | A populate/B HIT, tenant isolation | Mỗi PR |
| Deterministic concurrency | Stale-fill, CAS-delete, lock owner race | PR hoặc nightly theo ngân sách |
| Redis Cluster/broker | Failover, slot constraints, lost/reordered events | Nightly hoặc dedicated |
| Load/chaos | p99, memory, source overload, cross-AZ RTT | Staging theo thay đổi lớn |

Đây là cadence tham khảo, không phải yêu cầu cố định. Những regression bảo mật hoặc stale-fill trọng yếu nên được đưa vào CI đủ thường xuyên để bắt sớm.

### 14.7. Đừng che flaky test bằng retry toàn bộ suite

“Pass ở lần chạy lại” có thể do dirty cache, sleep đoán mò, readiness sai, port conflict, source counter chưa reset, local locks hoặc Redis container restart. Lặp lại test để thu bằng chứng là hữu ích, nhưng **không coi xanh sau retry là root cause đã hết**.

Checklist:

1. Có hai JVM/process identities thật không?
2. Redis/source endpoints có chung như kỳ vọng không?
3. Barrier đạt checkpoint đúng thứ tự chưa?
4. TTL test dùng bounded polling chưa?
5. Caffeine của cả A/B đã reset chưa?
6. Test fixture source counter và revision có đúng run không?
7. Fault proxy rules đã cleanup chưa?
8. Production-like advisor/serializer config có được bật không?
9. Assertions có kiểm API response freshness/tenant không?
10. CI overload/scheduling có vượt test deadline hợp lý không?

### 14.8. Test logs có thể giúp nhưng không được lộ dữ liệu

Khi fail, giữ app A/B logs đã redact, image tags, version, barrier timeline, source request IDs test, Redis key/TTL diagnostics trong sandbox, fault settings và các trace IDs có quyền truy cập. Không lưu passwords, bearer tokens, PII hoặc raw customer DTO vào test artifacts. Không dùng random run ID làm metric label production.

### 14.9. Test invalidation phải nhìn API B chứ không chỉ Redis key

Sai về phạm vi:

~~~text
A evicts Redis key.
Test asserts Redis GET -> nil.
PASS (nhưng B Caffeine L1 vẫn có thể chứa rev10).
~~~

Test đúng còn gửi request tới **JVM B** và assert revision, authorization, stale bound theo contract. Một source call count đúng cũng chưa chứng minh HTTP response mới, vì loader có thể giữ object rev10 trong memory.

### 14.10. Những gì CI một máy chưa chứng minh

Hai containers trên một Docker host vẫn là **hai processes thật**, đủ kiểm protocol Redis, process-local vs distributed lock và race. Nhưng điều đó chưa mô phỏng hết multi-AZ RTT, region failover, real vendor quotas, Kubernetes preStop/rolling rescheduling hoặc production data distribution. Chạy fault/load test trong staging topology thích hợp cho các yêu cầu đó, không lấy p99 local làm production p99.

## 15. Runbook: vì sao test shared cache pass ở A nhưng fail ở B?

### 15.1. Bước đầu: kiểm điều kiện nhiều tiến trình có thật

~~~mermaid
flowchart TD
    FAIL["A/B shared-cache test FAIL"] --> P{"A/B là processes độc lập?"}
    P -- Không --> FIXP["Sửa harness/process isolation"]
    P -- Có --> R{"A/B cùng Redis endpoint/namespace?"}
    R -- Không --> FIXR["Fix DNS, prefix, profile, serializer"]
    R -- Có --> H{"B cache lookup HIT/MISS/ERROR?"}
    H -- ERROR --> E["Redis IO, decode, ACL, client version"]
    H -- MISS --> M["TTL, eviction, key mismatch, L1 isolation"]
    H -- HIT --> V{"Value được chấp nhận và đúng revision/scope?"}
    V -- Không --> C["Freshness, tenant, invalidation, stale-fill"]
    V -- Có --> S["Check source calls, p99, duplicate loads"]
~~~

Đầu tiên xác nhận **hai independent JVMs/containers**, đúng Redis/source endpoints. Không mất thời gian chỉnh TTL khi app B thực tế đang kết nối một Redis khác.

### 15.2. Triệu chứng và hướng kiểm

| Triệu chứng | Giả thuyết | Bằng chứng cần xem |
| --- | --- | --- |
| A warm xong B vẫn query DB | Prefix/key/serializer lệch, TTL quá ngắn | Redis physical key, A/B configs |
| B Redis GET bytes nhưng API 500 | Deserialize schema mismatch | Codec versions và error kind |
| A/B cùng key nhưng data khác | L1 stale hoặc tenant key collision | API revision/scope và L1 state |
| Source calls=1 dù cache tắt | Counter chỉ ở A hoặc stub tự cache | Global source audit/negative control |
| Spring @Cacheable không chạy | Self-invocation/proxy không bật | Spring-managed call path |
| Hai JVM cùng gọi DB trên một key | Local lock, không distributed coalescing | Source request timeline/lease metrics |
| Lock bị xóa khi chủ mới lấy | Unlock không so token | Lua compare-owner test |
| Rev10 xuất hiện sau rev11 | Stale-fill hoặc replica lag | Barrier timeline, generation, revisions |
| Redis key đã DEL nhưng B trả rev10 | Caffeine L1 bỏ lỡ invalidation | L1 local cache, event lag/reconnect |
| B chỉ lỗi sau deploy v4 | Schema/key prefix incompatibility | Reader/writer matrix |
| Redis outage làm DB hết pool | Unbounded fallback/retry | Source QPS, bulkhead, pool pending |
| Test fail chỉ ở CI | Sleep/readiness/state leak/port conflicts | Coordinator/containers logs |
| Cache HIT cao nhưng tenant sai | Key thiếu scope hoặc auth sau cache HIT | Two-tenant test response |
| Một Redis failover test không hồi phục | Topology chưa HA hoặc client config sai | Replica/Sentinel/Cluster setup |
| Heap/GC tăng khi L1 warm | Local cache capacity/payload objects | JVM heap, Caffeine size/evictions |

### 15.3. Bước 1 — Đối chiếu deployment và config

Ghi: app A/B image/JAR builds, JVM IDs, Spring profiles, Redis host/port/DB, Redis Cluster/sentinel config, key prefix, cache name, serializer/codec schema version, Caffeine TTL/size và source endpoint.

Không log raw Redis credentials. Với Redis Cluster, DB selection/key slot semantics không giống single-node; không mang một test setup sai qua Cluster mà vẫn kỳ vọng kết quả.

### 15.4. Bước 2 — Xem global source counter và actual cache path

Một lần A GET sau clear:

~~~text
Source counter 0 -> 1
Redis key absent -> created
B L1 cold -> Redis GET HIT
Source counter remains 1
~~~

Nếu B counter=2, xem Redis B lookup outcome, TTL, key canonicalization và serializer. Nếu B trả data đúng nhưng counter tăng, cache sharing chưa có hiệu quả như yêu cầu. Nếu B counter=1 nhưng trả sai tenant/revision, đó là **correctness failure**.

### 15.5. Bước 3 — Reproduce race bằng barrier

Khi nghi stale-fill, đặt A sau source-load/before-cache-put, cho B commit rev11/advance generation, rồi release A. Ghi Redis value revision, put accept/reject và response cuối. Không thay race bằng nhiều requests ngẫu nhiên nếu cần kết luận chính xác.

Khi nghi lock owner race, ép A lease expiry rồi B lấy lock. A cleanup không được xóa token B; source update/revision guard phải tránh stale put sau lease.

### 15.6. Bước 4 — Tách lỗi event delivery với lỗi listener

Một Redis DEL đã hoàn tất nhưng L1 B vẫn stale có thể do:

- Invalidation event không được publish.
- Pub/Sub subscriber B offline, không có replay.
- Listener nhận nhưng xử lý lỗi.
- Listener xóa sai key/canonicalization.
- Consumer group không broadcast event tới B.
- A/B dùng cache region namespaces khác nhau.
- B đã nạp lại rev10 từ DB replica lag sau invalidation.

Kiểm event transport metrics, consumer checkpoint, reconnection, source revision và API B. **Chỉ nhìn event producer log “published” không chứng minh B đã apply.**

### 15.7. Bước 5 — Phân biệt infrastructure outage và correctness bug

Redis GET timeout là cache availability issue; một Redis GET trả bytes của tenant khác là security issue; DB rev10 sau commit rev11 là source consistency issue; nhiều Redis GET liên tiếp sau TTL có thể là key churn/eviction. Mỗi trường hợp có remedy khác nhau.

Không tự tăng TTL để giảm MISS khi business stale bound đã bị vi phạm; không xóa Redis toàn bộ để sửa một serializer v3/v4 incompatibility khi writer cũ vẫn chạy. Không dùng `FLUSHALL` trên môi trường shared/production để “làm test sạch”.

### 15.8. Bước 6 — Kiểm rollback/recovery

Sau khi sửa:

1. Chạy lại failing deterministic scenario với cùng fixture.
2. Chạy đối chứng cache disabled/local-only để test còn phát hiện lỗi.
3. Chạy cả A/B request orders đảo chiều.
4. Chạy cùng-key và many-key stampede.
5. Chạy Redis outage + source fallback bounds.
6. Chạy revoke/tenant isolation và stale-fill guard.
7. Kiểm API p95/p99, source QPS, Redis memory sau warmup.
8. Kiểm cleanup/fault proxy và test flakiness qua nhiều CI runs.

### 15.9. Postmortem phải phân biệt kiến trúc với test harness

Một báo cáo có cấu trúc:

~~~text
Scenario:
  Two Spring Boot JVMs sharing Redis, source Product42.

Expected:
  A warm; B HIT; no additional source request;
  rev11 after invalidation; no stale-fill.

Observed:
  B loaded source again; or B returned rev10 after commit.

Root cause:
  e.g. B had distinct cache prefix;
  or Pub/Sub event missed while B offline.

Reproduction:
  Process identities, barrier order, Redis/source fixtures.

Impact:
  Correctness, freshness, source QPS, p99, tenant exposure.

Mitigation:
  Correct prefix/codec, reconnect revalidation, guarded put.

Verification:
  Re-run A/B multi-process test, source counter,
  response revisions and fault regression.
~~~

Một bug test setup như sai Docker alias không chứng minh Redis không chia sẻ được; ngược lại một test giả lập hai contexts trong cùng JVM không chứng minh distributed mechanism đã đúng. Báo cáo cần nêu rõ loại bằng chứng.

### 15.10. Tiêu chí kết thúc điều tra

Không đóng lỗi chỉ vì requests đã trả 200 hoặc p99 tốt. Cần xác nhận:

- Hai JVM chia sẻ Redis/nguồn đúng như thiết kế.
- Tính đúng đắn tenant/revision/authorization đạt contract.
- Source calls/duplicate loads trong budget.
- TTL/eviction/invalidation/reconnect không làm data stale vượt bound.
- Worker crash/lease expiry không hồi sinh cache cũ.
- Không còn flaky dependencies hoặc state leak giữa CI tests.
- Tài nguyên test/production không bị ảnh hưởng bởi fault injection.

**Sửa test harness trước khi kết luận kiến trúc sai; sửa kiến trúc trước khi tuyên bố performance đã tốt.**

## 16. Bài thực hành tổng hợp: kiểm thử hai JVM dùng chung Redis

### 16.1. Bối cảnh

Một dịch vụ Spring Boot quản lý danh mục sản phẩm có:

~~~text
ProductCard:
  tenantId, productId, locale, currency,
  displayPriceMinorUnits, sourceRevision

GET   /products/{id}/card?locale=vi-VN&currency=VND
PATCH /products/{id}/price
GET   /products/{id}/availability
~~~

Hai JVM A/B có Caffeine L1 tùy chọn và cùng Redis L2. PostgreSQL (hoặc một source stub chung) là nguồn dữ liệu. Một writer commit thay đổi qua transactional outbox; các JVM nhận invalidation events hoặc dùng source revision gate.

~~~mermaid
flowchart TD
    DRIVER["Integration test driver"] --> A["JVM A / app-a"]
    DRIVER --> B["JVM B / app-b"]
    A --> L1A["Caffeine L1 A"]
    B --> L1B["Caffeine L1 B"]
    A --> R[("Redis shared L2")]
    B --> R
    A --> S[("Source DB / test stub")]
    B --> S
    DRIVER --> G["Barrier/fault coordinator"]
    A --> G
    B --> G
    S --> OUTBOX["Durable outbox event"]
    OUTBOX --> W["Invalidation worker"]
    W --> R
~~~

Source revision bắt đầu ở 10, sau đó writer B cập nhật lên 11 và 12. Tenant t17 và t18 có cùng Product ID 42 nhưng giá khác nhau. **Giá checkout cần được xác thực với nguồn**, không chốt theo bản hiển thị stale.

### 16.2. Nhiệm vụ 1 — Chuẩn bị process isolation

1. Chạy Redis test container cô lập, source chung và test driver.
2. Khởi chạy A và B là **hai JVM/processes** riêng, xác nhận instance IDs.
3. Cấu hình cùng Redis network alias và cache namespace/run ID.
4. Bật RedisCacheManager và tùy chọn Caffeine trong mỗi JVM.
5. Ghi rõ TTL, value serializer/schema, key canonicalization.
6. Đảm bảo test profile chỉ expose test coordinator/gates trong mạng cô lập.
7. Tạo readiness checks và cleanup containers/processes khi test fail.
8. Chứng minh A ghi sentinel qua Redis và B đọc sentinel được.

### 16.3. Nhiệm vụ 2 — Cross-process cache HIT cơ bản

~~~text
Test 1:
  source Product42 rev10.
  A GET -> source count=1.
  B GET -> source count remains 1.
  both return correct tenant/locale/currency/revision.

Test 2:
  disable Redis cache, keep separate local caches.
  A GET -> count=1.
  B GET -> count=2.
  This negative control proves test can detect missing sharing.

Test 3:
  B L1 warm.
  A updates shared Redis.
  B must obey L1 freshness/invalidation contract.
~~~

Không chỉ assert response status 200; phải so **payload, version và source calls**.

### 16.4. Nhiệm vụ 3 — TTL, eviction và freshness

1. Đặt test TTL ngắn trên Redis, dùng bounded polling đến expiry.
2. Assert Redis `PTTL` hợp lệ rồi hết hạn, không test exact milliseconds.
3. Phân biệt B Caffeine L1 còn value hay đã hết.
4. Cấu hình Redis test memory pressure, đo `evicted_keys` và source QPS.
5. So TTL fixed với TTL jitter nếu có.
6. Đổi source rev11 khi Redis key vẫn còn TTL; xác minh policy invalidation/freshness.
7. Với public data được phép stale, đo stale age max.
8. Với authorization/checkout, fail closed hoặc authoritative verification theo contract.

### 16.5. Nhiệm vụ 4 — Stampede và distributed coalescing

~~~text
Case A: 100 requests cùng Product42, chia A/B.
Expected:
    source loads bounded theo contract;
    no duplicate load storm;
    latency/waiters trong budget.

Case B: 100 requests cho 100 Product IDs.
Expected:
    source concurrency <= configured global source budget;
    retries/backoff bounded; no unbounded queue.

Case C: A acquires lock, then crashes.
Expected:
    B eventually recovers after lease timeout;
    stale worker cannot erase B's new lock.
~~~

Nếu hệ không có distributed single-flight, mô tả rõ giới hạn local coalescing, không tự ghi kỳ vọng exactly-one source call cho mọi failure case.

### 16.6. Nhiệm vụ 5 — Invalidation, lost event và stale-fill

1. Cả A/B warm Product42 rev10.
2. B commit DB rev11; đo thời điểm commit và invalidation ACK.
3. A và B đọc lại theo consistency/freshness contract.
4. Ngắt invalidation subscriber ở A, commit rev12, reconnect A.
5. Xác minh A không dùng rev10/rev11 ngoài bound; kiểm reconciliation/clear-on-reconnect.
6. Gửi events rev12 rồi rev11 rồi rev12; không regress dữ liệu.
7. Pause loader A sau khi load rev10, commit rev11 từ B, release A; guarded PUT phải reject.
8. Nếu guarded PUT reject, HTTP A không được trả rev10 khi stale bị cấm.
9. Pause A trước cache DEL corrupt, cho B repair value, assert compare-and-delete không xóa bản B.
10. Test DB rollback không tạo cache state chưa commit.

### 16.7. Nhiệm vụ 6 — Redis/network/source faults

- Chặn Redis connection riêng cho A; B phải tiếp tục đọc Redis bình thường.
- Dừng Redis test node, đo fallback và reconnect.
- Giả lập Redis `SET` OOM/timeout, kiểm outcome.
- Kill A khi đang có lease/loader, kiểm B phục hồi.
- Cho source DB down sau một Redis MISS, không trả fake DTO.
- Cho source vendor `429 Retry-After` nếu module dùng external API, kiểm rate/retry budget.
- Nếu hạ tầng thật có Redis Sentinel/Cluster, thử failover/slot migration riêng.
- Đảm bảo cleanup mọi fault rules và không thao tác Redis production/shared.

### 16.8. Nhiệm vụ 7 — Tenant isolation và rolling deploy

~~~text
A as tenant t17 -> Product42 price=129000.
B as tenant t18 -> Product42 price=99000.
Reverse order after caches warmed.
No cross-tenant value under any cache HIT path.

Run v3 and v4 apps concurrently.
Test serializer compatibility or versioned namespaces.
Check invalidation while both versions serve traffic.
Roll back one app; no codec purge loop.
~~~

Kiểm authorization **trước cache HIT**; không chỉ thêm tenant ID vào key rồi giả định đã bảo mật. Không dùng raw PII/token trong keys/metrics hoặc CI logs.

### 16.9. Nhiệm vụ 8 — Kết quả đo và acceptance criteria

| Kiểm tra | Cần có bằng chứng |
| --- | --- |
| Hai JVM độc lập | Process/container identities và logs |
| Redis shared | A warm, B HIT và global source count đúng |
| Namespace/key | Canonical tenant/locale/currency và prefix |
| Cache HIT/MISS | Usable outcomes, không nhầm Redis raw HIT |
| TTL & eviction | Redis expiration vs memory eviction |
| Coalescing | Source duplicate loads/key, leader/waiter metrics |
| Source protection | Max in-flight, rejected fallback, p95/p99 |
| Invalidation | Revision response và lag sau commit |
| Event loss | Reconnect/reconciliation không stale quá bound |
| Stale-fill | Guard rejects old loader AND final HTTP response valid |
| Redis fault | Graceful fail/reconnect trong deadline |
| Crash/restart | No stuck lease; correct cache recovery |
| Tenant isolation | A/B không nhận data của tenant khác |
| Rolling deploy | V3/v4 reader–writer compatibility |
| Performance | Baseline vs cached source calls, API p99 |
| Memory | Redis/Caffeine footprint và GC |

Không điền số giả. Dùng test fixtures với nguồn chung, traffic mix giống nhau giữa các biến thể, và ghi cả failed requests, timeouts và correctness violations.

### 16.10. Câu hỏi tự đánh giá

- Vì sao hai threads dùng chung `CacheManager` chưa chứng minh shared Redis giữa hai JVM?
- Làm sao xác nhận A và B là **independent OS processes**?
- Vì sao `localhost` trong container có thể trỏ nhầm Redis?
- Source call counter ở `static AtomicInteger` của A có đo được requests từ B không?
- Tại sao cần negative control “tắt shared cache”?
- Trạng thái nào phân biệt raw Redis HIT với usable HIT?
- `@Cacheable(sync=true)` có mặc định tạo distributed lock không?
- Spring self-invocation ảnh hưởng test `@Cacheable` như thế nào?
- Redis TTL và Caffeine expireAfterWrite có cùng đồng hồ không?
- Khi Redis DEL thành công, B Caffeine có tự clear không?
- Khi nào TTL hết hạn mà source chưa thay đổi, khi nào source đổi trước TTL?
- Vì sao `Cache-Control`/CDN không được suy ra từ Redis invalidation?
- Eviction do `maxmemory` khác TTL expiration thế nào?
- Single-flight per-key có giới hạn tổng 100 keys khác nhau không?
- Một Redis lease hết hạn rồi A tiếp tục chạy có nguy cơ gì?
- Vì sao unlock phải so owner token?
- Fencing token/source revision khác local mutex như thế nào?
- Một source call sau lock expiry có thể lặp mà vẫn không vi phạm contract nào?
- Tại sao test chờ 100 source loaders có thể deadlock với single-flight đúng?
- Tại sao race test phải pause sau source SELECT nhưng trước cache PUT?
- Guarded PUT rejected có chứng minh final response không stale không?
- Cần làm gì khi DB read replica trả revision cũ sau commit?
- Vì sao không nên evict Redis trước DB commit nếu chưa có guard?
- Transactional outbox giải quyết được điều gì và chưa giải quyết được điều gì?
- Redis Pub/Sub có replay event cho subscriber offline không?
- Consumer group của Redis Streams có tự broadcast event cho mọi JVM không?
- Khi event rev12 tới trước rev11, outcome nào phải monotonic?
- Redis SET timeout có chứng minh lệnh chắc chắn không được thực hiện không?
- Single-node Redis restart có phải một failover test thành công không?
- Làm sao test memory eviction mà không phá Redis production?
- Vì sao một reader v3 không hiểu schema v4 không nên tự xóa mọi key v4?
- Tenant ID trong cache key có thay resource authorization không?
- Tại sao percentile toàn cluster không bằng trung bình p99 của hai JVM?
- Vì sao sampled traces không nên dùng làm bộ đếm source calls?
- Virtual clock trong JVM có tự tăng TTL của Redis server không?
- Khi test flaky, điều gì cần kiểm trước khi thêm retry/sleep?
- Những acceptance criteria nào cho thấy hệ vừa giảm tải nguồn, vừa bảo vệ tính đúng đắn?

**Kết luận:** Trong chương **Kiểm thử**, kiểm chứng **cache dùng chung qua nhiều tiến trình** đòi hỏi ít nhất hai Spring Boot JVM độc lập, một Redis/nguồn chung và một test driver đo kết quả từ **toàn hệ**. Test A warm–B HIT là bước đầu; các trường hợp quyết định còn gồm TTL/eviction khác tầng, invalidation sau commit, sự kiện trễ/mất/sai thứ tự, cache stampede, lock lease expiry, stale-fill, Redis outage, rolling schema và tenant isolation. Dùng barrier và source revision để biến race thành điều kiện lặp lại được, đồng thời assert cả **response đúng, source calls và p95/p99** chứ không chỉ Redis GET/SET. Phối hợp Spring Cache, Caffeine, Redis, Testcontainers và observability một cách có giới hạn giúp DATA_CACHING đạt mục tiêu **giảm độ trễ và tải nguồn** mà vẫn kiểm soát **tính đúng đắn, độ mới và dung lượng**.
