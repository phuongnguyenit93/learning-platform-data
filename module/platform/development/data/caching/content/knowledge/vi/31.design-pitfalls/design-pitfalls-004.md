# Không giới hạn dung lượng hoặc số lượng khóa

## 1. Lỗi thiết kế: cache tăng không có điểm dừng

Trong chương **Lỗi thiết kế** của module **DATA_CACHING**, mục tiêu của cache vẫn là **giảm độ trễ và tải nguồn dữ liệu mà kiểm soát được tính đúng đắn, độ mới và dung lượng**. Một cache ban đầu hoạt động rất tốt có thể trở thành nguyên nhân làm API chậm, hết bộ nhớ hoặc quá tải database nếu ứng dụng không giới hạn **số entry, tổng dung lượng, kích thước mỗi value, số biến thể của cache key và tốc độ đưa dữ liệu mới vào cache**.

Hãy xét endpoint tìm kiếm:

~~~http
GET /api/products?category=ssd&sort=price&page=1
GET /api/products?category=ssd&sort=price&page=2
GET /api/products?category=ssd&sort=price&page=3
~~~

Một kỹ sư triển khai `@Cacheable` cho mọi kết quả tìm kiếm, dùng toàn bộ query parameters làm key và đặt TTL 30 phút. Khi người dùng bổ sung hàng nghìn combinations của filter, sort, cursor, locale, currency hoặc giá từ–đến, **phần lớn keys chỉ được đọc một lần**. Nếu không có ranh giới dung lượng hoặc admission policy, hệ thống liên tục giữ kết quả có ít giá trị tái sử dụng.

### 1.1. Những biểu hiện có thể quan sát

- Caffeine L1 tăng đến sát JVM heap limit; GC pause/p99 tăng, pod bị OOMKilled hoặc JVM `OutOfMemoryError`.
- Redis `used_memory` tăng, xuất hiện `evicted_keys` hoặc SET errors theo `maxmemory-policy`.
- Cache key count/cardinality tăng nhanh dù HTTP request rate không đổi.
- Hot keys bị long-tail one-off keys đẩy ra khỏi cache; hit rate giảm, source QPS tăng.
- Redis memory ổn ở mức tổng nhưng một shard/tenant chiếm phần lớn capacity.
- Mỗi lần deploy, failover, flush hoặc eviction wave tạo một đợt cold misses và cache stampede xuống database.
- Metrics chứa raw query/key hoặc ID làm tăng số lượng time series, khiến **hệ quan sát cũng bị quá tải**.

Lỗi này không chỉ là “quên set `maximumSize`”. Cần phân biệt **bao nhiêu entry được giữ**, **bao nhiêu byte mỗi entry tiêu thụ**, **bao nhiêu biến thể được tạo**, và **giá trị của mỗi entry khi tái sử dụng**.

### 1.2. Phạm vi bài học

Hệ thống mẫu xuyên suốt:

- 8 Spring Boot pods; mỗi pod có Caffeine L1.
- Redis L2 dùng chung, PostgreSQL hoặc search index là nguồn dữ liệu.
- Cache `ProductCard` (entity), `QueryPage` (danh sách đã lọc/sắp xếp), `NotFound` (negative result).
- Key phụ thuộc trusted tenant, locale, currency, price tier, schema version và các filters thật sự ảnh hưởng output.
- Có domain event invalidation sau DB commit.

Trong thực tế, các con số dung lượng/RPS/TTL ở đây chỉ là **ví dụ minh họa**, không phải mặc định dùng cho production. Chọn giới hạn dựa vào histogram kích thước, hot working set, source capacity, freshness SLO, memory overhead và failure tests của chính hệ thống.

### 1.3. Kết quả học tập

Sau bài này, người học có thể:

1. Nhận ra cache có **key cardinality tăng không giới hạn**, kể cả khi TTL hữu hạn.
2. Tính sơ bộ footprint của Caffeine L1 × số pods và Redis L2 × replication.
3. Chọn `maximumSize`, `maximumWeight`, admission policy, TTL và per-key size limits phù hợp.
4. Cấu hình Redis `maxmemory`/eviction policy và phân biệt các hành vi khi thiếu bộ nhớ.
5. Kiểm soát query/cardinality explosion, multi-tenant fairness và chi phí của negative caching.
6. Thiết kế metric/alert, source protection, controlled load test và runbook khi eviction/OOM.
7. Tránh tăng hit rate bằng cách giữ entry sai scope hoặc quá hạn freshness.

## 2. Phân biệt số khóa, dung lượng, working set và churn

Một cache có 100.000 keys chưa chắc lớn hơn cache có 2.000 keys: một entry có thể là DTO 500 bytes, nhưng một QueryPage khác có thể chứa hàng trăm nghìn IDs hoặc blob nhiều MB.

| Thuật ngữ | Định nghĩa thực hành | Câu hỏi vận hành |
| --- | --- | --- |
| **Entry/key count** | Số cache entries hiện tồn tại | Có bao nhiêu bản được giữ? |
| **Value bytes** | Kích thước payload serialized/in-memory | Một bản tốn bao nhiêu byte? |
| **Total retained memory** | Payload + key + metadata + allocator/runtime overhead | Redis/heap thật sự tiêu bao nhiêu? |
| **Key cardinality** | Số key khác nhau có thể được tạo trong một khoảng hoặc miền input | Không gian biến thể lớn đến đâu? |
| **Key churn** | Tốc độ keys mới xuất hiện và bị expire/evict | Hot set có bị keys dùng một lần đẩy ra? |
| **Hot working set** | Tập keys được truy cập lặp lại trong window quan tâm | Bao nhiêu bộ nhớ mới mang lại đa số hits? |
| **Admission** | Quyết định có đưa một value vừa tải vào cache hay không | Mọi miss có đáng lưu không? |
| **Eviction** | Loại entry để giải phóng capacity | Entry nào phải rời cache khi đầy? |
| **Expiration** | Entry hết điều kiện sử dụng theo thời gian/policy | Bao lâu thì value không còn hợp lệ? |
| **Invalidation** | Chủ động làm mất hiệu lực do nghiệp vụ thay đổi | Khi source update, key nào phải bị xóa/revalidate? |
| **Quota** | Giới hạn theo service/tenant/region/operation | Ai được tiêu bao nhiêu capacity? |

### 2.1. Một hệ có thể vừa “ít keys” vừa mất kiểm soát

~~~text
productCard cache:
  100.000 entries × 0,8 KiB payload ≈ 78,1 MiB payload

queryPage cache:
  2.000 entries × 300 KiB payload ≈ 585,9 MiB payload
~~~

Các số trên **chưa gồm** key strings, metadata, Java object overhead, Redis allocator, fragmentation hoặc replication. Đặt `maximumSize(20_000)` cho QueryPage vẫn có thể nguy hiểm nếu một entry nặng bất thường.

### 2.2. “Số key đang còn” khác “số key từng được tạo”

Một keyspace có thể chỉ giữ 10.000 keys tại một thời điểm, nhưng churn hàng triệu keys/giờ do filters tùy ý. Khi TTL ngắn hoặc eviction mạnh, **current key count** có thể trông ổn trong khi:

- Cache fill/serialization tốn CPU, network và memory allocator.
- Database/source bị nhiều misses liên tiếp.
- Redis writes/replication/AOF churn tăng.
- Hot entries liên tục bị loại, rồi phải tải lại.

Vì vậy cần đo **new-key admission rate**, unique-key estimate trong sliding window, eviction/expiration rates và source loader QPS, không chỉ gauge `estimatedSize` hoặc `DBSIZE`.

### 2.3. Cardinality lớn không phải lúc nào cũng là lỗi

Một kho 50 triệu products có thể có tập key identity lớn là hợp lệ, nhưng **hot working set** chỉ vài nghìn products và admission/eviction giới hạn footprint. Ngược lại, chỉ 5.000 biến thể query nặng 1 MB đã có thể vượt RAM budget của một pod.

Phân tích nên bắt đầu từ **reuse distribution và size distribution**, thay vì tuyên bố mọi hệ phải có dưới một số keys cố định.

## 3. Vì sao TTL không thay thế giới hạn dung lượng?

TTL trả lời “**bao lâu value có thể được giữ/được xem là fresh?**”, còn capacity trả lời “**tại cùng một thời điểm hệ được giữ tối đa bao nhiêu tài nguyên?**”. Hai câu hỏi độc lập.

### 3.1. Mô hình sơ bộ cho key churn

Giả sử API tiếp nhận `λ = 3.000` keys mới/giây, hầu hết duy nhất, mỗi entry serialized trung bình `s = 2 KiB`, TTL `T = 600 giây`. Bỏ qua evictions, nguồn updates, overhead và giả định traffic/size ổn định:

\[
N_{\mathrm{live}}\approx\lambda T
=3.000\times600=1.800.000\text{ keys}
\]

\[
M_{\mathrm{payload}}\approx N_{\mathrm{live}}s
=1.800.000\times2\text{ KiB}
\approx3,43\text{ GiB}
\]

**TTL chỉ 10 phút vẫn dẫn đến hơn ba GiB payload** trong điều kiện trên. Key/allocator/metadata overhead và replication có thể làm tổng memory lớn hơn đáng kể.

Nếu TTL còn 60 giây, mô hình còn khoảng 0,34 GiB payload, nhưng source/cache writes có thể vẫn 3.000/s và key churn cao; giảm TTL có thể **tăng miss rate** và giảm hit-value. Do đó không tối ưu TTL đơn độc.

### 3.2. TTL dài và eviction là hai công cụ khác nhau

| Biện pháp | Giải quyết | Không giải quyết |
| --- | --- | --- |
| TTL ngắn | Hạn chế thời gian giữ và stale window | Không đảm bảo peak bytes nếu tạo key quá nhanh |
| L1 `maximumSize` | Chặn tăng số entries trong một cache | Không chặn một value nặng quá mức |
| L1 `maximumWeight` | Dùng weight ước lượng để giới hạn footprint | Không tự đo chính xác heap size/GC |
| Redis `maxmemory` + eviction | Ràng buộc Redis memory theo policy | Không phân chia công bằng tenant/region |
| Per-entry size limit | Chặn một payload quá lớn | Không chặn hàng triệu entry nhỏ |
| Admission policy | Không cache entries ít khả năng reuse | Không bảo đảm freshness, tenant scope |
| Per-tenant quotas | Tránh một tenant độc chiếm | Không thay total process/server limit |
| Rate limit/validation | Chặn việc tạo vô số key tùy ý | Không thay capacity/eviction |

### 3.3. Expiration không đồng nghĩa bộ nhớ đã thu hồi ngay

**Caffeine:** expired entries có thể được dọn trong các lần đọc/ghi hoặc maintenance; `estimatedSize()` không nhất thiết là số entry usable tuyệt đối ở mọi thời điểm. Cần theo dõi eviction/removal, heap và GC cùng policy.

**Redis:** TTL expiration có cả passive/active mechanisms; một key hết TTL không có nghĩa từng byte đã được thu hồi đúng thời điểm deadline. `used_memory`/`expired_keys`/`evicted_keys` có semantics khác nhau và `maxmemory` không phải TTL.

**Browser/CDN:** các bản sao có quy tắc storage riêng; Redis DEL hoặc Caffeine eviction không xóa bản trong browser hoặc CDN.

### 3.4. TTL không xóa được hot-key stampede

Nếu 1.000 requests cùng đến sau khi một key hot hết TTL, nhiều pods có thể cùng miss. TTL jitter giúp phân tán một số synchronized expirations nhưng không thay **per-key coalescing, bounded source concurrency hoặc source deadlines**. Capacity lớn cũng không bảo đảm tránh stampede khi có flush, deploy namespace mới hoặc Redis failover.

## 4. Hậu quả dây chuyền: cache có thể khiến hệ chậm hơn không cache

Một cache quá lớn hoặc churn cao tạo hiệu ứng nhiều tầng:

~~~mermaid
flowchart TD
    A["Query/key cardinality tăng"] --> B["Nhiều entries chỉ dùng một lần"]
    B --> C["Cache fills, memory/serialization tăng"]
    C --> D{"Capacity có giới hạn?"}
    D -->|Không| E["Heap/OOM hoặc Redis memory pressure"]
    D -->|Có| F["Eviction/admission churn tăng"]
    E --> G["Restart/cold cache"]
    F --> H["Hot entries bị thay thế"]
    G --> I["Source misses tăng"]
    H --> I
    I --> J["DB QPS/p99/pool wait tăng"]
    J --> K["Retry/stampede và API SLO xấu đi"]
~~~

### 4.1. JVM: giới hạn heap không tự giới hạn cache

Khi `ConcurrentHashMap` giữ object references vô thời hạn, GC không thể giải phóng chúng vì vẫn reachable. JVM `-Xmx` chỉ chặn tổng heap bằng OOM, **không phải eviction policy**. Pod có memory limit còn chứa metaspace, native buffers, thread stacks, direct memory, JIT/other overhead; một heap gần `-Xmx` có thể dẫn tới container OOMKill trước khi JVM tự có cơ hội xử lý.

### 4.2. Redis: maxmemory có thể biến lỗi lưu cache thành lỗi request

Nếu Redis ở `noeviction` và sử dụng quá memory budget, các write commands cần thêm bộ nhớ có thể trả errors. Nếu ứng dụng coi `SET` cache là điều kiện bắt buộc để hoàn tất một GET hoặc nuốt lỗi rồi retry không hạn, performance/availability có thể giảm mạnh. Nếu chính Redis còn lưu sessions, queue hoặc dữ liệu không được mất, lựa chọn eviction policy không phù hợp có thể gây hậu quả **nặng hơn một cache miss**.

### 4.3. Cache pollution gây source amplification

Một long-tail query được cache dù không được đọc lại làm tốn memory và đẩy hot ProductCards khỏi Caffeine. Các hot requests sau đó miss, đi Redis/DB. Vì thế cache “càng có nhiều dữ liệu” không đồng nghĩa API nhanh hơn.

