# Kiểm thử cuộc đua nạp dữ liệu với cập nhật nguồn

> **Module:** DATA_CACHING · **Chương:** Kiểm thử
>
> Cache-aside, Caffeine, Redis và Spring Cache đều giúp giảm độ trễ khi những lần đọc sau không cần truy vấn database. Nhưng cache không nằm trong cùng một giao dịch với nguồn dữ liệu. Một request có thể **đọc snapshot cũ**, tạm dừng trước khi ghi cache, trong khi request khác **commit giá trị mới và invalidate cache**, sau đó request đầu tiên hoàn tất và **đưa dữ liệu cũ trở lại cache**. Sự cố này thường được gọi là *stale repopulation*, *stale cache fill* hoặc *read–write race*. Không thể chứng minh hệ thống an toàn bằng test “đọc hai lần chỉ gọi DB một lần”; phải chủ động sắp xếp lịch thực thi để sự cạnh tranh xảy ra, rồi kiểm tra một bất biến về revision/độ mới.
>
> Bài thực hành cách xác định lịch race, viết test Java/JUnit bằng latch/barrier thay vì sleep, phân biệt concurrency của cache provider với tính nhất quán dữ liệu, áp dụng versioned keys, revision fences, compare-and-set và transaction-aware invalidation, rồi kiểm thử trong hệ thống nhiều pod, có read replica, CDC và nhiều tầng cache. Các đoạn mã minh họa là đơn vị học tập; khi đưa vào dự án thật cần thích ứng với phiên bản Java/Spring/Caffeine/Redis/DB và kiểm thử tích hợp tương ứng.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Diễn tả chính xác race giữa **cache miss → read source → cache put** và **source update → commit → invalidate** bằng một lịch xen kẽ có điểm chặn.
2. Phân biệt **thứ tự nghiệp vụ** (*happens-before* của các bước quan sát), **atomicity** của một thao tác cache, **tính cô lập transaction** của database và **freshness contract** của request.
3. Xây dựng một test deterministic bằng `CountDownLatch`, `CyclicBarrier`, `CompletableFuture` hoặc điểm móc kiểm thử; không phụ thuộc vào `Thread.sleep()` để hy vọng race xuất hiện.
4. Xác định oracle kiểm thử: một reader yêu cầu revision 42 **không nhận rev41**, hoặc một write đã commit phải được nhìn thấy trong giới hạn commit-to-visible được phê duyệt.
5. Test không chỉ một entity ID mà cả **negative cache, danh sách query, sort/page/count, multi-key/multi-tenant** và các dữ liệu ảnh hưởng quyền hoặc giao dịch.
6. Hiểu giới hạn của `Cache.get(key, loader)` của Caffeine, `@Cacheable(sync=true)` của Spring và atomic `SET`/Lua của Redis: chúng không tự bảo đảm nguồn đã mới sau một commit ở DB.
7. Viết test cho versioned namespace/epoch, minimum revision, revision fence và CAS; nhận diện việc xóa cả fence làm mất bảo vệ.
8. Kiểm thử read replica lag, external SQL/ETL bypass ORM, outbox/CDC event đến muộn và các Caffeine L1 riêng trên nhiều pod.
9. Dùng load test/stress test để đo tần suất, nhưng lấy **lịch được điều phối và bất biến rõ** làm bằng chứng tái lập cho lỗi logic.
10. Liên hệ kết quả test với TTL, invalidation, chống cache stampede, source QPS, p99, dung lượng và stale violations trong vận hành DATA_CACHING.

**Câu hỏi trung tâm:** Sau khi nguồn xác nhận đã commit revision mới và cơ chế invalidation thông báo hoàn thành, một loader bắt đầu trước commit còn có thể ghi giá trị cũ vào cache đang được reader mới sử dụng hay không?

## 2. Mô hình cơ bản và thuật ngữ cần nhất quán

### 2.1. Cache-aside không tạo transaction chung với nguồn

Một lối triển khai phổ biến:

~~~text
READ:
  value = cache.get(key)
  if value != null: return value
  snapshot = db.read(key)
  cache.put(key, snapshot)
  return snapshot

WRITE:
  db.update(key, newValue)
  db.commit()
  cache.invalidate(key)
~~~

Từng thao tác có thể đúng khi chạy riêng. Lỗi nảy sinh vì **đọc nguồn** và **đặt cache** không cùng một điểm nguyên tử với commit/evict.

| Thuật ngữ | Nghĩa trong bài | Điểm dễ nhầm |
| --- | --- | --- |
| Source of truth | DB primary/service chịu trách nhiệm quyết định committed state | Read replica có thể chậm dù cache vừa miss |
| Snapshot revision | Số phiên bản nguồn gắn với một bản đọc, có ordering trong scope cụ thể | `cachedAt=now` không thay được revision |
| Cache fill | Đưa snapshot vào Caffeine/Redis sau khi đọc nguồn | Hoàn tất muộn có thể ghi lùi |
| Invalidation | Xóa/đánh dấu hết hiệu lực bản cache sau thay đổi | Xóa thành công không cấm future PUT của loader cũ |
| Stale repopulation | Old loader điền giá trị cũ sau invalidation | Khác với stale hit còn tồn tại từ trước |
| Single-flight | Gộp nhiều loads cùng key | Không chứng minh nguồn mới hoặc chặn old loader so với writer |
| Revision fence | Mốc không cho ghi/đọc snapshot thấp hơn revision đã biết | Xóa fence cùng key tạo lỗ hổng |
| Dataset epoch | Phiên bản namespace cho nhóm query/tenant | Epoch metadata phải mới và không được giảm |
| Commit-to-visible | Thời gian từ commit đến khi reader trong phạm vi quy định quan sát bản mới | Không đồng nghĩa thời gian TTL hoặc cache put age |

### 2.2. Race khác stale hợp lệ

Một catalog UI có thể cho phép dữ liệu cũ trong 30 giây, nhưng bước **xác nhận giá, giữ tồn kho, thu hồi quyền** có thể yêu cầu quyết định theo state tại nguồn. Test cần xác định **bước đang kiểm chứng** trước khi khẳng định một stale read là bug. Ví dụ test mạnh có điều kiện `minimumRevision=42` phải bảo đảm result không thấp hơn 42; test eventual cần đo thời gian hội tụ theo SLO, không áp linearizability cho mọi cache.

### 2.3. Atomicity cục bộ không suy ra tính đúng đắn xuyên DB/Redis

Redis `SET` thực thi nguyên tử đối với một key tại Redis, và Caffeine bảo đảm các API thread-safe trong một instance. Nhưng không hệ thống nào biết DB vừa commit gì nếu không có revision/fence/event. Một thao tác cache put nguyên tử vẫn có thể **ghi nguyên tử một giá trị đã cũ**.

## 3. Lịch race kinh điển: loader cũ hoàn tất sau invalidation

### 3.1. Một interleaving gây lỗi

~~~mermaid
sequenceDiagram
    participant A as Reader A
    participant C as Cache
    participant D as Database
    participant B as Writer B
    A->>C: GET product:982
    C-->>A: MISS
    A->>D: SELECT product 982
    D-->>A: status=ACTIVE, revision=41
    Note over A: Dừng trước cache PUT
    B->>D: UPDATE status=INACTIVE; COMMIT revision=42
    B->>C: INVALIDATE product:982
    C-->>B: OK
    Note over A: Tiếp tục loader cũ
    A->>C: PUT product:982 = rev41
    A-->>A: Trả old snapshot
    Note over C: Cache chứa rev41 sau khi rev42 đã commit
~~~

**Điều cần chứng minh:** Với một implementation cache-aside thực hiện riêng read và put như trên, thứ tự đó có thể tạo cache rev41 sau khi writer đã commit rev42 và invalidate. Với `Caffeine Cache.get(key, mappingFunction)`, provider có đồng bộ theo key; **không được giả chính lịch PUT độc lập ở sơ đồ áp dụng y hệt**. Test sẽ dùng một store cache-aside có các operations tách rời để minh họa lỗi, rồi kiểm thử API/provider thực riêng.

### 3.2. Các điểm phân ranh chính

~~~text
A1  Reader GET -> MISS
A2  DB SELECT trả snapshot rev41
--- PAUSE READER ---
B1  Writer UPDATE nguồn
B2  COMMIT rev42
B3  Cache invalidation rev41 hoàn tất
--- RESUME READER ---
A3  Reader PUT rev41
C1  Reader C GET -> rev41 (nếu không có fence/epoch)
~~~

Các khẳng định quan trọng:

- `B2` trước `B3` chỉ có nghĩa DB đã commit trước khi invalidation; không bảo đảm mọi old loaders đã kết thúc.
- `B3` trước `A3` là lịch cần chủ động ép xảy ra.
- Nếu `C1` cần minimum revision 42, trả 41 là **vi phạm chắc chắn**.
- Nếu hệ thống cho phép bounded stale, cần đo vi phạm theo contract (thời gian từ commit, revision age, data scope), không dùng logic “vừa commit nên không được cũ” cho mọi endpoint.

### 3.3. Vì sao stress test thuần khó bắt?

Khi DB SELECT thường chỉ 2–5 ms, cửa sổ giữa SELECT và PUT rất ngắn. Chạy 100.000 requests song song có thể không tạo đúng thứ tự hoặc tạo flaky failure không giải thích được. Một test deterministic dùng **điểm chặn ngay sau khi snapshot đã lấy nhưng trước cache put**, cho writer commit/invalidate ở giữa, rồi thả reader. Bằng chứng là lịch + oracle, không phải ngủ 100 ms và mong race hiện ra.

## 4. Oracle: phải nói rõ điều gì được xem là PASS/FAIL

### 4.1. Một contract theo revision

Giả sử `productId=982`, committed revision của tenant/dataset là 42. Một GET có `minimumRevision=42` phải:

~~~text
PASS:
  - Trả product revision>=42 theo đúng scope; hoặc
  - Không thể đáp ứng thì trả lỗi/retry/degraded hợp lệ,
    không lén trả rev41 như thể đã đạt hợp đồng.

FAIL:
  - Trả revision41 với HTTP 200 thông báo read-your-writes thành công;
  - Lưu rev41 dưới key/namespace tuyên bố current epoch42;
  - Ghi epoch metadata lùi 42 -> 41.
~~~

**Không lạm dụng min revision:** Số revision chỉ so sánh được khi cùng miền ordering (entity, tenant, dataset) và cùng lineage; version giữa pricing service và inventory service không tự so bằng số nguyên. Với DB restore/fork, có thể cần source generation ID.

### 4.2. Ba mức assertion

| Mức | Assertion | Vì sao cần |
| --- | --- | --- |
| **Cache storage** | Sau stale loader, cache không chứa rev41 dưới key mà reader rev42 dùng | Ngăn stale repopulation |
| **API behavior** | Client yêu cầu revision42 không nhận rev41 | Bảo vệ hợp đồng người dùng, kể cả khi cache nội bộ còn old keys |
| **Operational SLO** | Sau COMMIT, mọi reader scope hội tụ trong giới hạn đã duyệt | Bảo vệ nguồn→CDC→L1/L2→HTTP, không chỉ một JVM |

Có hệ thống cố ý giữ old versioned cache entries để phục vụ readers cùng snapshot epoch41: cache **có chứa rev41** không tự là lỗi. Lỗi là dùng entry đó để trả lời một request đòi epoch42. Vì vậy test storage phải kiểm tra **namespace được sử dụng** và revision/epoch contract.

### 4.3. Test cần phân biệt lệnh ghi với nguồn thực sự COMMIT

Writer thực hiện `repository.save()` trong transaction nhưng chưa commit thì read khác có thể chưa nhìn thấy thay đổi. Test phải chờ **commit transaction hoàn tất** (không phải chờ service method bước giữa) trước khi cho loader ghi cache. Với Spring `@Transactional`, invalidation trong event listener trước commit có thể gây race riêng; hãy ghi lịch chính xác.

## 5. Dựng bản tối giản có race bằng Java 17

Mục tiêu đầu tiên là **chứng minh lỗi tồn tại** trên mô hình cache-aside tách `getIfPresent/read/put`, trước khi sửa bằng revision hoặc epoch. Sử dụng một store thread-safe và một source giả có revision; test này kiểm tra logic xen kẽ, chưa thay thế database/Redis integration test.

### 5.1. Model, source và điểm móc kiểm thử

~~~java
// ProductSnapshot.java (Java 17)
package example.caching;

public record ProductSnapshot(
        long productId,
        String status,
        long revision
) {}
~~~

~~~java
// Source.java
package example.caching;

public interface Source {
    ProductSnapshot read(long productId);
}
~~~

~~~java
// CacheAsideReader.java
package example.caching;

import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.function.Consumer;

public final class CacheAsideReader {
    private final ConcurrentMap<Long, ProductSnapshot> cache =
            new ConcurrentHashMap<>();
    private final Source source;
    private final Consumer<ProductSnapshot> afterSourceRead;

