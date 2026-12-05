# Theo dõi bộ nhớ, kết nối và hàng đợi tác vụ

> **Module:** DATA_CACHING · **Chương:** Quan sát hệ thống
>
> Cache giảm độ trễ và tải nguồn khi dữ liệu được lưu, đọc và làm mới đúng cách. Nhưng một hệ thống có **hit ratio cao** vẫn có thể gặp sự cố: Caffeine làm tăng heap/GC, Redis thiếu bộ nhớ hoặc phân mảnh, connection pool cạn, tác vụ refresh xếp hàng, CDC/invalidation bị chậm và request bắt đầu dồn về database. Vì vậy không thể chỉ nhìn cache hits/misses. Cần quan sát **bộ nhớ, kết nối, hàng đợi và thời gian thực thi** xuyên suốt đường đọc/ghi, trong bối cảnh các yêu cầu về độ mới, tính đúng đắn, dung lượng và khả năng chịu lỗi.
>
> Bài tập trung vào cách xác định metric có ý nghĩa, đọc tín hiệu bất thường, đặt SLO/cảnh báo, instrument Java/Spring, Caffeine, Redis và database pool, rồi kiểm thử để biết **hệ thống bắt đầu nghẽn ở đâu trước khi API sập**. Các số liệu ngưỡng là ví dụ minh họa, không phải cấu hình mặc định cho mọi hệ thống.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **dung lượng giới hạn**, **bộ nhớ sử dụng thực**, **object/entry count**, **key count**, **eviction**, **GC pressure** và **RSS/fragmentation**; biết metric nào phản ánh Caffeine và Redis.
2. Theo dõi số lượng kết nối đang mở, đang rảnh, đang chờ mượn, khả năng phục vụ và timeout của **Redis client, JDBC/HikariCP và downstream HTTP pools**; không nhầm kết nối với query/command in-flight.
3. Instrument **queue depth, active workers, rejected tasks, oldest task age, wait duration, run duration** của loader/refresh executor, background warming, outbox/CDC consumers và retry queues.
4. Phân biệt queue tăng do **tốc độ đến vượt tốc độ xử lý**, connection pool cạn do slow source, và cache stampede do nhiều key hết hạn cùng lúc.
5. Kết nối Micrometer/Prometheus/Grafana hoặc hệ observability tương đương với Caffeine, Spring Cache, Redis, ThreadPoolTaskExecutor và Hikari theo các metric đúng phiên bản.
6. Thiết lập cảnh báo theo **triệu chứng người dùng + tài nguyên + tác động nguồn**, tránh cảnh báo rời rạc theo một ngưỡng memory/hit rate.
7. Tính ngân sách bộ nhớ, connection và queue bằng công thức đơn giản rồi đối chiếu load test với số pod và giới hạn nguồn thực tế.
8. Dùng bounded metrics labels, không biến raw cache keys/tenant IDs/SQL/input thành một cuộc tấn công cardinality trên Prometheus.
9. Thiết kế test/fault injection có thời gian đo rõ ràng và runbook từ triage đến phục hồi sau cache outage/cold cache.
10. Đo đồng thời **latency, source QPS, freshness, security và correctness**, không kết luận thành công chỉ nhờ giảm memory hoặc tăng cache hit.

**Câu hỏi trung tâm:** Khi cache bị quá tải, dashboard phải cho biết đây là **bộ nhớ**, **kết nối**, **độ dài hàng đợi**, **source latency** hay **dữ liệu stale**, và ai cần hành động trước để ngăn sự cố lan rộng?

## 2. Bức tranh toàn tuyến: nơi bộ nhớ, kết nối và queue xuất hiện

~~~mermaid
flowchart LR
    U["Client / API requests"] --> A["Spring controllers + request threads"]
    A --> L1["Caffeine L1: heap, entries, GC"]
    L1 -->|"miss"| L2["Redis L2: memory, keys, clients"]
    L2 -->|"miss"| S["DB / API source: connection pool"]
    L1 --> R["Async refresh executor: workers + queue"]
    L2 --> R
    S --> DB[("Database primary/replica")]
    W["Writer"] --> DB
    DB --> O["Outbox / CDC queue + lag"]
    O --> I["Invalidation consumers + task queue"]
    I --> L1
    I --> L2
~~~

**Ba loại tài nguyên liên hệ nhưng không thay thế nhau:**

| Tài nguyên | Câu hỏi | Dấu hiệu điển hình |
| --- | --- | --- |
| Bộ nhớ | Cache còn chứa bao nhiêu dữ liệu? Có đang eviction/GC/fragmentation? | Caffeine heap cao, Redis RSS tăng, `evicted_keys` tăng |
| Kết nối | Có bao nhiêu socket/DB connection đang sử dụng? Caller có chờ mượn connection? | Hikari pending, Redis connect timeout, connection churn |
| Hàng đợi | Bao nhiêu công việc đã nhận mà chưa được xử lý? Chờ bao lâu? | Refresh queue sâu, executor rejection, CDC lag tăng |

Thêm hai phép đo phải luôn đi kèm: **thời gian xử lý** (p95/p99, timeouts) và **kết quả của request** (hit/miss, freshness revision, error/degraded, source QPS).

### 2.1. Tại sao hit ratio đẹp vẫn có sự cố?

~~~text
Caffeine hit ratio:   97%
Redis hit ratio:      90% trên những request đến Redis
API p99:              tăng từ 80 ms lên 1.2 giây
Hikari pending:       tăng liên tục
Refresh queue:        tăng dù cache hit vẫn cao
Stale result lag:     vượt mức nghiệp vụ cho phép
~~~

Một vài hot keys vẫn hit tốt, che khuất nhóm query nặng không được cache, refresh jobs xếp hàng hoặc invalidation bị trì hoãn. Hit ratio phải phân theo **cache layer, workload, key class** và cần nhìn cùng các chỉ số nguồn, latency và độ mới.

### 2.2. Lập bản đồ dependency trước khi đo

Với mỗi cache region (ví dụ `productCards`, `catalogQueries`, `pricingHints`), ghi:

- Cache owner, data scope, tenant/visibility rule và loại value.
- L1/L2 implementation, TTL/expiry/refresh policy, max size/weight, serializer.
- Source nào load value, connection pool nào, query cost tương đối.
- Async job/queue nào làm refresh, prewarm, eviction/invalidation và CDC.
- Freshness contract: giới hạn stale, minimum revision, nguồn có thẩm quyền tại điểm nghiệp vụ.
- Failure path: cache miss, Redis error, source timeout, queue full và fallback.

Nếu không biết `catalogQueries` dùng DB pool nào, dashboard sẽ khó giải thích vì sao Redis miss tăng làm checkout cũng bị timeout.

## 3. Định nghĩa bốn “bộ nhớ” không được gộp làm một

| Khái niệm | Ở đâu | Ý nghĩa |
| --- | --- | --- |
| **Logical cache content** | Caffeine / Redis | Số entries/keys và ước lượng tổng kích thước values |
| **Heap/live objects** | JVM | Object cache + allocations khác còn sống; GC có thể thu hồi một phần |
| **Used memory / RSS** | Redis process | Bộ nhớ allocator và bộ nhớ resident, có thể chênh do fragmentation |
| **Container/pod limit** | OS / Kubernetes | Giới hạn RSS/cgroup; vượt mức có thể OOM-kill dù dashboard cache entry count thấp |

Một cache value JSON 2 KiB trong Redis có thể trở thành object graph lớn hơn nhiều sau deserialize vào Java, gồm lists/maps/strings/references. Ngược lại, Redis `used_memory` và `used_memory_rss` có thể khác nhau; không lấy một con số làm “bộ nhớ vật lý còn lại”.

### 3.1. Luôn kèm thời gian quan sát

Cache stats, process memory, GC counters và queue gauges không nhất thiết được scrape tại cùng microsecond. Một snapshot dashboard phải có **time range và step rõ**, chẳng hạn 5 phút hoặc 30 phút; delta/rate từ counters cần đủ mẫu, không diễn giải một giá trị tích lũy như tốc độ tức thời.

### 3.2. Giới hạn kỹ thuật khác với mục tiêu vận hành

`maximumSize(50_000)` là chính sách capacity của Caffeine, không phải 50.000 entry bytes bằng nhau. Redis `maxmemory=4gb` là cơ chế memory/eviction, không có nghĩa `used_memory_rss` của OS sẽ không vượt 4 GB. Queue capacity 10.000 không chứng minh một request đang đợi 10 giây vẫn còn hợp lệ theo deadline. **Đặt giới hạn theo resource và SLO**, không theo một “con số an toàn” chung.

## 4. Theo dõi bộ nhớ của Caffeine trong JVM

### 4.1. Dữ liệu quan sát trực tiếp

| Chỉ số | API/tầng | Cách hiểu và giới hạn |
| --- | --- | --- |
| Estimated entry count | `cache.estimatedSize()` | Xấp xỉ số entries; maintenance/expiry có thể chưa phản ánh tức thời |
| Hit/miss/load | `cache.stats()` sau `recordStats()` | Cumulative counters của cache instance, không phải toàn JVM |
| Eviction count/weight | Caffeine stats (theo builder/provider) | Bao nhiêu value bị evict; không đồng nghĩa mọi expiration |
| Bound | `maximumSize` hoặc `maximumWeight` | Mức giới hạn cấu hình, không trực tiếp là heap bytes thực |
| Heap used | JVM MemoryMXBean / Micrometer JVM metrics | Bao gồm toàn heap, không tách Caffeine trừ khi profile |
| GC pause/allocations | JVM GC metrics/profiler | Cho thấy cost giữ hoặc tạo đối tượng; không tự chứng minh nguyên nhân là cache |

**Quan trọng:** Caffeine `recordStats()` cần được bật ở cache tương ứng để có hit/miss/load stats hữu ích. `cache.stats().hitCount()` là counter tích lũy; muốn tính “hits/second”, lấy **rate/increase theo thời gian**, không lấy trực tiếp giá trị này.

### 4.2. Caffeine có thể dùng heap mà value weight chưa đo đúng

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

public final class ProductLocalCache {
    public Cache<String, ProductView> create() {
        return Caffeine.newBuilder()
                .maximumSize(50_000)
                .expireAfterWrite(Duration.ofSeconds(90))
                .recordStats()
                .build();
    }

    public record ProductView(
            long id, String title, String description) {}
}
~~~

Một sản phẩm có `description` dài 100 KiB và một sản phẩm có title 20 ký tự đều được tính **một entry** khi dùng `maximumSize`. Nếu value sizes biến thiên mạnh, cân nhắc `maximumWeight`/`weigher` với ước lượng bytes được đo, không để một vài value lớn làm heap/GC tăng đột ngột. Nhưng `weigher` chỉ ước tính, không phải Java object size chính xác.

### 4.3. Eviction churn khác cache growth

~~~text
estimatedSize gần như ổn định ở 50.000
eviction rate tăng từ 100/s lên 5.000/s
source query rate tăng tương ứng
GC allocation rate tăng mạnh
~~~

Đây có thể là **cache pollution** hoặc TTL/working set không phù hợp: entry count không tăng nhưng các hot keys liên tục bị thay thế, làm source nhận thêm lượt đọc. Đừng kết luận “cache ổn vì maximumSize được tôn trọng”.

### 4.4. Phân biệt expiry và eviction

