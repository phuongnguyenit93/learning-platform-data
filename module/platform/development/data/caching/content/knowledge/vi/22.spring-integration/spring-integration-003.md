# Tích hợp RedisCacheManager cho cache dùng chung

## 1. Tại sao cần RedisCacheManager trong ứng dụng Spring nhiều instance?

Trong chương **Tích hợp Spring** của module **DATA_CACHING**, mục tiêu không phải chỉ gắn thêm annotation để tăng cache hit. Chúng ta muốn **giảm độ trễ và số lần đọc nguồn dữ liệu**, đồng thời vẫn kiểm soát **tính đúng đắn, độ mới và dung lượng**. Khi ứng dụng Spring Boot được triển khai thành nhiều JVM, Redis là một lựa chọn cho tầng cache dùng chung ngoài tiến trình.

Giả sử hệ thống bán hàng có ba instance API:

~~~text
                      Load balancer
                        /    |    \
                  API A    API B    API C
                     \       |       /
                      Redis cache
                           |
                  DB là nguồn chính thức
~~~

Nếu mỗi JVM chỉ sử dụng Caffeine local, lần đọc đầu tiên của một sản phẩm trên A, B, C có thể tạo ba lần query DB. Mỗi JVM cũng có bản sao riêng, nên việc A evict key không tự làm B và C evict.

Với **Spring Data Redis**, một bean `RedisCacheManager` thực hiện Spring Cache abstraction bằng Redis. Các instance cùng namespace, credential và Redis deployment sẽ truy cập chung keyspace, nên kết quả nạp ở A có thể được B/C dùng lại.

~~~mermaid
sequenceDiagram
    participant A as Spring Boot A
    participant R as Redis
    participant D as Database
    participant B as Spring Boot B
    A->>R: GET productCard::t17:42:VND
    R-->>A: MISS
    A->>D: Load ProductCard rev10
    D-->>A: DTO rev10
    A->>R: SET key serialized DTO + TTL
    R-->>A: OK
    B->>R: GET cùng key
    R-->>B: HIT rev10
    Note over B: Không cần đọc DB lần nữa
~~~

**RedisCacheManager không phải database repository.** Nó chỉ quản lý cache value. Redis `GET` bị miss **không tự chạy SQL**; Spring Cache interceptor quyết định gọi thân phương thức, rồi lưu kết quả nếu phù hợp.

### Sau bài này, bạn có thể

1. Khởi tạo Spring Boot có Spring Cache và Spring Data Redis.
2. Tạo RedisCacheManager với cache name, prefix/schema version, TTL và JSON serializer cụ thể.
3. Sử dụng `@Cacheable`, `@CacheEvict` và Cache API với **key logic nhất quán** qua nhiều instance.
4. Phân biệt giới hạn của `transactionAware()`, event `AFTER_COMMIT`, invalidation và stale-fill.
5. Xử lý cache miss, lỗi Redis, stampede, TTL và Redis memory policy an toàn.
6. Kiểm thử chia sẻ cache qua hai Spring context/JVM, quan sát độ trễ, tải DB và mức độ mới.

## 2. RedisCacheManager nằm ở tầng nào của Spring Cache?

Spring Cache cung cấp một **abstraction** để ứng dụng nói “lưu kết quả với cache name và key này”. RedisCacheManager là một **provider implementation** biến những thao tác đó thành đọc/ghi Redis.

| Thành phần | Vai trò | Không tự giải quyết |
| --- | --- | --- |
| `@EnableCaching` | Bật cache annotation processing | Không tạo Redis server |
| `@Cacheable` | Tra cứu cache trước khi chạy method | Không biết DB revision mới nhất |
| `@CacheEvict` | Yêu cầu xóa entry/nhóm cache | Không tự bảo đảm chạy sau DB commit |
| `@CachePut` | Chạy method và cập nhật cache từ result | Không xác minh result đủ mới |
| `CacheManager` | Cung cấp cache theo tên | Không nhất thiết là cache phân tán |
| `RedisCacheManager` | Tạo Redis-backed `Cache` objects | Không điều phối distributed loader toàn cụm |
| `RedisCacheConfiguration` | TTL, prefix, serializer, null policy cho mỗi cache | Không đặt nghiệp vụ freshness thay ứng dụng |
| `RedisConnectionFactory` | Tạo kết nối/client Redis | Không biến cache thành DB transaction |
| `RedisCacheWriter` | Thực hiện lệnh đọc/ghi và clear ở Redis | Không mặc định tạo tính nguyên tử xuyên SQL/Redis |
| `CacheErrorHandler` | Chính sách xử lý exception khi thao tác cache qua annotation | Không mặc định bảo vệ DB fallback |

### 2.1. Đường đọc và đường ghi

~~~mermaid
flowchart TD
    REQ[Service method được gọi qua Spring proxy] --> K[Tạo key từ SpEL hoặc KeyGenerator]
    K --> GET{RedisCache GET}
    GET -- HIT --> VAL[Deserialize và trả DTO]
    GET -- MISS --> SRC[Chạy thân method: DB/source]
    SRC --> U{Result cacheable?}
    U -- Có --> PUT[RedisCache PUT với TTL]
    U -- Không --> RESP[Trả result, không put]
    PUT --> RESP
    GET -- Redis error --> ERR[Áp CacheErrorHandler hoặc propagate error]
~~~

Với cùng `cacheNames`, key generator, serialization và Redis namespace, các Spring instance có thể chia sẻ entry. **Dùng chung không bằng nhất quán mạnh**: nếu DB đã thay nhưng key cũ chưa bị invalidated, mọi JVM vẫn có thể cùng đọc một value stale.

### 2.2. Redis một tầng và Caffeine + Redis hai tầng là hai kiến trúc khác

- **Một tầng Redis:** `@Cacheable` trỏ trực tiếp tới `RedisCacheManager`. Tất cả instance query Redis cho mỗi cache lookup.
- **Caffeine local:** `@Cacheable` trỏ tới `CaffeineCacheManager`. Entry chỉ thuộc JVM hiện tại.
- **Hai tầng L1 + L2:** service/adapter tự phối hợp Caffeine→Redis→DB, populate và invalidation. Chỉ khai báo cả hai CacheManager hoặc bọc `CompositeCacheManager` **không tự tạo near-cache nhất quán**.

Trước khi viết code, quyết định: endpoint cần shared Redis cache trực tiếp hay cần thêm L1 đủ lợi ích để chấp nhận bài toán coherence giữa các JVM.

## 3. Chuẩn bị project Spring Boot

Ví dụ sử dụng cách cấu hình quen thuộc của **Spring Boot 3.x / Spring Data Redis tương thích**. Phương thức/constructor của một số serializer, cache writer và property có thể đổi ở phiên bản mới hơn; khi triển khai thật cần đối chiếu đúng dependency/JDK. Đoạn mã trong bài không giả định chúng đã được benchmark hoặc chạy trên phiên bản chưa xác định.

### 3.1. Dependencies

Với Gradle:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-cache'
    implementation 'org.springframework.boot:spring-boot-starter-data-redis'
    implementation 'org.springframework.boot:spring-boot-starter-actuator'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}
~~~

- `spring-boot-starter-cache` cung cấp Spring caching abstraction và integration.
- `spring-boot-starter-data-redis` cung cấp RedisConnectionFactory, RedisTemplate, RedisCacheManager; thông thường Lettuce là client mặc định theo starter.
- `spring-boot-starter-actuator` hữu ích cho health/metrics, không bắt buộc để RedisCacheManager đọc/ghi.
- Nếu cần Prometheus, thêm registry tương ứng theo cấu hình build.
- Không cần Caffeine dependency để dùng **chỉ Redis**, nhưng có thể thêm nếu thiết kế có L1.

Không khai báo version của từng dependency tùy ý nếu Spring Boot BOM/dependency management đã quản lý version. Sự tương thích Redis server/client/JDK là một phần của kiểm thử tích hợp.

### 3.2. Redis cho local development và Redis production

Một Redis riêng trên máy phát triển có thể chạy ở `127.0.0.1:6379`. Trong production:

- Dùng private network, ACL, authentication và TLS theo hạ tầng.
- Không nhúng password vào source code hoặc Git.
- Đặt timeout hợp lý; client có thể timeout hoặc reconnect khi Redis failover.
- Tính headroom RAM cho Redis, persistence/replication buffers và allocator, không đặt `maxmemory` bằng toàn bộ container memory limit.
- Tách cache có thể mất khỏi lock/idempotency/queue không được phép eviction, nếu có thể.

Redis có thể hoạt động một node, primary/replica + Sentinel hoặc Redis Cluster. Cách tạo connection factory/topology cần đúng loại deployment; **đổi host đơn giản sang một cluster node không tự làm mọi client cluster-aware**.

### 3.3. Configuration properties

Một ví dụ `application.yml` cho **môi trường local/staging có Redis ngoài**:

~~~yaml
spring:
  data:
    redis:
      host: ${REDIS_HOST:localhost}
      port: ${REDIS_PORT:6379}
      username: ${REDIS_USERNAME:default}
      password: ${REDIS_PASSWORD:}
      timeout: 300ms

management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics
~~~

`${...}` là cú pháp Spring property placeholders. Không hardcode credential. Môi trường cần TLS phải cấu hình SSL/TLS với verification đúng; cấu hình ví dụ trên **chưa** chứng minh kết nối bảo mật. Trong Redis Cluster hoặc Sentinel, dùng properties cho topology tương ứng thay vì chỉ một host/port.

