# Kiểm soát kích thước, kết nối và luồng thực thi của thư viện

> **Chương:** Tích hợp Spring  
> **Module:** `DATA_CACHING`

## 1. Cache giúp nhanh hơn, nhưng vì sao hệ thống vẫn có thể nghẽn?

Một ứng dụng Spring Boot có 12 instance, sử dụng **Caffeine L1** trong từng JVM và **Redis L2** làm cache chia sẻ. Nhóm phát triển thấy tỷ lệ hit tăng từ 60% lên 90% sau khi nâng TTL. Tuy nhiên trong một đợt triển khai, hệ thống lại gặp:

- JVM heap tăng nhanh, GC pause kéo dài và API p99 xấu đi.
- Nhiều request cùng chờ connection tới Redis hoặc chờ đáp ứng từ Redis khi mạng lỗi.
- Các task làm mới cache chiếm hết executor, khiến những task quan trọng khác bị chậm.
- Cache lạnh trên nhiều instance làm số loader xuống database tăng vọt.
- Một số response trả đúng khi thử đơn lẻ nhưng timeout hoặc stale khi chịu tải.

Không có mâu thuẫn: **cache hit rate cao không chứng minh hệ thống sử dụng tài nguyên hiệu quả hoặc trả dữ liệu đúng**. Khi tích hợp thư viện cache vào Spring, cần giới hạn ít nhất **ba tài nguyên khác nhau**:

1. **Kích thước:** số entry, payload, bộ nhớ heap/native/Redis và chi phí GC.
2. **Kết nối:** số socket/client connections, connection acquisition, Redis network/CPU, timeout và khả năng phục hồi.
3. **Luồng thực thi:** request threads, executor threads, pending futures, queue, loader đồng thời và giới hạn nguồn.

Trong module **DATA_CACHING**, chúng ta thiết kế cache để giảm độ trễ và tải nguồn, đồng thời kiểm soát tính đúng đắn, độ mới và dung lượng. Các kỹ thuật cache key, TTL, eviction, invalidation, chống cache stampede, cache phân tán, **Caffeine**, **Redis** và **Spring Cache** chỉ đạt mục tiêu khi đi cùng một **resource budget** có thể đo và kiểm thử.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt cache `maximumSize`, `maximumWeight`, Redis `maxmemory` và bộ nhớ của các tác vụ đang in-flight.
2. Giải thích cách Spring Data Redis và Lettuce quản lý kết nối, khi nào connection pool thực sự được sử dụng.
3. Nhận diện tác vụ tải dữ liệu chạy trên request thread hay executor, cùng rủi ro blocking và queue không giới hạn.
4. Dùng timeout, bulkhead, queue bound, rejection policy và concurrency limit để bảo vệ database/Redis.
5. Tính sơ bộ memory và concurrency bằng dữ liệu thực tế, sau đó kiểm chứng bằng load test.
6. Cấu hình Caffeine, RedisCacheManager và ứng dụng Spring với các giới hạn rõ ràng.
7. Phân tích cache stampede, Redis outage, restart và invalidation race.
8. Đo API p95/p99, cache hit/miss, Redis latency, JVM GC, pool wait và origin QPS theo từng tầng.

## 2. Bản đồ tài nguyên của một lượt đọc

```mermaid
flowchart TD
    A[HTTP Request] --> B[Spring service / Cache interceptor]
    B --> C{Caffeine L1 hit?}
    C -- Có --> D[Return value]
    C -- Không --> E[Redis client / connection]
    E --> F{Redis L2 hit?}
    F -- Có --> G[Deserialize / populate L1]
    G --> D
    F -- Không --> H[Source loader / concurrency bulkhead]
    H --> I[(Database hoặc API nguồn)]
    I --> J[Serialize / put L2 và L1]
    J --> D
    E -.-> K[Network, pool wait, timeout]
    H -.-> L[Thread / executor / pending queue]
    C -.-> M[JVM heap / eviction / GC]
    F -.-> N[Redis memory / CPU / key eviction]
```

Sơ đồ là một **mô hình cache-aside hai tầng**. Spring Cache không tự ghép Caffeine L1 → Redis L2 chỉ bằng cách đặt hai CacheManager có cùng tên. Một read path nhiều tầng cần **cache adapter hoặc logic service** xác định lookup, fill, invalidation và xử lý lỗi.

Mỗi request có thể chịu ba loại thời gian:

```text
T_request ≈ T_queue_wait + T_cache_lookup + T_source_if_miss
            + T_serialization + T_application
```

Trong đó từng thành phần có thể **nằm ở những queue/executor khác nhau**, một số chạy song song hoặc bị chặn bởi deadline. Công thức là cách tách yếu tố để phân tích, không phải đẳng thức thời gian cho mọi đường code.

### 2.1. Ba ngân sách phải được đặt độc lập

| Ngân sách | Giới hạn nào? | Nếu không giới hạn |
| --- | --- | --- |
| Cache footprint | Entry count, bytes/weight, TTL, admission | Heap/GC/OOM hoặc Redis eviction liên tục |
| Connection | Socket, pool size, acquisition wait, pending commands | Socket exhaustion, timeout, latency tail |
| Execution | Active loaders, threads, queue, outstanding futures | Thread starvation, retry storm, source overload |

**Một giới hạn không thay thế giới hạn khác.** `maximumSize(20_000)` không hạn chế số loader đồng thời. Pool Redis `max-active=16` không giới hạn số request chờ DB. Executor `maxPoolSize=8` không chặn memory của hàng triệu pending futures nếu queue không bounded.

## 3. Caffeine: giới hạn số entry và trọng số

Một cache local Caffeine thường có:

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;
import java.time.Duration;

LoadingCache<ProductKey, ProductView> cache = Caffeine.newBuilder()
    .maximumSize(30_000)
    .expireAfterWrite(Duration.ofSeconds(90))
    .recordStats()
    .build(repository::loadView);
```

`ProductKey`, `ProductView` và `repository` là các kiểu/đối tượng do ứng dụng định nghĩa.

### 3.1. `maximumSize` không phải giới hạn RAM

`maximumSize(30_000)` thiết lập **ngân sách số entry** theo cơ chế eviction của Caffeine. Nó không có nghĩa:

```text
RAM_used = exactly 30.000 × một kích thước entry cố định
```

Một entry có thể là vài chục byte, vài KiB hoặc nhiều MiB. Dung lượng heap còn chứa keys, Java object headers, references, internal cache structures, serializer buffers và live objects của các request khác.

Ví dụ: 80.000 entry với payload trung bình 1 KiB:

```text
80.000 × 1.024 byte = 81.920.000 byte ≈ 78,1 MiB payload
```

Với tám JVM giữ gần như cùng một working set:

```text
8 × 78,1 MiB ≈ 625 MiB payload trên toàn bộ JVMs
```

Chưa tính overhead và các request đang load. Caffeine local không phải một bộ nhớ chia sẻ qua nhiều replicas.

### 3.2. Dùng `maximumWeight` khi entry khác kích thước nhiều

Nếu các value là `byte[]` có độ dài khác nhau, một weigher có thể ước lượng payload:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;

Cache<String, byte[]> payloads = Caffeine.newBuilder()
    .maximumWeight(64L * 1024 * 1024)
    .weigher((String key, byte[] value) ->
        Math.max(1, value.length))
    .recordStats()
    .build();
```

Đây là ngân sách khoảng **64 MiB trọng số byte-array payload**, **không phải 64 MiB heap tuyệt đối**. Weigher không tự đo retained heap size; overhead key, metadata, temporary buffers và object graph nằm ngoài phép tính này.

**Giá trị cần bất biến về mặt kích thước và nội dung** trong thời gian cache giữ. Nếu một `byte[]` bị sửa sau `put` hoặc một mutable object lớn lên bên trong, trọng số không tự cập nhật cho mọi mutation nội bộ. Hãy tạo value bất biến hoặc thay entry bằng value mới khi cần.

### 3.3. Dữ liệu lớn hơn ngân sách

Một payload 100 MiB được deserialize xong vẫn có thể gây peak allocation/GC **trước khi policy loại hoặc không giữ entry** trong một cache chỉ cho phép 64 MiB weight. Bounded cache không ngăn mọi allocation của loader.

Ứng dụng cần thêm giới hạn:

- Maximum result size ở tầng loader/serialization.
- Admission policy: không cache payload quá lớn hoặc one-hit queries.
- Hạn chế số loader đồng thời để giảm tổng in-flight bytes.
- Trả lỗi/fallback rõ ràng khi payload vượt budget.
- Đo GC pause, allocation rate, live heap và RSS thay vì chỉ đếm entry sau eviction.

### 3.4. TTL không phải cơ chế giới hạn dung lượng đầy đủ

TTL dài giúp hit nhưng làm value cũ tồn tại lâu; TTL ngắn dễ tạo cold misses và stampede. `expireAfterWrite`/`expireAfterAccess` quản lý tuổi entry; `maximumSize`/`maximumWeight` quản lý boundedness.

Nên kết hợp **TTL phù hợp độ mới** với **capacity phù hợp working set**. Đừng tăng TTL vô hạn chỉ để đạt hit rate, vì các entry không còn đúng nghiệp vụ có thể được trả rất nhanh.

### 3.5. Expired logic và dọn bộ nhớ

