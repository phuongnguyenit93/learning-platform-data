# Làm mới bằng refreshAfterWrite và quan hệ với hết hạn

> **Chương:** Caffeine  
> **Module:** DATA_CACHING  
> **Trọng tâm:** Sử dụng `refreshAfterWrite` để giảm cache miss trên hot key, hiểu rõ khác biệt với `expireAfterWrite` và `expireAfterAccess`, đồng thời giữ giới hạn về độ mới dữ liệu, tải nguồn, dung lượng và tính đúng đắn khi nhiều thread hoặc nhiều JVM truy cập.

## Mục tiêu học tập

Sau khi hoàn thành bài học, bạn có thể:

1. Diễn giải chính xác mốc **đủ điều kiện refresh** và mốc **hết hạn** của một entry Caffeine.
2. Giải thích tại sao `refreshAfterWrite` thông thường được kích hoạt bởi lượt truy cập sau ngưỡng tuổi chứ không phải một scheduler làm mới mọi key đúng giờ.
3. Mô tả người đọc nhận gì khi refresh đang chạy, refresh thành công, thất bại hoặc khi entry đã hết hạn.
4. Xây dựng `LoadingCache` / `AsyncLoadingCache` có refresh và expiry phù hợp, gắn timeout, executor và quan sát vận hành.
5. Phân biệt **tuổi tính từ lần ghi vào cache** với **độ cũ so với thời điểm DB commit**; không dùng TTL như một chứng minh nhất quán.
6. Kiểm soát race giữa refresh, invalidate, write-through, read replica lag và các loader khác bằng revision/generation thích hợp.
7. Thiết kế phép thử thời gian với ticker giả và công việc bất đồng bộ được điều khiển, thay vì lệ thuộc `Thread.sleep`.
8. Đánh giá chi phí refresh theo hotness, DB QPS, heap/GC và độ trễ p95/p99 trong kiến trúc Caffeine L1 – Redis L2 – Spring Cache.

## 1. Vấn đề thực tế: hot key hết hạn đúng lúc có nhiều request

Giả sử một dịch vụ danh mục dùng Caffeine trong JVM để cache thông tin một nhóm sản phẩm:

```text
Product key: product:tenant-42:p17:vi-VN
Source: PostgreSQL / Product API
Normal cache hit: < 1 ms
Source load: 120–400 ms
Requests at peak: 2.000/s for a hot key
```

Nếu cache chỉ có `expireAfterWrite(5 phút)`, sau phút thứ năm, request đầu tiên có thể phải nạp lại từ nguồn. Các request đồng thời cho cùng key có thể chờ cùng một loader hoặc — nếu triển khai thủ công kém — mỗi request gọi nguồn một lần.

Khi được cấu hình đúng, `refreshAfterWrite` cho phép một entry còn tồn tại được **làm mới khi có lượt đọc đến sau ngưỡng**, trong khi vẫn có thể phục vụ bản đã cache theo semantics của Caffeine trong lúc refresh chạy. Điều này giảm tác động latency của một số refresh đối với người dùng.

Tuy vậy, khả năng tiếp tục trả giá trị cũ là một **lựa chọn về availability và độ mới**. Với quyền truy cập, giá chốt đơn hoặc hạn mức, trả một snapshot cũ không nhất thiết an toàn dù response nhanh.

## 2. Ba cơ chế cần phân biệt ngay từ đầu

| Chính sách | Tác nhân chính | Ý nghĩa | Không có nghĩa |
| --- | --- | --- | --- |
| `refreshAfterWrite(T_r)` | Lượt đọc một entry đã đủ tuổi, hoặc refresh chủ động qua API | Entry trở nên **đủ điều kiện** làm mới sau khoảng tuổi kể từ lần ghi/loading | Mọi key được chủ động load tại đúng `T_r` |
| `expireAfterWrite(T_e)` | Thời gian kể từ khi tạo/ghi entry theo policy | Sau hạn, lookup không thể dùng entry đó như hit hợp lệ | Giá trị luôn mới nhất trước `T_e` |
| `expireAfterAccess(T_a)` | Khoảng thời gian idle từ lần access phù hợp | Entry hết hạn nếu không được dùng trong một khoảng | Mỗi lần access tự đọc lại dữ liệu nguồn |

**Điểm phân biệt:**

- **Refresh** là thử lấy *giá trị mới* để thay entry đang có.
- **Expire** là quyết định entry **không còn được phục vụ như hit** theo cache policy.
- **Cache miss load** là nạp vì hiện không có entry sử dụng được.
- **Invalidate** là loại một mapping, thường do sự kiện source update.
- **Eviction** là loại entry theo policy capacity; có thể xảy ra **trước** expiry.

Caffeine có thể áp các chính sách refresh và expiry lên cùng một loading cache, nhưng chúng **không đồng nhất** và không thay thế nhau.

## 3. Timeline: refresh ở phút 5, expire ở phút 15

Giả sử:

```java
.refreshAfterWrite(Duration.ofMinutes(5))
.expireAfterWrite(Duration.ofMinutes(15))
```

Một chuỗi sự kiện lý tưởng:

```text
t = 00:00   get(K) miss -> load revision 10 -> ghi entry
t = 04:59   get(K) -> hit revision 10, chưa tới ngưỡng refresh
t = 05:00   entry đủ điều kiện refresh; nếu không ai đọc, chưa cần reload
t = 07:00   get(K) -> có thể trả revision 10 và khởi động refresh
t = 07:00+L refresh hoàn tất revision 11 -> ghi value mới
t = 07:01   get(K) -> revision 11
t = 12:00   entry có thể lại đủ điều kiện refresh (tuổi từ lần ghi mới)
```

Đây là một timeline **minh họa khi reload thành công** và không có sự kiện cạnh tranh. Không nên hiểu rằng Caffeine chắc chắn gọi source đúng giây 05:00 hoặc luôn hoàn thành tại giây 07:00+L.

### Vì sao mốc expire được tính lại sau refresh thành công?

Một refresh hoàn tất thành công thường cập nhật giá trị trong cache và **làm mới mốc tuổi ghi** cho chính entry đó. Vì vậy, expiry của entry đã được thay thế được tính theo tuổi từ lần ghi mới, không nhất thiết từ lần load đầu tiên mãi mãi.

Ngược lại, khi refresh **thất bại**, không được suy ra rằng Caffeine đã có một snapshot mới; bản cũ có thể được giữ theo cơ chế refresh, và expiry độc lập vẫn có thể làm nó không còn được phục vụ.

### Nếu không có lượt đọc sau phút 5?

Entry vẫn có thể nằm trong cache cho tới khi expire/evict; chỉ cấu hình `refreshAfterWrite` **không quét và tải mới** tất cả key lúc đủ tuổi. Nếu request tiếp theo đến sau khi entry đã hết hạn, nó có thể phải đi đường miss load thay vì nhận bản cũ trong lúc refresh.

## 4. Mô hình trạng thái cần dùng thay cho “TTL có/không”

```mermaid
flowchart TD
    A["Entry được load/put thành công"] --> B["HIT: chưa đủ tuổi refresh"]
    B --> C{"Đạt refresh threshold?"}
    C -- "Chưa" --> B
    C -- "Rồi, có lượt truy cập" --> D["Trả entry hiện tại theo policy, khởi động refresh"]
    D --> E{"Reload kết thúc?"}
    E -- "Thành công, hợp lệ" --> F["Ghi snapshot mới, reset tuổi ghi"]
    E -- "Thất bại" --> G["Giữ entry cũ nếu còn hợp lệ; ghi lỗi"]
    B --> H{"Entry expire hoặc bị evict?"}
    G --> H
    H -- "Có" --> I["MISS: cần load/fallback"]
    H -- "Không" --> B
    F --> B
```

Sơ đồ giúp thấy rõ hai loại sự kiện:

- **Refresh eligible:** đây là cơ hội nạp mới khi người dùng quay lại.
- **Expired/evicted:** entry không còn là một cache hit hợp lệ tại thời điểm lookup.

Trong thực tế, các thao tác có thể xảy ra đồng thời. Ví dụ refresh đang chạy mà một writer invalidate key; phải kiểm tra semantics Caffeine và invariant nghiệp vụ, không dùng sơ đồ tuyến tính này như bằng chứng không có race.

## 5. Làm mới trong Caffeine khác “cron làm mới theo lịch”

Một nhầm lẫn phổ biến:

> Cấu hình `refreshAfterWrite(5 phút)` thì cứ 5 phút Caffeine tự gọi DB để refresh mọi key.