**Không bật public Actuator endpoints hoặc lộ secret/metrics nhạy cảm** chỉ để tiện quan sát. Kiểm soát access và network boundary trong production.

## 4. Chọn cache name, key namespace và TTL trước khi cấu hình

Ví dụ hệ thống có hai loại projection:

| Cache | Value | Key logic | TTL minh họa | Mức freshness |
| --- | --- | --- | --- | --- |
| `productCard` | `ProductCard` | tenant:productId:locale | 2 phút | Có invalidation sau product update |
| `categoryIds` | `CategoryProductIds` | tenant:categoryId:sort | 30 giây | Cần invalidation khi chuyển category |

TTL trên chỉ là **giá trị học tập**, không phải chính sách mặc định. Với quyền đã thu hồi, giá chốt giao dịch hoặc tồn kho để đặt hàng, cần hợp đồng nhất quán chặt và có thể phải bypass cache.

### 4.1. Prefix phải có ý nghĩa và ổn định

Một key vật lý có thể có dạng:

~~~text
shop:cache:v3:productCard::t17:42:vi-VN
shop:cache:v3:categoryIds::t17:7:newest
~~~

Trong đó:

- `shop:cache:v3:`: namespace theo ứng dụng và schema version.
- `productCard::` / `categoryIds::`: cache name phân tách loại value.
- `t17`: tenant đã được xác thực.
- `42` / `7`: resource ID.
- `vi-VN` hoặc `newest`: biến thể làm output khác nhau.

Không dùng cùng một cache name/key cho hai kiểu DTO không tương thích. Khi schema đổi, versioned prefix giúp tránh đọc sai value cũ, nhưng cũng có thể tạo đợt cache miss khi rollout: cần bounded warmup/loader limit.

### 4.2. Không để key chứa dữ liệu nhạy cảm

Không đưa JWT, session secret, email, số thẻ hoặc thông tin riêng tư không cần thiết vào key. Redis key có thể xuất hiện trong metrics, dump, debug/log và command traces; dù không có `GET` value, key vẫn có thể làm lộ dữ liệu.

Key phải đủ phân biệt tenant/authorization context **nếu value thực sự phụ thuộc chúng**. Đừng bỏ tenant để tăng hit rate vì có thể làm lộ dữ liệu giữa khách hàng.

### 4.3. Thứ tự lập chính sách

Trước khi viết `RedisCacheManager`, thống nhất:

1. Source of truth là database/dịch vụ nào?
2. Kết quả của method có thể cache theo key nào?
3. TTL tối đa và data freshness SLO bao nhiêu?
4. Khi DB commit, ai invalidates cache và các key phụ thuộc?
5. Nếu Redis lỗi, request nên fallback với giới hạn hay fail closed?
6. Mỗi value tối đa bao nhiêu byte và cache cần bao nhiêu RAM?
7. Làm sao đo Redis HIT/MISS/ERROR, API p99 và stale reads?

Những câu hỏi này thuộc **nghiệp vụ và kiến trúc**, không thể được RedisCacheManager giải quyết hoàn toàn bằng một builder.

## 5. Tạo RedisCacheManager với cấu hình riêng từng cache

Cấu hình production thường cần **TTL khác nhau theo cache name**, serializer an toàn cho từng DTO và prefix tránh collision. Dưới đây là cấu trúc Java minh họa với Spring Boot 3.x/Spring Data Redis tương thích.

### 5.1. Hai immutable DTO

~~~java
public record ProductCard(
    String tenantId,
    long productId,
    String locale,
    String name,
    long revision
) {}

public record CategoryProductIds(
    String tenantId,
    long categoryId,
    String sort,
    List<Long> productIds,
    long revision
) {}
~~~

Dùng DTO bất biến giúp giảm rủi ro chia sẻ mutable references. `revision` dùng để giải thích kiểm soát phiên bản; không mặc định Redis sẽ tự so sánh revision khi Spring Cache đọc/ghi.

### 5.2. Cache configuration theo cache name

~~~java
@Configuration(proxyBeanMethods = false)
@EnableCaching
public class SharedRedisCacheConfig {

    @Bean("redisCacheManager")
    public RedisCacheManager redisCacheManager(
            RedisConnectionFactory connectionFactory) {

        RedisCacheConfiguration common =
            RedisCacheConfiguration.defaultCacheConfig()
                .disableCachingNullValues()
                .computePrefixWith(
                    name -> "shop:cache:v3:" + name + "::");

        RedisCacheConfiguration productConfig =
            common.entryTtl(Duration.ofMinutes(2))
                .serializeValuesWith(
                    RedisSerializationContext.SerializationPair
                        .fromSerializer(
                            new Jackson2JsonRedisSerializer<>(
                                ProductCard.class)));

        RedisCacheConfiguration categoryConfig =
            common.entryTtl(Duration.ofSeconds(30))
                .serializeValuesWith(
                    RedisSerializationContext.SerializationPair
                        .fromSerializer(
                            new Jackson2JsonRedisSerializer<>(
                                CategoryProductIds.class)));

        return RedisCacheManager.builder(connectionFactory)
            .cacheDefaults(common.entryTtl(Duration.ofSeconds(30)))
            .withInitialCacheConfigurations(
                Map.of(
                    "productCard", productConfig,
                    "categoryIds", categoryConfig))
            .disableCreateOnMissingCache()
            .build();
    }
}
~~~

**Ví dụ cần bổ sung imports và cấu hình serializer/mapper tùy phiên bản.** Khi dùng Jackson DTO có field đặc biệt (time, polymorphic types, generics), phải kiểm tra module, deserialization và compatibility thực tế. Không bật **default typing không hạn chế** hoặc deserialization Java native từ payload không tin cậy chỉ để giải quyết lỗi type.

Ý nghĩa các cấu hình:

| Cấu hình | Tác dụng | Sai lầm thường gặp |
| --- | --- | --- |
| `@EnableCaching` | Kích hoạt Spring Cache proxy/advice | Chỉ cấu hình Redis mà quên enable cache annotation |
| `computePrefixWith` | Cùng cache name/key được namespace rõ | Dùng chung Redis mà collision tên key |
| `entryTtl` | Giới hạn tuổi entry theo cache | Coi TTL là bảo đảm dữ liệu chưa stale |
| `disableCachingNullValues` | Không lưu null qua manager này | Nhầm null và NOT_FOUND marker |
| `serializeValuesWith` | Chuyển typed DTO thành bytes | Dùng một serializer cho mọi type không tương thích |
| `withInitialCacheConfigurations` | Tạo cache được khai báo trước | Nhầm cache name trong annotation |
| `disableCreateOnMissingCache` | Không tự tạo cache với tên chưa biết | Tưởng typo cache name sẽ tự hoạt động |
| `cacheDefaults` | Giá trị mặc định cho những cache khác nếu được tạo | Quên explicit config cho từng cache |

Với `disableCreateOnMissingCache()`, chỉ các cache được khai báo hợp lệ mới có thể được tra cứu. Nó giúp phát hiện lỗi gõ tên, nhưng cần test khi áp dụng với cache được tạo động. Nếu ứng dụng dùng nhiều DTO types và cache name, **mỗi cache có value serializer phù hợp**, không reuse một `Jackson2JsonRedisSerializer<ProductCard>` cho `CategoryProductIds`.

### 5.3. Tại sao không chỉ dùng properties mặc định?

Spring Boot có thể tự cấu hình RedisCacheManager khi đủ dependency/connection và không bị bean tự định nghĩa thay thế. Bạn có thể đặt TTL chung bằng properties, nhưng khi cần **hai TTL, hai serializer và prefix versioned**, cấu hình chương trình thường rõ hơn.

Nếu tự tạo bean `RedisCacheManager` thì **cần hiểu nó có thể thay thế auto-configuration** cho bean CacheManager mặc định. Đừng đồng thời cấu hình hai đường và nghĩ mọi property đều áp vào đúng bean mong muốn; kiểm tra bean được inject, cache names, key thực và TTL trong Redis.

### 5.4. Dùng Redis Cache API để kiểm tra key logic

~~~java
Cache cache = redisCacheManager.getCache("productCard");
if (cache == null) {
    throw new IllegalStateException("Missing productCard cache");
}

String logicalKey = "t17:42:vi-VN";
Cache.ValueWrapper hit = cache.get(logicalKey);
~~~

`Cache.get(logicalKey)` sử dụng prefix/serializer đã cấu hình. Nếu thao tác xóa trực tiếp bằng `StringRedisTemplate.delete(...)`, phải biết **key vật lý** RedisCacheManager đã sinh. An toàn hơn, khi có thể, hãy dùng `cache.evict(logicalKey)` để tránh nhầm prefix hoặc key serializer.

### 5.5. TTL riêng không đồng nghĩa TTL cho từng phần tử Hash

Spring Data Redis Cache thông thường lưu cache entry theo **Redis key**. TTL là expiration của **Redis key được ghi**, không phải tự động TTL của mỗi field trong một Hash. Nếu cần time-to-live theo từng business field, phải chọn representation và tính năng Redis phù hợp; không suy từ `entryTtl` rằng các field con có vòng đời độc lập.

## 6. Dùng @Cacheable để nhiều instance chia sẻ kết quả phương thức

### 6.1. Service query trong Spring

~~~java
@Service
public class ProductQueryService {
    private final ProductRepository repository;

