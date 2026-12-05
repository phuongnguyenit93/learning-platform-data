# Nguy cơ công bố dữ liệu vào cache trước khi commit

> **Chương:** Giao dịch  
> **Module:** DATA_CACHING

Một ứng dụng lưu giá sản phẩm vào database và Redis. Lập trình viên viết: **cập nhật database → ghi ngay giá mới vào Redis → trả thành công**. Luồng này có vẻ hợp lý, nhưng database có thể **chưa commit** tại lúc Redis nhận giá mới. Nếu transaction sau đó rollback, database giữ giá cũ trong khi Redis đã công bố giá mới cho mọi request khác. Một transaction lẽ ra không để lại thay đổi lại tạo ra một bản sao cache sai.

Bài học thuộc **DATA_CACHING**, module thiết kế cache để giảm độ trễ và tải nguồn mà vẫn kiểm soát tính đúng đắn, độ mới và dung lượng. Trong chương **Giao dịch**, chúng ta tập trung vào ranh giới giữa **trạng thái trong transaction chưa được commit** và **dữ liệu cache đã được công bố cho người đọc khác**, rồi liên hệ với Caffeine, Redis, Spring Cache, TTL, invalidation, eviction, cache stampede và vận hành hệ thống nhiều instance.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **thực thi lệnh UPDATE**, **flush SQL**, **commit thành công** và **công bố một cache entry**.
2. Giải thích vì sao cập nhật cache trước commit có thể gây **dirty publication**, mất đồng bộ sau rollback hoặc hiển thị dữ liệu không từng tồn tại ở trạng thái đã commit.
3. Nhận diện rủi ro tương tự khi **xóa cache trước commit**, rồi một request khác tải lại phiên bản cũ.
4. Chọn cách đồng bộ cache sau commit bằng orchestration, Spring transaction synchronization, `@TransactionalEventListener(AFTER_COMMIT)` hoặc outbox.
5. Xử lý race giữa reader/loader và writer, sự cố sau commit, cache nhiều tầng và read replica trễ.
6. Xây dựng bài kiểm thử đồng thời và đo độ trễ từ commit tới khi cache phản ánh dữ liệu mới.

## 2. Điều gì được bảo đảm bởi database transaction?

Xét thao tác đổi giá sản phẩm:

~~~sql
BEGIN;
UPDATE products SET price = 149000, version = version + 1
WHERE tenant_id = 'acme' AND id = 42;
-- Có thể còn nhiều kiểm tra/ràng buộc hoặc thao tác khác.
COMMIT;
~~~

Trước khi transaction commit, giá trị 149.000 đồng có thể đã tồn tại trong **trạng thái riêng của transaction**, nhưng chưa nhất thiết được công bố cho các transaction độc lập. Một transaction có thể kết thúc bằng `ROLLBACK` khi phát hiện lỗi nghiệp vụ, vi phạm constraint, deadlock, timeout hoặc một exception dẫn tới rollback theo chính sách của framework.

| Mốc | Ý nghĩa | Có thể an toàn coi là dữ liệu đã commit? |
| --- | --- | --- |
| Gọi repository `save()` | Có thể chỉ ghi trong persistence context, chưa phát SQL. | **Chưa.** |
| Flush/execute `UPDATE` | SQL đã tới database trong transaction. | **Chưa.** |
| Method nghiệp vụ kết thúc | Code trong method đã chạy xong. | **Chưa chắc**: transaction có thể nằm ngoài method, commit sau đó. |
| Database xác nhận commit | Thay đổi đã được commit theo bảo đảm của nguồn dữ liệu. | **Có**, theo contract của database. |
| Redis `SET`/`DEL` hoàn tất | Cache đã thay đổi tại Redis. | Không nói gì về commit của database. |

**Đường biên quan trọng:** database transaction thường **không bao gồm** Redis, Caffeine hay một cache server khác. Cách ly giao dịch của database không tự ngăn các request khác nhìn thấy một `SET` cache được thực hiện quá sớm.

### “Công bố” là gì?

Trong bài này, **công bố dữ liệu vào cache** nghĩa là tạo/thay một entry mà các request khác có thể đọc được trước khi transaction nguồn thành công. Công bố có thể xảy ra qua:

- Redis `SET`, `HSET` hoặc một API cache dùng chung.
- Caffeine `put` ở JVM mà nhiều thread cùng dùng.
- Spring `@CachePut` hoặc một hàm gọi `Cache.put`.
- Đưa payload chưa commit vào near-cache, CDN hoặc một lớp cache dùng chung khác.

Ngay cả cache cục bộ cũng có rủi ro: các **thread khác trong cùng tiến trình** có thể nhìn giá trị, và nếu request đó tiếp tục truyền kết quả ra bên ngoài, dữ liệu chưa commit đã bị lộ về mặt ứng dụng.

## 3. Tai nạn thứ nhất: rollback nhưng cache vẫn giữ giá mới

Giả sử database và Redis ban đầu đều lưu phiên bản 8, giá 159.000 đồng.

~~~text
T1   Transaction A BEGIN.
T2   A UPDATE database: price = 149000, version = 9 (chưa commit).
T3   A SET Redis product:42 = {price:149000, version:9}.
T4   Request B GET Redis và trả price = 149000 cho người dùng.
T5   A phát hiện lỗi, ROLLBACK.
T6   Database trở về version 8, price = 159000.
T7   Redis vẫn giữ version 9 nếu không được khôi phục.
~~~

Kết quả nguy hiểm:

1. **Request B đã nhìn thấy dữ liệu chưa commit.** Việc xóa Redis sau rollback cũng không thể thu hồi response B đã nhận.
2. **Cache chứa trạng thái không hợp lệ** so với nguồn có thẩm quyền.
3. Redis có thể tiếp tục trả sai tới khi hết TTL, invalidation hay thao tác khắc phục.
4. Nếu dữ liệu là giá, tồn kho, hạn mức hoặc quyền truy cập, sai lệch có thể dẫn tới quyết định nghiệp vụ không chính xác.

~~~mermaid
sequenceDiagram
    participant W as Writer A
    participant DB as Database
    participant K as Redis / Cache
    participant R as Reader B
    W->>DB: BEGIN + UPDATE version 9
    Note over W,DB: Thay đổi CHƯA COMMIT
    W->>K: SET product:42 = version 9
    R->>K: GET product:42
    K-->>R: Version 9 chưa commit
    W->>DB: ROLLBACK
    Note over DB,K: DB version 8; cache vẫn version 9
~~~

