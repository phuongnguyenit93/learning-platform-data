# Chia sẻ cache giữa các luồng trong một tiến trình

> **Chương:** Cache trong JVM  
> **Module:** DATA_CACHING  
> **Trọng tâm:** Tổ chức một cache dùng chung an toàn giữa nhiều thread của **cùng một JVM**, từ identity của cache instance, mô hình bộ nhớ Java, thao tác nạp nguyên tử, chống nạp trùng, dữ liệu bất biến, TTL/eviction đến phối hợp với Caffeine, Spring Cache và Redis.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao nhiều thread trong một JVM có thể dùng chung một cache instance nhưng các JVM, process và application instance khác nhau **không tự chia sẻ cùng vùng nhớ**.
2. Phân biệt **thread-safe cache container** với **thread-safe cached value**; mô tả yêu cầu *visibility*, *happens-before* và *safe publication* trong Java Memory Model.
3. Phát hiện race của mẫu `getIfPresent → load → put` và dùng API nạp nguyên tử như `Caffeine Cache.get(key, mappingFunction)` đúng phạm vi.
4. Thiết kế dữ liệu cache bất biến hoặc copy có kiểm soát, tránh một request sửa object làm request khác đọc sai.
5. Kiểm soát blocking loader, thread pool, async refresh, cancellation, timeout và lượng load đồng thời khi nhiều key miss.
6. Phối hợp Caffeine, Spring Cache, TTL, eviction và invalidation mà không nhầm an toàn đa luồng với nhất quán dữ liệu nguồn.
7. Viết kiểm thử xác định được thứ tự tương tranh và thiết lập metric cho hit/miss, coalescing, latency, heap, GC và source load.

## 1. Phạm vi “chia sẻ trong một tiến trình” nghĩa là gì?

Một dịch vụ Spring Boot có thể chạy trong **một JVM** nhưng phục vụ hàng trăm request cùng lúc. Các request được xử lý bởi thread HTTP worker, executor, scheduler hoặc các task bất đồng bộ. Nếu tất cả cùng giữ **tham chiếu tới một object cache**, chúng đọc và ghi cùng cấu trúc dữ liệu trong heap của JVM đó.

```mermaid
flowchart TD
    R1["HTTP thread 1"] --> C["Một Caffeine Cache instance"]
    R2["HTTP thread 2"] --> C
    R3["Worker thread 3"] --> C
    R4["Scheduled thread 4"] --> C
    C --> S["Repository / DB / Redis khi miss"]
```

Điểm cần phân biệt:

- **Cùng JVM, cùng object cache:** các thread có thể nhìn thấy các entry chung, nếu truy cập qua API an toàn.
- **Cùng JVM, nhiều cache object khác nhau:** không tự chia sẻ entry, dù tên cache giống hệt nhau.
- **Nhiều JVM/container/pod:** mỗi JVM có heap riêng; một Caffeine cache không tự đồng bộ giữa chúng.
- **Redis:** là dịch vụ ngoài tiến trình, có thể được nhiều JVM truy cập qua mạng, nhưng không biến heap Caffeine thành bộ nhớ dùng chung.
- **Cùng database:** các thread có thể cùng đọc nguồn, nhưng điều đó không có nghĩa chúng tự chia sẻ kết quả đã load.

**Câu hỏi đầu tiên khi thiết kế:** object cache được tạo **ở đâu, bao nhiêu lần và ai giữ tham chiếu**?

## 2. Cache object được chia sẻ như thế nào?

Ví dụ một singleton service nắm giữ cùng một Caffeine instance:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

public final class ProductCacheService {
    private final Cache<ProductKey, ProductSnapshot> cache =
        Caffeine.newBuilder()
            .maximumSize(10_000)
            .expireAfterWrite(Duration.ofMinutes(5))
            .recordStats()
            .build();

    public ProductSnapshot findCached(ProductKey key) {
        return cache.getIfPresent(key);
    }

    public void put(ProductKey key, ProductSnapshot value) {
        cache.put(key, value);
    }
}
```

Các kiểu `ProductKey` và `ProductSnapshot` do ứng dụng định nghĩa. Khi Spring quản lý `ProductCacheService` như singleton trong một application context và nhiều thread gọi **cùng bean**, chúng dùng chung field `cache`.

### Những cách vô tình tạo nhiều cache

```java
// Sai mục tiêu: request nào cũng tạo một cache mới.
public ProductSnapshot getProduct(ProductKey key) {
    var cache = Caffeine.newBuilder()
        .maximumSize(1_000)
        .build();

    return cache.get(key, this::loadProduct);
}
```

Ở đây mỗi lần gọi tạo một object cache mới. Thread khác không thấy entry đã nạp; sau request, cache có thể không còn tham chiếu và lợi ích tái sử dụng gần như biến mất.

Một anti-pattern khác là đặt cache trong **request-scoped bean** hoặc dùng `ThreadLocal` rồi cho rằng tất cả worker cùng thấy dữ liệu. `ThreadLocal` cấp trạng thái riêng cho mỗi thread, không phải cache chung.

### Trường hợp static field

Một `static ConcurrentHashMap` có thể được nhiều instance trong cùng classloader chia sẻ, nhưng có hạn chế:

- Vòng đời phụ thuộc classloader, dễ ảnh hưởng test/hot reload.
- Khó cấu hình TTL, eviction, metric và dependency injection.
- Có thể giữ tham chiếu ngoài dự kiến.
- Không chia sẻ giữa process hoặc classloader khác nhau.

**Khuyến nghị:** ưu tiên một cache bean rõ vòng đời và dependency, thay vì dùng `static` như một giải pháp đồng bộ mặc định.

## 3. Thread-safe container khác với dữ liệu được cache

Caffeine và `ConcurrentHashMap` hỗ trợ truy cập cấu trúc map đồng thời. Nhưng chúng không tự biến **mọi object bên trong** thành bất biến hoặc an toàn khi sửa.

Hãy tách hai câu hỏi:

1. **Cấu trúc cache có an toàn khi nhiều thread get/put/invalidate không?** Đây là trách nhiệm của container/API cache.
2. **Giá trị lấy ra có an toàn khi nhiều thread cùng đọc hoặc sửa không?** Đây là trách nhiệm thiết kế value và đồng bộ hóa của ứng dụng.

Ví dụ:

```java
final class MutableProduct {
    String name;
    java.util.List<String> tags = new java.util.ArrayList<>();
}

Cache<String, MutableProduct> cache = Caffeine.newBuilder().build();

// Hai thread cùng lấy một tham chiếu object.
MutableProduct product = cache.getIfPresent("t42:p17");
if (product != null) {
    product.tags.add("promotion"); // Không tự thread-safe!
}
```

Dù `cache.getIfPresent` an toàn, một thread đang thêm tag vào `ArrayList` trong khi thread khác duyệt list có thể gây race, đọc không nhất quán hoặc lỗi runtime. Caffeine chỉ quản lý mapping key→reference, không tự bảo vệ trường `tags`.

**Nguyên tắc trọng tâm:** chia sẻ **cache structure** an toàn và chia sẻ **cached value** an toàn là hai bài toán độc lập.

## 4. Java Memory Model: visibility và happens-before

Trong Java, các thread có cache CPU, compiler/JIT optimization và thứ tự thực thi được mô hình hóa bởi **Java Memory Model (JMM)**. Một thread sửa field thường không thể giả định thread khác ngay lập tức thấy giá trị mới nếu không có quan hệ đồng bộ phù hợp.

Các khái niệm cần nắm:

- **Visibility:** một thread có nhìn thấy lần ghi của thread khác không?
- **Atomicity:** một thao tác logic có thể bị xen kẽ hay không?
- **Ordering:** những thao tác nào được phép quan sát theo thứ tự nào?
- **Safe publication:** object được công bố cho thread khác sau khi xây dựng theo một cơ chế bảo đảm cần thiết.
- **Happens-before:** quan hệ được JMM định nghĩa để ràng buộc việc quan sát các thao tác giữa thread.

Các collection concurrent và API cache an toàn tạo ra những ranh giới đồng bộ cho **thao tác map**. Chẳng hạn, thông qua cơ chế của `ConcurrentHashMap`, những hành động xảy ra trước khi put một value có quan hệ phù hợp với việc thread khác truy xuất value đó theo hợp đồng API.

Điều đó **không** bao gồm mọi lần mutate object **sau khi** nó đã được lưu.

### Ví dụ công bố object trước khi hoàn thiện

```java
MutableProduct p = new MutableProduct();
cache.put("t42:p17", p);
p.name = "Bàn làm việc";   // Sửa sau khi công bố.
p.tags.add("office");       // Sửa sau khi công bố.
```

Thread khác có thể get object trong lúc nó chưa hoàn thiện. Dữ liệu trả về có thể thiếu field/tag, dù cấu trúc cache không bị hỏng.

Mẫu tốt hơn: xây dựng snapshot hoàn chỉnh, rồi mới đưa **reference bất biến** vào cache.

## 5. Chọn immutable snapshot để chia sẻ

Ví dụ một value immutable ở mức phù hợp:

```java
import java.math.BigDecimal;
import java.util.List;

