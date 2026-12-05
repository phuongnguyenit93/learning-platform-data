# Vì sao nhiều bản sao ứng dụng có cache cục bộ khác nhau

## 1. Cùng một ứng dụng không có nghĩa dùng chung một cache

Trong module **DATA_CACHING**, mục tiêu là dùng cache để giảm độ trễ và tải nguồn dữ liệu nhưng vẫn kiểm soát **độ mới, tính đúng đắn và dung lượng**. Khi phát triển trên máy cá nhân, ứng dụng Java thường chỉ chạy một tiến trình JVM; vì thế ta dễ hình thành trực giác rằng “cache của ứng dụng” là một kho dữ liệu duy nhất.

Khi triển khai thực tế, một dịch vụ Spring Boot có thể chạy **nhiều bản sao (replica)**: các JVM khác nhau trong nhiều process, container hoặc Kubernetes Pod. Mỗi JVM có vùng nhớ và đối tượng riêng. Một cache local như **Caffeine** lưu entry trong bộ nhớ của chính JVM đó, không tự chia sẻ map, heap hoặc thời điểm hết hạn với các JVM khác.

**Câu trả lời trực tiếp:** nhiều replica có cache cục bộ khác nhau vì mỗi replica thường là **một process JVM độc lập**, tạo **một cache instance và một tập entry riêng** khi khởi động. Việc chúng chạy cùng bytecode, cùng cấu hình và cùng truy cập một database **không làm bộ nhớ local trở thành bộ nhớ chung**.

Ví dụ một key `product:v3:t7:42`:

| Replica | Trạng thái trong Caffeine L1 | Kết quả |
| --- | --- | --- |
| JVM A | Đã nạp sản phẩm v1, TTL còn 15 giây | **HIT v1** |
| JVM B | Chưa từng đọc key | **MISS** rồi tải |
| JVM C | Đã nạp sản phẩm v2 từ nguồn mới hơn | **HIT v2** |
| JVM D | Key bị eviction vì vượt dung lượng | **MISS** dù TTL chưa hết |

Cả bốn instance có thể đang khỏe mạnh, dùng cùng code, mà vẫn có **hit rate, độ mới và bộ nhớ cache khác nhau**. Đó là đặc điểm tự nhiên của local cache, không nhất thiết là bug.

Điểm cần thiết kế là **có cho phép sự khác nhau đó hay không**, trong bao lâu và phải phối hợp như thế nào khi dữ liệu nguồn thay đổi.

## 2. Nhìn đúng các ranh giới: thread, object, JVM, Pod và cluster

Một mô hình triển khai:

~~~mermaid
flowchart LR
    U["Người dùng"] --> LB["Load balancer"]
    LB --> A["Pod A / JVM A"]
    LB --> B["Pod B / JVM B"]
    LB --> C["Pod C / JVM C"]
    A --> CA["Caffeine A / Heap A"]
    B --> CB["Caffeine B / Heap B"]
    C --> CC["Caffeine C / Heap C"]
    A --> R[("Redis dùng chung")]
    B --> R
    C --> R
    R --> D[("Nguồn dữ liệu chuẩn")]
~~~

Cần phân biệt các cấp:

| Cấp | Điều gì được chia sẻ? | Điều gì thường không được chia sẻ? |
| --- | --- | --- |
| **Nhiều thread trong một JVM** | Có thể cùng giữ tham chiếu tới một Caffeine `Cache` object | Không tự có transaction bao toàn bộ `get → load → put` nếu dùng thao tác rời |
| **Nhiều bean cùng một Spring ApplicationContext** | Có thể cùng truy cập một singleton cache manager/cache object | Không tự chia sẻ cache với ApplicationContext khác |
| **Hai JVM trên một máy** | Có thể dùng cùng hệ điều hành, địa chỉ máy, DB/Redis | Heap Java, static field và Caffeine object của từng process |
| **Hai container/Pod** | Có thể cùng image, cấu hình, mạng và source service | Heap, object graph, bộ nhớ Caffeine và trạng thái khởi động |
| **Nhiều replica sau load balancer** | Cùng tên dịch vụ và endpoint | Không cùng lịch sử request hoặc lịch sử cache fill |
| **Redis dùng chung** | Entry Redis được nhiều client truy cập qua mạng | Không tự làm các Caffeine L1 đồng bộ hoặc ngay lập tức invalidated |

Trong Java, một `static Map` hoặc `static Cache` là static **theo class được nạp bởi classloader trong JVM**, không phải static cho mọi JVM trên nhiều máy. Trong trường hợp nhiều classloader/ApplicationContext, việc chia sẻ còn phải xét phạm vi thực tế; không nên coi `static` là cơ chế phân tán.

Một Pod có thể chạy một hoặc nhiều container; câu hỏi quyết định ở đây không phải nhãn Pod mà là **đâu là JVM process giữ cache**. Hai JVM trên cùng host vẫn có cache tách biệt.

## 3. Tự tạo cache trong Spring Boot: singleton chỉ có nghĩa cục bộ

Xem một bean cấu hình cache:

~~~java
@Configuration
public class LocalCacheConfiguration {
    @Bean
    public Cache<String, ProductView> productLocalCache() {
        return Caffeine.newBuilder()
                .maximumSize(20_000)
                .expireAfterWrite(Duration.ofSeconds(30))
                .recordStats()
                .build();
    }
}
~~~

Trong một Spring ApplicationContext thông dụng, bean này có scope **singleton**, nên các component trong **cùng context** có thể dùng chung một instance nếu được inject đúng bean. Nhưng khi triển khai ba Spring Boot replica, mỗi replica tạo ApplicationContext riêng và gọi cấu hình trên để tạo object Caffeine riêng.

~~~text
Replica A:
    ApplicationContext A
        productLocalCache A -> {K1:v1, K2:v1}

Replica B:
    ApplicationContext B
        productLocalCache B -> {K2:v2, K3:v1}

Replica C:
    ApplicationContext C
        productLocalCache C -> {}
~~~

Sự khác biệt không liên quan đến việc tên bean có giống nhau không. Tên `productLocalCache` chỉ giúp Spring quản lý object trong phạm vi context của nó; không tạo cơ chế chia sẻ qua socket/mạng.

**Điểm dễ nhầm:** sử dụng `ConcurrentHashMap`, `synchronized`, `ReentrantLock` hoặc Caffeine thread-safe chỉ giải quyết **truy cập đồng thời trong phạm vi object đó**. Nó không biến cấu trúc dữ liệu trong heap A thành dữ liệu có thể đọc trực tiếp từ heap B.

## 4. Timeline: cùng key, kết quả khác nhau mà không có exception

Giả sử database ban đầu lưu sản phẩm 42 ở **version 7**, hai replica đều đang có Caffeine L1.

