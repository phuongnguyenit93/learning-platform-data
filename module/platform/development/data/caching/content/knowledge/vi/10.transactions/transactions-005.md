# Xử lý rollback và dữ liệu cache được tạo trong giao dịch

## 1. Vì sao rollback của database chưa đủ để bảo vệ cache?

Một **giao dịch database** (*database transaction*) gom các thao tác đọc/ghi dữ liệu dưới những quy tắc như atomicity, consistency, isolation và durability (ACID) theo khả năng của hệ quản trị cơ sở dữ liệu. Khi giao dịch **rollback**, các thay đổi dữ liệu chưa commit thuộc giao dịch đó không trở thành dữ liệu đã commit của database.

**Cache lại thường nằm ngoài ranh giới giao dịch ấy.** Một thao tác `cache.put(K, V)` có thể ghi vào RAM của Caffeine hoặc gửi lệnh `SET` đến Redis ngay lập tức. Nếu chương trình thực hiện lệnh cache khi transaction chưa commit, rồi database rollback, giá trị mới vẫn có thể tồn tại trong cache và được request khác đọc.

Trong chương **Giao dịch** của module **DATA_CACHING**, mục tiêu là tận dụng cache để giảm độ trễ và tải nguồn dữ liệu, nhưng vẫn giữ đúng dữ liệu, kiểm soát độ mới và dung lượng. Bài này phân tích những thay đổi cache phát sinh **trong giao dịch**, thời điểm commit/rollback, cách hoãn hiệu ứng cache và các giới hạn khi dùng Caffeine, Redis, Spring Cache.

Sau bài học, bạn cần:

1. Giải thích tại sao **rollback database không tự rollback cache**.
2. Phân biệt cache bị ghi bẩn bởi một **lệnh cập nhật** và cache chứa dữ liệu chưa commit do một **lần đọc/nạp trong transaction**.
3. Chọn đúng lúc `put`, `evict` hoặc phát sự kiện invalidation, đặc biệt là **sau commit thành công**.
4. Biết tác dụng và giới hạn của `@TransactionalEventListener` và `TransactionAwareCacheManagerProxy` trong Spring.
5. Nhận diện khoảng hở giữa commit database với invalidate cache, race do loader đang chạy, và cách dùng outbox/version khi cần.

## 2. Ba trạng thái cần phân biệt

Với bản ghi `product:SKU-42`, giả sử database đang giữ:

```text
DB đã commit: price = 1.590.000, version = 10
Cache hiện tại: price = 1.590.000, version = 10
```

Một giao dịch đang chạy có thể thay giá thành `1.690.000`, nhưng **đó chưa phải bản đã commit**.

| Trạng thái | Database | Cache dùng chung nên thể hiện gì? |
| --- | --- | --- |
| Trước khi transaction bắt đầu | `V10` đã commit | Có thể giữ `V10` theo hợp đồng độ mới |
| Trong transaction đang sửa thành `V11` | Giao dịch có thể tự đọc `V11`, request khác không nhất thiết đọc được | Không nên công bố `V11` cho tất cả request trước commit |
| Transaction commit thành công | `V11` đã commit | Nên cập nhật/evict có kiểm soát để lần đọc mới hội tụ về `V11` |
| Transaction rollback | `V11` chưa trở thành bản commit; nguồn còn `V10` | Không được để `V11` bị hiểu là dữ liệu đã commit |

**Tính hiển thị của một giá trị phải dựa vào trạng thái giao dịch và hợp đồng nhất quán**, không chỉ dựa vào thời điểm lệnh cache đã được gọi.

### Các thuật ngữ cần nắm

- **Commit:** xác nhận thay đổi của transaction tại database theo cơ chế của hệ quản trị.
- **Rollback:** không xác nhận các thay đổi thuộc transaction; dữ liệu đã commit trước đó vẫn là nguồn sự thật.
- **Dirty/uncommitted cache value:** giá trị cache phản ánh thay đổi chưa commit của một transaction.
- **Read-your-writes:** trong phạm vi phù hợp, tác nhân vừa cập nhật có thể đọc lại thay đổi của chính mình; điều này **không đòi hỏi** công bố giá trị chưa commit ra cache dùng chung.
- **After-commit side effect:** hiệu ứng bên ngoài database (như invalidation, gửi event) được thực hiện sau khi commit thành công.
- **Transaction-aware cache:** lớp tích hợp có thể hoãn một số lệnh ghi/xóa cache cho đến khi transaction commit; không đồng nghĩa cache và database nằm trong cùng một giao dịch ACID.

## 3. Lỗi 1: ghi dữ liệu chưa commit vào cache rồi rollback

Giả sử service thực hiện cập nhật database và cache trong một transaction:

```text
BEGIN TRANSACTION
UPDATE product SET price = 1690000 WHERE sku = 'SKU-42'
cache.put("SKU-42", price=1690000)
-- có lỗi nghiệp vụ, transaction ROLLBACK
ROLLBACK
```

Ở database, giá mới không được commit. Nhưng nếu `cache.put` ghi trực tiếp đến vùng cache dùng chung, nó **không tự được hoàn tác**.

```mermaid
sequenceDiagram
    participant W as Writer / transaction
    participant DB as Database
    participant C as Cache dùng chung
    participant R as Reader khác
    W->>DB: BEGIN, UPDATE price = V11
    W->>C: PUT K = V11 (trước commit)
    C-->>W: Đã ghi cache
    R->>C: GET K
    C-->>R: HIT V11 (chưa commit)
    Note over W: Lỗi kiểm tra nghiệp vụ
    W->>DB: ROLLBACK
    Note over DB: Nguồn vẫn là V10
    R->>C: GET K lần nữa
    C-->>R: Có thể vẫn trả V11
```

