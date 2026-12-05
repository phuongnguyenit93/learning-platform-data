# Theo dõi và điều chỉnh chính sách theo tải thực tế

> **Module:** DATA_CACHING · **Chương:** Dung lượng và loại bỏ
>
> Một cache có TTL 10 phút, giới hạn 100.000 key và eviction theo LRU chưa chắc là cache hiệu quả. Giá trị của cấu hình phụ thuộc vào phân bố truy cập, kích thước value, tốc độ cập nhật nguồn, giới hạn độ mới và lưu lượng khi cache mất dữ liệu. Bài học hướng dẫn một vòng lặp vận hành **đo → giải thích → đặt giả thuyết → thử nghiệm → đánh giá → giữ hoặc hoàn tác** để tối ưu Caffeine, Redis và Spring Cache mà không đánh đổi tính đúng đắn lấy hit rate.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Xây dựng bộ chỉ số theo dõi **hit/miss, expiration, capacity eviction, dung lượng, giá trị cache, độ trễ và tải nguồn** theo đúng ý nghĩa.
2. Phân biệt cache thiếu RAM, TTL quá ngắn, key cardinality cao, cold start, invalidation liên tục và cache stampede.
3. Thiết lập quy trình đo baseline, canary, so sánh workload, thay một biến và kiểm tra hiệu quả bằng SLO.
4. Điều chỉnh TTL, maximum size/weight, Redis maxmemory-policy, admission, giới hạn value và chống miss đồng thời dựa trên dữ liệu.
5. Triển khai observability cho Caffeine/Redis/Spring Cache, kèm bảo vệ thông tin nhạy cảm và kế hoạch quay lui.

## 2. Đặt mục tiêu trước khi nhìn hit rate

Mục tiêu của module DATA_CACHING là **giảm độ trễ và tải nguồn dữ liệu**, nhưng cache vẫn phải đáp ứng **độ đúng, độ mới và giới hạn dung lượng**. Một tỷ lệ hit cao không có giá trị nếu cache trả bản cũ vượt hợp đồng hoặc chiếm nhiều RAM hơn lợi ích đem lại.

Ví dụ một API danh mục có:

- Ngân sách độ mới: mô tả sản phẩm có thể cũ tối đa 2 phút; bước xác nhận thanh toán **không** dùng giá/stock cache làm nguồn quyết định.
- Mục tiêu hiệu năng: p95 latency dưới ngưỡng được thống nhất cho nhóm request đọc; không chỉ theo dõi trung bình.
- Giới hạn nguồn: DB có ngân sách read QPS và connection pool, cần giữ khoảng trống cho truy vấn không qua cache.
- Giới hạn tài nguyên: ngân sách RAM/heap, băng thông Redis, CPU encode/decode và chi phí vận hành.
- Yêu cầu phục hồi: khi Redis mất toàn bộ key hoặc một JVM Caffeine restart, nguồn không bị quá tải bởi miss burst.

Một *policy* chỉ tốt khi đáp ứng **đồng thời** các ràng buộc này. Giải pháp tăng TTL có thể nâng hit rate nhưng làm bản sao cũ lâu hơn. Giải pháp tăng RAM có thể giảm eviction nhưng không sửa lỗi stale, key thiếu tenant hay request miss do chưa từng có dữ liệu.

### Một ma trận SLO đề xuất

| Mục tiêu | Cách kiểm chứng | Điều không được suy diễn |
| --- | --- | --- |
| Tính đúng đắn và cách ly tenant | Test quyền, version, invalidation, audit tình huống cũ | Hit rate 99% **không** chứng minh đúng |
| Độ mới | Phân bố tuổi bản sao, revision gap, số lần vượt stale budget | TTL 120 giây không chứng minh source vừa đọc là mới |
| Độ trễ | p50/p95/p99 API, cache lookup, source read, serialize | Average latency tốt không bảo đảm p99 |
| Bảo vệ nguồn | DB/API QPS, CPU, pool, timeout, tải ở cold start | Miss rate giảm không luôn làm tải nguồn giảm tương ứng |
| Dung lượng | RAM/RSS/heap, số entry, kích thước value, eviction | Giới hạn số entry không phải giới hạn byte tuyệt đối |
| Chi phí phục hồi | Thời gian warm cache, peak miss, concurrent load/key | Cache chạy ổn hôm nay không chứng minh chịu restart |

## 3. Hiểu đúng từng loại sự kiện

Một value có thể không được trả vì bốn lý do rất khác nhau:

| Sự kiện | Đặc điểm | Điều chỉnh thích hợp |
| --- | --- | --- |
| **Expiration** | TTL/expiry policy đã đến hạn; key không còn hợp lệ | Xem thời gian tái sử dụng và freshness budget; cân nhắc TTL hoặc refresh |
| **Capacity eviction** | Cache cần chỗ; key bị loại trước khi hết TTL | Xem working set, size, admission, eviction policy và độ lớn payload |
| **Explicit invalidation** | Ứng dụng xóa key do cập nhật nguồn, đổi version hoặc thao tác quản trị | Xem tần suất ghi, phạm vi invalidate và đường đồng bộ sự kiện |
| **Cold miss** | Key chưa được nạp, cache vừa khởi động hoặc query có key mới | Xem key cardinality, warmup, khả năng tái sử dụng, stampede |

**Một lần cache miss không cho biết nguyên nhân.** Expiration và eviction là sự kiện theo **key**, trong khi nhiều request có thể miss cùng key đó trước khi cache được làm mới. Ngược lại, một key bị evict nhưng không bao giờ được truy cập lại sẽ không làm tăng số miss trong tương lai.

~~~mermaid
flowchart TD
    A["Quan sát miss rate hoặc source QPS tăng"] --> B{"Có lỗi cache/cold start?"}
    B -->|Có| C["Đo outage, restart, fallback, warmup"]
    B -->|Không| D{"Expired removals tăng?"}
    D -->|Có| E["Xem TTL, reuse interval, dữ liệu cũ cho phép"]
    D -->|Không| F{"Capacity eviction tăng?"}
    F -->|Có| G["Xem RAM, working set, value size, admission/policy"]
    F -->|Không| H["Xem key cardinality, invalidation, query biến thể"]
    C --> I["Đo tác động lên source, p95/p99 và correctness"]
    E --> I
    G --> I
    H --> I
