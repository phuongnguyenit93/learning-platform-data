# Đồng bộ hóa bộ nạp và xử lý lỗi tính toán

> **Chương:** Cache trong JVM  
> **Module:** DATA_CACHING

Một dịch vụ Spring Boot sử dụng Caffeine để cache chi tiết sản phẩm. Khi một key vừa hết hạn, 60 request tới gần như cùng lúc. Nếu code làm `cache.getIfPresent(key)`, thấy miss rồi mỗi request tự gọi repository, database có thể chịu 60 lượt tải trùng nhau. Lập trình viên đổi sang `cache.get(key, loader)` để đồng bộ quá trình tính một giá trị. Nhưng sau đó repository timeout. **Ai nhận exception? Request nào được phép retry? Cache có giữ lỗi lại không? Nếu một thread bị hủy khi đang tải thì các thread khác ra sao?**

Các câu hỏi ấy là trọng tâm của **đồng bộ hóa bộ nạp và xử lý lỗi tính toán trong cache JVM**. Cơ chế gộp công việc giúp giảm stampede, nhưng nếu không hiểu rõ vòng đời loader và nhánh thất bại, ứng dụng vẫn có thể nghẽn thread, nạp lặp khi lỗi, trả nhầm `null` thành không tồn tại hoặc ghi một kết quả đã cũ sau invalidation.

Bài học thuộc module **DATA_CACHING**: thiết kế cache để giảm độ trễ và tải nguồn mà vẫn kiểm soát tính đúng đắn, độ mới và dung lượng; thực hành key, TTL, eviction, invalidation, chống cache stampede, cache phân tán với Caffeine, Redis và Spring Cache rồi đo hiệu quả vận hành. Chương **Cache trong JVM** tập trung vào hành vi trong một tiến trình Java: nhiều thread đọc chung một cache, chia sẻ phép tải, truyền lỗi và dọn trạng thái đúng cách.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **cache lookup**, **cache load**, **leader/follower**, **giá trị đã cache** và **tác vụ đang tải (in-flight)**.
2. Giải thích vì sao chuỗi `getIfPresent → load → put` tạo race, còn phép tra cứu có đồng bộ theo key tránh được nhiều phép tải trùng.
3. Sử dụng đúng `Cache.get`, `LoadingCache`, `AsyncLoadingCache` của Caffeine và hiểu giới hạn của chúng khi loader gặp lỗi.
4. Phân loại `FOUND`, `ABSENT`, `EMPTY`, `null` hợp lệ, exception, timeout và cancellation.
5. Thiết kế truyền exception, cleanup, retry/backoff, timeout và hủy request mà không vô tình hủy công việc chung.
6. Phân tích rủi ro loader đệ quy, khóa lâu, thread-pool starvation, invalidation race và dữ liệu chưa commit.
7. Đo số lượt nạp thực, request chờ, lỗi nguồn, GC/CPU và viết test concurrency xác định được race.

## 2. Cache miss đồng thời là một bài toán đồng bộ

Giả sử key `tenant:acme:product:42` chưa có trong JVM:

~~~text
Thread A: getIfPresent(key) -> null
Thread B: getIfPresent(key) -> null
Thread C: getIfPresent(key) -> null

Thread A: repository.load(42) -> DB query #1
Thread B: repository.load(42) -> DB query #2
Thread C: repository.load(42) -> DB query #3

Thread A/B/C: cache.put(key, value)
~~~

Ngay cả khi `ConcurrentHashMap` bảo đảm các thao tác map riêng lẻ an toàn luồng, **chuỗi thao tác nhiều bước không tự nguyên tử**. Cả ba thread đều có thể nhìn thấy miss trước khi một thread put.

~~~mermaid
sequenceDiagram
    participant A as Thread A
    participant B as Thread B
    participant K as Cache
    participant DB as Database
    A->>K: getIfPresent(K)
    K-->>A: MISS
    B->>K: getIfPresent(K)
    K-->>B: MISS
    A->>DB: load(K)
    B->>DB: load(K)
    DB-->>A: value
    DB-->>B: value
    A->>K: put(K,value)
    B->>K: put(K,value)
~~~

Đó là **check-then-act race**. Vấn đề có thể trầm trọng hơn khi loader đắt: một source call mất 200 ms; key nhận 500 request/giây, nên khoảng 100 request có thể tới trong cửa sổ load theo ước lượng traffic đều. Không có cơ chế gộp, chúng có thể đồng loạt đẩy tải về nguồn.

## 3. Đồng bộ hóa loader mang lại bảo đảm gì?

Một cơ chế load có đồng bộ được thiết kế để nhiều thread cần **cùng key** không cùng thực hiện các phép tính chồng lấn vô ích:

~~~mermaid
flowchart TD
    R[Request đọc key K] --> C{Cache có value hợp lệ?}
    C -->|Có| H[HIT: trả value]
    C -->|Không| F{Đã có loader in-flight cho K?}
    F -->|Có| W[Chờ hoặc gắn vào completion đang chạy]
    F -->|Không| L[Đăng ký làm leader cho K]
    L --> S[Leader gọi source loader]
    S --> O{Kết quả?}
    O -->|Thành công và cacheable| P[Publish value có kiểm soát]
    O -->|Lỗi| X[Truyền failure, không cache lỗi như data]
    P --> E[Hoàn thành và giải phóng in-flight]
    X --> E
    W --> E
    E --> A[Caller nhận value hoặc failure]
~~~

**Phạm vi bảo đảm cần nói rõ:**

- Thường là **theo key**, không phải khóa toàn bộ cache.
- Với Caffeine trong JVM, phạm vi là **một cache instance/JVM**. Pod khác có loader và Caffeine riêng.
- Nó giúp tránh các load **đang chồng thời gian**, không đảm bảo một key chỉ được nạp **một lần trong suốt đời ứng dụng**.
- Khi tải thất bại, một request đến **sau thất bại** có thể mở một lần tải mới.
- Một load duy nhất không có nghĩa kết quả đủ mới nếu database/replica thay đổi trong lúc load.

Sự khác nhau giữa **đồng bộ việc nạp** và **cache giá trị lâu dài** đặc biệt quan trọng. Một entry thành công có TTL, capacity và eviction; một tác vụ in-flight thường chỉ tồn tại trong lúc source đang chạy.

## 4. Cách sai: getIfPresent rồi put trong nhiều thread

~~~java
ProductDto getProduct(ProductKey key) {
    ProductDto cached = products.getIfPresent(key);
    if (cached != null) {
        return cached;
    }

    // Sai nếu muốn bảo đảm chỉ một loader chạy cho cùng key.
    ProductDto loaded = repository.load(key);
    products.put(key, loaded);
    return loaded;
}
~~~

Lỗ hổng không phải do Caffeine không thread-safe; **mỗi API call là an toàn**, nhưng toàn bộ đoạn code không nguyên tử. Nếu hai loader đọc tại hai snapshot khác nhau:

~~~text
Thread A: đọc source version 8, hoàn thành chậm.
Thread B: đọc source version 9, hoàn thành nhanh và put v9.
Thread A: put v8 sau cùng.
~~~

Cache bị **ghi lùi version**. Cơ chế gộp loader giảm một loại cạnh tranh, nhưng khi có write/invalidation chạy song song vẫn cần version/generation. Không xem đồng bộ hóa loader là giải pháp thay thế consistency.

## 5. Caffeine Cache.get(key, mappingFunction)

Với cache đồng bộ Caffeine, API `Cache.get(key, mappingFunction)` cung cấp đường **lookup hoặc tính giá trị nguyên tử cho key**. Nó phù hợp khi loader lấy dữ liệu trong cùng JVM và thực thi đồng bộ.

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

record ProductKey(String tenantId, long productId) {}