**Hậu quả:** Reader khác có thể thấy `V11` dù nó **chưa từng được commit**; dữ liệu còn tồn tại sau rollback tùy TTL, eviction và thao tác sửa cache kế tiếp.

### Vì sao xóa cache khi bắt được exception chưa chắc an toàn?

Một cách vá dễ nghĩ là:

```text
try:
    updateDatabase()
    cache.put(K, V11)
catch:
    cache.evict(K)
    rollback()
```

Vấn đề:

1. **Khoảng hở:** request khác đã có thể đọc `V11` trước khi catch chạy.
2. **Không có catch:** tiến trình crash hoặc bị dừng trước khi chạy logic bù.
3. **Ghi đồng thời:** một transaction khác đã commit `V12` và cache chứa `V12`; đoạn xử lý rollback cũ xóa cache có thể loại mất bản mới hợp lệ.
4. **Rollback do framework:** giao dịch có thể bị đánh dấu rollback-only, bị lỗi tại commit hoặc do transaction interceptor quyết định sau khi phương thức nghiệp vụ kết thúc.

Vì vậy, **đừng publish dữ liệu chưa commit để rồi cố thu hồi khi rollback**. Phương án tốt hơn là chưa cho dữ liệu ấy vào cache dùng chung, hoặc hoãn thao tác publish đến một mốc đã commit.

## 4. Lỗi 2: một lần đọc trong transaction đưa snapshot chưa commit vào cache

Không chỉ `@CachePut` hoặc lệnh `put` thủ công mới gây lỗi. Một lần đọc có cache trong transaction cũng có thể nguy hiểm.

Giả sử một giao dịch cập nhật sản phẩm rồi gọi phương thức được cache:

```text
BEGIN
DB UPDATE K = V11                     -- chưa commit
getProduct(K)                         -- cache miss
    repository.findBySku(K)           -- cùng transaction có thể thấy V11
    cache.put(K, V11)                 -- cache dùng chung lập tức nhận V11
ROLLBACK                               -- database trở về V10
```

Tùy mức isolation và cách truy vấn, transaction thường có thể **đọc thay đổi của chính nó**. Nếu giá trị vừa đọc được đưa vào cache chia sẻ, request ngoài transaction có thể thấy dữ liệu chưa commit, ngay cả khi cache ban đầu chỉ được thiết kế cho các request đọc.

### Trường hợp đọc snapshot cũ cũng phải thận trọng

Ngược lại, ở mức isolation như repeatable read/snapshot isolation, một giao dịch đọc có thể tiếp tục nhận **snapshot cũ** trong khi transaction khác đã commit phiên bản mới. Nếu **sau commit của giao dịch đọc** ta mới publish snapshot đó vào cache, nó vẫn có thể **cũ hơn trạng thái mới của nguồn**.

Vì thế:

- Hoãn `put` đến after-commit giúp ngăn **publish dữ liệu thuộc transaction đã rollback**.
- Nhưng after-commit **không tự chứng minh dữ liệu đang publish là phiên bản mới nhất trên toàn hệ thống**.
- Nếu cần chống loader cũ ghi đè bản mới, còn cần **version**, **generation/epoch**, hàng rào (*fencing*) hoặc kiểm tra đồng thời phù hợp.

## 5. Lỗi 3: xóa cache trước commit và vô tình nạp lại dữ liệu cũ

Ngay cả khi thao tác là `evict` chứ không phải `put`, thời điểm gọi vẫn quan trọng:

```mermaid
sequenceDiagram
    participant W as Writer W
    participant DB as Database
    participant C as Cache
    participant R as Reader R
    W->>DB: BEGIN, UPDATE thành V11 (chưa commit)
    W->>C: INVALIDATE K quá sớm
    R->>C: GET K
    C-->>R: MISS
    R->>DB: SELECT K
    DB-->>R: V10 đã commit
    R->>C: PUT K = V10
    W->>DB: COMMIT V11
    Note over C: Cache vẫn có thể giữ V10
```

Reader R không làm gì sai: khi nó đọc, database chưa commit và nó thấy `V10` theo mức isolation thông thường. Nhưng nếu W không invalidation **lần nữa sau commit**, cache có thể tiếp tục chứa giá trị cũ.

Nếu W **rollback** thay vì commit, `V10` có thể vẫn là dữ liệu chính xác; nhưng xóa quá sớm gây cache miss và tăng tải nguồn một cách không cần thiết.

Với cache-aside, một quy tắc có ích là **commit dữ liệu nguồn thành công, sau đó vô hiệu hóa cache liên quan**. Đó là thứ tự an toàn hơn trong nhiều tình huống, nhưng còn khoảng hở và race cần giải quyết ở phần sau.

## 6. Bảng quyết định theo trạng thái giao dịch

