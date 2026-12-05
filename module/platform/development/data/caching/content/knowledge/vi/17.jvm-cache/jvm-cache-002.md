# ConcurrentHashMap và những bảo đảm không bao gồm TTL

## 1. Một concurrent map chưa phải cache hoàn chỉnh

Trong chương **Cache trong JVM** của module **DATA_CACHING**, một cách cache rất dễ viết là:

~~~java
private final ConcurrentHashMap<String, ProductSnapshot> cache =
    new ConcurrentHashMap<>();

ProductSnapshot get(String key) {
    return cache.computeIfAbsent(key, this::loadFromDatabase);
}
~~~

Đoạn code trên có ưu điểm: các thread trong **cùng một JVM** có thể truy cập map an toàn, và `computeIfAbsent` phối hợp việc điền một key còn trống. Nhưng nó chưa giải quyết các câu hỏi của một hệ cache:

- Một bản ghi nằm trong map hơn 30 ngày có tự hết hạn không?
- Khi database thay đổi giá, ai invalidates entry cũ?
- Nếu có một triệu key, map có tự giới hạn số entry và bộ nhớ không?
- Loader đọc snapshot cũ có thể put sau một event invalidation không?
- Có tám Spring Boot pods thì thao tác trên pod A có phối hợp với pod B không?
- Khi source bị timeout, cơ chế nào phân loại lỗi, retry, chặn cache stampede?

**ConcurrentHashMap trả lời vấn đề đồng thời của thao tác map, không phải chính sách sống/chết và độ mới của cache.** Mục tiêu DATA_CACHING là giảm độ trễ và tải nguồn dữ liệu, đồng thời kiểm soát **tính đúng đắn, độ mới và dung lượng**; cần phân biệt rõ thread safety với TTL, eviction, invalidation và consistency.

Sau bài học, bạn có thể giải thích bảo đảm atomicity/visibility của `ConcurrentHashMap`; sử dụng đúng `putIfAbsent`, `computeIfAbsent`, `compute`, `merge` và conditional `remove`; nhận ra rủi ro mutable value, memory growth và single-flight chỉ trong một JVM; thiết kế cache với Caffeine, Spring Cache và Redis; đồng thời viết kiểm thử TTL, race và quá tải.

## 2. `ConcurrentHashMap` cung cấp và không cung cấp điều gì?

`java.util.concurrent.ConcurrentHashMap` là implementation của `ConcurrentMap` được thiết kế để nhiều thread trong một process Java đọc/ghi đồng thời.

| Chủ đề | Bảo đảm có thể dựa vào | Không được tự suy ra |
| --- | --- | --- |
| Cấu trúc map | Các thao tác công khai theo contract an toàn cho concurrent access | Mọi chuỗi nghiệp vụ dùng map đều nguyên tử |
| `get`, `put` | Mỗi thao tác có semantics rõ ràng trong concurrency | `get` rồi `put` là một transaction |
| Conditional operations | `putIfAbsent`, `remove(key,value)`, `replace` kiểm tra/ghi nguyên tử | Phối hợp nguyên tử với database hay Redis |
| Computation | `computeIfAbsent`, `compute`, `merge` phối hợp cập nhật theo key | Có timeouts, refresh hay single-flight toàn cụm |
| Visibility | Update cho key có quan hệ happens-before với retrieval quan sát update ấy | Object mutable được tự động bảo vệ khỏi việc sửa field |
| Iteration | Iterator *weakly consistent* hoạt động khi map thay đổi | Snapshot nguyên tử toàn bộ key và value |
| Quản lý vòng đời | Application có thể xóa entry qua API | TTL, expire-after-access, size cap, eviction policy |
| Phạm vi | Các thread dùng chung **cùng object map** trong JVM | Đồng bộ key/value giữa nhiều pod |

### 2.1. Thread-safe từng thao tác nhưng không thread-safe cả quy trình

~~~java
if (!cache.containsKey(key)) {
    cache.put(key, loadFromDatabase(key));
}
~~~

Thread A và B có thể cùng thấy `containsKey == false` rồi cả hai tải database. Mỗi `containsKey` và `put` đều hợp lệ nhưng **chuỗi hai thao tác không được bảo vệ nguyên tử**. Nếu B load version 12 và put trước, A load version 11 rồi put sau, cache thậm chí có thể lùi revision.

### 2.2. CHM không biết revision nghiệp vụ

Nếu DB đã commit sản phẩm revision 12, map vẫn chấp nhận:

~~~java
cache.put("P123", snapshotVersion11);
~~~

CHM không biết revision 11 là bản cũ, cũng không biết TTL hay sự kiện cập nhật. Nếu cần chỉ nhận snapshot mới hơn, ứng dụng phải cung cấp so sánh revision và **kiểm tra tại điểm publish** với atomicity thích hợp.

## 3. Visibility và Java Memory Model: an toàn publication nhưng không phải phép màu

CHM có cơ chế memory visibility được định nghĩa rõ. Một update mapping cho key có quan hệ **happens-before** với retrieval tương ứng quan sát giá trị mới. Với value immutable:

~~~java
record ProductSnapshot(
    String productId,
    long sourceRevision,
    long priceMinor,
    String currency
) {}

ConcurrentHashMap<String, ProductSnapshot> map =
    new ConcurrentHashMap<>();

// Writer thread:
map.put("tenant:42:product:P123",
    new ProductSnapshot("P123", 12, 450_000, "VND"));

// Reader thread:
ProductSnapshot current =
    map.get("tenant:42:product:P123");
~~~

Reader quan sát mapping đã được publish sẽ thấy trạng thái khởi tạo của `record` theo các quy tắc Java Memory Model tương ứng. Không cần tự gắn `volatile` vào mọi thao tác chỉ để thay thế cơ chế map đã có.

Nhưng phải phân biệt:

1. **Visibility** của value đã được publish.
2. **Atomicity** của phép thay mapping một key.
3. **Business correctness**: đó có phải version cần dùng, còn đúng quyền truy cập, còn trong freshness budget hay không?

CHM giúp (1) và một phần (2), không tự chứng minh (3).

### 3.1. Không có snapshot nguyên tử mọi key

~~~text
Thread A: put(K1, revision=10)
Thread B: put(K2, revision=20)
Thread C: iterate toàn bộ map
~~~

Iterator của CHM là **weakly consistent**: có thể phản ánh một số thay đổi đồng thời và bỏ qua một số khác; nó không được xem là ảnh chụp toàn map tại một thời điểm. Một vòng `forEach` không làm cho việc cập nhật hai key trở thành một transaction.

`size()` và `mappingCount()` khi có concurrent updates nên xem là số liệu vận hành/ước lượng, không phải invariant nghiệp vụ tuyệt đối tại một thời điểm.

### 3.2. CHM không chấp nhận null key/value

~~~java
map.put("P123", null); // NullPointerException
~~~

`get` trả `null` có nghĩa **không có mapping**, không diễn đạt “đã tìm nhưng sản phẩm không tồn tại”. Muốn negative caching cần một kiểu entry riêng như `Found`/`NotFound` hoặc sentinel, có TTL và business rules; không cache lỗi timeout dưới dạng NotFound.

## 4. Chọn đúng primitive atomic cho cùng một key

### 4.1. `get` + `put` không hợp nhất loader

~~~java
ProductSnapshot current = cache.get(key);
if (current == null) {
    cache.put(key, loadFromDatabase(key));
}
~~~

Hai thread cùng miss có thể đồng thời nạp DB, rồi mỗi bên put một giá trị.

### 4.2. `putIfAbsent` chỉ tránh ghi đè tại bước put

~~~java
ProductSnapshot loaded = loadFromDatabase(key);
ProductSnapshot existing = cache.putIfAbsent(key, loaded);
return existing != null ? existing : loaded;
~~~

