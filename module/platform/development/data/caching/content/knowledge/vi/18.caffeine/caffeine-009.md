# Theo dõi thống kê, thông báo loại bỏ và lỗi bộ nạp

## 1. Tại sao cache chạy nhanh vẫn có thể là một vấn đề vận hành?

Một cache trong JVM như **Caffeine** có thể giảm thời gian đọc từ hàng chục mili giây xuống gần như chi phí truy cập bộ nhớ. Tuy nhiên, việc một request nhận được kết quả nhanh chưa chứng minh thiết kế cache đang đúng. Cần trả lời thêm:

- Bao nhiêu request **hit**, bao nhiêu request **miss**, và xu hướng thay đổi theo giờ?
- Bao nhiêu lần ứng dụng thực sự gọi **loader** tới database/API? Loader có chậm, lỗi hoặc bị từ chối vì quá tải không?
- Vì sao entry biến mất: do **hết TTL**, do **quá giới hạn kích thước**, do **invalidation tường minh**, do **thay giá trị**, hay do **garbage collection**?
- Khi cache miss hàng loạt, database có chịu một đợt tải bất ngờ không?
- Có giá trị sai hoặc cũ tồn tại dù hit rate rất cao không?

Caffeine cung cấp ba nhóm công cụ liên quan trực tiếp đến bài này:

1. **Thống kê `CacheStats`** bằng `recordStats()` và `cache.stats()`.
2. **Thông báo loại bỏ entry** qua `RemovalListener` hoặc **thông báo eviction tự động** qua `evictionListener`, kèm `RemovalCause`.
3. **Quan sát thành công/thất bại của loader** trong `LoadingCache` và `AsyncLoadingCache`, kết hợp logging, metrics và chính sách xử lý lỗi tại service.

Bài thuộc chương **Caffeine** của module **DATA_CACHING**. Mục tiêu module là thiết kế cache giảm độ trễ và tải nguồn mà vẫn kiểm soát tính đúng đắn, độ mới và dung lượng, đồng thời áp dụng Caffeine, Redis và Spring Cache rồi đo hiệu quả vận hành.

Sau bài này, bạn sẽ có thể:

- Bật và đọc metric Caffeine đúng mẫu số, phân biệt **số request miss** với **số loader thật**.
- Diễn giải từng nguyên nhân loại bỏ; không nhầm eviction tự động với `invalidate` chủ động.
- Thiết kế listener nhẹ, không gây lỗi nghiệp vụ, không dùng làm kênh sự kiện bền vững.
- Xử lý loader ném exception, hoàn tất future lỗi, timeout, nguồn trả “không tồn tại” và refresh thất bại.
- Kiểm thử thời gian hết hạn mà không cần `Thread.sleep`, kiểm tra cảnh báo và bảo vệ nguồn khi cache gặp sự cố.

## 2. Ba đường quan sát, ba câu hỏi khác nhau

```mermaid
flowchart LR
    R["Request đọc khóa K"] --> C["Caffeine Cache"]
    C -->|HIT| H["Trả value"]
    C -->|MISS| L["Loader tới DB / API"]
    L -->|Thành công| P["Có thể đưa value vào cache"]
    L -->|Thất bại| E["Báo lỗi / fallback theo policy"]
    C -. "CacheStats" .-> S["Hit, miss, load, thời gian, eviction"]
    C -. "RemovalListener" .-> N["EXPLICIT, REPLACED, EXPIRED, SIZE, COLLECTED"]
    N --> O["Metrics nguyên nhân loại bỏ"]
    E --> F["Error log, retry, cảnh báo, nguồn tải"]
```

**Đọc CacheStats** giúp biết *cache đang hoạt động như thế nào*. **Removal notifications** giúp biết *entry đã rời cache vì sao*. **Loader instrumentation** giúp biết *đằng sau một miss có chuyện gì xảy ra và nguồn dữ liệu có khỏe không*.

Ba dòng dữ liệu có thể không cùng số đếm:

| Câu hỏi | Dữ liệu quan sát chính | Lưu ý |
| --- | --- | --- |
| Bao nhiêu lượt tra cache hit/miss? | `hitCount`, `missCount` | Phụ thuộc API truy cập cache và phạm vi instance |
| Bao nhiêu phép nạp thành công/thất bại? | `loadSuccessCount`, `loadFailureCount` | Một loader có thể phục vụ nhiều waiter |
| Loader chậm bao nhiêu? | `totalLoadTime`, `averageLoadPenalty`; timer tại nguồn | CacheStats không thay thế phân bố p95/p99 |
| Bao nhiêu entry bị tự động loại bỏ? | `evictionCount`, `evictionWeight` | Không đồng nghĩa mọi removal |
| Vì sao một entry bị remove? | `RemovalCause` tại listener | Callback có thể bất đồng bộ hoặc đến trễ |
| Database có quá tải? | QPS/latency/error/connection ở nguồn | Hit rate cao không tự chứng minh nguồn khỏe |

## 3. Bật thống kê Caffeine bằng `recordStats()`

Mặc định, muốn có các con số hit/miss/load hữu ích phải **bật việc ghi thống kê** trong cấu hình cache. Ví dụ cho một cache thủ công:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.stats.CacheStats;
import java.time.Duration;

Cache<String, ProductSnapshot> products = Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterWrite(Duration.ofMinutes(5))
    .recordStats()
    .build();

products.put("SKU-42", loadImmutableSnapshot("SKU-42"));

ProductSnapshot a = products.getIfPresent("SKU-42");    // hit
ProductSnapshot b = products.getIfPresent("SKU-UNKNOWN"); // miss

CacheStats stats = products.stats();
System.out.println("hits=" + stats.hitCount());
System.out.println("misses=" + stats.missCount());
System.out.println("hitRate=" + stats.hitRate());
```

Đoạn ví dụ giả định `ProductSnapshot` là một value object bất biến và `loadImmutableSnapshot` được ứng dụng định nghĩa. Các dòng trên thuộc một phương thức/lớp Java phù hợp, không phải một file Java độc lập.

**Điểm quan trọng:** `products.put(...)` là thao tác **ghi entry thủ công**. Nó không phải một lần gọi loader qua Caffeine, nên không được mặc nhiên tính vào `loadSuccessCount` như một cache load được Caffeine đo. Muốn quan sát chi phí nạp thủ công, bạn phải đo riêng đoạn `loadImmutableSnapshot` hoặc dùng API tải có Caffeine quản lý.

### 3.1. Một bảng các trường của `CacheStats`

| Trường/phương thức | Ý nghĩa thực hành |
| --- | --- |
| `hitCount()` | Số lượt tra cache được ghi nhận là hit |
| `missCount()` | Số lượt tra được ghi nhận là miss |
| `requestCount()` | Tổng lượt tra được ghi nhận: hit + miss |
| `hitRate()` | Tỷ lệ hit trên các lượt tra được ghi nhận |
| `missRate()` | Tỷ lệ miss tương ứng |
| `loadSuccessCount()` | Số lần nạp mà thống kê của Caffeine ghi nhận là thành công |
| `loadFailureCount()` | Số lần nạp mà thống kê của Caffeine ghi nhận là thất bại |
| `loadCount()` | Tổng số lần nạp được thống kê |
| `totalLoadTime()` | Tổng thời lượng của các lần nạp được đo, tính bằng **nanosecond** |
| `averageLoadPenalty()` | Chi phí thời gian nạp trung bình theo các lần được ghi nhận, tính bằng **nanosecond** |
| `evictionCount()` | Số entry bị **evict tự động** theo cơ chế cache |
| `evictionWeight()` | Tổng trọng số của entry bị eviction theo cách cache đo |

Đây là thống kê **tích lũy từ khi cache/counter được tạo**, không phải số liệu riêng của 5 phút gần nhất. Nếu ứng dụng restart, các counter của instance mới bắt đầu lại. Nếu dùng `CacheStats` mà chưa bật `recordStats()`, không được suy rằng các con số mặc định bằng 0 chứng minh hệ thống không có cache hit/miss.

### 3.2. Hit và miss không đồng nghĩa “đã đọc database”

Ví dụ hai mươi request đồng thời gọi một khóa chưa có:

```text
20 caller tra cùng K
20 caller có thể được ghi nhận miss theo đường truy cập
1 công việc nạp K được đồng bộ/gộp trong cùng cache instance
19 caller khác chờ hoặc dùng kết quả của công việc đầu
```

**Hai mươi miss không nhất thiết là hai mươi truy vấn database.** Caffeine hỗ trợ phối hợp nạp theo khóa qua một số API; số loader thực phụ thuộc phương thức bạn gọi, đường miss, cấu hình async và phạm vi các instance. Ngược lại, nếu ứng dụng tự gọi repository rồi `put` mà không dùng cơ chế coalescing, số truy vấn nguồn có thể lớn hơn dự đoán từ metric load của cache.

## 4. Đọc tỷ lệ thống kê đúng theo cửa sổ thời gian

Trong dashboard, cần so sánh **phần tăng của các counter trong cùng một khoảng thời gian**, thay vì lấy hai tổng từ lúc khởi động của hai replica có tuổi khác nhau.

Giả sử tại đầu và cuối 1 phút:

| Counter | Đầu phút | Cuối phút | Tăng trong phút |
| --- | ---: | ---: | ---: |
| `hitCount` | 90.000 | 99.000 | 9.000 |
| `missCount` | 10.000 | 11.000 | 1.000 |
| `loadSuccessCount` | 1.500 | 1.650 | 150 |
| `loadFailureCount` | 5 | 10 | 5 |

Ta có:

```text
windowHitRate = 9.000 / (9.000 + 1.000) = 90%

