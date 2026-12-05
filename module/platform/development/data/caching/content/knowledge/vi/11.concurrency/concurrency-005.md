# Chia sẻ kết quả hoặc lỗi tải giữa các yêu cầu đồng thời

> **Chương:** Đồng thời  
> **Module:** DATA_CACHING

Cache làm giảm độ trễ và áp lực lên database/API khi cùng dữ liệu được đọc nhiều lần. Nhưng lúc một key chưa có giá trị hoặc vừa hết hạn, hàng chục request có thể cùng đi tới nhánh **cache miss**. Nếu mọi request tự tải nguồn, hệ thống thực hiện nhiều công việc trùng lặp. Giải pháp thường dùng là **chia sẻ một tác vụ tải đang chạy** (*single-flight*, *request coalescing*) cho các request đồng thời có cùng key.

Một điểm rất dễ bỏ sót: tác vụ được chia sẻ không phải lúc nào cũng thành công. Nếu lần tải duy nhất gặp timeout, bị từ chối hoặc trả lỗi, **những người đang chờ cũng cần nhận được kết quả thất bại tương ứng**. Hệ thống phải phân biệt lỗi nguồn với dữ liệu rỗng hợp lệ, dọn trạng thái sau lỗi và tránh để hàng loạt follower lập tức phát động một cơn bão retry mới.

Trong module **DATA_CACHING**, mục tiêu là giảm độ trễ và tải nguồn mà vẫn kiểm soát **tính đúng đắn, độ mới và dung lượng**. Bài này tập trung vào cách chia sẻ **kết quả hoặc lỗi của một lần tải đồng thời**; đồng thời kết nối với cache key, TTL, eviction, invalidation, chống cache stampede, Caffeine, Redis, Spring Cache và đo lường hiệu quả vận hành.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô tả các vai trò **leader**, **follower**, **tác vụ in-flight** và vòng đời hoàn tất của chúng.
2. Phân biệt việc **chia sẻ future của một lượt tải** với việc **cache giá trị** và **cache lỗi**.
3. Thiết kế cách truyền thành công, không tìm thấy, null hợp lệ và lỗi nguồn tới các request cùng key.
4. Xử lý timeout, hủy request, ngắt thread và cleanup mà không làm hỏng công việc chung.
5. Sử dụng API Caffeine, Spring Cache và một bảng in-flight cục bộ khi dùng Redis cache-aside.
6. Tránh bão retry, lỗi lặp vô hạn, sai cache key và ghi đè dữ liệu sau invalidation.
7. Kiểm thử concurrency và đánh giá bằng số lần tải thực, follower, lỗi, p95/p99 và tải hệ thống nguồn.

## 2. Bài toán: một key, nhiều request, một kết quả

Giả sử key `tenant:acme:product:42` vừa hết TTL. Trong 80 ms tiếp theo, có 100 request cùng tới. Một lần tải database mất 100 ms.

**Không chia sẻ lượt tải:**

~~~text
Request 1   -> cache MISS -> DB SELECT product:42 -> response
Request 2   -> cache MISS -> DB SELECT product:42 -> response
Request 3   -> cache MISS -> DB SELECT product:42 -> response
...
Request 100 -> cache MISS -> DB SELECT product:42 -> response

Có thể có tới 100 công việc nguồn trùng nhau.
~~~

**Chia sẻ tác vụ đang chạy:**

~~~text
Request 1   -> MISS -> leader -> DB SELECT product:42 --+
Request 2   -> MISS -> follower, chờ --------------------+
Request 3   -> MISS -> follower, chờ --------------------+ -> cùng một completion
...
Request 100 -> MISS -> follower, chờ --------------------+

Trong một đợt concurrent miss, chỉ có một source load cho key này
trong phạm vi bộ điều phối in-flight.
~~~

Nếu nguồn thành công, các follower dùng chung **giá trị được hoàn thành**. Nếu nguồn lỗi, chúng cần nhận **tín hiệu thất bại từ tác vụ chung**. Chúng không nên tự động chạy 99 truy vấn khác trong cùng thời gian chờ.

**Không nhầm hiệu quả:** 99 follower có thể đều đã thấy cache miss. Chúng không biến thành 99 cache hit. Và vì phải chờ leader, độ trễ từng follower **không giảm xuống bằng độ trễ cache hit**. Lợi ích là bớt công việc dư thừa, giảm cạnh tranh tài nguyên và giúp hệ thống ổn định hơn dưới tải.

## 3. Leader, follower và in-flight completion

Một bản đồ in-flight thường có hình thức:

~~~text
inFlight = {
  "tenant:acme:product:42" -> Future<LookupResult> (đang chạy),
  "tenant:acme:product:43" -> Future<LookupResult> (đang chạy)
}
~~~

- **Leader:** request đầu tiên đăng ký được tác vụ cho key. Nó thực sự thực hiện phép tải và quyết định trạng thái hoàn tất.
- **Follower:** request thấy key đã có tác vụ in-flight. Nó chờ cùng future/promise thay vì chạy loader thứ hai.
- **Completion:** sự kiện future chuyển sang một trạng thái cuối: thành công với giá trị, thất bại với lỗi hoặc bị hủy theo cơ chế đã xác định.
- **Cleanup:** sau khi tác vụ kết thúc, entry in-flight được dọn. Request đến sau đó có thể đọc cache hoặc tạo một lượt tải mới.

~~~mermaid
flowchart TD
    A[Request đọc cache] --> B{Cache có entry hợp lệ?}
    B -->|Có| C[Trả giá trị cache]
    B -->|Không| D{Key đã có tác vụ in-flight?}
    D -->|Có| E[Follower đăng ký chờ cùng future]
    D -->|Không| F[Đăng ký leader theo key một cách nguyên tử]
    F --> G[Leader kiểm tra lại cache khi cần]
    G --> H{Đã có giá trị?}
    H -->|Có| I[Hoàn thành future thành công]
    H -->|Không| J[Thực hiện một lượt tải nguồn]
    J --> K{Tải nguồn thành công?}
    K -->|Có| L[Cache kết quả hợp lệ theo chính sách]
    L --> I
    K -->|Không| M[Hoàn thành future bằng lỗi]
    I --> N[Dọn in-flight]
    M --> N
    N --> O[Leader và follower nhận kết quả hoặc lỗi]
    E --> O
