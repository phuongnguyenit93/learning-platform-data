# Giả định xóa cache sau ghi sẽ loại bỏ mọi cuộc đua

> **Module:** DATA_CACHING · **Chương:** Lỗi thiết kế
>
> Một cách triển khai cache-aside quen thuộc là cập nhật database trước, sau đó xóa cache:
>
> `UPDATE database → COMMIT → DELETE cache key`
>
> Cách làm này thường tốt hơn việc xóa cache trước khi ghi nguồn, nhưng **không bảo đảm mọi cuộc đua giữa reader và writer biến mất**. Một reader có thể đã đọc snapshot cũ từ database trước khi writer commit, tạm dừng, rồi ghi snapshot ấy vào cache *sau khi* writer đã xóa key. Một invalidation đúng thời điểm vẫn có thể bị một loader đang bay ghi đè. Trong hệ thống nhiều pod, Redis key có thể đã bị xóa nhưng Caffeine L1 ở một pod khác vẫn giữ bản cũ; event có thể đến sai thứ tự, bị mất hoặc bị áp dụng trước khi transaction nguồn commit.
>
> Bài học này phân tích các giả định sai phía sau câu “ghi xong thì xóa cache là đủ”, chỉ ra lịch xen kẽ gây stale repopulation, phân biệt lỗi thứ tự transaction với lỗi loader cũ, và trình bày các biện pháp phù hợp: after-commit/outbox, versioned keys, revision fence/CAS, tombstone, monotonic invalidation, giới hạn stale và kiểm thử đồng thời. Mục tiêu là chọn **mức bảo đảm phù hợp với freshness contract**, không mặc định mọi cache phải tuyến tính tuyệt đối.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao `UPDATE → COMMIT → DELETE` không tự ngăn một reader cũ ghi lại giá trị đã đọc trước commit.
2. Phân biệt stale hit, stale repopulation, eviction trước commit, out-of-order invalidation và replica lag.
3. Xác định ranh giới transaction: database commit, event publish, cache delete, L1 invalidation và response visibility.
4. Hiểu vì sao single-flight, Redis `DEL`, Spring `@CacheEvict`, TTL và distributed lock riêng lẻ không giải quyết mọi interleaving.
5. Chọn giữa cache-aside eventual consistency, after-commit invalidation, transactional outbox/CDC, versioned namespace và revision fence.
6. Thiết kế invalidation idempotent, monotonic, có version/generation và khả năng replay.
7. Kiểm soát L1 Caffeine, L2 Redis, query cache, negative cache, HTTP/CDN và các cache phụ thuộc cùng dữ liệu.
8. Đặt freshness contract theo loại dữ liệu: catalog display, read-your-writes, inventory, pricing, authorization và workflow giao dịch.
9. Kiểm thử deterministic race bằng latch/barrier và kiểm tra source revision, cache namespace cùng response thực tế.
10. Xây runbook vận hành khi cache bị stale, invalidation lag hoặc loader cũ vẫn đang chạy.

**Câu hỏi trung tâm:** Sau khi writer đã commit revision 42 và xóa cache, điều gì ngăn một reader đã lấy revision 41 từ trước đó ghi revision 41 trở lại? Nếu câu trả lời chỉ là “cache đã được xóa”, thiết kế vẫn còn một cửa sổ race.

## 2. Cache-aside và giả định ẩn sau thao tác DELETE

### 2.1. Mẫu đọc/ghi cơ bản

~~~text
READ(key):
  value = cache.GET(key)
  if value exists:
      return value

  value = database.READ(key)
  cache.SET(key, value)
  return value

WRITE(key, newValue):
  database.UPDATE(key, newValue)
  database.COMMIT()
  cache.DELETE(key)
~~~

Mẫu này có ưu điểm rõ ràng: database là nguồn dữ liệu có thẩm quyền; cache chỉ là bản sao có thể tái tạo; writer không cần ghi đồng bộ cả DB và cache trong cùng một transaction. Tuy nhiên, nó chứa một giả định thường bị bỏ qua: **sau khi DELETE hoàn tất, không còn một thao tác ghi cũ nào có thể đến cache**.

Giả định đó sai nếu reader đã bắt đầu load trước khi writer commit và vẫn còn quyền ghi cache sau DELETE.

### 2.2. DELETE chỉ tác động đến trạng thái đang tồn tại

Lệnh xóa cache key thường có nghĩa: “xóa entry hiện có tại thời điểm lệnh được xử lý”. Nó không mặc định:

- Hủy các source reads đã bắt đầu ở process khác.
- Hủy callbacks/futures refresh đang chờ hoàn tất.
- Chặn mọi `SET` đến sau đó với snapshot cũ.
- Xóa Caffeine L1 trên các JVM khác.
- Hủy HTTP/CDN/browser cache đang giữ response.
- Đảm bảo một event invalidation đã đến mọi subscriber.
- Đảm bảo cache fill đọc từ replica đã theo kịp primary.

Vì vậy, **xóa một giá trị không đồng nghĩa thu hồi quyền ghi giá trị đó trong tương lai**.

### 2.3. Ba sự kiện không được đánh đồng

| Sự kiện | Điều nó chứng minh | Điều nó chưa chứng minh |
| --- | --- | --- |
| DB `COMMIT` thành công | Transaction nguồn đã commit theo DB semantics | Cache đã được invalidated ở mọi nơi |
| Cache `DEL` trả thành công | Cache server xử lý yêu cầu xóa key | Không còn old loader hoặc L1 stale |
| Reader mới trả revision mới | Reader path được kiểm tra đã thấy version mới | Mọi query, pod và client đều đã hội tụ |

Thiết kế cần chỉ rõ **phạm vi**: một key trong Redis, một JVM, toàn cluster, một tenant/dataset hay toàn bộ đường đọc từ browser đến DB.

## 3. Cuộc đua kinh điển: stale repopulation sau DELETE

### 3.1. Lịch xen kẽ

~~~mermaid
sequenceDiagram
    participant A as Reader A
    participant C as Cache
    participant D as Database
    participant B as Writer B
    A->>C: GET product:982
    C-->>A: MISS
    A->>D: SELECT product 982
    D-->>A: ACTIVE, revision 41
    Note over A: Dừng trước cache SET
    B->>D: UPDATE status=INACTIVE
    B->>D: COMMIT revision 42
    B->>C: DEL product:982
    C-->>B: 1 key deleted
    Note over A: Reader cũ tiếp tục
    A->>C: SET product:982 = ACTIVE, rev41
    A-->>A: Trả snapshot rev41
    Note over C: Cache lại chứa revision 41
~~~

Thứ tự cần quan tâm:

1. Reader A miss cache và đọc DB được revision 41.
2. A tạm dừng sau source read nhưng trước cache fill.
3. Writer B cập nhật nguồn, commit revision 42.
4. B xóa key; cache xác nhận đã xóa.
5. A tiếp tục và ghi snapshot revision 41 vào key vừa trống.
6. Reader C đến sau đó lại hit revision 41.

**DELETE đã chạy thành công. Database cũng đã commit thành công. Nhưng cache vẫn stale.** Lỗi không nằm ở việc Redis bỏ qua lệnh DEL; lỗi nằm ở thiết kế cho phép một candidate cũ ghi vào current key sau invalidation.

### 3.2. Tại sao lỗi khó xuất hiện trong test đơn giản?

Nếu source read chỉ mất vài mili giây, cửa sổ từ `SELECT` tới `SET` ngắn. Test tuần tự `get → update → delete → get` thường không có reader cũ đang chạy. Stress test có thể bắt được đôi lúc nhưng khó tái hiện chính xác. Cần test điều phối điểm chặn ngay sau khi source read trả revision cũ và trước cache put.

### 3.3. Stale hit khác stale repopulation

