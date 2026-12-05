# Cập nhật nguồn rồi vô hiệu hóa cache trong cache-aside

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích vì sao chiến lược **cache-aside** thường ghi vào nguồn dữ liệu chuẩn trước, sau đó **vô hiệu hóa** (*invalidate/evict*) các bản sao trong cache.
- Phân biệt thời điểm **thực thi lệnh UPDATE** với thời điểm **database transaction commit thành công**; nhận diện rủi ro khi xóa cache quá sớm hoặc quá muộn.
- Mô tả những trạng thái lỗi và race condition khiến cache vẫn có thể trả giá trị cũ dù lệnh xóa đã chạy.
- Triển khai luồng ghi bằng Spring Cache ở mức cơ bản, đồng thời nhận biết khi nào cần transactional outbox, event/CDC, retry và kiểm soát phiên bản.
- Xác định phạm vi key bị ảnh hưởng trên Caffeine local, Redis dùng chung hoặc cache nhiều tầng; kiểm thử và đo được độ trễ đồng bộ.

## 1. Bối cảnh: cache-aside có đường đọc và đường ghi khác nhau

Trong module **DATA_CACHING**, cache được thiết kế để giảm độ trễ và tải lên nguồn dữ liệu nhưng vẫn phải kiểm soát độ đúng, độ mới và dung lượng. Với **cache-aside** (còn gọi là *lazy loading* trong đường đọc), **ứng dụng** chịu trách nhiệm phối hợp giữa cache và nguồn chuẩn; cache không tự phát hiện thay đổi từ database.

Đường đọc điển hình:

1. Tra cứu key trong cache; nếu **hit**, trả bản sao đang được xem là hợp lệ theo chính sách.
2. Nếu **miss**, truy vấn nguồn dữ liệu chuẩn, chẳng hạn database.
3. Đưa kết quả phù hợp vào cache với TTL và giới hạn dung lượng, rồi trả cho người gọi.

Đường ghi theo chiến lược của bài này:

1. Xác thực và kiểm tra điều kiện cập nhật theo quy tắc nghiệp vụ.
2. **Ghi nguồn chuẩn và chỉ coi thay đổi hoàn tất khi transaction commit thành công.**
3. **Vô hiệu hóa các key cache bị ảnh hưởng** để lần đọc sau phải nạp lại từ nguồn mới.

```mermaid
flowchart LR
    C[Người dùng] -->|Lệnh đổi giá| W[Product service]
    W -->|1. UPDATE + COMMIT| DB[(Database: nguồn chuẩn)]
    W -->|2. Evict sau commit| K[(Cache)]
    Q[Request đọc tiếp theo] --> R[Read path]
    R -->|Tra cứu| K
    R -->|Miss thì nạp lại| DB
```

Vì vậy, **cache-aside với invalidation** không yêu cầu đường ghi tính toán rồi ghi ngay bản sao mới vào cache. Khi nguồn thay đổi, ứng dụng xóa bản sao cũ; lần đọc tiếp theo tự tải giá trị hiện hành. Đây là cách tiếp cận hữu ích khi số lượng lần đọc lớn hơn số lần ghi và không muốn duy trì logic cập nhật value giống nhau ở hai nơi.

### Từ vựng cần phân biệt

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Source of truth** | Nguồn có thẩm quyền xác định giá trị hợp lệ, ví dụ record đã commit trong database |
| **Cache key** | Định danh của bản sao, ví dụ `product:v2:tenant-9:42` |
| **Invalidation / eviction chủ động** | Xóa entry do dữ liệu nguồn đã đổi, bất kể entry còn TTL hay không |
| **Expiration / TTL** | Làm entry hết hiệu lực theo thời gian; thường là cơ chế dự phòng, không chứng minh dữ liệu còn đúng trước lúc hết hạn |
| **Cache miss / refill** | Không tìm thấy giá trị hợp lệ trong cache; phải đọc nguồn và có thể nạp lại |
| **Stale read** | Đọc được bản sao không còn phản ánh trạng thái hợp lệ mới nhất theo hợp đồng nghiệp vụ |
| **Write-through** | Một cách tổ chức đường ghi nhằm cập nhật nguồn và cache theo quy trình của hệ thống; khác với việc chỉ xóa cache rồi nạp khi cần |

## 2. Vì sao ghi nguồn trước, xóa cache sau?

Giả sử sản phẩm `42` có giá `100.000đ` trong database và Redis. Người quản trị yêu cầu đổi giá thành `120.000đ`.

### 2.1. Trình tự mong muốn khi không có lỗi

| Thời điểm | Nguồn chuẩn | Cache | Hành động |
| --- | --- | --- | --- |
| T0 | 100.000đ | 100.000đ | Giá đang được phục vụ |
| T1 | Transaction đang cập nhật | 100.000đ | Kiểm tra quy tắc, chuẩn bị UPDATE |
| T2 | **120.000đ, đã commit** | 100.000đ | Thay đổi nghiệp vụ đã có hiệu lực |
| T3 | 120.000đ | **Key đã bị xóa** | Invalidation hoàn tất |
| T4 | 120.000đ | 120.000đ | Cache miss; request đọc nguồn và nạp lại |

