# Dùng @Cacheable để lưu kết quả phương thức

## 1. Một annotation có thể giảm bao nhiêu lần đọc nguồn?

Trong chương **Spring Cache** của module **DATA_CACHING**, ta cần giảm độ trễ và tải nguồn dữ liệu mà vẫn kiểm soát **tính đúng đắn, độ mới và dung lượng**. Spring cung cấp abstraction cho cache ở cấp phương thức; annotation `@Cacheable` là một cách khai báo rằng **kết quả của một lời gọi có thể được tái sử dụng cho những lời gọi sau với cùng cache key**.

Giả sử một endpoint truy vấn tên sản phẩm:

~~~http
GET /products/42/summary
~~~

Nếu mỗi request đều chạy SQL, 500 request/giây tới một sản phẩm hot có thể tạo nhiều lần query trùng. Khi cache kết quả phương thức:

~~~java
@Cacheable(cacheNames = "productSummary", key = "#p0 + ':' + #p1")
public ProductSummary getSummary(String tenantId, long productId) {
    return productRepository.loadSummary(tenantId, productId);
}
~~~

thì **lần gọi đầu** với key `t17:42` có thể chạy repository và lưu `ProductSummary`; **lần gọi sau** cùng key có thể lấy kết quả từ cache mà không thực thi thân phương thức.

~~~mermaid
sequenceDiagram
    participant C as HTTP Controller
    participant P as Spring Cache Proxy
    participant K as Cache Provider
    participant S as Product Service
    participant D as Database
    C->>P: getSummary(t17,42)
    P->>K: get(productSummary,t17:42)
    K-->>P: MISS
    P->>S: Gọi thân getSummary
    S->>D: SELECT Product 42
    D-->>S: ProductSummary rev10
    S-->>P: DTO rev10
    P->>K: put(t17:42, DTO rev10)
    P-->>C: DTO rev10
    C->>P: getSummary(t17,42) lần nữa
    P->>K: get(productSummary,t17:42)
    K-->>P: HIT rev10
    P-->>C: DTO rev10, bỏ qua thân phương thức
~~~

**Điểm cốt lõi:** `@Cacheable` không có nghĩa cứ gọi method là tự cập nhật cache. Trên đường **HIT**, Spring có thể **không chạy thân phương thức**, vì thế database, logging hay authorization đặt *chỉ trong thân phương thức* cũng có thể không được thực thi ở lần hit.

### Kết quả cần đạt sau bài học

1. Cấu hình `@EnableCaching`, `CacheManager` và `@Cacheable` để cache kết quả phương thức đọc.
2. Giải thích đúng luồng `HIT`, `MISS`, `PUT`, value trả về và sự khác nhau giữa Spring Cache abstraction với Caffeine/Redis.
3. Thiết kế key có tenant, ID, locale hoặc context khi value phụ thuộc các chiều đó; biết cách dùng SpEL và `KeyGenerator`.
4. Chọn `condition`, `unless`, `sync`, TTL và capacity theo workload.
5. Nhận diện lỗi proxy/self-invocation, mutation, cache stampede, stale-fill và vấn đề transaction/invalidation.
6. Kiểm thử bằng lời gọi qua Spring bean thật; đo hit rate, DB QPS, API p95/p99, memory và freshness.

## 2. @Cacheable thực sự làm gì?

### 2.1. Spring Cache là abstraction, không phải một cache server

**Spring Cache** cung cấp các annotation và API `Cache`/`CacheManager` để tổ chức cách ứng dụng sử dụng cache. Nó không tự chọn Redis, tự cài Caffeine, tự sinh TTL hay tự xây hệ đa tầng.

| Thành phần | Vai trò |
| --- | --- |
| `@EnableCaching` | Kích hoạt infrastructure nhận diện các cache annotation trên bean theo cơ chế cấu hình hiện tại |
| `@Cacheable` | Cho phép tìm kết quả theo cache key; khi HIT có thể không chạy method body |
| `CacheManager` | Tìm và quản lý các instance `Cache` theo tên |
| `Cache` | Interface đọc, ghi, evict entry qua một cache provider |
| `CaffeineCacheManager` | Cache local trong **heap của JVM** dùng Caffeine |
| `RedisCacheManager` | Cache dùng chung qua Redis, phải qua network/serializer |
| `KeyGenerator` | Quyết định key nếu không khai báo key SpEL riêng |
| `CacheResolver` | Xác định cache nào dùng cho lời gọi theo cấu hình |

Một lời gọi `getSummary` được Spring proxy/interceptor xử lý. Nếu có entry tương ứng, kết quả cache được trả; nếu không, method chạy và kết quả có thể được put vào cache. Tất cả phải tuân thủ `condition`, `unless`, null policy và lỗi provider.

### 2.2. Cache key là phần của hợp đồng phương thức

Giả sử:

~~~java
getSummary("t17", 42L)
getSummary("t18", 42L)
~~~

Đây là **hai yêu cầu khác nhau** nếu tenant quyết định nội dung. Nếu key chỉ là product ID, người dùng ở `t18` có thể nhận DTO đã cache của `t17`. Đây không chỉ là vấn đề hit rate mà là lỗi **phân tách dữ liệu và bảo mật**.

Lời gọi chỉ được chia sẻ một cache entry khi **với cùng key, kết quả có thể dùng lại an toàn theo cùng các giả định nghiệp vụ**.

### 2.3. Hit/miss không tự nói kết quả còn mới

~~~text
Database Product42 revision 12
Cache Product42 revision 11, TTL còn 30 giây
GET cache -> HIT
~~~

Một HIT chỉ cho biết key đang có value tại provider. Spring Cache **không tự kiểm revision với DB**, không biết writer vừa commit và không tự invalidate danh sách phụ thuộc. TTL, explicit invalidation, transaction boundaries và version guard phải được thiết kế riêng.

### 2.4. Cache hit không loại bỏ mọi công việc

Ngay cả khi HIT:

- Spring vẫn phải tạo key/resolve cache.
- Redis-backed cache cần network GET và deserialize; Caffeine-backed cache thường local RAM.
- Có thể vẫn cần kiểm tra authentication/authorization ở lớp bên ngoài.
- DTO vẫn cần mapping/serialize thành HTTP response.
- Có thể phát sinh code ở controller/filter/interceptor không thuộc thân method được cache.

Vì vậy đo latency **toàn endpoint** và Redis/DB QPS, không chỉ thấy repository không chạy rồi suy API đã nhanh.

## 3. Ví dụ Spring Boot + Caffeine: từ zero cache đến @Cacheable

Dùng **Caffeine** để minh họa vì có thể chạy một JVM mà không cần Redis. Cần dependency Spring caching và Caffeine tương thích với dự án, thường gồm Spring Boot cache starter và thư viện Caffeine. Ví dụ dưới đây giả định cấu hình Java và các import tương ứng.

### 3.1. Bật caching và tạo CacheManager

~~~java
import java.time.Duration;
import org.springframework.cache.CacheManager;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import com.github.benmanes.caffeine.cache.Caffeine;

@Configuration
@EnableCaching
public class ProductCacheConfig {
    @Bean
    public CacheManager cacheManager() {
        CaffeineCacheManager manager =
            new CaffeineCacheManager("productSummary");

        manager.setCaffeine(Caffeine.newBuilder()
            .maximumSize(20_000)
            .expireAfterWrite(Duration.ofMinutes(2))
            .recordStats());

        return manager;
    }
}
~~~

Giải thích:

- `@EnableCaching` bật xử lý caching cho các Spring beans thuộc phạm vi cấu hình.
- `productSummary` là **tên cache logic**, không phải tên bảng database.
- `maximumSize(20_000)` là giới hạn **số entry**, không phải 20.000 byte hay 20.000 MiB.
- `expireAfterWrite(2 phút)` đặt tuổi entry của Caffeine từ lần ghi/cập nhật.
- `recordStats()` cho phép lấy hit/miss/load/eviction ở Caffeine nếu binding/quan sát được thiết lập.

Nếu service chạy trên **ba JVM**, mỗi JVM có một `CaffeineCacheManager` riêng và một tập entry riêng. Annotation này **không tự đồng bộ Caffeine giữa các tiến trình**.

### 3.2. Tạo DTO và service đọc dữ liệu

~~~java
public record ProductSummary(
    long id,
    String name,
    String currency,
    long priceMinorUnits,
    long revision
) {}
~~~

