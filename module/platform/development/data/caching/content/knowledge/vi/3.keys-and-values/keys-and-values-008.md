# Phân biệt cache miss, giá trị null, dữ liệu rỗng và lỗi tải

> **Chương:** Khóa và giá trị  
> **Module:** DATA_CACHING

Cache giúp giảm độ trễ và tải nguồn dữ liệu bằng cách tái sử dụng kết quả đã nạp. Nhưng nếu một phép đọc cache trả về `null` hoặc một collection rỗng, ta chưa thể kết luận dữ liệu **không có**. Đó có thể là một **cache miss**, một **giá trị null có ý nghĩa nghiệp vụ**, một **kết quả rỗng hợp lệ**, hoặc hệ quả của **lỗi truy xuất nguồn** đã bị xử lý sai. Nhầm lẫn các tình huống này gây truy vấn lặp vô ích, che giấu sự cố và trả kết quả sai.

Bài học thuộc module **DATA_CACHING**, tập trung vào thiết kế cache giảm độ trễ và tải database/API nhưng vẫn kiểm soát tính đúng đắn, độ mới và dung lượng. Chúng ta phân biệt trạng thái của khóa với trạng thái của dữ liệu, sau đó liên hệ tới cache key, TTL, eviction, invalidation, chống cache stampede và các công cụ Caffeine, Redis, Spring Cache.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích khác biệt giữa **miss**, **null hợp lệ**, **dữ liệu rỗng hợp lệ**, **không tìm thấy** và **lỗi tải**.
2. Thiết kế biểu diễn giá trị cache không làm mất thông tin về kết quả truy xuất nguồn.
3. Xác định khi nào có thể cache kết quả không tìm thấy (*negative caching*) và khi nào phải để lỗi nổi lên.
4. Áp dụng TTL, invalidation và chính sách dung lượng phù hợp với từng nhóm kết quả.
5. Kiểm tra các tình huống này khi dùng Caffeine, Redis và Spring Cache.

## 2. Tra cache và truy vấn nguồn trả lời hai câu hỏi khác nhau

**Tra cache** trả lời câu hỏi: “Key này hiện có bản sao hợp lệ hay không?”. **Đọc nguồn dữ liệu** trả lời câu hỏi: “Theo nguồn có thẩm quyền, kết quả của yêu cầu này là gì?”.

Ví dụ, khách hàng gọi `GET /products/42`:

- Cache chưa từng lưu `product:42`: **cache miss**. Chưa biết database có sản phẩm hay không.
- Database xác nhận không có sản phẩm ID 42: **không tìm thấy** (*not found*). Đây là kết quả nghiệp vụ có thể lưu tạm theo chính sách.
- Database trả sản phẩm ID 42 nhưng trường `description` là `null`: **sản phẩm vẫn tồn tại**; một trường chưa có giá trị.
- `GET /products?category=keyboard` trả danh sách `[]`: **kết quả tìm kiếm thành công, có 0 phần tử**.
- Database bị timeout: **lỗi tải** (*load failure*). Chưa thể kết luận kết quả đúng là null, không tồn tại hay rỗng.

| Tình huống | Trạng thái cache | Ý nghĩa về dữ liệu nguồn | Hướng xử lý |
| --- | --- | --- | --- |
| **Cache miss** | Không có entry dùng được | **Chưa biết** | Nạp nguồn hoặc thực hiện fallback đã định nghĩa. |
| **Null hợp lệ** | Có thể là hit nếu biểu diễn riêng được | Giá trị được phép là null | Lưu sentinel/kiểu kết quả rõ ràng nếu cần cache. |
| **Dữ liệu rỗng hợp lệ** | Có thể là hit | Truy vấn thành công nhưng trả `[]`, `{}` hoặc chuỗi rỗng | Cache như kết quả thông thường nếu phù hợp. |
| **Không tìm thấy (absent)** | Có thể là hit với negative cache | Nguồn xác nhận không có đối tượng | Cân nhắc TTL ngắn và invalidation khi tạo mới. |
| **Lỗi tải** | Không phải entry dữ liệu mới hợp lệ | Không lấy được kết quả tin cậy | Báo lỗi/retry/fallback, tránh giả làm giá trị rỗng. |

