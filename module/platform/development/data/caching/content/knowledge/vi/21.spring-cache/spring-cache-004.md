# Dùng @CachePut khi phương thức vẫn phải được thực thi

## Mục tiêu học tập

Trong chương **Spring Cache** thuộc module **DATA_CACHING**, bài học này phân tích khi nào nên dùng `@CachePut` để **luôn thực thi logic nghiệp vụ rồi cập nhật cache bằng kết quả trả về**. Trọng tâm là phân biệt với `@Cacheable`, giữ khóa đọc/ghi nhất quán, hiểu ranh giới transaction và bảo đảm tính đúng đắn khi kết hợp **Caffeine, Redis, TTL, invalidation và cache phân tán**.

Sau bài học, bạn có thể:

- Giải thích chính xác vì sao `@CachePut` **không bỏ qua phương thức** ngay cả khi key đã có value trong cache.
- Chọn giữa `@Cacheable`, `@CachePut`, `@CacheEvict` và thao tác `Cache.put` trực tiếp theo từng luồng nghiệp vụ.
- Viết service có đường đọc `@Cacheable` và đường cập nhật `@CachePut` sử dụng **cùng cache name, cùng key**, trả về value đã được nguồn xác nhận.
- Hiểu `key`, `condition`, `unless`, `#result`, key sinh sau khi tạo entity và các khác biệt giữa cache key với method arguments.
- Nhận diện giới hạn **Spring AOP proxy**, self-invocation, khả năng intercept phương thức, exception và async method.
- Giải thích vì sao `@CachePut` **không tạo transaction nguyên tử** giữa database và Redis/Caffeine, cũng không tự bảo vệ khỏi kết quả cập nhật ngoài thứ tự.
- Thiết kế cập nhật cache sau commit, conditional publish theo `sourceVersion` hoặc invalidation an toàn khi yêu cầu tính mới cao.
- Tách cập nhật cache bản ghi với invalidation cache danh sách, trang, tìm kiếm và dữ liệu phái sinh.
- Kiểm thử invocation count, key alignment, cache value, rollback, cache failure, concurrency và nhiều instance; đo latency, hit rate và correctness.

## 1. Câu hỏi cốt lõi: đọc từ cache hay vẫn phải chạy nghiệp vụ?

Giả sử một API có hai chức năng:

- `GET /products/SKU-123`: chỉ cần **đọc** thông tin sản phẩm.
- `PATCH /products/SKU-123/price`: phải **ghi giá mới vào database**, kiểm tra phiên bản và trả snapshot mới.

Với phương thức đọc, nếu cache đang chứa snapshot hợp lệ, có thể tránh gọi repository. Với phương thức thay đổi giá, **không được bỏ qua update DB chỉ vì cache đã có key**.

```mermaid
flowchart LR
    A[GET product] --> B{Cache hit?}
    B -->|Có| C[Trả cached snapshot]
    B -->|Không| D[Thực thi method đọc nguồn]
    D --> E[Đưa kết quả vào cache]
    E --> C
    F[PATCH price] --> G[Luôn thực thi method cập nhật]
    G --> H{Update thành công?}
    H -->|Có| I[Trả snapshot mới]
    I --> J[CachePut cập nhật cache]
    H -->|Không| K[Không cache kết quả thành công giả]
```

Dùng:

- `@Cacheable` cho **read-through ở mức method**: có thể phục vụ từ cache và **không gọi method** trên cache hit.
- `@CachePut` cho **logic bắt buộc được thực thi**: sau khi có kết quả, cố cập nhật cache theo annotation.
- `@CacheEvict` khi value cũ **không còn hợp lệ** và nên bị loại để lần đọc tiếp theo nạp lại.
- `Cache.put(...)` hoặc adapter cache riêng khi cần giao thức thao tác phức tạp mà annotation không biểu diễn đủ.

**Thông điệp của bài:** `@CachePut` là công cụ phối hợp **method invocation và cache update**, không phải phép thay thế business write bằng cache write.

## 2. Bảng so sánh @Cacheable, @CachePut và @CacheEvict

| Annotation | Method có được gọi khi cache đã có key? | Tác động cache chính | Trường hợp thường dùng |
| --- | --- | --- | --- |
| `@Cacheable` | **Không**, nếu cache hit hợp lệ và interceptor thực sự chạy | Miss → gọi method → cache kết quả hợp lệ | Đọc dữ liệu |
| `@CachePut` | **Có**, khi method được gọi qua cơ chế cache interception | Sau khi method trả về → cập nhật value theo key/policy | Cập nhật hoặc chủ động làm mới value |
| `@CacheEvict` | Method vẫn chạy, trừ trường hợp exception/proxy khác ảnh hưởng theo logic của app | Xóa một key/toàn cache; mặc định thường sau khi method thành công | Xóa/đổi dữ liệu hoặc invalidation |
| `@Caching` | Tùy tổ hợp annotation con | Nhóm nhiều thao tác cache | Ghi detail + evict list |
| `@CacheConfig` | Không tự cache method | Cấu hình dùng chung như cache name | Giảm lặp annotation |

Một số ngoại lệ cần ghi rõ:

- `@CachePut` có `condition` không thỏa hoặc `unless` thỏa thì **method vẫn chạy** nhưng thao tác put có thể bị bỏ qua.
- Method ném exception thì thông thường không có kết quả thành công để đưa vào cache bằng `@CachePut`; không coi đây là cơ chế rollback toàn hệ thống.
- Cache interceptor có thể không chạy do **self-invocation, cấu hình proxy hoặc phương thức không phù hợp**. Khi đó phương thức vẫn chạy, nhưng **không có thao tác cache** từ annotation.
- `@CacheEvict(beforeInvocation = true)` có ngữ nghĩa xóa trước invocation; không được nhầm với behavior mặc định xóa sau khi method hoàn tất bình thường.
- Khi provider/backend gặp lỗi, kết quả phụ thuộc `CacheErrorHandler` và cấu hình ứng dụng; không mặc định cache write luôn thành công.

### 2.1. Một đối chiếu tối giản

```java
@Cacheable(cacheNames = "productById", key = "#p0")
public ProductView read(String id) {
    return repository.findView(id);
}

@CachePut(cacheNames = "productById", key = "#p0")
public ProductView refresh(String id) {
    return repository.findView(id);
}
```

Nếu `productById["SKU-123"]` đã có dữ liệu:

- Gọi `read("SKU-123")` qua Spring proxy: có thể trả cache hit **không chạy `repository.findView`**.
- Gọi `refresh("SKU-123")` qua Spring proxy: vẫn chạy `repository.findView`, và dùng kết quả để ghi cache.
- Nếu `refresh` trả phiên bản cũ do đọc replica trễ, `@CachePut` không tự kiểm tra version và có thể ghi lùi.

## 3. @CachePut hoạt động theo thứ tự nào?

Với lời gọi được Spring cache interceptor xử lý, luồng khái quát:

```text
Caller
  |
  v
Spring AOP cache interceptor
  |
  v
Evaluate điều kiện có thể áp dụng theo contract
  |
  v
Method luôn thực thi (business logic/repository)
  |
  +-- throw exception -> không có result thành công để cache put
  |
  +-- return result
         |
         v
    Xác định key, điều kiện put/unless và CacheManager
         |
         v
    Cache.put(key, result) nếu thao tác được áp dụng
         |
         v
    Trả result về caller
```

Thứ tự chi tiết biểu thức và phối hợp với advice khác, đặc biệt `@Transactional`, phụ thuộc Spring version/cấu hình. Sơ đồ là **mô hình ngữ nghĩa**, không phải cam kết mọi cache operation được thực hiện **sau database commit**.

### 3.1. Phương thức vẫn chạy dù không tồn tại cache entry

Giả sử cache đang trống:

```text
updatePrice("SKU-123", 1090000)
 -> database UPDATE thật
 -> trả ProductView
 -> cache.put("SKU-123", ProductView mới)
```

Giả sử cache đã có value:

```text
updatePrice("SKU-123", 1190000)
 -> database UPDATE thật
 -> trả ProductView
 -> cache.put("SKU-123", ProductView mới, thay value cũ)
```