final class ProductCache {
    private final ProductRepository repository;

    private final Cache<ProductKey, ProductDto> cache =
        Caffeine.newBuilder()
            .maximumSize(10_000)
            .expireAfterWrite(Duration.ofMinutes(5))
            .recordStats()
            .build();

    ProductCache(ProductRepository repository) {
        this.repository = repository;
    }

    ProductDto get(ProductKey key) {
        return cache.get(key, ignored -> repository.load(key));
    }
}
~~~

Nếu giá trị đã có, `mappingFunction` không được gọi để nạp lại. Nếu miss, Caffeine điều phối việc tính và cài đặt kết quả theo key, giảm những lần nạp trùng xảy ra đồng thời cho cùng một cache instance.

### Những giới hạn phải hiểu

1. `get` có thể **chặn caller** trong khi mapping function đang chạy. Không đặt I/O treo vô hạn trong loader.
2. Hàm tính cần **ngắn, giới hạn và có thể thực thi an toàn**; loader chạy lâu có thể làm tăng thời gian các thread khác chờ.
3. Không nên cập nhật chính cache theo cách gây recursion/khóa vòng trong mapping function, nhất là với **cùng key**.
4. Nếu mapping function **trả null**, Caffeine không lưu mapping null như một giá trị thành công; lần đọc sau có thể miss lại.
5. Nếu mapping function **ném exception**, không có value thành công để cache. Các request đến sau có thể tính lại; không coi exception như negative-cache.
6. `get` của Caffeine chỉ đồng bộ trong **cache instance** này. Các instance khác cùng dùng một database vẫn có thể nạp cùng key.

**Cảnh báo về lỗi:** câu “một loader cho một key” không có nghĩa **toàn bộ request tới gần thời điểm lỗi** nhận cùng một exception từ một lần loader. Nếu loader thất bại nhanh và mapping chưa được lưu, những request tiếp theo có thể khởi động các lượt tính **nối tiếp**, thậm chí cùng một đợt HTTP.

## 6. LoadingCache: đóng gói loader tập trung

Với dữ liệu mà mọi caller dùng cùng một logic nạp, `LoadingCache` gom loader vào cấu hình:

~~~java
import com.github.benmanes.caffeine.cache.LoadingCache;
import com.github.benmanes.caffeine.cache.Caffeine;

final class ProductLookupCache {
    private final ProductRepository repository;

    private final LoadingCache<ProductKey, ProductLookup> cache;

    ProductLookupCache(ProductRepository repository) {
        this.repository = repository;
        this.cache = Caffeine.newBuilder()
            .maximumSize(20_000)
            .expireAfterWrite(Duration.ofMinutes(3))
            .recordStats()
            .build(key -> repository.lookup(key));
    }

    ProductLookup get(ProductKey key) {
        return cache.get(key);
    }
}
~~~

Ở đây `repository.lookup(key)` là phương thức giả định trả về kiểu kết quả tường minh. LoadingCache được dùng nhiều nơi trong service nên hạn chế việc mỗi caller tự viết lại trình tự **lookup → load → put** không nguyên tử.

### Cache.get so với LoadingCache.get

| Khía cạnh | `Cache.get(key, function)` | `LoadingCache.get(key)` |
| --- | --- | --- |
| Khai báo loader | Tại mỗi call site | Gắn với cache lúc build |
| Tính nguyên tử theo key khi miss | Có theo semantics API | Có theo cơ chế loader của Caffeine |
| Dễ thống nhất quy tắc tải | Phụ thuộc các call site | Thường dễ hơn với loader tập trung |
| Null/error | Không lưu null hoặc exception như value thành công | Tương tự; lần sau có thể tải lại |
| Dễ đặt policy chung | Cần discipline của service | Thuận tiện hơn cho cache có một nguồn dữ liệu |

Không nên cho hai call site cùng `Cache.get` với **hai mapping function có ý nghĩa khác nhau** dưới cùng một key/cache name. Thứ tự request sẽ quyết định value nào được cache, có thể sai nghiệp vụ. Mỗi key phải đại diện cho một kết quả có ngữ nghĩa nhất quán.

## 7. Không tìm thấy, giá trị null và lỗi tính toán là ba trạng thái khác

Nếu dùng `null` cho mọi trường hợp, một cache miss có thể bị nhầm với bản ghi không tồn tại hoặc một database call thất bại.

| Trạng thái nguồn | Kết luận hợp lệ | Tác vụ loader | Cache lâu dài? |
| --- | --- | --- | --- |
| Tìm thấy record | `FOUND(value)` | Thành công | Có thể cache theo TTL/size |
| Truy vấn thành công nhưng không có record | `ABSENT` | Thành công về mặt truy vấn | Có thể negative-cache ngắn |
| Truy vấn thành công, danh sách rỗng | `EMPTY(list)` | Thành công | Có thể cache theo policy |
| Có giá trị nghiệp vụ null hợp lệ | `PRESENT_NULL` | Thành công với kiểu/sentinel rõ | Tùy chính sách/provider |
| Database timeout/lỗi kết nối | `FAILURE` | Exception | **Không** lưu thành `ABSENT` |
| Caller hủy yêu cầu | `CANCELLED` theo caller | Không đồng nghĩa source thất bại | Không phải dữ liệu nghiệp vụ |

Một cách biểu diễn tường minh bằng Java 17:

~~~java
sealed interface ProductLookup
        permits ProductLookup.Found, ProductLookup.Absent {
    record Found(ProductDto value) implements ProductLookup {}
    record Absent() implements ProductLookup {}
}

ProductLookup lookup(ProductKey key) {
    return repository.find(key)
        .<ProductLookup>map(ProductLookup.Found::new)
        .orElseGet(ProductLookup.Absent::new);
}
~~~

Loader **trả `new ProductLookup.Absent()`** khi nguồn đã xác nhận không tìm thấy; đây là một value Java khác null nên có thể cache. Loader **ném exception** khi không xác định được dữ liệu nguồn. Nếu hệ thống cần phân biệt `PRESENT_NULL`, thêm một nhánh trong kiểu kết quả thay vì biến một lỗi thành null.

### Negative cache có giới hạn riêng

`ABSENT` có thể dùng TTL ngắn hơn `FOUND` vì đối tượng mới có thể được tạo sau đó. Nếu INSERT commit, phải invalidate entry negative tương ứng theo contract. Không đặt một lỗi DB 503 vào cache như `Absent` để “giảm tải”; đây là **đánh đổi tính đúng đắn lấy hit rate giả**.

## 8. Xử lý exception khi loader chạy đồng bộ

Khi gọi:

~~~java
ProductLookup result = cache.get(key, ignored -> {
    return repository.lookup(key); // Có thể ném runtime exception.
});
~~~

Nếu repository ném một exception runtime, call không có value thành công để lưu. Với checked exception, API mapping function Java thông thường không cho ném trực tiếp; ứng dụng có thể dùng một exception wrapper có ngữ nghĩa rõ để chuyển tải rồi map ra HTTP error.

~~~java
final class SourceUnavailableException extends RuntimeException {
    SourceUnavailableException(String message, Throwable cause) {
        super(message, cause);
    }
}

ProductLookup load(ProductKey key) {
    try {
        return repository.lookup(key);
    } catch (TransientDatabaseException e) {
        throw new SourceUnavailableException(
            "Product source temporarily unavailable", e);
    }
}
~~~

`TransientDatabaseException` là exception giả định của adapter dữ liệu. Chỉ wrap loại lỗi phù hợp; không bắt mọi `Exception` rồi trả `Absent`. Handler HTTP có thể ánh xạ `SourceUnavailableException` sang 503 với correlation ID riêng của caller, nhưng **không trả stack trace/chi tiết hạ tầng cho client**.

### Hệ quả quan trọng sau khi lỗi