### 4.4. Multi-pod và tài nguyên chia sẻ

Với 8 pods, mỗi pod có `maximumSize=50.000` không đồng nghĩa cả cluster chỉ có 50.000 local entries. Trong trường hợp các pods giữ các bản sao khác nhau, tổng **entry slots** có thể tới khoảng 400.000 trên fleet; nếu cùng hot values, tổng số bản sao trong heap vẫn có thể 8 lần. Redis L2/replicas cũng giữ copies riêng. Capacity planning phải tính **tổng footprint toàn hệ và từng failure domain**, không chỉ một cache object.

## 5. Chẩn đoán key cardinality explosion từ API contract

Một cache key đúng phải chứa đủ tham số làm thay đổi output. Nhưng điều đó không đồng nghĩa **mọi tổ hợp tham số đều đáng cache**. Một API tìm kiếm có hàng triệu biến thể hợp lệ cần policy admission/quotas bên cạnh canonical key.

### 5.1. Tích số tổ hợp đã đủ lớn

Giả sử endpoint cho:

~~~text
12 categories
8 sort modes
4 locales
3 currencies
50 trang được phép
6 price tiers
~~~

Số tổ hợp lý thuyết:

\[
12\times8\times4\times3\times50\times6
=345.600\text{ keys}
\]

Chưa tính filters hãng, mức giá, attributes, search keyword, cursor và tenants. Với khoảng giá có thể chọn từng đơn vị, timestamp động hoặc cursor duy nhất, miền key có thể **gần như vô hạn** dù requests hợp lệ.

### 5.2. Thứ tự tham số: hai key khác nhau nhưng kết quả giống nhau

~~~text
GET /products?category=ssd&brand=A&brand=B&sort=price
GET /products?sort=price&brand=B&category=ssd&brand=A
~~~

Nếu `brand` được định nghĩa là **set filter**, hai requests phải canonicalize thành cùng business query identity. Nhưng nếu thứ tự filters có ý nghĩa trong ứng dụng, không được tự sắp xếp. Chuẩn hóa key và parser của origin phải đồng nhất về case, Unicode, defaults, duplicate parameters và encoding.

Một `KeyGenerator` nhận trực tiếp raw query string thường tạo **nhiều keys cho cùng kết quả**; ngược lại bỏ qua tham số currency/tenant để giảm cardinality có thể tạo **cache poisoning/cross-tenant leak**. Phải phân biệt:

- **Giảm cardinality đúng:** chuẩn hóa các biểu diễn *tương đương*.
- **Giảm cardinality sai:** gộp các requests cho *representations khác nhau*.

### 5.3. Key chứa timestamp hoặc request ID

~~~text
BAD:
  product:P123:requestedAt=2026-12-05T10:20:01.001
  product:P123:requestedAt=2026-12-05T10:20:01.002

GOOD:
  publicProduct:v4:<trustedScope>:P123
~~~

Nếu `requestedAt` không ảnh hưởng source projection, không đưa nó vào key. Nếu report **thật sự phụ thuộc thời gian**, dùng business-defined time bucket/source snapshot generation với giới hạn và freshness phù hợp; đừng xóa một chiều nghiệp vụ bắt buộc chỉ để tăng hit ratio.

### 5.4. Optional/default/null tạo nhiều biến thể ngầm

~~~text
?sort=
?sort=default
(không có sort)
?sort=price_asc
~~~

Đối với app coi “không có sort” và `sort=default` tương đương, key builder nên thống nhất. Tương tự `page=1` và default page, `currency=vnd`/`VND` theo allowlist, locale canonicalization, khoảng giá nguyên/decimal và duplicate params. Nhưng giá trị `null` khác `empty string` có thể là một business state riêng; cần tests.

### 5.5. Kích thước key cũng là capacity

Một Redis key 1 KB cho mỗi truy vấn dài có thể tốn đáng kể memory và network, ngay cả khi value chỉ 200 bytes. Keys chứa full filter JSON còn dễ đưa identifiers nhạy cảm vào Redis key listing, trace/log và metrics. Có thể dùng canonical serialized descriptor rồi **hash đủ mạnh** để tạo suffix ngắn; kèm schema version/namespace và tránh hash collision thực dụng.

Hash không làm giảm **số lượng biến thể logic**: một triệu query descriptors khác nhau vẫn sinh một triệu hashes. Hash cũng không tự đảm bảo tenant scope, ACL hoặc privacy nếu metadata khác vẫn bị log.

### 5.6. Bảng rủi ro theo loại key

| Region | Cardinality pattern | Capacity/admission đề xuất |
| --- | --- | --- |
| ProductCard by trusted ID | Nhiều IDs nhưng Zipf hot set | Caffeine bounded size/weight; Redis TTL/capacity |
| Popular categories | Cardinality nhỏ, reuse cao | Cache tốt với TTL/invalidation rõ |
| Arbitrary full-text search | Gần one-off nếu query dài/ngẫu nhiên | Cache chọn lọc/hot query threshold |
| Query page số trang lớn | Pages sâu thường ít reuse | Giới hạn page/pageSize, không cache trang sâu |
| Per-user dashboard | Nhiều users, giá trị private | Cân nhắc bypass shared cache hoặc per-scope quota |
| Negative NotFound for arbitrary IDs | Dễ bị enumeration/high-cardinality | Bounded short TTL, admission/rate limiting |
| Timestamped report | Nhiều time buckets | Coarse bucket khi semantics cho phép; cap windows |
| Image/media blobs | Ít keys nhưng value rất lớn | Size limit, chuyên dụng CDN/object storage, không cache JVM |

## 6. Thiết kế ngân sách bộ nhớ trước khi đặt một ngưỡng

Không nên lấy số `maximumSize=100_000` từ bài blog làm mặc định. Hãy xuất phát từ **ngân sách mỗi pod và mỗi Redis instance**, đo payload size distribution, hot-set reuse và overhead.

### 6.1. Ước lượng Caffeine footprint cho mỗi pod

\[
M_{\mathrm{L1}}\approx
\sum_{i\in\mathrm{entries}}
\bigl(M_{\mathrm{key},i}
+M_{\mathrm{value},i}
+M_{\mathrm{entryOverhead},i}\bigr)
\]

Với một ước lượng đơn giản:

~~~text
JVM -Xmx:                         1.536 MiB
Other app heap and GC headroom:    1.300 MiB
L1 target budget:                    236 MiB

Observed median entry retained size: 1,5 KiB
Observed p95 entry retained size:     5,0 KiB
~~~

Nếu sử dụng trung bình giả định 2,5 KiB/entry, 60.000 entries tốn khoảng 146,5 MiB chỉ ở entry estimate (chưa kể error/cost model), có thể phù hợp hơn 150.000 entries. Nhưng memory per Java object không tính chắc bằng `UTF-8 JSON length`: String/Map/List references, object headers, alignment và GC live data khác nhau; cần heap profiling và thử tải thực.

### 6.2. Con số `maxSize` nên gắn với working set

Nếu 30.000 hot ProductCards tạo 85% entity traffic, không nhất thiết giữ 500.000 long-tail ProductCards trong L1. Một cache có `maximumSize=40.000` và admission phù hợp có thể có hit rate tốt hơn cache không giới hạn trong một pod nhỏ, vì không làm heap/GC xấu đi.

Tuy nhiên làm cache quá nhỏ cũng có chi phí: eviction tăng, Redis L2 QPS/DB tải tăng. Tối ưu bằng **hit curve theo budget**, không chỉ giảm memory nhiều nhất.

### 6.3. Value sizes có heavy tail

Nếu p99 QueryPage là 500 KiB trong khi median 2 KiB, phép tính lấy trung bình dễ che một số entries cực nặng. Nên đo histograms:

- Serialized bytes (Redis).
- Estimated retained heap weight (Caffeine).
- Largest accepted/rejected entry size.
- Key byte length.
- Batch sizes/pages/cursor count.

Đặt **per-entry maximum** để bảo vệ khỏi một value bất thường ngay cả khi cache có total capacity. Ví dụ một QueryPage quá 128 KiB thì không đưa vào L1; có thể lấy lại từ source theo policy hoặc lưu nơi phù hợp khác.

### 6.4. Nhiều pods và Redis replicas

Với 8 pods, L1 budget 200 MiB mỗi pod có thể tiêu khoảng **1,6 GiB across fleet** khi đầy. Redis primary dataset 4 GiB với một replica có thể cần khoảng **8 GiB data memory across nodes**, chưa kể client/output buffers, replication backlog, persistence/OS overhead và fragmentation. Trong Redis Cluster, từng primary có `maxmemory`/policy riêng; không được suy tổng maxmemory một shard là toàn cluster.

Đây là **footprint across machines**, không phải một heap duy nhất. Mỗi failure domain phải còn headroom để failover, restart, loader bursts và application growth.

### 6.5. Source budget cũng là capacity

Giữ 80 MiB cache thay vì 200 MiB có thể làm DB QPS tăng gấp ba. Do đó một capacity decision phải đặt cạnh:

~~~text
API RPS + p95/p99
L1/L2 conditional hit ratios by region
Source loaders/s and DB statements/s
Pool saturation and query p99
Caffeine heap/GC/eviction
Redis used_memory/eviction/write errors/replica lag
Value size distribution and admission rate
Freshness/scope violations (must stay within contract)
~~~

## 7. Caffeine L1: `maximumSize` cho entry nhỏ và tương đối đồng đều

Caffeine là lựa chọn cho in-process cache có eviction/admission policy hiệu quả. **Đặt giới hạn rõ cho mỗi region**; đừng dùng `ConcurrentHashMap` không bound rồi trông chờ GC giải quyết.

### 7.1. Native Caffeine bounded cache

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

record ProductKey(String tenant, String productId, String locale) {}
record PublicProductCard(String productId, String displayName, long priceMinor) {}

final class ProductCardLocalCache {
    private final Cache<ProductKey, PublicProductCard> cache =
        Caffeine.newBuilder()
            .maximumSize(40_000)
            .expireAfterWrite(Duration.ofSeconds(20))
            .recordStats()
            .build();

    PublicProductCard getIfPresent(ProductKey key) {
        return cache.getIfPresent(key);
    }

    void put(ProductKey key, PublicProductCard value) {
        cache.put(key, value);
    }
}
~~~

Ví dụ này **không đầy đủ các chiều key** cho giá/currency/tier ngoài demo; production key phải chứa tất cả chiều ảnh hưởng projection, tenant từ trusted context. `maximumSize(40_000)` là policy bound theo số entry, **không phải cam kết resident heap chính xác** vào mọi nanosecond. Chính sách của Caffeine thường được mô tả là **Window TinyLFU** giúp chọn entry có khả năng reuse cao; vẫn phải kiểm bằng workload thật.

### 7.2. Khi nào `maximumSize` phù hợp?

- Giá trị có kích thước tương đối đồng đều.
- Chi phí giữ một entry ổn định và có thể ước lượng.
- Cache region có nhiều keys nhưng tập hot hạn chế.
- Chấp nhận total bytes chỉ được kiểm soát gián tiếp.

Không dùng cùng `maximumSize` cho ProductCard nhỏ và report payload vài MB. Một `maximumSize=10_000` có thể là vài MiB ở region này nhưng nhiều GiB ở region khác.

### 7.3. Không nhầm `maximumSize` với `@Cacheable` tự cấu hình

Khi dùng Spring Cache, chỉ viết `@Cacheable(cacheNames="products")` không tự tạo capacity policy phù hợp. Cần xem provider đang là `CaffeineCacheManager`, Redis `CacheManager`, `ConcurrentMapCacheManager` hay một loại khác; mỗi provider có semantics khác.

### 7.4. Quan sát eviction chính xác

Caffeine `recordStats()` cung cấp hits/misses/loads/evictions cho các lookups/loader được instrument. `evictionCount` không nên bị diễn giải là **tất cả TTL expirations** hoặc số lần domain invalidation. Nếu cần phân biệt capacity/expiry/explicit removals, dùng provider removal listeners/application instrumentation và kiểm version semantics.

### 7.5. Capacity không thay freshness

`expireAfterWrite(Duration.ofSeconds(20))` giới hạn thời gian từ lúc **entry được ghi vào L1**. Nếu L1 nạp một snapshot Redis đã 19 giây tuổi và source deadline còn 1 giây, L1 20 giây là quá dài nếu không guard:

~~~text
sourceReadAt = T0
freshUntil   = T0 + 20s
Redis L2 hit at T0 + 19s
Caffeine L1 put at T0 + 19s
~~~

Serve path phải kiểm **absolute `freshUntil`**; có thể dùng per-entry expiration nhưng luôn validate value/authorization và revision policy. Không tăng L1 TTL bằng cách kéo dài sự thật của nguồn.

## 8. Caffeine `maximumWeight`, value size gate và mutable object

Khi kích thước mỗi entry khác nhau nhiều, `maximumWeight` cùng `weigher` có thể diễn đạt capacity gần sát thực tế hơn so với đếm keys.

### 8.1. Cache có trọng số cho QueryPage

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

record QueryPageKey(String canonicalQueryHash) {}
record QueryPageValue(String json, int encodedBytes) {
    static QueryPageValue fromJson(String json) {
        int size = json.getBytes(StandardCharsets.UTF_8).length;
        return new QueryPageValue(json, size);
    }
}

final class QueryPageLocalCache {
    static final int MAX_ENTRY_BYTES = 128 * 1024;
    private final Cache<QueryPageKey, QueryPageValue> cache =
        Caffeine.newBuilder()
            .maximumWeight(64L * 1024 * 1024)
            .weigher((QueryPageKey k, QueryPageValue v) ->
                Math.max(1, v.encodedBytes()))
            .expireAfterWrite(Duration.ofSeconds(15))
            .recordStats()
            .build();

    void putIfEligible(QueryPageKey key, QueryPageValue value) {
        if (value.encodedBytes() <= MAX_ENTRY_BYTES) {
            cache.put(key, value);
        }
    }
}
~~~