Trong cả hai tình huống, **business update phải được thực thi**. Đừng dùng `@Cacheable` cho phương thức ghi vì một cache hit có thể khiến DB update **không chạy**.

### 3.2. Thao tác put dùng giá trị trả về, không tự đọc database

`@CachePut` không tự gọi lại repository để có dữ liệu mới nhất. Nó lấy **result của method** theo hợp đồng annotation.

Vì vậy method cập nhật nên trả:

- Snapshot/DTO đã xác nhận được lưu thành công.
- Có đủ các field mà phương thức đọc cần dùng.
- Có `sourceVersion`/timestamp nếu hệ thống cần kiểm tra thứ tự và độ mới.
- Không chứa lazy object graph hoặc session-bound reference khó serialize.
- Đúng phạm vi tenant/locale/currency của cache key.

Nếu method chỉ trả boolean `true`, `@CachePut` sẽ có nguy cơ đưa **boolean** vào cache vốn kỳ vọng `ProductView`. Nếu method trả `void`, không có snapshot có ý nghĩa để dùng làm giá trị cache.

## 4. Ví dụ chuẩn: cập nhật giá và cache lại snapshot đã lưu

Giả định Java 17+, Spring Cache đã được bật, lớp repository có phương thức cập nhật và trả **snapshot đã được xác nhận bởi nguồn**. Các kiểu `ProductRepository`, `ProductView` là ví dụ ứng dụng, không phải API sẵn có của Spring.

```java
public record ProductView(
        String id,
        long priceMinor,
        String currency,
        long sourceVersion
) {}
```

Service:

```java
import org.springframework.cache.annotation.CachePut;
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class ProductService {
    private final ProductRepository repository;

    public ProductService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productById",
        key = "#p0",
        unless = "#result == null"
    )
    public ProductView getById(String id) {
        return repository.findView(id);
    }

    @CachePut(
        cacheNames = "productById",
        key = "#p0",
        unless = "#result == null"
    )
    public ProductView updatePrice(
            String id, long newPriceMinor, long expectedVersion) {

        return repository.changePriceAndReturnSnapshot(
                id, newPriceMinor, expectedVersion);
    }
}
```

Ở đây:

1. `getById(id)` cache theo key `id`.
2. `updatePrice(id, ...)` **luôn chạy** `changePriceAndReturnSnapshot` khi gọi qua proxy.
3. Nếu repository cập nhật thành công và trả `ProductView`, annotation cập nhật **cùng key `id`**.
4. Nếu repository ném exception do version conflict, method không có result thành công và không put snapshot mới từ call đó.
5. `unless="#result == null"` ngăn lưu value null cho cấu hình này; nó không chuyển lỗi nguồn thành NOT_FOUND và không dừng method.
6. Giá trị từ repository phải là **snapshot mới được nguồn xác nhận**, không đơn giản `new ProductView(id,newPrice,... )` ghép từ request trước khi transaction thành công.

### 4.1. Vì sao dùng `#p0`?

`#p0` tham chiếu **tham số thứ nhất** trong Spring Expression Language (*SpEL*). Dùng nó tránh phụ thuộc vào việc tên parameter `id` có được lưu trong bytecode để reflection hay không. Nếu dự án bật metadata tên tham số phù hợp, `#id` cũng là cách viết dễ đọc.

Điểm quan trọng nhất: **cả read và update phải dùng cùng identity**. Trong ví dụ này, `#p0` luôn là product ID; `newPriceMinor` và `expectedVersion` **không** được đưa vào cache key của snapshot theo product ID.

### 4.2. Đây không phải transaction DB + cache nguyên tử

Mã trên chỉ minh họa semantics `@CachePut`. Nếu DB commit thất bại **sau** khi cache đã put, hoặc cache put thất bại **sau** DB commit, có thể xảy ra sai lệch. Phần 11–14 sẽ trình bày các phương án giảm rủi ro.

## 5. Sai lầm đặc biệt nguy hiểm: key đọc và key ghi không giống nhau

Nếu bỏ `key` tường minh:

```java
@Cacheable("productById")
public ProductView getById(String id) { ... }

@CachePut("productById")
public ProductView updatePrice(
        String id, long newPriceMinor, long expectedVersion) { ... }
```

Với key generator mặc định thường gặp:

- `getById("SKU-123")` tạo key từ một tham số `"SKU-123"`.
- `updatePrice("SKU-123",1090000,42)` tạo key từ **tất cả ba tham số**, có thể là một `SimpleKey` gồm ba giá trị.

Như vậy `updatePrice` có thể ghi **một cache entry khác**, trong khi `getById` vẫn hit value cũ ở key `"SKU-123"`.

**Đây là lỗi khiến đội ngũ tưởng `@CachePut` đã làm mới cache nhưng người dùng tiếp tục thấy dữ liệu cũ.**

### 5.1. Quy tắc alignment

Mỗi cache name cần có **key contract duy nhất**:

```text
Cache name: productById
Logical key: canonical product ID
Read key:   canonical product ID
Write key:  canonical product ID
Evict key:  canonical product ID
```

Nếu tenant có thể có cùng SKU, key phải chứa tenant:

```text
productByTenantAndSku(tenantId, sku)
 -> tenantId + ":" + sku, có escaping/validation
```

Dùng chung một `KeyGenerator` hoặc hàm tạo key chuẩn hóa cho các luồng đọc/ghi/xóa. Không sử dụng raw user input có delimiter không kiểm soát để tạo key.

### 5.2. Golden tests cho key

Kiểm tra các trường hợp:

- `getById("SKU-123")` và `updatePrice("SKU-123",...)` chạm đúng một entry.
- Hai tenant khác nhau có SKU giống nhau không chia sẻ key.
- Một locale/currency/permission scope khác nếu ảnh hưởng response tạo key khác.
- Entity ID phân biệt hoa/thường được bảo toàn theo nguồn.
- Không đưa raw token/email vào key/log.
- Rollout key schema mới có quy trình migration/invalidation, không để pod cũ/new dùng lẫn.

## 6. @CachePut với key sinh ra sau khi tạo bản ghi

Với lệnh `createProduct(...)`, ID có thể chỉ xuất hiện sau khi insert. Khi đó không thể luôn lấy key từ input arguments.

Spring hỗ trợ truy cập `#result` trong **key expression của `@CachePut`**, vì phương thức đã thực thi và có kết quả.

Ví dụ (method được định nghĩa để **luôn trả ProductView không-null hoặc throw**):

```java
@CachePut(
    cacheNames = "productById",
    key = "#result.id()"
)
public ProductView createProduct(CreateProductCommand command) {
    return repository.insertAndReturnSnapshot(command);
}
```

`ProductView` là Java record có phương thức `id()`. Trong một DTO JavaBean thông thường, có thể dùng property accessor phù hợp, ví dụ `#result.id` nếu bean có `getId()`.

**Điều kiện bắt buộc:**

- Method thành công phải có result không-null; nếu `#result` null thì key expression `#result.id()` có thể lỗi.
- ID/result phải được nguồn xác nhận sau khi insert.
- Nếu entity tạo ra làm thay đổi danh sách/search, còn cần invalidation các cache phụ thuộc.
- Cache write sau create không tạo transaction nguyên tử với DB.
- Nếu bản ghi vừa tạo có quyền/tenant khác, key cần scope đầy đủ, không chỉ `id`.

### 6.1. Không dùng `#result` như nhau ở mọi thuộc tính

- `@CachePut.key` có thể tham chiếu `#result` theo ngữ nghĩa riêng của annotation.
- `unless` kiểm tra sau khi có result, có thể dùng `#result` để bỏ put.
- `condition` thường dựa vào thông tin có sẵn trước khi xử lý kết quả; **không thiết kế nó dựa vào `#result`**.

Hãy kiểm tra tài liệu Spring Cache của phiên bản dùng trong dự án khi viết SpEL phức tạp hoặc dùng reactive/async return values.

## 7. @CachePut.condition và @CachePut.unless khác nhau

Cả hai đều có thể giới hạn **thao tác cache**, nhưng **không có nghĩa skip business method** như cache hit của `@Cacheable`.

