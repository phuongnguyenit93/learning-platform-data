# Gộp tác vụ đang nạp bằng cơ chế single-flight

> **Module:** DATA_CACHING · **Chương:** Đồng thời
>
> Cache giúp giảm độ trễ và tải nguồn, nhưng khi một key vừa hết TTL, bị eviction hoặc chưa từng được nạp, nhiều request có thể **đồng thời thấy miss** rồi cùng truy vấn database/API upstream. **Single-flight** (còn gọi là *request coalescing* hoặc *in-flight deduplication*) gộp các lượt nạp **cùng một key** đang diễn ra thành một công việc: một request làm *leader*, các request còn lại chờ kết quả của leader thay vì cùng đánh nguồn. Bài học giải thích cách áp dụng cơ chế này trong Caffeine, Spring Cache và Redis mà vẫn bảo vệ tính đúng đắn, độ mới, dung lượng và khả năng chịu lỗi.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô tả vì sao cache miss đồng thời tạo ra **cache stampede** hoặc *thundering herd*.
2. Giải thích trạng thái **leader**, **follower**, **in-flight task**, khóa đồng nhất và vòng đời một single-flight.
3. Triển khai single-flight theo key trong một JVM bằng Caffeine hoặc `ConcurrentHashMap` kết hợp `CompletableFuture`.
4. Phân biệt single-flight cục bộ với điều phối **nhiều instance** dùng Redis lease/lock và những giới hạn của chúng.
5. Thiết kế timeout, hủy chờ, lỗi loader, negative caching, invalidation và kiểm soát tải để không biến single-flight thành điểm nghẽn hoặc nguồn dữ liệu sai.
6. Đo số lượt nạp được gộp, số loader thực sự, thời gian follower chờ, p95/p99, source QPS và kiểm thử race.

## 2. Bài toán: một key miss nhưng hàng trăm truy vấn nguồn

Giả sử API đọc cấu hình public của một tenant với cache key `cfg:tenant:42:rev:7`. Thông thường mọi request đều hit Redis hoặc Caffeine. Đúng lúc key hết hạn, 100 request tới trong 20 ms:

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant C as Request C
    participant K as Cache
    participant D as Database
    par Cùng lúc tra key
        A->>K: GET K
        K-->>A: miss
    and
        B->>K: GET K
        K-->>B: miss
    and
        C->>K: GET K
        K-->>C: miss
    end
    A->>D: load(K)
    B->>D: load(K)
    C->>D: load(K)
    Note over D: Nhiều loader cho cùng dữ liệu
~~~

Nếu mỗi miss chạy một câu SQL tốn 100 ms, 100 request đồng thời có thể phát sinh gần 100 truy vấn lặp dù kết quả cần giống nhau. Điều này làm tăng CPU, số kết nối, lock/contention tại nguồn và độ trễ đuôi. Một đợt nguồn chậm lại kéo dài thời gian có nhiều request cùng miss, tạo vòng khuếch đại.

**Single-flight thay đổi số lượt nạp, không thay đổi bản chất dữ liệu**:

~~~mermaid
sequenceDiagram
    participant A as Request A - leader
    participant B as Request B - follower
    participant C as Request C - follower
    participant F as SingleFlight theo key
    participant D as Database
    A->>F: load(K)
    F-->>A: Bạn là leader
    B->>F: load(K)
    F-->>B: Chờ task K
    C->>F: load(K)
    F-->>C: Chờ task K
    A->>D: SELECT K
    D-->>A: Result v7
    A->>F: Complete(K, Result v7)
    F-->>B: Result v7
    F-->>C: Result v7
    Note over A,C: Chỉ một lượt nạp nguồn trong cùng flight
~~~

Trong **một flight đang hoạt động**, follower nhận cùng kết quả hoặc cùng trạng thái lỗi mà leader đã tạo. Khi flight kết thúc và bị gỡ khỏi bảng in-flight, một lần miss **sau đó** có thể mở flight mới. Đây không phải cache kết quả lâu dài; single-flight là **cơ chế phối hợp công việc đang chạy**.

### Ước lượng lợi ích

Nếu 100 request cùng key miss đồng thời, nạp nguồn mất 80 ms:

| Cách xử lý | Số lượt gọi nguồn có thể xảy ra trong đợt | Điều cần nhớ |
| --- | --- | --- |
| Không gộp | Gần 100 | Có thể làm nguồn nghẽn, tăng latency |
| Single-flight **trong một JVM** | Gần 1 tại JVM đó | Nếu có 10 JVM cùng miss, vẫn có thể có khoảng 10 loader |
| Điều phối hiệu quả toàn cụm | Có thể giảm gần 1 trong một đợt | Phụ thuộc lease, mạng, retry, expiry và fallback; không hứa chính xác một |

Các con số là mô hình minh họa với cùng key và cùng khoảng thời gian flight. Follower vẫn phải **đợi** kết quả nạp; một cache miss không trở nên nhanh bằng cache hit chỉ nhờ single-flight. Lợi ích chủ yếu là giảm tải nguồn và tránh đợt nghẽn kéo dài.

## 3. Mô hình trạng thái và bất biến cần giữ

Một registry single-flight đơn giản có dạng:

~~~text
inFlight: Map<CacheKey, Future<Result>>

lookup(K):
  nếu K đang có Future -> follower chờ cùng Future
  nếu K chưa có Future -> tạo Future, trở thành leader
  leader nạp dữ liệu, hoàn tất Future
  loại mapping K sau khi hoàn tất (thành công hoặc lỗi)
~~~

**Các bất biến quan trọng**:

1. **Cùng key ngữ nghĩa mới được gộp.** Key phải chứa tenant, loại truy vấn, ngôn ngữ, bộ lọc, phiên bản dữ liệu và ngữ cảnh quyền khi chúng ảnh hưởng kết quả.
2. **Một leader cho cùng key trong phạm vi điều phối và khoảng flight tương ứng.** Không có nghĩa một leader toàn thời gian hoặc đúng một lần chạy vĩnh viễn.
3. **Flight luôn được hoàn tất hoặc thất bại và được dọn.** Không để Future bị treo mãi khi loader ném lỗi hay timeout.
4. **Không giữ lock toàn cục khi thực thi I/O.** Hai key độc lập phải có khả năng tải đồng thời theo ngân sách nguồn.
5. **Chờ có giới hạn.** Follower cần deadline và chính sách khi leader chậm; không giữ vô hạn thread, memory hoặc request connection.
6. **Kết quả dùng chung phải an toàn.** Không trả cùng mutable entity để follower làm thay đổi trạng thái người khác; không gộp kết quả khác scope.

