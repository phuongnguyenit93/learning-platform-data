# Thiết kế giới hạn dung lượng và dọn mục hết hạn

## Mục tiêu học tập

Trong chương **Cache trong JVM** của module **DATA_CACHING**, bài học này tập trung vào **cách giữ cache tại chỗ (in-process cache) có dung lượng hữu hạn và vòng đời entry được kiểm soát**. Một cache trong JVM có thể giảm độ trễ so với gọi Redis, database hay API nguồn, nhưng không thể tăng vô hạn: cache tranh heap với request, đối tượng ứng dụng, thread stack và hoạt động garbage collection (GC).

Sau bài học, bạn có thể:

- Phân biệt **eviction vì vượt dung lượng**, **expiration vì hết thời hạn**, **invalidation do nghiệp vụ**, và **GC thu hồi đối tượng**.
- Chọn `maximumSize` hoặc `maximumWeight` trong **Caffeine** theo số entry, kích thước value, độ lệch hot set và ngân sách heap.
- Chọn đúng `expireAfterWrite`, `expireAfterAccess` hoặc `expireAfter(Expiry)` khi mỗi entry cần thời hạn khác nhau.
- Hiểu **hết hạn về logic** khác **dọn vật lý khỏi cấu trúc cache**, cũng như tác dụng và giới hạn của cơ chế bảo trì, `Scheduler` và `Cache.cleanUp()`.
- Thiết kế value bất biến, ước lượng trọng số, negative caching, loại bỏ stale data và tránh kéo dài độ mới ngoài SLA.
- Dùng **Caffeine**, Java và **Spring Cache** trong hệ thống có nhiều instance; biết khi nào phối hợp với **Redis** làm L2.
- Đo cache size, weight, hit/miss, eviction, expiration, heap, GC, p95/p99 và tải nguồn để chọn cấu hình dựa trên dữ liệu.
- Kiểm thử hết hạn/eviction bằng **Ticker giả lập** và kiểm tra các race giữa đọc, nạp, invalidation và refresh.

## 1. Vì sao cache JVM cần cả giới hạn dung lượng lẫn thời hạn?

Giả sử dịch vụ catalog lưu thông tin sản phẩm vào một `HashMap<String, Product>` để tránh gọi database. Nếu ứng dụng đọc hàng triệu SKU khác nhau, map chỉ tăng mà không có giới hạn. Sau một thời gian, hệ thống có thể gặp:

- Heap tăng nhanh, GC phải duyệt và quản lý nhiều đối tượng còn sống.
- Allocation pressure và độ trễ p95/p99 xấu; khi memory không đủ có thể xảy ra `OutOfMemoryError`.
- Những item được đọc một lần vẫn chiếm chỗ của item nóng.
- Giá hoặc trạng thái sản phẩm cũ tiếp tục nằm trong map dù nguồn đã thay đổi.
- Rolling deployment tạo thêm bản sao cache tại mỗi pod, làm tổng lượng RAM tiêu thụ tăng.

Một thiết kế tối thiểu phải trả lời **hai câu hỏi độc lập**:

1. **Dung lượng:** cache được giữ tối đa bao nhiêu entry hoặc bao nhiêu đơn vị trọng số?
2. **Thời hạn:** một entry đủ điều kiện phục vụ tới khi nào?

```mermaid
flowchart TD
    A[Request lookup key] --> B{Entry tồn tại và còn hợp lệ?}
    B -->|Có| C[Trả value từ JVM]
    B -->|Không| D[Cache miss]
    D --> E[Điều phối loader và gọi nguồn]
    E --> F{Kết quả có được cache?}
    F -->|Không| G[Trả trực tiếp]
    F -->|Có| H[Ghi entry có giới hạn và chính sách thời hạn]
    H --> I{Áp lực capacity hoặc entry hết hạn?}
    I -->|Có| J[Evict/expire và bảo trì cache]
    I -->|Không| K[Giữ để phục vụ lần đọc sau]
```

**Capacity policy không bảo đảm độ mới**; **TTL không bảo đảm dung lượng**. Một cache có TTL 5 phút vẫn có thể tích lũy hàng triệu entry trong 5 phút đầu. Một cache giới hạn 10.000 entry vẫn có thể giữ thông tin sai suốt nhiều giờ nếu không expire/invalidate.

## 2. Định nghĩa: eviction, expiration, invalidation và GC

| Thuật ngữ | Khi nào xảy ra? | Tác động và lưu ý |
| --- | --- | --- |
| **Eviction theo capacity** | Cache vượt giới hạn kích thước/trọng số | Một số entry bị đẩy ra dù chưa hết TTL |
| **Expiration** | Entry vượt thời hạn kể từ lần ghi/truy cập theo chính sách | Entry không còn hợp lệ để trả từ cache; thu hồi vật lý có thể diễn ra sau |
| **Explicit invalidation** | Ứng dụng gọi `invalidate(key)`/`invalidateAll()` do sự kiện nghiệp vụ | Có thể loại entry còn TTL nhưng không còn đúng |
| **Replacement** | Value cùng key được thay bằng value khác | Value cũ không còn là bản hiện hành; không nhất thiết là eviction vì thiếu RAM |
| **GC collection** | JVM thu hồi đối tượng không còn tham chiếu mạnh; hoặc cache dùng reference policy đặc biệt | Không đồng nghĩa entry đã hết hạn theo nghiệp vụ |
| **Refresh** | Ứng dụng tải lại value theo chính sách làm mới | Không phải xóa entry bằng expiration; có thể tiếp tục phục vụ value cũ theo hợp đồng |

Trong Caffeine, `RemovalCause` giúp phân loại ví dụ `SIZE`, `EXPIRED`, `EXPLICIT`, `REPLACED` và `COLLECTED`. Không gọi mọi lần một entry biến mất là “eviction do thiếu dung lượng”.

**Một entry có thể bị loại vì nhiều lý do tiềm năng**; cách Caffeine gán removal cause và thời điểm thông báo tùy hoạt động thực tế. Chỉ số `evictionCount` của provider cần được hiểu theo ngữ nghĩa provider, không mặc nhiên tương đương “số entry bị loại do SIZE”.

### 2.1. Điểm khác biệt giữa hết hạn logic và thu hồi vật lý

Giả sử entry có `expireAfterWrite(60s)` và không được truy cập sau khi viết:

```text
T0     put(K, V)
T+60s  K đã hết thời hạn phục vụ theo chính sách
T+70s  không có request, bộ nhớ có thể vẫn đang giữ entry chờ maintenance
T+80s  lần get(K) -> MISS; maintenance có thể dọn entry
```

Một cache như Caffeine có thể **không quét toàn bộ entry liên tục từng mili giây** chỉ để loại đúng thời điểm TTL. Caffeine thực hiện maintenance trong hoạt động cache và có thể kết hợp scheduler tùy cấu hình.

**Kết luận:** “request mới không nhận value hết hạn” là mục tiêu tính đúng đắn của lookup, còn “RAM được giải phóng đúng giây thứ 60” là một yêu cầu khác và khó hơn. Nếu ứng dụng cần dọn vật lý tương đối kịp thời khi traffic thấp, phải xem cấu hình scheduling/maintenance, nhưng không nên hứa thời điểm dọn tuyệt đối.

## 3. Cache trong JVM chiếm bộ nhớ ra sao?

Một entry Caffeine không chỉ là `key.length + value.length`. Một đối tượng được giữ trong heap thường có:

- Object header, alignment, key object, value object và chuỗi các object mà chúng tham chiếu.
- Metadata/nodes của cache, liên kết quản lý eviction và expiration.
- Kích thước chuỗi, mảng, collection, cache wrapper, thông tin version/timestamp.
- Các value bị chia sẻ hoặc dùng chung reference; không thể đơn giản cộng mọi reference như những bản sao riêng.
- Phần overhead tạm thời khi loader, serialize và response đang chạy.

Ví dụ sơ bộ:

```text
50.000 entries × 2 KiB ước lượng payload = 100.000 KiB
                                      ≈ 97,7 MiB payload
```

**Đó mới chỉ là payload ước lượng.** Bộ nhớ heap thực có thể cao hơn đáng kể; cần đo trên JVM và workload thật. Nếu value là graph object lớn, có thể còn nhiều reference khác nhau cùng giữ object mà không dễ phân bổ chi phí.