| Tác vụ | Transaction commit | Transaction rollback | Cảnh báo |
| --- | --- | --- | --- |
| Ghi database | Thay đổi trở thành dữ liệu đã commit | Thay đổi trong transaction bị hủy | Định nghĩa phụ thuộc ranh giới transaction thật |
| `cache.put` trực tiếp trong transaction | Cache có thể chứa giá trị mới trước commit | Cache **vẫn có thể** chứa giá trị đã rollback | Không có atomicity DB + cache |
| `cache.evict` trực tiếp trong transaction | Có thể làm miss trước khi dữ liệu nguồn commit | Cache bị xóa dù không có thay đổi nguồn | Nạp lại giá trị cũ tạo race |
| Hoãn `cache.put` đến **AFTER_COMMIT** | Ghi cache sau commit | Không thực hiện lệnh đã hoãn | Vẫn phải chống giá trị stale và lỗi ghi cache |
| Hoãn `cache.evict` đến **AFTER_COMMIT** | Xóa cache sau commit | Không xóa cache vì transaction đã rollback | Có khoảng hở giữa commit và eviction |
| Sự kiện outbox trong cùng transaction DB | Sự kiện được commit cùng bản ghi | Sự kiện bị rollback cùng transaction | Consumer vẫn có thể trễ, retry hoặc chạy trùng |

Không có chính sách duy nhất cho mọi yêu cầu. Với dữ liệu quan trọng, cần quyết định **mốc xác nhận thành công cho client** và **thời gian chậm nhất để các tầng cache hội tụ**.

## 7. Cách tiếp cận an toàn: hoãn hiệu ứng cache đến sau commit

Giả sử cập nhật giá ở database và dùng cache-aside. Một quy trình tham khảo:

```text
1. BEGIN transaction
2. Kiểm tra nghiệp vụ và cập nhật database
3. Ghi thông tin khóa/phiên bản cần invalidation
4. COMMIT database
5. Sau khi commit thành công: invalidate các khóa cache liên quan
6. Lần đọc tiếp theo miss và nạp giá trị mới
```

Nếu bước 4 **rollback**, bước 5 **không chạy**. Điều này không cho phép dữ liệu vừa rollback xuất hiện trong cache do một lệnh put/evict được hoãn ở bước 3.

```mermaid
flowchart TD
    A["Bắt đầu transaction DB"] --> B["Cập nhật và kiểm tra nghiệp vụ"]
    B --> C{"Transaction kết thúc thế nào?"}
    C -->|COMMIT| D["Phát hành thay đổi và invalidation sau commit"]
    C -->|ROLLBACK| E["Bỏ hiệu ứng cache chưa phát hành"]
    D --> F["Cache miss / nạp lại từ nguồn"]
    E --> G["Giữ cache của giá trị đã commit trước đó"]
```

**Giới hạn:** Sau khi database commit ở bước 4 nhưng trước bước 5, request khác có thể thấy cache cũ. Nếu tiến trình crash đúng lúc này, invalidation trong RAM có thể **bị bỏ sót hoàn toàn**. Có thể cần sự kiện bền vững, TTL và theo dõi hội tụ.

### Tránh cache dùng chung cho kết quả đọc riêng của transaction

Một số quy tắc thực tế:

- Nếu hàm đọc có thể trả dữ liệu chưa commit, **không ghi kết quả đó vào cache chia sẻ ngay**.
- Dữ liệu chỉ phục vụ transaction hiện tại có thể đặt trong **bộ nhớ cục bộ của transaction/request** với vòng đời gắn với transaction, rồi bỏ khi kết thúc. Không coi đó là cache dùng chung.
- Với cache-aside dữ liệu được cập nhật thường xuyên, **invalidate sau commit** thường dễ phân tích hơn ghi đè giá trị mới bằng snapshot đọc bên trong transaction.
- Nếu vẫn quyết định cache kết quả đọc sau commit, hãy kiểm tra khả năng snapshot bị cũ và cơ chế version/fence để chống ghi trễ.

## 8. Spring: `@Transactional` không tự điều phối cache

Trong Spring, một phương thức `@Transactional` có thể hoàn thành phần thân **trước khi transaction thực sự được commit** bởi interceptor. Vì vậy, việc gắn thêm annotation cache trên cùng luồng gọi chưa đủ để bảo đảm tương tác DB/cache đúng ranh giới commit.

Ví dụ nên **tránh**:

```java
@Transactional
public ProductDto changePrice(String sku, long newPrice) {
    Product product = repository.findBySku(sku);
    product.changePrice(newPrice);
    Product saved = repository.save(product);

    // NGUY HIỂM: ghi cache dùng chung trước khi DB commit.
    cacheManager.getCache("products").put(sku, toDto(saved));

    validateBusinessRule(saved);  // có thể ném exception -> rollback
    return toDto(saved);
}
```

Trong ví dụ, `Product`, `ProductDto`, `repository` và `validateBusinessRule` là các thành phần minh họa đã được định nghĩa trong dự án. Nếu validation thất bại, transaction có thể rollback nhưng `put` đã chạy.

Một lựa chọn rõ ràng hơn là lưu thay đổi trong transaction rồi **phát event nội bộ** để xử lý sau commit:

```java
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

record ProductChanged(String sku, long version) {}

@Service
class ProductService {
    private final ProductRepository repository;
    private final ApplicationEventPublisher publisher;

    ProductService(ProductRepository repository,
                   ApplicationEventPublisher publisher) {
        this.repository = repository;
        this.publisher = publisher;
    }

    @Transactional
    public void changePrice(String sku, long newPrice) {
        Product product = repository.findBySku(sku);
        product.changePrice(newPrice);
        repository.save(product);

        // Event được phát trong transaction,
        // listener AFTER_COMMIT chỉ xử lý khi commit thành công.
        publisher.publishEvent(new ProductChanged(sku, product.getVersion()));
    }
}
```