windowLoadFailureRate = 5 / (150 + 5) ≈ 3,23%

missesPerActualRecordedLoad ≈ 1.000 / 155 ≈ 6,45
  (chỉ là tỷ số quan sát; không tự chứng minh mức gộp yêu cầu)
```

Chỉ diễn giải tỷ số cuối khi hiểu cách loader được đếm, có refresh, nạp thủ công hay load thất bại không, và việc đo có cùng phạm vi. Các con số ở đây là **ví dụ giả định**.

### Bốn sai lầm dễ gặp

1. **Lấy số tích lũy làm tốc độ:** `missCount=100.000` không nói miss/s là bao nhiêu.
2. **Chia cho mẫu số bằng 0:** một cửa sổ không có request không được coi là tín hiệu cache vừa đạt chất lượng phục vụ 100%.
3. **Trộn nhiều vùng cache:** cache catalog có 99% hit không thể bù chất lượng cache permission chỉ có 50% hit nếu permission yêu cầu dữ liệu chính xác.
4. **Chỉ nhìn hit rate:** một cache sai phiên bản nhưng luôn hit vẫn có thể gây lỗi nghiệp vụ.

Nên theo dõi ít nhất theo `cacheName`, `instance`/service và đôi khi theo mức ưu tiên nghiệp vụ. Không đưa **mỗi cache key, SKU, user ID hoặc tenant ID không giới hạn** vào label metric: cardinality có thể làm quá tải hệ thống quan sát và tạo rủi ro riêng tư.

## 5. Caffeine chỉ đo phần thao tác đi qua API mà nó quản lý

Ứng dụng có thể truy cập cache theo nhiều cách:

```java
products.getIfPresent(key);
products.get(key, k -> repository.load(k));
products.asMap().get(key);
products.put(key, newValue);
products.invalidate(key);
```

**Không được mặc định mọi dòng đều tăng cùng một bộ counter.** Các thao tác truy vấn, nạp qua mapping function, truy cập qua view `asMap()`, ghi thủ công và invalidation có cách thống kê khác nhau. Nếu muốn đo thực sự bao nhiêu lượt truy cập nguồn, hãy đo tại **source adapter** hoặc repository, không lấy `missCount` làm chỉ số QPS database.

Với `LoadingCache`, loader được Caffeine quản lý thường là điểm thuận tiện để thống kê load. Với `Cache` thủ công, nếu phương thức tự đọc database và `put`, cần timer/error counter riêng.

### 5.1. Đo loader thực, không chỉ một event hit/miss

```text
request → L1 cache hit
request → L1 miss → L2 Redis hit
request → L1 miss → L2 miss → DB load
request → L1 miss → Redis timeout → DB fallback
request → L1 miss → overload/reject
```

Cùng một lần L1 miss nhưng chi phí nguồn và hành vi lỗi khác nhau hoàn toàn. Nếu chỉ gắn nhãn “miss”, sẽ khó phát hiện Redis outage đang đẩy mọi traffic xuống DB.

## 6. Xuất metric bằng Micrometer và Spring Boot

Khi dùng Micrometer, có thể gắn metric cho cache Caffeine và hiển thị qua hệ thống quan sát đang dùng. Ví dụ **theo một cache native do ứng dụng sở hữu**:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.binder.cache.CaffeineCacheMetrics;
import java.time.Duration;

final class ProductCacheModule {
    private final Cache<String, ProductSnapshot> products;

    ProductCacheModule(MeterRegistry registry) {
        this.products = Caffeine.newBuilder()
            .maximumSize(10_000)
            .expireAfterWrite(Duration.ofMinutes(5))
            .recordStats()
            .build();

        CaffeineCacheMetrics.monitor(registry, products, "products");
    }
}
```

Đoạn này giả định dự án đã khai báo dependencies Caffeine, Micrometer và một registry tương ứng. **Tên metric thực tế và nhãn** có thể khác theo phiên bản Micrometer, naming convention và hệ thống xuất metric; không hard-code một dashboard dựa vào tên chưa kiểm tra.

Với Spring Cache sử dụng `CaffeineCacheManager`, có thể cấu hình:

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import org.springframework.cache.CacheManager;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import java.time.Duration;