public record ProductKey(
    String tenantId,
    String productId,
    String locale,
    String projectionVersion
) {}

public record ProductSnapshot(
    long revision,
    String name,
    BigDecimal price,
    List<String> tags
) {
    public ProductSnapshot {
        tags = List.copyOf(tags);
    }
}
```

Ở ví dụ này:

- `record` giúp field là `final` theo cấu trúc record.
- `String` và `BigDecimal` là các kiểu immutable.
- `List.copyOf(tags)` tạo một danh sách không thể mutate qua API list, giả định phần tử `String` cũng immutable.
- Tất cả dữ liệu được hoàn thiện **trước khi put** vào cache.
- Khi update, tạo **snapshot mới** với revision mới thay vì sửa object đang được dùng.

```java
ProductSnapshot current = cache.getIfPresent(key);
if (current != null) {
    // Dùng current như snapshot chỉ đọc.
    render(current.name(), current.tags());
}
```

**Cẩn thận với “bất biến nông”:** một record chứa `List<MutableItem>` vẫn có thể bị sửa qua từng item. Nếu cached value chứa byte array, map hoặc object lồng nhau mutable, cần copy/freeze sâu hơn hoặc không cho reference thoát ra ngoài.

**Không cache trực tiếp JPA entity đang được Hibernate quản lý** nếu nó có lazy collection, trạng thái mutable hoặc phụ thuộc persistence context. Dùng DTO/snapshot tách biệt khỏi transaction và session.

## 6. Key cũng cần bất biến và có equality đúng

Một cache dùng chung sẽ không hoạt động đúng nếu key bị thay đổi sau khi put:

```java
final class BadKey {
    String tenant;
    String id;

    @Override
    public int hashCode() {
        return java.util.Objects.hash(tenant, id);
    }

    @Override
    public boolean equals(Object other) {
        if (!(other instanceof BadKey k)) return false;
        return java.util.Objects.equals(tenant, k.tenant)
            && java.util.Objects.equals(id, k.id);
    }
}
```

Nếu code thay `key.id` sau khi dùng key, hash/equality của object có thể thay đổi. Entry trở nên khó tra lại hoặc trùng mapping bất thường.

Dùng key immutable như `record ProductKey(...)` và bảo đảm:

1. Mọi tham số ảnh hưởng kết quả đều tham gia identity: tenant, locale, projectionVersion, rulesVersion, permission scope nếu cần.
2. `equals/hashCode` ổn định trong thời gian key ở cache.
3. Không chứa thông tin nhạy cảm không cần thiết trong key hoặc log.
4. Không dùng một key cho hai value schema khác nhau trong rolling deployment.
5. Không đưa một object request mutable vào cache key mà không canonicalize.

**Một key sai có thể gây rò dữ liệu giữa tenant**, không phải chỉ gây miss rate cao. Thread safety không chữa được lỗi identity.

## 7. Vì sao HashMap thường không đủ?

Một `HashMap` thông thường không an toàn khi nhiều thread đồng thời đọc/ghi mà không có đồng bộ hóa thích hợp.

```java
// Không dùng như cache được nhiều thread cập nhật đồng thời.
Map<ProductKey, ProductSnapshot> shared =
    new java.util.HashMap<>();
```

Ví dụ hai thread put, get, remove xen kẽ có thể quan sát trạng thái không hợp lệ hoặc hành vi không được API bảo đảm.

Một `ConcurrentHashMap` hỗ trợ các thao tác concurrent:

```java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

ConcurrentMap<ProductKey, ProductSnapshot> shared =
    new ConcurrentHashMap<>();

shared.put(key, snapshot);
ProductSnapshot result = shared.get(key);
```

Nhưng `ConcurrentHashMap` là **concurrent map**, không tự trở thành cache production đầy đủ: không có TTL/eviction/admission/refresh như một cache policy hoàn chỉnh, không cung cấp trực tiếp toàn bộ metric và memory bounds mà bạn thường cần.

**Caffeine** là lựa chọn phù hợp khi cần một cache in-process có capacity/expiry/stats và concurrent access. Tuy vậy, các invariant nghiệp vụ như revision/source freshness vẫn thuộc trách nhiệm ứng dụng.

## 8. Race của get → load → put

Một mẫu hay thấy:

```java
ProductSnapshot value = cache.getIfPresent(key);

if (value == null) {
    value = repository.load(key);
    cache.put(key, value);
}

return value;
```

Với hai thread A và B:

```mermaid
sequenceDiagram
    participant A as Thread A
    participant B as Thread B
    participant C as Shared cache
    participant DB as DB
    A->>C: getIfPresent(K)
    C-->>A: MISS
    B->>C: getIfPresent(K)
    C-->>B: MISS
    A->>DB: load(K)
    B->>DB: load(K)
    DB-->>A: revision 10
    DB-->>B: revision 10
    A->>C: put(K, v10)
    B->>C: put(K, v10)
```

**Cả hai thao tác get và put có thể riêng lẻ thread-safe nhưng chuỗi “check then act” không nguyên tử.** Kết quả là hai lần DB load trùng cho một cold key. Với 200 request cùng key, source có thể nhận nhiều truy vấn không cần thiết.

Nếu trong thời gian đó DB còn cập nhật revision mới, hai loader có thể trả phiên bản khác nhau và người hoàn tất muộn ghi đè người hoàn tất trước.

Đây là khác biệt giữa:

- **Thread safety:** cấu trúc cache không bị hỏng.
- **Request coalescing:** chỉ thực hiện một công việc load tương ứng với cùng key và cùng trạng thái trong lúc nó đang chạy.
- **Data consistency:** không trả/ghi phiên bản sai so với hợp đồng nguồn.

Một cơ chế có thể giải quyết vấn đề thứ nhất nhưng không giải quyết hai vấn đề còn lại.

## 9. Atomic load với Caffeine Cache.get

Caffeine cung cấp API nạp giá trị cho key khi chưa có mapping:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<ProductKey, ProductSnapshot> cache =
    Caffeine.newBuilder()
        .maximumSize(20_000)
        .expireAfterWrite(Duration.ofMinutes(5))
        .recordStats()
        .build();

ProductSnapshot value = cache.get(
    key,
    k -> repository.loadSnapshot(k)
);
```

`repository` là dependency của ứng dụng. Về ý nghĩa, `Cache.get(key, mappingFunction)` hỗ trợ **load atomically khi key chưa có**, phối hợp các yêu cầu concurrent cùng key trong phạm vi cache instance theo hợp đồng Caffeine. Khi nhiều thread miss cùng K trong cùng một JVM và mapping không bị invalidate/thay đổi bất thường, chỉ một computation là điều mong đợi trong đợt cạnh tranh đó.

### Những giới hạn phải hiểu

1. **Phạm vi là một cache object trong một JVM**. Mười pod có mười Caffeine cache có thể cùng gọi DB cho K.
2. **Không giảm số key khác nhau bị miss.** Nếu 5.000 key cùng cold, vẫn có thể phát sinh 5.000 load.
3. **Loader có thể chặn thread gọi.** Một truy vấn DB 300 ms không biến thành non-blocking chỉ vì được viết trong mapping lambda.
4. **Một kết quả không tồn tại/exception** có semantics cache riêng; phải thiết kế negative cache và retry đúng.
5. **Invalidate, expire hoặc refresh** có thể khiến key được nạp lại trong thời điểm khác; không được biến “mỗi cold wave một load” thành cam kết “mỗi key chỉ load một lần mãi mãi”.
6. **Đồng bộ load không bảo đảm revision đúng sau DB commit** nếu loader đọc snapshot cũ.

**Không đặt các side effect khó đảo ngược trong mapping function** như gửi email, trừ tiền hoặc ghi nghiệp vụ chỉ vì “mapping thường chạy một lần”. Các tác vụ nạp cache phải có thể thử lại an toàn.

## 10. ConcurrentHashMap.computeIfAbsent cũng có giới hạn

Đoạn sau minh họa điểm nguyên tử ở concurrent map:

```java
ProductSnapshot snapshot = shared.computeIfAbsent(
    key,
    k -> repository.loadSnapshot(k)
);
```

Với `ConcurrentHashMap`, một số thao tác cập nhật có thể bị chặn trong lúc mapping function chạy. Mapping nên ngắn/gọn, không cố thay đổi lại cùng map theo đường reentrant và không dùng như nơi chứa công việc blocking dài nếu điều đó làm throughput khó dự đoán.

