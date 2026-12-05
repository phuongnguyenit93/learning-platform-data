# Chi phí đối tượng trên heap và áp lực thu gom rác

## 1. Vì sao một cache hit trong JVM vẫn có chi phí?

Trong chương **Cache trong JVM** của module **DATA_CACHING**, Caffeine giúp đọc dữ liệu từ bộ nhớ cùng tiến trình thay vì luôn gọi Redis, database hoặc một dịch vụ nguồn. Nhờ vậy, độ trễ và số lần trao đổi mạng giảm. Tuy nhiên, cache local cũng giữ key, value và metadata trên **Java heap**, làm tăng dung lượng đối tượng sống và ảnh hưởng đến **garbage collector (GC)**.

Giả sử Spring Boot lưu 100.000 bản `ProductSummary` trong Caffeine. Mỗi bản được serialize ra JSON khoảng 1 KiB. Có thể nghĩ bộ cache chỉ cần khoảng 100 MiB RAM, nhưng thực tế còn có:

- Object header và padding cho từng Java object.
- Tham chiếu giữa key, value, String, List, Map và các đối tượng con.
- Cấu trúc nội bộ, node, queue và metadata của Caffeine.
- Object tạm được tạo khi nạp, chuyển đổi, serialize hoặc refresh.
- Heap headroom để xử lý request, GC và các hoạt động khác.

Nếu cache chứa nhiều object sống lâu, GC vẫn phải theo dõi chúng; nếu entry bị thay liên tục, **allocation rate** có thể tăng mạnh dù số entry không đổi. Một cấu hình làm hit rate đẹp hơn có thể làm API p99 xấu hơn do pressure lên heap, CPU và GC.

Mục tiêu bài học là **đo được chi phí đối tượng thực**, thiết kế giới hạn Caffeine hợp lý và phân tích đánh đổi giữa RAM của L1, Redis L2, độ trễ mạng, tải nguồn, TTL, eviction và invalidation.

### Kết quả cần đạt

Sau bài này, bạn có thể:

1. Phân biệt shallow size, retained size, serialized size và live heap.
2. Ước lượng bộ nhớ của key/value object graph và tác động khi chạy nhiều JVM.
3. Giải thích vì sao live set và allocation churn ảnh hưởng các hoạt động GC khác nhau.
4. Chọn `maximumSize` hoặc `maximumWeight`, thiết kế weigher và admission.
5. Giảm object graph không cần thiết mà vẫn giữ cache key và dữ liệu đúng.
6. Đo bằng Caffeine stats, JFR, GC logs, heap dump, Micrometer và benchmark p95/p99.

## 2. Không nhầm kích thước JSON với kích thước trên heap

Xem Java record:

~~~java
record ProductSummary(
    long id,
    String name,
    String description,
    List<String> tags
) {}
~~~

Một instance `ProductSummary` chứa các field và **reference**, chứ không phải toàn bộ byte của `name`, `description` và các phần tử `tags` ngay trong object đó.

~~~text
Caffeine cache
  -> entry metadata
       -> key String "t17:42"
       -> ProductSummary
            -> name String + byte[] lưu nội dung
            -> description String + byte[] nội dung
            -> tags List + backing array
                 -> tag String A
                 -> tag String B
~~~

| Khái niệm | Định nghĩa | Vì sao quan trọng |
| --- | --- | --- |
| **Shallow size** | Bộ nhớ trực tiếp của một object, gồm header, fields và padding | Object nhỏ nhưng hàng triệu bản vẫn có overhead lớn |
| **Retained size** | Dung lượng có thể được giải phóng khi object và graph chỉ do nó giữ không còn reachable | Phù hợp để phân tích bộ nhớ bị cache giữ |
| **Serialized size** | Số byte của JSON, CBOR hay định dạng khác | Phù hợp để ước lượng Redis/network |
| **Heap live set** | Dung lượng object vẫn reachable theo đánh giá của GC | Tác động tới khả năng vận hành collector |
| **Allocation rate** | Số byte được cấp phát trong một khoảng thời gian | Phát hiện churn dù cache size không đổi |

**Retained size không chỉ là tổng shallow size của mọi object đi tới được từ value.** Nếu hai entry cùng tham chiếu một object bất biến, xóa một entry chưa chắc giải phóng object đó. Heap analyzer dùng dominator tree và đường GC roots để hiểu những trường hợp này.

### 2.1. Object headers và references phụ thuộc JVM

Kích thước thực phụ thuộc JDK/HotSpot build, kiến trúc, alignment, compact object headers, compressed references, bố cục class và cách String được biểu diễn. Không mặc định:

- Mỗi object luôn có header 12 byte.
- Mọi reference luôn chiếm 4 byte.
- Mọi String chiếm đúng 2 byte/ký tự.
- Một HashMap entry hoặc Caffeine cache node có overhead không đổi trên mọi phiên bản.

Có thể dùng Java Object Layout (JOL) để quan sát layout tại môi trường chạy, sau đó dùng heap dump hoặc profiler để hiểu toàn bộ **retained graph**. Một con số từ JOL cho riêng record không bằng toàn bộ bộ nhớ của cache entry.