~~~mermaid
sequenceDiagram
    autonumber
    participant U as Người dùng
    participant LB as Load balancer
    participant A as JVM A / L1 A
    participant B as JVM B / L1 B
    participant DB as Database
    U->>LB: GET /products/42
    LB->>A: Định tuyến A
    A->>DB: Load product 42
    DB-->>A: Version 7
    A-->>U: Trả v7; cache local A = v7
    U->>LB: GET /products/42
    LB->>B: Định tuyến B
    B->>DB: Load product 42
    DB-->>B: Version 7
    B-->>U: Trả v7; cache local B = v7
    Note over DB: Writer commit version 8
    U->>LB: GET /products/42
    LB->>A: Định tuyến A
    A-->>U: L1 A HIT v7
    U->>LB: GET /products/42
    LB->>B: Định tuyến B
    B-->>U: L1 B HIT v7 hoặc phiên bản mới nếu đã invalidated
~~~

Nếu event invalidation chỉ đến A, A có thể load version 8 ở lượt đọc sau, còn B vẫn giữ version 7 cho đến khi TTL, eviction, restart hoặc một sự kiện hợp lệ khác làm nó mất entry.

**Không có exception không có nghĩa dữ liệu nhất quán.** Hai endpoint cùng phục vụ thành công HTTP 200 nhưng trả bản sao ở các version khác nhau.

Cần đánh giá theo **hợp đồng dữ liệu**:

- Danh sách gợi ý sản phẩm có thể cho phép chậm hội tụ vài chục giây.
- Cấu hình feature flag quan trọng có thể yêu cầu lan truyền trong vài giây hoặc có version.
- Quyền truy cập vừa bị thu hồi không nên được xác thực dựa vào bản sao L1 cũ không được kiểm soát.
- Chốt giá, số dư, giữ hàng cần kiểm tra/lệnh nguyên tử tại nguồn có thẩm quyền.

## 5. Vì sao lịch sử request tạo các hot set khác nhau?

Cache local được làm nóng chủ yếu bởi **những key mà chính replica đó đọc**. Nếu load balancer phân phối request theo round-robin, least-connections, hashing, zone affinity hoặc sticky session, mỗi instance có thể thấy một tập request khác nhau.

Ví dụ trong 60 giây:

| Key / request | Replica A | Replica B | Replica C |
| --- | ---: | ---: | ---: |
| `product:42` | 400 lần | 120 lần | 20 lần |
| `product:99` | 30 lần | 300 lần | 50 lần |
| `product:123` | 0 | 0 | 140 lần |
| `product:777` | 200 lần | 0 | 0 |

Trong bối cảnh đó, A có thể giữ `product:777` trong L1; B và C vẫn miss. Sau khi Pod A bị thay thế hoặc load balancer thay thuật toán định tuyến, lưu lượng của key này có thể chuyển qua một JVM chưa có entry.

**Sticky session** không biến local cache thành shared cache. Nó có thể tăng locality cho một người dùng trong thời gian họ được đưa tới cùng instance, nhưng failover, autoscaling và session migration vẫn khiến cache miss. Sticky routing cũng có đánh đổi về cân bằng tải và hành vi khi node lỗi; không nên dùng nó như cơ chế bảo đảm nhất quán dữ liệu.

Một key cực nóng có thể hiện diện ở tất cả instance; một key trung bình có thể chỉ tồn tại ở một vài instance. Vì vậy hit rate theo instance thường khác nhau, đặc biệt ngay sau rollout.

## 6. Hai replica có thể đặt TTL giống nhau nhưng hết hạn khác thời điểm

Giả sử cấu hình `expireAfterWrite(30s)` trên mọi Caffeine instance. TTL đếm từ **thời điểm entry được ghi hoặc cập nhật theo policy**, không từ một lịch hết hạn toàn cụm.

~~~text
10:00:00  JVM A load K=v7, TTL 30 giây -> hết hạn logic 10:00:30.
10:00:12  JVM B load K=v7, TTL 30 giây -> hết hạn logic 10:00:42.
10:00:20  Database commit K=v8; chưa có invalidation tới cả hai JVM.
10:00:31  JVM A miss, đọc version 8 và cache lại.
10:00:35  JVM B vẫn hit version 7.
10:00:43  JVM B mới miss và có cơ hội đọc version 8.
~~~

**Cùng TTL không tạo cùng thời điểm hết hạn.** Với Caffeine, expiration thường được áp dụng khi có thao tác cache và maintenance; không cần hình dung mọi entry đều bị xóa vật lý chính xác tại mili-giây hết TTL. Giá trị đã quá thời hạn sẽ không còn được coi là hợp lệ theo semantics của policy dù cleanup vật lý có thể tới sau.

Các yếu tố tạo trạng thái khác nhau:

- `expireAfterWrite` so với `expireAfterAccess` hoặc `refreshAfterWrite`: truy cập/refresh tác động vòng đời theo những cách khác nhau.
- **Admission/eviction**: `maximumSize`, `maximumWeight` và phân bố traffic làm mỗi instance giữ entry khác nhau.
- **GC pause/CPU pressure**: request và tác vụ refresh có thể bị trễ, nhưng không vì vậy biến TTL thành đồng hồ chung.
- **Clock/time source**: thư viện dùng cơ chế thời gian phù hợp trong process; không thể lấy TTL local làm chứng cứ cho nguồn dữ liệu đã đổi lúc nào.
- **Refresh failure**: một JVM refresh thành công trong khi JVM khác gặp timeout.

Trong cache nhiều tầng, L1 còn có thể nạp lại một bản sao cũ từ Redis L2. **TTL L1 ngắn không tự bảo đảm dữ liệu mới hơn TTL L1** nếu L2 hoặc nguồn đọc phía sau vẫn trả bản cũ.

## 7. Eviction và dung lượng cũng là quyết định riêng của từng JVM

Ví dụ ba Pod có cùng Caffeine `maximumSize(10_000)` nhưng điều kiện khác nhau:

- A nhận nhiều request danh mục sản phẩm nóng.
- B chạy thêm tác vụ export quét hàng chục nghìn key ít lặp lại.
- C mới restart, cache còn trống.

Khi tới giới hạn, mỗi cache quyết định admission/eviction dựa trên **tần suất truy cập và trạng thái của chính nó**. B có thể đã loại `product:42` trong khi A giữ. C chưa có entry nào dù nguồn chuẩn vẫn sẵn sàng.

### Memory nhân theo số replica

Giả sử tập entry L1 chiếm trung bình **100 MiB payload** mỗi JVM. Với 12 replica:

\[
12 \times 100 = 1{,}200\ \mathrm{MiB}
\]