Ví dụ:

```java
@CachePut(
    cacheNames = "productById",
    key = "#p0",
    condition = "#p1 >= 0",
    unless = "#result == null"
)
public ProductView updatePrice(
        String productId, long newPriceMinor, long expectedVersion) {
    return repository.changePriceAndReturnSnapshot(
            productId, newPriceMinor, expectedVersion);
}
```

- `condition`: điều kiện để operation cache có thể áp dụng, dùng arguments/context phù hợp.
- `unless`: chặn việc đưa kết quả vào cache **sau khi method trả về** khi biểu thức true.
- `condition=false` vẫn **không bỏ qua business method**.
- `unless=true` vẫn **không đảo ngược DB update**.
- Validation dữ liệu nghiệp vụ **phải ở service/domain layer**, không chỉ trong condition của annotation.

**Lưu ý về ví dụ:** điều kiện `newPriceMinor >= 0` ở đây là minh họa cú pháp SpEL, **không phải cơ chế validation giá đáng tin**. Repository/domain vẫn phải tự từ chối giá không hợp lệ. Không dùng một điều kiện cache để bảo vệ một lệnh ghi database.

### 7.1. Skip cache update khi kết quả không phù hợp

Một số phương thức trả value có trạng thái `DRAFT`, `PENDING` hoặc chứa dữ liệu nhạy cảm không nên cache:

```java
@CachePut(
    cacheNames = "productById",
    key = "#p0",
    unless = "#result == null || #result.sourceVersion() <= 0"
)
public ProductView refreshFromAuthoritativeSource(String id) {
    return repository.findAuthoritativeSnapshot(id);
}
```

Trong ví dụ, `ProductView` là record đã có `sourceVersion()` và hợp đồng giả định **phiên bản nguồn hợp lệ phải lớn hơn 0**. Nếu hệ thống cho phép version 0, phải thay điều kiện bằng quy tắc hợp lệ của chính nguồn. `unless` chỉ điều khiển cache put; nó không thay thế việc xác thực sourceVersion, TTL/deadline và sự thành công của nghiệp vụ trong service.

### 7.2. “Không cache null” không có nghĩa “đã xử lý miss an toàn”

Nếu update method trả null do timeout, `unless="#result == null"` có thể tránh lưu null, nhưng HTTP handler vẫn phải xử lý sự cố đúng. Không biến null từ mọi loại lỗi thành NOT_FOUND. Với negative caching, dùng wrapper có trạng thái rõ và TTL khác.

## 8. @CachePut dùng cho “force refresh” khi vẫn muốn chạy đọc nguồn

Không phải phương thức nào có `@CachePut` cũng cập nhật DB. Một ví dụ hợp lệ là **phương thức chủ động làm mới cache bằng cách đọc lại nguồn**:

```java
@CachePut(
    cacheNames = "productById",
    key = "#p0",
    unless = "#result == null"
)
public ProductView forceReload(String id) {
    return repository.readFromAuthoritativePrimary(id);
}
```

Khi caller yêu cầu `forceReload("SKU-123")`, method **phải chạy** để đọc lại nguồn. Nếu gắn `@Cacheable` cho cùng method, cache hit có thể khiến lời gọi repository không xảy ra và “force” trở nên vô nghĩa.

### 8.1. Force reload không đồng nghĩa data chắc chắn mới hơn

Nếu nguồn đọc:

- Replica đang lag.
- Search index chưa cập nhật.
- API downstream có cache stale.
- Phân đoạn dữ liệu đọc không nằm trong cùng snapshot.
- Một phiên bản cũ hoàn tất muộn hơn phiên bản mới.

thì việc gọi lại method **không chứng minh** result mới hơn entry đã có. Nếu cần bảo đảm monotonic version, phải so `sourceVersion` trước khi publish hoặc đọc từ nguồn theo consistency requirement phù hợp.

### 8.2. Không force refresh mọi request chỉ vì có @CachePut

Nếu mọi request đều gọi `forceReload`:

- Cache hit không giúp tránh thực thi repository/nguồn.
- Bạn vẫn tốn serialize và put vào cache.
- Có thể giảm lợi ích latency/tải nguồn hoặc tăng write churn.
- Hit rate của đường `@Cacheable` không nói được chi phí force refresh path.

Dùng `@CachePut` trên luồng **thật sự cần thực thi method**, không thay `@Cacheable` cho read-heavy API một cách máy móc.

## 9. Có nên đặt @CachePut và @Cacheable trên cùng một method?

Thông thường **không nên**:

```java
@Cacheable(cacheNames = "productById", key = "#p0")
@CachePut(cacheNames = "productById", key = "#p0")
public ProductView find(String id) {
    return repository.findView(id);
}
```

Hai annotation có ý định khác nhau:

- `@Cacheable` muốn bỏ qua method trên hit.
- `@CachePut` muốn method chạy và ghi lại value.

Spring Cache documentation không khuyến khích kết hợp kiểu này trên cùng method, trừ khi điều kiện được thiết kế để các trường hợp không xung đột và có thể kiểm tra trước. **Không trông chờ `unless` trên result để hòa giải**, vì quyết định `@Cacheable` có thể phải xảy ra **trước** khi method chạy.

Thay bằng hai phương thức rõ ý nghĩa:

```java
@Cacheable(cacheNames = "productById", key = "#p0")
public ProductView getById(String id) { ... }

@CachePut(cacheNames = "productById", key = "#p0")
public ProductView forceReload(String id) { ... }
```

Phân tách này giúp contract, tracing, testing và phân quyền rõ hơn.

## 10. Spring AOP proxy: vì sao annotation có thể không chạy?

Spring Cache thường dựa trên **AOP proxy** để intercept method calls. Khi một method annotated được gọi qua Spring-managed proxy, interceptor mới có cơ hội xử lý cache.

### 10.1. Self-invocation

```java
@Service
public class ProductService {
    @CachePut(cacheNames = "productById", key = "#p0")
    public ProductView refresh(String id) {
        return repository.findView(id);
    }

    public ProductView refreshFromInside(String id) {
        return this.refresh(id);
    }
}
```

Ở chế độ proxy phổ biến, `this.refresh(id)` gọi nội bộ cùng object nên **bỏ qua proxy**. Method `refresh` vẫn thực thi, nhưng annotation `@CachePut` có thể **không được áp dụng**.

Hậu quả rất dễ gây nhầm: business update chạy, HTTP trả kết quả đúng, nhưng cache cũ vẫn còn.

### 10.2. Hướng xử lý

- Di chuyển hành vi annotated sang **bean khác** và gọi qua dependency do Spring inject.
- Hoặc dùng một cache adapter rõ ràng trong application service thay vì dựa vào annotation cho orchestration phức tạp.
- Viết integration test gọi bean từ **ApplicationContext** và kiểm tra cache thật.
- Hiểu cấu hình interception (proxy-based so với AspectJ weaving) trước khi kết luận mọi self-call đều không được intercept.

### 10.3. Những hạn chế khác

- Method không được Spring quản lý (object tạo bằng `new`) không đi qua proxy.
- `private` method và một số trường hợp `final`/non-overridable methods có thể không được intercept bằng proxy cấu hình đang dùng.
- Annotation trên interface hay implementation có thể được nhận diện khác tùy proxy type và cấu hình.
- `@EnableCaching` và `CacheManager` cần được cấu hình đúng.
- Nếu trong ứng dụng có nhiều `CacheManager`, phải xác định manager nào được dùng cho cache name.
- Annotation hoạt động với kết quả reactive/`CompletableFuture` có semantics phụ thuộc Spring/provider version; không suy rằng Future object, resolved value và timing cache là như nhau ở mọi phiên bản.

**Kiểm thử thực tế quan trọng hơn việc chỉ thấy annotation trong source.**

## 11. @CachePut không tạo transaction nguyên tử giữa database và cache

Một phương thức cập nhật sản phẩm thường làm hai việc:

```text
Database: UPDATE product SET price=...
Cache:    PUT productById[SKU-123] = freshSnapshot
```

Database và Caffeine/Redis không nằm trong **một transaction ACID duy nhất** do `@CachePut` tạo ra.

