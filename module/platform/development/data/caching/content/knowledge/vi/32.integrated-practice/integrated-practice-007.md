# Phối hợp giao dịch nguồn với sự kiện vô hiệu hóa sau commit

## Mục tiêu thực hành

Bài thực hành này giải quyết một vấn đề cốt lõi khi dùng cache-aside: **dữ liệu nguồn và cache không nằm trong cùng một giao dịch nguyên tử**. Một request cập nhật dữ liệu có thể commit thành công ở database nhưng cache vẫn giữ snapshot cũ. Ngược lại, nếu xóa cache trước khi transaction commit, một request đọc đồng thời có thể nạp lại giá trị cũ vào cache. Nếu process crash sau commit nhưng trước khi publish invalidation event, các pods khác có thể tiếp tục phục vụ stale data.

Trong module **DATA_CACHING**, chúng ta cần giảm độ trễ và tải nguồn dữ liệu trong khi kiểm soát tính đúng đắn, độ mới và dung lượng. Vì vậy, phối hợp transaction và invalidation phải có hợp đồng rõ ràng: event được tạo khi nào, giao bền vững ra sao, consumer xử lý lặp thế nào, làm sao chống event đến sai thứ tự và làm sao ngăn loader cũ ghi lùi cache.

Sau bài này, bạn có thể:

- Giải thích các failure windows khi update database và invalidate cache.
- Phân biệt invalidate trước commit, callback sau commit và transactional outbox.
- Thiết kế outbox event được ghi atomically cùng transaction nguồn.
- Xây relay giao event theo at-least-once và consumer idempotent.
- Dùng sourceVersion/generation monotonic để chống event cũ và stale loader.
- Phối hợp Redis L2 với Caffeine L1 trên nhiều pods.
- Phân biệt eventual consistency, read-your-writes và strict freshness.
- Xây dựng retry, replay, reconciliation, dead-letter và runbook.
- Kiểm thử rollback, crash window, duplicate, out-of-order, race và outage.
- Đo outbox backlog, publish/consumer lag, invalidation lag, stale served và origin load.

## 1. Bài toán: database commit không tự xóa cache

Giả sử một ứng dụng có product detail cache trong Redis và Caffeine:

```text
Database:
  product SKU123 = version 41, price 900000

Cache:
  product:SKU123 -> version 41, price 900000
```

Admin đổi giá thành 1.200.000. Database transaction ghi dữ liệu mới. Cache cần được invalidated để request tiếp theo nạp snapshot mới.

Nhưng database và Redis là hai hệ thống độc lập. Một transaction SQL không thể tự rollback Redis DEL nếu database transaction thất bại, và Redis DEL không tự tham gia commit protocol của database.

### 1.1. Hai thao tác riêng biệt

```text
T1: UPDATE product in database
T2: DELETE/evict product cache key
```

Nếu T1 và T2 không được phối hợp, hệ thống có thể rơi vào một trong các trạng thái:

- Database mới, cache cũ.
- Database cũ, cache đã bị xóa.
- Database đã commit, event chưa được phát.
- Cache đã bị xóa, loader cũ ghi lại dữ liệu cũ.
- Một pod đã invalidated, pod khác vẫn giữ L1 cũ.

### 1.2. Hợp đồng cần xác định trước

Với mỗi loại dữ liệu, hãy trả lời:

1. **Commit point:** thời điểm nào thay đổi nguồn được coi là thành công?
2. **Invalidation trigger:** event nào biểu thị thay đổi đã commit?
3. **Delivery guarantee:** event có thể mất, trùng hoặc đến sai thứ tự không?
4. **Freshness SLA:** sau commit, cache được phép stale tối đa bao lâu?
5. **Read consistency:** request của chính writer có cần thấy dữ liệu mới ngay không?
6. **Failure policy:** nếu Redis/broker/consumer lỗi thì đọc nguồn, phục vụ stale hay trả controlled error?
7. **Version rule:** làm sao bảo đảm version không giảm khi event đến trễ?

Không thể chọn cơ chế chỉ từ tên annotation hoặc lệnh DEL. Cơ chế phải phù hợp với freshness contract.

## 2. Failure window khi invalidate trước commit

Một cách triển khai dễ viết nhưng nguy hiểm:

```java
@Transactional
public Product updatePrice(String sku, long newPrice) {
    cache.evict(sku);             // Evict too early
    Product product = repository.findBySku(sku);
    product.changePrice(newPrice);
    return repository.save(product);
}
```

Trong khi transaction chưa commit, request B có thể đọc:

```mermaid
sequenceDiagram
    participant A as Writer A
    participant DB as Database
    participant C as Cache
    participant B as Reader B
    A->>C: DEL product:SKU123
    A->>DB: UPDATE price=1200000 (uncommitted)
    B->>C: GET product:SKU123
    C-->>B: MISS
    B->>DB: SELECT product
    DB-->>B: Old committed version 41
    B->>C: SET version 41
    A->>DB: COMMIT version 42
    Note over C: Cache still contains version 41
```

Reader B không thấy dữ liệu uncommitted của A theo isolation thông thường, nên nó có thể cache lại version 41. Khi A commit version 42, cache vừa bị xóa lại chứa snapshot cũ.

**Quy tắc:** không invalidate trước commit nếu loader có thể đọc snapshot cũ và publish lại.

### 2.1. Cách sửa tối thiểu: sau commit mới invalidate

Trong Spring có thể dùng transaction synchronization hoặc event listener phase AFTER_COMMIT để chạy invalidation sau khi transaction commit thành công.

```java
@Transactional
public Product updatePrice(String sku, long newPrice) {
    Product updated = repository.updatePrice(sku, newPrice);

    TransactionSynchronizationManager.registerSynchronization(
        new TransactionSynchronization() {
            @Override
            public void afterCommit() {
                cache.evict(sku);
            }
        });

    return updated;
}
```

Cách này loại bỏ cửa sổ “invalidate trước commit”, nhưng **chưa giải quyết process crash sau commit và trước callback**. Callback trong bộ nhớ không phải durable event.

### 2.2. Callback sau commit không phải transactional outbox

Một process có thể:

1. Commit database thành công.
2. OS/container kill process ngay sau commit.
3. Callback chưa chạy.
4. Cache vẫn giữ version cũ cho đến TTL hoặc lần invalidation khác.

Nếu freshness SLA chấp nhận TTL làm fallback và xác suất crash đủ thấp, callback có thể là một best-effort optimization. Nếu event không được phép mất, cần ghi ý định phát event ngay trong transaction nguồn.