~~~java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class ProductQueryService {
    private final ProductRepository repository;

    public ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productSummary",
        key = "#p0 + ':' + #p1 + ':' + #p2",
        unless = "#result == null"
    )
    public ProductSummary getSummary(
            String trustedTenantId, long productId, String currency) {

        // Chỉ chạy khi không có entry phù hợp hoặc không được dùng cache.
        return repository.findSummary(
            trustedTenantId, productId, currency);
    }
}
~~~

`ProductRepository` là interface của ứng dụng:

~~~java
public interface ProductRepository {
    ProductSummary findSummary(
        String trustedTenantId, long productId, String currency);
}
~~~

Một lời gọi:

~~~java
productQueryService.getSummary("t17", 42L, "VND");
~~~

dùng key logic `t17:42:VND`. Trên đường MISS, method chạy; Spring cache kết quả không null. Trên đường HIT, repository không cần chạy lại **nếu entry chưa hết hạn và không bị eviction/invalidation**.

Cần lưu ý:

- `trustedTenantId` phải lấy từ **security context đã xác thực**, không chấp nhận mọi tenant do client khai báo.
- Currency/locale phải nằm trong key khi giá trị trả về khác theo chúng.
- DTO nên **bất biến**; tránh sửa trực tiếp value được Caffeine giữ.
- Nếu data thay đổi trước TTL, vẫn cần invalidation sau khi cập nhật DB.
- Các loại tiền, số tiền, quyền truy cập và hiển thị giá phải theo mô hình nghiệp vụ đáng tin, không coi cache là nguồn chính thức.

### 3.3. Gọi qua Spring bean được proxy

~~~java
@RestController
@RequestMapping("/products")
public class ProductController {
    private final ProductQueryService productQueryService;

    public ProductController(ProductQueryService productQueryService) {
        this.productQueryService = productQueryService;
    }

    @GetMapping("/{id}/summary")
    public ProductSummary get(
            @PathVariable long id, Authentication authentication) {

        String tenantId = trustedTenantOf(authentication);
        return productQueryService.getSummary(tenantId, id, "VND");
    }

    private String trustedTenantOf(Authentication authentication) {
        // Ánh xạ từ principal/claims đã được xác minh:
        throw new UnsupportedOperationException(
            "Implement using your application's security context");
    }
}
~~~

Đây là **mã khung mang tính học tập**, không phải endpoint có thể triển khai ngay: cần import, xác minh phân quyền và triển khai `trustedTenantOf` theo security model thật. Điểm quan trọng là controller gọi **Spring-managed bean** `ProductQueryService`, giúp proxy/interceptor có cơ hội thực hiện `@Cacheable`.

### 3.4. Xác minh bằng số lần query nguồn

Một phép thử đơn giản cần thấy:

~~~text
Lần gọi 1: getSummary(t17,42,VND) -> MISS -> repository gọi 1 lần
Lần gọi 2: getSummary(t17,42,VND) -> HIT  -> repository vẫn 1 lần
Lần gọi 3: getSummary(t17,43,VND) -> MISS -> repository tổng 2 lần
Lần gọi 4: getSummary(t18,42,VND) -> MISS -> repository tổng 3 lần
Lần gọi 5: getSummary(t17,42,USD) -> MISS -> repository tổng 4 lần
~~~

Đây là **kỳ vọng trong điều kiện cache chưa hết TTL/không eviction và chỉ một thread**, không phải cam kết số lần chạy trong production. Khi cache là best-effort, entry có thể hết hạn, bị loại do capacity hoặc provider lỗi giữa các lần gọi.

## 4. Cache key: mặc định và SpEL

### 4.1. Nếu không khai báo key, Spring tạo gì?

Với `SimpleKeyGenerator` mặc định của Spring Cache:

| Số tham số method | Key thường được tạo |
| --- | --- |
| Không tham số | `SimpleKey.EMPTY` |
| Một tham số | Chính giá trị tham số đó |
| Nhiều tham số | `SimpleKey` chứa các tham số theo thứ tự |

Ví dụ:

~~~java
@Cacheable("productSummary")
public ProductSummary find(long productId) { ... }
~~~

Key mặc định thường là `productId`. Nếu cache name `productSummary` được dùng chung cho **hai method** có cùng kiểu key nhưng trả về projection khác, có thể xảy ra collision nghiệp vụ. Cache name + key phải phản ánh phạm vi giá trị, không giả định mỗi method luôn có namespace riêng.

Lưu ý đối tượng làm tham số phải có `equals/hashCode` ổn định và phù hợp trong cache local. Với Redis, serializer/key conversion có thêm ràng buộc: đừng giả định mọi POJO hoặc composite key đều được chuyển thành chuỗi phù hợp giữa các ứng dụng.

### 4.2. Viết key bằng SpEL

Spring Cache hỗ trợ Spring Expression Language:

~~~java
@Cacheable(
    cacheNames = "productSummary",
    key = "#p0 + ':' + #p1"
)
public ProductSummary find(String tenantId, long productId) { ... }
~~~

- `#p0` / `#a0` là tham số thứ nhất, `#p1` / `#a1` là tham số thứ hai.
- `#root.args[0]` cũng truy cập tham số.
- `#root.methodName`, `#root.targetClass` có thể dùng khi tạo key theo ngữ cảnh method.
- `#tenantId` là cách tham chiếu theo **tên tham số** khi thông tin tên có sẵn trong bytecode/cấu hình biên dịch (ví dụ `-parameters`); `#p0` ít phụ thuộc metadata tên hơn.
- `#result` chỉ có ở những giai đoạn expression được phép dùng kết quả, như `unless`; không dùng nó để tính key **trước khi** method chạy.

### 4.3. Key cần chứa các chiều làm value khác nhau

Một projection có thể phụ thuộc:

~~~text
tenantId + productId + locale + currency + permission-scope + schemaVersion
~~~

Không phải mọi key đều cần tất cả. Quy tắc là **đưa vào những chiều thật sự làm kết quả khác nhau**:

- Cùng ID nhưng khác tenant: tách key để tránh rò dữ liệu.
- Cùng sản phẩm nhưng locale khác: tách khi content đã được bản địa hóa.
- Tiền tệ/giá bán khác theo kênh: tách hoặc cache projection không chứa giá cá nhân hóa.
- Nội dung phụ thuộc quyền/role: cần phạm vi an toàn, không đơn giản cache theo product ID.
- Schema DTO thay đổi: namespace/version để tránh đọc payload không tương thích.

Ngược lại, đưa `requestId`, `traceId` hay timestamp hiện tại vào key khi output không phụ thuộc chúng sẽ tạo gần như mỗi request một key và **phá hit rate**.

### 4.4. Chọn key generator khi SpEL quá phức tạp

Có thể dùng `KeyGenerator` có tên:

~~~java
@Bean("productKeyGenerator")
KeyGenerator productKeyGenerator() {
    return (target, method, params) -> {
        String tenant = (String) params[0];
        long productId = (Long) params[1];
        String currency = (String) params[2];

        return "product:v2:tenant=" + tenant
            + ":id=" + productId
            + ":currency=" + currency;
    };
}
~~~

~~~java
@Cacheable(
    cacheNames = "productSummary",
    keyGenerator = "productKeyGenerator"
)
public ProductSummary getSummary(
    String tenantId, long productId, String currency) { ... }
~~~

Ví dụ giả định method đúng thứ tự và kiểu tham số như trên. Trong thực tế, tránh casting tùy tiện và validate key components; chọn một **key contract** được test thống nhất giữa read/evict/write. `key` và `keyGenerator` là **hai lựa chọn thay thế**, không chỉ định đồng thời cho cùng một annotation.

## 5. @Cacheable attributes quan trọng nhất

| Attribute | Tác dụng | Điểm cần kiểm tra |
| --- | --- | --- |
| `cacheNames` / `value` | Tên một hoặc nhiều cache logic | Khác cache provider/namespace vật lý |
| `key` | Biểu thức SpEL tạo cache key | Scope, collision, null, serializer |
| `keyGenerator` | Bean sinh key thay cho `key` | Phải ổn định, test read/evict |
| `condition` | Quyết định **trước khi gọi method** có sử dụng caching hay không | Không phụ thuộc `#result` |
| `unless` | Quyết định **sau khi method trả kết quả** có bỏ qua ghi cache không | Có thể kiểm tra `#result`; không hỗ trợ với `sync=true` |
| `cacheManager` | Chỉ định bean CacheManager | Phải có cache name và semantics mong đợi |
| `cacheResolver` | Chọn cache động theo lời gọi | Không cấu hình mâu thuẫn với `cacheManager` |
| `sync` | Yêu cầu provider hỗ trợ điều phối miss cùng key | Không tự thành distributed lock |

### 5.1. condition được kiểm tra trước method