chỉ cho payload được giữ trong các JVM, chưa tính key, object headers, metadata Caffeine, serializer buffers, các bản sao trung gian và **heap headroom**. Redis L2 nếu có vẫn giữ một tập bản sao khác.

Nếu autoscale từ 12 lên 30 JVM và traffic làm nóng tương tự, tổng bản sao local có thể tăng gần tỷ lệ số instance. Vì vậy **chi phí cache local không phải chi phí một lần trên toàn hệ thống**.

`maximumSize(10_000)` giới hạn số entry theo policy, **không** đồng nghĩa giới hạn heap theo 10.000 × một kích thước cố định. Nếu value kích thước rất khác nhau, xem xét `maximumWeight` và `weigher` cùng đo GC/heap thực tế.

## 8. An toàn luồng trong JVM khác với tính nhất quán giữa các replica

Một Caffeine cache được dùng đúng API có semantics **thread-safe** cho các thao tác được hỗ trợ. Ví dụ:

~~~java
ProductView readLocal(String key) {
    return cache.get(key, repository::load);
}
~~~

`Cache.get(key, mappingFunction)` phối hợp việc nạp một key khi miss trong **cùng cache instance**. Các request đồng thời trên cùng JVM có thể dùng chung kết quả một lần load thay vì mỗi request tải nguồn.

Nhưng:

1. JVM A và JVM B có **hai object cache khác nhau**; cả hai có thể cùng miss và load cùng key.
2. `synchronized` trên service/lock object của JVM A không khóa thread ở JVM B.
3. `@Cacheable(sync = true)` có ngữ nghĩa phụ thuộc **cache provider**, không tự tạo distributed lock chỉ vì annotation xuất hiện ở cùng class trên nhiều node.
4. Một lần nạp duy nhất không chứng minh kết quả là phiên bản mới nhất: database có thể commit khi loader đang chạy, hoặc invalidation có thể đến trước SET cũ.

Khi nhiều JVM cùng miss một key rất nóng, đó có thể là **cache stampede giữa các instance**. Cần phân biệt điều phối **trong JVM** (Caffeine atomic loader) với điều phối **trên toàn cụm** (lease/coordination được thiết kế nếu cần). Đừng đưa distributed lock vào mọi code path nếu đo lường cho thấy local coalescing đã đủ; cũng đừng hứa local lock sẽ bảo vệ database khi scale ra hàng chục replica.

## 9. Spring Cache: cùng cacheName không phải cùng bộ nhớ

Spring Cache cho phép viết:

~~~java
@Service
public class ProductQueryService {
    private final ProductRepository repository;

    public ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productById",
        key = "#tenantId + ':' + #productId",
        sync = true
    )
    public ProductView find(String tenantId, long productId) {
        return repository.load(tenantId, productId);
    }
}
~~~

Nếu **CacheManager** phía sau là Caffeine local và mỗi replica tự tạo manager, cùng `cacheNames = "productById"` vẫn chỉ định danh cache tên `productById` **trong manager/JVM của replica đó**. Spring không tự phát sự kiện xóa cache sang các manager Caffeine trên node khác.

Nếu CacheManager phía sau là **RedisCacheManager** cùng kết nối tới một namespace Redis dùng chung, các replica có thể tra cùng entry Redis. Tuy nhiên các chi tiết **prefix, serializer, TTL, key dimensions và version schema** phải trùng nhau; cùng cache name nhưng cấu hình khác có thể dẫn tới key không tương thích hoặc dữ liệu bị đọc sai.

| Cấu hình | Entry ở đâu? | Node A ghi cache, B có đọc được ngay entry đó không? |
| --- | --- | --- |
| CaffeineCacheManager trên mỗi JVM | Heap local A/B | **Không tự động** |
| RedisCacheManager cùng Redis namespace | Redis chia sẻ | Có thể, theo semantics và kết nối Redis |
| Caffeine L1 + Redis L2 thông qua adapter tự thiết kế | L1 local + L2 shared | L2 chia sẻ; L1 vẫn độc lập và cần invalidation |
| CompositeCacheManager chọn manager theo tên | Backend của manager được chọn | **Không mặc nhiên** là lookup tuần tự L1 → L2 |

Trong mô hình proxy Spring thông dụng, **self-invocation** gọi phương thức `@Cacheable` trực tiếp từ chính bean có thể bỏ qua caching advice; đây là một yếu tố cần kiểm tra nếu metric giữa các instance khác thường.

## 10. Redis dùng chung: giải quyết chia sẻ value, chưa giải quyết mọi độ mới

Một phương án đơn giản cho dịch vụ đa replica là dùng Redis như cache dùng chung:

~~~mermaid
flowchart LR
    A["App JVM A"] --> R[("Redis shared cache")]
    B["App JVM B"] --> R
    C["App JVM C"] --> R
    R -->|"MISS"| D[("Database / source service")]
~~~

Ưu điểm:

- Một entry được A ghi vào Redis có thể được B và C đọc theo cùng key/serializer.
- Tăng số app replica không nhân số entry Redis theo cùng cách nhân bản trong Caffeine.
- Invalidation `DEL` tại Redis có tác động lên entry Redis chia sẻ.
- Có thể cấu hình Redis TTL, memory budget, eviction và giám sát chung.

Đánh đổi:

- Mỗi hit cần **network round trip** và có chi phí serialize/deserialize; độ trễ có thể cao hơn cache local.
- Redis là phụ thuộc cần thiết kế HA, timeout, failover và bảo vệ khi Redis outage.
- Không phải mọi lần Redis `GET` đều từ nguồn có độ mới mạnh; bản sao có thể stale theo TTL/invalidation/replica lag.
- `GET Redis → DB load → SET Redis` **không phải transaction**, dù từng lệnh GET/SET có tính nguyên tử tại Redis.
- Nếu nhiều instance cùng miss, vẫn có thể tạo **duplicate source load** trước khi Redis có giá trị.

Redis shared cache giải quyết bài toán **nơi lưu bản sao**; muốn thay đổi các bảo đảm về nhất quán, concurrent loading và độ mới phải thiết kế riêng.

## 11. Kiến trúc hai tầng L1 Caffeine + L2 Redis

Khi hot set nhỏ, nhiều GET Redis có thể tốn round trip đáng kể. Một kiến trúc đa tầng:

~~~mermaid
sequenceDiagram
    participant U as Request
    participant A as JVM A / Caffeine L1
    participant R as Redis L2
    participant D as Nguồn chuẩn
    U->>A: GET product 42
    A->>A: L1 lookup
    Note over A: Nếu L1 HIT thì trả ngay
    A->>R: L1 MISS: GET shared key
    R-->>A: L2 HIT hoặc MISS
    opt L2 MISS
        A->>D: Load từ nguồn
        D-->>A: Value + version
        A->>R: SET value với TTL
    end
    A->>A: Promote value lên L1
    A-->>U: Trả kết quả
