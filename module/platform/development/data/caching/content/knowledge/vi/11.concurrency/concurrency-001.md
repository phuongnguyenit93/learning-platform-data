# Phân biệt an toàn luồng với tính nguyên tử của cả luồng nạp

## 1. Vấn đề: cache an toàn cho nhiều luồng vẫn có thể nạp dữ liệu trùng

Trong module **DATA_CACHING**, cache được dùng để giảm độ trễ và tải lên nguồn dữ liệu, đồng thời phải kiểm soát tính đúng đắn, độ mới và dung lượng. Khi một dịch vụ phục vụ nhiều yêu cầu song song, việc chọn Caffeine, Redis hoặc Spring Cache chỉ là một phần của thiết kế: cần hiểu **đơn vị thao tác nào được bảo vệ trước cạnh tranh**.

Giả sử sản phẩm `product:t7:42` chưa có trong cache. Hai request A và B đến gần như đồng thời. Cache sử dụng một cấu trúc dữ liệu **thread-safe**: cả thao tác `get` và `put` riêng lẻ đều an toàn trước truy cập của nhiều luồng.

~~~java
ProductDto getProduct(String key) {
    ProductDto value = cache.getIfPresent(key);
    if (value != null) {
        return value;
    }
    ProductDto loaded = productRepository.loadByKey(key);
    cache.put(key, loaded);
    return loaded;
}
~~~

Code trên có thể bị **hai lần truy vấn nguồn chuẩn cho cùng một key**. Không nhất thiết có lỗi cấu trúc bộ nhớ, exception hay giá trị bị ghi dở dang; vấn đề nằm ở **quy trình gồm nhiều bước** không được phối hợp như một thao tác logic.

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant C as Cache thread-safe
    participant B as Request B
    participant D as Nguồn chuẩn
    A->>C: GET key
    C-->>A: MISS
    B->>C: GET key
    C-->>B: MISS
    A->>D: load(key)
    B->>D: load(key)
    D-->>A: value v1
    D-->>B: value v1
    A->>C: PUT key = v1
    B->>C: PUT key = v1
    Note over D,C: Hai lượt load, dù từng GET/PUT đều thread-safe
~~~

Nếu hàng trăm request cùng miss một key nóng, hành vi này góp phần tạo **cache stampede**: số request DB/API nguồn tăng mạnh, connection pool bão hòa, timeout và p99 của dịch vụ tăng. Bài học thuộc chương **Đồng thời** này tập trung phân biệt:

1. **An toàn luồng (thread safety):** cấu trúc cache không hỏng khi nhiều luồng gọi các thao tác được hỗ trợ.
2. **Tính nguyên tử của thao tác nạp theo key (atomic loading):** với một key đang miss, các yêu cầu cạnh tranh phối hợp để tránh nhiều lượt nạp cùng lúc trong một phạm vi xác định.
3. **Nhất quán của toàn bộ đường đọc/ghi:** dữ liệu được đưa vào cache có còn hợp lệ khi nguồn chuẩn thay đổi, khi các instance khác ghi, hoặc khi sự kiện invalidation đến muộn không?

Ba mức này **không suy ra lẫn nhau**. Có atomic loading tại một JVM chưa có nghĩa atomic trên cả cụm; một lần nạp không trùng chưa có nghĩa giá trị nạp là phiên bản mới nhất.

## 2. Năm ranh giới nguyên tử cần gọi đúng tên

Khi nói “cache đã atomic”, cần hỏi **atomic ở bước nào, trên key nào và trong phạm vi nào**.

| Ranh giới | Ví dụ thao tác | Điều có thể được bảo đảm | Điều **không** tự được bảo đảm |
| --- | --- | --- | --- |
| **Một thao tác trên cache** | `GET`, `PUT`, `DEL`, `putIfAbsent` | Tác động riêng của thao tác theo semantics provider | Tính nguyên tử của chuỗi `GET → DB → PUT` |
| **Một thao tác nạp theo key** | `cache.get(key, loader)`, compute-if-absent | Phối hợp các lượt nạp cạnh tranh cùng key trong một cache instance nếu được provider hỗ trợ | Không trùng nạp giữa nhiều JVM |
| **Một giao dịch nguồn** | `UPDATE ... WHERE ...` cùng transaction | Giữ bất biến trong tài nguyên tham gia giao dịch | Đã cập nhật đồng thời tất cả cache bên ngoài DB |
| **Một lần điều phối phân tán** | Lock/lease theo key trên Redis | Có thể giới hạn số worker làm việc trong khoảng lock còn hiệu lực | Không có loader chạy quá lease; không có ghi dữ liệu cũ |
| **Một phiên bản dữ liệu trên toàn tuyến** | Version/generation + conditional publish | Có thể từ chối kết quả loader đã lỗi thời nếu thiết kế đúng | Không tự đạt được chỉ bằng thêm trường `version` |

**Atomicity không phải thuộc tính chung của cả hệ thống.** Ví dụ Redis có thể thực thi một lệnh `SET` nguyên tử ở mức key tại server, nhưng trình tự `GET Redis → query PostgreSQL → SET Redis` trải qua hai hệ thống và nhiều lệnh, nên không trở thành một transaction chỉ vì cả hai hệ thống có thao tác nguyên tử riêng.

### Thread-safe không đồng nghĩa không bị race về nghiệp vụ

Một collection thread-safe giúp tránh rủi ro như cấu trúc nội bộ bị hỏng hoặc cập nhật không an toàn theo hợp đồng của nó. Nhưng hai request vẫn có thể quan sát cùng trạng thái “chưa có key”, thực hiện cùng thao tác tốn tài nguyên rồi ghi kết quả. Đó là **race ở mức thuật toán**.

Ngay cả khi cache chỉ chứa một giá trị ở thời điểm cuối, quá trình đi đến trạng thái đó có thể đã tiêu tốn hàng trăm truy vấn nguồn. Vì vậy kiểm tra “cache cuối cùng đúng một entry” **không đủ** chứng minh luồng nạp đã được điều phối.

## 3. Từng bước phân tích interleaving `get → load → put`

Giả định: cache ban đầu rỗng, database có phiên bản **v1**, cả A và B đều cần cùng key K.