    public ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheManager = "redisCacheManager",
        cacheNames = "productCard",
        key = "#p0 + ':' + #p1 + ':' + #p2",
        unless = "#result == null"
    )
    public ProductCard findCard(
            String trustedTenantId,
            long productId,
            String locale) {

        return repository.loadCard(
            trustedTenantId, productId, locale);
    }
}
~~~

`ProductRepository` là dependency của ứng dụng; method `loadCard` là ví dụ. Khi lời gọi `findCard("t17",42,"vi-VN")` đi qua Spring proxy:

~~~text
Key logic  = t17:42:vi-VN
Cache name = productCard
Redis key  = shop:cache:v3:productCard::t17:42:vi-VN
TTL        = 120 giây (theo config minh họa)
~~~

**Cùng key logic và cùng prefix/serializer** trên JVM A và B mới giúp hai JVM thấy cùng entry. Nếu một instance dùng `shop:cache:v2` và instance khác `v3` trong rolling deploy, chúng **cố ý không hit cùng dữ liệu** để giữ schema isolation.

### 6.2. Đường HIT và MISS

~~~text
GET lần đầu ở JVM A:
  Redis GET -> nil
  repository.loadCard() -> ProductCard rev10
  Redis SET serialized value với TTL
  trả ProductCard

GET lần sau ở JVM B:
  Redis GET -> ProductCard rev10
  Spring Cache trả DTO
  repository.loadCard() KHÔNG chạy ở JVM B
~~~

Nhưng **GET nil** có thể là key chưa từng tồn tại, TTL expired, bị maxmemory eviction hoặc vừa bị writer invalidated. `@Cacheable` không tự trả nguyên nhân thiếu key. Redis **GET ERROR** là tình huống khác hẳn MISS.

### 6.3. Key phải có các chiều ảnh hưởng kết quả

| Đầu vào | Đưa vào key khi nào? | Nguy cơ nếu thiếu |
| --- | --- | --- |
| `tenantId` | Kết quả bị phân tách theo tenant | Rò dữ liệu giữa tenant |
| `productId` | Cache nhiều sản phẩm | Trả nhầm sản phẩm |
| `locale` | Tên/mô tả khác ngôn ngữ | Nội dung sai locale |
| `currency` | Giá/hiển thị theo tiền tệ | Giá trị sai đơn vị |
| Permission scope | Projection khác theo role/quyền | Lộ thông tin không được phép |
| Schema version | DTO/serializer có thay đổi không tương thích | Giải mã nhầm payload cũ |

Không nhét requestId/traceId vào key khi chúng không ảnh hưởng output, vì mọi request sẽ tạo một entry mới. Không lưu JWT/token thô trong key Redis.

### 6.4. Cẩn thận Spring proxy/self-invocation

~~~java
@Service
public class ProductQueryService {

    public ProductCard fromAnotherMethod(String tenant, long id) {
        return findCard(tenant, id, "vi-VN"); // self-invocation
    }

    @Cacheable(cacheNames = "productCard")
    public ProductCard findCard(String tenant, long id, String locale) {
        // ...
    }
}
~~~

Trong Spring proxy mode thông dụng, `this.findCard(...)` **không đi qua cache proxy**, nên caching có thể bị bỏ qua. Cách đơn giản là tách cacheable query vào bean khác và gọi qua dependency injection. Object tạo thủ công bằng `new` cũng không được Spring advice xử lý.

Đồng thời, trên cache HIT, **method body không chạy**: đừng đặt authorization check **chỉ trong body** rồi cache value dùng chung. Xác thực và kiểm tra quyền phải diễn ra trên cả hit path, ví dụ ở controller/security layer và thiết kế key đúng scope.

### 6.5. condition, unless và negative cache

~~~java
@Cacheable(
    cacheManager = "redisCacheManager",
    cacheNames = "productCard",
    key = "#p0 + ':' + #p1 + ':' + #p2",
    condition = "#p1 > 0",
    unless = "#result == null"
)
public ProductCard findCard(
        String tenantId, long id, String locale) { ... }
~~~

- `condition` được xét trước khi method chạy để quyết định có sử dụng cache.
- `unless` được xét sau method trên MISS và có thể từ chối put result.
- `unless = "#result == null"` không tự tạo **negative caching**. Nếu không tìm thấy sản phẩm, request sau vẫn có thể query DB.
- Negative caching chỉ hợp lý khi có marker/TTL và scope đúng; **không cache timeout, 5xx hoặc FORBIDDEN như NOT_FOUND**.

## 7. Cache key vật lý, serialization và schema migration

### 7.1. Đừng nhầm cache name với Redis database index

`productCard` là một cache name logic trong Spring. Prefix `shop:cache:v3:productCard::` là một namespace của key Redis. Redis database index, Redis Cluster hash slot và namespace key là **những khái niệm khác nhau**.

Nếu hai ứng dụng cùng Redis nhưng key prefix khác nhau, chúng có thể độc lập về namespace, song vẫn chia sẻ **memory limit, CPU, eviction policy và failure domain**. Namespace không thay thế quota cứng hay phân tách instance.

### 7.2. Serialized bytes không phải Java object tham chiếu

Spring Redis Cache serialize `ProductCard` thành bytes để lưu ở Redis. Khi đọc, client deserialize lại DTO. Điều này khác Caffeine local, nơi value thường được giữ bằng Java reference:

- Value ở Redis không tự đổi chỉ vì caller sửa object sau GET.
- Serializable DTO phải có schema/serializer tương thích qua các JVM.
- Payload lớn tăng network bytes, codec CPU và API p99.
- Có thể có metadata type hoặc sự khác biệt giữa Jackson config của hai phiên bản app.
- DTO nên bất biến; tránh lưu entity ORM/proxy hoặc object graph cực rộng.

### 7.3. Thay version DTO mà không gây lỗi production

Ví dụ triển khai mới đổi cách biểu diễn `priceMinorUnits` hoặc thêm field bắt buộc. Nếu vẫn dùng cùng key/prefix và serializer mới không đọc được bytes cũ, request có thể lỗi deserialize khi cache HIT.

Một phương án:

~~~text
Old namespace: shop:cache:v2:productCard::...
New namespace: shop:cache:v3:productCard::...
~~~

- Mỗi phiên bản ứng dụng dùng đúng namespace/codec của mình.
- Trong rolling deploy, hai version có thể tồn tại song song với hit rate thấp hơn tạm thời.
- Để key cũ tự hết TTL hoặc dọn có kiểm soát, không quét `KEYS *` rồi clear toàn Redis.
- Nếu sự kiện update ảnh hưởng cả version cũ và mới khi rollout, thiết kế invalidation theo **các namespace còn đang phục vụ** hoặc cơ chế required revision đủ tin cậy.
- Prewarm nếu cần phải có rate/concurrency budget để không gây DB stampede.

### 7.4. Key name collision và key length

Hai method cache khác business semantics nhưng cùng `cacheNames="productCard"` và cùng key có thể dùng chung value sai. Tách cache name cho projection khác nhau và kiểm thử hai input có cùng ID nhưng khác tenant/locale/permission. Key quá dài cũng tốn Redis memory; tối ưu prefix có kiểm soát nhưng **không xóa chiều context bắt buộc để rút ngắn key**.

## 8. Invalidation sau DB commit: RedisCacheManager không tự theo dõi SQL

### 8.1. Một cache HIT có thể đã stale

~~~text
T0: Redis có Product 42 revision 10, TTL còn 100 giây
T1: Writer UPDATE DB và COMMIT revision 11
T2: JVM B Redis GET productCard -> HIT revision 10
~~~

Redis không tự nhận ra DB vừa thay đổi. Nếu result của method `findCard` phụ thuộc tên/giá/category đã đổi, writer phải **evict, update hoặc version hóa** các key tương ứng. Với cache danh sách, phải xét cả **nhóm cũ và nhóm mới** khi product chuyển category.

### 8.2. @CacheEvict dùng cùng key logic và CacheManager

~~~java
@CacheEvict(
    cacheManager = "redisCacheManager",
    cacheNames = "productCard",
    key = "#p0 + ':' + #p1 + ':' + #p2"
)
public void invalidateCard(
        String tenantId, long productId, String locale) {
    // Chỉ minh họa lệnh evict một entry.
}
~~~

`@CacheEvict` yêu cầu xóa key logic qua CacheManager. `beforeInvocation` mặc định `false`, nghĩa là evict sau khi interceptor thấy method thành công. Nhưng **method return không đồng nghĩa DB COMMIT**; thứ tự transaction advice/cache advice phải được xác minh.

Không tự tạo key vật lý và gọi Redis `DEL` khi đã có `Cache.evict(logicalKey)` cùng cấu hình prefix/serializer, trừ khi có lý do và đã test key thực.

### 8.3. Evict trước commit có thể hồi sinh bản cũ

~~~mermaid
sequenceDiagram
    participant W as Writer
    participant C as Redis Cache
    participant R as Reader
    participant DB as Database
    W->>DB: BEGIN; UPDATE chưa commit
    W->>C: EVICT key
    R->>C: GET -> MISS
    R->>DB: SELECT -> thấy rev10
    DB-->>R: Product rev10
    R->>C: SET rev10 TTL
    W->>DB: COMMIT rev11
    Note over C: Cache đang giữ rev10 sau commit
~~~

Evict sau successful commit thường là lựa chọn hợp lý cho cache-aside. Nhưng một reader đã nạp rev10 **trước** commit vẫn có thể put rev10 **sau** eviction: phần race đó cần giải quyết riêng.