- **Expiry:** entry không còn hợp lệ sau `expireAfterWrite`/`expireAfterAccess`/policy riêng; thường được dọn khi truy cập hoặc bảo trì.
- **Eviction:** loại entry để tuân theo chính sách dung lượng, tần suất, kích thước/weight.
- **Invalidation:** code chủ động xóa key hoặc region do dữ liệu nguồn thay đổi.

Metric `evictionCount` không nhất thiết đếm mọi expiry/invalidate. Muốn theo dõi số lần business invalidation, gắn counter tại **đường gọi invalidation** riêng; không suy từ giảm `estimatedSize`.

### 4.5. JVM memory metric phải phân biệt heap và non-heap

Theo dõi `jvm.memory.used`, `jvm.memory.max`/committed theo memory pool; `jvm.gc.pause`, allocation rate, live-data trends, process RSS và container working set. Một JVM có heap used thấp nhưng direct buffers/threads/native memory cao vẫn có thể bị container OOM. Trong khi đó heap gần max nhưng old-gen ổn định sau GC có thể ít nguy hiểm hơn heap tăng không giảm theo thời gian. Ưu tiên **trend, GC pause và p99**, không chỉ phần trăm heap một thời điểm.

## 5. Instrument Caffeine và JVM bằng Micrometer/Spring Boot

### 5.1. Cấu hình bean cache có thống kê

~~~java
// Java 17, Spring Boot/Spring Cache minh họa.
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import org.springframework.cache.CacheManager;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class CatalogCacheConfiguration {
    @Bean
    public CacheManager catalogCacheManager() {
        CaffeineCacheManager manager = new CaffeineCacheManager(
                "catalogCards", "catalogQueries");
        manager.setCaffeine(Caffeine.newBuilder()
                .maximumSize(30_000)
                .expireAfterWrite(Duration.ofSeconds(60))
                .recordStats());
        return manager;
    }
}
~~~

Trong hệ thống có nhiều `CacheManager` (Caffeine L1 và Redis L2), cần đặt tên bean/`cacheManager` rõ ở các annotation `@Cacheable`. Ví dụ trên tạo **một** Caffeine manager cho các vùng được định danh cố định, không triển khai L1→L2 read-through tự động. Hai cache names dùng cùng builder policy; production có thể cần TTL/maximumWeight khác nhau cho card và query.

### 5.2. Bật Actuator và Prometheus theo phiên bản Spring

Trong Spring Boot có Micrometer/Actuator, thông thường cần những dependency như:

~~~xml
<!-- Maven dependencies minh họa: versions do BOM quản lý. -->
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<dependency>
  <groupId>io.micrometer</groupId>
  <artifactId>micrometer-registry-prometheus</artifactId>
</dependency>
~~~

~~~yaml
# application.yml: chỉ xuất endpoint theo policy bảo mật.
management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus,metrics
  metrics:
    tags:
      application: catalog-api
~~~

Đặt `/actuator/prometheus` phía sau authentication/network policy phù hợp; không public-open endpoint chứa operational data. Tên configuration key và metric có thể khác theo Spring Boot/Micrometer version; **xác minh metric thực tại endpoint** và dựa vào version đang dùng, không paste tên Prometheus từ ví dụ rồi giả nó chắc tồn tại.

### 5.3. Nếu auto-binding chưa thấy metrics của cache tạo động

Spring Boot có thể tự đăng ký cache metrics cho các `CacheManager`/cache beans đã biết tại startup, tùy version và cấu hình. Cache tạo động **sau khi** binder đã chạy có thể không có metrics tự động. Kiểm tra:

~~~text
GET /actuator/metrics
GET /actuator/metrics/cache.gets
GET /actuator/metrics/cache.evictions
~~~

Đường API/metric names chỉ là ví dụ thường gặp; nếu không có, trước tiên kiểm tra provider, `recordStats()`, registry và cache registration. Không tự tăng labels theo raw cache names sinh từ input. Nếu cần metrics bổ sung, dùng custom binder/`MeterBinder` hoặc công cụ native provider, kèm lifecycle và tránh đăng ký trùng cùng tên/tag.

### 5.4. Ví dụ gauge số entries và counter tích lũy

~~~java
// CaffeineObservability.java
import com.github.benmanes.caffeine.cache.Cache;
import io.micrometer.core.instrument.FunctionCounter;
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;

public final class CaffeineObservability {
    public static void bind(
            MeterRegistry registry,
            Cache<String, ?> cache,
            String cacheName) {

        Gauge.builder("app.cache.entries", cache,
                    c -> c.estimatedSize())
                .tag("cache", cacheName)
                .description("Estimated local entries")
                .register(registry);

        FunctionCounter.builder(
                    "app.cache.hits", cache,
                    c -> c.stats().hitCount())
                .tag("cache", cacheName)
                .description("Cumulative cache hits")
                .register(registry);
    }
}
~~~

Đây là **thí dụ thủ công**, không chạy cùng một binder cung cấp cùng metric/tag trùng lặp. `app.cache.hits` là cumulative function counter; trong Prometheus thường phân tích qua `rate(...)` sau khi biết tên series exporter thực. Các API constructor/methods cần kiểm tra theo Micrometer version của dự án. Gauge chỉ phản ánh cache instance được bind; nếu một cache bị thay instance, phải quản lý meter lifecycle để không giữ reference cũ.

### 5.5. Giám sát phân bổ theo từng pod

Caffeine L1 là cache **trong từng JVM**: `catalog-api-1` có thể dùng 300 MiB heap trong khi `catalog-api-2` chỉ dùng 40 MiB, do load balancing hoặc cache key popularity khác nhau. Dashboard cần xem **sum, max, percentile và từng pod** thay vì chỉ trung bình; một pod bị OOM vẫn có thể bị che khi nhìn tổng toàn cluster.

## 6. Redis: theo dõi memory, RSS và eviction

### 6.1. Các nhóm thông tin thường dùng

~~~bash
# Thực hiện trong môi trường được phép, qua TLS/auth khi cần.
redis-cli INFO memory
redis-cli INFO stats
redis-cli INFO keyspace
redis-cli INFO clients
redis-cli INFO commandstats
~~~

Không đưa mật khẩu Redis vào shell history hoặc command line công khai. Với Redis Cluster, cần quan sát **từng primary/replica/shard**, không chỉ một endpoint; việc một node thiếu bộ nhớ có thể tạo hot shard dù tổng cluster còn nhiều RAM.

### 6.2. Chỉ số Redis memory nên đọc cùng nhau

| Thông số thường thấy trong Redis INFO | Ý nghĩa | Ghi chú |
| --- | --- | --- |
| `used_memory` | Bộ nhớ Redis allocator ghi nhận | Không bằng toàn bộ RSS |
| `used_memory_rss` | Bộ nhớ resident của process | Có thể cao hơn do fragmentation, buffers và allocator behavior |
| `used_memory_peak` | Đỉnh `used_memory` đã quan sát | Cumulative từ khi process hoạt động/reset, không phải tốc độ |
| `mem_fragmentation_ratio` | Tỷ lệ phân mảnh theo định nghĩa Redis | Dễ gây hiểu nhầm ở memory usage thấp; xem thêm bytes/RSS |
| `maxmemory` | Ngưỡng cấu hình cho eviction/noeviction | Không đồng nghĩa container RSS cap |
| `maxmemory_policy` | Chính sách eviction đang áp dụng | Có ảnh hưởng trực tiếp đến cache churn |
| `mem_not_counted_for_evict` | Một số buffers không tính vào eviction accounting | Cần headroom khi replication/AOF hoạt động |
| `allocator_*` (tùy phiên bản) | Thông tin allocator active/resident/fragmentation | Không áp nguyên công thức cho mọi version |

Giải thích ví dụ:

~~~text
used_memory       = 2.2 GiB
used_memory_rss   = 3.6 GiB
maxmemory         = 3.0 GiB
container limit   = 4.0 GiB

Redis có thể còn dưới maxmemory nhưng RSS đã rất gần
container limit. Cần xem fragmentation, buffers,
persistence/replica overhead và working-set trends.
~~~

Không khẳng định toàn bộ chênh lệch 1,4 GiB đều do fragmentation. Xem thêm allocator stats, child processes, workload và cgroup limits. Không được “sửa” bằng tăng `maxmemory` mù quáng khi vấn đề thực là RSS/OOM.

### 6.3. Key count và TTL/eviction

| Metric | Phương pháp | Đọc đúng |
| --- | --- | --- |
| `dbN:keys`/`expires`/`avg_ttl` | `INFO keyspace` | Thống kê keyspace theo database, không phải chính xác từng tenant |
| `evicted_keys` | `INFO stats` | Counter tích lũy; dùng rate/increase để biết eviction đang tăng |
| `expired_keys` | `INFO stats` | Counter expiry, khác eviction do thiếu memory |
| `keyspace_hits/misses` | `INFO stats` | Hit/miss trên các lookup liên quan; không ngang với business cache hit |
| `used_memory_dataset` (nếu có) | `INFO memory` | Phần dataset theo định nghĩa Redis, không bằng JVM heap |
| `MEMORY USAGE <key>` | Targeted diagnostics | Có overhead/tùy encoding; không chạy trên mọi request |

Nếu `evicted_keys` tăng mạnh nhưng `used_memory` ổn định sát `maxmemory`, khả năng cao cache đang **eviction churn**. Hãy so với hot-key miss, Redis command latency và DB read QPS; có thể keys random/ad hoc đang đẩy hot values ra.

### 6.4. Phân mảnh và active defragmentation

RSS cao hơn used memory kéo dài có thể xuất phát từ allocator fragmentation, buffers hoặc vòng đời cấp phát/giải phóng khác nhau. Cấu hình active defrag (khi phiên bản/allocator hỗ trợ) có thể đổi CPU/memory trade-off. Đừng bật/tắt hoặc restart Redis chỉ dựa vào một con số `mem_fragmentation_ratio` khi throughput đang cao; cần xem trend, ảnh hưởng pod limit, latency, persistence/replication và runbook đã kiểm thử.

### 6.5. Redis không chỉ lưu cached values

Nếu cùng Redis instance còn lưu session, idempotency token, distributed lock, rate limiter hoặc task-queue state, chính sách `allkeys-lru`/`allkeys-lfu` có thể làm mất state quan trọng. **Tách vùng tài nguyên/failure domain** hoặc bảo đảm state quan trọng không bị eviction, đồng thời quan sát memory theo workload. Redis `maxmemory` là chính sách instance; không tự cấp quota memory chính xác cho từng tenant.

## 7. Redis: quan sát connections, clients và command latency

### 7.1. Các loại kết nối/clients

~~~bash
redis-cli INFO clients
redis-cli CLIENT LIST
redis-cli INFO commandstats
redis-cli SLOWLOG LEN
redis-cli LATENCY LATEST
~~~

`CLIENT LIST` có thể hiển thị address, connection state, subscription hoặc tên client chứa thông tin vận hành; chỉ dùng theo quyền truy cập, không dump vào log công khai. `SLOWLOG` thu thời gian xử lý command phía Redis theo semantics của Redis, không bao gồm toàn bộ network RTT/client pool wait; `LATENCY LATEST` phụ thuộc latency monitoring/config, thiếu dữ liệu không nghĩa là không có sự cố.

### 7.2. Chỉ số clients và nguồn sai lệch thường gặp

