# Kiểm tra trường hợp mục cache không có thời hạn

> **Chương:** TTL và hết hạn  
> **Module:** `DATA_CACHING`

## 1. Vấn đề: key tồn tại mãi có nghĩa cache đang hoạt động tốt?

Giả sử API `GET /products/P42` đọc giá sản phẩm từ Redis. Lần đầu, ứng dụng lấy giá **100.000 đồng** từ database rồi ghi vào Redis. Hai tuần sau, database đã đổi giá thành **120.000 đồng**, nhưng API vẫn trả 100.000 đồng từ cache. Khi kiểm tra:

```redis
TTL catalog:product:P42
```

Redis trả `-1`: key **đang tồn tại nhưng không có thời hạn hết hạn**. Nếu chưa có invalidation thành công hoặc cơ chế kiểm tra phiên bản, cache có thể giữ giá trị cũ vô thời hạn, dù hit rate và độ trễ nhìn rất đẹp.

Trong module **DATA_CACHING**, mục tiêu không chỉ là giảm độ trễ và tải nguồn, mà còn kiểm soát **tính đúng đắn, độ mới và dung lượng**. Vì vậy, một entry không có TTL phải được **phát hiện, giải thích nguyên nhân, đánh giá rủi ro và kiểm thử đường cập nhật/xóa**. Đây là bài thực hành thiết yếu khi dùng cache key, TTL, eviction, invalidation, chống cache stampede, cache phân tán, Caffeine, Redis hoặc Spring Cache.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **không có TTL**, **TTL còn dài**, **TTL gần hết**, **key không tồn tại**, **entry bị eviction** và **entry bị invalidation**.
2. Dùng Redis `TTL`/`PTTL` để nhận biết key không có expiry; hiểu các thao tác có thể vô tình làm mất TTL.
3. Kiểm tra Caffeine và Spring Cache, nơi sự vắng mặt của expiration configuration có thể tạo entry sống cho đến khi bị loại vì nguyên nhân khác.
4. Lập chính sách cho dữ liệu được phép cache không thời hạn, dữ liệu bắt buộc hết hạn và dữ liệu phải invalidation theo phiên bản.
5. Thiết kế phép thử chống stale data, memory growth và lỗi khi cache được nhân ra nhiều instance.

## 2. Định nghĩa chính xác: “không có thời hạn” là gì?

Một mục cache **không có thời hạn** (non-expiring / no TTL) là entry không có điều kiện tự hết hạn **do thời gian** theo cấu hình đang áp dụng. Nó vẫn có thể biến mất bởi nguyên nhân khác, ví dụ:

- Ứng dụng gọi `DEL`, `UNLINK`, `invalidate()` hoặc `@CacheEvict`.
- Provider evict key khi chạm giới hạn số entry, weight hoặc memory.
- Cache/process khởi động lại mà dữ liệu không được phục hồi theo cấu hình lưu trữ.
- Key bị ghi đè, xóa theo chính sách vận hành hoặc thay đổi namespace.
- Một chính sách khác, chẳng hạn weak/soft references ở provider phù hợp, cho phép entry bị loại.

Vì thế **“không có TTL” không đồng nghĩa với “được bảo đảm tồn tại mãi”**. Đó là cách diễn đạt một ràng buộc về thời gian, không phải cam kết tính bền vững của dữ liệu.

| Trạng thái | Có được phục vụ như cache hit? | Có cơ chế hết hạn theo thời gian? | Cần chú ý |
| --- | --- | --- | --- |
| Key có TTL còn dương | Có, nếu chưa bị loại và dữ liệu đủ điều kiện | Có | Dữ liệu vẫn có thể cũ trước khi hết hạn |
| Key không có TTL | Có, nếu key còn và không bị invalidation | Không | Có thể cũ dài hạn; có thể làm tăng dung lượng |
| Key đã hết TTL | Không theo đường đọc thông thường | Đã quá hạn | Physical cleanup có thể diễn ra sau mốc hết hạn logic |
| Key đã bị eviction | Không | Có thể trước đó có hoặc không có TTL | Eviction do sức chứa, không chứng minh key đã cũ |
| Key không tồn tại | Không | Không áp dụng | Phân biệt chưa từng cache, đã xóa, đã evict hoặc đã hết hạn |

**TTL không phải hợp đồng độ mới tuyệt đối.** Một entry có TTL 60 giây có thể trở nên cũ ngay sau khi nạp nếu database thay đổi ở giây thứ nhất. Với entry không TTL, khả năng cũ dài hạn còn rõ hơn nếu hệ thống không bảo đảm invalidation.

### 2.1. Đường đọc của một entry không hết hạn

```mermaid
flowchart TD
    A[Client đọc key] --> B{Cache có key?}
    B -- Có --> C[Trả bản cache]
    B -- Không --> D[Loader đọc nguồn]
    D --> E[Ghi cache]
    E --> F{Gắn TTL theo policy?}
    F -- Có --> G[Entry có hạn]
    F -- Không --> H[Entry không expiry theo thời gian]
    C --> I{Nguồn đã thay đổi?}
    I -- Có, chưa invalidation --> J[Nguy cơ trả bản cũ]
    I -- Chưa --> K[Phản hồi hợp lệ theo phiên bản đã biết]
```

