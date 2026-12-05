# Lựa chọn thư viện cache thay vì tự xây cơ chế phức tạp

> **Chương:** Cache trong JVM  
> **Module:** `DATA_CACHING`

## 1. Khi nào một `Map` bắt đầu trở thành một hệ thống cache?

Một service Java đọc thông tin sản phẩm từ database. Để giảm độ trễ, nhóm phát triển tạo một `ConcurrentHashMap<String, ProductView>` và triển khai:

```java
ProductView find(String productId) {
    ProductView cached = localMap.get(productId);
    if (cached != null) {
        return cached;
    }
    ProductView loaded = repository.findProduct(productId);
    localMap.put(productId, loaded);
    return loaded;
}
```

Trong thử nghiệm đơn luồng, cách này có thể giảm số lượt đọc database. Nhưng sau khi triển khai:

- Cùng một key bị hàng trăm request đọc khi cache lạnh: nhiều thread đều miss và cùng gọi database.
- Không có giới hạn số entry: bộ nhớ heap tăng đến khi JVM chịu áp lực GC hoặc `OutOfMemoryError`.
- Giá sản phẩm thay đổi nhưng giá trị trong map không hết hạn.
- Một số entry lớn và ít được đọc đẩy bộ nhớ lên cao dù không mang lại lợi ích.
- Việc xóa, đồng bộ với các instance khác, thống kê hit/miss và xử lý loader lỗi ngày càng phức tạp.

Nhóm bắt đầu bổ sung `synchronized`, TTL, thread dọn dẹp, LRU, retry, bộ đếm và event invalidation. Lúc này họ **không còn chỉ dùng một map** mà đang **tự xây một cache library**, với nhiều cạnh tranh đồng thời và tình huống lỗi phải duy trì lâu dài.

**Ý chính:** thư viện cache JVM như **Caffeine** cung cấp các cơ chế đã được thiết kế chuyên biệt cho eviction, expiration, nạp dữ liệu đồng thời và thống kê. **Spring Cache** cung cấp abstraction tích hợp với ứng dụng Spring; Redis có thể làm tầng cache chia sẻ qua nhiều JVM. Chọn thư viện phù hợp thường an toàn và kinh tế hơn tự ghép một bộ cache phức tạp bằng `ConcurrentHashMap`, nhưng thư viện **không tự giải quyết tính nhất quán nghiệp vụ** hay điều phối toàn cluster.

Trong module **DATA_CACHING**, mục tiêu là giảm độ trễ/tải nguồn nhưng vẫn kiểm soát tính đúng đắn, độ mới và dung lượng. Bài này tập trung vào quyết định **dùng thư viện JVM hay tự xây**, kết nối với cache key, TTL, eviction, invalidation, cache stampede, Redis và Spring Cache.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Nhận diện ranh giới giữa cấu trúc dữ liệu `Map` đơn giản và cache cần lifecycle, concurrency, giới hạn bộ nhớ.
2. So sánh **Caffeine**, **Spring Cache**, một số abstraction khác và mã cache tự viết.
3. Chọn API atomic loading thay cho cặp `get → load → put` có race.
4. Cấu hình size/weight, TTL, refresh và stats phù hợp mà không nhầm các semantics.
5. Xử lý null/not-found, lỗi nguồn, mutable object, invalidation và scope đa JVM.
6. Viết tiêu chí nghiệm thu về latency p95/p99, origin QPS, heap/GC và freshness.
7. Lập kế hoạch chuyển từ cache tự viết sang thư viện, có kiểm thử và khả năng rollback.

## 2. Không phải mọi `Map` đều cần một cache library

Một bảng tra cứu nhỏ, bất biến được tạo một lần lúc khởi động có thể chỉ cần:

```java
Map<String, String> isoLabels = Map.of(
    "VN", "Viet Nam",
    "JP", "Japan",
    "US", "United States"
);
```

Không có TTL, eviction, miss loader, thống kê hay invalidation. Đây là **dữ liệu tra cứu cố định**, không phải cache của một nguồn liên tục thay đổi. Thêm cache library có thể là độ phức tạp không cần thiết.

Ngược lại, khi ứng dụng có một hoặc nhiều nhu cầu dưới đây, nên đánh giá thư viện cache đã trưởng thành trước khi viết thủ công:

| Nhu cầu | Nếu tự làm bằng `Map` | Cơ chế thư viện có thể giúp |
| --- | --- | --- |
| Giới hạn working set | Phải tự đếm entry, chọn key loại bỏ | Maximum size/weight và eviction policy |
| TTL/expiration | Phải tự quản clock, race, cleanup | Expiration policy và xử lý entry quá hạn |
| Nạp khi miss | `get` rồi `put` dễ duplicate loads | Atomic load/single-flight trong phạm vi cache |
| Refresh khi vẫn có giá trị | Tự quản thread, lỗi refresh, trạng thái stale | Refresh policy, async loading trong phạm vi provider |
| Đọc đồng thời | Khóa quá thô hoặc ghi đè phiên bản | Concurrent cache APIs được thiết kế cho nhiều thread |
| Đếm hit/miss | Dễ đếm sai, đếm trùng hoặc race | Built-in stats (vẫn cần metric nghiệp vụ) |
| Bảo vệ heap | Map tăng không giới hạn | Bounded cache, eviction; vẫn cần đo memory thật |
| Tích hợp Spring | Interceptor và lifecycle tự viết | Spring Cache abstraction + CacheManager |
| Testability | TTL phụ thuộc `sleep`, race khó tái hiện | Clock/ticker và test hooks theo thư viện |

**Nguyên tắc:** hãy **mua/tái sử dụng cơ chế phổ quát, tự viết quy tắc nghiệp vụ**. Cache library nên chịu trách nhiệm cấu trúc dữ liệu và lifecycle entry. Ứng dụng vẫn phải quy định **key, version, khi nào được trả stale, sau DB commit invalidation ra sao, đâu là nguồn có thẩm quyền**.

## 3. Chi phí ẩn của một cache tự viết

### 3.1. Thread-safe không đồng nghĩa toàn bộ luồng nạp là nguyên tử

`ConcurrentHashMap` bảo vệ từng phép `get`/`put`, nhưng chuỗi dưới đây không tự thành một thao tác nguyên tử:

```mermaid
sequenceDiagram
    participant A as Thread A
    participant B as Thread B
    participant M as ConcurrentHashMap
    participant DB as Database
    A->>M: get(P42)
    M-->>A: null
    B->>M: get(P42)
    M-->>B: null
    par Cùng đọc nguồn
        A->>DB: load(P42)
        DB-->>A: v7
    and
        B->>DB: load(P42)
        DB-->>B: v7
    end
    A->>M: put(P42,v7)
    B->>M: put(P42,v7)
    Note over A,B: Hai lượt DB load cho một key lạnh
```

Thay bằng một global `synchronized` có thể chặn duplicate load, nhưng lại khiến **P42 chặn cả P99**, dù hai key không liên quan. Nếu tải nguồn lớn, một lock toàn cục dễ thành nút cổ chai.

`ConcurrentHashMap.computeIfAbsent` giúp thực thi mapping function nguyên tử theo key trong những trường hợp phù hợp. Tuy nhiên **nó không tự có maximum size/weight, TTL, refresh, eviction, metrics, phiên bản nguồn hay invalidation phân tán**. Thay `get/put` bằng `computeIfAbsent` mới giải quyết một phần yêu cầu.

### 3.2. TTL tưởng đơn giản nhưng nhiều tình huống

Mã tự viết có thể lưu `expiresAt` trong mỗi entry. Nhưng phải trả lời:

- TTL tính từ lần ghi, lần đọc cuối hay lúc nạp xong?
- Dùng clock nào? Wall clock có thể bị chỉnh; monotonic clock hợp hơn cho đo thời lượng.
- Entry quá hạn có bị xóa ngay, hay chỉ biến mất khi request tới?
- Thread dọn dẹp đang quét map có tranh chấp với writer?
- Một loader đang chạy qua thời điểm invalidation có được ghi lại giá trị cũ?
- Với hàng triệu key, scan toàn bộ map theo chu kỳ tốn CPU bao nhiêu?
- Khi một loạt TTL hết đồng thời, database có chịu được burst load không?