| Dữ liệu | Câu hỏi | Nguyên nhân có thể |
| --- | --- | --- |
| `connected_clients` | Có bao nhiêu connections ở server? | Scale pods, connection churn, connection leak, blocking clients |
| `blocked_clients` | Bao nhiêu clients đang chờ blocking operations? | BRPOP/BLPOP/blocking calls; không phải mọi GET pending |
| `maxclients` | Ngưỡng clients ở server | Có thể từ chối connect khi quá giới hạn |
| Rejected connections (stats) | Có lần connect bị từ chối? | Maxclients/fd limit/network config |
| Commands/s | Tốc độ Redis phục vụ commands | GET/SET mix, pipelines, cache miss/warmup |
| Command latency p95/p99 ở client | End-to-end call mất bao lâu? | Network RTT, connection wait, event loop stall, Redis processing |
| Redis CPU | Redis có bị bão hòa? | Lua nặng, large values, scan, persistence, high command rate |

Một server có 2.000 connected clients không tự nói nó quá tải nếu `maxclients` và CPU còn dư; một server chỉ có 50 connections vẫn có thể nghẽn vì một vài commands lớn/chậm. Xem **headroom, xu hướng, lỗi, command rate và p99** cùng nhau.

### 7.3. Lettuce và Jedis có mô hình kết nối khác nhau

- **Lettuce** hỗ trợ thread-safe shared connections cho nhiều thao tác thông thường, async/reactive commands và event loops; không nên mặc định mỗi HTTP request cần một Redis socket hoặc luôn có pool. Một số blocking/transaction/pubsub usages cần kết nối riêng/được quản lý đúng.
- **Jedis** thường được dùng với connection pool cho các lệnh đồng bộ; khi đó `active`, `idle`, `waiters`, borrow wait/timeout là chỉ số quan trọng.
- Với **Redis Cluster**, số connections có thể phân bố theo shard/replica/topology và tăng sau reconnect/failover. Tổng clients trên một node không phản ánh toàn cluster.

Tên metric về Redis pool/connection phụ thuộc Spring Data Redis, Lettuce/Jedis, Micrometer instrumentation và cấu hình. **Không phát minh một tên metric mặc định rồi bỏ qua việc xác minh registry**; kiểm tra app endpoint và native Redis `INFO`, đối chiếu ở cả client và server.

### 7.4. Connection leak và connection churn khác nhau

~~~text
Leak:
  active/connected clients tăng không giảm theo workload
  waiters tăng, pool idle tụt, borrow timeout tăng.

Churn:
  connect/disconnect rate tăng đột biến
  connected clients có thể dao động nhưng không tăng mãi
  TLS handshakes, DNS/topology refresh, reconnect tốn CPU.
~~~

Một biểu đồ `connected_clients` phẳng không loại trừ latency vấn đề: event loop client có thể nghẽn hoặc Redis command processing bị chậm. Khi Redis timeout, phân biệt **connect timeout**, **pool borrow timeout**, **command timeout**, **server-side slow command** và **network errors**; mỗi loại cần biện pháp khác nhau.

## 8. HikariCP/JDBC: cache miss có thể làm cạn kết nối database

Khi Redis/Caffeine hoạt động tốt, DB chỉ nhận một phần nhỏ lượt đọc. Redis outage hoặc cache-clear hàng loạt có thể làm miss rate tăng và HikariCP trở thành nút nghẽn dù DB server còn sống.

### 8.1. Bốn gauges quan trọng

| HikariCP metric thường gặp | Ý nghĩa | Khi bất thường |
| --- | --- | --- |
| `hikaricp.connections.active` | Số connection đang được mượn | Sát maximum lâu, query chậm/in-flight cao |
| `hikaricp.connections.idle` | Số connection đang sẵn trong pool | Gần 0 khi active cao, ít headroom |
| `hikaricp.connections.pending` | Threads đang chờ connection | Tăng liên tục: backlog hoặc pool/DB overload |
| `hikaricp.connections.max` | Giới hạn cấu hình | Không phải mục tiêu nên tăng vô hạn |

Ngoài ra theo dõi thời gian `acquire`, `usage`, `creation` và `timeout` của connection pool theo metric version thực. Boot/Micrometer có thể xuất series với hậu tố/tên khác tùy exporter; kiểm tra `/actuator/metrics` và metric descriptions thay vì coi bảng là tên Prometheus được bảo đảm.

### 8.2. Ví dụ cấu hình giới hạn pool

~~~yaml
spring:
  datasource:
    hikari:
      maximum-pool-size: 24
      minimum-idle: 6
      connection-timeout: 500
      max-lifetime: 1800000
~~~

Các con số trên là minh họa; `connection-timeout` theo milliseconds trong cấu hình Hikari thông dụng, không tự quyết định timeout của câu SQL. Pool size phải dựa trên **tổng số pods × pool size + các service khác**, giới hạn DB và query latency/cost thực, không chỉ CPU JVM. Không tăng pool từ 24 lên 100 theo phản xạ nếu DB đã saturate: nhiều connections có thể làm contention và p99 tệ hơn.

### 8.3. Kết nối đang mượn không luôn có query đang chạy

Một transaction có thể giữ connection khi thread chờ HTTP downstream; một connection có thể đang idle trong pool; DB có thể chạy query tốn CPU lâu dù pool không đầy. Kết hợp Hikari `active/pending` với DB server `active sessions`, query latency/locks, CPU, IOPS, slow queries và thread dumps. Hikari pending cao + DB query latency cao là tín hiệu khác Hikari pending cao do connection leak.

### 8.4. Những nguyên nhân phổ biến

~~~text
Cache GET miss tăng
  -> Nhiều cache loaders đồng thời
  -> Mỗi loader mượn JDBC connection
  -> Query latency tăng do DB load
  -> Hikari active ~= max, pending tăng
  -> API timeout -> gateway retry -> tải tiếp tục tăng
~~~

**Cách xử lý:** Source admission/bulkhead, per-key single-flight, cache miss throttling, giới hạn retry, query timeout, stale-if-error chỉ cho workflow được phê duyệt. Nếu Hikari pool đã đầy, đặt thêm một queue lớn phía trên thường chỉ kéo dài p99.

### 8.5. Cần dành chỗ cho writes

Catalog/report fallback reads không nên chiếm tất cả DB connections mà checkout/permission updates cũng dùng. Có thể phân tầng queries, pool/read model/replica riêng, rate limit theo operation và dành headroom cho critical writes. Nếu các pool vẫn dùng cùng DB primary, tách pool không làm tăng CPU hoặc IOPS ở DB. Replica reads còn cần quan sát **replication lag** để không nạp stale value vào cache dưới revision mới.

## 9. Hàng đợi tác vụ: khái niệm và phép đo

Một hàng đợi refresh/invalidation tồn tại vì tốc độ công việc đến có lúc lớn hơn năng lực executor. Nó có thể là Java `BlockingQueue`, executor work queue, event broker, Redis list/stream hoặc outbox database. Mỗi loại có semantics về ordering, delivery, retry và memory khác nhau.

### 9.1. Không chỉ đo queue length

| Chỉ số | Ý nghĩa | Vì sao cần |
| --- | --- | --- |
| Queue depth | Số công việc đang chờ | Cung cấp backlog volume |
| Queue capacity / utilization | Tỷ lệ chỗ đợi đã dùng | Báo sớm trước rejection |
| Queue oldest age | Tuổi công việc lâu nhất đang chờ | Sát trực tiếp độ trễ và freshness SLO |
| Queue wait latency p95/p99 | Thời gian từ enqueue tới start | Phát hiện starvation không thể thấy từ depth trung bình |
| Active workers / pool size | Bao nhiêu workers đang xử lý | Phân biệt thiếu workers với source chậm |
| Task run latency | Thời gian xử lý sau khi start | Phát hiện DB/Redis slow hoặc code bị kẹt |
| Enqueue rate | Bao nhiêu tasks/s mới đến | Đánh giá tốc độ cấp việc |
| Completion rate | Bao nhiêu tasks/s đã hoàn tất | Tính drain rate và backlog trend |
| Rejected/failed/retried | Số việc không được nhận/thành công | Queue full và retry storm |
| Consumer/checkpoint lag | Độ trễ áp dụng sự kiện so với source commit | Quyết định cached data có thể stale |

### 9.2. Little's Law và backlog growth

Trong mô hình gần ổn định:

\[
L \approx \lambda W
\]

Trong đó `L` là số công việc trung bình đang trong hệ, `λ` là arrival/throughput rate, `W` là thời gian chờ + chạy trung bình. Nếu 800 refresh jobs/s đến mà chỉ 600 jobs/s hoàn thành:

~~~text
Arrival rate:         800 tasks/s
Completion rate:      600 tasks/s
Backlog growth:       200 tasks/s
Queue capacity:       20.000 tasks
Thời gian tới full:  ~100 giây từ queue rỗng (giả định tuyến tính)
~~~

Đây là ước lượng khi tốc độ giữ nguyên và không có drops/retries/scheduling effects. Đừng suy `queueDepth=100` là an toàn nếu mỗi task nặng 10 giây; hãy xem **oldest age và p99 wait**.

### 9.3. Queue đầy là một quyết định điều khiển tải

Khi queue bounded đầy, producer phải biết cần **reject**, **backpressure**, **coalesce** hay **drop** loại công việc nào. Với refresh cache có thể bỏ qua một task trùng nếu task mới hơn còn tồn tại; với outbox/invalidation cần durability và replay, không được bỏ event chỉ để giảm queue depth rồi tuyên bố data đã mới. Chính sách queue phụ thuộc loại nghiệp vụ.

### 9.4. Hàng đợi vô hạn làm mất kiểm soát memory

Một executor với queue không bounded có thể giữ hàng trăm nghìn lambdas chứa payload references, user context hoặc request objects. CPU pool không tăng theo queue, nhưng JVM heap tăng cho tới GC pressure/OOM. Giới hạn queue capacity, size payload/task, retention, submission rate và **khoảng tuổi tối đa**. Một request có deadline 500 ms không nên xếp hàng 30 giây rồi vẫn chạy source load.

## 10. Java Spring: instrument ThreadPoolTaskExecutor

### 10.1. Tạo executor có capacity và rejection rõ

~~~java
// CacheRefreshExecutorConfig.java
import java.util.concurrent.ThreadPoolExecutor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
public class CacheRefreshExecutorConfig {
    @Bean(name = "cacheRefreshExecutor")
    public ThreadPoolTaskExecutor cacheRefreshExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setThreadNamePrefix("cache-refresh-");
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(200);
        executor.setRejectedExecutionHandler(
                new ThreadPoolExecutor.AbortPolicy());
        executor.initialize();
        return executor;
    }
}
~~~

Đây là cấu hình minh họa; số workers/queue phải theo source budget và số pods. Với `ThreadPoolExecutor` kiểu này, **khi core threads bận, queue có thể được dùng trước khi tăng lên max threads** (với queue bounded theo cấu hình); không tự suy cấu hình maxPoolSize=8 nghĩa luôn có 8 workers chạy khi mới xuất hiện vài tasks.

### 10.2. Đăng ký gauges sau khi executor đã khởi tạo

~~~java
// CacheRefreshMetrics.java
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import jakarta.annotation.PostConstruct;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Component;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Component
public final class CacheRefreshMetrics {
    private final MeterRegistry registry;
    private final ThreadPoolTaskExecutor executor;

    public CacheRefreshMetrics(
            MeterRegistry registry,
            @Qualifier("cacheRefreshExecutor")
                    ThreadPoolTaskExecutor executor) {
        this.registry = registry;
        this.executor = executor;
    }