~~~java
@Cacheable(
    cacheNames = "productSummary",
    key = "#p0 + ':' + #p1",
    condition = "#p1 > 0"
)
public ProductSummary getSummary(String tenantId, long productId) {
    return repository.findSummary(tenantId, productId);
}
~~~

Nếu `productId <= 0`, Spring không dùng caching cho lời gọi theo điều kiện này; method vẫn có thể chạy (và phải có validation nghiệp vụ cần thiết). `condition` **không biến input không hợp lệ thành 400** và không thay thế parameter validation.

### 5.2. unless quyết định có giữ kết quả hay không

~~~java
@Cacheable(
    cacheNames = "productSummary",
    key = "#p0 + ':' + #p1",
    unless = "#result == null"
)
public ProductSummary getSummary(String tenantId, long productId) {
    return repository.findSummary(tenantId, productId);
}
~~~

Nếu repository trả null, `unless` khiến giá trị đó không được lưu trong cache. Vì vậy mỗi lần yêu cầu một ID không tồn tại có thể tiếp tục đọc DB; muốn negative caching thì cần marker và TTL ngắn có điều kiện.

Có thể dùng `unless` để không cache response vượt kích thước hoặc không phù hợp, nhưng **SpEL vẫn phải đánh giá một object vừa được tạo**. Không dùng `unless` để che giấu lỗi authorization hay giữ một shared mutable object trong cache.

### 5.3. condition và unless không giống nhau

~~~text
condition == false
    -> không dùng cache cho lời gọi
    -> method chạy bình thường

condition == true, cache MISS, method trả value
    -> unless == true: không ghi result vào cache
    -> unless == false: ghi result theo provider
~~~

Nếu cache đã có HIT và điều kiện `condition` cho phép, Spring có thể trả HIT mà **không chạy method**, nên `unless` không có cơ hội đánh giá một kết quả mới. Đây là lý do điều kiện dữ liệu động như “revision đang là mới nhất” không thể bảo đảm chỉ bằng một `unless` khi value cũ vẫn HIT.

### 5.4. Chọn đúng CacheManager

Trong ứng dụng có nhiều cache manager:

~~~java
@Cacheable(
    cacheManager = "redisCacheManager",
    cacheNames = "productSummary",
    key = "#p0 + ':' + #p1"
)
public ProductSummary getSummary(
    String tenantId, long productId) { ... }
~~~

Tên bean chỉ minh họa. Nếu bean mặc định không phải provider mong muốn, có thể cache vào Caffeine local thay vì Redis chia sẻ hoặc ngược lại, dẫn tới sai kỳ vọng về TTL, độ trễ, memory và invalidation. Kiểm tra thực tế `CacheManager` và key vật lý, không suy từ annotation alone.

## 6. Bẫy proxy và self-invocation: vì sao thấy annotation nhưng method vẫn chạy?

Mặc định, Spring Cache thường hoạt động nhờ **proxy-based interception**. Chỉ những lời gọi đi qua proxy thích hợp mới kích hoạt logic caching.

### 6.1. Lời gọi qua bean khác: thường đúng đường

~~~java
@Service
public class ProductFacade {
    private final ProductQueryService queryService;

    public ProductFacade(ProductQueryService queryService) {
        this.queryService = queryService;
    }

    public ProductSummary load(String tenant, long id) {
        return queryService.getSummary(tenant, id, "VND");
    }
}
~~~

Nếu `ProductQueryService` là bean được Spring quản lý và caching được bật, `ProductFacade` gọi qua reference proxy phù hợp sẽ dùng `@Cacheable`.

### 6.2. Lời gọi nội bộ cùng object: có thể bỏ qua cache

~~~java
@Service
public class ProductQueryService {
    public ProductSummary getFromFacade(String tenant, long id) {
        return getSummary(tenant, id, "VND"); // self-invocation
    }

    @Cacheable(cacheNames = "productSummary")
    public ProductSummary getSummary(
            String tenant, long id, String currency) {
        return repository.findSummary(tenant, id, currency);
    }
}
~~~

Trong proxy mode điển hình, `this.getSummary(...)` không đi qua Spring cache proxy; method body có thể chạy mỗi lần dù trên method có annotation.

**Hướng xử lý đơn giản:** tách method cache vào một Spring bean khác và gọi bean đó bằng dependency injection. Không tự tạo object bằng `new ProductQueryService(...)` rồi kỳ vọng proxy intercept. Dùng AspectJ weaving hoặc giải pháp gọi proxy đặc biệt chỉ khi nhóm hiểu rõ chi phí và ràng buộc, không phải mặc định.

### 6.3. Visibility, final method và initialization

- Ưu tiên cache trên **public method** của bean; non-public/private method có giới hạn và phụ thuộc proxy/weaving mode.
- `final` class/method có thể không phù hợp với class-based proxy, tùy kiểu proxy; không giả định mọi phương thức đều intercept được.
- Gọi trong constructor hoặc giai đoạn khởi tạo bean **không nên kỳ vọng** cache proxy đã hoạt động đầy đủ.
- Gọi trên object do `new` tạo, test mock không được đưa qua Spring context hoặc self-invocation có thể bỏ interception.
- Khi dùng interface/JDK proxy hoặc class-based proxy, cần kiểm chứng việc đặt annotation đúng nơi được framework nhận diện theo cấu hình/version.

**Bài test cache phải gọi qua Spring context**, không chỉ unit test trực tiếp method body rồi kết luận `@Cacheable` không hoạt động.

## 7. TTL và dung lượng: @Cacheable không tự định nghĩa thời hạn entry

`@Cacheable` xác định cách Spring tra cứu và lưu kết quả phương thức, nhưng **không có tham số TTL chuẩn chung** theo cú pháp `@Cacheable(ttl=120)`. **Thời hạn và capacity phụ thuộc CacheManager/cache provider**.

### 7.1. Caffeine: cache trong JVM heap

~~~java
CaffeineCacheManager manager =
    new CaffeineCacheManager("productSummary");

manager.setCaffeine(Caffeine.newBuilder()
    .maximumSize(20_000)
    .expireAfterWrite(Duration.ofSeconds(90))
    .recordStats());
~~~

- `expireAfterWrite(90 giây)`: entry hết hạn theo thời gian kể từ lần ghi, **không phải từ DB commit**.
- `maximumSize` giới hạn số entry, **không phải giới hạn byte heap**.
- `maximumWeight` kết hợp `weigher` phù hợp nếu value size chênh lệch lớn; đây là lựa chọn thay thế `maximumSize`.
- `expireAfterAccess` loại key không được đọc, nhưng hot key liên tục hit có thể sống rất lâu; không phù hợp làm giới hạn freshness duy nhất.
- `recordStats()` giúp theo dõi hit/miss/load/eviction, nhưng không tự đo retained heap.

Một JVM giữ object graph lớn trong cache có thể tăng long-lived heap, allocation churn và GC pressure. Chọn capacity dựa trên hit-rate gain, API p95/p99, GC và memory headroom.

### 7.2. Redis: cache dùng chung qua mạng

Một cấu hình khái quát với Spring Data Redis:

~~~java
RedisCacheConfiguration config =
    RedisCacheConfiguration.defaultCacheConfig()
        .entryTtl(Duration.ofSeconds(90))
        .disableCachingNullValues();

RedisCacheManager manager =
    RedisCacheManager.builder(redisConnectionFactory)
        .cacheDefaults(config)
        .build();
~~~

Ví dụ lược bỏ imports, serializer, key prefix và cấu hình kết nối. `redisConnectionFactory` là bean do ứng dụng tạo/config; API chi tiết có thể khác theo Spring Data Redis version. Production cần kiểm tra typed serializer, compatibility và key namespace.

- TTL khiến Redis hết hạn entry và trả MISS sau khi key không còn hợp lệ.
- `maxmemory-policy` có thể **evict key trước TTL** nếu thiếu RAM.
- `noeviction` hoặc thiếu ứng viên eviction có thể làm `SET` thất bại bằng lỗi OOM.
- Redis GET có network RTT, client connection wait, payload/codec và server work.
- Redis dùng chung cho nhiều JVM nhưng không tự biết DB transaction vừa commit.

### 7.3. TTL, eviction và invalidation khác nhau

| Cơ chế | Nguyên nhân | Hệ quả |
| --- | --- | --- |
| TTL expiration | Thời gian sống chạm hạn | Entry trở thành MISS |
| Capacity eviction | Cache thiếu budget size/weight/RAM | Entry có thể bị loại trước TTL |
| Business invalidation | Dữ liệu nguồn thay đổi | Xóa/version hóa key phụ thuộc |
| Refresh | Ứng dụng nạp lại có chủ đích | Có thể đổi value và reset TTL |