Điều đó **không đúng** với hành vi access-triggered của Caffeine. Entry đạt ngưỡng refresh trở nên đủ điều kiện; **lần đọc tiếp theo** có thể kích hoạt refresh. Một key lạnh không được đọc tiếp có thể không cần nguồn bị tải lại.

So sánh:

| Điều kiện | Caffeine refresh-after-write | Scheduled job |
| --- | --- | --- |
| Không có request tới K sau ngưỡng | Không bắt buộc load K | Job vẫn có thể load K |
| Hot key được đọc liên tục | Có lượt đọc để kích hoạt reload | Lịch chạy độc lập traffic |
| Cùng nhiều key đến ngưỡng | Có thể bị kích hoạt theo traffic | Có thể rải theo scheduler |
| Nhiều JVM | Mỗi JVM có cache riêng, có thể reload cùng K | Có thể dùng coordinator/sharding chung |
| Điều kiện dừng refresh | Liên quan cache lifetime/eviction và provider | Do scheduler/registry quyết định |

Một kiến trúc có thể kết hợp **refresh theo lượt truy cập cho long-tail** và **scheduled refresh có giới hạn cho hot set đặc biệt**, nhưng phải tính nguồn tải và quyền sở hữu công việc.

## 6. Ví dụ Caffeine LoadingCache tối thiểu

Một ví dụ Java theo API Caffeine phổ biến:

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;
import java.time.Duration;

public final class ProductCache {
    private final LoadingCache<ProductKey, ProductSnapshot> products;

    public ProductCache(ProductRepository repository) {
        products = Caffeine.newBuilder()
            .maximumSize(20_000)
            .refreshAfterWrite(Duration.ofMinutes(5))
            .expireAfterWrite(Duration.ofMinutes(15))
            .recordStats()
            .build(repository::loadSnapshot);
    }

    public ProductSnapshot get(ProductKey key) {
        return products.get(key);
    }

    public void invalidate(ProductKey key) {
        products.invalidate(key);
    }
}
```

`ProductKey`, `ProductSnapshot` và `ProductRepository` là các kiểu ứng dụng tự định nghĩa; ví dụ tập trung vào cấu hình cache.

**Điều kiện để đoạn này có ý nghĩa:**

1. Có một `LoadingCache` thực sự với loader, không chỉ một `Cache` manual.
2. Loader trả một snapshot phù hợp cho key, không dùng dữ liệu request không nằm trong key.
3. Cache instance được chia sẻ hợp lý trong JVM, ví dụ qua Spring singleton bean.
4. Value nên immutable; nếu request mutate value chung, Caffeine thread-safe vẫn không bảo vệ các field mutable.
5. Loader có timeout và giới hạn nguồn ở các tầng liên quan, vì refresh cũng tiêu tốn DB/API.
6. Số liệu hit/miss, load, refresh và stale được đo để kiểm chứng chính sách có ích.

### Vì sao dùng LoadingCache?

`refreshAfterWrite` cần biết **cách tự nạp lại một key**. Một manual `Cache<K,V>` dùng mapping function riêng ở mỗi lần `get(key, function)` không có cùng hợp đồng loader được cấu hình sẵn cho refresh. Khi cần refresh tự động theo policy, chọn `LoadingCache` hoặc `AsyncLoadingCache` và kiểm tra cách tích hợp vào provider.

## 7. Không nhầm refresh với getIfPresent

`getIfPresent(key)` có mục đích truy xuất mapping đang có và không tự gọi method nạp nguồn qua một loader được truyền tại lời gọi như `get(key, loader)`.

Trong ứng dụng dùng loading cache, nên dựa vào đường lookup có semantics refresh **đã được thư viện quy định**, ví dụ `LoadingCache.get(key)`, thay vì viết một vòng `getIfPresent → nếu cũ tự schedule → put` nhưng không có đồng bộ.

### Vấn đề của refresh tự viết

```java
ProductSnapshot v = cache.getIfPresent(key);
if (v != null && isOlderThanFiveMinutes(v)) {
    executor.execute(() -> cache.put(key, repository.loadSnapshot(key)));
}
return v;
```

Nếu 500 thread cùng lấy K khi nó vừa đủ tuổi:

- Cả 500 thread có thể schedule 500 DB loads nếu không có single-flight.
- Kết quả hoàn tất sai thứ tự, có thể ghi lùi revision.
- Nếu queue vô hạn, bộ nhớ và thread pool tăng.
- Khi một writer invalidate K, task cũ vẫn có thể put lại K.
- Lỗi load có thể không được quan sát.
- Logic “đủ tuổi” có thể so wall-clock sai khi nhiều thread/host lệch thời gian.

**Ưu tiên:** dùng refresh semantics của Caffeine, sau đó bổ sung source budget, version guard và chính sách lỗi bằng một adapter/loader có kiểm thử.

## 8. Refresh bất đồng bộ và giá trị mà request nhận được

Với `LoadingCache` hỗ trợ refresh, khi một entry **đang có và đã đủ tuổi**, một lượt truy cập có thể kích hoạt reload bất đồng bộ; nhiều caller vẫn có thể nhận giá trị đã cache trong khi reload chưa hoàn tất.

Điều này tạo hiệu ứng **stale-while-refresh** ở mức entry:

```mermaid
sequenceDiagram
    participant A as HTTP thread A
    participant B as HTTP thread B
    participant C as Caffeine LoadingCache
    participant L as Reload worker
    participant DB as Source
    A->>C: get(K), entry eligible
    C->>L: Bắt đầu refresh
    C-->>A: Giá trị hiện có v10
    B->>C: get(K) khi reload còn chạy
    C-->>B: Giá trị hiện có v10 (nếu còn hợp lệ)
    L->>DB: Load latest(K)
    DB-->>L: Snapshot v11
    L->>C: Publish theo semantics/invariant
    A->>C: get(K) ở request sau
    C-->>A: Giá trị mới v11
```

**Không nên diễn đạt “mọi request sau ngưỡng luôn phải chờ reload”.** Đó thường không phải mục tiêu của refresh. Mục tiêu là hạn chế blocking trên đường hit, nhưng giá trị trả ra có thể chưa phản ánh lần source update gần nhất.

**Cũng không nên diễn đạt “lúc nào refresh cũng trả stale”.** Nếu entry đã expired/evicted/missing, đường đọc phải đi theo miss-load hoặc fallback. Hành vi chính xác của cache khi các sự kiện cạnh tranh nhau cần test trên phiên bản Caffeine dùng thực tế.

## 9. Refresh thành công khác việc load ban đầu

Trong một `LoadingCache`, hai con đường có ý nghĩa khác nhau:

| Tình huống | Nguồn có thể được gọi? | Request có bản cũ để dùng? |
| --- | --- | --- |
| K chưa từng có trong cache | Có, cold load | Không |
| K expired và lookup như miss | Có, load mới | Không còn hit hợp lệ |
| K còn entry, chưa đủ tuổi refresh | Không cần load vì policy này | Có |
| K đủ tuổi refresh, được truy cập | Có thể trigger reload | Có thể có entry cũ trong lúc reload |
| K đang refresh, caller khác đọc | Thường chia sẻ/không khởi động lại cùng công việc theo provider | Có thể đọc bản đang giữ |
| Reload lỗi | Không có snapshot mới được xác nhận | Bản cũ chỉ còn sử dụng được theo expiry và policy |
| K bị eviction vì thiếu capacity | Request sau phải load lại nếu không còn mapping | Không |

**Không cache lỗi nguồn như dữ liệu hợp lệ.** Nếu repository timeout hoặc ném exception, phân biệt lỗi với `NOT_FOUND` thật sự. Đối với entity không tồn tại, có thể thiết kế negative cache có TTL ngắn riêng, không trả null trôi nổi như một “bản refresh mới”.

## 10. Tương tác với expireAfterWrite: các trường hợp cấu hình

Giả sử đặt `T_r` là refresh threshold và `T_e` là expire-after-write.

### A. `T_r < T_e` — có cửa sổ để refresh khi entry còn hợp lệ

```text
write ---- refresh eligible --------- expire
t=0             t=5m                  t=15m
```

Nếu có lượt đọc từ phút 5 đến trước khi entry hết hạn, cache có thể kích hoạt reload mà vẫn có bản đang giữ. Đây là mô hình hay dùng cho hot key.

### B. `T_r = T_e` — cửa sổ refresh có thể không hữu dụng

```text
write -------- both thresholds reached
t=0                      t=5m
```

Khi entry chạm expire, đường đọc có thể xem nó là miss thay vì một hit chờ refresh. Cấu hình bằng nhau **không phải** cách bảo đảm “làm mới nền đúng giây hết hạn”.

### C. `T_r > T_e` — entry có thể hết hạn trước khi đủ điều kiện refresh

```text
write ------ expire ------------ refresh threshold
t=0          t=5m                      t=15m
```

Trong mô hình không có cập nhật khác, entry thường không còn hiện diện hợp lệ để access-triggered refresh ở tuổi 15 phút. Giá trị `T_r` trở nên ít hoặc không có ích cho mục tiêu tránh miss.

**Quy tắc xuất phát:** nếu muốn có cửa sổ để refresh giá trị **khi nó vẫn đang được phục vụ**, thường chọn `T_r < T_e`, đồng thời đặt độ dài cửa sổ theo latency nguồn và rủi ro stale.

## 11. Nếu chỉ cấu hình refreshAfterWrite mà không có expiry?

Một hệ thống có thể chỉ cấu hình:

```java
LoadingCache<ProductKey, ProductSnapshot> cache =
    Caffeine.newBuilder()
        .maximumSize(20_000)
        .refreshAfterWrite(Duration.ofMinutes(5))
        .build(repository::loadSnapshot);