    @PostConstruct
    void register() {
        var pool = executor.getThreadPoolExecutor();

        Gauge.builder("app.cache.refresh.queue.depth", pool,
                    p -> p.getQueue().size())
                .tag("executor", "catalogRefresh")
                .register(registry);

        Gauge.builder("app.cache.refresh.active", pool,
                    p -> p.getActiveCount())
                .tag("executor", "catalogRefresh")
                .register(registry);

        Gauge.builder("app.cache.refresh.queue.remaining", pool,
                    p -> p.getQueue().remainingCapacity())
                .tag("executor", "catalogRefresh")
                .register(registry);
    }
}
~~~

Ví dụ dùng `jakarta.annotation.PostConstruct` phù hợp Spring Boot 3/Jakarta; với project cũ có thể khác package. Đảm bảo gauge không bị đăng ký trùng bởi một binder khác. `getQueue().size()` là snapshot không transactional, đủ cho trend/cảnh báo; không dùng nó như một điều kiện concurrency atomic.

### 10.3. Rejection cần đếm riêng

~~~java
// Ví dụ chỗ submit công việc từ một service có MetricRegistry.
try {
    cacheRefreshExecutor.execute(() -> refreshKey(key));
} catch (org.springframework.core.task.TaskRejectedException rejected) {
    refreshRejectedCounter.increment();
    // Tùy policy: hoãn refresh có backoff, giữ stale trong hard budget,
    // hoặc đưa vào durable queue nếu task không được phép mất.
}
~~~

Đây là snippet minh họa tại một class đã inject `cacheRefreshExecutor`, `refreshRejectedCounter` và định nghĩa `refreshKey`. Không đặt `CallerRunsPolicy` mặc định cho tác vụ nặng trên request thread: khi queue đầy, caller chạy chính refresh, làm HTTP p99 tăng và kéo source overload về request path. Nếu dùng policy này phải chấp nhận và đo trade-off cụ thể.

### 10.4. Cần đo tuổi task, không chỉ depth

Một queue depth 10 có thể chứa 10 tác vụ chờ 10 phút do worker bị treo. Muốn đo oldest age có thể bọc mỗi task cùng `enqueuedAtNanos`, instrument wait timer khi start, giữ bounded gauge oldest age hoặc đo qua queue implementation. Không duyệt toàn queue O(N) trên mỗi HTTP request; việc instrument không được trở thành nguồn contention mới.

### 10.5. Task exceptions và completed count

`ThreadPoolExecutor.getCompletedTaskCount()` là số tasks đã hoàn tất, không có nghĩa **thành công**. Một runnable ném exception vẫn được tính kết thúc theo pool semantics. Tách `refreshSucceeded`, `refreshFailed`, `refreshRejected`, `refreshTimedOut` và `refreshSkippedDuplicate` bằng application counters; ghi error class ở label hữu hạn.

## 11. Caffeine refresh, loader và các hàng đợi vô hình

### 11.1. refreshAfterWrite không giống expireAfterWrite

Caffeine `refreshAfterWrite` đánh dấu entry đủ điều kiện refresh sau khoảng thời gian; refresh thường được **khởi phát khi truy cập**, không đồng nghĩa chạy một scheduler định kỳ cho mọi entry. Trong thời gian refresh, bản cũ có thể còn được phục vụ theo semantics của policy. `expireAfterWrite` thì khiến entry không còn hợp lệ để phục vụ sau expiry.

~~~java
// Caffeine refresh minh họa, Java 17.
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;
import java.time.Duration;
import java.util.concurrent.Executor;

public final class ProductRefreshingCache {
    public LoadingCache<String, ProductView> create(
            Executor boundedRefreshExecutor,
            ProductSource source) {
        return Caffeine.newBuilder()
                .maximumSize(20_000)
                .refreshAfterWrite(Duration.ofSeconds(30))
                .expireAfterWrite(Duration.ofMinutes(3))
                .executor(boundedRefreshExecutor)
                .recordStats()
                .build(key -> source.load(key));
    }

    public interface ProductSource {
        ProductView load(String key);
    }

    public record ProductView(
            String id, String title, long revision) {}
}
~~~

**Cảnh báo:** Giao diện và hành vi refresh bất đồng bộ phụ thuộc cache loader/provider, executor và phiên bản Caffeine; cần test với version dự án. Nếu executor bị reject tasks hoặc source chậm, refresh có thể thất bại/chậm; không được giả có cơ chế tự hứa hard age. Khi cần giới hạn stale nghiêm ngặt, dùng version/age gate độc lập.

### 11.2. refresh queue bùng nổ làm nguồn quá tải

~~~text
10.000 hot entries cùng tới ngưỡng refresh
  -> đồng thời có requests tới từng entry
  -> nhiều refresh tasks vào executor
  -> DB/source loads tăng
  -> queue sâu, oldest wait tăng
  -> refresh phục vụ snapshot chậm
~~~

Giới hạn rate/concurrency của refresh **riêng** so với foreground miss; ưu tiên critical read/source capacity. Dùng jitter/segmented refresh nếu TTL/hợp đồng cho phép, không cho mọi pod refresh cùng lúc một tập hot keys.

### 11.3. Single-flight chỉ giải quyết hot key, không giải quyết wide-key queue

Caffeine đồng bộ load cho **cùng key** trong cùng instance theo API caching thích hợp, nhưng 5.000 keys khác nhau vẫn có thể tạo 5.000 công việc. Phải có tổng source admission, bounded executor, queue wait deadline và metrics `distinct-key-rate`. Một queue full nhưng source CPU thấp có thể do thread pool config, deadlock hoặc tasks blocked on network, không nhất thiết do Redis.

### 11.4. Đừng dùng ForkJoin common pool không quan sát

Nếu refresh dùng một shared/default executor, mọi subsystem trong JVM có thể chia cùng threads và tasks; khó phân loại backlog của cache với công việc khác. Khi cần điều khiển SLO, cung cấp **executor riêng**, giới hạn workers/queue, đặt tên threads và instrument rejection/wait/processing time. Không suy mọi async operation không chặn chỉ vì method trả Future.

## 12. Hàng đợi invalidation, outbox và CDC: queue chậm có thể làm dữ liệu sai

Queue refresh chậm thường khiến cache cũ hơn; queue invalidation/CDC chậm còn có thể dẫn tới **stale vượt freshness contract** sau khi source đã commit. Vì vậy phải đo **thời gian nguồn phát sinh sự kiện đến lúc cache áp dụng thay đổi**, không chỉ số message trong broker.

### 12.1. Pipeline commit đến visible

~~~mermaid
sequenceDiagram
    participant W as Writer
    participant DB as DB Primary
    participant B as CDC/Outbox/Broker
    participant C as Cache Invalidation Consumer
    participant API as API Pods L1/L2
    W->>DB: UPDATE + COMMIT rev42
    DB-->>W: T0 committed
    DB->>B: Change log/outbox publication
    B-->>C: T1 delivered revision42
    C->>API: T2 invalidate/advance epoch
    API-->>C: Applied/ack or retry
    Note over API: T3 all scoped readers converge
~~~

Các thời điểm phải được định nghĩa rõ:

- `T0→T1`: source commit đến event được producer/consumer nhìn thấy (CDC/outbox lag).
- `T1→T2`: consumer wait/processing time, retries, Redis write latency.
- `T2→T3`: thời gian hội tụ Caffeine L1 trên các pods và HTTP/CDN/browser, nếu các tầng đó nằm trong business scope.
- `T0→T3`: commit-to-visible của một data scope; cần probes/điểm đo đã thống nhất, không suy tự động từ broker lag bằng 0.

### 12.2. Queue depth bằng 0 vẫn có thể sai

~~~text
Event processor crash rồi checkpoint nhầm là đã xử lý.
Broker queue hiện rỗng.
Redis epoch vẫn rev41, DB đã rev42.
=> Queue depth=0 nhưng data stale.
~~~

Queue length không phải bằng chứng sự kiện đã được áp đúng. Theo dõi **last source revision**, **last applied revision**, consumer checkpoint/ack correctness và xác minh sample query outputs. Khi broker không hỗ trợ exactly-once end-to-end, handler cần idempotency/dedup và khả năng replay/reconciliation.

### 12.3. Những metric cần cho consumer

| Metric | Ý nghĩa | Failure mode |
| --- | --- | --- |
| `invalidation.events.received` | Event được delivery tới consumer | Traffic và duplicate |
| `invalidation.events.applied` | Đã áp invalidation/epoch thành công | Có thể thấp hơn received do lỗi |
| `invalidation.events.failed/retried` | Lỗi và retries | Poison message/backpressure |
| `invalidation.queue.depth` | Công việc local chưa xử lý | Worker nghẽn |
| `invalidation.queue.oldest.age` | Lâu nhất chưa được xử lý | Freshness SLO bị đe dọa |
| `invalidation.source.to.applied.lag` | Commit→apply latency | Source-to-cache freshness |
| `invalidation.revision.gap` | Canonical revision trừ last applied | Số version chưa hội tụ nếu cùng scope/sequence |
| `invalidation.replay.age` | Consumer bao lâu không catch-up được | Offline, log retention và resnapshot risk |

Tên trên là **tên custom gợi ý**, không phải metric built-in của mọi broker/Spring. Scope labels nên dùng dataset/cache-region hữu hạn; không gắn raw tenant ID, productId hoặc eventId vào từng time series.

### 12.4. Redis Streams và consumer groups

Nếu một pipeline dùng Redis Streams, có thể xem thông tin consumer group, pending entries, idle time và last-delivered offset bằng các lệnh quản trị như `XINFO GROUPS`, `XINFO CONSUMERS`, `XPENDING`. Tuy nhiên một Redis instance bị outage có thể làm cả **cache và change queue** mất sẵn sàng; không thiết kế bảo đảm invalidation mạnh phụ thuộc hoàn toàn vào cùng failure domain mà không có replay/canonical source.

~~~bash
# Minh họa khi ứng dụng thực dùng Redis Stream.
redis-cli XINFO GROUPS catalog-invalidation
redis-cli XPENDING catalog-invalidation cache-consumers
~~~

`XPENDING` cho biết pending messages theo consumer group, **không** phải toàn bộ unprocessed work trong các producer/broker khác. Consumer có thể bị lag trước delivery hoặc ack sai; vẫn cần đo source commit watermark và last applied revision.

### 12.5. Đo backlog theo thời gian, không chỉ số messages

Một queue có 100.000 events nhưng consumer xử lý 50.000/s có thể drain trong khoảng 2 giây nếu producer ngừng và cost đồng đều. Một queue có 100 events nhưng mỗi event tốn 2 phút có thể vi phạm SLO nghiêm trọng. Dùng:

~~~text
netBacklogGrowth = enqueueRate - successfulApplyRate
estimatedDrainTime ≈ backlog / sustainedApplyRate
~~~

Giá trị estimated drain time là **ước lượng** khi tasks có cost tương tự và consumer không nhận thêm sự kiện; không thay thế oldest age, actual commit-to-visible và source read consistency. Với event update nhiều lần cùng dataset, có thể coalesce/advance epoch theo version đúng, nhưng **không drop event nhạy** nếu sẽ làm mất thông tin cần cho rebuild.

## 13. Kết nối và hàng đợi trong Redis clients bất đồng bộ

### 13.1. Async không có nghĩa không có giới hạn

Một client Lettuce async có thể nhận nhiều futures/pending commands dù chỉ dùng ít connections. Nếu network chậm hoặc Redis server xử lý chậm, **số lệnh chờ phản hồi** tăng, kéo theo Java objects/futures, buffers, timeout callbacks và GC pressure.