    public CacheAsideReader(
            Source source,
            Consumer<ProductSnapshot> afterSourceRead) {
        this.source = source;
        this.afterSourceRead = afterSourceRead;
    }

    public ProductSnapshot get(long id) {
        ProductSnapshot cached = cache.get(id);
        if (cached != null) {
            return cached;
        }
        ProductSnapshot loaded = source.read(id);
        afterSourceRead.accept(loaded); // Test có thể chặn ở đây.
        cache.put(id, loaded);          // Old loader có thể put muộn.
        return loaded;
    }

    public void invalidate(long id) {
        cache.remove(id);
    }

    public ProductSnapshot peek(long id) {
        return cache.get(id);
    }
}
~~~

Đây là **mẫu cố tình có lỗi**, không phải lời khuyên triển khai. `ConcurrentHashMap` chỉ khiến các thao tác đơn lẻ thread-safe; nó không làm `source.read → cache.put` nguyên tử tương đối với DB update và `cache.remove`. Hook `afterSourceRead` chỉ dành cho kiểm thử; ứng dụng thật không nên thêm thread sleep vào production loader.

### 5.2. Source giả có commit revision

~~~java
// FakeProductSource.java
package example.caching;

import java.util.concurrent.atomic.AtomicReference;

public final class FakeProductSource implements Source {
    private final AtomicReference<ProductSnapshot> committed =
            new AtomicReference<>(
                    new ProductSnapshot(982L, "ACTIVE", 41L));

    @Override
    public ProductSnapshot read(long id) {
        ProductSnapshot result = committed.get();
        if (result.productId() != id) {
            throw new IllegalArgumentException("Unknown product");
        }
        return result;
    }

    public void commit(ProductSnapshot next) {
        committed.set(next);
    }
}
~~~

`AtomicReference.set` là **mô phỏng visibility sau commit**, không phải JDBC transaction. Fake này giúp làm rõ lịch; tích hợp với DB thật ở các mục sau sẽ kiểm tra auto-commit, isolation và thời điểm sự kiện được phát.

## 6. JUnit 5: test tái hiện stale repopulation bằng latch

### 6.1. Hai latch tạo thứ tự, không dùng sleep

~~~java
// CacheAsideRaceTest.java
package example.caching;

import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

class CacheAsideRaceTest {
    @Test
    void oldReaderCanRepopulateAfterCommitAndInvalidation()
            throws Exception {
        FakeProductSource db = new FakeProductSource();
        CountDownLatch oldSnapshotRead = new CountDownLatch(1);
        CountDownLatch permitCachePut = new CountDownLatch(1);

        CacheAsideReader reader = new CacheAsideReader(db, loaded -> {
            oldSnapshotRead.countDown();
            try {
                if (!permitCachePut.await(3, TimeUnit.SECONDS)) {
                    throw new AssertionError("Test did not release loader");
                }
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                throw new AssertionError(e);
            }
        });

        ExecutorService pool = Executors.newSingleThreadExecutor();
        try {
            Future<ProductSnapshot> oldReader =
                    pool.submit(() -> reader.get(982L));

            assertTrue(
                    oldSnapshotRead.await(3, TimeUnit.SECONDS),
                    "Reader must have loaded revision 41 before commit");

            // Bước B1/B2: commit trạng thái mới.
            db.commit(new ProductSnapshot(982L, "INACTIVE", 42L));
            // Bước B3: invalidate đã hoàn tất.
            reader.invalidate(982L);

            // Bước A3: cho old loader put snapshot trước commit.
            permitCachePut.countDown();
            assertEquals(41L,
                    oldReader.get(3, TimeUnit.SECONDS).revision());

            // Khẳng định LỖI ở implementation cố tình không bảo vệ.
            ProductSnapshot poisoned = reader.peek(982L);
            assertNotNull(poisoned);
            assertEquals(41L, poisoned.revision());
            assertEquals(42L, db.read(982L).revision());
            assertEquals(41L, reader.get(982L).revision());
        } finally {
            permitCachePut.countDown();
            pool.shutdownNow();
        }
    }
}
~~~

Điều quan trọng là test **khẳng định hành vi sai của fixture có lỗi**. Test này PASS nghĩa là ta đã chứng minh race trên implementation đó, **không phải** đã sửa hệ thống. Khi chuyển sang implementation an toàn, đảo oracle: reader có `minimumRevision=42` không được trả 41, cache current namespace không được nhận bản cũ.

### 6.2. Vì sao latch giúp test ổn định?

- `oldSnapshotRead.countDown()` chỉ xảy ra **sau khi source.read đã trả rev41**.
- Main thread chỉ commit rev42 sau khi `await` nhận tín hiệu; do đó reader không thể đọc nhầm rev42 ở bước A2.
- Main thread invalidate **trước** khi mở `permitCachePut`.
- `permitCachePut.countDown()` giải phóng loader để hoàn tất PUT rev41.
- `Future.get(timeout)` kiểm tra thread đã kết thúc; `finally` luôn giải phóng latch và dọn executor để test không treo.

Không cần đoán OS scheduler sẽ xen kẽ ra sao. Latch không làm DB hay cache thật trở thành atomic; nó chỉ cho test một **lịch cụ thể, tái lập**.

### 6.3. Những assertion dễ gây ảo tưởng

~~~java
// Yếu: có thể pass dù stale fill xảy ra ngay sau assertion.
assertEquals(42L, db.read(982L).revision());

// Yếu: DB đúng không chứng minh cache đúng.
assertEquals("INACTIVE", db.read(982L).status());

// Cần thêm readback cache/API sau khi mọi actor đã hoàn tất,
// và cùng namespace/revision policy mà production reader dùng.
~~~

Khi test nhiều threads, đừng assert cache ngay lúc reader vẫn đang bị chặn rồi kết luận không có stale fill. **Chờ old loader hoàn tất trước khi đọc lại cache**, hoặc dùng một oracle được thiết kế để kiểm tra invariants trong mọi thời điểm hợp lệ.

### 6.4. Test nên có deadline nhưng không dùng timeout làm lịch

`await(3, SECONDS)` và `Future.get(3, SECONDS)` ở ví dụ giúp phát hiện deadlock/hook không chạy; không dùng giá trị 3 giây để đảm bảo “writer đã kịp commit”. Thứ tự được đảm bảo bởi latch, còn timeout chỉ là cơ chế fail fast của CI. Trên runner quá chậm có thể điều chỉnh test deadline, nhưng **không được thay latch bằng sleep**.

## 7. Caffeine: phân biệt atomic loader với consistency của nguồn

### 7.1. Cache.get(key, loader) có ngữ nghĩa khác getIfPresent + put

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;

Cache<Long, ProductSnapshot> caffeine =
        Caffeine.newBuilder().maximumSize(1000).build();

ProductSnapshot loaded =
        caffeine.get(982L, id -> source.read(id));
~~~

`Cache.get(key, mappingFunction)` phối hợp việc tính giá trị cho một key trong **một Caffeine cache instance**; nhiều concurrent loads cho cùng key thường được đồng bộ hóa theo ngữ nghĩa API. Điều này giúp chống **cache stampede**, khác với logic `getIfPresent + source.read + put` ở mục 5. **Không được khẳng định lịch `invalidate` đúng lúc mappingFunction đang chạy luôn chen vào giữa loader và put như một ConcurrentHashMap tách rời**: hãy kiểm thử provider thật/phiên bản thật, vì thao tác theo cùng key có thể bị serialize.

### 7.2. Một loader atomic vẫn có thể đọc dữ liệu đã lỗi thời

Nếu nguồn DB replica chậm hoặc nguồn update diễn ra sau khi loader đã đọc nhưng trước khi request cần trả trạng thái current, caching operation không tự chứng minh data mới. Caffeine không có hiểu biết mặc định về DB commit revision hoặc Hibernate transaction boundary. Nếu contract yêu cầu minRevision, cần:

- **Value chứa source revision/snapshot generation** đáng tin.
- **Reader gate** kiểm tra revision/epoch theo scope trước khi phục vụ.
- **Versioned keys** hoặc cơ chế fence để một kết quả cũ không được dùng trong namespace mới.
- **Source loader** kiểm tra đọc từ replica/primary đạt minimum revision; không chỉ tăng phiên bản key trong khi value vẫn rev41.

### 7.3. Test trên API/provider thật

Tạo hai loại test: (1) unit test ở mục 6 cho phép lịch put muộn của cache-aside thủ công; (2) integration/concurrency test trên `Caffeine Cache.get(key, fn)` và `invalidate` để quan sát thứ tự/độ đồng bộ thực. Nếu `invalidate` bị chặn chờ mapping function, **test cần đợi/quan sát đúng** thay vì deadlock bằng cách main thread gọi invalidate rồi đợi nó trả trong khi loader vẫn bị latch chặn.

Một lịch an toàn hơn để kiểm thử provider:

~~~text
Thread A: vào mappingFunction, đọc rev41, báo latch, chờ release.
Thread B: gọi invalidate (trên thread riêng), báo hoàn tất.
Test harness: cho release A theo lịch được chọn, sau đó chờ A và B.
Kiểm tra outcome và cache readback bằng contract/provider thực.
~~~

Nếu kết quả khác fixture cache-aside đơn giản, đó là thông tin **semantics provider**, không phải lý do đổi test để ép provider phải tái tạo bug của một implementation khác.

## 8. Biện pháp 1: versioned key / dataset epoch

Thay vì để mọi reader tranh cùng key `product:982`, tạo cache key chứa **phiên bản được nguồn có thẩm quyền công bố**:

~~~text
Trước commit: product:982:epoch:41
Sau commit:   product:982:epoch:42

Reader A bắt đầu ở epoch41:
  đọc DB snapshot41; khi hoàn tất muộn chỉ put key epoch41.

Writer:
  COMMIT revision42; publish canonical epoch42.

Reader C bắt đầu ở epoch42:
  tìm product:982:epoch:42; không nhìn key epoch41.
~~~

### 8.1. Vì sao chống được lịch PUT muộn?

~~~mermaid
sequenceDiagram
    participant A as Reader A epoch41
    participant C as Cache
    participant D as Source + epoch
    participant B as Writer
    A->>C: GET product:982:41 => MISS
    A->>D: SELECT => snapshot rev41
    Note over A: Dừng trước PUT
    B->>D: COMMIT rev42 + publish epoch42
    Note over A: Resume
    A->>C: PUT product:982:41 = rev41
    Note over C: Old namespace có thể còn rev41
    C->>D: Reader C lấy current epoch42
    D-->>C: epoch42
    C->>C: Lookup product:982:42
    Note over C: Không dùng value rev41 ở namespace cũ
~~~

Test **không** cần assert mọi old key biến mất ngay lập tức. Old namespaces được phép tồn tại đến TTL/eviction cho tới khi có cleanup; cái cần assert là **reader đòi epoch42 không thể dùng dữ liệu từ epoch41**.

### 8.2. Mô hình Java tối giản

~~~java
// VersionedProductCache.java
package example.caching;

import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.function.Consumer;
import java.util.function.LongSupplier;

public final class VersionedProductCache {
    public record Key(long productId, long epoch) {}

    private final ConcurrentMap<Key, ProductSnapshot> entries =
            new ConcurrentHashMap<>();
    private final Source source;
    private final LongSupplier currentEpoch;
    private final Consumer<ProductSnapshot> afterSourceRead;

    public VersionedProductCache(
            Source source,
            LongSupplier currentEpoch,
            Consumer<ProductSnapshot> afterSourceRead) {
        this.source = source;
        this.currentEpoch = currentEpoch;
        this.afterSourceRead = afterSourceRead;
    }

    public ProductSnapshot get(long id) {
        long epoch = currentEpoch.getAsLong();
        Key key = new Key(id, epoch);
        ProductSnapshot cached = entries.get(key);
        if (cached != null && cached.revision() >= epoch) {
            return cached;
        }

        ProductSnapshot loaded = source.read(id);
        afterSourceRead.accept(loaded);

        // Không ghi snapshot dưới một epoch mà nó chưa đạt.
        if (loaded.revision() >= epoch) {
            entries.put(key, loaded);
        }
        return loaded;
    }

    public ProductSnapshot peek(long id, long epoch) {
        return entries.get(new Key(id, epoch));
    }
}
~~~

**Giới hạn của ví dụ:** `get` trả `loaded` ngay cả khi `loaded.revision() < epoch`, chỉ bỏ cache fill; do đó class này **chưa đáp ứng yêu cầu minimum revision cho response** nếu source replica bị lag. Ví dụ dùng để cô lập **bảo vệ cache namespace**; reader production phải thêm gate để từ chối/đọc lại primary hoặc trả lỗi khi loaded revision không đạt. Một epoch toàn dataset cũng không nhất thiết bằng entity revision: phải dùng version ordering đúng scope, không so sánh số không cùng miền.

