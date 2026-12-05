# Giới hạn cache theo số mục, dung lượng hoặc trọng số

> **Chương:** Dung lượng và loại bỏ  
> **Module:** DATA_CACHING

Giả sử một dịch vụ Java đặt `maximumSize(10_000)` cho cache và nghĩ rằng bộ nhớ đã được bảo vệ. Điều này chỉ hợp lý nếu kích thước mỗi entry tương đối đồng đều. Khi 9.999 entry nhỏ và một entry rất lớn cùng xuất hiện, **giới hạn 10.000 mục không hề bảo đảm tổng số byte nhỏ**. Ngược lại, nếu đặt một hạn mức bộ nhớ quá chặt, cache có thể liên tục đẩy các key nóng ra rồi lại tải từ database, khiến chi phí vận hành **tăng** thay vì giảm.

Bài học này thuộc **DATA_CACHING**: thiết kế cache để giảm độ trễ và tải nguồn dữ liệu mà vẫn kiểm soát tính đúng đắn, độ mới và dung lượng. Ta sẽ phân biệt ba cách giới hạn phổ biến — **số mục**, **dung lượng bộ nhớ** và **trọng số** — rồi liên hệ với cache key, TTL, eviction, invalidation, chống cache stampede, Caffeine, Redis, Spring Cache và các chỉ số cần đo trước khi triển khai rộng.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích giới hạn theo **số entry**, **byte bộ nhớ** và **trọng số do ứng dụng định nghĩa** khác nhau ở đâu.
2. Ước lượng working set, overhead, headroom và tác động của số instance tới ngân sách cache.
3. Chọn cách giới hạn phù hợp với phân phối kích thước value, tần suất truy cập và chi phí tái tạo.
4. Cấu hình `maximumSize`, `maximumWeight`/`weigher` trong Caffeine và `maxmemory`/`maxmemory-policy` trong Redis.
5. Phân biệt eviction do dung lượng với expiration do TTL và invalidation do dữ liệu thay đổi.
6. Nhận diện thrashing, key cardinality lớn, stampede và cách đo lợi ích ròng của cache.

## 2. Cache cần giới hạn vì điều gì?

Cache không phải kho dữ liệu có tài nguyên vô hạn. Mỗi entry có thể chiếm:

- **Key**: chuỗi khóa hoặc cấu trúc định danh, đôi khi chứa tenant, bộ lọc, phiên bản.
- **Value**: DTO, collection, kết quả tính toán, payload JSON hoặc mảng byte.
- **Metadata**: thời điểm ghi/truy cập, TTL, cấu trúc quản lý eviction, con trỏ, tham chiếu.
- **Overhead nền tảng**: object header và alignment trong JVM, allocator, fragmentation, metadata của Redis.
- **Chi phí hệ thống phụ**: bộ nhớ tạm khi serialize/deserialze, kết quả nạp đang chờ, buffer mạng; với cache phân tán còn có bản sao ở replica hoặc nhiều tầng.

Một cache tăng liên tục có thể làm JVM tăng GC pause hoặc thậm chí OutOfMemoryError; Redis có thể chịu áp lực RAM, eviction dồn dập hay ghi lỗi khi chạm chính sách `noeviction`. Ngay cả khi không hết RAM, việc liên tục thay thế entry làm **hit rate thấp**, nguồn dữ liệu quá tải và độ trễ p95/p99 xấu đi.

**Mục tiêu của giới hạn cache không chỉ là “không vượt N”**, mà còn là giữ lại nhóm kết quả **đáng tái sử dụng nhất** trong một ngân sách tài nguyên cho phép.

## 3. Ba loại giới hạn: số mục, byte, trọng số

| Loại | Đơn vị | Mô hình | Điểm mạnh | Giới hạn cần nhớ |
| --- | --- | --- | --- | --- |
| **Số mục** (*entry count*) | Entry/key-value mapping | `entries <= N` | Đơn giản, rẻ, phù hợp value gần cùng kích thước. | Một entry cực lớn vẫn được đếm như entry rất nhỏ. |
| **Dung lượng bộ nhớ** (*memory/byte budget*) | Byte/KiB/MiB | Tổng tài nguyên được hệ thống quản lý theo byte | Sát mục tiêu RAM hơn, hữu ích khi size phân tán lớn. | Đo byte không đơn giản: metadata, allocator, fragmentation và replica ảnh hưởng. |
| **Trọng số** (*weighted capacity*) | Đơn vị do ứng dụng định nghĩa | `sum(weight(entry)) <= budget` | Linh hoạt: có thể mô phỏng byte hoặc ưu tiên mục nhỏ. | Trọng số không tự bằng số byte thật; phải thiết kế/kiểm chứng hàm `weigher`. |

**Giới hạn byte thường là một trường hợp sử dụng của giới hạn trọng số**, nếu mỗi entry được gán trọng số xấp xỉ số byte sử dụng. Nhưng trong một JVM, không thể mặc định `weight=length(value)` bằng tổng footprint heap; còn object, key và cấu trúc quản lý. Một hệ thống Redis có `maxmemory` cũng dùng cách hạch toán bộ nhớ riêng, không phải cam kết rằng RSS của tiến trình không bao giờ vượt đúng con số cấu hình.

### Ví dụ trực quan