~~~text
Incoming async commands:   15.000/s
Completed commands:        10.000/s
Pending growth:             5.000/s
Sau 30 giây:              ~150.000 pending (nếu không limit/drop)
~~~

Không đánh giá an toàn qua `connected_clients` Redis đơn lẻ. Cần có **in-flight command count**, timeouts, client-side queue/wait (nếu instrumentation hỗ trợ), Netty/event loop CPU, Redis round-trip p95/p99 và buffer memory. Tên metrics thay đổi theo client version; đo bằng instrument wrapper có bounded tags khi native metrics không có.

### 13.2. Các kiểu pending khác nhau

| Trạng thái | Diễn giải | Cách kiểm tra |
| --- | --- | --- |
| Waiting for pool borrow | Chưa lấy được connection | Pool waiters/acquire latency/timeouts |
| Queued client-side | Command đã tạo nhưng chưa write/send được | In-flight/queued-command count, client event loop |
| Sent but no response | Network/server đang xử lý hoặc response trễ | RTT/timeout, Redis CPU/SLOWLOG/network |
| Retries/reconnect | Lệnh có thể bị giữ/phát lại tùy chính sách | Retry count, reconnect rate, duplicate-work risk |
| Application callbacks backlog | Response có nhưng handler/executor chậm | Callback executor queue/run latency |

Phải xem command/client semantics trước khi retry: một lệnh `GET` tương đối an toàn để retry trong một số điều kiện, nhưng `INCR`, `SETNX`, Lua, stream ACK hoặc thao tác lock sau timeout có thể **đã thực thi** phía Redis; retry mù có thể nhân side effects.

### 13.3. Timeout không tự làm hết work

Client request đã timeout nhưng command vẫn có thể đang trên đường xử lý và server có thể thực thi. Khi đo queue/in-flight, phải phân biệt logical request đã trả lỗi với actual pending work còn tồn tại. Kết hợp deadline tổng, command timeout, max queued requests/concurrency và load shedding; đừng chỉ tăng Redis connections để “tiêu” backlog nếu Redis CPU đã quá tải.

### 13.4. Pipeline/batching cũng cần hạn mức

Redis pipelining có thể giảm RTT overhead, nhưng một batch quá lớn làm tăng request/response buffer, memory và latency cho các request khác. Theo dõi batch size, outstanding bytes, queue wait và p99; có upper bound và backpressure. Trong Redis Cluster, pipeline qua nhiều slots/shards có thể bị phân phối thành nhiều subrequests; không suy một batch bằng một network call hay một atomic transaction.

## 14. Kết nối, hàng đợi và memory có thể kéo nhau đổ vỡ

### 14.1. Chuỗi sự cố khi refresh quá nhiều

~~~mermaid
flowchart TD
    A["TTL đồng loạt / Redis cold"] --> B["Cache misses & refresh submissions tăng"]
    B --> C["Refresh queue depth/oldest age tăng"]
    C --> D["Hikari active sát max và pending tăng"]
    D --> E["Source read latency tăng"]
    E --> F["Queue drain rate giảm"]
    F --> G["Tasks/futures sống lâu trong heap"]
    G --> H["GC pause / process RSS tăng"]
    H --> I["Application p99 tăng + client retries"]
    I --> B
~~~

Nhiều người nhìn thấy Hikari pending cuối cùng rồi tăng `maximumPoolSize`, nhưng **nguyên nhân đầu** là số cache miss/refresh jobs đổ về nguồn nhanh hơn khả năng xử lý. Cần đo cùng time axis: miss rate, enqueue rate, queue depth, in-flight source, query p99, GC và HTTP retry attempts.

### 14.2. Phân loại bottleneck bằng chỉ số

| Tình huống | Metric quan sát | Chẩn đoán ưu tiên |
| --- | --- | --- |
| Heap tăng, queue tăng, CPU không cao | Tasks chờ lâu, nhiều closures/futures | Unbounded queue / downstream blocked |
| Redis RSS tăng nhưng `used_memory` ổn | Memory fragmentation/buffers | Kiểm tra allocator/replication/persistence |
| Redis connections tăng liên tục theo requests | Connect/reconnect/borrow churn | Không reuse connections, pool misuse, failover |
| Hikari active=max, pending tăng, DB CPU cao | Source bão hòa | Admission, query cost, traffic amplification |
| Hikari active=max, DB CPU thấp | Long transactions/locks/network leak | Query waits, blocking dependencies, thread dumps |
| Queue depth thấp nhưng oldest age rất cao | Một task bị kẹt/priority starvation | Worker health, deadlock, poison message |
| Hit ratio cao nhưng stale violations tăng | Invalidation queue lag | Source revisions và consumer checkpoint |
| Redis eviction tăng, key count ổn | Capacity churn, cache pollution | Admission, hot keys, maxmemory policy |
| Redis healthy, API p99 tăng | Caffeine GC, JDBC pool hoặc HTTP layer | Kiểm tra toàn tuyến, không chỉ Redis |

### 14.3. Correlation không phải causation

Nếu GC pause và Redis latency cùng tăng, có thể Redis chậm khiến Java futures tích tụ rồi GC tăng, **hoặc** GC stop-the-world làm Redis client event loop bị chậm và timeout giả. Đối chiếu timestamps, thread dumps, command/RTT metrics và controlled experiments. Không chọn sửa Redis memory khi vấn đề thật là queue foreground trong JVM.

## 15. Capacity planning: phối hợp heap, connection và hàng đợi

### 15.1. Budget từng pod

~~~text
Pod memory limit:                  2 GiB
Java heap max:                    1.2 GiB
Caffeine target memory estimate:  180 MiB
Refresh queue capacity:           200 tasks
Redis/JDBC buffers, native stack, metaspace: phần còn lại
Headroom cho GC, burst/serialization: cần được đo
~~~

Các con số này chỉ là minh họa. `Caffeine maximumWeight=180MiB` (nếu dùng weigher) không đồng nghĩa Java heap cache luôn đúng 180MiB, và tổng heap/cache/queue không được tính bằng cách cộng trùng object references. Đo process RSS/cgroup working set và giới hạn container, không chỉ `jvm.memory.used`.

### 15.2. Budget toàn cụm

Giả sử 30 pods, mỗi pod Hikari pool tối đa 20:

~~~text
30 × 20 = 600 JDBC connections tiềm năng.
DB limit tổng: 700 connections (giả định).
Các services khác: 180 connections.
=> Tổng 780 > 700 trước khi tính admin/batch jobs.
~~~

Điều này cho thấy **pool size tốt trên một pod có thể sai trên toàn cụm**, nhất là HPA scale-out. Phải chừa headroom cho writer/maintenance và cân nhắc connection proxy/limiter/workload isolation nếu cần. Tăng số connections không làm source CPU/IOPS tăng.

### 15.3. Từ latency đến concurrency

Nếu backend duy trì 300 source reads/s và mỗi read mất trung bình 80 ms:

\[
L \approx 300 \times 0{,}08 = 24
\]

Khoảng 24 reads cùng hoạt động theo Little's Law trong điều kiện gần ổn định. Nếu cùng throughput nhưng latency tăng lên 400 ms, cần khoảng 120 in-flight; pool 24 sẽ tạo backlog. Phép tính không thay thế benchmark DB, vì service times thay đổi khi contention, transaction locks và query mix tăng.

### 15.4. Queue không phải nơi giấu thiếu capacity

Một queue 20.000 task có thể làm mất hàng phút để drain, trong khi API freshness limit chỉ 10 giây. Chọn queue capacity theo **deadline tối đa × sustained completion rate**, trừ khi task được phép tồn tại lâu độc lập request. Với refresh best-effort có thể coalesce/drop outdated work; với invalidation từ source commit cần durable replay/lag SLO. Đừng lấy cùng queue policy cho cả hai.

### 15.5. Giới hạn số lượng cache keys mới

Nếu workload có 2.000 distinct new keys/s và TTL 120s, có thể gần 240.000 entries cùng tồn tại trước khi kể eviction. Redis value trung bình 2 KiB chưa bao gồm key/allocator overhead; Caffeine cũng giữ object graph riêng trên mỗi pod. Khi cache admission không giới hạn, hệ thống chịu **memory + source misses + queue backlog** cùng lúc. Kết hợp maxSize/maxWeight, TTL, cache admission, source rate limiter và metrics cardinality.

## 16. Dashboard và cảnh báo: đi từ triệu chứng đến nguyên nhân

### 16.1. Một dashboard tối thiểu nên có những hàng nào?

| Hàng dashboard | Biểu đồ nên đặt cạnh nhau | Điều người trực ca tìm |
| --- | --- | --- |
| Người dùng | API RPS, p95/p99, 5xx/429, degraded response | Có đang mất SLO hay không? |
| Cache L1/L2 | Hit/miss/load rate theo vùng; error/timeout | Layer nào gây miss/fallback? |
| JVM/Caffeine | Entries, eviction rate, heap %, GC pause, process RSS | L1 churn, GC pressure hoặc memory leak? |
| Redis memory | used, RSS, maxmemory, fragmentation, evictions, expirations | Redis gần cạn bộ nhớ hay eviction churn? |
| Redis connections | connected/blocked clients, reconnect, command p99 | Pool/network/server bottleneck? |
| Source JDBC | Hikari active/idle/pending/max; borrow latency; DB QPS/p99 | Cache miss có làm DB bão hòa? |
| Refresh tasks | queue depth, oldest age, active workers, rejected, run p99 | Tác vụ nạp/làm mới có tiến triển? |
| Invalidation/CDC | oldest age, applied lag, revision gap, retries | Độ mới sau commit còn trong SLA? |
| Hạ tầng | CPU, network, disk, pod OOM/restarts, HPA replicas | Tài nguyên nào giới hạn thực tế? |

Đừng đặt tất cả thành một con số “cache health = 95%”. Một ứng dụng có 99% hit nhưng outbox lag 5 phút, inventory stale và Redis RSS sát container limit không khỏe.

### 16.2. PromQL mẫu: phải đối chiếu tên series thực

Tên metric Caffeine/Hikari/Micrometer khi chuyển sang Prometheus có thể thay đổi theo phiên bản/exporter và các nhãn. Những query sau **chỉ là mẫu**, cần chỉnh cho metric thực sự xuất hiện:

~~~promql
# Hikari connections pending per application/pool (tên minh họa)
max by (application, pool) (
  hikaricp_connections_pending{application="catalog-api"}
)

# Rate cache hits nếu có counter đã export với _total
sum by (cache) (
  rate(app_cache_hits_total{application="catalog-api"}[5m])
)

# Queue depth của refresh executor đã bind thủ công
max by (executor) (
  app_cache_refresh_queue_depth{application="catalog-api"}
)
~~~

Nếu series `app_cache_hits_total` không tồn tại, phải xem output `/actuator/prometheus` chứ không tạo chart trống và kết luận hit=0. `rate` trên counter cần đủ samples và nên tính nhóm/tags tương thích; không ghép metrics của các cache managers khác nhau mà thiếu phân biệt `layer`.

### 16.3. Cảnh báo hai cấp: sớm và ảnh hưởng thật