Trên đường hit, loader không tự kiểm tra lại nguồn chỉ vì dữ liệu đã tồn tại lâu. Nếu ứng dụng cần đọc bản mới sau ghi, phải thiết kế cơ chế invalidation, kiểm tra version, refresh hoặc đọc trực tiếp nguồn có thẩm quyền.

## 3. Redis: nhận biết key không có expiry

Redis có hai lệnh hữu ích nhất để kiểm tra thời hạn key:

```redis
TTL catalog:product:P42
PTTL catalog:product:P42
```

- `TTL` trả thời gian còn lại tính theo **giây**; kết quả dương hoặc `0` là key còn tồn tại, thời hạn đang tiến gần mốc hết hạn.
- `PTTL` trả thời gian còn lại tính theo **mili giây**, thích hợp khi cần quan sát key có TTL ngắn.
- `-1` nghĩa là **key tồn tại và không có expiration** tại thời điểm lệnh được xử lý.
- `-2` nghĩa là **key không tồn tại** theo kết quả lookup, có thể do chưa từng được ghi, đã xóa, bị eviction hoặc đã hết hạn.

**Đừng nhầm `-1` với `-2`**: một số chương trình biến cả hai thành “giá trị âm” rồi xử lý sai. Ngoài ra `TTL = 0` không có nghĩa là key không TTL; nó có thể là key chỉ còn chưa đến một giây trước khi hết hạn.

### 3.1. Thử nghiệm Redis với namespace riêng

Chạy các lệnh trong Redis **dành riêng cho phát triển/kiểm thử**, dùng namespace `lesson:ttl:` để không trùng key ứng dụng:

```redis
# Key không TTL:
SET lesson:ttl:permanent "v1"
TTL lesson:ttl:permanent
# Kỳ vọng: -1

# Key có TTL 30 giây:
SET lesson:ttl:temporary "v1" EX 30
TTL lesson:ttl:temporary
# Kỳ vọng: giá trị từ 0 đến 30 tùy thời điểm kiểm tra

# Key không tồn tại:
TTL lesson:ttl:missing
# Kỳ vọng: -2

# Xóa đúng key thử nghiệm sau khi hoàn tất:
DEL lesson:ttl:permanent lesson:ttl:temporary
```

Các dòng bắt đầu bằng `#` là chú thích ở đây để giải thích thao tác; nếu công cụ chạy lệnh không nhận chú thích, hãy bỏ chúng. Không dùng `KEYS *` hoặc `FLUSHALL` trên Redis production để thực hiện bài kiểm tra này.

### 3.2. Khi nào một key vô tình trở thành không TTL?

**Trường hợp A: ban đầu đã ghi thiếu thời hạn.**

```redis
SET lesson:ttl:item "v1"
TTL lesson:ttl:item
# -1: lệnh SET không có EX/PX/EXAT/PXAT
```

**Trường hợp B: ghi đè key làm mất thời hạn cũ.**

```redis
SET lesson:ttl:item "v1" EX 60
TTL lesson:ttl:item
# Có số giây còn lại

SET lesson:ttl:item "v2"
TTL lesson:ttl:item
# -1: SET ghi đè thông thường làm bỏ TTL trước đó
```

Nếu muốn giữ TTL hiện tại khi ghi đè bằng `SET`, Redis có tùy chọn `KEEPTTL`:

```redis
SET lesson:ttl:item "v3" EX 60
SET lesson:ttl:item "v4" KEEPTTL
TTL lesson:ttl:item
# Vẫn còn TTL; không tự chuyển thành -1
```

`KEEPTTL` giữ thời hạn **đang có**, không tự tạo thời hạn mới: áp dụng lên một key vốn không expiry thì vẫn không expiry. Nếu muốn đặt thời hạn mới khi ghi, dùng `EX` hoặc `PX` phù hợp với hợp đồng.

**Trường hợp C: một thao tác cố ý xóa expiration.**

```redis
SET lesson:ttl:item "v5" EX 60
PERSIST lesson:ttl:item
TTL lesson:ttl:item
# -1: PERSIST đã bỏ thời hạn hết hạn của key

DEL lesson:ttl:item
```

`PERSIST` trả `1` khi đã bỏ được timeout của key và `0` nếu không thay đổi được; phản hồi phải được diễn giải cùng trạng thái tồn tại và thời hạn của key. Không nên chạy `PERSIST` cho key ứng dụng chỉ để “thử xem sao” trên môi trường thật.

### 3.3. Không đồng nhất sliding TTL với “không TTL”

Một key liên tục được gia hạn expiration có thể **rất lâu không hết hạn**, nhưng khác key `TTL = -1`:

- `GET` thông thường không tự kéo dài TTL Redis.
- Ứng dụng có thể chủ động dùng `EXPIRE` hoặc `GETEX` với tùy chọn đặt lại TTL để gia hạn theo lần truy cập.
- Nếu mọi request đều gia hạn, một hot key gần như luôn còn TTL dương; sau khi không còn truy cập, nó có thể hết hạn.
- Key `TTL = -1` hoàn toàn không có hạn thời gian cho đến khi được gắn expiration hoặc bị xóa.

