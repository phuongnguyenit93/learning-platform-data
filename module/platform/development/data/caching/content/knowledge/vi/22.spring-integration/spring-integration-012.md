# Kiểm chứng hành vi tích hợp bằng ứng dụng nhiều tiến trình

> **Chương:** Tích hợp Spring  
> **Module:** DATA_CACHING

Một ứng dụng Spring Boot dùng **Caffeine trong JVM** để giảm độ trễ, **Redis** để chia sẻ bản sao dữ liệu giữa các instance và database làm nguồn có thẩm quyền. Ở máy lập trình, mọi unit test đều xanh: gọi `@Cacheable` hai lần chỉ có một query, `@CacheEvict` xóa đúng key, TTL hoạt động. Nhưng khi triển khai hai pod, người dùng cập nhật giá qua pod A rồi đọc qua pod B vẫn nhìn thấy giá cũ. Một test chạy **hai thread trong cùng một application context** không tái hiện được vấn đề vì cả hai thread vô tình dùng chung Caffeine, bean proxy, cache statistics và connection lifecycle.

Để kiểm chứng cache phân tán, cần kiểm thử **hai hoặc nhiều tiến trình Spring Boot độc lập**, có address/port, heap, local cache, Spring context và thread pool riêng, nhưng cùng kết nối Redis L2 và database nguồn. Sau đó điều khiển thứ tự các thao tác ghi, đọc, mất kết nối, TTL, eviction, crash/restart và đo **hành vi quan sát được từ HTTP/client**, không chỉ kiểm tra lời gọi vào mock.

Bài này thuộc module **DATA_CACHING**: học thiết kế cache nhằm giảm độ trễ và tải nguồn mà vẫn kiểm soát tính đúng đắn, độ mới và dung lượng; thực hành cache key, TTL, eviction, invalidation, chống cache stampede và cache phân tán; áp dụng **Caffeine, Redis, Spring Cache** rồi đo hiệu quả vận hành. Trong chương **Tích hợp Spring**, trọng tâm là xây dựng một **phép thử end-to-end nhiều tiến trình** đủ chứng minh các ranh giới Spring, các tầng cache và giao dịch vẫn hoạt động khi ứng dụng được scale.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao **unit test, mock Redis và nhiều thread cùng JVM** không chứng minh được hành vi cache khi có nhiều tiến trình.
2. Dựng tối thiểu **hai JVM Spring Boot độc lập + một Redis dùng chung + database nguồn** để kiểm thử.
3. Phân biệt contract ở từng tầng: Spring proxy, Caffeine L1, Redis L2, transaction database, event invalidation và đọc qua replica.
4. Viết kịch bản **cold miss, warm hit, cross-process isolation, write/invalidation, TTL, reconnect, source failure**.
5. Điều khiển race bằng **barrier/latch/fault injection** thay vì phụ thuộc `Thread.sleep`.
6. Kiểm tra **read-your-writes (RYW)**, stale repopulation, negative cache và query membership.
7. Xác minh listener Pub/Sub có thể **mất event khi offline**, còn Streams/outbox đòi replay/fan-out đúng.
8. Đánh giá khi **Redis outage, eviction, reconnect, process restart, nhiều key miss cùng lúc**.
9. Đo nguồn tải thực, L1/L2 hit, cache age/version, p95/p99 và đưa test vào CI.

## 2. Vì sao unit test không thay thế test nhiều tiến trình?

| Loại test | Có thể kiểm chứng | Giới hạn |
| --- | --- | --- |
| **Unit test** cache/repository mock | Logic key, mapping lỗi, phân nhánh | Không chứng minh proxy/Redis/network/transaction thật |
| **Spring context test** một JVM | `@EnableCaching`, `@Cacheable`, self-invocation, provider | Cùng local Caffeine; không có cross-process event gap |
| **Một JVM, nhiều threads** | Race cùng key, local coalescing, thread safety | Không tạo nhiều bản L1 hoặc process restart độc lập |
| **Hai JVM + Redis + DB thật** | L1 isolation, shared L2, cross-JVM invalidation, serialization | Chưa chứng minh multi-region/cluster/failover nếu topology đơn giản |
| **Cluster/staging/chaos test** | Redis Cluster, rolling restart, shard relocation, network partition | Tốn kém, phải kiểm soát tác động |

Một test thấy `repository.load` chỉ được gọi một lần sau hai `@Cacheable` calls **không có nghĩa** cache đã đồng bộ giữa các pod. Hai JVM có thể giữ hai Caffeine entries cùng key với tuổi, version và eviction khác nhau.

Đặt câu hỏi có thể kiểm tra:

- Đọc lại cùng key tại **JVM A** có tránh query nguồn không?
- JVM B có lấy được shared Redis L2 sau khi A đã nạp không?
- Ghi qua A rồi đọc B theo contract eventual có hết stale trong hạn đã cam kết không?
- Với `minVersion=19`, B có từ chối L1/L2 version 18 không?
- Khi B mất subscription, nó có phát hiện trạng thái không an toàn sau reconnect?
- Khi A crash sau commit nhưng trước publish, có cách khôi phục invalidation không?
- Redis đầy/down có làm DB stampede và lỗi vượt SLO không?

## 3. Mô hình kiểm thử: hai app riêng và nguồn chung

~~~mermaid
flowchart TB
    T[Test harness / HTTP client] -->|:8081| A[App A - JVM A]
    T -->|:8082| B[App B - JVM B]
    A --> LA[(Caffeine L1 A)]
    B --> LB[(Caffeine L1 B)]
    A --> R[(Redis L2 dùng chung)]
    B --> R
    A --> DB[(PostgreSQL nguồn)]
    B --> DB
    R -. Pub/Sub invalidation .-> A
    R -. Pub/Sub invalidation .-> B
    T -. Fault controls / metrics .-> A
    T -. Fault controls / metrics .-> B
~~~

**Bắt buộc độc lập**: App A và App B là **hai process/container Java riêng**, không phải hai object `ApplicationContext` trong cùng JVM; Caffeine L1 không được là static singleton dùng chung giữa chúng.

Database là nơi quyết định product version sau commit. Redis và Caffeine chỉ chứa **bản sao có thể hết hạn hoặc bị loại**. Test không dựa vào cached value để xác nhận transaction đã commit; cần cách đọc source version bằng fixture/SQL/test probe có quyền phù hợp.

Test hai JVM với Redis standalone kiểm tra process boundary nhưng **không tự chứng minh** Redis Cluster failover hoặc read replica consistency. Mỗi yêu cầu phụ thuộc topology phải có vòng kiểm thử riêng tương ứng.

## 4. Xác lập hợp đồng nhất quán trước khi test

~~~text
GET /products/{id}
  -> Trả bản dữ liệu nằm trong freshness contract.

PUT /products/{id}/price
  -> Trả committedVersion sau khi DB commit thành công.

GET /products/{id}?minVersion=19
  -> Phải trả version >= 19 hoặc timeout/lỗi theo contract.
  -> Không được trả thành công với version 18.
~~~

| Phạm vi | Yêu cầu | Cách kiểm tra |
| --- | --- | --- |
| **Eventual read** | Cho phép chậm một cửa sổ đã công bố | Đo stale age và upper bound có điều kiện |
| **RYW** | User vừa ghi v19 không đọc lại v18 | Mang `minVersion=19` giữa A và B |
| **Strong authorization** | Quyền đã thu hồi không được tiếp tục cấp | Kiểm tại nguồn/phiên bản hoặc fail closed |
| **Availability** | Redis mất thì fallback/error theo hợp đồng | Ngắt Redis, đo error và source budget |
| **Performance** | Hit giảm DB load, p95/p99 đạt SLO | Counters nguồn, hits và elapsed time |

Đừng lấy một test “PUT rồi GET B ngay lập tức phải thấy mới” làm yêu cầu nếu ứng dụng chỉ cam kết eventual consistency. Ngược lại, không dùng TTL để biện minh trả stale cho API đã cam kết RYW.

## 5. Test fixture phải tách được các lần chạy

Một bảng PostgreSQL có version tăng đơn điệu theo aggregate:

~~~sql
CREATE TABLE products (
    tenant_id VARCHAR(80) NOT NULL,
    id BIGINT NOT NULL,
    name VARCHAR(255) NOT NULL,
    price BIGINT NOT NULL,
    version BIGINT NOT NULL,
    PRIMARY KEY (tenant_id, id)
);

INSERT INTO products(tenant_id, id, name, price, version)
VALUES ('test-001', 42, 'Keyboard', 159000, 18);
~~~

Đường ghi tăng version nếu câu lệnh thành công:

~~~sql
UPDATE products
   SET price = 149000, version = version + 1
 WHERE tenant_id = 'test-001' AND id = 42
RETURNING version;
~~~

Nếu có nhiều writer, service vẫn cần xử lý optimistic concurrency/lost update phù hợp; increment version không chứng minh mọi quy tắc nghiệp vụ đều đúng.

### Namespace theo test run

~~~text
tenantId: test-001
cache namespace: it:run-001:product:v2:
event topic: it:run-001:cache:invalidate
~~~

Với CI jobs chạy song song, dùng namespace/run ID riêng hoặc Redis/Postgres riêng cho từng job; không để một test `FLUSHDB` ảnh hưởng test khác. Trong ideal setup, container dữ liệu chỉ phục vụ một test run và có cleanup ownership rõ.

Thu thập ở mỗi response/test probe: `runId`, `nodeId=A|B`, aggregate/tenant, DB committedVersion, cache sourceVersion, cache tier, age/hardDeadline, event ID và origin query counter. Không đưa PII/token/raw keys vào metric label.

## 6. Docker Compose: hai JVM trong hai container

Một cấu hình minh họa `compose.yaml`:

~~~yaml
services:
  postgres:
    image: postgres:16
    environment:
      POSTGRES_DB: app_test
      POSTGRES_USER: app_test
      POSTGRES_PASSWORD: local_test_only
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app_test -d app_test"]
      interval: 2s
      timeout: 2s
      retries: 30

  redis:
    image: redis:7
    command: ["redis-server", "--save", "", "--appendonly", "no"]
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 2s
      timeout: 2s
      retries: 30

  app-a:
    build: .
    environment:
      APP_NODE_ID: A
      SPRING_DATASOURCE_URL: jdbc:postgresql://postgres:5432/app_test
      SPRING_DATASOURCE_USERNAME: app_test
      SPRING_DATASOURCE_PASSWORD: local_test_only
      SPRING_DATA_REDIS_HOST: redis
      SPRING_DATA_REDIS_PORT: "6379"
    ports: ["127.0.0.1:8081:8080"]
    depends_on:
      postgres:
        condition: service_healthy
      redis:
        condition: service_healthy

  app-b:
    build: .
    environment:
      APP_NODE_ID: B
      SPRING_DATASOURCE_URL: jdbc:postgresql://postgres:5432/app_test
      SPRING_DATASOURCE_USERNAME: app_test
      SPRING_DATASOURCE_PASSWORD: local_test_only
      SPRING_DATA_REDIS_HOST: redis
      SPRING_DATA_REDIS_PORT: "6379"
    ports: ["127.0.0.1:8082:8080"]
    depends_on:
      postgres:
        condition: service_healthy
      redis:
        condition: service_healthy
~~~

**Phạm vi ví dụ:**

- `app-a`/`app-b` có process Java, Caffeine, Spring context và local metrics riêng, nhưng dùng cùng Redis/Postgres qua Compose network.
- Tag image chỉ minh họa; production/CI nên pin version/digest được phê duyệt.
- `build: .` đòi Dockerfile; database cần migration/fixture riêng. Chỉ định đúng application properties theo **Spring Boot version đang dùng**.
- Credential chỉ để test, không chuyển sang môi trường thật; không expose Redis/DB ports nếu harness không cần.
- Compose `depends_on` theo health của Redis/DB **không đồng nghĩa** app HTTP ready, cache listener đã subscribe hoặc transaction schema đã migrate xong.

### Vòng đời môi trường

~~~bash
docker compose up --build -d
docker compose ps

# Đợi readiness của cả A và B và seed fixture.
# Chạy các test qua :8081 và :8082.

docker compose down -v
~~~

Lệnh `down -v` xóa volumes thuộc Compose project tương ứng: **chỉ dùng khi chắc chắn đây là môi trường test cô lập**. Không chạy thao tác xóa dữ liệu trên một project đang dùng chung hoặc production.

## 7. Chứng minh hai node là hai process thật

Đừng chỉ dựa vào `APP_NODE_ID` do client request gửi; nên có endpoint **test-only** báo identity sinh khi process startup:

~~~json
{
  "nodeId": "A",
  "processInstanceId": "b0f9-instance-a",
  "cacheInstanceId": "l1-a",
  "subscriberReady": true
}
~~~

Tại `http://localhost:8082/_test/identity`, phải thấy `nodeId=B`, process/cache IDs khác. `processInstanceId` được tạo **một lần khi process khởi động**, không tạo lại mỗi request. Có thể dùng UUID + start time để tránh nhầm sau restart.

Harness cần chứng minh:

1. A/B không cùng PID/JVM hoặc static object memory.
2. Cả hai dùng cùng Redis/DB test endpoint.
3. L1 identities riêng và không thể bị `invalidateAll()` trực tiếp từ JVM khác.
4. Hai listener đã subscribe **đúng channel** trước kịch bản cần nhận sự kiện.
5. Readiness tách **HTTP ready** khỏi **subscription ready** nếu nhất quán dữ liệu phụ thuộc listener.

Khi chạy trên Kubernetes/staging, route rõ tới hai pod cụ thể, tránh load balancer vô tình chuyển cả hai HTTP calls tới một pod.

## 8. Testcontainers và ProcessBuilder: chọn công cụ đúng mục tiêu

**Testcontainers** có thể cấp Redis/Postgres cô lập; nhưng một `@SpringBootTest` dùng Testcontainers vẫn chỉ có **một JVM ứng dụng**:

~~~java
try (GenericContainer<?> redis = new GenericContainer<>("redis:7")
        .withExposedPorts(6379)) {
    redis.start();
    // Nếu Spring test chạy trong cùng JVM, chưa có App A và App B.
}
~~~

Để thật sự có hai process:

- Chạy hai app containers qua Testcontainers chung Docker network.
- Dùng `ProcessBuilder` chạy hai JAR Java độc lập, mỗi JAR có port/env riêng, kết nối cùng Redis/DB test.
- Dùng Compose như ví dụ và điều khiển bằng HTTP harness.

| Cách | Thuận lợi | Khó khăn |
| --- | --- | --- |
| Compose + HTTP harness | Gần deployment và dễ quan sát | Port, fixture, readiness, cleanup |
| Testcontainers + 2 app containers | Tự động CI, network cô lập | Build image/startup và Docker availability |
| Testcontainers Redis/DB + 2 `ProcessBuilder` JAR | Tách JVM, Java harness điều khiển | Quản PID/log/port/termination/host network |
| Hai Spring `ApplicationContext` trong một JVM | Setup nhanh | **Không chứng minh process boundary**, dễ chung static state |

Đừng dùng framework chỉ vì tiện viết: chọn cách tạo được **hai process thật**, lỗi thật và test ổn định trong CI.

## 9. Bài test nền: @Cacheable với một RedisCacheManager dùng chung

Trước khi thử Caffeine L1, hãy kiểm tra **Spring Cache sử dụng Redis trực tiếp**:

~~~java
@Configuration
@EnableCaching
class CacheConfig {
    @Bean
    RedisCacheManager redisCacheManager(RedisConnectionFactory factory) {
        var defaults = RedisCacheConfiguration.defaultCacheConfig()
            .entryTtl(Duration.ofMinutes(5))
            .computePrefixWith(name -> "it:v2:" + name + "::")
            .disableCachingNullValues();

        return RedisCacheManager.builder(factory)
            .cacheDefaults(defaults)
            .build();
    }
}

@Service
class ProductQueryService {
    private final ProductRepository repository;

    ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productDetails",
        cacheManager = "redisCacheManager",
        key = "#p0 + ':' + #p1"
    )
    public ProductDto get(String tenant, long id) {
        return repository.load(tenant, id);
    }
}
~~~

Ví dụ giả định imports, repository/DTO và serializer phù hợp. Prefix cần bao gồm run/version/tenant scope theo kiến trúc thật; nếu tenant đã nằm trong SpEL key, vẫn phải có test chống cache trùng tenant. `disableCachingNullValues` là **chính sách cho giá trị null**, không thay việc phân biệt record không tồn tại với lỗi DB.

### Kịch bản cơ bản

~~~text
Given:
  A và B dùng cùng RedisCacheManager config/Redis endpoint.
  Redis productDetails key chưa tồn tại.
  DB product:42 = version 18.
When:
  GET A product:42 -> source load, ghi Redis.
  GET B product:42 -> đọc Redis.
Then:
  B trả version 18.
  Tổng source query count chỉ tăng một lượt nếu không có race.
  Redis có entry đúng key/serializer/TTL.
~~~

Nếu B vẫn query DB, kiểm tra cache name, key format, Redis database/prefix, serializer, `@EnableCaching` và việc call có đi qua Spring proxy. Không quy ngay cho lỗi phân phối vì **Redis direct cache không cần Pub/Sub để B đọc entry do A đã ghi**.

### Lưu ý về atomicity

Nếu A/B **cùng miss đồng thời** trước khi Redis được ghi, có thể có **hai database loads**. `@Cacheable(sync=true)` phụ thuộc provider và không tự hứa một leader duy nhất toàn cụm. Test tuần tự A fill → B read không kiểm chứng cache stampede phân tán.

## 10. Spring Cache abstraction không tự có L1→L2

Một cấu hình với cả CaffeineCacheManager và RedisCacheManager **không mặc nhiên** thực hiện:

~~~text
L1 Caffeine -> (MISS) Redis L2 -> (MISS) database -> populate L2 và L1.
~~~

Chẳng hạn `CompositeCacheManager` thường chọn **cache theo tên từ một manager**, không phải một pipeline tự động thử hai tầng cho mỗi request. Muốn L1+L2 cần một adapter/cache implementation/service kiểm soát lookup, population, TTL và invalidation.

### Đường đọc mô tả rõ

~~~mermaid
sequenceDiagram
    participant R as HTTP request
    participant L1 as Caffeine L1 local
    participant L2 as Redis L2 shared
    participant DB as Database
    R->>L1: get(tenant,id)
    alt L1 HIT đủ version/freshness
        L1-->>R: CacheEnvelope
    else L1 MISS hoặc thấp version
        R->>L2: get(key)
        alt L2 HIT đủ version/freshness
            L2-->>R: CacheEnvelope
            R->>L1: promote với TTL còn lại
        else L2 MISS hoặc stale
            R->>DB: load authoritative source
            DB-->>R: ProductDto + sourceVersion
            R->>L2: conditional populate nếu còn hợp lệ
            R->>L1: populate với TTL/hard deadline
        end
    end
~~~

**Điều cần test:** mỗi tầng có cache instance/TTL/metrics riêng. Một L1 hit **không phát GET Redis**, vì thế Redis hit rate không phải hit rate toàn hệ thống. Một lần Redis DEL không xóa L1 ở B nếu không có invalidation event hoặc version verification.

## 11. Thiết kế CacheEnvelope để test được tính đúng đắn

Để biết cached value thật sự mới hay cũ, lưu **envelope metadata**:

~~~java
record ProductKey(String tenantId, long productId) { }

record CacheEnvelope<T>(
    T value,
    long sourceVersion,
    Instant sourceValidatedAt,
    Instant hardDeadline,
    String cacheSchemaVersion
) { }
~~~

Lúc đọc:

~~~java
boolean accepts(CacheEnvelope<ProductDto> entry,
                long minimumVersion,
                Instant now) {
    return entry != null
        && entry.sourceVersion() >= minimumVersion
        && now.isBefore(entry.hardDeadline())
        && "v2".equals(entry.cacheSchemaVersion());
}
~~~

`sourceVersion` phải đến từ nguồn có thẩm quyền, tăng trong **miền version có thể so sánh**. `sourceValidatedAt`/`hardDeadline` không được tự đặt lại mỗi lần đọc cache, nhất là khi **promote Redis L2 lên Caffeine L1**.

### TTL khi chuyển giữa các tầng