~~~text
Giới hạn 4 mục:
  A = 1 KiB
  B = 1 KiB
  C = 1 KiB
  D = 500 KiB
  ----------------
  Tổng payload = 503 KiB, vẫn chỉ có 4 mục.

Nếu ngân sách payload/weight là 128 KiB:
  A + B + C phù hợp.
  D quá lớn, có thể không được giữ tùy chính sách của cache.
~~~

Nếu giới hạn chỉ theo số mục, việc thêm `D` không vượt giới hạn 4; nhưng tổng footprint vượt xa điều người vận hành dự định. Nếu giới hạn theo trọng số gần byte, một kết quả lớn có thể không đáng chiếm toàn bộ ngân sách, ngay cả khi tải nguồn của nó đắt.

## 4. Hiểu đúng “entry”, “weight” và “memory”

### 4.1. Entry count không phải unique request count

Một entry là một mapping còn trong cache. 10.000 request vào cùng `product:42` vẫn có thể chỉ dùng **một entry**. Ngược lại, 10.000 request với 10.000 tổ hợp query parameters khác nhau có thể tạo **10.000 key**.

Key được thiết kế quá chi tiết (dùng timestamp chính xác đến mili giây, random token hoặc bộ lọc có cardinality cao) làm working set phình nhanh. Không được sửa key bằng cách bỏ tenant/quyền/bộ lọc quan trọng để tăng hit rate vì có nguy cơ trả sai dữ liệu hoặc lộ thông tin.

### 4.2. Weight không nhất thiết là số byte

Trọng số có thể đại diện cho:

- Ước lượng byte của key + serialized value + overhead cố định.
- Số phần tử trong một collection, ví dụ số record trong một kết quả tìm kiếm.
- Đơn vị ngân sách nghiệp vụ: value thường = 1, báo cáo lớn = 20, ảnh thumbnail = 5.
- Một proxy ước lượng chi phí lưu giữ nếu không đo trực tiếp từng object.

Nếu chọn trọng số tùy ý, ngân sách `maximumWeight(100_000)` phải được hiểu là **100.000 đơn vị tự định nghĩa**, không thể công bố là 100.000 byte.

### 4.3. Byte thực tế khó đo tuyệt đối

Giả sử `String.length()` trả 1.000 ký tự; không thể suy ra mọi trường hợp sẽ tốn đúng 1.000 byte heap. Footprint phụ thuộc encoding, object graph, JDK, representation và allocator. Với Redis, giá trị sau serialization, key, metadata và internal encoding có thể khác xa kích thước DTO trong Java.

**Thực hành tốt:** đặt một mô hình ngân sách có giả định rõ, dùng phép đo trên workload thật để hiệu chỉnh, và để **headroom** cho quá trình nạp, GC, buffer, biến động kích thước hoặc replication.

## 5. Ví dụ ước lượng working set và headroom

Giả sử có 100.000 key hữu ích, payload trung bình 2 KiB:

~~~text
Số key = 100.000
Payload trung bình = 2 KiB

Payload thô = 100.000 × 2 KiB
            = 200.000 KiB
            ≈ 195,3 MiB
~~~

Đây mới là **payload thô**, chưa phải tổng RAM. Để minh họa mô hình planning, **giả định** overhead cho key, metadata, cấu trúc và allocator làm tăng thêm 30% so với payload:

~~~text
Footprint ước lượng = 195,3 MiB × 1,30 ≈ 253,9 MiB

Nếu muốn phần cache này chiếm không quá 75% ngân sách đã cấp:
Ngân sách cần xem xét ≈ 253,9 / 0,75 ≈ 338,5 MiB
~~~

Các tỷ lệ 30% và 75% ở trên **chỉ để tính ví dụ**. Chúng **không phải tỷ lệ overhead mặc định** của Redis hay Caffeine. Thực tế phải đo kích thước theo phân phối value và theo dõi heap/RSS, metadata, fragmentation, replication và biên tải cực đại.

### Đừng chỉ nhìn số trung bình

Phân phối kích thước thường lệch:

| Nhóm value giả định | Số key | Payload/key | Tổng payload |
| --- | ---: | ---: | ---: |
| Mục nhỏ | 90.000 | 1 KiB | 90.000 KiB |
| Mục vừa | 9.000 | 10 KiB | 90.000 KiB |
| Mục rất lớn | 1.000 | 200 KiB | 200.000 KiB |
| **Tổng** | **100.000** | — | **380.000 KiB ≈ 371,1 MiB** |

Chỉ **1% số key** trong nhóm lớn chiếm **hơn một nửa payload** (200.000 / 380.000 ≈ 52,6%). Một cache giới hạn 100.000 entry vẫn có thể bị nhóm value lớn chi phối bộ nhớ. Cần đo percentiles kích thước (p50/p95/p99), tổng payload theo loại key và các outlier.

## 6. Giới hạn theo số mục: khi đơn giản là đủ

Giới hạn số mục thường thích hợp khi:

- Giá trị nhỏ và kích thước ít chênh lệch, ví dụ lookup code → mô tả ngắn.
- Dữ liệu trong cache cục bộ và có dự tính footprint tương đối ổn định.
- Muốn cắt giảm số entry tồn tại để tránh key cardinality phát triển vô hạn.
- Có giới hạn bộ nhớ/heap tổng thể riêng và được theo dõi độc lập.

