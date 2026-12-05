# Kiểm thử vô hiệu hóa sau ghi, xóa và rollback

## 1. Vì sao invalidation cần được kiểm thử như một hợp đồng đúng đắn?

Trong **DATA_CACHING**, cache giúp giảm độ trễ và tải nguồn nhưng chỉ có giá trị khi vẫn kiểm soát **tính đúng đắn, độ mới và dung lượng**. Các kỹ thuật cache key, TTL, eviction, chống cache stampede, cache phân tán, **Caffeine**, **Redis** và **Spring Cache** đều có thể vận hành rất nhanh ở đường đọc bình thường; sự cố khó nhất thường xuất hiện ở **ranh giới ghi và giao dịch**.

Giả sử API đọc sản phẩm `P42` từ cache:

~~~text
T0: DB có Product P42, price=100, version=7.
T1: GET /products/P42 -> cache HIT version=7.
T2: PATCH /products/P42/price -> DB COMMIT price=120, version=8.
T3: GET /products/P42 -> cache HIT version=7 (sai nếu hợp đồng yêu cầu bản mới).
~~~

Vấn đề không nằm ở tốc độ Redis GET mà ở việc **entry v7 đã không được vô hiệu hóa hoặc bị ghi lại sau khi xóa**. Một test chỉ kiểm tra HTTP `PATCH` trả `200` sẽ bỏ sót lỗi này.

Khi xóa và rollback, lỗi còn tinh vi hơn:

- **DELETE thành công:** một cached value tồn tại có thể tiếp tục được phục vụ; hoặc loader đang chạy ghi lại object đã xóa.
- **Rollback:** transaction thất bại nhưng cache đã bị `put` bản chưa commit, hoặc evict quá sớm khiến reader nạp state cũ trong lúc writer chưa commit.
- **Ghi liên tiếp:** event v8 tới sau v9; invalidation/update out-of-order có thể kéo cache quay về dữ liệu cũ.
- **Nhiều JVM:** một process đã evict Redis nhưng Caffeine L1 ở process khác còn giữ v7.
- **List/search cache:** thay đổi một sản phẩm ảnh hưởng cả trang trước đó **chưa chứa** sản phẩm này.

> **Nguyên tắc:** Kiểm thử không chỉ khẳng định “đã gọi `evict`”. Phải kiểm chứng **sau ranh giới commit/rollback, một lượt đọc đi qua đường cache thật sẽ trả trạng thái nào**, ở đúng tenant, đúng version, đúng thời hạn và dưới lỗi/race.

## 2. Định nghĩa hợp đồng nhất quán trước khi viết test

Không thể test “cache luôn mới” nếu hệ thống không hứa điều đó. Chọn hợp đồng nghiệp vụ cho từng đường đọc:

| Hợp đồng | Sau ghi/xóa thành công | Sau rollback | Điều cần kiểm thử |
| --- | --- | --- | --- |
| **Strong/read-after-commit** trên một đường đọc | Đọc sau commit phải thấy state mới hoặc đọc thẳng nguồn có thẩm quyền | Không được thấy state chưa commit | Version gate, ordering, atomic publish, transaction boundary |
| **Read-your-writes** cho writer/session | Người vừa ghi thấy version ít nhất bằng version vừa commit | Không xác nhận thay đổi rollback | Minimum version/session context hoặc bypass |
| **Bounded eventual consistency** | Bản cũ có thể được phục vụ tối đa trong ngân sách stale đã công bố | Không được phục vụ bản chưa commit | Invalidation/TTL lag, sampled verification |
| **Best-effort public catalog** | Có thể stale ngắn, không lộ draft/restricted data | Không publish draft rollback | TTL, visibility scope, reconciliation |
| **Authoritative decision** (tồn kho chốt giữ hàng, số dư) | Quyết định dựa trên transaction/source có thẩm quyền | Giao dịch bị hủy đúng | Không coi cached value làm nguồn chốt giao dịch |

Ví dụ yêu cầu `GET /products/P42` **ngay sau PATCH thành công** phải trả ít nhất `version=8` trong 500 ms. Đó là một contract kiểm thử được. Ngược lại, nếu “catalog cho phép stale tối đa 60 giây kể từ publish”, test phải đo **từ mốc publish** chứ không chỉ `Thread.sleep(60_000)` rồi assert.

**Quan trọng:** `@CacheEvict` không tự tạo linearizability giữa DB, Redis, nhiều instance Caffeine và CDN. Nếu hợp đồng cần mạnh, phải có kiến trúc versioning/transaction phù hợp; test chỉ phát hiện vi phạm, không biến cơ chế cuối cùng thành nhất quán ngay.

## 3. Phân biệt evict, invalidate, expire, refresh và delete nguồn

| Hành động | Thay đổi cái gì? | Có bảo đảm nguồn đã ghi? |
| --- | --- | --- |
| `Cache.evict(key)` / Redis `DEL` | Loại cached entry ở backend tương ứng | **Không** |
| TTL expiration | Entry hết hạn sử dụng theo policy | Không |
| Cache refresh | Nạp value mới từ source theo cơ chế refresh | Không tự bảo đảm phiên bản đúng |
| Redis `SET`/Spring `@CachePut` | Cập nhật cached value | Không tự bảo đảm DB commit |
| Database `UPDATE` / `DELETE` | Thay đổi nguồn trong transaction | Chỉ sau commit thành công |
| Transaction rollback | Hủy thay đổi **trong phạm vi transaction** | Không tự rollback các cache writes độc lập |
| Outbox event | Ghi ý định đồng bộ cùng DB transaction | Không tự chứng minh consumer đã xử lý |

**Một exception ở Redis `DEL` không luôn nghĩa key còn tồn tại:** server có thể đã xóa nhưng ACK bị mất; ngược lại, `DEL` trả success cũng không chứng minh mọi JVM L1 và CDN đã xóa.

### Ba tiêu chí phân loại outcome

- **Source result:** `COMMITTED`, `ROLLED_BACK`, `UNKNOWN` theo kết quả transaction thực.
- **Cache operation result:** `ACKNOWLEDGED`, `ERROR/TIMEOUT`, `PENDING`.
- **Read consistency result:** `CURRENT`, `STALE_WITHIN_BUDGET`, `STALE_OVER_BUDGET`, `UNAUTHORIZED`.

Không dùng một boolean `success` chung cho cả ba vì các hệ thống không có transaction phân tán mặc định.

## 4. Một mô hình dữ liệu có version để làm oracle kiểm thử

Xét dịch vụ catalog: nguồn DB lưu sản phẩm, Redis cache snapshot dùng chung và Caffeine là cache local từng instance.

~~~java
public record ProductSnapshot(
        String tenantId,
        String productId,
        String name,
        long priceMinor,
        boolean published,
        long version) {}
~~~

Với key logic:

~~~text
product-detail:v4:<tenantRef>:<productId>
catalog-search:v5:<hash(scope+filter+sort+page+generation)>
~~~

**Không đưa thông tin nhạy thô vào key thực tế:** tenantRef/productId phải theo chính sách bảo mật; nếu đó là định danh cá nhân hoặc nhạy cảm, cân nhắc key opaque/HMAC. **Không được bỏ tenant/visibility** khỏi key chỉ để giảm độ dài.

Test oracle không chỉ so `priceMinor`. Hãy so:

- **Primary key** và tenant scope.
- **Version** của source và value.
- **Trạng thái `published`/deleted** hoặc tombstone khi có.
- Dữ liệu `name/price` có thể xuất hiện trong list/search responses.
- Với snapshot bất biến, các threads cùng đọc không mutate value được cache.

Nếu có soft delete, `deleted=true` hoặc `deletedAt` cần được hiểu theo nghiệp vụ; `@CacheEvict` sau soft delete phải khiến các query public không còn trả product.

## 5. Bảng trạng thái cần kiểm thử cho ba thao tác

| Hành động nguồn | Trước | Sau source transaction | Cache kỳ vọng theo strong contract |
| --- | --- | --- | --- |
| UPDATE v7→v8 | Cache v7 | **Commit v8** | GET sau commit không dùng v7 |
| UPDATE v7→v8 | Cache v7 | **Rollback**, DB còn v7 | Không trả v8 chưa commit |
| DELETE v7 | Cache v7 | **Commit xóa** | GET không trả v7, source trả NOT_FOUND |
| DELETE v7 | Cache v7 | **Rollback**, DB còn v7 | GET tiếp tục trả v7 hợp lệ |
| INSERT v1 | Negative cache NOT_FOUND | **Commit tạo mới** | Negative entry không che v1 |
| INSERT v1 | Negative cache NOT_FOUND | **Rollback** | Không xuất hiện entry v1 không tồn tại |
| UPDATE v8→v9 | Một loader v8 đang pending | **Commit v9** | Loader v8 không publish đè v9 |
| Permission revoke | Cache của scope cũ | **Commit policy mới** | Không phục vụ value ngoài quyền |
| Batch status update | Nhiều danh sách đã cache | **Commit cả batch** | Query membership/order/count nhất quán theo contract |