~~~text
t=0   A miss, bắt đầu loader.
t=5   B tới, có thể chờ cùng phép tính đang chạy.
t=80  Loader của A thất bại.
t=81  Cache vẫn không có value thành công.
t=82  C tới, có thể thử loader mới ngay.
~~~

Trong cùng một cửa sổ traffic, một loader thất bại rất nhanh có thể dẫn đến **nhiều lần thử nối tiếp**. Caffeine gộp công việc đang chồng thời gian nhưng không tự đưa ra backoff, retry budget, circuit breaker hoặc lỗi đã được cache trong một khoảng thời gian.

## 9. Vì sao không cache trực tiếp Throwable?

Một cách tưởng như tiện là giữ:

~~~text
cache[key] = {
  value: null,
  error: SourceTimeoutException,
  ttl: 300s
}
~~~

Nếu không có contract rõ, nó có thể khiến source đã hồi phục nhưng người dùng vẫn nhận lỗi trong 5 phút. Những vấn đề khác:

- Exception có thể mang stack trace, nguyên nhân nội bộ hoặc thông tin nhạy cảm.
- Lỗi tùy caller/credential không được chia sẻ sang tenant/quyền khác.
- Lỗi dạng timeout khác với nguồn xác nhận không có dữ liệu.
- Giữ Throwable làm value có thể giữ cả object graph không cần thiết và tăng heap/GC.
- Một exception xảy ra trước khi DB commit/failover được phục hồi có thể không còn đúng sau vài mili giây.

Nếu cần **failure dampening**, hãy làm rõ policy:

~~~text
Trạng thái: SOURCE_TEMPORARILY_UNAVAILABLE
Scope: cache group/source/tenant phù hợp
Retry-after: ngắn, có giới hạn và cơ chế hồi phục
Client: nhận lỗi tạm thời hoặc fallback hợp lệ
~~~

Đây là **chính sách điều tiết retry**, không phải cache một value `FOUND` hay `ABSENT`. Có thể dùng circuit breaker, semaphore hoặc một state riêng thay vì để exception dưới key dữ liệu bình thường.

## 10. Retry ngay trong loader có thể gây khuếch đại tải

Một loader được gộp không phải lúc nào cũng nên tự retry nhiều lần:

~~~text
50 callers cùng key K
  -> 1 leader
     -> DB query #1 timeout
     -> retry #2 timeout
     -> retry #3 timeout
  -> 50 callers chờ lâu rồi cùng nhận lỗi
~~~

Số source calls trong đợt vẫn là **3**, không phải 1, vì loader retry nội bộ. Nếu 1.000 key khác nhau cùng lỗi, có thể có 3.000 calls dù mỗi key chỉ có một leader.

**Cần phối hợp:**

1. Source I/O timeout rõ ràng.
2. Tổng request deadline, để retry không kéo dài vượt khả năng chờ của caller.
3. Retry budget (số lượt/thời gian/capacity), phân loại lỗi transient và permanent.
4. Exponential backoff + jitter để tránh đồng loạt retry.
5. Circuit breaker và backpressure khi nguồn bị lỗi diện rộng.
6. Bounded concurrent source loads giữa **các key khác nhau**.

Đừng retry các lỗi permanent như input sai, schema không tương thích hoặc business constraint với cùng request; điều đó chỉ làm tăng CPU và latency.

## 11. Đồng bộ theo key không có nghĩa khóa toàn bộ nguồn

Giả sử có 100 key khác nhau và mỗi key đang miss. `Cache.get(key, loader)` giúp giảm trùng load **bên trong cùng key**, nhưng không giới hạn số key khác nhau được tải song song. Nếu mỗi key sinh một JDBC query thì database vẫn có thể chịu 100 lượt nạp đồng thời.

Một tầng bảo vệ thứ hai là **semaphore/concurrency budget** cho source:

~~~java
import java.util.concurrent.Semaphore;

final class GuardedLoader {
    private final Semaphore sourcePermits = new Semaphore(16);
    private final ProductRepository repository;

    GuardedLoader(ProductRepository repository) {
        this.repository = repository;
    }

    ProductLookup load(ProductKey key) {
        boolean acquired = sourcePermits.tryAcquire();
        if (!acquired) {
            throw new SourceBusyException("Source load budget exhausted");
        }
        try {
            return repository.lookup(key);
        } finally {
            sourcePermits.release();
        }
    }
}
~~~

`SourceBusyException` và repository là thành phần giả định. Mẫu **fail-fast** trên dùng `tryAcquire()` không đợi; một thiết kế khác có thể cho phép chờ có timeout. Nếu thực hiện trên nhiều JVM, mỗi JVM có 16 permits: tổng số call toàn cụm có thể cao hơn nhiều. Cần tính **ngân sách nguồn chung**, không chỉ budget của một pod.

**Không gọi source vô hạn trong `synchronized`/lock toàn cục**: cách đó tránh trùng bằng cách tuần tự hóa tất cả key, khiến key A chậm làm key B vô can cũng chậm. Đồng bộ theo key kết hợp giới hạn tổng tải thường cân bằng hơn.

## 12. AsyncLoadingCache: dùng CompletableFuture để chia sẻ công việc

Khi nguồn hỗ trợ API bất đồng bộ hoặc cần tránh chặn thread phục vụ request, `AsyncLoadingCache` quản lý những future đang tải:

~~~java
import com.github.benmanes.caffeine.cache.AsyncLoadingCache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;

final class AsyncProductCache {
    private final AsyncLoadingCache<ProductKey, ProductLookup> cache;

    AsyncProductCache(ProductRepository repository) {
        this.cache = Caffeine.newBuilder()
            .maximumSize(20_000)
            .expireAfterWrite(Duration.ofMinutes(3))
            .buildAsync((key, executor) ->
                CompletableFuture.supplyAsync(
                    () -> repository.lookup(key), executor));
    }

    CompletableFuture<ProductLookup> get(ProductKey key) {
        return cache.get(key);
    }
}
~~~

`repository.lookup` trong ví dụ là thao tác đồng bộ được **đưa sang executor**. Cách này không biến JDBC blocking thành I/O non-blocking: thread trong executor vẫn bị chiếm khi query chạy. Với API non-blocking thật, loader có thể trả trực tiếp future từ client không chặn thread.

### Điều gì được chia sẻ?

Trong một giai đoạn cùng key đang được tải, các `get(key)` có thể lấy **cùng quá trình bất đồng bộ** thay vì khởi chạy nhiều loader. Những caller đang giữ shared future quan sát completion:

~~~text
Future<ProductLookup>
    ├── complete(Found(product))
    ├── complete(Absent())
    └── completeExceptionally(timeout/error)
~~~

Khi load hoàn tất thành công, cache có thể giữ value. Khi future nạp **hoàn tất exceptionally**, Caffeine không coi đó là cache value thành công và có cơ chế loại entry nạp lỗi; request đến sau có thể tạo lượt load mới. Không mặc định mọi request “gần nhau” đều mãi chia sẻ **một** exceptional completion nếu task đã được dọn.

## 13. Future completion, unwrap lỗi và API boundary

Nếu gọi `join()` trên future thất bại, Java thường ném `CompletionException` bao bọc nguyên nhân; `get()` có thể ném `ExecutionException`. API service nên phân loại **cause** thay vì đánh đồng wrapper với lỗi nguồn.

~~~java
CompletableFuture<ProductLookup> future = cache.get(key);

return future.handle((value, error) -> {
    if (error == null) {
        return mapToHttpResponse(value);
    }
    Throwable cause = unwrapCompletion(error);
    return mapFailureToHttpResponse(cause);
});
~~~