Ngay cả với:

```java
@Transactional
@CachePut(cacheNames = "productById", key = "#p0")
public ProductView updatePrice(String id, long priceMinor) {
    return repository.updatePrice(id, priceMinor);
}
```

**Không được kết luận** cache PUT chắc chắn xảy ra **sau khi database commit thành công**. Thứ tự các Spring advice (caching, transaction), transaction-aware cache wrapper và cấu hình của dự án quyết định thời điểm cache operation được áp dụng.

### 11.1. Các tình huống sai lệch

| Trường hợp | Database | Cache | Hậu quả |
| --- | --- | --- | --- |
| DB thành công, cache put thất bại | Đã cập nhật | Có thể còn value cũ | Reader hit dữ liệu stale |
| Cache put xảy ra trước commit, DB rollback | Không lưu update | Chứa value chưa được commit | Reader nhận dữ liệu chưa hợp lệ |
| DB commit xong, process crash trước put | Đã cập nhật | Chưa có bản mới | Cache stale hoặc miss |
| Cache put thành công, message invalidation tới sau | Đã cập nhật | Một số pod vẫn có v cũ | L1/L2 không nhất quán |
| Hai cập nhật cùng key hoàn tất ngoài thứ tự | v43 cuối ở DB | Cache có thể bị put v42 cuối cùng | Version regression |
| Cache put cập nhật detail, list vẫn cũ | Đã cập nhật | Detail mới, list stale | Kết quả tìm kiếm/danh sách không đồng nhất |

Không phải tất cả đều xảy ra ở mọi ứng dụng, nhưng **`@CachePut` không tự loại trừ các trạng thái này**.

### 11.2. Đâu là hợp đồng được bảo đảm?

`@CachePut` bảo đảm về mặt annotation: khi operation được áp dụng trên một invocation hoàn tất phù hợp, Spring yêu cầu backend cache thực hiện put với key/result tương ứng.

Nó **không bảo đảm**:

- Put được durable qua process crash.
- Redis cluster đã đồng bộ mọi replica.
- Caffeine ở mọi JVM cùng đổi.
- Đã commit database trước hoặc đồng thời.
- Không có stale refill từ loader cũ.
- List/search cache đã invalidated.
- Giao dịch có read-after-write/linearizable consistency.

## 12. TransactionAwareCacheManagerProxy: có thể hoãn put tới after-commit

Spring có `TransactionAwareCacheManagerProxy` để bọc `CacheManager` và điều chỉnh một số cache operations theo transaction đồng bộ hiện hành. Với các operation được hỗ trợ, `put` có thể được **hoãn tới giai đoạn sau khi transaction commit thành công** thay vì ghi ngay.

Ví dụ cấu hình khái niệm với Caffeine:

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import org.springframework.cache.CacheManager;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.cache.transaction.TransactionAwareCacheManagerProxy;
import org.springframework.context.annotation.Bean;
import java.time.Duration;

@Bean
CacheManager cacheManager() {
    CaffeineCacheManager delegate = new CaffeineCacheManager(
            "productById");

    delegate.setCaffeine(Caffeine.newBuilder()
            .maximumSize(20_000)
            .expireAfterWrite(Duration.ofMinutes(3)));

    return new TransactionAwareCacheManagerProxy(delegate);
}
```

**Đây là một lựa chọn cấu hình, không phải giao thức phân tán.**

### 12.1. Lợi ích

- Giảm khả năng `put` từ business method được thực hiện **trước khi transaction chứa nó commit** khi thao tác cache đúng loại và cơ chế transaction synchronization đang hoạt động.
- Nếu transaction rollback, operation được defer tương ứng có thể không được áp dụng.
- Hữu ích khi muốn bảo đảm cơ bản “không cache kết quả của transaction đã rollback” cho phương thức cập nhật.

### 12.2. Giới hạn phải hiểu

- Nếu không có transaction đồng bộ đang hoạt động ở thời điểm operation được gọi, cache có thể put ngay.
- Không có một transaction ACID xuyên DB và Redis: DB có thể commit, rồi cache put thất bại.
- Process có thể crash giữa commit và cache callback; không có durable retry mặc định.
- Các operation như `putIfAbsent` hoặc invalidation tức thì có ngữ nghĩa khác nhau tùy API; không suy rằng mọi operation đều được defer giống `put`.
- Nếu một bean khác dùng `CacheManager` chưa bọc hoặc ghi Redis trực tiếp, đường đó có thể vượt chính sách.
- Với backend Redis, transaction support của Spring Data Redis/`RedisCacheManager` và transaction-aware wrapper là những vấn đề cấu hình cần kiểm tra riêng, không đánh đồng.

**Kết luận:** after-commit giúp giảm một class race, nhưng vẫn không bảo đảm cache đã được cập nhật thành công cuối cùng sau mỗi commit.

## 13. @TransactionalEventListener và transactional outbox

Một cách khác là tách **ghi nghiệp vụ** khỏi **cache publication**:

```text
Transaction DB:
    update Product v42
    lưu outbox event ProductChanged(v42)
    COMMIT

Event consumer / after-commit handler:
    invalidate productById[SKU-123]
    (hoặc conditional put snapshot v42)
```

### 13.1. Event listener chạy sau commit

```java
import org.springframework.context.event.EventListener;
import org.springframework.transaction.event.TransactionalEventListener;
import org.springframework.transaction.event.TransactionPhase;

@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
public void onProductChanged(ProductChanged event) {
    cacheInvalidationService.invalidateProduct(event.productId());
}
```

`ProductChanged` và `cacheInvalidationService` là kiểu/service giả định; phải được cung cấp bởi ứng dụng. Handler này có thể giảm việc invalidation quá sớm trong cùng process khi transaction rollback.

**Nhưng listener chạy trong process không phải event bus durable.** Nếu process crash sau commit trước khi event được xử lý, việc cập nhật cache có thể mất. Không coi `@TransactionalEventListener` tự tương đương transactional outbox.

### 13.2. Durable outbox

Với yêu cầu đồng bộ cross-service/cross-pod đáng tin cậy:

1. Ghi thay đổi sản phẩm và outbox event **trong cùng DB transaction**.
2. Một dispatcher/CDC đọc outbox sau commit, gửi event ra broker.
3. Consumer xử lý **idempotent**, có retry/backoff, dead-letter/observability.
4. Caffeine L1 và Redis L2 được invalidated hoặc cập nhật theo version/generation phù hợp.
5. Reader có kiểm tra freshness hoặc source-version nếu cần consistency mạnh hơn eventual invalidation.

**Không bắt buộc mọi dự án phải dùng outbox.** Nếu TTL ngắn và eventual consistency được chấp nhận, simple invalidation hoặc cache-aside có thể đủ. Outbox là lựa chọn khi cam kết nghiệp vụ và kiến trúc phân tán đòi độ tin cậy cao hơn.

## 14. Hai cập nhật cùng key đến sai thứ tự: @CachePut không chống ghi lùi

Giả sử DB dùng optimistic locking và sản phẩm có `sourceVersion` tăng dần:

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant DB as Database
    participant C as Cache
    A->>DB: Update product thành v42
    DB-->>A: Trả Product v42
    Note over A: Thread A chậm trước cache put
    B->>DB: Update product thành v43
    DB-->>B: Trả Product v43
    B->>C: CachePut v43
    A->>C: CachePut v42 đến muộn
    Note over C: Cache còn v42 nếu put không so version
```

**`@CachePut` mặc định là put theo key/result, không có so sánh `sourceVersion` một cách nguyên tử** với giá trị hiện hành.

### 14.1. Giải pháp theo mức độ yêu cầu

- Nếu hệ thống chấp nhận **eventual consistency ngắn**: dùng `@CacheEvict` thay vì chủ động put snapshot; mỗi read sau invalidation nạp lại từ nguồn.
- Nếu cần cache giữ version **không lùi**: dùng cache adapter hỗ trợ **conditional publish theo version**. Với Caffeine, phải xử lý cập nhật nguyên tử trên entry thích hợp; với Redis, dùng Lua/transaction phù hợp cùng slot để so version rồi ghi.
- Nếu key có thể bị DEL/evict: version nằm **chỉ trong entry đã mất** không đủ chặn stale refill; cân nhắc generation/tombstone/watermark đáng tin hoặc đọc lại nguồn.
- Nếu có nhiều tenant/locale: version compare phải cùng entity và scope; không so ngẫu nhiên version của hai nguồn độc lập.

