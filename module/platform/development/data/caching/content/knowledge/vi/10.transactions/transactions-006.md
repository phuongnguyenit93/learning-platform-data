# Giao dịch dài và thời điểm đọc dữ liệu từ cache

Cache thường giúp một yêu cầu đọc nhanh hơn và giảm tải cho cơ sở dữ liệu. Nhưng nếu ứng dụng đang thực hiện **giao dịch kéo dài** (*long-running transaction*), việc đọc một giá trị từ cache không chỉ là lựa chọn về hiệu năng: nó còn ảnh hưởng **thời điểm dữ liệu được quan sát**, **tính nhất quán của các quyết định** và **khả năng phục hồi sau khi ghi**.

Ví dụ, một nhân viên mở giao dịch chỉnh sửa đơn hàng, đọc giá sản phẩm từ Redis, tính tổng tiền, rồi thực hiện nhiều thao tác trong PostgreSQL. Trong lúc đó, một nhân viên khác đổi giá. Một phần dữ liệu có thể thuộc **snapshot** cũ của giao dịch DB, trong khi Redis đã chứa bản mới. Hoặc ngược lại: DB đã commit dữ liệu mới nhưng cache chưa nhận invalidation, làm ứng dụng dùng một giá trị đã cũ để ra quyết định.

Bài thuộc chương **Giao dịch** của module **DATA_CACHING**. Ta sẽ phân biệt *đọc trước*, *đọc trong* và *đọc sau* giao dịch; hiểu quan hệ giữa MVCC/isolation với Redis, Caffeine và Spring Cache; xây dựng luồng đọc–ghi an toàn, giảm thời gian giữ transaction và đo hiệu quả. Mục tiêu là **giảm độ trễ, giảm tải nguồn** mà vẫn kiểm soát **tính đúng đắn, độ mới, dung lượng, TTL, eviction, invalidation và cache stampede**.

## 1. “Giao dịch dài” có hai nghĩa cần tách biệt

Trong thực tế, cụm từ *giao dịch dài* thường bị dùng cho hai tình huống khác nhau:

| Loại | Ví dụ | Đặc điểm quan trọng |
| --- | --- | --- |
| **Giao dịch DB vật lý mở lâu** | `@Transactional` bắt đầu, gọi một API bên ngoài, chờ người dùng hoặc xử lý tệp rồi mới commit | Có thể giữ connection, lock, phiên bản MVCC/snapshot và tài nguyên DB trong thời gian dài |
| **Quy trình nghiệp vụ dài nhiều bước** | Tạo đơn → giữ hàng → thu tiền → xác nhận giao hàng trong vài phút hoặc vài giờ | Thường gồm **nhiều transaction ngắn**, có trạng thái workflow, sự kiện, retry, idempotency và bù trừ |

Hai loại có yêu cầu thiết kế khác nhau. Đặc biệt, **không nên mở một transaction DB rồi chờ người dùng xác nhận** hoặc gọi dịch vụ bên ngoài không có giới hạn thời gian. Một quy trình nhiều phút nên được tổ chức bằng nhiều transaction ngắn, có version để xác minh lại dữ liệu giữa các bước và cơ chế xử lý lỗi rõ ràng.

### Vì sao DB transaction kéo dài có thể gây hại?

- Giữ connection trong pool, làm những request khác phải chờ.
- Giữ lock hoặc tài nguyên liên quan và tăng nguy cơ deadlock/lock wait.
- Với MVCC, snapshot cũ có thể khiến cơ chế dọn phiên bản cũ hoạt động kém hiệu quả; tác động cụ thể tùy DB.
- Dữ liệu được đọc ban đầu có thể không còn phù hợp khi giao dịch hoàn tất.
- Khó xử lý timeout, retry và sự cố mạng xảy ra giữa nhiều thao tác.
- Nếu dùng cache bên trong transaction, có thêm một **nguồn quan sát dữ liệu nằm ngoài isolation của DB**.

**Nguyên tắc thiết kế:** rút ngắn khoảng thời gian transaction DB thực sự mở; đối với workflow dài, lưu trạng thái và phiên bản, rồi mở giao dịch mới để xác minh và ghi tại từng bước.

## 2. Cache không tự tham gia snapshot hay isolation của database

Giả sử một transaction PostgreSQL đang chạy với `REPEATABLE READ`. Các câu lệnh SQL thích hợp trong transaction nhìn dữ liệu qua một **snapshot nhất quán theo quy tắc của DB**. Nhưng một lệnh `GET` từ Redis không tự đọc cùng snapshot đó:

```mermaid
sequenceDiagram
    participant T as Transaction T1
    participant DB as PostgreSQL
    participant W as Transaction T2
    participant C as Redis
    T->>DB: SELECT product (snapshot rev=10)
    DB-->>T: rev=10, price=250000
    W->>DB: UPDATE price; COMMIT rev=11
    W->>C: Invalidate rồi nạp rev=11
    T->>C: GET product
    C-->>T: rev=11, price=240000
    Note over T: SQL rev=10 và cache rev=11 cùng trong T1
```

Ứng dụng có thể quan sát **hai phiên bản của cùng thực thể trong một luồng xử lý**, dù DB transaction không cho phép SQL nhìn bản mới qua snapshot hiện tại.

Ngược lại, cache có thể giữ rev 9 trong khi SQL transaction đang thấy rev 10. Việc “đọc Redis trong method `@Transactional`” **không làm Redis trở thành một phần của transaction đó**.

### Một số mức isolation thường gặp

