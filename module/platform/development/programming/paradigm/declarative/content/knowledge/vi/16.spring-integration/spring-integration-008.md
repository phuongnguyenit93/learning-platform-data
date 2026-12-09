# Khai báo giao dịch, bộ nhớ đệm hoặc thử lại và phạm vi bảo đảm thực tế

Spring cho phép mô tả một số chính sách ứng dụng bằng annotation thay vì tự viết toàn bộ mã điều phối ở từng nơi. Ví dụ, `@Transactional` khai báo ranh giới giao dịch, `@Cacheable` khai báo kết quả phương thức có thể được lấy từ cache, còn `@Retryable` khai báo lời gọi có thể được thử lại khi gặp lỗi phù hợp.

Đây là một dạng lập trình khai báo: mã nguồn nêu chính sách mong muốn, còn Spring infrastructure, proxy, transaction manager, cache provider hoặc retry interceptor thực hiện chính sách đó. Annotation không tự tạo ra mọi bảo đảm. Kết quả thực tế phụ thuộc vào bean có được Spring quản lý không, lời gọi có đi qua proxy không, loại tài nguyên được sử dụng, cấu hình provider và giới hạn của hệ thống phân tán.

Bài học này tập trung vào ba cơ chế thường gặp và câu hỏi quan trọng hơn: annotation đã bảo đảm điều gì, điều gì vẫn cần thiết kế rõ ràng, và kiểm thử thế nào để không nhầm một khai báo với một cam kết vượt quá khả năng của runtime.

## 1. Annotation khai báo chính sách, Spring thực thi qua infrastructure

Ví dụ một service:

```java
@Service
public class ProductService {

    @Transactional
    public void updatePrice(String productId, BigDecimal price) {
        // Load product, validate and save changes.
    }

    @Cacheable(cacheNames = "products", key = "#productId")
    public Product findProduct(String productId) {
        // Load product from the repository.
        return repository.findById(productId).orElseThrow();
    }
}
```

Nhìn vào annotation, người đọc nhận ra ý định: cập nhật giá trong một transaction và có thể lấy thông tin sản phẩm từ cache. Nhưng để chính sách hoạt động, ứng dụng cần cấu hình transaction management, cache infrastructure và các bean liên quan.

Trong chế độ proxy mặc định của Spring AOP, Spring tạo proxy bao quanh bean. Khi một lời gọi đi qua proxy, interceptor đọc metadata và thực hiện logic trước/sau khi gọi phương thức đích.

```text
Caller
  |
  v
Spring proxy
  |
  +--> Transaction / Cache / Retry interceptor
  |
  v
Target bean method
  |
  v
Repository / Provider / External service
```

Đây là mô hình khái quát. Thứ tự interceptor, loại proxy và hạ tầng cụ thể phụ thuộc cấu hình ứng dụng.

### 1.1. Các điều kiện chung để annotation có hiệu lực

- Class thường phải là Spring bean được container quản lý.
- Cơ chế tương ứng phải được bật, ví dụ `@EnableTransactionManagement`, `@EnableCaching` hoặc `@EnableRetry`, hay được cấu hình tương đương bởi framework.
- Phải có transaction manager, cache manager hoặc retry infrastructure phù hợp.
- Lời gọi phải đi qua điểm interception của cơ chế đang dùng.
- Annotation phải được đặt trên phần tử và phương thức mà cơ chế đó hỗ trợ.
- Cấu hình phải khớp với loại tài nguyên thực tế: JDBC/JPA, reactive database, cache cục bộ/phân tán hoặc lời gọi HTTP.

Một annotation có thể biên dịch thành công nhưng không có tác dụng nếu infrastructure chưa được cấu hình hoặc lời gọi đi vòng qua proxy.

## 2. `@Transactional`: khai báo ranh giới giao dịch

`@Transactional` mô tả rằng một phương thức hoặc lớp cần được thực thi trong ngữ cảnh transaction do Spring quản lý.

```java
@Service
public class OrderService {

    @Transactional
    public Order placeOrder(CreateOrderCommand command) {
        Order order = orderRepository.save(Order.create(command));
        inventoryRepository.reserve(command.items());
        return order;
    }
}
```

