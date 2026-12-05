# Phối hợp cache với ranh giới @Transactional

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích **ranh giới transaction database** khác gì với thời điểm một lệnh ghi/xóa cache thực sự có hiệu lực trong Spring.
- Phân biệt semantics của `@Transactional`, `@Cacheable`, `@CachePut`, `@CacheEvict`, `@Caching`, thứ tự AOP advice và lời gọi nội bộ (*self-invocation*).
- Nhận diện lỗi **cache được cập nhật từ dữ liệu chưa commit**, cache bị xóa trước transaction rollback và một reader nạp lại bản cũ trong khoảng commit–invalidation.
- Dùng **TransactionAwareCacheManagerProxy** hoặc đồng bộ sau commit đúng phạm vi, hiểu các trường hợp không thể hoãn thao tác và giới hạn của callback trong process.
- Dùng **`@TransactionalEventListener(phase = AFTER_COMMIT)`** đúng mục đích; biết khi nào cần **transactional outbox/CDC** để không mất ý định invalidation sau crash.
- Thiết kế cache-aside, version/generation guard, TTL và invalidation cho **Caffeine L1, Redis L2, nhiều instance Spring**.
- Xây dựng kiểm thử commit/rollback, cạnh tranh, replica lag, lỗi Redis và quan sát độ trễ invalidation để xác minh tính đúng.

## 1. Một method có @Transactional không kéo Redis vào transaction SQL

Trong module **DATA_CACHING**, mục tiêu cache là giảm độ trễ và tải nguồn dữ liệu trong khi vẫn kiểm soát tính đúng đắn, độ mới và dung lượng. Spring giúp viết code gọn bằng annotation, nhưng **annotation không biến database, Redis và bộ nhớ Caffeine thành một kho giao dịch chung**.

Giả sử một API đổi mô tả sản phẩm:

```java
@Service
public class ProductCommandService {
    private final ProductRepository repository;

    public ProductCommandService(ProductRepository repository) {
        this.repository = repository;
    }

    @Transactional
    @CacheEvict(cacheNames = "productDetail", key = "#tenantId + ':' + #id")
    public void changeDescription(
            String tenantId, long id, String description) {
        Product product = repository.findByTenantAndId(tenantId, id)
            .orElseThrow();
        product.setDescription(description);
    }
}
```

Ý định là “cập nhật database thành công thì xóa cache”. Nhưng cần hỏi **lệnh xóa cache chạy trước hay sau database COMMIT?** Trả lời không thể chỉ dựa vào việc hai annotation xuất hiện trên cùng method: còn phụ thuộc AOP interceptor, thứ tự advice, loại `CacheManager` và cấu hình transaction.

> **Quy tắc:** `@Transactional` chủ yếu quản lý những tài nguyên được transaction manager tương ứng điều phối. Một Redis command hoặc Caffeine update thông thường không tự rollback cùng transaction JDBC/JPA.

Nếu database rollback nhưng cache đã bị xóa, hệ thống có thể bị miss và tải lại không cần thiết. Nguy hiểm hơn, nếu `@CachePut` ghi value vừa đọc/sửa **trước commit** rồi transaction rollback, cache có thể giữ một value **chưa từng commit** ở nguồn chuẩn.

## 2. Vẽ ranh giới trước khi chọn annotation

```text
HTTP request
    |
    v
Spring proxy / cache advice / transaction advice
    |
    v
Database transaction (BEGIN ... COMMIT hoặc ROLLBACK)
    |                     \
    |                      \  Không tự bao gồm
    v                       v
Product database         Redis / Caffeine / cache provider
    |
    v
Commit thành công
    |
    +----> Ý định invalidation phải đến được các bản sao
           sau commit, có chiến lược phục hồi khi lỗi
```

Các trường hợp cần xem xét:

| Sự kiện | Database | Cache nếu thao tác ngay | Kết luận |
| --- | --- | --- | --- |
| Method sửa entity, cache bị put trước commit | Chưa commit | Có thể chứa dữ liệu chưa được công nhận | Nguy cơ *dirty cache* |
| Method ném exception khiến transaction rollback | Quay về trạng thái cũ | Evict/put đã chạy không tự quay lại | Hai hệ thống lệch trạng thái |
| Database commit, Redis tạm lỗi | Đã có bản mới | Bản cũ có thể còn | Cần retry/invalidation bền và giới hạn stale |
| Database commit, Redis evict thành công | Đã có bản mới | Redis miss | Caffeine các instance khác có thể vẫn hit cũ |
| Reader tải bản cũ trước commit, put sau evict | Đã có bản mới | Bản cũ có thể xuất hiện trở lại | Race *stale refill*; cần version/generation guard |

**Không có một cách đặt annotation nào tự giải quyết mọi hàng của bảng.** Bài học này tập trung vào thứ tự ghi và giới hạn đồng bộ giữa các tài nguyên, chứ không coi cache là nơi quyết định transaction.

## 3. Hiểu đúng ba cache annotation phổ biến

| Annotation | Vai trò chính | Điều KHÔNG nên giả định |
| --- | --- | --- |
| `@Cacheable` | Khi có hit phù hợp, thường trả cache và bỏ qua method; khi miss, gọi method rồi có thể cache kết quả | Hit đã kiểm tra database/permission mới nhất; put chắc chắn sau commit |
| `@CachePut` | Method vẫn chạy và kết quả thường được ghi vào cache | Database commit thành công chỉ vì method trả về |
| `@CacheEvict` | Loại entry hoặc vùng theo key/cache name | Evict luôn sau commit database |
| `@Caching` | Gom nhiều thao tác cache annotation | Các cache khác provider/shard cùng transaction |

### 3.1. @Cacheable thích hợp cho đường đọc đã được định nghĩa

```java
@Cacheable(
    cacheNames = "productDetail",
    key = "#tenantId + ':' + #productId",
    unless = "#result == null"
)
public ProductView readDescription(String tenantId, long productId) {
    return repository.loadDescription(tenantId, productId);
}
```

`@Cacheable` không thể tự biết database vừa commit version mới, tenant có quyền khác hoặc key đang chứa response của schema cũ. Cần thiết kế key đủ ngữ cảnh, invalidation sau commit, hạn tuổi dữ liệu và kiểm tra quyền theo hợp đồng.

### 3.2. @CachePut không phải write-through transaction tự động

```java
@Transactional
@CachePut(cacheNames = "productDetail", key = "#result.cacheKey()")
public ProductView rename(String tenantId, long id, String newName) {
    Product updated = repository.updateName(tenantId, id, newName);
    return toView(updated);
}
```

Method được thực thi, nhưng **cache put và database commit không mặc nhiên là một bước nguyên tử**. Nếu transaction rollback sau khi put có hiệu lực, cache có thể chứa kết quả chưa commit. Nếu có một reader khác ghi version cũ sau đó, value mới cũng có thể bị ghi lùi.

### 3.3. @CacheEvict(beforeInvocation=true) không đồng nghĩa AFTER_COMMIT