Khoảng **T2–T3** là *cửa sổ không đồng bộ*: một request có thể vẫn đọc giá 100.000đ từ cache. Đây là sự đánh đổi cần nêu trong hợp đồng độ mới. Nếu cần chốt giá khi thanh toán, đường quyết định phải dùng nguồn hoặc quy trình xác nhận giá có thẩm quyền, không dựa chỉ vào giá cache hiển thị.

### 2.2. Xóa cache trước rồi mới commit gây rủi ro gì?

Giả sử luồng ghi làm ngược thứ tự:

1. Writer xóa `product:42` khỏi cache.
2. Request R đọc thấy cache miss.
3. R hỏi database khi transaction ghi **chưa commit**, nhận lại giá **100.000đ**.
4. R nạp giá cũ vào cache.
5. Writer commit giá **120.000đ** và không xóa cache lần nữa.

Kết quả: database đã mới, cache lại chứa giá cũ. Nếu writer rollback, xóa cache sớm còn gây miss không cần thiết. Đây là lý do nên gắn invalidation với **commit thành công**, thay vì gọi lệnh xóa ngay trước câu UPDATE hoặc trước khi database xác nhận transaction.

### 2.3. Ghi ngay value mới vào cache có tốt hơn xóa không?

Không nhất thiết. Nếu thực hiện `UPDATE database` rồi `SET cache = value mới`, ta phải tự quyết định value nào là kết quả chuẩn, cập nhật tất cả các dạng projection liên quan và xử lý sự kiện/ghi đến sai thứ tự. Một phép cập nhật giá có thể ảnh hưởng:

- `productDetail:{tenant}:{id}`;
- `displayPrice:{tenant}:{market}:{id}`;
- danh sách sản phẩm theo bộ lọc hoặc kết quả tìm kiếm;
- tổng giá hiển thị trong giỏ hàng.

Xóa các entry bị ảnh hưởng thường đơn giản hơn so với tính lại ngay toàn bộ bản sao. Tuy nhiên, **cần biết đầy đủ tập key bị ảnh hưởng**. Xóa một key chi tiết sản phẩm không thể tự vô hiệu hóa các kết quả danh sách chứa sản phẩm đó.

## 3. “Ghi nguồn xong” phải hiểu là “đã commit”

Trong một transaction, câu lệnh UPDATE có thể thực hiện nhưng sau đó bị rollback vì ràng buộc dữ liệu, lỗi kiểm tra nghiệp vụ hoặc sự cố khác. Nếu lệnh invalidation đã chạy khi transaction chưa commit, lần đọc mới có thể lấy dữ liệu cũ và nạp lại cache trước khi transaction kết thúc.

Phân biệt:

| Mốc | Có thể coi dữ liệu chuẩn đã thay đổi? | Có nên phát invalidation coi như đã đổi? |
| --- | --- | --- |
| Bắt đầu transaction | Chưa | Không |
| UPDATE trả về số dòng đã sửa | **Chưa chắc**; transaction chưa commit | Không |
| Transaction rollback | Không | Không cần vì thay đổi không tồn tại |
| Transaction commit thành công | Có, theo bảo đảm của database | Có |
| Lệnh xóa cache thành công | Cache key đã bị xóa tại provider tương ứng | Đã giảm cửa sổ stale, nhưng vẫn cần xét race/concurrency |

### Cẩn trọng với `@Transactional` và `@CacheEvict`

Ví dụ thường thấy:

```java
@Transactional
@CacheEvict(cacheNames = "productById", key = "#tenantId + ':' + #id")
public void updateProduct(String tenantId, long id, ProductUpdate update) {
    repository.update(tenantId, id, update);
}
```

**Không nên suy ra chỉ từ hai annotation rằng lệnh evict chắc chắn diễn ra sau khi database commit.** Spring AOP dùng các interceptor cho transaction và cache; thứ tự advice, cấu hình transaction-aware cache và đường gọi thực tế quyết định lúc xóa. Hơn nữa, nếu dùng `beforeInvocation = true`, cache eviction có thể chạy trước phương thức ngay cả khi sau đó database cập nhật thất bại.

Đối với yêu cầu “chỉ xóa sau commit”, hãy **thiết kế rõ ràng điểm sau commit** và kiểm tra trong ứng dụng thực tế. Một lựa chọn cơ bản là phát sự kiện trong transaction rồi xử lý ở `AFTER_COMMIT`; với yêu cầu không mất thông báo khi process chết thì cần cơ chế bền vững hơn, chẳng hạn transactional outbox.

## 4. Ví dụ Spring: invalidate sau commit

Ví dụ dưới đây mô tả một dịch vụ sản phẩm có cache theo tenant và productId. Nguồn chuẩn là database, key cache chung có cấu trúc `tenantId:productId`. Mỗi lần đổi giá thành công, ứng dụng phát sự kiện nội bộ và xóa cache **sau khi transaction commit**.