### 14.2. Khi nào nên tránh @CachePut?

Khi luồng update cần:

- Compare-and-swap theo `sourceVersion`.
- Atomic update đồng thời payload, metadata và TTL.
- Fencing token, generation hay điều phối nhiều key.
- Bảo đảm tránh resurrection sau DELETE/RESTORE.
- Tránh overwriting state từ refresh/replica cũ.
- Phát invalidation tới nhiều tier và dịch vụ có thể mất sự kiện.

Khi đó annotation đơn giản không đủ. Dùng một **cache publication service** gọi adapter với logic conditional write, hoặc cache-aside với invalidate và reconciliation.

## 15. @CachePut không thay thế @CacheEvict cho list, page, search

Khi cập nhật giá một sản phẩm, những cache phụ thuộc có thể bao gồm:

```text
productById[SKU-123]              <- detail
productList[category=keyboard]    <- danh sách
searchResult[filter=price_range]  <- kết quả tìm kiếm
topProducts[category=keyboard]    <- ranking
priceSummary[category=keyboard]   <- aggregate
```

`@CachePut(cacheNames="productById", key="#p0")` chỉ tác động vào **cache name và key mà nó khai báo**. Nó **không tự suy ra** các kết quả list/search/phụ thuộc cần invalidation.

### 15.1. Dùng @Caching khi phạm vi đơn giản

```java
import org.springframework.cache.annotation.CachePut;
import org.springframework.cache.annotation.CacheEvict;
import org.springframework.cache.annotation.Caching;

@Caching(
    put = {
        @CachePut(
            cacheNames = "productById",
            key = "#p0",
            unless = "#result == null")
    },
    evict = {
        @CacheEvict(
            cacheNames = "productList",
            allEntries = true)
    }
)
public ProductView updatePrice(String id, long newPriceMinor) {
    return repository.updatePrice(id, newPriceMinor);
}
```

Luồng này **có thể** cập nhật detail và xóa toàn bộ cache `productList` sau method. Nhưng cần lưu ý:

- Đây không phải một transaction atomic giữa hai cache.
- Thứ tự các operations con không nên được dùng làm bảo đảm nghiệp vụ mạnh khi không có giao thức riêng.
- `allEntries=true` trên cache list có thể tạo **đợt cache lạnh lớn**; cần đo và chỉ dùng khi hợp đồng cho phép.
- Search/ranking/category khác không tự được evict nếu chưa khai báo.
- Update ngoài process/bean này vẫn có thể bỏ qua annotation.

### 15.2. Khi dữ liệu phụ thuộc nhiều và phân tán

Với search result nhiều filter/page, invalidation bằng `allEntries=true` trên Redis chung có thể cực đắt hoặc gây stampede. Xem xét:

- Domain event với old/new category và các dependency có liên quan.
- Cache group generation/versioned query keys.
- Outbox event + idempotent consumer.
- TTL theo freshness budget.
- Prewarm key nóng và origin rate limit.

Đừng thêm một loạt `@CacheEvict(allEntries=true)` chỉ để “cho chắc” khi chưa tính tác động tới hit rate và origin QPS.

## 16. Redis và Caffeine: @CachePut tác động tới tầng nào?

Trong ứng dụng có hai tầng:

```text
                 +-----------------------+
Client -> Pod A ->| Caffeine L1 (Pod A)   |
                 +-----------------------+
                            |
                         Redis L2
                            |
                         Database
```

Một `@CachePut` dùng `CaffeineCacheManager` sẽ cập nhật **cache object trong JVM của pod đang chạy method**. Nó **không tự update Caffeine của Pod B, Pod C...** và không tự update Redis.

Một `@CachePut` dùng `RedisCacheManager` sẽ ghi cache Redis theo manager, nhưng Caffeine L1 trên các pod **không tự mất entry**.

**Đừng suy rằng thêm nhiều cache name vào annotation sẽ tự tạo một hệ thống L1 → L2 có protocol nhất quán.** Spring Cache abstraction phải được kết hợp với một adapter/composite cache quản lý rõ read order, write/invalidation propagation và failure semantics.

### 16.1. Những trường hợp đa tầng cần kiểm tra

| Tình huống | Điều có thể xảy ra | Biện pháp |
| --- | --- | --- |
| Pod A update Caffeine L1, Pod B chưa nhận event | Pod B vẫn trả value cũ | Event invalidation L1, TTL bảo thủ |
| Redis L2 được put v42, L1 vẫn v41 | L1 hit che mất L2 mới | Version/generation hoặc invalidate L1 |
| Pod A update L1, Redis L2 v41 | Pod B miss L1 lấy Redis cũ | Publish/invalidate L2 có thứ tự |
| Redis PUT fail sau DB commit | Một số reader còn stale | Retry/reconciliation/TTL, quan sát errors |
| Redis L2 được populate từ replica lag | Version mới có thể bị ghi lùi | Source-version conditional publish |
| Một pod restart, Caffeine L1 lạnh | Redis L2 chịu tải tăng | Theo dõi L2 QPS, origin limiter |
| @CachePut chạy trên method tự gọi nội bộ | Cache update bị bỏ qua | External proxy invocation hoặc explicit adapter |

### 16.2. TTL và việc ghi lại cache

Một `@CachePut` thường làm entry mới được tạo hoặc thay thế trong cache; TTL/expiry theo provider được áp theo **lần ghi cache**, không tự xét tuổi dữ liệu nguồn.

Nếu result có `validUntil` của nguồn và chỉ còn 30 giây, put vào Redis/Caffeine với fixed TTL 5 phút có thể làm **kéo dài thời gian trả dữ liệu stale**.

Với hard freshness:

- Mang `sourceVersion` và `validUntil` đi cùng snapshot.
- Đặt **remaining TTL** khi ghi vào Redis/Caffeine.
- Nếu provider/annotation không hỗ trợ dynamic TTL theo result, dùng adapter hoặc cơ chế expiry per-entry.
- Không phục vụ value đã vượt deadline dù cache vẫn trả hit theo storage TTL.

## 17. Cache error: DB đã ghi xong nhưng put thất bại

Khi cache là optimization, backend có thể không sẵn sàng. Ví dụ:

```text
PATCH price
 -> DB commit v42 thành công
 -> Redis SET timeout
 -> Method/business operation đã thành công
```

Hệ thống phải chọn chính sách:

- **Fail open** đối với cache write không quan trọng: giữ business success, ghi telemetry và enqueue repair/invalidation khi thích hợp.
- **Fail closed** nếu cache thực sự tham gia bảo đảm nghiệp vụ (thường gợi ý rằng dữ liệu đó không còn là cache thuần túy).
- **Retry** có điều kiện, tránh ghi lùi (cần version/fencing).
- **Fallback** đọc trực tiếp nguồn ở những đường read quan trọng khi cache consistency không chắc chắn.

### 17.1. CacheErrorHandler

Spring Cache có `CacheErrorHandler` để xử lý các lỗi trong cache operations. Một custom handler có thể thay đổi cách exception được đưa ra cho caller.

**Không tự động nuốt mọi exception**:

- Nếu Redis PUT lỗi nhưng handler im lặng, caller tưởng mọi thứ ổn; cần metric và remediation.
- Nếu Redis GET lỗi, tùy chính sách có thể fallback nguồn; không gọi error thành cache miss trong metrics.
- Nếu cache chứa dữ liệu quyền/nghiệp vụ có consistency mạnh, fail-open không phải lúc nào an toàn.
- Nếu cache update bắt buộc có retry, tránh retry cũ ghi đè version mới.

Một số provider có lỗi ở những điểm khác nhau (serialization, network, timeout, codec, transaction). Cần phân loại nguyên nhân thay vì xử lý chung bằng `catch(Exception)` và bỏ qua mọi thứ.

### 17.2. Không suy cache put thành công từ return value