| Isolation DB | Ý nghĩa khái quát ở đường SQL | Quan hệ với cache |
| --- | --- | --- |
| **READ COMMITTED** | Mỗi statement thường nhìn các commit phù hợp tại thời điểm statement bắt đầu; quy tắc phụ thuộc DB | Một `GET Redis` có thể cũ hoặc mới hơn kết quả của bất kỳ statement SQL nào |
| **REPEATABLE READ** | Hỗ trợ góc nhìn nhất quán cho các lần đọc SQL phù hợp theo quy tắc DB; cách chống phantom khác nhau theo hệ DB | Redis/Caffeine **không thuộc snapshot**, không được bảo vệ bởi quy tắc này |
| **SERIALIZABLE** | DB cố bảo đảm kết quả transaction tương đương một thứ tự tuần tự theo cơ chế DB, có thể cần retry | Chỉ áp dụng các thao tác mà DB thực sự quản lý; **cache hit ngoài DB** vẫn có thể phá logic nếu không được kiểm chứng |
| **READ UNCOMMITTED** hoặc biến thể | Hành vi tùy DB, có nơi ánh xạ tương đương mức cao hơn | Không nên dựa vào cache để đạt bảo đảm isolation |

**Không đồng nhất hóa các DB:** PostgreSQL, MySQL/InnoDB và các hệ khác có chi tiết snapshot, lock và isolation khác nhau. Ví dụ, với PostgreSQL `REPEATABLE READ`, snapshot thường được chốt tại **câu lệnh không mang tính quản lý transaction đầu tiên** (không nhất thiết ngay khi gọi `BEGIN`). Khi thiết kế, phải kiểm tra isolation thực tế của nguồn, chứ không suy luận chỉ từ tên annotation.

Một `@Transactional(readOnly=true)` trong Spring chủ yếu là **gợi ý/cấu hình cho transaction manager và resource**, không có nghĩa cache được gắn vào snapshot và cũng không thay thế chính sách phân quyền hay nhất quán.

## 3. Ba thời điểm đọc: trước, trong hay sau transaction?

Giả sử nghiệp vụ tạo đơn có bước đọc giá, tính tiền và ghi đơn vào PostgreSQL.

| Thời điểm đọc cache | Điểm thuận lợi | Rủi ro | Khuyến nghị |
| --- | --- | --- | --- |
| **Trước khi mở DB transaction** | Giảm thời gian giữ connection/lock, có thể dùng để chuẩn bị UI và dữ liệu tham khảo | Giá trị có thể đổi trước lúc ghi | **Đọc như hint**, truyền ID/revision rồi kiểm tra lại trong transaction ghi |
| **Trong DB transaction** | Tiện vì code nằm trong cùng method, giảm lượt SQL | Cache nằm ngoài isolation, có thể khác snapshot; hit có thể bỏ qua kiểm tra quyền/khóa DB | Chỉ dùng cho dữ liệu độc lập, không quyết định invariant; đọc từ DB khi cần consistency |
| **Sau khi commit** | Không kéo dài transaction để làm việc phụ như warmup/truy xuất bản xem | Cần xử lý độ trễ invalidation; đọc ngay có thể gặp cache cũ hoặc replica trễ | Invalidate/refresh sau commit theo hợp đồng, hoặc đọc nguồn có thẩm quyền nếu cần read-your-writes |

**Không có quy tắc “luôn đọc cache trước” cho tất cả dữ liệu.** Lựa chọn phụ thuộc vai trò của giá trị: hiển thị tham khảo, tối ưu truy vấn, hay điều kiện bắt buộc của quyết định ghi.

### Ví dụ thực dụng

- **Trước transaction:** lấy tên/ảnh/giá tham khảo để dựng màn hình xác nhận.
- **Trong transaction:** xác minh giá hiệu lực, tồn kho và revision cần thiết trực tiếp bằng thao tác DB có điều kiện.
- **Sau commit:** phát sự kiện, invalidation và tạo view để phục vụ lượt GET tiếp theo.

Cache phục vụ **trải nghiệm nhanh**; cơ chế giao dịch tại nguồn bảo vệ **tính đúng đắn của quyết định**.

## 4. Đọc cache trước giao dịch: nhanh nhưng phải xác minh lại

Luồng thường gặp:

```text
T0  GET product from Redis -> price=250000, rev=10
T1  Người dùng nhấn "Đặt hàng"
T2  API bắt đầu DB transaction để tạo đơn
T3  Một service khác đã commit price=240000, rev=11
T4  API ghi order với giá 250000 chỉ vì cache trước đó nói như vậy
```

Lỗi nằm ở giả định rằng **dữ liệu dùng để hiển thị trước transaction cũng hợp lệ tại lúc ghi**. Tăng cache hit rate hoặc giảm TTL không thay thế việc kiểm chứng.

### Dùng revision như điều kiện tiền đề

Có thể gửi `productId` và `observedRevision=10` từ bước xem trước. Trong transaction ghi:

1. Đọc bản sản phẩm hiện hành từ DB theo chính sách isolation/lock phù hợp.
2. So revision với chính sách nghiệp vụ:
   - Nếu bắt buộc đúng giá đã xem: từ chối hoặc yêu cầu xác nhận lại khi revision đổi.
   - Nếu cho phép chấp nhận giá hiện hành: tính lại giá từ nguồn, trả cho khách hàng theo quy tắc đã công bố.
3. Ghi đơn và các dữ liệu liên quan bằng transaction ngắn.
4. Sau commit, invalidation hoặc phát event theo nhu cầu.