- **Stale hit:** cache vẫn giữ revision 41 khi writer commit 42; invalidation chưa xảy ra hoặc chưa tới reader.
- **Stale repopulation:** key đã bị xóa sau commit, sau đó một loader cũ đưa revision 41 trở lại.
- **Stale refresh overwrite:** một tác vụ refresh đọc revision 41 chậm hơn tác vụ khác đã ghi revision 42, rồi ghi đè bản mới.
- **Replica-stale fill:** cache miss xảy ra sau epoch 42 nhưng loader đọc replica vẫn ở revision 41 và nạp vào key hiện hành.

Mỗi dạng cần test và biện pháp bảo vệ khác nhau.

## 4. Một race khác: xóa trước khi transaction commit

`DELETE` sau khi gọi `repository.save()` không nhất thiết là sau database commit. Nếu cache eviction xảy ra trong lúc transaction còn mở, reader khác có thể miss rồi đọc trạng thái committed cũ.

### 4.1. Lịch eviction quá sớm

~~~mermaid
sequenceDiagram
    participant W as Writer
    participant D as Database
    participant C as Cache
    participant R as Reader
    W->>D: BEGIN
    W->>D: UPDATE product (chưa COMMIT)
    W->>C: DEL product:982
    R->>C: GET => MISS
    R->>D: SELECT ở transaction riêng
    D-->>R: committed revision 41
    R->>C: SET revision 41
    W->>D: COMMIT revision 42
    Note over C: Cache chứa revision 41 sau commit
~~~

Ở đây không cần reader bắt đầu trước writer. Writer xóa key **trước khi** dữ liệu mới trở thành visible; reader có thể nạp giá trị cũ trong khoảng đó.

### 4.2. `save()` không đồng nghĩa `COMMIT`

Trong Spring/JPA:

- `repository.save(entity)` có thể chỉ cập nhật persistence context.
- SQL có thể được flush trước commit, nhưng transaction vẫn chưa commit.
- Một transaction khác thường không nhìn thấy thay đổi chưa commit theo isolation thông thường.
- AOP advisor order và transaction boundaries có thể ảnh hưởng thời điểm cache annotation được áp dụng.

Vì vậy, cần phân biệt method return, flush và commit. Nếu nghiệp vụ cần invalidation sau commit, hãy gắn sự kiện với transaction boundary và kiểm thử đúng cấu hình runtime.

### 4.3. After-commit giải quyết điều gì?

Eviction sau commit ngăn reader mới miss trong lúc transaction nguồn chưa commit. Nhưng nó **không** giải quyết reader cũ đã đọc trước commit rồi put sau eviction (mục 3). `AFTER_COMMIT` là một cải thiện ordering quan trọng, không phải một cơ chế fence cho old loaders.

## 5. Hai writer đồng thời: xóa cache không thiết lập thứ tự version

Giả sử hai writer cập nhật cùng entity:

~~~text
W1: đọc state 10
W2: đọc state 10
W1: commit state 11
W1: DEL cache
W2: commit state 12
W2: DEL cache
R : load state 12 -> SET cache state 12
W1: một delayed async cache action/refresh callback ghi state 11
~~~

Nếu cache writes chỉ theo “lệnh đến sau cùng”, revision 11 có thể ghi đè revision 12. Một hệ thống phân tán không thể lấy thời điểm hoàn tất network call làm thứ tự nghiệp vụ. Cần version/revision từ nguồn và cache writer chỉ chấp nhận **version không thấp hơn version đã biết**.

### 5.1. Lost update ở database là vấn đề riêng

Nếu hai writer không dùng optimistic locking, compare-and-set hoặc isolation phù hợp, DB có thể đã mất một cập nhật trước khi cache được xét. Cache invalidation không sửa được lost update ở source. Kiểm thử source concurrency và cache concurrency là hai lớp riêng:

| Lớp | Bất biến |
| --- | --- |
| Database write | Không mất cập nhật; revision tăng đúng theo scope |
| Cache fill | Không ghi revision thấp đè revision cao |
| Invalidation | Không hạ generation hoặc bỏ sót thay đổi đã commit |
| Reader | Không trả version thấp hơn minimum revision caller yêu cầu |

### 5.2. Out-of-order invalidation

Nếu event revision 43 tới trước event 42, handler kiểu `currentVersion = event.version` có thể giảm current version từ 43 xuống 42. Invalidation phải **idempotent và monotonic**, chẳng hạn `current = max(current, eventRevision)` khi revision cùng một domain ordering.

## 6. Vì sao một số cách “chữa nhanh” không đủ?

| Cách làm | Giúp gì? | Còn thiếu gì? |
| --- | --- | --- |
| `DEL` sau commit | Xóa entry hiện tại | Old loader vẫn có thể SET sau DEL |
| TTL ngắn | Giới hạn thời gian giữ entry trong điều kiện bình thường | Không ngăn stale fill ngay sau commit; không đáp ứng hard read-your-writes |
| Single-flight | Gộp loads cùng key trong phạm vi provider/instance | Không tự đồng bộ writer với loader hoặc nhiều pods |
| Redis distributed lock | Có thể giảm loaders đồng thời | Lock expiry, stale owner và source revision vẫn cần fencing |
| `@CacheEvict` | Tích hợp invalidation vào Spring Cache | Transaction timing và cross-pod semantics phải kiểm chứng |
| `@Cacheable(sync=true)` | Có thể đồng bộ cache loading cùng key theo provider | Không tạo transaction chung với DB |
| Retry DEL vài lần | Có thể sửa một số lỗi transient | Không chặn một SET cũ xảy ra sau lần DEL cuối |
| `FLUSHALL` | Xóa keyspace Redis hiện tại | Không dừng loaders, không xóa Caffeine L1, tạo cold-cache storm |

### 6.1. Vì sao “delete lần thứ hai” đôi khi vẫn chưa đủ?

Một số thiết kế dùng double-delete: xóa cache, chờ một khoảng thời gian, xóa lại. Cách này có thể giảm xác suất old loader còn đang chạy, nhưng **thời gian chờ không phải chứng minh mọi loader đã kết thúc**. Nếu source query bị treo, network partition hoặc refresh future chạy lâu hơn delay, old fill vẫn đến sau lần xóa thứ hai. Nó cũng thêm latency/DB/cache load và không giải quyết replica lag hay nhiều tầng L1.

Double-delete có thể là một heuristic giảm rủi ro khi stale bounded được chấp nhận và có giới hạn thời gian load đáng tin, nhưng không nên trình bày như một bảo đảm correctness tổng quát.

### 6.2. Vì sao TTL không thay thế invalidation?

TTL đặt giới hạn tuổi của entry tính từ lúc cache put, không nhất thiết từ lúc nguồn commit. Một loader đọc snapshot 41 rồi bị giữ 2 phút, sau đó put với TTL 60 giây; dữ liệu revision 41 có thể tồn tại thêm một phút **sau thời điểm put muộn**, vượt một hard freshness age tính từ commit. Muốn enforce hard age cần source timestamp/revision hoặc epoch gate, không chỉ TTL.

## 7. Định nghĩa freshness contract trước khi chọn giải pháp

Không phải mọi cache cần linearizability. Cần xác định dữ liệu nào được stale, stale bao lâu, và caller có quyền yêu cầu revision tối thiểu hay không.

| Loại dữ liệu | Hợp đồng thường phù hợp | Cách đọc |
| --- | --- | --- |
| Catalog description/public image | Bounded eventual consistency | Có thể stale ngắn, TTL + invalidation + repair |
| Search results/list membership | Eventual theo dataset generation hoặc snapshot cursor | Phải tránh trộn pages/revisions ngoài contract |
| User preferences | Read-your-writes cho user vừa cập nhật | Minimum revision/session token |
| Price quote | Revision/expiry gắn quote; xác nhận trước checkout | Cache là hint, authority xác minh |
| Inventory availability | Cached hint có hard age; reserve atomic ở nguồn | Không coi cache hit là giữ hàng |
| Authorization/permission revoke | Chính sách freshness chặt, thường fail closed khi không xác minh | Không dùng stale allow để quyết định nhạy |
| Feature flags/config | Versioned rollout, bounded propagation delay | Monotonic generation và rollout gate |

### 7.1. Bốn câu hỏi phải trả lời