## 3. Failure window khi publish trước hoặc sau commit

Ba thứ tự thường gặp:

| Thứ tự | Failure | Hậu quả |
| --- | --- | --- |
| Invalidate trước DB commit | Transaction rollback sau khi cache đã xóa | Cache miss không cần thiết; loader có thể nạp dữ liệu cũ |
| Publish event trước DB commit | Consumer invalidate rồi reload khi DB chưa commit | Cache có thể được refill bằng old snapshot |
| DB commit rồi publish riêng | Process crash giữa hai bước | Update đã commit nhưng event bị mất |

### 3.1. Publish trước commit

Nếu consumer nhận event quá sớm, nó có thể xóa cache và ngay lập tức một reader nạp lại dữ liệu cũ. Event cần đại diện cho một thay đổi **đã commit**, không phải một ý định có thể rollback.

### 3.2. Publish sau commit bằng hai lệnh độc lập

Đoạn code:

```java
@Transactional
public Product update(Product input) {
    Product saved = repository.save(input);
    return saved;
}

// Sau method:
publisher.publishEvent(new ProductChanged(saved.getId()));
```

Vẫn có khoảng trống giữa commit và publish. Nếu publish là một thao tác mạng sau commit, lỗi mạng/process crash khiến event không được giao. Retry ở HTTP client có thể lặp update, nhưng không khôi phục event nếu không có durable record.

### 3.3. Không có transaction phân tán miễn phí

Đặt DB và Redis/broker vào cùng method Java không khiến chúng trở thành một transaction nguyên tử. Distributed transaction/2PC có trade-off và yêu cầu hỗ trợ từ mọi participant; phần lớn cache invalidation dùng outbox + eventual delivery thay vì cố commit database và cache trong cùng một atomic transaction.

## 4. Transactional outbox: ghi dữ liệu và ý định phát event cùng commit

**Transactional outbox** lưu event cần phát vào một bảng outbox trong cùng database transaction với thay đổi nguồn.

```mermaid
flowchart TD
    A[Application command] --> B[Begin DB transaction]
    B --> C[Update source row]
    C --> D[Insert outbox event]
    D --> E{Commit}
    E -->|Rollback| F[Neither source update nor event row exists]
    E -->|Commit| G[Source update and outbox row durable]
    G --> H[Outbox relay]
    H --> I[Message broker]
    I --> J[Invalidation consumers]
```

Tính chất quan trọng: database commit hoặc rollback **cả source mutation lẫn outbox row**. Relay có thể chạy sau đó, retry nhiều lần mà không làm mất ý định phát event.

### 4.1. Schema outbox tối thiểu

```sql
CREATE TABLE outbox_event (
    event_id          UUID PRIMARY KEY,
    aggregate_type    VARCHAR(100) NOT NULL,
    aggregate_id      VARCHAR(200) NOT NULL,
    event_type        VARCHAR(150) NOT NULL,
    event_version     INTEGER NOT NULL,
    source_version    BIGINT NOT NULL,
    payload           JSONB NOT NULL,
    occurred_at       TIMESTAMPTZ NOT NULL,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    published_at      TIMESTAMPTZ,
    attempts          INTEGER NOT NULL DEFAULT 0,
    next_attempt_at   TIMESTAMPTZ,
    last_error_code   VARCHAR(100)
);

CREATE INDEX idx_outbox_pending
    ON outbox_event (created_at, event_id)
    WHERE published_at IS NULL;
```

Đây là schema khởi điểm. Production có thể thêm lease owner/expiry, partition, trace ID, tenant scope, retry state, dead-letter state và retention metadata. Không lưu secrets, access tokens hoặc payload nhạy cảm nếu event chỉ cần identifiers/version để invalidate.

### 4.2. Vì sao sourceVersion phải được tạo trong transaction?

Event phải mô tả đúng phiên bản source vừa commit. Nếu version được lấy trước update hoặc tăng ở transaction khác, event có thể không khớp state nguồn.

Có thể dùng:

- Domain generation được tăng trong cùng transaction.
- Database sequence/version row được cập nhật cùng mutation.
- JPA optimistic locking `@Version` nếu semantics phù hợp, nhưng cần bảo đảm giá trị version đã được flush trước khi ghi payload event.
- Một aggregate revision riêng, nếu version DB không phản ánh mọi thay đổi ảnh hưởng cache.

### 4.3. Không đưa full object vào event nếu chỉ cần invalidate

Một event tối thiểu có thể chứa:

```json
{
  "eventId": "4c3f7c10-6d5d-4a3b-8e75-61e9d1a0d9c0",
  "eventType": "ProductChanged",
  "eventVersion": 1,
  "aggregateType": "Product",
  "aggregateId": "SKU123",
  "tenantId": "t1",
  "sourceVersion": 42,
  "occurredAt": "2026-12-05T04:30:00Z"
}
```

Consumer dùng aggregate ID và version để invalidate hoặc advance generation. Nếu event chứa full snapshot, phải có schema compatibility, privacy, ordering và validation; consumer không được tin payload cũ hơn version hiện tại.
## 5. Ghi source mutation và outbox row trong cùng transaction

Ví dụ một command đổi giá product và tăng cache revision. Bảng product và outbox phải nằm trong cùng database transaction.

### 5.1. Command service

```java
import java.time.Clock;
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ProductCommandService {
    private final ProductRepository products;
    private final OutboxRepository outbox;
    private final Clock clock;

    public ProductCommandService(
            ProductRepository products,
            OutboxRepository outbox,
            Clock clock) {
        this.products = products;
        this.outbox = outbox;
        this.clock = clock;
    }

    @Transactional
    public Product changePrice(
            String tenantId, String sku, long newPriceMinor) {

        Product product = products.findForUpdate(tenantId, sku)
                .orElseThrow(ProductNotFoundException::new);

        product.changePrice(newPriceMinor);
        long revision = product.advanceCacheRevision();

        OutboxEvent event = OutboxEvent.pending(
                UUID.randomUUID(),
                "Product",
                tenantId + ":" + sku,
                "ProductChanged",
                1,
                revision,
                clock.instant(),
                ProductChangedPayload.invalidateOnly(
                        tenantId, sku, revision));

        outbox.save(event);
        return product;
    }
}
```

Các repository phải tham gia cùng Spring transaction. Nếu outbox nằm ở database khác hoặc được ghi bằng một client không join transaction, atomicity không còn đúng. Không publish message trực tiếp trong method này.