**Version ở cache chỉ là thông tin đầu vào; nguồn mới quyết định transaction có được commit không.** Nếu hệ thống có chương trình giữ giá trong 10 phút, cần một **price quote/offer có hiệu lực và được lưu với điều kiện nghiệp vụ tại nguồn**, không phải lấy TTL của cache làm thời hạn hợp đồng giữ giá.

## 5. Đọc cache trong transaction: dễ phá nhất quán mà không báo lỗi

Một giao dịch DB có thể đọc dòng A ở snapshot cũ, đồng thời dùng giá trị B do cache vừa nạp sau commit của giao dịch khác:

```text
T1 (REPEATABLE READ):
  SQL products -> rev=10
T2:
  UPDATE products + prices -> rev=11, COMMIT
  Redis productPrice -> rev=11
T1:
  Redis productPrice -> rev=11
  SQL order_rules -> bản thuộc snapshot rev=10
  Tính quyết định dựa trên hai trạng thái không cùng góc nhìn
```

Đây là một dạng **mixed-snapshot read**. Nó đặc biệt nguy hiểm khi nhiều giá trị phải thỏa một invariant liên bảng: tổng tiền = tổng các dòng hàng, hạn mức, số dư, chính sách giá, phân quyền hay tồn kho.

**Giải pháp:** khi đọc dữ liệu phục vụ invariant transaction, hãy dùng nguồn và cơ chế consistency phù hợp, chẳng hạn:

- Một hoặc một số câu SQL trong cùng transaction để lấy các giá trị cần so sánh.
- Khóa bản ghi cần sửa bằng `SELECT ... FOR UPDATE` khi thật sự cần ngăn ghi đồng thời và đã đánh giá contention.
- Optimistic locking và `revision` trong điều kiện `UPDATE` để phát hiện xung đột.
- Atomic SQL update có điều kiện, unique constraint, foreign key và các ràng buộc tại DB.
- Với nhiều nguồn dữ liệu, thiết kế workflow/saga và điều kiện xác minh, thay vì giả rằng Redis đem lại snapshot giao dịch toàn hệ thống.

**Không phải mọi lần gọi cache trong transaction đều sai.** Ví dụ từ điển mã quốc gia gần như bất biến hoặc metadata chỉ dùng để tô UI có thể được đọc từ cache nếu giá trị đó không quyết định tính hợp lệ của ghi. Hãy ghi rõ mục đích của từng lần đọc.

## 6. “Đọc lại chính giá trị vừa ghi” có thể bị cache che khuất

Một transaction đang cập nhật `Product`:

```text
T0  Redis product-42 = rev 10, price 250000
T1  Transaction T BEGIN
T2  T UPDATE DB: price=240000, rev 11 (chưa commit)
T3  T gọi getProduct() có @Cacheable
T4  Cache hit rev 10 -> trả price 250000
T5  T tiếp tục tính toán dựa vào bản cũ
```

Nếu lời gọi `getProduct()` thực sự đi qua interceptor cache, `@Cacheable` có thể trả giá trị đã có **mà không chạy câu SQL đọc nguồn**, nên transaction **không tự có read-your-writes qua cache**.

Trong nhiều hệ DB, một transaction có thể nhìn thấy các thay đổi **của chính nó** khi đọc SQL phù hợp. Tuy nhiên, điều đó **không buộc cache chia sẻ phải nhìn thấy thay đổi chưa commit**.

### Ba cách tránh tình huống này

1. **Không dùng cache cho đọc nội bộ phục vụ transaction ghi**: gọi repository/transactional query trực tiếp.
2. **Dùng object đang được quản lý trong transaction** hoặc DTO vừa được tạo sau thay đổi, tránh đọc lại từ cache.
3. Nếu bắt buộc có lớp cache, dùng một **transaction-local overlay/context** với semantics rõ và không phát tán giá trị chưa commit sang cache dùng chung; giải pháp này phức tạp hơn và cần kiểm thử rollback.

**Không “chữa” bằng cách ghi giá trị chưa commit vào Redis.** Nếu transaction rollback, Redis có thể chứa dữ liệu chưa từng trở thành dữ liệu chính thức. Đường ghi cache trước commit cần được tránh, trừ khi đã thiết kế cơ chế tạm thời/rollback có độ tin cậy được chứng minh.

## 7. Ghi cache trước commit: rủi ro dữ liệu bẩn

Một ví dụ khác:

```mermaid
sequenceDiagram
    participant T as Transaction ghi T1
    participant DB as PostgreSQL
    participant C as Redis
    participant R as Reader T2
    T->>DB: UPDATE product price=240000 (chưa COMMIT)
    T->>C: SET product=240000
    R->>C: GET product
    C-->>R: 240000
    T->>DB: ROLLBACK vì lỗi nghiệp vụ
    Note over R: Reader đã nhìn dữ liệu không hề commit
```

Đây là **dirty cache write**: cache cho các request khác thấy một phiên bản chưa được commit tại nguồn. Nó có thể xảy ra khi developer gọi `redisTemplate.opsForValue().set(...)` trực tiếp bên trong một method `@Transactional` hoặc khi callback cache chạy ở thời điểm không được phối hợp với transaction.

Với Spring, **thứ tự các interceptor `@Transactional` và `@CachePut`/`@CacheEvict` có thể phụ thuộc cấu hình advice**, nên không được suy rằng hai annotation trên cùng method tự tạo một giao dịch nguyên tử giữa DB và Redis. Cần kiểm tra ranh giới thực tế, không chỉ dựa vào cú pháp.