| Cấp | Ví dụ điều kiện | Hành động |
| --- | --- | --- |
| **Cảnh báo sớm** | Redis RSS sát container headroom và tăng liên tục; Caffeine eviction rate tăng nhanh | Điều tra capacity/key cardinality, memory pressure |
| **Cảnh báo sớm** | Hikari pending tăng, queue oldest age sát freshness budget | Giảm admission/refresh rate, kiểm tra source |
| **Cảnh báo nghiêm trọng** | API p99 vượt SLO + source pool bị chiếm hết | Bật bounded fallback/load shedding, bảo vệ writes |
| **Cảnh báo nghiêm trọng** | Invalidation commit-to-applied lag vượt stale budget | Bypass/giới hạn cache theo policy, kiểm tra consumer |
| **Cảnh báo nghiêm trọng** | Pod OOM/restart do heap hoặc Redis maxmemory errors | Bảo vệ nguồn trước khi xóa/khởi động lại cache |

Các ngưỡng phải theo **baseline, workload, SLO, số pods và failure domain**, không hardcode “70% memory luôn báo đỏ”. Với traffic ít và tỷ lệ mới cao, vài samples trong 30 giây có thể không đủ tin cậy; dùng window dài phù hợp và tránh alert flapping/hysteresis.

### 16.4. Không đặt raw cache key vào metric label

Một cache có 1 triệu keys nếu được gắn vào `cache_key` tag của mỗi hit/miss sẽ tạo hàng triệu series, làm Prometheus/OTel pipeline quá tải. Chỉ dùng nhãn có cardinality hữu hạn như `application`, `layer`, `cache_name`, `operation`, `result`, `executor`, `pool`, `environment` và `tenant_tier`. Khi cần điều tra một key, dùng sampled traces/structured logs đã redacted, không bật raw sensitive key logging toàn cluster.

### 16.5. Đo từ góc nhìn client lẫn server

Redis `SLOWLOG` là thời gian server xử lý command; client `GET p99` gồm network, queue/borrow và serialization. Hikari pending là wait trong application pool; DB query server latency đo một giai đoạn khác. Không chọn một trong hai làm “toàn bộ latency”. Dùng distributed tracing với spans và sampling hợp lý, bảo đảm không đưa dữ liệu nhạy vào span attributes.

## 17. Instrument thời gian chờ và chạy của task: ví dụ Java

Queue depth chỉ cho biết số task chưa xử lý; thêm `enqueue→start` và `start→finish` giúp xác định đang **thiếu workers** hay **source đang chậm**.

### 17.1. Wrapper đo thời gian chờ/chạy và rejection

~~~java
// MeasuredRefreshSubmitter.java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.concurrent.TimeUnit;
import org.springframework.core.task.TaskRejectedException;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

public final class MeasuredRefreshSubmitter {
    private final ThreadPoolTaskExecutor executor;
    private final Timer queueWait;
    private final Timer taskRun;
    private final Counter rejected;
    private final Counter failed;

    public MeasuredRefreshSubmitter(
            ThreadPoolTaskExecutor executor,
            MeterRegistry registry) {
        this.executor = executor;
        this.queueWait = registry.timer(
                "app.cache.refresh.queue.wait",
                "executor", "catalogRefresh");
        this.taskRun = registry.timer(
                "app.cache.refresh.run",
                "executor", "catalogRefresh");
        this.rejected = registry.counter(
                "app.cache.refresh.rejected",
                "executor", "catalogRefresh");
        this.failed = registry.counter(
                "app.cache.refresh.failed",
                "executor", "catalogRefresh");
    }

    public void submit(Runnable action) {
        long enqueuedAt = System.nanoTime();
        try {
            executor.execute(() -> {
                queueWait.record(
                        System.nanoTime() - enqueuedAt,
                        TimeUnit.NANOSECONDS);
                long startedAt = System.nanoTime();
                try {
                    action.run();
                } catch (RuntimeException failure) {
                    failed.increment();
                    throw failure;
                } finally {
                    taskRun.record(
                            System.nanoTime() - startedAt,
                            TimeUnit.NANOSECONDS);
                }
            });
        } catch (TaskRejectedException queueFull) {
            rejected.increment();
            throw queueFull;
        }
    }
}
~~~

`System.nanoTime()` là đồng hồ monotonic thích hợp để đo **elapsed durations trong một JVM**, không dùng để so timestamp giữa pods. Nếu cần `oldest queued task age` **ngay lúc scrape**, phải giữ metadata của các tasks chưa bắt đầu trong một cấu trúc bounded/được đồng bộ hoặc dùng queue instrument chuyên dụng, tránh quét toàn queue mỗi request. Với task hủy trước khi chạy, còn cần counter cancellation và quan sát cách queue loại task đó; wrapper trên chỉ đếm những task thực sự bắt đầu hoặc bị reject.

### 17.2. Đặt source deadline và bỏ việc hết giá trị

Một refresh task chờ trong queue 30 giây có thể đã vô nghĩa vì một event mới đẩy epoch từ 42 lên 43. Khi worker bắt đầu, kiểm tra revision/generation hiện hành và deadline để **skip stale work** thay vì gọi DB cho dữ liệu cũ. Đo `tasksSkippedObsolete`, không đánh đồng skip hợp lệ với error. Không áp quy tắc bỏ việc tùy tiện cho outbox/CDC events mang nghĩa vụ bảo đảm delivery; cần cơ chế coalescing theo version có chứng minh.

### 17.3. Histogram và percentiles

Timer cung cấp count/total time; histogram/percentile có thể cần cấu hình `distribution`/`publishPercentileHistogram` phù hợp để tính p95/p99 trên nhiều pods. Không lấy trung bình queue wait thay cho tail latency. Nếu sample count quá thấp, p99 dễ nhiễu; đặt SLO alert có minimum traffic và phân biệt executor foreground/background.

### 17.4. Đừng đếm trùng lỗi

Nếu source loader ném exception, có thể cùng lúc xuất hiện:

~~~text
refresh_failed +1
cache_load_failure +1
db_query_timeout +1
http_request_503 +1
~~~

Đây là bốn **điểm quan sát của cùng một hành trình**, không phải bốn sự cố độc lập. Traces/correlation IDs giúp nối sự kiện, dashboard cần chú thích metric semantics để không cộng thô số lỗi rồi báo “4 requests thất bại”.

## 18. Kiểm thử và fault injection cho bộ nhớ, kết nối, hàng đợi

### 18.1. Test queue capacity bằng điều phối xác định

Ví dụ JUnit 5 kiểm tra executor có một worker, một chỗ trong queue và reject task tiếp theo; sử dụng latch thay vì sleep để cố tạo lịch:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import org.springframework.core.task.TaskRejectedException;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

class CacheRefreshQueueTest {
    @Test
    void rejectsWhenWorkerAndQueueAreOccupied()
            throws Exception {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(1);
        executor.setMaxPoolSize(1);
        executor.setQueueCapacity(1);
        executor.initialize();

        CountDownLatch started = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);
        CountDownLatch secondDone = new CountDownLatch(1);

        try {
            executor.execute(() -> {
                started.countDown();
                try {
                    if (!release.await(2, TimeUnit.SECONDS)) {
                        throw new IllegalStateException("Test release timeout");
                    }
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                }
            });

            assertTrue(started.await(2, TimeUnit.SECONDS));
            executor.execute(secondDone::countDown); // 1 queued task

            assertThrows(TaskRejectedException.class,
                    () -> executor.execute(() -> {}));

            assertEquals(1,
                    executor.getThreadPoolExecutor().getQueue().size());
        } finally {
            release.countDown();
            assertTrue(secondDone.await(2, TimeUnit.SECONDS));
            executor.shutdown();
        }
    }
}
~~~

Timeout trong `await` là **giới hạn an toàn của bài test**, không nhằm mong race xảy ra một cách may rủi. Ở môi trường CI, cần xem `TaskRejectedException` wrapping theo Spring version/handler và bảo đảm test teardown không treo nếu assertions thất bại.

### 18.2. Kiểm thử bộ nhớ Caffeine

~~~text
Setup:
  Caffeine maximumSize=100, recordStats enabled.
  Nạp 1.000 keys khác nhau, một phần hot được truy cập lặp.

Verify:
  estimatedSize tiến về vùng bound sau maintenance.
  Không OOM khi keys tiếp tục đến.
  Eviction count/rate tăng theo policy; không nhầm expiry.
  Hot-key hit ratio/reuse và source QPS vẫn được đo.
  Nếu values lớn, so sánh maximumWeight vs maximumSize.
~~~

Đừng assertion rằng `estimatedSize() == 100` **ngay tức thì** sau từng put; Caffeine maintenance/eviction có thể không phản ánh đồng bộ tại mọi điểm. Gọi `cache.cleanUp()` trong unit test khi cần ép maintenance để xác minh giới hạn sau cleanup; benchmark riêng mới phản ánh GC/heap thực.

### 18.3. Kiểm thử kết nối Redis client

Giả lập Redis latency/connection refusal/Redis Cluster failover trong môi trường test. Đo:

- App `Redis GET p99`, timeout types, command in-flight và client pool borrow wait.
- Redis `connected_clients`/`rejected_connections`/`blocked_clients`/SLOWLOG theo chặng thực.
- Connection reconnect rate/churn, buffer/heap usage và event loop responsiveness.
- Không tạo một client/connection mới cho từng request khi client library hỗ trợ reuse.
- Khi Redis timeout, source admission vẫn bảo vệ DB; không biến cache error thành NotFound.

Không dùng `CLIENT KILL`/`FLUSHALL` trên production để thử failure mà không có quy trình được duyệt; các lệnh quản trị có ảnh hưởng rộng tới dữ liệu/clients khác.

### 18.4. Kiểm thử Hikari và DB fallback storm

~~~text
Cache healthy:
  source reads ~200/s; pool active thấp.

Redis outage + L1 cold:
  load 2.000 requests/s.

Kỳ vọng:
  Hikari active <= configured pool max.
  Pending không tăng vô hạn; source rate/bulkhead admission hoạt động.
  API có degraded/503 rõ thay vì 100% timeout.
  Writes quan trọng còn headroom.
  Sau Redis reconnect, cold misses không tạo đợt overload thứ hai.
~~~

Điều kiện `active<=max` chỉ chứng minh pool đã enforce số connections, **không** chứng minh DB sống khỏe. Kiểm tra DB QPS, CPU, locks, p99 và business operations. Test số pod thực với HPA; mỗi pod có pool riêng.

### 18.5. Kiểm thử queue freshness

Cho outbox/CDC consumer tạm dừng trong khi writer vẫn commit revisions. Quan sát:

~~~text
Source revision tăng 41 -> 42 -> 43.
Consumer applied revision giữ 41.
Queue depth/oldest age hoặc broker lag tăng.
Sau resume, consumer catch-up đến 43.
Query/cached result tương ứng đạt freshness contract.
~~~

Test thêm duplicate/out-of-order delivery, crash sau apply trước ack, reconnect khi mất log retention và khả năng resnapshot. Một queue có depth=0 sau khi resume chưa đủ; phải so source revision và đọc dữ liệu thực ở nhiều pods để xác minh.

### 18.6. Test memory pressure theo value size thực

Khởi tạo workload có values nhỏ/lớn, serialized JSON, nhiều entries, expiry churn và concurrent refresh tasks. Đo heap after GC, process RSS/container working set, allocation/GC p99 và Redis used/RSS/evictions. So kết quả trước/sau thay đổi weigher/TTL/admission; đừng chỉ nhìn một heap dump đơn lẻ. Cũng đo time spent in monitoring để tránh instrumentation tự gây overhead lớn.

### 18.7. Checklist fault matrix