Chỉ một value được chọn khi key trống, nhưng **hai loader đã chạy từ trước**. Không coi `putIfAbsent` là chống cache stampede cho bước đọc nguồn.

### 4.3. `computeIfAbsent` phối hợp phép tính cho key còn trống

~~~java
ProductSnapshot snapshot =
    cache.computeIfAbsent(key, this::loadFromDatabase);
~~~

Trong `ConcurrentHashMap`, phép tính mapping cho key còn trống là **atomic**. Mapping function được áp dụng nhiều nhất một lần cho một lần compute key ở trạng thái phù hợp theo contract; các update cạnh tranh có thể bị block khi computation đang chạy.

Điều này **không phải “chỉ load đúng một lần mãi mãi”**:

- Nếu mapping function trả `null`, không có entry được chèn.
- Nếu mapping function ném exception, không có mapping mới; lượt gọi sau có thể thử lại.
- Sau `remove` hoặc một invalidation, compute lần sau có thể load lại.
- Nếu có 10 JVM, mỗi CHM local đều có thể compute cùng logical key.
- Nếu nguồn thay đổi giữa hai lần đọc, CHM không tự so sánh revision mới/cũ.

### 4.4. `compute` và `merge` dành cho cập nhật nguyên tử

~~~java
ConcurrentHashMap<String, Long> counts = new ConcurrentHashMap<>();

counts.merge("P123", 1L, Long::sum);
counts.compute("P123", (k, old) -> old == null ? 1L : old + 1L);
~~~

Khác với phép đọc rồi put rời:

~~~java
long old = counts.getOrDefault("P123", 0L);
counts.put("P123", old + 1L); // Race: lost increment.
~~~

Ví dụ `merge` và `compute` là **hai cách riêng**, không phải hai câu bắt buộc chạy liên tiếp để đếm một lần. Với counters rất nóng dùng cho metrics, `LongAdder` có thể phù hợp hơn; nó cũng không tạo số tổng tuyệt đối khi updates đồng thời.

### 4.5. Conditional remove/replace chống xóa nhầm mapping mới

~~~java
ProductSnapshot observed = cache.get(key);
if (observed != null) {
    cache.remove(key, observed);
}

// Trong một luồng cập nhật khác:
cache.replace(key, expectedSnapshot, updatedSnapshot);
~~~

Điều kiện được đánh giá nguyên tử ở map, hữu ích khi một thread định xóa object đã quan sát trước đó mà thread khác vừa thay. Phép so sánh dựa vào semantics equality của value; nó không mặc nhiên hiểu revision nghiệp vụ.

## 5. `computeIfAbsent` và cái giá của loader chậm

~~~java
return cache.computeIfAbsent(
    key,
    k -> database.loadProduct(k) // Có thể timeout vài giây.
);
~~~

CHM phải phối hợp computation với những updates cạnh tranh trên key. Nếu database timeout 10 giây, nhiều request cùng miss key nóng có thể phải chờ và kéo dài p99.

**Một key chỉ có một computation đồng thời không đồng nghĩa có deadline hoặc khả năng phục hồi phù hợp.** Cần:

- Giới hạn timeout cho loader và tổng request deadline.
- Giới hạn số loader đồng thời trên các key khác nhau bằng bulkhead.
- Phân loại lỗi transient trước retry; dùng backoff + jitter, max attempts và retry budget.
- Không làm I/O vô hạn hoặc side effect không idempotent trong mapping function.
- Tránh mapping function tự thay đổi chính map hoặc gọi lồng lại key: có thể gặp recursion/update conflict, và Java có thể ném `IllegalStateException` cho một số recursive updates.

### 5.1. Một JVM không phải một cụm

~~~text
Pod A: ConcurrentHashMap_A.computeIfAbsent(K)
Pod B: ConcurrentHashMap_B.computeIfAbsent(K)
Pod C: ConcurrentHashMap_C.computeIfAbsent(K)
~~~

Ba map **độc lập** có thể cùng tải database. Muốn giảm duplicate load cấp cụm, dùng Redis L2 và coordination ở L2 miss, hoặc áp dụng giới hạn tải nguồn. Thao tác theo key trong CHM không phải distributed lock.

### 5.2. Key normalization cũng quyết định mức hợp nhất

`tenant:42:product:P123` và `tenant:042:product:P123` có thể là một entity nhưng thành hai key nếu không canonicalize; `tenant:42:locale:vi:product:P123` và phiên bản English có thể **phải** là hai key khi payload khác. Sai cache key làm tăng duplicate loads hoặc trộn dữ liệu giữa tenant/locale.

## 6. Value mutable: cấu trúc map an toàn không làm object bên trong an toàn

~~~java
class MutableProduct {
    String id;
    java.math.BigDecimal price;
    java.util.List<String> tags;
}

ConcurrentHashMap<String, MutableProduct> cache =
    new ConcurrentHashMap<>();

MutableProduct product = cache.get("P123");
product.price = new java.math.BigDecimal("450000");
product.tags.add("sale");
~~~

Hai thread có thể cùng giữ **tham chiếu tới một object**. Các cập nhật vào `price` và `tags` trong ví dụ **không đi qua `compute` hay `put`** nên CHM không bảo vệ chúng khỏi data race. Một reader có thể quan sát giá đã thay nhưng danh sách tag chưa đổi, hoặc sửa một collection không hỗ trợ concurrency khi thread khác đang duyệt.

### 6.1. Ưu tiên immutable snapshot

~~~java
import java.math.BigDecimal;
import java.util.List;

record ProductSnapshot(
    String productId,
    long revision,
    BigDecimal price,
    List<String> tags
) {
    ProductSnapshot {
        tags = List.copyOf(tags); // Sao chép defensive.
    }
}
~~~

Khi giá đổi, tạo snapshot mới và thay **mapping**, không sửa object đã đưa vào cache:

~~~java
cache.put("P123", new ProductSnapshot(
    "P123", 12, new BigDecimal("450000"), List.of("sale")
));
~~~

`List.copyOf` sao chép phần cấu trúc danh sách nhưng **không tự deep-copy từng phần tử mutable**. Với value có nested object, phải chọn mô hình bất biến sâu hơn hoặc thực hiện defensive copying phù hợp.

### 6.2. Không cache trực tiếp entity JPA còn gắn persistence context

Entity Hibernate/JPA có thể có lazy proxy, dirty tracking, collections mutable và vòng đời transaction. Một instance entity bị nhiều request đọc/sửa đồng thời dễ tạo trạng thái khó hiểu. Nên cache **DTO/snapshot tách khỏi session**, mang revision và metadata độ mới, không để reader thay đổi entity nguồn qua tham chiếu được cache.

### 6.3. Atomic map update không tự atomic nhiều field của mutable value

`cache.compute(key, (k, value) -> ...)` chỉ cung cấp ranh giới update mapping theo key cho các thread phối hợp qua map. Nếu một thread khác đã lấy reference tới `value` rồi tự mutate bên ngoài map, nó **không** tuân thủ cùng critical section; không được tuyên bố đã hết race.

## 7. Bảo đảm hoàn toàn vắng mặt: TTL, TTI, refresh và eviction

**TTL (*time to live*)** giới hạn thời gian dùng một snapshot theo một mốc. **TTI/expire-after-access** liên quan tới thời gian không truy cập. **Eviction** giải phóng chỗ khi cache đạt giới hạn. **Refresh** nạp giá trị mới sau một điều kiện. Đây là các chính sách khác nhau.

