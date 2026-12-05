# Vai trò của Caffeine và phạm vi cache cục bộ

Một dịch vụ Java thường phải đọc cùng dữ liệu nhiều lần: thông tin sản phẩm, cấu hình hiển thị, metadata danh mục hoặc kết quả tính toán không thay đổi trong vài giây. Mỗi lần đọc từ PostgreSQL hay Redis đều có chi phí: network round-trip, truy vấn, serialization và xử lý tải tại nguồn. **Caffeine** là thư viện cache hiệu năng cao cho Java, cho phép giữ giá trị **trong bộ nhớ của chính tiến trình JVM**, để những lượt đọc tiếp theo có thể lấy lại ngay mà không cần mạng.

Điểm mạnh của Caffeine nằm ở **tốc độ truy cập cục bộ, khả năng giới hạn bộ nhớ và phối hợp nạp cùng key trong một instance**. Giới hạn quan trọng không kém: nếu ứng dụng có 20 JVM, chúng có **20 cache độc lập**. Caffeine không tự tạo cache phân tán, không tự phát invalidation từ instance A sang B và không biến một giá trị đã cache thành dữ liệu nhất quán với database.

Bài **“Vai trò của Caffeine và phạm vi cache cục bộ”** thuộc chương **Caffeine**, trong module **DATA_CACHING**. Mục tiêu module là giảm độ trễ và tải nguồn mà vẫn kiểm soát tính đúng đắn, độ mới và dung lượng; vì vậy ta sẽ tìm hiểu Caffeine như **một công cụ trong chiến lược cache**, bên cạnh cache key, TTL, eviction, invalidation, chống cache stampede, Redis, Spring Cache và đo hiệu quả vận hành.

## 1. Caffeine là gì và không phải là gì?

**Caffeine** là một thư viện Java cung cấp các dạng cache in-memory có khả năng chịu truy cập đồng thời, eviction và expiration, API tải dữ liệu theo key, hỗ trợ thống kê và một số cơ chế refresh.

Ví dụ, thay vì mỗi lần xử lý đều gọi:

```text
HTTP request
    -> ProductService
    -> JDBC/JPA
    -> PostgreSQL
```

ta có thể dùng:

```text
HTTP request
    -> ProductService
    -> Caffeine L1
         | hit  -> trả object tại JVM
         | miss -> nạp từ nguồn -> lưu vào Caffeine -> trả
```

Giữ một kết quả trong cache **không có nghĩa dữ liệu trở thành nguồn có thẩm quyền**. Nếu giá sản phẩm, số dư, quyền truy cập hay tồn kho thay đổi, ứng dụng vẫn phải xác định khi nào entry mất hiệu lực và điều kiện nào bắt buộc kiểm tra tại nguồn.

### Các điểm cốt lõi

| Câu hỏi | Trả lời |
| --- | --- |
| Caffeine chạy ở đâu? | Trong tiến trình Java đang dùng thư viện |
| Mỗi instance có chung cache không? | **Không**; mỗi cache instance quản lý trạng thái riêng |
| Một cache hit cần gọi Redis/DB không? | **Không**, nếu giá trị đang ở cache và đường đọc chỉ dùng Caffeine |
| Caffeine có tự lưu bền dữ liệu sau restart không? | Không; cache trong bộ nhớ sẽ bị mất khi tiến trình kết thúc |
| Caffeine có tự đồng bộ dữ liệu với database không? | Không; ứng dụng phải có chiến lược expiration/invalidation |
| Caffeine có tự broadcast invalidation sang 20 JVM không? | Không |
| Caffeine có hỗ trợ tải đồng thời cùng key không? | Có API có cơ chế phối hợp theo key **trong phạm vi cache instance** |
| Caffeine có thay Redis trong mọi tình huống không? | Không; Redis giải quyết việc **chia sẻ cache từ xa** và nhu cầu phân tán khác |
| Có thể dùng với Spring Cache không? | Có, thông qua Caffeine cache adapter/manager |
| Có phù hợp làm nơi lưu trữ dữ liệu nghiệp vụ duy nhất không? | Không; entry có thể expire, evict hoặc biến mất khi restart |

**Kết luận đầu tiên:** Caffeine là **bộ tăng tốc đọc trong một tiến trình**, không phải database thu nhỏ và cũng không phải một hệ thống nhất quán toàn cụm.

## 2. Ranh giới thực sự của một cache local

Xét một dịch vụ chạy trên ba instance độc lập:

```mermaid
flowchart LR
    LB[Load balancer] --> A[API A]
    LB --> B[API B]
    LB --> C[API C]
    A --> CA[(Caffeine A)]
    B --> CB[(Caffeine B)]
    C --> CC[(Caffeine C)]
    A --> DB[(PostgreSQL)]
    B --> DB
    C --> DB
```

Giả sử `product:p-42` đã được nạp tại instance A:

```text
Instance A:
    Caffeine: p-42 -> revision 10    (hit)

Instance B:
    Caffeine: không có p-42          (miss)

Instance C:
    Caffeine: p-42 -> revision 9     (hit, nhưng có thể cũ)
```

Một request ở A, B, C có thể nhận hành vi khác nhau dù chúng gọi cùng endpoint. Đây là điều **bình thường về mặt cache local**, nhưng chỉ chấp nhận được nếu hợp đồng nghiệp vụ cho phép mức độ khác nhau đó.

### Phạm vi của các thao tác

- `cache.put(key, value)` trên A chỉ thay cache A.
- `cache.invalidate(key)` trên A không xóa cache B hoặc C.
- `cache.invalidateAll()` trên A không xóa toàn bộ cache của ứng dụng triển khai nhiều JVM.
- `cache.stats()` trên A chỉ phản ánh các thao tác mà **instance/cache đó quan sát được**.
- TTL/eviction của A được quản lý bởi policy và clock/ticker của A, không có một đồng hồ Caffeine tập trung cho toàn cụm.
- Deploy/restart A sẽ làm A cold; B và C có thể còn warm.

Một JVM cũng có thể tạo **nhiều Caffeine cache instance hoặc cache region**. Chúng không tự chia sẻ entry chỉ vì dùng cùng thư viện. Ngay trong một JVM, hai cache khác nhau với cùng key vẫn là hai vùng trạng thái độc lập.

## 3. Caffeine nằm ở đâu trong chiến lược DATA_CACHING?

Caffeine thường được gọi là **L1 (level-one cache)** khi kết hợp với Redis:

```mermaid
flowchart TD
    Q[API request] --> L1{Caffeine L1 - local JVM}
    L1 -->|Hit| R[Trả kết quả]
    L1 -->|Miss| L2{Redis L2 - shared}
    L2 -->|Hit| P[Cân nhắc lưu bản vào L1]
    P --> R
    L2 -->|Miss| DB[(Nguồn dữ liệu có thẩm quyền)]
    DB --> V[Kiểm tra phiên bản, TTL và admission]
    V --> L2
    V --> L1
    V --> R
```

Đường đọc này là **một thiết kế ứng dụng**, không phải mặc định Caffeine tự biết Redis. Có thể dùng Caffeine **một mình** nếu:

- Dữ liệu nhỏ và được đọc lặp trong chính instance.
- Mức stale do TTL/invalidation cục bộ được chấp nhận.
- Từng instance có thể nạp lại dữ liệu từ nguồn với chi phí hợp lý.
- Không cần một vùng cache chung sống qua nhiều lần deploy.

Có thể dùng **chỉ Redis** nếu:

- Việc chia sẻ value giữa các instance quan trọng hơn lợi ích hit tại JVM.
- Dữ liệu thay đổi thường xuyên, yêu cầu coherence L1 quá phức tạp.
- Heap của ứng dụng hạn chế hoặc value lớn.
- Có nhu cầu quản lý cache tập trung, không muốn nhân nhiều bản sao.

Và có thể dùng **Caffeine + Redis** khi cả hai lợi ích đều đáng kể, với điều kiện đã thiết kế đủ **lookup, admission, TTL, invalidation, version và failure policy**.