1. **Scope:** revision áp dụng cho entity, tenant, projection hay toàn dataset?
2. **Freshness:** stale tối đa bao lâu sau commit? Có read-your-writes không?
3. **Failure:** nếu invalidation/cache metadata/source không sẵn sàng, trả stale, retry hay lỗi?
4. **Visibility:** phạm vi reader là một JVM, mọi pods, Redis L2, CDN hay cả browser?

Không đặt một TTL toàn module rồi coi đó là contract cho mọi loại dữ liệu.

## 8. Biện pháp nền tảng: invalidation sau commit và transactional outbox

### 8.1. Gắn invalidation với transaction đã commit

Trong một ứng dụng Spring, có thể phát event gắn với transaction và chỉ xóa cache sau commit:

~~~java
// ProductChanged.java
public record ProductChanged(long productId, long revision) {}
~~~

~~~java
// ProductService.java
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ProductService {
    private final ProductRepository repository;
    private final ApplicationEventPublisher events;

    public ProductService(
            ProductRepository repository,
            ApplicationEventPublisher events) {
        this.repository = repository;
        this.events = events;
    }

    @Transactional
    public void deactivate(long id) {
        long revision =
                repository.deactivateAndAdvanceRevision(id);
        events.publishEvent(new ProductChanged(id, revision));
    }
}
~~~

~~~java
// ProductCacheListener.java
import org.springframework.cache.Cache;
import org.springframework.cache.CacheManager;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
public class ProductCacheListener {
    private final CacheManager cacheManager;