Đặt listener tại một bean riêng:

```java
import org.springframework.cache.Cache;
import org.springframework.cache.CacheManager;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
class ProductCacheInvalidator {
    private final CacheManager cacheManager;

    ProductCacheInvalidator(CacheManager cacheManager) {
        this.cacheManager = cacheManager;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void onProductChanged(ProductChanged event) {
        Cache cache = cacheManager.getCache("products");
        if (cache != null) {
            cache.evict(event.sku());
        }
    }
}
```

**Điều cần hiểu đúng:**

1. `@TransactionalEventListener(AFTER_COMMIT)` đăng ký xử lý event theo kết quả transaction được Spring quản lý. Khi transaction rollback, listener `AFTER_COMMIT` không được gọi cho event đó.
2. Với transaction đồng bộ thông thường, event có thể được phát **trong phương thức**, còn callback chạy ở giai đoạn **sau commit**, không phải ngay tại `publishEvent`.
3. Event listener **không biến Redis/Caffeine thành participant của giao dịch database**. Nếu eviction lỗi hoặc tiến trình crash sau commit, database không bị tự rollback để bù cho cache.
4. Mặc định listener giao dịch không chạy ngoài transaction nếu không cấu hình `fallbackExecution`. Nếu nghiệp vụ cũng gọi phương thức ngoài giao dịch, phải xác định hợp đồng ấy.
5. Phải bảo đảm lời gọi cập nhật thật sự đi qua Spring transaction interceptor; self-invocation trong một bean proxy thông thường có thể không mở transaction như mong đợi.
6. Nếu listener cần **thực hiện ghi database mới** sau commit, không nên suy rằng có thể dùng lại transaction vừa commit. Cần thiết kế một transaction mới phù hợp, ví dụ propagation `REQUIRES_NEW` khi cần.

Đoạn mã cho thấy **cách sắp xếp callback theo mốc commit**, không phải một giải pháp đủ độ tin cậy cho các hệ thống không được phép bỏ sót sự kiện. Khi cần bảo đảm mạnh hơn, dùng outbox ở mục 11.

## 9. Spring Cache annotations: `@CachePut`, `@CacheEvict`, `@Cacheable`

Với Spring Cache:

- `@Cacheable` thường kiểm tra cache trước; nếu miss, gọi phương thức rồi lưu kết quả theo cơ chế của provider.
- `@CachePut` gọi phương thức và đưa kết quả vào cache.
- `@CacheEvict` xóa một khóa hoặc vùng theo cấu hình.

Ví dụ:

```java
@Cacheable(cacheNames = "products", key = "#sku")
public ProductDto findProduct(String sku) {
    return repository.findBySku(sku);
}

@CacheEvict(cacheNames = "products", key = "#sku")
@Transactional
public void updateProduct(String sku, ProductUpdate update) {
    repository.updateBySku(sku, update);
}
```

Lưu ý phân biệt **sau phương thức** và **sau commit**:

| Cấu hình / sự kiện | Ý nghĩa |
| --- | --- |
| `@CacheEvict` mặc định với `beforeInvocation = false` | Yêu cầu eviction sau khi phương thức hoàn thành thành công theo interceptor cache |
| `@CacheEvict(beforeInvocation = true)` | Yêu cầu eviction trước khi chạy phương thức, kể cả phương thức sau đó ném exception |
| `@Transactional` | Ranh giới commit/rollback được điều phối bởi transaction interceptor và cách gọi thực tế |
| `@TransactionalEventListener(AFTER_COMMIT)` | Callback sau khi transaction đã commit thành công |

**Không được mặc định** rằng ghép `@CacheEvict` với `@Transactional` sẽ bảo đảm eviction sau commit trong mọi thứ tự interceptor và provider. Cần kiểm tra ranh giới thực thi hoặc sử dụng cơ chế hoãn đến sau commit có chủ đích. Tương tự, `@CachePut` có thể publish kết quả **trước khi commit** nếu chưa có cơ chế transaction-aware phù hợp.

Đối với `@Cacheable`, một phương thức cache miss được gọi **bên trong transaction** có thể đọc thay đổi chưa commit của chính transaction, rồi để kết quả chảy ra cache dùng chung. Cần kiểm thử trên transaction manager và provider thật, không chỉ dựa vào annotation.

## 10. `TransactionAwareCacheManagerProxy` giúp gì và không giúp gì?

Spring Framework cung cấp `TransactionAwareCacheManagerProxy` để bọc một `CacheManager`. Với transaction synchronization đang hoạt động, cache decorator có thể **hoãn các thao tác `put`, `evict` và `clear` thông thường đến giai đoạn after-commit**. Khi transaction rollback, các thao tác đã hoãn này không được áp dụng.

Ví dụ cấu hình minh họa:

```java
import org.springframework.cache.CacheManager;
import org.springframework.cache.transaction.TransactionAwareCacheManagerProxy;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class CacheConfig {
    @Bean
    CacheManager transactionAwareCacheManager(CacheManager underlyingCacheManager) {
        return new TransactionAwareCacheManagerProxy(underlyingCacheManager);
    }
}
```

Ví dụ giả định Spring đã có một bean backend `underlyingCacheManager`, và phải tránh cấu hình nhiều bean cùng kiểu gây vòng phụ thuộc hoặc ambiguity. Trong ứng dụng thực, cần thiết kế bean name, `@Qualifier`, chế độ autoconfiguration và tính tương thích của provider.