```

Điều này có thể phù hợp với một số dữ liệu ít rủi ro, nhưng cần hiểu:

- Entry vẫn có thể bị evict vì `maximumSize`.
- Entry lạnh không được truy cập có thể không được reload dù đã đủ tuổi.
- Một entry nóng mà source liên tục lỗi có thể tiếp tục được phục vụ với giá trị cũ khi refresh thất bại, nếu không có một hard-expiry/freshness guard khác.
- Không có một giới hạn cứng cho staleness sau DB commit chỉ từ `refreshAfterWrite(5m)`.
- Một entry có thể tồn tại qua nhiều lần request khi các lần refresh không thành công.

**Nếu nghiệp vụ có hạn stale rõ**, thiết kế thêm `expireAfterWrite`, source revision, invalidation, read validation hoặc một maximum-stale policy có thể thực thi được. Không chỉ hạ `refreshAfterWrite` từ 5 phút xuống 30 giây rồi tuyên bố đã giải quyết consistency.

## 12. expireAfterAccess không thay thế refreshAfterWrite

Hai ý tưởng nghe gần giống nhưng khác bản chất:

```java
// Cách 1: đủ tuổi để thử load bản mới (khi được đọc).
Caffeine.newBuilder()
    .refreshAfterWrite(Duration.ofMinutes(5));

// Cách 2: hết hạn nếu idle quá lâu.
Caffeine.newBuilder()
    .expireAfterAccess(Duration.ofMinutes(5));
```

Một key được đọc mỗi 100 ms có thể không bao giờ idle đủ 5 phút. Với **expire-after-access đơn thuần**, key đó có thể tồn tại và không tự lấy bản mới từ DB dù source đã thay đổi.

Ngược lại, `refreshAfterWrite` dùng tuổi kể từ thời điểm write/load thành công, không mặc định gia hạn ngưỡng refresh mỗi khi đọc. Hot key vì vậy vẫn có cơ hội được reload sau ngưỡng.

Có thể phối hợp expiry theo access để giải phóng key lạnh và refresh theo write để làm mới hot key. Tuy nhiên, nhiều chính sách thời gian đồng thời làm khó suy luận vận hành; hãy test thứ tự ngưỡng và điều kiện hit/miss thực.

## 13. RefreshAfterWrite có thật sự giảm p95/p99?

Một kịch bản giả định:

- Cache hit Caffeine: 0,2 ms.
- Load nguồn: 250 ms.
- Một hot key nhận 200 request/s.
- Mỗi 5 phút cần lấy phiên bản mới.

### Chỉ expire-after-write

Lượt đọc sau expiry cần load. Với per-key coalescing đúng, có thể chỉ một lần load thực sự nhưng nhiều request đồng thời phải chờ hoặc nhận fallback. Latency của một nhóm request có thể tăng tới khoảng thời gian load.

### Có refresh-after-write và expiry muộn hơn

Lượt đọc đầu sau refresh threshold có thể kích hoạt reload nền, trong khi request vẫn nhận bản cũ hợp lệ theo cache policy. Nhiều request có thể tránh chờ 250 ms.

**Đánh đổi:** request trong cửa sổ đó có thể nhận snapshot cũ hơn source.

### Đo theo percentile

Việc một số request tránh 250 ms chưa tự chứng minh p95/p99 sẽ giảm ở mọi workload. Nếu hit gần 100%, tác động lên percentile có thể nhỏ; nếu refresh task làm DB/CPU tăng tải, percentile của toàn ứng dụng lại có thể xấu đi.

Cần thử cùng traffic với ít nhất:

1. Expire-only.
2. Refresh-after-write + expire-after-write.
3. Refresh-ahead cho hot set + load budget.
4. Phiên bản kết hợp với event invalidation khi source thay đổi.

So sánh latency, DB QPS, loader wait, số request stale và memory/eviction.

## 14. Kiểm soát thread/executor của refresh

Một refresh phải có tài nguyên chạy. Với blocking source load như JDBC, công việc có thể chiếm thread, connection và heap tạm.

Ví dụ cấu hình executor được inject:

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;
import java.time.Duration;
import java.util.concurrent.Executor;

public final class ProductsWithExecutor {
    private final LoadingCache<ProductKey, ProductSnapshot> cache;

    public ProductsWithExecutor(
            ProductRepository repository,
            Executor refreshExecutor) {

        cache = Caffeine.newBuilder()
            .maximumSize(30_000)
            .refreshAfterWrite(Duration.ofMinutes(4))
            .expireAfterWrite(Duration.ofMinutes(12))
            .executor(refreshExecutor)
            .recordStats()
            .build(repository::loadSnapshot);
    }

    public ProductSnapshot get(ProductKey key) {
        return cache.get(key);
    }
}
```

Ở đây `refreshExecutor` nên là executor có **concurrency/queue budget được định nghĩa rõ**, không phải một thread pool tăng vô hạn khi có nhiều key đủ tuổi.

### Các lỗi điều phối thường gặp

- **Queue không giới hạn:** 50.000 key cùng đủ tuổi tạo lượng lớn tác vụ chờ và giữ reference.
- **Pool quá nhỏ:** một số source load chậm chặn tất cả refresh khác.
- **Pool quá lớn:** Redis/DB nhận nhiều truy vấn, tăng p99 hoặc làm cạn connection.
- **Không có timeout nguồn:** task refresh có thể giữ thread vô hạn dù request đã kết thúc.
- **Executor bão hòa:** job bị từ chối; phải có chính sách xử lý/log/metric và bảo đảm fail-safe.
- **Không phân biệt tải foreground/background:** refresh nền chiếm hết tài nguyên, làm cold miss của người dùng bị chậm.

**Lưu ý:** set executor không biến một JDBC call đồng bộ thành network I/O bất đồng bộ. Nó chỉ chuyển tác vụ blocking sang thread được phân công.

## 15. Điều tiết global QPS khi nhiều key cùng đến tuổi refresh

Giả sử:

- Có 10 JVM.
- Mỗi JVM giữ 20.000 entry Caffeine.
- Mỗi entry có refresh threshold 5 phút.
- Traffic khiến nhiều key được đọc lại trong cùng thời điểm.
- Mỗi JVM cho phép 100 refresh đang chạy.

Nếu cùng lúc có nhiều key khác nhau đủ tuổi, cluster có thể khởi động tới:

\[
10 \times 100 = 1.000 \text{ refresh tasks}
\]

Một database chỉ chịu được 300 concurrent loads sẽ bị quá tải, dù Caffeine đã coalesce các request cùng **một key trong một JVM**.

Cần thiết kế:

- **Per-key single-flight:** tránh cùng key có nhiều refresh trùng trong phạm vi provider.
- **Per-JVM in-flight cap:** bảo vệ heap/thread/connection tại instance.
- **Global DB load budget:** tổng tải trên các JVM không vượt ngưỡng nguồn.
- **Per-tenant fairness:** một tenant không chiếm mọi permit.
- **Jitter** cho thời điểm nạp/refresh khi workload thích hợp.
- **Load shedding / fallback:** khi hết ngân sách, không queue vô hạn.

**Một distributed lock per key không phải global rate limiter.** Với 50.000 key khác nhau, vẫn có thể phát sinh 50.000 lần load độc lập dù không trùng key nào.

## 16. Refresh thành công phải dựa vào snapshot có phiên bản

Một `ProductSnapshot` nên mang metadata nguồn thích hợp:

```java
public record ProductSnapshot(
    String tenantId,
    String productId,
    long revision,
    String name,
    java.math.BigDecimal price
) {}
```