    public ProductCacheListener(CacheManager cacheManager) {
        this.cacheManager = cacheManager;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void afterCommit(ProductChanged event) {
        Cache cache = cacheManager.getCache("productCards");
        if (cache != null) {
            cache.evict(event.productId());
        }
    }
}
~~~

Đoạn mã minh họa có các điều kiện:

- `deactivateAndAdvanceRevision` phải cập nhật trạng thái và revision trong cùng DB transaction.
- Listener chạy sau commit của transaction Spring đang gắn với event; nếu không có transaction phù hợp, cần xác định fallback semantics.
- Cache manager/region phải đúng với reader thực tế.
- Event in-process có thể mất nếu process crash sau DB commit nhưng trước khi listener hoàn thành.
- `AFTER_COMMIT` không chặn old loader đã đọc snapshot cũ trước đó.

Đây là bước đúng để tránh **evict-before-commit**, nhưng không phải giải pháp đầy đủ cho stale repopulation.

### 8.2. Transactional outbox giải quyết khoảng trống DB–event

Nếu invalidation cần bền vững, ghi một outbox row **trong cùng transaction** với business update:

~~~sql
BEGIN;

UPDATE products
SET status = 'INACTIVE',
    revision = revision + 1
WHERE id = 982
RETURNING revision;

INSERT INTO outbox_events(
    event_id, aggregate_type, aggregate_id,
    aggregate_revision, event_type, payload
)
VALUES (
    'evt-982-42', 'Product', '982',
    42, 'ProductChanged', '{"productId":982,"revision":42}'
);

COMMIT;
~~~

Ví dụ giả định revision 42 là giá trị vừa được cập nhật và payload đã được tạo từ kết quả update thực. Production nên dùng schema, parameterized SQL và định danh event duy nhất phù hợp; không hardcode revision hoặc payload cũ.

Outbox relay/CDC đọc event đã commit rồi gửi tới cache invalidation consumer. Nếu relay gửi lại do crash sau publish trước checkpoint, consumer phải **idempotent**. Nếu consumer offline, event vẫn có thể được replay theo retention.

### 8.3. Outbox không tự chặn old loader

Outbox bảo đảm thay đổi nguồn và sự kiện được ghi bền vững cùng transaction. Nhưng nếu consumer chỉ chạy:

~~~text
on ProductChanged(rev42):
    DEL product:982
~~~

thì old loader có thể tiếp tục `SET rev41` sau `DEL`. Outbox sửa **delivery reliability**, không sửa **cache write ordering**. Để ngăn stale fill, kết hợp outbox với versioned namespace, revision fence/CAS hoặc reader gate.

### 8.4. Event handler phải idempotent và monotonic

~~~text
on ProductChanged(id, eventRevision):
    currentFloor = readFloor(id)
    newFloor = max(currentFloor, eventRevision)
    advanceFloorAndInvalidateAtomically(id, newFloor)
~~~

Event duplicate revision 42 không được làm hỏng state; event cũ 41 đến sau 42 không được hạ floor. Revision phải thuộc cùng một ordering domain. Nếu DB restore/fork, cần source generation/incarnation ID để không so sánh revision giữa hai lịch sử khác nhau.

## 9. Versioned key: biến invalidation thành chuyển namespace

Một cách tránh old loader ghi đè current value là đưa version/dataset epoch vào cache key:

~~~text
Trước update:
  product:982:epoch:41

Sau commit:
  product:982:epoch:42
~~~

Reader cũ đã bắt đầu ở epoch 41 chỉ có thể ghi key epoch41. Reader mới lấy canonical epoch42 và không tìm key epoch41. Old entry có thể còn trong Redis đến TTL/eviction, nhưng không được chọn cho current namespace.

### 9.1. Luồng chuyển generation

~~~mermaid
sequenceDiagram
    participant A as Old Reader
    participant C as Cache
    participant D as Source
    participant B as Writer
    A->>D: Read snapshot rev41
    Note over A: Pause before fill
    B->>D: COMMIT rev42
    B->>C: Advance canonical epoch to 42
    A->>C: SET key epoch41 = rev41
    Note over C: Old namespace only
    C->>C: New reader resolves epoch42
    C-->>C: Lookup key epoch42
~~~

### 9.2. Không được lấy epoch từ cache value đang bị invalidated

Nếu reader lấy epoch từ một local cache có thể stale, nó vẫn dùng epoch41 mãi dù Redis đã chuyển 42. Epoch phải đến từ metadata có freshness semantics được định nghĩa: DB/source watermark, metadata service có kiểm soát, durable event + per-pod reconciliation, hoặc caller-provided minimum revision. Một local cached epoch chỉ có thể dùng khi stale budget cho phép và có hard expiry/repair.

### 9.3. Key epoch và entity revision có thể khác nhau

Entity revision chỉ thay đổi khi entity đó thay đổi; query result có thể phụ thuộc nhiều entity hoặc bảng khác. Với danh sách `ACTIVE products`, việc một product mới chuyển từ `INACTIVE` sang `ACTIVE` làm membership đổi dù các rows cũ trong cached result không đổi. Query cache thường cần **dataset/query generation** hoặc dependency version bao phủ tập dữ liệu, không chỉ entity revision của các IDs đang có.

### 9.4. Chi phí của versioned keys

- Nhiều generations cùng tồn tại, tăng Redis memory và key count.
- Epoch lookup có thể thành thêm dependency/latency trên read path.
- Epoch update phải đơn điệu và không bị mất khi failover.
- Old key cleanup cần TTL hoặc garbage collection có scope.
- Nếu epoch thay đổi quá thường xuyên, cache hit giảm và nguồn chịu miss burst.

Versioned keys giải quyết một loại race cụ thể, nhưng vẫn cần capacity planning, admission và source rate limits.

## 10. Revision fence/CAS: chỉ cho phép candidate không cũ hơn floor

Nếu kiến trúc cần một current key, lưu một **minimum accepted revision** (fence) cùng trạng thái cache. Cache fill chỉ được chấp nhận nếu candidate revision không thấp hơn floor và value hiện tại.

### 10.1. Mô hình

~~~text
floor = 42
currentValueRevision = absent

Candidate rev41:
  41 < 42 -> REJECT

Candidate rev42:
  42 >= 42 -> ACCEPT

Candidate rev43:
  43 >= 42 -> ACCEPT
~~~

Kiểm tra floor và ghi value phải **nguyên tử** trong phạm vi cache cần bảo vệ. Nếu ứng dụng làm `GET floor`, so sánh trong Java, rồi `SET value` bằng lệnh khác, writer có thể advance floor giữa hai bước và race vẫn tồn tại.

### 10.2. Redis Lua: advance fence và xóa value

Giả sử một Redis hash cho cùng entity/tenant giữ `floor`, `valueRevision` và `payload`. Hai thao tác đều chạy trên cùng key:

~~~lua
-- advance_and_invalidate.lua
-- KEYS[1] = hash của một cache object có scope cụ thể.
-- ARGV[1] = revision đã commit từ source có thẩm quyền.
local incoming = tonumber(ARGV[1])
if incoming == nil or incoming < 0 then
    return redis.error_reply("invalid revision")
end

local current = tonumber(redis.call("HGET", KEYS[1], "floor") or "-1")
if incoming <= current then
    return 0 -- duplicate hoặc event cũ; không hạ floor
end

redis.call("HSET", KEYS[1], "floor", tostring(incoming))
redis.call("HDEL", KEYS[1], "payload", "valueRevision")
return 1
~~~

### 10.3. Redis Lua: chỉ fill nếu revision đủ mới

~~~lua
-- try_fill.lua
-- KEYS[1] = cùng hash với advance_and_invalidate.
-- ARGV[1] = candidate revision; ARGV[2] = serialized payload.
local candidate = tonumber(ARGV[1])
if candidate == nil or candidate < 0 then
    return redis.error_reply("invalid candidate revision")
end

local floor = tonumber(redis.call("HGET", KEYS[1], "floor") or "-1")
local current = tonumber(
    redis.call("HGET", KEYS[1], "valueRevision") or "-1")

if candidate < floor or candidate < current then
    return 0 -- stale candidate rejected
end

redis.call("HSET", KEYS[1],
    "valueRevision", tostring(candidate),
    "payload", ARGV[2])
return 1
~~~

Vì mỗi script chạy nguyên tử trong Redis đối với hash đó, nếu event revision 42 được áp trước, loader rev41 bị reject. Nếu loader rev41 được fill trước, event 42 nâng floor và xóa value. Tuy nhiên, hai scripts không tạo transaction chung với DB; giữa DB commit và event apply vẫn có cửa sổ eventual consistency. Reader có `minimumRevision=42` phải được bảo vệ ở API/loader nếu không được phép trả stale trong cửa sổ đó.

### 10.4. Fence không được xóa cùng value

Nếu cleanup chạy `DEL hash`, floor 42 biến mất. Old loader rev41 có thể được chấp nhận lại như thể không có update. Fence có vòng đời riêng:

- Giữ floor đủ lâu so với maximum in-flight loader lifetime và retry window.
- Hoặc chuyển sang versioned namespace/generation để cleanup có thể an toàn hơn.
- Không để fence hết TTL trước khi old tasks hết quyền ghi.
- Có reconciliation với source watermark sau Redis failover/restore.
- Dùng key/hash slot đúng nếu chạy Redis Cluster; Lua multi-key phải tuân thủ same-slot requirement.

### 10.5. Revision phải đáng tin

Không cho client tự gửi revision tùy ý để nâng floor; chỉ writer/consumer có thẩm quyền được advance. Candidate revision phải được lấy từ snapshot nguồn thật, không phải `cachedAt`, wall clock hoặc request timestamp. Nếu revision theo entity, không so sánh với dataset epoch khác domain.

## 11. Tombstone và negative cache

DELETE vật lý làm key biến mất, nhưng trong một số thiết kế, một **tombstone** (dấu xóa/version) an toàn hơn việc không còn metadata:

~~~text
product:982:
  state = TOMBSTONE
  floor = 42
  expiresAt = ...
~~~

Old loader rev41 thấy floor42 và không được ghi lại. Tombstone cũng biểu diễn rõ entity đã bị xóa, khác với cache miss thông thường.

### 11.1. Khi nào tombstone hữu ích?

- Entity đã bị xóa và old loaders có thể còn chạy.
- Negative cache cần phân biệt “không tồn tại ở revision X” với “chưa từng lookup”.
- Event invalidation cần lưu mốc version sau khi payload bị xóa.
- Replication/CDC cần idempotency khi cùng một delete event đến nhiều lần.

### 11.2. Tombstone cũng có retention và scope

Tombstone giữ vô hạn cho mọi ID có thể gây metadata growth. Xóa quá sớm lại cho phép old loaders hồi sinh entity. Retention phải dựa trên maximum in-flight/retry lifetime, event replay/retention và source reconciliation. Với tenant/dataset generation, một epoch mới có thể thu hồi cả namespace cũ mà không cần giữ tombstone riêng cho từng key.

### 11.3. Negative cache cũng có race

Reader A lookup ID chưa tồn tại, nhận `Missing`, pause trước cache fill. Writer B tạo entity và commit; B xóa negative cache; A put `Missing` muộn. Request tiếp theo vẫn nhận 404. Negative result phải mang dataset/entity generation hoặc fence tương tự positive value; không cache timeout, permission error hoặc replica lag thành `Missing`.

## 12. Spring Cache: annotation không tự tạo transaction phân tán

### 12.1. @CacheEvict và transaction ordering

~~~java
@Transactional
@CacheEvict(cacheNames = "productCards", key = "#id")
public void updateProduct(long id, String name) {
    repository.updateName(id, name);
}
~~~

Đoạn mã cho thấy ý định nhưng không đủ để khẳng định cache eviction xảy ra sau DB commit trong mọi advisor configuration. Cần kiểm tra Spring version, proxy, transaction manager, advisor order và cache provider. Nếu cache bị evict khi transaction chưa commit, reader khác có thể nạp trạng thái cũ.

### 12.2. AFTER_COMMIT event

~~~java
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
public void onProductChanged(ProductChanged event) {
    cacheManager.getCache("productCards")
            .evict(event.productId());
}
~~~

Đây là cách phù hợp để tránh invalidation trước commit trong một ứng dụng Spring khi event được publish trong transaction. Nhưng in-process event không durable khi process crash sau commit; và old loader vẫn có thể put muộn. Với yêu cầu bền vững, dùng outbox/CDC; với stale fill, thêm revision fence/versioned key.

### 12.3. @Cacheable(sync=true) chỉ nói về loading

`@Cacheable(sync=true)` có thể yêu cầu provider đồng bộ việc load cùng key. Nó hữu ích cho cache stampede nhưng không làm database update và cache eviction trở thành một transaction. Nó cũng không tự đồng bộ Caffeine L1 giữa các pods. Không được suy ra “single loader” đồng nghĩa “loader luôn đọc version mới nhất”.

### 12.4. Transaction-aware cache manager

Một transaction-aware cache decorator có thể trì hoãn một số `put/evict/clear` tới sau commit theo operation/provider được hỗ trợ. Cơ chế này không bảo đảm Redis và DB commit nguyên tử, không tạo durable event và không chặn mọi loader cũ. Kiểm thử từng API (`get(key, Callable)`, `putIfAbsent`, `evict`, `clear`) trên phiên bản thật; không suy semantics giống nhau cho tất cả operation.

### 12.5. Self-invocation và cache proxy

Trong Spring proxy mode, một method gọi method `@Cacheable` khác trong cùng object có thể bypass proxy. Một service warmup gọi trực tiếp method nội bộ có thể tưởng đã dùng Spring Cache nhưng thực tế không đi qua cache interceptor. Đảm bảo warmup/read/write đi qua đúng bean proxy, CacheManager, region và key factory; integration test qua public service API.

## 13. Nhiều tầng cache: xóa Redis không xóa Caffeine

### 13.1. Mỗi pod có L1 riêng

~~~mermaid
flowchart TD
    W["Writer commits revision42"] --> O["Outbox / invalidation event"]
    O --> R["Redis L2: advance epoch / invalidate"]
    R --> A["Pod A Caffeine L1"]
    R --> B["Pod B Caffeine L1"]
    R --> C["Pod C Caffeine L1"]
    A --> X["Reader A"]
    B --> Y["Reader B"]
    C --> Z["Reader C"]
~~~

Redis `DEL` chỉ xóa L2 key. Nếu Pod B đang giữ Caffeine L1 rev41, request tại B có thể hit L1 mà không hỏi Redis. Cần một cơ chế lan truyền/reconcile L1: pub/sub, durable event consumer, epoch check, hard max-age hoặc invalidation on read.

### 13.2. Pub/Sub không replay cho subscriber offline

Pod offline lúc event tới có thể bỏ lỡ broadcast. Redis Pub/Sub phù hợp thông báo nhanh nhưng không phải durable event log; kết hợp Streams/Kafka/outbox checkpoint hoặc định kỳ so canonical epoch. Nếu không thể chứng minh pod đã hội tụ, giới hạn traffic/read theo freshness policy.

### 13.3. L1 invalidation cũng có race

Một local loader trên Pod B đã đọc rev41 và chờ. Pod B nhận event42, evict L1. Loader cũ tiếp tục put rev41 vào Caffeine. Ngay cả khi Redis L2 và các pods khác đã mới, Pod B vẫn stale. Local cache writer cần revision/epoch check khi put hoặc reader gate trước khi trả hit.

### 13.4. HTTP cache/CDN là một lớp độc lập

Backend invalidation không tự xóa browser/CDN cached response. Nếu endpoint dùng `Cache-Control: max-age`, `s-maxage`, `stale-while-revalidate`, ETag hoặc surrogate keys, phải có invalidation/purge strategy và freshness contract ở edge. Một URL không chứa revision có thể tiếp tục trả body cũ sau khi Redis đã mới. Với user-specific/private responses, tránh shared cache và đặt `Vary`/authorization behavior đúng; không dùng CDN purge như thay thế source consistency.

## 14. Single-flight và distributed lock: giảm trùng tải, không thay revision fence

### 14.1. Single-flight giải quyết cùng-key stampede

Khi 500 requests cùng miss `product:982`, một cơ chế single-flight có thể gộp chúng thành một source load trong phạm vi instance/provider. Điều đó giảm DB QPS. Nhưng nếu loader duy nhất đọc rev41 trước commit, rồi ghi sau invalidation, vẫn có thể tạo stale repopulation.

**Số loaders giảm không đồng nghĩa loader không thể cũ.**

### 14.2. Lock có lease có thể để stale owner tiếp tục

Một loader giữ Redis lock với TTL 5 giây. Source query mất 8 giây. Lock hết hạn; loader B lấy lock mới, đọc rev42 và ghi cache. Loader A hoàn tất sau đó và ghi rev41. Nếu chỉ dùng lock token để kiểm soát ownership mà không kiểm tra khi cache write, A vẫn có thể ghi.

### 14.3. Fencing token cho distributed lock

Lock service có thể cấp token tăng dần cho mỗi owner: A nhận token 100, B nhận 101. Cache/source writer chỉ chấp nhận thao tác với token không thấp hơn token đã thấy. Token phải được kiểm tra **tại nơi thực hiện write**, không chỉ trước khi gọi Redis. Đây là lý do fencing token mạnh hơn một boolean “đang giữ lock”.

Tuy nhiên, fencing token về thứ tự lock không tự bằng source revision. Nếu business ordering phụ thuộc DB commit revision, nên kiểm tra cả source version/generation; không trộn hai miền số liệu.

### 14.4. Khi nào lock vẫn hữu ích?

- Giảm số source loads cho một hot key trong nhiều pods.
- Tránh nhiều warmup coordinators làm cùng một manifest shard.
- Giảm duplicate refresh trong giới hạn lease.
- Điều phối một batch job tốn kém.

Lock nên là **load control**, kết hợp revision/epoch validation và idempotent writes; không phải chứng minh cache data luôn mới.

## 15. Query cache và dependency invalidation: xóa entity key vẫn chưa đủ

### 15.1. Entity cache và query cache là hai tập dữ liệu

Giả sử cache entity:

~~~text
product:982 -> {status=INACTIVE, revision=41}
~~~

và query cache:

~~~text
products:status=ACTIVE:sort=price:page=0 -> [101, 205]
~~~

Khi product 982 chuyển từ INACTIVE sang ACTIVE, xóa `product:982` không tự xóa query result vốn không chứa ID 982. Request danh sách ACTIVE có thể tiếp tục bỏ sót product mới.

### 15.2. Các thay đổi làm membership biến đổi

- Một entity mới được INSERT và gia nhập filter.
- Một entity đổi status/category/tenant visibility.
- Một entity bị DELETE và phải rời list/count.
- Một bảng join/lookup đổi khiến projection thay đổi.
- Một sort field thay đổi làm item chuyển page.
- Quyền truy cập thay đổi làm tập rows user được thấy khác.

Nếu query cache key chỉ dựa trên filter string và page, invalidation theo IDs trong cached result không bao phủ entity mới chưa từng xuất hiện.

### 15.3. Dataset epoch hoặc dependency generation

Một cách đơn giản là dùng generation cho dataset/query family:

~~~text
products:active:v7:epoch:418:sort-price:page0
products:active:v7:epoch:419:sort-price:page0
~~~

Writer update một dependency làm epoch tăng; reader mới chỉ tra epoch mới. Query cache old generation có thể tồn tại tới TTL, nhưng không được dùng khi canonical epoch đã chuyển. Với dataset lớn, epoch có thể chia theo tenant/category/query family để tránh một update làm invalidate toàn hệ thống.

### 15.4. Invalidation graph cần được thiết kế

Một entity update có thể ảnh hưởng:

~~~text
Product 982:
  - product detail
  - category listing
  - active products count
  - search index
  - recommendation features
  - tenant-specific pricing projection
  - CDN product page
~~~

Không phải mọi dependency đều nên xóa bằng một danh sách keys đồng bộ trong request writer. Có thể dùng event domain, dataset generation, reverse dependency index hoặc recompute/refresh có pacing. Điều quan trọng là xác định **cái gì phụ thuộc dữ liệu vừa đổi** và freshness budget của từng projection.

### 15.5. Pagination và cursor snapshot

Nếu page 0 lấy ở epoch 418 còn page 1 lấy ở epoch 419, item có thể bị lặp hoặc bỏ sót khi một product mới được chèn lên đầu sort. Với trải nghiệm cần pagination ổn định, cursor cần mang snapshot/generation token và các page phải cùng generation; nếu không thể giữ snapshot, UI phải chấp nhận thay đổi và API cần định nghĩa semantics. Chỉ xóa page cache theo page number không đảm bảo consistency.

## 16. Write-through, write-behind và cache-aside: không có chiến lược nào miễn race

### 16.1. Cache-aside

Writer cập nhật DB rồi invalidates cache; reader tự load on miss. Ưu điểm là DB authority rõ và cache dễ tái tạo. Nhược điểm là dual-write gap, stale repopulation, nhiều misses sau invalidation và cần coordination/freshness policy.

### 16.2. Write-through

Writer cập nhật cache và DB theo một abstraction. Điều này có thể giảm stale cache nếu implementation kiểm soát thứ tự và revision, nhưng nếu DB commit và cache update không có distributed transaction, vẫn có thể:

- Cache update thành công, DB rollback/fail.
- DB commit thành công, cache write fail.
- Cache value rev42 bị một old async fill rev41 ghi đè.

Write-through **không tự làm DB và Redis atomic**; cần versioned/CAS operations, outbox/repair hoặc một source of truth rõ.

### 16.3. Write-behind/write-back

Application ghi cache trước, background worker mới ghi DB. Khi đó cache có thể chứa dữ liệu chưa được source commit; cần durability, retry, ordering, idempotency, backpressure và recovery. Không dùng cache value như committed business state nếu write-behind chưa hoàn tất. Race không chỉ là stale read mà còn có thể mất write.

### 16.4. Chọn chiến lược theo failure model

| Chiến lược | Lợi thế | Điều phải bảo vệ |
| --- | --- | --- |
| Cache-aside | Đơn giản, DB là authority | Old fill, dual-write gap, invalidation delivery |
| Write-through | Cache update nằm trong write path | DB/cache partial failure, revision ordering |
| Write-behind | Ghi nhanh, gom batch | Durability, replay, ordering và data loss |
| Refresh-ahead | Giảm miss latency | Old refresh overwrite, worker backlog, source budget |
| Versioned namespace | Old loader không ghi current namespace | Epoch authority, retention, metadata availability |

Không chọn tên chiến lược như một lời bảo đảm. Hãy kiểm thử interleavings cụ thể và failure points của implementation.

## 17. Các giới hạn thời gian và sự kiện thường bị bỏ qua

### 17.1. Cache fill bắt đầu trước commit nhưng hoàn tất sau hard TTL?

TTL bắt đầu khi value được put, không khi source read bắt đầu. Một source read kéo dài có thể trả snapshot cũ rồi put với TTL mới. Nếu cần hard age tính từ source snapshot, value phải có `sourceAsOf` hoặc revision đáng tin; tính remaining freshness trước khi fill và trước khi serve.

### 17.2. Source replica lag

Sau khi epoch42 đã được công bố, reader miss current key và đọc replica vẫn ở rev41. Nếu loader đặt rev41 vào key epoch42, versioned key đã bị dùng sai. Reader cần minimum revision gate, đợi replica watermark, route primary hoặc trả lỗi/retry theo contract.

### 17.3. Event đến trễ

DB commit42 lúc T0, outbox event được consumer áp lúc T0+10s. Trong khoảng đó, cache có thể còn rev41. Nếu catalog cho phép stale 30s, có thể phù hợp; nếu permission revoke phải có hiệu lực ngay, eventual CDC đơn thuần không đủ. Đặt contract và guard theo loại dữ liệu.

### 17.4. Process crash sau commit

Nếu app commit DB xong rồi crash trước khi gọi Redis DEL, in-process callback không chạy lại. Outbox/CDC/reconciliation giải quyết độ bền của invalidation; nhưng stale fill race vẫn cần version fence. Hai failure mode cần hai lớp bảo vệ.

### 17.5. Redis failover và metadata rollback

Nếu Redis lưu fence/epoch nhưng failover mất acknowledged state do durability/configuration, old loader có thể được chấp nhận lại. Cần xác định RDB/AOF/replication guarantees, nguồn canonical để rebuild fence và cách reader fail closed/degrade trong thời gian metadata chưa đồng bộ. Không giả Redis acknowledged write luôn tương đương durable source commit.

### 17.6. Clock skew không phải version ordering

Không dùng timestamp từ nhiều pod để quyết định revision nào mới hơn nếu clock không đồng bộ và timestamp có thể trùng. Logical sequence/version do source quản lý phù hợp hơn. `updatedAt` chỉ có thể dùng nếu semantics, độ chính xác, monotonicity và tie-breaker được xác định rõ.

## 18. Kiểm thử: chứng minh DELETE không chặn loader cũ

### 18.1. Tạo điểm chặn sau source read

Một fixture nhỏ cho phép nhìn rõ lỗi mà không phụ thuộc timing ngẫu nhiên:

~~~java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.function.Consumer;

record Product(long id, String status, long revision) {}

interface ProductSource {
    Product read(long id);
}

final class UnsafeCacheAside {
    private final ProductSource source;
    private final ConcurrentMap<Long, Product> cache =
            new ConcurrentHashMap<>();
    private final Consumer<Product> afterRead;