**Đừng chỉ assert `cache.getIfPresent(key)==null`.** Một `null` có thể do cache miss, key sai hoặc TTL; nó không chứng minh lượt đọc kế tiếp trả state mới và đúng quyền. Test cần gọi **API/service qua caching layer** và so với oracle nguồn.

## 6. Đặt ranh giới thời gian: trước commit, sau commit và sau rollback

~~~mermaid
sequenceDiagram
    participant W as Writer
    participant DB as Database
    participant C as Cache
    participant R as Reader
    W->>DB: BEGIN, UPDATE v8 (uncommitted)
    Note over W,DB: Transaction còn mở
    R->>C: GET key
    C-->>R: v7 hợp lệ theo contract
    alt COMMIT thành công
        W->>DB: COMMIT v8
        DB-->>W: Success
        W->>C: Invalidate/publish version mới
        R->>C: GET key sau mốc publish
        C-->>R: MISS hoặc v8
    else ROLLBACK
        W->>DB: ROLLBACK
        DB-->>W: Rolled back
        Note over C: Không xuất hiện v8 chưa commit
    end
~~~

Sơ đồ là **mô hình mong muốn**, không mặc định sau COMMIT và trước khi Redis invalidation hoàn tất **không có cửa sổ stale**. Nếu contract yêu cầu read-after-commit tức thì, cần protocol chặn/vượt qua cửa sổ đó (minimum version, write fence, authoritative read...).

Một bài test dùng `CountDownLatch` có thể tạm dừng writer **trước commit** để quan sát cache state. Một bài test khác tạm dừng loader **trước cache fill** để tái hiện stale resurrection. Chạy sleep ngẫu nhiên thường làm test flake và không đảm bảo đúng thứ tự.

## 7. Tổ chức testing pyramid theo phạm vi lỗi

| Cấp kiểm thử | Dùng gì? | Lỗi phát hiện |
| --- | --- | --- |
| **Unit** | Fake in-memory cache/repository, virtual clock | Key, chính sách invalidate, event quyết định đúng |
| **Integration Spring** | Spring context, AOP, `@Transactional`, DB test | Transaction commit/rollback, proxy, event phase |
| **Integration Redis** | Redis Testcontainers + serializer thật | DEL/SET/TTL/Redis errors, physical keys |
| **Multi-instance** | Hai Spring contexts/processes hoặc test nodes | L1 riêng, shared Redis L2, invalidation propagation |
| **Concurrency** | Latch/barrier/controllable repository | Late loader, concurrent write/delete, out-of-order event |
| **Fault injection** | Redis proxy, disconnect, event consumer failure | Unknown outcomes, retry, recovery, stale window |
| **End-to-end/canary** | Public API + source oracle + metrics | SLO, stale-read frequency, source QPS, p99 |

Đừng dùng `ConcurrentMapCache` để “chứng minh Redis transaction behavior”; không có network, serializer, failover hoặc distributed invalidation. Ngược lại, **không cần Redis container** để test một pure function quyết định query families cần invalidate.

Một bộ test tốt đi từ **fast deterministic invariants** tới integration tests kiểm chứng thật các boundaries đã chọn.

## 8. Unit test invalidation decision là nhanh nhất

Tách logic quyết định **scope cần vô hiệu hóa** thành component có thể test độc lập. Ví dụ:

~~~java
public record ProductChanged(
        String tenantId,
        String productId,
        String oldCategory,
        String newCategory,
        long newVersion) {}

public record InvalidationPlan(
        String productKey,
        Set<String> queryScopes) {}

public final class ProductInvalidationPlanner {
    public InvalidationPlan plan(ProductChanged event) {
        Set<String> scopes = new HashSet<>();
        scopes.add(event.tenantId() + ":" + event.oldCategory());
        scopes.add(event.tenantId() + ":" + event.newCategory());
        return new InvalidationPlan(
                event.tenantId() + ":" + event.productId(),
                Set.copyOf(scopes));
    }
}
~~~

Đây là **ví dụ minh họa**, imports `Set/HashSet` được lược bỏ. `tenantId` ở string trung gian chưa phải physical Redis key; khi ghi key thật cần áp key-encoding/tenant-scope policy. Đối với query có filter và sort phức tạp, `oldCategory/newCategory` **chưa đủ** để invalidate toàn bộ; planner phải phản ánh dependency model đã định nghĩa.

JUnit 5:

~~~java
@Test
void changingCategoryInvalidatesBothOldAndNewScopes() {
    ProductChanged event = new ProductChanged(
            "t7", "P42", "office", "books", 8);

    InvalidationPlan plan = new ProductInvalidationPlanner()
            .plan(event);

    assertTrue(plan.queryScopes().contains("t7:office"));
    assertTrue(plan.queryScopes().contains("t7:books"));
    assertEquals("t7:P42", plan.productKey());
}
~~~

Bài test này khẳng định **quyết định scope**; chưa chứng minh Redis đã xóa keys, chỉ mục tìm kiếm đã hội tụ hoặc cache theo price/status/keyword cũng được cập nhật. Cần integration tests ở các phần tiếp.

## 9. Tại sao Spring @CacheEvict chưa chắc “sau commit”?

Trong Spring Cache, mặc định `@CacheEvict` có `beforeInvocation=false`: việc evict thường được thực hiện **sau khi method kết thúc bình thường**, không phải bảo đảm **sau khi DB transaction đã COMMIT thành công**.

~~~java
@Service
public class ProductService {
    @Transactional
    @CacheEvict(cacheNames = "productById",
                key = "#tenantId + ':' + #productId")
    public void changePrice(
            String tenantId, String productId, long newPrice) {
        repository.updatePrice(tenantId, productId, newPrice);
    }
}
~~~

Hai interceptors cho transaction và caching có **ordering/proxy configuration**; không được mặc định `afterInvocation` tương đương `afterCommit`. Cache eviction có thể xảy ra tại một mốc trước transaction commit, tùy advice ordering. Cũng không được chỉ nhìn annotation mà coi `CacheManager` có transaction synchronization.

Nếu evict **trước commit**, reader khác có thể MISS, load v7 còn ở committed snapshot cũ, ghi v7 vào cache; sau đó writer COMMIT v8, khiến cache giữ lại v7.

Nếu `@CacheEvict(beforeInvocation=true)`, cache còn có thể bị xóa **trước khi method chạy**, ngay cả khi transaction sau đó thất bại; phương án này chỉ nên dùng khi chính sách chủ động chấp nhận và có kiểm soát.

**Test phải xác định thực tế ordering và transaction hooks** trên Spring stack đang dùng; không đưa ra lời bảo đảm chỉ từ annotation.

## 10. Giao thức after-commit: phân biệt phát sự kiện và invalidation đã hoàn tất

Một cách tổ chức:

~~~java
public record ProductCommitted(
        String tenantId, String productId, long version) {}

@Service
public class ProductCommandService {
    private final ProductRepository repository;
    private final ApplicationEventPublisher publisher;

    @Transactional
    public void changePrice(String tenantId, String productId,
                            long newPrice) {
        long version =
                repository.updatePrice(tenantId, productId, newPrice);
        publisher.publishEvent(
                new ProductCommitted(tenantId, productId, version));
    }
}
~~~

Và listener:

~~~java
@Component
public class ProductCacheInvalidator {
    private final Cache productCache;

    @TransactionalEventListener(
            phase = TransactionPhase.AFTER_COMMIT)
    public void afterCommit(ProductCommitted event) {
        productCache.evict(
                event.tenantId() + ":" + event.productId());
    }
}
~~~

Các classes/beans/repository và key generation là **minh họa**; injection và imports cần hoàn thiện trong ứng dụng. **Điều kiện rất quan trọng:** event được publish *bên trong transaction thực*, và listener phase `AFTER_COMMIT` chỉ được gọi khi transaction đó commit. Nếu không có transaction đang quản lý, listener mặc định có thể không chạy (trừ khi có `fallbackExecution` theo cấu hình).

**Giới hạn của in-process event:** process có thể crash **sau DB commit nhưng trước khi listener evict Redis**; event có thể mất. `AFTER_COMMIT` điều chỉnh thời điểm xử lý, **không tự cung cấp durable delivery, distributed fanout hay linearizable cache reads**.

Do đó, test cần tách:

1. Commit thành công → listener nhận đúng event.
2. Rollback → listener AFTER_COMMIT **không** thực thi.
3. Redis evict thật sự thành công hoặc lỗi được xử lý.
4. Crash/event loss → outbox/reconciliation hoặc freshness budget có phương án phục hồi.

## 11. TransactionAwareCacheManager và những bảo đảm không nên suy diễn