`maximumWeight(64 MiB)` ở đây là **ước lượng tổng serialized JSON bytes** của values, không đo retained JVM memory chính xác. `String`/object headers/keys/metadata/allocator vẫn chiếm thêm RAM. `MAX_ENTRY_BYTES` còn chặn một result quá lớn trước khi cache nhận.

**Không cấu hình `maximumSize` và `maximumWeight` cùng lúc trong cùng builder**: đó là hai cách đặt maximum capacity mang semantics khác nhau. Chọn một mô hình và test ranh giới của nó.

### 8.2. Weigher không cập nhật tự động sau mutation

Caffeine tính weight khi entry được tạo/cập nhật theo cache operation, **không liên tục đo object size khi ai đó sửa object bên trong**. Nếu lưu một mutable List rồi append 100.000 IDs vào List đang được cache, weight ban đầu không phản ánh kích thước mới.

~~~java
// BAD nếu cache đang giữ cùng List mutable:
List<String> ids = cache.getIfPresent(key);
ids.addAll(moreIds); // bộ nhớ tăng mà cache không cân lại weight
~~~

Nên dùng immutable DTO, `List.copyOf`, defensive copy hoặc serialized immutable value. Với `QueryPageValue` minh họa ở trên, `String` là immutable; nếu chuyển sang `byte[]`, phải clone/không để caller mutate bytes.

### 8.3. Không dùng weight bằng 0 cho dữ liệu chiếm RAM

Một weigher trả 0 cho hàng nghìn entries có thể khiến policy “64 MiB” không phản ánh thực tế. Dùng weight dương, tính overhead ước lượng hoặc một bucket theo size; nếu có large value vượt kiểu `int`, kiểm overflow, giới hạn per-entry trước, không ép cast làm weight âm hoặc rất nhỏ.

### 8.4. Size gate có nghĩa nghiệp vụ

Một cached search response 20.000 products không nên được giữ như một blob chỉ để có hit một lần. Giới hạn `pageSize`, số IDs tối đa, số bytes response và nếu cần tách **query result ID list** khỏi **entity cache**; dù tách, cả hai regions vẫn cần limits và source protection.

### 8.5. Test eviction không nên khẳng định nạn nhân cố định

Caffeine admission/eviction có heuristic; trong test, assert **capacity không tăng vô hạn và hot workload ổn định**, không phụ thuộc chính xác key nào bị evict nếu không có contract đó. Có thể dùng fake ticker để test expiration, synthetic value sizes để test gate và heap profiling cho footprint.

## 9. Spring Cache: tránh “đã annotate là đã được giới hạn”

Một lỗi thực tế là test cache hoạt động với `@Cacheable`, nhìn thấy hit, nhưng không xác nhận provider và policy đang chạy ở production. Một số cache manager dựa trên map in-memory mặc định không có size eviction.

### 9.1. CaffeineCacheManager giới hạn một region

~~~java
import com.github.benmanes.caffeine.cache.Caffeine;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import java.time.Duration;

@Configuration
@EnableCaching
class BoundedProductCacheConfiguration {
    @Bean("productCardCacheManager")
    CaffeineCacheManager productCardCacheManager() {
        CaffeineCacheManager m =
            new CaffeineCacheManager("productCard");
        m.setCaffeine(
            Caffeine.newBuilder()
                .maximumSize(40_000)
                .expireAfterWrite(Duration.ofSeconds(15))
                .recordStats()
        );
        return m;
    }
}
~~~

Đây là một **Spring-managed Caffeine L1-only cache**. Nếu ứng dụng có Redis L2, cần explicit two-tier orchestration hoặc composite `Cache` có policy rõ. Thêm bean Redis `CacheManager` thứ hai **không tự tạo** đường `L1 → L2 → source`. Nếu có nhiều bean cùng type, luôn chọn đúng `cacheManager` trên method và test runtime configuration.

### 9.2. @Cacheable với key đã được chuẩn hóa

~~~java
@Cacheable(
    cacheManager = "productCardCacheManager",
    cacheNames = "productCard",
    key = "@cacheKeys.productCard(#scope, #productId)"
)
public PublicProductCard getCard(
    TrustedScope scope, String productId
) {
    return source.readPublicCard(scope, productId);
}
~~~

`TrustedScope`, `cacheKeys` và `source` là abstractions của ứng dụng. Tenant/scope phải xác minh từ authentication và authorization path; không lấy raw tenant header. `@Cacheable` có thể **bỏ qua method body trên hit**, nên authorization chỉ đặt trong method có thể không được thực thi cho mọi request. Với private or permission-sensitive output, thiết kế guard trước cache, hoặc bypass shared cache theo policy.

### 9.3. Hai regions cần hai chính sách khác nhau

~~~text
productCard:
    maximumSize 40.000
    expireAfterWrite 15s

queryPage:
    maximumWeight 64 MiB (approx)
    per-entry max 128 KiB
    no-cache for deep pages / one-off queries
    expireAfterWrite 10s
~~~

Không áp một builder size `maximumSize=40_000` cho cả hai rồi giả định capacity đã được bảo vệ: QueryPage có size distribution khác. Có thể dùng các `CaffeineCacheManager` beans khác nhau, hoặc đăng ký cache native riêng cho từng region trong manager nếu API/provider version hỗ trợ; kiểm thực bằng integration tests.

### 9.4. @Cacheable(sync=true) không giải quyết mọi burst

Spring `@Cacheable(sync=true)` hỗ trợ đồng bộ hóa load tùy cache provider và method constraints; nó **không tự tạo distributed single-flight xuyên tám JVMs**, không tự giảm số unique keys và không đặt total memory bound. Với caching nhiều tầng, source loader và Redis errors phải có budgets riêng.

### 9.5. Self-invocation có thể khiến quan sát sai

Trong Spring proxy mode, call `this.getCard(...)` từ cùng bean có thể không đi qua caching interceptor. Khi thấy cache hit thấp, kiểm actual method invocation, `CacheManager`, cache names và SpEL keys. **Không sửa bằng tăng dung lượng** nếu thực chất cache annotation không được kích hoạt.

## 10. Redis L2: `maxmemory` và lựa chọn eviction policy

Redis đặt ranh giới ở cấp **server/instance** (trong Cluster cần xem từng node/shard), không tự biết budget của từng Spring cache region hoặc tenant. Một policy cho instance cache thuần túy khác với Redis instance đồng thời chứa sessions, queues hoặc dữ liệu cần bảo toàn.

### 10.1. Cấu hình Redis ví dụ cho cache-only deployment

~~~conf
# Chỉ là ví dụ về policy, cần tính theo memory thực và failover headroom.
maxmemory 4gb
maxmemory-policy allkeys-lfu
~~~

`allkeys-lfu` cho phép Redis chọn victims từ tất cả eligible keys dựa trên **ước lượng tần suất**; không phải LFU exact global ranking. Với cache thuần, có thể cân nhắc `allkeys-lru`, `allkeys-lfu` hoặc policy khác theo workload. Redis có cơ chế lấy mẫu, overhead và implementation details tùy version; phải load test.

**Không tự đổi `maxmemory-policy` trên Redis shared instance** nếu nó còn giữ sessions/locks/streams/queues hoặc state có semantics không được phép evict. Với cache thuần, mất entry có thể làm source reload; với state quan trọng, eviction có thể là mất tính đúng đắn nghiệp vụ.

### 10.2. Ý nghĩa các policy phổ biến

| Policy | Hành vi khái quát | Rủi ro cần hiểu |
| --- | --- | --- |
| `noeviction` | Không tự evict để tạo chỗ khi vượt `maxmemory`; write cần thêm memory có thể lỗi | Cần xử lý SET errors và source pressure |
| `allkeys-lru` | Evict xấp xỉ keys ít được truy cập gần đây từ toàn keyspace | One-off keys vẫn có thể tạo churn |
| `allkeys-lfu` | Evict xấp xỉ keys ít được sử dụng thường xuyên | Bảo vệ hot set tùy workload/tuning |
| `allkeys-random` | Chọn victims gần ngẫu nhiên | Có thể loại hot keys |
| `volatile-lru` | Chỉ xem keys có expiration, ưu tiên recentness | Keys không TTL không phải victims |
| `volatile-lfu` | Chỉ xem keys có expiration, ưu tiên tần suất | Cần xác minh các key có TTL đúng |
| `volatile-ttl` | Ưu tiên keys có TTL còn lại ngắn | Không đánh giá reuse/source cost |
| `volatile-random` | Random trong expiring keys | Khó bảo vệ hot set |

“Volatile” ở đây nghĩa là keys có expiration metadata, **không phải** keys nào vừa thay đổi. Nếu không có đủ keys có TTL, policy `volatile-*` có thể không tìm được victims và write vẫn lỗi.

### 10.3. `maxmemory` không phải bảo đảm RSS không vượt ngưỡng

Redis `used_memory`, allocator used/resident, fragmentation ratio, client/output buffers, replication backlog và persistence buffers có cách tính khác nhau. Một số bộ nhớ liên quan replication/persistence không được tính vào eviction target; fork/snapshot/AOF rewrite có thể gây pressure ngoài giới hạn logic. Theo dõi **RSS/OS/container limit và headroom**, không chỉ `used_memory/maxmemory`.

### 10.4. Đo qua Redis INFO

Trong môi trường được cấp quyền:

~~~redis
INFO memory
INFO stats
INFO keyspace
INFO replication
INFO clients
~~~

Quan sát tối thiểu:

- `used_memory`, `used_memory_rss`, `maxmemory` và fragmentation.
- `evicted_keys` khác `expired_keys`.
- `keyspace_hits` và `keyspace_misses` là Redis server stats, **không phải per-application cache hit ratio**.
- `total_error_replies` hoặc client write errors, Redis GET/SET p95/p99.
- `connected_clients`/blocked clients, network bytes, role/replica lag.
- Key count theo region nếu có telemetry phù hợp, tránh quét không giới hạn.

Kiểm một key cụ thể trong lab:

~~~redis
MEMORY USAGE catalog:productCard:v4:TEST_KEY
TTL catalog:productCard:v4:TEST_KEY
~~~

`MEMORY USAGE` ước lượng memory usage Redis cho key, không thay profiling toàn instance hoặc footprint JVM. `TTL` có thể trả giá trị đặc biệt cho key không tồn tại hoặc không có expiration; không nhầm `-1` với “đã được giới hạn an toàn”.

### 10.5. Redis Cluster và replication

Mỗi primary/shard có memory pressure riêng; một shard nóng có thể evict/write-error trước khi các shard khác đầy. Replication nhân dataset qua replicas; failover có thể làm cached state lùi source revision với replication bất đồng bộ. Dashboard cần **per-shard** memory, evictions, ops, client errors và replica lag; fleet average dễ che shard xấu.

### 10.6. Khi cache SET lỗi

~~~text
GET cache:
  HIT valid -> serve.
  MISS -> bounded source load.
  ERROR -> follow cache-unavailable policy.

Source succeeds:
  return value according to business contract.
  try best-effort cache SET with size/TTL limits.
  SET error -> emit metric, no infinite retry.
~~~

Nếu cache write thất bại, source result hợp lệ thường **không nên bị biến thành lỗi nghiệp vụ** chỉ vì không cache được; ngoại lệ là hệ có explicit semantics bắt buộc write cache, cần design riêng. Nhưng liên tiếp write failure khiến cache không warm, source load có thể tăng kéo dài; cần alert và giảm áp lực nguồn.

## 11. Redis shared capacity không đồng nghĩa quota theo tenant hoặc region

Một `maxmemory=4gb` ràng buộc Redis ở mức instance nhưng không bảo vệ tenant A khỏi tenant B tạo hàng triệu one-off queries. Một tenant có thể chiếm RAM hoặc đẩy hot keys của các tenants khác khỏi cache: **noisy neighbor**.

### 11.1. Phân biệt ba loại giới hạn

| Cấp | Ví dụ | Bảo vệ |
| --- | --- | --- |
| **Global physical bound** | Redis `maxmemory`, pod memory limit | Chặn tăng memory không kiểm soát |
| **Per-region capacity** | ProductCard 200 MiB, QueryPage 300 MiB target | Một region không chiếm hết capacity |
| **Per-tenant budget** | Tenant class nhỏ tối đa vài nghìn hot query variants | Công bằng giữa tenants, hạn chế abuse |

Redis mặc định không có “max keys cho namespace queryPage = 20.000” chỉ bằng key prefix. Muốn quotas cần **kiến trúc bổ sung**: tách instance/pool, scoped admission hoặc metadata accounting.

### 11.2. Đừng dùng counter đơn lẻ như quota chính xác

Một cách naive:

~~~text
INCR tenant:A:cache_count
SET tenant:A:queryKey ...
~~~

Counter có thể **lệch** khi TTL expire, Redis evict, SET fail, retries, duplicate keys hoặc process crash. Hai lệnh nằm cùng transaction vẫn không có nghĩa counter tự decrement khi mọi expire/eviction xảy ra.

Một **hard quota thật** cần accounting và admission/eviction **nguyên tử trong cùng authority**, hoặc tách tài nguyên theo tenant/resource pool. Redis Cluster cross-slot keys và failover bất đồng bộ làm bài toán phức tạp hơn; đừng gọi một Lua script trên hai slots là lời giải phổ quát.

### 11.3. Cách quản lý multi-tenant thực dụng

- **Cấp service/namespace:** đo memory/traffic và cô lập workload quan trọng.
- **Cấp tenant:** giới hạn query complexity, page size, request rate và số biến thể được cache trong một window, ưu tiên bounded admission.
- **Cấp region:** ProductCard/QueryPage/NegativeResult có budgets riêng.
- **Cấp value:** tối đa payload bytes và absolute freshness.
- **Cấp source:** bulkhead/deadline/retry budget để khi quota làm miss, DB vẫn an toàn.

Nếu cần bảo đảm tài nguyên cứng cho khách hàng lớn, tách Redis instance/pool hoặc dùng hệ có quotas được thiết kế rõ có thể đáng tin hơn cố đếm tất cả keys bằng counter.