### 4.1. Đường đọc sử dụng cache-aside

```java
@Service
public class ProductReadService {
    private final ProductRepository repository;

    public ProductReadService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productById",
        key = "#tenantId + ':' + #id"
    )
    public ProductView findProduct(String tenantId, long id) {
        return repository.findView(tenantId, id)
            .orElseThrow(() -> new ProductNotFoundException(id));
    }
}
```

`@Cacheable` giúp trả entry nếu có và gọi repository khi miss. Nó **không tự quyết định TTL hoặc max entries**; các chính sách ấy do `CacheManager` và provider (Caffeine, Redis...) đảm nhiệm. Với multi-tenant, kiểm tra quyền truy cập phải diễn ra ở đường API thích hợp: thêm `tenantId` vào key không thay thế kiểm tra người gọi được phép đọc tenant.

### 4.2. Đường ghi trong database transaction

```java
public record ProductChanged(String tenantId, long productId) {}

@Service
public class ProductWriteService {
    private final ProductRepository repository;
    private final ApplicationEventPublisher events;

    public ProductWriteService(
            ProductRepository repository,
            ApplicationEventPublisher events) {
        this.repository = repository;
        this.events = events;
    }

    @Transactional
    public void changePrice(
            String tenantId, long id, BigDecimal newPrice) {
        if (newPrice.signum() < 0) {
            throw new IllegalArgumentException("Negative price");
        }

        int changed = repository.updatePrice(tenantId, id, newPrice);
        if (changed != 1) {
            throw new ProductNotFoundException(id);
        }

        // Sự kiện được phát khi transaction còn hiệu lực;
        // listener AFTER_COMMIT sẽ chỉ xử lý sau commit.
        events.publishEvent(new ProductChanged(tenantId, id));
    }
}
```

Lưu ý: việc xử lý ở `AFTER_COMMIT` giả định method `changePrice` chạy thông qua Spring transaction proxy với transaction đang hoạt động. **Self-invocation** (method trong cùng bean gọi method `@Transactional` của chính nó) có thể bỏ qua proxy. Tất cả đường ghi ngoài API này, như batch import hay SQL trực tiếp, cũng phải tuân theo hợp đồng phát thay đổi.

### 4.3. Lắng nghe sau commit và xóa key

```java
@Component
public class ProductCacheInvalidator {
    private final CacheManager cacheManager;

    public ProductCacheInvalidator(CacheManager cacheManager) {
        this.cacheManager = cacheManager;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void onProductChanged(ProductChanged event) {
        Cache cache = cacheManager.getCache("productById");
        if (cache == null) {
            throw new IllegalStateException("Cache not configured");
        }
        String key = event.tenantId() + ":" + event.productId();
        cache.evict(key);
    }
}
```

Với transaction Spring thông thường, listener `AFTER_COMMIT` chỉ được gọi sau commit thành công. Nếu transaction rollback, listener không thực hiện invalidation. Cần bảo đảm key do đường đọc tạo và key do listener xóa **khớp tuyệt đối** về namespace, thứ tự thành phần, tenant và serialization. Khi cache provider là Caffeine local, listener chạy tại một instance **không xóa bản sao ở instance khác**; Redis dùng chung giảm vấn đề phạm vi này, nhưng không làm database và Redis cùng transaction.

**Giới hạn cốt lõi của ví dụ:** nếu database đã commit nhưng Redis không nhận lệnh evict, process bị dừng, hoặc listener lỗi, sự kiện nội bộ này **không có bảo đảm lưu bền và retry tự động**. Commit database cũng không thể bị rollback chỉ vì invalidation hậu commit thất bại. Một exception phát ra sau commit có thể khiến client hiểu nhầm request lỗi dù dữ liệu thực tế đã được cập nhật; cần xác định rõ phản hồi lỗi và cơ chế idempotency cho lệnh ghi.

## 5. Lệnh xóa thất bại sau khi nguồn đã commit

Xét tình huống:

1. Database commit giá mới thành công.
2. Ứng dụng gọi Redis `DEL` hoặc `cache.evict(key)`.
3. Mạng bị lỗi hoặc Redis quá tải; ứng dụng nhận timeout.
4. Bản sao cũ có thể vẫn tồn tại trong Redis.

Ở bước 3 có hai khả năng: lệnh xóa **chưa chạy** hoặc **đã chạy nhưng phản hồi bị mất**. Một thao tác xóa key thường mang tính *idempotent* (thực hiện lặp vẫn đạt trạng thái key không tồn tại), nên retry hợp lý; tuy nhiên **retry đồng bộ vô hạn** gây thêm tải và không bảo đảm giải quyết được lỗi kéo dài.

Các lựa chọn cần thiết kế:

| Phương án | Công dụng | Hạn chế |
| --- | --- | --- |
| TTL dự phòng | Entry cũ có cơ hội hết hạn ngay cả khi miss invalidation | Độ cũ có thể tồn tại trong khoảng TTL; refresh từ replica trễ/race có thể nạp lại bản cũ |
| Retry có backoff | Khôi phục lỗi mạng hoặc quá tải tạm thời | Cần giới hạn số lần, lưu trạng thái thất bại và quan sát |
| Durable event / transactional outbox | Không mất ý định thông báo khi app chết ngay sau commit | Consumer vẫn có độ trễ; phải xử lý trùng và retry |
| CDC theo commit | Theo dõi những thay đổi ghi vào database, kể cả một số đường ngoài API | Cần quản lý log, thứ tự, độ trễ và mapping key |
| Đối soát theo phiên bản | Phát hiện cache lệch nguồn và buộc làm mới | Tăng truy vấn hoặc metadata; cần chọn mẫu và tần suất phù hợp |
| Đọc nguồn ở thao tác quyết định | Bảo đảm theo quy tắc nghiệp vụ khi cache có thể stale | Có chi phí latency/tải nguồn lớn hơn |

### Transactional outbox: tránh mất ý định phát invalidation

Một thiết kế đáng cân nhắc khi tính đúng và độ mới quan trọng là ghi thay đổi nghiệp vụ **và bản ghi outbox trong cùng transaction database**:

```sql
BEGIN;

UPDATE product
SET price = :newPrice,
    version = version + 1
WHERE tenant_id = :tenantId
  AND id = :productId;

INSERT INTO outbox (
    event_id, event_type, aggregate_id, payload, created_at
) VALUES (
    :eventId,
    'ProductChanged',
    :productId,
    :eventPayload,
    CURRENT_TIMESTAMP
);

COMMIT;
```

Đây là **mã SQL mô tả quy trình**; phiên bản production cần kiểm tra đúng số dòng UPDATE, tránh chèn event khi đối tượng không tồn tại, bổ sung tenant/phiên bản và định nghĩa payload theo schema thật. Publisher đọc outbox đã commit rồi gửi sự kiện tới broker/consumer; chỉ đánh dấu đã phát sau khi xác nhận đủ theo hợp đồng. Consumer xác định đúng key và evict; nếu lỗi thì retry, đưa sự kiện khó xử lý sang quy trình khắc phục và tạo cảnh báo.

```mermaid
sequenceDiagram
    participant U as Client
    participant P as Product write API
    participant DB as DB + outbox
    participant B as Event bus
    participant X as Cache consumer
    participant K as Redis
    U->>P: Đổi giá
    P->>DB: UPDATE + INSERT outbox cùng transaction
    DB-->>P: COMMIT
    P-->>U: Thành công theo hợp đồng ghi
    DB-->>B: Publisher gửi event đã commit
    B-->>X: ProductChanged
    X->>K: DEL key liên quan
    K-->>X: Kết quả evict
    X-->>B: ACK sau xử lý thành công
```

Outbox giúp đảm bảo **khi database đã commit thì vẫn còn dấu vết cần gửi** (trong phạm vi bảo đảm bền vững của database). Nó **không làm việc xóa cache xảy ra cùng thời điểm commit**; hệ thống chuyển sang cơ chế hội tụ sau một khoảng trễ. Consumer nên hỗ trợ thông báo trùng, xử lý lại và theo dõi *outbox age* hoặc *consumer lag*.

## 6. Race condition: xóa đúng thứ tự vẫn có thể có dữ liệu cũ

Thứ tự “commit rồi evict” là quy tắc quan trọng, nhưng **chưa đủ** để ngăn mọi lần đọc stale.

### 6.1. Read–write race khi cache miss

Giả sử cache đang trống:

| Thời điểm | Request đọc R | Request ghi W |
| --- | --- | --- |
| T1 | Cache miss, đọc database được giá cũ `version=1` | — |
| T2 | Đang xử lý, chưa put cache | UPDATE và **commit** giá mới `version=2` |
| T3 | — | Evict key thành công |
| T4 | R **put giá cũ** `version=1` vào cache | — |
| T5 | Request khác hit giá cũ | — |

Ở T3, cache thực sự đã bị xóa; tuy vậy request R nạp lại dữ liệu cũ **sau lệnh xóa**, tạo bản sao stale mới. Lỗi này không phụ thuộc Redis bị lỗi hay không. Với cache-aside tự viết, thao tác `get → load source → put` không mặc nhiên nguyên tử với một writer khác.

### 6.2. Những lựa chọn giảm rủi ro