| Chính sách | Ví dụ | `ConcurrentHashMap` tự có? |
| --- | --- | --- |
| Expire after write | Sau 60 giây kể từ lần điền/thay entry, coi là hết hạn | **Không** |
| Expire after access | Không có truy cập trong 5 phút thì hết hạn | **Không** |
| Variable expiration | Từng key có `freshUntil` khác nhau | **Không** |
| Refresh after write | Đủ 30 giây thì lần đọc có thể khởi động refresh | **Không** |
| TTL grace / stale-while-revalidate | Cho phép stale thêm một khoảng, đồng thời nạp nền | **Không** |
| Physical cleanup | Xóa entry expired để giải phóng heap | **Không** |
| Size/weight-based eviction | Chỉ giữ hot set trong budget | **Không** |
| Admission policy | Quyết định có nhận key mới thay key nóng đang giữ không | **Không** |
| Cache metrics | Hit/miss, eviction/expiration, load duration | Không có bộ stats cache chuyên dụng tích hợp |

Một mapping được `put` có thể tồn tại cho tới khi ứng dụng chủ động xóa/thay, map bị garbage collected, hoặc JVM kết thúc. **Không có timer bí mật** khiến CHM tự xóa entry khi hết TTL.

### 7.1. Logical expiry khác physical removal

Giả sử code tự kiểm tra:

~~~text
if now >= entry.expiresAt:
    return cache miss
~~~

Đó chỉ là **logical expiration**: không trả entry khi hết hạn. Nếu key không bao giờ được đọc lại, một entry expired vẫn nằm trong map và chiếm heap mãi. Muốn giải phóng bộ nhớ phải có **physical cleanup**, policy eviction hoặc cấu trúc cache chuyên dụng.

### 7.2. TTL không chứng minh dữ liệu mới nhất

Nếu TTL 60 giây và database thay đổi sau 5 giây, map vẫn có thể phục vụ version cũ trong 55 giây còn lại. TTL chỉ giới hạn tuổi snapshot theo policy, không tự cung cấp **event invalidation**, source revision hoặc consistency của transaction.

### 7.3. Đừng nhầm eviction vì dung lượng với invalidation nghiệp vụ

- **Eviction**: entry rời cache vì ít có giá trị giữ hoặc do memory pressure, không có nghĩa database đã đổi.
- **Expiration**: entry không còn hợp lệ theo hạn thời gian.
- **Invalidation**: ứng dụng hoặc sự kiện nghiệp vụ chủ động làm mất hiệu lực bản sao.

CHM không phân biệt các lý do này. Nếu tự code `remove` trong nhiều chỗ, rất khó biết hit ratio giảm do nguyên nhân nào.

## 8. Không giới hạn dung lượng: local cache có thể làm JVM hết heap

Một map cache query với những chiều biến thể lớn dễ tăng số key:

~~~text
20.000 users
× 10 search queries/user
× 5 filter/sort combinations
= 1.000.000 logical keys
~~~

CHM giữ **strong references** tới key và value, cùng overhead của cấu trúc map. Nếu entry chứa object graph lớn, mức heap giữ lại có thể cao hơn nhiều so với kích thước JSON.

**Không có `maximumSize` thì không có chính sách chủ động loại key ít hữu ích**. Một cache vẫn đạt hit ratio tốt có thể đồng thời làm GC pause tăng, p99 xấu đi và cuối cùng OOMKilled.

### 8.1. Hậu quả vận hành

- Heap và old generation tăng, nhiều lần full/mixed GC hơn.
- Những object không còn được dùng vẫn nằm trong map và không thể GC.
- Container restart làm mất toàn bộ L1, request đổ về Redis/DB.
- Một tenant có nhiều query cardinality lớn chiếm hết cache của tenant khác.
- Dữ liệu có tính cá nhân hóa bị giữ lâu hơn mong muốn nếu không invalidation.

### 8.2. Ước lượng budget ban đầu

Giả sử heap dành cho local cache là `M` và retained size bình quân/entry là `W`:

\[
\text{entryBudget} \approx \left\lfloor \frac{M}{W}\right\rfloor
\]

Ví dụ **minh họa**: 128 MiB cho cache, 4 KiB retained/entry thì khoảng:

\[
\frac{128\times1024}{4}=32.768\text{ entries}
\]

Con số này **không phải cấu hình production**. Object header, key size, alignment, pointer graph, serializer và phân phối value size đều ảnh hưởng; cần đo heap thực tế. Với entry kích thước rất khác nhau, giới hạn **weight** thường có ý nghĩa hơn chỉ đếm số key.

### 8.3. `remove` không lập tức giải phóng hết memory

Sau `remove`, value chỉ đủ điều kiện GC nếu không có tham chiếu khác. Một request in-flight vẫn có thể giữ snapshot cũ. Ngược lại, một map giữ entry expired không còn request nào đọc sẽ tiếp tục tham chiếu nó tới khi có cleanup. Đây là lý do **logical TTL** cần được phối hợp với quản lý heap.

## 9. Tự cài TTL bằng CHM: làm được nhưng dễ bỏ sót điều kiện

Một mẫu tối thiểu là bọc mỗi value kèm thời điểm ghi:

~~~java
import java.time.Duration;
import java.util.Objects;
import java.util.Optional;
import java.util.concurrent.ConcurrentHashMap;

// Dùng object identity cho conditional remove; không override equals.
final class TimedEntry<T> {
    private final T value;
    private final long writtenAtNanos;

    TimedEntry(T value, long writtenAtNanos) {
        this.value = Objects.requireNonNull(value);
        this.writtenAtNanos = writtenAtNanos;
    }

    T value() { return value; }
    long writtenAtNanos() { return writtenAtNanos; }
}

final class SimpleLazyTtlCache<T> {
    private final ConcurrentHashMap<String, TimedEntry<T>> map =
        new ConcurrentHashMap<>();
    private final long ttlNanos;

    SimpleLazyTtlCache(Duration ttl) {
        if (ttl.isZero() || ttl.isNegative()
                || ttl.compareTo(Duration.ofDays(1)) > 0) {
            throw new IllegalArgumentException("TTL must be 0..1 day");
        }
        ttlNanos = ttl.toNanos();
    }

    void put(String key, T value) {
        map.put(key, new TimedEntry<>(value, System.nanoTime()));
    }

    Optional<T> getFresh(String key) {
        TimedEntry<T> observed = map.get(key);
        if (observed == null) return Optional.empty();

        long elapsed = System.nanoTime() - observed.writtenAtNanos();
        if (elapsed < ttlNanos) {
            return Optional.of(observed.value());
        }

        // Chỉ xóa mapping vừa quan sát, tránh xóa một value mới.
        map.remove(key, observed);
        return Optional.empty();
    }
}
~~~

Giả định `T` không phải null, TTL được giới hạn nhỏ hơn rất nhiều chu kỳ wrap của `nanoTime`, value được publish bất biến và mọi reader chỉ đi qua `getFresh`. Đây là **mẫu minh họa lazy TTL**, không phải cache production.

### 9.1. Vì sao dùng `System.nanoTime()`?

`System.nanoTime()` dùng để đo **thời gian đã trôi** trong cùng process, không phải wall clock. Nếu dùng `System.currentTimeMillis()` cho timeout và đồng hồ máy bị điều chỉnh vì NTP/administrator, hạn tương đối có thể kéo dài hoặc rút ngắn bất ngờ. Với deadline nghiệp vụ xuyên service/pod, cần một mốc tuyệt đối đáng tin như `freshUntil` với chính sách clock skew riêng.

### 9.2. Điều conditional remove bảo vệ

~~~text
Thread A: get K -> thấy entry v10 đã expired.
Thread B: put K -> thay bằng v11.
Thread A: remove(K, observedV10) -> không xóa v11.
~~~

Nếu dùng `map.remove(key)` vô điều kiện, A có thể xóa nhầm snapshot v11 vừa được B ghi. `remove(key, observed)` tránh race này ở phạm vi mapping được quan sát.