### 5.2. Vì sao tăng revision trong cùng transaction?

Giả sử product revision 41. Transaction cập nhật giá và tăng revision lên 42. Nếu rollback, cả price và revision rollback. Outbox row revision 42 cũng rollback. Nếu commit, cả ba cùng trở nên visible.

Dùng một revision nghiệp vụ rõ ràng thường dễ hiểu hơn phụ thuộc vào timing của JPA `@Version`. Nếu dùng optimistic version, cần biết thời điểm provider cập nhật version (thường ở flush) và lấy đúng giá trị đã được persist. Có thể flush trước khi tạo event payload, nhưng flush vẫn chưa phải commit; outbox row tiếp tục nằm trong cùng transaction.

### 5.3. Event chỉ nên chứa thông tin cần thiết

Nếu consumer chỉ cần xóa cache, event nên mang:

- Event ID duy nhất.
- Aggregate type/ID và tenant scope.
- Revision/generation.
- Event schema version.
- Timestamp/trace metadata.

Không cần gửi toàn bộ entity, email, địa chỉ hoặc thông tin cá nhân. Nếu consumer cần snapshot để update cache, payload phải có contract version, source version và validation chặt chẽ.

### 5.4. Transaction rollback

Nếu exception xảy ra trước commit và transaction rollback:

- Source row không đổi.
- Cache revision không đổi.
- Outbox row không tồn tại.
- Relay không có event để publish.

Không phát invalidation event cho thay đổi chưa commit. Nếu business có side effects độc lập không rollback (ví dụ gọi external API), chúng cần workflow/outbox riêng; không coi chúng là một phần tự động của database transaction.

## 6. Outbox relay: giao event bền vững và chấp nhận duplicate

Relay là worker đọc các outbox rows chưa publish và gửi tới broker. Cách triển khai có thể polling hoặc CDC; cả hai cần xác định retry, ordering và retention.

### 6.1. State machine đơn giản

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> CLAIMED: relay claims row
    CLAIMED --> PUBLISHED: broker acknowledges
    CLAIMED --> PENDING: lease expires / retry
    CLAIMED --> DEAD: attempts exhausted
    PUBLISHED --> ARCHIVED: retention cleanup
```

Nếu publish thành công nhưng relay crash trước khi đánh dấu PUBLISHED, event sẽ được gửi lại. Đây là **at-least-once delivery**. Consumer phải idempotent; không hứa exactly-once chỉ vì event có UUID.

### 6.2. Claim rows an toàn với nhiều relay workers

Với PostgreSQL, relay có thể dùng transaction ngắn để claim rows theo batch, ví dụ `FOR UPDATE SKIP LOCKED`, ghi lease owner/expiry rồi commit. Sau đó publish ra broker ngoài transaction DB; không giữ row lock trong lúc chờ network.

Pseudo SQL:

```sql
BEGIN;

SELECT event_id
FROM outbox_event
WHERE published_at IS NULL
  AND (next_attempt_at IS NULL OR next_attempt_at <= now())
  AND (lease_until IS NULL OR lease_until < now())
ORDER BY created_at, event_id
FOR UPDATE SKIP LOCKED
LIMIT 100;

-- Update selected rows with lease_owner and lease_until.

COMMIT;
```

Đây là phác thảo; câu UPDATE thực tế cần chọn đúng rows vừa claim (CTE/RETURNING thường tiện). Lease phải dài hơn publish timeout hợp lý, có owner token và có thể gia hạn. Relay không được để một worker cũ mark thành công lease của worker mới.

### 6.3. Publish rồi mark delivered

```java
public void deliver(ClaimedOutboxEvent claimed) {
    try {
        broker.publish(
                claimed.eventType(),
                claimed.aggregateKey(),
                claimed.eventId().toString(),
                claimed.payload());

        outbox.markPublished(
                claimed.eventId(), claimed.leaseOwner(), clock.instant());

    } catch (TransientBrokerException ex) {
        outbox.scheduleRetry(
                claimed.eventId(),
                claimed.leaseOwner(),
                retryPolicy.nextAttempt(claimed.attempts()),
                safeErrorCode(ex));
    }
}
```

Không log payload nhạy cảm. Việc mark published phải condition theo event ID + lease owner hiện tại. Nếu broker ack rồi process crash trước mark, event được gửi lại; consumer dedupe theo event ID hoặc idempotent theo revision.

### 6.4. Retry và poison events

- Retry transient errors với exponential backoff + jitter.
- Có max attempts hoặc max age theo policy.
- Không retry busy-loop.
- Lỗi schema/invalid payload cần quarantine/dead-letter và alert.
- Giữ event chưa xử lý để replay sau khi sửa consumer.
- Không xóa event chỉ vì quá cũ nếu chưa có quyết định recovery rõ.
- Dọn published rows theo retention và audit requirements.

### 6.5. Ordering theo aggregate

Nhiều relay workers có thể publish hai events của cùng product theo thứ tự khác nhau. Nếu event g42 và g43 có thể đến đảo thứ tự, consumer phải dùng monotonic revision/generation (max) và không apply snapshot cũ. Nếu consumer cần xử lý delta phụ thuộc thứ tự, partition broker theo aggregate key hoặc serialize processing per aggregate.

## 7. Consumer idempotent và generation monotonic

Consumer có thể nhận lại cùng event nhiều lần. Invalidation phải an toàn khi lặp.

### 7.1. Invalidate theo aggregate

```text
ProductChanged(tenant=t1, sku=SKU123, revision=42)
  -> invalidate product detail key
  -> invalidate product projections that depend on price
  -> advance product revision watermark to max(current, 42)