Entry hết hạn có thể không còn là hit hợp lệ khi đọc nhưng chưa được thu hồi vật lý ngay; Caffeine maintenance diễn ra theo hoạt động cache/scheduler. `estimatedSize()` không mặc định là số entry còn hợp lệ chính xác ở mọi thời điểm.

Trong test, có thể inject `Ticker` để tiến thời gian giả và gọi `cache.cleanUp()` khi muốn kích hoạt maintenance. Trong production, **không gọi `cleanUp()` cho mọi request** để ép memory về một con số tức thời.

## 4. Nhiều vùng Caffeine: quota là của cache nào?

Ví dụ Spring:

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import org.springframework.cache.CacheManager;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import java.time.Duration;

@Configuration
@EnableCaching
class LocalCacheConfig {
    @Bean
    CacheManager localCacheManager() {
        CaffeineCacheManager manager =
            new CaffeineCacheManager("productViews", "categoryTree");

        manager.setCaffeine(Caffeine.newBuilder()
            .maximumSize(30_000)
            .expireAfterWrite(Duration.ofSeconds(90))
            .recordStats());
        return manager;
    }
}
```

Trong kiểu cấu hình này, hai vùng `productViews` và `categoryTree` có native caches độc lập dùng **cùng một chính sách builder**; `maximumSize(30_000)` không phải một quota tổng 30.000 entry chia giữa hai vùng.

Nếu có 20 vùng, mỗi vùng 30.000 entry, khả năng giữ tổng số entry có thể lớn hơn rất nhiều so với dự toán “toàn ứng dụng 30.000 entries”. Hãy ghi **budget riêng cho từng vùng và từng JVM**, hoặc dùng cấu hình native cache khác nhau theo region khi provider/API hỗ trợ.

### 4.1. Một bảng budget ví dụ

| Vùng | Mục tiêu kích thước | TTL giả định | Ghi chú |
| --- | ---: | --- | --- |
| `productViews` | 25.000 entry/JVM | 90 giây | Payload vừa; có nhiều request lặp |
| `categoryTree` | 2.000 entry/JVM | 10 phút | Value có thể lớn, nên đo weight |
| `searchPreview` | 5.000 entry/JVM | 20 giây | Cardinality cao, nhiều one-hit keys |
| `missingProductIds` | 2.000 entry/JVM | 10 giây | Negative cache; phải invalidate khi create |

Các con số chỉ dùng **để minh họa cách phân ngân sách**, không phải cấu hình khuyến nghị. Với `categoryTree` rất lớn, một quota **theo weight/bytes ước lượng** có thể tốt hơn quota entry count.

### 4.2. Namespace không phải phân bổ tài nguyên

Tên vùng riêng giúp phân policy và metrics. Nó **không tự tạo heap riêng**, không đặt GC riêng và không ngăn nhiều vùng cùng gây pressure lên JVM. Một vùng Caffeine có quota thấp vẫn có thể làm JVM khó chịu khi loader sinh nhiều temporary objects lớn.

## 5. Redis: giới hạn memory ở một nơi khác JVM heap

Redis L2 sử dụng bộ nhớ tại Redis server/shards, không nằm trực tiếp trong JVM application heap. Nhưng JVM vẫn giữ:

- Encoded command buffers và serialized values.
- Response buffers, deserialized objects.
- Pending commands/futures.
- Connection/client metadata và temporary allocations.

Redis server giữ:

- Redis key/value và các cấu trúc dữ liệu bên trong.
- Replication/AOF hoặc overhead khác theo cấu hình.
- Client output buffers, input buffers.
- Server metadata/allocator overhead.

### 5.1. `maxmemory` và eviction policy không giống Caffeine region weight

`maxmemory` là một ngưỡng dùng cho cơ chế quản lý bộ nhớ/eviction của Redis instance/node; `maxmemory-policy` quyết định cách xử lý khi cần giải phóng memory hoặc từ chối writes. Nó **không phải một quota per Spring `cacheNames`**.

```text
Redis node A:
    productViews::*        600 MiB
    categoryTree::*        300 MiB
    other-app-cache::*     400 MiB
    client buffers / overhead ... 
```

Các namespace có thể cạnh tranh chung ngân sách node. Redis Cluster sharding phân tán key theo slot, và các nodes có thể đầy/evict không đồng đều, dù cluster còn dung lượng ở nodes khác.

### 5.2. TTL và eviction vẫn có thể khiến source bị quá tải

Khi Redis memory pressure tăng:

```text
Redis evicts hot keys
    ↓
L1 miss hoặc JVM mới chưa warm
    ↓
Redis L2 miss
    ↓
DB/API load tăng
    ↓
Response time tăng và nhiều loader in-flight hơn
```

Eviction ở Redis không chỉ là một con số memory: nó thay đổi **origin QPS và concurrency pressure**. Khi dung lượng không đủ, tăng connection pool không sửa được nguyên nhân; có thể còn cho nhiều request đồng thời tạo tải hơn.

### 5.3. Các chỉ số Redis nên đọc

- `used_memory`, `used_memory_rss`, memory fragmentation theo node.
- `maxmemory` và eviction policy.
- `evicted_keys`, `expired_keys`, keyspace hit/miss **theo cửa sổ**.
- Connected clients, blocked clients (nếu có), input/output buffers.
- CPU, network bandwidth, command latency và error rate.
- Replication lag, Redis Cluster shard/slot skew và failover events.

**Không quy mọi Redis memory growth cho cached values**; client buffers, replication, persistence và allocator cũng góp phần. Đồng thời không dùng một số liệu tổng cluster để che một primary đang thành hot shard.

## 6. Kết nối Redis: không nên hiểu “mỗi request một connection”

Trong ứng dụng Spring Data Redis, connection management phụ thuộc:

- Driver đang dùng (**Lettuce** hoặc **Jedis**) và phiên bản.
- `RedisConnectionFactory` được cấu hình thế nào.
- Operation thường, blocking command, pipeline hoặc transaction.
- Kết nối tới Redis đơn lẻ, Sentinel hoặc Cluster.
- Có dùng connection pool và shared native connection không.

### 6.1. Lettuce và shared native connection

Trong cấu hình Spring Data Redis phổ biến, `LettuceConnectionFactory` có thể **tái sử dụng một native connection cho các thao tác Redis thông thường**. Lettuce hỗ trợ multiplex nhiều lệnh qua connection bất đồng bộ, vì vậy không thể suy:

```text
1.000 concurrent HTTP requests = 1.000 Redis sockets
```

Đây là sự khác biệt quan trọng với mô hình một thread mượn một socket riêng ở mọi request.

Tuy nhiên:

- Các thao tác blocking/transaction có thể cần connection riêng theo provider/configuration.
- Pipelining, pool, cluster routing và shared connection có những semantics riêng.
- Một `RedisConnection` wrapper do Spring Data Redis cung cấp **không nên được chia sẻ tùy tiện giữa các threads** chỉ vì native Lettuce connection có thể thread-safe.
- Không có nghĩa một shared connection có throughput vô hạn: event loop, network, server và pending command buffers vẫn giới hạn.

**Đừng tự xây pool trên một giả định “mỗi request giữ một connection” khi driver thực tế multiplex**, và cũng đừng mặc định tắt pooling khi có nhiều blocking/transaction operations cần connection độc lập.

### 6.2. Jedis và nhu cầu pooling

Các kiểu thao tác đồng bộ dựa trên Jedis thường sử dụng connection theo cách khác Lettuce và có thể cần pool để tái sử dụng kết nối an toàn cho concurrent requests. Cấu hình pool, client version và class API cụ thể phải được xác minh.

Không chuyển bộ số liệu `max-active`/`max-idle` giữa hai driver mà không kiểm chứng **pool thực sự có được dùng** trên đường `@Cacheable`/`RedisTemplate` hay không.

### 6.3. Connection factory là boundary

```mermaid
flowchart TD
    API[Spring Cache / RedisTemplate] --> FACTORY[RedisConnectionFactory]
    FACTORY --> A[Lettuce shared native connection]
    FACTORY --> B[Dedicated/pool connections tùy operation]
    A --> REDIS[(Redis/Cluster)]
    B --> REDIS
    FACTORY -.-> POLICY[Timeout / TLS / routing / credentials]
```

CacheManager/RedisTemplate không tự thay các chính sách network nền tảng. Một change về Redis client có thể tác động **mọi vùng Redis cache** đang sử dụng cùng factory.

## 7. Cấu hình Redis client trong Spring Boot

Một ví dụ `application.yml` cho Spring Boot sử dụng Lettuce (các property phổ biến trong dòng Spring Boot 3.x):

```yaml
spring:
  data:
    redis:
      host: redis.internal.example
      port: 6379
      client-type: lettuce
      connect-timeout: 1s
      timeout: 2s
      lettuce:
        pool:
          max-active: 16
          max-idle: 8
          min-idle: 0
          max-wait: 100ms