Đây không phải lỗi do TTL quá dài hay cache hit rate thấp. **Thứ tự công bố đã sai**. Tăng TTL có thể làm hậu quả kéo dài; giảm TTL chỉ thu hẹp thời gian sai, **không ngăn request đọc giá trị chưa commit ngay ở T4**.

## 4. Tai nạn thứ hai: xóa cache trước commit làm nạp lại bản cũ

Một nhóm phát triển tránh `SET` sớm bằng cách xóa cache ngay sau `UPDATE`, nhưng **trước `COMMIT`**. Điều này cũng có thể sai:

~~~text
T1   A BEGIN, UPDATE database thành version 9 (chưa commit).
T2   A DEL Redis product:42.
T3   Reader B cache MISS.
T4   B đọc database trên transaction riêng, thấy version 8 còn commit.
T5   B SET Redis product:42 = version 8.
T6   A COMMIT version 9.
T7   Redis vẫn còn version 8 vì không còn invalidation sau commit.
~~~

Thao tác xóa tại T2 có thể đúng ý “làm mất hiệu lực bản cũ” nhưng xảy ra **quá sớm**. Request B đã có cơ hội **tái công bố bản cũ** trước khi writer commit.

~~~mermaid
sequenceDiagram
    participant W as Writer A
    participant DB as Database
    participant K as Cache
    participant R as Reader B
    W->>DB: BEGIN + UPDATE version 9
    W->>K: DEL product:42 trước COMMIT
    R->>K: GET product:42
    K-->>R: MISS
    R->>DB: SELECT (transaction độc lập)
    DB-->>R: Version 8 đã commit
    R->>K: SET product:42 = version 8
    W->>DB: COMMIT version 9
    Note over K,DB: Cache có thể tiếp tục giữ version 8
~~~

**Kết luận từ hai tai nạn:** cả **cache update** và **cache invalidation** cần được gắn với **ranh giới commit**. “Xóa an toàn hơn ghi” chỉ đúng trong một số khía cạnh (không tự đặt payload mới); xóa **trước commit** vẫn tạo cơ hội stale reload.

## 5. Một bẫy khác: đọc trong transaction rồi cache kết quả chưa commit

Không chỉ command handler mới gây vấn đề. Giả sử method đang nằm trong transaction:

~~~text
Transaction A BEGIN
  UPDATE products SET price = 149000
  gọi hàm đọc product để dựng response
  hàm đọc thấy giá 149000 từ chính transaction A
  cache.put(product:42, giá 149000)
  exception ở bước thanh toán -> ROLLBACK
~~~

Nhiều database cho phép transaction **đọc lại thay đổi của chính nó** trước commit. Đó là hành vi hợp lệ bên trong transaction, nhưng nếu kết quả đọc được ghi vào cache dùng chung ngay lập tức, dữ liệu chưa commit sẽ thoát khỏi phạm vi cách ly.

Ví dụ điển hình là một đường đọc có `@Cacheable` được kích hoạt bên trong một luồng ghi, hoặc code tự gọi `cache.get(key, loader)` và loader lấy dữ liệu từ transaction hiện tại. Nếu key đang miss, loader có thể đặt bản chưa commit vào cache.

**Biện pháp:** kiểm soát thời điểm **công bố entry** cho mọi đường đi, không chỉ đoạn code có `cache.put` rõ ràng. Với read path chạy trong transaction ghi, có thể tránh cache kết quả tạm thời, dùng cache chuyên biệt trong phạm vi transaction, hoặc chỉ publish sau khi commit và xác minh value được phép công bố.

## 6. Phân biệt bốn loại trạng thái khi giao dịch kết thúc

| Kết quả database | Kết quả thao tác cache | Diễn giải | Ứng xử cần cân nhắc |
| --- | --- | --- | --- |
| **Rollback** | Không thay cache | Mong muốn đối với thay đổi chưa commit. | Có thể trả lỗi ghi; cache cũ vẫn có thể dùng nếu trước đó hợp lệ. |
| **Rollback** | Cache đã ghi value mới | **Dirty publication.** | Cần khắc phục cache, nhưng không thu hồi được phản hồi đã lộ. |
| **Commit** | Cache update/invalidate thành công | Tốt trong trường hợp đơn giản. | Vẫn xét race đọc–ghi, replica và các key dẫn xuất. |
| **Commit** | Cache update/invalidate lỗi | Nguồn mới, cache có thể cũ. | Retry/outbox/TTL dự phòng; không khẳng định database rollback. |

Hai trạng thái cuối cùng có **khoảng cách không nguyên tử** giữa commit database và lệnh cache. Việc chuyển thao tác cache tới sau commit loại được một lớp lỗi, **không biến database + Redis thành một transaction chung**.

Một lỗi mạng khi nhận kết quả `COMMIT` còn có thể tạo trạng thái **commit outcome unknown** từ góc nhìn client: không nên mặc định rollback chỉ vì không nhận được ACK. Cần cơ chế xác minh/idempotency theo giao thức ghi của hệ thống.

## 7. Nguyên tắc nền tảng: database là nguồn có thẩm quyền

Với mô hình **cache-aside** thông thường:

1. Kiểm tra điều kiện và ghi dữ liệu vào database trong một transaction.
2. **Chỉ sau khi commit thành công** mới bắt đầu việc công bố hoặc xóa cache tương ứng.
3. Bảo đảm mọi cache key liên quan được cập nhật/xóa theo chính sách nhất quán.
4. Nếu cache sync thất bại, ghi nhận lỗi và có cơ chế phục hồi theo mức đảm bảo đã chọn.

~~~mermaid
flowchart TD
    A[Nhận yêu cầu ghi] --> B[Bắt đầu transaction]
    B --> C[Kiểm tra ràng buộc và ghi DB]
    C --> D{Commit thành công?}
    D -->|Không| E[Rollback / xử lý lỗi; không publish cache value mới]
    D -->|Có| F[Thực hiện hoặc lên lịch thao tác cache sau commit]
    F --> G{Cache sync thành công?}
    G -->|Có| H[Đường đọc sử dụng bản mới hoặc miss để nạp lại]
    G -->|Không| I[Retry / outbox / cảnh báo / fallback theo contract]
~~~

**Lưu ý:** nếu một yêu cầu ghi chỉ được xếp hàng bất đồng bộ mà chưa commit, trả `202 Accepted` có thể phù hợp hơn `200 OK đã lưu`. Đừng áp dụng quy tắc “sau ACK phải thấy bản mới” nếu ACK thực tế chỉ xác nhận đã nhận job; contract API phải nói đúng ý nghĩa.