Ví dụ Caffeine:

~~~java
Cache<String, ProductDto> products = Caffeine.newBuilder()
    .maximumSize(20_000)
    .expireAfterWrite(Duration.ofMinutes(10))
    .recordStats()
    .build();
~~~

`maximumSize(20_000)` giới hạn **xấp xỉ số mapping cache**, còn `expireAfterWrite` quyết định hết hạn theo thời gian kể từ lần ghi. Cơ chế eviction của Caffeine chọn mục để giữ/loại dựa trên chính sách admission/eviction, không đơn giản là “entry cũ nhất luôn bị xóa”.

**Cảnh báo:** `maximumSize` **không giới hạn heap theo byte**. Một `ProductDto` vô tình chứa một mảng byte hàng trăm MB có thể gây áp lực bộ nhớ dù số entry còn rất thấp.

## 7. Giới hạn theo trọng số: Caffeine maximumWeight và weigher

Caffeine hỗ trợ `maximumWeight` kèm `weigher` để giới hạn tổng trọng số mà ứng dụng quy định.

Ví dụ lưu giá trị kiểu `byte[]`, ước lượng theo kích thước key đã mã hóa UTF-8, độ dài payload và một overhead cố định:

~~~java
import java.nio.charset.StandardCharsets;
import java.time.Duration;

static int estimatedWeight(String key, byte[] value) {
    long keyBytes = key.getBytes(StandardCharsets.UTF_8).length;
    long estimate = keyBytes + value.length + 128L; // overhead giả định
    return (int) Math.min(Integer.MAX_VALUE, Math.max(1L, estimate));
}

Cache<String, byte[]> payloadCache = Caffeine.newBuilder()
    .maximumWeight(64L * 1024 * 1024) // 64 MiB trọng số ƯỚC LƯỢNG
    .weigher((String key, byte[] value) ->
        estimatedWeight(key, value))
    .expireAfterWrite(Duration.ofMinutes(15))
    .recordStats()
    .build();
~~~

### Giải thích đoạn mã

- `maximumWeight(64L * 1024 * 1024)` đặt hạn mức **67.108.864 đơn vị weight**.
- `weigher` trả một số nguyên `int` không âm. Hàm ví dụ dùng ít nhất 1 cho mỗi entry để tránh entry có trọng số 0, và chặn overflow khi ước lượng lớn.
- Vì weight được ước tính gần byte nên ta gọi nó là **64 MiB trọng số ước lượng**, **không** phải bảo đảm JVM chỉ dùng tối đa 64 MiB RAM.
- `128L` overhead chỉ là **giả định để minh họa**; phải hiệu chỉnh bằng đo heap/payload thật.
- Payload `byte[]` có thể bị sửa từ bên ngoài. Trong production, nên sử dụng value bất biến hoặc copy defensive khi cần, tránh mutate nội dung một entry đã được cân trọng số.

**Điểm dễ sai:** Caffeine tính trọng số khi entry được **tạo hoặc cập nhật**; trọng số **không được tính lại liên tục khi object bên trong thay đổi**. Nếu chèn `List` có 10 phần tử rồi mutate list thành 10.000 phần tử mà không thay entry, weight có thể không phản ánh footprint mới. Tốt hơn là value bất biến hoặc `put` một value mới để áp dụng trọng số lại.

### Không ghép maximumSize và maximumWeight tùy tiện

Trong **cùng một Caffeine cache**, `maximumSize` và `maximumWeight` là hai cách cấu hình giới hạn dung lượng **thay thế nhau**, không phải hai ngưỡng độc lập có thể bật đồng thời trong một builder. Nếu cần vừa hạn số phần tử vừa hạn byte:

1. Thiết kế weight có thành phần overhead tối thiểu cho mỗi entry để gián tiếp khống chế số key và payload.
2. Chia nhóm cache theo kiểu dữ liệu, mỗi cache có ngân sách riêng.
3. Áp dụng giới hạn kích thước value và cardinality key ở tầng ứng dụng, kết hợp `maximumWeight`.

Nếu một entry riêng lẻ có weight lớn hơn capacity, cache có thể **không giữ** entry đó theo chính sách eviction. Do vậy đừng mặc định kết quả đã nạp sẽ hit ở request kế tiếp; hãy test trường hợp oversize và theo dõi load count.

## 8. Giới hạn theo dung lượng bộ nhớ thực: Redis maxmemory

Redis quản lý bộ nhớ ở cấp **instance Redis**. Khi dùng Redis làm cache, có thể cấu hình giới hạn bộ nhớ và chính sách eviction trên server:

~~~conf
# Ví dụ cấu hình trong redis.conf; cần tính thêm headroom vận hành.
maxmemory 1gb
maxmemory-policy allkeys-lfu
~~~

`maxmemory` là ngưỡng theo cách Redis hạch toán bộ nhớ cho chính sách loại bỏ key. Nó **không tương đương** lời hứa RSS của tiến trình hoặc RAM hệ thống luôn nhỏ hơn đúng 1 GiB: fragmentation, các buffer và phần bộ nhớ khác có thể làm RSS lớn hơn. Ngoài dataset, cần dành RAM cho OS, network buffer, persistence, replication và lưu lượng đỉnh theo kiến trúc triển khai.

