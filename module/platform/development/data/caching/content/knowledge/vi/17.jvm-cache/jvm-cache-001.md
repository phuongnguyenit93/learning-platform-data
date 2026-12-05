# Dùng Map để minh họa cache đơn giản và các giới hạn

> **Module:** DATA_CACHING · **Chương:** Cache trong JVM
>
> Một `Map` trong Java đủ để diễn tả ý tưởng cơ bản của cache: dùng **cache key** tìm lại một kết quả đã được tính hoặc đọc từ nguồn, tránh thực hiện công việc tốn kém ở lần truy cập tiếp theo. Nhưng `HashMap`/`ConcurrentHashMap` **không tự biến thành một cache production-ready**: thiếu giới hạn dung lượng, TTL, eviction, invalidation theo thay đổi nguồn, giám sát, kiểm soát tải khi miss và đồng bộ giữa nhiều JVM. Bài học sẽ xây một cache nhỏ để quan sát những vấn đề này, sau đó chỉ ra vì sao Caffeine, Redis và Spring Cache thường phù hợp hơn ở hệ thống thật.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích cơ chế `cache-aside`/lazy loading với `Map<K, V>` và phân biệt cache hit, cache miss, nguồn có thẩm quyền.
2. Viết ví dụ Java tra cứu `Map` theo key ổn định, nhận ra sự khác biệt giữa `get` trả `null` và **kết quả không tồn tại** từ nguồn.
3. Nhận diện giới hạn của `HashMap` trong ứng dụng nhiều thread; biết `ConcurrentHashMap` giải quyết được tính an toàn của cấu trúc nhưng không tự giải quyết mọi race.
4. Thử thêm TTL theo thời gian đơn điệu, xóa entry hết hạn và hiểu vì sao TTL không đồng nghĩa giới hạn bộ nhớ hay bảo đảm độ mới sau commit.
5. Giải thích eviction, LRU, admission, object references và nguy cơ memory leak/GC pause khi cache không bị giới hạn.
6. Phân tích cache stampede, invalidation, sự kiện cập nhật DB, đa instance, quyền/tenant và cấu hình sai cache key.
7. Lập kế hoạch chuyển từ `Map` tự viết sang Caffeine trong JVM, Redis chia sẻ nhiều instance hoặc Spring Cache, rồi đo hiệu quả bằng hit/miss, p95/p99, tải nguồn và freshness.

## 2. Cache trong JVM đơn giản nhất là một Map

Giả sử API cung cấp tên và mô tả một sản phẩm. Truy vấn nguồn mất khoảng 15 ms, nhưng nhiều lượt đọc lại cùng một sản phẩm với tham số không đổi. Với `Map`, ứng dụng có thể giữ kết quả đã đọc:

~~~mermaid
flowchart TD
    A["GET /products/982"] --> B["Tạo cache key đúng scope"]
    B --> C{"Map có value hợp lệ?"}
    C -->|Có: cache hit| D["Trả ProductCard đã lưu"]
    C -->|Không: cache miss| E["Repository đọc DB/source"]
    E --> F{"Nguồn có dữ liệu?"}
    F -->|Có| G["Map.put(key, card)"]
    G --> H["Trả ProductCard"]
    F -->|Không| I["Trả NotFound theo hợp đồng"]
~~~

Đây là **cache-aside**: mã ứng dụng quyết định thời điểm tra cache, tải nguồn, ghi cache và xóa bản cũ. Nguồn dữ liệu (DB/API có thẩm quyền) không tự biết trong heap của JVM đang giữ bao nhiêu bản sao.

### 2.1. Ba khái niệm cần tách

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Source of truth** | Nơi quyết định trạng thái hợp lệ của đối tượng | Bảng `product` ở DB primary |
| **Cache key** | Danh tính ngữ nghĩa dùng để tái sử dụng kết quả | `product-card:v1:tenant:42:id:982:locale:vi` |
| **Cache value** | Bản sao kết quả, có thể kèm revision/thời gian quan sát | DTO `ProductCard` với `sourceRevision=7` |

Cache không phải nơi quyết định giá cuối cùng, tồn kho khả dụng hoặc quyền truy cập nếu nghiệp vụ cần trạng thái hiện hành. Nó chỉ được sử dụng theo **hợp đồng dữ liệu cũ chấp nhận được**, cùng chính sách TTL/invalidation đã định.

### 2.2. Ví dụ Java 17 tối giản, chỉ minh họa ý tưởng

~~~java
// ProductCard.java
public record ProductCard(
        long tenantId,
        long productId,
        long sourceRevision,
        String title
) {}
~~~

~~~java
// ProductRepository.java
import java.util.Optional;

public interface ProductRepository {
    // empty chỉ khi nguồn có thẩm quyền xác nhận không tồn tại.
    Optional<ProductCard> loadCard(long tenantId, long productId);
}
~~~

~~~java
// SimpleMapCardCache.java
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

public final class SimpleMapCardCache {
    private final ProductRepository repository;
    private final Map<String, ProductCard> cache = new HashMap<>();

    public SimpleMapCardCache(ProductRepository repository) {
        this.repository = repository;
    }

    public Optional<ProductCard> read(long tenantId, long productId) {
        if (tenantId <= 0 || productId <= 0) {
            throw new IllegalArgumentException("Invalid identifier");
        }

        // Ví dụ đơn giản: key không nhập nhằng khi hai ID là long dương.
        String key = "product-card:v1:tenant:" + tenantId
                + ":id:" + productId;
        ProductCard hit = cache.get(key);
        if (hit != null) {
            return Optional.of(hit);
        }

        Optional<ProductCard> loaded =
                repository.loadCard(tenantId, productId);
        loaded.ifPresent(card -> cache.put(key, card));
        return loaded;
    }

    public void invalidate(long tenantId, long productId) {
        cache.remove("product-card:v1:tenant:" + tenantId
                + ":id:" + productId);
    }
}
~~~

Vì đây là `HashMap` thường, ví dụ **chỉ phù hợp khi một thread truy cập hoặc có cơ chế đồng bộ bên ngoài**. Không mang nguyên mã vào một Spring Boot service phục vụ nhiều HTTP request đồng thời. Đoạn mã cũng chưa cache NotFound, chưa TTL, chưa eviction, chưa version guard và không hỗ trợ đồng bộ với JVM khác.

Điểm học thuật quan trọng: `Map` chỉ có hợp đồng lưu và truy xuất **trong bộ nhớ**, không có khái niệm “đúng bao lâu” hoặc “khi DB commit thì xóa”.

## 3. Một lượt cache hit thực sự tiết kiệm gì?

Giả sử 10.000 request tra cứu cùng một nhóm sản phẩm, trong đó 8.000 request đọc được value hợp lệ từ cache:

~~~text
requests             = 10.000
cache hits           =  8.000
cache misses         =  2.000
hit ratio            =  8.000 / 10.000 = 80%
source reads giả định=  2.000 nếu mỗi miss tải nguồn một lần
~~~

Đây là **ước lượng đơn giản**. Một miss có thể không tạo source read nếu cache được làm đầy trong lúc request chờ, hoặc tạo nhiều lần đọc khi request đồng thời, retry và load lỗi. Vì vậy hit ratio cao chưa đủ để kết luận đã tiết kiệm đúng 8.000 SQL queries.

| Đường đọc | Việc phải làm | Nguồn tải chính |
| --- | --- | --- |
| `HashMap` hit | Tính hash, so khớp key, trả object reference | CPU/heap trong JVM |
| `HashMap` miss | Tra repository/DB rồi `put` | I/O nguồn, deserialization, GC |
| `ConcurrentHashMap` hit | Tra cứu thread-safe | CPU, bộ nhớ, contention tùy workload |
| Caffeine hit | Tra cache có chính sách TTL/size/admission | CPU/heap và overhead quản lý cache |
| Redis hit | Gửi lệnh qua mạng, deserialize value | Redis + network + application CPU |

Khi cache nằm trong JVM, value không phải truyền qua TCP cho mỗi hit, nên có thể rất nhanh. Đánh đổi là **heap được nhân lên theo số instance**, dữ liệu không tự chia sẻ, và những reference sống lâu có thể làm tăng áp lực GC.

## 4. Cache key phải đại diện đúng dữ liệu