Đặc biệt:

- `computeIfAbsent` chỉ tạo mapping khi key vắng; nó không tự refresh theo TTL.
- Không tự giới hạn heap.
- Exception từ mapping cần được xử lý theo contract.
- Không cho phép null key/value ở `ConcurrentHashMap`; null từ mapping không tạo mapping như một negative cache.
- Một batch nhiều key độc lập vẫn có thể load song song và gây quá tải nguồn.

**Trong DATA_CACHING**, dùng Caffeine thường phù hợp hơn tự viết cache quanh `ConcurrentHashMap`, semaphore và cleanup thread, trừ khi có yêu cầu đặc biệt đã được kiểm chứng.

## 11. Single-flight cùng key không thay cho giới hạn tổng load

Giả sử nguồn chịu an toàn **400 concurrent load** trên toàn hệ thống. Có 8 JVM, mỗi JVM cho phép 100 DB loads cùng lúc.

Tổng tối đa theo cấu hình local:

\[
8 \times 100 = 800\ \text{loads}
\]

Số này **gấp đôi** ngân sách 400; Caffeine per-key coalescing không tự ngăn 800 key khác nhau cùng miss.

Cần xem hai giới hạn độc lập:

| Giới hạn | Phạm vi | Mục tiêu |
| --- | --- | --- |
| **Per-key single-flight** | Một key trong một cache instance | Tránh load trùng cùng key |
| **Per-JVM in-flight budget** | Tất cả key được load trên một JVM | Bảo vệ threads, connections, memory |
| **Per-tenant quota** | Những key/request của một tenant | Tránh tenant nóng chiếm hết tài nguyên |
| **Global source budget** | Tất cả JVM cùng đọc một nguồn | Không vượt năng lực DB/upstream |
| **Bounded queue** | Task chờ load/refresh | Tránh tích lũy không giới hạn |

Nếu chỉ có một JVM, local semaphore/executor có thể đủ cho bước đầu. Khi tăng số instance, cần điều chỉnh theo số replica và/hoặc dùng một cơ chế điều tiết phân tán đủ tin cậy.

Một distributed lock per key trong Redis cũng không tự giới hạn tổng số **key khác nhau** được load, và lock lease không tự làm dữ liệu được load nhất quán.

## 12. Bảo vệ blocking loader và thread pool

Khi `cache.get(key, loader)` chạy trên HTTP request thread và loader gọi JDBC 300 ms:

- Thread đó có thể bị giữ trong suốt thời gian load.
- Các caller cùng key có thể chờ kết quả.
- Nếu số miss tăng, servlet worker pool có thể hết thread.
- DB pool connection hoặc queue executor có thể trở thành nút thắt.
- Caller timeout nhưng công việc load dưới tầng có thể vẫn chạy nếu không có cơ chế hủy đúng.

**Biện pháp:**

1. Đặt timeout ở DB/query/RPC; timeout ngoài HTTP không thay thế timeout nguồn.
2. Dùng load budget có giới hạn, không khởi tạo vô hạn Future cho cold key.
3. Tính số permit theo tổng số JVM và ngưỡng nguồn an toàn.
4. Khi hết permit, chọn wait với deadline ngắn, fallback có điều kiện hoặc trả lỗi nhanh.
5. Tách thread pool xử lý HTTP khỏi pool blocking tác vụ nền nếu kiến trúc yêu cầu.
6. Theo dõi thread pool queue, active threads, DB connection pool và loader duration.
7. Không giữ một **global Java monitor lock** trong lúc gọi DB.

### Tránh synchronized toàn cục

```java
// Anti-pattern: khóa tất cả key trong lúc load nguồn.
public synchronized ProductSnapshot get(ProductKey key) {
    ProductSnapshot v = cache.getIfPresent(key);
    if (v != null) return v;

    v = repository.loadSnapshot(key);
    cache.put(key, v);
    return v;
}
```

Trong một JVM, request cho K1 có thể khiến request độc lập cho K2 phải chờ, dù hai key không liên quan. Một lock toàn cục có thể làm p99 tăng mạnh. Dùng API phối hợp theo key và hạn chế concurrency riêng biệt phù hợp hơn.

## 13. Async loading: Future cũng là dữ liệu được chia sẻ

Caffeine có API async hỗ trợ lưu kết quả dạng `CompletableFuture`. Một cache async cho phép các thread nhận cùng computation đang chạy thay vì khởi động cùng một công việc mỗi lần lookup.

Ví dụ minh họa:

```java
import com.github.benmanes.caffeine.cache.AsyncLoadingCache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

public final class AsyncProducts {
    private final AsyncLoadingCache<ProductKey, ProductSnapshot> cache;

    public AsyncProducts(
            ProductRepository repository,
            Executor boundedLoaderExecutor) {

        cache = Caffeine.newBuilder()
            .maximumSize(20_000)
            .expireAfterWrite(Duration.ofMinutes(5))
            .executor(boundedLoaderExecutor)
            .buildAsync((key, executor) ->
                CompletableFuture.supplyAsync(
                    () -> repository.loadSnapshot(key),
                    executor
                )
            );
    }

    public CompletableFuture<ProductSnapshot> get(ProductKey key) {
        return cache.get(key);
    }
}
```

Đoạn code giả định interface `ProductRepository` do ứng dụng triển khai. Cần kiểm tra phiên bản Caffeine/JDK và khả năng chịu tải của `boundedLoaderExecutor` trước khi dùng production.

### Cạm bẫy: timeout Future dùng chung

Nếu 20 request đều nhận **cùng một Future** và một request đặt timeout trực tiếp lên Future đó bằng `orTimeout`, thao tác này **thay đổi trạng thái shared Future**, có thể khiến các request khác bị timeout theo deadline của caller đầu tiên.

Thiết kế tốt là tách:

- **Shared computation:** sống trong cache, có timeout/budget riêng của loader.
- **Caller view:** một dependent Future riêng, với deadline của request đó.
- **Cancellation:** hủy chờ của một caller không tự hủy công việc chung mà caller khác còn cần.
- **Failure policy:** xác định khi Future lỗi có được cache giữ hay loại, retry thế nào.

Ví dụ minh họa ý tưởng tách Future:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;
import java.util.function.Function;

CompletableFuture<ProductSnapshot> shared = asyncCache.get(key);

// Tạo dependent stage để deadline caller không mutate shared.
CompletableFuture<ProductSnapshot> callerView =
    shared.thenApply(Function.identity());

callerView.orTimeout(150, TimeUnit.MILLISECONDS);
```

**Giới hạn:** cách này chỉ tách deadline logic của caller. Nó không bảo đảm DB query nền được hủy, không giải quyết queue quá lớn và không thay cho timeout nguồn. Các kiểu cache/executor trong ví dụ do ứng dụng cấu hình.

## 14. Executor saturation có thể gây deadlock hoặc starvation

Giả sử một pool chỉ có bốn worker. Bốn task cùng chạy và mỗi task bắt đầu một Future con **trên đúng pool đó**, rồi `join()` đợi Future con. Không còn worker rảnh để hoàn thành các task con.

```text
Worker 1: task A -> join(task A-child)
Worker 2: task B -> join(task B-child)
Worker 3: task C -> join(task C-child)
Worker 4: task D -> join(task D-child)

Task A-child..D-child: nằm trong queue, không có thread chạy
```

Tình huống này là dạng **thread pool starvation deadlock**. Một cache async không bảo đảm không xảy ra nó.

Giải pháp:

- Không block/join một task đang chờ công việc phải chạy trên cùng pool đã đầy.
- Dùng completion stages để compose non-blocking khi phù hợp.
- Tách pool blocking I/O hoặc sử dụng async driver thực sự.
- Đặt bounded queue và overload behavior.
- Truy vết thread dump, queue depth và số task chờ khi p99 tăng.

**Cảnh báo:** đặt pool rất lớn không phải cách chữa chung; hàng nghìn blocking DB tasks có thể quá tải nguồn và tạo áp lực heap.

## 15. Trả về object mutable: bug lan qua nhiều request

Một service cache object `CartSummary` rồi cho từng request thêm metadata chỉ dành cho response:

```java
// Anti-pattern.
CartSummary summary = cache.get(key, this::loadSummary);
summary.setRequestId(requestId);
summary.setDiscountForCurrentUser(discount);
return summary;
```

Nếu `summary` được chia sẻ, request A có thể nhìn thấy `requestId` hoặc `discount` của request B. Đây có thể là lỗi **tính đúng đắn và riêng tư**.

Hướng an toàn:

```java
CartSnapshot cached = cache.get(key, this::loadSnapshot);