```

Đây là **mẫu để học các loại giới hạn**, không phải giá trị production mặc định nên chép nguyên. `redis.internal.example` là địa chỉ minh họa; môi trường thật cần cấu hình endpoint, TLS, auth/secrets, topology và quyền truy cập phù hợp. Những property chính xác/khả năng kích hoạt pool phụ thuộc phiên bản Spring Boot, driver và thư viện pool (ví dụ `commons-pool2`); phải kiểm tra runtime đang dùng.

### 7.1. Ý nghĩa các tham số

| Tham số | Ý nghĩa gần đúng | Rủi ro nếu cấu hình sai |
| --- | --- | --- |
| `connect-timeout` | Giới hạn thời gian thiết lập kết nối | Quá dài làm request chờ khi Redis unreachable |
| `timeout` | Giới hạn thời gian thao tác Redis theo client configuration | Quá dài chiếm budget request, quá ngắn tạo timeout giả |
| `pool.max-active` | Số connection active tối đa của **pool được dùng** | Không phải số đồng thời Redis commands tuyệt đối |
| `pool.max-idle` | Mức idle được giữ trong pool | Nhiều idle sockets tốn tài nguyên |
| `pool.min-idle` | Idle minimum theo policy | Có thể giữ nhiều connection không cần dùng |
| `pool.max-wait` | Thời gian chờ mượn connection từ pool | Chờ vô hạn làm request treo, chờ quá ngắn gây lỗi dưới spike |

**Quan trọng:** với Lettuce shared native connection, một số thao tác không đi qua pool “mỗi request mượn một connection”. Vì vậy `max-active: 16` **không có nghĩa toàn service chỉ có 16 Redis commands đang in-flight**; phải đo actual connections/pending commands và kiểm soát concurrency ở các tầng riêng.

### 7.2. Pool sizing là bài toán toàn deployment

Giả sử có 12 JVM và **mỗi JVM thực sự có thể dùng tới 20 pooled connections**:

```text
12 instances × 20 connections = 240 candidate sockets
```

Đây là **trần lý thuyết theo một pool per instance**, không phải số sockets luôn được mở thực tế, và chưa gồm shared/cluster connections, health checks, metrics, workers và các ứng dụng khác.

Nếu Redis Cluster có nhiều primaries, clients có thể thiết lập connections tới **nhiều nodes**. Bất kỳ công thức “số replicas × max-active” nào cũng phải được đối chiếu với **cơ chế factory/cluster routing và pool thật**, không suy thành số socket tuyệt đối.

### 7.3. Connection acquisition wait là một dạng queue

Một request có thể chưa gửi Redis command nhưng đã chờ mượn connection. Nếu chỉ đo **Redis server command latency**, bạn bỏ qua thời gian nằm trong connection pool.

```text
Request latency =
  wait for connection
  + serialize
  + network / Redis processing
  + deserialize
  + application
```

Phải đo **acquisition wait**, số active/idle/pending trong pool nếu metric được driver/pool hỗ trợ, cùng API p99. Đừng chỉ tăng pool để che dấu Redis server đã CPU bound.

## 8. Timeout là một ngân sách đầu cuối, không phải một con số riêng lẻ

Giả sử HTTP endpoint có SLO p99 là 250 ms. Trên cache miss có thể đi:

```text
HTTP / service work       20 ms
Caffeine lookup           1 ms
Redis connect/GET         ??? 
Database fallback         80 ms
Serialization / response  10 ms
```

Nếu đặt Redis command timeout 2 giây, một request Redis outage có thể chờ **lâu hơn toàn bộ latency SLO** trước khi bắt đầu DB fallback.

**Không có một timeout universal.** Cần phân bổ thời gian theo:

1. Deadline tổng của request.
2. Thời gian tối đa dành cho cache lookup/network.
3. Thời gian còn lại dành cho source load/fallback.
4. Giới hạn queue wait/concurrency để timeout không kéo dài vô tận.
5. Chính sách retry với backoff/jitter và số lần tối đa.

### 8.1. Ví dụ phân ngân sách

```text
End-to-end request budget: 300 ms
Redis lookup budget:        30 ms (minh họa)
Origin fallback budget:    180 ms
App / queue / response:     phần còn lại
```

Các ngưỡng chỉ là ví dụ. Một đường Redis GET thật có p99 40 ms trong điều kiện bình thường thì cache timeout 30 ms có thể tạo false timeouts và tăng origin QPS; phải đo distribution thật, jitter mạng, TLS và topology.

### 8.2. Timeout không chắc lệnh chưa chạy

Nếu Redis `SET`/`INCR` timeout, client có thể đã gửi lệnh và Redis đã thực hiện nhưng reply bị mất. Retry có thể:

- Tạm chấp nhận với `SET` cùng value/version, nếu reset TTL không vi phạm policy.
- Gây **double increment** với `INCR` hoặc mutation không idempotent.

Trong cache warm-up, ghi lại cùng value thường dễ reconcile. Với update nghiệp vụ, phải dùng operation ID/version hoặc nguồn có thẩm quyền khi cần exactly-once-like effect; **connection pool không giải quyết tính nguyên tử hoặc idempotency**.

## 9. Luồng nào chạy loader của `@Cacheable`?

Trong trường hợp method đồng bộ:

```java
@Cacheable(cacheNames = "productViews", key = "#p0")
public ProductView getProduct(String productId) {
    return repository.loadProduct(productId);
}
```

Khi cache miss, Spring Cache interceptor gọi method body. Nếu repository là blocking JDBC hoặc blocking HTTP, **thread thực hiện invocation có thể bị chặn trong lúc load**. Annotation `@Cacheable` tự nó **không chuyển method sang một background executor**.

### 9.1. Đường synchronous

```mermaid
sequenceDiagram
    participant T as HTTP worker thread
    participant C as Cache
    participant DB as Database
    T->>C: get P42
    C-->>T: miss
    T->>DB: blocking load P42
    Note over T,DB: HTTP worker thread chờ nguồn
    DB-->>T: v8
    T->>C: put P42 v8
    T-->>T: return response
```

Nếu 500 requests cùng miss ở 500 keys khác nhau, single-flight theo key **không ngăn 500 blocking loads khác nhau**. Cần một giới hạn tổng số source operations đồng thời.

### 9.2. `@Cacheable(sync = true)` chỉ giải một dạng tranh chấp

```java
@Cacheable(cacheNames = "productViews", key = "#p0", sync = true)
public ProductView getProduct(String productId) {
    return repository.loadProduct(productId);
}
```

Khi provider hỗ trợ, `sync = true` có thể điều phối nhiều request miss **cùng một key** để không chạy loader trùng lặp trong một phạm vi cache/provider. Nhưng:

- Nó **không** bảo đảm chỉ một loader cho toàn Redis Cluster hoặc nhiều JVM dùng Caffeine local.
- Nó **không** giới hạn tổng số key độc lập đang miss.
- Nó không tạo DB–Redis transaction hoặc chống loader cũ ghi dữ liệu sai phiên bản.
- Một số kết hợp với `unless`/nhiều cache names bị hạn chế tùy Spring phiên bản/provider.

**Single-flight per key và global bulkhead là hai cơ chế khác nhau**, thường cần cả hai.

## 10. Caffeine refresh và executor: không để task chạy vô hạn

Caffeine `refreshAfterWrite` có thể cho phép trả một value hiện có trong khi khởi tạo reload khi entry đủ tuổi và được truy cập. Refresh không mặc định làm value luôn mới đúng một mốc thời gian tuyệt đối.

```java
LoadingCache<ProductKey, ProductView> cache = Caffeine.newBuilder()
    .maximumSize(20_000)
    .refreshAfterWrite(Duration.ofSeconds(30))
    .expireAfterWrite(Duration.ofMinutes(2))
    .build(repository::loadView);
```

Nếu thư viện sử dụng executor chung (chẳng hạn default executor) mà ứng dụng có nhiều task khác, thời gian chờ queue và CPU contention có thể ảnh hưởng refresh completion, tail latency và độ mới. **Không ngầm kết luận mọi refresh chạy trên request thread hoặc mọi refresh chạy trên một thread chuyên dụng**; phải kiểm tra loader/executor và API đồng bộ/async của provider phiên bản thực.

### 10.1. Tạo executor riêng có hàng đợi bounded

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class CacheRefreshExecutorConfiguration {
    @Bean(destroyMethod = "shutdown")
    ExecutorService cacheRefreshExecutor() {
        return new ThreadPoolExecutor(
            4,                       // core threads
            8,                       // maximum threads
            30L, TimeUnit.SECONDS,
            new ArrayBlockingQueue<>(200),
            new ThreadPoolExecutor.AbortPolicy()
        );
    }
}
```

Đây là **một executor ví dụ**, chưa bao gồm thread naming, tracing, Micrometer instrumentation và graceful shutdown deadline cho production. Số luồng/queue cần dựa vào thời gian reload, nguồn và tải thực.

Kết nối với Caffeine:

```java
@Bean
LoadingCache<ProductKey, ProductView> productRefreshCache(
        ExecutorService cacheRefreshExecutor,
        ProductRepository repository) {
    return Caffeine.newBuilder()
        .executor(cacheRefreshExecutor)
        .maximumSize(20_000)
        .refreshAfterWrite(Duration.ofSeconds(30))
        .expireAfterWrite(Duration.ofMinutes(2))
        .recordStats()
        .build(repository::loadView);
}
```

Ví dụ trên là một **Spring bean method** trong class `@Configuration` phù hợp; `ProductRepository` và `ProductView` do ứng dụng định nghĩa. Executor chỉ phục vụ các tác vụ mà Caffeine **thực sự giao cho executor đã cấu hình**; các hoạt động nạp đồng bộ khi cache trống vẫn có thể chạy trên caller thread.

### 10.2. Vì sao queue bounded?