### 11.4. Schema/key version nhân footprint

Trong rolling deployment, `productCard:v3` và `productCard:v4` có thể cùng tồn tại cho rollback. Nếu không tính **coexistence footprint**, Redis eviction tăng, v4 warm-up làm v3 keys mất, rồi rollback gây cold-stampede. Theo dõi bytes/keys theo schema, thời hạn cleanup và hidden legacy readers; không `FLUSHALL` để “giảm bộ nhớ” khi đang cần rollback.

### 11.5. Quota cũng phải xét size và value

Không nên dùng “mỗi tenant đúng 100 keys” bất kể traffic/giá trị: 100 ProductCards nhỏ khác 100 QueryPages lớn. Tài nguyên cần cân nhắc **bytes × lifetime, access rate, source cost và business tier**, không chỉ một con số key count.

## 12. Cache admission: không phải mọi miss đều đáng lưu

**Admission** quyết định một kết quả source load có nên được giữ trong cache không. Nếu chỉ eviction sau ghi, cache vẫn phải trả chi phí serialization, Redis SET và có thể đẩy hot keys đi.

### 12.1. Một admission policy dễ hiểu

~~~text
Cache if:
    representation safe for its scope
    AND source result has a valid freshness deadline
    AND serialized bytes <= per-entry limit
    AND query passes bounded complexity policy
    AND page/cursor depth within configured hot range
    AND region/tenant within allowed admission budget
Else:
    return correct source result WITHOUT cache put
~~~

Không phải mọi điều kiện đều phải check với Redis key count real-time. Một policy “chỉ cache page 1–3, filter count ≤ 5, payload ≤ 128 KiB” có thể dễ verify hơn một distributed counter/lock đếm chính xác từng variant.

### 12.2. Đừng để admission ảnh hưởng correctness

**Không cache** nghĩa là **vẫn phục vụ kết quả đúng từ source** trong deadline/budget, không phải từ chối nghiệp vụ hợp lệ. Nếu query quá phức tạp vượt **API input limits**, trả validation error hợp lý ở request boundary; nếu chỉ không đáng cache, bypass cache. Không thay thế bằng một cached query rộng hơn thiếu filter.

### 12.3. Admission dựa trên reuse

Với workload nhiều one-off queries, có thể “cache từ lần truy cập thứ hai” hoặc dùng approximate frequency filter. Nhưng:

- Một actor có thể tạo request lặp để thao túng frequency; rate limiting vẫn cần.
- Query fingerprint phải canonical và đúng scope.
- Frequency metadata cũng cần memory/TTL bound.
- Một query ít reuse nhưng rất đắt có thể xứng đáng cache theo budget riêng.

Caffeine đã có admission heuristic nội bộ, nhưng **application admission** vẫn cần để chặn huge values, deep pages, private responses và combinatorial keys trước `put`.

### 12.4. Bypass caching route là lựa chọn hợp lệ

Một API báo cáo ad-hoc với filters tùy ý, rất ít requests trùng nhau, có thể không nhận lợi ích từ cache. Dùng parameterized query/index optimization và source protection thay vì lưu mọi report vào Redis. Đánh giá **hit value per byte** và **cost of miss** trước khi đầu tư caching.

### 12.5. TTL và admission kết hợp, không thay nhau

Một key deep page có thể có TTL 10 giây nhưng vẫn là write amplification nếu được yêu cầu một lần. Một key danh mục hot có TTL 5 phút nhưng business update được invalidate đúng có thể là entry rất đáng giữ. Chọn TTL từ **freshness contract** và admission từ **reuse/source cost/size/security**, sau đó kiểm capacity bằng eviction và quotas.

## 13. Caffeine L1 + Redis L2: giới hạn độc lập, lỗi truyền tầng

Trong hệ hai tầng, một key miss ở L1 thường tra Redis L2; một L2 miss mới tải source. Không thể đặt giới hạn chỉ ở L1 rồi kết luận Redis an toàn, hoặc ngược lại.

~~~mermaid
flowchart LR
    U["API request"] --> L1{"Caffeine L1: bounded"}
    L1 -->|Valid HIT| OK["Serve response"]
    L1 -->|MISS/expired| L2{"Redis L2: bounded"}
    L2 -->|Valid HIT| REFILL["Conditional L1 admission"]
    REFILL --> OK
    L2 -->|MISS| DB["Bounded source loader"]
    L2 -->|UNAVAILABLE| POLICY["Safe fallback/error policy"]
    DB --> ADMIT["Per-entry/region admission"]
    ADMIT --> L1
    ADMIT --> L2
    POLICY --> DB
    POLICY --> OK
~~~

Các mũi tên `POLICY → DB` và `POLICY → OK` là **các lựa chọn theo endpoint contract**, không có nghĩa Redis error luôn được phép trả stale hoặc query DB vô hạn.

### 13.1. Hai hit ratio có mẫu số khác nhau

Giả sử mỗi eligible request cần đúng một lookup:

- `R` = 1.000 requests/s.
- `H1` = 80% L1 valid hit trên toàn bộ L1 lookups.
- `H2` = 90% Redis L2 valid hit **chỉ trên L1 misses**.

Khi không có Redis/source errors và mỗi L2 miss tạo một source load:

\[
Q_{\mathrm{source}}\approx
R(1-H1)(1-H2)
=1.000(0,2)(0,1)=20\text{ loads/s}
\]

Nếu L1 quá nhỏ, `H1` còn 40% trong khi Redis vẫn 90%, source load thành `1.000×0,6×0,1=60/s`. Capacity L1 sai có thể **nhân ba** source load dù Redis khỏe.

Nếu Redis L2 cũng eviction nhiều khiến `H2` còn 50%, nguồn dự kiến `1.000×0,6×0,5=300/s`. Đó là lý do phải xem cả hai tầng và DB.

**Giới hạn mô hình:** batch keys, retries, single-flight, bypass rules, request fanout, loader errors có thể làm DB queries khác số logical source loads; đo actual attempts/SQL QPS để xác nhận.

### 13.2. Mỗi tầng có admission khác nhau

| Value | Caffeine L1 | Redis L2 | Lý do |
| --- | --- | --- | --- |
| ProductCard 2 KiB, hot | Có | Có | Reuse cao |
| QueryPage 200 KiB, ít reuse | Không | Có điều kiện | Tránh JVM pressure; Redis vẫn cần gate |
| QueryPage 2 MiB | Không | Không hoặc storage khác | Value quá lớn |
| Private user entitlement | Bypass hoặc per-scope guarded | Không shared-cache tùy policy | Bảo mật/quyền thu hồi |
| Negative result từ nguồn xác nhận | Có điều kiện, TTL ngắn | Có điều kiện, TTL ngắn | Hạn chế enumeration/cardinality |
| Error/timeout result | Không | Không | Không biến unavailable thành NotFound |

Vắng mặt ở L1 nhưng có ở L2 là **policy hợp lệ**. Đừng ép ghi mọi Redis HIT vào Caffeine; nếu value quá lớn, có thể serve trực tiếp mà không giữ trong heap.

### 13.3. L1 TTL không reset tuổi nguồn

ProductCard từ Redis đã 18 giây tuổi, `freshUntil` còn 2 giây. L1 `expireAfterWrite=15s` không được làm dữ liệu fresh thêm 13 giây. Value metadata cần `sourceReadAt`, `freshUntil`, source revision và scope; serve path kiểm absolute deadline. Capacity và freshness là hai bảo đảm riêng.

### 13.4. Redis DEL không dọn Caffeine của tám pods

`DEL` L2 chỉ ảnh hưởng Redis key. L1 instances vẫn tồn tại đến expiration/invalidation; cần targeted evict/broadcast/restart có kiểm soát và recovery khi pod bỏ lỡ event. Pub/Sub không lưu messages cho subscribers offline; consumer group chung cũng không tự broadcast một event tới tất cả pods.

### 13.5. Khi Caffeine hoặc Redis quá nhỏ

Giảm quá nhiều L1 capacity → tăng Redis GET QPS/network. Giảm Redis capacity → tăng DB source load và failover risk. Không tăng tất cả limits mù quáng; đo **memory saved vs source load and user SLO**.

## 14. Query cache và negative cache: hai nguồn bùng nổ khóa điển hình

Entity-by-ID cache thường có logical key rõ và reuse có thể đo; query/negative cache dễ sinh keys tùy ý vì input space gần vô hạn.

### 14.1. Query page nên lưu gì?

~~~text
GET /products?category=ssd&minPrice=500000&sort=price&page=1
~~~

Có hai hướng:

1. Cache **ordered product IDs** cùng query result revision/cursor/totalCount cần thiết; resolve entities từ ProductCard cache.
2. Cache **full rendered page** nếu representation và invalidation dependency đã được định nghĩa.

Hướng 1 giảm bytes của page cache nhưng có thể tạo nhiều entity lookups và phải giữ đúng membership/order; hướng 2 đọc tiện nhưng nặng hơn và dễ stale. **Cả hai đều cần giới hạn** page size, số keys, bytes và source age.

### 14.2. Không cache deep pagination nếu gần như không được đọc lại

~~~text
cacheable:
    page in 1..3
    pageSize <= 50
    filterCount <= 5
    allowed sort modes
    valueBytes <= 128 KiB

not cacheable:
    deep page/cursor or ad-hoc query with low predicted reuse
~~~

“Not cacheable” vẫn có thể là **request hợp lệ** được phục vụ từ nguồn theo deadline. Không trả trang 3 thay vì trang 200 vì cache budget; nếu API hạn chế độ sâu pagination, cần validation contract riêng.

### 14.3. Java admission policy minh họa

~~~java
record QuerySpec(
    int page, int pageSize, int filterCount,
    boolean privateProjection
) {}

final class QueryCacheAdmission {
    static final int MAX_PAGE = 3;
    static final int MAX_PAGE_SIZE = 50;
    static final int MAX_FILTERS = 5;
    static final int MAX_VALUE_BYTES = 128 * 1024;

    static boolean allow(QuerySpec q, int bytes, boolean fresh) {
        return !q.privateProjection()
            && fresh
            && q.page() >= 1 && q.page() <= MAX_PAGE
            && q.pageSize() >= 1 && q.pageSize() <= MAX_PAGE_SIZE
            && q.filterCount() >= 0 && q.filterCount() <= MAX_FILTERS
            && bytes > 0 && bytes <= MAX_VALUE_BYTES;
    }
}
~~~

Đây là **admission decision cho cache**, không phải toàn bộ API request validation hoặc bảo đảm source an toàn. Sau khi đã materialize result để đo bytes, app có thể đã tốn RAM rất lớn; vì thế cần **limit page size/query complexity trước source load**.

### 14.4. Negative cache dễ bị key enumeration

~~~text
GET /products/guess-000001 -> authoritative NOT_FOUND
GET /products/guess-000002 -> authoritative NOT_FOUND
...
GET /products/guess-999999 -> authoritative NOT_FOUND
~~~

Nếu cache mọi ID không tồn tại với TTL 24 giờ, một client có thể tạo hàng triệu negative keys. Entry nhỏ vẫn tốn key/metadata/TTL handling và có thể đẩy hot values khỏi cache. Dùng **short negative TTL**, rate limits, input validation, capacity bounds và selective admission. Không cache `UNAVAILABLE`/timeout thành `NOT_FOUND`.

### 14.5. Invalidation query và negative cache

Khi product mới được tạo hoặc trở nên visible, cached `NOT_FOUND`/empty query có thể sai. Khi price giảm, product trước đây **không nằm trong top-20** có thể lọt vào top-20; chỉ invalidate các IDs đã có trong page là không đủ. Cần domain dependency mapping/revision checks và TTL theo freshness budget, không trông chờ eviction tự sửa business data.

### 14.6. Vắng cache entry không có nghĩa nguồn không có data

Nếu QueryPage bị evict vì capacity, không được suy “query không có kết quả”. Redis MISS, Redis ERROR, source NOT_FOUND, query EMPTY và source UNAVAILABLE là các trạng thái khác nhau. Đây là lỗi dễ mắc khi negative caching nhằm giảm DB QPS.

## 15. Khi eviction tăng: chống dồn tải vào nguồn

Eviction đúng capacity policy vẫn có thể tạo **miss storms** nếu workload rất hot hoặc toàn bộ namespace chuyển phiên bản. Đặt giới hạn memory mà không có source protection mới giải được một nửa bài toán.

### 15.1. Hai failure loops

~~~text
Loop A — no capacity:
  unique keys -> heap/RSS grows -> GC/OOM -> pod restarts
  -> L1 cold -> DB spike

Loop B — too little capacity:
  evictions -> hot-key misses -> repeated source loads
  -> DB slows -> retries -> source overload
~~~

Phải tìm điểm cân bằng trong **cache-memory/source-cost/error-budget**. Không tăng TTL vượt hard freshness deadline để làm hit ratio đẹp.

### 15.2. Per-key single-flight chỉ là một lớp

Caffeine `LoadingCache.get(key)` hoặc `@Cacheable(sync=true)` có thể coalesce same-key loads tùy API/provider trong cùng JVM, **không tự đồng bộ xuyên tám pods**. Redis L2 cold vẫn có thể gây DB overload; cần **global source concurrency/rate budget** dù local single-flight hoạt động.

### 15.3. Bounded fallback

~~~text
On Redis HIT:
    validate schema/scope/source freshness, serve.

On Redis MISS:
    source loader only with concurrency permit/deadline.

On Redis UNAVAILABLE:
    mark error, do not count as clean miss.
    fallback only under endpoint policy/source budget.

On source overload:
    shed load / safe error or approved stale grace.
    never retry without budget.
~~~

Nếu endpoint đòi current source authorization/price, stale grace có thể bị cấm; không dùng performance fallback để biến security/correctness issue thành fast stale result.

### 15.4. TTL jitter bị ràng buộc bởi source deadline