Ý định là các thao tác dữ liệu tham gia cùng transaction được commit hoặc rollback theo kết quả của transaction. Đây là một hợp đồng quan trọng, nhưng phạm vi bảo đảm bị giới hạn bởi transaction manager và các resource tham gia.

### 2.1. Transaction manager quyết định tài nguyên nào được quản lý

Spring transaction abstraction không tự biến mọi thao tác trong phương thức thành một transaction nguyên tử. `PlatformTransactionManager` hoặc `ReactiveTransactionManager` quản lý một loại tài nguyên theo cấu hình.

Ví dụ:

- `DataSourceTransactionManager` quản lý transaction JDBC cho một `DataSource`.
- `JpaTransactionManager` phối hợp transaction JPA với persistence context và datasource tương ứng.
- Reactive transaction manager dùng context reactive thay cho cách ràng buộc theo thread thông thường.

Nếu phương thức ghi database rồi gọi HTTP đến một dịch vụ thanh toán, transaction database thông thường không thể rollback lời gọi HTTP. Nếu HTTP đã thành công nhưng database rollback, hệ thống có thể rơi vào trạng thái không đồng bộ. Cần một giao thức phối hợp riêng như outbox, saga, compensation hoặc API idempotent.

### 2.2. Rollback mặc định và checked exception

Theo quy tắc mặc định phổ biến của Spring, transaction rollback khi phương thức ném `RuntimeException` hoặc `Error`. Checked exception không tự động gây rollback theo mặc định.

Nếu nghiệp vụ yêu cầu rollback với checked exception, khai báo rõ:

```java
@Transactional(rollbackFor = PaymentRejectedException.class)
public void confirmPayment(PaymentCommand command)
        throws PaymentRejectedException {
    // Database work.
}
```

Có thể dùng `noRollbackFor` cho một số ngoại lệ mà ứng dụng muốn commit dù ngoại lệ được ném ra. Cần thiết kế theo hợp đồng lỗi thực tế, không dựa vào suy đoán rằng mọi exception đều rollback.

Nếu mã bắt exception rồi không ném tiếp, interceptor có thể thấy phương thức kết thúc bình thường và commit. Trong trường hợp cần rollback, phải ném ngoại lệ phù hợp hoặc đánh dấu transaction rollback-only qua API tương ứng.

### 2.3. Propagation: tham gia transaction nào?

Propagation xác định cách một lời gọi xử lý transaction hiện có.

| Propagation | Ý nghĩa khái quát | Lưu ý |
| --- | --- | --- |
| `REQUIRED` | Tham gia transaction hiện tại; nếu chưa có thì tạo mới | Là mặc định phổ biến. |
| `REQUIRES_NEW` | Tạm treo transaction hiện tại và tạo transaction mới | Cần tài nguyên kết nối bổ sung; transaction ngoài có thể rollback trong khi transaction trong đã commit. |
| `SUPPORTS` | Tham gia nếu có; nếu không thì chạy không có transaction | Hành vi phụ thuộc resource và transaction manager. |
| `MANDATORY` | Yêu cầu phải có transaction hiện tại | Ném lỗi nếu không có. |
| `NOT_SUPPORTED` | Tạm treo transaction hiện tại và chạy ngoài transaction | Có thể ảnh hưởng đến tính nguyên tử mong muốn. |
| `NEVER` | Yêu cầu không có transaction | Ném lỗi nếu đang có transaction. |
| `NESTED` | Dùng nested transaction/savepoint nếu được hỗ trợ | Không phải transaction lồng độc lập ở mọi platform. |

Ví dụ:

```java
@Transactional(propagation = Propagation.REQUIRES_NEW)
public void writeAuditRecord(AuditRecord record) {
    auditRepository.save(record);
}
```

Nếu audit record commit trong transaction riêng, transaction bên ngoài rollback không nhất thiết xóa record audit đó. Đây có thể là chủ ý, nhưng phải cân nhắc dữ liệu audit có được phép tồn tại khi nghiệp vụ chính thất bại hay không.

### 2.4. Isolation và tính nhất quán

`isolation` khai báo mức cô lập mong muốn, ví dụ `READ_COMMITTED` hoặc `SERIALIZABLE`. Mức bảo đảm thực tế phụ thuộc database, driver, transaction manager và cấu hình hiện hành. Một số hệ quản trị có cách triển khai khác nhau cho cùng tên isolation.