**Điểm quan trọng:** `cache miss` là trạng thái của **bản sao cache**; `not found`, `null` và `empty` là trạng thái của **kết quả nghiệp vụ**. `load failure` là trạng thái của **thao tác lấy kết quả**, không chứng minh nội dung kết quả.

## 3. Sơ đồ luồng xử lý

```mermaid
flowchart TD
    A[Nhận yêu cầu và tạo key] --> B{Tra cache}
    B -->|Hit| C[Giải mã giá trị kèm trạng thái]
    C --> D[Trả kết quả theo contract]
    B -->|Miss| E[Đọc nguồn có thẩm quyền]
    E --> F{Kết quả nạp}
    F -->|Tìm thấy| G[Lưu FOUND và TTL]
    F -->|Rỗng hợp lệ| H[Lưu EMPTY hoặc FOUND với dữ liệu rỗng]
    F -->|Null hợp lệ| I[Lưu PRESENT_NULL nếu cần]
    F -->|Không tìm thấy| J{Cho phép negative cache?}
    J -->|Có| K[Lưu ABSENT với TTL giới hạn]
    J -->|Không| L[Trả not found và không lưu]
    F -->|Timeout hoặc lỗi| M[Không lưu kết quả giả]
    G --> D
    H --> D
    I --> D
    K --> D
    L --> D
    M --> N[Trả lỗi hoặc fallback đã định nghĩa]
```

Sơ đồ diễn tả **ngữ nghĩa logic**, không đòi mọi thư viện phải có các lớp trạng thái giống nhau. Mục tiêu là bảo toàn khác biệt từ lúc đọc cache, gọi nguồn, serialize đến lúc trả HTTP response.

## 4. Cache miss: “chưa có bản sao” không phải “không có dữ liệu”

Một `miss` có thể xảy ra khi:

- Key **chưa được ghi**.
- Key đã **hết hạn** theo TTL hoặc quy tắc expiration.
- Entry bị **eviction** vì giới hạn số mục/bộ nhớ.
- Entry bị **invalidation** sau cập nhật nguồn hoặc xóa thủ công.
- Ứng dụng đổi cache key do tenant, locale, tham số lọc hoặc phiên bản dữ liệu thay đổi.

Vì vậy, “không thấy key trong cache ⇒ trả 404” là sai. Miss chỉ xác định rằng ứng dụng phải đi qua luồng nạp hoặc fallback riêng.

```text
10:00 Cache chưa có product:42          -> MISS
10:00 Database trả sản phẩm #42         -> FOUND
10:00 Ghi cache với TTL 120 giây
10:01 Đọc lại product:42                -> HIT
10:02 TTL hết; entry không còn hợp lệ   -> MISS
10:02 Database vẫn có sản phẩm #42      -> FOUND
```

Một lượt hit cũng không chứng minh dữ liệu còn giống nguồn ở thời điểm đọc. TTL chỉ kiểm soát thời gian sử dụng bản sao; nếu nguồn đổi trước hạn mà không có invalidation, cache có thể trả dữ liệu cũ.

## 5. Giá trị null: tín hiệu của API hay dữ liệu nghiệp vụ?

`null` dễ gây nhầm lẫn vì trong nhiều API Java nó là **tín hiệu không có kết quả**, trong khi dữ liệu nghiệp vụ cũng có thể cho phép null.

Phân biệt:

1. `customer.nickname = null`: bản ghi khách hàng **tồn tại**, nickname chưa được khai báo. Null nằm **bên trong object hợp lệ**.
2. `loadCurrentPromotion()` trả `null` theo contract: có thể có nghĩa “chưa có chương trình khuyến mãi”, nhưng phải định nghĩa rõ đó là **absent** hay giá trị null hợp lệ.
3. `cache.getIfPresent(key)` trả `null` trong **Caffeine**: nghĩa là **không có mapping hợp lệ**. Caffeine không lưu giá trị null trực tiếp.