### Key cho single-flight và key cho cache

Trong phần lớn đường cache-aside, cả hai dùng **cùng danh tính logic** để các request đọc đúng một bản dữ liệu được gộp. Ví dụ:

~~~text
Cache key:  product:tenant:42:id:982:locale:vi:projection:card:v2
Flight key: product:tenant:42:id:982:locale:vi:projection:card:v2
~~~

Nếu gộp bằng mỗi `productId=982` mà bỏ tenant, locale hoặc projection, leader cho tenant A có thể cung cấp kết quả sai cho tenant B. Đây là **lỗi bảo mật/tính đúng đắn**, không chỉ lỗi hit rate. Xác thực và kiểm tra quyền không được bỏ qua vì follower đang chờ một Future có sẵn.

Key không nên chứa request ID ngẫu nhiên hay timestamp hiện tại nếu chúng không ảnh hưởng kết quả, vì như vậy mọi request thành key riêng, không bao giờ gộp. Với dữ liệu phụ thuộc người dùng, hoặc đưa đúng scope vào key với quyền được kiểm tra tại ranh giới, hoặc không dùng shared single-flight cho kết quả đó.

## 4. Luồng cache-aside có single-flight

Trình tự khuyến nghị cho một request đọc thông thường:

1. Xác thực và kiểm tra quyền, chuẩn hóa tham số, tạo key ổn định.
2. **Tra cache trước**. Nếu hit hợp lệ, trả ngay; không cần tham gia flight.
3. Nếu miss, vào registry single-flight theo key.
4. Nếu là follower, đợi kết quả của flight với deadline.
5. Nếu là leader, **tra cache lại** (*double-check*) trước khi nạp nguồn, vì request khác có thể đã hoàn tất và ghi cache giữa bước 2 và bước 3.
6. Nếu vẫn miss, đọc nguồn, xác minh scope/version, quyết định có cache được hay không; ghi cache theo TTL và chính sách invalidation.
7. Hoàn tất flight với kết quả hoặc lỗi, dọn entry theo key; follower được giải phóng.

~~~mermaid
flowchart TD
    A["Xác thực + chuẩn hóa + key"] --> B["GET cache"]
    B --> C{"Hit hợp lệ?"}
    C -->|Có| D["Return cached DTO"]
    C -->|Không| E["Tham gia single-flight K"]
    E --> F{"Leader hay follower?"}
    F -->|Follower| G["Chờ Future có timeout"]
    G --> H["Nhận kết quả/lỗi từ flight"]
    F -->|Leader| I["GET cache lần hai"]
    I --> J{"Đã được nạp?"}
    J -->|Có| K["Hoàn tất Future bằng value cache"]
    J -->|Không| L["Đọc nguồn có timeout"]
    L --> M["Kiểm tra kết quả, scope, revision"]
    M --> N["Ghi cache nếu phù hợp TTL/policy"]
    N --> K
    K --> O["Gỡ inFlight[K] an toàn"]
    O --> H
~~~

**Vì sao phải tra cache lần hai?** Hai request có thể cùng miss lúc đầu, nhưng một flight hoàn tất trước khi request thứ hai giành được vai trò leader của *flight mới*. Lần tra lại có thể tránh một truy vấn nguồn thừa. Với Redis phân tán, recheck sau khi giành lease càng quan trọng.

**Không gộp lỗi vĩnh viễn.** Khi nguồn timeout hoặc 500, flight phải kết thúc thất bại; những request về sau có thể thử lại theo chính sách, nhưng cần backoff/circuit breaker để tránh tạo chuỗi flight mới liên tiếp đập vào nguồn.

## 5. Caffeine: gộp nạp cùng key trong một instance

Caffeine cung cấp API nạp nguyên tử theo key, ví dụ `Cache.get(key, mappingFunction)`. Với một cache instance, nó hỗ trợ điều phối các request cùng key để không cùng chạy mapping function cho cùng một phép nạp đang diễn ra.

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

// ProductCard là DTO bất biến; ProductRepository là nguồn có thẩm quyền.
public final class CatalogCardReader {
    private final ProductRepository repository;
    private final Cache<String, ProductCard> cards =
            Caffeine.newBuilder()
                    .maximumSize(20_000)
                    .expireAfterWrite(Duration.ofSeconds(90))
                    .recordStats()
                    .build();

    public CatalogCardReader(ProductRepository repository) {
        this.repository = repository;
    }

    public ProductCard get(String tenantId, long productId) {
        // tenantId phải được xác thực/kiểm tra quyền trước khi gọi.
        String key = tenantId + ":" + productId;

        return cards.get(key,
                ignored -> repository.loadCard(tenantId, productId));
    }

    public void invalidate(String tenantId, long productId) {
        cards.invalidate(tenantId + ":" + productId);
    }
}
~~~

Đây là mã minh họa cần dependency Caffeine và các kiểu nghiệp vụ thật. `tenantId` ở ví dụ phải có định dạng được kiểm soát; nếu key chứa chuỗi tùy ý, cần encoder không nhập nhằng. Phạm vi quyền cần được áp dụng **trước** khi dùng cache và ở mọi request, kể cả follower.

Một số điểm kỹ thuật:

- `cards.get(key, loader)` có thể giúp những thread gọi **cùng key** chờ cùng kết quả nạp bên trong instance. Khi loader trả `null`, phương thức này không lưu entry null; cần negative caching có kiểu nếu muốn chống miss lặp cho đối tượng không tồn tại.
- Nếu loader lỗi, entry thành công không được tạo; đừng mặc định một thất bại được cache như giá trị thành công. Xử lý exception của repository theo hợp đồng ứng dụng.
- `maximumSize` và `expireAfterWrite` vẫn hoạt động: entry có thể bị eviction hoặc hết TTL sau lần nạp. Caffeine không biến key thành giá trị bền vững.
- Phối hợp này **chỉ có hiệu lực với cùng đối tượng cache trong JVM**. Mỗi replica của ứng dụng vẫn có cache và leader riêng.
- Nạp đồng bộ có thể chiếm thread chờ I/O, nên DB timeout, connection pool và hạn mức concurrent loads vẫn cần được cấu hình.

### Khi nào chỉ dùng Caffeine là đủ?

Nếu ứng dụng chạy một instance, hoặc mỗi instance có nguồn chịu được số loader tối đa tương ứng với số instance, `Cache.get` thường là cách đơn giản để giảm stampede cục bộ. Nếu cụm có 100 pod và cùng một key nóng hết hạn ở tất cả pod, số loader vẫn có thể tới gần 100, nên phải đo tác động trước khi quyết định có cần phối hợp phân tán.