~~~

Sơ đồ là bước phân loại ban đầu, **không phải thuật toán quy nguyên nhân tuyệt đối**. Trong thực tế expiration, eviction, invalidation và cold miss có thể xảy ra đồng thời; cần đối chiếu timestamp của deployment, tốc độ thay đổi key và workload.

## 4. Thiết kế dashboard theo đường đọc thực tế

Hãy đo **đường đọc toàn API** trước, sau đó phân rã chi phí theo tầng cache:

~~~text
request
  -> authorize + normalize + key
  -> L1 Caffeine GET
       hit  -> return
       miss -> L2 Redis GET
                   hit  -> populate L1 (nếu chính sách cho phép) -> return
                   miss -> source GET -> SET L2 -> SET L1 -> return
~~~

Không cộng hit rate của L1 và L2 rồi báo đó là hit rate toàn tuyến. Nếu 100 request có 70 hit L1; trong 30 miss L1 có 20 hit L2:

~~~text
L1 hit rate trên mọi request = 70 / 100 = 70%
L2 hit rate trên lượt có tra L2 = 20 / 30 = 66,7%
Tỷ lệ tránh đọc nguồn = (70 + 20) / 100 = 90%
Tỷ lệ đi nguồn = 10 / 100 = 10%
~~~

Đây là mô hình đơn giản mỗi miss chỉ gây một source read; thực tế cần tính cả request bị bypass cache, negative cache, coalescing, refresh nền, batch query và lỗi.

### 4.1. Những metrics cốt lõi

| Nhóm | Chỉ số | Lý do cần đo |
| --- | --- | --- |
| Tra cứu | Hits, misses, request count **theo cache name/tầng**, hit rate | Xác định khả năng tái sử dụng và chi phí mỗi tầng |
| Vòng đời | Expired removal, size eviction, explicit invalidate, replace | Phân biệt lý do rời cache |
| Dung lượng | Cache entry count, value size p50/p95/p99, used bytes, heap/RSS, fragmentation | Kiểm tra working set và overhead thực tế |
| Truy vấn nguồn | QPS, latency, CPU/connection pool, timeout, query nóng | Cache có thật sự giảm tải DB/API không? |
| Độ trễ | API p50/p95/p99, cache GET, serialize/decode, source read, cache SET | Chẩn đoán đuôi chậm do Redis mạng hoặc payload |
| Chất lượng dữ liệu | Stale age, revision gap, invalidation lag, lỗi scope/tenant | Không để tuning làm sai dữ liệu |
| Khả năng phục hồi | Cache unavailable, failover, cold-start miss burst, retry, simultaneous loaders | Bảo vệ nguồn khi cache không ổn định |
| Phân bố nhu cầu | Key cardinality theo nhóm, top hot-key **được ẩn danh**, payload histogram | Ước tính có bao nhiêu key đáng được giữ |

Đặc biệt, **đừng đưa toàn bộ cache key, user ID, truy vấn nhạy cảm hay token vào nhãn metrics**. Cardinality có thể bùng nổ và gây rò rỉ dữ liệu. Ưu tiên nhãn hữu hạn: cache name, tầng L1/L2, kết quả hit/miss, lý do removal, nhóm API, nhóm kích thước value. Khi điều tra một key cụ thể, dùng log có kiểm soát và cơ chế ẩn danh/giới hạn truy cập.

### 4.2. Đọc bộ đếm theo khoảng thời gian

Các bộ đếm như Redis `keyspace_hits`, `keyspace_misses`, `expired_keys`, `evicted_keys` thường là số tích lũy. Hãy đo tốc độ trong khoảng:

~~~text
delta_hit  = hits(t1) - hits(t0)
delta_miss = misses(t1) - misses(t0)
hit_rate   = delta_hit / (delta_hit + delta_miss)

evictions_per_sec = (evicted(t1) - evicted(t0)) / seconds(t1 - t0)
expired_per_sec   = (expired(t1) - expired(t0)) / seconds(t1 - t0)
~~~

Khi instance restart, bộ đếm có thể reset, vì vậy phải xử lý reset đúng cách thay vì tính delta âm. Tách các nhóm workload có hành vi khác nhau; tỷ lệ hit của cache catalog không nên trộn với cache truy vấn tìm kiếm có key gần như duy nhất.

**Không chia expired_keys hoặc evicted_keys cho cache misses rồi kết luận đó là phần trăm miss vì mỗi nguyên nhân.** Một expired key có thể tạo nhiều miss; một eviction có thể không tạo miss nào. Để quy nguyên nhân, cần thử nghiệm kiểm soát, event removal hoặc tracing theo nhóm và thời gian.

## 5. Ước lượng working set và nhu cầu bộ nhớ

**Working set** là tập key được truy cập trong khoảng đủ gần để việc giữ chúng có ích. Nếu khả năng chứa nhỏ hơn tập key thực sự tái sử dụng, cache bị churn: nhiều key vừa nạp đã bị đẩy ra rồi lại cần tải.

Một ước lượng thô:

~~~text
payload_bytes ≈ entries_resident × average_serialized_value_size
real_memory   ≈ payload_bytes + key/metadata + allocator/GC/fragmentation + overhead
~~~

Ví dụ 150.000 value × trung bình 8 KiB:

~~~text
150.000 × 8.192 byte = 1.228.800.000 byte
                     ≈ 1,145 GiB chỉ tính payload
~~~

RAM thực tế có thể lớn hơn đáng kể vì key, Redis data structures, allocator, fragment, object header và heap overhead của Java. Đối với Caffeine, kích thước object Java trong heap không bằng JSON/Protobuf byte size. Đối với Redis, số `used_memory` cũng không phải RSS thực tế và có thể khác RAM của toàn quá trình Redis.