```

Một event giá có thể ảnh hưởng:
- Product detail.
- Product list/filter.
- Search result membership/count/facets.
- Promotion summary.
- Tenant-specific read models.

Không chỉ xóa một key nếu derived caches phụ thuộc cùng dữ liệu. Dùng dependency map, query generation hoặc namespace version phù hợp.

### 7.2. Consumer xử lý duplicate

```java
public void onProductChanged(ProductChanged event) {
    inbox.recordIfAbsent(event.eventId());

    revisionStore.advanceToAtLeast(
            event.tenantId(),
            event.sku(),
            event.sourceVersion());

    localL1.invalidateProduct(
            event.tenantId(), event.sku());

    redisCache.invalidateOlderProductVersions(
            event.tenantId(), event.sku(),
            event.sourceVersion());
}
```

Đây là pseudocode; `inbox.recordIfAbsent` cần được thiết kế đúng transaction/side-effect boundary. Nếu inbox row commit trước Redis invalidation rồi process crash, retry event có thể bị dedupe nhầm và bỏ mất Redis operation. Có hai cách:

- Mỗi side effect phải tự idempotent và được retry/reconcile; inbox chỉ đánh dấu hoàn tất sau khi các bước cần thiết đã được xác nhận.
- Ghi consumer-side outbox/work item trong transaction với inbox, rồi worker riêng retry Redis/L1 broadcast.

Không đánh dấu event hoàn tất trước khi durable side effects đã được ghi nhận.

### 7.3. Atomic max cho watermark

Watermark chỉ được tiến về phía trước:

```text
currentRevision = 43
incoming event revision = 42
newRevision = max(43, 42) = 43

currentRevision = 43
incoming event revision = 44
newRevision = max(43, 44) = 44
```

Redis có thể dùng Lua script/atomic primitive hoặc một store hỗ trợ compare-and-set để update max. Tránh GET rồi SET riêng rẽ vì hai consumers đồng thời có thể làm mất update lớn hơn.

### 7.4. Dedupe và monotonic version giải quyết hai việc khác nhau

- Event ID dedupe giảm việc xử lý cùng một message nhiều lần.
- Revision/generation monotonic chống event khác ID nhưng cũ đến sau.
- Invalidation idempotent cho phép retry.
- Reconciliation phát hiện những side effects bị mất dù event đã được ack.

Cần cả bốn khi có nhiều pods và cache tiers.
## 8. Phối hợp Redis L2 và Caffeine L1 trên nhiều pods

Redis invalidation không tự xóa Caffeine local cache của mọi JVM. Một event consumer chạy ở một pod cũng không tự động làm các pods còn lại biết thay đổi.

### 8.1. Phân biệt fan-out và competing consumers

Nếu 10 pods cùng tham gia **một consumer group** theo semantics phân phối message, mỗi event thường chỉ được giao cho một consumer trong group. Đây là competing-consumer pattern, không phải broadcast tới 10 local caches.

Để invalidation tới mọi L1, cần chọn một chiến lược rõ:

- Mỗi application instance có subscription/group riêng nhận toàn bộ invalidation events.
- Một invalidation service nhận event durable rồi broadcast tới từng instance.
- Dùng pub/sub cho tín hiệu nhanh kết hợp durable replay/reconciliation để khôi phục event bị lỡ.
- Định kỳ so sánh generation/watermark authoritative để phát hiện pod lệch.

Không coi Redis Pub/Sub ephemeral là durable delivery. Nếu pod disconnect, message có thể mất; TTL chỉ là fallback khi SLA cho phép.

### 8.2. Luồng invalidation nhiều tầng

```mermaid
sequenceDiagram
    participant DB as Source DB + Outbox
    participant R as Outbox Relay
    participant B as Durable Broker
    participant C as Consumer
    participant L2 as Redis L2
    participant P1 as Pod A Caffeine
    participant P2 as Pod B Caffeine
    DB->>R: Committed outbox row
    R->>B: Publish event
    B->>C: Deliver event
    C->>L2: Advance watermark / invalidate
    C-->>P1: Broadcast invalidation
    C-->>P2: Broadcast invalidation
    Note over P1,P2: Each pod invalidates matching L1 entries
```

### 8.3. Không invalidate toàn bộ cache nếu không cần

Nếu event có aggregate ID và tenant:

- Invalidate product detail keys tương ứng.
- Invalidate projections phụ thuộc fields đã đổi.
- Advance query generation nếu search/list membership có thể thay đổi.
- Không xóa reference caches không liên quan.
- Tránh full-cache clear trên mỗi event vì tạo cold-start storm.

Nếu không biết dependency chính xác, versioned namespace hoặc query-generation có thể đơn giản hơn một danh sách DEL thủ công dễ bỏ sót.

### 8.4. Reconciliation khi pod lỡ event

Mỗi pod có thể lưu generation watermark cuối cùng đã xử lý. Reconciliation định kỳ so với authoritative generation:

- Nếu local thấp hơn, advance lên version mới.
- Invalidate entries namespace cũ.
- Ghi metric gap và age.
- Không hạ watermark khi nhận event cũ.
- Nếu không thể đọc authority khi reconcile, giữ trạng thái không chắc chắn và áp dụng fallback theo freshness policy.

Reconciliation không thay durable event delivery cho latency thấp; nó là lớp sửa chữa khi có gap.

## 9. Ngăn stale loader ghi lại value cũ sau invalidation

Xóa key không ngăn một loader đang chạy ghi lại value cũ sau đó.

```mermaid
sequenceDiagram
    participant A as Loader A
    participant DB as Source
    participant W as Writer
    participant C as Cache
    A->>DB: Read product revision 41
    DB-->>A: Snapshot v41
    Note over A: Loader A pauses
    W->>DB: Commit revision 42 + outbox
    W->>C: Invalidate and advance watermark 42
    A->>C: SET snapshot v41
    Note over C: Unconditional SET may resurrect stale data
```

### 9.1. Versioned key

Một lựa chọn là đưa revision vào key:

```text
product:k2:tenant:t1:SKU123:rev41
product:k2:tenant:t1:SKU123:rev42
```

Request đã quan sát revision 42 chỉ lookup key revision 42. Loader cũ có thể hoàn tất và ghi key revision 41, nhưng key đó không còn được request mới chọn. Cần TTL cleanup để thu hồi old keys.

### 9.2. Recheck trước khi trả response

Một reader bắt đầu ở revision 41, load cache/source, rồi trước khi trả kết quả đọc lại current revision. Nếu revision đã thành 42, reader phải retry có giới hạn hoặc trả controlled retry. Điều này giảm stale response trong race nhưng chỉ mạnh bằng độ tin cậy/consistency của revision provider.

### 9.3. Compare-and-publish với watermark

Nếu dùng một key cố định, cache writer cần atomic rule:

```text
publish(value.version):
  currentMinimum = watermark(aggregate)

  if value.version < currentMinimum:
      reject stale publish
  else:
      store value and bounded TTL