## 4. Cache hit tại JVM tiết kiệm những khoản chi phí nào?

Với một cache hit tại Caffeine, ứng dụng thường tránh được:

1. Một lần truy vấn database hoặc gọi dịch vụ nguồn.
2. Một round-trip Redis hoặc HTTP nếu cache local được đặt trước các dịch vụ đó.
3. Serialization/deserialization của kết quả remote trong các trường hợp value Java đã nằm trong heap.
4. Một phần contention của connection pool, network và CPU backend.
5. Một số spike latency khi backend tạm chậm.

Nhưng cache local **không miễn phí**:

- Chiếm heap và tạo áp lực garbage collection.
- Mất thời gian hash/compare key, đọc cấu trúc concurrent.
- Có chi phí tính toán hoặc đồng bộ khi nạp, expire, refresh, invalidate.
- Cần quan sát/điều chỉnh policy và xử lý stale.
- Có thể làm mỗi instance giữ bản sao khác nhau.

### Ví dụ định lượng về độ trễ

Giả sử một endpoint có các đường xử lý giả định:

| Đường dữ liệu | Độ trễ trọn nhánh (minh họa) |
| --- | ---: |
| Caffeine hit | 0,2 ms |
| Caffeine miss, Redis hit | 2 ms |
| Miss cả Caffeine và Redis, truy vấn DB | 40 ms |

Nếu có 10.000 request với 85% hit L1; trong 15% request miss L1 có 90% hit L2:

\[
H_{\text{end-to-end}}
=0{,}85+(1-0{,}85)\times0{,}90
=0{,}985
\]

Tương ứng:

```text
8.500 request -> Caffeine hit
1.350 request -> Redis hit sau L1 miss
  150 request -> phải đi tiếp tới nguồn
```

Độ trễ trung bình ước lượng:

\[
E[L]\approx0{,}85(0{,}2)+0{,}135(2)+0{,}015(40)
=1{,}04\text{ ms}
\]

Đây là **phép tính theo giả định**, không phải benchmark. Hit rate Redis ở đây là **có điều kiện trên số request tới Redis**, không được cộng trực tiếp 85% với 90%. Và **không thể tính p95/p99** theo công thức trung bình này: khi DB quá tải, một tỷ lệ miss nhỏ cũng có thể làm p99 tăng rất mạnh.

## 5. Caffeine phù hợp với loại dữ liệu nào?

| Loại dữ liệu | Độ phù hợp | Lý do và điều kiện |
| --- | --- | --- |
| Product card nhỏ, đọc hàng trăm lần/s trên một JVM | **Cao** | Tránh nhiều Redis/DB GET với ít heap |
| Metadata của cấu hình gần bất biến | **Cao**, nếu có cơ chế đổi phiên bản | Cần xử lý cập nhật cấu hình đúng hạn |
| Danh mục mã/tên ít đổi | **Khá cao** | Value nhỏ, tần suất đọc lại tốt |
| Kết quả tính toán tốn CPU, pure theo key | **Cao**, nếu kết quả đúng scope | Tránh tính lại, phải có ngưỡng memory |
| Product detail lớn, mỗi node ít đọc lại | **Có chọn lọc** | L1 dễ tốn heap; Redis hoặc projection có thể tốt hơn |
| Báo cáo 20 MiB, hiếm truy cập | **Thường thấp** | Nên cân nhắc snapshot/object storage/pagination |
| Giá tham khảo hiển thị | **Có điều kiện** | Cần TTL và invalidation trong freshness SLO |
| Giá cuối lúc thanh toán | **Không làm nguồn quyết định cuối** | Xác minh giá/quote có thẩm quyền |
| Tồn kho để trừ hàng | **Không làm nguồn quyết định cuối** | Cần thao tác DB có điều kiện/transaction |
| Quyền truy cập cần thu hồi tức thì | **Rất thận trọng** | Cache không được bỏ qua chính sách authorization |
| Kết quả âm `NOT_FOUND` | **Có điều kiện** | TTL ngắn, đúng tenant, không biến lỗi thành vắng mặt |

**Đừng chọn Caffeine chỉ vì dữ liệu nhỏ.** Một key 1 KiB được đọc đúng một lần trong ngày không có lợi ích reuse. Cần cân nhắc **số lần đọc lại tại từng instance**, không chỉ lượt đọc toàn cụm.

## 6. Bắt đầu với API `Cache<K,V>` của Caffeine

Trong Java, `Cache<K,V>` phù hợp khi ứng dụng muốn chủ động chọn lúc nạp/ghi và không cần một loader cố định cho toàn cache.

Ví dụ thực hành:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.UUID;

record ProductKey(UUID tenantId, UUID productId) {}

record ProductCard(UUID productId, String name, long priceMinor) {}

class ProductCardCache {
    private final ProductRepository repository;

    private final Cache<ProductKey, ProductCard> cache =
        Caffeine.newBuilder()
            .maximumSize(20_000)
            .expireAfterWrite(Duration.ofSeconds(20))
            .recordStats()
            .build();

    ProductCardCache(ProductRepository repository) {
        this.repository = repository;
    }

    ProductCard find(UUID tenantId, UUID productId) {
        ProductKey key = new ProductKey(tenantId, productId);

        return cache.get(key, k ->
            repository.findCard(k.tenantId(), k.productId())
                .orElseThrow(ProductNotFoundException::new));
    }

    void invalidate(UUID tenantId, UUID productId) {
        cache.invalidate(new ProductKey(tenantId, productId));
    }
}
```

Đoạn ví dụ giả định đã định nghĩa `ProductRepository`, `ProductNotFoundException` và authorization ở tầng gọi. Nó minh họa:

- Key dùng kiểu bất biến `record ProductKey`, có cả **tenantId** và **productId**.
- `maximumSize(20_000)` ràng buộc số entry gần mức cấu hình, tránh phát triển vô hạn.
- `expireAfterWrite(20s)` đặt giới hạn tuổi từ lần ghi/cập nhật của Caffeine.
- `cache.get(key, mappingFunction)` trả cached value hoặc tính khi không có entry hợp lệ.
- `invalidate(key)` loại bỏ entry **ở instance này**.

### Các thao tác cơ bản

| API | Vai trò | Chú ý |
| --- | --- | --- |
| `getIfPresent(key)` | Tra cứu không chủ động gọi loader | Trả `null` khi không có entry; không nhầm với business `NOT_FOUND` |
| `get(key, mappingFunction)` | Lấy hoặc tính giá trị theo key khi miss | Phối hợp phép load cùng key trong cache instance |
| `put(key, value)` | Đưa giá trị vào cache | Không tự so version nghiệp vụ |
| `invalidate(key)` | Loại bỏ một entry | Chỉ ở cache instance đang gọi |
| `invalidateAll()` | Loại bỏ toàn bộ entry của cache này | Cần cân nhắc cold miss storm |
| `asMap()` | Góc nhìn `ConcurrentMap` để thao tác nguyên tử theo key | Không mở rộng atomicity sang Redis hoặc instance khác |
| `estimatedSize()` | Ước lượng số entry | Không phải số byte thật hay snapshot hoàn toàn chính xác |
| `stats()` | Đọc thống kê nếu đã bật `recordStats()` | Thống kê chỉ cho cache instance này |

### Tại sao ưu tiên `cache.get(key, mappingFunction)`?

Đoạn code thủ công:

```java
ProductCard value = cache.getIfPresent(key);
if (value == null) {
    value = repository.load(key);
    cache.put(key, value);
}
```

có thể khiến **hai luồng cùng thấy miss và cùng gọi DB**. Với Caffeine, dùng `get(key, loader)` cho phép **điều phối phép tính cùng key** trong một cache instance, giảm duplicate load. Tuy nhiên:

- Nếu loader quá chậm, các request cùng key có thể phải chờ, nên cần timeout/giới hạn ở nguồn.
- Nếu loader ném exception, lời gọi không tự biến lỗi thành cache hit; caller phải xử lý retry/fallback.
- Nếu loader trả `null`, Caffeine không lưu một null value như một entry dương bình thường.
- Chỉ các lời gọi cùng đi qua **cùng cache instance** mới hưởng lợi coalescing đó.
- Nếu có 20 JVM, có thể vẫn tồn tại 20 loader đồng thời cho cùng key khi tất cả cùng miss.

## 7. `LoadingCache`: một loader thống nhất cho vùng cache

Nếu mọi entry trong một region được nạp theo cùng một cách, `LoadingCache<K,V>` cho phép định nghĩa loader tại lúc tạo cache:

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;
import java.time.Duration;

LoadingCache<ProductKey, ProductCard> productCache =
    Caffeine.newBuilder()
        .maximumSize(20_000)
        .expireAfterWrite(Duration.ofSeconds(20))
        .recordStats()
        .build(key -> repository.loadCard(key.tenantId(), key.productId()));

ProductCard card = productCache.get(new ProductKey(tenantId, productId));
```