Method có thể trả thành công nhưng cache operation lỗi sau đó. Để đánh giá thật, đo riêng:

```text
business_update_success_total
cache_put_attempt_total
cache_put_success_total
cache_put_failure_total
cache_read_hit_total
cache_read_miss_total
cache_stale_served_total
```

Các tên trên là **metric do ứng dụng định nghĩa minh họa**; Spring/Caffeine/Redis không nhất thiết tự xuất đầy đủ các metric tương ứng.

## 18. Không cache void, command status và object không ổn định

`@CachePut` lưu **return value**, không phải mọi thông tin về thay đổi nguồn.

### 18.1. Tránh đặt trên void method

```java
@CachePut(cacheNames = "productById", key = "#p0")
public void changePrice(String id, long newPriceMinor) {
    repository.updatePrice(id, newPriceMinor);
}
```

Không có `ProductView` mới để put. Tùy provider và chính sách null caching, kết quả có thể không đáp ứng mục tiêu hoặc tạo value không đúng kiểu.

Nên:

- Trả về **snapshot chính xác** từ method update nếu dùng `@CachePut`.
- Hoặc dùng `@CacheEvict` nếu không có snapshot mới và lần đọc sau có thể reload.
- Hoặc gọi một cache publication adapter chuyên biệt sau khi nguồn xác nhận update.

### 18.2. Tránh method trả status thay vì snapshot

```java
@CachePut(cacheNames = "productById", key = "#p0")
public boolean changePrice(String id, long price) {
    return repository.updatePrice(id, price);
}
```

Nếu cache `productById` kỳ vọng `ProductView` nhưng result là boolean, reader có thể gặp lỗi cast/deserialization hoặc trả sai dữ liệu.

**Luồng write có kết quả riêng kiểu command response** thường nên evict hoặc tách rõ read model; không dùng `@CachePut` như lối tắt để “đánh dấu đã cập nhật”.

### 18.3. Tránh đưa entity JPA mutable vào cache

Một JPA entity có thể chứa:

- Lazy-loaded associations chưa khởi tạo.
- Bidirectional graph phức tạp.
- Mutable collections.
- Fields nhạy cảm không nên public.
- State gắn với persistence context.

Nếu đưa trực tiếp vào Redis, serialization có thể lỗi hoặc tạo payload khổng lồ. Với Caffeine, nhiều thread có thể cùng thấy mutable object và gây data race.

Dùng **immutable DTO/snapshot** đã được xác nhận, có identity và sourceVersion rõ.

## 19. Giám sát hiệu quả @CachePut và tác động tới cache

Một update-heavy API có thể đặt `@CachePut` ở mọi write. Điều đó không nhất thiết làm hit rate tăng như kỳ vọng, vì:

- Update không tự tạo read traffic mới.
- Entry vừa put có thể không được đọc lại trước TTL.
- Nhiều key bị thay bởi update churn, tạo write amplification.
- Redis network/serialization bị tải thêm.
- Caffeine L1 mỗi pod chỉ giữ một phần read traffic.
- Cache list/search có thể vẫn stale dù detail được put mới.

### 19.1. Chỉ số nên theo dõi

| Metric | Câu hỏi cần trả lời |
| --- | --- |
| Business method invocations/s | `@CachePut` có thật sự không skip method? |
| Successful DB commits/s | Bao nhiêu update đã trở thành state có thẩm quyền? |
| Cache put attempts/s, success/failure | Cache operation có được thực thi, thành công không? |
| Cache hit/miss theo read path | Update có làm giảm đọc nguồn ở request tiếp theo? |
| Key mismatch/cross-tenant tests | Reader có hit đúng identity và scope không? |
| Redis SET latency p95/p99 | Thêm put có gây network/serialization pressure? |
| Caffeine evictions/heap/GC | L1 có bị update churn làm mất hot set? |
| TTL/source freshness remaining | Put có cấp tuổi quá dài cho snapshot cũ không? |
| Version regression/stale served | Có put ngoài thứ tự hoặc stale refill không? |
| Invalidations và event lag | List/search/Caffeine khác có được làm mới kịp? |
| Origin QPS và update latency | Cache có giảm tải đọc nhưng làm write chậm? |
| Cache error/fallback rate | Redis outage có làm API cập nhật lỗi không? |

### 19.2. Có thể viết counter tại boundary nghiệp vụ

Ví dụ minh họa trong Spring/Micrometer:

```java
import io.micrometer.core.instrument.MeterRegistry;

public ProductView updatePrice(
        String id, long newPriceMinor, long expectedVersion) {
    registry.counter("product.price.update.attempt").increment();

    ProductView saved = repository.changePriceAndReturnSnapshot(
            id, newPriceMinor, expectedVersion);

    registry.counter("product.price.update.success").increment();
    return saved;
}
```

Đoạn code chỉ tập trung vào business counters; để đo **cache put success/failure**, instrument `Cache` adapter/`CacheManager` phù hợp. Không đặt counter `cache.put.success` ngay trong method rồi coi đó là bằng chứng interceptor đã ghi cache xong: Spring áp dụng cache operation **ngoài thân method**, có thể sau return hoặc sau commit.

### 19.3. Phân tích sau deploy

Khi thêm `@CachePut` cho update method, so sánh:

- Request GET tiếp theo có ít origin misses hơn không?
- Redis SET volume, write latency và used memory thay đổi ra sao?
- DB update p95 có tăng vì cache write trên critical path không?
- Có thêm stale served do put v cũ hoặc khác key không?
- Cold-start, expiry và invalidation có làm cache tiếp tục đạt freshness SLA không?

**Tăng cache put count không phải mục tiêu hiệu năng**, chỉ là một hoạt động trung gian.

## 20. Kiểm thử semantics bằng Spring proxy và cache thật

Test chỉ gọi method trực tiếp bằng `new ProductService(...)` có thể **không kiểm tra annotation**. Cần lấy bean từ Spring `ApplicationContext` hoặc dùng test framework bật caching với `@EnableCaching` và `CacheManager` phù hợp.

### 20.1. Test hành vi read cache và write cache

Giả sử repository test xác định:

```text
getById("SKU-123") lần đầu -> repository.findView -> v41
getById("SKU-123") lần hai -> cache HIT, không gọi findView
updatePrice("SKU-123",...) -> repository.changePriceAndReturnSnapshot -> v42
getById("SKU-123") lần sau -> cache HIT v42, không gọi findView
```

Kỳ vọng:

- `findView` được gọi đúng **một lần** trước khi update.
- `changePriceAndReturnSnapshot` được gọi đúng **một lần** dù cache đã có v41.
- `getById` sau update trả v42.
- Key của read/update là cùng `"SKU-123"`.
- Cache name là `productById` và backend đúng provider.

### 20.2. Bài test có Spring và in-memory CacheManager

Ví dụ JUnit 5 dạng rút gọn, kết hợp test configuration với repository giả:

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.cache.CacheManager;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.cache.concurrent.ConcurrentMapCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;

@SpringJUnitConfig(classes = ProductCacheTest.Config.class)
class ProductCacheTest {

    @Configuration
    @EnableCaching
    static class Config {
        @Bean
        CacheManager cacheManager() {
            return new ConcurrentMapCacheManager("productById");
        }

        @Bean
        ProductRepository productRepository() {
            return mock(ProductRepository.class);
        }

        @Bean
        ProductService productService(ProductRepository repository) {
            return new ProductService(repository);
        }
    }

    @Autowired ProductService service;
    @Autowired ProductRepository repository;