// Chuyển thành response object riêng cho request.
CartResponse response = new CartResponse(
    cached.cartId(),
    cached.items(),
    requestId,
    discountForCurrentUser
);
return response;
```

Với `CartSnapshot` immutable và các collection bên trong cũng immutable, nhiều thread có thể đọc chung. Phần thay đổi theo user/request đặt ở response mới hoặc phải được đưa vào cache key đúng scope nếu thật sự cache nó.

**Không dùng cache object làm “bảng làm việc mutable”** của mỗi request. Nhu cầu sửa theo request phải tách khỏi snapshot cache.

## 16. Thread-safety của giá trị tính toán và lazy field

Một cached value có thể trông immutable nhưng chứa computed field được khởi tạo lười:

```java
final class CachedDocument {
    private final String text;
    private java.util.List<String> tokens; // lazy, mutable

    CachedDocument(String text) {
        this.text = text;
    }

    java.util.List<String> tokens() {
        if (tokens == null) {
            tokens = tokenize(text);
        }
        return tokens;
    }
}
```

Hai thread có thể cùng chạy `tokenize`, nhìn thấy field chưa được công bố an toàn hoặc mutate list trả về. Khắc phục bằng cách:

- Precompute immutable tokens trước khi cache.
- Dùng cơ chế lazy initialization thread-safe phù hợp (ví dụ `volatile` + synchronization/holder) nếu cần.
- Đảm bảo list/element thực sự không bị mutate sau khi công bố.
- Test nhiều thread đọc cùng cached value và kiểm tra kết quả không đổi.

Với một cache tối ưu latency, precompute có thể tăng chi phí load ban đầu nhưng giúp đường hit đơn giản, đo được và ít race hơn.

## 17. TTL và eviction cũng diễn ra đồng thời với get/put

Các thao tác trong cache không xảy ra theo một thứ tự request duy nhất. Khi một thread đọc, thread khác có thể put, invalidate hoặc một entry có thể hết hạn/bị eviction.

Một timeline:

```text
t0  Thread A: get(K) -> nhận tham chiếu value v1
t1  Thread B: invalidate(K)
t2  Thread A: vẫn đang xử lý v1
```

**Invalidate xóa mapping khỏi cache, không thu hồi tham chiếu mà thread A đã nhận.** Thread A vẫn có thể dùng snapshot cũ nếu read policy không kiểm tra thêm revision/deadline.

Tương tự:

- Entry hết TTL không buộc mọi thread đã lấy object phải ngừng dùng ngay.
- Eviction có thể xảy ra trước TTL khi đạt maximumSize/maximumWeight.
- Background cleanup của provider và thời điểm entry không còn lookup như fresh là hai điều khác nhau.
- Một thread có thể nạp lại key ngay sau invalidation trong khi thread khác vẫn giữ reference cũ.
- Nếu scheduler refresh, người đọc có thể quan sát bản đang giữ cho đến khi refresh hoàn tất theo semantics provider.

**Đừng dùng TTL như một cơ chế thread synchronization.** Nó không cung cấp transaction, snapshot consistency hay hàng rào revision của nguồn.

## 18. Race nạp dữ liệu cũ sau khi nguồn commit

Một race xuyên DB và cache:

1. Thread A gặp cache miss; bắt đầu load revision 10 từ DB.
2. Thread B thực hiện transaction commit revision 11.
3. B invalidate key K để các request sau đọc bản mới.
4. A hoàn tất load revision 10 **sau invalidation**.
5. A put revision 10 vào cache với TTL mới.
6. Thread C cache hit và nhận revision 10 dù nguồn đã có revision 11.

```mermaid
sequenceDiagram
    participant A as Thread A (loader)
    participant B as Thread B (writer)
    participant DB as Database
    participant C as Shared Caffeine
    A->>C: get(K) -> MISS
    A->>DB: load revision 10
    B->>DB: COMMIT revision 11
    B->>C: invalidate(K)
    DB-->>A: revision 10 đến muộn
    A->>C: put(K, revision 10)
    Note over C: Bản cũ được đưa trở lại với TTL mới
```

**Caffeine thread-safe không ngăn race logic này** khi đường write và loader không có cơ chế phối hợp nghiệp vụ. Không thể thay mọi thao tác bằng `synchronized` rồi kỳ vọng DB commit trở thành atomic với cache.

### Các cách bảo vệ

- Dữ liệu có **revision tăng đơn điệu** do nguồn cấp.
- Một **generation/fencing token** không bị mất chỉ vì entry được evict/invalidate.
- Điều kiện publish chỉ chấp nhận snapshot phù hợp generation hoặc revision tối thiểu.
- Đặt version trong key, reader chọn current version từ một nguồn tin cậy.
- Với yêu cầu read-your-writes, request mang minimum revision và bỏ qua cache khi entry quá cũ.
- Với quyết định cần nhất quán mạnh, đọc/kiểm tra nguồn có thẩm quyền.

Chỉ so `newRevision >= cachedRevision` **không đủ trong mọi trường hợp**: khi key bị invalidate và slot trống, loader cũ có thể put revision 10 vào vị trí trống. Cần biết một **revision floor** hoặc generation còn hiệu lực nằm ngoài mapping đã bị xóa.

## 19. Phân biệt atomic cache operation và transaction nghiệp vụ

Các thao tác có ranh giới khác nhau:

| Thao tác | Bảo đảm thường có | Không tự bảo đảm |
| --- | --- | --- |
| Caffeine `get(key, loader)` | Phối hợp load/mapping theo key trong một cache instance | Read-after-write với DB |
| `ConcurrentHashMap.computeIfAbsent` | Mapping atomic theo key theo contract map | TTL, eviction, global source limit |
| Caffeine `put(K,V)` | Thao tác cập nhật cấu trúc cache thread-safe | `V` mới hơn nguồn hiện tại |
| Caffeine `invalidate(K)` | Loại entry khỏi cache local | Hủy mọi reference đã trả cho thread |
| Java `synchronized`/Lock | Ràng buộc critical section trong một JVM | Tính nguyên tử với DB/Redis ở tiến trình khác |
| DB transaction | Tính nguyên tử theo phạm vi DB/transaction | Cùng commit với Caffeine heap |
| Redis atomic command/script | Tính nguyên tử theo phạm vi Redis command/script | Đồng bộ tức thời mọi L1 ở các JVM |
| TTL/eviction | Quản lý vòng đời entry theo cache policy | Bảo đảm nguồn không đổi sau khi cache fill |

**Một lần update DB và một lần invalidate Caffeine là hai hệ thống trạng thái khác nhau**, dù cùng process. Nếu request bị crash giữa hai bước, cache có thể còn v1. TTL là tuyến phòng vệ hữu hạn nhưng không phải cam kết read-your-writes hoặc bounded staleness trong mọi điều kiện.

## 20. Nhiều writer, event đảo thứ tự và cache revision

Giả sử một hot key có hai thao tác cập nhật:

```text
Writer A: DB COMMIT revision 20
Writer B: DB COMMIT revision 21
Event B: đến cache trước, publish rev21
Event A: đến cache sau, publish rev20
```

Nếu cache consumer dùng `put` mù, rev20 sẽ ghi đè rev21. **Thứ tự callback vào cache không tự bằng thứ tự DB commit.**

Một policy phù hợp với dữ liệu có revision:

- Chấp nhận bản có revision mới hơn hoặc bằng theo quy tắc version đã định.
- Từ chối bản thấp hơn.
- Bảo đảm compare-and-publish nguyên tử trong phạm vi cache.
- Phân biệt revision của aggregate và version của schema/value.
- Xử lý DELETE bằng tombstone/generation khi cần.
- Khi entry vắng mặt do TTL/eviction, không coi đó là bằng chứng mọi revision đều có thể put.

### Caffeine asMap().compute

Một kỹ thuật local cho một mapping còn tồn tại:

```java
cache.asMap().compute(key, (k, current) -> {
    if (current == null) {
        // Ở đây vẫn phải kiểm chứng generation/revision floor
        // nếu có nguy cơ publish từ snapshot cũ vào slot trống.
        return candidate;
    }
    return candidate.revision() >= current.revision()
        ? candidate
        : current;
});
```

Đây là **nguyên tử trong phạm vi thao tác map theo key** ở cache local, không khiến DB và JVM đồng bộ nguyên tử. `candidate` phải là immutable snapshot; không gọi DB hoặc thao tác reentrant trên cùng key bên trong mapping function.

Nếu business cần đảm bảo “không bao giờ phục vụ revision nhỏ hơn X”, read path còn phải kiểm tra `minimumRevision`; write guard nội bộ chưa đủ.

## 21. Spring Boot: cấu hình cache dùng chung bằng bean

Một cấu hình bean minh họa:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ProductLocalCacheConfig {
    @Bean
    public Cache<ProductKey, ProductSnapshot> productLocalCache() {
        return Caffeine.newBuilder()
            .maximumSize(25_000)
            .expireAfterWrite(Duration.ofSeconds(30))
            .recordStats()
            .build();
    }
}
```