### 2.2. Ví dụ 100.000 entry

Giả sử profiler trên workload thực cho thấy **retained contribution trung bình** của mỗi entry khoảng 1,5 KiB:

~~~text
100.000 × 1,5 KiB = 150.000 KiB
                  ≈ 146,5 MiB
~~~

Đây mới chỉ là phần ước lượng dữ liệu/cache, **không phải giá trị nên đặt cho -Xmx**. Heap còn cần cho Spring, query DTO, JSON codec, thread/task queues, temporary objects, framework và headroom để GC không bị ép vào trạng thái quá sát giới hạn.

Nếu một JVM giữ khoảng 146,5 MiB data/cache, **8 JVM** giữ cùng tập dữ liệu sẽ sử dụng tổng cộng gần:

~~~text
8 × 146,5 MiB ≈ 1.172 MiB ≈ 1,14 GiB
~~~

L1 là **bộ nhớ riêng của mỗi process**, không phải vùng RAM chia sẻ. Redis L2 có thể lại giữ một bản serialized của cùng dữ liệu. Tuy nhiên L1 có thể tiết kiệm nhiều Redis GET và network RTT; phải so sánh cả chi phí RAM lẫn lợi ích hiệu năng.

## 3. Phân bố kích thước entry quan trọng hơn trung bình đơn giản

Giả sử 95% entry có đóng góp 0,5 KiB nhưng 5% entry có đóng góp 80 KiB:

~~~text
Average = 0,95 × 0,5 + 0,05 × 80
        = 4,475 KiB/entry
~~~

Chỉ 5% entry lớn đã chiếm phần lớn dung lượng. Nếu chỉ chọn `maximumSize=100000` dựa trên “hầu hết response rất nhỏ”, cache có thể ngốn heap ngoài dự tính.

Cần đo kích thước value và retained size theo:

- Cache name và loại projection.
- p50/p95/p99 kích thước key/value.
- Tenant và locale, trong giới hạn chính sách bảo mật.
- Hot key và cold key.
- Những object graph lớn hoặc có nhiều String/Map/List con.
- Số instance, trạng thái warmup và workload lúc tăng tải.

### 3.1. Những kiểu biểu diễn tốn overhead

Ví dụ:

~~~java
record HeavyProduct(
    Long id,
    Map<String, Object> attributes,
    List<Map<String, Object>> variants
) {}
~~~

Một graph như vậy có thể giữ nhiều Long wrapper, String, HashMap, node/array, ArrayList và các object con. Một DTO chuyên biệt nhỏ gọn hơn:

~~~java
record ProductCard(
    long id,
    String title,
    String shortDescription,
    long priceMinorUnits,
    long revision
) {}
~~~

Primitive long giảm nhu cầu giữ boxed number trong trường dữ liệu, còn immutable DTO tránh mutation sau khi cache put. Sự khác biệt cụ thể phụ thuộc workload và compiler/JVM, vì vậy vẫn phải đo.

Không cache một ORM entity đang liên kết persistence session hoặc lazy proxy nếu nó có thể giữ graph lớn, thay đổi ngầm hoặc phụ thuộc ngữ cảnh request. Ưu tiên **projection bất biến**, đúng các field cần thiết.

### 3.2. Cache key cũng có chi phí

Một key đúng có thể như sau:

~~~text
product-card:v2:tenant=t17:id=42:lang=vi-VN
~~~

Nó phải có đủ tenant, locale hoặc quyền nếu những chiều đó làm response khác đi. Nhưng nếu đưa timestamp/traceId/ngẫu nhiên vào key dù value không thay đổi theo chúng, cardinality tăng, hit rate giảm và metadata nhiều hơn. **Tiết kiệm heap bằng cách bỏ tenant hoặc context phân quyền** lại có thể làm lộ dữ liệu giữa người dùng. Thiết kế đúng key trước khi tối ưu memory.

## 4. Vì sao cache làm thay đổi hoạt động của GC?

GC thu hồi object **không còn reachable**. Khi Spring-managed Caffeine cache vẫn giữ reference tới key và value, các object đó vẫn reachable dù request tạo chúng đã kết thúc.

~~~mermaid
flowchart TD
    R[GC roots] --> M[Spring CacheManager]
    M --> C[Caffeine cache]
    C --> E[Entry key và value]
    E --> V[ProductCard]
    V --> S[String và collections]
~~~

Một số object tạm chỉ sống trong lúc request xử lý có thể chết sớm. Object được cache giữ lâu có thể tồn tại qua nhiều chu kỳ thu gom, góp vào **long-lived live set** hoặc vùng thế hệ già tùy collector.

### 4.1. Các chỉ số GC phải phân biệt