    @Test
    void cachePutExecutesMethodAndUpdatesSameEntry() {
        ProductView v41 = new ProductView(
                "SKU-123", 100000L, "VND", 41L);
        ProductView v42 = new ProductView(
                "SKU-123", 120000L, "VND", 42L);

        when(repository.findView("SKU-123")).thenReturn(v41);
        when(repository.changePriceAndReturnSnapshot(
                "SKU-123", 120000L, 41L)).thenReturn(v42);

        assertEquals(v41, service.getById("SKU-123"));
        assertEquals(v41, service.getById("SKU-123"));

        assertEquals(v42,
                service.updatePrice("SKU-123", 120000L, 41L));
        assertEquals(v42, service.getById("SKU-123"));

        verify(repository, times(1)).findView("SKU-123");
        verify(repository, times(1))
                .changePriceAndReturnSnapshot(
                        "SKU-123", 120000L, 41L);
    }
}
```

Đây là ví dụ test semantics Spring Cache; cần cấu hình project thực với Spring Test, JUnit, Mockito và các interface/DTO đã trình bày. Trong dự án có nhiều test dùng chung context, cần clear cache/reset mocks giữa test để tránh state bleed.

**Tại sao test này quan trọng?** Nó dùng **Spring-managed proxy** của service và kiểm tra phương thức update chạy dù cache có sẵn. Một unit test chỉ gọi method body có thể bỏ sót hoàn toàn lỗi key mismatch hoặc self-invocation.

## 21. Ma trận kiểm thử lỗi, transaction và concurrency

| Tình huống | Kết quả cần PASS |
| --- | --- |
| Read lần đầu, cache trống | `@Cacheable` thực thi method và cache result |
| Read lần hai, entry còn hiệu lực | `@Cacheable` skip method, trả cache hit |
| Update khi cache đã có key | `@CachePut` **vẫn thực thi** update method |
| Update trả snapshot mới | Cache cùng key có snapshot đã lưu |
| Read/update mặc định key khác args | Golden test phát hiện mismatch |
| Create có generated ID | `#result` tạo key đúng sau khi method trả result |
| Result null có `unless` | Không đưa null vào cache; business method vẫn chạy |
| Condition false | Không put; method vẫn chạy và validation riêng vẫn áp dụng |
| Method ném exception trước return | Không cache snapshot thành công giả |
| Repository optimistic-lock conflict | Không put candidate bị từ chối |
| Method trả void/boolean | Không đưa sai kiểu vào cache snapshot |
| Self-invocation | Test chứng minh annotation có thể bị bỏ qua |
| Bean tạo bằng new | Không tự có Spring interception |
| DB rollback với cache transaction-aware | Cache không chứa snapshot rollback theo path đã cấu hình |
| DB commit rồi Redis put timeout | Chính sách error/retry/repair đúng, không ẩn lỗi |
| Hai update v42/v43 hoàn tất ngoài thứ tự | Không ghi lùi nếu invariant yêu cầu monotonic version |
| DELETE sau khi update | Không hồi sinh cache entry từ loader cũ |
| Update detail và list search | Dependency cache được invalidated đúng phạm vi |
| Pod A update Caffeine, Pod B còn v cũ | Event/TTL/revalidation giải quyết theo SLA |
| Redis L2 update, L1 khác chưa invalidate | Không cho stale hit trái freshness |
| Redis unavailable | Fallback/error classification đúng theo loại dữ liệu |
| Snapshot nguồn cũ được put lại | Remaining TTL/version được kiểm soát |
| Concurrent cache miss sau evict | Single-flight/origin limiter trong ngân sách |
| Test với nhiều CacheManager | Annotation dùng đúng cache manager/namespace |
| Thời gian warmup và TTL ngắn | p95/p99, origin QPS không vượt SLO |

### 21.1. Thử concurrency có kiểm soát

Một bài test quan trọng:

```text
1. Seed productById[SKU-123] = v41.
2. Thread A thực thi update -> DB trả v42, hoãn trước cache put.
3. Thread B thực thi update -> DB trả v43 và cache put v43.
4. Cho A hoàn tất put v42.
5. Kiểm tra cache không được trả v42 nếu yêu cầu version monotonic.
```

**Với `@CachePut` đơn giản, test này có thể FAIL.** Đó là tín hiệu cần conditional publish/generation hoặc thiết kế invalidate + reload, không phải lỗi mà thêm TTL ngắn là luôn giải quyết được.

### 21.2. Thử cache failure sau commit

Inject Redis timeout ở `SET`:

- DB update có commit không?
- API trả gì, theo chính sách đã công bố?
- Cache entry cũ tồn tại tới khi nào?
- Có event retry/reconciliation hay chỉ TTL giới hạn?
- Read-after-write phải đi nguồn khi cache write thất bại không?
- Metrics có phân biệt cache error và business error không?

Bài test giúp phân biệt **cache optimization** với **phụ thuộc độ bền nghiệp vụ**. Nếu cache write thành công là điều kiện bắt buộc để xác nhận update, cân nhắc lại ranh giới kiến trúc.

## 22. Checklist khi chọn @CachePut

Trước khi thêm `@CachePut` vào một method, hãy kiểm tra:

1. **Method thật sự phải chạy** dù cache đã có value không? Nếu chỉ đọc, dùng `@Cacheable`.
2. **Method return đúng value cần cache** không? Nếu trả void/boolean, thường evict phù hợp hơn.
3. **Repository/nguồn đã xác nhận kết quả** chưa? Không cache snapshot đoán từ request.
4. **Key của read và update giống hệt** không? Đừng để default key generator ghi theo nhiều arguments.
5. **Tenant, locale, quyền và currency** có ảnh hưởng response không? Đưa scope vào key.
6. **Result có thể null** không? Xử lý `unless`/wrapper và logic lỗi đúng.
7. **Proxy có hoạt động** không? Không gọi nội bộ qua `this` và mặc định annotation vẫn chạy.
8. **Transaction timing** đã được xác minh chưa? Không giả định annotation là after-commit.
9. **Cache failure policy** đã có chưa? DB commit và Redis timeout vẫn phải xử lý.
10. **Concurrent update order** có quan trọng không? Nếu có, thiết kế version compare/fencing.
11. **Cache khác bị ảnh hưởng** không? List/search/ranking cần invalidation riêng.
12. **Có nhiều JVM/tier** không? Put local Caffeine không làm mới toàn cluster.
13. **TTL nguồn** có bị reset sai khi put không? Mang `validUntil` và remaining lifetime.
14. **Value immutable/serializable** và đúng schema không? Tránh entity JPA mutable.
15. **Observability** có đủ không? Đo DB success, put success/failure, hit/miss, stale và p99.
16. **Tests qua proxy** có chứng minh method vẫn chạy và cache được update đúng không?
17. **Deployment/failover** có làm reader cũ dùng schema khác không? Version/namespace contract phải rõ.
18. **Nếu cần strong correctness**, annotation có còn đủ không? Không ngại chuyển sang adapter protocol minh bạch.

## 23. Những sai lầm phổ biến và cách khắc phục

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dùng `@Cacheable` cho DB update | Hit có thể skip lệnh ghi | Dùng `@CachePut` hoặc write + invalidate |
| Tưởng `@CachePut` sẽ kiểm tra cache trước khi chạy | Hiểu sai mục tiêu của annotation | Method luôn chạy; put là side effect |
| Bỏ `key` ở read/update có số args khác | Ghi cache key khác, reader vẫn stale | Cùng canonical key builder |
| Cache result là boolean/void | Cache sai value type | Return DTO mới hoặc evict |
| Ghép value mới từ input trước khi DB xác nhận | Có thể cache value chưa commit | Return authoritative snapshot |
| Dùng `condition` để validate nghiệp vụ | Method vẫn thực thi dù condition false | Validation ở domain/service |
| Dùng `unless` nghĩ rằng sẽ rollback DB | Chỉ skip cache put | Transaction/exception đúng |
| Dùng `#result` trong biểu thức không hỗ trợ | SpEL lỗi hoặc không có result | Dùng theo contract của `@CachePut`/`unless` |
| `#result.id()` với result null | Evaluation lỗi | Contract result non-null hoặc cách xử lý rõ |
| Gọi annotated method bằng `this.method()` | Bỏ qua proxy | External bean call hoặc adapter |
| Dùng entity JPA mutable trực tiếp | Lazy serialization/mutable race | Immutable DTO |
| Tin `@Transactional + @CachePut` atomic | DB/cache lệch khi rollback/failure | After-commit, retry/outbox/TTL |
| Bật transaction-aware rồi tin chắc không mất put | Crash sau commit vẫn có thể mất operation | Reconciliation/durable outbox khi cần |
| Hai update v42/v43 dùng unconditional put | Cache bị ghi lùi | Compare-and-publish theo version |
| Chỉ update detail khi giá đổi | List/search/ranking stale | Invalidation dependency |
| Put Redis mà quên Caffeine các pod | L1 hit trả value cũ | Distributed invalidation/generation |
| Put Caffeine cục bộ mà nghĩ Redis đã đổi | Pod khác lấy Redis cũ | Orchestrate L1/L2 |
| Cấp full TTL mới cho snapshot cũ | Vượt hard freshness | Remaining TTL/source deadline |
| Nuốt mọi Redis exception | Cache failure bị giấu | Metrics, fallback/retry có kiểm soát |
| Đồng nhất put counter với put success | Không biết interceptor/provider đã ghi chưa | Instrument Cache adapter |
| Gắn cache key/tenantId vào metric label | Time-series cardinality quá cao | Low-cardinality labels |
| Put mọi force-refresh read | Vô hiệu lợi ích tránh origin load | Chỉ force khi cần |
| Không test qua Spring context | Unit test không phát hiện proxy bug | Integration test CacheManager và bean proxy |