Spring có cơ chế transaction-aware cache decorator/manager hỗ trợ defer một số `put`/`evict`/`clear` operations đến **after successful transaction commit** khi một Spring-managed transaction synchronization đang hoạt động.

Nhưng **không nên xem nó như distributed transaction**:

- Không áp dụng được nếu code đi ngoài transaction synchronization phù hợp.
- Một số cache operations như immediate put/evict API có semantics riêng; cần kiểm tra đúng Spring version/adapter.
- Sau commit, Redis có thể timeout hoặc application crash; **DB commit vẫn không tự rollback**.
- Caffeine của các JVM khác/CDN không được invalidate tự động.
- TTL, value version và late loader vẫn phải được bảo vệ riêng.
- Các cache operations bị defer có thể làm đổi thời điểm người dùng quan sát value; phải kiểm thử đúng contract.

Nếu muốn test transaction-aware cache, cần xem **thời điểm cache operation xảy ra thật** trước/đúng sau commit, không chỉ assert số lần method `Cache.evict` được gọi bằng mock. Tại cấp integration, dùng Spring transaction manager và cache adapter thật hoặc spy đúng vị trí.

## 12. Không để @Transactional trên test che mất commit thật

Một lỗi phổ biến trong Spring integration tests:

~~~java
@SpringBootTest
@Transactional
class ProductCacheIT {
    @Test
    void shouldInvalidateAfterWrite() {
        service.changePrice(...);
        // Test vẫn nằm trong outer test transaction.
    }
}
~~~

Spring Test thường rollback **outer test transaction** sau test. Do đó:

- Inner `@Transactional(REQUIRED)` method có thể tham gia outer transaction.
- `@TransactionalEventListener(AFTER_COMMIT)` **chưa chạy** khi test assert.
- DB commit thực tế chưa xảy ra dù service method đã return.
- Test vô tình đo việc đọc trong cùng transaction/persistence context, không đo reader độc lập sau commit.
- Annotation `@Commit` có thể thay cleanup behavior nhưng cũng không giải quyết concurrency nếu test vẫn assert trước commit.

**Cách kiểm thử đúng ranh giới:** dùng `TransactionTemplate` hoặc test không có `@Transactional` ở cấp test, thực hiện write trong transaction thực, chờ method commit rồi dùng **transaction/connection đọc độc lập** để assert source và cache.

Trong những test cố tình điều khiển commit, có thể dùng `TestTransaction.flagForCommit()` + `TestTransaction.end()` nếu setup và Spring Test transaction lifecycle thích hợp. Phải biết test có thực sự đang trong transaction và cleanup DB sau đó ra sao.

## 13. Test update commit: nguồn đã mới, cache không được trả v7

Một bài test có cấu trúc **Arrange – Act – Assert**:

~~~text
Arrange:
  DB: product P42 version=7, price=100.
  Redis: physical key product(t7,P42) = v7.
  Caffeine L1: có thể warm v7.
Act:
  Gọi update price=120 qua service Spring proxy thật.
  Transaction COMMIT thành công.
  Chạy/đợi invalidation theo đúng contract.
Assert:
  DB independent read -> version=8, price=120.
  Application GET qua caching facade -> version>=8, price=120.
  Không có response thuộc scope tenant khác.
  Nếu cache fill: entry mới thuộc đúng key/version.
~~~

Nếu contract eventual consistency cho phép trễ 2 giây, test nên dùng polling **có deadline** thay cho assert ngay tại t=0; đồng thời kiểm tra không vượt 2 giây. Tránh `sleep(2000)` rồi hy vọng job đã hoàn tất — sleep cố định vừa chậm vừa dễ flake.

Không chỉ assert `cache.evict(key)` được gọi. Test này phải xác minh **đường đọc thật sau transaction**, gồm cache abstraction/proxy, serializer và key factory.

### Khung JUnit minh họa

~~~java
@Test
void committedUpdateMustNotServeOlderVersion() {
    fixture.insertAndCommit("t7", "P42", 100, 7);
    fixture.warmCache("t7", "P42");

    command.changePrice("t7", "P42", 120);
    ProductSnapshot source =
            fixture.readFromIndependentTransaction("t7", "P42");

    assertEquals(8, source.version());
    assertEquals(120, source.priceMinor());

    ProductSnapshot visible = query.getProduct("t7", "P42");
    assertEquals(8, visible.version());
    assertEquals(120, visible.priceMinor());
}
~~~

`fixture`, `command`, `query` là test collaborators minh họa, không phải API JUnit có sẵn. Test phải quyết định có chờ invalidation event hay không theo contract và xác minh Spring AOP thật sự hoạt động.

## 14. Test rollback của UPDATE: không phát tán v8 chưa commit

~~~text
Arrange:
  DB: P42 v7=100.
  Cache: P42 v7=100.
Act:
  Trong transaction cập nhật price=120, version=8.
  Cố tình ném RuntimeException trước COMMIT để rollback.
Assert:
  DB independent read = v7.
  Ứng dụng GET không bao giờ trả v8 (kể cả từ Redis/Caffeine).
  AFTER_COMMIT invalidation event không chạy.
  Đường đọc vẫn trả v7 nếu contract cho phép cache hợp lệ.
~~~

Ví dụ lỗi có chủ đích:

~~~java
@Transactional
public void updateThenFail(String tenantId, String productId) {
    repository.updatePrice(tenantId, productId, 120);
    publisher.publishEvent(
            new ProductCommitted(tenantId, productId, 8));
    throw new IllegalStateException("Force rollback for test");
}
~~~

Trong mặc định Spring `@Transactional`, **unchecked exception** thường khiến transaction rollback; checked exceptions có quy tắc rollback khác trừ khi cấu hình `rollbackFor`. Vì thế test cần khẳng định **transaction thật sự rollback**, không chỉ `assertThrows`.

Đừng bắt exception **bên trong** transaction rồi vô tình commit:

~~~java
@Transactional
public void badRollbackTest() {
    try {
        repository.updatePrice(...);
        throw new IllegalStateException("planned");
    } catch (IllegalStateException ignored) {
        // Method trả về bình thường: có thể COMMIT!
    }
}
~~~

Mã `...` là pseudocode nhằm minh họa lỗi; không phải method hoàn chỉnh. Tốt hơn là dùng lỗi test rõ ràng hoặc `setRollbackOnly` theo contract và verify source state sau khi transaction kết thúc.

Một test rollback còn phải cân nhắc `@CacheEvict(beforeInvocation=true)`: entry có thể bị xóa dù DB rollback; đây **không tự gây sai value** nếu loader đọc nguồn committed đúng, nhưng gây MISS và có thể tạo stampede. Nếu yêu cầu rollback **không đổi trạng thái cache** vì hiệu năng, assert điều đó riêng; không tự nhầm “evict sau rollback” với “đã phục vụ v8”.

## 15. Test DELETE commit và rollback: không hồi sinh bản ghi đã xóa

**Hard delete** làm nguồn không còn row; **soft delete** có thể giữ row với `deleted=true`/`published=false`, nhưng mọi API public đúng scope vẫn không được trả product đó.

~~~text
Arrange: DB có P42 v7; Redis/Caffeine warm P42 v7.
Act:     DELETE product P42, transaction COMMIT; invalidation hội tụ.
Assert:  DB independent read không còn product public.
         GET qua cached service không trả v7.
         List/search pages không còn P42 sau khi hội tụ.
~~~

Ví dụ JUnit:

~~~java
@Test
void committedDeleteCannotReturnCachedProduct() {
    fixture.insertAndCommit("t7", "P42", 100, 7);
    assertEquals(7, query.getProduct("t7", "P42").version());

    command.deleteProduct("t7", "P42");

    assertTrue(fixture.isDeletedInCommittedSource("t7", "P42"));
    assertThrows(ProductNotFoundException.class,
            () -> query.getProduct("t7", "P42"));
}
~~~

`fixture`, `query`, `command` và `ProductNotFoundException` là test collaborators minh họa, không phải JUnit APIs. Contract có thể trả `Optional.empty()` hoặc HTTP 404 thay vì exception; test cần assert đúng API thật. Với eventual consistency, dùng **polling có deadline** để đo thời gian stale từ commit, không chỉ sleep cố định.

**DELETE rollback:** sau một transaction xóa rồi rollback, nguồn vẫn có P42 v7 và một GET qua cache phải thấy P42 v7 hợp lệ. Việc cache bị evict sớm có thể tạo MISS không cần thiết, nhưng không nhất thiết làm sai value nếu loader đọc nguồn committed. Nếu yêu cầu “rollback không được thay đổi cache state” nhằm tránh tải nguồn, assert riêng số lần evict và hit/miss; đừng nhầm mục tiêu này với correctness.

## 16. Test INSERT commit: không để negative cache che entity mới

Cache penetration protection có thể lưu “không có sản phẩm”:

~~~text
T0 GET P99 -> DB NOT_FOUND; negative cache được tạo.
T1 INSERT P99 version=1 -> DB COMMIT.
T2 GET P99 -> negative cache HIT, trả NOT_FOUND sai.
~~~

Bài test phải **warm negative entry thực sự** rồi mới tạo product; không test `evict` trên một key chưa từng có.

~~~java
@Test
void committedInsertInvalidatesNegativeEntry() {
    assertTrue(query.findProduct("t7", "P99").isEmpty());
    assertTrue(fixture.negativeCacheContains("t7", "P99"));

    command.createProduct("t7", "P99", 150);

    ProductSnapshot source =
            fixture.requireCommittedProduct("t7", "P99");
    ProductSnapshot actual =
            query.findProduct("t7", "P99").orElseThrow();
    assertEquals(source.version(), actual.version());
}
~~~

`NOT_FOUND` chỉ được cache sau khi **nguồn trả lời thành công**, không khi Redis/DB timeout. Khi INSERT rollback, không được cache một v1 chưa commit; negative marker cũ có thể tiếp tục hợp lệ. Cần mở rộng test cho **empty search pages, counts, facets**, vì bản ghi mới có thể xuất hiện trong những query trước đó không chứa nó.

## 17. Integration với Redis thật: Testcontainers và Spring proxy

Unit fake cache không thể chứng minh serializer, TTL, Redis `DEL`, network errors hoặc physical keys. Dùng Redis **cô lập** qua Testcontainers và database test để kiểm tra luồng thật:

~~~java
@Testcontainers
@SpringBootTest
class RedisProductCacheIT {
    @Container
    static GenericContainer<?> redis =
            new GenericContainer<>(
                    DockerImageName.parse("redis:7-alpine"))
                    .withExposedPorts(6379);

    @DynamicPropertySource
    static void redisProps(DynamicPropertyRegistry registry) {
        registry.add("spring.data.redis.host", redis::getHost);
        registry.add("spring.data.redis.port",
                () -> redis.getMappedPort(6379));
    }

    @Autowired ProductCommandService command;
    @Autowired ProductQueryService query;

    @Test
    void commitThenReadReturnsUpdatedVersion() {
        // Warm DB version 7 và Redis cache bằng query qua proxy.
        // Gọi command.changePrice(...) để transaction COMMIT.
        // Quan sát invalidation hoặc version policy theo contract.
        // Assert independent source và query đều version 8.
    }
}
~~~

Ví dụ cần imports, dependencies Testcontainers/JUnit5, Spring Boot test, Redis client, test DB và fixtures ứng dụng. `redis:7-alpine` là tag **minh họa**, không khẳng định đây là version phù hợp hay hiện hành; pin image version theo dự án. Nếu dùng Spring Boot/Spring Data Redis có cấu hình khác, verify properties kết nối **được bind vào RedisConnectionFactory thực**.

Test phải xác minh:
- CacheManager dùng **Redis test container**, không lỡ dùng `ConcurrentMapCache`.
- Có physical key sau warm, biến mất/hết hợp lệ theo policy sau commit.
- Redis serializer hoạt động với `ProductSnapshot`.
- Hai lần GET thông qua bean proxy tạo HIT, không gọi source load lần hai.
- Tenant và key schema đúng; không xóa key của tenant khác.
- Dọn dữ liệu DB/cache/test event giữa tests. **Không dùng Redis production** hoặc `FLUSHALL` trên shared server.

## 18. Spring AOP và key factory: test đường gọi thật

Ở Spring proxy mode, self-invocation có thể bypass `@Cacheable`/`@CacheEvict`:

~~~java
@Service
public class ProductFacade {
    public ProductSnapshot publicGet(String id) {
        return this.cachedGet(id); // Có thể không qua proxy.
    }

    @Cacheable(cacheNames = "productById", key = "#p0")
    public ProductSnapshot cachedGet(String id) {
        return repository.read(id);
    }
}
~~~

Một unit test tạo `new ProductFacade()` không kiểm chứng annotation. Nên inject `ProductQueryService` từ `ApplicationContext`, gọi qua bean và verify repository calls lần đầu/lần HIT. Tách command và query cache beans để tránh self-invocation ngoài ý muốn.

**Cùng key giữa GET và EVICT** là bất biến:

~~~java
public final class ProductCacheKeys {
    public String forProduct(String tenantRef, String productId) {
        return "product:v4:" + tenantRef + ":" + productId;
    }
}

@Cacheable(cacheNames = "productById",
    key = "@productCacheKeys.forProduct(#p0, #p1)")
public ProductSnapshot get(String tenantRef, String productId) {
    return repository.read(tenantRef, productId);
}

@CacheEvict(cacheNames = "productById",
    key = "@productCacheKeys.forProduct(#p0, #p1)")
public void evict(String tenantRef, String productId) {
    // Ví dụ minh họa; phải gọi đúng boundary after-commit.
}
~~~

Không đưa tenantRef/raw PII nhạy trực tiếp vào physical key trong production nếu chính sách không cho phép; dùng opaque/HMAC theo security contract. Quan trọng nhất: reader, writer và evict dùng cùng **key factory, cache name, tenant scope và version**.

Test:
1. Cùng tenant/product → key giống nhau giữa GET/EVICT.
2. Khác tenant, cùng productId → keys khác nhau.
3. Key schema v3/v4 trong rolling deployment → không reuse sai.
4. SpEL parameter order `#p0/#p1` đúng thực tế.
5. `CacheManager` đúng backend khi có nhiều managers.
6. `@CacheEvict` chạy sau transaction commit thực tế, không chỉ sau return của method.

## 19. Late loader: xóa xong nhưng v7 được ghi lại

~~~mermaid
sequenceDiagram
    participant A as Reader A
    participant C as Redis
    participant DB as Database
    participant B as Writer B
    A->>C: GET key
    C-->>A: MISS
    A->>DB: SELECT P42 v7
    DB-->>A: v7
    Note over A: Reader A dừng trước cache SET
    B->>DB: COMMIT P42 v8
    B->>C: DEL key
    C-->>B: ACK
    A->>C: SET key=v7
    Note over C: Stale v7 hồi sinh
~~~

Dùng `CountDownLatch`/barrier để xác định đúng thứ tự:

~~~java
CountDownLatch loaderReadV7 = new CountDownLatch(1);
CountDownLatch allowOldFill = new CountDownLatch(1);

// Hook trong loader của Reader A:
ProductSnapshot old = source.read("t7", "P42");
loaderReadV7.countDown();

if (!allowOldFill.await(3, TimeUnit.SECONDS)) {
    throw new AssertionError("Barrier timed out");
}
cache.put(cacheKey, old);
~~~

Trình tự test: warm nguồn v7 và cache MISS; chạy reader A; chờ latch báo đã đọc v7; writer B COMMIT v8 và xử lý invalidation; nhả latch; GET sau B phải **không trả v7 vượt hợp đồng**. Bảo đảm cleanup executor và latch trong `finally` để test không treo nếu assert thất bại.

Nếu dùng `@Cacheable` và interceptor tự động fill, test hook cần đặt đúng giữa **source read và cache publish** (cache adapter/test double hoặc async completion), không chỉ dừng thread trước khi method chạy.

**Cách bảo vệ cần được test, không chỉ mô tả:** versioned namespace `product:v8:id`, conditional CAS/fencing khi cache PUT, hoặc authoritative read/minimum version nếu yêu cầu. Chỉ một Redis `DEL` sau commit **không đủ chặn** loader cũ.

## 20. Version/generation: ngăn loader cũ đè namespace mới

Một giao thức:

~~~text
T0 activeGeneration(product:t7:P42) = g7.
T1 Reader A capture g7, load v7 rồi bị pause.
T2 Writer B COMMIT v8, publish activeGeneration=g8.
T3 Reader mới chọn key(g8), load v8.
T4 Reader A PUT v7 vào key(g7), không chạm key(g8).
~~~

Test các bất biến:

- Reader capture generation **trước khi query nguồn**, dùng **chính generation đó** để fill.
- Không lấy g8 lúc PUT để gắn nhầm value v7 dưới key g8.
- Reader có minimum version (read-your-writes) không chọn namespace g7 sau g8 publish.
- Out-of-order event g7 không làm activeGeneration quay lùi khỏi g8.
- Cũ g7 được TTL/eviction thu hồi, không giữ mãi dung lượng.
- Registry active version đủ bền/tin cậy; **Redis replication bất đồng bộ** không tự bảo đảm monotonic qua failover.
- Nếu dùng conditional write, compare và put phải **nguyên tử** theo backend/slot có thẩm quyền.

Với list/search query cache, version **một product** không đủ đại diện toàn bộ dataset; cần category/index generation, dependency graph hoặc chấp nhận stale có giới hạn theo nghiệp vụ.

## 21. Multi-instance: Redis L2 đã xóa nhưng Caffeine L1 vẫn cũ