~~~java
Duration effectiveL1Ttl(
        Duration configuredL1Ttl,
        Instant hardDeadline,
        Instant now) {
    Duration remaining = Duration.between(now, hardDeadline);
    if (remaining.isNegative() || remaining.isZero()) {
        return Duration.ZERO;
    }
    return remaining.compareTo(configuredL1Ttl) < 0
        ? remaining
        : configuredL1Ttl;
}
~~~

Nếu `effectiveL1Ttl` bằng zero thì **không populate** L1 như fresh. Caffeine builder có TTL cố định thường không truyền một TTL tùy entry qua `put`; muốn per-entry TTL cần **Expiry policy** phù hợp hoặc kiểm tra hardDeadline trong read path và giới hạn bằng TTL cấu hình. Đừng viết code giả định `cache.put(key,value,ttl)` tồn tại trong mọi Caffeine API.

### Những chi tiết rất dễ nhầm

- Version của product 42 không chứng minh **search query membership** đã mới, vì INSERT/DELETE có thể thay đổi danh sách mà không thay version những item đang hiện diện.
- Timestamp chỉ là **tuổi snapshot**; nếu nguồn là read replica trễ, snapshot “mới nạp” có thể vẫn là dữ liệu cũ.
- Trên nhiều instance, clock skew cần được xét khi so `hardDeadline`; có thể dùng TTL còn lại từ nguồn đáng tin cùng safety margin.
- Không dùng một `minimumVersion` từ client chưa xác thực để gây bypass cache hoặc khuếch đại truy vấn nguồn.

## 12. Đường dữ liệu mẫu cho Caffeine L1 + Redis L2

Pseudocode Java cho một service điều phối explicit:

~~~java
ProductDto read(ProductKey key, long minVersion) {
    Instant now = clock.instant();

    CacheEnvelope<ProductDto> local = caffeine.getIfPresent(key);
    if (accepts(local, minVersion, now)) {
        metrics.l1Hit();
        return local.value();
    }

    CacheEnvelope<ProductDto> remote = redisAdapter.read(key);
    if (accepts(remote, minVersion, now)) {
        metrics.l2Hit();
        putL1WithRemainingFreshness(key, remote, now);
        return remote.value();
    }

    // Khi cần minVersion, route đến nguồn đủ watermark;
    // không tự tin read replica đã bắt kịp.
    ProductWithVersion result = repository.loadAtLeast(key, minVersion);
    CacheEnvelope<ProductDto> fresh = envelopeOf(result);
    if (!accepts(fresh, minVersion, clock.instant())) {
        throw new SourceNotFreshException();
    }

    // Đây là pseudocode: phải có fencing/version-safe publication.
    redisAdapter.putIfNotOlder(key, fresh);
    putL1WithRemainingFreshness(key, fresh, clock.instant());
    return fresh.value();
}
~~~

Các helper `redisAdapter`, `envelopeOf`, `loadAtLeast`, `putIfNotOlder`, `metrics` và exception là **abstraction cần implement và test**, không phải Redis/Spring API có sẵn. `putIfNotOlder` phải dùng thao tác **nguyên tử/conditional** khi có concurrent writers; một client-side `GET version → SET value` không đủ bảo vệ race. L1 local cũng cần tránh ghi đè version cao bằng version thấp khi load hoàn tất muộn.

### Đường lỗi cần xác định

| Tình huống | Hành vi phù hợp |
| --- | --- |
| L1 lỗi/entry không hợp lệ | Bỏ qua và kiểm tra L2/nguồn |
| Redis L2 timeout | Fallback source nếu contract/capacity cho phép, hoặc lỗi có phân loại |
| Database timeout | Không chuyển thành `ABSENT` hoặc cache value thành công |
| L2 write fail sau DB success | Có thể trả result nguồn; ghi metric và giới hạn miss storm |
| Version nguồn thấp hơn `minVersion` | Không trả 200 với version thấp; chờ bounded hoặc lỗi đúng contract |
| Concurrent writer đã có version mới | Không put bản cũ đè lên Redis/L1 |

## 13. Test-only controls: điều khiển mà không mở lỗ hổng production

Trong môi trường **chỉ dành cho integration test**, cung cấp những endpoint được bảo vệ hoặc các test hooks tương đương:

| Endpoint / hook | Mục đích |
| --- | --- |
| `GET /_test/identity` | Node/process IDs, cache instance ID, subscriber state |
| `GET /_test/stats` | L1 hits/misses/evictions, L2 reads, DB loads, event received/applied |
| `POST /_test/reset-stats` | Reset counters của test run hiện tại |
| `POST /_test/l1/evict/{id}` | Chỉ xóa **L1 của node được gọi**, để chứng minh isolation |
| `POST /_test/l1/clear` | Chủ động clear cache local trong test |
| `POST /_test/fault/block-loader` | Chặn một source loader ở barrier được test kiểm soát |
| `POST /_test/fault/release-loader` | Cho một loader đang bị chặn chạy tiếp |
| `POST /_test/fault/disconnect-subscriber` | Tách Pub/Sub connection của đúng node khi test |
| `GET /_test/health/subscription` | Phân biệt HTTP ready và đã subscribe |

Những hook trên **không được đưa vào production public surface**. Chúng chỉ được tạo ở test profile/build, bind trên mạng riêng, có xác thực/quyền thích hợp và validation scope theo `runId`. Trong CI, harness phải có khả năng cleanup ngay cả khi assertion thất bại.

**Không nên cho endpoint tùy ý chạy Redis command, xóa namespace wildcard hoặc tắt tất cả Redis connections**: công cụ kiểm thử cũng phải có giới hạn để không biến lỗi test thành sự cố chung.

## 14. Harness qua HTTP: quan sát hai JVM từ bên ngoài

Test runner dùng **hai URL cố định**:

~~~java
URI appA = URI.create("http://127.0.0.1:8081");
URI appB = URI.create("http://127.0.0.1:8082");
HttpClient client = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(2))
    .build();
~~~

Một helper gửi HTTP GET:

~~~java
HttpResponse<String> get(URI base, String path) throws Exception {
    HttpRequest req = HttpRequest.newBuilder(base.resolve(path))
        .timeout(Duration.ofSeconds(5))
        .GET()
        .build();
    return client.send(req, HttpResponse.BodyHandlers.ofString());
}
~~~

Đây là **mảnh code minh họa** trong một class/harness JUnit có trường `client` và imports tương ứng, không phải file Java có thể biên dịch độc lập. Dùng HTTP giúp test từ bên ngoài không vô tình chung Caffeine instance hoặc Spring bean với ứng dụng.

### Khởi động: đợi đúng readiness

Trước khi test:

1. Đợi `/_test/identity` của A/B trả HTTP 200 **có giới hạn thời gian**.
2. Xác minh `processInstanceId` và `cacheInstanceId` khác nhau.
3. Xác minh schema/fixture DB đã sẵn sàng.
4. Nếu test yêu cầu nhận Pub/Sub, đợi `subscriberReady=true` ở cả hai node.
5. Reset counters, tạo namespace/runId mới và xác minh nguồn v18.

**Không dùng một `Thread.sleep(3000)` cố định để “chờ Redis khỏe”**. Health, schema migration và subscriber registration có thể hoàn tất ở các thời điểm khác nhau; ngủ cố định vừa làm CI chậm vừa gây test flaky.

## 15. Test 1 — Cold miss và warm hit trên cùng JVM

~~~text
Given:
  DB product:42 version 18.
  L1 của App A trống và Redis L2 key chưa có.
When:
  GET A product:42 lần 1.
  GET A product:42 lần 2.
Then:
  Cả hai response version 18.
  Lần 1: L1 MISS, L2 MISS, origin load = 1.
  Lần 2: L1 HIT, origin load không tăng.
  Redis có bản sao hợp lệ theo TTL/serialization contract.
~~~

Test một JVM này tạo **baseline** để biết source counter và cache stats có được instrument đúng không. Nếu lần hai vẫn query DB, kiểm tra:

- Spring proxy đã intercept method hay đang self-invocation?
- `@Cacheable` `cacheNames`/`key` có ổn định giữa các request?
- Có `condition`/`unless` khiến value không được lưu?
- L1 TTL quá ngắn, quá ít capacity hoặc loader ném lỗi?
- Cache write/serialize thất bại và bị nuốt?

Nếu endpoint đọc trực tiếp `ProductCacheFacade` thay vì `@Cacheable`, test phải xem **đường cache explicit** chứ không suy “Spring Cache proxy đã hoạt động”.

## 16. Test 2 — Shared Redis L2, private Caffeine L1

Sau khi A fill sản phẩm v18, gọi B:

~~~text
GET A product:42  -> A L1 MISS, Redis MISS, DB v18.
GET B product:42  -> B L1 MISS, Redis HIT v18, không query DB.
GET B product:42  -> B L1 HIT.
~~~

Xác minh:

1. A và B có `cacheInstanceId` khác nhau.
2. B lần đầu không hit local L1, nhưng lấy Redis L2.
3. Tổng origin query count (tại DB hoặc aggregate metrics của A+B) không tăng khi B đọc sau A fill.
4. B lần hai không phải gọi Redis (nếu L1 bật).

### Test rằng L1 không được chia sẻ

~~~text
1. Warm product:42 vào L1 A và L1 B.
2. Gọi test hook clear L1 chỉ trên A.
3. GET B product:42 -> vẫn có thể L1 HIT.
4. GET A product:42 -> L1 MISS; có thể Redis L2 HIT.
~~~

Đây là bằng chứng mạnh hơn hai bean khác nhau trong một JVM: xóa local cache ở **một process** không tự xóa local cache của process khác.

### Điều kiện tránh test sai

Nếu có invalidation Pub/Sub tự động khi clear L1, test phải dùng hook **local-only** thật sự, không phát business event. Nếu request vô tình được load balancer định tuyến, kết quả có thể bị trộn; phải gọi thẳng port A/B.

## 17. Test 3 — Ghi qua A, invalidation qua B