### 8.4. transactionAware() — hỗ trợ thứ tự, không tạo ACID giữa DB và Redis

Với Spring-managed transaction, một số Spring Data Redis version hỗ trợ builder:

~~~java
RedisCacheManager manager =
    RedisCacheManager.builder(connectionFactory)
        .cacheDefaults(config)
        .transactionAware()
        .build();
~~~

Mục đích `transactionAware()` là đồng bộ một số thao tác Cache `put`, `evict` và `clear` theo Spring transaction, thường trì hoãn chúng tới **after-commit** khi có transaction phù hợp.

**Các giới hạn:**

- Không biến **DB + Redis** thành một distributed ACID transaction.
- Một số operation như `putIfAbsent`, `evictIfPresent` không được trì hoãn giống `put`/`evict` trong transaction-aware decorator.
- Callback sau commit vẫn có thể bị lỗi kết nối Redis; DB không tự rollback.
- JVM có thể crash **sau DB commit nhưng trước Redis write/evict**, làm mất side effect.
- Không tự bảo vệ loader cũ put sau invalidation hoặc Redis replica lag.
- Khi không có transaction Spring đang hoạt động, hành vi khác với trường hợp được defer.
- Phải kiểm tra API/semantics theo đúng Spring Framework và Spring Data Redis version.

Vì vậy đừng khẳng định chỉ cần đặt `@Transactional` + `@CacheEvict` cùng method là mọi thứ an toàn. Test commit, rollback, exception và thời điểm cache invalidation thực tế.

### 8.5. Tách writer và listener sau commit

~~~java
@Service
public class ProductCommandService {
    private final ProductRepository repository;
    private final ApplicationEventPublisher publisher;

    // Constructor lược bỏ.
    @Transactional
    public void rename(String tenant, long id, String newName) {
        ProductChanged event =
            repository.renameAndReturnChange(tenant, id, newName);

        publisher.publishEvent(event);
    }
}
~~~

~~~java
@Component
public class ProductCacheInvalidator {
    private final CacheManager redisCacheManager;

    // Constructor lược bỏ.
    @TransactionalEventListener(
        phase = TransactionPhase.AFTER_COMMIT
    )
    public void afterCommit(ProductChanged event) {
        Cache cache =
            redisCacheManager.getCache("productCard");

        if (cache == null)
            throw new IllegalStateException("Missing productCard cache");

        for (String locale : event.affectedLocales()) {
            String logicalKey = event.tenantId() + ":"
                + event.productId() + ":" + locale;
            cache.evict(logicalKey);
        }
    }
}
~~~

`ProductChanged`, `affectedLocales` và repository là thành phần do ứng dụng định nghĩa; phải mang đủ thông tin để invalidate đúng các projection. Nếu listener chạy ở JVM A, Redis L2 được evict dùng chung, nhưng mọi Caffeine L1 ở JVM B/C **không tự bị xóa**.

`@TransactionalEventListener(AFTER_COMMIT)` chạy sau commit **khi tiến trình vẫn sống và transaction phù hợp tồn tại**. Nó không bảo đảm event durable qua crash hoặc retry lâu dài.

### 8.6. Transactional outbox khi không được mất sự kiện invalidation

~~~text
DB transaction:
  UPDATE Product revision 11
  INSERT outbox(ProductChanged rev11, old/new dependencies)
  COMMIT cả product lẫn outbox

Outbox relay/CDC:
  đọc event đã commit
  publish tới kênh bền vững
  consumer invalidate Redis
  retry/idempotent khi Redis lỗi
  checkpoint + quan sát lag
~~~

Outbox giảm nguy cơ **mất event** sau DB commit nhưng không làm Redis và DB thành một transaction. Trong khi event còn chờ, cache có thể stale; read-after-write mạnh cần thêm revision guard/bypass hoặc nguồn có consistency phù hợp. Theo dõi **commit-to-invalidation lag**, retry backlog và stale-read SLO.

## 9. Stale-fill: evict sau commit vẫn không ngăn loader cũ

### 9.1. Hai JVM và một key Redis vẫn có race

~~~mermaid
sequenceDiagram
    participant R as Reader JVM A
    participant D as Database
    participant W as Writer JVM B
    participant C as Redis L2
    R->>C: GET Product42
    C-->>R: MISS
    R->>D: SELECT -> rev10
    Note over R: Pause trước cache put
    W->>D: UPDATE COMMIT rev11
    W->>C: EVICT Product42
    R->>C: PUT rev10
    Note over C: Rev10 bị ghi lại sau evict
~~~

`RedisCacheManager` không tự so sánh revision nghiệp vụ để chặn việc put bản cũ. Phải thêm logic nếu freshness contract không cho phép race này.

### 9.2. Các biện pháp cần cân nhắc

| Cách | Điều giải quyết | Giới hạn |
| --- | --- | --- |
| Revision-aware key | Rev10 và rev11 nằm key khác | Reader phải biết revision mới |
| Atomic guarded put | Chỉ put nếu cache generation chưa đổi | Check và SET phải atomic tại Redis |
| Minimum required revision | Không nhận `loadedRevision < requiredRevision` | Watermark phải tin cậy |
| Consistent source read | Không load từ DB replica còn lag | Có thể tăng source latency |
| Short bounded TTL | Giảm độ dài một số cửa sổ stale | Không chặn put muộn |
| Bypass cache | Nguồn authoritative cho quyết định quan trọng | Tốn DB/service QPS |

Không chỉ làm `GET generation` rồi `SET value` riêng lẻ, vì có thể có writer ở giữa. Redis Lua/atomic operation cần thiết kế đúng; trong Redis Cluster các key của script/multi-key operation thường phải chung hash slot.

### 9.3. Guard ở cache put không tự đảm bảo response đúng

Loader có thể lấy rev10, guarded put bị từ chối nhưng API vẫn trả rev10 cho người dùng. Nếu dữ liệu là giá chốt thanh toán hoặc quyền đã bị thu hồi, phải **revalidate/retry từ nguồn đủ mới** trước khi trả hoặc fail theo policy; nếu projection cho phép stale vài giây thì phải công bố giới hạn đó.

### 9.4. Replica lag tạo stale-fill ngay cả với loader mới

Một loader bắt đầu sau invalidation nhưng đọc DB replica chưa bắt kịp rev11 vẫn có thể lấy rev10. Không chỉ kiểm tra generation ban đầu; so loaded revision với required revision hoặc chọn nguồn đọc có consistency tương ứng.

## 10. Cache stampede khi nhiều JVM cùng Redis MISS

### 10.1. Cùng một Redis key vẫn có thể có nhiều loader

~~~mermaid
sequenceDiagram
    participant A as JVM A
    participant B as JVM B
    participant C as Redis
    participant D as Database
    A->>C: GET hot-key
    B->>C: GET hot-key
    C-->>A: MISS
    C-->>B: MISS
    A->>D: SELECT hot-key
    B->>D: SELECT hot-key
    D-->>A: ProductCard
    D-->>B: ProductCard
    A->>C: PUT ProductCard
    B->>C: PUT ProductCard
~~~

Khi hot key hết TTL, bị eviction hoặc bị writer invalidated, nhiều JVM đồng thời MISS và query DB. Đây là **cache stampede**: DB QPS, object allocations và API p99 có thể tăng mạnh dù cache hit rate theo giờ đẹp.

### 10.2. @Cacheable(sync=true) không mặc định khóa toàn cụm

~~~java
@Cacheable(
    cacheManager = "redisCacheManager",
    cacheNames = "productCard",
    key = "#p0 + ':' + #p1 + ':' + #p2",
    sync = true
)
public ProductCard findCard(
        String tenantId, long id, String locale) {
    return repository.loadCard(tenantId, id, locale);
}
~~~

`sync=true` yêu cầu provider phối hợp việc tính value cho cùng key. **Không suy rằng annotation tạo distributed lock đáng tin cậy giữa nhiều JVM.** Phạm vi đồng bộ phụ thuộc Spring Cache adapter, RedisCacheWriter và cấu hình; phải thử bằng ít nhất **hai JVM/process độc lập**.

Thông thường `sync=true` yêu cầu một cache, không dùng cùng `unless` và chịu các ràng buộc kết hợp cache operation khác. Một loader chậm có thể giữ nhiều request chờ: phải có deadline và bounded source load.

### 10.3. Chọn cơ chế theo nguyên nhân

| Cơ chế | Giúp gì | Giới hạn |
| --- | --- | --- |
| Single-flight local | Gộp thread cùng JVM và key | Không bao phủ JVM khác |
| Distributed load coordination | Giảm loader toàn cụm | Lease/owner/fencing cần chặt, không tự ngăn stale-fill |
| TTL jitter | Rải expiry của **nhiều key** | Không giải quyết stampede của một hot key |
| Early refresh | Giảm cold miss key hot | Cần giới hạn refresh/source QPS |
| Bounded DB fallback | Tránh flood khi Redis timeout | Có thể phải reject/fail fast |
| Generation/revision guard | Ngăn cache put snapshot cũ | Response vẫn có thể stale nếu không revalidate |

Nếu 1.000 **key khác nhau** cùng MISS, single-flight theo từng key không giúp giảm tổng số loader. Hạn chế preload candidate, in-flight source queries, retry và queue. Không đặt TTL quá dài chỉ để tăng hit rate nếu freshness không cho phép.

## 11. Phân biệt MISS và Redis ERROR trong ứng dụng Spring