@Configuration
class CacheConfig {
    @Bean
    CacheManager cacheManager() {
        CaffeineCacheManager manager =
            new CaffeineCacheManager("productDetails");
        manager.setCaffeine(Caffeine.newBuilder()
            .maximumSize(10_000)
            .expireAfterWrite(Duration.ofMinutes(5))
            .recordStats());
        return manager;
    }
}
```

Spring Boot Actuator/Micrometer có thể tự động ràng buộc các cache **do ứng dụng quản lý và được nhận diện tại thời điểm bind**, tùy cấu hình/phiên bản. Nếu cache được tạo động sau lúc meter được bind, cần xác nhận nó đã được ghi nhận; không giả định “bật Actuator là mọi cache động sẽ xuất hiện”.

### 6.1. Chỉ bật thống kê là chưa đủ

Một dashboard tốt vẫn cần:

- **HTTP request rate**, error rate, p95/p99.
- **DB/API source QPS**, timeout, connection pool và latency p95/p99.
- **Redis L2 hit/miss và lỗi** nếu có cache nhiều tầng.
- **Loader rejection, retry, circuit breaker** và các đường fallback.
- **Stale value/version mismatch** nếu hợp đồng yêu cầu độ mới cụ thể.

Metric load penalty trung bình của Caffeine **không thay thế** timer/histogram phân bố độ trễ tại source; nếu 99% load 5 ms nhưng 1% mất 5 giây, giá trị trung bình dễ che tail latency.

## 7. `RemovalCause`: lý do một entry rời cache

Với Caffeine, thông báo loại bỏ có thể chỉ ra nguyên nhân qua `RemovalCause`:

| `RemovalCause` | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `EXPLICIT` | Ứng dụng chủ động xóa entry | `cache.invalidate("SKU-42")` hoặc clear thủ công |
| `REPLACED` | Mapping được thay bằng value khác theo một thao tác cập nhật | `cache.put(K, newValue)` thay entry cũ |
| `EXPIRED` | Entry hết hạn theo chính sách expiration | `expireAfterWrite` hoặc `expireAfterAccess` |
| `SIZE` | Entry bị loại do giới hạn sức chứa hoặc chính sách admission/eviction | `maximumSize`, `maximumWeight` |
| `COLLECTED` | Key hoặc value bị GC thu gom khi dùng chính sách tham chiếu phù hợp | `weakKeys`, `weakValues` hoặc `softValues` |

**Mặc định `maximumSize` không có nghĩa mọi lần thêm một entry sẽ loại đúng entry cũ nhất.** Caffeine dùng chính sách thay thế có tính đến mô hình truy cập; trong test nên xác minh tổng số và cause, không tự đoán chính xác nạn nhân nếu API không cam kết.

### 7.1. “Removal” không phải lúc nào cũng là “eviction”

```text
cache.invalidate(K)         → removal với EXPLICIT
cache.put(K, replacement)   → có thể removal với REPLACED
cache cleanup expired K     → removal với EXPIRED
cache evict do maximumSize  → removal với SIZE
GC thu gom weak value       → removal với COLLECTED
```

Theo `RemovalCause.wasEvicted()`, các nguyên nhân **tự động** như `SIZE`, `EXPIRED`, `COLLECTED` được phân biệt với hành động chủ động như `EXPLICIT` và `REPLACED`. Điều này quan trọng vì `evictionCount` không nên được coi là tổng số mọi lệnh xóa/thay.

**Không phải mọi `put` đều bắt buộc tạo một callback `REPLACED`:** nếu thao tác không thật sự thay một mapping theo ngữ nghĩa API, không nên suy từ số lần gọi put ra số removal notification tương ứng.

## 8. `RemovalListener` và `evictionListener` khác nhau thế nào?

Caffeine có hai hook phục vụ các nhu cầu khác nhau:

| Đặc điểm | `removalListener(...)` | `evictionListener(...)` |
| --- | --- | --- |
| Phạm vi nguyên nhân | Thông báo các lần remove, kể cả explicit/replace và eviction tự động | Chỉ quan tâm eviction tự động theo cause thích hợp |
| Ngữ nghĩa callback | Theo cơ chế notification **bất đồng bộ qua executor** | Notification eviction **đồng bộ** ở đường xử lý tương ứng |
| Mức ảnh hưởng khi callback nặng | Gây backlog executor, trễ quan sát, tốn tài nguyên nền | Có thể tăng latency/contension của đường cache |
| Dùng tốt cho | Logging/metric/điều tra nguyên nhân mọi removal | Logic rất nhẹ cần phản ứng trực tiếp trước eviction tự động |
| Có bền vững qua process crash? | **Không** | **Không** |
| Có bảo đảm một sự kiện nghiệp vụ sau DB commit? | **Không** | **Không** |

Cơ chế bất đồng bộ/cụ thể của callback phụ thuộc cấu hình executor và phiên bản triển khai. **Không nên dựa vào thứ tự callback như một log giao dịch**; entry có thể đã bị loại trước lúc listener bất đồng bộ được thực thi.

### 8.1. Ví dụ bắt cause bằng một listener nhẹ

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.RemovalCause;
import com.github.benmanes.caffeine.cache.RemovalListener;
import java.time.Duration;
import java.util.concurrent.atomic.LongAdder;

LongAdder automaticEvictions = new LongAdder();
LongAdder explicitRemovals = new LongAdder();
LongAdder replacements = new LongAdder();

RemovalListener<String, ProductSnapshot> listener = (key, value, cause) -> {
    // Callback phải ngắn, không gọi DB/network, không làm nặng request.
    if (cause.wasEvicted()) automaticEvictions.increment();
    if (cause == RemovalCause.EXPLICIT) explicitRemovals.increment();
    if (cause == RemovalCause.REPLACED) replacements.increment();
};

Cache<String, ProductSnapshot> cache = Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterWrite(Duration.ofMinutes(5))
    .recordStats()
    .removalListener(listener)
    .build();
```

Các biến `LongAdder` phục vụ minh họa. Trong production, có thể xuất bộ đếm theo **cause enum cố định** thay vì tạo time series theo từng key. Nếu cache dùng weak/soft reference, key hoặc value trong callback có thể không còn khả dụng; không dereference chúng mà không kiểm tra null theo hợp đồng listener.

**Cảnh báo double counting:** `automaticEvictions` ở ví dụ là metric listener, còn `cache.stats().evictionCount()` là metric tích lũy của cache. Nếu xuất cả hai, **đừng cộng chúng thành một tổng “số entry bị loại”**; chúng có thể đo hai góc nhìn về cùng một hiện tượng, với độ trễ thông báo khác nhau.

### 8.2. Khi nào nên dùng `evictionListener`?

Chỉ dùng khi thật sự cần phản ứng với **eviction tự động** mà không muốn nhận event `EXPLICIT`/`REPLACED`. Ví dụ:

```java
Cache<String, ProductSnapshot> cache = Caffeine.newBuilder()
    .maximumSize(1_000)
    .evictionListener((String key, ProductSnapshot value, RemovalCause cause) -> {
        // Chỉ ví dụ: cập nhật counter trong bộ nhớ, thao tác phải nhẹ.
        evictionCounter.increment();
    })
    .build();
```

Giả định `evictionCounter` là một counter thread-safe do ứng dụng quản lý. Không đặt gọi HTTP, ghi database, xử lý JSON lớn hay giữ lock dài trong callback eviction đồng bộ. Callback không phải một transaction boundary và có thể chạy trong bối cảnh mà độ trễ trực tiếp ảnh hưởng hoạt động cache.

### 8.3. Vì sao `removalListener` không phù hợp làm kênh sự kiện tin cậy?

- Callback chạy trên executor có thể bị trễ, bị từ chối khi executor quá tải hoặc không kịp chạy trước khi process tắt.
- Một instance Caffeine chỉ quan sát **cache của chính JVM đó**, không thông báo cho mọi pod.
- Thứ tự callback không phải một thứ tự commit database.
- Listener không bảo đảm at-least-once/ exactly-once delivery tới một hệ thống bên ngoài.
- Nếu callback thất bại, ứng dụng cần metric/log; đừng giả định Caffeine sẽ phát lại như một message queue.

Khi cần thông báo **đã commit thay đổi nghiệp vụ**, hãy dùng event/outbox có hợp đồng rõ. Removal listener phù hợp hơn để **đo và chẩn đoán tình trạng của cache**.

## 9. Thời điểm nhận thông báo không nhất thiết là thời điểm hết hạn

Với expiration, một entry có thể trở nên **không hợp lệ để đọc** khi hết TTL, nhưng việc dọn vật lý và phát notification có thể diễn ra khi cache thực hiện maintenance, khi có request/ghi mới hoặc khi dùng scheduler phù hợp.

```text
t=0s    PUT K với expireAfterWrite(60s)
t=60s   Entry đã vượt hạn sử dụng theo policy
t=65s   Một lần get/maintenance phát hiện, loại entry
t>=65s  RemovalListener bất đồng bộ nhận EXPIRED
```

Các mốc chỉ minh họa. **Đừng diễn giải “notification nhận lúc t=65s” thành “entry hợp lệ đến t=65s”.** Không nên dùng thời gian callback để suy chính xác TTL. Tương tự, `estimatedSize()` có thể mang tính xấp xỉ vì maintenance chưa chạy, không nên dùng như bộ đếm chính xác từng mili-giây.

### 9.1. Dùng `cleanUp()` trong test có kiểm soát

`cache.cleanUp()` yêu cầu cache thực hiện maintenance cần thiết. Nó rất hữu ích trong kiểm thử expiration/eviction, nhưng không biến cache thành một bộ lập lịch chuẩn cho nghiệp vụ, và không bảo đảm notification bất đồng bộ được xử lý ngay nếu executor chưa chạy.

Trong môi trường production, không nên xây một vòng lặp gọi `cleanUp` liên tục chỉ để “đuổi theo TTL”; đo overhead trước, và dùng API scheduler/policy phù hợp khi cần prompt expiration.

## 10. Những việc tuyệt đối không đặt trong callback removal

Không nên dùng listener để:

1. **Gửi sự kiện thanh toán/đơn hàng:** notification của cache không phải giao dịch nghiệp vụ.
2. **Xóa dữ liệu nguồn vì cache bị SIZE eviction:** cache là bản sao, eviction không có nghĩa xóa record database.
3. **Gọi lại `cache.get(K)` và tải nặng cùng khóa** mà không phân tích recursion, deadlock hoặc eviction loop.
4. **Ghi log full value/token/PII:** payload có thể chứa dữ liệu nhạy cảm.
5. **Thực hiện tác vụ chậm** như HTTP retry, serialize object lớn, gọi database hay chờ lock.
6. **Dựa vào đúng thứ tự callback** để tái dựng lịch sử thay đổi của business object.

Nếu entry giữ một resource có vòng đời cần đóng (file handle, connection, native buffer), cache thường **không phải chỗ lưu tối ưu** trừ khi hệ thống sở hữu tài nguyên thật sự và quản lý reference/lifetime chặt chẽ. Đóng resource trong listener bất đồng bộ có thể xảy ra khi một request vẫn đang giữ tham chiếu dùng chung, gây lỗi sử dụng sau khi đóng. Hãy tách vòng đời resource khỏi eviction hoặc có cơ chế reference counting/ownership thích hợp.

## 11. Removal notifications và eviction statistics có thể lệch tạm thời

Giả sử cache vừa evict 100 entry do `maximumSize`. Counter trong `CacheStats` có thể đã tăng theo cơ chế ghi thống kê, nhưng callback `RemovalListener` cần được executor xử lý. Trong một khoảng ngắn:

```text
cache.stats().evictionCount() = 100
listener_eviction_counter      = 92
callbacks still queued        = 8   (tình huống minh họa)
```

Không vội kết luận tám entry bị "mất" chỉ từ một ảnh chụp tức thời. Đo thêm queue/executor latency, đợi completion trong test hoặc phân biệt hai nguồn số liệu. Ngược lại, nếu số listener callback **tăng mạnh nhưng `evictionCount` gần như không đổi**, có thể phần lớn event mang cause `EXPLICIT` hoặc `REPLACED`.

Một bảng diễn giải:

| Tín hiệu | Phân tích đầu tiên nên làm |
| --- | --- |
| `SIZE` tăng cùng `missRate` | Cache quá nhỏ, key churn, hot set quá lớn, cache key thiết kế sai |
| `EXPIRED` tăng thành đợt và source QPS tăng | TTL đồng loạt, thiếu jitter, không có warm-up/coalescing |
| `EXPLICIT` tăng đột biến | Chiến dịch invalidate, deployment, event write/invalidation |
| `REPLACED` tăng liên tục | Tác vụ refresh, repeated put, cập nhật liên tục một khóa |
| `COLLECTED` xuất hiện bất ngờ | Xem chính sách weak/soft reference và GC; không coi GC là bộ TTL |
| Load failure tăng, eviction không tăng | Nguồn thất bại khi miss; có thể chưa tạo entry để evict |

Đây là **gợi ý điều tra**, không phải chứng minh nguyên nhân. Cần kiểm tra log có correlation ID, metric nguồn và thay đổi cấu hình/traffic thực tế.

## 12. Phân loại lỗi bộ nạp trước khi chọn cách xử lý

Khi cache miss dẫn tới loader, có nhiều kết cục khác nhau:

| Kết cục | Nghĩa | Chính sách tham khảo |
| --- | --- | --- |
| **Thành công có dữ liệu** | Nguồn trả bản ghi hợp lệ | Cache snapshot nếu đúng schema/revision |
| **Không tồn tại đã xác nhận** | Nguồn tin cậy nói không có bản ghi | Trả not found; nếu negative-cache phải có TTL riêng |
| **Lỗi kết nối/timeout nguồn** | Chưa biết bản ghi có hay không | Không biến thành “not found”; retry hữu hạn hoặc báo lỗi |
| **Overload / pool exhausted** | Không còn capacity gọi nguồn | Backpressure, fail fast, không tạo loader vô hạn |
| **Lỗi deserialize/vi phạm schema** | Giá trị đọc không tương thích | Không cache dữ liệu sai; ghi metric, sửa schema/version |
| **Dữ liệu cũ hơn minRevision** | Nguồn/replica trả giá trị quá cũ | Không publish vào thế hệ mới; thử nguồn hợp lệ hoặc báo lỗi |
| **Cancellation của waiter** | Request không chờ thêm | Không tự hủy shared loader nếu còn waiter khác |
| **Loader hoàn tất sau invalidation** | Kết quả có thể stale | Dùng version/generation fence trước khi put |

**Một lỗi loader không phải một loại cache miss mới có thể retry tức thì mãi mãi.** Nếu database đang hỏng, nhiều request đồng thời miss và tiếp tục retry có thể nhân lưu lượng đến nguồn. Phần tiếp theo sẽ chỉ rõ các API Caffeine và cách quản lý trạng thái lỗi này.

## 13. `LoadingCache`: theo dõi lỗi nạp đồng bộ

`LoadingCache` cung cấp loader mặc định để lấy giá trị khi cache chưa có mapping hợp lệ:

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;
import com.github.benmanes.caffeine.cache.stats.CacheStats;
import java.time.Duration;

LoadingCache<String, ProductSnapshot> products = Caffeine.newBuilder()
    .maximumSize(5_000)
    .expireAfterWrite(Duration.ofMinutes(5))
    .recordStats()
    .build(sku -> repository.loadSnapshotWithQueryTimeout(sku));

try {
    ProductSnapshot value = products.get("SKU-42");
    return value;
} catch (RuntimeException loadFailure) {
    // Nơi xử lý lỗi theo hợp đồng API; không coi mọi lỗi là NOT_FOUND.
    recordSourceFailure(loadFailure);
    throw loadFailure;
} finally {
    CacheStats stats = products.stats();
    observeLoadCounters(stats);
}
```

Đây là ví dụ ghép các đoạn logic trong một class/service, với `ProductSnapshot`, `repository`, `recordSourceFailure` và `observeLoadCounters` là những thành phần giả định. Không nên đưa lời gọi `stats()` và publish metric ngay trong `finally` của **mọi** request ở lưu lượng lớn: tốt hơn là meter binding/scrape định kỳ. Ví dụ chỉ minh họa **đường load lỗi và điểm quan sát**.

### 13.1. Khi loader ném exception

Một loader ném lỗi thường khiến lời gọi `get` tương ứng thất bại, và Caffeine ghi nhận **load failure** đối với công việc nạp mà Caffeine quản lý. Nếu lần nạp không tạo ra một entry hợp lệ, request sau có thể lại phải tải nguồn, nghĩa là **một lỗi nguồn kéo dài có thể gây hàng loạt miss và retry**.

```text
Request A: get(K) -> MISS -> loader gọi DB -> timeout
Request B: get(K) -> MISS -> loader lại gọi DB -> timeout
Request C: get(K) -> MISS -> loader lại gọi DB -> timeout
```

Không nên giải quyết tình huống này bằng cách luôn cache exception vĩnh viễn; nó biến một sự cố tạm thời thành trạng thái lỗi kéo dài ngay sau khi nguồn phục hồi. Thay vào đó:

- Đặt timeout thực trong JDBC/HTTP client.
- Bảo vệ loader bằng semaphore, rate limit, bounded queue hoặc circuit breaker.
- Giới hạn retry và dùng exponential backoff + jitter.
- Có thể áp dụng stale fallback **chỉ khi nghiệp vụ cho phép**.
- Theo dõi `loadFailureCount` và **QPS thực tới nguồn**, không chỉ `hitRate`.

### 13.2. “Không tìm thấy” phải được mô hình hóa khác “lỗi nguồn”

Caffeine không lưu một giá trị Java `null` như entry cache thông thường. Nếu phương thức tải trả null vì “không tồn tại”, hãy hiểu hành vi cache có thể không giữ kết quả âm đó và request sau lại tải. Nhưng đừng vì thế trả null khi DB timeout.

Một phương án là dùng wrapper kết quả có nghĩa rõ:

```java
import java.util.Optional;