Không nên quyết định capacity chỉ dựa trên kích thước **trung bình**: một vài value 5 MiB có thể chiếm phần lớn RAM dù p50 chỉ 1 KiB. Hãy quan sát p95/p99 size, tỷ lệ payload ở các nhóm, entry overhead và mức thay đổi theo thời gian.

### 5.1. Tham số truy vấn tạo ra bùng nổ số key

Với 100 tenant, 3 locale, 50 tổ hợp bộ lọc, 20 trang và 2 cách sort, có tới:

~~~text
100 × 3 × 50 × 20 × 2 = 600.000 tổ hợp key khả dĩ
~~~

Không có nghĩa 600.000 key luôn nằm trong RAM; số resident phụ thuộc truy cập, TTL và eviction. Tuy vậy, nếu đa số tổ hợp chỉ được hỏi đúng một lần, tăng `maxmemory` không nhất thiết tăng hit rate. Những hướng cần ưu tiên trước là chuẩn hóa cache key, giới hạn page/filter, chỉ cache nhóm truy vấn phổ biến hoặc cache phép tính/phần dữ liệu dùng chung.

### 5.2. TTL cũng tác động lên occupancy

Với key ít lặp lại, TTL dài làm các value tồn tại lâu hơn và khiến số resident tăng. Một mô hình rất đơn giản cho key **mới, mỗi key chỉ được ghi một lần**:

~~~text
resident_keys ≈ unique_key_arrival_rate × TTL_seconds
~~~

Ví dụ 50 key khác nhau/giây × TTL 600 giây ≈ 30.000 key tồn tại nếu không eviction. Công thức chỉ để ước lượng nhanh; không áp dụng nguyên xi cho hot key được cập nhật, expiry-after-access, refresh, rate biến động hoặc nhiều tầng cache.

Nếu tăng TTL từ 60 lên 600 giây để nâng hit rate, số entry có thể tăng mạnh. Vì vậy phải đánh giá **cả độ mới và dung lượng** trước khi thay TTL.

## 6. Theo dõi Caffeine trong ứng dụng Java

Caffeine phù hợp với cache trong JVM và có thể hỗ trợ ghi thống kê, giới hạn size/weight, TTL và removal listener.

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.RemovalCause;
import java.time.Duration;

// ProductCard là DTO/cache value bất biến của ứng dụng.
Cache<String, ProductCard> cache = Caffeine.newBuilder()
    .maximumSize(20_000)
    .expireAfterWrite(Duration.ofMinutes(3))
    .recordStats()
    .removalListener((String key, ProductCard value, RemovalCause cause) -> {
        if (cause == RemovalCause.EXPIRED) {
            metrics.increment("cache.removal", "cause", "expired");
        } else if (cause == RemovalCause.SIZE) {
            metrics.increment("cache.removal", "cause", "size");
        } else if (cause == RemovalCause.EXPLICIT) {
            metrics.increment("cache.removal", "cause", "explicit");
        }
    })
    .build();
~~~

Trong mã ví dụ, `metrics` là facade đo đạc giả định, chưa phải một lớp có sẵn của Caffeine; phải thay bằng Micrometer/observability của ứng dụng. Cần import/dependency Caffeine và DTO thực tế. Đoạn minh họa không chạy nếu thiếu `metrics`, do đó nên xem như khung tích hợp.

**Điểm cần hiểu về thống kê:**

- `recordStats()` cho phép thu cache hit, miss, load, eviction tổng hợp theo API Caffeine.
- `RemovalCause.EXPIRED` và `RemovalCause.SIZE` giúp phân biệt xóa do hết hạn và do capacity; `EXPLICIT` là ứng dụng chủ động xóa, còn `REPLACED` là thay thế value.
- Callback removal không phải nơi thực thi logic quan trọng hoặc phép gọi mạng chậm. Nó có thể được chạy bất đồng bộ theo cơ chế thư viện; không kỳ vọng callback xảy ra đúng microsecond TTL kết thúc.
- `estimatedSize()` là ước lượng số entry, có thể tạm bao gồm mục đã expire nhưng chưa được maintenance dọn; không tương đương heap bytes.

Khi chọn capacity:

- `maximumSize` phù hợp với value kích thước tương tự nhau.
- `maximumWeight` cùng `weigher` có thể ước lượng trọng số cho value khác biệt nhiều về kích thước; trọng số không phải đo heap tự động, và thường được tính khi entry được tạo/cập nhật.
- Caffeine dùng chính sách admission/eviction có cân nhắc tần suất và độ gần đây; không nên gán cho nó thuật toán LRU thuần.

Đừng thay đồng thời TTL, maximumSize và cấu trúc value trong một lần thử, vì sẽ rất khó biết yếu tố nào cải thiện hit rate. Khi dùng nhiều JVM, mỗi cache Caffeine có bộ nhớ và dữ liệu riêng: cần quan sát theo instance, đồng thời tổng hợp chỉ số và tính đến tổng RAM nhân theo số replica.

## 7. Redis: đo hit/miss, expiration, eviction và memory

Redis thường là cache chia sẻ qua mạng, vì thế ngoài hit rate còn có **network round trip**, serialization, băng thông, memory fragmentation, tải CPU Redis và giới hạn kết nối.

Các lệnh đọc trạng thái phục vụ chẩn đoán (thực hiện qua kênh quản trị được phân quyền):

~~~redis
INFO stats
INFO memory
INFO keyspace
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
~~~

Không dùng các lệnh quét toàn bộ như `KEYS *` trên production để “đếm key cache” trong workload lớn; chúng có thể gây tác động đáng kể. Nếu cần khảo sát phân bố, ưu tiên metrics đã thu thập, sampling hoặc `SCAN` có giới hạn và theo dõi chi phí. Tránh bật `MONITOR` liên tục trên hệ thống đang chịu tải.

### 7.1. Đọc đúng trường trong INFO

