# Kiểm thử đồng thời để phát hiện mất cập nhật hoặc ghi trùng

## 1. Hai yêu cầu cùng thành công nhưng trạng thái cuối vẫn sai

Một ứng dụng Java cập nhật số lượt quét một kiện hàng. Hai HTTP requests đồng thời đều đọc `scanCount=7`, cộng một rồi lưu `8`. Cả hai API có thể trả thành công, nhưng kỳ vọng nghiệp vụ là `9`.

```text
Trạng thái ban đầu: scanCount = 7

Request A                   Request B
---------                   ---------
READ 7                      READ 7
calculate 8                 calculate 8
WRITE 8                     WRITE 8

Trạng thái cuối: 8
Kỳ vọng: 9
=> Lost update
```

Một lỗi khác: cùng thông điệp `payment-confirmed:E450` được consumer xử lý hai lần sau timeout. Hai workers đều kiểm tra “chưa tồn tại bản ghi”, sau đó cùng ghi một khoản cộng vào tổng doanh thu. Khóa bản ghi gốc có thể không trùng, nhưng **hiệu ứng nghiệp vụ đã thực hiện hai lần**.

Bài **“Kiểm thử đồng thời để phát hiện mất cập nhật hoặc ghi trùng”** thuộc chương **Kiểm thử**, module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**. Module khảo sát ứng dụng Java truy cập NoSQL gồm document, key-value, wide-column và graph bằng MongoDB, Redis, Cassandra, Neo4j, đồng thời đánh giá chỉ mục, tính nhất quán, giao dịch, mở rộng và xử lý lỗi.

Mục tiêu không phải cho một test đi qua nhiều lần. Mục tiêu là tạo ra **bằng chứng có thể lặp lại** rằng từng loại truy cập dữ liệu thỏa các bất biến dưới contention, crash, retry và giao tiếp mạng không chắc chắn.

**Sau bài học, bạn có thể:**

1. Phân biệt lost update, duplicate insert, duplicate effect, write skew, stale read và unknown write outcome.
2. Viết bất biến kiểm thử về số dư, version, unique business key và idempotency receipt.
3. Tạo interleaving có điều khiển bằng `CountDownLatch`/`CyclicBarrier` để tái hiện race.
4. Hiểu `synchronized`, `AtomicInteger`, transaction, optimistic locking, CAS và unique constraint bảo vệ **những phạm vi khác nhau**.
5. Kiểm thử MongoDB atomic document updates/conditional version, Redis `WATCH`/`MULTI`/Lua, Cassandra `IF NOT EXISTS` LWT và Neo4j uniqueness/transaction locking.
6. Thử unknown outcome sau khi server commit nhưng client mất ACK; tránh retry non-idempotent.
7. Thử message duplicate, reorder, lease expiry, concurrent consumers và cross-store projection.
8. Thiết kế ma trận stress/fault injection, đo correctness song song với latency/throughput.
9. Xây runbook, checklist và test evidence để phát hiện lỗi hồi quy trước release.

**Quy tắc chính:** không dùng số requests trả HTTP `200` làm bằng chứng dữ liệu đúng; hãy kiểm tra **trạng thái sau cùng và lịch sử tác dụng** so với bất biến đã định nghĩa.

## 2. Các lỗi đồng thời thường bị gọi nhầm cùng một tên

| Hiện tượng | Ví dụ | Bất biến bị phá |
| --- | --- | --- |
| **Lost update** | A và B cùng đọc version 3 rồi ghi version 4 | Hai cập nhật hợp lệ nhưng chỉ một được phản ánh |
| **Duplicate insert** | Hai `find-then-insert` tạo hai node/bản ghi cùng business ID | Một business key có nhiều thực thể |
| **Duplicate effect** | Event E450 retry làm `INCR` hai lần | Một operationId được áp dụng nhiều hơn một lần |
| **Write skew** | Hai transactions đọc cùng tập rồi sửa hai rows khác nhau | Bất biến liên hàng bị phá dù không ghi đè cùng row |
| **Dirty/non-repeatable read** | Đọc dữ liệu trước khi transaction hoàn tất hoặc đọc hai thời điểm khác nhau | Read semantics không đúng hợp đồng |
| **Stale read** | Replica/cache trả version 8 dù đã cần version 9 | Độ mới/read-your-writes không đạt |
| **Reordering** | Event v19 áp trước v18, v18 ghi lùi | Version cuối không đơn điệu |
| **Check-then-act race** | `exists()` trả false cho A và B rồi cả hai `create()` | Thiếu atomic check-and-create |
| **Unknown outcome** | Write đã commit nhưng ACK bị mất | Retry có thể nhân đôi hiệu ứng |
| **Split-brain worker** | Lease hết hạn, worker cũ vẫn ghi song song worker mới | Fencing/ownership bị vi phạm |
| **Partial batch** | 97/100 writes thành công, checkpoint nhảy qua item lỗi | Mất dữ liệu khi resume |
| **Read-modify-write trên hai kho** | MongoDB update xong, Redis update thất bại | Projection/cross-store không hội tụ |

**Không phải mọi lỗi ở bảng trên đều do database isolation.** Một unique constraint có thể chặn hai documents trùng, nhưng không ngăn hai requests gửi email; atomic `INCR` có thể không làm mất số đếm giữa hai threads, nhưng vẫn cộng **hai lần cùng một event**.

### 2.1. Đơn vị kiểm thử là hiệu ứng nghiệp vụ

Đối với từng tính năng, viết câu hỏi theo dạng:
- Hai lệnh `increment` **khác operation IDs** có được cộng đủ hai lần không?
- Hai lệnh **cùng operation ID** có được áp chỉ một lần không?
- Hai lệnh cùng tạo `(tenantId, shipmentId)` có tạo đúng một thực thể không?
- Một update version 18 đến sau version 19 có ghi lùi không?
- Nếu Java nhận timeout, có thể xác minh kết quả từ database/receipt không?
- Khi một worker mất lease, nó còn được advance checkpoint hoặc ghi đè dữ liệu không?

Không trộn **“mỗi lời gọi nhận đúng một response”** với **“mỗi nghiệp vụ có đúng một effect”**.

## 3. Định nghĩa bất biến trước khi chạy nhiều threads

Một test đồng thời chỉ có giá trị nếu có expected state độc lập với order scheduling.

### 3.1. Bất biến về số đếm

Nếu có `N` tác vụ tăng hợp lệ, **mỗi tác vụ có operation ID khác nhau**, bắt đầu từ `C0`:

\[
C_{\mathrm{final}} = C_0 + N
\]

Nếu có retry của chính những IDs ấy, sau bao nhiêu attempts cũng phải:

\[
C_{\mathrm{final}} = C_0 + |\mathrm{distinctAcceptedOperationIds}|
\]

Đẳng thức thứ nhất phát hiện lost updates; đẳng thức thứ hai phát hiện duplicate effects.

### 3.2. Bất biến về uniqueness

```text
For all tenantId, shipmentId:
count(businessEntity with tenantId, shipmentId) <= 1

For all jobId, eventId, effectType:
count(applied business effect) <= 1
```

Nếu hai clients submit **cùng idempotency key nhưng payload khác nhau**, API cần trả conflict hoặc một policy đã định nghĩa; không âm thầm coi payload khác là trùng hợp lệ.

### 3.3. Bất biến về phiên bản

```text
Current sourceVersion = 19
Incoming event version = 18
Result must not regress to 18.

Two requests read version=18, both submit version=19:
at most one compare-and-set succeeds;
the loser must reload/reconcile/retry from fresh state.
```

Đừng chỉ test trường `version` tăng, còn payload có thể bị ghi lùi nếu `version` và `value` không được thay **trong cùng atomic boundary**.

### 3.4. Bất biến liên thực thể

Ví dụ khi chuyển 10 điểm tín dụng từ A sang B:

\[
\mathrm{balance}(A) + \mathrm{balance}(B) = \mathrm{constant}
\]

Nếu A và B ở hai kho không có transaction chung, phải thiết kế saga/outbox/ledger/receipts và tiêu chí hội tụ, không giả định một test chạy song song có thể tự tạo ACID xuyên các kho.

### 3.5. Liveness khác safety

- **Safety:** không mất cập nhật, không tạo hiệu ứng trùng, không ghi lùi version.
- **Liveness:** requests hoàn tất, retry không vô hạn, không deadlock, queue không bùng lên, hệ thống còn tiến triển sau failover.

Một khóa `synchronized` bao toàn service có thể làm một test không mất dữ liệu nhưng vẫn deadlock/starve hoặc giảm throughput nghiêm trọng. Kiểm tra **cả hai**, không đánh đổi correctness lấy test timeout vô hạn.

## 4. Lịch sử thao tác và điểm tuyến tính hóa (linearization point)

Để đánh giá một operation như atomic, cần xác định **nó có thể được xem là xảy ra ở một điểm giữa lời gọi và phản hồi** hay không, theo hợp đồng đang kiểm tra.

```text
A: invoke increment -------- response success
B:     invoke increment ----- response success

Có overlap: hệ thống được phép chọn thứ tự A rồi B hoặc B rồi A,
nhưng cả hai increments distinct đã thành công thì kết quả phải +2.
```

**Linearizability** mạnh hơn chỉ “các replica cuối cùng hội tụ”. Một Redis primary command hoặc MongoDB single-document atomic update có tính nguyên tử trong phạm vi được tài liệu sản phẩm quy định; kết quả đọc từ secondary với read preference/consistency khác có thể không thỏa cùng kỳ vọng về thời điểm quan sát.

Muốn kiểm tra linearizability một API nghiệp vụ:
1. Ghi **invocation/response times** cho từng operation.
2. Ghi key, operationId, expected version và kết quả trả về.
3. Ghi những thao tác đã có **unknown outcome** riêng, không tự xem failed.
4. Xác định sequential specification của business object.
5. Tìm xem có thứ tự tuần tự phù hợp real-time precedence và state hay không.

Không coi mọi thao tác `onError` là thất bại chắc chắn; nếu write timeout sau khi gửi, phải giữ nhãn **UNKNOWN** hoặc đọc lại receipt.

### 4.1. Bảng lịch sử minh họa

| Operation | Request | Kết quả | State hậu kiểm |
| --- | --- | --- | --- |
| op-A | increment counter | ACK success | Counter tăng 1 |
| op-B | increment counter | ACK success | Counter tăng 1 thêm |
| op-B retry cùng ID | increment counter | Duplicate/no-op ACK | Counter không tăng thêm |
| op-C | increment counter | Timeout sau send | Phải tra receipt/reconcile, chưa kết luận |
| op-D | set version 19 | ACK success | Version 19 và payload 19 |
| op-E | set version 18 | Stale/reject | Vẫn version 19 |

Một lịch sử có `op-A` và `op-B` ACK nhưng counter chỉ tăng 1 là lỗi rõ ràng, bất kể wall-clock order.

## 5. Tại sao “chạy 100 threads” chưa chứng minh đã có race?

Scheduler, JIT, network delay và connection pool có thể vô tình tuần tự hóa các thao tác. Một test:

```java
IntStream.range(0, 100)
    .parallel()
    .forEach(i -> repository.increment("S-101"));
```

có thể **luôn pass** trên máy phát triển, dù thực tế còn race khi hai requests đọc cùng version. Ngược lại, `Thread.sleep(50)` cũng không đảm bảo hai threads đã cùng đọc xong.

Có hai lớp test bổ trợ:

- **Deterministic interleaving:** dùng latch/barrier/failpoint tại vị trí đã chọn, ép hai thao tác quan sát cùng một state trước khi ghi. Tái hiện lỗi cụ thể một cách lặp lại.
- **Stress/soak/property-based:** chạy nhiều keys, workers, random schedules, failures và versions; phát hiện những liên hệ không dự đoán trước. Tính chất xác suất, không thể chứng minh không còn race chỉ vì 10.000 lượt pass.

### 5.1. Phải phân biệt Java memory race với database race

`AtomicInteger.incrementAndGet()` cho kết quả đúng trong một JVM nhưng **không đồng bộ nhiều pods** cùng ghi MongoDB. Một mutex Java không bảo vệ các tiến trình, tenants hoặc asynchronous consumer khác. Database cần atomic operation/constraint/CAS đúng phạm vi dữ liệu.

Ngược lại, nếu test giả lập repository bằng một `HashMap` không thread-safe, nó có thể phát hiện lỗi của fake test double **chứ không phải của MongoDB**. Chia rõ unit model và integration test với server thật.

### 5.2. Các điểm điều khiển để tái hiện race

```mermaid
sequenceDiagram
    participant T1 as Thread A
    participant T2 as Thread B
    participant DB as Repository
    T1->>DB: read current=7
    T2->>DB: read current=7
    Note over T1,T2: Barrier: both reads must complete
    T1->>DB: write 8
    T2->>DB: write 8
    Note over DB: Final 8 while two unique updates were accepted
```

Dùng barrier **sau read, trước write** sẽ tái hiện lost update rõ hơn 1.000 attempts không kiểm soát.

## 6. Java 17 và JUnit 5: test lost update có điều khiển

Ví dụ kế tiếp là **unit model cố ý lỗi** để minh họa một read-modify-write race; nó không sử dụng MongoDB hay Redis. Không mang triển khai lỗi này vào production.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.concurrent.BrokenBarrierException;
import java.util.concurrent.CyclicBarrier;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

import org.junit.jupiter.api.Test;

final class DeterministicLostUpdateTest {

    static final class BrokenCounter {
        private volatile int value = 7;
        private final CyclicBarrier bothRead =
            new CyclicBarrier(2);

        void incrementWrongly()
                throws InterruptedException,
                       BrokenBarrierException,
                       TimeoutException {
            int snapshot = value;       // both read 7
            bothRead.await(3, TimeUnit.SECONDS);
            value = snapshot + 1;       // both write 8
        }

        int get() {
            return value;
        }
    }

    @Test
    void demonstratesTheLostUpdateInterleaving()
            throws Exception {
        BrokenCounter counter = new BrokenCounter();
        ExecutorService pool =
            Executors.newFixedThreadPool(2);

        try {
            Future<?> a = pool.submit(() -> {
                counter.incrementWrongly();
                return null;
            });
            Future<?> b = pool.submit(() -> {
                counter.incrementWrongly();
                return null;
            });

            a.get(5, TimeUnit.SECONDS);
            b.get(5, TimeUnit.SECONDS);

            // This intentionally asserts the broken behavior
            // as evidence of the forced interleaving.
            assertEquals(8, counter.get());
            assertNotEquals(9, counter.get());
        } finally {
            pool.shutdownNow();
            assertTrue(
                pool.awaitTermination(5, TimeUnit.SECONDS)
            );
        }
    }
}
```

Những `Future.get(timeout)` giới hạn test không treo vô hạn; `CyclicBarrier.await(timeout)` khiến deadlock hoặc scheduling issue hiện thành test failure. Không dùng `assertEquals(8)` như business expectation trong production: phần này là **negative demonstration** chứng minh lỗi. Test fix sẽ mong **9**.

### 6.1. Đổi sang atomic increment trong cùng JVM

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

final class LocalAtomicIncrementTest {
    @Test
    void countsTwoDistinctConcurrentOperations()
            throws Exception {
        AtomicInteger counter = new AtomicInteger(7);
        CyclicBarrier start = new CyclicBarrier(2);
        ExecutorService pool =
            Executors.newFixedThreadPool(2);

        try {
            Callable<Integer> task = () -> {
                start.await(3, TimeUnit.SECONDS);
                return counter.incrementAndGet();
            };
            Future<Integer> a = pool.submit(task);
            Future<Integer> b = pool.submit(task);

            a.get(5, TimeUnit.SECONDS);
            b.get(5, TimeUnit.SECONDS);

            assertEquals(9, counter.get());
        } finally {
            pool.shutdownNow();
            assertTrue(
                pool.awaitTermination(5, TimeUnit.SECONDS)
            );
        }
    }
}
```

`AtomicInteger` cung cấp nguyên tử **trong JVM**, không thay MongoDB `$inc`, Redis `INCR`, Cassandra LWT hay Neo4j locks trên nhiều instances. Test production phải dùng driver thật và đọc hậu kiểm từ store có consistency phù hợp.

## 7. Test uniqueness và duplicate effect là hai bài toán riêng

Giả sử hai requests cùng tạo một đơn:

```text
Request A: exists(tenant=SHOP-A, id=S-101)? false
Request B: exists(tenant=SHOP-A, id=S-101)? false
Request A: insert S-101
Request B: insert S-101
```

Nếu không có **unique constraint** trên business key, cả hai có thể tạo hai records. Dù code Java kiểm tra `exists` trước `insert`, `exists` và `insert` là hai thao tác tách biệt, không atomic.

Giải pháp thường là:
- **Unique constraint/index** ở database, đúng scope `(tenantId, shipmentId)`.
- **Insert-if-absent/conditional create** của database.
- Xử lý duplicate-key/conflict như một kết quả đã định nghĩa, không âm thầm coi payload khác là cùng thực thể.
- Với event processing, dùng thêm **stable operationId** và receipt để bảo vệ **hiệu ứng nghiệp vụ**, không chỉ existence của entity.

### 7.1. Đúng một entity không chứng minh đúng một lần cộng tiền

```text
Both requests call INSERT IF NOT EXISTS(order S-101)
Only one order document remains.

But both requests already called:
  metricsCounter.INCR()
  ledger.addAmount()
  emailService.send()
=> Duplicate effects still possible.
```

Để có hiệu ứng một lần, cần đặt **receipt/guard và side effect trong cùng atomic boundary khi khả thi**, hoặc thiết kế idempotency ở từng hệ nhận hiệu ứng. Một unique index ở MongoDB không tạo atomic transaction với Redis hay email provider.

### 7.2. Test nên cố tình submit cùng ID nhưng payload khác

Nếu hai requests dùng cùng `idempotencyKey` nhưng số tiền khác nhau, hệ thống phải trả conflict thay vì vô điều kiện “đã xử lý”. Bằng chứng tốt gồm:
1. Một receipt có payload digest hoặc business intent fingerprint.
2. Chỉ một hiệu ứng được áp trong trường hợp cùng key/same payload.
3. Lần same key/different payload bị reject/cảnh báo.
4. Receipt vẫn tồn tại đủ lâu để bao phủ mọi khoảng retry/replay có thể xảy ra.

**Không dùng request timestamp làm idempotency ID** nếu retry tạo timestamp mới; retry cần giữ **chính ID cũ**.


## 8. MongoDB: atomic update một document và bài kiểm thử lost update

MongoDB bảo đảm thao tác ghi **nguyên tử ở mức một document** theo điều kiện của lệnh. Với trường số đếm, khác biệt then chốt giữa hai phương án:

```javascript
// Nguy cơ lost update nếu hai clients cùng đọc count=7:
const doc = db.scan_counts.findOne({ _id: "SHOP-A:S-101" });
db.scan_counts.updateOne(
  { _id: doc._id },
  { $set: { count: doc.count + 1 } }
);

// Atomic increment được MongoDB thực hiện ở document:
db.scan_counts.updateOne(
  { _id: "SHOP-A:S-101" },
  { $inc: { count: 1 } }
);
```

Nếu hai lệnh `$inc` thành công đối với cùng document, cả hai increments được phản ánh. Nhưng nếu cùng event E450 bị gửi **hai lần**, hai `$inc` cũng sẽ tăng **hai lần**: đây là atomicity nhưng **không có idempotency**.

### 8.1. Java MongoDB sync driver: CAS dựa trên sourceVersion

Với trạng thái versioned, lệnh có điều kiện trên version hiện hành. Chỉ một writer thắng khi hai writers đều đọc `version=7`:

```java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.UpdateResult;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;

import org.bson.Document;

final class VersionedMongoShipmentRepository {
    private final MongoCollection<Document> shipments;

    VersionedMongoShipmentRepository(
        MongoCollection<Document> shipments
    ) {
        this.shipments = shipments;
    }

    boolean updateIfVersion(
        String tenantId,
        String shipmentId,
        long expectedVersion,
        String newStatus
    ) {
        UpdateResult result = shipments.updateOne(
            Filters.and(
                Filters.eq("tenantId", tenantId),
                Filters.eq("shipmentId", shipmentId),
                Filters.eq("version", expectedVersion)
            ),
            Updates.combine(
                Updates.set("status", newStatus),
                Updates.inc("version", 1L)
            )
        );

        return result.getMatchedCount() == 1L;
    }
}
```

Giả định collection có unique index `(tenantId, shipmentId)` và document đã tồn tại. `matchedCount=0` không có nghĩa database bị lỗi: có thể object không tồn tại hoặc writer khác đã tăng version. Caller phải phân biệt **not found**, **conflict** và **I/O error**, reload state rồi quyết định retry business operation.

Đừng thực hiện:
1. `findOne` đọc version 7.
2. `updateOne` chỉ lọc theo `shipmentId`, đặt status và version 8.
3. Thấy `modifiedCount=1` của cả hai writers rồi báo thành công.

Nếu filter không có expected version, cả hai updates có thể ghi đè dù `updateOne` nguyên tử riêng lẻ.

### 8.2. Tạo hai writers tranh chấp version

```text
Initial MongoDB document:
  (_id=S-101, version=7, status=CREATED)

Thread A: reads version=7, proposes IN_TRANSIT
Thread B: reads version=7, proposes CANCELLED
Barrier: both reads complete

Thread A and Thread B submit:
  updateOne(filter version=7, set status, inc version)

Expected:
  exactly one matchedCount=1
  exactly one matchedCount=0
  final version=8
  final status is winner's value
  no silent overwrite
```

Đây là test **optimistic concurrency conflict**, không chứng minh một thứ tự nghiệp vụ nào thắng. Nếu business cần `CANCELLED` ưu tiên `IN_TRANSIT`, phải định nghĩa state transition rules và kiểm tra lệnh theo state/version, không suy từ thread scheduling.