```java
@Transactional(isolation = Isolation.READ_COMMITTED)
public void reserveInventory(...) {
    // Read and update inventory under the configured isolation level.
}
```

Chỉ thêm `isolation = SERIALIZABLE` không chứng minh rằng toàn bộ hệ thống không có race condition. Cần hiểu transaction manager áp dụng mức đó ra sao, có retry khi serialization failure không, và các đường ghi khác có tuân thủ cùng giao thức không.

### 2.5. `readOnly = true` không phải cơ chế khóa ghi tuyệt đối

```java
@Transactional(readOnly = true)
public ProductDetails loadDetails(String productId) {
    return repository.loadDetails(productId);
}
```

`readOnly` là một gợi ý hoặc thuộc tính transaction mà framework/provider có thể tận dụng để tối ưu. Nó không phải bảo đảm phổ quát rằng mọi lệnh ghi sẽ bị chặn. Mức cưỡng chế phụ thuộc persistence provider, driver và database.

Nếu ứng dụng cần cấm ghi, phải dùng quyền database, API chỉ đọc hoặc cơ chế bảo vệ phù hợp; không chỉ dựa vào `readOnly = true`.

## 3. Proxy và self-invocation: vì sao `@Transactional` có thể không chạy?

Trong proxy mode, Spring chỉ áp dụng advice khi lời gọi đi qua proxy. Nếu một phương thức trong cùng object gọi trực tiếp phương thức khác bằng `this`, lời gọi đó không quay lại proxy.

```java
@Service
public class BillingService {

    public void runBilling() {
        this.persistInvoice();
    }

    @Transactional
    public void persistInvoice() {
        // This self-invocation does not pass through the proxy.
    }
}
```

Nếu `runBilling()` được gọi qua proxy, bản thân nó được interception nếu có annotation phù hợp. Nhưng lời gọi `this.persistInvoice()` là lời gọi nội bộ trực tiếp nên `@Transactional` trên `persistInvoice()` không được áp dụng trong proxy mode.

### 3.1. Cách tổ chức để lời gọi đi qua proxy

Một cách rõ ràng là tách ranh giới transaction thành bean riêng:

```java
@Service
public class InvoiceWriter {
    @Transactional
    public void persistInvoice(Invoice invoice) {
        // Persist invoice.
    }
}

@Service
public class BillingService {
    private final InvoiceWriter invoiceWriter;

    public BillingService(InvoiceWriter invoiceWriter) {
        this.invoiceWriter = invoiceWriter;
    }

    public void runBilling(Invoice invoice) {
        invoiceWriter.persistInvoice(invoice);
    }
}
```

Lời gọi qua bean được inject thường đi qua proxy của `InvoiceWriter`.

### 3.2. Giới hạn theo loại proxy và method

Với JDK dynamic proxy, lời gọi thường được thực hiện qua interface mà proxy triển khai. Với class-based proxy, Spring tạo subclass để interception; các method `final` không thể bị override, còn `private` method không thể được override và interception theo proxy subclass.

Quy tắc hỗ trợ method visibility có thể khác theo kiểu proxy và phiên bản Spring. Vì vậy, phương thức nghiệp vụ công khai trên Spring bean là lựa chọn dễ dự đoán; nếu cần dùng method protected/package-private hoặc cấu hình proxy đặc biệt, hãy kiểm tra tài liệu phiên bản đang dùng và viết integration test.

AspectJ weaving có thể áp dụng ở điểm join point rộng hơn proxy mode, nhưng đó là cơ chế khác và cần cấu hình weaving. Không nên giả định ứng dụng đang dùng AspectJ chỉ vì có annotation.

## 4. Transaction không tự lan sang mọi luồng thực thi

Transaction imperative của Spring thường gắn với thread hiện tại. Tạo thread mới, dùng executor hoặc gọi `@Async` không tự động mang transaction thread-bound sang luồng mới.

```java
@Transactional
public void createOrder() {
    orderRepository.save(...);
    asyncExecutor.execute(() -> notificationRepository.save(...));
}
```