| Trường | Diễn giải | Lưu ý khi dùng |
| --- | --- | --- |
| `keyspace_hits`, `keyspace_misses` | Tổng kết quả lookup tại Redis | Chúng phản ánh Redis, không phải toàn bộ request API hoặc cache hit của L1 |
| `expired_keys` | Số key bị xóa do expiration | Không tương đương số request miss do TTL |
| `evicted_keys` | Số key bị loại do áp lực bộ nhớ theo eviction policy | Một key evicted có thể chưa bao giờ được gọi lại |
| `used_memory` | Bộ nhớ Redis allocator đang sử dụng theo định nghĩa của Redis | Không đồng nhất với RSS vật lý hoặc byte payload |
| `used_memory_rss` | RSS do hệ điều hành báo cho Redis | Có thể cao hơn `used_memory` vì fragmentation và overhead |
| `mem_fragmentation_ratio` | Một tỷ lệ liên quan sự khác biệt bộ nhớ quan sát | Phải xét cùng các thành phần memory và workload, không kết luận chỉ từ một con số |
| `maxmemory` | Giới hạn bộ nhớ cấu hình cho eviction/giới hạn ghi | Không phải cận trên tuyệt đối cho toàn bộ RSS tiến trình |
| `maxmemory-policy` | Cách Redis xử lý khi cần giải phóng bộ nhớ | Tác động đến key nào được loại hoặc việc ghi bị từ chối |
| `dbN:keys`, `dbN:expires` trong INFO keyspace | Ước lượng số key và số key có expiration trong logical database | Không phân tách từng cache namespace nếu nhiều ứng dụng dùng chung DB |

Giữa hai lần đo, hãy tính **delta** của `expired_keys` và `evicted_keys`, đồng thời vẽ memory, QPS, cache miss và DB load trên **cùng trục thời gian**. Nếu chỉ nhìn một snapshot ở thời điểm Redis vừa giải phóng RAM, có thể thấy `used_memory` thấp dù vừa xảy ra hàng nghìn eviction.

### 7.2. Eviction policy nên phù hợp với mục đích của Redis

| Policy | Đối tượng có thể bị loại khi thiếu RAM | Khi nào nên thử và điều phải chú ý |
| --- | --- | --- |
| `noeviction` | Không chọn key để evict theo maxmemory | Ghi cần thêm RAM có thể bị từ chối; không mặc định cache PUT thành công |
| `allkeys-lru` | Key bất kỳ | Thử khi tính gần đây của truy cập là dấu hiệu tốt; LRU của Redis là gần đúng |
| `allkeys-lfu` | Key bất kỳ | Thử khi có tập key nóng bền vững; Redis dùng cơ chế LFU xấp xỉ |
| `allkeys-random` | Key bất kỳ | Đơn giản nhưng có thể loại hot key |
| `volatile-lru` / `volatile-lfu` | Chỉ các key có expiration | Nếu nhiều key không TTL, tập ứng viên nhỏ có thể khiến ghi lỗi |
| `volatile-ttl` | Các key có expiration, ưu tiên key sắp hết TTL | Đang loại key **trước** expiry vì áp lực RAM, không phải expiration |

Chính sách volatile **không** có nghĩa key không TTL được miễn mọi loại mất dữ liệu (ví dụ restart, DEL). Nó chỉ giới hạn tập key có thể bị loại **khi eviction vì maxmemory**. Nếu không đủ key đủ điều kiện, Redis có thể từ chối thao tác ghi cần thêm bộ nhớ.

Không đổi `maxmemory-policy` toàn cụm một cách tùy tiện khi nhiều sản phẩm/dịch vụ cùng dùng Redis. Một policy tốt cho cache kết quả tìm kiếm có thể gây hại cho nhóm khác. Đánh giá phân tách instance/cluster, namespace, quota và khả năng tương thích trước khi áp dụng rộng.

### 7.3. TTL ghi đúng, kiểm tra đúng

~~~redis
SET catalog:card:v2:tenant:42:id:982 "{...json...}" EX 180
TTL catalog:card:v2:tenant:42:id:982
~~~

Kết quả `TTL`:

- Số dương: số giây còn lại theo thời điểm đo.
- `-1`: key đang tồn tại nhưng không được đặt expiration.
- `-2`: key không tồn tại tại thời điểm đo; **không suy ra chắc chắn** do expiration hay eviction.

Một lệnh `SET` mới không có expiration thường làm mất TTL cũ, trừ trường hợp dùng tùy chọn như `KEEPTTL` theo chủ đích. Vì vậy code cập nhật cache cần ghi value và TTL **trong một thao tác** thích hợp. Nếu nhiều key đáng lẽ phải hết hạn nhưng lại có TTL `-1`, hãy kiểm tra write path trước khi vội tăng maxmemory.

**Sampling TTL:** Thăm dò TTL của một mẫu nhỏ, đã xác định rõ nhóm key và quyền truy cập. Không quét mọi key chỉ để dựng dashboard theo từng giây. Nên ghi metric TTL được chọn tại thời điểm nạp và số lần thay đổi cấu hình policy, để điều tra mà không phải truy vấn Redis quá dày.

## 8. Spring Cache: một annotation không phải chính sách vận hành

Spring Cache là lớp trừu tượng giúp khai báo cache lookup và cache write. Cấu hình TTL, size, weight, serializer và policy phụ thuộc `CacheManager` cùng provider.

Ví dụ Java/Spring với Caffeine:

~~~java
// CatalogCacheConfig.java
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import org.springframework.cache.CacheManager;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableCaching
public class CatalogCacheConfig {
    @Bean
    CacheManager cacheManager() {
        CaffeineCacheManager manager =
                new CaffeineCacheManager("catalogCards");
        manager.setCaffeine(Caffeine.newBuilder()
                .maximumSize(20_000)
                .expireAfterWrite(Duration.ofMinutes(3))
                .recordStats());
        return manager;
    }
}
~~~

~~~java
// CatalogCardService.java
@Service
public class CatalogCardService {
    private final CatalogRepository repository;