**Nguyên tắc:** dữ liệu thuộc giao dịch chưa commit không được đưa vào **shared cache** như thể đã là bản chính thức.

## 8. Invalidation sau commit: đúng thời điểm nhưng chưa giải quyết mọi race

Đường ghi cơ bản:

```text
1. BEGIN
2. UPDATE dữ liệu tại nguồn, tăng revision
3. COMMIT thành công
4. Invalidate key và các kết quả dẫn xuất
5. Lượt đọc sau miss -> lấy bản mới từ nguồn đủ mới
```

Tại sao không `DEL` trước commit?

```text
T0  Writer bắt đầu UPDATE nhưng chưa commit
T1  Writer DEL Redis
T2  Reader miss; SELECT DB thấy bản cũ
T3  Reader SET lại cache bản cũ
T4  Writer COMMIT bản mới
=> Redis có thể giữ bản cũ đến TTL
```

Xóa cache **sau commit** giảm nguy cơ đó, nhưng còn hai vấn đề:

- **Cửa sổ commit → invalidation:** giao dịch đã hoàn tất, nhưng một request khác vẫn có thể hit bản cũ vì event chưa tới.
- **Stale fill sau invalidation:** reader đã đọc bản cũ trước commit, hoàn tất muộn và ghi lại bản cũ sau lần xóa.

### Stale fill trong giao dịch dài

```mermaid
sequenceDiagram
    participant R as Reader giữ snapshot cũ
    participant DB as PostgreSQL
    participant W as Writer
    participant C as Redis
    R->>DB: BEGIN/SELECT tại snapshot rev 10
    DB-->>R: rev 10
    W->>DB: COMMIT rev 11
    W->>C: DEL key sau commit
    R->>C: SET rev 10 (đến muộn)
    Note over C: Dữ liệu cũ sống lại sau invalidation
```

**TTL ngắn giới hạn thời gian phục vụ một mục trong một số điều kiện, không loại bỏ lỗi thứ tự này.** Một giải pháp mạnh hơn cần **revision/generation/fencing**: sau khi biết rev 11 đã commit, một lần nạp rev 10 phải bị từ chối dù key đã bị xóa. Nếu chỉ so với value hiện có, key trống sau `DEL` không có revision để so; phải giữ **version floor** hoặc kiểm chứng tại nguồn phù hợp.

Đồng thời, khi request bị từ chối cache fill vì bản cũ, **response của chính request đó** vẫn có thể cũ. Nếu hợp đồng yêu cầu dữ liệu đủ mới trong response, phải **đọc lại nguồn hoặc xử lý lỗi**, không chỉ chặn lệnh `SET`.

## 9. Spring: tổ chức ranh giới transaction và cache

Mẫu triển khai nên tách **đường lệnh (command)** và **đường tra cứu có cache (query)**. Các đoạn Java dưới đây là **khung kiến trúc**, không phải file đầy đủ có thể biên dịch ngay; cần import, constructor, DTO, repository, cấu hình Security và transaction manager của dự án.

### Đường đọc để hiển thị có thể dùng cache

```java
@Service
public class ProductDisplayQueryService {
    private final ProductRepository repository;

    // Authorization bắt buộc chạy trước lời gọi reader được cache.
    @Cacheable(
        cacheNames = "productDisplayV3",
        key = "T(com.example.cache.Keys).product(#p0, #p1)",
        unless = "#result == null"
    )
    public ProductDisplay read(UUID tenantId, UUID productId) {
        return repository.findByTenantIdAndId(tenantId, productId)
            .map(ProductDisplay::from)
            .orElse(null);
    }
}
```

`@Cacheable` có thể trả ngay cache hit và bỏ qua thân method. Vì vậy, kiểm tra quyền theo actor/tenant phải đặt ở lớp **luôn chạy trước cả hit và miss**, không chỉ trong thân method được cache. Repository vẫn phải lọc theo tenant. Cache key phải chứa những chiều ảnh hưởng kết quả như tenant, ID, locale hoặc viewer nếu dữ liệu cá nhân hóa.

### Đường ghi dùng dữ liệu có thẩm quyền trong transaction

```java
@Service
public class OrderCommandService {
    private final ProductRepository products;
    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    @Transactional
    public UUID confirmOrder(UUID tenantId, UUID productId,
                             long expectedProductRevision,
                             int quantity) {

        // Đã xác thực/kiểm tra quyền trước khi vào command.
        Product current = products.findByTenantIdAndId(tenantId, productId)
            .orElseThrow(ProductNotFoundException::new);

        if (current.revision() != expectedProductRevision) {
            throw new PriceChangedException();
        }

        // Ví dụ giả định: repository/DB cưỡng chế optimistic locking
        // hoặc điều kiện cập nhật nguyên tử; chỉ so một lần trong code
        // không đủ nếu writer khác có thể đổi giá trước COMMIT.
        UUID orderId = orders.insertWithValidatedPrice(
            tenantId, productId, current.priceMinor(), quantity,
            current.revision());

        events.publishEvent(new OrderCreated(tenantId, orderId));
        return orderId;
    }
}
```

**Điểm then chốt của ví dụ:** điều kiện `expectedProductRevision` phải được DB cưỡng chế trong một thao tác có kiểm soát cạnh tranh hoặc bằng cơ chế khóa/isolation phù hợp. Chỉ viết `if (revision != expected)` rồi insert đơn **không tự loại bỏ race** nếu giá có thể đổi ngay sau câu SELECT. Thiết kế chính xác tùy nghiệp vụ chốt giá và cách quản lý revision.