Thư viện giải quyết phần lớn chi tiết **quản lý expiration và concurrent data structure**. Ứng dụng vẫn phải chọn TTL phù hợp độ mới, thêm jitter/refresh nếu workload cần và bảo vệ loader khỏi ghi lùi phiên bản.

### 3.3. Eviction khó hơn “xóa key lâu nhất”

Một cache bounded cần cân đối frequency, recency, kích thước entry và mức tranh chấp giữa các thread. Mã LRU tự viết có thể cần cập nhật thứ tự trong mỗi lần `get`, làm tăng lock contention; danh sách liên kết và map phải cập nhật nhất quán.

Nếu chỉ giới hạn **số entry**, 1.000 entry mỗi cái 1 KiB khác 1.000 entry mỗi cái 2 MiB. Nếu giới hạn theo **weight**, cần ước lượng trọng số và cách tính khi value thay đổi.

Thư viện có thuật toán admission/eviction đã được tối ưu và kiểm thử; **không vì thế được giả định không có GC pause hoặc giới hạn bộ nhớ vật lý tuyệt đối**. Heap và RSS vẫn cần đo.

### 3.4. Lỗi và lifecycle

Mã tự viết còn phải xử lý: loader throw exception, tải trả null, refresh chồng nhau, timeout, cancel, shutdown executor, memory leak do listener/closure, load stampede sau outage và quan sát production. Chi phí lớn thường nằm ở **các tình huống hiếm trong nhiều tháng vận hành**, không phải số dòng code ở ngày đầu tiên.

## 4. Chọn công cụ theo lớp trách nhiệm

| Công cụ/cách tiếp cận | Phạm vi và vai trò | Khi phù hợp | Giới hạn quan trọng |
| --- | --- | --- | --- |
| `Map` bất biến | Lookup dữ liệu cố định trong JVM | Bảng hằng nhỏ, không TTL/eviction | Không phải cache nguồn động |
| `ConcurrentHashMap` | Map thread-safe trong JVM | Một tập nhỏ có lifecycle do ứng dụng kiểm soát rõ | Không có expiry/eviction/stats đồng bộ tự động |
| **Caffeine Cache/LoadingCache** | Cache local trong JVM, bounded, expiry, atomic loading | Read-mostly/hot keys, giảm RTT, bảo vệ nguồn | Không chia sẻ state hay invalidation giữa các JVM |
| **Spring Cache** | Abstraction/interception trong ứng dụng Spring | Muốn áp cache ở service, thay provider qua CacheManager | Không tự là cache engine hay transaction DB–cache |
| Guava Cache hoặc JCache-compatible provider | API/cache provider tùy hệ sinh thái đang dùng | Codebase có sẵn, chuẩn hóa provider theo yêu cầu | Phải xét chức năng/phiên bản/chi phí migrate thực |
| **Redis remote cache** | Bộ nhớ cache dùng chung qua nhiều JVM, có thể sharding/replication | Chia sẻ kết quả, nhiều instance, L2 | Network RTT, serializer, outage, replication lag |
| Tự xây toàn bộ cache engine | Tự phụ trách storage, eviction, load, concurrency | Chỉ khi có yêu cầu thật sự đặc thù và nguồn lực duy trì | Rủi ro correctness/GC/lock rất cao |

**Caffeine và Spring Cache không phải lựa chọn loại trừ nhau.** Một ứng dụng Spring có thể dùng `CaffeineCacheManager`: Spring cung cấp annotation/wrapper, Caffeine thực thi cache local. Khi cần chia sẻ nhiều JVM, có thể dùng Redis qua một `RedisCacheManager` hoặc thiết kế L1 Caffeine + L2 Redis với adapter rõ ràng.

Không nói “thư viện A luôn nhanh hơn thư viện B” khi chưa đo trên kích thước key, payload, TTL, concurrency, GC và workload thực tế. Phiên bản và feature support của provider cũng có thể ảnh hưởng semantics.

## 5. Caffeine: API đã có giúp loại bỏ bao nhiêu mã tự viết?

### 5.1. Cache local có loader, TTL, bounded size và stats

Ví dụ Java dùng Caffeine để cache kết quả tra cứu sản phẩm:

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;

import java.time.Duration;
import java.util.Optional;

record ProductKey(String tenantId, String productId) {}
record ProductView(String name, long sourceVersion) {}

interface ProductRepository {
    Optional<ProductView> findView(ProductKey key);
}

final class ProductReadCache {
    private final LoadingCache<ProductKey, Optional<ProductView>> products;

    ProductReadCache(ProductRepository repository) {
        this.products = Caffeine.newBuilder()
            .maximumSize(30_000)
            .expireAfterWrite(Duration.ofSeconds(45))
            .recordStats()
            .build(repository::findView);
    }

    Optional<ProductView> find(ProductKey key) {
        return products.get(key);
    }

