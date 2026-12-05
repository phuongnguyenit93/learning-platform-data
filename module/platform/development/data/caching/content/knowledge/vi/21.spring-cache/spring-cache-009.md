# Dùng sync và kiểm tra khả năng hỗ trợ của thư viện

Khi một cache entry vừa hết hạn, nhiều request có thể cùng thấy **cache miss** và đồng thời truy vấn PostgreSQL. Với một product hot được gọi 8.000 lần/giây và một truy vấn nguồn mất 250 ms, khoảng 2.000 request có thể đến trong khi lượt nạp đầu tiên chưa hoàn tất. Một cache đúng cần không chỉ giữ kết quả sau khi nạp, mà còn cân nhắc **có phối hợp các request đang nạp cùng một key hay không**.

Spring Cache cung cấp tùy chọn `@Cacheable(sync = true)` để *đề nghị* thư viện cache đồng bộ việc nạp giá trị. Tuy nhiên, **Spring Cache là lớp trừu tượng, không phải một lock service**. Hiệu quả thực tế phụ thuộc vào `CacheManager`, implementation của `Cache`, phiên bản thư viện và phạm vi triển khai. Caffeine có thể giúp gộp load trong một cache instance/JVM; Redis dùng chung có thể giảm cold miss sau khi được điền, nhưng **không tự bảo đảm toàn bộ JVM chỉ có một loader** chỉ vì bật `sync=true`.

Bài **“Dùng sync và kiểm tra khả năng hỗ trợ của thư viện”** thuộc chương **Spring Cache** trong module **DATA_CACHING**. Mục tiêu module là giảm độ trễ và tải nguồn mà vẫn kiểm soát tính đúng đắn, độ mới và dung lượng; thực hành cache key, TTL, eviction, invalidation, chống cache stampede, cache phân tán với **Caffeine, Redis và Spring Cache**, rồi đo hiệu quả vận hành. Ở đây ta sẽ làm rõ **ngữ nghĩa của `sync=true`, giới hạn annotation, API provider mà Spring gọi, cách thử hỗ trợ trên thực tế, và các biện pháp còn cần khi chạy nhiều JVM**.

## 1. Gộp tải cùng key là bài toán nào?

Ví dụ một ứng dụng catalog có method:

```java
ProductCard findCard(UUID tenantId, UUID productId) {
    return repository.loadCard(tenantId, productId);
}
```

Nếu gắn `@Cacheable` thông thường, request đầu tiên tải dữ liệu và đưa vào cache. Nhưng khi 100 request đồng thời **đều đến trước khi cache được điền**, một số cache implementation có thể cho nhiều request đi vào method, dẫn tới **nhiều truy vấn nguồn giống nhau**.

```mermaid
sequenceDiagram
    participant R1 as Request A
    participant R2 as Request B
    participant C as Cache
    participant DB as PostgreSQL
    R1->>C: GET key K
    R2->>C: GET key K
    C-->>R1: Miss
    C-->>R2: Miss
    R1->>DB: Load K
    R2->>DB: Load K
    DB-->>R1: Rev 17
    DB-->>R2: Rev 17
    R1->>C: PUT K
    R2->>C: PUT K
```

Có hai công việc trùng:

1. **Nạp cùng key**: A và B cùng query PostgreSQL cho K.
2. **Ghi cùng key**: A và B cùng đặt kết quả vào cache, có thể về theo thứ tự khác nhau.

`sync=true` nhằm giải quyết **vấn đề thứ nhất** khi cache provider hỗ trợ. Nó **không tự bảo đảm** vấn đề thứ hai về thứ tự source revision, và càng không làm Redis + PostgreSQL thành một giao dịch nguyên tử.

### Phân biệt các thuật ngữ

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Cache hit** | Value đã hiện hữu và hợp lệ, có thể trả ngay |
| **Cache miss** | Chưa có entry hợp lệ theo cache |
| **Single-flight/load coalescing** | Nhiều caller cùng key chia sẻ một công việc nạp |
| **Per-key synchronization** | Điều phối theo key, không nhất thiết chặn các key khác |
| **Global mutex** | Khóa rộng, có thể làm mọi key đợi nhau |
| **Distributed coordination** | Phối hợp giữa nhiều process/node |
| **Backpressure** | Giới hạn lượng công việc đang nạp hoặc đang chờ |
| **Freshness/version guard** | Ngăn trả hoặc ghi bản cũ vượt hợp đồng dữ liệu |

**Gộp tải không đồng nghĩa cache hit.** Caller đến sau có thể đợi một loader đang chạy và chỉ nhận kết quả khi loader xong.

## 2. `@Cacheable(sync = true)` là gì?

Trong Spring Cache, `@Cacheable` cho phép cache kết quả của một method. Thuộc tính `sync` yêu cầu cache provider cố gắng **đồng bộ phép tính giá trị** khi nhiều thread yêu cầu cùng key.

```java
@Cacheable(
    cacheNames = "productCard",
    key = "#p0.toString() + ':' + #p1.toString()",
    sync = true
)
public ProductCard read(UUID tenantId, UUID productId) {
    return repository.loadCard(tenantId, productId);
}
```

Ý đồ:

```text
Thread A -> cache miss K -> trở thành loader K
Thread B -> cũng cần K -> chờ/được gộp với loader K
Thread C -> cũng cần K -> chờ/được gộp với loader K

Khi A xong:
  Cache nhận value K
  A/B/C nhận kết quả tương ứng

Số lần gọi repository cho wave này lý tưởng: 1
```

Đây là **hành vi mong đợi khi provider thực sự hỗ trợ đồng bộ load**, không phải một bảo đảm vô điều kiện của mọi cache adapter.

### `sync = false` khác ở đâu?

Mặc định `sync` không được bật. Với đường cache miss thông thường, có thể diễn ra:

```text
lookup miss -> gọi method -> put
lookup miss -> gọi method -> put
lookup miss -> gọi method -> put
```

Một provider có thể có tối ưu concurrent ở tầng riêng, nhưng **không được suy luận rằng @Cacheable mặc định tự single-flight theo key**.

### Vai trò của Spring và của provider

- **Spring interceptor** quyết định operation, key, cache và loader cần gọi.
- **Spring `Cache` API** có cơ chế lấy hoặc tính value qua `get(key, Callable)`.
- **Provider `Cache` implementation** quyết định thao tác ấy thực sự phối hợp được các thread ra sao.
- **Nguồn dữ liệu** vẫn quyết định truy vấn nào được chạy và mức nhất quán của kết quả.

Lời khuyên đúng là **bật tùy chọn rồi kiểm chứng provider thật**, không chỉ nhìn cú pháp annotation và kết luận “đã chống stampede”.

## 3. Đường thực thi khi có `sync=true`

Một cách hiểu đơn giản về control flow:

```mermaid
flowchart TD
    R[Call qua Spring caching proxy] --> K[Tính key, chọn một cache]
    K --> G[Cache.get key, Callable loader]
    G --> H{Provider thấy entry hợp lệ?}
    H -->|Có| V[Trả value từ cache]
    H -->|Không| Q{Provider có coalesce đồng thời?}
    Q -->|Có| L[Một loader/key trong phạm vi provider]
    Q -->|Không| M[Nhiều loader có thể chạy]
    L --> DB[Thực thi method để đọc nguồn]
    M --> DB
    DB --> P[Provider cache value theo hợp đồng]
    P --> V
```

Điểm mấu chốt: `sync=true` không phải một câu lệnh Java `synchronized` được Spring đặt quanh mọi method một cách cố định. Nó là **một cơ chế hợp tác với cache implementation**.

### Không khóa toàn hệ thống theo method

Nếu gọi song song:

```text
read(tenant-A, product-42)    -> key K1
read(tenant-A, product-42)    -> key K1
read(tenant-A, product-43)    -> key K2
```

Điều mong muốn là hai lời gọi K1 được gộp, còn K2 có thể nạp độc lập. Tuy nhiên, cấu trúc khóa thực sự của provider có thể rộng hơn mức key, nhất là khi dùng locking writer hay backend không có single-flight per key.

Vì vậy, không được khẳng định **mọi provider sync theo một key và các key khác không bao giờ bị chặn**. Cần test cả **same-key** và **different-key** concurrency.

## 4. Những giới hạn của `@Cacheable(sync=true)`

Theo hợp đồng Spring Cache, chế độ đồng bộ có các giới hạn quan trọng:

1. **Chỉ một cache** được chỉ định cho operation sử dụng `sync=true`.
2. **Không dùng `unless`** với operation đồng bộ này.
3. **Không kết hợp operation đồng bộ với các cache operation khác trên cùng phương thức** theo kiểu annotation combination không được hỗ trợ.
4. **Provider phải hỗ trợ** cơ chế lấy hoặc tính giá trị đồng bộ phù hợp.
5. Việc khóa/gộp tải **phụ thuộc phạm vi provider**, không mặc định qua nhiều JVM.

Ví dụ hợp lệ về mặt ý định:

```java
@Cacheable(
    cacheManager = "caffeineCacheManager",
    cacheNames = "productCardL1",
    key = "#p0 + ':' + #p1",
    sync = true
)
public ProductCard read(UUID tenantId, UUID productId) {
    return repository.loadCard(tenantId, productId);
}
```

### Không dùng `unless` cùng `sync=true`