### 11.1. Bốn kết quả đọc khác nhau

| Kết quả | Ý nghĩa | Hành vi |
| --- | --- | --- |
| Redis HIT hợp lệ | Có DTO tại key và đủ mới theo policy | Trả DTO |
| Redis MISS | Key chưa có, expired, evicted hoặc invalidated | Nạp nguồn trong budget |
| Redis GET ERROR/TIMEOUT | Không nhận phản hồi tin cậy | Bounded fallback hoặc fail theo policy |
| Payload INVALID/STALE | Deserialize lỗi hoặc revision không đủ | Không trả value sai, báo metric và refresh |

**Một timeout không phải MISS.** Nếu mọi Redis GET timeout đều tạo query DB không giới hạn, outage Redis có thể kéo sập DB.

### 11.2. Redis SET OOM có thể xảy ra sau một DB load thành công

~~~text
Redis GET -> MISS
Database SELECT -> ProductCard rev11
Redis SET -> OOM (cache put thất bại)
~~~

Khi Redis chỉ là **cache tăng tốc đọc**, ứng dụng có thể chọn trả value đúng của DB, ghi nhận cache write failure và hạn chế các lần load tiếp theo. Tuy nhiên với Redis chứa lock/idempotency/queue bắt buộc, không được bỏ qua lỗi ghi rồi báo nghiệp vụ thành công.

`maxmemory-policy` như `noeviction` hoặc policy không có ứng viên có thể khiến Redis từ chối ghi. `maxmemory` không phải container RSS hard limit; process còn có buffers, fragmentation và overhead riêng.

### 11.3. CacheErrorHandler cần chính sách rõ

Spring Cache hỗ trợ `CacheErrorHandler` để quyết định xử lý exception ở GET/PUT/EVICT/CLEAR. Khi muốn bypass Redis cho read-only cache:

- Bảo đảm source fallback có concurrency/rate limit và deadline.
- Ghi Redis GET error riêng, không đếm là cache miss bình thường.
- Không catch/nuốt mọi `RuntimeException` vì có thể che lỗi logic và authorization.
- Khi cache PUT thất bại, xác định việc trả value nguồn có hợp đồng cho phép hay không.
- **Không âm thầm nuốt EVICT error sau DB commit**: Redis có thể tiếp tục phục vụ bản stale trên mọi JVM.
- Test timeout, OOM, serialization failure và Redis failover trên đúng client/version.

Lỗi cache provider có thể propagate ra API nếu không được xử lý rõ; không suy rằng `@Cacheable` mặc định tự retry hoặc bỏ qua mọi lỗi.

### 11.4. Freshness chi phối fallback

~~~text
Nội dung mô tả có thể stale tối đa 30 giây:
    Redis lỗi -> đọc nguồn trong budget
    Stale-if-error chỉ khi loại dữ liệu cho phép

Quyền truy cập đã thu hồi hoặc giá chốt giao dịch:
    Redis lỗi -> nguồn authoritative hoặc fail closed
    Không lấy cache stale làm nguồn quyết định duy nhất
~~~

Chọn error policy theo vai trò Redis và loại value, không dùng một error handler “bỏ qua mọi lỗi” cho toàn ứng dụng.

## 12. Kết nối Redis trong môi trường nhiều instance và Redis Cluster

### 12.1. RedisConnectionFactory không thay thế cấu hình topology

`RedisCacheManager` sử dụng `RedisConnectionFactory` để thực hiện lệnh Redis qua client. Spring Boot thường tích hợp Lettuce qua starter, nhưng kết nối tới **standalone**, **Sentinel** và **Redis Cluster** cần được cấu hình đúng.

| Deployment | Đặc điểm | Cần kiểm tra |
| --- | --- | --- |
| Standalone | Một Redis node | Endpoint, timeout, khả năng lỗi đơn điểm |
| Primary/replica | Replica theo primary, thường replication bất đồng bộ | Replica lag, failover, khả năng mất cache write |
| Sentinel | Giám sát/failover của primary và replica | Client hỗ trợ discovery và reconnect |
| Redis Cluster | Shard key theo hash slot | Client cluster-aware, MOVED/ASK, memory từng shard |

Trong Cluster, tất cả JVM có thể truy cập **một namespace logic**, nhưng các key được phân bố trên nhiều node. Một node có thể eviction/OOM trong khi node khác còn RAM; đo Redis memory và error theo shard chứ không chỉ tổng toàn cụm.

### 12.2. Redis replica lag và failover ảnh hưởng dữ liệu cache

Replication thường bất đồng bộ. Một cache put/evict trên primary có thể chưa tới replica trước failover. Một ứng dụng đọc replica chậm có thể nhận value cũ hoặc missing. Với cache có thể tái tạo, mất entry đôi khi chấp nhận được như MISS; **stale value hồi sinh** sau failover có thể nguy hiểm hơn.

Không coi Redis persistence/replication là transaction đồng thời với nguồn DB. Đối với dữ liệu freshness chặt, cần revision/version guard và nguồn đọc đủ mới.

### 12.3. Hash slot và thao tác nguyên tử nhiều key

Redis Cluster yêu cầu nhiều multi-key operations/script chỉ thao tác với key cùng hash slot. Khi cần guarded put với value và generation:

~~~text
product:{t17:42}:generation
product:{t17:42}:value
~~~

Hash tag `{t17:42}` giúp hai key thuộc một slot. Tuy nhiên, nhét mọi key của tenant lớn vào cùng hash tag có thể tạo **hot slot**. Chỉ co-locate khi cần atomic multi-key operation, và kiểm thử load distribution.

### 12.4. Network latency: Redis GET không phải Caffeine local HIT

~~~text
T_redis_client_get =
    queue wait / connection acquisition
  + encode key/command
  + network RTT
  + Redis queue/command execution
  + deserialize payload
~~~

Redis server `SLOWLOG` không đo client connection wait, TLS/proxy và network RTT. Tùy Lettuce configuration, Redis connection có thể được multiplex; **không mặc định mọi GET đều mượn một physical connection riêng**. Dùng client-side timers/traces, Redis INFO và network metrics để tìm bottleneck.

### 12.5. N GET trong một request có thể tạo N round trips

Nếu endpoint gọi 50 method `@Cacheable` để lấy 50 sản phẩm, nó có thể tạo nhiều Redis lookups, không tự chuyển thành `MGET`. Một cache gateway chuyên dụng có thể batch/pipeline những key đã biết:

~~~text
1. Sinh logical keys đúng tenant/locale.
2. Dùng MGET/pipeline hợp lệ với Cluster.
3. Xác định các MISS và đọc nguồn dạng batch có giới hạn.
4. Guarded put theo revision/generation.
5. Trả response theo thứ tự và authorization.
~~~

`MGET` có giới hạn slot trên Redis Cluster; pipelining không tự biến nhiều lệnh thành một transaction nguyên tử. Batch lớn có thể làm tăng payload, codec CPU, Redis queue và p99. Benchmark theo request thật trước khi thay đường `@Cacheable`.

## 13. Nếu thêm Caffeine L1, phải thiết kế coherence riêng

### 13.1. RedisCacheManager dùng chung khác với near-cache hai tầng

~~~text
Chỉ Redis:
  Controller -> Spring Cache proxy -> RedisCacheManager -> Redis

Hai tầng mong muốn:
  Controller -> Cache adapter -> Caffeine L1
                         |MISS
                         v
                      Redis L2
                         |MISS
                         v
                      Database
~~~

Hai mô hình không tự tương đương. Khai báo `CaffeineCacheManager` và `RedisCacheManager`, rồi dùng `CompositeCacheManager`, chủ yếu giúp tìm cache theo thứ tự manager; nó **không tự tạo read-through L1→L2, populate hoặc invalidation fan-out**.

### 13.2. Vì sao L1 stale dù L2 đã evict?

~~~text
JVM A L1: Product42 rev10
JVM B L1: Product42 rev10
Redis L2: Product42 rev10

Writer A: DB COMMIT rev11; DEL Redis key
JVM B:    L1 HIT rev10, không hỏi Redis
~~~

Nếu B không nhận sự kiện xóa L1, B có thể trả bản cũ nhiều lần. Dùng event invalidation hoặc TTL L1 đủ ngắn và revision/coherence gate tùy yêu cầu freshness. Redis Pub/Sub thông báo nhanh cho subscriber online nhưng **không replay thông báo trong lúc offline**; reconnect cần clear/replay/check revision nếu bỏ lỡ event là không chấp nhận.

### 13.3. Hai tầng giúp giảm RTT nhưng nhân RAM

Nếu mỗi JVM giữ 100 MiB hot data trong Caffeine, 20 JVM có thể giữ khoảng 2 GiB local RAM chưa tính metadata/GC, trong khi Redis L2 có bản serialized riêng.

L1 có thể tiết kiệm hàng nghìn Redis GET/giây, nhưng phải đo:

- Caffeine hit rate và heap retained/live set, GC time.
- Redis GET QPS/RTT còn lại.
- Cost của invalidation, refresh và propagation.
- Stale-read rate và missed event.
- Redis key/value memory, network bytes và số JVM replicas.

Không tối đa L1 hit rate bằng cách bỏ invalidation. Nếu consistency quan trọng hơn network RTT, bỏ L1 cho một số cache name có thể là phương án đúng.

### 13.4. Xóa theo nhóm hoặc clear toàn cache cần đặc biệt cẩn trọng

