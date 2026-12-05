# Khởi tạo Cache và thao tác get, put, invalidate

> **Module:** DATA_CACHING · **Chương:** Caffeine
>
> **Caffeine** là thư viện cache trong bộ nhớ JVM. Ba nhóm thao tác quan trọng nhất khi bắt đầu là **get** (tìm hoặc nạp giá trị), **put** (đưa giá trị vào cache) và **invalidate** (làm mất hiệu lực một hay nhiều entry). Nắm được những thao tác này giúp xây đường **cache-aside** để giảm độ trễ và số lượt gọi database/API nguồn. Tuy nhiên, cache chỉ là bản sao: việc chọn key, TTL, dung lượng, thời điểm xóa và xử lý đồng thời vẫn quyết định tính đúng đắn và độ mới của ứng dụng.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Khởi tạo một `Cache<K,V>` bằng `Caffeine.newBuilder()` và chọn `maximumSize`, `expireAfterWrite`, `recordStats`.
2. Phân biệt `getIfPresent(key)`, `get(key, mappingFunction)`, `getAllPresent(keys)` và một số trường hợp dùng `LoadingCache`.
3. Giải thích kết quả của `put(key,value)` và cách xử lý khi cache key sai scope hoặc value không còn đúng version.
4. Sử dụng `invalidate(key)`, `invalidateAll(keys)` và `invalidateAll()` có chủ đích; hiểu sự khác biệt giữa xóa local cache và sửa database.
5. Xây cache-aside Java đơn giản, kiểm soát NotFound, lỗi nguồn, quyền/tenant, nạp cùng key đồng thời, TTL và eviction.
6. Tích hợp Caffeine vào Spring Cache ở mức căn bản và nhận ra giới hạn proxy/invalidation.
7. Viết test cho hit/miss, put/overwrite, invalidate, TTL, đồng thời và tình huống reader ghi lại giá trị cũ sau writer commit.
8. Theo dõi hit rate, load count, eviction, API latency, DB QPS và stale read trước khi đánh giá cache có hiệu quả hay không.

## 2. Caffeine nằm ở đâu trong kiến trúc cache?

Một request cần đọc `ProductCard` có thể đi qua Caffeine tại pod đang phục vụ:

~~~mermaid
flowchart TD
    A["GET /products/982"] --> B["Xác thực, kiểm tra quyền, chuẩn hóa key"]
    B --> C{"Caffeine cache có dữ liệu hợp lệ?"}
    C -->|"Hit"| D["Trả ProductCard"]
    C -->|"Miss"| E["Đọc DB/API nguồn"]
    E --> F{"Tìm được?"}
    F -->|"Có"| G["put / atomic get loader"]
    G --> D
    F -->|"NotFound"| H["Trả NotFound theo hợp đồng"]
    F -->|"Lỗi"| I["Trả lỗi/fallback có kiểm soát"]
~~~

Caffeine giữ **key và value trong heap JVM** của **một ứng dụng/process**. Một pod A có entry không đồng nghĩa pod B đã có. Khi JVM restart, cache local thường mất; Caffeine không phải kho lưu trữ bền vững, cũng không phải Redis phân tán.

| Thành phần | Vai trò |
| --- | --- |
| DB/API nguồn | Quyết định dữ liệu hiện hành và tính hợp lệ theo nghiệp vụ |
| Caffeine L1 | Giữ bản sao nóng trong một JVM để tránh I/O cho cache hit |
| Cache key | Danh tính ổn định cho một kết quả với đúng tenant/locale/projection |
| TTL | Giới hạn thời gian sống theo policy, không bảo đảm chưa có cập nhật nguồn |
| Eviction | Giới hạn dung lượng, ưu tiên giữ entry có ích |
| Invalidation | Bỏ bản sao khi biết nó không còn được phép phục vụ |

Caffeine thích hợp khi độ trễ hit cần rất thấp và có thể chấp nhận bộ nhớ được sử dụng riêng tại mỗi pod. Nếu cần chia sẻ value giữa pod, có thể dùng Redis L2; dù vậy, **Redis cập nhật không tự xóa Caffeine L1**.

## 3. Thêm thư viện và tạo Cache

Ví dụ Java 17 với Caffeine 3.x. Trong project thực tế, chọn phiên bản dependency phù hợp với Java/Spring và chính sách cập nhật của hệ thống; các đoạn này minh họa API, không chạy build ở bước biên soạn bài.

### 3.1. Dependency tham khảo

Với Maven:

~~~xml
<dependency>
    <groupId>com.github.ben-manes.caffeine</groupId>
    <artifactId>caffeine</artifactId>
    <version>MANAGED_CAFFEINE_VERSION</version>
</dependency>
~~~

Hoặc Gradle:

~~~groovy
implementation("com.github.ben-manes.caffeine:caffeine:" + caffeineVersion)
~~~

`MANAGED_CAFFEINE_VERSION` và `caffeineVersion` là biến/vị trí thay thế cho phiên bản tương thích của dự án, **không phải literal có thể copy độc lập**. Trong Spring Boot dependency management, có thể sử dụng phiên bản được BOM tương thích quản lý.

### 3.2. Tạo cache có TTL và giới hạn số entry

~~~java
// LocalProductCache.java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

public final class LocalProductCache {
    private final Cache<ProductKey, ProductCard> cache =
            Caffeine.newBuilder()
                    .maximumSize(10_000)
                    .expireAfterWrite(Duration.ofMinutes(2))
                    .recordStats()
                    .build();

    public ProductCard getIfPresent(ProductKey key) {
        return cache.getIfPresent(key);
    }

    public void put(ProductKey key, ProductCard card) {
        cache.put(key, card);
    }

    public void invalidate(ProductKey key) {
        cache.invalidate(key);
    }
}
~~~

~~~java
// ProductKey.java
public record ProductKey(long tenantId, long productId, String locale) {}

// ProductCard.java
public record ProductCard(
        long tenantId,
        long productId,
        String locale,
        long dataRevision,
        String displayName
) {}
~~~

Các `public` type trong ví dụ phải được đặt ở file riêng tương ứng khi biên dịch. `ProductKey` là record bất biến để có `equals`/`hashCode` ổn định; `ProductCard` giữ revision của nguồn để hỗ trợ kiểm tra độ mới.

**Đọc cấu hình:**

- `maximumSize(10_000)` là giới hạn xấp xỉ **số entry**, không phải 10.000 byte; eviction có thể thực hiện qua hoạt động maintenance.
- `expireAfterWrite(2 phút)` hết hạn sau một khoảng từ lúc ghi/tải, không tự kéo dài chỉ vì key được đọc nhiều.
- `recordStats()` bật thu thập thống kê cache; nếu không bật, không thể coi số liệu `stats()` là quan sát đầy đủ.
- `build()` tạo cache **manual**: ứng dụng tự quyết định nạp nguồn. Caffeine không biết repository hay database nếu bạn chưa truyền loader.

### 3.3. Cache tồn tại ở phạm vi nào?

Nếu đối tượng `LocalProductCache` được khởi tạo lại cho **mỗi HTTP request**, cache gần như không tái sử dụng. Trong Spring, một bean singleton thường cho phép nhiều request của một JVM dùng cùng cache instance. Nhưng không để cache sống chung với request-scoped mutable state hoặc key sai quyền.

## 4. getIfPresent: chỉ tra cứu, không tự gọi nguồn

~~~java
ProductKey key = new ProductKey(42, 982, "vi");

ProductCard cached = cache.getIfPresent(key);
if (cached != null) {
    return cached;           // Cache hit.
}