~~~

**Điều kiện quan trọng:** thao tác chọn leader phải **nguyên tử theo key** (ví dụ `putIfAbsent`). Hai request không được cùng đọc “chưa có future” rồi cùng công bố mình là leader bằng chuỗi check-then-act không nguyên tử.

## 4. Chia sẻ kết quả không đồng nghĩa cache kết quả

| Khái niệm | Tồn tại khi nào? | Giữ cái gì? | Yêu cầu sau khi hoàn tất? |
| --- | --- | --- | --- |
| **In-flight single-flight** | Trong khoảng một lượt tải đang chạy. | Tác vụ/future và trạng thái hoàn tất. | Dọn đúng để request sau có thể tiếp tục theo chính sách. |
| **Cache kết quả thành công** | Sau khi tải thành công và có entry hợp lệ. | Giá trị để tái sử dụng qua nhiều đợt request. | TTL/eviction/invalidation quyết định còn dùng được hay không. |
| **Negative cache** | Sau khi nguồn xác nhận đối tượng thật sự không tồn tại. | Giá trị nghiệp vụ `ABSENT` hoặc sentinel. | TTL thường ngắn và invalidate khi đối tượng được tạo. |
| **Cache lỗi có kiểm soát** | Khi hệ thống chủ động áp dụng chính sách hạn chế retry. | Trạng thái thất bại tạm thời, nếu được thiết kế rõ. | Rất thận trọng với TTL, phạm vi, phục hồi và thông báo cho client. |

Một future hoàn tất bằng lỗi có thể được **mọi follower hiện tại** quan sát. Nhưng không có nghĩa lỗi cần được giữ trong cache 5 phút. Thông thường, **exception của nguồn không được cache như dữ liệu nghiệp vụ thành công**; in-flight được dọn để lần sau có khả năng phục hồi, còn tần suất retry được điều tiết bằng backoff/circuit breaker/giới hạn tải khi cần.

### Dòng thời gian

~~~text
t=0ms   A miss, làm leader, bắt đầu DB call.
t=5ms   B miss, lấy cùng future.
t=8ms   C miss, lấy cùng future.
t=80ms  DB call hoàn tất: FOUND product:42.
t=81ms  Future hoàn thành; A, B, C nhận dữ liệu; cache giữ giá trị.
t=90ms  D tới: cache HIT, không vào cùng future cũ.
~~~

Nếu ở `t=80ms` DB timeout, A/B/C đang chờ cùng future sẽ nhận lỗi. Nếu D tới **sau khi future lỗi đã bị dọn**, D có thể mở lượt tải mới — đây là lý do phải phân biệt **gộp lỗi trong một đợt** với **điều tiết retry giữa các đợt**.

## 5. Phân loại kết quả trước khi thiết kế API

Không nên dùng một giá trị `null` để diễn đạt mọi trạng thái:

| Tình huống | Ý nghĩa | Có thể hoàn thành future thành công? | Có nên cache như dữ liệu? |
| --- | --- | --- | --- |
| `FOUND(product)` | Nguồn xác nhận có đối tượng. | Có. | Có, nếu policy cho phép. |
| `EMPTY(list)` | Nguồn trả kết quả danh sách rỗng hợp lệ. | Có. | Có, với TTL/độ mới phù hợp. |
| `PRESENT_NULL` | Nguồn có giá trị nghiệp vụ null thực sự hợp lệ. | Có, bằng sentinel/kiểu tường minh. | Tùy backend và chính sách. |
| `ABSENT` | Nguồn đã xác nhận không tồn tại. | Có, bằng kiểu kết quả tường minh. | Có thể negative-cache ngắn hạn. |
| `FAILURE(timeout/503/DB error)` | Không tải được trạng thái nguồn tin cậy. | **Không phải thành công nghiệp vụ.** | Thường **không** cache như `ABSENT`/`EMPTY`. |
| `CANCELLED` | Một caller hoặc tác vụ đã bị hủy. | Tùy scope hủy. | Không phải giá trị nghiệp vụ. |

Một kiểu kết quả đơn giản dùng Java 17:

~~~java
sealed interface LookupResult
    permits LookupResult.Found, LookupResult.Absent {
    record Found(ProductDto product) implements LookupResult {}
    record Absent() implements LookupResult {}
}
~~~

Trong ví dụ này, future có kiểu `CompletableFuture<LookupResult>`:

- Tải tìm thấy: hoàn thành bằng `Found`.
- Nguồn xác nhận không tồn tại: hoàn thành bằng `Absent`.
- Tải nguồn thất bại: `completeExceptionally(exception)`, **không** biến thành `Absent`.

Nếu cần phân biệt “có record nhưng trường value là null”, có thể bổ sung một biến thể `PresentNull`. Chú ý cache backend thường không hỗ trợ value null trực tiếp; kiểu result object giúp tránh nhập nhằng.

## 6. Thành công và lỗi cần được phát ra như thế nào?

Giả sử ba follower đang chờ leader:

~~~text
leader:   loadProduct(42)
follower: chờ cùng completion
follower: chờ cùng completion
follower: chờ cùng completion
~~~

Khi loader trả `Found(product)`, mỗi follower có thể đọc cùng value bất biến. Khi loader ném `SocketTimeoutException` hoặc một exception nghiệp vụ, completion phải chuyển thành trạng thái thất bại.

**Cần tách hai tầng lỗi:**

1. **Lỗi của tác vụ tải nguồn:** nguyên nhân kỹ thuật/miền lỗi mà in-flight coordinator chia sẻ giữa người đang chờ.
2. **Lỗi trả về từng request HTTP:** mapping sang status/body phù hợp cho caller. Không nhất thiết trả nguyên exception hoặc stack trace nguồn cho client.

Một failure chung có thể được ánh xạ ra:

~~~text
Leader DB timeout -> CompletionException / ExecutionException
                  -> follower A: HTTP 503 + requestId A
                  -> follower B: HTTP 503 + requestId B
                  -> follower C: HTTP 503 + requestId C
~~~

Điều này cho phép **chia sẻ nguyên nhân lỗi** mà vẫn giữ correlation ID, trace/span, deadline và quyền truy cập của **từng request riêng**. Không nên cache/chia sẻ nguyên cả response HTTP đã gắn dữ liệu request khác, token xác thực hoặc thông tin nhạy cảm.