Một service inject đúng bean đó:

```java
import com.github.benmanes.caffeine.cache.Cache;
import org.springframework.stereotype.Service;

@Service
public class ProductQueryService {
    private final Cache<ProductKey, ProductSnapshot> localCache;
    private final ProductRepository repository;

    public ProductQueryService(
            Cache<ProductKey, ProductSnapshot> localCache,
            ProductRepository repository) {
        this.localCache = localCache;
        this.repository = repository;
    }

    public ProductSnapshot read(ProductKey key) {
        return localCache.get(key, repository::loadSnapshot);
    }
}
```

**Giả định:** bean cache là singleton mặc định trong application context, `ProductRepository` và các kiểu domain đã được định nghĩa, phương thức load đáp ứng policy nghiệp vụ. Đây là một ví dụ tổ chức dependency, chưa có fencing/revision, security hoặc source load budget.

### Nhiều bean cùng kiểu

Nếu ứng dụng có nhiều `Cache<ProductKey, ProductSnapshot>` với qualifier hoặc cache name khác nhau, mỗi bean có vùng lưu khác. Cần định danh rõ bean nào được dùng trong luồng đọc/ghi; không chỉ so hai tên method rồi suy ra cùng instance.

Spring singleton bean không đồng nghĩa mọi **method** trên bean đều thread-safe. Mutable state còn lại trong service vẫn cần thiết kế đồng bộ hoặc tránh chia sẻ.

## 22. @Cacheable(sync = true): ý nghĩa và giới hạn

Spring Cache cho phép yêu cầu provider phối hợp nạp cùng key:

```java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class CatalogService {
    private final CatalogRepository repository;

    public CatalogService(CatalogRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "product-details",
        key = "#tenantId + ':' + #productId + ':' + #locale",
        sync = true
    )
    public ProductSnapshot read(
            String tenantId, String productId, String locale) {
        return repository.load(tenantId, productId, locale);
    }
}
```

**Phải hiểu đúng:**

- `sync=true` đề nghị đồng bộ việc nạp cùng key qua khả năng của **Cache provider thực tế**.
- Với một Caffeine cache local dùng qua Spring, có thể tận dụng cơ chế nạp atomically theo key của adapter/provider.
- Không tự tạo distributed lock giữa các JVM hay đồng bộ toàn bộ Redis instances.
- Không giảm số load khi **nhiều key khác nhau** cùng miss.
- Không tự cấp TTL jitter, global DB QPS budget, revision fencing hoặc after-commit invalidation.
- Phải kiểm chứng serializer, cache name, key format, CacheManager và hành vi khi method trả null/exception.

**Self-invocation:** trong cấu hình proxy Spring thông dụng, lời gọi `this.read(...)` từ một method khác trong cùng bean có thể đi vòng qua caching advice. Test nên gọi qua bean proxy thật thay vì gọi trực tiếp class rồi tin rằng annotation đã hoạt động.

**Scope:** một Spring application context có thể tồn tại nhiều cache manager và nhiều named caches. Đặt cùng `cacheNames` ở những context khác nhau không tự tạo một cache chung giữa các JVM.

## 23. Synchronization cục bộ không thể đồng bộ nhiều instance

Giả sử ứng dụng triển khai ba pod:

```text
Pod A / JVM A: Caffeine L1(A), threads A1...A100
Pod B / JVM B: Caffeine L1(B), threads B1...B100
Pod C / JVM C: Caffeine L1(C), threads C1...C100
                       |
                  Redis L2
                       |
                     DB
```

Trong mỗi JVM:

- Một bean Caffeine được các thread ở JVM đó chia sẻ.
- Một single-flight local có thể gộp miss cùng key trong JVM.
- Không có đường memory visibility trực tiếp sang heap JVM khác.

Giữa các JVM:

- Redis có thể đóng vai trò L2 dùng chung.
- Sự kiện invalidation/version có thể thông báo các L1.
- Một pod bị offline có thể bỏ lỡ thông báo không durable.
- Một source write có thể khiến các pod khác nhau nhìn thấy revision khác nhau.

**Vì vậy:** “cache thread-safe” không đồng nghĩa “cache phân tán nhất quán”. Nếu yêu cầu đồng bộ giữa pod, phải thiết kế một cơ chế **ngoài shared heap**.

Khi chuyển từ một JVM sang nhiều JVM, các số liệu trước đây về “mỗi key load một lần” phải được xét lại: một key cold có thể được nạp ở nhiều L1 độc lập.

## 24. Caffeine L1 kết hợp Redis L2: đường đọc của một thread

Một request có thể đi:

```text
Thread T trên JVM A
  1. Lookup Caffeine L1(A)
       HIT hợp lệ -> trả ngay
       MISS       -> đi tiếp
  2. Lookup Redis L2
       HIT hợp lệ -> có thể populate L1(A)
       MISS       -> đi tiếp
  3. Đọc DB trong global source budget
  4. Publish Redis L2 và Caffeine L1(A) có version guard
  5. Trả snapshot hợp lệ
```

**Hai kiểu contention cần phân biệt:**

1. Nhiều thread trong JVM A cùng miss L1 nhưng L2 hit: có thể cùng truy cập Redis nếu read coordinator không coalesce.
2. Nhiều JVM cùng miss L1/L2 cho một hot key: có thể đồng thời truy vấn DB; local single-flight không phối hợp toàn cluster.

### TTL qua nhiều tầng

```text
t=0  Redis L2 lưu rev10, TTL 30s
t=29 JVM A L1 miss, lấy rev10 từ Redis
     Nếu tự cấp L1 TTL 30s, rev10 sống tiếp tại L1 tới t=59
t=30 Redis L2 hết hạn rev10
```

Nếu muốn giới hạn tuổi bản sao theo Redis, cần giữ **remaining TTL/deadline** khi populate L1. Nhưng không suy ra remaining TTL của Redis bảo đảm DB không đổi; khi nguồn có cập nhật phải dùng revision/invalidation và yêu cầu freshness độc lập.

Một L1 hit nhanh có thể trả bản cũ; lúc nào chấp nhận điều đó là **hợp đồng dữ liệu**, không phải đặc tính thread safety.

## 25. TTL, refreshAfterWrite và concurrent readers

Caffeine hỗ trợ các chiến lược như:

- `expireAfterWrite(Duration)`: entry hết hiệu lực theo thời gian kể từ lần ghi/update.
- `expireAfterAccess(Duration)`: entry hết hiệu lực sau thời gian không được truy cập.
- `refreshAfterWrite(Duration)` với loading cache: entry trở nên đủ điều kiện refresh sau một tuổi nhất định; lượt truy cập phù hợp có thể kích hoạt reload.

**Không nhầm refresh-after-write với scheduled refresh toàn bộ cache.** Mốc refresh không tự chạy cron cho mọi entry không được đọc.

### Trong lúc refresh

Tùy API/provider, reader có thể nhận bản hiện có trong khi refresh đang chạy. Điều đó tốt cho latency của dữ liệu hiển thị được phép stale, nhưng không tự an toàn cho phân quyền, tồn kho quyết định giao dịch hoặc read-your-writes.

Mọi refresh cần:

1. Thời hạn nguồn và deadline của worker.
2. Giới hạn concurrency/executor queue.
3. Policy khi loader trả lỗi/null/không tìm thấy.
4. Revision/generation guard để không publish bản cũ.
5. Chính sách giữ hay bỏ stale khi quá thời hạn.
6. Theo dõi refresh lag và lần refresh thất bại.

Đọc một entry nhiều lần không nhất thiết làm data refresh. `expireAfterAccess` chỉ kéo dài idle timeout; hot key có thể sống lâu dù DB đã đổi nếu không có invalidation hoặc giới hạn tuổi khác.

## 26. Eviction, memory pressure và tính chia sẻ

Một cache JVM dùng chung giúp **tránh nhân bản trong cùng tiến trình** so với việc mỗi request có cache riêng. Nhưng số lượng object có thể lớn, đặc biệt với nhiều key/version.

Ví dụ:

- 30.000 entry.
- Ước lượng trung bình 2,5 KiB footprint mỗi entry gồm key, value graph và overhead.
- Một JVM duy trì một cache dùng chung.

\[
M_{\text{cache,rough}}\approx30.000\times2{,}5\ \text{KiB}
\approx73{,}24\ \text{MiB}
\]

Nếu chạy 12 JVM với working set tương tự, tổng các bản sao L1 có thể gần:

\[
12\times73{,}24\ \text{MiB}\approx878{,}9\ \text{MiB}
\]

