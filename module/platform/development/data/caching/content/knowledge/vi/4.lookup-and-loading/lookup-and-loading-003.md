# Trình tự kiểm tra cache, tải nguồn và lưu kết quả

> **Module:** DATA_CACHING · **Chương:** Tra cứu và nạp
>
> Một đường đọc có cache cần thực hiện đúng thứ tự: **xác định phạm vi và khóa → tra cache → kiểm tra giá trị hit → khi miss thì tải nguồn → cân nhắc lưu kết quả với TTL/giới hạn phù hợp → trả dữ liệu**. Trình tự tưởng đơn giản này quyết định cache có thực sự giảm độ trễ, giảm tải nguồn và vẫn bảo vệ tính đúng đắn, độ mới, dung lượng hay không. Bài học áp dụng cho cache cục bộ Caffeine, cache phân tán Redis và lớp tích hợp Spring Cache.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Diễn giải từng bước của **cache-aside / lazy loading**, phân biệt cache hit, miss và trường hợp dữ liệu cache không hợp lệ.
2. Chọn vị trí xác thực quyền, chuẩn hóa tham số, tạo key, deserialize, đọc nguồn và ghi cache sao cho tránh trả nhầm dữ liệu.
3. Thiết kế thời gian sống (TTL), giới hạn dung lượng (eviction), invalidation và chính sách cho kết quả không tìm thấy, lỗi tạm thời.
4. Phân tích cạnh tranh đồng thời giữa nhiều lượt miss hoặc giữa một lượt miss và thao tác cập nhật dữ liệu.
5. Áp dụng luồng nạp với Redis/Spring Cache/Caffeine và đo hit rate, độ trễ, tải nguồn, độ mới để xác minh hiệu quả.

## 2. Cache-aside: trình tự đọc chuẩn

**Cache-aside** (còn gọi là *lazy loading* ở ngữ cảnh này) là chiến lược ứng dụng tự quản lý việc đọc cache và chỉ lấy dữ liệu từ nguồn khi cache không cung cấp được kết quả hợp lệ. Nguồn dữ liệu có thẩm quyền vẫn là nơi xác định dữ liệu chính xác.

```mermaid
flowchart TD
    A["Nhận yêu cầu đọc"] --> B["Xác thực quyền; chuẩn hóa đầu vào; tạo cache key"]
    B --> C["GET từ cache"]
    C --> D{"Cache có kết quả hợp lệ?"}
    D -->|"Hit hợp lệ"| E["Trả kết quả theo chính sách độ mới"]
    D -->|"Miss, lỗi decode, hoặc dữ liệu không hợp lệ"| F["Tải từ nguồn có thẩm quyền"]
    F --> G{"Nguồn trả loại kết quả nào?"}
    G -->|"Dữ liệu thành công"| H["Tạo snapshot/DTO; xác định TTL"]
    H --> I["SET cache có giới hạn vòng đời"]
    I --> J["Trả dữ liệu vừa tải"]
    G -->|"Không tìm thấy"| K["Không cache hoặc cache sentinel ngắn hạn theo chính sách"]
    K --> L["Trả not-found đúng ngữ nghĩa"]
    G -->|"Lỗi tạm thời"| M["Áp dụng chính sách xử lý lỗi/fallback"]
```

### Bước 1 — Xác thực, chuẩn hóa yêu cầu và xác định key

Trước khi quyết định sử dụng bản sao, ứng dụng phải biết *ai được phép đọc gì* và yêu cầu thực sự có ý nghĩa thế nào.

- Kiểm tra quyền theo thiết kế hệ thống. Với dữ liệu phụ thuộc người dùng, tenant hoặc chính sách quyền, không được bỏ qua kiểm tra chỉ vì có cache hit.
- Áp dụng cùng quy tắc chuẩn hóa cho **key** và **truy vấn nguồn**: giá trị mặc định, ngôn ngữ, múi giờ, sort, phân trang và bộ lọc.
- Key phải chứa đủ danh tính và ngữ cảnh làm thay đổi kết quả, ví dụ `catalog:product:v2:tenant:42:id:982:locale:vi`.
- Không đưa request ID ngẫu nhiên hay timestamp hiện tại vào key nếu chúng không thuộc ngữ nghĩa dữ liệu; nếu làm vậy gần như mỗi yêu cầu tạo một mục mới.

Khóa đúng là điều kiện để một hit có thể được dùng an toàn. **Đặt TTL ngắn không sửa được key thiếu tenant hoặc thiếu phạm vi quyền.**

### Bước 2 — Tra cứu cache

Ứng dụng gọi `get(key)`. Kết quả có thể là:

| Tình huống | Ý nghĩa | Hành động tiếp |
| --- | --- | --- |
| Có value hợp lệ và còn được dùng theo hợp đồng | **Cache hit** | Trả kết quả; vẫn thực hiện kiểm soát truy cập cần thiết |
| Không có key / hết hạn / đã bị evict | **Cache miss** | Đọc nguồn |
| Có bytes nhưng decode lỗi, schema version sai, scope không khớp | **Hit không sử dụng được** | Ghi metric, bỏ value lỗi, xem như miss hoặc áp dụng chính sách lỗi |
| Cache timeout hoặc không kết nối được | **Lỗi hạ tầng cache** | Quyết định đọc nguồn trực tiếp, trả lỗi hoặc dùng fallback phù hợp; không tự động xem mọi lỗi là miss vô hại |

Với Redis, một lệnh GET qua mạng vẫn tiêu tốn round trip và tài nguyên; với Caffeine, tra cứu thường là truy cập bộ nhớ trong JVM. Cả hai đều chỉ có lợi khi giá trị được tái sử dụng đủ nhiều và chi phí hit thấp hơn hoặc giúp giảm tải nguồn đáng kể.

### Bước 3 — Trên hit, kiểm tra điều kiện sử dụng rồi trả

Hit không nhất thiết đồng nghĩa kết quả an toàn:

- Giá trị cần tương thích phiên bản schema/serializer; key và value có thể có phiên bản riêng.
- Nếu dữ liệu phụ thuộc quyền, phạm vi quyền phải đúng **tại thời điểm trả kết quả** hoặc đáp ứng chính sách thu hồi quyền đã định nghĩa.
- TTL của cache không tự chứng minh dữ liệu mới đến mức nghiệp vụ yêu cầu. Nếu nguồn thay đổi nhưng cache chưa invalidation, snapshot có thể cũ.
- Không trả object mutable nội bộ để caller có thể sửa và làm thay đổi bản cache chung, đặc biệt với cache in-process.

Khi mọi điều kiện đều đạt, trả ngay, không cần gọi nguồn. Đây chính là lợi ích của một **hit hữu ích**.

### Bước 4 — Trên miss, tải nguồn có thẩm quyền

Lấy dữ liệu bằng đúng thông số tương ứng với key. Ưu tiên truy vấn được tối ưu và một DTO/bản chiếu nhỏ phù hợp với nhu cầu đọc. Ví dụ, để hiển thị thẻ sản phẩm chỉ cần ID, tên, ảnh và giá tham khảo, không nhất thiết tải toàn bộ entity cùng quan hệ ORM.

Không gom mọi tình huống thành “không tìm thấy”:

- **Tồn tại và đọc được:** tạo snapshot để trả và có thể lưu.
- **Không tồn tại:** trả 404 hoặc một kết quả not-found có kiểu rõ ràng; có thể negative-cache trong phạm vi xác định.
- **Không có quyền:** trả phản hồi quyền truy cập theo chính sách; không tái sử dụng kết quả chéo user/tenant.
- **Nguồn timeout, 5xx hoặc unavailable:** xử lý như lỗi tạm thời; không lưu nhầm thành “không tồn tại”.

Nếu nguồn trả dữ liệu qua replica có độ trễ đồng bộ, nạp cache từ replica **không bảo đảm** snapshot đã là dữ liệu mới nhất. Đối với nghiệp vụ cần nhất quán chặt, phải chọn nguồn đọc và cơ chế đồng bộ phù hợp.

### Bước 5 — Chuẩn hóa giá trị, quyết định có lưu và TTL bao lâu

Không phải mọi kết quả tải được đều nên cache. Trước khi ghi, hãy xem:

1. **Có được tái sử dụng không?** Nếu mỗi truy vấn có tham số độc nhất, có thể bỏ qua cache.
2. **Dữ liệu cũ được chấp nhận bao lâu?** TTL cần xuất phát từ hợp đồng nghiệp vụ và kế hoạch invalidation.
3. **Có thể lưu an toàn không?** Tránh giữ dữ liệu nhạy cảm không cần thiết; bảo đảm scope và serializer.
4. **Giá trị có kích thước hợp lý không?** Giới hạn kích thước đối tượng, số phần tử, số lượng key và eviction.
5. **Có khác biệt giữa kết quả thành công, không tìm thấy và lỗi?** Chúng cần chính sách riêng.

Ví dụ với mô tả sản phẩm ít đổi, TTL 120 giây có thể là một *giả thuyết thử nghiệm* nếu nghiệp vụ chấp nhận. Với dữ liệu nguồn đổi nhanh, TTL đó có thể quá dài; với dữ liệu công khai rất ổn định, nó có thể quá ngắn và gây miss liên tục.

### Bước 6 — Ghi cache rồi trả kết quả

Luồng đơn giản:

```text
result = cache.get(key)
if result is valid:
    return result

fresh = source.load(request)
if fresh is a cacheable success:
    cache.set(key, serialize(fresh), ttl)
return fresh
```

Với Redis, ưu tiên **ghi value và TTL trong cùng một thao tác** như `SET key value EX seconds` hoặc client `set(key, value, duration)`. Nếu ghi trước rồi mới đặt TTL bằng một lệnh riêng, sự cố giữa hai lệnh có thể để lại key không có thời hạn hết hạn như mong muốn.