### 3.1. Cần tách cache budget khỏi toàn bộ JVM heap

Giả sử ứng dụng có `-Xmx=1 GiB`. Không nên đặt cache payload budget bằng cả 1 GiB rồi cho rằng heap vẫn an toàn. Heap còn cần:

- Đối tượng request/response, JSON serialization, business data tạm thời.
- Thread-local objects, kết quả database, DTO, query builder, collections.
- Bộ nhớ và overhead của chính cấu trúc cache.
- Headroom cho tải đột biến và GC.

Ngoài heap còn có metaspace, direct buffers, thread stacks và native memory. `-Xmx` không phải tổng memory container. Khi chạy Kubernetes, **container memory limit** và hành vi JVM memory cần được xem cùng nhau.

### 3.2. Định nghĩa ngân sách vận hành

Một chính sách có thể bắt đầu bằng:

```text
JVM max heap:          1.024 MiB
Cache entry budget:      128 MiB payload ước lượng
Headroom / app objects: phần còn lại, theo đo đạc
```

128 MiB chỉ là **ví dụ ngân sách ban đầu**, không phải giá trị khuyến nghị chung. Mỗi service phải thử tải thực tế, theo dõi used heap, live set, GC pause, allocation và RSS để điều chỉnh.

## 4. Caffeine `maximumSize`: giới hạn theo số entry

Với value có kích thước tương đối đồng đều, Caffeine `maximumSize` là điểm khởi đầu dễ quản lý:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<String, ProductSnapshot> productCache =
        Caffeine.newBuilder()
                .maximumSize(20_000)
                .expireAfterWrite(Duration.ofMinutes(5))
                .recordStats()
                .build();
```

`maximumSize(20_000)` chỉ ra **mục tiêu dung lượng xấp xỉ 20.000 entry**. Caffeine dùng chính sách eviction để ưu tiên giữ các entry có giá trị theo lịch sử truy cập; không nên suy nó là FIFO tuyệt đối hoặc thuật toán LRU đơn giản.

### 4.1. Khi nào chọn `maximumSize`?

- Entry có giá trị/đồ thị đối tượng tương đương nhau.
- Workload chứa nhiều key, cần ngăn map tăng vô hạn.
- Khó ước lượng trọng số hợp lý cho từng value.
- Mục tiêu trước mắt là cải thiện hit rate/GC mà không cần budget byte tuyệt đối.

### 4.2. Giới hạn của count-based capacity

Nếu entry A chỉ chứa chuỗi 100 byte, còn entry B chứa danh sách 500 KiB, cả hai đều tính **một entry**. Vì vậy giới hạn 20.000 entry **không nói heap dùng bao nhiêu MiB**.

Một số dấu hiệu nên cân nhắc trọng số:

- Kích thước JSON/deserialized object biến thiên theo SKU hoặc tenant.
- Query result chứa số item khác nhau rất lớn.
- Có value giữ ảnh, collection dài hoặc cây object phức tạp.
- Một số key rất nặng làm heap tăng dù `estimatedSize()` vẫn thấp.

### 4.3. Size giới hạn không phải hard limit tuyệt đối tại mọi nanosecond

Caffeine có maintenance và xử lý bất đồng bộ ở một số hoạt động, nên `estimatedSize()` là **ước lượng hiện tại**, có thể chưa phản ánh mọi eviction/expiration pending. Không thiết kế business logic đòi `estimatedSize() <= maximumSize` tại mọi thời điểm đồng thời theo độ chính xác tuyệt đối.

Trong benchmark, dùng số liệu sau khi hệ thống ổn định và cân nhắc `cleanUp()` trong test; không so count thoáng qua với ngưỡng để kết luận cache hỏng.

## 5. Caffeine `maximumWeight` và `weigher`: giới hạn theo chi phí entry

Khi value có kích thước khác nhau, có thể chọn **trọng số** (*weight*) được ứng dụng định nghĩa.

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<String, ProductSnapshot> weightedCache =
        Caffeine.newBuilder()
                .maximumWeight(64L * 1024 * 1024)
                .weigher((String key, ProductSnapshot value) ->
                        value.estimatedBytes())
                .expireAfterWrite(Duration.ofMinutes(3))
                .recordStats()
                .build();
```

Ở đây `ProductSnapshot.estimatedBytes()` là phương thức **giả định do ứng dụng triển khai**, trả `int` không âm cho mỗi value, ví dụ tổng chi phí ước lượng của key/value cần giữ. `64L × 1024 × 1024` là **64 MiB đơn vị trọng số** nếu người viết weigher quy ước **1 weight unit = 1 byte**.

**Quan trọng:** `maximumWeight` không tự đo heap; nó chỉ giới hạn **tổng các trọng số ứng dụng cung cấp**. Nếu `estimatedBytes()` đánh giá thấp overhead hoặc bỏ sót graph objects, mức heap dùng thực có thể vượt 64 MiB rất nhiều.

### 5.1. Trọng số cần có tính chất gì?

Một hàm weigher hợp lý nên:

- **Nhanh và ổn định:** tránh serialize JSON hoàn chỉnh hoặc traverse graph đắt mỗi lần cần tính weight.
- **Có ý nghĩa tương quan với memory pressure:** dùng ước lượng bytes/độ dài collection/độ phức tạp value khi phù hợp.
- **Không âm, trong miền `int` hợp lệ:** Caffeine `weigher` trả về `int`; chính sách phải xác thực dữ liệu.
- **Phản ánh đối tượng bất biến:** không âm thầm tăng size của value sau khi cache đã ghi mà không cập nhật entry.
- **Nhất quán giữa nhóm value:** cùng đơn vị và cùng phương pháp đo.

Ví dụ mô hình đơn giản:

```text
weight(ProductSnapshot)
    ≈ fixed overhead
     + estimated bytes of sku/title/description
     + estimated bytes of nested collections
```

Có thể lưu `estimatedBytes` ngay khi xây value để không phải tính lại mọi lần cache đọc. Đo với heap profiler để hiệu chỉnh hệ số, vì bytes serialize không bằng bytes trong heap.

### 5.2. Trọng số không tự cập nhật khi mutate value

Giả sử `value.items` là một `ArrayList` và sau `cache.put` ứng dụng thêm 10.000 item vào list **ngay trên cùng object**. Cache không thể biết graph object đã phình to để tính lại weight.

Do đó:

- Dùng immutable record/value nếu có thể.
- Khi value thay đổi, tạo object mới và `put` lại để cache cân lại.
- Không chia sẻ collection mutable giữa cache và request nếu mutation làm sai tính đúng đắn hoặc memory budget.

### 5.3. `maximumSize` và `maximumWeight` không phải hai limit cộng dồn tùy ý

Trong một Caffeine builder, `maximumSize` và `maximumWeight` là **hai lựa chọn capacity tương ứng**, không thể đơn giản cấu hình cả hai rồi kỳ vọng provider áp **đồng thời** một trần count và một trần byte.

Nếu cần giới hạn “mỗi entry không quá 1 MiB” và “tổng cache khoảng 64 MiB”, có thể:

1. Kiểm tra kích thước value ở **admission layer**; value quá lớn không đưa vào cache.
2. Dùng `maximumWeight` + `weigher` cho tổng weight.
3. Nếu cần giới hạn số key riêng, quản lý qua workload admission/kiến trúc hoặc chọn chính sách khác, không ép builder thành hai limit không hỗ trợ.

### 5.4. Value quá lớn và cache pollution

Một query result vài MiB được đọc một lần có thể đẩy ra nhiều entry nhỏ rất nóng. Nên cân nhắc:

- Không cache result vượt size threshold.
- Giới hạn page size và payload.
- Chỉ cache hot query/aggregate có lợi ích đo được.
- Tách cache name có profile kích thước/TTL khác nhau.
- Với value lớn ít đọc, trả trực tiếp hoặc cache ở tầng phù hợp hơn (ví dụ Redis L2) nếu đáp ứng nghiệp vụ.

**Capacity planning phải xét chi phí mỗi entry lẫn tần suất tái sử dụng**.

## 6. `expireAfterWrite`: giới hạn tuổi kể từ lần ghi

`expireAfterWrite(Duration.ofMinutes(5))` đặt tuổi tối đa dựa trên **lần tạo hoặc ghi/thay thế entry theo chính sách**. Các lượt **đọc** thông thường không kéo dài thời điểm hết hạn này.