```java
@CacheEvict(
    cacheNames = "productDetail",
    key = "#tenantId + ':' + #id",
    beforeInvocation = true
)
public void update(String tenantId, long id) {
    // ...
}
```

`beforeInvocation=true` yêu cầu cache advice thực hiện eviction trước khi method được gọi, kể cả method sau đó thất bại. Nếu dùng một transaction-aware decorator và lúc đó đã có transaction active, thao tác `evict` cụ thể có thể được hoãn; vì vậy **không** được suy ra thời điểm Redis thực sự xóa key chỉ từ cờ này. Đây **không** phải cơ chế “evict ngay sau commit” và với cache manager thông thường có thể khiến reader miss rồi nạp lại bản cũ trong lúc transaction chưa commit.

Với `beforeInvocation=false` (mặc định), evict diễn ra sau khi method gọi qua cache advice hoàn tất thành công. Nhưng **“sau khi method return” không phải luôn “sau khi transaction commit”**: phải biết interceptor nào bao interceptor nào hoặc cache manager có hoãn thao tác hay không.

## 4. AOP proxy và thứ tự advice quyết định thời điểm thực tế

Cả `@Transactional` và Spring Cache annotation thường được thực thi qua **proxy AOP** ở chế độ proxy mặc định. Đơn giản hóa có hai cách xếp:

```text
Trường hợp A:
  Cache advice:
    Transaction advice:
      BEGIN
      method body
      COMMIT
    cache evict/put
=> Cache action có thể chạy sau commit.

Trường hợp B:
  Transaction advice:
    BEGIN
    Cache advice:
      method body
      cache evict/put
    COMMIT
=> Cache action có thể chạy trước commit.
```

Thứ tự phụ thuộc cấu hình advice và triển khai; **không suy ra từ vị trí hai annotation** hoặc kết quả của một unit test chỉ có một cấu hình. Các thứ tự mặc định thường có mức ưu tiên thấp, và việc thay đổi `@EnableTransactionManagement(order=...)` / `@EnableCaching(order=...)` có thể làm hành vi khác đi.

### Self-invocation là bẫy khác

```java
@Service
class ProductService {
    public void changeThenRead(long id) {
        // Lời gọi trong cùng object không đi qua Spring proxy
        readCached(id);
    }

    @Cacheable("productDetail")
    public ProductView readCached(long id) {
        return load(id);
    }
}
```

Với AOP proxy mặc định, lời gọi nội bộ `this.readCached` không đi qua cache interceptor; tương tự lời gọi nội bộ tới method `@Transactional` có thể không tạo transaction như dự định. Method private, final, cấu hình proxy/visibility và reactive context cũng có những ràng buộc riêng.

Giải pháp dễ kiểm soát hơn là **đặt đọc và ghi thành các bean/service có trách nhiệm rõ**, gọi qua proxy công khai, hoặc dùng AspectJ khi hệ thống chủ động chọn mô hình đó. Hãy test trên Spring context thật thay vì suy đoán.

## 5. Thứ tự xóa cache sai có thể gây lỗi gì?

Giả sử key `product:t9:42` chứa version 7, database cũng là v7:

```mermaid
sequenceDiagram
    participant W as Writer W
    participant DB as Database
    participant C as Redis cache
    participant R as Reader R
    W->>DB: BEGIN; UPDATE product thành v8 (chưa COMMIT)
    W->>C: DEL product key quá sớm
    R->>C: GET key
    C-->>R: MISS
    R->>DB: SELECT product
    DB-->>R: v7 vì v8 chưa commit
    R->>C: SET cache = v7
    W->>DB: COMMIT v8
    Note over C: Cache vẫn có v7 nếu không có evict mới
```

Nếu cache evict trước commit, reader có thể nạp lại dữ liệu cũ. Nếu writer rollback, cache miss gây tải nguồn không cần thiết. Vì vậy **commit nguồn trước, rồi invalidate** thường là thứ tự khởi đầu hợp lý.

Tuy nhiên thứ tự commit → evict **vẫn có một cửa sổ**:

```text
T1 Database v7, Redis cache v7
T2 Writer COMMIT v8
T3 Trước khi evict, reader có thể hit cache v7
T4 Redis evict v7
T5 Những request sau miss và nạp nguồn
```

Với hợp đồng eventual consistency/staleness hữu hạn, cửa sổ T2–T4 có thể chấp nhận khi được đo và giới hạn. Với giá chốt đơn, tồn kho giữ chỗ hoặc quyết định quyền truy cập yêu cầu hiện hành, **không dựa vào cache như nguồn chuẩn** trong khoảng đó.

## 6. Rollback và nguy cơ làm bẩn cache

Xét luồng:

```text
T1 BEGIN
T2 UPDATE database: product v7 -> v8 chưa commit
T3 @CachePut ghi v8 vào Redis
T4 Một kiểm tra nghiệp vụ ném exception
T5 ROLLBACK database về v7
T6 Redis vẫn có v8 (nếu put đã được gửi)
```

Ngược lại, `@CacheEvict` chạy sớm rồi transaction rollback có thể xóa entry v7 vốn vẫn hợp lệ, làm tăng cache miss/QPS nguồn. Điều này thường ít nguy hiểm hơn cache chứa dữ liệu chưa commit, nhưng vẫn có chi phí và race.

### Isolation không làm Redis trở thành một phần của transaction

- `@Transactional(isolation=...)` ảnh hưởng cách **transaction nguồn** đọc/ghi theo database và transaction manager.
- Ví dụ với PostgreSQL `READ COMMITTED`, một câu lệnh SELECT bắt đầu trước lúc writer COMMIT có thể nhận snapshot cũ; một loader hoàn tất sau commit vẫn có thể put bản cũ vào cache nếu thiếu guard. Mức `REPEATABLE READ` giữ snapshot trong transaction đọc lâu hơn theo semantics của database, không tự làm Redis mới hơn.
- Redis thông thường không tuân theo isolation level của SQL transaction đang chạy.
- Caffeine L1 của mỗi JVM cũng không biết connection SQL nào đang BEGIN/COMMIT.
- `@Transactional(readOnly=true)` là chỉ dẫn/điều kiện tối ưu theo provider, không phải bằng chứng cache hit luôn chứa snapshot mới nhất.

**Không sửa các vấn đề trên chỉ bằng nâng SQL isolation lên SERIALIZABLE**, vì cache vẫn là tài nguyên riêng ngoài transaction SQL.

## 7. Cách thứ nhất: cache manager có ý thức transaction

Spring cung cấp **`TransactionAwareCacheManagerProxy`**, bọc một `CacheManager` để các thao tác cache có hỗ trợ transaction được đồng bộ với transaction Spring đang hoạt động.

Ví dụ ý tưởng cấu hình:

```java
@Bean(name = "cacheManager")
@Primary
CacheManager transactionAwareCacheManager(
        @Qualifier("rawProductCacheManager") CacheManager delegate) {
    return new TransactionAwareCacheManagerProxy(delegate);
}
```