### Lỗi chung có thể lan rộng

Gộp tải tránh 100 lần gọi database, nhưng một failure của leader có thể ảnh hưởng cả 100 request. Đây là **failure fan-out** chứ không phải 100 nguyên nhân lỗi độc lập. Monitoring nên đo **một source load thất bại** và **N request bị ảnh hưởng**, không nhầm hai đại lượng này.

## 7. Một mẫu single-flight bằng CompletableFuture trong một JVM

Khi cache/backend chưa hỗ trợ gộp tải đầy đủ theo nhu cầu chia sẻ cả lỗi, có thể xây dựng bảng `inFlight`:

~~~java
import java.util.concurrent.Callable;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ExecutionException;

public final class SingleFlight<K, V> {
    private final ConcurrentHashMap<K, CompletableFuture<V>> inFlight =
        new ConcurrentHashMap<>();

    public V call(K key, Callable<V> loader) throws Exception {
        CompletableFuture<V> mine = new CompletableFuture<>();
        CompletableFuture<V> existing =
            inFlight.putIfAbsent(key, mine);

        if (existing == null) {
            // Chỉ một leader chạy loader cho key đang được quản lý.
            try {
                V value = loader.call();
                mine.complete(value);
                return value;
            } catch (Throwable failure) {
                mine.completeExceptionally(failure);
                if (failure instanceof Error error) throw error;
                if (failure instanceof Exception error) throw error;
                throw new RuntimeException(failure);
            } finally {
                // Chỉ xóa entry thuộc lần tải này.
                inFlight.remove(key, mine);
            }
        }

        // Follower không chạy loader.
        try {
            return existing.get();
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw e;
        } catch (ExecutionException e) {
            Throwable cause = e.getCause();
            if (cause instanceof Error error) throw error;
            if (cause instanceof Exception error) throw error;
            throw new RuntimeException(cause);
        }
    }
}
~~~

Đây là **mẫu minh họa cơ chế**, không phải một thư viện production hoàn chỉnh. Nó dùng loader đồng bộ, không có timeout nguồn, giới hạn in-flight keys, bảo vệ recursion hoặc cơ chế backpressure. Các caller phải bảo đảm key đúng phạm vi và bổ sung giám sát. Nếu leader bị treo trong I/O, mọi follower có thể chờ vô hạn.

### Vì sao `putIfAbsent` quan trọng?

Hai request cùng miss:

~~~text
Sai:
  A: if map.get(key) == null -> true
  B: if map.get(key) == null -> true
  A: map.put(key, futureA)
  B: map.put(key, futureB)
  -> cả A và B đều nạp nguồn.

Đúng:
  A: putIfAbsent(key, futureA) -> null       -> leader
  B: putIfAbsent(key, futureB) -> futureA    -> follower
~~~

### Vì sao dọn trong `finally`?

Tác vụ lỗi không được ở mãi trong in-flight map như một future thất bại vĩnh viễn, trừ khi **có chính sách failure cache riêng, có thời hạn và phục hồi rõ ràng**. `inFlight.remove(key, mine)` cũng bảo vệ khỏi xóa nhầm một future mới nếu sau này implementation thêm cơ chế timeout/replace phức tạp.

### Một khoảng chuyển trạng thái nhỏ

Trong mẫu, future được hoàn thành **trước khi** mục in-flight bị xóa. Request đến vào đúng khoảng này có thể nhận cùng completion đã kết thúc thay vì tạo lượt mới. Đây là điều thường chấp nhận được trong phạm vi một đợt request cạnh tranh. Không được diễn giải thiết kế thành bảo đảm chỉ có đúng một lần tải cho **mọi request ở mọi thời điểm**.

## 8. Kết hợp với Redis cache-aside

Redis `GET`/`SET` không tự gộp việc gọi repository của nhiều request đang miss. Có thể kết hợp **cache dùng chung** và **single-flight cục bộ**:

~~~java
private final SingleFlight<String, LookupResult> flights =
    new SingleFlight<>();

LookupResult getProduct(String tenantId, long id) throws Exception {
    String key = tenantId + ":product:" + id;

    // Cache adapter trả null CHỈ khi không có mapping.
    LookupResult cached = redisAdapter.get(key);
    if (cached != null) return cached;

    return flights.call(key, () -> {
        // Kiểm tra lại sau khi một leader được chọn.
        LookupResult secondRead = redisAdapter.get(key);
        if (secondRead != null) return secondRead;

        // Repo trả Found/Absent; lỗi nguồn được ném exception.
        LookupResult loaded = repository.lookup(tenantId, id);

        Duration ttl = loaded instanceof LookupResult.Absent
            ? Duration.ofSeconds(15)
            : Duration.ofMinutes(5);

        redisAdapter.put(key, loaded, ttl);
        return loaded;
    });
}
~~~

Trong ví dụ, `redisAdapter` và `repository` là abstraction giả định. Phải xác định rõ:

- Redis adapter trả `null` **chỉ** cho cache miss, không dùng null để biểu diễn `ABSENT` hợp lệ.
- `repository.lookup` trả `LookupResult` khi truy vấn thành công; **ném exception** khi database timeout hoặc lỗi.
- `redisAdapter.put` có thể thất bại sau khi nguồn đã đọc thành công. Cần quyết định: có trả kết quả đã tải nhưng ghi nhận lỗi cache không, hay coi toàn tác vụ thất bại? Không có lựa chọn duy nhất cho mọi nghiệp vụ.
- Nếu Redis bị lỗi tại bước đọc đầu, chính sách fallback phải rõ ràng; không mặc định mọi exception đọc Redis đều tương đương miss.
- Bảng `flights` chỉ gộp những request **trong một instance**. Nhiều instance có thể tạo các leader riêng dù cùng dùng Redis.

**Quan trọng:** các con số TTL 15 giây và 5 phút là minh họa, không phải mặc định tốt cho mọi sản phẩm. Negative cache cần được invalidate khi sản phẩm mới xuất hiện, còn cache chi tiết cần được cập nhật/xóa đúng sau commit.

## 9. Kết quả tải thành công nhưng ghi cache thất bại: chia sẻ cái gì?

Một lần tải có thể có hai phần:

~~~text
1. DB SELECT thành công -> có ProductDto version 9.
2. Redis SET timeout -> không biết entry đã được ghi hay chưa.
~~~

Nếu hợp đồng API chỉ yêu cầu **trả dữ liệu đúng**, việc báo lỗi toàn bộ request chỉ vì Redis không ghi được có thể làm giảm availability mà không cần thiết. Một lựa chọn là:

1. Leader tải nguồn và nhận result đáng tin.
2. Thử ghi cache; nếu lỗi, **ghi metric/log** `cache_write_failure`.
3. Hoàn thành future bằng **result nguồn** để follower dùng chung, nếu không vi phạm tính đúng đắn.
4. Không giả vờ đã có cache hit; các request đến sau có thể cần tải lại hoặc phải được điều tiết.

Ngược lại, nếu nghiệp vụ cần **công bố cache gắn với một giao thức nhất quán bắt buộc**, có thể xem lỗi ghi cache là lỗi của thao tác tổng thể theo contract, hoặc thực hiện fallback có kiểm soát. Phải phân biệt **source load failure** với **cache population failure** khi đo và xử lý.

Pseudocode:

~~~java
LookupResult loaded = repository.lookup(tenantId, id);
try {
    redisAdapter.put(key, loaded, ttlFor(loaded));
} catch (CacheWriteException ex) {
    metrics.cacheWriteFailures().increment();
    logger.warn("Cache population failed", ex);
    // Nếu hợp đồng cho phép: vẫn trả loaded.
}
return loaded;
~~~

Không dùng catch rộng để **nuốt lỗi đọc database**. Logic fallback chỉ áp dụng đúng loại lỗi và yêu cầu nhất quán đã định nghĩa.

## 10. Caffeine: gộp lần tính thành công, hiểu rõ nhánh lỗi

Với cache cục bộ Caffeine:

~~~java
Cache<String, ProductDto> products = Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterWrite(Duration.ofMinutes(5))
    .recordStats()
    .build();

ProductDto getProduct(String tenantId, long id) {
    String key = tenantId + ":product:" + id;

    return products.get(key, ignored ->
        repository.loadProduct(tenantId, id));
}
~~~

`Cache.get(key, mappingFunction)` điều phối việc tính entry **nguyên tử theo key**. Trên cache miss, không nên có nhiều mapping function cạnh tranh **đang tính cùng key** một lúc theo API này. Tuy nhiên:

- Khi loader thành công, Caffeine có thể lưu value để các lượt đọc sau hit.
- Nếu loader ném exception, không có value thành công để cache. Những request đang đợi có thể quan sát lỗi, **nhưng không được giả định tất cả request đến gần nhau đều luôn nhận cùng một exception từ đúng một lần loader**; tùy thời điểm và thực thi, request đến sau khi lần tính thất bại có thể khởi động lần tính mới.
- Nếu loader trả `null`, Caffeine không lưu mapping null. Request sau có thể miss lại; nên dùng sentinel cho not found hợp lệ nếu muốn negative caching.
- `get` giúp đơn giản hóa đồng bộ tạo value; nếu cần quy định **mọi follower đồng thời nhận chính xác một completion thất bại**, bảng future ở lớp ứng dụng hoặc API bất đồng bộ phù hợp có thể cho phép kiểm soát rõ hơn.

Đây là khác biệt quan trọng giữa **“không tính cùng key đồng thời”** và **“mọi request trong cửa sổ lỗi nhận cùng một tác vụ/future”**. Không có một phạm vi in-flight xác định, các lỗi xảy ra nhanh có thể dẫn tới nhiều lần tính **nối tiếp** ngay trong cùng đợt request.

### AsyncLoadingCache và future dùng chung

Khi loader trả `CompletableFuture`:

~~~java
AsyncLoadingCache<String, ProductDto> products =
    Caffeine.newBuilder()
        .maximumSize(10_000)
        .expireAfterWrite(Duration.ofMinutes(5))
        .buildAsync((key, executor) ->
            repository.loadAsync(key));

CompletableFuture<ProductDto> a =
    products.get("tenant:acme:product:42");
CompletableFuture<ProductDto> b =
    products.get("tenant:acme:product:42");
~~~

`repository.loadAsync` là phương thức giả định trả future của lượt tải. Với những lượt `get` cùng key và cùng entry đang tải, caller có thể quan sát **cùng quá trình bất đồng bộ**. Nếu future hoàn thành exceptionally, những người đang giữ future đó nhận failure; entry nạp thất bại không được xem như một value thành công có TTL. Các lượt đến sau khi failure được xử lý/loại khỏi cache có thể tải lại.

**Cancellation:** không nên gọi `a.cancel(true)` một cách mù quáng khi một request HTTP ngừng chờ, vì future đang được dùng chung có thể còn phục vụ `b` và những người khác. Nên tách future dùng chung khỏi promise riêng của từng request nếu cần timeout/hủy riêng.

## 11. Spring Cache: @Cacheable(sync = true) và giới hạn

Spring Cache cho phép:

~~~java
@Service
public class ProductService {
    private final ProductRepository repository;

    public ProductService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "productDetails",
               key = "#p0 + ':' + #p1",
               sync = true)
    public ProductDto findDetail(String tenantId, Long productId) {
        return repository.loadProduct(tenantId, productId);
    }
}
~~~

`sync = true` yêu cầu cache provider **đồng bộ việc tải entry cho cùng key** nếu provider hỗ trợ. Với backend Caffeine phù hợp, nó giúp giảm đồng thời thực thi method khi miss. Nhưng:

1. `sync = true` là **gợi ý cho provider**; phải kiểm tra cache manager cụ thể và đường gọi thực tế.
2. Không đồng nghĩa có **future lỗi giữ lại** cho mọi caller đồng thời nếu loader ném exception; failure, retry và wrapper exception phụ thuộc provider.
3. Không dùng đồng thời `sync = true` với `unless`; cũng có các giới hạn khi khai báo nhiều cache.
4. Với Spring proxy mặc định, **self-invocation** không đi qua interceptor nên annotation có thể không thực thi.
5. Caffeine cục bộ chỉ đồng bộ **một JVM**, không ngăn những instance khác cùng tải nguồn.
6. `@Cacheable` xử lý cache lookup/load, **không** quyết định chính sách HTTP lỗi/timeout, circuit breaker hay tính đúng đắn khi DB transaction đang thay đổi.