```text
T0    PUT K = v41
T+4m  GET K -> HIT
T+5m  Entry không còn hợp lệ theo expireAfterWrite
T+6m  GET K -> MISS, loader có thể tải lại
```

Phù hợp khi:

- Muốn giới hạn mức độ cũ tối đa của dữ liệu cache-aside theo một khoảng cố định từ lần ghi.
- Dữ liệu được truy cập liên tục nhưng vẫn phải được tải lại theo chu kỳ.
- Một hot key không nên sống mãi chỉ nhờ được đọc nhiều lần.

### 6.1. TTL kể từ ghi cache không phải freshness kể từ commit nguồn

Nếu L2 Redis đang giữ data tạo từ 4 phút trước, ứng dụng lấy L2 và ghi mới vào L1 `expireAfterWrite(5m)`, L1 sẽ bắt đầu tuổi 5 phút **từ lúc populate L1**, không tự biết data nguồn đã cũ 4 phút.

Với yêu cầu “nguồn được phép cũ tối đa 5 phút”, cần mang theo `sourceUpdatedAt`, `cachedAtOrigin`, `expiresAt` hoặc metadata tương đương, rồi đặt TTL còn lại phù hợp:

```text
Hard source freshness deadline = lúc dữ liệu nguồn được xác nhận + 5 phút
Remaining lifetime tại L1       = max(0, deadline - currentTime)
```

Dùng thời gian/timestamp từ nguồn đáng tin và chính sách xử lý clock skew; `cachedAt` của L1 không nên làm mới **tuổi dữ liệu nguồn** một cách vô ý.

### 6.2. TTL không thay sự kiện invalidation

Khi thay đổi quyền, giá hoặc tồn kho cần hiển thị sớm hơn TTL, sự kiện nguồn vẫn có thể phải vô hiệu hóa cache ngay. `expireAfterWrite(5m)` chỉ giới hạn một cửa sổ stale do cache tự hết hạn, không phải một transaction bảo đảm mọi reader thấy thay đổi sau commit.

## 7. `expireAfterAccess`: loại entry không còn được dùng

`expireAfterAccess(Duration.ofMinutes(2))` loại entry nếu trong khoảng thời gian đó không có thao tác truy cập phù hợp làm gia hạn thời hạn.

```text
T0    PUT K
T+1m  GET K -> HIT; thời gian idle được đặt lại
T+2m  GET K -> HIT; thời gian idle được đặt lại
T+4m+  nếu quá 2 phút không truy cập: K hết hạn
```

Phù hợp để giải phóng các entry **không còn được dùng**, nhất là cache có nhiều key hiếm khi đọc.

**Rủi ro:** một hot key được đọc liên tục có thể được giữ rất lâu khi chỉ dùng `expireAfterAccess`, dù dữ liệu nguồn đã đổi. Không coi access-based expiration là hard freshness deadline.

### 7.1. Kết hợp write-based và access-based expiration

Trong một cache, có thể cấu hình cả hai:

```java
Cache<String, ProductSnapshot> cache = Caffeine.newBuilder()
        .maximumSize(10_000)
        .expireAfterWrite(Duration.ofMinutes(5))
        .expireAfterAccess(Duration.ofMinutes(2))
        .build();
```

Ý nghĩa thực tế: entry hết hạn khi **một trong các điều kiện được kích hoạt**. Có thể hiểu sơ bộ deadline hiệu lực là mốc sớm hơn giữa “quá tuổi từ ghi” và “quá lâu không truy cập”.

Ví dụ:

- Hot key được đọc mỗi phút vẫn **không vượt tuổi write-based 5 phút** trừ khi có write/refresh đúng semantics.
- Cold key không được dùng trong 2 phút sẽ bị coi hết hạn sớm hơn 5 phút.
- Trường hợp thay value/refresh và chính xác cách cập nhật clock phụ thuộc API/cấu hình; phải kiểm thử hành vi của phiên bản Caffeine đang dùng.

### 7.2. Chọn expiration theo loại dữ liệu

| Loại cache | Chính sách nên cân nhắc | Lý do |
| --- | --- | --- |
| Dữ liệu sản phẩm biến động | `expireAfterWrite` + invalidation | Giới hạn tuổi kể từ ghi |
| Metadata ít đổi, nhiều key hiếm đọc | `expireAfterAccess`, có thể kèm write TTL | Thu hồi entry idle |
| Session/authorization snapshot | Hard deadline và invalidation đúng phạm vi | Không cho đọc kéo dài stale vì activity |
| Query search/aggregation | TTL theo độ cũ index/query và capacity | Query biến thể lớn, dễ churn |
| Negative cache NOT_FOUND | TTL ngắn hơn positive, invalidation khi CREATE | Không che resource vừa xuất hiện |
| Kết quả giá theo giao dịch | Version/source contract, có thể bỏ cache tại quyết định | TTL không thay kiểm tra tại nguồn |

## 8. Thời hạn khác nhau theo từng entry: `expireAfter(Expiry)`

Nếu kết quả FOUND được phép cache 5 phút nhưng NOT_FOUND chỉ 20 giây, một TTL chung có thể không phù hợp. Caffeine hỗ trợ chính sách **variable expiration** thông qua `Expiry`.

Ví dụ rút gọn với cache value nghiệp vụ `LookupResult` có hàm `notFound()`:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.Expiry;
import java.util.concurrent.TimeUnit;

Cache<String, LookupResult> cache = Caffeine.newBuilder()
        .maximumSize(10_000)
        .expireAfter(new Expiry<String, LookupResult>() {
            @Override
            public long expireAfterCreate(
                    String key, LookupResult value, long currentTime) {
                return value.notFound()
                        ? TimeUnit.SECONDS.toNanos(20)
                        : TimeUnit.MINUTES.toNanos(5);
            }

            @Override
            public long expireAfterUpdate(
                    String key, LookupResult value,
                    long currentTime, long currentDuration) {
                return value.notFound()
                        ? TimeUnit.SECONDS.toNanos(20)
                        : TimeUnit.MINUTES.toNanos(5);
            }

            @Override
            public long expireAfterRead(
                    String key, LookupResult value,
                    long currentTime, long currentDuration) {
                return currentDuration; // Không gia hạn chỉ vì đọc.
            }
        })
        .build();