Sai sót cache key có thể nguy hiểm hơn cache miss. Ví dụ bảng `product` có `productId=982` trong hai tenant khác nhau. Nếu chỉ dùng:

~~~text
product:982
~~~

thì request của tenant 42 có thể trả object của tenant 84 nếu key bị chia sẻ; đó là **rò rỉ dữ liệu**, không chỉ sai hit rate.

Key phù hợp hơn:

~~~text
product-card:v1:tenant:42:id:982:locale:vi:currency:VND
~~~

Chỉ đưa các chiều thật sự ảnh hưởng value vào key: tenant, quyền/visibility, locale, currency, projection, bộ lọc, phiên bản cấu trúc v.v. Nếu giá trị thay đổi theo permission, chỉ encode tenant chưa chắc đủ; phải kiểm tra quyền **trên mọi request** và chọn cơ chế cache phù hợp.

### 4.1. Key nên ổn định và chuẩn hóa

- Cùng một truy vấn ngữ nghĩa nên cho cùng key; không gắn request ID hoặc timestamp “hiện tại” nếu không cần.
- Chuẩn hóa case, khoảng trắng, thứ tự bộ lọc hoặc locale **theo hợp đồng nghiệp vụ**; hai locale khác nhau không nhất thiết tương đương.
- Không lấy dữ liệu chưa kiểm tra từ URL/token để tự xác định tenant có quyền.
- Với key từ object Java, `equals` và `hashCode` phải nhất quán; ưu tiên record/DTO key **bất biến**.
- Nếu key mutable bị thay đổi sau khi `put`, có thể không tìm lại được entry hoặc làm sai map. Không mutate key khi đã đưa vào `HashMap`/`ConcurrentHashMap`.

~~~java
// Cache key dạng record giúp có equals/hashCode ổn định.
public record ProductCardKey(
        long tenantId, long productId, String locale) {}
~~~

Nếu key chứa dữ liệu nhạy cảm, không đưa nguyên key vào log/metric. Khi cần Redis, thêm prefix/schema version và encoding ổn định giữa các instance; key của JVM không tự là key tương thích của Redis nếu serializer khác nhau.

## 5. Vì sao HashMap không an toàn cho cache dùng nhiều thread?

Web service Java phục vụ nhiều request đồng thời. Với `HashMap` dùng chung, một thread có thể `put` trong khi thread khác `get`/`remove`; `HashMap` **không bảo đảm thread safety** khi truy cập có sửa đổi đồng thời mà không đồng bộ. Cấu trúc map, tính nhìn thấy của thay đổi giữa thread và kết quả đọc có thể không đúng như kỳ vọng.

~~~mermaid
sequenceDiagram
    participant A as HTTP request A
    participant B as HTTP request B
    participant M as Cache Map
    participant D as Database
    A->>M: get(K)
    M-->>A: miss
    B->>M: get(K)
    M-->>B: miss
    A->>D: SELECT K
    B->>D: SELECT K
    D-->>A: Value rev 7
    D-->>B: Value rev 7
    A->>M: put(K, rev 7)
    B->>M: put(K, rev 7)
    Note over A,B: Hai lần nạp trùng; HashMap cũng không an toàn khi bị sửa đồng thời
~~~

Có **hai vấn đề riêng**: (1) `HashMap` không thread-safe khi bị sửa đồng thời; (2) hai request cùng thấy miss và tải nguồn trùng nhau. Ngay cả khi thay bằng `ConcurrentHashMap`, chuỗi `get → DB → put` vẫn có thể gặp **cache stampede**. Thread-safe map không làm một workflow nhiều bước trở thành atomic.

### 5.1. ConcurrentHashMap là bước cải thiện, không phải kết thúc

~~~java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

ConcurrentMap<ProductCardKey, ProductCard> cache =
        new ConcurrentHashMap<>();

ProductCard value = cache.get(key);
if (value == null) {
    value = repository.loadCard(
            key.tenantId(), key.productId()).orElse(null);
    if (value != null) cache.putIfAbsent(key, value);
}
~~~

`ConcurrentHashMap` làm các thao tác như `get`, `putIfAbsent` an toàn trước cạnh tranh theo hợp đồng của map. Nhưng A và B vẫn có thể **đều gọi repository** trước khi một bên `putIfAbsent`. Lệnh `putIfAbsent` chỉ tránh ghi đè entry khi nó đã tồn tại; nó **không gộp nạp nguồn**.

Nếu cần trả đúng value được lưu trong map, còn phải xem kết quả `putIfAbsent`: dữ liệu nguồn của A có thể khác dữ liệu B đã chèn khi writer commit xen giữa. Tính nhất quán của câu trả lời phải dựa trên hợp đồng nghiệp vụ, không chỉ dựa vào API của map.

### 5.2. computeIfAbsent giảm nạp trùng một key trong một JVM

~~~java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

private final ConcurrentMap<ProductCardKey, ProductCard> cache =
        new ConcurrentHashMap<>();

public ProductCard getOrLoad(ProductCardKey key) {
    return cache.computeIfAbsent(key, ignored ->
            repository.loadCard(key.tenantId(), key.productId())
                    .orElse(null));
}
~~~

Với `ConcurrentHashMap`, mapping function được phối hợp nguyên tử cho cùng key, nên các request đồng thời có thể cùng nhận value đã nạp. **Không áp dụng kết luận tương tự cho `HashMap.computeIfAbsent` khi nhiều thread sửa map**.

Giới hạn quan trọng:

- Mapping function nên **ngắn**, không cập nhật đệ quy chính map đang compute. I/O chậm trong mapping function có thể giữ lock bin, ảnh hưởng các key cạnh tranh/collision; cần timeout nguồn.
- Nếu loader trả `null`, map **không lưu** entry, lượt sau lại hỏi nguồn. Không có negative caching.
- Nếu loader ném exception, không có value thành công được cache. Lượt sau có thể lại tải ngay, tạo retry storm nếu nguồn lỗi.
- Không có TTL, eviction, kiểm tra revision, bảo vệ concurrency trên **nhiều key khác nhau**, cũng không điều phối các JVM.
- Loader có thể hoàn tất sau một thay đổi nguồn và làm sống lại value cũ nếu protocol invalidation không được thiết kế cùng đường đọc.

### 5.3. Vì sao synchronized toàn cục không phải lời giải đủ tốt?

~~~java
// Mọi key buộc phải chờ chung một lock khi tải nguồn.
public synchronized ProductCard loadWithGlobalLock(ProductCardKey key) {
    ProductCard value = map.get(key);
    if (value != null) return value;
    ProductCard loaded = source.loadCard(key);
    map.put(key, loaded);
    return loaded;
}
~~~

Đây là **minh họa**, giả định `map` và `source` là các field đã khai báo. Một khóa chung có thể khiến key A đang đợi DB chặn key B độc lập. Nó vẫn không đồng bộ với pod khác, không quản lý TTL hoặc dung lượng. Với ứng dụng thật, thường ưu tiên Caffeine, per-key single-flight và giới hạn tải nguồn.

## 6. Map không có TTL: value sẽ sống bao lâu?

`HashMap` không tự làm entry hết hạn. Một lần `put` giữ reference tới key/value cho đến khi `remove`, `clear`, thay value hoặc map không còn reachable. Nếu DB đã sửa, bản cache **vẫn là snapshot đã lưu**:

~~~text
t=00:00  DB title = "Bản A"; Map.put(K, "Bản A")
t=00:01  DB title = "Bản B"; COMMIT
t=00:02  Map.get(K) -> "Bản A"
t=30:00  Map.get(K) -> vẫn "Bản A" nếu chưa invalidate
~~~

Không có TTL/invalidation, stale có thể kéo dài không giới hạn. TTL là bước đầu của cache lifecycle, nhưng **TTL không đồng nghĩa bản cache đã đúng với DB tại thời điểm request**.

| Chính sách | Cách tính hạn | Đánh đổi |
| --- | --- | --- |
| **Expire-after-write** | Từ lúc tạo/cập nhật entry | Key nóng có thể hết hạn đột ngột, gây burst miss |
| **Expire-after-access** | Từ access theo quy tắc provider | Key nóng được gia hạn liên tục, dữ liệu cũ có thể sống lâu |
| **Refresh-after-write** | Đến mốc cần refresh khi truy cập/luồng nạp | Có thể phục vụ bản cũ trong lúc làm mới; lỗi refresh cần chính sách |
| **TTL + invalidation** | Vừa hết hạn dự phòng vừa xóa sau cập nhật | Event có thể trễ hoặc mất; reader cũ có thể ghi lại |
| **Hard age** | Giới hạn tuổi snapshot kể cả khi đi nhiều tầng | Cần mốc quan sát nguồn đúng, không reset khi copy L2 lên L1 |