```java
// KHÔNG HỢP LỆ theo giới hạn của sync cache operation:
@Cacheable(
    cacheNames = "productCard",
    key = "#p0",
    sync = true,
    unless = "#result == null"
)
public ProductCard read(UUID productId) {
    return repository.loadCard(productId);
}
```

`unless` cần xem **kết quả sau khi method chạy** để quyết định có ghi hay không, trong khi mô hình `get(key, Callable)` giao việc nạp/lưu cho provider. Spring không hỗ trợ kết hợp `unless` trong chế độ này.

**Nếu cần skip cache theo kết quả, hãy thiết kế khác:** chọn outcome type tường minh, dùng một cache adapter có admission control, hoặc dùng đường caching không bật `sync=true` kết hợp cơ chế chống trùng load khác. Đừng gỡ `unless` rồi vô tình bắt đầu cache mọi giá trị null/negative không kiểm soát.

### Không chỉ định nhiều cache name

```java
// KHÔNG DÙNG: sync với nhiều vùng cache.
@Cacheable(
    cacheNames = {"productCardL1", "productCardL2"},
    sync = true
)
public ProductCard read(UUID id) {
    return repository.loadCard(id);
}
```

Dù không bật `sync=true`, dùng nhiều cache name trong một annotation **không tự tạo tầng L1→L2 có semantics đầy đủ**. Với sync mode, việc chỉ định nhiều vùng còn vướng giới hạn trực tiếp.

### Không trộn các cache operation tùy ý

Ví dụ không nên:

```java
// KHÔNG DÙNG: kết hợp sync @Cacheable với @CachePut.
@Caching(
    cacheable = @Cacheable(cacheNames = "product", sync = true),
    put = @CachePut(cacheNames = "product")
)
public ProductCard read(UUID id) {
    return repository.loadCard(id);
}
```

`@CachePut` muốn chạy method để ghi kết quả; `@Cacheable` khi hit có thể bỏ qua method. Với sync mode, tổ hợp này không phù hợp hợp đồng operation.

**Cần kiểm tra lỗi cấu hình khi khởi tạo lẫn lúc gọi runtime**, vì thời điểm phát hiện có thể khác theo phiên bản Spring và đường code được thực thi.

## 5. `condition` có thay thế được `unless` không?

`condition` và `unless` không cùng nghĩa:

- `condition` kiểm tra điều kiện **trước khi cache operation có hiệu lực**, thường dựa vào tham số lời gọi.
- `unless` kiểm tra kết quả **sau khi method chạy**, để quyết định **không cache**.

Ví dụ muốn bỏ cache khi query quá dài:

```java
@Cacheable(
    cacheNames = "catalogSearch",
    key = "#p0 + ':' + #p1",
    condition = "#p1.length() <= 80",
    sync = true
)
public SearchResult search(UUID tenantId, String query) {
    return repository.search(tenantId, query);
}
```

Đây là kiểu lựa chọn **bypass theo tham số**. Cần kiểm thử trong phiên bản/framework đang dùng để chắc chắn điều kiện được áp dụng như mong muốn.

Nhưng:

```text
condition: query.length <= 80
    -> biết trước khi loader chạy

unless: result.size > 500
    -> chỉ biết sau khi loader chạy
```

**Không thể dùng `condition` thay `unless` cho tiêu chí phụ thuộc kết quả**, như payload > 1 MiB, 0 hàng, exception hoặc source revision cũ. Trường hợp cần admission sau load, hãy đưa policy vào adapter hoặc chọn chiến lược khác.

## 6. Spring dùng API nào để yêu cầu loader đồng bộ?

Một trong các API trọng tâm của Spring Cache là:

```java
<T> T get(Object key, Callable<T> valueLoader);
```

Ý nghĩa: trả value hiện có hoặc dùng `valueLoader` để nạp value khi miss. Hợp đồng interface có mục tiêu hỗ trợ **đồng bộ tải** nhưng không bắt buộc mọi implementation phải có cùng thuật toán hoặc cùng phạm vi khóa.

Một ví dụ gọi trực tiếp:

```java
import org.springframework.cache.Cache;
import org.springframework.cache.CacheManager;

class CacheAdapter {
    private final CacheManager manager;
    private final ProductRepository repository;

    CacheAdapter(CacheManager manager, ProductRepository repository) {
        this.manager = manager;
        this.repository = repository;
    }

    ProductCard read(ProductKey key) {
        Cache cache = manager.getCache("productCard");
        if (cache == null) {
            throw new IllegalStateException("Missing productCard cache region");
        }
        return cache.get(key, () -> repository.loadCard(key));
    }
}
```

**Điều cần hỏi không phải chỉ “cache có phương thức `get` này không?” mà là “nó thực thi loader như thế nào khi 100 thread cùng gọi K?”**

Một implementation có thể dùng concurrent computation nguyên tử; một implementation khác có thể gọi loader qua những bước không nguyên tử hoặc dùng khóa có phạm vi rộng hơn key. Từng provider và phiên bản phải được kiểm tra bằng **thực nghiệm concurrency với cache implementation thật**.

### Nếu provider không hỗ trợ thì sao?

Đừng giả định Spring sẽ tự tạo một global lock thay provider. Tùy implementation và phiên bản, bạn có thể thấy **lỗi không hỗ trợ**, behavior không coalesce như mong muốn hoặc một thuật toán đồng bộ khác. Cần test:

- Có chạy được `get(key, Callable)`?
- Có gọi loader một lần cho cùng key trong một wave?
- Có chặn các key khác không cần thiết?
- Khi loader ném exception, follower nhận gì?
- Trong nhiều instance, load được phối hợp đến đâu?

## 7. `@EnableCaching` và Spring proxy là điều kiện tiên quyết

Một method gắn `@Cacheable(sync=true)` **không có tác dụng** nếu caching interceptor không được kích hoạt hoặc caller không đi qua đường proxy thích hợp.

Cấu hình:

```java
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableCaching
public class CacheFeatureConfiguration {
}
```

Một service sử dụng:

```java
import java.util.UUID;
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class ProductCardReader {
    private final ProductRepository repository;

    public ProductCardReader(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheManager = "caffeineCacheManager",
        cacheNames = "productCardL1",
        key = "#p0.toString() + ':' + #p1.toString()",
        sync = true
    )
    public ProductCard read(UUID tenantId, UUID productId) {
        return repository.loadCard(new ProductKey(tenantId, productId));
    }
}
```

Ở đây `ProductRepository`, `ProductKey` và `ProductCard` là domain types của ứng dụng cần được định nghĩa.

### Bẫy self-invocation

```java
@Service
class WrongProductService {

    public ProductCard controllerPath(UUID tenant, UUID product) {
        return this.readCached(tenant, product);
    }

    @Cacheable(cacheNames = "productCardL1", sync = true)
    public ProductCard readCached(UUID tenant, UUID product) {
        return repository.loadCard(new ProductKey(tenant, product));
    }
}
```

Trong Spring proxy mode thông thường, `this.readCached(...)` **không đi qua proxy** nên có thể không chạy caching interceptor; `sync=true` cũng không cứu được điều này.

Cách rõ nhất: đặt cached reader ở **bean riêng**, gọi qua bean do Spring quản lý và dùng integration test xác nhận số lượt gọi repository. Nếu dùng AspectJ weaving, semantics interception khác và cần cấu hình/kiểm thử riêng.

### Kiểm thử tại đúng ranh giới

Đừng viết unit test:

```java
new ProductCardReader(repository).read(tenant, id)
```

rồi kết luận `@Cacheable` không hoạt động. Lời gọi này **bỏ qua Spring container/proxy**. Cần ít nhất một integration test gọi qua bean được Spring inject.

## 8. Caffeine: provider thường phù hợp cho single-flight cục bộ

Caffeine là in-process cache của Java và có các API nguyên tử theo key, ví dụ `Cache.get(key, mappingFunction)`. Spring adapter `CaffeineCache` có thể sử dụng các cơ chế tương ứng khi nhận `get(key, Callable)`.

Một cấu hình:

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import org.springframework.cache.CacheManager;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class CaffeineCacheConfig {

    @Bean("caffeineCacheManager")
    public CacheManager caffeineCacheManager() {
        var manager = new CaffeineCacheManager("productCardL1");
        manager.setCaffeine(Caffeine.newBuilder()
            .maximumSize(20_000)
            .expireAfterWrite(Duration.ofSeconds(20))
            .recordStats());
        return manager;
    }
}
```

Với `@Cacheable(sync=true)` trỏ đúng manager, một wave 100 thread cùng key trong **một cache instance** thường có thể được gộp thành một công việc nạp.

**Nhưng giới hạn vẫn rõ:**

- Đây là **một Caffeine cache object trong một JVM**.
- Không phối hợp Caffeine ở các JVM khác.
- Không giới hạn số loader nếu 20.000 key khác nhau cùng miss.
- Không đảm bảo giá trị nạp là revision mới nhất của PostgreSQL.
- Không tự fan-out invalidation khi một instance cập nhật DB.
- Không thay cho `maximumSize`, `maximumWeight`, TTL và heap/GC monitoring.

### Vì sao `Cache.get` native lại có ích để đối chiếu?

Nếu cần tách bạch lỗi do Spring AOP với behavior provider, có thể kiểm thử trực tiếp:

```java
Cache<ProductKey, ProductCard> nativeCache =
    Caffeine.newBuilder().maximumSize(1000).build();