~~~mermaid
sequenceDiagram
    participant T as Test harness
    participant A as App A
    participant DB as DB
    participant R as Redis L2 + Events
    participant B as App B
    T->>A: GET product 42
    A-->>T: v18
    T->>B: GET product 42
    B-->>T: v18 (L1 warm)
    T->>A: PUT price=149000
    A->>DB: UPDATE version 19
    DB-->>A: COMMIT v19
    A->>R: invalidate L2 / publish event v19
    A-->>T: committedVersion=19
    R-->>B: event v19 (nếu delivery thành công)
    B->>B: invalidate local L1
    T->>B: GET minVersion=19
    B-->>T: v19 hoặc lỗi đúng contract
~~~

Điểm cần đo tách bạch:

- Writer A có thật sự commit version 19?
- Redis L2 key có bị invalidated/đổi version đúng không?
- B có **nhận** event và **áp dụng** invalidation không? Hai counter riêng.
- GET B với `minVersion=19` **không được trả thành công v18**.
- Nếu read path eventual không có minVersion, stale window có nằm trong hạn công bố không?

### Pub/Sub nhanh nhưng không phải ACK

`PUBLISH` thành công không chứng minh listener B đã thực thi `invalidate`. Test eventual nên **poll có deadline** để chờ B đạt trạng thái mới; test RYW có version barrier nên bảo đảm không trả version thấp **ngay từ request đầu tiên**, không được chấp nhận tạm một HTTP 200 v18 rồi chờ đến lúc v19.

## 18. Test 4 — Proxy và self-invocation có thể khác ở hai endpoints

Giả sử:

~~~java
@Service
class ProductReader {
    @Cacheable(cacheNames = "productDetails", key = "#p0 + ':' + #p1")
    public ProductDto get(String tenant, long id) { /* repository */ }

    public ProductDto display(String tenant, long id) {
        return this.get(tenant, id);
    }
}
~~~

Nếu controller gọi trực tiếp bean proxy `reader.get(...)`, advice có thể hoạt động. Nhưng nếu controller gọi `reader.display(...)` rồi target thực hiện `this.get(...)`, lời gọi nội bộ **bỏ qua caching advice** ở proxy mode.

### Test nhiều tiến trình phát hiện gì thêm?

~~~text
GET A /products/42              -> Redis được fill.
GET B /products/42              -> Redis HIT.
GET B /products/42/display      -> Có thể gọi DB trực tiếp do self-invocation.
GET B /products/42/display      -> DB lại được gọi.
~~~

Điều này cho thấy cùng hai JVM và Redis đúng vẫn không cứu được một đường code bypass Spring Cache interceptor. Kết hợp **Spring context test** để xác minh proxy và **multi-process test** để đo tác động nguồn/latency thật.

### @CacheEvict self-invocation còn nguy hiểm hơn

Nếu writer A gọi `this.invalidateCache()` trên method `@CacheEvict`, Redis entry có thể không bị xóa; B vẫn có L1 cũ. Khi chẩn đoán, kiểm tra **mọi điểm advice** thay vì chỉ nhìn số lần repository gọi.

## 19. Test 5 — Invalidation trước commit và sau commit

Một race thường bị bỏ sót:

~~~text
T1 A BEGIN DB transaction, UPDATE v18 -> v19 chưa commit.
T2 A DEL Redis L2 / publish invalidation quá sớm.
T3 B xóa L1, đọc DB v18 đang committed.
T4 B populate Redis L2/L1 bằng v18.
T5 A COMMIT v19.
T6 B HIT v18 dù transaction đã commit.
~~~

Đây là lý do **không dùng** `@CacheEvict(beforeInvocation=true)` hoặc eviction “sau Java method” như bằng chứng rằng event chắc chắn ở **sau DB COMMIT**.

### Một phương án trong Spring

~~~java
@Transactional
public long changePrice(ProductKey key, long newPrice) {
    long nextVersion = repository.updateAndReturnVersion(key, newPrice);
    events.publishEvent(new ProductChanged(key, nextVersion));
    return nextVersion;
}

@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
public void onChanged(ProductChanged event) {
    cacheInvalidator.invalidateLocalAndRedis(event);
    eventPublisher.publish(event);
}
~~~

Đây là pseudocode trong các Spring beans phù hợp. `@TransactionalEventListener(AFTER_COMMIT)` cải thiện **thời điểm gửi event**, nhưng crash sau commit trước publish vẫn có thể làm event mất. Với yêu cầu bền vững, dùng transactional outbox/CDC. Cả hai hướng còn cần chống stale repopulation từ loader bắt đầu trước commit.

### Test thực tế

Giữ transaction A chưa commit bằng **DB-level barrier** chỉ trong test; cho B đọc khi event chưa nên phát. Test không được để B nhận value v19 chưa commit qua shared cache. Sau commit, điều kiện version hoặc reconciliation bảo vệ lần đọc tiếp theo. Kiểm tra thêm **rollback**: không được đưa DTO v19 chưa commit vào cache dùng chung chỉ vì thread A đã đọc trong transaction.

## 20. Test 6 — Mất Redis Pub/Sub khi B offline

~~~text
Given:
  B đã warm L1 version 18.
  B tiếp tục phục vụ HTTP nhưng subscriber connection bị disconnect.
When:
  A commit version 19, invalidate Redis L2 và PUBLISH event.
  B reconnect lại Redis Pub/Sub.
Then:
  Không giả định B được replay message đã bỏ lỡ.
  B chuyển sang UNSAFE/clear/reconcile theo policy.
  GET B minVersion=19 không được trả 200 version 18.
~~~

Redis Pub/Sub truyền thống **at-most-once**, không có durable consumer offset/ACK/replay. Nếu chỉ reconnect rồi `SUBSCRIBE` lại, B có thể giữ bản cũ tới expiration, đặc biệt nguy hiểm với `expireAfterAccess` khi key thường xuyên được đọc.

### Kiểm tra phục hồi

- Ghi thời điểm mất kết nối, thời điểm resubscribe và counter reconciliation.
- Nếu clear toàn L1, đo **origin QPS** ngay sau clear; có thể tạo miss storm.
- Loader bắt đầu trước disconnect có thể hoàn tất **sau clear**; cần generation/fencing.
- Nếu L2 stale, clear L1 không đủ; phải route nguồn đủ watermark hoặc xác minh L2.
- Nếu hợp đồng không cho phép stale, node có thể fail closed/bypass L1 trong trạng thái UNSAFE.

**Outbox ở producer nhưng vẫn PUBLISH vào Pub/Sub không tự làm B nhận lại event offline.** Muốn replay theo consumer cần đường durable end-to-end hoặc reconciliation có khả năng phát hiện gap.

## 21. Test 7 — Loader cũ hoàn tất sau invalidation

Một race **không cần mất Pub/Sub**:

~~~mermaid
sequenceDiagram
    participant A as App A loader
    participant DB as Database
    participant W as Writer App B
    participant R as Redis L2
    participant L as Caffeine L1
    A->>DB: SELECT v18, giữ completion
    W->>DB: UPDATE / COMMIT v19
    W->>R: DEL key / publish invalidate v19
    R-->>L: invalidate local v18
    DB-->>A: Trả kết quả v18 chậm
    A->>R: SET v18 sau invalidation
    L->>R: GET key
    R-->>L: v18 nếu không có guard
~~~

Phép thử này phải có khả năng điều khiển **giữa lúc loader lấy snapshot v18 và lúc nó populate Redis/L1**:

~~~text
1. Clear L1 A/B và Redis key cho product 42.
2. GET A kích hoạt loader, cố định source snapshot v18.
3. Chặn completion của loader A bằng test barrier.
4. PUT B commit version 19 và hoàn tất invalidation event.
5. Kiểm tra B đọc v19 theo contract.
6. Thả loader A trả v18.
7. Kiểm tra Redis/L1 không phục vụ v18 như bản mới,
   và GET với minVersion=19 không trả v18.
~~~

Không chỉ assert rằng Redis key đã bị xóa ở bước 4. Nếu A ghi lại v18 ở bước 6, test chỉ kiểm tra `DEL` vẫn xanh nhưng hệ thống thực sự sai.

### Các cách bảo vệ được test

- **Source version-aware publication:** không cho v18 ghi đè v19.
- **Generation/fencing:** loader trước invalidate thuộc generation cũ, bị từ chối populate sau.
- **MinVersion barrier:** request yêu cầu v19 không chấp nhận cache v18.
- **Read-source watermark:** nếu DB replica chưa áp dụng v19, không load v18 rồi coi là fresh.

`GET currentVersion → SET value` qua hai Redis commands **không đủ nguyên tử** khi writer khác xen vào. Cần compare-and-set có khóa/fencing hoặc Lua/transaction phù hợp với topology.

### Test bao gồm giá trị trả về cho caller A

Thậm chí khi guard ngăn populate v18, request A ban đầu có thể đã bắt đầu trước commit và được trả v18, **nếu contract eventual cho phép**. Đối với request có `minVersion=19`, kết quả trả về cũng phải qua kiểm tra version; không chỉ bảo vệ cache write.

## 22. Test 8 — Read-your-writes xuyên hai process

Một session ghi qua A rồi đọc qua B:

~~~text
PUT A product:42 price=149000
  -> DB committedVersion=19.

GET B product:42?minVersion=19
  -> Thành công chỉ với version >=19,
     hoặc lỗi tạm thời theo hợp đồng nếu nguồn không bắt kịp.
~~~

HTTP response của PUT phải chứa version **đã commit thực sự**, không phải version dự kiến khi transaction còn mở:

~~~json
{
  "tenantId": "test-001",
  "id": 42,
  "price": 149000,
  "committedVersion": 19
}
~~~

### Ba cách test nên tách

| Bối cảnh | Kỳ vọng |
| --- | --- |
| B L1 còn v18 | B không trả v18 nếu request cần v19 |
| B L1 miss, Redis L2 còn v18 | B không trả v18, kể cả L2 hit |
| A/B cache miss, source replica mới v18 | Route/chờ nguồn có watermark ≥19 hoặc lỗi bounded; không fake freshness |

Nếu test chỉ chờ vài trăm mili giây rồi GET không có `minVersion`, kết quả xanh **không chứng minh RYW**: chỉ chứng minh eventual invalidation kịp xảy ra trong lần chạy đó.

### Thời hạn chờ nguồn

Một request không thể chờ replica mãi. Đặt bounded deadline, retry budget và route primary khi consistency yêu cầu. Khi deadline hết, API phải có lỗi rõ, không tự động hạ `minVersion` chỉ để trả HTTP 200.