## 6. Tự cài single-flight với CompletableFuture theo key

Khi cache client không có API loader tự gộp, một registry `ConcurrentHashMap<Key, CompletableFuture<Value>>` giúp các request cùng key chia sẻ kết quả nạp. Cần phân xử leader nguyên tử, truyền lỗi cho follower và dọn flight sau **mọi** kết quả.

~~~java
// LocalSingleFlight.java - Java 17
import java.time.Duration;
import java.util.concurrent.Callable;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;

public final class LocalSingleFlight<K, V> {
    private final ConcurrentHashMap<K, CompletableFuture<V>> inFlight =
            new ConcurrentHashMap<>();

    public V run(K key, Callable<V> loader, Duration followerTimeout)
            throws Exception {
        CompletableFuture<V> mine = new CompletableFuture<>();
        CompletableFuture<V> existing = inFlight.putIfAbsent(key, mine);

        if (existing != null) {
            // Follower: chờ cùng kết quả, không nạp nguồn.
            try {
                return existing.get(
                        followerTimeout.toMillis(), TimeUnit.MILLISECONDS);
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                throw interrupted;
            } catch (ExecutionException failed) {
                Throwable cause = failed.getCause();
                if (cause instanceof Error error) throw error;
                if (cause instanceof Exception exception) throw exception;
                throw new IllegalStateException(cause);
            }
        }

        // Leader: thực hiện loader ở thread đang gọi.
        try {
            V value = loader.call();
            mine.complete(value);
            return value;
        } catch (Throwable failed) {
            mine.completeExceptionally(failed);
            if (failed instanceof Error error) throw error;
            if (failed instanceof Exception exception) throw exception;
            throw new IllegalStateException(failed);
        } finally {
            inFlight.remove(key, mine); // Chỉ gỡ nếu còn đúng Future.
        }
    }
}
~~~

`putIfAbsent` chọn một leader trong phạm vi map; `existing.get` chia sẻ kết quả hoặc lỗi; `remove(key, mine)` không vô tình xóa một flight khác. Lỗi loader không được giữ lâu trong map: flight kết thúc rồi request đến sau có thể retry theo chính sách.

**Cảnh báo triển khai:**

- `followerTimeout` phải dương và không vượt deadline request. Follower chờ quá lâu sẽ nhận `TimeoutException`; điều này **không hủy loader của leader**.
- Leader chạy đồng bộ trong thread caller và **không có deadline tự động** từ CompletableFuture. Phải thiết lập timeout thật cho SQL/HTTP loader, đồng thời giới hạn số loader khác key.
- Khi follower bị hủy hoặc timeout, không gọi `cancel` trên Future dùng chung một cách tùy tiện vì follower khác vẫn đang cần kết quả.
- Loader có thể trả null; không nên trộn “không tìm thấy” với timeout hoặc 500. Nếu cần, trả một `Found/NotFound` có kiểu và dùng negative TTL riêng.
- Nếu hàng nghìn key khác nhau cùng miss, map tạo nhiều Future; single-flight không phải rate limiter hoặc bulkhead. Cần giới hạn concurrency và theo dõi số flight đang chạy.
- Nếu source load chậm vô hạn, leader và registry cũng có thể bị kẹt. Timeout ở tầng thực thi công việc và giám sát stuck flights là bắt buộc.

### Kết hợp với cache-aside và double-check

~~~java
// Method trong service có cache, flights và repository đã khởi tạo.
public ProductCard read(String tenantId, long productId) throws Exception {
    String key = tenantId + ":" + productId;
    ProductCard hit = cache.getIfPresent(key);
    if (hit != null) return hit;

    return flights.run(key, () -> {
        // Một flight trước có thể vừa ghi cache: kiểm tra lại.
        ProductCard already = cache.getIfPresent(key);
        if (already != null) return already;

        ProductCard fresh = repository.loadCard(tenantId, productId);
        cache.put(key, fresh);
        return fresh;
    }, Duration.ofSeconds(2));
}
~~~

Đoạn này giả định `cache` là Caffeine `Cache<String, ProductCard>`, `flights` là `LocalSingleFlight<String, ProductCard>`, DTO/repository có sẵn và quyền tenant đã được kiểm tra. Nếu chỉ cần cache load trực tiếp, API `Cache.get(key, loader)` của Caffeine thường đơn giản hơn cài thêm registry. Mã custom này **chưa ngăn stale-write race** giữa reader và writer: nếu leader đọc bản cũ, sau đó writer commit/invalidate, leader có thể SET bản cũ trở lại.

### Vì sao không dùng synchronized toàn cục?

~~~java
// Sai hướng: mọi key phải chờ chung một lock khi truy vấn DB.
public synchronized ProductCard loadAnyKey(String key) {
    return repository.loadByKey(key);
}
~~~

Key A bị kẹt do nguồn chậm sẽ chặn key B dù độc lập. Single-flight cần đồng bộ **theo key**; giới hạn tổng tải nguồn dùng semaphore/bulkhead riêng thay vì tuần tự hóa tất cả key dưới một khóa toàn cục.

## 7. Spring Cache: sync=true giải quyết được đến đâu?

Spring Cache có `@Cacheable(sync = true)` để **yêu cầu Cache provider phối hợp nạp cùng key** khi hỗ trợ:

~~~java
// ProductQueryService.java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class ProductQueryService {
    private final ProductRepository repository;

    public ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productCards",
        key = "#p0 + ':' + #p1",
        sync = true
    )
    public ProductCard get(String tenantId, long productId) {
        // Tenant/quyền phải được kiểm tra trước khi trả cache.
        return repository.loadCard(tenantId, productId);
    }
}
~~~

Khi provider là **Caffeine**, tính năng nạp nguyên tử theo key có thể giảm trùng lặp trong một JVM. Cần bật `@EnableCaching`, cấu hình `CacheManager`, TTL và maximum size/weight. Với Redis, **`sync=true` không tự tạo distributed lock giữa mọi instance**. Phải kiểm tra hành vi thật của Spring version, cache adapter và provider đang dùng.

Những lưu ý:

- `sync = true` là chỉ thị đồng bộ nạp cho provider, không tạo transaction DB hay bảo đảm dữ liệu luôn mới.
- Spring có giới hạn khi kết hợp `sync` với một số thuộc tính như `unless` hoặc nhiều cache names; kiểm tra hợp đồng của phiên bản triển khai.
- Với chế độ caching dựa trên proxy, self-invocation trong cùng bean không đi qua proxy nên annotation có thể không phát huy tác dụng.
- Lỗi loader, `null` và not-found phải được xử lý theo chính sách; không mặc định negative-cache lỗi 500 hoặc 404.
- Nếu một pod giữ Caffeine L1 và pod khác giữ cache riêng, chúng vẫn có thể cùng gọi DB khi key hết hạn ở cả hai.

### Redis dùng chung value không đồng nghĩa chia sẻ flight

`RedisCacheManager` có thể khiến tất cả instance dùng chung **giá trị cache** sau khi một instance SET thành công. Tuy nhiên, trước khi có value, pod A và pod B đều có thể GET miss rồi cùng gọi nguồn. `CompletableFuture` trong JVM A không truyền sang JVM B. Phải phân biệt **chia sẻ kết quả đã nạp** và **chia sẻ công việc nạp đang chạy**.

## 8. Nhiều instance: Redis lease khi cần giảm tải toàn cụm

Nếu 40 pod cùng miss một key nóng, local single-flight có thể vẫn tạo gần 40 loader. Một mô hình phổ biến là dùng Redis điều phối **lease/lock theo key**:

1. GET data key; hit hợp lệ thì trả ngay.
2. Trên miss, thử giành lease bằng thao tác nguyên tử `SET lockKey randomToken NX PX leaseMillis`.
3. Pod giành lease là leader; **GET data key lần nữa** vì pod khác có thể vừa nạp xong.
4. Nếu vẫn miss, đọc nguồn với timeout, kiểm tra scope/revision rồi công bố value có TTL.
5. Giải phóng lease **chỉ nếu còn là owner**, bằng thao tác so khớp token và xóa nguyên tử.
6. Pod không giành lease chờ ngắn có jitter và retry GET data key có giới hạn; quá deadline thì áp dụng chính sách lỗi/fallback đã định nghĩa.

~~~text
read(K):
    data = redis.GET(dataKey(K))
    if valid(data): return data

    token = randomUniqueToken()
    acquired = redis.SET(lockKey(K), token, NX, PX, leaseMs)
    if acquired:
        try:
            data = redis.GET(dataKey(K))   # double-check
            if valid(data): return data

            fresh = source.loadWithTimeout()
            verifyScopeAndRevision(fresh)
            publishSafely(dataKey(K), fresh, ttl)
            return fresh
        finally:
            unlockOnlyIfOwner(lockKey(K), token)

    while beforeFollowerDeadline():
        waitWithJitterAndBackoff()
        data = redis.GET(dataKey(K))
        if valid(data): return data
    return explicitTimeoutOrSafeFallback()
~~~

Đây là **pseudocode**, chưa bao gồm mọi lỗi Redis, replica, TTL, serialization và lifecycle. Nó không phải một implementation distributed lock production-ready.

### 8.1. Chỉ owner mới được unlock

Không dùng `DEL lockKey` vô điều kiện trong `finally`, vì lease của leader cũ có thể đã hết hạn rồi được leader mới chiếm. Một cách unlock có kiểm tra token **trong một thao tác nguyên tử** tại Redis:

~~~lua
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
end
return 0
~~~

Token phải ngẫu nhiên đủ khó trùng; tên khóa lease phải độc lập với cache value và có namespace/scope rõ ràng. Check-and-delete giúp tránh leader cũ xóa lease của leader mới, nhưng **không tự ngăn leader cũ ghi dữ liệu stale** sau khi lease hết hạn.

### 8.2. Lease hết hạn khi loader vẫn chạy

~~~mermaid
sequenceDiagram
    participant A as Leader A
    participant R as Redis
    participant B as Leader B
    participant D as Source
    A->>R: SET lock NX PX 2000 - OK
    A->>D: Load, bị chậm
    Note over R: Lease A hết hạn
    B->>R: SET lock NX PX 2000 - OK
    B->>D: Load revision mới
    D-->>B: Revision 8
    B->>R: SET cache = revision 8
    D-->>A: Revision 7 đã đọc trước đó
    A->>R: SET cache = revision 7
    Note over R: Stale overwrite nếu không có fence
~~~

Một lease quá ngắn, pause JVM, network partition hoặc nguồn chậm có thể tạo **hai leader chồng lấn**. Vì vậy không được hứa “chỉ có đúng một loader trên toàn cụm trong mọi trường hợp”. Token-safe unlock **không ngăn** leader A SET revision cũ sau khi quyền của nó hết.

Nếu yêu cầu chỉ là giảm QPS và chấp nhận stale có giới hạn, TTL và đo lỗi có thể đủ. Nếu yêu cầu **không được ghi đè version mới**, cần **revision/fencing token, current-version guard hoặc điều kiện ghi nguyên tử** theo nguồn có thẩm quyền.

### 8.3. Khi nào không nên thêm distributed lock?

- Miss hiếm hoặc nguồn đọc rẻ; round trip và xử lý lease có thể tốn hơn lợi ích.
- Key cardinality quá cao khiến đa số key chỉ được nạp một lần, không có lượt trùng để gộp.
- Chưa có timeout/fallback và cách xử lý Redis outage; lock bổ sung một điểm phụ thuộc mới.
- Dữ liệu cần nhất quán giao dịch mạnh: lease bảo vệ nạp cache không thay thế transaction/CAS ở nguồn.

Có thể bắt đầu với **local single-flight + TTL jitter + giới hạn concurrency nguồn**, sau đó mới thử điều phối phân tán cho hot key thực sự gây đột biến tải.

## 9. Không để single-flight biến một lỗi thành lỗi hàng loạt

Khi 100 follower đang đợi một leader, loader thất bại sẽ ảnh hưởng đến cả nhóm. Đó không phải lỗi của cơ chế gộp, nhưng nó thay đổi **hình thái lỗi**: một timeout nguồn có thể tạo 100 phản hồi lỗi gần như đồng thời.