Trong ví dụ trên `TimedEntry` cố ý dùng **object identity** thay vì `record` có value-based `equals`. Nếu hai entry khác nhau tình cờ có các field bằng nhau (ví dụ timestamp cùng độ phân giải và value giống), phép conditional remove dựa trên `equals` có thể không phân biệt được mapping mới với mapping cũ. Một per-entry identity/token giúp tránh kiểu **ABA** đó, nhưng vẫn không tạo source revision guard.

### 9.3. Những lỗ hổng còn lại

- **Không cleanup chủ động**: key expired không được đọc lại sẽ ở trong map.
- **Không size cap**: một triệu key hợp lệ cũng có thể vượt heap.
- **Không load coalescing**: nhiều request miss gọi nguồn cùng lúc nếu caller tự làm.
- **Không refresh**: mỗi miss phải nạp lại hoặc caller thiết kế riêng.
- **Không per-key TTL**: ví dụ dùng một `ttlNanos` cho toàn bộ map.
- **Không event invalidation**: DB thay đổi trước TTL vẫn phục vụ snapshot cũ.
- **Không atomic freshness check với update DB**: giá trị có thể stale giữa lúc `getFresh` kiểm tra và lúc response gửi.
- **Không metrics hit/miss, eviction, load latency** nếu ứng dụng chưa bổ sung.
- **Không phân biệt expire với miss do key chưa có** trong return value.
- **Không tránh stale publish** khi loader cũ đến muộn sau invalidation.

**Đừng dùng mẫu lazy TTL này làm lý do xây lại cả Caffeine.** Mỗi yêu cầu mới như refresh, async load, key weight, stats, cache stampede hay per-entry expiry sẽ nhanh chóng làm code tự viết phức tạp hơn một thư viện đã được kiểm chứng.

## 10. Các race thường gặp trong cache DIY

### 10.1. Thread A thấy expired, thread B đã refresh

~~~mermaid
sequenceDiagram
    participant A as Reader A
    participant M as ConcurrentHashMap
    participant B as Loader B
    A->>M: GET K -> expired v10
    B->>M: PUT K = v11
    A->>M: remove(K, observed v10)
    M-->>A: false, mapping đã đổi
    Note over M: v11 còn nguyên
~~~

Conditional remove chặn được lỗi **xóa nhầm mapping mới**, nhưng A vẫn phải xử lý cache miss và deadline phù hợp.

### 10.2. Read–invalidate–put: loader cũ điền bản đã bị xóa

~~~mermaid
sequenceDiagram
    participant R as Reader
    participant D as Database
    participant W as Writer
    participant M as Local map
    R->>M: GET K -> miss
    R->>D: Load P123
    D-->>R: snapshot revision 10
    W->>D: COMMIT revision 11
    W->>M: REMOVE K sau commit
    R->>M: PUT snapshot revision 10
    Note over M: Cache lại chứa bản cũ sau invalidation
~~~

CHM không biết `COMMIT` và cũng không ghi nhận “phiên bản tối thiểu phải ≥11” khi key bị xóa. `computeIfAbsent` giúp phối hợp loader **trong một map**, nhưng không tự chặn race với DB commit hay sự kiện đến từ hệ khác.

### 10.3. Hai loader cùng publish, bản cũ đến muộn

~~~text
Loader A đọc revision 10, bị pause.
Loader B đọc revision 11, put v11.
Loader A tỉnh lại, put v10 vô điều kiện.
Cache cuối = v10, dù DB cuối = v11.
~~~

Một cập nhật theo revision trong CHM:

~~~java
void applyIfNewer(
    ConcurrentHashMap<String, ProductSnapshot> cache,
    String key, ProductSnapshot incoming
) {
    cache.compute(key, (k, current) -> {
        if (current == null) return incoming;
        return incoming.revision() > current.revision()
            ? incoming
            : current;
    });
}
~~~

Quy tắc này chặn version thấp hơn **khi entry mới hơn còn tồn tại**, nhưng nếu entry đã expire/remove, `current == null` và version cũ có thể được chấp nhận. Muốn bảo vệ xuyên invalidation cần **watermark/epoch** không biến mất cùng cached value, versioned key, hoặc xác minh nguồn khi nghiệp vụ yêu cầu. Thao tác ở CHM cũng không phối hợp được các JVM khác.

## 11. Caffeine: concurrent map cộng với lifecycle và memory policy

Khi cần local cache trong JVM, **Caffeine** cung cấp các cơ chế chuyên dụng trên nền cấu trúc concurrent cache: capacity management, expiration, loading, refresh và stats (tùy cách cấu hình).

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<String, ProductSnapshot> local = Caffeine.newBuilder()
    .maximumSize(20_000)
    .expireAfterWrite(Duration.ofSeconds(30))
    .recordStats()
    .build();

ProductSnapshot hit = local.getIfPresent("tenant:42:product:P123");
~~~

Ở đây:

- `maximumSize(20_000)` là **giới hạn số entry theo chính sách cache**, thay vì giữ mọi key mãi; actual maintenance/admission có thể bất đồng bộ theo thiết kế.
- `expireAfterWrite(30s)` giới hạn vòng đời theo thời gian tạo/thay entry.
- `recordStats()` cho phép lấy các metrics như hit/miss, eviction/load liên quan khi phù hợp.
- `getIfPresent` không tự nạp source khi miss; caller phải định nghĩa fallback/loader.

### 11.1. So sánh ba chính sách Caffeine thường dùng

| Chính sách | Mục tiêu | Hậu quả cần hiểu |
| --- | --- | --- |
| `expireAfterWrite(30s)` | Entry hết hạn theo lần ghi/thay | Đọc nhiều không tự kéo dài thời gian giữ snapshot |
| `expireAfterAccess(5m)` | Entry hết hạn sau một khoảng không được dùng | Hot key có thể sống rất lâu dù nguồn thay đổi; không thích hợp làm hard freshness bound duy nhất |
| `refreshAfterWrite(30s)` | Sau thời gian quy định, một lượt đọc đủ điều kiện có thể kích hoạt refresh | Không tự định kỳ refresh mọi key, có thể phục vụ value cũ trong lúc refresh; không tương đương expiration |

**Caffeine không tự hiểu thay đổi trong database**. TTL/expiration vẫn không đủ nếu nghiệp vụ yêu cầu invalidation ngay sau commit. Tương tự, `expireAfterAccess` giữ hot value trong cache lâu có thể gây stale nếu không có event/revision validation.

### 11.2. Hết hạn logic và dọn bộ nhớ

Một entry Caffeine đã hết hạn sẽ không được trả như một hit hợp lệ theo chính sách expiration. Việc loại bỏ vật lý và listener có thể được xử lý qua hoạt động truy cập/ghi/maintenance; không nên giả định có một thread ngay lập tức xóa chính xác tại thời điểm deadline nếu chưa cấu hình và kiểm tra scheduler. Đây là khác biệt giữa **semantics kết quả đọc** và **thời điểm giải phóng heap**.

### 11.3. Loader đồng thời

~~~java
import com.github.benmanes.caffeine.cache.LoadingCache;

LoadingCache<String, ProductSnapshot> loading =
    Caffeine.newBuilder()
        .maximumSize(20_000)
        .expireAfterWrite(Duration.ofSeconds(30))
        .build(key -> repository.loadSnapshot(key));

ProductSnapshot value = loading.get("tenant:42:product:P123");
~~~

`LoadingCache.get` dùng cơ chế phối hợp load cho key tương ứng **trong một instance**. Khi miss hàng loạt, các request cùng key có thể tránh gọi nguồn trùng. Nhưng I/O có thể chậm, thất bại hoặc bị invalidation chen vào; cần timeout, budgets và correctness policies ở tầng service.

Nếu cần giới hạn heap theo kích thước value, có thể xem `maximumWeight` cùng `weigher`, nhưng phải ước lượng retained footprint và kiểm thử thực tế; weight không tự được suy ra từ byte thực của object graph.