```

`LookupResult` là kiểu giả định không-null, biểu diễn FOUND hoặc NOT_FOUND. Với Caffeine, một mapping function trả `null` không lưu negative entry; cần wrapper hợp lệ nếu muốn negative caching.

### 8.1. Ý nghĩa của ba callback

| Callback | Khi nào dùng | Quyết định thời hạn |
| --- | --- | --- |
| `expireAfterCreate` | Lần đưa entry mới vào cache | TTL ban đầu theo value |
| `expireAfterUpdate` | Value được cập nhật | TTL sau cập nhật, có thể thay đổi theo trạng thái |
| `expireAfterRead` | Entry được truy cập | Thời hạn còn lại sau access; có thể giữ nguyên hoặc điều chỉnh |

`currentDuration` được biểu diễn theo **nanoseconds**, không phải milliseconds. Tùy callback, đó là thời gian còn lại theo cách Caffeine biểu diễn tại thời điểm đó; hãy đọc hợp đồng API đúng phiên bản và viết test fake ticker.

**Không gọi network/database trong `Expiry` callback.** Một expiry policy nên nhanh, không block và có kết quả nhất quán từ value/metadata đã có.

### 8.2. Chính sách expiry theo deadline nghiệp vụ

Ví dụ giá khuyến mãi có `promotionEndsAt`. Hệ thống có thể tính phần thời gian còn lại tới deadline, rồi chọn thời hạn cache:

```text
Effective TTL = min(
    configuredCacheTTL,
    max(0, promotionEndsAt - currentWallTime)
)
```

Nhưng cần chú ý:

- Clock trên pod có thể lệch; xác định nguồn thời gian đáng tin.
- TTL 0 nghĩa là không nên phục vụ giá trị vượt deadline; có thể bỏ qua cache.
- Nếu một phần payload được dùng sau deadline bởi một request đã lấy value trước đó, **expiration không thể thu hồi một object đã được giao cho caller**.
- Khi quyền truy cập, điều kiện giao dịch hoặc chương trình khuyến mãi có yêu cầu mạnh, phải kiểm tra tại nguồn phù hợp ở bước quyết định.

Caffeine `Expiry` là **công cụ quản lý vòng đời cache**, không phải công cụ bảo đảm transaction nghiệp vụ.

## 9. Dọn mục hết hạn: lazy maintenance và tính đúng đắn khi đọc

Một ngộ nhận phổ biến: “TTL 60 giây nghĩa là sau 60 giây, RAM phải giảm ngay tức khắc”. Thực tế Caffeine tối ưu hoạt động đọc/ghi và dùng bảo trì để dọn các entry đã không còn hữu ích.

### 9.1. Hết hạn về logic

Nếu entry đã vượt hạn:

- Một lần lookup mới không nên coi nó là **HIT còn hiệu lực**.
- Khi thích hợp, lần lookup có thể nạp giá trị mới qua loader.
- Value đã được trả trước đó có thể vẫn còn trong code của caller; cache không thể ép mọi caller ngừng sử dụng object đã nhận.

### 9.2. Dọn vật lý trong maintenance

Các entry hết hạn có thể còn chiếm chỗ trong cấu trúc cache **cho đến khi có hoạt động bảo trì phù hợp**. Maintenance thường được thúc đẩy bởi các thao tác cache và có thể kết hợp scheduling tùy cấu hình.

Điều này có nghĩa:

- Ứng dụng ít traffic có thể chưa thấy `estimatedSize()` hoặc used heap giảm đúng vào thời điểm TTL.
- Một lần `getIfPresent(key)` có thể trả MISS ngay cả khi quá trình dọn vật lý còn đang chờ.
- Caffeine không phải cron job quét toàn cache liên tục theo mỗi entry.
- Những benchmark so cache size ngay sau khi fake time nhảy cần biết khi nào gọi `cleanUp()` để xử lý maintenance.

### 9.3. Vì sao không gọi `cleanUp()` ở mọi request?

`Cache.cleanUp()` yêu cầu cache thực hiện các công việc bảo trì đang chờ. Nếu gọi cưỡng bức trên mọi request hot path:

- Tăng CPU và tranh chấp không cần thiết.
- Có thể làm p95/p99 xấu mà không tăng tính đúng đắn của lookup.
- Khi workload lớn, tạo thêm công việc không tương xứng.

Sử dụng `cleanUp()` thường hữu ích cho **test, quan sát và những tình huống vận hành đặc biệt**. Để dọn tương đối kịp thời trong ứng dụng ít traffic, ưu tiên cấu hình scheduler/maintenance phù hợp thay vì tự quét cache liên tục.

## 10. `Scheduler`: dọn tương đối kịp thời khi traffic thấp

Caffeine có thể dùng scheduler để hỗ trợ expiration maintenance ngay cả khi cache ít thao tác. Với runtime có hỗ trợ:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.Scheduler;
import java.time.Duration;

Cache<String, ProductSnapshot> cache = Caffeine.newBuilder()
        .maximumSize(10_000)
        .expireAfterWrite(Duration.ofMinutes(5))
        .scheduler(Scheduler.systemScheduler())
        .build();
```

`Scheduler.systemScheduler()` dựa trên khả năng scheduling của Java runtime tương ứng; cần xác nhận version Caffeine/JDK trong dự án. Nếu scheduler không khả dụng hoặc không được cấu hình, maintenance vẫn có thể xảy ra theo hoạt động cache.

### 10.1. Scheduler mang lại điều gì?

- Hỗ trợ **đẩy tiến độ xử lý expired entries** khi có ít lượt đọc/ghi.
- Giúp kiểm soát lượng memory giữ bởi entry đã hết hạn.
- Giảm sự lệ thuộc vào việc “đợi có request mới thì mới dọn”.

### 10.2. Scheduler không hứa điều gì?

- Không hứa thu hồi RAM chính xác tại từng nanosecond ở mốc TTL.
- Không bảo đảm ứng dụng đã phát sự kiện invalidation tới mọi instance.
- Không thay đổi logic “source đã được cập nhật nhưng cache còn TTL”.
- Không đảm bảo mọi object từng nằm trong entry lập tức được GC; vẫn có thể có reference từ request hoặc nơi khác.
- Không biến expiry thành một **hard real-time timer**.

Nếu deadline có tính pháp lý/kinh doanh bắt buộc, **đường đọc/ra quyết định** cần kiểm tra deadline/version đúng phạm vi; scheduler chỉ hỗ trợ tối ưu memory lifecycle.

### 10.3. Khi nào cần scheduler?

Cân nhắc nếu:

- Cache có nhiều key được populate một lần rồi ít được truy cập lại.
- Pod tồn tại dài, memory budget chặt, lượng expired entry có thể còn cao.
- Ưu tiên tránh retained expired entries trong workload ít request.
- Đã đo được khoảng chênh giữa logical expiry và physical cleanup đáng kể.

Nếu cache rất nóng và maintenance đã đủ thường xuyên, scheduler có thể không mang lợi ích rõ rệt; phải đo overhead.

## 11. Removal listener: quan sát đúng nguyên nhân loại entry

Caffeine có thể gắn `removalListener` để nhận thông báo khi entry được loại/thay thế:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.RemovalCause;
import java.time.Duration;

Cache<String, ProductSnapshot> cache = Caffeine.newBuilder()
        .maximumSize(10_000)
        .expireAfterWrite(Duration.ofMinutes(5))
        .removalListener(
                (String key, ProductSnapshot value, RemovalCause cause) -> {
                    if (cause != null) {
                        removalMetrics.increment(cause.name());
                    }
                })
        .recordStats()
        .build();
```

`removalMetrics` là helper giả định của ứng dụng; trong hệ thật nên gửi counter/telemetry bằng mã **rất nhẹ**.

### 11.1. Các loại nguyên nhân thường thấy

| Removal cause | Cách hiểu |
| --- | --- |
| `SIZE` | Entry bị loại vì chính sách capacity |
| `EXPIRED` | Entry hết hạn theo expiration policy |
| `EXPLICIT` | Ứng dụng chủ động invalidation |
| `REPLACED` | Entry cũ được thay bằng value khác cho cùng key |
| `COLLECTED` | Reference policy cho phép đối tượng bị GC thu hồi |

Thời điểm thông báo và cơ chế thực thi listener (có thể bất đồng bộ qua executor tùy loại listener/configuration) không phải một transaction đồng bộ với source.

**Không sử dụng removal listener làm cơ chế duy nhất cho nghiệp vụ quan trọng**, ví dụ “khi cache expired thì xóa bản ghi database”, “bắt buộc gửi email đúng một lần” hoặc “commit event invalidation phân tán”. Callback có thể đến trễ hoặc không được chạy nếu process crash.

### 11.2. Listener phải tránh block

- Không gọi database/HTTP API từ listener của cache nóng.
- Không thực hiện serialize payload lớn hoặc ghi log đầy đủ key/value.
- Không tạo metric label `key=...` cardinality cao.
- Không giữ reference tới value đã bị loại trong queue/log dài hạn.
- Kiểm tra chính sách executor/backpressure nếu listener phát nhiều sự kiện khi evict/expire hàng loạt.

Muốn xác định số loại bỏ do capacity, ưu tiên counter theo `RemovalCause.SIZE` và kết hợp `CacheStats`, size/weight, heap; không chỉ dựa vào một giá trị `evictionCount`.

## 12. `weakKeys`, `weakValues` và `softValues` có thay capacity limit không?

Caffeine hỗ trợ một số chính sách **reference-based eviction**. Chúng liên quan tới việc GC còn giữ đối tượng mạnh hay không, nhưng không thay thế được một ngân sách capacity có thể dự đoán.

### 12.1. Weak references

Nếu value được giữ qua weak reference và không còn strong reference ở nơi khác, GC có thể thu hồi value; cache sẽ không trả value đó ở một lookup sau khi bị thu hồi.

Giới hạn:

- Thời điểm GC không tương đương TTL hay độ mới nghiệp vụ.
- Entry có thể biến mất dù chưa hết thời hạn do không còn strong reference.
- Cần hiểu semantics equality/identity của key với weak references và ảnh hưởng tới key lookup.
- Không phù hợp khi ứng dụng cần cache hit ổn định và dễ dự đoán.

### 12.2. Soft references

Soft reference có thể chịu tác động của memory pressure/GC, nhưng không tạo một hạn mức byte xác định hoặc chính sách eviction dự đoán được. Dùng nó thay `maximumSize/maximumWeight` để “để JVM tự lo bộ nhớ” thường làm latency/hit rate khó ổn định.

**Lựa chọn mặc định dễ vận hành hơn:** capacity limit rõ ràng, expiry/invalidation rõ ràng, quan sát heap/GC và điều chỉnh budget. Chỉ dùng reference policy nếu có lý do, kiểm thử và hiểu tác động đến identity/hit rate.

## 13. Refresh khác expiration: đừng kéo dài giá trị cũ vô hạn

Caffeine có `refreshAfterWrite` cho loading cache; một entry đủ tuổi có thể được refresh khi được truy cập, và cache có thể tạm phục vụ giá trị hiện hành trong lúc loader chạy theo semantics phù hợp.

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;
import java.time.Duration;

LoadingCache<String, ProductSnapshot> cache =
        Caffeine.newBuilder()
                .maximumSize(10_000)
                .refreshAfterWrite(Duration.ofMinutes(4))
                .expireAfterWrite(Duration.ofMinutes(5))
                .build(key -> repository.loadSnapshot(key));
```