- **Dùng version của nguồn:** mang `version` hoặc thời điểm hiệu lực tăng đơn điệu theo mỗi lần commit. Có thể từ chối ghi một bản sao **cũ hơn một phiên bản tối thiểu đáng tin cậy** bằng thao tác có điều kiện nguyên tử. Chỉ thêm field `version` vào value chưa giải quyết được race, đặc biệt khi cache trống.
- **Phối hợp theo key:** sử dụng khóa/điều phối load và invalidation hoặc cơ chế *generation token*; phải định nghĩa xử lý timeout, lock hết hạn, crash và nhiều instance. Một khóa local không đủ nếu các instance cùng ghi Redis.
- **TTL có giới hạn và không gia hạn vô hạn:** giảm thời gian một entry stale tồn tại, nhưng không bảo đảm nhất quán tức thời.
- **Đọc nguồn tại quyết định quan trọng:** giá hiển thị có thể chấp nhận trễ ngắn, nhưng tính giá chốt đơn hoặc giữ chỗ tồn kho phải dùng quy tắc ở nguồn có thẩm quyền.
- **Delayed double deletion:** một số hệ thống evict sau commit rồi evict lại sau một độ trễ có kiểm soát, nhằm giảm xác suất giữ lại bản nạp cũ. Đây là biện pháp giảm rủi ro, **không chứng minh tính đúng tuyệt đối**, cần xem độ trễ, tải và tình trạng mất sự kiện.

### 6.3. Hai lần ghi cạnh tranh và event đến sai thứ tự

Giả sử W1 commit `version=2` rồi W2 commit `version=3`. Vì mạng hoặc worker retry, sự kiện `version=3` có thể được xử lý trước `version=2`. Nếu consumer **chỉ evict**, một lệnh evict cũ đến muộn có thể xóa entry đang mới và gây cache miss thêm, nhưng bản thân lệnh xóa thường không đưa dữ liệu cũ vào cache. Nếu consumer **refresh bằng value mang trong event**, sự kiện version 2 đến sau có thể ghi đè version 3.

Do đó:

1. Event nên mang `eventId`, định danh đối tượng và `sourceVersion` khi cần.
2. Consumer phải xử lý trùng và retry; với thao tác **ghi value** cần bảo vệ chống ghi lùi phiên bản.
3. Đường đọc nạp lại từ nguồn được lựa chọn phải cân nhắc **read replica lag**; truy vấn replica trễ sau invalidation có thể trả giá trị cũ.
4. Với đối tượng bị xóa, cần xem cả negative caching, key của danh sách liên quan và các bản sao cũ đang tồn tại.

## 7. Invalidate đúng tập key, không chỉ một key dễ thấy

Một thay đổi ở nguồn có thể ảnh hưởng nhiều dạng cache:

| Thay đổi | Những bản sao có thể bị ảnh hưởng | Cách xác định phạm vi |
| --- | --- | --- |
| Đổi tên sản phẩm | Product detail, search result, danh sách gợi ý | Mapping phụ thuộc từ sản phẩm tới projection |
| Đổi giá sản phẩm | Giá theo tenant/market/currency, product detail, giỏ hiển thị | Quy tắc giá và các tổ hợp key |
| Thay đổi tồn kho | Số lượng hiển thị, trạng thái “còn hàng” | Inventory owner xác định phần hiển thị cần làm mới |
| Xóa sản phẩm | Product detail, negative cache, index/danh sách liên quan | Xóa tất cả bản sao/entry phụ thuộc theo hợp đồng |
| Thay đổi quy tắc chiết khấu | Có thể ảnh hưởng hàng loạt sản phẩm | Chọn invalidation theo namespace/version hoặc TTL, tránh xóa từng key vô hạn |

**Thiết kế key** phải bao gồm những tham số làm thay đổi kết quả. Ví dụ `price:{tenantId}:{market}:{currency}:{productId}`; event `ProductChanged(productId)` không đủ thông tin để xác định tất cả key giá nếu có nhiều tenant/market/currency. Với danh sách tìm kiếm có tổ hợp filter, sort và page, không thể suy ra toàn bộ key chỉ từ productId nếu không có chỉ mục phụ thuộc hoặc cơ chế phiên bản namespace.

Các phương án vận hành:

- Duy trì mapping các key phụ thuộc khi số lượng vừa phải.
- Tách value thay đổi nhanh khỏi các projection lớn để giảm số key phải evict.
- Dùng namespace version (ví dụ `search:v5`) cho thay đổi diện rộng, kèm kế hoạch thu hồi version cũ và ngân sách bộ nhớ.
- Dùng TTL thích hợp cho các kết quả truy vấn gần như không thể invalidation chính xác; diễn giải rõ cửa sổ stale.
- Phát sự kiện chứa **ý nghĩa thay đổi** từ owner của nguồn; consumer của từng projection quyết định key cần xóa. Không nên buộc service nguồn biết mọi key cache riêng của consumer.

Đối với dữ liệu cá nhân hoặc phân quyền, phải tuân thủ chính sách xóa/thu hồi theo nghiệp vụ. TTL dài có thể không được phép là phương án duy nhất khi quyền truy cập vừa bị thu hồi.

## 8. Redis, Caffeine và nhiều instance: evict tác động đến đâu?

### Caffeine local

Giả sử có ba instance API (A, B, C), mỗi instance có cache Caffeine riêng. Nếu request ghi chạy trên A và `@CacheEvict` xóa entry trên A, B và C **vẫn có thể trả bản sao cũ**. Cần:

- Phát tín hiệu invalidation tới từng instance bằng pub/sub, message bus hoặc cơ chế phối hợp phù hợp.
- Xác định hành vi khi một instance đang offline hoặc bỏ lỡ sự kiện, cùng TTL dự phòng.
- Cân nhắc cache local có phù hợp với yêu cầu độ mới khi scale theo nhiều process hay không.

### Redis dùng chung

Nếu tất cả instance dùng cùng namespace Redis, một lệnh `DEL key` thành công trên Redis primary có hiệu lực đối với key lưu tại đó. Nhưng database và Redis vẫn có hai điểm commit khác nhau; không có transaction chung mặc định. Ngoài ra, nếu luồng đọc đi qua Redis replica, cần hiểu độ trễ replication và các bảo đảm nhất quán của cấu hình đang dùng.

### Hai tầng Caffeine → Redis

Với cache L1 local + L2 Redis:

```text
request → Caffeine (L1) → Redis (L2) → Database
```

Chỉ xóa L2 không ngăn request hit L1 cũ. Chỉ xóa L1 của writer không ngăn instance khác hit L1. Hợp đồng cần xác định:

1. Những tầng nào phải bị invalidation khi nguồn commit.
2. Cơ chế thông báo tới toàn bộ instance, bao gồm instance vừa khởi động lại.
3. TTL và version của mỗi tầng; thứ tự refill và cách xử lý nếu một tầng mất kết nối.
4. Metric về độ trễ xóa tại từng tầng, không chỉ số lệnh `DEL` thành công trên Redis.

Việc chọn Redis giúp giảm vấn đề cache local không đồng bộ giữa các process, nhưng không thay thế thiết kế invalidation theo nguồn và khả năng phục hồi.

## 9. Chọn mức độ nhất quán theo nghiệp vụ

Cache-aside + invalidation là cách tối ưu đọc thường dựa trên **nhất quán cuối cùng** (*eventual consistency*) giữa nguồn chuẩn và bản sao. Mức độ phù hợp tùy dữ liệu:

| Dữ liệu | Chấp nhận stale? | Thiết kế gợi ý |
| --- | --- | --- |
| Mô tả sản phẩm | Có thể chấp nhận trong thời gian có giới hạn | Evict sau commit + TTL dự phòng |
| Giá hiển thị | Có thể chấp nhận trong giới hạn nhỏ tùy chính sách | Event invalidation, theo dõi lag; chốt đơn xác minh tại nguồn |
| Điểm đánh giá | Thường chấp nhận trễ ngắn | TTL + invalidation/batch recomputation |
| Tồn kho khi đặt giữ hàng | Không được dựa vào bản stale để quyết định | Kiểm tra và đặt giữ chỗ bằng thao tác có tính nguyên tử ở nguồn |
| Quyền truy cập bị thu hồi | Có thể cần hiệu lực ngay theo chính sách bảo mật | Quy trình thu hồi/quyết định quyền ở nơi có bảo đảm cần thiết |

Cần phân biệt **read-your-writes** (người vừa ghi đọc thấy chính thay đổi của mình) với việc **mọi request đều đọc mới ngay**. Sau khi update thành công, API có thể trả về entity đã commit trực tiếp cho người ghi, hoặc buộc lượt đọc quan trọng theo session bỏ qua cache cho đến khi phiên bản đáp ứng ngưỡng. Tuy nhiên yêu cầu này phải được ghi trong hợp đồng, không thể mặc nhiên suy ra từ `@CacheEvict`.

TTL cũng không đồng nghĩa cam kết “stale tối đa đúng TTL” trong mọi kiến trúc: có thể nạp từ read replica trễ, thực hiện stale-while-revalidate hoặc bị race khiến bản cũ tái xuất hiện. Muốn đưa ra SLO độ mới, cần đo và nêu giả thiết rõ ràng.

## 10. Tính đến cache stampede và dung lượng khi xóa cache

Invalidation có chi phí. Nếu xóa một key nóng, hàng nghìn request đến cùng lúc có thể cùng thấy miss rồi truy vấn nguồn, tạo **cache stampede**. Nếu một đợt import làm hàng trăm nghìn key mất hiệu lực, tải refill có thể vượt năng lực database.

Các biện pháp cần cân nhắc:

- **Single-flight/đồng bộ tải** theo key để nhiều request chia sẻ một tác vụ nạp; trong nhiều instance cần cân nhắc phạm vi điều phối.
- **Giới hạn số lượt tải đồng thời** và timeout hợp lý, tránh retry dồn dập khi nguồn quá tải.
- **Prefetch/warm-up có chọn lọc** cho các key nóng sau đợt invalidation lớn.
- **TTL jitter** để các key không đồng loạt hết hạn; đây là giải pháp cho expiration stampede, không thay thế invalidation khi dữ liệu đổi.
- **Admission/eviction policy** để không nạp quá nhiều entry ít được đọc lại, chiếm dung lượng cache hữu ích.
- **Phân loại theo mức độ chấp nhận stale**: stale-while-revalidate chỉ phù hợp nếu nghiệp vụ cho phép trả bản cũ trong lúc tải lại.

