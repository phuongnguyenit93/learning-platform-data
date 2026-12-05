# Nâng cấp hạ tầng và thư viện cache có kiểm chứng

## 1. Nâng cấp cache không chỉ là đổi image hoặc phiên bản dependency

Một hệ thống dùng **Spring Boot + Spring Cache + Caffeine L1 + Redis L2 + cơ sở dữ liệu nguồn** có thể vận hành ổn định nhiều tháng. Đến kỳ cập nhật bảo mật, đội kỹ thuật nâng Redis, Spring Data Redis, Lettuce/Jedis, Caffeine và serializer. Build thành công, container Redis trả `PONG`, nhưng sau khi đưa 20% request sang pod mới:

```text
Pod v1: Redis value = JDK serialized ProductPrice
Pod v2: Redis value = JSON CacheEnvelopeV2
Both use key: "price:tenant-A:SKU-42"

Pod v2 reads a v1 value -> deserialize failure.
Pod v2 catches error and treats it as cache miss.
All affected requests fall through to database.
Database QPS jumps while Redis still reports healthy.
```

Một lỗi khác nguy hiểm hơn: phiên bản mới ghi dữ liệu revision cũ vào cùng key sau khi một writer đã commit revision mới, hoặc thay `@Cacheable`/`@CacheEvict` khiến quyền truy cập và invalidation bị bỏ qua. Redis có thể vẫn khỏe, hit rate nhìn tốt, nhưng giá hiển thị hoặc quyền bị trả sai.

**Bài toán vận hành:** Nâng cấp hạ tầng và thư viện cache phải chứng minh được hệ thống giữ các **bất biến đúng đắn**, không làm nguồn dữ liệu quá tải, không đưa cache vào trạng thái không thể rollback và có cách đo chính xác khi lưu lượng thật thay đổi.

Chủ đề thuộc chương **Vận hành** của module **DATA_CACHING**: thiết kế cache để giảm độ trễ và tải nguồn mà vẫn kiểm soát tính đúng đắn, độ mới và dung lượng; thực hành cache key, TTL, eviction, invalidation, chống cache stampede, cache phân tán; áp dụng Caffeine, Redis, Spring Cache và đo hiệu quả vận hành.

### 1.1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Lập **change inventory** và ma trận tương thích khi nâng Redis, topology, client, Spring Cache, Caffeine và format dữ liệu.
2. Chỉ ra những loại thay đổi cần **rolling rollout, dual read/write, schema generation, cache warm-up** hoặc bảo trì có chủ đích.
3. Thiết kế kiểm thử **đọc chéo old/new, TTL, invalidation, late-loader, authorization, replica failover** và capacity.
4. Triển khai canary theo điều kiện đo đạc, có kill switch và **rollback thực sự khả thi**.
5. Phân biệt cache miss/format mismatch với sự cố DB, Redis, network hay app proxy.
6. Lập runbook, kịch bản sự cố và checklist trước/sau thay đổi.

### 1.2. Phạm vi đúng đắn

Một bản nâng cấp cache được đánh giá ít nhất ở bốn trục:

| Trục | Câu hỏi | Ví dụ bất biến |
| --- | --- | --- |
| **Correctness** | Có trả đúng resource, tenant, version, quyền? | Không trả giá/ACL đã biết hết hiệu lực |
| **Freshness** | Có quá soft/hard stale budget? | Không reset tuổi dữ liệu khi migrate |
| **Availability & latency** | Có gây request timeout/Redis outage? | API p99 trong degraded SLO đã duyệt |
| **Capacity & operations** | Cache miss có làm DB sụp? Có phục hồi/rollback được? | Origin QPS trong safe load budget |

Đừng đồng nhất mục tiêu “100% deployment green” với “cache upgrade verified”. Một schema decode failure có thể khiến app trả HTTP 200 qua fallback DB nhưng tăng tải nguồn tới mức thất bại sau vài phút.

## 2. Phân loại thay đổi: server, client, data format, semantics và topology

Không phải mọi nâng cấp cache là cùng một việc.

| Thay đổi | Ví dụ | Rủi ro chủ đạo |
| --- | --- | --- |
| Redis server image/runtime | Redis 7.x sang release khác | Commands, config, persistence, replication, security, memory |
| Redis topology | Standalone → Sentinel/Cluster, mở rộng slots | Discovery, redirects, multi-key atomicity, failover |
| Redis network/security | TLS, ACL, credentials, proxies | Handshake, auth, connection churn, outage |
| Java client | Lettuce/Jedis version hoặc driver khác | Timeouts, retries, SSL, pooling, topology |
| Spring Boot/Data Redis | Thay BOM, CacheManager behavior | Key prefix, TTL/null, serializer, annotations/AOP |
| Caffeine | Phiên bản/tham số eviction/expiration | Hit rate, refresh behavior, memory, stats |
| Data serialization | JDK → JSON/CBOR, DTO V1 → V2 | Old/new writer-reader incompatibility |
| Key schema | Prefix, tenant, locale, currency, generation | Collision, cold-cache storm, orphan keys |
| Invalidation | Pub/Sub → durable event, outbox consumer | Missed events, replay, order, multi-pod L1 |
| Freshness policy | TTL, stale-if-error, minRevision | Dữ liệu cũ được phục vụ quá lâu |
| Metrics/tracing | Micrometer/Spring Observability update | Mất/tách metrics, alerts không phát hiện sai |

Có những thay đổi **cache là disposable state** và có thể chấp nhận flush một region. Nhưng điều đó chỉ an toàn nếu cache thật sự không chứa trạng thái nghiệp vụ duy nhất. Nếu Redis đang giữ session, idempotency, rate limits, locks, queues hoặc durable-like ledger, **không được phân loại nó như cache có thể xóa vô điều kiện**.

### 2.1. Giới hạn bài học

Ta tập trung vào cached data, L1/L2, chính sách TTL/eviction/invalidation và tính tương thích của đường đọc/ghi. Redis cũng có thể làm stream/queue/coordination store; khi nâng cùng hạ tầng đó, phải kiểm tra thêm semantics riêng. Không thể lấy một bài test GET/SET để tuyên bố mọi ứng dụng cùng Redis đều an toàn.

## 3. Quy tắc đầu tiên: xác định invariant trước khi chọn phiên bản

Một đề xuất nâng cấp phải trả lời:

```text
Which user-visible behavior must never regress?
Which cache entries can be dropped and rebuilt?
Which entries require continuity, ordering or durability?
Which source is authoritative?
Which old and new versions will coexist during rollout?
What is maximum tolerable staleness?
What is safe origin QPS when cache becomes cold?
What is the exact rollback path after new writes are published?
```

Ví dụ yêu cầu cho giá sản phẩm:

| API | Có được dùng stale? | Điều kiện |
| --- | --- | --- |
| Trang danh mục công khai | Có thể | Đúng tenant/price list; chưa quá hard stale age |
| Giá hiển thị theo hợp đồng | Có thể rất hạn chế | Đúng customer scope, currency, revision |
| Checkout/đặt đơn | Không dùng known-bad cache để chốt | Quote/price có thẩm quyền, idempotency |
| Giữ tồn kho | Không chỉ dựa cached stock | Atomic reservation/source ledger |
| Permission/role check | Theo revocation contract | Không dùng ALLOW đã bị thu hồi ngoài lease |

Đây là những **ví dụ chính sách**, không phải TTL mặc định được bảo đảm cho mọi sản phẩm. Nâng cấp không được tự biến một response yêu cầu authoritative thành eventual chỉ để đạt p99.

### 3.1. Định nghĩa thành công theo số liệu

Một change approval nên có:

```text
correctness:
  known_bad_served = 0 for strict endpoints
  cross_tenant_data_exposure = 0
  stale_age <= approved hard limit

performance:
  p95/p99 API latency within target or degraded SLO
  origin load <= safe capacity
  cache hit rate/regression explained

operations:
  serializer errors / invalidation backlog bounded
  Redis/client connection errors bounded
  rollback tested, not just documented
```

Mục tiêu `known_bad_served=0` **không có nghĩa** mọi response đều authoritative latest nếu hệ chỉ kiểm tra floor đã biết; dashboard cần có verification coverage.

## 4. Lập sơ đồ phụ thuộc trước khi thay đổi

```mermaid
flowchart TD
    U["HTTP / background readers"] --> S["Spring Service + Security"]
    S --> SC["Spring Cache / explicit CacheAdapter"]
    SC --> L1["Caffeine L1 per pod"]
    L1 --> L2["Redis L2 via Lettuce/Jedis"]
    L2 --> SRC["Source DB / service"]
    W["Writers"] --> SRC
    W --> OB["Outbox / change events"]
    OB --> F["Invalidation + revision floor"]
    F --> L1
    F --> L2
    SC --> OBS["Metrics + traces"]
    L1 --> OBS
    L2 --> OBS
    SRC --> OBS
```

Không phải hệ nào cũng dùng một CacheManager đa tầng; sơ đồ chỉ biểu diễn **các vai trò cần kiểm tra**. Spring Cache annotation không tự tạo L1→L2 theo ý muốn; nếu có multi-level adapter thì phải đọc/kiểm thử contract của adapter thực tế.

### 4.1. Inventory cần thu thập

| Hạng mục | Trạng thái hiện tại | Mục cần xác định trước nâng |
| --- | --- | --- |
| Redis deployment | Standalone / Sentinel / Cluster / managed | Topology, nodes, region/AZ, replication, persistence |
| Redis version/edition | Version đang chạy | Compatibility và upgrade path được vendor hỗ trợ |
| Data usage | Cached snapshots hay thêm sessions/locks/queues | Những phần **không được flush** |
| Memory | Used memory, maxmemory, eviction, fragmentation | Headroom cho migration, fork/rewrite |
| Connection | Clients, pools, TLS/ACL, certificates | Handshake, timeout, rotation |
| Java runtime | JDK + Spring Boot BOM | Tương thích thư viện/bytecode |
| Spring Cache | RedisCacheManager, key prefix, TTL per region | Behavior annotations, cache resolver, serializer |
| Caffeine | Version, maxSize/weight, TTL/refresh | Hit distribution, stats, eviction |
| Payload | JSON/JDK/other, schema version | Mixed-version read/write guarantee |
| Key | Prefix, tenant, locale, revision/epoch | Thay đổi namespace và invalidation |
| Events | Pub/Sub/stream/outbox | Delivery semantics, replay, lag, ordering |
| SLO | p99, hit rate, source QPS, correctness | Baseline và rollback triggers |

Một cách làm an toàn là ghi lại inventory thành **change manifest được review**, nhưng trong phạm vi bài học này không tạo tệp ngoài hai đường dẫn Prime giao.

## 5. Ma trận tương thích: producer và consumer cùng sống trong rollout

Rolling deployment thường có một khoảng thời gian pod v1 và v2 chạy đồng thời. Với cache shared, các quan hệ quan trọng không phải chỉ là **v2 đọc v2**:

| Đường dữ liệu | Bắt buộc kiểm tra? | Ví dụ |
| --- | --- | --- |
| v1 write → v1 read | Có (baseline) | Old serializer hoạt động |
| v1 write → v2 read | Có | V2 đọc payload cũ |
| v2 write → v1 read | Có nếu rollback/coexist | V1 đọc được payload mới |
| v2 write → v2 read | Có | New serializer hoạt động |
| v1 invalidate → v2 read | Có | Event/key schema tương thích |
| v2 invalidate → v1 read | Có nếu cùng tồn tại | Old pod không dùng stale |
| v2 crash → v1 rollback | Có | Không mắc kẹt do schema mới |
| v2 cold cache → DB | Có | Source QPS/connection budgets an toàn |

### 5.1. Khi nào có thể không hỗ trợ old reader?

Nếu rollout có **maintenance window** thực sự ngừng toàn bộ old app và rollback đã được loại trừ bởi một điểm chuyển đổi có phê duyệt, có thể không cần full backward compatibility. Nhưng đó là một **quyết định vận hành có rủi ro**, không phải sự thật tự nhiên của Kubernetes rolling updates.

### 5.2. “Build pass” không chứng minh mixed-version wire compatibility

JDK compiler chỉ kiểm tra mã trong một phiên bản; Testcontainers test riêng v2 cũng chỉ kiểm tra v2 với một Redis state do v2 tạo. Muốn chứng minh old/new, phải có **fixtures old bytes**, producer/consumer old/new hoặc integration suite chạy cả hai bản, kiểm tra mọi đường trên.

## 6. Version pinning và kiểm tra hướng nâng được hỗ trợ

Redis server, Spring Boot, Spring Data Redis, Lettuce/Jedis, Caffeine, Jackson, Micrometer, Hibernate và JDK có lịch phát hành riêng. Đừng chọn “latest” cho từng dependency rồi mong chúng phối hợp đúng.

### 6.1. Dùng platform/BOM nhất quán

Trong Maven Spring Boot:

```xml
<!-- Ví dụ hình thức: dùng Spring Boot BOM / parent của dự án -->
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-data-redis</artifactId>
</dependency>
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-cache</artifactId>
</dependency>
<dependency>
  <groupId>com.github.ben-manes.caffeine</groupId>
  <artifactId>caffeine</artifactId>
</dependency>
```

Khi dùng Gradle cũng có thể quản lý dependency graph bằng BOM/platform. Đừng copy một version Lettuce từ blog cũ và ép override BOM trước khi kiểm tra compatibility.

### 6.2. Không khẳng định mọi nâng cấp trực tiếp là được hỗ trợ

Redis vendor/distribution có thể yêu cầu nâng theo các bước trung gian, thay persistence format, config hoặc cluster protocol. Client/library có thể bỏ API hoặc mặc định serializer. Trước khi thực hiện, đối chiếu **release notes, compatibility matrix, deprecations và security advisories đúng phiên bản dự kiến** trong quy trình review của tổ chức. Không lấy số version ví dụ trong bài như chỉ dẫn nâng cấp áp dụng cho mọi hệ.

### 6.3. Mốc kiểm soát dependency

```text
Baseline:
  JDK version
  Spring Boot BOM
  spring-data-redis and client versions resolved
  Caffeine and Jackson versions resolved
  Redis server/config/version

Candidate:
  same fields + changelog deltas
  new/removed APIs and defaults
  serializer/key/TTL effects
  migration/rollback compatibility
```