Để tránh một giá trị null bị hiểu khác nhau qua các tầng, có thể dùng envelope JSON có trạng thái:

```json
{"kind":"FOUND","data":{"id":42,"description":null}}
```

```json
{"kind":"PRESENT_NULL"}
```

```json
{"kind":"ABSENT"}
```

Ba payload có ba ý nghĩa khác nhau. `PRESENT_NULL` chỉ cần khi domain thực sự có **giá trị null hợp lệ** cần tách khỏi không tồn tại; nếu domain không có khái niệm này, đừng tạo trạng thái dư thừa.

### Optional.empty() không tự giải quyết mọi trường hợp

`Optional.empty()` giúp biểu diễn “không có giá trị” trong một hàm Java nhưng **không tự phân biệt**:

- Chưa hỏi nguồn vì cache miss.
- Đã hỏi nguồn và xác nhận không tồn tại.
- Giá trị null nghiệp vụ được quy ước thành empty.

Spring Cache xử lý kết quả `Optional` theo cơ chế mở gói; `Optional.empty()` có thể được coi là giá trị null ở tầng cache trừu tượng. Có lưu được hay không tùy provider/adapter. Muốn negative caching rõ ràng, nên sử dụng kiểu kết quả hoặc sentinel có trạng thái riêng.

## 6. Dữ liệu rỗng là một kết quả hợp lệ

| Dạng | Ví dụ | Ý nghĩa theo contract |
| --- | --- | --- |
| Danh sách rỗng | `[]` | Truy vấn thành công nhưng 0 phần tử khớp. |
| Map/object rỗng | `{}` | Không có thuộc tính/cặp key-value; vẫn là giá trị. |
| Chuỗi rỗng | `""` | Chuỗi dài 0 ký tự; có thể khác null. |
| Byte array rỗng | `byte[0]` | Payload 0 byte nếu định dạng cho phép. |

Một API tìm kiếm trả `[]` có thể cache và tái sử dụng. Nhưng mã sau sẽ khiến các query hợp lệ không có kết quả bị lặp lại:

```java
if (results == null || results.isEmpty()) {
    // Sai nếu cả null và [] đều được xem là cache miss
    return repository.searchAgain(criteria);
}
```

Cần kiểm tra **entry có tồn tại không** độc lập với việc nội dung có rỗng không. Với Caffeine, `List.of()` là một giá trị không-null và lưu được. Với Redis, payload `[]` hay chuỗi rỗng cũng là dữ liệu tồn tại nếu key đã `SET`.

Nếu cache kết quả tìm kiếm rỗng 60 giây, request trùng lặp trong khoảng đó được phục vụ mà không cần database. Nhưng khi thêm một sản phẩm khớp điều kiện lọc, phải invalidate các key liên quan hoặc chấp nhận độ trễ hiển thị trong giới hạn TTL.

## 7. Không tìm thấy và negative caching

**Negative caching** là lưu tạm một **kết quả phủ định đã được nguồn xác nhận**, chẳng hạn sản phẩm ID 999 không tồn tại. Điều này tránh truy nguồn liên tục cho cùng key không có dữ liệu.

```text
GET product:999
  -> Cache MISS
  -> Database xác nhận không có bản ghi
  -> Cache {"kind":"ABSENT"} trong 15 giây
  -> HTTP 404

GET product:999 sau 2 giây
  -> Cache HIT (ABSENT)
  -> HTTP 404 mà không gọi database
```

Một negative hit vẫn là **cache hit**; không nên đếm nó là miss chỉ vì API trả 404.

### Khi nào nên lưu kết quả phủ định?