~~~

Lợi ích là **L1 hit tránh kết nối Redis**. Nhưng mỗi JVM vẫn tự quản lý L1, và giá trị Redis được promote từ L2 có thể mang **độ cũ vốn đã tồn tại trong L2**. Nói cách khác, thêm tầng không làm dữ liệu tự mới hơn.

### Những quy tắc phải ghi rõ

- **Read path:** L1 → L2 → nguồn chuẩn, xử lý FOUND, NOT_FOUND và lỗi riêng.
- **Write/publish path:** nguồn commit trước; invalidation hoặc cập nhật theo version trên các tầng liên quan.
- **TTL và logical expiry:** khi promote một entry từ L2 sang L1, không được vô tình gia hạn thời gian hợp lệ tối đa vượt hợp đồng.
- **Cache key:** tenant, locale, schema version và các chiều ảnh hưởng kết quả phải đủ.
- **In-flight loads:** có single-flight local; liệu nhiều JVM cần thêm điều phối phân tán không?
- **Failure mode:** khi Redis timeout, có đọc thẳng DB, trả stale có giới hạn, hay trả lỗi?
- **Dữ liệu nhạy cảm:** auth/permission không được bỏ qua chỉ vì có cache hit.

Trong Spring, việc có cùng lúc `CaffeineCacheManager` và `RedisCacheManager` **không tự động tạo một cache L1 → L2**. Cần một adapter/cache service rõ semantics hoặc thư viện đa tầng được kiểm chứng. `CompositeCacheManager` thông thường chọn cache theo tên từ các manager, chứ không mặc nhiên phối hợp GET/PUT/EVICT ở mọi tier.

## 12. Ví dụ Java: L1 của từng JVM vẫn phải đọc cùng L2

Một cache service có thể nạp local theo key và fallback Redis/nguồn:

~~~java
public final class ProductReadService {
    private final ProductRepository repository;
    private final RedisTemplate<String, ProductSnapshot> redis;
    private final Cache<String, ProductSnapshot> local =
            Caffeine.newBuilder()
                    .maximumSize(10_000)
                    .expireAfterWrite(Duration.ofSeconds(20))
                    .recordStats()
                    .build();

    public ProductReadService(
            ProductRepository repository,
            RedisTemplate<String, ProductSnapshot> redis) {
        this.repository = repository;
        this.redis = redis;
    }

    public ProductSnapshot get(String tenantId, long productId) {
        String key = "product:v3:" + tenantId + ":" + productId;
        return local.get(key, k -> loadFromSharedThenSource(k, tenantId, productId));
    }

    private ProductSnapshot loadFromSharedThenSource(
            String key, String tenantId, long productId) {
        ProductSnapshot shared = redis.opsForValue().get(key);
        if (shared != null) {
            return shared;
        }
        ProductSnapshot source = repository.findSnapshot(tenantId, productId)
                .orElse(null);
        if (source != null) {
            redis.opsForValue().set(key, source, Duration.ofMinutes(2));
        }
        return source;
    }

    public void invalidateLocal(String tenantId, long productId) {
        local.invalidate("product:v3:" + tenantId + ":" + productId);
    }
}
~~~

**Đây là ví dụ giáo dục, chưa phải triển khai production đầy đủ.** Nó làm rõ `local` thuộc **mỗi object của service**, thường mỗi bean trên mỗi JVM có cache riêng. Nếu A gọi `invalidateLocal`, B **không hề biết** trừ khi có cơ chế thông báo độc lập.

Những hạn chế kỹ thuật quan trọng:

1. `Caffeine.get(key, loader)` chỉ phối hợp loader của **cùng cache instance**; hai JVM có thể đồng thời miss Redis và truy vấn nguồn.
2. Caffeine không cache kết quả `null` của loader như entry thường; key không tồn tại có thể liên tục chạm nguồn. Nếu cần negative caching, dùng kiểu `FOUND / NOT_FOUND` rõ ràng với TTL phù hợp.
3. L1 có TTL 20 giây, Redis có TTL 2 phút, nhưng `shared` có thể đã cũ trước lúc được promote vào L1.
4. Redis hoặc DB có thể lỗi/timeout. Code chưa phân biệt fail-open/fail-closed, giới hạn fallback QPS, circuit breaker hay stale policy.
5. Các object giá trị nên được xem như **immutable snapshot**; nếu caller sửa một object lấy từ Caffeine trực tiếp, những request sau ở cùng JVM có thể quan sát trạng thái bị thay đổi ngoài ý muốn.
6. `ProductSnapshot` cần version/expiry nếu phải bảo vệ chống stale resurrection, và serializer phải tương thích giữa các instance.
7. `maximumSize` giới hạn entry, không giới hạn toàn bộ byte thực trong heap; cần sizing/observability.

Không nên chỉ copy đoạn code rồi kết luận “có Redis là đã đồng bộ cả hai cache”.

## 13. Cập nhật dữ liệu: vì sao xóa Redis không xóa được Caffeine ở replica khác?

Giả sử dữ liệu ban đầu ở version 7 và có **L1 tại A, B** cùng **L2 Redis**.

~~~mermaid
sequenceDiagram
    autonumber
    participant W as Writer / JVM A
    participant D as Nguồn chuẩn
    participant R as Redis L2
    participant A as Caffeine L1 A
    participant B as Caffeine L1 B
    W->>D: UPDATE product 42 thành v8
    D-->>W: COMMIT v8
    W->>R: DEL product 42
    W->>A: INVALIDATE local 42
    Note over B: JVM B không nhận thông báo
    B->>B: GET 42 -> HIT v7
    Note over B: Redis đã xóa cũng không giúp vì B không hỏi Redis
~~~

**Vấn đề cốt lõi:** khi B hit L1, request **không đi qua Redis**. Vì vậy thao tác DEL Redis không thể được dùng làm tín hiệu rằng mọi bản sao trong các heap khác đã biến mất.

Một giao thức invalidation cần xác định:

- **Sự kiện xảy ra sau commit:** transaction thất bại không được khiến hệ thống tưởng cập nhật đã có hiệu lực.
- **Định danh key đúng:** product 42 có thể còn xuất hiện trong kết quả danh sách, cache tìm kiếm, giá theo locale và các bản sao derived khác.
- **Fanout:** phải thông báo tới những L1 có khả năng giữ key, hoặc dùng cơ chế giảm thời gian sống/kiểm tra version phù hợp.
- **Thứ tự, mất/lặp sự kiện:** event có thể đến trễ, đảo thứ tự hoặc thất lạc; handler cần idempotent và có version/generation nếu cần.
- **Process mới/đang offline:** subscriber không ở trạng thái nhận event khi nghỉ/restart phải có cơ chế hồi phục chính sách nhất quán.
- **Quan sát:** đo thời gian từ DB commit tới khi các replica dừng trả version cũ, không chỉ đo số thông điệp gửi thành công.

