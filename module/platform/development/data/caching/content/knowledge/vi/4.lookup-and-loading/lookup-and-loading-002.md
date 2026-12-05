# Luồng đọc theo chiến lược read-through

> **Chương:** Tra cứu và nạp  
> **Module:** `DATA_CACHING`

## 1. Vấn đề: làm thế nào đọc được dữ liệu khi cache chưa có?

Giả sử API `GET /products/42` cần hiển thị tên, giá và mô tả sản phẩm. Dữ liệu gốc nằm trong cơ sở dữ liệu, nhưng nhiều người thường xuyên xem cùng một sản phẩm. Truy vấn nguồn trên mọi request làm tăng độ trễ và tải cho database. Cache giúp phục vụ những lần đọc lặp lại, nhưng sẽ có các tình huống cache **chưa có giá trị**: lần đọc đầu tiên, entry hết hạn, bị eviction hoặc vừa bị invalidation sau một lần ghi.

Chiến lược **read-through** giải quyết phần **tra cứu và nạp dữ liệu** bằng cách đặt logic đọc nguồn phía sau một giao diện cache. Bên gọi yêu cầu `cache.get(key)`; nếu key chưa có, cơ chế cache gọi **loader** để lấy dữ liệu từ nguồn, lưu kết quả đủ điều kiện vào cache, rồi trả dữ liệu cho bên gọi.

Trong module **DATA_CACHING**, read-through là một cách tổ chức đường đọc nhằm giảm độ trễ và tải nguồn. Nó vẫn cần thiết kế cache key, TTL, eviction, invalidation, kiểm soát độ mới, dung lượng, chống cache stampede và đo hiệu quả. **Read-through tự nó không bảo đảm dữ liệu luôn mới, nhất quán hay sẵn sàng khi nguồn bị lỗi.**

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả từng bước của một lượt đọc read-through khi **cache hit** và **cache miss**.
2. Phân biệt read-through với cache-aside và write-through theo **thành phần chịu trách nhiệm nạp dữ liệu**.
3. Thiết kế loader có giới hạn thời gian, xử lý dữ liệu không tồn tại và truy cập đồng thời.
4. Áp dụng read-through với `LoadingCache` của Caffeine; hiểu vai trò của Redis và Spring Cache trong kiến trúc tương ứng.
5. Đặt TTL, invalidation, giới hạn bộ nhớ và chỉ số vận hành phù hợp với hợp đồng nghiệp vụ.

## 2. Luồng đọc read-through hoạt động ra sao?

```mermaid
flowchart TD
    A[Client yêu cầu sản phẩm] --> B[Ứng dụng gọi cache.get key]
    B --> C{Entry hợp lệ trong cache?}
    C -- Có: hit --> D[Trả giá trị từ cache]
    C -- Không: miss --> E[Cache hoặc adapter gọi loader]
    E --> F[Loader đọc nguồn dữ liệu]
    F --> G{Đọc nguồn thành công?}
    G -- Có --> H[Lưu kết quả theo chính sách cache]
    H --> I[Trả giá trị vừa nạp]
    G -- Không --> J[Xử lý lỗi hoặc không tìm thấy]
```

### 2.1. Khi cache hit

1. Ứng dụng xác định cache key từ tham số request và phạm vi dữ liệu.
2. Ứng dụng gọi API của cache, ví dụ `loadingCache.get("product:42")`.
3. Cache tìm thấy entry đang hợp lệ và trả giá trị ngay.
4. Loader và database **không được gọi** cho lần hit này.

Hit giảm số lượt truy vấn nguồn; hiệu năng thực tế còn phụ thuộc việc cache nằm trong cùng tiến trình (Caffeine) hay phải truy cập qua mạng (Redis).

### 2.2. Khi cache miss

1. Cache không tìm thấy entry hợp lệ, hoặc entry đã hết hạn / bị eviction.
2. Cache (hoặc lớp adapter đọc cache) gọi hàm **loader** đã cấu hình cho key tương ứng.
3. Loader đọc nguồn có thẩm quyền, kiểm tra dữ liệu và chuyển thành giá trị phù hợp với cache.
4. Nếu thành công, cache lưu giá trị theo TTL/size policy rồi trả lại cho bên gọi.
5. Nếu đọc nguồn lỗi hoặc không có bản ghi, kết quả được xử lý theo **chính sách lỗi/negative caching** riêng; không mặc định coi mọi kết quả đều được cache.