## 23. Test 9 — Negative cache và INSERT/DELETE

Cache giá trị “không tồn tại” có thể tiết kiệm database lookup, nhưng thay đổi nguồn dễ làm stale:

~~~text
T1 GET B product:999 -> nguồn xác nhận NOT_FOUND.
T2 B cache Absent(product:999) TTL 10 giây.
T3 PUT/INSERT A tạo product:999 và COMMIT version 1.
T4 B còn negative cache nên có thể trả 404 sai sau commit.
~~~

Trong test:

1. Nạp negative cache ở A/B, kiểm tra đó là **Absent từ query thành công**, không phải một timeout.
2. INSERT product 999 qua A, commit và phát event đúng key/group.
3. GET B với expected version/RYW context phải tìm thấy product mới hoặc trả lỗi theo contract, **không 404 từ negative entry cũ**.
4. DELETE product 999 phải loại bản `Found` trước đó và cập nhật negative result theo policy.
5. Test Redis L2 và Caffeine L1 đồng thời; không chỉ xóa một cache manager.

### “Không tìm thấy” không đồng nghĩa lỗi tải

| Trạng thái | Có nên cache? |
| --- | --- |
| `FOUND(value)` | Có, theo TTL/freshness |
| `ABSENT` từ nguồn đã trả lời | Có thể, TTL negative riêng và invalidation |
| `EMPTY_LIST` là kết quả hợp lệ của query | Có thể, nhưng xử lý query membership sau INSERT |
| Redis network timeout | **Không** cache thành Absent |
| Database timeout/503 | **Không** cache thành Absent |

**Derived list** còn nguy hiểm hơn: danh sách cũ không có product 999 nên chỉ version những product đang trong list không chứng minh membership đã mới. Cần invalidation theo query dependency, index/snapshot generation hoặc TTL đã chấp nhận.

## 24. Test 10 — TTL, expire-after-write và eviction ở từng tầng

Thiết lập **thời hạn ngắn chỉ trong môi trường test** để quan sát:

~~~text
Caffeine L1: expireAfterWrite(2s).
Redis L2: TTL 5s.
DB source: version 18.
~~~

Những kiểm chứng:

| Thời điểm/sự kiện | Kỳ vọng |
| --- | --- |
| Sau khi A vừa populate | L1 A hit nếu còn hạn |
| B đọc sau A fill | L1 B miss, Redis L2 hit |
| Hết TTL L1 nhưng L2 còn | L1 miss → L2 hit → promote đúng remaining hardDeadline |
| Hết TTL Redis, cả L1 đã hết | Source load được thực hiện lại |
| Redis key bị eviction **trước TTL** | Cache miss hợp lệ, vẫn nạp đúng nguồn |
| App B dùng `expireAfterAccess` với key nóng | Idle TTL có thể kéo dài; không xem là hard freshness |
| Cache provider fail/command OOM | Phân biệt lỗi cache với key không tồn tại |

### Không assert bằng đồng hồ ngủ cố định

`Thread.sleep(2001)` không phải bằng chứng TTL chính xác, vì scheduler/GC/clock và network có độ trễ. Với test cần so ranh giới, dùng fake/ticker nơi API hỗ trợ (ví dụ Caffeine ticker trong unit-level test), còn integration test thật dùng **eventually/poll bounded** và time budget có biên độ an toàn.

### Redis TTL chỉ là giới hạn tuổi của entry

Eviction do `maxmemory-policy` có thể xóa key trước TTL. Keyspace expired notification không cam kết phát **đúng tại thời điểm TTL deadline** và không phải durable event log. Không viết test bắt buộc nhận sự kiện `expired` ngay sau 2.000 ms.

## 25. Test 11 — Redis L2 không khả dụng

Một test failure cần kiểm soát **cả correctness và load budget**:

~~~text
Given:
  App A/B vẫn chạy, DB còn healthy.
  Redis L2 bị chặn kết nối hoặc được dừng trong test riêng.
When:
  100 requests vào các key cold khác nhau.
Then:
  API dùng fallback hay trả lỗi theo contract.
  Không biến Redis timeout thành FOUND/ABSENT giả.
  Source concurrency/QPS không vượt ngân sách an toàn.
  Khi Redis hồi phục, không có task cũ ghi lùi version.
~~~

### Hành vi ứng dụng có thể chọn

| Chính sách | Ưu điểm | Nguy cơ |
| --- | --- | --- |
| Bypass Redis, đọc source | API vẫn phục vụ khi DB còn tốt | Nhiều JVM đồng loạt miss làm DB quá tải |
| Trả stale L1 trong grace | Availability cao | Chỉ dùng khi freshness contract cho phép |
| Trả 503 có retry-after | Bảo vệ nguồn khi bão hòa | Giảm availability |
| Circuit breaker cho Redis | Không chờ timeout lâu sau khi lỗi liên tục | Cần phục hồi/probe đúng, không giữ open vô hạn |

**Test phải đo origin QPS, queue depth, source timeout, breaker state và p95/p99**, không chỉ HTTP status. Một test thấy API trả 200 khi Redis down **không chứng minh hệ thống chịu tải được khi 30 pod cùng bypass**.

### Đừng dùng lỗi CacheErrorHandler để che failure

Trong Spring Cache abstraction, `CacheErrorHandler` có thể quyết định xử lý các lỗi cache get/put/evict/clear. Nuốt lỗi Redis read rồi cho phép target load nguồn có thể hợp lý cho read path, nhưng lỗi Redis **evict sau DB commit** nếu bị bỏ qua có thể khiến data stale. Cần phân loại lỗi theo operation và consistency contract:

- **Cache read failure:** có thể degrade/fallback với source budget.
- **Cache put failure:** response nguồn có thể trả thành công nhưng lần sau miss nhiều hơn.
- **Cache eviction failure:** có thể dẫn tới stale sau ghi; cần retry/durable invalidation/version barrier.
- **DB failure:** không được biến thành cache miss hay ABSENT.

## 26. Test 12 — Restart A/B và mất thông báo ở cửa sổ khởi động

~~~text
1. Warm L1 B version 18.
2. Restart listener hoặc cả process B theo từng biến thể.
3. A commit version 19 và publish khi B offline.
4. B reconnect/start lại và sẵn sàng phục vụ HTTP.
5. GET B minVersion=19 không được trả v18.
~~~

Nếu **restart cả JVM B**, Caffeine L1 trong RAM đã mất, nên test đó **không giống** trường hợp B chỉ mất subscriber còn HTTP/L1 vẫn hoạt động. Vì vậy phải test riêng:

- **Subscriber disconnect, process vẫn sống:** L1 cũ vẫn tồn tại; pub/sub event bị mất.
- **Process crash/restart:** L1 cold; Redis L2 có thể còn stale hoặc đã bị xóa.
- **Rolling deployment:** một số nodes mới/old chạy đồng thời, namespace/serializer có thể khác.

### Readiness khi reconnect

HTTP server ready chưa chắc listener đã nhận subscription và đã reconcile. Nếu nhất quán phụ thuộc event, trạng thái **UNSAFE → SUBSCRIBED → RECONCILED → SAFE** cần được quan sát và test. Không đánh dấu SAFE ngay sau lệnh `SUBSCRIBE` nếu chưa xử lý event gap hoặc in-flight loader cũ.

## 27. Test 13 — 30 tiến trình cùng miss không giống 30 threads

Local Caffeine `Cache.get(key, loader)` và Spring `@Cacheable(sync=true)` có thể giúp gộp các load trùng key **trong một JVM/provider**. Nhưng khi 30 JVM cùng miss key Redis L2:

~~~text
JVM 1: L1 miss K -> Redis miss K -> DB loader #1.
JVM 2: L1 miss K -> Redis miss K -> DB loader #2.
...
JVM 30: L1 miss K -> Redis miss K -> DB loader #30.
~~~

Test concurrency:

1. Clear Redis key/L1 ở tất cả test nodes.
2. Dùng barrier ở harness để phát request vào các process gần cùng lúc.
3. Dùng source barrier để giữ loader trước khi trả kết quả.
4. Đếm **source loads thực**, không đếm HTTP requests rồi suy load count.
5. Thả loader, đo response p95/p99, errors, origin QPS, cache writes.
6. So sánh khi có coalescing toàn cụm/distributed lock/lease hoặc load budget.

**Không giả định chỉ một load toàn cụm** nếu thiết kế chỉ có single-flight trong JVM. Ngay cả distributed lock còn cần lease expiry, owner, fencing và recovery nếu holder crash. Với 500 **key khác nhau**, một leader mỗi key vẫn là 500 source loads; cần global concurrency/rate budget, không chỉ coalescing.

## 28. Test 14 — Tương thích serialization khi A và B khác phiên bản

Trong rolling deployment, App A có thể là bản `v1` trong khi App B là `v2`. Nếu cùng Redis keyspace nhưng cấu trúc DTO thay đổi:

~~~json
{
  "schemaVersion": "v1",
  "id": 42,
  "price": 149000
}
~~~

Trong khi B kỳ vọng:

~~~json
{
  "schemaVersion": "v2",
  "id": 42,
  "price": {
    "currency": "VND",
    "minorUnits": 149000
  }
}
~~~

Nếu B đọc value của A bằng serializer mới không tương thích, lỗi có thể xảy ra **trước khi target method `@Cacheable` chạy**. Một số hệ thống xử lý lỗi deserialize như cache miss, một số lại trả 500. Test multi-process mới giúp tái hiện **old writer/new reader** và **new writer/old reader** thật.

### Ma trận rolling version

| Writer cache entry | Reader | Kỳ vọng |
| --- | --- | --- |
| App v1 ghi keyspace v1 | App v1 | Đọc hợp lệ |
| App v1 ghi keyspace v1 | App v2 | Dùng migration/compatibility hoặc bỏ qua an toàn |
| App v2 ghi keyspace v2 | App v1 | Không crash vì đọc nhầm namespace |
| App v2 và v1 ghi cùng key | Cả hai | Tránh deserialize fail và ghi lùi semantics |

### Các hướng bảo vệ