| Thời điểm | Luồng A | Luồng B | Cache K | Số lần load nguồn |
| --- | --- | --- | --- | --- |
| T1 | `get(K) → MISS` | — | Trống | 0 |
| T2 | — | `get(K) → MISS` | Trống | 0 |
| T3 | `load(K)` bắt đầu | — | Trống | 1 |
| T4 | — | `load(K)` bắt đầu | Trống | 2 |
| T5 | `put(K, v1)` | Đang load | v1 | 2 |
| T6 | Hoàn tất | `put(K, v1)` | v1 | 2 |

Cả `get` và `put` đều hoàn thành bình thường. Dù A và B cùng trả v1 đúng trong ví dụ, hệ thống đã thực hiện **hai lần công việc đắt đỏ** để có một key.

Với cache-aside, điều quan trọng thường không phải “chỉ một luồng được phép đọc giá trị K”, mà là **những request cùng miss K có thể dùng chung kết quả của một lần load**. Cách tổ chức này thường gọi là **single-flight** hoặc **request coalescing**.

### Một race khác: kết quả cũ ghi đè kết quả mới

Nếu nguồn chuẩn đổi trong lúc hai lần load diễn ra, kết quả có thể **khác phiên bản**:

~~~text
T1  A miss K, đọc nguồn và nhận v1; A bị tạm dừng trước PUT.
T2  Nguồn chuẩn commit v2; hệ thống xóa cache K.
T3  B miss K, đọc nguồn và PUT v2 vào cache.
T4  A tiếp tục PUT v1 vào cache.
T5  C đọc K và HIT v1 mặc dù nguồn chuẩn đã là v2.
~~~

Tại T4, mỗi lời gọi `put` vẫn có thể atomic và thread-safe. Lỗi là **thứ tự công bố (publish) kết quả từ hai loader**, không phải việc cache ghi một object dở dang. Cần ngăn loader lỗi thời đặt lại giá trị cũ, hoặc đảm bảo một lượt kiểm tra phù hợp tại thời điểm công bố.

Đây cũng là lý do **chống stampede và chống stale write là hai mục tiêu khác nhau**: phối hợp nạp giảm số request trùng, còn bảo vệ độ mới yêu cầu quan hệ rõ ràng giữa phiên bản nguồn, cache và invalidation.

## 4. Những cách khóa tưởng đơn giản và giới hạn của chúng

### 4.1. Khóa quanh từng `get` hoặc `put` không đủ

~~~java
ProductDto result;
synchronized (lock) {
    result = cache.getIfPresent(key);
}
if (result == null) {
    result = repository.loadByKey(key);
    synchronized (lock) {
        cache.put(key, result);
    }
}
~~~

Khóa ở đây chỉ bảo vệ **từng đoạn nhỏ**. Sau khi A thấy miss và thả khóa, B vẫn có thể thấy miss. Hai loader tiếp tục chạy song song. Việc thêm `synchronized` vào từng thao tác không tạo atomicity cho **cả luồng đọc–nạp–ghi**.

### 4.2. Khóa toàn bộ luồng có thể đúng về nạp trùng nhưng gây nghẽn

~~~java
synchronized (singleGlobalLock) {
    ProductDto existing = cache.getIfPresent(key);
    if (existing != null) {
        return existing;
    }
    ProductDto loaded = repository.loadByKey(key);
    cache.put(key, loaded);
    return loaded;
}
~~~

Trong **một JVM**, đoạn code có thể tránh hai luồng đi vào loader của cùng key đồng thời nếu tất cả đường truy cập liên quan tuân theo cùng khóa. Nhưng nó cũng khóa tuần tự cả các key **không liên quan**: truy vấn sản phẩm 42 đang chờ DB có thể chặn truy vấn sản phẩm 99. Điều này làm tăng tail latency và có thể tạo nút nghẽn ở tải cao.

Khóa toàn bộ luồng cũng không bảo vệ các tiến trình khác hoặc tự đồng bộ với một sự kiện cập nhật nguồn chuẩn. Đặt khóa rộng mà không đo throughput thường chỉ chuyển vấn đề từ “DB bị nạp trùng” sang “nhiều request chờ một khóa”.

### 4.3. Khóa theo key và kiểm tra lại sau khi lấy khóa

Ý tưởng tốt hơn là **chỉ gom những request cùng key**:

~~~text
read(K):
    value = cache.get(K)
    if HIT: return value

    acquire lock(K)
    try:
        value = cache.get(K)  # Phải kiểm tra lại
        if HIT: return value

        value = source.load(K)
        cache.put(K, value)
        return value
    finally:
        release lock(K)
~~~

**Vì sao phải kiểm tra lại?** A và B đều có thể miss trước khi lấy lock. A lấy lock trước, nạp giá trị và thả khóa; khi B được quyền chạy, nếu không kiểm tra lại cache, B vẫn nạp DB lần nữa dựa vào kết quả miss đã cũ của chính nó.

Trong thực tế, đừng tự tạo `Map<Key, Lock>` không giới hạn rồi quên dọn: hàng triệu key khác nhau có thể sinh hàng triệu object khóa. Cần cơ chế làm sạch, lock striping được đánh đổi phù hợp, hoặc dùng API loader của cache provider đã xử lý việc đồng bộ nạp.

## 5. ConcurrentHashMap: API nào nguyên tử ở mức key?

Java **ConcurrentHashMap** hỗ trợ thao tác đồng thời an toàn và một số API kết hợp thao tác, nhưng semantics khác nhau:

| API | Công việc chính | Có tránh `load` trùng nếu dùng thế này không? |
| --- | --- | --- |
| `get(K)` | Tìm entry hiện có | **Không**; hai thread đều có thể nhận null |
| `put(K, V)` | Ghi giá trị | **Không**; hai thread đã load xong đều có thể ghi |
| `putIfAbsent(K, V)` | Chỉ ghi nếu chưa có entry | **Không** nếu đã gọi `expensiveLoad()` để tạo V **trước** thao tác |
| `computeIfAbsent(K, loader)` | Tính và gắn giá trị khi key chưa có theo thao tác kết hợp | **Có thể** phối hợp loader trong **cùng map** theo hợp đồng API; cần hiểu ngoại lệ và null |

Ví dụ **không** tránh truy vấn nguồn trùng:

~~~java
ConcurrentHashMap<String, ProductDto> map = new ConcurrentHashMap<>();