ProductCard result = nativeCache.get(
    new ProductKey(tenantId, productId),
    key -> repository.loadCard(key));
```

Nếu direct Caffeine get gộp tốt nhưng `@Cacheable(sync=true)` không có hiệu quả, cần kiểm tra **proxy, bean/cache name, cache adapter và đường code**. Nếu direct Caffeine và Spring đều gộp trong một JVM nhưng toàn cụm vẫn có nhiều source loads, đó là **giới hạn phân tán**, không nhất thiết là lỗi configuration.

## 9. Cùng một key trong nhiều JVM: sync cục bộ vẫn có nhiều loader

Giả sử có 12 Spring Boot instances. Mỗi JVM chứa một `CaffeineCacheManager` và một `productCardL1` riêng.

```mermaid
flowchart TD
    LB[Load balancer] --> A[API JVM A]
    LB --> B[API JVM B]
    LB --> C[API JVM C]
    A --> CA[Caffeine A: local sync K]
    B --> CB[Caffeine B: local sync K]
    C --> CC[Caffeine C: local sync K]
    CA --> DB[(PostgreSQL)]
    CB --> DB
    CC --> DB
```

Nếu tất cả JVM cùng miss K, có thể xuất hiện:

```text
JVM A: 100 requests K -> một loader A
JVM B: 100 requests K -> một loader B
JVM C: 100 requests K -> một loader C
...
JVM L: 100 requests K -> một loader L

Kết quả lý tưởng của local sync:
    1.200 request cùng key
    -> khoảng 12 source loads, không phải 1
```

Về mặt tổng quát, nếu có \(J\) JVM và trong mỗi JVM một loader cùng key cho **một wave miss ổn định**:

\[
N_{\text{load,cluster}}\approx J
\]

Đó là **ước lượng cho một tình huống lý tưởng**, không phải upper bound. Lỗi loader, retry, TTL, invalidation, nhiều wave hoặc các đường code bypass cache có thể tạo **nhiều hơn \(J\) lượt nạp**.

**Spring `sync=true` không phải distributed mutex**, kể cả khi annotation nhìn giống nhau trên mọi instance.

## 10. Redis provider: cùng annotation, semantics cần kiểm chứng lại

Nếu thay Caffeine bằng Redis:

```java
@Cacheable(
    cacheManager = "redisCacheManager",
    cacheNames = "productCardL2",
    key = "#p0.toString() + ':' + #p1.toString()",
    sync = true
)
public ProductCard read(UUID tenantId, UUID productId) {
    return repository.loadCard(new ProductKey(tenantId, productId));
}
```

Redis là remote shared cache: nhiều JVM nhìn thấy cùng key đã được điền. Đây là lợi ích lớn sau **warmup**. Nhưng khi key đang vắng mặt, 12 JVM có thể cùng đi tới nhánh loader **trước khi có bất kỳ JVM nào ghi value**.

### Phải phân biệt ba chuyện

1. **Redis có key/value chung**: sau một lần ghi thành công, JVM khác có thể hit.
2. **Spring Redis cache implementation có cơ chế loader không trùng trong một application context hay không**: phụ thuộc phiên bản/provider.
3. **Có distributed per-key single-flight trên mọi JVM hay không**: cần cơ chế/hợp đồng bổ sung, không suy ra từ `sync=true`.

Không khẳng định chung rằng **mọi `RedisCache` đều bảo đảm** chỉ một loader trên toàn cụm, cũng không phủ nhận một provider đặc biệt có thể cài đặt coordination riêng. Phải kiểm tra **class/phiên bản cache implementation**, cấu hình writer, và đo source load dưới cạnh tranh thực.

### RedisCacheWriter: locking và non-locking

Trong Spring Data Redis có những lựa chọn cache writer như **locking/non-locking** tùy phiên bản và cấu hình. Chúng ảnh hưởng tính chồng lấn của các lệnh cache và chi phí tranh chấp.

Nhưng cần cẩn thận:

- Một writer locking **không tự đồng nghĩa** một distributed per-key lock đúng mọi failure case.
- Một số cách khóa của Redis cache writer có phạm vi **cache region** thay vì từng key, làm các key độc lập có thể bị ảnh hưởng.
- Khóa phục vụ trình tự thao tác cache **không thay transaction với PostgreSQL**.
- Redis failover, timeout, lock lease, client crash và concurrent loader cần thử riêng.
- **Không chọn locking writer theo tên gọi** rồi tuyên bố cache stampede toàn cụm đã được loại bỏ.

Muốn biết behavior thật, phải thử **hai API instances riêng**, cùng key, Redis thật, và đo **số invocation nguồn toàn cụm**, không chỉ đọc `@Cacheable(sync=true)`.

## 11. Simple in-memory provider cũng cần kiểm thử

Không phải mọi cache provider đều là Caffeine hay Redis. Spring còn có thể dùng các implementation dựa trên `ConcurrentMap`, JCache/JSR-107 hoặc adapter từ hệ thống khác.

Các câu hỏi phải kiểm chứng:

| Câu hỏi | Vì sao quan trọng |
| --- | --- |
| Provider hỗ trợ `Cache.get(key, Callable)` không? | `sync=true` dựa vào cơ chế lấy/tính phù hợp |
| Cơ chế có thật sự coalesce cùng key không? | API tồn tại không chứng minh source load chỉ chạy một lần |
| Sync có phạm vi key, cache, JVM hay cluster? | Ảnh hưởng throughput và mức tải toàn cụm |
| Có cache null/negative value không? | `unless` không dùng được với `sync=true` |
| Loader lỗi được truyền cho các follower ra sao? | Tránh retry storm |
| Entry có TTL/size/eviction thế nào? | Single-flight không làm dữ liệu sống mãi |
| Invalidate trong lúc load có semantics gì? | Chặn stale fill đúng hợp đồng |
| Provider async/reactive hoạt động ra sao? | Không mặc định giống cache đồng bộ |
| Serialization/connection errors được báo thế nào? | Phân biệt miss với unavailable |
| Cấu hình thực tế của Spring Boot đang chọn provider nào? | Tránh test nhầm in-memory trong khi production dùng Redis |

**Danh sách kiểm chứng là một phần của việc dùng `sync`, không phải công việc tùy chọn sau khi hệ thống gặp sự cố.**

## 12. Ma trận hỗ trợ: đừng gán “Có” vô điều kiện

Bảng dưới là **định hướng về phạm vi cần thử**, không phải một bảng cam kết tương thích mọi phiên bản thư viện.

| Provider/cách triển khai | Phạm vi lưu | Điều thường kỳ vọng | Điều phải chứng minh |
| --- | --- | --- | --- |
| **CaffeineCache** | Trong JVM | Coalesce same-key qua loader cục bộ | Proxy đúng, loader count=1 trong một JVM |
| **ConcurrentMapCache** | Trong JVM | Có thể tận dụng concurrent-map operation | Semantics `get(key,Callable)` ở đúng version |
| **RedisCache** | Redis từ xa | Entry được chia sẻ sau cache put | Same-key load dưới cạnh tranh *giữa nhiều JVM* |
| **JCache provider** | Tùy implementation | Phụ thuộc provider JCache | Per-key atomics, loader/error và multi-node behavior |
| **Custom Cache** | Tùy thiết kế | Không có cam kết nếu chưa đọc code | `get(key,Callable)` thật sự làm gì |
| **Tiered Cache custom** | L1 + L2 | Có thể coalesce theo một tầng | Fallthrough, promotion, deadline, lock scope và invalidation |

Một hệ thống dùng Caffeine ở test profile, Redis ở production có thể **đạt test single-flight cục bộ nhưng vẫn stampede trên production**. Hãy có các test riêng cho **đúng profile production/provider**.

## 13. Cách xác minh `CacheManager` đang được dùng

Bật `sync=true` nhưng trỏ nhầm manager có thể khiến kết quả khác hoàn toàn mong đợi.

```java
@Cacheable(
    cacheManager = "caffeineCacheManager",
    cacheNames = "productCardL1",
    key = "#p0 + ':' + #p1",
    sync = true
)
public ProductCard read(...) {
    ...
}
```

Để kiểm tra:

1. Spring context có **bao nhiêu bean `CacheManager`**?
2. Bean `caffeineCacheManager` thực sự là `CaffeineCacheManager` không?
3. `CacheManager.getCache("productCardL1")` có trả `CaffeineCache` không?
4. Method call có qua caching proxy không?
5. `@Cacheable` trên method nào đang được thực thi?
6. Có một wrapper/custom cache che giấu hành vi `get(key,Callable)` không?
7. Config đang chạy có cùng scope/TTL/serializer như production không?

Khung quan sát (không phải bắt buộc ghi log ở mọi request):

```java
CacheManager manager = applicationContext.getBean(
    "caffeineCacheManager", CacheManager.class);

org.springframework.cache.Cache cache =
    manager.getCache("productCardL1");

if (cache == null) {
    throw new IllegalStateException("Cache region not found");
}