## 24. Bài tập tình huống

Một dịch vụ catalog có API đọc và cập nhật sản phẩm. Hệ thống dùng **Spring Cache + Caffeine L1 trên 6 pod và Redis L2**, database có optimistic locking theo `sourceVersion`. Có cache detail, category list và search result.

Một developer viết:

```java
@Cacheable("productById")
public ProductView getById(String id) {
    return repository.findView(id);
}

@CachePut("productById")
@Transactional
public boolean updatePrice(
        String id, long newPriceMinor, long expectedVersion) {
    repository.updatePrice(id, newPriceMinor, expectedVersion);
    return true;
}
```

Các tình huống đã quan sát:

- Update thành công nhưng GET tiếp theo vẫn trả giá cũ.
- Redis L2 mới nhưng một số pod trả v41 từ Caffeine L1.
- Hai cập nhật liên tiếp tạo v42 và v43; cache đôi khi quay lại v42.
- Sau cập nhật giá, danh sách sản phẩm đã lọc theo giá vẫn hiển thị thứ tự cũ.
- Khi Redis SET timeout, database đã commit nhưng API báo lỗi.
- Một service khác trong cùng bean gọi `this.updatePrice(...)`.
- Một lượt UPDATE không có return snapshot mà chỉ trả boolean.

### 24.1. Câu hỏi

1. Vì sao dùng `@Cacheable` cho `updatePrice` là sai về semantics?
2. Với code hiện tại, `getById("SKU-123")` và `updatePrice("SKU-123", 120000, 41)` có dùng cùng cache key mặc định không?
3. Nếu `@CachePut` đưa boolean `true` vào cache `productById`, điều gì có thể xảy ra khi GET kỳ vọng `ProductView`?
4. Viết lại update method để trả `ProductView` mới và dùng `key="#p0"`.
5. `@CachePut` có được skip method nếu cache đã có key không?
6. `condition=false` và `unless=true` có làm DB update bị bỏ qua không?
7. Nếu ID mới chỉ có sau CREATE, có thể xây `@CachePut.key` như thế nào?
8. Vì sao `this.updatePrice(...)` có thể không áp dụng `@CachePut`?
9. `@Transactional` và `@CachePut` có bảo đảm cache put sau DB commit hoặc hoàn toàn rollback cùng DB không?
10. `TransactionAwareCacheManagerProxy` giúp giảm rủi ro nào và không giải quyết điều gì?
11. Nếu DB commit v42 rồi Redis PUT timeout, hãy nêu chính sách fallback/reconciliation thích hợp.
12. Nếu hai thread cập nhật v42/v43 nhưng annotation put ngoài thứ tự, nên dùng cơ chế nào?
13. Vì sao update `productById` không đủ để làm mới category list/search result?
14. Nếu Redis L2 đã có v43 nhưng Pod B vẫn L1 v41, cần thiết kế thêm gì?
15. Khi copy dữ liệu nguồn có hard TTL còn 30 giây vào L1, có nên đặt TTL L1 mới 5 phút?
16. Trong test cần verify bao nhiêu lần `repository.updatePrice` được gọi khi cache đã có entry?
17. Vì sao cache put metrics ghi trong thân method không chắc là cache put đã thành công?
18. Đề xuất bộ kiểm thử transaction rollback, Redis failure, self-invocation và concurrent version.
19. Khi nào có thể chọn `@CacheEvict` thay vì `@CachePut`?
20. Hãy nêu sáu metric để xác nhận giải pháp vừa đúng vừa giảm độ trễ/tải nguồn.

### 24.2. Gợi ý đối chiếu

1. `@Cacheable` có thể skip method trên hit; lệnh ghi nghiệp vụ bắt buộc phải thực thi.
2. Không nhất thiết. Một arg thường là key ID; ba arg có thể thành `SimpleKey(id,price,version)`.
3. Value cache sai kiểu; cast/deserialize hoặc logic reader có thể lỗi.
4. `@CachePut(cacheNames="productById",key="#p0")` và return authoritative `ProductView`, không trả boolean.
5. Không; method vẫn chạy theo invocation đã intercept và không bị một cache hit skip.
6. Không. Chúng giới hạn operation cache, không thay validation/update nghiệp vụ.
7. Dùng `key="#result.id()"` cho method trả record không-null có ID được cấp từ nguồn.
8. Lời gọi qua `this` có thể bỏ qua Spring proxy trong proxy mode.
9. Không. Thời điểm advice/cache operation phụ thuộc cấu hình; DB + cache không atomic.
10. Có thể defer supported put tới after-commit; vẫn có crash window và put failure sau commit.
11. Báo metric; retry/repair/invalidation hoặc tạm bypass cache ở đường đọc phù hợp. Không nuốt lỗi vô điều kiện.
12. Conditional publish dựa trên `sourceVersion`/generation/fencing, hoặc invalidate + reload nếu phù hợp.
13. Detail key không bao phủ membership, sorting/ranking, phân trang và aggregate.
14. Distributed invalidation cho L1, TTL/version check hoặc generation được thiết kế theo SLA.
15. Không. Chỉ cấp **remaining hard TTL** hoặc kiểm tra deadline của nguồn.
16. Một lần cho mỗi request update thành công, kể cả cache có entry; test qua Spring proxy.
17. Put xảy ra trong interceptor/provider, có thể sau body và lỗi; instrument cache adapter.
18. Test rollback không put snapshot sai; DB commit + Redis error; `this` bypass; v42/v43 out of order; kiểm tra eventual reconciliation.
19. Khi không có snapshot trả về hoặc muốn reload từ nguồn, khi concurrency dễ ghi lùi, khi cần invalidation phụ thuộc và freshness hơn là dùng candidate cũ.
20. Business DB commit success, cache put attempts/success/failure, read hit/miss, stale/version regression, Redis latency, origin QPS, end-to-end p95/p99 và invalidation lag.

## Ghi nhớ

**`@CachePut` phù hợp khi method bắt buộc phải thực thi dù cache có key**, rồi dùng **result trả về** để cập nhật cache. Nó khác `@Cacheable` — annotation có thể tránh method execution trên cache hit — và khác `@CacheEvict` — annotation loại value không còn hợp lệ. Muốn dùng `@CachePut` đúng, phải **trả authoritative snapshot**, thiết kế **cùng cache name/key** cho read và write, hiểu `condition`/`unless`/`#result`, và xác minh **Spring AOP proxy** thật sự intercept invocation. **`@CachePut` không tạo transaction DB + cache nguyên tử**, không chống concurrent stale write, không invalidate list/search và không tự cập nhật Caffeine trên mọi JVM hay Redis ở tầng khác. Với yêu cầu nghiêm về độ mới, phối hợp after-commit, durable outbox, sourceVersion/fencing, invalidation và remaining TTL; khi annotation quá hạn chế, dùng **cache adapter có giao thức rõ ràng**. Đo đồng thời business method invocations, cache PUT outcomes, read hit/miss, origin QPS, p95/p99 và stale violations để bảo đảm cache giảm độ trễ **mà vẫn giữ đúng dữ liệu**.