`@CacheEvict(allEntries=true)` hay `Cache.clear()` trên một Redis-backed cache có thể ảnh hưởng nhiều key. Tùy Spring Data Redis version/cache writer configuration, việc clear có thể dùng cơ chế quét/lấy danh sách key để xóa; một số chiến lược có thể tốn nhiều thời gian hoặc tăng tải Redis trên keyspace lớn.

Không mặc định `clear()` là thao tác rẻ hoặc nguyên tử. Với namespace lớn, cân nhắc:

- Invalidation **đúng key/nhóm phụ thuộc** thay vì clear toàn bộ.
- **Generation-based namespace** nếu đổi thế hệ dữ liệu phù hợp.
- Nếu thực sự cần bulk clear, kiểm tra RedisCacheWriter batching/SCAN strategy, client Cluster support và giới hạn batch theo version.
- Hạn chế source rewarming, đừng tạo burst DB queries.
- Đo latency Redis, `evicted_keys`, source QPS và size sau thao tác.

Không dùng `KEYS *` để “dọn nhanh” Redis production có nhiều key hoặc nhiều ứng dụng chia sẻ; nó có thể tạo chi phí lớn và xóa nhầm dữ liệu.

### 13.5. Key và value phải có đúng mức bảo mật

- Redis kết nối qua private network; ACL/TLS theo tổ chức.
- Cache key không chứa token, password, email hoặc PII thô không cần thiết.
- Authorization được thực thi trên cả cache HIT và MISS.
- Prefix namespace không thay thế Redis ACL/memory isolation.
- Redis cache giá theo tenant không được chia sẻ sang tenant khác vì một key thiếu scope.
- Redis session/idempotency/lock không được để chung với cache `allkeys-lru` nếu không chấp nhận chúng bị evict.

Khi Redis chỉ là performance cache, nên ưu tiên cho phép mất entry mà vẫn có đường nguồn an toàn. Với state nghiệp vụ bắt buộc, dùng thiết kế/role riêng và không áp dụng chính sách lỗi “ignore Redis” từ cache-aside.

## 14. Quan sát RedisCacheManager và đo hiệu quả vận hành

### 14.1. Hit rate không đủ để quyết định cache đã tốt

Giả sử một endpoint nhận 2.000 GET request/giây, trước cache một request gọi DB một lần. Sau Redis cache, ứng dụng đo 90% hit:

~~~text
GET API                     = 2.000 request/s
Cache HIT                   = 2.000 × 90% = 1.800/s
Cache MISS                  = 2.000 × 10% = 200/s

Nếu mỗi MISS gọi DB đúng một lần và không có retry:
    DB QPS đọc dự kiến ≈ 200/s
    DB reads tránh được ≈ 1.800/s
~~~

Đây là **ví dụ giả định**, không phải benchmark. Nếu một MISS tạo nhiều SQL, có stampede/retry hoặc source batch, DB QPS thực có thể khác. Đồng thời Redis GET thêm network RTT, serializer CPU, memory cost và lỗi kết nối. Đo **API p95/p99, DB QPS, Redis QPS và freshness** trước khi kết luận cải thiện.

### 14.2. Metric theo đúng tầng

| Tầng | Chỉ số | Câu hỏi |
| --- | --- | --- |
| HTTP API | Request p50/p95/p99, timeout, error rate | User có thấy nhanh hơn không? |
| Spring Cache | Get HIT/MISS/ERROR theo cache name | Cache nào đang có ích? |
| Redis client | GET/SET/EVICT duration, connection wait, retry | RTT/pool/codec tốn bao nhiêu? |
| Redis server | CPU, used_memory, used_memory_rss, maxmemory | RAM và server headroom còn đủ không? |
| Redis keyspace | keyspace_hits, keyspace_misses, expired_keys, evicted_keys | Redis đang expire hay evict nhiều? |
| Source DB | Query QPS, p99, pool wait | Cache có giảm tải nguồn? |
| Correctness | Invalidation lag, stale-read violations, revision mismatch | Cache có đủ mới và đúng scope? |
| Stampede | Concurrent loaders, duplicate source loads | Có làm DB quá tải khi MISS burst? |
| Application JVM | Heap, allocation, GC pause khi có L1 | L1 có đáng chi phí RAM? |

Redis `INFO stats` trả hit/miss ở **cấp Redis instance**, không tương ứng hoàn toàn với số HIT/MISS của một `@Cacheable`, nhất là khi Redis nhiều ứng dụng. Với Redis CacheManager, thống kê được bật theo API/version có thể là số liệu **cục bộ trên instance ứng dụng**, không tự là số liệu cluster-wide; phải kiểm tra phạm vi thống kê trước khi gộp.

Không dùng productId, tenant ID tùy ý, raw cache key hoặc eventId làm **label metrics**: cardinality lớn và có thể lộ thông tin. Dùng cache name, operation, outcome, route template và environment labels có cardinality hữu hạn.

### 14.3. Lệnh Redis hỗ trợ chẩn đoán

~~~redis
INFO stats
INFO memory
INFO clients
INFO commandstats
SLOWLOG GET 10
TTL shop:cache:v3:productCard::t17:42:vi-VN
MEMORY USAGE shop:cache:v3:productCard::t17:42:vi-VN
~~~

`TTL` cho thời gian còn lại; `-1` nghĩa key có mặt nhưng không đặt expiration, `-2` nghĩa key không tồn tại. Redis `expired_keys` tăng khi key được xử lý hết hạn; `evicted_keys` tăng khi Redis loại key do memory policy. `DEL` do ứng dụng không mặc định tăng hai bộ đếm này.

`MEMORY USAGE` ước lượng byte cho **một key** trong Redis, hữu ích khi điều tra value lớn; đừng chạy với mọi request. `SLOWLOG` chủ yếu đo Redis server command execution, không bao gồm network RTT và chờ connection phía JVM. Không bật `MONITOR` hoặc chạy `KEYS *` tùy tiện trên Redis production có tải cao.

### 14.4. Đo latency từ proxy/gateway, không chỉ method body

Khi `@Cacheable` HIT, thân method có thể không chạy. Vì vậy một `Timer` đặt **chỉ bên trong method body** đo chủ yếu đường MISS/source load, không đo đúng thời gian cache HIT.

Đo từ ngoài Spring proxy hoặc cache adapter, kết hợp HTTP histogram và Redis client metrics. Ví dụ với Prometheus classic histogram nếu ứng dụng thực sự xuất metric `http_server_requests_seconds_bucket`:

~~~promql
histogram_quantile(
  0.99,
  sum by (le, uri) (
    rate(http_server_requests_seconds_bucket[5m])
  )
)
~~~

Tên metric, labels và kiểu histogram tùy Micrometer/Prometheus version và cấu hình; cần xác minh trên Actuator/exporter. Không lấy trung bình p99 từng JVM rồi gọi đó là p99 toàn cụm: phải gộp raw observations hoặc compatible histogram trước khi tính percentile.

### 14.5. Memory pressure có thể gây hai dạng hậu quả

| Hậu quả | Redis response | Dấu hiệu |
| --- | --- | --- |
| Key bị eviction | GET sau đó MISS | `evicted_keys/s` tăng |
| Redis không nhận write | SET lỗi OOM | Error replies/failed cache puts |
| Key hết TTL | GET MISS | `expired_keys/s` tăng |
| Redis process bị OOMKilled | Timeout/reconnect/restart | Container/host OOM event |
| Key bị writer DEL | GET MISS | Invalidation event/logs, không nhất thiết tăng expired/evicted |

Không tăng TTL để sửa eviction churn mà không xem working set; TTL dài có thể **giữ key lạnh lâu hơn**, làm eviction hot key nặng thêm. Đặt `maxmemory` với headroom so với RSS/container limit, vì buffers/fragmentation không giống Redis cache key usage.

### 14.6. Latency SLO và freshness SLO phải đi cùng nhau

Một hợp đồng minh họa:

~~~text
Latency SLO:
    >= 99% GET /products/{id}/card
    hoàn tất thành công trong <= 150 ms trên 30 ngày.

Freshness SLO:
    Chậm nhất 30 giây sau DB commit thay đổi ProductCard,
    những đọc thuộc phạm vi đo không dùng revision cũ vượt bound.

Security invariant:
    Không trả giá trị thuộc tenant/permission khác.
~~~

Các ngưỡng là ví dụ học tập, không phải mặc định. Với dữ liệu tài chính hoặc quyền bị thu hồi, yêu cầu có thể mạnh hơn nhiều. Cần báo cáo timeout/5xx và sample count cùng percentile; không loại request thất bại để làm latency nhìn đẹp.

### 14.7. Cảnh báo theo tác động thực

- API vượt latency SLO/error budget, timeout rate tăng.
- Redis connection error/GET timeout hoặc SET failure.
- `evicted_keys/s` tăng cùng cache MISS và DB QPS.
- `expired_keys/s` spike khi nhiều key cùng TTL boundary.
- Outbox backlog hoặc commit→invalidation lag tăng.
- Redis shard memory gần ngưỡng, replica lag hoặc failover.
- Caffeine L1 missed invalidation và stale reads vượt policy.

Tối ưu RedisCacheManager là **giảm chi phí nguồn và tail latency trong ngân sách correctness**, không chỉ giảm một chỉ số Redis server.

## 15. Kiểm thử tích hợp RedisCacheManager: một JVM chưa đủ

### 15.1. Cần Redis thật cho những hành vi quan trọng