Với mỗi request, cache key cũng cần đủ tenant/locale/schema và các yếu tố ảnh hưởng kết quả. `revision` là thứ tự phiên bản **do nguồn có thẩm quyền cấp**, không phải timestamp tùy ý từ một node JVM.

Vì sao cần revision?

- Một refresh đang chạy có thể đọc bản cũ trong lúc writer commit bản mới.
- Hai refresh có thể kết thúc theo thứ tự khác thứ tự bắt đầu.
- Invalidation từ DB có thể đến muộn.
- Read replica có thể trả revision cũ dù primary đã commit bản mới.
- Một caller vừa ghi revision 42 không được nhận revision 41 khi yêu cầu read-your-writes.

**Một refresh thành công về mạng không nhất thiết thành công về correctness.** Loader trả HTTP 200 hay query DB không lỗi chưa đủ; snapshot còn phải đáp ứng source revision/generation đã công bố.

## 17. Race giữa refresh và invalidation

Một tình huống nguy hiểm về mặt thiết kế:

```text
t0   Caffeine có product revision 10, đủ tuổi refresh
t1   Refresh R bắt đầu đọc từ nguồn; thấy revision 10
t2   Writer W COMMIT revision 11 vào DB
t3   Event invalidation hoặc local invalidate được xử lý
t4   R hoàn tất muộn, mang revision 10
t5   Một đường publish không kiểm soát ghi lại revision 10
```

```mermaid
sequenceDiagram
    participant R as Refresh worker
    participant DB as DB
    participant W as Writer
    participant C as Cache
    R->>DB: Load rev10
    W->>DB: COMMIT rev11
    W->>C: Invalidate hoặc tăng generation
    DB-->>R: Result rev10 (đến muộn)
    R->>C: Attempt publish rev10
    Note over C: Chỉ chấp nhận nếu đúng generation/revision policy
```

**Cần phân biệt hai lớp bảo vệ:**

1. Caffeine có semantics concurrency riêng khi một refresh đang chạy và mapping bị thay thế/xóa; không nên tự suy diễn rằng mọi đường refresh sẽ luôn hồi sinh entry.
2. Invariant **nguồn dữ liệu** của ứng dụng vẫn phải bảo vệ tất cả đường `load/refresh/put/write-through/repair`, đặc biệt khi có Redis L2, nhiều JVM, custom loader hoặc callback khác.

Dù provider có bỏ một refresh result cạnh tranh với local invalidate trong trường hợp cụ thể, điều đó **không chứng minh** kết quả luôn mới nhất so với DB ở mọi instance.

### Một phép kiểm tra “so với entry hiện tại” chưa đủ

Nếu key bị evict/invalidate và slot trống, việc `candidate.revision >= current.revision` với `current == null` có thể cho phép nạp revision 10 cũ. Muốn ngăn, cần một **revision floor/generation marker có độ bền phù hợp**, hoặc đọc nguồn có thẩm quyền ở điểm quyết định.

## 18. Đường đọc cần một freshness contract riêng

Đặt:

- `T_r = 5 phút`: ngưỡng *thử refresh*.
- `T_e = 15 phút`: expiry từ lần ghi cache.
- `SLO_stale = 30 giây`: yêu cầu nghiệp vụ “sau source commit, request đọc phải ngừng trả bản cũ trong tối đa 30 giây”.

**Ba con số này không tương đương.**

Nếu DB commit revision 11 tại `t=00:01`, còn cache revision 10 được ghi tại `t=00:00`, request `t=00:02` có thể vẫn hit revision 10 — chỉ mới 2 phút tuổi cache nhưng đã **stale từ 1 phút** so với DB.

Tức là cấu hình `refreshAfterWrite(5m)` không thể tự đáp ứng SLO 30 giây, ngay cả khi source load thành công mỗi lần được kích hoạt.

### Các cách bổ sung freshness

1. **Invalidate theo sự kiện sau commit** với cơ chế bền vững như transactional outbox khi không được mất tín hiệu.
2. **Minimum revision token** sau khi ghi, request GET kiểm tra entry có ít nhất phiên bản đó.
3. **Versioned key/generation pointer** để tránh đọc snapshot thuộc đợt dữ liệu cũ.
4. **Authoritative read/bypass** ở điểm quyết định có yêu cầu nhất quán mạnh.
5. **Stale grace có giới hạn** và fail-closed khi không thể xác minh độ mới.
6. **Resync L1** nếu instance có thể bỏ lỡ thông báo từ Redis/broker.

TTL và refresh hữu ích cho latency và tải; **chúng không tự là giao thức nhất quán**.

## 19. Refresh với read replica lag

Giả sử PostgreSQL primary đã commit revision 20 nhưng read replica còn revision 19.

Một Caffeine refresh worker đọc read replica ngay sau commit:

```text
Primary DB: revision 20
Read replica: revision 19
Caffeine reload: nhận 19
Cache entry trước refresh: revision 19
```

Về mặt thao tác, refresh có thể “thành công”; về mặt độ mới, nó không cập nhật được phiên bản cần thiết.

Trường hợp còn nguy hiểm hơn: cache hiện có revision 20 do một đường write-through hoặc read primary, nhưng refresh đọc replica revision 19 rồi cố ghi đè.

**Thiết kế:**

- Mang revision từ nguồn có thẩm quyền trong snapshot.
- Không publish phiên bản thấp hơn mức tối thiểu đang được công nhận.
- Khi caller yêu cầu read-your-writes, không dùng replica chưa đạt minimum revision.
- Nếu replica không bắt kịp trong deadline, đọc primary hoặc trả lỗi theo hợp đồng.
- Monitor replica lag và số refresh bị từ chối vì revision cũ.

Đừng đồng nhất tuổi từ lần refresh với độ mới so với DB: `refreshedAt = now()` sau khi đọc replica lag không có nghĩa payload đã chứa commit mới nhất.

## 20. Refresh lỗi: trả giá trị cũ đến khi nào?

Giả sử refresh được kích hoạt ở phút 5, nhưng source timeout. Tùy cache semantics, entry cũ có thể tiếp tục được phục vụ khi vẫn còn hợp lệ theo policy; một lần retry có thể được thử ở một lượt đọc tiếp theo.

Nhưng một refresh failure không phải là lý do tự động **đặt lại TTL** cho bản cũ.

### Ma trận xử lý lỗi

| Trạng thái | Nếu dữ liệu hiển thị ít rủi ro | Nếu dữ liệu quyết định quan trọng |
| --- | --- | --- |
| Refresh đang chạy; entry chưa expired | Có thể trả snapshot hiện tại trong giới hạn | Kiểm tra source/min revision nếu cần |
| Refresh timeout; entry còn hạn | Có thể tiếp tục hit theo policy, báo lỗi nền | Không suy ra bản cũ đủ mới |
| Entry đã expired | Thường miss và load hoặc fallback riêng | Đọc có thẩm quyền hoặc fail closed |
| Source trả 404 thật | Negative cache có TTL và invalidation CREATE | Phân biệt với timeout/403 |
| Source trả 500/timeout | Retry có backoff, circuit breaker | Không cache thành NOT_FOUND |
| Redis L2 unavailable | Dùng L1 còn hợp lệ hoặc bounded DB fallback | Không âm thầm mở giới hạn stale |
| Refresh trả revision thấp | Từ chối publish / giữ bản hợp lệ | Xác minh primary/current generation |

### Vì sao không retry liên tục?

Nếu 10.000 key đủ tuổi refresh và DB bắt đầu timeout, retry dày có thể làm DB càng tải nặng. Hãy dùng:

- Timeout nguồn.
- Exponential backoff với jitter.
- Retry budget theo service và tenant.
- Circuit breaker và half-open probes.
- Hàng đợi và số in-flight giới hạn.
- Metric riêng cho refresh failure và staleness.

**Không dùng một cache hit nhanh để che lỗi không thể chứng minh dữ liệu đúng** nếu domain cần fail-closed.

## 21. Negative caching, null và exception trong loader

Caffeine không dùng null như một stored cache value thông thường. Do đó một loader trả null cho key không tìm thấy có thể dẫn đến việc key không được cache như một positive hit, tùy API và contract, và các request tiếp theo tiếp tục truy vấn nguồn.

Nếu muốn cache kết quả không tồn tại, dùng kiểu rõ ràng:

```java
sealed interface ProductLookup
    permits ProductLookup.Found, ProductLookup.NotFound {

    record Found(ProductSnapshot value) implements ProductLookup {}

    record NotFound(long sourceRevision) implements ProductLookup {}
}
```

Sau đó loader trả `Found` hoặc `NotFound` theo dữ liệu nguồn thực.