Đây là **minh họa thành phần**, không phải cấu hình bean đầy đủ: ứng dụng phải khai báo trước bean `rawProductCacheManager` là cache manager gốc (chẳng hạn Redis/Caffeine) và dùng đúng imports của Spring. Tên bean/`@Primary` cần khớp cách `CacheResolver` chọn manager; khi có nhiều cache manager phải xác định chính xác cache nào được bọc. `@Qualifier` giúp wrapper không vô tình phụ thuộc chính nó.

Thông thường, wrapper có thể **hoãn các `put`, `evict`, `clear`** hỗ trợ đến lúc transaction Spring hiện tại **commit thành công**. Nếu không có transaction active, thao tác được thực hiện ngay.

### Trước và sau wrapper

| Tình huống | Cache không có transaction awareness | Cache có wrapper phù hợp |
| --- | --- | --- |
| `put` được gọi bên trong transaction rồi rollback | Put có thể đã hiện hữu | Put đã đăng ký có thể không được áp dụng |
| `evict` bên trong transaction rồi rollback | Evict có thể đã xảy ra | Evict đã đăng ký có thể bị bỏ |
| Transaction commit thành công | Cache action có thể đã chạy trước commit | Cache action được thực thi sau commit |
| Redis lỗi khi chạy cache action sau commit | Tùy đường gọi | DB vẫn đã commit; không tự rollback nguồn |
| Process chết ngay sau commit | Cache action chưa chắc được thực hiện | Callback trong RAM vẫn có thể mất |

### Các giới hạn không được bỏ qua

1. Các thao tác có kết quả tức thì như `putIfAbsent`, `evictIfPresent` hoặc `invalidate` **không thể hoãn với cùng semantics** như `put/evict/clear` trong transaction-aware decorator; cần kiểm tra API/provider cụ thể.
2. Wrapper cần một **Spring-managed transaction được nhận diện ở đúng thread/context**. Không giả định `@Async`, task nền hoặc transaction reactive tự kế thừa imperative thread-local transaction.
3. Đăng ký thao tác sau commit không tương đương commit nguyên tử với database. Nếu Redis lỗi sau commit, DB không rollback.
4. Callback trong process có thể mất khi process crash. Nếu yêu cầu không mất invalidation, cần cơ chế bền như outbox.
5. Một cache hit không nhất thiết cần method chạy/transaction mở, tùy advice ordering; cache vẫn cần TTL, quyền và version guard.
6. Caffeine L1 của JVM khác không được tự động evict chỉ vì một wrapper tại instance A đã evict cache ở A/Redis.

**Chọn wrapper** khi nhu cầu là hoãn một số thao tác cache tới sau commit trong cùng application, và độ tin cậy của callback/khả năng tự sửa bằng TTL phù hợp với nghiệp vụ. Không quảng bá nó như distributed transaction coordinator.

## 8. Cách thứ hai: @TransactionalEventListener(AFTER_COMMIT)

Nếu muốn viết rõ thời điểm phát động cache invalidation:

```java
public record ProductChanged(
    String tenantId,
    long productId,
    long sourceVersion
) {}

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
    public void changeDescription(
            String tenantId, long id, String description) {
        Product product = repository.getForUpdate(tenantId, id);
        long nextVersion = repository.updateAndReturnVersion(
            product, description);
        events.publishEvent(new ProductChanged(
            tenantId, id, nextVersion));
    }
}
```

Listener:

```java
@Component
public class ProductCacheInvalidator {
    private final ProductCacheOperations cache;

    public ProductCacheInvalidator(ProductCacheOperations cache) {
        this.cache = cache;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void afterProductCommitted(ProductChanged event) {
        cache.invalidate(
            event.tenantId(), event.productId(), event.sourceVersion());
    }
}
```

Ở đây `ProductRepository`, `ProductCacheOperations` và việc tạo sourceVersion là abstraction giả định. Method cập nhật version phải **phù hợp transaction, database isolation và nguồn version đáng tin**. Ví dụ không trình bày bean imports/DDL nên không phải chương trình chạy độc lập.

### Hiểu đúng AFTER_COMMIT

- Event được publish **trong transaction**; listener gắn `AFTER_COMMIT` chạy khi transaction đó commit thành công.
- Nếu transaction rollback, listener `AFTER_COMMIT` không thực hiện công việc tương ứng.
- Mặc định khi **không có transaction** phù hợp, listener transaction-bound không được gọi trừ khi cấu hình `fallbackExecution`; cần test đường không transaction.
- Listener không biến Redis thành một phần của SQL commit. Nếu callback ném lỗi **sau commit**, không thể dùng việc ném exception để “undo” database.
- Callback và event trong RAM có thể mất nếu process chết giữa commit và invocation/Redis call.
- Với listener dùng `@Async`, cần xét executor, context propagation, retry và lifecycle; việc chạy async không tạo độ bền.

### Một lưu ý về thao tác database sau commit

Ở một số ngữ cảnh, resources của transaction có thể còn gắn với thread trong callback `AFTER_COMMIT`. Nếu listener cần **ghi dữ liệu database mới và commit riêng**, hãy thiết kế transaction mới phù hợp (thường `REQUIRES_NEW` qua proxy riêng) thay vì mặc nhiên nghĩ thao tác đó được commit trong transaction cũ đã kết thúc.

**AFTER_COMMIT phù hợp để định thời invalidation**, nhưng một callback trong process không đủ khi yêu cầu bắt buộc phục hồi mọi event sau crash.

## 9. Cách thứ ba: transactional outbox cho invalidation có khả năng phục hồi

Đối với dịch vụ có nhiều instance, Redis và Caffeine L1, phương án mạnh hơn là lưu **ý định phát sự kiện thay đổi** vào bảng outbox **cùng transaction database nguồn**.

```mermaid
sequenceDiagram
    participant API as Write API
    participant DB as Database: product + outbox
    participant P as Outbox publisher
    participant Q as Broker/stream
    participant R as Redis cache consumer
    participant L as Các Caffeine L1
    API->>DB: BEGIN
    API->>DB: UPDATE product version 18
    API->>DB: INSERT outbox ProductChanged v18
    DB-->>API: COMMIT cả product và outbox
    P->>DB: Poll bản ghi outbox đã commit
    P->>Q: Publish event (retry được)
    Q->>R: Consumer nhận ProductChanged v18
    R->>R: Advance version floor + evict/cache guard
    R->>L: Fan-out invalidation hoặc generation
    Note over L: Offline/lag cần TTL và đối soát
```

Nếu application chết **sau database commit nhưng trước khi gửi Redis command**, outbox vẫn có bản ghi và publisher khác có thể tiếp tục. Cần phân biệt:

1. **Atomicity được bảo vệ:** thay đổi product và ghi outbox trong **cùng transaction nguồn**.
2. **Không được bảo vệ đồng thời:** update Redis, invalidate tất cả L1, nhận ACK từ client hoặc làm mới mọi cache.
3. **Delivery thực tế:** event có thể bị lặp, chậm, sai thứ tự; consumer phải idempotent, có retry/backoff và đối soát.
4. **Giới hạn:** nếu database/outbox, broker hoặc consumer quá tải, cache vẫn có thể stale trong một cửa sổ; endpoint yêu cầu nhất quán chặt phải đọc nguồn phù hợp.