- Version namespace/prefix: `product:v1:...` và `product:v2:...`.
- Cache envelope có `schemaVersion`, nếu không tương thích thì xem như miss và nạp nguồn; không trả data đọc sai.
- Dùng serializer có hợp đồng tương thích ngược nếu phù hợp, không lưu class-name Java tùy ý làm định dạng public không kiểm soát.
- Trong rolling deploy, tính **chi phí RAM của hai namespace tồn tại đồng thời** và TTL dọn key cũ.
- Không để một listener version cũ xóa nhầm toàn bộ cache namespace của version mới.

### Test fail-open có điều kiện

Nếu Redis deserialize lỗi, ứng dụng có thể bỏ entry và load DB theo policy. Nhưng nếu exception là lỗi **quyền/tenant hoặc schema gây sai ngữ nghĩa**, không nên lặng lẽ bỏ qua rồi trả một object không được validate. Kiểm tra metrics `cache_deserialization_errors` và origin load tăng.

## 29. Test 15 — Tenant isolation và quyền truy cập

Hai tenant cùng có `productId=42`:

~~~text
tenant acme / product 42 -> giá 149000.
tenant beta / product 42 -> giá 199000.
~~~

Nếu key chỉ là `product:42`, App A nạp acme rồi App B có thể đọc sai bản cho beta, ngay cả khi Redis sharing hoạt động hoàn hảo.

### Kịch bản bắt buộc

~~~text
GET A /tenants/acme/products/42 -> giá 149000.
GET B /tenants/beta/products/42 -> giá 199000.
GET B /tenants/acme/products/42 -> giá 149000.
PUT A acme product 42 -> v19.
GET B beta product 42 -> vẫn đúng của beta.
~~~

Những phép kiểm tra:

1. Cache key chứa tenant và mọi filter/locale/permission scope ảnh hưởng result.
2. Invalidation từ acme không xóa nhầm beta trừ khi có dependency thật.
3. Authorization phải thực thi trên **mỗi request** ở boundary phù hợp; `@Cacheable` hit có thể bỏ qua code kiểm quyền nằm **trong thân method**.
4. Không dùng raw bearer token trong cache key hoặc log.
5. Cross-tenant test có negative cache: beta 404 không phải acme 404.

Không lấy sự hiện diện của một tenant string trong Redis key làm bằng chứng đủ về bảo mật: cần test **đường phân quyền thực** và không trả nhầm DTO khi query ID giống nhau.

## 30. Test 16 — Derived cache: thay đổi membership của query

Hai cache groups:

~~~text
product-details:tenant=acme:id=42
search:tenant=acme:q=keyboard:sort=price:page=1
~~~

Khi product 42 đổi giá hoặc một product mới được INSERT, một search page có thể cần thay đổi:

~~~text
T1 Search page 1 cache chứa [42, 51, 63].
T2 Writer insert product 77 có giá đứng đầu page 1.
T3 Source query mới phải trả [77, 42, 51].
T4 App B nếu chỉ invalidate product:77 sẽ vẫn HIT
   search page cũ [42, 51, 63].
~~~

### Test đúng

- Warm query cache ở **cả A/B**, ghi lại ordered IDs, page metadata và snapshot generation.
- INSERT/DELETE/UPDATE ảnh hưởng membership/sort tại DB qua A, commit.
- Xác minh invalidate group/search generation/related cache entry **ở B**.
- Đọc lại search qua B và so với **nguồn authoritative query snapshot**, không chỉ so version của các rows cũ.
- Kiểm tra Redis L2 query cache và Caffeine L1 query cache đều được xử lý.

Nếu dùng TTL ngắn cho query eventual, hãy xác định **stale window được phép**; nếu API yêu cầu search generation mới, phải có watermark/commit barrier tương ứng. Một event chỉ chứa `productId` không tự biết mọi derived query liên quan; có thể cần dependency index hoặc invalidation theo group.

## 31. Test 17 — Redis Cluster, replication và failover khi topology đòi hỏi

Test hai app trên một Redis standalone **không đủ** để khẳng định hệ thống chạy an toàn trên Redis Cluster với nhiều primary shards, replica hoặc read-only replica:

| Tình huống topology | Điều cần chứng minh |
| --- | --- |
| Hai keys ở hai hash slots | Client route, key generation, key prefix đúng |
| Redis primary shard bị thay đổi | Reconnect, invalidate consistency và source load budget |
| Một shard `maxmemory` áp lực dù shard khác rảnh | Eviction/miss được xử lý đúng; không coi RAM cluster là một pool |
| Keyspace notification trên nhiều shards | Subscriber có nghe đủ node liên quan không? |
| Redis Pub/Sub reconnect sau failover | Không suy message bị mất sẽ tự replay |
| Sharded Pub/Sub | Đúng shard/channel hash slot, scope delivery |
| Redis replica hoặc DB read replica chậm | Request có minVersion không lấy snapshot cũ |
| Redis L2 timeout khi failover | Fallback theo contract và giới hạn DB load |

Trong Redis Cluster, **một `PSUBSCRIBE __keyevent@0__:*` nối một node không tự bảo đảm nhận mọi keyevent ở các node khác**. Nếu production sử dụng Cluster mà test chỉ giả định một Redis endpoint, cần một bộ test topology bổ sung.

### Không làm failover tùy tiện trên production

Chạy fault injection trên cluster kiểm thử có quyền, sử dụng công cụ/management API được hỗ trợ. Dùng số key và QPS hạn chế; đo disconnect duration, invalidation lag, event loss và origin load. Không giết shard production để “xem hệ thống có chịu được không” nếu chưa có quy trình chaos được phê duyệt.

## 32. Viết test race có quyết định, không phải may mắn

Các concurrency bugs thường chỉ xuất hiện dưới một thứ tự đặc biệt:

~~~text
load v18 starts -> commit v19 -> invalidate -> load v18 finishes
~~~

Một test tạo 100 threads và hy vọng điều này xảy ra ngẫu nhiên **không đáng tin**. Dùng **barrier ở nguồn hoặc adapter** (được hỗ trợ chỉ trong test) để khóa tiến độ tại đúng điểm:

~~~mermaid
sequenceDiagram
    participant T as Test harness
    participant A as App A
    participant B as App B
    T->>A: Arm loader barrier for key K
    T->>A: GET K (khởi động load)
    A-->>T: Barrier entered (source v18 captured)
    T->>B: PUT K commit v19
    B-->>T: committedVersion=19
    T->>A: Release loader barrier
    A-->>T: Completion được quan sát
    T->>B: GET K minVersion=19
    B-->>T: >= v19 hoặc lỗi theo contract
~~~

### Test hook phải chặn đúng ranh giới

- Nếu hook dừng **trước khi DB SELECT**, sau commit loader có thể đọc v19, không tạo race mong muốn.
- Nếu hook dừng **sau khi cache put**, không thể kiểm tra stale publication nữa.
- Phải cố định snapshot v18 và giữ completion **trước khi publish**.
- Mọi barrier có **timeout tối đa** và được release trong `finally` khi assertion thất bại.
- Chỉ chặn đúng key/runId để không làm treo mọi request của App A.

### Biểu thức eventually cũng cần giới hạn

~~~java
await()
    .atMost(Duration.ofSeconds(5))
    .pollInterval(Duration.ofMillis(100))
    .untilAsserted(() -> {
        ProductResponse value = clientB.getProduct(42);
        assertTrue(value.version() >= 19);
    });
~~~

Đây là pseudo-usage của thư viện kiểu **Awaitility**; cần dependency và helpers phù hợp. Poll bounded giúp test eventual behavior ít flaky, nhưng **không được dùng để che RYW violation**: nếu request đầu tiên với `minVersion=19` đã trả HTTP 200 v18, test phải fail ngay dù request thứ hai sau 100ms trả đúng.

## 33. Test suite phải phân biệt ba loại kết quả

Một test multi-process cần ghi lại ít nhất ba lớp:

1. **Đúng nghiệp vụ:** version, dữ liệu, tenant, negative/derived query membership, permission scope.
2. **Đúng phân phối:** listener nhận/applied, L1/L2 invalidation, cache miss/load path và consistency giữa process.
3. **Đúng vận hành:** p95/p99, origin QPS, queue/backpressure, connection errors, resource usage và hồi phục sau lỗi.

Ví dụ một request trả đúng v19 nhưng phải query DB 100 lần do Redis outage có thể **đạt correctness** mà **không đạt performance/resilience**. Một response nhanh từ L1 v18 có thể **đạt latency** mà **vi phạm RYW**. Test nên trình bày cả hai thay vì chỉ một boolean “passed”.

### Chất lượng dữ liệu test

Nguồn/snapshot có thể có độ trễ từ replica; nếu assert version, hãy dùng primary/DB fixture hoặc nguồn có watermark đáng tin. Tránh ràng buộc test vào wall-clock thời điểm commit nếu chỉ cần so **monotonic version**. Khi có timing requirement, ghi clock skew, network/GC noise và budget đo rõ.

## 34. Metrics và trace tối thiểu cho hai tiến trình

Một test harness không nên chỉ nhìn HTTP body. Để giải thích pass/fail, cần correlation và metrics từ cả A/B:

| Signal | Thu ở đâu? | Câu hỏi |
| --- | --- | --- |
| `http_requests_total`, p95/p99 | A/B | Request có đáp ứng SLO không? |
| `cache_l1_hits/misses` | Caffeine A/B | Các process có đang hit local như kỳ vọng? |
| `cache_l2_hits/misses` | Redis adapter A/B | Có thật Redis được dùng khi L1 miss? |
| `cache_l2_errors_total` | Redis client/adapter | Redis outage gây bao nhiêu lỗi? |
| `source_loads_total` | Repository/source adapter A/B | Có DB calls trùng do stampede không? |
| `source_load_duration_seconds` | Source adapter | Có tăng p99 khi Redis miss dồn tải? |
| `cache_evictions_total` | Caffeine/Redis phù hợp | Entry mất do capacity hay TTL? |
| `cache_invalidation_received_total` | Listener A/B | Node nào nhận event? |
| `cache_invalidation_applied_total` | Listener/cache adapter | Node nào thực sự xóa local entry? |
| `subscriber_connected` | A/B | Node có đang nghe sự kiện không? |
| `cache_version_rejects_total` | L1/L2 read path | Có lần hit version thấp hơn minVersion? |
| `cache_reconcile_total` | Reconnect protocol | Có xử lý event gap không? |
| `cache_publish_failure_total` | Writer/outbox relay | Ghi DB thành công nhưng phát event lỗi? |
| `source_connection_pool_active/pending` | JDBC pool | Các loader có đẩy DB tới giới hạn? |
| `jvm_memory_used/GC_pause/CPU` | A/B | L1/future/callback có gây overhead? |