Khi Redis gần hoặc vượt giới hạn theo cơ chế quản lý của nó, **`maxmemory-policy`** quyết định key nào đủ điều kiện bị loại hoặc thao tác ghi mới phải bị từ chối. Redis cũng có expiration do TTL riêng; key hết TTL có thể bị dọn do cơ chế expiration dù chưa chạm `maxmemory`.

### Một số chính sách Redis đáng biết

| Chính sách | Tập key đủ điều kiện | Ý tưởng |
| --- | --- | --- |
| `noeviction` | Không loại key chỉ vì chạm giới hạn memory | Những lệnh ghi cần thêm bộ nhớ có thể bị lỗi, thay vì chủ động đẩy key. |
| `allkeys-lru` | Mọi key | Ưu tiên loại key ít được dùng gần đây (ước lượng LRU). |
| `allkeys-lfu` | Mọi key | Ưu tiên loại key ít được truy cập thường xuyên (ước lượng LFU). |
| `allkeys-random` | Mọi key | Loại key ngẫu nhiên khi cần giải phóng bộ nhớ. |
| `volatile-lru` | **Chỉ key có TTL** | LRU trong nhóm key có expiration. |
| `volatile-ttl` | **Chỉ key có TTL** | Ưu tiên key có thời hạn còn lại ngắn hơn. |

Các chính sách LRU/LFU trong Redis sử dụng thuật toán và lấy mẫu/metadata của Redis, **không phải sắp xếp toàn bộ key tuyệt đối chính xác**. Các policy `volatile-*` chỉ xét key đã được đặt expiration; nếu không có key đủ điều kiện để loại, Redis có thể **từ chối lệnh ghi** khi chạm hạn.

### Chọn allkeys hay volatile?

- Dùng Redis chuyên làm cache: `allkeys-lru` hoặc `allkeys-lfu` thường là hai ứng viên để benchmark, tùy cấu trúc hot/cold và mẫu truy cập.
- Trộn cache có TTL với dữ liệu không được phép mất trong cùng Redis: việc chọn `allkeys-*` có thể làm **key quan trọng bị eviction**. Tốt nhất cân nhắc **tách instance/nhóm dữ liệu**, thay vì dựa vào một policy để bảo vệ dữ liệu mang tính hệ thống bản ghi.
- Dùng `volatile-*` phải bảo đảm những key cho phép bị loại **có TTL**. Nếu phần lớn key không có TTL, áp lực bộ nhớ có thể dẫn tới lỗi ghi và cần theo dõi.
- `noeviction` phù hợp với một số workload ưu tiên không tự xóa key, nhưng **không thể xem nó là giải pháp cache vô hạn**: ứng dụng phải xử lý lỗi ghi và quy hoạch bộ nhớ.

Không nên thay đổi `maxmemory`/policy trực tiếp trên môi trường production chỉ vì ví dụ; cần xét toàn bộ vai trò của instance, persistence, replication và giới hạn tài nguyên triển khai.

## 9. Đo bộ nhớ Redis: thấy payload chưa chắc thấy footprint

Các lệnh quan sát thường dùng:

~~~redis
INFO memory
INFO stats
MEMORY USAGE tenant:acme:product:42
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
~~~

Trong đó:

- `INFO memory` cho biết số liệu Redis memory theo phân loại và các chỉ số như `used_memory`, `used_memory_rss` tùy phiên bản.
- `INFO stats` có thể cung cấp `evicted_keys`, `keyspace_hits`, `keyspace_misses`; cần đọc trong cùng khoảng đo, có thể tính delta thay vì xem một giá trị tích lũy đơn lẻ.
- `MEMORY USAGE key` ước lượng bộ nhớ Redis dùng cho một key và value tương ứng, bao gồm overhead theo cách Redis đo; không tương đương độ dài JSON string.
- `CONFIG GET` xác minh ngưỡng và policy đang áp dụng; người vận hành cần quyền phù hợp.

Khi đo, lưu ý một lần Redis `GET` không có nghĩa cache hit của **toàn ứng dụng**, vì còn near-cache Caffeine, application-level fallback, các truy vấn không qua Redis và negative cache. Theo dõi cả metrics ứng dụng: cache hit/miss theo nhóm nghiệp vụ, origin load count, lỗi ghi cache, tỷ lệ entry bị loại và độ trễ yêu cầu.

## 10. Spring Cache: capacity thuộc CacheManager/provider

Spring Cache cung cấp các annotation như `@Cacheable`, `@CachePut`, `@CacheEvict`, nhưng **không có một annotation chuẩn duy nhất** quyết định số entry hoặc số byte cho mọi provider. Cấu hình giới hạn nằm tại provider và `CacheManager`.

### 10.1. CaffeineCacheManager giới hạn theo số mục

~~~java
@Configuration
@EnableCaching
public class CacheConfiguration {
    @Bean
    CacheManager cacheManager() {
        CaffeineCacheManager manager =
            new CaffeineCacheManager("productDetails");
        manager.setCaffeine(Caffeine.newBuilder()
            .maximumSize(20_000)
            .expireAfterWrite(Duration.ofMinutes(10))
            .recordStats());
        return manager;
    }
}

@Service
public class ProductService {
    private final ProductRepository repository;