    void invalidate(ProductKey key) {
        products.invalidate(key);
    }
}
```

Trong ví dụ:

- **Key là một record có tenant và ID**, để hai tenant không dùng nhầm cùng bản cache.
- `maximumSize(30_000)` là **giới hạn số entry theo chính sách eviction**, không giới hạn chính xác số byte heap.
- `expireAfterWrite(45s)` đặt tuổi entry kể từ lần ghi/thay thế/refresh thành công phù hợp semantics provider; nó không xác nhận DB chưa thay đổi.
- `recordStats()` cho phép lấy thống kê hit/miss/load/eviction của cache instance.
- `LoadingCache.get(key)` phối hợp loader cho cùng key **trong cùng cache instance**, tránh kiểu `getIfPresent → load → put` gọi nguồn lặp theo race cơ bản.
- `Optional.empty()` là một **negative result** có thể được cache như một value không-null. Nhưng ở cấu hình này **negative và positive đều TTL 45 giây**: nếu tạo sản phẩm mới, phải invalidate entry cũ hoặc chọn negative TTL khác khi nghiệp vụ cần.

**Lưu ý:** `LoadingCache` không biến repository thành an toàn với lỗi mạng. Loader cần deadline, xử lý exception và các giới hạn nguồn phù hợp. `null` không phải cache value thông thường trong Caffeine; kết quả thiếu nên được biểu diễn có chủ đích (ví dụ `Optional`/sentinel) nếu muốn negative cache.

### 5.2. Vì sao dùng loader atomic thay vì `getIfPresent` rồi `put`?

Mẫu không nên dùng cho một cache phải tránh duplicate reads:

```java
ProductView findSlow(String id) {
    ProductView value = cache.getIfPresent(id);
    if (value == null) {
        value = repository.load(id);   // Nhiều thread có thể cùng chạy
        cache.put(id, value);
    }
    return value;
}
```

Với Caffeine `Cache<K,V>`, một lựa chọn khác là lookup-and-compute nguyên tử theo key:

```java
ProductView findAtomic(String id) {
    return cache.get(id, repository::load);
}
```

Đoạn thứ hai giả định `cache` là Caffeine `Cache<String, ProductView>`, không phải Redis `GET` và không phải API của `ConcurrentHashMap`. Khi nhiều caller cùng miss một key, mapping function được điều phối trong phạm vi cache instance.

Tuy vậy:

- Không đặt network call có thời gian chờ vô hạn vào loader.
- Không gọi đệ quy cùng key trong mapping function và tránh công việc có thể deadlock.
- Không dùng loader như một lệnh ghi nghiệp vụ không idempotent (ví dụ trừ tồn kho), vì load có thể được thử lại ở các thời điểm khác.
- Không kết luận “toàn cluster chỉ có một load”: mỗi JVM có cache local riêng.
- Loader cũ vẫn có thể chạy qua thời điểm nguồn cập nhật; cần version/invalidation guard nếu tính đúng đắn yêu cầu.

### 5.3. Khi nào dùng `Cache` và khi nào dùng `LoadingCache`?

| Nhu cầu | API phù hợp | Ý nghĩa |
| --- | --- | --- |
| Ứng dụng kiểm soát khi nào nạp, khi nào cache | `Cache.getIfPresent`, `put`, `invalidate` | Phù hợp trường hợp admission phụ thuộc nghiệp vụ |
| Mọi cache miss cần chạy cùng một loader chuẩn | `LoadingCache.get` | Đóng gói read-through local, giảm mã boilerplate |
| Tính value nếu key chưa tồn tại tại thời điểm gọi | `Cache.get(key, mappingFunction)` | Atomic lookup-and-compute cho key |
| Loader I/O lớn và caller bất đồng bộ | `AsyncLoadingCache`/`AsyncCache` nếu hỗ trợ | Quản lifecycle của future; phải đo queue/executor và exception |
| Một batch ID có thể đọc nguồn hiệu quả | API bulk load/`getAll` phù hợp loader | Hiệu quả tùy cách triển khai batch, không mặc định một SQL query |

**Không nên mặc định** thêm async vì “nhanh hơn”: nếu downstream cuối vẫn chờ future, latency request có thể không giảm và executor/queue phải được vận hành. Dùng async khi mô hình request hoặc đường làm mới thực sự tận dụng được tính không đồng bộ.

## 6. Chọn expiration và refresh mà không tự bịa độ mới

Hai policy thường gặp:

| Policy | Ngữ nghĩa chính | Khi phù hợp | Rủi ro |
| --- | --- | --- | --- |
| `expireAfterWrite(d)` | Entry hết hạn sau khoảng kể từ ghi/thay value | Dữ liệu cần trần tuổi theo thời điểm cache ghi | Nhiều key cùng hết hạn tạo burst, không có bảo đảm nguồn đồng bộ |
| `expireAfterAccess(d)` | Entry hết hạn sau một khoảng không được truy cập | Dữ liệu session-like hoặc reuse theo quãng hoạt động | Hot key có thể sống rất lâu dù nguồn đã đổi |
| `refreshAfterWrite(d)` với cache hỗ trợ reload | Khi đọc entry đủ tuổi, có thể khởi tạo refresh thay vì bắt người đọc nạp hoàn toàn từ đầu | Hot key, muốn giảm cold miss | Có thể phục vụ bản cũ trong lúc refresh; lỗi/queue không tự biến mất |
| Expiration theo entry | TTL phụ thuộc loại/value khi provider hỗ trợ | Positive/negative hoặc nhóm dữ liệu có mức độ mới khác nhau | Policy phức tạp, cần test nhất quán và chi phí |

**Phân biệt expiration với refresh:**

- Expiration khiến entry **không còn là hit hợp lệ theo cache policy**, lần đọc tiếp theo phải nạp lại hoặc theo hợp đồng khác.
- Refresh thường cho phép trả **giá trị đang giữ** trong lúc thực hiện reload bất đồng bộ khi một lượt đọc đủ điều kiện kích hoạt; refresh không mặc định được chạy bởi một timer chính xác vào thời điểm `d` nếu không có lookup/scheduler phù hợp.
- `refreshAfterWrite` không phải bảo đảm mạnh rằng mọi GET sau `d` sẽ thấy dữ liệu mới nhất, và không thay thế invalidation.
- Refresh lỗi có thể để lại entry cũ theo hành vi provider. Nếu ứng dụng có **hard freshness limit**, phải bổ sung kiểm tra tuổi/version và fail/bypass đúng hợp đồng.

### 6.1. Ví dụ refresh cho dữ liệu cho phép stale có giới hạn

```java
LoadingCache<ProductKey, ProductView> cache = Caffeine.newBuilder()
    .maximumSize(20_000)
    .refreshAfterWrite(Duration.ofSeconds(20))
    .expireAfterWrite(Duration.ofSeconds(60))
    .build(key -> repository.loadView(key));
```

Đây là **cấu hình minh họa**: dữ liệu phải có chính sách cho phép đọc giá trị cũ trong cửa sổ refresh và giới hạn tuổi 60 giây. Trong trường hợp refresh mất nhiều thời gian, thất bại hoặc executor nghẽn, phải kiểm tra hành vi thực của provider/phiên bản và endpoint. Không dùng cơ chế này cho quyết định giao dịch yêu cầu trạng thái tức thời mà không có read-path validation.

### 6.2. Expire không đồng nghĩa dọn ngay trong heap

Một entry hết TTL có thể đã không còn được trả như hit nhưng việc thu hồi vật lý diễn ra theo hoạt động bảo trì của cache, không nhất thiết đúng vào một mili giây đã định. Vì vậy:

- Không dùng `estimatedSize()` hoặc số key vừa hết TTL như bằng chứng bộ nhớ heap được thu hồi ngay.
- Theo dõi GC, eviction, entry weight và hoạt động maintenance.
- Không dùng TTL làm cơ chế xóa bí mật/PII với bảo đảm “đúng thời điểm” nếu yêu cầu an toàn cao hơn. Thiết kế chính sách dữ liệu và xóa/invalidation chủ động phù hợp.

## 7. Bounded cache: `maximumSize` khác `maximumWeight`

### 7.1. Một ví dụ RAM dễ bị tính sai

Giả sử một JVM giữ 40.000 entry, payload trung bình 4 KiB:

```text
Payload ≈ 40.000 × 4 KiB = 160.000 KiB ≈ 156,25 MiB
```

Trên bốn JVM, nếu cả bốn giữ **cùng tập entry**, chỉ riêng payload có thể là:

```text
4 × 156,25 MiB = 625 MiB
```

Chưa tính object header, string/key references, cache metadata, allocator, compiler/JVM, GC headroom và các object khác. Caffeine L1 không phải bộ nhớ chia sẻ: một entry hot có thể được giữ nhiều lần trên các instance.

### 7.2. Hai cách giới hạn

`maximumSize(40_000)` chỉ cho biết ngân sách **số entry** trong cache; nếu một entry 2 MiB thay vì 4 KiB, số byte thực tăng mạnh.

`maximumWeight(...)` kết hợp `weigher` cho phép đặt ngân sách **trọng số**, ví dụ ước lượng số byte được tính cho mỗi entry. Nhưng weight **không phải tự động là retained heap size**; do ứng dụng/serializer/weigher định nghĩa.

```java
Cache<ProductKey, byte[]> images = Caffeine.newBuilder()
    .maximumWeight(64L * 1024 * 1024)
    .weigher((ProductKey key, byte[] bytes) -> Math.max(1, bytes.length))
    .recordStats()
    .build();
```

Đây là ví dụ giới hạn gần **64 MiB payload byte array** theo weigher (có trọng số tối thiểu 1), **không giới hạn toàn bộ heap của JVM ở 64 MiB**. Overhead key/value, metadata và GC nằm ngoài con số đơn giản này. Weight thường được đánh giá khi entry được tạo/cập nhật; **không mặc định đo lại nếu mutable value bị sửa nội bộ sau khi `put`**. Vì vậy tốt hơn dùng cached values **immutable**, hoặc thay entry bằng value mới có weight mới được tính.

### 7.3. Bounded không đồng nghĩa memory sẽ ổn nếu nạp nguồn quá nhanh

Trong nhiều hệ thống, cache bounded vẫn có thể tạo peak allocation/GC khi loader:

- Deserialize hàng nghìn payload lớn trước khi đưa vào cache.
- Tạo các kết quả không được admission rồi thải bỏ.
- Giữ futures/queues chứa nhiều kết quả đang in-flight.
- Tạo temporary objects lớn trong từng request.

Cần hạn chế **số loader đồng thời**, giới hạn kết quả quá lớn và đo **allocation rate, heap live size, GC pause, p99**, không chỉ nhìn số entry sau eviction.

## 8. Cache key đúng quan trọng hơn một thuật toán eviction tinh vi

Một cache library không biết key có đại diện đúng đối tượng nghiệp vụ hay không.

**Sai:**

```text
key = productId
```

Nếu dữ liệu khác theo tenant, vùng giá, locale hay trạng thái quyền, key trên có thể cho hai request khác ngữ cảnh cùng dùng một value.

**Tốt hơn (ví dụ):**

```text
key = canonicalEncode("product-view", tenantId, locale, productId, schemaVersion)
```

Hoặc dùng một immutable record làm key trong cache local:

```java
record ProductKey(
    String tenantId,
    String locale,
    String productId,
    int schemaVersion
) {}
```

Phải bảo đảm các trường tham gia `equals/hashCode` là bất biến trong thời gian entry tồn tại; các record/immutable objects là lựa chọn hợp lý. Một cache key có quá nhiều thành phần như request timestamp/random UUID sẽ tạo gần như **one-hit keys**, khiến hit rate thấp dù cache được bounded tốt.

**Không cache trái phạm vi quyền**: key đúng là một phần phòng tránh rò dữ liệu giữa tenant, nhưng authorization vẫn phải được kiểm tra theo hợp đồng. Đừng cho rằng `@Cacheable` hoặc Caffeine tự xác định người dùng có quyền đọc payload.

## 9. Cache trong một JVM không có nghĩa là cache phân tán

Giả sử bốn instance Spring Boot chạy sau load balancer, mỗi JVM có một Caffeine:

```mermaid
flowchart TD
    Client[Client requests] --> LB[Load balancer]
    LB --> A[JVM A - Caffeine L1]
    LB --> B[JVM B - Caffeine L1]
    LB --> C[JVM C - Caffeine L1]
    LB --> D[JVM D - Caffeine L1]
    A --> DB[(Database)]
    B --> DB
    C --> DB
    D --> DB