### Hiệu quả và giới hạn

| Tình huống | Transaction-aware cache có thể giúp? | Vấn đề còn lại |
| --- | --- | --- |
| `put(K,V11)` trong transaction rồi rollback | **Có** với thao tác được decorator hoãn đúng cách | Nếu đã ghi trực tiếp qua provider khác, decorator không thể thu hồi |
| `evict(K)` trong transaction rồi rollback | **Có** nếu eviction được hoãn | Một số thao tác có yêu cầu thực thi tức thì không thể hoãn |
| `clear()` trong transaction rồi rollback | **Có** nếu clear được hoãn | Chi phí clear toàn vùng và nhiều tầng vẫn cần tính |
| `get(K)` trong transaction | **Không tự cách ly** kết quả đọc cache | Cache cũ có thể xung đột với thay đổi của chính transaction |
| `@Cacheable` nạp snapshot cũ trước khi transaction commit | Hoãn publish có thể tránh cache dữ liệu rollback | **Không** chứng minh snapshot còn mới lúc callback chạy |
| Transaction commit rồi service crash trước invalidation | **Không** tự cung cấp log bền vững | Cần outbox hoặc cơ chế phục hồi sự kiện |

Các thao tác kiểu `putIfAbsent` hoặc thao tác có yêu cầu trả kết quả ngay có thể có **ngữ nghĩa thực thi khác** với `put` được hoãn. Không suy rằng mọi API của mọi `Cache` đều transaction-aware giống nhau. Đọc đúng tài liệu phiên bản Spring/backend đang dùng và kiểm thử rollback, commit, cạnh tranh cùng khóa.

**Một chi tiết vận hành:** việc hoãn thao tác `put` có nghĩa giá trị mới **chưa nằm ở cache chia sẻ trong khi transaction đang chạy**. Đây thường là điều mong muốn; nếu transaction cần đọc lại thay đổi của chính nó, nên dựa vào transaction/EntityManager hoặc bộ nhớ riêng của transaction thay vì yêu cầu global cache công bố trước commit.

## 11. Khoảng hở sau commit: transactional outbox

Sau khi commit database thành công, ứng dụng có thể chưa kịp gửi invalidation vì:

- Tiến trình crash, timeout, mất kết nối tới Redis hoặc message broker.
- Listener bị lỗi, lỗi không được retry, hoặc pod được thay mới.
- Một instance không nhận được event trong lúc bị ngắt kết nối.

**Transactional outbox** giải quyết bài toán **lưu bền vững ý định phát sự kiện** trong cùng transaction với dữ liệu nguồn:

```mermaid
flowchart LR
    A["BEGIN transaction"] --> B["UPDATE product: V10 thành V11"]
    A --> C["INSERT outbox(ProductChanged, K, version=11)"]
    B --> D["COMMIT DB"]
    C --> D
    D --> E["Publisher đọc outbox sau commit"]
    E --> F["Phát event cho cache invalidator"]
    F --> G["Invalidate cache, ghi nhận đã xử lý"]
```

Khi transaction rollback, **cả cập nhật sản phẩm lẫn outbox record** bị rollback; không có event đã commit để consumer thực hiện. Khi transaction commit nhưng publisher crash, record vẫn nằm trong outbox và có thể được xử lý sau.

### Một luồng xử lý outbox có thể có nhiều lần phát

```text
Transaction:
    UPDATE products SET version = 11 WHERE sku = K
    INSERT INTO outbox(eventId=E123, key=K, version=11)
    COMMIT

Publisher:
    lấy event E123 chưa gửi
    publish E123
    đánh dấu E123 đã gửi

Consumer:
    nhận E123
    nếu event đã xử lý -> bỏ qua
    nếu chưa -> invalidate / cập nhật version phù hợp
    ghi nhận event đã xử lý
```

Đây là **mã giả thiết kế**, không phải đảm bảo exactly-once sẵn có. Publisher có thể gửi event thành công rồi crash trước lúc đánh dấu, khiến event được gửi lại. Consumer cần xử lý **idempotent** và cả khả năng **event tới sai thứ tự**. Với invalidate đơn giản, xóa lặp thường được, nhưng một event cũ đến muộn có thể xóa mục mới và gây tải nạp lại; với dữ liệu rất nhạy về độ mới, nên dùng version/generation để xác định điều gì đã được áp dụng.

Outbox cải thiện **khả năng phục hồi khi phát sự kiện**, nhưng **không làm database và Redis commit nguyên tử**. Trong khoảng thời gian chờ consumer, vẫn có thể tồn tại dữ liệu cache cũ nếu không có cơ chế đọc có version hoặc bảo đảm khác.

## 12. Redis và Caffeine: rollback có bao trùm các lệnh cache không?

### 12.1. Redis

Ví dụ trong một Spring transaction dùng một database quan hệ:

```redis
SET product:SKU-42 "{\"price\":1690000,\"version\":11}" EX 300
```

Lệnh `SET` có hiệu lực trên Redis theo ngữ nghĩa Redis khi nó được thực thi; transaction database quan hệ rollback **không tự động gửi một lệnh UNDO đến Redis**. Tương tự:

```redis
DEL product:SKU-42
```

nếu chạy trước khi database commit, có thể khiến các request khác cache miss và nạp lại bản cũ.