Không nên mở transaction rồi gọi một mạng Redis, HTTP, file IO hoặc chờ người dùng trong nhiều giây nếu có thể dời phần việc đó ra ngoài.

### Invalidation sau commit

Với giao dịch thay đổi sản phẩm, có thể phát event nội bộ và xử lý sau commit:

```java
public record ProductChanged(UUID tenantId, UUID productId,
                             long revision) {}

@Component
public class ProductCacheInvalidator {
    private final CacheManager cacheManager;

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void onProductChanged(ProductChanged event) {
        Cache cache = cacheManager.getCache("productDisplayV3");
        if (cache != null) {
            cache.evict(Keys.product(event.tenantId(), event.productId()));
        }

        // Invalidate cache danh sách/search nếu thay đổi ảnh hưởng chúng.
    }
}
```

`@TransactionalEventListener(AFTER_COMMIT)` thể hiện chủ đích thực hiện listener khi transaction commit thành công. Nhưng **event nội bộ không bền vững**: tiến trình crash sau commit nhưng trước khi listener xử lý có thể làm mất invalidation. Nó cũng **không broadcast tự động tới các Caffeine instance khác**.

Một lưu ý chuyên sâu: ở một số luồng Spring, tài nguyên của transaction vừa commit vẫn còn được gắn vào thread trong thời gian callback `AFTER_COMMIT`. Nếu callback còn cần **ghi DB mới**, phải thiết kế transaction mới (chẳng hạn `REQUIRES_NEW` trong service được gọi qua proxy) thay vì giả định thao tác sẽ được commit cùng transaction đã kết thúc. Đoạn listener trên chỉ làm **cache eviction**.

Với hệ thống cần gửi sự kiện đủ tin cậy, cân nhắc **transactional outbox**: cùng transaction nguồn ghi sự kiện vào bảng outbox, một worker khác phát lại cho đến khi xử lý thành công. Consumer phải xử lý duplicate, sai thứ tự và độ trễ. TTL có thể là đường dự phòng, không phải lý do bỏ qua mất event nếu nghiệp vụ cần độ mới nghiêm ngặt.

## 10. Cache transaction-aware không đồng nghĩa hai hệ thống commit nguyên tử

Một số thành phần Spring Cache có thể hỗ trợ cơ chế **transaction-aware**: trì hoãn những thao tác cache tương thích cho đến sau commit khi tham gia transaction do Spring quản lý. Đây là trợ giúp hữu ích để tránh ghi cache trước commit trong một số trường hợp.

Tuy nhiên cần hiểu đúng phạm vi:

- Chỉ những thao tác được **wrapper/provider thực sự hỗ trợ** mới được hoãn theo semantics đã triển khai.
- Chúng **không tạo một giao dịch phân tán nguyên tử** giữa PostgreSQL và Redis.
- Nếu commit DB thành công nhưng thao tác cache sau commit thất bại, hai trạng thái vẫn có thể khác nhau.
- Chúng không tự giải quyết stale fill, event mất, replica lag hoặc L1 nhiều instance.
- Thứ tự interceptor/proxy và kiểu `CacheManager` phải được kiểm thử; không suy ra chỉ bằng việc thấy `@Transactional` trên method.

**Giải pháp thiết kế an toàn hơn là làm rõ trách nhiệm:** transaction DB lo invariant và commit; event/outbox + invalidation lo cache; cache-aside chỉ nạp từ nguồn đủ mới cho dữ liệu phù hợp.

## 11. Redis và Caffeine đọc theo hai đồng hồ khác nhau

Giả sử một yêu cầu có đường đọc:

```text
Client -> Spring Service -> Caffeine L1 -> Redis L2 -> PostgreSQL
```

**Caffeine** là cache riêng trong JVM. Các mục có tuổi và trạng thái invalidation cục bộ. Một instance có thể giữ rev 10 trong khi Redis đã có rev 11, hoặc một instance khác đã thấy rev 11.

**Redis** là cache dùng chung, nhưng một lần `GET` không tự biết transaction PostgreSQL của client đang dùng snapshot nào. `SET EX 60` đặt TTL cho Redis value, **không bảo đảm value cùng revision với transaction**. Nếu cache key bị xóa, nhiều request đồng thời có thể truy vấn DB và ghi theo thứ tự khác nhau.

### Đặc điểm cần xem xét

| Vấn đề | Caffeine L1 | Redis L2 |
| --- | --- | --- |
| **Phạm vi** | Từng tiến trình | Dùng chung giữa nhiều tiến trình |
| **Transaction DB** | Không tự thuộc snapshot DB | Không tự thuộc snapshot DB |
| **Invalidation** | Cần xóa trên từng node hoặc giới hạn tuổi | Một lần xóa đúng key tác động vùng Redis dùng chung |
| **TTL** | Theo policy như `expireAfterWrite` hoặc `expireAfterAccess` | TTL key như `EX`/`PX`, lệnh `GET` không tự gia hạn |
| **Race khi fill** | Có thể xảy ra trong/nhiều instance | Có thể xảy ra giữa nhiều client; cần CAS/fencing nếu phải chặn |
| **Version-aware put** | Có thể dùng thao tác nguyên tử cục bộ theo key | Có thể dùng Lua/transaction phù hợp trên cùng key/slot |
| **Nguồn stale** | Có thể nạp lại từ Redis L2 đã cũ | Có thể nạp lại từ read replica đã cũ |

