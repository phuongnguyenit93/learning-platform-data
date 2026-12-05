# Ranh giới giao dịch cơ sở dữ liệu và thao tác cache

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Xác định ranh giới mà **database transaction** thực sự quản lý, phân biệt nó với Redis, Caffeine và các hệ thống phát sự kiện.
- Giải thích vì sao `@Transactional` kết hợp `@CachePut` hoặc `@CacheEvict` **không tự tạo một giao dịch nguyên tử** giữa database và cache.
- Chọn thời điểm cập nhật hoặc vô hiệu hóa cache phù hợp với commit/rollback, và mô tả những cửa sổ bất nhất còn lại.
- Áp dụng invalidation **sau commit** trong Spring, nhận biết giới hạn độ bền của callback nội bộ và vai trò transactional outbox/CDC.
- Phân tích race condition khi đọc, refill, cập nhật và invalidation xảy ra đồng thời; xác định khi nào phải kiểm tra version hoặc đọc nguồn chuẩn.
- Thiết kế kiểm thử lỗi, độ mới, khả năng phục hồi, TTL, cache stampede và metric để bảo vệ tính đúng đắn mà vẫn giảm độ trễ, tải nguồn.

## 1. Phân biệt “một giao dịch” với “nhiều thao tác nối tiếp”

Trong module **DATA_CACHING**, cache được dùng để giảm độ trễ và tải lên nguồn dữ liệu, nhưng nó chỉ có ích nếu bản sao được phục vụ đúng hợp đồng về tính mới và độ bền. Một ngộ nhận thường gặp là: nếu phương thức Spring có `@Transactional` thì cả lệnh SQL, lệnh Redis và thao tác trên Caffeine đều sẽ **commit hoặc rollback cùng nhau**.

Hãy xét thao tác cập nhật giá sản phẩm:

```text
updatePrice(product42, 120000):
    database.UPDATE(price = 120000)
    redis.DEL("price:product42")
    return SUCCESS
```

Hai dòng bên trong phương thức là **hai thao tác trên hai hệ thống quản lý trạng thái khác nhau**. Chúng có thể hoàn thành hoặc thất bại độc lập:

- Database quản lý transaction SQL với các cơ chế commit, rollback, isolation và durability theo cấu hình.
- Redis xử lý lệnh cache riêng, với mô hình kết nối, bộ nhớ, replication và persistence riêng.
- Caffeine lưu object trong RAM của mỗi JVM; không thể rollback các thay đổi đó bằng SQL transaction.

Do đó **thứ tự gọi hai lệnh không phải bằng chứng về tính nguyên tử xuyên hệ thống**. Điều cần làm là xác định nguồn chuẩn, điểm commit nghiệp vụ và cách đưa cache về trạng thái phù hợp sau commit.

### Bảng ranh giới của các cơ chế phổ biến

| Cơ chế | Ranh giới có thể quản lý | Không tự bảo đảm |
| --- | --- | --- |
| Transaction của một database | Những thao tác được enlist trong transaction theo database/driver và transaction manager thực tế | Redis, Caffeine, HTTP service khác tự commit cùng transaction |
| `@Transactional` với Spring | Quản lý transaction qua Spring transaction manager, khi lời gọi được intercept và resource được liên kết đúng | Mọi thao tác Java trong method đều có thể rollback |
| Redis `MULTI/EXEC` | Thực thi nhóm lệnh Redis theo ngữ nghĩa Redis | Cùng commit/rollback nguyên tử với database SQL |
| Redis Lua script | Thao tác Redis trên server có tính nguyên tử theo phạm vi script | Rollback commit SQL hoặc chặn nguồn SQL trả dữ liệu cũ |
| Caffeine `Cache.put/evict` | Cập nhật một bản sao in-memory theo ngữ nghĩa provider | Tự khôi phục phiên bản khi transaction database rollback |
| Broker/event bus | Vận chuyển sự kiện theo đặc tính delivery riêng | Event đã tới mọi cache và database đã commit cùng thời điểm |

**Source of truth** phải được nêu minh bạch. Trong bài này, giả sử database Pricing là nơi xác định giá đã commit, Redis/Caffeine chỉ là bản sao có thể tái nạp. Nếu ứng dụng dùng một durable log làm nguồn chuẩn thì ranh giới giao dịch và điểm ACK phải được mô tả lại; không thể áp dụng máy móc giả thiết “database là nguồn chuẩn”.

## 2. Tại sao commit và rollback quan trọng với cache?

Giả sử giá ban đầu là **100.000đ** trong database và Redis. Người quản trị đổi giá sang **120.000đ**.

### Trường hợp A: cập nhật cache trước khi database commit

```mermaid
sequenceDiagram
    participant U as Người quản trị
    participant A as Service
    participant D as Database
    participant C as Cache
    U->>A: Đổi giá 120.000đ
    A->>D: BEGIN; UPDATE giá
    A->>C: PUT giá 120.000đ
    Note over D,C: Database chưa commit
    D-->>A: Transaction rollback
    A-->>U: Lỗi cập nhật
    Note over C: Cache vẫn có thể chứa 120.000đ
```

**Vấn đề:** cache vừa công bố giá chưa từng trở thành dữ liệu chuẩn đã commit. Một transaction SQL bị rollback **không tự hoàn tác** lệnh `cache.put` đã gửi ra ngoài.