`new LinkedBlockingQueue<>()` mặc định có capacity rất lớn; nếu cứ nhận tác vụ mà downstream không bắt kịp, hàng nghìn reload tasks và captured objects có thể tích lũy trong heap.

Một bounded queue đặt giới hạn rõ:

```text
Active refresh threads <= configured thread-pool limit
Queued refresh tasks   <= configured queue capacity
Additional submissions → rejection policy
```

**Nhưng bounded queue không có nghĩa mọi tổng công việc đều đã bounded**: request threads có thể tự giữ futures và retry; nguồn vẫn cần connection/HTTP pool và concurrency budget.

### 10.3. Rejection policy là một quyết định nghiệp vụ

| Rejection | Hành vi | Trade-off |
| --- | --- | --- |
| `AbortPolicy` | Ném `RejectedExecutionException` | Dễ quan sát saturation, cần xử lý lỗi/giảm tải |
| `CallerRunsPolicy` | Chạy task trên thread gọi nếu executor còn hoạt động | Có thể kéo blocking reload vào request thread, làm p99 tăng |
| `DiscardPolicy` | Bỏ task im lặng | Có thể mất refresh mà khó phát hiện |
| Custom policy | Coalesce/drop có logging/metric | Phức tạp, phải kiểm chứng không phá freshness |

**Không dùng `CallerRunsPolicy` chỉ để “không rơi task”** nếu loader có thể chặn vài trăm millisecond ngay trên HTTP worker thread. Nếu cache cho phép stale có giới hạn, có thể ưu tiên **không nhận refresh mới khi quá tải** và để request đi theo policy cũ, kết hợp hard expiry, metric và circuit breaker; semantics cụ thể cần test với provider.

### 10.4. Dọn executor khi Spring shutdown

Executor phải có lifecycle rõ ràng:

- Ngăn nhận công việc mới.
- Hoàn tất/hủy tác vụ theo grace period.
- Không giữ threads/futures sau khi ApplicationContext đóng.
- Không chặn startup/shutdown vô hạn khi Redis/DB lỗi.

Bean `destroyMethod="shutdown"` là điểm khởi đầu; production có thể cần `awaitTermination` có deadline và `shutdownNow` khi quá hạn. Cũng cần tránh một task đang chạy cập nhật cache sau khi instance đã bắt đầu shutdown/invalidation.

## 11. Little's Law: vì sao một đợt miss gây nghẽn executor?

Để ước lượng số công việc in-flight trong hệ ổn định, dùng công thức **Little's Law**:

\[
L = \lambda \times W
\]

Trong đó:

- \(L\): số request/công việc trung bình đang ở một giai đoạn.
- \(\lambda\): throughput trung bình đi vào giai đoạn đó (đơn vị requests/s).
- \(W\): thời gian trung bình trong giai đoạn (s), **bao gồm wait nếu phạm vi đo gồm queue**.

### 11.1. Trạng thái bình thường

Service nhận 2.000 request/s; 90% cache hit hợp lệ, nên khoảng 200 request/s cần origin load. Nếu loader trung bình 40 ms:

```text
lambda_origin ≈ 200 load requests/s
W_origin ≈ 0,040 s
L_origin ≈ 200 × 0,040 = 8 concurrent load requests
```

Đây là **trung bình lý tưởng hóa**; không cho biết p99, burst arrival, slow queries hoặc số kết nối cần cho transaction phức tạp. Nếu single-flight/batching làm số source calls khác số miss requests, dùng **actual source arrival rate** thay vì suy từ cache hit rate.

### 11.2. Cache outage/cold restart

Giả sử gần như toàn bộ 2.000 request/s phải xuống nguồn, loader lúc quá tải tăng lên 100 ms:

```text
lambda_origin ≈ 2.000 loads/s
W_origin ≈ 0,100 s
L_origin ≈ 2.000 × 0,100 = 200 concurrent load requests
```

Nếu database connection pool chỉ có 40 connections, số request chờ có thể tăng, làm `W` tăng tiếp và tạo feedback loop.

**Không suy “cần cấu hình đúng 200 threads” từ công thức này.** Nếu DB chỉ chịu được 40 loads đồng thời, giải pháp là **giới hạn và shed/fallback/queue có deadline**, thay vì mở 200 kết nối để đẩy nguồn vào overload.

### 11.3. Queue cũng có chi phí memory

Một hàng đợi 10.000 pending tasks, mỗi task gián tiếp giữ 100 KiB request context:

```text
10.000 × 100 KiB ≈ 976,6 MiB
```

Đây là ví dụ cực đoan minh họa risk; memory thực phụ thuộc object graph được giữ. Dù cache entries bounded, các pending futures/closures trong queue vẫn có thể khiến JVM OOM.

## 12. Bulkhead: giới hạn tổng loader, không chỉ cùng key

`@Cacheable(sync=true)` hoặc Caffeine `Cache.get(key, loader)` có thể tránh duplicate work cho **cùng key** trong phạm vi provider, nhưng không hạn chế số **key khác nhau** cùng nạp nguồn.

Một cách giới hạn tải nguồn là semaphore:

```java
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

final class BoundedProductLoader {
    private final Semaphore permits = new Semaphore(40);
    private final ProductRepository repository;

    BoundedProductLoader(ProductRepository repository) {
        this.repository = repository;
    }

    ProductView load(ProductKey key) {
        boolean acquired = false;
        try {
            acquired = permits.tryAcquire(50, TimeUnit.MILLISECONDS);
            if (!acquired) {
                throw new SourceBusyException("loader at capacity");
            }
            return repository.loadView(key);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new SourceBusyException("interrupted waiting for permit", e);
        } finally {
            if (acquired) {
                permits.release();
            }
        }
    }
}
```

`ProductRepository`, `ProductKey`, `ProductView` và `SourceBusyException` là các kiểu ứng dụng. Đây là **phác thảo loader đồng bộ**, không phải policy chung cho mọi hệ. Semaphore giới hạn số lượt **đang ở bên trong loader này trên một instance**, không giới hạn toàn cluster.

### 12.1. Vì sao phải đặt timeout ở `tryAcquire`?

Nếu dùng `acquire()` vô hạn:

```text
40 loader đang giữ permits
2.000 request còn lại chờ phép acquire
HTTP worker threads dần cạn
Request queue tiếp tục phình
```

`tryAcquire(timeout)` cho phép trả lỗi có kiểm soát hoặc fallback thay vì chờ mãi. Phải thiết kế mapping response phù hợp SLO và hợp đồng stale/fail-open.

### 12.2. Cần xử lý ở chỗ nào?

Nếu Caffeine loader gọi `BoundedProductLoader.load`, mọi cache miss cùng đi qua bulkhead. Nhưng:

- Read bypass cache cũng phải tuân theo giới hạn nguồn phù hợp.
- Background refresh nên có budget riêng hoặc có thứ tự ưu tiên để không tranh hết permits của user requests.
- Nếu 12 JVM mỗi JVM cho 40 permits, toàn cluster có thể tạo **480 loads đồng thời**; phải tính nguồn capacity ở mức deployment.
- Nếu cần giới hạn toàn hệ thống mạnh, dùng shared rate limit/queue hoặc capacity tại nguồn, nhưng tránh tạo distributed lock/coordination phức tạp không cần thiết.

### 12.3. Retry trên lỗi `SourceBusy` có thể phá bulkhead

Nếu mọi caller nhận `SourceBusyException` rồi retry 10 lần ngay lập tức, tổng workload không giảm. Cần:

- Bounded retry count.
- Exponential backoff có jitter.
- Circuit breaker để dừng gọi nguồn đang lỗi.
- Deadline tổng của request.
- Metric rejection và phần trăm request bị fallback/abort.

Thường **từ chối sớm có kiểm soát** tốt hơn giữ toàn bộ thread và memory đến khi hết timeout.

## 13. Threading trong Spring MVC và WebFlux không giống nhau

### 13.1. Spring MVC với blocking repository

Trong mô hình Spring MVC thường gặp, một HTTP request được xử lý bởi worker thread; khi cache miss và JDBC/blocking HTTP gọi nguồn, thread có thể bị chặn.

Tăng pool threads không làm database tự có thêm capacity. Nếu phần lớn thời gian là waiting I/O, một số concurrency có ích, nhưng tăng đến hàng nghìn threads có thể gây:

- Memory mỗi thread/stack và scheduler overhead.
- Connection pool wait tăng.
- Heap retention do request contexts sống lâu.
- Tail latency xấu và timeout dây chuyền.

### 13.2. Spring WebFlux và event loop

Trong ứng dụng reactive, **không đặt blocking JDBC/Redis API hoặc `future.get()` trực tiếp trên Netty event-loop thread**. Một thao tác chặn có thể ảnh hưởng nhiều requests dùng chung event loop.

Ví dụ mô hình minh họa (chỉ khi thật sự phải gọi một blocking API):

```java
Mono<ProductView> findReactive(ProductKey key) {
    return Mono.fromCallable(() -> blockingRepository.loadView(key))
        .subscribeOn(Schedulers.boundedElastic());
}
```

Đoạn này **chuyển blocking call sang scheduler dành cho blocking tasks**, nhưng `boundedElastic` vẫn có giới hạn threads/queue và không tự hạn chế số DB queries ở toàn cluster. Với hệ reactive, **ưu tiên non-blocking driver phù hợp** khi có thể và luôn kiểm chứng thread thực thi, cancellation, backpressure và behavior khi cache miss.