System.out.println("Cache implementation: " + cache.getClass().getName());
```

Đoạn code nên chạy trong **test/diagnostic có kiểm soát**, không in class name hoặc key nhạy cảm vào log ở mọi request. Class name cho biết loại adapter, nhưng **chưa chứng minh behavior dưới concurrency**; vẫn phải test load.

## 14. Không nhầm annotation với Java `synchronized`

Nếu viết:

```java
public synchronized ProductCard load(UUID id) {
    return repository.loadCard(id);
}
```

thì một monitor lock của Java object có thể chặn nhiều invocation đến method đó, thậm chí khi key khác nhau. Nó:

- Không phân biệt đúng từng cache key.
- Không phối hợp object khác/JVM khác.
- Có thể giảm throughput toàn service.
- Không bảo đảm response đủ mới hoặc an toàn khi DB commit.

Ngược lại, `@Cacheable(sync=true)` muốn **phối hợp tại cache operation** theo key thông qua provider. Hai giải pháp có tên “sync” nhưng rất khác về phạm vi, thời điểm khóa và concurrency.

### Không dùng global lock để chữa một hot key

Một monitor toàn method có thể làm `read(product-42)` chặn `read(product-43)` dù hai key độc lập. Nếu DB đang chậm, queue của API có thể tăng và p99 tệ đi.

Cần chọn phương án có scope phù hợp:

- Coalesce **cùng key**.
- Bulkhead **mọi load nguồn**.
- Distributed coordination **khi tải nguồn trùng trên nhiều JVM quá đắt**.
- Timeout/queue budget **cho follower**.
- Version guard **cho tính đúng đắn của kết quả**.

## 15. Định lượng khi có và không có single-flight

Giả sử:

```text
Hot key: product p-42
Traffic: 8.000 GET/s
Nguồn load: 250 ms
Spring Boot JVM: 20
Tải phân bố đều
Mọi JVM có local cache miss cùng thời điểm
```

Lượt request có thể đến trong 250 ms:

\[
N_{\text{wave}} \approx 8.000\times0{,}25=2.000
\]

Mỗi JVM trung bình:

\[
N_{\text{per JVM}}\approx2.000/20=100
\]

So sánh lý tưởng:

| Thiết kế | Lượt request trong wave | Source loads có thể xảy ra |
| --- | ---: | ---: |
| Miss không coalesce | 2.000 | Gần 2.000 nếu mọi request đều load |
| Caffeine với `sync=true` đúng trong mỗi JVM | 2.000 | Khoảng 20 |
| Redis shared cache nhưng tất cả cùng miss trước put | 2.000 | Có thể vẫn khoảng 20 hoặc hơn |
| Distributed coordination hoạt động hoàn chỉnh | 2.000 | Có thể gần 1, nhưng không bảo đảm tuyệt đối |

Đây là **mô hình lý tưởng của một wave**. Nếu leader timeout, Redis failover, nhiều wave nối tiếp hoặc cache bị invalidate giữa chừng, số load có thể nhiều hơn.

### Giảm truy vấn nhưng latency follower ra sao?

Với một loader 250 ms, khoảng 100 request cùng key ở mỗi JVM **đều có thể đợi đến khi leader xong**. Source QPS giảm mạnh nhưng p99 user vẫn có thể gần thời gian loader. Muốn giảm p99 cần thêm **refresh trước hạn, soft TTL/stale-while-revalidate trong giới hạn, nguồn nhanh hơn hoặc prewarm**.

**Số lượt nạp giảm** và **độ trễ người dùng thấp** là hai mục tiêu liên quan nhưng không đồng nghĩa.

## 16. Một bộ kiểm thử same-key có tính quyết định

Thử `sync=true` bằng cách gửi 100 request tuần tự **không đủ**. Lúc request thứ hai đến, cache đã hit; nó không chứng minh rằng trong lúc cache **chưa có value**, nhiều thread đã được coalesce.

Cần test có một **loader đang bị chặn chủ đích** rồi cho các caller còn lại yêu cầu cùng key.

### Khung JUnit/Spring integration test

Giả sử test có:

- `reader` là Spring bean **qua caching proxy**.
- `repository` là fake/spy có thể chặn một lần load.
- `cacheManager` có region riêng cho test, đã được clear trước test.
- `tenantId` và `productId` tạo mới cho mỗi lượt kiểm thử.

```java
@Test
void sameKeyRequestsShouldShareOneLoadInOneJvm() throws Exception {
    UUID tenant = UUID.randomUUID();
    UUID product = UUID.randomUUID();

    int callers = 16;
    CountDownLatch ready = new CountDownLatch(callers);
    CountDownLatch start = new CountDownLatch(1);
    CountDownLatch loaderStarted = new CountDownLatch(1);
    CountDownLatch allowLoad = new CountDownLatch(1);

    AtomicInteger sourceCalls = new AtomicInteger();

    // Fake repository: increment, signal, then wait until test releases.
    fakeRepository.onLoad((key) -> {
        sourceCalls.incrementAndGet();
        loaderStarted.countDown();
        if (!allowLoad.await(3, TimeUnit.SECONDS)) {
            throw new IllegalStateException("Loader timeout in test");
        }
        return new ProductCard(product, "Balo", 250000L);
    });

    ExecutorService pool = Executors.newFixedThreadPool(callers);
    try {
        List<Future<ProductCard>> futures = new ArrayList<>();

        for (int i = 0; i < callers; i++) {
            futures.add(pool.submit(() -> {
                ready.countDown();
                start.await();
                return reader.read(tenant, product);
            }));
        }

        assertTrue(ready.await(3, TimeUnit.SECONDS));
        start.countDown();
        assertTrue(loaderStarted.await(3, TimeUnit.SECONDS));

        allowLoad.countDown();

        for (Future<ProductCard> future : futures) {
            assertEquals(product, future.get(3, TimeUnit.SECONDS).productId());
        }

        assertEquals(1, sourceCalls.get());
    } finally {
        allowLoad.countDown();
        start.countDown();
        pool.shutdownNow();
    }
}
```

Đây là **khung tích hợp có giả định**: `fakeRepository.onLoad`, bean `reader`, kiểu `ProductCard` và imports cần được cung cấp trong test fixture của dự án. Mấu chốt là **một cache instance được gọi qua Spring proxy**, nhiều task cùng key và đếm source invocation.

Test dùng barrier để đưa các task vào cùng khoảng cạnh tranh, nhưng thời điểm thực thi thread vẫn do scheduler quản lý. Hãy lặp lại nhiều lần hoặc bổ sung đồng bộ để đảm bảo follower đã tới interceptor trước khi release loader, nếu cần kiểm tra chính xác từng interleaving.

### Test phải khởi động một cache trống

Nếu entry đã có, 16 request có thể hit và sourceCalls=0. Test đó **không chứng minh single-flight**. Cần:

```java
cacheManager.getCache("productCardL1").evict(testKey);
```

với key phải **khớp chính xác** biểu thức/key generator của cached method. Dùng UUID ngẫu nhiên và cache region riêng cho test giúp hạn chế ảnh hưởng test khác.

## 17. Test different-key để phát hiện khóa quá rộng

Sau khi same-key test pass, kiểm tra hai key khác nhau:

```text
K1 = product p-42, loader bị chặn 500ms
K2 = product p-43, loader rất nhanh

Mong muốn:
    K2 có thể hoàn tất trong budget riêng,
    không bị K1 chặn hàng trăm ms chỉ vì cùng cache region.
```

Nếu K2 phải đợi K1, có thể provider dùng **khóa phạm vi rộng**, thread pool đã bão hòa hoặc loader giữ tài nguyên chung. Không vội kết luận do Spring sync; cần đo trace:

- Thời gian chờ lock/provider.
- Số thread đang chờ.
- DB connection pool saturation.
- Thread/CPU contention.
- Network/Redis latency.

**Single-flight tốt nên giảm trùng công việc mà không tạo hàng đợi toàn cục không cần thiết.** Cùng key là một thứ; khác key cần được xử lý theo ngân sách nguồn, không phải luôn chặn tuần tự.

## 18. Test đa JVM để chứng minh giới hạn thật

Một test trong Spring TestContext hoặc một JVM duy nhất **không thể chứng minh coalescing phân tán**. Cần chạy ít nhất **hai application processes/JVM độc lập** có chung Redis/DB test.

### Kịch bản

```text
Process A (Spring Boot) -> CacheManager A
Process B (Spring Boot) -> CacheManager B

Cả A và B dùng:
    cùng Redis cache namespace
    cùng product key K
    cùng test source có counter tập trung

T0 xóa key K ở Redis
T1 gửi đồng thời 50 request K vào A
T1 gửi đồng thời 50 request K vào B
T2 giữ source loader chậm 300ms
T3 đếm source load trên toàn cụm
```

Kỳ vọng cần đối chiếu:

1. **Caffeine local:** mỗi JVM có thể có một load riêng cho K.
2. **Redis shared, không có distributed coordination được xác minh:** có thể hai load cùng đi nguồn khi cả hai miss.
3. **Provider có cơ chế distributed single-flight riêng:** chỉ được tuyên bố nếu test cho thấy behavior phù hợp trong điều kiện thường **và failure cases**.
4. Khi Redis timeout/failover: fallback **không được tràn DB**, bất kể source load đếm được bao nhiêu ở trạng thái bình thường.

### Cách đếm source load

Đừng chỉ đếm `repository.load` bằng static `AtomicInteger` trong một JVM rồi gọi là counter toàn cụm. Dùng:

- Metric/counter được thu thập theo **mọi instance** và cộng tại hệ quan sát.
- Test source HTTP/DB proxy có một bộ đếm chung.
- Tracing có correlation ID và đo actual query execution.
- DB query logs/query count trong test môi trường cô lập.

**Đừng chuyển kết quả “16 request -> 1 load trong JVM A” thành “100 request -> 1 load trên cụm” khi chưa test B, C, D.**

## 19. Khi loader lỗi, follower có thể tạo retry storm mới

Một wave được coalesce:

```text
500 request K
    -> 1 loader K
    -> DB timeout sau 400ms
    -> 500 caller nhận lỗi
    -> 500 caller tự retry ngay
    -> wave miss mới
