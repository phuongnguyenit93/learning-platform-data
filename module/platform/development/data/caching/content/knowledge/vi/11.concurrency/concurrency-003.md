# Khóa theo khóa dữ liệu và khóa toàn bộ cache

## Mục tiêu học tập

Trong chương **Đồng thời** của module **DATA_CACHING**, bài này trình bày hai mức đồng bộ khi nhiều request truy cập cache: **khóa theo khóa dữ liệu** (*per-key locking*) và **khóa toàn bộ cache** (*global cache locking*). Sau bài học, bạn có thể:

- Giải thích nguyên nhân nhiều request cùng cache miss, cùng nạp dữ liệu từ nguồn và tạo **cache stampede**.
- Phân biệt khóa theo từng cache key, khóa theo nhóm/stripe, khóa chung cả cache và khóa phân tán.
- Thiết kế đường đọc **double-check sau khi nhận khóa** để giảm truy vấn nguồn trùng lặp, đồng thời hiểu giới hạn của chiến lược này.
- Phân tích chi phí chờ khóa, tranh chấp, deadlock, starvation, timeout và nguy cơ tạo quá nhiều đối tượng khóa.
- Sử dụng khả năng đồng bộ của **Caffeine**, Spring Cache `@Cacheable(sync = true)` và thao tác khóa có thời hạn trong **Redis** một cách đúng phạm vi.
- Nhận diện trường hợp khóa **không đủ** để bảo vệ tính đúng đắn khi invalidation, cập nhật đồng thời hoặc nhiều instance ghi cache.
- Đo hiệu quả bằng cache hit/miss, số lần nạp nguồn trùng, thời gian chờ khóa, p95/p99, tải nguồn và dung lượng.

## 1. Vấn đề đồng thời khi cache miss

Giả sử một API trả thông tin sản phẩm `SKU-123`. Key chưa có trong cache và có 500 request cùng đến trong 20 mili giây. Nếu code cache-aside chỉ làm:

```text
value = cache.get(key)
if value == null:
    value = database.load(key)
    cache.put(key, value)
return value
```

thì nhiều luồng có thể cùng thấy **MISS** trước khi request đầu tiên kịp ghi lại giá trị.

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant C as Request C
    participant Cache
    participant DB as Database
    A->>Cache: GET SKU-123
    B->>Cache: GET SKU-123
    C->>Cache: GET SKU-123
    Cache-->>A: MISS
    Cache-->>B: MISS
    Cache-->>C: MISS
    A->>DB: load SKU-123
    B->>DB: load SKU-123
    C->>DB: load SKU-123
    DB-->>A: Product
    DB-->>B: Product
    DB-->>C: Product
    A->>Cache: PUT Product
    B->>Cache: PUT Product
    C->>Cache: PUT Product
```

Điều này gây **nạp nguồn trùng lặp** (*duplicate load*) và có thể tạo **cache stampede**: CPU, connection pool, database và network cùng bị ép xử lý nhiều lần cùng một yêu cầu. Khi nguồn chậm đi, thời gian giữ các request đang chờ càng tăng, dẫn đến một vòng phản hồi xấu.

Một kỹ thuật là cho **một request chịu trách nhiệm nạp giá trị** và các request còn lại cùng key chờ/tái sử dụng kết quả. Đây thường được gọi là **single-flight** hoặc **request coalescing**.

**Khóa không phải mục tiêu tự thân.** Mục tiêu là giảm tải nạp trùng, duy trì tính đúng đắn và không khiến những key độc lập bị xếp hàng vô ích.

## 2. Bốn khái niệm cần phân biệt

| Khái niệm | Điều kiểm soát | Không tự bảo đảm |
| --- | --- | --- |
| **Lock / mutex** | Ai được vào một critical section tại một thời điểm | Value được nạp là mới nhất từ nguồn |
| **Single-flight** | Nhiều request cùng key chia sẻ một tác vụ nạp đang chạy | Bản ghi không bị cập nhật trong lúc nạp |
| **Cache entry atomicity** | Một value được đọc/ghi nguyên vẹn theo bảo đảm của provider | Nhiều cache key cùng snapshot |
| **Invalidation/fencing** | Entry cũ hoặc tác vụ cũ không còn được phép công bố kết quả | Mọi nguồn dữ liệu đều có transaction chung |

Ví dụ: một `ConcurrentHashMap` cho phép các thao tác trên map thread-safe, nhưng chuỗi lệnh **GET → kiểm tra null → gọi DB → PUT** vẫn có thể chạy đồng thời ở nhiều thread. Tính thread-safe của **từng phương thức** khác với tính nguyên tử của **toàn bộ quy trình**.

Ngoài ra, cần xác định **đang khóa thao tác gì**:

- Nạp cache khi miss.
- Làm mới cache sau soft TTL.
- Ghi cache sau khi thay đổi nguồn.
- Invalidation và tải lại.
- Cập nhật một nhóm key cần nhất quán.

Một khóa tốt cho *load coalescing* chưa chắc bảo đảm được *write ordering* hoặc *data consistency*.

## 3. Khóa theo khóa dữ liệu (*per-key locking*)

Per-key locking cho phép **một tác vụ nạp tại cùng một key** ở thời điểm nhất định, còn các key khác vẫn xử lý song song.

Ví dụ cache trống:

```text
Request A1, A2, A3 -> lock(key=A) -> một lượt nạp A
Request B1, B2     -> lock(key=B) -> một lượt nạp B
Request C1         -> lock(key=C) -> một lượt nạp C