```

- Một key `P42` có thể được nạp **bốn lần**, mỗi JVM một lần, kể cả `LoadingCache.get` hoạt động đúng trong từng instance.
- `cache.invalidate("P42")` trên JVM A không xóa entry `P42` trên JVM B.
- Scale-out tạo JVM cache lạnh, có thể tăng QPS xuống nguồn và làm p99 xấu trong vài phút.
- Một instance mới có thể giữ phiên bản cũ/khác với instance khác khi invalidation hoặc replication diễn ra bất đồng bộ.

Đây là **giới hạn kiến trúc**, không phải lỗi Caffeine. Nếu cần một giá trị dùng chung, có thể thêm Redis L2:

```mermaid
flowchart TD
    Req[Request] --> L1[Caffeine L1 của JVM đang phục vụ]
    L1 -->|Miss| L2[Redis L2 chia sẻ]
    L2 -->|Miss| DB[(Nguồn có thẩm quyền)]
    DB -->|Điền theo version/TTL| L2
    L2 -->|Có thể điền L1| L1
```

**Redis L2 không tự đồng bộ hết mọi Caffeine L1.** Mỗi tầng có TTL, dung lượng và invalidation riêng; ứng dụng cần:

- Xác định read path L1 → L2 → source có deadline.
- Tránh để L1 giữ bản cũ quá lâu khi Redis/DB đổi.
- Có event invalidation/version guard nếu hợp đồng yêu cầu, hoặc giới hạn TTL/stale.
- Xử lý Redis outage với bulkhead/rate limit để không đẩy toàn bộ RPS vào DB.
- Đo hit/miss theo từng tầng với mẫu số đúng.

### 9.1. Không nên tự xây “replication” JVM bằng vài listener tùy tiện

Phát một thông báo Pub/Sub mỗi khi key đổi có thể giúp thông báo invalidation, nhưng listener có thể disconnect, node restart hoặc bỏ lỡ message. Redis Pub/Sub đơn thuần **không tạo một log durable được replay mặc định**. Nếu consistency cần phục hồi sau offline, cân nhắc event stream/outbox bền vững, replay theo version, TTL fallback và cách xử lý mất event.

Nếu mọi dữ liệu đều cần đọc nhất quán mạnh, **local cache không phải mặc định là lớp thích hợp cho quyết định cuối cùng**. Nên xác định điểm đọc nguồn có thẩm quyền và phần nào được phép stale.

## 10. Spring Cache: dùng abstraction thay vì viết interception thủ công

Spring Cache không phải một eviction engine riêng. Nó cung cấp annotation và abstraction `CacheManager`/`Cache` để chọn **provider**: Caffeine local, Redis remote hoặc adapter tùy biến.

### 10.1. Ví dụ Spring Boot với CaffeineCacheManager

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
public class LocalCacheConfiguration {
    @Bean
    CacheManager cacheManager() {
        CaffeineCacheManager manager =
            new CaffeineCacheManager("productViews");

        manager.setCaffeine(
            Caffeine.newBuilder()
                .maximumSize(30_000)
                .expireAfterWrite(Duration.ofSeconds(45))
                .recordStats()
        );
        return manager;
    }
}
```

Trong service:

```java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class ProductQueryService {
    private final ProductRepository repository;

    public ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "productViews", key = "#p0", sync = true)
    public ProductView find(ProductKey key) {
        return repository.loadViewOrThrow(key);
    }
}
```

`ProductKey` và `ProductRepository` là kiểu riêng của ứng dụng; cần dependency Spring Cache/Caffeine và cấu hình provider phù hợp. Trong ví dụ, `ProductKey` là immutable key có tenant/id. Biểu thức `#p0` tham chiếu tham số đầu tiên, không phụ thuộc tên tham số được giữ trong metadata bytecode; nếu viết `#key` thì phải bảo đảm Spring khám phá được tên tham số. Mỗi JVM có một `CaffeineCacheManager` local.

**Lưu ý về `sync = true`:**

- Đây là yêu cầu Spring Cache sử dụng tính năng đồng bộ tính giá trị **nếu provider hỗ trợ**, có giới hạn về cách kết hợp với một số tùy chọn annotation.
- Với Caffeine local, nó có thể gộp nhiều request miss cùng key **trong JVM**.
- Không phải distributed lock bảo đảm toàn cụm chỉ một lần load DB.
- Không tự giải quyết việc loader cũ ghi cache sau khi database được cập nhật/invalidation.
- Cần xác minh hành vi trên đúng phiên bản Spring Cache/CacheManager đang chạy bằng concurrent integration test.

### 10.2. Self-invocation và proxy

Trong cấu hình Spring Cache dựa trên proxy thông thường:

```java
@Service
class ProductFacade {
    @Cacheable("productViews")
    public ProductView cachedRead(ProductKey key) {
        return repository.loadViewOrThrow(key);
    }

    public ProductView internalRead(ProductKey key) {
        return cachedRead(key); // Gọi cùng object; proxy có thể bị bỏ qua
    }
}
```

`internalRead` gọi phương thức của **chính object**, nên advice cache thông thường có thể không áp dụng. Người vận hành có thể tưởng cache đang hoạt động trong khi mọi request nội bộ vẫn gọi DB.

Đặt boundary cache ở bean được gọi **qua proxy** hoặc dùng adapter cache tường minh. Không tự thêm reflection/interceptor tùy biến khi một abstraction đã có thể giải quyết nhu cầu.

### 10.3. `@CacheEvict` vẫn phải tôn trọng DB commit

Ví dụ giá sản phẩm được cập nhật:

```text
1. DB transaction cập nhật P42 từ v7 thành v8.
2. DB COMMIT thành công.
3. Hệ thống invalidate cache P42 ở những tầng cần thiết.
4. Request kế tiếp nạp v8 từ nguồn phù hợp.
```

Spring `@CacheEvict` giúp mô tả thao tác invalidation trên CacheManager được gọi; nó **không tự tạo transaction nguyên tử giữa DB và Redis/Caffeine**, cũng không tự phát lệnh tới các JVM khác đang giữ L1.

Với yêu cầu correctness mạnh hơn, dùng invalidation **sau commit**, durable outbox khi cần bảo đảm không mất event, sourceVersion/generation hoặc tombstone với bản ghi đã xóa. Thư viện chỉ giúp **thực hiện eviction local**, còn giao thức consistency là trách nhiệm kiến trúc.

## 11. Khi kết quả không tồn tại hoặc loader lỗi

### 11.1. Phân biệt not found và lỗi nguồn

Giả sử `P99` không tồn tại. Nếu mỗi lần request đều miss và gọi DB, đây có thể là **cache penetration**. Để tránh, ứng dụng có thể cache một **negative result** đã được DB xác nhận trong TTL ngắn.