## 8. Spring: @Transactional không tự biến cache thành một phần của transaction

Với Spring Boot dùng Spring Cache, hai ví dụ dễ bị hiểu nhầm:

~~~java
@Service
public class ProductService {
    private final ProductRepository repository;
    private final CacheManager cacheManager;

    public ProductService(ProductRepository repository,
                          CacheManager cacheManager) {
        this.repository = repository;
        this.cacheManager = cacheManager;
    }

    @Transactional
    public void changePrice(String tenantId, Long productId,
                            BigDecimal newPrice) {
        repository.updatePrice(tenantId, productId, newPrice);

        // NGUY HIỂM: phương thức vẫn ở trong transaction.
        Cache cache = cacheManager.getCache("productDetails");
        if (cache == null) {
            throw new IllegalStateException("Missing cache");
        }
        cache.put(tenantId + ":" + productId,
                  new ProductDto(productId, newPrice));

        // Một lỗi tiếp theo vẫn có thể khiến toàn bộ DB rollback.
        verifyOtherBusinessConstraints();
    }
}
~~~

`@Transactional` điều phối transaction trên **các tài nguyên tham gia vào transaction manager đó**. Một `Cache.put` trực tiếp tới Caffeine hoặc Redis thông thường **không tự chờ commit**. Ví dụ tạo `ProductDto` rút gọn cũng tiềm ẩn lỗi thiếu trường nếu cache thật chứa DTO đầy đủ — ở đây chỉ minh họa ranh giới thời gian.

### @CachePut và @CacheEvict có tự chạy sau commit?

Không được mặc định như vậy:

- `@CachePut` thực thi phương thức rồi đưa kết quả vào cache theo key.
- `@CacheEvict` với `beforeInvocation = false` thực hiện eviction **sau khi phương thức được gọi thành công**.
- **“Sau phương thức” không đồng nghĩa “sau transaction đã commit”** nếu transaction còn được quản lý bởi tầng ngoài hoặc thứ tự interceptor không như tưởng tượng.
- `beforeInvocation = true` còn có thể xóa cache **trước khi method thực thi**, càng không thích hợp khi muốn invalidate chỉ sau commit.

Ví dụ một service ngoài mở transaction, sau đó gọi một bean có `@CacheEvict` rồi tiếp tục xử lý; eviction có thể được thực hiện khi transaction ngoài **vẫn chưa kết thúc**. Hãy xác minh transaction boundary, thứ tự interceptor, proxy và cách provider thực thi thay vì suy từ tên annotation.

### Lưu ý self-invocation

Với cơ chế proxy Spring thông thường, một method trong cùng bean gọi trực tiếp method khác có `@Transactional` hay `@CacheEvict` có thể **bỏ qua interceptor**. Khi triển khai, tổ chức lớp service để đường gọi thực sự đi qua Spring proxy hoặc điều phối theo cách được framework hỗ trợ; không dựa vào annotation mà không kiểm tra hành vi runtime.

## 9. Cách an toàn cơ bản: sự kiện sau commit

Với ứng dụng Spring có transaction database, có thể phát một event trong method ghi và chỉ xử lý cache ở **pha AFTER_COMMIT**:

~~~java
public record ProductChanged(
    String tenantId, Long productId,
    long committedVersion) {}

@Service
public class ProductCommandService {
    private final ProductRepository repository;
    private final ApplicationEventPublisher publisher;

    public ProductCommandService(
            ProductRepository repository,
            ApplicationEventPublisher publisher) {
        this.repository = repository;
        this.publisher = publisher;
    }

    @Transactional
    public void changePrice(
            String tenantId, Long productId, BigDecimal price) {
        long newVersion =
            repository.updatePriceAndReturnVersion(
                tenantId, productId, price);

        // Phát trong transaction, listener chỉ chạy AFTER_COMMIT.
        publisher.publishEvent(
            new ProductChanged(tenantId, productId, newVersion));
    }
}

@Component
public class ProductCacheListener {
    private final CacheManager cacheManager;