### 8.3. Chặn duplicate insert bằng unique index

```javascript
db.shipments.createIndex(
  { tenantId: 1, shipmentId: 1 },
  { unique: true }
);
```

Cho 50 clients cùng insert `(SHOP-A,S-101)` từ collection trống. Khi index tồn tại và requests dùng cùng business key, nhiều clients có thể nhận duplicate-key/conflict, nhưng chỉ một document hợp lệ được tạo.

**Không** test bằng cách dùng `exists()` rồi chèn, và không dùng collection thiếu index để đánh giá uniqueness. Hãy chạy test với đúng schema/index của production; xác minh index đã build thành công **trước** khi phát concurrent requests.

Nếu dùng `upsert=true`, filter phải được index unique phù hợp. Nếu không, các concurrent upserts có thể tạo nhiều documents matching cùng business predicate; MongoDB khuyến nghị unique index trên các field dùng nhận diện để tránh multiple upserts.

### 8.4. MongoDB test code sử dụng live collection phải cô lập tài nguyên

Một integration test cần:
- Tên database/collection/tenant test riêng, fixture có key cố định.
- Xóa/khởi tạo fixture **trước** khi start tasks, không để `@BeforeEach` của hai test classes tranh chấp.
- Driver `MongoClient` shared, thread-safe theo contract; không tạo một client mới cho từng worker.
- Bảo đảm các writes đã ACK theo write concern đã chọn.
- Sau tasks, đọc từ nguồn có consistency/read preference phù hợp và assert final state.
- Khi command timeout, không tự coi operation failed; đọc lại version/receipt và ghi outcome UNKNOWN nếu không phân giải được.
- Dọn dữ liệu test sau khi tất cả tasks đã dừng; không xóa giữa lúc concurrent reads/writes vẫn chạy.

### 8.5. Multi-document transactions có scope riêng

Nếu một operation phải sửa hai documents, single-document atomicity không đủ. MongoDB hỗ trợ multi-document transactions theo deployment/config phù hợp; nhưng:
- Transaction callback có thể được retry khi transient errors.
- Commit có thể có **unknown outcome** khi mất ACK.
- Transaction dài gây chi phí, lock/conflict và timeout.
- Không gọi external email/Redis/Neo4j bên trong callback có thể retry mà thiếu idempotency.
- Transaction MongoDB không làm atomic một write tại Cassandra hoặc Neo4j.

Bài test nên đặt failpoint trước/sau commit và assert cả hai documents đạt invariant, thay vì chỉ kiểm tra `transaction()` method đã được gọi.

## 9. MongoDB: ghi trùng một event và idempotency receipt

Một lệnh `$inc` trên `scanCount` bảo vệ lost update, nhưng không bảo vệ duplicate event:

```text
Event E450 delivered twice:
  MongoDB $inc scanCount by 1
  MongoDB $inc scanCount by 1

Final count is increased by 2
=> atomic increments, but duplicate business effect
```

Một pattern có thể dùng **event ID duy nhất + effect + receipt trong cùng atomic boundary**:
- Nếu counter nằm trong **cùng document** với một tập IDs có giới hạn, có thể dùng atomic conditional update phù hợp, nhưng **không** lưu một mảng operation IDs tăng vô hạn trong document.
- Nếu dùng ledger collection và counter collection trong MongoDB, có thể cần transaction bao cả receipt và aggregate update, hoặc thiết kế lại đếm từ immutable ledger thay vì cộng mutable counter.
- Nếu effect ở Redis/Neo4j, MongoDB receipt không tạo atomicity cho target ấy. Cần target-side idempotency, outbox/reconciliation.

### 9.1. Test tình huống hai requests cùng operation ID

```text
Input:
  operationId=E450
  payloadDigest=H1
  2 concurrent consumers (A,B)

Expected:
  at most one durable receipt for E450
  effect count for E450 = 1
  both clients receive consistent success/duplicate/conflict policy

Additional:
  operationId=E450 but payloadDigest=H2 != H1
  must be rejected or classified as conflict
```

Nếu chỉ kiểm tra tổng `scanCount=1` mà không có receipt, hệ thống có thể may mắn đúng sau một lần test nhưng không có khả năng chứng minh ở lần replay khác. Giữ receipt theo thời gian **lâu hơn cửa sổ event có thể được phát lại**, hoặc có ledger vĩnh viễn nếu nghiệp vụ yêu cầu.

### 9.2. Ordered/unordered bulk writes khi concurrent clients

MongoDB `bulkWrite` có thể ordered/unordered; unordered phù hợp các operations độc lập nhưng **không giữ thứ tự update business state**. Trong bài test:
1. Cho event v18 và v19 tới gần nhau.
2. Chạy unordered bulk writes với cùng ID.
3. Assert cuối không có trạng thái v18 sau khi v19 đã được áp.
4. Nếu không có version guard, test có thể thất bại tùy interleaving.
5. Với `bulkWrite` partial failure, xác minh từng operation/result, không coi toàn bộ batch atomic.

Trường hợp batch timeout sau một số writes có ACK không đầy đủ cần retry với **cùng deterministic ID/version**, không tự cộng hai lần.

## 10. Redis: `GET` rồi `SET` có thể mất cập nhật, `INCR` thì atomic

Hai clients cùng tăng một counter trong Redis:

```redis
GET scan:SHOP-A:S-101        # both clients receive 7
SET scan:SHOP-A:S-101 8      # A
SET scan:SHOP-A:S-101 8      # B
```

Giá trị cuối 8, mất một cập nhật.

Nếu dùng:

```redis
INCR scan:SHOP-A:S-101       # A
INCR scan:SHOP-A:S-101       # B
```

Hai lệnh `INCR` trên cùng Redis primary được thực thi như hai atomic commands; khi cả hai thực sự được chấp nhận, counter tăng hai đơn vị.

**Nhưng** nếu A và B là hai lần delivery của **cùng message**, `INCR` vẫn tăng hai lần. Đây là điểm mà test đơn thuần `INCR under contention` chưa đủ.

### 10.1. `WATCH`/`MULTI`/`EXEC` cho optimistic locking

```redis
WATCH scan:SHOP-A:S-101
GET scan:SHOP-A:S-101
MULTI
SET scan:SHOP-A:S-101 8
EXEC
```

Nếu client khác sửa watched key trước `EXEC`, Redis abort transaction theo cơ chế optimistic locking. Java worker phải phát hiện `EXEC` trả abort và:
1. Hủy/đóng transaction state trên connection nếu còn.
2. Đọc lại giá trị.
3. Tính lại update.
4. Retry bounded với backoff/jitter.

Không coi aborted `EXEC` như đã update thành công. `WATCH` gắn với **connection context**, nên test cùng one client connection và tách connections giữa workers; không mô phỏng hai clients bằng một connection shared đang có transaction state.

### 10.2. `MULTI/EXEC` không giống rollback SQL

Redis transactions thực hiện commands tuần tự, không bị client khác chen vào giữa; nhưng **runtime error ở một command không rollback những commands khác đã thực thi trong EXEC**. Vì vậy:
- Test cả command errors và network disconnect.
- Validate input/types trước khi mutation.
- Đừng giả định Redis pipeline là `MULTI/EXEC`.
- `WATCH` CAS chỉ áp theo watched keys và Redis node/slot có liên quan.
- Redis replication/persistence/failover còn có durability semantics riêng, không suy từ `EXEC` success thành cross-node RPO bằng 0.

### 10.3. Test optimistic concurrency phải có client khác sửa watched key

Kịch bản:
1. A `WATCH key` và đọc 7.
2. B `INCR key`, tăng lên 8.
3. A `MULTI SET key=8 EXEC`.
4. A phải thấy abort, không đè biến đổi B.

Sau abort, A retry an toàn sẽ đọc 8 và đặt 9, khi hai increments **khác IDs** được chấp nhận.

Nếu client chỉ `GET` rồi `MULTI/EXEC` mà **không WATCH**, logic đọc-ghi vẫn có thể dùng stale value.

## 11. Redis Lua: atomic check-and-apply cho cùng một event

Một pattern tạo receipt và tăng counter trong **cùng Redis instance/cluster slot** có thể dùng Lua; Java gọi script với keys/arguments đã kiểm tra.

```lua
-- KEYS[1]: receipt key for the stable operation ID
-- KEYS[2]: counter key for the business entity
-- ARGV[1]: digest of the business intent
-- ARGV[2]: receipt retention in milliseconds

local existing = redis.call('GET', KEYS[1])
if existing then
  if existing == ARGV[1] then
    return {0, 'DUPLICATE'}
  else
    return {-1, 'PAYLOAD_CONFLICT'}
  end
end

-- Precheck types before mutating; Redis scripts do not
-- provide SQL-style rollback after runtime command errors.
local t = redis.call('TYPE', KEYS[2]).ok
if t `= 'string' and t `= 'none' then
  return {-2, 'WRONG_TYPE'}
end

redis.call('INCR', KEYS[2])
redis.call('SET', KEYS[1], ARGV[1], 'PX', ARGV[2])

return {1, 'APPLIED'}
```

**Điều cần làm rõ:**
- Lua script chạy atomically đối với các commands khác trong phạm vi Redis server/script execution; nhưng không có transaction rollback cho runtime errors ở giữa script.
- Các keys trong Redis Cluster cần ở **cùng hash slot**. Ví dụ `receipt:{S-101}:E450` và `counter:{S-101}` dùng cùng hash tag.
- TTL receipt phải dài hơn **tối đa retry/replay horizon**; nếu receipt hết hạn nhưng event cũ còn có thể replay, counter có thể tăng trùng.
- Trong thực tế cần xác minh `ARGV[2]` là TTL hợp lệ và `KEYS[2]` là integer string **trước** mutation, kể cả trường hợp giới hạn integer overflow.
- Nếu Redis mất dữ liệu sau failover do durability/replication policy, một receipt ACK có thể mất dù effect đã áp hoặc ngược lại theo failure model; test phải có RPO contract.
- Không dùng script này cho payment ledger nếu Redis persistence/retention không đáp ứng yêu cầu; cần authoritative ledger hoặc external idempotency service phù hợp.

### 11.1. Ma trận test Lua idempotency

| Input | Kỳ vọng |
| --- | --- |
| Một event E450 | Counter +1, receipt tồn tại |
| Hai concurrent E450 với digest H1 | Chỉ một `APPLIED`, các lần còn lại `DUPLICATE` |
| E450 H1 và E450 H2 | Một được áp, một nhận `PAYLOAD_CONFLICT` |
| E450 và E451 khác IDs | Counter +2 |
| Receipt bị TTL xóa rồi replay E450 | **Test phát hiện duplicate risk**; tăng retention/đổi thiết kế |
| Counter chứa non-integer | Script phải fail/return error trước khi làm hỏng state |
| Concurrent retries + Redis failover | Không suy đúng exactly-once chỉ từ kết quả một node |
| Redis Cluster keys cross-slot | Script bị từ chối hoặc client phải sửa key design |