Với write-heavy workload, xóa rồi lập tức nạp lại mỗi lần đọc có thể làm hit ratio thấp và tăng tải nguồn. Khi đó phải đánh giá xem cache-aside có phù hợp, nên điều chỉnh TTL, cache những projection đọc nhiều, hay chuyển sang một chiến lược ghi khác cho từng loại dữ liệu.

## 11. Kiểm thử để xác minh thứ tự commit–invalidate

Chỉ kiểm thử tuần tự “UPDATE → evict → GET” không đủ. Nên kiểm tra cả luồng lỗi và cạnh tranh:

| Tình huống | Thiết lập | Điều cần xác minh |
| --- | --- | --- |
| Commit thành công | Ghi giá mới, listener chạy | Event/evict chỉ xảy ra sau commit; lần đọc miss nạp dữ liệu mới |
| Transaction rollback | UPDATE rồi ném exception để rollback | Cache không bị evict như thể nguồn đã đổi; không phát sự kiện đã commit |
| Redis timeout sau commit | Cho cache evict lỗi hoặc mất mạng | Database vẫn có dữ liệu mới; retry/outbox/TTL phục hồi theo thiết kế |
| Process chết ngay sau commit | Ngắt ứng dụng trước khi callback evict hoàn tất | Nếu dùng outbox, sự kiện đã commit vẫn tồn tại để publisher tiếp tục |
| Đọc trúng cửa sổ T2–T3 | Làm chậm evict sau commit | Hành vi stale phù hợp giới hạn nghiệp vụ, có metric đo độ trễ |
| Reader refill chậm | R đọc version cũ, dừng trước put; W commit và evict; R mới put | Phát hiện stale-refill race; kiểm tra chiến lược version/TTL |
| Hai writer liên tục | Commit v2 rồi v3, đảo thứ tự event | Không để event cũ ghi giá trị cũ lên cache |
| Multi-instance Caffeine | Writer chạy trên A, client đọc trên B | B nhận invalidation hoặc hết TTL theo hợp đồng |
| Thay đổi dữ liệu ngoài API | Batch job hoặc SQL có kiểm soát thay đổi nguồn | Luồng event/CDC hoặc kế hoạch đối soát vẫn bao phủ |
| Invalidate key liên quan | Đổi giá sản phẩm xuất hiện trong danh sách | Không còn projection stale ngoài những gì hợp đồng cho phép |
| Hàng loạt key bị xóa | Cập nhật nhiều sản phẩm đồng thời | Database QPS và p95/p99 vẫn nằm trong giới hạn |

### Phân biệt lỗi trước và sau commit

Nếu UPDATE thất bại **trước commit**, client có thể retry một cách phù hợp với quy tắc nghiệp vụ vì thay đổi chưa có hiệu lực. Nếu client thấy timeout **sau khi server đã commit**, thực tế không chắc lần ghi có thành công hay không; nên dùng **idempotency key** hoặc khóa nghiệp vụ/phiên bản cho lệnh ghi nhạy cảm để tránh vô ý áp dụng hai lần. Đừng giả định mọi exception từ phương thức được đánh dấu `@Transactional` đều có nghĩa database đã rollback, đặc biệt nếu lỗi phát sinh từ tác vụ hậu commit.

## 12. Quan sát chất lượng đồng bộ và hiệu quả cache

Một cache có hit ratio cao vẫn có thể trả dữ liệu cũ. Cần đo cả tốc độ và thời gian hội tụ về nguồn:

| Metric | Câu hỏi vận hành |
| --- | --- |
| `cache_hit_ratio`, `cache_miss_ratio` | Invalidation có làm tỷ lệ miss tăng quá mức? |
| `api_latency_p95/p99` | Đường đọc/ghi có đáp ứng SLO? |
| `database_queries_per_second` | Refill có tăng tải nguồn ngoài dự kiến? |
| `cache_eviction_failures`, `retry_count` | Có sự kiện nào chưa xóa được cache? |
| `commit_to_invalidation_lag_ms` | Từ lúc commit đến khi cache key bị xóa mất bao lâu? |
| `outbox_oldest_pending_age` / `consumer_lag` | Có cập nhật nào bị kẹt trong luồng phát sự kiện? |
| `cache_version_mismatch_rate` | Mẫu bản sao có version thấp hơn nguồn chuẩn không? |
| `cache_memory_used`, `eviction_rate` | Cache có giữ được dữ liệu hữu ích trong giới hạn dung lượng? |
| `source_load_concurrency` | Đang có bao nhiêu lượt refill đồng thời? |

**Quan sát riêng theo key/namespace/tenant khi phù hợp** sẽ giúp biết nhóm nào gây trễ. Tránh tạo nhãn metric riêng cho mọi productId hoặc giá trị key đầy đủ: cardinality của hệ thống metric có thể tăng mạnh. Để điều tra từng key, có thể dùng log/trace có lấy mẫu và kiểm soát dữ liệu nhạy cảm.