| Chỉ số | Điều mô tả | Nguy cơ khi tăng |
| --- | --- | --- |
| **Heap after GC/live set** | Dữ liệu còn sống sau thu gom | Ít headroom, thêm công việc tracing/moving |
| **Allocation rate (MiB/s)** | Lượng object mới tạo | Thu gom thường hơn, tốn CPU/băng thông |
| **Object survival/tenuring** | Phần object sống đủ lâu | Tăng old/live footprint |
| **GC CPU/time ratio** | Phần CPU/thời gian dành cho thu gom | Giảm throughput của ứng dụng |
| **GC pause p95/p99** | Phân bố những thời điểm JVM dừng cho các hoạt động GC | Tạo tail latency ở request |
| **RSS/container memory** | Bộ nhớ thực của process/container | Có thể chạm container limit/OOM |

GC hiện đại như G1, ZGC hay Shenandoah có cơ chế và trade-off khác nhau. Không suy rằng mọi entry sống lâu luôn gây pause lớn. Với collector concurrent, phần CPU GC cũng có thể tranh chấp tài nguyên dù pause ngắn. Cần đo trên JDK/collector và workload thực.

### 4.2. Entry hết TTL chưa hẳn được giải phóng ngay

Một entry đã expired có thể không còn được trả qua cache lookup, nhưng việc cleanup/maintenance và GC thu hồi object không nhất thiết xảy ra chính xác cùng thời điểm đồng hồ chạm TTL.

~~~text
Hết TTL logic
    -> không nên trả entry quá hạn
    -> cache cleanup loại reference khi bảo trì
    -> object mất mọi strong references
    -> GC có thể thu hồi ở chu kỳ thích hợp
~~~

Không đồng nhất **entry logically invalid**, **metadata đã bị dọn**, và **heap đã giảm**. Ngoài ra, object còn được request/future giữ reference vẫn có thể sống sau khi đã bị evict khỏi cache.

## 5. Allocation churn: một cache không tăng size vẫn có thể gây áp lực GC

Một cache có 20.000 entry ổn định vẫn có thể tạo nhiều allocation nếu mỗi giây hàng nghìn value bị thay vì TTL, update hoặc eviction.

| Tình huống | Đối tượng bị tạo thêm | Dấu hiệu đo |
| --- | --- | --- |
| TTL rất ngắn | DTO, String, List mới từ nguồn | Load rate/giây và allocation tăng |
| Cache capacity nhỏ hơn working set | Miss/evict/load lặp lại | Eviction cao, hit rate thấp |
| Prewarm tất cả key | DTO của những key ít được dùng lại | Allocation spike sau deploy |
| Invalidation rộng | Nhiều entry bị nạp lại cùng lúc | DB QPS và GC pause spike |
| Caffeine L1 miss nhưng Redis L2 hit | Deserialize byte[]/String thành object graph | Allocation tại codec và adapter |
| Cache stampede | Nhiều loader dựng cùng một DTO | Load contention, cấp phát trùng |
| Tạo biến thể key quá nhiều | Value gần giống nhau dưới nhiều key | Heap live set và cardinality tăng |

Ví dụ nếu mỗi lần load/deserialize tạo 8 KiB allocation tạm và có 8.000 lần load/giây:

~~~text
8 KiB × 8.000/s = 64.000 KiB/s
                ≈ 62,5 MiB/s allocation
~~~

Nếu phần lớn các object này chết sớm, collector có thể thu gom hiệu quả nhưng vẫn tiêu CPU và memory bandwidth. Nếu nhiều object được cache giữ, live set tăng và các pha thu gom về sau có thể nặng hơn.

Không dùng object pooling cho mọi DTO chỉ để “giảm GC”: pooling có thể khiến object sống lâu hơn và giữ reference khó thu hồi. Ưu tiên đo allocation hotspot, loại chuyển đổi dư thừa và sử dụng DTO hợp lý trước.

## 6. Caffeine maximumSize: giới hạn số entry, không phải số byte

Cấu hình Spring Boot cho một JVM:

~~~java
@Configuration
@EnableCaching
public class CacheConfig {
    @Bean
    CacheManager cacheManager() {
        CaffeineCacheManager manager =
            new CaffeineCacheManager("productCard");

        manager.setCaffeine(Caffeine.newBuilder()
            .maximumSize(20_000)
            .expireAfterWrite(Duration.ofMinutes(3))
            .recordStats());

        return manager;
    }
}
~~~

Các import Spring/Caffeine/Duration được lược bỏ. Đây là Caffeine local; khai báo này **không tự thiết lập Redis L2 hay đồng bộ invalidation giữa JVM**.

- `maximumSize(20_000)` giới hạn theo **entry count**, không phải byte heap.
- Caffeine có chính sách admission/eviction; không đơn giản luôn giữ N key mới nhất.
- `expireAfterWrite` giới hạn tuổi entry kể từ write, khác `expireAfterAccess`.
- `recordStats()` bật thống kê hit/miss/load/eviction, không tự đo retained heap.
- Tổng entry count có thể dao động trong quá trình concurrent updates/bảo trì; benchmark và metrics quan trọng hơn suy từ cấu hình.

Nếu cache value có kích thước lệch mạnh, chỉ tăng `maximumSize` có thể làm live heap và GC xấu đi dù hit rate tăng ít. Cần cân nhắc giới hạn theo trọng số.

## 7. Caffeine maximumWeight và weigher