Với cache không bắt buộc, nếu ghi cache thất bại sau khi đọc nguồn thành công, ứng dụng thường vẫn có thể trả dữ liệu nguồn; cần đo lỗi cache và bảo vệ nguồn khi miss tăng. Tuy nhiên, không áp dụng fallback theo thói quen cho hệ thống coi cache là thành phần bắt buộc của một hợp đồng nhất quán hoặc chức năng khác.

## 3. Một truy vấn chạy qua cache như thế nào?

Giả sử service tìm chi tiết sản phẩm công khai theo tenant, đang có:

```text
Request: tenant=42, productId=982
Key:     catalog:product:v2:tenant:42:id:982
TTL:     120 giây (giả định đã chấp nhận theo nghiệp vụ)
```

| Thời điểm | Trạng thái | Ứng dụng làm gì? | Tải nguồn |
| --- | --- | --- | --- |
| t=0 | Cache trống | GET miss → đọc DB → tạo DTO → SET kèm TTL → trả | 1 lượt |
| t=10 s | Key còn hạn | GET hit → trả DTO | 0 lượt |
| t=80 s | Key còn hạn | GET hit → trả DTO | 0 lượt |
| t=121 s | Key đã hết hạn nếu chưa được làm mới | GET miss → đọc DB → SET TTL mới → trả | 1 lượt |

**Hit rate** trong bốn yêu cầu minh họa là 2/4 = 50%. Hit rate không phải tỷ lệ tất cả yêu cầu nhanh: còn phụ thuộc độ trễ hit, kích thước value, mạng và cơ chế deserialize. Khi tải lớn, cũng cần đo p95/p99, không chỉ trung bình.

Một mô hình độ trễ gần đúng:

```text
h       = số hit hợp lệ / số lần tra cứu cache
L_hit   = độ trễ request trên đường hit
L_miss  = độ trễ request trên đường miss (gồm đọc nguồn, có thể gồm ghi cache)

E[L] ≈ h × L_hit + (1 - h) × L_miss
```

Nếu hit mất 2 ms, miss mất 45 ms và hit rate 80% thì trung bình lý tưởng ≈ 10,6 ms. Đây là ví dụ số học, chưa tính lỗi, concurrency và thay đổi phân bố lưu lượng. Với 20% request theo đường miss chậm, p95 vẫn có thể gần đường miss.

## 4. Caffeine: đường nạp trong bộ nhớ của một instance

Khi cache đặt ngay trong JVM, Caffeine phù hợp cho dữ liệu nhỏ/vừa, cần đọc nhanh và cho phép mỗi instance có bản sao riêng.

```java
// Ví dụ Java 17+; ProductCard và ProductRepository là kiểu nghiệp vụ.
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

public final class ProductCardLookup {
    private final ProductRepository repository;
    private final Cache<String, ProductCard> cache =
            Caffeine.newBuilder()
                    .maximumSize(10_000)
                    .expireAfterWrite(Duration.ofMinutes(2))
                    .recordStats()
                    .build();

    public ProductCardLookup(ProductRepository repository) {
        this.repository = repository;
    }

    public ProductCard get(String tenantId, long productId) {
        // tenantId phải lấy/đối chiếu qua ngữ cảnh đã xác thực.
        String key = tenantId + ":" + productId;
        return cache.get(key, ignored ->
                repository.loadCard(tenantId, productId));
    }
}
```

Điểm đáng chú ý:

- `cache.get(key, mappingFunction)` của Caffeine nạp giá trị khi key không có và điều phối phép tính cho cùng key theo hợp đồng của API; giúp giảm nhiều lượt nạp trùng **trong cùng cache instance**. Nếu loader trả `null`, Caffeine không lưu giá trị đó; cần xử lý not-found riêng.
- TTL và `maximumSize` làm giảm nguy cơ giữ dữ liệu quá lâu hoặc chiếm bộ nhớ vô hạn; số ví dụ cần được đo và chỉnh theo thực tế.
- Các JVM khác nhau có cache riêng. Nhiều instance cùng miss vẫn có thể đồng thời truy vấn nguồn. `cache.invalidate(key)` của một instance không tự invalidation bản của instance khác.
- Key ghép `tenantId + ":" + productId` trong ví dụ chỉ phù hợp nếu thành phần được ràng buộc định dạng đủ chặt; ở hệ thống tổng quát nên dùng key encoder không nhập nhằng.
- Nên dùng `ProductCard` bất biến; nếu value mutable bị chia sẻ giữa thread, caller có thể vô tình thay đổi bản cache.

Caffeine thường tránh chi phí serialize/deserialize trên từng hit, nhưng cache nằm trong heap nên cần theo dõi bộ nhớ, allocation và GC. Sau khi restart, cache trống và các request đầu tiên sẽ đi qua nguồn.