Đây là ước lượng minh họa, không phải đo chính xác memory của Caffeine hoặc JVM. Footprint thật phụ thuộc JDK layout, object graph, kích thước key, GC, serializer, entry weight và các đối tượng được chia sẻ.

### maximumSize khác maximumWeight

- `maximumSize`: giới hạn số entry theo chính sách eviction.
- `maximumWeight`: giới hạn tổng weight do ứng dụng định nghĩa với một `weigher`.
- Một entry có thể lớn hơn nhiều entry khác, nên đếm entry không bảo đảm memory cap chính xác.
- Weight là **ước lượng**, không tự phản ánh byte heap thực hoặc mutable value thay đổi sau put.

Trong production, đo heap/JFR, GC pause, allocation rate, object histograms và cache eviction. Không chỉ quan sát `Runtime.freeMemory()` một thời điểm rồi suy ra cache chiếm bao nhiêu.

## 27. Vì sao chia sẻ object có thể giảm hoặc tăng chi phí?

### Lợi ích của chia sẻ

- Một hot key được nạp một lần trong phạm vi coalescing của JVM thay vì mỗi request tự truy vấn nguồn.
- Nhiều thread đọc cùng immutable object, tránh lặp deserialize/copy không cần thiết.
- Heap working set được tái sử dụng giữa request.
- Có thể giảm latency p50 và source QPS.

### Chi phí và rủi ro

- Đồng thời lớn gây contention lên cùng hot key/cache structure.
- Mutable value bị sửa có thể lan lỗi tới mọi request.
- Big object và cache entry nhiều gây allocation/GC pressure.
- Một loader chậm khiến nhiều caller chờ cùng Future hoặc critical section.
- Cache giữ reference đến dữ liệu nhiều version khiến memory tăng.
- Không có eviction dễ bị OOM ngay cả khi mỗi operation thread-safe.
- Nếu mọi request giữ object cache sau khi mapping bị evict, thời gian sống object có thể dài hơn dự kiến.

**Tối ưu không phải giữ càng nhiều càng tốt.** Caffeine admission và eviction giúp tập trung bộ nhớ cho working set có khả năng được đọc lại.

## 28. Đo hiệu quả trong một JVM

Giả sử một endpoint đạt 5.000 request/s trong một JVM (chỉ là ví dụ), 90% request hit cache và 10% phải load nguồn.

\[
Q_{\text{load}}\approx5.000\times(1-0{,}90)=500/s
\]

Nếu mỗi source load trung bình 100 ms và không có burst, số load đồng thời trung bình ước lượng theo Little's Law:

\[
L\approx \lambda W =500/s\times0{,}1s=50
\]

**Đây chỉ là giá trị trung bình dưới giả định hàng đợi ổn định.** Khi traffic đột biến, một số key không cache được, DB chậm hoặc retry, concurrency peak có thể cao hơn đáng kể.

### Hit rate không chứng minh correctness

Một cache có 99% hit nhưng chứa revision cũ có thể nhanh mà sai. Cần đo:

- Cache hit/miss và load time.
- Source QPS thật (sau single-flight).
- Trường hợp loader bị retry hoặc từ chối vì quá tải.
- Số entry bị evict/expired.
- Số request phục vụ stale và revision mismatch nếu có nguồn đối chiếu.
- JVM heap/GC và thread pool utilization.
- p50/p95/p99 API latency.

Chỉ khi cân bằng được latency, nguồn load, memory và freshness mới có thể nói cache dùng chung mang lợi ích vận hành.

## 29. Quan sát cache nhiều thread: metric cần gắn đúng phạm vi

| Metric gợi ý | Ý nghĩa | Phạm vi |
| --- | --- | --- |
| `cache_hits_total` | Lookup tìm được entry hợp lệ theo policy | JVM/cache |
| `cache_misses_total` | Lookup không có entry hợp lệ | JVM/cache |
| `cache_load_success_total` | Số load mapping hoàn tất thành công | JVM/cache |
| `cache_load_failure_total` | Số load lỗi | JVM/cache |
| `cache_load_duration_seconds` | Thời gian load nguồn/compute | JVM/cache |
| `cache_inflight_loads` | Bao nhiêu công việc nạp đang chạy | JVM và toàn cluster |
| `cache_load_waiters_total` | Bao nhiêu caller chờ chung công việc | Theo instrumentation ứng dụng |
| `cache_evictions_total` | Số entry bị loại do policy capacity | JVM/cache |
| `cache_entries_estimated` | Số lượng mapping ước lượng | JVM/cache |
| `cache_refresh_errors_total` | Lỗi làm mới chủ động hoặc theo lượt đọc | JVM/cache |
| `cache_revision_rejected_total` | Publish bản cũ bị chặn | Ứng dụng |
| `cache_stale_served_total` | Request thực sự nhận bản lỗi thời theo phép đo có thẩm quyền | Ứng dụng/nguồn |
| `jvm_heap_used_bytes` | Bộ nhớ heap đang dùng | JVM |
| `jvm_gc_pause_seconds` | GC ảnh hưởng latency | JVM |
| `loader_executor_queue_depth` | Task chờ loader hoặc refresh | Executor |
| `db_pool_active / db_query_latency` | Áp lực nguồn | DB/client |
| `api_latency_p95/p99` | Trải nghiệm end-to-end | API |

Một số chỉ số có thể lấy từ Caffeine `recordStats()` và Micrometer nếu hệ thống đã tích hợp; các chỉ số như waiters, stale-served và revision rejection cần instrument ở service. Không giả định provider nào cũng cung cấp cùng bộ metric.

**Tránh metric label theo raw cache key, productId, userId, requestId.** Cardinality lớn vừa tốn chi phí quan sát vừa có thể lộ thông tin nhạy cảm.

## 30. Kiểm thử nhiều thread: chứng minh chỉ một load cho cùng key

Một kiểm thử đồng thời cần **điều khiển các thread bắt đầu gần nhau**, không trông chờ timing ngẫu nhiên.

Ví dụ JUnit 5 có dùng Caffeine:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class SharedCacheConcurrencyTest {
    @Test
    void concurrentCallersShareOneLoadForSameKey() throws Exception {
        Cache<String, String> cache = Caffeine.newBuilder().build();
        AtomicInteger loadCount = new AtomicInteger();
        int callers = 20;

        ExecutorService pool = Executors.newFixedThreadPool(callers);
        CountDownLatch ready = new CountDownLatch(callers);
        CountDownLatch start = new CountDownLatch(1);

        try {
            List<Future<String>> results = new ArrayList<>();

            for (int i = 0; i < callers; i++) {
                results.add(pool.submit(() -> {
                    ready.countDown();
                    if (!start.await(5, TimeUnit.SECONDS)) {
                        throw new IllegalStateException("start timeout");
                    }
                    return cache.get("K", key -> {
                        loadCount.incrementAndGet();
                        return "VALUE";
                    });
                }));
            }

            if (!ready.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("workers not ready");
            }
            start.countDown();

            for (Future<String> result : results) {
                assertEquals("VALUE", result.get(5, TimeUnit.SECONDS));
            }
            assertEquals(1, loadCount.get());
        } finally {
            start.countDown();
            pool.shutdownNow();
        }
    }
}
```

### Giới hạn của test

- Nó kiểm tra một đợt concurrent miss **cùng key trong một cache object** với loader thành công.
- Nó không chứng minh chỉ một load khi key bị invalidate, expire hoặc loader lỗi và được retry.
- Nó không kiểm tra nhiều JVM; muốn chứng minh distributed coalescing phải test nhiều process/pod.
- Nó không chứng minh DB consistency vì loader trả chuỗi cố định.
- Dùng latch/barrier thay vì `Thread.sleep` để test có tính xác định cao hơn; timeout chỉ để tránh CI treo khi có lỗi.

### Vì sao không cần lock tự viết quanh cache.get?

Nếu thêm `synchronized (cache)` quanh mọi lời gọi `get`, bạn có thể vô tình biến tất cả key thành một critical section. Test nên đo cả **cùng key** lẫn **khác key** để biết mức concurrency mong muốn.

## 31. Kiểm thử mutable object và safe publication

Tạo một cached value có list mutable, cho 50 thread cùng nhận reference rồi mỗi thread thêm field khác nhau. Kết quả có thể không đúng, nhưng test race bằng timing ngẫu nhiên **không bảo đảm tái hiện lỗi**.

Cách kiểm thử thiết kế an toàn hơn:

1. Dùng snapshot immutable và assert thao tác mutate list ném `UnsupportedOperationException` khi phù hợp.
2. Verify request chỉ nhận response DTO mới, không mutate cache value.
3. Dùng latches để tạo tình huống một thread đang tạo snapshot còn thread khác cố đọc; chỉ publish sau khi hoàn chỉnh.
4. Kiểm tra nested mutable objects bằng test deep-copy/immutable data contract.
5. Với update, test revision tăng và object cũ vẫn giữ nguyên cho reader đã lấy reference.

### Kiểm thử snapshot không bị thay đổi sau put

```java
List<String> originalTags =
    new java.util.ArrayList<>(List.of("A", "B"));