**Các điều kiện cần giữ:**

- NOT_FOUND chỉ được tạo khi nguồn **xác nhận không tồn tại**, không phải do Redis timeout hoặc DB failure.
- Key có tenant/permission scope đúng.
- TTL cho negative cache thường khác TTL của positive entry.
- Khi CREATE/RESTORE entity, event invalidation/generation phải xử lý các negative entry.
- DELETE và RECREATE cùng ID có thể cần generation/incarnation ID nếu revision bị reset.
- Không cache “bị từ chối quyền truy cập” như một NOT_FOUND chung nếu quyền thay đổi theo caller.

Một refresh cho negative entry cũng phải kiểm tra tình trạng đã chuyển sang positive hay chưa, thay vì giữ 404 sai kéo dài.

## 22. AsyncLoadingCache: chia sẻ Future cho caller

Khi đường nguồn hoặc API dùng async, có thể dùng `AsyncLoadingCache`:

```java
import com.github.benmanes.caffeine.cache.AsyncLoadingCache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

public final class AsyncProductCache {
    private final AsyncLoadingCache<ProductKey, ProductSnapshot> cache;

    public AsyncProductCache(
            ProductRepository repository,
            Executor boundedExecutor) {

        cache = Caffeine.newBuilder()
            .maximumSize(20_000)
            .refreshAfterWrite(Duration.ofMinutes(5))
            .expireAfterWrite(Duration.ofMinutes(15))
            .executor(boundedExecutor)
            .buildAsync((key, executor) ->
                CompletableFuture.supplyAsync(
                    () -> repository.loadSnapshot(key),
                    executor
                ));
    }

    public CompletableFuture<ProductSnapshot> get(ProductKey key) {
        return cache.get(key);
    }
}
```

Ví dụ này giả định `ProductRepository` trả snapshot đồng bộ; `supplyAsync` chỉ chạy blocking call ở executor, **không** biến JDBC thành I/O bất đồng bộ tự nhiên.

### Cạm bẫy khi một Future được nhiều request dùng chung

Một shared Future có thể được nhiều caller nhận. Nếu một request dùng `orTimeout(...)` **trực tiếp trên Future dùng chung**, nó có thể hoàn tất Future chung với exception, ảnh hưởng các caller khác dù họ có deadline dài hơn.

Một mẫu tách caller view:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;
import java.util.function.Function;

CompletableFuture<ProductSnapshot> shared = asyncCache.get(key);

CompletableFuture<ProductSnapshot> callerView =
    shared.thenApply(Function.identity());

callerView.orTimeout(150, TimeUnit.MILLISECONDS);
```

Như vậy deadline của một caller không trực tiếp mutate `shared`. Tuy nhiên, nó **không tự hủy DB query nền**, không bảo vệ global load budget và không đảm bảo dữ liệu mới nhất. Cần giới hạn lifecycle task và hủy an toàn ở tầng nguồn.

## 23. Explicit refresh: chủ động làm mới một hot key

Ngoài ngưỡng tự kích hoạt khi đọc, loading cache có API **refresh một key**. Ví dụ khái niệm:

```java
// cache là một LoadingCache<ProductKey, ProductSnapshot>.
cache.refresh(productKey);
```

Một service có thể gọi API này từ:

- Job warm-up hot keys có giới hạn.
- Sự kiện thay đổi nguồn khi muốn refresh thay vì invalidate.
- Tác vụ vận hành có quyền, sau khi đã kiểm tra tenant/rate limit.
- Kiểm thử behavior refresh.

**Không coi gọi refresh là một transaction.** Công việc có thể chạy bất đồng bộ, lỗi, bị thay thế bởi một update mới hơn hoặc bị giới hạn bởi executor. Muốn biết phiên bản thực đã được publish, phải kiểm tra kết quả completion và revision ở nơi phù hợp.

### Khi nào nên invalidate thay vì refresh?

- **Invalidate** phù hợp khi giá trị cần loại ngay, việc load lại có thể đợi đến request sau và hệ thống muốn tránh ghi payload cũ.
- **Refresh** phù hợp khi hot key nên tiếp tục có giá trị sẵn để giảm miss latency, và stale-while-refresh được nghiệp vụ chấp nhận.
- **Version/generation switch** phù hợp khi cần chuyển snapshot đồng nhất, nhiều key phụ thuộc hoặc rolling release.

Trong cả ba cách, nếu cần không mất sự kiện sau DB commit, hãy thiết kế đường event/outbox thích hợp; một callback after-commit chạy trong bộ nhớ không tự đảm bảo bền vững.

## 24. Scheduled refresh và Caffeine refreshAfterWrite có thể bổ sung nhau

Một chiến lược kết hợp:

```text
Hot key registry (top 1.000 key)
    -> scheduler rải refresh mỗi 5 phút (có jitter)
    -> gọi LoadingCache.refresh(key)
    -> source load trong QPS budget

Long-tail keys
    -> Caffeine refreshAfterWrite khi có read sau ngưỡng
    -> expire/evict nếu không còn được dùng

Source updates
    -> event invalidate hoặc nâng generation ngay khi commit
```

Không nhất thiết refresh mọi key theo lịch. Nếu 50.000 key chỉ được đọc một lần/ngày, job refresh tất cả mỗi 5 phút có thể tạo:

\[
Q_{\text{scheduled}} =
\frac{50.000}{300}
\approx 166{,}7 \text{ loads/s}
\]

Trong khi một số rất ít key có cơ hội được đọc lại trước lần refresh sau.

### Lịch không được đồng bộ trên mọi JVM

Nếu 10 API replica cùng chạy một cron cho 1.000 hot key, có nguy cơ **10 lần** số load nguồn dù trong mỗi JVM Caffeine coalesce tốt. Có thể:

1. Chỉ có một coordinator/worker.
2. Shard hot key theo owner ổn định.
3. Sử dụng lease/token và fencing phù hợp khi có nhiều worker.
4. Dùng Redis L2 làm tầng chia sẻ kết quả.
5. Đặt rate limit toàn cluster.

Đồng bộ theo lịch mà thiếu backpressure có thể tự tạo cache avalanche hoặc refresh storm.

## 25. Refresh trong kiến trúc Caffeine L1 – Redis L2

Một topology thực tế:

```mermaid
flowchart TD
    A["API A + Caffeine L1(A)"] --> R["Redis L2 dùng chung"]
    B["API B + Caffeine L1(B)"] --> R
    C["API C + Caffeine L1(C)"] --> R
    R --> D["DB / upstream"]
    E["DB commit + event/outbox"] --> F["Inval/generation consumer"]
    F --> R
    F --> A
    F --> B
    F --> C
```

Nếu loader của Caffeine chỉ đọc từ Redis:

- Refresh L1 thành công **không có nghĩa đã đọc bản mới nhất từ DB**.
- Redis value có thể sắp hết TTL hoặc đang stale do invalidation trễ.
- Refresh L1 có thể **đặt lại tuổi ghi của L1**, kéo dài thời gian phục vụ payload Redis cũ nếu không truyền deadline/version.
- Mỗi JVM có L1 riêng nên một JVM refresh thành công không tự cập nhật L1 ở JVM khác.

### Ví dụ TTL kéo dài tuổi nguồn

```text
t=0s    Redis lưu revision 10, TTL 30s
t=1s    DB commit revision 11; invalidation bị chậm
t=28s   Caffeine refresh L1 từ Redis, nhận revision 10
        Nếu L1 đặt TTL mới 30s, bản 10 có thể còn ở L1 tới t=58s