```text
Result:
  FOUND(value, sourceVersion)
  NOT_FOUND(confirmedAt)
  ERROR(timeout / unreachable / permission)
```

Chỉ `FOUND` và `NOT_FOUND` **đã xác nhận** mới là candidates cho cache, tùy policy. `ERROR` không có nghĩa dữ liệu không tồn tại.

### 11.2. `null` và exception không phải chính sách negative cache

Caffeine không coi `null` là một value được lưu bình thường. Trả null từ loader hoặc throw lỗi có semantics khác với lưu `Optional.empty()`/sentinel. Nếu liên tục load một ID không tồn tại mà không có negative caching, nguồn có thể chịu nhiều truy vấn vô ích.

Giải pháp:

- Dùng value object/sealed result hoặc `Optional` như value cache nếu phù hợp.
- Chọn negative TTL ngắn hơn positive TTL khi dữ liệu có thể được tạo mới; dùng cache riêng hoặc per-entry expiry policy nếu thư viện hỗ trợ.
- Invalidate negative entry khi INSERT thành công hoặc dùng read-after-write version token theo hợp đồng.
- Không cache timeout/5xx như `NOT_FOUND`; retry phải bounded.
- Với delete, cân nhắc **tombstone có version** để ngăn loader cũ tái công bố bản ghi đã xóa, khác negative cache thông thường.

### 11.3. Khi một loader bị lỗi

Nếu 100 request cùng chờ một loader và loader timeout:

- Các caller có thể cùng nhận lỗi hoặc đi theo fallback.
- Một cơ chế cache tốt giúp gộp công việc, nhưng **không làm nguồn trở nên sẵn sàng**.
- Nếu mọi caller retry đồng loạt sau lỗi, có thể sinh **retry storm**.

Cần deadline, circuit breaker, jitter/backoff, bulkhead cho tổng loader và quan sát `loadFailureCount`/origin timeout. Không giữ global lock trong lúc chờ nguồn.

## 12. Atomic loading không đủ bảo vệ tính đúng đắn sau invalidation

Một trường hợp điển hình:

```mermaid
sequenceDiagram
    participant L as Loader A
    participant DB as Database
    participant W as Writer B
    participant C as Cache local
    L->>DB: Đọc P42 (v7), chậm
    W->>DB: Commit P42=v8
    W->>C: invalidate(P42)
    DB-->>L: Trả v7 đã đọc
    L->>C: Publish v7 sau invalidate
    Note over C: Có thể phục vụ v7 nếu thiếu bảo vệ version
```

Vấn đề này không được giải quyết chỉ bởi `LoadingCache.get`. Loader atomic chủ yếu điều phối **nhiều lượt nạp cùng key trong phạm vi cache**; nó không tự tuần tự hóa với transaction nguồn và invalidation ở toàn cluster.

Các lựa chọn:

1. Gắn `sourceVersion` tăng đơn điệu vào cached value và kiểm soát **conditional publish**.
2. Dùng generation/epoch để biết loader thuộc thế hệ cũ, không cho công bố bản không còn hợp lệ.
3. Với dữ liệu bị xóa, tombstone có version có thể chặn resurrection.
4. Nếu nghiệp vụ yêu cầu read-your-writes hoặc strong freshness, đọc nguồn có thẩm quyền ở điểm quyết định, hoặc kiểm tra min-version.
5. Đo số lần stale write bị từ chối và kiểm tra **cả response path**: nếu cache từ chối v7 nhưng service vẫn trả v7 cho client, correctness có thể vẫn sai.

**Fencing token** khi tài nguyên đích có atomic check là một cách kiểm soát writer cũ trong hệ thống điều phối phân tán, nhưng không mặc định tồn tại khi dùng Caffeine hoặc Spring Cache. Không thêm distributed lock phức tạp chỉ để che một lỗi thiết kế key/version đơn giản hơn.

## 13. Dung lượng và chi phí thực tế: so sánh DIY với thư viện

Giả sử service có 12.000 RPS, 80% đọc lặp cùng tập key nóng, đọc nguồn trực tiếp 25 ms, cache local hit 0,7 ms. Mô hình minh họa:

```text
N = 12.000 req/s
Hit rate hợp lệ = 80%
Miss-request rate ≈ 12.000 × (1 − 0,80) = 2.400 req/s

Không cache:
  gần 12.000 origin read requests/s nếu 1 request → 1 read

Có cache:
  khoảng 2.400 request/s cần đường nạp nguồn
  chưa tính batching, coalescing, refresh, retry hoặc bypass
```

Đây không phải lời hứa nguồn chắc chắn chỉ nhận 2.400 calls/s. Single-flight có thể giảm actual calls; refresh/retry/fan-out có thể tăng. Cần đo tại nguồn.

### 13.1. Tính chi phí vận hành, không chỉ thời gian code

| Chi phí | Tự viết engine | Thư viện cache |
| --- | --- | --- |
| Khởi đầu | Ít dependency, demo ngắn | Học API, dependency/config |
| Expiry/eviction | Tự xây và test các race | Dùng policy có sẵn, vẫn cần cấu hình đúng |
| Concurrency | Tự khóa/single-flight/queue | Atomic cache loading trong scope hỗ trợ |
| Metrics | Tự định nghĩa hit, miss, eviction | Built-in stats + app/source metrics |
| Memory/GC | Dễ quên boundedness/metadata | Có giới hạn size/weight, vẫn cần profiling |
| Upgrade | Bảo trì tất cả code và race của mình | Cần tương thích version và dependency governance |
| Correctness nghiệp vụ | Vẫn phải tự thiết kế | **Vẫn phải tự thiết kế** |
| Scale-out/multi-JVM | Phải có protocol riêng | Local cache vẫn cần Redis/event/consistency |

Một thư viện là **nền tảng thực thi**, không phải giấy bảo đảm latency/correctness. Chi phí dependency và chính sách nâng cấp, CVE, licensing, khả năng debug, tính tương thích vẫn phải được quản lý.

### 13.2. Khi không cần cache

Nếu dữ liệu chỉ được đọc một lần, hoặc nguồn đã trả gần như tức thời, local cache có thể:

- Làm tăng CPU/heap/GC và complexity mà không giảm nhiều origin QPS.
- Tăng latency ở nhánh miss do lookup+put.
- Kéo dài thời gian tồn tại dữ liệu cũ.

Đừng chọn thư viện chỉ vì ứng dụng **có thể** cache. Trước tiên đặt một hypothesis: “Cache nhóm key A giúp giảm p99 hoặc origin QPS bao nhiêu, với memory và freshness budget nào?” Nếu không có mục tiêu/đo lường, `Map` lẫn Caffeine đều có thể sai lựa chọn.

## 14. Đo xem thư viện có thực sự tốt hơn không

### 14.1. Chỉ số ở ba tầng

| Tầng | Cần đo | Vì sao |
| --- | --- | --- |
| API | p50/p95/p99, throughput, error rate, stale responses | Trả lời request người dùng có tốt hơn? |
| Cache JVM | Caffeine hits/misses, load success/failure, eviction, entry weight | Policy có giữ working set phù hợp không? |
| JVM | Heap live size, allocations/s, GC pause, threads/executor queue | Có đánh đổi p99 để lấy hit rate cao? |
| Redis nếu có | GET latency, network, pool, memory per shard, replication lag | L2 có trở thành bottleneck? |
| Nguồn | DB/API calls, latency p95/p99, CPU/IO, connection utilization | Cache có giảm tải nguồn thực không? |
| Correctness | Served/source version, invalidation delay, expired/stale responses | Không phục vụ nhanh bằng dữ liệu sai |

### 14.2. Caffeine `CacheStats`

```java
var stats = products.stats();

long hits = stats.hitCount();
long misses = stats.missCount();
long loaded = stats.loadSuccessCount();
long failedLoads = stats.loadFailureCount();
long evictions = stats.evictionCount();

double hitRate = (hits + misses == 0)
    ? Double.NaN
    : (double) hits / (hits + misses);
```