Nếu sản phẩm được sửa ở giây thứ 10 nhưng cache TTL 90 giây, `@Cacheable` không tự biết bản cũ đã lỗi thời. Với dữ liệu cần read-after-write mạnh, dùng đường đọc/kiểm version authoritative khi cần; đừng tăng TTL để giảm DB QPS mà vi phạm freshness contract.

## 8. sync=true và cache stampede: nhiều request cùng MISS

### 8.1. Không có sync: một hot key có thể nạp nhiều lần

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant C as Cache
    participant DB as Database
    A->>C: get(product:42)
    B->>C: get(product:42)
    C-->>A: MISS
    C-->>B: MISS
    A->>DB: load rev10
    B->>DB: load rev10
    DB-->>A: ProductSummary
    DB-->>B: ProductSummary
    A->>C: put(rev10)
    B->>C: put(rev10)
~~~

Hai lời gọi đồng thời thấy MISS trước khi một bên hoàn tất method. Cả hai cùng query nguồn. Khi có hàng trăm request, đây là **cache stampede**, làm DB QPS, allocation và API p99 tăng, dù hit rate theo giờ vẫn có thể rất cao.

### 8.2. Yêu cầu đồng bộ nạp với sync=true

~~~java
@Cacheable(
    cacheNames = "productSummary",
    key = "#p0 + ':' + #p1",
    sync = true
)
public ProductSummary getSummary(String tenantId, long productId) {
    return repository.findSummary(tenantId, productId);
}
~~~

`sync=true` yêu cầu provider hỗ trợ điều phối việc tính value khi nhiều thread cùng miss một key. Với Caffeine local, nó có thể giúp tránh loader trùng **trong một JVM**.

**Giới hạn quan trọng:**

- Không khẳng định `sync=true` tạo **distributed lock toàn cụm** trên Redis hoặc giữa nhiều JVM. Phạm vi đồng bộ phụ thuộc provider/adapter và phải kiểm thử.
- `sync=true` yêu cầu một cache, không dùng chung với `unless` và không kết hợp các cache operation khác theo giới hạn của Spring Cache.
- Loader chậm khiến request khác phải chờ; cần deadline, timeout và giới hạn nguồn load.
- Một loader exception phải có đường xử lý lỗi; không tự coi nó là cached result.
- Invalidation xen giữa load/put vẫn có thể gây **stale-fill**, `sync` không thay revision guard.
- 1.000 key khác nhau cùng MISS vẫn có thể tạo 1.000 loader; cần budget concurrency/rate tổng.

### 8.3. TTL jitter, early refresh và single-flight giải quyết rủi ro khác nhau

| Kỹ thuật | Hữu ích khi | Không tự giải quyết |
| --- | --- | --- |
| TTL jitter | Nhiều key hết hạn cùng lúc | Stampede trên một hot key |
| Single-flight local | Nhiều thread trong một JVM cùng miss một key | Nhiều JVM đồng thời miss |
| Distributed coordination | Nhiều JVM cùng load một key | Correctness nếu leader cũ put stale |
| Early refresh | Muốn tránh cold miss ở hot key | Tải nền nếu không có budget |
| Bounded fallback | Redis/source gặp burst | Tính mới nếu trả stale tùy tiện |

Không dùng `sync=true` để che giấu việc key quá rộng, TTL quá ngắn hoặc preload ồ ạt. Nó là một công cụ phối hợp load, không phải chiến lược consistency trọn vẹn.

## 9. Khi dữ liệu đổi: @Cacheable không tự xóa kết quả cũ

### 9.1. Cache hit sau writer commit vẫn có thể stale

~~~text
T0: getSummary(t17,42,VND) -> cache Product rev10
T1: writer đổi tên, DB COMMIT Product rev11
T2: getSummary(t17,42,VND) -> HIT rev10 nếu chưa invalidate
~~~

`@Cacheable` chỉ kiểm tra key trong cache. Nó **không theo dõi SQL UPDATE**, không biết writer nào vừa commit và không biết entry danh sách/search nào phụ thuộc một sản phẩm. Khi result của method thay đổi, ứng dụng cần **evict, update hoặc version hóa** các key liên quan.

### 9.2. @CacheEvict để loại entry theo đúng key

~~~java
@CacheEvict(
    cacheNames = "productSummary",
    key = "#p0 + ':' + #p1 + ':' + #p2"
)
public void evictSummary(
        String tenantId, long productId, String currency) {
    // Minh họa cache operation, không chứa code update DB.
}
~~~

`@CacheEvict` yêu cầu cache loại entry. Mặc định `beforeInvocation=false`, eviction diễn ra sau khi method được gọi thành công theo interceptor. Nhưng **“sau khi method trả về” không tự bảo đảm “sau khi transaction DB đã commit”**: cần kiểm tra cấu hình transaction advice/cache advice và đường thực tế.

`allEntries=true` có thể clear toàn cache; thao tác này dễ gây burst MISS và DB overload. Không dùng để sửa việc thay một sản phẩm nếu có thể xác định key/nhóm phụ thuộc chính xác.

### 9.3. Chọn thời điểm sau commit

Một cách minh họa là phát event nội bộ trong DB transaction rồi xử lý khi transaction commit:

~~~java
@Service
public class ProductCommandService {
    private final ProductRepository repository;
    private final ApplicationEventPublisher events;

    // Constructor và imports được lược bỏ.
    @Transactional
    public void rename(String tenant, long id, String name) {
        ProductChanged change =
            repository.renameAndReturnChange(tenant, id, name);
        events.publishEvent(change);
    }
}
~~~

~~~java
@Component
public class ProductCacheInvalidator {
    private final CacheManager cacheManager;

    // Constructor và imports được lược bỏ.
    @TransactionalEventListener(
        phase = TransactionPhase.AFTER_COMMIT
    )
    public void onChange(ProductChanged event) {
        Cache cache = cacheManager.getCache("productSummary");
        if (cache == null) {
            throw new IllegalStateException("Cache not configured");
        }
        for (String currency : event.affectedCurrencies()) {
            String key = event.tenantId() + ":"
                + event.productId() + ":" + currency;
            cache.evict(key);
        }
    }
}
~~~

**Giới hạn cần nhấn mạnh:**

- `ProductChanged` là event do ứng dụng định nghĩa, cần chứa đủ tenant/ID và các key hoặc nhóm phụ thuộc (locale/currency/category nếu có).
- Callback `AFTER_COMMIT` chạy theo pha transaction trong JVM hiện tại, **không bền vững qua process crash** giữa commit và evict.
- Nếu Redis là L2 và Caffeine là L1 mỗi JVM, xóa Redis **không tự xóa** Caffeine ở các JVM khác.
- Với yêu cầu không mất event, cân nhắc **transactional outbox** lưu event cùng DB transaction, relay tới stream/broker bền vững và listener retry/idempotent.
- Với read-after-write mạnh, async invalidation vẫn có cửa sổ stale; có thể cần bypass cache hoặc version check trên read path.

### 9.4. @CachePut không giống @Cacheable

~~~java
@CachePut(
    cacheNames = "productSummary",
    key = "#p0 + ':' + #p1 + ':' + #p2"
)
public ProductSummary refreshSummary(
        String tenant, long id, String currency) {
    return repository.loadSummary(tenant, id, currency);
}
~~~

`@CachePut` **luôn thực thi method** rồi put result theo cấu hình, còn `@Cacheable` có thể **bỏ qua method khi HIT**. Không tùy tiện kết hợp `@Cacheable` và `@CachePut` trên cùng một method: điều kiện và thời điểm thi hành có thể xung đột. Giá trị put còn phải đủ mới so với revision hiện hành.

## 10. Stale-fill: evict thành công vẫn có thể bị loader cũ ghi đè

### 10.1. Một race điển hình

~~~mermaid
sequenceDiagram
    participant R as Reader A
    participant DB as Database
    participant W as Writer B
    participant C as Cache
    R->>C: GET Product 42
    C-->>R: MISS
    R->>DB: SELECT rev10
    Note over R: Dừng trước PUT
    W->>DB: UPDATE COMMIT rev11
    W->>C: EVICT key
    R->>C: PUT rev10
    Note over C: Cache chứa bản cũ trở lại
~~~

Ngay cả khi eviction chạy **sau commit**, một reader đã đọc rev10 trước đó có thể put rev10 sau lần evict. `@Cacheable` mặc định **không kiểm revision** trước khi populate.

### 10.2. Các cách chống stale-fill

