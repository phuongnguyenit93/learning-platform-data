# Giới hạn dữ liệu đang tải cùng dữ liệu đã được cache

Cache giúp giảm số lần truy cập database, service từ xa hoặc nguồn dữ liệu đắt đỏ. Nhưng cache chỉ là một phần của memory footprint. Trong lúc cache miss, ứng dụng còn giữ request context, future/promise, response đang tải, buffer giải mã và object tạm. Nếu nhiều request cùng miss hoặc tải các key khác nhau, dữ liệu in-flight có thể lớn hơn phần đã cache.

Giới hạn cache resident mà không giới hạn tải đồng thời vẫn có thể làm heap hoặc direct memory tăng đột biến. Ngược lại, giới hạn số request đang tải nhưng để cache giữ dữ liệu vô thời hạn vẫn có thể gây memory leak theo thời gian. Cần kiểm soát riêng hai nhóm:

- **Cached data:** dữ liệu đã nạp xong và được giữ để tái sử dụng.
- **In-flight data:** dữ liệu đang được đọc, tải, decode, transform hoặc chờ consumer hoàn tất.

Bài học thuộc module **RUNTIME_RESOURCE_MANAGEMENT**: học quản lý tài nguyên runtime của ứng dụng gồm CPU, heap và off-heap, thread, file, socket, connection pool và bộ đệm. Người học kiểm soát vòng đời cấp phát và thu hồi, đặt timeout, giới hạn tải, theo dõi chỉ số JVM/container và xử lý hiện tượng nghẽn hoặc rò rỉ. Trọng tâm là đặt ngân sách cho cache và công việc nạp dữ liệu để một đợt cache miss không chiếm hết tài nguyên runtime.

## 1. Hai nhóm dữ liệu, hai loại ngân sách

~~~text
Request
  |
  v
Cache lookup ---- hit ----> Return cached value
  |
 miss
  v
Admission control
  |
  v
In-flight load: request state + network buffers + response + decode objects
  |
  v
Completed value
  |
  +---- Cache admission ----> Cached data (resident)
  |
  +---- Caller response ----> Consumer
~~~

Ngân sách cần tách:

| Ngân sách | Kiểm soát |
|---|---|
| Cache resident budget | Tổng weight/bytes của entry đã cache |
| In-flight load budget | Số load khác key đang chạy hoặc được xếp hàng |
| In-flight byte budget | Số byte payload/buffer đang được giữ bởi các load |
| Per-key coalescing | Số lần tải đồng thời cho cùng một key |
| Waiter/request budget | Số caller đang chờ kết quả load |
| Executor queue budget | Số task nạp dữ liệu đang chờ worker |

Single-flight giảm tải trùng cho cùng key, nhưng không giới hạn số key khác nhau đang miss. Cache max weight giới hạn dữ liệu resident, nhưng không giới hạn response đang decode. Hai cơ chế phải được dùng cùng nhau.

## 2. Vì sao cache bounded vẫn có thể làm cạn memory?

Giả sử cache chỉ giữ tối đa 256 MiB. Trong một đợt traffic burst, 500 request cùng yêu cầu các key khác nhau; mỗi response sau decode chiếm khoảng 2 MiB và tất cả đang chờ xử lý. Riêng dữ liệu in-flight có thể đạt khoảng 1 GiB trước khi bất kỳ entry nào được đưa vào cache.

Những object thường bị bỏ sót:

- HTTP response body hoặc database result đang được materialize.
- ByteBuffer heap/direct và buffer do client library quản lý.
- Object graph sau decode/deserialization.
- Future, callback, request context và tracing metadata.
- Retry payload và dữ liệu chờ retry.
- Các bản sao tạm khi decompress, parse hoặc transform.
- Caller đang chờ cùng một future và giữ thêm context riêng.

Cache resident budget không bao gồm toàn bộ những object này. Cần đo và giới hạn chúng ở tầng load pipeline.

## 3. Đặt memory budget tổng thể

\[
\text{memory budget}
=
\text{cache resident}
+
\text{in-flight loads}
+
\text{request working set}
+
\text{runtime headroom}
\]