    public ProductService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "productDetails", key = "#p0")
    public ProductDto getById(Long productId) {
        return repository.loadDetail(productId);
    }
}
~~~

Đoạn code minh họa giả định đã có các import, dependency và các kiểu ứng dụng tương ứng. Với backend Caffeine, `maximumSize(20_000)` giới hạn số entry cho **cache productDetails cục bộ của một JVM**; mỗi instance Spring Boot có thể có tập entry và footprint riêng. Nếu có tenant, key phải bao gồm ngữ cảnh tenant khi ID không duy nhất xuyên tenant.

### 10.2. CaffeineCacheManager giới hạn theo trọng số

Có thể cấu hình một cache chuyên lưu payload byte có kích thước chênh lệch:

~~~java
CaffeineCacheManager manager = new CaffeineCacheManager("binaryPayloads");
manager.setCaffeine(Caffeine.newBuilder()
    .maximumWeight(32L * 1024 * 1024)
    .weigher((Object key, Object value) -> {
        byte[] payload = (byte[]) value;
        return Math.max(1, payload.length + 128);
    })
    .expireAfterWrite(Duration.ofMinutes(10)));
~~~

**Hạn chế quan trọng của ví dụ:** ép kiểu `byte[]` chỉ an toàn nếu **tất cả value đưa qua cache này** thực sự là mảng byte; khi có adapter null, các value loại khác hoặc `payload.length` gần giới hạn `int`, cần kiểm tra kiểu và phép cộng tránh overflow. Trong một cấu hình production nên dùng `Cache<String, byte[]>` trực tiếp với weigher typed hoặc cách cấu hình cache chuyên biệt có type/validation rõ ràng. `maximumWeight` vẫn là **trọng số ước lượng**, không phải byte heap được đo trực tiếp.

### 10.3. RedisCacheManager và ngân sách Redis

Với Spring Data Redis, `RedisCacheManager` có thể thiết lập TTL và prefix cho nhóm key, nhưng ngân sách `maxmemory` và eviction policy được quản lý ở **Redis server/instance**, không phát sinh chỉ từ `@Cacheable`:

~~~java
RedisCacheConfiguration config =
    RedisCacheConfiguration.defaultCacheConfig()
        .entryTtl(Duration.ofMinutes(10))
        .computePrefixWith(name -> "app:" + name + ":");

RedisCacheManager manager = RedisCacheManager
    .builder(redisConnectionFactory)
    .cacheDefaults(config)
    .build();
~~~

Tách namespace giúp quan sát/phân biệt các nhóm cache, nhưng **không tự tạo hard quota bộ nhớ cho từng cache name** trên một Redis instance. Nếu một nhóm key thống trị bộ nhớ, cân nhắc tách instance hoặc tầng lưu, giới hạn payload hay xây chính sách admission phù hợp.

## 11. Hạn dung lượng không phải TTL, invalidation hay admission

Bốn khái niệm cần tách:

| Cơ chế | Lý do một entry không còn được dùng | Ví dụ |
| --- | --- | --- |
| **Expiration** | Quá hạn theo thời gian. | `expireAfterWrite(5m)`, Redis `EX 300`. |
| **Eviction do capacity** | Cache thiếu ngân sách, phải chọn entry để loại. | Caffeine đạt `maximumWeight`, Redis chạm `maxmemory`. |
| **Invalidation** | Ứng dụng biết dữ liệu thay đổi/không còn hợp lệ. | Xóa product key sau khi database commit cập nhật giá. |
| **Admission** | Quyết định một value vừa nạp **có đáng được giữ** hay không. | Không giữ payload khổng lồ chỉ có một lần đọc. |

Một key có TTL 30 phút vẫn có thể bị eviction **ngay sau vài giây** do bộ nhớ đầy. Một key chưa hết hạn vẫn có thể bị invalidate khi nguồn dữ liệu đổi. Ngược lại, cache có thể **từ chối giữ** value quá lớn dù loader đã trả dữ liệu thành công. Do đó:

> **TTL không phải bảo đảm về dung lượng; giới hạn dung lượng không phải bảo đảm về độ mới; admission không thay cho kiểm tra tính đúng đắn.**

Caffeine có cơ chế chọn entry để giữ dựa trên mẫu truy cập, không chỉ giới hạn số lượng. Nhưng không nên giả định mọi value mới tải đều chắc chắn được cache tới hết TTL.

## 12. Vì sao chọn key để loại quan trọng không kém ngưỡng dung lượng?

Giả sử hai entry có trọng số gần bằng nhau:

- `A` được đọc 1.000 lần/phút; mỗi lần miss cần 80 ms truy vấn nguồn.
- `B` được đọc một lần mỗi ngày; mỗi lần miss cần 5 ms truy vấn nguồn.

Nếu bị buộc phải loại một entry, giữ `A` thường có lợi hơn nhiều. Bởi vậy, **lựa chọn eviction policy** ảnh hưởng trực tiếp hiệu suất.

### Các ý tưởng chính

