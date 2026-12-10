# Xác định giới hạn của fake so với giao dịch và cạnh tranh trong hạ tầng thật

## 1. Fake giúp kiểm tra use case, nhưng không mô phỏng được database

Một nền tảng học tập cho phép người học giữ chỗ trong lớp. Use case phải kiểm tra đầu vào, xin giữ một chỗ, tạo Reservation và trả kết quả phù hợp.

Ở unit test, fake repository có thể trả lời “còn chỗ” hoặc “đã hết chỗ” để kiểm tra quyết định của use case. Nhưng fake chạy trong memory không chứng minh database thật rollback hai thay đổi cùng nhau, thực thi unique constraint, khóa row hay xử lý hai transaction đồng thời.

Một test pass với fake chỉ chứng minh hành vi trong mô hình fake đã lập trình. Nó không phải bằng chứng cho semantics của PostgreSQL, isolation level hoặc transaction manager.

Bài thuộc chương **Kiểm thử use case** của Clean Architecture. Sau bài, người học có thể:
- Chọn điều gì nên kiểm thử bằng fake ở application boundary.
- Nhận diện điều fake không thể chứng minh về transaction và concurrency.
- Thiết kế integration tests dùng database cùng loại với production.
- Kiểm thử rollback, unique constraint và hai request tranh chỗ cuối.
- Kết hợp unit, integration và concurrency tests mà không biến mọi test thành end-to-end.

## 2. Phân biệt điều cần chứng minh

| Câu hỏi kiểm thử | Fake phù hợp? | Hạ tầng thật cần thiết? |
| --- | --- | --- |
| Use case từ chối command thiếu dữ liệu? | Có | Không |
| Khi hết chỗ, use case không tạo Reservation? | Có | Không bắt buộc |
| Khi repository trả lỗi, use case xử lý/lan truyền đúng? | Có | Có thể cần test adapter riêng |
| Hai lần ghi nằm trong cùng transaction? | Không đủ | Có |
| Rollback hoàn tác cả inventory và Reservation? | Không đủ | Có |
| Unique index ngăn duplicate khi concurrent? | Không | Có |
| Row lock/isolation xử lý hai request tranh chỗ cuối? | Không | Có |
| Driver/ORM ánh xạ đúng SQL và constraint? | Không | Có |

Fake có thể mô phỏng transaction bằng snapshot/restore, nhưng test khi đó chỉ xác nhận **mô hình transaction do test tự viết**. Nếu snapshot logic sai khác database, test vẫn pass trong khi production lỗi.

## 3. Đặt transaction boundary rõ trong application

Ví dụ use case giữ một chỗ trong khóa học. Application sở hữu các port, không phụ thuộc JDBC hay ORM:

~~~java
// application/TransactionRunner.java
package com.acme.enrollment.application;

import java.util.function.Supplier;

public interface TransactionRunner {
    <T> T required(Supplier<T> work);
}
~~~

Adapter Spring có thể triển khai port bằng TransactionTemplate:

~~~java
// Imports: org.springframework.transaction.support.TransactionTemplate,
// java.util.function.Supplier and application TransactionRunner.
public final class SpringTransactionRunner implements TransactionRunner {
    private final TransactionTemplate template;

    public SpringTransactionRunner(TransactionTemplate template) {
        this.template = template;
    }

    @Override
    public <T> T required(Supplier<T> work) {
        return template.execute(status -> work.get());
    }
}
~~~

Ví dụ này dùng unchecked exception để kích hoạt rollback theo mặc định của Spring. Nếu contract cho phép checked exception, cấu hình rollback rule tương ứng. InventoryRepository và ReservationRepository phải dùng cùng transaction manager.

~~~java
// application/InventoryRepository.java
package com.acme.enrollment.application;

import java.util.UUID;

public interface InventoryRepository {
    // Atomic operation: tăng số chỗ giữ nếu vẫn còn capacity.
    boolean reserveOneIfAvailable(UUID offeringId);
}
~~~