`repository` là dependency nghiệp vụ giả định. Đây là ví dụ cấu hình, chưa bổ sung version/fencing hoặc xử lý lỗi nguồn đầy đủ.

### 13.1. Phân biệt ba mốc

- **Refresh eligibility:** sau 4 phút kể từ lần ghi, một access có thể kích hoạt làm mới.
- **Expiration:** sau 5 phút kể từ lần ghi theo chính sách, entry không còn hợp lệ để tiếp tục phục vụ như cache hit.
- **Source freshness:** nguồn đã được cập nhật lúc nào và value có đáp ứng SLA độ cũ hay không.

Ba mốc này **không tự đồng nhất**. `refreshAfterWrite` không phải job chạy chính xác mỗi 4 phút bất kể cache có người đọc. Một refresh thất bại có thể giữ value cũ theo semantics provider, nhưng không được hiểu là luôn có thể dùng value đó sau hard business deadline.

### 13.2. Một refresh cũ có thể ghi lùi nếu không kiểm soát đường publish

```text
T1 Refresh A đọc v41, xử lý chậm
T2 Nguồn commit v42 và event invalidation
T3 Loader B nạp v42
T4 Refresh A hoàn tất muộn
```

Khả năng tương tranh tùy API và cách triển khai loader/refresh. **Đừng mặc định scheduler hoặc refresh API đã bảo đảm sourceVersion tăng đơn điệu**. Với dữ liệu yêu cầu không ghi lùi, cần:

- Payload mang `sourceVersion` đáng tin.
- Cơ chế conditional publish hoặc generation/fencing khi có nhiều writer.
- Chính sách invalidation đúng phạm vi.
- Test race trong phiên bản provider thực tế, đặc biệt giữa refresh, `put`, `invalidate` và L2 populate.

`expireAfterWrite`/`maximumSize` là điều khiển vòng đời cache, **không thay thế consistency protocol**.

## 14. Ví dụ hoàn chỉnh: cấu hình L1 cho cache sản phẩm

Giả sử một dịch vụ read-heavy truy vấn sản phẩm qua Caffeine L1 và Redis L2. Value dùng một immutable record để đơn giản hóa memory và version:

```java
public record ProductSnapshot(
        String sku,
        String title,
        long sourceVersion,
        int estimatedBytes
) {}
```

Một cấu hình Caffeine L1 theo **weight + write TTL + maintenance scheduling**:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.RemovalCause;
import com.github.benmanes.caffeine.cache.Scheduler;
import java.time.Duration;

Cache<String, ProductSnapshot> l1 = Caffeine.newBuilder()
        .maximumWeight(64L * 1024 * 1024)
        .weigher((String key, ProductSnapshot value) ->
                value.estimatedBytes())
        .expireAfterWrite(Duration.ofMinutes(2))
        .scheduler(Scheduler.systemScheduler())
        .removalListener(
                (String key, ProductSnapshot value, RemovalCause cause) -> {
                    // Ghi counter theo cause; không log raw key/value.
                    metricRecorder.recordRemoval(cause);
                })
        .recordStats()
        .build();
```

`metricRecorder` là thành phần giả định; `estimatedBytes` được tính/kiểm tra khi tạo snapshot và không đổi sau khi cache. Giá trị 64 MiB/2 phút là **tham số minh họa**, không phải cấu hình mặc định cho mọi ứng dụng.

### 14.1. Một đường đọc hai tầng

```text
Client
  |
  v
Caffeine L1 GET
  | HIT và value hợp lệ -> trả ngay
  | MISS
  v
Redis L2 GET
  | HIT và version/TTL hợp lệ -> populate L1, trả
  | MISS
  v
Single-flight / giới hạn nạp nguồn
  |
  v
DB/API origin load
  |
  v
Conditional write L2, rồi L1 theo version/freshness
```

Điều kiện cần xem xét:

- **TTL L1** không được kéo dài tuổi dữ liệu nguồn bất hợp lệ khi copy từ Redis.
- **Capacity L1** chỉ áp dụng cho một JVM; tổng RAM của 10 pod có thể gồm 10 bản sao cùng hot set.
- **Eviction L1** có thể làm tăng Redis QPS nhưng không nhất thiết làm tăng origin QPS nếu L2 vẫn hit.
- **Eviction L2** có thể làm tăng origin QPS, thời gian nạp và nguy cơ stampede.
- **Invalidation** từ nguồn phải bao phủ L1 và L2 theo SLA; local cache không tự biết một pod khác cập nhật database.
- Nếu một entry L1 hết TTL trong lúc Redis chứa value cũ, phải xác thực value theo deadline/version trước khi populate lại.
- Không dùng cache hit làm bằng chứng giá/tồn kho/quyền đang đúng ở quyết định giao dịch.

## 15. Spring Cache: thời hạn phụ thuộc CacheManager thực tế

Trong ứng dụng Spring, `@Cacheable` có thể khai báo một cache name:

```java
@Cacheable(
    cacheNames = "product-detail",
    key = "#tenantId + ':' + #sku"
)
public ProductSnapshot loadProduct(String tenantId, String sku) {
    return repository.loadProduct(tenantId, sku);
}
```

**Annotation không tự đặt `maximumSize` hay `expireAfterWrite`.** Những thông số đó phải được cấu hình trong cache provider/`CacheManager` tương ứng.

Ví dụ Java config:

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
public class ProductCacheConfig {
    @Bean
    CacheManager cacheManager() {
        CaffeineCacheManager manager = new CaffeineCacheManager(
                "product-detail");

        manager.setCaffeine(Caffeine.newBuilder()
                .maximumSize(20_000)
                .expireAfterWrite(Duration.ofMinutes(3))
                .recordStats());

        return manager;
    }
}
```

### 15.1. Những giới hạn phải hiểu

- `product-detail` trong ví dụ sử dụng Caffeine **cục bộ từng JVM** khi Spring dùng `CaffeineCacheManager` như trên.
- Nếu ứng dụng dùng `RedisCacheManager`, TTL/eviction phụ thuộc Redis và cấu hình cache tương ứng, **không phải** Caffeine builder.
- `@CacheEvict` kích hoạt invalidation theo key/cache name, không tự tạo sự kiện phân tán hoặc transaction nguyên tử với database.
- Với Spring proxy, self-invocation `this.loadProduct(...)` có thể bỏ qua interceptor, khiến dữ liệu **không đi qua cache** như kỳ vọng.
- `@Cacheable(sync = true)` có thể yêu cầu provider phối hợp phép nạp cùng key, nhưng không tự bảo đảm distributed single-flight hoặc giới hạn source QPS.
- Nếu cache nhiều tenant/locale/permission scope, phải thiết kế key/cache name tránh trả nhầm dữ liệu; annotation không tự biết invariant nghiệp vụ.

Cần kiểm tra phiên bản Caffeine, Spring Boot/Spring Cache và cấu hình provider trong dự án thực tế, đặc biệt nếu dùng async loading hoặc nhiều cache name.

## 16. Tránh cache stampede khi nhiều entry bị expire/evict

Hết TTL hoặc eviction có thể khiến nhiều request cùng cache miss:

```text
T0    Hot key K được phục vụ từ L1
T+TTL K hết hạn
T+TTL 500 request đồng thời hỏi K
       -> nếu tự GET rồi DB rồi PUT: có thể nhiều DB calls trùng
```