// Cache miss: ứng dụng tự xử lý.
ProductCard fromDb = repository.loadCard(key);
return fromDb;
~~~

`getIfPresent` trả value nếu một entry đang hợp lệ và có mặt; nếu không thì trả `null`. Nó **không gọi database**, **không đi qua Redis**, **không tự biết NotFound** và không tự nạp lại giá trị.

Ba tình huống đều có thể dẫn tới `null`:

1. Key chưa bao giờ được cache.
2. Entry đã hết TTL hoặc bị eviction vì thiếu chỗ.
3. Entry đã được gọi `invalidate`.

Do đó `cache.getIfPresent(key) == null` chỉ là **cache miss**, không đủ để kết luận nguồn không tồn tại. Với Caffeine, cache API không lưu null như một value thông thường.

### 4.1. Khi nào nên dùng getIfPresent?

Khi ứng dụng muốn **điều khiển rõ ràng đường nạp**: ví dụ tra Caffeine L1, sau đó Redis L2, cuối cùng database; hoặc cần trả snapshot stale có kiểm soát khi nguồn lỗi. Đường nạp phải có timeout, guard độ mới và logic write-back cache phù hợp.

### 4.2. Khi không nên dùng getIfPresent + put ngây thơ?

~~~java
ProductCard value = cache.getIfPresent(key);
if (value == null) {
    value = repository.loadCard(key);
    cache.put(key, value);
}
return value;
~~~

Đoạn này minh họa cách làm thường gặp nhưng có hai rủi ro: **nhiều thread cùng miss có thể đồng thời gọi nguồn**, và reader có thể ghi lại bản cũ **sau khi writer đã invalidate**. `Cache` của Caffeine thread-safe, nhưng ba bước `getIfPresent → source.load → put` **không phải một transaction nguyên tử với database**.

## 5. Cache.get(key, mappingFunction): nạp khi miss

Thay vì viết thủ công `getIfPresent → repository → put`, một manual Caffeine cache có thể dùng `Cache.get(key, mappingFunction)`:

~~~java
ProductCard card = cache.get(key, missingKey ->
        repository.loadCard(missingKey));
~~~

Theo API của Caffeine, khi entry hợp lệ đã tồn tại thì loader **không được gọi**; khi miss, hàm mapping tạo value cho key đó để đưa vào cache. Đối với các request đồng thời **cùng key trong một cache instance**, việc tính toán theo key được điều phối để không tùy tiện nạp trùng khi một phép tính đang diễn ra. Đây là một cách giảm **cache stampede cục bộ**, không phải distributed lock.

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant C as Caffeine Cache
    participant D as Repository
    A->>C: get(K, loader)
    C-->>A: Miss; A nạp
    B->>C: get(K, loader)
    Note over B,C: B đợi cùng phép nạp K
    A->>D: load(K)
    D-->>A: Card revision 7
    A->>C: Hoàn tất value K
    C-->>A: Card revision 7
    C-->>B: Card revision 7
~~~

### 5.1. Khi loader trả null, ném lỗi hoặc bị chậm

| Kết quả của loader | Điều xảy ra về mặt cache | Ứng dụng cần làm |
| --- | --- | --- |
| Trả value hợp lệ | Caffeine có thể lưu value theo key, TTL và giới hạn dung lượng | Kiểm tra identity, revision, scope trước khi dùng value |
| Trả `null` | Không lưu một value null thành entry | Không nhầm null với lỗi/NotFound; cân nhắc negative caching |
| Ném exception | Không lưu exception như value thành công | Phân loại lỗi, giới hạn retry và bảo đảm API phản hồi đúng |
| Bị chậm/treo | Follower cùng key có thể đợi loader, request thread bị giữ | Timeout ở DB/HTTP client, deadline request, source bulkhead |
| 100 key khác nhau miss | Mỗi key có thể có một phép nạp | Giới hạn tổng concurrent source loads; single-flight không thay thế semaphore |

**Lưu ý:** Caffeine `Cache.get(key, loader)` không có deadline I/O tự động. Chạy một database query mất nhiều giây trong loader vẫn có thể chiếm thread, connection và làm nhiều follower chờ; phải thiết lập timeout tại nơi thực hiện I/O.

### 5.2. Cache.get không có nghĩa mọi kết quả vắng mặt sẽ được ghi

~~~java
ProductCard card = cache.get(key, k ->
        repository.findCard(k).orElse(null));

if (card == null) {
    // Chỉ trả 404 nếu repository xác nhận NotFound.
    // Exception DB phải propagate/được xử lý riêng.
    throw new ProductNotFoundException(key.productId());
}
~~~

Ví dụ giả định `repository.findCard` trả `Optional<ProductCard>` và chỉ `Optional.empty()` khi nguồn xác nhận đối tượng không tồn tại. Nếu source timeout/500, repository phải ném exception, **không** trả `Optional.empty()`. Muốn cache NotFound, cần sentinel/typed value có TTL riêng và key đúng phạm vi; mục 11 sẽ trình bày.

### 5.3. Cache.get và LoadingCache.get khác nhau

~~~java
// Manual Cache: mỗi lời gọi đưa vào hàm mapping.
Cache<ProductKey, ProductCard> manual =
        Caffeine.newBuilder().maximumSize(5000).build();
ProductCard a = manual.get(key, repository::loadCard);

// LoadingCache: loader được khai báo khi khởi tạo.
com.github.benmanes.caffeine.cache.LoadingCache<ProductKey, ProductCard>
        loading = Caffeine.newBuilder()
                .maximumSize(5000)
                .build(repository::loadCard);
ProductCard b = loading.get(key);
~~~

Đây là hai cách tổ chức khác nhau, không nhất thiết dùng đồng thời trong một đường đọc. `LoadingCache` phù hợp khi **mỗi key luôn có một logic nạp cố định**. Manual `Cache.get(key, function)` phù hợp khi logic tải nguồn được điều khiển bởi service và có thể phối hợp thêm L2/fallback. Với cả hai, cần kiểm soát scope, exception, null, TTL và transaction race.

## 6. put(key, value): ghi hoặc thay thế một entry

`Cache.put(key, value)` chủ động lưu value theo key và có thể thay thế entry đang được lưu. Nó **không cập nhật DB** và **không cho biết giao dịch nguồn đã commit**.

~~~java
ProductKey key = new ProductKey(42, 982, "vi");
ProductCard rev7 = new ProductCard(42, 982, "vi", 7, "Sản phẩm A");
ProductCard rev8 = new ProductCard(42, 982, "vi", 8, "Sản phẩm B");

cache.put(key, rev7);
assert cache.getIfPresent(key).dataRevision() == 7;

cache.put(key, rev8); // Thay entry trong cache local.
assert cache.getIfPresent(key).dataRevision() == 8;
~~~

### 6.1. Khi nào cần chủ động put?

- **Cache-aside sau khi DB load:** nạp từ nguồn và lưu lại để lần sau có hit.
- **Warmup chọn lọc:** nạp một số key nóng trước khi người dùng đọc, nhưng phải giới hạn tải.
- **Ghi lại value đã được xác minh:** sau DB commit, có thể cache DTO từ nguồn theo quy tắc nhất quán; không cache giá trị từ transaction chưa commit.
- **L1 từ L2:** Redis L2 trả snapshot đúng revision/TTL và L1 được populate theo mốc `sourceObservedAt` đáng tin.

### 6.2. put không có điều kiện có thể ghi lùi phiên bản