Với transaction dài, **không đủ để đặt TTL L1 ngắn** rồi cho rằng DB snapshot và cache sẽ nhất quán. L1 có thể copy bản cũ từ L2 và bắt đầu một TTL mới. Nếu cần hard freshness deadline, phải theo dõi tuổi tính từ lần xác nhận với nguồn và không gia hạn ngầm qua các tầng.

## 12. Read replica làm phức tạp giao dịch dài

Một transaction dài đọc từ replica có thể tiếp tục thấy bản cũ theo isolation/snapshot của replica. Sau khi writer commit trên primary, invalidation xóa cache; một cache miss lại đọc từ replica đang trễ:

```text
T0 Primary product rev=11, Replica rev=10
T1 CDC/event xóa Redis key rev=10
T2 Reader đang dùng Replica SELECT -> rev=10
T3 Reader nạp Redis rev=10, đặt TTL mới 60 giây
T4 Replica bắt kịp rev=11
```

Việc invalidation thành công **không đảm bảo** lần fill kế tiếp đủ mới. Các cách ứng phó:

1. Đối với dữ liệu dùng để quyết định giao dịch, **đọc từ primary hoặc nguồn phù hợp với mức nhất quán cần thiết**.
2. Nếu client mang `minRevision=11` từ lần ghi, chỉ chấp nhận kết quả có revision đạt ngưỡng; nếu replica chưa theo kịp thì đợi có giới hạn, chuyển nguồn hoặc trả lỗi.
3. Dùng version floor/fencing để không đưa rev 10 trở lại cache sau khi đã biết rev 11.
4. Với dữ liệu tham khảo được phép stale, chọn TTL và theo dõi replication lag trong ngân sách độ mới.

Đừng ghi `validatedAt = now` rồi coi bản rev 10 từ replica là “bản mới nhất” chỉ vì cache vừa được nạp. **Tuổi mục cache** và **độ mới thực sự so với nguồn** là hai đại lượng khác nhau.

## 13. Giao dịch dài, delete và negative cache

Negative caching lưu một dấu **`NOT_FOUND`** khi nguồn xác nhận không có dữ liệu. Nó có thể nguy hiểm trong giao dịch dài:

```text
T0 T1 (snapshot cũ) đọc DB: order-42 không tồn tại
T1 T2 tạo order-42 và COMMIT
T2 T2 invalidation negative key
T3 T1 lưu NOT_FOUND vào cache sau invalidation
T4 GET mới -> cache hit NOT_FOUND, dù order-42 đã tồn tại
```

Đây là **stale negative fill**. Dấu âm được ghi từ snapshot trước khi đối tượng tồn tại; nếu không có revision của sự vắng mặt, việc phát hiện dữ liệu cũ còn khó hơn bản dương.

Các nguyên tắc:

- **Không cache một kết quả vắng mặt được lấy từ snapshot giao dịch kéo dài** như thể đó là kết luận hiện tại của nguồn.
- Chỉ negative-cache khi đường đọc có đủ bằng chứng vắng mặt theo hợp đồng, với TTL ngắn và đúng phạm vi tenant/user.
- Invalidate dấu âm sau `CREATE`; nhưng xử lý thêm race nạp muộn hoặc giới hạn TTL chấp nhận được.
- Không biến `403`, timeout, lỗi DB hoặc replica chưa theo kịp thành `NOT_FOUND`.
- Nếu cần cam kết mạnh, dùng generation/tombstone/version registry hoặc đường đọc trực tiếp có thẩm quyền trước khi khẳng định không tồn tại.

Cũng cần kiểm tra chiều ngược: sau khi `DELETE` commit, một reader cũ có thể ghi lại giá trị dương khiến đối tượng như “tái xuất hiện” trong cache. Version/tombstone của thao tác xóa có thể ngăn payload cũ trở lại.

## 14. Không nên giữ DB transaction mở để chờ nạp hoặc làm mới cache

Một anti-pattern:

```java
@Transactional
public void processOrder(...) {
    updateOrderInDatabase();
    callExternalPaymentGateway();  // chờ mạng vài giây
    warmRedisCacheForManyKeys();    // tải thêm Redis/DB
    sendEmail();
    // commit xảy ra khi method kết thúc
}
```

Ví dụ này có thể giữ connection/lock/snapshot lâu hơn cần thiết, tăng contention và khiến lỗi thanh toán/email ảnh hưởng vòng đời transaction. Hơn nữa, `warmRedisCacheForManyKeys()` trước commit có thể nạp dữ liệu chưa commit hoặc từ snapshot không phù hợp.

Hướng tổ chức tốt hơn cho đa số quy trình:

```text
Bước A - xử lý ngoài transaction:
  xác thực, chuẩn bị request, đọc cache để hiển thị/hint nếu cần
  gọi các dịch vụ không phụ thuộc transaction DB hoặc tạo intent theo thiết kế

Bước B - transaction DB ngắn:
  đọc/xác minh dữ liệu có thẩm quyền
  thực hiện UPDATE/INSERT với lock/version phù hợp
  ghi outbox event nếu cần bảo đảm phát sự kiện
  COMMIT

Bước C - sau commit:
  gửi xử lý bất đồng bộ (queue/outbox worker)
  invalidate cache theo key/generation
  thực hiện công việc phụ/notification có retry và idempotency
  cho lượt GET kế tiếp nạp lại từ nguồn đủ mới
```