| Fault injection | Chỉ số phải thay đổi có lý do | Guardrail mong đợi |
| --- | --- | --- |
| Redis memory gần maxmemory | Eviction/noeviction errors, RSS, source misses | Bounded keys/values, rate admission |
| Redis TCP timeout | Client timeouts, breaker, Hikari pending | Source bulkhead/fallback budget |
| Redis reconnect liên tục | Connected clients/reconnect rate, command RTT | Pool reuse, retries có giới hạn |
| Caffeine max-size churn | Eviction rate, heap allocation, DB QPS | Admission, workload partition |
| Refresh executor queue full | Queue utilization/rejections | Coalesce/drop best-effort, không OOM |
| Outbox consumer lag | Oldest age, source→applied gap | Replay/reconciliation/freshness alert |
| DB query latency tăng 10 lần | Hikari active/pending, source p99 | Query deadline, bulkhead, load shedding |
| HPA từ 5 lên 40 pods | Tổng connection/source QPS | Global quota/max replicas budget |
| Network jitter + retries | In-flight, attempts/request, queue backlog | Deadline/retry budget/jitter |
| Mất pod giữa invalidation | L1 version gap và stale result | Durable event/hard age/reconciliation |

## 19. Tình huống thực hành: đọc đúng tín hiệu, xử lý đúng nút nghẽn

### A. Caffeine entries đứng yên nhưng JVM heap vẫn tăng

`estimatedSize=20000` ổn định nhiều giờ, nhưng heap live data tăng từ 500 MiB lên 1,1 GiB và GC pause tăng. Đội kết luận “Caffeine không tăng entry nên không liên quan”.

**Chẩn đoán:** Số entries không đại diện kích thước value hoặc object graph. Kiểm tra average/p99 value weight, cached mutable large payloads, refresh futures, queue closures và allocation flamegraphs. `maximumWeight`/value admission có thể phù hợp hơn `maximumSize`, nhưng phải đo object size thay vì suy từ entry count.

### B. Redis used_memory ổn nhưng RSS sát container limit

`used_memory=2GiB` gần như không đổi, `used_memory_rss` tăng lên 3,6GiB, container limit 4GiB, một pod Redis bị OOM-kill.

**Chẩn đoán:** Kiểm tra fragmentation, allocator resident memory, replication/AOF buffers, persistence child overhead, RSS trend và cgroup. `maxmemory` không là RSS cap; không tăng maxmemory khi đã sát container limit. Áp headroom và runbook allocator/defrag phù hợp workload.

### C. Redis evicted_keys tăng nhanh nhưng key count không tăng

Sau một frontend rollout, các query mang tracking ID tạo nhiều keys mới. Redis `maxmemory` giữ memory ổn, `evicted_keys` tăng nhanh, DB QPS tăng.

**Chẩn đoán:** Đây là eviction churn/cache pollution. Theo dõi distinct new fingerprints, hit rate theo hot workload và source reads. Sửa canonicalization và admission, không chỉ nâng memory hoặc giảm TTL.

### D. Hikari pending tăng nhưng Redis hit ratio vẫn 97%

Hệ thống vẫn hit cao cho product cards; query báo cáo không cache chiếm DB pool, `hikaricp.connections.pending` tăng liên tục.

**Chẩn đoán:** Không dùng hit ratio tổng làm bằng chứng DB nhẹ. Phân vùng theo endpoint/query class, xét query p99, Hikari usage và worker queues. Giới hạn report concurrency hoặc tách source pool, không vội tăng TTL product cards.

### E. Hikari active sát max nhưng DB CPU thấp

Hikari 24 connections đều active, pending tăng; CPU DB chỉ 20%. Một số transactions đang chờ row locks hoặc service giữ connection khi gọi HTTP downstream.

**Chẩn đoán:** Kiểm tra transaction duration, wait events, locks, pool usage timer và thread dumps. Tăng DB CPU không giúp xử lý lock contention; sửa transaction scope, deadlines và long-running operations.

### F. Redis connected_clients tăng theo RPS

Mỗi HTTP GET tạo một Redis connection mới rồi đóng, TLS handshake và reconnect rates tăng. `connected_clients` dao động, nhưng p99 command RTT tăng.

**Chẩn đoán:** Kiểm tra client lifecycle, connection reuse/pooling theo Lettuce/Jedis mode, connection churn và TCP/TLS overhead. Không dựa vào số sockets tại một thời điểm; đo connect/disconnect rate và app Redis operation latency.

### G. Redis connected_clients ít nhưng async commands xếp hàng

Lettuce dùng một shared connection, `connected_clients` chỉ vài chục. App tạo 100.000 async Redis operations trong vài giây; futures/buffers tăng làm heap GC nặng.

**Chẩn đoán:** Đo in-flight commands, pending bytes/callback queue, event loop responsiveness và Redis p99. Async không phải unbounded throughput; đặt concurrency/admission và max pending command budgets.

### H. Queue depth chỉ 5 nhưng refresh đã chậm 15 phút

Một worker giữ task do source timeout không kết thúc; 5 tasks khác chờ. `queue.depth` nhìn thấp nên không ai phản ứng.

**Chẩn đoán:** Đo queue oldest age, task wait p99, active workers, task run duration và timeouts. Số lượng công việc không tự đại diện độ mới. Cần cancellation/deadline và bảo đảm workers hồi phục.

### I. Refresh queue tăng nhưng đội tăng thread count

Executor tăng từ 8 lên 64 threads. Queue ngắn đi, nhưng Hikari pending tăng và DB p99 từ 100 ms lên 2 giây.

**Chẩn đoán:** Đã chuyển backlog từ queue ứng dụng sang connection pool/DB. Chọn concurrency theo source safe budget, ưu tiên single-flight và admission; không tối ưu queue length bằng cách dồn tất cả task xuống downstream.

### J. Invalidation queue rỗng nhưng product list vẫn stale

Consumer đã ACK event rev42 trước khi thao tác Redis thành công. Broker queue depth=0, Redis epoch vẫn rev41, API nhiều pod trả kết quả cũ.

**Chẩn đoán:** Queue depth không chứng minh cache applied. Cần last source vs applied revision, ack ordering, idempotent retry và reconciliation; kiểm tra commit-to-visible trên nhiều pods. Không chỉ tăng consumer workers.

### K. Consumer retry làm cùng một event xử lý mãi

Event `rev42` có payload không tương thích schema. Consumer retry liên tục, queue oldest age tăng, completion rate giảm nhưng received rate cao.

**Chẩn đoán:** Phân loại poison message và schema migration, dead-letter/recovery strategy có kiểm soát; không ACK bỏ sự kiện quan trọng rồi coi hệ thống đã mới. Theo dõi retry attempts, last successful apply, revision gap và khả năng replay/rebuild.

### L. Redis Cluster tổng còn RAM nhưng một shard bị nóng

Shards A/B còn 50% memory, shard C chạm `maxmemory` và eviction cao; keys có hash tag cùng tenant bị dồn về một slot.

**Chẩn đoán:** Quan sát memory/commands/clients/latency **theo từng Redis node**. Kiểm tra hash tags, key distribution, hot tenant, topology, shard capacity và resharding plan. Không lấy average memory của cả cluster làm capacity headroom thật.

### M. Caffeine refresh hoàn tất nhưng data vẫn cũ

Refresh executor queue về 0, cache `loadSuccessCount` tăng, nhưng loader đọc DB replica lagging, trả revision 41 khi DB primary đã 42.

**Chẩn đoán:** Task success không chứng minh freshness. Theo dõi source snapshot revision, replica lag và minimum revision; không cache value rev41 dưới key/epoch42 nếu hợp đồng yêu cầu newer snapshot.

### N. Cold cache sau Redis failover làm nguồn nghẽn

Redis trả PING thành công, breaker đóng, nhưng nhiều keys bị mất và mọi pods đồng thời load DB. Hikari pending, source QPS và refresh queue tăng mạnh.

**Chẩn đoán:** “Redis healthy” khác “cache warm”. Giữ source admission/bulkhead khi recovery, warm hot keys có pacing, theo dõi hit rate và source p99 rồi mới gỡ degraded mode.

### O. HPA scale-out làm DB vượt giới hạn connections

20 pods × Hikari pool 20 đã là 400 connections. HPA scale 50 pods → có thể tới 1.000, DB limit là 700 cộng các services khác.

**Chẩn đoán:** Theo dõi max HPA replicas và tổng connections. Cấu hình local pool/concurrency theo **global DB budget**, dự phòng write path. Scale app không có nghĩa scale nguồn tương ứng.

### P. Micrometer tự trở thành đối tượng chịu tải

Đội thêm tag `cache_key` cho `cache.gets`. Một triệu unique search keys tạo một triệu metric series, Prometheus tăng memory và scrape latency.

**Chẩn đoán:** Metric labels phải bounded; dùng tên cache, operation, layer, workload class, result. Khóa cụ thể chỉ xuất hiện trong tracing được sampling/redaction hoặc công cụ điều tra có phân quyền. Observability phải có ngân sách cardinality riêng.

### Q. Đội hiểu sai cumulative counter thành lỗi tức thời

Redis `evicted_keys=3_000_000` khiến alert cứ đỏ dù hôm nay không có eviction mới, vì con số cộng dồn từ một incident cũ.

**Chẩn đoán:** Sử dụng `rate(evicted_keys[5m])`/increase theo exporter thực, chú ý counter reset sau restart và scrape gaps. Giám sát memory và source QPS cùng thời gian thay vì ngưỡng tuyệt đối của counter.

### R. SLOWLOG ngắn nhưng Redis GET p99 cao

Redis server xử lý GET nhanh, `SLOWLOG` ít entry, nhưng app p99 800 ms. Connections bị borrow wait lâu hoặc network/event loop/client callbacks nghẽn.

**Chẩn đoán:** `SLOWLOG` không đo network/connection-pool wait. Kiểm tra client-side command latency, pool waiters, Netty event loop, garbage collection, network retransmits và Redis server CPU. Tìm bottleneck ở đúng chặng.

### S. Queue full nhưng rejection không được đo

ThreadPoolTaskExecutor queueCapacity=200, executor AbortPolicy. Task submit bị reject, caller nuốt exception. Dashboard queue depth ổn định ở 200, nhưng cache refresh thất bại hàng loạt.

**Chẩn đoán:** Instrument `rejected` và failed/timeout riêng. Với refresh best-effort có thể coalesce/retry có hạn hoặc phục vụ stale trong hard budget; với invalidation bắt buộc không được drop event im lặng. Số queue depth không phản ánh số tác vụ bị từ chối.

### T. Giảm TTL làm Redis memory đẹp nhưng source load tăng

Redis memory usage giảm khi TTL từ 5 phút xuống 20 giây, nhưng cache miss và DB QPS tăng đến mức p99 xấu.

**Chẩn đoán:** Dung lượng, độ mới và tải nguồn phải cân bằng theo business SLO. So cache hit/miss, source QPS, stale violations, memory/evictions, queue age; cân nhắc admission, weight limits và targeted invalidation thay vì chỉ rút TTL.

### U. Task queue chưa đầy nhưng API đã vi phạm deadline

Executor queue có capacity 10.000 và hiện mới 3.000 tasks. Completion rate 100/s, mỗi task cần ~1 giây run; nhiều tasks đợi hàng chục giây, trong khi HTTP deadline chỉ 800 ms.