Runtime headroom dành cho GC, framework, thread stack, metadata, connection pool, logging và biến động tải. Với direct/off-heap buffer, phải tính thêm ngoài heap:

\[
\text{process memory}
\approx
\text{heap}
+
\text{direct/native}
+
\text{thread stacks}
+
\text{metaspace/code cache}
+
\text{other native}
\]

Đây là cách phân nhóm để lập ngân sách, không phải công thức RSS chính xác; có vùng nhớ dùng chung, page cache và overhead allocator. Dùng container RSS/working set cùng JVM metrics để xác nhận.

### 3.1. Ví dụ phân bổ

Giả sử ứng dụng có ngân sách heap khả dụng 2 GiB sau khi đã dành chỗ cho baseline và GC headroom. Một phương án ban đầu để load test:

| Hạng mục | Ngân sách minh họa |
|---|---:|
| Cache resident | 512 MiB |
| In-flight load payload/decoded objects | 256 MiB |
| Request working set | 512 MiB |
| Framework và runtime objects | 384 MiB |
| GC/variation headroom | 384 MiB |

Các số chỉ là ví dụ để diễn đạt cách chia budget. Không suy ra tỷ lệ cố định cho production; phải đo retained heap, allocation rate, peak concurrency và GC behavior.

### 3.2. Đếm retained memory, không chỉ payload size

Một entry 100 KiB payload có thể giữ thêm key, map node, wrapper, index, collection và object graph tham chiếu. Một object nhỏ cũng có thể giữ một graph lớn qua field reference. Vì vậy:

- Dùng weight ước lượng theo retained cost của entry.
- Đo bằng heap histogram/heap dump khi cần xác minh.
- Không cộng cùng backing allocation nhiều lần khi nhiều view cùng tham chiếu.
- Dự phòng overhead và sai số của weigher.
- Theo dõi cache size/weight cùng heap usage.

Cache weight là cơ chế admission/eviction theo mô hình ước lượng; không phải phép đo heap chính xác tuyệt đối.

## 4. Giới hạn cache theo size hoặc weight

Giới hạn số entry chỉ phù hợp khi kích thước entry tương đối đồng đều. Nếu entry có kích thước khác nhau, một cache 10.000 entry có thể giữ vài MiB hoặc nhiều GiB.

- **Maximum size:** giới hạn số entry.
- **Maximum weight:** giới hạn tổng trọng số do ứng dụng ước lượng.

Với weight, cần xác định đơn vị nhất quán, ví dụ byte ước lượng hoặc điểm chi phí. Nếu dùng byte, tính cả key/value overhead ở mức có thể đo; đừng gọi payload length là heap size.

### 4.1. Ví dụ với Caffeine

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<String, CachedDocument> cache = Caffeine.newBuilder()
        .maximumWeight(512L * 1024 * 1024)
        .weigher((String key, CachedDocument value) ->
                Math.max(1, value.estimatedRetainedBytes()))
        .expireAfterWrite(Duration.ofMinutes(10))
        .recordStats()
        .build();
~~~

Ví dụ giả định `estimatedRetainedBytes()` trả về số nguyên dương ước lượng retained bytes và không overflow kiểu int mà weigher yêu cầu. Cache library dùng weight để quyết định eviction; giá trị ước lượng không bao gồm mọi JVM object header, map node hoặc shared object một cách chính xác. Cần xác minh API và version Caffeine đang dùng trong dự án trước khi áp dụng cấu hình cụ thể.

Không cache object rất lớn chỉ vì còn room theo entry count. Với dữ liệu lớn, cân nhắc cache metadata hoặc file/object-store reference, rồi stream payload khi cần.

## 5. TTL, idle expiry và dữ liệu stale

Giới hạn weight không ngăn entry cũ nằm lại lâu nếu cache còn capacity. TTL/expiry xác định thời gian entry có thể được giữ:

| Chính sách | Ý nghĩa | Phù hợp khi |
|---|---|---|
| Expire after write | Hết hạn sau một khoảng từ lúc ghi | Dữ liệu thay đổi theo thời gian |
| Expire after access | Hết hạn sau một khoảng không được truy cập | Muốn loại entry ít dùng |
| Refresh after write | Đủ tuổi thì có thể refresh khi được truy cập | Chấp nhận stale trong lúc cập nhật |
| Explicit invalidation | Xóa khi có event/update | Cần đồng bộ theo sự kiện nghiệp vụ |

TTL không phải thời điểm chắc chắn entry được giải phóng đúng mili giây; nhiều cache thực hiện maintenance theo lịch hoặc khi có thao tác. Dù vậy, expiry tạo giới hạn tuổi logic cho entry.

### 5.1. Jitter TTL để tránh expiry đồng loạt

Nếu hàng nghìn key được cache cùng thời điểm với TTL giống nhau, chúng có thể hết hạn cùng lúc và tạo cache stampede. Có thể thêm jitter:

\[
TTL_{actual}=TTL_{base}+\text{random}(-j,+j)
\]

Hoặc dùng khoảng TTL ngẫu nhiên trong một dải được kiểm soát. Không dùng jitter nếu nghiệp vụ yêu cầu hard freshness deadline chính xác; khi đó cần thiết kế refresh/admission theo deadline riêng.

## 6. Giới hạn tải dữ liệu đang in-flight

Cache miss cần đi qua admission control trước khi khởi chạy công việc đắt đỏ:

1. Kiểm tra cache.
2. Tìm load đang chạy cho cùng key.
3. Nếu chưa có, reserve load slot và byte budget.
4. Xếp task vào bounded executor.
5. Đọc và decode dữ liệu theo chunk/giới hạn.
6. Đưa kết quả vào cache nếu được admission.
7. Hoàn tất future và release load slot/byte reservation.

Không dùng executor có queue không giới hạn. Nếu backend chậm, task chờ sẽ giữ request context, key và đôi khi cả buffer. Queue phải có capacity, deadline và rejection policy.

### 6.1. Giới hạn số load đồng thời

~~~java
Semaphore loadSlots = new Semaphore(64);

if (!loadSlots.tryAcquire()) {
    throw new ServiceOverloadedException("Too many cache loads in flight");
}

try {
    loaderExecutor.execute(() -> {
        try {
            loadAndPublish(key);
        } finally {
            loadSlots.release();
        }
    });
} catch (RejectedExecutionException rejected) {
    loadSlots.release();
    throw new ServiceOverloadedException("Loader queue is full", rejected);
}
~~~

Ví dụ giới hạn slot cho cả task đang chạy và task được nhận vào executor queue. `loaderExecutor` vẫn phải có bounded queue; semaphore nên được cấu hình phù hợp với số worker cộng số queue slot mong muốn. Nếu task được submit thành công, worker release permit trong `finally`; nếu executor reject trước khi nhận task, submitter release permit.

Không acquire permit bên trong worker sau khi task đã vào queue nếu mục tiêu là giới hạn cả số task đang chờ. Nếu làm vậy, queue vẫn có thể tăng vô hạn trước khi worker bắt đầu.

### 6.2. Giới hạn bytes đang tải

Một semaphore theo task không ngăn một response đơn lẻ chiếm 500 MiB. Với payload lớn, reserve byte budget trước khi đọc hoặc materialize dữ liệu:

- Giới hạn max response size.
- Đọc theo chunk có kích thước cố định.
- Reserve tổng byte trước khi giữ chunk hoặc tăng reservation theo chunk.
- Dừng đọc khi budget hết và resume khi consumer giải phóng.
- Giải phóng reservation trong mọi đường success/failure/cancel.

Nếu không biết response size trước, dùng incremental reservation và abort/stream-to-disk khi vượt budget. Không chờ tải xong rồi mới kiểm tra kích thước.

## 7. Single-flight: chỉ một load cho cùng key

Khi một key vừa hết hạn, nhiều request có thể cùng miss và cùng gọi backend. Single-flight gom các request cùng key vào một load:

~~~text
Request A --\
Request B ----> in-flight map[key] ---> one loader ---> shared result
Request C --/                              |
                                           v
                                      cache.put(key)