Không chỉ đọc `build.gradle` hay `pom.xml` phiên bản khai báo; kiểm tra **resolved dependency graph** trong build thực tế vì transitive conflicts có thể thay kết quả.

## 7. Nâng Redis server: chuẩn bị theo topology và dữ liệu

Thay Redis image có thể làm restart server, trigger failover hoặc thay node membership. Trước khi làm:

- Xác nhận topology thực tế và phương án từng node/rolling update được hỗ trợ.
- Xác nhận persistence RDB/AOF, backup và restore procedures.
- Kiểm tra replica health, replication lag và write durability assumptions.
- Đánh giá memory/CPU/disk headroom khi restart, replication full sync, AOF rewrite hoặc resharding.
- Kiểm tra `maxmemory`, eviction policy, persistence, modules, ACL/TLS và networking config.
- Chọn phiên bản client đủ hỗ trợ protocol/topology trong cả old/new window.

### 7.1. Redis cache thuần và state không thể vứt

Nếu Redis chỉ lưu **cache của dữ liệu có nguồn đáng tin**, mất entries chủ yếu tạo miss storm/latency, vẫn cần capacity control. Nhưng nếu cùng Redis giữ session, idempotency keys, distributed locks, rate limiter state, streams hoặc reservation data, xóa mọi key có thể vi phạm nghiệp vụ. Phải inventory namespace và **phương án từng loại state** trước khi upgrade.

### 7.2. Standalone upgrade

Một standalone instance có thể cần ngắt/restart và reload AOF/RDB hoặc warm-up. Test:

```text
Stop/start time
P95/P99 API when Redis unavailable
Source fallback QPS and concurrency
Persistence/read compatibility after restart
Warm-up rate and recovery time
```

Không nói “Redis chỉ là cache nên restart vô hại”: một L2 lạnh có thể đẩy hàng chục nghìn requests/s tới DB. Cần load shedding/bulkhead, per-key single-flight và bounded warming.

### 7.3. Sentinel upgrade

Nếu dùng Redis Sentinel, thay Redis/Sentinel nodes có thể kích hoạt primary election hoặc đổi discovery address. Test ở môi trường cùng topology:

```text
Client discovers current primary
Primary is stopped/isolated under controlled conditions
Sentinel promotes eligible replica
Client reconnects to new primary within budget
Known revision/critical state is verified against authority
```

Redis replication thường bất đồng bộ theo cấu hình; không tự hứa mọi write đã ACK đều chắc chắn survive primary failover. Nếu version floor có thể lùi, strict readers phải revalidate hoặc fail-closed.

### 7.4. Redis Cluster upgrade

Redis Cluster thêm hash slots, redirects `MOVED`/`ASK`, topology refresh và quy tắc multi-key cùng slot. Nâng server/client có thể lộ lỗi Lua hoặc key hash-tag cũ vốn không hiện trên standalone.

```text
Key 1: quota:{campaign-42}:remaining
Key 2: quota:{campaign-42}:reservation:order-7
```

Hai keys chia sẻ hash tag `{campaign-42}` để cùng slot khi multi-key operation yêu cầu. Nhưng ép toàn bộ cache dùng `{global}` tạo hot slot và giảm phân tán. Kiểm thử cả **correctness và phân bố tải**, không chữa CROSSSLOT bằng cách đưa mọi key vào một node.

### 7.5. Redis data format và modules

Ứng dụng có thể dùng Redis Functions, Lua scripts, RedisJSON, Search hoặc module bên thứ ba. Kiểm tra compatibility của commands/script/function/module version cùng dump/persistence/restart behavior. Không suy test `PING`/`GET` đủ bảo đảm toàn bộ workload.

## 8. Nâng Redis client (Lettuce/Jedis): chú ý hơn các API thay đổi

Java client là một phần đường dữ liệu. Một upgrade có thể thay:

- TCP connect, DNS/SNI, TLS handshake và certificate validation;
- Connection pooling hoặc sharing;
- Redis Cluster topology refresh và routing;
- Retry, auto-reconnect và timeouts;
- Serialization/deserialization ở Spring Data Redis adapter;
- Reactive vs blocking execution semantics;
- Transaction/pipeline/Lua result mapping.

### 8.1. Timeout không phải một số duy nhất

```text
HTTP request deadline       = 800ms
Redis command timeout       = 100ms
Redis connect timeout       = configured separately
Redis pool acquisition wait = bounded
Source fallback time        = remaining budget
Serialization/response      = reserved time
```

Nếu client mới có timeout default khác, các attempt có thể giữ thread/connection lâu hơn ngay cả khi Redis PING xanh. Test `command timeout`, connect failure và pool wait với network proxy chứ không chỉ lệnh thành công.

### 8.2. Không nhân retries nhiều tầng

Một request có thể được retry ở gateway, application, Redis client và DB client. Nếu mỗi tầng thử lại 2 lần, số attempts có thể nhân lên rất nhanh. Upgrade driver đổi retry defaults phải được đo bằng **retry amplification**, Redis command count và source QPS.

### 8.3. Shared connection và blocking commands

Lettuce hỗ trợ các mode kết nối theo thiết kế API/Redis, nhưng không nên tự giả định mọi thao tác như blocking commands, Pub/Sub, transactions hay reactive pipelines đều dùng chung một connection/pool an toàn. Test cách ứng dụng cấu hình client thật, giới hạn in-flight và cancellation behavior.

### 8.4. Không xem fallback Redis error là cache miss

Redis timeout là **unknown**; nó không chứng minh key vắng mặt. Nếu client upgrade thay loại exception và error mapper coi timeout thành `null` rồi cache negative result, có thể gây poison. Test phân biệt `MISS`, `TIMEOUT`, `SERIALIZATION_ERROR`, `AUTH_ERROR` và `CONNECT_ERROR`.

## 9. Spring Boot / Spring Data Redis / Spring Cache: giữ semantics, không chỉ annotation

Spring Cache là abstraction; hành vi thực phụ thuộc CacheManager/provider và cấu hình. Một nâng cấp Spring Boot BOM có thể tác động:

1. CacheManager nào được autoconfigure;
2. Tên key prefix/serializer/default TTL;
3. Redis connection factory và client options;
4. `@Cacheable`/`@CachePut`/`@CacheEvict` interception qua Spring AOP;
5. Cache null values và các exceptional paths;
6. Metrics/Actuator naming, exporter và health checks;
7. Async/reactive cache support theo framework version.

### 9.1. Không tin rằng v1 và v2 dùng cùng một cache vì cùng tên

```text
v1:
  cacheName = "product"
  key = "SKU-42"
  actual Redis key = "product::SKU-42"

v2:
  cacheName = "productV2"
  key = "tenant-A:SKU-42"
  actual Redis key = "productV2::tenant-A:SKU-42"
```

Đây có thể là deliberate namespace migration, nhưng cũng có thể vô tình làm **toàn bộ keyspace lạnh**. Cần so bytes/keys thật, không chỉ nhìn annotation `@Cacheable(cacheNames="product")`.

### 9.2. AOP cache hit có thể bỏ qua method body

Ví dụ nguy hiểm:

```java
@Cacheable(cacheNames = "invoice", key = "#p0")
public InvoiceView getInvoice(String id) {
    accessPolicy.assertCanRead(id); // Không được gọi khi cache HIT.
    return repository.loadInvoice(id);
}
```

Nếu upgrade đổi ordering giữa Security/Cache advisors, behavior có thể khác. Nhưng phương án đáng tin là **tách authorization boundary bên ngoài cached loader** và test hit/miss/revoke, không phụ thuộc thứ tự annotation tình cờ.

### 9.3. Self-invocation và proxying

Trong Spring proxy mode thông thường, `this.cachedMethod()` gọi nội bộ cùng bean có thể bypass interceptor. Sau refactor/nâng phiên bản, một method được chuyển cùng bean có thể mất caching hoặc invalidation mà compile vẫn xanh. Test qua Spring-managed bean và API boundary thật.

### 9.4. Cache null values không được thay đổi ngầm

Một version mặc định cache null có thể khiến `null` hoặc `Optional.empty()` bị giữ lâu hơn, đặc biệt khi nguồn tạm timeout. Negative caching phải phân biệt **confirmed absence** với **unknown/error**, có TTL riêng và invalidation khi entity xuất hiện. Test hành vi null, exception và cache miss theo provider.

### 9.5. Ví dụ cấu hình vùng cache có TTL riêng

```java
import java.time.Duration;
import java.util.Map;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.cache.RedisCacheConfiguration;
import org.springframework.data.redis.cache.RedisCacheManager;
import org.springframework.data.redis.connection.RedisConnectionFactory;

@Configuration
class RedisCachePolicyConfig {
    @Bean
    RedisCacheManager cacheManager(RedisConnectionFactory factory) {
        RedisCacheConfiguration defaults =
            RedisCacheConfiguration.defaultCacheConfig()
                .disableCachingNullValues()
                .entryTtl(Duration.ofSeconds(60));

        Map<String, RedisCacheConfiguration> regions = Map.of(
            "catalogPublicV3", defaults.entryTtl(Duration.ofSeconds(90)),
            "priceDisplayV3", defaults.entryTtl(Duration.ofSeconds(15))
        );

        return RedisCacheManager.builder(factory)
            .cacheDefaults(defaults)
            .withInitialCacheConfigurations(regions)
            .build();
    }
}
```

Đây là **cấu hình minh họa** cho Spring Data Redis version có những API tương ứng. Nó chưa định nghĩa serializer, key prefix, transaction awareness hay nguồn quyền. Khi upgrade, integration tests phải xác minh actual redis keys, TTL và bytes (không chỉ khẳng định Bean được tạo). Với dữ liệu critical, TTL vật lý **không thay freshness/version guard**.

## 10. Caffeine L1: nâng thư viện vẫn có thể làm nguồn quá tải

Một cache local với `maximumSize`, `expireAfterWrite`, `refreshAfterWrite` và loader có thể bị ảnh hưởng bởi thay đổi cấu hình/runtime:

```java
import java.time.Duration;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;

LoadingCache<String, PriceSnapshot> l1 = Caffeine.newBuilder()
    .maximumSize(20_000)
    .expireAfterWrite(Duration.ofSeconds(30))
    .recordStats()
    .build(key -> source.loadPrice(key));
```

`PriceSnapshot` và `source` là domain dependencies minh họa. Quan trọng là không tự giả định các library versions giữ mọi implementation detail/hit distribution như cũ: cần **benchmark theo access pattern**, load profile và metrics sau nâng.

### 10.1. Hit rate giảm không chắc là correctness regression

Thay eviction policy/weight/TTL hoặc thay key format có thể làm L1 misses tăng. Điều đó có thể tạo DB QPS spike mà không làm data sai version. Dashboard nên tách:

```text
Caffeine hits/misses/evictions
L1 size/weight
Redis L2 hit/miss/timeout
source load QPS/latency
stale candidate rejected/served
```

Một cache hit vẫn có thể trả stale; cache stats native không tự xác minh source revision.

### 10.2. Mutable cached object và serializer boundary

Caffeine giữ object theo reference; Redis thường deserialize ra object khác. Nếu controller redact một `Map` mutable in-place, các requests sau có thể thấy cùng object bị thay đổi trong L1. Khi nâng Caffeine hoặc refactor DTO, test immutable snapshots, deep-copy và không thay raw shared entity.

### 10.3. Refresh failure không biến old data thành fresh

`refreshAfterWrite` có semantics riêng: trong những tình huống phù hợp, value cũ có thể tiếp tục được trả khi refresh đang chạy hoặc thất bại. Không reset `sourceCommittedAt` hay `freshUntil` khi một refresh thất bại. Test stale age, hard validity và warning/error telemetry.

### 10.4. Pod restart và cold L1

Một rolling upgrade khởi động 30 pods mới cùng lúc có thể làm toàn bộ L1 lạnh. Nếu mỗi pod refill hot set bằng DB và L2 miss do key schema đổi, source load có thể bùng nổ. Cần giới hạn concurrency/rate, jitter, bounded prewarming và rollout theo nấc.

## 11. Serializer và schema: điểm thường làm rollback thất bại

Redis lưu bytes; Java object model không tự đi kèm compatibility. Ví dụ nâng từ JDK serialization sang JSON:

```text
v1 writes:
  key "price::SKU-42" -> JDK serialized PriceDtoV1

v2 reads:
  key "price::SKU-42" expecting JSON PriceSnapshotV2
  -> decode fails

v2 writes:
  same key -> JSON PriceSnapshotV2

rollback to v1:
  v1 can no longer deserialize the value
```

Trường hợp này vừa gây cache miss storm khi nâng vừa **không rollback được** bằng cách chỉ đổi image app về v1.

### 11.1. Có ba chiến lược chính

| Chiến lược | Ưu điểm | Rủi ro/điều kiện |
| --- | --- | --- |
| **Backward-compatible reader/writer** | Giữ keyspace và traffic | Phải test old/new roundtrip và schema evolution |
| **Versioned namespace** | Tách format cũ/mới, rollback dễ hơn | Cold-cache/capacity, invalidation cần đi cả hai |
| **Dual-read / optional dual-write** | Migration dần, tránh cold start | Phức tạp, stale promotion, extra I/O và data privacy |

Không chọn một chiến lược chỉ vì “cache có TTL 1h” — dưới high QPS, một giờ vẫn đủ khiến hệ thống quá tải hoặc phục vụ dữ liệu sai.

### 11.2. Envelope bất biến và có version

```json
{
  "schemaVersion": 3,
  "tenantId": "tenant-A",
  "logicalKey": "price:SKU-42:retail",
  "sourceEpoch": 2,
  "sourceRevision": 105,
  "sourceCommittedAt": "2026-12-05T03:00:00Z",
  "loadedAt": "2026-12-05T03:00:00.250Z",
  "freshUntil": "2026-12-05T03:00:15Z",
  "staleUntil": "2026-12-05T03:01:00Z",
  "payload": {
    "currency": "VND",
    "displayPrice": "90000"
  }
}
```