ProductSnapshot snapshot = new ProductSnapshot(
    7L,
    "Sản phẩm",
    new java.math.BigDecimal("10.00"),
    originalTags
);

cache.put(key, snapshot);

// Sửa collection nguồn sau khi tạo snapshot.
originalTags.add("C");

// Snapshot cache vẫn chỉ có [A, B].
assertEquals(List.of("A", "B"), cache.getIfPresent(key).tags());
```

Đoạn này chứng minh giá trị `List.copyOf` trong mẫu record trước không bị ảnh hưởng bởi thay đổi của list đầu vào. Nó chưa chứng minh bất biến sâu nếu phần tử của list cũng mutable.

## 32. Test TTL và eviction khi nhiều thread truy cập

Với Caffeine, có thể dùng **Ticker giả** để điều khiển thời gian mà không cần ngủ. Ví dụ khung kiểm thử:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.concurrent.atomic.AtomicLong;

AtomicLong nanos = new AtomicLong();

Cache<String, String> cache = Caffeine.newBuilder()
    .expireAfterWrite(Duration.ofSeconds(10))
    .ticker(nanos::get)
    .build();

cache.put("K", "V");

// Khi tuổi < TTL, entry còn hợp lệ theo expire-after-write.
nanos.set(Duration.ofSeconds(9).toNanos());
assertEquals("V", cache.getIfPresent("K"));

// Tại ranh giới TTL, cache lookup không còn trả V như entry hợp lệ.
nanos.set(Duration.ofSeconds(10).toNanos());
org.junit.jupiter.api.Assertions.assertNull(cache.getIfPresent("K"));
```

**Các điểm cần kiểm thử thêm:**

- Thread A đã get reference trước khi TTL hết; nó vẫn giữ reference sau khi key bị expire.
- Thread B invalidate ngay lúc loader A đang chạy; loader không được publish stale trái policy.
- Eviction do capacity xảy ra trước TTL.
- expire-after-access không giống refresh từ nguồn.
- Refresh lỗi không được gia hạn stale vô hạn nếu dữ liệu có giới hạn freshness chặt.

**Không dựa vào việc cleanup vật lý xảy ra tức thì.** Tính hợp lệ của một lookup và thời điểm bộ nhớ được thu hồi là hai trạng thái khác nhau.

## 33. Test race với DB commit và invalidation

Để kiểm tra lỗi quan trọng nhất, dùng latches điều khiển trình tự:

```text
1. Thread A bắt đầu loader(K), đã đọc snapshot revision 10.
2. Test chặn A trước bước publish.
3. Thread B commit revision 11 trong fake repository/DB test.
4. B gửi invalidation/generation update.
5. Test cho A tiếp tục publish revision 10.
6. Đường đọc phải không chấp nhận bản 10 trái hợp đồng.
7. Request tiếp theo phải nhận ít nhất revision 11 hoặc fallback đúng.
```

Nên lặp lại với:

- Loader A bắt đầu trước invalidate nhưng hoàn tất sau.
- Hai writer publish revision 12 và 13 đảo thứ tự.
- Cache entry bị eviction giữa lúc kiểm tra revision và put.
- DELETE và event UPDATE cũ đến muộn.
- Negative cache `NOT_FOUND` ngay trước khi CREATE.
- Một refresh task dùng generation cũ sau khi version pointer đổi.
- Redis L2 mới nhưng một Caffeine L1 còn stale.
- Timeout xảy ra với caller chờ shared async Future.

**Mục tiêu:** kiểm tra invariant nghiệp vụ, không chỉ phương thức `cache.put` có thread-safe hay không.

## 34. Hiệu năng: contention và hot key

Một hot key được 2.000 request/s đọc có thể phần lớn là hit rất nhanh. Nhưng khi key expire/invalidate, toàn bộ burst miss có thể cùng đợi loader; người dùng quan sát một **latency spike** dù DB chỉ thực hiện một load.

Ví dụ:

- Hot key load từ DB mất 300 ms.
- 500 request cùng miss.
- Coalescing giúp DB chỉ nhận một load.
- Nhưng gần 500 caller vẫn có thể chờ tới khoảng 300 ms, nếu không có stale/refresh trước và có deadline tương ứng.

Biện pháp:

- Scheduled hoặc access-triggered refresh cho hot key với freshness policy rõ.
- Stale-while-revalidate khi nghiệp vụ cho phép.
- Request deadline và response fallback an toàn.
- Local L1 + Redis L2 giảm khả năng tất cả instance phải miss DB.
- Theo dõi `coalesced_waiters` và p99, không chỉ source load count.
- Cache admission và eviction bảo vệ working set.

**Không trả stale cho quyết định tài chính hoặc phân quyền chỉ để giảm latency.** Dữ liệu quan trọng cần được kiểm tra ở nguồn có thẩm quyền hoặc fail closed khi không xác minh được.

## 35. ThreadLocal và request context không phải cache scope

Các đối tượng sau có scope khác nhau:

| Đối tượng | Phạm vi | Phù hợp lưu shared cache? |
| --- | --- | --- |
| Local variable trong method | Một lời gọi | Không nếu cần tái sử dụng giữa request |
| `ThreadLocal` | Một thread; có thể sống qua nhiều request trong thread pool | Không phải cache chung; nguy cơ leak context |
| Request-scoped bean | Một request theo Spring scope | Không cho shared cache toàn JVM |
| Singleton bean | Một bean trong một application context | Có thể giữ một Caffeine instance |
| `static` field | Class/classloader trong JVM | Có thể chia sẻ nhưng khó quản lý vòng đời |
| Caffeine singleton cache | Một object trong heap JVM | Phù hợp shared L1 |
| Redis | Dịch vụ ngoài JVM | Phù hợp cache chia sẻ nhiều process |

Với thread pool, `ThreadLocal` còn cần cleanup để tránh request sau nhận context cũ hoặc memory leak. Đừng dùng `ThreadLocal<Map<...>>` như một cách “đồng bộ hóa không cần lock”; nó chủ ý **không chia sẻ** dữ liệu.

Một singleton bean có thể gọi từ nhiều thread, nhưng các field mutable ngoài cache (ví dụ `currentTenantId` hoặc `lastRequestId`) vẫn không được dùng như biến trạng thái riêng mỗi request.

## 36. Runbook khi cache dùng chung gây sự cố

Khi p99 tăng hoặc DB QPS đột biến:

1. **Xác minh đúng cache instance:** một singleton hay cache bị tạo lại theo request? Có bao nhiêu bean/cache name?
2. **Kiểm tra hot key và miss burst:** một key bị stampede hay nhiều key cùng expire/evict?
3. **Xem thread dump và pool:** thread nào đang chờ loader? Có global lock hay Future join không?
4. **Kiểm tra nguồn:** DB connection pool, query latency, timeout và retry amplification.
5. **Đo heap/GC:** maximumSize, object graph, allocation rate, old-gen pressure và memory leak.
6. **Phân biệt lỗi cache và dữ liệu:** cache hit nhưng stale hay cache miss hợp lệ?
7. **Kiểm tra invalidation:** sau DB commit, có event mất hoặc loader cũ put lại không?
8. **Giới hạn tải:** áp source budget, queue bound, backpressure hoặc load shedding đã được thiết kế.
9. **Không xóa toàn bộ cache vội:** `invalidateAll()` có thể tạo avalanche và làm DB quá tải.
10. **Phục hồi dần:** warm-up hot key, theo dõi source QPS/p99, giảm concurrency nếu nguồn chưa khỏe.
11. **Ghi nguyên nhân gốc:** scope sai, mutable value, thiếu revision, TTL đồng loạt hay over-capacity.
12. **Bổ sung test tái hiện:** race trước/sau invalidate, shared Future timeout hoặc nhiều thread cùng key.

Không tăng heap hoặc số thread mù quáng: cách đó có thể che triệu chứng nhưng làm GC dài hơn hoặc đẩy thêm tải vào DB.

## 37. Bài thực hành: cache sản phẩm trong một JVM

Một dịch vụ Spring Boot có:

- 16 HTTP worker threads cùng gọi `ProductQueryService` singleton.
- Một cache Caffeine cho sản phẩm, `maximumSize = 20.000`, TTL 60 giây.
- Redis L2 dùng chung với những pod khác, TTL 120 giây.
- Database là nguồn có thẩm quyền; source load 200 ms.
- Mỗi request cần key `(tenantId, productId, locale, projectionVersion)`.
- Trong giờ cao điểm, 500 request cùng hỏi một hot key ngay sau khi L1 bị evict.
- Một sự kiện DB có thể update revision trong lúc L1/L2 đang nạp.
- Application scale từ một pod lên tám pod.