- Nguồn có thẩm quyền đã xác nhận **không có bản ghi**, không phải timeout hoặc lỗi quyền.
- Có nhiều lần đọc lặp cùng key nên việc tránh query là có ích.
- Có TTL đủ ngắn cho nhu cầu hiển thị đối tượng mới tạo; nếu cần tức thời, invalidate khi đối tượng được tạo thành công.
- Có giới hạn bộ nhớ/số key để chống lượng lớn ID ngẫu nhiên không tồn tại chiếm toàn bộ cache.
- Đã kiểm tra quyền truy cập và cô lập tenant/ngữ cảnh người dùng: không dùng một `ABSENT` của tenant A để suy ra trạng thái tenant B.

Negative caching **không đồng nghĩa “cache mọi response 4xx”**. 401/403 hoặc lỗi proxy có thể không phản ánh trạng thái tồn tại của đối tượng; ngay cả 404 trả vì cố tình ẩn tài nguyên cũng cần xem xét phạm vi quyền.

## 8. Lỗi tải phải được tách khỏi dữ liệu rỗng

**Load failure** bao gồm timeout, lỗi kết nối, database hỏng, lỗi deserialize, giới hạn tốc độ, bug trong loader hoặc nguồn trả dữ liệu sai format.

### Anti-pattern: che lỗi bằng collection rỗng

```java
List<ProductDto> loadProducts(String category) {
    try {
        return repository.findByCategory(category);
    } catch (Exception ex) {
        return List.of(); // SAI: ngụy trang lỗi thành kết quả hợp lệ
    }
}
```

Nếu phương thức trên ở dưới `@Cacheable` hoặc trong loader của Caffeine, một lần timeout có thể làm `[]` bị cache, khiến người dùng thấy danh mục trống dù sản phẩm thực tế vẫn tồn tại.

### Xử lý rõ ràng hơn

```java
List<ProductDto> loadProducts(String category) {
    // [] là kết quả hợp lệ khi truy vấn thành công.
    // Exception được để tầng gọi xử lý theo chính sách lỗi.
    return repository.findByCategory(category);
}
```

Ứng dụng có thể **trả lỗi**, **retry có giới hạn** với timeout/backoff, hoặc **dùng dữ liệu cũ** trong điều kiện nghiệp vụ cho phép. Fallback dữ liệu cũ cần cơ chế lưu bản cũ riêng và giới hạn độ cũ; không mặc định entry đã hết TTL có thể đọc lại ở mọi cache.

Một số hệ thống chủ động cache lỗi chọn lọc để bảo vệ nguồn, nhưng phải định nghĩa trạng thái, TTL, phạm vi và hành vi riêng. Không biến lỗi thành `FOUND`, `ABSENT` hay `EMPTY`. Không cache stack trace hoặc thông điệp lỗi nội bộ như dữ liệu nghiệp vụ.

## 9. Biểu diễn trạng thái một cách tường minh

Có thể phân biệt hai tầng: **kết quả tra cache** và **kết quả nạp nguồn**.

```text
CacheLookup:
  MISS
  HIT(CachedOutcome)

CachedOutcome:
  FOUND(value)        // Giá trị hiện hữu; field bên trong có thể null
  EMPTY(value)        // Rỗng hợp lệ, nếu domain muốn theo dõi riêng
  PRESENT_NULL        // Giá trị null hợp lệ theo contract
  ABSENT              // Nguồn xác nhận đối tượng không có

LoadOutcome:
  SUCCESS(CachedOutcome)
  FAILURE(error)      // Lỗi tải; không ghi như dữ liệu hợp lệ
```

Trong nhiều API, `EMPTY` chỉ là `FOUND([])` nên không cần trạng thái riêng. Phân loại riêng khi TTL, thống kê hoặc nghiệp vụ có yêu cầu khác. Mục tiêu là giữ được ý nghĩa xuyên suốt chuỗi **truy vấn nguồn → encode → cache → decode → HTTP response**.

## 10. Caffeine: sentinel không-null cho kết quả không tồn tại