Giới hạn capacity/expiration có thể **làm tăng** miss tạm thời; nó phải được phối hợp với nạp có kiểm soát.

### 16.1. Một loader per-key trong Caffeine

```java
ProductSnapshot product = l1.get(
        canonicalKey,
        key -> repository.loadSnapshot(key));
```

Với cache object Caffeine, `Cache.get(key, mappingFunction)` hỗ trợ tính giá trị nguyên tử cho key khi miss, giúp nhiều thread cùng key có thể chia sẻ lần nạp trong phạm vi cache object.

Điều này **không**:

- Ngăn các pod khác cùng nạp một key từ nguồn.
- Giới hạn tổng số nạp đồng thời của **các key khác nhau**.
- Bảo vệ cache khỏi stale refill sau database update/invalidation.
- Tạo cache entry cho kết quả `null`; muốn negative caching cần wrapper không null.
- Bảo đảm request waiter không bị timeout nếu nguồn chậm.

### 16.2. Phối hợp TTL jitter và nạp theo budget

Nếu hàng chục nghìn entry được warm cùng lúc và hết TTL đồng loạt, origin QPS có thể tăng mạnh. Có thể:

- Dùng TTL jitter trong **hard freshness budget** cho phép.
- Giới hạn số tác vụ refresh/load đồng thời và rate tới nguồn.
- Chỉ prewarm nhóm key nóng, tránh prewarm mọi key.
- Có circuit breaker/backpressure khi nguồn suy giảm.
- Với dữ liệu cho phép stale, áp soft TTL/hard TTL rõ ràng và stale-while-revalidate theo chính sách.

**Không tăng TTL vượt SLA chỉ để né stampede.** Nếu TTL tối đa là 5 phút, jitter nên chọn thời hạn **không vượt 5 phút** trừ khi hợp đồng nguồn cho phép khác.

### 16.3. Eviction không nhất thiết là lỗi

Một cache có `maximumSize=10.000` nhưng workload quét 1 triệu key hiếm gặp có thể eviction liên tục. Đó có thể là hệ quả của workload, không phải bug Caffeine.

Mục tiêu là giữ **hot set có lợi** trong budget và bảo vệ nguồn khi miss; không phải đạt zero eviction bằng cách bỏ hết giới hạn.

## 17. Thiết kế dung lượng dựa trên workload

Để chọn size/weight hợp lý, cần thu thập hoặc ước lượng:

1. **Số key phân biệt** trong một cửa sổ TTL và working set thực sự nóng.
2. **Phân bố tần suất truy cập** (hot/cold skew).
3. **Kích thước value** theo percentile, không chỉ trung bình.
4. **Tỷ lệ thay đổi nguồn** và nhu cầu invalidation.
5. **Read hit rate mục tiêu** và lượng QPS sang Redis L2/origin.
6. **Heap/GC budget** cho một JVM, số pod và container memory limit.
7. **Chi phí miss** của các key/query khác nhau.
8. **Độ mới tối đa được phép** và TTL phù hợp từng domain.

### 17.1. Bảng thí nghiệm lựa chọn capacity

Giả sử cùng workload, cùng TTL và cùng phần cứng; số liệu sau là **giả lập** để minh họa cách đọc:

| Max entries L1 | L1 hit rate | Redis L2 lookups/s | Used heap | GC pause p99 |
| ---: | ---: | ---: | ---: | ---: |
| 1.000 | 58% | 4.200 | 340 MiB | 15 ms |
| 5.000 | 77% | 2.300 | 395 MiB | 18 ms |
| 10.000 | 84% | 1.600 | 460 MiB | 25 ms |
| 20.000 | 87% | 1.300 | 620 MiB | 65 ms |

Nhìn bảng không nên chọn 20.000 entry chỉ vì hit rate cao nhất. Tăng từ 10.000 lên 20.000 chỉ thêm 3 điểm phần trăm hit nhưng used heap/GC tăng nhiều theo giả lập. Nếu SLO p99 yêu cầu chặt, 10.000 có thể hợp lý hơn.

**Đây không phải benchmark thực**, và không thể suy ra mọi JVM với 20.000 entry sẽ có GC pause 65 ms. Phải đo ứng dụng, value shape, JDK/GC và workload thật.

### 17.2. Chọn weight từ kích thước value

Giả sử kết quả search có phân bố:

```text
70% entry:  2 KiB
25% entry: 12 KiB
 5% entry: 256 KiB
```

Trọng số trung bình ước lượng theo payload:

```text
0,70 × 2 + 0,25 × 12 + 0,05 × 256
= 1,4 + 3 + 12,8
= 17,2 KiB/entry
```

Dù chỉ 5% là entry lớn, chúng đóng góp `12,8 / 17,2 ≈ 74,4%` tổng payload ước lượng trong mô hình. **Giới hạn theo count** có thể không kiểm soát memory tốt. Cần cân nhắc weigher, admission size threshold và phân tách cache theo value class.

Trọng số này **không phải đo heap**; object overhead, chia sẻ reference và metadata vẫn cần đánh giá.

### 17.3. Một cache cho tất cả domain có phù hợp không?

Thường không tối ưu nếu:

- Product detail nhỏ, được đọc rất thường xuyên.
- Search result lớn, nhiều biến thể và ít tái sử dụng.
- Negative marker cực nhỏ nhưng TTL cần ngắn.
- Cấu hình/configuration ít đổi, yêu cầu invalidation riêng.

Có thể tách cache theo **domain/size/freshness profile** để mỗi nhóm có budget và TTL phù hợp. Đừng để một query-result cache có churn cao đẩy toàn bộ product detail nóng ra khỏi cùng cache.

## 18. Quan sát: đo cả logic cache lẫn bộ nhớ JVM

### 18.1. Chỉ số cache

| Chỉ số | Câu hỏi |
| --- | --- |
| **Cache request/hit/miss** | Bao nhiêu lookup thực sự tránh được tầng sau? |
| **Hit rate theo cache name** | Cache nào giữ được hot set? |
| **Eviction count/rate** | Entry bị đẩy ra thường xuyên đến mức nào? |
| **Removal cause = SIZE** | Dấu hiệu capacity pressure thực sự? |
| **Removal cause = EXPIRED** | Expiration hoạt động theo chính sách không? |
| **Estimated entry count** | Có nhiều entry đang được giữ? |
| **Total estimated weight** | Weight budget có đang gần trần không, nếu API/provider xuất được? |
| **Loader success/failure/load time** | Miss có gây DB/network bottleneck không? |
| **Invalidation count/rate** | Cache bị làm lạnh do nghiệp vụ ở mức nào? |
| **Negative hit rate** | NOT_FOUND có giúp giảm penetration và không che CREATE? |
| **Old-generation bytes** | Cache có giữ quá nhiều key generation đã lỗi thời? |

### 18.2. Chỉ số JVM/hạ tầng

| Chỉ số | Điều cần quan sát |
| --- | --- |
| `jvm.memory.used` / max | Live heap và headroom theo thời gian |
| GC pause duration p95/p99 | Cache lớn có kéo dài thời gian pause? |
| Allocation rate | Value/loader/serialization có tạo nhiều object? |
| Old-generation occupancy | Cache entries giữ nhiều object sống lâu? |
| Container RSS/working set | Có áp lực memory ngoài heap? |
| Application response latency p50/p95/p99 | Hit cao nhưng user có chậm do GC/network không? |
| Redis L2 QPS/latency | Eviction L1 có đẩy tải sang Redis? |
| Origin QPS/p95/p99 | Redis miss có làm nguồn quá tải không? |
| Error/timeout/OOM/restart | Vượt budget có gây sự cố thực tế không? |
| Stale served/freshness lag | TTL/invalidation có đáp ứng yêu cầu dữ liệu? |

### 18.3. Caffeine `recordStats()`

```java
var stats = productCache.stats();

long hits = stats.hitCount();
long misses = stats.missCount();
long evictions = stats.evictionCount();
double hitRate = stats.hitRate();

long approxEntries = productCache.estimatedSize();
```

Đây là thống kê **của một cache object trong một JVM**. Nó không tự tính hit rate của toàn bộ API hoặc Redis L2. Một HTTP request có thể đọc nhiều key; một số đường code có thể bypass cache.