## 12. Spring Cache: `@Cacheable` không tự bổ sung TTL cho `ConcurrentMapCache`

Spring Cache là **abstraction**: annotation và `CacheManager` quyết định điểm đọc/ghi, còn provider quyết định lưu trữ, expiration, eviction và phân tán.

~~~java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
class ProductQueryService {
    private final ProductRepository repository;

    ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productDetails",
        key = "'v4:tenant:' + #p0 + ':product:' + #p1"
    )
    public ProductSnapshot find(String tenantId, String productId) {
        return repository.loadSnapshot(tenantId, productId);
    }
}
~~~

Đoạn code chỉ mô tả nơi Spring thực hiện cache lookup/put qua interceptor, giả định cache được bật và cấu hình. Nó **không chứa TTL**. Nếu provider phía dưới là `ConcurrentMapCache`, entry có thể tiếp tục tồn tại cho tới khi code evict, clear hoặc instance kết thúc.

### 12.1. `ConcurrentMapCacheManager` thường dùng cho môi trường đơn giản

~~~java
import org.springframework.cache.CacheManager;
import org.springframework.cache.concurrent.ConcurrentMapCacheManager;
import org.springframework.context.annotation.Bean;

@Bean
CacheManager simpleCacheManager() {
    return new ConcurrentMapCacheManager("productDetails");
}
~~~

Manager tạo cache trên cấu trúc concurrent map trong process; **không được suy ra** cache `productDetails` sẽ expire sau 30 giây chỉ vì một annotation `@Cacheable` đang sử dụng nó.

Một khác biệt quan trọng: chính `ConcurrentHashMap` cấm null value, còn Spring `ConcurrentMapCache` có thể hỗ trợ **caching kết quả null bằng marker bên trong** khi cấu hình cho phép. Vì vậy không lấy behavior một provider rồi suy ra y hệt native map.

### 12.2. Dùng `CaffeineCacheManager` khi cần TTL và size cap

~~~java
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ProductCacheConfiguration {
    @Bean
    CaffeineCacheManager caffeineCacheManager() {
        CaffeineCacheManager manager =
            new CaffeineCacheManager("productDetails");
        manager.setCaffeine(
            Caffeine.newBuilder()
                .maximumSize(20_000)
                .expireAfterWrite(Duration.ofSeconds(30))
                .recordStats()
        );
        return manager;
    }
}
~~~

Khi ứng dụng thực sự dùng bean `CaffeineCacheManager` trên, cache name `productDetails` sẽ được quản lý theo chính sách đã khai báo. Trong ứng dụng có **nhiều CacheManager**, cần chọn đúng bean bằng cấu hình hoặc qualifier; không mặc nhiên mọi `@Cacheable` đều dùng Caffeine chỉ vì dependency đã có trên classpath.

### 12.3. Ý nghĩa của `@Cacheable(sync = true)`

~~~java
@Cacheable(
    cacheNames = "productDetails",
    key = "'v4:tenant:' + #p0 + ':product:' + #p1",
    sync = true
)
public ProductSnapshot find(String tenantId, String productId) {
    return repository.loadSnapshot(tenantId, productId);
}
~~~

`sync=true` yêu cầu cache implementation phối hợp tải cùng key khi hỗ trợ. Nó **không có nghĩa Spring sẽ tạo một distributed lock trên mọi pod**, hay sẽ tự chọn TTL. Phải kiểm tra behavior của provider và framework version thực tế.

Trong Spring proxy mode, gọi method cache từ **chính bean đó** qua self-invocation thường không đi qua cache interceptor. Khi đó ứng dụng có thể load source mỗi lần dù có annotation. Nên kiểm tra integration test/trace thay vì chỉ nhìn code.

### 12.4. `@CacheEvict` có tự chạy sau commit không?

~~~java
@CacheEvict(cacheNames = "productDetails",
    key = "'v4:tenant:' + #p0 + ':product:' + #p1")
public void invalidate(String tenantId, String productId) {
    // Đường vô hiệu hóa ở application layer.
}
~~~

`@CacheEvict` thể hiện hành động evict theo interceptor/CacheManager; nó không tự chứng minh **thời điểm so với commit của DB transaction** và không phát invalidation tới Caffeine ở JVM khác. Nếu database rollback, hoặc callback after-commit bị mất khi process crash, quy trình cache có thể sai hoặc trễ.

Với dữ liệu cần event đáng tin cậy, kết hợp transaction/outbox với consumer và thiết kế broadcast/version validation; đây là trách nhiệm kiến trúc nằm **ngoài CHM và annotation**.

## 13. Một JVM, nhiều JVM và cache nhiều tầng: phạm vi bảo đảm thay đổi

`ConcurrentHashMap` và một Caffeine instance đều là **L1 local cache**. Nếu cụm có tám pod, có tám bộ nhớ độc lập:

~~~mermaid
flowchart TD
    U["Client"] --> L["Load balancer"]
    L --> A["Pod A: Caffeine / ConcurrentHashMap A"]
    L --> B["Pod B: Caffeine / ConcurrentHashMap B"]
    L --> C["Pod C: Caffeine / ConcurrentHashMap C"]
    A --> R["Redis L2 dùng chung"]
    B --> R
    C --> R
    R --> DB["Database nguồn chân lý"]
~~~

### 13.1. Local hit không kiểm tra Redis

Nếu Pod A có revision 10 ở L1, Redis đã cập nhật revision 11 nhưng Pod A vẫn hit L1, request đi qua A có thể nhận bản cũ **không hề gọi Redis**.

~~~text
Database:  revision 11
Redis L2:  revision 11
Pod A L1:  revision 10
Pod B L1:  revision 11
~~~

Thêm concurrent map trên pod A không làm thay đổi tình huống này. Cần **L1 invalidation** theo event, revision/epoch validation, TTL L1 trong freshness budget, hoặc bypass local cache tại điểm quyết định.

### 13.2. Event broadcast khác consumer group chia việc

Nếu dùng Redis Pub/Sub để báo invalidation, các pod đang subscribe có thể nhận event; pod offline có thể bỏ lỡ vì Pub/Sub không giữ message để replay. Nếu dùng Redis Streams và **một consumer group chung cho nhiều pod**, event thường được giao cho một thành viên phụ trách, **không** broadcast tới mọi L1.

Muốn mỗi pod xóa Caffeine của nó, phải thiết kế topology fanout, revalidation/replay sau reconnect hoặc TTL/version fallback phù hợp. Không có thư viện map trong JVM nào tự giải quyết message delivery.

### 13.3. Caffeine L1 và Redis L2 có TTL khác nhau

Giả sử:

~~~text
10:00:00 Redis L2 nạp snapshot v10, TTL 120s
10:01:59 Pod A L1 miss, lấy snapshot v10 từ Redis
10:02:00 Redis entry hết hạn
10:02:14 Pod A L1 với TTL 15s riêng mới hết hạn
~~~

Nếu freshness budget tổng từ lúc snapshot nguồn được nạp chỉ **120 giây**, việc L1 tự cấp TTL 15 giây từ 10:01:59 có thể vượt budget. Không được chỉ nhìn `L1 TTL=15s` rồi kết luận độ mới tối đa 15 giây.

### 13.4. Mang metadata nguồn xuyên tầng

~~~json
{
  "tenantId": "42",
  "productId": "P123",
  "sourceRevision": 47,
  "sourceReadAt": "2026-12-05T02:00:00Z",
  "freshUntil": "2026-12-05T02:02:00Z",
  "payload": {
    "displayPriceMinor": 450000,
    "currency": "VND"
  }
}
~~~

Khi đưa từ Redis sang Caffeine:

~~~text
remaining = freshUntil - trustedNow
effectiveL1Ttl = min(configuredL1Ttl, remaining)
if remaining <= 0:
    do not treat snapshot as fresh
~~~