| Cơ chế | Tác dụng | Điều kiện/giới hạn |
| --- | --- | --- |
| Versioned key | Put rev10 vào namespace khác rev11 | Reader biết revision mới từ nguồn tin cậy |
| Atomic guarded put | Chỉ put nếu generation trước load vẫn khớp | Check + put cần atomic tại nơi cache chia sẻ |
| Revision check | Không chấp nhận `loadedRevision < requiredRevision` | Watermark phải đủ mới, không bị rollback/reset |
| L1 coherence gate | Bypass L1 khi subscriber nghi bỏ lỡ invalidation | Reconnect phải replay/đối soát/clear |
| TTL ngắn | Giảm cửa sổ stale trong một số trường hợp | Không chặn put muộn ngay sau eviction |

Nếu Redis Cluster dùng script cho generation + put, các key tham gia thường phải ở cùng hash slot. Nếu dùng Caffeine local lock, cơ chế đó không bao phủ Redis hoặc JVM khác.

### 10.3. DB replica lag là một race thứ hai

Giả sử generation đã tăng sau commit rev11, nhưng loader đọc một DB replica còn rev10. Guard chỉ kiểm “loader bắt đầu ở generation mới” sẽ không tự biết value đã cũ. Cần so revision từ nguồn đủ tin cậy, ví dụ `loadedRevision >= requiredRevision`, hoặc đọc nơi có mức consistency phù hợp.

**Chặn cache put sai không tự chứng minh response đã đúng.** Nếu loader đã nạp rev10 rồi put bị từ chối, API vẫn có thể trả rev10 cho người dùng. Chính sách phải quy định khi nào retry/read nguồn authoritative hoặc khi nào được trả stale theo freshness contract.

## 11. Null, Optional, exception và dữ liệu mutable

### 11.1. Null result và negative caching

Nếu repository trả null khi không có sản phẩm, có thể chọn **không lưu null**:

~~~java
@Cacheable(
    cacheNames = "productSummary",
    key = "#p0 + ':' + #p1",
    unless = "#result == null"
)
public ProductSummary find(String tenantId, long productId) {
    return repository.findSummary(tenantId, productId);
}
~~~

Với `unless="#result == null"`, kết quả null không được put trong điều kiện cache được đánh giá như thông thường. Cần đồng thời xem **null support của provider** và cách Spring xử lý wrapper như `Optional` nếu dùng.

Một ID không tồn tại được request lặp lại có thể gây DB load nhiều lần. **Negative caching** lưu marker NOT_FOUND với TTL ngắn là lựa chọn khác, nhưng phải tách theo tenant/permission, invalidate khi bản ghi mới xuất hiện và **không lưu lỗi timeout/500 như NOT_FOUND**.

### 11.2. Method ném exception không tự được cache như thành công

Một method bị gọi do MISS rồi ném exception thông thường **không có result thành công để put**. Nhưng lỗi xảy ra ở các vị trí khác nhau:

~~~text
Cache HIT                         -> trả kết quả hợp lệ
Cache MISS                        -> gọi method/repository
Cache GET ERROR                   -> lỗi provider (Redis timeout...)
Method/repository ERROR           -> lỗi nguồn, không phải MISS
Cache PUT ERROR sau nguồn trả OK  -> cache populate thất bại
~~~

Trong Redis-backed cache, một `GET` có thể timeout, hoặc `SET` có thể OOM khi `maxmemory` không cho eviction đủ. Khi cache chỉ là tăng tốc đọc, application có thể thiết kế **bounded fallback** để trả giá trị nguồn đúng nếu cache put lỗi. Nhưng với Redis là dependency nghiệp vụ bắt buộc (lock, idempotency), không được nuốt lỗi rồi báo giao dịch thành công.

Spring Cache có `CacheErrorHandler` và cơ chế xử lý cache errors tùy cấu hình; đừng mặc định mọi cache exception sẽ bị bỏ qua. Phân biệt **MISS** với **ERROR**, đặt request deadline, retry budget, circuit breaker và source load limiter trước khi cho phép DB fallback.

### 11.3. Đối tượng mutable có thể làm bẩn cache local

~~~java
List<Product> products =
    productService.loadProducts("t17");

// Nếu object trong Caffeine vẫn được chia sẻ qua reference:
products.clear();
~~~

Nếu `loadProducts` trả một `ArrayList` mutable đã được Caffeine cache, việc caller sửa list có thể làm hỏng dữ liệu cho request kế tiếp. Dùng immutable DTO, `List.copyOf` khi phù hợp, defensive copies và tránh cache ORM entity đang gắn session.

Redis serialization có semantics khác object reference local: thay đổi object của caller không tự đồng bộ Redis trừ khi có ghi mới. Tuy nhiên vẫn phải kiểm soát format, schema, memory footprint và độ mới.

### 11.4. Mọi cache hit phải giữ nguyên quyền truy cập

Xét method không an toàn:

~~~java
@Cacheable(cacheNames = "productPrice", key = "#productId")
public PriceView personalizedPrice(
        long productId, CurrentUser user) {
    return pricingService.quote(productId, user);
}
~~~

Nếu giá phụ thuộc tenant, user, currency hoặc entitlement, key chỉ có productId sẽ **chia sẻ sai kết quả**. Có thể cache dữ liệu cơ sở không cá nhân hóa, rồi áp chính sách riêng khi trả response; hoặc cache theo đúng các chiều nghiệp vụ với capacity/TTL phù hợp.

Một HIT có thể không chạy method body nên **authorization đặt chỉ bên trong method được cache** có thể bị bỏ qua. Áp kiểm tra quyền ở lớp trước proxy hoặc thiết kế key/logic bảo đảm không cho request trái quyền nhận entry người khác. **Không bỏ security dimension để tăng hit rate.**

## 12. Redis, Caffeine và nhiều CacheManager: hiểu rõ tầng nào đang giữ result

### 12.1. Spring Cache không tự tạo multi-level cache

~~~text
Controller
  -> ProductQueryService @Cacheable
       -> CacheManager
            -> Caffeine Cache    hoặc    Redis Cache
~~~

Chỉ khai báo `CaffeineCacheManager` và `RedisCacheManager` không đồng nghĩa mọi `@Cacheable` tự làm đường đọc:

~~~text
Caffeine L1 -> Redis L2 -> Database
~~~

`CompositeCacheManager` chủ yếu tìm cache qua các manager theo thứ tự, **không tự xây read-through L1→L2, populate từng tầng hoặc fan-out invalidation**.

Muốn near-cache thực sự, dùng cache gateway/adapter hoặc thư viện có hành vi rõ:

~~~text
readProduct(key):
    if L1 trusted and L1 HIT: return L1 value
    if L2 HIT and version valid: populate L1, return L2 value
    result = load DB/source with budget
    guardedPut L2 and L1
    return according to freshness contract
~~~

Mã trên là **pseudo-code**. Đường populate chỉ an toàn nếu có version/revision và kết nối event phù hợp; không tự động suy L2 HIT là nguồn mới nhất.

### 12.2. Caffeine L1 và Redis L2 có phạm vi khác nhau

| Đặc tính | Caffeine L1 | Redis L2 |
| --- | --- | --- |
| Chỗ lưu | Heap của một JVM | Redis process ngoài JVM, qua mạng |
| Lượt đọc | Local memory lookup | Client/network/Redis command/codec |
| Dung lượng | `maximumSize/maximumWeight`, JVM heap | `maxmemory`, Redis memory và policy |
| Nhân bản | Mỗi JVM giữ cache riêng | Nhiều JVM đọc cùng key |
| Invalidation | Evict ở một JVM không xóa JVM khác | DEL Redis ảnh hưởng cùng key tại Redis |
| Độ mới | Có thể bỏ lỡ event giữa các JVM | Có thể stale do DB→Redis gap, replica lag, stale-fill |
| Khi lỗi | JVM restart thì local data mất | Redis outage/failover, connection timeout và DB fallback |

Redis Pub/Sub phát invalidation nhanh cho subscriber đang online nhưng **không replay** message bỏ lỡ khi offline. Nếu mỗi JVM có L1, cần chiến lược clear/replay/revision/coherence gate trước khi tin lại dữ liệu cũ sau reconnect.

### 12.3. Typed serializer và cache namespace

Một RedisCacheManager có thể được cấu hình TTL và serializer cho một cache DTO:

~~~java
RedisSerializer<ProductSummary> serializer =
    new Jackson2JsonRedisSerializer<>(ProductSummary.class);

RedisCacheConfiguration config =
    RedisCacheConfiguration.defaultCacheConfig()
        .entryTtl(Duration.ofMinutes(2))
        .computePrefixWith(name -> "shop:v2:" + name + "::")
        .serializeValuesWith(
            RedisSerializationContext.SerializationPair
                .fromSerializer(serializer));