Caffeine Stats là counter tích lũy theo lifecycle cache object, không phải số liệu riêng 5 phút. Khi báo rate/trend, dùng **delta counter trong cùng time window**, xử lý restart/reset và tổng hợp theo traffic thay vì trung bình phần trăm không trọng số giữa các pod.

### 18.4. Metrics trong Spring/Micrometer

Spring Boot có thể cung cấp metrics cho cache provider khi cấu hình instrumentation/binder phù hợp; mức độ chi tiết phụ thuộc `CacheManager`, phiên bản Spring và backend metrics.

Một ví dụ gắn cache với Micrometer trong ứng dụng thuần:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.binder.cache.CaffeineCacheMetrics;

CaffeineCacheMetrics.monitor(
        meterRegistry,
        productCache,
        "product-detail");
```

`meterRegistry` là dependency giả định. Cần bật `recordStats()` cho Caffeine và kiểm tra metric thật được xuất bởi registry; **không suy rằng mọi tên metric đều giống nhau giữa các phiên bản hoặc cấu hình**.

Không tạo label cho từng `cacheKey`, `userId` hay `eventId` trên time-series cardinality cao. Dùng `cacheName`, `tier`, `result`, `environment` và nhãn giới hạn.

## 19. Kiểm thử thời hạn bằng Ticker giả lập

Kiểm thử dựa trên `Thread.sleep(60_000)` vừa chậm vừa dễ không ổn định. Caffeine hỗ trợ `Ticker` để kiểm soát thời gian dùng cho expiration trong test.

### 19.1. Ví dụ Java test không cần chờ đồng hồ thật

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.Ticker;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;

AtomicLong virtualNanos = new AtomicLong(0L);
Ticker fakeTicker = virtualNanos::get;

Cache<String, String> cache = Caffeine.newBuilder()
        .maximumSize(100)
        .expireAfterWrite(Duration.ofSeconds(10))
        .ticker(fakeTicker)
        .build();

cache.put("SKU-123", "v41");
assert "v41".equals(cache.getIfPresent("SKU-123"));

virtualNanos.addAndGet(TimeUnit.SECONDS.toNanos(11));

assert cache.getIfPresent("SKU-123") == null;

// Dùng cho test để thúc đẩy dọn những entry hết hạn.
cache.cleanUp();
assert cache.estimatedSize() == 0;
```

Trong ví dụ:

- `Ticker` quyết định “thời gian” theo đơn vị nano để test expiration.
- Không phải đợi 11 giây ngoài đời.
- `getIfPresent` xác minh **logical expiration**, còn `cleanUp` giúp test tiến độ bảo trì.
- `assert` của Java có thể cần bật `-ea`; trong JUnit thực tế nên dùng `assertEquals/assertNull` để test luôn hoạt động.
- Đối với scheduler có dùng thời gian thực, không suy fake ticker tự điều khiển mọi timer bên ngoài; hãy kiểm tra scheduling behavior riêng.

### 19.2. Test access-based TTL

```text
TTL after access = 10 giây
T0:    put(K,V)
T+6s:  get(K) -> HIT (reset idle timeout)
T+12s: get(K) -> HIT (chỉ 6s từ lần đọc trước)
T+23s: get(K) -> MISS (11s idle)
```

Test này phân biệt `expireAfterAccess` với `expireAfterWrite`. Nếu dùng cả hai, test phải xác minh mốc write TTL vẫn giới hạn tuổi dù access liên tục.

### 19.3. Test variable expiry FOUND/NOT_FOUND

```text
FOUND:     TTL=5 phút
NOT_FOUND: TTL=20 giây

T0:    put(K1, FOUND)
       put(K2, NOT_FOUND)
T+21s: K1 vẫn HIT; K2 MISS
T+5m+: cả hai không còn hợp lệ
```

Cần bổ sung test `CREATE` invalidation negative marker và kiểm tra lỗi timeout **không bị cache thành NOT_FOUND**.

## 20. Kiểm thử capacity và điều kiện cạnh tranh

Không nên viết test kiểu “sau lần put thứ 10.001 chắc chắn key đầu tiên bị xóa” nếu policy Caffeine không hứa FIFO/LRU. Thay vào đó, kiểm tra invariant phù hợp:

- Cache không phát triển vô hạn qua workload lớn.
- Sau maintenance, `estimatedSize()` được kiểm soát gần ngưỡng cấu hình theo cách provider bảo đảm.
- Hot key có tỷ lệ giữ lại cao hơn cold key trong workload ổn định theo kỳ vọng vận hành (kiểm thử thống kê, không dự đoán chính xác từng victim).
- Value thay đổi hoặc rất lớn ảnh hưởng weight đúng như weigher đã tính.
- Không có expired hit sau TTL trong đường lookup hợp lệ.
- Sau invalidate, request không được coi entry cũ là hợp lệ.
- Khi cache miss hàng loạt, loader không tạo duplicate origin calls quá ngân sách.

### 20.1. Ma trận kiểm thử gợi ý

| Tình huống | Điều kiện PASS |
| --- | --- |
| Put nhiều key vượt capacity | Bộ nhớ/entry count không tăng vô hạn |
| Một value rất nặng | Weight policy/admission xử lý đúng, không phá heap budget |
| Value mutable tăng size sau put | Test phát hiện weight không tự cập nhật; thay bằng immutable |
| Entry vượt write TTL nhưng có nhiều read | Không tiếp tục HIT sau hard write TTL |
| Entry idle vượt access TTL | GET sau mốc idle trả MISS |
| Variable TTL FOUND/NOT_FOUND | Thời hạn riêng được áp đúng |
| Entry hết hạn nhưng không có traffic | Logical expiry đúng; kiểm tra tiến độ cleanup/scheduler riêng |
| `cleanUp()` trong test | Pending maintenance có thể hoàn tất cho trạng thái được kiểm thử |
| Hàng loạt expiration cùng mốc | Origin QPS có giới hạn và không stampede không kiểm soát |
| Removal listener nhận `SIZE/EXPIRED` | Counter theo nguyên nhân, callback không block |
| Redis L2 hit rồi populate L1 | Không làm mới tuổi dữ liệu nguồn vượt SLA |
| Nhiều JVM cùng dùng L1 | Capacity/TTL là local, không tự đồng bộ invalidation |
| Refresh đọc v41, DB commit v42 | Không công bố kết quả cũ theo yêu cầu version/fencing |
| DELETE/RESTORE và negative cache | Không hồi sinh object đã xóa hoặc giữ NOT_FOUND sai |
| JVM GC pressure | Heap/GC p99 trong ngưỡng vận hành |
| Pod mới sau rolling deploy | L1 cold miss được L2/source budget hấp thụ |
| Cache name cấu hình sai trong Spring | Test xác minh `@Cacheable` dùng đúng provider/builder |
| Container memory limit thấp | Không vượt RSS/heap budget dù estimatedWeight hợp lệ |

### 20.2. Benchmark trong điều kiện có kiểm soát

Một quy trình đo capacity/TTL:

1. Ghi baseline với L1 tắt hoặc size rất nhỏ, giữ Redis/source và workload tương đương.
2. Chọn hot set và cold set; cố định tỷ lệ đọc/ghi, item size và key distribution.
3. Thử `maximumSize=1k/5k/10k` hoặc các ngưỡng weight phù hợp.
4. Thử write TTL và access TTL **trong freshness SLA**.
5. Đo L1 hit rate, Redis L2 QPS, origin QPS, p50/p95/p99, memory/GC.
6. Tạo expiration đồng loạt và eviction bằng workload quét để quan sát stampede.
7. Test dữ liệu thay đổi: event invalidation, DELETE/RESTORE và sourceVersion.
8. Chạy lâu đủ để cache ấm, nhiều chu kỳ GC và workload dao động; ghi cả cold start lẫn steady state.
9. Chọn điểm **lợi ích biên** hợp lý, không chỉ mục tiêu hit rate cao nhất.

**So sánh phải cùng dữ liệu, cùng traffic và cùng SLO.** Một benchmark với cache ấm 100% không đại diện tình huống deploy mới, query churn hoặc nhiều tenant.

## 21. Những sai lầm thường gặp