### 13.3. `@Async` không phải một nút tăng tốc miễn phí

`@Async` sử dụng executor theo cấu hình Spring, không làm repository blocking nhanh hơn. Nếu executor queue vô hạn, bạn chỉ chuyển hàng đợi từ HTTP threads sang chỗ khác. Ngoài ra, proxy/self-invocation và ordering giữa `@Async`, `@Cacheable`, transaction advice có thể thay đổi behavior; kiểm thử integration bằng call qua Spring-managed bean.

Không gắn `@Async` lên mọi cache method rồi mặc định đã giải quyết stampede/timeout. Cần quyết định **ai đợi future, kết quả hoàn tất khi nào và đâu là giới hạn in-flight**.

## 14. Spring Cache và lỗi cache provider: fail-open có giá của nó

Với `RedisCacheManager`, một lỗi `GET` có thể được chuyển tới `CacheErrorHandler`. Handler mặc định thường truyền exception; request có thể thất bại ngay cả khi database còn khỏe.

Một chiến lược khác là **bỏ qua lỗi cache GET** và cho method đọc nguồn. Nhưng nó có thể biến một Redis outage thành **miss storm** đẩy hàng nghìn requests xuống DB.

### 14.1. Cần phân biệt ba loại lỗi

| Lỗi | Bên nào lỗi? | Hành động có thể phù hợp |
| --- | --- | --- |
| Redis GET timeout | Cache provider | Có thể fallback nguồn với deadline + bulkhead |
| DB loader timeout | Nguồn | Circuit breaker, bounded retry, error/stale policy |
| Cache EVICT failure sau DB commit | Consistency/invalidation | Retry/outbox/version/reconcile, không đơn thuần bỏ qua |

`CacheErrorHandler` không xử lý mọi exception của repository. Một method ném `DataAccessException` sau miss là lỗi source, không phải “cache provider GET error”.

### 14.2. Không dùng một chính sách cho GET/PUT/EVICT

Nếu Redis PUT lỗi nhưng nguồn đã trả dữ liệu mới, request hiện tại có thể vẫn trả value đúng khi chính sách cho phép bỏ qua PUT; nhưng các request sau sẽ miss và load lại.

Nếu EVICT lỗi sau update, một cached value cũ có thể **tiếp tục được trả như hit**. Do đó lựa chọn ignore eviction có rủi ro correctness cao hơn ignore lookup ở nhiều nghiệp vụ.

Thư viện Spring Cache không tự đảm bảo DB transaction và Redis cache operation nguyên tử. Cần after-commit invalidation, durable outbox khi cần, sourceVersion/generation guard và policy stale cụ thể.

## 15. Connection và thread budgets phải phối hợp

Giả sử Spring MVC có 200 HTTP worker threads, Redis pool tối đa 20 connections, DB pool tối đa 30 connections, loader bulkhead 20 permits:

```text
HTTP workers:         200
Redis pool maximum:    20  (nếu pool thực sự được dùng)
DB connections:        30
Origin loader permits: 20 per JVM
```

Không thể kết luận mọi request sẽ hoàn thành nhanh vì bốn con số đều “đủ lớn”. Phải kiểm tra:

- Có shared native Lettuce connection hay request thực sự mượn connection pool?
- Cache GET có serial bottleneck trên một Redis shard/network không?
- Redis timeout có tiêu tốn toàn bộ request deadline trước khi DB fallback?
- 20 loaders có giữ permits suốt khi chờ DB connection, làm tăng wait?
- Có request bypass cache không đi qua 20 permits không?
- Trong canary rolling restart, bao nhiêu instances cùng lạnh?

### 15.1. Một nguyên tắc phân tầng

```text
Ingress concurrency / rate limit
   ↓
Per-key single-flight tại cache
   ↓
Global loader bulkhead + bounded wait
   ↓
Connection pool / async client limits
   ↓
Database hoặc Redis capacity
```

**Giới hạn đặt càng sớm càng tránh tích tụ queue sâu**. Nếu DB pool chỉ còn 30 connections, tốt hơn giảm tổng loader trước khi hàng nghìn callers xếp hàng trong pool hơn là để pool timeout sau một thời gian dài.

### 15.2. Không nhân từng budget một cách mù quáng

Một node có:

```text
Refresh executor: 8 threads
On-demand loader: 40 permits
Background warm-up: 20 concurrent loads
```

Nếu cả ba đường cùng gọi một DB và không chia sẻ global source budget, nguồn có thể chịu **68 loads** trong điều kiện xấu nhất trên một JVM; trên 12 JVM là **816 loads** nếu cùng lúc. Phải định nghĩa một **budget nguồn tổng** hoặc phân chia quotas hợp lý cho user traffic, refresh, prewarming.

## 16. Prefetch, refresh và pipelining: tối ưu sai có thể làm quá tải

### 16.1. Prewarm không phải “load tất cả keys”

Một JVM mới chưa có Caffeine entries. Prewarm 100.000 keys có thể làm DB/Redis/GC quá tải trước khi traffic đến.

Nên:

- Chọn một **working set thực sự hot**.
- Throttle số loader/bytes mỗi batch.
- Chia đều warm-up giữa các replicas, tránh triển khai đồng loạt.
- Tôn trọng TTL/version và tránh cache value không còn hợp lệ.
- Dừng/giảm warm-up nếu API p99 hoặc source QPS vượt ngân sách.

### 16.2. Redis pipelining giảm RTT, không giảm công việc server về 0

Một batch `SET ... EX` pipelined giúp giảm số lần chờ phản hồi mạng; nhưng:

- Redis vẫn phải chạy từng command.
- Client/Redis giữ request/reply buffers.
- Batch quá lớn gây memory, p99 và timeout.
- Hai commands trong pipeline **không tự nguyên tử**.
- Khi connection rơi giữa batch, có thể có partial success/unknown outcomes.

Với Redis Cluster, cluster-aware client có thể route nhiều commands tới nhiều shards; một `MGET` multi-key cần same-slot theo semantics server, hoặc client chia các lệnh độc lập và tổng hợp.

### 16.3. Refresh cần ưu tiên và khả năng shed load

Khi Redis/DB bắt đầu lỗi, background refresh có thể tiếp tục bắn requests tới nguồn trong lúc user requests cũng retry. Cần **budget riêng hoặc ưu tiên traffic người dùng**, circuit breaker cho refresh, hard freshness policy và metric `refresh_rejected`.

Nếu nghiệp vụ cho phép stale-while-revalidate có giới hạn, có thể trả một bản cache đã xác minh không quá hard stale threshold, nhưng **không dùng stale làm mặc định cho giá chốt đơn, quyền truy cập hoặc tồn kho**.

## 17. Bài toán cache stampede và “mỗi key một lock” vẫn chưa đủ

Một hot key `P42` hết TTL khi 2.000 RPS đổ tới. Caffeine `LoadingCache.get` có thể gộp nhiều miss cùng key **trong một JVM**, nhưng với 12 JVM vẫn có nhiều loaders song song nếu không có coordination/shared cache phù hợp.

Ngược lại, nếu 2.000 RPS thuộc 2.000 distinct keys, per-key single-flight gần như **không giảm số loaders**.

### 17.1. Ba mức bảo vệ

1. **Per-key coalescing:** dùng Caffeine atomic load, `@Cacheable(sync = true)` khi provider phù hợp, hoặc adapter tương đương.
2. **Global source concurrency/rate limit:** semaphore, bulkhead, bounded queue/deadline.
3. **Distributed coordination nếu thực sự cần:** Redis lease/lock với token, double-check, bounded wait và sourceVersion/fencing khi đúng đắn yêu cầu.

**Distributed lock không phải giải pháp miễn phí**: contention, lease expiry và stale owner có thể làm lỗi nghiêm trọng hơn. Dùng lock chủ yếu để giảm duplicate loads, không để thay DB transaction hoặc version guard.

### 17.2. Khi phục vụ stale

Một stale value có thể giảm tải nguồn khi refresh lỗi, nhưng phải có:

- Giới hạn tuổi cứng.
- Ranh giới dữ liệu nào được stale.
- Min-version/read-your-writes khi có write mới.
- Fallback khi stale không được chấp nhận.
- Metric riêng về stale hits, không gộp vào healthy hits.

## 18. Serialization: phần hidden cost giữa cache và ứng dụng

### 18.1. Caffeine local lưu object, Redis cần bytes

Với Caffeine native, có thể giữ `ProductView` như Java object. Với Redis, serializer biến object thành byte stream; khi GET, ứng dụng deserialize:

```text
Java ProductView
   ↓ serialize
Redis bytes
   ↓ GET
bytes
   ↓ deserialize
Java ProductView
```

Chi phí không chỉ là thời gian mạng:

- CPU JSON/binary encoding.
- Temporary byte arrays, char buffers, parser objects.
- Heap allocation/GC.
- Serialized payload lớn kéo bandwidth lên.
- Schema compatibility giữa deployments.

### 18.2. Tránh lưu object graph quá lớn

Một DTO lớn chứa những nested collections không dùng trên API read path khiến:

```text
Redis GET latency + network bytes + decode time + heap pressure
```

tăng dù Redis hit rate cao. Chọn cached view tối giản, immutable, đúng scope. Nếu cần nhiều loại view, tách region/key theo contract thay vì cache toàn aggregate rồi deserialize không cần thiết.

### 18.3. Compression có trade-off