LoadingCache<String, Optional<ProductSnapshot>> products =
    Caffeine.newBuilder()
        .maximumSize(5_000)
        .expireAfterWrite(Duration.ofSeconds(30))
        .recordStats()
        .build(sku -> repository.findSnapshot(sku)); // Optional.empty = confirmed absent

Optional<ProductSnapshot> result = products.get("SKU-NOT-FOUND");
```

Đây là ví dụ về **negative caching tường minh**. `Optional.empty` chỉ hợp lệ khi nguồn thực sự xác nhận không có đối tượng; lỗi mạng, timeout và quota phải **ném exception riêng**. Trong ví dụ, cả positive và negative entry đều dùng TTL 30 giây; nếu nghiệp vụ muốn TTL khác nhau, cần chính sách expiry hoặc cấu trúc cache phù hợp.

Một negative cache bị giữ quá lâu có thể khiến **bản ghi mới được tạo** chưa xuất hiện cho người dùng; vì vậy cần đánh đổi TTL, invalidation và version.

### 13.3. Không nhầm load failure với failure của response

Nếu cache miss, loader thất bại nhưng service có một stale fallback được phép, **request vẫn có thể trả kết quả** trong khi `loadFailureCount` tăng. Ngược lại, nếu `get` hit một dữ liệu cũ sai phiên bản, request có thể HTTP 200 dù nghiệp vụ không đạt yêu cầu.

Theo dõi riêng:

```text
cache_load_failure_total   // số công việc nạp bị lỗi
api_error_total            // số response báo lỗi
stale_fallback_total       // số response dùng bản stale hợp lệ
revision_mismatch_total    // số lần từ chối bản cache không đủ mới
```

Các tên chỉ là gợi ý thiết kế, không phải tất cả được Caffeine cung cấp sẵn.

## 14. `AsyncLoadingCache`: future dùng chung và lỗi bất đồng bộ

Với `AsyncLoadingCache`, một lời gọi `get(K)` có thể trả về một `CompletableFuture` mà nhiều request cùng khóa đang chờ. Khi loader kết thúc với exception, future được hoàn tất bằng lỗi và đường nạp cần được quan sát phù hợp.

Ví dụ minh họa:

```java
import com.github.benmanes.caffeine.cache.AsyncLoadingCache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.TimeUnit;
import java.util.function.Function;

AsyncLoadingCache<String, ProductSnapshot> products = Caffeine.newBuilder()
    .maximumSize(5_000)
    .recordStats()
    .buildAsync((String sku, Executor executor) ->
        CompletableFuture.supplyAsync(
            () -> repository.loadSnapshotWithQueryTimeout(sku), executor)
    );

CompletableFuture<ProductSnapshot> shared = products.get("SKU-42");

// Không thay trạng thái future shared bằng timeout của riêng request A.
CompletableFuture<ProductSnapshot> requestView =
    shared.thenApply(Function.identity());

return requestView.orTimeout(250, TimeUnit.MILLISECONDS);
```

Đoạn mã giả định phương thức chứa nó trả `CompletableFuture<ProductSnapshot>` và repository tự cấu hình timeout nguồn. Dưới đây là những khác biệt quan trọng:

1. **Future hoàn tất với lỗi** không có nghĩa loader đã được hủy và đã giải phóng thread/socket. Phải có timeout ở client nguồn.
2. **Timeout một waiter không nên làm lỗi future chung** mà các waiter khác đang sử dụng. Gắn `orTimeout` trực tiếp lên `shared` có thể ảnh hưởng tất cả người chờ; tạo `requestView` riêng trước.
3. Trong đường async load thất bại, Caffeine xử lý entry lỗi theo hợp đồng cache async; cần xác minh hành vi cụ thể của phiên bản đang dùng. Không giả định rằng future lỗi trở thành **negative cache entry thành công**.
4. Nếu ứng dụng chủ động xử lý `CompletionException` hoặc `ExecutionException`, nên phân loại **nguyên nhân gốc**: timeout, quá tải, không tìm thấy hay schema lỗi; không gộp tất cả thành “cache miss”.
5. Một request có thể **hết deadline** nhưng loader thành công sau đó và làm ấm cache cho request khác. Vì thế cần metric **waiter timeout** tách khỏi **loader failure**.

### 14.1. Callback quan sát future không được gây lỗi dây chuyền

Một callback để ghi log/metric nhẹ:

```java
shared.whenComplete((value, error) -> {
    if (error != null) {
        sourceLoadFailureCounter.increment();
        logSourceLoadFailure(error);
    }
});
```

Các thành phần counter/logger là giả định. **Không đăng ký cùng một callback lên shared future cho mỗi waiter rồi coi số callback là số loader thất bại**: nếu 100 waiter cùng gắn, một loader lỗi có thể bị đếm 100 lần. Nếu cần thống kê **công việc nạp độc nhất**, đặt instrumentation đúng **ở nơi khởi tạo loader** hoặc ở adapter nguồn; nếu cần thống kê **số request bị ảnh hưởng**, đo ở tầng request.

### 14.2. Lỗi executor và backlog cũng là lỗi tải cache

Nếu executor dùng cho loader đã đầy, việc submit task có thể bị từ chối. Cần quan sát:

- Số active workers, số task đang chờ và lượng rejected.
- Số shared flight đang tồn tại, tuổi flight lớn nhất.
- Queue wait trước khi thật sự gọi nguồn.
- Số loader đã timeout logic nhưng I/O vẫn chưa thoát.

Nếu chỉ nhìn `loadFailureCount`, bạn có thể bỏ sót overload xảy ra **trước khi loader bắt đầu** hoặc một loader bị kẹt chưa hoàn tất để tăng failure counter.

## 15. `refreshAfterWrite`: refresh thất bại không giống initial load thất bại

`refreshAfterWrite` giúp làm mới dữ liệu đã có theo chính sách Caffeine, nhưng cách hiểu cần chính xác:

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;
import java.time.Duration;

LoadingCache<String, ProductSnapshot> products = Caffeine.newBuilder()
    .maximumSize(5_000)
    .refreshAfterWrite(Duration.ofMinutes(2))
    .expireAfterWrite(Duration.ofMinutes(10))
    .recordStats()
    .build(sku -> repository.loadSnapshotWithQueryTimeout(sku));
```

Ý nghĩa:

- Khi một entry đạt ngưỡng refresh, **lượt truy cập phù hợp** có thể kích hoạt refresh. `refreshAfterWrite` **không tự là một lịch chạy timer định kỳ** làm mới mọi key dù không ai đọc.
- Trong lúc refresh đang thực thi, những request có thể tiếp tục nhận **giá trị cũ đang được giữ hợp lệ theo chính sách refresh**.
- Nếu refresh thất bại, Caffeine có thể giữ giá trị cũ thay vì tự thay bằng một exception. Điều này giúp availability, nhưng **không bảo đảm dữ liệu còn đủ mới theo nghiệp vụ**.
- `expireAfterWrite` là giới hạn hết hạn riêng. Một entry không được refresh thành công lâu ngày có thể hết hạn, lúc đó đường đọc có thể chuyển thành miss/load mới.
- Các lần refresh thành công/thất bại và loại bỏ entry do expiry **không phải cùng một hiện tượng**. Đừng diễn giải “refresh lỗi” thành “entry đã bị evict”.

### 15.1. Ví dụ một lần refresh lỗi

```text
t0       cache K = V41, đã nạp thành công
t2m      K đạt ngưỡng refresh; request tới, có thể kích hoạt reload
t2m+     nguồn timeout, refresh thất bại
         cache có thể vẫn trả V41 cho những lần đọc phù hợp
t3m      request khác hit V41
         hit rate vẫn đẹp, nhưng dataRevision có thể đã là V42 ở DB
```