Với module DATA_CACHING, mức chấp nhận stale phải được quyết định theo **nghiệp vụ**. Thẻ danh mục có thể cũ một khoảng; bước thanh toán, số dư, tồn kho quyết định hoặc quyền đã thu hồi phải được kiểm tra theo hợp đồng mạnh hơn tại nguồn.

## 7. Tự cài một TTL cache nhỏ bằng ConcurrentHashMap

Đoạn sau chỉ nhằm **học cơ chế**, minh họa expire-after-write với clock đơn điệu, cùng per-key coordination thông qua `compute`. Nó **chưa có** eviction theo kích thước, cleanup chủ động hoặc hỗ trợ đa JVM.

~~~java
// LearningTtlCache.java - Java 17
import java.time.Duration;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.function.Function;
import java.util.function.LongSupplier;

public final class LearningTtlCache<K, V> {
    private record Entry<V>(V value, long loadedAtNanos) {}

    private final ConcurrentMap<K, Entry<V>> entries =
            new ConcurrentHashMap<>();
    private final long ttlNanos;
    private final LongSupplier ticker;

    public LearningTtlCache(Duration ttl, LongSupplier ticker) {
        if (ttl.isNegative() || ttl.isZero()) {
            throw new IllegalArgumentException("TTL must be positive");
        }
        this.ttlNanos = ttl.toNanos();
        this.ticker = ticker; // Production: System::nanoTime.
    }

    public V getOrLoad(K key, Function<K, V> loader) {
        Entry<V> result = entries.compute(key, (k, old) -> {
            long now = ticker.getAsLong();
            if (old != null) {
                long age = now - old.loadedAtNanos();
                if (age >= 0 && age < ttlNanos) return old;
            }
            V fresh = loader.apply(k);
            if (fresh == null) return null; // Không cache NotFound.
            return new Entry<>(fresh, ticker.getAsLong());
        });
        return result == null ? null : result.value();
    }

    public void invalidate(K key) {
        entries.remove(key);
    }

    public int sizeIncludingExpired() {
        return entries.size();
    }
}
~~~

Sử dụng:

~~~java
LearningTtlCache<ProductCardKey, ProductCard> cache =
        new LearningTtlCache<>(
                Duration.ofSeconds(20), System::nanoTime);

ProductCard value = cache.getOrLoad(
        new ProductCardKey(42, 982, "vi"),
        key -> repository.loadCard(
                key.tenantId(), key.productId()).orElse(null));
~~~

### 7.1. Giải thích vòng đời

- `compute` là thao tác atomic theo key theo hợp đồng `ConcurrentHashMap`. Nếu nhiều request cùng key đến gần nhau, loader có thể được gộp khi value được lưu thành công, nhưng loader nặng vẫn có thể làm nghẽn các thao tác cùng bin.
- `ticker` đo **thời gian trôi qua trong JVM**. `System.nanoTime()` phù hợp cho đo elapsed time; nó **không** là timestamp UTC, không nên serialize làm mốc chung giữa các process. Test có thể inject fake ticker tăng theo ý muốn.
- `loadedAtNanos` được lấy sau khi loader hoàn thành để không tính TTL từ lúc DB query còn đang chạy.
- Với TTL bằng 20 giây, request sau 20 giây có thể nạp lại. Nếu loader đọc từ replica lag, TTL mới **không chứng minh** snapshot vừa nạp là hiện hành.
- Nếu `loader` trả null, entry bị loại/không lưu. Không có sentinel âm nên một ID không tồn tại bị hỏi lặp lại vẫn làm source load.

### 7.2. Những giới hạn chưa được giải quyết

1. `Duration.toNanos()` có thể overflow với TTL cực lớn; production phải giới hạn cấu hình thời gian.
2. Exception của loader sẽ propagate; cần timeout DB/HTTP client, retry budget và error classification, không biến lỗi nguồn thành NotFound.
3. `compute` giữ công việc tải trong phạm vi thao tác map; không thích hợp cho I/O chậm hoặc số key quá lớn nếu thiếu giới hạn concurrency.
4. Cache **không tự dọn entry quá hạn nếu không có lần đọc**. Một triệu key ít được dùng có thể còn giữ heap dù đã logically expired.
5. `invalidate` chỉ là xóa local key. Nó không tham gia transaction DB hay đồng bộ các pod.
6. Một writer có thể commit giữa lúc loader đọc DB và lúc value được công bố; không có revision fence hoặc transaction giữa DB và Map.
7. Nếu value mutable, các caller cùng nhận reference có thể sửa object đã cache và gây nhiễm dữ liệu; nên ưu tiên immutable DTO.

### 7.3. TTL hết hạn không đồng nghĩa RAM đã được trả lại

~~~text
Logical expiry:    Entry không được dùng để trả đáp án.
Physical removal:  Key/value không còn reachable qua map.
GC reclaim:        JVM sau đó mới có thể thu hồi vùng nhớ.
~~~

`sizeIncludingExpired()` đếm cả entry đã hết TTL mà chưa có ai truy cập. **Không thể kết luận TTL 20 giây thì object chắc chắn được GC sau 20 giây**: memory phụ thuộc reference graph, chu kỳ cleanup và GC. Đây là một lý do thực tế để dùng cache library có eviction và maintenance đáng tin thay vì tự viết map.

## 8. Vì sao Map không có eviction và admission policy?

Nếu mỗi ngày có 2 triệu unique key và ứng dụng đưa mọi result vào `HashMap`, số entry sẽ tăng không giới hạn nếu không có `remove`. JVM có thể gặp:

- Heap gần đầy, GC pause dài, throughput và p99 xấu đi.
- `OutOfMemoryError` nếu không thể cấp phát thêm.
- CPU tốn cho allocation/serialization và áp lực lên bộ nhớ.
- Cache ô nhiễm bởi những key “đọc một lần rồi thôi”, làm phí RAM.
- Với nhiều pod, **mỗi pod giữ một bản sao**, tổng bộ nhớ toàn cụm có thể tăng theo số instance.

Giới hạn số entry/bytes và **eviction policy** quyết định key nào được giữ khi thiếu chỗ. Một số chính sách thường gặp:

| Chính sách | Quy tắc chọn entry | Điểm mạnh / giới hạn |
| --- | --- | --- |
| **FIFO** | Đuổi entry được chèn sớm nhất | Đơn giản, không hiểu độ nóng khi truy cập |
| **LRU** | Đuổi entry lâu không được truy cập | Tốt khi có locality; quét tuần tự lớn có thể gây pollution |
| **LFU** | Ưu tiên entry có tần suất được truy cập nhiều | Có ích cho hot keys; cần cơ chế đếm/aging |
| **Size/weight bound** | Giới hạn số key hoặc ước lượng trọng lượng entry | Tránh tăng không giới hạn; không tự đảm bảo freshness |
| **Admission policy** | Quyết định value vừa miss có đáng được nhận vào cache không | Giảm pollution do key chỉ dùng một lần |
| **TTL/expiry** | Loại entry không còn hợp lệ theo thời gian | Không tự chọn nạn nhân tối ưu khi thiếu bộ nhớ |

Một value lớn 5 MB và value nhỏ 200 byte đều có thể tính là **một entry** nếu dùng maximumSize. Với workload có payload rất khác nhau, cần cân nhắc weight-based bound, đồng thời nhớ weight là **ước lượng** theo cấu hình chứ không nhất thiết phản ánh heap bytes chính xác.

## 9. Minh họa LRU bằng LinkedHashMap và giới hạn của nó

JDK có `LinkedHashMap` hỗ trợ thứ tự theo lần truy cập qua tham số `accessOrder=true`, cho phép minh họa **LRU** và giới hạn số entry:

~~~java
// LearningLruCache.java - minh họa JDK, không phải Caffeine.
import java.util.LinkedHashMap;
import java.util.Map;

public final class LearningLruCache<K, V> {
    private final Map<K, V> entries;