Lệnh trong executor có thể chạy ngoài transaction ban đầu. Nếu cần transaction riêng cho tác vụ bất đồng bộ, hãy đặt ranh giới transaction ở bean được gọi trong worker và thiết kế rõ việc truyền dữ liệu.

Với reactive stack, transaction context được quản lý theo cơ chế reactive context. Phương thức reactive cần dùng reactive transaction manager và chuỗi publisher phù hợp; không thể suy luận hành vi chỉ từ thread hiện tại.

## 5. `@Cacheable`: khai báo khả năng tái sử dụng kết quả

`@Cacheable` yêu cầu Spring tra cache trước khi gọi phương thức. Nếu có entry phù hợp, framework trả kết quả từ cache; nếu không, phương thức được gọi và kết quả có thể được lưu.

```java
@Service
public class ProductQueryService {

    @Cacheable(cacheNames = "products", key = "#productId")
    public Product findById(String productId) {
        return productRepository.findById(productId).orElseThrow();
    }
}
```

Annotation mô tả chính sách cache ở mức phương thức. Nó không tự quyết định backend, thời gian sống, phân tán, eviction policy hoặc tính nhất quán của cache.

### 5.1. Cache key và điều kiện lưu

Spring Cache có thể tạo key mặc định từ tham số phương thức. Với API quan trọng, nên khai báo key rõ ràng khi cần tránh va chạm hoặc khi cache phải phân biệt tenant, locale, phiên bản dữ liệu hay quyền truy cập.

```java
@Cacheable(
    cacheNames = "products",
    key = "#tenantId + ':' + #productId",
    condition = "#productId != null",
    unless = "#result == null"
)
public Product findForTenant(String tenantId, String productId) {
    return productRepository.findForTenant(tenantId, productId);
}
```

- `condition` được đánh giá trước khi thực hiện phương thức; nếu false thì bỏ qua cache abstraction cho lời gọi đó.
- `unless` được đánh giá sau khi có kết quả; nếu true thì không lưu kết quả vào cache.
- `key` xác định entry cần đọc/ghi.

SpEL có thể tham chiếu tham số, kết quả và một số thông tin invocation theo ngữ cảnh. Cần kiểm thử expression và bảo đảm key chứa đủ yếu tố phân biệt dữ liệu.

### 5.2. `@CachePut` và `@CacheEvict`

`@CachePut` luôn thực hiện phương thức rồi cập nhật cache bằng kết quả. Nó phù hợp khi cần chắc chắn chạy logic và làm mới entry.

`@CacheEvict` loại bỏ entry hoặc toàn bộ cache theo key/cấu hình. Ví dụ:

```java
@CacheEvict(cacheNames = "products", key = "#productId")
public void updateProduct(String productId, UpdateProductCommand command) {
    productRepository.update(productId, command);
}
```

Eviction thường cần thiết khi dữ liệu nguồn thay đổi. Nếu quên xóa hoặc cập nhật cache, người dùng có thể tiếp tục đọc dữ liệu cũ.

### 5.3. Cache provider quyết định nhiều đặc tính quan trọng

Spring Cache abstraction có thể tích hợp với nhiều provider, ví dụ cache đơn giản trong bộ nhớ, Caffeine, Redis hoặc provider khác. Provider quyết định hoặc cấu hình các đặc tính như:

- TTL/expiry.
- Giới hạn kích thước và eviction policy.
- Phân tán giữa nhiều instance.
- Serialization và kiểu dữ liệu được lưu.
- Atomicity hoặc đồng bộ giữa các node.
- Hành vi khi cache không sẵn sàng.

`@Cacheable` không tự biến cache cục bộ thành cache phân tán. Cũng không tự đảm bảo các instance nhìn thấy cùng một giá trị ngay lập tức.

## 6. Phạm vi bảo đảm và rủi ro nhất quán của cache

Cache là bản sao hoặc biểu diễn dẫn xuất của dữ liệu nguồn. Một cache hit chứng minh có entry theo key, không chứng minh entry còn mới so với database.

Các vấn đề thường gặp:

- Dữ liệu thay đổi trong database nhưng entry không được eviction.
- Hai instance có cache cục bộ và invalidation không đồng bộ.
- Key thiếu tenant hoặc quyền truy cập, dẫn đến trả dữ liệu sai ngữ cảnh.
- TTL quá dài khiến dữ liệu cũ tồn tại lâu.
- Cache provider restart hoặc eviction khiến cache miss và tăng tải database.
- Một phương thức cache kết quả có phụ thuộc vào thời gian, người dùng hoặc locale nhưng key không chứa các yếu tố đó.

### 6.1. Cache không thay thế database constraint hoặc authorization

Không nên dựa vào cache để bảo đảm tính duy nhất, số dư hoặc quyền truy cập. Dữ liệu quyết định giao dịch quan trọng phải được xác nhận ở nguồn đáng tin cậy và tại điểm thực thi phù hợp.

Đặc biệt, nếu kết quả phụ thuộc người dùng hoặc tenant, cache key phải tách biệt đúng phạm vi. Nếu không, một người dùng có thể nhận dữ liệu đã cache cho người khác.

### 6.2. Eviction trước hay sau khi phương thức chạy?

`@CacheEvict` mặc định thực hiện eviction sau khi phương thức chạy thành công. Có thể dùng `beforeInvocation = true` để eviction trước khi gọi phương thức, kể cả khi phương thức ném exception.

Hai lựa chọn có ý nghĩa khác nhau:

- Evict sau khi chạy: nếu phương thức thất bại, entry cũ có thể vẫn còn.
- Evict trước khi chạy: entry cũ bị xóa dù cập nhật nguồn thất bại.

Khi kết hợp cache với transaction, thứ tự advice có thể ảnh hưởng thời điểm cache được cập nhật so với commit. Nếu cần chỉ thay đổi cache sau khi transaction commit thành công, hãy cấu hình cơ chế transaction-aware cache phù hợp hoặc phát sự kiện sau commit. Không nên mặc định annotation tự bảo đảm đồng bộ nguyên tử giữa cache và database.

## 7. `@Retryable`: khai báo thử lại khi lỗi phù hợp

Retry hữu ích khi lỗi có tính tạm thời, chẳng hạn timeout mạng ngắn, lỗi kết nối database thoáng qua hoặc dịch vụ phụ thuộc trả trạng thái có thể thử lại.

Spring Retry cung cấp annotation `@Retryable` và cơ chế enable retry. Ví dụ:

```java
@Configuration
@EnableRetry
class RetryConfiguration {
}

@Service
public class CatalogClient {

    @Retryable(
        include = TransientDataAccessException.class,
        maxAttempts = 3,
        backoff = @Backoff(
            delay = 200,
            multiplier = 2.0,
            maxDelay = 2000
        )
    )
    public CatalogItem loadItem(String itemId) {
        return remoteCatalog.fetch(itemId);
    }
}
```

Ví dụ cần dependency Spring Retry và cấu hình retry tương ứng. `maxAttempts = 3` nghĩa là tối đa ba lần gọi tính cả lần đầu, không phải ba lần thử lại sau lần đầu. `include` xác định loại exception được thử lại; `@Backoff` mô tả khoảng chờ tăng dần.

### 7.1. Chỉ retry lỗi có khả năng hồi phục

Không nên thử lại mọi exception. Lỗi validation, lỗi quyền, dữ liệu không tồn tại hoặc lỗi nghiệp vụ vĩnh viễn thường không tự biến mất sau một khoảng chờ.

Nên xác định rõ:

- Exception nào retry được.
- Exception nào phải trả ngay.
- Số lần tối đa.
- Khoảng chờ, multiplier và giới hạn.
- Timeout tổng thể của request.
- Điều kiện dừng khi hết deadline.
- Có cần fallback hoặc `@Recover` không.

### 7.2. Backoff và jitter

Backoff giúp giảm tần suất gọi khi dependency đang lỗi. Exponential backoff tăng thời gian chờ giữa các lần thử. Jitter thêm độ ngẫu nhiên để nhiều client không đồng loạt retry cùng một thời điểm sau khi dịch vụ phục hồi.

Nếu mọi instance cùng retry theo lịch giống nhau, hệ thống có thể tạo retry storm và làm dependency quá tải. Cần giới hạn retry, dùng timeout và cân nhắc circuit breaker/bulkhead theo kiến trúc.