    public CatalogCardService(CatalogRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "catalogCards",
        key = "#p0 + ':' + #p1",
        sync = true
    )
    public ProductCard getCard(String tenantId, long productId) {
        return repository.loadCard(tenantId, productId);
    }
}
~~~

Ví dụ cần thêm import `@Service`, `@Cacheable`, repository và DTO của ứng dụng, cùng dependency Caffeine và Spring Cache. Hai public class đặt trong file riêng như tên chú thích. Trong production phải lấy `tenantId` từ ngữ cảnh đã xác thực; nếu cache key có chuỗi phân cách tự do thì dùng encoder không nhập nhằng.

Lưu ý:

- `recordStats()` là cấu hình ở provider, **không phải** khả năng mặc định của annotation Spring. Muốn đưa stats lên Micrometer/Spring Boot Actuator cần bật và kiểm tra các binder/metrics tương thích.
- `sync=true` phụ thuộc cache implementation; với Caffeine giúp giảm load trùng cùng key trong một instance, **không** đồng nghĩa distributed lock nhiều node.
- Lời gọi qua Spring proxy mới áp dụng caching advice khi dùng proxy-based caching; self-invocation từ cùng bean có thể không đi qua cache.
- TTL/eviction của **Redis CacheManager** cần cấu hình theo cache name/serializer ở Spring và `maxmemory-policy` ở Redis; Spring không tự đặt ngân sách RAM riêng trên Redis chỉ vì `@Cacheable`.

Khi dùng cả L1 Caffeine và L2 Redis, cần dashboard **từng tầng**. Một cache L1 đủ lớn có thể cải thiện latency dù tỉ lệ lookup L2 thấp; nhưng L1 quá lâu không invalidation có thể trả stale ngay cả khi Redis đã cập nhật.

## 9. Ma trận chẩn đoán trước khi chỉnh tham số

Không có một công thức “hit rate thấp thì tăng TTL” phù hợp mọi trường hợp. Dưới đây là các mẫu quan sát thường gặp:

| Dấu hiệu | Giả thuyết ưu tiên | Bằng chứng cần thêm | Hướng thử nghiệm |
| --- | --- | --- | --- |
| Expiration tăng, RAM còn nhiều chỗ, key được truy cập lại ngay sau TTL | TTL ngắn hơn khoảng tái sử dụng | Reuse interval, độ mới tối đa được phép | Tăng TTL một mức có kiểm soát hoặc refresh ahead nếu đúng freshness SLO |
| Evictions tăng, cache sát memory budget, hot key bị mất | Working set vượt capacity, admission chưa hợp | Key size histogram, miss theo cohort, hot key pattern | Giảm value/cardinality, tăng capacity có căn cứ, thử LFU/LRU phù hợp |
| Hit rate thấp nhưng expired/evicted đều ít | Key gần như không được tái sử dụng, hoặc invalidation/cold miss nhiều | Unique key rate, request params, deploy timeline | Chuẩn hóa key, chọn nhóm dữ liệu khác để cache, đo tần suất invalidation |
| RAM tăng liên tục, TTL `-1` nhiều | Write path không gắn TTL hoặc làm mất TTL khi cập nhật | Truy vết SET/expire, namespace key | Sửa ghi TTL cùng value và dọn key không hạn hợp lý |
| Miss burst đúng lúc mỗi phút, DB QPS tăng vọt | Nhiều key hết hạn cùng nhịp hoặc cache stampede | Histogram thời điểm expire, concurrent loaders/key | TTL jitter, single-flight, refresh ahead và limit tải nguồn |
| Evictions nhiều sau một lần scan hiếm gặp | Workload scan làm ô nhiễm cache | Hot key hit trước/sau scan, admission | Giảm cache của query một lần, admission/size theo nhóm |
| Hit rate tăng nhưng p99 xấu đi | Redis round trip/deserialize/value lớn hoặc GC | p99 theo hit/miss, value sizes, CPU/GC | Giảm payload, batch, cân nhắc L1 hoặc đo lại codec |
| DB QPS giảm nhưng stale violation tăng | TTL quá dài hoặc invalidation chưa đủ | Source revision, cache age, event lag | Ưu tiên sửa consistency/invalidation, không tối ưu hit bằng TTL |
| Sau deploy/restart hit rate giảm đột ngột | Cold start, đổi namespace/schema, thiếu warmup | Deployment events, keyspace size, source QPS | Warmup chọn lọc, rollout dần, giới hạn miss concurrency |
| Một tenant gây gần hết eviction của mọi tenant | Dùng chung capacity không có fairness | Workload theo tenant đã được tổng hợp an toàn | Tách pool, quota hoặc chính sách admission có công bằng |

Các dòng là **giả thuyết**, không phải kết luận tự động. Ví dụ expired key tăng và DB QPS tăng cùng lúc không chứng minh DB QPS tăng **chỉ** do TTL; một đợt deploy, nguồn lag hoặc invalidation cũng có thể xảy ra đồng thời.

## 10. Quy trình tuning an toàn theo dữ liệu

### Bước 1 — Lập baseline trong một chu kỳ tải đại diện

Thu thập ít nhất những góc độ sau:

- Giờ thường, giờ cao điểm, batch ban đêm và thời gian sau deploy.
- Phân bố key nóng/lạnh, lượt đọc/ghi, số key mới, request có filter và locale.
- TTL đang dùng, policy eviction, số node, size/weight, payload p95/p99, used memory/RSS/heap.
- API latency và nguồn QPS, stale age, invalidation lag, timeout và lỗi.

Baseline phải đủ đại diện trước khi điều chỉnh. Benchmark trên laptop không tái tạo được mạng Redis, GC của nhiều JVM, số tenant thật và workload thay đổi theo giờ.

### Bước 2 — Viết giả thuyết có thể bác bỏ

Ví dụ:

> “Eviction vì capacity tăng khi batch chạy ban đêm. Những kết quả scan một lần chiếm nhiều entry và đẩy key catalog nóng ra. Nếu bỏ cache của nhóm truy vấn scan, hit rate catalog và p95 sẽ cải thiện mà không tăng RAM.”