`LoadingCache` phù hợp khi:

- Key đủ thông tin để loader lấy đúng dữ liệu.
- Loader là chức năng tập trung, dễ test và có chính sách lỗi rõ.
- Có lợi khi nạp tự động lúc miss hoặc refresh theo API tương ứng.

Không nên đưa một **actor có quyền nhạy cảm** vào loader dưới dạng biến toàn cục hoặc `ThreadLocal` rồi bỏ qua authorization ở cache hit. Một `get` hit có thể trả object mà không chạy loader, vì vậy quyền phải được kiểm tra **trước đường lookup** và key phải phản ánh những chiều ảnh hưởng giá trị.

### Khi nào dùng `AsyncLoadingCache`?

Với một số ứng dụng nhiều I/O, có thể cân nhắc cache tải bất đồng bộ:

```java
import com.github.benmanes.caffeine.cache.AsyncLoadingCache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.util.concurrent.CompletableFuture;

AsyncLoadingCache<ProductKey, ProductCard> asyncCache =
    Caffeine.newBuilder()
        .maximumSize(20_000)
        .buildAsync((key, executor) ->
            CompletableFuture.supplyAsync(
                () -> repository.loadCard(key.tenantId(), key.productId()),
                executor));

CompletableFuture<ProductCard> cardFuture = asyncCache.get(
    new ProductKey(tenantId, productId));
```

Đây là ví dụ dùng executor được Caffeine truyền tới loader. **Không giả định bất đồng bộ tự làm DB nhanh hơn**. Nếu loader bên trong vẫn là JDBC blocking, nó **chiếm thread** của executor. Cần xác định:

- Executor có đủ công suất, hàng đợi có giới hạn và chính sách từ chối.
- Có timeout tổng của request.
- Khi caller hủy đợi, tác vụ nền có tiếp tục không và chi phí là gì.
- Khi nhiều instance cùng miss, nguồn vẫn cần được bảo vệ.
- Không lạm dụng common executor cho tác vụ blocking lớn khi ứng dụng còn nhiều tác vụ khác.

Async cache là lựa chọn **mô hình thực thi**, không phải cơ chế phân tán hay đảm bảo dữ liệu mới hơn.

## 8. Caffeine không phải kho lưu trữ bền vững

Giữ object trong heap có hệ quả:

```text
Process start -> cache cold
Request đầu tiên -> load và warm
Request sau -> hit nếu entry còn hợp lệ
Process restart/kill -> cache biến mất
Process start mới -> lại cold
```

Điều này thường phù hợp, vì cache đúng nghĩa là **có thể tái tạo từ nguồn**. Nhưng khi deploy hàng loạt, tất cả JVM mới đều cold, có thể gây đột biến tải DB/Redis.

### Đường xử lý vận hành

- Rolling deploy theo đợt thay vì khởi động lại tất cả instance cùng lúc khi nguồn chịu tải hạn chế.
- Prewarm **một tập key thật sự nóng**, không quét toàn bộ database lên heap.
- Giới hạn concurrent source loads và có backoff khi quá tải.
- Theo dõi **cache warmup duration**, L1 hit rate sau deploy, Redis/DB QPS.
- Không dựa vào Caffeine để lưu **session quan trọng, số dư, quota nghiệp vụ hoặc trạng thái thanh toán** duy nhất.

**Không nên thêm cơ chế persistence thủ công cho cache chỉ để giả lập database** nếu bài toán thực sự cần lưu bền; dùng nguồn dữ liệu phù hợp và xác định lại vai trò của cache.

## 9. TTL và expiration trong Caffeine

Hai policy dễ nhầm:

| Policy | Hành vi khái quát | Rủi ro cần cân nhắc |
| --- | --- | --- |
| `expireAfterWrite(T)` | Entry hết hạn sau một khoảng kể từ lần ghi/cập nhật phù hợp | Có thể phục vụ bản cũ tối đa T kể từ lần ghi, trừ invalidation |
| `expireAfterAccess(T)` | Entry hết hạn nếu không được truy cập trong khoảng T | Key rất nóng có thể tồn tại lâu mà không được xác minh lại nguồn |
| `expireAfter(Expiry)` | Policy expiration biến đổi theo entry/đọc/cập nhật, nếu cần | Phức tạp hơn; phải kiểm tra semantics và đo |
| `refreshAfterWrite(T)` | Sau ngưỡng T, entry **đủ điều kiện** được refresh qua loader thích hợp | Không đồng nghĩa expiration hay bảo đảm refresh kịp hạn |

### So sánh bằng timeline

Với `expireAfterWrite(30s)`:

```text
T=0  put product rev=10
T=5  get -> hit
T=20 get -> hit
T=30 entry hết hạn theo policy, get sau đó phải tải lại
```

Với `expireAfterAccess(30s)`:

```text
T=0  put product rev=10
T=20 get -> hit, khoảng không hoạt động bắt đầu lại
T=40 get -> hit, tiếp tục kéo dài tuổi ở cache
T=60 get -> có thể vẫn hit rev=10
```

**Nếu sản phẩm thay đổi ở nguồn mà không có invalidation**, một key nóng dùng `expireAfterAccess` có thể stale rất lâu. Không dùng nó làm cơ chế hard freshness độc lập cho dữ liệu cần được cập nhật đúng hạn.

### Expiration khác eviction

- **Expiration** dựa trên điều kiện thời gian của entry.
- **Eviction** có thể loại entry trước TTL khi cache gần giới hạn dung lượng.
- **Invalidation** do ứng dụng chủ động loại entry vì dữ liệu nguồn đổi hoặc một quy tắc khác.
- **Refresh** chủ động tải dữ liệu mới, có thể thay value còn hạn.

**TTL không có nghĩa key chắc chắn cư trú tới hết hạn.** Nó vẫn có thể bị evict; và cache local có thể bị mất hoàn toàn khi JVM restart.

## 10. Refresh sớm không phải hạn cuối của dữ liệu

Caffeine hỗ trợ `refreshAfterWrite` cho loading cache phù hợp, giúp thử tải bản mới **trước khi buộc coi entry là hết hạn**. Ví dụ:

```java
LoadingCache<ProductKey, ProductCard> cache =
    Caffeine.newBuilder()
        .maximumSize(10_000)
        .refreshAfterWrite(Duration.ofSeconds(20))
        .expireAfterWrite(Duration.ofSeconds(30))
        .build(key -> repository.loadCard(key.tenantId(), key.productId()));
```

Ý nghĩa cần phân biệt:

1. Sau ngưỡng 20 giây, một lượt truy cập có thể **kích hoạt refresh**.
2. `refreshAfterWrite` **không phải timer tự chạy đúng giây thứ 20**; cơ chế refresh thông thường được kích hoạt bởi access.
3. Trong lúc refresh, Caffeine có thể trả entry hiện có theo semantics của loading cache nếu nó vẫn được phép dùng.
4. Từ mốc expiration, entry cũ không còn được phục vụ như một cache hit hợp lệ theo policy.
5. Nếu refresh thất bại, chính sách phục vụ entry cần được hiểu đúng; **đừng mặc định refresh luôn hoàn tất**.
6. Refresh thành công có thể cập nhật entry và các mốc thời gian liên quan, nhưng **chỉ có ý nghĩa làm mới nguồn** nếu loader thật sự đọc/xác minh dữ liệu đủ mới.

### Hard deadline phải đi theo phiên bản nguồn khi dùng nhiều tầng

Nếu Caffeine L1 nạp từ Redis L2 một bản đã được nguồn xác nhận 55 giây trước, rồi đặt TTL L1=20 giây, L1 có thể giữ bản đó **quá 60 giây tính từ lần xác nhận nguồn**.

Giải pháp là mang theo metadata:

```json
{
  "sourceRevision": 17,
  "validatedAt": "2026-12-05T03:00:00Z",
  "hardExpiresAt": "2026-12-05T03:01:00Z",
  "payload": {
    "productId": "p-42",
    "name": "Balo"
  }
}
```

L1 phải kiểm tra `hardExpiresAt` theo hợp đồng hoặc giới hạn TTL còn lại tới deadline, không reset hard deadline chỉ vì copy từ L2. Và **tuổi cache nhỏ không bảo đảm phiên bản nguồn hiện hành** nếu reader nạp từ replica chậm hoặc nguồn đổi ngay sau lần xác minh.

## 11. Bộ nhớ Caffeine: số entry khác với byte thực

Caffeine được đặt trong heap của ứng dụng, vì vậy ngân sách phải cân nhắc cả **object footprint**, cache metadata, transient allocation và GC.

### `maximumSize`

```java
Cache<String, ProductCard> cache = Caffeine.newBuilder()
    .maximumSize(50_000)
    .build();
```

Cấu hình giới hạn dung lượng theo **số entry** ở mức policy. Nó không biết 50.000 entry là 200 byte hay 100 KiB mỗi value. Nếu size biến động mạnh, chỉ dùng `maximumSize` có thể dẫn tới memory pressure.

### `maximumWeight` và `weigher`

```java
record WeightedProduct(ProductCard value, long estimatedHeapBytes) {}

Cache<ProductKey, WeightedProduct> cache = Caffeine.newBuilder()
    .maximumWeight(64L * 1024 * 1024)
    .weigher((ProductKey key, WeightedProduct entry) -> {
        long estimate = entry.estimatedHeapBytes() + 128;
        return (int) Math.max(1L, Math.min(estimate, Integer.MAX_VALUE));
    })
    .expireAfterWrite(Duration.ofSeconds(20))
    .recordStats()
    .build();
```

**Đây là cách áp ngân sách bằng trọng số do ứng dụng ước lượng**, không phải cơ chế tự đo heap chính xác. Mức thêm 128 byte cho key/overhead ở ví dụ chỉ là số giả định, phải hiệu chỉnh bằng profiler/heap dump.

Một số lưu ý:

- `maximumWeight` kiểm soát tổng trọng số được báo bởi `weigher`, **không bảo đảm RSS/heap tăng đúng bằng giới hạn đó**.
- Key, cache node, object graph, GC và các bản sao tạm có thể chiếm thêm memory.
- `weigher` thường được tính khi entry được tạo/cập nhật, không tự phản ánh mọi thay đổi của **object mutable** sau đó.
- Một value rất lớn có thể được deserialize/tạo ra **trước khi** admission/eviction xử lý, nên cần **trần size từng entry** và kiểm tra nguồn.
- Khi tăng số instance, tổng bộ nhớ Caffeine của cả cụm có thể tăng theo số bản sao.

### Nên giữ value bất biến

Nếu cache chứa một `List<Product>` mutable, code bên ngoài có thể sửa list mà không qua `put`. Lúc đó:

- Hai request có thể thấy giá trị thay đổi bất ngờ ngay trong cùng JVM.
- Trọng số trước đó không còn phản ánh kích thước thật.
- Business logic có thể bị ảnh hưởng bởi trạng thái object dùng chung.

Ưu tiên **immutable record/DTO, defensive copy** nếu cần và không trả thẳng object mutable có thể bị caller sửa.

## 12. Ước lượng memory khi có nhiều instance

Giả sử:

```text
16 API JVM
Mỗi JVM giữ 25.000 product cards
Ước lượng tổng heap mỗi entry (value + key + overhead): 2 KiB
```

Thì:

\[
B_{\text{L1 per JVM}}
\approx25.000\times2\text{ KiB}
=50.000\text{ KiB}
\approx48{,}8\text{ MiB}
\]

\[
B_{\text{L1 cluster}}
\approx16\times48{,}8
\approx781{,}3\text{ MiB}
\]

Đây là **ước lượng resident memory**, không phải tổng heap tiêu thụ tại peak. Với GC, object tạm, request buffers và các cấu trúc của service, phải để headroom riêng cho **toàn bộ ứng dụng**.

### Khi autoscale từ 16 lên 32 JVM

Nếu mỗi instance vẫn giữ 25.000 entry, ngân sách bản sao danh nghĩa tăng từ khoảng 781 MiB lên khoảng 1,56 GiB. Nhưng thực tế khi traffic cố định và dàn sang nhiều JVM hơn:

- Một key có thể ít được đọc lại trên từng instance.
- Hit rate L1 có thể giảm.
- Số lần cold load/refresh có thể tăng.
- Tổng RAM dùng cho các bản sao không cần thiết có thể tăng.

Vì vậy, đo **local reuse theo JVM** trước khi chọn số entry/trọng số, không lấy độ nóng tổng toàn cụm để suy ra mỗi JVM cũng cần cùng working set.

## 13. Caffeine và Redis khác nhau ở phạm vi chia sẻ

| Tiêu chí | Caffeine local | Redis shared |
| --- | --- | --- |
| Cache hit | Đọc object trong JVM | Network GET tới Redis |
| Độ trễ | Thường thấp, không có network | Có network/server/deserialize |
| Bộ nhớ | Heap của từng JVM | Redis RAM, có thêm replication/allocator overhead |
| Mỗi instance giữ cùng value? | Có thể **một bản riêng cho mỗi JVM** | Một logical key dùng chung tại cluster |
| Restart API | Cache local mất | Redis có thể vẫn còn dữ liệu hợp lệ |
| Eviction | Trong JVM theo policy Caffeine | Redis `maxmemory`/eviction policy/TTL |
| Xóa một key | Chỉ instance đang gọi | Xóa logical key trên Redis theo topology |
| Cập nhật các bản sao Caffeine khác | Không tự thực hiện | Không thay thế fan-out L1 |
| Cache stampede | Single-flight có thể giảm load **trong một JVM** | Miss chung vẫn có thể tạo nhiều loader |
| Hot key | Các JVM chia tải local hit | Một slot/shard có thể trở thành hot spot |
| Tính nhất quán với DB | Ứng dụng phải thiết kế | Ứng dụng vẫn phải thiết kế |

Điểm quan trọng: **Redis dùng chung không đồng nghĩa luôn trả phiên bản hiện hành của PostgreSQL**. Trong thời gian commit → invalidation, Redis vẫn có thể trả bản cũ. Với Caffeine, còn thêm khả năng các node bỏ lỡ invalidation hoặc có TTL riêng.

**Caffeine không nhất thiết cần Redis** trong mọi dịch vụ. Dùng ít tầng nhất vẫn đáp ứng SLO sẽ đơn giản hóa vận hành và consistency.

## 14. Tích hợp Caffeine với Spring Cache

Spring Cache cung cấp abstraction `@Cacheable`, `@CachePut`, `@CacheEvict`; Caffeine có adapter tích hợp qua `CaffeineCacheManager`.