~~~

Single-flight giảm request trùng, nhưng không thay thế giới hạn load toàn cục. Một nghìn key khác nhau vẫn có thể tạo một nghìn load nếu không có admission control.

### 7.1. Contract của in-flight map

- Map chỉ giữ future cho load đang chạy/được xếp hàng.
- Khi load kết thúc, entry được remove kể cả khi thất bại.
- Các caller cùng key nhận kết quả của cùng operation.
- Caller hủy việc chờ của riêng mình không được tự động cancel shared load của caller khác.
- In-flight map và waiter count phải được giới hạn hoặc chịu admission control.
- Cache phải được kiểm tra lại quanh bước đăng ký load để tránh duplicate khi load vừa hoàn tất.

### 7.2. Ví dụ single-flight với CompletableFuture

~~~java
final class CachedLoader<K, V> {
    private final Cache<K, V> cache;
    private final ConcurrentHashMap<K, CompletableFuture<V>> inFlight =
            new ConcurrentHashMap<>();
    private final Semaphore loadSlots = new Semaphore(64);
    private final Executor loaderExecutor;
    private final Function<K, V> loader;

    CachedLoader(Cache<K, V> cache,
                 Executor loaderExecutor,
                 Function<K, V> loader) {
        this.cache = cache;
        this.loaderExecutor = loaderExecutor;
        this.loader = loader;
    }

    CompletableFuture<V> get(K key) {
        V cached = cache.getIfPresent(key);
        if (cached != null) {
            return CompletableFuture.completedFuture(cached);
        }

        CompletableFuture<V> candidate = new CompletableFuture<>();
        CompletableFuture<V> shared = inFlight.putIfAbsent(key, candidate);
        if (shared != null) {
            return shared.thenApply(value -> value);
        }

        cached = cache.getIfPresent(key);
        if (cached != null) {
            inFlight.remove(key, candidate);
            candidate.complete(cached);
            return candidate.thenApply(value -> value);
        }

        if (!loadSlots.tryAcquire()) {
            inFlight.remove(key, candidate);
            candidate.completeExceptionally(
                    new ServiceOverloadedException("Load capacity exhausted"));
            return candidate.thenApply(value -> value);
        }

        Runnable task = () -> {
            V value = null;
            Throwable failure = null;
            try {
                value = loader.apply(key);
                cache.put(key, value);
            } catch (Throwable loadFailure) {
                failure = loadFailure;
            } finally {
                loadSlots.release();
                inFlight.remove(key, candidate);
            }
            if (failure == null) {
                candidate.complete(value);
            } else {
                candidate.completeExceptionally(failure);
                if (failure instanceof Error error) {
                    throw error;
                }
            }
        };

        try {
            loaderExecutor.execute(task);
        } catch (RejectedExecutionException rejected) {
            loadSlots.release();
            inFlight.remove(key, candidate);
            candidate.completeExceptionally(
                    new ServiceOverloadedException("Loader queue is full", rejected));
        }

        return candidate.thenApply(value -> value);
    }
}
~~~

Đây là ví dụ minh họa single-flight; cần bổ sung kiểu exception, import, timeout, byte reservation và policy riêng của ứng dụng. `loaderExecutor` phải bounded. Permit được lấy trước khi submit nên giới hạn cả load đang chạy và task đã được nhận vào queue. Nhánh executor rejection trả permit ngay vì task không chạy và `finally` của task không được gọi.

Dependent future trả về cho caller giúp caller cancel việc chờ của riêng mình mà không trực tiếp cancel `candidate` dùng chung. Tuy nhiên, nếu mọi caller rời đi, shared load vẫn tiếp tục; cần policy riêng để quyết định có cho load tiếp tục nhằm warm cache hay hủy khi không còn waiter. Không cancel underlying load trước khi xác nhận không còn consumer nào phụ thuộc nó.

Đoạn code dùng catch Throwable để bảo đảm shared future hoàn tất và cleanup vẫn chạy; Error được ném lại sau khi hoàn tất exceptional. Trong hệ thống thực tế, cần quyết định rõ cách báo fatal error và không tiếp tục nhận tải nếu JVM đang ở trạng thái không an toàn.