### Dùng outbox khi nào?

| Nhu cầu | AFTER_COMMIT callback | Transactional outbox |
| --- | --- | --- |
| Evict best-effort, TTL tự chữa lỗi trong ngưỡng cho phép | Thường đủ đơn giản | Có thể chưa cần |
| Không muốn mất **ý định invalidation** sau process crash | Không đủ | Phù hợp |
| Nhiều consumer, nhiều region/instance, cần replay | Tự xây thêm hạ tầng | Phù hợp khi có broker/consumer |
| Muốn database và Redis commit nguyên tử một thời điểm | Không đạt | **Cũng không đạt** |
| Muốn theo dõi backlog/retry theo event ID | Cần phát triển riêng | Có thể triển khai rõ ràng |

Outbox làm tăng chi phí lưu trữ, publisher, consumer, metrics và xử lý lỗi; dùng theo nhu cầu bảo đảm thực tế, không áp dụng một cách máy móc cho mọi namespace cache.

## 10. Ví dụ Spring JDBC: ghi dữ liệu và outbox cùng transaction

Ví dụ với PostgreSQL, một bảng `product` có cột `source_version` tăng sau mỗi lần sửa, và bảng `outbox_event` chứa event ID, tenant, product ID, version và thời điểm tạo. Cả hai ghi vào **cùng datasource/transaction manager**.

```sql
-- Bảng minh họa: khóa chính/foreign key/index cần bổ sung phù hợp.
CREATE TABLE product (
    tenant_id        text NOT NULL,
    product_id       bigint NOT NULL,
    description      text NOT NULL,
    source_version   bigint NOT NULL DEFAULT 1,
    PRIMARY KEY (tenant_id, product_id)
);

CREATE TABLE outbox_event (
    event_id         uuid PRIMARY KEY,
    tenant_id        text NOT NULL,
    product_id       bigint NOT NULL,
    source_version   bigint NOT NULL,
    event_type       text NOT NULL,
    created_at       timestamptz NOT NULL DEFAULT now(),
    published_at     timestamptz NULL
);
```

Đường ghi:

```java
@Service
public class ProductCommandService {
    private final NamedParameterJdbcTemplate jdbc;

    public ProductCommandService(NamedParameterJdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void changeDescription(
            String tenantId, long productId, String description) {
        MapSqlParameterSource p = new MapSqlParameterSource()
            .addValue("tenantId", tenantId)
            .addValue("productId", productId)
            .addValue("description", description);

        Long version = jdbc.queryForObject(
            """
            UPDATE product
            SET description = :description,
                source_version = source_version + 1
            WHERE tenant_id = :tenantId
              AND product_id = :productId
            RETURNING source_version
            """,
            p,
            Long.class);

        if (version == null) {
            throw new IllegalStateException("Missing committed version");
        }

        jdbc.update(
            """
            INSERT INTO outbox_event (
                event_id, tenant_id, product_id,
                source_version, event_type
            )
            VALUES (
                :eventId, :tenantId, :productId,
                :version, 'PRODUCT_CHANGED'
            )
            """,
            new MapSqlParameterSource()
                .addValue("eventId", UUID.randomUUID())
                .addValue("tenantId", tenantId)
                .addValue("productId", productId)
                .addValue("version", version));
    }
}
```

**Những giả định cần biết:** ví dụ dùng PostgreSQL vì có `UPDATE ... RETURNING`, Spring JDBC và transaction manager phù hợp. Nếu row không tồn tại, `queryForObject` thường ném exception do không có row; phải chuyển thành lỗi domain phù hợp. Ví dụ không khai báo đủ imports và lớp cấu hình, nhằm minh họa atomic DB update + outbox insert. Hai lệnh SQL cùng transaction mới bảo vệ **cả product lẫn outbox**: nếu insert outbox thất bại, transaction rollback update product.

### Publisher và consumer

- Publisher **claim batch hữu hạn** outbox chưa publish, tránh nhiều worker xử lý cùng event mà không kiểm soát.
- Gửi tới broker, ghi nhận đã gửi theo semantics được chọn; có thể crash giữa publish và đánh dấu `published_at` nên **event có thể được phát lại**.
- Consumer sử dụng `eventId` để dedup nếu cần, và quan trọng hơn dùng `sourceVersion`/generation để xử lý event cũ đến sau event mới.
- Redis và Caffeine phải invalidate theo đúng tenant/key/schema; event không được làm lộ dữ liệu tenant khác.
- Khi consumer lỗi Redis, retry có backoff và visibility; không mất event chỉ vì một lần timeout.
- Sau thời gian ngắt kết nối, consumer/instance cần đối soát version hoặc TTL như lưới an toàn.

**Không quảng cáo outbox là “exactly once end-to-end”.** Nó thường mang đến cách xử lý **at-least-once với idempotency** và khả năng phục hồi; tính đúng cuối cùng phụ thuộc consumer/sink và thiết kế version.

## 11. Ghi cache trước hay sau commit: chọn một đường nhất quán

So sánh chiến lược:

| Chiến lược | Tình huống phù hợp | Rủi ro còn lại |
| --- | --- | --- |
| **Write DB rồi evict cache hậu commit** (cache-aside) | Dữ liệu đọc thường xuyên nhưng cập nhật nguồn được sở hữu rõ | Commit→evict lag, event mất, stale refill và L1 khác instance |
| **Write DB rồi put snapshot mới hậu commit** | Có nguồn version đáng tin và đảm bảo ghi không lùi | Race giữa các writer/reader, cache put lỗi, replica lag |
| **Transaction-aware put/evict trong một Spring transaction** | Hoãn thao tác cache trong cùng process sau commit | Process crash, nhiều instance, sink failure |
| **Outbox invalidation theo version** | Cần retry/replay đáng tin qua crash | Eventual consistency, consumer backlog và chi phí vận hành |
| **Update cache trước khi DB commit** | Hiếm khi hợp lý cho bản sao dùng để quyết định | Dirty cache/rollback race; tránh mặc định |
| **Nguồn transaction xác nhận rồi trả response, cache best-effort** | Write path cần ưu tiên correctness nguồn | Read-after-write từ cache khác có thể stale; cần version floor nếu hứa monotonic reads |

Trong nhiều ứng dụng Spring Boot, lựa chọn dễ kiểm soát ban đầu là **database commit rồi evict cache**, kết hợp TTL, single-flight và invalidation. Nhưng khi yêu cầu version không quay lùi, phải thêm guard hoặc có đường đọc nguồn phù hợp.

## 12. Stale refill: commit rồi evict vẫn chưa đủ

Một race kinh điển:

```mermaid
sequenceDiagram
    participant R as Reader R
    participant DB as Database
    participant W as Writer W
    participant C as Redis cache
    R->>C: GET key
    C-->>R: MISS
    R->>DB: SELECT product
    DB-->>R: sourceVersion 7
    Note over R: Pause trước PUT
    W->>DB: COMMIT version 8
    W->>C: DEL key sau commit
    R->>C: SET key = version 7
    Note over C: Bản 7 sống lại sau invalidation
```

**Đây là lỗi có thể xảy ra ngay cả khi invalidation của writer thật sự chạy sau commit.** Khi R đọc version 7 trước commit, nó vẫn có kết quả 7 hợp lệ theo thời điểm đọc. Nhưng nếu R put sau khi event version 8 đã được áp dụng, cache có thể bị ghi lùi.

### Các cách giảm thiểu

1. **Version floor/tombstone:** khi nguồn commit v8, công bố `minAcceptableVersion=8`. Một loader R có v7 sẽ bị từ chối khi put.
2. **Generation:** event chuyển namespace generation g3 → g4; loader tạo từ g3 không put vào key đang phục vụ g4.
3. **CAS tại Redis/cache sink:** check version/generation rồi ghi trong một thao tác nguyên tử, không tách `GET` rồi `SET` ở client.
4. **Read-your-writes/monotonic reads:** mang `minimumVersion` cho caller/session và bypass bản cache thấp hơn mốc.
5. **Đọc nguồn đủ mới:** khi replica bị lag, nếu cần v8 phải chờ replica bắt kịp hoặc chọn primary/nguồn có guarantee tương ứng.
6. **Không dùng cache cho quyết định mạnh:** bước thanh toán/giữ hàng/phân quyền phải dựa trên source có thẩm quyền.

Chỉ so sánh candidate với **entry hiện đang tồn tại** là chưa đủ: sau `DEL`, key trống, không còn v8 để so. Version floor/generation cần được quản lý như metadata **độc lập với payload bị evict**, có vòng đời và độ bền phù hợp.

## 13. Ví dụ Redis Lua: version guard ở nơi ghi

Giả sử mỗi resource có:

```text
product:{t9:42}:min-version -> "8"
product:{t9:42}:payload     -> serialized ProductView
```

Hai key dùng cùng hash tag `{t9:42}` để Lua script nhiều key hoạt động trong Redis Cluster ở **cùng một slot**.

```lua
-- KEYS[1] = version floor
-- KEYS[2] = payload
-- ARGV[1] = version của candidate
-- ARGV[2] = serialized payload
-- ARGV[3] = TTL payload (milliseconds)

local incoming = tonumber(ARGV[1])
local ttlMs = tonumber(ARGV[3])
if not incoming or not ttlMs or ttlMs <= 0 then
    return redis.error_reply("INVALID_ARGUMENT")
end

local currentFloor = redis.call("GET", KEYS[1])
if not currentFloor then
    return -2 -- không có mốc tin cậy: không tự coi là version 0
end
local minimum = tonumber(currentFloor)
if not minimum then
    return redis.error_reply("INVALID_VERSION_FLOOR")
end
if incoming < minimum then
    return 0 -- reject stale candidate
end

redis.call("SET", KEYS[2], ARGV[2], "PX", ttlMs)
redis.call("SET", KEYS[1], ARGV[1])
return 1
```

Ví dụ này chỉ bảo vệ check-and-set **trên Redis shard/slot phù hợp**; nó **không** tạo transaction với database hoặc Caffeine ở JVM khác. Việc khởi tạo `min-version` từ nguồn có thẩm quyền, xử lý giá trị cùng version nhưng payload khác, giữ marker khi Redis eviction/failover và kiểm tra quyền đều cần thiết kế riêng.

Một consumer invalidation hậu commit có thể tiến floor lên v8 và xóa payload v7 bằng thao tác nguyên tử cùng slot. Nếu việc chỉ `DEL payload` làm mất thông tin rằng v8 đã commit, loader v7 có thể nạp lại; không được đánh đồng evict với bảo đảm monotonic version.

### Redis failover cũng ảnh hưởng guard

Redis replication thường bất đồng bộ; nếu primary đã nhận floor v8 rồi failover sang replica chưa nhận, floor có thể bị lùi. Nếu correctness phụ thuộc marker này, cần khả năng phục hồi/đối soát với nguồn đáng tin, lựa chọn failure model hoặc fail closed. Một Lua script trên Redis không thay thế transaction nguồn.

## 14. Caffeine L1 + Redis L2: invalidation phải đi hết các tầng

Một hệ thống đa instance:

```text
Product API A: Caffeine L1 A
Product API B: Caffeine L1 B
Product API C: Caffeine L1 C
             \       |       /
              Redis L2 (shared)
                    |
              Product database
```

Sau khi A commit v8:

- A có thể evict Redis L2.
- A có thể evict **Caffeine L1 của A**.
- **B/C vẫn giữ L1 version 7** nếu không có invalidation fan-out/version check.
- Nếu B mất kết nối pub/sub, B có thể bỏ lỡ event.
- Nếu B đang load version 7 trước commit, B có thể refill L1 sau khi event đã đến nếu thiếu generation guard.

### Ma trận rủi ro nhiều tầng

| Điểm lỗi | Vì sao xảy ra? | Biện pháp |
| --- | --- | --- |
| Redis đã evict, Caffeine B còn v7 | Cache local không đồng bộ tự động | Pub/sub/stream, TTL L1 ngắn, version/generation reconciliation |
| Redis có v8, Caffeine C vẫn trả v7 | L1 hit không tra L2 | Định nghĩa staleness hợp đồng, bypass L1 khi cần version mới |
| B offline khi có event | Mất thông báo best-effort | Replay/durable event hoặc kiểm tra lại generation khi reconnect |
| Loader từ replica v7 đặt lại L2 | Replica chưa bắt kịp commit v8 | Version floor, primary read, retry có giới hạn |
| Invalidation global quá nhiều | Xóa một vùng cache làm bão miss | Evict theo key/partition, batch, TTL jitter, rate limit |
| L1/L2 TTL tính lại khác nhau | Nạp từ L2 vào L1 đặt tuổi nguồn về 0 | Mang `sourceLoadedAt`/`hardExpiresAt` qua tất cả tầng |

Một `TransactionAwareCacheManagerProxy` ở service A **không đồng bộ transaction với Caffeine của B/C**, kể cả khi Redis được evict chính xác sau commit.

## 15. Transaction propagation làm thay đổi thời điểm commit

Một lỗi không hiếm là method outer và inner có transaction propagation khác nhau.

```java
@Transactional
public void outerWorkflow() {
    updateSomething();
    innerService.commitIndependentChange();
    // Outer sau đó có thể rollback
}

@Transactional(propagation = Propagation.REQUIRES_NEW)
public void commitIndependentChange() {
    // Commit riêng, nếu được gọi qua proxy Spring phù hợp.
}
```