## 5. Redis: ứng dụng trực tiếp quản lý đường GET → nguồn → SET

Redis thích hợp khi nhiều instance muốn chia sẻ một bản cache qua mạng. Với một cache-aside đơn giản, mỗi instance thực hiện cùng thứ tự:

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Application
    participant R as Redis
    participant D as Database
    C->>A: GET /products/982
    A->>A: Kiểm tra quyền + tạo key
    A->>R: GET key
    alt Hit hợp lệ
        R-->>A: JSON/bytes
        A-->>C: DTO
    else Miss
        R-->>A: nil
        A->>D: Đọc dữ liệu theo tenant và ID
        D-->>A: Snapshot
        A->>R: SET key snapshot EX ttl
        A-->>C: DTO mới đọc
    end
```

Ví dụ Java/Spring sử dụng Redis String chứa JSON; mã được chia thành hai file theo tên class:

```java
// ProductCard.java
public record ProductCard(
        int schemaVersion,
        String tenantId,
        long productId,
        String title,
        long updatedAtEpochMillis
) {}
```

```java
// ProductCardService.java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.time.Duration;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Service;

@Service
public class ProductCardService {
    private static final Duration TTL = Duration.ofSeconds(120);
    private final StringRedisTemplate redis;
    private final ObjectMapper mapper;
    private final ProductRepository repository;

    public ProductCardService(StringRedisTemplate redis,
                              ObjectMapper mapper,
                              ProductRepository repository) {
        this.redis = redis;
        this.mapper = mapper;
        this.repository = repository;
    }

    public ProductCard get(String tenantId, long productId)
            throws JsonProcessingException {
        // Caller bắt buộc đã được xác thực và kiểm tra quyền truy cập.
        String key = "catalog:product:v2:tenant:" + tenantId
                + ":id:" + productId;

        String json = redis.opsForValue().get(key);
        if (json != null) {
            try {
                ProductCard cached = mapper.readValue(json, ProductCard.class);
                if (cached.schemaVersion() == 2
                        && cached.tenantId().equals(tenantId)
                        && cached.productId() == productId) {
                    return cached;
                }
            } catch (JsonProcessingException malformedValue) {
                // Ghi metric cache_decode_error; coi dữ liệu hỏng là miss.
            }
        }

        // Giả định không tìm thấy sẽ ném ProductNotFoundException.
        ProductCard fresh = repository.loadCard(tenantId, productId);
        if (fresh.schemaVersion() != 2
                || !fresh.tenantId().equals(tenantId)
                || fresh.productId() != productId) {
            throw new IllegalStateException("Unexpected source projection");
        }

        // Ghi value và TTL trong cùng một thao tác Redis.
        redis.opsForValue().set(key, mapper.writeValueAsString(fresh), TTL);
        return fresh;
    }
}
```

Đây là ví dụ **đường đi chính**, giả định `ProductRepository` của ứng dụng đã được định nghĩa, `loadCard` trả kết quả hợp lệ hoặc ném lỗi not-found, và `tenantId` đã được lấy/kiểm tra từ ngữ cảnh xác thực. Trên môi trường thật phải hoàn thiện:

- **Kiểm soát lỗi Redis:** Lỗi kết nối/timeout không phải lỗi JSON; cần timeout phù hợp, metrics và chính sách fallback được kiểm chứng.
- **Schema:** Kiểm tra version và scope, thêm cơ chế xử lý payload cũ khi triển khai phiên bản mới. Không tự động deserialize kiểu tùy ý từ dữ liệu không tin cậy.
- **Concurrency:** Mã trên chưa chống nhiều request miss cùng key; nếu tải cao, cần request coalescing/single-flight hoặc điều phối phù hợp.
- **Invalidation:** Sau khi cập nhật nguồn thành công, phải vô hiệu hóa những key liên quan; chỉ TTL không đủ nếu yêu cầu độ mới ngắn hơn TTL.
- **Key encoding:** `tenantId` ở ví dụ phải được giới hạn hoặc encode để tránh ký tự phân cách gây nhập nhằng và để không lộ thông tin nhạy cảm.
- **Lưu kết quả:** Việc ghi cache không được làm mất phản hồi nguồn đã đọc thành công nếu cache chỉ là cơ chế tối ưu tùy chọn. Cần tách rõ chính sách này khỏi luồng minh họa.

Redis dùng chung một key giữa nhiều instance nhưng không tự bảo đảm rằng cache và database luôn có cùng revision. Nó cũng không tự tạo khóa đồng bộ mỗi khi một key miss.

## 6. Spring Cache: luồng nạp được đóng gói trong @Cacheable

Với Spring Cache, service có thể để abstraction quản lý tra cứu và ghi cache:

```java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class CatalogQueryService {
    private final ProductRepository repository;

    public CatalogQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productCard",
        key = "#p0 + ':' + #p1",
        sync = true
    )
    public ProductCard get(String tenantId, long productId) {
        // Chỉ chạy khi cache không thể trả kết quả theo cơ chế provider.
        return repository.loadCard(tenantId, productId);
    }
}
```

Cần bật `@EnableCaching`, có `CacheManager` phù hợp và đảm bảo lời gọi đi qua **Spring proxy**. Lời gọi từ một method khác ngay trong cùng bean đến method `@Cacheable` thường không qua proxy, nên annotation có thể không được áp dụng. Giả định tenant/quyền được kiểm soát ở ranh giới phù hợp, không lấy tenant ID do client tự khai mà không xác thực.

**Luồng do Spring quản lý** thường là: tạo key → hỏi cache provider → nếu hit thì trả value → nếu miss thì gọi method nguồn → ghi value theo chính sách → trả. TTL, giới hạn kích thước và serialization thường cấu hình ở provider/cache manager, **không tự sinh ra chỉ vì có `@Cacheable`**.

`sync = true` yêu cầu cache provider hỗ trợ đồng bộ các lời gọi nạp đồng thời. Với Caffeine, nó có thể giúp giảm nạp trùng cho cùng key **trong một instance**. Không suy ra nó cung cấp single-flight toàn cụm khi mỗi instance giữ cache riêng, hay tự động khóa phân tán Redis giữa mọi process. Tùy cache implementation, cách hỗ trợ và giới hạn của `sync` khác nhau.

Khi có nhiều kết quả có thể trả khác nhau theo quyền, ngôn ngữ, phiên bản, phải đưa đúng tham số vào key hoặc tránh tái sử dụng bản cache không phù hợp. Một biểu thức SpEL mặc định chỉ dựa trên hai tham số sẽ không tự hiểu chính sách bảo mật.

## 7. Cache miss đồng thời: cache stampede

Giả sử một sản phẩm “hot” đang có 5.000 request/s. Đúng lúc key hết hạn, hàng trăm request cùng đến trước khi lần tải đầu tiên hoàn tất:

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant C as Request C
    participant X as Cache
    participant D as Source
    par Gần như đồng thời
        A->>X: GET K
        X-->>A: miss
    and
        B->>X: GET K
        X-->>B: miss
    and
        C->>X: GET K
        X-->>C: miss
    end
    A->>D: load(K)
    B->>D: load(K)
    C->>D: load(K)
    Note over D: Cùng một khóa, tải nguồn lặp lại
```