Nếu yêu cầu cứng là “các request cùng miss phải chờ một future và cùng nhận failure cụ thể”, hãy thiết kế coordinator rõ ràng ở service hoặc dùng API bất đồng bộ có ngữ nghĩa kiểm soát phù hợp. Không suy diễn rằng chỉ thêm annotation đã giải quyết toàn bộ retry storm.

## 12. Timeout của follower khác timeout của loader

Giả sử leader gọi database với timeout nguồn 2 giây. Follower A chỉ còn **100 ms** trong deadline HTTP; follower B còn **800 ms**; leader còn **2 giây** cho công việc nguồn.

~~~text
t=0ms    leader bắt đầu query DB
t=20ms   follower A tham gia, budget chờ 100ms
t=30ms   follower B tham gia, budget chờ 800ms
t=120ms  follower A hết deadline -> ngừng đợi và trả timeout
t=240ms  DB hoàn thành -> leader và B nhận kết quả
~~~

**Follower A hết thời gian chờ không đồng nghĩa leader phải bị hủy.** Nếu A hủy luôn future chung, B có thể mất kết quả dù DB sắp trả về. Phải phân biệt:

| Loại giới hạn | Áp dụng cho | Khi hết hạn nên làm gì? |
| --- | --- | --- |
| **Request deadline** | Một HTTP/RPC caller. | Ngừng chờ cho caller đó; không tự phá future chung. |
| **Follower wait timeout** | Thời gian một follower chấp nhận đợi completion. | Trả lỗi/chọn fallback có quy tắc, không tự động chạy loader khác. |
| **Source I/O timeout** | Một lượt gọi database/API của leader. | Kết thúc loader bằng lỗi được chia sẻ; tài nguyên nguồn phải có giới hạn. |
| **In-flight lease/watchdog** | Vòng đời một task đang quản lý. | Cần dọn/hủy an toàn, tránh task treo mãi và tránh xóa task mới. |
| **Retry backoff** | Khoảng cách trước lần tải tiếp theo sau lỗi. | Ngăn request đến sau thất bại mở lại tải ngay lập tức hàng loạt. |

Trong mẫu `SingleFlight` đồng bộ, `existing.get()` chờ **không giới hạn**. Production cần deadline và xử lý overload; `existing.get(timeout, unit)` chỉ giới hạn follower chờ, **không tự dừng** loader đang chạy. Với mã bất đồng bộ, dùng wrapper future/tác vụ phụ cho deadline từng request và không biến timeout của follower thành cancellation của shared source.

## 13. Khi leader bị gián đoạn hoặc process gặp sự cố

**Leader trả exception:** có thể hoàn thành shared future bằng `completeExceptionally`, follower nhận failure; dọn mục in-flight sau completion.

**Leader thread bị interrupt:** nếu loader tôn trọng interruption, nó có thể ném `InterruptedException`. Cần giữ interrupt flag khi thích hợp và bảo đảm future không bị bỏ dở. Không được catch rồi bỏ qua mà không hoàn thành completion.

**Leader bị treo do I/O:** nếu client nguồn không có timeout, task có thể giữ map vô hạn, follower liên tục chờ. Nên áp dụng source timeout, deadline, giới hạn concurrency, cảnh báo task lâu và cleanup có điều kiện.

**Instance crash:** mọi future trong RAM bị mất. Các request kết nối tới instance có thể thất bại; instance mới tạo lượt load mới. Single-flight cục bộ **không cung cấp khôi phục công việc bền vững**, cũng không phải hàng đợi tác vụ.

**Hệ thống nhiều instance:** nếu ba JVM cùng miss một key Redis, có thể có ba leader, mỗi JVM một leader riêng. Nếu muốn đồng bộ toàn cụm, cần distributed coordination hoặc chấp nhận tải trùng giới hạn. Distributed lock phải có owner, timeout/lease, kiểm tra cache sau khi lấy khóa và bảo vệ khi lease hết hạn; nó không tự làm kết quả/lỗi phát tới mọi caller.

## 14. Lỗi chung có thể gây bão retry kế tiếp

Một single-flight cho 500 request giúp tránh 499 lượt gọi nguồn trong một đợt, nhưng nếu loader thất bại và các client đồng loạt retry sau 100 ms, một đợt mới lại hình thành:

~~~text
Đợt 1: 500 request -> 1 leader -> DB timeout -> 500 response lỗi
                                      |
                                  client retry
                                      v
Đợt 2: 450 request -> 1 leader -> DB timeout -> 450 response lỗi
                                      |
                                  tiếp tục retry ...
~~~

Ngay cả khi mỗi đợt chỉ có một query, **một query liên tiếp không ngừng** vẫn gây áp lực khi DB đang lỗi hoặc bị quá tải. Nếu 100 key khác nhau cùng lỗi, còn có thể tạo hàng trăm leader đồng thời.

Giải pháp bổ sung:

| Cơ chế | Vai trò |
| --- | --- |
| **Backoff + jitter** | Tránh các client/leader retry đồng bộ tại cùng một mốc. |
| **Circuit breaker** | Tạm ngăn gọi nguồn khi tỷ lệ lỗi vượt ngưỡng, có cơ chế thử phục hồi. |
| **Global/key concurrency limit** | Không để quá nhiều nguồn load chạy đồng thời cho các key khác nhau. |
| **Bounded queue/backpressure** | Giới hạn số request đang chờ và sử dụng bộ nhớ. |
| **Retry budget** | Giới hạn tổng retry, không biến lỗi tạm thời thành hàng nghìn request. |
| **Stale-if-error có điều kiện** | Nếu nghiệp vụ chấp nhận, trả bản cũ được kiểm soát khi nguồn không thể nạp. |
| **Short-lived failure dampening** | Một khoảng ngắn không gọi lại nguồn ngay sau lỗi, **khác cache absent**; cần policy minh bạch. |

### Có nên cache lỗi trong vài giây?

Không nên mặc định cache `timeout` hay `503` như một giá trị nghiệp vụ. Một cơ chế **failure dampening** hoặc `circuit breaker` có thể cố ý ngăn tái gọi nguồn trong một khoảng ngắn, nhưng phải:

- Phân biệt rõ **FAILURE** với `ABSENT` và `EMPTY`.
- Có thời hạn và điều kiện phục hồi.
- Trả trạng thái lỗi cho request nếu không có fallback hợp lệ.
- Cân nhắc chỉ những lỗi **tạm thời** và thuộc phạm vi phù hợp; lỗi do quyền, input không hợp lệ hay từng tenant khác không nên bị trộn lẫn.
- Không giữ lỗi cũ vô hạn khi nguồn đã hồi phục.

Một `ABSENT` được nguồn xác nhận sau truy vấn thành công có thể negative-cache; đó **không phải** lỗi nguồn cần circuit breaker.

## 15. Chia sẻ stale fallback: khi nào được phép?

Nếu nguồn không tải được nhưng cache có một bản **đã hết hạn** hoặc bản dự phòng, dịch vụ có thể chọn *stale-if-error*:

~~~text
Tại t=0: cache value version 8 đã hết TTL bình thường.
Tại t=1: nhiều request cùng miss, leader thử tải version mới.
Tại t=2: database timeout.
Nếu chính sách cho phép stale trong tối đa 30 giây:
    trả value version 8 với metadata stale/fallback phù hợp.
Nếu không cho phép:
    trả lỗi, không giả làm dữ liệu mới.
~~~

**Không mặc định dữ liệu hết TTL vẫn còn truy xuất được** ở mọi cache provider. Caffeine hoặc Redis có thể đã loại hẳn value; muốn stale fallback phải **thiết kế vùng giữ bản dự phòng** hoặc cơ chế refresh giữ old value có chủ đích.

Các loại dữ liệu dễ cân nhắc stale khi nguồn lỗi: danh mục công khai, bài viết, gợi ý không quan trọng. Những loại dữ liệu thường không nên stale ở quyết định quan trọng: **số dư, hạn mức, quyền truy cập, tồn kho dùng để xác nhận đặt hàng**.

Nếu leader quyết định fallback, có thể chia sẻ một **kết quả fallback có trạng thái** với follower. Không nên âm thầm gắn nhãn `FOUND_FRESH` cho bản đã cũ; độ mới là một phần hợp đồng response.

## 16. Sai key là sai cả dữ liệu lẫn lỗi được chia sẻ

Single-flight điều phối **theo key**. Nếu key không chứa đầy đủ tham số làm đổi kết quả, một request có thể chia sẻ công việc của request **không tương đương**.

Ví dụ không an toàn:

~~~text
inFlight["product:42"] phục vụ đồng thời:
  tenant A / product 42
  tenant B / product 42
~~~

Nếu ID trùng giữa hai tenant, kết quả có thể bị rò chéo tenant. Tương tự:

- Cùng ID nhưng khác locale/tiền tệ.
- Cùng endpoint nhưng khác bộ lọc hoặc scope quyền.
- Cùng tài nguyên nhưng khác version/snapshot yêu cầu.
- Cùng username nhưng khác quyền hoặc dữ liệu đã được cá nhân hóa.

**Quy tắc:** chỉ gộp những request mà theo hợp đồng **có thể dùng chung cùng một source load và cùng một result**. Kiểm tra quyền truy cập vẫn phải thực hiện theo từng caller; không cho một follower hưởng quyền của leader. Lỗi do 403/401 tùy request không nên được chia sẻ cho các request có quyền khác chỉ vì cùng một ID tài nguyên.

## 17. Gộp tải không thay thế bảo vệ tính mới sau invalidation

Giả sử A đang tải version 8; B cập nhật DB version 9 rồi invalidate cache; A hoàn tất chậm và ghi version 8 vào cache:

~~~text
T1  A: cache MISS, bắt đầu DB read version 8.
T2  B: DB COMMIT version 9.
T3  B: invalidate product:42.
T4  A: ghi kết quả version 8, hoàn thành shared future.
T5  Follower của A có thể nhận version 8.
T6  Request sau có thể hit version 8.
~~~

Một tác vụ được chia sẻ rất tốt về **số lần nạp**, nhưng vẫn có thể chia sẻ **một kết quả đã cũ**. Single-flight chỉ bảo đảm không lặp việc đang làm; nó **không đảm bảo kết quả hợp lệ sau thay đổi nguồn**.

Các hướng giải quyết tùy consistency contract:

1. **Version/generation theo key:** loader gắn với thế hệ đã đọc trước khi tải. Khi thế hệ đổi, không công bố kết quả cũ dưới thế hệ mới.
2. **Version-aware cache write:** chỉ ghi khi phiên bản không thấp hơn mốc có thẩm quyền, với so sánh và ghi nguyên tử khi cần.
3. **Read-your-writes barrier:** request sau khi ghi mang minVersion và từ chối result thấp hơn, kể cả completion từ future đang chạy.
4. **Đọc nguồn đủ mới:** fallback từ read replica có lag không được mặc nhiên coi như bản đã cập nhật.
5. **TTL và invalidation sau commit:** giảm cửa sổ stale nhưng không tự chặn race.

**Một follower có yêu cầu version cao hơn leader đã bắt đầu tải** không thể tự động dùng result version thấp hơn. Có thể cần tách flight key theo snapshot/generation hoặc kiểm tra version **trước khi trả** và thực hiện lượt đọc đủ mới, kể cả khi điều đó giảm mức gộp request.

## 18. Quan sát số request chờ và nguồn lỗi

Chỉ theo dõi cache hit rate sẽ bỏ sót hiệu quả của single-flight. Nên đo:

| Metric | Ý nghĩa |
| --- | --- |
| `singleflight_leaders_total` | Số lần thực sự bắt đầu tác vụ theo key. |
| `singleflight_joins_total` | Số request trở thành follower. |
| `singleflight_inflight_keys` | Số key đang có tác vụ. |
| `singleflight_wait_duration` | p50/p95/p99 thời gian follower chờ. |
| `singleflight_success_total` | Số tác vụ nguồn hoàn thành thành công. |
| `singleflight_failure_total` | Số tác vụ nguồn hoàn thành lỗi, phân loại timeout/connection/5xx. |
| `singleflight_affected_requests_total` | Số request cùng chịu tác động từ một completion lỗi. |
| `source_load_total` / `source_load_duration` | Số lượt tải nguồn và thời gian tải. |
| `cache_write_failure_total` | Trường hợp nạp thành công nhưng cache population lỗi. |
| `retry_attempts_total`, `circuit_open_total` | Bão retry và trạng thái bảo vệ nguồn. |
| `stale_result_rejected_total` | Số result bị từ chối vì version/generation quá cũ. |
| `request_latency` và `origin_qps` | Hiệu quả thực tế với người dùng và nguồn. |