### 8.3. Test old loader không làm bẩn namespace mới

~~~java
// VersionedProductCacheTest.java
package example.caching;

import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicLong;
import org.junit.jupiter.api.Test;

class VersionedProductCacheTest {
    @Test
    void lateLoaderMustNotPopulateCurrentNamespace()
            throws Exception {
        FakeProductSource db = new FakeProductSource();
        AtomicLong canonicalEpoch = new AtomicLong(41L);
        CountDownLatch oldReadDone = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);

        VersionedProductCache cache = new VersionedProductCache(
                db,
                canonicalEpoch::get,
                ignored -> {
                    oldReadDone.countDown();
                    try {
                        if (!release.await(3, TimeUnit.SECONDS)) {
                            throw new AssertionError("Release missing");
                        }
                    } catch (InterruptedException e) {
                        Thread.currentThread().interrupt();
                        throw new AssertionError(e);
                    }
                });

        ExecutorService pool = Executors.newSingleThreadExecutor();
        try {
            Future<ProductSnapshot> delayed =
                    pool.submit(() -> cache.get(982L));
            assertTrue(oldReadDone.await(3, TimeUnit.SECONDS));

            db.commit(new ProductSnapshot(
                    982L, "INACTIVE", 42L));
            canonicalEpoch.set(42L);  // Mô phỏng publish sau commit.

            release.countDown();
            assertEquals(41L,
                    delayed.get(3, TimeUnit.SECONDS).revision());

            assertEquals(41L,
                    cache.peek(982L, 41L).revision());
            assertNull(cache.peek(982L, 42L));
            // Query ở epoch42 sẽ phải nạp snapshot mới.
        } finally {
            release.countDown();
            pool.shutdownNow();
        }
    }
}
~~~

Test trả old snapshot cho request **đã bắt đầu ở epoch41**, điều đó có thể hợp lệ theo bounded/eventual contract. Nhưng snapshot cũ không được đi vào current namespace 42. Trong production, metadata epoch phải được lấy đủ mới theo freshness SLO; nếu một pod giữ `canonicalEpoch=41` vô hạn, versioned keys không giải quyết stale cho pod đó.

### 8.4. Hai race mới cần test khi dùng epoch

1. **Epoch tăng trước khi loader của epoch42 có nguồn mới:** DB primary rev42, read replica vẫn rev41; loader không được put rev41 dưới key epoch42. Khi response yêu cầu minRevision42, cũng không được trả rev41.
2. **Epoch metadata bị rollback hoặc mất:** Redis failover, out-of-order CDC event hay DB restore có thể khiến epoch 42 bị ghi lùi về 41. Cần monotonic update và source incarnation/generation ID nếu có restore; test không tái sử dụng namespace cũ trong một lịch sử dữ liệu mới.

### 8.5. Chi phí cần theo dõi

Versioned keys làm giảm nhu cầu scan/xóa hàng loạt các query keys nhưng **không xóa bản cũ tức thì**. Nhiều generations song song tiêu thụ RAM/Redis keyspace cho tới TTL/eviction; epoch đổi quá thường xuyên có thể tạo miss storm và source QPS lớn. Kiểm thử thêm memory bound, capacity, refresh jitter và per-tenant quotas.

## 9. Biện pháp 2: revision fence / conditional cache fill

Nếu vẫn cần **một current key**, có thể lưu một mốc revision tối thiểu đã được writer/invalidation biết. Một loader chỉ được điền snapshot khi revision của nó **không thấp hơn** fence, và thao tác **check fence + put** phải nguyên tử trong phạm vi cần bảo vệ.

### 9.1. Ví dụ local single-JVM có synchronization rõ

~~~java
// FencedProductStore.java
package example.caching;

import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

public final class FencedProductStore {
    private final Map<Long, ProductSnapshot> values = new HashMap<>();
    private final Map<Long, Long> minimumRevision = new HashMap<>();

    // Writer gọi sau COMMIT đã có revision mới.
    public synchronized void afterCommit(long id, long revision) {
        minimumRevision.merge(id, revision, Math::max);
        values.remove(id);
    }

    // Gọi sau source.read; từ chối loader cũ.
    public synchronized boolean tryFill(ProductSnapshot loaded) {
        long id = loaded.productId();
        long floor = minimumRevision.getOrDefault(id, 0L);
        if (loaded.revision() < floor) {
            return false;
        }
        ProductSnapshot current = values.get(id);
        if (current != null
                && loaded.revision() < current.revision()) {
            return false;
        }
        values.put(id, loaded);
        return true;
    }

    public synchronized Optional<ProductSnapshot> getAtLeast(
            long id, long requiredRevision) {
        ProductSnapshot entry = values.get(id);
        long floor = Math.max(
                requiredRevision,
                minimumRevision.getOrDefault(id, 0L));
        if (entry == null || entry.revision() < floor) {
            return Optional.empty();
        }
        return Optional.of(entry);
    }
}
~~~

`synchronized` giữ nguyên tử `afterCommit` và `tryFill` **trong một object/JVM**. Nếu 12 pods mỗi pod có store riêng, pod không nhận event không biết floor mới; không thể dùng ví dụ này như bảo đảm distributed correctness. Trong thực tế cần Redis Lua/transaction/compare-and-set phù hợp hoặc canonical revision check.

### 9.2. Test fence chặn PUT muộn

~~~java
// FencedProductStoreTest.java
package example.caching;

import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.*;
import org.junit.jupiter.api.Test;

class FencedProductStoreTest {
    @Test
    void committedRevisionFenceRejectsOldLoader()
            throws Exception {
        FakeProductSource db = new FakeProductSource();
        FencedProductStore cache = new FencedProductStore();
        CountDownLatch loadedOld = new CountDownLatch(1);
        CountDownLatch resume = new CountDownLatch(1);
        ExecutorService pool = Executors.newSingleThreadExecutor();

        try {
            Future<Boolean> oldFill = pool.submit(() -> {
                ProductSnapshot old = db.read(982L); // rev41
                loadedOld.countDown();
                if (!resume.await(3, TimeUnit.SECONDS)) {
                    throw new AssertionError("Release missing");
                }
                return cache.tryFill(old);
            });
            assertTrue(loadedOld.await(3, TimeUnit.SECONDS));

            db.commit(new ProductSnapshot(
                    982L, "INACTIVE", 42L));
            cache.afterCommit(982L, 42L);

            resume.countDown();
            assertFalse(oldFill.get(3, TimeUnit.SECONDS));
            assertTrue(cache.getAtLeast(982L, 42L).isEmpty());

            assertTrue(cache.tryFill(db.read(982L)));
            assertEquals(42L,
                    cache.getAtLeast(982L, 42L)
                            .orElseThrow().revision());
        } finally {
            resume.countDown();
            pool.shutdownNow();
        }
    }
}
~~~

Test này chứng minh mốc đã biết trong cùng object ngăn old load. Nó không chứng minh writer và cache fence được cập nhật **ngay cùng thời điểm DB commit** trên nhiều hệ thống, bởi DB/Redis không có transaction chung. Nếu fence update thất bại, recovery/invalidation event và freshness fallback là bài toán riêng.

### 9.3. Không xóa fence cùng cache entry

~~~text
Sai:
  Writer COMMIT rev42
  DELETE currentValueKey
  DELETE minRevisionKey       <-- mất mốc bảo vệ
  Old loader PUT rev41       <-- được chấp nhận lại

Đúng theo thiết kế fence:
  Writer COMMIT rev42
  Advance minRevision >=42
  Invalidate value chỉ trong thao tác bảo toàn floor
  Old loader rev41 bị từ chối
~~~

Fence có vòng đời khó hơn cached value. Nếu fence hết TTL trước khi **mọi old load có khả năng ghi** kết thúc, race có thể trở lại; nếu giữ fence vô hạn cho mọi ID không kiểm soát, bộ nhớ metadata sẽ tăng. Cần scope/retention hợp đồng, upper bound cho in-flight loads, reconciliation/canonical source hoặc dùng versioned namespace.

## 10. Redis: compare-and-set bằng Lua để kiểm tra revision nguyên tử

Trong Redis dùng chung, việc client thực hiện tách rời:

~~~text
GET fence -> 42
if candidateRevision >= 42:
    SET value
~~~

**không đủ** nếu writer cập nhật fence hoặc value giữa hai commands. Phải thực hiện **check + write** một cách nguyên tử tương đối với thao tác advance fence, ví dụ Lua script trên cùng Redis key/hash slot.

### 10.1. Một hash chứa floor và candidate value

Định nghĩa một Redis hash `product-state:{tenant42:982}`:

~~~text
field floor         = revision tối thiểu đã được thông báo
field valueVersion  = revision của payload được cache
field payload       = DTO serialized hoặc bytes
~~~

Nếu dùng Redis Cluster, tất cả keys truy cập trong một Lua script phải thuộc đúng hash slot; ví dụ này dùng **một key**, không giả multi-shard transaction. Đầu vào `tenant`/`productId` phải xác thực/canonicalize, không tin raw client input để advance revision.

### 10.2. Script nhận cache fill

~~~lua
-- try_cache_fill.lua
-- KEYS[1]: Redis hash cho một product/tenant.
-- ARGV[1]: incomingRevision (integer > 0).
-- ARGV[2]: serialized payload (đã validate).
local k = KEYS[1]
local incoming = tonumber(ARGV[1])
if incoming == nil or incoming < 0 then
    return redis.error_reply("invalid revision")
end

local floor = tonumber(
        redis.call("HGET", k, "floor") or "-1")
local current = tonumber(
        redis.call("HGET", k, "valueVersion") or "-1")

if incoming < floor or incoming < current then
    return 0  -- STALE_REJECTED
end

redis.call("HSET", k,
        "valueVersion", tostring(incoming),
        "payload", ARGV[2])
return 1      -- ACCEPTED
~~~

### 10.3. Script áp sự kiện writer đã commit

~~~lua
-- advance_and_invalidate.lua
-- KEYS[1]: cùng Redis hash với cache fill.
-- ARGV[1]: revision của DB transaction đã COMMIT.
local k = KEYS[1]
local committed = tonumber(ARGV[1])
if committed == nil or committed < 0 then
    return redis.error_reply("invalid revision")
end

local floor = tonumber(
        redis.call("HGET", k, "floor") or "-1")
if committed <= floor then
    return 0  -- event cũ / duplicate: không giảm version
end

redis.call("HSET", k, "floor", tostring(committed))
redis.call("HDEL", k, "payload", "valueVersion")
return 1
~~~

Hai scripts thực thi nguyên tử trong Redis đối với cùng hash. Nếu `advance_and_invalidate` áp rev42 **trước** `try_cache_fill` của loader rev41, loader bị từ chối. Nếu loader rev41 ghi trước event, event rev42 xóa value cũ. Với Redis server khỏe và cùng key, không còn cửa sổ `GET fence` rồi `SET` tách rời.

### 10.4. Một test integration cần ép đúng thứ tự

~~~text
Setup:
  Redis hash product-state:{tenant42:982} chưa có floor/value.
  DB product rev41.

Reader A:
  Đọc rev41, dừng tại barrier trước EVAL try_cache_fill.

Writer B:
  DB COMMIT rev42.
  EVAL advance_and_invalidate(key, 42) -> applied.

Reader A:
  Resume, EVAL try_cache_fill(key, 41, payloadOld) -> 0.

Reader C:
  Cache GET payload => absent.
  Source load rev42; EVAL try_cache_fill(key,42,...) -> 1.
  Cache GET valueVersion => 42.
~~~

Thử **ngược thứ tự**:

~~~text
Reader A EVAL try_cache_fill(rev41) -> accepted.
Writer B COMMIT rev42, advance_and_invalidate(42).
Expected: valueVersion/payload rev41 đã bị xóa sau event.
~~~

### 10.5. Giới hạn quan trọng của fence trong Redis

- **Redis không chia transaction với DB.** Nếu writer COMMIT thành công nhưng event/invalidation chưa áp, reader vẫn có thể dùng rev41 trong cửa sổ eventual consistency. Test mạnh phải chỉ rõ sau `eventApplied(42)` hay sau một minimum revision gate nào được yêu cầu.
- **Không tự đặt TTL ngắn cho chính hash chứa floor** nếu old loaders có thể tồn tại lâu hơn TTL; xóa floor làm race quay lại. Để tránh metadata vô hạn, cần bounded lifecycle, key generations và recovery/reconciliation protocol.
- **Không dùng `DEL hash` sau commit**, vì DEL xóa luôn field `floor`, cho loader cũ ghi lại. Cleanup nên làm theo source generation/epoch hoặc sau khi bảo đảm không còn old loader có quyền ghi.
- **Script trả 1 chưa chứng minh source snapshot hiện hành**; incoming revision phải được source đáng tin cung cấp và value không được gắn revision giả.
- **Không lấy số từ client để advance floor**: chỉ change consumer/write service có thẩm quyền được cập nhật revision. Cần auth, Redis ACL, giới hạn payload, rate và safe serialization.
- **Atomic Redis script không bảo đảm mọi Caffeine L1 cũng đồng bộ**. Pod offline vẫn có cached rev41; cần per-pod gate, epoch reconciliation/hard-age hoặc durable events.
- **Redis failover/persistence** có thể thay đổi durability của metadata; không coi một acknowledged volatile write là durable cross-region fence nếu yêu cầu nghiệp vụ nghiêm ngặt hơn.