`unwrapCompletion` và các hàm map là abstraction minh họa. Chúng phải **giữ được nguyên nhân** để log/trace kỹ thuật nhưng trả thông tin phù hợp cho caller; `ABSENT` được map thành 404 theo nghiệp vụ, còn database timeout thường là 503/504 tương ứng, không phải cùng một kết quả.

### Failure fan-out

~~~text
1 source load bị timeout.
20 caller đã join cùng completion.

source_load_failure_total += 1
request_failure_total     += 20 (nếu mọi caller đều không có fallback)
~~~

Một lỗi loader có thể ảnh hưởng nhiều request. Ngược lại, không thể suy từ 20 HTTP 503 rằng database đã bị gọi 20 lần. Nên đo cả **số lượt load thực**, **số follower** và **số request bị ảnh hưởng**.

## 14. Hủy một request không đồng nghĩa hủy future dùng chung

Đây là lỗi tinh vi khi dùng `AsyncLoadingCache`. Giả sử hai HTTP request cùng key:

~~~text
t=0   A gọi cache.get(K) -> shared future F đang tải.
t=5   B gọi cache.get(K) -> cũng quan sát F.
t=20  Client A đóng kết nối / hết deadline HTTP.
t=100 Loader hoàn thành; B vẫn muốn nhận giá trị.
~~~

Nếu xử lý cancellation của A bằng `F.cancel(true)`, A có thể làm **F chuyển sang cancelled**, ảnh hưởng tới B và các caller đang chia sẻ. Thậm chí khi I/O nền không bị hủy ở mức driver, các follower có thể đã mất completion.

**Quy tắc:** timeout/cancel của một caller là trạng thái **riêng của caller**. Chỉ hủy source load chung khi coordinator thực sự biết không còn ai cần kết quả và việc hủy được hỗ trợ an toàn; trong nhiều ứng dụng, không nên tối ưu phức tạp này ngay từ đầu.

| Thành phần | Được hủy khi A rời request? |
| --- | --- |
| Promise/response của riêng A | **Có**, ngừng chờ và giải phóng tài nguyên caller |
| Shared future đang phục vụ B | **Không tự động** |
| JDBC/HTTP source operation | Chỉ khi có policy rõ, không còn nhu cầu và có cơ chế hủy đúng |
| Entry cache đã lưu thành công | Không chỉ vì một client đóng kết nối |

### Những API timeout cần đọc semantics

Một số phương thức thao tác **trên chính CompletableFuture được gọi**. Ví dụ dùng `orTimeout(...)` hoặc `completeOnTimeout(...)` trực tiếp trên shared future có thể làm future chung hoàn tất theo thời hạn của **một** request. Tốt hơn là tạo **future riêng cho caller**, tiếp nhận kết quả từ future chung, nhưng timeout độc lập.

## 15. Mẫu timeout riêng cho từng caller

Một cách tối giản là tạo một `CompletableFuture` “view” cho request và một scheduled timeout; không sửa hoặc cancel future chia sẻ:

~~~java
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

static <V> CompletableFuture<V> withCallerDeadline(
        CompletableFuture<V> shared,
        Duration timeout,
        ScheduledExecutorService scheduler) {

    CompletableFuture<V> perCaller = new CompletableFuture<>();

    ScheduledFuture<?> alarm = scheduler.schedule(
        () -> perCaller.completeExceptionally(
            new TimeoutException("Request wait deadline exceeded")),
        timeout.toNanos(),
        TimeUnit.NANOSECONDS
    );

    shared.whenComplete((value, error) -> {
        if (error == null) {
            perCaller.complete(value);
        } else {
            perCaller.completeExceptionally(error);
        }
    });

    perCaller.whenComplete((value, error) -> alarm.cancel(false));
    return perCaller;
}
~~~

Mẫu dùng **scheduler có vòng đời được quản lý** và giả định `timeout` hợp lệ, dương, không overflow khi chuyển nano. `CompletableFuture.complete(...)` chỉ hoàn thành một lần nên nếu source và deadline cùng tới, một nhánh thắng; nhánh còn lại không ghi đè kết quả đã hoàn tất. Nếu caller cancel `perCaller`, `shared` không bị cancel tự động.

**Những việc còn phải thiết kế cho production:**

- Scheduler bounded và dừng đúng lúc khi service shutdown.
- Source operation có timeout riêng, không chỉ giới hạn thời gian chờ follower.
- Nếu request bị huỷ, vẫn có khả năng callback lưu tham chiếu tới `perCaller` đến khi `shared` hoàn tất; nguồn treo vô hạn có thể gây leak.
- Giới hạn lượng request đang chờ; không tạo hàng trăm nghìn callback mà không có backpressure.
- Bản thân `shared` và value trả về cần tuân theo freshness/version contract.

Đặc biệt, `get(timeout, unit)` trên một follower chỉ giới hạn **thời gian chờ follower**, không tự áp timeout tới loader. Cả hai tầng deadline đều cần được xác định.

## 16. Phân biệt timeout, interruption và cancellation

### Timeout nguồn

DB client hoặc API client quá thời hạn nạp. Loader phải kết thúc bằng lỗi, cho phép Caffeine dọn trạng thái load thất bại và ứng dụng retry theo policy.

### Thread interruption

Một loader đồng bộ đang chạy có thể nhận `InterruptedException` khi đợi semaphore/queue/I/O có hỗ trợ interrupt:

~~~java
try {
    return doBlockingLoad();
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    throw new SourceUnavailableException(
        "Interrupted while loading source", e);
}
~~~

Ở đây `doBlockingLoad` là API giả định. Phục hồi interrupt flag thường quan trọng nếu code xử lý trạng thái ngắt, nhưng chính sách propagate còn phụ thuộc framework và call path. **Không swallow interruption rồi trả dữ liệu rỗng**: source chưa hoàn tất không thể được diễn giải là `ABSENT`.

### Cancellation của Future

Cancellation là trạng thái của một future/tác vụ, không nhất thiết có nghĩa I/O nền đã dừng. `cancel(true)` không bảo đảm mọi driver HTTP/JDBC thực sự ngừng, đặc biệt với blocking I/O không tôn trọng interruption. Vì thế cần đo **source operation còn chạy** và quản lý permit/pool đúng, thay vì chỉ đếm future đã cancelled.

## 17. Loader chạy lâu có thể làm nghẽn thread pool

Đồng bộ loader giải quyết trùng lặp, nhưng không loại bỏ chờ:

~~~text
Tomcat worker pool: 200 threads.
Redis/DB đang chậm 3 giây.
100 requests cùng một key miss:
    1 leader bị chặn ở DB.
    99 followers cũng có thể bị chặn chờ load.
=> Phần lớn worker threads vẫn đang bận.
~~~

Số query nguồn giảm, nhưng thread pool vẫn có thể cạn nếu rất nhiều request đồng thời **chờ**. Điều này quan trọng khi ứng dụng có servlet workers cố định hoặc nguồn rất chậm.

### Hướng xử lý

1. Đặt source timeout theo deadline request.
2. Giới hạn số caller chờ cùng key và số key đang có load.
3. Dùng async/reactive path đúng cách nếu kiến trúc cần nhiều concurrent I/O; không chạy JDBC blocking trên event-loop thread.
4. Khi quá tải, trả lỗi/queue bounded thay vì tăng không giới hạn số thread.
5. Tách circuit breaker/retry budget khỏi cơ chế đồng bộ theo key.
6. Đo worker queue length, blocked threads, pool active count và p95/p99 wait.

**Không chọn API async chỉ để làm đẹp:** `CompletableFuture.supplyAsync(() -> blockingJdbcCall(), executor)` chuyển sự chặn sang một executor khác nhưng không làm biến mất số thread bị chiếm. Đặt capacity cho executor và database pool, đồng thời dự phòng phương án reject khi nguồn chậm.

## 18. Reentrancy, recursive load và deadlock