- **LRU** (*Least Recently Used*): ưu tiên giữ mục được dùng gần đây; hợp với workload có tính cục bộ theo thời gian. Scan một lượng lớn key có thể làm đẩy các key từng nóng ra trong một số biến thể.
- **LFU** (*Least Frequently Used*): ưu tiên giữ mục có lịch sử được truy cập thường xuyên; hợp với hot set ổn định, nhưng cần cơ chế suy giảm tần suất để thích ứng thay đổi.
- **Random**: ít metadata quyết định, nhưng dễ đẩy nhầm key giá trị cao.
- **Admission có nhận thức tần suất**: không phải value mới nào cũng lập tức chiếm chỗ của nhóm key đã chứng minh hữu ích; Caffeine sử dụng chính sách hiện đại dựa trên thông tin truy cập.

**Không có chính sách tối ưu cho mọi workload.** Với truy cập tuần tự qua rất nhiều key một lần, giữ mọi key vừa đến có thể tạo churn. Với hot set thay đổi nhanh theo chiến dịch, policy cần thích ứng. Khi value size rất khác nhau, cần cân nhắc **giá trị trên mỗi đơn vị bộ nhớ** bên cạnh recency/frequency.

### Một giới hạn dễ hiểu: entry nhỏ và entry lớn

Một kết quả báo cáo 8 MiB được đọc một lần/giờ, trong khi hàng nghìn value 2 KiB được đọc mỗi giây. Dù báo cáo tốn CPU lớn để tái tạo, việc giữ nó có thể làm hàng nghìn value nhỏ bị eviction. Khi đó có thể:

1. Không đưa báo cáo vào cùng cache với hot entries nhỏ.
2. Đặt ngưỡng tối đa cho kích thước **một value**.
3. Dùng cache riêng theo nhóm kích thước hoặc cách truy cập.
4. Đo **lượt tái tạo tránh được × chi phí tái tạo** trên mỗi MiB để xác định nhóm đáng giữ.

## 13. Cache thrashing: khi giới hạn làm hệ thống tốn hơn

**Thrashing** là tình huống working set hữu ích lớn hơn capacity, khiến các request liên tục nạp vào rồi đẩy entry của nhau ra.

~~~text
Capacity chỉ đủ 3 entry, nhưng mỗi vòng truy cập A B C D:

Read A -> miss -> lưu A
Read B -> miss -> lưu B
Read C -> miss -> lưu C
Read D -> miss -> loại một entry, lưu D
Read A -> có thể lại miss vì A đã bị loại
Read B -> có thể lại miss ...
~~~

Đây chỉ là mô tả trực giác; kết quả chính xác phụ thuộc chính sách admission/eviction. Dấu hiệu thrashing trong vận hành:

- Hit rate giảm, miss rate và eviction rate tăng cùng lúc.
- Origin QPS, CPU database hoặc lượt gọi API tăng bất thường.
- Nhiều key bị nạp lại trong thời gian ngắn hơn TTL dự kiến.
- Cache vẫn dùng gần hết capacity nhưng **không tránh được nhiều lần đọc nguồn**.
- p95/p99 độ trễ tăng, đặc biệt khi nhiều request cùng miss một hot key.

Tăng RAM có thể giúp nếu working set hơi lớn hơn ngân sách. Nhưng nếu vấn đề là **key cardinality** không giới hạn, payload khổng lồ hoặc truy cập ít lặp, tăng RAM chỉ trì hoãn sự cố. Nên thử tối ưu key, phân nhóm, admission và cấu trúc value trước khi chỉ tăng capacity.

## 14. Cache stampede khi eviction hot key

Eviction không chỉ làm mất một hit. Nếu một **hot key** bị loại và 500 request cùng đọc ngay sau đó, chúng có thể đồng loạt miss và gọi nguồn — một dạng **cache stampede** tương tự TTL hết hạn.

Một cách hạn chế:

~~~mermaid
flowchart TD
    A[Request đọc key] --> B{Cache hit?}
    B -->|Có| C[Trả dữ liệu cache]
    B -->|Không| D{Đã có load in-flight cho key?}
    D -->|Có| E[Theo follower, đợi kết quả]
    D -->|Không| F[Đăng ký leader và tải nguồn]
    F --> G{Value đáng giữ và hợp lệ?}
    G -->|Có| H[Ghi cache theo capacity và TTL]
    G -->|Không| I[Chỉ trả kết quả hoặc lỗi phù hợp]
    H --> J[Hoàn thành tác vụ chung]
    I --> J
    E --> J
~~~

Các biện pháp kết hợp:

- **Single-flight theo key**: gộp request đồng thời trong một JVM hoặc phạm vi provider hỗ trợ.
- **Giới hạn concurrency**: ngăn hàng nghìn key khác nhau cùng miss phá vỡ giới hạn kết nối nguồn.
- **TTL jitter/refresh có kiểm soát**: tránh đồng loạt hết hạn.
- **Admission/oversize guard**: tránh kết quả một lần truy cập hoặc quá lớn làm đẩy hot set.
- **Negative caching có giới hạn**: tránh nhiều truy vấn đến key không tồn tại; giới hạn TTL và số key để tránh kẻ gửi ID ngẫu nhiên chiếm bộ nhớ.

Nếu có nhiều instance, single-flight cục bộ **không bảo đảm toàn cụm chỉ một lần nạp**; Redis dùng chung cũng không tự giải quyết điều này nếu ứng dụng dùng `GET` rồi `SET` đơn lẻ.