~~~text
t0  Reader A đọc source revision 7 (nhưng còn đang xử lý)
t1  Writer B commit revision 8
t2  Writer B invalidate hoặc put revision 8
t3  Reader A put revision 7
t4  Cache get(K) có thể trả revision 7
~~~

Lệnh `put` tự thân **không phải compare-and-set theo revision nguồn**. Nếu một reader chậm viết lại bản cũ, value mới có thể bị thay thế. Có thể bổ sung revision/epoch và kiểm tra điều kiện nguyên tử theo giao thức nghiệp vụ; hoặc chấp nhận stale có giới hạn bằng TTL/invalidation nếu phù hợp. Mức nhất quán mạnh hơn phải được bảo vệ tại nguồn.

### 6.3. Tránh lưu value sai key

~~~java
static void verifyCard(ProductKey key, ProductCard value) {
    if (value.tenantId() != key.tenantId()
            || value.productId() != key.productId()
            || !value.locale().equals(key.locale())) {
        throw new IllegalArgumentException("Mismatched cache value");
    }
}

verifyCard(key, card);
cache.put(key, card);
~~~

Nếu key bỏ tenant, locale, projection hoặc quyền ảnh hưởng value, cache có thể làm lộ dữ liệu chéo scope ngay cả khi `put` hoạt động đúng theo API. Kiểm tra quyền tại mỗi lượt đọc, không chỉ khi miss.

### 6.4. put sau expire và estimatedSize

`put` có thể bắt đầu lại TTL theo `expireAfterWrite`. Entry cũ hết hạn vẫn có thể được giữ trong các cấu trúc bên trong cho tới khi maintenance diễn ra; do đó `estimatedSize()` **không phải phép đếm chính xác số entry còn hợp lệ ở từng nanosecond**. Nếu muốn cưỡng bức maintenance trong kiểm thử hay một hoạt động chẩn đoán, Caffeine có `cleanUp()`, nhưng không nên chạy nó sau mỗi GET/PUT trong production.

## 7. invalidate: chủ động loại một entry khỏi cache local

~~~java
ProductKey key = new ProductKey(42, 982, "vi");
cache.put(key, rev7);
cache.invalidate(key);

assert cache.getIfPresent(key) == null;
~~~

`invalidate(key)` loại mapping **tại cache instance được gọi**. Lần đọc sau sẽ miss và phải đi đường nạp theo chính sách. Nó không xóa bản ghi database, không tự gửi event tới Redis và không tự vô hiệu hóa Caffeine ở các pod khác.

### 7.1. Các biến thể invalidate

~~~java
cache.invalidate(keyA);                 // Xóa một key.
cache.invalidateAll(java.util.List.of(
        keyA, keyB, keyC));             // Xóa một tập key.
cache.invalidateAll();                 // Xóa tất cả entries trong cache này.
~~~

`invalidateAll()` có thể rất tốn kém về mặt **cache miss sau đó**: nếu xóa 100.000 key nóng cùng lúc, database/API nguồn có thể nhận một burst lớn. Khi có thể xác định key phụ thuộc, ưu tiên invalidation chọn lọc hoặc version/epoch theo nhóm với kế hoạch xử lý cold-start.

### 7.2. invalidate sau nguồn commit

~~~mermaid
sequenceDiagram
    participant W as Write Service
    participant D as DB Primary
    participant C as Caffeine
    participant R as Reader
    W->>D: BEGIN; UPDATE; COMMIT
    D-->>W: Commit OK
    W->>C: invalidate(K)
    R->>C: get(K)
    C-->>R: miss
    R->>D: load(K)
    D-->>R: Revision mới
~~~

Thứ tự này giúp tránh cache giữ value cũ sau một commit thành công trong trường hợp đơn giản. Nhưng **DB commit và invalidate không có một transaction nguyên tử chung**: process có thể crash giữa hai bước, event invalidation có thể mất, hoặc reader đã đọc revision cũ trước đó rồi `put` lại sau lần xóa. Cần xác định ngân sách stale, TTL dự phòng và khi cần thì dùng outbox/revision fence.

### 7.3. Đọc trong một request giao dịch

Không dùng `invalidate` như cơ chế khóa dữ liệu hay rollback. Nếu writer cập nhật một số tiền nhưng DB transaction rollback, một `put` trước commit đã có thể phát tán trạng thái sai. Nếu delete chỉ mới chạy trước commit, reader có thể nạp snapshot cũ vào cache. Hợp đồng đúng phải xác định **nguồn và mốc commit**; cache là một thành phần ngoại vi.

## 8. Một service cache-aside tự chứa với get, put, invalidate

Phần này ghép ba thao tác thành một class có hợp đồng rõ: repository đọc dữ liệu có thẩm quyền, cache giữ một bản sao cục bộ, trường hợp NotFound được biểu diễn bằng `Optional` và **không bị lưu như null**.

~~~java
// ProductRepository.java
import java.util.Optional;

public interface ProductRepository {
    Optional<ProductCard> findCard(ProductKey key);

    // Trả revision/DTO sau khi commit thành công theo contract.
    ProductCard updateTitleAndCommit(ProductKey key, String title);
}
~~~

~~~java
// CaffeineProductService.java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.Optional;

public final class CaffeineProductService {
    private final ProductRepository repository;
    private final Cache<ProductKey, ProductCard> cards;

    public CaffeineProductService(ProductRepository repository) {
        this.repository = repository;
        this.cards = Caffeine.newBuilder()
                .maximumSize(10_000)
                .expireAfterWrite(Duration.ofMinutes(2))
                .recordStats()
                .build();
    }

    public Optional<ProductCard> find(ProductKey key) {
        validateKey(key);
        // Phải kiểm tra authorization ngoài method này
        // trước khi trả cache hit.
        ProductCard value = cards.get(key, k ->
                repository.findCard(k)
                        .map(card -> {
                            verifyIdentity(k, card);
                            return card;
                        })
                        .orElse(null));
        return Optional.ofNullable(value);
    }

    public void warmOne(ProductKey key) {
        validateKey(key);
        repository.findCard(key).ifPresent(value -> {
            verifyIdentity(key, value);
            cards.put(key, value);
        });
    }

    public ProductCard renameAndCommit(ProductKey key, String title) {
        validateKey(key);
        // Repository có trách nhiệm hoàn tất DB commit
        // trước khi method trả kết quả thành công.
        ProductCard saved = repository.updateTitleAndCommit(key, title);
        cards.invalidate(key); // Chỉ local JVM.
        return saved;
    }

    public void invalidateAllCards() {
        cards.invalidateAll();
    }

    public com.github.benmanes.caffeine.cache.stats.CacheStats stats() {
        return cards.stats();
    }

    private static void validateKey(ProductKey key) {
        if (key == null
                || key.tenantId() <= 0
                || key.productId() <= 0
                || key.locale() == null
                || key.locale().isBlank()) {
            throw new IllegalArgumentException("Invalid product key");
        }
    }

    private static void verifyIdentity(ProductKey key, ProductCard card) {
        if (card.tenantId() != key.tenantId()
                || card.productId() != key.productId()
                || !key.locale().equals(card.locale())) {
            throw new IllegalStateException("Mismatched source identity");
        }
    }
}
~~~

**Đây là mẫu học tập, không phải service production hoàn chỉnh.** Hai đường `find` và `warmOne` đều kiểm tra identity trước khi cache value Found. Tuy nhiên vẫn phải bổ sung authorization cho mỗi request, transaction boundary tại repository, xử lý exception, TTL theo loại value, giới hạn tải nguồn và invalidation đa pod.