```

`sync=true` giúp giảm trùng tải **trong một lượt nạp thành công hoặc đang chạy**. Nếu loader thất bại, entry thường không được lưu như một hit thành công; những lời gọi sau có thể lại miss.

### Chính sách lỗi cần riêng

- **DB/HTTP timeout:** có thể retry trong ngân sách, không chuyển thành `NOT_FOUND`.
- **Business NOT_FOUND hợp lệ:** có thể dùng negative cache với TTL ngắn nếu ứng dụng đã thiết kế.
- **Authorization failure:** không được cache chung theo một key thiếu actor/role.
- **Serialization error:** nên alert, không coi là key vắng mặt.
- **Redis unavailable:** cần fallback/rate limit, không thử vô hạn.
- **Interrupt/cancellation:** khôi phục interrupt status và tuân thủ deadline.

Nếu hàng trăm follower cùng nhận lỗi rồi retry, cần **exponential backoff + jitter, circuit breaker, cooldown có kiểm soát, source bulkhead và deadline tổng**. Không để mỗi request từ chối kết quả lỗi rồi lập tức chạy loader mới như một hệ thống không có cache.

### Có nên cache exception?

Không nên lưu exception như một business cache hit chỉ để tránh retry. Với một số trường hợp, có thể có **failure cooldown** riêng nhưng phải biểu diễn `TEMPORARILY_UNAVAILABLE`, không đồng nghĩa `NOT_FOUND`. Quyết định cần dựa trên nghiệp vụ và áp thời hạn ngắn, không biến lỗi mạng thành kết luận dữ liệu.

## 20. `sync=true` và giá trị null/`Optional.empty()`

Đây là điểm dễ tạo lỗi khi chuyển từ `@Cacheable` thông thường sang `sync=true`.

Với caching thông thường, đôi khi người viết dùng:

```java
@Cacheable(
    cacheNames = "productById",
    key = "#p0",
    unless = "#result == null"
)
public ProductCard find(UUID id) {
    return repository.findCard(id).orElse(null);
}
```

Vì `unless` không dùng được cùng sync mode, không thể đơn giản thêm `sync=true` vào code này.

### Cần xác định kết quả âm rõ ràng

Ví dụ type nghiệp vụ:

```java
sealed interface ProductLookup
    permits FoundProduct, MissingProduct {}

record FoundProduct(ProductCard value) implements ProductLookup {}
record MissingProduct() implements ProductLookup {}
```

Nếu muốn cache `MissingProduct`, chọn **negative TTL** phù hợp và invalidation sau CREATE. Nếu chỉ cache `FoundProduct`, cần admission/adapter/provider có thể skip value sau load mà vẫn giữ behavior coalescing mong muốn, hoặc một lựa chọn khác thay `sync=true`.

**Không dùng chuỗi rỗng `""` làm `NOT_FOUND`** nếu nó cũng có thể là mô tả hợp lệ. Và không coi Redis nil, JSON `null`, Java null và business `NOT_FOUND` là cùng một trạng thái.

### Spring Cache null support tùy provider

- Caffeine native không lưu null như value bình thường.
- Spring adapter có thể dùng wrapper/sentinel cho cached null nếu được cấu hình.
- Redis Cache có lựa chọn như `disableCachingNullValues()`.
- `Optional.empty()` có thể được Spring Cache xử lý đặc biệt tùy phiên bản/hợp đồng cache operation.

Hãy **integration-test null, empty và Optional** trong cả hai trường hợp sync bật/tắt. Với `sync=true`, phải đặc biệt biết provider xử lý loader trả null thế nào và kết quả đó có bị lưu hay liên tục nạp lại.

## 21. `sync=true` không thay TTL, admission hoặc eviction

Một cấu hình Caffeine:

```java
Caffeine.newBuilder()
    .maximumWeight(64L * 1024 * 1024)
    .weigher((ProductKey key, ProductView value) ->
        Math.max(1, value.estimatedWeight()))
    .expireAfterWrite(Duration.ofSeconds(20))
    .build();
```

Caffeine có thể giúp cùng-key load một lần, nhưng:

- Một value quá lớn vẫn có thể gây heap pressure trước hoặc trong admission.
- L1 local ở 20 JVM có thể nhân value thành 20 bản.
- Entry có thể bị eviction **trước TTL**, tạo nhiều wave miss.
- TTL ngắn và nhiều key hết cùng lúc có thể tạo miss storm.
- `maximumWeight` dùng trọng số do ứng dụng tính, không phải giới hạn heap cứng.

Trong Redis, `maxmemory`, eviction policy, TTL và replication/network tạo các chi phí khác. Spring sync không tự đặt `maxmemory` hay giới hạn value theo bytes.

### Cache stampede có hai chiều

1. **Cùng key:** sync/coalescing hiệu quả.
2. **Nhiều key đồng thời:** dù mỗi key có đúng một loader, 10.000 key miss vẫn có thể gây 10.000 lần đọc nguồn.

**Không dùng `sync=true` thay source concurrency limit.** Cần thêm bulkhead, admission, TTL jitter và rate limit khi working set có nhiều key bị expire/evict.

## 22. Backpressure cho nhiều key và nhiều instance

Một bộ giới hạn nguồn đơn giản trong một JVM:

```java
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

class BoundedProductLoader {
    private final ProductRepository repository;
    private final Semaphore permits = new Semaphore(24);

    ProductCard load(ProductKey key) {
        boolean acquired = false;
        try {
            acquired = permits.tryAcquire(50, TimeUnit.MILLISECONDS);
            if (!acquired) {
                throw new SourceBusyException("source load budget exhausted");
            }
            return repository.loadCard(key);
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            throw new SourceBusyException("interrupted", interrupted);
        } finally {
            if (acquired) {
                permits.release();
            }
        }
    }
}
```

`SourceBusyException` và `ProductRepository` là ứng dụng tự định nghĩa; snippet cần constructor/import phù hợp. `tryAcquire(50ms)` chỉ giới hạn **thời gian chờ permit**, không hủy JDBC call sau 50 ms.

Nếu 20 JVM mỗi JVM cho phép 24 load đồng thời:

\[
L_{\text{max local limits, cluster}}=20\times24=480
\]

Nếu PostgreSQL chỉ chịu an toàn **200 concurrent loads**, cấu hình này chưa bảo vệ toàn cụm đủ. Có thể phân bổ per-instance quota, chọn rate limiter dùng chung hoặc đặt giới hạn tại gateway/source service, rồi đo dưới autoscale.

### Follower cũng tiêu tốn tài nguyên

Một loader K có thể chỉ chiếm một DB connection nhưng **2.000 follower** đang chờ vẫn chiếm thread/future/memory. Cần:

- Timeout chờ tối đa theo request deadline.
- Bounded queue/follower budget.
- Không hủy tác vụ shared bất cẩn nếu người khác còn cần.
- Phản hồi degraded/error khi quá tải.
- Metric số waiter và latency follower.

**Single-flight không miễn phí**; nó đổi duplicate source work thành **hàng chờ có kiểm soát**.

## 23. `sync=true` có dùng được cho asynchronous method không?

Spring Framework đã có những cải tiến cho xử lý `CompletableFuture` và một số return type bất đồng bộ/reactive trong các phiên bản mới, nhưng **khả năng thích nghi cache operation còn phụ thuộc phiên bản Spring và implementation cache**.

Không mặc định:

```java
@Cacheable(sync = true, cacheNames = "asyncProducts")
public CompletableFuture<ProductCard> loadAsync(UUID id) {
    ...
}
```

sẽ có cùng behavior với `ProductCard` đồng bộ trên mọi Spring Boot version/provider.

Những điều cần kiểm tra:

1. Spring version có hỗ trợ kiểu return và cache adaptation mong muốn không?
2. Cache provider có API async retrieval thích hợp không?
3. Cache có lưu **future/placeholder** hay **kết quả khi future hoàn tất**, theo hợp đồng version?
4. Cùng-key caller có chia sẻ công việc đang chạy không?
5. Một caller cancel có ảnh hưởng follower khác không?
6. Lỗi future có bị lưu thành cached failure không?
7. Loader thực tế có blocking JDBC call dù bọc `supplyAsync` không?
8. Executor/queue có bounded và có timeout không?

Ví dụ native Caffeine:

```java
AsyncLoadingCache<ProductKey, ProductCard> cache =
    Caffeine.newBuilder()
        .maximumSize(20_000)
        .buildAsync((key, executor) ->
            CompletableFuture.supplyAsync(
                () -> repository.loadCard(key),
                executor));