| Sai lầm | Vì sao nguy hiểm | Thay thế |
| --- | --- | --- |
| Dùng `HashMap` không giới hạn | Memory tăng vô hạn, thiếu TTL và eviction | Caffeine có capacity + expiry |
| Chỉ đặt TTL, không có capacity | Hàng triệu entry có thể tồn tại trong một cửa sổ TTL | `maximumSize`/`maximumWeight` |
| Chỉ đặt capacity, không có TTL/invalidation | Hot entry có thể stale mãi | TTL theo freshness, event invalidation |
| Coi `maximumWeight` là số byte heap chính xác | Weigher do ứng dụng quyết định, không tự đo object graph | Heap profiling, GC/weight calibration |
| Value mutable sau khi cache | Weight và dữ liệu có thể thay đổi ngoài kiểm soát | Immutable snapshot, replace entry |
| Chỉ dùng `expireAfterAccess` cho dữ liệu biến động | Hot key có thể không hết hạn dù nguồn đã đổi | Write TTL/hard deadline + invalidation |
| Coi expiration vật lý xảy ra đúng TTL | Maintenance và GC không phải hard real-time | Phân biệt logical expiry, scheduler nếu cần |
| Gọi `cleanUp()` mọi request | Tạo maintenance overhead không cần thiết | Bảo trì mặc định/scheduler, test riêng |
| Gọi network trong `Expiry` callback | Block cache operation, tăng contention | Tính TTL từ metadata sẵn có |
| Coi removal listener là event bus đáng tin | Callback có thể trễ/crash, không transactional | Outbox/event pipeline riêng |
| Không tách `EXPIRED` và `SIZE` | Không xác định lý do cache miss | RemovalCause + stats |
| Tăng TTL để hit cao nhất | Có thể trả dữ liệu cũ vượt SLA | Hard freshness, version, invalidation |
| Populate L1 từ L2 và reset freshness | Value nguồn già đi nhưng L1 lại có TTL mới | Carry source deadline, remaining TTL |
| Cache exception thành NOT_FOUND | Trả sai dữ liệu khi nguồn lỗi | Tách lỗi/timeout khỏi negative result |
| Dùng `@Cacheable` mà không biết CacheManager | Capacity/TTL có thể không theo dự kiến | Xác nhận provider/config/proxy |
| Quên số pod khi tính RAM | N bản sao L1 làm tổng memory tăng | Nhân theo pod, đo fleet |
| Dùng stats lifetime để báo hit rate 5 phút | Mẫu số/time window không đúng | Delta counters cùng cửa sổ |
| Tin estimatedSize là count ngay tức thì tuyệt đối | Maintenance có thể chưa hoàn tất | Dùng xu hướng và test sau cleanup |

## 22. Bài tập tình huống

Một API catalog chạy **8 pod**, mỗi pod có JVM max heap 1 GiB, Caffeine L1 và Redis L2 dùng chung. Cache `product-detail` đang dùng `maximumSize=100.000` và `expireAfterAccess(15 phút)`. Có hai nhóm value:

```text
90% sản phẩm có payload 1 KiB
10% sản phẩm có payload 200 KiB
```

Workload:

- Một số SKU cực nóng được đọc liên tục cả ngày.
- Một đợt quét nhập hàng đọc 50.000 SKU hiếm gặp.
- Giá sản phẩm có thể đổi trong ngày; yêu cầu hiển thị độ cũ tối đa 5 phút.
- L1 cache hit khoảng 92%, nhưng một số pod có GC pause p99 tăng mạnh.
- Sau rolling deploy, L1 trống và Redis L2 chịu tăng QPS.
- Một số key NOT_FOUND có thể được tạo sau đó vài giây.

**Câu hỏi:**

1. Vì sao `maximumSize=100.000` chưa chứng minh cache dùng ít hơn một ngân sách RAM cụ thể?
2. Vì sao `expireAfterAccess(15 phút)` không phù hợp như cơ chế freshness duy nhất nếu dữ liệu giá chỉ được phép cũ 5 phút?
3. Với phân bố 90% × 1 KiB và 10% × 200 KiB, payload trung bình ước lượng mỗi entry là bao nhiêu? Nhóm 10% entry lớn đóng góp bao nhiêu phần tổng payload?
4. Nếu dùng `maximumWeight`, `weigher` phải phản ánh điều gì và rủi ro nào còn lại?
5. Vì sao value mutable thay đổi sau put có thể phá dự tính weight budget?
6. Giải thích khác biệt giữa expired về logic và entry đã được dọn khỏi heap.
7. `Scheduler.systemScheduler()` có bảo đảm heap giảm chính xác tại giây thứ 300 không?
8. Nếu cùng cấu hình trên 8 pod, ngân sách L1 toàn fleet là một hay tám bản sao?
9. Vì sao không nên dùng removal listener làm cơ chế chính để xóa dữ liệu nghiệp vụ hoặc phát event quan trọng?
10. Với negative cache cho SKU chưa tồn tại, chọn TTL nào và cần event nào để không che resource mới?
11. Khi populate L1 từ Redis L2, tại sao không được cấp lại 5 phút từ hiện tại nếu bản L2 đã cũ 4 phút?
12. Cần đo những metric nào để cân bằng hit rate, GC, Redis QPS, source QPS và freshness?
13. Viết kịch bản test dùng fake ticker xác minh `expireAfterWrite(5 phút)` vẫn hết hạn dù có nhiều lượt đọc.
14. Khi tất cả hot key hết hạn cùng lúc, những cơ chế nào bảo vệ nguồn khỏi cache stampede?

**Gợi ý đối chiếu:**

- Giới hạn count không phản ánh size value; memory còn có object graph và cache metadata.
- Access TTL được reset bởi lượt truy cập, khiến hot key có thể sống quá 5 phút nếu không có write TTL/invalidation.
- Payload trung bình `0,9×1 + 0,1×200 = 20,9 KiB/entry`; nhóm lớn đóng góp `20/20,9 ≈ 95,7%` tổng payload ước lượng.
- Weigher ước lượng chi phí memory/bytes theo entry, không tự đo heap thật; cần hiệu chỉnh và giới hạn value quá lớn nếu cần.
- Mutation tại chỗ không tự làm Caffeine tính lại weight; nên dùng immutable value và replace.
- Lookup không trả expired value là logic; physical removal/GC có thể chậm hơn.
- Không. Scheduler hỗ trợ bảo trì nhưng không có cam kết real-time và không ép GC ngay.
- Tám JVM có thể giữ tám bản sao L1, dùng tổng heap/RSS của cả fleet khi tính chi phí.
- Removal listener không transactional/durable; dùng event/outbox nghiệp vụ phù hợp khi cần độ tin cậy.
- NOT_FOUND nên có TTL ngắn theo domain, và event CREATE/RESTORE cần invalidate marker âm.
- Vì từ lúc nguồn xác nhận đến hard freshness deadline chỉ còn khoảng 1 phút; copy không được reset tuổi nguồn.
- Theo dõi Caffeine hits/misses, SIZE/EXPIRED removals, weight/count, used heap, GC pause p99, Redis QPS/eviction, origin QPS, stale served và invalidation lag.
- Dùng fake ticker tiến gần 5 phút, đọc liên tục, rồi tiến vượt 5 phút: lần get phải MISS.
- Single-flight theo key, rate/concurrency limits, TTL jitter trong freshness budget, bounded queue, stale-while-revalidate nếu được phép.

## Ghi nhớ

**Một cache JVM tốt phải hữu hạn cả về dung lượng lẫn tuổi dữ liệu.** `maximumSize` bảo vệ theo số entry, còn `maximumWeight` cùng `weigher` cho phép gần đúng ngân sách theo kích thước value; **không cái nào tự là phép đo heap chính xác**. `expireAfterWrite` giới hạn tuổi từ lần ghi, `expireAfterAccess` loại entry idle, còn `Expiry` cho phép TTL riêng theo value/điều kiện. **Logical expiration** không đồng nghĩa vật lý entry hoặc object đã được GC ngay: Caffeine dùng maintenance và có thể kết hợp `Scheduler`, trong khi `cleanUp()` chủ yếu hữu ích để thúc đẩy maintenance có chủ đích hoặc trong test. Dung lượng/TTL phải phối hợp với version, invalidation, negative caching, single-flight và ngân sách nguồn để tránh stale data hoặc stampede. Đo **hit/miss, removal causes, weight/count, heap/GC, Redis/origin QPS, p95/p99 và freshness** trước khi chọn cấu hình Caffeine/Spring Cache cho từng JVM và toàn fleet.