Giả thuyết này dự đoán được kết quả và **có thể bị chứng minh sai**. Nó tốt hơn “Redis hơi chậm, hãy nhân đôi RAM”.

### Bước 3 — Chọn can thiệp ít rủi ro nhất

Thứ tự thử có thể là:

1. Sửa **key cardinality và value size** nếu chúng bất thường.
2. Giới hạn những query khó tái sử dụng hoặc value rất lớn.
3. Điều chỉnh TTL **trong** freshness budget; tránh đẩy tuổi bản sao quá mức.
4. Điều chỉnh maximumSize/weight hoặc memory budget nếu working set lớn thật.
5. So sánh policy LRU/LFU/admission theo access pattern thay vì suy từ tên thuật toán.
6. Bổ sung refresh ahead/coalescing và bảo vệ nguồn cho miss burst.

Không nhất thiết áp dụng đúng thứ tự này ở mọi hệ thống; ưu tiên rủi ro đúng đắn, mức thay đổi và nút thắt đã đo.

### Bước 4 — Thử nghiệm có kiểm soát

Khi có thể, thử một thay đổi trên một nhóm traffic/instance rõ ràng, theo dõi cả nhóm đối chứng. Với cache Redis chia sẻ, **thay maxmemory-policy ở cấp Redis ảnh hưởng mọi ứng dụng dùng instance đó**; không coi đây là canary theo request. Muốn so sánh policy bằng A/B, có thể dùng pool riêng, môi trường staging với trace đại diện hoặc triển khai tách tài nguyên.

Đừng đổi đồng thời TTL, size, serializer, key format và số instance. Nếu cần đổi nhiều thứ, ghi rõ đây là một bundle và kết luận chỉ áp dụng cho bundle, không gán tác động cho một biến.

### Bước 5 — Đánh giá theo cả lợi ích và điều kiện dừng

Các số đo phải bao gồm:

- Hit/miss theo từng cache, eviction/expiration và source QPS.
- API p50/p95/p99, cache read latency, CPU/RAM/GC, network bandwidth.
- Tuổi bản sao, quyền truy cập, độ lệch revision và số stale violation.
- Khả năng phục hồi từ cache cold, outage hoặc đợt miss của key nóng.

Đặt **rollback trigger** trước khi triển khai: ví dụ p99 vượt SLO, used memory gần giới hạn nguy hiểm, cache errors tăng hoặc stale age vượt ngân sách. Nếu đụng điều kiện dừng, quay lại cấu hình đã kiểm chứng thay vì tiếp tục nâng TTL cho đến khi hit rate đẹp.

### Bước 6 — Ghi lại quyết định và theo dõi dài hạn

Lưu cấu hình trước/sau, ngày rollout, workload window, giả thuyết, số đo, kết luận và người chịu trách nhiệm. Sau vài ngày hoặc một chu kỳ đủ dài, kiểm tra lại với tải thực, vì hiệu quả của cache phụ thuộc mùa vụ và hành vi người dùng.

~~~mermaid
flowchart LR
    A["Baseline + SLO"] --> B["Giả thuyết từ metrics"]
    B --> C["Can thiệp một biến / canary"]
    C --> D["Đo hit, stale, p99, RAM, QPS"]
    D --> E{"Đạt mục tiêu và guardrail?"}
    E -->|Có| F["Giữ, tài liệu hóa, giám sát tiếp"]
    E -->|Không| G["Rollback / sửa giả thuyết"]
    G --> B
~~~

## 11. Các trade-off không thể tối ưu bằng một con số

### 11.1. Tăng TTL

**Lợi ích có thể có:** giữ key đủ lâu để được tái sử dụng, giảm miss/DB QPS. **Rủi ro:** stale kéo dài, tăng số resident key, có thể tạo thêm pressure eviction và giữ bản sai/ngữ nghĩa cũ lâu hơn. Chỉ tăng TTL nếu hợp đồng độ mới cho phép và có số đo để xác minh.

Với nguồn đổi nhanh nhưng đọc nhiều, có thể cân nhắc invalidation sau commit hoặc cache value gắn revision. Không dùng expire-after-access vô hạn cho dữ liệu cần giới hạn tuổi snapshot: key nóng có thể luôn được gia hạn.

### 11.2. Tăng capacity

**Lợi ích có thể có:** giữ working set lớn hơn, giảm size eviction. **Rủi ro:** tăng chi phí RAM, áp lực JVM GC hoặc Redis RSS, và vẫn không sửa key duy nhất/không tái sử dụng. Ưu tiên xác định “value nào thực sự xứng đáng chiếm RAM” trước khi mua thêm bộ nhớ.

Nếu cache có value kích thước rất khác nhau, giới hạn chỉ theo số entry có thể cho kết quả sai về memory. Dùng weighted capacity khi phù hợp và kiểm tra trọng số so với byte thực tế.

### 11.3. Đổi LRU sang LFU

**Lợi ích có thể có:** giữ hot key có tần suất cao dù bị quét bởi nhiều key hiếm. **Rủi ro:** dữ liệu “hot trong quá khứ” có thể bị giữ quá lâu nếu tải đổi nhanh; cơ chế gần đúng và aging khác nhau giữa implementation. So sánh bằng workload đại diện, đặc biệt giữa giờ cao điểm và batch.

### 11.4. Dùng stale-while-revalidate

Có thể giảm p99 và stampede nhờ phục vụ snapshot cũ trong cửa sổ có kiểm soát, đồng thời làm mới nền. Nhưng **đây là lựa chọn consistency**, không đơn thuần là mẹo hiệu năng. Với giá/stock dùng trong thanh toán, quyền truy cập cần thu hồi ngay hoặc dữ liệu nhạy cảm, có thể **không được phép** phục vụ stale.

### 11.5. Nhiều tầng L1/L2

Caffeine L1 giảm round trip Redis, Redis L2 chia sẻ cache giữa nhiều instance. Tuy nhiên memory nhân theo số JVM, invalidation phải tới từng tầng và hit rate toàn tuyến không thể tính bằng cộng hit rate L1/L2. Đo chi phí và tuổi bản sao ở cả hai tầng; nếu L1 giữ quá lâu, L2 đã có bản mới cũng không được đọc tới.