Ví dụ minh họa trên **một đợt** 100 request concurrent:

~~~text
singleflight_leaders_total tăng:          1
singleflight_joins_total tăng:           99
source_load_total tăng:                   1
source_load_failure_total tăng:           1  (nếu loader timeout)
request errors do completion này:       100  (nếu không có fallback hợp lệ)
~~~

**Một source load lỗi không có nghĩa chỉ một HTTP request lỗi.** Ngược lại, 100 request lỗi không có nghĩa 100 truy vấn nguồn thất bại. Tách hai chỉ số giúp phân tích sự cố đúng hơn.

Không dùng cache key, user ID hay token làm label metric có cardinality cao. Nên nhóm theo service, cache name, source type, error class, region; log/trace chi tiết phải được bảo vệ theo quyền truy cập và chính sách dữ liệu.

## 19. Kiểm thử concurrency: cố ý giữ leader để follower cùng tham gia

Nếu một loader chạy quá nhanh, 100 request khởi động gần nhau có thể không còn **chồng thời gian** khi chúng thực sự đọc cache. Test “có 100 thread và chỉ một DB call” khi cache đã được điền thành công **chưa đủ** để chứng minh chia sẻ future; đó có thể chỉ là 99 cache hit.

Một test tốt dùng các latch/barrier:

~~~text
1. Cache trống, inFlight trống.
2. Tạo N request có cùng key.
3. Barrier để chúng bắt đầu tra cứu gần nhau.
4. Giữ leader tại loader bằng latch để follower kịp join.
5. Xác minh số source call đang chạy = 1.
6. Thả loader với kết quả thành công -> mọi caller nhận cùng result.
7. Lặp lại: thả loader bằng exception -> các caller đang join nhận failure.
8. Xác minh in-flight được dọn, request đến sau có thể bắt đầu lượt mới.
~~~

Với JUnit/Java có thể dùng `CountDownLatch` để điều phối. Để xác nhận **N-1 caller thực sự join**, dùng metric/hook join hoặc barrier ở coordinator; không nên suy điều đó chỉ từ việc thread đã start.

### Test A — Thành công

~~~text
Given: cache MISS cho key A.
When: 20 caller đồng thời, leader source trả FOUND(v12) sau khi được thả.
Then:
  1 lần source load trong đợt.
  19 follower thực sự tham gia cùng future (khi test đảm bảo join).
  Mọi caller nhận FOUND(v12).
  Entry được cache theo policy và inFlight được dọn.
~~~

### Test B — Failure fan-out

~~~text
Given: cache MISS cho key A.
When: 20 caller đồng thời, loader ném SourceTimeoutException.
Then:
  1 lần source load cho nhóm đã join.
  Mọi caller đang chờ nhận failure tương ứng.
  Không cache timeout thành ABSENT hoặc EMPTY.
  InFlight không giữ một future lỗi vĩnh viễn.
~~~

### Test C — Follower timeout

~~~text
Given: leader mất 400ms; follower A có deadline 50ms, B có 800ms.
When: A ngừng chờ tại 50ms.
Then:
  A nhận timeout riêng.
  Shared loader vẫn tiếp tục nếu còn nhu cầu.
  B nhận kết quả thành công ở khoảng 400ms.
~~~

### Test D — Key khác nhau không chặn nhau

~~~text
Given: A và B đều cache MISS nhưng khác key.
When: loader A bị giữ bởi latch; loader B có thể hoàn thành.
Then:
  B không phải chờ A chỉ vì cùng cache.
  Nếu có global concurrency limit, thời gian chờ phải theo policy giới hạn.
~~~

### Test E — Failure retry

~~~text
Given: đợt đầu source timeout, inFlight đã dọn.
When: request mới đến sau lỗi.
Then:
  Có thể mở lượt load mới theo retry policy.
  Backoff/circuit breaker có thể từ chối sớm có chủ đích.
  Không có bão retry vô hạn hoặc lỗi bị cache như dữ liệu.
~~~

### Test F — Invalidation race

~~~text
Given: leader bắt đầu tải version 8.
When: writer commit version 9 và invalidate trước khi leader hoàn thành.
Then:
  Không trả/ghi version 8 trái consistency contract.
  Version barrier hoặc generation hoạt động chính xác.
~~~

## 20. Ma trận ứng xử theo nguồn và caller

| Leader / tác vụ nguồn | Follower đang chờ | Request đến sau khi tác vụ kết thúc | Điều cần bảo vệ |
| --- | --- | --- | --- |
| Thành công `FOUND` | Nhận result chung | Thường cache hit | Key, quyền, độ mới. |
| Thành công `ABSENT` | Nhận negative result chung | Negative hit nếu có policy | Không nhầm nguồn lỗi với absent; TTL ngắn và invalidation. |
| Thành công `EMPTY` | Nhận danh sách rỗng chung | Cache hit nếu hợp lệ | Phân biệt empty hợp lệ với lỗi. |
| Source timeout | Nhận failure | Có thể retry theo policy | Không giữ exception như data; tránh bão retry. |
| Leader I/O treo | Cần deadline chờ | Có thể tiếp tục join nếu chưa cleanup | Timeout nguồn, bounded in-flight và backpressure. |
| Một follower cancel | Những follower còn lại không bị phá completion | Phụ thuộc loader | Cancellation theo caller, không tự hủy shared future. |
| Cache population lỗi sau source success | Theo lựa chọn contract nhận result hoặc failure | Có thể miss lại | Tách source success và cache write failure. |
| Source result cũ sau invalidation | Cần kiểm tra version/generation | Không được cache stale trái yêu cầu | Chống stale repopulation. |

**Không dùng chung failure một cách vô thời hạn.** Mục đích của single-flight là **chia sẻ một lần nạp đang diễn ra**, không biến một sự cố thoáng qua thành trạng thái cache vĩnh viễn.