Ví dụ theo thời gian:

| Thời điểm | Trạng thái | Xử lý | Kết quả |
| --- | --- | --- | --- |
| `t=0` | Chưa có `product:42` | Miss → loader truy vấn DB → nạp cache | Lần đầu có độ trễ đọc nguồn |
| `t=2s` | Entry còn hợp lệ | Hit | Đọc nhanh, không truy vấn DB |
| `t=20s` | DB đã cập nhật sản phẩm, cache chưa bị xóa | Có thể vẫn hit | Nhanh nhưng có nguy cơ dữ liệu cũ |
| `t=30s` | Entry hết hạn theo TTL minh họa | Miss → loader đọc lại DB | Phản ánh bản mới nếu nguồn đọc đã thấy cập nhật |

Giả định bảng trên dùng TTL 30 giây tính từ khi nạp lần đầu (`expireAfterWrite`) và không có invalidation chủ động. Nếu có invalidation khi ghi, lần đọc tiếp theo có thể tải lại sớm hơn. Nếu nguồn đọc từ replica bị trễ, lần tải lại cũng chưa chắc là phiên bản mới nhất.

### 2.3. Loader chính là ranh giới quan trọng

**Loader** là logic biết cách lấy dữ liệu khi cache không có: truy vấn repository, gọi API downstream, đọc từ object storage hoặc tổng hợp nhiều nguồn. Một loader tốt cần được xác định rõ:

- **Key và phạm vi:** `tenant`, `locale`, quyền truy cập, phiên bản dữ liệu, bộ lọc nào làm thay đổi kết quả?
- **Nguồn dữ liệu:** nguồn nào có thẩm quyền; có đọc từ replica hoặc qua chuỗi dịch vụ hay không?
- **Đầu ra:** kiểu dữ liệu được lưu; có được lưu `null`, kết quả không tồn tại hoặc lỗi hay không?
- **Deadline:** timeout và giới hạn số lần retry; cần giới hạn số loader chạy đồng thời.
- **Độ mới:** khi nào entry được làm mới hoặc invalidation sau ghi?
- **Quan sát:** thời gian tải, tỷ lệ thất bại, số lần load đồng thời, QPS lên nguồn.

Mục tiêu là giữ một đường đọc rõ ràng: từ góc nhìn của caller, `get(key)` trả dữ liệu hoặc báo lỗi theo hợp đồng; chi tiết nạp được đóng gói phía sau giao diện đó.

## 3. Read-through, cache-aside và write-through khác nhau thế nào?

Ba thuật ngữ thường bị trộn lẫn vì chúng đều liên quan đến cache và nguồn dữ liệu.

| Chiến lược | Ai chủ động đọc nguồn khi miss? | Đường đọc điển hình | Đường ghi |
| --- | --- | --- | --- |
| **Read-through** | Cache hoặc adapter cache có loader | Caller → cache `get` → loader khi miss → nguồn | Không được quy định bởi read-through; phải thiết kế riêng |
| **Cache-aside / lazy loading** | Mã nghiệp vụ hoặc service | Service tự `get`; nếu miss tự đọc DB, rồi `put` | Ứng dụng thường ghi nguồn rồi invalidation/update cache |
| **Write-through** | Tầng cache phối hợp thao tác ghi xuống nguồn | Không định nghĩa riêng cách đọc miss | Ghi đi qua cache và được chuyển tiếp/đồng bộ với nguồn theo thiết kế |

**Khác biệt trọng tâm giữa read-through và cache-aside là nơi giữ logic miss/load**, không phải việc có hay không có cache miss. Hai cách đều có thể dùng cơ chế lazy loading. Một wrapper `getProduct(id)` có thể ẩn hoàn toàn cache-aside khỏi controller, làm giao diện bên ngoài trông giống read-through; khi mô tả hệ thống, nên nói rõ **loader nằm ở provider cache, ở adapter ứng dụng hay ở service**.

Ví dụ cache-aside viết tường minh:

```java
ProductView getProduct(String id) {
    ProductView cached = cache.getIfPresent(id);
    if (cached != null) {
        return cached;
    }
    ProductView loaded = repository.loadProduct(id);
    cache.put(id, loaded);
    return loaded;
}
```

Với read-through, caller có thể chỉ gọi:

```java
ProductView getProduct(String id) {
    return loadingCache.get(id); // LoadingCache tự gọi loader khi miss
}
```

Code cache-aside ở trên chỉ minh họa luồng cơ bản; nếu nhiều request cùng miss, nó chưa xử lý chống stampede. Tương tự, ví dụ `LoadingCache` không tự giải quyết truy cập đồng thời trên **nhiều instance ứng dụng**.

## 4. Ví dụ bằng Caffeine `LoadingCache`

Caffeine hỗ trợ trực tiếp mô hình này trong bộ nhớ của một tiến trình Java. Khi xây dựng `LoadingCache`, ứng dụng cung cấp hàm loader. `get(key)` sẽ lấy giá trị đã có hoặc tính bằng loader khi cần.

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;

import java.time.Duration;

public final class ProductReadService {
    private final LoadingCache<String, ProductView> products;

    public ProductReadService(ProductRepository repository) {
        this.products = Caffeine.newBuilder()
            .maximumSize(10_000)
            .expireAfterWrite(Duration.ofSeconds(30))
            .recordStats()
            .build(productId -> repository.loadView(productId));
    }

    public ProductView getProduct(String productId) {
        return products.get(productId);
    }

    public void invalidateProduct(String productId) {
        products.invalidate(productId);
    }
}
```

Trong ví dụ, `ProductRepository` và `ProductView` là các kiểu của ứng dụng, không phải lớp có sẵn của Caffeine; `repository.loadView(id)` được giả định là truy vấn nguồn, trả `ProductView` khi tìm thấy và ném exception khi đọc thất bại. Cần cung cấp implementation thực tế cho hai kiểu này.

**Diễn giải cấu hình:**

- `maximumSize(10_000)`: giới hạn số lượng entry mục tiêu; entry có thể bị eviction khi cache chịu áp lực kích thước.
- `expireAfterWrite(30s)`: entry không được xem là còn hợp lệ sau 30 giây kể từ lần ghi hoặc thay thế gần nhất; thao tác đọc hit không kéo dài TTL này.
- `recordStats()`: bật thống kê như hit/miss, load success/failure và eviction để hỗ trợ đo vận hành.
- `build(loader)`: gắn loader với cache; caller không cần tự viết nhánh `getIfPresent` và `put`.

Caffeine thực hiện việc tính toán/nạp một key theo cơ chế đồng bộ để tránh nhiều luồng trong **cùng một cache instance** cùng tải key đó trong một thời điểm. Tuy nhiên, nếu ứng dụng chạy 5 JVM, mỗi JVM có cache local riêng; 5 JVM vẫn có thể cùng miss `product:42` và phát sinh 5 lần gọi nguồn.

**Kết quả không tồn tại:** Caffeine không lưu giá trị `null` như một entry thông thường. Loader trả `null` sẽ không tạo cache entry cho kết quả đó. Nếu cần cache trạng thái “không tìm thấy”, hãy biểu diễn rõ bằng `Optional<ProductView>` hoặc một kiểu kết quả có trạng thái và đặt chính sách riêng; đừng vô tình lưu 404 quá lâu khiến sản phẩm vừa được tạo vẫn bị xem là không tồn tại.

**Khi loader ném exception:** lần nạp được coi là thất bại và không có giá trị mới để cache theo đường nạp thông thường; caller phải xử lý lỗi theo hợp đồng API. Cần cấu hình timeout cho repository/downstream thay vì để một request chờ vô hạn.

### 4.1. Một key nóng được hai luồng đọc đồng thời

```text
Thread A: cache.get("42") → miss ─┐
                                  ├─ cùng cache instance: một lần load key "42"
Thread B: cache.get("42") → miss ─┘
                                  ↓
                              DB / API nguồn
                                  ↓
                              cache lưu kết quả
                                  ↓
                         A và B nhận giá trị