### 11.2. `SET NX` riêng rồi `INCR` riêng không đủ

```text
SET receipt:E450 1 NX -> SUCCESS
CRASH
INCR counter never executes

Retry sees receipt exists -> skips increment
=> Effect permanently lost
```

Nếu không có cùng atomic boundary cho receipt và effect, vẫn có crash window. Với các kho khác nhau, cần outbox, at-least-once delivery, per-sink idempotency và reconciliation thay vì hứa exactly-once toàn hệ.


## 12. Cassandra: `IF NOT EXISTS` và `IF version` khác insert thường

Cassandra `INSERT` vào primary key đã tồn tại thường có semantics **upsert**; nó không tự trả duplicate-key error như một lệnh insert vi phạm unique index ở MongoDB.

```sql
CREATE TABLE processed_operations (
    tenant_id text,
    operation_id text,
    payload_digest text,
    PRIMARY KEY ((tenant_id, operation_id))
);
```

Receipt tạo có điều kiện:

```sql
INSERT INTO processed_operations (
    tenant_id, operation_id, payload_digest
)
VALUES (?, ?, ?)
IF NOT EXISTS;
```

`IF NOT EXISTS` sử dụng **lightweight transaction (LWT)**/Paxos để xử lý điều kiện. Nó có overhead đáng kể so với write thường. Với 20 consumers cùng tạo một primary key, nếu calls đều hoàn tất với response xác định, test kỳ vọng **một conditional insert được áp**, các lần khác `[applied]=false`.

### 12.1. Java Cassandra Driver 4.x: đọc cờ `[applied]`

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;

final class CassandraOperationReceipt {
    private final CqlSession session;
    private final PreparedStatement insertIfAbsent;

    CassandraOperationReceipt(CqlSession session) {
        this.session = session;
        this.insertIfAbsent = session.prepare("""
            INSERT INTO processed_operations (
                tenant_id, operation_id, payload_digest
            )
            VALUES (?, ?, ?)
            IF NOT EXISTS
            """);
    }

    boolean claimOnce(
        String tenantId,
        String operationId,
        String payloadDigest
    ) {
        ResultSet result = session.execute(
            insertIfAbsent.bind(
                tenantId, operationId, payloadDigest
            )
        );
        Row row = result.one();
        if (row == null) {
            throw new IllegalStateException(
                "Missing LWT result"
            );
        }
        return row.getBoolean("[applied]");
    }
}
```

**Đây chỉ là receipt claim**, chưa phải exactly-once business effect nếu effect thực hiện ở một write hoặc hệ khác. Nếu receipt commit rồi worker chết trước khi cộng một aggregate, lần sau thấy `[applied]=false` và bỏ qua thì **hiệu ứng bị mất**. Cần cùng atomic boundary khi khả thi, state `PENDING/APPLIED` với recovery, hoặc ledger/outbox có thể đối soát.

### 12.2. Update lạc quan theo version

```sql
UPDATE shipment_states
SET status = ?, version = ?
WHERE tenant_id = ?
  AND shipment_id = ?
IF version = ?;
```

Hai clients cùng đọc version=7, đều muốn ghi version=8: chỉ một conditional update đủ điều kiện được áp thành công. Bên thua nhận `[applied]=false` và phải phân loại stale/conflict.

Nhưng:
- Version và payload phải nằm trong **cùng conditional mutation**.
- Consistency level, serial consistency, topology, timeout và retry policy cần được kiểm thử theo contract.
- LWT có chi phí cao; không nên áp vô điều kiện cho mọi event.
- `IF version=?` không thay unique operation ID khi cùng event bị retry.
- Cassandra last-write-wins timestamp của writes thường không tự bảo vệ monotonic business version.

### 12.3. Cassandra counters và duplicate delivery

```sql
UPDATE counters_by_shipment
SET scan_count = scan_count + 1
WHERE tenant_id = ?
  AND shipment_id = ?;
```

Cassandra counters có semantics đặc biệt: mạng timeout và retry có thể gây **double increment** nếu lệnh đầu đã áp. Không thể chỉ `IF NOT EXISTS` vào bảng khác rồi tuyên bố counter được atomic cùng receipt. Nếu cần kết quả chính xác, ưu tiên immutable event ledger có unique operation identity và projection có reconciliation, hoặc một cơ chế nghiệp vụ khác được kiểm chứng.

### 12.4. `BATCH` không tự sửa lost update

CQL `BATCH` có mutation semantics riêng, không phải SQL transaction cho arbitrary reads/writes và rollback đa partition. Logged batch xuyên nhiều partitions có overhead batchlog/coordinator, không bảo vệ idempotency xuyên MongoDB/Redis/Neo4j.

Khi mục tiêu là “một lần tạo receipt cho một primary key”, test LWT/conditional mutation theo key ấy thay vì ghép mọi inserts vào một batch khổng lồ.

### 12.5. Phân biệt conflict với unknown outcome

Khi LWT trả `[applied]=false`, đó là conflict theo response hợp lệ. Nếu client timeout **sau khi gửi**, kết quả chưa xác định; đọc lại receipt ở consistency phù hợp, so payload digest và giữ operation ID cũ. Không đổi sang ID mới chỉ vì không có ACK.

## 13. Neo4j: `MERGE`, unique constraints và khóa cập nhật thuộc phạm vi khác nhau

Tạo một node với identity nghiệp vụ cần constraint:

```cypher
CREATE CONSTRAINT shipment_business_identity IF NOT EXISTS
FOR (s:Shipment)
REQUIRE (s.tenantId, s.shipmentId) IS UNIQUE;
```

```cypher
MERGE (s:Shipment {
    tenantId: $tenantId,
    shipmentId: $shipmentId
})
ON CREATE SET
    s.status = $initialStatus,
    s.sourceVersion = $sourceVersion
RETURN s.shipmentId AS shipmentId,
       s.sourceVersion AS version;
```

Cho hai transactions đồng thời tạo `(tenantId, shipmentId)`; assert cuối cùng có **một node duy nhất**. Nếu hai requests cùng ID nhưng payload khác, phải có conflict/digest check chứ không mặc định cùng nghiệp vụ.

### 13.1. `MERGE` node khác `MERGE` relationship

```cypher
MATCH (s:Shipment {
    tenantId: $tenantId,
    shipmentId: $shipmentId
})
MATCH (h:Hub {
    tenantId: $tenantId,
    hubId: $hubId
})
MERGE (s)-[:CURRENT_AT]->(h);
```

Neo4j có cơ chế locks khi `MERGE` relationship giữa **các endpoints đã bound**, song vẫn phải kiểm tra cardinality theo domain. Nếu shipment chỉ được có **một CURRENT_AT hub**, một `MERGE` thêm quan hệ tới hub mới **không xóa edge cũ**. Cần replace-relationship có transaction/version guard và test hai writers chọn hai hubs.

Dùng business keys đã được kiểm soát, không dùng nội bộ `elementId` làm định danh nghiệp vụ bền qua restore/migration.

### 13.2. Lost update còn phụ thuộc hình dạng Cypher

Theo tài liệu Neo4j về concurrent data access, với direct property read dependency, Cypher có thể tự lấy write lock trước khi đọc property để thực hiện increment:

```cypher
MATCH (s:Shipment {
    tenantId: $tenantId,
    shipmentId: $shipmentId
})
SET s.scanCount = s.scanCount + 1
RETURN s.scanCount;
```

Khác với hai requests Java độc lập đọc 7 rồi ghi 8:

```text
A reads scanCount=7
B reads scanCount=7
A sets scanCount=8
B sets scanCount=8
=> lost update
```

Không suy rằng chỉ thêm `WHERE s.sourceVersion=$expected` vào **bất kỳ** Cypher query nào cũng tạo CAS mạnh: cần xem locks và thời điểm predicate được đánh giá trong query plan/version thực. Nếu cần versioned update, thiết kế lock-before-check protocol hoặc transaction/CAS có bằng chứng và **integration tests với hai sessions thật**.

### 13.3. Managed transaction callbacks có thể bị chạy lại

`Session.executeRead()/executeWrite()` của Neo4j Java Driver có thể retry callback trên những transient errors được hỗ trợ. Vì vậy:
- Không gửi external payment/email hoặc Redis `INCR` không idempotent trong callback.
- Lệnh ghi trong callback phải an toàn khi callback được gọi lại theo transaction semantics.
- Giới hạn attempts, deadline và theo dõi deadlock/lock contention.
- Nếu commit timeout, không tự suy transaction chắc chắn chưa commit; đối soát receipt/version.
- Nếu callback tạo operation ID mới mỗi lần chạy, replay có thể bị xem là nghiệp vụ mới.

### 13.4. Kiểm tra relationships chứ không chỉ node counts

Một kết quả `count(:Shipment)=1` chưa đủ:
- Có thể có hai edges `CURRENT_AT` tới hai hubs.
- Một hub có thể thuộc tenant khác.
- Node sourceVersion v19 nhưng edges còn từ v18.
- Một event retry có thể tạo một path/edge lặp không được bảo vệ.
- Constraints của nodes không thay mọi domain cardinality rules của relationships.

Test phải so adjacency mong đợi, scoped identity, relation versions và tính không có orphan relationships.


## 14. Mô phỏng mất ACK sau commit: test cả unknown outcome

Kết nối có thể bị ngắt **sau khi database commit** nhưng trước khi client nhận ACK:

```mermaid
sequenceDiagram
    participant C as Java Client
    participant DB as NoSQL Store
    C->>DB: Apply operationId E450
    DB->>DB: Commit effect E450
    DB--xC: ACK lost / timeout
    Note over C: Outcome UNKNOWN
    C->>DB: Retry same operationId E450
    DB-->>C: Already applied / idempotent success
    C->>DB: Read receipt/version to verify
```

Nếu retry tạo operation ID khác, server có thể xem nó là **một nghiệp vụ mới**. Nếu sink chỉ thực hiện `INCR` mà không dùng ID làm guard thì giữ cùng ID ở request cũng chưa đủ.

### 14.1. Test double mô phỏng commit rồi mất ACK

```java
import static org.junit.jupiter.api.Assertions.*;

import java.io.IOException;
import java.util.HashSet;
import java.util.Set;
import org.junit.jupiter.api.Test;

final class LostAckAfterCommitTest {

    // In-memory unit model: synchronized represents
    // one artificial atomic boundary inside this JVM.
    // It does NOT implement a distributed transaction.
    static final class ReceiptModel {
        private final Set<String> applied = new HashSet<>();
        private int effectCount;
        private boolean dropFirstAck = true;

        synchronized void apply(String operationId)
                throws IOException {
            if (applied.add(operationId)) {
                effectCount++;
            }

            // Commit already happened in this model;
            // the response is lost on the first call.
            if (dropFirstAck) {
                dropFirstAck = false;
                throw new IOException("Simulated lost ACK");
            }
        }

        synchronized int count() {
            return effectCount;
        }

        synchronized boolean hasReceipt(String id) {
            return applied.contains(id);
        }
    }