Ví dụ cấu hình:

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import org.springframework.cache.CacheManager;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class LocalCacheConfiguration {

    @Bean("productLocalCacheManager")
    CacheManager productLocalCacheManager() {
        CaffeineCacheManager manager =
            new CaffeineCacheManager("productSummaryL1");

        manager.setCaffeine(Caffeine.newBuilder()
            .maximumSize(20_000)
            .expireAfterWrite(Duration.ofSeconds(15))
            .recordStats());

        return manager;
    }
}
```

Cấu hình này tạo một **cache region trong JVM đang chạy application context**. Nếu cùng ứng dụng chạy trên 10 instance, mỗi instance có region `productSummaryL1` riêng.

Một service đọc:

```java
@Service
class CachedProductReader {
    private final ProductRepository repository;

    @Cacheable(
        cacheManager = "productLocalCacheManager",
        cacheNames = "productSummaryL1",
        key = "#p0.toString() + ':' + #p1.toString()",
        unless = "#result == null"
    )
    public ProductCard find(UUID tenantId, UUID productId) {
        return repository.findCard(tenantId, productId).orElse(null);
    }
}
```

Các đoạn Java trên là **mẫu minh họa**, cần imports, constructor/injection, repository và cấu hình `@EnableCaching` hoặc auto-configuration phù hợp theo dự án. Việc trả `null` khi không tìm thấy ở ví dụ **không thiết lập negative caching**; muốn cache kết quả âm phải định nghĩa sentinel/TTL/phân quyền riêng.

### Các bẫy của Spring proxy

1. `@Cacheable` chỉ có hiệu lực khi lời gọi đi qua **cache interceptor/proxy** theo cơ chế Spring. **Self-invocation** từ một method trong cùng bean có thể bỏ qua interceptor.
2. Khi hit, thân method `find(...)` **không chạy**. Nếu authorization nằm trong thân method, cache hit có thể bỏ qua kiểm tra quyền.
3. `@Cacheable(sync = true)` có thể yêu cầu đồng bộ loader cho cùng key **theo khả năng provider**, không mặc định tạo distributed lock giữa các JVM.
4. `@CachePut` dùng để ghi kết quả theo cache operation, **không tự so sourceRevision** hay chặn stale overwrite.
5. `@CacheEvict` trong cùng service chỉ tác động cache tương ứng của **instance đang thực thi**.
6. `@Transactional` không tự làm cache local chia sẻ snapshot hoặc commit transaction với DB.
7. Cấu hình nhiều `CacheManager` không mặc định tạo luồng **L1 Caffeine → L2 Redis → DB** với promotion/invalidation đầy đủ.

## 15. Kiểm tra quyền phải nằm trước cả cache hit

Một thiết kế an toàn phân tách:

- **Facade nghiệp vụ:** xác thực và kiểm tra actor có quyền đọc.
- **Cached reader:** chỉ dùng để lấy value đã xác định phạm vi.
- **Repository:** luôn lọc tenant và bảo vệ nguồn.

```java
@Service
class ProductQueryFacade {
    private final ProductAuthorization authorization;
    private final CachedProductReader reader;

    ProductCard read(UserPrincipal actor, UUID tenantId, UUID productId) {
        authorization.assertCanRead(actor, tenantId, productId);
        return reader.find(tenantId, productId);
    }
}
```

Ở ví dụ này, `authorization.assertCanRead(...)` thực hiện **trước** lời gọi tới cache reader, kể cả khi result là cache hit. Nếu giá trị phụ thuộc trực tiếp vào role/actor, chỉ `tenantId` và `productId` trong key có thể chưa đủ; phải xác định thêm chiều ảnh hưởng kết quả hoặc không chia sẻ value theo cách đó.

**Một cache hit nhanh nhưng trả dữ liệu sai tenant là lỗi bảo mật.** Không đổi lấy hit rate cao bằng việc dùng key thiếu scope hoặc bỏ authorization.

## 16. Invalidation sau khi nguồn thay đổi

Một luồng cache-aside thường dùng:

```text
GET:
    cache hit -> trả
    cache miss -> đọc DB -> cache put -> trả

UPDATE:
    thay đổi DB trong transaction
    COMMIT
    invalidate các cache key bị ảnh hưởng
```

Nếu invalidate trước khi DB commit, một reader có thể cache miss, đọc bản **chưa cập nhật** ở DB rồi ghi bản cũ lại; sau đó transaction mới commit. Vì vậy, thường cần **invalidation sau commit**, có xét race.

### Ví dụ dùng event sau commit

```java
public record ProductChanged(UUID tenantId, UUID productId,
                             long revision) {}

@Component
class LocalProductInvalidator {
    private final CacheManager productLocalCacheManager;

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void handle(ProductChanged event) {
        var cache = productLocalCacheManager.getCache("productSummaryL1");
        if (cache != null) {
            String key = event.tenantId() + ":" + event.productId();
            cache.evict(key);
        }
    }
}
```

Đây là **ví dụ một cache instance tại JVM đang chạy listener**, không phải broadcast tới các node khác. Key tính trong listener phải **khớp chính xác** key của `@Cacheable` (trong sản phẩm thật, nên dùng một bộ tạo key/namespace tập trung). Event phải thực sự được phát trong transaction phù hợp và có đăng ký listener đúng cách.

**Event nội bộ sau commit không phải thông điệp bền vững.** Nếu tiến trình crash sau DB commit nhưng trước khi listener thực thi, invalidation có thể bị mất. Khi cần tin cậy, cân nhắc transactional outbox hoặc event pipeline có retry/idempotency.

### Bài toán nhiều instance

```mermaid
sequenceDiagram
    participant W as Writer JVM A
    participant DB as PostgreSQL
    participant A as Caffeine A
    participant B as Caffeine B
    participant C as Caffeine C
    W->>DB: UPDATE rev10->11; COMMIT
    W->>A: invalidate local key
    Note over B,C: Không tự nhận invalidation
    B->>B: GET rev10 nếu local vẫn có
    C->>C: GET rev10 nếu local vẫn có
```

Muốn phản ánh thay đổi trên B và C, có thể:

- Đặt **TTL L1 ngắn**, chấp nhận khoảng stale có giới hạn.
- Phát **fan-out invalidation** đến từng instance đang giữ cache.
- Kiểm tra **generation/revision** trước khi chấp nhận local hit nếu yêu cầu.
- Chuyển một số loại dữ liệu sang **Redis shared** hoặc đọc trực tiếp nguồn.
- Dùng **hard deadline**, reconciliation khi instance bỏ lỡ event.

Nếu dùng Kafka và mọi instance cùng ở **một consumer group**, mỗi record trong partition thường chỉ được giao cho một member, **không tự broadcast đến mọi JVM**. Redis Pub/Sub có thể phát realtime nhưng subscriber offline có thể bỏ lỡ. Một cơ chế fan-out phải có **semantics giao nhận và phục hồi** đáp ứng freshness SLO.

## 17. Cache local không thuộc snapshot giao dịch database

Một method `@Transactional` có thể đọc từ Caffeine, nhưng Caffeine không tự tham gia isolation của PostgreSQL.

Ví dụ:

```text
T0 Caffeine product price rev10 = 250000
T1 BEGIN transaction
T2 UPDATE DB price=240000, rev11 (chưa COMMIT)
T3 Trong transaction gọi @Cacheable đọc sản phẩm
T4 Caffeine hit rev10 -> trả price 250000
T5 Logic tính tiền dựa trên bản cũ
```

**Read-your-writes ở database không tự lan sang cache.** Nếu logic cần dữ liệu vừa thay đổi hoặc quyết định invariant giao dịch, dùng entity đang quản lý/repository và cơ chế version/lock phù hợp tại nguồn.

Ngược lại, **đừng ghi dữ liệu chưa commit vào shared cache** rồi cho request khác đọc: nếu transaction rollback, cache có thể giữ bản chưa từng được commit. Với Caffeine riêng JVM, cùng tiến trình cũng có thể phục vụ cho request/transaction khác, nên nguy cơ vẫn tồn tại.

**Gợi ý thiết kế:** cache thích hợp cho dữ liệu hiển thị/tham khảo; việc chốt giá, cập nhật số dư, trừ tồn kho phải có điều kiện và nguồn có thẩm quyền.

## 18. Cạnh tranh và vấn đề stale overwrite

Caffeine có cơ chế phối hợp atomic theo key **trong một instance**, nhưng điều đó không tự bảo vệ thứ tự revision nghiệp vụ nếu nhiều loader hoặc event đến muộn.

```mermaid
sequenceDiagram
    participant R1 as Reader chậm
    participant DB as Database
    participant W as Writer
    participant C as Caffeine
    R1->>DB: Đọc rev10
    DB-->>R1: rev10
    W->>DB: COMMIT rev11
    W->>C: invalidate key
    R1->>C: put rev10 sau invalidation
    Note over C: Bản cũ có thể hồi sinh