A, B, C có thể được nạp đồng thời.
```

### 3.1. Luồng double-check

Một luồng đọc theo per-key lock thường hoạt động:

```mermaid
flowchart TD
    A[GET từ cache] --> B{HIT hợp lệ?}
    B -->|Có| C[Trả value]
    B -->|Không| D[Nhận lock của key]
    D --> E[GET lại cache]
    E --> F{Đã có value hợp lệ?}
    F -->|Có| G[Giải phóng lock]
    G --> C
    F -->|Không| H[Đọc nguồn]
    H --> I{Nguồn đọc thành công?}
    I -->|Không| J[Giải phóng lock, báo lỗi/fallback]
    I -->|Có| K[Ghi cache theo chính sách version/TTL]
    K --> L[Giải phóng lock]
    L --> M[Trả kết quả]
```

**Kiểm tra lại cache sau khi nhận khóa là bắt buộc** trong mô hình này. Khi request B đang chờ A nạp cùng key, B không thể chỉ tin kết quả MISS của lần kiểm tra trước khi chờ; A có thể đã ghi value trong lúc đó.

Nên gọi đây là *double-check cache lookup*, không nhầm với các biến thể *double-checked locking* dùng khởi tạo singleton trong Java Memory Model.

### 3.2. Định danh khóa phải khớp đơn vị dữ liệu

Nếu kết quả phụ thuộc tenant, locale, phiên bản hoặc quyền:

```text
catalog:prod:product-detail:v3:tenant-42:SKU-123:vi
catalog:prod:product-detail:v3:tenant-99:SKU-123:vi
```

thì key dùng cho lock phải **phân biệt cùng các chiều làm kết quả cache khác nhau**. Một khóa chỉ dựa vào `SKU-123` có thể vô tình bắt hai tenant chờ nhau.

Ngược lại, nếu hai request dùng **hai lock key khác nhau** nhưng cùng ghi vào **một cache key**, bạn không còn bảo đảm một tác vụ nạp tại một entry. Nên chuẩn hóa cache key/lock key từ **cùng một hàm tạo định danh logic**.

Với Redis, không chèn token truy cập, email hoặc dữ liệu nhạy cảm trực tiếp vào tên lock. Quy tắc key cũng cần tránh va chạm phân cách và key quá dài.

### 3.3. Ưu điểm

- Giảm request trùng tới database cho **cùng key nóng**.
- Các key độc lập vẫn có thể được nạp song song, tận dụng worker/connection pool.
- Thời gian chờ chủ yếu tập trung vào key bị tranh chấp.
- Phù hợp cache có nhiều key nhưng chỉ một số key bị stampede.

### 3.4. Chi phí và giới hạn

- Cần duy trì lock registry, future đang chạy hoặc khả năng đồng bộ có sẵn của provider.
- Một hot key vẫn có thể có **hàng trăm request chờ**; single-flight không tự giới hạn lượng request đang chờ hoặc dung lượng hàng đợi.
- Nếu request leader nạp dữ liệu quá lâu, mọi waiter cùng key có thể chậm theo.
- Nạp lỗi, timeout và hủy request phải được xử lý để không giữ lock mãi.
- Nếu có nhiều JVM/pod, khóa trong một JVM **không chặn** request nạp cùng key tại các JVM khác.

**Độ hạt nhỏ hơn không có nghĩa vô hạn khả năng song song**. Database vẫn có giới hạn connection pool, CPU, QPS và I/O; cần các bộ giới hạn truy cập nguồn độc lập.

## 4. Khóa toàn bộ cache (*global locking*)

Global locking dùng **một mutex chung** cho tất cả các cache key thuộc phạm vi đã chọn:

```text
Request A -> global lock -> nạp A
Request B -> chờ global lock dù B khác A
Request C -> chờ global lock dù C khác A
```

Các yêu cầu độc lập bị tuần tự hóa nếu chúng đều phải vào critical section. Cách này có thể dễ lập trình nhưng thường quá rộng nếu chỉ muốn ngăn nạp trùng cùng key.

### 4.1. Vì sao có thể làm độ trễ tăng mạnh?

Giả sử có 30 key khác nhau cùng cache miss, mỗi lần nạp nguồn mất 40 ms, không xét overhead:

- **Global lock bao quanh toàn bộ lượt nạp:** 30 tác vụ nạp cần chạy lần lượt; request cuối có thể chờ khoảng `30 × 40 = 1.200 ms`.
- **Per-key lock:** về mặt logic, 30 key có thể được nạp song song. Nếu nguồn đáp ứng đủ năng lực, thời gian của các request có thể gần với độ trễ của một lần nạp, không phải tổng 30 lần.

Đây là **mô hình minh họa**, không phải kết quả benchmark: giới hạn connection pool hoặc database có thể khiến các tác vụ per-key vẫn phải chờ. Quan trọng là global lock tạo điểm tuần tự hóa **ngay cả khi nguồn đủ sức xử lý song song**.

### 4.2. Khi global lock có thể hợp lý

- Cập nhật một cấu trúc cache rất nhỏ mà **toàn bộ cấu trúc là một invariant** và thao tác diễn ra cực nhanh.
- Thay một snapshot cấu hình bất biến cho cả cache object bằng **một thao tác ngắn**, thay vì khóa qua lúc gọi database.
- Một thao tác bảo trì ít xảy ra, có phạm vi bảo vệ rõ và không thể để request khác quan sát trạng thái chuyển tiếp.

**Không nên giữ global lock trong khi gọi network/database lâu** chỉ để xử lý một key đang miss. Nếu bắt buộc cần đồng bộ rộng, hãy giảm thời gian trong critical section, phân tách read path và định nghĩa timeout, vận hành và khả năng mở rộng.

### 4.3. Global lock chưa chắc khóa toàn hệ thống

Một `synchronized(globalMutex)` trong Java chỉ khóa **những thread dùng đúng mutex đó trong cùng JVM**. Nếu có bốn pod, mỗi pod có global lock riêng; hệ thống vẫn có thể có bốn request nạp cùng key tại một lúc.

Muốn đồng bộ giữa pod cần một giải pháp phân tán, nhưng **khóa phân tán toàn cache** sẽ tạo nút cổ chai lớn hơn và thêm network/failure mode. Không mặc định đó là phiên bản “an toàn hơn” của global mutex.

## 5. So sánh hai lựa chọn

| Tiêu chí | Per-key lock | Global cache lock |
| --- | --- | --- |
| Phạm vi loại trừ | Một cache key logic | Toàn cache object/phạm vi cấu hình |
| Nạp A và B độc lập | Có thể song song | Tuần tự nếu cùng đi qua lock |
| Chống trùng nạp A | Có, trong đúng phạm vi khóa | Có, trong đúng phạm vi khóa |
| Nguy cơ bottleneck | Theo hot key | Tất cả key cùng tranh chấp |
| Quản lý lock | Có thể nhiều lock/future | Thường chỉ một lock |
| Overhead metadata | Cao hơn nếu registry cho từng key | Thấp |
| Tác động khi leader nạp chậm | Những waiter của key đó | Tất cả request cần lock |
| Độ phức tạp đa instance | Cần điều phối nếu muốn cross-node | Global lock cục bộ vẫn chỉ bảo vệ từng node |
| Phù hợp nhất | Nạp/cache miss, làm mới key nóng | Critical section ngắn trên cấu trúc chung |
| Không giải quyết một mình | Nguồn đổi trong lúc nạp, stale refill | Tương tự, thêm nguy cơ nghẽn |

Không có sự lựa chọn nào **đương nhiên bảo đảm cache đúng và mới**. Lock kiểm soát truy cập đồng thời vào một vùng code; tính đúng đắn cần hợp đồng version, invalidation và nguồn có thẩm quyền.

## 6. Mã Java minh họa global lock

Ví dụ đơn giản:

```java
import com.github.benmanes.caffeine.cache.Cache;