Vì vậy cần kiểm tra cả **cách ứng dụng viết và đọc key**, không chỉ một ảnh chụp `TTL`.

## 4. Caffeine: không cấu hình expiration sẽ ra sao?

Caffeine là cache local trong từng tiến trình Java. Một cache có `maximumSize` nhưng **không có `expireAfterWrite`, `expireAfterAccess` hoặc `expireAfter`** sẽ không tự hết hạn entry theo thời gian. Entry vẫn có thể bị loại bởi eviction theo kích thước, gọi `invalidate` hoặc các yếu tố được cấu hình khác.

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;

Cache<String, ProductView> products = Caffeine.newBuilder()
    .maximumSize(10_000)
    .recordStats()
    .build();

products.put("P42", productView);
ProductView result = products.getIfPresent("P42");
```

Trong ví dụ, `productView` và `ProductView` là dữ liệu/kiểu của ứng dụng. `maximumSize(10_000)` **giới hạn số entry mục tiêu**, không phải số phút sống của entry hoặc số byte heap. Khi đạt sức chứa, Caffeine có thể eviction một entry vẫn đang hợp lệ, kể cả entry không TTL.

Muốn có hết hạn theo thời gian, phải cấu hình rõ ràng:

```java
Cache<String, ProductView> products = Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterWrite(Duration.ofMinutes(5))
    .recordStats()
    .build();
```

Đoạn mã giả định có `import java.time.Duration;`. `expireAfterWrite` hết hạn sau thời gian từ lần tạo hoặc ghi/thay thế gần nhất; đọc hit không gia hạn mốc đó. `expireAfterAccess` là một chính sách khác, có thể khiến hot key được giữ lâu nếu liên tục truy cập.

### 4.1. Kiểm thử “không TTL” bằng đồng hồ giả lập

Không cần đợi nhiều giờ để thấy một entry có còn hợp lệ về mặt thời gian. Có thể dùng `Ticker` trong phép thử:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.Ticker;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;
import static org.junit.jupiter.api.Assertions.*;

AtomicLong nowNanos = new AtomicLong();
Ticker ticker = nowNanos::get;

Cache<String, String> noExpiry = Caffeine.newBuilder()
    .ticker(ticker)
    .maximumSize(100)
    .build();

Cache<String, String> expires = Caffeine.newBuilder()
    .ticker(ticker)
    .maximumSize(100)
    .expireAfterWrite(Duration.ofHours(1))
    .build();

noExpiry.put("P42", "v1");
expires.put("P42", "v1");

nowNanos.addAndGet(TimeUnit.DAYS.toNanos(2));
assertEquals("v1", noExpiry.getIfPresent("P42"));
assertNull(expires.getIfPresent("P42"));
```

Đây là phần thân minh họa của một test JUnit 5; cần đặt trong phương thức test và có dependency Caffeine/JUnit để chạy thật. Mô hình chỉ kiểm tra sự khác nhau về **thời gian logic** khi không có eviction/các thay đổi khác. Nó không chứng minh entry không TTL sẽ tồn tại mãi khi memory pressure tăng, hoặc đối tượng luôn còn trong heap sau khi cache bị invalidation.

### 4.2. Lưu ý khi sử dụng `LoadingCache`

`LoadingCache.get(key)` gọi loader khi key **không có trong cache**, bị eviction hoặc hết hạn (nếu có expiration). Nếu entry đã được nạp **không có TTL** và còn tồn tại, loader không tự chạy lại chỉ vì dữ liệu nguồn thay đổi.

```text
Lần 1: cache.get("P42") → miss → loader đọc DB v1 → lưu v1
DB: cập nhật thành v2
Lần 2: cache.get("P42") → hit v1, không gọi loader
Lần 3 sau nhiều giờ: nếu entry vẫn còn → có thể tiếp tục hit v1
```

Giải pháp cần bám theo yêu cầu độ mới: `invalidate` khi ghi, expiration hữu hạn, refresh có kiểm soát, version guard hoặc đọc nguồn có thẩm quyền tại bước quyết định quan trọng. Nếu dùng Caffeine trên bốn JVM, **invalidation ở một JVM không tự xóa bản cache của ba JVM còn lại**.

## 5. Spring Cache: annotation không tự thêm TTL

`@Cacheable` mô tả việc đọc qua cache và lưu kết quả khi phương thức được gọi lúc miss. Bản thân annotation không quy định TTL áp dụng cho mọi provider.

```java
@Service
public class CatalogQueryService {
    private final ProductRepository repository;

    public CatalogQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "catalogProducts", key = "#id")
    public ProductView getById(String id) {
        return repository.loadView(id);
    }
}
```

`ProductRepository` và `ProductView` là các kiểu ứng dụng; ví dụ giả định đã bật caching và cấu hình `CacheManager`. Nếu cache thực tế là Caffeine không có expiration, hoặc Redis được cấu hình TTL **vĩnh viễn/không hết hạn**, entry có thể giữ lâu theo đặc tính của provider. Không nên suy ra “có `@Cacheable` thì key mặc nhiên hết hạn sau một khoảng thời gian”.

### 5.1. Ví dụ đặt TTL rõ ràng cho Caffeine qua Spring