Một cached envelope cần ghép revision/metadata **với đúng payload cùng snapshot**, không lấy revision từ query này, body từ replica khác rồi tuyên bố đã bảo vệ stale. Thời điểm `loadedAt` là lúc nạp, không phải timestamp commit; đừng “làm mới tuổi” khi copy từ v2 sang v3.

### 11.3. Schema forward/backward compatibility phải được kiểm thử

Một reader mới có thể bỏ qua field JSON không biết; nhưng nếu field mới thay semantics (ví dụ `currency` không còn mặc định VND), việc decode thành công **không có nghĩa business correctness**. Kiểm thử:

- Optional/null/missing fields;
- Enum mới/đổi tên và unknown values;
- BigDecimal precision;
- Dates/time zones, number encoding;
- Class/type metadata và polymorphic deserialization;
- Old reader gặp new fields;
- New reader gặp old entries;
- Hash/chữ ký/encryption key rotation nếu cache value có bảo vệ bổ sung.

### 11.4. Không tin default JDK serialization xuyên JDK/classes

JDK serialized objects phụ thuộc Java class/serialVersionUID và các quy tắc serialization; thay code/classloader/package/JDK có thể làm v2 không đọc được v1. Với cache dùng chung giữa service versions, lựa chọn format/schema có kiểm soát thường dễ vận hành hơn, nhưng không có format nào tự giải quyết backward compatibility nếu schema thay nghĩa.

## 12. Thay đổi key namespace: dễ rollback nhưng có thể làm DB sập

Ví dụ:

```text
Before:
  price:v2:tenant-A:SKU-42

After:
  price:v3:tenant-A:SKU-42:retail-vn
```

Tách namespace giúp v1 không đọc nhầm v3 bytes, nhưng **tất cả v3 keys ban đầu miss**. Nếu lưu lượng là 12.000 requests/s, L1 hit 40%, L2 hit bình thường 90% trên phần L1 misses:

```text
Normal source load:
  12.000 × (1 - 0,40) × (1 - 0,90)
  = 720 loads/s

If L2 namespace becomes empty:
  12.000 × (1 - 0,40)
  = 7.200 loads/s

Amplification:
  7.200 / 720 = 10 lần (mô hình đơn giản)
```

Nếu một cache key bị share giữa nhiều pods/requests và single-flight chỉ per-pod, số tải nguồn vẫn có thể lớn. Các con số chỉ minh họa, không dự báo đúng production; cần phân bố hot keys và nhiều tenants/variants.

### 12.1. “Clear all keys” không phải migration strategy mặc định

`FLUSHALL` hoặc xóa mọi region có thể:

- Làm source overload;
- Xóa idempotency/session/queue state nếu Redis instance chia sẻ;
- Xóa revision floor làm stale writer hợp lệ trở lại;
- Gây chồng chéo với old pods đang ghi namespace cũ;
- Tạo cache stampede khi nhiều keys hết cùng lúc.

Ưu tiên namespace generation, selective eviction, rolling warm-up và giới hạn source load. Không dùng lệnh xóa rộng khi chưa chứng minh các keys thuộc quyền ownership.

### 12.2. Key canonicalization và tenant scoping

Một key `tenant + ":" + sku` có thể collision nếu tenant/sku chứa `:`. Đổi key generator phải đi kèm test multi-tenant/locale/currency và enforce trusted principal ở ranh giới authorization; key prefix **không thay kiểm tra quyền**.

### 12.3. Dual-read có thể phục hồi dữ liệu stale

Giả sử v3 miss, fallback v2 hit revision=90, trong khi v3/source đã có revision=91. Nếu code copy v2→v3 vô điều kiện, nó **hạ phiên bản mới**. Dual-read cần:

```text
read new namespace
if miss:
    read old
    validate tenant, variant, schema, epoch, source revision floor
    if old is still usable:
        optionally migrate with conditional publish
    else:
        load authoritative source or degrade per policy
```

Không tự làm mới `freshUntil` khi migrate; TTL mới không thể kéo dài hard validity của payload cũ.

## 13. Ví dụ Java: migration reader có thể rollback và không viết lùi

Thiết kế một adapter v2→v3, không phụ thuộc riêng một Redis client:

```java
import java.time.Instant;

record VersionedSnapshot<T>(
    String tenantId,
    String key,
    long epoch,
    long revision,
    Instant freshUntil,
    Instant staleUntil,
    T payload
) {}

interface CacheStorage<T> {
    VersionedSnapshot<T> get(String namespace, String key);
    boolean publishIfNotOlder(
        String namespace, String key,
        VersionedSnapshot<T> snapshot
    );
}

interface RevisionAuthority {
    long requiredRevision(String tenantId, String key);
}
```

Minh họa chỉ đọc v2 khi v3 miss:

```java
import java.time.Clock;
import java.util.Objects;

final class MigratingCacheReader<T> {
    private final CacheStorage<T> storage;
    private final RevisionAuthority authority;
    private final Clock clock;

    MigratingCacheReader(
            CacheStorage<T> storage,
            RevisionAuthority authority,
            Clock clock) {
        this.storage = storage;
        this.authority = authority;
        this.clock = clock;
    }

    VersionedSnapshot<T> find(
            String tenantId, String key, long epoch) {
        VersionedSnapshot<T> newer = storage.get("v3", key);
        if (acceptable(newer, tenantId, key, epoch)) {
            return newer;
        }

        VersionedSnapshot<T> older = storage.get("v2", key);
        if (!acceptable(older, tenantId, key, epoch)) {
            return null; // caller loads source within its budget
        }
        boolean published = storage.publishIfNotOlder(
            "v3", key, older);
        if (!published) {
            // Một writer khác có thể đã ghi bản mới hơn.
            VersionedSnapshot<T> current = storage.get("v3", key);
            return acceptable(current, tenantId, key, epoch)
                ? current
                : null;
        }
        return older;
    }

    private boolean acceptable(
            VersionedSnapshot<T> value,
            String tenantId, String key, long epoch) {
        if (value == null
                || !Objects.equals(value.tenantId(), tenantId)
                || !Objects.equals(value.key(), key)
                || value.epoch() != epoch
                || !clock.instant().isBefore(value.freshUntil())) {
            return false;
        }
        return value.revision()
            >= authority.requiredRevision(tenantId, key);
    }
}
```

**Giới hạn bắt buộc phải hiểu:**

1. Ví dụ giả định `RevisionAuthority` trả **floor đáng tin**; nếu Redis floor bị mất/lùi, không được coi đó là chứng minh dữ liệu mới nhất.
2. `publishIfNotOlder` phải là **atomic compare/publish**, kiểm tra cả epoch/generation/floor ở storage thật. Một implementation `GET revision` rồi `SET` mù có race.
3. Nếu `publishIfNotOlder` bị từ chối, skeleton đọc lại v3 và chỉ trả candidate đáp ứng điều kiện; nếu vẫn chưa hợp lệ, caller phải tải nguồn theo budget. Việc publish thành công cũng không tự bảo đảm không có write mới giữa lúc check và response: strict endpoints cần consistency/lease/authoritative check theo contract.
4. `freshUntil`/`staleUntil` phải đi cùng payload gốc, không được reset sang `now + TTL` khi copy namespace.
5. Cache key `key` ở đây phải chứa hoặc được bảo đảm có tenant/variant scope; nội bộ adapter phải xác minh value scope.

Đây là skeleton minh họa quyết định migration, **không phải thư viện production hoàn chỉnh**. Nếu strict read muốn bảo đảm current revision sau một race, reader cần re-evaluate authority/epoch và triển khai transaction/lease tương ứng.

## 14. Dual-write: dùng có kiểm soát, không tự biến thành giao dịch kép

Nếu trong một giai đoạn v2 và v3 đều phải đọc được dữ liệu, có thể cân nhắc dual-write:

```text
Writer/source update:
  DB COMMIT revision N
  -> durable outbox event
  -> invalidate/advance floor in BOTH namespaces
  -> optionally warm v2 and v3 with revision N
```

Không viết vào hai Redis keys rồi tuyên bố chúng atomic. Nếu viết v3 thành công, v2 thất bại, app rollback có thể đọc v2 cũ. Cần:

- Outbox/retry idempotent;
- Generation/revision-aware reads;
- Conditional publish;
- Một khoảng coexistence được giới hạn;
- Tránh phụ thuộc vào việc cả hai keys được cập nhật đồng thời.

### 14.1. Rollback nên là một state machine

```text
Phase 0: v1 read/write namespace v2.
Phase 1: v2 app understands both old/new formats.
Phase 2: v2 reads new, falls back old with guards.
Phase 3: v2 exclusively writes new namespace; v1 still safe?
Phase 4: old read compatibility retired after rollback window.
```

Không đẩy Phase 4 trước khi business/ops chính thức kết thúc rollback window. Nên có feature flags và trạng thái migration rõ, không phụ thuộc vào việc sửa vài environment variables khó hoàn nguyên.

### 14.2. Khi nào không cần dual-write?

Nếu namespace mới có thể cold load an toàn từ source, old pods không cần đọc new entries, và rollback vẫn đọc được old namespace với contract đã kiểm tra, **versioned namespace + bounded warm-up** có thể đơn giản hơn. Dual-write tăng bề mặt lỗi; chỉ dùng khi có lợi ích được đo.

## 15. TTL, freshness và physical retention qua nâng cấp

Một entry có thể chứa:

```text
sourceCommittedAt
loadedAt
freshUntil
staleUntil
Redis physical TTL
```

Đổi Redis TTL từ 30 giây lên 10 phút không có nghĩa business cho phép price stale 10 phút. Nếu đọc old entry rồi republish sang key mới với 10 phút mà `freshUntil` đã qua, hệ thống có thể giữ sai phiên bản lâu hơn.

### 15.1. Giữ hard deadline trong payload

Một cache response hợp lệ phải kiểm tra:

```text
currentTime < staleUntil
tenant/resource/schema/epoch valid
revision >= required minimum (if known)
endpoint policy permits stale if freshUntil passed
```

Thời gian Redis TTL nên đủ để giữ stale fallback khi cần, nhưng không thay `freshUntil`/`staleUntil`. Redis expiration không được dùng như bằng chứng duy nhất về giá/ACL hiện hành.

### 15.2. TTL giảm đột ngột làm thay đổi load

Giảm TTL từ 30 phút xuống 30 giây có thể tăng miss và source QPS ngay cả khi Redis server khỏe. Trước nâng phải tính:

```text
Origin QPS ~= total RPS × L1 miss ratio × L2 miss ratio
```

Đây là xấp xỉ; không tính negative cache, hot-key reuse, stampede, retries và per-tenant skew. Dùng load test, source active requests, latency/queue và safety headroom thay cho dự đoán duy nhất bằng công thức.

### 15.3. Tránh synchronized expiration

Khi đổi namespace cho 1 triệu keys trong một batch, chúng có thể cùng TTL và expire đồng loạt sau 10 phút. Dùng TTL jitter theo domain và workload, bounded refresh, phân bố warm-up; không dùng jitter để kéo dài hard business validity.

## 16. Negative cache và null semantics trong rollout

Một version thay đổi cách cache `Optional.empty()`/`null` có thể gây bug tinh vi:

```text
v1:
  NOT_FOUND marker TTL = 3 seconds

v2:
  cache null values = true, TTL = 5 minutes

Source:
  record is created at t+5 seconds.

v2:
  continues returning empty from cache for minutes.
```

Test:

1. Confirmed source NOT_FOUND có được cache không, TTL bao lâu?
2. Redis timeout/DB timeout được phân loại UNKNOWN, **không cache như NOT_FOUND**.
3. Entity tạo mới có event invalidation negative marker không?
4. Marker có tenant/variant scope đúng không?
5. V1/V2 hỗ trợ đọc marker cũ mà không coi là object thật?

Không coi negative caching là giải pháp tốc độ đơn thuần. Một empty result stale có thể gây sai workflow quan trọng dù không rò dữ liệu.

## 17. Revision floor, generation và stale loader trong lúc upgrade

Khi old/new app cùng chạy, một loader cũ có thể nạp revision N trước writer commit N+1, rồi ghi cache sau invalidation:

```mermaid
sequenceDiagram
    participant Old as Old pod loader
    participant DB as DB source
    participant W as Writer
    participant New as New pod
    participant R as Redis
    Old->>DB: Load K -> revision 17
    DB-->>Old: Payload rev=17
    W->>DB: COMMIT revision 18
    W->>R: Publish floor=18
    New->>R: Read floor 18
    Old->>R: Try SET cache rev=17
    Note over R: Unconditional SET sẽ hồi sinh stale state
```

Cần **fencing** bằng revision/epoch/generation ở điểm publish. Nếu v1 client không hỗ trợ conditional publish mà vẫn cùng ghi key mới, không thể coi rollout safe chỉ vì v2 đã có guard. Có thể:

- Cho old app chỉ ghi namespace cũ;
- Tách new namespace trước khi nâng;
- Thêm compare-and-publish vào v1 ở một release chuẩn bị;
- Chặn writes trực tiếp từ old clients ở boundary Redis nếu kiến trúc cho phép;
- Hoặc chọn maintenance cutover có kế hoạch rõ.

### 17.1. Nguồn floor cần có authority

Nếu `knownFloor=18` chỉ là một Redis key mất/lùi sau failover, việc check cached revision 17 vẫn có thể bỏ sót stale. Với strict endpoint, cần durable floor/outbox replay hoặc authoritative version verification. **Một counter detected=0 không chứng minh có đủ bằng chứng để phát hiện.**

### 17.2. Epoch khi đổi source/database

Nếu migrate sang DB mới và revision sequence reset, cần `epoch`. Không trừ `revision 1` của epoch 2 với `revision 999` của epoch 1; invalidate hoặc migrate theo contract, không chọn số lớn hơn để coi là mới.

### 17.3. Vì sao một Redis Lua test có giá trị?

Khi Redis có floor và snapshot keys cùng slot, atomic compare-and-put có thể thực hiện bằng server-side Lua hoặc cơ chế CAS phù hợp. Test với Redis thật và concurrency controlled pause. Nếu Redis Cluster, các keys trong script phải tuân hash-slot constraints.