```

Vì sao xảy ra? Sau `invalidate`, key có thể trống. Một tác vụ đã đọc bản cũ trước đó vẫn có thể `put`, khiến những request sau hit phiên bản cũ tới khi hết TTL.

### Chặn put có revision thấp khi entry hiện tồn tại

Một mẫu dùng `asMap().compute`:

```java
record VersionedProduct(long revision, ProductCard value) {}

void putIfNewer(Cache<ProductKey, VersionedProduct> cache,
                ProductKey key, VersionedProduct candidate) {

    cache.asMap().compute(key, (ignored, current) -> {
        if (current != null && candidate.revision() <= current.revision()) {
            return current;
        }
        return candidate;
    });
}
```

Phép tính theo key này ngăn candidate revision thấp ghi đè **entry mới hơn đang hiện hữu tại cache instance đó**.

Nhưng lưu ý:

1. Nếu key đã bị xóa/expire/evict thì `current == null`; cache có thể không biết trước đó đã thấy revision 11.
2. Caffeine trên A không biết revision đang giữ trên B.
3. Một commit mới tại DB chưa được chuyển qua event thì local cache không tự biết có revision mới.
4. Một bản đọc từ replica lag có thể cũ dù vừa được nạp.
5. Nếu cùng revision mà payload khác nhau, hợp đồng version/aggregate chưa đầy đủ.

Nếu yêu cầu không bao giờ ghi lùi **sau invalidation** trong cửa sổ nhất định, cần **version floor, tombstone hoặc generation** có retention và nơi lưu phù hợp, cùng logic so–ghi nguyên tử. Cơ chế ở một JVM không giải quyết điều kiện phân tán toàn hệ thống.

## 19. Single-flight cục bộ khác với distributed coordination

Một ưu điểm của Caffeine là gộp nạp theo key trong cùng cache instance:

```text
JVM A:
  Request 1 miss k -> loader
  Request 2 miss k -> join load
  Request 3 miss k -> join load

JVM B:
  Request 4 miss k -> loader khác (không chia sẻ JVM A)
```

Với 20 JVM, local single-flight có thể giảm hàng trăm request/instance xuống **một load/instance**, nhưng tổng thể vẫn có thể là **20 lượt DB load cho cùng key**.

Một số phương án bổ sung:

| Nút thắt | Biện pháp đáng cân nhắc |
| --- | --- |
| Nhiều luồng trong **một JVM** cùng miss | `cache.get(key, loader)`, bounded loader |
| Nhiều JVM cùng miss một key | Redis L2 dùng chung, distributed single-flight khi cần |
| Một Redis hot key có **rất nhiều hit** | Caffeine L1, giảm payload, CDN khi phù hợp |
| Nhiều key expire đồng thời | TTL jitter và refresh scheduling có giới hạn |
| DB bị quá tải khi Redis unavailable | Bulkhead, semaphore, queue hữu hạn, timeout, rate limit |
| Loader cũ về sau loader mới | Source revision + CAS/fencing, xử lý stale fill |

**Distributed lock không tự biến Caffeine thành distributed cache.** Nó chỉ là công cụ điều phối một đoạn xử lý; còn phải giải quyết TTL của lock, owner token, worker cũ và tính đúng đắn khi retry.

## 20. Hot key: tình huống Caffeine có giá trị rõ nhất

Giả sử một thông tin catalog nhỏ được đọc 12.000 lần/giây trên **24 API JVM**. Không có L1, nếu mọi lượt đọc tìm tới Redis:

```text
Redis GET: ~12.000/s
```

Nếu Caffeine L1 đạt 98% hit **trên tập request này**:

\[
Q_{\text{Redis}}\approx12.000\times(1-0{,}98)=240/s
\]

L1 có thể giúp giảm danh nghĩa **11.760 GET Redis/s**, chưa tính refresh, invalidation và hoạt động khác. Đây là tác động rất lớn nếu Redis là nút thắt CPU/network.

Nhưng:

- Hot key xuất hiện trên 24 JVM tạo **24 bản sao**.
- Nếu product thay đổi, 24 JVM có thể giữ các revision khác nhau nếu không fan-out invalidation.
- Nếu tất cả L1 hết hạn cùng lúc và Redis cũng miss, vẫn có thể dồn tải xuống nguồn.
- Nếu value lớn, bản sao local có thể gây pressure heap/GC.
- Với `expireAfterAccess`, hot key có thể tiếp tục hit rất lâu dù nguồn đã đổi.

**Bảo vệ hot key phải xét cả hiệu năng và độ mới.** Tăng L1 hit rate không được đồng nghĩa với làm chậm việc phản ánh thay đổi quan trọng.

## 21. Negative cache và lỗi nguồn

Một sản phẩm không tồn tại có thể bị hỏi lặp lại rất nhiều. Caffeine không lưu `null` thành một entry dương bình thường qua `get(key, loader)`. Nếu muốn negative-cache, cần thiết kế một value biểu diễn trạng thái rõ ràng:

```java
sealed interface ProductLookup
    permits FoundProduct, MissingProduct {}

record FoundProduct(ProductCard value) implements ProductLookup {}
record MissingProduct() implements ProductLookup {}
```

Sau đó cache `ProductLookup` với policy riêng phù hợp. Không lạm dụng negative cache:

- `NOT_FOUND` phải do nguồn hợp lệ xác nhận theo phạm vi tenant/visibility.
- `FORBIDDEN` không được biến thành dấu `NOT_FOUND` dùng chung vô điều kiện.
- Timeout, lỗi DB và replica chưa theo kịp **không đồng nghĩa không tồn tại**.
- Sau `CREATE`, cần invalidation dấu âm hoặc TTL ngắn.
- Một reader đã đọc vắng mặt trước `CREATE` có thể ghi dấu âm sau invalidation; cần chấp nhận stale giới hạn hoặc generation/version nếu cần.
- Nếu client hỏi hàng triệu ID ngẫu nhiên, cache mọi negative entry sẽ tạo **cardinality explosion**; dùng admission control/rate limiting.

**Caffeine cache error ≠ source business NOT_FOUND**. Khi loader ném exception, đường API nên phân loại lỗi nguồn và điều kiện retry thay vì mặc định trả “không tìm thấy”.

## 22. Spring `@Cacheable(sync = true)` và giới hạn đồng bộ

Trong Spring Cache có thể viết:

```java
@Cacheable(
    cacheManager = "productLocalCacheManager",
    cacheNames = "productSummaryL1",
    key = "#p0.toString() + ':' + #p1.toString()",
    sync = true
)
public ProductCard read(UUID tenantId, UUID productId) {
    return repository.loadCard(tenantId, productId);
}
```

`sync=true` gợi ý Spring phối hợp các request tính cùng key qua cơ chế cache provider. Nhưng:

- Hiệu lực phụ thuộc **provider và cấu hình thật**.
- Nó **không đồng nghĩa** một lock phân tán toàn 24 JVM.
- Nó **không bảo đảm** bản được nạp từ nguồn là mới nhất.
- Nó không thay thế authorization hoặc tenant key đúng.
- Nó không tự giới hạn tổng nguồn QPS khi nhiều key khác nhau cùng miss.
- Spring có các hạn chế với một số tổ hợp thuộc tính/operation khi dùng `sync=true`; phải kiểm tra phiên bản cụ thể thay vì dùng cùng mọi tùy chọn theo thói quen.

Cũng không nên gắn `@Cacheable` lên một phương thức vốn thực hiện **side effect nghiệp vụ**. Nếu hit làm bỏ qua phương thức, side effect sẽ không chạy, dẫn tới lỗi logic. Chỉ cache những hàm đọc/tính toán có **hợp đồng memoization** rõ ràng.

## 23. Vận hành Caffeine: eviction, stats và cảnh báo

Sau khi bật `recordStats()`, có thể đọc thống kê:

```java
var stats = cache.stats();