    @Test
    void retryUsesSameIdAndDoesNotRepeatEffect()
            throws Exception {
        ReceiptModel model = new ReceiptModel();

        assertThrows(
            IOException.class,
            () -> model.apply("E450")
        );

        // Client saw an error, but the effect is present.
        assertTrue(model.hasReceipt("E450"));
        assertEquals(1, model.count());

        model.apply("E450");
        assertEquals(1, model.count());
    }
}
```

Đây là **unit model**, không chứng minh Cassandra/Redis/Neo4j có receipt atomic cùng effect. Implementation production cần cơ chế đồng nhất với target database, hoặc reconciliation/outbox để xử lý cửa sổ crash. Test tích hợp phải tạo faultpoint tại adapter/proxy **sau commit** và kiểm tra trạng thái thật.

### 14.2. Ba vị trí gây lỗi cần được phân biệt

| Vị trí tiêm lỗi | Đã có effect? | Hành động phục hồi |
| --- | --- | --- |
| Trước khi gửi command | Chắc chắn chưa nếu adapter có bằng chứng | Retry có ngân sách |
| Sau khi gửi, chưa nhận ACK | **UNKNOWN** | Same ID + receipt/readback |
| Sau sink ACK, trước checkpoint | Có effect, checkpoint cũ | Replay idempotent |
| Sau checkpoint durable ACK | Effect+checkpoint đã xác nhận | Tiếp tục sau checkpoint |
| Sau mất lease, worker cũ còn chạy | Có thể có stale write | Fencing/version guard tại sink |

Không đánh đồng `Future.cancel()`, Reactor cancel hoặc HTTP disconnect với database rollback.

## 15. Đồng bộ xuyên nhiều kho: thử cả replay, reorder và projection lag

Một thao tác cập nhật shipment gồm:
1. MongoDB ghi trạng thái authoritative.
2. Outbox/Change Stream đưa event tới consumer.
3. Redis invalidate/refill cache.
4. Neo4j cập nhật graph relation.
5. Cassandra append event history.

Nếu MongoDB thành công còn Redis lỗi, đây có thể là projection lag cần khắc phục, **không nhất thiết là lost update trong MongoDB**.

Bài kiểm thử phân biệt:
- **Local atomicity:** mutation MongoDB/Redis/Cassandra/Neo4j đúng trong store.
- **Event delivery:** consumer có replay khi crash không?
- **Idempotency:** cùng event ID không tạo hai effects.
- **Ordering:** v18 đến sau v19 không ghi lùi.
- **Convergence:** sink theo kịp source watermark trong SLO.
- **Safety across retry:** callback và mạng lỗi không nhân đôi effect.
- **Isolation:** một event tenant A không tạo record tenant B.
- **Reconciliation:** stream gap/retention loss không được che giấu.

### 15.1. Transactional outbox và điểm crash

Trong MongoDB transaction (khi deployment hỗ trợ), có thể ghi source update cùng outbox event. Consumer đọc outbox để giao tới target **at-least-once**.

```text
MongoDB transaction:
  shipment S-101 status=DELIVERED v18
  outbox event E18

Consumer A:
  takes E18
  Neo4j applies graph effect
  crashes before outbox ACK

Consumer B:
  retries E18
  Neo4j must no-op / recognize version 18

Expected:
  a single logical projection v18
  event may be delivered twice
```

Outbox không làm Redis/Neo4j/Cassandra cùng tham gia MongoDB transaction, nên **không hứa exactly-once execution toàn hệ**.

### 15.2. Concurrent CDC worker và reconciler có thể ghi lùi

```text
Repair worker has source snapshot v18.
CDC worker receives v19.
CDC writes projection v19.
Repair tries to overwrite projection with v18.

Without guard: stale overwrite.
With target-side version guard: keep v19.
```

Test cần chạy nhiều **loại workers** cùng lúc, không chỉ nhiều threads của một endpoint. Khi sink có version predicate, verify cả version lẫn properties/edges; tăng version riêng nhưng ghi sai payload vẫn là bug.

### 15.3. Java mutex không bảo vệ nhiều pods

`synchronized(lock)` chỉ bảo vệ threads chia sẻ cùng monitor trong một JVM. Nếu pods A/B chạy riêng, mỗi pod có lock riêng. Distributed lease cần owner epoch/fencing, timeout và sink-side version guard. Lease hết hạn **không tự hủy câu lệnh đã được gửi** trước đó.

## 16. Luồng đồng bộ có thể giao event trùng, muộn hoặc đảo thứ tự

Nguồn có thể là MongoDB Change Streams, Redis Streams, Cassandra event table/outbox hoặc Neo4j CDC. Token và retention khác nhau theo sản phẩm, nhưng consumer nên được test dưới các kịch bản:

| Event sequence | Nguy cơ | Bằng chứng cần |
| --- | --- | --- |
| E450, E450 đồng thời | Hai business effects | Receipt/effect count đúng một |
| E19, E18 | Stale version overwrite | Projection cuối v19 |
| E18 applied rồi crash trước ACK | Replay | Event vẫn idempotent |
| ACK trước effect rồi crash | Mất event | Protocol test phát hiện, cấm checkpoint sớm |
| Redis pending được reclaim | Hai consumers có thể xử lý | Same operation ID guard/fencing |
| MongoDB token ghi trước sink | Resume bỏ qua event | Last-applied token chỉ sau ACK |
| Cassandra counter timeout+retry | Double increment | Ledger/receipt hoặc redesign |
| Neo4j executeWrite callback retry | External effect lặp | Không có non-idempotent external action trong callback |
| CDC history hết retention | Mất khả năng replay | GAP/NEEDS_REBUILD, không mark complete |
| Payload cùng ID khác nhau | Identity conflict | Reject/audit, không coi duplicate success |

### 16.1. Không mặc định có total order trên mọi partitions

Một `sourceVersion` có thể tăng theo shipment; một Redis Stream ID thuộc một stream; Cassandra sequence nằm trong một partition. Không suy mọi events của mọi tenants có một total global order. Test ordering theo **entity/partition mà business contract quy định**.

### 16.2. Kiểm thử stream phải có thao tác reclaim/resume thật

- Redis Streams: consumer A nhận event nhưng không `XACK`, consumer B `XAUTOCLAIM` sau idle threshold; sink vẫn đúng một effect.
- MongoDB Change Streams: lưu token **sau khi sink ACK**, crash rồi `resumeAfter` token; token quá cũ phải fail/rebuild.
- Neo4j CDC: change identifier có scope database/edition/retention, không tự thay business receipt.
- Cassandra event table: pagination/sequence/TTL cần checkpoint và nguồn input đủ bền; không coi `PagingState` là operation receipt.

Các bài test này phải kiểm tra theo đúng phiên bản/topology của server, không chỉ fake `Flux.just`.

## 17. Viết test harness đa luồng có timeout, giám sát và cleanup

Test đồng thời thường tự gây lỗi khi:
- Dùng một connection/session không thread-safe cho các workers.
- Dọn fixture khi tasks vẫn chạy.
- Dùng `Thread.sleep` không có barrier nên không tái hiện race.
- Không giới hạn `Future.get`, test treo mãi trên CI.
- Nuốt exceptions trong worker; JUnit pass vì không thấy lỗi.
- Không kiểm tra state ở database sau khi futures hoàn tất.
- Chạy với một key giữa nhiều test classes song song rồi vô tình lẫn dữ liệu.
- Sử dụng client async nhưng **không await completion** trước khi assert.
- Không reset DB/clock/TTL/topology giữa các lần thử.

### 17.1. Một harness kiểu start gun

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.*;

final class ParallelCalls {

    static <T> List<T> run(
        int parallelism,
        Callable<T> operation
    ) throws Exception {
        ExecutorService pool =
            Executors.newFixedThreadPool(parallelism);

        CountDownLatch ready =
            new CountDownLatch(parallelism);
        CountDownLatch start =
            new CountDownLatch(1);

        List<Future<T>> futures = new ArrayList<>();

        try {
            for (int i = 0; i < parallelism; i++) {
                futures.add(pool.submit(() -> {
                    ready.countDown();
                    if (!start.await(5, TimeUnit.SECONDS)) {
                        throw new TimeoutException(
                            "Start gun was never released"
                        );
                    }
                    return operation.call();
                }));
            }

            if (!ready.await(5, TimeUnit.SECONDS)) {
                throw new TimeoutException(
                    "Workers did not reach start gate"
                );
            }

            start.countDown();

            List<T> results = new ArrayList<>();
            for (Future<T> future : futures) {
                results.add(future.get(10, TimeUnit.SECONDS));
            }
            return List.copyOf(results);
        } finally {
            start.countDown();
            for (Future<T> future : futures) {
                future.cancel(true);
            }
            pool.shutdownNow();
            if (!pool.awaitTermination(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "Test workers did not terminate"
                );
            }
        }
    }
}
```

`ParallelCalls.run(20, () -> repo.tryCreateSameKey(...))` giúp nhiều calls bắt đầu gần nhau, nhưng **không bảo đảm cùng đọc một version**: muốn tái hiện deterministic check-then-act, thêm failpoint/barrier **trong adapter giữa read và write**. Harness này phục vụ integration contention, không phải formal proof về mọi interleavings.

### 17.2. Không đặt parallelism lớn hơn tài nguyên rồi suy false negative

Nếu connection pool chỉ có 4 connections, 20 threads có thể thực thi DB writes gần như tuần tự. Test có thể pass dù câu lệnh có race khi pool lớn hơn. Cần đo **active connections/in-flight DB operations** và có test with two independent clients/sessions thật.

Ngược lại, nếu pool connection bị cạn và hầu hết calls fail timeout, không kết luận “unique constraint đã ngăn duplicate”: phải assert số attempts **đã vào DB**, số success, số conflicts và tỷ lệ unknown outcomes.

### 17.3. Tear down và fixture isolation

- Fixture test có suffix ngẫu nhiên hoặc tên job riêng; tránh đụng business IDs của môi trường khác.
- Mỗi test có clear ownership của database/schema/namespace test.
- Đóng executor, sessions và cursors bằng try/finally hoặc try-with-resources.
- Không `dropDatabase` khi futures chưa hoàn tất.
- Không chạy destructive fault injection trên production.
- Khi test bị timeout, stop/cancel rồi đợi cleanup trước khi cho test khác bắt đầu.
- Giữ logs/metrics và operation history đủ để điều tra test flake.


## 18. Phân tầng kiểm thử: unit, integration, stress và failure injection

Một unit test với `CountDownLatch` không chứng minh database cluster thật có atomicity đúng. Nên phân tầng:

| Loại | Mục tiêu | Giới hạn |
| --- | --- | --- |
| Unit/model test | Business invariants, phiên bản, duplicate receipts | Không kiểm chứng server consistency |
| Repository integration | CAS/LWT/unique index với driver và schema thật | Có thể bỏ sót interleavings hiếm |
| Two-client contention | Hai sessions khác nhau tranh cùng key | Chứng minh một interleaving |
| Many-client stress | Nhiều tenants, keys, retries và thời điểm start | Xác suất; pass chưa chứng minh hết race |
| Fault injection | Fail sau commit, mất ACK, failover, mất lease | Cần môi trường test được phép |
| Soak/endurance | Receipt TTL, connection leaks, long retry backlog | Cần thời gian và retention đúng |
| Property-based/model checking | Sinh chuỗi updates, so oracle | Phụ thuộc mô hình và sequential spec |
| Security concurrency | Requests đồng thời từ hai tenant/scope | Ngăn cross-tenant leakage |