### 7.3. Retry không bảo đảm lời gọi trước chưa tạo side effect

Đây là rủi ro quan trọng với HTTP hoặc payment API. Server bên ngoài có thể đã xử lý request nhưng phản hồi bị mất. Client thấy timeout và gửi lại; nếu thao tác không idempotent, giao dịch có thể bị thực hiện hai lần.

Ví dụ, gọi `chargeCard(100)` bị timeout không chứng minh thẻ chưa bị trừ tiền. Trước khi retry, cần dùng idempotency key, mã giao dịch duy nhất hoặc API tra cứu trạng thái để xác định kết quả trước đó.

### 7.4. Idempotency và retry

Một thao tác idempotent có thể được thực hiện lặp lại mà hiệu quả cuối tương đương một lần theo hợp đồng. Với API thanh toán, gửi cùng idempotency key thường cho phép provider trả lại kết quả của giao dịch logic trước đó thay vì thu tiền lần nữa.

Retry nên đi cùng thiết kế idempotency ở ranh giới có side effect. Chỉ tăng `maxAttempts` không làm một thao tác không idempotent trở nên an toàn.

## 8. Retry và transaction: thứ tự interceptor rất quan trọng

Một phương thức có thể mang cả `@Retryable` và `@Transactional`. Khi đó cần biết interceptor nào bao ngoài interceptor nào.

Hai cấu trúc có ý nghĩa khác nhau:

```text
Retry -> Transaction -> Method
```

Trong cách này, mỗi lần retry có thể đi qua transaction advice và nhận transaction mới cho từng attempt, nếu cấu hình proxy/advisor cho phép.

```text
Transaction -> Retry -> Method
```

Trong cách này, nhiều attempt có thể chạy bên trong cùng transaction. Nếu một attempt khiến transaction bị rollback-only hoặc database đánh dấu transaction lỗi, các lần thử tiếp theo có thể không cứu được transaction đó.

Không nên giả định thứ tự chỉ dựa vào thứ tự viết annotation trên method. Thứ tự advisor phụ thuộc cấu hình và order của infrastructure. Nếu yêu cầu mỗi attempt có transaction riêng, cần cấu hình thứ tự retry bao ngoài transaction một cách rõ ràng và kiểm thử bằng database thực hoặc môi trường tích hợp.

Một cách tổ chức dễ hiểu khác là tách một bean retry orchestration gọi một bean transaction worker. Khi đó ranh giới retry và transaction thể hiện rõ trong cấu trúc bean.

### 8.1. Mỗi attempt có thể tạo một transaction mới

Nếu retry bao ngoài transaction, mỗi lần gọi method đích có thể bắt đầu transaction mới, rollback attempt thất bại rồi thử lại. Điều này hữu ích khi lỗi tạm thời khiến transaction hiện tại không còn sử dụng được.

Nhưng cần cân nhắc:

- Các thao tác ngoài database của attempt trước có thể đã xảy ra.
- Transaction commit thành công rồi nhưng phản hồi lỗi ở tầng gọi có thể dẫn đến retry trùng.
- Một số exception không nên retry vì dữ liệu hoặc trạng thái đã sai.
- Tổng thời gian retry phải nằm trong deadline của request hoặc job.

### 8.2. `REQUIRES_NEW` không phải giải pháp thay thế cho thứ tự retry

`REQUIRES_NEW` tạo transaction riêng khi lời gọi đi qua transaction interceptor, nhưng không tự giải quyết mọi vấn đề thứ tự advice hoặc side effect. Dùng propagation chỉ khi ý nghĩa nghiệp vụ cần transaction độc lập, không dùng như cách chữa mặc định cho mọi retry.

## 9. Kết hợp transaction, cache và retry cần hợp đồng rõ ràng

Ba annotation có thể cùng xuất hiện trong một ứng dụng, nhưng mỗi annotation bảo vệ một phạm vi khác nhau.

| Cơ chế | Ý định khai báo | Bảo đảm thực tế phụ thuộc vào |
| --- | --- | --- |
| `@Transactional` | Nhóm thao tác tài nguyên vào transaction | Transaction manager, resource, database, propagation, isolation và proxy interception. |
| `@Cacheable` | Tái sử dụng kết quả theo key | Cache manager/provider, key, TTL, eviction và tính nhất quán. |
| `@Retryable` | Thử lại lời gọi khi gặp exception được chọn | Retry policy, proxy, exception classification, backoff, deadline và idempotency. |