Ví dụ một cache typed dùng **trọng số ước lượng**:

~~~java
Cache<ProductKey, ProductCard> cache =
    Caffeine.<ProductKey, ProductCard>newBuilder()
        .maximumWeight(64L * 1024 * 1024)
        .weigher((key, card) -> estimateWeight(key, card))
        .expireAfterWrite(Duration.ofMinutes(3))
        .recordStats()
        .build();
~~~

Một weigher nhẹ:

~~~java
static int estimateWeight(ProductKey key, ProductCard card) {
    long estimate = 128L;
    estimate += 2L * key.asString().length();
    estimate += 2L * card.title().length();
    estimate += 2L * card.shortDescription().length();

    return (int) Math.min(Integer.MAX_VALUE,
                          Math.max(1L, estimate));
}
~~~

**Lưu ý:** 128 byte overhead và 2 byte/char chỉ là **ước lượng để tính trọng số**, không phải bằng chứng heap đúng trên mọi JDK. Giả định các String không null, object bất biến và key canonical. Weigher trả `int` nên với value vượt quá ngưỡng cho phép, production thường nên **không cache** thay vì làm mất thông tin dung lượng.

| Thuộc tính | Điều cần nhớ |
| --- | --- |
| `maximumWeight` | Không phải hard cap chính xác của RSS hoặc heap |
| Weigher | Không tự đo object graph hoặc metadata Caffeine |
| Mutable value | Weigher không nhất thiết chạy lại khi value bị mutate |
| Entry rất lớn | Cần admission limit ngoài weighted eviction |
| Concurrent writes | Bộ nhớ và weighted count có thể thay đổi tạm thời |
| `maximumSize` và `maximumWeight` | Hai cách giới hạn **thay thế**, không cấu hình cùng lúc |

### 7.1. Weigher không nên serialize toàn graph mỗi lần put

Nếu weigher gọi JSON serialization mỗi khi ghi, nó có thể tạo thêm allocations lớn, làm chậm hot path và tăng GC pressure. Có thể tính từ kích thước trường, dùng metadata đã có từ nguồn hoặc sampling để hiệu chỉnh. Với value lớn, cân nhắc admission reject theo byte threshold và chỉ cache projection nhỏ.

## 8. TTL, admission và refresh: tác động kép lên heap và tính mới

| Cơ chế | Lợi ích | Đánh đổi |
| --- | --- | --- |
| TTL dài | Ít miss và ít load lại | Live set lớn hơn, có nguy cơ stale |
| TTL ngắn | Giảm tuổi entry | Reload/deserialize nhiều, GC và DB QPS tăng |
| `expireAfterAccess` | Loại key không được dùng | Hot key có thể sống rất lâu, không phải freshness bound |
| `refreshAfterWrite` | Làm mới khi đủ điều kiện trong loading cache | Extra source reads, không thay thế invalidation |
| Admission theo hot key | Tránh giữ entry hiếm dùng | Cần nhận diện hot set, dễ bỏ lỡ key hot mới |
| Invalidation sau commit | Trả data đúng sau update | Miss burst, GC/load spike nếu quá rộng |

Chọn TTL theo **freshness contract**, không chỉ theo hit rate. Nếu value là giá chốt thanh toán, quyền truy cập đã thu hồi hoặc tồn kho giao dịch, không thể tăng TTL để giảm GC mà bỏ kiểm tra nguồn nghiệp vụ.

### 8.1. Tác hại của preload quá nhiều

Một batch preload không giới hạn có thể đồng thời tạo nhiều DTO, ghi Caffeine, đẩy hot entries ra khỏi cache, tăng allocation và chiếm DB/Redis QPS. Giới hạn **rate**, **in-flight loaders**, **queue size**, **memory budget** và tập candidate. Khi API p99 hoặc GC pressure xấu, hạ tốc hoặc dừng việc nền.

### 8.2. Không coi weak/soft references là memory budget

Weak/soft values làm thời điểm thu hồi phụ thuộc nhiều vào GC và trạng thái reference. Hit rate trở nên khó dự đoán, có thể gây miss đồng loạt sau GC. Weak keys ở một số provider có equality semantics khác key thông thường. Với latency/consistency SLO rõ, bounded cache bằng size/weight, TTL và invalidation thường dễ kiểm soát hơn.

## 9. Spring Cache: projection nhỏ và key đúng phạm vi

Spring Cache giúp khai báo caching nhưng không tự quyết định object graph chiếm bao nhiêu heap.

Ví dụ query service:

~~~java
@Service
public class ProductQueryService {
    private final ProductRepository repository;

    public ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productCard",
        key = "#p0 + ':' + #p1",
        unless = "#result == null"
    )
    public ProductCard getCard(String tenantId, long productId) {
        return repository.findProductCard(tenantId, productId);
    }
}
~~~

Trong ví dụ:

- `tenantId` đến từ security context đáng tin cậy; key cache không thay thế authorization.
- `ProductCard` là immutable projection, không giữ graph ORM/session.
- Đường evict cần thống nhất cache name và key với đường đọc.
- `unless = "#result == null"` tránh cache null; negative caching cần TTL riêng.
- Spring proxy caching có thể bị bỏ qua qua self-invocation trong chính bean.