Một biến thể là **xóa cache trước commit**:

1. Writer xóa key giá cũ.
2. Reader thấy cache miss và đọc nguồn khi transaction writer còn chưa commit, nên nhận **100.000đ**.
3. Reader nạp lại bản 100.000đ.
4. Writer commit giá mới **120.000đ** nhưng không xóa lần nữa.

Kết quả vẫn là stale, dù writer chưa từng ghi giá chưa commit vào cache.

### Trường hợp B: commit database trước, rồi invalidate cache

```mermaid
sequenceDiagram
    participant U as Người quản trị
    participant A as Pricing API
    participant D as Database
    participant C as Cache
    U->>A: Đổi giá 120.000đ
    A->>D: BEGIN; UPDATE
    D-->>A: COMMIT thành công
    A->>C: EVICT price:product42
    C-->>A: Đã xóa
    A-->>U: Phản hồi theo hợp đồng ghi
```

Trong đường đi thành công, cách này giúp **tránh công bố giá chưa commit**, và lần cache miss tiếp theo có thể nạp giá đã commit. Nhưng vẫn có một **cửa sổ** giữa commit và evict: request hit cache trước khi xóa có thể thấy giá cũ.

Kết luận bước đầu: **commit nguồn rồi evict cache** thường là điểm khởi đầu hợp lý của cache-aside, nhưng **không tạo transaction nguyên tử** và không đủ để chặn mọi race.

## 3. Phân biệt thời điểm UPDATE, commit, callback và ACK

Một câu SQL `UPDATE` chạy thành công chưa đồng nghĩa transaction đã commit. Nó vẫn có thể rollback do:

- Một phép kiểm tra nghiệp vụ phía sau ném exception.
- Vi phạm constraint hoặc lỗi tại thời điểm commit.
- Transaction bị đánh dấu rollback-only bởi một thành phần khác.
- Deadlock, timeout hoặc lỗi tài nguyên.

| Mốc | Dữ liệu chuẩn đã đổi bền vững theo transaction chưa? | Cách hiểu đúng |
| --- | --- | --- |
| `BEGIN` | Chưa | Mở transaction |
| `UPDATE` trả số dòng đã sửa | Chưa chắc | Dữ liệu thay đổi trong phạm vi transaction đang mở |
| Method Java chuẩn bị return | Chưa chắc | Transaction interceptor có thể còn phải commit |
| Commit thành công | Có, theo bảo đảm durability đã cấu hình ở nguồn | Thay đổi được coi là có hiệu lực |
| Callback `AFTER_COMMIT` chạy | Commit đã thành công | Có thể invalidate cache, phát tín hiệu hậu commit |
| Cache evict được xác nhận | Bản sao tại provider tương ứng đã được xóa theo giao thức | Không chứng minh mọi cache local/replica đã được xóa |
| Client nhận ACK | Phụ thuộc hợp đồng API | Phải biết ACK đại diện cho commit nguồn hay cả bước đồng bộ |

Hãy tránh dùng câu “transaction đã thành công” khi thứ duy nhất đã xảy ra là method repository trả về. Khi client thấy timeout, có thể không biết server đã commit hay chưa; với thao tác không idempotent cần **idempotency key** hoặc cơ chế tra cứu kết quả thay vì retry vô điều kiện.

### Độ bền của database có phạm vi cụ thể

“Đã commit” nghĩa là thành công theo **cấu hình transaction và durability của database** đang dùng. Nó không mặc nhiên bảo đảm sống sót qua mọi kiểu failover hoặc mất nhiều vùng. Mức độ bền và replication phải được kiểm tra theo yêu cầu nghiệp vụ. Tương tự, nhận `OK` từ Redis không có nghĩa Redis đã đồng bộ bền với transaction SQL.

## 4. Spring `@Transactional` và cache annotation: không được đoán thứ tự

Một ví dụ trông rất hợp lý:

```java
@Transactional
@CacheEvict(
    cacheNames = "productById",
    key = "#tenantId + ':' + #productId"
)
public void changePrice(
        String tenantId, long productId, BigDecimal newPrice) {
    repository.updatePrice(tenantId, productId, newPrice);
}
```

Nhưng mã này **không đủ để chứng minh eviction diễn ra sau khi database commit**. Cache advice và transaction advice có thứ tự áp dụng phụ thuộc cấu hình AOP và transaction manager. `@CacheEvict` mặc định chạy sau khi method gọi thành công, nhưng **“sau method” không luôn tương đương “sau commit”** nếu transaction boundary nằm bên ngoài cache advice.

### Những điểm dễ tạo lỗi

- `@CacheEvict(beforeInvocation = true)`: xóa trước khi method chạy, dù update về sau rollback.
- `@CachePut`: cập nhật value từ kết quả method; nếu bị chạy trước commit hoặc trước khi toàn bộ điều kiện được xác nhận, cache có thể thấy dữ liệu chưa hợp lệ.
- **Self-invocation:** một method trong bean tự gọi method cùng bean có `@Transactional` hoặc `@CacheEvict` mà không đi qua Spring proxy có thể bỏ qua advice.
- **Rollback rule:** mặc định Spring thường rollback cho `RuntimeException` và `Error`; checked exception có thể cần cấu hình rollback riêng. Kết quả thực tế phụ thuộc transaction setup.
- **Nhiều transaction manager:** `@Transactional` phải dùng đúng manager và nguồn dữ liệu tham gia; một transaction của datasource A không tự bao phủ datasource B.
- **Async/thread boundary:** transaction context thường gắn với luồng thực thi; chuyển sang worker bất đồng bộ không đồng nghĩa worker vẫn ở trong transaction nguồn.