### 8.1. Vì sao dùng invalidate thay vì put bản vừa cập nhật?

Sau commit, có thể chọn:

- **Invalidate:** xóa bản cũ, lần đọc sau tự nạp lại snapshot từ nguồn. Đơn giản nếu DTO/cache projection có thể bị ảnh hưởng bởi các dependency khác.
- **Put bản vừa commit:** giảm cache miss ngay sau ghi nếu DTO sau commit thực sự là bản đầy đủ, đúng scope và revision. Nhưng có race: request khác có thể `put` bản cũ sau đó.

Với dữ liệu ít thay đổi và projection rõ, hai cách đều có thể dùng theo hợp đồng. Không coi `put` sau commit là bảo đảm linearizable với mọi reader.

### 8.2. Nếu có nhiều locale/projection

`renameAndCommit` ở ví dụ chỉ invalidate **một key theo locale đầu vào**. Nhưng thay đổi title có thể ảnh hưởng mọi locale hoặc các cache như search results/catalog summary. Ứng dụng thật cần liệt kê những key dẫn xuất liên quan, invalidation theo group/version hoặc TTL ngắn, thay vì nghĩ xóa một key đã đủ.

### 8.3. Lỗi khi ghi cache

Ghi database là thao tác nguồn, còn cache là tối ưu hóa. Trong hệ thống thật, nếu DB commit thành công mà một invalidate/put phía cache gặp sự cố, không nên báo rằng transaction DB bị rollback khi thực tế đã commit. Cần phân định phản hồi nghiệp vụ, ghi metric, retry/outbox và kiểm tra tính nhất quán. Ví dụ ở trên chỉ làm việc với Caffeine local nên không thể xử lý crash giữa hai bước.

## 9. getAllPresent và thao tác hàng loạt cơ bản

Khi một request cần 20 sản phẩm, việc gọi 20 lần `getIfPresent` trong JVM vẫn rẻ nhưng có thể dùng API chuyên dụng để lấy các entry đang có:

~~~java
java.util.List<ProductKey> keys = java.util.List.of(keyA, keyB, keyC);
java.util.Map<ProductKey, ProductCard> present =
        cache.getAllPresent(keys);

for (ProductKey key : keys) {
    ProductCard card = present.get(key);
    if (card == null) {
        // Key này miss; nạp nguồn theo batch/fallback phù hợp.
    }
}
~~~

`getAllPresent` **không gọi repository** để nạp những key vắng. Nếu input chứa key trùng, hãy định nghĩa rõ mapping trở lại danh sách gốc và giữ thứ tự output bằng cách lặp lại input. Map kết quả chứa các key tìm thấy, không mặc nhiên một entry cho mọi key đầu vào.

### 9.1. putAll và invalidateAll(keys)

~~~java
java.util.Map<ProductKey, ProductCard> fresh = java.util.Map.of(
        keyA, cardA,
        keyB, cardB);
cache.putAll(fresh);

cache.invalidateAll(java.util.List.of(keyA, keyB));
~~~

Trước `putAll`, vẫn cần kiểm tra tất cả value thuộc đúng tenant/scope và đủ mới. Các thao tác multi-key trên Caffeine **không biến nhiều DB reads/commits thành một transaction nhất quán**; việc đọc đồng thời vẫn có thể thấy các entry ở các revision khác nhau.

### 9.2. Đừng để bulk source miss tạo N+1

Nếu 100 key trong batch đều miss, rồi mỗi key tải một câu SQL riêng, database có thể nhận 100 truy vấn. Khi repository hỗ trợ bulk load, nhóm theo tenant/scope, truy vấn nguồn theo batch có giới hạn, ghép kết quả theo ID rồi `putAll` những value đúng. Không ghép row của DB theo thứ tự `IN` vì nguồn không mặc nhiên trả đúng thứ tự input.

## 10. TTL, eviction và dung lượng khi khởi tạo cache

Caffeine builder có nhiều chính sách mà ba thao tác get/put/invalidate cần tuân theo:

| API/config | Ý nghĩa | Lỗi hiểu nhầm thường gặp |
| --- | --- | --- |
| `maximumSize(N)` | Giới hạn số entry xấp xỉ, loại bỏ theo chính sách cache | Tưởng `N` là số byte heap |
| `maximumWeight(W)` + `weigher` | Giới hạn tổng weight logic | Tưởng weight bằng heap bytes chính xác |
| `expireAfterWrite(Duration)` | Entry hết hạn sau write/update | Tưởng mỗi read tự gia hạn |
| `expireAfterAccess(Duration)` | Hạn dựa trên access theo provider | Dữ liệu hot có thể được giữ rất lâu dù nguồn đã đổi |
| `refreshAfterWrite(Duration)` | Với cache loading phù hợp, đánh dấu đủ tuổi để refresh khi được truy cập | Tưởng refresh luôn chạy ngay tại một mốc thời gian dù không có request |
| `recordStats()` | Bật thu thập thống kê | Cho rằng stats luôn có dù chưa bật |
| `invalidate(key)` | Xóa entry hiện có trong cache instance | Tưởng đã xóa DB hoặc mọi pod |
| `cleanUp()` | Thực hiện công việc maintenance pending theo API | Gọi sau mỗi request để ép cache nhanh hơn |

### 10.1. Chọn maximumSize hay maximumWeight

~~~java
Cache<ProductKey, ProductCard> sized =
        Caffeine.newBuilder()
                .maximumSize(20_000)
                .build();
~~~

Nếu value có độ lớn chênh lệch lớn, có thể dùng maximumWeight với weigher:

~~~java
Cache<ProductKey, ProductCard> weighted =
        Caffeine.newBuilder()
                .maximumWeight(1_000_000)
                .weigher((ProductKey k, ProductCard v) ->
                        Math.max(1, v.displayName().length()))
                .build();
~~~

Weight ở ví dụ được tính theo **độ dài chuỗi displayName**, không phải số byte bộ nhớ. `maximumWeight(1_000_000)` là một giới hạn đơn vị logic của `weigher`; heap thực còn có key, value, metadata, object headers và các trường khác. Không kết hợp `maximumSize` và `maximumWeight` cho cùng policy nếu API không cho phép; chọn một cơ chế bound phù hợp.

### 10.2. TTL không tự làm dữ liệu mới

~~~text
09:00  DB rev 7; cache.put(K, rev 7), TTL 120s
09:01  Writer commit DB rev 8
09:01  Cache vẫn có thể trả rev 7 nếu chưa invalidate
09:02  Entry hết hạn theo policy, request sau có thể nạp mới
~~~

TTL giới hạn **tuổi entry** khi không có ghi mới, nhưng nếu loader đọc replica trễ hoặc writer invalidation thất bại, việc nạp lại có thể vẫn trả revision cũ. Với dữ liệu nhạy, cần thêm revision/fencing hoặc đọc nguồn đúng mức nhất quán.

### 10.3. Eviction trước TTL là bình thường

Cache có thể bỏ entry sớm khi vượt dung lượng; khi đó `getIfPresent` trả miss dù `expireAfterWrite` chưa đến hạn. Đây là hành vi bình thường. Một workload có hàng triệu key hiếm được đọc có thể khiến entry hot bị eviction liên tục (cache pollution). Đo hit ratio theo cache name, tỷ lệ eviction/expiration, working set và heap/GC để chọn capacity thay vì tăng TTL vô hạn.

## 11. Null, NotFound và negative caching