Các metric trên là **tên minh họa**; Actuator/Micrometer/Caffeine/Redis client có tên thực phụ thuộc version/config. Không giả định một Spring annotation tự tạo đủ tất cả metrics. Những signal như **source loads, invalidation applied và minVersion rejects** thường cần instrumentation ứng dụng.

### Denominator và aggregation

- L1 hit rate = L1 hits / tất cả L1 lookups.
- L2 hit rate có điều kiện = L2 hits / **L1 misses đi đến L2**.
- Redis `keyspace_hits/misses` phản ánh những lookup Redis quan sát được, **không tính request đã hit Caffeine**.
- Tổng source loads phải tính **A+B** hoặc DB server query counts có filter đúng runId, không đọc riêng A rồi kết luận có một load toàn cụm.
- Các counter tích lũy lấy **delta trong khoảng test**, không nhìn số từ trước fixture.

### Trace một request chéo node

Một test report hữu ích:

~~~text
runId=it-001, key=(test-001,42), minVersion=19

PUT App A: committedVersion=19, eventId=evt-42-19
App A: l1Evict=1, l2Evict=1, eventPublishAttempt=1
App B: listenerReceived=1, listenerApplied=1
GET App B: l1Miss=1, l2Miss=1, sourceVersion=19
Outcome: RYW PASS, request p99 within test budget
~~~

**Không giả định eventPublishAttempt=1 đồng nghĩa listenerApplied=1.** Chúng là hai loại bằng chứng khác nhau; nếu Pub/Sub bị ngắt, request có thể vẫn đúng nhờ version barrier dù listener không nhận.

## 35. Tổ chức test suite trong CI

Một pipeline hiệu quả không cần chạy mọi chaos scenario trên mọi lần commit. Có thể chia:

| Lớp | Phạm vi | Khi chạy |
| --- | --- | --- |
| **Fast unit** | Key generation, null/error, envelope/version, TTL helpers | Mỗi commit |
| **Single-JVM Spring integration** | Proxy, `@Cacheable`/`@CacheEvict`, CacheManager | Mỗi commit |
| **Two-process smoke** | A/B identity, Redis shared, L1 isolation, write/RYW | Mỗi commit/PR khi tài nguyên cho phép |
| **Two-process fault** | Pub/Sub gap, Redis down, loader race, rollback | PR nhạy cảm hoặc nightly |
| **Cluster/staging chaos** | Redis failover, sharded events, replication lag, large scale | Theo lịch/procedure có kiểm soát |

### Trình tự CI có thể tái tạo

~~~text
Build ứng dụng có cùng commit SHA.
  -> Tạo network, Redis và PostgreSQL test riêng.
  -> Apply schema migrations, seed fixture theo runId.
  -> Khởi động App A và App B riêng.
  -> Đợi HTTP readiness và subscriber readiness.
  -> Kiểm tra hai process IDs khác nhau.
  -> Chạy baseline cache cross-JVM.
  -> Chạy write/invalidation/RYW.
  -> Chạy fault/race tests với timeout và cleanup.
  -> Export logs/metrics/traces/artifacts khi fail.
  -> Stop apps, Redis, DB và xóa test resources do run sở hữu.
~~~

### Một nguyên tắc quan trọng về resource ownership

Process/JVM khởi động bởi test phải được dừng trong `finally`/test cleanup, kể cả khi test timeout. Nếu dùng `ProcessBuilder`, phải quản stdout/stderr để tránh pipe đầy khiến child process block; đóng process và chờ bounded termination, rồi mới dùng force kill trong môi trường test nếu cần.

Redis/Testcontainers/Compose resources phải được quản bởi một test run có ID cụ thể. Không xóa container/volume theo wildcard quá rộng khi CI trên shared host.

### Không dùng sleep thay assertion

Thay vì:

~~~java
Thread.sleep(2000);
assertEquals(19, getFromB().version());
~~~

với eventual behavior, dùng bounded polling như Awaitility và **kiểm tra đúng trạng thái**. Với RYW, kiểm tra **từng response**; tuyệt đối không chấp nhận 200 v18 tạm thời rồi xem test pass vì sau đó 200 v19.

## 36. Ma trận chấp nhận hành vi tích hợp

| Bài test | Điều kiện pass có ý nghĩa | Phát hiện |
| --- | --- | --- |
| A/B identity | Hai process IDs và local cache IDs khác nhau | Test giả lập nhiều node trong một JVM |
| L1 warm hit A | Lần hai không tăng origin loads | Cache path bypass/proxy/key sai |
| B lấy L2 sau A fill | B không query DB thêm khi tuần tự | Redis endpoint/prefix/serializer không thống nhất |
| Local clear A | B L1 không tự biến mất nếu không có event | Hiểu nhầm local cache là shared |
| A commit → B RYW | B không trả HTTP 200 version cũ | Stale L1/L2, thiếu version barrier |
| Pub/Sub gap | Reconnect không giả định replay, node reconcile | Phụ thuộc Pub/Sub như durable queue |
| Outbox event recovery | Event chưa giao có thể replay theo retention/ACK | Dual-write gap |
| Loader v18 hoàn tất sau commit v19 | Không ghi/đọc lùi v18 trái contract | Stale repopulation |
| Negative cache → INSERT | B không trả 404 cũ khi contract cần mới | Thiếu invalidation negative entry |
| Query membership thay đổi | Search page phản ánh insert/sort theo policy | Chỉ evict row detail |
| TTL của L1/L2 | Không vượt hardDeadline nguồn | Reset tuổi snapshot khi promote |
| Redis eviction | Cache miss có thể nạp lại an toàn | Phụ thuộc key sống đủ TTL |
| Redis outage | Fallback/error đúng, source load bounded | Cache failover kéo sập DB |
| Concurrent miss nhiều JVM | Origin QPS và duplicate loads trong budget | Nhầm local single-flight là distributed |
| Tenant A/B cùng product ID | Không trộn cache entries/permissions | Cache key thiếu tenant/scope |
| App v1/v2 rolling | Đọc cache đúng schema hoặc fail/miss an toàn | Serializer incompatibility |
| Reconnect/failover | Subscriptions trở lại đúng topology; gap được xử lý | Node mất thông báo sau failover |
| Spring self-invocation | Có test phản chứng, đường sửa đi qua proxy | `@Cacheable`/`@CacheEvict` bị bypass |

**Lưu ý:** không có “pass” tuyệt đối nếu chưa xác định trước consistency contract. Ví dụ eventual read có thể chấp nhận stale ngắn, nhưng RYW request có mốc commit thì không được trả bản thấp hơn. Hãy ghi rõ từng assertion và giới hạn thời gian.

## 37. Bài tập thực hành

### Bài A — Hai threads hay hai JVM?

Nhóm chạy hai threads trong cùng `@SpringBootTest`, cả hai đọc cùng Caffeine cache. Test thành công. Họ đã chứng minh local cache invalidation giữa hai pod chưa?

**Gợi ý:** chưa. Hai threads chia heap/cache object. Cần App A và B là hai process với `cacheInstanceId` riêng.

### Bài B — A fill, B read

App A đã nạp product 42 vào Redis, B vẫn gọi database khi đọc tuần tự lần đầu. Những yếu tố nào phải kiểm tra?

**Gợi ý:** cùng Redis instance/logical DB? Prefix/key/schema/serializer? B có đi qua Spring proxy/CacheManager không? Redis key có thực sự được ghi và chưa hết TTL? B đang chạy đúng code version không?

### Bài C — Vì sao CompositeCacheManager không đủ?

Ứng dụng khai báo `CompositeCacheManager(caffeine, redis)` rồi kỳ vọng mỗi L1 miss sẽ tự tìm L2. Vì sao kỳ vọng sai?

**Gợi ý:** composite tìm cache theo tên trên managers, không mặc định là read-through pipeline nhiều tầng. Cần adapter có semantics L1→L2→source.

### Bài D — Event mất nhưng request đúng

App B không nhận Redis Pub/Sub event v19, nhưng request GET `minVersion=19` vẫn trả v19 bằng cách bypass L1 và đọc primary. Test nào pass và test nào fail?

**Gợi ý:** RYW request correctness có thể PASS; event-delivery test phải ghi nhận B bị gap/reconcile chưa đủ. Không suy event nhận đủ từ response đúng.

### Bài E — B bị reconnect

B mất subscribe 10 giây nhưng HTTP vẫn hoạt động, L1 chứa product v18. A commit v19. Vì sao restart cả JVM B **không thay thế** test chỉ ngắt subscriber?

**Gợi ý:** restart mất L1, còn subscriber-only disconnect giữ nguyên old L1. Hai failure modes khác nhau.

### Bài F — Truy vấn nguồn chậm

Loader A đọc v18 và giữ completion. B commit v19, Redis DEL. Sau đó A put v18 lên Redis. Test assertion cần kiểm tra gì?

**Gợi ý:** không chỉ Redis DEL đã chạy; phải xác minh v18 không được publish/serve trái contract sau v19, dùng version/generation/fencing.

### Bài G — Negative cache

B đã cache `Absent(product:999)`. A INSERT product 999, commit. B tiếp tục 404. Cần sửa ở đâu?

**Gợi ý:** invalidation negative entries sau insert, L1/L2 event propagation hoặc source version barrier; không coi lỗi source thành Absent.

### Bài H — Redis outage và DB

20 JVM cùng bypass Redis khi nó down, API vẫn trả 200 nhưng DB pool cạn, p99 tăng gấp 20. Hệ thống đã resilient chưa?

**Gợi ý:** chưa. Cần source load/concurrency budget, retry control, circuit breaker/fallback, phân biệt correctness và khả năng chịu tải.

### Bài I — Rolling serializer

App A ghi JSON v1, B v2 đọc cùng key với schema mới. B bị deserialize error. Hai phương án kiểm soát?