```java
@Configuration
@EnableCaching
public class CaffeineConfig {
    @Bean
    public CaffeineCacheManager cacheManager() {
        CaffeineCacheManager manager = new CaffeineCacheManager("catalogProducts");
        manager.setCaffeine(Caffeine.newBuilder()
            .maximumSize(10_000)
            .expireAfterWrite(Duration.ofMinutes(5)));
        return manager;
    }
}
```

Đây là ví dụ về lớp cấu hình, cần bổ sung import từ Spring và Caffeine. Cấu hình TTL ở đây nằm tại provider Caffeine. Nếu ứng dụng có nhiều `CacheManager`, hãy kiểm tra phương thức `@Cacheable` thực sự dùng manager nào.

### 5.2. Ví dụ đặt TTL rõ ràng cho Redis qua Spring Data Redis

```java
@Configuration
@EnableCaching
public class RedisCachingConfig {
    @Bean
    public RedisCacheManager cacheManager(RedisConnectionFactory connectionFactory) {
        RedisCacheConfiguration config =
            RedisCacheConfiguration.defaultCacheConfig()
                .entryTtl(Duration.ofMinutes(5));

        return RedisCacheManager.builder(connectionFactory)
            .cacheDefaults(config)
            .build();
    }
}
```

Ví dụ dùng API thông dụng của Spring Data Redis; cần dependency và import tương ứng. Trong nhiều cấu hình mặc định, nếu không khai báo entry TTL, Redis cache có thể giữ entry không thời hạn. **Hãy kiểm tra cấu hình/phiên bản thực tế** thay vì coi mọi Spring Boot application đều có cùng default.

Đặc biệt, đừng đoán ý nghĩa của `Duration.ZERO`, `0` hoặc một property TTL bị bỏ trống qua tên trường. Các framework và phiên bản có thể dùng giá trị đặc biệt khác nhau cho “không expiry” hoặc “hết hạn ngay”; cần kiểm tra tài liệu/provider và xác minh bằng Redis `TTL` sau khi thực sự cache một kết quả.

### 5.3. Một bài kiểm tra tích hợp thực tế

1. Gọi API chứa phương thức `@Cacheable` để làm đầy cache.
2. Xác định **tên key thực** mà CacheManager đã ghi (có thể được prefix như `catalogProducts::P42`, phụ thuộc cấu hình và key generator).
3. Nếu dùng Redis, dùng `TTL` cho đúng key và xác nhận có thời hạn dương theo policy hay `-1` nếu cố ý không TTL.
4. Nếu dùng Caffeine, kiểm tra cấu hình cache manager và dùng test `Ticker` hoặc mô phỏng thời gian để quan sát expiration.
5. Cập nhật nguồn rồi đọc lại bằng API; xác minh invalidation hoặc version guard hoạt động, không chỉ kiểm tra cú pháp annotation.

Một lời khai “đã cấu hình TTL” chưa đủ nếu key thực tế được viết bởi đường code khác hoặc provider không dùng cấu hình đó.

## 6. Rủi ro của entry không thời hạn

### 6.1. Dữ liệu cũ kéo dài vô hạn

Nếu nguồn đổi từ v1 sang v2 mà không có event invalidation đáng tin cậy, key v1 không TTL có thể tiếp tục trả v1 cho mọi lượt hit trong thời gian dài. Với trang mô tả sản phẩm, đây có thể là lỗi trải nghiệm; với giá giao dịch, tồn kho, số dư hoặc quyền truy cập, nó có thể là **lỗi nghiệp vụ hoặc bảo mật**.

```mermaid
sequenceDiagram
    participant U as Client
    participant A as Ứng dụng
    participant C as Cache không TTL
    participant DB as Nguồn dữ liệu
    U->>A: Đọc lần đầu
    A->>C: GET P42
    C-->>A: Miss
    A->>DB: Đọc P42 v1
    DB-->>A: v1
    A->>C: PUT P42 v1, không TTL
    A-->>U: v1
    Note over DB: Dữ liệu đã được cập nhật lên v2
    U->>A: Đọc lại sau một thời gian dài
    A->>C: GET P42
    C-->>A: Hit v1
    A-->>U: v1 (cũ)
```

Tăng hit rate không giải quyết được rủi ro này. Cần đo **servedVersion** so với **sourceVersion** hoặc độ trễ lan truyền cập nhật thay vì chỉ xem cache hit và độ trễ.

### 6.2. Tăng cardinality và dung lượng

Không TTL đặc biệt nguy hiểm với key được tạo theo người dùng, tenant, query parameters hoặc phiên bản dữ liệu. Giả sử hệ thống tạo **50 key mới/giây**, mỗi entry chiếm trung bình **3 KB resident**, và không eviction:

```text
Key mới trong 24 giờ = 50 × 86.400 = 4.320.000 key
Bộ nhớ entry ước tính = 4.320.000 × 3 KB = 12.960.000 KB ≈ 12,96 GB
```

Đây là ước tính theo giả định kích thước thập phân, chưa tính buffer, overhead bổ sung hoặc replication. Dù từng entry nhỏ, bộ nhớ có thể tăng rất nhanh. Đối với cache local trên nhiều JVM, cùng working set được giữ trên nhiều instance làm tăng tổng footprint.