Với hai JVM riêng, xóa Redis không mặc định xóa cache local:

~~~text
JVM A Caffeine L1: P42 v7
JVM B Caffeine L1: P42 v7
Redis L2 shared:  P42 v7

Writer A COMMIT v8:
  Redis DEL P42.
  JVM A invalidate L1.
  JVM B vẫn có v7 nếu chưa nhận event/version.
~~~

~~~mermaid
flowchart LR
    A["Spring A / Caffeine L1"] --> R[("Redis shared L2")]
    B["Spring B / Caffeine L1"] --> R
    W["Writer A COMMIT v8"] --> R
    W --> E["Version/event bus"]
    E --> A
    E --> B
~~~

Một test dùng chung **một Caffeine instance** cho A/B sẽ bỏ sót lỗi. Cần hai `Cache` độc lập, lý tưởng hai Spring contexts/processes, cùng một Redis Testcontainers.

**Ma trận multi-instance:**

1. Warm cả A và B ở v7, xác minh cả hai đọc local HIT.
2. Update COMMIT v8 tại A, evict Redis và L1 A.
3. Chặn event đến B; đo **cửa sổ B tiếp tục trả v7** theo hợp đồng.
4. Thả event hoặc cho B đọc generation mới; B phải ngừng phục vụ v7.
5. Cho B offline đúng lúc phát event, rồi reconnect; TTL/version reconciliation phải hoạt động.
6. Redis DEL timeout ở A: không được coi cả cụm đã invalidate chỉ vì writer thành công.
7. Rolling deployment key schema v3/v4 không dùng lẫn cached representation.
8. Nếu có CDN HTTP, test purge/ETag/Cache-Control **riêng**; Redis DEL không xóa edge caches.

`CompositeCacheManager` không mặc định tạo read-through L1→L2 hoặc invalidation đa JVM. Test phải chạy **multi-tier adapter thực tế**, đo từ source commit đến lần cuối reader còn nhận stale version.

## 22. Transactional outbox: test crash và replay sau commit

DB commit và Redis invalidation không thuộc một transaction nguyên tử mặc định:

~~~text
T0 DB COMMIT product v8.
T1 Process crash trước Redis DEL.
T2 Redis vẫn có v7; reader có thể HIT v7.
~~~

Với nghiệp vụ yêu cầu **không mất ý định invalidation**, dùng **transactional outbox**: update entity và insert outbox event **trong cùng DB transaction**, sau đó consumer xử lý Redis.

~~~sql
BEGIN;
UPDATE products SET price_minor=120, version=8
 WHERE tenant_id='t7' AND id='P42';
INSERT INTO outbox(event_id, entity_id, version, event_type)
 VALUES('event-8','P42',8,'PRODUCT_CHANGED');
COMMIT;
~~~

SQL chỉ là mô hình minh họa, không phải schema production; cần key/tenant/transaction semantics và idempotency theo thiết kế.

**Test commit thành công:**

- Entity v8 và outbox record v8 cùng được commit.
- Chặn consumer, restart worker: event vẫn pending và có thể replay.
- Cho Redis DEL lỗi một lần; event chưa được đánh dấu xử lý thành công.
- Retry sau đó làm cache hội tụ; source vẫn v8.
- Duplicate event không làm cache regress hoặc nạp sai.
- Đo delivery lag, pending count, retry attempts và last stale served.

**Test rollback:**

- Transaction update v8 + outbox v8 rollback cùng nhau.
- Database vẫn v7, không có event v8 được commit.
- Consumer không được phát invalidation/publish từ transaction đã rollback.
- GET qua cache không trả dữ liệu v8 chưa commit.

**Giới hạn:** outbox làm bền ý định đồng bộ, **không bảo đảm ngay sau DB COMMIT mọi JVM/CDN đã ngừng phục vụ v7**. Với read-after-commit tức thì, phải dùng protocol mạnh hơn (version gate, authoritative read, session minimum version) hoặc hợp đồng stale có giới hạn.

## 23. Kiểm thử event trùng và out-of-order

Hai commits liên tiếp:

~~~text
Committed: v8, rồi v9.
Consumer nhận event v9 trước, v8 sau.
~~~

Nếu consumer cập nhật value trực tiếp:

~~~text
SET cache=v9 (đúng).
SET cache=v8 (sai: stale regression).
~~~

JUnit minh họa:

~~~java
@Test
void olderEventMustNotRegressCacheVersion() {
    consumer.apply(event("t7", "P42", 9, 130));
    consumer.apply(event("t7", "P42", 8, 120));

    ProductSnapshot current = query.getProduct("t7", "P42");
    assertEquals(9, current.version());
}
~~~

`event` là test fixture. Nếu consumer chỉ `DEL`, event cũ đến muộn có thể xóa entry v9 vừa fill: thường gây MISS/tải nguồn, nhưng vẫn có thể tạo race với loader cũ. Nếu dùng generation, active generation **không được giảm từ g9 về g8**.

Test thêm: event v9 đến hai lần; hai consumers chạy đồng thời; timeout sau Redis đã xử lý command nhưng trước ACK; replay từ dead-letter sau nhiều giờ; source version vẫn phải thắng event cũ; tenant t8 có cùng productId không được bị xóa nhầm.

**Idempotent event handling** nghĩa là xử lý lại cùng một event không được tạo trạng thái nghiệp vụ mới ngoài ý muốn. Đồng thời, **authorization** vẫn phải được kiểm tra trước cache HIT ở những đường đọc cần phân quyền; test invalidation không được vô tình bỏ qua security boundary khi gọi trực tiếp repository hoặc cache adapter.

**Quan trọng:** logic `GET version; compare; SET` gồm hai commands riêng **không nguyên tử**. Nếu correctness dựa vào fencing, test cố tình chặn giữa compare và SET để phát hiện interleaving; cần CAS/script hoặc transaction protocol phù hợp trên đúng Redis node/slot.

## 24. List/search invalidation: kiểm thử cả query trước đó không chứa entity

Sau UPDATE:

~~~text
Trước: P42 ở category=office, price=100.
Sau:   P42 sang category=books, price=250.
~~~

Các kết quả bị ảnh hưởng:

- Product detail P42.
- List category **office** (P42 đi ra).
- List category **books** (P42 đi vào).
- Price range 0–150 và 200–300.
- Sort theo price/updatedAt, trang hiện tại và hàng xóm.
- Total count, facets theo category/status/brand.
- Public search không được trả draft/unpublished items.
- Search index membership/ranking và query generations.
- Negative/empty search page trước đó chưa chứa P42.

**Chỉ invalidation các pages đang chứa P42 là thiếu**: query trước đây không chứa P42 có thể phải đưa nó vào sau update.

| Mutation | Cache cần test | Oracle |
| --- | --- | --- |
| Category move | Old và new category list | P42 rời old, xuất hiện ở new |
| Price change | Sorted pages 0/1 | Total order, không duplicate theo snapshot contract |
| Unpublish | Public list/search | Không lộ draft |
| INSERT | Empty search | Không negative-cache che result mới |
| DELETE | Facets/count | Counts theo nguồn mới |
| Relevance policy change | Ranked search pages | Key/namespace policy version mới |
| Index refresh lag | DB v8, index g7 | Không publish key g8 chứa result g7 |

Khi dùng dataset/index generation, **chỉ công bố active generation mới sau khi representation/index tương ứng đã queryable**. Test trì hoãn index consumer rồi yêu cầu cache fill để phát hiện việc bump generation quá sớm.

## 25. Rollback khi sửa nhiều entity, list và count

Một transaction có thể sửa nhiều rows:

~~~text
BEGIN:
  P42 moved office -> books.
  P51 unpublished.
  Category counts updated.
ROLLBACK:
  P42 vẫn ở office.
  P51 vẫn public.
  Counts trở lại như trước.
~~~

Nếu cache `put`/invalidate ngay giữa transaction, reader khác có thể nhận **một phần kết quả chưa commit** hoặc bị MISS hàng loạt khi DB chưa sẵn sàng.

Một integration test cần:

1. Warm entity detail, category page, count và facets ở bản nguồn trước transaction.
2. Bắt đầu write transaction, sửa nhiều rows rồi dùng latch **dừng trước COMMIT**.
3. Dùng **reader connection/transaction độc lập** đọc qua cache; không được thấy state chưa commit theo isolation contract.
4. Buộc ROLLBACK và xác minh nguồn đã giữ P42/P51/count như trước.
5. Query lại qua từng cache family; không trả mix state của transaction thất bại.
6. Outbox record của batch rollback cùng transaction, không có publish generation mới.
7. Nếu `@CachePut` chạy trước commit, test phải phát hiện cached value chưa commit.
8. Nếu chỉ có early eviction gây MISS nhưng nguồn trả đúng, phân loại lỗi **hiệu năng** riêng với lỗi **dữ liệu**.