### 18.1. Test có schema/index đúng như production

- MongoDB phải có unique index và read/write concern phù hợp; nếu cần transactions/Change Streams thì dùng topology hỗ trợ.
- Redis phải có đúng kết nối độc lập cho `WATCH`, và nếu là Cluster cần kiểm thử hash slots cùng các scripts.
- Cassandra cần đúng primary key, LWT/serial consistency, TTL/tombstone behavior.
- Neo4j cần constraints và transactions/locking theo phiên bản dùng thực tế.
- Java 17/JUnit5/Testcontainers có thể hỗ trợ integration test, nhưng phải có environment/resources cho cluster và failover scenarios.

Không chạy test đồng thời giữa nhiều test classes trên cùng business key trừ khi đó chính là trường hợp cần đo.

### 18.2. `UNKNOWN` không phải một lần failed write chắc chắn

Nếu có 98 ACK, 2 timeouts và final counter tăng 100, không nên báo “98 writes thành công, 2 thất bại”. Hai timeouts có thể đã commit. Báo rõ:
- Số ACK xác định.
- Số conditional conflicts.
- Số outcomes UNKNOWN.
- Số unique operation IDs đã có receipt.
- Final state đọc theo consistency contract.

Test phải xem state và receipt **sau khi tất cả attempts dừng**; không dùng HTTP status làm nguồn duy nhất.

### 18.3. Lưu bằng chứng tái hiện lỗi

Ghi seed ngẫu nhiên, ids, start/end timestamps, failpoint, driver/server versions, topology, read/serial consistency, pool size, error rates, retry history và hậu kiểm. Không log PII hoặc secret tokens. Một test flake cần reproducible schedule, không nên “chữa” bằng cách tăng thời gian `Thread.sleep`.

## 19. Model-based tests, write skew và linearizability

Một model của shipment có thể khai báo:

```text
CREATED -> IN_TRANSIT -> DELIVERED
        -> CANCELLED (theo policy)

Invariant:
  accepted update increases sourceVersion
  stale version cannot overwrite a newer value
  one business key maps to one entity
  same operationId has no duplicate logical effect
  invalid state transition is rejected
```

Tạo các operation IDs, versions và requests ngẫu nhiên theo seed cố định; cho phép overlap nhưng kiểm tra final state thuộc một **thứ tự tuần tự hợp lệ** theo contract. Nếu A đã ACK trước khi B bắt đầu, một contract linearizable không cho phép B “diễn ra trước A”; nếu A và B overlap, có thể có nhiều orders hợp lệ.

Đọc từ eventual replica không nên bị kiểm thử bằng một specification mạnh hơn consistency mà API công bố. Xác định read-your-writes/last-applied watermark nếu nghiệp vụ cần.

### 19.1. Write skew không phải lost update trên một document

```text
Initially:
  doctor A ON_DUTY
  doctor B ON_DUTY

Transaction A reads A,B then sets A OFF_DUTY
Transaction B reads A,B then sets B OFF_DUTY

Each updated a different row.
Both may commit under inadequate isolation.
Final: 0 doctors ON_DUTY -> invariant broken.
```

Một atomic update cho từng row hoặc unique index không tự bảo vệ bất biến **liên nhiều rows**. Cần transaction isolation/aggregate guard document/serialization phù hợp. Test phải assert *invariant toàn tập*, không chỉ `matchedCount=1` của từng lệnh.

### 19.2. Race có thể xảy ra sau nhiều giờ, không phải chỉ trong một mili giây

Nếu receipt `E450` có TTL một giờ nhưng message bị replay sau hai ngày, duplicate effect có thể xảy ra khi không còn guard. Thử bằng clock-controlled test/expired receipt và phát lại cùng operation ID. Retention của guard phải lớn hơn **khoảng replay tối đa**, hoặc thay mô hình bằng durable ledger.

## 20. Tiêm lỗi tại commit boundary và kiểm tra liveness

```mermaid
flowchart LR
    A[Read current] --> B[Check version / receipt]
    B --> C[Issue write]
    C --> D[Server commit]
    D --> E[Client ACK]
    E --> F[Checkpoint / source ACK]
    F --> G[Response]

    B -. Competing writer .-> B
    D -. Drop network response .-> E
    E -. Kill worker .-> F
```

Các điểm test quan trọng:
- Sau read, trước write: hai workers thấy cùng old version.
- Trước gửi command: chắc chắn chưa có effect khi adapter chứng minh.
- Sau gửi, trước ACK: outcome có thể unknown.
- Sau commit, trước response: idempotent retry cùng ID.
- Sau sink ACK, trước checkpoint: replay không double effect.
- Lease hết hạn, worker cũ vẫn gửi: fencing/version chặn stale write.
- Trong transaction callback retry: không phát external side effect hai lần.
- Sau receipt expiry: test xem có duplicate replay ngoài retention.

Bên cạnh **safety**, kiểm tra liveness: bounded retries, backoff+jitter, timeout cleanup, deadlock, pool saturation, eventual progress. Một giải pháp ngăn lost update bằng một lock vô hạn nhưng khiến mọi request treo không đạt yêu cầu vận hành.

**Không chạy phá mạng, failover, kill database hay chỉnh TTL trên production** chỉ để thử lỗi. Dùng topology test thuộc quyền kiểm soát, có giới hạn tài nguyên và khôi phục sau test.


## 21. Ma trận kiểm thử đồng thời: từ lost update tới duplicate retry

Ma trận dưới đây là **danh sách tình huống cần hiện thực theo môi trường**, không phải kết quả đã chạy trên cluster. Mỗi test nên lưu operation IDs, versions, thời điểm bắt đầu/kết thúc và trạng thái hậu kiểm.

| ID | Tình huống | Kết quả cần xác minh |
| --- | --- | --- |
| T01 | Hai threads cùng đọc counter 7 rồi `set(8)` | Negative test tái hiện lost update, final 8 |
| T02 | Hai `AtomicInteger.incrementAndGet` trong JVM | Final 9, không mất update cục bộ |
| T03 | Java mutex nhưng hai pods khác nhau | Không coi `synchronized` là khóa phân tán |
| T04 | 100 requests bắt đầu gần nhau | Ghi in-flight thực, không chỉ số threads |
| T05 | Test dùng `Thread.sleep` thay barrier | Nhận ra false confidence và flakiness |
| T06 | Worker Future bị exception nhưng test không `get` | Test phải fail, không nuốt exception |
| T07 | Worker bị kẹt barrier | Timeout có giới hạn và cleanup |
| T08 | MongoDB hai Java reads version=7, update chỉ theo ID | Test phát hiện overwrite/lost update |
| T09 | MongoDB hai `updateOne` với filter version=7 | Chỉ một update matched=1, final version=8 |
| T10 | MongoDB loser CAS retry từ version mới | Không ghi lùi, transition policy đúng |
| T11 | MongoDB hai `$inc` cùng document, khác IDs | Final counter tăng 2 khi cả hai accepted |
| T12 | MongoDB hai `$inc` từ cùng eventId | Test phát hiện duplicate effect nếu thiếu receipt |
| T13 | MongoDB two `find-then-insert` thiếu unique index | Test tái hiện duplicate business entity |
| T14 | MongoDB unique compound index `(tenantId,shipmentId)` | Một entity, một create success/others conflict |
| T15 | MongoDB upsert không có unique index trên filter | Phát hiện nguy cơ multiple upserts |
| T16 | MongoDB same ID/different payload | Không silently accept như duplicate hợp lệ |
| T17 | MongoDB bulk unordered cập nhật v19 và v18 | Version guard không cho downgrade |
| T18 | MongoDB bulk partial failures | Per-item receipt, không mark toàn chunk done |
| T19 | MongoDB transaction callback transient retry | Không nhân đôi external side effect |
| T20 | MongoDB transaction commit ACK lost | Outcome UNKNOWN, readback/receipt |
| T21 | Redis hai `GET+SET` cùng key | Negative test lost update |
| T22 | Redis hai `INCR` khác business IDs | Counter tăng đủ 2 |
| T23 | Redis hai `INCR` cùng event ID | Test nhận diện double effect |
| T24 | Redis WATCH key, competing update xảy ra trước EXEC | EXEC abort, retry bounded |
| T25 | Redis MULTI/EXEC không WATCH dùng stale value | Phát hiện lost update |
| T26 | Redis runtime command error trong EXEC | Không suy mọi lệnh rollback |
| T27 | Redis pipeline bị ngắt giữa commands | Unknown/partial outcome phân loại đúng |
| T28 | Redis Lua cùng receipt ID/digest hai clients | Một APPLIED, duplicate no-op |
| T29 | Redis Lua cùng ID khác digest | Payload conflict, không làm tăng lần hai |
| T30 | Redis Lua receipt và counter khác slot trong Cluster | Cross-slot error hoặc thiết kế lại keys |
| T31 | Redis receipt TTL ngắn hơn retry horizon | Test phát hiện duplicate sau expiry |
| T32 | Redis failover sau ACK theo persistence policy | So với RPO; không suy no-loss vô điều kiện |
| T33 | Cassandra INSERT thường cùng primary key hai clients | Không coi là unique insert guard |
| T34 | Cassandra `IF NOT EXISTS` cùng primary key cạnh tranh | Một applied, others rejected nếu outcomes xác định |
| T35 | Cassandra cùng operationId nhưng digest khác | Đọc receipt, báo conflict |
| T36 | Cassandra `IF version=7` hai writers | Một conditional mutation áp; version/payload đúng |
| T37 | Cassandra LWT timeout sau send | Unknown; không tự coi not-applied |
| T38 | Cassandra CL/serial CL khác yêu cầu | Test visibility/conflict semantics theo topology |
| T39 | Cassandra counter timeout rồi retry | Duplicate increment có thể xảy ra |
| T40 | Cassandra receipt LWT thành công rồi crash trước effect khác | Test phát hiện missing business effect |
| T41 | Cassandra logged cross-partition BATCH | Không suy ra exactly-once receipt/effect |
| T42 | Neo4j hai MERGE cùng node business key | Unique constraint giữ một node |
| T43 | Neo4j MERGE cùng key nhưng payload khác | Không silently accept conflicting business intents |
| T44 | Neo4j two Cypher direct counter increments | Kiểm tra lock behavior theo release |
| T45 | Neo4j Java read-then-write `scanCount=8` | Test tái hiện overwrite khi thiếu lock |
| T46 | Neo4j two relationships cùng endpoint | Không tạo duplicate bất hợp lệ |
| T47 | Neo4j một shipment cập nhật CURRENT_AT tới hai hubs | Domain invariant chỉ một current hub được giữ |
| T48 | Neo4j relationship cross-tenant | Tenant isolation/graph integrity |
| T49 | Neo4j managed executeWrite retry callback | Không nhân đôi payment/Redis effect |
| T50 | Neo4j deadlock ở hai nodes ngược lock order | Bounded retry hoặc fail rõ, không treo |
| T51 | Cross-store MongoDB update ACK, Redis invalidate fail | Không đánh đồng lost Mongo update với projection lag |
| T52 | Outbox event commit xong consumer crash trước sink | Event được replay |
| T53 | Sink Neo4j commit rồi crash trước source ACK | Replay không double effect |
| T54 | Event v19 đến trước v18 | Projection cuối không bị ghi lùi |
| T55 | Reconciler v18 cạnh tranh với CDC v19 | Target giữ version 19 |
| T56 | Two consumers cùng event ID, khác threads/pods | One logical effect per operation ID |
| T57 | Lease A expired, B owns epoch mới | A không được ghi checkpoint lùi |
| T58 | Worker A mất lease nhưng vẫn gửi sink write | Fencing/version guard chống stale effect |
| T59 | Checkpoint lưu lastFetched trước sink | Test phát hiện mất item khi crash |
| T60 | Sink commit sau đó timeout, client retry | Same ID và receipt ngăn double effect |
| T61 | Client nhận HTTP 500 sau write commit | Không kết luận rollback, tra operation status |
| T62 | `Future.cancel(true)` sau DB write sent | Không coi cancellation là rollback |
| T63 | Reactor timeout/cancel trong transaction chain | Kiểm tra resource cleanup và unknown outcome |
| T64 | Global pool hết connections dưới 100 concurrent requests | Bounded retry/timeout, không flood |
| T65 | Different tenants cùng shipmentId | Không rò record/receipt qua tenant |
| T66 | Test fake `HashMap` không thread-safe | Phân biệt lỗi test double với DB backend |
| T67 | Failed test không dừng background worker | Cleanup trước khi chạy test kế |
| T68 | Lỗi read source bị map thành absence | Không delete/replace sai do timeout |
| T69 | Two-document invariant (on-duty doctor) | Phát hiện write skew dù từng update atomic |
| T70 | Property-based schedule 1.000 unique IDs kèm duplicates | Model invariant và operation receipts đúng |
| T71 | Event E450 replay sau TTL receipt hết | Phát hiện retention gap |
| T72 | High contention gây conflict retry storm | Total deadline/backoff/liveness đạt yêu cầu |
| T73 | Benchmark tăng threads nhưng backend serialize do pool size 1 | Không kết luận đã test contention thật |
| T74 | SourceVersion trong metadata tăng, payload không đổi theo | Test phát hiện inconsistent version/data atomic boundary |
| T75 | One API success nhưng downstream async projection chưa applied | Đo watermark/convergence, không coi API ACK là multi-store completion |
| T76 | Restore/failover khiến checkpoint/receipt cũ mất | RPO/reconciliation được báo và thử |
| T77 | Redis Stream pending reclaimed sau consumer crash | Dù delivery lặp, logical effect chỉ một |
| T78 | MongoDB change token ghi trước apply rồi crash | Test phát hiện event bị bỏ qua |
| T79 | Neo4j graph node v19 nhưng relationship v18 | Kiểm tra toàn projection aggregate revision |
| T80 | Two clients cùng idempotency key nhưng payload khác | Một operation bị conflict, không được double effect |