`products` ở đây là một `LoadingCache` đã cấu hình `recordStats()`. Stats là **bộ đếm theo cache instance**, không mặc định là số liệu toàn cụm hay số lần SQL thật; một loader có thể retry/fan-out. Nếu dashboard chỉ hiển thị hit rate mà bỏ lỗi provider, bypass, stale hits và nguồn QPS, kết luận có thể sai.

Nếu nhiều JVM, tổng hợp counter theo scope rõ ràng; không cộng các **tỷ lệ phần trăm** của từng JVM rồi chia đều nếu traffic khác nhau. Tính tỷ lệ từ tổng hits/misses của cùng cửa sổ, cùng phân loại, hoặc báo riêng theo instance để nhìn thấy lệch tải.

### 14.3. Benchmark có đối chứng

So sánh ít nhất bốn trường hợp:

1. **Không cache:** đọc nguồn trực tiếp, giữ cùng workload và network.
2. **Cache DIY đang dùng:** config hiện trạng, đo memory và miss duplicate.
3. **Caffeine:** cùng tập key, TTL/size/freshness tương đương, loader atomic.
4. **Spring Cache + provider:** đo overhead interception và đường service hoàn chỉnh.

Thử ở các pha:

- **Cold:** vừa restart, cache rỗng.
- **Warm steady-state:** working set đã nạp, hit rate ổn định.
- **Capacity pressure:** tập key vượt memory budget, eviction liên tục.
- **Concurrency:** 100 request cùng một key và 10.000 key khác nhau.
- **Failure:** loader timeout, Redis error, JVM restart, invalidation giữa load.
- **Freshness:** nguồn v7→v8, yêu cầu min-version hoặc delete.

Sử dụng load test thực tế cho API p95/p99/nguồn QPS và công cụ microbenchmark phù hợp (chẳng hạn **JMH**) cho phần lookup rất nhỏ; microbenchmark một `get` trong JVM **không thay thế** kiểm thử request end-to-end, GC và hệ thống phân tán.

## 15. Ví dụ kiểm thử cạnh tranh: cùng key chỉ chạy một loader local

Mục đích của bài test là xác minh cơ chế atomic loading **trong cùng JVM**, không phải chứng minh cluster chỉ có một lần đọc nguồn.

```java
// Phác thảo JUnit: bổ sung imports/assertions và cleanup thực tế.
AtomicInteger sourceCalls = new AtomicInteger();
CountDownLatch loaderEntered = new CountDownLatch(1);
CountDownLatch allowLoaderFinish = new CountDownLatch(1);

LoadingCache<String, String> cache = Caffeine.newBuilder()
    .maximumSize(100)
    .build(key -> {
        sourceCalls.incrementAndGet();
        loaderEntered.countDown();
        if (!allowLoaderFinish.await(2, TimeUnit.SECONDS)) {
            throw new IllegalStateException("test load timeout");
        }
        return "value:" + key;
    });

ExecutorService pool = Executors.newFixedThreadPool(2);
try {
    Future<String> first = pool.submit(() -> cache.get("P42"));
    assertTrue(loaderEntered.await(2, TimeUnit.SECONDS));

    Future<String> second = pool.submit(() -> cache.get("P42"));
    allowLoaderFinish.countDown();

    assertEquals("value:P42", first.get(2, TimeUnit.SECONDS));
    assertEquals("value:P42", second.get(2, TimeUnit.SECONDS));
    assertEquals(1, sourceCalls.get());
} finally {
    allowLoaderFinish.countDown();
    pool.shutdownNow();
}
```

Lưu ý về độ tin cậy test: ở phác thảo này, second task **có thể chưa bắt đầu** khi thả loader. Vì vậy `sourceCalls == 1` có thể PASS ngay cả khi không có tranh chấp thực sự. Nếu muốn chứng minh single-flight trong điều kiện concurrent miss, phải bổ sung một latch/barrier xác nhận **second caller đã đi tới điểm yêu cầu cache** trước khi mở `allowLoaderFinish`, hoặc dùng test hooks/scheduler phù hợp.

### 15.1. Không kiểm thử bằng `Thread.sleep` tùy tiện

Một unit test TTL chờ đúng 45 giây rất chậm và dễ flaky. Ưu tiên ticker/clock kiểm soát được theo khả năng thư viện, hoặc công cụ test như `FakeTicker` ở Caffeine testing ecosystem, rồi kiểm tra hit/miss khi qua ngưỡng. Không tạo thread scheduler riêng chỉ để test expiration nếu provider đã có cơ chế hỗ trợ điều khiển thời gian.

### 15.2. Kiểm thử tính đúng đắn bên cạnh performance

| Trường hợp | Kỳ vọng |
| --- | --- |
| 100 thread cùng miss một key trong một JVM | Chỉ một loader cùng key, trong phạm vi provider hỗ trợ |
| 100 key khác nhau cùng miss | Source concurrency có global limit, không nghẽn |
| Negative result | `NOT_FOUND` được cache theo policy, không gộp với timeout |
| TTL hết | Lần đọc sau nạp lại hoặc theo hợp đồng refresh |
| Value lớn hơn memory budget | Policy admission/eviction phù hợp, không OOM do in-flight |
| Source error | Caller nhận lỗi/fallback hợp lệ; không retry storm |
| Loader cũ chạy qua invalidation | Không trả/ghi version cũ trái hợp đồng |
| Instance A invalidate, B còn entry | Xác định giới hạn local và cơ chế phát event/version |
| Spring self-invocation | Test nhận ra phương thức có bị bypass proxy không |
| Redis outage trong mô hình L1/L2 | Không làm source connection pool cạn |

## 16. Khi nào thực sự nên viết cache tùy biến?

Không phải mọi nhu cầu đều được Caffeine hoặc Spring Cache mô hình hóa trọn vẹn. **Tự viết một lớp ứng dụng chuyên biệt** có thể hợp lý, nhưng nên **bọc thư viện** thay vì tự phát triển engine TTL/LRU/lock từ đầu.

Các trường hợp đáng cân nhắc:

- Admission dựa trên **chi phí miss, tenant quota, security hoặc tính đặc thù dữ liệu**, vượt cấu hình mặc định.
- Cache nhiều tầng cần giao thức **version/generation**, trace, invalidation bền vững hoặc giải quyết race.
- Một nhóm dữ liệu yêu cầu **TTL theo value** và kiểm tra read-path đặc biệt.
- Cần hỗ trợ đọc nguồn từ hai dependency với kế hoạch fallback riêng.
- Cần thao tác batch/streaming theo schema mà provider không hỗ trợ đầy đủ.

Ngay cả khi cần tùy biến, kiến trúc nên có các lớp:

```mermaid
flowchart TD
    A[Service nghiệp vụ] --> B[Cache facade / adapter]
    B --> C[Key canonicalization + policy / version]
    C --> D[Caffeine local engine]
    C --> E[Redis shared tier, nếu cần]
    B --> F[Source loader với deadline/bulkhead]
    B --> G[Observability + invalidation adapter]
```

**Tự viết policy và coordination nếu thật sự cần; tái sử dụng cache engine.** Chỉ tự phát triển cả engine nếu có yêu cầu kỹ thuật không đáp ứng được bằng provider hiện có, có kiểm chứng bằng benchmark và đội ngũ đủ nguồn lực kiểm thử/profiling/bảo trì dài hạn.

### 16.1. Checklist đánh giá một thư viện trước khi chọn

- API có hỗ trợ **atomic per-key loading** không?
- Có maximum size/weight và eviction phù hợp profile key/value không?
- Expiration và refresh có đúng semantics cần thiết không?
- Loader lỗi, null/negative result và async futures được xử lý thế nào?
- Có stats và cách instrument API p99/source QPS không?
- Có tích hợp Spring Cache/CacheManager đúng phiên bản ứng dụng không?
- Nguồn gốc dependency, license, security updates và độ tương thích có phù hợp không?
- Cộng đồng/bảo trì/khả năng debug có giúp giảm operational risk không?
- Có cách đặt fake ticker hoặc kiểm thử clock/race đáng tin cậy không?
- Thư viện cache local có đáp ứng phạm vi một JVM hay cần cả L2 Redis/invalidation?

### 16.2. Một decision tree tối giản