```

Đây là đặc tính hữu ích của `LoadingCache`, nhưng không loại bỏ nhu cầu giới hạn số **key khác nhau** được tải đồng thời. Nếu 10.000 key khác nhau cùng miss, vẫn có thể có rất nhiều lượt tải nguồn.

### 4.2. `refreshAfterWrite` không giống `expireAfterWrite`

- `expireAfterWrite`: entry hết hạn; một lần đọc sau hạn phải nạp lại nếu không còn entry hợp lệ.
- `refreshAfterWrite`: entry trở thành **đủ điều kiện làm mới** khi được truy cập sau khoảng thời gian cấu hình; việc refresh có thể diễn ra bất đồng bộ trong khi bản cũ còn được phục vụ, phụ thuộc cách dùng Caffeine và loader.

Đừng hiểu `refreshAfterWrite(30s)` là cứ đúng 30 giây hệ thống tự chạy một tác vụ quét làm mới toàn bộ cache. Read-through với refresh có thể cải thiện độ trễ của hot key, nhưng nếu nghiệp vụ yêu cầu độ mới tuyệt đối thì trả bản cũ trong lúc refresh có thể không phù hợp. Muốn phục vụ stale sau khi nguồn lỗi cần có chính sách và kiểm tra riêng; `expireAfterWrite` đơn thuần không phải cơ chế stale-if-error.

## 5. Redis và Spring Cache trong kiến trúc read-through

### 5.1. Redis không tự biết gọi database khi `GET` miss

Redis lưu và trả dữ liệu theo key. Lệnh `GET product:42` khi key không tồn tại trả về trạng thái không có giá trị; Redis **không mặc định biết** truy vấn `ProductRepository` của ứng dụng. Để cung cấp trải nghiệm read-through trên Redis, ứng dụng cần một adapter/service hoặc một tầng hạ tầng hỗ trợ loader riêng.

Giả mã cho adapter:

```text
readProduct(id):
    key = makeCacheKey(tenant, locale, id)
    cached = redis.get(key)
    if cached exists:
        return decode(cached)

    # Điều phối miss và áp dụng giới hạn tải trước khi gọi nguồn
    # Nếu dùng khóa/phân phối, kiểm tra cache lần nữa sau khi giữ quyền load
    loaded = database.loadProduct(id)  # có deadline
    redis.set(key, encode(loaded), ttl=30s)
    return loaded
```

Đây là **cache-aside được đóng gói trong một adapter để mang giao diện read-through**; không phải tính năng tự động của lệnh Redis `GET`. Ví dụ lược bỏ cơ chế điều phối, xử lý lỗi và tranh chấp nên không được dùng nguyên dạng cho production.

Với nhiều instance cùng đọc một key bị miss, khóa trong một JVM không đủ chống stampede toàn hệ thống. Có thể dùng coordination/lock phân tán với timeout, double-check sau khi lấy quyền, giới hạn chờ và giải pháp khi lock holder chết. Lock phân tán cũng phải được thiết kế cẩn thận (lease, token, tình trạng quá hạn) để tránh hai loader ghi đè kết quả không đúng thứ tự. Một số workload phù hợp hơn với refresh nền hoặc giới hạn tải rồi chấp nhận vài lần load lặp.

### 5.2. Spring Cache cung cấp trải nghiệm đọc qua proxy

Spring Cache có annotation `@Cacheable` để kiểm tra cache trước khi gọi phương thức. Nếu cache miss, phương thức được thực thi và kết quả đủ điều kiện được cache; từ góc nhìn controller, việc đọc có vẻ giống read-through.

```java
@Service
public class ProductQueryService {
    private final ProductRepository repository;