ProductDto getProduct(String key) {
    ProductDto found = map.get(key);
    if (found != null) {
        return found;
    }

    // Hai thread cùng miss vẫn gọi repository.loadByKey(key).
    ProductDto candidate = repository.loadByKey(key);
    ProductDto winner = map.putIfAbsent(key, candidate);
    return winner != null ? winner : candidate;
}
~~~

`putIfAbsent` giúp chọn giá trị nào được giữ trong map. Nhưng cả hai lần gọi `repository.loadByKey` đã diễn ra trước đó. Kết quả của caller còn có thể khác trạng thái map nếu nguồn thay đổi giữa những lần load; trả về `winner` khi có sẵn giúp dùng giá trị đã được map chọn theo quy tắc, nhưng không tự xác minh độ mới của `winner`.

Ví dụ dùng thao tác kết hợp:

~~~java
ConcurrentHashMap<String, ProductDto> map = new ConcurrentHashMap<>();

ProductDto getProduct(String key) {
    return map.computeIfAbsent(key, repository::loadByKey);
}
~~~

Trong **cùng ConcurrentHashMap**, `computeIfAbsent` có ngữ nghĩa nguyên tử cho thao tác tìm/tính/gắn entry; mapping function được thực thi theo ràng buộc của API để không có nhiều tính toán đồng thời cùng key trong cùng map. Tuy nhiên:

- Nếu loader trả **null**, không có entry được lưu và một lần gọi sau có thể phải load lại.
- Nếu loader ném exception, lần tính không được coi là thành công; request sau có thể thử tiếp. Không có cam kết “chỉ load một lần mãi mãi”.
- Mapping function nên ngắn gọn; việc giữ thao tác I/O chậm trong callback có thể chặn một số cập nhật khác tùy cấu trúc bucket/locking của map. Tránh sửa đệ quy chính map đó từ mapping function.
- Map này **không cung cấp sẵn TTL, eviction hay chính sách dung lượng**; dùng cho cache lâu dài cần bổ sung quản lý bộ nhớ hoặc chọn thư viện chuyên dụng.
- Mỗi JVM có một map riêng; hai JVM vẫn có thể đồng thời load cùng key.

Vì vậy trong bài toán DATA_CACHING thực tế, dùng **Caffeine** với API nạp được phối hợp thường thuận tiện và an toàn hơn việc tự xây cache trên `ConcurrentHashMap`.

## 6. Caffeine: `Cache.get(key, mappingFunction)` khác `getIfPresent + put`

Với Caffeine, cần phân biệt hai mẫu code:

~~~java
// Mẫu dễ nạp trùng: thao tác riêng lẻ vẫn thread-safe.
ProductDto value = cache.getIfPresent(key);
if (value == null) {
    value = repository.loadByKey(key);
    cache.put(key, value);
}
~~~

~~~java
// Mẫu phối hợp nạp theo key trong cùng Caffeine cache.
ProductDto value = cache.get(key, repository::loadByKey);
~~~

Theo ngữ nghĩa của **Caffeine Cache.get(K, Function)**, thao tác tìm và tính khi thiếu được xử lý nguyên tử trong phạm vi **cache instance đó**. Các request cùng key trong cùng JVM không đồng loạt thực hiện mapping function chỉ vì đều quan sát một miss ban đầu.

Ví dụ triển khai cache có TTL và giới hạn dung lượng:

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

public final class ProductLocalCache {
    private final ProductRepository repository;
    private final Cache<String, ProductDto> cache =
            Caffeine.newBuilder()
                    .maximumSize(20_000)
                    .expireAfterWrite(Duration.ofSeconds(90))
                    .recordStats()
                    .build();

    public ProductLocalCache(ProductRepository repository) {
        this.repository = repository;
    }

    public ProductDto get(String tenantId, long productId) {
        String key = tenantId + ":" + productId;
        return cache.get(key, repository::loadByKey);
    }

    public void invalidate(String tenantId, long productId) {
        cache.invalidate(tenantId + ":" + productId);
    }
}
~~~

Trong ví dụ này, `repository::loadByKey` phải nhận đúng key và trả DTO hợp lệ; key phải bao gồm các yếu tố khác làm thay đổi kết quả (tenant, locale, phiên bản schema, filter...) nếu có. Giá trị **null** không được lưu như entry bình thường trong Caffeine `Cache.get`; nếu cần negative caching phải thiết kế kiểu đại diện và TTL riêng.

### Những bảo đảm cần diễn đạt vừa đủ

**Caffeine atomic load giúp tránh lặp công việc trong một cache instance**, nhưng:

1. Caffeine ở instance A và Caffeine ở instance B là **hai cache độc lập**; cả hai vẫn có thể miss và load cùng key.
2. Việc nguồn chuẩn vừa commit một phiên bản mới không tự được gắn nguyên tử vào việc Caffeine load; phải xét thứ tự `load` và invalidation.
3. Một loader có thể lỗi, timeout hoặc trả null; các lượt gọi sau có thể lại nạp.
4. `maximumSize` và TTL có thể khiến key miss lại ở thời điểm khác; “mỗi key chỉ load một lần” là cách diễn đạt **sai** nếu hiểu trên toàn bộ vòng đời hệ thống.

Nếu cùng một JVM dùng chính thao tác đồng bộ của Caffeine để `get` và `invalidate` một key, cache provider có thể phối hợp/tuần tự hóa các tác động đó theo hợp đồng API. Nhưng **không được lấy điều này làm bảo đảm cho giao dịch DB, Redis, sự kiện đến từ JVM khác và các tầng cache khác**.

### LoadingCache và AsyncLoadingCache

Caffeine còn có **LoadingCache** để khai báo loader khi tạo cache:

~~~java
LoadingCache<String, ProductDto> cache = Caffeine.newBuilder()
        .maximumSize(20_000)
        .expireAfterWrite(Duration.ofSeconds(90))
        .build(repository::loadByKey);

ProductDto value = cache.get("t7:42");
~~~

Khi dùng bất đồng bộ, **AsyncLoadingCache** có thể cho nhiều caller cùng chờ một `CompletableFuture` của key đang tải, thay vì mỗi caller tự gửi truy vấn. Cần cấu hình executor và timeout, xử lý lỗi/huỷ tác vụ đúng cách; không chặn event-loop của luồng non-blocking chỉ để đợi một lời gọi I/O đồng bộ.