t=30s   Redis hết hạn revision 10
```

Cần cân nhắc **remaining TTL/deadline của value từ L2**, version và nguồn gốc. Một giải pháp là giới hạn TTL L1 không vượt ngân sách hiệu lực còn lại ở L2; nhưng ngay cả vậy vẫn cần source revision/invalidation để chặn staleness tính từ DB commit.

**Kết luận tầng:** Caffeine `refreshAfterWrite` là cơ chế local; freshness end-to-end trong cache phân tán cần hợp đồng xuyên L1/L2/source.

## 26. Tác động lên heap, eviction và chi phí

Một value refresh thành công thường tạo object mới. Nếu nhiều entry lớn được refresh gần nhau:

- Tăng allocation rate, ảnh hưởng GC.
- Trong lúc loader chạy, có thể đồng thời tồn tại bản cũ, dữ liệu tạm và bản mới.
- Các Future/queue giữ reference, tăng memory pressure.
- Caffeine `maximumSize` bảo vệ số entry nhưng không tự giới hạn số byte của object graph.
- Một entry có thể bị evict vì capacity ngay sau khi refresh, khiến công việc vừa tải bị lãng phí.

Ví dụ 20.000 entry, mỗi snapshot có footprint giả định 3 KiB:

\[
M_{\text{L1,rough}} =
20.000 \times 3\ \text{KiB}
\approx 58{,}6\ \text{MiB}
\]

Đây là ước lượng đơn giản, không phản ánh chính xác Caffeine metadata, object graph, temporary allocations, heap layout hoặc allocator overhead.

Nếu 15 replica cùng giữ working set như nhau, tổng bộ nhớ L1 có thể vào khoảng 879 MiB theo mô hình này, nhưng footprint thực và mức trùng có thể khác.

**Không tăng refresh frequency vô hạn để “giữ cache nóng”.** Cần đo nguồn QPS, hit rate, memory, CPU và lợi ích latency.

## 27. Caffeine stats: dùng đúng và không suy quá mức

Có thể bật:

```java
LoadingCache<ProductKey, ProductSnapshot> cache =
    Caffeine.newBuilder()
        .maximumSize(20_000)
        .refreshAfterWrite(Duration.ofMinutes(5))
        .expireAfterWrite(Duration.ofMinutes(15))
        .recordStats()
        .build(repository::loadSnapshot);

// Ví dụ đọc một số chỉ số:
var stats = cache.stats();
double hitRate = stats.hitRate();
long successLoads = stats.loadSuccessCount();
long failedLoads = stats.loadFailureCount();
long evictions = stats.evictionCount();
```

**Hãy kiểm tra semantics của phiên bản Caffeine đang dùng** khi giải thích một load được tính là initial load hay refresh, và thời gian load async được ghi nhận thế nào.

Metric nên gồm cả app-level instrumentation:

| Metric | Vì sao cần |
| --- | --- |
| `cache_hits_total / misses_total` | Hiệu quả lookup, kể cả hot/cold key |
| `cache_refresh_due_total` | Số entry đạt ngưỡng refresh theo instrumentation phù hợp |
| `cache_refresh_started_total` | Số reload thực sự được khởi động |
| `cache_refresh_success_total` | Reload có kết quả và được publish hợp lệ |
| `cache_refresh_failure_total` | Lỗi source, timeout, executor hoặc deserialize |
| `cache_refresh_revision_rejected_total` | Snapshot cũ không được ghi đè bản mới |
| `cache_refresh_duration_seconds` | p50/p95/p99 latency refresh |
| `cache_refresh_inflight` | Số tác vụ refresh đồng thời |
| `cache_refresh_queue_wait_seconds` | Thời gian chờ executor/permit |
| `cache_stale_served_total` | Số request thực sự trả dữ liệu cũ theo phép đối chiếu tin cậy |
| `cache_stale_age_seconds` | Độ trễ từ source commit tới lần cuối phục vụ phiên bản cũ |
| `cache_evictions_total` | Entry bị loại vì capacity |
| `db_load_qps / pool_active` | Tải nguồn do refresh/miss |
| `jvm_allocation / gc_pause` | Chi phí tạo snapshot và giữ object |
| `api_latency_p95_p99` | Trải nghiệm người dùng |

**Không dùng `recordStats()` thay cho theo dõi freshness so với DB.** Caffeine không biết timestamp commit của PostgreSQL hay một Caffeine L1 khác vừa bị miss event.

## 28. SLO độ mới và SLO latency là hai thước đo khác nhau

Ví dụ hai yêu cầu giả định:

> **Latency SLO:** 99% GET product detail dưới 40 ms trên workload đã công bố.

> **Freshness SLO:** 99,9% thay đổi trạng thái hiển thị đã commit được phản ánh ở mọi read path trong 10 giây; khi không thể xác minh thì request phải bypass hoặc báo lỗi theo hợp đồng.

`refreshAfterWrite` có thể giúp mục tiêu latency bằng cách phục vụ bản đang có trong lúc reload. Nó không tự bảo đảm freshness SLO 10 giây.

### Đo freshness sao cho có nghĩa

- Mốc bắt đầu nên gắn với **source commit**, không phải `cache.put time`.
- Mốc kết thúc là lúc các read path **không còn trả revision cũ**, không chỉ lúc một worker báo refresh success.
- Nếu dùng timestamp từ nhiều host, xử lý clock skew; source revision/generation thường đáng tin hơn timestamp client tùy ý.
- Nếu có Redis L2 + nhiều Caffeine L1, phải đo từ từng instance hoặc qua sampling đủ đại diện.
- Ghi nhận fallback/stale served rõ ràng để không che việc một phần response sai phiên bản.

SLO chỉ có giá trị khi xác định được workload, phạm vi key/tenant, deadline và hành vi lúc lỗi.

## 29. Test ranh giới bằng ticker giả

Các test dùng `Thread.sleep(5_000)` dễ chậm và flaky. Caffeine có thể nhận một ticker do test điều khiển để mô phỏng elapsed time.

Khung test đơn giản cho expiry:

```java
import static org.junit.jupiter.api.Assertions.*;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.Cache;
import java.time.Duration;
import java.util.concurrent.atomic.AtomicLong;
import org.junit.jupiter.api.Test;

class ExpireBoundaryTest {
    @Test
    void expireAfterWriteAtBoundary() {
        AtomicLong time = new AtomicLong();

        Cache<String, String> cache = Caffeine.newBuilder()
            .ticker(time::get)
            .expireAfterWrite(Duration.ofSeconds(10))
            .build();

        cache.put("K", "revision-1");

        time.set(Duration.ofSeconds(9).toNanos());
        assertEquals("revision-1", cache.getIfPresent("K"));

        time.set(Duration.ofSeconds(10).toNanos());
        assertNull(cache.getIfPresent("K"));
    }
}
```

**Điều test này chứng minh:** lookup không còn dùng entry sau ngưỡng expire-after-write trong trường hợp đơn giản. Nó chưa kiểm tra refresh, asynchronous scheduling hoặc source consistency.

### Vì sao dùng ticker monotonic?

TTL trong JVM được đo bằng thời gian trôi qua. Một ticker giả lập nanosecond làm phép test độc lập với wall-clock/timezone và không cần chờ thực. Đừng dùng `System.currentTimeMillis()` cộng/trừ thủ công để điều khiển một cache vốn dựa trên ticker monotonic.

## 30. Test refresh: điều khiển công việc async, không đoán thời gian

Một test tốt cần kiểm tra **hai thời điểm riêng**:

1. Entry đã đủ tuổi refresh nhưng loader chưa hoàn tất — request nhận gì?
2. Refresh hoàn tất thành công — cache có bản mới hay không?

Có thể thiết kế một `CacheLoader` có `asyncReload` trả về một `CompletableFuture` do test giữ:

```java
import com.github.benmanes.caffeine.cache.CacheLoader;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.atomic.AtomicLong;

record Snapshot(long revision) {}

AtomicLong nowNanos = new AtomicLong();
CompletableFuture<Snapshot> delayed = new CompletableFuture<>();

CacheLoader<String, Snapshot> loader = new CacheLoader<>() {
    @Override
    public Snapshot load(String key) {
        return new Snapshot(1);
    }

    @Override
    public CompletableFuture<Snapshot> asyncReload(
            String key, Snapshot oldValue, Executor executor) {
        return delayed;
    }
};

LoadingCache<String, Snapshot> cache = Caffeine.newBuilder()
    .ticker(nowNanos::get)
    .executor(Runnable::run) // deterministic scheduling trong ví dụ test
    .refreshAfterWrite(Duration.ofSeconds(5))
    .expireAfterWrite(Duration.ofSeconds(20))
    .build(loader);

// t=0: cold load
assert cache.get("K").revision() == 1;

// Đưa entry tới mốc đủ tuổi refresh.
nowNanos.set(Duration.ofSeconds(5).toNanos());

// Có thể kích hoạt reload, trong lúc future chưa hoàn thành
// vẫn nhận snapshot hiện tại theo refresh semantics.
assert cache.get("K").revision() == 1;

// Cho refresh hoàn thành.
delayed.complete(new Snapshot(2));