## 12. Kiểm thử sức chịu tải, cold start và cache stampede

Một policy trông tốt khi cache đã ấm có thể thất bại trong lúc cache rỗng. Hãy thử riêng những trường hợp sau:

| Tình huống thử nghiệm | Cách tạo điều kiện | Kết quả cần đo |
| --- | --- | --- |
| **Warm cache** | Lặp lại access pattern thật sau khi nạp ổn định | Hit rate, p95/p99, Redis QPS, heap và source load |
| **Cold start** | Khởi động JVM hoặc Redis cache rỗng trong môi trường thử | Peak DB QPS, connection pool, thời gian warmup, lỗi/timeout |
| **Key nóng vừa hết TTL** | Nhiều request đồng thời đến đúng lúc key expire | Số loader cùng key, queue wait, DB burst, p99 |
| **Key nóng bị eviction** | Bơm thêm working set lớn trong khi giới hạn size thấp | Hot key còn được giữ hay churn, hit rate và độ trễ |
| **Batch/scan hiếm gặp** | Trộn nhiều key được dùng một lần với hot keys | Cache pollution, hiệu quả admission/LRU/LFU |
| **Tải thay đổi theo giờ** | Replay trace theo giờ thường/cao điểm hoặc canary | Cache policy có bám workload mới mà không giữ key không còn hot? |
| **Sự kiện cập nhật nguồn** | Ghi DB, phát invalidation, đọc nhiều tầng | Stale age, invalidation lag, read-your-writes |
| **Redis unavailable** | Mô phỏng timeout/mất kết nối có kiểm soát | Fallback, retry budget, circuit breaker, nguồn có được bảo vệ? |

### Cache stampede không chỉ do TTL

Nếu một key có 5.000 yêu cầu/giây hết hạn, nhiều request có thể cùng miss trước khi một loader hoàn tất. Capacity eviction cũng có thể gây hiện tượng tương tự nếu key nóng bị đẩy ra quá sớm. Không nên chỉ tăng RAM hoặc kéo dài TTL mà bỏ qua số lượng loader đồng thời.

Các cơ chế cần cân nhắc:

- **Single-flight/coalescing:** gom nạp trùng cùng key trong phạm vi một instance; với cache Redis nhiều instance cần hiểu rõ phạm vi điều phối.
- **TTL jitter:** giảm hiện tượng nhiều key khác nhau hết hạn đồng loạt; **không** ngăn nhiều request cùng miss một key.
- **Refresh ahead:** nạp lại nhóm key nóng trước TTL, nếu nguồn chịu được tải làm mới.
- **Stale-while-revalidate:** chỉ dùng khi dữ liệu cũ được phép tồn tại thêm trong cửa sổ xác định.
- **Timeout, concurrency limit và retry budget:** bảo vệ nguồn khi cache lỗi hoặc chưa nạp xong.

Mục tiêu của kiểm thử không phải chỉ là “không có lỗi Java/Redis”, mà là đảm bảo DB/API nguồn không bị dội tải đến mức gây sự cố diện rộng.

## 13. Bài thực hành: điều chỉnh một cache từ số đo

Giả sử một API thông tin sản phẩm có 1.000 request/giây; theo dashboard:

| Chỉ số baseline | Giá trị giả định |
| --- | --- |
| Cache hit rate toàn tuyến | 80% |
| Source reads phát sinh từ đường đọc | 200 lần/giây (mỗi miss tải nguồn một lần) |
| Redis `evicted_keys` | Tăng 70 key/giây khi tải cao |
| Redis `expired_keys` | Tăng 5 key/giây trong cùng thời gian |
| Used memory so với ngân sách | Thường sát ngưỡng maxmemory |
| Giá trị p99 | Lớn hơn p50 rất nhiều; có một số báo cáo lớn |
| Mức độ cũ cho phép | Mô tả sản phẩm có thể stale tối đa hai phút |

**Bước phân tích:** Eviction và memory pressure là những tín hiệu mạnh hơn expiration trong khoảng quan sát. Không kết luận rằng 70 key bị evict đã tạo đúng 70 miss/giây; nhưng nên kiểm tra dung lượng, value lớn và tập key nóng trước khi tăng TTL.

**Giả thuyết thử nghiệm:** Không cache các kết quả tìm kiếm phân trang kích thước lớn chỉ được gọi một lần, thay vào đó chỉ cache DTO catalog nhỏ và nhóm query phổ biến.

**Can thiệp:** Trong một pool thử nghiệm hoặc cohort phù hợp, giữ nguyên TTL và ngân sách RAM, chỉ thay điều kiện admission/giới hạn kích thước value. Đo lại hit rate của các API catalog, memory, eviction, DB QPS và p95/p99.

**Kết quả giả định:** Hit rate tăng từ 80% lên 88%. Nếu request rate và mô hình một miss = một source read không đổi, source reads giảm từ khoảng 200 xuống 120 lần/giây: tiết kiệm xấp xỉ **80 lần đọc/giây**, tức **40% tải nguồn từ nhánh này**. Đây là phép tính minh họa, không phải kết quả benchmark thật.

**Điều kiện để chấp nhận:** Stale violation không tăng, p95/p99 cải thiện hoặc giữ trong SLO, Redis memory không vượt ngân sách và nhóm query bị bỏ cache không tạo thêm tải nguồn vượt mức cho phép. Nếu các điều kiện này không đạt thì phải xem lại giả thuyết dù hit rate đẹp hơn.

### Mẫu biên bản tuning