public final class GlobalLockLookup {
    private final Object globalMutex = new Object();
    private final Cache<String, Product> cache;
    private final ProductRepository repository;

    public GlobalLockLookup(
            Cache<String, Product> cache,
            ProductRepository repository) {
        this.cache = cache;
        this.repository = repository;
    }

    public Product find(String key) {
        Product cached = cache.getIfPresent(key);
        if (cached != null) {
            return cached;
        }

        synchronized (globalMutex) {
            // Double-check: một request khác có thể vừa nạp value.
            cached = cache.getIfPresent(key);
            if (cached != null) {
                return cached;
            }

            Product loaded = repository.load(key);
            if (loaded != null) {
                cache.put(key, loaded);
            }
            return loaded;
        }
    }
}
```

Trong ví dụ:

- Chỉ những request **cache miss** mới bước vào global mutex.
- Lượt đọc đã hit không cần chờ lock này.
- Miss của các key khác nhau vẫn **phải xếp hàng** khi một request đang gọi `repository.load`.
- `null` không được cache như một kết quả âm trong Caffeine. Nếu key thường không tồn tại, cần một marker/kiểu `NOT_FOUND` riêng để tránh nạp lặp trong những thời điểm khác nhau.

`Product` và `ProductRepository` là lớp giả định của ứng dụng. Code chỉ minh họa cơ chế, chưa xử lý timeout, invalidation race, cancellation hoặc phân tán.

## 7. Per-key single-flight với Caffeine

Nếu sử dụng Caffeine, **đừng vội tự tạo một map lock riêng**. API đồng bộ `Cache.get(key, mappingFunction)` có thể thực hiện tính toán cho một key theo cách nguyên tử trong cache object đó, tránh nhiều luồng cùng chạy mapping function cho **cùng key** tại một thời điểm.

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<String, Product> productCache = Caffeine.newBuilder()
        .maximumSize(10_000)
        .expireAfterWrite(Duration.ofMinutes(5))
        .recordStats()
        .build();

Product product = productCache.get(
        "catalog:prod:product:v1:tenant-42:sku-SKU-123",
        key -> repository.loadByCacheKey(key));
```

**Ngữ nghĩa đáng nhớ:**

- Các request trong cùng JVM sử dụng **cùng cache object và cùng key** có thể chia sẻ một phép nạp khi cache miss.
- Các key khác nhau có cơ hội xử lý đồng thời; không phải global lock do ứng dụng tự đặt.
- Nếu mapping function trả `null`, Caffeine **không lưu entry đó**; request tiếp theo vẫn có thể miss. Negative caching phải dùng kết quả không null nếu cần.
- Nếu loader ném exception, cache không ghi value lỗi như một bản ghi sản phẩm; ứng dụng cần timeout, fallback và phân loại lỗi phù hợp.
- Không thực hiện cập nhật đệ quy vào **cùng cache** trong mapping function nếu có nguy cơ phá hợp đồng computation/khóa nội bộ.
- Đây là đồng bộ **trong cache object**, không bảo đảm chỉ có một request nạp trên toàn bộ nhiều JVM/pod.

**Cẩn trọng với tải lại khi nguồn chậm:** giữ computation đang chạy cho một key có thể khiến những request cùng key bị chờ. Cấu hình timeout, giới hạn request đang chờ, circuit breaker và khả năng quan sát là trách nhiệm của ứng dụng và client nguồn.

### 7.1. Khi cần kiểm soát single-flight ngoài cache

Đôi khi đường nạp gồm nhiều bước không thể gói gọn vào `Cache.get` hoặc dùng một API bất đồng bộ. Có thể duy trì registry `inFlight` theo key để các request chờ cùng một `CompletableFuture`.

Ví dụ đồng bộ minh họa:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ConcurrentHashMap;

public final class SingleFlightLookup {
    private final Cache<String, Product> cache;
    private final ProductRepository repository;
    private final ConcurrentHashMap<
            String, CompletableFuture<Product>> inFlight =
                    new ConcurrentHashMap<>();