## 15. Dung lượng nhiều instance và cache nhiều tầng

Một cache Caffeine có weight budget 64 MiB chạy trên **5 instance** không có nghĩa toàn ứng dụng chỉ tiêu thụ 64 MiB:

~~~text
Instance 1: cache budget ~64 MiB weight
Instance 2: cache budget ~64 MiB weight
Instance 3: cache budget ~64 MiB weight
Instance 4: cache budget ~64 MiB weight
Instance 5: cache budget ~64 MiB weight

Tổng budget trọng số cấu hình: 5 × 64 = 320 MiB weight.
Footprint RAM thật còn phải đo trên từng JVM.
~~~

Nếu các instance lưu cùng một working set, bản sao bị nhân lên. Nhưng cache cục bộ thường có độ trễ đọc rất thấp và giảm lượt gọi Redis; đánh đổi là memory, warm-up riêng, độ mới và invalidation liên instance.

Một kiến trúc hai tầng:

~~~text
Request -> Caffeine local (L1) -> Redis shared (L2) -> Database/API
~~~

**L1** có thể giới hạn theo weight nhỏ cho hot set. **L2** có budget `maxmemory` và eviction policy theo tập key toàn cụm. Cần đo riêng hit L1, hit L2, miss về nguồn; một request hit L1 không tạo GET Redis. Khi nguồn thay đổi, invalidation phải đi qua các tầng; chỉ xóa Redis có thể để L1 giữ bản cũ đến TTL.

Giới hạn tài nguyên phải tính **tổng bộ nhớ**, nhân bản, peak load, heap/GC, memory của Redis và ngân sách cho hạ tầng. Không thể cộng `maximumWeight` với `maxmemory` rồi coi là tổng RSS chính xác vì cách đếm khác nhau.

## 16. Tác động đến tính đúng đắn và độ mới

Eviction vì thiếu dung lượng **không** có nghĩa dữ liệu đã thay đổi, và expiration theo TTL **không** có nghĩa database không có bản ghi. Khi cache miss do bất kỳ nguyên nhân nào, ứng dụng phải nạp từ nguồn có thẩm quyền hoặc sử dụng fallback đã định nghĩa.

Trường hợp dữ liệu nguồn cập nhật, ứng dụng vẫn phải:

1. Xác định cache key phụ thuộc (chi tiết, danh sách, báo cáo).
2. Invalidate hoặc update sau mốc commit phù hợp.
3. Xử lý race giữa loader cũ và thao tác update/invalidation để tránh stale repopulation.
4. Dùng TTL/phiên bản để giới hạn độ cũ nếu nghiệp vụ cho phép.

Không nên cố giữ tỷ lệ hit bằng cách bỏ qua invalidation. Một cache nhỏ nhưng đúng còn tốt hơn cache lớn liên tục trả bản cũ ở bước nghiệp vụ quan trọng.

## 17. Đo để chọn giới hạn và biết khi nào phải chỉnh

Một bộ theo dõi hữu ích cho **mỗi nhóm cache**:

| Chỉ số | Câu hỏi trả lời |
| --- | --- |
| `cache_entries` hoặc `estimatedSize` | Có bao nhiêu mapping đang tồn tại? |
| Ước lượng byte/weight đang giữ | Cache sử dụng bao nhiêu ngân sách đã định nghĩa? |
| Payload size p50/p95/p99 và max | Có value bất thường chiếm phần lớn bộ nhớ không? |
| Hit/miss rate theo nhóm API/key | Cache có tái sử dụng dữ liệu đáng kể không? |
| Eviction count/rate và nguyên nhân | Bao nhiêu entry bị loại vì pressure/capacity? |
| Origin load count, source latency, DB QPS | Eviction có khiến tải nguồn tăng? |
| p50/p95/p99 response latency | Người dùng được lợi hay chịu miss nhiều hơn? |
| Heap/GC/RSS của JVM, Redis memory/RSS | Có áp lực bộ nhớ và fragmentation thực tế không? |
| Lỗi ghi cache/Redis `OOM`, timeout | Capacity policy có gây mất chức năng hoặc ảnh hưởng API? |
| TTL expiration, invalidation rate | Phân biệt key hết hạn, bị xóa và bị eviction. |
| Stale-read incidents | Bảo đảm độ mới/tính đúng đắn không bị đánh đổi để tăng hit. |

Với Caffeine, `recordStats()` cho phép xem `cache.stats()` gồm hit/miss và eviction count. Cần bổ sung đo weight/heap thực tế nếu mục tiêu là byte, vì `estimatedSize()` chỉ là ước lượng **số mapping**, không phải bộ nhớ. Với Redis, dùng `INFO memory`, `INFO stats` và `MEMORY USAGE` theo mẫu; xem delta theo thời gian, không chỉ giá trị tích lũy.

**Thực nghiệm có kiểm soát:** thay một giới hạn (ví dụ 32 MiB → 64 MiB trọng số) trên cùng nhóm traffic, đo khi warm-up và steady state; kiểm tra hit rate, origin QPS, p95/p99, eviction, memory và lỗi. Nếu tăng capacity không còn làm giảm tải nguồn/độ trễ đáng kể, có thể đã chạm điểm lợi ích cận biên giảm. Không đưa cache key/ID người dùng làm metric label vì cardinality và rủi ro lộ thông tin.