Một nguồn trả “không có sản phẩm” không giống cache không có entry. Caffeine `Cache<K,V>` được thiết kế cho các key/value không null; `cache.getIfPresent(key) == null` là **cache miss**, còn loader `get(key, mapping)` trả null sẽ không tạo entry positive.

Với ID không tồn tại được hỏi lặp lại, một hệ thống có thể cần **negative caching**. Cách rõ ràng là lưu trạng thái được gắn kiểu:

~~~java
// LookupResult.java
public sealed interface LookupResult<T>
        permits LookupResult.Found, LookupResult.Missing {
    record Found<T>(T value) implements LookupResult<T> {}
    record Missing<T>() implements LookupResult<T> {}
}
~~~

~~~java
Cache<ProductKey, LookupResult<ProductCard>> lookupCache =
        Caffeine.newBuilder()
                .maximumSize(10_000)
                // TTL chung ở ví dụ, kể cả Found và Missing.
                .expireAfterWrite(Duration.ofSeconds(15))
                .build();

LookupResult<ProductCard> result = lookupCache.get(key, k ->
        repository.findCard(k)
                .<LookupResult<ProductCard>>map(LookupResult.Found::new)
                .orElseGet(LookupResult.Missing::new));
~~~

**Điều kiện quan trọng:** `repository.findCard` chỉ trả `Optional.empty()` khi nguồn **có thẩm quyền xác nhận** key không tồn tại. Nếu DB timeout, 500, connection failure hoặc bản đọc từ replica chưa bắt kịp, nó phải ném lỗi/đánh dấu không xác định, **không chuyển thành Missing**.

Đoạn code trên áp TTL **15 giây cho cả kết quả dương lẫn âm** để đơn giản; production thường muốn negative TTL **ngắn hơn** positive TTL vì một ID có thể được CREATE ngay sau khi bị hỏi. Có thể dùng hai cache riêng, hoặc một chính sách expiry theo value khi provider hỗ trợ. Khi CREATE thành công phải invalidate negative entry, tránh khách hàng tiếp tục nhận 404 cũ.

### 11.1. Một request không hợp lệ không nên được cache âm vô hạn

Nếu bot gửi hàng triệu ID ngẫu nhiên đúng kiểu nhưng không tồn tại, ghi một `Missing` cho mỗi ID có thể làm cache đầy các entry **không bao giờ được hỏi lần hai**. Thêm validation, rate limiting, capacity bound, admission policy và đo negative hit ratio. Với input sai định dạng, từ chối trước cache/DB thay vì cache một chuỗi bất kỳ.

### 11.2. Tránh cache quyết định quyền thành NotFound dùng chung

API có thể trả 404 thay cho 403 để che giấu tài nguyên. Không vì vậy mà lưu `Missing` theo một key chung cho mọi principal: người có quyền có thể bị trả nhầm 404, hoặc ngược lại cache Found làm lộ dữ liệu. Kiểm tra authorization ở mọi request, xác định đúng scope cache, và với tài nguyên nhạy cảm cân nhắc không cache các quyết định quyền.

## 12. Concurrency: Caffeine bảo vệ map, không bảo vệ mọi giao dịch

Caffeine quản lý cấu trúc cache an toàn cho các lời gọi đồng thời. Nhưng **cache coherence với DB** là bài toán riêng.

### 12.1. Stampede khi dùng getIfPresent + put

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant C as Caffeine
    participant D as DB
    A->>C: getIfPresent(K)
    C-->>A: miss
    B->>C: getIfPresent(K)
    C-->>B: miss
    A->>D: SELECT K
    B->>D: SELECT K
    D-->>A: rev 7
    D-->>B: rev 7
    A->>C: put(K, rev 7)
    B->>C: put(K, rev 7)
~~~

Với một key hot, số lần DB load có thể tăng mạnh nếu nhiều request đến đúng cửa sổ miss. `cache.get(key, loader)` giúp phối hợp cùng key tại một JVM, nhưng khi có 50 pod, **mỗi pod vẫn có cache/leader riêng**. Nếu nguồn không chịu nổi, cần source bulkhead, TTL jitter cho nhiều key và có thể coordination phân tán theo hot key nếu đo được lợi ích.

### 12.2. Invalidate không phải hàng rào chống ghi cũ

~~~mermaid
sequenceDiagram
    participant R as Reader
    participant D as DB
    participant W as Writer
    participant C as Caffeine
    R->>C: getIfPresent(K) -> miss
    R->>D: SELECT K
    D-->>R: rev 7
    W->>D: COMMIT rev 8
    W->>C: invalidate(K)
    R->>C: put(K, rev 7)
    Note over C: Cache được nạp lại bằng snapshot cũ
~~~

Có thể giảm rủi ro bằng cách dùng source revision, epoch/versioned key hoặc điều kiện ghi nguyên tử phù hợp với metadata đã biết. Ví dụ `cache.asMap().compute(key, ...)` hỗ trợ thao tác nguyên tử **trên map local** khi cần so sánh value hiện có; nhưng nếu writer vừa xóa key, không còn revision mới trong map để ngăn loader cũ đưa rev 7 trở lại. Muốn bảo đảm mạnh phải có **fence/current revision** không mất cùng data key, hoặc kiểm tra ngay ở nguồn có thẩm quyền.

### 12.3. Cache.get(key, loader) không thay thế timeout

Khi một loader chậm, các follower có thể cùng chờ. Caffeine không áp timeout SQL/HTTP dù có TTL 30 giây. TTL ràng buộc entry **sau nạp**, không cắt ngắn một network call đang treo. Cần DB query timeout, HTTP client timeout, deadline API, tối đa concurrent loads và circuit breaker khi có nhu cầu.

### 12.4. Mỗi pod chỉ invalidates cache của nó

~~~text
Pod A: Caffeine[K] = revision 8
Pod B: Caffeine[K] = revision 7
DB:    source[K]   = revision 8
~~~

`podA.cache.invalidate(K)` không tác động `podB.cache`. Để hội tụ, có thể phát event invalidation/epoch tới các pod, dùng TTL ngắn có hard age, hoặc kiểm tra revision trên đường đọc. Nếu event phát sau commit nhưng bị mất, Redis L2 đã mới cũng không tự làm L1 ở pod B mới. Phải theo dõi độ trễ commit-to-visible và có kế hoạch phục hồi.

## 13. Spring Cache: để Caffeine làm provider

Spring Cache cung cấp abstraction `@Cacheable`/`@CacheEvict`/`@CachePut`. Khi cấu hình Caffeine provider, các thao tác đó dùng cache local; cấu hình TTL/size vẫn thuộc `CacheManager`.

### 13.1. Cấu hình CaffeineCacheManager

~~~java
// LocalCachingConfiguration.java
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import org.springframework.cache.CacheManager;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableCaching
public class LocalCachingConfiguration {
    @Bean
    CacheManager cacheManager() {
        CaffeineCacheManager manager =
                new CaffeineCacheManager("productCards");
        manager.setCaffeine(Caffeine.newBuilder()
                .maximumSize(10_000)
                .expireAfterWrite(Duration.ofMinutes(2))
                .recordStats());
        return manager;
    }
}
~~~

Ở đây có một cache name `productCards`, nhưng vẫn chỉ là local Caffeine bên trong một JVM. Nếu ứng dụng có RedisCacheManager khác, cần định nghĩa rõ cache nào do manager nào sở hữu và tránh kỳ vọng một annotation tự sinh thành multi-level cache.

### 13.2. Đọc bằng @Cacheable