| Sự cố | Hành vi mong muốn | Điều cần tránh |
| --- | --- | --- |
| Leader tải nguồn thành công | Hoàn tất Future/flight, cho follower nhận kết quả hợp lệ | Để follower tiếp tục chờ dù result đã có |
| Leader ném exception | Hoàn tất flight ở trạng thái lỗi, dọn in-flight entry; follower nhận lỗi theo hợp đồng | Giữ một Future lỗi mãi như cached success |
| Follower quá deadline | Trả timeout/fallback có kiểm soát; ghi metric | Retry nguồn độc lập không giới hạn, biến 1 leader thành 100 loader |
| Follower bị client hủy yêu cầu | Kết thúc chờ riêng của follower, giữ công việc chung nếu các caller khác cần | Hủy Future chia sẻ của mọi người theo một follower |
| Loader bị treo/DB mất kết nối | Timeout ở nguồn, giải phóng tài nguyên, giới hạn tải | Dùng một Future không bao giờ được complete, giữ waiters vô hạn |
| Redis lease hết hạn | Chấp nhận khả năng leader thứ hai và dùng fencing nếu cần độ mới | Giả định lease tạo exactly-once |
| Redis mất kết nối | Fallback theo ngân sách tải nguồn hoặc trả lỗi rõ ràng | Tất cả follower lập tức bắn truy vấn DB không giới hạn |
| Kết quả not-found thực sự | Phân biệt 404 với lỗi nguồn; có thể negative-cache sentinel có TTL ngắn | Cache lỗi 500 hoặc 403 thành “không tồn tại” |
| Loader trả snapshot cũ | Kiểm tra revision/staleness contract trước khi cache và trả | Nghĩ rằng nhiều follower đồng ý một value nghĩa là nó đúng |

### Deadline giữa leader và follower

Giả sử API có deadline 250 ms, nhưng loader SQL có timeout 2 giây. Nếu mọi request chờ leader quá 250 ms, API không còn đáp ứng SLA. Đường tải nguồn nên có deadline/budget tương thích với request hoặc có thiết kế refresh nền rõ ràng.

Với request đồng bộ, có thể đặt:

~~~text
request budget      = 250 ms
cache GET + auth    =  15 ms
follower wait budget= 180 ms (min với thời gian còn lại)
source timeout      = theo request/nguồn, không lớn vô hạn
fallback + response = phần ngân sách còn lại
~~~

Đây là số minh họa; deadline thực tế phải tính cả network queue, DB pool wait, encoding, GC và rủi ro cache failover. Nếu leader chạy một công việc có giá trị sau khi caller bỏ đi, cần quy định rõ ai sở hữu lifecycle công việc đó và giới hạn thời gian/tài nguyên của nó.

### Không tự retry mỗi follower

Một anti-pattern:

~~~text
100 followers chờ một loader
leader gặp DB timeout
100 followers đồng loạt retry DB trực tiếp
=> 100 lần tải trùng, nguồn tiếp tục quá tải
~~~

Hãy dùng retry **có ngân sách** ở một tầng được chọn, exponential backoff và jitter, giới hạn nạp đồng thời, circuit breaker/bulkhead khi phù hợp. Nếu cần retry, có thể tổ chức một flight mới sau thời gian chờ có kiểm soát; tránh để retry trở thành thundering herd.

### Có nên phục vụ bản cũ khi leader đang nạp?

Chỉ khi hợp đồng nghiệp vụ cho phép **stale-while-revalidate**. Ví dụ ảnh đại diện công khai có thể dùng bản cũ thêm vài giây trong khi một leader refresh. Nhưng giá chốt thanh toán, quyền cần thu hồi tức thì và trạng thái giao dịch không được tự động dùng dữ liệu cũ chỉ để tránh chờ.

Một thiết kế có thể có **soft TTL** để khởi động refresh và **hard TTL** giới hạn tuyệt đối thời gian sử dụng snapshot. Nếu nguồn đọc là replica bị lag hoặc mốc quan sát bị gia hạn sai, hard TTL theo thời gian nạp **không tự bảo đảm** độ mới sau commit.

## 10. Đừng nhầm single-flight với các công cụ khác

| Kỹ thuật | Vấn đề chính được giải quyết | Không thay thế |
| --- | --- | --- |
| **Single-flight theo key** | Nhiều request đồng thời cùng nạp **một kết quả** | Cache kết quả lâu dài, độ mới, giới hạn tải theo các key khác nhau |
| **Cache-aside** | Tái sử dụng value giữa nhiều request cách nhau theo thời gian | Gộp các miss đồng thời nếu provider không hỗ trợ |
| **Semaphore / bulkhead** | Giới hạn số việc đang chạy với nguồn | Gộp trùng nội dung; 10 key giống nhau vẫn có thể được load lặp |
| **Rate limiter** | Giới hạn tốc độ bắt đầu request/operation | Đảm bảo chỉ một loader cho mỗi key |
| **Distributed lease** | Phối hợp quyền thực hiện trong nhiều instance | Exactly-once, transactional consistency, fencing tự động |
| **TTL jitter** | Làm các key hết hạn lệch nhau | Chống stampede khi rất nhiều request cùng một key |
| **Refresh ahead** | Nạp lại trước khi cache hết hạn | Chống mọi duplicate load, nhất là khi nhiều node refresh cùng lúc |
| **Stale-while-revalidate** | Giảm chờ bằng bản cũ trong cửa sổ được phép | Đảm bảo dữ liệu mới nhất, kiểm tra quyền tại quyết định |
| **Negative caching** | Giảm nạp lại kết quả không tồn tại đã được xác nhận | Gộp tự động 500/timeout hoặc 403 |

Có thể kết hợp các kỹ thuật nhưng phải xác định thứ tự và budget. Ví dụ: local Caffeine `get` gộp 100 request cùng key trong JVM; một semaphore giới hạn tổng 30 loader **khác key**; Redis lease chỉ dùng cho các key nóng gây duplicate load toàn cụm; TTL jitter giảm hết hạn đồng loạt. Cách này thường dễ vận hành hơn việc đặt một lock phân tán cho mọi request mà chưa có bằng chứng cần thiết.

## 11. Single-flight không bảo đảm dữ liệu đúng khi writer chạy đồng thời

Giả sử leader vừa đọc revision 7, sau đó writer commit revision 8 và xóa cache. Nếu leader `SET` lại revision 7, **cả cache lẫn những follower đang chờ đều có thể nhận dữ liệu cũ**.

~~~mermaid
sequenceDiagram
    participant R as Reader leader
    participant D as DB Primary
    participant W as Writer
    participant C as Cache
    participant F as Followers
    R->>C: GET key - miss
    R->>D: SELECT
    D-->>R: Revision 7
    W->>D: UPDATE; COMMIT revision 8
    W->>C: DEL key
    C-->>W: OK
    R->>C: SET key = revision 7
    R-->>F: Complete flight with revision 7
    Note over R,F: Single-flight chia sẻ một kết quả cũ
~~~

Single-flight xử lý **trùng tải**, không tự giải quyết **độ mới**. Có thể giảm lỗi bằng:

- Đọc từ nguồn có thẩm quyền, kiểm tra revision và mức lag của replica.
- Invalidate sau commit; dùng event/outbox nếu phải phục hồi intent khi process crash.
- Key theo revision hoặc epoch, với current revision được lấy từ nơi đáng tin.
- Ghi cache có điều kiện theo revision/fencing ở một thao tác nguyên tử, với mốc fence không mất khi xóa data key.
- Đọc/ghi tại nguồn ở bước quyết định giao dịch, không dựa vào snapshot cache để chuyển tiền, giữ tồn kho cuối hoặc thu hồi quyền tức thời.

**Bẫy CAS:** Chỉ so sánh revision với value hiện có tại key cache chưa đủ nếu writer vừa `DEL` key. Lúc đó không còn revision mới trong cache để chặn leader cũ nạp lại revision trước. Muốn cận stale chặt phải thiết kế protocol/version fence phù hợp.

### Invalidation khi flight chưa kết thúc

| Chính sách | Tác dụng | Chi phí và giới hạn |
| --- | --- | --- |
| Để flight cũ hoàn tất | Follower nhận cùng kết quả, đơn giản | Có thể nhận snapshot trước commit |
| Đánh dấu flight không còn hợp lệ theo epoch | Ngăn công bố kết quả từ revision cũ | Cần ordering/fencing và tránh retry storm |
| Tạo flight mới theo revision | Snapshot cũ và mới không chung identity | Reader phải biết revision hiện hành |
| Source-only cho lượt cần mới ngay | Bỏ qua cache/flight cũ | Thêm tải nguồn, vẫn cần transaction và route nguồn đúng |

Không hủy toàn bộ Future không kiểm soát khi có invalidation, vì follower có thể đồng loạt retry DB. Hợp đồng độ mới phải xác định khi nào được trả snapshot cũ, khi nào phải nạp lại và cách xử lý khi nguồn lỗi.

## 12. Đo single-flight đúng cách

Một thiết kế thành công cần chứng minh **giảm truy vấn nguồn mà không tăng lỗi, thời gian chờ hoặc vi phạm độ mới**.

| Nhóm metrics | Chỉ số | Cách dùng |
| --- | --- | --- |
| Cache | Hit/miss theo cache name và tầng L1/L2 | Biết bao nhiêu request thật sự phải tải nguồn |
| Flight | Leader count, follower joins, in-flight map size | Đo khả năng gộp và memory của registry |
| Loader | Số source loads thực tế, duration, errors, concurrent loads | Kiểm tra giảm tải nguồn |
| Waiter | Follower wait p50/p95/p99, timeout, cancel | Biết việc chờ có vượt deadline không |
| Redis lease | Acquired/contended/expired, duplicate leaders, lock-wait | Đo hiệu quả và race trong cụm |
| Dung lượng cache | TTL expiration, capacity eviction, value size, negative entries | Giải thích miss và working set |
| Tính đúng đắn | Revision gap, stale-write prevented, invalidation lag | Không biến gộp request thành trả dữ liệu sai |
| Hạ tầng | DB QPS/CPU/pool, Redis latency/QPS, API p95/p99 | Phân biệt giảm chi phí và chuyển tải |

Các phép tính tham khảo:

~~~text
follower_join_ratio = follower_joins / (leaders_started + follower_joins)

source_load_reduction = 1 - source_loads_after / source_loads_before
    # Chỉ có ý nghĩa khi hai workload được so sánh tương đương.

follower_timeout_rate = follower_timeouts / follower_joins
~~~

Nếu 1.000 lượt miss trong một khoảng gồm 100 leader và 900 follower, follower join ratio là 90%. Nhưng không có nghĩa đã tiết kiệm **chính xác 900 DB queries**: leader có thể double-check ra hit mà không cần truy vấn, cũng có thể retry hoặc load nền ngoài flight. Chỉ số quyết định là **source reads thật, latency, freshness và error rate**.

Không gắn raw cache key, user ID, tenant ID hoặc token làm nhãn metric. Điều đó vừa gây cardinality rất lớn vừa có nguy cơ lộ dữ liệu. Ưu tiên cache name, loại truy vấn, outcome, leader/follower và nhóm lỗi; khi cần điều tra hot key, dùng trace có sampling/ẩn danh và kiểm soát truy cập.

### So sánh trên cùng tải đại diện

Giả sử API phục vụ 2.000 request/giây và bình thường có 90% hit. Khi loạt key nóng hết hạn, source reads ở đỉnh tăng từ 200 lên 900 lần/giây. Trong **bài đo giả định** sau khi bật local single-flight, đỉnh nguồn giảm còn 300 lần/giây, p99 ổn định hơn.

Điều đó gợi ý giảm 600 source reads/giây **ở đỉnh của bài đo này**, không chứng minh đã loại mọi stampede toàn cụm. Cần đối chiếu số pod, số leader đồng thời một key, follower wait p99, timeout và ảnh hưởng của source refresh nền. Nếu DB QPS đẹp hơn nhưng p99 follower tăng quá SLA, phải xem lại deadline và phương án fallback.

## 13. Kiểm thử đồng thời và tiêm lỗi

Kiểm thử single-flight phải **buộc các request chồng lên nhau**, không chỉ chạy 100 request tuần tự rồi đếm cache hits. Dùng barrier/latch/test double của loader để nhiều thread cùng nhìn thấy miss trước khi leader hoàn tất.

| Kịch bản | Cách tạo | Kỳ vọng |
| --- | --- | --- |
| 100 request cùng key trong một JVM | Chặn loader đầu, khởi động 99 follower rồi giải phóng | Một loader trong flight, các follower nhận cùng kết quả, không treo |
| 100 request nhưng 100 key khác nhau | Gọi song song với source fake | Có tải song song theo key trong giới hạn; không khóa toàn cục |
| Lỗi khi loader chạy | Loader ném timeout/exception | Follower được giải phóng với lỗi; entry in-flight được dọn |
| Follower timeout nhưng leader còn chạy | Giữ loader quá follower deadline | Follower kết thúc chờ; không tùy tiện hủy công việc chung |
| Loader treo | Source không phản hồi | Timeout thực ở source và giám sát stuck flight; không tích lũy Future vô hạn |
| Trả not-found | Source xác nhận 404 | Không giữ vô hạn một Future 404; negative cache chỉ theo TTL riêng nếu có |
| Cache được nạp giữa bước miss và khi leader chạy | Kiểm soát lịch gọi ở hai bước | Double-check tránh gọi source lần nữa |
| Cache bị invalidation khi loader đang đọc | Writer commit/DEL giữa SELECT và SET | Không để revision cũ được công bố trái hợp đồng; có fencing hoặc stale budget |
| Redis lease hết hạn trước khi source trả | Leader A chậm, B giành lease | Không unlock lease của B; có bảo vệ stale SET khi cần |
| Redis outage khi nhiều follower chờ | Ngắt Redis/khóa phân tán | Fallback có giới hạn source QPS hoặc trả lỗi rõ; không stampede |
| Nhiều pod cùng cold start | Xóa cache thử nghiệm và gửi hot-key burst | Số loaders toàn cụm phù hợp thiết kế; không tràn connection pool |
| Client hủy request | Hủy một follower trước khi leader xong | Các follower khác vẫn được phục vụ, registry được dọn sau completion |
| Cross-tenant cùng product ID | Gửi yêu cầu hai tenant song song | Không cùng flight nếu kết quả khác scope; kiểm tra quyền luôn được thực hiện |