**Caffeine** lưu cache trong bộ nhớ tiến trình Java. Với `Cache<K,V>`, giá trị null không được lưu thành entry. `getIfPresent(key)` trả null khi không có mapping hợp lệ; `get(key, mappingFunction)` không lưu kết quả null. Nếu loader ném exception, Caffeine không lưu thành một kết quả thành công.

Ví dụ Java 17 trở lên với kiểu biểu diễn trạng thái:

```java
sealed interface ProductResult
        permits ProductResult.Found, ProductResult.Absent {
    record Found(ProductDto value) implements ProductResult {}
    record Absent() implements ProductResult {}
}

Cache<String, ProductResult> productCache = Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterWrite(Duration.ofMinutes(2))
    .recordStats()
    .build();

String key = "tenant:" + tenantId + ":product:" + productId;

ProductResult result = productCache.get(key, ignored ->
    repository.findByTenantAndId(tenantId, productId)
        .<ProductResult>map(ProductResult.Found::new)
        .orElseGet(ProductResult.Absent::new)
);

if (result instanceof ProductResult.Found found) {
    return found.value();
}
throw new ProductNotFoundException(productId); // ABSENT, không phải MISS
```

Hàm repository được giả định trả `Optional<ProductDto>` **khi truy vấn thành công**, và ném exception khi database lỗi. Vì vậy:

- `Found(product)` lưu một kết quả có dữ liệu.
- `Absent()` là **sentinel không-null**, đại diện not found và có thể cache.
- Lỗi repository ném ra ngoài, không bị biến thành `Absent`.
- Nếu entry hết TTL/eviction, lượt đọc sau miss và nạp lại.

**Giới hạn của ví dụ:** `Found` và `Absent` dùng chung TTL 2 phút để minh họa. Khi sản phẩm có thể vừa được tạo, nên cân nhắc TTL ngắn riêng cho `Absent` (cache riêng hoặc cấu hình `Expiry` theo giá trị) và invalidate ngay sau tạo mới. Cache Caffeine là cục bộ từng instance; invalidation tại một instance không tự xóa entry ở instance khác.

Với truy vấn trả danh sách, `List<ProductDto>` rỗng vẫn là dữ liệu hợp lệ để cache, miễn là kết quả không-null và truy vấn thành công. Không dùng `list.isEmpty()` làm điều kiện “miss”.

## 11. Redis: key thiếu khác với payload null và rỗng

Với key kiểu string của **Redis**, `GET` trả không có giá trị (*nil*, tùy client được ánh xạ thành null) khi **key không tồn tại**. Điều này khác key đang tồn tại với payload text `"null"`, `"[]"` hoặc chuỗi rỗng.

```redis
# Key chưa tồn tại: GET trả nil
GET cache:v1:tenant:acme:product:42

# Nguồn xác nhận không tồn tại: sentinel, TTL ngắn
SET cache:v1:tenant:acme:product:42 '{"kind":"ABSENT"}' EX 15

# Sản phẩm tồn tại với field null
SET cache:v1:tenant:acme:product:43 '{"kind":"FOUND","data":{"id":43,"description":null}}' EX 120

# Tìm kiếm thành công nhưng không có phần tử
SET cache:v1:tenant:acme:search:keyboards '{"kind":"FOUND","data":[]}' EX 60

# Trường hợp cả kết quả được định nghĩa là null hợp lệ
SET cache:v1:tenant:acme:optional-setting:theme '{"kind":"PRESENT_NULL"}' EX 30
```

Nếu serializer giải payload JSON `null` thành Java null, ứng dụng có nguy cơ nhầm nó với key chưa tồn tại. Một envelope có `kind` hoặc API tra cache kèm cờ “entry tồn tại” sẽ giữ được sự khác biệt.

```text
Key không tồn tại          -> MISS -> nạp nguồn
{"kind":"FOUND","data":[]} -> HIT  -> trả kết quả rỗng hợp lệ
{"kind":"ABSENT"}         -> HIT  -> trả not found
{"kind":"PRESENT_NULL"}   -> HIT  -> trả null nghiệp vụ
Redis timeout               -> CACHE ERROR -> xử lý theo chính sách lỗi
```