Redis có `MULTI/EXEC` và các lệnh giao dịch riêng của Redis, nhưng **Redis transaction không tự tham gia transaction ACID của database quan hệ**. Bật giao dịch trên client Redis hoặc Spring Data Redis không có nghĩa bạn đã có một giao dịch phân tán nguyên tử giữa Redis và database. Độ bền Redis (RDB/AOF) cũng là vấn đề khác với rollback của database.

### 12.2. Caffeine

```java
Cache<String, ProductDto> cache = Caffeine.newBuilder()
    .maximumSize(10_000)
    .build();

cache.put("SKU-42", new ProductDto("SKU-42", 1_690_000L));
// Nếu DB rollback sau đó, Caffeine không tự khôi phục giá trị cũ.
```

Caffeine là cache trong JVM. Ghi `put` trực tiếp sẽ tác động đến vùng RAM đó theo API cache, không chịu sự quản lý của transaction JDBC trừ khi ứng dụng cố tình đặt một lớp tích hợp hoãn thao tác. Việc rollback database cũng không tự xóa bản sao Caffeine trên các JVM khác.

### 12.3. Khi có cache L1 + L2

```text
App A / Caffeine L1 ---+
                      +--- Redis L2 --- Database
App B / Caffeine L1 ---+
```

Một transaction rollback có thể để lại:

- Giá trị chưa commit đã bị publish trong L1 của App A;
- Giá trị chưa commit đã bị publish trong Redis L2;
- Bản cũ ở L1 của App B;
- Database vẫn giữ dữ liệu đã commit trước đó.

Nếu chỉ xóa Redis L2 sau rollback, L1 của App A vẫn có thể chứa giá trị sai. Để bảo đảm, cần xác định **mọi tầng có thể trả kết quả**, chiến lược publication sau commit và cơ chế lan truyền version/invalidation phù hợp. Với Redis hoặc Caffeine đang làm cache, **không dùng bản cache làm nguồn duy nhất cho dữ liệu giao dịch quan trọng**.

## 13. Race vẫn tồn tại ngay cả khi hoãn eviction đến after-commit

Một trường hợp quan trọng:

```text
T0: Cache K đang trống, DB giữ V10.
T1: Reader R bị cache miss, đọc DB và giữ V10, chưa put.
T2: Writer W commit V11.
T3: Callback AFTER_COMMIT của W invalidate K.
T4: Reader R ghi PUT K = V10.
T5: Request khác GET K => nhận V10 cũ.
```

Lúc `T3`, invalidation chạy đúng và đã xảy ra **sau commit**. Nhưng Reader cũ đến muộn vẫn nạp lại `V10`. Do đó:

- **After-commit invalidation** giải quyết thứ tự giữa cập nhật nguồn và xóa cache ở phía writer.
- **Generation/epoch hoặc version fence** giải quyết việc loader cũ publish sau invalidation.
- **Outbox** giúp không mất ý định invalidation khi có sự cố giữa commit và gửi event.

Ba cơ chế giải quyết **ba nhóm rủi ro khác nhau**.

### Một hàng rào generation đơn giản

```text
read(K):
    epochAtStart = sharedEpoch(K)
    value = database.read(K)
    atomicallyWithEpochCheck:
        if sharedEpoch(K) == epochAtStart:
            cache.put(K, value)
        else:
            discardStaleFill()

afterCommitInvalidate(K):
    atomically:
        incrementSharedEpoch(K)
        cache.evict(K)
```

Đây là **mã giả**. Để có tính đúng đắn trong nhiều JVM, epoch phải được quản lý tại phạm vi **dùng chung** và thao tác kiểm tra + ghi phải nguyên tử so với tăng epoch + xóa cache. Với Redis Cluster, thiết kế nhiều khóa cần quan tâm hash slot/atomicity; mutex riêng ở từng JVM không cung cấp bảo đảm toàn cục.

Ngay cả khi bỏ qua `put` cũ, Reader có thể **đang giữ `V10` để trả cho client**. Nếu nghiệp vụ yêu cầu phản hồi luôn đọc phiên bản mới sau một mốc commit, cần thêm việc kiểm chứng version, đọc lại dữ liệu hoặc định nghĩa giao thức nhất quán mạnh hơn. Đừng đánh đồng **không làm bẩn cache** với **mọi phản hồi đều mới**.

## 14. Transaction propagation, isolation và những ranh giới ẩn

### 14.1. `REQUIRED` và `REQUIRES_NEW` không giống nhau

Trong Spring:

- Với `Propagation.REQUIRED`, một phương thức có thể **tham gia transaction hiện tại**. Nếu event được đăng ký sau khi phương thức con hoàn thành, nó vẫn thuộc transaction bên ngoài; chỉ được phát sau khi **transaction bên ngoài commit**.
- Với `Propagation.REQUIRES_NEW`, phương thức có thể mở một transaction độc lập và commit trước transaction bên ngoài. Event after-commit của transaction trong có thể đã chạy dù transaction ngoài rollback sau đó. Đây **không phải lỗi** nếu dữ liệu trong thật sự độc lập, nhưng có thể vi phạm kỳ vọng nghiệp vụ nếu thiết kế nhầm ranh giới.
- Với nested transaction/savepoint, quy tắc rollback một phần và thời điểm synchronization cần được kiểm tra theo transaction manager và phiên bản Spring. Không mặc định mọi callback chỉ thuộc phần dữ liệu vừa bị rollback một cách tường minh.