Với `REQUIRES_NEW` thực sự, inner transaction có thể **commit ngay cả khi outer rollback**. Một event `AFTER_COMMIT` phát trong inner có thể chạy sớm hơn kết quả cuối của outer workflow. Điều này không sai về Spring semantics nhưng có thể sai nếu nghiệp vụ nghĩ tất cả bước cùng commit.

Các tình huống khác:

- `REQUIRED` thường tham gia transaction đang có nếu cùng transaction manager phù hợp.
- `NESTED` có savepoint theo hỗ trợ transaction manager/resource; không được suy rằng cache action có savepoint rollback tương đương.
- `@Async` tạo luồng thực thi khác; imperative transaction context thường không tự lan theo.
- Một method được gọi trực tiếp trong cùng bean có thể **bypass proxy**, khiến propagation/annotation không áp dụng như dự định.
- Dùng hai database/transaction manager khác nhau không tự tạo distributed transaction, dù cả hai method có `@Transactional`.

**Luôn xác định “commit của transaction nào”** trước khi nói “evict sau commit”.

## 16. @Cacheable(sync=true) không giải quyết giao dịch ghi

Spring Cache có tùy chọn:

```java
@Cacheable(
    cacheNames = "productDetail",
    key = "#tenantId + ':' + #productId",
    sync = true
)
public ProductView read(String tenantId, long productId) {
    return catalogRepository.load(tenantId, productId);
}
```

`sync=true` yêu cầu provider cố đồng bộ tính toán cùng key theo khả năng của provider/cache implementation. Nó có thể giúp chống một phần **concurrent cache miss** trong phạm vi provider, nhưng:

- Không tạo một transaction Redis–database.
- Không bảo đảm single-flight toàn cụm giữa các JVM/Redis shard.
- Không ngăn writer vừa commit trong lúc loader cũ chuẩn bị put.
- Không tự xử lý Redis failover hoặc replica trả phiên bản cũ.
- Không thay thế authorization, sourceVersion và policy stale/hard TTL.

Nếu nhiều method/cache khác nhau truy cập cùng resource, cần kiểm tra thực tế provider và route. Với workload nóng, kết hợp single-flight, backpressure, bounded executor và version guard ở nơi ghi thay vì tin chỉ một annotation.

## 17. Nhiều cache trong @Caching vẫn không có atomic multi-cache

```java
@Caching(evict = {
    @CacheEvict(cacheNames = "productDetail", key = "#tenantId + ':' + #id"),
    @CacheEvict(cacheNames = "productSummary", key = "#tenantId + ':' + #id")
})
public void updateProduct(String tenantId, long id) {
    // ...
}
```

`@Caching` giúp khai báo nhiều eviction, nhưng **không bảo đảm** hai cache manager/Redis shard hoặc hai cache name được xóa theo một transaction nguyên tử. Một eviction có thể thành công, eviction kế tiếp lỗi. Khi dùng `allEntries=true`, xóa cả cache có thể làm bão miss; nếu người dùng chỉ sửa một sản phẩm, ưu tiên invalidation theo key đầy đủ và các projection thật sự bị ảnh hưởng.

Nếu nhiều Redis key cần cập nhật cùng Lua script trong Redis Cluster, các key phải đáp ứng quy tắc **cùng hash slot**. Ngay cả script một slot cũng không cập nhật Caffeine JVM khác hay database SQL cùng một transaction.

Với projection phụ thuộc nhiều aggregate, hãy xác định **dependency và version schema** để consumer outbox biết cần invalidate những key nào, không dựa trên một danh sách cache name được hardcode không bao giờ được bảo trì.

## 18. Ghi dữ liệu và trả kết quả sau commit

Đối với write API, có thể cần bảo đảm **read-your-writes**: sau khi nhận phản hồi cập nhật thành công, người dùng đọc lại phải thấy ít nhất version vừa commit. Với cache eventually consistent, có thể xảy ra:

```text
T1 API cập nhật DB COMMIT sourceVersion=18
T2 API trả 200 OK kèm version=18
T3 User GET qua instance B, Caffeine L1 B còn v17
T4 User thấy dữ liệu cũ, trái kỳ vọng "vừa sửa xong"
```

Một thiết kế có thể mang `minVersion=18` theo response/session và trên read path:

```text
read(key, minimumVersion=18):
    validate permission for current caller
    l1 = caffeine.get(key)
    if usable(l1) && l1.sourceVersion >= minimumVersion:
        return l1.value

    l2 = redis.get(key)
    if usable(l2) && l2.sourceVersion >= minimumVersion:
        maybeFillL1(l2)
        return l2.value

    return readAuthoritativeSourceAtLeast(key, minimumVersion)
```

Đây là **pseudocode**, cần định nghĩa `usable` theo hard deadline, business validity và quyền. Nếu nguồn replica chưa bắt kịp, phải chuyển primary, chờ có deadline hoặc trả lỗi theo hợp đồng; không âm thầm hạ minVersion.

Đối với write path giao dịch tài chính hoặc giữ chỗ tồn kho, database/service nguồn phải kiểm tra bất biến trong transaction; response cache không phải bằng chứng giao dịch đã commit.

## 19. Khi cache provider lỗi sau commit

Một transaction thành công ở database nhưng lệnh Redis evict sau commit có thể timeout. Các trạng thái có thể xảy ra:

| Phản hồi Redis | Thực tế có thể là | Cách xử lý |
| --- | --- | --- |
| Thành công | Evict/put áp dụng ở Redis primary | Tiếp tục theo dõi L1 và replica |
| Timeout | Lệnh có thể chưa chạy hoặc đã chạy nhưng ACK mất | Retry idempotent có budget, giữ event/outbox cho đối soát |
| Redis unavailable | Cache đang còn bản cũ hoặc miss, tùy state | Không rollback một DB commit đã hoàn tất; bảo vệ read path |
| Redis failover | State vừa ACK có thể bị mất theo cấu hình | Reconciliation/version, TTL, failure model |
| Consumer xử lý event trùng | Event phát lại do crash/retry | Idempotent invalidation, version guard, dedup khi cần |

**Không coi callback `AFTER_COMMIT` ném exception là rollback được database.** Sau khi commit thành công, API có thể gặp lỗi ngoài giao dịch; cần chính sách response và retry không khiến caller gửi lại một update không idempotent.

Trong các hệ thống bắt buộc không mất ý định invalidation, event trong outbox là vật chứng bền để retry. Đối với dữ liệu có hạn stale nhỏ, TTL/invalidation lag phải được giám sát; nếu không thể chứng minh version hiện hành thì đường đọc quan trọng **fail closed hoặc đọc nguồn chuẩn**.

## 20. Kiểm thử theo transaction thật, không chỉ mock annotation

Một bộ test chỉ mock repository rồi xác nhận method `@CacheEvict` được gọi sẽ không chứng minh thứ tự commit. Cần integration test với **Spring proxy thật, transaction manager, cache provider test và clock có thể kiểm soát**.