Lỗi kết nối Redis **không nên được ghi nhận như miss bình thường**. Ứng dụng có thể fallback đọc nguồn khi Redis không khả dụng, nhưng cần đo riêng cache error và số lượt tải nguồn tăng. Cập nhật nguồn phải đi kèm xóa/cập nhật các key liên quan; TTL của negative cache không bảo đảm thông tin “không tồn tại” đúng ngay sau khi tạo mới.

## 12. Spring Cache: annotation phụ thuộc nhà cung cấp cache

**Spring Cache** là lớp trừu tượng: `@Cacheable` tra cache, chạy phương thức khi miss, rồi dùng kết quả theo `CacheManager`/provider được cấu hình. Khả năng lưu null khác nhau giữa provider và adapter; không nên suy diễn rằng mọi backend xử lý null giống nhau.

```java
@Service
public class ProductQueryService {
    private final ProductRepository repository;

    public ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    // Chủ động không cache giá trị null.
    @Cacheable(cacheNames = "productDetails",
               key = "#p0 + ':' + #p1",
               unless = "#result == null")
    public ProductDto findOne(String tenantId, Long productId) {
        return repository.findByTenantAndId(tenantId, productId)
            .orElse(null);
    }

    // [] là kết quả hợp lệ, có thể được cache.
    @Cacheable(cacheNames = "productSearch",
               key = "#p0 + ':' + #p1")
    public List<ProductDto> findByCategory(String tenantId, String category) {
        return repository.findByCategory(tenantId, category);
    }
}
```

Ở phương thức đầu, `unless = "#result == null"` khiến null **không được lưu**; request sau có thể lại đi database nếu sản phẩm không tồn tại. Đây là hành vi đúng khi chưa chọn negative caching. Nếu muốn lưu “not found”, dùng kiểu kết quả `Found/Absent` rõ ràng. Ở phương thức thứ hai, `[]` được cache như list thông thường nếu provider lưu được kết quả trả về.

Một số adapter Spring Cache có sentinel nội bộ để biểu diễn null (ví dụ `NullValue`) khi cấu hình cho phép; điều đó không tự phân biệt timeout với not found. `Optional.empty()` cũng không phải sentinel âm đảm bảo giống nhau giữa mọi provider. Nếu phương thức ném exception trước khi trả kết quả, đường đi `@Cacheable` thông thường không ghi một giá trị thành công cho lần gọi đó.

Khi cập nhật dữ liệu, `@CacheEvict` hoặc cơ chế invalidation cần dùng đúng key và phối hợp với transaction **sau khi commit thành công** để tránh tái nạp dữ liệu chưa cập nhật. Cơ chế cache qua proxy của Spring cũng yêu cầu chú ý self-invocation vì lời gọi nội bộ có thể bỏ qua annotation.

## 13. Hệ quả với TTL, eviction, invalidation và cache stampede

### TTL phù hợp với ý nghĩa của từng giá trị

| Loại kết quả | Cân nhắc TTL/invalidation |
| --- | --- |
| `FOUND(product)` | Theo tần suất cập nhật; invalidate khi sửa/xóa. |
| `FOUND([])` | Có thể ngắn nếu danh sách đổi thường xuyên; invalidate khi dữ liệu mới khớp điều kiện lọc. |
| `ABSENT` | Thường ngắn; invalidate khi tạo đối tượng mới nếu cần thấy ngay. |
| `PRESENT_NULL` | Theo độ mới của kết quả null theo contract. |
| `FAILURE` | Mặc định không cache như dữ liệu; retry/fallback có chính sách riêng. |

Không có TTL chung phù hợp mọi hệ thống. TTL dài có thể làm tăng hit rate nhưng làm dữ liệu cũ tồn tại lâu hơn. Negative TTL quá dài sẽ khiến sản phẩm vừa được tạo tiếp tục trả “không tồn tại”.

### Eviction và invalidation vẫn tạo miss