Nếu endpoint yêu cầu **read-your-writes** hoặc giới hạn độ cũ cứng, không được để cơ chế refresh cũ mặc định vượt qua hợp đồng. Có thể gắn `dataRevision`, `loadedAt`, `maxStaleAge` hoặc version fence ở đường đọc. Cần đo **refresh failure + stale served + age/revision**, không chỉ hit/miss.

### 15.2. Nếu ứng dụng chủ động refresh

Một số API Caffeine hỗ trợ gọi refresh tường minh theo key. Khi đó phải thiết kế:

1. Tần suất refresh, concurrency và rate limit xuống nguồn.
2. Không refresh tất cả key trong một đợt tạo **background stampede**.
3. Loader cũ không ghi đè revision mới sau invalidation.
4. Thời gian phản hồi user không bị buộc chờ mọi refresh trừ khi nghiệp vụ yêu cầu.
5. Logging/metrics phân biệt refresh lỗi với lỗi initial cache miss.

## 16. Lỗi bộ nạp: cảnh báo và retry phải gắn với năng lực nguồn

Giả sử API nhận 1.000 request/s, cache bình thường có hit rate 95%, mỗi miss gọi một truy vấn nguồn:

```text
Cache bình thường:
  1.000 × (1 - 0,95) = 50 lượt gọi nguồn/s

Khi nguồn lỗi, cache mất nhiều mục và hit rate giảm còn 20%:
  1.000 × (1 - 0,20) = 800 request miss/s

Nếu mỗi miss retry hai lần ngoài lần gọi đầu:
  tối đa 800 × 3 = 2.400 lượt gọi nguồn/s (theo giả định đơn giản)
```

Tỷ lệ và QPS là **số liệu giả định**. Single-flight, quota, cache L2 và traffic distribution có thể thay đổi số lượt tải thực. Nhưng nếu nguồn vừa có sự cố mà application lại retry không giới hạn, tải nguồn sẽ tăng chính lúc nguồn yếu nhất.

### 16.1. Một chính sách phản ứng có giới hạn

```mermaid
flowchart TD
    A["Caffeine miss / refresh"] --> B{"Có flight cùng khóa?"}
    B -->|Có| W["Join flight; timeout riêng"]
    B -->|Không| C{"Còn quota nguồn và circuit cho phép?"}
    C -->|Không| F["Stale hợp lệ / overload / lỗi"]
    C -->|Có| D["Load với timeout thật"]
    D --> E{"Kết quả?"}
    E -->|Thành công, version hợp lệ| P["Publish snapshot; success metric"]
    E -->|Không tồn tại đã xác nhận| N["Not found / negative TTL chính sách"]
    E -->|Lỗi tạm| R["Retry hữu hạn + jitter nếu còn ngân sách"]
    R --> D
    P --> Z["Hoàn tất flight; dọn tài nguyên"]
    N --> Z
    F --> Z
```

**Các đường lỗi phải hữu hạn:**

- Giới hạn **tổng deadline**, số retry, thời gian chờ slot.
- Giới hạn đồng thời cho loader ở **phạm vi phù hợp**: một semaphore mỗi JVM không phải quota toàn cluster.
- Với một nguồn có quota theo giây, thêm **rate limiter**; concurrency limit không kiểm soát QPS khi loader rất nhanh.
- Retry ở gateway + Spring service + HTTP client có thể **nhân chồng** số lần gọi. Phải tính tổng.
- Nếu request đã timeout, không tự giải phóng permit nguồn khi JDBC/HTTP call thật vẫn chạy.

Khi xảy ra outage Redis trong mô hình L1 Caffeine + L2 Redis, đừng tự động đẩy **mọi** L1 miss xuống database không giới hạn; đó có thể là đường biến cache outage thành database outage.

## 17. Thiết kế dashboard: từ số liệu thành quyết định vận hành

Các tín hiệu nên đặt cạnh nhau:

| Nhóm | Metric gợi ý | Khi tăng/giảm nên kiểm tra |
| --- | --- | --- |
| Traffic | `api_requests_total`, p95/p99 | Lưu lượng thực, đỉnh tải, endpoint mới |
| Cache reads | `cache_hits`, `cache_misses`, window hit rate | TTL, key distribution, cold start |
| Cache loads | `load_success`, `load_failure`, load duration p95/p99 | Nguồn timeout, connection pool, lỗi schema |
| Capacity | `cache_estimated_entries`, `cache_evictions` | Cache quá nhỏ, working set lớn hơn RAM |
| Cause | `removals_by_cause{cause=...}` | SIZE, EXPIRED, EXPLICIT, REPLACED, COLLECTED |
| Loader concurrency | `source_load_inflight`, `queue_depth`, `rejected` | Bounded executor, semaphore, retries |
| Database/API | `source_qps`, `source_error_rate`, p95/p99 | Cache miss có đang đè lên nguồn? |
| Freshness | `stale_age`, `revision_mismatch` | Hit rate cao nhưng trả dữ liệu cũ |
| JVM | `jvm_heap_used`, GC pause, allocation | Payload phình, listener backlog, cache churn |
| Redis L2 (nếu có) | L2 hit/miss, timeout, memory/evictions | Miss L1 có được L2 hấp thụ không? |

Các tên là **gợi ý theo ý nghĩa**, không nhất thiết trùng tên metric do thư viện xuất mặc định. Luôn tra tên/label thật từ registry của ứng dụng.

### 17.1. Một cảnh báo duy nhất về hit rate dễ gây nhiễu

Hit rate giảm có thể do:

- Deploy mới làm Caffeine L1 lạnh.
- Thêm một endpoint đọc tập khóa mới.
- TTL quá ngắn hoặc clear vùng cache.
- Cache key thêm tenant/locale/version làm cardinality tăng.
- Redis L2 mất kết nối, khiến upstream load tăng.

Những nguyên nhân này cần hành động khác nhau. Vì vậy, cảnh báo nên kết hợp **window miss rate tăng**, **source QPS hoặc loadFailure tăng**, **API latency/error xấu đi**, thay vì chỉ báo “hit rate dưới 90%”.

### 17.2. Cảnh báo dựa trên tỷ lệ lỗi bộ nạp

Trong một cửa sổ 5 phút:

```text
loadFailureRate =
    ΔloadFailureCount /
    (ΔloadSuccessCount + ΔloadFailureCount)
```

Nên yêu cầu **mẫu số đủ lớn** để tránh một failure trong một request duy nhất gây cảnh báo nghiêm trọng. Có thể phân tầng theo mức độ ảnh hưởng: warning nếu lỗi tăng nhưng API vẫn có fallback hợp lệ; critical nếu nguồn lỗi, queue tăng, p99 xấu và các endpoint thiết yếu thất bại.

## 18. Test thống kê một cách quyết định

Với Caffeine có `recordStats()`, một test hit/miss cơ bản:

```java
import static org.junit.jupiter.api.Assertions.*;
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import org.junit.jupiter.api.Test;

@Test
void recordsHitsAndMisses() {
    Cache<String, String> cache = Caffeine.newBuilder()
        .maximumSize(10)
        .recordStats()
        .build();

    cache.put("a", "value");
    assertEquals("value", cache.getIfPresent("a")); // hit
    assertNull(cache.getIfPresent("missing"));        // miss

    assertEquals(1, cache.stats().hitCount());
    assertEquals(1, cache.stats().missCount());
    assertEquals(2, cache.stats().requestCount());
}
```

Test chỉ thực hiện hai lượt tra rõ ràng. Đừng tự tạo thêm `getIfPresent` trong assertion sau đó mà quên nó cũng có thể tăng hit/miss count. Nếu kiểm thử có background refresh hoặc nhiều request đồng thời, các counter có thể chứa thêm hoạt động ngoài giả định của test.

### 18.1. Test load failure không biến thành cache hit thành công