**TTL và giới hạn dung lượng là hai cơ chế khác nhau:** TTL không tự giới hạn số key được tạo trong cùng cửa sổ; `maximumSize`/`maximumWeight` và Redis `maxmemory` bảo vệ sức chứa nhưng có thể eviction cả entry chưa hết hạn. Khi eviction tăng, hit rate giảm và tải nguồn tăng.

### 6.3. Chính sách Redis `volatile-*` có thể bỏ qua key không TTL

Các chính sách eviction Redis dạng **`volatile-*`** chỉ chọn key có thông tin expiration làm ứng viên. Nếu cache chứa nhiều key **không TTL**, chúng có thể không được chọn để eviction theo nhóm policy đó. Khi đạt `maxmemory`, Redis có thể không loại được đủ dữ liệu và trả lỗi cho các lệnh ghi cần thêm bộ nhớ.

| Chính sách Redis | Key không TTL có thể bị eviction vì áp lực `maxmemory`? | Gợi ý kiểm tra |
| --- | --- | --- |
| `allkeys-lru`, `allkeys-lfu` và các `allkeys-*` phù hợp | Có thể | Tính cả nhóm key không TTL vào tập ứng viên |
| `volatile-lru`, `volatile-lfu`, `volatile-ttl` và các `volatile-*` phù hợp | Không thuộc tập ứng viên chỉ vì không có expiration | Nhiều key `TTL=-1` có thể gây thiếu ứng viên |
| `noeviction` | Không evict tự động vì `maxmemory` | Lệnh ghi làm tăng bộ nhớ có thể thất bại khi chạm giới hạn |

Chi tiết chính sách và hành vi giới hạn bộ nhớ phải được xác minh theo phiên bản Redis đang chạy. Đừng dùng TTL như một đảm bảo về sức chứa; cấu hình `maxmemory-policy` phải phù hợp loại key lưu trong instance đó.

### 6.4. Key không TTL cũng có thể “biến mất”

Entry không TTL có thể bị eviction, xóa thủ công, xóa theo deployment hoặc biến mất khi process/cache không được khôi phục. Vì vậy **không sử dụng cache làm nguồn dữ liệu bền vững duy nhất** chỉ vì key `TTL=-1`.

Với Caffeine local, restart JVM làm mất các entry trong tiến trình. Với Redis, việc khôi phục dữ liệu phụ thuộc cấu hình persistence, replication và hạ tầng; một key không expiry không có nghĩa được lưu an toàn như transaction trong database.

## 7. Khi nào có thể chủ ý dùng no-TTL?

No-TTL có thể là lựa chọn hợp lý, nhưng cần **chứng minh được dữ liệu vẫn đúng và sức chứa có kiểm soát**.

| Trường hợp | No-TTL có phù hợp? | Điều kiện tối thiểu |
| --- | --- | --- |
| Nội dung bất biến, key chứa hash nội dung | Thường có thể | Content hash không thay đổi, giới hạn size/retention cho phiên bản cũ |
| Bảng tra cứu hiếm thay đổi | Có thể với quy trình rõ | Event invalidation đáng tin cậy, cơ chế kiểm tra version và giới hạn memory |
| Cấu hình ứng dụng có thể đổi nóng | Rủi ro nếu không invalidation | Có version hoặc cơ chế push update tới mọi instance |
| Giá sản phẩm cập nhật thường xuyên | Thường không nên chỉ dựa vào no-TTL | Invalidation, version, fallback nguồn cho thao tác chốt |
| Quyền truy cập và chính sách bảo mật | Cần đánh giá rất nghiêm ngặt | Không chấp nhận stale ngoài hợp đồng; đường xác minh có thẩm quyền |
| Query tìm kiếm với vô số tổ hợp filter | Thường không phù hợp | Giới hạn cardinality, admission và eviction; cân nhắc không cache |

**Versioned keys:** nếu tài nguyên có phiên bản bất biến, key dạng `article:123:v8` có thể không TTL mà vẫn không gây trả nhầm nội dung v7 khi caller biết đúng version v8. Nhưng phải có cơ chế xác định **version hiện hành**, đồng thời dọn các phiên bản cũ để tránh rò bộ nhớ. Nếu pointer `article:123:latest` vẫn bị cache cũ không TTL thì versioned keys chưa giải quyết toàn bộ bài toán.

## 8. Invalidation là bắt buộc nếu dữ liệu thay đổi mà không TTL

Khi quyết định giữ entry không hết hạn theo thời gian, ứng dụng phải định nghĩa **đường loại bỏ/cập nhật chủ động** sau khi dữ liệu gốc thay đổi.

### 8.1. Cache-aside với invalidation sau commit

```text
PUT /products/P42
    → update database, commit thành công
    → invalidate catalog:product:P42
    → request đọc tiếp theo miss và nạp bản mới
```

Với Spring, `@CacheEvict` hữu ích khi dùng đúng CacheManager và thời điểm gọi phù hợp. Tuy nhiên, transaction DB và Redis/cache local không tự động nguyên tử với nhau; nếu xóa cache thất bại sau commit, key cũ không TTL có thể tồn tại rất lâu. Với yêu cầu phục hồi bền vững, cân nhắc **transactional outbox**: ghi ý định invalidation cùng transaction DB, sau đó worker retry và giám sát cho tới khi hoàn thành.