Không annotation nào thay thế annotation còn lại. Transaction không làm cache tự đồng bộ; cache không bảo vệ invariant database; retry không làm transaction tự phục hồi sau mọi lỗi.

### 9.1. Ví dụ một quy trình đặt hàng

Một quy trình có thể:

1. Đọc thông tin sản phẩm từ cache để hiển thị.
2. Nhận command đặt hàng.
3. Trong transaction, xác nhận tồn kho và tạo order/reservation.
4. Ghi outbox event cùng transaction.
5. Worker gửi event hoặc gọi dịch vụ ngoài với idempotency key.
6. Retry các lỗi tạm thời phù hợp, đồng thời giới hạn deadline.
7. Evict hoặc cập nhật cache sau khi dữ liệu nguồn commit.

Đây là một thiết kế minh họa. Cần quyết định rõ thời điểm giữ hàng, thu tiền, phát hành đơn và xử lý bù trừ; không thể suy ra toàn bộ quy trình chỉ từ việc gắn ba annotation.

## 10. Các giới hạn chung của proxy-based declarative annotations

Các annotation transaction, cache và retry thường dùng Spring AOP proxy trong cấu hình phổ biến. Vì vậy, chúng có một số giới hạn chung:

- Self-invocation không đi qua proxy.
- Bean được tạo bằng `new` bên ngoài container không có proxy Spring.
- Method không thể được interception theo proxy strategy sẽ không nhận advice.
- Lời gọi bất đồng bộ hoặc thread mới không tự thừa hưởng ngữ cảnh transaction thread-bound.
- Thứ tự nhiều advisor có thể làm thay đổi ngữ nghĩa kết hợp.
- Annotation chỉ khai báo policy; provider và resource mới quyết định khả năng thực thi cụ thể.

Nếu một phương thức dường như bỏ qua annotation, hãy kiểm tra bean lifecycle, proxy type, call path, method visibility, self-invocation và infrastructure trước khi kết luận annotation không hoạt động.

## 11. Kiểm thử để xác nhận bảo đảm thực tế

Không nên chỉ kiểm tra annotation có xuất hiện bằng reflection. Cần kiểm thử hành vi qua Spring context và resource thật hoặc test container phù hợp.

### 11.1. Kiểm thử transaction

- Gọi phương thức qua bean Spring được inject.
- Gây `RuntimeException` sau một thao tác ghi và xác nhận rollback.
- Gây checked exception và xác nhận hành vi theo `rollbackFor`.
- Kiểm tra `REQUIRED`, `REQUIRES_NEW` và các propagation được sử dụng.
- Xác nhận self-invocation không được dựa vào như một ranh giới transaction.
- Kiểm tra hành vi khi method chạy trong executor hoặc reactive pipeline.
- Kiểm tra commit/rollback bằng database, không chỉ mock repository.

### 11.2. Kiểm thử cache

- Lần đầu cache miss thì method được gọi.
- Lần sau cùng key thì method có thể không được gọi lại.
- Key khác tenant hoặc tham số phải tạo entry khác khi nghiệp vụ yêu cầu.
- `condition` và `unless` hoạt động như mong muốn.
- `@CachePut` luôn gọi method và cập nhật entry.
- `@CacheEvict` xóa đúng key và đúng thời điểm.
- Kiểm tra stale data, TTL, provider restart và hành vi nhiều instance nếu dùng cache phân tán.
- Kiểm tra tương tác giữa cache eviction và transaction commit.

### 11.3. Kiểm thử retry

- Exception thuộc nhóm retry được thì số attempt đúng giới hạn.
- Exception không retry được thì chỉ gọi một lần.
- Backoff và timeout tổng thể nằm trong giới hạn.
- Khi thành công ở attempt sau, kết quả được trả đúng.
- Khi hết attempt, lỗi cuối hoặc recovery handler được xử lý đúng.
- Lời gọi có side effect được bảo vệ bằng idempotency.
- Kiểm tra retry advisor và transaction advisor theo thứ tự thực tế.