## 21. Tình huống thực hành

### Bài 1 — Tải thất bại giữa 50 request

50 request cùng miss một key. Leader đọc database, sau 200 ms ném timeout; 49 request đã join đúng future. Hỏi số source load và số request có thể bị lỗi là bao nhiêu? Có nên cache timeout 10 phút dưới dạng `ABSENT`?

**Gợi ý:** một source load, nhưng có thể 50 request nhận failure; không được biến timeout thành absent. Nếu muốn hạn chế retry, dùng backoff/circuit breaker có thời hạn và phân loại rõ.

### Bài 2 — Caffeine loader lỗi rất nhanh

100 request bắt đầu gần nhau, loader `Cache.get(key, function)` luôn ném exception chỉ sau 1 ms. Có chắc chỉ một lần gọi loader trong suốt 100 request không?

**Gợi ý:** không. Loader thất bại không tạo mapping cache thành công; các request đến sau failure có thể thử tính lại. Phân biệt đồng bộ cùng key **khi loader còn đang chạy** và chia sẻ một completion có phạm vi xác định.

### Bài 3 — Hủy một follower

Follower A rời trang sau 50 ms; follower B vẫn muốn kết quả, leader đang nạp mất 150 ms. Nếu A gọi `cancel(true)` lên future dùng chung thì nguy cơ gì?

**Gợi ý:** có thể làm B mất kết quả/cùng nhận cancellation. Tách deadline của A khỏi công việc chung và thiết kế cách hủy có tham chiếu nếu thực sự cần.

### Bài 4 — Negative cache

Repository trả `Optional.empty()` sau khi truy vấn thành công: sản phẩm không tồn tại. Có thể chia sẻ kết quả này không? Điều gì khác nếu database timeout?

**Gợi ý:** có thể chia sẻ `ABSENT` tường minh và negative cache thời hạn phù hợp; timeout phải là failure, không được hoàn thành “thành công với empty”.

### Bài 5 — Không đúng key

Hai tenant cùng có product ID 42; coordinator chỉ dùng key `product:42`. Rủi ro không chỉ là dữ liệu sai mà còn gì?

**Gợi ý:** follower của tenant B có thể nhận cả kết quả hoặc lỗi gắn với quyền/ngữ cảnh của tenant A. Phải dùng key theo tenant và kiểm tra authorization cho từng caller.

### Bài 6 — Đã gộp tải nhưng vẫn trả dữ liệu cũ

Leader đã đọc version 8, writer khác commit version 9 và invalidate. Leader sau đó hoàn thành version 8 cho 30 follower. Single-flight có sai không?

**Gợi ý:** nó gộp tải đúng nhưng **không bảo đảm consistency**. Cần version/generation và read barrier theo hợp đồng độ mới.

### Bài 7 — Redis ghi lỗi sau khi source thành công

DB trả `FOUND(version=12)`, nhưng Redis `SET` bị timeout. Có nhất thiết trả 503 cho tất cả 20 follower không?

**Gợi ý:** không nhất thiết. Nếu mục tiêu là trả dữ liệu đúng và DB result đã tin cậy, có thể phát result cho follower, ghi metric lỗi cache và điều tiết lần nạp sau. Nếu contract cache publication là bắt buộc, cần policy riêng; không nhầm source load failure với cache write failure.

## 22. Checklist trước khi triển khai

- [ ] Key thể hiện đủ tenant, quyền, filter, version và mọi tham số làm thay đổi source result.
- [ ] Chọn leader nguyên tử theo key; không dùng khóa toàn cục cho mọi key.
- [ ] Follower thực sự chờ **cùng future/completion**, không tự gọi source lần nữa.
- [ ] Có trạng thái tường minh cho `FOUND`/`ABSENT`/`EMPTY`/null hợp lệ và **FAILURE**.
- [ ] Lỗi nguồn được phát như failure, không lưu thành kết quả nghiệp vụ rỗng.
- [ ] Completion được hoàn tất và in-flight được dọn cả ở nhánh thành công lẫn exception.
- [ ] Loader có timeout và hệ thống có giới hạn concurrent loads/in-flight keys/waiters.
- [ ] Follower có deadline riêng; hủy một request không vô tình cancel tác vụ dùng chung.
- [ ] Có retry budget, backoff, jitter hoặc circuit breaker khi nguồn lỗi kéo dài.
- [ ] Có chính sách rõ khi source success nhưng cache write failure.
- [ ] Nếu dùng Caffeine/Spring, xác minh semantics của provider với success **và error path**.
- [ ] Nếu dùng Redis, hiểu single-flight ở JVM **không bảo đảm** một leader toàn cụm.
- [ ] Không chia sẻ response HTTP/tokens/metadata riêng của caller, nhất là ở môi trường multi-tenant.
- [ ] Có version/generation/read barrier khi invalidation và write race có thể khiến result cũ.
- [ ] Đo số leader, follower, source loads, affected requests, retry, p95/p99 và stale-read incidents.
- [ ] Test concurrency bằng latch/barrier bảo đảm có request thật sự join vào cùng tác vụ.

## Tổng kết

**Chia sẻ kết quả hoặc lỗi tải giữa các yêu cầu đồng thời** nghĩa là nhiều request cùng cần một key dùng chung **một tác vụ in-flight**: leader nạp nguồn, follower chờ completion; khi nguồn thành công, họ nhận result tương ứng, khi nguồn thất bại, họ nhận **failure của tác vụ chung** thay vì đồng loạt gọi lại nguồn. Muốn đúng cần **phân loại trạng thái nghiệp vụ và lỗi, đăng ký leader nguyên tử, dọn future, xử lý cancellation/deadline theo từng caller và tránh bão retry**. Caffeine và Spring Cache giúp đồng bộ nạp theo key nhưng cần hiểu rõ cách provider xử lý nhánh lỗi; Redis cache-aside có thể bổ sung single-flight trong JVM, không tự đạt phối hợp toàn cụm. Và dù chỉ tải một lần, kết quả vẫn phải được kiểm tra **độ mới, quyền truy cập và tính đúng đắn** trước khi phục vụ. Hãy đánh giá hiệu quả bằng **số lượt source load tránh được, số follower, failure fan-out, độ trễ p95/p99 và tải nguồn** — không chỉ hit rate.