RedisCacheManager manager =
    RedisCacheManager.builder(redisConnectionFactory)
        .withInitialCacheConfigurations(
            Map.of("productSummary", config))
        .disableCreateOnMissingCache()
        .build();
~~~

**Giới hạn ví dụ:** lược imports và connection config; API serializer/constructor có thể khác theo Spring Data Redis version. Typed serializer này dành cho `ProductSummary`, không nên áp cho mọi cache có DTO khác. Production cần xác minh cấu hình key serializer, DTO compatibility, schema evolution, null handling, credentials/TLS và timeout.

Spring Cache key SpEL sinh **key logic**; Redis cache manager có thể còn ghép prefix/cache name và serialize key thành dạng vật lý. Nếu đường invalidation tự dùng `StringRedisTemplate`, phải tính **đúng key vật lý** hoặc gọi `Cache.evict(logicalKey)` cùng manager để tránh xóa sai.

### 12.4. Nếu muốn giảm Redis RTT bằng L1, trả giá bằng coherence

Một L1 HIT tiết kiệm Redis round trip nhưng lưu nhiều bản copy trong heap. Với 20 JVM, cùng 100 MiB hot data trên mỗi JVM có thể tiêu khoảng 2 GiB local RAM cộng overhead. Khi writer A evict Redis L2, JVM B vẫn có thể HIT Caffeine rev cũ.

Chọn L1 theo **measured hit benefit vs heap/GC/invalidation cost**. Đối với dữ liệu yêu cầu freshness chặt, việc kiểm version hoặc bỏ L1 đôi khi có lợi hơn việc giữ hit rate cực cao mà trả kết quả sai.

### 12.5. Cache payload kích thước lớn cũng có chi phí

Không cache nguyên một object ORM rộng hoặc một JSON payload lớn chỉ vì Redis có RAM. Theo dõi:

- Key/value size distribution và Redis `MEMORY USAGE` cho mẫu đại diện.
- Caffeine retained heap, allocation, GC pause khi scale JVM.
- Redis network bytes, GET/MGET latency, connection wait và serializer CPU.
- Cache hit rate **theo cache name/tier**, DB QPS và API p95/p99.

Với list endpoint, gọi `@Cacheable` N lần có thể tạo Redis N+1; annotation không tự biến chúng thành `MGET`. Một batch cache gateway hoặc projection aggregate phù hợp có thể giảm lượt chờ RTT nhưng phải duy trì key semantics và invalidation đúng.

## 13. Quan sát @Cacheable: đo đúng lần HIT, MISS và chi phí nguồn

### 13.1. Không thể chỉ nhìn số lần repository được gọi

Nếu một method được cache chỉ gọi DB một lần trong thử nghiệm, điều đó chứng minh đường hit đang có tác dụng trong điều kiện test. Nhưng vận hành production cần biết:

- Bao nhiêu request có HIT/MISS theo **cache name** và theo tier (L1/L2).
- Một cache MISS tốn bao nhiêu DB QPS, query latency và allocation.
- Redis GET/PUT mất bao nhiêu từ **client-observed latency**, gồm network và connection wait.
- Caffeine size, eviction, heap after GC và allocation rate khi capacity thay đổi.
- Bao nhiêu value bị invalidated vì writer commit, bao nhiêu event đến trễ/mất.
- API p50/p95/p99, error/timeout và stale reads vượt freshness SLO.

Một cache HIT cao không chứng minh kết quả đúng: nếu sau update mọi request vẫn nhận rev10 thay vì rev11, cache có thể có 100% HIT nhưng hoàn toàn không đạt yêu cầu.

### 13.2. Dùng cache metrics, nhưng hiểu phạm vi số liệu

Caffeine có `recordStats()` để thu hit/miss/load/eviction. Spring Boot có thể gắn Micrometer cache metrics tùy cache manager, phiên bản và metrics binding.

Redis có `INFO stats` với `keyspace_hits` và `keyspace_misses`; đây là **chỉ số cấp Redis instance**, không nhất thiết là số `@Cacheable(productSummary)` HIT/MISS khi Redis phục vụ nhiều ứng dụng. Instrument tại cache adapter hoặc cache interceptor để lấy số liệu **theo cache name và outcome**.

| Nhóm metric | Ví dụ | Giải thích |
| --- | --- | --- |
| API | HTTP request p50/p95/p99, timeout | Người dùng thấy toàn bộ đường request |
| Cache | `cache_requests_total{cache,outcome}` | Phân biệt hit/miss/error và cache name |
| L1 | Caffeine estimatedSize, hit/miss, eviction | Đánh giá hiệu quả RAM local |
| L2 | Redis client GET/SET latency, error rate | Đo cả RTT/pool/codec từ ứng dụng |
| DB | Source load count, query p99, pool wait | Biết cache có giảm tải thật không |
| Consistency | Cache invalidation lag, revision mismatch | Phát hiện entry vẫn stale dù HIT |
| Concurrency | In-flight loaders, duplicate loads | Phát hiện stampede và queue |
| Memory | Redis `used_memory`, JVM live heap/GC | Capacity có phù hợp ngân sách? |

Không dùng raw cache key, `productId`, `userId` hoặc `eventId` làm label metrics: cardinality có thể tăng vô hạn. Dùng trace/log có giới hạn và tránh PII/secrets khi cần điều tra một key.

### 13.3. Đo latency ngoài thân method

Nếu một method `@Cacheable` HIT thì thân method không chạy. Vì vậy một timer đặt **bên trong method** chỉ thấy nhiều lần MISS/source load, không phản ánh latency hit.

~~~java
@Cacheable(cacheNames = "productSummary")
public ProductSummary getSummary(long id) {
    return timer.record(() -> repository.loadSummary(id));
}
~~~

Trong ví dụ trên, timer này chủ yếu đo `repository.loadSummary` **khi method body được thực thi**, không đo đúng thời gian cache lookup. Cần instrument ở nơi **gọi proxy**, ở interceptor/cache adapter hoặc đo end-to-end HTTP. Đối với Redis, có thể bổ sung client metrics để tách wait-for-connection, network RTT, codec và server execution.

### 13.4. Không cộng percentile sai cách

Giả sử p99 Redis GET là 8 ms và p99 DB query là 150 ms. **p99 endpoint không tự bằng 158 ms**. Hai nhóm request khác nhau có thể đi nhánh khác nhau; phần đuôi phụ thuộc tỷ lệ MISS, correlation, queue và retry.

Nên đo histogram của **toàn API**, phân nhóm route/hit path và dùng trace sample từ request ở đuôi để biết phần nào thực sự kéo dài critical path. Khi nhiều JVM, không lấy trung bình p99 mỗi instance thành p99 toàn cụm; phải gộp raw samples hoặc histogram buckets phù hợp.

### 13.5. SLO cần bao gồm tính mới

Ví dụ hợp đồng minh họa:

~~~text
Latency: 99% GET /products/{id}/summary
    trả thành công <= 150 ms trên cửa sổ 30 ngày.

Freshness: dữ liệu hiển thị không quá 30 giây
    so với thay đổi nguồn đã commit theo chính sách sản phẩm.

Safety: không trả dữ liệu nhầm tenant/permission trong mọi trường hợp.
~~~

Đây là **ví dụ**, không phải SLO mặc định. Với giá chốt thanh toán hoặc quyền bị thu hồi, yêu cầu tính đúng đắn có thể chặt hơn nhiều. Đừng giảm p99 bằng cách giữ stale quá lâu hoặc bỏ revision check ở dữ liệu nhạy cảm.

## 14. Kiểm thử @Cacheable qua Spring proxy thay vì chỉ test method

### 14.1. Phân biệt unit test và integration test

Nếu viết:

~~~java
ProductQueryService service =
    new ProductQueryService(fakeRepository);

service.getSummary("t17", 42L, "VND");
service.getSummary("t17", 42L, "VND");
~~~

đó là lời gọi trên **object được new thủ công**, không có Spring cache proxy. Kết quả repository được gọi hai lần **không chứng minh** annotation lỗi.

Muốn kiểm chứng caching, dùng Spring context chứa `@EnableCaching` và `CacheManager` thật hoặc test qua bean proxy. Repository có thể là fake bean đếm số lần query để test không phụ thuộc database bên ngoài.

### 14.2. Mẫu integration test có counter

Đoạn Java dưới đây minh họa ý tưởng với `@SpringBootTest`, repository fake và bean `ProductQueryService` trong Spring context. Các imports/config/test beans cần bổ sung theo dự án:

~~~java
@SpringBootTest
class ProductCacheIntegrationTest {

    @Autowired ProductQueryService query;
    @Autowired CacheManager cacheManager;
    @Autowired CountingProductRepository repository;

    @BeforeEach
    void reset() {
        Cache cache = cacheManager.getCache("productSummary");
        if (cache == null) throw new AssertionError("Missing cache");
        cache.clear();
        repository.resetReads();
    }

    @Test
    void repeatedSameArgumentsUseCachedResult() {
        ProductSummary first =
            query.getSummary("t17", 42L, "VND");
        ProductSummary second =
            query.getSummary("t17", 42L, "VND");

        assertEquals(first, second);
        assertEquals(1, repository.readCount());
    }

    @Test
    void differentTenantMustNotShareCacheEntry() {
        query.getSummary("t17", 42L, "VND");
        query.getSummary("t18", 42L, "VND");
        assertEquals(2, repository.readCount());
    }
}
~~~

`CountingProductRepository` là fake do test định nghĩa; class cần phù hợp interface repository và Spring test configuration của bạn. Không dùng một mock/test instance mới bên ngoài Spring container làm bằng chứng proxy hoạt động. Với test chạy song song, mỗi test nên có cache isolation, namespace riêng hoặc tắt parallel execution để tránh cross-test interference.

### 14.3. Bảng test bắt buộc

| Kịch bản | Bố trí test | Kỳ vọng |
| --- | --- | --- |
| Cùng key hai lần | Gọi bean proxy hai lần, TTL chưa hết | Method body/source chạy một lần |
| Khác ID | Gọi `42` và `43` | Hai entry độc lập |
| Khác tenant | Cùng ID, tenant khác | Không chia sẻ value, vẫn kiểm quyền |
| Khác currency/locale | Output khác theo context | Key khác hoặc cache projection độc lập |
| Self-invocation | Gọi method cached từ `this` | Test cho thấy proxy mode có thể bypass |
| Cache miss sau TTL | Dùng clock/test TTL hợp lý | Source được gọi lại, dữ liệu mới được nạp |
| Capacity eviction | Working set vượt `maximumSize` | Miss/eviction phù hợp, không coi cache là DB |
| `condition=false` | Dùng args không thỏa | Cache không được sử dụng cho lời gọi |
| `unless=true` | Repository trả null hoặc value cần bỏ qua | Không put result tương ứng |
| Hai thread cùng MISS | Barrier khiến cùng key được truy cập đồng thời | Đo duplicate loads, kiểm thử `sync=true` |
| Nhiều JVM cùng MISS | Chạy Redis L2 và nhiều instance | Không giả định `sync=true` là distributed lock |
| Redis GET timeout | Ngắt Redis trong staging | Error/fallback theo policy, không coi là MISS |
| Redis SET OOM | Redis test noeviction/memory pressure | Không báo populate thành công giả |
| DB COMMIT + invalidation | Writer đổi revision, evict đúng key | Reader thấy bản đúng theo freshness contract |
| DB rollback | Writer không commit | Không công bố dữ liệu chưa commit |
| Stale-fill | Reader load rev10, writer commit rev11 rồi evict, reader put | Guard chặn snapshot cũ |
| Restart JVM | Caffeine L1 trống sau restart | Ứng dụng phục hồi qua L2/DB an toàn |
| L1 bỏ lỡ event | Ngắt subscriber ở một JVM | Bypass/replay/clear theo chính sách |
| Payload quá lớn | Một projection rất rộng | Memory/codec budget được thực thi |

### 14.4. Ép stale-fill bằng latch, không dùng sleep ngẫu nhiên

Một test race cần điều khiển thứ tự:

~~~java
CountDownLatch loadedOld = new CountDownLatch(1);
CountDownLatch allowPut = new CountDownLatch(1);

// Trong fake loader hoặc service test:
long generation =
    cacheCoordinator.currentGeneration("t17", 42L);
ProductSummary old =
    repository.loadFromPrimary("t17", 42L);

loadedOld.countDown();
if (!allowPut.await(5, TimeUnit.SECONDS)) {
    throw new AssertionError("Loader did not resume");
}
boolean accepted = cacheCoordinator.putIfGenerationMatches(
    "t17", 42L, generation, old);
~~~

Thread điều phối đợi `loadedOld`, cho writer **COMMIT rev11 thật**, xác nhận generation/invalidation đã có, rồi `allowPut.countDown()`. Kỳ vọng `accepted == false` và request kế tiếp không bị nạp bản rev10 vào cache.

`cacheCoordinator` là adapter tự định nghĩa; đây là **khung test**, không phải method Spring Cache có sẵn. Một `@SpringBootTest` với test method gắn `@Transactional` thường rollback cuối test, nên `@TransactionalEventListener(AFTER_COMMIT)` không chạy. Dùng `TransactionTemplate` hoặc điều khiển transaction/commit rõ ràng khi test sự kiện sau commit.

### 14.5. Đo trước/sau ở tải thật

Cấu hình thử nghiệm nên bao gồm:

~~~text
A. Không cache
B. @Cacheable + Caffeine
C. @Cacheable + Redis
D. Near-cache Caffeine L1 + Redis L2 qua adapter có coherence
~~~

Giữ cùng workload hot/warm/cold, số instance, payload, write rate, TTL và môi trường hạ tầng. Báo cáo API p50/p95/p99, source DB QPS, cache hit/miss, Redis RTT, heap/GC, eviction, error rate và stale-read SLO. Không dùng số liệu minh họa trong bài như benchmark thật.

## 15. Sửa lỗi khi @Cacheable “không hoạt động” hoặc cache không đúng

### 15.1. Cây chẩn đoán nhanh

~~~mermaid
flowchart TD
    A[Method được gọi hai lần] --> B{Có gọi qua Spring bean proxy?}
    B -- Không --> P[Kiểm tra self-invocation, new, final/private]
    B -- Có --> C{Có EnableCaching và CacheManager?}
    C -- Không --> CFG[Kiểm tra configuration và dependencies]
    C -- Có --> D{Key và cache name có khớp?}
    D -- Không --> KEY[Kiểm tra SpEL, tenant, keyGenerator, prefix]
    D -- Có --> E{Condition / unless cho phép cache?}
    E -- Không --> COND[Kiểm tra expressions, null policy]
    E -- Có --> F{Entry đã hết TTL hoặc bị eviction?}
    F -- Có --> TTL[Kiểm tra provider, size/weight, TTL]
    F -- Không --> G[Kiểm tra concurrent MISS, lỗi cache, mutation]
~~~

Cây chỉ giúp **ưu tiên kiểm tra**; nhiều nguyên nhân có thể xảy ra đồng thời.

### 15.2. Bảng triệu chứng → bằng chứng → hướng xử lý

| Triệu chứng | Giả thuyết thường gặp | Cách xác minh |
| --- | --- | --- |
| Repository chạy mọi lần | Lời gọi self-invocation hoặc object tạo bằng `new` | Gọi qua bean trong Spring context |
| Cache không được tạo | Quên `@EnableCaching` hoặc manager chưa đúng | Xem bean wiring/configuration |
| Không thấy HIT dù arguments giống | Key sinh khác, TTL quá ngắn, provider evict | Log key có kiểm soát và cache metrics |
| HIT nhầm tenant | Key thiếu tenant/permission | Test hai tenant cùng ID và authorization |
| Giá trị null vẫn nạp lại | `unless="#result == null"` hoặc provider null policy | Kiểm thử negative caching riêng |
| Bị lỗi SpEL | Tên tham số không có metadata, expression sai | Dùng `#p0`, kiểm tra method signature |
| `sync=true` vẫn nhiều loader | Multi-JVM/provider semantics hoặc nhiều key khác nhau | Đo per-instance/global loads |
| DB update nhưng API vẫn bản cũ | Thiếu evict/version, L1 khác JVM giữ stale | Kiểm tra commit→invalidation và từng tier |
| Cache được evict rồi dữ liệu cũ quay lại | Stale-fill race, source replica lag | Test bằng barrier và revision |
| Redis timeout làm toàn API chậm | Retry thiếu deadline, pool wait hoặc DB fallback flood | Trace, breaker, source limiter |
| Caffeine memory quá lớn | Entry count/value graph không có bound phù hợp | JFR/heap dump, `maximumWeight` |
| Một cache name bị dùng chung nhiều method | Collision key/DTO khác nhau | Tách namespace, key version và schema |
| Test unit nói annotation vô dụng | Test gọi object ngoài proxy | Spring integration test |
| p99 thấp nhưng stale nhiều | TTL tăng, listener mất event, kiểm version thiếu | Freshness SLO và stale-read metrics |