```java
import static org.junit.jupiter.api.Assertions.*;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

@Test
void recordsLoaderFailure() {
    AtomicInteger calls = new AtomicInteger();
    LoadingCache<String, String> cache = Caffeine.newBuilder()
        .recordStats()
        .build(key -> {
            calls.incrementAndGet();
            throw new IllegalStateException("database unavailable");
        });

    assertThrows(IllegalStateException.class, () -> cache.get("a"));
    assertEquals(1, calls.get());
    assertEquals(1, cache.stats().loadFailureCount());
}
```

Test mô phỏng exception đồng bộ từ loader. Trong production, nên thêm kiểm thử với timeout, rejected execution, `null`/negative caching và lỗi async future, vì chúng có cách báo lỗi khác nhau.

## 19. Test nguyên nhân loại bỏ bằng đồng hồ giả

Không nên viết test TTL phụ thuộc vào `Thread.sleep(1000)`: nó có thể chậm hoặc không ổn định trên CI. Caffeine cho phép dùng **ticker do test điều khiển** và `cleanUp()` để kích hoạt maintenance:

```java
import static org.junit.jupiter.api.Assertions.*;
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.RemovalCause;
import com.github.benmanes.caffeine.cache.RemovalListener;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;

@Test
void reportsExpiredRemoval() {
    AtomicLong timeNanos = new AtomicLong();
    AtomicReference<RemovalCause> observed = new AtomicReference<>();
    RemovalListener<String, String> listener = (key, value, cause) ->
        observed.set(cause);

    Cache<String, String> cache = Caffeine.newBuilder()
        .expireAfterWrite(Duration.ofSeconds(1))
        .ticker(timeNanos::get)
        .executor(Runnable::run) // Test: thực thi callback trực tiếp cho dễ kiểm chứng
        .removalListener(listener)
        .recordStats()
        .build();

    cache.put("a", "x");
    timeNanos.addAndGet(TimeUnit.SECONDS.toNanos(2));
    cache.cleanUp();

    assertEquals(RemovalCause.EXPIRED, observed.get());
}
```

**Caveat:** Caffeine còn có công việc bảo trì nội bộ và hành vi callback phụ thuộc cấu hình. Dùng executor trực tiếp trong test có thể làm trình tự dễ kiểm chứng, nhưng không nên xem `Runnable::run` là lựa chọn mặc định cho listener nặng trong production. Với executor bất đồng bộ thật, test phải đợi callback bằng latch/await với timeout hữu hạn.

### 19.1. Test `EXPLICIT` khác `SIZE`

```text
Test EXPLICIT:
    put K = V
    invalidate(K)
    assert removal listener nhận cause EXPLICIT
    assert eviction listener không nhận event vì hành động này chủ động

Test SIZE:
    maximumSize(1)
    put nhiều key khác nhau
    cleanUp()
    assert có ít nhất một automatic eviction với cause SIZE
    không giả định key nào bị evict khi policy không cam kết
```

### 19.2. Test `REPLACED` và `COLLECTED`

- `REPLACED`: thay mapping hiện có bằng một value khác, rồi kiểm tra cause từ listener với điều kiện callback hoàn tất.
- `COLLECTED`: chỉ có ý nghĩa khi cache dùng weak/soft references; do GC không quyết định theo lịch test, tránh một unit test cứng đòi GC phải thu gom chính xác sau `System.gc()`. Nếu cần, tách thành integration/stress test và thiết kế chấp nhận nondeterminism.

## 20. Test lỗi async load và refresh

Các tình huống ít nhất cần mô phỏng:

### 20.1. Hai waiter, một loader lỗi

```text
R1 cache miss, tạo future F1 của khóa K.
R2 cache miss cùng khóa, join F1.
Nguồn giả giữ F1 rồi completeExceptionally("timeout").

Assert:
    chỉ có một loader thực theo phạm vi cache
    R1 và R2 đều quan sát lỗi từ flight
    metric loader failure đếm theo số flight, không nhân đôi theo waiter
    registry/in-flight state được cleanup
```

### 20.2. Một waiter timeout nhưng loader vẫn phục vụ waiter khác

```text
R1 chờ tối đa 100 ms.
R2 chờ tối đa 800 ms.
Loader hoàn thành tại 300 ms.

Assert:
    R1 timeout, R2 nhận dữ liệu hợp lệ
    shared future không bị phá bởi timeout của R1
    source call count = 1
```

### 20.3. Refresh lỗi nhưng không phục vụ stale vô hạn

```text
Cache K = revision 41, đã tới refreshAfterWrite.
Nguồn refresh liên tục timeout.
Database chính đã commit revision 42.

Assert:
    lỗi refresh được ghi nhận
    giá trị cũ chỉ được trả nếu hợp đồng cho phép
    với minRevision=42, không được coi revision 41 là hợp lệ
    cache load/refresh không tạo retry vô hạn
```

### 20.4. Loader đến muộn sau invalidation

```text
F1 đọc revision 41 nhưng bị giữ trước PUT.
Writer COMMIT 42 và invalidates K.
F2 load 42 và publish.
F1 hoàn thành muộn.

Assert:
    không ghi đè revision 42 bằng 41 nếu hệ thống cam kết fence
    loader stale-fill rejected được ghi metric
```

**Lưu ý:** các test ở mức độ nghiệp vụ như minRevision và fencing phải có **logic wrapper của ứng dụng**. Bản thân `recordStats()` và removal listener **không** thêm bảo đảm nhất quán phiên bản vào Caffeine.

## 21. Runbook: khi cache đột nhiên tăng miss hoặc load failure

| Bước | Câu hỏi/hành động | Chứng cứ cần |
| --- | --- | --- |
| 1. Xác định phạm vi | Một cache, một pod hay toàn cụm? | Cache name, instance, deployment time |
| 2. Kiểm tra traffic | Request rate/key distribution có thay đổi? | RPS, unique keys, tenant/endpoint mix |
| 3. Đọc cause removal | SIZE, EXPIRED, EXPLICIT hay REPLACED tăng? | Cause metrics và events có ID an toàn |
| 4. Đọc load failure | Timeout nguồn, rejected executor hay lỗi schema? | Exception category, source errors |
| 5. Kiểm tra nguồn | DB connections/QPS/p99 có tăng? | Metrics của repository/HTTP client |
| 6. Kiểm tra cache nhiều tầng | L1 lạnh hay Redis L2 không còn hit? | L1/L2 hit/miss và Redis connectivity |
| 7. Hạn chế tác hại | Giảm warm/refresh, bật quota, bounded retry, stale hợp lệ | Error budget, nguồn còn headroom |
| 8. Phục hồi | Warm hot set có giới hạn, xác minh invalidation/version | Time-to-recover, fresh-hit rate |
| 9. Xác nhận kết quả | p95/p99 và load failures giảm mà không trả dữ liệu sai? | SLO, revision mismatch, source QPS |

### Một tình huống chẩn đoán

```text
Trước deploy:
  hit rate 96%, SIZE eviction thấp
  DB 100 QPS, p99 50 ms

Sau deploy:
  hit rate 55%, SIZE eviction tăng mạnh
  DB 700 QPS, p99 450 ms
  loadFailureCount tăng
```

Đừng vội kết luận “database lỗi là nguyên nhân gốc”. Có thể cấu hình cache mới `maximumSize` quá nhỏ, cache key được tạo sai làm tăng cardinality hoặc một đường refresh tự sinh tải. Thực hiện đối chiếu removal cause, số entry, lượng khóa mới và thay đổi cấu hình trước khi tăng connection pool database.

Ngược lại, nếu `loadFailureCount` tăng trước, rồi miss tăng sau khi cache hết TTL, vấn đề có thể bắt đầu từ **nguồn chậm** khiến nạp mới thất bại, không phải từ giới hạn cache.