### 10.6. Hai kiểu bảo vệ có trade-off khác nhau

| Cách | Ưu điểm | Chi phí/rủi ro |
| --- | --- | --- |
| Versioned key/epoch | Old fill đi vào old namespace; dễ với query region | Epoch propagation, old generations, read replica lag |
| Revision fence + CAS | Một current key; từ chối old fill trực tiếp | Metadata lifetime, atomicity của cache ops, cross-DB gap |
| Source read với minRevision | Chặn response stale theo hợp đồng phiên | Tải nguồn/routing primary, replica lag, deadline |
| Chỉ TTL | Đơn giản, eventual bound trong giả định nguồn đúng | Không ngăn old put sau invalidate; không có read-your-writes |
| Chỉ invalidate/delete | Dễ cài trong Spring/cache-aside | Old in-flight loader có thể repopulate |

Test nên tách **an toàn storage**, **freshness của API** và **operational budget** thay vì chỉ assert Redis Lua return code.

## 11. Spring Cache và giao dịch: invalidate khi nào?

### 11.1. Lỗi thường gặp khi kết hợp @Transactional và @CacheEvict

~~~java
// Mẫu cần đánh giá transaction ordering trước khi dùng.
@Transactional
@CacheEvict(cacheNames = "productCards", key = "#id")
public void update(long id, String name) {
    repository.updateName(id, name);
}
~~~

Annotation cho thấy ý định, nhưng **không được tự giả** eviction đã xảy ra **sau DB commit** trong mọi cấu hình advisor order/transaction propagation. Nếu cache bị evict trong lúc transaction nguồn chưa commit, một reader khác có thể miss rồi nạp trạng thái DB cũ và điền lại cache, thậm chí sau đó writer COMMIT xong.

### 11.2. Một lịch race do evict quá sớm

~~~mermaid
sequenceDiagram
    participant W as Writer
    participant D as DB
    participant C as Cache
    participant R as Reader
    W->>D: BEGIN; UPDATE rev42 (chưa COMMIT)
    W->>C: EVICT product:982 quá sớm
    R->>C: GET => MISS
    R->>D: SELECT ở transaction riêng
    D-->>R: Committed rev41
    R->>C: PUT rev41
    W->>D: COMMIT rev42
    Note over C: Entry rev41 vẫn tồn tại
~~~

Test phải xác minh **vị trí của commit** trước eviction, không chỉ số lần `cache.evict` được gọi. Cả khi eviction sau commit đúng thứ tự, vẫn cần giải quyết old loader đã bắt đầu trước commit (mục 3).

### 11.3. AFTER_COMMIT có ích nhưng không giải quyết mọi vấn đề

~~~java
// ProductChanged.java
package example.caching;

public record ProductChanged(
        long productId, long revision) {}
~~~

~~~java
// ProductUpdateService.java
package example.caching;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ProductUpdateService {
    private final ProductRepository repository;
    private final ApplicationEventPublisher events;

    public ProductUpdateService(
            ProductRepository repository,
            ApplicationEventPublisher events) {
        this.repository = repository;
        this.events = events;
    }

    @Transactional
    public void rename(long id, String newName) {
        long revision = repository.renameAndAdvanceRevision(
                id, newName);
        events.publishEvent(new ProductChanged(id, revision));
    }
}
~~~

~~~java
// ProductCacheInvalidator.java
package example.caching;

import org.springframework.cache.CacheManager;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
public final class ProductCacheInvalidator {
    private final CacheManager cacheManager;

    public ProductCacheInvalidator(CacheManager cacheManager) {
        this.cacheManager = cacheManager;
    }

    @TransactionalEventListener(
            phase = TransactionPhase.AFTER_COMMIT)
    public void afterCommit(ProductChanged event) {
        var cache = cacheManager.getCache("productCards");
        if (cache != null) {
            cache.evict(event.productId());
        }
    }
}
~~~

Trong ví dụ, `ProductRepository` là interface ứng dụng phải tự triển khai; `renameAndAdvanceRevision` phải thực sự cập nhật revision trong cùng transaction của source. `@TransactionalEventListener(AFTER_COMMIT)` chỉ thực thi sự kiện gắn với transaction Spring phù hợp; nếu code publish không có transaction hoặc transaction bị rollback, hãy kiểm tra semantics thực. Event in-process **không durable** nếu ứng dụng crash ngay sau DB commit nhưng trước cache evict. Cần outbox/CDC/reconciliation cho thay đổi quan trọng hoặc external writers.

### 11.4. Sau commit vẫn có old loader đang bay

~~~text
A: cache MISS, source read rev41, pause before PUT.
B: Spring transaction COMMIT rev42.
B: AFTER_COMMIT event evicts product:982.
A: resume, PUT rev41.
~~~

`AFTER_COMMIT` sửa race **evict trước commit**, không tự sửa race **stale PUT sau evict**. Test cần hai lịch độc lập, không suy “đã dùng AFTER_COMMIT nên bài toán kết thúc”. Với cache query/transaction nhạy, kết hợp epoch, revision fence hoặc reader minRevision gate.

### 11.5. TransactionAwareCacheManagerProxy và các API cụ thể

Spring có cơ chế cache manager/cache decorators nhận biết transaction, có thể **hoãn một số thao tác put/evict/clear đến sau commit** khi được cấu hình và khi operation được hỗ trợ. Nhưng đó không phải một distributed transaction giữa DB và Redis; không thay thế outbox/durable events và cũng không tự loại old loaders. Đặc biệt `putIfAbsent`, `Cache.get(key, Callable)` và `@Cacheable(sync=true)` có những đường thực thi khác cần test theo Spring/provider version; đừng suy mọi caching operation đều deferred đồng nhất.

### 11.6. Vì sao test @Transactional mặc định dễ đánh lừa?

JUnit/Spring `@Transactional` trên **test method** thường rollback khi test kết thúc; code trong test có thể chưa bao giờ tạo committed change mà reader thread nhìn thấy. Một test bảo “sau save thì cache evict” trong cùng transaction có thể chỉ kiểm tra state của persistence context. Muốn chứng minh race thật:

1. Writer dùng `TransactionTemplate` hoặc transaction boundary rõ và **đợi commit hoàn tất**.
2. Reader dùng một transaction/connection độc lập; không chia sẻ EntityManager đã giữ snapshot trước đó.
3. Nếu kiểm thử external writer, gọi JDBC/SQL trực tiếp, **không** qua `repository.save` và entity listeners.
4. Đối chiếu DB state bằng transaction mới và cache state sau khi các actors đã hoàn tất.

## 12. Test với PostgreSQL/JDBC và transaction COMMIT thật

Fake source cho phép điều phối logic, nhưng không mô phỏng transaction isolation, network latency, connection pooling, rollback hoặc read replica. Để kiểm chứng hệ thống Spring, cần một test tích hợp với DB phù hợp production; ví dụ Testcontainers cho PostgreSQL.

### 12.1. Schema tối giản cho bài test

~~~sql
CREATE TABLE products (
    id BIGINT PRIMARY KEY,
    status VARCHAR(32) NOT NULL,
    revision BIGINT NOT NULL
);

INSERT INTO products (id, status, revision)
VALUES (982, 'ACTIVE', 41);
~~~

Trong production, revision cần được tăng cùng transaction với update sản phẩm và có cơ chế tránh lost update/ordering ambiguity. Bài test không giả mọi database isolation level có cùng snapshot behavior; đọc dưới một connection/transaction mới sau commit được dùng làm oracle.

### 12.2. JDBC source đọc dữ liệu đã commit

~~~java
// JdbcProductSource.java
package example.caching;

import org.springframework.jdbc.core.JdbcTemplate;

public final class JdbcProductSource implements Source {
    private final JdbcTemplate jdbc;

    public JdbcProductSource(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Override
    public ProductSnapshot read(long id) {
        return jdbc.queryForObject(
                "SELECT id, status, revision FROM products WHERE id=?",
                (rs, row) -> new ProductSnapshot(
                        rs.getLong("id"),
                        rs.getString("status"),
                        rs.getLong("revision")),
                id);
    }
}
~~~

`JdbcTemplate.queryForObject` ném ngoại lệ khi không có row; nếu business cần negative caching, chuyển riêng thành typed `Found/Missing`, **không** bắt mọi `DataAccessException` rồi trả Missing. Không chia sẻ `Connection` hay `EntityManager` giữa test threads; mỗi call sẽ mượn tài nguyên từ DataSource/transaction context phù hợp.

### 12.3. Testcontainers skeleton kết hợp latch với COMMIT

~~~java
// JdbcExternalWriterRaceIT.java
package example.caching;

import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.*;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@SpringBootTest
@Testcontainers
class JdbcExternalWriterRaceIT {
    @Container
    static PostgreSQLContainer<?> db =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void dataSource(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", db::getJdbcUrl);
        registry.add("spring.datasource.username", db::getUsername);
        registry.add("spring.datasource.password", db::getPassword);
    }

    @Autowired JdbcTemplate jdbc;
    @Autowired PlatformTransactionManager transactionManager;

    @BeforeEach
    void setUp() {
        jdbc.execute("CREATE TABLE IF NOT EXISTS products (" +
                "id BIGINT PRIMARY KEY, status VARCHAR(32) NOT NULL, " +
                "revision BIGINT NOT NULL)");
        jdbc.update("DELETE FROM products");
        jdbc.update(
                "INSERT INTO products(id,status,revision) VALUES(?,?,?)",
                982L, "ACTIVE", 41L);
    }