~~~java
// application/ReservationRepository.java
package com.acme.enrollment.application;

public interface ReservationRepository {
    void save(Reservation reservation);
}
~~~

Use case:

~~~java
package com.acme.enrollment.application;

import java.util.UUID;

public final class ReserveCourseSeat {
    private final TransactionRunner transactions;
    private final InventoryRepository inventory;
    private final ReservationRepository reservations;
    private final ReservationIdGenerator ids;

    public ReserveCourseSeat(
        TransactionRunner transactions,
        InventoryRepository inventory,
        ReservationRepository reservations,
        ReservationIdGenerator ids
    ) {
        this.transactions = transactions;
        this.inventory = inventory;
        this.reservations = reservations;
        this.ids = ids;
    }

    public ReserveResult execute(UUID offeringId, UUID studentId) {
        if (offeringId == null || studentId == null) {
            throw new IllegalArgumentException("INVALID_COMMAND");
        }

        return transactions.required(() -> {
            if (!inventory.reserveOneIfAvailable(offeringId)) {
                return new ReserveResult.SoldOut();
            }

            Reservation reservation =
                Reservation.create(ids.next(), offeringId, studentId);

            reservations.save(reservation);
            return new ReserveResult.Reserved(reservation.id());
        });
    }
}
~~~

Các kiểu dữ liệu rút gọn được dùng trong ví dụ (mỗi public top-level type đặt ở file riêng):

~~~java
// domain/Reservation.java
// Imports: java.util.Objects and java.util.UUID.
public record Reservation(UUID id, UUID offeringId, UUID studentId) {
    public static Reservation create(
        UUID id, UUID offeringId, UUID studentId
    ) {
        return new Reservation(
            Objects.requireNonNull(id),
            Objects.requireNonNull(offeringId),
            Objects.requireNonNull(studentId)
        );
    }
}

// application/ReserveResult.java
public sealed interface ReserveResult {
    record Reserved(UUID reservationId) implements ReserveResult {}
    record SoldOut() implements ReserveResult {}
}

// application/ReservationIdGenerator.java
@FunctionalInterface
public interface ReservationIdGenerator {
    UUID next();
}
~~~

Điểm quan trọng:
- Application diễn đạt một use case, không biết BEGIN, COMMIT, SELECT FOR UPDATE hay framework.
- TransactionRunner xác định boundary cho thao tác nhiều repository.
- reserveOneIfAvailable có contract nguyên tử: chỉ tăng counter khi còn capacity.
- Adapter database phải thực hiện các port trong cùng transaction thực tế.

Nếu save Reservation thất bại sau khi inventory đã tăng, transaction phải rollback cả hai. Unit test có thể kiểm tra use case gọi đúng port; integration test phải chứng minh rollback thật.

## 4. Unit test bằng fake: kiểm tra quyết định và orchestration

Fake repository đơn giản:

~~~java
// Imports: java.util.*, java.util.function.Supplier,
// application ports and domain Reservation.
final class FakeInventoryRepository implements InventoryRepository {
    private boolean available = true;
    private int reserveCalls;

    void setAvailable(boolean value) {
        available = value;
    }

    int reserveCalls() {
        return reserveCalls;
    }

    @Override
    public boolean reserveOneIfAvailable(UUID offeringId) {
        reserveCalls++;
        if (!available) return false;
        available = false;
        return true;
    }
}

final class FakeReservationRepository implements ReservationRepository {
    private final List<Reservation> saved = new ArrayList<>();

    @Override
    public void save(Reservation reservation) {
        saved.add(reservation);
    }

    List<Reservation> all() {
        return List.copyOf(saved);
    }
}

final class DirectTransactionRunner implements TransactionRunner {
    @Override
    public <T> T required(Supplier<T> work) {
        return work.get();
    }
}
~~~

Unit test:

~~~java
// Imports: java.util.*, java.util.function.Supplier,
// org.junit.jupiter.api.Test and org.junit.jupiter.api.Assertions.*
@Test
void createsReservationWhenASeatIsAvailable() {
    var inventory = new FakeInventoryRepository();
    var reservations = new FakeReservationRepository();
    var useCase = newUseCase(
        new DirectTransactionRunner(), inventory, reservations
    );

    ReserveResult result = useCase.execute(offeringId, studentId);

    assertInstanceOf(ReserveResult.Reserved.class, result);
    assertEquals(1, inventory.reserveCalls());
    assertEquals(1, reservations.all().size());
}

@Test
void doesNotCreateReservationWhenOfferingIsFull() {
    var inventory = new FakeInventoryRepository();
    inventory.setAvailable(false);
    var reservations = new FakeReservationRepository();
    var useCase = newUseCase(
        new DirectTransactionRunner(), inventory, reservations
    );

    ReserveResult result = useCase.execute(offeringId, studentId);

    assertInstanceOf(ReserveResult.SoldOut.class, result);
    assertTrue(reservations.all().isEmpty());
}
~~~

Các helper như newUseCase, offeringId và studentId là fixture của test. Những test này chứng minh:
- Use case gọi inventory port.
- Hết chỗ thì không tạo Reservation.
- Khi đủ điều kiện, use case tạo và lưu Reservation.

DirectTransactionRunner không rollback. Đó là chủ ý: test này không tuyên bố chứng minh transaction. Đừng thêm assertion “rollback thành công” vào test chỉ dùng runner no-op.

## 5. Fake transaction có thể giúp gì và không giúp gì?

Một InMemoryTransactionRunner có thể snapshot state của fake repositories trước khi chạy work, rồi restore khi exception. Nó hữu ích nếu application behavior phụ thuộc vào việc transaction boundary được gọi và muốn test luồng lỗi ở mức nhanh.

Tuy nhiên nó không chứng minh:
- Database thật có rollback tất cả statements không.
- Hai repository có thực sự dùng cùng connection/transaction manager không.
- Isolation level ngăn dirty/non-repeatable/phantom reads như thế nào.
- Row lock, deadlock detection và lock timeout có đúng không.
- Unique/check/foreign-key constraints có hoạt động dưới concurrency không.
- ORM flush timing hoặc transaction propagation có giống kỳ vọng không.

Một fake càng mô phỏng nhiều semantics hạ tầng thì càng có nguy cơ trở thành database giả không đầy đủ. Hãy giữ fake nhỏ, mô hình đúng contract application cần, và chuyển các câu hỏi về storage/locking sang integration tests.

## 6. Integration test: dùng database cùng loại với production

Nếu production dùng PostgreSQL, ưu tiên PostgreSQL thật trong Testcontainers thay vì H2. SQL dialect, constraint, isolation, lock behavior và driver có thể khác giữa hai engine.

Ví dụ khai báo container cho JUnit 5 (cần dependency Testcontainers PostgreSQL/JUnit Jupiter):

~~~java
// Imports: org.testcontainers.junit.jupiter.Testcontainers,
// org.testcontainers.junit.jupiter.Container,
// org.testcontainers.containers.PostgreSQLContainer.
@Testcontainers
class ReservationAdapterIT {
    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");
}
~~~

Schema tối thiểu:

~~~sql
CREATE TABLE course_inventory (
    offering_id UUID PRIMARY KEY,
    capacity INTEGER NOT NULL CHECK (capacity >= 0),
    reserved_count INTEGER NOT NULL DEFAULT 0,
    CHECK (reserved_count >= 0),
    CHECK (reserved_count <= capacity)
);

CREATE TABLE reservations (
    reservation_id UUID PRIMARY KEY,
    offering_id UUID NOT NULL REFERENCES course_inventory(offering_id),
    student_id UUID NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (offering_id, student_id)
);
~~~

Adapter dùng một câu update có điều kiện:

~~~sql
UPDATE course_inventory
SET reserved_count = reserved_count + 1
WHERE offering_id = :offering_id
  AND reserved_count < capacity
RETURNING offering_id;
~~~

Trong ví dụ này, offering đã được xác thực tồn tại trước khi gọi reserve; không có row trả về nghĩa là đã hết chỗ. Nếu port cũng phải biểu đạt NOT_FOUND, dùng result type riêng hoặc truy vấn existence theo một contract nhất quán. PostgreSQL serialize các cập nhật cạnh tranh trên cùng row và kiểm tra lại điều kiện sau khi chờ lock. CHECK constraint là lớp bảo vệ bổ sung.

Reservation insert và update inventory phải cùng transaction. Không tách thành hai transaction độc lập.

## 7. Kiểm thử rollback khi bước ghi thứ hai thất bại

Một test quan trọng là chứng minh database hoàn tác counter nếu insert Reservation lỗi sau khi reserve seat thành công.

Có thể inject một ReservationRepository decorator chỉ trong integration test:

~~~java
final class FailingReservationRepository
    implements ReservationRepository {

    @Override
    public void save(Reservation reservation) {
        throw new TestWriteFailure();
    }
}
~~~

Chạy use case với TransactionRunner thật và InventoryRepository thật, nhưng repository Reservation được thay bằng decorator cố tình ném lỗi. Sau khi exception thoát ra, đọc bằng connection/transaction mới:

~~~java
@Test
void rollsBackInventoryWhenReservationInsertFails() {
    seedOffering(offeringId, 1, 0);

    var useCase = useCaseWith(
        realTransactionRunner,
        realInventoryRepository,
        new FailingReservationRepository()
    );

    assertThrows(
        TestWriteFailure.class,
        () -> useCase.execute(offeringId, studentId)
    );

    assertEquals(0, queryReservedCountInNewTransaction(offeringId));
    assertEquals(0, queryReservationCount(offeringId));
}
~~~

Test này chỉ có giá trị khi realTransactionRunner và realInventoryRepository dùng cùng transaction manager/connection context. Nếu mỗi adapter tự mở connection hoặc transaction riêng, rollback sẽ không bao trùm cả hai.

## 8. Kiểm thử hai request tranh chỗ cuối

Fake đơn luồng thường trả “còn chỗ” cho cả hai request vì nó không mô phỏng database lock. Integration test cần hai transaction độc lập và database thật.

Để tăng tính xác định, test có thể bọc repository thật bằng một gate chỉ dùng trong test. Gate đợi cả hai request đi vào port; vì use case gọi port bên trong TransactionRunner, lúc cả hai cùng qua gate thì hai transaction đã bắt đầu và cùng sẵn sàng chạy câu UPDATE.

~~~java
final class GatedInventoryRepository implements InventoryRepository {
    private final InventoryRepository delegate;
    private final CountDownLatch bothTransactionsReady = new CountDownLatch(2);

    GatedInventoryRepository(InventoryRepository delegate) {
        this.delegate = delegate;
    }