    public Product find(String key) {
        Product cached = cache.getIfPresent(key);
        if (cached != null) {
            return cached;
        }

        var mine = new CompletableFuture<Product>();
        var existing = inFlight.putIfAbsent(key, mine);

        if (existing != null) {
            // Production: cần deadline/timeout cho waiter.
            return existing.join();
        }

        try {
            // Double-check sau khi trở thành leader.
            cached = cache.getIfPresent(key);
            if (cached != null) {
                mine.complete(cached);
                return cached;
            }

            Product loaded = repository.load(key);
            if (loaded != null) {
                cache.put(key, loaded);
            }
            mine.complete(loaded);
            return loaded;
        } catch (RuntimeException | Error failure) {
            mine.completeExceptionally(failure);
            throw failure;
        } finally {
            // Chỉ xóa mapping do chính leader này tạo.
            inFlight.remove(key, mine);
        }
    }
}
```

Cách này gộp request đang chờ theo key **trong một JVM**, kể cả khi `null` được trả từ nguồn, nhưng **không cache `null` sau khi future kết thúc**. Vì vậy các đợt request sau vẫn có thể cùng nạp lại key không tồn tại; muốn negative caching phải lưu marker với TTL.

**Giới hạn quan trọng:** code trên không xử lý invalidation xảy ra giữa `repository.load` và `cache.put`; request đang nạp có thể ghi **phiên bản cũ** sau sự kiện cập nhật. Nó cũng chưa áp deadline, cancellation, quota bộ nhớ của `inFlight` hay failover. Không đưa trực tiếp vào production mà chưa thêm các ràng buộc đó.

Ngoài ra, `join()` có thể chặn waiter lâu và ném `CompletionException` nếu leader thất bại; ứng dụng phải ánh xạ lỗi phù hợp và tránh block event-loop hoặc pool xử lý I/O bất đồng bộ.

## 8. Khóa theo nhóm (*striped locking*) và vấn đề lock registry

Một triển khai per-key thủ công thường có ý tưởng:

```text
Map<CacheKey, Lock> locks
```

Nhưng nếu tạo một lock cho mỗi key và **không bao giờ xóa**, hệ thống có thể giữ hàng triệu lock object ngay cả khi cache entry đã hết hạn. Cần có chính sách quản lý vòng đời.

**Nguy cơ khi xóa lock quá sớm:**

```text
T1 Thread A đang giữ lock L1 cho key K
T2 Registry xóa mapping K -> L1
T3 Thread B tạo lock mới L2 cho cùng key K
T4 A và B cùng vào critical section của K
```

Đây là lỗi tương tranh nghiêm trọng. Vì vậy **không đơn giản remove lock theo key mỗi khi một request unlock**, nếu các waiter khác có thể đang tham chiếu lock cũ.

### 8.1. Striped lock

Một cách đơn giản và có giới hạn dung lượng là tạo sẵn `N` lock và băm key vào một lock:

```text
stripeIndex = floorMod(hash(cacheKey), numberOfStripes)
```

Ví dụ có **64 stripe locks**:

```java
import java.util.concurrent.locks.ReentrantLock;

public final class StripedLocks {
    private final ReentrantLock[] stripes = new ReentrantLock[64];

    public StripedLocks() {
        for (int i = 0; i < stripes.length; i++) {
            stripes[i] = new ReentrantLock();
        }
    }

    public ReentrantLock forKey(String key) {
        int index = Math.floorMod(key.hashCode(), stripes.length);
        return stripes[index];
    }
}
```

Dùng `lock.lock()` rồi `try/finally { lock.unlock(); }`. Có thể dùng `tryLock(timeout, unit)` nếu cần tránh chờ vô hạn và xác định fallback an toàn.

**Đánh đổi:** hai cache key khác nhau có thể băm vào **cùng stripe**, khiến chúng chờ nhau dù dữ liệu độc lập. Đây là **khóa theo nhóm băm**, không phải per-key lock tuyệt đối. Tăng số stripe có thể giảm va chạm nhưng dùng thêm bộ nhớ và quản lý lock. Nếu có ít hot key, cần đo tỷ lệ collision thay vì chọn 64 một cách máy móc.

Đối với rất nhiều key nhưng ít contention, API loader có single-flight theo key như Caffeine thường đơn giản hơn registry lock thủ công.

## 9. Deadlock, thứ tự khóa và critical section

Nếu một luồng cần đồng thời giữ khóa A và B:

```text
Thread 1: lock A -> chờ lock B
Thread 2: lock B -> chờ lock A
```

cả hai có thể chờ vô hạn: **deadlock**.

Các biện pháp:

1. **Hạn chế giữ nhiều khóa đồng thời**; ưu tiên tạo một aggregate cache entry nếu các giá trị phải nhất quán cùng nhau.
2. Nếu bắt buộc giữ nhiều lock, quy định một **thứ tự toàn cục ổn định** của lock key và luôn lấy theo thứ tự đó.
3. Dùng `tryLock` có timeout, giải phóng phần đã lấy khi thất bại, rồi retry với backoff phù hợp.
4. Không gọi thêm callback hoặc dịch vụ có thể lấy lại lock không rõ thứ tự khi vẫn đang giữ lock.
5. Giữ critical section càng ngắn càng tốt, đặc biệt tránh network I/O dưới một **global lock**.

Khóa toàn bộ cache có thể tránh một số deadlock nhiều khóa đơn giản vì chỉ có một mutex, nhưng lại tạo nghẽn lớn và **không giải quyết** deadlock với các tài nguyên khác hoặc callback lồng nhau.

### 9.1. Lock chỉ bảo vệ những code path tuân thủ nó

Nếu loader A lấy per-key lock, nhưng luồng write/invalidation B sửa cache **không dùng cùng một giao thức**, lock của A không thể bảo đảm B không chen vào. Với nhiều instance, các đường đọc, ghi, refresh và invalidation càng dễ có phạm vi đồng bộ khác nhau.

Cần liệt kê chính xác **những writer nào có quyền thay đổi cache key**, và cách xử lý race giữa chúng, thay vì coi một lệnh `lock()` là lá chắn toàn diện.

## 10. Khóa cục bộ và khóa phân tán không giống nhau

Trong hệ thống nhiều instance:

```text
           Load balancer
           /     |     \
         JVM A JVM B   JVM C
          |     |       |
       Caffeine Caffeine Caffeine
           \     |     /
              Redis
                |
             Database