Nén có thể giảm bytes/network/Redis memory nhưng tăng CPU và allocations, đặc biệt với payload nhỏ. Chỉ bật sau benchmark theo kích thước và entropy payload thực; đặt giới hạn decompressed size để tránh payload cực lớn ngoài dự kiến.

### 18.4. Serializer và namespace phải versioned

Đổi schema serializer mà vẫn dùng cùng Redis key có thể tạo lỗi decode hoặc cached type mismatch. Cần versioned key/prefix/serializer migration, TTL cleanup và canary. Một `CacheErrorHandler` bỏ qua lỗi GET có thể **che serializer mismatch** bằng cách liên tục fallback DB, làm source QPS tăng mà không sửa dữ liệu cũ.

## 19. Quan sát đủ cả cache, connection và executor

### 19.1. Chỉ số theo tầng

| Tầng | Các chỉ số nên có | Vì sao |
| --- | --- | --- |
| API | RPS, p50/p95/p99, error/timeout, stale responses | Đo trải nghiệm cuối |
| Cache region | Hit/miss, null/negative hit, load success/failure, eviction | Xác định cache effectiveness |
| JVM | Heap used/live, allocation rate, GC pause, CPU/RSS | Tìm memory/GC bottleneck |
| Caffeine | Estimated size, weight nếu instrument, eviction cause, load latency | Kiểm tra capacity policy |
| Redis client | Command latency, timeout, pending commands, retry, pool wait | Xác định network/client congestion |
| Pool | Active/idle/waiters, acquisition wait, exhaustion | Chẩn đoán nghẽn connection |
| Executor | Active threads, queue depth, task wait, reject count | Chẩn đoán luồng/refresh backlog |
| Redis server | CPU, memory/RSS, connections, output buffers, evictions | Chẩn đoán shard/provider bottleneck |
| Source | Real DB/API QPS, p95/p99, pool wait, retry/circuit state | Cache có thực sự giảm tải nguồn? |
| Consistency | Invalidation delay, stale rejects, source/cache version mismatch | Phát hiện dữ liệu sai |

### 19.2. Caffeine stats không phải toàn bộ traffic

```java
var stats = cache.stats();

long hits = stats.hitCount();
long misses = stats.missCount();
long loadErrors = stats.loadFailureCount();
long evictions = stats.evictionCount();
```

`cache` ở đây là Caffeine cache đã cấu hình `recordStats()`. Stats là theo **cache instance**, không mặc định tính số SQL queries thực, không bao gồm mọi bypass, và không thay thế latency histogram hoặc source metrics.

### 19.3. Metric đề xuất

```text
cache_lookup_total{cache_name,tier,result}
cache_load_total{cache_name,result}
cache_eviction_total{cache_name,cause}
cache_entry_weight_bytes{cache_name}
cache_refresh_submitted_total{cache_name}
cache_refresh_rejected_total{cache_name}
cache_refresh_queue_depth{executor}
cache_loader_inflight{dependency}
cache_loader_rejected_total{dependency}
redis_command_duration_seconds{operation}
redis_command_timeout_total{operation}
redis_pool_acquire_duration_seconds{pool}
redis_pending_commands{client}
origin_read_calls_total{dependency,reason}
api_request_duration_seconds{endpoint}
cache_stale_response_total{data_group}
```

Đây là **mẫu metric do ứng dụng/monitoring chủ động instrument**; Spring/Micrometer/Caffeine/Lettuce không tự xuất tất cả các tên trên với cùng labels. Đo metric có thể có overhead, cần giới hạn cardinality.

**Không gắn raw cache key, product ID, user ID, email, request ID lên metric labels**. Dùng `cache_name`, `tier`, `provider`, `result` và operation class có số lượng giá trị hữu hạn.

### 19.4. Tính hit rate theo đúng mẫu số

```text
L1 Caffeine: 6.000 hit / 10.000 requests = 60%
Redis L2:    2.800 hit / 4.000 L1 misses = 70%
End-to-end cache hit:
  (6.000 + 2.800) / 10.000 = 88%
```

Không cộng 60% và 70% thành 130%. Đồng thời **88% hiệu dụng không bảo đảm 88% DB calls được tránh** nếu loader có batching, retry, refresh, source fan-out hoặc cache bypass.

## 20. Kiểm thử giới hạn dung lượng

### 20.1. Những bài test cần có

| Test | Cách kiểm tra | Kỳ vọng |
| --- | --- | --- |
| Caffeine vượt `maximumSize` | Put nhiều unique keys, maintenance khi cần | Entry bị evict theo policy; không tăng vô hạn |
| Caffeine `maximumWeight` | Put value kích thước khác nhau | Weight budget hoạt động như đã thiết kế |
| Mutable cached value | Sửa byte array sau put | Test phát hiện policy weight có thể sai; sửa thiết kế immutable |
| Một value quá lớn | Loader trả payload lớn | Admission/size limit rõ; không OOM do 1 entry |
| Nhiều refresh in-flight | Trigger nhiều keys | Queue/threads không vượt bounds |
| TTL và eviction | Dùng fake Ticker cho local Caffeine | Expiration semantics đúng, không cần sleep |
| Redis node sát `maxmemory` | Test instance có quota phù hợp | Quan sát eviction/rejection, fallback không quá tải |
| Rolling restart | Khởi động nhiều JVM mới | Origin QPS/GC nằm trong ngân sách warm-up |

### 20.2. Không viết test dựa vào “entry nào bị evict” nếu không cần

Cache eviction policy có các thuật toán tối ưu, và quyền chọn victim có thể phụ thuộc access pattern/implementation. Test nên xác minh **budget, correctness và hiệu quả tổng**, không phụ thuộc một LRU đơn giản mà provider không hứa.

### 20.3. Test GC/heap không chỉ bằng unit test

Unit test có thể kiểm tra bounded entry policy. Nhưng để biết allocation, retained heap, GC pause và RSS ở throughput thật, cần load/integration test với payload đại diện và JVM settings production-like.

## 21. Kiểm thử connection pool và Redis outage

### 21.1. Pool exhaustion

1. Dùng môi trường Redis test và connection factory thật.
2. Giới hạn pool thấp trên **đường operation thực sự mượn pooled connections**.
3. Tạo concurrent operations tới cùng factory.
4. Đo acquisition wait, failure/timeout, active/idle và API p99.
5. Bảo đảm không có request chờ vô hạn sau khi pool bão hòa.
6. Kiểm tra connection được trả khi exception/cancellation.

**Quan trọng:** nếu test sử dụng Lettuce shared native connection cho regular commands, thay `max-active` có thể **không** gây pool exhaustion như dự đoán. Phải xác nhận driver/client mode của test trước khi kết luận.

### 21.2. Redis unreachable

```text
Cache GET → timeout / connection refused
Spring Cache handler → propagate hoặc fallback
Fallback → loader bulkhead
Source → trả value, stale hợp lệ hoặc bounded error
```

Đo:

- Request p99 và timeout rate.
- Redis connect/command latency và số kết nối đang mở.
- Bulkhead permits/queue/rejections.
- Source calls/connection pool wait.
- Tỷ lệ served stale vs invalid.
- Hành vi trở lại bình thường khi Redis phục hồi.

Không chạy shutdown/kill Redis production chỉ để kiểm thử. Dùng test container, staging hoặc fault injection có kiểm soát.

### 21.3. Thử retry sau timeout

Chèn lỗi mạng khi một `SET`/`INCR` đang in-flight. Phân loại:

- Known success.
- Known failure.
- Unknown outcome.

Kiểm tra retry idempotent và operation IDs/conditional version guards. Khi `@CacheEvict` lỗi sau DB commit, ứng dụng phải có chiến lược phục hồi dữ liệu stale, không chỉ xem một PUT retry có thành công.

## 22. Kiểm thử executor saturation và blocking

### 22.1. Dùng latch thay vì `Thread.sleep` đoán lịch

Một test có thể tạo task cố ý chờ trên `CountDownLatch` để chiếm các worker, sau đó submit thêm task đến khi queue đầy:

```java
// Phác thảo JUnit: bổ sung imports và đóng tài nguyên trong finally.
CountDownLatch release = new CountDownLatch(1);
ThreadPoolExecutor executor = new ThreadPoolExecutor(
    2, 2, 0, TimeUnit.SECONDS,
    new ArrayBlockingQueue<>(1),
    new ThreadPoolExecutor.AbortPolicy()
);

try {
    Future<?> a = executor.submit(() -> awaitLatch(release));
    Future<?> b = executor.submit(() -> awaitLatch(release));

    // Bảo đảm hai worker đã thực sự bắt đầu trước khi submit tiếp
    // bằng một latch "started" riêng trong implementation hoàn chỉnh.
    Future<?> queued = executor.submit(() -> {});

    assertThrows(RejectedExecutionException.class,
        () -> executor.submit(() -> {}));
} finally {
    release.countDown();
    executor.shutdownNow();
}
```

`awaitLatch` là helper test do người viết định nghĩa, cần chờ có deadline và khôi phục interrupt đúng cách. **Test trên chưa hoàn toàn deterministic nếu không có latch xác nhận cả hai workers đã bắt đầu**: một submit có thể còn nằm ở queue, khiến thứ tự enqueue/rejection khác kỳ vọng. Hãy bổ sung `started.countDown()` bên trong từng worker và chờ `started.await(...)` trước khi submit `queued`.