## 8. Cache stampede và refresh đồng thời

Cache stampede xảy ra khi một entry phổ biến hết hạn hoặc bị evict, khiến nhiều request đồng thời tải lại. Single-flight theo key là biện pháp cơ bản. Các biện pháp khác:

- TTL jitter để phân tán thời điểm hết hạn.
- Refresh trước khi hết hạn nếu có thể chấp nhận stale.
- Background refresh có concurrency limit.
- Stale-while-revalidate: trả giá trị cũ trong giới hạn stale window và refresh ở nền.
- Negative caching cho kết quả “không tồn tại” có TTL ngắn.
- Admission control cho key ít được truy cập.

Không giữ stale data vô hạn. Xác định stale window, version/freshness semantics và cách xử lý khi refresh thất bại.

### 8.1. Negative caching

Nếu một key không tồn tại, request lặp lại có thể liên tục truy vấn backend. Có thể cache kết quả absence với TTL ngắn. Cần phân biệt:

- “Không tìm thấy” là kết quả hợp lệ có thể cache.
- Timeout, permission denied hoặc backend unavailable không phải “không tồn tại”.

Không cache lỗi tạm thời như kết quả absence, nếu không backend phục hồi mà ứng dụng vẫn trả kết quả sai trong TTL.

## 9. Admission policy: không phải dữ liệu nào cũng nên cache

Cache admission quyết định entry nào được phép chiếm resident budget. Nếu cache mọi key một lần, traffic scan qua hàng triệu key có thể đẩy dữ liệu nóng ra ngoài.

Chính sách có thể gồm:

- Chỉ cache sau lần truy cập thứ hai hoặc khi đủ tần suất.
- Bỏ qua entry vượt max weight.
- Cache metadata nhỏ thay vì payload lớn.
- Dùng tenant quota hoặc namespace budget.
- Tách cache cho dữ liệu có freshness/SLA khác nhau.
- Dùng admission frequency sketch hoặc policy của cache library.

Không đưa object rất lớn vào cache chỉ vì nó vừa một request. Nếu payload lớn ít được tái sử dụng, stream từ nguồn hoặc lưu ở object storage thường phù hợp hơn.

## 10. Cache key và multi-tenant isolation

Cache key phải bao gồm mọi yếu tố làm thay đổi kết quả: tenant, authorization scope, locale, version hoặc query parameters có ảnh hưởng. Key thiếu tenant hoặc permission dimension có thể làm trả dữ liệu của người dùng khác.

Đồng thời, một tenant không nên chiếm toàn bộ cache hoặc in-flight load budget. Có thể áp dụng:

- Per-tenant resident weight quota.
- Per-tenant concurrent load limit.
- Per-tenant waiter/request limit.
- Fair scheduling giữa tenant.
- Global hard cap làm lớp bảo vệ cuối.

Nếu dùng nhiều cache riêng, tính tổng capacity của chúng. Nhiều cache mỗi cái có max weight riêng có thể cộng lại vượt memory budget process.

## 11. Dữ liệu giữ lâu và cache invalidation

Cache resident là dữ liệu có lifetime dài hơn request. Cần định nghĩa rõ:

- Ai có quyền invalidate?
- Update nguồn dữ liệu có phát event không?
- Entry có version hay generation không?
- Một load cũ hoàn tất muộn có thể ghi đè dữ liệu mới không?
- Cache refresh thất bại thì giữ stale value bao lâu?

Một race thường gặp:

1. Load A bắt đầu đọc version 1.
2. Database update lên version 2 và cache bị invalidate.
3. Load B đọc version 2 rồi cache value mới.
4. Load A hoàn tất muộn và ghi đè cache bằng version 1.

Giải pháp có thể là version/generation check khi publish, compare-and-set theo version, hoặc không cho load cũ ghi nếu generation đã thay đổi. Invalidation phải phối hợp với in-flight map; xóa cache entry mà không kiểm soát load đang chạy có thể để load cũ đưa dữ liệu stale trở lại.