### Pseudocode test với latch

~~~java
AtomicInteger loads = new AtomicInteger();
CountDownLatch loaderStarted = new CountDownLatch(1);
CountDownLatch allowFinish = new CountDownLatch(1);

Callable<ProductCard> slowLoader = () -> {
    loads.incrementAndGet();
    loaderStarted.countDown();
    if (!allowFinish.await(2, TimeUnit.SECONDS)) {
        throw new IllegalStateException("Test loader timeout");
    }
    return new ProductCard(/* dữ liệu kiểm thử */);
};

// Dùng ExecutorService và barrier để các request cùng gọi
// flight.run("tenant:42:product:982", slowLoader, Duration.ofSeconds(3)).
// Đảm bảo loaderStarted đã được kích hoạt, có follower đã tham gia,
// rồi mở allowFinish và await tất cả request.
// Kiểm tra loads == 1 trong flight và tất cả result hợp lệ.
~~~

Đây là **mã giả Java** (DTO/khởi tạo và test harness chưa đầy đủ), chỉ mô tả cách cố định thời điểm để tránh test phụ thuộc may rủi. Nếu chỉ khởi chạy rồi `sleep(100)`, các thread có thể không cùng vào flight và việc test qua một lần không chứng minh concurrency protocol đúng.

Khi kiểm thử distributed coordination, phải cố ý mô phỏng **pause lâu hơn lease**, mất ACK, timeout source và Redis failover; kiểm tra rằng token-safe unlock, revision guard và deadline có tác dụng trong các lịch xen kẽ đó. Thực hiện fault injection trong môi trường được kiểm soát, không trên dữ liệu người dùng thực.

## 14. Ma trận chẩn đoán khi đã bật single-flight nhưng hệ thống vẫn chậm

| Triệu chứng | Nguyên nhân có thể | Cách điều tra và hướng xử lý |
| --- | --- | --- |
| Source QPS không giảm | Phần lớn request là key khác nhau; flight key chứa request ID; loader hoàn tất quá nhanh trước khi request sau vào | Đo unique key rate, overlap thật sự, tách key theo ngữ nghĩa; không cần single-flight nếu không có duplicate loads |
| QPS giảm trong từng JVM nhưng toàn cụm vẫn tăng đỉnh | 100 instance cùng mở một leader cho key nóng | Đo leaders theo pod; thử phối hợp chọn lọc bằng Redis lease nếu lợi ích vượt chi phí |
| Follower timeout tăng | Loader chậm hoặc deadline chờ quá ngắn, pool DB đã nghẽn | Đo source latency, queue wait, leader duration; giới hạn tổng concurrent load và chọn timeout hợp đồng |
| In-flight map size tăng mãi | Loader không complete, không dọn entry, hoặc quá nhiều key khác nhau | Kiểm tra `finally`, timeout source, exception path và backpressure |
| Lỗi nguồn biến thành hàng loạt HTTP 500 | 100 follower nhận cùng lỗi leader | Xử lý lỗi rõ, retry có ngân sách, fallback được phép; không để follower cùng gọi nguồn sau lỗi |
| Cache rất nóng nhưng vẫn có stale data | Loader đọc replica lag, reader SET sau invalidation, key sai scope | Kiểm tra source revision, race, TTL và chính sách quyền; single-flight không bảo đảm correctness |
| Redis lock contention cao, không giảm DB QPS | Lease được tranh chấp nhưng source load không trùng nhiều, hoặc lease thường expire quá sớm | Đo duplicate leaders, lock wait, lease duration; cân nhắc bỏ lock hoặc đổi strategy |
| p99 xấu hơn sau khi dùng distributed lock | Polling Redis dày, follower chờ lâu, lock Redis thành nút cổ chai | Jitter/backoff, giới hạn wait, cân nhắc local-only hoặc cache stale theo hợp đồng |
| Cache key chưa có value dù leader đã thành công | Cache SET lỗi, serializer lỗi, quyền tenant khác hoặc value bị eviction ngay | Đo lỗi PUT/SET, memory policy, TTL và scope; tránh follower chờ vô hạn key không thể xuất hiện |
| Mỗi phút lại có đợt nghẽn | Các key được warmup/ghi cùng lúc cùng hết TTL | TTL jitter, refresh ahead và single-flight cùng lúc; đo expired/evicted và nguồn QPS |

### Tại sao cache size và TTL cũng ảnh hưởng single-flight?

Single-flight chỉ làm gọn **một đợt đang nạp**. Nếu working set lớn hơn capacity, Redis/Caffeine liên tục evict key, mỗi lần yêu cầu lại phải mở flight mới. Nếu TTL quá ngắn hoặc mọi key được ghi cùng thời điểm, nhiều flight khác key có thể chạy đồng thời, vượt khả năng nguồn.

Vì vậy vẫn cần theo dõi `expired_keys`, `evicted_keys` và bộ nhớ Redis; `RemovalCause.EXPIRED`, `RemovalCause.SIZE`, hit/miss Caffeine; kết hợp với metrics source load và key cardinality. Không cố sửa eviction do thiếu RAM bằng mỗi single-flight, cũng không kéo dài TTL chỉ để giảm loader khi dữ liệu phải mới.

## 15. Tình huống thực hành và lời giải

### Tình huống A — Sản phẩm nóng hết hạn đúng giờ cao điểm

API sản phẩm nhận 8.000 request/giây, mỗi 60 giây key sản phẩm hot bị expire. 20 pod đều có Caffeine L1; Redis L2 cũng có TTL 60 giây. DB đột ngột nhận vài trăm SELECT giống nhau.