```

Nó minh họa việc nhiều caller trong cùng async cache có thể chia sẻ một future/load, **không phải bằng chứng Spring `sync=true` sẽ tương đương trên mọi provider**. Khi dùng reactive I/O, tránh gọi `block()` trong event-loop chỉ để ép vào cache đồng bộ.

## 24. Khóa phân tán: cân nhắc khi 20 JVM vẫn tạo 20 loads

Nếu nguồn rất đắt và 20 instance cùng miss một key, có thể thêm một **distributed load coordinator**.

Ý tưởng với Redis:

```text
Reader A/B/C:
  1. GET cached value -> miss
  2. Thử giành lock cho key K
  3. Leader thành công -> load nguồn, put cache có version guard
  4. Follower -> bounded wait, retry GET có backoff/jitter
  5. Leader release bằng owner token
```

Lệnh giành lease minh họa:

```redis
SET "load-lock:{tenant-A:p-42}" "random-owner-token" NX PX 3000
```

Release an toàn theo token:

```lua
-- KEYS[1] = lock key; ARGV[1] = token của holder
if redis.call('GET', KEYS[1]) == ARGV[1] then
    return redis.call('DEL', KEYS[1])
end
return 0
```

Cần lưu ý:

- Lock là **biện pháp giảm trùng tải**, không bảo đảm exactly-once trong mọi failure.
- Lease hết hạn khi leader còn chạy: leader khác có thể bắt đầu load.
- Client timeout sau `SET NX` chưa chắc biết lock đã được tạo hay chưa.
- Redis failover có thể ảnh hưởng lock state chưa replication đủ.
- Release bằng `DEL` không kiểm tra owner có thể xóa lock của holder mới.
- Follower phải có deadline; không busy-loop.
- Với Redis Cluster, các key cần multi-key script phải cùng hash slot phù hợp.
- Leader có thể trả revision cũ, cần version guard cho cache put.

**Đừng dùng Redis lock thay PostgreSQL transaction/idempotency** cho nghiệp vụ thanh toán, tồn kho hay quyền.

## 25. Fencing và stale fill: single-flight không xử lý kết quả cũ

Xét timeline:

```mermaid
sequenceDiagram
    participant A as Loader A
    participant DB as PostgreSQL
    participant W as Writer
    participant C as Cache
    A->>DB: SELECT product revision=17
    DB-->>A: Revision 17
    W->>DB: UPDATE revision=18; COMMIT
    W->>C: Invalidate K
    A->>C: Put K revision=17 sau khi bị xóa
    Note over C: Stale fill có thể xuất hiện
```

Ngay cả khi `sync=true` bảo đảm **chỉ một loader tại JVM A**, loader đó vẫn có thể nạp **rev17** trước commit rev18 rồi về muộn.

### Cache put không tự so revision

`@Cacheable` thường ghi kết quả method theo cache contract; nó không tự biết:

- DB đã commit revision cao hơn hay chưa.
- Cache vừa bị invalidate bởi event revision 18.
- Reader cần ít nhất revision 18.
- Replica DB nguồn đang lag.
- Một JVM khác đã có revision mới hơn.

Nếu có yêu cầu không ghi lùi, cần:

1. **Source revision** đúng đơn vị dữ liệu.
2. **CAS/put-if-newer** nguyên tử trong cache implementation phù hợp.
3. **Version floor/tombstone** nếu cần nhớ mốc revision dù value key bị xóa.
4. **Invalidation sau commit** với event/retry đủ tin cậy.
5. **Read-your-writes `minRevision`** cho những request phải thấy bản vừa ghi.

Với Redis, logic CAS có thể dùng Lua trên cùng slot khi có nhiều key; với Caffeine có thể dùng `asMap().compute` để so value đang tồn tại **trong một JVM**, nhưng không tự biết mốc bị xóa hay bản ở JVM khác.

**Routing/locking/single-flight đúng không chứng minh dữ liệu cache đúng.** Freshness vẫn phải được thiết kế riêng.

## 26. Transaction commit và cache eviction không được nhầm thứ tự

Một số method vừa có `@Transactional` vừa có cache annotation. Người viết dễ nghĩ cache eviction chắc chắn xảy ra **sau DB commit** chỉ vì `@CacheEvict` mặc định chạy sau method.

Thực tế, thứ tự giữa **Spring caching proxy và transaction proxy** phụ thuộc cấu hình/advice order và cách method được gọi. “Sau khi method chạy thành công” không tự đồng nghĩa “sau transaction thực sự commit” trong mọi cấu hình.

### Race do invalidate quá sớm

```text
T0 Writer bắt đầu transaction
T1 UPDATE product -> rev18 (chưa commit)
T2 Redis/Caffeine invalidate K
T3 Reader miss K, đọc DB rev17, cache put rev17
T4 Writer commit rev18
```

Lúc T4, cache có thể vẫn chứa rev17.

### Thiết kế sự kiện sau commit

Một mẫu:

```java
record ProductChanged(UUID tenantId, UUID productId, long revision) {}

@Component
class ProductInvalidationListener {
    private final ProductCacheInvalidator invalidator;

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void onChanged(ProductChanged event) {
        invalidator.invalidate(event.tenantId(),
                               event.productId(),
                               event.revision());
    }
}
```

Mã này là khung Spring cần imports/injection/publish event phù hợp. **After-commit listener nội bộ không tự bền vững**: app có thể crash sau commit nhưng trước listener, hoặc Redis có thể unavailable lúc invalidation. Với yêu cầu tin cậy, dùng outbox/CDC, retry có kiểm soát và reconciliation.

**`sync=true` không làm invalidate tự an toàn về thời điểm commit**, cũng không phát event tới mọi Caffeine instance.

## 27. Spring `CacheErrorHandler` không thay retry budget

Khi Redis timeout, serializer lỗi hoặc provider không sẵn sàng, application có thể dùng `CacheErrorHandler` hoặc một adapter tùy biến để quyết định xử lý lỗi cache.

Nhưng phân biệt rõ:

```text
Cache MISS:
    key vắng mặt một cách hợp lệ

Cache UNAVAILABLE:
    Redis connection timeout, failover, retry exhausted

Cache PROTOCOL ERROR:
    serializer lỗi, wrong type, key schema không khớp

Source NOT_FOUND:
    database đã xác nhận object không tồn tại
```

Nếu bắt mọi exception rồi trả `null`:

```java
try {
    return redisCacheRead(key);
} catch (Exception ex) {
    return null; // CỰC KỲ NGUY HIỂM nếu business diễn giải là NOT_FOUND
}
```

thì một Redis outage có thể biến thành hàng nghìn `404` sai hoặc hàng nghìn DB loads tràn nguồn.

### Khi `sync=true` và loader lỗi

Lỗi phát sinh bên trong `Callable` có thể được provider/cache abstraction bọc lại theo contract, ví dụ các exception liên quan value retrieval. Cần:

- Kiểm tra exception type/cause của provider/version thật.
- Không cache error thành value nghiệp vụ.
- Không swallow lỗi invalidation rồi commit offset event như đã thành công.
- Không để mọi follower retry cùng lúc.
- Có metrics lỗi cache *khác* metrics miss.

**CacheErrorHandler không tự tạo distributed lock, source semaphore hoặc durable retry.** Nó chỉ là một điểm tích hợp xử lý lỗi; chính sách nghiệp vụ phải được thiết kế thêm.

## 28. Cache key và quyền truy cập đặc biệt quan trọng với `sync=true`

Nếu cache key thiếu tenant:

```java
// KHÔNG AN TOÀN cho dữ liệu multi-tenant:
@Cacheable(cacheNames = "productCard", key = "#productId", sync = true)
public ProductCard read(UserPrincipal actor, UUID productId) {
    authorization.assertCanRead(actor, productId);
    return repository.loadVisible(actor, productId);
}
```

Hai actor thuộc hai tenant khác nhau nhưng có cùng productId có thể **bị gộp vào một loader**, sau đó cùng nhận một cache value, thậm chí caller thứ hai **không chạy thân method nên không được kiểm tra quyền**.

Vấn đề **không chỉ là cache hit sai**: single-flight có thể **chia sẻ kết quả của một caller cho caller khác** nếu key thiếu scope.

### Mẫu đúng hơn

```java
@Service
class AuthorizedProductFacade {
    private final ProductAuthorization authorization;
    private final CachedProductReader reader;

    public ProductCard read(UserPrincipal actor,
                            UUID tenantId, UUID productId) {
        authorization.assertCanRead(actor, tenantId, productId);
        return reader.read(tenantId, productId);
    }
}

@Service
class CachedProductReader {
    private final ProductRepository repository;

    @Cacheable(
        cacheManager = "caffeineCacheManager",
        cacheNames = "productCardL1",
        key = "#p0.toString() + ':' + #p1.toString()",
        sync = true
    )
    public ProductCard read(UUID tenantId, UUID productId) {
        return repository.loadCard(new ProductKey(tenantId, productId));
    }
}
```

Các bean cần constructor/injection/kiểu domain đầy đủ theo ứng dụng. Ý quan trọng:

- **Authorization ở façade luôn chạy trước lookup**, kể cả hit/follower.
- Key có `tenantId` và `productId`.
- Nếu payload còn phụ thuộc locale/role/priceTier/feature flag, key hoặc architecture phải phản ánh.
- Không đưa token/PII thô vào cache key/metric label.

**Một kết quả được gộp nhanh nhưng sai scope là lỗi bảo mật, không phải thành công về hiệu năng.**

## 29. `sync=true` trong hệ L1 Caffeine + L2 Redis

Một đường cache nhiều tầng:

```mermaid
flowchart LR
    A[API JVM A] --> LA[Caffeine A]
    B[API JVM B] --> LB[Caffeine B]
    LA -->|miss| R[(Redis L2)]
    LB -->|miss| R
    R -->|miss| DB[(PostgreSQL)]