`freshUntil` phải phản ánh mốc hợp lệ của snapshot nguồn, không được reset mỗi lần qua một cache layer; cần tính clock skew/replica lag nếu dùng thời gian xuyên máy. **Revision còn cần được kiểm tra**: một snapshot trong hạn thời gian vẫn có thể stale sau DB commit mới.

## 14. Invalidation, consistency và race không được giải quyết bởi CHM

Một ứng dụng có thể dùng `map.remove(key)` khi database cập nhật. Nhưng phải phân biệt:

1. **DB commit:** thay đổi đã trở thành nguồn chân lý.
2. **Invalidate cache:** xóa/đổi bản sao để các request sau nạp dữ liệu đúng.
3. **In-flight loader:** request đã đọc snapshot cũ nhưng chưa đưa vào cache.
4. **Inter-process fanout:** mỗi instance khác có thể có bản local khác.

### 14.1. Invalidation sau commit là cần thiết nhưng chưa đủ

Nếu evict **trước khi DB commit**, một request cache miss có thể đọc phiên bản cũ rồi put lại; transaction còn có thể rollback. Nếu evict **sau commit**, đúng thứ tự nghiệp vụ hơn nhưng có khoảng hở khi process chết sau commit trước khi phát event.

**Transactional outbox** ghi cập nhật DB và bản ghi event trong **cùng transaction trước commit**, giúp relay/CDC phát event bền sau commit. Nhưng outbox không tự ngăn event đến trễ, consumer xử lý lặp hoặc in-flight loader ghi bản cũ sau eviction.

### 14.2. Local revision check cần atomic publish phù hợp

Nếu map còn entry revision 12, một `compute` so sánh revision có thể chặn revision 11. Nhưng nếu revision 12 đã bị `remove` thì `current == null`; một loader revision 11 có thể được coi là hợp lệ.

Để bảo vệ đúng với event đã nhận, dùng **watermark/epoch** tách khỏi cached value và serialize:

~~~text
on event Invalidated(K, minRevision=12):
    atomic relative to local publish(K):
        localEpoch[K]++
        minRevision[K] = max(minRevision[K],12)
        remove cache[K]

on loader finish snapshot(K,revision=11):
    atomic relative to event handler:
        if epoch changed during load or revision < minRevision[K]:
            reject snapshot / retry bounded
        else:
            publish snapshot
~~~

Nếu chỉ check epoch rồi ở network call hoặc map put khác **không thuộc cùng critical section**, event có thể chen giữa. Cần một per-key gate/lock/atomic state phù hợp và giới hạn lifecycle của metadata; một map watermark không giới hạn cũng có thể gây memory leak.

**Local epoch chỉ ngăn race với event instance đã thấy.** Nếu pod offline chưa nhận event, nó không thể biết revision mới. Với yêu cầu consistency cứng, đọc/kiểm tra source hoặc revision metadata có bảo đảm phù hợp tại điểm quyết định.

### 14.3. Không dùng cache để chứng minh invariant giao dịch

Giá hiển thị có thể cho phép stale vài giây theo contract. Nhưng với giá chốt đơn, tồn kho hay quyền bị thu hồi, chỉ `get` từ CHM/Caffeine và TTL không bảo đảm quyết định đúng. Dùng DB transaction, version, atomic conditional update, idempotency hoặc giao thức nhất quán phù hợp ở điểm quyết định.

## 15. Quan sát: CHM không tự cung cấp bộ thống kê cache

Với CHM thô, bạn tự phải đo các nhánh:

~~~text
getIfPresent(K):
    value exists AND fresh?    -> cache hit
    key absent?                 -> cache miss
    key exists but expired?     -> expiration
    value revision too old?     -> stale rejection
    loader called?              -> source load attempt
    source timeout?             -> load failure
    memory limit crossed?       -> ??? CHM không có eviction policy
~~~

Đừng gọi `map.size()` là hit ratio; số key không cho biết bao nhiêu request tránh được truy vấn nguồn.

### 15.1. Metrics cần thiết

| Nhóm | Metric đề xuất | Câu hỏi |
| --- | --- | --- |
| Access | L1 requests, hit, miss, hit ratio | Bao nhiêu lượt đọc được phục vụ từ JVM? |
| Loading | Loader calls, load success/failure, load p95/p99 | Caffeine/CHM có thật giảm DB QPS không? |
| Capacity | Estimated size/weight, JVM heap, GC pause, OOM restart | Cache có nằm trong memory budget không? |
| Expiration | Expired/miss count, time since source read | Entry có hết hạn theo policy không? |
| Eviction | Eviction count/reason, admission behavior | Có đẩy hot keys ra vì thiếu chỗ không? |
| Correctness | Served revision, source revision mismatch, stale fill rejected | Hit nhanh có đang trả dữ liệu cũ? |
| Distribution | L1 per-pod hit/miss, invalidation lag, Redis L2 QPS | Một pod có bị stale lâu hơn pod khác không? |
| Source | DB QPS, connection pool, CPU, latency p95/p99 | Cache có giảm tải thật trong peak không? |
| Resilience | Retry attempts, circuit open, bulkhead rejects, stampede | Lỗi nguồn có bị khuếch đại không? |

Caffeine có `recordStats()` giúp lấy một số thống kê sẵn có; ứng dụng vẫn cần metrics độ mới, revision và tải database. Không đưa mọi product ID/user ID/key vào metric label; cardinality lớn làm hệ quan sát tốn bộ nhớ và có rủi ro tiết lộ dữ liệu.

### 15.2. Cần baseline trước khi tối ưu

Một local cache có thể giúp latency p50 rất tốt nhưng không cải thiện p99 nếu các cold misses đồng thời tạo stampede. Đo với **cùng phân phối key**, tỷ lệ read/write, TTL, pod count và tải nguồn khi so sánh CHM tự viết với Caffeine.

**Kết luận vận hành cần dựa trên** hit ratio, p95/p99, source QPS, heap/GC, expiration behavior và stale reads; không chỉ dựa vào benchmark `map.get()` nanosecond.

## 16. Kiểm thử: concurrency đúng chưa có nghĩa expiration đúng

### 16.1. Test A — `computeIfAbsent` hợp nhất một load trong một JVM

Ví dụ JUnit 5 sau cố tình cho 20 thread cùng bắt đầu đọc một key trống:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class ConcurrentMapLoadingTest {
    @Test
    void oneMappingFunctionForOneConcurrentMiss()
            throws Exception {
        ConcurrentHashMap<String, String> map =
            new ConcurrentHashMap<>();
        AtomicInteger loaderCalls = new AtomicInteger();
        CountDownLatch start = new CountDownLatch(1);
        ExecutorService pool = Executors.newFixedThreadPool(20);

        try {
            List<Future<String>> futures = new ArrayList<>();
            for (int i = 0; i < 20; i++) {
                futures.add(pool.submit(() -> {
                    start.await();
                    return map.computeIfAbsent("P123", key -> {
                        loaderCalls.incrementAndGet();
                        return "snapshot-v12";
                    });
                }));
            }
            start.countDown();
            for (Future<String> future : futures) {
                assertEquals("snapshot-v12", future.get());
            }
            assertEquals(1, loaderCalls.get());
        } finally {
            start.countDown();
            pool.shutdownNow();
        }
    }
}
~~~

Test chứng minh behavior trong điều kiện mapping function thành công, trả value không null và key không bị remove. **Nó không chứng minh mỗi pod chỉ chạy một loader**: tạo thêm JVM/process khác thì số loader thật có thể nhiều hơn.

### 16.2. Test B — hai thao tác riêng rẽ có thể cùng load

~~~text
Given: map chưa có key K.
1. Thread A gọi get(K) -> null, dừng trước load.
2. Thread B gọi get(K) -> null, dừng trước load.
3. Cho cả hai thực hiện loadFromDatabase(K).
4. A và B đều put(K, snapshot).
5. Assert sourceLoaderCalls = 2.
~~~