### 9.1. Lưu object hay lưu bytes?

| Dạng value | Ưu điểm | Chi phí có thể phát sinh |
| --- | --- | --- |
| Immutable DTO | Hit path không nhất thiết deserialize lại | Graph String/collections giữ sống |
| JSON String | Tương thích format Redis trong một số hệ | Parse mỗi hit, allocations mới |
| byte[] | Footprint tuần tự có thể dễ ước lượng | Decode, CPU/codec, version schema |
| Dynamic Map | Linh hoạt | Map node/wrapper overhead cao |
| ORM entity | Ít mapping ban đầu | Lazy graph, mutable state và lifecycle phức tạp |

Không mặc định byte[] luôn giảm **tổng chi phí hệ thống**: retained heap có thể giảm nhưng allocation per hit và p99 tăng do phải deserialize. Thử trên cùng workload, đo allocation, codec CPU, heap after GC và response latency.

### 9.2. Objects vẫn còn sống sau eviction

Dù entry đã bị evict khỏi Caffeine, nó có thể chưa được GC thu hồi nếu còn bị giữ bởi:

- CompletableFuture hoặc queue của loader chưa kết thúc.
- Static map thứ hai không có capacity bound.
- Long-lived callback/lambda, metrics hoặc logging buffer.
- Session/request scope còn giữ reference.
- Một cache khác đang trỏ cùng object.

Với heap dump, truy đường từ GC roots qua các strong references và xem dominator tree; gọi `System.gc()` không giải quyết reference leak.

## 10. Caffeine L1 phối hợp Redis L2: đổi RTT lấy heap

Một đường đọc có thể gồm:

~~~mermaid
flowchart LR
    API[Spring Boot API] --> L1{Caffeine L1}
    L1 -- Hit --> OUT[Response]
    L1 -- Miss --> L2{Redis L2}
    L2 -- Hit --> P[Populate L1 nếu hợp lệ]
    P --> OUT
    L2 -- Miss --> DB[Database/source]
    DB --> G[Kiểm tra revision/generation]
    G --> L2
    G --> L1
~~~

Caffeine L1 tránh Redis round trips cho hot keys. Nhưng cache local **không chia sẻ heap**: nếu một JVM giữ 100 MiB dữ liệu, 20 JVM có thể giữ gần 2 GiB bản sao L1, chưa kể metadata hoặc memory ngoài JVM. Redis L2 cũng có thể giữ bản serialized chung.

Giả sử endpoint có 5.000 request/giây và 90% request hit L1:

~~~text
Ước lượng Redis GET tránh được
    = 5.000 × 90%
    = 4.500 GET/giây
~~~

Đây là mô hình đơn giản, chưa tính MGET, pipeline hay request nhiều key. Lợi ích phải đo qua client-side Redis QPS/RTT và latency API.

### 10.1. Chỉ giữ hot keys có giá trị

Một cache L1 nhỏ nhưng có admission tốt cho hot key đôi khi đạt gần toàn bộ lợi ích giảm RTT, trong khi giữ ít object graph hơn. Những key lạnh và value lớn có thể lấy từ Redis khi cần, tránh nhân bộ nhớ qua nhiều JVM.

Cần so sánh **RAM tổng trên mọi replica** với Redis/DB calls tránh được. Capacity không chỉ được chọn bằng hit rate mà phải tính memory bill, GC CPU, response p99 và freshness.

### 10.2. Spring CompositeCacheManager không tự làm nhiều tầng

Khai báo `CaffeineCacheManager` và `RedisCacheManager` rồi dùng `CompositeCacheManager` **không tự xây** read-through L1→L2→DB hoặc phối hợp populate/invalidation. Muốn hai tầng thực sự cần cache gateway/adapter hoặc thư viện có semantics rõ.

Writer xóa Redis L2 **không tự xóa** Caffeine L1 ở những JVM khác. Cần event invalidation, TTL L1 có giới hạn, revision/generation check hoặc bỏ L1 cho dữ liệu đòi hỏi tính mới chặt. Không vì giảm RTT mà làm lộ dữ liệu của tenant khác.

## 11. Invalidation, đồng thời và GC pressure liên quan nhau

### 11.1. Invalidation rộng gây cold-miss và allocation storm

~~~text
DB.commit(Product rev12)
  -> invalidate Product 42 và nhóm phụ thuộc
  -> các request liên quan miss
  -> nhiều DTO/JSON objects mới được tạo
  -> cache populate sau khi xác minh phiên bản
~~~

Đó là chi phí bình thường của tính mới. Nhưng xóa toàn bộ hàng trăm nghìn key chỉ vì thay một sản phẩm có thể gây đột biến DB QPS, allocations và GC pause. Thiết kế cache key/dependency map để evict đúng phạm vi.

Khi cần bảo đảm sự kiện không mất qua crash, **transactional outbox** lưu event cùng DB transaction rồi relay qua broker bền vững; consumer retry/idempotent và theo dõi lag. Listener `@TransactionalEventListener(AFTER_COMMIT)` trong một JVM không tự bảo đảm durability.