    public LearningLruCache(int maximumEntries) {
        if (maximumEntries <= 0) {
            throw new IllegalArgumentException("maximumEntries must be > 0");
        }
        this.entries = new LinkedHashMap<K, V>(16, 0.75f, true) {
            @Override
            protected boolean removeEldestEntry(Map.Entry<K, V> eldest) {
                return size() > maximumEntries;
            }
        };
    }

    public synchronized V get(K key) {
        return entries.get(key);
    }

    public synchronized void put(K key, V value) {
        entries.put(key, value);
    }

    public synchronized void invalidate(K key) {
        entries.remove(key);
    }

    public synchronized int size() {
        return entries.size();
    }
}
~~~

Với `accessOrder=true`, thao tác `get` cũng thay đổi thứ tự truy cập bên trong map. Vì `LinkedHashMap` không thread-safe và access-order `get` có thể sửa cấu trúc, ví dụ dùng `synchronized` ở **cả get và put**. `removeEldestEntry` được gọi theo vòng đời thêm entry; nó giới hạn số entry sau insert, **không tự dọn TTL hay làm giảm memory đúng số byte**.

### Thử thứ tự LRU

~~~java
LearningLruCache<Integer, String> lru = new LearningLruCache<>(2);
lru.put(1, "A");
lru.put(2, "B");
lru.get(1);        // 1 trở thành key được truy cập gần hơn.
lru.put(3, "C");   // Vượt hai entries -> evict 2.

assert lru.get(2) == null;
assert "A".equals(lru.get(1));
assert "C".equals(lru.get(3));
~~~

Đây là một bài luyện tập tốt về **eviction dựa trên access**, nhưng không nên coi là cache production: mỗi lượt hit giữ lock chung, không có TTL, negative value, asynchronous maintenance, admission, statistics hoặc memory weighting. Nếu đặt `repository.load(...)` bên trong `synchronized`, một DB query chậm sẽ chặn toàn bộ key; nếu đặt ngoài, concurrent miss có thể làm tải trùng.

### LRU không giải quyết độ mới

Key có thể được truy cập liên tục và do đó không bị LRU đuổi dù dữ liệu nguồn thay đổi. Eviction trả lời câu hỏi **“giữ gì trong RAM khi thiếu chỗ?”**, trong khi TTL/invalidation trả lời câu hỏi **“còn được phép phục vụ value này không?”**. Một hệ thống cần cả hai cơ chế, thường thêm admission và giới hạn tổng tải loader.

## 10. Không lưu tùy tiện null, exception và object mutable

### 10.1. Ba ý nghĩa khác nhau của null

~~~text
map.get(K) == null
  -> Chưa có entry trong cache?
  -> Có entry null được lưu trong HashMap?
  -> Nguồn xác nhận NotFound hay chưa?
~~~

`HashMap` cho phép null key/value trong một số thao tác, nhưng `ConcurrentHashMap` **không chấp nhận null key/value**. Với cả hai, `get` trả null **không đủ** để suy ra DB không có bản ghi. Với `HashMap`, muốn biết key có được ánh xạ tới null hay không có thể dùng `containsKey`; tuy nhiên cache kết quả âm bằng `null` thường khiến ngữ nghĩa dễ nhầm.

Một cách tốt hơn là dùng kết quả có kiểu:

~~~java
// LookupResult.java
public sealed interface LookupResult<T>
        permits LookupResult.Found, LookupResult.Missing {
    record Found<T>(T value) implements LookupResult<T> {}
    record Missing<T>() implements LookupResult<T> {}
}
~~~

`Missing` chỉ nên được tạo khi **nguồn có thẩm quyền xác nhận thật sự không tồn tại**. Nó khác với timeout, SQL exception, 403 hoặc read replica chưa thấy commit. Nếu cache Missing, thường dùng **negative TTL ngắn**, giới hạn cardinality và invalidate sau CREATE.

### 10.2. Đừng cache lỗi nguồn như một kết quả hợp lệ

Ví dụ sai:

~~~java
try {
    return repository.loadCard(id);
} catch (Exception error) {
    return null; // Khi cache null/Missing sẽ biến DB 500 thành 404.
}
~~~

Khi DB timeout, service cần thể hiện lỗi hoặc fallback theo hợp đồng, không khẳng định tài nguyên không tồn tại. Nếu request tiếp theo đến sau 100 ms và DB đã khỏe, một negative entry ghi từ lỗi timeout có thể khiến API tiếp tục sai đến khi TTL hết.

### 10.3. Map giữ reference, không tự tạo bản sao bất biến

~~~java
Map<String, java.util.List<String>> cache = new HashMap<>();
cache.put("roles:42", new java.util.ArrayList<>(java.util.List.of("VIEW")));
java.util.List<String> roles = cache.get("roles:42");
roles.add("ADMIN");  // Đã thay đổi chính list đang nằm trong cache.
~~~

Đây là ví dụ vì sao chia sẻ **mutable object** có thể làm người gọi này ảnh hưởng người gọi khác. Ưu tiên DTO bất biến (`record` với field bất biến thực sự), defensive copy khi cần, và **không cache object có reference đến request/session, HTTP response stream, entity ORM còn lazy proxy hoặc resource cần đóng**.

`record` không tự biến một `List` field thành bất biến sâu: record chứa một list mutable thì list đó vẫn có thể thay đổi nếu không copy như `List.copyOf`. Phải cân nhắc cả memory retention và serializer khi chuyển value giữa Caffeine và Redis.

## 11. Map không tự invalidation khi nguồn dữ liệu thay đổi

Giả sử một `ProductCard` được cache trong JVM. Người quản trị sửa title ở database:

~~~mermaid
sequenceDiagram
    participant U as Admin
    participant S as Write service
    participant D as DB primary
    participant C as Local Map
    participant R as Reader
    U->>S: Cập nhật title
    S->>D: UPDATE + COMMIT revision 8
    D-->>S: OK
    R->>C: get(product 982)
    C-->>R: Value revision 7
    Note over R,D: DB đã mới nhưng Map vẫn giữ bản cũ
~~~

Một `Map.remove(key)` sau khi DB commit có thể giảm stale, nhưng chỉ khi service biết **mọi key phụ thuộc** và event đã đến đúng instance. Không có một transaction nguyên tử mặc định bao trùm DB và cache heap.

### 11.1. Evict sau commit, không phải sau lời gọi UPDATE chưa commit

Nếu evict trước DB commit, một reader có thể miss và nạp lại revision cũ rồi ghi vào Map ngay trước khi writer commit. Nếu cache value mới trước commit, reader khác có thể thấy trạng thái chưa commit, sau đó DB rollback. Tách nguồn có thẩm quyền và bản sao:

~~~text
DB transaction: UPDATE/INSERT -> COMMIT
Sau commit: invalidate hoặc refresh cache, có xử lý lỗi
~~~

Với Spring, `@Transactional` cho DB **không làm Caffeine hoặc Redis tham gia rollback**. `@TransactionalEventListener(AFTER_COMMIT)` giúp gắn thời điểm callback với successful commit khi cấu hình đúng, nhưng event trong memory không bền qua crash. Khi cần khôi phục ý định invalidation, cân nhắc transactional outbox, retry và đo event age.

### 11.2. Reader có thể ghi bản cũ sau invalidation

~~~text
t0  Reader A: cache miss -> DB đọc revision 7
t1  Writer B: DB COMMIT revision 8
t2  Writer B: Map.remove(key)
t3  Reader A: Map.put(key, revision 7)
t4  Reader C: Map.get(key) -> revision 7 (cũ)
~~~

**Một lần remove thành công không ngăn reader chậm put lại value cũ.** Với eventual consistency, TTL ngắn và monitoring có thể là phương án chấp nhận được theo ngân sách stale. Với yêu cầu chặt hơn, cần revision/version fence, key theo epoch hoặc check source revision đúng phạm vi. `ConcurrentHashMap` chỉ bảo vệ các thao tác trong map, **không bao trùm I/O DB trong transaction chung**.

### 11.3. Invalidation theo tất cả chiều cache key

Nếu cùng product xuất hiện ở:

~~~text
product-card:v1:tenant:42:id:982:locale:vi
product-card:v1:tenant:42:id:982:locale:en
product-search:v1:tenant:42:filter:...
catalog-summary:v2:tenant:42
~~~