double hitRate = stats.hitRate();
double missRate = stats.missRate();
long evictions = stats.evictionCount();
long estimatedEntries = cache.estimatedSize();
```

Nếu dùng `CacheStats`, những đại lượng này là **thống kê của cache instance đang chạy**, không phải hit rate toàn cụm. Và các thống kê có semantics riêng: không phải mọi `put`, `invalidate` hoặc workload ở tầng khác đều được đếm như một lần request load.

### Nên theo dõi những gì?

| Nhóm | Chỉ số | Ý nghĩa |
| --- | --- | --- |
| Cache hiệu năng | Hit/miss rate theo instance/region | L1 có phục vụ nhiều request thật không? |
| Cache tải nguồn | Load success/failure, load duration | Loader chậm hoặc lỗi có làm tăng p99? |
| Cache dung lượng | Estimated size, estimated total weight, eviction count | Có vượt budget/admission hoặc eviction nhiều? |
| JVM | Heap used/committed/max, allocation rate, GC pause | Local cache có gây memory pressure? |
| Redis L2 | GET/s, network bytes, latency | L1 có giảm tải Redis thật không? |
| Database | Query QPS, pool utilization, p99 query | Giảm miss có cải thiện nguồn không? |
| Tính đúng đắn | Stale-read/version gap, commit-to-visible | Local hit có trả bản quá hạn không? |
| Invalidation | Event delivery lag, local eviction on change | Node nào bỏ lỡ hoặc xử lý chậm? |
| Vận hành | Warmup time sau deploy, rejected admission | Cache có đang giữ đúng working set? |

Với Caffeine, **`estimatedSize()` là số lượng entry ước lượng**, không phải bytes. Nếu dùng `maximumWeight`, cần tự instrument cách tính tổng weight/heap footprint phù hợp; không giả định `CacheStats` cung cấp một số đo chính xác của heap memory.

### Phân tích khi hit rate thấp

Có thể do:

- Key quá phân mảnh: cùng kết quả nhưng key chứa timestamp/random ID không cần thiết.
- TTL quá ngắn so với chu kỳ reuse.
- Working set lớn hơn budget.
- Lưu lượng phân tán quá nhiều JVM, mỗi JVM ít gặp lại cùng key.
- Invalidation quá thường xuyên.
- Key cold/single-use lấp cache.
- Quá nhiều value lớn gây eviction hot entries.

Không tự tăng `maximumSize` ngay khi hit rate thấp; phải xác định nguyên nhân và đo **chi phí mỗi hit tiết kiệm được**.

## 24. Điều chỉnh bộ nhớ theo working set thay vì đoán

Giả sử:

```text
JVM heap max:              1 GiB
Đã dùng cho business logic,
request buffers, library:  600 MiB lúc peak
Ngân sách muốn thử cho L1:  64 MiB weight
Số JVM:                    20
```

Ngân sách weight logic L1 toàn cụm:

\[
20\times64\text{ MiB}=1.280\text{ MiB}\approx1{,}25\text{ GiB}
\]

Nhưng **64 MiB weight không bằng 64 MiB heap thật**, và **1,25 GiB toàn cụm** không nói mỗi JVM còn đủ headroom cho GC, request tăng đột ngột hay không.

Một quá trình định cỡ thực tế:

1. Lấy phân bố kích thước thực của object/key ở heap, không chỉ bytes JSON.
2. Lấy access trace theo instance để tìm tập key có reuse cao.
3. Thử các budget weight, ví dụ 16/32/64/128 MiB.
4. Đo hit rate tăng thêm, Redis GET giảm, source QPS và p99 API.
5. Quan sát GC, allocation và memory peak.
6. Chọn budget đạt mục tiêu hiệu năng mà **không gây OOM/GC hoặc stale vượt SLO**.
7. Kiểm tra lại sau khi scale instance, đổi serializer/DTO hoặc traffic pattern.

**Lợi ích biên** thường giảm: tăng từ 16 lên 32 MiB có thể đem nhiều hit; tăng từ 64 lên 128 MiB có thể chỉ giữ thêm key lạnh. Lập ngân sách theo workload thay vì suy rằng càng nhiều RAM luôn càng tốt.

## 25. Kiểm thử ranh giới của cache cục bộ

Một bộ kiểm thử tốt cần chứng minh Caffeine hoạt động **đúng phạm vi**, không chỉ “gọi 2 lần thấy query DB 1 lần”.

| Tình huống | Kết quả cần kiểm tra |
| --- | --- |
| Hai request cùng key trong một JVM | Có cache hit/coalescing hợp lệ; loader không bị gọi trùng không cần thiết |
| Hai JVM cùng miss một key | Mỗi JVM có thể nạp riêng; không mặc định global single-flight |
| Một JVM `invalidate(key)` | JVM khác không tự biến mất entry |
| JVM restart | Caffeine cold, có đường nạp lại hợp lệ |
| 10.000 key nóng vượt `maximumSize` | Eviction theo policy, heap và source QPS vẫn chịu được |
| Một value rất lớn | Per-entry admission/weight không làm cạn heap |
| Value mutable được caller sửa | Thiết kế immutable/defensive copy không cho corrupt shared cache |
| `expireAfterWrite` trước/sau đúng deadline | Trước hạn có thể hit, sau hạn phải load lại |
| `expireAfterAccess` với hot key liên tục | Không coi inactivity TTL là bảo đảm tuổi tối đa nguồn |
| Refresh tải bản mới chậm | Hard freshness vẫn được kiểm tra theo hợp đồng |
| 100 request cùng miss, DB chậm 500 ms | Số lần load tại một JVM được gộp, waiter có ngân sách |
| Event `ProductChanged` đến sau commit | L1 của node đang nhận event bị invalidate đúng key |
| Node khác không nhận event | TTL/generation/bridge fan-out xử lý theo SLO |
| Reader rev 10 fill muộn sau invalidate rev 11 | Version guard/floor theo hợp đồng bảo vệ tính đúng đắn |
| DB replica lag | Không nạp thành bản “mới” nếu không đạt `minRevision` |
| Cache key thiếu tenant | Test phát hiện cross-tenant leak |
| Quyền user đã bị thu hồi | Authorization vẫn chạy trước cache hit |
| `@Cacheable` self-invocation | Test phát hiện interceptor không chạy |
| Redis L2 unavailable | Cache local hit vẫn dùng được nếu hợp lệ; miss có fallback giới hạn |
| Rolling deploy thay key schema | Không đọc sai value do version cũ |
| Negative cache vừa có `CREATE` | `NOT_FOUND` không che bản ghi mới quá hạn cho phép |

Với TTL, dùng **ticker/clock điều khiển được** hoặc test scheduler phù hợp để tránh những bài test `Thread.sleep` dài và không ổn định. Với concurrency, dùng latch/barrier để cố ý xen kẽ lần đọc, ghi, commit và invalidation. Với multi-instance, cần chạy **hai application contexts/JVM hoặc test harness mô phỏng tách cache**; test một Caffeine object đơn lẻ không chứng minh hành vi toàn cụm.

## 26. Bài tập: chọn phạm vi Caffeine cho dịch vụ catalog

Một hệ thống giả định:

```text
API instances: 12 JVM
Redis L2: dùng chung, TTL 60s
PostgreSQL: nguồn có thẩm quyền
Caffeine L1: dự định expireAfterWrite 15s