### 15.3. Không chữa mọi vấn đề bằng clear toàn bộ cache

`cache.clear()` hoặc `@CacheEvict(allEntries=true)` có thể hữu ích trong một số thao tác quản trị được kiểm soát, nhưng dễ tạo:

- Nhiều cache MISS đồng thời.
- DB/Redis QPS tăng, cache stampede.
- Allocation/GC pressure khi nạp lại một tập hot lớn.
- Tail latency p99 spike và timeout.
- Khó phân biệt key nào thật sự cần invalidation.

Ưu tiên **evict đúng key/nhóm** sau writer commit. Nếu phải clear rộng, cần **bounded rewarm**, source load limiter, theo dõi effect và kế hoạch rollback.

### 15.4. Khi muốn tắt caching để so sánh

Một đường benchmark hợp lệ phải kiểm soát:

- Cùng traffic và key popularity distribution.
- Cùng database/data set, cùng latency mạng và cùng phiên bản ứng dụng.
- Cùng số instance, concurrency và error handling.
- Đo riêng cold start, warm steady-state, TTL boundary, failover và update bursts.
- Cùng SLO freshness/authorization, không “giảm latency” bằng cách bỏ kiểm tra quyền.

Kết quả “giảm DB QPS 80%” chỉ là cải thiện khi API latency/error/freshness và RAM/Redis cost cũng nằm trong ngân sách.

## 16. Bài thực hành tổng hợp: thiết kế phương thức có thể cache đúng

### 16.1. Bối cảnh

Xây một service Spring Boot cho ứng dụng thương mại điện tử:

~~~text
Product(id, tenantId, name, categoryId, revision)
ProductPrice(productId, tenantId, currency, amountMinorUnits, revision)

GET   /products/{id}/summary?currency=VND
PATCH /products/{id}/name
PATCH /products/{id}/price
~~~

Yêu cầu nghiệp vụ:

- Nhiều instance Spring Boot có thể chạy đồng thời.
- Database là nguồn chính thức.
- Kết quả `getSummary` có thể phụ thuộc tenant, ID, currency, locale và revision.
- Giá trên màn hình danh sách có thể cho phép stale ngắn theo quy định, nhưng **giá chốt thanh toán phải được xác thực theo nguồn nghiệp vụ đủ tin cậy**.
- Redis hoặc Caffeine có thể giúp giảm DB QPS, nhưng cache memory và độ trễ đuôi phải được giới hạn.

### 16.2. Các nhiệm vụ cần thực hiện

1. **Bật caching:** tạo `@EnableCaching` và một `CacheManager` Caffeine có `maximumSize`, TTL và stats.
2. **Cache method read:** viết `@Cacheable` cho `getSummary(trustedTenant,id,currency)`, key chứa tất cả chiều làm value thay đổi; dùng DTO bất biến.
3. **Chặn value không nên cache:** dùng `unless` cho null/empty hoặc thiết kế negative caching có TTL riêng; không dùng `sync=true` cùng `unless`.
4. **Xác minh proxy:** gọi từ controller/facade Spring-managed, test self-invocation và trình bày tại sao một lời gọi nội bộ không HIT.
5. **Kiểm tra key isolation:** hai tenant cùng product ID không được chia sẻ price; currency khác phải ra key khác nếu output khác.
6. **Đo hit/miss:** dùng repository fake đếm lần đọc, Caffeine stats và API timers; so nguồn tải trước/sau.
7. **Thêm Redis:** cấu hình RedisCacheManager với TTL, serializer và namespace rõ; đo network RTT, Redis memory và DB QPS.
8. **Thử nhiều JVM:** xác minh Redis L2 dùng chung nhưng Caffeine L1 mỗi JVM riêng, xây invalidation/freshness policy nếu thêm L1.
9. **Viết đường update:** DB COMMIT rồi invalidate key đúng và các projection phụ thuộc; cân nhắc transactional outbox khi cần không mất event.
10. **Chặn stale-fill:** ép loader cũ đọc rev10, writer commit rev11, loader put muộn; dùng revision/generation guard.
11. **Chống stampede:** thử 100 request cùng key và 100 key khác nhau; so `sync=true`, single-flight và source concurrency limit.
12. **Thử lỗi:** Redis timeout/SET OOM, TTL expiry, cache value bị lỗi serializer, DB rollback và một JVM mất event.
13. **Chọn cấu hình cuối:** giải thích vì sao cache provider, TTL, capacity, sync, error policy đạt latency SLO và freshness contract.
14. **Báo cáo:** API p50/p95/p99, DB QPS, Redis commands/bytes, Caffeine heap/GC, hit/miss, invalidation lag và stale violations.

### 16.3. Bảng báo cáo nên điền bằng số đo thật

| Metric | Không cache | Caffeine `@Cacheable` | Redis `@Cacheable` | Multi-tier đã kiểm soát |
| --- | --- | --- | --- | --- |
| API p50/p95/p99 | Đo | Đo | Đo | Đo |
| Số request và timeout/5xx | Đo | Đo | Đo | Đo |
| DB read QPS/query p99 | Đo | Đo | Đo | Đo |
| Cache hit/miss theo tier | Không áp dụng | Đo | Đo | Đo |
| Redis GET QPS/client RTT | Không áp dụng | Không áp dụng | Đo | Đo |
| Caffeine heap/evictions/GC | Không áp dụng | Đo | Không áp dụng | Đo |
| Cache invalidation lag | Không áp dụng | Đo | Đo | Đo |
| Stale reads vượt SLO | Đo | Đo | Đo | Đo |
| Ước lượng RAM/network cost | Đo | Đo | Đo | Đo |

Các ô “Đo” cố ý chưa có giá trị. Không đưa số giả định vào báo cáo như benchmark đã chạy.

### 16.4. Câu hỏi tự kiểm tra

- `@Cacheable` khác `@CachePut` và `@CacheEvict` về **thời điểm chạy method** như thế nào?
- Vì sao lời gọi HIT có thể bỏ qua method body?
- Nếu method có ba tham số, `SimpleKeyGenerator` thường tạo key gì?
- Khi nào dùng `#p0` thay cho `#tenantId` trong SpEL?
- Vì sao key thiếu tenant/locale/currency có thể trả kết quả sai hoặc lộ dữ liệu?
- `condition` và `unless` được đánh giá ở những thời điểm nào?
- Vì sao `unless` không đủ ngăn một value đã HIT nhưng stale?
- `@Cacheable(sync=true)` có bảo đảm cả 20 JVM chỉ nạp một lần không?
- Tại sao một method `@Cacheable` gọi từ chính bean đó có thể không dùng cache?
- TTL của `@Cacheable` được cấu hình ở annotation hay ở provider?
- `maximumSize(20000)` có phải giới hạn 20.000 byte heap không?
- Vì sao Redis SET thành công cùng TTL dài vẫn có thể mất key trước TTL?
- Cache name `productSummary` có đảm bảo key không va chạm giữa các method không?
- Nếu writer DB commit rev11 nhưng Redis L2 đã evict, tại sao Caffeine L1 của JVM khác vẫn HIT rev10?
- Vì sao `AFTER_COMMIT` listener trong JVM không tự chống mất invalidation khi process crash?
- Một loader đã đọc rev10 trước commit có thể ghi lại sau `@CacheEvict` như thế nào?
- Khi Redis PUT lỗi nhưng DB đã trả đúng value, ứng dụng có thể chọn hành vi nào nếu Redis chỉ là cache tối ưu?
- Tại sao timer đặt bên trong method `@Cacheable` không đo đủ latency của cache HIT?
- Những phép đo nào chứng minh caching giảm p99 và DB QPS **mà không tăng stale reads**?

**Kết luận:** Trong **Spring Cache**, `@Cacheable` giúp lưu kết quả phương thức theo cache key để các lời gọi sau có thể bỏ qua việc tính toán và đọc nguồn. Nhưng annotation **không tự quyết định TTL, capacity, đồng bộ nhiều JVM, phân quyền, transaction hay mức độ mới của dữ liệu**. Cần cấu hình provider Caffeine/Redis, key đúng ngữ cảnh, hiểu proxy/self-invocation, dùng `condition`/`unless`/`sync` theo giới hạn, invalidation sau commit và generation/revision guard khi cần. Đo API p95/p99, DB QPS, cache hit/miss, RAM và freshness cùng nhau để DATA_CACHING thực sự giảm độ trễ và tải nguồn **mà vẫn bảo vệ tính đúng đắn, độ mới và dung lượng**.