Nên dùng test xác nhận thứ tự, không chỉ đọc annotation và suy ra hành vi.

### Cache manager nhận biết transaction có giải quyết tất cả không?

Spring có cơ chế **transaction-aware cache** để hoãn một số thao tác cache như `put`, `evict` hoặc `clear` đến sau commit thành công khi có transaction synchronization. Điều này hữu ích cho thứ tự commit–cache. Tuy nhiên:

1. Phải xác minh CacheManager/provider đang được cấu hình theo cách transaction-aware thực sự.
2. Không phải mọi thao tác cache đều có thể hoãn giống nhau; các thao tác yêu cầu hiệu lực tức thời như `putIfAbsent`, `evictIfPresent` có tính chất khác.
3. Việc hoãn vẫn dựa vào **callback trong process**: process có thể chết sau commit trước khi lệnh cache được thực hiện.
4. Nếu lệnh cache hậu commit thất bại, **database không tự rollback** theo.

Vì vậy transaction-aware cache hỗ trợ thời điểm thao tác, **không thay thế event bền hoặc giải pháp xử lý mất invalidation**.

## 5. Mẫu triển khai Spring: yêu cầu xóa cache sau commit

Đường ghi nguồn chuẩn:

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
            String tenantId, long productId, BigDecimal newPrice) {
        if (newPrice == null || newPrice.signum() < 0) {
            throw new IllegalArgumentException("Invalid price");
        }
        int updated = repository.updatePrice(
            tenantId, productId, newPrice);
        if (updated != 1) {
            throw new IllegalStateException("Product not found");
        }

        // Phát trong transaction; AFTER_COMMIT sẽ xử lý sau.
        events.publishEvent(new ProductChanged(tenantId, productId));
    }
}
```

Listener vô hiệu hóa cache:

```java
@Component
public class ProductCacheInvalidator {
    private final CacheManager cacheManager;