**Refresh** khác với **expiration + load**: một chính sách refresh phù hợp có thể cho phép tiếp tục dùng dữ liệu đã cache trong lúc làm mới, tùy API và thiết kế; vì thế phải đặt ngân sách độ cũ và xử lý lỗi refresh rõ ràng. Đồng bộ nạp không thay thế invalidation khi dữ liệu nguồn thay đổi.

## 7. Spring Cache: `@Cacheable` mặc định và `sync = true`

Spring Cache cung cấp annotation để biểu diễn “kiểm tra cache, nếu thiếu thì gọi phương thức và lưu kết quả”. Ví dụ:

~~~java
@Cacheable(cacheNames = "productById", key = "#tenantId + ':' + #productId")
public ProductDto load(String tenantId, long productId) {
    return repository.load(tenantId, productId);
}
~~~

Nếu không có cách phối hợp trong backend, nhiều request cùng miss có thể cùng gọi phương thức. Spring cho phép **gợi ý đồng bộ nạp theo key** bằng:

~~~java
@Cacheable(
    cacheNames = "productById",
    key = "#tenantId + ':' + #productId",
    sync = true
)
public ProductDto load(String tenantId, long productId) {
    return repository.load(tenantId, productId);
}
~~~

**`sync = true` là hợp đồng phải được cache provider hỗ trợ**, không phải tuyên bố rằng mọi service trong cụm sẽ chỉ có đúng một truy vấn tới nguồn chuẩn. Trong Spring Cache, nó yêu cầu đường gọi phù hợp với thao tác `Cache.get(key, Callable)`; ngữ nghĩa thực tế tùy cache manager/backend. Với Caffeine trong một JVM, nó có thể tận dụng cơ chế nạp được phối hợp của Caffeine. Với Redis, cần kiểm tra implementation/version/cấu hình cụ thể; không suy ra có **distributed single-flight** chỉ từ annotation.

Những giới hạn cần biết khi thiết kế phương thức dùng `sync = true`:

- Không kết hợp với `unless` theo cách dùng annotation đồng bộ này; phương thức đồng bộ có các hạn chế riêng về khai báo cache và biểu thức sau khi tính.
- Chỉ nên dùng một cache target được hỗ trợ theo ràng buộc của annotation; không tự giả định nhiều cache name được đồng bộ cùng lúc.
- Nếu gọi phương thức trực tiếp **từ chính bean** trong cấu hình Spring proxy thông thường, lời gọi có thể bỏ qua caching advice.
- Khi loader ném exception, nhiều caller có thể nhận lỗi; sau đó một lượt gọi mới có thể thử load tiếp. Cần chính sách retry và bảo vệ nguồn, tránh storm.
- Cùng một tên cache nhưng nhiều manager/instance backend khác nhau có thể có phạm vi đồng bộ khác nhau.

**`@Cacheable(sync = true)` không phải transaction giữa database và cache.** Khi nguồn chuẩn ghi, vẫn phải xác định TTL, invalidation sau commit và cách xử lý các key tổng hợp hoặc cache nhiều tầng.

## 8. Ba mức đồng thời: một request, một JVM và nhiều instance

Sự khác nhau về phạm vi giúp giải thích vì sao cùng một thay đổi code có thể hiệu quả lúc phát triển nhưng kém hiệu quả sau khi scale:

| Phạm vi | Các request nào có thể phối hợp? | Cơ chế ví dụ | Giới hạn |
| --- | --- | --- | --- |
| Một request | Những bước trong cùng request logic | Request memoization | Không gom hai HTTP request độc lập |
| Một JVM | Những thread cùng chia sẻ một cache instance | Caffeine `get(key, loader)`, LoadingCache | Mỗi JVM vẫn có loader riêng |
| Nhiều JVM / container | Những instance chung key và cơ chế điều phối | Distributed lock/lease hoặc kiến trúc loader tập trung | Lỗi mạng, lease hết hạn, tính đúng đắn của bản sao |
| Nhiều vùng/nguồn đọc | Những hệ thống có replica và cache ở nhiều vùng | Version/fencing + giao thức nhất quán theo nghiệp vụ | Replica lag, failover, độ trễ lan truyền |

~~~mermaid
flowchart LR
    A["Request A"] --> LA["Caffeine JVM A"]
    B["Request B"] --> LA
    C["Request C"] --> LB["Caffeine JVM B"]
    LA -->|"Miss, loader A"| R[("Redis L2")]
    LB -->|"Miss, loader B"| R
    R -->|"Miss"| D[("Nguồn chuẩn")]
    Note["Caffeine gom trong từng JVM,<br/>không tự phối hợp loader giữa A và B"]
    LA -.-> Note
~~~

Nếu một key vừa hết hạn trong Redis, cả JVM A và B có thể cùng cache miss ở các tầng và cùng nạp từ nguồn chuẩn. Cấu trúc dữ liệu của Redis không hỏng; vấn đề là **các client đã độc lập quyết định phải load**.

Khi thiết kế cache phân tán, trước tiên hãy đo: trùng load xảy ra **trong một JVM**, giữa nhiều JVM hay ở cả hai tầng? Không nên đưa một distributed lock vào hệ thống nếu nút thắt chỉ là hai thread cùng load trong một instance; cũng không nên hứa Caffeine local coalescing sẽ bảo vệ nguồn khi có hàng chục instance.

## 9. Redis: một lệnh atomic không biến cache-aside thành atomic workflow

Redis thực hiện nhiều thao tác trên key theo ngữ nghĩa nguyên tử ở phía server. Nhưng trong cache-aside, ứng dụng có thể làm:

~~~text
GET product:t7:42       -> MISS
SELECT product FROM DB  -> value
SET product:t7:42 value EX 90
~~~

Hai instance thực hiện **cùng chuỗi lệnh** vẫn có thể cùng GET MISS rồi cùng truy vấn DB. Việc SET cuối cùng là atomic tại Redis không làm biến mất truy vấn đã diễn ra.

### Distributed lock để giới hạn lượt load

Một phương án là dùng lock theo key trước khi tải dữ liệu:

~~~text
Client A:
    GET value -> MISS
    SET lock:product:t7:42 token-A NX PX 3000  -> OK
    GET value lần nữa                       -> vẫn MISS
    load từ nguồn chuẩn
    SET value EX 90
    release lock nếu token còn đúng

Client B:
    GET value -> MISS
    không lấy được lock
    chờ có giới hạn / backoff / kiểm tra lại value
    nếu sau đó value có mặt -> dùng value
~~~

Ở đây `SET ... NX PX` là thao tác lấy **lease có thời hạn** khi chưa có lock. TTL của **lock** và TTL của **dữ liệu cache** là hai thời hạn khác nhau: lock chỉ phục vụ điều phối loader, không quy định bản sao được phép cũ bao lâu.

**Không giải phóng khóa bằng `DEL lockKey` vô điều kiện.** Nếu lease của A hết hạn và B đã lấy cùng lock key với token-B, A kết thúc muộn rồi DEL sẽ xóa nhầm khóa của B. Cần thao tác **so sánh token và xóa nguyên tử** tại Redis.

Ví dụ ý tưởng qua Lua:

~~~lua
-- KEYS[1] = lock key, ARGV[1] = token độc nhất của chủ lease
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
end
return 0
~~~

Trong một ứng dụng thực, cần triển khai cơ chế lấy lock, token đủ khác nhau, timeout, retry/backoff, quan sát lock contention và xử lý tình huống Redis kết nối chập chờn. Một script release lock đúng **không** tự giải quyết mọi rủi ro phân tán.

### Lease hết hạn trước khi loader kết thúc

~~~text
T1  A lấy lock token-A, lease 3 giây; bắt đầu đọc nguồn.
T2  A bị GC pause hoặc truy vấn nguồn kéo dài quá 3 giây.
T3  Lock A hết hạn; B lấy lock token-B và bắt đầu load.
T4  B đọc v2 rồi SET v2, release token-B.
T5  A tiếp tục, vẫn giữ trong tay kết quả v1 và SET v1.
T6  A release token-A; compare-token không xóa khóa B,
    nhưng lần SET v1 đã làm dữ liệu cũ xuất hiện.
~~~

Vì vậy **đúng thao tác release lock chưa đủ để bảo đảm đúng dữ liệu được công bố**. Nếu cần ngăn loader cũ ghi đè, phải kiểm soát lệnh ghi value bằng version/fencing token hoặc cơ chế xác minh thời điểm công bố phù hợp. Tăng lease timeout cũng chỉ giảm xác suất, trừ khi có giới hạn thời gian thực sự được bảo đảm cho toàn bộ luồng.

Đặc biệt, **một distributed lock không tạo giao dịch nguyên tử với database**. Lock giúp phối hợp ai đang làm công việc, nhưng không tự quyết định dữ liệu lấy từ replica cũ có được phép ghi hay không.

## 10. Single-flight, mutex, distributed lock và version khác nhau ở đâu?

| Mục tiêu | Cơ chế phù hợp để cân nhắc | Phạm vi và giới hạn |
| --- | --- | --- |
| Giảm load trùng khi cùng key miss trong một tiến trình | Caffeine atomic loader, single-flight local | Không phối hợp các JVM khác |
| Giảm load trùng từ nhiều instance | Phối hợp loader phân tán, distributed lease hoặc một tầng loader dùng chung | Có thời gian chờ, failover, lease expiry |
| Ngăn bản sao cũ được SET sau dữ liệu mới | Generation, monotonic version và conditional publish | Phải giữ phiên bản nhất quán ở nơi có thẩm quyền |
| Bảo đảm thao tác nghiệp vụ không phá bất biến | Transaction, conditional update, lock ở nguồn sở hữu | Cache không được coi là bộ ra quyết định |
| Giảm các đợt miss khi nhiều key hết hạn gần nhau | TTL jitter, refresh chủ động | Không giải quyết hàng trăm request cùng miss **một** key |
| Giới hạn tải khi cache không sẵn sàng | Timeout, circuit breaker, rate limit, bulkhead | Tối ưu availability, không thay đổi bản chất dữ liệu |

Không có một **“khóa tốt nhất”** cho mọi trường hợp. Cần nêu rõ mục tiêu: **tiết kiệm truy vấn trùng, bảo vệ độ mới hay giữ bất biến nghiệp vụ**. Một hệ thống có thể cần nhiều cơ chế phối hợp vì mỗi cơ chế bảo vệ một lớp khác nhau.

## 11. Invalidation cạnh tranh với loader: atomic load chưa đủ bảo đảm freshness

Một cache có atomic get-or-load trong một JVM không có nghĩa cơ sở dữ liệu, Redis và mọi sự kiện invalidation cùng nằm trong khóa đó.

Giả sử:

1. Loader ở instance A bắt đầu nạp key K và đọc **v1** từ nguồn.
2. Giao dịch ghi ở instance B commit **v2** trong nguồn chuẩn.
3. B xóa Redis K và phát sự kiện invalidation.
4. A đang xử lý kết quả v1; tùy đường đọc/cache và thứ tự sự kiện, kết quả cũ vẫn có thể được công bố hoặc được trả cho request đã bắt đầu trước khi ghi.
5. Nếu nơi lưu cache dùng `SET` vô điều kiện sau khi invalidation đã có hiệu lực, K có thể **sống lại với v1**.

~~~mermaid
sequenceDiagram
    autonumber
    participant A as Loader A
    participant D as Nguồn chuẩn
    participant B as Writer B
    participant R as Redis cache
    A->>R: GET K
    R-->>A: MISS
    A->>D: Đọc K
    D-->>A: v1
    B->>D: UPDATE K thành v2
    D-->>B: COMMIT
    B->>R: DEL K (invalidation)
    A->>R: SET K = v1, EX 90
    Note over R: v1 sống lại sau DEL
~~~

**Điểm mấu chốt là phạm vi đồng bộ.** Nếu cùng một local cache có thao tác `get(key, loader)` và `invalidate(key)` được provider phối hợp theo key, một số thứ tự có thể được tuần tự hóa trong cache đó. Nhưng **DB commit ở B, event bất đồng bộ, Redis và cache local ở A** không tự dùng chung cùng một critical section.

Muốn bảo vệ độ mới tại lúc ghi cache, có thể cân nhắc:

- **Version/generation trong key:** đọc phiên bản hiện hành có thẩm quyền rồi truy cập key tương ứng; phiên bản cũ không còn được chọn làm giá trị hiện hành. Cần quy trình cập nhật phiên bản và dọn key cũ.
- **Conditional publish:** chỉ chấp nhận giá trị khi version của nó không thấp hơn giá trị/epoch đã được biết ở tầng cache; phải thực hiện phần kiểm tra và ghi một cách nguyên tử.
- **Đọc lại hoặc xác nhận phiên bản từ nguồn:** phù hợp khi giá trị phải đủ mới; cần tính thêm chi phí/độ trễ và race giữa xác nhận với SET.
- **Giảm/loại bỏ cache ở đường quyết định:** khi hậu quả của việc đọc cũ quá cao, thực hiện lệnh có điều kiện tại nguồn chuẩn.

Chỉ gắn trường `version` vào payload **không tự ngăn** một loader v1 đến muộn ghi đè payload v2. Đường ghi cache phải thực sự sử dụng version để ra quyết định.

## 12. Chứng minh theo phạm vi: “một lần nạp” có nghĩa gì?

Một lời khẳng định như **“key chỉ được load một lần”** cần ít nhất bốn điều kiện:

1. **Theo key nào?** `product:t7:42` khác `product:t7:42:vi-VN`; key thiếu tenant có thể làm sai dữ liệu dù việc nạp được gom tốt.
2. **Trong phạm vi nào?** Một cache instance, một JVM, một cluster Redis, hay tất cả các region?
3. **Trong khoảng thời gian nào?** Một giai đoạn miss đồng thời, một TTL, hay toàn vòng đời? TTL/eviction/invalidation có thể tạo miss mới.
4. **Trong điều kiện lỗi nào?** Loader ném exception, trả null, timeout, lease hết hạn, instance restart hoặc đọc từ replica đang lag?

Một cam kết thực tế hơn:

> “Khi nhiều thread trong **cùng một instance Caffeine** cùng gọi `get(K, loader)` trong lúc K chưa có, provider phối hợp việc tính giá trị để tránh các lượt nạp trùng đồng thời cho K, trong phạm vi điều kiện API. Khi lỗi, expiration hoặc chuyển JVM, hệ thống có thể phải nạp lại.”

Đối với dịch vụ phân tán, cam kết phải mô tả rõ lock/lease hoặc loader trung tâm; không nên dùng từ “exactly once” cho việc thực thi I/O bên ngoài khi có retry và crash nếu chưa có cơ chế bảo đảm thực sự. Thực tế thường hướng tới **at-most-one active loader trong một khoảng phối hợp**, hoặc **giảm số load trùng theo best effort**, cùng idempotency cho side effect nếu có.

**Loader nên không có tác dụng phụ nghiệp vụ**. Nếu loader ngoài việc đọc còn trừ tiền, gửi email hoặc đặt hàng, mọi retry, cache miss hay khởi động lại có thể nhân các side effect. Đặt lệnh thay đổi nghiệp vụ ở đường command có idempotency/giao dịch phù hợp; cache loader ưu tiên là thao tác đọc và chuyển đổi dữ liệu.

## 13. Khi loader thất bại: xử lý exception, timeout và quá tải

Atomic loading có thể làm nhiều caller **cùng chờ** một lần tải. Điều này tiết kiệm nguồn nhưng cũng làm nhóm caller phụ thuộc vào một loader chậm.

| Tình huống | Hệ quả có thể có | Chính sách cần định nghĩa |
| --- | --- | --- |
| Loader timeout | Các request chờ cùng gặp độ trễ hoặc lỗi | Timeout hợp lý, giới hạn chờ, retry có kiểm soát |
| Loader ném exception | Không có value mới hợp lệ; các lượt sau có thể lại miss | Không cache lỗi 500 như dữ liệu thật; circuit breaker/backoff |
| Nguồn trả “không tìm thấy” | Những lần đọc cùng key vắng mặt tiếp tục truy vấn nguồn | Negative caching ngắn nếu phù hợp, phân biệt 404 với lỗi tạm thời |
| Cache hết TTL ngay giữa traffic cao | Nhiều request cùng miss | Single-flight, jitter giữa key, refresh hoặc stale fallback theo policy |
| Lock holder chết | Những request khác không được chờ vô hạn | Lease/timeouts, recovery, quan sát lock |
| Cache/Redis không kết nối được | Nhiều instance cùng fallback về DB | Giới hạn tải, timeout ngắn, lựa chọn fail-open/fail-closed theo dữ liệu |
| Kết quả đọc nguồn bị lỗi thời | Có thể đưa bản sao sai vào cache | Version/conditional publish hoặc nguồn có bảo đảm freshness |

Nếu dùng **stale-while-revalidate**, ứng dụng có thể tạm trả giá trị cũ được chấp nhận trong cửa sổ rõ ràng và chỉ một luồng làm mới. Cách này cải thiện độ trễ khi loader chậm, nhưng **không phù hợp với quyết định bắt buộc thấy dữ liệu hiện hành** nếu không có cơ chế bảo đảm bổ sung.

Không nên vô tình tạo **negative-cache vô thời hạn** khi loader trả null hoặc exception. Nếu có kết quả “không tồn tại” thật, gói nó vào kiểu value rõ nghĩa, đặt TTL riêng và vô hiệu hóa khi bản ghi được tạo.

## 14. Đo atomic loading bằng số liệu vận hành

Không thể kết luận loader được phối hợp tốt chỉ từ **hit rate**. Hit rate không cho biết có bao nhiêu request cùng tải nguồn trong một đợt miss.

| Nhóm đo | Chỉ số | Ý nghĩa |
| --- | --- | --- |
| Cache | Hit/miss theo cache name, key group, tier | Tần suất vào đường miss |
| Loader | **Loader invocations/giây**, in-flight loads, duration p95/p99 | Đang nạp bao nhiêu lần, có đỉnh song song không |
| Coalescing | Số caller dùng lại một loader; số duplicate loads tránh được | Đo lợi ích của single-flight |
| Nguồn chuẩn | Source QPS, connection pool, latency, timeout | Cơ chế có thực sự bảo vệ DB/API nguồn? |
| Lock | Acquire success/failure, wait duration, lease expiry, owner mismatch | Kiểm tra rủi ro và chi phí distributed coordination |
| Độ mới | Cache version, stale-read rate, invalidation lag | Phát hiện bản sao cũ dù load đã được gom |
| Bộ nhớ | Cache size/weight, eviction, TTL-expiration | Miss có đến từ thiếu dung lượng hoặc TTL quá ngắn? |
| Người dùng | API p50/p95/p99 latency, error rate | Gom loader có giúp trải nghiệm hay gây chờ lâu? |