**Lưu ý:** Redis Pub/Sub theo kiểu thông thường không lưu bền và replay các thông báo đã phát cho subscriber vắng mặt. Nếu điều kiện nghiệp vụ cần tránh mất invalidation, cân nhắc event log bền, outbox, versioning hoặc cơ chế reconciliation; ngay cả khi dùng hạ tầng sự kiện bền cũng cần thiết kế xử lý consumer lag.

## 14. Các chiến lược đồng bộ L1 giữa nhiều replica

| Chiến lược | Cách hoạt động | Ưu điểm | Giới hạn |
| --- | --- | --- | --- |
| **TTL L1 ngắn** | Mỗi cache tự cho entry hết hạn | Ít hạ tầng, hội tụ dần | Không bảo đảm tức thời; đọc L2 stale có thể làm cũ kéo dài |
| **Invalidation fanout** | Sau commit, gửi thông điệp xóa tới các JVM | Giảm cửa sổ stale khi thông điệp đến đủ | Delivery/ordering/subscriber outage, chi phí sự kiện |
| **Phiên bản/generation** | Gắn version và chỉ sử dụng bản phù hợp mốc có thẩm quyền | Tránh một số stale write, dễ giám sát | Phải có nguồn/version đáng tin và cách kiểm tra hiện hành |
| **Cache L2-only** | Không giữ L1 cho dữ liệu nhạy độ mới | Một chỗ invalidation cache tập trung | Network round trip trên mỗi hit |
| **Read-through phiên bản** | L1 cần kiểm tra version/epoch từ nơi chung theo quy tắc | Có thể giảm chênh lệch giữa replica | Kiểm tra liên tục mất lợi ích L1, metadata cũng có thể stale |
| **Đọc có thẩm quyền cho quyết định** | Lệnh nghiệp vụ kiểm tra tại DB/service sở hữu | Giữ bất biến quyết định | Độ trễ/chi phí nguồn cao hơn |

Trong ứng dụng thực, có thể kết hợp **TTL ngắn làm giới hạn dự phòng**, event invalidation để đẩy nhanh hội tụ và **version** để bảo vệ khỏi event/loader lỗi thời. Nhưng phải kiểm tra liệu TTL thật sự tạo được upper bound độ cũ; nếu L1 được nạp lại từ L2 đã stale, một TTL L1 riêng không đủ.

**Không có một chiến lược tối ưu cho mọi dữ liệu.** Dữ liệu gợi ý có thể chấp nhận eventual consistency; quyết định cấp quyền hay tiền có thể cần kiểm tra nguồn mạnh hơn thay vì thêm cơ chế đồng bộ cache phức tạp.

## 15. Race khó thấy: loader cũ có thể ghi lại bản sao vừa bị xóa

Có một race nguy hiểm ngay cả khi sự kiện invalidation được gửi đầy đủ:

~~~text
T0: JVM A MISS product 42, bắt đầu đọc nguồn.
T1: A nhận product 42 phiên bản v7 nhưng chưa SET cache.
T2: JVM B cập nhật DB lên v8 và COMMIT.
T3: B DEL Redis key, gửi invalidation L1.
T4: A tiếp tục SET Redis key = v7.
T5: JVM C MISS L1 rồi GET Redis; đọc được v7.
~~~

Đây là **stale resurrection**: bản sao cũ quay lại **sau khi** đã xóa. Việc từng `SET` ở Redis nguyên tử không làm chuỗi đọc nguồn–ghi cache nguyên tử. Token-safe release của distributed lock cũng không tự ngăn một worker quá lease SET bản cũ.

~~~mermaid
sequenceDiagram
    participant A as Loader A
    participant DB as Source
    participant B as Writer B
    participant R as Redis
    A->>DB: Load 42
    DB-->>A: v7
    B->>DB: Commit v8
    B->>R: DEL 42
    A->>R: SET 42 = v7
    Note over R: Cache phục vụ lại v7 sau khi đã invalidate
~~~

Những phương án cần cân nhắc theo mức nhất quán:

1. **Conditional publish theo source version:** nơi nhận cache không chấp nhận kết quả cũ hơn version/epoch đã được biết theo cơ chế đáng tin.
2. **Namespace generation:** cập nhật con trỏ active theo version tăng đơn điệu; loader cũ chỉ ghi vào generation cũ, không được rollback pointer.
3. **Đảm bảo đọc nguồn phù hợp:** source replica lag có thể cho dữ liệu v7 ngay cả sau commit v8; khi cần phải đọc source có thẩm quyền/nhất quán hơn.
4. **Giảm cửa sổ stale bằng TTL/invalidation:** phù hợp dữ liệu cho phép eventual consistency, nhưng không thay thế bảo đảm mạnh khi quyết định quan trọng.
5. **Giao dịch nghiệp vụ ở nguồn:** cache không được là nơi phê duyệt giữ hàng, rút tiền hay quyền khi invariant phải giữ ngay thời điểm commit.

Chỉ thêm trường `version` vào DTO không tự bảo vệ: thao tác ghi cache hoặc đọc phải **thực sự kiểm tra version**, và kiểm tra đó cần không bị race với việc ghi.

## 16. Read-your-writes và trải nghiệm “lúc mới lúc cũ” sau load balancing

Một người dùng cập nhật tên sản phẩm qua replica A rồi ngay sau đó GET được load balancer đưa tới replica B. Nếu B còn cache v7, người dùng có thể thấy tên cũ dù request ghi đã trả thành công.

Đó là vấn đề **read-your-writes**: sau khi người dùng tự thay đổi một giá trị, họ kỳ vọng đọc lại thấy ít nhất phiên bản vừa ghi.

~~~text
Client -> JVM A: PUT /products/42, commit v8, trả 200.
Client -> JVM B: GET /products/42.
JVM B: L1 HIT v7, trả dữ liệu cũ.
~~~

Một vài lựa chọn:

- **Bypass L1 trên lần đọc phải mới**, có điều kiện dựa trên version đã trả cho client hoặc thao tác đang thực hiện.
- **Trả version/ETag trong response**, cho đường đọc kiểm tra phiên bản tối thiểu khi hợp đồng yêu cầu.
- **Evict đa instance có xác nhận**, nếu có thể bảo đảm delivery/latency theo SLA; cần xử lý mất kết nối.
- **Đọc có thẩm quyền sau thao tác ghi**, hoặc chọn một read model đảm bảo phiên bản tối thiểu.
- **Cho eventual consistency** nếu hợp đồng API/UI chấp nhận, hiển thị trạng thái cập nhật và giải thích độ trễ.