```text
Dữ liệu bất biến, nhỏ, không expiration/eviction?
  ├─ Có → Map/immutable structure có thể đủ.
  └─ Không →
      Cần cache local có TTL/eviction/loading/concurrency?
        ├─ Có → Ưu tiên Caffeine hoặc provider JVM phù hợp.
        └─ Không → Kiểm tra có thực sự cần cache không.

      Ứng dụng Spring cần abstraction/declarative?
        └─ Dùng Spring Cache + provider sau khi xác minh scope/proxy.

      Cần chia sẻ cache giữa nhiều JVM?
        └─ Cân nhắc Redis/L2 và quy tắc invalidation/version.

      Có yêu cầu đặc thù chưa được đáp ứng?
        └─ Viết adapter/policy trên engine; đừng vội viết lại engine.
```

## 17. Kế hoạch chuyển từ cache tự viết sang Caffeine

### Bước 1 — Ghi lại hợp đồng hiện tại

Liệt kê cache key, dữ liệu value, TTL thực tế, cách eviction, điều kiện cache 404, invalidation, read-your-writes và source fallback. Nếu code cũ đang dựa vào hành vi bất thường (ví dụ null nghĩa “đã kiểm tra không tồn tại”), thay provider có thể thay đổi correctness.

### Bước 2 — Tạo một facade ổn định

```java
interface ProductCachePort {
    Optional<ProductView> get(ProductKey key);
    void invalidate(ProductKey key);
}
```

Service nghiệp vụ phụ thuộc vào `ProductCachePort`, implementation có thể là map cũ hoặc Caffeine. Tuy nhiên hãy đặt rõ semantics: `get` trong interface trên có load nguồn không? Trong ví dụ này, **interface nên được đặt tên/ghi tài liệu cụ thể** vì `get` không phân biệt read-through với peek. Một thiết kế dễ hiểu hơn:

```java
interface ProductReadThroughCache {
    Optional<ProductView> loadOrGet(ProductKey key);
    void invalidate(ProductKey key);
}
```

Với facade rõ nghĩa, đổi provider không yêu cầu sửa toàn bộ API và giảm rủi ro dùng nhầm miss semantics.

### Bước 3 — Chuyển từng namespace hoặc nhóm key

Không đổi tất cả cache trong một lần. Chọn một cache nhỏ/ít nhạy cảm, giữ TTL/key/version/negative policy tương đương, chạy canary. Không chạy đồng thời hai engine rồi ghi đè chéo mà không có quy tắc nguồn/version: làm vậy có thể tạo cache stale khó chẩn đoán.

### Bước 4 — So số liệu và bảo đảm fallback

Đo baseline map cũ và Caffeine theo cùng workload: API p95/p99, origin QPS, GC/heap, hit/miss, TTL/eviction, exception, version. Nếu không đạt, rollback bằng feature flag/adaptor hoặc cấu hình đã thử, **không cần xây thêm hàng loạt cơ chế custom để vá library**.

### Bước 5 — Giảm mã kỹ thuật trùng lặp

Sau khi nghiệm thu, xóa các thread cleanup tự viết, LRU/TTL map code, custom global locks và metrics bị đếm trùng **theo quy trình thay đổi được kiểm soát**. Giữ phần logic nghiệp vụ, invalidation/distributed coordination và observability thật sự cần thiết.

## 18. Runbook khi cache JVM gây sự cố

| Tín hiệu | Khả năng nguyên nhân | Hành động điều tra/giảm tác động |
| --- | --- | --- |
| Heap/GC tăng | Giá trị quá lớn, unbounded cache, in-flight loads | Kiểm tra size/weight, allocation, memory profiles; giảm admission/load |
| Origin QPS tăng khi restart | L1 cold trên nhiều instance | Stagger rollout, prewarm có budget, single-flight/bulkhead |
| Hit rate tụt sau deploy | Key/schema đổi, TTL quá ngắn, chưa warm | So key normalization, cache version, eviction, TTL |
| p99 tăng nhưng hit rate cao | GC, lock, executor queue, remote cache latency | Trace hit path, GC pauses, network/pool, waiting time |
| 404 kéo dài sau create | Negative cache TTL/invalidation sai | Invalidate after commit, giảm TTL, kiểm tra version |
| Instance khác trả bản cũ | L1 invalidation không phân tán | Xác minh event delivery, version/read path hoặc bypass |
| Redis outage làm DB nghẽn | Fallback miss toàn bộ xuống source | Circuit breaker, rate limit, loader bulkhead, deadline |
| Loader timeout hàng loạt | Nguồn lỗi hoặc retry không giới hạn | Giảm concurrency, giới hạn retry, mở circuit |
| Nhiều key bị eviction | Working set > budget hoặc weight sai | Điều chỉnh admission/TTL/capacity theo số đo, không chỉ tăng RAM |
| Cache hit nhưng dữ liệu sai | Sai key, stale value, mutable object | Kiểm tra tenant, version, invalidation, immutable value |

Không `invalidateAll` toàn production hay tăng TTL vô hạn chỉ để chữa dashboard hit rate. Invalidation diện rộng làm lạnh cache và có thể gây stampede; TTL quá dài gây stale. Khi sự cố ảnh hưởng dữ liệu quan trọng, ưu tiên nguồn có thẩm quyền và chính sách fail-safe.

## 19. Bài thực hành: thay `ConcurrentHashMap` bằng Caffeine

### 19.1. Bối cảnh

Một ứng dụng có cache tự viết:

```text
Map<ProductKey, ProductView> map
Không TTL, không max size, get/put riêng, không stats.
Nguồn database trung bình 40 ms/read.
Traffic gồm một hot key P42, nhiều cold keys và một nhóm key không tồn tại.
```

Mục tiêu: dùng Caffeine để giảm duplicate loads và kiểm soát memory, nhưng giữ đúng freshness của sản phẩm. Bài test có ít nhất **hai JVM** ở phần kiểm tra phạm vi local.

### 19.2. Các bước

1. Đo baseline `get/put` cũ trên 100 request đồng thời cùng `P42`; đếm **số lần repository thực sự được gọi**.
2. Chuyển sang `LoadingCache.get`, giữ cùng loader timeout; chạy lại để đo single-flight trong từng JVM.
3. Đặt `maximumSize` phù hợp với working set, sau đó tăng số key vượt budget để đo eviction và heap/GC.
4. Chọn `expireAfterWrite` có trần tuổi dựa trên yêu cầu nghiệp vụ; đo miss và origin QPS khi TTL hết.
5. Bổ sung negative result có TTL ngắn hoặc policy riêng; tạo ID mới sau một 404 để kiểm tra invalidation.
6. Cho DB commit v8 trong khi loader đang đọc v7; kiểm tra version guard và kết quả API.
7. Dùng `recordStats()` và API request histogram; phân biệt cache hit rate với số source calls được tránh.
8. Khởi động JVM B: xác nhận local Caffeine chưa có entry của JVM A, không gọi đó là lỗi library.
9. Nếu thêm Redis L2, mô phỏng outage/cold miss để kiểm tra fallback budget.
10. So sánh p95/p99, origin QPS, heap, GC, correctness với baseline trước khi kết luận.

### 19.3. Ma trận nghiệm thu

| Bài kiểm tra | Kỳ vọng |
| --- | --- |
| Concurrent miss cùng key | Trong một cache instance, loader được gộp theo API hợp đồng |
| Concurrent miss nhiều key | Có global source concurrency limit ngoài cache library khi cần |
| Memory pressure | Cache có budget size/weight; không OOM do quá nhiều in-flight |
| TTL | Không trả entry quá hạn theo policy; refresh nếu bật được kiểm thử |
| Not found | Không nhầm null/404 với source timeout |
| Create sau 404 | Negative entry được invalidation/expire đúng hạn |
| Update/delete | Không phục vụ phiên bản bị cấm hoặc hồi sinh bản bị xóa |
| Spring Cache | Interception hoạt động qua proxy; self-invocation được phát hiện |
| Multi-JVM | Giới hạn local được mô tả; có chiến lược phối hợp nếu cần |
| Outage | Source không bị retry storm; deadline, bulkhead, fallback hợp lệ |
| Observability | Có hit/miss/eviction/load stats và API p99/source QPS thật |