~~~java
// CatalogQueryService.java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class CatalogQueryService {
    private final ProductRepository repository;

    public CatalogQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productCards",
        key = "#p0.tenantId() + ':' + #p0.productId() + ':' + #p0.locale()",
        sync = true
    )
    public ProductCard read(ProductKey key) {
        // Caller xác thực/kiểm tra quyền trước method.
        return repository.findCard(key).orElse(null);
    }
}
~~~

Với provider hỗ trợ đồng bộ nạp, `sync=true` có thể giảm loader trùng cùng key **trong một cache instance**. Nó không tự khóa source xuyên JVM/Redis. Cần biết cách phiên bản Spring và provider xử lý null/Optional/sync, không giả định `null` được negative-cache.

### 13.3. Evict sau thay đổi nguồn

~~~java
// Ví dụ handler chỉ thực hiện khi việc ghi ở nguồn đã COMMIT.
@org.springframework.cache.annotation.CacheEvict(
        cacheNames = "productCards",
        key = "#p0.tenantId() + ':' + #p0.productId() + ':' + #p0.locale()"
)
public void evictProduct(ProductKey key) {
    // Với proxy-based caching, gọi method qua Spring proxy.
}
~~~

Mẫu này **không bảo đảm tự chạy sau commit** chỉ vì method có annotation. Nếu kết hợp `@Transactional` trong cùng call chain, phải kiểm tra thứ tự interceptor và transaction boundary; với yêu cầu chặt có thể dùng transaction-aware cache setup, event sau commit và outbox/reconciliation. `@CacheEvict` cũng chỉ xóa cache manager tại instance xử lý event, trừ khi có fan-out tới tất cả pod.

### 13.4. Cạm bẫy self-invocation

Trong chế độ cache proxy mặc định, một method bên trong cùng bean gọi trực tiếp một method có `@Cacheable` hoặc `@CacheEvict` của chính bean thường **không đi qua caching advice**. Muốn hành vi ổn định, tổ chức bean boundary phù hợp hoặc dùng API `Cache` trực tiếp và kiểm thử. Cần kiểm tra tenant/authorization **trước khi trả cache hit**, thay vì chỉ kiểm tra bên trong method mà annotation có thể bỏ qua khi hit.

## 14. Quan sát hiệu quả với stats, latency và source load

Caffeine có `recordStats()` để thu thập thống kê theo cache. Ví dụ:

~~~java
Cache<ProductKey, ProductCard> cards = Caffeine.newBuilder()
        .maximumSize(10_000)
        .expireAfterWrite(Duration.ofMinutes(2))
        .recordStats()
        .build();

ProductCard hit = cards.getIfPresent(key);
var stats = cards.stats();

System.out.println("hitRate=" + stats.hitRate());
System.out.println("missCount=" + stats.missCount());
System.out.println("loadSuccess=" + stats.loadSuccessCount());
System.out.println("loadFailure=" + stats.loadFailureCount());
System.out.println("evictions=" + stats.evictionCount());
System.out.println("estimatedSize=" + cards.estimatedSize());
~~~

`stats()` là snapshot thống kê từ cache, không phải số đo toàn bộ DB hoặc mọi instance. `loadSuccessCount` liên quan các lần cache trực tiếp điều phối load; nếu code tự gọi repository rồi `put`, số source calls **không tự được phản ánh** thành cache loader count theo cách giống `Cache.get(key, loader)`. Cần instrument nguồn độc lập.

| Nhóm | Chỉ số nên theo dõi | Lý do |
| --- | --- | --- |
| Cache hit/miss | Hit/miss count, hit rate theo cache name và pod | Biết tỷ lệ tái sử dụng thật |
| Load | Số source read thực tế, cache load success/failure, duration | Xem có giảm DB QPS, tránh duplicate loader không |
| Vòng đời | Eviction count, expired/size removal, entry count | Phát hiện capacity churn và TTL không phù hợp |
| Bộ nhớ | Live heap, allocation rate, GC pause, OOM near limit | Cache local dùng heap và tăng memory theo pod |
| API | p50/p95/p99 latency, error/timeout rate, concurrency | Cache có giúp người dùng hay làm p99 xấu đi? |
| Nhất quán | Stale reads, revision gap, invalidation lag, read-your-writes violations | Hit cao không được đánh đổi bằng dữ liệu sai |
| Thay đổi hệ thống | Cold-start misses, deploy/scale events, hot key ratio | Đánh giá tác động khi restart nhiều JVM |

### 14.1. Mẫu số khi tính hit rate

~~~text
hitRate = hits / (hits + misses)

sourceReadRatio = sourceReads / applicationRequests

Nếu 1.000 request -> 800 hit Caffeine -> 200 miss:
    local hit rate = 80%
    source reads không nhất thiết là 200:
       có single-flight: một số miss chia sẻ 1 load
       có Redis L2: một số miss lấy từ Redis, không gọi DB
       có retry/lỗi: có thể nhiều source attempts cho 1 request
~~~

Trong kiến trúc L1 Caffeine + L2 Redis, tỷ lệ hit Redis thường có mẫu số là **số yêu cầu đã đi xuống L2**, không phải tổng API request. Không cộng hai hit rate phần trăm một cách trực tiếp.

### 14.2. Cảnh báo số lượng metric labels

Không dùng raw cache key, productId, userId, tenant ID cardinality không giới hạn hoặc token làm nhãn Prometheus/Micrometer. Gắn cache name, cache layer, operation, outcome và nhóm lỗi. Nếu cần tìm hot key riêng lẻ, dùng trace có sampling và ẩn danh/phân quyền thay vì ghi tất cả ID vào metric label.

### 14.3. Không đo hiệu quả chỉ bằng một lần gọi local

Benchmark một `cache.getIfPresent` trong JVM thường cho thời gian nhỏ, nhưng không đại diện toàn hệ thống. Cần chạy workload có tỷ lệ hit/miss, số key, concurrency, cache payload và nguồn như production; theo dõi cả p99, memory và độ mới. Khi cache gần đầy, eviction và GC cũng ảnh hưởng latency.

## 15. Kiểm thử get, put, invalidate và TTL

Một bài học về cache cần test hành vi, không chỉ đọc mã. Các ví dụ sau dùng JUnit 5, Caffeine và Java 17; chúng có thể đặt ở tệp test khi repository đã có dependency tương ứng.

### 15.1. Test cơ bản: miss, put, overwrite, invalidate

~~~java
import static org.junit.jupiter.api.Assertions.*;
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import org.junit.jupiter.api.Test;

class CacheBasicsTest {
    @Test
    void putAndInvalidateAreVisibleToGet() {
        Cache<String, String> cache = Caffeine.newBuilder()
                .maximumSize(100)
                .build();

        assertNull(cache.getIfPresent("k"));
        cache.put("k", "rev7");
        assertEquals("rev7", cache.getIfPresent("k"));

        cache.put("k", "rev8");
        assertEquals("rev8", cache.getIfPresent("k"));

        cache.invalidate("k");
        assertNull(cache.getIfPresent("k"));
    }
}
~~~

Test trên xác minh thao tác **trong một cache instance**. Nó không kiểm chứng transaction DB hoặc invalidation giữa nhiều pod.

### 15.2. Test get với loader không gọi lại khi hit

~~~java
@Test
void getLoadsOnlyOnMiss() {
    java.util.concurrent.atomic.AtomicInteger loads =
            new java.util.concurrent.atomic.AtomicInteger();
    Cache<String, String> cache = Caffeine.newBuilder().build();

    String first = cache.get("k", k -> {
        loads.incrementAndGet();
        return "value";
    });
    String second = cache.get("k", k -> {
        loads.incrementAndGet();
        return "unexpected";
    });

    assertEquals("value", first);
    assertEquals("value", second);
    assertEquals(1, loads.get());
}
~~~