Thử tiếp với `putIfAbsent`: **mapping chiến thắng có thể chỉ một**, nhưng cả hai loader đã chạy. Dùng latch/barrier để ép thứ tự; không dựa vào `Thread.sleep` và hy vọng race xuất hiện.

### 16.3. Test C — Caffeine expiration bằng ticker giả

Không cần chờ 30 giây thật để test:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;
import org.junit.jupiter.api.Test;

class CaffeineExpiryTest {
    @Test
    void entryExpiresAfterThirtySecondsOfTickerTime() {
        AtomicLong fakeNanos = new AtomicLong(0);
        Cache<String, String> cache = Caffeine.newBuilder()
            .ticker(fakeNanos::get)
            .expireAfterWrite(30, TimeUnit.SECONDS)
            .build();

        cache.put("P123", "v12");
        assertEquals("v12", cache.getIfPresent("P123"));

        fakeNanos.addAndGet(TimeUnit.SECONDS.toNanos(31));
        assertNull(cache.getIfPresent("P123"));
    }
}
~~~

Mục đích là kiểm tra **semantics của một entry được đọc** sau deadline. Việc key đã được dọn khỏi cấu trúc nội bộ đúng thời điểm hay chưa là chuyện maintenance khác; không viết test đòi kiểm tra immediate physical removal nếu provider không hứa.

### 16.4. Test D — tự cài lazy TTL phải kiểm cả heap

~~~text
1. Put 100.000 keys với timestamp trước hạn TTL.
2. Cho thời gian giả vượt hạn.
3. Không đọc lại các key đã hết hạn.
4. Kiểm tra map.size() sau khi không có cleanup.
5. Các entry vẫn có thể tồn tại và giữ heap.
6. Thêm cơ chế cleanup hoặc dùng Caffeine với capacity/expiration.
~~~

**Kết quả kỳ vọng:** việc `getFresh` không trả expired value chỉ chứng minh **logical TTL**. Không có lời hứa rằng key không còn trong bộ nhớ nếu chưa từng được truy cập lại.

### 16.5. Test E — conditional remove không được xóa bản mới

~~~text
1. Thread A đọc TimedEntry v10 đã hết hạn.
2. Giữ A trước khi gọi remove(K, observedV10).
3. Thread B put TimedEntry v11.
4. Thả A: remove(K, observedV10) phải thất bại.
5. Assert map vẫn chứa v11.
~~~

Với value có custom `equals`, cần test thêm trường hợp hai mapping khác nhau nhưng equality giống nhau. Mẫu `TimedEntry` dùng identity equality nhằm phân biệt chính xác instance đã quan sát.

### 16.6. Test F — stale loader sau invalidation

~~~mermaid
sequenceDiagram
    participant A as Loader A
    participant D as Database
    participant W as Writer
    participant L as CHM/Caffeine L1
    A->>D: Read revision 10
    D-->>A: Snapshot v10
    Note over A: Giữ trước cache put
    W->>D: COMMIT revision 11
    W->>L: Invalidate K
    A->>L: Put snapshot v10
    Note over L: Nếu thiếu epoch/version check, v10 có thể quay lại
~~~

Test cần xác định policy: nếu yêu cầu **không regression sau event đã quan sát**, lệnh publish của A phải bị chặn bởi epoch/revision guard; nếu sản phẩm được phép stale trong khoảng rõ, kiểm tra deadline và metric stale age. Không đánh giá correctness bằng `loaderCalls=1`.

### 16.7. Test G — nhiều pod và L1 invalidation

~~~text
Given: 3 Spring Boot pods, mỗi pod có Caffeine L1 revision 10.
When: writer commit revision 11, invalidates Redis L2 và phát event.
Then: từng pod phải ngừng phục vụ revision 10 theo policy được chọn.

Inject faults:
  Pod C offline khi Pub/Sub phát event.
  Redis L2 bị timeout.
  Loader A đang giữ v10 và put sau invalidation.
  Một pod restart với Caffeine lạnh.

Assert:
  Có replay/revalidate/TTL fallback thích hợp.
  Không fallback vô hạn xuống DB.
  Source revisions và response age nằm trong hợp đồng.
~~~

Để xác minh các trường hợp này cần integration test trên provider thật hoặc môi trường mô phỏng đúng semantics. Mock `ConcurrentMapCache` không đủ kiểm tra Redis reconnect, outbox delivery hoặc Caffeine maintenance.

## 17. Chọn CHM, Caffeine hay Redis theo yêu cầu thật

### 17.1. Bảng quyết định

| Nhu cầu | `ConcurrentHashMap` | Caffeine L1 | Redis L2 |
| --- | --- | --- | --- |
| Bảng lookup nhỏ, immutable, vòng đời gắn JVM | **Phù hợp** | Có thể dùng nhưng thêm dependency | Thường không cần |
| Concurrent get/put và atomic per-key update | Có | Có API tương ứng với chính sách cache | Có lệnh/script nguyên tử trong phạm vi Redis |
| TTL sau write/access | **Phải tự làm** | Có hỗ trợ | Có TTL/expiration server-side |
| Giới hạn số entry/weight và eviction | **Phải tự làm** | Có hỗ trợ | Có maxmemory/eviction policy cấp Redis |
| Auto loading/single-flight cùng key | `computeIfAbsent` trong một map, cần thận trọng loader | LoadingCache/Cache.get theo key trong instance | Cần coordination/adapter phù hợp |
| Cache stats | Tự instrument | Có cache stats khi bật | Có Redis stats + ứng dụng đo hit/miss |
| Dùng chung nhiều JVM | **Không** | Không tự động | **Có**, qua network |
| Invalidation toàn cụm | **Không** | Không tự động | Cần domain event/fanout tới L1 |
| Bảo đảm DB transaction correctness | **Không** | Không | Không; DB/source vẫn quyết định |
| Dùng khi Redis tạm lỗi | Local entry còn hợp lệ có thể vẫn dùng | Local entry còn hợp lệ có thể vẫn dùng | Có thể unavailable trong failover |

**Quy tắc thực dụng:** CHM hợp lý cho **map dữ liệu nhỏ, có vòng đời rõ và được quản lý bằng code** (ví dụ registry immutable/lookup trong process), không phải lựa chọn mặc định cho **cache dữ liệu nguồn có TTL, capacity, load và invalidation**. Với cache L1 thực tế, Caffeine thường giảm đáng kể phần tự triển khai và kiểm thử.

### 17.2. Một thiết kế thực tiễn trong DATA_CACHING

~~~text
API Request
    |
    v
Caffeine L1 [maxSize, expireAfterWrite, stats]
    | miss
    v
Redis L2 [key namespace, TTL, memory policy]
    | miss
    v
Source loader [single-flight/coordination, timeout, retry budget]
    |
    v
Database [transaction, revision, source of truth]

DB change -> outbox/event -> Redis invalidation
                          -> L1 broadcast/revision validation
~~~

Ở đây mỗi tầng có một trách nhiệm:

- **Caffeine:** giảm round trip và tải Redis; quản lý local heap.
- **Redis:** chia sẻ hot set giữa các pod, quản lý TTL/memory ở tầng chung.
- **Source loader:** giảm nạp trùng, bảo vệ DB khỏi cache stampede.
- **DB/transaction:** bảo vệ tính đúng đắn nghiệp vụ.
- **Invalidation/revision:** rút ngắn stale window và chống publish bản cũ.

Nếu hệ chỉ có một instance và dữ liệu nhỏ, không nhất thiết phải dựng cả L2 Redis; đo latency/load trước khi tăng độ phức tạp.

### 17.3. Checklist khi thay CHM DIY bằng Caffeine