## 18. Tình huống thiết kế

### A. Một entry 50 MiB trong cache giới hạn 1.000 mục

Cache có 100 entry 1 KiB và một value 50 MiB, nhưng cấu hình `maximumSize(1_000)`. Hệ thống vẫn thiếu RAM. Vì sao?

**Gợi ý:** `maximumSize` giới hạn số mapping, không giới hạn byte. Thử `maximumWeight` với weigher ước lượng kích thước, giới hạn kích thước một value hoặc tách nhóm payload lớn.

### B. Trọng số của List thay đổi

`weigher` dựa vào `list.size()`. Lúc ghi list có 10 phần tử; code khác thêm thành 50.000 phần tử vào **cùng object**. Vì sao cache vẫn có thể tưởng entry nhẹ?

**Gợi ý:** Caffeine không liên tục cân lại object sau mọi lần mutate. Dùng value bất biến/defensive copy và thay entry qua `put` khi dữ liệu đổi.

### C. Redis policy volatile-lru và nhiều key không có TTL

Redis chạm `maxmemory` nhưng phần lớn key không có expiration. Vì sao có thể xuất hiện lỗi ghi dù trên server đang bật eviction policy?

**Gợi ý:** `volatile-lru` chỉ xét key có TTL. Key không TTL không thuộc tập có thể loại theo policy này; phải thiết kế TTL đúng, cân nhắc policy hoặc tách dataset.

### D. Hit rate cao nhưng nhiều stale-read

Đội vận hành tăng TTL và tăng capacity làm hit rate từ 80% lên 98%. Tuy nhiên, giá sản phẩm trong cache thường chậm hơn database 30 phút. Có nên xem đây là thành công?

**Gợi ý:** Không. Mục tiêu gồm độ mới và đúng. Cần đo tuổi dữ liệu, xác minh invalidation/refresh, không dùng hit rate làm chỉ số thành công duy nhất.

### E. Năm instance cùng cache dữ liệu

Mỗi JVM dùng Caffeine `maximumWeight(64 MiB)`. Có thể báo tổng bộ nhớ cache của cluster bằng đúng 64 MiB không?

**Gợi ý:** Không. Tổng giới hạn trọng số cấu hình tối đa khoảng 5 × 64 MiB ở các JVM, còn byte RAM thật phụ thuộc model trọng số và overhead. Phải đo từng instance.

### F. Cache có giá trị nạp lại không đồng đều

Entry A được đọc 100 lần/phút và mất 80 ms khi miss; entry B được đọc 1 lần/ngày và mất 5 ms. Nếu capacity không đủ, nên ưu tiên nhóm nào?

**Gợi ý:** Ưu tiên A dựa trên công việc nguồn được tránh, đồng thời xét trọng số/byte của từng entry và tính đúng đắn. Không chỉ chọn theo thứ tự ghi vào cache.

## 19. Checklist triển khai production

- [ ] Có phân bố số key, value size p50/p95/p99 và working set theo nhóm nghiệp vụ.
- [ ] Chọn **số mục** khi value tương đối đồng đều; **trọng số** khi size khác biệt; **memory limit** theo hạ tầng Redis.
- [ ] Hiểu trọng số không phải byte thực nếu chưa đo/hiệu chỉnh hàm weigher.
- [ ] Có headroom cho heap/GC/allocator, buffer, replication và peak load.
- [ ] Đặt giới hạn kích thước một value và chính sách cho key cardinality cao.
- [ ] Chọn eviction policy dựa trên hot/cold và pattern truy cập, không chỉ thói quen.
- [ ] Không nhầm eviction với TTL và invalidation.
- [ ] Cơ chế single-flight, timeout và giới hạn concurrency bảo vệ nguồn khi cache miss hàng loạt.
- [ ] Cache key phân tách đúng tenant, quyền và mọi tham số làm đổi dữ liệu.
- [ ] Giới hạn cục bộ được cộng theo từng instance; kiểm soát cả L1/L2 nếu đa tầng.
- [ ] Thử nghiệm oversize entry, Redis memory pressure, lỗi ghi cache và fallback.
- [ ] Đo hit/miss, eviction, origin load, memory, p95/p99 và độ mới trước/sau.

## Tổng kết

**Giới hạn số mục** đặt ngân sách theo số entry, đơn giản nhưng không bảo vệ trước value quá lớn. **Giới hạn dung lượng bộ nhớ** đặt ngân sách theo cách hệ thống hạch toán byte, như Redis `maxmemory`; cần tính overhead và headroom thực tế. **Giới hạn trọng số** như Caffeine `maximumWeight` cho phép ứng dụng quy đổi kích thước hoặc mức tiêu thụ của mỗi entry thành một đơn vị thống nhất, nhưng không tự đo heap chính xác. Chọn loại giới hạn phải dựa trên **phân phối kích thước, số key hữu ích, mức tái sử dụng và chi phí tái tạo**, rồi phối hợp TTL, eviction policy, invalidation, single-flight và kiến trúc nhiều instance. Một cache tốt không phải cache giữ được nhiều entry nhất, mà là cache **trong ngân sách dung lượng vẫn tránh được nhiều công việc nguồn, giữ độ trễ tốt và trả dữ liệu đúng, đủ mới**.