    public ProductCacheListener(CacheManager cacheManager) {
        this.cacheManager = cacheManager;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void afterCommit(ProductChanged event) {
        Cache cache = cacheManager.getCache("productDetails");
        if (cache == null) {
            throw new IllegalStateException("Missing productDetails cache");
        }
        cache.evict(event.tenantId() + ":" + event.productId());
    }
}
~~~

Trong ví dụ, repository thực hiện cập nhật có version trong transaction; các kiểu ứng dụng và imports được giả định đã có. Khi transaction **rollback**, listener `AFTER_COMMIT` thông thường **không xử lý event**. Khi commit thành công, listener chạy sau mốc commit để xóa entry chi tiết tương ứng.

**Giới hạn cần ghi rõ:**

1. Listener nội bộ không phải hàng đợi bền vững. Tiến trình có thể crash **sau commit nhưng trước khi listener xử lý**.
2. Nếu Redis/Caffeine lỗi, listener có thể thất bại khi dữ liệu nguồn **đã commit**.
3. Nếu event dispatcher được cấu hình bất đồng bộ, phải hiểu thứ tự, retry và độ trễ riêng.
4. `@TransactionalEventListener` mặc định gắn với transaction đang hoạt động; nếu không có transaction phù hợp, hành vi nhận event không giống đường có transaction (trừ khi cấu hình fallback theo chủ đích).
5. Ở pha sau commit, tài nguyên transaction có thể còn được gắn với luồng; nếu listener cần **ghi database bằng một transaction mới**, phải xác định ranh giới mới (chẳng hạn `REQUIRES_NEW`) thay vì tưởng một thao tác DB sau commit sẽ được commit bởi transaction đã xong.
6. Ví dụ chỉ xóa **key chi tiết**. Các key danh sách/search/count có phụ thuộc phải được xử lý riêng.

Đây là cách tốt để **đặt đúng mốc thời gian** trong một tiến trình, chưa phải giải pháp giao hàng sự kiện bền vững hay nhất quán toàn cụm.

## 10. Transaction-aware CacheManager: trì hoãn thao tác cache

Spring có cơ chế như `TransactionAwareCacheManagerProxy` để các thao tác cache phù hợp (ví dụ `put`/`evict`/`clear` qua wrapper) được **trì hoãn tới giai đoạn after-commit** của transaction Spring đang hoạt động.

Ý tưởng:

~~~text
Service mở transaction
  -> DB UPDATE
  -> cache.put(...) qua transaction-aware wrapper
  -> wrapper ghi nhớ thao tác, CHƯA công bố ngay
  -> transaction COMMIT
  -> callback sau commit thực hiện cache.put(...)
~~~

Cần phân biệt:

- Đây là **điều phối phía ứng dụng**, không phải two-phase commit giữa database và cache.
- Nó không bảo đảm các thao tác cache được retry bền vững nếu tiến trình sập sau commit.
- Các API cần trả kết quả ngay như `putIfAbsent` hoặc `evictIfPresent` có thể **không thể trì hoãn** cùng cách, vì tính chất “thực thi ngay” của chúng.
- Cache provider, wrapper và cách sử dụng transaction-aware cần được kiểm thử bằng rollback và nhiều request cạnh tranh.
- Nếu code giữ **reference tới cache gốc** và gọi trực tiếp `put`, có thể bỏ qua wrapper transaction-aware.

**Nguyên tắc lựa chọn:** có thể dùng wrapper khi cần giải pháp ngắn gọn cho các thao tác cache đã biết; dùng event `AFTER_COMMIT` khi cần biểu diễn rõ hành động sau commit; dùng **outbox/CDC** khi cần bảo đảm thao tác đồng bộ không mất vì crash. Không xem chúng là các tên gọi thay thế hoàn toàn cho nhau.

## 11. Khi cần độ tin cậy cao: transactional outbox

Giả sử database commit thành công, rồi server sập **trước khi gọi Redis DEL**. Redis có thể giữ bản cũ trong suốt TTL. Nếu yêu cầu chỉ “best effort”, sự cố này có thể được chấp nhận có điều kiện; nếu cần **sự kiện đồng bộ chắc chắn được thử lại**, nên dùng **transactional outbox**.

### Luồng điển hình

~~~mermaid
sequenceDiagram
    participant API as Command service
    participant DB as Database
    participant P as Outbox publisher
    participant K as Redis / Cache
    API->>DB: BEGIN
    API->>DB: UPDATE product version 9
    API->>DB: INSERT outbox ProductChanged(v9)
    API->>DB: COMMIT cả product và outbox
    DB-->>API: Commit OK
    P->>DB: Đọc outbox đã commit
    DB-->>P: Event ProductChanged(v9)
    P->>K: Evict / bump generation
    K-->>P: Đã xử lý
    P->>DB: Đánh dấu event đã gửi/xử lý
~~~

Tính chất quan trọng: **thay đổi bản ghi và việc ghi event vào outbox dùng cùng transaction database**. Nếu transaction rollback, không có bản ghi thay đổi lẫn event tương ứng. Nếu commit thành công, event tồn tại bền vững và publisher có thể đọc lại sau khi tiến trình khởi động lại.

### Pseudocode

~~~java
@Transactional
public void changePrice(String tenantId, long id, BigDecimal price) {
    long newVersion =
        repository.updatePriceAndReturnVersion(tenantId, id, price);

    outboxRepository.insert(new OutboxEvent(
        UUID.randomUUID().toString(),
        "ProductChanged",
        tenantId,
        id,
        newVersion
    ));
}
~~~

`OutboxEvent` là kiểu giả định của ứng dụng. Publisher chạy riêng, đọc event chưa xử lý và thực hiện invalidation có retry, theo dõi backlog và dead-letter/alert khi quá hạn.

### At-least-once và tính lặp lại

Publisher có thể xử lý cache thành công nhưng sập **trước khi đánh dấu outbox hoàn tất**, khiến event được phát lại. Do đó consumer cần **idempotent** hoặc xử lý trùng lặp an toàn:

- `DEL key` thường idempotent về kết quả xóa, nhưng event DEL trễ có thể tạo thêm miss.
- Ghi đè cache theo payload của event cũ **không an toàn** nếu event mới hơn đã được áp dụng.
- `INCR generation` xử lý trùng event sẽ tăng nhiều lần ngoài dự tính; dù không nhất thiết trả bản cũ, nó gây nhiều miss. Nếu phải tăng đúng một lần theo event, cần deduplication/event ledger hoặc generation token từ nguồn có thứ tự.
- Có thể dùng `eventId`, `aggregateVersion` và so sánh version để chống ghi lùi và phát lại.

**Outbox bảo vệ việc phát event, không tự tạo strong consistency**. Giữa commit và lúc consumer xử lý event vẫn có một **cửa sổ stale**. Những read yêu cầu read-your-writes hoặc độ mới mạnh cần barrier/đường đọc bổ sung.

## 12. CDC: lấy sự kiện từ thay đổi đã commit

**Change Data Capture** có thể đọc log thay đổi đã commit của database và tạo sự kiện invalidation mà không bắt ứng dụng gọi Redis trong transaction.

Ưu điểm tiềm năng:

- Sự kiện dựa trên thay đổi nguồn đã commit.
- Giảm khả năng quên phát event trong một code path, nếu phạm vi bảng/log được cấu hình đầy đủ.
- Có thể phục hồi tiến trình đọc log từ mốc đã lưu.

Đánh đổi:

- Cần vận hành connector, offset, retry và giám sát lag.
- Cần ánh xạ thay đổi bảng sang **cache key phụ thuộc**; chỉ biết row ID chưa đủ cho query danh sách/tổng hợp.
- Các sự kiện liên quan nhiều bảng/transaction có thể cần xử lý ordering và gom nhóm.
- Consumer vẫn có thể trễ, xử lý lặp, hoặc cần phối hợp khi cache/Redis mất kết nối.

**CDC khác transaction-aware cache:** CDC xuất phát từ thay đổi database đã commit; wrapper chỉ trì hoãn một số thao tác cache tại tiến trình ứng dụng. Cả hai đều có vị trí sử dụng riêng.

## 13. Redis: SET và DEL nguyên tử riêng lẻ, không chung transaction với DB

Các lệnh Redis có thể được dùng sau commit:

~~~redis
# Phương án 1: xóa để lần đọc kế tiếp tải từ nguồn.
DEL tenant:acme:product:42

# Phương án 2: cập nhật DTO đã xác nhận mới nhất và TTL.
SET tenant:acme:product:42 '{"id":42,"price":149000,"version":9}' EX 300
~~~

Hai lệnh là **phương án thay thế**, không nhất thiết gọi nối tiếp. `DEL` thường hợp khi không có đầy đủ DTO mới; `SET` có thể giảm cache miss nếu giá trị mới đã sẵn có và đủ tin cậy.

**Một lệnh Redis được áp dụng nguyên tử tại Redis không có nghĩa database và Redis cùng commit nguyên tử.** Redis `MULTI/EXEC` gom thao tác Redis; nó **không bao gồm transaction** của database độc lập. Nếu chạy `SET` trong DB transaction rồi DB rollback, Redis không tự rollback theo.

### Thứ tự giá trị giữa các writer

Ngay cả khi mọi thao tác `SET` chỉ chạy **sau commit**, vẫn có race:

~~~text
Writer A: DB commit version 9; chuẩn bị SET cache version 9.
Writer B: DB commit version 10; SET Redis version 10.
Writer A: do chậm mạng, SET Redis version 9 sau cùng.

Cache trở thành version 9 dù database là version 10.
~~~

Đây là **stale overwrite sau commit**, khác với dirty publication trước commit. Nếu chọn update cache sau commit trong môi trường nhiều writer, cần chính sách version-aware:

1. Mang version có thứ tự được nguồn bảo đảm vào cache payload.
2. Chỉ cho công bố version không thấp hơn version hợp lệ đã biết.
3. Dùng compare-and-set nguyên tử tại cache store (script/transaction phù hợp), không “GET kiểm tra → SET” tách rời nếu cần chống race.
4. Xét trường hợp key đã hết TTL/DEL: **không có version trong cache không có nghĩa version gửi đến là mới nhất của nguồn**. Có thể cần generation/fencing hoặc luồng event có thứ tự.

Với chỉ `DEL` theo event, sự kiện cũ lặp có thể tăng miss nhưng ít gây “ghi lùi value” hơn; tuy vậy chưa xử lý race reader đã nạp bản cũ.

## 14. Caffeine: cache cục bộ cũng có dirty publication

Caffeine thường được sử dụng bên trong một JVM:

~~~java
Cache<String, ProductDto> cache = Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterWrite(Duration.ofMinutes(5))
    .build();

// Sai nếu lời gọi này đang trong một transaction chưa commit
// và value mới dựa trên thay đổi chưa được xác nhận:
cache.put("tenant:acme:product:42", uncommittedDto);
~~~

Một thread khác trong cùng JVM có thể đọc `uncommittedDto` ngay lập tức. `maximumSize` hay `expireAfterWrite` không giúp bảo vệ điều này. Cache Caffeine của từng instance còn độc lập:

~~~text
Instance A: put/invalidate product:42.
Instance B: vẫn có bản cũ trong Caffeine riêng.
Instance C: chưa nhận event từ writer.
~~~

**Thao tác cache sau commit ở A không đồng nghĩa toàn bộ các instance đã đồng bộ.** Khi cache local L1 nằm trước Redis L2, phải xác định cơ chế phát invalidation/update tới mỗi L1 và kiểm soát TTL/version để giới hạn stale.

### Có nên dùng cache tạm trong transaction?

Nếu xử lý nghiệp vụ thật sự cần tái sử dụng dữ liệu chưa commit **chỉ bên trong cùng transaction**, có thể giữ state tạm trong object/context riêng, được cô lập với request khác, rồi bỏ khi rollback. Đừng đưa nó vào cache toàn ứng dụng trước commit. Chỉ công bố dữ liệu sau khi transaction thành công và giá trị đã được xác định hợp lệ.

## 15. Race sau commit: loader cũ có thể tái công bố bản cũ

Chuyển `DEL` sang sau commit là bước thiết yếu nhưng **chưa xóa hết mọi race**:

~~~text
T1  Reader A cache MISS, bắt đầu SELECT và lấy snapshot version 8.
T2  Writer B commit database version 9.
T3  B DEL cache product:42.
T4  Reader A hoàn thành chậm và SET cache version 8.
T5  Reader C GET cache -> có thể nhận version 8.
~~~

Ở đây B đã invalidate **đúng sau commit**, nhưng A vẫn có thể **stale repopulation** do kết quả đã nạp trước đó. Các hướng xử lý:

| Cơ chế | Ý tưởng | Giới hạn |
| --- | --- | --- |
| **TTL hữu hạn** | Bản cũ cuối cùng hết hạn. | Không ngăn một request vừa ghi xong đọc bản cũ ngay. |
| **Generation theo key/nhóm** | Loader sử dụng key có generation đọc **trước** khi tải; sau update request mới dùng generation khác. | Cần nguồn generation đủ mới và cleanup key cũ. |
| **Version-aware cache writes** | Không công bố kết quả cũ hơn mốc hợp lệ. | Cần so sánh/ghi nguyên tử, xử lý key vắng mặt. |
| **Đọc nguồn có mốc commit** | Với yêu cầu RYW, bỏ qua replica/cache chưa đạt version. | Tăng tải primary hoặc thời gian chờ replica. |
| **Đồng bộ read–write theo cùng phạm vi** | Điều phối load và update để tránh chồng tác vụ nguy hiểm. | Khóa cục bộ không bao phủ nhiều instance; rủi ro nghẽn. |

Không nhầm `single-flight` với bảo vệ race này. Single-flight chỉ gộp **nhiều request nạp trùng key đang đồng thời**; nó không tự ngăn một loader cũ ghi sau invalidation.

## 16. Transaction có nhiều bước, nhiều bảng và nhiều cache key

Một thao tác chuyển sản phẩm từ danh mục `keyboard` sang `accessory` có thể cập nhật:

- Row `products` của sản phẩm.
- Bảng mapping category.
- Số đếm/summary hoặc bản ghi audit.
- Cache chi tiết `product:42`.
- Cache danh sách theo danh mục **cũ và mới**.
- Cache kết quả search, ranking, báo cáo liên quan.

Nếu code xóa cache `keyboard` sau update đầu tiên nhưng trước commit toàn transaction, request khác có thể tải lại danh sách cũ; nếu transaction rollback, event invalidation đó lại là công việc thừa và có thể khiến cache công bố trạng thái lẫn lộn.

**Cách thiết kế tốt hơn:** thu thập **old/new values** cần thiết trong transaction, lưu thay đổi nguồn, rồi phát **một sự kiện nghiệp vụ sau commit** để xử lý toàn bộ nhóm cache liên quan.

~~~json
{
  "eventId": "evt-42-9",
  "type": "ProductChanged",
  "tenantId": "acme",
  "productId": 42,
  "oldCategory": "keyboard",
  "newCategory": "accessory",
  "version": 9
}
~~~

Với danh sách/sort/filter, chỉ invalidate các key **đang chứa** sản phẩm chưa đủ: sau thay đổi, sản phẩm có thể **mới thỏa** một predicate và đáng lẽ phải xuất hiện. Vì vậy cần quan hệ dependency theo nhóm/predicate hoặc version/generation cho kết quả dẫn xuất.

## 17. Trường hợp đặc biệt: negative cache, null và DELETE

Ba loại tình huống dễ sai khi giao dịch chưa commit:

| Thao tác nguồn | Cache được công bố quá sớm | Lỗi có thể xảy ra |
| --- | --- | --- |
| **INSERT** | Ghi `FOUND` trước commit. | Reader thấy đối tượng chưa thật sự tồn tại; transaction rollback nhưng cache vẫn FOUND. |
| **DELETE** | Ghi `ABSENT`/`DELETED` trước commit. | Reader nhận 404 dù delete cuối cùng rollback. |
| **UPDATE** | Ghi DTO mới trước commit. | Reader thấy trạng thái chưa commit, có thể trái constraint cuối transaction. |

Sau commit mới xử lý cache, nhưng cũng phải có chính sách riêng cho **negative caching**:

- `ABSENT` chỉ có nghĩa nguồn **thành công xác nhận không có dữ liệu**, khác với cache miss.
- Sau khi tạo đối tượng, một sentinel `ABSENT` cũ phải được xóa/thay bằng bản mới.
- Sau khi xóa đối tượng, entry `FOUND` cũ không được tiếp tục phục vụ khi contract yêu cầu độ mới.
- Loader lỗi/timeout không được giả làm `ABSENT` hoặc danh sách rỗng `[]` rồi cache thành công.
- Với DELETE, nếu cần version sau khi row biến mất, cân nhắc **tombstone/event watermark** để phân biệt “đã xóa” với “chưa từng tồn tại”.

Các dữ liệu giao dịch nhạy cảm (số dư, tồn kho, hạn mức, quyền) thường cần kiểm tra và cập nhật **tại nguồn có thẩm quyền** ở bước quyết định; cache được dùng hỗ trợ đọc, không tự thay tính nguyên tử của DB.

## 18. Read-your-writes sau commit: người ghi có nhìn được bản mới?

Một yêu cầu UX phổ biến: người dùng vừa lưu thành công phải **đọc thấy dữ liệu vừa ghi của chính mình** (*read-your-writes*, RYW).

Chỉ xử lý `DEL` sau commit chưa đủ nếu:

- Request đọc kế tiếp đi tới instance còn **Caffeine L1 cũ**.
- Redis miss nhưng loader đọc **replica chưa kịp áp dụng commit**.
- Một reader chậm vừa **ghi lại cache bản trước commit**.
- Cache dẫn xuất (search/report) chưa cập nhật theo event.

Một hợp đồng khả thi:

~~~text
PUT /profile trả committedVersion = 12 sau commit.
GET /profile từ cùng session mang minRequiredVersion = 12.

Nếu cache có version >= 12: có thể sử dụng nếu quyền và điều kiện khác đúng.
Nếu cache version < 12: bỏ qua, đọc primary hoặc replica đạt watermark.
Nếu không thể đạt >= 12 trước deadline: báo lỗi tạm thời, không trả bản cũ
  nếu RYW là cam kết bắt buộc.
~~~

Như vậy, **invalidation sau commit** giúp giảm xác suất stale và giảm chi phí cho những read về sau, còn **version/session barrier** giúp xác minh độ mới trên mỗi request cần cam kết. RYW không yêu cầu luôn thấy chính xác version 12 nếu version 13 mới hơn đã commit hợp lệ.

## 19. Khi cache đồng bộ thất bại sau khi database đã commit

Giả sử transaction giá sản phẩm đã commit version 9 nhưng Redis timeout tại lệnh `DEL`. Trạng thái này khác hoàn toàn với transaction rollback:

~~~text
Database: COMMITTED version 9.
Redis:    DEL timeout; chưa biết chắc key đã bị xóa hay chưa.
API:      Không thể khẳng định database chưa ghi.
~~~

Hệ thống cần xác định rõ **response contract**:

1. Nếu API chỉ cam kết database đã commit, có thể trả thành công ghi nhưng cần ghi nhận rõ cache sync bị trễ và dùng cơ chế phục hồi; đảm bảo đường đọc quan trọng không lệ thuộc entry stale.
2. Nếu API cam kết “sau ACK, mọi read đều thấy bản mới”, không được trả ACK như đã đáp ứng khi hệ thống không bảo đảm điều kiện đó; cần giao thức nhất quán phù hợp hoặc response phản ánh giới hạn thực tế.
3. Nếu callback sau commit ném exception, request có thể nhận lỗi dù database **đã commit**. Client retry mù có thể gây ghi trùng nếu lệnh không idempotent.
4. Cần theo dõi event lỗi, outbox backlog, retry với backoff, cảnh báo và cơ chế reconciliation khi cache/Redis phục hồi.

**Không cố hoàn tác một transaction đã commit bằng cách “ném lỗi và giả sử DB sẽ rollback”.** Nếu nghiệp vụ cần bù trừ một thay đổi, đó là **một thao tác nghiệp vụ mới**, không phải rollback tự động của transaction trước.

## 20. So sánh các phương án đồng bộ cache và commit

| Phương án | Có tránh publish trước commit? | Bền vững khi crash sau commit? | Điểm cần kiểm tra |
| --- | --- | --- | --- |
| Gọi `cache.put` ngay trong `@Transactional` | **Không** theo mặc định. | Không. | Rò dữ liệu chưa commit, rollback. |
| `@CacheEvict(beforeInvocation=true)` | **Không**. | Không. | Evict trước cả logic ghi. |
| `@CacheEvict` sau method | **Không chắc** nếu transaction còn mở. | Không. | Thứ tự proxy/interceptor và transaction ngoài. |
| Service gọi cache **sau khi transaction đã trả về và commit** | Có, nếu ranh giới được cấu trúc đúng. | **Không mặc định**. | Crash giữa commit và gọi cache. |
| `@TransactionalEventListener(AFTER_COMMIT)` | Có theo mốc commit của transaction Spring phù hợp. | **Không mặc định**. | Crash, lỗi cache, callback. |
| Transaction-aware CacheManager wrapper | Trì hoãn các thao tác hỗ trợ sau commit. | **Không mặc định**. | API không trì hoãn, cache wrapper, callback. |
| Transactional outbox + consumer | Có, event được ghi cùng transaction nguồn và xử lý sau commit. | **Có cơ chế lưu/retry event** khi được triển khai đúng. | Event lặp, thứ tự, độ trễ, cache race. |
| CDC từ log commit | Phát hiện thay đổi đã commit. | Phụ thuộc log retention/offset/consumer. | Lag, event mapping, ordering. |

**Không có phương án nào trong bảng tự làm database và Redis có cùng commit nguyên tử** hoặc ngăn mọi stale-read. Mức bảo đảm còn phụ thuộc cách đọc cache, database replica và race với các tác vụ đang nạp.

### Tại sao không mặc định dùng distributed transaction?

Một giao thức commit phối hợp nhiều hệ thống có thể rất tốn chi phí vận hành và không phải mọi cache provider hỗ trợ tham gia như resource manager của transaction. Thông thường, cache là lớp có thể tái tạo từ nguồn; thiết kế **sau commit + outbox/CDC + version barrier khi cần** là hướng dễ vận hành hơn, nhưng phải xác nhận đáp ứng yêu cầu nhất quán thực tế.

## 21. Thực hành: viết test rollback và test concurrency

### Test A: DB rollback không được đưa bản mới vào cache

~~~text
Given: DB product:42 version 8; cache product:42 version 8.
When:
  Tạo transaction đổi thành version 9.
  Ép một exception khiến transaction rollback.
Then:
  DB vẫn version 8.
  Cache không có version 9.
  Reader song song không từng nhận version 9.
~~~

Chỉ kiểm tra **cache cuối cùng đã trở về 8** chưa đủ! Một implementation “ghi 9 trước commit, rollback rồi ghi lại 8” vẫn có thể **đã lộ 9** cho reader trong khoảng giữa. Cần test chèn request đọc **trước lúc rollback**.

### Test B: xóa trước commit gây stale reload

~~~text
Given: DB + cache có version 8.
When:
  Writer mở transaction và update version 9 (chưa commit).
  Xóa cache product:42.
  Reader khác MISS, SELECT version 8 và SET cache version 8.
  Writer COMMIT version 9.
Then:
  Nếu thiếu invalidation sau commit, cache vẫn có thể là version 8.
~~~

Dùng latch/barrier để sắp xếp đúng thứ tự. Test tuần tự “update rồi đọc” không bắt được lỗi này.

### Test C: event AFTER_COMMIT

~~~text
Scenario 1: transaction commit -> listener xóa key.
Scenario 2: transaction rollback -> listener không xóa key.
Scenario 3: commit xong, Redis lỗi -> DB vẫn commit; có log/alert/retry.
Scenario 4: crash sau commit trước listener -> kiểm tra cơ chế outbox/CDC
            nếu contract đòi giao event bền vững.
~~~

### Test D: stale repopulation ngay cả khi invalidate sau commit

~~~text
T1: Reader A bắt đầu load version 8, giữ kết quả chưa SET.
T2: Writer B commit version 9.
T3: B invalidate key sau commit.
T4: Thả Reader A để SET version 8.
T5: Kiểm tra request cần RYW không nhận version 8;
    nếu dùng version-aware write, cache không bị ghi lùi.
~~~

### Test E: nhiều instance + replica

~~~text
Instance A ghi primary và commit version 12.
Instance B vẫn có Caffeine version 11.
Read replica mới áp dụng version 11.
Session của người ghi yêu cầu minVersion = 12.

Kỳ vọng: read bypass cache/replica cũ và lấy nguồn đủ mới
hoặc trả lỗi phù hợp với contract, không trả version 11.
~~~

### Ma trận kiểm thử bổ sung

| Tình huống | Kiểm tra |
| --- | --- |
| INSERT rồi rollback | Không công bố `FOUND` cho entity chưa tồn tại. |
| DELETE rồi rollback | Không công bố `ABSENT`/tombstone giả. |
| Hai writer commit version 9 rồi 10, event đến ngược | Không để update cache version 9 ghi lùi version 10. |
| Một event outbox phát lại | Consumer xử lý an toàn, không làm generation tăng vô lý. |
| Update category cũ → mới | Invalidate đủ **cả nhóm cũ và nhóm mới** sau commit. |
| Cache L1 Caffeine và L2 Redis | Sau commit các tầng đồng bộ theo mức đảm bảo đã chọn. |
| Loader đọc replica trễ sau DEL | Không cache bản cũ trái yêu cầu freshness/RYW. |
| Transaction rollback do constraint/deadlock | Không có update/invalidation đáng lẽ chỉ chạy sau commit. |
| Cache store down | DB outcome rõ, outbox/retry/alert được kích hoạt. |
| Nhiều cache key bị xóa một lúc | Single-flight/capacity limit ngăn spike tải nguồn. |

## 22. Đo lường vận hành

Một hệ thống có thể không bị lỗi rõ ràng trong test chức năng nhưng vẫn trả dữ liệu cũ dưới tải cao. Cần quan sát ít nhất:

| Chỉ số | Ý nghĩa |
| --- | --- |
| `db_commit_total`, `db_rollback_total` | Biết số transaction thật sự thành công/thất bại. |
| `cache_after_commit_update_total` / `evict_total` | Bao nhiêu thao tác cache thực hiện sau commit. |
| `cache_sync_failure_total` | Số lần cache sync thất bại khi DB đã commit. |
| `commit_to_invalidation_lag` | p50/p95/p99 khoảng từ commit đến lúc cache phản ánh invalidate. |
| `outbox_pending`, `outbox_retry_total` | Tồn đọng và retry khi cần phát event bền vững. |
| `stale_cache_read_total` hoặc version mismatch | Số request nhận/thấy entry cũ so với mốc nguồn đã biết. |
| `cache_hit/miss`, `origin_load_total` | Hệ quả của invalidation lên hiệu suất đọc và tải DB/API. |
| `singleflight_join_total`, `inflight_loads` | Cache stampede sau khi nhiều key bị xóa. |
| `redis_latency`, Redis errors, heap/GC | Chi phí hệ thống cache. |
| Read/write API p50/p95/p99 | Gánh nặng đồng bộ lên độ trễ người dùng. |

Không ghi raw user ID, token hay mọi cache key làm metric label vì cardinality cao và nguy cơ lộ thông tin. Tổng hợp theo cache name, nhóm endpoint, loại thao tác và mức nhất quán.

### Một phép đo có ích

Giả sử có 1.000 transaction ghi mỗi phút. Trong một cửa sổ đo:

~~~text
Commits thành công:        1.000
Cache sync sau commit OK:    997
Cache sync lỗi/tạm thời:       3
Outbox pending sau 1 phút:     2
Commit->invalidate p95:      80 ms
Commit->invalidate p99:     450 ms
~~~

Đây là **số liệu minh họa**, không phải mức SLO mặc định. Nếu business contract yêu cầu mọi read ngay sau ACK phải thấy dữ liệu mới, ngay cả 80 ms cửa sổ stale vẫn có thể không chấp nhận; cần version barrier hoặc nguồn đủ mới. Nếu chỉ yêu cầu eventual convergence trong vài giây, kết quả có thể phù hợp khi có retry và giám sát.

## 23. Bài tập tình huống

### Bài 1 — Save không đồng nghĩa commit

Trong `@Transactional`, code gọi `repository.save(product)` rồi `cache.put(key, product)`, sau đó gặp exception làm rollback. Tại sao không thể nói “save đã chạy xong nên cache có dữ liệu đúng”?

**Gợi ý:** `save` có thể chưa flush, và ngay cả flush cũng chưa commit. Cache ngoài transaction đã công bố thay đổi có thể bị rollback. Cần publish sau commit.

### Bài 2 — CacheEvict trước khi commit

Một phương thức bị bao trong transaction ngoài. Method có `@CacheEvict` kết thúc thành công và xóa key; transaction ngoài tiếp tục vài bước rồi mới commit. Reader khác có thể gây lỗi gì?

**Gợi ý:** cache miss dẫn tới đọc DB bản cũ, rồi điền lại bản cũ trước commit. “Sau method” không có nghĩa “sau commit”.

### Bài 3 — Redis và database là hai hệ thống

Developer bọc `SET Redis` trong `MULTI/EXEC` và cho rằng khi database rollback, Redis sẽ tự rollback theo. Nhận định đúng không?

**Gợi ý:** sai. Redis transaction chỉ bao các lệnh Redis; nó không tham gia transaction DB độc lập.

### Bài 4 — Commit thành công nhưng listener lỗi

Database đã commit version 10, listener AFTER_COMMIT timeout khi gọi Redis DEL. Nên coi transaction DB đã rollback hay không? Cần làm gì?

**Gợi ý:** không. DB đã commit. Cần ghi nhận lỗi, retry/outbox, giám sát và đường đọc bảo đảm độ mới theo contract.

### Bài 5 — Xóa sau commit vẫn bị stale

Reader A đọc version 8, Writer B commit version 9 và DEL đúng sau commit, sau đó A SET version 8. Chuyển DEL sang sau commit có đủ không?

**Gợi ý:** chưa đủ. Đây là stale repopulation; cần generation, version-aware write hoặc read barrier.

### Bài 6 — Hai writer và sự kiện đến sai thứ tự

Event version 11 được xử lý trước event version 10. Nếu consumer `SET` value từ event, vì sao hệ thống vẫn có thể sai mặc dù cả hai event đều phát sau commit?

**Gợi ý:** sự kiện cũ đến muộn có thể ghi lùi cache. Cần order/version/fencing; event delivery sau commit không tự bảo đảm thứ tự.

### Bài 7 — Test rollback nhưng bỏ sót lỗi

Một test kiểm tra “transaction rollback thì cuối cùng Redis có giá cũ”. Implementation trước đó đã SET giá mới rồi khi rollback mới trả lại giá cũ. Test này chứng minh không có dirty publication không?

**Gợi ý:** không. Reader có thể nhìn bản mới giữa hai thao tác; cần test concurrent đúng cửa sổ lỗi.

## 24. Checklist trước khi đưa vào production

- [ ] Xác định rõ mốc **commit thành công** và ý nghĩa ACK của write API.
- [ ] Không publish DTO hoặc negative-cache result được tạo từ transaction chưa commit vào cache chung.
- [ ] Không `SET` hoặc `DEL` vô điều kiện trước commit nếu cần bảo đảm cache phản ánh dữ liệu đã commit.
- [ ] Kiểm tra `@CachePut`, `@CacheEvict`, `@Transactional`, thứ tự interceptor và self-invocation thực tế.
- [ ] Có cơ chế thao tác cache **sau commit**: điều phối method, transaction-aware wrapper, AFTER_COMMIT event.
- [ ] Nếu không được phép mất event sau crash, dùng **outbox/CDC** với retry, replay và quan sát backlog.
- [ ] Có event ID, version, tenant và old/new dependency khi cần invalidate tập kết quả.
- [ ] Consumer xử lý event trùng/lệch thứ tự an toàn; tránh stale overwrite.
- [ ] Có cơ chế chống loader cũ tái công bố kết quả sau invalidation.
- [ ] Cache L1/L2, Redis, Caffeine của các instance cùng được xét trong chính sách nhất quán.
- [ ] Read replica/index không được tự động điền bản cũ trái yêu cầu RYW.
- [ ] Negative cache, null/empty, INSERT/DELETE được xử lý bằng trạng thái tường minh.
- [ ] Có TTL/eviction hợp lý nhưng không coi TTL là chứng minh tính đúng đắn.
- [ ] Single-flight, timeout, backpressure bảo vệ nguồn sau đợt invalidation.
- [ ] Test rollback + concurrent reader **trong cửa sổ trước commit**, không chỉ trạng thái cuối.
- [ ] Đo commit-to-invalidation lag, stale responses, cache sync failure, p95/p99 và nguồn dữ liệu.

## Tổng kết

**Công bố dữ liệu vào cache trước khi transaction commit là một lỗi ranh giới nhất quán.** Database có thể rollback, nhưng Redis/Caffeine vẫn giữ entry mới hoặc request khác đã nhìn thấy giá trị chưa commit. **Xóa cache trước commit** cũng có thể làm reader khác miss rồi nạp lại bản cũ. Vì vậy, với mô hình cache-aside thông thường, hãy xử lý update/invalidation **sau commit thành công** bằng ranh giới code rõ ràng, Spring `AFTER_COMMIT`/transaction-aware cache hoặc transactional outbox/CDC khi cần bền vững. Nhưng cần nhớ **sau commit vẫn có race**: event đến trễ, Redis lỗi, loader cũ ghi lại bản cũ, replica chưa theo kịp và cache L1 ở instance khác còn dữ liệu. Muốn bảo đảm độ mới nghiêm ngặt, phải kết hợp version/generation, nguồn đọc đủ mới và contract read-your-writes. Đánh giá thành công bằng **số lần đọc sai/stale, commit-to-invalidation lag, tải nguồn, độ trễ và khả năng phục hồi sau lỗi**, không chỉ cache hit rate.