Method test này dùng cùng các import của JUnit và Caffeine ở ví dụ trước. Nó không yêu cầu source thật, nên xác minh rõ hợp đồng **hit không gọi loader**.

### 15.3. Test TTL bằng fake ticker, không dùng sleep

~~~java
@Test
void entryExpiresAfterWrite() {
    java.util.concurrent.atomic.AtomicLong nanos =
            new java.util.concurrent.atomic.AtomicLong();
    Cache<String, String> cache = Caffeine.newBuilder()
            .ticker(nanos::get)
            .expireAfterWrite(Duration.ofSeconds(10))
            .build();

    cache.put("k", "value");
    assertEquals("value", cache.getIfPresent("k"));

    nanos.addAndGet(Duration.ofSeconds(9).toNanos());
    assertEquals("value", cache.getIfPresent("k"));

    nanos.addAndGet(Duration.ofSeconds(1).toNanos());
    assertNull(cache.getIfPresent("k"));
}
~~~

Cần import `java.time.Duration` cùng các import ở test trước. `ticker` ở đây cho phép **điều khiển thời gian trôi qua** mà không phải `Thread.sleep`, giúp test ít flakiness. Đừng dùng `System.currentTimeMillis` để tính elapsed TTL khi có nguy cơ điều chỉnh wall clock.

### 15.4. Test nhiều thread nạp cùng key

~~~java
@Test
void concurrentGetCoalescesSuccessfulLoad() throws Exception {
    Cache<String, String> cache = Caffeine.newBuilder().build();
    var loads = new java.util.concurrent.atomic.AtomicInteger();
    var start = new java.util.concurrent.CountDownLatch(1);
    var loaderStarted = new java.util.concurrent.CountDownLatch(1);
    var releaseLoader = new java.util.concurrent.CountDownLatch(1);
    var executor = java.util.concurrent.Executors.newFixedThreadPool(8);

    try {
        var futures = new java.util.ArrayList<
                java.util.concurrent.Future<String>>();
        for (int i = 0; i < 8; i++) {
            futures.add(executor.submit(() -> {
                start.await();
                return cache.get("shared-key", k -> {
                    loads.incrementAndGet();
                    loaderStarted.countDown();
                    try {
                        if (!releaseLoader.await(
                                2, java.util.concurrent.TimeUnit.SECONDS)) {
                            throw new IllegalStateException("Loader timeout");
                        }
                    } catch (InterruptedException interrupted) {
                        Thread.currentThread().interrupt();
                        throw new IllegalStateException(interrupted);
                    }
                    return "loaded";
                });
            }));
        }

        start.countDown();
        assertTrue(loaderStarted.await(
                2, java.util.concurrent.TimeUnit.SECONDS));
        releaseLoader.countDown();
        for (var future : futures) {
            assertEquals("loaded",
                    future.get(3, java.util.concurrent.TimeUnit.SECONDS));
        }
        assertEquals(1, loads.get());
    } finally {
        releaseLoader.countDown();
        executor.shutdownNow();
    }
}
~~~

Test này dùng `CountDownLatch` để buộc nhiều task bắt đầu gần nhau; `loads == 1` là kỳ vọng cho một key và một loader thành công trong cùng cache instance. Cần test thêm trường hợp **loader ném lỗi, key khác nhau, follower timeout và cache bị invalidate khi loader đang chạy**, vì các lịch xen kẽ không được đảm bảo bởi riêng bài test trên.

### 15.5. Test invalidation race bằng barrier

~~~text
Reader A: get(K) -> miss, DB SELECT -> revision 7
              [giữ trước bước put]
Writer B: UPDATE DB -> COMMIT revision 8
Writer B: invalidate(K) -> thành công
              [thả Reader A]
Reader A: put(K, revision 7)
Reader C: getIfPresent(K) -> có thể thấy revision 7
~~~

Nếu yêu cầu không được trả bản cũ sau commit, cache-aside với `put`/`invalidate` đơn thuần **không đáp ứng**. Cần thiết kế guard phiên bản, transaction ở nguồn hoặc đường đọc mạnh hơn. Khi hợp đồng cho phép stale có giới hạn, test phải đo thời gian stale và tác động khi event invalidation bị mất.

## 16. Bảng chọn API và các sai lầm thường gặp

| Mục đích | API Caffeine | Lưu ý |
| --- | --- | --- |
| Xem cache có key không | `getIfPresent(key)` | Miss trả null; không tự load, không có nghĩa DB NotFound |
| Khi miss thì nạp một value | `get(key, loader)` | Nạp theo key trong một instance; nguồn cần timeout |
| Loader cố định từ lúc build | `LoadingCache.get(key)` | Khởi tạo với `build(loader)` |
| Chèn hoặc thay một value | `put(key, value)` | Không commit DB, không tự kiểm tra revision |
| Lưu nhiều value đã xác minh | `putAll(map)` | Không tạo transaction đa key với DB |
| Lấy nhiều entry có sẵn | `getAllPresent(keys)` | Chỉ trả key hiện diện; các key thiếu phải nạp riêng |
| Xóa một key | `invalidate(key)` | Chỉ instance local; miss sau xóa là bình thường |
| Xóa một tập key | `invalidateAll(keys)` | Chọn đúng key liên quan, tránh miss burst |
| Xóa toàn cache | `invalidateAll()` | Cẩn thận cold start, source overload |
| Quan sát gần đúng số entry | `estimatedSize()` | Có thể bao gồm entry đang đợi maintenance |
| Đọc số liệu cache | `stats()` | Bật `recordStats()` và đo source riêng |
| Truy cập concurrent map view | `asMap()` | Có thao tác atomic local nhưng không đồng bộ với transaction nguồn |

Những sai lầm cần tránh:

1. **Không giới hạn dung lượng:** chỉ dùng `Caffeine.newBuilder().build()` rồi cache mọi key không lặp, làm heap/GC chịu tải ngoài dự kiến.
2. **Dùng nhầm null:** coi `getIfPresent()==null` là DB 404; hoặc đổi mọi exception DB thành `null`.
3. **Nhầm TTL với consistency:** value vẫn có thể cũ ngay sau DB commit dù TTL còn dài.
4. **Nhầm invalidate với xóa nguồn:** `invalidate` chỉ xóa bản sao local, không `DELETE` DB.
5. **Không phân biệt cùng key và cùng object:** một DTO mutable bị nhiều caller sửa có thể làm ô nhiễm value mà Caffeine vẫn xem là cache hit.
6. **Cache key thiếu scope:** dùng mỗi productId cho dữ liệu khác tenant hoặc locale gây sai dữ liệu, thậm chí rò rỉ thông tin.
7. **Không kiểm tra quyền trên hit:** đặt authorization bên trong method có `@Cacheable` rồi tưởng nó chạy cho mọi request; cache hit có thể bypass method body.
8. **Mỗi request tạo một Cache mới:** không còn hiệu quả giữ kết quả giữa các lượt truy cập.
9. **Đặt loader nguồn không có timeout:** TTL không dừng I/O, follower cùng key có thể bị kẹt.
10. **Dùng invalidateAll() quá rộng:** tạo một đợt cache miss và source load đồng thời, làm nguồn quá tải.
11. **Nhầm thread-safe với transaction-safe:** Caffeine bảo vệ cache state, không đồng bộ atomically với DB/Redis.
12. **Không đo nguồn và memory:** hit rate đẹp chưa chứng minh chi phí giảm hoặc dữ liệu còn đúng.