### Câu hỏi

1. Nếu cache được tạo bằng `new Caffeine...build()` trong mỗi request, điều gì xảy ra với hit rate và memory?
2. Trong một pod, dùng một singleton Caffeine cache có giúp 16 thread cùng thấy một snapshot đã put không? Điều kiện đối với cached value là gì?
3. Vì sao `HashMap` thông thường và mẫu `get → DB load → put` không phù hợp khi nhiều thread miss?
4. `Cache.get(key, loader)` có thể giảm 500 source calls cho cùng key tới mức nào theo mô hình một đợt cold miss trong một JVM?
5. Khi scale lên tám pod, một cache Caffeine có tự gom tất cả cold loads cho cùng key trên tám JVM không?
6. Nếu cache trả object có `ArrayList` mutable và request A sửa list đó, request B có thể bị gì?
7. Nếu DB commit revision 32 và invalidate, nhưng loader rev31 hoàn tất muộn, cơ chế nào cần có?
8. Nếu Redis TTL còn 1 giây nhưng Caffeine L1 cấp mới 60 giây cho value cũ, rủi ro nào xuất hiện?
9. Với 8 pod và mỗi pod được phép 100 source loads đồng thời, tổng cực đại là bao nhiêu? Nếu DB budget là 300, phải thay đổi gì?
10. Chọn metric và test cụ thể để chứng minh thiết kế vừa thread-safe vừa đạt SLO freshness.

### Gợi ý đối chiếu

**1. Cache per request:** gần như không có tái sử dụng giữa request, nhiều allocation object cache và chi phí load nguồn cao; scope sai dù từng cache object có API thread-safe.

**2. Shared singleton:** có. Các thread giữ cùng reference tới cache object và dùng các API an toàn. Cached value nên là immutable snapshot hoặc có đồng bộ hóa đúng; publish đầy đủ trước khi put.

**3. HashMap và check-then-act:** `HashMap` không hỗ trợ concurrent modification an toàn; `getIfPresent→load→put` có race, nhiều thread cùng miss có thể nạp trùng và ghi chồng.

**4. Per-key coalescing:** trong điều kiện đơn giản, nhiều caller cùng miss một key có thể dùng một computation. Không bảo đảm “chỉ một load vĩnh viễn” nếu key bị invalidate/expire, loader lỗi hoặc có race với source update.

**5. Nhiều pod:** không. Mỗi JVM có heap riêng; cần Redis L2 hoặc cơ chế phân tán phù hợp và global source budget.

**6. Mutable value:** thread A sửa list shared, thread B có thể thấy dữ liệu của A, trạng thái không nhất quán hoặc lỗi concurrent traversal. Sử dụng immutable DTO, defensive copy và response riêng.

**7. Revision race:** revision/generation fencing tại đường publish, outbox/invalidation để truyền source update, minimum accepted revision khi read-your-writes. So revision của entry hiện tại chưa đủ khi slot trống.

**8. TTL nhiều tầng:** L1 có thể kéo dài tuổi value tới 60 giây mới từ lúc refill dù L2 chỉ còn 1 giây; không suy ra source staleness bound từ TTL mỗi tầng. Truyền remaining TTL/deadline nếu cần và bổ sung invalidation/version.

**9. Tổng load:** `8 × 100 = 800` loads, vượt budget DB 300. Giảm per-pod cap có headroom hoặc dùng global coordination/rate limit; không đặt 37,5 rồi làm tròn tùy tiện mà bỏ qua burst/DB workload khác.

**10. Đo/test:** Caffeine hit/miss/load time, duplicate waiters, source QPS, cache revision rejected, stale-served, p95/p99 API, heap/GC và executor queue. Test với latches 16 thread cùng key, 5.000 key khác nhau, loader muộn sau invalidate, mutable value và nhiều pod.

## 38. Bài tập thiết kế nâng cao

Viết một `ProductReadCoordinator` gồm:

1. Singleton Caffeine L1, Redis L2 và repository.
2. Key immutable có tenant, ID, locale và projectionVersion.
3. Cached value immutable có revision.
4. Kết quả tra cứu phân biệt `VALID_HIT`, `MISS`, `NEGATIVE_HIT`, `STALE` và `ERROR`.
5. Single-flight theo key trong một JVM, cùng global source budget.
6. Populate từ L2 vào L1 chỉ khi TTL/admission hợp lệ.
7. Không publish bản thấp hơn revision tối thiểu sau DB commit.
8. Bảo vệ object trả cho caller khỏi mutation.
9. Metric cho từng nhánh L1/L2/source.
10. Test xác định được các race trước/sau invalidation.

### Các quyết định cần giải thích

- Khi Redis timeout, vì sao không coi đó là cache miss và cho mọi request trực tiếp tới DB?
- Khi một người dùng vừa update revision 40, làm sao GET sau đó không nhận revision 39 từ L1?
- Nếu một Future dùng chung được hai request với deadline khác nhau, bạn tách timeout/cancellation thế nào?
- Nếu chỉ có một key được đọc thường xuyên, nên cân nhắc refresh hay chỉ chờ TTL hết?
- Nếu hot key payload là mutable graph, bạn có giữ reference hay chuyển thành immutable snapshot?

Một bài thiết kế đạt yêu cầu phải giải thích **phạm vi từng bảo đảm**: thread-safe trong một JVM, coalescing theo key, giới hạn nguồn toàn cluster và nhất quán đối với DB commit là các mục tiêu riêng.

## 39. Checklist triển khai cache chia sẻ giữa các luồng

- [ ] Cache có vòng đời rõ, một instance được nhiều thread trong cùng JVM cùng sử dụng.
- [ ] Không tạo cache mới theo request hoặc nhầm `ThreadLocal` với cache dùng chung.
- [ ] Key immutable, có equality/hashCode ổn định và đầy đủ tenant/version/locale.
- [ ] Value immutable hoặc được đồng bộ hóa chặt; không để caller mutate shared object.
- [ ] Không cache entity ORM managed/lazy mutable như một snapshot an toàn.
- [ ] Dùng Caffeine/concurrent API thay cho `HashMap` ghi song song không bảo vệ.
- [ ] Không dùng chuỗi `get→load→put` như một bước atomic khi concurrent miss.
- [ ] Có per-key single-flight theo khả năng provider, và đo số loader thật.
- [ ] Có global/per-JVM/per-tenant source budget cho các key khác nhau.
- [ ] Blocking loader có timeout, bounded executor/queue và overload policy.
- [ ] Async Future có lifetime riêng với deadline/hủy của từng caller.
- [ ] Không block thread pool trên task con chạy cùng pool đã bão hòa.
- [ ] TTL/eviction và refresh được kiểm chứng đúng semantics, không coi là thread lock.
- [ ] Source update/invalidation/refresh/loader có revision hoặc generation fencing nếu cần.
- [ ] Không suy từ cache hit còn TTL ra dữ liệu mới nhất sau DB commit.
- [ ] Caffeine L1 của nhiều JVM được phân biệt với Redis L2 dùng chung.
- [ ] Khi populate L1 từ L2, xử lý remaining TTL, schema và revision hợp lệ.
- [ ] Spring CacheManager, `@Cacheable(sync=true)`, proxy và self-invocation đã được test.
- [ ] Có memory budget, maximumSize/maximumWeight phù hợp và GC monitoring.
- [ ] Có metric hit/miss, load wait, source QPS, stale-served, heap/GC và p95/p99.
- [ ] Test đồng thời dùng latch/fake ticker, không trông chờ race ngẫu nhiên.
- [ ] Có runbook cho eviction storm, cache stampede, Redis outage và lỗi stale publish.

## Kết luận

**Nhiều luồng trong cùng một JVM có thể chia sẻ an toàn một cache instance, nhưng chỉ khi cấu trúc cache và cách sử dụng cached value được thiết kế đúng.** Caffeine giúp giải quyết đồng thời trên cấu trúc dữ liệu và phối hợp nạp cùng key trong phạm vi một tiến trình; nó không làm object mutable trở nên bất biến, không tự giới hạn tổng tải của nhiều key và không biến các JVM thành một vùng nhớ chung.

Một kiến trúc DATA_CACHING vững cần **cache singleton có vòng đời rõ, key/value immutable, atomic per-key loading, bounded source work, TTL/eviction có ngân sách, revision/invalidation chống ghi dữ liệu cũ trở lại và phép đo vận hành end-to-end**. Khi kết hợp đúng với Spring Cache và Redis, cache trong JVM có thể giảm độ trễ và tải nguồn đáng kể mà vẫn bảo vệ tính đúng đắn, độ mới và dung lượng.