    public ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "productViews", key = "#productId")
    public ProductView findProduct(String productId) {
        return repository.loadView(productId);
    }
}
```

Ví dụ này giả định đã cấu hình `CacheManager` với provider thích hợp. **Spring Cache là lớp abstraction/interception**, không phải một cache server có sẵn loader; `@Cacheable` gọi phương thức ứng dụng khi miss. Chính sách expiration, kích thước và phần lớn cơ chế lỗi đến từ provider (ví dụ Caffeine hoặc Redis) và cấu hình.

Lưu ý việc gọi trực tiếp một phương thức `@Cacheable` từ phương thức khác **trong cùng object** thường bỏ qua proxy ở chế độ proxy thông dụng của Spring, vì vậy có thể không đi qua cache. `@Cacheable(sync = true)` có thể yêu cầu đồng bộ hóa miss đối với cùng key **nếu cache provider hỗ trợ**, nhưng không nên coi đây là distributed lock giữa nhiều JVM dùng Redis.

### 5.3. Chọn vị trí cache

| Phương án | Điểm mạnh | Điểm cần tự xử lý |
| --- | --- | --- |
| Caffeine `LoadingCache` trong JVM | Lookup rất nhanh, hỗ trợ loader và điều phối cùng key trong instance | Dữ liệu nhân trên JVM, invalidation liên instance, heap và GC |
| Redis + adapter ứng dụng | Nhiều instance có thể dùng chung dữ liệu cache | Loader nằm ngoài Redis, miss đồng thời liên instance, mạng, timeout, eviction, điều phối lỗi |
| Spring Cache + Caffeine/Redis | Cấu hình chung và API ứng dụng gọn hơn | Hành vi cụ thể của provider, proxy, transaction và đồng bộ miss |

Hệ thống cũng có thể đặt Caffeine (L1) trước Redis (L2) rồi đến database. Lúc này cần thiết kế riêng TTL cho từng tầng, invalidation giữa các JVM, khả năng đọc sai phiên bản giữa L1 và L2 và nguy cơ stampede khi cả hai tầng đều miss. Không tự động suy ra một đường đọc nhiều tầng sẽ luôn nhanh và mới hơn.

## 6. TTL, invalidation và tính đúng đắn khi read-through

### 6.1. TTL là cơ chế hết hạn, không phải bảo đảm nguồn không thay đổi

Nếu loader đọc giá 100.000 đồng lúc 10:00:00 và dùng TTL 60 giây, cache có thể trả giá này trong thời gian còn hạn. Nguồn cập nhật giá thành 120.000 đồng lúc 10:00:01 thì bản cache đã cũ dù vẫn hit. Với API xác nhận đơn, phải kiểm tra giá có thẩm quyền theo yêu cầu nghiệp vụ thay vì tin vào snapshot cache.

TTL cần xuất phát từ **ngân sách độ mới**: thời gian chấp nhận dữ liệu chưa phản ánh cập nhật. Nhưng TTL không một mình cam kết chặn mọi bản cũ; replica lag, sự kiện invalidation thất bại và đường tải lại có thể đưa giá trị cũ vào cache. Cần theo dõi version hoặc thời điểm cập nhật nguồn để kiểm chứng.

### 6.2. Invalidation khi dữ liệu thay đổi

Khi cập nhật một sản phẩm, thiết kế thường chọn ghi nguồn dữ liệu rồi invalidation cache sau khi transaction ghi **commit thành công**. Với cache local nhiều instance, phải có cơ chế truyền invalidation hoặc dùng TTL ngắn/kiểm tra version để quản lý cửa sổ dữ liệu cũ.

Luồng điển hình:

```mermaid
sequenceDiagram
    participant W as API ghi
    participant DB as Nguồn dữ liệu
    participant C as Cache
    participant R as API đọc
    W->>DB: Cập nhật sản phẩm và commit
    DB-->>W: Thành công
    W->>C: Invalidate key liên quan
    R->>C: get(key)
    C->>DB: Miss → loader đọc lại
    DB-->>C: Trả bản cập nhật
    C-->>R: Trả và lưu giá trị mới