### 22.2. Những điều test thực sự phải chứng minh

- Thread pool không phát triển vượt maximum.
- Queue không phát triển quá capacity.
- Khi saturation, policy rejection/fallback được gọi **có thể quan sát**.
- Request handler không bị blocking ngoài ngân sách cho phép.
- Interrupt/cancellation/restart không làm rò permits/connections.
- Cache refresh không chiếm hết nguồn hoặc làm mất hard freshness guarantee.

Đối với `WebFlux`, thêm test kiểm tra không có blocking IO trên event-loop và tính chất scheduler có bounded queue; không coi một request `Mono` trả ra thành công là bằng chứng nguồn đã thực thi xong.

## 23. Ma trận kết hợp: phải thử lỗi ở nhiều điểm

| Tình huống | Cache size | Connection | Execution | Tính đúng đắn |
| --- | --- | --- | --- | --- |
| 10.000 keys lạnh đồng thời | Có thể vượt working set | Redis/DB load tăng | Nhiều loaders/queue | Cache fill theo version |
| Redis GET timeout | L1 có thể còn value | Socket/pending commands tăng | Request/fallback chờ | Không coi timeout là NOT_FOUND |
| Caffeine bounded nhưng value rất lớn | Entry count nhỏ vẫn OOM | Không nhất thiết ảnh hưởng | Deserialize cấp phát nhiều | Admission và hard size limit |
| Refresh ồ ạt | Entry hiện có | Có thể thêm Redis/DB I/O | Refresh executor bão hòa | Không trả stale quá hard limit |
| Một hot key hết TTL | Entry hết hạn | Origin/Redis spike | Per-key contention | Single-flight + version |
| Nhiều distinct keys cùng miss | Entries tăng | DB pool nghẽn | Global loader bulkhead cần thiết | TTL/negative policy |
| Redis server memory pressure | L2 evictions | GET miss nhiều | Source fallback tăng | Không tự phục vụ data đúng |
| Cache EVICT timeout sau DB commit | Old entry có thể còn | Redis failure | Retry/outbox workload | Version/invalidation bắt buộc |
| Scale từ 4 lên 20 JVM | Tổng L1 heap tăng | Số clients/sockets có thể tăng | Tổng loaders tăng | Cold start và stale L1 |
| Dùng `CallerRunsPolicy` | Không đổi size | Có thể chờ Redis | Request thread chạy refresh | p99 và freshness cần test |

**Ma trận này cho thấy capacity, connections, execution và correctness không phải bốn bài toán độc lập**; một lỗi ở tầng này có thể làm tầng khác quá tải.

## 24. Quy trình đánh giá trước khi đưa cache vào production

### Bước 1 — Ghi rõ hợp đồng dữ liệu

Xác định keys có tenant/locale/permission/version nào; positive và negative TTL; source-of-truth; khi nào được trả stale; thời điểm invalidation sau commit.

### Bước 2 — Đo baseline không cache

Đo source latency p50/p95/p99, QPS, CPU/IO, DB pool wait, API latency và payload. Không nên chỉ dựa vào một benchmark `Map.get` nhỏ để chứng minh hiệu quả production.

### Bước 3 — Phân ngân sách per cache region

Cho từng Caffeine region: entry budget, weight/bytes estimate, TTL, admission và GC headroom. Cho Redis: key count, payload, TTL, eviction policy, memory/node và hot-slot risk.

### Bước 4 — Phân connection/client budgets

Ghi driver, factory, shared native connection/pooling mode, timeouts, sockets theo deployment, Redis topology, pool wait và error handling.

### Bước 5 — Phân execution budgets

Tính nguồn QPS/capacity, loader concurrency, refresh executor, queue, rejection, retry/circuit, request deadline và shutdown behavior.

### Bước 6 — Test đúng năm pha tải

1. **Cold:** mới deploy/restart, L1 trống.
2. **Warm:** working set ổn định.
3. **Over-capacity:** working set lớn hơn cache budget.
4. **Contention:** nhiều request cùng một key và nhiều keys khác nhau.
5. **Failure:** Redis outage, source slowdown, connection/pool exhaustion, refresh rejection, cache invalidation failure.

### Bước 7 — Chọn rollout và rollback

Canary với traffic đại diện, quan sát p99/GC/origin QPS/Redis resource và correctness; có feature flag hoặc cấu hình để giảm cache usage/throttle warm-up mà không mất data contract. Không `invalidateAll` toàn production như một biện pháp “an toàn” nếu nó làm nguồn sụp vì miss storm.

## 25. Ví dụ thiết kế ngân sách end-to-end

Một service giả định có:

```text
12 JVM instances
Peak total RPS:           6.000
Normal effective hit:     85%
Peak source request rate: ~900/s toàn cụm (trước coalescing/retries)
Source median load:       35 ms
Source p99 load:          180 ms
Redis L2 RTT p99:         8 ms
HTTP p99 SLO:             250 ms
```

### 25.1. Trung bình tải nguồn

```text
Normal source-bound requests/s ≈ 6.000 × 15% = 900/s
Average concurrent source loads ≈ 900 × 0,035 = 31,5
```

Đây chỉ là một **ước lượng trung bình trên toàn hệ** theo Little's Law, chưa tính retry, refresh, fan-out hoặc distribution theo JVM. Vì source p99 lên tới 180 ms, tail queueing cần kiểm chứng riêng; không suy concurrency cực đại là 32.

### 25.2. Ngân sách thực thi minh họa

Giả sử nguồn chỉ chịu được tối đa 120 concurrent loads toàn cụm mà vẫn đạt SLO. Thay vì cho mỗi JVM 120 permits, có thể bắt đầu thử mức 8–10 permits/JVM và điều chỉnh theo phân phối traffic, để tổng mức khoảng 96–120 trên 12 JVM. Khi deploy thiếu/thừa pods, số permits toàn cụm thay đổi; cần giám sát và throttling theo capacity nguồn.

**Không có con số cố định đúng cho mọi workload.** Nếu nguồn bị CPU bound, thêm concurrency có thể làm throughput giảm; thử load curves trước khi đặt policy.

### 25.3. Ngân sách bộ nhớ minh họa

Nếu mỗi JVM có khoảng 256 MiB heap budget dành cho cached data **bao gồm overhead**, đừng cấu hình weight 256 MiB rồi giả định là an toàn: weight không tính hết overhead, và loader/queues vẫn cần headroom. Một bước đầu hợp lý về phương pháp là dành **một phần** ngân sách cho estimated cached payload, còn lại cho metadata, GC và request allocations, sau đó đo bằng heap profile.

### 25.4. Ngân sách kết nối minh họa

Redis connection strategy phải dựa trên Lettuce shared/pooled mode, không nhân tất cả requests thành sockets. Đo command latency, acquisition wait, pending command buffers và Redis CPU; thử tăng/giảm pool **chỉ khi biết pool thực sự là nút thắt**. Nếu Redis primary đã gần 100% CPU, mở thêm 100 connections có thể làm vấn đề xấu hơn.

## 26. Runbook khi cache làm ứng dụng chậm hoặc lỗi

| Tín hiệu | Nghi vấn đầu tiên | Hướng điều tra |
| --- | --- | --- |
| JVM heap/GC tăng | Cache payload/metadata, in-flight tasks | Heap histogram, weight, allocation, queue |
| Cache hit cao nhưng p99 xấu | GC, contention, serializer/remote RTT | Trace hit path, GC pause, Redis p99 |
| Redis connection timeout | Network, Redis overload, pool wait | Driver mode, connect/command latency, pool metrics |
| Pool max-active tăng mà không hiệu quả | Lettuce shared connection hoặc bottleneck khác | Xác minh pool thực sử dụng; Redis CPU/queues |
| Refresh mất nhiều thời gian | Executor đầy, source chậm | Queue depth, task wait, rejection, source latency |
| DB QPS tăng khi restart | Cold L1/L2 | Stagger rollout, warm-up budget, per-key coalescing |
| DB QPS tăng khi Redis outage | Fail-open không có bulkhead | Source concurrency limit, deadline, circuit |
| High eviction count | Capacity thấp, key cardinality cao | Weight/TTL/admission, working set, hot shard |
| Một Redis shard chậm | Hot slot, oversized keys | Hash tag design, keys distribution, CPU/network |
| Sau update vẫn trả v7 | Invalidation/version race | DB commit, L1/L2, old loaders, outbox |
| Threads tăng/blocked | Blocking loader, unlimited executor | Thread dumps, queues, locks, pool waits |
| Pending futures tăng | Async overload/backpressure thiếu | In-flight limit, request deadlines, cancel |

Khi ứng dụng đang gặp sự cố, hãy **phân loại nút thắt trước khi tăng TTL, pool hoặc threads**. Mỗi cách tăng tài nguyên đều có thể dịch áp lực sang tầng khác.

## 27. Những sai lầm thường gặp

**Sai lầm 1: “`maximumSize(30_000)` là 30.000 KiB RAM.”** Đây là số entry theo policy; payload và object overhead khác nhau.

**Sai lầm 2: “`maximumWeight` đo chính xác heap live size.”** Weight do application định nghĩa, không tự tính toàn bộ retained heap/GC overhead.

**Sai lầm 3: “Cache bounded thì không thể OOM.”** Loader, deserializer, task queue và pending futures vẫn có thể giữ memory lớn.