Không nên viết loader gọi lại cache cho **chính key đang được tính**:

~~~java
// Mô phỏng lỗi thiết kế; KHÔNG dùng trong production.
ProductDto broken(ProductKey key) {
    return cache.get(key, k ->
        cache.get(k, ignored -> repository.load(k)));
}
~~~

Loader ngoài đang cố tính `key`, loader trong lại đợi/tính **chính key ấy**. Tùy implementation và call path, việc cập nhật/đợi đệ quy có thể dẫn tới lỗi runtime, block hoặc deadlock; không có nghĩa nó sẽ tự “tái sử dụng tính toán hiện tại” một cách an toàn.

Một rủi ro khác là **chu trình nhiều key**:

~~~text
Thread A đang load key X, cần cache key Y.
Thread B đang load key Y, cần cache key X.
Hai bên chờ nhau nếu các loader đều đồng bộ blocking.
~~~

### Quy tắc tránh vòng chờ

- Loader nên là một hàm tải dữ liệu từ **nguồn có thẩm quyền**, ít side effects và giới hạn thời gian.
- Không tự gọi `get` cùng key từ bên trong mapping function.
- Hạn chế loader vừa giữ lock nghiệp vụ vừa đợi loader của cache khác.
- Nếu thật sự có dependency theo nhiều key, thiết kế **thứ tự khóa cố định** hoặc tính toán ngoài vùng đồng bộ rồi publish có kiểm soát.
- Không thực thi network call vô thời hạn trong callback hoặc maintenance của cache.

**Caffeine không cung cấp lời hứa mọi graph phụ thuộc cache đều deadlock-free.** Phải thiết kế và kiểm thử dependency ở tầng ứng dụng.

## 19. Dùng ConcurrentHashMap.computeIfAbsent: khi nào phù hợp?

Java cung cấp `ConcurrentHashMap.computeIfAbsent` để tính một mapping chưa có theo key một cách nguyên tử:

~~~java
ConcurrentHashMap<ProductKey, ProductDto> simple =
    new ConcurrentHashMap<>();

ProductDto value = simple.computeIfAbsent(key, repository::load);
~~~

Nó tránh race của check-then-act và có semantics hữu ích khi cache nhỏ, thời gian sống bằng process và không cần TTL/eviction. Nhưng:

| Tính năng | ConcurrentHashMap | Caffeine |
| --- | --- | --- |
| Atomic compute khi mapping chưa có | Có | Có qua `Cache.get`/loader API |
| TTL expire-after-write/access | Không tích hợp sẵn | Có |
| Size/weight eviction | Không tích hợp sẵn | Có |
| Cache stats | Tự xây | Hỗ trợ `recordStats` |
| Async loading/refresh policy | Tự xây | Có API tương ứng |
| Policy theo capacity, admission/maintenance | Phải tự xử lý | Cache library cung cấp |

### Hai quy tắc computeIfAbsent quan trọng

1. Mapping function **không nên thay đổi chính map** theo cách đệ quy/cạnh tranh nguy hiểm trong lúc tính; Java cũng cảnh báo các phép update đệ quy có thể không hoàn tất.
2. Nếu function trả null hoặc ném exception, mapping **không được tạo**. Một đợt lỗi nhanh có thể khiến nhiều thread tới sau lần lượt chạy function lại.

Lấy `ConcurrentHashMap` làm cache không có TTL và capacity có thể làm heap tăng không giới hạn nếu key cardinality lớn. Với module thiết kế cache thật, Caffeine thường thuận tiện hơn.

## 20. Spring Cache @Cacheable(sync=true) và phạm vi đồng bộ

Spring Cache có `sync = true` để yêu cầu provider đồng bộ việc tải giá trị cho một key khi cache miss:

~~~java
@Service
public class ProductQueryService {
    private final ProductRepository repository;

    public ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productDetails",
        key = "#p0 + ':' + #p1",
        sync = true
    )
    public ProductDto getProduct(String tenantId, Long productId) {
        return repository.load(new ProductKey(tenantId, productId));
    }
}
~~~

**Cần xác minh cache provider và đường gọi thực tế.** Khi Spring dùng một Caffeine cache phù hợp, `sync=true` có thể tận dụng cơ chế load nguyên tử theo key; không có nghĩa mọi CacheManager bất kỳ đều có cùng mức bảo đảm.

Các giới hạn thường cần nhớ:

- Không kết hợp `sync=true` với `unless` trong cùng cache operation.
- Các trường hợp khai báo nhiều cache hoặc kết hợp operation có thể bị giới hạn với `sync=true`; kiểm tra semantics phiên bản Spring đang dùng.
- `sync=true` không định nghĩa circuit breaker, retry budget, timeout hoặc caching policy cho exception.
- Dùng Spring proxy mặc định, **self-invocation** trong cùng bean có thể bỏ qua interceptor.
- Đồng bộ Caffeine chỉ trong một JVM; pod khác có thể load trùng key.
- Spring Cache có thể cache một số kiểu null qua wrapper tùy cấu hình provider; không suy “null” luôn có cùng semantics như Caffeine nguyên bản.

### Lỗi bị chia sẻ thế nào?

Không xem `sync=true` là cơ chế **cache exception**. Nếu method tải thất bại, không có DTO hợp lệ được lưu; request khác có thể gọi lại method theo thời điểm và provider. Nếu cần giới hạn retry sau failure, thiết kế ở tầng nguồn/coordinator với policy rõ. **Đừng trả `null` khi DB timeout chỉ để method không ném lỗi.**

## 21. Refresh sau ghi: loader lỗi nhưng entry cũ còn

Caffeine hỗ trợ cơ chế như `refreshAfterWrite` để **đủ điều kiện làm mới** một entry sau một khoảng thời gian, khác với expiration:

~~~java
LoadingCache<ProductKey, ProductDto> products = Caffeine.newBuilder()
    .maximumSize(10_000)
    .refreshAfterWrite(Duration.ofMinutes(2))
    .expireAfterWrite(Duration.ofMinutes(10))
    .build(key -> repository.load(key));
~~~

Với cấu hình điển hình:

- Sau khoảng `refreshAfterWrite`, khi key được truy cập, Caffeine có thể bắt đầu refresh (không đồng nghĩa mỗi entry được refresh đúng phút thứ 2 nếu không ai đọc).
- Trong lúc refresh, read path có thể tiếp tục nhận **value cũ** theo semantics refresh.
- Khi refresh thành công, value được thay thế theo chính sách.
- Khi refresh thất bại, cache thường **giữ lại value cũ** và ghi nhận/log lỗi refresh, thay vì lập tức thay bằng null/lỗi nguồn.
- `expireAfterWrite` là giới hạn expiration riêng, nhưng phải kiểm tra kết hợp giữa refresh và nguồn dữ liệu theo contract ứng dụng.

**Giữ value cũ có lợi cho availability nhưng làm dấy lên vấn đề freshness.** Nếu giá trị đã vượt `hardDeadline` hoặc không đạt minimum version của session, không được trả nó như một bản fresh chỉ vì refresh thất bại và cache còn entry.

### Refresh storm

Nhiều key được warm cùng lúc có thể tới ngưỡng refresh gần nhau. Dùng refresh scheduling có kiểm soát, TTL jitter theo entry khi phù hợp, rate limit/concurrency cho source và monitoring failure. Refresh theo key không thay thế ngân sách tải tổng.

## 22. Tránh cache kết quả của transaction chưa commit

Một loader đồng bộ đúng về thread-safety vẫn có thể **sai về transaction boundary**:

~~~text
Transaction A:
    UPDATE product:42 price 159000 -> 149000 (chưa commit).
    Gọi cache.get(product:42, loader).
    Loader đọc cùng transaction A -> price 149000.
    Caffeine công bố price 149000.
    A ROLLBACK vì constraint.