Unit test có mock CacheManager có thể chứng minh service được gọi đúng cách, nhưng **không** xác minh Redis key prefix, serializer, TTL, maxmemory, lỗi kết nối, Redis Cluster hoặc việc chia sẻ giữa hai JVM.

Với bài học này, có ba lớp kiểm thử:

| Lớp test | Mục tiêu | Không chứng minh |
| --- | --- | --- |
| Unit test service/repository | Logic nghiệp vụ, key contract, invalidation decisions | Redis TTL/codec/network |
| Spring integration test có Redis thật | Proxy + RedisCacheManager + serializer + TTL | Chia sẻ giữa hai process nếu chỉ một context |
| Multi-instance/fault test | Hai JVM, concurrent miss, failover, event loss, DB commit | Performance production nếu workload nhỏ |

Không thay thế Redis bằng một fake Map rồi tuyên bố đã xác minh shared cache từ xa.

### 15.2. Testcontainers với Redis riêng biệt

Có thể dùng Testcontainers hoặc Redis test service được khởi tạo riêng. Ví dụ Gradle:

~~~groovy
dependencies {
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.testcontainers:junit-jupiter'
}
~~~

Một skeleton test cấu hình Redis endpoint động:

~~~java
@Testcontainers
@SpringBootTest
class RedisCacheIntegrationTest {

    @Container
    static final GenericContainer<?> REDIS =
        new GenericContainer<>(
            DockerImageName.parse("redis:7.2-alpine"))
            .withExposedPorts(6379);

    @DynamicPropertySource
    static void redisProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.data.redis.host", REDIS::getHost);
        registry.add(
            "spring.data.redis.port",
            () -> REDIS.getMappedPort(6379));
    }

    @Autowired ProductQueryService query;
    @Autowired CacheManager redisCacheManager;
    @Autowired CountingProductRepository repository;

    @BeforeEach
    void isolateCache() {
        Cache cache = redisCacheManager.getCache("productCard");
        if (cache == null) throw new AssertionError("Missing cache");
        cache.clear(); // Chỉ Redis cô lập của test.
        repository.resetReads();
    }

    @Test
    void sameKeyUsesCachedResult() {
        ProductCard first =
            query.findCard("t17", 42L, "vi-VN");
        ProductCard second =
            query.findCard("t17", 42L, "vi-VN");

        assertEquals(first, second);
        assertEquals(1, repository.readCount());
    }
}
~~~

**Đây là khung mẫu**, cần imports, Testcontainers runtime/Docker, implementation `CountingProductRepository`, Spring bean test configuration và isolation. Image tag ở đây là **version cố định minh họa cho test**; pin/upgrade theo tiêu chuẩn tổ chức và kiểm chứng compatibility, không suy đó là Redis version mới nhất. Không chạy `cache.clear()` với một namespace chung production để reset integration test.

Một test gọi service bằng `new ProductQueryService(...)` bỏ qua Spring proxy, nên không phải phép thử đúng cho `@Cacheable`. Tương tự self-invocation trong cùng bean có thể bỏ qua caching trong proxy mode.

### 15.3. Test key, tenant isolation, TTL và serializer

Đối với `findCard("t17",42,"vi-VN")`:

1. Gọi lần đầu, kiểm chứng repository đọc một lần và result đúng.
2. Gọi lại cùng key trước TTL, kiểm chứng repository không tăng.
3. Gọi `t18:42:vi-VN`: không dùng value của `t17`.
4. Gọi `t17:42:en-US`: tạo entry khác nếu tên hiển thị khác.
5. Kiểm tra key vật lý trong **Redis test** có prefix `shop:cache:v3:productCard::`.
6. Kiểm tra `TTL` nằm trong khoảng cấu hình và không phải `-1`.
7. Sau expiry, xác minh request nạp lại nhưng không phụ thuộc timing ngủ không ổn định; dùng chờ có timeout và kiểm tra lặp trong test.
8. Kiểm thử serializer round-trip của cả `ProductCard` và `CategoryProductIds`.
9. Đưa một entry schema cũ/bị hỏng vào Redis test; verify code xử lý decode failure theo policy thay vì trả sai DTO.

Test phải được cách ly vì cache entry là **shared state**. Tránh chạy song song nhiều test cùng prefix/key rồi kết luận sai do test khác evict. Có thể dùng prefix riêng mỗi test suite hoặc Redis container riêng.

### 15.4. Test hai Spring Boot instance dùng chung Redis

Một phép thử thực sự:

~~~text
Khởi động JVM A và JVM B:
  cùng Redis endpoint
  cùng cache prefix/version
  cùng serializer/DTO contract
  cùng cache name "productCard"
  mỗi instance có repository counter riêng

1. JVM A: findCard(t17,42,vi-VN)
   -> MISS, load source, populate Redis

2. JVM B: findCard(t17,42,vi-VN)
   -> HIT Redis, repository counter B không tăng

3. JVM A: DB COMMIT update rev11 + invalidate Redis
   -> key bị evict theo contract

4. JVM B: findCard(t17,42,vi-VN)
   -> MISS hoặc version validation, load rev11

5. Kiểm tra callback và metrics,
   đồng thời không có stale vượt SLO.
~~~

Một `@SpringBootTest` chạy hai threads trong **một context** không phải phép thử đầy đủ về sharing qua process boundary. Dùng hai Spring contexts thật với connection độc lập, hoặc hai process/container nếu muốn kiểm tra rollout, mạng và failover.

### 15.5. Test transaction commit và rollback thật

Một test Spring có `@Transactional` trên **test method** thường rollback sau test; listener `@TransactionalEventListener(AFTER_COMMIT)` có thể không chạy. Hãy dùng `TransactionTemplate` hoặc một API writer có transaction commit thật:

~~~java
transactionTemplate.executeWithoutResult(status -> {
    commandService.rename("t17", 42L, "Tên mới");
});

// Sau khi transaction đã commit:
// assert Redis cache entry đã invalidate theo policy.
~~~

Đây là mẫu ý tưởng: trong code thật phải xác nhận transaction manager và việc service tham gia transaction. Nếu listener asynchronous/outbox-based, cần chờ event với timeout và quan sát event lag, không assert tức thì rằng mọi subscriber đã chạy.

Kịch bản cần có:

- **Commit success** → invalidate/update đúng entry và nhóm liên quan.
- **Rollback** → không công bố bản chưa commit, tránh evict không cần thiết.
- **Crash sau commit trước Redis DEL** → event có thể mất nếu chỉ in-process; outbox/retry hoặc guard phải bảo vệ theo yêu cầu.
- **Event duplicate/out-of-order** → invalidation phải idempotent và không để bản cũ ghi đè bản mới.

### 15.6. Test stale-fill có điều khiển thứ tự

Dùng latch/barrier thay vì `Thread.sleep` ngẫu nhiên:

~~~java
CountDownLatch loadedOld = new CountDownLatch(1);
CountDownLatch resumePut = new CountDownLatch(1);

// Trong loader test:
long generation =
    cacheCoordinator.currentGeneration("t17", 42L);

ProductCard old =
    repository.loadFromPrimary("t17", 42L, "vi-VN");

loadedOld.countDown();

if (!resumePut.await(5, TimeUnit.SECONDS))
    throw new AssertionError("Loader did not resume");

boolean accepted =
    cacheCoordinator.putIfGenerationMatches(
        "t17", 42L, generation, old);
~~~

Thread điều phối đợi `loadedOld`, cho writer COMMIT rev11 và tăng generation/invalidate, rồi mở `resumePut`. Kỳ vọng `accepted == false` và API tiếp theo không đọc entry rev10 ngoài mức stale được phép.

`cacheCoordinator` là abstraction **do ứng dụng tự xây**, không phải API có sẵn của RedisCacheManager. Thao tác kiểm tra generation + put phải atomic ở tầng cache dùng chung và đúng hash slot khi Redis Cluster yêu cầu. Không chỉ kiểm tra cache không ghi rev10; cũng phải bảo vệ response của loader nếu nghiệp vụ không cho trả stale.

### 15.7. Fault injection chỉ trên Redis dành cho test

| Sự cố | Cách mô phỏng | Kỳ vọng |
| --- | --- | --- |
| Redis GET timeout | Ngắt mạng/test proxy | Error policy đúng, fallback bounded |
| Redis SET OOM | Redis test `noeviction` + memory pressure | Ghi nhận cache write failure, không báo put success giả |
| Redis key eviction | Redis test `maxmemory`/allkeys policy | Miss xử lý an toàn, DB không bị flood |
| Redis restart/failover | Restart Redis test / thay primary | Client reconnect, timeout/retry có budget |
| Key TTL hết đồng loạt | Preload nhiều key cùng TTL | Source limiter và jitter/refresh kiểm soát spike |
| Nhiều JVM MISS cùng hot key | Barrier nhiều process | Duplicate loader QPS trong budget |
| L1 subscriber offline | Ngắt kênh invalidation | Reconnect/clear/revision bảo vệ freshness |
| DB replica lag | Stub replica snapshot rev cũ | Không populate revision thấp hơn required |
| Giá trị sai schema | Ghi bytes không tương thích trong Redis test | Không trả DTO sai hoặc nuốt lỗi vô hạn |
| Cache clear rộng | Xóa nhiều key trên Redis test | Có bounded rewarm, API không sập |