Ngay cả sau khi `DEL` thành công, có thể có **race condition**:

1. Loader A bắt đầu đọc nguồn và nhận v1.
2. Writer B ghi v2, commit và xóa cache key.
3. Loader A hoàn tất chậm rồi ghi v1 trở lại cache **không TTL**.
4. Các lượt hit sau đó tiếp tục thấy v1.

Giải pháp tùy hợp đồng: lưu `version` trong value, kiểm tra phiên bản trước khi ghi cache bằng cơ chế nguyên tử phù hợp, versioned key kèm nguồn version hiện hành tin cậy, hoặc bypass cache tại bước quyết định nhạy cảm. Không thể giải quyết triệt để chỉ bằng “đã gọi invalidation một lần”.

### 8.2. Caffeine L1 và Redis L2 cần invalidation ở cả hai tầng

```text
Request → Caffeine L1 trên JVM → Redis L2 dùng chung → Database
```

Nếu Redis đã xóa key nhưng Caffeine L1 ở một JVM vẫn giữ v1 không TTL, các request tới JVM đó vẫn hit v1 mà không đi đến Redis. Cần:

- Cơ chế phân phối invalidation đến từng instance, xử lý trường hợp instance offline và khởi động lại.
- Durable event/replay hoặc kiểm tra version để khôi phục sau khi mất thông điệp; Pub/Sub đơn giản không tự bảo đảm nhận bù.
- Kiểm soát thời gian tối đa của bản cũ bằng TTL hữu hạn nếu hợp đồng không thể chịu stale dài.
- Đo **version đã phục vụ** theo instance, thay vì giả định “L2 đã xóa” là mọi client đều thấy bản mới.

Nếu nghiệp vụ phải **read-your-writes**, có thể truyền version tối thiểu từ kết quả ghi sang lần đọc và chỉ chấp nhận cache entry có version đủ mới; nếu không thì đọc nguồn có thẩm quyền.

## 9. Kiểm tra no-TTL trong vận hành

### 9.1. Định nghĩa kỳ vọng trước khi scan

Phân loại cache theo policy, ví dụ:

| Cache namespace | Loại dữ liệu | Chính sách minh họa | Phát hiện bất thường |
| --- | --- | --- | --- |
| `catalog:product:*` | Giá và mô tả đang thay đổi | TTL 60 giây + invalidation sau commit | `TTL=-1` là vi phạm cấu hình |
| `lookup:immutable:*` | Dữ liệu bất biến theo content hash | Không TTL, có giới hạn sức chứa | No-TTL là hợp lệ; cần theo dõi memory/retention |
| `user:permissions:*` | Phạm vi truy cập | TTL ngắn hoặc kiểm tra version/nguồn theo yêu cầu | No-TTL hoặc stale quá mức là cảnh báo nghiêm trọng |
| `search:query:*` | Kết quả tìm kiếm nhiều biến thể | TTL ngắn, giới hạn cardinality | Key không TTL làm tăng dung lượng |

Các TTL là **ví dụ học thuật**; cần chọn theo ngân sách độ mới, tải nguồn, mức cập nhật và đặc tính nghiệp vụ thực tế.

### 9.2. Kiểm tra một mẫu key Redis

```redis
SCAN 0 MATCH catalog:product:* COUNT 100
TTL catalog:product:P42
PTTL catalog:product:P42
MEMORY USAGE catalog:product:P42
```

`SCAN` duyệt từng đợt, không chặn theo cách quét toàn bộ bằng `KEYS *`; tuy nhiên một lượt scan đầy đủ cần xử lý cursor cho tới khi trả về 0, có thể thấy key lặp hoặc key thay đổi giữa các lượt, và vẫn tiêu thụ tài nguyên. Hãy dùng giới hạn tốc độ, sampling hoặc metric theo namespace cho Redis production. `MEMORY USAGE` đo ước lượng memory mà Redis dùng cho key hiện tồn tại tại thời điểm truy vấn, không phải toàn bộ RSS hoặc chi phí replication.

Một bản báo cáo hữu ích nên chứa **số key mẫu, tỷ lệ `TTL=-1`, namespace/owner, policy kỳ vọng, kích thước ước tính và thời gian phát hiện**. Không đưa giá trị nhạy cảm của cache vào log chỉ để đo TTL.

### 9.3. Dashboard tối thiểu

| Chỉ số | Câu hỏi trả lời |
| --- | --- |
| Tỷ lệ key no-TTL theo namespace | Có key nào tồn tại vô thời hạn ngoài policy không? |
| Redis `used_memory`, RSS, fragmentation | Dung lượng đang tăng do entry hay do allocator/runtime? |
| Redis `expired_keys` và `evicted_keys` | Key đang hết hạn theo thời gian hay bị loại do áp lực memory? |
| Caffeine estimated size, eviction count, JVM heap/GC | Working set local có làm ứng dụng quá tải không? |
| Cache hit/miss, loader time, p95/p99 | No-TTL tác động thế nào đến độ trễ và tải nguồn? |
| `sourceVersion` so với `servedVersion` | Hit nhanh có đang trả dữ liệu cũ không? |
| Invalidation success/failure, backlog | Có cập nhật nào bị thất lạc hoặc chưa áp dụng không? |