    UnsafeCacheAside(
            ProductSource source,
            Consumer<Product> afterRead) {
        this.source = source;
        this.afterRead = afterRead;
    }

    Product get(long id) {
        Product hit = cache.get(id);
        if (hit != null) return hit;

        Product loaded = source.read(id);
        afterRead.accept(loaded); // test pause point
        cache.put(id, loaded);    // stale candidate may arrive late
        return loaded;
    }

    void delete(long id) {
        cache.remove(id);
    }

    Product peek(long id) {
        return cache.get(id);
    }
}
~~~

`ConcurrentHashMap` bảo đảm thao tác map thread-safe, nhưng không làm toàn bộ chuỗi source read → callback → cache put nguyên tử với writer transaction và cache delete. Fixture này cố tình minh họa implementation không có version fence.

### 18.2. JUnit 5: ép đúng interleaving

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;

class DeleteAfterWriteRaceTest {
    @Test
    void oldLoaderCanWriteAfterSuccessfulDelete() throws Exception {
        AtomicReference<Product> committed = new AtomicReference<>(
                new Product(982L, "ACTIVE", 41L));
        CountDownLatch oldReadDone = new CountDownLatch(1);
        CountDownLatch allowOldPut = new CountDownLatch(1);

        ProductSource source = id -> committed.get();
        UnsafeCacheAside cache = new UnsafeCacheAside(source, loaded -> {
            oldReadDone.countDown();
            try {
                if (!allowOldPut.await(3, TimeUnit.SECONDS)) {
                    throw new AssertionError("test release timeout");
                }
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                throw new AssertionError(e);
            }
        });

        ExecutorService executor = Executors.newSingleThreadExecutor();
        try {
            Future<Product> oldReader =
                    executor.submit(() -> cache.get(982L));

            assertTrue(oldReadDone.await(3, TimeUnit.SECONDS));
            committed.set(new Product(982L, "INACTIVE", 42L)); // commit
            cache.delete(982L);                               // DEL OK
            allowOldPut.countDown();                          // resume A

            assertEquals(41L, oldReader.get(3, TimeUnit.SECONDS).revision());
            assertEquals(41L, cache.peek(982L).revision());
            assertEquals(42L, committed.get().revision());
        } finally {
            allowOldPut.countDown();
            executor.shutdownNow();
        }
    }
}
~~~

Test này **PASS khi fixture tái hiện được bug**. Không được báo “race đã sửa” chỉ vì test xanh. Khi áp giải pháp, đổi oracle: old fill bị reject hoặc chỉ nằm trong old namespace; reader yêu cầu revision42 không được nhận rev41.

### 18.3. Kiểm thử giải pháp với revision fence local

~~~java
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

final class FencedLocalCache {
    private final Map<Long, Product> values = new HashMap<>();
    private final Map<Long, Long> floors = new HashMap<>();