## 12. Không để caller giữ cache value quá lâu

Eviction khỏi cache chỉ loại reference do cache sở hữu. Nếu caller giữ value trong field, session hoặc collection khác, object vẫn sống. Cache max weight không giới hạn mọi reference bên ngoài cache.

Tránh:

- Lưu cache value trong singleton collection không có eviction.
- Trả mutable object rồi cho caller sửa trực tiếp bản cache.
- Giữ snapshot lớn trong request/session lâu hơn cần thiết.
- Cache một object graph tham chiếu tới request, classloader hoặc resource có lifecycle ngắn.

Ưu tiên immutable cached value hoặc copy DTO khi caller cần mutation. Nếu object có resource như stream, file handle hoặc buffer lease, không đưa trực tiếp vào cache nếu cache không quản lý lifecycle resource đó.

## 13. TTL không thay thế giới hạn weight

TTL giới hạn tuổi entry; weight giới hạn lượng resident data. Một cache có TTL 10 phút vẫn có thể nhận hàng triệu entry trong 10 phút nếu request rate cao. Một cache có max weight nhưng không expiry có thể giữ entry ít dùng cho tới khi bị eviction.

Thường cần phối hợp:

- Maximum weight/size để hard-bound cache resident theo policy.
- Expiry để giới hạn tuổi dữ liệu.
- Admission để tránh scan pollution.
- Invalidation để cập nhật sớm theo nghiệp vụ.
- Refresh để giảm cache miss burst.

Nếu dữ liệu phải luôn mới, không dùng stale-while-revalidate chỉ vì nó giảm tải. Freshness là một ràng buộc nghiệp vụ cần được giữ đúng.

## 14. Metrics cần theo dõi

| Nhóm | Metric |
|---|---|
| Cache | Estimated weight, entry count, hit/miss, eviction, expiry |
| Load | In-flight distinct keys, active loads, queued loads |
| Waiters | Caller count chờ mỗi key, tổng waiter count |
| Memory | In-flight bytes, decoded bytes, heap/direct memory |
| Latency | Load duration, cache lookup latency, waiter duration |
| Failure | Load error, timeout, rejection, cancellation |
| Refresh | Refresh success/failure, stale response count |
| Admission | Rejected load, oversized entry, tenant quota rejection |
| Backend | Request rate, latency, connection pool wait, error rate |

Theo dõi cache hit ratio cùng backend load và latency; hit ratio cao không đảm bảo memory an toàn. Một cache có thể hit tốt nhưng giữ entry rất lớn. Ngược lại, miss tăng có thể làm in-flight bytes và backend concurrency tăng nhanh.

Không dùng raw cache key hoặc tenant ID làm metric label nếu cardinality lớn. Dùng cache name, workload class và error category ổn định; trace/log có sampling để điều tra key cụ thể.

## 15. Quy trình điều tra memory tăng khi cache miss

1. Xem heap, direct memory và container RSS cùng thời điểm.
2. Xem cache estimated weight, entry count, eviction và expiry.
3. Đo in-flight distinct keys, active/queued loads và in-flight bytes.
4. Xem response size và decoded object size theo percentile.
5. Kiểm tra single-flight có gom đúng cùng key không.
6. Kiểm tra executor queue có bounded và có rejection policy không.
7. Tìm retry queue, waiter và request context bị giữ lâu.
8. Xem cache admission có nhận payload lớn hoặc key scan không.
9. Kiểm tra load cũ có ghi đè dữ liệu mới sau invalidation không.
10. Giảm load concurrency/admission nếu memory hoặc backend đang quá tải.
11. Xác minh in-flight bytes giảm sau completion/failure/cancel.
12. Xác minh cache resident không vượt weight budget và stale entries được loại theo policy.

Nếu heap dump không cho thấy vùng tăng nhưng RSS/direct memory tăng, kiểm tra buffer/native allocation của loader/client library. Nếu heap tăng cùng số future/waiter, tìm pipeline đang giữ request context hoặc kết quả chưa được consume.

## 16. Load test cho cache và in-flight budget