## 20. Những sai lầm thường gặp

**Sai lầm 1: “`ConcurrentHashMap` thread-safe nên `get → DB → put` chỉ chạy một lần.”** Các thao tác riêng lẻ an toàn, nhưng toàn chuỗi không atomic; nhiều thread có thể cùng miss.

**Sai lầm 2: “Thêm một global `synchronized` là tương đương thư viện.”** Global lock có thể chặn các key độc lập; TTL/eviction/refresh/metrics vẫn phải tự làm.

**Sai lầm 3: “`maximumSize(10_000)` nghĩa cache luôn dùng đúng 10.000 × 1 KiB RAM.”** Kích thước value và overhead khác nhau; `maximumSize` không phải byte limit.

**Sai lầm 4: “`maximumWeight` tự theo dõi live heap byte kể cả sau khi value bị sửa.”** Weight là phép đo do ứng dụng định nghĩa và không tự cập nhật theo mọi mutation nội bộ.

**Sai lầm 5: “`refreshAfterWrite` bảo đảm dữ liệu luôn mới sau ngưỡng thời gian.”** Refresh còn phụ thuộc lượt truy cập, loader, executor và failure; cần freshness contract.

**Sai lầm 6: “Caffeine có loading atomic nên không còn race với database update.”** Loader cũ vẫn có thể publish/return bản cũ sau invalidation; cần version/generation guard.

**Sai lầm 7: “Bốn JVM dùng Caffeine là bốn Redis replicas được quản lý.”** Local caches độc lập, không tự đồng bộ dữ liệu hay failover.

**Sai lầm 8: “`@Cacheable(sync = true)` tạo distributed lock mạnh.”** Phụ thuộc provider và phạm vi; không bảo đảm toàn cluster.

**Sai lầm 9: “Spring Cache abstraction tự quyết định TTL, eviction, invalidation DB.”** Provider quyết định cache engine; transaction/event nghiệp vụ do ứng dụng thiết kế.

**Sai lầm 10: “Loader trả null là negative cache được lưu.”** Caffeine không dùng null như entry thường; cần mô hình not-found có chủ đích.

**Sai lầm 11: “Cache hit rate cao là đủ để chọn library.”** Phải đo p95/p99, origin QPS, GC/heap, consistency, error handling.

**Sai lầm 12: “Thư viện loại bỏ nhu cầu test concurrency.”** Library xử lý cơ chế chung; integration với loader, timeout, transactions, multi-JVM vẫn cần kiểm thử.

**Sai lầm 13: “Local cache khiến request luôn nhanh hơn Redis/DB.”** Payload lớn/GC/lock contention có thể làm p99 xấu; đo workload thật.

**Sai lầm 14: “Dùng thư viện thì không cần quản lý dependencies.”** Cần kiểm tra version, compatibility, security updates, lifecycle và license.

## 21. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao `ConcurrentHashMap.get` và `put` đều an toàn đồng thời nhưng mã `get → repository.load → put` vẫn gây nhiều lần đọc nguồn?

*Gợi ý:* Từng thao tác thread-safe không biến toàn chuỗi thành atomic; nhiều thread có thể cùng thấy miss trước khi có giá trị.

**Câu 2.** Khi nào dùng `Map.of` có thể hợp lý hơn Caffeine?

*Gợi ý:* Dữ liệu nhỏ, bất biến, không cần TTL, eviction, loader hoặc refresh.

**Câu 3.** Khác biệt giữa `maximumSize` và `maximumWeight` là gì?

*Gợi ý:* Một bên giới hạn số entry, một bên giới hạn tổng trọng số do `weigher` định nghĩa; cả hai không trực tiếp bằng RAM vật lý.

**Câu 4.** Caffeine local có thể tránh hai thread cùng nạp `P42` trên một JVM. Hai JVM A/B cùng miss `P42` có thể tạo bao nhiêu lần đọc nguồn?

*Gợi ý:* Có thể mỗi JVM có một loader riêng, tức ít nhất hai trong tình huống này nếu không có L2/coordination khác.

**Câu 5.** `expireAfterWrite` và `refreshAfterWrite` khác nhau ra sao?

*Gợi ý:* Expiration loại entry khỏi đường hit theo tuổi; refresh kích hoạt nạp lại khi điều kiện thỏa, có thể vẫn trả giá trị hiện tại trong lúc reload và không bảo đảm ngay lập tức mới nhất.

**Câu 6.** Tại sao cache `Optional.empty()` cùng TTL với positive entry có thể làm người dùng tiếp tục thấy 404 sau khi tạo sản phẩm?

*Gợi ý:* Negative entry vẫn còn hạn; cần invalidation sau INSERT hoặc TTL/freshness policy phù hợp.

**Câu 7.** Spring `@Cacheable` không chạy khi service gọi phương thức cacheable từ chính bean của mình trong cấu hình proxy thông thường. Nên làm gì?

*Gợi ý:* Gọi qua proxy/bean boundary phù hợp hoặc dùng cache adapter trực tiếp; test thực.

**Câu 8.** Nếu cache library có stats báo hit rate 95%, có đủ để kết luận nguồn đã giảm 95% lượt gọi chưa?

*Gợi ý:* Không; refresh, warm-up, bypass, single-flight, retry và fan-out làm số actual origin calls khác hit/miss.

**Câu 9.** Trong ví dụ 40.000 entry × 4 KiB trên bốn JVM, tổng payload nếu cả bốn giữ cùng working set xấp xỉ bao nhiêu?

*Gợi ý:* 156,25 MiB/JVM × 4 = 625 MiB payload, chưa tính heap/cache overhead.

**Câu 10.** Loader đọc v7 từ replica chậm, writer commit v8 và invalidate, loader sau đó muốn ghi v7. Thư viện cache có tự xử lý mọi tình huống này không?

*Gợi ý:* Không; cần version/generation/tombstone hoặc đọc nguồn có thẩm quyền theo contract, và kiểm tra cả response path.

**Câu 11.** Tại sao test `sourceCalls==1` có thể PASS dù hai thread chưa thực sự cạnh tranh load?

*Gợi ý:* Thread thứ hai có thể bắt đầu sau khi loader đầu hoàn thành; cần barrier đảm bảo overlap.

**Câu 12.** Cache JVM bị GC pause dài dù lookup thường rất nhanh. KPI nào phải xem để quyết định giữ Caffeine?

*Gợi ý:* API p95/p99, allocation, live heap, GC pause, source/Redis QPS và correctness, không chỉ microbenchmark `get`.

**Câu 13.** Khi nào một adapter tùy biến trên Caffeine hợp lý hơn tự viết một engine LRU+TTL?

*Gợi ý:* Khi cần policy/version/invalidation nghiệp vụ đặc thù nhưng cơ chế eviction/concurrency/expiration chung đã có thư viện đảm trách.

## Ghi nhớ

**Đừng để một `ConcurrentHashMap` dần trở thành cache engine tự viết gồm TTL, LRU, global lock, refresh thread và metrics rời rạc.** Khi cần bounded memory, expiration, atomic loading, eviction, statistics hay async refresh, ưu tiên đánh giá **Caffeine** hoặc cache provider trưởng thành. Với ứng dụng Spring, dùng **Spring Cache + CacheManager** như abstraction phù hợp; `@Cacheable` không thay provider hoặc tạo transaction DB–cache.

Trong **DATA_CACHING**, dùng thư viện để giảm mã hạ tầng và rủi ro concurrency, nhưng **ứng dụng vẫn sở hữu quyết định cache key, freshness, invalidation, sourceVersion, negative cache, deadline và cách fallback**. Caffeine hoạt động trong **một JVM**; khi cần chia sẻ dữ liệu nhiều instance, kết hợp Redis/multi-tier và điều phối invalidation một cách có chủ đích. Thành công phải được chứng minh bằng **p95/p99, origin QPS, hit/miss, memory/GC và dữ liệu trả đúng phiên bản**, không chỉ bằng số dòng mã được xóa hoặc tên thư viện đã chọn.