50.000 keys cùng expire phút thứ 60 dễ tạo spike. Jitter giúp giảm synchronized expiration, nhưng random TTL không được vượt absolute `freshUntil`; tránh snapshot cũ được tái sử dụng quá hạn vì nạp vào L1 muộn.

### 15.5. Warm-up chọn lọc, không làm đầy bằng cold keys

Sau deploy/purge/version bump, warm **hot working set** trong bounded rate, không prewarm 100% catalog. Nếu 5.000 hot keys chiếm 80% traffic, prewarm 500.000 products có thể đẩy hot keys đi do capacity. Đo time-to-warm bằng API p99, hit theo region và source QPS hồi phục, không dựa vào số entries gần `maximumSize`.

### 15.6. Load shedding là bảo vệ availability, không bỏ qua correctness

Khi source concurrency vượt budget, có thể trả 503/safe error cho một số reads thay vì hàng nghìn SQL queries làm toàn bộ dịch vụ chết. Cần SLO/feature policy và retry-after/backoff hợp lý; đừng âm thầm trả `200 OK` với cached data sai scope hoặc source age.

## 16. Quan sát capacity: đừng chỉ vẽ một con số “hit ratio”

Một cache có hit rate 98% vẫn có thể đang giữ 20 GiB value không cần thiết; một cache hit 40% có thể rất hữu ích khi mỗi hit tránh được query nặng. Dashboard capacity phải nối được **trạng thái cache, kích thước, key churn, nguồn và API impact**.

### 16.1. Metric contract theo region/tier

Những tên sau là **metric ứng dụng tự instrument** để minh họa; không phải tất cả xuất hiện sẵn khi bật Spring Boot Actuator:

~~~text
cache_access_total{region,tier,result}
cache_admission_total{region,tier,outcome,reason}
cache_eviction_total{region,tier,cause}
cache_expiration_total{region,tier}
cache_entry_count{region,tier}
cache_estimated_weight_bytes{region,tier}
cache_key_size_bytes_bucket{region,le}
cache_value_size_bytes_bucket{region,le}
cache_unique_key_estimate{region,window}
cache_loader_total{region,source,result}
cache_loader_duration_seconds_bucket{region,source,le}
cache_source_inflight{region,source}
cache_fallback_total{region,cause,result}
cache_freshness_violation_total{region}
cache_scope_mismatch_total{region}
~~~

Các `*_bucket` chỉ có khi metrics là **histograms** có buckets được exporter tạo. `cache_unique_key_estimate` phải do ứng dụng/telemetry tính từ phương pháp có giới hạn như sampled keys hoặc HyperLogLog; không được tự suy từ `cache_entry_count`. Label `window` nên là enum tĩnh như `5m`/`1h`, không là timestamp động.

### 16.2. Labels có giới hạn

Cho phép:

~~~text
region = product_card | query_page | negative_lookup
tier = l1 | l2
outcome = admitted | rejected
reason = too_large | deep_page | private | no_reuse | quota
result = hit | miss | error | rejected_stale
~~~

**Không** đưa raw product ID, user ID, tenant ID, full URL query, cache key, stack trace hay JSON value làm Prometheus label. Một metric label chứa raw keys có thể tạo cardinality explosion **ngay cả ở hệ đo lường**. Dùng sampled secure traces/logs đã redact để điều tra một key cụ thể.

### 16.3. Tầng Caffeine

Caffeine `recordStats()` có hit/miss/eviction/load statistics. Với Micrometer có thể bind thống kê native cache (ví dụ qua `CaffeineCacheMetrics`), nhưng tên series thực tế phụ thuộc binder/version/naming convention; **xem exposition thật** trước khi tạo PromQL.

Metrics khác cần lấy từ app:

- `estimatedSize()`/local cache size theo region/pod.
- Weigher estimated weight (nếu có custom accounting); Caffeine không tự trả chính xác “retained heap bytes” từ JSON size.
- Admission rejects trước `cache.put`, gồm payload quá lớn/deep page.
- Query sizes và source load concurrency.
- JVM heap used/max, GC pause, process/container resident memory.

### 16.4. Tầng Redis

Redis `INFO stats`/`memory` và exporter tương ứng giúp thấy:

~~~text
used_memory / maxmemory
used_memory_rss / container memory limit
evicted_keys rate
expired_keys rate
keyspace_hits / keyspace_misses (server-wide)
SET errors, cache client timeouts
network in/out and replica lag
~~~

Nếu Redis chia sẻ cho nhiều apps, `keyspace_hits` không tách được ProductCard/QueryPage; **ứng dụng cần own per-region hit/miss metric**. Với Cluster, phải xem per-primary/shard, không chỉ trung bình.

### 16.5. API và source

Nối cùng thời gian:

- API request throughput, p95/p99/error rate và SLO burn.
- Loader invocations/s, source SQL QPS/p99, active connections/pool pending.
- Cache entry count, evictions/expired, admission rate, new-key churn.
- Heap/GC/OOM/restart, Redis capacity và write errors.
- Source freshness/tenant scope violations và invalidation lag.

Nếu Redis evictions tăng nhưng source load/p99 vẫn ổn và hot hit không bị ảnh hưởng, có thể chưa cần page; xem baseline/capacity forecast. Nếu evictions tăng **đồng thời** DB pool đầy và API errors tăng, đó là incident cần xử lý.

### 16.6. Đo size phân phối thay vì full-value logging

Histogram serialized value bytes với buckets phù hợp (512 B, 2 KiB, 8 KiB, 32 KiB, 128 KiB, ...) giúp phát hiện payload heavy tail. Không log response JSON hoặc key text chỉ để đo size. Đối với JVM retained heap, dùng Java heap profiler trong môi trường an toàn và aggregate diagnostics; không đồng nhất serialized bytes với actual object graph memory.

### 16.7. Metrics no-data là một trạng thái lỗi đo lường

Nếu Redis exporter hoặc `/actuator/prometheus` mất scrape, biểu đồ `evicted_keys=0` có thể là **không có dữ liệu**, không phải Redis khỏe. Theo dõi target `up`, sample freshness, dashboard no-data handling và alert đúng owner.

## 17. PromQL mẫu để nhìn được limit, churn và nguồn tải

Các truy vấn dưới giả định **đã instrument custom metrics đúng names/labels** và Prometheus exporter có series phù hợp. Với Redis exporter/Caffeine binder, hãy kiểm metric name thực trước khi copy. Không giả vờ các series tự xuất hiện từ annotation `@Cacheable`.

### 17.1. Tỷ lệ L1 valid hit theo region

~~~promql
sum by (region) (
  rate(cache_access_total{tier="l1",result="hit"}[5m])
)
/
sum by (region) (
  rate(cache_access_total{tier="l1"}[5m])
)
~~~

Mẫu số là **mọi L1 lookups**; nếu traffic thấp/không có samples, hiển thị N/A, không tự gán 100% hit.

### 17.2. L2 conditional hit theo region

~~~promql
sum by (region) (
  rate(cache_access_total{tier="l2",result="hit"}[5m])
)
/
sum by (region) (
  rate(cache_access_total{tier="l2"}[5m])
)
~~~

L2 chỉ nhận các lookups thực sự đến Redis, thường là L1 misses; đặt số **L2 requests/s** bên cạnh để không đọc nhầm tỷ lệ biến động do sample nhỏ.

### 17.3. Admission rejected do payload quá lớn

~~~promql
sum by (region) (
  rate(cache_admission_total{
    tier="l1",outcome="rejected",reason="too_large"
  }[5m])
)
~~~

Nếu số này tăng sau API thêm một trường media lớn, đó có thể là tín hiệu **value shape thay đổi**, không chỉ keyspace cardinality. Kiểm response/serialization and per-entry gate.

### 17.4. Entry count và unique-key churn

~~~promql
sum by (region) (
  cache_entry_count{tier="l1"}
)
~~~

Hiển thị thêm `cache_unique_key_estimate` theo same region/window, nhưng **không cộng tùy tiện** các HLL estimates từ nhiều pods vì keys có thể trùng; muốn estimate union across fleet phải dùng thuật toán merge có tính chất phù hợp hoặc trung tâm telemetry. `cache_entry_count` chỉ là current gauge; `cache_unique_key_estimate` là distinct keys trong một window, hai đại lượng không tương đương.

### 17.5. Eviction rate và source load

~~~promql
sum by (region,tier) (
  rate(cache_eviction_total[5m])
)
~~~

~~~promql
sum by (region) (
  rate(cache_loader_total[5m])
)
~~~

Nếu hai đường đồng loạt tăng khi `RPS` không đổi, kiểm capacity pressure và key churn. Một lần source load có thể chạy nhiều SQL statements hoặc batch; cần actual DB QPS. Không cộng Redis server evictions với application evictions như thể cùng đơn vị/coverage.

### 17.6. Redis memory/eviction

Với Redis exporter, series names **phụ thuộc version**, ví dụ nếu exporter phát `redis_memory_used_bytes` và `redis_memory_max_bytes`:

~~~promql
redis_memory_used_bytes
/
redis_memory_max_bytes
~~~

Đây chỉ là tỷ lệ trên memory được Redis báo; muốn capacity alert phải kèm RSS/container limit/replica buffers và headroom. Nếu `maxmemory=0` (không đặt giới hạn ở một số setup), **không chia cho zero**; panel phải báo “unbounded configuration” để operator xử lý.

### 17.7. Histogram p99 của source loader

~~~promql
histogram_quantile(
  0.99,
  sum by (le,region) (
    rate(cache_loader_duration_seconds_bucket[5m])
  )
)
~~~

Chỉ chạy khi histogram buckets thực sự có, và đừng tính fleet p99 bằng trung bình p99 per-pod. Trong cùng dashboard nên có API p99, source QPS, Redis memory và Caffeine heap/GC; không lấy một biểu đồ làm nguyên nhân duy nhất.

### 17.8. Đặt alert có ngữ cảnh

Một rule như “`cache_entry_count > 10000`” có thể là false alarm nếu maximumSize thiết kế là 40.000. Một alert có giá trị cần dựa vào:

~~~text
Redis/pod memory approaching approved budget
AND eviction or cache write failures / source pressure increasing
AND sustained impact or forecast source risk

OR hard correctness/scope violation even with good hit ratio
~~~

Đặt thresholds theo **region/workload baseline**, traffic floor và SLO; đúng policy vẫn cần cảnh báo **zero-tolerance security/freshness** riêng.

## 18. Case study định lượng: cache không giới hạn làm quá tải bộ nhớ và nguồn

Một đội có Spring Boot + Caffeine L1 + Redis L2. Ban đầu traffic 1.000 eligible reads/s, khoảng 80% ProductCard hits ở L1 và 90% L2 hits trên L1 misses, database chỉ chịu khoảng 20 logical loads/s cho region này. Sau khi bổ sung filter giá tự do, endpoint query bắt đầu tạo nhiều **one-off QueryPage keys**.

### 18.1. Trạng thái trước thay đổi

| Thành phần | Trạng thái minh họa |
| --- | --- |
| ProductCard L1 | 30.000 hot entries, 80% hit |
| ProductCard L2 | 90% conditional hit |
| QueryPage | Chỉ các bộ lọc phổ biến, ~5.000 keys |
| API p99 | 95 ms |
| Source loads | ~20/s đối với ProductCard (mô hình một lookup/request) |
| Redis memory | Có headroom |
| Freshness/scope violations | 0 |

Đây là **bộ số giả lập**, không phải baseline chung cho mọi hệ.

### 18.2. Thay đổi khiến QueryPage bùng nổ

Giả sử 250 new unique query keys/s, mỗi value trung bình 4 KiB serialized, TTL 1 giờ, không giới hạn size hoặc admission. Sau 1 giờ trong mô hình không eviction:

\[
N=250\times3.600=900.000\text{ keys}
\]

\[
M_{\mathrm{payload}}
=900.000\times4\text{ KiB}
\approx3,43\text{ GiB}
\]

Ngay cả khi Redis chỉ có 4 GiB `maxmemory`, key overhead/allocator có thể khiến hệ chạm giới hạn trước khi đủ 900.000 entries. Nếu dùng `allkeys-lfu`, Redis sẽ evict để giữ giới hạn, nhưng QueryPage admission/write/network churn và source loads vẫn tồn tại; không phải lỗi đã biến mất.

### 18.3. Tác động lây sang ProductCard

Nếu QueryPage và ProductCard chia chung Redis eviction pool, large one-off keys có thể khiến hot ProductCard misses tăng. Trong một kịch bản giả định sau pressure:

~~~text
R  = 1.000 ProductCard lookups/s
H1 = 60% (L1 cũng pressure/churn)
H2 = 50% (Redis L2 evictions)
~~~

\[
Q_{\mathrm{source}}\approx
1.000(1-0,6)(1-0,5)
=200\text{ loads/s}
\]

So với 20/s ban đầu là **10 lần**. Con số chỉ là minh họa mối tương quan trong điều kiện clean misses, một key/request; source database thực có thể gặp batch/retry/N+1 làm tải khác hơn.

### 18.4. Ba cách “sửa” và tác dụng phụ

| Can thiệp | Hiệu quả dự kiến | Rủi ro nếu làm đơn độc |
| --- | --- | --- |
| Giảm query TTL từ 1h xuống 1m | Giảm live key count lý thuyết | Miss/DB query/write churn có thể vẫn cao |
| Tăng Redis `maxmemory` từ 4 lên 8 GiB | Trì hoãn eviction và tăng hot-set capacity | Tăng chi phí; không sửa low-reuse keys/unbounded growth |
| Thêm admission + max bytes + bounded regions | Loại one-off/deep/huge entries trước khi chiếm cache | Nếu policy quá gắt, source load tăng; cần đo/hot-set tuning |

Biện pháp thứ ba kết hợp **capacity limit**, source budget, query validation, size gates và eviction policy thường giải quyết **nguyên nhân** tốt hơn tăng memory vô hạn. Nhưng tuning cuối cùng cần actual workload và freshness SLO.

### 18.5. Một rollout cải tiến có thứ tự