**Gợi ý:** Đo hit/miss theo tầng và concurrent loaders cùng key. Trước hết dùng Caffeine loading API hoặc single-flight trong từng pod, TTL jitter cho nhiều key, giới hạn loader DB, theo dõi xem còn bao nhiêu request nguồn toàn cụm. Nếu 20 loader cùng key vẫn gây quá tải, cân nhắc Redis lease có double-check và timeout; không hứa exactly-once.

### Tình huống B — Gộp nhầm tenant

Hai tenant 42 và 84 đều có `productId=982` nhưng nội dung khác nhau. Developer đặt flight key là `productId`, còn cache key đã có tenant. Các request đồng thời có thể dùng chung Future trước khi ghi cache.

**Gợi ý:** Flight key cũng phải thể hiện danh tính dữ liệu và ngữ cảnh quyền. Gộp nhầm có thể rò dữ liệu giữa tenant dù cache key đúng. Kiểm tra authorization tại mỗi request, kể cả follower; xây key encoder chuẩn cùng scope, projection, locale và version.

### Tình huống C — Một follower ngắt kết nối

Leader đang tải báo cáo dùng chung, 30 follower đợi. Một user hủy request và framework kích hoạt cancellation.

**Gợi ý:** Hủy chờ của riêng user đó, không tự động cancel shared Future khi 29 follower vẫn cần. Loader có timeout/ownership rõ và registry được dọn khi nó hoàn tất. Nếu không còn follower nào, có thể xem xét chính sách hủy leader **có kiểm soát** nhưng phải bảo đảm không ảnh hưởng dữ liệu/sự kiện đang được dùng bởi bên khác.

### Tình huống D — Redis lease hết hạn, bản cũ ghi đè bản mới

Pod A giành lease hai giây, nguồn chậm ba giây. Pod B giành lease mới và cache revision 8; A sau đó SET revision 7.

**Gợi ý:** Token-safe unlock giúp A không xóa lease của B nhưng không ngăn A SET dữ liệu cũ. Cần cache write có điều kiện, revision fence/epoch và nguồn có thẩm quyền, hoặc chấp nhận stale trong giới hạn được phê duyệt. Tăng thời gian lease có thể giảm overlap nhưng không loại mọi pause mạng/GC.

### Tình huống E — Nguồn timeout rồi mọi follower retry

100 follower chờ một leader. Loader DB timeout; mỗi follower lập tức tự gọi DB để “cứu” request, làm connection pool cạn.

**Gợi ý:** Truyền lỗi một cách nhất quán, chọn retry budget chung và backoff với jitter, áp dụng circuit breaker/bulkhead. Nếu nguồn không thể phục vụ, trả lỗi tạm thời hoặc snapshot stale **chỉ khi hợp đồng cho phép**. Không coi timeout là not-found.

### Tình huống F — Not-found tạo ra một flight mới ở mọi request

Một ID không tồn tại được request 2.000 lần/giây. Mỗi đợt đồng thời gộp được vài lần, nhưng ngay sau đó flight kết thúc và một lượt khác lại đọc DB.

**Gợi ý:** Single-flight chỉ gộp các nạp **chồng thời gian**. Với not-found xác nhận, cân nhắc negative cache có kiểu và TTL ngắn, cùng invalidation sau khi đối tượng được tạo. Không cache 403 thành 404 chung hoặc cache lỗi 500; cần key đúng scope để tránh lộ sự tồn tại của dữ liệu nhạy cảm.

## 16. Checklist thiết kế và vận hành single-flight

- [ ] Đã xác định **nguyên nhân cache miss** và chứng minh có nhiều nạp trùng cùng key, không chỉ miss rate cao.
- [ ] Flight key phản ánh đúng dữ liệu cần lấy: tenant, quyền, locale, bộ lọc, projection và version liên quan.
- [ ] Mọi request đều được xác thực/kiểm tra quyền; follower không được xem là ngoại lệ.
- [ ] Đã tra cache trước, leader tra **lại sau khi giành quyền**, rồi mới gọi nguồn.
- [ ] Trong một JVM, đã ưu tiên API provider như Caffeine `Cache.get` khi phù hợp trước khi viết registry custom.
- [ ] Nếu dùng custom Future map, leader/follower được phân xử nguyên tử, lỗi được complete, entry được gỡ bằng compare-and-remove và không có khóa toàn cục quanh I/O.
- [ ] Follower có timeout, client cancel không phá shared Future, loader có timeout riêng và giới hạn tổng concurrent loads.
- [ ] Có chính sách rõ cho null/not-found, source 500, Redis timeout, retry budget và stale fallback; không cache lỗi tạm thời thành dữ liệu hợp lệ.
- [ ] Đã phân biệt local single-flight và distributed coordination; `@Cacheable(sync=true)` không tự là lock toàn cụm.
- [ ] Nếu dùng Redis lease, SET NX PX có token, unlock kiểm tra ownership nguyên tử, double-check cache và xử lý lease expiry/failover.
- [ ] Có phương án chống leader hết lease nhưng ghi revision cũ khi hợp đồng độ mới yêu cầu; token-safe unlock thôi chưa đủ.
- [ ] Đã bảo vệ invalidation/writer race, cache value version, replica lag và quyền truy cập sau commit.
- [ ] Đã cân nhắc TTL jitter, admission/eviction, size/weight, refresh và giới hạn concurrency cho nhiều **key khác nhau**.
- [ ] Đã đo leader/follower, in-flight count, follower wait p99, nguồn load thực tế, DB QPS, cache error, staleness và duplicate leader trên nhiều pod.
- [ ] Đã kiểm thử 100 request cùng key, 100 key khác nhau, lỗi leader, timeout/cancel, Redis outage, lease hết hạn, rollback/invalidation và cold start.
- [ ] Có rollback/feature flag khi distributed coordination làm tăng p99 hoặc không đem lại lợi ích đủ lớn.

**Ghi nhớ:** Single-flight **không phải cache mới, không phải distributed transaction và không phải bảo đảm exactly-once**. Nó là cơ chế để nhiều request cùng chờ **một công việc nạp đang diễn ra cho đúng một key**, giảm đột biến tải nguồn khi cache miss. Dùng nó cùng key đúng scope, TTL/eviction hợp lý, timeout và giới hạn tải; khi có nhiều instance hoặc cập nhật đồng thời, phải bổ sung cơ chế nhất quán và đo lường phù hợp để hệ thống vừa nhanh vừa đúng.