Một entry `ABSENT` có TTL 15 giây có thể bị eviction sớm vì thiếu bộ nhớ. Một entry `FOUND([])` có thể bị invalidate khi thêm sản phẩm khớp bộ lọc. Khi entry mất đi, lần đọc tiếp theo phải **nạp lại và phân loại theo nguồn**, không suy ra trạng thái dữ liệu từ entry đã mất.

### Miss đồng thời có thể gây cache stampede

Nếu 500 request cùng tra một key vừa hết hạn, có thể phát sinh hàng trăm lần nạp nguồn nếu không phối hợp. Với một ID không tồn tại, chưa kịp lưu `ABSENT` thì nhiều request cũng có thể cùng query database. Các biện pháp gồm **single-flight per key**, giới hạn đồng thời, làm mới có kiểm soát và jitter TTL.

Caffeine `cache.get(key, mappingFunction)` hỗ trợ tính toán nguyên tử theo key trong **một instance**. Redis là kho dùng chung, nhưng hai lệnh `GET` và `SET` không tự bảo đảm chỉ một instance được nạp; muốn phối hợp nhiều instance cần cơ chế riêng. Nếu dùng khóa phân tán, cần timeout và chỉ chủ sở hữu mới giải phóng khóa.

## 14. Cache key phải phản ánh phạm vi dữ liệu

Ngay cả khi phân loại trạng thái chính xác, cache key sai vẫn gây trả dữ liệu sai.

```text
tenant:acme:product:42              # Của tenant acme
tenant:beta:product:42              # Không trộn với acme
tenant:acme:search:q=keyboard:vi    # Truy vấn có ngôn ngữ cụ thể
```

Nếu kết quả phụ thuộc quyền, currency, locale, phiên bản API hoặc tham số lọc, key và kiểm tra quyền phải bảo đảm cách ly đúng. `ABSENT` của tenant A không chứng minh cùng ID không có ở tenant B. Không gộp key chỉ để tăng hit rate khi các yêu cầu có ý nghĩa khác nhau.

Thay đổi schema serialization cũng phải được quản lý: ứng dụng cũ có thể không hiểu `FOUND`/`ABSENT` mới. Có thể version hóa key như `cache:v2:...` hoặc áp dụng quy trình chuyển đổi tương thích.

## 15. Quan sát vận hành: hit rate cao chưa chứng minh tính đúng đắn

Nếu 40% request tra các ID không tồn tại, cache `ABSENT` có thể làm hit rate tăng nhanh. Điều này giúp giảm query, nhưng không chứng minh sản phẩm mới được nhìn thấy đủ nhanh hay dữ liệu có thật vẫn được cache hiệu quả.

| Chỉ số | Mục đích |
| --- | --- |
| `cache_hit` / `cache_miss` | Đo mức tái sử dụng bản sao. |
| `hit_found` / `hit_empty` / `hit_absent` | Biết loại kết quả cache đang phục vụ. |
| `load_found` / `load_empty` / `load_absent` | Biết trạng thái nguồn sau nạp thành công. |
| `load_failure` và timeout | Nhận ra sự cố, tránh coi là dữ liệu rỗng. |
| Load latency, source QPS, p95/p99 | Đo độ trễ và tải nguồn được tiết kiệm. |
| Memory, eviction, kích thước value | Phát hiện negative key hay payload lớn chiếm chỗ. |
| Stale/not-found sai sau tạo mới | Đánh giá độ mới và invalidation. |

Nên gắn nhãn metric theo **cache name** và trạng thái, không gắn từng key/ID biến thiên lớn vì cardinality và rủi ro lộ thông tin.