```

Đây là luồng lý tưởng. Trong hệ thống thật, **invalidation và nạp lại có thể race**:

1. Request A cache miss và bắt đầu đọc phiên bản `v1` từ DB.
2. Request B ghi phiên bản `v2`, commit rồi xóa cache key.
3. Request A kết thúc muộn, ghi `v1` vào cache sau khi đã xóa.
4. Các lần đọc tiếp theo có thể nhận lại dữ liệu cũ.

Giải pháp phụ thuộc yêu cầu nhất quán: versioned key, kiểm tra version trước khi ghi cache, đồng bộ hóa đúng phạm vi hoặc một giao thức phối hợp cập nhật/phát sự kiện đáng tin cậy. Chỉ gọi `invalidate()` sau commit và đặt TTL không tự động loại bỏ mọi race. Với nghiệp vụ cần read-after-write nghiêm ngặt, phải kiểm chứng thêm đường đọc sau ghi và phiên bản được phục vụ.

### 6.3. Eviction và nạp lại

Eviction loại entry do giới hạn kích thước hoặc chính sách giữ cache; nó khác expiration theo thời gian. Entry bị eviction có thể vẫn là dữ liệu mới. Khi bị đọc lại, cơ chế read-through gọi loader để nạp lại, làm tăng tải nguồn. Với Caffeine theo dõi `evictionCount`, estimated size và heap; với Redis theo dõi `evicted_keys`, `used_memory`, `maxmemory` và eviction policy.

Một TTL rất dài đi cùng dung lượng quá nhỏ có thể dẫn tới liên tục evict rồi load lại, khiến cache mất tác dụng. Cần đo working set, kích thước thực tế và tần suất truy cập trước khi tăng sức chứa hoặc đổi TTL.

## 7. Cache stampede: nhiều miss tại cùng thời điểm

Giả sử 800 request/giây cùng đọc một key nóng. Khi cache hết hạn, một đợt request có thể cùng kích hoạt loader. Nếu mỗi request gửi một truy vấn DB thì database bị tăng tải đột ngột, khiến latency p99 và timeout tăng.

Các biện pháp thường dùng:

| Biện pháp | Tác dụng | Giới hạn |
| --- | --- | --- |
| **Single-flight / request coalescing** | Gộp các lượt load cùng key thành một công việc đang chạy | Cần đúng phạm vi: per JVM hoặc xuyên instance |
| **Giới hạn concurrent loader** | Chặn số lượt tải đồng thời làm cạn connection pool nguồn | Request chờ cũng cần deadline và đường từ chối |
| **TTL jitter** | Tránh nhiều key hết hạn đúng cùng thời điểm | Không ngăn một key cực nóng tạo nhiều lượt miss |
| **Refresh trước hạn** | Duy trì dữ liệu cho key nóng trước khi hết hạn | Tốn QPS nền, có thể trả bản cũ khi refresh |
| **Stale có giới hạn** | Giữ khả năng đọc khi nguồn chậm/lỗi nếu nghiệp vụ cho phép | Phải đặt giới hạn tuổi và đường lưu bản cũ riêng |

Trong Caffeine, `LoadingCache` giúp gộp việc tính cùng key trong **một instance**; với Redis dùng chung, cần điều phối từ các ứng dụng hoặc hệ thống riêng. Dù có single-flight, số key khác nhau cùng miss vẫn có thể lớn và phải được bảo vệ bằng bulkhead/rate limit.

## 8. Xử lý lỗi loader và bản ghi không tồn tại

Một API đọc không chỉ có hai kết quả “hit” và “miss”. Cần xác định chính sách cho từng tình huống:

| Tình huống | Hành vi phù hợp | Điều cần tránh |
| --- | --- | --- |
| Loader trả bản ghi hợp lệ | Lưu entry theo chính sách rồi trả giá trị | Lưu không giới hạn kích thước hoặc độ mới |
| Nguồn trả “không tìm thấy” | Trả 404; cân nhắc **negative cache** với TTL ngắn nếu nghiệp vụ cho phép | Cache 404 quá lâu làm bản ghi mới không hiển thị |
| Nguồn timeout / lỗi 5xx | Giới hạn thời gian, trả lỗi hoặc dùng fallback được định nghĩa | Lưu exception/giá trị lỗi làm dữ liệu hợp lệ |
| Cache server không truy cập được | Có thể fallback nguồn theo giới hạn QPS/concurrency | Dồn mọi request trực tiếp vào DB không có bảo vệ |
| Cả cache và nguồn lỗi | Từ chối hoặc chỉ dùng stale có hạn theo hợp đồng | Trả dữ liệu quá cũ dưới dạng “mới” |

**Negative caching** là lưu kết quả “không tồn tại” có chủ ý nhằm tránh đọc DB lặp lại cho key không có. Cần phân biệt “không có sản phẩm” với “DB đang lỗi”, vì lỗi nguồn không chứng minh sản phẩm không tồn tại. Chính sách TTL của negative cache thường khác TTL của dữ liệu có thật và cần phù hợp tốc độ tạo bản ghi mới.

Nếu cần `stale-if-error`, không thể chỉ dùng một key đã bị xóa bởi expiration rồi kỳ vọng lấy lại bản cũ. Phải có cơ chế giữ bản stale đủ lâu (soft/hard TTL, bản sao dự phòng hoặc refresh policy), giới hạn tuổi bản stale và đánh dấu kết quả khi được phục vụ. Không áp dụng stale tùy tiện cho quyết định thanh toán, cấp quyền hoặc chốt tồn kho.

## 9. Tính hit rate và tải nguồn của read-through

Giả sử API có lưu lượng **1.200 request/giây** và tỷ lệ hit của cache **85%**. Nếu mỗi cache miss gọi nguồn đúng một lần và không tính refresh/retry:

```text
Cache hit RPS  = 1.200 × 0,85 = 1.020
Cache miss RPS = 1.200 × 0,15 =   180
Origin QPS     ≈ 180 lần đọc/giây
```

Nếu hit có latency trung bình 4 ms và miss có latency trung bình 60 ms:

```text
Latency trung bình ≈ 0,85 × 4 + 0,15 × 60
                  ≈ 12,4 ms