Request B ở cùng JVM đọc cache -> thấy 149000 dù DB vẫn 159000.
~~~

Điều này xảy ra khi một code path nạp dữ liệu **đã được thay đổi trong transaction nhưng chưa commit**, rồi put vào cache dùng chung. Đồng bộ loader không ngăn giá trị chưa commit thoát khỏi isolation của DB.

Biện pháp:

1. Không publish kết quả đọc **trong transaction ghi chưa commit** vào cache chia sẻ giữa request.
2. Với cache-aside, invalidate/update entry sau commit thành công theo policy.
3. Nếu dùng `@Transactional` và `@CachePut`/`@CacheEvict`, phải xác minh transaction boundary và interceptor order; “sau method” không luôn là “sau commit”.
4. Với sự kiện sau commit, dùng Spring `@TransactionalEventListener(AFTER_COMMIT)` hoặc cơ chế transaction-aware cache phù hợp; outbox khi cần giao sự kiện bền vững.
5. Nếu cần state tạm trong transaction, giữ nó trong context riêng, không đưa vào Caffeine toàn JVM trước commit.

Nhờ vậy, một cache hit nhanh không phải đánh đổi tính đúng đắn của dữ liệu giao dịch.

## 23. Invalidation trong khi loader đang chạy

Một race không được giải quyết chỉ bằng synchronized loading:

~~~text
T1  Loader A bắt đầu đọc product version 8.
T2  Writer B commit DB version 9.
T3  B invalidate Caffeine/Redis product key.
T4  A hoàn thành source load phiên bản 8.
T5  A publish value 8 lên cache sau invalidation.
T6  Request C có thể HIT value 8.
~~~

Đây là **stale repopulation**. Dù một JVM chỉ có một loader cho key ở mỗi thời điểm, loader ấy có thể bắt đầu trước commit và hoàn thành sau invalidation.

~~~mermaid
sequenceDiagram
    participant A as Loader A
    participant DB as Database
    participant K as Cache JVM
    participant B as Writer B
    A->>DB: Đọc snapshot v8
    B->>DB: COMMIT v9
    B->>K: invalidate key
    DB-->>A: v8 (hoàn tất chậm)
    A->>K: publish v8
    Note over K: Cache có thể lại chứa v8
~~~

### Những biện pháp bảo vệ

| Cơ chế | Tác dụng | Giới hạn |
| --- | --- | --- |
| **Version-aware publication** | Không ghi đè một bản v9 bằng v8 | Cần version có thứ tự và atomic check/write |
| **Key generation/fencing** | Loader thuộc generation cũ không publish dưới generation mới | Cần phát generation đúng, xử lý missing event |
| **Read-your-writes barrier** | Request yêu cầu minVersion 9 từ chối v8 | Chỉ bảo vệ request có token/mốc đủ mới |
| **Nguồn đọc đủ mới** | Bỏ qua read replica chậm khi cần mốc mới | Có thể tăng tải primary hoặc thời gian đợi |
| **TTL ngắn và invalidation** | Giới hạn cửa sổ stale khi event đúng | Không loại bỏ race, không cam kết tức thời |

**Chú ý:** chỉ kiểm tra `cache.getIfPresent(key)` trước khi put là không đủ nguyên tử nếu writer khác xen vào. Với in-memory JVM có thể dùng per-key state/generation với compare-and-set; với Redis có thể dùng script/CAS/fencing phù hợp. Không thiết kế guard chỉ bằng `GET version → PUT value` mà không kiểm soát cạnh tranh.

## 24. Đồng bộ loader trong cache nhiều tầng

Một application có thể dùng:

~~~text
Thread -> Caffeine L1 -> Redis L2 -> DB primary/replica
~~~

Nếu L1 miss, loader của L1 có thể đọc Redis L2 và, nếu L2 cũng miss, đọc DB:

~~~java
ProductLookup get(ProductKey key) {
    return caffeine.get(key, ignored -> {
        ProductLookup cachedL2 = redisAdapter.find(key);
        if (cachedL2 != null && freshnessAccepts(cachedL2)) {
            return cachedL2;
        }
        ProductLookup loaded = repository.lookup(key);
        redisAdapter.putWithTtl(key, loaded);
        return loaded;
    });
}
~~~

Đây là pseudocode; các hàm adapter/freshness là giả định. Nó **gộp L2/DB load trong một JVM theo key**, nhưng app instance khác vẫn có Caffeine/loader riêng:

~~~text
App A (JVM 1): L1 MISS K -> leader A -> Redis MISS -> DB call #1
App B (JVM 2): L1 MISS K -> leader B -> Redis MISS -> DB call #2
~~~

Muốn gộp toàn cụm phải có điều phối phân tán hoặc chấp nhận một lượng load trùng đã kiểm soát. Distributed lock/lease cần owner, expiry, crash cleanup và fencing; nó không tự **trả cùng Java future** tới mọi JVM và không tự truyền exception nguồn theo một object chung.

### L2 failure không đồng nghĩa source failure

Nếu Redis không khả dụng nhưng DB còn tốt, policy có thể cho phép bypass cache và nạp nguồn một lần theo key. Nhưng nếu mọi request trên hàng chục JVM đồng loạt bỏ Redis, DB có thể quá tải. Đặt **source load budget**, timeout, circuit breaker và fallback minh bạch. Ngược lại, một Redis HIT đủ mới có thể phục vụ request dù DB tạm lỗi, trong giới hạn consistency cho phép.

## 25. CPU, GC và số thread chờ: đồng bộ có giá của nó

Single-flight không miễn phí:

- Có đồng bộ nội bộ, ánh xạ key và bookkeeping của cache.
- Leader vẫn thực hiện toàn bộ source load.
- Follower có thể bị chặn hoặc giữ callback/future đến khi leader kết thúc.
- Kết quả lớn có thể tăng retained heap Caffeine, dù tránh tạo nhiều object từ nhiều lượt load trùng.
- Khi loader lỗi nhanh và nhiều lần, mapping function có thể bị gọi lặp, gây allocation/CPU tăng.

Ví dụ 100 thread cùng nạp một DTO 2 MiB: nếu mọi thread tự deserialize/load, có thể cấp phát rất nhiều object trùng. Gộp lượt tải giúp giảm đáng kể số lần dựng DTO; tuy nhiên cache giữ **object graph lớn** lâu hơn và các request khi serialize HTTP vẫn có thể tạo buffers riêng.

### Đo đúng chỉ số

| Chỉ số | Câu hỏi cần trả lời |
| --- | --- |
| `cache_hit_total` / `cache_miss_total` | Tỷ lệ tra cứu có value hợp lệ |
| `source_load_total` / `load_duration` | Thực tế đã gọi nguồn bao nhiêu lần, mất bao lâu |
| `inflight_keys` | Có bao nhiêu key đang tải cùng lúc |
| `followers_waiting` / `join_total` | Bao nhiêu request bị gộp vào load đang chạy |
| `follower_wait_duration` | p50/p95/p99 thời gian chờ completion |
| `load_success_total` / `load_failure_total` | Tỷ lệ loader thành công/lỗi, theo class lỗi |
| `requests_affected_by_load_failure` | Một source timeout ảnh hưởng bao nhiêu request |
| `source_retry_total` / `breaker_open_total` | Có retry storm hay nguồn bị cách ly không |
| `cache_write_failure_total` | Nạp nguồn thành công nhưng populate cache thất bại |
| Allocation MiB/s, JVM heap/GC pause, CPU | Coalescing có giảm chi phí và giữ bộ nhớ hợp lý không |
| Stale result/version reject | Đồng bộ loader có vô tình phục vụ bản cũ không |