**Sticky routing** tới A có thể che bớt hiện tượng trong điều kiện bình thường nhưng không thay thế bảo đảm read-your-writes: A cũng có thể giữ bản cũ nếu invalidation sai, và session có thể chuyển node sau failover.

## 17. Cache penetration, negative caching và bảo mật giữa các replica

Một key **không tồn tại** có thể liên tục MISS trên từng JVM. Nếu A cache kết quả NOT_FOUND còn B không, cùng một đường dẫn có thể khiến A trả nhanh 404, B phải truy vấn DB. Nếu ID được tạo giữa chừng, A có thể tiếp tục trả **negative cache cũ** trong TTL.

Phân biệt ba kết quả:

~~~text
MISS        -> Chưa có thông tin trong cache, phải kiểm tra nguồn.
FOUND(v8)   -> Có bản sao, kèm metadata độ mới.
NOT_FOUND   -> Nguồn đủ tin cậy đã xác minh không tồn tại trong phạm vi key.
~~~

Không đồng nhất `null` với cả **MISS**, **NOT_FOUND**, **timeout** và **không có quyền**. Chỉ cache kết quả âm khi nguồn đáng tin xác nhận vắng mặt; đặt TTL ngắn và invalidation khi bản ghi được tạo.

### Phân vùng cache key và dữ liệu nhiều tenant

Ví dụ một tổ chức SaaS có tenant t7 và t8 cùng sản phẩm ID=42. Nếu cache key chỉ là `product:42`, cả local cache lẫn Redis có thể trả bản sao của tenant khác. Đây là lỗi thiết kế key, không chỉ lỗi “các replica không đồng bộ”.

Nên định nghĩa rõ các chiều có ảnh hưởng kết quả:

~~~text
product:v3:tenant:t7:locale:vi-VN:id:42
product:v3:tenant:t8:locale:vi-VN:id:42
~~~

Nếu kết quả phụ thuộc quyền người gọi, kiểm tra quyền tại đúng đường thực thi; không coi cache hit là bằng chứng caller có quyền. Không ghi token/mật khẩu hoặc input nhạy cảm trực tiếp vào cache key/log.

Có hệ thống cố ý trả 404 để che sự tồn tại của tài nguyên khi người gọi không có quyền. **Không được mặc định cache 404 đó toàn cục dưới dạng NOT_FOUND**, vì người có quyền có thể thấy sai hoặc bị lộ thông tin qua sự khác biệt đáp ứng.

## 18. Autoscaling, rollout và cold start khiến các cache càng khác nhau

Một cụm có 8 JVM đang phục vụ bình thường, mỗi JVM có Caffeine đã warm. Autoscaler tăng lên 16 JVM:

- Tám JVM mới có **cache trống** khi khởi động.
- Request chuyển dần sang node mới có thể làm **L1 miss rate** tăng đột biến.
- Nếu Redis L2 đã nóng, miss L1 chỉ làm Redis GET tăng; nếu Redis cũng cold hoặc hết TTL, nguồn chuẩn có thể bị tải lớn.
- Khi Pod bị terminate, mọi entry L1 của nó mất đi, không được “chuyển bộ nhớ” sang Pod thay thế.
- Nhiều JVM cùng khởi động có thể tự chạy warm-up trùng dataset nếu code `@PostConstruct` hoặc `@Scheduled` không có điều phối.

~~~mermaid
flowchart LR
    L["Load balancer"] --> O["8 JVM cũ: L1 đã warm"]
    L --> N["8 JVM mới: L1 cold"]
    O -->|"HIT phần lớn hot keys"| U["Trả nhanh"]
    N -->|"MISS"| R[("Redis L2")]
    R -->|"MISS"| D[("Nguồn chuẩn")]
    D --> W["Cold-start load burst"]
~~~

Để giảm cold-start surge:

1. **Không tự làm nóng toàn bộ catalog trong mỗi JVM**; ưu tiên L2 Redis dùng chung warm trước, sau đó L1 nạp một hot subset thực sự cần thiết.
2. Dùng **giới hạn concurrency/QPS**, batch nhỏ và backoff, tránh mọi node đọc DB cùng lúc.
3. Chọn **readiness/warm-up policy** hợp lý: không bắt Pod không đủ điều kiện phục vụ nhận toàn bộ traffic khi chưa sẵn sàng, nhưng cũng không để warm-up kéo dài làm rollout kẹt vĩnh viễn.
4. Dùng **Caffeine atomic loader/single-flight local**; khi Redis L2 cold trên toàn cụm, cân nhắc điều phối nguồn khi số liệu cho thấy trùng tải lớn.
5. **TTL jitter** có thể giảm hết hạn đồng loạt của nhiều key được tạo cùng một đợt; không thay thế việc gom miss trên một key.
6. Giám sát hit rate theo tuổi Pod, source QPS, Redis QPS, request p95/p99 khi scale out/in.

Đặt nguồn có đủ capacity và kiểm thử rollout/mất Redis. Một cache local tốt phải giúp hệ thống nhanh hơn **cả trong vận hành động**, không chỉ khi một JVM benchmark đã được warm từ trước.

## 19. Đo đúng lợi ích và chi phí khi có nhiều local cache

Đừng nhìn một hit rate tổng duy nhất rồi kết luận tất cả replica giống nhau.

| Chỉ số | Cách đọc đúng | Vì sao quan trọng |
| --- | --- | --- |
| L1 hit/miss theo instance | Phân biệt JVM mới/cũ, traffic khác nhau | Locality và cold start khác nhau |
| L2 conditional hit rate | Tính trên **những request đã miss L1** | Không nhầm với Redis hit rate trên toàn traffic |
| Local cache size/weight/evictions | Theo từng JVM; tổng byte × replica count | Bộ nhớ và cache pollution |
| GC pause, heap occupancy | Theo Pod/instance | L1 tăng pressure lên heap |
| Source QPS và duplicate loads | Cùng key từ nhiều JVM miss có trùng không? | Bảo vệ database khỏi stampede |
| Redis GET/SET/DEL QPS | Có giảm round trip nhờ L1 không? | Đo lợi ích trực tiếp của L1 |
| Invalidation latency | Từ commit đến khi mọi replica hội tụ | Kiểm soát stale reads |
| Version mismatch/stale-read count | L1 A khác L1 B/L2/nguồn bao lâu? | Phát hiện sai độ mới |
| API p50/p95/p99 theo instance | Bắt tail latency và phân bố không đều | Không để mean đẹp che node chậm |
| Error/timeout/fallback QPS | Khi Redis/DB lỗi, tải có dồn không? | Resilience và cost |

### Vì sao không được lấy trung bình đơn giản hit rate mỗi JVM?

Giả sử:

| Replica | Request | Local hits | Hit rate |
| --- | ---: | ---: | ---: |
| A | 9.000 | 8.100 | 90% |
| B | 1.000 | 100 | 10% |

Trung bình đơn giản của 90% và 10% là **50%**, nhưng hit rate thực của cả hai trên **10.000 request** là:

\[
\frac{8{,}100+100}{9{,}000+1{,}000}=82\%.
\]

Vì vậy tỷ lệ tổng phải được tính từ **tổng số lượt hit và tổng số lookup**, không phải trung bình các tỷ lệ khi traffic không đều. Đồng thời vẫn phải hiển thị các instance có hit rate thấp để phát hiện cold start, skew hoặc lỗi cấu hình.

### Mô hình tải khi thêm L1

Đặt \(\lambda\) là request rate tổng, \(h_1\) là L1 hit rate trên toàn traffic, \(h_2\) là L2 hit rate **có điều kiện** trên các request miss L1. Trong mô hình đơn giản:

\[
Q_{\mathrm{Redis}}\approx\lambda(1-h_1)
\]

\[
Q_{\mathrm{source}}\approx\lambda(1-h_1)(1-h_2).
\]

Ví dụ **10.000 request/s**, \(h_1=0,8\), \(h_2=0,9\): dự kiến khoảng **2.000 Redis lookups/s** và **200 source lookups/s** nếu mỗi miss tương ứng một lookup, không có coalescing, retry hoặc lỗi. Đây là phép tính lý tưởng để lập ngân sách, không phải cam kết production.

## 20. Kiểm thử đa instance để tái hiện sự khác nhau

### A. Hai JVM chạy cùng code nhưng cache độc lập

1. Chạy hai process Spring Boot A và B với **CaffeineCacheManager**; cùng key K, cùng database.
2. Chỉ gửi GET K tới A; kiểm tra A load một lần và có HIT ở lượt sau.
3. Gửi GET K lần đầu tới B; B vẫn có **MISS** và loader được gọi dù A đã HIT.
4. Xác nhận không chia sẻ `static` field/heap giữa hai process.
5. Lặp với CacheManager trỏ về **cùng Redis namespace** để thấy khác biệt của shared value.

### B. TTL local hết hạn lệch nhau

1. Nạp K vào A, chờ theo thời gian kiểm thử có kiểm soát rồi nạp K vào B.
2. Cho source cập nhật version.
3. Không gửi invalidation, quan sát A và B hết TTL ở thời điểm khác nhau.
4. Kiểm tra B có thể vẫn trả version cũ trong khi A đã nạp version mới.

### C. Invalidation mất trên một replica

1. A và B đều cache v7.
2. Writer commit v8, xóa L2, phát invalidation.
3. Giả lập B mất event; A nhận event đầy đủ.
4. Xác minh B còn HIT v7 cho tới cơ chế dự phòng (TTL/version/reconciliation).
5. Đánh giá hành vi theo ngân sách độ cũ nghiệp vụ; không chỉ kiểm tra HTTP 200.

### D. Race stale resurrection

1. Loader trên A đọc v7, tạm dừng trước lúc SET Redis hoặc promote.
2. Writer commit v8, invalidation cả L1/L2.
3. Loader B đọc v8 và ghi cache mới.
4. Thả A: kiểm tra cơ chế conditional publish/version chặn v7 nếu yêu cầu.
5. Nếu chưa có cơ chế, ghi nhận stale write là **lỗi thiết kế cần giải quyết**.

### E. Rollout và autoscaling

1. Warm 4 JVM với lưu lượng bình thường.
2. Scale lên 8 JVM trong lúc hot key requests tiếp tục.
3. Quan sát Redis GET, source QPS, L1 hit rate theo tuổi Pod và API p99.
4. Lặp khi Redis L2 cold hoặc có fault timeout; kiểm tra có bùng tải xuống DB không.
5. Thử warm subset, rate limiter và single-flight rồi so baseline.

### F. Bảo mật tenant và cache negative

1. Dùng cùng product ID nhưng khác tenant, và hai người dùng có quyền khác nhau.
2. Kiểm tra key/authorization trên cả A, B, Redis.
3. Tạo bản ghi từng được cache NOT_FOUND; xác minh invalidation sau create lan tới các L1.
4. Khi nguồn timeout, đảm bảo không cache 404 giả hoặc dùng lỗi nguồn làm dữ liệu tồn tại.

Các bài test nên dùng barrier/latch, fake source có bộ đếm, interceptor quan sát version và hooks tại bước SET/invalidation. **Không dựa vào sleep ngẫu nhiên** rồi hy vọng race xảy ra. Chỉ có một JVM trong integration test sẽ không chứng minh đúng khả năng đồng bộ giữa replica.

## 21. Case study: API danh mục trên mười hai JVM

Một dịch vụ bán hàng chạy **12 Spring Boot replica**, Redis L2 chung và Caffeine L1 trên mỗi JVM. Endpoint `GET /products/{id}` đọc DTO gồm giá hiển thị, tên và trạng thái còn hàng gần đúng. Mỗi instance cho phép Caffeine tối đa 10.000 entry với TTL 30 giây. Redis có TTL 3 phút. Sản phẩm được cập nhật định kỳ và có một số hot keys.

**Hiện tượng:** khách gửi GET liên tiếp cùng sản phẩm nhưng thỉnh thoảng nhận phiên bản khác nhau. Khi rollout 12 Pod, Redis GET tăng mạnh và đôi lúc database p99 tăng.

**Phân tích:**

- Mỗi JVM giữ Caffeine riêng nên có thể cache version khác nhau theo lịch sử nạp và invalidation.
- TTL L1 ngắn hơn Redis không bảo đảm chênh lệch dữ liệu với source tối đa 30 giây.
- Khi writer chỉ xóa Redis nhưng không xóa L1, các JVM vẫn trả cached copy.
- Khởi động đồng thời tạo nhiều L1 MISS; nếu Redis đang cold, cùng hot key có thể bị nạp nhiều lần từ DB.
- L1 `maximumSize` theo mỗi JVM nhân chi phí bộ nhớ toàn cụm; export/batch có thể làm eviction hot set.
- Giá hiển thị có thể chịu stale ngắn theo chính sách nhưng giá chốt giao dịch/giữ hàng phải xác minh tại nguồn.

**Phương án vận hành có kiểm chứng:**