### 21.1. Test nào là negative demonstration?

Các trường hợp như T01, T08 (phiên bản code lỗi), T13 (cố tình bỏ index), T21, T23, T25, T39 và T59 có thể dùng **để chứng minh lỗi đang tồn tại** trong sample hoặc regression reproduction. Trong production validation, expected behavior phải là **lỗi được ngăn** hoặc request bị reject đúng policy.

Không nên để test cố tình sai báo PASS rồi suy rằng production đã đúng. Gắn rõ `negative-demo` vs `safety-regression` trong tên và CI scope.

### 21.2. Test nào cần backend thật?

- MongoDB: T09/T14/T17/T19/T20 trên topology hỗ trợ.
- Redis: T24/T26/T28/T30/T32 trên đúng standalone/cluster/persistence.
- Cassandra: T34/T36/T37/T38/T39 trên đúng CL/LWT.
- Neo4j: T42/T44/T46/T47/T49/T50 trên đúng release/constraints.
- Cross-store: T51..T61/T75/T76 với failure injection và consumer thật.

Unit models có thể chứng minh quy tắc application code; không thể xác nhận latency, replication lag, server-side locking hay leader failover bằng mock đơn thuần.

## 22. Runbook khi một test đồng thời thất bại

Một bài test fail kiểu “expected count 100, actual 99” nên tạo báo cáo đủ để xác định:
1. **Failure category:** lost update, duplicate effect, violation version, unique conflict, unknown, liveness.
2. **Affected key/scope:** tenant, business key, operation IDs, expected version, target store.
3. **Start/end history:** thao tác nào overlap, thao tác nào đã ACK trước thao tác khác.
4. **Atomic boundary:** DB command/transaction/script/LWT nào giữ bất biến?
5. **Index/constraint:** đã tồn tại và sẵn sàng trước test chưa?
6. **Retry path:** callback/driver/client đã retry? Retry giữ cùng operation ID không?
7. **Unknown outcomes:** có timeout sau send/commit không? Đã đọc receipt chưa?
8. **Network/cluster:** leader failover, replica lag, pool contention, serial CL, transaction deadlock.
9. **Data provenance:** sourceVersion, schemaVersion, graph edge revision, ledger checksum.
10. **Test double/fixture:** test fake có thread-safe không, cleanup có đúng thứ tự không?
11. **Cross-store observation:** source authoritative đã đúng chưa, projection có lag trong SLO không?
12. **Reproduction:** seed, barrier point, driver/server versions và operation trace.
13. **Corrective control:** unique index, CAS, LWT, lock, idempotent receipt, outbox, reconciliation.
14. **Post-fix validation:** deterministic race test, high-contention tests và fail-after-commit test.
15. **Operational impact:** p95/p99, throughput, retries, pool waits, RPO/RTO sau khi thêm synchronization.

### 22.1. Nếu không thể tái hiện trong CI

Không bỏ test chỉ vì chạy 100 lần đều pass. Kiểm tra test có thật sự tạo contention:
- Hai sessions có đọc **cùng old version trước khi ghi** không?
- Barrier có đặt đúng sau read/exists check hay chỉ ở đầu thread?
- Pool có đủ connections để hai DB operations overlap không?
- Test fixtures có reset cùng một key giữa các lần chạy không?
- Driver có cache/retry/serialization làm thay đổi đường đi không?
- `Future` đã được await và mọi errors surfaced chưa?
- Có test riêng cho failpoint **sau server commit** không?

Trong một số race không thể ép server tự mở điểm dừng giữa reads/writes, dùng adapter failpoint và so với test end-to-end thật, không tuyên bố đã kiểm tra tất cả interleavings.

### 22.2. Nếu phát hiện duplicate business effect thật

Dừng retry mù quáng cho thao tác không idempotent, khoanh vùng operation IDs, đối soát ledger/receipts và có phương án compensation được phê duyệt. Không tự xóa một khoản thanh toán, log sự kiện hoặc historical event chỉ để làm count khớp mà không hiểu source authority. Sau sửa nên bổ sung unique/conditional guards và kiểm thử fail-after-commit.

### 22.3. Nếu thêm lock/CAS làm throughput giảm mạnh

Một biện pháp correctness có thể tăng contention. Đo:
- Conflict/abort rate và latency retry.
- Lock wait và deadlocks.
- Phân bố hot keys/partitions.
- Server CPU/IO và pool saturation.
- p95/p99 end-to-end.
- Tác động tới tenants khác.

Có thể giảm contention bằng per-key partitioning, immutable event ledger, sharded counters khi semantics cho phép, hoặc kiến trúc single-writer theo entity. **Không tháo version guard để lấy lại throughput** nếu điều đó tái tạo lost update.


## 23. Bài thực hành: 100 requests cùng cập nhật một shipment

Hệ thống giao hàng có bốn kho:
- **MongoDB** giữ `Shipment(status, sourceVersion, scanCount)` là nguồn có thẩm quyền.
- **Redis** cache counter/tracking status và nhận một số commands qua Redis Streams.
- **Cassandra** giữ event ledger theo shipment/sequence và receipt của một số operations.
- **Neo4j** giữ graph shipment–hub và latest location projection.
- **Java service** nhận `POST /shipments/{id}/scans` với `operationId`, `eventId`, `tenantId` và metadata.

Hai thao tác cùng scanner event ID có thể tới đồng thời do retry từ client hoặc delivery trùng. Ngoài ra, hai scanner khác nhau có thể gửi **hai sự kiện hợp lệ độc lập** vào cùng shipment.

**Contract nghiệp vụ:**
1. Mỗi `(tenantId, shipmentId, eventId)` được chấp nhận tạo tối đa **một logical scan event**.
2. Hai **distinct** events được chấp nhận làm tăng scanCount hai lần.
3. Events mới không bị events cũ ghi lùi `sourceVersion/currentHub`.
4. Mỗi shipment chỉ có một location hiện hành theo version đã áp.
5. Redis/Neo4j projections có thể eventual nhưng phải hội tụ theo SLO.
6. Mất ACK sau commit không làm retry tạo hiệu ứng thứ hai.
7. Khi một worker chết sau sink commit nhưng trước checkpoint, restart vẫn đúng dữ liệu.

### 23.1. Công việc theo từng bước