Một bài test cần có các kịch bản:

1. Warm cache với phân bố key nóng/lạnh.
2. Burst nhiều request cùng một key đang miss.
3. Burst nhiều key khác nhau cùng miss.
4. Expire đồng loạt nhiều entry phổ biến.
5. Backend chậm hoặc lỗi trong lúc nhiều load đang chờ.
6. Response lớn, response nhỏ và response vượt max size.
7. Executor queue đầy và task bị reject.
8. Caller timeout/cancel trong khi shared load vẫn chạy.
9. Invalidation xảy ra khi load cũ đang in-flight.
10. Nhiều tenant cạnh tranh resident và load budget.

Đo peak heap/direct memory, in-flight bytes, active loads, waiter count, cache weight, backend concurrency, p95/p99 latency và rejection. Sau khi burst kết thúc, xác nhận in-flight count/bytes trở về baseline và cache resident nằm trong budget.

## 17. Những sai lầm thường gặp

1. **Chỉ giới hạn cache resident:** response đang tải vẫn có thể làm cạn memory.
2. **Chỉ giới hạn số load:** một response lớn vẫn có thể chiếm quá nhiều bytes.
3. **Single-flight nhưng không giới hạn distinct keys:** hàng nghìn key khác nhau vẫn tạo hàng nghìn load.
4. **Executor queue không giới hạn:** task chờ giữ request context và memory.
5. **Đọc hết response rồi mới kiểm tra size:** memory đã bị cấp phát trước admission check.
6. **Chỉ dùng TTL:** traffic key mới có thể lấp cache rất nhanh.
7. **Chỉ dùng maximum size:** entry lớn nhỏ khác nhau làm memory khó dự đoán.
8. **Tin weight là heap size chính xác:** object overhead và retained graph có thể bị bỏ sót.
9. **Cache lỗi backend như absence:** tạo kết quả sai sau khi backend phục hồi.
10. **Caller cancel shared future:** làm hỏng load mà caller khác đang chờ.
11. **Không remove in-flight entry khi lỗi:** key bị kẹt ở trạng thái loading.
12. **Không xử lý executor rejection:** permit hoặc future có thể bị leak.
13. **Refresh đồng loạt:** tạo cache stampede.
14. **Load cũ ghi sau invalidation:** dữ liệu mới bị ghi đè bằng stale value.
15. **Eviction đồng nghĩa object đã GC:** caller khác vẫn có thể giữ reference.
16. **Một tenant chiếm toàn bộ cache/load budget:** workload khác bị starvation.

## 18. Checklist giới hạn cache và dữ liệu đang tải

- Cache có maximum size hoặc maximum weight phù hợp.
- Weight phản ánh retained cost ước lượng và có headroom.
- Có TTL/expiry và invalidation theo freshness semantics.
- Admission policy xử lý oversized entry và scan pollution.
- Có single-flight cho cùng key.
- Distinct in-flight loads bị giới hạn.
- In-flight bytes và max response size được giới hạn.
- Loader executor có bounded queue và rejection policy.
- Permit được reserve trước khi submit và release trên success/failure/rejection.
- Caller cancellation không vô tình cancel shared load.
- Retry/refresh có concurrency, deadline và byte budget.
- Invalidation phối hợp với in-flight load/version để tránh stale overwrite.
- Cache key giữ đúng tenant và authorization scope.
- Có quota/fairness khi nhiều tenant dùng chung cache.
- Theo dõi cache weight, in-flight bytes, waiter count, heap và direct memory.
- Load test có burst cùng key, nhiều key khác nhau, backend chậm và cancellation.
- Sau tải, cache resident và in-flight usage trở về giới hạn dự kiến.

Cache và dữ liệu đang tải là hai phần khác nhau của memory footprint. Khi cache có giới hạn weight/expiry, load pipeline có single-flight và admission control, response bị giới hạn theo byte, executor queue bounded và mọi permit được release trên mọi đường kết thúc, ứng dụng vừa tái sử dụng dữ liệu hiệu quả vừa tránh để cache miss burst chiếm hết heap, off-heap memory, thread và connection.