Khi đo `commit_to_invalidation_lag_ms` qua nhiều service, độ lệch đồng hồ là một yếu tố cần xét; ưu tiên timestamp đáng tin cậy và tách thời gian chờ publisher/broker/consumer khi cần. Đối soát version với nguồn trên một tập mẫu cũng có chi phí truy vấn, nên phải xác định ngân sách đo.

## 13. Bài tập thực hành: thay đổi giá sản phẩm

Một Product API chạy **ba instance** với Caffeine local phía trước Redis. Mỗi entry có TTL 5 phút. Người quản trị đổi giá sản phẩm `42` từ 100.000đ thành 120.000đ; giá hiển thị cho phép stale ngắn nhưng giá chốt đơn phải đúng theo Pricing. Sự kiện thay đổi được chuyển bất đồng bộ từ Pricing tới Product API.

**Yêu cầu:**

1. Vẽ sơ đồ cập nhật nguồn và invalidation, ghi rõ vị trí **commit**, nơi lưu outbox và thành phần chịu trách nhiệm xóa L1/L2.
2. Nếu chỉ evict Redis sau commit, instance B vẫn trả giá cũ ở Caffeine, tại sao? Đề xuất cơ chế làm mới phù hợp.
3. Nếu database commit thành công nhưng publisher bị dừng 2 phút, outbox giúp giải quyết vấn đề gì và **không** giải quyết được điều gì?
4. Xây dựng lịch sự kiện R/W chứng minh `commit → evict` vẫn có thể bị reader ghi cache cũ trở lại.
5. Đề xuất hai test: một test cho rollback và một test cho stale-refill race.
6. Đặt metric hoặc cảnh báo cho invalidation lag, retry, tỷ lệ dữ liệu stale và QPS nguồn khi nhiều key cùng miss.
7. Giải thích vì sao Checkout phải kiểm tra giá tại Pricing hoặc một cơ chế có thẩm quyền, dù trang sản phẩm hiển thị đã cập nhật.

**Gợi ý đáp án:** Cần có đường ghi commit ở Pricing; sự kiện được lưu bền/đưa qua bus; Product consumer xóa cache theo mọi tầng có bản sao; Redis không tự xóa Caffeine trên từng process. Outbox giữ lại ý định phát sau commit nhưng không khiến các bản sao đồng bộ tức thời. Stale-refill race xảy ra khi reader đọc giá cũ trước commit rồi put cache sau invalidation. Giá chốt đơn là quyết định nghiệp vụ và không thể dựa vào một bản sao có cửa sổ stale.

## 14. Checklist triển khai

- [ ] Đã xác định nguồn chuẩn và tất cả đường ghi (API, batch, admin, import/CDC).
- [ ] Ghi nguồn trong transaction và chỉ coi thay đổi có hiệu lực sau commit.
- [ ] Invalidation chỉ chạy cho thay đổi đã commit; đã kiểm tra đúng thứ tự Spring cache/transaction advice.
- [ ] Cache key khớp giữa reader và invalidator, bao gồm tenant, version schema và ngữ cảnh.
- [ ] Đã xác định mọi projection/danh sách phụ thuộc có thể trở thành stale.
- [ ] Có retry/outbox/CDC hoặc phương án phục hồi khi evict sau commit thất bại.
- [ ] Có TTL dự phòng và hợp đồng rõ về mức stale chấp nhận được.
- [ ] Đã xử lý read-refill race, event trùng/sai thứ tự và nguồn đọc replica trễ theo yêu cầu.
- [ ] Đã xác định phạm vi invalidation khi có Caffeine local, Redis hoặc cache nhiều tầng.
- [ ] Có giới hạn refill đồng thời và chống cache stampede sau invalidation lớn.
- [ ] Những quyết định nghiệp vụ không cho phép stale vẫn kiểm tra ở nguồn có thẩm quyền.
- [ ] Đo được commit-to-invalidation lag, lỗi/retry, stale, hit/miss, latency, tải nguồn và dung lượng.
- [ ] Có test commit, rollback, timeout, nhiều instance và cập nhật đồng thời.

## Kết luận

Trong cache-aside, **cập nhật nguồn chuẩn và commit thành công, sau đó vô hiệu hóa các bản sao bị ảnh hưởng** là một chiến lược ghi đơn giản và thực dụng. Nó giúp giảm việc duy trì nhiều bản sao được cập nhật trực tiếp, nhưng không tạo transaction chung giữa database và cache. Muốn vận hành đáng tin cậy phải thiết kế điểm sau commit, khả năng phục hồi khi invalidation lỗi, phạm vi key ở mọi tầng cache, race giữa đọc và ghi, cùng mức độ stale được nghiệp vụ chấp nhận. Việc đo đồng thời hiệu năng và độ mới giúp xác nhận cache thực sự giảm độ trễ và tải nguồn mà vẫn giữ được tính đúng đắn.