## 16. Ma trận kiểm thử hành vi

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Cache trống, DB có sản phẩm | Miss → FOUND; lần sau hit, không nạp lại không cần thiết. |
| Cache trống, DB xác nhận không có | Miss → ABSENT nếu bật negative caching; lần sau trả 404 đúng từ cache. |
| Sản phẩm có `description = null` | Vẫn trả sản phẩm; không biến thành “not found”. |
| Tìm kiếm thành công trả `[]` | Lưu list rỗng; lần sau hit dù không có phần tử. |
| DB timeout lúc chưa có entry | Trả lỗi/fallback; không ghi `ABSENT`, `EMPTY` hay `PRESENT_NULL` giả. |
| Redis timeout khi tra cache | Ghi nhận cache error, xử lý fallback riêng; không đếm như miss thường. |
| Tạo sản phẩm sau khi cache `ABSENT` | Invalidate key hoặc TTL âm đủ ngắn; không giữ 404 quá giới hạn độ mới. |
| Thêm phần tử sau khi cache `[]` | Invalidate/cập nhật key truy vấn hoặc chờ TTL cho phép. |
| Entry bị eviction trước TTL | Lần đọc sau miss, nạp lại từ nguồn. |
| Nhiều request đồng thời cùng miss | Giới hạn số load, bảo vệ nguồn khỏi stampede. |

Nên thử trên cả **cold cache**, **warm cache**, lúc TTL hết, khi Redis mất kết nối và khi database lỗi. Đo kết quả thực thay vì chỉ giả định theo số lượng request.

## 17. Tự kiểm tra

**Tình huống A — danh sách trống hay hệ thống lỗi?** API đơn hàng trả `[]` nếu khách chưa có đơn. Database đôi khi timeout. Làm thế nào để người dùng không thấy “không có đơn” do lỗi nguồn?

*Gợi ý:* Chỉ tạo `FOUND([])` sau khi query thành công; timeout thành `FAILURE`, không ghi entry dữ liệu mới.

**Tình huống B — sản phẩm vừa tạo.** Lúc 10:00, ID 900 chưa tồn tại nên cache `ABSENT` 120 giây. Lúc 10:00:05, ID 900 được tạo. Vì sao lúc 10:01 người dùng vẫn có thể nhận 404? Cách sửa?

*Gợi ý:* Negative entry vẫn hit; invalidate key sau khi tạo/commit hoặc giảm TTL âm để đáp ứng giới hạn độ mới.

**Tình huống C — Caffeine trả null.** `cache.getIfPresent("x")` trả `null`. Có kết luận được loader đã chạy và trả null không?

*Gợi ý:* Không. Trong Caffeine, đó chỉ là dấu hiệu không có entry hợp lệ. Dùng sentinel nếu cần biểu diễn null nghiệp vụ.

**Tình huống D — Redis lưu chuỗi “null”.** Key đã `SET key "null"` nhưng thư viện giải JSON thành Java `null`. Làm sao giữ thông tin key tồn tại?

*Gợi ý:* Dùng envelope/sentinel rõ ràng hoặc kết quả cache lookup mang metadata tồn tại, không chỉ dựa trên value đã deserialize.

**Tình huống E — lỗi tải bị cache.** Phương thức Spring bắt lỗi database rồi trả `Collections.emptyList()` và được `@Cacheable`. Hậu quả? Cách sửa?

*Gợi ý:* Lỗi bị giữ như danh sách rỗng hợp lệ cho đến khi hết hạn/xóa; để exception nổi lên rồi xử lý theo chính sách failure.

## Tổng kết

Cache vừa nhanh vừa đúng khi ta phân biệt **không có bản sao (miss)**, **nguồn xác nhận không có đối tượng (absent)**, **null hợp lệ**, **dữ liệu rỗng hợp lệ** và **lỗi tải (failure)**. Caffeine cần sentinel không-null nếu muốn lưu absent/null; Redis cần quy ước payload tường minh để phân biệt key thiếu với dữ liệu null/rỗng; Spring Cache phụ thuộc provider và cách biểu diễn kết quả. Chỉ negative-cache kết quả đã xác nhận, không che lỗi bằng `null` hay `[]` và kiểm soát TTL/invalidation theo độ mới nghiệp vụ. Các khác biệt này giúp giảm tải nguồn, tránh cache stampede và nâng hit rate mà không đánh đổi tính đúng đắn.