    @Override
    public boolean reserveOneIfAvailable(UUID offeringId) {
        bothTransactionsReady.countDown();
        try {
            if (!bothTransactionsReady.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("SECOND_TRANSACTION_NOT_READY");
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("TEST_INTERRUPTED", e);
        }
        return delegate.reserveOneIfAvailable(offeringId);
    }
}
~~~

Inject cùng một instance gate vào hai use case, còn mỗi use case dùng transaction runner tạo transaction riêng. Gate không mô phỏng lock; nó chỉ đồng bộ điểm bắt đầu. Lock và kết quả tranh chỗ vẫn do PostgreSQL thật quyết định.

~~~java
var gatedInventory = new GatedInventoryRepository(realInventoryRepository);
var reserveUseCaseA = newUseCase(
    realTransactionRunner, gatedInventory, realReservationRepository, idsA
);
var reserveUseCaseB = newUseCase(
    realTransactionRunner, gatedInventory, realReservationRepository, idsB
);
~~~

Các biến trên là fixture của integration test; TransactionRunner dùng transaction gắn với thread, còn repository adapter dùng chung DataSource/transaction manager.

Giả sử offering có capacity 1, reserved_count = 0. Hai sinh viên gửi request đồng thời:

~~~java
@Test
void onlyOneConcurrentRequestCanReserveTheLastSeat() throws Exception {
    seedOffering(offeringId, 1, 0);

    var ready = new CountDownLatch(2);
    var start = new CountDownLatch(1);

    Callable<ReserveResult> requestA = () -> {
        ready.countDown();
        if (!start.await(5, TimeUnit.SECONDS)) {
            throw new IllegalStateException("START_GATE_TIMEOUT");
        }
        return reserveUseCaseA.execute(offeringId, studentA);
    };

    Callable<ReserveResult> requestB = () -> {
        ready.countDown();
        if (!start.await(5, TimeUnit.SECONDS)) {
            throw new IllegalStateException("START_GATE_TIMEOUT");
        }
        return reserveUseCaseB.execute(offeringId, studentB);
    };

    var pool = Executors.newFixedThreadPool(2);
    try {
        Future<ReserveResult> a = pool.submit(requestA);
        Future<ReserveResult> b = pool.submit(requestB);

        assertTrue(ready.await(5, TimeUnit.SECONDS));
        start.countDown();

        List<ReserveResult> results = List.of(
            a.get(10, TimeUnit.SECONDS),
            b.get(10, TimeUnit.SECONDS)
        );

        assertEquals(
            1,
            results.stream()
                .filter(ReserveResult.Reserved.class::isInstance)
                .count()
        );
        assertEquals(
            1,
            queryReservedCountInNewTransaction(offeringId)
        );
        assertEquals(1, queryReservationCount(offeringId));
    } finally {
        pool.shutdownNow();
    }
}
~~~

Test cần:
- Mỗi request chạy trong transaction/connection riêng.
- Không bọc toàn bộ test method trong một transaction duy nhất.
- Reset fixture trước test.
- Chờ futures hoàn tất và đọc kết quả sau commit.
- Dùng timeout cho latch/future để tránh test treo vô hạn.

Đây là kiểm thử concurrency trên adapter/database, không phải unit test use case.

## 9. Kiểm thử unique constraint và idempotency

Nếu cùng một student gửi lại cùng command, unique constraint (offering_id, student_id) ngăn hai Reservation. Tuy nhiên ứng dụng cần phân biệt retry của cùng command với một request mới không hợp lệ.

Có thể thêm bảng idempotency:

~~~sql
CREATE TABLE command_results (
    idempotency_key TEXT PRIMARY KEY,
    request_hash TEXT NOT NULL,
    reservation_id UUID,
    result_code TEXT NOT NULL
);
~~~

Integration tests nên xác minh:
- Cùng key, cùng payload: trả lại kết quả đã lưu, không tăng reserved_count lần nữa.
- Cùng key, payload khác: từ chối, không thực thi operation mới.
- Hai request đồng thời cùng key: chỉ một logical operation được thực hiện.
- Hai key khác nhau cùng tranh chỗ cuối: chỉ một request thành công.

Unique constraint bảo vệ dữ liệu; application adapter ánh xạ conflict thành business result phù hợp. Không chỉ assert exception class của driver vì đó là chi tiết hạ tầng.

## 10. Chọn isolation level và kiểm tra đúng semantics

Không mặc định mọi lỗi concurrency đều được giải quyết bằng isolation level cao hơn. Hãy xác định invariant rồi chọn cơ chế:

| Cơ chế | Phù hợp |
| --- | --- |
| Conditional atomic UPDATE | Counter/capacity trên một row |
| Unique constraint/index | Không cho duplicate theo business key |
| Row lock FOR UPDATE | Đọc rồi quyết định trên row cần serialize |
| Optimistic version check | Phát hiện update dựa trên version cũ |
| SERIALIZABLE | Quy tắc nhiều row cần serializable semantics; phải xử lý serialization retry |

Với conditional update trên một row, READ COMMITTED thường đủ để chống hai request vượt capacity nếu mọi đường ghi đều dùng câu update này và constraint bảo vệ invariant. Với invariant liên quan nhiều row hoặc predicate phức tạp, cần phân tích isolation/locking kỹ hơn.

Integration test nên chạy trên engine/version production, xác minh kết quả cuối và retry behavior cho deadlock/serialization failure nếu ứng dụng có hỗ trợ.

## 11. Hợp đồng test giữa fake và adapter thật

Dùng một contract test suite cho implementations của cùng port khi có thể:

- Fake và SQL adapter đều trả false khi offering hết chỗ.
- Cả hai không cho reserved_count vượt capacity theo contract.
- Cả hai xử lý offering không tồn tại nhất quán.
- Adapter SQL được kiểm thêm rollback, uniqueness và concurrency trên DB thật.

Không ép fake mô phỏng mọi chi tiết SQL. Contract test chỉ nên kiểm tra semantics mà application yêu cầu; các đặc tính riêng của PostgreSQL cần integration tests riêng.

## 12. Anti-pattern và checklist

| Anti-pattern | Rủi ro | Cách xử lý |
| --- | --- | --- |
| Tin fake đã chứng minh transaction | Bỏ sót rollback/commit bug | Integration test DB thật |
| Fake concurrency bằng boolean đơn giản | Không mô phỏng lock/race | Hai transaction thật |
| Dùng H2 thay PostgreSQL mà không kiểm semantics | Khác dialect/isolation | Testcontainers cùng engine |
| Bọc integration test trong transaction ngoài | Che commit visibility | Mỗi request dùng transaction riêng |
| Chỉ assert exception khi constraint lỗi | Không kiểm trạng thái cuối | Đọc dữ liệu bằng transaction mới |
| Test chỉ qua repository mock | Không kiểm adapter mapping/SQL | Adapter integration tests |
| Dùng sleep để tạo race | Flaky, không xác định | Latch/barrier và timeout |
| Một test vừa kiểm mọi layer | Khó chẩn đoán | Unit use case + focused integration tests |

Checklist:
- Fake đang chứng minh contract nào của application?
- Có vô tình tuyên bố fake mô phỏng ACID/concurrency không?
- Transaction boundary có bao trùm tất cả repository writes?
- Adapter có dùng cùng transaction manager/connection?
- Có test rollback sau khi một write đã thành công?
- Có test hai request đồng thời với connection riêng?
- Có unique/check constraints bảo vệ invariant?
- Test chạy trên cùng database engine với production?
- Có đọc trạng thái sau commit bằng transaction mới?
- Có kiểm tra retry khi deadlock/serialization failure nếu cần?
- Test concurrency có đồng bộ bằng latch/barrier thay sleep?
- Có tách unit tests nhanh khỏi integration tests tập trung?

## 13. Tổng kết

Fake phù hợp để kiểm tra **quyết định và orchestration của use case**: validate command, gọi port, chọn kết quả và không gọi bước tiếp theo khi điều kiện không đạt. Fake không chứng minh transaction manager, rollback thật, unique constraint, isolation, row lock hay hành vi cạnh tranh của database.

Trong Clean Architecture, use case tests dùng fake ports để nhanh và tập trung vào application behavior. Adapter/infrastructure tests dùng database thật để xác nhận SQL, mapping và transaction semantics. Integration/concurrency tests chứng minh các invariant tồn tại dưới commit, rollback và nhiều request đồng thời.

**Dùng fake để kiểm tra điều application yêu cầu; dùng hạ tầng thật để kiểm tra điều database thực sự bảo đảm.**