**Isolation level matters:** dưới READ COMMITTED, reader khác không được thấy uncommitted writes; dưới snapshot isolation, transaction reader có thể giữ snapshot cũ theo contract. Test không được vô tình đọc trong cùng JPA persistence context với writer vì sẽ làm sai oracle.

## 26. Redis DEL/SET timeout: kiểm thử trạng thái không chắc chắn

Hai khả năng khi `DEL` timeout:

~~~text
A. DEL chưa tới Redis, key vẫn còn.
B. DEL đã xử lý trên Redis, ACK bị mất, client timeout.
~~~

Tương tự với `SET`: Redis có thể đã lưu snapshot nhưng client vẫn báo timeout.

| Inject lỗi | Điều cần kiểm tra |
| --- | --- |
| Chặn trước DEL | Có retry/reconcile sau commit, không đánh dấu xong sớm |
| Mất ACK sau DEL | Không mặc định key còn tồn tại; replay không làm corrupt |
| Consumer chết trước publish | Outbox còn pending |
| Mất ACK sau SET | Retry có version/fencing đúng |
| Redis failover mất write chưa replicate | Đọc nguồn/version không regress |
| B không nhận L1 invalidation | TTL/version reconciliation theo SLA |
| Network hồi phục sau partition | Backlog không tạo retry storm hoặc stale regression |

Lỗi Redis timeout **khác MISS**. Test phải kiểm tra cả `CacheErrorHandler` hoặc cache adapter fallback: khi Redis lỗi, có thể đọc nguồn với bulkhead/rate limit theo SLO, **không cache lỗi DB thành NOT_FOUND**.

Một `DEL` replay muộn có thể xóa value mới vừa fill; không nhất thiết gây dữ liệu sai, nhưng gây MISS/stampede. Nếu hợp đồng đòi mạnh hơn, dùng version namespace hoặc conditional invalidation. Đo **source QPS, retry amplification, p95/p99 và stale-read lag** bên cạnh outcome của từng Redis operation.

## 27. Negative cache và DELETE/INSERT theo hai chiều

| Entry ban đầu | Mutation | DB sau transaction | Đường cache phải cho |
| --- | --- | --- | --- |
| Positive P42 v7 | DELETE commit | P42 không còn | Không trả v7 |
| Positive P42 v7 | DELETE rollback | P42 v7 còn | Trả v7 hợp lệ |
| Negative P99 | INSERT commit | P99 v1 có | Không trả NOT_FOUND cũ |
| Negative P99 | INSERT rollback | P99 vẫn không có | Không cache positive v1 |
| Positive P42 v7 | UPDATE commit v8 | P42 v8 | Không trả v7 vượt SLA |
| Positive P42 v7 | UPDATE rollback | P42 v7 | Không trả v8 chưa commit |
| Denied User A | Permission policy đổi | Access scope khác | Không dùng negative của A cho User B |

**Phân biệt Redis nil, Spring cached null và negative marker.** Với Spring `Cache.get(key)`, một `ValueWrapper` khác null có thể chứa cached-null hợp lệ; wrapper null mới là MISS theo API này. Đừng biến Redis ERROR hoặc DB timeout thành negative result.

Một race quan trọng khác:

~~~text
T0 Reader A load NOT_FOUND từ DB, bị pause trước cache fill.
T1 Writer INSERT P99 v1, COMMIT và evict negative key.
T2 Reader A tiếp tục, ghi NOT_FOUND vào cache sau eviction.
~~~

Lặp bài test **late-loader** cho cả **positive** và **negative** values. Nếu một endpoint liên quan account existence, negative cache còn cần bảo vệ user enumeration, quyền truy cập và retention riêng.

## 28. Test TTL và stale budget: không thay thế test transaction

Có hệ thống chủ ý chấp nhận eventual consistency trong một cửa sổ, ví dụ public catalog stale không quá 30 giây. Khi đó test cần đo:

\[
T_{\mathrm{observedStaleness}}=
T_{\mathrm{lastObservedStale}}-T_{\mathrm{sourceCommit}}.
\]

Nếu chỉ probe mỗi 5 giây, phép đo có **độ phân giải giới hạn**; không thể tuyên bố chắc chắn không có stale trong khoảng giữa probes. Với pipeline nhiều JVM/CDN có thể cần probes ở mọi vùng, hoặc kiểm tra watermark/active generation có thẩm quyền.

Bộ test:

- Dùng fake clock/ticker của Caffeine để điều khiển `expireAfterWrite` mà không sleep.
- Redis TTL chạy ở test container; dùng polling với deadline thay cho assert tại đúng một mili-giây.
- Sau UPDATE commit, stale loader không được làm mới TTL của v7 vô hạn.
- L1 TTL, L2 TTL và CDN `Cache-Control` được đánh giá **cùng chuỗi thời gian**, không mặc định TTL Redis là toàn hệ.
- Redis outage → cache ERROR khác MISS, fallback có rate limit/bulkhead.
- DB/search timeout không trở thành `NOT_FOUND`.
- Sau failover, Redis L2 cũ không được promote lên Caffeine L1 nếu policy không cho phép.
- Nhiều hot keys hết hạn cùng lúc → kiểm tra chống stampede (coalescing, jitter, source QPS).

TTL **không bảo vệ transaction rollback**: nó chỉ đặt thời hạn một số cache entries, không làm data chưa commit trở thành hợp lệ.

## 29. Chọn công cụ điều khiển concurrency để test không flake

| Công cụ | Dùng khi nào | Sai lầm cần tránh |
| --- | --- | --- |
| `CountDownLatch` | Dừng reader/writer tại mốc xác định | Không đặt timeout; test treo mãi |
| `CyclicBarrier` | Nhiều threads phải cùng tới một mốc | Broken barrier không được cleanup |
| `CompletableFuture` | Async loader/consumer và join có deadline | `join()` vô hạn, không hủy executor |
| Fake Caffeine Ticker | Kiểm thử TTL/age trong JVM | Nhầm fake time với DB/network time |
| Test Clock/Instant | Kiểm thử `now`/generation policy | Dùng wall-clock không ổn định |
| TransactionTemplate | Chủ động commit/rollback | Test outer transaction che commit |
| TestTransaction | Điều khiển Spring Test transaction lifecycle | Không biết test có active transaction hay không |
| Testcontainers Redis | Redis GET/SET/DEL/TTL/serializer thật | Dùng shared Redis hoặc thiếu cleanup |
| Network fault proxy | Timeout/connection break/ACK loss | Confuse RST với silent timeout |
| Embedded DB/test DB | Deterministic fixture | Test DB isolation khác production |
| Observability probes | Stale/read version theo thời gian | Kết luận vượt độ phân giải sample |

Ví dụ test concurrency có deadline rõ:

~~~java
Future<ProductSnapshot> reader = executor.submit(
        () -> query.getProduct("t7", "P42"));
assertTrue(loaderReadV7.await(3, TimeUnit.SECONDS));

command.changePrice("t7", "P42", 120);

allowOldFill.countDown();
ProductSnapshot result = reader.get(3, TimeUnit.SECONDS);
assertNotNull(result);
~~~

Dòng này chỉ là **khung điều phối**, chưa bao gồm việc chặn ở cache PUT thật. `result` của reader A có thể là v7 nếu nó đã đọc trước commit, tùy contract; assert correctness phải tập trung vào **một GET mới sau B commit**, không tự bắt A phải nhận v8 ở một operation bắt đầu trước khi B ghi.

Nên dùng `try/finally` để release latch và shutdown executor ngay cả khi test thất bại; không dùng sleep ngẫu nhiên hoặc `await()` không timeout trong CI.

### Cách viết oracle chính xác

Một oracle phải đọc **DB/source independent transaction sau commit** và nắm source version, không lấy expected từ cùng cache đang được test. Với list/search, oracle cần so **membership, sort order, paging metadata, permission scope và source/index generation** theo hợp đồng.

## 30. Ma trận kiểm thử tích hợp tối thiểu trước release

Một bộ kiểm thử nên bao phủ **đúng ba trục**: thao tác nghiệp vụ, kết quả giao dịch và môi trường/failure mode.