### 11.4. Kiểm thử qua proxy

Test nên lấy bean từ Spring application context thay vì tự khởi tạo class. Nếu cần kiểm tra proxy, có thể xác nhận bean được proxy và thực hiện lời gọi qua bean đó. Tuy nhiên, test hành vi rollback/cache/retry có giá trị hơn việc chỉ assert bean là proxy.

## 12. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu chính xác hơn |
| --- | --- |
| Có `@Transactional` là mọi lệnh trong method nguyên tử. | Chỉ resource do transaction manager quản lý mới nằm trong phạm vi transaction đó. |
| Mọi exception đều rollback. | Mặc định phổ biến rollback với unchecked exception và `Error`; checked exception cần cấu hình nếu muốn rollback. |
| Self-invocation vẫn kích hoạt annotation. | Proxy mode không interception lời gọi nội bộ qua `this`. |
| `readOnly = true` cấm mọi thao tác ghi. | Đây thường là hint; mức cưỡng chế phụ thuộc provider/database. |
| `@Cacheable` bảo đảm dữ liệu luôn mới. | Cache có thể stale; cần key, TTL, eviction và chiến lược nhất quán. |
| Cache abstraction tự tạo cache phân tán. | Provider quyết định cache local hay distributed và các bảo đảm của nó. |
| `@Retryable` làm mọi thao tác an toàn khi gửi lại. | Side effect có thể đã xảy ra trước timeout; cần idempotency hoặc tra cứu trạng thái. |
| Ba annotation kết hợp theo thứ tự viết trên method. | Thứ tự interceptor/advisor phụ thuộc cấu hình và cần được kiểm tra. |
| Transaction tự lan sang `@Async`. | Transaction thread-bound không tự truyền sang thread mới. |
| Annotation là bảo đảm độc lập với hạ tầng. | Proxy, transaction manager, cache provider, database và remote service quyết định phạm vi thực tế. |

## 13. Quy trình thiết kế chính sách khai báo trong Spring

Khi chọn annotation cho một service, hãy làm rõ:

1. **Xác định ranh giới bean và lời gọi:** phương thức nào được gọi qua proxy, có self-invocation không?
2. **Xác định tài nguyên transaction:** transaction manager quản lý database hoặc resource nào?
3. **Nêu rollback contract:** loại exception nào rollback, loại nào không?
4. **Chọn propagation/isolation:** có thực sự cần transaction độc lập, nested hay isolation đặc biệt không?
5. **Xác định cache semantics:** key gồm những gì, TTL/eviction do provider nào quản lý, dữ liệu stale chấp nhận được bao lâu?
6. **Chọn retryable failures:** lỗi nào tạm thời, số attempt, backoff, jitter và deadline ra sao?
7. **Bảo vệ side effect:** thao tác có idempotent không, cần outbox, reservation hoặc compensation không?
8. **Kiểm tra thứ tự advice:** retry, transaction và cache có tương tác theo thứ tự nào?
9. **Viết integration test:** xác nhận hành vi với proxy và resource thật.
10. **Quan sát production:** ghi nhận transaction failure, cache hit/miss/eviction, retry count và latency mà không làm lộ dữ liệu nhạy cảm.

## Kết luận

`@Transactional`, `@Cacheable` và `@Retryable` giúp mô tả chính sách theo cách khai báo, giảm mã điều phối lặp lại và làm ý định của service dễ nhận biết. Nhưng annotation chỉ là điểm khai báo cho infrastructure. Transaction chỉ bao phủ resource do transaction manager quản lý; cache phụ thuộc provider, key và invalidation; retry phụ thuộc exception policy, backoff, deadline và tính idempotent của thao tác.

Trong proxy mode, self-invocation, method không thể interception, thread mới và thứ tự advisor có thể làm hành vi khác với điều người đọc suy ra từ annotation. Muốn có bảo đảm đáng tin cậy, cần thiết kế ranh giới resource, side effect và concurrency rõ ràng, rồi kiểm thử qua Spring context với database/cache/provider phù hợp. Hiểu đúng phạm vi này giúp dùng annotation như công cụ mô tả chính sách, không biến nó thành lời hứa vượt quá khả năng của hệ thống.