**Không tách transaction mù quáng** nếu một nghiệp vụ đòi hỏi các thay đổi trong một transaction nguyên tử. Điều cần làm là **giảm những công việc không cần transaction** nằm giữa `BEGIN` và `COMMIT`, đồng thời thiết kế sự nhất quán giữa các bước.

Đối với workflow kéo dài nhiều phút, hãy lưu trạng thái nghiệp vụ, idempotency key và revision, rồi xác minh điều kiện ở **mỗi transaction ngắn**. Nếu có bước thất bại, dùng retry/bù trừ hoặc bước phục hồi nghiệp vụ, không cố kéo một transaction DB duy nhất qua nhiều dịch vụ.

## 15. Bảng quyết định theo mức độ rủi ro của dữ liệu

| Dữ liệu được đọc | Đọc cache trong transaction? | Lý do/điều kiện |
| --- | --- | --- |
| Tên/ảnh sản phẩm phục vụ hiển thị | **Có thể**, nếu chấp nhận stale | Không tham gia invariant giao dịch và quyền vẫn được kiểm tra |
| Giá tham khảo hiển thị trước khi mua | **Có**, nhưng chỉ như hint | Khi chốt đơn cần chính sách xác minh giá/quote hợp lệ tại nguồn |
| Giá dùng để tính tiền cuối cùng | **Không dựa riêng vào cache** | Phải dùng giá có thẩm quyền hoặc quote được ràng buộc |
| Tồn kho hiển thị | **Có thể** với thông báo là tham khảo | Không dùng cache để quyết định giữ/bán hàng cuối cùng |
| Số lượng tồn kho để trừ hàng | **Không dùng giá trị cache làm điều kiện cuối** | Cần UPDATE có điều kiện, lock hoặc cơ chế giữ hàng tại nguồn |
| Quyền truy cập bị thu hồi tức thời | **Không dựa vào cache stale** | Chính sách bảo mật cần xác minh phù hợp ở mỗi request/quyết định |
| Cấu hình tĩnh ít thay đổi | **Có thể** | Cần version/TTL/invalidation theo yêu cầu của cấu hình |
| Tổng hợp báo cáo không phục vụ quyết định ghi | **Có thể** | Cho phép dữ liệu có độ trễ, thể hiện “cập nhật đến...” |
| `NOT_FOUND` trong snapshot dài | **Rất thận trọng/không** | Có thể che khuất bản ghi được tạo sau snapshot |

Một số giá trị vừa dùng để hiển thị vừa dùng để quyết định. **Hãy phân loại theo thao tác sử dụng**, không chỉ theo tên DTO hoặc tên bảng.

## 16. Đo gì để biết đang có lỗi nhất quán?

Chỉ nhìn cache hit rate và latency có thể bỏ sót lỗi nghiêm trọng: một cache trả dữ liệu cũ rất nhanh vẫn là cache phục vụ sai.

| Chỉ số | Dấu hiệu cần tìm |
| --- | --- |
| **DB transaction duration** (p50/p95/p99) | Transaction dài bất thường, lock/connection bị giữ lâu |
| **Active transaction/connection pool utilization** | Nhiều transaction đang chờ I/O hoặc chiếm kết nối |
| **Lock wait/deadlock/serialization retry** | Contention và chi phí do transaction dài |
| **Cache hit/miss theo vùng** | Hiệu quả tăng tốc của dữ liệu tham khảo |
| **Cache fill rejection theo revision** | Reader cũ cố ghi sau khi đã có bản mới |
| **Commit-to-invalidate lag** | Cửa sổ cache cũ tồn tại sau commit |
| **Commit-to-visible lag** | Thời gian người dùng thật sự nhìn thấy version mới |
| **Stale-read/revision mismatch (sampling)** | Giá trị cache so với nguồn không đồng nhất |
| **Read replica lag** | Nạp lại cache từ nguồn đang chậm |
| **Redis/Caffeine TTL, eviction, memory** | Bản cũ còn hạn, bản mới bị evict hoặc gây tải nạp |
| **DB QPS khi cache miss/refresh** | Tải nguồn sau invalidation hoặc TTL hết |
| **Cache stampede/coalescing effectiveness** | Số lần load trùng key sau một thay đổi |

Không gắn mỗi `tenantId`/`productId` làm label metrics có cardinality rất cao. Với phiên bản cụ thể, dùng trace/log có quyền truy cập và giới hạn dữ liệu nhạy cảm.

### Tình huống test cần dựng bằng thứ tự cố ý

**Test 1 — rollback sau khi ghi:**

```text
BEGIN T1
UPDATE product rev 11
(giả lập cache PUT nếu có)
ROLLBACK T1
ASSERT: cache không phục vụ bản chưa commit rev 11
```

**Test 2 — cache hit trong transaction đã thay đổi dữ liệu:**

```text
Redis product rev 10
BEGIN T1
UPDATE product rev 11 (chưa commit)
T1 gọi cached reader
ASSERT: transaction không dùng cache rev 10 cho quyết định nghiệp vụ
```

**Test 3 — stale fill đến sau invalidation:**

```text
Reader A đọc rev 10 -> pause trước cache put
Writer commit rev 11 -> invalidate/advance version floor
Reader B nạp rev 11
Reader A resume -> cố put rev 10
ASSERT: cache không đi lùi về rev 10
```

**Test 4 — snapshot cũ + replica trễ:**

```text
T1 mở snapshot đọc rev 10
T2 commit rev 11, xóa Redis
Reader miss đọc replica rev 10
ASSERT: hệ thống không coi rev 10 là hợp lệ nếu minRevision=11
```