### 11.2. Cache stampede là allocation storm

Nếu 100 request cùng miss một hot key khi TTL hết, chúng có thể tạo 100 object graph tương tự, dù cache cuối cùng chỉ giữ một. Giảm bằng:

- Single-flight theo key ở mỗi JVM, `@Cacheable(sync = true)` tùy provider.
- Distributed rate/concurrency limit nếu nhiều JVM cùng nạp một Redis key.
- TTL jitter để tránh nhiều key hết hạn đồng loạt (không giải quyết một hot key).
- Refresh sớm có ngân sách source/load và queue hữu hạn.
- Retry/backoff, timeout và circuit breaker khi Redis/DB không sẵn sàng.

Các cơ chế này giảm source load và allocation trùng, nhưng **single-flight không tự chặn stale-fill**.

### 11.3. Loader cũ ghi lại sau invalidation

~~~text
Reader: load DB rev11, chưa put.
Writer: DB commit rev12; evict cache và tăng generation.
Reader: put rev11 sau evict.
~~~

Để giữ freshness, dùng **versioned key hoặc atomic guarded put** theo generation/revision. Một loader nạp từ DB replica còn lag có thể trả rev11 ngay cả khi generation mới đã có; cần so loadedRevision với requiredRevision hoặc đọc nguồn đủ mới.

Nếu một cache hit quá cũ gây sai giá giao dịch, tồn kho hoặc quyền truy cập, không được tăng TTL để giảm GC mà bỏ kiểm tra nghiệp vụ.

## 12. GC và độ trễ đuôi p95/p99

Xét phân bố giả định 10.000 request:

~~~text
9.950 request × 5 ms
   50 request × 300 ms

Mean = (9.950 × 5 + 50 × 300) / 10.000
     = 6,475 ms
~~~

Với nearest-rank:

~~~text
p95   = 5 ms
p99   = 5 ms
p99.9 = 300 ms
~~~

Trong ví dụ, 0,5% request chậm chưa đủ đẩy p99 lên 300 ms nhưng ảnh hưởng mạnh tới p99.9. Do đó, một GC pause hiếm hoặc CPU stall có thể bị che bởi mean. Chọn percentile theo SLO và kiểm tra số mẫu trước khi kết luận.

### 12.1. Không mặc định GC là nguyên nhân duy nhất

Request chậm có thể liên quan:

- JVM safepoint hoặc GC pause.
- Concurrent GC dùng CPU cạnh tranh với worker threads.
- Connection pool/queue đợi lâu.
- Redis network RTT hoặc timeout/retry.
- DB fallback khi cache miss.
- JIT, class loading, lock contention hoặc thread scheduling.

Khi API p99 tăng cùng heap live set, cần so **GC event timestamps, JFR allocations và distributed traces** để xác định quan hệ; correlation không tự chứng minh mọi tail latency là do GC.

### 12.2. Tăng heap chưa chắc chữa được allocation churn

Tăng `-Xmx` có thể giảm tần suất một số GC nhưng tăng memory bill/RSS. Nếu nguyên nhân là TTL quá ngắn và loader trùng, tăng heap không giảm **DB QPS** hoặc **bytes allocated per second**.

Theo dõi:

~~~text
API p50/p95/p99/p99.9, errors và timeout
GC pause p95/p99 và tổng GC CPU/time ratio
Allocation rate và heap used after GC
Caffeine hit/miss/evictions/load duration
Redis client RTT/QPS và DB QPS
Container RSS, memory limit và headroom
Stale reads vượt freshness SLO
~~~

Không tối ưu một metric duy nhất bằng cách bỏ invalidation hoặc bỏ revision check chỉ để làm latency trông đẹp.

## 13. Đo object overhead và GC bằng công cụ JVM

### 13.1. Caffeine statistics và Micrometer

Với Caffeine:

~~~java
Cache<ProductKey, ProductCard> cache =
    Caffeine.<ProductKey, ProductCard>newBuilder()
        .maximumSize(20_000)
        .recordStats()
        .build();
~~~

Stats cung cấp hit/miss, load, eviction theo khả năng provider. `estimatedSize()` là **ước lượng entry count**, không phải retained heap. Trong Spring Boot, Micrometer có thể xuất JVM/cache/GC metrics nếu cấu hình meter binding/registry phù hợp; xác minh tên metric trên ứng dụng thật.

Một method có `@Cacheable` không nhất thiết chạy body khi cache hit, vì thế timer chỉ đặt **bên trong body** sẽ bỏ qua hit latency. Đo ở cache gateway/adapter hoặc tầng gọi bên ngoài Spring proxy.

### 13.2. Java Flight Recorder (JFR)

JFR có thể phân tích allocation hotspots, safepoints, GC pauses, CPU và thread events theo recording settings.

Ví dụ trên HotSpot JDK có JFR:

~~~bash
jcmd <pid> JFR.start name=cache-gc settings=profile duration=60s filename=cache-gc.jfr
~~~