Với Caffeine, `recordStats()` giúp lấy một phần hit/miss/load/eviction. Nó không nhất thiết cho sẵn metric **follower count** theo định nghĩa nghiệp vụ; có thể cần coordinator/instrumentation bổ sung. Không tự suy số follower chỉ bằng phép lấy cache misses trừ loader successes nếu các khoảng/semantics khác nhau.

## 26. Kiểm thử concurrency: bắt race thực sự, không chỉ test tuần tự

Để test load đồng bộ thành công, dùng latch/barrier thay vì chạy 20 thread rồi hy vọng chúng trùng đúng thời điểm.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.IntStream;

@Test
void onlyOneOverlappingLoadForSameKey() throws Exception {
    var cache = Caffeine.newBuilder().<String, String>build();
    AtomicInteger loads = new AtomicInteger();
    int n = 16;
    CountDownLatch ready = new CountDownLatch(n);
    CountDownLatch start = new CountDownLatch(1);
    CountDownLatch loaderEntered = new CountDownLatch(1);
    CountDownLatch releaseLoader = new CountDownLatch(1);
    ExecutorService pool = Executors.newFixedThreadPool(n);

    try {
        var callers = IntStream.range(0, n)
            .mapToObj(i -> CompletableFuture.supplyAsync(() -> {
                ready.countDown();
                awaitUninterruptiblyForTest(start);
                return cache.get("K", key -> {
                    loads.incrementAndGet();
                    loaderEntered.countDown();
                    awaitUninterruptiblyForTest(releaseLoader);
                    return "value";
                });
            }, pool))
            .toList();

        if (!ready.await(3, TimeUnit.SECONDS)) {
            throw new AssertionError("Callers not ready");
        }
        start.countDown();
        if (!loaderEntered.await(3, TimeUnit.SECONDS)) {
            throw new AssertionError("Loader not entered");
        }
        assertEquals(1, loads.get());

        releaseLoader.countDown();
        for (var caller : callers) {
            assertEquals("value", caller.get(3, TimeUnit.SECONDS));
        }
        assertEquals(1, loads.get());
    } finally {
        releaseLoader.countDown();
        start.countDown();
        pool.shutdownNow();
    }
}

// Helper chỉ dành cho kiểm thử, không dùng để nuốt interrupt trong production.
static void awaitUninterruptiblyForTest(CountDownLatch latch) {
    boolean interrupted = false;
    for (;;) {
        try {
            latch.await();
            break;
        } catch (InterruptedException e) {
            interrupted = true;
        }
    }
    if (interrupted) Thread.currentThread().interrupt();
}
~~~

Đoạn trên là **ví dụ JUnit 5**, giả định đã import Caffeine và annotation `@Test`, có timeout để tránh treo test. Nó chứng minh **không có nhiều source loader chạy chồng cho cùng key khi leader đang bị giữ**, nhưng vẫn không tự chứng minh mọi follower đã join trước khi leader được thả. Muốn test sâu hơn, thêm hook/metric ở nơi chờ hoặc dùng cơ chế future explicit để quan sát identity.

### Test failure: không suy ngược sai semantics

Với sync `Cache.get`, **không** nên assert 16 caller đều nhận **cùng một exception từ đúng một loader** khi mapping function ném nhanh; các caller tiếp tục sau failure có thể khởi động nhiều lần tính nối tiếp. Test đúng là:

1. Exception không bị biến thành `ABSENT` hoặc value bình thường.
2. Lỗi không tạo một entry thành công bị giữ vô hạn.
3. Retry policy giới hạn số lần source call khi lỗi kéo dài.
4. Sau khi nguồn phục hồi, một lượt load mới có thể thành công.
5. Metric phản ánh đúng cả số source failures lẫn số request errors.

### Test async shared exceptional completion

Với `AsyncLoadingCache`, có thể giữ loader future do test kiểm soát:

~~~java
@Test
void concurrentAsyncReadersObserveSharedFailure() {
    AtomicInteger loads = new AtomicInteger();
    CompletableFuture<String> pending = new CompletableFuture<>();

    AsyncLoadingCache<String, String> cache = Caffeine.newBuilder()
        .buildAsync((key, executor) -> {
            loads.incrementAndGet();
            return pending;
        });

    CompletableFuture<String> a = cache.get("K");
    CompletableFuture<String> b = cache.get("K");
    assertEquals(1, loads.get());

    pending.completeExceptionally(
        new IllegalStateException("source unavailable"));

    assertThrows(CompletionException.class, a::join);
    assertThrows(CompletionException.class, b::join);
}
~~~

Các import JUnit/CompletableFuture/Caffeine cần được thêm trong file test thật. Điều kiện quan trọng là A/B đều lấy future **trước khi** `pending` hoàn tất; sau failure, entry async có thể bị loại và một request mới kích hoạt loader mới. Đừng dựa vào test này để khẳng định lỗi sẽ được “cache” qua nhiều đợt request.

## 27. Ma trận lỗi và tình huống vận hành cần test

| Tình huống | Điều cần xác minh |
| --- | --- |
| 30 request cùng key khi loader đang chạy | Ít source loads hơn cách check-then-act; không chạy trùng loader trong cùng cache instance |
| 30 request đến sau exception nhanh | Không giả định cùng một failure; có backoff/circuit breaker tránh thử dồn |
| Loader trả `null` | Mapping không được lưu như value thành công; không nhầm null với `ABSENT` |
| Loader trả `Absent` | Negative cache theo TTL riêng; bị invalidate khi nguồn tạo record |
| Loader ném timeout/503 | Truyền failure; HTTP mapping đúng; không cache thành empty |
| Cache write lỗi sau load nguồn thành công | Policy trả nguồn/failure rõ; log riêng `cache_write_failure` |
| Follower A hết deadline, B còn chờ | A không cancel shared future phục vụ B |
| Shared source task treo | Có source timeout, bounded waiters và cleanup phù hợp |
| Loader gọi lại cache cùng key | Không deadlock/recursive update; thiết kế phải tránh vòng phụ thuộc |
| Key A loader chậm, key B có thể load | Không khóa toàn bộ cache không cần thiết |
| Nhiều key khác nhau cùng miss | Global/per-source concurrency limit hoạt động |
| Request từ hai tenant có cùng ID | Không dùng chung result/lỗi dưới key thiếu tenant |
| DB transaction rollback sau khi loader publish | Không công bố value chưa commit vào cache toàn JVM |
| Loader v8 hoàn tất sau invalidation v9 | Không ghi lùi version hoặc phục vụ v8 trái contract |
| Async refresh thất bại | Xác định old value còn được trả trong giới hạn freshness cho phép |
| 20 JVM đồng thời miss một Redis key | Nhận diện coalescing chỉ local; hạn chế tổng source loads |
| Source phục hồi sau circuit breaker open | Probe/retry có kiểm soát; không giữ lỗi vô thời hạn |
| Cache JVM gần đầy heap | Eviction/GC và loader không gây OOM hoặc queue unbounded |

## 28. Chọn API nào cho tình huống nào?

| Tình huống | Lựa chọn thường hợp lý | Điều kiện kèm theo |
| --- | --- | --- |
| Key có loader đồng bộ, value nhỏ/vừa | Caffeine `Cache.get(key, function)` | Timeout nguồn, TTL/weight, lỗi runtime rõ |
| Tất cả caller dùng một nguồn tải | Caffeine `LoadingCache` | Key semantics thống nhất; phân loại not-found |
| I/O bất đồng bộ, cần future per key | Caffeine `AsyncLoadingCache` | Executor/timeout/cancel của caller tách shared future |
| Spring Cache cho method truy vấn | `@Cacheable(sync=true)` nếu provider hỗ trợ | Kiểm tra proxy, hạn chế `unless` và nhánh lỗi |
| Chỉ map concurrent không TTL/eviction | `ConcurrentHashMap.computeIfAbsent` | Không recursion, giới hạn cardinality bằng thiết kế khác |
| Phải chia sẻ chính xác một exceptional completion của một đợt | Explicit per-key future coordinator | Đăng ký nguyên tử, dọn khi finish, xử lý waiters/retry |
| Nhiều JVM/region cùng miss key | Distributed coordination hoặc load budget | Không tưởng single-flight local là toàn cụm |
| Nguồn rất dễ quá tải khi nhiều key miss | Per-source semaphore, rate limit, circuit breaker | Tránh biến loader chậm thành request/thread storm |