```

Khi L1 sử dụng `@Cacheable(sync=true)`, mỗi JVM có thể gộp các request cùng key trước khi truy cập L2. Nhưng nếu L2 đang miss, vẫn có thể có nhiều JVM cùng load DB.

Quan trọng: **hai CacheManager được khai báo không tự tạo đường L1→L2**.

```java
@Bean CacheManager caffeineCacheManager() { /* ... */ }
@Bean CacheManager redisCacheManager() { /* ... */ }
```

Để có L1→L2 thật, cần một adapter/tiered cache implementation hoặc service orchestration:

```text
read K:
    L1 get
    nếu HIT hợp lệ -> return

    L2 get
    nếu HIT hợp lệ -> có thể promote vào L1 -> return

    coalesce/limit source load
    đọc nguồn
    chỉ put L2/L1 nếu dữ liệu đủ mới và admission cho phép
    return
```

### `sync=true` đang gộp ở tầng nào?

Nếu method `@Cacheable` chỉ bọc Caffeine L1 nhưng **loader method tự đọc Redis L2**, provider Caffeine có thể coalesce **cả đoạn L2+DB** trong một JVM. Đó là một cấu trúc hợp lý khi muốn local single-flight.

Nếu method chỉ bọc Redis L2, hiệu quả coalescing phụ thuộc Redis cache adapter. **Không mặc định mọi Redis manager cùng phối hợp toàn cụm.**

### L1 không được reset tuổi nguồn

Giả sử Redis L2 giữ value được nguồn xác nhận ở T=0 với hard deadline T=60; Caffeine L1 chỉ nhận nó ở T=55 và dùng TTL 20 giây. Nếu không giữ metadata, L1 có thể trả value tới T=75.

`sync=true` không sửa lỗi này. Cần giữ `validatedAt`/`hardExpiresAt` và source revision xuyên tầng, kiểm tra trước khi phục vụ hoặc giới hạn thời gian cư trú L1 đúng phần còn lại.

## 30. Redis Cluster và failover ảnh hưởng single-flight thế nào?

Khi Redis Cluster reshard hoặc failover, client có thể gặp:

- `MOVED` hoặc `ASK` vì slot owner đổi.
- `TRYAGAIN` trong quá trình migration.
- `CLUSTERDOWN` khi cụm không sẵn sàng.
- `READONLY` khi write tới node đã đổi role.
- Connection reset/timeout khi reconnect.
- Value mất hoặc bản cũ xuất hiện tùy replication/timing.

Một Cluster-aware client cần xử lý routing/redirect và **topology refresh** trong giới hạn. Nếu Redis miss/unavailable bị nhầm thành một kết quả, các JVM có thể đồng thời fallback xuống DB.

### Vì sao dùng sync vẫn có thể quá tải nguồn?

Giả sử:

```text
24 JVM
Mỗi JVM local sync cùng key -> tối đa 1 load/JVM trong wave
Key được hỏi liên tục, Redis L2 timeout
Nguồn chỉ chịu an toàn 8 concurrent queries cho key/operation đắt
```

Lúc đó **24 loader** vẫn vượt ngân sách nguồn 8. Local `sync=true` đã hoạt động đúng mà hệ thống vẫn có thể quá tải. Cần quota/bulkhead toàn service hoặc distributed coordination, không chỉ tăng max redirects hoặc retry Redis vô hạn.

**Đừng xem `MOVED` là business NOT_FOUND**; đó là tín hiệu route, không phải key vắng mặt trong DB.

## 31. Đo metrics gì để chứng minh `sync=true` có tác dụng?

Chỉ đo `cache_hit_rate` không đủ. Một cache hit sau lần đầu không chứng minh các request **đồng thời miss** đã chia sẻ loader.

| Metric | Trả lời câu hỏi |
| --- | --- |
| `cache_lookup_total{outcome="hit/miss/error"}` | Cache có thường xuyên hit không? |
| `source_load_started_total` | Bao nhiêu loader thực sự được gọi? |
| `source_load_completed_total{result="ok/error"}` | Loader thành công/thất bại bao nhiêu? |
| `source_load_inflight` | Bao nhiêu nguồn load cùng chạy? |
| `source_load_duration_seconds` p95/p99 | Leader làm việc mất bao lâu? |
| `cache_waiter_inflight` | Bao nhiêu caller đang chờ leader? |
| `cache_waiter_duration_seconds` p95/p99 | Follower đợi bao lâu? |
| `cache_wait_timeout_total` | Có bị cạn deadline vì chờ không? |
| `cache_eviction_total` | Key bị loại trước TTL nhiều không? |
| `redis_l2_get_rate`, `redis_timeout_total` | Local sync có giảm Redis hoặc lỗi gây fallback? |
| `db_query_qps`, `db_pool_wait` | Đã giảm tải nguồn thật chưa? |
| `cache_put_rejected_older_total` | Có stale loader bị chặn không? |
| `commit_to_visible_lag` | Freshness vẫn đạt SLO không? |
| JVM heap/GC và Redis memory | Coalescing/waiters/value gây tải RAM thế nào? |

Không mặc định Spring Cache/Caffeine `CacheStats` có sẵn metric **waiter count**. Thường phải instrument chính adapter/loader và request correlation để đo số follower.

### Coalescing ratio định nghĩa có điều kiện

Với một wave đồng nhất cùng key:

\[
R=1-\frac{N_{\text{actual source loads}}}
{N_{\text{cache-miss requests}}}
\]

Nếu 1.000 request cùng miss nhưng chỉ 10 source loads chạy:

\[
R=1-\frac{10}{1.000}=99\%
\]

Đây là **chỉ số minh họa theo wave**, không phải metric tổng quát có sẵn trong Spring. Tỷ lệ có thể gây hiểu sai nếu denominator trộn nhiều key, asynchronous refresh, negative result hoặc cache L2. Cần thống nhất cách đếm và so trước/sau trên cùng workload.

**Không đưa raw key/actor/tenant ID vào metric label không giới hạn**; dùng cache region, provider, outcome và sampling top-K có kiểm soát.

## 32. Ma trận test phải có trước khi chấp nhận provider

| Trường hợp | Kết quả cần kiểm chứng |
| --- | --- |
| `@Cacheable(sync=true)` gọi qua proxy, cache cold | Loader được gọi, result được cache |
| 16 thread cùng key, một JVM, loader bị chặn | Source load count theo contract provider, lý tưởng 1 |
| 16 thread khác key trong một JVM | Không bị serialize toàn cục ngoài ý muốn |
| 12 JVM cùng key miss | Source load count toàn cụm đo được; không mặc định 1 |
| Caffeine direct `cache.get` vs Spring adapter | Hiệu quả loader tương ứng, không nhầm AOP bug |
| RedisCache normal writer vs locking writer | Đo contention, source loads, throughput, latency |
| `sync=true` với `unless` | Cấu hình không hợp lệ được phát hiện, không coi là policy hợp lệ |
| `sync=true` với nhiều cache names | Từ chối/không dựa vào hành vi không được hỗ trợ |
| `sync=true` trộn `@CachePut` | Không dựa vào tổ hợp operation bị cấm |
| `condition=false` | Bypass theo tham số nếu được hỗ trợ đúng |
| Method self-invocation | Cache proxy không áp dụng theo đường này |
| Wrong CacheManager/region | Test fail rõ ràng, không ngầm dùng provider khác |
| Loader trả null | Cách cache/skip null theo provider được xác nhận |
| Loader trả `Optional.empty()` | Negative/null semantics rõ |
| Loader ném exception | Follower nhận lỗi phù hợp, không cache thành `NOT_FOUND` |
| Mọi follower retry ngay sau loader error | Backoff/circuit breaker ngăn retry storm |
| Loader chậm, hàng nghìn follower | Timeout, queue và heap nằm trong budget |
| 10.000 key khác nhau cùng miss | Source bulkhead giới hạn concurrency |
| Cache entry hết TTL đúng lúc wave load | Không chạy vô hạn hoặc deadlock |
| Invalidate trong lúc loader đang chạy | Stale fill xử lý theo hợp đồng dữ liệu |
| Writer commit rev18 sau loader đọc rev17 | MinRevision/version floor policy đúng |
| Hai tenant cùng ID | Không gộp kết quả sai tenant |
| Quyền actor thay đổi giữa hai request | Authorization vẫn chạy trên cache hit |
| Redis failover/timeout | Lỗi cache không biến thành miss/404 giả |
| Redis L2 hit từ instance khác | Không cần DB query, promotion L1 đúng deadline |
| Caffeine L1 còn rev17, L2 có rev18 | Không phục vụ stale vượt SLO |
| Source DB không sẵn sàng | Fail/degrade có kiểm soát, không retry vô hạn |
| Rolling deploy thay serializer | Cache key/value không giải mã nhầm version |
| Instance restart và cache cold | Không tạo DB stampede toàn cụm |

Với concurrency, dùng **barrier/latch và fault injection**; với Redis Cluster, dùng môi trường Redis thật/đại diện để thử timeout, failover, key migration. Một mock in-memory không thể chứng minh semantics locking/failover của Redis.

## 33. Quy trình điều tra khi `sync=true` “không hoạt động”

Nếu production vẫn thấy hàng nghìn truy vấn trùng sau khi bật `sync=true`, điều tra theo thứ tự:

1. **Có thật là cùng key?** Kiểm tra key generation, tenant, locale, request parameters và serialization.
2. **Cache có bị miss thật?** Đo TTL, eviction, invalidate events và hit/miss theo region.
3. **Method có đi qua Spring proxy?** Kiểm tra self-invocation, bean lifecycle, call site.
4. **Đúng `CacheManager` và cache name?** Lấy class của `Cache` runtime.
5. **Provider hỗ trợ `get(key,Callable)` thế nào?** Chạy test concurrency trực tiếp.
6. **Các request nằm trong cùng JVM hay khác JVM?** Caffeine không liên kết các JVM.
7. **Loader có bị bypass?** Tìm code path gọi repository rồi `cache.put` riêng.
8. **Có nhiều wave không?** Loader lỗi/hết hạn/evict ngay sau đó có thể kích hoạt wave khác.
9. **Có retry storm không?** Nhiều follower tự retry sau một loader failure.
10. **Key khác nhau nhưng nguồn giống nhau?** Single-flight theo cache key không biết hai key trỏ cùng query.
11. **Redis unavailable hay cluster redirect?** Không được coi lỗi là miss bình thường.
12. **Nguồn có giới hạn concurrency không?** Single-flight per-key không chặn nhiều key.
13. **Có stale fill/invalidation race?** Entry vừa put đã bị xóa vì commit mới.
14. **Metrics có gộp chính xác mọi JVM không?** Counter local không chứng minh kết quả toàn cụm.

Không đổi `sync=true` sang một global `synchronized` chỉ để kết quả test “một load” nếu điều đó khiến các key độc lập bị khóa và p99 tăng. Cần sửa **đúng phạm vi vấn đề**.

## 34. Bài tập tình huống: Spring Cache trên 20 JVM trong flash sale

Một nền tảng thương mại giả định:

```text
Spring Boot: 20 JVM
ProductCard:
  GET rate = 8.000 req/s
  Phần lớn cùng hỏi product p-42
  DB load product = 250ms
  Cache cold lúc T0