Thay `<pid>` bằng PID phù hợp và chỉ sử dụng trong môi trường được phép; cân nhắc overhead và bảo mật file output. JFR có thể dùng sampling nên không nhất thiết đếm chính xác mọi allocation.

Những câu hỏi để điều tra:

1. Class/method nào tạo nhiều String, byte[] hay ProductCard?
2. Allocation spikes có trùng với TTL expiry, cache miss hoặc preload không?
3. GC pause có trùng lúc API p99 tăng không?
4. Object nào được giữ lâu do Caffeine và object nào do future/queue khác?
5. Có full GC hoặc allocation stall bất thường không?

### 13.3. GC logs và jcmd

Một cấu hình thí nghiệm cho HotSpot có unified logging:

~~~bash
java -Xms512m -Xmx512m -Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags -jar app.jar
~~~

`512m` là **giá trị ví dụ**, không phải heap size khuyến nghị. Dữ liệu log giúp xem heap occupancy, pause, GC cycles và các sự kiện tùy collector.

~~~bash
jcmd <pid> GC.heap_info
jcmd <pid> GC.class_histogram
~~~

`GC.class_histogram` có thể tạo tác động lớn tới JVM; chỉ chạy có kiểm soát. Histogram theo class cho biết **object count và shallow bytes**, không chứng minh retained size của một cache entry. JOL hữu ích để đo object layout trên JDK hiện tại, nhưng cũng không thay thế retained graph analysis.

### 13.4. Heap dump và dominator tree

Khi cần tìm vùng heap bị giữ:

- Dùng heap analyzer xem GC roots → Caffeine node → value graph.
- Xác định key/DTO/collection nào lớn bất thường.
- Xem dominator tree và retained size, phân biệt shared references.
- So sánh before/after preload và after-GC với cùng workload.
- Tìm static map hoặc in-flight future giữ dữ liệu sau eviction.

**Heap dump có thể chứa token, dữ liệu cá nhân, session và payload cache**. Cần kiểm soát quyền truy cập, retention và nơi lưu; việc tạo dump cũng có thể ảnh hưởng ứng dụng và dung lượng disk.

## 14. Thiết kế thí nghiệm capacity có thể lặp lại

Xây một API:

~~~text
Product(id, tenantId, name, description, tags, revision)
GET   /products/{id}/summary
PATCH /products/{id}/name
~~~

Dùng workload gồm hot, warm và cold keys, phân bố kích thước value không đồng đều, cùng TTL/write rate. So sánh:

| Cấu hình | Policy | Mục đích |
| --- | --- | --- |
| A | Không Caffeine L1, chỉ Redis/DB | Baseline RTT và heap |
| B | Caffeine maximumSize 5.000 | Hot set nhỏ có đủ không? |
| C | Caffeine maximumSize 20.000 | Hit rate tăng bao nhiêu, heap tăng bao nhiêu? |
| D | Caffeine maximumWeight 64 MiB | Giới hạn value lớn có hiệu quả hơn? |
| E | Chỉ admission hot keys | Có giảm churn cold keys? |
| F | Immutable DTO so với JSON/byte[] | Retained heap và allocation mỗi hit khác nhau? |

### 14.1. Thu số liệu cùng phạm vi

| Metric | Baseline | Candidate |
| --- | --- | --- |
| Cache estimated entry count/weight | Đo | Đo |
| Heap used **after GC**, old/live set | Đo | Đo |
| Allocation rate MiB/s | Đo | Đo |
| GC pause p95/p99, GC CPU | Đo | Đo |
| API p50/p95/p99, timeout rate | Đo | Đo |
| Caffeine hit/miss/eviction | Đo | Đo |
| Redis GET QPS và client RTT | Đo | Đo |
| DB query QPS và p99 | Đo | Đo |
| Container RSS, memory limit | Đo | Đo |
| Stale reads vượt SLO | Đo | Đo |

Các ô “Đo” là placeholder để thực hành, không phải kết quả benchmark thật. Giữ cùng JDK/collector, container limit, hot-key distribution, dataset, số instance và môi trường mạng khi so sánh.

Đo **warmup, steady-state, burst, TTL boundary, Redis timeout và concurrent update** riêng. Một cấu hình chỉ tốt trong steady-state nhưng gây p99 spike sau deploy hoặc Redis failover có thể chưa đạt yêu cầu.

### 14.2. Chọn điểm cân bằng

Lập đường cong:

~~~text
Cache capacity -> hit rate
Cache capacity -> heap after-GC / RSS
Cache capacity -> allocation + GC CPU/p99
Cache capacity -> API p99
Cache capacity -> Redis/DB QPS
~~~

Nếu tăng 20.000 lên 100.000 entry chỉ tăng hit rate chút ít nhưng làm live set và GC tăng mạnh, nên giữ cache nhỏ và để key ít dùng ở Redis. Đừng chỉ chọn thông số bằng cách thấy heap chưa OOM.

## 15. Bảng lỗi thường gặp