**Gợi ý:** versioned namespace và compatibility/migration-aware serializer; xử lý mismatch thành miss/failure có đo, không làm sai DTO.

### Bài J — Query membership

Search page cache có IDs [42,51,63]; A insert product 77 phải đứng đầu. Vì sao so version của [42,51,63] vẫn không chứng minh kết quả mới?

**Gợi ý:** INSERT làm thay **tập thành viên và thứ tự**, cần query snapshot/generation/dependency invalidation.

### Bài K — Test không ổn định

Một test dùng `Thread.sleep(100)` chờ Pub/Sub, chạy xanh local nhưng đỏ CI. Cách cải thiện?

**Gợi ý:** listener readiness và event applied metrics, bounded polling với deadline, barrier/clock control, logs khi timeout.

### Bài L — Tenant leak

Tenant acme và beta đều có product 42, Redis key chỉ `product:42`. Hai-node test nào phát hiện lỗi?

**Gợi ý:** đọc cùng ID tại hai tenant qua A/B, so DTO, authorization và invalidation scope; cần key chứa tenant/scope.

### Bài M — Read replica trễ

B invalidated L1/L2 thành công sau v19 nhưng loader đọc DB replica v18 rồi cache lại. Có phải Redis Pub/Sub bị lỗi?

**Gợi ý:** không. Đó là source freshness/read replica lag; cần minimum version watermark, primary fallback hoặc bounded error.

### Bài N — Đếm source loads

100 HTTP requests vào 10 key, local single-flight gộp theo key. Có thể tính source loads bằng số request không?

**Gợi ý:** không. Đo load thực tại repository/DB; số loads phụ thuộc overlap, cache state, process, retries và failure.

### Bài O — Health check quá sớm

App A/B đều trả `/actuator/health=UP`, nhưng B subscriber chưa đăng ký. Test invalidation phát ngay rồi fail. Điều gì còn thiếu?

**Gợi ý:** điều kiện `subscriberReady` và handling event gap; HTTP health không đồng nghĩa data cache consistency ready.

## 38. Case study: bài test một JVM xanh, production nhiều pod trả giá cũ

**Bối cảnh giả định:**

~~~text
Spring Boot product-service, 12 pod:
  Caffeine L1 expireAfterAccess(10 phút)
  Redis L2 TTL 5 phút
  PostgreSQL source version tăng theo sản phẩm
  @CacheEvict ở ProductService.invalidateProduct(...)
  ProductService.updatePrice(...) gọi this.invalidateProduct(...)
  Redis Pub/Sub để xóa L1 của những pod khác
~~~

Unit test thấy `repository.updatePrice` được gọi và `ProductService` trả HTTP 200, nhưng không đo cache evict thật. Test Spring context một JVM chỉ warm L1 ở chính node đang update, không có node B.

### Sự cố xảy ra

~~~text
10:00 App B cache product 42 version 18.
10:01 App A update DB product 42 -> version 19.
10:01 A gọi this.invalidateProduct() -> proxy advice không chạy.
10:01 Redis L2 vẫn giữ version 18.
10:02 App B nhận request GET -> L1 HIT version 18.
10:09 App B vẫn hit version 18 do expireAfterAccess gia hạn idle.
~~~

Việc mở thêm 12 replicas không phải nguyên nhân gốc của self-invocation, nhưng nó **làm lỗi quan sát không đồng nhất**: có pod cold nên trả v19, pod khác có L1 cũ trả v18. Điều này khó tái hiện nếu mọi request test đều rơi vào một JVM duy nhất.

### Thiết kế lại bài test

1. Khởi động App A/B thật riêng biệt với cùng Redis/Postgres.
2. Warm product 42 version 18 tại **cả A lẫn B**.
3. PUT qua A, xác minh DB commit version 19.
4. GET qua B **ngay** với `minVersion=19`; HTTP 200 v18 là FAIL.
5. Kiểm tra Redis key/value và metrics `evict_applied` tại A; kiểm tra event applied tại B.
6. Thêm test self-invocation qua Spring context để chỉ ra đường advice bị bỏ qua.
7. Refactor sang command + cached query beans; invalidation sau commit.
8. Test lại ở cả hai JVM, kể cả khi B mất subscription và khi loader v18 hoàn tất muộn.

### Kết quả nào thực sự chứng minh đã sửa?

- Method `@CacheEvict`/cache adapter được áp dụng trên đúng key/tầng sau commit.
- B không trả phiên bản thấp hơn mốc commit cho request RYW.
- Event gap được xử lý bằng reconciliation/version check, không chỉ Pub/Sub “thường chạy nhanh”.
- A/B không tạo source load vượt ngân sách dưới cold start/restart.
- Với đường eventual, stale window phù hợp hợp đồng và được đo.

**Đánh giá bài học:** sửa lời gọi `this` giúp Spring advice chạy đúng, nhưng chưa đủ nếu Redis L2 stale, Caffeine L1 đa JVM bỏ lỡ event hoặc loader cũ ghi lại version 18. Test nhiều tiến trình buộc kiến trúc giải quyết **đường đọc, đường ghi và failure path** cùng một lúc.

## 39. Checklist triển khai bài kiểm chứng nhiều tiến trình

- [ ] Xác định rõ contract eventual, RYW, authorization và thời hạn freshness trước khi assert.
- [ ] Có **ít nhất hai JVM/process Spring Boot** riêng, cache local/process IDs khác nhau.
- [ ] Hai app dùng đúng **cùng Redis L2 và DB test**, không rơi vào hai nguồn khác nhau vì env.
- [ ] Test environment có isolation bằng container/network/namespace/runId, không dùng Redis production.
- [ ] Spring cache infrastructure, proxy mode, CacheManager và key/serializer được kiểm chứng.
- [ ] Không nhầm `CompositeCacheManager` là tự động triển khai Caffeine L1→Redis L2.
- [ ] Caffeine L1/Redis L2 có TTL và capacity riêng, cache envelope lưu version/hard deadline.
- [ ] Không reset tuổi source snapshot khi chuyển L2 sang L1 hoặc khi cache hit.
- [ ] Bean `@Cacheable`/`@CacheEvict`/`@CachePut` được gọi qua proxy phù hợp, không bypass qua `this`.
- [ ] Cache key gồm tenant/permission/filter/schema cần thiết; test cross-tenant cùng business ID.
- [ ] Unit test có nguồn counter và Spring-context test đối chứng proxy vs self-invocation.
- [ ] Test cold/warm hit A, Redis shared hit B và xóa L1 local chỉ ở A.
- [ ] Test PUT A → DB commit → GET B eventual và RYW với `minVersion`.
- [ ] Test invalidation after commit và transaction rollback, không public dữ liệu chưa commit.
- [ ] Có version/generation hoặc fencing chống stale repopulation sau DEL/invalidation.
- [ ] Có negative cache INSERT/DELETE và derived query membership tests.
- [ ] Redis L2 error, serialization error, noeviction OOM được phân biệt với cache miss.
- [ ] Test Redis outage/recovery với source load budget, không tạo stampede.
- [ ] Có subscriber readiness riêng với HTTP readiness; thử mất Pub/Sub và reconnect.
- [ ] Nếu dùng Streams/outbox, test replay/idempotency và fan-out scope đúng cho mọi L1 holders.
- [ ] Test restart JVM và subscriber disconnect **riêng**, vì trạng thái L1 khác nhau.
- [ ] Test key/value schema trong rolling deployment App v1/v2.
- [ ] Nếu production dùng Redis Cluster/replicas, có test topology/failover tương ứng.
- [ ] Kịch bản concurrency điều khiển bằng barrier, không phụ thuộc sleep/may rủi.
- [ ] Mọi barrier/pending task có deadline, cleanup trong `finally`.
- [ ] HTTP harness gọi **đúng A/B endpoints**, không qua load balancer ngẫu nhiên.
- [ ] Khi test fail, lưu logs/metrics/traces từ A, B, Redis và source theo cùng runId.
- [ ] Đo L1 hits/misses, L2 conditional hits/misses, origin loads, event applied và version rejects.
- [ ] Đo p95/p99, nguồn QPS, Redis timeout, CPU/GC và DB connection wait trong lỗi.
- [ ] Test-only fault endpoints bị giới hạn mạng/quyền, tuyệt đối không expose production.
- [ ] CI có startup readiness, isolated fixtures, test deadlines và teardown đúng ownership.
- [ ] Không chạy `FLUSHALL`, mass eviction hoặc network disruption trên hệ dùng chung.
- [ ] Phân biệt pass correctness với pass performance; không dùng hit rate cao thay cho chứng minh data freshness.

## Tổng kết

**Kiểm chứng hành vi tích hợp bằng ứng dụng nhiều tiến trình** là bước cần thiết để tin vào một hệ thống cache Spring đang chạy nhiều JVM. Unit test và Spring-context test vẫn hữu ích cho logic cache, SpEL, proxy/self-invocation và provider, nhưng **không thể chứng minh** Caffeine L1 ở pod A được invalidated tại pod B, Redis Pub/Sub không mất thông điệp hoặc các transaction và loader đang cạnh tranh vẫn giữ được version đúng.

Hãy xây một test harness với **hai Spring Boot process độc lập, Redis L2 dùng chung và database có source version**, quan sát qua HTTP. Kiểm tra từ **cold/warm cache và shared Redis hit**, đến **PUT sau commit, cross-process invalidation, RYW, negative cache, TTL/eviction, Redis outage, disconnect/restart và stale repopulation**. Khi test cần sự kiện diễn ra đúng thứ tự, sử dụng **barrier và bounded waiting**, không dựa vào `Thread.sleep` ngẫu nhiên. Cần test riêng những tình huống Redis Cluster/failover và rolling serializer nếu topology production có chúng.

Một hệ thống cache tích hợp đạt yêu cầu không phải chỉ vì HTTP 200 hay hit rate cao: nó phải **trả đúng dữ liệu theo contract, giảm tải nguồn trong ngân sách, phục hồi từ sự cố và có bằng chứng đo được** qua các tiến trình. Đo **source version, L1/L2 hits, origin QPS, invalidation lag, p95/p99, CPU/GC và những lần cache stale bị từ chối**, rồi mới đưa thay đổi vào production.