thay đổi product có thể ảnh hưởng nhiều cache dẫn xuất, không chỉ cache theo ID. Dùng event chứa phạm vi phụ thuộc, epoch/version cho nhóm dữ liệu hoặc TTL phù hợp. Không nên `clear()` toàn bộ cache mỗi khi sửa một bản ghi nếu điều đó khiến mọi key cùng miss và nguồn quá tải.

## 12. Cache miss đồng thời: stampede vẫn xảy ra với Map

Một request duy nhất không cho thấy mọi vấn đề concurrency. Giả sử 500 request cùng hỏi một sản phẩm hot đúng khi TTL vừa hết. Nếu code đơn giản là:

~~~java
ProductCard value = map.get(key);
if (value == null) {
    value = repository.loadCard(key); // 500 request đều có thể đến đây.
    map.put(key, value);
}
~~~

thì có thể hình thành gần **500 truy vấn nguồn trùng nội dung**. Ngay cả khi `map` là `ConcurrentHashMap` và từng thao tác đều thread-safe, đoạn `get → load → put` **không phải một thao tác nguyên tử**.

### 12.1. Các cách giảm dồn tải

| Biện pháp | Vai trò | Giới hạn |
| --- | --- | --- |
| `ConcurrentHashMap.computeIfAbsent` | Điều phối loader cùng key trong một map khi value chưa tồn tại | Mapping function nặng có thể block; không có TTL/dung lượng |
| Caffeine `Cache.get(key, loader)` | Coalesce load cùng key trong **một JVM** theo cache API | Không phải single-flight toàn cụm; cần timeout và error policy |
| Local single-flight bằng Future | Dùng chung công việc in-flight cùng key | Phải dọn Future, xử lý cancel/timeout; có thể tăng memory |
| TTL jitter | Cho **nhiều key khác nhau** hết hạn lệch nhau | Không ngăn 500 request cùng một key miss |
| Refresh ahead | Làm mới trước khi quá hạn theo chính sách | Có thể dùng bản cũ; background refresh lỗi cần xử lý |
| Source bulkhead/semaphore | Giới hạn tổng loader/DB connections | Không tự deduplicate cùng dữ liệu |
| Redis lease/distributed coordination | Giảm loader trùng qua nhiều pod khi cần | Lease hết hạn có thể có hai leader; không bảo đảm exactly-once |

Trước khi thêm một distributed lock phức tạp, đo số request cùng key miss trong một JVM và số instance. Với một service nhỏ, local Caffeine loading API + source limit có thể đủ. Với hàng trăm pod đồng thời mất cache, vẫn phải đo duplicate loads **toàn cụm**.

### 12.2. Lỗi nguồn cũng cần gộp và giới hạn retry

Nếu một leader tải DB bị timeout, các follower không nên ngay lập tức tự retry một request nguồn riêng; đó là một **retry storm**. Thiết kế deadline, backoff, circuit breaker và retry budget phù hợp. Một lỗi 500 không nên bị giữ thành NotFound; một lỗi cache có thể fallback nguồn **chỉ trong ngân sách tải**.

## 13. Một Map trong JVM không phải cache chia sẻ toàn cụm

Giả sử dịch vụ Spring Boot chạy ba pod, mỗi pod tự tạo:

~~~java
private final Map<ProductCardKey, ProductCard> cache =
        new ConcurrentHashMap<>();
~~~

Thực tế có **ba map độc lập**, mỗi map nằm trong heap JVM riêng. Pod A `cache.put` không khiến pod B hoặc C thấy entry; pod A `cache.remove` cũng không invalidate B/C.

~~~text
Pod A (JVM A)  Map[K]=rev 7
Pod B (JVM B)  Map[K]=rev 8
Pod C (JVM C)  Map[K]=miss
                 |
            DB primary rev 8
~~~

| Vấn đề | Tác động |
| --- | --- |
| **Dữ liệu không đồng bộ** | A và B có thể trả version khác nhau |
| **Cache cold sau deploy** | Pod mới chưa có dữ liệu, cần nạp nguồn |
| **Memory duplication** | Một value được nhân bản trên nhiều JVM |
| **Không có shared hit rate** | Hit/miss phụ thuộc routing và thời gian sống từng pod |
| **Evict không lan truyền** | Xóa A không đồng nghĩa xóa B |
| **Thay đổi số replicas** | Khi scale từ 3 lên 30, source QPS miss có thể tăng đột biến |

Một cache L1 trong JVM vẫn rất hữu ích khi mục tiêu là latency thấp, nhưng cần **TTL/eviction theo pod** và chính sách invalidation khi dữ liệu nguồn thay đổi. Nếu cần trạng thái cache chung để giảm duplicate loads giữa pod, có thể dùng Redis L2, nhưng **Redis không làm các Map L1 tự invalidation**.

### 13.1. Mô hình L1 + L2

~~~mermaid
flowchart TD
    U["HTTP request"] --> L1["Caffeine L1 trong JVM"]
    L1 -->|Hit hợp lệ| R["Return"]
    L1 -->|Miss / stale| L2["Redis L2 dùng chung"]
    L2 -->|Hit hợp lệ| P["Populate L1 theo revision và TTL"]
    P --> R
    L2 -->|Miss| D["DB primary hoặc nguồn đủ mới"]
    D --> W["Ghi Redis L2, Caffeine L1 nếu hợp lệ"]
    W --> R
~~~

Thêm tầng cache tạo **thêm trạng thái** phải quản lý: TTL L1/L2 độc lập, invalidation sau commit, Caffeine hit dù Redis mới hơn, Redis replica lag, key schema khác nhau và stale-write race. Không được mặc nhiên “L2 mới thì L1 đã mới”.

### 13.2. Read-your-writes không tự xảy ra khi dùng Map

User vừa cập nhật product ở pod A, lần GET kế tiếp đi tới pod B còn giữ revision cũ. Nếu API yêu cầu sau commit phải thấy bản mình vừa ghi, các lựa chọn gồm:

- Trả DTO đã commit trong response ghi.
- Truyền minimum revision/commit token để read path không trả bản có revision thấp hơn.
- Route đọc tới nguồn có thẩm quyền (hoặc đợi phiên bản phù hợp) khi cần.
- Sử dụng invalidation/revision epoch theo hợp đồng, với cơ chế xử lý event lỗi.

Không dùng một Map hit chỉ vì object “vừa mới được đọc” mà bỏ qua kiểm tra quyền hoặc mức nhất quán. Với những quyết định cần tính đúng tức thời, phải kiểm tra tại nguồn có transaction/điều kiện đồng thời phù hợp.

## 14. Thay Map tự viết bằng Caffeine khi cần cache JVM nghiêm túc

Caffeine là thư viện cache trong Java có các chính sách về maximum size/weight, expiry, refresh, loading và thống kê. Nó được thiết kế để giải quyết nhiều vấn đề vận hành mà một `Map` demo phải tự viết và tự kiểm chứng.

### 14.1. Một cache-aside dùng Cache.get(key, loader)

~~~java
// CaffeineProductCardCache.java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.Optional;

public final class CaffeineProductCardCache {
    private final ProductRepository repository;
    private final Cache<ProductCardKey, ProductCard> cache =
            Caffeine.newBuilder()
                    .maximumSize(20_000)
                    .expireAfterWrite(Duration.ofSeconds(60))
                    .recordStats()
                    .build();

    public CaffeineProductCardCache(ProductRepository repository) {
        this.repository = repository;
    }

    public Optional<ProductCard> read(ProductCardKey key) {
        // Auth phải được kiểm tra trước khi gọi method này.
        ProductCard value = cache.get(key, k ->
                repository.loadCard(
                        k.tenantId(), k.productId()).orElse(null));
        return Optional.ofNullable(value);
    }

    public void invalidateAfterCommit(ProductCardKey key) {
        cache.invalidate(key);
    }

    public com.github.benmanes.caffeine.cache.stats.CacheStats stats() {
        return cache.stats();
    }
}
~~~

So với `HashMap` demo:

- `maximumSize(20_000)` áp giới hạn **số entry**; không phải 20.000 byte.
- `expireAfterWrite(60 s)` xác định TTL nạp/ghi, không thay thế invalidation theo thay đổi DB.
- `Cache.get(key, loader)` phối hợp việc nạp cùng key trong **một cache instance**, thường tránh nhiều request đồng thời gọi repository cho cùng key trong cùng JVM.
- `recordStats()` giúp theo dõi hit/miss, load, eviction và nhận diện tác động vận hành.
- `invalidate` vẫn chỉ tác động cache instance đó; không tự đồng bộ qua Redis hoặc các pod.

**Giới hạn của ví dụ:** Repository trả `Optional.empty()` làm loader trả null, nên **không lưu NotFound**. Nếu có hàng nghìn request tới cùng ID không tồn tại, mỗi flight hoàn tất mà không có entry và request đến sau có thể tải lại. Muốn negative caching, dùng sentinel có kiểu hoặc cache riêng với TTL âm ngắn và kiểm soát quyền.

### 14.2. Không mặc định Caffeine là distributed cache

Caffeine quản lý RAM trong **process**. Nó không tự sao chép dữ liệu sang JVM khác, cũng không làm các bản sao cùng revision sau DB commit. Khi mở rộng 30 pod, có 30 cache local độc lập. Nếu dùng L1 Caffeine + L2 Redis, cần thiết kế loader/invalidation ở cả hai tầng; Caffeine không tự tạo Redis L2 khi chỉ thêm dependency.

### 14.3. Dung lượng tính theo entry hay weight?

Với value có kích thước tương đối đồng đều, `maximumSize` thường đơn giản để bắt đầu. Nếu value cực kỳ khác nhau, Caffeine có `maximumWeight` kết hợp `weigher`:

~~~java
Cache<ProductCardKey, ProductCard> weighted =
        Caffeine.newBuilder()
                .maximumWeight(10_000_000)
                .weigher((ProductCardKey key, ProductCard card) ->
                        Math.max(1, card.title().length()))
                .build();
~~~

Weight ở đây chỉ là **số ký tự title theo hàm weigher ví dụ**, không phải bytes heap. `maximumWeight(10_000_000)` giới hạn tổng weight theo hàm đó chứ không đồng nghĩa cache chiếm đúng 10 MB. Hàm weight production phải phù hợp payload và phải đủ rẻ; nếu nhiều object graph/metadata thì cần đo heap thật.

## 15. Spring Cache: abstraction tiện lợi nhưng không tự giải quyết mọi chính sách

Spring Cache cho phép dùng `@Cacheable`, `@CachePut`, `@CacheEvict` với `CacheManager`. Khi cấu hình provider là Caffeine, một method gọi qua Spring proxy có thể dùng cache local mà không cần tự `get/put` trong body.

### 15.1. Config CaffeineCacheManager

~~~java
// LocalCacheConfiguration.java
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import org.springframework.cache.CacheManager;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableCaching
public class LocalCacheConfiguration {
    @Bean
    CacheManager cacheManager() {
        CaffeineCacheManager manager = new CaffeineCacheManager(
                "catalogCards");
        manager.setCaffeine(Caffeine.newBuilder()
                .maximumSize(20_000)
                .expireAfterWrite(Duration.ofSeconds(60))
                .recordStats());
        return manager;
    }
}
~~~

### 15.2. Đọc có cache theo tenant/id

~~~java
// CachedProductCardReader.java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class CachedProductCardReader {
    private final ProductRepository repository;

    public CachedProductCardReader(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "catalogCards",
        key = "#p0 + ':' + #p1",
        sync = true
    )
    public ProductCard load(long tenantId, long productId) {
        return repository.loadCard(tenantId, productId)
                .orElse(null);
    }
}
~~~

Đây là ví dụ Spring Boot với dependency Spring Cache và Caffeine phù hợp; cần cấu hình thêm bảo mật và serialization theo hệ thống thực. `sync=true` yêu cầu provider đồng bộ loader theo hợp đồng nó hỗ trợ; với Caffeine có thể giảm miss đồng thời trong JVM, **không tạo lock phân tán**. Cách xử lý null, Optional và các ràng buộc của `sync` phụ thuộc provider/framework version; cần kiểm tra và thử nghiệm, không tự suy provider sẽ negative-cache null.

### 15.3. Những cạm bẫy của abstraction

1. `@Cacheable` chỉ chạy khi lời gọi đi qua proxy theo chế độ mặc định; self-invocation trong cùng bean thường bỏ qua caching advice.
2. TTL không phải thuộc tính tự có của `@Cacheable`; nó được cấu hình ở `CacheManager`/provider.
3. `@CacheEvict` mặc định chạy sau method thành công theo thứ tự advice, **không tự bảo đảm sau DB commit** khi method có `@Transactional` và nhiều interceptor. Cần kiểm tra transaction boundary thật.
4. Value từ một method có quyền truy cập phụ thuộc principal không nên bị cache theo mỗi `productId` rồi trả trực tiếp trước khi kiểm tra authorization.
5. `sync=true` không tự chống stampede xuyên nhiều pod; cũng không làm invalidation/revision guard chạy ở mọi JVM.
6. Không nhầm cache name và key builder của Caffeine với key namespace/serializer của Redis nếu đổi provider.

Một cách tách trách nhiệm rõ ràng là để **service bên ngoài kiểm tra quyền**, sau đó gọi một bean caching nội bộ cho dữ liệu có scope xác định. Nhưng ngay cả vậy, cần xem dữ liệu có khác theo principal hay không. Với dữ liệu bảo mật, quyết định quyền phải được kiểm tra ở đúng ranh giới của **mọi request**, kể cả cache hit.

## 16. Khi nào chuyển từ Caffeine sang Redis hoặc kết hợp cả hai?

| Nhu cầu | Map học tập | Caffeine L1 | Redis L2 / phân tán |
| --- | --- | --- | --- |
| Hiểu khái niệm get/put/miss | **Rất phù hợp** | Phù hợp | Không cần cho bài demo |
| Tính an toàn nhiều thread | Tự đồng bộ/ConcurrentHashMap | API cache chuyên dụng | Redis server + cluster client |
| TTL/eviction/admission | Phải tự cài | Có chính sách sẵn, cần cấu hình | TTL/maxmemory, chính sách eviction và dung lượng Redis |
| Hit latency trong process | Rất thấp | Rất thấp, có overhead quản lý | Có network RTT + serializer |
| Chia sẻ giữa nhiều pod | Không | Không tự chia sẻ | Có thể chia sẻ value trong Redis |
| Survive JVM restart | Không | Không | Có thể còn theo topology/persistence Redis; không suy bền như DB |
| Invalidation sau DB commit | Tự thiết kế | Tự thiết kế | Tự thiết kế, có thể dùng outbox/event |
| Observability | Tự gắn metrics | Có stats và integration metrics | Redis metrics, client instrumentation |
| Kiểm soát cache stampede | Tự cài | Coalescing trong JVM theo API | Không tự single-flight đa pod; cần phối hợp riêng khi cần |
| Consistency dữ liệu giao dịch | Không tự bảo đảm | Không tự bảo đảm | Không tự bảo đảm |

**Chọn theo mục tiêu cụ thể:** Caffeine thường phù hợp khi cache working set nhỏ/vừa, hit cần nhanh và có thể chấp nhận bản sao per-instance. Redis phù hợp khi muốn chia sẻ value, giảm tải nguồn xuyên pod hoặc có topology phân tán; đổi lại thêm network, serializer, failover và cache-coherence. Hai tầng có thể phối hợp nhưng làm trạng thái phức tạp hơn; không phải hệ thống nào cũng cần cả hai.

## 17. Đo giá trị và chi phí của cache JVM

Một cache Map có thể khiến demo nhanh hơn nhưng chưa chắc làm production tốt hơn. Cần đo hiệu quả **theo request, nguồn và bộ nhớ**, đồng thời theo dõi lỗi tính đúng đắn.

| Nhóm | Chỉ số | Điều nó trả lời |
| --- | --- | --- |
| Cache | Hit count, miss count, hit ratio theo cache name | Bao nhiêu request không cần nạp nguồn? |
| Loader | Load count, success/error, duration p95/p99, concurrent loads | Nguồn phải làm bao nhiêu việc? |
| Bộ nhớ | Entry count, bytes/heap estimate, live heap, allocation rate, GC pause | Map có giữ quá nhiều reference hay gây latency đuôi? |
| Vòng đời | Expired entries, eviction cause (SIZE/EXPIRED), negative entries | Cache bị churn/ô nhiễm hay TTL quá ngắn? |
| Nguồn | DB/API QPS, CPU, connection pool, timeouts | Cache có thật sự giảm tải nguồn? |
| API | p50/p95/p99 latency, errors, throughput | Người dùng có nhận lợi ích không? |
| Nhất quán | Stale reads, source revision gap, invalidation lag, read-your-writes violations | Cache có trả dữ liệu đúng hợp đồng? |
| Multi-instance | Hit/miss theo pod, warmup after deploy, duplicate loader count | Một pod hot có che khuất cache cold ở các pod khác? |