1. Lập bảng **business invariants** và xác định fields authoritative ở từng store.
2. Viết negative unit test dùng `CyclicBarrier` làm hai threads cùng đọc scanCount=7 rồi ghi 8.
3. Sửa bằng atomic counter hoặc versioned CAS đúng storage boundary.
4. Viết test 100 **unique** event IDs concurrent, assert count tăng đúng 100.
5. Viết test 100 attempts chỉ chứa **một** event ID, assert count chỉ tăng 1.
6. Viết test 50 event IDs, mỗi ID retry 2 lần, assert final logical count=50.
7. Viết test cùng operation ID nhưng payload digest khác; assert conflict.
8. Cài unique compound index MongoDB cho `(tenantId,shipmentId)`; kiểm tra đã build trước test.
9. Implement `updateOne` có filter expected version; buộc hai writers đọc version giống nhau bằng barrier.
10. Assert chỉ một version-CAS thành công, bên thua reload/retry theo state-transition policy.
11. Kiểm tra MongoDB `$inc` với hai **distinct** requests; sau đó test duplicate event để thấy `inc` chưa đủ.
12. Dùng failpoint để MongoDB commit rồi làm mất response; retry cùng operation ID và verify.
13. Với Redis, so `GET+SET` với `INCR` khi hai clients tranh cùng key.
14. Thử Redis `WATCH/MULTI/EXEC` với hai **connections**; một transaction phải abort sau competing write.
15. Viết/test Lua receipt + effect trong một hash slot Redis Cluster, có valid payload/TTL/type checking.
16. Thử receipt TTL hết trước khi message replay và ghi nhận duplicate risk.
17. Với Cassandra, viết `INSERT IF NOT EXISTS` và assert số `[applied]=true` khi 20 clients tranh một key.
18. Viết `UPDATE ... IF version=?` trong Cassandra và kiểm tra stale writer bị reject.
19. Thử Cassandra counter timeout/retry, nêu vì sao không thể tuyên bố exactly-once chỉ từ counter statement.
20. Với Neo4j, tạo uniqueness constraint và `MERGE` shipment business key từ hai sessions.
21. Viết test `CURRENT_AT` graph relation khi hai workers đồng thời cập nhật hub khác nhau; assert cardinality/domain invariants.
22. Chèn một external side effect giả vào callback có thể retry để tái hiện double effect, rồi refactor ra outbox/receipt.
23. Giả lập Consumer A xử lý E18 nhưng crash trước ACK, Consumer B replay E18; assert target chỉ có một logical effect.
24. Gửi v19 trước v18 vào projector; assert target vẫn v19.
25. Chạy repair worker có snapshot v18 cạnh tranh với CDC v19; version guard phải từ chối ghi lùi.
26. Thử worker A mất lease, worker B nhận epoch mới rồi A gửi update; sink cần fencing/version guard.
27. Chia test thành unit/integration/fault injection, nêu server versions và consistency settings.
28. Thêm `requestId/operationId` logs, error status `SUCCESS/CONFLICT/UNKNOWN`, không lưu raw PII.
29. Tạo bảng test evidence: started, ACK, conflicts, retries, unknowns, unique receipts, final state.
30. Chạy load test có bounded concurrency, đo p95/p99, connection pool và throughput khi CAS conflict tăng.
31. Thử read từ replica/cache có lag và phân biệt freshness test với lost-update test.
32. Viết runbook khi test phát hiện duplicate effect thực sự, bao gồm reconciliation và compensation policy.
33. Thêm regression test deterministic cho bug đã sửa, không phụ thuộc `Thread.sleep`.
34. So sánh kết quả test cùng một khóa nóng với nhiều khóa phân tán để đánh giá contention.
35. Thêm test tenant isolation cho cùng `shipmentId` nhưng hai `tenantId` khác nhau.
36. Khi một bài test fail giữa chừng, bảo đảm cleanup hoàn tất và không để task background làm hỏng test sau.

**Tiêu chí đạt:** final state phản ánh **đúng số operations nghiệp vụ duy nhất đã được chấp nhận**, không có duplicate entity/relationship, không có stale version overwrite, mọi unknown outcome được xác minh hoặc báo chưa thể xác định, và test có khả năng tái hiện interleaving trong môi trường đại diện.

### 23.2. Ví dụ báo cáo kiểm thử

```text
Suite: shipment-concurrency-integration
Backend: MongoDB replica set / Redis Cluster / Cassandra / Neo4j
Tenant: TEST-A
Shipment: TEST-A:S-101
Unique event IDs submitted: 100
Duplicate delivery attempts: 200
Expected logical scan effects: 100

Definite business success: 100
Duplicate/no-op responses: 200
Version conflicts resolved: 17
Unknown write outcomes: 0 after reconciliation
Final authoritative scan count delta: 100
Unique ledger receipts: 100
Neo4j latest projection version: matches target watermark
Cache version: matches authoritative source after convergence
Assertions: PASS

Note:
Numbers are illustrative, not results of an executed run.
```

Nếu có unknown write outcomes chưa phân giải, không điền số `0` cho đẹp báo cáo; ghi `UNKNOWN > 0`, thêm evidence và xử lý theo recovery policy.

## 24. Checklist trước khi phát hành code có concurrent writes

1. **Business invariant có thể assert:** expected state độc lập với thread scheduling.
2. **Phân biệt lost update với duplicate effect:** hai lỗi không cùng giải pháp.
3. **Identity đầy đủ:** tenantId, businessId, operationId/payloadDigest.
4. **Unique indexes/constraints thật:** đúng fields và scope trên database.
5. **Atomicity đúng cấp:** một document, key, partition, node hay nhiều entities.
6. **Không dùng exists-then-insert để thay unique constraint.**
7. **Dùng CAS/conditional update:** không ghi đè version nếu nó đã đổi.
8. **Atomic increment chỉ bảo vệ concurrent increments riêng:** không dedup event.
9. **Nguồn có thẩm quyền rõ:** replica/cache không được tự quyết định update mới nhất.
10. **Version và payload thay cùng boundary:** không chỉ tăng metadata.
11. **Redis WATCH trên đúng connection:** kiểm tra EXEC aborted.
12. **Redis Lua scripts:** same slot trong Cluster, validate trước mutation.
13. **Redis script error không có SQL rollback:** kiểm thử lỗi giữa script.
14. **Redis durability:** ACK không tự thay write persistence policy/RPO.
15. **Cassandra thường là upsert:** không dựa vào INSERT như uniqueness guard.
16. **Cassandra LWT:** thử `IF NOT EXISTS` và `IF version` với CL/serial CL đúng.
17. **Cassandra counters:** retry timeout có nguy cơ double increment.
18. **Neo4j MERGE:** node uniqueness constraints và relationship cardinality riêng.
19. **Neo4j lock behavior:** test direct increment và read-then-write theo release.
20. **Neo4j managed tx callback:** tránh non-idempotent external effects.
21. **Outbox/CDC:** effect và ACK order đúng, replay có receipt.
22. **Lost ACK:** network timeout sau commit phải tạo UNKNOWN outcome.
23. **Retry giữ cùng operation ID:** không phát intent mới.
24. **Idempotency receipt retention:** dài hơn replay/retry horizon.
25. **Same ID/different payload:** reject/conflict theo business policy.
26. **Không ACK message trước durable sink effect.**
27. **Checkpoint là lastCompleted:** không phải lastFetched.
28. **Lease/fencing:** worker cũ không ghi lùi sau khi mất quyền.
29. **Không dùng Java synchronized như distributed lock.**
30. **Test deterministic barrier:** không chỉ dùng sleep/random threads.
31. **Unit model khác integration evidence:** đừng nhầm fake với DB thật.
32. **Phải await futures/publishers:** exceptions được đưa tới JUnit.
33. **Time limits:** Future.get, latch/barrier, test teardown có timeout.
34. **Cleanup trước test kế tiếp:** không drop fixture khi tasks còn chạy.
35. **Hai connections/sessions thật:** test contention không bị pool tuần tự hóa giả.
36. **Đo success/conflict/unknown:** không chỉ final count.
37. **Linearizability đúng contract:** eventual read không bị đánh giá như strong read.
38. **Write skew:** có test bất biến liên nhiều rows/relations khi cần.
39. **Stress và fault injection:** chạy trên cluster test được phép.
40. **Per-tenant isolation:** keys/receipts/metrics không rò chéo tenant.
41. **Retry bounded:** backoff/jitter, deadlock handling, deadlines.
42. **Capacity sau sửa:** CAS/lock có thể tăng p99 và giảm throughput.
43. **RPO/restore:** failover làm mất receipt cần reconciliation, không che.
44. **Có runbook khi duplicate effect thật:** không tự xóa record quan trọng mù quáng.
45. **Có regression test:** failure lịch sử được ép tái hiện khi không có fix.
46. **Không hứa exactly-once cross-store:** nêu đúng ranh giới hiệu ứng.

## 25. Tài liệu tham khảo theo sản phẩm và phiên bản

- [MongoDB — Atomicity and Transactions](https://www.mongodb.com/docs/manual/core/write-operations-atomicity/): atomic single-document write, update filter và expected-value conditions.
- [MongoDB — Unique Indexes](https://www.mongodb.com/docs/manual/core/index-unique/): bảo vệ uniqueness của business keys.
- [MongoDB Java Sync Driver](https://www.mongodb.com/docs/drivers/java/sync/current/): `updateOne`, `UpdateResult`, sessions và transactions.
- [MongoDB — Retryable Writes](https://www.mongodb.com/docs/manual/core/retryable-writes/): phạm vi và giới hạn retry của driver, không thay business idempotency.
- [Redis — Transactions](https://redis.io/docs/latest/develop/using-commands/transactions/): `WATCH`/`MULTI`/`EXEC`, optimistic locking và error handling.
- [Redis — INCR](https://redis.io/docs/latest/commands/incr/): atomic increment và counter patterns.
- [Redis — Programmability](https://redis.io/docs/latest/develop/programmability/): Lua/functions và atomic server-side execution.
- [Redis — Streams](https://redis.io/docs/latest/develop/data-types/streams/): consumer groups, pending entries và ACK.
- [Apache Cassandra — CQL Data Manipulation](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/dml.html): conditional INSERT/UPDATE, LWT và BATCH semantics.
- [Apache Cassandra Java Driver](https://apache.github.io/cassandra-java-driver/4.18.0/): prepared statements, ResultSet và async execution.
- [Neo4j — MERGE](https://neo4j.com/docs/cypher-manual/current/clauses/merge/): node/relationship merges, constraints và concurrent behavior.
- [Neo4j — Concurrent Data Access](https://neo4j.com/docs/operations-manual/current/database-internals/concurrent-data-access/): read-committed, locks, lost updates và deadlocks.
- [Neo4j — Java Driver Transactions](https://neo4j.com/docs/java-manual/current/transactions/): managed transactions và retries.
- [JUnit 5 User Guide](https://docs.junit.org/current/user-guide/): `@Test`, `@RepeatedTest` và test lifecycle.
- [Java 17 — java.util.concurrent](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/package-summary.html): `CountDownLatch`, `CyclicBarrier`, `Future` và `ExecutorService`.
- [Testcontainers for Java](https://java.testcontainers.org/): containerized integration tests với isolation phù hợp.

**Lưu ý về phiên bản và môi trường:** locking, CAS, retries, consistency level, Redis script/Cluster semantics, CDC retention và transaction behavior phụ thuộc release/topology. Những ví dụ Java/Cypher/Lua/CQL trong bài nhằm minh họa cách **chứng minh tính đúng dưới concurrency**; không thay cho integration tests đã chạy với chính driver/server version của hệ thống và không phải bằng chứng tất cả interleavings đã an toàn.

**Kết luận:** kiểm thử đồng thời tốt không chỉ chạy nhiều threads rồi đếm số API thành công. Nó bắt đầu bằng **bất biến nghiệp vụ**, ép các race quan trọng bằng barrier/failpoint, kiểm tra state và receipts sau các cửa sổ crash, và phân biệt lost update với duplicate business effect. MongoDB CAS/unique constraints, Redis `WATCH`/Lua, Cassandra LWT và Neo4j locks/constraints đều hữu ích trong phạm vi riêng; khi phối hợp nhiều kho, cần idempotency, ordering, outbox và reconciliation. Hệ thống chỉ được xem là an toàn khi **không mất cập nhật, không tạo hiệu ứng trùng và không biến kết quả chưa xác định thành một kết luận sai**.