## 18. Invalidation nhiều pod và tương thích event schema

Khi nâng cùng lúc Spring Cache adapter và event handler, cần xem:

- Event old producer/new consumer và new producer/old consumer có cùng hiểu `PriceChanged` không?
- Event có tenant/resource/variant, revision/epoch hay chỉ ID?
- Old consumer biết xóa cả namespace mới không?
- New consumer có replay được event cũ?
- Duplicate/out-of-order events có làm floor giảm không?
- Pod offline có durable catch-up hay chỉ Redis Pub/Sub?

### 18.1. Pub/Sub không phải durable replay

Redis Pub/Sub thông thường không lưu event cho subscriber offline. Nếu pod đang restart trong upgrade, nó có thể miss invalidation; Caffeine L1 có thể giữ stale. Khi strict freshness, cần TTL/hard validity và revision guard hoặc nguồn event bền có replay/reconcile.

### 18.2. Event compatibility là một schema migration khác

```json
{
  "eventType": "PriceChanged",
  "eventSchemaVersion": 2,
  "tenantId": "tenant-A",
  "sku": "SKU-42",
  "priceList": "retail-vn",
  "sourceEpoch": 2,
  "revision": 18
}
```

New consumer phải xử lý event v1 thiếu `priceList` theo chính sách rõ hoặc quarantine/reconcile, không tự mặc định mọi event là retail. Old consumer không hiểu field new có thể ignore, nhưng nếu new field thay event semantics, ignore có thể làm cache sai.

### 18.3. Không cần xóa raw data nếu chỉ ACL thay đổi?

Data cache và permission decision cache có vòng đời khác nhau. Một role revoke phải invalidate/revalidate cached ALLOW và personalized responses theo revocation contract; không nhất thiết flush mọi raw invoice snapshot nếu authorization luôn ở boundary. Trong upgrade, **đừng gộp event invalidation của mọi domain thành một TTL policy**.

## 19. Hai tầng Caffeine L1 và Redis L2 trong thời gian trộn phiên bản

Trong triển khai 50% v1, 50% v2:

```mermaid
flowchart LR
    LB["Load balancer"] --> P1["Pod v1: Caffeine L1 old DTO"]
    LB --> P2["Pod v2: Caffeine L1 new DTO"]
    P1 --> R1["Redis L2 shared"]
    P2 --> R1
    R1 --> DB["Database source"]
    W["Writer + events"] --> DB
    W --> F["Revision floor/invalidation"]
    F --> P1
    F --> P2
    F --> R1
```

Phân tích phải làm rõ:

1. Old/new pods có dùng **cùng key namespace** không?
2. Old/new DTO serializers có đọc chéo không?
3. L1 hit có được kiểm tra freshness/revision/tenant trước khi trả không?
4. Redis L2 bị timeout thì pod có dùng stale L1 theo business policy không?
5. Event đến Pod v1 và v2 có cùng interpretation không?
6. Client upgrade có gây thay đổi load/connection usage không?
7. Mỗi pod có health/readiness thật hay chỉ check process còn chạy?

### 19.1. Caffeine L1 là state theo JVM

Evict Redis L2 không tự xóa L1 của mỗi pod. Khi rollout, pod mới thường có L1 lạnh, pod cũ còn entries. Aggregate hit ratio có thể nhìn bình thường dù một vài pods giữ stale; cần xem **per-pod L1 hit/miss, stale rejection và event lag**.

### 19.2. Không để L1 làm thay đổi semantics của v2

Giả sử v2 thêm `minRevision=18` vào API; v1 vẫn nhận request không kiểm tra revision. Nếu load balancer phân phối ngẫu nhiên, cùng client có thể gặp kết quả không nhất quán. Rollout feature cần **route/compatibility gate** hoặc chuẩn bị v1 có thể đáp ứng minimum semantics trước khi bật v2 yêu cầu strict.

### 19.3. Caffeine refresh không thể biến event thành transaction

Một L1 refresh có thể chạy sau event floor update nhưng loader dùng read replica còn lag; nếu đưa vào L1 mà không so floor sẽ ghi bản cũ. Test deadline, cache-aside loader version guard và per-key single-flight trong lúc upgrade.

## 20. Năng lực nguồn khi cache lạnh: sizing trước rollout

Trước khi đổi key schema hoặc scale Redis, phải tính source capacity:

```text
Baseline:
  API RPS                      = 15.000
  L1 hit                      = 50%
  Redis hit on L1 misses       = 90%
  Source QPS                   = 15.000 × 0,5 × 0,1
                              = 750 loads/s

After new namespace:
  Redis hit on L1 misses       = 0%
  Source QPS                   = 15.000 × 0,5
                              = 7.500 loads/s

Amplification                 = 10×
```

Đó là ví dụ đơn giản, chưa tính request retries, hot-key single-flight, background jobs, read replicas hay uneven key distribution. **Không dùng con số này làm thay thế load test.**

### 20.1. Concurrency và Little’s Law

\[
L \approx \lambda W
\]

Nếu nguồn nhận 2.000 loads/s và mỗi load trung bình 150 ms:

```text
Expected average in-flight loads:
  2.000 × 0,15 = 300
```

Nếu connection pool chỉ 80 và DB safe active queries 100, hệ sẽ queue/timeout. Giới hạn in-flight và QPS phải dựa trên năng lực nguồn, không chỉ CPU app.

### 20.2. Biện pháp bảo vệ khi warm-up

- Canary traffic từ nhỏ lên lớn theo load;
- Không restart tất cả pods đồng thời;
- Warm hot-set theo quota, ưu tiên những keys thực có traffic;
- Dùng single-flight cho hot key, nhưng vẫn giới hạn tổng distinct-key loads;
- TTL jitter để tránh đồng loạt hết hạn;
- Có retry budget, circuit breaker và load shedding;
- Giữ old cache namespace trong rollback window nếu phù hợp;
- Theo dõi DB p99/pool wait, Redis memory/latency và source QPS theo pod.

### 20.3. Safety margin

DB source vừa phục vụ production traffic bình thường vừa phục vụ warm-up; quota warm-up phải dùng **phần headroom có thật**, có thể tạm dừng khi source latency/pool wait tăng. Không chạy background preload toàn bảng chỉ vì một cache region đổi tên.

## 21. Bộ kiểm thử trước nâng: không phải một smoke test PING

Chia test thành các mức:

| Cấp | Môi trường | Cần chứng minh |
| --- | --- | --- |
| Unit | Fake clock/cache abstraction | Key, freshness, version/tenant policy |
| Redis integration | Redis thật qua Testcontainers | Serialization, TTL, connection, Lua, commands |
| Mixed-version contract | V1 writer/V2 reader và ngược lại | Wire/read compatibility và rollback |
| Spring component | Spring-managed proxies/CacheManager | `@Cacheable`/`@CacheEvict`/auth boundary hoạt động |
| Multi-pod + events | ≥2 L1 độc lập, Redis L2, outbox | Missed/out-of-order events và version guard |
| Topology | Sentinel/Cluster/replica phù hợp | Failover, redirects, replication lag, TLS/ACL |
| Load/fault | Fault-injection riêng, traffic mẫu | Latency, capacity, recovery và bounded fallback |
| Canary production | Lưu lượng thật, guardrails | Tác động user và source dưới rollout |

Một Redis standalone Testcontainers test **không** chứng minh Sentinel failover hay Cluster hash slots. Một mocked RedisTemplate test **không** chứng minh serializer/TTL trên Redis thật.

### 21.1. Ghi baseline trước thay đổi

Các số liệu tối thiểu:

```text
API p50/p95/p99 and error/timeout
Caffeine L1 hit/miss, size, evictions per pod
Redis L2 hit/miss, command latency, pool wait
Source DB QPS, p99 query time, pool wait, active loads
Serializer/decode error rate
Cache version mismatch detected/rejected/served
Stale age, invalidation lag, revision floor propagation
Outbox oldest pending age, consumer health
Memory used/maxmemory, fragmentation, eviction, replica lag
Retry amplification, circuit states, source rejected loads
```

Không đổi metric names/labels đồng thời mà không có bridge/dashboards, nếu không trước/sau sẽ không so được.

### 21.2. Old/new byte fixtures

Nếu v1 còn trong production, cần thu được **synthetic fixture từ serializer v1**:

```text
V1 writes synthetic old value
V2 decodes old value correctly, or intentionally misses safely
V2 writes new value
V1 decodes new value if rollback/coexistence requires
Unknown schema does not silently become valid empty/default object
```

Không dùng raw production cache payload chứa PII để tạo fixtures nếu không có quy trình bảo vệ dữ liệu.

## 22. Testcontainers: chứng minh Redis behavior với host/port động

Ví dụ integration test skeleton với JUnit 5, Spring Boot 3.x và Redis standalone:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Duration;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
@SpringBootTest
class RedisUpgradeIT {
    @Container
    static final GenericContainer<?> REDIS =
        new GenericContainer<>(
            DockerImageName.parse("redis:7.4-alpine"))
            .withExposedPorts(6379);

    @DynamicPropertySource
    static void redisProps(DynamicPropertyRegistry props) {
        props.add("spring.data.redis.host", REDIS::getHost);
        props.add("spring.data.redis.port",
            () -> REDIS.getMappedPort(6379));
    }

    @Autowired StringRedisTemplate redis;

    @Test
    void readsDataAndPreservesExpiration() {
        String key = "it:upgrade:" + UUID.randomUUID();
        try {
            redis.opsForValue().set(key, "revision=18",
                Duration.ofSeconds(30));
            assertEquals("revision=18", redis.opsForValue().get(key));
            Long remaining = redis.getExpire(key);
            assertNotNull(remaining);
            assertTrue(remaining > 0 && remaining <= 30);
        } finally {
            redis.delete(key);
        }
    }
}
```

Đây là **smoke/integration skeleton**, chưa phải kiểm chứng upgrade compatibility. Image tag nên được pin/duyệt; bản kiểm thử thật cần matrix old/new Redis server/client, serializer, cache manager và topology phù hợp. `@SpringBootTest` cần một Spring Boot configuration để discover. Test này yêu cầu Docker/container runtime; nếu CI không hỗ trợ, phải báo suite bị blocked chứ không đổi sang mock rồi gọi là passed.

### 22.1. Không cố test TTL chính xác từng millisecond

Redis TTL chạy theo đồng hồ Redis và scheduling thực. Unit test business deadline với `Clock.fixed`; integration test xác nhận key có expire và eventually absent với timeout/tolerance. Không dùng `Thread.sleep(TTL)` rồi assert tại đúng boundary.

### 22.2. Đừng dùng cùng container với production

Host lấy từ `getHost/getMappedPort`, unique key namespace và cleanup theo test ownership. Không dùng `FLUSHALL` nếu chưa chắc container chỉ phục vụ test; một lỗi connection property có thể đưa lệnh xóa sang staging/prod.

### 22.3. Test context/cache lifecycle

Spring TestContext có thể reuse ApplicationContext giữa classes. Một container per-class dừng sau class A nhưng context được reuse ở class B có thể giữ connection factory trỏ tới port đã đóng. Chọn singleton container sống cùng suite hoặc `@DirtiesContext`/context isolation phù hợp; **`@DirtiesContext` không xóa Redis keys**.

## 23. Bộ kiểm thử bắt buộc cho migration schema/key

| Test case | Input | Expected |
| --- | --- | --- |
| V1 read V1 | Old bytes | Baseline pass |
| V2 read V1 | Old bytes | Decode compatible hoặc safe miss |
| V1 read V2 | New bytes | Pass nếu coexist/rollback yêu cầu |
| V2 read V2 | New bytes | Pass |
| Key migration | Same tenant/resource/variant | V2 reads đúng object, không cross-tenant |
| Mismatched tenant | Cache value tenant B, caller A | Reject, không serialize body |
| Old stale entry | Old rev 17, floor 18 | Reject/refresh, không promote |
| Old hard age expired | TTL còn nhưng staleUntil đã qua | Không serve |
| Decode corruption | Malformed JSON/JDK payload | Safe invalidation/fallback, metric |
| Null marker | Old NOT_FOUND, record mới | Revalidation/invalidation đúng |
| Dual-write partial fail | Old write ok, new fail | Không tin hai namespace atomic |
| Rollback after new put | V1 reader sau v2 traffic | Hoạt động theo documented path |
| Event v1/v2 | Old/new event consumers | Correct tenant/variant/revision handling |
| Late loader | Write rev17 after floor18 | Conditional write reject |

### 23.1. Contract tests nên chạy trên cả hai code versions

Không chỉ mock old serializer bằng một JSON tùy ý; nếu có thể, dùng image/test fixture do **v1 code thực** xuất. Một byte-level change có thể không hiện trong DTO equality test nếu test không đi qua Redis protocol.

### 23.2. Chọn semantics fallback thay vì catch-all

```text
Old payload decode failure:
  -> classify serialization error
  -> do not cache error as NOT_FOUND
  -> load source with admission control
  -> optionally write new namespace atomically

Old payload valid but older than required revision:
  -> reject candidate
  -> not an authorized stale response in strict mode
```

Việc catch mọi exception rồi trả `null` có thể làm Redis upgrade trông chỉ như miss spike, che lỗi serializer. Cần separate counters cho decode errors và origin fallbacks.

## 24. Test concurrency và lỗi phân tán trong lúc nâng

Kịch bản điển hình:

```text
Given:
  Old pod has L1 rev=17.
  New pod prepares L2 v3 with rev=17.
  Writer commits rev=18 and publishes floor=18.
  Old loader still finishing a request for rev=17.

When:
  Event rev=18 is delayed to one pod.
  Old loader attempts to fill L2.
  New pod reads with minRevision=18.

Then:
  No accepted publish of rev=17 in protected namespace.
  New pod does not serve rev=17.
  Old pod must obey compatible or isolated policy.
  Metrics record detected/rejected, not fake stale served.