Một tỷ lệ `TTL=-1` cao **không đủ để kết luận lỗi** nếu namespace được thiết kế lưu dữ liệu bất biến. Ngược lại, một tỷ lệ rất thấp cũng có thể nguy hiểm nếu rơi vào key quyền truy cập quan trọng. Hãy đối chiếu từng namespace với hợp đồng dữ liệu.

## 10. Thiết kế test cho key không TTL

### Test 1. Redis phân biệt no-TTL và missing

Tạo key có và không có expiry trong môi trường test, rồi xác nhận:

```text
SET lesson:ttl:noexpiry v1       → TTL = -1
SET lesson:ttl:expires v1 EX 30  → TTL nằm trong [0, 30]
TTL lesson:ttl:unknown          → -2
```

Phân loại `-1`, `-2` và `0` thành ba trạng thái khác nhau. Kết thúc test bằng cách xóa đúng các key thử nghiệm.

### Test 2. Ghi đè làm mất TTL

1. Ghi một key với `EX 60`, xác nhận TTL dương.
2. Ghi đè bằng `SET key v2` thông thường, kiểm tra TTL trở thành `-1`.
3. Gắn lại `EX 60` rồi ghi đè bằng `SET ... KEEPTTL`, xác nhận TTL vẫn dương.
4. Kiểm thử lại tầng Redis client/serializer của ứng dụng vì API wrapper có thể dùng lệnh ghi khác bạn dự đoán.

### Test 3. Caffeine không có expiry nhưng có eviction

Đặt `maximumSize(100)` và **không có expiration**, nạp một key, dùng `Ticker` giả lập nhiều ngày; khi không có áp lực size, key vẫn hit. Sau đó nạp nhiều key khác và đo eviction. Không khẳng định key đầu tiên chắc chắn bị evict vì Caffeine có chính sách chọn nạn nhân theo hành vi truy cập; mục tiêu là chứng minh **no-TTL không ngăn eviction khi sức chứa bị giới hạn**.

### Test 4. Spring Cache có áp dụng TTL thật không?

Gọi API để cache giá trị, xác định CacheManager thực tế, sau đó kiểm tra key bằng Redis `TTL` hoặc kiểm thử expiration Caffeine. Đừng chỉ đọc property ứng dụng và kết luận: cần có bằng chứng key **đang được tạo bởi chính code path đó** mang TTL đúng.

### Test 5. Cập nhật nguồn khi key không TTL

1. Nạp v1 vào cache.
2. Cập nhật DB thành v2.
3. Mô phỏng sự kiện invalidation bị mất hoặc Redis tạm lỗi.
4. Đọc lại; đo xem v1 tồn tại bao lâu và API có vi phạm hợp đồng không.
5. Khôi phục worker/invalidation, xác nhận v2 xuất hiện trên mọi instance.
6. Nếu có read-your-writes, kiểm tra caller vừa ghi không bị trả v1.

**Kết quả mong muốn** phải được đặt theo mức chấp nhận stale. Với endpoint không được phép stale, đường đọc phải xác minh nguồn/version hoặc từ chối khi không thể bảo đảm, thay vì báo thành công với dữ liệu cũ.

### Test 6. Áp lực bộ nhớ và restart

- Nạp liên tục key duy nhất vào namespace no-TTL, ghi nhận tốc độ tăng key/giây, `used_memory`, eviction và p99.
- Kiểm tra các chính sách Redis `volatile-*` khi phần lớn key không TTL: liệu có đủ ứng viên eviction hay lệnh ghi bắt đầu bị từ chối?
- Khởi động lại một instance Caffeine test; xác nhận cache local bị lạnh và nguồn có chịu được lượng miss không.
- Không dùng `FLUSHALL` hoặc xóa diện rộng trên production để kiểm tra hiện tượng này.

## 11. Quy trình xử lý khi phát hiện key không TTL ngoài dự kiến

1. **Khoanh vùng:** xác định namespace, key type, người sở hữu, tốc độ tăng, memory footprint và mức quan trọng nghiệp vụ. Không in payload nhạy cảm.
2. **Xác nhận nguồn tạo key:** tra code path ghi thực tế và xem `SET`, `PERSIST`, cache manager default hoặc config khác có bỏ TTL hay không.
3. **Kiểm tra hậu quả:** so version nguồn/cache, tuổi dữ liệu, số instance có bản cũ, tỷ lệ stale và mức tăng memory.
4. **Sửa gốc:** áp dụng TTL khi ghi, cấu hình provider đúng tên cache; thêm invalidation/version guard nếu dữ liệu thay đổi nhanh. Đảm bảo đường ghi đè không làm mất TTL.
5. **Xử lý key tồn đọng có kiểm soát:** áp dụng expiration cho các key xác định rõ hoặc invalidation theo namespace/cụ thể. Tính trước nguy cơ hàng loạt key cùng hết hạn gây stampede.
6. **Phòng tái phát:** test tích hợp kiểm TTL thật, metric về tỷ lệ no-TTL và cảnh báo khi lệch policy.