Một chỉ số chẩn đoán hữu ích có thể tự định nghĩa:

\[
\text{Load amplification} =
\frac{\text{số lần gọi nguồn thực tế cho một key trong một đợt miss}}
{\text{số lần nạp cần thiết về mặt logic}}
\]

Nếu 100 request cùng miss một key và cùng tải DB, load amplification có thể gần **100**; nếu chúng thực sự cùng dùng một lần load, nó gần **1** trong đợt đó. Cần định nghĩa đúng **đợt miss** và key; số lần tải cần thiết không nhất thiết luôn là một nếu nguồn thay đổi, lần tải lỗi hoặc có yêu cầu độ mới khác nhau.

### Ví dụ tính tải

Giả sử key K vừa hết hạn, **200 request** đến trong 100 ms, mỗi lượt truy vấn DB mất 80 ms. Với `get → load → put` không phối hợp, nhiều request có thể cùng mở truy vấn trước khi cache được điền. Trong tình huống xấu, số truy vấn DB của một đợt có thể tiến gần 200. Với single-flight trong một JVM, các request cùng đi qua một instance có cơ hội dùng chung một lượt load; nếu có **8 instance**, vẫn có thể tồn tại tới một số lượt load riêng ở từng instance khi mọi cache cục bộ đều miss. Đây là **mô hình minh họa**, số đo thực tế phụ thuộc cách cân bằng tải, provider và nguồn đọc.

Sự cải thiện cũng có đánh đổi: những request đang đợi loader đầu tiên có thể cùng bị chậm nếu loader đó bị treo. Đo **thời gian chờ của follower** bên cạnh số truy vấn tiết kiệm được.

## 15. Kiểm thử cạnh tranh có thể tái hiện

Kiểm thử tuần tự `get(K)` hai lần chỉ chứng minh lượt thứ hai có thể hit; nó **không kiểm tra** hai luồng cùng đi vào đường miss. Cần chủ động điều khiển lịch chạy bằng barrier/latch, fake repository hoặc môi trường tích hợp.

### Kịch bản A — Thread-safe nhưng load trùng

1. Khởi tạo cache rỗng và fake loader đếm số lần gọi.
2. Cho A và B cùng gọi mẫu `getIfPresent → load → put`, đồng bộ để cả hai đều nhận miss trước khi được phép load.
3. Mở barrier, cho cả hai gọi loader rồi đặt kết quả.
4. Xác minh có thể thấy **hai lần load**, dù cache cuối cùng chỉ chứa một entry.

### Kịch bản B — Atomic load theo key trong Caffeine

1. Tạo cùng một Caffeine cache instance với `get(K, loader)`; fake loader tạm dừng khi bắt đầu.
2. Khởi chạy nhiều request đọc **cùng K** trong một JVM.
3. Giữ loader ở barrier để những request còn lại có cơ hội đi vào và chờ.
4. Thả loader, xác minh các caller nhận giá trị mong đợi và số lần gọi loader cho đợt miss phù hợp với ngữ nghĩa atomic load.
5. Lặp lại với **hai key khác nhau** để kiểm tra xử lý các key độc lập không bị khóa toàn cục một cách không cần thiết.

### Kịch bản C — Lỗi và null

1. Loader lần đầu ném exception; xác minh không có value hợp lệ được cache.
2. Gọi lại và cho loader trả dữ liệu tốt; xác minh có cơ chế retry được phép và không cache một lỗi tạm thời như một bản ghi thật.
3. Thử loader trả null và xem cache provider có lưu entry hay không; nếu cần negative caching, kiểm tra kiểu đại diện và TTL riêng.

### Kịch bản D — Nhiều JVM cùng miss Redis

1. Chạy ít nhất hai instance cùng tra một key Redis đang trống.
2. Đồng bộ để cả hai thấy miss trước khi loader chạy.
3. Quan sát nếu chỉ dùng Caffeine local coalescing, cả hai instance vẫn có thể gọi nguồn.
4. Nếu thêm distributed lease, kiểm tra retry, chờ, lấy lock rồi **đọc lại cache**, xử lý timeout và giải phóng đúng token.

### Kịch bản E — Lease hết hạn và loader lỗi thời

1. A lấy lease và đọc v1, tạm dừng quá thời hạn lease.
2. Nguồn commit v2; B lấy lease mới, tải và SET v2.
3. Cho A tiếp tục. Nếu A SET v1 vô điều kiện, xác minh có thể ghi đè phiên bản mới.
4. Bổ sung cơ chế conditional publish/generation; kiểm tra A bị từ chối ghi v1, đồng thời không xóa nhầm lease của B.

### Kịch bản F — Invalidation đồng thời

1. Cho một loader đọc v1 rồi tạm dừng trước lệnh SET ở đường cache-aside phân tán.
2. Writer commit v2 và xóa cache.
3. Thả loader cũ để SET v1; quan sát stale resurrection nếu thiếu bảo vệ phiên bản.
4. Kiểm thử phiên bản có điều kiện hoặc đường đọc nguồn đủ mới để chứng minh hành vi mong muốn.

Các bài test phải quan sát **số lần nguồn bị gọi, kết quả trả cho caller, phiên bản cuối trong cache và các lần retry/timeout**. Chỉ kiểm tra rằng ứng dụng không ném exception là chưa đủ.

## 16. Tình huống thực hành: sản phẩm nóng trên tám instance Spring Boot

Một API danh mục có **8 instance Spring Boot**, mỗi instance dùng **Caffeine L1**, và toàn cụm dùng **Redis L2**. Một sản phẩm K rất nóng; khi key Redis hết hạn, nhiều yêu cầu đồng thời tới các node.

### Trạng thái ban đầu