| Case | Trạng thái nguồn | Cache trước | Hành động | Assert quan trọng |
| --- | --- | --- | --- | --- |
| U1 | P42 v7 | Positive v7 | UPDATE v8 COMMIT | GET sau hội tụ không còn v7 |
| U2 | P42 v7 | Positive v7 | UPDATE v8 ROLLBACK | DB v7, cache không phục vụ v8 |
| D1 | P42 v7 | Positive v7 | DELETE COMMIT | GET NOT_FOUND, list không còn P42 |
| D2 | P42 v7 | Positive v7 | DELETE ROLLBACK | DB/GET còn v7 |
| C1 | P99 absent | Negative | INSERT COMMIT v1 | GET trả v1, không HIT negative |
| C2 | P99 absent | Negative | INSERT ROLLBACK | DB vẫn absent, không positive v1 |
| R1 | P42 v7 | MISS, loader pending v7 | UPDATE COMMIT v8, loader fill muộn | GET sau B không regress v7 |
| R2 | P99 absent | Pending negative load | INSERT v1, negative fill muộn | GET sau B không NOT_FOUND giả |
| M1 | P42 v7 | L1 A/B và Redis v7 | UPDATE COMMIT tại A | B hội tụ trong SLA |
| E1 | P42 v7 | Redis v7 | Event lost/retry | Outbox bền, cache hội tụ |
| E2 | P42 v7 | Redis v7 | v9 event tới trước v8 | Không regress version |
| F1 | P42 v7 | Redis v7 | DEL timeout sau ACK loss | Retry/reconcile, state đúng |
| F2 | P42 v7 | Redis down | UPDATE COMMIT v8 | Fallback bounded, không trả sai quyền |
| Q1 | Product đổi category | Hot list+facets | UPDATE COMMIT | Old/new lists và counts đúng |
| Q2 | Index g7 | Search page g7 | Publish g8 chậm | Không cache g7 dưới key g8 |
| S1 | Tenant t7/t8 | Cùng productId | t7 UPDATE/DELETE | Không evict hoặc HIT dữ liệu t8 |
| P1 | Role editor | Cached draft | Revoke quyền | Không phục vụ draft theo policy |
| T1 | P42 v7 | TTL ngắn | UPDATE COMMIT | Stale window không vượt contract |

**Hai lớp assert:**

- **Kỹ thuật:** transaction commit/rollback thật, eviction event/Redis command, key version/TTL/serializer, số retries.
- **Người dùng/nguồn:** response đúng version, tenant, membership/sort, không có uncommitted value, stale interval trong hợp đồng, source QPS không vượt budget.

Nếu case U1 pass nhưng R1 fail, hệ thống vẫn không đáp ứng hợp đồng strong trên đường GET mới. Vì vậy **chỉ có happy-path tests không đủ**.

## 31. Observability và chỉ số kiểm chứng invalidation

Một event invalidation nên có metadata vận hành không nhạy:

~~~text
eventType=PRODUCT_CHANGED
cacheFamily=productById
sourceVersion=8
decision=INVALIDATE
deliveryAttempt=2
outcome=SUCCESS
~~~

**Không đưa raw token, email, cache key nhạy hoặc từng productId làm metrics label**. Dùng aggregate theo event/cache family, error class, region, policy version. Với tracing có sampling và quyền phù hợp, có thể dùng opaque correlation ID để nối source transaction với consumer.

| Metric | Vì sao cần? |
| --- | --- |
| `cache_invalidation_total{outcome=...}` | Đếm success/failure/retry |
| `cache_invalidation_duration` | Đo thời gian operation DEL/evict |
| `outbox_pending` | Sự kiện chưa được giao |
| `outbox_delivery_lag` | Trễ từ commit đến xử lý |
| `stale_read_total` | Số lần phát hiện stale theo sample/probe |
| `cache_version_mismatch_total` | Giá trị trong cache khác source/version |
| `source_load_total` | Tải nguồn khi invalidation gây MISS |
| `cache_hit_miss_error_total` | Phân biệt cache lạnh và Redis lỗi |
| `l1_invalidation_lag` | Multi-JVM local cache hội tụ |
| `redis_error_total` | Failover/timeout/serialization failures |
| `cache_eviction_count` | Áp lực dung lượng, ảnh hưởng HIT |
| `http_request_p95_p99` | Tác động người dùng khi thay đổi |

**Không lấy thời gian Redis DEL làm toàn bộ consistency lag.** Đối với một nghiệp vụ yêu cầu sau commit mọi read mới thấy version mới, cần kiểm chứng đường GET sau commit; nếu eventual, đo source commit → thời gian cuối còn phục vụ stale (theo giới hạn độ phân giải probe).

Khi chạy test, assert **counters tăng đúng** trên scenario COMMIT/ROLLBACK và không có invalidation event từ transaction rollback; đừng chỉ quan sát một dashboard đẹp.

## 32. Case study: PATCH giá thành công nhưng cache vẫn trả giá cũ

Một hệ thống catalog dùng Spring Boot, Redis L2 và Caffeine L1 ở 8 replicas. DB là source of truth, các trang danh sách search được lập chỉ mục bất đồng bộ.

**Sự cố ghi nhận:**

~~~text
T0 GET P42 ở JVM B -> Caffeine HIT price=100,v7.
T1 Admin PATCH P42 -> DB COMMIT price=120,v8.
T2 JVM A gọi Redis DEL P42 -> ACK.
T3 JVM A local Caffeine invalidate P42.
T4 JVM B chưa nhận event -> GET P42 vẫn price=100,v7.
T5 Một search loader ở JVM C lấy index g7 trước publish g8.
T6 Loader ghi search page cũ vào Redis sau một lần DEL.
~~~

Một test đơn giản `assert(redis.get(key)==null)` tại T3 có thể PASS trong khi người dùng ở JVM B vẫn thấy v7 và search page tại JVM C bị “hồi sinh”.

**Kế hoạch test và chỉnh thiết kế:**

1. Dùng **2+ JVM cache instances**, Redis Testcontainers và một DB test, nạp v7 ở cả A/B.
2. Tạo `ProductSnapshot.version` và query result `indexGeneration` để có oracle rõ ràng.
3. PATCH qua Spring proxy thật, xác nhận DB COMMIT v8 bằng independent connection.
4. Chặn event đến JVM B; đo B phục vụ stale và kiểm tra contract. Không nhầm Redis DEL ACK với toàn cụm hội tụ.
5. Đặt version registry hoặc invalidation fanout đáng tin, rồi test B reconnect sau khi lỡ event.
6. Chặn reader C ở mốc **đọc g7 trước PUT**; publish g8; nhả loader và bảo đảm không ghi g7 vào namespace g8.
7. Với list/search, test cả những pages P42 đi ra/đi vào, count/facets và index publish lag.
8. Bổ sung outbox cho ý định invalidate không được mất khi process crash sau commit.
9. Test rollback PATCH: không sinh product v8 hoặc event v8; GET vẫn trả v7.
10. Inject Redis DEL timeout/ACK loss; ghi nhận `UNKNOWN` chứ không khẳng định command chưa xảy ra.
11. Đo source QPS, cache HIT/MISS, invalidation lag và HTTP p95/p99 trong test/failure window.
12. Canary trên workload thực sau khi hoàn tất các vòng triển khai phù hợp; không coi kết quả test đơn lẻ là bảo đảm không còn lỗi.

**Bài học:** invalidation correctness là tính chất **end-to-end xuyên transaction, nhiều cache layers, index và đường read**. Một lần gọi `Cache.evict()` thành công chỉ là một tín hiệu nhỏ.

## 33. Những anti-pattern khi viết test vô hiệu hóa cache

| Anti-pattern | Lỗ hổng test | Cách thay |
| --- | --- | --- |
| Chỉ verify `evict(key)` được gọi | Không biết transaction đã commit hoặc reader có còn HIT cũ | Assert source + cached GET sau commit |
| Đặt `@Transactional` trên test rồi assert AFTER_COMMIT | Outer transaction thường chưa commit | TransactionTemplate/TestTransaction đúng lifecycle |
| Chỉ dùng `ConcurrentMapCache` | Không thấy Redis serialization/network/failover | Integration Redis Testcontainers |
| Test chỉ có một Caffeine instance | Không thấy stale L1 của JVM khác | Hai contexts/instances |
| Chỉ test UPDATE happy path | Bỏ DELETE, INSERT, negative cache, rollback | Ma trận operations × outcomes |
| Dùng `sleep(500)` để mô phỏng race | Flaky, không chắc có interleaving | Latch/barrier/controllable hook |
| Chỉ assert Redis key absent | Có thể key sai hoặc GET vẫn stale từ L1 | Assert physical key và response |
| Rollback test chỉ `assertThrows` | Exception có thể bị catch, transaction vẫn commit | Independent DB read sau transaction |
| Assume `beforeInvocation=false` là after commit | AOP advice order khác transaction boundary | Verify commit-time behavior |
| Assume `AFTER_COMMIT` event delivery bền | Crash có thể mất in-memory event | Outbox/replay tests |
| Event cũ overwrite cache mới | Source regression khi delivery out-of-order | Atomic version fence |
| DELETE entity key nhưng bỏ list | List/facets vẫn stale | Dependency/index generation tests |
| Negative cache được coi Redis nil | Không phân biệt NOT_FOUND/ERROR | Explicit negative marker/source outcome |
| TTL là bằng chứng rollback đúng | Uncommitted value vẫn có thể được cache | Kiểm tra chưa commit không lộ |
| Chỉ test một tenant | Có thể trộn/xóa nhầm scope | Cross-tenant isolation |
| Source oracle đọc cùng transaction writer | Có thể thấy state chưa commit | Independent transaction/connection |
| Redis timeout được tính MISS | Che lỗi và source overload | ERROR outcome/fault injection |
| Không dọn test Redis/Caffeine | Test order-dependent/flaky | Namespace/fixture cleanup |
| Skip source QPS/latency metrics | Invalidation đúng nhưng tạo stampede | Monitor p95/p99 và source load |
| Kiểm thử rollback bằng cache key hardcoded khác key factory | Bỏ sót key mismatch | Dùng factory thật, verify physical key |