## 22. Những nhầm lẫn phổ biến

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “`recordStats()` đo mọi truy vấn database.” | Nó đo các hoạt động do API cache quản lý; source adapter phải có metric riêng. |
| “Hit rate 99% nghĩa là dữ liệu đúng.” | Value có thể cũ, sai tenant hoặc bị mutable reference sửa. |
| “Một cache miss bằng một lần gọi nguồn.” | Single-flight, L2 cache và fallback làm quan hệ không còn một-một. |
| “`evictionCount` là số `invalidate` đã chạy.” | Eviction tự động và explicit removal là hai loại khác nhau. |
| “`RemovalCause.REPLACED` là lỗi eviction.” | Replace có thể là cập nhật hợp lệ, không nhất thiết do thiếu capacity. |
| “Removal listener chạy tức thì khi TTL vừa chạm mốc.” | Expiration/maintenance và callback có thể trễ. |
| “Removal listener có thể phát event business đáng tin cậy.” | Không có hợp đồng bền vững/transaction như outbox. |
| “`evictionListener` an toàn để gọi database nặng.” | Callback có thể nằm trên đường đồng bộ và làm tăng latency. |
| “Loader lỗi sẽ được cache như not found.” | Timeout/exception phải tách khỏi trạng thái không tồn tại đã xác nhận. |
| “`orTimeout` của future chung chỉ hủy một request.” | Nó có thể làm future shared hoàn tất lỗi, ảnh hưởng waiter khác. |
| “`refreshAfterWrite` là lịch refresh tất cả khóa mỗi 2 phút.” | Refresh thường kích hoạt bởi truy cập vào entry đủ tuổi. |
| “Refresh lỗi thì cache chắc chắn miss ngay.” | Có thể vẫn giữ/trả giá trị cũ theo policy; cần kiểm soát độ mới. |
| “Callback chưa đến tức là không có eviction.” | RemovalListener có thể bất đồng bộ qua executor. |
| “Tăng TTL luôn cải thiện cache.” | TTL dài tăng hit nhưng cũng tăng rủi ro stale; không thay version/invalidation. |
| “Chỉ số loader failure đủ để đo mọi request lỗi.” | Một failure có thể ảnh hưởng nhiều waiter; fallback có thể che lỗi request. |

## 23. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao khi dùng Caffeine cần gọi `recordStats()` trước khi dựa vào `hitRate`, `loadFailureCount` và `evictionCount`?

**Câu 2.** Một cửa sổ 1 phút có 9.000 hit, 1.000 miss, 150 load success và 5 load failure. Hit rate và load failure rate theo cửa sổ là bao nhiêu?

**Câu 3.** Một cache có `maximumSize=1000` nhưng callback `RemovalListener` ghi nhận nhiều `EXPLICIT`. Có thể kết luận cache thiếu capacity không? Vì sao?

**Câu 4.** `RemovalCause.SIZE` khác `EXPIRED` như thế nào? `REPLACED` có được coi là eviction tự động không?

**Câu 5.** Vì sao `removalListener` không nên dùng để gửi event nghiệp vụ có yêu cầu không mất bản tin?

**Câu 6.** Một entry có `expireAfterWrite(60 giây)`. Callback nhận `EXPIRED` sau 65 giây. Có nghĩa entry được phép trả như hit hợp lệ đến giây 65 không?

**Câu 7.** Một `LoadingCache` gặp database timeout. Có nên trả `Optional.empty` và cache trong 10 phút như “không tìm thấy” không?

**Câu 8.** Hai request cùng chờ future tải `K`. A timeout sớm, B vẫn còn ngân sách. Cách đặt timeout nào tránh làm hỏng B?

**Câu 9.** `refreshAfterWrite` thất bại, cache vẫn có thể phục vụ bản cũ. Nên đo thêm chỉ số gì để không lầm tưởng hit rate cao là đủ?

**Câu 10.** Một service có 10 pod, mỗi pod 50 request miss cùng khóa và dùng LoadingCache đồng bộ theo khóa. Có thể suy rằng toàn hệ thống chỉ gọi database một lần không?

**Câu 11.** Vì sao test eviction bằng `Thread.sleep` dễ bất ổn hơn test dùng ticker giả và `cleanUp()`?

**Câu 12.** Nếu callback `RemovalListener` chạy 500 ms và thực hiện network I/O, có những rủi ro gì dù việc thông báo vốn bất đồng bộ?

### Đáp án gợi ý

1. Nếu không bật thống kê phù hợp, các giá trị có thể không phản ánh hoạt động thực; cần cấu hình stats và xác minh cách API được đo.
2. Hit rate = `9.000/(9.000+1.000)=90%`; load failure rate = `5/(150+5)≈3,23%`.
3. **Không.** `EXPLICIT` là xóa chủ động; thiếu capacity thường đi kèm `SIZE`, miss tăng và áp lực dung lượng.
4. `SIZE` do chính sách sức chứa; `EXPIRED` do expiration; `REPLACED` là thay mapping chủ động, không là eviction tự động.
5. Listener có thể bất đồng bộ, không bền vững qua crash và không gắn với commit DB; dùng outbox/event log nếu cần bảo đảm.
6. **Không.** Thời điểm phát hiện/dọn/notify có thể trễ so với thời điểm entry không còn hợp lệ theo expiry.
7. **Không.** Timeout không chứng minh không tồn tại; phải báo lỗi và dùng retry/fallback có giới hạn. Chỉ negative-cache khi nguồn xác nhận absent.
8. Tạo future phụ thuộc riêng cho A, áp `orTimeout` lên future ấy, không lên shared future của loader.
9. Refresh failure, stale-age, version mismatch, source latency/timeout và số request dùng stale fallback.
10. **Không.** Một flight cục bộ theo cache instance không tự phối hợp qua 10 pod; có thể có nhiều loader tại các pod.
11. Đồng hồ giả tạo mốc hết hạn quyết định, `cleanUp()` kích hoạt maintenance; không lệ thuộc lịch thread/scheduler máy CI.
12. Backlog executor, tăng RAM/thời gian chờ, mất notification khi process dừng và che lấp lỗi nguồn; với callback đồng bộ còn ảnh hưởng trực tiếp độ trễ cache.

## 24. Checklist production

- [ ] Caffeine bật `recordStats()` cho những vùng cần đo và có meter binding phù hợp.
- [ ] Dashboard dùng **counter delta/rate theo cửa sổ**, không trộn tuổi instance khác nhau.
- [ ] Phân biệt hit/miss, loader success/failure và QPS thực tới DB/API.
- [ ] Có thống kê removal theo **cause**, không gộp `EXPLICIT` vào eviction do sức chứa.
- [ ] Listener ngắn, không ghi log payload nhạy cảm và không tạo label theo cache key.
- [ ] Không dùng removal/eviction callback để thay thế outbox hoặc sự kiện business.
- [ ] Có timeout thật cho JDBC/HTTP loader, bounded executor và admission cho cold-cache.
- [ ] Timeout/cancel của waiter không làm hỏng future loader dùng chung.
- [ ] Retry có giới hạn; lỗi nguồn khác với not found đã được xác nhận.
- [ ] `refreshAfterWrite` có giới hạn nguồn và chính sách freshness/stale rõ ràng.
- [ ] Có test thống kê hit/miss/load failure và test cause `EXPIRED`/`EXPLICIT`/`SIZE`.
- [ ] Test expiration dùng ticker giả hoặc giải pháp không phụ thuộc sleep ngẫu nhiên.
- [ ] Quan sát p95/p99 của API, loader/source, heap/GC và Redis L2 nếu có.
- [ ] Có runbook phân biệt cache size, TTL, invalidation, source outage và deploy lạnh.

**Kết luận:** Trong **DATA_CACHING**, Caffeine chỉ trở thành một cache có thể vận hành tin cậy khi chúng ta quan sát **cache hit/miss**, hiểu **entry bị loại vì lý do gì**, và xử lý **loader thất bại** mà không biến một sự cố nguồn thành cache stampede. `CacheStats` là nền tảng cho số liệu; `RemovalListener` và `evictionListener` cung cấp nguyên nhân; instrumentation tại repository/API và chính sách timeout, rate limit, version giúp nối các số liệu với tác động nghiệp vụ. Hãy đo đúng cửa sổ, kiểm thử callback bất đồng bộ và luôn coi correctness, freshness, dung lượng và độ trễ là những tiêu chí cần đánh giá cùng nhau.