### 17.1. Công thức hit ratio và giới hạn của nó

~~~text
hitRatio = hits / (hits + misses)

sourceReadRatio = sourceReads / totalRequests

loadErrorRatio = loadErrors / totalLoaderAttempts
~~~

Mỗi mẫu số cần nhất quán. Nếu request đi qua Caffeine L1 rồi Redis L2, cache hit ratio theo L2 thường được tính trên **các lượt hỏi L2**, không trên toàn bộ request. Không cộng trực tiếp tỷ lệ hit của hai tầng. Nếu một miss đồng thời được coalescing, nhiều API misses có thể chỉ tạo **một source read**.

### 17.2. Ước lượng latency với cùng workload

Giả sử cache hit mất 0,1 ms, source load cho miss mất 20 ms và tỷ lệ hit 80%. Trong mô hình trung bình lý tưởng:

\[
E[L] \approx 0{,}8\times 0{,}1 + 0{,}2\times 20 = 4{,}08\text{ ms}
\]

Đây chỉ là **ước lượng minh họa**, chưa tính auth, serialization, kết nối, retry, GC, queue, DB pool, overhead cache và phân bố p99. Nếu cache miss đến đồng thời hoặc bị eviction hàng loạt, một số request có latency rất cao dù trung bình đẹp. Cần benchmark với workload và concurrency đại diện.

### 17.3. Ước tính bộ nhớ từ entry count có thể sai lớn

`entries.size() × kích thước DTO trên giấy` thường đánh giá thấp RAM vì còn key object, bucket/node structures, reference, object header, strings, arrays, metadata và overhead allocator/GC. Với Caffeine `maximumWeight`, weight cũng có thể là **đơn vị logic**, không phải byte.

Đo memory bằng JVM metrics, heap profiler trong môi trường phù hợp, `live heap after GC` và phân bố kích thước value. Không lấy các con số ước lượng giả định để đặt hard capacity production mà không thử tải. Khi cache lớn gần memory limit, xem GC pause và OOM risk trước khi tăng TTL.

### 17.4. Không ghi raw key vào metric label

Một triệu product ID hoặc token làm nhãn metric sẽ gây cardinality nổ và có thể lộ thông tin. Dùng cache name, operation, outcome, size band, loại eviction và nhóm source errors. Khi cần điều tra hot key cụ thể, sử dụng trace/sample với mã hóa/ẩn danh và quyền truy cập thích hợp.

## 18. Kiểm thử Map cache có kiểm soát thời gian và concurrency

### 18.1. Các bài test cần thiết

| Test | Cách thiết lập | Kỳ vọng |
| --- | --- | --- |
| Miss đầu tiên | Cache rỗng, repository trả value | Source load một lần, entry được lưu |
| Hit tiếp theo | Gọi cùng key trước TTL | Không nạp nguồn, value đúng scope |
| Khác tenant cùng ID | Hai tenant có product ID 982 | Không cùng key, không trả chéo dữ liệu |
| Tham số ảnh hưởng value | Locale/permission/projection khác nhau | Không tái sử dụng value sai ngữ nghĩa |
| NotFound | Repository trả Optional.empty | Không nhầm thành lỗi; negative cache theo policy nếu có |
| DB timeout/500 | Repository ném exception | Không cache như NotFound/Found |
| TTL vừa trước ngưỡng | Fake ticker ở TTL trừ một tick | Vẫn hit nếu hợp đồng quy định như vậy |
| TTL tại ngưỡng | Fake ticker đạt TTL | Entry không được trả như fresh |
| Key hết hạn nhưng không được đọc | Ghi nhiều key, không truy cập | Chứng minh TTL demo chưa cleanup physical |
| Size eviction | LRU capacity=2, chèn 3 key | Entry có access cũ nhất bị loại |
| Hit sửa access order | LinkedHashMap accessOrder=true | Entry được đọc gần nhất ít bị evict hơn |
| 100 request cùng key | Dùng barrier giữ loader | Gộp nạp nếu API hỗ trợ; follower đều hoàn tất |
| 100 key khác nhau | Dùng source fake và concurrency | Không khóa toàn bộ cache làm chậm key độc lập |
| Invalidation sau COMMIT | Cache rev 7, nguồn commit rev 8 | Entry cũ bị bỏ qua theo hợp đồng |
| Reader ghi sau invalidation | Barrier giữa SELECT và cache put | Không vi phạm revision/stale budget |
| Restart JVM | Tạo instance cache mới | Cache local mất, nguồn có kế hoạch warmup |
| Cold start 30 pod | Nhiều worker instance cùng miss | Source QPS trong ngân sách |
| Mutable value | Caller sửa value sau hit | Không gây thay đổi chung ngoài ý muốn |
| Quyền bị thu hồi | Cached value cũ, quyền thay đổi | Không dùng cache làm bypass authorization |

### 18.2. Test TTL không cần sleep

Với `LearningTtlCache` ở mục 7, inject fake ticker để kiểm soát thời gian:

~~~java
// Ý tưởng test theo phong cách JUnit, giả sử đã import assertEquals.
java.util.concurrent.atomic.AtomicLong ticker =
        new java.util.concurrent.atomic.AtomicLong(1_000_000L);
java.util.concurrent.atomic.AtomicInteger loads =
        new java.util.concurrent.atomic.AtomicInteger();

LearningTtlCache<String, String> cache =
        new LearningTtlCache<>(
                Duration.ofSeconds(10), ticker::get);

java.util.function.Function<String, String> loader = key -> {
    loads.incrementAndGet();
    return "value-" + loads.get();
};

assertEquals("value-1", cache.getOrLoad("K", loader));
assertEquals("value-1", cache.getOrLoad("K", loader));
assertEquals(1, loads.get());

ticker.addAndGet(Duration.ofSeconds(10).toNanos());
assertEquals("value-2", cache.getOrLoad("K", loader));
assertEquals(2, loads.get());
~~~

Test này cố tình **không dựa vào `Thread.sleep`**, nên nhanh và ít flakiness. Nó xác minh logic expire khi được truy cập, **không** xác minh memory được dọn sau TTL.

### 18.3. Test concurrency bằng barrier

Để tái tạo duplicate load, điều phối nhiều request cùng thấy miss trước khi repository trả:

~~~text
Tạo CountDownLatch start = 1 và CountDownLatch allowLoad = 1.
Cho N worker chờ start; khi start mở, cùng gọi cache.getOrLoad(K).
Fake loader tăng AtomicInteger loads, đợi allowLoad.
Khi đã có follower chờ, mở allowLoad; await N futures.
Kiểm tra:
 - Không có deadlock/thread bị treo.
 - Với cơ chế coalescing cùng key và value non-null,
   số loader của một flight đúng theo hợp đồng (ví dụ 1).
 - Với get-then-load-then-put đơn giản, có thể có >1 loader.
~~~

**Không dựa vào một lần chạy ngẫu nhiên** để kết luận không có race. Với invalidation, thêm barrier ở các mốc `DB SELECT → COMMIT → cache.remove → cache.put` để buộc lịch stale-write race. Với giả định về multi-instance, cần kiểm thử trên nhiều JVM/pod, không chỉ test `ConcurrentHashMap` trong một process.

## 19. Tình huống thực hành

### Tình huống A — Một HashMap chạy tốt ở local nhưng sai trên server

Lúc phát triển, chỉ có một thread thử API đọc sản phẩm; cache hit đúng. Khi triển khai Spring Boot với nhiều request đồng thời, một số lần nạp trùng, kết quả không nhất quán và bộ nhớ tăng.

**Phân tích:** `HashMap` không bảo đảm truy cập sửa đổi đồng thời. Chuyển sang cấu trúc đồng thời chỉ sửa **một** vấn đề; còn get–load–put, TTL, eviction, memory bound và invalidation. Bắt đầu bằng Caffeine với size/TTL rõ rồi đo cache misses, source QPS, p99 và lỗi đồng thời.