## 34. Checklist hoàn thiện trước khi giao bài kiểm thử

~~~yaml
# Phiếu kiểm tra kiến trúc minh họa, không phải cấu hình Spring chạy trực tiếp.
service: DATA_CACHING
chapter: Kiểm thử
topic: Kiểm thử vô hiệu hóa sau ghi, xóa và rollback
contract:
  consistency: declared-per-use-case
  allowedStaleWindow: defined
  readYourWrites: explicit-when-required
  sourceOfTruth: database-or-authoritative-service
fixtures:
  tenantIsolation: yes
  entityVersion: monotonic
  positiveAndNegativeCache: warm-before-mutation
  independentSourceOracle: required
transactions:
  commitActuallyOccursInTest: yes
  rollbackVerifiedFromIndependentRead: yes
  postCommitEvictionBoundary: verified
  afterCommitEventDelivery: tested
operations:
  - update-commit-rollback
  - delete-commit-rollback
  - insert-commit-rollback
  - permission-revocation
  - list-search-membership
  - count-facets
concurrency:
  lateLoader: controlled-by-latches
  oldEventReplay: tested
  duplicateOutOfOrderDelivery: tested
  versionCompare: atomic-if-used
distributed:
  redisPhysicalKeys: tested
  caffeineTwoJvms: tested
  missedInvalidation: recovery-tested
  outboxCrashRetry: if-required
resilience:
  redisDelSetUnknownOutcome: tested
  sourceFallback: bounded
  ttl: not-substitute-for-commit-correctness
observability:
  - source-and-cache-version
  - invalidation-success-failure
  - delivery-and-stale-lag
  - source-qps
  - api-p95-p99
privacy:
  noRawKeyOrPersonalLabels: yes
validation:
  - deterministic-and-cleanup-safe
  - no-SLEEP-based-concurrency-asserts
  - no-uncommitted-data-on-read
  - no-stale-revival-after-commit
~~~

Đối chiếu các câu hỏi:
1. Hợp đồng nào áp dụng: read-after-commit, read-your-writes hay eventual có SLA?
2. Cache key và cache name có đồng nhất giữa GET, PUT và EVICT?
3. Test source đã commit thật chưa, hay đang trong `@Transactional` của JUnit/Spring Test?
4. Rollback đã xác minh bằng **independent source read**, hay chỉ bằng exception?
5. Redis/Caffeine/HTTP caches có được test theo đúng các tầng đang chạy production?
6. Có hai JVM L1 và tình huống một JVM bỏ lỡ invalidation event chưa?
7. Đã test positive + negative cache sau INSERT/DELETE chưa?
8. Có loader đang chờ trước SET và event đến không đúng thứ tự chưa?
9. Đã test outbox retry/replay/crash nếu kiến trúc phụ thuộc durable delivery chưa?
10. Đã test price/category/status change ảnh hưởng list/search/totalCount/facets chưa?
11. Mỗi test có bounded timeout/latch cleanup để không treo CI?
12. Dưới Redis outage, cache ERROR khác MISS và fallback source có ngân sách?
13. Sau update, source version/generation và cache read có được đối chiếu?
14. Metrics có đo stale lag, invalidation errors, source QPS và HTTP p99?
15. Có test cross-tenant/permission isolation để eviction không rò dữ liệu?
16. Bài test đang assert cái gì **người dùng thực sự thấy**, ngoài command/counter?

## 35. Câu hỏi tự kiểm tra

1. Tại sao một bài test chỉ verify `Cache.evict(key)` được gọi không đủ để khẳng định invalidation đúng?
2. `@CacheEvict(beforeInvocation=false)` khác `@TransactionalEventListener(AFTER_COMMIT)` ở điểm nào?
3. Vì sao Spring test gắn `@Transactional` có thể khiến AFTER_COMMIT listener chưa chạy khi assert?
4. Làm sao kiểm tra một transaction UPDATE thật sự rollback chứ không chỉ ném exception?
5. UPDATE v7→v8 commit cần assert những phiên bản nào ở DB, Redis và HTTP GET?
6. DELETE commit và DELETE rollback phải khác nhau ra sao ở cached GET?
7. INSERT mới có thể bị negative cache che trong trường hợp nào?
8. Vì sao một negative loader bắt đầu trước INSERT commit có thể gây NOT_FOUND sau commit?
9. `beforeInvocation=true` có thể làm cache MISS ngay cả khi DB rollback không?
10. Kể tên ít nhất ba lỗi không phát hiện được bằng `ConcurrentMapCache`.
11. Vì sao phải gọi Spring bean qua proxy thay vì `this.cachedGet()` trong test?
12. Những rủi ro nào khi `@Cacheable` và `@CacheEvict` dùng key factory khác nhau?
13. Vì sao Redis DEL ACK không chứng minh Caffeine L1 trên mọi JVM đã xóa?
14. Làm cách nào kiểm thử JVM bỏ lỡ invalidation event khi offline?
15. Late-loader race có thứ tự các bước như thế nào?
16. Cách nào bảo vệ cache v8 khỏi loader v7 ghi sau: generation key hay conditional version publish?
17. Vì sao source version của một product không đại diện cho toàn bộ search query result?
18. Outbox trong DB giúp gì khi process crash ngay sau commit?
19. Outbox có tự tạo read-after-commit tức thì trên mọi JVM không?
20. Nếu event v9 đến trước v8, test cần assert active version như thế nào?
21. Retry Redis SET sau timeout có luôn an toàn không?
22. `DEL` replay có thể làm giảm hiệu năng dù không làm sai value thế nào?
23. Nếu product đi từ office sang books, vì sao phải invalidate cả hai category scopes?
24. Trong một list sort theo giá, chỉ xóa page từng chứa product có đủ không?
25. Nếu search index vẫn ở g7, vì sao không được publish active generation g8 quá sớm?
26. Vì sao cần nguồn oracle dùng connection/transaction khác writer?
27. `CountDownLatch` tốt hơn sleep cho test race ở điểm nào?
28. Fake Caffeine Ticker và Redis TTL test container khác nhau ra sao?
29. Khi Redis unavailable, fallback nguồn cần giới hạn gì để không gây cache stampede?
30. Làm sao phân biệt lỗi correctness và hit rate giảm do early eviction khi rollback?
31. Hãy thiết kế test cho permission revoke mà user vẫn còn cache entry từ role cũ.
32. Bài test nào chứng minh một query trước đây empty sau INSERT đã thấy product mới?
33. Nếu hệ thống chỉ hứa stale ≤30s, nên đo độ cũ từ mốc nào và với độ phân giải probe nào?
34. Trong case study hai JVM, hãy mô tả lý do GET từ JVM B vẫn stale dù Redis đã DEL.
35. Hãy viết kế hoạch kiểm thử gồm happy path, rollback, race, distributed failure và observability cho một `ProductService`.

## 36. Kết luận: kiểm thử trạng thái người đọc thấy sau ranh giới giao dịch

**Kiểm thử vô hiệu hóa sau ghi, xóa và rollback** là phép kiểm tra đúng đắn xuyên transaction, key identity, cache layer, event delivery và đường đọc thực tế. **UPDATE/DELETE/INSERT commit** phải làm cached result hội tụ theo hợp đồng; **rollback** không được làm phát tán bản chưa commit; negative cache, list/search và permission scope cũng phải được kiểm tra. `@CacheEvict` chạy xong không đồng nghĩa đã hoàn thành một giao dịch nhất quán trên DB, Redis, Caffeine và CDN.

Trong **DATA_CACHING**, hãy kết hợp unit tests cho invalidation decision, Spring integration tests cho commit/rollback và AOP, Redis Testcontainers cho physical cache operations, multi-instance tests cho Caffeine L1, latch/barrier tests cho stale loader, outbox/retry tests cho delivery và source oracle theo version/generation. Đo **stale-read lag, source QPS, hit/miss/error, p95/p99, eviction và memory** để biết invalidation đúng nhưng có làm hệ thống chậm hoặc quá tải không.

**Một bộ kiểm thử cache đáng tin không chỉ xác nhận lệnh xóa đã được gọi; nó chứng minh mọi lượt đọc mới theo đúng hợp đồng đều nhận trạng thái nguồn hợp lệ sau commit, không nhìn thấy thay đổi đã rollback và không bị bản cũ hồi sinh do race hoặc lỗi phân tán.**