| Sai lầm | Hậu quả | Hướng xử lý |
| --- | --- | --- |
| Lấy JSON bytes × key count làm heap size | Bỏ qua header, graph, metadata | Đo retained size và heap after GC |
| Tăng `maximumSize` bằng cảm tính | Giữ nhiều object nhưng hit tăng ít | Benchmark capacity curve |
| Coi `maximumWeight` là hard cap heap | Weight là ước lượng, chưa tính toàn graph/RSS | Hiệu chỉnh weigher và headroom |
| Cache mutable ORM entity | Object graph lớn, value đổi ngầm | Immutable projection DTO |
| Không giới hạn key cardinality | Miss/churn, metadata tăng | Key canonical, quota/admission |
| TTL quá ngắn | Recompute/deserialize liên tục | Đo hit, DB QPS, allocations |
| Dùng `expireAfterAccess` làm freshness bound | Hot entry có thể sống rất lâu | Expire-after-write, invalidation, revision |
| Prewarm mọi key | Allocation/GC/DB spike | Bounded hot-key prewarm |
| Soft/weak values thay capacity policy | Miss phụ thuộc GC, khó đoán | Bound size/weight |
| Chỉ nhìn GC pause trung bình | Không thấy p99/p99.9 hay stalls | GC histogram, JFR, trace |
| Chỉ nhìn Caffeine `estimatedSize()` | Không biết retained bytes | Heap profiler và weight |
| Xóa Redis L2, quên Caffeine L1 | JVM khác còn trả dữ liệu cũ | Fan-out/coherence/revision |
| Loader không có guarded put | Stale-fill sau eviction | Atomic generation/revision guard |
| Chỉ tăng `-Xmx` chữa stampede | Churn và DB load không giảm | Single-flight, load limiter |

## 16. Bài thực hành tổng hợp và tự đánh giá

**Mục tiêu:** lựa chọn giới hạn Caffeine L1 cho một Spring Boot service có Redis L2 sao cho giảm latency mà vẫn phù hợp ngân sách heap, GC và freshness.

### Phần bàn giao

1. Tạo `ProductCard` bất biến, key gồm tenant và product ID; giá trị đủ dùng cho một API.
2. Tạo workload có hot/warm/cold keys và 5% value lớn, chạy cùng dataset cho mọi cấu hình.
3. Chạy baseline không L1: đo Redis RTT, API p95/p99, DB QPS, heap after GC.
4. Thử Caffeine `maximumSize` 5.000/20.000/100.000; so hit rate và live heap.
5. Thử `maximumWeight` với weigher nhẹ; so kích thước ước lượng với heap dump.
6. Thử lưu DTO so với byte[]/JSON; đo retained heap, allocation per hit và codec CPU.
7. Tăng TTL churn và chạy preload có giới hạn; quan sát DB reads, GC pause và p99.
8. Scale-out 1, 4 rồi 8 JVM; ước lượng tổng RAM L1 và Redis GET tránh được.
9. Gây Redis timeout hoặc một JVM bỏ lỡ invalidation; xác minh không trả stale quá SLO.
10. Ép stale-fill: loader đọc rev11, writer commit rev12 + evict, loader cũ thử put; kiểm tra version guard.
11. Nêu capacity được chọn, memory headroom, tác động hit/GC/API latency và cách vận hành khi vượt ngân sách.

### Câu hỏi tự kiểm tra

- Shallow size, retained size và serialized size khác nhau như thế nào?
- Một record nhỏ có thể giữ object graph rất lớn ra sao?
- Vì sao JSON 1 KiB không bằng heap footprint 1 KiB?
- Nếu tám JVM cùng giữ hot set, tổng Caffeine L1 RAM thay đổi thế nào?
- `maximumSize` giới hạn entry count hay byte bộ nhớ?
- Khi nào `maximumWeight` hợp lý hơn `maximumSize`?
- Tại sao weigher không tự cập nhật khi mutate value sau `put`?
- Entry hết TTL có chắc GC đã thu hồi object ngay chưa?
- Live set lớn khác allocation churn cao như thế nào đối với GC?
- Vì sao lưu byte[] có thể tiết kiệm retained size nhưng tăng allocation trên hit path?
- p99 API tăng có đủ chứng minh GC là nguyên nhân không?
- Single-flight chống stampede có thay thế generation guard chống stale-fill không?
- Vì sao cache L1 có hit rate cao vẫn có thể vi phạm freshness SLO?
- Khi nào thêm 100 MiB Caffeine L1 là quyết định không đáng chi phí?

**Kết luận:** **Cache trong JVM** giúp giảm network RTT và tải Redis/DB nhưng phải giữ key, value, object graph và metadata trên heap của từng tiến trình. Không suy capacity từ JSON hoặc `maximumSize`: hãy đo **retained heap, allocation rate, GC, API p95/p99, hit/miss, Redis/DB QPS và độ mới**. Dùng `maximumSize` hoặc `maximumWeight`, TTL, admission và preload có giới hạn; tránh churn/stampede và kiểm soát invalidation/revision. Như vậy DATA_CACHING có thể giảm độ trễ và tải nguồn mà không đánh đổi tính đúng đắn, độ mới và ngân sách RAM.