| Test | Diễn biến | Kết quả cần xác nhận |
| --- | --- | --- |
| **Commit thành công** | DB cập nhật v8, transaction commit | Cache action chỉ có hiệu lực đúng thời điểm theo thiết kế |
| **Rollback sau khi sửa** | UPDATE rồi ném exception trước commit | DB v7; không put v8 chưa commit |
| **Evict beforeInvocation** | Evict trước update, update rollback | Xác nhận nguy cơ miss/tải lại v7; không dùng làm post-commit guarantee |
| **AOP advice order** | Đổi `@EnableCaching`/`@EnableTransactionManagement` order | Biết chính xác cache action diễn ra tương đối với COMMIT |
| **Self-invocation** | Method bean gọi trực tiếp method annotate khác | Phát hiện proxy bị bypass; không báo test pass giả |
| **Transaction-aware wrapper** | Put/evict trong commit và rollback | Đúng thao tác có thể hoãn; thao tác tức thì không bị hiểu nhầm |
| **Transactional listener** | Publish event trong tx commit vs rollback | Listener `AFTER_COMMIT` chỉ chạy sau commit |
| **Không có transaction** | Publish event ngoài tx | Kiểm tra `fallbackExecution` và hành vi đã chọn |
| **Crash sau commit** | Ghi DB/outbox, dừng process trước Redis | Outbox còn event, publisher khôi phục được |
| **Duplicate/out-of-order** | v9 đến trước v8 | Consumer không làm lùi version |
| **Read-fill race** | Reader load v7, writer COMMIT v8 + evict, reader put v7 | Guard ngăn ghi lùi |
| **Redis timeout unknown result** | Evict chạy nhưng response mất | Retry không gây side effect sai |
| **Caffeine nhiều instance** | A invalidation, B giữ L1 v7 | B không vi phạm stale/requiredVersion contract |
| **Replica lag** | DB primary v8, replica v7 | Endpoint cần v8 không nhận v7 |
| **@Async listener** | Delay executor, shutdown/failover | Không giả có transaction context/delivery bền |
| **Permission revoke** | Cache còn data nhưng quyền vừa đổi | Không dùng hit cũ để bỏ qua kiểm tra quyền |
| **Cache stampede** | 2.000 request cùng miss sau event | Single-flight/source bulkhead, queue bounded, p99 ổn định |

### Bẫy của @Transactional trên integration test

Trong Spring test, một test method được annotate `@Transactional` thường được framework **rollback cuối test**. Nếu muốn kiểm thử listener `AFTER_COMMIT`, một test luôn rollback sẽ không kích hoạt logic bạn muốn quan sát.

Có thể dùng:

- Test không bao toàn bộ test method trong transaction, để service tự commit thực.
- `TestTransaction` với `flagForCommit()` / `end()` khi muốn điều khiển transaction trong test phù hợp.
- Kiểm tra state cache sau **thời điểm COMMIT thật**, không chỉ ngay sau gọi method trong transaction chưa kết thúc.

Hãy chạy test cạnh tranh với latch/fake clock thay vì `Thread.sleep` ngẫu nhiên để tái hiện chính xác điểm reader bị pause trước put và writer commit/invalidate.

## 21. Metric cần thiết để chứng minh cache nhất quán với transaction

| Metric / dấu vết | Câu hỏi |
| --- | --- |
| `db_transaction_commit_total` / `rollback_total` | Nguồn có thực sự commit hay rollback? |
| `cache_update_after_commit_total` | Có bao nhiêu callback hậu commit thực hiện thành công? |
| `cache_after_commit_failure_total` | Bao nhiêu lần Redis/cache lỗi sau khi DB đã commit? |
| `outbox_pending_events` / `outbox_oldest_age_seconds` | Có event chưa xử lý hoặc backlog kéo dài? |
| `invalidation_commit_to_apply_lag_ms` | Từ commit đến Redis/L1 ngừng trả bản cũ mất bao lâu? |
| `cache_source_version_mismatch_total` | Cache đang trả candidate thấp hơn requiredVersion? |
| `cache_stale_write_rejected_total` | CAS/generation chặn bao nhiêu loader cũ? |
| `cache_serve_age_ms` / `hard_expired_rejected_total` | TTL/hard deadline có được tuân thủ? |
| `l1_valid_hit_ratio` / `l2_valid_hit_ratio` | Tầng nào đang phục vụ dữ liệu hợp lệ? |
| `origin_qps` / `origin_latency_p99` | Invalidation có gây dồn tải database không? |
| `cache_refresh_failure_total` / `cache_load_coalesced_total` | Lỗi và single-flight có được đo? |
| `redis_timeout_total` / `redis_eviction_total` | Redis có gây giảm khả dụng hoặc mất marker không? |
| `consumer_duplicate_event_total` / `consumer_replay_total` | Outbox/consumer có thực sự idempotent? |
| `api_latency_p95/p99` / `api_error_rate` | Người dùng thấy gì sau write/commit? |

**Định nghĩa lag rõ ràng:** một event được publish lúc T2 không chứng minh rằng tất cả Caffeine L1 đã invalidation lúc T2. Đo theo đường đọc ở từng tầng và các mốc commit, publish, consume, apply; cần đồng hồ đáng tin/đối chiếu phù hợp khi so timestamp giữa các host.

Tránh đưa từng `productId`, `userId` hay cache key vào metric label có cardinality vô hạn. Nên dùng cache name, event type, stage, instance/shard, outcome và failure class; chi tiết key dùng trace/log lấy mẫu, không lộ dữ liệu nhạy cảm.

## 22. Ma trận quyết định tích hợp Spring

| Yêu cầu | Công cụ/hướng đi | Điều kiện kèm theo |
| --- | --- | --- |
| Cache một phép đọc có TTL đơn giản | `@Cacheable` + provider | Key, authorization, invalidation và policy freshness đúng |
| Chỉ cần evict sau commit trong cùng process; mất callback có thể tự chữa trong hạn | `TransactionAwareCacheManagerProxy` hoặc `@TransactionalEventListener(AFTER_COMMIT)` | Test advice order, failure sau commit, TTL/repair |
| Phải ghi nhận ý định invalidation dù process crash | Transactional outbox/CDC | Publisher, retry, consumer idempotent, backlog metric |
| Nhiều L1 Caffeine trên các instance | Event fan-out + generation/TTL/reconciliation | Không chỉ evict Redis |
| Read-your-writes hoặc monotonic reads | `sourceVersion`/`minVersion` tại read path | Bypass stale, đọc nguồn đủ mới khi cần |
| Tránh stale refill sau commit | Version floor/tombstone, generation, CAS tại sink | Metadata có vòng đời và độ bền đủ mạnh |
| Chốt tồn kho/giá/số dư phải đúng | Transaction/conditional update tại nguồn | Không lấy cache hay distributed lock làm nguồn chuẩn |
| Lưu/evict nhiều cache name/shard | Orchestration + retry/đối soát | `@Caching` không tạo atomic multi-cache |
| Độ trễ và tải nguồn trong đợt invalidation | Single-flight, bounded executor, stale được phép, TTL jitter | Không phục vụ entry trái hard deadline/quyền |