    @Test
    void externalSqlCommitCanRaceWithCacheAsideFill()
            throws Exception {
        CountDownLatch oldReadDone = new CountDownLatch(1);
        CountDownLatch allowPut = new CountDownLatch(1);

        CacheAsideReader reader = new CacheAsideReader(
                new JdbcProductSource(jdbc),
                snapshot -> {
                    oldReadDone.countDown();
                    try {
                        if (!allowPut.await(5, TimeUnit.SECONDS)) {
                            throw new AssertionError("Release missing");
                        }
                    } catch (InterruptedException e) {
                        Thread.currentThread().interrupt();
                        throw new AssertionError(e);
                    }
                });

        ExecutorService pool = Executors.newSingleThreadExecutor();
        try {
            Future<ProductSnapshot> slowReader =
                    pool.submit(() -> reader.get(982L));
            assertTrue(oldReadDone.await(5, TimeUnit.SECONDS));

            // Writer độc lập: KHÔNG gọi ORM entity listeners.
            new TransactionTemplate(transactionManager)
                    .executeWithoutResult(tx -> jdbc.update(
                            "UPDATE products SET status=?, revision=? " +
                            "WHERE id=?",
                            "INACTIVE", 42L, 982L));
            // TransactionTemplate đã trả -> commit xong.
            reader.invalidate(982L);

            allowPut.countDown();
            assertEquals(41L,
                    slowReader.get(5, TimeUnit.SECONDS).revision());
            assertEquals(42L,
                    new JdbcProductSource(jdbc)
                            .read(982L).revision());
            assertEquals(41L, reader.peek(982L).revision());
        } finally {
            allowPut.countDown();
            pool.shutdownNow();
        }
    }
}
~~~

**Lưu ý khi hiện thực:** Cần Spring Boot Test, Spring JDBC, PostgreSQL driver, JUnit 5, Testcontainers + JUnit integration và Docker runtime được cấu hình cho CI. Ví dụ dùng phiên bản PostgreSQL 16 để minh họa, không có ý khuyến nghị một phiên bản sản xuất cụ thể. Nếu app có nhiều `PlatformTransactionManager`, phải inject đúng manager quản lý cùng DataSource. Không gắn `@Transactional` trên test method này (nếu framework test rollback/giữ transaction bao quanh test, writer và reader có thể không nhìn đúng commit). `CREATE TABLE IF NOT EXISTS` trong setup chỉ phục vụ ví dụ; suite thực nên dùng migration/fixture riêng có kiểm soát, không để parallel tests cùng xóa bảng chung.

### 12.4. Biến thể cần thêm cho database

| Thay đổi | Lịch cần tạo | Assertion |
| --- | --- | --- |
| Transaction rollback | Writer UPDATE nhưng rollback | Không phát applied revision42; cache rev41 có thể vẫn đúng |
| Read committed | Reader SELECT rev41 trước commit | Loader muộn không điền current key sau invalidate |
| Repeatable read | Reader giữ transaction snapshot rev41 lâu | Không “dán nhãn rev42” cho snapshot rev41 |
| Writer COMMIT thành công, Redis evict lỗi | Nguồn mới nhưng cache có bản cũ | Repair/reconcile hoặc stale contract rõ |
| Writer crash sau DB commit | Outbox/CDC replay cần phát hiện | Không coi in-process listener là durable |
| Concurrent writers | Hai transactions cập nhật cùng entity | Revision monotonic, không lost update |
| Replica read | Replica giữ rev41 sau primary rev42 | Min revision gate không trả rev41 |
| External script | SQL writer bypass ORM/source service | Invalidation coverage phải đầy đủ |

Không coi test bằng H2/in-memory là bằng chứng cho WAL/binlog, CDC, locks, network failover hoặc replica lag thực. Chọn DB/connector cùng họ với production khi semantics ảnh hưởng chính xác kết quả.

## 13. Tình huống race khác: refresh async, cache âm và query result

### 13.1. Refresh hoàn tất sau khi writer update

~~~text
Cache ban đầu: product rev41.
Refresh R: bắt đầu reload, đọc rev41.
Writer W: COMMIT rev42, invalidate/advance epoch.
Refresh R: hoàn tất async với rev41.
Reader C: chỉ chấp nhận rev42.
~~~

Với Caffeine `refreshAfterWrite` hoặc custom `CompletableFuture`/scheduler, **đừng giả** future hoàn tất sau invalidate luôn làm bẩn cache. API/provider có những quy tắc đồng bộ riêng; test trực tiếp bằng API thực và quan sát cache state. Nếu pipeline custom tự `cache.put` khi Future complete, lịch này có thể gây stale fill như cache-aside. Đối với loader mới, kiểm tra revision fence/epoch **khi kết quả sẵn sàng**, không chỉ lúc task được submit.

### 13.2. Một refresh task cũ có thể ghi đè refresh mới

~~~mermaid
sequenceDiagram
    participant A as Refresh A
    participant B as Refresh B
    participant S as Source
    participant C as Cache
    A->>S: Load rev41 (slow)
    B->>S: Load rev42 (fast)
    S-->>B: rev42
    B->>C: PUT rev42
    S-->>A: rev41
    A->>C: PUT rev41
    Note over C: Last completion wins nếu không CAS
~~~

Test bắt đầu hai loads, chặn A trước put, để B put rev42 xong rồi thả A. Cache phải giữ `revision>=42` (hoặc A phải bị reject). **Last write wins** theo wall-clock completion order không đồng nghĩa **newest source revision wins**.

### 13.3. Negative cache: Missing được điền sau CREATE

~~~text
A: GET product 999 -> DB authoritative Missing
A: pause before cache PUT Missing
B: INSERT product 999; COMMIT rev42
B: invalidate negative cache key for 999
A: PUT Missing sau invalidation
C: GET product 999 -> cached Missing, trả 404 sai
~~~

Nếu dùng Caffeine đồng bộ `Cache.get(key, loader)`, behavior có thể khác tùy provider; fixture này dùng manual cache-aside hoặc asynchronous negative fill tách rời. Với Caffeine **không dựa vào loader trả null để cache negative**; cache typed `LookupResult.Found`/`LookupResult.Missing` với revision/epoch phù hợp và TTL riêng.

~~~java
// LookupResult.java
package example.caching;

public sealed interface LookupResult
        permits LookupResult.Found, LookupResult.Missing {

    record Found(ProductSnapshot value) implements LookupResult {}
    record Missing(
            long productId,
            long observedDatasetRevision
    ) implements LookupResult {}
}
~~~

`Missing` không có entity revision vì entity chưa tồn tại; dùng **dataset/tenant generation** có semantics bao phủ CREATE. Nếu cache negative ID lần đầu rồi sau đó DB mới tạo product, test phải chứng minh reader ở generation mới không dùng Missing cũ. Không biến DB timeout, Redis error hoặc permission denied thành Missing có vẻ “hợp lệ”.

### 13.4. Query cache: entity mới gia nhập filter

~~~text
Dataset revision41:
  products where ACTIVE, sort=price, page=0 -> [A,B].

Reader R:
  SELECT query result [A,B], pause before cache put.

Writer W:
  product C: INACTIVE -> ACTIVE; COMMIT revision42.
  invalidate query region / advance dataset epoch42.

Reader R:
  put query [A,B] sau invalidation.

New reader:
  request ACTIVE current epoch42 -> phải có C nếu thuộc page/sort.
~~~

Chỉ evict theo ID A/B/C không đủ nếu old cached query không chứa C. Test membership, order, page boundaries, count và join-dependent projections; versioned query key nên chứa **đúng dataset/query dependency revision**, không chỉ entity revision của các rows đã xuất hiện.

### 13.5. Sort và pagination có thể sai dù mọi entity value đúng

Một product mới được INSERT ở đầu thứ tự `createdAt DESC` khiến kết quả trang 0 và trang 1 dịch vị trí. Nếu cache chỉ invalidated trang 0, trang 1 cũ có thể làm trùng/mất item khi người dùng chuyển trang. Test query across pages dưới cùng snapshot generation hoặc version token, tránh trộn page rev41 với page rev42 trong một trải nghiệm yêu cầu consistency. Với UI chấp nhận eventual stale, ghi nhận giới hạn và cursor/snapshot semantics rõ.

### 13.6. Cache stampede và stale fill là hai vấn đề riêng

Một distributed lock/single-flight có thể bảo đảm mỗi key chỉ có một loader, làm giảm DB QPS, nhưng loader đó vẫn có thể lấy rev41 trước commit rồi ghi sau invalidation. Ngược lại, revision fence có thể ngăn ghi stale nhưng hàng nghìn distinct keys miss đồng loạt vẫn quá tải DB. **Test correctness** và **test nguồn chịu tải** phải có oracle riêng:

~~~text
Correctness:
  no stale result for minRevision42;
  no rev41 overwrite after rev42 fence.

Load protection:
  source concurrent calls <= configured budget;
  hot-key source loads coalesced;
  wide-key misses shed/degraded as specified;
  no unbounded refresh queue.
~~~

### 13.7. Stale-if-error không được làm biến mất oracle

Nếu public catalog chấp nhận stale trong một hard age, test có thể cho phép trả rev41 kèm metadata `asOf` khi Redis/DB lỗi. Nhưng nếu minRevision42 hoặc workflow là permission/checkout, stale fallback có thể bị cấm. Không dùng test “result không null” làm bằng chứng; kiểm tra **revision, age, business policy và degraded flag** trong response.

## 14. Nhiều pod: Redis L2 đúng nhưng Caffeine L1 vẫn cũ

### 14.1. Invalidation của một JVM không tự đồng bộ cả cụm

~~~mermaid
sequenceDiagram
    participant A as Pod A Caffeine
    participant B as Pod B Caffeine
    participant R as Redis L2
    participant D as DB Primary
    D-->>A: Source rev41
    A->>A: Cache rev41
    D-->>B: Source rev41
    B->>B: Cache rev41
    D->>D: Writer COMMIT rev42
    D-->>R: Event invalidate / epoch42
    R->>R: Delete old / publish revision
    R-->>A: Invalidation received
    A->>A: Evict rev41
    Note over B: Pod B offline, missed Pub/Sub message
    B-->>B: GET returns cached rev41
~~~

Redis L2 có thể đúng khi Caffeine L1 ở pod B còn sai. Một test chỉ dùng một Spring ApplicationContext và một local cache manager **không đủ** cho kiến trúc L1/L2 phân tán.

### 14.2. Unit-style test mô phỏng hai cache instances

~~~java
// TwoPodCacheTest.java
package example.caching;

import static org.junit.jupiter.api.Assertions.*;
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import org.junit.jupiter.api.Test;

class TwoPodCacheTest {
    @Test
    void evictingPodAAndRedisDoesNotEvictPodB() {
        Cache<Long, ProductSnapshot> podA =
                Caffeine.newBuilder().maximumSize(100).build();
        Cache<Long, ProductSnapshot> podB =
                Caffeine.newBuilder().maximumSize(100).build();

        ProductSnapshot old =
                new ProductSnapshot(982L, "ACTIVE", 41L);
        podA.put(982L, old);
        podB.put(982L, old);

        // Sau DB COMMIT42: event chỉ tới pod A.
        podA.invalidate(982L);
        // Redis L2 cũng đã evict, nhưng L1 của pod B độc lập.

        assertNull(podA.getIfPresent(982L));
        assertEquals(41L, podB.getIfPresent(982L).revision());

        // Test sửa lỗi: sau khi pod B reconcile/replay,
        // nó không còn trả rev41 cho minRevision42.
        podB.invalidate(982L);
        assertNull(podB.getIfPresent(982L));
    }
}
~~~

Test này minh họa **phân tách không gian lưu trữ**; không đo semantics Pub/Sub hoặc cơ chế replay thực. Integration test nên chạy **hai application instances thật**, một Redis L2 và một event pipeline, sau đó khiến pod B mất kết nối đúng lúc COMMIT, kiểm tra quy trình durable replay/reconciliation hoặc hard TTL trong ngân sách.

### 14.3. Định nghĩa hai điều kiện hội tụ

1. **Sau khi reader ở pod B nhận minimumRevision42:** phải bỏ qua/không phục vụ L1 rev41 ngay, dù chưa nhận event.
2. **Khi không có minRevision:** mọi pod phải hội tụ trong stale budget đã công bố (qua event replay, periodic canonical revision check hoặc hard expiration).

Không thể chỉ test Redis keys rồi kết luận tất cả API đã mới. Browser/CDN cũng có freshness vòng đời riêng; một response `Cache-Control: max-age=120` có thể tiếp tục được client dùng dù backend đã được sửa trong 1 giây.

### 14.4. Redis Pub/Sub so với durable event

Redis Pub/Sub thông thường không replay message cho subscriber offline. Redis Streams, Kafka/outbox hoặc durable changelog có replay/checkpoint, nhưng vẫn phải thiết kế ack, idempotency, ordering và resilience cho consumer. Một duplicate hoặc out-of-order event không được hạ epoch 42 về 41. Test phải bao gồm **consumer disconnect, reconnect, log retention expired, resnapshot**, và fallback theo business contract.

## 15. Lịch race từ read replica, CDC và external writer

### 15.1. Epoch42 nhưng loader lấy rev41 từ replica

~~~text
T0  DB primary COMMIT product rev42.
T1  CDC/Redis epoch đã advance 42.
T2  DB replica vẫn ở rev41.
T3  Reader MISS cache key product:982:epoch42.
T4  Loader đọc replica rev41.
T5  Sai nếu PUT rev41 dưới epoch42 / trả rev41 cho minRev42.
~~~

Đây **không** phải race đơn thuần giữa `cache.put` và `cache.evict`; đó là race **nguồn đồng bộ chậm với metadata epoch**. Fix: loader kiểm tra source snapshot revision đạt minimum, đợi replica theo deadline, route primary hoặc trả retryable error. Không đánh dấu `cachedAt=now` rồi xem đó là snapshot mới.

### 15.2. Fake test với replica lag có chủ đích

~~~java
// ReplicaLagContractTest.java
package example.caching;

import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class ReplicaLagContractTest {
    @Test
    void replicaValueBelowRequiredRevisionMustNotBeAccepted() {
        ProductSnapshot primary =
                new ProductSnapshot(982L, "INACTIVE", 42L);
        ProductSnapshot replica =
                new ProductSnapshot(982L, "ACTIVE", 41L);

        long requiredRevision = 42L;
        assertTrue(replica.revision() < requiredRevision);

        // Một loader có min-revision gate phải reject replica.
        ProductSnapshot chosen = replica.revision() >= requiredRevision
                ? replica
                : primary; // minh họa fallback primary

        assertEquals(42L, chosen.revision());
        assertEquals("INACTIVE", chosen.status());
    }
}
~~~

Test trên chỉ xác minh **quy tắc lựa chọn**; để kiểm tra read replica thật cần mô phỏng độ trễ replication/snapshot ở đúng database topology. Không được dựa vào assertion `primary.revision()==42` để suy `replica` đã bắt kịp, và không dùng test H2 để tuyên bố đã kiểm tra WAL/binlog lag.

### 15.3. CDC event được áp muộn hơn cache fill

~~~text
DB COMMIT rev42.
CDC connector chậm 10 giây.
Reader đọc cache rev41 trong khoảng này.
Consumer finally advances epoch42.
Reader khác lấy rev42.
~~~

Với eventual consistency budget 30 giây, lịch này có thể hợp lệ. Với permission revoke phải áp tức thời, không thể dựa vào một change feed eventual không có guard phù hợp. Test đo **commit-to-visible** và so với contract từng luồng; một test đòi “ngay sau COMMIT mọi pod phải rev42” trong kiến trúc eventual sẽ tạo false failure.

### 15.4. Event đến sai thứ tự

~~~text
Committed events: rev42, rev43.
Delivered order:   rev43 rồi rev42.

Sai: cache_epoch = last_event_revision
     => epoch từ 43 giảm về 42.

Đúng: epoch = monotonic_max(epoch, eventRevision)
     + so với canonical source khi cần.
~~~

Test duplicates, retries, partitions và out-of-order deliveries. `updatedAt` theo đồng hồ nhiều writers không luôn tạo một ordering đáng tin; dùng source-managed revision/sequence có scope rõ. Khi DB restore làm revision reset, thêm source incarnation/generation để tránh key reuse với lịch sử khác.

### 15.5. Outbox không tự bao phủ writer ngoài ứng dụng

Một service có transactional outbox và `@TransactionalEventListener` vẫn có thể bị bypass bởi DBA/ETL chạy `UPDATE products ...` trực tiếp. Nếu script không ghi outbox, cache invalidation không xảy ra. Kiểm thử cần thực hiện một **committed JDBC update ngoài ORM**, rồi kiểm chứng CDC/trigger/revision polling hoặc quy trình controlled update thực sự phát signal. Một unit test chỉ gọi `ProductService.update` không phát hiện lỗ hổng coverage này.

### 15.6. Thứ tự nguồn, sự kiện và cache không bảo đảm exactly-once

~~~mermaid
flowchart TD
    A["DB COMMIT rev42"] --> B["Outbox/CDC event"]
    B --> C["Event consumer"]
    C --> D{"Apply epoch/fence thành công?"}
    D -->|Có| E["ACK/checkpoint"]
    D -->|Lỗi| F["Retry/replay có kiểm soát"]
    F --> C
    E --> G["L1 pods/HTTP cache hội tụ"]
~~~

Nếu consumer crash **sau apply nhưng trước ACK**, event rev42 có thể được gửi lại; handler phải idempotent. Nếu ACK trước khi apply thành công, event có thể mất và cache stale. Redis eviction thành công không có nghĩa tất cả L1 pods hoặc HTTP clients đã hội tụ. Test từng vị trí crash có ý nghĩa hơn chỉ đo queue depth.

### 15.7. Kiểm thử ngoài cache value: quyền và giá giao dịch

Cached `canApprove=true` rev41 sau khi DB revoke rev42 có thể gây lỗi an ninh; cached price/inventory hint rev41 dùng để checkout có thể tạo quyết định sai. Test API **hành động** phải bảo vệ invariant tại policy authority, quote/reservation hoặc conditional source write — không đủ assert cache đã evict. Một hệ thống có thể chấp nhận stale trên catalog display nhưng phải fail closed ở quyết định nhạy nếu không kiểm chứng được nguồn.

## 16. Thiết kế test harness tái lập, không tạo flaky race

### 16.1. Chặn ở điểm chuyển tiếp, không chặn theo số milliseconds

Một test tốt cần chọn các “cửa sổ” có nghĩa nghiệp vụ:

| Điểm chặn | Actor | Ý nghĩa |
| --- | --- | --- |
| Sau cache miss, trước DB SELECT | Reader | Writer có thể COMMIT trước khi reader bắt đầu lấy snapshot |
| Sau DB SELECT rev41, trước cache PUT | Reader | **Race chính**: old snapshot điền sau eviction |
| Sau DB UPDATE, trước COMMIT | Writer | Test evict-before-commit / isolation |
| Sau COMMIT, trước invalidate | Writer | Đo consistency window và fault handling |
| Sau invalidation, trước CDC ACK | Consumer | Test retry/idempotency khi crash |
| Sau read replica rev41, trước PUT epoch42 | Loader | Ngăn lưu old snapshot trong new generation |
| Sau Redis PUT, trước Caffeine L1 event | Pod | Test multi-layer stale window |
| Sau async refresh DB read, trước future completion | Refresh | Test old async result overwrite current |

Không nên thêm các hook như `waitForTestSignal` vào logic production nếu không có cơ chế cô lập/loại bỏ chúng. Trong unit/integration test có thể dùng fake repository, mock adapter với latch, một test-only executor hoặc injected callback như `afterSourceRead` ở mục 5.

### 16.2. Trace lịch xen kẽ thay cho sleep

~~~java
// RaceTrace.java
package example.caching;

import java.util.ArrayList;
import java.util.List;

public final class RaceTrace {
    public record Step(String actor, String event) {}