**Sai lầm 4: “Một CaffeineCacheManager có 10 regions cùng maximumSize=20.000 nghĩa tổng chỉ có 20.000 entries.”** Mỗi native cache region có policy/budget riêng.

**Sai lầm 5: “Redis `maxmemory` là quota riêng cho Spring cacheName.”** Redis namespaces trên node cạnh tranh chung bộ nhớ.

**Sai lầm 6: “Mỗi `@Cacheable` request trong Lettuce luôn mở một socket.”** Shared native connection/multiplex là cấu hình phổ biến; phụ thuộc operation và factory.

**Sai lầm 7: “`pool.max-active=16` chắc chắn giới hạn mọi Redis command concurrent ở 16.”** Một số thao tác qua shared native connection không dùng pool theo kiểu một request/connection.

**Sai lầm 8: “Tăng Redis pool sẽ sửa CPU Redis đã bão hòa.”** Có thể làm nhiều commands chờ lâu hơn và p99 tệ thêm.

**Sai lầm 9: “Redis command latency thấp nghĩa request không chờ connection.”** Pool acquisition wait và app queue không nằm trong Redis server timing.

**Sai lầm 10: “`@Cacheable` tự chạy loader trong background.”** Với synchronous method, miss có thể chạy trên caller/request thread.

**Sai lầm 11: “`sync=true` giới hạn tổng số loaders.”** Nó chủ yếu phối hợp same-key theo provider, không thay global bulkhead.

**Sai lầm 12: “Executor 8 threads với queue vô hạn là bounded.”** Threads bounded nhưng pending task objects có thể tăng rất lớn.

**Sai lầm 13: “`CallerRunsPolicy` luôn cải thiện throughput.”** Có thể biến request thread thành refresh worker và làm p99 xấu.

**Sai lầm 14: “`DiscardPolicy` vô hại cho refresh.”** Tác vụ có thể mất âm thầm, gây khó quan sát độ mới.

**Sai lầm 15: “Một request timeout 300 ms nên Redis timeout 2 giây vẫn ổn.”** Cache có thể chiếm hết deadline trước khi fallback.

**Sai lầm 16: “Redis timeout nghĩa lệnh chắc chắn chưa chạy.”** Có thể mất reply sau server execution; retry cần idempotency.

**Sai lầm 17: “Mở rộng từ 4 lên 20 JVM không ảnh hưởng cache footprint.”** Tổng bản sao Caffeine, connections và loaders tiềm năng tăng.

**Sai lầm 18: “WebFlux tự làm blocking JDBC/Redis không chặn event loop.”** Blocking call vẫn có thể làm nghẽn nếu không dùng driver/scheduler thích hợp.

**Sai lầm 19: “Tăng TTL để tăng hit rate luôn tốt.”** Có thể tăng stale responses và giữ entry không còn hữu ích.

**Sai lầm 20: “Ignore lỗi cache GET luôn an toàn.”** Redis outage có thể tạo source fallback storm.

**Sai lầm 21: “Bỏ qua cache EVICT failure giống GET failure.”** Eviction lỗi có thể kéo dài dữ liệu stale.

**Sai lầm 22: “Một Redis pipeline có 1.000 SET là một transaction.”** Pipeline giảm round trips, không tạo atomicity toàn batch.

**Sai lầm 23: “Chỉ nhìn hit rate đã biết cache hiệu quả.”** Cần p99, source QPS, GC, connection wait, failures và độ mới.

**Sai lầm 24: “Đẩy tất cả source errors sang retry tự động giúp sẵn sàng hơn.”** Retry không bounded có thể gây retry storm và khuếch đại tải.

## 28. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao Caffeine `maximumSize` không trực tiếp giới hạn heap theo byte?

*Gợi ý:* Giá trị có kích thước khác nhau, còn keys/metadata, allocations, GC.

**Câu 2.** `maximumWeight` có tự cập nhật khi một cached `byte[]` bị sửa sau `put` không?

*Gợi ý:* Không mặc định; ưu tiên immutable values hoặc replace entry.

**Câu 3.** Nếu tám JVM cùng giữ 80.000 entry × 1 KiB, tổng payload xấp xỉ bao nhiêu?

*Gợi ý:* 78,1 MiB/JVM × 8 ≈ 625 MiB, chưa tính overhead.

**Câu 4.** Vì sao TTL và maximumSize cần được xem là hai policy khác nhau?

*Gợi ý:* Một bên là độ tuổi/freshness, bên kia là capacity/eviction.

**Câu 5.** Tại sao `pool.max-active=16` không luôn nghĩa mỗi JVM chỉ có 16 Redis commands đồng thời?

*Gợi ý:* Lettuce shared native connection có thể multiplex regular commands, pool không phải toàn bộ concurrency limiter.

**Câu 6.** Nếu Redis GET p99 là 8 ms nhưng API mất 150 ms, những thời gian nào có thể không nằm trong Redis server metric?

*Gợi ý:* Acquisition wait, client queue, serialization, source fallback, GC, request thread wait.

**Câu 7.** `@Cacheable(sync = true)` có giải quyết 1.000 distinct keys cùng miss không?

*Gợi ý:* Không; cần global loader bulkhead/rate limiting.

**Câu 8.** Với 200 origin loads/s và latency trung bình 40 ms, số loads in-flight trung bình lý tưởng là bao nhiêu?

*Gợi ý:* Little's Law: 200 × 0,04 = 8.

**Câu 9.** Khi cache outage làm 2.000 origin loads/s với thời gian 100 ms, concurrency trung bình ước tính là bao nhiêu?

*Gợi ý:* 200; không có nghĩa nên tự tăng DB pool lên 200.

**Câu 10.** Vì sao executor có 8 threads và một queue vô hạn vẫn nguy hiểm?

*Gợi ý:* Pending tasks/futures/closures tăng memory và độ trễ chờ.

**Câu 11.** `CallerRunsPolicy` có thể ảnh hưởng gì khi refresh loader blocking?

*Gợi ý:* Request thread có thể phải chạy reload, làm p99 tăng.

**Câu 12.** Tại sao để Redis command timeout lâu hơn request deadline có thể phá fallback?

*Gợi ý:* Hết budget trước khi thử nguồn, khó đảm bảo SLO.

**Câu 13.** Bỏ qua Redis GET exception giúp request thành công nhưng DB bị nghẽn. Cần thêm biện pháp gì?

*Gợi ý:* Bulkhead, circuit breaker, deadline, rate limit, kiểm soát stale-on-error.

**Câu 14.** `RedisCacheManager` có tạo quota memory độc lập cho từng `cacheName` không?

*Gợi ý:* Không; cacheName thường là namespace, memory phụ thuộc Redis server/shard.

**Câu 15.** Trong WebFlux, vì sao không nên gọi `future.get()` hoặc blocking JDBC trực tiếp trên event loop?

*Gợi ý:* Chặn event loop khiến nhiều requests cùng bị chậm.

**Câu 16.** Một loader thành công ở DB nhưng cache PUT timeout; có chắc DB thất bại không?

*Gợi ý:* Không; hai hoạt động khác nhau, có thể phục vụ value nhưng lần sau cache miss.

**Câu 17.** Redis EVICT timeout sau DB commit có thể nguy hiểm hơn GET timeout vì sao?

*Gợi ý:* Entry stale có thể còn được trả là hit; cần invalidation recovery/version.

**Câu 18.** Vì sao warm-up 100.000 keys sau rollout có thể tệ hơn để cache tự warm theo traffic?

*Gợi ý:* Source QPS, Redis network/bytes, heap/GC và queue tăng quá nhanh; cần chọn hot set/rate limit.

**Câu 19.** Một Redis shard chậm trong khi các shard khác rảnh. Vì sao thêm connection pool chưa chắc giúp?

*Gợi ý:* Hot slot/CPU/network bottleneck ở shard; tăng connections chỉ thêm contention.

**Câu 20.** Những KPI nào cần nhìn khi cache hit rate tăng mà API p99 cũng tăng?

*Gợi ý:* GC, allocations, Redis p99, pool wait, executor queue, source load và stale responses.

## Ghi nhớ

**Tích hợp thư viện cache với Spring không chỉ là chọn `@Cacheable` và TTL; phải kiểm soát đồng thời ba ngân sách: kích thước, kết nối và luồng thực thi.** Caffeine `maximumSize`/`maximumWeight` giúp bounded entry/weight trong một JVM nhưng **không đặt trần tuyệt đối cho heap, GC hoặc in-flight allocations**. Redis `maxmemory` áp cho server/shard chứ không phải từng Spring cache region. Lettuce có thể multiplex nhiều commands trên shared native connection; cấu hình pool chỉ có ý nghĩa khi **đường lệnh thực sự sử dụng pool**.

**Một cache miss đồng bộ có thể giữ request thread; một refresh bất đồng bộ có thể tạo queue, futures và nguồn tải mới.** Dùng single-flight per key cùng **global loader bulkhead**, executor có queue bounded, rejection policy, deadline, timeout và retry giới hạn. Đo API **p95/p99**, JVM heap/GC, Caffeine hit/eviction, Redis command/pool wait, executor queue/rejections, source QPS và stale/invalidated versions. Trong **DATA_CACHING**, mục tiêu cuối là **giảm độ trễ và tải nguồn trong ngân sách tài nguyên, đồng thời trả dữ liệu đúng**, không phải chỉ tối đa hóa hit rate hoặc kích thước cache.