**Chẩn đoán:** Queue utilization chưa full không có nghĩa an toàn. Đo oldest age và p95/p99 wait so với deadline; queue bound phải tính từ **latency budget và drain rate**, không chỉ từ memory limit. Foreground requests không nên chờ một backlog quá hạn.

### V. Redis client retry sau timeout làm tăng side effects

Một cache service sử dụng Redis `INCR` để cập nhật rate counter; client timeout sau khi lệnh đã thực hiện, tự retry mà không có idempotency. Counter tăng hai lần, đồng thời pending command count tăng.

**Chẩn đoán:** Timeout không chứng minh chưa thực thi. Phân biệt read-only GET với state-changing Redis operations; thiết kế atomic/idempotent protocol hoặc xử lý ambiguous outcome, không retry mù. Đo retries cùng command type, không chỉ số client timeouts.

## 20. Checklist triển khai quan sát bộ nhớ, kết nối và hàng đợi

### 20.1. Hiểu rõ tài nguyên và hợp đồng dữ liệu

- [ ] Vẽ đường đọc L1 Caffeine → Redis L2 → DB/API source; liệt kê từng bộ nhớ, connection pool, executor và event queue liên quan.
- [ ] Có owner và SLO theo cache region/workflow, gồm API p95/p99, source QPS, độ mới và correctness.
- [ ] Phân biệt query-key/cardinality, số entries, bytes/weight, heap/RSS, fragmentation và container limits.
- [ ] Phân biệt cache hit, miss, expired, evicted, invalidated, Redis unavailable và source unavailable.
- [ ] Không để việc thêm metric/log làm tiết lộ tenant/user identifiers hoặc làm tăng time-series cardinality không giới hạn.

### 20.2. Caffeine và JVM

- [ ] Cache có `recordStats()` nếu cần hit/miss/load/eviction; đã xác minh meter binder/metrics thực sự hiện diện.
- [ ] Theo dõi `estimatedSize` và capacity config, cache hit/miss/eviction rate, load duration/errors.
- [ ] Với value size không đồng đều, đã cân nhắc `maximumWeight`/weigher và đo heap/object size thực.
- [ ] Theo dõi heap used/live data, GC pause, allocations, process RSS và container memory working set.
- [ ] Quan sát từng pod (max/trend), không chỉ trung bình cluster; có cảnh báo OOM/restart.
- [ ] Expiry, eviction, invalidation được đo bằng đúng metric, không dùng eviction counter đại diện tất cả thao tác xóa.
- [ ] Không cho cache key/TTL thay đổi theo input không giới hạn gây entry churn và pressure không thể quan sát.

### 20.3. Redis memory và connections

- [ ] `INFO memory/stats/keyspace/clients/commandstats` được thu thập có bảo mật theo từng Redis node/shard.
- [ ] Xem `used_memory`, `used_memory_rss`, fragmentation, `maxmemory` và headroom container cùng nhau.
- [ ] Theo dõi `evicted_keys`/`expired_keys` theo rate, cùng keyspace hits/misses và DB source QPS.
- [ ] Có alert cho eviction churn, noeviction write failures, RSS growth, hot shard và bất thường key count.
- [ ] Đã phân loại Lettuce shared/async connections, Jedis pool/borrow wait, blocking/pubsub connections.
- [ ] Thu command p95/p99 từ client và server-side SLOWLOG/LATENCY, không đồng nhất chúng.
- [ ] Có giới hạn async pending commands/buffers, retries và reconnect churn; Redis socket count thấp không đủ chứng minh an toàn.
- [ ] Không dùng `CLIENT LIST`, `KEYS *` hoặc scan toàn keyspace trên mỗi request để làm monitoring/quota.

### 20.4. Hikari/source và hệ thống nhiều pods

- [ ] Thu Hikari active/idle/pending/max, connection acquire/usage/timeout; quan sát DB sessions/locks/query latency.
- [ ] Đã tính tổng pool size/concurrency theo max HPA replicas và các workloads khác, chừa headroom cho writes.
- [ ] Cache miss/refresh/source fallback đi qua rate/concurrency admission; không dồn toàn bộ traffic vào DB khi Redis outage.
- [ ] Source query có deadline, cancellation/retry budget, bulkhead và query-cost limit theo workload.
- [ ] Pool pending cao được điều tra cùng DB p99/CPU/locks, không tự tăng pool size vô hạn.
- [ ] Test Redis outage/cold recovery với source QPS, Hikari pending và API p99 thực, không chỉ unit test cache hit.

### 20.5. Executor, task queue, outbox và CDC

- [ ] Refresh/prewarm/invalidation executor có workers/queue bounded, chính sách rejection rõ và thread names.
- [ ] Thu queue depth/capacity, oldest task age, wait p95/p99, run p95/p99, active workers, completion/failure/rejection.
- [ ] Có giới hạn task payload size, wait deadline, retries và in-flight source work; không để queue vô hạn hút heap.
- [ ] Với refresh, duplicate tasks có thể coalesce/skip obsolete theo epoch; với invalidation phải bảo toàn event obligations.
- [ ] Theo dõi outbox/CDC received, applied, failed, retry age, last source/applied revision và commit-to-visible lag.
- [ ] Không coi queue depth=0 hoặc consumer ACK là bằng chứng data đã hội tụ; test readback/query freshness theo nhiều pods.
- [ ] Có replay/reconciliation/resnapshot khi consumer offline, event out-of-order hoặc retention log không đủ.
- [ ] Khi Redis client async, có pending count/bytes, command p99 và backpressure; không để futures tăng không giới hạn.

### 20.6. Dashboard, cảnh báo, triển khai và bảo mật

- [ ] Đã xác minh tên metric/thẻ thực trong `/actuator/metrics`, `/actuator/prometheus` và exporter Redis/JVM/DB đúng phiên bản.
- [ ] Actuator/Prometheus endpoints không public vô điều kiện; có phân quyền và network policy.
- [ ] Có dashboard theo app/pod, Redis shard, pool, executor, region và workflow quan trọng.
- [ ] Các counter tích lũy được diễn giải bằng rate/increase với cửa sổ đo phù hợp; không so `evicted_keys` cumulative với “evictions/s”.
- [ ] Có cảnh báo sớm theo memory headroom, queue wait/oldest age, Hikari pending và Redis command p99.
- [ ] Có cảnh báo ảnh hưởng thật theo API SLO, source overload, stale violations, failed invalidation và OOM.
- [ ] Nhãn metric có cardinality hữu hạn; raw cache keys, product IDs, token, arbitrary SQL và URL query không được đưa vào tags.
- [ ] Có sampled traces phân biệt Redis client RTT, pool borrow, source query, queue wait, task processing.
- [ ] Có owner cho từng cảnh báo và runbook triage/capacity planning; không dùng metric không ai xử lý được.
- [ ] Các thay đổi TTL, eviction, pool size và worker count được đánh giá bằng load test, không chỉ bằng một biểu đồ đẹp.

### 20.7. Runbook chẩn đoán nhanh khi p99 bắt đầu tăng

**Bước 1 — Xác định triệu chứng:** API p99 và 5xx/degraded response tăng ở workload nào, từ pod/vùng nào? Có tác động tới giao dịch cần dữ liệu hiện hành không? Tránh tắt stale/authorization checks chỉ để giữ 200.

**Bước 2 — Xem layer có thay đổi trước:** Caffeine miss/eviction/GC, Redis RTT/memory/clients, Hikari pending, queue age hoặc source query latency. Dùng chung timeline và phân theo cache region; không dừng điều tra ở “Redis PING vẫn OK”.

**Bước 3 — Bảo vệ nguồn:** Khi cache miss/fallback tăng, áp source admission/bulkhead, giới hạn retries/refresh và ưu tiên critical writes. Nếu nguồn gần saturation, trả degraded/stale có hard age hoặc reject theo business contract, không xóa toàn cache vô điều kiện.

**Bước 4 — Phân biệt bệnh lý:** Heap/RSS tăng từ values hay pending tasks? Redis memory ổn nhưng eviction churn? Connection leak hay reconnect storm? Queue sâu vì arrival cao hay worker xử lý chậm? CDC lag vì event backlog hay invalidation apply lỗi?

**Bước 5 — Khôi phục có kiểm soát:** Sau Redis failover, giữ source quotas khi cache cold, warm hot keys theo pacing và xác minh Caffeine L1/Redis L2/source revision hội tụ. Với CDC, đối chiếu last source và last applied revision, replay/reconcile nếu có gap.

**Bước 6 — Hậu kiểm:** Lưu mốc sự cố, biểu đồ memory/connection/queue, source QPS/p99, event lag và hành vi client; điều chỉnh budgets/runbook và regression tests. Không tuyên bố thành công chỉ vì memory giảm nếu DB overload hoặc dữ liệu stale vượt SLO.

### 20.8. Bốn câu hỏi trước khi đóng cảnh báo

1. **Bộ nhớ có đủ headroom thật?** Đã xem Caffeine heap/GC và Redis `used_memory`, RSS, buffers, eviction theo từng node/pod chưa?
2. **Kết nối có đang nghẽn?** Redis client wait/in-flight, Hikari active/pending và DB CPU/locks đã hội tụ chưa?
3. **Hàng đợi có thực sự bắt kịp?** Queue depth, oldest age, rejections, completed/failed tasks và last applied revision đã đúng chưa?
4. **Người dùng nhận kết quả đúng?** API p99, source QPS, freshness commit-to-visible, security decisions và HTTP/CDN cache đã đạt contract chưa?

### 20.9. Bảng tóm tắt chẩn đoán

| Nếu thấy... | Trước hết hãy kiểm tra... | Không nên phản xạ bằng... |
| --- | --- | --- |
| Redis RSS cao | used vs RSS, allocator, replica buffers, container headroom | Tăng `maxmemory` ngay |
| Caffeine churn cao | Distinct-key rate, hot-key reuse, eviction, value weight | Chỉ tăng `maximumSize` |
| Redis client timeouts cao | Client borrow/queue, event loop, network RTT, server CPU | Tăng mọi timeout vô hạn |
| Hikari pending cao | DB slow queries/locks, source admission, pool capacity toàn cụm | Tăng JDBC pool mỗi pod |
| Refresh queue sâu | Arrival/completion, task wait/run, source budget | Tăng threads tới khi DB quá tải |
| CDC queue rỗng nhưng stale | Last applied revision, checkpoint, L1 reconciliation | Coi broker là nguồn sự thật |
| Hit ratio cao nhưng API chậm | Query mix, source p99, GC, retries, HTTP/CDN | Chỉ tối ưu hit ratio |
| Redis recovered nhưng DB đang tải cao | Cache cold, miss rate, paced warmup và fallback quota | Tắt rate limiter ngay |

**Ghi nhớ:** Quan sát DATA_CACHING không kết thúc ở hit/miss. **Bộ nhớ** cho biết các bản sao có đang chiếm tài nguyên và bị eviction; **kết nối** cho biết Redis, pool JDBC và các downstream có đang chịu nổi số công việc đồng thời; **hàng đợi** cho biết tác vụ refresh/invalidation có kịp phục vụ yêu cầu độ mới hay không. Phải nhìn chúng **trên cùng timeline**, kết hợp source QPS, request p95/p99, revision lag, quyền truy cập và correctness. Khi bộ nhớ, kết nối hoặc queue chạm giới hạn, biện pháp đúng thường là **giảm tải có điều khiển, giới hạn concurrency, sửa admission và bảo vệ freshness contract**, không phải chỉ tăng bộ nhớ/pool/worker để đẩy nút nghẽn sang tầng kế tiếp.