**Test 5 — nhiều tầng cache:**

```text
Instance A và B có Caffeine L1 rev 10
Redis L2 đã invalidated rev 10
ASSERT: mọi instance tuân thủ ngân sách stale đã công bố
```

Ngoài ra cần kiểm tra `NOT_FOUND` sau `CREATE`, cache value cũ sau `DELETE`, event invalidation thất lạc, database timeout, Redis không sẵn sàng, retry transaction và trường hợp một transaction chạy vượt timeout dự kiến.

## 17. Bài tập: chốt đơn khi một giao dịch kéo dài

Một hệ thống có:

```text
API -> Caffeine L1 (TTL 15s)
    -> Redis L2 (TTL 60s)
    -> PostgreSQL (primary + read replica)

Product p-9: price=100000, revision=30
Order confirmation chạy trong @Transactional
```

Diễn biến:

```text
T0  Người dùng mở trang checkout; cache trả price=100000, rev=30
T1  Confirm API mở transaction DB
T2  Confirm API gọi một dịch vụ ngoài, mất 4 giây
T3  Admin commit price=120000, rev=31 tại primary
T4  Event invalidation xóa Redis, nhưng Caffeine của một node còn rev=30
T5  Confirm API đọc @Cacheable product trên node đó: rev=30
T6  Confirm API tính tiền, INSERT order, COMMIT
T7  GET order được phục vụ từ một replica đang trễ
```

Hãy giải quyết:

1. **Rủi ro tại T2:** vì sao không nên giữ transaction DB mở trong lúc chờ lời gọi mạng?
2. **Rủi ro tại T5:** tại sao `@Transactional` không làm `@Cacheable` trả dữ liệu cùng snapshot DB?
3. **Yêu cầu về giá:** nếu phải chốt theo giá mới nhất, ở bước nào nên kiểm tra revision/giá có thẩm quyền và cơ chế DB nào cần đảm bảo không có race trước commit?
4. **Nếu giá đã được giữ bằng quote hợp lệ:** cần lưu và kiểm tra những điều kiện nào thay vì đòi giá cache luôn mới?
5. **Caffeine L1:** vì sao event xóa Redis không tự làm rev 30 biến mất ở tất cả instance?
6. **Sau commit:** làm sao đảm bảo người dùng đọc được đơn vừa tạo khi replica chậm, và vì sao negative caching có thể gây lỗi?
7. **Stale fill:** nếu một reader rev 30 ghi vào Redis sau event rev 31, phải bảo vệ cache ra sao?
8. **Kiểm thử/metric:** chọn ít nhất ba test race và năm chỉ số cho phép chứng minh thiết kế vừa đúng vừa đáp ứng latency.

### Hướng giải tham khảo

Tách lời gọi ngoài transaction nếu không vi phạm invariant; mở một **transaction ngắn** để kiểm chứng giá hoặc quote và ghi đơn. Nếu chính sách chốt theo giá hiện hành, bảo đảm điều kiện revision/giá tại DB bằng lock, thao tác có điều kiện hoặc cơ chế phù hợp với concurrency. `@Cacheable` chỉ phục vụ **hiển thị/hint**, không đưa giá cache thành sự thật giao dịch. Sau commit, dùng đường đọc có thẩm quyền hoặc `minRevision` nếu cần read-your-writes; cache invalidation cần bao phủ L1/L2 và tránh stale fill bằng revision floor khi mức nhất quán đòi hỏi.

### Checklist trước khi triển khai

- [ ] Phân biệt DB transaction vật lý và workflow dài nhiều bước.
- [ ] Xác định dữ liệu nào chỉ để hiển thị, dữ liệu nào tham gia invariant của transaction.
- [ ] Không dùng Redis/Caffeine làm nguồn bảo đảm snapshot isolation DB.
- [ ] Đọc cache trước transaction chỉ là hint; revalidate trong transaction ghi nếu cần.
- [ ] Không nạp shared cache bằng dữ liệu chưa commit; đã kiểm thử rollback.
- [ ] Có chiến lược invalidation sau commit và xử lý sự kiện mất/đến muộn.
- [ ] Đã xử lý stale fill, read replica lag và việc L1 không tự đồng bộ với L2.
- [ ] Đã xác định thời điểm phân quyền, version/optimistic locking và idempotency.
- [ ] Đã rút ngắn transaction, đặt timeout và tránh gọi dịch vụ ngoài khi transaction đang mở nếu có thể.
- [ ] Đã đo transaction duration, hit/miss, commit-to-visible, stale read và tải nguồn.

## Kết luận

**Đọc cache trong một giao dịch dài không biến giá trị cache thành dữ liệu thuộc snapshot hay isolation của giao dịch đó.** Đọc trước transaction có thể nhanh nhưng cần kiểm chứng lại trước khi ghi; đọc trong transaction chỉ an toàn cho dữ liệu không quyết định invariant, còn dữ liệu quan trọng phải được xác minh tại nguồn với lock/version/điều kiện phù hợp; đọc sau commit cần lưu ý invalidation, replica lag và cache nhiều tầng. Đừng ghi dữ liệu chưa commit vào cache dùng chung hoặc kéo dài DB transaction để warm cache và gọi mạng. Kết hợp **giao dịch ngắn, dữ liệu có thẩm quyền, invalidation sau commit, version guard khi cần và đo độ mới thực tế** sẽ giúp cache giảm độ trễ và tải nguồn mà không làm sai tính đúng đắn của giao dịch.