```

Kiểm tra watermark và SET phải atomic (ví dụ Redis Lua script hoặc transaction/compare-and-set tại store phù hợp). GET watermark rồi SET riêng hai lệnh vẫn có race: writer mới có thể advance watermark giữa hai lệnh.

### 9.4. Invalidation DEL và fencing có mục đích khác nhau

- DEL làm cache entry biến mất ở thời điểm thao tác.
- Watermark ngăn version thấp hơn được publish/serve sau đó.
- Versioned key làm reader mới chọn namespace mới.
- Post-load recheck ngăn request cũ trả snapshot đã bị vượt version.
- TTL thu hồi dữ liệu cũ và giới hạn memory.

Cần chọn đủ các cơ chế theo consistency contract; không coi DEL một lần là bảo đảm không stale.

## 10. Spring transaction lifecycle và event listener

Spring cung cấp các hook thuận tiện nhưng phải hiểu durability.

### 10.1. TransactionalEventListener AFTER_COMMIT

```java
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
public class LocalCacheInvalidationListener {
    private final LocalProductCache cache;

    public LocalCacheInvalidationListener(LocalProductCache cache) {
        this.cache = cache;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void onProductChanged(ProductChanged event) {
        cache.invalidate(event.tenantId(), event.sku());
    }
}
```

Command có thể publish Spring application event trong transaction; listener chỉ chạy sau commit thành công. Nếu rollback, listener phase AFTER_COMMIT không chạy.

Tuy nhiên listener vẫn chạy trong cùng process. Process crash sau DB commit trước listener execution vẫn làm mất local invalidation. Vì vậy, listener này phù hợp **best-effort local fast path**, còn outbox là durable source cho distributed delivery.

### 10.2. Tránh ghi DB trong callback sau commit bằng transaction cũ

Sau commit, transaction đã hoàn tất; các thao tác ghi DB tiếp theo cần transaction mới rõ ràng (ví dụ service khác với REQUIRES_NEW) nếu thực sự cần. Outbox row nên được ghi trước commit, không đợi callback mới ghi.

### 10.3. Không publish broker đồng bộ trong transaction nguồn

Giữ transaction DB mở trong lúc chờ broker:

- Tăng lock duration và connection occupancy.
- Broker timeout có thể làm transaction dài.
- Broker đã publish nhưng DB rollback tạo event giả.
- Retry có thể duplicate.

Outbox tách commit nguồn khỏi network publish, đồng thời giữ event intent bền vững.

## 11. Eventual consistency và read-your-writes

Transactional outbox bảo đảm event intent không mất khi source transaction commit, nhưng relay/consumer chạy bất đồng bộ. Do đó **outbox không tự tạo strict immediate invalidation**.

### 11.1. Eventual consistency

Sau commit:

1. Outbox row đã durable.
2. Relay publish sau một khoảng trễ.
3. Consumer xử lý và invalidates Redis/L1.
4. Các reads tiếp theo chuyển sang source snapshot mới.

Trong khoảng commit→consumer, cache có thể stale. Freshness SLA phải bao gồm outbox relay lag, broker lag, consumer lag và L1 fan-out/reconciliation.

### 11.2. Read-your-writes

Nếu người vừa cập nhật cần thấy thay đổi ngay:

- Trả representation đã commit từ command response.
- Mang revision mới trong response/token.
- Read tiếp theo kèm minimumRevision; nếu cache chưa đạt, bypass hoặc đọc nguồn authoritative.
- Hoặc chờ invalidation barrier được xác nhận theo phạm vi cần thiết.

Không bắt người dùng chờ toàn bộ cache fleet nếu business chỉ cần read-your-writes của chính họ; chọn contract phù hợp.

### 11.3. Strict freshness hoặc revoke

Nếu business yêu cầu mọi reader không bao giờ thấy version cũ sau một commit/revoke point, asynchronous outbox alone không đủ. Cần một protocol đồng bộ hơn, ví dụ:

- Authoritative version check/read barrier trên mỗi read.
- Writer chờ acknowledgement từ tất cả relevant read paths (khó khi fleet thay đổi).
- Bypass cache cho reads cần consistency mạnh.
- Strongly consistent source/read model.

TTL ngắn làm stale window nhỏ hơn nhưng không bằng zero.

### 11.4. Freshness budget tổng hợp

```text
Maximum stale window includes:
  outbox polling/CDC lag
  + broker delivery lag
  + consumer processing lag
  + L1 fan-out lag
  + any missed-event recovery interval
```

Đặt alert khi từng thành phần hoặc tổng invalidation lag tiến gần freshness SLA. Đừng chỉ đo thời gian xử lý handler.
## 12. Kiểm thử transaction boundary và outbox

Test phải chứng minh source mutation và outbox row cùng commit/rollback. Mock repository không chứng minh database transaction semantics.

### 12.1. Test rollback không tạo event

Với Spring integration test, dùng TransactionTemplate hoặc một transaction service thật:

```java
@Test
void rollbackRemovesBothSourceChangeAndOutboxRow() {
    assertThrows(RuntimeException.class, () ->
        transactionTemplate.executeWithoutResult(status -> {
            productService.changePriceInsideTransaction(
                    "t1", "SKU123", 1_200_000);
            throw new RuntimeException("force rollback");
        }));

    assertEquals(900_000,
            productRepository.findPrice("t1", "SKU123"));
    assertEquals(0,
            outboxRepository.countPendingFor("SKU123"));
}
```

Đây là pseudocode test; các repositories phải đọc cùng database đã commit, ngoài transaction test wrapper. Nếu test framework tự rollback toàn test, hãy kiểm tra rõ transaction boundary thay vì nhầm trạng thái uncommitted với commit.

### 12.2. Test commit tạo cả hai

```java
@Test
void commitPersistsSourceAndOutboxTogether() {
    transactionTemplate.executeWithoutResult(status ->
        productService.changePriceInsideTransaction(
                "t1", "SKU123", 1_200_000));

    assertEquals(1_200_000,
            productRepository.findPrice("t1", "SKU123"));

    OutboxEvent event =
            outboxRepository.findLatestFor("SKU123");

    assertNotNull(event);
    assertEquals(42, event.sourceVersion());
    assertEquals("ProductChanged", event.eventType());
}
```

Giá trị revision 42 là fixture minh họa. Trong test thật, assert event version khớp revision được commit, không hardcode nếu fixture version khác.

### 12.3. Test callback AFTER_COMMIT không chạy khi rollback

Nếu có local fast-path listener:
- Publish application event trong transaction.
- Force rollback.
- Assert listener chưa invalidate.
- Commit transaction khác.
- Assert listener chạy sau commit.
- Thêm test crash/restart simulation để chứng minh listener không durable; outbox relay vẫn phải giao event sau restart.

### 12.4. Test publish thành công nhưng mark-published thất bại

Mô phỏng:
1. Broker nhận event ID e1.
2. Relay crash trước khi outbox row được mark published.
3. Relay restart và publish e1 lần nữa.
4. Consumer chỉ tạo một effective invalidation/version transition.

Kỳ vọng là **duplicate delivery được chấp nhận**. Đừng test kỳ vọng message broker chỉ nhận đúng một lần khi không có atomic transaction chung giữa database và broker.

## 13. Kiểm thử consumer idempotency, ordering và race

### 13.1. Duplicate event

Gửi cùng event ID hai lần. Kết quả:
- Watermark không đổi sau lần hai.
- Invalidation lặp không gây lỗi.
- Không phát sinh source load vô hạn.
- Consumer không đánh dấu complete trước khi durable side effects hoàn tất.

### 13.2. Out-of-order event

Gửi revision 43 trước revision 42:

```text
Initial watermark = 41
Receive revision 43 -> watermark = 43
Receive revision 42 -> watermark stays 43
```

Assert cả Redis watermark và local pod state không lùi. Nếu event mang delta không thể áp dụng ngoài thứ tự, broker partitioning hoặc per-aggregate serialization là bắt buộc; phép max chỉ phù hợp với event semantics có version monotonic.

### 13.3. Stale loader race

Dùng CountDownLatch để ép thứ tự:

1. Loader A đọc source revision 41 và tạm dừng.
2. Writer commit revision 42 và ghi outbox.
3. Consumer advance watermark 42.
4. Loader A tiếp tục publish revision 41.
5. Atomic compare-and-publish phải reject v41.
6. Reader sau đó chỉ trả v42 hoặc controlled retry.

Test phải chạy lặp nhiều lần và assert response cuối, không chỉ assert Redis key đã DEL.

### 13.4. Multi-pod L1 fan-out

Dựng hai application contexts/cache instances độc lập:
- Cả hai warm cùng key revision 41.
- Event revision 42 được phát.
- Cả hai L1 phải invalidated hoặc chuyển sang namespace mới trong SLA.
- Ngắt một pod khỏi broadcast, phát event rồi reconnect.
- Durable replay/reconciliation phải phát hiện và sửa watermark lệch.

Nếu chỉ test một Caffeine instance, chưa chứng minh invalidation toàn fleet.

## 14. Ma trận lỗi end-to-end

| Điểm lỗi | Trạng thái nguồn/outbox | Hành vi cần có |
| --- | --- | --- |
| DB transaction rollback | Source và outbox rollback | Không phát event |
| Commit thành công | Source + outbox durable | Relay sẽ xử lý |
| Relay không kết nối broker | Outbox pending | Retry/backoff |
| Broker ack, relay crash trước mark | Event có thể gửi lại | Consumer idempotent |
| Consumer crash trước side effect | Message chưa ack/retry | Retry an toàn |
| Consumer side effect xong, ack lỗi | Duplicate delivery | Idempotent |
| Redis invalidation timeout | Event chưa complete hoặc có work item | Retry/reconcile |
| Một pod mất broadcast | L1 còn cũ | Replay/reconcile/version check |
| Event cũ đến sau | Watermark đã cao hơn | Không hạ version |
| Old loader publish muộn | Source revision thấp | Fencing reject |
| Poison event/schema mới | Consumer không hiểu | Quarantine/DLQ + alert |
| Outbox backlog tăng | Event lag tăng | Scale relay/repair broker |
| Redis down | L2 không sẵn sàng | Bounded fallback, không dồn tải nguồn |
| Source down | Không thể refill | Stale chỉ trong grace window |
| Full cache clear | Nhiều MISS đồng thời | Bulkhead/prewarm có kiểm soát |

## 15. Observability và SLO cho invalidation

Hit rate không cho biết cache đã nhận invalidation sau commit nhanh đến đâu. Cần đo cả outbox pipeline.

### 15.1. Metrics

| Metric | Ý nghĩa |
| --- | --- |
| `outbox_pending_events` | Số event chưa publish |
| `outbox_oldest_pending_age_seconds` | Tuổi event pending lâu nhất |
| `outbox_publish_attempts_total` | Số lần relay thử publish |
| `outbox_publish_failures_total` | Broker/network failures |
| `outbox_publish_latency_seconds` | Commit/outbox creation đến broker ack |
| `consumer_lag_seconds` | Broker event đến consumer |
| `cache_invalidation_lag_seconds` | Source commit đến cache invalidation |
| `cache_invalidation_duplicates_total` | Duplicate events |
| `cache_invalidation_out_of_order_total` | Events có revision thấp hơn watermark |
| `cache_stale_publish_rejected_total` | Loader bị fencing reject |
| `cache_stale_served_total` | Stale responses được phục vụ trong grace |
| `cache_origin_load_total` | Source loads sau MISS/error |

Tên metric là ví dụ. Tránh labels có event ID, SKU, tenant ID hoặc raw key cardinality cao. Có thể log correlation IDs trong structured logs có retention/access controls, không đưa chúng vào metric labels.

### 15.2. Invalidation lag là metric freshness trọng yếu

Định nghĩa:

```text
invalidation_lag =
  cache_invalidation_applied_at
  - source_transaction_committed_at
```

Đo p50/p95/p99 và maximum age. Nếu event chưa được apply, dùng oldest pending/consumer lag để phát hiện; không chỉ ghi histogram cho events đã thành công vì sẽ bỏ qua backlog đang tăng.

### 15.3. Ví dụ SLO minh họa

```text
99% committed catalog changes invalidated across all serving pods
within 10 seconds

No cache response below the observed minimum revision
after a reader has acknowledged that revision

Outbox oldest pending age < 30 seconds
```

Các ngưỡng là ví dụ. Nếu business yêu cầu 1 giây hoặc strict revoke, asynchronous outbox may not suffice; cần protocol đọc/ghi đồng bộ mạnh hơn.

### 15.4. Alert theo triệu chứng và nguyên nhân

- Oldest outbox age tăng: relay bị nghẽn hoặc broker lỗi.
- Publish failures tăng: broker/network/auth.
- Consumer lag tăng: consumer throughput hoặc poison event.
- Invalidation lag tăng nhưng broker lag thấp: Redis/L1 fan-out chậm.
- Stale publish rejected tăng: loader chậm, source replica lag hoặc race.
- Stale served tăng: outage fallback đang được sử dụng; kiểm tra hard deadline/grace.
- Duplicate tăng đột biến: relay ack/lease/consumer restart.
## 16. Runbook khi invalidation sau commit gặp sự cố

### 16.1. Outbox backlog tăng liên tục

1. Xem số pending rows và tuổi event lâu nhất.
2. Kiểm tra relay health, lease hết hạn, worker concurrency.
3. Kiểm tra broker availability, auth, quota và publish latency.
4. Phân loại transient errors với poison/schema errors.
5. Tăng relay throughput có giới hạn; không mở batch vô hạn.
6. Kiểm tra index và query plan của pending scan.
7. Xác nhận event per aggregate không bị publish sai thứ tự nếu delta yêu cầu ordering.
8. Giữ rows chưa publish; không xóa để làm dashboard đẹp.
9. Sau recovery, theo dõi consumer lag và invalidation lag đến khi backlog về ngưỡng.

### 16.2. Consumer xử lý event nhưng một pod vẫn stale

1. Xác định pod/instance và generation watermark nó đã quan sát.
2. Kiểm tra broadcast subscription, consumer group semantics và disconnect window.
3. Xem event ID/revision đã được consumer ack chưa.
4. Kiểm tra local invalidation metrics và lỗi handler.
5. Chạy reconciliation từ authoritative generation.
6. Invalidate đúng namespace/key trên pod bị lệch.
7. Nếu strict freshness bị vi phạm, bật bypass/authoritative read cho affected path theo incident policy.
8. Không xóa toàn bộ Redis hoặc toàn bộ L1 fleet nếu targeted repair đủ.

### 16.3. Cache stale sau khi consumer đã invalidate

1. Kiểm tra old loader còn in-flight hay không.
2. So sourceVersion của cache value với watermark.
3. Kiểm tra publish path có atomic fencing hay chỉ DEL rồi SET.
4. Xác nhận reader recheck generation trước khi trả.
5. Reject old value và reload có origin budget.
6. Thêm regression test ép loader cũ hoàn tất sau event mới.
7. Theo dõi stale publish rejected và stale served sau fix.

### 16.4. Broker hoặc Redis outage

- Outbox rows tiếp tục tích lũy bền vững trong database.
- Alert theo oldest pending age trước khi freshness SLA bị vượt.
- Giữ write path khả dụng nếu outbox insert vẫn nằm trong source transaction và DB đủ capacity.
- Giới hạn outbox growth/retention để tránh đầy storage.
- Redis error không được giả thành cache MISS vô hạn.
- Dùng Caffeine local chỉ khi version/freshness policy cho phép; không coi L1 stale là an toàn mặc định.
- Sau recovery, replay theo thứ tự/version semantics và giới hạn consumer throughput.
- Theo dõi origin load để tránh stampede khi cache được refill.

### 16.5. Dead-letter và replay

- DLQ phải giữ event ID, aggregate key, sourceVersion, schema version và safe error code.
- Không sửa payload lịch sử tùy tiện; nếu schema consumer đổi, hỗ trợ compatibility hoặc transform có version.
- Replay phải idempotent và monotonic.
- Trước replay, kiểm tra event có còn relevant hay source đã vượt revision.
- Với invalidation event cũ, apply watermark bằng max thường an toàn; với delta event, phải kiểm tra ordering/sequence gap.
- Ghi audit ai khởi động replay và kết quả.

## 17. Tình huống tổng hợp: cập nhật product và invalidate cache

Một dịch vụ catalog chạy 8 pods. Mỗi pod có Caffeine L1; Redis là L2; PostgreSQL là source. Product SKU123 hiện ở revision 41. Một admin đổi giá và trạng thái active.

### 17.1. Các con số giả định

```text
Write transactions:             80/s peak
Read requests:                4,000/s peak
Caffeine local hit:              88%
Redis hit on L1 misses:           90%
Freshness target:                10 seconds
Outbox relay batch:               100 events
Consumer replicas:                 4
```

Đây là dữ liệu để phân tích, không phải benchmark hay cấu hình production.

### 17.2. Thiết kế đề xuất

- Product row cập nhật giá, active flag và cache revision 42 trong transaction.
- Outbox row ProductChanged revision 42 được insert trong cùng transaction.
- Transaction commit làm source và event intent durable cùng lúc.
- Relay claim pending row, publish broker message với aggregate key SKU123.
- Consumer advance watermark tối thiểu lên 42 bằng atomic max.
- Redis/L2 invalidates old projection hoặc chuyển sang key revision 42.
- Mỗi pod nhận broadcast/replay và invalidate L1 tương ứng.
- Readers đã quan sát revision 42 chỉ được trả snapshot revision 42 trở lên.
- Search/query caches advance generation nếu product active/price làm đổi membership/count.
- Relay/consumer lag và L1 fan-out phải nằm trong freshness budget 10 giây.

### 17.3. Các điểm cần tranh luận

1. Nếu database commit thành công nhưng broker down, write API có trả success không?
2. Outbox row có được ghi cùng transaction với product không?
3. Nếu relay publish thành công nhưng crash trước mark, duplicate được xử lý ra sao?
4. Nếu consumer group dùng chung khiến chỉ một pod nhận event, L1 các pod khác được invalidated thế nào?
5. Nếu loader đọc revision 41 trước update rồi publish sau event revision 42, fencing nằm ở đâu?
6. Nếu request của admin cần read-your-writes, có cần chờ cả fleet invalidation không?
7. Nếu freshness target 10 giây bị vượt, hệ thống alert/bypass ra sao?
8. Nếu event payload schema v1 được phát trước deployment consumer v2, compatibility được xử lý thế nào?

### 17.4. Một phương án trả lời

1. Có thể trả success khi source + outbox đã commit, nếu API contract là eventual consistency và outbox pipeline được giám sát. Nếu business yêu cầu cache fleet đã đổi trước khi báo thành công, cần synchronous barrier riêng; không suy ra điều đó từ outbox.
2. Có. Nếu source và outbox không cùng transaction, crash window vẫn còn.
3. At-least-once là expected; consumer idempotent theo event ID và revision, side effects có retry/reconciliation.
4. Dùng fan-out semantics (per-instance subscription/group hoặc invalidation service) và reconciliation. Một competing-consumer group không broadcast cho tất cả pods.
5. Atomic compare-and-publish/version watermark, versioned key và post-load generation recheck.
6. Không nhất thiết. Có thể trả committed representation hoặc yêu cầu minimumRevision trên read của writer; read path bypass cache nếu cache chưa đạt revision.
7. Alert theo oldest outbox age/consumer lag/invalidation lag; controlled bypass/authoritative read theo policy, giữ origin budget.
8. Event có schema version, consumer hỗ trợ backward compatibility; rollout theo expand/contract, DLQ event không hiểu và replay sau khi consumer hỗ trợ.

## 18. Checklist review thiết kế trước production

1. Source mutation và outbox row có thật sự cùng database transaction không?
2. Event chỉ được publish sau commit?
3. Callback AFTER_COMMIT có bị nhầm là durable delivery?
4. Outbox relay có lease/claim an toàn khi nhiều workers?
5. Publish ack rồi mark failure có thể duplicate; consumer có idempotent?
6. Event ID và aggregate revision có tách biệt?
7. Consumer có xử lý event cũ đến sau mà không hạ watermark?
8. Redis watermark update có atomic?
9. Loader cũ có bị fencing trước khi publish?
10. Reader có validate version trước khi trả?
11. Query caches phụ thuộc aggregate có được invalidate/version?
12. Mọi L1 pods có nhận invalidation hoặc reconcile?
13. Consumer group semantics có thực sự broadcast?
14. Outbox backlog, oldest age, broker lag và invalidation lag có metrics?
15. DLQ/replay/retention có owner và runbook?
16. Cache ERROR, source ERROR và MISS được phân biệt?
17. Stale-if-error có hard deadline/grace window?
18. Read-your-writes và strict freshness có contract riêng?
19. Outbox DB storage có quota/index/cleanup?
20. Tests có cover rollback, commit, crash, duplicate, reorder, race và multi-pod?
21. Có canary/rollback khi đổi consumer schema hoặc invalidation path?
22. Có reconciliation khi event bị lỡ hoặc pod restart?
23. Event payload không chứa dữ liệu nhạy cảm không cần thiết?
24. Source load budget có đủ cho replay/cold cache recovery?

## 19. Bài tập tự luyện và đáp án

### 19.1. Câu hỏi

1. Vì sao invalidating trước commit có thể làm cache chứa lại dữ liệu cũ?
2. Callback AFTER_COMMIT giải quyết được failure nào và không giải quyết được failure nào?
3. Vì sao publish event trước commit nguy hiểm?
4. Transactional outbox bảo đảm tính chất nguyên tử nào?
5. Outbox có đảm bảo event chỉ được giao đúng một lần không?
6. Vì sao relay publish xong rồi crash trước khi mark tạo duplicate?
7. Consumer nên dùng event ID hay sourceVersion để dedupe?
8. Vì sao cần cả event ID dedupe lẫn monotonic watermark?
9. Một consumer group dùng chung giữa 8 pods có tự broadcast tới mọi L1 không?
10. Vì sao Redis Pub/Sub không đủ cho durable invalidation?
11. Generation/versioned key ngăn stale loader theo cách nào?
12. Vì sao DEL đơn thuần không chặn loader cũ ghi lại value?
13. Khi nào cần atomic compare-and-publish?
14. Outbox đảm bảo strict immediate consistency không?
15. Làm sao hỗ trợ read-your-writes cho admin?
16. Nếu consumer ghi inbox trước rồi crash trước Redis DEL, phải làm gì?
17. Vì sao query cache có thể cần generation riêng?
18. Metrics nào phản ánh freshness pipeline tốt hơn hit rate?
19. Khi broker down, write transaction nên làm gì?
20. Vì sao replay event cũ cần xem event semantics trước khi apply?

### 19.2. Đáp án ngắn

1. Reader khác thấy MISS trước commit, đọc old committed row và refill old value.
2. Nó chặn callback chạy khi rollback; không chặn process crash sau commit trước callback.
3. Consumer có thể invalidate rồi refill từ DB chưa commit.
4. Source mutation và event intent/outbox row cùng commit hoặc cùng rollback trong một DB transaction.
5. Không. Relay/broker thường at-least-once; consumer phải chịu duplicate.
6. Broker đã nhận nhưng outbox vẫn pending nên relay gửi lại.
7. Event ID nhận diện duplicate message; sourceVersion bảo vệ ordering/freshness. Cần cả hai.
8. Event ID không ngăn một event khác ID nhưng revision thấp đến sau làm lùi state.
9. Không; competing consumers thường chia message giữa các members.
10. Pod disconnect có thể mất message; không có durable replay mặc định.
11. Reader mới chọn namespace revision mới, old loader chỉ ghi namespace cũ; cần reader version check.
12. Loader đã bắt đầu trước DEL có thể SET sau DEL.
13. Khi publish value có thể race với watermark advance và cần atomic check+write.
14. Không; outbox bảo đảm event intent durable, delivery/consumer vẫn bất đồng bộ.
15. Trả committed representation hoặc mang minimumRevision và bypass/read authority khi cache chưa đạt.
16. Không đánh dấu complete sớm; dùng idempotent side effects + retry/reconcile hoặc consumer-side outbox.
17. Product change có thể thay membership/order/count/facets, không chỉ detail value.
18. Outbox oldest age, publish/consumer lag, invalidation lag, stale served/rejected, sourceVersion mismatch.
19. Ghi source và outbox row atomically; nếu DB/outbox commit được thì relay sẽ retry khi broker phục hồi.
20. Invalidation có thể idempotent theo max revision; delta event có thể cần ordering và gap detection.

## Ghi nhớ

**Phối hợp giao dịch nguồn với sự kiện vô hiệu hóa sau commit** đòi hỏi tách rõ commit point, event intent và cache side effects. Invalidate trước commit có thể để reader refill snapshot cũ; callback AFTER_COMMIT tránh lỗi đó nhưng không durable trước process crash. Transactional outbox ghi source mutation và event row trong cùng database transaction, sau đó relay giao at-least-once; consumer phải idempotent, xử lý duplicate/out-of-order và advance version/generation theo chiều tăng. Với Caffeine L1 trên nhiều pods, cần fan-out thật sự hoặc reconciliation; một competing-consumer group không broadcast tới mọi JVM. DEL không ngăn stale loader ghi lại value, nên cần versioned namespace, watermark fencing và post-load recheck. Outbox cung cấp eventual delivery, không tự tạo strict immediate consistency; read-your-writes và revoke cần contract/read barrier riêng. Đo outbox backlog, oldest pending age, broker/consumer lag, invalidation lag, stale publish rejects và stale served; kiểm thử rollback, commit, crash, duplicate, race, pod disconnect và recovery trước production.