1. Thống kê tất cả những đường `get/put/remove/compute` và mapping key đang dùng; tránh đổi semantics âm thầm.
2. Xác định **source of truth**, TTL/freshness budget và event invalidation.
3. Chọn `expireAfterWrite` hay `expireAfterAccess` theo nghiệp vụ, không chỉ theo hit ratio.
4. Đặt `maximumSize` hoặc `maximumWeight` theo heap budget đo được.
5. Chọn immutable value và metadata revision/freshUntil đủ để xác minh stale.
6. Kiểm tra loader behavior dưới lỗi, timeout, cancellation và cache stampede.
7. Nếu Spring Cache quản lý provider, định nghĩa đúng CacheManager và cache name; kiểm tra annotation thực sự được intercept.
8. Chạy test concurrency + expiry + capacity + recovery; xem metrics L1/DB QPS/p99 trước và sau.

Không chuyển từ CHM sang Caffeine chỉ bằng cách thay constructor rồi giả định **đã có distributed consistency**. Đó là một bài toán khác, phụ thuộc event, revision và nhiều JVM.

## 18. Bài thực hành: biến một ConcurrentHashMap thành cache có vòng đời rõ ràng

### Bối cảnh

Một API catalog có **8 pod Spring Boot**, mỗi pod dùng CHM để cache chi tiết sản phẩm. Key gồm tenant ID và product ID. Người dùng phàn nàn có lúc thấy giá cũ sau khi cập nhật; đồng thời một pod restart vì heap tăng quá cao.

Code hiện tại:

~~~java
class ExistingProductCache {
    private final ConcurrentHashMap<String, ProductSnapshot> map =
        new ConcurrentHashMap<>();

    ProductSnapshot find(String tenantId, String productId) {
        String key = tenantId + ":" + productId;
        ProductSnapshot cached = map.get(key);
        if (cached != null) return cached;

        ProductSnapshot loaded =
            repository.loadSnapshot(tenantId, productId);
        map.put(key, loaded);
        return loaded;
    }
}
~~~

Giả định có 200.000 key từng được truy cập trên mỗi instance, mỗi entry trung bình khoảng 3 KiB retained size, hệ có Redis L2 và DB là nguồn chân lý. Giá **hiển thị** được phép stale có giới hạn; giá **chốt đơn** phải xác minh tại nguồn transaction. Hãy giải theo các nhiệm vụ sau.

### Nhiệm vụ 1 — phân tích lỗi

Xác định ít nhất sáu vấn đề:

1. `get` rồi `put` không hợp nhất hai loader cùng key.
2. CHM không có TTL: entry có thể giữ snapshot lâu không giới hạn.
3. Không có max size/weight: local heap tăng theo key cardinality.
4. Không có invalidation từ database hoặc Redis tới mỗi JVM.
5. Loader cũ có thể put sau một invalidation.
6. Không có metrics hit/miss, load latency, eviction và source revision.

Tính retained footprint sơ bộ: `200.000 × 3 KiB ≈ 586 MiB` chỉ cho data entries theo giả định; con số thật còn overhead và phân phối size. Đó là một **ước tính**, cần heap profiling để kết luận.

### Nhiệm vụ 2 — chọn policy cache

Đề xuất:

| Thành phần | Chọn theo yêu cầu |
| --- | --- |
| Logical key | Tenant + product + locale/price segment nếu ảnh hưởng value; version hóa schema |
| Caffeine L1 | Giới hạn size/weight, TTL ngắn theo freshness budget, record stats |
| Redis L2 | TTL phù hợp, key namespace, memory/eviction policy |
| Snapshot | Immutable DTO, source revision, absolute freshness deadline |
| Source loader | Single-flight local, bounded concurrent loads, timeout và retry budget |
| Update path | DB commit + outbox/event + Redis/L1 invalidation có giám sát |
| Chốt giá đơn | Kiểm tra nguồn chân lý và transaction; không tin chỉ cache |

Trình bày vì sao `expireAfterAccess` không phù hợp làm **hard freshness limit duy nhất** cho một sản phẩm rất nóng.

### Nhiệm vụ 3 — thay code và chứng minh

1. Thay CHM bằng Caffeine với `maximumSize` và `expireAfterWrite`.
2. Dùng immutable `ProductSnapshot`; chuyển loader sang `Cache.get` hoặc `LoadingCache.get` thích hợp.
3. Kiểm tra số source loads khi 100 thread cùng request một key.
4. Dùng fake ticker để xác nhận entry hết hạn theo policy.
5. Kiểm tra heap và p95/p99 khi bắn long-tail keys có cardinality cao.
6. Cho writer commit revision mới và event invalidation; thử loader cũ put sau event.
7. Mô phỏng pod offline khi fanout, rồi reconnect; đo stale window.

### Nhiệm vụ 4 — đánh giá kết quả vận hành

So sánh CHM cũ và Caffeine mới dưới cùng workload:

~~~text
L1 hit ratio / miss ratio
Source load attempts và duplicate load count
DB QPS, connection usage, error rate
API p50/p95/p99
Heap retained size, GC pause, OOM/restart
Expired/evicted entries và key cardinality
Stale responses, revision mismatch, invalidation delay
Redis L2 hit/miss/QPS khi L1 cold
~~~

Nếu Caffeine làm heap ổn hơn nhưng DB QPS tăng quá cao vì TTL chọn quá ngắn, chưa thể tuyên bố tối ưu hoàn tất. Cần điều chỉnh admission, size/weight, TTL và chống stampede **theo số liệu**.

### Câu hỏi tự kiểm tra

1. Vì sao `ConcurrentHashMap` thread-safe nhưng `get` + `put` vẫn có thể chạy hai loader?
2. `putIfAbsent` và `computeIfAbsent` khác nhau ở điểm nào về thời điểm gọi loader?
3. CHM có quan hệ memory visibility nào giữa put và retrieval đã quan sát value?
4. Vì sao một mutable List trong cached value vẫn có race dù map thread-safe?
5. `get` trả `null` trong CHM có đủ phân biệt “chưa load” và “not found” không?
6. Vì sao conditional `remove(key, value)` tốt hơn `remove(key)` khi có concurrent refresh?
7. Nếu chỉ kiểm `expiresAt` lúc đọc, vì sao memory của key không bao giờ được đọc lại vẫn có thể tăng?
8. `expireAfterWrite` và `expireAfterAccess` có khác nhau đối với một hot key luôn được đọc không?
9. `refreshAfterWrite` có nghĩa tự làm mới mọi entry theo cron không?
10. `@Cacheable` dùng `ConcurrentMapCacheManager` có tự cung cấp TTL không?
11. `@Cacheable(sync=true)` có tự biến một cache local thành distributed lock không?
12. Nếu Redis L2 đã ở revision 12, vì sao Caffeine L1 trên pod A vẫn có thể trả revision 11?
13. Vì sao TTL 15 giây ở L1 và 120 giây ở L2 không tự chứng minh tuổi snapshot tối đa 120 giây?
14. Nếu một loader cũ put sau `invalidate`, CHM có tự từ chối bản cũ không?
15. Những metrics nào cùng chứng minh cache nhanh hơn, tiết kiệm nguồn và **vẫn đúng độ mới**?

**Tiêu chí hoàn thành:** bạn phân biệt chính xác **các bảo đảm đồng thời của `ConcurrentHashMap`** với **các chính sách cache mà nó không có**, đặc biệt là TTL, expiration, eviction và memory budgeting. Bạn biết dùng đúng atomic map operations nhưng không kỳ vọng chúng thay thế transaction, revision hay đồng bộ giữa các JVM; áp dụng Caffeine và Spring Cache với cấu hình cụ thể; và đo hiệu quả qua hit/miss, heap, p99, DB QPS và stale reads. Đây là nền tảng xây dựng cache trong JVM **nhanh, có giới hạn dung lượng và kiểm soát được độ mới** trong module DATA_CACHING.