1. **Contain:** cap per-entry/query-page size, giới hạn deep-page caching, rate-limit abusive query variations; không thay response semantics.
2. **Instrument:** new-key admission, reject causes, value size, memory, eviction, hit/miss by region, source QPS, p99.
3. **Bound:** Caffeine ProductCard `maximumSize`; QueryPage `maximumWeight`; Redis `maxmemory` theo workload cache-only hoặc partition service.
4. **Protect source:** per-key coalescing, bulkhead, deadlines, retry budgets, bounded warm-up.
5. **Compare:** chạy realistic hot/cold/query-tail workload và kiểm correctness; tăng traffic canary từ từ.
6. **Tune:** chọn limits dựa trên hit curve/bytes/SQL cost, giữ rollback window và memory headroom.

Không `FLUSHALL` khi gặp pressure nếu source đã gần capacity; làm vậy biến **partial eviction** thành **toàn bộ cache lạnh**.

## 19. Chống abuse: key-space explosion có thể là vấn đề bảo mật và chi phí

Một client không cần khai thác injection để tiêu tốn capacity: chỉ cần tạo nhiều requests hợp lệ nhưng mỗi request có key riêng. Đây là **cache pollution/resource exhaustion**, khác với cache poisoning (nội dung được chia sai scope). Hai lỗi có thể đồng thời xuất hiện nếu app “sửa cardinality” bằng cách bỏ bớt các chiều identity bắt buộc.

### 19.1. Vectors cần audit

- Search terms/filters có độ dài hoặc combinations không giới hạn.
- Arbitrary query parameters được đưa nguyên vào key dù không ảnh hưởng response.
- Pagination/cursor/timestamp có cardinality gần vô hạn.
- Negative cache cho một chuỗi IDs đoán ngẫu nhiên.
- User-specific variants trên shared Redis mà không có quota.
- Một tenant tạo reports/blobs cực lớn.
- Requests thay locale/currency/price tier làm nở space không có rate caps.

### 19.2. Validation ở boundary, không chỉ trong cache builder

~~~text
validate:
  max query string length
  allowed filter fields and count
  allowed sort values and pageSize
  max page/cursor traversal cost
  date/time range and precision
  tenant/role from trusted context
  request rate/complexity budget

canonicalize:
  only truly equivalent representations

admit:
  only values within cache size/TTL/region policy
~~~

Nếu input cực lớn và code phải xây một 20 MB JSON blob trước khi `putIfEligible` từ chối, memory safety vẫn bị ảnh hưởng. **Request, source result và serialization size limits cần nằm sớm trong đường xử lý**, không chỉ ở thao tác cache SET cuối cùng.

### 19.3. Không gộp các scope để “tiết kiệm keys”

Không bỏ tenant, authorization class, currency, locale hoặc price tier khỏi cache key nếu chúng ảnh hưởng output. Một entry shared sai scope có thể gây dữ liệu xuyên tenant hoặc sai giá, nghiêm trọng hơn memory pressure. Khi cardinality quá lớn vì private responses, lựa chọn có thể là **không shared-cache** chúng.

### 19.4. Quotas không thay authentication và ACL

Redis key prefix `tenant42:...` không ngăn một service có Redis WRITE credential ghi vào namespace tenant khác. Redis ACL/network isolation và trusted scope validation vẫn cần; quotas chỉ giải quyết **mức tiêu thụ**, không tự cung cấp integrity/confidentiality.

### 19.5. Observability cũng có thể tự OOM

Một counter `cache_hit_total{key="full_query_user_input"}` có thể tạo hàng triệu time series trong Prometheus/collector, làm chi phí RAM/disk/query tăng mạnh. Chỉ dùng low-cardinality labels theo region/tier/result, và **sampled/redacted diagnostic traces** khi cần một key cụ thể. Không log raw authorization tokens hoặc private query values.

### 19.6. Khi suspected abuse xảy ra

Phân biệt:

- **Natural high cardinality** do feature phát triển/traffic mix thay đổi.
- **Single client/tenant abuse** do query enumeration/replay.
- **Broken canonicalization** khiến cùng logical query thành nhiều keys.
- **Untrusted key dimension** như request ID/timestamp làm keys luôn mới.

Dựa vào rate/size/traffic class và safe aggregated fingerprints để xác minh; không tự kết luận có attacker khi chưa có bằng chứng. Các biện pháp giới hạn request complexity, quotas, admission và service isolation đều hữu ích cả khi không có hành vi cố ý.

## 20. Phương pháp benchmark capacity: thử đúng traffic distribution và failure mode

Một benchmark chỉ gọi lặp đi lặp lại 10 keys trên cache 100.000 entries sẽ cho hit rate gần 100% và không kiểm được lỗi unbounded cardinality. Cần đo **hot/cold distribution, value sizes, miss cost và peak memory** trong những điều kiện khác nhau.

### 20.1. Bốn workload tối thiểu

| Workload | Cách tạo | Tính chất muốn quan sát |
| --- | --- | --- |
| **Hot skewed/Zipf-like** | 80% requests vào 5% keys | Admission/eviction bảo vệ hot set |
| **Uniform distinct** | Requests phân tán trên lượng keys rất lớn | Capacity bounded; miss load có thể cao hợp lệ |
| **One-off query churn** | Mỗi request có query filter mới | Admission reject/cache pollution |
| **Mixed heavy-tail payload** | Đa số 1–4 KiB, số ít 100–500 KiB | `maximumWeight`/per-entry gate và heap/RSS |

Chọn seed/dataset tái lập, warm-up window và steady-state measurement window riêng; không dùng average p95 từ nhiều histogram/pods để tạo “fleet p95”.

### 20.2. Các trường hợp lỗi cần thêm

- Caffeine L1 restart/scale-out khi Redis L2 vẫn warm.
- Redis namespace mới/cold hoặc targeted purge trong test.
- Redis maxmemory eviction pressure, và `noeviction` write failures.
- Redis timeout/failover trong khi L1 hot rồi cold.
- PostgreSQL source response chậm, pool gần đầy, loader retries.
- Query parameter cardinality tăng sau feature flag rollout.
- Outbox invalidation gây broad cold-cache wave.
- Value size tăng sau thêm field hoặc schema version.

**Chỉ chạy fault injection trên môi trường được cấp quyền và có namespace/instance riêng**; không dùng production `FLUSHALL` hoặc tự giảm Redis maxmemory trên server chung.

### 20.3. Chỉ số so sánh trước/sau

~~~text
API:
  RPS, p95/p99, availability, latency SLO violations

Cache L1:
  eligible lookups/s, valid hit/miss, entry count,
  evictions, estimated weight, heap/GC

Cache L2:
  conditional hit/miss/error, Redis GET/SET p99,
  used_memory/RSS, evicted_keys, expired_keys, write errors

Cardinality/admission:
  new unique keys/window (bounded estimate),
  admitted vs rejected count, rejection reason,
  value-size distribution

Source:
  loader attempts/s, SQL QPS, pool pending,
  source latency, retries, single-flight waiters

Correctness:
  source age/freshUntil, invalidation lag,
  scope mismatch, negative cache accuracy
~~~

### 20.4. Thí nghiệm tìm budget thay vì đoán

Giữ một workload/skew đủ dài, lần lượt thử:

~~~text
L1 productCard max entries: 10k, 20k, 40k
L1 queryPage max weight:   16, 32, 64 MiB
Redis cache-only maxmemory: budget A, B, C
Admission: all, bounded pages, hot-query threshold
~~~

Với mỗi cấu hình, đo **hit-rate gain per extra MiB**, DB source reduction, API p99, Redis/heap headroom và correctness violations. Đừng tối ưu bằng đổi mọi biến cùng lúc; sẽ không biết cái gì làm khác đi.

### 20.5. Tiêu chí PASS phải bao gồm nguồn

Cache đạt mục tiêu khi:

1. Footprint nằm trong budget có headroom trong steady, cold và failover.
2. Không value lớn nào vượt per-entry gate vào L1/L2 ngoài policy.
3. Hot working set được bảo vệ trước query churn ở mức chấp nhận.
4. Source in-flight/DB QPS/p99 nằm trong safe budget khi miss/evict tăng.
5. API SLO không xấu hơn mức được owner duyệt.
6. Không có stale beyond freshness budget hoặc cross-tenant/scope mismatch.
7. Alert/panels đủ để chẩn đoán pressure và rollback nếu config mới xấu.

Chỉ nhìn `cache.estimatedSize() <= maximumSize` là kiểm **một** invariant, không phải chứng minh hệ thống có hiệu quả và an toàn.

## 21. Bộ kiểm thử regression: nhận diện lỗi không giới hạn khóa/dung lượng

### 21.1. Test A — Caffeine `maximumSize` không tăng vô hạn

~~~text
Given: a test Caffeine cache with maximumSize=100.
When: 10,000 distinct keys are put under controlled conditions.
Then: after maintenance/cleanUp, estimatedSize is bounded.
Also assert: cache remains usable, no unbounded retained growth.
~~~

Không cần assert chính xác entry nào bị loại vì admission/eviction là policy; cần test representative workload cho hit rate riêng.

### 21.2. Test B — Caffeine `maximumWeight` và oversized value

~~~text
Given: a weighted cache with 1 MiB estimated weight budget,
       per-entry gate rejects values above 128 KiB.
When: several 200 KiB values arrive.
Then: application does not put those values into cache.
When: many allowed values arrive.
Then: total policy weight stays bounded after maintenance.
~~~

Đo heap thực bằng profiler nếu muốn claim retained memory; `weigher` không tự tính overhead đúng.

### 21.3. Test C — Mutable object làm lệch weight

~~~text
Cache a mutable List of 10 IDs with weight based on its size.
Append 100,000 IDs outside cache.put.
Observe: retained memory grows without corresponding reweigh.
After fix: use immutable DTO/copy and rebuild on changes.
~~~

Trong regression suite, **không thực thi mutation nguy hiểm trên production**; dùng test fixture và assert immutable exposure. Đây là minh họa failure mode của shared mutable values.

### 21.4. Test D — TTL không đủ khi key arrival rate cao

~~~text
Generate a fixed rate of new distinct keys during TTL window.
Record unique keys/window and cache memory.
Assert: capacity/admission bounds remain effective
        even when new-key rate grows.
~~~

So với mô hình `N≈λT`, ghi sai khác vì eviction, load failures và maintenance.

### 21.5. Test E — Equivalent queries phải canonicalize cùng key

~~~text
category=ssd&brand=A&brand=B
brand=B&category=ssd&brand=A
~~~

Nếu semantics của brand filter là một set, assert cùng canonical key; nếu thứ tự có nghĩa thì **không** được ép tương đương.

### 21.6. Test F — Different currency/tenant không được chung key

~~~text
tenant42 / VND / retail / P123
tenant99 / VND / retail / P123
tenant42 / USD / retail / P123
tenant42 / VND / partner / P123
~~~

Assert cache identities khác khi business representations khác; test warm cache cross-tenant để ngăn data leak. Không đánh đổi correctness lấy ít keys hơn.

### 21.7. Test G — Deep pagination bypass cache nhưng vẫn trả đúng response

~~~text
GET page=1, pageSize=20 -> admitted if other guards pass.
GET page=400, pageSize=20 -> valid request but not admitted.
GET pageSize beyond API limit -> request validation error.
~~~

Phân biệt **API validation** với **cache admission**.

### 21.8. Test H — Negative key enumeration có quota/admission

~~~text
Send many distinct fake product IDs.
Source returns authoritative NotFound for test IDs.
Assert: bounded negative cache footprint, short TTL,
        no impact on hot productCard keys/source SLO.
~~~

Không suy timeout là NotFound và không lưu user-specific private absence vào public key.

### 21.9. Test I — Redis `allkeys-lfu` dưới memory pressure

~~~text
Use isolated test Redis with maxmemory set and LFU policy.
Warm hot ProductCard keys.
Insert many one-off QueryPage keys.
Assert: memory bounded according to Redis policy;
        observe evictions, hot-hit behavior, source QPS.
~~~

Không assert victim key chính xác vì eviction sampling/frequency behavior phụ thuộc implementation.

### 21.10. Test J — Redis `noeviction` SET failures

~~~text
Use isolated test Redis with maxmemory/noeviction.
Fill memory with test keys until write fails.
Assert: cache adapter counts write error, does not retry forever,
        valid source response remains correct when allowed,
        source concurrency/availability is protected.
~~~

### 21.11. Test K — Redis TTL expiration khác eviction

~~~text
Store test keys with short expiry and others with long TTL.
Exercise expiration and maxmemory pressure separately.
Assert: expired_keys vs evicted_keys trends are distinguishable,
        alert/runbook does not merge both causes.
~~~

### 21.12. Test L — L1 nhỏ nhưng L2 warm

~~~text
Reduce L1 capacity in one test cohort.
Redis L2 stays warm.
Expect: L1 misses increase, Redis GETs increase,
        source loads may stay relatively low if L2 hit high.
~~~

Không kết luận Redis cold chỉ từ Caffeine miss.

### 21.13. Test M — L1 và L2 cùng cold

~~~text
Start a new test cache namespace with no entries.
Load hot keys under bounded concurrency.
Assert: source loader attempts/DB pool within budget,
        coalescing and load shedding work,
        p99 recovers as hot set warms.
~~~

### 21.14. Test N — Redis outage không được tính là MISS

~~~text
Inject Redis timeout to a test client.
Assert: cache result=error or unavailable, NOT miss;
        fallback policy respects source budget,
        no unapproved stale data is served.
~~~

### 21.15. Test O — TTL reset từ L2 sang L1

~~~text
Source snapshot freshUntil=T0+20s.
At T0+19s populate L1 from L2, L1 TTL=15s.
At T0+21s request same key.
Assert: L1 cannot return snapshot as fresh after T0+20s.
~~~

### 21.16. Test P — Source update invalidation với bounded cache

~~~text
Product P999 enters a cached top-20 filtered/sorted page.
Assert: query membership/order updated under policy,
        even if old page did not contain P999.
~~~