    private final List<Step> steps = new ArrayList<>();

    public synchronized void record(
            String actor, String event) {
        steps.add(new Step(actor, event));
    }

    public synchronized List<Step> snapshot() {
        return List.copyOf(steps);
    }
}
~~~

Ví dụ khi test chạy, ghi các mốc `A:SOURCE_REV41`, `B:COMMIT_REV42`, `B:INVALIDATION_APPLIED`, `A:PUT_REV41`. Assertion nên kiểm tra thứ tự các mốc và result cuối. Với tracing thực, không gắn raw PII/cache key vào log; sử dụng fingerprint/trace ID trong phạm vi cần thiết.

### 16.3. Điều phối hai chiều bằng barrier có thể tạo deadlock

Giả sử Caffeine `Cache.get(key, loader)` giữ cơ chế đồng bộ theo key. Nếu main test thread gọi `invalidate(key)` và đợi nó trả **trong khi loader đang giữ lock và chờ latch do main giữ**, test có thể deadlock do lịch test không tương thích provider, không phải bug production.

Giải pháp:

1. Chạy `invalidate` ở thread riêng nếu muốn đo liệu nó có block; test thread điều phối vẫn có thể thả loader.
2. Cho `Future.get(timeout)`/`await(timeout)` để test kết thúc có kết luận nếu actor kẹt.
3. Không coi “invalidation không xen vào giữa mappingFunction” là lỗi của Caffeine khi API đã serialize cùng key; thay vào đó tìm race khác từ DB commit/replica/source.
4. Test đường `getIfPresent + put` riêng với đường `get(key, mappingFunction)`; không dùng một lịch cho mọi API.

### 16.4. Kết thúc và cleanup bắt buộc

Mọi test có latch phải có `finally` giải phóng waiters dù một assertion thất bại. Pool phải được shutdown; network/DB test cần đóng connections/containers theo lifecycle test. Test không được để một future bị kẹt làm suite CI chờ vô hạn. Với JUnit 5 có thể thêm `@Timeout` cho test cả suite, nhưng `@Timeout` **không thay thế** các latch điều phối thứ tự.

### 16.5. Đo expiry không cần Thread.sleep

~~~java
// CaffeineFakeTickerTest.java
package example.caching;

import static org.junit.jupiter.api.Assertions.*;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;
import org.junit.jupiter.api.Test;

class CaffeineFakeTickerTest {
    @Test
    void expiredEntryRequiresLoadAgain() {
        AtomicLong nanos = new AtomicLong();
        var cache = Caffeine.newBuilder()
                .ticker(nanos::get)
                .expireAfterWrite(Duration.ofSeconds(10))
                .<Long, String>build();

        cache.put(982L, "rev41");
        assertEquals("rev41", cache.getIfPresent(982L));

        nanos.addAndGet(TimeUnit.SECONDS.toNanos(11));
        assertNull(cache.getIfPresent(982L));
    }
}
~~~

Fake `Ticker` giúp test TTL/expiration đúng điều kiện thời gian trong cache local mà không ngủ. Nó không chứng minh **maximum staleness từ DB commit**, vì loader có thể lấy snapshot cũ từ replica trước khi put. Đối với Redis TTL, dùng môi trường integration và có chiến lược test riêng cho thời gian network/server (đừng dùng sleep như bằng chứng race transaction).

### 16.6. Test eventually cần deadline và oracle đủ mạnh

Khi đánh giá CDC/eventual consistency, có thể dùng bounded polling (chẳng hạn Awaitility hoặc thư viện tương đương) để đợi **reader API thực sự trả rev42**, với timeout bằng testing budget. Việc polling không tạo thứ tự commit → event; test phải xác minh writer commit trước, sau đó quan sát hội tụ. Nếu hết deadline, thu trace source revision, consumer lag, Redis state và L1 metadata để phân loại nguyên nhân.

### 16.7. Unit, integration, stress và fault injection có vai trò khác nhau

| Loại test | Chứng minh được | Không chứng minh được một mình |
| --- | --- | --- |
| Deterministic unit with latches | Logic race/ordering cụ thể ở cache adapter | DB isolation, Redis network semantics |
| Spring integration | AOP proxy, annotations, transaction listener, cache manager | Multi-process failover/CDC broker đầy đủ |
| Testcontainers DB + Redis | Commit và cache operation thực, Lua, timeouts | Mọi timing/failure topology của production |
| Multi-instance end-to-end | L1/L2 invalidation, offline consumer, HTTP cache | Tất cả lịch bất khả thi/hiếm gặp |
| Stress/load test | Throughput, p99, source QPS, contention, stampede | Bảo đảm một interleaving cụ thể đã xảy ra |
| Fault injection/chaos trong môi trường an toàn | Recovery, retry, availability/freshness SLO | Formal proof hoặc tất cả lỗi dữ liệu |

## 17. Quan sát race trong vận hành và kết nối với bài test

### 17.1. Những tín hiệu nên có ở cache adapter

| Metric/tín hiệu | Mục đích | Cảnh báo cần cẩn thận |
| --- | --- | --- |
| `cache.fill.attempts` | Bao nhiêu loads thử put | Tăng do cold cache hay do stampede? |
| `cache.fill.stale_rejected` | Bao nhiêu loaded snapshots bị từ chối vì revision thấp | Dấu hiệu loader chậm/event đến sớm; không tự là user error |
| `cache.fill.source_revision_gap` | Chênh source/current epoch theo scope | Phải có revision ordering đáng tin |
| `cache.invalidate.applied` | Event/revision được áp vào cache | Không đồng nghĩa mọi L1/HTTP đã mới |
| `cache.invalidate.errors` | Cache eviction/epoch advance thất bại | Có thể cần replay/reconcile |
| `cache.loader.duration` | DB/source load latency p95/p99 | Loader lâu mở rộng race window |
| `cache.loader.inflight` | Bao nhiêu loads đang chạy | Dồn tải/cache stampede |
| `cache.get.min_revision_rejected` | Cache hit không đạt caller minimum revision | Có thể có replica lag/read-your-writes issue |
| `cdc.commit_to_applied_lag` | Từ source commit đến consumer apply | Không thay thế API commit-to-visible |
| `api.stale_violation` | Response không thỏa freshness contract | Phải gắn với data scope và policy |

Tên metrics chỉ là gợi ý cho app instrumentation, **không phải các metric built-in có sẵn của Caffeine, Redis hoặc Spring**. Caffeine `recordStats()` chủ yếu cung cấp hit/miss/load/eviction stats; nó không tự đo source DB committed revision hay reject fence. Gắn custom counters/timers tại gateway/adapter, có giới hạn tags.

### 17.2. Trace một race

~~~text
trace=sampled-124 (không kèm raw key hoặc PII)
ReaderA cache_miss:        epoch=41, t=0
ReaderA source_loaded:     revision=41, t=10ms
WriterB source_committed:  revision=42, t=12ms
WriterB cache_advanced:    floor=42, t=16ms
ReaderA cache_fill:        candidate=41, t=20ms
ReaderA cache_fill_result: STALE_REJECTED
ReaderC response:          revision=42, t=28ms
~~~

Một trace như vậy vừa xác nhận thứ tự, vừa cho biết revision fence đã hoạt động. Trong production, không dựa hoàn toàn vào wall-clock của nhiều host (clock skew); có thể dùng logical revision, span relationships và monotonic elapsed times trong một process. `t=...` chỉ là ví dụ minh họa, không phải đo thực tế.

### 17.3. Phân biệt hit ratio và correctness

~~~text
Case 1:
  Cache hit ratio = 99%
  Source QPS giảm mạnh
  Product list vẫn trả rev41 sau COMMIT rev42 quá stale budget
  => Caching hiệu quả về throughput nhưng sai freshness.

Case 2:
  Cache hit ratio = 92%
  Old cache fills bị reject
  Read-your-writes với minRev42 luôn đạt hoặc trả lỗi rõ
  Source QPS trong budget, API p99 trong SLO
  => Có thể là hệ thống tốt hơn về tổng thể.
~~~

Không đặt mục tiêu `stale_rejected=0` tuyệt đối: khi có concurrent readers/writers bình thường, việc **từ chối fill cũ** có thể là dấu hiệu hệ thống đang bảo vệ correctness. Điều cần báo động là **stale response vi phạm contract**, **rejection tăng bất thường do loader chậm**, hoặc **source overload do retries/cold cache**.

### 17.4. Tách các tầng và truy vết giá trị

Đối với một request, nên xác định nó nhận từ **Caffeine L1**, **Redis L2**, **read replica**, **DB primary** hay **HTTP/CDN**; revision/value metadata tương ứng; cache fill được accept/reject; liệu minRevision gate đã chạy không. Nếu controller trả 200 sau một L1 hit, Redis `GET` metrics bằng 0 **không chứng minh Redis đang đúng hay sai**. Theo dõi cache-layer distribution và external event watermarks.

### 17.5. Bảo vệ hệ thống metrics khỏi key cardinality explosion

Không gắn raw cache key, productId, email, tenantId tùy ý, SQL, event ID hoặc session token vào Prometheus labels. Dùng những nhãn hữu hạn như `cache_name`, `layer`, `workflow`, `outcome`, `revision_gap_bucket`, `event_type`; sampled traces có redaction và phân quyền để điều tra từng request. Một triệu unique cache keys có thể tạo một triệu metric series nếu instrument sai, biến công cụ đo thành nguồn outage.

### 17.6. Cảnh báo dựa trên hậu quả

- Commit-to-visible của workflow vượt ngân sách; sampled read/check revision xác nhận stale.
- Source revisions đã advance nhưng một số L1 pods vẫn giữ epoch cũ quá hard age.
- Redis cache fill stale rejection rate tăng cùng loader p99/replica lag.
- Consumer retry/backlog tăng, canonical-applied revision gap kéo dài.
- Cold cache/epoch advance làm DB QPS vượt giới hạn, Hikari pending và API p99 tăng.
- Permission revoke hoặc checkout action nhận cached stale allow/stock: xử lý theo severity correctness/security cao, không chỉ một chart latency.

## 18. Ma trận test theo lịch, dữ liệu và công nghệ

Khi QA một caching subsystem, đừng chỉ tạo một test “invalidate sau save”. Sử dụng ma trận theo **đối tượng dữ liệu**, **thứ tự tác vụ**, **nguồn**, **tầng cache** và **freshness contract**.

### 18.1. Lịch cạnh tranh bắt buộc

| ID | Lịch được điều phối | Assertion chính |
| --- | --- | --- |
| R01 | A đọc rev41, B COMMIT42+evict, A put rev41 muộn | Old fill không lọt current namespace/fence |
| R02 | B invalidate trước DB COMMIT, A miss và đọc rev41 | Không giữ rev41 sau khi COMMIT theo contract |
| R03 | A put rev41, B COMMIT42+invalidate | Invalidation loại rev41 hoặc epoch mới được chọn |
| R04 | Refresh A rev41 chậm, refresh B rev42 nhanh put trước | A không overwrite rev42 |
| R05 | Một Caffeine `get(key, loader)` và concurrent invalidate | Kết quả theo provider semantics, không deadlock; reader gate đúng |
| R06 | 100 callers cùng miss một hot key | Source loads được coalesce/bounded |
| R07 | 100 keys khác nhau cùng miss | Source concurrency/rate không vượt budget |
| R08 | Replica rev41, primary rev42, epoch42 | Không fill rev41 dưới epoch42 |
| R09 | Source rev42, Redis event rev43 rồi rev42 | Epoch không giảm |
| R10 | Redis floor42, old loader rev41 put sau event | CAS trả rejected |
| R11 | Fence TTL/cleanup hết trong khi old loader vẫn chờ | Không mất bảo vệ hoặc có canonical gate |
| R12 | Writer COMMIT nhưng cache evict thất bại | Repair/reconcile hoặc stale policy theo budget |
| R13 | CDC consumer crash sau apply trước ACK | Retry idempotent, không đảo version |
| R14 | CDC consumer ACK trước apply fail | Test phát hiện gap và yêu cầu replay |
| R15 | Pod B offline trong Pub/Sub invalidation | Hard age/reconciliation/min revision bảo vệ B |
| R16 | Negative Missing rev41; CREATE rev42 trước put | Không cache Missing cho current dataset |
| R17 | Row C ngoài query được UPDATE vào filter | Cached list/count/order đúng theo generation |
| R18 | INSERT thay đổi page boundaries | Không trộn pages khác snapshot theo contract |
| R19 | Writer rollback | Không advance cache epoch cho write chưa commit |
| R20 | External SQL bypass ORM | CDC/revision/invalidation coverage có hiệu lực |

### 18.2. Biến thể về hạ tầng

| Trục | Các giá trị cần cân nhắc |
| --- | --- |
| Cache provider | Manual map, Caffeine `Cache`/`LoadingCache`, Redis, Spring Cache |
| Tầng | L1 only, L2 only, L1+L2, HTTP/CDN |
| Độ mới | Strict min revision, read-your-writes, bounded eventual, stale-if-error |
| Source | JDBC primary, read replica, ORM persistence context, ETL/external SQL |
| Event | In-process listener, outbox, CDC, Pub/Sub, durable stream |
| Failure | Cache GET/PUT/EVICT timeout, consumer offline, source timeout/rollback |
| Keys | Entity ID, negative result, query membership, page/count, tenant/permission scope |
| Concurrency | Một JVM, nhiều threads, nhiều pods, Redis failover, duplicate retries |
| Storage | Versioned namespace, revision CAS/fence, TTL/eviction, serializer migration |

Không cần chạy tích Descartes của mọi trục (có thể thành hàng nghìn tổ hợp). Chọn **cặp tương tác có nguy cơ cao**, thiết lập minimum regression suite, bổ sung test sau mỗi sự cố thật và luôn có một test thể hiện lịch **R01** trên implementation liên quan.

### 18.3. Tiêu chí chấp nhận rõ ràng

~~~text
Given:
  DB product rev41 ban đầu; cache miss.
  Business contract requires minRev42 sau write của caller.

When:
  ReaderA loads rev41, waits before cache fill.
  WriterB COMMIT rev42 and invalidation/fence applied.
  ReaderA resumes and attempts fill.

Then:
  Reader with minRev42 MUST NOT receive rev41.
  Old loader MUST NOT populate current rev42 namespace.
  If source unavailable, API fails/degrades per contract,
  not silently fall back to stale success.
  Cache/source load remains within configured bounds.
~~~

Với eventual UI không có minRevision, chấp nhận một cached rev41 sau COMMIT có thể hợp lệ **đến stale deadline**. Thêm test cùng lịch với clock/synthetic probes để chứng minh sau hard deadline thì không còn phục vụ rev41. Không sử dụng một oracle strong-consistency cho tất cả data classes.

### 18.4. Dùng seed và lịch trace khi stress test

Khi fuzz concurrent requests, log random seed, actor names, test-only logical event order, source versions và revision gates để có thể tái hiện. Stress test giúp phát hiện lỗ hổng khác lịch R01, nhưng khi có failure cần rút ra **minimal deterministic schedule** và đưa vào regression suite. Đừng coi một lần chạy stress 10 phút không lỗi là bằng chứng hệ thống không còn race.

## 19. Tình huống thực hành và cách giải thích kết quả

### A. DB đúng nhưng cache tiếp tục sai

Một request GET cache miss đã lấy rev41, writer UPDATE+COMMIT rev42 và gọi Redis DEL; request GET cũ đặt rev41 trở lại sau DEL. Kiểm tra DB mới thấy rev42, nhưng API vẫn trả rev41.

**Phân tích:** Đây là stale repopulation, không nhất thiết do DB transaction sai. Tạo latch ngay sau nguồn đọc, đảo lịch B commit/invalidate trước A put, kiểm tra current key; dùng revision fence/epoch hoặc API minRevision gate. TTL chỉ giới hạn vòng đời entry khi nguồn nạp đúng, không loại được cửa sổ này về nguyên tắc.

### B. Unit test chỉ gọi get hai lần, mọi thứ PASS

Developer gọi `reader.get(id)` hai lần rồi assert DB repository call count là 1. Sau triển khai, user đôi lúc nhìn thấy product bị hủy vẫn ACTIVE.

**Phân tích:** Test chứng minh hit path nhưng không có writer đồng thời. Thêm deterministic reader/writer schedule, explicit COMMIT và stale readback; phân biệt test hiệu năng cache với test consistency.

### C. Caffeine Cache.get không tái hiện lỗi manual map

Test chặn mappingFunction của `cache.get(id, loader)` rồi cố invalidate ngay; invalidate bị chờ hoặc operation serialize theo provider. Test timeout và team kết luận Caffeine “treo”.

**Phân tích:** Test harness có thể tự tạo deadlock vì main thread giữ latch mà lại đợi thao tác cần loader giải phóng. Chạy invalidate trên thread khác, thả loader có kiểm soát, quan sát semantics API thực; không ép lịch dành cho `getIfPresent + put` lên `get(key, loader)`. Tiếp tục kiểm tra source commit/read replica freshness độc lập.

### D. AFTER_COMMIT listener được thêm nhưng stale fill vẫn xuất hiện

Team chuyển `@CacheEvict` sang `@TransactionalEventListener(AFTER_COMMIT)`. Loader đã đọc rev41 trước commit và put sau listener.

**Phân tích:** AFTER_COMMIT sửa ordering của eviction relative to transaction, không khóa toàn bộ old readers. Test cả R01 và R02; dùng epoch/CAS hoặc minRev, và outbox nếu cần chống crash sau commit.

### E. Transaction test mặc định rollback

Spring test có `@Transactional` ở class và gọi update; EntityManager cùng thread nhìn rev42 nhưng transaction test rollback cuối cùng. Reader thread độc lập vẫn thấy rev41.

**Phân tích:** Test chưa có committed writer; không thể kết luận invalidation sai. Dùng `TransactionTemplate`/transaction boundary rõ, chờ COMMIT và tách DB connections khi test race.

### F. Redis Lua CAS đúng nhưng nguồn lấy từ replica cũ

Redis floor rev41, writer COMMIT42 ở primary, CDC còn lag. Loader từ replica rev41, script cho put rev41 trước khi event42 áp.

**Phân tích:** CAS chỉ bảo vệ revision **đã biết trong Redis**. Nó không tạo nguồn sự thật tức thời. Khi caller có minRevision42, gate ở API/loader phải từ chối rev41 hoặc route primary; với eventual UI đo commit-to-visible sau event.

### G. Redis fence bị xóa trong cleanup

Sau writer COMMIT42, cache state hash có `floor=42`; background cleanup chạy `DEL hash`, old loader vẫn đang thực thi và cuối cùng put rev41.

**Phân tích:** Xóa fence trước khi old loaders hết quyền ghi làm mất bảo vệ. Test lifecycle fence theo max in-flight lifetime, key epoch/source generation, không chỉ test Lua scripts một lần. Quản lý memory metadata mà vẫn giữ monotonic safety.

### H. Query ACTIVE thiếu sản phẩm C sau cập nhật SQL

Cached result [A,B], writer bên ngoài ORM đổi C từ INACTIVE sang ACTIVE. Consumer chỉ evict cache theo IDs trong old cached list.

**Phân tích:** C không thuộc danh sách cũ nên reverse lookup theo IDs có thể bỏ sót query. Test membership, count và page/sort; dùng dataset/tenant epoch hoặc dependency graph bao phủ query input/result.

### I. Hai refreshes đảo thứ tự

Refresh A đọc rev41 và mất 300 ms; refresh B đọc rev42 và mất 20 ms rồi put. A hoàn tất sau B, ghi đè rev41 nếu cache adapter chỉ dùng last-completion-wins.

**Phân tích:** Ép lịch bằng hai latch, xác minh adapter reject A hoặc giữ revision cao nhất. Không dựa vào completion wall-clock làm “newest”.

### J. Negative cache trả 404 sau CREATE

Reader cache miss đọc Missing trước khi admin tạo entity; admin CREATE+COMMIT và evict; reader cũ put Missing muộn, các request sau nhận 404.

**Phân tích:** Negative result cũng cần epoch/version và TTL/scope; tập dữ liệu thay đổi qua INSERT làm Missing cũ hết hiệu lực. Đặc biệt không cache DB error/replica lag thành Missing.

### K. Redis đã mới nhưng một pod Caffeine còn cũ

Writer COMMIT rev42, Redis L2 được invalidate và Pod A L1 nhận event. Pod B offline lúc Pub/Sub broadcast; request ở B tiếp tục hit L1 rev41 mà không hỏi Redis.

**Phân tích:** Test ít nhất hai cache instances/pods và event disconnect/reconnect. Có minimum revision gate, durable replay/reconciliation hoặc hard stale age phù hợp. Chỉ assert Redis DEL thành công chưa chứng minh tính đúng đắn API toàn cụm.

### L. CDC event rev43 đến trước rev42

Consumer áp epoch43, sau đó một retry của event42 ghi `currentEpoch=42`, vô tình quay về namespace có cached data cũ.

**Phân tích:** Test duplicate/out-of-order events; epoch update chỉ **tăng đơn điệu** theo scope canonical. Redis CAS/max guard hoặc event sequencing có thể giúp; thêm source incarnation ID khi restore.

### M. CDC queue rỗng nhưng cache stale

Consumer ACK event trước khi Redis update thành công; message mất, queue depth về 0, cache vẫn rev41.

**Phân tích:** Queue depth không chứng minh applied revision. Test crash/ACK ordering, source vs applied watermark, durable replay và reconciliation. Metrics nhận event không đồng nghĩa event đã áp vào tất cả tầng.

### N. Event invalidation phát cho external writer nhưng không có outbox

Service có event sau ORM save, nhưng ETL sửa sản phẩm bằng SQL trực tiếp không phát event; cache giữ bản trước ETL đến TTL.

**Phân tích:** Đưa external SQL writer vào integration test thay vì chỉ gọi service; nếu cần coverage mọi write path, dùng DB change feed/trigger/canonical dataset revision protocol, cùng runbook khi CDC lag.

### O. Reader có minRevision42 nhưng API trả stale 200

Client vừa update product và nhận revision42, GET kế tiếp đi vào pod cũ, nhận rev41 từ L1; controller không thực hiện freshness gate trên cache hit.

**Phân tích:** Test read-your-writes qua hai pods. Kiểm tra minimum revision **trước khi trả hit**, không chỉ trong body của `@Cacheable` (body có thể không chạy khi hit). Nếu nguồn không thể đáp ứng thì trả lỗi/retry hợp lệ, không nói đã đáp ứng minRevision.

### P. Replica lag được che bằng cachedAt mới

Replica rev41 chậm 30 giây, Redis epoch42 đã công bố. Loader đặt `cachedAt=now` cho value rev41 và cho rằng entry mới.

**Phân tích:** Đo source snapshot revision/as-of đáng tin, không lấy cache fill timestamp làm độ mới DB. Test replica lag với minRevision42 và bảo đảm loader không đưa rev41 vào current epoch.

### Q. Bật @Cacheable(sync=true) khiến test giả định sai

Team đổi `@Cacheable(sync=true)` để giảm stampede nhưng vẫn dùng test/lỗi handler của non-sync path. Khi provider loader ném exception, cache behavior và exception wrapping khác kỳ vọng.

**Phân tích:** Kiểm thử `Cache.get(key, Callable)` theo provider/version thật; đừng tự suy `unless` hay `CacheErrorHandler` xử lý giống non-sync. Tính đúng đắn về DB revision vẫn cần một lớp riêng.

### R. Redis timeout sau PUT nhưng client retry

Old loader cố cache put rev41, Redis xử lý xong nhưng client timeout trước khi nhận phản hồi. Client retry sau khi event42 áp dụng.

**Phân tích:** Nếu put sử dụng fence CAS nguyên tử, retry rev41 bị reject sau floor42. Nếu dùng plain SET, retry có thể ghi lại stale. Test ambiguous outcome, idempotency và TTL/fence lifetime; timeout không chứng minh command chưa thực thi.

### S. User vừa mở hai trang catalog ở hai revisions

UI tải page0 từ rev41, writer INSERT một product đứng đầu rồi epoch42; UI tải page1 từ rev42. Kết quả hai trang bị trùng hoặc bỏ sót item.

**Phân tích:** Đây là consistency của **multi-request query snapshot**. Test với cursor/dataset generation nếu UI cần pagination ổn định; không chỉ từng page cache hit hợp lệ. Cùng tenant/version token cần được giữ xuyên các trang hoặc UI phải chấp nhận thay đổi và xử lý.

### T. Cache stampede giảm nhưng source QPS vẫn quá cao

Single-flight gộp 1.000 requests cùng một key thành một loader/JVM. Tuy nhiên 10.000 distinct keys cùng miss sau epoch advance, DB pool vẫn đầy.

**Phân tích:** Test hot-key và wide-key workloads riêng. Cần source rate/concurrency budget, bounded queues, jitter/prewarm, không chỉ single-flight hoặc fence. Việc từ chối stale fill có thể làm thêm miss, cần theo dõi p99 và DB QPS.

### U. Security revoke được xử lý như eventual catalog update

Cached `canApprove=true` rev41 còn trong TTL 30 giây sau khi admin COMMIT revoke rev42. Action approve nhận cached allow vì “chưa quá TTL”.

**Phân tích:** Authorization có freshness contract khác catalog display. Test action path: revoked allow không được dùng nếu policy yêu cầu revoke có hiệu lực khi commit; authority unavailable phải fail closed hoặc theo giao thức được phê duyệt.

### V. Backup restore làm revision giảm về số cũ

Source dữ liệu phục hồi từ snapshot rev35, Redis còn epoch42 từ lịch sử trước restore. Một code path giảm epoch về 35 để hoạt động, code khác tiếp tục dùng 42; cached values từ hai lịch sử bị trộn.

**Phân tích:** Revision chỉ monotonic trong một **source incarnation/lineage**. Test restore/failover với generation ID mới, purge/reconcile cache có kiểm soát và không reuse old namespace sai; không so rev35 với rev42 như cùng lịch sử.

## 20. Checklist triển khai bộ kiểm thử race giữa load và update

### 20.1. Trước khi viết test: nêu contract và actors

- [ ] Đã xác định nguồn có thẩm quyền, entity/query scope, tenant/permission và cách cấp revision/epoch.
- [ ] Mô tả rõ reader A, writer B, optional reader C, cache L1/L2 và DB/replica.
- [ ] Xác định nơi COMMIT thật xảy ra; không gọi `repository.save()` chưa commit là committed event.
- [ ] Nêu freshness contract: minimumRevision/read-your-writes, eventual stale budget hay authoritative decision.
- [ ] Phân biệt kết quả **stale được phép** với stale **vi phạm**, không áp mạnh nhất cho mọi luồng.
- [ ] Viết oracle storage/API/SLO, không chỉ kiểm tra DB hoặc cache PUT return code.
- [ ] Đã biết cache provider có per-key atomic loader/locking/refresh semantics nào; không áp manual-map lịch cho mọi API.

### 20.2. Lịch tái lập và test harness

- [ ] Có test miss→source read rev41→**pause before PUT**→COMMIT42→evict→resume old PUT.
- [ ] Dùng latch/barrier/test-only callbacks, không dùng sleep như công cụ tạo thứ tự.
- [ ] Có timeout an toàn ở latch/Future và `finally` luôn release waiters/cleanup executors.
- [ ] Đợi loader hoàn tất rồi kiểm tra cache current namespace; không assert quá sớm khi old task vẫn đang chạy.
- [ ] Test cả evict-before-commit và old-put-after-evict, vì chúng là hai cửa sổ khác nhau.
- [ ] Test asynchronous refresh completion đảo thứ tự và concurrent loaders cùng/khác key.
- [ ] Test đối với provider thật (`Caffeine Cache.get`, Spring proxy, Redis Lua), không chỉ fake `ConcurrentHashMap`.
- [ ] Test TTL với fake clock/Ticker; không nhầm cache age với source revision freshness.
- [ ] Có trace các mốc source-loaded, committed, invalidation-applied, cache-put-attempt, response revision.

### 20.3. Kiểm thử giải pháp chống stale fill

- [ ] Versioned keys có epoch canonical; old loader chỉ fill old namespace; read current epoch không nhầm old key.
- [ ] Loader ở epoch42 chỉ put snapshot rev42 hoặc hơn theo source ordering; không ghi rev41 vào new key khi replica lag.
- [ ] Revision fence/CAS được kiểm tra **nguyên tử** với cache put, không chỉ GET floor rồi SET tách lẻ.
- [ ] Writer/invalidation làm floor tăng đơn điệu và giữ floor qua cleanup/TTL tối thiểu cần thiết.
- [ ] Duplicate, retry, out-of-order events không giảm epoch; backup restore được xử lý bằng source generation/lineage.
- [ ] API minimum revision gate chạy trên cache hits và source-loaded responses; không trả stale 200 khi không đạt.
- [ ] Redis outage/recovery và cache PUT timeout có đường fallback/reconcile; không dùng plain SET retry để ghi lùi.
- [ ] Cross-pod Caffeine L1 và Redis L2 cùng có cơ chế hội tụ; Redis DEL không tự evict L1 pod offline.

### 20.4. Database, Spring và change streams

- [ ] Test JDBC với transaction/connection độc lập, đợi COMMIT thật, xác minh readback DB bằng transaction mới.
- [ ] Test `@Transactional`/`@CacheEvict`/`@TransactionalEventListener(AFTER_COMMIT)` theo thứ tự runtime thực.
- [ ] Không dựa vào test method `@Transactional` rollback để chứng minh commit/invalidation production.
- [ ] Test writer rollback không phát event hoặc làm epoch thay đổi sai.
- [ ] Test crash sau COMMIT trước eviction và consumer crash giữa apply/ACK; có outbox/CDC/replay nếu cần.
- [ ] Test external SQL/ETL bypass ORM listener; xác minh change-detection coverage.
- [ ] Test read replica lag, JDBC query timeout, transaction isolation và source snapshot provenance.
- [ ] Test query membership, sort, count, pagination và negative Missing, không chỉ lookup một ID.

### 20.5. Vận hành, tải nguồn và bảo mật

- [ ] Đã đo cache miss/load success/failure, stale fill rejected, minRevision rejects, epoch lag và commit-to-visible.
- [ ] Theo dõi source QPS/concurrency, Hikari pending, p95/p99, retry amplification và queue backlog.
- [ ] Hot-key single-flight và wide-key source admission có test riêng; không để anti-stale logic làm DB miss storm.
- [ ] TTL, eviction, old epoch retention và fence metadata có memory/capacity budget.
- [ ] Metrics labels chỉ chứa cache region/layer/workflow/outcome hữu hạn; raw ID/key/PII không xuất vào Prometheus.
- [ ] Có test security action sau revoke và checkout/stock reservation theo authority, không chấp nhận stale allow/stock chỉ vì cache TTL còn.
- [ ] Có fault test mất event, redis failover, replay, source timeout và quá trình cold recovery.
- [ ] Có runbook sửa race mà không `FLUSHALL` gây source overload hoặc bỏ qua freshness/business policy.

### 20.6. Quy trình điều tra khi production trả bản cũ sau COMMIT

1. **Xác nhận nguồn:** DB primary revision nào đã commit, lúc nào, phạm vi tenant/query nào; source replica có lag không?
2. **Xác định tầng trả kết quả:** browser/CDN, Caffeine L1, Redis L2 hay source; response có source revision/epoch nào?
3. **Dựng lịch:** loader bắt đầu trước hay sau commit, source-read trả rev nào, invalidate/epoch event áp khi nào, cache put kết thúc khi nào?
4. **Tái hiện bằng latch:** chặn đúng điểm source-read→cache-put, cho committed update/invalidation xen giữa, kiểm tra old loader.
5. **Kiểm tra fix:** minRevision gate, versioned key hoặc atomic fence hoạt động ở cùng scope, không chỉ “thêm một lần DEL”.
6. **Kiểm tra toàn cụm:** L1 pods, Redis Cluster/shards, CDC events, replica lag và HTTP cache đều đáp ứng contract.
7. **Đánh giá tác động:** stale violations, security/checkout decisions, source QPS, API p99, memory old generations và retries.
8. **Đưa vào regression suite:** lưu test lịch R01/R02/R04 và tình huống thực tế, kết hợp integration với DB/Redis và load test nguồn.

### 20.7. Bốn câu hỏi trước khi chấp nhận thiết kế

1. **Old loader có thể hoàn tất sau DB COMMIT và invalidation không?** Nếu có, nó ghi vào key nào, và có revision gate không?
2. **Nguồn nào bảo đảm revision mới?** DB primary, read replica có watermark, canonical epoch hay một event chỉ eventually delivered?
3. **Nếu một pod/cache/event mất kết nối, request cần current data nhận gì?** Result đúng revision, retryable error hay stale được business duyệt?
4. **Bộ test đã tạo đúng lịch và kiểm tra đúng invariant chưa?** Có chờ actors hoàn tất và đo impacts lên p99/source QPS không?

**Ghi nhớ:** Trong DATA_CACHING, **invalidate sau ghi chưa phải bằng chứng cache an toàn**. Một loader đọc rev41 trước COMMIT rev42 có thể hoàn tất muộn và điền rev41 sau khi `DEL`/eviction đã báo thành công. Hãy dùng **latch để ép lịch race**, phân biệt đồng bộ của Caffeine/Spring với consistency xuyên DB/Redis, áp **revision/epoch hoặc atomic fence** theo scope, và kiểm tra cả **response freshness, cache storage, read replica, CDC, multi-pod L1 và chi phí nguồn**. Một hệ thống cache tốt phải vừa giảm độ trễ và tải nguồn, vừa bảo vệ tính đúng đắn, độ mới, dung lượng và các bất biến nghiệp vụ khi đọc và ghi diễn ra đồng thời.