**Đừng chọn “async” hoặc “distributed lock” chỉ vì nghe có vẻ nâng cao.** Chọn cơ chế đơn giản nhất đáp ứng đồng thời: hạn nguồn, vòng đời lỗi, độ mới, capacity và yêu cầu độ trễ.

## 29. Bài tập tình huống

### Bài A — Atomic lookup

Ba thread cùng đọc `getIfPresent(key)` rồi tự `repository.load` và `put`. Tất cả đều thấy miss. Có bao nhiêu lượt source load có thể xảy ra? Thay đổi API nào giúp giảm tải?

**Gợi ý:** có thể có ba; dùng `cache.get(key, loader)` hoặc `LoadingCache.get(key)` để điều phối theo key, trong phạm vi cache instance.

### Bài B — Loader lỗi ngay lập tức

100 request gần như đồng thời gọi `Cache.get(key, loader)`; loader ném exception trong 1 ms. Có chắc chỉ một source load trong cả đợt không?

**Gợi ý:** không. Khi mapping thất bại không có value thành công, request tới sau failure có thể thử lại. Cần backoff/circuit breaker nếu lỗi lặp.

### Bài C — Null hay absent?

Repository trả `Optional.empty()` sau một query thành công. Service muốn cache 404 trong 10 giây. Có nên dùng `null` làm cache value? Điều gì nếu DB timeout?

**Gợi ý:** dùng sentinel `Absent` với TTL có chủ đích; `null` không tạo Caffeine mapping thông thường. Timeout phải là failure, không phải absent.

### Bài D — Hai follower và một cancellation

Async loader F đang phục vụ A và B. A hết deadline HTTP và gọi `F.cancel(true)`. Hệ quả với B có thể là gì?

**Gợi ý:** B có thể nhận cancellation/failure của future chung; dùng future wrapper riêng cho A và không hủy F khi A ngừng chờ.

### Bài E — Key phụ thuộc quyền

Hai tenant cùng có ID sản phẩm 42. Loader của tenant A trả DTO chỉ dành cho A; tenant B join vì cache key chỉ là `product:42`. Vấn đề nằm ở đâu?

**Gợi ý:** key không đầy đủ và authorization scope sai; cả result lẫn lỗi có thể bị chia sẻ sai. Key cần tenant/ngữ cảnh thực sự ảnh hưởng result, và quyền được kiểm tra theo caller.

### Bài F — Refresh thất bại

Cache có bản v8, refresh sau hai phút thất bại vì DB timeout. Caffeine giữ lại v8. Có được trả v8 vô hạn cho API yêu cầu hard freshness 5 phút không?

**Gợi ý:** không. Cần hạn cứng/expire policy, error fallback giới hạn hoặc đọc nguồn đủ mới. Availability không xóa yêu cầu freshness.

### Bài G — Invalidation và loader

Loader đọc v8 trước khi writer commit v9. Writer invalidate key; loader sau đó publish v8. `Cache.get` có giải quyết toàn bộ lỗi không?

**Gợi ý:** không; đây là stale repopulation. Cần version/generation/fencing và xử lý nguồn đọc đủ mới.

### Bài H — Nhiều key cùng miss

Ứng dụng dùng single-flight theo key, 2.000 key khác nhau cùng miss và mỗi loader cần một DB connection. Vì sao DB vẫn có thể quá tải?

**Gợi ý:** một leader cho mỗi key vẫn là 2.000 leader. Cần global source QPS/concurrency budget, bounded queue và backpressure.

### Bài I — Đo failure fan-out

Một source load bị timeout, 40 request đang join cùng future nên nhận 503. Bạn ghi bao nhiêu `source_load_failures` và bao nhiêu `affected_requests`?

**Gợi ý:** một source load failure và 40 request bị ảnh hưởng (giả sử không có fallback). Không cộng 40 lần database failure.

## 30. Checklist triển khai production

- [ ] Cache key gồm tenant, quyền, filter, locale, version và mọi tham số làm thay đổi giá trị.
- [ ] Không dùng check-then-act `getIfPresent → load → put` khi cần gộp loader.
- [ ] Chọn `Cache.get`/`LoadingCache`/`AsyncLoadingCache` đúng semantics của nguồn.
- [ ] Chỉ đồng bộ **cùng key**; không khóa tất cả key vì một loader chậm.
- [ ] Không cho loader tự gọi cache cùng key hoặc tạo chu trình lock giữa các key.
- [ ] Loader có timeout nguồn, interruption policy và error type rõ.
- [ ] Phân biệt `FOUND`/`ABSENT`/`EMPTY`/null hợp lệ với exception.
- [ ] Không cache timeout, 503 hoặc Throwable như một value thành công nghiệp vụ.
- [ ] Error path không giữ in-flight vĩnh viễn; request sau có thể phục hồi.
- [ ] Có retry budget/backoff/jitter, circuit breaker và giới hạn concurrent source loads.
- [ ] Async future dùng chung không bị cancel chỉ vì một request rời đi.
- [ ] Follower có deadline riêng; không đợi vô hạn hoặc giữ callback unbounded.
- [ ] Spring `@Cacheable(sync=true)` được xác minh theo provider, proxy và giới hạn cấu hình.
- [ ] Không publish dữ liệu chưa commit từ transaction nguồn vào cache chung.
- [ ] Có version-aware write/generation để chống loader cũ ghi lại sau invalidation.
- [ ] Cache nhiều tầng và nhiều JVM có phạm vi coalescing/TTL rõ ràng.
- [ ] `maximumSize`/`maximumWeight` và TTL đủ để không gây cache churn/OOM.
- [ ] Test success path và **failure path** bằng latch/future điều khiển được.
- [ ] Đo source load thật, follower waits, affected requests, retry, GC/CPU và stale responses.
- [ ] Không dùng raw cache key, user ID hoặc token làm metric label cardinality cao.

## Tổng kết

**Đồng bộ hóa bộ nạp và xử lý lỗi tính toán** trong cache JVM có hai mục tiêu song hành: giảm các phép tải trùng khi nhiều thread cùng miss một key và **giữ đúng ngữ nghĩa khi loader thất bại**. Caffeine `Cache.get`/`LoadingCache` giúp điều phối phép tính đồng bộ theo key; `AsyncLoadingCache` cho phép các caller đang cùng key quan sát future tải chung. Khi nguồn thành công, cache lưu value phù hợp; khi nguồn timeout hoặc ném exception, phải truyền failure, không biến nó thành `ABSENT` hay cache lỗi vô hạn. Request đến sau failure có thể tải lại, vì vậy cần **retry budget, timeout, circuit breaker và giới hạn concurrency** để không tạo bão tải.

Đồng bộ loader **không tự bảo đảm** nguồn đã commit, không chặn stale repopulation sau invalidation và không gộp loader trên nhiều JVM. Hãy kết hợp **key đúng phạm vi, version/generation, invalidation sau commit, TTL/eviction, source load budget và cancellation theo từng caller**, rồi kiểm tra bằng concurrency tests và metrics. Một cache đúng không chỉ có hit rate cao mà còn **truyền lỗi chính xác, hồi phục được sau sự cố, không nghẽn nguồn và không phục vụ bản dữ liệu sai**.