~~~text
Đối tượng: catalogCards / API GET product card
Baseline: 7 ngày gồm cao điểm và batch ban đêm
Vấn đề: capacity eviction tăng, DB QPS tăng, p99 xấu
Giả thuyết: cache bị ô nhiễm bởi truy vấn một lần và value quá lớn
Thay đổi: chỉ admission/size limit, giữ TTL và version của key
Phạm vi: pool canary tách biệt tài nguyên
Guardrails: stale <= SLO, không tăng error, DB QPS <= budget
Đo trước/sau: hit rate, eviction, expired, memory, p99, source QPS
Rollback: quay lại quy tắc admission cũ nếu vi phạm guardrail
Kết luận: ghi theo kết quả quan sát, không theo kỳ vọng
~~~

Giữ biên bản giúp lần sau điều chỉnh không lặp lại thử nghiệm thiếu hiệu quả; đặc biệt quan trọng khi số lượng service, cache name và người vận hành tăng.

## 14. Câu hỏi tình huống và gợi ý giải

### Tình huống A — Tăng maxmemory nhưng miss vẫn cao

Nhóm tăng Redis maxmemory từ 1 GiB lên 2 GiB. `evicted_keys` giảm mạnh, nhưng API tìm kiếm vẫn hit rate dưới 15%; số lượng key mới tăng cùng tốc độ request.

**Gợi ý:** Kiểm tra key cardinality, tham số biến thể và mức tái sử dụng. Nếu mỗi yêu cầu có request ID/timestamp trong key hoặc tổ hợp filter hiếm lặp, thêm RAM không khắc phục nguyên nhân. Chuẩn hóa key đúng ngữ nghĩa, hạn chế cache các query một lần và so sánh tải nguồn thực tế.

### Tình huống B — Eviction bằng 0, dữ liệu vẫn quá cũ

Cache Caffeine đủ lớn và gần như không evict; cấu hình expire-after-access 30 phút. Một key sản phẩm được truy cập mỗi giây, trong khi nguồn cập nhật ba lần/giờ.

**Gợi ý:** Không đánh giá bằng hit rate/eviction. Kiểm tra TTL theo chính sách gia hạn khi đọc, revision gap và yêu cầu độ mới. Cân nhắc expire-after-write, invalidation sau commit, hoặc revision-aware strategy. Nâng size không giúp.

### Tình huống C — P95 bình thường nhưng p99 tăng sau batch

Ban đêm hệ thống nạp hàng nghìn báo cáo lớn vào Redis, sau đó các key danh mục nóng bị evict. Lượt request đầu tiên sáng hôm sau phải tái đọc DB khiến p99 cao.

**Gợi ý:** Kiểm tra thời gian batch, value size p99, eviction, hot-key hit và DB QPS cùng trục thời gian. Có thể phân tách cache báo cáo, giới hạn value và admission, hoặc thay memory policy dựa trên workload thử nghiệm. Đừng chỉ tăng TTL của catalog.

### Tình huống D — Chỉ số hit Redis thấp nhưng API vẫn rất nhanh

Ứng dụng có Caffeine L1 hit 95%. Chỉ 5% request truy vấn Redis L2 nên `keyspace_hits` Redis tăng chậm, dù phần lớn request không chạm DB.

**Gợi ý:** Redis hit rate có mẫu số là request thực sự tra Redis, không phải toàn API. Cần nhìn hit rate **theo tầng** và tỷ lệ request đi nguồn. Cộng hoặc so sánh hai tỷ lệ hit độc lập sẽ sai.

### Tình huống E — Redis vừa restart, tăng TTL không cứu được DB

Redis bị restart và tất cả key mất. Lúc lưu lượng 4.000 request/giây, DB bị quá tải trong giai đoạn nạp lại dù TTL được tăng từ 2 lên 20 phút.

**Gợi ý:** TTL dài hơn không tự giúp khi cache rỗng. Cần warmup chọn lọc, single-flight cho key nóng, rate limit, bounded fallback và circuit breaker/điều phối nếu thích hợp. Đo peak source QPS và thời gian ổn định trở lại.

## 15. Checklist vận hành theo tải thực tế

- [ ] Đã xác định correctness, độ mới, p95/p99, source capacity và RAM budget **trước** khi tối ưu hit rate.
- [ ] Có hit/miss theo cache name và từng tầng L1/L2; không cộng các tỷ lệ hit có mẫu số khác nhau.
- [ ] Theo dõi expiration, capacity eviction, invalidation và cold miss dưới những góc nhìn khác nhau.
- [ ] Đọc counter theo delta/rate, xử lý reset sau restart và không suy nguyên nhân miss từ expired/evicted key count.
- [ ] Đo key cardinality, working set, value size p50/p95/p99, RAM/heap/RSS và overhead thực tế.
- [ ] Với Caffeine, bật thống kê phù hợp và phân loại removal cause khi cần; giới hạn size/weight cùng TTL rõ ràng.
- [ ] Với Redis, kiểm tra maxmemory-policy, maxmemory, INFO stats/memory/keyspace và các đường SET gắn TTL.
- [ ] Đảm bảo Spring Cache dùng CacheManager/provider đúng, proxy/serializer nhất quán và metrics hoạt động trên phiên bản triển khai.
- [ ] Thử nghiệm riêng các giả thuyết tăng TTL, giảm value, thay admission, tăng capacity và policy LRU/LFU.
- [ ] Có canary hoặc môi trường tải đại diện, guardrail, rollback và biên bản thay đổi; tránh đổi policy Redis dùng chung mà không đánh giá tác động.
- [ ] Đã kiểm thử cold start, cache stampede, source overload, batch/scan và mất kết nối cache.
- [ ] Không hy sinh cách ly tenant, quyền, độ mới hoặc giao dịch ở nguồn để đạt hit rate cao.
- [ ] Sau rollout, kiểm chứng tiếp bằng lưu lượng giờ cao điểm và chu kỳ sử dụng thực tế.

**Ghi nhớ:** Một policy tốt không phải cấu hình có TTL dài nhất, cache lớn nhất hay hit rate cao nhất. Đó là chính sách **giữ những giá trị đáng giữ**, loại đúng lúc và phục hồi được khi miss, đồng thời chứng minh bằng số đo rằng độ trễ, tải nguồn, độ mới và dung lượng đều nằm trong ngân sách đã định.