## 17. Tình huống thực hành

### Tình huống A — Cache hit nhưng mã không chạy loader

Đặt breakpoint trong `repository.findCard`. Lần đầu `cache.get(key, loader)` gọi repository; lần hai cùng key trả value mà không đi qua breakpoint.

**Giải thích:** Đây là hành vi đúng của `Cache.get` khi hit. Khi debug nghiệp vụ, cần phân biệt lỗi trong cached value với lỗi loader; muốn thử loader lại có thể `invalidate(key)` trong môi trường test, không dùng `invalidateAll()` ở production nếu chỉ cần xóa một key.

### Tình huống B — Put giá trị mới nhưng API vẫn trả dữ liệu cũ ở pod khác

Pod A `put(K, revision 8)`, Pod B vẫn có `K=revision 7`. Client đọc xen kẽ hai pod.

**Giải thích:** Mỗi Caffeine cache là một bản local trong JVM. Phải thiết kế invalidation đa pod hoặc version/TTL, có thể kết hợp Redis L2. `put` ở A không làm `put` ở B.

### Tình huống C — Invalidate xong, request khác lại thấy revision cũ

Reader A load revision 7 từ DB rồi bị chặn trước `put`. Writer B commit revision 8 và `invalidate(K)`. Reader A được thả và `put(K, revision 7)`.

**Giải thích:** Đây là stale repopulation; test bằng barrier như mục 15. Không “sửa” bằng việc gọi `invalidate(K)` vài lần theo cảm tính. Nếu cần ngăn stale phải dùng revision/epoch/fence với protocol phù hợp.

### Tình huống D — Tất cả sản phẩm hết TTL đúng giờ cao điểm

Ứng dụng warmup 5.000 entry cùng lúc, mỗi entry TTL 60 giây. Đúng một phút sau, request dồn làm DB nhận burst lớn.

**Giải thích:** TTL đồng bộ trên nhiều key gây herd. Có thể jitter TTL theo key, refresh chọn lọc, Caffeine coalescing cho cùng key và giới hạn source concurrency. Chỉ tăng `maximumSize` không giải quyết việc mọi entry hết TTL cùng một thời điểm.

### Tình huống E — Negative caching làm người dùng mới không thấy sản phẩm vừa tạo

API ghi `Missing` cho ID 982 với TTL 5 phút. Hai giây sau product được CREATE nhưng không invalidate entry âm.

**Giải thích:** Caffeine đang phục vụ “không tồn tại” đã được cache, dù DB có entity. Negative TTL phải phù hợp mức stale cho phép; invalidate sau CREATE và cân nhắc read-your-writes/bypass cho request vừa tạo. Không cache NotFound từ replica lag như một chứng cứ tuyệt đối.

### Tình huống F — Record có List mutable vẫn bị thay đổi

Một `record` chứa `List<String> tags`. Service trả cùng reference list từ cache, caller sửa tags làm request khác nhìn thấy thay đổi.

**Giải thích:** Record chỉ giúp field reference bất biến, không biến object graph sâu thành immutable. Dùng `List.copyOf(tags)` trong constructor hoặc defensive copy khi cần; cache nên giữ DTO bất biến thực sự.

### Tình huống G — Đã bật stats nhưng không thấy source QPS giảm

Hit rate Caffeine tăng, nhưng DB vẫn bị đọc qua một code path khác bypass cache, hoặc app có nhiều pod mới cold start, hoặc source loader bị retry.

**Giải thích:** Gắn metrics repository/DB thực tế, cache miss theo endpoint/pod, load count và API latency. Không suy từ `stats().hitRate()` rằng toàn bộ traffic đã tránh DB.

### Tình huống H — @CacheEvict không chạy khi gọi nội bộ cùng bean

Bean có method `update()` gọi `this.evictProduct()`, method thứ hai gắn `@CacheEvict`. Sau update, cache vẫn còn entry cũ.

**Giải thích:** Trong chế độ proxy-based caching, self-invocation có thể bypass advice. Cần tách bean, gọi qua proxy theo thiết kế hoặc thực hiện invalidation trực tiếp qua cache API sau thời điểm commit thích hợp; kiểm thử trường hợp call chain thực tế.

## 18. Checklist trước khi triển khai

- [ ] Caffeine `Cache<K,V>` được khởi tạo ở scope phù hợp (thường singleton per JVM), không tạo lại mỗi request.
- [ ] Key ổn định, bất biến và đủ tenant/locale/projection/visibility; auth không bị bỏ qua vì hit.
- [ ] Đã chọn `getIfPresent` khi chỉ tra cache và `get(key, loader)` khi muốn nạp atomically theo key.
- [ ] Loader phân biệt source Found, NotFound và lỗi, có timeout và giới hạn tổng concurrency.
- [ ] `put` chỉ lưu value đã xác minh đúng key/scope và độ mới; không ghi trạng thái chưa commit.
- [ ] `invalidate(key)` có quy tắc sau commit; hiểu nó chỉ local, không phải distributed invalidation.
- [ ] `invalidateAll(keys)`/`invalidateAll()` được dùng có chủ đích và đã tính dồn tải sau xóa.
- [ ] Có TTL phù hợp với ngân sách stale; expiration và eviction không bị nhầm là bảo đảm tính đúng.
- [ ] Có `maximumSize` hoặc `maximumWeight` và đo heap/GC; không cache vô hạn key một lần.
- [ ] Nếu cache NotFound, dùng sentinel có kiểu và TTL âm ngắn, invalidation sau CREATE.
- [ ] Value/DTO an toàn khi chia sẻ giữa threads, ưu tiên immutable data và defensive copy.
- [ ] Có chính sách handling cache miss, DB 500, Redis L2 lỗi và source fallback theo năng lực nguồn.
- [ ] Nếu có nhiều pod, đã thiết kế cập nhật L1 đa instance hoặc giới hạn stale; không coi `put`/`invalidate` trên pod A là toàn cụm.
- [ ] Đã xét reader load cũ rồi `put` sau khi writer commit/invalidate; có revision guard hoặc stale budget rõ.
- [ ] Nếu dùng Spring Cache, đã thử `@Cacheable`/`@CacheEvict` qua proxy, cấu hình CacheManager và transaction advice.
- [ ] Có stats hit/miss, load attempts, eviction, latency, DB QPS, freshness và metrics theo cache name.
- [ ] Đã kiểm thử hit/miss, overwrite, invalidate, TTL bằng fake ticker, load lỗi và đồng thời bằng latch/barrier.
- [ ] Có kế hoạch warmup/cold-start, rollback/bypass cache nếu thay đổi làm p99 hoặc stale vượt hợp đồng.

**Ghi nhớ:** **`get` giúp tái sử dụng hoặc nạp giá trị, `put` đưa bản sao vào JVM, và `invalidate` bỏ bản sao ấy khi không còn nên dùng.** Caffeine xử lý tốt nhiều chi tiết cache local như concurrency, TTL, eviction và thống kê, nhưng ứng dụng vẫn phải quyết định **key nào được chia sẻ, nguồn nào đúng, khi nào dữ liệu hết hợp lệ và cách nhiều pod hội tụ sau commit**. Thành công không chỉ là có cache hit, mà là giảm độ trễ và tải nguồn **đồng thời giữ đúng dữ liệu, độ mới và dung lượng**.