**Tình huống:** hàm xử lý đơn hàng mở transaction ngoài, gọi phương thức lưu sản phẩm với `REQUIRES_NEW`, rồi transaction ngoài thất bại. Nếu lưu sản phẩm đã commit độc lập, invalidation của sản phẩm có thể là hợp lệ dù đơn hàng rollback. Muốn tất cả thay đổi thành một đơn vị nguyên tử, cần xác định lại ranh giới transaction thay vì sửa cache.

### 14.2. Mức cô lập quyết định dữ liệu nào được đọc

`READ_COMMITTED`, `REPEATABLE_READ`, snapshot isolation và cơ chế replica có thể dẫn đến giá trị đọc được khác nhau. Một transaction có thể tự thấy thay đổi chưa commit, hoặc tiếp tục thấy snapshot cũ trong khi transaction khác đã commit bản mới. **Cache không tự hiểu các mức cô lập này.**

Nếu một giá trị đọc trong transaction được cache chia sẻ, phải xét nó:

1. Có phải kết quả của một thay đổi chưa commit không?
2. Có thể đã cũ khi commit của transaction đọc xảy ra không?
3. Có được phép chia sẻ cho request ngoài transaction không?
4. Version nào bảo vệ nó trước thao tác ghi đè cache đến muộn?

Nếu không trả lời được, lựa chọn đơn giản thường là **không cache dùng chung kết quả phụ thuộc vào trạng thái chưa commit**.

## 15. Kiểm thử rollback và cạnh tranh đồng thời

Kiểm thử tuần tự happy-path dễ bỏ sót lỗi. Hãy dùng nguồn dữ liệu và cache thật ở mức tích hợp khi có thể, đồng thời đặt điểm đồng bộ trong test để chủ động tạo thứ tự lỗi.

### 15.1. Test rollback không làm lộ dữ liệu chưa commit

```text
Setup:
  DB[K] = V10 (đã commit)
  Cache[K] = V10

Transaction W:
  BEGIN
  UPDATE K = V11
  yêu cầu cập nhật cache theo thiết kế
  forceRollback()

Assert:
  DB[K] vẫn là V10
  Reader ngoài transaction không nhận V11 từ cache
  Không có event invalidation AFTER_COMMIT cho transaction rollback
```

Nếu dùng transaction-aware decorator, test thêm tình huống `put`/`evict` đang chờ commit. Test qua đúng Spring proxy, transaction manager và cache provider sẽ được dùng trong production; đừng chỉ tạo một mock `CacheManager` khiến callback và rollback không thực thi thật.

### 15.2. Test commit và invalidation

```text
Setup:
  DB[K] = V10; Cache[K] = V10

Transaction W:
  BEGIN
  UPDATE K = V11
  COMMIT

Assert:
  Một lần đọc hợp lệ sau khi invalidation hội tụ
  không tiếp tục trả V10 ngoài giới hạn cam kết.
```

Nếu hệ thống chỉ cam kết eventual consistency, test theo **deadline hội tụ** đã định nghĩa, không dùng giả định "commit xong thì mọi node tức thì có V11".

### 15.3. Test stale fill sau commit

```text
R: Cache miss, DB read => V10, dừng trước cache.put
W: DB update => V11, COMMIT, after-commit invalidation
R: tiếp tục cache.put(V10)

Assert:
  Cache không cho phép V10 trở thành mục hợp lệ
  trong thế hệ/version sau invalidation (nếu hệ thống hứa bảo đảm này).
```

### 15.4. Các lỗi khác cần thử

- Commit database thành công nhưng Redis không truy cập được khi callback invalidation chạy.
- Transaction bị đánh dấu **rollback-only** dù phương thức service không ném lỗi ngay.
- Listener nhận sự kiện **lặp lại** hoặc **sai thứ tự**.
- Một replica ứng dụng không nhận event trong thời gian mất mạng.
- Transaction trong `REQUIRES_NEW` commit, transaction ngoài rollback.
- Reader tải từ read replica chậm hơn primary sau commit.
- Caffeine L1 bị xóa nhưng Redis L2 hoặc L1 ở replica khác còn mục cũ.

## 16. Vận hành: đo những điều quan trọng

| Chỉ số | Câu hỏi cần trả lời |
| --- | --- |
| `db_transaction_commits_total` / `rollbacks_total` | Tần suất commit/rollback và tỷ lệ lỗi |
| `cache_puts_before_commit_total` | Có đường code công bố cache quá sớm không? |
| `after_commit_invalidation_total` / `failures_total` | Những invalidation sau commit có thành công không? |
| `outbox_backlog` / `oldest_event_age_seconds` | Sự kiện đã commit có chậm phát hoặc xử lý không? |
| `cache_served_uncommitted_total` | Có bằng chứng cache trả dữ liệu chưa commit không? |
| `cache_stale_fill_rejected_total` | Bao nhiêu loader bị chặn vì epoch/version đã đổi? |
| `cache_stale_age_seconds` / `version_mismatch_total` | Giá trị cache còn chậm hơn nguồn bao nhiêu? |
| `cache_hit_rate`, `db_qps`, `api_latency_p95_p99` | Biện pháp nhất quán có tác động tới tốc độ và tải nguồn thế nào? |

Các tên metric chỉ là **gợi ý thiết kế**; chúng không tự có sẵn trong Caffeine, Redis hoặc Spring Cache. Việc đo “cache đã trả dữ liệu chưa commit” thường cần **đối chiếu version hoặc log có tương quan**, vì chỉ nhìn hit/miss là không đủ.