// Sau khi completion đã được cache xử lý, request tiếp theo
// phải có khả năng quan sát revision mới theo provider semantics.
```

Đoạn trên là **khung test minh họa**: khi viết test production cần dùng JUnit assertions, kiểm soát completion callback và đợi trạng thái cache đã cập nhật bằng Future/điều phối xác định, không suy từ thứ tự hai dòng code rằng mọi callback async chắc chắn chạy cùng thread ở mọi phiên bản.

### Test phải bao phủ lỗi refresh

- Future hoàn tất exception.
- Loader trả snapshot revision thấp hơn.
- Entry expired khi reload đang chạy.
- Writer invalidate/put một bản mới trong lúc reload.
- Hai caller get cùng key khi refresh pending.
- Executor từ chối task khi quá tải.
- Entry bị evict do capacity giữa hai bước.
- Source read replica lag sau DB commit.
- Không có GET sau ngưỡng refresh: không có bảo đảm background reload tự xảy ra.

**Không chỉ test cache API chạy được; phải test invariant “không phục vụ revision thấp hơn ngưỡng được phép”.**

## 31. Test concurrency cho cùng key và nhiều key

Hai loại load burst:

### A. Cùng một hot key

```text
100 HTTP threads -> get(K) ở thời điểm đủ tuổi refresh
                -> nhiều caller có thể chia sẻ refresh K
                -> nguồn load K được gom theo semantics provider
```

Mục tiêu: số lần load thực ít hơn nhiều so với số request, không để 100 request đều tạo background refresh.

### B. Nhiều key độc lập

```text
1000 HTTP threads -> get(K1), get(K2), ..., get(K1000)
                  -> 1000 key khác nhau đủ tuổi
                  -> cần load budget theo tổng công việc