Nhóm A — ProductCard:
  4 KiB/entry
  6.000 GET/s toàn cụm
  Tập trung vào 200 key nóng
  DB load mỗi miss: 40 ms

Nhóm B — ProductDetail:
  256 KiB/entry
  400 GET/s toàn cụm
  Phân tán trên 10.000 key
  DB load mỗi miss: 120 ms

Nhóm C — ProductStock:
  1 KiB/entry
  2.000 GET/s toàn cụm
  Thay đổi thường xuyên
  Dùng để hiển thị, còn quyết định giữ hàng phải ở DB

Yêu cầu:
  ProductCard và ProductDetail phải phản ánh thay đổi trong giới hạn nghiệp vụ.
  Không để Redis outage tạo DB miss storm.
  Không chia sẻ dữ liệu giữa tenant khác nhau.
```

### Câu hỏi thực hành

1. Nhóm nào phù hợp nhất cho **Caffeine L1 + Redis L2**? Vì sao theo độ nóng tại JVM và kích thước?
2. Với 200 ProductCard × 4 KiB, payload mỗi JVM là bao nhiêu? Trên 12 JVM là bao nhiêu, chưa kể heap overhead?
3. Nếu Caffeine đạt hit 98% trên **riêng nhóm A**, Redis còn nhận khoảng bao nhiêu GET/s từ 6.000 request/s đó?
4. Nếu mỗi JVM cố giữ toàn bộ 10.000 ProductDetail × 256 KiB, chỉ payload/JVM khoảng bao nhiêu GiB? Điều đó có hợp lý cho heap thông thường?
5. Với ProductStock, vì sao local cache có thể phục vụ màn hình tham khảo nhưng **không nên quyết định trừ hàng** dựa vào một entry hit?
6. Nếu writer commit ProductCard rev=18 và chỉ `DEL` key Redis, 12 Caffeine có tự được xóa không? Cần chính sách nào?
7. Khi Caffeine L1 nạp bản rev=17 từ Redis ở giây thứ 55, có thể tự đặt hard freshness deadline ở giây 70 không?
8. Hai request cùng key miss tại **một JVM** và **hai JVM** khác nhau có số load tối đa giống nhau không?
9. Nếu một loader đọc rev=17 trước commit nhưng `put` sau khi event rev=18 đã invalidate, chuyện gì có thể xảy ra?
10. Những chỉ số nào chứng minh thêm Caffeine giúp giảm Redis GET và API p99 nhưng không làm tăng GC hoặc stale lag?
11. Vì sao `@Cacheable` kiểm tra quyền chỉ trong thân method có thể nguy hiểm khi Caffeine hit?
12. Trong sự cố Redis hoàn toàn unavailable, L1 chỉ còn 70% hit: làm sao giới hạn phần miss để DB không bị quá tải?

### Gợi ý tính nhanh

- **Nhóm A:** \(200\times4\text{ KiB}=800\text{ KiB}\) payload/JVM. Trên 12 JVM, tổng \(9.600\text{ KiB}=9{,}375\text{ MiB}\), chưa tính key/object/metadata.
- **GET Redis nhóm A:** \(6.000\times(1-0{,}98)=120\) GET/s, thay vì khoảng 6.000 GET/s nếu không có L1 và mọi request đều tới Redis; chưa tính refresh/invalidation.
- **Nhóm B:** \(10.000\times256\text{ KiB}=2.560.000\text{ KiB}=2.500\text{ MiB}\approx2{,}44\text{ GiB}\) payload/JVM, chưa tính heap overhead. **Không nên giữ toàn bộ nhóm B trong mỗi Caffeine**.
- **Nhóm C:** cache phù hợp làm dữ liệu **tham khảo** với freshness policy; giao dịch giữ hàng phải dùng thao tác nguyên tử có điều kiện tại nguồn.
- **Phân tán:** 12 Caffeine là 12 vùng trạng thái. Redis invalidation không tự xóa L1.
- **Độ mới:** giữ sourceRevision/hardExpiresAt, xử lý event sau commit và chặn stale fill nếu hợp đồng yêu cầu.
- **Sự cố:** dùng single-flight, bulkhead, timeout và degrade policy; không để mọi miss xuống DB một cách vô hạn.

## 27. Checklist trước khi dùng Caffeine trong production

- [ ] Đã xác định Caffeine chỉ giữ cache **trong JVM/instance**, không phải shared remote cache.
- [ ] Đã chọn dữ liệu nhỏ, nóng, có reuse cục bộ và chi phí nạp lại đáng kể.
- [ ] Có cache key đúng tenant, view/schema, locale/role khi chúng ảnh hưởng kết quả.
- [ ] Authorization chạy **trước cả cache hit**, không chỉ trong thân loader.
- [ ] Value bất biến hoặc bảo vệ khỏi mutable shared state.
- [ ] Đã chọn `Cache`, `LoadingCache` hoặc `AsyncLoadingCache` theo mô hình nạp dữ liệu.
- [ ] Có single-flight hoặc chiến lược giới hạn tải nguồn khi nhiều request miss.
- [ ] Đã chọn TTL/refresh/eviction dựa trên freshness SLO, không chỉ hit rate.
- [ ] Đã giới hạn `maximumSize` hoặc `maximumWeight` và trần value lớn.
- [ ] Đã đo heap/GC, memory headroom và tác động khi autoscale/rolling deploy.
- [ ] Invalidation sau commit có phương án cho **mọi instance** hoặc stale được giới hạn rõ.
- [ ] Không reset hard age khi copy dữ liệu Redis L2 lên Caffeine L1.
- [ ] Có source revision/CAS/floor khi cần ngăn stale overwrite và stale fill.
- [ ] Cache hit của giao dịch không thay thế kiểm tra invariant tại nguồn.
- [ ] Negative cache phân biệt `NOT_FOUND` với lỗi hạ tầng/`FORBIDDEN`.
- [ ] Spring Cache proxy, self-invocation và `sync=true` đã được kiểm thử thực tế.
- [ ] Có metrics hit/miss/loading/eviction, Redis GET, DB QPS, API p99, GC và stale lag.
- [ ] Đã thử restart, concurrency, invalidation, failover và tình huống source chậm.
- [ ] Có canary/rollback theo latency, tính đúng đắn, dung lượng và nguồn tải.

## Kết luận

**Caffeine là công cụ cache trong bộ nhớ của từng tiến trình Java, rất hữu ích để giảm độ trễ và tránh những lượt đọc Redis/DB lặp lại trong cùng JVM.** API `Cache`, `LoadingCache` và `AsyncLoadingCache` giúp chọn cách nạp phù hợp; TTL, refresh, eviction, `maximumWeight` và statistics giúp kiểm soát tuổi dữ liệu và chi phí heap. Với key nhỏ, nóng và được đọc lại thường xuyên, Caffeine có thể tiết kiệm rất nhiều network round-trip.

Nhưng **phạm vi của Caffeine dừng ở cache instance đang chạy**. Nó không tự giữ dữ liệu qua restart, không tự broadcast invalidation, không tự chia sẻ single-flight giữa các JVM và không đảm bảo cache hit luôn cùng phiên bản với PostgreSQL. Khi ứng dụng có nhiều instance hoặc dùng thêm Redis L2, phải thiết kế **cache key đúng phạm vi, hard freshness, invalidation sau commit, version guard, giới hạn nguồn khi miss và cơ chế xử lý lỗi**. Chỉ khi đo đồng thời **L1 hit rate, Redis/DB QPS, p95/p99, heap/GC và độ mới**, ta mới biết Caffeine thực sự đang **tăng hiệu năng mà không làm mất tính đúng đắn**.