Nếu callback invalidation bị lỗi sau khi database commit, hãy ghi log kèm **event ID, khóa, version, transaction/correlation ID** theo giới hạn bảo mật phù hợp. Nên có cảnh báo backlog và quy trình retry/đối soát, thay vì giả định các lệnh cache luôn thành công.

## 17. Bài tập tình huống

**Tình huống A — Giá sản phẩm rollback.** Writer cập nhật `price=1.690.000` trong transaction, `@CachePut` khiến cache chứa giá mới, rồi validation ném exception. Database rollback về `1.590.000`. Hãy chỉ ra request khác có thể thấy gì và vì sao cần hoãn publish. **Gợi ý:** cache không nằm trong transaction database, nên giá mới có thể đã lộ.

**Tình huống B — Xóa quá sớm.** Writer evict cache khi chưa commit, Reader miss và nạp `V10`. Writer commit `V11` nhưng không evict lần nữa. **Gợi ý:** cache còn `V10`; cần invalidation sau commit và kiểm soát stale fill.

**Tình huống C — Listener bị mất sau commit.** Service đã commit `V11` nhưng tiến trình crash trước khi gửi event. **Gợi ý:** một callback after-commit trong RAM không phải hàng đợi bền vững; cân nhắc outbox.

**Tình huống D — Hai transaction lồng nhau.** Transaction ngoài cập nhật đơn hàng; transaction trong `REQUIRES_NEW` sửa tồn kho và commit; transaction ngoài rollback. **Gợi ý:** transaction trong độc lập, không thể mặc định tồn kho rollback cùng đơn hàng. Ranh giới nghiệp vụ phải được xác định trước khi quyết định cache.

### Câu hỏi tự kiểm tra

1. **Rollback** database có tự đảo ngược `cache.put` đã thực thi trên Redis hay Caffeine không? Vì sao?
2. Vì sao `@Cacheable` được gọi trong transaction có thể đưa dữ liệu chưa commit vào cache dùng chung?
3. Sự khác biệt giữa `@CacheEvict(beforeInvocation = false)` và listener `AFTER_COMMIT` là gì?
4. `TransactionAwareCacheManagerProxy` giúp xử lý những thao tác nào, và tại sao nó không đủ để giải quyết một loader mang snapshot cũ?
5. Nếu commit database thành công nhưng listener cache bị lỗi, rollback database có còn xảy ra tự động không? Cơ chế nào giúp phục hồi invalidation?
6. Vì sao kiểm soát **version/epoch** vẫn cần thiết trong một số hệ thống dù đã invalidate sau commit?
7. Một transaction `REQUIRES_NEW` đã commit rồi transaction ngoài rollback. Có thể coi cả hai cùng rollback không?

**Đáp án gợi ý:**

1. **Không.** Database và cache thường là hai tài nguyên có ranh giới giao dịch khác nhau.
2. Transaction có thể tự đọc những thay đổi chưa commit; nếu cache lưu trực tiếp kết quả miss thì kết quả ấy được công bố quá sớm.
3. Mặc định `@CacheEvict` xác định thời điểm so với **lời gọi phương thức**, còn `AFTER_COMMIT` gắn với kết quả commit của transaction.
4. Nó có thể hoãn `put/evict/clear` thông thường đến sau commit; nhưng không xác minh snapshot vừa tải còn mới hoặc bảo đảm thứ tự với mọi transaction khác.
5. Không có rollback tự động cho một commit đã hoàn tất; dùng outbox, retry idempotent và giám sát để phục hồi event.
6. Reader cũ có thể PUT `V10` **sau** khi writer commit `V11` và invalidate; hàng rào phiên bản giúp từ chối ghi cache đến muộn.
7. Không. `REQUIRES_NEW` có ranh giới commit độc lập; cần xét đúng giao dịch nào đã commit.

## 18. Checklist trước khi đưa vào production

- [ ] Xác định **database nào là source of truth** và phiên bản dữ liệu được đọc từ đâu.
- [ ] Không publish cache dùng chung từ dữ liệu **chưa commit**.
- [ ] Có quy tắc rõ cho các đường **read miss**, **update**, **delete**, **cache put**, **cache evict** và **rollback**.
- [ ] Hiểu đúng thời điểm chạy của Spring interceptors và transaction synchronization nếu dùng annotation.
- [ ] Có cơ chế invalidation **sau commit** hoặc cơ chế tương đương theo hợp đồng nhất quán.
- [ ] Nếu không được bỏ sót event, có **outbox/retry**, khử trùng lặp và theo dõi backlog.
- [ ] Nếu không được stale fill, có **version/generation/fence** đủ phạm vi và kiểm tra nguyên tử.
- [ ] Kiểm thử **rollback**, **commit lỗi cache**, **nhiều reader cùng miss**, **multi-replica** và **nested transaction**.
- [ ] Đo **độ mới, sai khác version và tải nguồn** bên cạnh hit rate và độ trễ.

**Kết luận:** Rollback bảo vệ các thay đổi **nằm trong transaction database**, không tự thu hồi giá trị đã ghi sang cache. Thiết kế đúng bắt đầu từ nguyên tắc **không chia sẻ dữ liệu chưa commit**, sau đó chọn cách publish/invalidate gắn với commit, bảo đảm phát sự kiện khi cần và bảo vệ khỏi loader đến muộn. Khi các lớp bảo đảm này được phân biệt rõ, cache trong **DATA_CACHING** mới có thể giảm tải nguồn mà không làm mất kiểm soát tính đúng đắn, độ mới và dung lượng.