### 21.17. Test Q — Multi-tenant noisy-neighbor

~~~text
Tenant A sends steady hot traffic.
Tenant B generates high-cardinality one-off query variants.
Assert: admission/quotas/isolation protect A within budget,
        Redis/heap remain bounded,
        source & API SLO do not collapse.
~~~

### 21.18. Test R — Observatory high-cardinality leak

~~~text
Generate 10,000 distinct product IDs and long query strings.
Assert: metric label series remain bounded by region/tier/result;
        no raw key, token, email, product ID in metrics.
        scrape gaps are not interpreted as zero errors.
~~~

### 21.19. Ví dụ JUnit 5: giới hạn entry count và admission

~~~java
import static org.junit.jupiter.api.Assertions.*;
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import org.junit.jupiter.api.Test;

class BoundedCacheContractTest {
    @Test
    void cappedEntryCountAfterMaintenance() {
        Cache<Integer, String> cache =
            Caffeine.newBuilder()
                .maximumSize(100)
                .recordStats()
                .build();

        for (int i = 0; i < 10_000; i++) {
            cache.put(i, "P" + i);
        }
        cache.cleanUp(); // ép maintenance trong test

        assertTrue(cache.estimatedSize() <= 100);
        assertTrue(cache.stats().evictionCount() > 0);
    }

    @Test
    void queryAdmissionRejectsHugeAndDeepPages() {
        QuerySpec valid = new QuerySpec(1, 20, 2, false);
        QuerySpec deep = new QuerySpec(400, 20, 2, false);
        QuerySpec privateQuery = new QuerySpec(1, 20, 2, true);

        assertTrue(QueryCacheAdmission.allow(valid, 2048, true));
        assertFalse(QueryCacheAdmission.allow(valid, 256_000, true));
        assertFalse(QueryCacheAdmission.allow(deep, 2048, true));
        assertFalse(QueryCacheAdmission.allow(privateQuery, 2048, true));
        assertFalse(QueryCacheAdmission.allow(valid, 2048, false));
    }
}
~~~

Đây là **unit test minh họa**, không chứng minh retained heap chỉ bằng `estimatedSize()` hoặc Redis footprint. `cleanUp()` giúp kiểm sau maintenance, không phải điều app phải gọi sau mỗi `put`. Kiểm Redis maxmemory/evictions, JDK heap, Spring CacheManager wiring và multi-pod source load bằng **integration/load tests cách ly**.

### 21.20. Ví dụ fake ticker cho expiration tách khỏi capacity

~~~java
import static org.junit.jupiter.api.Assertions.*;
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;
import org.junit.jupiter.api.Test;

class LocalExpirationTest {
    @Test
    void entryExpiresWithoutWaitingInRealTime() {
        AtomicLong tickNanos = new AtomicLong();
        Cache<String, String> cache = Caffeine.newBuilder()
            .maximumSize(10)
            .expireAfterWrite(Duration.ofSeconds(10))
            .ticker(tickNanos::get)
            .build();

        cache.put("P123", "value");
        assertEquals("value", cache.getIfPresent("P123"));

        tickNanos.set(TimeUnit.SECONDS.toNanos(11));
        assertNull(cache.getIfPresent("P123"));
    }
}
~~~

Test TTL ở provider chỉ kiểm local expiration; business `freshUntil` cần test riêng, nhất là trường hợp value đã già khi nạp từ Redis. Không dùng `Thread.sleep` dài trong test để đo chính xác ranh giới TTL.

## 22. Bài thực hành tổng hợp: cứu catalog khỏi unbounded query cache

### 22.1. Bối cảnh

Một dịch vụ catalog có:

- 8 Spring Boot pods, mỗi pod giới hạn container memory 2 GiB và JVM heap `-Xmx1536m`.
- ProductCard: median serialized 1 KiB, hot working set khoảng 30.000 keys.
- QueryPage: median serialized 4 KiB, p99 350 KiB, nhiều ad-hoc filters.
- Redis L2 cache-only với maxmemory planned 4 GiB và replica; PostgreSQL source budget khoảng 120 logical reads/s cho nhóm endpoint được chọn.
- 1.000 eligible entity reads/s, Caffeine/Redis baseline lần lượt 80% và 90% conditional hits.
- Negative lookup và query pages hiện được cache với TTL 1 giờ mà **không có admission hoặc max payload size**.
- Sau một feature rollout, unique query keys tăng 250/s, Redis evictions tăng, API p99 tăng từ 95 ms lên hơn 400 ms; nhiều pods bắt đầu chịu GC pressure.

Đây là **tình huống giả định để thực hành**, không phải chỉ dẫn thay config trực tiếp trên production. Dữ liệu thử nghiệm dùng tenant/product IDs giả, Redis namespace/instance riêng.

### Nhiệm vụ A — tìm các nguyên nhân capacity

Phân loại tối thiểu:

~~~text
1. Unbounded query permutations.
2. Huge page values.
3. Missing per-region and per-tenant budgets.
4. Negative-result key enumeration.
5. Cache value migration increases footprint.
6. Inadequate source protection during evictions.
7. Raw dynamic keys in observability labels.
~~~

Đánh dấu bằng bằng chứng thay vì đoán: query parser/key builder, cache admission logic, Redis `INFO`, heap/GC, source QPS, per-region hit và value-size histograms.

### Nhiệm vụ B — tính footprint và working set

Với `250 new keys/s`, TTL một giờ và 4 KiB payload trung bình, tính `N≈λT` và footprint khoảng 3,43 GiB **chưa overhead**. Sau đó ước lượng:

1. Nếu TTL là 10 phút, footprint danh nghĩa giảm bao nhiêu?
2. Nếu p99 value size 350 KiB, vì sao average payload không đủ để cap JVM memory?
3. Với 8 pods mỗi pod dùng L1 target 200 MiB, footprint across fleet tối đa theo target là bao nhiêu?
4. Nếu Redis có một replica, tổng dữ liệu vật lý trên các Redis nodes có thể tăng thế nào?
5. Redis memory pressure + noeviction gây hành vi gì với `SET`?

Không đề xuất capacity chỉ từ payload bytes; bổ sung memory overhead, fragmentation, replication và source budget.

### Nhiệm vụ C — thiết kế key và request validation

Với query:

~~~text
GET /products?
  category=ssd&
  brand=A&brand=B&
  sort=price&
  currency=VND&
  page=1&
  pageSize=20
~~~

Thiết kế canonical descriptor gồm **trusted tenant, locale, currency, allowed filters, sort, page/pageSize và schema version**. Test:

- Brand filter order không ảnh hưởng khi domain định nghĩa là set.
- Duplicate/conflicting query params bị xử lý nhất quán.
- Default/null/empty đều có semantic rõ.
- Currency và tenant khác không được chung key.
- Timestamp/request ID không ảnh hưởng output không vào key.
- Full query hash có giới hạn bytes và tránh log raw secrets.

### Nhiệm vụ D — đặt Caffeine budgets

Tạo hai regions:

~~~text
productCard:
    maximumSize 40,000
    expireAfterWrite <= business freshness
    recordStats

queryPage:
    maximumWeight 64 MiB (estimated serialized bytes)
    per-entry max 128 KiB
    expireAfterWrite <= business freshness
    recordStats
~~~

Giải thích vì sao QueryPage nên cân bằng theo weight, ProductCard theo count có thể đủ và **cả hai vẫn phải kiểm source freshness deadline**. Không đưa mutable List vào cache mà cho caller sửa trực tiếp.

### Nhiệm vụ E — đặt Redis budgets

Trên Redis cache-only **test instance**:

1. Chọn `maxmemory` có headroom cho replica/failover/allocator.
2. So `allkeys-lru` và `allkeys-lfu` dưới hot/one-off workloads.
3. Thử `noeviction` riêng để xem SET error handling.
4. Ghi `used_memory`, RSS, evicted/expired keys, Redis client GET/SET p99.
5. Đề xuất per-region/tenant isolation và cách quản trị quotas mà không giả Redis tự hỗ trợ namespace hard quota.

Không dùng `FLUSHALL` ở Redis production/shared để chạy thí nghiệm.

### Nhiệm vụ F — admission và negative cache

Dùng `QueryCacheAdmission`:

~~~text
cache page 1-3 only,
pageSize <= 50,
filterCount <= 5,
value <= 128 KiB,
source fresh and scope validated,
no private result.
~~~

Với negative results:

- Cache chỉ authoritative `NotFound` theo scope, TTL ngắn.
- Không cache source `Unavailable`, Redis timeout hay codec error.
- Bounded per-tenant admission/rate limit cho IDs đoán ngẫu nhiên.
- Product creation/visibility update invalidate negative cache và empty query results.

### Nhiệm vụ G — fault test và đo SLO

Chạy **hot skewed** rồi **one-off cardinality churn**. Trong staging:

~~~text
Capture baseline:
    API p99
    Caffeine/Redis hit by region
    memory/GC/evictions
    source QPS and pool pending

Inject:
    Redis pressure, L1 cold, Redis timeout, deep pages,
    oversized results, negative enumeration, schema vNext.

Verify:
    bounded footprints, expected admission rejects,
    source load within budget, correct business results.
~~~

Khi cold, phải xác nhận no uncontrolled stampede. Một test chỉ kiểm `estimatedSize<=maxSize` không đủ.

### Nhiệm vụ H — so ba phương án và quyết định

Lập bảng thử nghiệm:

| Phương án | Redis/Caffeine memory | Hot hit rate | Source QPS/p99 | Freshness/correctness |
| --- | --- | --- | --- | --- |
| Chỉ giảm TTL | Đo | Đo | Đo | Phải đạt |
| Chỉ tăng Redis memory | Đo | Đo | Đo | Phải đạt |
| Bounded size/weight + admission + source guard | Đo | Đo | Đo | Phải đạt |

Chọn phương án theo **SLO, memory cost và nguồn tải**, không tuyên bố một phương án tốt nhất trước khi có dữ liệu. Nếu query ít reuse, bypass cache có thể là lựa chọn hợp lý.

### Nhiệm vụ I — checklist đầu ra

Một submission đủ gồm:

~~~text
1. Cardinality/root-cause and query identity audit.
2. Current and projected footprint model (L1/L2/replicas).
3. Canonical key and API query validation contract.
4. Caffeine bounded size/weight and immutable value code.
5. Redis maxmemory/policy choices and shared-workload isolation.
6. Admission & negative cache rules with business scope.
7. 18 failure/capacity tests A-R and JUnit capacity examples.
8. Metrics/PromQL with key churn and source-protection panels.
9. Rollout/rollback, incident runbook and capacity owner.
10. Before/after evidence: hit, p99, DB QPS, memory, correctness.
~~~

**Kết quả mong đợi:** hệ không còn tăng RAM/keys không kiểm soát, hot working set được giữ trong budget, DB không quá tải khi miss/evict và không có response sai scope hoặc quá freshness deadline.

## 23. Runbook: khi key count, memory hoặc eviction tăng bất thường

Cache capacity incident thường có **ba câu hỏi cấp bách**: người dùng có bị ảnh hưởng không, nguồn dữ liệu có sắp quá tải không và có hành động nào giúp giảm pressure mà không làm cache đồng loạt lạnh?

### 23.1. Trong những phút đầu

**Bước 1 — xác định blast radius**

- API p95/p99, errors và availability có xấu đi không?
- Cụm nào, Redis shard nào, cache region nào, những pods nào bị memory pressure?
- Có dấu hiệu scope/freshness/authorization mismatch không? Nếu có, ưu tiên correctness containment.
- Có change vừa xảy ra: deployment, query features, key schema bump, bulk invalidation, new tenant/import, Redis failover?

**Bước 2 — chẩn đoán memory hay key churn**

~~~text
used_memory rises + key count rises:
    probably more entries / key cardinality / insufficient expiry.

used_memory rises + key count stable:
    inspect value size/overhead/fragmentation/client buffers.

evicted_keys rises + source QPS rises:
    investigate cache capacity and admission pressure.

expired_keys rises periodically:
    investigate synchronized TTL/expiration waves.

SET errors with noeviction:
    cache writes failing; source misses may persist.
~~~

Đây là **hướng đặt giả thuyết**, không phải chứng minh nguyên nhân. Redis `used_memory` và RSS khác nhau; Caffeine `estimatedSize` không đo actual retained heap.

**Bước 3 — xác nhận tầng nào đang miss**

- L1 miss cao, L2 hit vẫn tốt → ưu tiên local memory/GC/admission.
- L1/L2 miss cao và Redis evicted → shared memory/eviction.
- L2 ERROR cao → Redis unavailable, không phải “cold keys” hợp lệ.
- Source p99 cao nhưng cache hits ổn → xem query/serialization/GC/DB riêng.

**Bước 4 — bảo vệ nguồn**

Nếu source in-flight/pool pending đang chạm ngưỡng, bật bounded fallback, source concurrency limit, retry budget/load shedding theo policy. Không bắt mọi cache miss đồng thời chạy SQL. Với dữ liệu yêu cầu strong correctness, dùng safe error thay vì stale grace không được phép.

### 23.2. Khi Caffeine heap/GC tăng

1. Xem `-Xmx`, container limit, process RSS, GC pause và heap live set.
2. Tách cache region bằng size/weight/admission metrics.
3. Kiểm mutable values, oversized QueryPages, pending loaders và key strings.
4. Chọn giảm/adapt capacity, reject oversize values, hoặc bypass low-reuse caches.
5. Theo dõi Redis L2/DB source load **sau khi giảm L1 capacity**.
6. Nếu pod đang OOM restart loop, bảo vệ source trước khi rolling restart nhiều pods.

Không dùng `System.gc()` như giải pháp cache eviction: nếu values vẫn reachable từ cache, GC không giải phóng được; ép GC có thể tăng pause và latency.

### 23.3. Khi Redis gần `maxmemory` và evictions tăng