Nếu cần thêm TTL cho các key cũ, phải cân nhắc key nào còn hợp lệ. Chỉ gắn TTL 60 giây lên một giá trị sai đã tồn tại vài ngày **không sửa ngay dữ liệu sai**. Trong trường hợp đó cần invalidation hoặc làm mới theo nguồn trước khi trả cho người dùng.

## 12. Sai lầm thường gặp

**Sai lầm 1: “`TTL=-1` nghĩa là key đã hết hạn.”** `-1` là key **còn tồn tại và không có expiration**; `-2` mới là key không tồn tại.

**Sai lầm 2: “Không có TTL thì key chắc chắn tồn tại mãi.”** Key vẫn có thể bị `DEL`, invalidation, eviction, khởi động lại mất dữ liệu hoặc các chính sách khác.

**Sai lầm 3: “`SET key newValue` giữ TTL cũ.”** Ghi đè bằng Redis `SET` thông thường làm mất TTL trước đó; cần `KEEPTTL` hoặc đặt lại expiry đúng policy.

**Sai lầm 4: “Caffeine có `maximumSize` nên key tự hết hạn.”** Size-based eviction khác time-based expiration.

**Sai lầm 5: “Thêm `@Cacheable` là có TTL mặc định 5 phút.”** TTL phụ thuộc provider/CacheManager và cấu hình cụ thể.

**Sai lầm 6: “Hit rate gần 100% nghĩa là cache rất tốt.”** Entry no-TTL có thể gây stale lâu, làm lệch dữ liệu nghiệp vụ dù latency đẹp.

**Sai lầm 7: “Redis `maxmemory` luôn eviction mọi key.”** Chính sách `volatile-*` chỉ có ứng viên mang expiration; `noeviction` không chọn key để đẩy ra.

**Sai lầm 8: “Dùng versioned key thì không cần quản lý dung lượng.”** Mỗi version cũ vẫn chiếm tài nguyên cho tới khi bị loại theo policy.

## 13. Câu hỏi tự kiểm tra

**Câu 1.** Redis trả `TTL catalog:P42 = -1`. Điều này cho biết gì và điều gì chưa được chứng minh?

*Gợi ý:* Key còn tồn tại, không có expiry. Chưa chứng minh dữ liệu mới, an toàn hay tồn tại bền vững qua restart.

**Câu 2.** Key ban đầu có `TTL=60`. Sau khi ứng dụng gọi `SET key newValue`, `TTL` thành `-1`. Vì sao?

*Gợi ý:* Ghi đè bằng SET thông thường làm mất timeout cũ; cần đặt TTL mới hoặc dùng `KEEPTTL` nếu muốn giữ hạn còn lại.

**Câu 3.** Caffeine chỉ cấu hình `maximumSize(10_000)`. Sau hai ngày không truy cập, entry có bắt buộc hết hạn theo thời gian không?

*Gợi ý:* Không. Nó không có time-based expiration; vẫn có thể bị loại vì sức chứa hoặc invalidation.

**Câu 4.** API truy vấn giá sản phẩm dùng Spring `@Cacheable` và Redis, nhưng key thực tế có `TTL=-1`. Cần kiểm tra gì?

*Gợi ý:* CacheManager/provider, cấu hình TTL theo cache name, đường ghi thực tế, lệnh ghi đè và phiên bản thư viện.

**Câu 5.** Redis chạy `volatile-lru`, có 90% key không TTL và bộ nhớ đã gần `maxmemory`. Điều gì đáng lo?

*Gợi ý:* Key không TTL không nằm trong tập ứng viên eviction của volatile policy; Redis có thể thiếu key đủ điều kiện để evict và gặp lỗi ghi do giới hạn memory.

**Câu 6.** Nội dung bất biến dùng key theo content hash và không TTL. Còn cần quản lý gì?

*Gợi ý:* Working set, cache size/weight, retention các phiên bản cũ, eviction, monitoring và quy trình xử lý metadata hoặc con trỏ version hiện hành.

**Câu 7.** Redis đã xóa key cập nhật giá nhưng một instance dùng Caffeine vẫn trả giá cũ. Vì sao?

*Gợi ý:* Cache L1 ở từng JVM độc lập với Redis L2; cần event invalidation, TTL hữu hạn, replay hoặc version check liên instance.

## Ghi nhớ

**Mục cache không có thời hạn nghĩa là nó không tự hết hạn vì thời gian; không có nghĩa nó bất biến, chính xác mãi hoặc không bao giờ bị loại.** Với Redis, `TTL=-1` là tín hiệu trực tiếp để kiểm tra, còn `SET` không có `EX/PX`, ghi đè làm mất TTL và `PERSIST` là những nguồn thường gặp. Với Caffeine và Spring Cache, phải xác minh cấu hình expiration của cache provider thực tế. Hãy coi no-TTL là một **quyết định thiết kế có chủ đích**: chỉ chấp nhận khi có hợp đồng độ mới, cơ chế invalidation/version, giới hạn dung lượng và phép đo độ trễ, tải nguồn, stale rate, eviction. Nhờ vậy cache trong **DATA_CACHING** thực sự giảm tải mà vẫn giữ tính đúng đắn và khả năng vận hành.