```

### 24.1. Điều khiển race bằng barrier/latch

Đừng hy vọng race tự xảy ra trong 50 lần chạy rồi kết luận an toàn. Dùng controlled source loader pause, confirm writer commit/floor update, rồi resume old loader; assert state và final response.

### 24.2. Test nhiều pods thật sự độc lập

Nếu test A và B dùng cùng một Caffeine instance trong cùng JVM, nó chưa chứng minh pod-level invalidation. Có thể dùng hai Spring contexts với L1 riêng hoặc chạy hai service instances qua Testcontainers/test harness. Chọn mô hình có mức trung thực đủ với topology production.

### 24.3. Redis client timeout có thể là ambiguous write

Một `SET/INCR` trả timeout không bảo đảm lệnh đã không được Redis thực hiện. Khi upgrade client và retry behavior, test idempotency và recovery cho operations có side effects. Redis cache GET retry có thể chấp nhận giới hạn; Redis quota/lock/order mutations cần thiết kế khác.

### 24.4. Test fallbacks theo domain

Public catalog có thể dùng stale trong hard budget khi Redis lỗi; checkout không được commit dựa trên stale price; authorization không được bỏ qua vì policy source timeout. Test sau upgrade phải kiểm tra **response semantics**, không chỉ availability 200.

## 25. Shadow reads và dual-read verification trước switch

Một chiến lược giảm rủi ro: production v1 vẫn là authoritative response path, còn một phần requests chạy v2 decoder/read path **shadow**, không ảnh hưởng kết quả người dùng.

```mermaid
flowchart LR
    R["Request"] --> A["Active v1 response path"]
    R --> B["Shadow v2 verifier (bounded)"]
    A --> RESP["Client response"]
    B --> CMP["Compare schema, tenant, revision, fields"]
    CMP --> M["Shadow mismatch metrics"]
```

Những lưu ý:

- Shadow path phải read-only hoặc chỉ ghi namespace test/new được kiểm soát; không làm double charge/side effects.
- Có QPS/concurrency/time budget riêng, không nhân DB load vượt khả năng.
- Không log raw PII hoặc tokens khi so kết quả.
- Không dùng shadow mismatch trên fields thời gian thực như lastViewedAt nếu contract không yêu cầu so bằng.
- Nếu source thay đổi giữa hai requests, chênh lệch có thể **không phải decoder bug**; so cùng revision/epoch/snapshot.

### 25.1. Shadow sampling không phải strict correctness guard

Nếu chỉ shadow 1% requests và phát hiện 0 lỗi, không thể khẳng định 100% keys compatible. Cần contract fixtures, deterministic integration tests và protection lúc serve. Shadow giúp bổ sung evidence ở lưu lượng thật, không thay việc validate trên mỗi strict read.

### 25.2. Tránh đo trùng từ các retries

Một user request có thể kích hoạt nhiều Redis lookups ở L1/L2 hoặc retries; cần tách `candidate_checks_total`, `shadow_compares_total` và `final_responses_total`. Một mismatch bị chặn trước response không phải “user nhận stale”.

## 26. Canary và progressive rollout: điều kiện tiếp tục/dừng

Rollout nên có từng mốc thực thi:

```text
1. Preflight + tested backups/restore
2. Development Testcontainers old/new matrix
3. Staging topology/fault/load tests
4. Production shadow / read compatibility observations
5. Canary app 1% traffic
6. Canary app 5–10% traffic
7. Expand gradually while checking SLO/DB load
8. Finish cutover only after rollback window decision
```

Các tỷ lệ **chỉ là ví dụ**, không phải threshold mặc định; tốc độ/điều kiện canary phải theo SLO, capacity, business traffic windows và độ dài TTL/event propagation. Một canary có hot keys khác với toàn hệ thống không đại diện đầy đủ.

### 26.1. Gate không chỉ là HTTP error rate

| Gate | Ví dụ tín hiệu |
| --- | --- |
| Correctness | Known-bad served, cross-tenant mismatch, wrong schema/value |
| Compatibility | Decode failures, old/new read mismatch, new namespace writes |
| Freshness | Mismatch rejected, stale age, event lag, floor validity |
| Performance | API p95/p99, Redis command latency, source QPS |
| Capacity | DB pool wait, Redis memory/eviction, connection pool saturation |
| Stability | Retry amplification, circuit breaker, reconnect loops |
| Observability | Metric/scrape coverage và baseline comparability |

Nếu một endpoint strict trả known-bad version hoặc lộ tenant, **ngừng rollout và kích hoạt incident response ngay**, không chờ đủ mẫu để đạt thống kê phần trăm.

### 26.2. Thời gian quan sát phải đủ vòng đời

Nếu TTL 30 phút, chỉ quan sát canary 2 phút có thể bỏ sót expiration storm. Nếu event propagation qua outbox có backlog giờ cao điểm, test chỉ lúc workload thấp chưa đủ. Gate duration cần được chọn để thấy các chu kỳ quan trọng, không theo một con số cố định.

### 26.3. Canary không được làm DB hết headroom

Nếu new namespace cold, 1% canary traffic có thể gửi lượng source queries lớn theo hot keys/tenants. Admission/quota và circuit breaker cần hoạt động **trước khi** mở canary; không đợi DB bão hòa mới thêm giới hạn.

## 27. Rollout infrastructure khác rollout application

Server Redis upgrade và app/library upgrade có thể được thực hiện tách giai đoạn:

```text
Phase A: Application clients support both old/new Redis versions.
Phase B: Redis server/topology upgrade with old app compatibility.
Phase C: Enable new cache schema/behavior behind flags.
Phase D: Roll application v2 gradually.
Phase E: Retire compatibility after rollback window.
```

Đây là **một mẫu chiến lược**, không luôn áp dụng được. Redis vendor có thể yêu cầu khác; Spring data client/version phải tương thích cụ thể. Lợi ích là giảm số thay đổi đồng thời để root cause rõ ràng.

### 27.1. Không đồng thời đổi mọi thứ khi chưa cần

Một commit vừa nâng Redis server, thay client, đổi serializer, TTL, key prefix, topology và metrics có quá nhiều biến; một canary fail khó xác định nguyên nhân. Tách các bước có thể revert, miễn vẫn duy trì compatibility và không kéo dài risk window không kiểm soát.

### 27.2. Giai đoạn mixed server versions

Trong Sentinel/Cluster rolling upgrade, có thể có khoảng old/new Redis nodes cùng tồn tại nếu vendor hỗ trợ. Cần kiểm tra protocol/replication/persistence compatibility theo release notes đúng phiên bản; **không mặc định old Redis đọc được RDB/AOF của new Redis sau downgrade**.

### 27.3. Blue/green Redis namespace không đồng nghĩa blue/green Redis cluster

Tạo namespace `cache:v3` trong cùng Redis cluster chỉ tách keys, không tách server availability/eviction; tạo cluster Redis mới tách hạ tầng nhưng cần migration/routing, network, ACL, consistency, source reconciliation. Đừng dùng hai khái niệm thay thế nhau trong runbook.

## 28. Rollback: đặt điểm không thể quay lui trước khi triển khai

Một rollback plan tốt phải nói rõ **điều gì có thể hoàn nguyên**, **dữ liệu gì đã bị ghi bởi phiên bản mới**, và **mục nào cần forward fix**.

### 28.1. Bốn lớp rollback

| Lớp | Rollback có thể là gì? | Cạm bẫy |
| --- | --- | --- |
| App image | Route traffic về pods v1 | V1 không đọc được JSON/schema mới |
| Cache schema/key | Đổi read order về namespace cũ | Namespace cũ đã stale, missing invalidation |
| Redis server image | Roll server version | RDB/AOF/replication format không downgrade được |
| Topology/security | Quay lại endpoint/ACL/traffic | Clients cũ không discover primary hoặc cert mới |

### 28.2. Không bắt đầu cutover khi rollback chỉ tồn tại trên giấy

Trước rollout phải có một **rollback rehearsal** trong staging có old/new data và event lag thực tế:

```text
V1 writes old namespace.
V2 starts and reads old.
V2 publishes new-format/new-namespace data.
V2 rollout reaches mixed traffic.
Rollback traffic to V1.
V1 continues reading/writing correctly.
No known-bad data served and origin remains within capacity.
```

Nếu V1 không đọc new format mà vẫn bị buộc dùng same key, rollback image sẽ tiếp tục lỗi. Lúc đó rollback cần **khôi phục key namespace/format**, không chỉ `kubectl rollout undo`.

### 28.3. Ba điều kiện cho một rollback an toàn

1. **Reader compatibility:** old app vẫn hiểu hoặc tách biệt new cache data, không silent decode corruption.
2. **Freshness compatibility:** old namespace không được coi là source-of-truth nếu đã mất event/invalidation khi new app chạy.
3. **Capacity:** old app khởi động lại L1 lạnh, Redis namespace cũ có thể cold; DB chịu được origin fallback.

Nếu thiếu một trong ba điều kiện, cần thiết kế **forward fix** hoặc maintenance mode an toàn thay vì ép rollback gây sai dữ liệu.

### 28.4. Đừng rollback Redis server bằng restore snapshot cũ một cách mù quáng

Restore RDB/AOF từ trước change có thể **làm mất writes** trong Redis. Nếu Redis chỉ chứa disposable snapshots, phục hồi từ authoritative DB có thể khả thi; nhưng với session, locks, idempotency, stream/queue hoặc revision floor, rollback state có thể phá correctness. Trước khi rollback, phân loại từng namespace và kế hoạch reconcile.

### 28.5. Feature flags phải có semantics rõ

```text
cache.read.newNamespace = true/false
cache.fallback.oldNamespace = true/false
cache.write.newNamespace = true/false
cache.write.oldNamespace = true/false
cache.enforce.minRevision = always true for strict endpoints
```

Đừng cho phép một kill switch tắt `minRevision` hoặc tenant auth chỉ để hồi hiệu năng. **Flags có thể thay đổi cách truy xuất, không được bỏ invariant nghiệp vụ**.

## 29. Quan sát nâng cấp: đo “đúng” trước “nhanh”

Metrics nên so old và new traffic nhưng có phân loại nguồn dữ liệu:

| Nhóm | Metric | Khi xấu nói lên điều gì? |
| --- | --- | --- |
| API | p50/p95/p99, timeout/error, response outcome | Ảnh hưởng user |
| Cache | L1/L2 hit, miss, eviction, load/refresh | Performance/cache behavior |
| Compatibility | Decode failure, schema/key fallback, old-reader failure | Wire/schema mismatch |
| Correctness | Version mismatch detected/rejected/served, tenant/scope mismatch | Stale/broken boundaries |
| Freshness | Snapshot served age, invalidation lag, minRevision violations | Data chưa được cập nhật đúng |
| Source | DB QPS, p99, pool wait, active loads | Cold-cache amplification |
| Redis | command p95/p99, timeouts, memory, evictions, blocked clients | Server/client overload |
| Topology | Replica lag, failovers, cluster slot health, client reconnects | Distribution issues |
| Events | Outbox backlog/oldest pending age, replay duplicates | Invalidation chưa đến |
| Operations | Canary percent, version distribution, rollback flag state | Mức triển khai thật |

### 29.1. Phân biệt failure và behavior có chủ đích

Ví dụ:

```text
V3 cache decode failure:                 120 events
V2 fallback read successfully:          120 events
Cache candidates rejected as too old:    17 events
Requests served with known-bad version:   0 events
Origin extra loads:                     100 requests
```

Một lỗi decoder đã được fallback có kiểm soát **chưa chắc gây user stale**, nhưng có thể tạo source load và làm rollout chưa đạt. Đếm `decode_failure`, `fallback`, `candidate_rejected`, `response_served` riêng.

### 29.2. Không đợi histogram mới báo lỗi nghiêm trọng

Nếu một request checkout được chốt dựa cached price đã biết sai hoặc một response trả data tenant khác, đó là correctness/security incident. Một lần cũng cần ngừng canary và điều tra theo policy; không dùng trung bình toàn hệ để che.

### 29.3. Metric coverage có thể biến mất khi nâng thư viện

Thay Micrometer/Actuator exporter có thể đổi tên metric hoặc label. Nếu canary dashboard cho thấy số errors về 0 vì **metric không còn xuất hiện**, không kết luận upgrade khỏe. Kiểm tra:

```text
up/scrape health
metrics names/labels actually exported
requests counted on old and new pods
trace sampling coverage
alert queries still select both versions
```

### 29.4. Phân tách labels bounded

```text
service = "catalog-api"
app_version = "v1" | "v2"
cache_region = "price-display" | "catalog"
tier = "l1" | "l2"
outcome = "hit" | "miss" | "error" | "rejected"
verification = "known_floor" | "source_probe"
```

Tránh per-SKU, per-tenantId, full Redis key hoặc bearer token làm metric labels. Đối chiếu một key cụ thể qua protected traces/logs có sampling và retention, không tạo hàng triệu time series.

## 30. Prometheus/PromQL minh họa gate trong canary

Tên metrics giả định sau khi exporter:

```text
cache_decode_failures_total{app_version,region}
cache_response_total{app_version,domain,result}
cache_version_mismatch_served_total{app_version,domain}
cache_migration_fallback_total{app_version,from_schema}
source_load_total{app_version,dependency}
http_server_requests_seconds_bucket{app_version,le}
```

Đây là **custom/illustrative metrics**, không khẳng định tất cả được Spring Boot tự xuất. Kiểm tra tên thật trên exporter trước khi dùng.

### 30.1. Lỗi serializer theo mức lưu lượng v2

```promql
sum(rate(cache_decode_failures_total{
  app_version="v2"
}[5m]))
/
clamp_min(
  sum(rate(cache_response_total{
    app_version="v2"
  }[5m])),
  1e-9
)
```

Mẫu số là **số response attempts**, tử số là **decode failure events**; một response có thể decode fail nhiều lần. Vì vậy đây là “decode failures per response attempt”, không nhất thiết là xác suất response lỗi. Nếu cần xác suất một request bị ảnh hưởng, phải đo request-level counter riêng.

### 30.2. Known-bad served trên strict endpoint

```promql
sum(increase(cache_version_mismatch_served_total{
  app_version="v2",
  domain="checkout"
}[5m])) > 0
```

Với low volume, counter scrape gaps có thể bỏ sót event; cần protected audit/event source bổ sung cho sự cố correctness critical. Không hiểu “counter không tăng” là bảo đảm không tồn tại lỗi.

### 30.3. P99 API latency theo phiên bản

Nếu exporter thực sự dùng histogram `http_server_requests_seconds_bucket` và label `app_version`:

```promql
histogram_quantile(
  0.99,
  sum by (app_version, le) (
    rate(http_server_requests_seconds_bucket[10m])
  )
)
```

P99 yêu cầu đủ mẫu; một canary 1% có sample thấp hoặc traffic mix khác v1 có thể làm so sánh sai. So endpoint/tenant-class/cache region với phân bố workload phù hợp.

### 30.4. Nguồn tải tăng trong lúc cold-cache

```promql
sum(rate(source_load_total{
  dependency="pricing-db"
}[5m]))
```

Theo dõi cả **total QPS** và per-app-version load. Với DB shared bởi nhiều services, nguồn nhận traffic ngoài app này; không chỉ giới hạn per-v2 rồi suy tổng DB còn safe.

## 31. Security và compliance khi nâng cache

Một nâng cấp có thể vô tình làm lộ dữ liệu dù performance không đổi.

### 31.1. Redis ACL/TLS/cert rotation

Nếu chuyển từ non-TLS sang TLS hoặc rotate credentials:

- Test client truststore, hostname verification, SNI khi áp dụng;
- Đảm bảo certs hợp lệ cho all pods old/new trong thời gian coexist;
- Không log Redis passwords/URLs chứa secrets;
- Cân nhắc rotation theo giai đoạn để tránh mass reconnect;
- Test Redis ACL command/key permissions, đặc biệt Lua/SCAN/FLUSH/management endpoints.

Không mặc định Redis connection đã được mã hóa chỉ vì Redis cluster ở private subnet.

### 31.2. Tenant isolation khi đổi key format

```text
Old: product:SKU-42
New: product:tenant-A:SKU-42:currency-VND
```

New schema có tenant không sửa được hoàn toàn nếu fallback đọc old unscoped key và trả dữ liệu tenant B. Phải chỉ dual-read old key khi có bằng chứng tenant/source scope hợp lệ, hoặc **không fallback** đối với data nhạy cảm. Không đánh đổi tenant isolation để tránh source miss.

### 31.3. Authorization phải chạy trên cache hit

Spring Cache `@Cacheable` có thể short-circuit method body. Nếu code kiểm tra quyền đặt bên trong cached method, một thay đổi AOP/proxy/annotation có thể gây bypass. AuthZ ở boundary ngoài cached loader, kiểm thử HIT sau khi revoke và khác tenant, không chỉ MISS.

### 31.4. Data minimization

Đổi serializer có thể vô tình serialize thêm fields private của JPA entity. Dùng cache DTO allowlist, schema review, không log raw payload, kiểm tra backups/Redis snapshots/heap dumps và retention của dữ liệu nhạy cảm. Không xem cache ephemeral là miễn nghĩa vụ privacy/deletion.

### 31.5. Permissions không tự đồng bộ theo TTL data

Một cached invoice revision mới nhất không có nghĩa cached ALLOW policy còn hiện hành. Role/membership revocation có revision/epoch/SLO riêng. Trong outage IAM, strict endpoints không dùng ALLOW stale vô hạn chỉ vì Redis có entry.

## 32. Khả năng phục hồi: Redis chậm trong khi nguồn cũng chậm

Một upgrade Redis client làm command latency tăng từ 5ms lên 300ms, DB đang ở p99 700ms. Nếu code đơn giản “Redis timeout thì gọi DB”, lưu lượng có thể khuếch đại:

```text
RPS                              8.000
L1 hit fraction                  25%
Normal Redis hit on L1 miss      90%
Normal source QPS                8.000 × 0,75 × 0,10 = 600/s
Redis bypass source QPS          8.000 × 0,75 = 6.000/s
Source amplification             10×
```

Nếu DB safe capacity chỉ 1.200 loads/s, chiến lược bypass vô hạn là không an toàn. **Cần nguồn admission cap**, stale fallback có hạn và request deadline chung.

### 32.1. Test timeout budget

```text
requestDeadline = 700ms
redisBudget = 100ms
sourceBudget = remaining after Redis + response reserve
sourceBulkhead = bounded
queueWait = bounded and counted against deadline
```

Không đặt Redis timeout 500ms + DB timeout 800ms rồi nghĩ API có deadline 700ms vẫn đảm bảo. Timeout con phải tính trong deadline tổng, và underlying I/O cần timeout server/driver phù hợp, không chỉ hủy Future ở caller.

### 32.2. Protect origin khi rollback

Rollback app có thể gây restart L1 trên mọi pods, cả Redis v2/v3 namespace bị cold; source DB và outbox phải chịu traffic. Giữ traffic shaping, source limits và load shedding có thể quan trọng hơn việc rollback nhanh về phiên bản cũ.

### 32.3. Readiness/liveness trong cache outage

Không cấu hình liveness fail chỉ vì Redis chậm rồi Kubernetes restart hàng loạt pods, làm mất mọi Caffeine L1. Readiness phản ánh khả năng phục vụ đúng endpoint contract và degrade mode; liveness phản ánh tiến trình còn hoạt động. Health design cần test dưới Redis failure.

## 33. Thực thi nâng hạ tầng có quy trình rollback, không dựa may mắn

Một change plan nên có rõ:

```text
Change ID / owner / approvers
Current Redis server and topology
Target Redis server and topology
Current and target client/framework versions
Current and target key/serializer/TTL semantics
Compatibility matrix and test evidence
Expected cache miss/source QPS impact
SLO / gates / alert owners
Rollout stages and exact switch conditions
Rollback states, compatibility window, capacity plan
Backups and restore test evidence
Security/credential rotation plan
Communication and incident escalation path
```

### 33.1. Trước cửa sổ thay đổi

1. Chốt baseline metrics và runbook hiện tại.
2. Xác minh backup/restore path trong môi trường độc lập; test read compatibility sau restore.
3. Xác minh clients có thể nói chuyện với old/new server versions theo support matrix.
4. Kiểm tra TTL, codec, key schema và mixed app versions.
5. Kiểm tra source DB safe QPS/headroom, giới hạn cold loads.
6. Đảm bảo feature flags/traffic routing thực sự có quyền điều chỉnh khi cần.
7. Xác định điểm không được rollback server/data format mà không restore/reconcile.

### 33.2. Trong cửa sổ thay đổi

1. Mở canary nhỏ, so metrics old/new theo cùng endpoint/workload.
2. Quan sát Redis/DB p99 và saturation trước khi tăng lưu lượng.
3. Kiểm tra serializer errors, version mismatch, stale-served và security invariants.
4. Kiểm tra event propagation khi có writes, không chỉ read-only requests.
5. Nếu có failover/reshard, quan sát cluster health/replica lag/circuit/reconnect.
6. Tạm dừng rollout hoặc rollback theo gate, không chờ mọi pod fail.

### 33.3. Sau khi nâng

1. Quan sát ít nhất một số vòng đời TTL/refresh/write workload quan trọng.
2. Duy trì old/new compatibility trong rollback window đã định.
3. Khi ổn định, giới hạn/retire old keys với selective cleanup và source budget.
4. Cập nhật runbooks, dashboards, incident notes và dependency manifest.
5. Ghi dấu mốc kết thúc rollback window; không xóa old namespace trước khi đạt.

## 34. Một runbook ngắn theo quyết định

```mermaid
flowchart TD
    A["Canary / production upgrade"] --> B{"Known-bad data served / tenant leak?"}
    B -->|Có| I["STOP rollout + security/correctness incident"]
    B -->|Không| C{"API/DB/Redis SLO regressed?"}
    C -->|Không| D{"Metrics coverage and compatibility verified?"}
    C -->|Có| E["Pause traffic increase, activate source protection"]
    E --> F{"Rollback compatibility proven?"}
    F -->|Có| G["Rollback app flags/images and validate"]
    F -->|Không| H["Controlled forward fix / degraded safe mode"]
    D -->|Có| J["Continue staged rollout"]
    D -->|Không| K["Pause: verification blind spot"]
    G --> L["Re-check correctness + source load"]
    H --> L