1. Kiểm policy: cache-only `allkeys-*` hay `noeviction`/`volatile-*`, workloads có được phép evict không?
2. Đối chiếu per-node/shard `used_memory`, RSS, `evicted_keys`, `expired_keys` và write errors.
3. Tìm region gây high-cardinality/huge value admissions bằng app metrics, không scan Redis toàn cụm vô hạn.
4. Nếu query pages ít reuse: tạm giảm admission/limit page sizes và rate-limit abusive variants.
5. Nếu cần tăng capacity, xem memory headroom cho replica/failover/OS/persistence trước.
6. Theo dõi source QPS, p99, Redis GET/SET latency và hit rate theo region sau thay đổi.

Đừng tăng `maxmemory` vượt RAM có thể cấp chỉ vì muốn giảm eviction; một server hết RAM vật lý có thể còn gây sự cố lớn hơn. Đừng chuyển từ `noeviction` sang `allkeys-lru` trên Redis chứa **state không được phép mất** mà chưa phân vùng workload.

### 23.4. Khi key count tăng do một feature mới

Hỏi:

- Có tham số raw timestamp/request ID/query string vô tình vào key không?
- Có canonicalization khác nhau giữa controllers/pods không?
- Các query filters có default/duplicate/order semantics không thống nhất?
- Key schema version cũ/mới có đang cùng tồn tại vì rollback?
- Cache có lưu trang sâu/negative result không đáng giữ không?
- Có tenant nào là noisy neighbor hoặc request rates khác thường không?

Triển khai **bounded admission** và fix key-builder ở một cohort test/canary, không xóa random keys mà không hiểu source/authorization contract. Nếu bug key làm hai representations khác nhau dùng chung key, đó là **correctness issue** chứ không đơn thuần memory issue.

### 23.5. Vì sao không `FLUSHALL` để “khởi động lại” cache?

`FLUSHALL` xóa toàn bộ keys trên Redis instance theo semantics lệnh; trong shared Redis nó có thể làm mất dữ liệu/working set của workloads khác, tạo **mass cold miss** và DB stampede. Thay vào đó:

- Sửa admission/key policy để **không tái sinh** cùng vấn đề.
- Giới hạn traffic và source concurrency.
- Dùng targeted invalidation hoặc versioned key namespace khi thực sự cần.
- Nếu phải delete một group, dùng bounded/rate-limited approach được duyệt và theo dõi DB/source.
- Để entries expire theo policy khi an toàn.

Ngay cả targeted purge cũng có thể tạo một spike nguồn; cần capacity check trước khi thực hiện.

### 23.6. Khi Redis recovered nhưng API vẫn chậm

Kiểm:

- Caffeine L1 vừa restart nên hot set vẫn lạnh.
- Redis keys đã bị evict/expired nên L2 miss kéo dài.
- Circuit breaker chưa đóng, cache adapter vẫn bypass Redis.
- Database buffer cache/connection pool vẫn quá tải.
- Schema version bump khiến old keys không còn hữu ích.
- Query cardinality vẫn đang tăng sau fix một phần.
- Cache write failures khiến hot set không warm lại.

Đừng đóng incident chỉ vì Redis `PING` trả `PONG`. Cần chứng minh API p99, source load, cache health và correctness đã hồi phục.

### 23.7. Runbook ghi nhận bằng chứng

~~~text
Incident ID / start time / owner:
Affected service and region:
API SLO and user impact:
Memory: heap/RSS, Redis used_memory/RSS/headroom:
Keys: entry count, unique-key estimate, churn:
Size: key/value size histogram, largest accepted/rejected:
Traffic: L1/L2 valid hit/miss/error, source loads/s:
Cause: expiration, eviction, deploy, schema, admission:
Actions: bounded source, admission change, capacity tune:
Verification: p99, DB pool, evictions, freshness, scope:
Rollback: how to restore previous policy safely:
~~~

Chỉ lưu safe aggregates/fixture IDs; không chụp raw keys/values có thông tin nhạy cảm vào incident dashboard công khai.

### 23.8. Điều kiện phục hồi

Một incident capacity có thể được đóng khi:

- API availability/latency SLO đã ổn định qua observation window phù hợp.
- Memory/RSS và eviction/admission nằm trong budget có headroom.
- Source loader concurrency/QPS/p99 không còn vượt capacity.
- Không có recurring hot-key miss wave hoặc restart loop.
- Correctness/freshness/scope checks vẫn đạt.
- Dashboard có đầy đủ metrics, không phải “no data”.
- Có root cause/action owner và regression test tránh tái diễn.

Một cache có memory thấp vì đã evict toàn bộ nhưng DB vẫn quá tải **chưa phải phục hồi**.

## 24. Checklist thiết kế, nhầm lẫn thường gặp và câu hỏi tự kiểm tra

### 24.1. Checklist trước khi bật cache một region mới

| Câu hỏi | Bằng chứng tối thiểu |
| --- | --- |
| **Giá trị mang lợi ích reuse?** | Hot/long-tail working set, hit-value vs source cost |
| **Key identity đúng?** | Canonicalization, tenant/scope/locale/currency/tier tests |
| **Key cardinality có thể tăng tới đâu?** | Bảng query dimension/pagination/cursor/tenant |
| **Có bounded entry count?** | `maximumSize` hoặc region-specific equivalent |
| **Có bounded estimated bytes?** | `maximumWeight`/memory budget và per-entry size gate |
| **Weigher có hợp lệ?** | Immutable values, no zero/negative/overflow weight |
| **TTL từ yêu cầu độ mới?** | Source freshness contract, không tùy tiện kéo dài |
| **Invalidation đúng?** | Domain events, query membership, negative cache changes |
| **Source load bounded khi miss?** | Single-flight, concurrency bulkhead, deadline/retry budget |
| **Redis maxmemory & policy hợp workload?** | Cache-only vs mixed-state, `INFO`/failover plan |
| **Per-tenant/region fairness?** | Admission/quota/isolation và noisy-neighbor test |
| **Keys/value sizes bị giới hạn từ sớm?** | Request validation, page/filter limits, response caps |
| **Cache không lưu error thành NotFound?** | Typed source result và fault test |
| **Hit rate có đúng mẫu số?** | L1 all lookups; L2 conditional L1 misses; volume |
| **Metrics cardinality được kiểm soát?** | Labels low-cardinality, safe tracing |
| **Redis/Caffeine/DB đo cùng timeline?** | Memory, eviction, hit, source QPS, API p99 |
| **Có đủ memory headroom?** | JVM heap/container, Redis RSS/replication/persistence |
| **Failure drills đã chạy?** | 18 regression tests và canary/load test |
| **Có rollback/runbook?** | Owner, capacity targets, safe containment/purge |

### 24.2. Những nhầm lẫn cần tránh

1. **“Có TTL thì không bao giờ hết memory.”** Sai: key arrival rate × TTL và value bytes có thể rất lớn.
2. **“Giới hạn 10.000 keys luôn đủ.”** Không nếu một key chứa multi-MB payload.
3. **“Giới hạn `maximumWeight` bằng chính xác 64 MiB heap.”** Không; weigher chỉ là ước lượng đã chọn.
4. **“Caffeine tự cân lại weight khi object mutable thay đổi.”** Không; phải giữ immutable values hoặc cập nhật qua cache operation phù hợp.
5. **“Đặt `-Xmx` là có eviction policy.”** Không; có thể dẫn tới OOM.
6. **“Redis `maxmemory` kiểm soát mọi RSS/OS memory tuyệt đối.”** Không; phải có headroom/replica/persistence model.
7. **“`noeviction` sẽ tự xóa entries cũ.”** Không; writes cần thêm memory có thể fail.
8. **“`volatile-lru` sẽ evict mọi key.”** Không; chủ yếu keys có expiration.
9. **“Redis `allkeys-lfu` bảo đảm giữ đúng top-K hot keys tuyệt đối.”** Không; là chính sách xấp xỉ, cần benchmark.
10. **“Một Redis maxmemory tự chia quota công bằng theo tenant.”** Không; shared eviction pool có noisy-neighbor.
11. **“Giảm số chiều trong key luôn làm cache hiệu quả hơn.”** Có thể gây cross-tenant/locale/currency contamination.
12. **“Hash key dài giải quyết key cardinality explosion.”** Không; hash giảm key bytes, không giảm distinct logical keys.
13. **“Mọi query result đều đáng cache vì source đắt.”** Không nếu reuse gần zero hoặc payload quá lớn.
14. **“Negative result luôn nhỏ nên không đáng giới hạn.”** Hàng triệu negative keys vẫn tốn memory/metadata và có thể bị enumeration.
15. **“L1 cache cap đồng nghĩa Redis L2 cap.”** Không; hai tiers phải có bounds riêng.
16. **“Redis DEL dọn Caffeine trong mọi pods.”** Không; local caches có invalidation/TTL riêng.
17. **“Hit ratio cao nghĩa dữ liệu đúng.”** Không; scope/freshness/permission có thể sai.
18. **“Eviction tăng thì tăng memory ngay.”** Chưa chắc; có thể admission/key canonicalization sai.
19. **“Evicted và expired keys là cùng một nguyên nhân.”** Không; capacity và TTL khác.
20. **“Cache không còn đầy sau FLUSHALL nghĩa đã fix.”** Có thể vừa làm DB cold/stampede.
21. **“Redis server hit ratio là ProductCard app hit ratio.”** Không; cần app metrics per-region.
22. **“Metrics label chứa raw cache key giúp điều tra an toàn.”** High cardinality và PII/security risks.
23. **“Một request luôn chỉ lookup một cache key.”** Search page có thể resolve hàng chục entity keys.
24. **“`@Cacheable(sync=true)` tạo distributed lock giữa mọi JVMs.”** Không mặc định.
25. **“Với cache chỉ cần tối ưu RAM.”** Phải tối ưu đồng thời API SLO, source QPS, freshness, security và operational resilience.

### 24.3. Câu hỏi tự kiểm tra

1. Phân biệt entry count, value bytes, key cardinality, churn và working set bằng một ví dụ.
2. Vì sao TTL 10 phút vẫn có thể giữ hàng triệu keys?
3. Với 3.000 keys/s, TTL 600s và 2 KiB/key, ước lượng bao nhiêu live keys và payload GiB?
4. `maximumSize` và `maximumWeight` khác nhau ở điều gì?
5. Vì sao một `weigher` không phản ánh heap retained size chính xác?
6. Mutable List có thể làm weighted cache vượt budget như thế nào?
7. Tại sao cần cả total capacity và per-entry size limit?
8. Một ProductCard L1 chỉ có 40.000 entries nhưng 8 pods cùng chạy thì tổng local copies có thể là bao nhiêu?
9. Redis `maxmemory-policy noeviction` phản ứng thế nào khi thiếu bộ nhớ?
10. `allkeys-lru` và `volatile-lru` chọn tập victim khác nhau như thế nào?
11. Vì sao Redis `used_memory` không đủ để biết OS RSS/failover headroom?
12. Redis Cluster cần xem metric capacity ở cấp shard nào?
13. Tại sao shared Redis không tự cung cấp per-tenant hard quota?
14. Một counter `INCR tenant:count` có thể bị lệch do những sự kiện nào?
15. Làm thế nào để giảm cardinality của query key mà không bỏ tenant/currency?
16. Hash canonical query descriptor có giảm số distinct keys không?
17. Có nên cache page 500 của một query gần như không được xem lại?
18. Vì sao negative cache có TTL dài là nguồn cache pollution?
19. Khi source timeout, vì sao không ghi negative cache như NotFound?
20. Nếu L1 hit 80% và L2 conditional hit 90%, 1.000 lookups/s tạo bao nhiêu source loads/s dưới giả định đơn giản?
21. Nếu L1 còn 40%, L2 còn 50%, source load ước lượng thay đổi thế nào?
22. Vì sao phải so source QPS/p99 cùng memory/evictions khi giảm cache capacity?
23. Admission khác eviction ra sao?
24. Khi nào bypass cache là một quyết định hiệu quả hơn tăng capacity?
25. Làm sao test key churn theo Zipf/uniform/one-off traffic patterns?
26. Vì sao một cache có hit rate 98% vẫn có thể nguy hiểm?
27. Tại sao `cache_entry_count` không bằng distinct keys/window?
28. Redis Pub/Sub có bảo đảm invalidate Caffeine trên pod offline không?
29. Khi cache đã eviction mạnh và DB pool đầy, tại sao không nên FLUSHALL?
30. Những bằng chứng nào cần có để tuyên bố đã khắc phục lỗi không giới hạn dung lượng hoặc số lượng khóa?

### 24.4. Kết luận

**Không giới hạn dung lượng hoặc số lượng khóa** là lỗi thiết kế biến một cơ chế tăng tốc thành **bộ tích lũy RAM, chi phí ghi và tải nguồn không có điểm dừng**. TTL chỉ giới hạn vòng đời, không bảo đảm memory capacity; `maximumSize` chặn số entry nhưng không chặn value quá lớn; `maximumWeight` giúp ước lượng footprint nhưng không tự đo mọi byte heap; Redis `maxmemory` và eviction giới hạn theo instance nhưng không cấp quotas công bằng cho mỗi tenant.

Giải pháp cần phối hợp **key canonicalization đúng nghiệp vụ, giới hạn request/query, bounded per-region/per-entry admission, Caffeine size/weight policies, Redis memory/eviction và tenant isolation, TTL/freshness/invalidation, chống stampede và source load budget**. Đo cả memory/GC, value size, unique-key churn, eviction, per-tier hit/miss, DB QPS và API p99; đồng thời giữ zero-tolerance với sai scope/quyền hoặc vượt freshness deadline.

Trong **DATA_CACHING**, một cache chỉ thật sự được thiết kế tốt khi nó **giảm độ trễ và tải nguồn dữ liệu mà vẫn kiểm soát tính đúng đắn, độ mới và dung lượng** cả ở steady state, cache lạnh và lúc có sự cố. **Không phải dữ liệu nào đọc được cũng nên được giữ lại**: chỉ cache những representations an toàn, có khả năng tái sử dụng và phù hợp ngân sách tài nguyên đã được kiểm chứng.