- Mỗi instance dùng `getIfPresent → Redis GET → DB load → put` bằng những thao tác riêng.
- Redis có TTL cố định 120 giây; nhiều key được warm-up gần nhau nên có làn sóng miss.
- Caffeine có `maximumSize` và TTL nhưng không phải mọi node đều có bản sao K.
- DB có p99 tăng khi nhiều request cùng truy vấn một key.

### Kế hoạch xử lý theo tầng

1. **Đo gốc vấn đề:** số lần DB load cho cùng key trong một đợt miss, số request chờ, tốc độ miss Redis và API p99. Phân biệt stampede cùng key với nhiều key hết hạn đồng loạt.
2. **Điều phối trong JVM:** thay chuỗi `getIfPresent + load + put` của L1 bằng API nạp nguyên tử phù hợp ở Caffeine. Nếu dùng Spring Cache, kiểm tra `sync = true` với chính cache manager đang chạy.
3. **Đánh giá giữa các node:** nếu vẫn có nhiều DB load từ 8 instance, cân nhắc distributed coordination ở Redis hoặc một loader tập trung. Không dùng khóa toàn cục cho toàn bộ catalog.
4. **Bảo vệ khi lỗi:** đặt timeout cho nguồn, giới hạn số request chờ/được thử lại, có thể trả bản sao cũ theo chính sách nếu nghiệp vụ cho phép.
5. **Bảo vệ độ mới:** sau khi cập nhật sản phẩm, invalidation cần có phạm vi L1/L2 đúng. Loader từ replica cũ hoặc lease đã hết hạn không được phép ghi đè phiên bản mới nếu nghiệp vụ đòi hỏi mức nhất quán đó.
6. **Giảm đồng bộ giữa nhiều key:** thêm TTL jitter cho các key thường được tạo hàng loạt; biết rằng jitter không thay thế single-flight của một hot key.
7. **Đo lại:** so sánh source QPS, load amplification, p99, lock wait, TTL/eviction và stale-read count trước/sau với cùng workload.

Mục tiêu không phải đạt “zero load” mà là **mỗi lần miss hợp lệ tạo số lượt nạp có thể kiểm soát**, trong khi dữ liệu đúng theo cam kết và hệ thống vẫn phục hồi được khi loader/cache có lỗi.

### Hợp đồng thiết kế minh họa

~~~yaml
# Mô tả kiến trúc, không phải file cấu hình Spring chạy trực tiếp
cache: product-by-id
sourceOfTruth: product-service
keyDimensions: [tenantId, productId, locale, schemaVersion]
localCache:
  technology: caffeine
  loadMode: atomic-per-key-within-JVM
  capacity: bounded
  ttl: business-specific
sharedCache:
  technology: redis
  atomicCommands: true
  readLoadWriteTransaction: false
  stampedeControl: distributed-coordination-if-needed
  lock:
    scope: per-key
    lease: bounded
    release: compare-token-and-delete
freshness:
  invalidation: after-source-commit
  staleWritePrevention: generation-or-conditional-publish-if-required
observability:
  - loader-invocations
  - concurrent-loads-per-key
  - source-qps
  - lock-wait-p99
  - stale-read-rate
  - request-p99
~~~

## 17. Bộ câu hỏi kiểm tra hiểu bài

1. Vì sao `ConcurrentHashMap.get` và `put` đều thread-safe nhưng hai request vẫn có thể cùng gọi DB?
2. `putIfAbsent(key, expensiveLoad())` có ngăn loader chạy trùng không? Tại sao?
3. Sự khác nhau giữa `Caffeine.getIfPresent + put` và `Caffeine.get(key, mappingFunction)` nằm ở ranh giới nào?
4. Vì sao atomic loading trong một Caffeine instance vẫn có thể tạo nhiều DB load khi triển khai tám JVM?
5. Tại sao sau khi lấy lock theo key, loader cần **kiểm tra lại cache**?
6. Một global mutex có thể tránh load trùng nhưng gây ra vấn đề hiệu năng gì?
7. Tại sao `SET lockKey token NX PX ...` phải đi kèm release theo token? Nếu lease hết hạn giữa chừng, điều gì có thể xảy ra với dữ liệu được SET?
8. Điều gì khác nhau giữa “không nạp trùng” và “không ghi đè phiên bản mới bằng dữ liệu cũ”?
9. Một hệ thống dùng `@Cacheable(sync = true)` có thể khẳng định tất cả instance chỉ gọi nguồn một lần không? Cần kiểm tra điều gì ở provider?
10. Khi loader lỗi và nhiều follower đang chờ, hệ thống cần cân bằng những chỉ số nào?
11. Những chỉ số nào giúp phân biệt cache stampede trên một key với làn sóng TTL hết hạn của nhiều key?
12. Hãy thiết kế bài kiểm thử A đọc v1, B commit v2 và invalidation, rồi A SET v1. Một cơ chế version nào có thể từ chối lần SET cũ?

## 18. Nguyên tắc cần giữ khi thiết kế concurrency cho cache

**An toàn luồng bảo vệ thao tác và cấu trúc dữ liệu theo hợp đồng API. Tính nguyên tử của luồng nạp bảo vệ quy trình miss → load → publish trong một phạm vi được xác định. Tính đúng đắn của toàn tuyến còn phụ thuộc vào nguồn chuẩn, phiên bản, transaction, invalidation và các instance khác.**

Trong một JVM, ưu tiên các API được thiết kế cho atomic loading như **Caffeine `Cache.get(key, loader)`** hoặc cơ chế Spring Cache **`@Cacheable(sync = true)`** khi backend hỗ trợ và yêu cầu phù hợp. Với Redis phân tán, phân biệt lệnh atomic với workflow nhiều bước; nếu cần phối hợp loader, thiết kế lock/lease có timeout, kiểm tra lại cache, giải phóng đúng chủ sở hữu và cơ chế ngăn stale write khi độ mới quan trọng.

Cuối cùng, **không để một cache loader thay thế transaction của nghiệp vụ**. Cache tốt là cache giảm số lượt đọc nguồn, không gây nạp trùng hoặc đỉnh tải không cần thiết, vẫn giữ TTL/eviction trong ngân sách dung lượng, và không làm sai quyết định khi dữ liệu thay đổi. Hãy kiểm chứng bằng các timeline cạnh tranh, bài test điều phối đồng thời và metric vận hành thay vì chỉ nhìn việc từng lời gọi `get`/`put` “chạy an toàn”.