1. Tách **product display snapshot** khỏi dữ liệu dùng để chốt giao dịch, xác định ngân sách độ cũ của từng loại.
2. Dùng cache key đầy đủ tenant, productId, locale, schemaVersion; gắn sourceVersion cho DTO.
3. Chuẩn hóa đường đọc L1 → Redis L2 → nguồn với single-flight trong JVM.
4. Khi nguồn commit, xóa/đổi version tại L2 và phát invalidation tới L1 của các replica theo policy; dùng TTL làm dự phòng và cơ chế event bền nếu yêu cầu.
5. Chặn stale publish trong các đường ghi quan trọng; không chỉ thực hiện DEL rồi tin loader cũ sẽ biến mất.
6. Warm Redis chung khi thích hợp; mỗi JVM chỉ nạp hot subset nhỏ, tránh mỗi node tự quét toàn catalog.
7. Dùng limiter/bulkhead bảo vệ DB khi Redis cold/outage.
8. So hit rate có trọng số, Redis QPS, source QPS, p99 theo instance, heap/GC, version mismatch và invalidation lag trước/sau.

**Mục tiêu:** mỗi replica có thể giữ entry cục bộ khác nhau về mặt lưu trữ, nhưng việc **khác nhau về kết quả quan sát** phải nằm trong hợp đồng độ mới đã định và không phá bất biến nghiệp vụ.

## 22. Checklist trước khi chọn local cache cho dịch vụ nhiều replica

Một mô tả kiến trúc ví dụ, **không phải file cấu hình Spring chạy trực tiếp**:

~~~yaml
service: DATA_CACHING
topology:
  replicas: multiple-independent-jvms
  l1: caffeine-per-jvm
  l2: redis-shared
  authority: product-service
cacheKey:
  dimensions: [schemaVersion, tenantId, locale, entityId]
  values: immutable-snapshot-with-source-version
l1:
  size: bounded-per-replica
  ttl: within-freshness-budget
  admission: hot-reusable-keys-only
l2:
  namespace: shared-across-replicas
  ttl: explicitly-defined
  serialization: compatible-across-versions
invalidation:
  trigger: after-source-commit
  targets: [redis-l2, all-relevant-jvm-l1]
  delivery: explicitly-reliable-enough-for-sla
  staleLoader: version-aware-conditional-publish
resilience:
  onRedisFailure: timeout-plus-bounded-fallback
  onSourceFailure: no-false-not-found
  onScaleOut: controlled-l1-warmup
criticalDecisions:
  source: authoritative-command-path
observe:
  - per-replica-l1-hit-rate
  - l2-conditional-hit-rate
  - source-qps
  - cache-size-and-eviction
  - jvm-gc-and-heap
  - invalidation-lag
  - stale-read-rate
  - request-p99
~~~

Trước khi đưa vào vận hành, phải trả lời được:

1. Cache local đang nằm **trong JVM nào**, bean/context nào? Có bao nhiêu replica và cache instance thật sự?
2. Cùng key có thể được nạp ở bao nhiêu JVM? Chỉ dùng atomic loader local đã đủ chưa?
3. Khi người dùng A cập nhật dữ liệu, những JVM nào phải xóa entry và theo thứ tự nào?
4. Nếu một JVM offline lúc invalidation được gửi, điều gì đảm bảo dữ liệu không stale quá thời hạn?
5. Nếu loader đọc v7 rồi bị pause trong khi writer commit v8, có cơ chế ngăn v7 ghi lại không?
6. TTL L1 và L2 có bị **gia hạn độ cũ** khi promote từ Redis sang Caffeine?
7. `maximumSize` và heap budget đã nhân theo số replica/autoscale chưa?
8. Cold start một nửa cụm có khiến Redis/DB bùng QPS không?
9. Cache key/serializer có đủ tenant/locale/version và phân tách quyền không?
10. Đã đo p95/p99, hit rate theo JVM, stale-read, invalidation lag và failure modes chưa?

## 23. Câu hỏi tự kiểm tra

1. Vì sao hai Pod chạy cùng Docker image và cùng `@Cacheable(cacheNames="productById")` vẫn có thể cache hai phiên bản khác nhau?
2. Một `static ConcurrentHashMap` có tự chia sẻ value giữa hai JVM trên cùng máy chủ không?
3. `@Cacheable(sync = true)` với Caffeine giải quyết vấn đề gì, và không giải quyết vấn đề nào giữa các replica?
4. TTL 30 giây trên hai JVM có bảo đảm cùng hết hạn vào một thời điểm không?
5. Nếu Redis được invalidated nhưng Caffeine B vẫn HIT, Redis DEL có giúp request B thấy dữ liệu mới không?
6. Vì sao Redis L2 dùng chung không có nghĩa chuỗi GET → DB → SET nguyên tử trên toàn cụm?
7. Nếu mỗi JVM giữ 100 MiB payload L1 và có 12 JVM, chỉ riêng payload local là bao nhiêu MiB?
8. Cách lấy trung bình hit rate 90% trên 9.000 request và 10% trên 1.000 request có gì sai?
9. Khởi động tám Pod mới cùng lúc gây những miss và đỉnh tải nào? Cơ chế nào giảm tác động?
10. Một event invalidation bị mất trên một JVM được xử lý thế nào để giữ ngân sách độ cũ?
11. Trường hợp nào cần read-your-writes, và sticky session có thay thế được tính chất đó không?
12. Vì sao không nên lưu 404 do thiếu quyền chung dưới một key NOT_FOUND?
13. Thiết kế một bài test hai process minh họa A HIT nhưng B MISS cùng key.
14. Khi nào nên bỏ L1 để dùng Redis shared cache hoặc đọc trực tiếp nguồn có thẩm quyền?

## 24. Kết luận: local cache nhanh vì ở gần, khác nhau vì không chia sẻ bộ nhớ

**Nhiều bản sao ứng dụng có cache cục bộ khác nhau vì mỗi JVM sở hữu heap, object và lịch sử truy cập riêng.** Cùng code, cùng tên bean hay cùng TTL không làm các Caffeine cache trên nhiều replica đồng nhất. Một instance có thể HIT, một instance khác MISS; bản sao ở các node có thể khác phiên bản, khác thời điểm hết hạn và khác mức tiêu thụ RAM.

Trong **DATA_CACHING**, Caffeine L1 có thể giảm round trip và hỗ trợ atomic loading trong JVM; Redis L2 cung cấp một nơi chia sẻ bản sao giữa nhiều instance; Spring Cache giúp viết đường truy cập nhưng không tự biến hai backend thành một hệ thống nhất quán. Muốn dùng local cache đúng, hãy thiết kế **TTL, eviction, invalidation đa replica, chống cache stampede, giới hạn dung lượng và cách kiểm soát độ mới** theo ranh giới thực tế.

**Điều cần đạt không phải mọi JVM luôn có cache y hệt nhau, mà là mọi kết quả trả về đều đáp ứng hợp đồng dữ liệu, các quyết định quan trọng được xác minh tại nguồn có thẩm quyền, và lợi ích hiệu năng được chứng minh bằng số liệu trên toàn cụm.**