```

Nếu A, B và C cùng miss `SKU-123`, mỗi JVM có thể tạo một phép nạp; local per-key lock chỉ giúp mỗi JVM giảm nhiều request trùng **trong JVM đó**. Về lý thuyết có thể còn **một lần nạp ở mỗi instance**.

Để coalesce across-node, cần một cơ chế shared coordination, ví dụ:

- Một tầng cache chia sẻ và chỉ một worker làm refresh theo key.
- Lock/lease phân tán trên Redis hoặc dịch vụ điều phối riêng.
- Queue/worker được phân vùng theo key để chỉ một tác vụ nạp cho cùng key trong phạm vi điều phối.
- Chấp nhận một lượng nạp trùng có giới hạn nếu chi phí điều phối cao hơn chi phí một vài lần nạp.

**Không mặc định hệ thống nào cũng cần distributed lock.** Phải so số request nạp trùng tránh được với network round trip, độ trễ chờ lock, khả năng sống của Redis và complexity vận hành.

## 11. Redis lease: khóa có thời hạn và giới hạn an toàn

Một mẫu cơ bản để cố gắng nhận lease:

```text
SET lock:catalog:prod:tenant-42:sku-SKU-123 <unique-token> NX PX 5000
```

- `NX`: chỉ tạo key khi chưa có.
- `PX 5000`: lease hết hạn sau **5.000 ms**.
- `unique-token`: giá trị khác nhau cho mỗi lần sở hữu lock; dùng để tránh giải phóng nhầm lease của request khác.
- Lệnh thành công cho biết client **đã tạo lock key trong Redis tại thời điểm đó**; không chứng minh nó sẽ sở hữu lock trong toàn bộ thời gian công việc chạy.

### 11.1. Không được `DEL` lock vô điều kiện

Một tác vụ A có thể chạy lâu hơn lease, lock hết hạn rồi B lấy được khóa mới. Nếu A gọi `DEL lockKey` khi hoàn tất, nó có thể xóa **lock đang thuộc B**.

Phải kiểm tra token của chính người sở hữu trước khi giải phóng. Minh họa Lua:

```lua
-- KEYS[1] = Redis lock key
-- ARGV[1] = token của người giữ lease cần giải phóng
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
end
return 0
```

Script thực thi so token và xóa **nguyên tử trong cùng Redis server/slot**, tránh race giữa hai lệnh riêng. Token nên được tạo đủ khó trùng; không dùng cùng một token cố định cho mọi request.

### 11.2. Lease timeout không loại trừ hai worker cùng chạy

```text
T1  A lấy lock với lease 5 giây
T2  A đọc nguồn rồi bị dừng xử lý 8 giây
T3  Lease hết hạn
T4  B lấy lock mới, đọc dữ liệu phiên bản 42
T5  B ghi cache v42, giải phóng lock
T6  A tỉnh lại và ghi cache v41
```

Cả A và B đều có thể từng sở hữu lock **hợp lệ tại những thời điểm khác nhau**, nhưng việc làm của A sau khi hết lease vẫn có thể gây ghi lùi.

**Do đó, distributed lock không tự bảo đảm không có stale write.** Khi nguồn hỗ trợ version tăng đơn điệu, cần **fencing token/sequence** được thành phần nhận ghi kiểm tra, hoặc so và ghi phiên bản **nguyên tử tại điểm ghi**. Với Redis cache, một Lua script hoặc thao tác tương đương có thể từ chối payload có version cũ hơn. Với database, kiểm tra sequence/version phải diễn ra ở database nếu đó là nơi bảo vệ invariant.

**Không lấy timestamp client làm fencing token chỉ vì nó có vẻ tăng**: clock của các host có thể lệch. Token dùng để nhận diện owner khi unlock và fencing token dùng để từ chối tác vụ cũ **là hai vai trò khác nhau**.

### 11.3. Khi mất lock hoặc timeout thì làm gì?

Tùy nghiệp vụ, request không lấy được lease có thể:

- Chờ với timeout ngắn và backoff/jitter, rồi **kiểm tra lại cache**.
- Trả kết quả stale trong giới hạn chính sách nếu đã có value đủ an toàn.
- Trả response tạm thời/429/503 theo hợp đồng.
- Tự tải dữ liệu nếu hệ thống cho phép fallback duplicate-load có giới hạn và bảo vệ nguồn.
- Thử lại có giới hạn, không spin liên tục để tranh chấp một hot key.

Cần xác định rõ mức bền vững, failover và partition của Redis. Một lock trên Redis single-instance hoặc hệ thống failover không tự là **giao dịch đồng thuận toàn hệ thống**; nếu yêu cầu an toàn cao, phải có cơ chế điều phối và fencing phù hợp với rủi ro của nghiệp vụ.

## 12. Phân biệt khóa nạp cache với khóa cập nhật dữ liệu nguồn

Một lỗi khái niệm là suy luận:

> “Đã có Redis lock khi cập nhật cache, nên database và cache luôn nhất quán.”

Điều này **không đúng**. Nếu database có các writer không lấy lock đó hoặc nếu request đã đọc snapshot cũ từ replica, cache vẫn có thể chứa dữ liệu cũ dù thao tác ghi cache diễn ra trong critical section.

### 12.1. Race với invalidation sau commit

```text
T1  Request A giữ per-key lock để nạp cache từ DB
T2  A đọc bản v41, nhưng chậm trước khi ghi cache
T3  Request B cập nhật DB lên v42, commit
T4  B invalidation key trong cache
T5  A ghi v41 vào cache
T6  Request C hit v41 dù nguồn đã là v42
```

Nếu B không tham gia cùng cơ chế khóa/fencing, lock của A không chặn được việc **ghi lại bản cũ sau invalidation**.

Các cách giảm rủi ro hoặc giải quyết theo yêu cầu:

1. **Value mang `sourceVersion`:** chỉ ghi khi incoming version không cũ hơn version hiện tại, dùng thao tác nguyên tử tại cache provider.
2. **Generation trong key:** invalidation tăng generation, request A chỉ ghi key thế hệ cũ; reader mới đọc generation mới sẽ không dùng lại giá trị đó.
3. **Version/tombstone khi xóa:** tránh request tải bản trước DELETE tái tạo value cũ.
4. **Chia sẻ giao thức update/invalidation:** nếu tất cả đường ghi có thể tham gia khóa theo đúng scope và thứ tự, cần kiểm chứng race và phạm vi đa instance.
5. **Kiểm tra tại nguồn thẩm quyền** với những quyết định yêu cầu nhất quán mạnh.

**Per-key lock chủ yếu giải quyết duplicate load; version/invalidation giải quyết bài toán khác.** Không hy sinh correctness để lấy cache hit ratio cao.

### 12.2. Nhiều khóa liên quan

Nếu một response cần nhất quán giữa `product:price` và `product:availability`, hai per-key lock riêng **không tự tạo snapshot nguyên tử**. Request có thể đọc khóa A trước khi nguồn cập nhật, rồi khóa B sau cập nhật.

Khi cần invariant giữa nhiều trường, ưu tiên một aggregate snapshot, versioned fragments và con trỏ publish có điều kiện hoặc transaction tại nguồn; không mặc định global lock của một JVM là transaction toàn hệ thống.

## 13. Spring Cache: `sync = true` làm gì?

Spring Cache có tùy chọn `sync = true` cho `@Cacheable` để yêu cầu provider đồng bộ hóa việc nạp cùng một entry khi miss:

```java
@Cacheable(
    cacheNames = "product-detail",
    key = "#tenantId + ':' + #sku",
    sync = true
)
public ProductDetail loadProduct(
        String tenantId, String sku) {
    return repository.load(tenantId, sku);
}
```

Tùy chọn này có thể giảm tính toán trùng khi nhiều thread cùng miss **cùng cache key**, **nếu CacheManager/provider hỗ trợ** ngữ nghĩa đồng bộ tương ứng.

Những giới hạn cần kiểm tra trong phiên bản/cấu hình đang dùng:

- `sync = true` là **gợi ý/hợp đồng đối với cache provider**, không có nghĩa Spring tự tạo một mutex phân tán toàn hệ thống.
- Với Caffeine, việc sử dụng cơ chế loader nguyên tử trong một cache object có thể gộp request **trong cùng instance**.
- Với Redis, phải kiểm chứng provider cụ thể có hỗ trợ yêu cầu đồng bộ như mong đợi hay không; **không suy ra** một lần nạp duy nhất xuyên mọi application instance.
- `sync = true` có những ràng buộc sử dụng trong Spring Cache, như không kết hợp tùy ý nhiều cache name hoặc điều kiện `unless`; phải thử đúng cấu hình của dự án.
- Tùy chọn này không tự bảo vệ invalidation race, transactional consistency giữa database và cache hoặc quyền truy cập.
- Nếu method dùng key chưa phân biệt tenant, locale, permission scope, single-flight có thể **gộp nhầm các request có kết quả khác nhau**.

Với `@CacheEvict`, thao tác xóa theo key là **quy trình khác** với khóa nạp. Cần phối hợp thứ tự sau commit, event delivery, TTL và version/generation theo hợp đồng nghiệp vụ.

### 13.1. Lưu ý self-invocation

Trong cơ chế Spring proxy thông thường, một method gọi `this.loadProduct(...)` từ chính bean chứa `@Cacheable` có thể **không đi qua cache interceptor**. Khi đó `sync = true` không được áp dụng cho lời gọi nội bộ đó. Để kiểm thử, phải dùng đường gọi thật của bean/proxy hoặc thiết kế service tách trách nhiệm.

## 14. Quyết định giữ lock bao lâu và ứng xử khi nạp lỗi

Nếu lock chỉ bảo vệ **khâu kiểm tra cache và chỉ định loader**, thời gian khóa có thể ngắn, nhưng các waiter cần một cơ chế future/điều phối để không nạp trùng sau đó. Nếu lock bao quanh **toàn bộ phép truy vấn nguồn**, các waiter cùng key sẽ chờ lâu hơn nhưng cơ chế đơn giản.

Cần xác định:

| Tình huống | Hành vi nên thử | Sai lầm cần tránh |
| --- | --- | --- |
| Load thành công | Cập nhật cache theo version/TTL, đánh thức waiter | Quên kiểm tra lại cache sau khi lấy lock |
| DB timeout | Giải phóng lock, trả lỗi/fallback | Giữ lock vô hạn, cache lỗi như FOUND |
| Leader bị hủy request | Quyết định có tiếp tục phép nạp dùng chung hay không | Hủy nạp chung ngay khi một waiter rời đi mà không xét waiter khác |
| Key không tồn tại | Cache marker NOT_FOUND có TTL nếu phù hợp | Cứ lặp lại nạp `null` cho mỗi đợt |
| Redis lock hết lease | Không ghi kết quả lỗi thời; so version/fence | Coi owner cũ vẫn được phép ghi |
| Không lấy được lock | Chờ có giới hạn, backoff hoặc fallback | Busy-loop làm tăng CPU/QPS Redis |
| Nhiều key khác nhau miss | Giữ sự song song có kiểm soát | Global lock làm mọi key cùng chờ |
| Cache provider bị lỗi | Giới hạn tải fallback, dùng circuit breaker | Cho toàn bộ request cùng đổ về DB |

**Release bằng `finally`** là quy tắc quan trọng cho mutex cục bộ. Với khóa phân tán, giải phóng có điều kiện theo token và lease không còn hiệu lực phải được xử lý an toàn.

### 14.1. Không để stampede chuyển thành “thundering herd” chờ khóa

Khi 10.000 request tới cùng hot key, per-key single-flight có thể làm DB chỉ bị một query thay vì 10.000. Tuy nhiên hệ thống có thể vẫn phải giữ **10.000 HTTP connections/future** chờ một phép nạp. Vì thế cần:

- Giới hạn số request đang chờ theo key hoặc theo endpoint.
- Timeout và deadline đi xuyên các lớp.
- Backpressure/rate limiting ở gateway và ứng dụng.
- Phục vụ stale trong giới hạn được phép (*stale-while-revalidate*) khi phù hợp.
- Trả lỗi rõ ràng khi nguồn hỏng thay vì giữ toàn bộ hàng chờ.

Single-flight giảm **lượng công việc trùng tại nguồn**, không tự giảm mọi chi phí của các request đang chờ.

## 15. Đo lường và chọn độ hạt khóa bằng dữ liệu

Trong module DATA_CACHING, hiệu quả không chỉ là giảm latency mà còn phải kiểm soát tải nguồn, độ mới và dung lượng. Để đánh giá per-key/global lock, cần đo các chỉ số sau trên cùng workload:

| Metric | Câu hỏi |
| --- | --- |
| **Duplicate loads / key / khoảng thời gian** | Có bao nhiêu lần DB bị gọi lặp cho một hot key? |
| **Single-flight deduplicated requests** | Bao nhiêu request đã chia sẻ cùng tác vụ nạp? |
| **Lock contention rate** | Bao nhiêu request thực sự phải chờ lock? |
| **Lock wait time p50/p95/p99** | Thời gian chờ lock có làm request chậm? |
| **Critical-section hold time** | Leader giữ lock bao lâu, có network I/O kéo dài không? |
| **In-flight waiters count** | Có bao nhiêu request đang chờ một hot key? |
| **Cache hit/miss/eviction** | Miss đến từ TTL, eviction hay invalidation? |
| **Origin QPS và pool saturation** | Đã giảm tải nguồn hay chỉ chuyển nghẽn sang nơi khác? |
| **API latency p50/p95/p99** | User có được lợi? Đuôi độ trễ có tăng không? |
| **Lock timeout/failure rate** | Có nhiều request hết hạn chờ hoặc lỗi lock service? |
| **Stale refill / version regression** | Có ghi kết quả cũ sau invalidation/lease expiry không? |
| **Lock registry size / heap bytes** | Có rò rỉ lock object hoặc future chưa dọn không? |

Không gắn từng cache key làm **metric label** trong hệ thống nhiều key: cardinality có thể rất lớn. Nên phân nhóm theo app, environment, domain, trạng thái và một số nhóm key nóng có kiểm soát; dùng log/trace lấy mẫu cho key cụ thể, bảo vệ thông tin nhạy cảm.

### 15.1. Kịch bản thử nghiệm

Thiết kế ba biến thể:

- **A. Không khóa:** cache-aside GET → DB → PUT thuần.
- **B. Global lock:** tất cả cache miss vào cùng mutex trong JVM.
- **C. Per-key single-flight:** cùng key chia sẻ loader; key khác được nạp độc lập.

Thử ba workload có cùng tổng QPS:

1. **Một hot key:** 90% request vào một key; TTL của nó hết cùng lúc.
2. **Nhiều key độc lập:** 1.000 request vào 1.000 key khác nhau lúc cache lạnh.
3. **Hot set biến đổi:** 50 key nóng, đồng thời có nhiều request hiếm gặp và sự kiện invalidation.

Kỳ vọng định tính:

| Workload | Không khóa | Global lock | Per-key |
| --- | --- | --- | --- |
| Một hot key miss đồng thời | Nhiều tải trùng, nguy cơ stampede | Giảm tải trùng nhưng hàng chờ tập trung | Giảm tải trùng theo hot key |
| Nhiều key khác nhau | Có thể song song nhưng DB quá tải | Làm mọi key chờ nhau | Cho phép song song có kiểm soát |
| Hot set nhiều key | Có duplicate load theo từng key | Dễ tạo bottleneck toàn cache | Coalesce theo key, nhưng cần kiểm soát waiter |

**Đây là dự đoán mô hình**, không phải benchmark có số liệu sẵn. Hãy đo từ hệ thống/trace thật, tính cả giới hạn DB pool, network, cache size và TTL để kết luận.

### 15.2. Ma trận kiểm thử bắt buộc

| Tình huống | Điều cần xác minh |
| --- | --- |
| 100 request đồng thời cùng key | Chỉ một loader được chạy trong phạm vi cơ chế đã chọn |
| 100 request đồng thời cho key khác nhau | Không bị tuần tự hóa vô lý nếu đã chọn per-key |
| Miss đầu trả lỗi nguồn | Lock/future được dọn, waiter không treo |
| Loader trả `null` | Không mặc định Caffeine đã cache kết quả âm |
| Request waiter bị timeout | Lock không bị giữ/giải phóng sai; lỗi được xử lý |
| Một key bị eviction giữa hai lượt | Đường miss tái nạp đúng, không mặc định còn TTL |
| Event invalidation xảy ra trong lúc nạp | Không đưa bản cũ vào cache hợp lệ sau event theo SLA |
| Redis lease hết trước khi loader hoàn tất | Owner cũ không xóa lock mới và không được ghi lùi |
| Redis lock service không khả dụng | Có fallback/backpressure, không làm DB stampede |
| Cache L1 ở nhiều JVM | Không tuyên bố per-key JVM bảo vệ cross-node |
| Hai thao tác cần lock A/B | Không deadlock; thứ tự khóa ổn định |
| Registry có hàng triệu key khác nhau | Không rò rỉ bộ nhớ do lock không được dọn |
| Spring `@Cacheable(sync=true)` | Provider/đường gọi thực tế đạt hành vi đồng bộ đã mô tả |
| Negative cache có CREATE sau đó | Không giữ NOT_FOUND vượt mức độ mới cho phép |

## 16. Bài tập tình huống

Một dịch vụ `catalog` chạy **4 instance**, mỗi instance có Caffeine L1 và dùng chung Redis L2. Database trả thông tin sản phẩm trong khoảng **80 ms** khi bình thường. Nhóm đang dùng cache-aside đơn giản và gặp đột biến sau lúc một hot key hết TTL.

Trong một đợt:

- 500 request đồng thời hỏi cùng `SKU-123`.
- 100 request đồng thời khác hỏi **100 SKU khác nhau**.
- Một số request bị timeout; sự kiện cập nhật sản phẩm có thể đến khi loader còn đang chạy.
- Nhóm đang cân nhắc **global mutex trong JVM**, **per-key single-flight trong JVM** hoặc **Redis lease theo key**.

**Câu hỏi:**

1. Vì sao `ConcurrentHashMap` thread-safe hoặc Redis `GET` thread-safe không tự giải quyết 500 request cùng cache miss?
2. Nếu dùng global mutex cho cả cache, điều gì có thể xảy ra với 100 SKU độc lập?
3. Với per-key single-flight cục bộ, số lượt nạp cùng `SKU-123` tối đa có thể còn lại trong bốn instance theo mô hình lý tưởng khi mỗi instance xử lý ít nhất một request?
4. Vì sao phải kiểm tra lại cache **sau khi nhận lock**?
5. Nếu Caffeine `Cache.get(key, loader)` trả `null`, request sau có tự nhận negative hit không?
6. Redis lease 5 giây hết hạn, worker A vẫn chạy và worker B vừa lấy lease mới. Vì sao A không được `DEL` lock trực tiếp?
7. Nếu A đọc `v41`, B đọc `v42` rồi B ghi trước, dùng cơ chế gì ngăn A ghi lùi cache?
8. Nếu cần đồng bộ hai key `product:price` và `product:availability` thành một snapshot, một per-key lock cho từng key có đủ không?
9. Khi dùng Spring `@Cacheable(sync = true)`, có thể kết luận chỉ **một request trong toàn bộ cluster** sẽ gọi database không?
10. Các chỉ số nào phát hiện per-key lock đã giảm duplicate load nhưng API vẫn chậm vì có quá nhiều waiter?

**Gợi ý đối chiếu:**

- Thread-safe của **từng lệnh** không làm chuỗi GET → DB → PUT nguyên tử; nhiều request vẫn cùng thấy MISS.
- Global mutex trong JVM làm các miss khác key phải chờ nhau nếu critical section bao gồm nạp nguồn; p95/p99 có thể tăng.
- Về mặt lý tưởng, local per-key single-flight giảm xuống **tối đa một loader đang chạy cho key trong mỗi instance**; ở bốn instance có thể còn **4 lượt nạp** ở cùng thời điểm nếu chúng đồng thời miss. Con số thực còn tùy đường đọc L2 và cách request phân bổ.
- Request chờ có thể lấy lock sau khi leader đã nạp cache; double-check tránh gọi nguồn lần nữa.
- `null` không được Caffeine giữ như value; cần marker NOT_FOUND/Optional rõ trạng thái nếu muốn negative caching.
- Lease của A đã hết; DEL vô điều kiện có thể xóa khóa đang thuộc B. Dùng token riêng và Lua compare-and-delete.
- Dùng `sourceVersion`/fencing token và cập nhật có điều kiện **nguyên tử tại nơi ghi**; lock timeout một mình không đủ.
- Không; cần aggregate snapshot, versioned fragments hoặc transaction tại nguồn cho invariant nhiều key.
- Không. `sync = true` phụ thuộc provider và phạm vi cache, không tự là distributed lock.
- Quan sát lock wait p95/p99, in-flight waiters, timeout, API latency, nguồn QPS và thời gian nạp; single-flight không tự bảo đảm mọi request hoàn thành nhanh.

## Ghi nhớ

**Khóa theo khóa dữ liệu** giúp các request cùng key chia sẻ một phép nạp mà vẫn cho các key độc lập chạy song song; **khóa toàn bộ cache** đơn giản hơn nhưng dễ tạo nghẽn không cần thiết. Cần kiểm tra lại cache sau khi nhận khóa, giới hạn thời gian chờ, xử lý exception và dọn vòng đời lock/future. Caffeine `Cache.get` và Spring Cache `sync = true` có thể hỗ trợ đồng bộ nạp trong phạm vi provider; Redis lease có thể phối hợp nhiều instance nhưng cần token, TTL, retry và **fencing để không ghi lùi sau khi lease hết hạn**. Không nhầm single-flight với bảo đảm nhất quán: TTL, invalidation, version, snapshot và transaction nguồn vẫn có vai trò riêng. Một thiết kế cache tốt phải đồng thời giảm **duplicate load, origin QPS và latency** mà vẫn kiểm soát **độ mới, đúng đắn, contention, p95/p99 và bộ nhớ**.