### Tình huống B — Map chứa dữ liệu cũ sau khi sửa sản phẩm

Admin cập nhật tên sản phẩm trong DB thành revision 8. JVM A vẫn giữ revision 7 trong `HashMap`, không có thời hạn hay event xóa.

**Phân tích:** Map không biết DB commit. Nếu chấp nhận stale tối đa 60 giây, chọn TTL phù hợp, invalidation sau commit và giám sát; nếu cần mạnh hơn, kiểm tra revision/epoch hoặc dùng nguồn tại điểm quyết định. Một lần `remove` chưa đủ để loại stale-write race nếu loader cũ còn chạy.

### Tình huống C — HashMap “nhớ” 3 triệu kết quả một lần

API sinh ra nhiều tổ hợp query khác nhau, mỗi tổ hợp chỉ được yêu cầu một lần nhưng đều được đưa vào Map. Sau vài giờ, heap và GC pause tăng mạnh.

**Phân tích:** Không có capacity bound hoặc admission. Key cardinality tăng làm cache ít giá trị nhưng giữ object lâu. Giới hạn đầu vào/key, maximumSize/weight, TTL/eviction và cân nhắc không cache những truy vấn hiếm. Đo memory/GC, không chỉ hit rate.

### Tình huống D — LRU làm key hot sống mãi dù DB đã đổi

Nhóm cài `LinkedHashMap(accessOrder=true)` với LRU capacity=100. Một key được đọc mỗi giây, ít khi bị eviction. DB đã thay đổi key đó nhưng ứng dụng không có TTL/invalidation.

**Phân tích:** **LRU là cơ chế chọn entry khi thiếu chỗ**, không phải freshness policy. Cần TTL và invalidation theo revision; bản hot không được suy là bản đúng. Ngược lại, TTL hết hạn cũng không thay thế size bound.

### Tình huống E — computeIfAbsent bị DB timeout

100 request tới cùng một key trống. Một loader chạy `repository.loadCard` bên trong `ConcurrentHashMap.computeIfAbsent`, DB tạm treo. Nhiều caller chờ, rồi DB phục hồi và request đồng loạt retry.

**Phân tích:** Gộp request giảm duplicate loads nhưng leader chậm có thể giữ nhiều waiter, ảnh hưởng timeout và bin contention. Giới hạn loader timeout, follower deadline, nguồn concurrency, retry budget. Khi cần asynchronous loading/cancellation, ưu tiên một thư viện/kiến trúc single-flight có lifecycle rõ thay vì mapping function tự viết.

### Tình huống F — Cache NotFound bằng null

Ứng dụng `map.get(key)==null` rồi kết luận 404. Một lần Redis/DB timeout bị bắt exception và đổi thành null, sau đó status 404 bị cache, khiến đối tượng có thật không truy cập được.

**Phân tích:** Cache miss, nguồn NotFound và nguồn error phải là ba trạng thái. Dùng typed result `Found/Missing` khi nguồn xác nhận, TTL âm ngắn và invalidation sau CREATE. Đối với quyền truy cập, không cache một 403 bị che thành 404 trong key dùng chung.

### Tình huống G — Pod A xóa cache nhưng pod B còn trả bản cũ

Service có hai pod, mỗi pod có Caffeine/Map L1. Writer ở pod A commit DB rồi gọi `cache.invalidate(key)` tại A. GET tiếp theo đi tới B và vẫn trả revision trước.

**Phân tích:** Hai heap độc lập. Invalidation local không lan sang B; cần event, TTL hard bound, revision check hoặc đường đọc nguồn phù hợp. Thêm Redis L2 chia sẻ value không tự làm L1 ở B bị invalidate. Kiểm thử và đo commit-to-visible trên **cả các instance**.

### Tình huống H — Giảm TTL từ 10 phút còn 1 giây

Nhóm thấy stale vượt mức nên giảm TTL xuống 1 giây. Cache hit giảm, DB QPS tăng 30 lần, p99 xấu đi và connection pool cạn khi nhiều key hết hạn.

**Phân tích:** TTL ngắn hơn có thể giảm thời gian giữ snapshot nhưng tăng miss và cache stampede. Cần kiểm tra hợp đồng stale thực, invalidation/revision guard, Caffeine coalescing, TTL jitter cho nhiều key khác nhau và source concurrency. Đo cả freshness lẫn hiệu năng, không chỉ rút TTL cho đến khi “đủ mới”.

### Tình huống I — Hai tenant dùng chung ProductCard mutable

Service cache `product:982` và trả một object mutable. Request từ tenant B đọc đúng ID nhưng nhận thông tin tenant A; một method khác còn mutate field của object đã cache.

**Phân tích:** Cần key đúng scope, authorization trên mọi request và immutable/defensive DTO. Thread-safe map không ngăn logic key sai hay mutate value. Với dữ liệu nhạy cảm, trả sai tenant là vấn đề bảo mật không thể xem là stale thông thường.

## 20. Checklist trước khi dùng Map làm cache

- [ ] Chỉ dùng `HashMap` demo khi **không có truy cập sửa đổi đồng thời**, hoặc đã đồng bộ đúng; trong web service ưu tiên cache library.
- [ ] Đã xác định source of truth, data owner và loại kết quả nào được phép cache.
- [ ] Key chứa đủ tenant, projection, locale, quyền/visibility và tham số ảnh hưởng value, với `equals/hashCode` ổn định.
- [ ] Có input validation và không để key cardinality tăng vô hạn do request ID/timestamp.
- [ ] Đã phân biệt `cache miss`, `authoritative NotFound` và `source error`; không biến 403/500 thành Missing.
- [ ] Không cache object mutable/session/request reference hoặc tài nguyên cần đóng theo cách chia sẻ không an toàn.
- [ ] Có expiry/TTL theo nghiệp vụ và biết rằng TTL không tự giải phóng memory hoặc bảo đảm source revision mới.
- [ ] Có size/weight bound, eviction/admission và quan sát memory/GC, không để Map tăng mãi.
- [ ] Với các miss đồng thời, đã đánh giá `get → load → put` và nhu cầu single-flight, source timeout/bulkhead.
- [ ] Khi writer thay đổi nguồn, đã có invalidation sau commit và xét stale-write race giữa reader/writer.
- [ ] Nếu dùng nhiều JVM, đã tính invalidation L1 đa pod và hit/miss riêng từng pod.
- [ ] Không dùng cached snapshot để quyết định giá cuối, tồn kho, số dư hoặc quyền quan trọng khi cần nguồn hiện hành.
- [ ] Nếu dùng Caffeine, đã cấu hình `maximumSize/maximumWeight`, `expireAfterWrite`, `recordStats` và chính sách loader/negative cache.
- [ ] Nếu dùng Spring Cache, đã kiểm chứng proxy/self-invocation, provider, TTL, key, `sync` và thứ tự advice so với transaction.
- [ ] Nếu thêm Redis L2, đã có serializer/key schema, TTL/eviction, failure fallback, version/invalidation và đo mạng.
- [ ] Có hit/miss/load errors, source QPS, API p95/p99, GC pause, stale violations và memory metrics.
- [ ] Đã kiểm thử bằng fake ticker, barrier concurrency, rollback/invalidation, source timeout, nhiều tenant, nhiều JVM và cache cold start.
- [ ] Khi cache không đem lại lợi ích thật hoặc làm sai dữ liệu, có phương án bypass/rollback theo nghiệp vụ.

**Ghi nhớ:** `Map<K,V>` là mô hình tốt để hiểu **key → value, hit → miss → load → put**. Nhưng nó mới chỉ giải quyết *lưu một bản sao trong bộ nhớ*. Cache thực tế còn phải trả lời **giữ bao lâu, giữ bao nhiêu, xóa khi nào, ai được phép đọc, nhiều thread/pod cùng truy cập ra sao, miss đồng thời sẽ tác động nguồn thế nào và làm sao đo dữ liệu còn đúng**. Caffeine, Redis và Spring Cache cung cấp những công cụ hữu ích cho các bài toán đó, nhưng không thay thế trách nhiệm xác định hợp đồng nhất quán và vận hành của ứng dụng.