    synchronized void afterCommit(long id, long revision) {
        floors.merge(id, revision, Math::max);
        values.remove(id);
    }

    synchronized boolean putIfCurrent(Product candidate) {
        long floor = floors.getOrDefault(candidate.id(), 0L);
        Product current = values.get(candidate.id());
        if (candidate.revision() < floor
                || (current != null
                    && candidate.revision() < current.revision())) {
            return false;
        }
        values.put(candidate.id(), candidate);
        return true;
    }

    synchronized Optional<Product> getAtLeast(
            long id, long minimumRevision) {
        Product value = values.get(id);
        long floor = Math.max(
                minimumRevision, floors.getOrDefault(id, 0L));
        if (value == null || value.revision() < floor) {
            return Optional.empty();
        }
        return Optional.of(value);
    }
}
~~~

`synchronized` trong ví dụ chỉ bảo vệ một instance trong một JVM. Nếu chạy nhiều pods, cần shared fence/CAS ở Redis hoặc versioned namespace và một cơ chế cập nhật/reconcile L1. Không copy nguyên class này thành giải pháp distributed.

### 18.4. Những lịch phải có trong regression suite

| Lịch | Điểm chặn | Assertion |
| --- | --- | --- |
| Reader lấy rev41, writer commit42+DEL, reader put41 | Sau source read, trước put | Current key không thể chứa/serve rev41 |
| Writer evict trước commit, reader load41 | Sau eviction, trước commit | Test xác nhận ordering sai và sửa sang after-commit |
| Refresh A rev41 chậm, refresh B rev42 nhanh | Trước completion A | A không overwrite rev42 |
| Hai writer commit rev42/rev43, event đến ngược | Trước event apply | Floor không giảm từ 43 về 42 |
| Reader replica rev41, canonical epoch42 | Trước cache fill | Không fill current namespace bằng rev41 |
| Pod L1 offline khi event tới | Trước request sau reconnect | Reconcile/minRevision/hard age chặn stale |
| CREATE sau negative lookup | Trước negative cache put | Old Missing không còn được serve ở generation mới |
| Query membership thay đổi | Trước query cache put | Dataset epoch mới không dùng result cũ |
| Crash sau commit trước DEL | Sau DB commit | Outbox/CDC phát lại event |
| Crash sau apply trước ACK | Sau cache fence, trước checkpoint | Duplicate event idempotent |

### 18.5. Test transaction phải commit thật

Spring integration test có `@Transactional` ở test method thường rollback khi kết thúc. Một reader thread khác có thể không nhìn thấy thay đổi chưa commit. Dùng transaction boundary độc lập (ví dụ `TransactionTemplate`) và chờ method transaction hoàn tất; kiểm tra DB bằng connection/transaction mới. Test thêm rollback để bảo đảm event invalidation không được phát cho write chưa commit.

### 18.6. Test provider thật

Fixture map giúp chứng minh interleaving logic, nhưng production có thể dùng Caffeine `Cache.get(key, mappingFunction)`, Spring Cache, Redis Lua hoặc cache wrapper khác. Test integration riêng cho API/provider thật:

- Caffeine loader và invalidate cùng key: quan sát semantics đồng bộ; tránh deadlock do test giữ latch trong khi main thread đợi invalidate.
- Redis Lua: chạy hai scripts fill/advance trên cùng hash và test cả hai thứ tự.
- Spring proxy: gọi public bean API để xác minh đúng CacheManager/region/advisor.
- DB/CDC: dùng DB/connector phù hợp để test commit, outbox, replay và external writes.
- Multi-pod: hai process độc lập, Redis L2 và event pipeline; test subscriber offline.


## 19. Chẩn đoán và runbook khi cache vẫn stale sau khi đã xóa

### 19.1. Trước tiên xác định tầng đang trả dữ liệu

Không bắt đầu bằng cách chạy `FLUSHALL`. Xác định response đến từ browser/CDN, Caffeine L1, Redis L2, read replica hay database. Thu thập cache region/key fingerprint đã redacted, source revision, epoch, `sourceAsOf`, pod/region và trace ID. Raw key có thể chứa tenant hoặc dữ liệu nhạy cảm; không ghi bừa vào logs.

### 19.2. Dựng timeline theo revision

~~~text
T1  Reader A cache MISS
T2  Reader A source read -> rev41
T3  Writer B database COMMIT -> rev42
T4  Writer B outbox/CDC event created
T5  Invalidation consumer applies floor42 / DEL
T6  Reader A cache fill candidate rev41 -> accepted/rejected?
T7  Reader C response -> rev?
~~~

Nếu T6 xảy ra sau T5 và candidate rev41 được chấp nhận, đã tìm thấy stale repopulation. Nếu T5 chưa xảy ra, điều tra commit-to-invalidation lag. Nếu Redis đã rev42 nhưng Caffeine trả rev41, điều tra L1 event/reconciliation. Nếu cache key current là epoch42 nhưng source read rev41, điều tra replica lag hoặc thiếu minRevision gate.

### 19.3. Thứ tự điều tra

1. Xác nhận DB primary revision/transaction commit thực tế.
2. Xác định source read của loader đến từ primary hay replica, và revision snapshot trả về.
3. Xác nhận cache delete/fence/epoch được áp ở L2 lúc nào, trên node/shard nào.
4. Tìm loader/refresh future đã bắt đầu trước commit và hoàn tất sau invalidation.
5. Kiểm tra từng pod Caffeine L1 và subscriber/checkpoint của invalidation.
6. Kiểm tra query caches, negative caches và CDN/browser headers.
7. So sánh response revision với freshness contract, không chỉ kiểm tra cache key có tồn tại.
8. Tái hiện bằng latch và thêm regression test cho đúng interleaving.

### 19.4. Giảm tác động trước khi sửa tận gốc

- Giữ source admission/rate limit; tránh cold-cache storm.
- Nếu data class cho phép, phục vụ last-known-good chỉ trong hard stale budget và có degraded signal.
- Với authorization/checkout/stock hoặc quyết định nhạy, không trả stale success khi không xác minh được version.
- Tạm dừng background refresh/prewarm đang tạo stale fills hoặc retry amplification.
- Advance epoch/fence theo nguồn có thẩm quyền nếu cơ chế đã được kiểm thử.
- Dùng targeted namespace cleanup có pacing; không xóa toàn Redis/L1 tùy tiện.

### 19.5. Phục hồi và xác nhận

Sau khi repair:

- Đối chiếu source revision và applied revision/epoch.
- Đọc lại qua đúng API/cache path trên nhiều pods.
- Xác nhận old loaders không còn quyền ghi current namespace.
- Kiểm tra outbox/CDC backlog đã drain và consumer checkpoint đúng.
- Quan sát source QPS, Hikari pending, Redis eviction/RSS, Caffeine heap/GC và API p95/p99.
- Lưu lịch race, root cause, regression test và thay đổi runbook.

Không đóng incident chỉ vì Redis key đã biến mất tại một thời điểm. Đóng khi **reader trong phạm vi contract đã quan sát đúng version** và hệ thống không còn đường ghi stale trở lại.

## 20. Tình huống thực tế: nhìn đúng lỗi nằm sau câu “đã xóa cache”

### A. DEL trả 1 nhưng API vẫn trả dữ liệu cũ

Reader A miss cache, đọc rev41 rồi bị pause. Writer commit rev42 và Redis trả `DEL = 1`. Reader A tiếp tục SET rev41. Request mới hit rev41.

**Chẩn đoán:** Stale repopulation sau invalidation. Tạo latch ở điểm source-read→cache-put; áp versioned namespace hoặc revision fence tại cache writer. Không chạy DEL thêm một lần rồi coi đã sửa.

### B. @CacheEvict chạy khi transaction còn mở

Writer gọi `repository.save`, cache eviction diễn ra, transaction chưa commit. Reader khác miss và nạp DB committed rev41; sau đó writer mới commit rev42.

**Chẩn đoán:** Evict-before-commit. Xác minh AOP/transaction advisor order; dùng `AFTER_COMMIT` hoặc outbox. Sau đó vẫn test old loader sau-commit.

### C. AFTER_COMMIT listener chạy đúng nhưng loader cũ vẫn ghi lại

Listener evict sau commit; reader A đã đọc rev41 từ trước và hoàn tất sau listener.

**Chẩn đoán:** Đây là stale fill, không còn là eviction timing. Thêm version/epoch/CAS; không kết luận `AFTER_COMMIT` tự giải quyết mọi race.

### D. Redis mới nhưng pod Caffeine vẫn cũ

Redis L2 đã xóa key và pod A nhận event. Pod B offline khi Pub/Sub phát, local L1 vẫn giữ rev41.

**Chẩn đoán:** L1 invalidation không durable. Cần replay/reconciliation, epoch gate hoặc hard max-age; kiểm thử nhiều process và subscriber reconnect.

### E. Outbox phát event hai lần

Relay crash sau publish trước checkpoint, sau restart phát lại revision42. Consumer xóa value và advance epoch lần nữa.

**Chẩn đoán:** Duplicate là tình huống bình thường của at-least-once delivery. Handler phải idempotent; duplicate không được hạ floor hoặc tạo side effects không lặp an toàn.

### F. Event rev43 tới trước rev42

Consumer nhận rev43, đặt floor43; sau đó event rev42 tới và handler gán trực tiếp current=42.

**Chẩn đoán:** Handler không monotonic. Dùng compare-and-set/max trong cùng ordering domain, test out-of-order và duplicate event.

### G. Versioned key epoch42 nhưng payload rev41

Metadata epoch được advance trước; loader đọc replica lagging và ghi snapshot rev41 vào key epoch42.

**Chẩn đoán:** Version của key không chứng minh version của value. Kiểm tra source revision trước fill/serve, route primary hoặc defer theo deadline; không dùng timestamp cache put.

### H. Negative cache trả 404 sau khi entity được tạo

Old reader đã đọc Missing; writer INSERT và xóa negative key; old reader ghi Missing muộn.

**Chẩn đoán:** Negative result cần generation/fence và TTL riêng. Chỉ cache authoritative NotFound, không cache DB timeout/replica lag như Missing.

### I. Xóa product key nhưng danh sách vẫn thiếu sản phẩm

Query `ACTIVE products` được cache trước khi product C chuyển trạng thái. C không nằm trong result cũ nên invalidation theo IDs hiện có không tìm thấy query key.

**Chẩn đoán:** Query membership dependency. Dùng dataset/query generation hoặc dependency invalidation bao phủ filter, count, sort và pagination.

### J. Double-delete không chặn query bị treo

Writer xóa cache, chờ 200 ms, xóa lần hai. Một source read bị DB lock 3 giây, hoàn tất sau lần xóa thứ hai và put rev41.

**Chẩn đoán:** Delay heuristic không phải fence. Cần version check tại write; timeout/cancel và max in-flight chỉ giúp giới hạn cửa sổ, không thay invariant.

### K. Distributed lock hết lease

Loader A giữ lock 5 giây nhưng query 8 giây. Loader B lấy lock mới, load rev42 và put. A hoàn tất muộn, put rev41.

**Chẩn đoán:** Lock lease không dừng stale owner. Fencing token phải được kiểm tra tại cache write, cùng source revision nếu cần.

### L. Cache được xóa nhưng CDN vẫn trả response cũ

Redis đã mới, API origin trả rev42, browser/CDN còn response theo `max-age=120`.

**Chẩn đoán:** HTTP cache là một layer độc lập. Xem Age, Cache-Control, ETag, surrogate purge và public/private scope; backend DEL không purge edge.

### M. DB commit thành công, process crash trước DEL

Writer commit rev42 rồi process bị kill trước khi gọi Redis DEL.

**Chẩn đoán:** In-process callback không durable. Ghi outbox trong cùng transaction và replay event; đồng thời giữ version fence để old loader không ghi lùi sau event.

### N. Redis failover làm mất fence

Redis đã nhận floor42 nhưng failover/restore phục hồi trạng thái cũ floor41. Old loader rev41 được chấp nhận.

**Chẩn đoán:** Kiểm tra persistence/replication durability, source watermark và rebuild/reconcile. Không xem Redis ack là cùng một durability guarantee với DB commit.

### O. Cache hit ratio cao nhưng permission revoke bị trễ

Permission revocation commit42, nhưng cached allow rev41 còn trong L1. UI/catalog vẫn nhanh và dashboard hit ratio đẹp.

**Chẩn đoán:** Freshness contract của authorization nghiêm hơn catalog. Không dùng stale allow cho sensitive action; kiểm tra authority/generation ở action boundary và fail closed khi không xác minh được.

## 21. Checklist thiết kế để DELETE không tạo cảm giác an toàn giả

### 21.1. Source transaction và invalidation

- [ ] Xác định chính xác DB commit boundary; phân biệt method return, flush và commit.
- [ ] Invalidation không chạy trước commit nếu reader khác có thể nạp committed state cũ.
- [ ] Event gắn với transaction có semantics rõ; rollback không phát applied invalidation sai.
- [ ] Nếu cần delivery bền vững, ghi outbox trong cùng DB transaction hoặc dùng CDC tương đương.
- [ ] Consumer idempotent, xử lý duplicate/retry/out-of-order và không giảm revision/epoch.
- [ ] Có checkpoint/replay/reconciliation; không coi in-process callback hoặc Pub/Sub là durable log.
- [ ] Event payload chứa source revision/generation đáng tin và scope đầy đủ.

### 21.2. Cache fill và revision ordering

- [ ] Có test reader miss→read old snapshot→pause→writer commit+delete→reader put muộn.
- [ ] Cache writer không chấp nhận candidate revision thấp hơn floor/current version.
- [ ] Check floor + put là atomic tại Redis/L1 storage phù hợp, hoặc key có namespace version.
- [ ] Không xóa fence/tombstone trước khi old loaders/retries hết quyền ghi.
- [ ] Refresh futures và async callbacks cũng đi qua cùng version guard; không có đường put bypass.
- [ ] Source replica phải đạt minimum revision trước khi fill/serve current namespace.
- [ ] Không dùng wall-clock/`cachedAt` thay source revision nếu ordering/correctness quan trọng.
- [ ] Single-flight/lock chỉ được coi là load control; không dùng như consistency proof.

### 21.3. Multi-layer và dependency scope

- [ ] Redis DEL không được giả là đã xóa Caffeine L1 trên mọi pod.
- [ ] Subscriber offline có replay/reconciliation hoặc hard stale bound.
- [ ] Query/list/count/page caches có dependency generation bao phủ INSERT/UPDATE/DELETE và join tables.
- [ ] Negative cache có typed authoritative Missing, generation và invalidation khi CREATE.
- [ ] HTTP/CDN/browser cache có Cache-Control/ETag/purge contract riêng.
- [ ] Tenant, locale, permissions, schema và projection dimensions có mặt trong key/scope đúng.
- [ ] Old generations có retention/cleanup có kiểm soát, không gây memory growth vô hạn.

### 21.4. Freshness contract và failure policy

- [ ] Mỗi data class có stale budget, read-your-writes/minimum revision hoặc authoritative-read requirement.
- [ ] Catalog eventual consistency không được áp dụng nhầm cho authorization, inventory reserve hoặc checkout.
- [ ] Khi cache metadata/Redis/CDC/source không sẵn sàng, response stale/degraded/error theo policy rõ.
- [ ] Reader gate chạy cả trên cache hits, không chỉ khi loader được gọi.
- [ ] Source admission/rate limits bảo vệ DB khi invalidation tạo nhiều misses.
- [ ] TTL tính từ source snapshot age khi cần hard max age; không chỉ tính từ cache put.

### 21.5. Kiểm thử và vận hành

- [ ] Unit test dùng latch/barrier; không dùng sleep để giả định thứ tự.
- [ ] Test provider thật (Caffeine/Spring/Redis) và DB transaction thật; không chỉ fixture map.
- [ ] Test crash sau commit trước event, crash sau apply trước ACK và subscriber offline.
- [ ] Test concurrent writers, stale refresh completion, replica lag, query membership và negative cache.
- [ ] Metrics phân biệt commit-to-invalidation, old fill rejected, stale response và L1 epoch gap.
- [ ] Không gắn raw keys/tenant IDs/PII tùy ý vào Prometheus labels.
- [ ] Runbook xác định response layer, source revision, cache epoch, old loaders và event checkpoint.
- [ ] Incident chỉ đóng khi reader trong freshness scope trả đúng version, không chỉ khi key đã bị xóa.

### 21.6. Bốn câu hỏi trước khi duyệt thiết kế

1. **Ai có thể ghi sau khi DELETE?** Có loader, refresh future, pod offline hay retry nào vẫn đang chạy?
2. **Điều gì ngăn ghi lùi?** Có source revision/epoch, atomic fence/CAS hoặc versioned namespace ở điểm cache write không?
3. **DELETE đã tới đúng phạm vi chưa?** L1, L2, query cache, negative cache, CDN và mọi pod có được xử lý theo contract không?
4. **Nếu invalidation trễ hoặc mất, người dùng nhận gì?** Stale có hard age, retry/degraded hay lỗi an toàn; nguồn có được bảo vệ khỏi miss storm không?

**Ghi nhớ:** `DELETE` chỉ xóa trạng thái cache đang tồn tại. Nó không hủy một source read đã bắt đầu, không chặn một `SET` cũ đến sau, không tự đồng bộ L1 giữa các pods và không làm event delivery trở nên bền vững. **After-commit** sửa thứ tự với transaction; **outbox/CDC** sửa khoảng trống delivery; **versioned keys hoặc revision fence/CAS** ngăn old fill ghi vào current namespace; **reader freshness gate** bảo vệ response; còn **TTL/admission/observability** giới hạn tác động và giúp vận hành. Hãy kết hợp các lớp đúng với freshness contract của từng dữ liệu, thay vì xem một lệnh xóa cache là bằng chứng mọi cuộc đua đã biến mất.