Caffeine L1:
  @Cacheable(sync=true)
  expireAfterWrite=15s
  maximumWeight theo heap budget từng JVM

Redis L2:
  Redis Cluster dùng chung
  Positive TTL = 60s
  Một số shard có thể timeout khi failover

PostgreSQL:
  nguồn dữ liệu có thẩm quyền
  an toàn tối đa 200 concurrent source loads toàn service

Nghiệp vụ:
  ProductCard hiển thị được stale trong freshness SLO
  Giá cuối và giữ hàng phải xác minh tại nguồn
  Tenant A và B có thể có cùng product ID
```

### Câu hỏi

1. `sync=true` khác `synchronized` ở đâu về thời điểm và phạm vi phối hợp?
2. Spring Cache gọi kiểu API nào để nhờ provider nạp một value khi miss?
3. Những hạn chế nào liên quan `unless`, nhiều cache và tổ hợp operation?
4. Nếu 2.000 request đến trong 250 ms trên 20 JVM, mỗi JVM trung bình nhận bao nhiêu?
5. Nếu Caffeine coalesce tốt, toàn cụm lý tưởng còn khoảng bao nhiêu lượt DB load trong một wave?
6. Tại sao không thể tuyên bố chỉ một lượt load **toàn cụm**?
7. Nếu Redis L2 cũng đang miss, shared cache có tự tạo distributed lock không?
8. Nếu Redis cache writer có tên “locking”, làm sao biết nó có gộp loader theo key/toàn JVM hay không?
9. Cách test nào phân biệt single-flight thật với 100 request tuần tự cache hit?
10. Nếu 10.000 key khác nhau cùng miss, `sync=true` giúp giới hạn tổng DB concurrency thế nào?
11. Một loader lỗi khiến 500 follower retry đồng loạt: cần thêm cơ chế nào?
12. Nếu một leader rev17 hoàn tất sau COMMIT rev18 và invalidation, có thể ghi lại bản cũ không?
13. Nếu giá cuối phải xác minh đúng thời điểm giao dịch, có nên quyết định từ một Caffeine hit không?
14. Vì sao kiểm tra quyền trong thân method `@Cacheable` có thể không chạy khi hit?
15. L1 nạp từ Redis lúc T=55 một value được nguồn xác nhận ở T=0, hard deadline T=60: có được đặt hạn tới T=70 không?
16. Những metric nào chứng minh giảm source loads mà không tăng p99 waiter/GC hoặc stale read?
17. Nếu một JVM có 24 permits và 20 JVM, tổng concurrent source loads tối đa theo những giới hạn local là bao nhiêu? Có đáp ứng DB budget 200 không?
18. Khi Redis Cluster failover trả `MOVED`/`CLUSTERDOWN`, đó có phải `NOT_FOUND` không?
19. Nếu muốn cache negative result nhưng `unless` bị cấm với `sync=true`, có những cách thiết kế nào?
20. Đâu là điểm nghiệm thu cuối cùng để khẳng định provider hiện tại hỗ trợ sync đúng với kỳ vọng?

### Gợi ý tính toán

Trong 250 ms:

\[
8.000\times0{,}25=2.000\text{ requests}
\]

Phân đều 20 JVM:

\[
2.000/20=100\text{ requests/JVM}
\]

Nếu Caffeine same-key coalescing hoàn chỉnh trong **một wave**, nguồn có thể giảm từ khoảng **2.000 xuống 20 lượt**. Nhưng mọi JVM độc lập nên **không phải 1** nếu thiếu distributed coordination.

Nếu mỗi JVM cho phép 24 source loads đồng thời:

\[
20\times24=480\text{ loads}
\]

480 vượt DB budget minh họa 200. Phải hạ/per-instance quota hoặc có giới hạn toàn service/source; `sync=true` không tự điều chỉnh theo DB budget.

**Độ mới:** invalidate sau commit và revision guard khi cần; hard deadline không được gia hạn khi copy L2→L1. **Bảo mật:** key chứa tenant và authorization trước caching proxy. **Khả dụng:** Redis failover là tình trạng cache, không tự tạo business `NOT_FOUND`.

### Checklist nghiệm thu `sync=true`

- [ ] Chỉ dùng `sync=true` ở `@Cacheable` operation được hỗ trợ.
- [ ] Không gắn `unless` cùng sync operation.
- [ ] Không khai báo nhiều cache name hoặc ghép cache operations không hỗ trợ.
- [ ] Method được gọi qua Spring caching proxy, không bị self-invocation.
- [ ] Runtime dùng đúng `CacheManager`, `Cache` implementation và phiên bản.
- [ ] Đã thử `get(key,Callable)` ở provider thật.
- [ ] Same-key multi-thread test cho thấy source invocation giảm đúng kỳ vọng.
- [ ] Different-key test xác nhận không có contention rộng gây p99 bất thường.
- [ ] Multi-JVM test đo source loads toàn cụm.
- [ ] Loader error, null/Optional và negative caching có semantics rõ.
- [ ] Có bounded retry/backoff, source bulkhead và follower timeout.
- [ ] Không dùng `sync=true` thay TTL, eviction, admission hay bộ nhớ dự phòng.
- [ ] Invalidation sau commit và stale-fill policy được kiểm thử.
- [ ] Không kéo dài hard deadline nguồn khi promote dữ liệu nhiều tầng.
- [ ] Authorization luôn chạy và cache key đúng tenant/representation.
- [ ] Nếu có Redis lock, có lease/owner token, failure recovery và version guard.
- [ ] Đo cache hit, actual source loads, waiter p99, DB QPS, heap/GC và freshness.
- [ ] Redis unavailable không bị nhầm thành cache miss hoặc `NOT_FOUND`.
- [ ] Có canary/rollback khi đổi `sync`, provider hoặc topology.

## Kết luận

**`@Cacheable(sync=true)` là một yêu cầu Spring gửi tới cache provider để phối hợp nạp giá trị khi nhiều caller cùng miss một key.** Nó không phải global `synchronized` của Java và không phải distributed lock. Caffeine thường hỗ trợ giảm loader trùng **trong một cache instance/JVM**; Redis shared cache giúp chia sẻ entry sau khi được nạp nhưng **không được mặc định** có một loader duy nhất trên toàn cụm. Khi dùng provider khác, phải kiểm tra `Cache.get(key, Callable)`, giới hạn annotation, lock scope và behavior thực tế bằng concurrency test.

Để ứng dụng DATA_CACHING đạt mục tiêu giảm độ trễ và tải nguồn, `sync=true` cần đi cùng **cache key đúng tenant, proxy interception hoạt động, TTL/eviction, nguồn bulkhead, follower deadline, retry có giới hạn, invalidation sau commit và version guard khi cần**. Chỉ khi đo được **số lần nạp nguồn thực, thời gian follower chờ, p95/p99, Redis/DB QPS và độ mới dữ liệu** mới có cơ sở kết luận đồng bộ cache đã có ích mà không đánh đổi tính đúng đắn.