```

### 34.1. Khi decode errors tăng

```text
Check:
  exact region/key schema
  raw stored format (synthetic/sample protected)
  serializer class and Java DTO version
  old/new writer/reader traffic
  whether errors are mapped to cache misses
  source QPS increase

Action:
  pause canary
  switch to validated dual-reader/new namespace
  keep source load bounded
  do not flush all Redis keys blindly
```

### 34.2. Khi Redis latency/connection errors tăng

```text
Check:
  TLS/ACL/cert/connection factory
  driver retry/pool/acquisition timeouts
  Redis server latency/CPU/memory/eviction
  Cluster MOVED/ASK and topology refresh
  failover/replica lag
  network proxy/AZ congestion

Action:
  stop rollout
  respect request/source budgets
  lower new traffic, allow recovery
  rollback if compatibility-safe
```

### 34.3. Khi data stale tăng

```text
Check:
  outbox oldest pending age, missed events
  L1 per-pod stale candidates
  Redis L2 revision/epoch/floor
  read replica lag
  late loader conditional writes
  TTL/freshUntil/staleUntil migration

Action:
  enforce minRevision and hard validity
  reconcile durable events/floor
  avoid rollback to stale namespace blindly
```

### 34.4. Điều kiện kết thúc sự cố

Không chỉ chờ Redis PING xanh. Phải xác nhận mixed old/new read paths hợp lệ, người dùng không nhận known-bad, source QPS/p99 về ngưỡng an toàn, cache regions ổn định qua vòng TTL và telemetry hoạt động sau thay đổi.

## 35. Game day: cùng lúc đổi serializer và xảy ra Redis failover

Một buổi diễn tập có kiểm soát trên staging/test cluster:

### 35.1. Bối cảnh minh họa

```text
Traffic                      = 8.000 req/s
Spring pods                  = 16
Caffeine L1 hit             = 45%
Redis L2 hit on L1 misses   = 88%
DB safe source loads        = 900 loads/s
Redis deployment            = Sentinel primary + replica

v1:
  cache region = priceV2
  serializer = legacy

v2:
  cache region = priceV3
  serializer = versioned JSON
  dual-reader enabled for approved old payloads
```

Số liệu chỉ là **mô hình bài tập**, không phải sizing mặc định. Normal source load xấp xỉ:

```text
8.000 × (1 - 0,45) × (1 - 0,88)
= 528 loads/s
```

### 35.2. Giai đoạn baseline

1. Nạp giá giả lập cho hai tenants có cùng SKU nhưng các price lists khác nhau.
2. Tạo v1 entries và xác minh v2 dual-reader decode đúng scope.
3. Đo p99 API, Redis command latency, DB QPS, cache hit, source load và event lag.
4. Đảm bảo rollback v2→v1 được thử với v2 new-format writes.
5. Xác nhận strict checkout không chốt giá cũ dù L1/L2 hit.

### 35.3. Bật canary 5%

```text
Start v2 app with readNew=true,
fallbackOld=true,
writeNew=true,
writeOld=false.

Observe:
  new namespace miss rate and DB load
  old schema fallbacks and decode errors
  source QPS / p99 / pool wait
  correctness counters and verification coverage
```

Không tăng lên 25% chỉ vì `http_5xx=0`; decode errors có thể đã bị chuyển thành cache miss và source quá tải chậm.

### 35.4. Tiêm lỗi: Redis primary bị thay đổi và replica chưa đồng bộ

```text
t0: DB primary commits price revision 52.
t1: Redis floor/entry revision 52 exists on old primary.
t2: Replica lag is injected or observed.
t3: Sentinel promotes replica (in test topology).
t4: Redis GET returns old revision 51 or floor unknown.
t5: Old loader tries to publish 51 into v3.
```

Các kiểm tra:

- Reader strict không dùng revision 51 nếu nguồn/caller yêu cầu 52.
- Source verification/known floor thực sự đáng tin; nếu floor không còn, ghi unknown và fail-closed ở strict paths.
- Stale-loader publish bị reject theo conditional write nếu floor/generation có authority.
- Driver reconnect trong bounded deadline, không tạo retry storm.
- Redis/DB loads không vượt safe capacity khi miss rate tăng.

Nếu phiên bản v1 không hỗ trợ conditional publish, phải kiểm tra chiến lược **tách write namespace**, không cho v1 ghi vào key v3.

### 35.5. Tiêm lỗi: decoder mới gặp payload cũ không hợp lệ

```text
V1 stores:
  InvoicePrice with a missing currency field.

V2 expects:
  currency mandatory.

Expected:
  Decode classified as schema incompatibility;
  no implicit currency default that changes business meaning;
  safe fallback/source verification;
  no cross-tenant response or known-bad served.
```

Tăng `decode_failures` là một lỗi compatibility cần xử lý, dù response cuối vẫn 200 từ source.

### 35.6. Diễn tập rollback

1. Dừng tăng v2 traffic.
2. Chuyển read flags về old-compatible mode theo trạng thái đã kiểm chứng.
3. Route về v1 application images **chỉ khi** v1 không đọc nhầm v3 keys.
4. Giữ v3 data nếu cần để forward-fix; không `FLUSHALL`.
5. Reconcile outbox/revision floors trước khi cho v1 strict readers trở lại.
6. Khởi động lại L1 theo nấc, giữ source bulkhead/warm-up quota.
7. Đối chiếu p99, DB QPS, known-bad served và policy correctness sau rollback.

### 35.7. Game-day FAIL conditions

```text
FAIL nếu:
  Cross-tenant data exposed;
  Known-bad checkout price committed;
  v1 cannot rollback after v2 writes despite documented plan;
  L1/Redis revived older revision after invalidation;
  Redis failover causes uncontrolled source load;
  Client retry loop exceeds request deadline;
  Auth/security boundary is bypassed on cache HIT;
  Event backlog/floor loss is hidden by green hit ratio;
  Degraded hard stale bound is exceeded;
  No safe way to stop rollout or isolate affected region.