```

Đây chỉ là **trung bình có trọng số trong giả định**; không thể dùng nó để tính p95/p99. Vì 15% request là miss, p95 có thể rơi vào nhóm request có độ trễ cao của loader. Hệ thống còn phải chịu cold start, refresh, invalidation, eviction, retry và burst, nên origin QPS thực tế có thể cao hơn nhiều trong một cửa sổ ngắn.

Một SLO vận hành minh họa cho `GET /products/{id}` ở 1.200 RPS:

| Mục tiêu | Chỉ tiêu giả định | Cách đo |
| --- | --- | --- |
| Độ trễ | p95 ≤ 120 ms; p99 ≤ 250 ms | Histogram latency đầu cuối, tách hit/miss |
| Tải nguồn | Origin QPS từ luồng đọc ≤ 250 QPS ở tải dự kiến | Đo truy vấn DB/API nguồn, gồm refresh và retry |
| Độ mới | 99% lượt đọc phản ánh thay đổi trong ≤ 30 giây | Đối chiếu `sourceVersion` và `servedVersion` qua các instance |
| Dung lượng | Cache giữ working set trong giới hạn bộ nhớ đã phân bổ | Đo heap/Redis used memory, entry count và eviction |
| Khả dụng | Lỗi/timeout nằm trong SLO của endpoint | Đo thành công theo hợp đồng, phân loại lỗi cache/nguồn |

Các con số chỉ để thực hành lập mục tiêu. TTL 30 giây không tự động bảo đảm yêu cầu độ mới 30 giây: phải kiểm tra cả invalidation, thời gian cập nhật ở nguồn và độ trễ lan truyền.

### Dashboard tối thiểu cho loader

| Nhóm | Chỉ số nên theo dõi | Mục đích |
| --- | --- | --- |
| Cache | Hit/miss ratio, entry count, expiration, eviction | Xác định hiệu quả giữ working set |
| Loader | Load count, load time p95/p99, success/failure, timeout | Nhận biết nguồn chậm và lỗi nạp |
| Nguồn | Query rate, CPU, connection pool, error rate | Xác nhận cache thật sự giảm tải |
| Đồng thời | In-flight load, số request đợi một key, queue wait | Phát hiện stampede và tắc nghẽn |
| Độ mới | Tuổi entry, invalidation delay, tỷ lệ trả version cũ | Xác nhận freshness thay vì chỉ nhìn hit rate |
| Tài nguyên | JVM heap, GC, Redis memory/network, CPU | Tránh cache làm quá tải ứng dụng |

Hit rate cao nhưng loader p99 quá lớn vẫn có thể gây gián đoạn ở nhóm request miss. Ngược lại, nếu eviction quá cao, loader có thể nạp lại liên tục cùng dữ liệu dù lưu lượng người dùng không đổi.

## 10. Kịch bản kiểm thử cần có trước khi vận hành

1. **Cold cache:** xóa cache trong môi trường thử nghiệm, gọi một key lần đầu; xác nhận loader được gọi, kết quả được lưu và trả đúng.
2. **Warm hit:** gọi lại key trong TTL; xác nhận không phát sinh truy vấn nguồn mới.
3. **Expiration:** chờ entry hết hạn rồi gọi lại; xác nhận nguồn được đọc lại và TTL đúng chính sách.
4. **Invalidation sau ghi:** cập nhật nguồn, thực hiện invalidation và kiểm tra lần đọc sau thấy phiên bản phù hợp.
5. **Đua giữa load và ghi:** cố tình cho loader đọc v1 chậm hơn quá trình cập nhật v2; xác nhận chính sách version/invalidation xử lý đúng yêu cầu.
6. **Miss đồng thời:** gọi hàng trăm request cùng key và nhiều key khác nhau; đo số lần gọi nguồn và thời gian chờ loader.
7. **Nguồn trả 404, timeout và 5xx:** xác nhận không cache nhầm lỗi thành dữ liệu; negative cache tuân thủ TTL nếu có.
8. **Nhiều instance:** xác nhận cache local không tự đồng bộ; thử invalidation và miss đồng thời qua nhiều JVM.
9. **Cache/nguồn gặp lỗi:** kiểm tra timeout, fallback giới hạn tải, stale policy và hợp đồng lỗi.
10. **Áp lực tài nguyên:** đo memory, eviction, GC, Redis network và origin QPS ở peak đã thống nhất.

Các phép thử cần ghi số liệu thực tế thay vì chỉ xác nhận API trả HTTP 200. Một response nhanh nhưng chứa bản ghi quá cũ vẫn có thể thất bại về nghiệp vụ.

## 11. Các lỗi thiết kế phổ biến

- **Đồng nhất read-through với Redis `GET`:** Redis không tự có loader truy vấn database; phải bổ sung tầng điều phối.
- **Cho mọi request tự load khi miss:** có nguy cơ stampede; dùng loader đồng bộ theo key và giới hạn tổng concurrency.
- **Dùng TTL như cam kết nhất quán:** bản ghi có thể cũ ngay sau khi nạp; cần invalidation, version hoặc đường đọc có thẩm quyền theo yêu cầu.
- **Cache exception hoặc 404 không phân biệt:** có thể biến lỗi tạm thời thành kết quả sai kéo dài.
- **Không bảo vệ cache key theo phạm vi:** key thiếu tenant, quyền hoặc locale có thể trả dữ liệu của ngữ cảnh khác.
- **Không giới hạn kích thước:** cache phình to, GC tăng hoặc Redis eviction nhiều khiến nguồn lại chịu tải.
- **Chỉ đo hit rate:** bỏ qua p99 của loader, tải DB, thời gian invalidation, freshness và tài nguyên.

## 12. Câu hỏi tự kiểm tra

**Câu 1.** `LoadingCache.get("A")` được gọi khi entry A chưa tồn tại. Các bước xảy ra theo thứ tự nào?

*Gợi ý:* Cache phát hiện miss, gọi loader với key A, loader đọc nguồn, cache lưu kết quả thành công theo policy, rồi trả cho caller. Trường hợp lỗi/không tìm thấy cần nhánh riêng.

**Câu 2.** Có 4 instance Spring Boot, mỗi instance dùng Caffeine `LoadingCache`. Cả bốn cùng miss một sản phẩm. Có chắc chỉ một truy vấn DB được gọi không?

*Gợi ý:* Không. Việc gộp load trong từng `LoadingCache` không tự đồng bộ các JVM; phải thiết kế điều phối hoặc chấp nhận số lần gọi lặp ở mức hệ thống.

**Câu 3.** Vì sao `@Cacheable` của Spring Cache không có nghĩa Redis đang thực hiện native read-through?

*Gợi ý:* Spring proxy kiểm tra cache và thực thi phương thức ứng dụng khi miss; Redis chỉ lưu/đọc key. Loader nằm ở ứng dụng thông qua phương thức được annotation.

**Câu 4.** Giá sản phẩm vừa thay đổi, nhưng cache vẫn còn TTL 20 giây. Read-through có bảo đảm lần đọc tiếp theo thấy giá mới không?

*Gợi ý:* Không. Nếu hit thì loader không chạy. Cần thiết kế invalidation/version hoặc đọc trực tiếp nguồn có thẩm quyền tùy hợp đồng nghiệp vụ.

**Câu 5.** API nhận 1.200 RPS, hit rate 85%, mỗi miss gọi nguồn một lần. Tải nguồn trung bình từ miss là bao nhiêu?

*Gợi ý:* `1.200 × (1 − 0,85) = 180` lượt đọc nguồn/giây theo mô hình đơn giản, trước khi cộng refresh, retry và các nguồn tải khác.

## Ghi nhớ

**Read-through** đưa việc tra cache và nạp dữ liệu khi miss ra sau một API đọc thống nhất: caller gọi `get(key)`, loader được gọi khi cần, kết quả hợp lệ được lưu để phục vụ những lần đọc sau. Caffeine `LoadingCache` là ví dụ trực tiếp; Redis cần adapter/loader bổ sung, còn Spring Cache `@Cacheable` cung cấp hành vi tương tự ở ranh giới service thông qua proxy. Chất lượng của read-through phụ thuộc vào cache key chính xác, loader có giới hạn tài nguyên, chính sách TTL/invalidation, điều phối miss đồng thời, xử lý lỗi và số đo latency, tải nguồn, độ mới, dung lượng trong thực tế.