## 23. Bài tập thực hành: Product API có cache L1/L2

Một hệ thống thương mại điện tử có **4 instance Spring Boot**, mỗi instance dùng Caffeine L1, Redis L2 dùng chung và PostgreSQL là nguồn Catalog. Thông tin mô tả sản phẩm có hard TTL 5 phút; mỗi commit tăng `source_version`. API đọc sản phẩm có thể chấp nhận stale mô tả tối đa theo hợp đồng, nhưng **giá chốt đơn phải do Pricing nguồn xác nhận**.

Hiện tại, team viết:

```java
@Transactional
@CachePut(cacheNames = "productDetail", key = "#result.key()")
public ProductView changeProduct(...) {
    // Cập nhật database, tạo ProductView và trả về.
}
```

Một lần deploy xảy ra sự kiện:

1. 10:00:00, Caffeine B và Redis chứa product version 17.
2. 10:00:01, Writer A BEGIN, cập nhật thành v18 nhưng chưa commit.
3. 10:00:02, Cache advice có thể put v18 theo thứ tự đang cấu hình.
4. 10:00:03, database kiểm tra nghiệp vụ thất bại, transaction rollback.
5. Trong lần cập nhật khác, DB commit v19 nhưng A chết trước khi Redis evict.
6. Reader C load v18 trước commit v19, bị pause rồi put v18 sau khi consumer đã evict v19.
7. Caffeine B không nhận một thông báo Redis pub/sub vì mất kết nối.

**Yêu cầu:**

1. Giải thích vì sao `@Transactional` không đủ bảo đảm Redis/Caffeine rollback ở bước 4.
2. Phân tích hai cách bọc cache advice và transaction advice; tại sao `@CacheEvict(beforeInvocation=false)` không đồng nghĩa “chắc chắn sau commit”?
3. So sánh `@CachePut` với cache-aside `update DB → commit → evict`. Khi nào put hậu commit có thể hợp lý?
4. Đề xuất một `TransactionAwareCacheManagerProxy` hoặc `@TransactionalEventListener(AFTER_COMMIT)` cho bài toán best-effort; nêu giới hạn của mỗi cách.
5. Vẽ bảng outbox gồm event ID, tenant, product ID, sourceVersion và trạng thái; chứng minh thao tác cập nhật product + insert outbox cùng transaction.
6. Khi A chết ở bước 5, outbox giúp recovery như thế nào? Tại sao vẫn có thể publish event trùng?
7. Ở bước 6, vì sao **commit rồi evict** vẫn không đủ? Thiết kế sourceVersion floor/generation hoặc CAS và test bằng latch.
8. Ở bước 7, Redis được evict có bảo đảm Caffeine B đã ngừng trả v17 không? Cần TTL, fan-out hoặc đối soát thế nào?
9. Sau khi người dùng sửa v19, cần làm gì để phiên đọc tiếp theo không thấy v18? Nêu `minVersion` và đường đọc phù hợp.
10. Lập test Spring integration thật cho commit/rollback, advice order, self-invocation và `AFTER_COMMIT`; giải thích bẫy `@Transactional` trên test tự rollback.
11. Nêu metric cho outbox lag, Redis failure after commit, stale write rejection, L1/L2 version mismatch, source QPS và API p99.
12. Nếu Redis tạm mất khi DB đã commit, API ghi có được nói “rollback giao dịch” không? Cần trả lỗi/định nghĩa thành công như thế nào?

**Gợi ý:** Database là nguồn chuẩn. Với mô tả sản phẩm, transaction-aware cache hoặc listener hậu commit cộng TTL có thể là điểm khởi đầu; nếu yêu cầu phục hồi sau crash, dùng outbox. Với nhiều L1, cần fan-out và khả năng đối soát. Với giá chốt đơn hoặc tồn kho, không dùng cache stale làm căn cứ quyết định.

## 24. Checklist trước khi triển khai

- [ ] Đã xác định transaction manager, nguồn chuẩn và phạm vi `@Transactional` thực tế.
- [ ] Không nhầm “method return” với “database đã commit”; đã kiểm thử thứ tự AOP advice.
- [ ] Không coi Redis/Caffeine là tài nguyên tự commit/rollback cùng JDBC/JPA.
- [ ] `@CachePut` không vô tình ghi value chưa commit; `@CacheEvict` không chạy quá sớm.
- [ ] Biết `beforeInvocation=true` không phải cơ chế AFTER_COMMIT.
- [ ] Không bị self-invocation bypass proxy của `@Transactional`/`@Cacheable`.
- [ ] Có transaction-aware decorator hoặc cơ chế hậu commit khi cần, hiểu thao tác không thể hoãn.
- [ ] Listener `AFTER_COMMIT` có chính sách khi không có transaction và khi callback thất bại.
- [ ] Nếu không được mất ý định invalidation khi crash, đã dùng outbox/CDC phù hợp.
- [ ] Consumer outbox idempotent, có retry, version ordering và backlog monitor.
- [ ] Không tuyên bố outbox làm database và Redis commit nguyên tử.
- [ ] Invalidation có tenant/key/schema đầy đủ, bảo đảm không xóa/trả nhầm tenant.
- [ ] Caffeine L1 các instance khác được invalidation hoặc có TTL/generation reconciliation.
- [ ] Có hard deadline, business validity và kiểm tra quyền độc lập với cache entry.
- [ ] Có version floor/tombstone/generation/CAS để chống stale refill sau commit.
- [ ] Không coi Redis failover, replica lag hoặc callback thành công là bằng chứng freshness tuyệt đối.
- [ ] Các endpoint cần read-your-writes/monotonic reads dùng `minVersion` và nguồn đủ mới.
- [ ] Khi cache miss hàng loạt có single-flight, bounded executor và backpressure nguồn.
- [ ] Có test COMMIT, ROLLBACK, AOP order, AFTER_COMMIT, crash, race, multi-instance và Redis unavailable.
- [ ] Có metric commit-to-invalidation lag, event backlog, version mismatch, cache errors, source QPS và p95/p99 API.

## Kết luận

**Phối hợp cache với `@Transactional` là bài toán ranh giới giữa một dữ liệu nguồn được commit và các bản sao không cùng transaction.** Spring Cache annotation giúp diễn đạt lookup/put/evict, nhưng không mặc nhiên bảo đảm Redis/Caffeine chỉ thay đổi sau commit. Transaction-aware cache manager hoặc `@TransactionalEventListener(AFTER_COMMIT)` giúp định thời thao tác hậu commit trong process, còn transactional outbox hỗ trợ giữ bền ý định invalidation khi có crash. Tuy nhiên, vẫn cần bảo vệ race đọc cũ–ghi lại, replica lag, nhiều L1 và failure sau commit bằng sourceVersion/generation/CAS, TTL và đối soát. Chỉ dùng cache ở những đường đọc đáp ứng hợp đồng về tính đúng, độ mới và quyền; bất biến giao dịch quan trọng phải được bảo vệ tại nguồn có thẩm quyền.