```

**Một deployment không có 5xx nhưng source DB bị overload hoặc trả giá sai vẫn là FAIL.**

## 36. Thực hành lập kế hoạch nâng cấp một hệ thống đang chạy

### 36.1. Bài toán

Bạn phụ trách API catalog của một nền tảng B2B:

```text
Current:
  24 Spring Boot pods, Caffeine L1, Redis Cluster L2
  Redis L2 stores JSON PriceSnapshot schemaVersion=2
  Key = price:v2:tenant:sku (missing currency)
  TTL = 15 minutes
  Invalidation via Redis Pub/Sub
  DB origin p99 ~ 120ms; safe source QPS = 1.200

Target:
  Spring Boot / Redis client security updates
  Redis server maintenance/rolling upgrade
  PriceSnapshot schemaVersion=3 adds currency and sourceRevision
  Key = price:v3:tenant:sku:currency
  Invalidation via durable outbox/consumer
```

Nhiệm vụ là đề xuất kế hoạch **không để giá giữa các currency dùng nhầm cache**, hạn chế cold source loads, kiểm tra event delivery khi pods restart, cho phép rollback khi lỗi.

### 36.2. Phân rã theo lớp thay đổi

1. **Client/library:** nâng BOM/client trong một release chuẩn bị nhưng giữ serializer/key schema nếu có thể; test timeout/reconnection/metrics.
2. **Redis server/topology:** tiến hành theo Redis vendor-supported rolling path và kiểm tra Cluster slot/replica/failover.
3. **Schema/key:** giới thiệu `price:v3` với currency, revision/epoch guard.
4. **Events:** producer outbox dual-schema hoặc new consumer hỗ trợ old/new events trong coexistence.
5. **Warm-up:** chọn hot SKU/tenant/currency theo traffic thực, admission QPS.
6. **Traffic:** canary v2 ứng dụng từng phần, theo dõi correctness lẫn performance.
7. **Rollback:** giữ v2 namespace và readers tương thích trong window, không rollback vào unscoped price values khi currency chưa được xác nhận.

### 36.3. Vì sao old key thiếu currency không được fallback tùy tiện?

Nếu v2 key `price:v2:tenant-A:SKU-42` chứa giá VND nhưng v3 caller yêu cầu USD, dữ liệu old không thể xác định đúng variant chỉ từ key. Dùng old key làm fallback sẽ tạo **cross-currency data corruption**. Chỉ migrate khi old payload có currency được xác nhận độc lập/đúng tenant; nếu không, load source.

### 36.4. Cold-cache math

Với:

```text
Traffic                 = 10.000 req/s
L1 hit                  = 40%
L2 hit normal           = 90% on L1 misses
Safe source QPS         = 1.200

Normal source QPS:
  10.000 × 0,60 × 0,10 = 600/s

Cold v3 L2:
  10.000 × 0,60 = 6.000/s

Required source protection:
  must bound accepted source work under safe capacity,
  while accounting for other workloads/retries.