```

Mục tiêu: DB/upstream không nhận 1.000 công việc đồng thời nếu chỉ có ngân sách 200.

**Phải test cả hai.** Một test “100 request cùng key chỉ có một load” không chứng minh rằng hệ thống chống cache avalanche khi nhiều key cùng đến refresh threshold.

### Cách test đáng tin

- Dùng `CountDownLatch`/barrier cho đồng thời.
- Dùng fake ticker để kiểm soát tuổi cache.
- Dùng executor có giới hạn và đếm số job thật sự được nhận.
- Fake repository giữ công việc chưa hoàn tất bằng Future/latch.
- Assert không có leak permit, queue depth không tăng vô hạn.
- Đo load count/latency và các giá trị revision cuối cùng.

## 32. Khi dùng Spring Cache, refreshAfterWrite có tự hoạt động?

Một service có:

```java
@Cacheable(
    cacheNames = "product-details",
    key = "#tenantId + ':' + #productId"
)
public ProductSnapshot getProduct(
        String tenantId, String productId) {
    return repository.load(tenantId, productId);
}
```

**Chỉ annotation `@Cacheable` không tự bảo đảm refresh-after-write đã được thiết lập.** Hành vi thật phụ thuộc `CacheManager` và cache provider đang dùng.

Các điểm kiểm tra:

1. Có đang dùng `CaffeineCacheManager`/custom CaffeineCache thực sự không?
2. Cache cụ thể là **loading cache có loader** hay manual cache chỉ gọi method khi miss?
3. Caffeine builder có `refreshAfterWrite` và expiry đúng policy không?
4. Loader nhận key được chuẩn hóa đúng tenant/locale/version bằng cách nào?
5. Khi refresh chạy, `@Cacheable` method có phải nguồn load mong muốn không, hay đã có loader khác được cấu hình?
6. Cache name và key format có khớp cho `@CacheEvict`/refresh không?
7. Với `sync=true`, provider phối hợp miss theo key trong phạm vi nào?
8. Self-invocation có bỏ qua Spring proxy khiến số lần gọi nguồn khác dự đoán không?

Spring Cache abstraction chủ yếu mô tả lookup/put/evict; nó **không có nghĩa** mọi policy nâng cao của Caffeine đều được áp dụng với mọi cache manager.

### Gợi ý tích hợp

Nếu muốn dùng `refreshAfterWrite` thật sự, có thể tạo **LoadingCache Caffeine rõ ràng** và inject vào read service, hoặc cấu hình provider adapter phù hợp để Spring CacheManager dùng loading cache với `CacheLoader`. Khi có nhiều cache name, cần xác định loader cho từng loại key, không ép một loader không biết schema vào mọi cache.

**Không đổi tên key hoặc dùng annotation như một bằng chứng kiến trúc đã đủ an toàn.** Phải kiểm tra bằng integration test có refresh threshold, source call counter và behavior khi reload lỗi.

## 33. Kịch bản thực hành: danh mục sản phẩm có độ mới giới hạn

Giả sử:

- 8 Spring Boot replicas, mỗi replica có Caffeine L1 riêng.
- Redis L2 dùng chung, source PostgreSQL.
- 20.000 product key trong mỗi L1, trong đó 2.000 hot key nhận 85% lượt đọc.
- L1 refresh threshold 3 phút, expire-after-write 10 phút.
- Redis TTL 6 phút.
- Source load trung bình 180 ms, p99 800 ms.
- DB chỉ có budget **150 refresh/miss loads/s** ngoài tải nghiệp vụ.
- Cập nhật tên sản phẩm có thể chậm tối đa 30 giây trước khi UI phải hiển thị bản mới.
- Sau khi người dùng sửa một sản phẩm, request GET kế tiếp phải thấy ít nhất revision vừa commit.

### Thiết kế sơ bộ

**L1:** dùng LoadingCache có `refreshAfterWrite(3m)`, `expireAfterWrite(10m)`, maximumSize/weight và executor có giới hạn. Value immutable kèm revision.

**L2:** loader của L1 có thể đọc Redis; không mặc định Redis luôn fresh hoặc còn TTL đủ dài. Chuyển deadline/remaining TTL hoặc điều kiện accept thích hợp, tránh reset tuổi payload cũ một cách vô hạn.

**Source update:** ghi DB commit revision mới; phát invalidation/version event có cơ chế tin cậy tới L2 và các L1. Không trông chờ refresh 3 phút đáp ứng SLO 30 giây.

**Read-your-writes:** response PUT trả min revision; GET kiểm tra revision ở L1/L2 và bypass/đọc nguồn đủ thẩm quyền nếu chưa đạt.

**Load budget:** global QPS dưới 150/s có headroom, per-pod limit, per-tenant quota, timeout/retry có giới hạn và phản hồi khi quá tải.

**Đo:** số request được trả từ L1 trước/sau refresh, source load count, CPU/GC, p95/p99, stale-served, revision mismatch và backlog refresh.

## 34. Bài tập tính toán và quyết định thiết kế

Với kịch bản ở mục 33, hãy trả lời:

1. Vì sao `refreshAfterWrite(3m)` không chứng minh UI nhìn thấy cập nhật DB trong 30 giây?
2. Nếu không có GET cho một key trong 4 phút, entry có chắc đã refresh chưa?
3. Nếu entry cuối cùng được ghi ở `t=0`, không ai đọc, đến `t=11m` mới có request, đường đọc có thể xảy ra thế nào?
4. Nếu refresh được kích hoạt tại `t=3m` và hoàn tất lúc `t=3m+500ms`, mốc expire-after-write thường được hiểu thế nào sau khi ghi bản mới thành công?
5. Nếu source timeout từ phút 3 đến phút 12, có thể tiếp tục trả bản cũ vô hạn không? Yếu tố nào quyết định?
6. Nếu tám replica cùng có 100 refresh task đang chạy, tổng mức concurrency là bao nhiêu? Vì sao có thể nguy hiểm với DB budget?
7. Nếu Caffeine refresh từ Redis L2 đang còn 2 giây TTL nhưng L1 cấp lại 10 phút, có rủi ro gì?
8. Nếu writer commit rev22 khi refresh worker đã load rev21 và worker hoàn tất muộn, bạn bảo vệ thế nào?
9. Nếu `@Cacheable` được gắn trên method nhưng CacheManager tạo manual cache không có loader, liệu annotation có tự kích hoạt refresh-after-write đúng yêu cầu không?
10. Hãy chọn năm metric và ba test quan trọng nhất để chứng minh chính sách đạt hiệu năng **và** correctness.

### Gợi ý đáp án

**1. Source freshness:** refresh threshold là tuổi cache; không có sự kiện DB commit và người dùng có thể nhận bản cũ trong lúc chờ request/reload. Cần invalidation/min revision hoặc nguồn có thẩm quyền.

**2. Không có GET:** không. Entry chỉ đủ điều kiện refresh; có thể chưa có reload nào bắt đầu.

**3. Sau expiry:** entry có thể đã hết hạn, lượt đọc ở phút 11 đi theo cold/miss load hoặc fallback, không có bản cũ hợp lệ để stale-while-refresh theo policy expire-only.

**4. Mốc write mới:** khi reload thành công và publish snapshot mới, tuổi write của entry được tính lại theo lần cập nhật đó. Không lấy phút 0 làm mốc cố định cho mọi refresh trong tương lai.

**5. Lỗi nguồn kéo dài:** chỉ trả bản cũ khi vẫn đáp ứng expiration và freshness contract. Không reset TTL bản cũ mỗi lần refresh failure. Với dữ liệu quan trọng, đọc nguồn/báo lỗi nếu không thể xác minh.

**6. Tổng concurrency:** 8 × 100 = **800 task**, có thể vượt khả năng DB, mặc dù ngân sách 150 loads/s là QPS chứ không trực tiếp là concurrency. Muốn đặt concurrency hợp lý phải dùng latency nguồn và headroom, ví dụ Little’s Law để ước lượng load in-flight; không đồng nhất 150/s với 150 đồng thời.

**7. Multi-tier:** nếu không truyền remaining TTL/source revision, L1 có thể tiếp tục phục vụ payload Redis cũ lâu sau khi Redis hết hạn.

**8. Race:** version/generation fencing và conditional publication ở mọi đường load, kể cả cache trống; min revision trong read path khi có read-your-writes.

**9. Spring integration:** không. Phải dùng một loading cache hoặc adapter/CacheManager hỗ trợ refresh thật, có test trên bean/proxy/provider.

**10. Metrics/test:** refresh attempts/success/fail, DB QPS, p99 API, stale-served age, revision rejects; test fake ticker trước/sau threshold, nguồn lỗi trong lúc entry sắp expire, và update rev22 giữa refresh rev21.

## 35. Runbook khi refreshAfterWrite gây tải hoặc dữ liệu cũ

Khi gặp p99 tăng, DB QPS cao hoặc người dùng báo vẫn thấy dữ liệu trước cập nhật:

1. **Xác nhận cấu hình:** `refreshAfterWrite` có thực nằm trên LoadingCache đang chạy không? TTL nào đang áp dụng?
2. **Phân biệt path:** request đang hit entry cũ, đang chờ miss load, hay trigger refresh?
3. **Xem traffic/age:** nhiều hot key cùng đủ tuổi sau warm-up, deploy hoặc bulk invalidation?
4. **Kiểm tra executor:** active threads, queue, task rejection, starvation và thời gian chờ.
5. **Kiểm tra nguồn:** DB/Redis timeout, read replica lag, QPS, connection pool, circuit breaker.
6. **Kiểm tra source revision:** refresh có đọc và publish bản thấp hơn source không?
7. **Kiểm tra invalidation:** sự kiện commit có tới tất cả JVM, có retry/outbox/resync không?
8. **Kiểm tra TTL nhiều tầng:** Caffeine có đang reset full TTL từ một Redis value sắp expire không?
9. **Kiểm tra heap:** refresh nhiều object lớn có làm tăng allocation/GC và eviction không?
10. **Giảm đỉnh:** giới hạn load, rải hot-key refresh, tạm dừng job chủ động không cần thiết, giữ đường read an toàn.
11. **Không tăng TTL bừa:** có thể cải thiện hit rate nhưng làm sai freshness.
12. **Bổ sung test race:** dùng ticker, controlled Future và fault injection để tái hiện đúng lỗi.

**Không mặc định xóa sạch cache** để “sửa stale”: invalidateAll trên nhiều replica có thể tạo avalanche và làm nguồn vốn đang chậm càng quá tải. Nếu phải xóa phạm vi rộng vì correctness, cần kế hoạch warm-up, backpressure và fallback.

## 36. Những anti-pattern phổ biến

| Anti-pattern | Vì sao sai hoặc rủi ro | Cách thay thế |
| --- | --- | --- |
| “refreshAfterWrite = cron 5 phút” | Key lạnh không tự reload chỉ vì đạt ngưỡng | Hiểu access-triggered; job riêng nếu cần |
| Chỉ có refresh, không có giới hạn stale | Refresh fail có thể để bản cũ được dùng quá lâu | Expiry + source revision/freshness policy |
| `T_r >= T_e` rồi mong refresh nền tránh miss | Entry có thể expire trước khi có cửa sổ refresh | Chọn ngưỡng có ý nghĩa và test |
| Dùng `expireAfterAccess` như refresh | Lượt đọc gia hạn idle chứ không tải DB | Dùng refresh-after-write với loader |
| Refresh mỗi key ở mọi JVM bằng cùng cron | N lần load trùng và bão DB | Coordinator/sharding + QPS budget |
| Executor không giới hạn | Tăng backlog, threads và memory | Bounded executor/queue, timeout |
| Shared Future gắn timeout caller trực tiếp | Một request có thể làm hỏng Future chung | Dependent caller view, lifecycle riêng |
| Ghi đè value không so revision | Reload cũ có thể ghi lùi dữ liệu | Version/generation fencing |
| Tin rằng Caffeine thread-safe = DB consistent | Container không biết transaction nguồn | Invalidation/version/read validation |
| Cache lỗi nguồn thành NOT_FOUND | Lỗi tạm bị giữ thành 404 sai | Error type riêng, negative cache có kiểm chứng |
| Reset full TTL khi refresh L1 từ Redis | Kéo dài tuổi bản cũ qua nhiều tầng | Remaining TTL/deadline + source revision |
| Chỉ dùng Caffeine stats để đo freshness | Stats không biết source commit | Instrument revision mismatch/stale-served |
| Thêm `@Cacheable` và giả định refresh có sẵn | Provider có thể là manual cache | Kiểm tra LoadingCache/CacheLoader và integration |
| Dùng `Thread.sleep` để test thời gian | Test chậm, dễ flaky | Fake Ticker và controlled loader |
| Tăng TTL để giảm DB load bất chấp nghiệp vụ | Che miss nhưng kéo dài stale | Load budgeting + đúng freshness contract |

## 37. Checklist nghiệm thu refresh và expiry

- [ ] Hiểu refresh threshold không phải một lịch chạy tự động cho mọi key.
- [ ] Có LoadingCache/AsyncLoadingCache và loader thực sự cho policy refresh.
- [ ] `T_r < T_e` khi muốn có cửa sổ stale-while-refresh trước expiry.
- [ ] Xác định hành vi của request trước/sau refresh threshold và expiry.
- [ ] Không nhầm `expireAfterAccess` với nạp bản mới từ source.
- [ ] Entry lạnh không bị refresh vô ích nếu không có scheduler riêng.
- [ ] Loader/refresh executor được giới hạn concurrency/queue và có timeout.
- [ ] Một hot key không tạo nhiều load trùng theo semantics provider đã test.
- [ ] Nhiều key đến tuổi refresh không làm DB vượt global QPS budget.
- [ ] Có retry/backoff/jitter và circuit breaker khi source chậm hoặc lỗi.
- [ ] Không gia hạn TTL cho giá trị cũ khi refresh thất bại.
- [ ] Snapshot và cache key immutable, đủ tenant/locale/schema.
- [ ] Mọi đường populate có revision/generation guard khi cần.
- [ ] Có test race giữa refresh, invalidate, writer commit và read replica lag.
- [ ] Có policy cho NOT_FOUND, CREATE, DELETE và negative cache.
- [ ] Caffeine L1 và Redis L2 không cấp lại tuổi bản cũ vượt hợp đồng.
- [ ] Có invalidation/event và read-your-writes riêng, không trông chờ refresh.
- [ ] Spring CacheManager/provider, annotation, proxy và cache name được test.
- [ ] Có metrics refresh attempted/success/failure, queue, source QPS, hit/miss.
- [ ] Có metrics stale-served/revision mismatch, latency p95/p99 và heap/GC.
- [ ] Test thời gian dùng fake ticker, test async dùng Future/latch điều khiển.
- [ ] Có runbook khi refresh storm, source timeout, stale event và eviction storm.

## Kết luận

**`refreshAfterWrite` giúp Caffeine nạp lại dữ liệu của một entry đang được sử dụng mà không nhất thiết buộc request phải đợi nguồn như khi cache miss.** Entry đủ tuổi refresh không tự được nạp lại cho tới khi có trigger theo semantics của loading cache; trong khi đó, `expireAfterWrite` xác định một ranh giới độc lập để entry không còn là cache hit hợp lệ, còn `expireAfterAccess` chỉ liên quan thời gian nhàn rỗi.

Kết hợp refresh và expiry đúng cách giúp giảm độ trễ trên hot key, nhưng **không tự bảo đảm độ mới sau DB commit, không tự giới hạn tải refresh của nhiều key và không đồng bộ các JVM**. Trong DATA_CACHING, một thiết kế an toàn cần thêm immutable snapshot, source revision/generation, invalidation, bounded executor/QPS, TTL nhiều tầng có ý nghĩa và đo lường stale/latency end-to-end. Nhờ đó có thể giảm tải nguồn và giữ cache hiệu quả mà vẫn bảo vệ tính đúng đắn, độ mới và dung lượng.