Không thay đổi `CONFIG SET maxmemory`, `FLUSHALL` hoặc fault injection trên Redis production/shared chỉ để hoàn thành bài kiểm thử. Đánh giá riêng **độ trễ đuôi và số lỗi**, không chỉ số lần repository được gọi.

## 16. Bài thực hành tổng hợp và checklist triển khai

### 16.1. Bối cảnh

Xây một ứng dụng Spring Boot có hai JVM cùng kết nối một Redis và database nguồn:

~~~text
Product(id, tenantId, name, categoryId, revision)
GET   /products/{id}/card?locale=vi-VN
GET   /categories/{id}/product-ids?sort=newest
PATCH /products/{id}/name
PATCH /products/{id}/category
~~~

Hai cache:

| Cache name | Value type | Key logic | TTL minh họa |
| --- | --- | --- | --- |
| `productCard` | `ProductCard` | tenantId:productId:locale | 2 phút |
| `categoryIds` | `CategoryProductIds` | tenantId:categoryId:sort | 30 giây |

DB là nguồn chính thức; Redis là performance cache, có thể mất entry mà không mất dữ liệu nghiệp vụ. TTL chỉ là ví dụ: giới hạn thực dựa trên freshness SLO. Khi product chuyển category, phải invalidate **cả nhóm cũ và nhóm mới**, không chỉ product detail.

### 16.2. Nhiệm vụ thực hành

1. **Tạo project:** thêm Spring Cache, Spring Data Redis, Actuator và cấu hình Redis endpoint/credentials bằng environment, không commit secret.
2. **Bean RedisCacheManager:** tạo `productCard` và `categoryIds` với prefix `shop:cache:v3:`, TTL riêng và typed serializer tương thích.
3. **Method read:** dùng `@Cacheable` cho hai method, cache key gồm đúng context tenant, ID, locale/sort.
4. **Spring proxy:** test gọi qua Spring bean, đối chiếu self-invocation và giải thích tại sao method body có thể không chạy ở HIT.
5. **Chia sẻ cache:** JVM A MISS→populate, JVM B HIT Redis mà không query DB.
6. **Tách dữ liệu:** tenant A/B trùng ID và locale khác phải cho key/value đúng phạm vi; authorization vẫn được kiểm tra.
7. **Expiration:** kiểm Redis key prefix và TTL thật; test đọc sau expiration và giới hạn source load.
8. **Writer:** COMMIT DB rồi invalidate product detail và category list liên quan; rollback không công bố dữ liệu mới.
9. **Durability:** mô phỏng crash sau commit trước evict; cân nhắc outbox/retry/revision validation nếu cần không mất event.
10. **Concurrency:** 100 request cùng hot key, rồi 100 key khác nhau; đo duplicate DB loads, `sync=true` và source limiter.
11. **Stale-fill:** ép loader rev10 put muộn sau writer commit rev11; atomic guard phải từ chối snapshot cũ.
12. **Failure:** Redis GET timeout, SET OOM, restart/failover, replica lag; xử lý theo policy của dữ liệu.
13. **Monitoring:** đo cache HIT/MISS/ERROR theo cache name, Redis client latency, DB QPS, API p99, outbox lag và stale-read violations.
14. **Chi phí:** so không cache, Redis và Redis+Caffeine L1 nếu có; nêu RAM, network RTT, DB load và coherence trade-off.
15. **Báo cáo:** ghi rõ cache topology, serializer, TTL, namespace, key contract, lỗi chưa xử lý và kết quả kiểm thử.

### 16.3. Bảng báo cáo hiệu quả

| Metric | Không cache | RedisCacheManager | Redis + Caffeine L1 (nếu có) |
| --- | --- | --- | --- |
| Offered/completed requests/s | Đo | Đo | Đo |
| API p50/p95/p99 | Đo | Đo | Đo |
| Request errors/timeouts | Đo | Đo | Đo |
| DB reads QPS/query p99 | Đo | Đo | Đo |
| Cache hit/miss/error theo tier | Không áp dụng | Đo | Đo |
| Redis GET/SET latency & QPS | Không áp dụng | Đo | Đo |
| Redis memory/RSS/eviction | Không áp dụng | Đo | Đo |
| JVM heap/GC nếu có L1 | Không áp dụng | Đo JVM | Đo |
| Commit→invalidation lag | Không áp dụng | Đo | Đo |
| Stale reads vượt SLO | Đo | Đo | Đo |
| RAM/network cost ước lượng | Đo | Đo | Đo |

Các ô “Đo” cố ý chưa điền số; không coi ví dụ trong bài là benchmark thật. Thử riêng cold start, steady-state warm cache, TTL boundary, deploy nhiều JVM, update burst, Redis timeout và failover. **Không loại request lỗi khỏi đánh giá latency/availability chỉ để chỉ số trông tốt hơn.**

### 16.4. Bảng chẩn đoán khi tích hợp có lỗi

| Triệu chứng | Nguyên nhân có thể | Phép kiểm tra |
| --- | --- | --- |
| Method luôn query DB | Quên `@EnableCaching`, self-invocation, object không qua proxy | Test gọi bean trong Spring context |
| Hai JVM không share HIT | Khác endpoint/prefix/cache name/key serializer | So logical key và physical key |
| Có Redis key nhưng deserialize lỗi | DTO schema hoặc codec không tương thích | Test typed JSON serializer và namespace version |
| Cache tạo key vô hạn | Key chứa requestId/timestamp hoặc input chưa canonical | Kiểm cardinality và key contract |
| HIT nhầm tenant | Key thiếu tenant/permission | Test cross-tenant và authorization |
| DB COMMIT rồi vẫn rev cũ | Event đến trễ/mất, L1 stale, replica lag | Đo commit→invalidation và revision |
| Value cũ quay lại sau EVICT | Stale-fill race | Barrier test và atomic guarded put |
| Redis timeout kéo dài API | Retry thiếu deadline, client queue, DB fallback flood | Trace/pool/breaker/source limiter |
| SET OOM nhưng GET vẫn HIT | Redis memory policy không đủ chỗ ghi | INFO memory, maxmemory, Redis errors |
| Hit rate cao nhưng p99 không giảm | RTT, N+1 GET, codec hoặc payload lớn | HTTP/Redis trace + histogram |
| Eviction/expiration liên tục | Capacity/TTL/admission sai workload | Redis stats, working set, TTL distribution |
| Caffeine L1 trả rev cũ | JVM bỏ lỡ invalidation | Fan-out/replay/coherence policy |
| @CacheEvict không xóa key | Sai key logic/prefix hoặc advice | Dùng cùng CacheManager và Cache.evict |
| Cache clear tạo bão DB | Xóa toàn namespace và rewarm không giới hạn | Bounded refresh, targeted invalidation |
| Test listener AFTER_COMMIT không chạy | Test method rollback | Commit thật qua TransactionTemplate |

### 16.5. Câu hỏi tự kiểm tra

- Spring Cache abstraction khác RedisCacheManager ở điểm nào?
- Redis dùng chung giúp giảm duplicate reads giữa nhiều JVM như thế nào?
- Redis GET bị miss có tự gọi SQL không?
- Tự tạo bean RedisCacheManager ảnh hưởng auto-configuration ra sao?
- Vì sao hai cache value types nên có serializer/schema riêng?
- `entryTtl` và `maxmemory-policy` giải quyết hai loại ràng buộc khác nhau như thế nào?
- Hai instance cùng logical key nhưng khác prefix v2/v3 có HIT lẫn nhau không?
- Vì sao `@Cacheable` HIT có thể bỏ qua method body và authorization đặt trong đó?
- Key thiếu tenant, locale hoặc permission scope có nguy cơ gì?
- `@Transactional` + `@CacheEvict` có tự bảo đảm Redis evict sau DB COMMIT không?
- `transactionAware()` có biến Redis và database thành một transaction nguyên tử không?
- Listener `AFTER_COMMIT` có tự bảo vệ khỏi mất event khi JVM crash không?
- Transactional outbox giải quyết khâu nào và không giải quyết khâu nào?
- Vì sao Redis L2 DEL không tự invalidate Caffeine L1 ở JVM khác?
- `sync=true` có tự bảo đảm toàn cụm chỉ một loader không?
- Một loader rev10 có thể put sau writer COMMIT rev11 và evict như thế nào?
- Chặn stale cache put có bảo đảm response không stale không?
- Redis GET ERROR khác Redis MISS và phải xử lý khác nhau thế nào?
- Redis SET OOM sau khi DB đã trả value đúng có nhất thiết làm API fail không?
- Vì sao nhiều `@Cacheable` invocation không tự trở thành Redis MGET?
- Metric nào chứng minh RedisCacheManager **giảm p99 và DB QPS mà vẫn đạt freshness SLO**?

**Kết luận:** Trong **Tích hợp Spring**, `RedisCacheManager` mang Spring Cache abstraction sang **Redis dùng chung** để nhiều JVM tái sử dụng kết quả đọc. Tích hợp đúng đòi hỏi cấu hình RedisConnectionFactory, cache name, prefix/schema version, serializer, TTL và capacity theo workload; dùng `@Cacheable`/`@CacheEvict` với key thống nhất và Spring proxy đúng cách; kiểm soát commit/invalidation, cache stampede, stale-fill, Redis timeout và OOM. Hãy đo **API p95/p99, DB QPS, Redis RTT/memory, cache hit/miss/error và freshness** cùng nhau để DATA_CACHING giảm độ trễ và tải nguồn mà vẫn bảo vệ **tính đúng đắn, độ mới và dung lượng**.