```

Nếu 1.200 là capacity **toàn DB**, warm-up không thể dùng hết 1.200 khi các ứng dụng khác đang truy vấn. Cần headroom thực, rate limit, bulkhead và degraded policy.

### 36.5. Deliverables cho change review

```text
1. Baseline and target dependency/Redis manifest
2. Old/new reader-writer compatibility table
3. Migration flags and namespace lifecycle
4. Data-freshness/tenant/currency invariants
5. Test matrix (standalone + Cluster + multi-pod)
6. Canary metrics, thresholds and hold durations
7. Source QPS capacity / warm-up budget
8. Tested rollback with v3 writes and old app
9. Security/TLS/ACL plans and credentials handling
10. Incident/runbook owners and operational sign-off
```

### 36.6. Tiêu chí thành công

| Hạng mục | Tiêu chí |
| --- | --- |
| Data correctness | Đúng tenant/SKU/currency/revision, không known-bad strict served |
| Schema | New reader nhận old valid data theo contract; old app rollback không crash vì new bytes |
| Cache lifecycle | TTL/freshUntil/staleUntil không được gia hạn sai |
| Invalidation | Durable event/catch-up, duplicate/out-of-order không hạ version |
| Infrastructure | Redis Cluster client redirects và node restart an toàn |
| Source | DB QPS/concurrency trong safe budget cả khi cold cache |
| Security | ACL/TLS đúng, không lộ secrets/PII, authorization mỗi protected HIT |
| Observability | Mismatch/coverage/latency/DB load được đo trong canary |
| Rollback | Rehearsal pass, điều kiện không-rollback được viết rõ |

## 37. Những nhầm lẫn phổ biến khi nâng cấp cache

| Nhầm lẫn | Vì sao sai | Điều cần làm |
| --- | --- | --- |
| “Redis PONG nghĩa upgrade thành công.” | Chưa kiểm tra format, TTL, correctness | Test actual read/write/canary |
| “Cache có thể flush nên không cần kế hoạch.” | Miss storm làm source overload | Tính source headroom, warm-up/rate cap |
| “Mọi Redis key đều là cache bỏ được.” | Có sessions/idempotency/locks/queues | Inventory namespace semantics |
| “Rollback image cũng rollback cache format.” | New bytes/key có thể không đọc được | Test old-after-new writes |
| “New reader đọc new value pass là đủ.” | Mixed versions đọc chéo | Test cả 4 writer-reader hướng |
| “Spring Boot BOM update chỉ đổi dependencies.” | Có thể đổi CacheManager defaults/AOP | Integration tests đúng provider |
| “`@Cacheable` method body luôn chạy.” | Hit có thể short-circuit | Boundary tách auth/freshness |
| “Một Redis cache manager tự làm L1/L2.” | Multi-tier cần adapter/manager cụ thể | Test path thực |
| “Caffeine hit=100% tức data fresh.” | Không biết source revision | Revision/age/read outcome metrics |
| “Đổi JSON thành công nghĩa mọi field có nghĩa đúng.” | Currency/enum/default semantics thay | Schema evolution tests |
| “Đổi tên namespace là không có tác động.” | New keys cold, DB QPS spike | Progressive warm-up/source quota |
| “Dual-write là transaction atomic giữa hai keys/DB.” | Partial failure/race | Revision guard, outbox/retry |
| “Dual-read old key nào cũng được.” | Key cũ thiếu tenant/currency variant | Validate scope/schema/floor |
| “Copy old value rồi đặt loadedAt=now sẽ fresh.” | Làm kéo dài hard stale | Giữ original timestamps |
| “Redis physical TTL là business expiration.” | Promo/permission có hard deadline riêng | Check policy metadata |
| “Known floor=18 nghĩa source chắc latest=18.” | Event 19 có thể chưa đến | Evidence level/coverage |
| “Một cached ALLOW còn TTL thì quyền chưa revoke.” | Policy revision độc lập | Auth boundary/revocation contract |
| “Redis DEL là mọi pod hết cache.” | Caffeine L1 độc lập | Per-pod invalidation/version guard |
| “Pub/Sub giữ events cho pods offline.” | Không durable replay | Outbox/stream/reconcile |
| “Loader old không thể overwrite value mới.” | Unconditional SET race | Atomic compare-and-publish |
| “Redis Cluster giống standalone chỉ nhiều nodes.” | Hash slots/redirects/CROSSSLOT | Topology-specific tests |
| “Hash-tag global giúp mọi script chạy tối ưu.” | Hot slot overload | Key distribution/load test |
| “Redis ACK bảo đảm write survive failover.” | Replication async tùy config | Check durability/reconcile |
| “Cập nhật TLS/ACL không cần canary.” | Handshake/credential churn lỗi | Dual credential/rotation test |
| “Default timeout của client không đổi.” | Driver version có thể thay | Explicit config/fault test |
| “Retry Redis GET luôn miễn phí.” | Nhân tải và giữ connection | Retry budget/deadline |
| “Read timeout chứng minh Redis command đã dừng.” | I/O có thể tiếp tục | Driver/server timeout/active work |
| “Canary 2 phút đã đủ cho TTL 1 giờ.” | Chưa thấy expiration behavior | Hold đủ vòng đời quan trọng |
| “HTTP 200 nghĩa no regression.” | Source overload, stale value, auth bugs | User/DB/correctness metrics |
| “No errors metric nghĩa zero errors.” | Exporter/labels đổi, coverage mất | Verify telemetry baseline |
| “Source QPS của pod v2 nhỏ nghĩa DB an toàn.” | DB shared nhiều clients | Aggregate source capacity |
| “Nâng Redis server downgrade tùy ý.” | RDB/AOF/protocol incompatibility | Vendor-supported path + restore test |
| “Tất cả lỗi đều chữa bằng FLUSHALL.” | Xóa floor/session, stampede | Selective and source-safe cleanup |
| “Staging test một pod chứng minh multi-pod.” | L1 state/invalidation phân tán | Nhiều contexts/instances |
| “Backup tồn tại nghĩa restore chắc chạy.” | Format/creds/data mismatch | Rehearsed restore & integrity |
| “Shadow traffic không gây thêm tải.” | Source reads/duplicate effects | Read-only, bounded shadow sampling |
| “Canary 1% đại diện mọi tenant/hot key.” | Skew/mix khác | Stratified evidence và gates |

## 38. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao nâng Redis image thành công và `PING` xanh chưa chứng minh nâng cấp an toàn?

**Câu 2.** Một hệ dùng Redis cho cả cache, distributed locks và idempotency keys. Có được `FLUSHALL` để migrate serializer không?

**Câu 3.** Phân biệt nâng Redis server, nâng Redis client, đổi serializer và đổi key schema.

**Câu 4.** Tại sao rolling deployment cần kiểm tra cả v1-write→v2-read và v2-write→v1-read?

**Câu 5.** Khi nào v2→v1 reader compatibility có thể không bắt buộc?

**Câu 6.** Spring Boot BOM upgrade có thể tác động những thành phần nào ngoài version string?

**Câu 7.** `@Cacheable` có thể bỏ qua phần kiểm tra quyền trong method body ở cache HIT như thế nào?

**Câu 8.** Vì sao Caffeine `recordStats` không đủ để kết luận cache đúng phiên bản?

**Câu 9.** Một DTO JDK-serialized v1 bị thay bằng JSON v2 trong cùng Redis key. Điều gì xảy ra khi rollback app?

**Câu 10.** Versioned namespace giúp tránh điều gì và tạo ra rủi ro tải gì?

**Câu 11.** Old price key không có currency; v3 phải xử lý thế nào khi client yêu cầu USD?

**Câu 12.** Vì sao dual-read không được copy old value vào new key với `loadedAt=now`?

**Câu 13.** Redis TTL còn 300 giây có chứng minh giá khuyến mãi vẫn được phép hiển thị không?

**Câu 14.** Vì sao dual-write v2/v3 không được coi là transaction atomic?

**Câu 15.** Một old loader ghi revision 17 sau khi event đã nâng floor 18. Cần gì?

**Câu 16.** Floor revision 18 nằm trong Redis bị mất khi failover. Check cached revision 18 với floor mặc định 0 có đủ chứng minh latest không?

**Câu 17.** Redis Pub/Sub có replay invalidation event cho pod offline không?

**Câu 18.** Vì sao xóa Redis L2 không tự invalidate mọi Caffeine L1?

**Câu 19.** Một pod mới cold L1 và L2 namespace mới trống. Tính năng bảo vệ nguồn tối thiểu là gì?

**Câu 20.** Từ 8.000 RPS, L1 hit 50%, Redis hit 90%, source QPS xấp xỉ bao nhiêu? Nếu Redis hit về 0 thì bao nhiêu?

**Câu 21.** Redis Cluster khác standalone ở chỗ nào liên quan multi-key Lua?

**Câu 22.** Vì sao `{global}` hash tag dùng cho mọi key có thể gây hại?

**Câu 23.** Khi nâng Redis Sentinel, test nào chứng minh client reconnect đủ tốt?

**Câu 24.** Redis primary trả ACK nhưng failover sau đó mất một write, có mâu thuẫn với replication async không?

**Câu 25.** Redis GET timeout có thể bị coi là cache miss rồi negative-cache không?

**Câu 26.** Tại sao một `Future.cancel(true)` không chứng minh Redis/DB công việc phía server đã dừng?

**Câu 27.** “Shadow reads không ảnh hưởng user” có đồng nghĩa không tăng tải nguồn và không cần bảo mật không?

**Câu 28.** Trong canary, decode failures tăng nhưng HTTP 200 không đổi. Có nên tăng lưu lượng ngay?

**Câu 29.** Vì sao cần quan sát canary đủ các vòng TTL/refresh và không chỉ hai phút đầu?

**Câu 30.** Một canary không có metric mismatch nào; cần kiểm tra gì trước khi kết luận không có lỗi?

**Câu 31.** Vì sao rollback image về v1 có thể không khôi phục được hệ?

**Câu 32.** Một Redis RDB được tạo bởi server mới có thể restore trên server cũ không?

**Câu 33.** Tại sao phải tách rollback app, key schema, Redis server và topology?

**Câu 34.** Nếu v2 có key namespace mới nhưng v1 có thể đọc old keys, rollback lúc source đã đổi cần kiểm tra gì?

**Câu 35.** Việc nâng TLS/ACL Redis có thể gây outage thế nào dù payload/schema không đổi?

**Câu 36.** “Known-bad served = 0” chứng minh mọi response là latest DB không?

**Câu 37.** Vì sao một lỗi cross-tenant duy nhất có thể khiến dừng rollout ngay dù tỷ lệ rất nhỏ?

**Câu 38.** Vì sao giảm TTL trong rollout có thể làm tăng DB QPS ngay cả khi Redis khỏe?

**Câu 39.** Một query cache hit nhưng query result IDs đã cũ, entity L2 lại mới. Có thể coi query fresh không?

**Câu 40.** Những bằng chứng nào phải có để kết luận upgrade hoàn thành và kết thúc rollback window?

### Đáp án gợi ý

1. PING chỉ chứng minh Redis trả một command đơn giản, chưa kiểm chứng serializer/TTL/invalidation/freshness/DB load/rollback.
2. Không. Các keys không thuần disposable cache; cần inventory và migration theo từng namespace/state semantics.
3. Server đổi runtime/topology/protocol; client đổi connection/retry API; serializer đổi bytes; key schema đổi lookup scope/miss pattern.
4. Old/new pods coexist và rollback có thể khiến một reader gặp dữ liệu do writer phiên bản khác tạo.
5. Khi có cutover/maintenance được phê duyệt không còn old readers và rollback contract được thay bằng kế hoạch khác, rủi ro đã được chấp nhận.
6. Spring Data Redis/Lettuce resolution, CacheManager/provider defaults, TTL/key/serializer, proxy/annotation semantics, Actuator metrics.
7. Cache interceptor có thể trả cached value trực tiếp mà không chạy method body; cần authorization boundary riêng.
8. Caffeine stats đo hit/miss/eviction/load chứ không biết source revision/tenant policy/hard validity.
9. Old app có thể không decode JSON v2, làm rollback image gây lỗi hoặc source miss storm.
10. Tách incompatible bytes/old readers; nhưng tạo cold keyspace và DB/source amplification.
11. Chỉ fallback old khi xác định được đúng currency/tenant/variant; nếu không, authoritative load thay vì coi bất kỳ old value hợp lệ.
12. Copy không làm thay đổi lúc source commit/độ mới thật; reset loadedAt/freshUntil có thể kéo dài stale sai.
13. Không. Redis TTL là thời gian lưu vật lý, business validUntil và revision cần check riêng.
14. Hai writes có thể thành công/thất bại từng phần, ngoài DB transaction; cần outbox/retry/revision guards.
15. Atomic conditional publish/fencing theo epoch/floor; nếu old client không hỗ trợ, tách namespace/không cho old ghi new keys.
16. Không. Floor mất/không đáng tin không chứng minh cache đạt latest; strict path revalidate/fail-closed.
17. Không. Redis Pub/Sub thông thường không lưu message cho subscriber offline.
18. L1 là cache local theo JVM; cần event/revalidation/version guard ở mỗi pod.
19. Bounded source QPS/concurrency, queue, single-flight hot keys, jitter/prewarm theo headroom và load shedding.
20. Normal = 8.000×0,5×0,1 = 400 loads/s; Redis hit 0 thì 4.000 loads/s (mô hình đơn giản).
21. Cluster có hash slots và multi-key scripts yêu cầu keys cùng slot; còn redirects/topology changes.
22. Tập trung nhiều keys/hot traffic vào một slot/node, mất lợi ích shard distribution.
23. Cô lập primary trong topology Sentinel test, quan sát promotion, client discovery/reconnect, deadlines và data/version correctness.
24. Không. Async replica có thể chưa nhận write khi primary mất; cần durability/authority reconciliation.
25. Không. Timeout là UNKNOWN, không chứng minh key absent; negative caching cần confirmed missing.
26. Caller hết chờ không tự làm Redis command/DB SQL dừng; kiểm tra driver/server timeout, active work và permits.
27. Không. Shadow có thể tăng source QPS, làm side effects nếu code sai và tạo logging/data exposure; cần read-only/budget/privacy.
28. Không. Fallback có thể che lỗi bằng source load, cần dừng/xác minh compatibility và capacity trước.
29. Có thể có expiration storms, refresh races, event lag hoặc memory pressure chỉ xuất hiện sau nhiều chu kỳ.
30. Kiểm tra metric exporter/scrape, label queries, verification coverage và có thật requests được instrument.
31. Old app có thể không đọc new bytes, old namespace stale, L1 cold hoặc Redis server persistence đã đổi.
32. Không mặc định. Kiểm tra vendor-supported downgrade/persistence compatibility và restore rehearsal.
33. Mỗi lớp có state/compatibility/rollback path và điều kiện không thể đảo ngược khác nhau.
34. Old namespace có còn được invalidate/đáp ứng minRevision không; source load khi cold, quyền/variant và business hard age.
35. Client handshake/cert/SNI/credentials/ACL commands có thể bị từ chối; cần staged rotation và test.
36. Không. Reference có thể chỉ là known floor trễ; cần authoritative verification/coverage theo SLO.
37. Cross-tenant exposure là security incident, mức độ nghiêm trọng không theo trung bình error rate.
38. Keys expire thường xuyên hơn, cache misses/source loads tăng, thêm stampede dưới load.
39. Không. Query result membership/order cần invalidation theo query dependencies, entity latest không sửa danh sách.
40. Đủ baseline/canary theo workload, compatibility/serializer/key tests, correct response/lag metrics, DB capacity, rollback rehearsal, backup/restore và sign-off trách nhiệm.

## 39. Checklist production cho một đợt nâng cấp cache

### 39.1. Scope và ownership

- [ ] Đã xác định phạm vi: Redis server, topology, client, Spring Cache, Caffeine, serializer, key schema hay toàn bộ.
- [ ] Có owner, approvers, change window, communication và incident contact.
- [ ] Đã phân loại Redis namespaces: disposable cache hay state cần retention/durability.
- [ ] Biết nguồn dữ liệu có thẩm quyền cho từng cache region và chính sách stale/TTL.
- [ ] Đã mô tả strict correctness invariants cho checkout, quota/inventory và authorization.
- [ ] Không tự lấy cache hit rate/HTTP 200 làm bảo đảm tính đúng đắn.

### 39.2. Compatibility và dữ liệu

- [ ] Có dependency manifest: Redis server, Spring Boot BOM, Redis client, Jackson, Caffeine, JDK và relevant modules.
- [ ] Đã đối chiếu upgrade path, release notes và support matrix của các phiên bản thật.
- [ ] V1→V1, V1→V2, V2→V1, V2→V2 producer-reader tests đã chạy theo coexistence/rollback contract.
- [ ] DTO/schema có version; decoder xử lý old/new/unknown fields theo semantics, không silent corruption.
- [ ] Key có tenant/resource/locale/currency/variant/generation đủ scope và canonical encoding.
- [ ] Old namespace fallback chỉ dùng khi scope/epoch/revision/hard validity hợp lệ.
- [ ] SourceCommittedAt/loadedAt/freshUntil/staleUntil không bị reset sai trong migration.
- [ ] Negative caching không biến timeout/exception thành confirmed NOT_FOUND.
- [ ] Có strategy dual-read/dual-write hoặc versioned namespace rõ, không giả atomic xuyên hai keys.
- [ ] New writes không khiến old app crash khi rollback; nếu không đáp ứng, có safe cutover/forward-fix plan.

### 39.3. Correctness và invalidation

- [ ] Cache publish có guard chống stale-loader regression khi cần; old pods không thể ghi đè new namespace sai.
- [ ] Revision floors/epochs có nguồn đủ tin cậy, không tự giảm khi Redis failover.
- [ ] Outbox/event schema old/new compatible hoặc có migration/replay policy.
- [ ] Events duplicate/out-of-order được xử lý idempotent và không hạ floor.
- [ ] Pods offline/restart không tiếp tục phục vụ cached L1 stale trái hard policy.
- [ ] Spring `@Cacheable` không bypass authorization ở protected HIT.
- [ ] Stale fallback chỉ được dùng ở domain cho phép; strict endpoints không commit từ known-bad.
- [ ] Query cache và entity cache được test riêng theo dependency/source update semantics.
- [ ] Cross-tenant/cross-currency mismatch được xử lý như correctness/security incident.

### 39.4. Redis server/client và security

- [ ] Redis server backup **đã restore thử** với format/config mục tiêu; downgrade assumptions được xác minh.
- [ ] Persistence/AOF/RDB/module/script compatibility được kiểm tra nếu dùng.
- [ ] Standalone/Sentinel/Cluster tests tương ứng production topology đã chạy.
- [ ] Redis Cluster hash-slot/multi-key Lua/redirects và Sentinel failover/client reconnection được test nếu áp dụng.
- [ ] Replication lag/failover rollback có reconciliation cho revision floor/critical state.
- [ ] Client connect/command/pool timeout và retry budgets explicit; không dùng defaults chưa kiểm chứng.
- [ ] TLS/ACL/auth/cert rotation có kế hoạch coexistence, không log secrets.
- [ ] Memory/maxmemory/evictions/fragmentation/disk/AOF rewrite headroom đủ cho thay đổi.
- [ ] Redis hoặc cache region không bị `FLUSHALL` khi chưa đánh giá nguồn tải và state không-disposable.

### 39.5. Hiệu năng và capacity

- [ ] Có baseline p95/p99 API, Redis commands, DB queries, memory, hit/miss per tier/pod.
- [ ] Ước lượng cold-cache amplification và load test bằng phân bố hot keys/variants thực tế.
- [ ] Source QPS/concurrency/queue có admission cap dưới capacity an toàn toàn hệ thống.
- [ ] Caffeine L1 cold start/refresh, Redis L2 namespace switch và TTL synchronized expiration đã test.
- [ ] Warm-up có quota riêng, có thể tạm dừng khi DB pool wait tăng.
- [ ] Single-flight hot keys đi cùng global limit cho distinct-key loaders.
- [ ] Retry amplification, circuit breaker và degraded behavior được test khi Redis/source cùng chậm.
- [ ] Liveness/readiness không tạo restart storm xóa L1 ngay lúc Redis outage.

### 39.6. Test, quan sát và canary

- [ ] Unit key/expiry/revision tests pass, dùng fake clock đúng chỗ.
- [ ] Redis integration test thật qua Testcontainers hoặc test instance riêng, không chỉ mock.
- [ ] Mixed old/new serializer/key tests pass, bao gồm corrupted/unknown schema.
- [ ] Spring Cache proxy/CacheManager provider/invalidation tests pass trên app context thật.
- [ ] Multi-pod L1/outbox replay and late-loader fault tests pass.
- [ ] Cluster/Sentinel/TLS/ACL tests pass khi topology/security production yêu cầu.
- [ ] Shadow read nếu dùng có bounded QPS và chỉ đọc, có privacy controls.
- [ ] Canary gates có metrics correctness, freshness, decode failures, source QPS, API latency.
- [ ] Prometheus/Actuator/Micrometer/OTel coverage giữa hai versions được xác minh.
- [ ] Alert ở strict known-bad/cross-tenant hoạt động, không đợi tỷ lệ lớn.
- [ ] Canary hold period đủ để thấy TTL, refresh, write/invalidation và peak traffic.

### 39.7. Rollback, recovery và bàn giao

- [ ] Rollback app/config/key schema đã được **rehearsed** sau v2 đã ghi new data.
- [ ] Redis server downgrade/restore chỉ nằm trong kế hoạch khi thực sự supported.
- [ ] Cơ chế stale source reconciliation sau rollback được xác minh.
- [ ] Không xóa old namespace trước khi rollback window kết thúc.
- [ ] Có tiêu chí pause/stop/rollback/forward-fix với người ra quyết định.
- [ ] Có runbook cho decode failure, Redis timeout, event lag, DB overload và security violation.
- [ ] Khi hoàn tất, SLO/source capacity/freshness được chứng minh, không chỉ deployment xanh.
- [ ] Đã ghi post-change review, version manifest, dashboard/runbook changes và owners.
- [ ] Bài học Step 4 này **chưa phải** vòng Content QA/refactor học thuật hoặc xuất quiz/case study; các bước đó do Prime điều phối sau.

## 40. Kết luận: nâng cấp có kiểm chứng là bảo vệ hành vi của hệ thống qua thời gian

Một nâng cấp cache có thể được tóm tắt bằng chuỗi quyết định:

```mermaid
flowchart TD
    A["Chốt invariant và baseline"] --> B["Inventory server/client/schema/key/topology"]
    B --> C["Ma trận tương thích old/new và rollback"]
    C --> D["Test Redis thật, Spring Cache, đa pod/fault"]
    D --> E{"Khả năng hỗ trợ và capacity đủ?"}
    E -->|Không| F["Thiết kế lại migration/rollback/quotas"]
    F --> C
    E -->|Có| G["Shadow/canary với metrics coverage"]
    G --> H{"Correctness + SLO + source budget đạt?"}
    H -->|Không| I["Pause / stop / safe rollback or forward-fix"]
    H -->|Có| J["Rollout theo nấc + quan sát đủ TTL cycles"]
    J --> K["Kết thúc rollback window + cleanup theo scope"]
```

Trong module **DATA_CACHING**, Caffeine, Redis và Spring Cache được sử dụng để giảm độ trễ, giảm tải dữ liệu nguồn và nâng năng lực hệ thống. Nhưng mọi lần thay image Redis, version Lettuce/Jedis, Spring Boot/Caffeine, serializer hoặc cache key đều có khả năng tạo **cold miss storm, stale fill, sai namespace, mismatch format, lỗi bảo mật hoặc rollback không thực hiện được**.

Những nguyên tắc cần giữ:

1. **Thiết kế từ bất biến:** không bỏ authorization/tenant/version/hard stale guard để đạt cache hit rate.
2. **Kiểm chứng old/new coexistence:** v2 đọc old và v1 rollback sau new writes phải được thử, không chỉ build pass.
3. **Chọn migration theo dữ liệu:** versioned namespace, backward-compatible decoder hoặc dual-read/write với giới hạn và fencing.
4. **Bảo vệ năng lực nguồn:** tính source QPS khi cache lạnh, giới hạn loader concurrency và rollout theo headroom.
5. **Quan sát kết quả thực:** detected, rejected, served/unknown, latency, invalidation lag và source load là các tín hiệu khác nhau.
6. **Thử rollback trước:** backup/restore, image downgrade, key/schema compatibility và event reconciliation đều có điều kiện.
7. **Chọn đúng mức kiểm thử:** Redis standalone cho data/TTL/serializer, Cluster/Sentinel cho failover/topology, Spring integration cho proxy, multi-pod tests cho L1 và outbox.

**Kết luận cốt lõi:** Nâng cấp hạ tầng và thư viện cache có kiểm chứng không kết thúc khi Redis trả `PONG` hoặc tất cả pods đều `Ready`. Nó hoàn thành khi hệ thống đã **chứng minh bằng dữ liệu, kiểm thử và canary** rằng các phiên bản cũ/mới có thể cùng tồn tại hoặc chuyển đổi an toàn, dữ liệu được phục vụ đúng người/đúng phiên bản/đúng hạn, nguồn dữ liệu không bị quá tải khi cache lạnh, và đội vận hành có đường rollback hoặc forward-fix thực sự khả thi khi phát sinh sự cố.