**Cache stampede** là nhiều lượt miss cùng tái tạo một kết quả. Hậu quả là đột biến tải nguồn và tăng độ trễ, đặc biệt khi một loạt khóa có TTL giống nhau và hết hạn cùng lúc.

Các biện pháp:

| Biện pháp | Cơ chế | Giới hạn cần nhớ |
| --- | --- | --- |
| **Single-flight / coalescing** | Cho cùng key, chỉ một bên nạp; bên khác đợi kết quả | Thường chỉ trong một process nếu chưa có điều phối phân tán |
| **Refresh ahead** | Làm mới khóa nóng trước khi nó hết hạn | Tăng chi phí nạp nền; cần giới hạn, hủy khi không còn được truy cập |
| **TTL jitter** | Thêm biến thiên nhỏ cho TTL để các key không hết hạn cùng nhịp | Không ngăn nhiều request cùng miss **một** khóa nóng |
| **Stale-while-revalidate** | Tạm trả bản cũ rồi làm mới | Chỉ dùng khi nghiệp vụ chấp nhận bản cũ; phải giới hạn thời gian stale |
| **Distributed lock/lease** | Điều phối nạp cùng key giữa nhiều instance | Cần TTL lease, timeout, xử lý crash, xác thực quyền sở hữu khóa và re-check sau khi lấy lock |
| **Warmup có chọn lọc** | Nạp trước một số khóa thật sự nóng sau restart/deploy | Tốn tải nguồn, có thể làm đột biến tải nếu warmup toàn bộ |

Với khóa Redis phân tán, mẫu điều phối thường là **double-check**: thử đọc → miss → xin quyền nạp cùng key → **đọc lại cache sau khi giành được quyền** → chỉ đọc nguồn khi vẫn miss → ghi snapshot → giải phóng lease an toàn. Không được xóa lease của instance khác khi lease của mình đã hết hạn rồi được cấp lại; cần token sở hữu riêng và thao tác kiểm tra/xóa nguyên tử. Khi không giành được quyền, caller có thể chờ ngắn và retry có giới hạn hoặc dùng fallback được phép.

Không áp dụng “cho trả dữ liệu cũ” cho xác nhận thanh toán, quyền truy cập cần thu hồi tức thời hay các quyết định phải dựa trên trạng thái hiện hành.

## 8. Đọc nguồn và cập nhật nguồn chạy đồng thời: stale write race

Ngay cả khi ứng dụng xóa cache sau khi cập nhật, một request **đã đọc giá trị cũ** có thể ghi nó trở lại cache:

```mermaid
sequenceDiagram
    participant R as Reader (miss)
    participant D as Database
    participant W as Writer
    participant C as Cache
    R->>C: GET key
    C-->>R: miss
    R->>D: SELECT
    D-->>R: version 1
    W->>D: UPDATE version 2 (commit)
    W->>C: DEL key
    Note over C: Key đã bị xóa
    R->>C: SET key = version 1, TTL
    Note over C: Bản cũ vừa được nạp lại
```

Thứ tự thời điểm trên cho thấy **“ghi nguồn xong thì DEL key” là cần thiết trong nhiều thiết kế cache-aside nhưng không loại bỏ mọi race**. Một số hướng xử lý, tùy yêu cầu nhất quán:

1. **Giới hạn thời gian sai lệch bằng TTL:** Đơn giản, phù hợp dữ liệu hiển thị có thể chấp nhận cũ tối đa một khoảng rõ ràng.
2. **Revision/epoch trong danh tính cache:** Tạo khóa mang phiên bản dữ liệu, ví dụ `product:982:rev:17`, khi reader biết revision hiện hành từ một nguồn đáng tin; bản `rev:16` không được dùng cho revision mới. Đọc revision đáng tin cũng có chi phí và race riêng cần phân tích.
3. **Kiểm tra version trước khi ghi hoặc ghi có điều kiện:** Dùng version nguồn, so sánh và cập nhật nguyên tử tại cache khi phù hợp; không để snapshot version thấp ghi đè version cao. Các bước kiểm tra và ghi tách rời không đủ chống race.
4. **Điều phối đọc/ghi hoặc đồng bộ sự kiện invalidation:** Áp dụng theo khóa/tập dữ liệu, có xử lý retry và các thay đổi thứ tự; phức tạp hơn cache-aside thông thường.
5. **Đọc tại nguồn vào thời điểm quyết định quan trọng:** Không dựa vào cache khi cần nhất quán giao dịch, như trừ số dư hoặc giữ đơn vị tồn kho cuối cùng.

Không có một chính sách TTL/invalidation chung đúng cho mọi loại dữ liệu. Trước khi chọn, phải xác định **“được phép cũ bao lâu”** cho từng hành động nghiệp vụ và hậu quả nếu trả phiên bản cũ.

## 9. Khi nào ghi kết quả vào cache?

| Kết quả nguồn | Có nên ghi vào cache? | Lý do và gợi ý |
| --- | --- | --- |
| Dữ liệu hợp lệ, được truy cập lặp lại và đủ điều kiện về độ mới | **Thường có** | Snapshot nhỏ, key đúng, TTL/eviction rõ, invalidation khi cần |
| Đối tượng không tồn tại (404 có ngữ nghĩa chắc chắn) | **Có thể**, TTL ngắn | Negative caching để chống lặp lại miss; cần phân biệt đối tượng vừa được tạo |
| Người gọi không có quyền (403) | **Không cache chung theo đối tượng** | Không trộn với 404; quyền có thể thay đổi nhanh và cần cô lập |
| Timeout, kết nối DB lỗi, HTTP 5xx | **Không mặc định** | Tránh giữ lỗi tạm thời hoặc nhầm lỗi thành “không tồn tại” |
| Payload rất lớn, chỉ được yêu cầu một lần | **Cân nhắc bỏ qua** | Giá trị có thể làm tràn cache, đẩy các mục hữu ích ra |
| Dữ liệu phụ thuộc vào giao dịch đang mở/chưa commit | **Tránh ghi bản chưa commit** | Một request khác có thể đọc trạng thái chưa hợp lệ |
| Dữ liệu phải mới tuyệt đối ở bước ra quyết định | **Không dùng cache làm nguồn quyết định** | Cần đọc/ghi nguồn có thẩm quyền và bảo đảm điều kiện đồng thời |

### Negative caching minh họa

Không nên dùng `null` tùy tiện vì có thư viện phân biệt “không có key” và “value null” theo cách riêng. Có thể định nghĩa kết quả có kiểu:

```text
CacheValue =
    Found(ProductCardSnapshot)
  | NotFound(observedAt, expiresAt)
```

`NotFound` cần TTL ngắn, ví dụ vài giây **nếu** phù hợp nghiệp vụ, và phải invalidation khi đối tượng được tạo. Không cache 403 thành NotFound trong namespace công khai; chính sách này không được tạo kênh suy đoán sự tồn tại của đối tượng nhạy cảm.

## 10. Đọc cache thất bại thì làm gì?

Hệ thống sẽ gặp Redis timeout, cache cold start, decode lỗi hoặc cache đầy. Đối xử với chúng như trường hợp đường đọc bình thường cần được thiết kế:

- **Cache unavailable:** Nếu cache là tầng tăng tốc và nguồn chịu được tải, fallback sang nguồn với timeout, concurrency limit hoặc circuit breaker phù hợp. Không để hàng nghìn request đồng loạt phá tải DB.
- **Decode lỗi / value sai schema:** Ghi metric theo cache name và loại lỗi; xem như miss hoặc xóa key lỗi theo chính sách, nhưng tránh vòng lặp vô hạn trên key nóng.
- **SET lỗi sau khi đọc nguồn thành công:** Có thể trả dữ liệu đã tải nếu phù hợp hợp đồng; ghi nhận lỗi ghi và không retry không giới hạn trên đường đồng bộ.
- **Nguồn cũng lỗi:** Trả lỗi đúng bản chất hoặc dùng snapshot stale **chỉ khi** nghiệp vụ cho phép, có giới hạn stale và đánh dấu trạng thái cho caller khi cần.
- **Cache bị evict sớm:** Đây là miss hợp lệ; theo dõi eviction và bộ nhớ để phát hiện cache quá nhỏ hoặc value quá lớn.

**Không biến cache thành một điểm phụ thuộc bắt buộc ngoài ý muốn.** Kiểm thử ứng xử khi cache trống, cache mất kết nối và khi nguồn chậm mới cho thấy phương án fallback có thực sự an toàn.

## 11. TTL, eviction và invalidation trong luồng nạp

Ba cơ chế có vai trò khác nhau:

| Cơ chế | Xảy ra khi nào? | Ảnh hưởng đến lần đọc tiếp theo |
| --- | --- | --- |
| **TTL expiration** | Sau thời gian sống đã cấu hình | Cache miss hoặc tải lại theo chính sách |
| **Eviction** | Bộ nhớ/dung lượng bị giới hạn hoặc theo thuật toán loại bỏ | Key bị đẩy ra dù chưa đến TTL, lần sau có thể miss |
| **Invalidation** | Nguồn cập nhật, phiên bản thay đổi hoặc chủ động xóa | Không dùng bản cũ sau thời điểm xóa thành công trong phạm vi cache đã xóa |

**TTL thường đặt khi ghi**, nhưng quy tắc làm mới TTL khi đọc có thể khác tùy chính sách như expire-after-access so với expire-after-write. Với dữ liệu cần giới hạn tuổi snapshot, cẩn thận cơ chế gia hạn mỗi lượt hit: một key nóng có thể sống quá lâu kể từ thời điểm nguồn được đọc.

Khi nhiều cache cùng nằm trên đường đọc, ví dụ Caffeine (L1) → Redis (L2) → DB, chuỗi nạp thường là:

```text
GET L1
  ├─ hit → return
  └─ miss → GET L2
       ├─ hit → nạp lại L1 theo chính sách → return
       └─ miss → GET DB → SET L2 → SET L1 → return
```

Cần định nghĩa TTL từng tầng và cách invalidation lan tới mọi instance/L1. Nếu L1 TTL dài hơn vòng đời cho phép của bản Redis/L2, truy vấn có thể tiếp tục trả bản cũ từ L1 ngay cả khi L2 đã được cập nhật. Không mặc nhiên xem L2 là “nguồn đúng tuyệt đối” khi nó cũng là cache.

## 12. Đo hiệu quả đường đọc từ đầu đến cuối

Chỉ đếm số hit là chưa đủ. Hãy đo phần cache tiết kiệm được bao nhiêu tài nguyên **và** liệu dữ liệu có đủ mới và đúng hay không.

| Nhóm đo | Chỉ số | Phân tích |
| --- | --- | --- |
| Lưu lượng | Request/s, hit/miss theo cache name, hot key, key cardinality | Hit thấp có thể do key quá chi tiết, TTL ngắn hoặc ít truy cập lặp |
| Độ trễ | p50/p95/p99 toàn API; thời gian GET, deserialize, DB load, SET | Một hit Redis chậm có thể làm chi phí đọc cao hơn mong đợi |
| Tải nguồn | DB/API QPS, CPU, connection pool, query latency | Cache thực sự giảm tải hay chỉ chuyển tải? |
| Bộ nhớ | Value size, số key, used memory, GC/heap, eviction | Có giữ quá nhiều dữ liệu hoặc value quá lớn không? |
| Độ mới | Tuổi snapshot, trường hợp stale vượt ngưỡng, invalidation lag | TTL cấu hình có đáp ứng yêu cầu nghiệp vụ không? |
| Độ tin cậy | Lỗi GET/SET, decode failure, timeout, fallback, source overload | Khi cache lỗi, hệ thống có bảo vệ nguồn và giữ được chức năng? |
| Stampede | Số loader đồng thời cùng key, lock wait, miss burst | Có hiện tượng thundering herd sau expiration/cold start không? |

Ví dụ kế hoạch đo cho API danh mục:

1. Đo baseline **không cache** trong lưu lượng đại diện: p50/p95/p99 và DB QPS.
2. Bật cache với TTL và giới hạn dung lượng có giả thuyết rõ ràng; đo hit rate và chi phí hit/miss.
3. Thử warm cache, cold cache, TTL expiration của khóa nóng, cập nhật nguồn và mất Redis.
4. Kiểm tra cùng lúc hai request miss, tình huống ghi nguồn trong khi reader đang tải, trường hợp dữ liệu không tồn tại và lỗi nguồn.
5. Chỉ kết luận hiệu quả khi độ trễ/tải nguồn được cải thiện **mà độ mới, tính đúng đắn và dung lượng** nằm trong giới hạn đã thống nhất.

Tránh gắn toàn bộ cache key (đặc biệt ID người dùng hoặc tham số cá nhân) làm nhãn metrics: cardinality cao và nguy cơ lộ dữ liệu. Nhóm theo cache name, loại truy vấn, nguyên nhân miss hoặc phân khúc đã được phép.

## 13. Bài tập quyết định và xử lý sự cố

### Tình huống A — Cache trang thông tin khóa học

Trang mô tả khóa học đọc 20.000 lần/ngày, chỉ cập nhật vài lần/tuần. Mục tiêu là hiển thị bản cập nhật trong vòng một phút sau khi xuất bản.

**Gợi ý:** Có thể dùng cache-aside, key theo ID và ngôn ngữ, TTL hữu hạn. Xóa key hoặc cập nhật version sau khi publish thành công; kiểm tra cách invalidation đến mọi instance nếu dùng Caffeine L1. Đo tuổi dữ liệu thực tế, không chỉ tin vào TTL đã cấu hình.

### Tình huống B — Nhiều request cùng miss một sản phẩm nóng

Khi Redis key hết hạn, hàng trăm instance đồng thời GET miss và gọi DB. DB quá tải ngay lúc cache định kỳ hết hạn.

**Gợi ý:** Xác nhận stampede qua metric load trùng và DB QPS; cân nhắc single-flight có phạm vi phù hợp, jitter, refresh ahead, điều phối lease phân tán và giới hạn concurrency/fallback. Chỉ một khóa nóng cùng miss vẫn có thể stampede dù đã jitter TTL giữa các khóa.

### Tình huống C — Đã xóa cache nhưng lại có dữ liệu cũ

Một reader bắt đầu load phiên bản 7. Writer cập nhật DB thành phiên bản 8 và DEL key. Reader hoàn tất và SET lại version 7.

**Gợi ý:** Đây là stale write race. TTL chỉ giới hạn thời gian cũ; có thể dùng version/revision và điều kiện cập nhật nguyên tử hoặc cơ chế đồng bộ phù hợp. Nếu thao tác ra quyết định bắt buộc mới nhất, đọc nguồn ở thời điểm quyết định.

### Tình huống D — Cache lỗi và toàn bộ lưu lượng đổ về DB

Redis mất kết nối trong hai phút. Mọi request fallback sang DB, làm đầy connection pool và lan rộng sự cố.

**Gợi ý:** Fallback phải có budget: timeout, concurrency limit, bulkhead/circuit breaker và mức ưu tiên nghiệp vụ. Có thể giới hạn tải nguồn hoặc trả lỗi tạm thời thay vì cố phục vụ mọi request. Thử nghiệm sự cố cache trong điều kiện tải đại diện.

## 14. Checklist triển khai đường cache-aside

- [ ] Đã xác định nguồn có thẩm quyền, mức dữ liệu cũ chấp nhận và nơi phải kiểm tra quyền.
- [ ] Đã chuẩn hóa yêu cầu và tạo key phản ánh danh tính, tenant cùng tham số liên quan.
- [ ] Đã phân biệt hit hợp lệ, miss, decode lỗi và cache unavailable.
- [ ] Đã xác định cách lấy snapshot nguồn, DTO, serializer, scope và schema version.
- [ ] Đã quyết định kết quả nào được cache, loại nào không, và negative caching có cần không.
- [ ] Đã ghi value cùng TTL đúng thời điểm và có maximum size/eviction phù hợp.
- [ ] Đã có chiến lược invalidation sau cập nhật nguồn, kịch bản race và giới hạn stale.
- [ ] Đã xem xét stampede cho khóa nóng, phạm vi single-flight và lỗi của cơ chế điều phối.
- [ ] Đã kiểm tra ứng xử khi cache trống, bị evict, timeout, decode lỗi hoặc mất kết nối.
- [ ] Đã đo hit/miss, p95/p99, DB load, bộ nhớ, stale age và độ ổn định khi có sự cố.

**Ghi nhớ:** Trình tự cache-aside là **tra đúng khóa → chỉ dùng hit hợp lệ → tải nguồn trên miss → chỉ lưu kết quả phù hợp với vòng đời rõ ràng → trả dữ liệu**. Thành công không chỉ là hit rate cao mà còn là hệ thống giảm tải thật sự, không trả sai dữ liệu và phục hồi được khi cache không sẵn sàng.