    public ProductCacheInvalidator(CacheManager cacheManager) {
        this.cacheManager = cacheManager;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void afterCommit(ProductChanged event) {
        Cache cache = Objects.requireNonNull(
            cacheManager.getCache("productById"),
            "Cache productById is not configured"
        );
        cache.evict(event.tenantId() + ":" + event.productId());
    }
}
```

Trong ví dụ, các class repository/domain và import Spring được giả định đã tồn tại. Các điều kiện quan trọng:

- Method `changePrice` phải chạy **qua Spring transaction proxy** và trong một transaction thực sự đang hoạt động. Listener `@TransactionalEventListener` mặc định không chạy khi không có transaction tương ứng (trừ khi cấu hình `fallbackExecution`).
- `AFTER_COMMIT` chỉ được gọi sau khi transaction đã commit thành công; nếu rollback, sự kiện này không khiến listener xóa cache.
- Key evict phải **khớp tuyệt đối** với key của đường đọc: tenant, productId, version schema và ngữ cảnh thị trường/tiền tệ nếu có.
- `cache.evict` có phạm vi của provider: Caffeine chỉ xóa bản sao **trong JVM hiện tại**; Redis dùng chung có thể xóa bản sao chung nhưng không tự xóa Caffeine ở instance khác.
- Listener sau commit chạy trong process nhưng **không tự cung cấp retry bền** khi process chết hoặc cache không sẵn sàng.

**Phản hồi API:** Nếu DB commit thành công rồi listener hậu commit ném lỗi, việc trả lỗi cho client có thể khiến client tưởng thay đổi bị rollback. Thiết kế production phải tách rõ trạng thái ghi nguồn với trạng thái invalidation, quan sát lỗi cache và quyết định retry theo idempotency/hợp đồng. Không nên cố “rollback DB” từ callback sau commit.

## 6. Khi nào cần transactional outbox hoặc CDC?

Giả sử database đã commit giá mới nhưng tiến trình API bị dừng **ngay trước khi callback gửi lệnh evict**. Sự kiện nội bộ trong bộ nhớ có thể mất. Nếu chỉ dựa vào TTL, giá cũ có thể được phục vụ cho tới lúc hết hạn hoặc lâu hơn nếu nguồn refill bị trễ.

Một giải pháp thường dùng là **transactional outbox**:

```mermaid
sequenceDiagram
    participant U as Client
    participant W as Write service
    participant DB as Database + Outbox
    participant P as Publisher
    participant Q as Broker
    participant C as Cache invalidator
    participant K as Redis / local invalidation bus
    U->>W: Thay đổi giá
    W->>DB: BEGIN; UPDATE; INSERT outbox
    DB-->>W: COMMIT
    W-->>U: Thành công theo nguồn chuẩn
    P->>DB: Đọc outbox đã commit
    P->>Q: Publish ProductChanged
    Q->>C: Deliver event
    C->>K: Evict các key bị ảnh hưởng
    C-->>Q: ACK sau khi xử lý thành công
```

Trong **cùng một transaction database**, writer lưu cả cập nhật nghiệp vụ và **ý định phát sự kiện**. Nếu transaction rollback thì cả hai cùng rollback; nếu commit thì sự kiện còn trong outbox để publisher tiếp tục sau restart.

Ví dụ SQL giả định:

```sql
BEGIN;

UPDATE product
SET price = :newPrice,
    version = version + 1
WHERE tenant_id = :tenantId AND id = :productId;

-- Chỉ INSERT event nếu UPDATE thực sự cập nhật đúng một bản ghi.
INSERT INTO outbox (
    event_id, aggregate_type, aggregate_id,
    event_type, payload, created_at
) VALUES (
    :eventId, 'Product', :productId,
    'ProductChanged', :payload, CURRENT_TIMESTAMP
);

COMMIT;
```

Đây là đoạn SQL mô tả ý tưởng, **không phải script hoàn chỉnh**: code thực tế cần kiểm tra số dòng update, khóa phiên bản nếu có cạnh tranh, tenant, schema sự kiện và dữ liệu outbox. Publisher/consumer cần thiết kế **at-least-once**, idempotency, retry/backoff, dead-letter hoặc trạng thái cần xử lý thủ công và metric backlog.

### Giới hạn cần nêu rõ

- Outbox giúp **không làm mất ý định invalidation** trong phạm vi durability của database, nhưng **không làm cache đổi cùng lúc commit**.
- Event gửi thành công **không đồng nghĩa đã xóa hết** các bản sao; consumer phải xác định các key/namespace chịu ảnh hưởng.
- Event có thể **bị gửi lại hoặc đến sai thứ tự**; một evict lặp thường idempotent, nhưng **refresh giá trị theo payload cũ** có nguy cơ ghi lùi version.
- **CDC** (Change Data Capture) từ transaction log là lựa chọn khác khi cần ghi nhận thay đổi nguồn, kể cả một số đường ghi không phát event trực tiếp. Nó cũng cần quản lý offset, thứ tự, độ trễ, retry và mapping từ thay đổi nguồn sang key cache.
- Outbox không giải quyết hoàn toàn **race read-fill sau evict**; vẫn cần kiểm soát phiên bản hoặc hợp đồng chấp nhận stale.

## 7. Race condition: đúng thứ tự vẫn chưa đủ

### 7.1. Reader nạp lại bản cũ sau khi writer đã xóa key

| Thời điểm | Reader R | Writer W |
| --- | --- | --- |
| T1 | Cache miss; đọc database lấy `version=7` | — |
| T2 | Đang xử lý, chưa put cache | UPDATE + **COMMIT** `version=8` |
| T3 | — | Evict key thành công |
| T4 | **Put version=7 vào cache** | — |
| T5 | Reader tiếp theo hit v7 | — |

Ở T3 thao tác xóa đã thực hiện đúng, nhưng R vẫn có thể đưa dữ liệu cũ trở lại. Một số biện pháp theo mức yêu cầu:

1. **Nguồn có version tăng đơn điệu** theo transaction commit; entry cache mang version để nhận biết giá trị.
2. **Ghi cache có điều kiện và mốc phiên bản đáng tin cậy:** không cho tác vụ cũ điền v7 khi nguồn đã biết minimum version là v8. Chỉ so version với value **đang có trong cache** chưa đủ nếu key vừa bị xóa và không còn v8 để đối chiếu.
3. **Generation token/epoch:** thay key namespace hoặc generation khi cần invalidation trên diện rộng, để reader đang giữ generation cũ không ghi vào key của generation mới.
4. **Điều phối refill/invalidation:** single-flight hoặc khóa được thiết kế theo phạm vi instance/cluster, kèm timeout/fencing token. Khóa local không bảo đảm khi nhiều instance dùng Redis.
5. **TTL như lưới an toàn** cùng invalidation, với hợp đồng stale có giới hạn; không coi TTL là chứng minh nhất quán tức thì.

Với dữ liệu có quyết định quan trọng như số dư, giá chốt đơn, tồn kho giữ chỗ hoặc quyền truy cập, **đọc/ghi tại nguồn có thẩm quyền** vẫn cần thiết; không đánh đổi tính đúng cho hit ratio.

### 7.2. Hai writer cập nhật cùng một thực thể

Writer W1 commit v8, W2 commit v9. Nếu event v9 xử lý trước event v8:

```text
consumer receives:
  ProductChanged(version=9)
  ProductChanged(version=8)  // đến sau vì retry hoặc network
```

Nếu consumer chỉ gọi `DEL`, event cũ đến muộn có thể xóa bản mới đã được nạp, làm tăng miss nhưng **không tự ghi lại v8**. Nếu consumer dùng `SET valueFromEvent`, có thể ghi v8 đè v9. Do đó:

- Event nên mang `eventId` và `sourceVersion` phù hợp.
- Refresh bằng value phải có **kiểm tra version nguyên tử**.
- Nếu nguồn sử dụng optimistic locking, writer phải kiểm tra version khi commit để tránh mất cập nhật.
- Nếu đọc nguồn qua replica chậm, consumer/refill phải xem **replica lag**, không giả định miss luôn tải được trạng thái mới nhất.

### 7.3. Cache và transaction isolation

Database transaction isolation điều chỉnh dữ liệu có thể quan sát giữa các transaction **trong phạm vi database**. Nó không làm hai vấn đề sau biến mất:

- **Cache hit ngoài transaction** có thể trả v7 trong lúc database đã commit v8.
- **Read transaction có snapshot cũ** nạp v7 vào cache sau khi một writer khác đã commit v8, dù database đang hoạt động đúng isolation của nó.

Đặc biệt khi dùng `REPEATABLE READ`/snapshot isolation, dữ liệu đọc bên trong một transaction có thể hợp lệ cho **snapshot của transaction ấy** nhưng không nên được đẩy vào cache chia sẻ như một bản sao “mới nhất” sau khi transaction khác đã commit. Cần xác định nơi và thời điểm được phép refill.

## 8. Redis transaction khác giao dịch SQL

Redis cung cấp các tính năng như `MULTI/EXEC`, Lua script và các lệnh đơn lẻ có tính nguyên tử theo ngữ nghĩa Redis. Chúng hữu ích để phối hợp **nhiều key hoặc điều kiện trong Redis** trong giới hạn của provider, nhưng **không enlist database SQL vào cùng transaction**.

```redis
MULTI
DEL price:t9:42
DEL productDetail:t9:42
EXEC
```

Ví dụ trên tổ chức các thao tác xóa trong Redis; nó **không chứng minh** câu SQL cập nhật giá đã commit trước đó cũng nằm trong cùng transaction. Trong Redis Cluster, multi-key command/transaction có các hạn chế liên quan đến **hash slot**, và cần thiết kế phân vùng phù hợp.

Một lưu ý khác: transaction Redis không có cùng mô hình rollback cho lỗi thực thi lệnh như SQL transaction; không được suy ra rằng mọi nhóm lệnh Redis có cơ chế “tất cả hoặc không” và rollback dữ liệu đã thay đổi theo mọi loại lỗi. Hãy kiểm tra semantics của đúng command/transaction đang sử dụng và tránh dùng nó như công cụ thay thế transaction nguồn nghiệp vụ.

### Có nên dùng distributed transaction/2PC?

Một số hệ thống có cơ chế phối hợp commit phân tán, nhưng áp dụng **two-phase commit** xuyên database và cache thường tăng độ phức tạp, thời gian khóa và sự phụ thuộc sẵn sàng của các bên. Redis/Caffeine thông thường **không tham gia XA/2PC theo cách làm cache phổ biến**, nên không nên giả định chỉ thêm annotation là có thể đạt atomic commit.

Với cache chỉ là bản sao có thể tái nạp, cách thực dụng thường là:

1. Chọn **một nguồn chuẩn** chịu trách nhiệm transaction và durability.
2. Ghi dữ liệu và ý định thông báo bằng **outbox cùng transaction** nếu cần độ tin cậy hậu commit.
3. Chấp nhận và đo **cửa sổ hội tụ** của cache, hoặc **bypass cache** ở thao tác không được phép stale.

## 9. Multi-instance và cache nhiều tầng: transaction của instance A không bảo vệ B

Xét kiến trúc:

```text
                +--> Caffeine L1 (API A) --+
Clients ------->|                         +--> Redis L2 --> Database
                +--> Caffeine L1 (API B) --+
```

Writer chạy trên A, commit database rồi xóa L1 của A và xóa Redis L2. **L1 của B vẫn có thể chứa dữ liệu cũ** nếu không có cơ chế thông báo. Do đó:

- Với **Caffeine local**, mỗi instance cần chính sách nhận invalidation, TTL và cách khôi phục sau khi offline/mất event.
- Với **Redis dùng chung**, xóa key Redis không tự xóa Caffeine ở các instance; muốn đảm bảo hơn cần bus/pub-sub/outbox và xác minh phạm vi.
- Với **Redis Cluster**, xác định key và node liên quan; theo dõi lag, memory và lỗi trên từng shard.
- Với **cache nhiều tầng**, xác định thứ tự tra cứu, TTL của mỗi tầng và cách ngăn L1 cũ trả hit sau khi L2 đã làm mới.

Thông báo pub/sub không lưu bền có thể bị mất khi instance offline. Nếu nghiệp vụ đòi hỏi event không bị mất, cần cơ chế durable stream/message hoặc đối soát generation/version với nơi có thẩm quyền. Nếu chấp nhận stale trong giới hạn, TTL của L1 phải phản ánh giới hạn ấy.

## 10. Vấn đề “read-your-writes” ngay sau transaction

Sau khi người quản trị sửa giá thành công, họ thường kỳ vọng màn hình tải lại **thấy giá mới**. Nhưng nếu ứng dụng dùng cache-aside và invalidation bất đồng bộ, request sau commit có thể vẫn hit cache cũ trước khi consumer chạy.

**Read-your-writes** là hợp đồng riêng: người vừa thực hiện ghi đã được xác nhận phải nhìn thấy phiên bản do mình ghi hoặc mới hơn.

Các hướng thiết kế:

- Trả entity đã commit trong response ghi, có `sourceVersion` để client xác nhận.
- Trong một khoảng hoặc phiên cụ thể, bỏ qua cache nếu cache version thấp hơn version của lần ghi đã được ACK.
- Mang **minimum version watermark** theo session, chỉ trả cache entry khi `cachedVersion >= requiredVersion`.
- Đọc nguồn có thẩm quyền khi quyết định nghiệp vụ đòi hỏi dữ liệu mới ngay.

Không nhầm read-your-writes với **monotonic reads**: monotonic reads yêu cầu không quay về phiên bản cũ hơn phiên bản **đã đọc thấy**, còn read-your-writes bảo vệ phiên bản **đã ghi thành công**. Hai bảo đảm có thể kết hợp nhưng không tự có từ `@Transactional` hay `@CacheEvict`.

## 11. Thời điểm phản hồi: lỗi cache không được làm mơ hồ kết quả nguồn

Giả sử luồng ghi như sau:

```text
T1: Pricing database COMMIT v8 thành công.
T2: Redis DEL bị timeout.
T3: Client nhận HTTP 500 và retry thay đổi.
```

Tại T2, Redis có thể **đã thực hiện DEL nhưng phản hồi bị mất**, hoặc lệnh chưa chạy. Quan trọng hơn: **database đã commit v8**, không thể coi client nhận lỗi là bằng chứng v8 chưa tồn tại.

Với các lệnh ghi có tác dụng không idempotent như trừ số dư, tăng counter hoặc tạo đơn mới, retry một cách vô điều kiện có thể gây **thực hiện hai lần**. Thiết kế cần:

1. Lựa chọn **ACK boundary**: ví dụ thành công khi database đã commit; cache invalidation là công việc hậu commit có thể phục hồi.
2. Sử dụng **idempotency key**, unique business key hoặc optimistic version khi cần, để retry sau timeout không tạo nghiệp vụ trùng.
3. Ghi nhận trạng thái “commit đã thành công nhưng invalidation chậm/thất bại” vào metric/log hoặc cơ chế công việc bền.
4. Không trả cho client tuyên bố “đã rollback” chỉ vì cache evict lỗi.
5. Phân biệt **đã nhận để xử lý** với **đã commit** nếu kiến trúc sử dụng hàng đợi bất đồng bộ cho thao tác ghi.

Với write-behind (nạp ghi vào buffer rồi đồng bộ xuống database về sau), nguồn có thể **chưa commit tại lúc ACK**. Không được dùng bộ đệm Caffeine RAM hoặc cache có eviction làm nơi duy nhất giữ thay đổi mà hợp đồng yêu cầu bền vững; cần durable log, replay, backpressure và cách báo trạng thái phù hợp.

## 12. TTL, eviction và stampede không thay thế transaction

| Cơ chế | Hỗ trợ | Không tự giải quyết |
| --- | --- | --- |
| **TTL / expiration** | Hạn chế tuổi entry; giảm phụ thuộc vào event invalidation bị mất | Không làm cache mới ngay khi nguồn commit |
| **Eviction** | Giữ dung lượng trong ngân sách; loại entry khi đầy | Không quyết định phiên bản nào là đúng |
| **Single-flight** | Hạn chế nhiều request cùng nạp một key miss | Không làm nguồn đọc replica trễ trở nên mới |
| **Refresh-ahead** | Nạp sớm key nóng để giảm miss | Có thể ghi lại bản cũ nếu refresh chạy trước commit rồi put trễ |
| **Namespace generation** | Thay thế logic một tập key lớn bằng key thế hệ mới | Không tạo transaction giữa con trỏ generation và nguồn |
| **Conditional cache write** | Có thể tránh ghi phiên bản thấp hơn mốc có thẩm quyền | Không phát hiện mọi sai lệch nếu mốc tin cậy đã mất |

Khi invalidation hàng loạt, nhiều reader cùng cache miss có thể làm database chịu **cache stampede**. Cần giới hạn lượt tải đồng thời, jitter TTL nếu thích hợp, batch read, admission và backoff. Nhưng không được “giải quyết” bằng cách cho phép dùng bản stale cho một quyết định nghiệp vụ vốn cấm stale.

Nếu cache tạm không sẵn sàng, ứng dụng có thể **degrade** thành đọc nguồn khi hệ thống cho phép, nhưng phải bảo vệ nguồn khỏi retry storm. Cần timeout/circuit breaker và thử tải để xác định điểm giới hạn.

## 13. Chọn thiết kế theo yêu cầu nhất quán

| Trường hợp | Yêu cầu nghiệp vụ | Hướng thiết kế |
| --- | --- | --- |
| Mô tả sản phẩm | Chấp nhận cũ vài chục giây theo hợp đồng | DB commit + invalidate sau commit, TTL dự phòng |
| Giá hiển thị | Cần tương đối mới, có cửa sổ stale được đo | Outbox/CDC, cache-aside, metric commit-to-invalidation lag |
| Giá chốt đơn | Không được chốt dựa trên giá hết hiệu lực | Kiểm tra/commit tại Pricing có thẩm quyền |
| Giữ tồn kho | Không oversell khi nhiều request đồng thời | Update có điều kiện/transaction tại Inventory; cache chỉ tham khảo |
| Hồ sơ vừa được sửa | Người ghi phải thấy thay đổi của mình | Read-your-writes qua version/session hoặc đọc nguồn |
| Quyền truy cập bị thu hồi | Có thể cần thu hồi ngay | Kiểm tra quyền tại nơi có bảo đảm theo chính sách, invalidate/bypass phù hợp |
| Bộ đếm phân tích | Có thể chấp nhận trễ tổng hợp | Batch/write-behind nếu điểm ACK và độ bền được định nghĩa rõ |

Không có kết luận “cache-aside là sai, write-through là đúng”. Một chiến lược đáp ứng tốt hay không phụ thuộc **bảo đảm cần có**, transaction boundary, điểm ACK, nguồn nạp, concurrency và việc phục hồi sau lỗi.

## 14. Kiểm thử transaction–cache bằng các điểm chặn có chủ đích

Thay vì chỉ thử “UPDATE rồi GET”, hãy dùng test fixture có thể chặn ở các mốc `beforeCommit`, `afterCommit`, `beforeEvict`, `beforeCachePut` và giả lập mất mạng.

| Kịch bản | Cách dựng | Điều cần kiểm chứng |
| --- | --- | --- |
| Commit thành công | UPDATE giá và commit | Evict được thực hiện **sau commit** theo thiết kế |
| Rollback | Cố ý ném exception để rollback | Không cập nhật cache bằng value chưa commit, listener AFTER_COMMIT không chạy |
| Commit thất bại | Gây lỗi constraint/commit | Không công bố giá mới như đã commit |
| Redis lỗi sau commit | Cho `DEL` timeout | Database vẫn có giá mới; outbox/retry/TTL xử lý theo hợp đồng |
| Process crash sau commit | Dừng app trước callback hậu commit | Outbox còn sự kiện để publisher phát lại |
| Đọc miss trong transaction ghi | Evict sớm, reader nạp giá cũ | Không còn lỗi “cache cũ tái xuất hiện sau commit” theo cơ chế đã chọn |
| Read-fill race | Reader tải v7, writer commit v8/evict, reader mới put v7 | Có biện pháp phiên bản/điều phối hoặc ghi rõ cửa sổ stale |
| Hai writer + event đảo thứ tự | v8, v9 nhưng consumer nhận v9 rồi v8 | Không ghi value cũ đè value mới |
| Multi-instance Caffeine | Writer ở A, reader ở B | Invalidation/TTL tại B đáp ứng hợp đồng |
| Redis replica lag | Cache miss sau commit, loader đọc replica cũ | Không coi dữ liệu cũ như mới nhất nếu nghiệp vụ yêu cầu |
| Client retry sau timeout | DB commit nhưng response mất | Không tạo đơn/giao dịch trùng nếu có idempotency |
| Cache loss và warm-up | Xóa Redis, nhiều request đọc cùng key | Database QPS, p99 và single-flight nằm trong giới hạn |
| Đường ghi ngoài API | Batch import hoặc admin SQL cập nhật nguồn | Outbox/CDC/đối soát bao phủ đường ghi đó |

**Kiểm thử đồng thời** cần cố ý điều khiển thứ tự thao tác bằng latch/fake client hoặc fault injection. Một test tuần tự chạy thành công không chứng minh đã tránh race.

### Ví dụ test rollback với Spring

Ở lớp integration test, cần một transaction thực sự được commit/rollback bởi test setup; tránh để `@Transactional` trên test method vô tình bao bọc cả các thao tác và làm callback `AFTER_COMMIT` không chạy trong test:

```text
Given:
  database.price = 100000
  cache.price = 100000
When:
  call service.changePrice(120000)
  force transaction rollback before commit
Then:
  database.price = 100000
  after-commit invalidation was not executed
  cache never exposed an uncommitted value 120000
```

Không nên chỉ kiểm tra “cache key vẫn tồn tại”: tùy policy, một entry có thể đã hết TTL hoặc bị eviction độc lập; điều cần chứng minh là hệ thống **không công bố value chưa commit và không kích hoạt invalidation như thể nguồn đã đổi**.

## 15. Metric và cảnh báo cần có

| Metric | Điều cần quan sát |
| --- | --- |
| `db_commit_success_total` / `db_rollback_total` | Thay đổi nào đã được nguồn xác nhận? |
| `cache_invalidation_attempt_total` / `failure_total` | Tần suất lỗi sau commit, phân theo cache namespace |
| `commit_to_invalidation_lag_ms` | Độ trễ từ commit tới lúc cache bị xóa theo phạm vi đo |
| `outbox_pending_count` / `oldest_pending_age` | Ý định invalidation nào chưa được xử lý? |
| `consumer_retry_total` / `dead_letter_count` | Sự kiện nào chưa thể hội tụ? |
| `cache_source_version_mismatch` | Cache có trả phiên bản thấp hơn nguồn chuẩn khi đối soát mẫu? |
| `stale_response_rate` | Tỷ lệ request thực sự nhận bản cũ theo hợp đồng |
| `cache_hit_ratio`, `cache_miss_ratio` | Invalidation có làm tăng miss quá mức? |
| `api_latency_p95/p99`, `source_qps` | Chi phí đọc lại và tác động đến người dùng |
| `cache_memory_used`, `evictions` | TTL/eviction/capacity có ổn trong đợt refill? |

Khi có **Caffeine L1 + Redis L2**, đo invalidation lag **cho từng tầng**, không chỉ đo lệnh `DEL` ở Redis. Theo dõi độ trễ đồng hồ khi so timestamp giữa nhiều service. Tránh dùng cache key/productId/sessionId đầy đủ làm nhãn metric, vì cardinality của hệ thống giám sát có thể tăng bùng nổ; dùng nhóm namespace/tenant bucket và trace lấy mẫu.

Một lệnh `DEL` thành công cũng **không bảo đảm** rằng sau đó không có reader nào put bản cũ trở lại; metric stale/version mismatch cần kiểm chứng kết quả end-to-end.

## 16. Bài tập thực hành: cập nhật giá trên hai tầng cache

Một Product API có ba instance, mỗi instance dùng Caffeine L1 với TTL 30 giây, Redis L2 dùng chung với TTL 5 phút. Database Pricing là nguồn chuẩn. Người quản trị cập nhật giá sản phẩm 42 từ **100.000đ** thành **120.000đ**. Một job khác có thể cập nhật giá cùng sản phẩm; các request đọc ở nhiều instance có thể đồng thời với update.

**Yêu cầu:**

1. Vẽ đường ghi từ HTTP request tới transaction database, mốc **commit**, sự kiện outbox và invalidation của L1/L2. Giải thích vì sao chỉ xóa Redis không đủ.
2. Viết timeline chứng minh xóa cache **trước commit** có thể làm reader nạp lại 100.000đ dù writer sau đó commit 120.000đ.
3. Viết timeline khác cho **commit → evict** nhưng reader đã đọc bản v7 trước commit và put cache sau evict. Nêu hai cách giảm race và giới hạn của từng cách.
4. Nếu `@Transactional` đi cùng `@CacheEvict`, cần kiểm tra cấu hình advice và hành vi callback thế nào để khẳng định “sau commit”?
5. Nếu app chết sau database commit và trước lệnh Redis `DEL`, một callback trong RAM giải quyết được không? Transactional outbox giải quyết được điều gì và không giải quyết được điều gì?
6. Nếu Redis timeout sau commit, client retry update lần nữa, tại sao kết quả có thể gây lỗi nghiệp vụ? Đề xuất thiết kế ACK và idempotency.
7. Khi Pricing có version tăng đơn điệu v7 → v8, hãy đề xuất quy tắc không đưa v7 vào cache sau khi đã biết nguồn chuẩn cần v8.
8. Với Checkout, tại sao không đủ an toàn nếu chỉ dùng giá hiển thị đang hit Redis/Caffeine?
9. Đề xuất các metric cho invalidation lag, stale version, retry/outbox, hit ratio, source QPS và API p99.

**Gợi ý:** Transaction SQL chỉ bao phủ cập nhật nguồn và các bản ghi outbox trong cùng database transaction. Những lệnh Redis/Caffeine có thể lỗi riêng; cần hợp đồng nhất quán và cơ chế phục hồi hậu commit. Khi nghiệp vụ không cho phép stale, Checkout phải xác minh giá theo nguồn có thẩm quyền thay vì tin vào bản sao được giữ bởi TTL.

## 17. Checklist trước khi đưa vào production

- [ ] Xác định database/nguồn chuẩn và chính xác transaction manager nào quản lý thao tác ghi.
- [ ] Phân biệt UPDATE thành công trong transaction với **COMMIT đã hoàn tất**.
- [ ] Không xem Redis/Caffeine là một phần rollback của database chỉ vì cùng method Spring.
- [ ] Không put value chưa commit hoặc evict trước commit nếu chưa có lý do và cơ chế kiểm soát đặc biệt.
- [ ] Đã kiểm tra thứ tự `@Transactional`/`@CacheEvict`/`@CachePut`, self-invocation và rollback rules.
- [ ] Với yêu cầu xóa sau commit, có callback đúng thời điểm; hiểu rằng callback nội bộ không bền qua process crash.
- [ ] Với yêu cầu không mất ý định invalidation, dùng outbox/CDC, retry và đối soát.
- [ ] Các key/namespace/projection chịu ảnh hưởng được nhận diện chính xác, gồm tenant và ngữ cảnh nghiệp vụ.
- [ ] Đã xử lý stale-refill race, event trùng/sai thứ tự, nguồn đọc replica trễ khi hợp đồng yêu cầu.
- [ ] Có cơ chế cập nhật hoặc invalidation cho **mọi tầng** của cache nhiều instance.
- [ ] Đã định nghĩa ACK boundary, idempotency và trạng thái khi client timeout sau commit.
- [ ] Có TTL, eviction, admission và single-flight/giới hạn refill bảo vệ nguồn sau cache miss.
- [ ] Những quyết định không chấp nhận dữ liệu cũ vẫn xác minh ở nguồn có thẩm quyền.
- [ ] Có test commit, rollback, mất kết nối, crash, race và failover; quan sát stale và invalidation lag.

## Kết luận

**Ranh giới giao dịch database không tự mở rộng sang Redis, Caffeine hoặc event bus.** Một phương thức có `@Transactional` vẫn có thể cập nhật nguồn và cache ở những thời điểm khác nhau, thành công một phần hoặc gặp lỗi sau commit. Với cache-aside, mẫu thông dụng là **commit nguồn chuẩn rồi invalidation bản sao**, kết hợp callback sau commit, outbox/CDC khi cần bền vững và kiểm soát race/version theo mức nhất quán nghiệp vụ. Chỉ khi phân biệt được transaction boundary, điểm ACK, khả năng phục hồi và chi phí refill mới có thể dùng cache để giảm độ trễ, tải nguồn mà vẫn giữ tính đúng, độ mới và dung lượng trong giới hạn.
