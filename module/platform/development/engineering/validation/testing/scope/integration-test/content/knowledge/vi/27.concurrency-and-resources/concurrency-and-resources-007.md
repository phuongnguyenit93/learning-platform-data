# Quan sát kết quả của từng tác vụ cùng bất biến cuối cùng

> **Chương:** Đồng thời và tài nguyên  
> **Module:** VALIDATION_TESTING_SCOPE_INTEGRATION_TEST  
> **Phạm vi:** Học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài. Thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu nhằm tạo bộ test ổn định trong CI.

## Mục tiêu học tập

Sau khi hoàn thành bài này, bạn có thể:

1. Thiết kế kiểm thử đồng thời dựa trên **hai lớp bằng chứng**: kết quả của **từng tác vụ** và **bất biến toàn cục** của hệ thống sau khi tất cả tác vụ đã kết thúc.
2. Phân biệt **thành công**, **từ chối nghiệp vụ dự kiến**, **lỗi hạ tầng ngoài dự kiến**, **timeout**, **cancel** và **unknown outcome**; không coi việc một Future kết thúc là bằng chứng tác vụ đã thành công.
3. Tổ chức JUnit test với **ExecutorService, Future/CompletableFuture, CountDownLatch, barrier, deadline**, thu thập toàn bộ kết quả và giữ nguyên cause để xử lý lỗi thật.
4. Kiểm tra transaction và concurrency control của **PostgreSQL thật** với Spring TestContext và Testcontainers: conditional UPDATE, unique constraint, idempotency, rollback và tranh chấp lock.
5. Chọn bất biến phù hợp: **không bán quá số hàng**, **không ghi trùng**, **không thất thoát số lượng**, **không có row nửa chừng**, **mọi tác vụ có outcome** và **không còn công việc đang chạy khi bắt đầu assert cuối**.
6. Đánh giá sự khác nhau giữa **bất biến cuối cùng** và **đúng ở mọi thời điểm**, nhất là với Kafka, outbox, consumer inbox, cache và workflow bất đồng bộ.
7. Ngăn flaky test do scheduler, ngủ cố định, thread starvation, test-managed transactions, shared fixtures, container lifecycle hoặc thu thập exceptions không đầy đủ.

## 1. Vì sao kiểm tra một con số cuối cùng chưa đủ?

Giả sử tồn kho ban đầu của một SKU là **3**. Có **8 tác vụ** cùng yêu cầu giữ **1 sản phẩm** với tám request ID khác nhau. Hành vi mong đợi:

- **3 tác vụ thành công**: mỗi tác vụ tạo một reservation hợp lệ.
- **5 tác vụ bị từ chối hợp lệ**: vì stock đã hết.
- **0 tác vụ gặp lỗi ngoài dự kiến** như connection pool timeout, NullPointerException hoặc exception bị mất.
- Tồn kho cuối bằng **0**, số reservation được commit bằng **3**.
- Tổng quantity đã giữ bằng **3** và không có stock âm.

Nếu test chỉ viết:

~~~java
assertEquals(0, findRemainingStock());
~~~

thì nó bỏ sót hàng loạt lỗi. Ví dụ có thể **5 tác vụ thành công và 2 tác vụ lỗi**, trong khi một đoạn code khác đã sửa lại stock bằng cách đặt giá trị 0. Hoặc 8 tác vụ đều ném exception nhưng một cleanup job vô tình giảm stock. Con số cuối đúng **không chứng minh mọi hành vi của từng tác vụ đúng**.

Ngược lại, một test chỉ assert 3 HTTP responses 201 mà không đọc database cũng yếu: hai requests có thể nhận 201 nhưng cùng dùng một reservation row, hoặc repository commit thất bại sau response nếu kiến trúc xử lý bất đồng bộ.

### 1.1. Hai mặt của cùng một lời khẳng định

| Lớp kiểm chứng | Câu hỏi | Bằng chứng điển hình |
|---|---|---|
| **Per-task outcome** | Tác vụ nào thành công, tác vụ nào bị từ chối, cái nào timeout? | Danh sách kết quả có requestId/status/exception/time |
| **Final invariant** | Trạng thái lưu trữ cuối có hợp lệ không? | PostgreSQL stock, reservation rows, unique keys, summed quantities |
| **Cross-check** | Kết quả trả về có khớp với trạng thái đã commit? | Map requestId thành công ↔ đúng một reservation |
| **Resource termination** | Có công việc nào vẫn đang chạy khi chụp trạng thái? | Futures completed, executor terminated, worker/consumer checkpoint |
| **Temporal invariant** | Có lúc nào state bất hợp lệ dù cuối cùng đã tự sửa? | Event log, constraint/locking, controlled interleavings, property-based history |

**Điểm đặc biệt:** Hai lớp đầu là **cần thiết nhưng chưa đủ** để chứng minh tính đúng đắn mọi interleaving. Chúng giúp bắt các vi phạm phổ biến; một hệ thống có thể có trạng thái cuối đúng sau một khoảng ngắn vi phạm bất biến trung gian. Muốn chứng minh chặt hơn phải thêm guard/constraint, event history hoặc thiết kế test interleaving cụ thể.

### 1.2. Một ví dụ phản trực giác

~~~text
Stock ban đầu = 3

Task A: trả SUCCESS, ghi reservation A
Task B: trả SUCCESS, ghi reservation B
Task C: trả SUCCESS, ghi reservation C
Task D: trả SUCCESS, ghi reservation D  <-- sai!
Task E: timeout không rõ kết quả        <-- chưa biết
Task F, G, H: bị từ chối

Một scheduled reconciler đặt stock = 0.

Test chỉ assert stock == 0 → PASS giả.
~~~

Test đúng phải phát hiện **4 kết quả SUCCESS vượt quá 3**, đối chiếu số row reservation và phát hiện **Task E chưa có kết luận**. Không cố ép timeout thành "bị từ chối" để làm phép đếm khớp.

## 2. Xác định tác vụ và mô hình outcome trước khi chạy song song

### 2.1. Định nghĩa một tác vụ

Trong bài này, một tác vụ là **một ý định nghiệp vụ** với:

- **tenantId** đã xác thực.
- **sku** cần giữ hàng.
- **requestId** độc lập; nếu kiểm tra idempotency thì cố ý chia sẻ requestId theo kịch bản.
- **quantity** yêu cầu.
- **attempt index** nếu hệ thống có retry.
- **startAt, finishedAt hoặc duration** cho diagnostics.

Mỗi tác vụ cần trả về **một outcome**. Nếu Callable ném exception, test harness phải biến exception thành **bằng chứng về lỗi ngoài dự kiến**, không bỏ qua.

### 2.2. Outcome theo bản chất, không chỉ boolean

~~~java
enum OutcomeKind {
    COMMITTED,            // Một business operation được commit.
    BUSINESS_REJECTED,    // Rule đã đánh giá và từ chối hợp lệ.
    IDEMPOTENT_REPLAY,    // Trả lại kết quả của operation đã commit.
    UNEXPECTED_FAILURE,   // Lỗi app/DB/transport ngoài contract.
    TIMED_OUT,            // Test không nhận kết quả trong deadline.
    CANCELLED             // Harness yêu cầu hủy; chưa chắc work đã dừng.
}
~~~

Không dùng **boolean success** để gộp **"stock không đủ"** với **"PostgreSQL connection unavailable"**; một loại là kết quả nghiệp vụ, loại còn lại là sự cố hệ thống. Cả hai có thể trả về HTTP status không phải 2xx nhưng cần chính sách kiểm thử hoàn toàn khác nhau.

### 2.3. Một record cho từng tác vụ

~~~java
import java.time.Duration;
import java.util.UUID;

record AttemptResult(
    UUID requestId,
    String tenantId,
    String sku,
    int quantity,
    OutcomeKind outcome,
    UUID reservationId,     // Có khi commit/replay thành công.
    String failureCode,     // Code ổn định để phân tích lỗi.
    Throwable cause,        // Chỉ giữ trong kết quả test nội bộ.
    Duration elapsed
) {}
~~~

Trong test, **cause** giúp giữ stack trace và root exception. **Không** tự đưa Throwable/raw SQL params/secret vào HTTP response, file log công khai hoặc báo cáo chứa PII. requestId và tenantId ở ví dụ test là dữ liệu giả; production telemetry phải tôn trọng chính sách bảo mật và cardinality.

### 2.4. Tạo ma trận mong đợi trước khi chạy

Với tám requests khác nhau, mỗi request giữ một đơn vị từ stock=3:

\[
\sum_{i=1}^{8} \mathbf{1}[outcome_i=COMMITTED]=3
\]

\[
\sum_{i=1}^{8} \mathbf{1}[outcome_i=BUSINESS\_REJECTED]=5
\]

\[
\sum_{i=1}^{8} \mathbf{1}[outcome_i\in
\{UNEXPECTED\_FAILURE,TIMED\_OUT,CANCELLED\}]=0
\]

Ở kịch bản riêng kiểm tra **retry cùng requestId**, một số tác vụ có thể có IDEMPOTENT_REPLAY, lúc đó **số HTTP success responses** có thể lớn hơn **số business operations mới**. Không áp dụng phép đếm 3 committed + 5 rejected cho kịch bản có repeated IDs.

## 3. Bất biến cần kiểm tra trước, trong và sau các tác vụ

### 3.1. Safety: điều không được phép xảy ra

Ví dụ hệ giữ hàng:

\[
available \ge 0
\]

\[
initialStock = finalAvailable +
\sum_{\text{reservations COMMITTED}} quantity
\]

\[
|\mathrm{distinct}(tenantId,requestId)| =
\mathrm{count}(\mathrm{reservationRows})
\]

Ở đây công thức conservation chỉ đúng **nếu trong khoảng test không có nhập hàng, huỷ đơn hoặc workflow ngoài kịch bản làm tăng/giảm tồn kho**. Nếu những nghiệp vụ đó xảy ra, phải thêm số lượng tăng/giảm tương ứng vào phương trình.

Với stock=3, 8 requests qty=1, bất biến:

- finalAvailable == 0.
- count(reservations) == 3.
- sum(reservations.quantity) == 3.
- finalAvailable + reservedQuantity == 3.
- Mỗi successful requestId xuất hiện **đúng một lần** trong DB.
- Mỗi request bị từ chối **không** tạo reservation row.

**Safety** khác **liveness**. available >= 0 là safety; "mọi request hợp lệ cuối cùng được xử lý hoặc trả kết quả trong deadline" là liveness. Một test kết thúc với stock không âm nhưng tất cả threads bị treo đã không chứng minh liveness.

### 3.2. Per-task contract

Với một request hoàn tất:

| Outcome | HTTP/API hoặc service contract | Điều kỳ vọng trong PostgreSQL |
|---|---|---|
| COMMITTED | Receipt có reservationId, requestId, qty | Đúng một reservation; stock decrement một lần |
| BUSINESS_REJECTED | 409 STOCK_NOT_AVAILABLE theo API ví dụ | Không có row cho requestId, không decrement |
| IDEMPOTENT_REPLAY | Receipt cũ cho cùng requestId/payload | Không thêm row, không decrement thêm |
| UNEXPECTED_FAILURE | Exception hoặc response 5xx | Cần điều tra, không suy outcome; DB readback |
| TIMED_OUT | Harness chờ quá deadline | **Unknown outcome**; chưa được kết luận không commit |
| CANCELLED | Harness gọi cancel | Có thể vẫn chạy/commit; cần await + readback |

### 3.3. Một câu SQL có điều kiện mạnh hơn một assert muộn

PostgreSQL:

~~~sql
UPDATE inventory_stock
SET available = available - :quantity
WHERE tenant_id = :tenant
  AND sku = :sku
  AND available >= :quantity;
~~~

Khi nhiều transactions cạnh tranh một row, PostgreSQL sẽ điều phối update/row locks và đánh giá điều kiện phù hợp với isolation semantics. Chỉ có một số transaction đủ điều kiện thay đổi. Nếu update count bằng **0**, đó có thể là business rejection **sau khi SQL trả lời thành công**, chứ không phải lỗi hạ tầng.

**Không** viết:

~~~java
int available = jdbc.queryForObject(
    "SELECT available FROM inventory_stock WHERE sku = ?",
    Integer.class, sku
);
if (available >= qty) {
    jdbc.update(
        "UPDATE inventory_stock SET available = ? WHERE sku = ?",
        available - qty, sku
    );
}
~~~

Hai requests có thể đọc cùng available=1 rồi cùng ghi 0 và cùng tin mình thành công. Trạng thái cuối bằng 0 nhưng **hai reservations được tạo từ một sản phẩm** — chính là trường hợp mà kiểm tra per-task + DB rows bắt được.

### 3.4. Bất biến theo scope của từng test

Mọi query cần lọc bằng **tenant/test ID**, tránh đọc cả database do các tests khác đang chạy song song:

~~~sql
SELECT available
FROM inventory_stock
WHERE tenant_id = :testTenant
  AND sku = :testSku;
~~~

Nếu test có nhiều SKU, conservation được tính theo **từng (tenant, sku)**, không lấy tổng cả schema khiến lỗi trên SKU A được bù bởi SKU B.

## 4. Thiết kế concurrency test có thể quan sát được

### 4.1. Vòng đời đúng của một đợt kiểm thử

~~~mermaid
flowchart TD
    S[Seed fixture và COMMIT] --> E[Khởi tạo executor N threads]
    E --> R[Submit N tác vụ, giữ Future + requestId]
    R --> B[Barrier: chờ tasks ready]
    B --> G[Release cùng một thời điểm logic]
    G --> C[Collect tất cả outcomes trong deadline]
    C --> T{Executor đã dừng?}
    T -->|Chưa| U[Hủy/đánh dấu inconclusive, không khẳng định final state]
    T -->|Rồi| V[Đọc lại PostgreSQL/Kafka/storage]
    V --> I[Assert per-task + final invariants + cross-check]
    I --> D[Cleanup fixture chỉ của test]
~~~

Đối với background worker/Kafka consumer, thêm một bước **đợi progress signal hoặc terminal state** trước khi khẳng định trạng thái cuối. Một lần Thread.sleep(500) không tương đương barrier có nghĩa.

### 4.2. Điều kiện để barrier không tự gây deadlock

Nếu dùng CountDownLatch ready = new CountDownLatch(N) và mỗi task **đếm ready rồi chờ start**, executor cần **đủ N threads** để tất cả tasks tiến tới barrier. Nếu pool size nhỏ hơn N:

~~~text
Pool có 4 threads, có 8 tasks
Tasks 1–4 giữ cả 4 threads và chờ start
Tasks 5–8 đang nằm ở queue, chưa countDown
Test chờ ready == 0 → deadlock do chính harness
~~~

Hai cách giải quyết:

- Dùng Executors.newFixedThreadPool(N) cho bài tập N nhỏ có thể kiểm soát.
- Hoặc tạo waves với barrier cho số tasks **đúng bằng số worker threads**.

Không tăng N lên hàng nghìn threads chỉ để “test mạnh hơn” khi CI container chỉ có vài vCPU. Với saturation test, mục tiêu khác: **cố ý chặn pool** và đo khi hết capacity, không dùng barrier dành cho khởi chạy đồng thời như trên.

## 5. Mô hình PostgreSQL dùng xuyên suốt bài

### 5.1. Migration cho stock và reservation

Ta dùng **PostgreSQL**, **Spring Boot 3.x**, **Spring JDBC**, **JUnit Jupiter 5** và **Testcontainers**. Mô hình là server-side business transaction, không có network call nào bên trong transaction giữ hàng:

~~~sql
CREATE TABLE inventory_stock (
    tenant_id VARCHAR(100) NOT NULL,
    sku VARCHAR(100) NOT NULL,
    initial_quantity INTEGER NOT NULL
        CHECK (initial_quantity >= 0),
    available INTEGER NOT NULL
        CHECK (available >= 0),
    version BIGINT NOT NULL DEFAULT 0,
    PRIMARY KEY (tenant_id, sku)
);

CREATE TABLE reservations (
    reservation_id UUID PRIMARY KEY,
    tenant_id VARCHAR(100) NOT NULL,
    request_id UUID NOT NULL,
    sku VARCHAR(100) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    CONSTRAINT uq_reservation_tenant_request
        UNIQUE (tenant_id, request_id),
    CONSTRAINT fk_reservation_inventory
        FOREIGN KEY (tenant_id, sku)
        REFERENCES inventory_stock (tenant_id, sku)
);

CREATE INDEX idx_reservations_tenant_sku
    ON reservations(tenant_id, sku);
~~~

**initial_quantity** là mốc tham chiếu dành cho ví dụ; trong production hệ thống có nhận hàng, hoàn hàng, điều chỉnh thủ công, chuyển kho và hủy reservation, cần dùng **ledger** hoặc phương trình conservation đầy đủ thay vì giữ mãi một con số initial.

Database constraints bảo vệ một số điều kiện ngay cả khi code mắc lỗi:

- **available >= 0**: không thể commit stock âm.
- **quantity > 0**: không tạo reservation cho số lượng không hợp lệ.
- **UNIQUE (tenant_id, request_id)**: một idempotency key của tenant chỉ có một reservation.
- **FOREIGN KEY (tenant_id, sku)**: reservation không trỏ tới stock không tồn tại.

Nhưng database constraint **không tự chứng minh** số rows và stock tương ứng đúng. Ví dụ code có thể giảm stock hai lần nhưng chỉ insert một reservation; available vẫn không âm, mọi constraint vẫn hợp lệ, nhưng **phương trình conservation** bị vi phạm.

### 5.2. Cách xác định scope và dữ liệu đầu vào

Tất cả commands dùng một **tenant được seed riêng cho test** và **SKU ngẫu nhiên**. Mỗi requestId là UUID độc lập. Không dùng một row tên SKU-DEFAULT được share giữa nhiều test classes vì khi chạy Gradle parallel, bài test A có thể thay stock của bài test B.

Với 8 tasks, stock ban đầu 3:

~~~text
tenant = tenant-it-{random UUID}
sku = sku-it-{random UUID}
available = 3
requestIds = 8 UUID độc lập
quantity = 1 cho mỗi request
~~~

Không sinh requestId mới bên trong retry của **cùng một task** nếu muốn kiểm tra idempotency. Một **business intent** phải có danh tính ổn định qua retry; attempt ID có thể thay đổi để chẩn đoán từng lần gọi.

## 6. Spring JDBC: transaction đảm bảo tính nguyên tử

### 6.1. Result type tách new commit và replay

~~~java
import java.util.UUID;

record ReservationReceipt(
    UUID reservationId,
    UUID requestId,
    String tenantId,
    String sku,
    int quantity,
    boolean created
) {}

class StockUnavailableException extends RuntimeException {
    StockUnavailableException() {
        super("Stock is not available");
    }
}

class RequestConflictException extends RuntimeException {
    RequestConflictException() {
        super("Request ID used with a different payload");
    }
}
~~~

Một receipt có **created=true** khi transaction đó insert reservation mới, **created=false** khi trả lại kết quả của operation trước đó. Đây là một contract nội bộ để test dễ phân loại; HTTP API có thể không công khai trường này mà thay bằng 201/200, nhưng phải có cách phân biệt khi phân tích side effects.

### 6.2. Service dùng INSERT với unique constraint và guarded UPDATE

~~~java
import java.util.List;
import java.util.UUID;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class ReservationService {
    private final JdbcTemplate jdbc;

    ReservationService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public ReservationReceipt reserve(
            String tenantId,
            String sku,
            UUID requestId,
            int quantity) {

        if (tenantId == null || tenantId.isBlank()
                || sku == null || sku.isBlank()
                || requestId == null || quantity <= 0) {
            throw new IllegalArgumentException(
                "Invalid reservation command"
            );
        }

        UUID reservationId = UUID.randomUUID();
        int inserted = jdbc.update(
            """
            INSERT INTO reservations(
                reservation_id, tenant_id, request_id,
                sku, quantity
            )
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT (tenant_id, request_id) DO NOTHING
            """,
            reservationId, tenantId, requestId, sku, quantity
        );

        if (inserted == 0) {
            // Một request đồng thời đã commit cùng key.
            List<ReservationReceipt> existing = jdbc.query(
                """
                SELECT reservation_id, request_id,
                       tenant_id, sku, quantity
                FROM reservations
                WHERE tenant_id = ? AND request_id = ?
                """,
                (rs, row) -> new ReservationReceipt(
                    rs.getObject("reservation_id", UUID.class),
                    rs.getObject("request_id", UUID.class),
                    rs.getString("tenant_id"),
                    rs.getString("sku"),
                    rs.getInt("quantity"),
                    false
                ),
                tenantId, requestId
            );

            if (existing.isEmpty()) {
                throw new IllegalStateException(
                    "Unique conflict without visible receipt"
                );
            }
            ReservationReceipt prior = existing.get(0);
            if (!prior.sku().equals(sku)
                    || prior.quantity() != quantity) {
                throw new RequestConflictException();
            }
            return prior;
        }

        int updated = jdbc.update(
            """
            UPDATE inventory_stock
            SET available = available - ?,
                version = version + 1
            WHERE tenant_id = ?
              AND sku = ?
              AND available >= ?
            """,
            quantity, tenantId, sku, quantity
        );

        if (updated != 1) {
            // Spring @Transactional mặc định rollback
            // khi RuntimeException thoát khỏi proxy.
            throw new StockUnavailableException();
        }

        return new ReservationReceipt(
            reservationId, requestId,
            tenantId, sku, quantity, true
        );
    }
}
~~~

### 6.3. Vì sao thứ tự INSERT → UPDATE hợp lệ cho ví dụ?

Đặt **unique idempotency constraint** trước giúp một request đã commit không trừ stock lần hai. Hai calls cùng requestId:

~~~text
Task A INSERT requestId=K → thắng uniqueness
Task B INSERT requestId=K → chờ kết quả A
Task A UPDATE stock → COMMIT
Task B ON CONFLICT DO NOTHING → 0 rows
Task B SELECT K → trả reservation đã commit
~~~

Nếu A không đủ stock, transaction rollback cả INSERT, B có thể tiếp tục thử INSERT và đánh giá stock trong transaction của mình. Không có reservation mồ côi từ một command bị từ chối.

Trong ví dụ, PostgreSQL dùng isolation mặc định **READ COMMITTED**, mỗi SQL statement có snapshot phù hợp; sau khi chờ conflicting INSERT commit, câu SELECT kế tiếp có thể quan sát row đã commit. Với các isolation levels khác như REPEATABLE READ/SERIALIZABLE, có thể phải xử lý **serialization errors** và retry transaction theo quy tắc riêng. Không khái quát nguyên ví dụ sang mọi database/ORM.

### 6.4. Biến thể sai thường gây false green

~~~java
@Transactional
public boolean unsafeReserve(String sku, int quantity) {
    Integer before = jdbc.queryForObject(
        "SELECT available FROM inventory_stock WHERE sku = ?",
        Integer.class, sku
    );
    if (before < quantity) return false;
    jdbc.update(
        "UPDATE inventory_stock SET available = ? WHERE sku = ?",
        before - quantity, sku
    );
    return true;
}
~~~

Đoạn này có thể có **lost update** vì hai transactions cùng đọc stock cũ. Nó còn thiếu tenant scope, idempotency và reservation row. Một test chỉ xem stock cuối không âm có thể bỏ sót lỗi. Test đúng phải quan sát mỗi request được xác nhận thành công **và** số lượng reservations/stock đã commit.

### 6.5. Điều kiện để Spring @Transactional thật sự có hiệu lực

Để code minh họa dùng transaction thật:

- **ReservationService** phải là Spring-managed bean.
- Test gọi qua **Spring proxy**, không tự tạo instance với new.
- Gọi reserve từ bên ngoài bean; **self-invocation** trong cùng class có thể bỏ qua proxy transaction.
- Dùng **DataSourceTransactionManager/JdbcTransactionManager** phù hợp và JdbcTemplate cùng DataSource.
- Không coi Kafka, Redis, S3 hay HTTP downstream được rollback cùng JDBC transaction.
- Nếu cần công việc remote, không giữ JDBC transaction/row lock mở suốt network I/O dài.

### 6.6. Kết quả truy vấn 0 và exception phải được hiểu khác nhau

**updated == 0** sau một SQL thành công là dữ kiện rằng **business predicate không được đáp ứng tại thời điểm lệnh thực thi**. Ngược lại:

- **CannotGetJdbcConnectionException**: database/pool không cấp kết nối.
- **DeadlockLoserDataAccessException** hoặc lỗi transaction tương đương: có thể retry nguyên transaction theo policy.
- **QueryTimeoutException**: operation deadline hoặc lock waits cần điều tra.
- **DataIntegrityViolationException**: constraint bị vi phạm, phải xem đúng constraint nào.

Không catch mọi **DataAccessException** rồi biến thành **StockUnavailableException**; khi đó 8 tasks đều có thể “bị từ chối hợp lệ” dù database thực sự đã down.

## 7. Spring TestContext và PostgreSQL Testcontainers: thiết lập thật

### 7.1. Thành phần cần chạy

Ví dụ sử dụng:

- **spring-boot-starter-jdbc** và PostgreSQL JDBC driver.
- **spring-boot-starter-test** (JUnit Jupiter, Spring TestContext, AssertJ nếu dự án có).
- **org.testcontainers:postgresql** và **org.testcontainers:junit-jupiter**.
- **Flyway/Liquibase** nếu schema do migration quản lý.

Trong integration suite, dùng **PostgreSQLContainer**, không thay PostgreSQL bằng một H2 database rồi coi concurrency/lock/unique conflict đã được chứng minh. Mỗi engine có SQL dialect, isolation, lock behavior và error semantics khác nhau.

### 7.2. Class setup và dữ liệu fixture cô lập

~~~java
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.Callable;
import java.util.concurrent.CancellationException;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.time.Duration;
import java.util.stream.Collectors;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
@SpringBootTest
class ReservationConcurrencyIT {

    @Container
    static final PostgreSQLContainer<?> pg =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", pg::getJdbcUrl);
        registry.add(
            "spring.datasource.username", pg::getUsername
        );
        registry.add(
            "spring.datasource.password", pg::getPassword
        );
    }

    @Autowired ReservationService service;
    @Autowired JdbcTemplate jdbc;

    private String tenant;
    private String sku;
    private volatile boolean workersQuiescent = true;

    @BeforeEach
    void seedTestData() {
        tenant = "tenant-" + UUID.randomUUID();
        sku = "sku-" + UUID.randomUUID();
        workersQuiescent = true;
        jdbc.update(
            """
            INSERT INTO inventory_stock(
                tenant_id, sku, initial_quantity, available, version
            )
            VALUES (?, ?, 3, 3, 0)
            """,
            tenant, sku
        );
    }

    @AfterEach
    void removeOwnedFixtures() {
        if (!workersQuiescent) {
            // FAIL ở runBatch: vẫn có worker chưa dừng.
            // Không xóa row mà worker có thể đang sử dụng.
            // Test nên chạy trong container/namespace cô lập.
            return;
        }
        // Chỉ cleanup tenant riêng sau khi workers kết thúc.
        jdbc.update(
            "DELETE FROM reservations WHERE tenant_id = ?",
            tenant
        );
        jdbc.update(
            "DELETE FROM inventory_stock WHERE tenant_id = ?",
            tenant
        );
    }

    record StoredReservation(
        UUID reservationId, UUID requestId, int quantity
    ) {}

    List<StoredReservation> storedRows() {
        return jdbc.query(
            """
            SELECT reservation_id, request_id, quantity
            FROM reservations
            WHERE tenant_id = ? AND sku = ?
            ORDER BY request_id
            """,
            (rs, row) -> new StoredReservation(
                rs.getObject("reservation_id", UUID.class),
                rs.getObject("request_id", UUID.class),
                rs.getInt("quantity")
            ),
            tenant, sku
        );
    }

    int availableStock() {
        return jdbc.queryForObject(
            """
            SELECT available FROM inventory_stock
            WHERE tenant_id = ? AND sku = ?
            """,
            Integer.class, tenant, sku
        );
    }

    long totalReserved() {
        return jdbc.queryForObject(
            """
            SELECT COALESCE(SUM(quantity), 0)
            FROM reservations
            WHERE tenant_id = ? AND sku = ?
            """,
            Long.class, tenant, sku
        );
    }

    // Methods ở các mục tiếp theo được đặt vào class này.
}
~~~

**Giải thích về cách đọc ví dụ:** Những đoạn Java trong các mục 8–12 được chèn thành methods của **ReservationConcurrencyIT** trước dấu ngoặc đóng cuối. Khi đưa vào project thật, hợp nhất imports và code vào đúng class/package; không tạo nhiều class trùng tên. Application phải có Spring Boot main configuration và migration SQL mục 5 đã được chạy.

### 7.3. Không gắn @Transactional lên JUnit test method

Để thread worker nhìn thấy fixture:

1. Seed một stock row và **commit** trước khi submit tasks.
2. Mỗi worker gọi **ReservationService** qua Spring proxy, tự mở transaction riêng.
3. Khi tất cả workers đã hoàn thành, main test thread đọc lại DB từ connection/transaction mới.
4. Sau đó cleanup reservations trước inventory, theo quan hệ foreign key.

Nếu test method mang **@Transactional**, seed có thể chưa commit và các worker threads có thể không nhìn thấy row. Spring test-managed transaction của test thread **không được tự động truyền** sang các threads của ExecutorService. Sau đó test rollback cũng không thay cho cleanup của các external/background side effects.

### 7.4. Container lifecycle và Spring context cache

Spring TestContext cache một ApplicationContext giữa tests/classes có cùng cấu hình. Trong khi đó, **@Container static** có thể được Testcontainers dừng khi class hoàn tất. Nếu context được tái sử dụng nhưng JDBC URL vẫn trỏ đến container đã dừng, tests lớp sau có thể báo connection refused.

Các hướng xử lý:

- Tổ chức container và context cùng scope lifecycle.
- Nếu share container across classes, quản lý vòng đời rõ và không đóng nó trước context còn dùng.
- Sử dụng @DynamicPropertySource với endpoint của container đang chạy.
- Chỉ dùng @DirtiesContext khi thật sự cần evict context; nó không dọn DB rows/threads/queues.
- Test chạy song song phải dùng fixture namespace riêng.

Đây là lý do một suite có thể PASS khi chạy class riêng nhưng FAIL khi Gradle chạy cả module.

## 8. Thu thập outcome từng worker: không giấu exception

### 8.1. Adapter chuyển một lời gọi service thành AttemptResult

Mỗi worker dùng **System.nanoTime** để đo elapsed, không dùng wall-clock timestamp cho duration vì NTP/clock adjustments có thể làm sai số đo:

~~~java
private AttemptResult observeReservation(
        UUID requestId, int quantity) {
    long started = System.nanoTime();
    try {
        ReservationReceipt receipt = service.reserve(
            tenant, sku, requestId, quantity
        );
        return new AttemptResult(
            requestId, tenant, sku, quantity,
            receipt.created()
                ? OutcomeKind.COMMITTED
                : OutcomeKind.IDEMPOTENT_REPLAY,
            receipt.reservationId(),
            null, null,
            Duration.ofNanos(System.nanoTime() - started)
        );
    } catch (StockUnavailableException knownRejection) {
        return new AttemptResult(
            requestId, tenant, sku, quantity,
            OutcomeKind.BUSINESS_REJECTED,
            null, "STOCK_NOT_AVAILABLE", knownRejection,
            Duration.ofNanos(System.nanoTime() - started)
        );
    } catch (Throwable unexpected) {
        // Chỉ ở test harness: không nuốt lỗi để trả SUCCESS.
        return new AttemptResult(
            requestId, tenant, sku, quantity,
            OutcomeKind.UNEXPECTED_FAILURE,
            null, "UNEXPECTED",
            unexpected,
            Duration.ofNanos(System.nanoTime() - started)
        );
    }
}
~~~

**Chú ý:** Catch Throwable chỉ có trong **test outcome collector**, nhằm lưu bằng chứng và làm bài test FAIL; code production không nên catch mọi Throwable rồi tiếp tục phục vụ. Nếu VM gặp OutOfMemoryError hay lỗi fatal, test harness vẫn có thể không chạy tới cuối; hệ thống test/CI phải nhận diện process exit/hang chứ không tin vào collector tuyệt đối.

Nếu business service sử dụng checked exceptions hoặc trả HTTP errors, adapter test cần chuyển chúng về outcome theo **contract chính xác**. Không phân loại dựa vào substring của exception message, vì messages có thể thay đổi sau khi nâng framework.

### 8.2. Tại sao Future.get là bắt buộc?

Mẫu dễ sai:

~~~java
ExecutorService pool = Executors.newFixedThreadPool(8);
for (int i = 0; i < 8; i++) {
    pool.submit(() -> service.reserve(
        tenant, sku, UUID.randomUUID(), 1
    ));
}
pool.shutdown();
assertEquals(0, availableStock()); // Sai: chưa đợi và chưa xem lỗi.
~~~

Vì **submit** trả về **Future**, exception trong task thường được giữ trong Future thay vì ném ra main test thread. Nếu không gọi **get()**, bạn có thể mất tất cả stack traces. **shutdown()** chỉ dừng nhận tasks mới, **không chờ** tasks hiện tại kết thúc.

Mẫu đúng cần:

- Lưu danh sách Future gắn với request ID.
- Gọi get với **deadline hữu hạn**, phân biệt ExecutionException, TimeoutException và CancellationException.
- Thu thập **mọi outcome**, kể cả unexpected failures.
- Đợi executor kết thúc trước khi đọc final DB state.
- Không vô tình đếm cancelled/timed-out tasks như business rejections.

### 8.3. Dùng một deadline chung thay vì N lần chờ dài

Nếu chờ 8 Futures và mỗi lần dùng **get(15 seconds)**, worst-case có thể chờ tới 120 giây. Nếu yêu cầu tổng batch kết thúc trong 15 giây, cần **monotonic deadline**:

~~~java
long deadline = System.nanoTime()
    + TimeUnit.SECONDS.toNanos(15);

for (Future<AttemptResult> f : futures) {
    long remaining = deadline - System.nanoTime();
    if (remaining <= 0) {
        // Quá thời hạn chung: ghi TIMED_OUT và cancel.
    } else {
        AttemptResult result =
            f.get(remaining, TimeUnit.NANOSECONDS);
    }
}
~~~

Deadline chung làm hành vi CI dễ dự đoán. **Timeout chỉ là thông tin về khả năng quan sát**: một tác vụ JDBC/HTTP có thể vẫn đang commit, kể cả khi Future.cancel(true) đã được gọi. Muốn assert trạng thái cuối, phải chứng minh workers đã dừng hoặc quay sang reconciliation theo operation IDs.

## 9. ExecutorService, latch và Future: một batch runner đầy đủ

### 9.1. Giữ request ID ngay khi submit

Batch runner sau dùng một pool **8 threads cho 8 tasks**, mỗi task có requestId được tạo **trước khi submit**; một CountDownLatch cho biết tất cả đã tới điểm sẵn sàng, latch khác dùng để giải phóng:

~~~java
private AttemptResult harnessFailure(
        UUID id,
        int quantity,
        OutcomeKind kind,
        String code,
        Throwable cause) {
    return new AttemptResult(
        id, tenant, sku, quantity, kind,
        null, code, cause, Duration.ZERO
    );
}

List<AttemptResult> runBatch(
        List<UUID> ids,
        int quantity) throws Exception {

    if (ids.isEmpty() || ids.size() > 32) {
        throw new IllegalArgumentException(
            "Test batch must contain 1..32 tasks"
        );
    }

    int n = ids.size();
    ExecutorService pool = Executors.newFixedThreadPool(n);
    CountDownLatch ready = new CountDownLatch(n);
    CountDownLatch start = new CountDownLatch(1);
    List<Future<AttemptResult>> futures =
        new ArrayList<>(n);

    try {
        for (UUID id : ids) {
            futures.add(pool.submit(() -> {
                ready.countDown();
                try {
                    if (!start.await(5, TimeUnit.SECONDS)) {
                        return harnessFailure(
                            id, quantity,
                            OutcomeKind.UNEXPECTED_FAILURE,
                            "START_BARRIER_TIMEOUT",
                            new TimeoutException(
                                "Start signal not released"
                            )
                        );
                    }
                    return observeReservation(id, quantity);
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    return harnessFailure(
                        id, quantity,
                        OutcomeKind.UNEXPECTED_FAILURE,
                        "INTERRUPTED_BEFORE_START",
                        interrupted
                    );
                }
            }));
        }

        assertTrue(
            ready.await(5, TimeUnit.SECONDS),
            "Some workers never reached start barrier"
        );

        start.countDown();
        long deadline =
            System.nanoTime() + TimeUnit.SECONDS.toNanos(15);
        List<AttemptResult> outcomes = new ArrayList<>(n);

        for (int i = 0; i < n; i++) {
            UUID id = ids.get(i);
            Future<AttemptResult> future = futures.get(i);
            long remaining = deadline - System.nanoTime();

            if (remaining <= 0 && !future.isDone()) {
                future.cancel(true);
                outcomes.add(harnessFailure(
                    id, quantity, OutcomeKind.TIMED_OUT,
                    "BATCH_DEADLINE", null
                ));
                continue;
            }

            try {
                outcomes.add(future.get(
                    Math.max(0, remaining),
                    TimeUnit.NANOSECONDS
                ));
            } catch (TimeoutException deadlineExceeded) {
                future.cancel(true);
                outcomes.add(harnessFailure(
                    id, quantity, OutcomeKind.TIMED_OUT,
                    "BATCH_DEADLINE", deadlineExceeded
                ));
            } catch (CancellationException cancelled) {
                outcomes.add(harnessFailure(
                    id, quantity, OutcomeKind.CANCELLED,
                    "CANCELLED", cancelled
                ));
            } catch (ExecutionException unexpected) {
                outcomes.add(harnessFailure(
                    id, quantity,
                    OutcomeKind.UNEXPECTED_FAILURE,
                    "EXECUTOR_FAILURE", unexpected.getCause()
                ));
            }
        }
        return outcomes;
    } finally {
        // Quan trọng nếu assert ready.await(...) bị FAIL:
        // không được để workers chờ start mãi mãi.
        start.countDown();
        for (Future<AttemptResult> future : futures) {
            if (!future.isDone()) future.cancel(true);
        }
        pool.shutdownNow();
        boolean stopped =
            pool.awaitTermination(5, TimeUnit.SECONDS);
        if (!stopped) workersQuiescent = false;
        assertTrue(
            stopped,
            "Workers may still mutate DB; final readback unsafe"
        );
    }
}
~~~

Đây là **batch runner cho kịch bản nhỏ đã kiểm soát**, không phải một production executor framework. Mỗi task gọi service **sau start latch**, và main thread **get() từng Future** với deadline chung. Trong code sản xuất nên quản lý executor với lifecycle phù hợp, không tạo một pool N threads cho mọi request.

### 9.2. Tại sao phải thu thập ExecutionException?

Nếu task ném ra ngoài collector, Future.get() ném **ExecutionException**, cause bên trong mới là lỗi thật:

~~~java
try {
    AttemptResult result = future.get(5, TimeUnit.SECONDS);
} catch (ExecutionException wrapped) {
    Throwable cause = wrapped.getCause();
    // Ghi nhận original request ID + cause, làm test FAIL.
}
~~~

Không viết:

~~~java
try {
    future.get();
} catch (Exception ignored) {
    // Test vẫn đi tiếp và chỉ kiểm tra stock.
}
~~~

Như vậy mọi task bị crash đều biến mất khỏi dữ liệu đánh giá. Cũng không chỉ xem **future.isDone()** vì isDone=true bao gồm thành công, exception và cancellation.

### 9.3. Khi timeout xảy ra phải đánh dấu kết luận chưa chắc chắn

**future.cancel(true)** chỉ **yêu cầu** interruption. Có những JDBC driver, socket I/O, locks hoặc sections không phản ứng ngay. Một task có thể:

~~~text
Main thread: Future.get → TimeoutException
Main thread: Future.cancel(true)
Worker: DB COMMIT đã bắt đầu hoặc vừa thành công
Main thread: đọc DB ngay, thấy trạng thái chưa ổn định
~~~

Batch runner chờ **awaitTermination** trước khi cho phép final DB assertion. Nếu executor không dừng, test **FAIL** bằng thông báo rõ rằng trạng thái chưa thể coi là cuối cùng; **không** trả PASS chỉ vì những rows đọc được trông hợp lý. Một suite có side effects không thể hủy cần **status lookup/idempotency/reconciliation**, không chỉ interrupt.

### 9.4. Vì sao ghi outcome là TIMED_OUT dù sau đó task có thể commit?

Outcome là **quan sát tại deadline**. Nếu task commit sau deadline, test phải:

1. Giữ bản ghi TIMED_OUT để phản ánh SLA/timeout failure.
2. Đợi xác minh task đã dừng hoặc đạt trạng thái ổn định có thể đọc.
3. Tra cứu kết quả business theo request ID.
4. Đối chiếu operation đã commit hay chưa trong database.
5. Không sửa outcome TIMED_OUT thành COMMITTED mà không ghi nhận việc client đã không nhận response.

Đây là khác biệt giữa **client-observed outcome** và **server-committed outcome**. Có thể cần cả hai trường nếu kiểm thử API qua mạng:

~~~text
requestId=K
clientOutcome=TIMED_OUT
committedOutcome=RESERVED
resolution=REPLAY_SAME_KEY_RETURNS_RECEIPT
~~~

### 9.5. Một lỗ hổng test harness dễ bị bỏ sót

Nếu finally xóa fixture ngay dù executor chưa dừng, worker đang chạy có thể insert reservation vào stock row đã bị xóa, ném FK violation và làm một test khác lỗi ngẫu nhiên. Vì vậy **cleanup theo ownership và sau termination** là một phần của correctness.

Nếu timeout đã xảy ra nhưng task không dừng, cần **giữ fixture để điều tra** hoặc thiết kế môi trường test cô lập có thể bị hủy toàn bộ (ví dụ container riêng); không TRUNCATE share database để “dọn sạch” mà worker đang sử dụng.

## 10. Integration test: 8 tasks, 3 successes, 5 business rejections

### 10.1. Một phép kiểm tra ba lớp

Method này được đặt trong **ReservationConcurrencyIT** (các helper đã khai báo ở mục 7–9):

~~~java
private String describe(List<AttemptResult> outcomes) {
    return outcomes.stream()
        .map(r -> r.requestId() + " " + r.outcome()
            + " code=" + r.failureCode()
            + " cause="
            + (r.cause() == null ? "none"
               : r.cause().getClass().getSimpleName())
            + " elapsed=" + r.elapsed().toMillis() + "ms")
        .collect(Collectors.joining("\n"));
}

@Test
void eightDistinctRequestsProduceExactlyThreeCommits()
        throws Exception {

    List<UUID> requestIds = java.util.stream.IntStream
        .range(0, 8)
        .mapToObj(i -> UUID.randomUUID())
        .toList();

    List<AttemptResult> outcomes =
        runBatch(requestIds, 1);

    // 1. Per-task completeness, không thiếu worker nào.
    assertEquals(8, outcomes.size(), describe(outcomes));
    Set<UUID> reportedIds = outcomes.stream()
        .map(AttemptResult::requestId)
        .collect(Collectors.toSet());
    assertEquals(new HashSet<>(requestIds), reportedIds);

    // 2. Kết quả của từng task đúng loại.
    long committed = outcomes.stream().filter(r ->
        r.outcome() == OutcomeKind.COMMITTED
    ).count();
    long rejected = outcomes.stream().filter(r ->
        r.outcome() == OutcomeKind.BUSINESS_REJECTED
    ).count();
    long unexpected = outcomes.stream().filter(r ->
        r.outcome() == OutcomeKind.UNEXPECTED_FAILURE
            || r.outcome() == OutcomeKind.TIMED_OUT
            || r.outcome() == OutcomeKind.CANCELLED
    ).count();

    assertEquals(0, unexpected, describe(outcomes));
    assertEquals(3, committed, describe(outcomes));
    assertEquals(5, rejected, describe(outcomes));

    // 3. Final state được đọc từ PostgreSQL thật.
    List<StoredReservation> dbRows = storedRows();
    assertEquals(0, availableStock());
    assertEquals(3, dbRows.size());
    assertEquals(3L, totalReserved());
    assertEquals(
        3L,
        (long) availableStock() + totalReserved()
    );

    // 4. Cross-check per-task receipts với DB rows.
    Set<UUID> successfulRequests = outcomes.stream()
        .filter(r -> r.outcome() == OutcomeKind.COMMITTED)
        .map(AttemptResult::requestId)
        .collect(Collectors.toSet());

    Set<UUID> persistedRequests = dbRows.stream()
        .map(StoredReservation::requestId)
        .collect(Collectors.toSet());

    assertEquals(successfulRequests, persistedRequests);
    assertEquals(3, persistedRequests.size());

    for (AttemptResult result : outcomes) {
        if (result.outcome() == OutcomeKind.COMMITTED) {
            StoredReservation stored = dbRows.stream()
                .filter(r -> r.requestId().equals(
                    result.requestId()
                ))
                .findFirst()
                .orElseThrow();
            assertEquals(
                result.reservationId(),
                stored.reservationId()
            );
            assertEquals(result.quantity(), stored.quantity());
        } else if (
            result.outcome() == OutcomeKind.BUSINESS_REJECTED
        ) {
            assertEquals(
                "STOCK_NOT_AVAILABLE",
                result.failureCode()
            );
            assertFalse(persistedRequests.contains(
                result.requestId()
            ));
        }
    }

    Long committedVersions = jdbc.queryForObject(
        """
        SELECT version FROM inventory_stock
        WHERE tenant_id = ? AND sku = ?
        """,
        Long.class, tenant, sku
    );
    assertEquals(3L, committedVersions);
}
~~~

### 10.2. Bốn mức assertion kiểm tra những bug khác nhau

1. **Completeness:** có đúng 8 outcomes và mỗi requestId chỉ được ghi nhận một lần. Một worker chết/không được submit không thể biến mất khỏi bảng kết quả.
2. **Classification:** đúng 3 COMMITTED + 5 BUSINESS_REJECTED, không có loại lỗi khác. Một DB timeout không được tính thành thiếu stock.
3. **Final DB:** stock=0, 3 rows, tổng quantity=3, version=3. Có thể bắt lỗi trừ stock thừa, thiếu reservation hoặc transaction rollback sai.
4. **Cross-check:** tập requestIds được báo thành công bằng **đúng** tập requestIds có row; reservationId/quantity khớp từng trường hợp. Phát hiện test trả nhầm receipt, ghi trùng hoặc gắn result của task A cho task B.

### 10.3. Tại sao không assert task A phải thắng?

Nếu tám tasks cùng khởi chạy, scheduler, JVM, CPU, PostgreSQL lock acquisition, connection pool và network scheduling quyết định thứ tự thật. Tại stock=3:

- **Không thể dự đoán trước ba UUID nào thắng**.
- Có thể dự đoán các **bất biến**, số lượng commit và rejection.

Test cố assert A/B/C luôn thành công còn D/E/F/G/H luôn bị từ chối là **flaky và sai hợp đồng** nếu thứ tự không được nghiệp vụ định nghĩa. Nếu bài toán yêu cầu fairness/FIFO/priority, cần một scheduler/queue cụ thể có contract, rồi test thứ tự bằng sự kiện được đo chứ không dựa vào timing ngẫu nhiên.

### 10.4. Nếu toàn bộ tám tasks trả 409?

Nếu kết quả là **0 COMMITTED, 8 BUSINESS_REJECTED, stock=3**, bài test phải FAIL: nghiệp vụ đã từ chối sai. Nếu một DataSource bị lỗi và code bắt nhầm exception thành **StockUnavailableException**, các per-task results cũng có thể giống vậy, nên cần:

- Không catch chung SQLException/DataAccessException thành business rejection.
- Log root error vào telemetry test nội bộ.
- Kiểm tra kết quả và số row thực, không chỉ HTTP status.

### 10.5. Nếu tất cả ba thành công được trả nhưng version chỉ bằng 2?

Đây là bằng chứng có một đường write không đi qua **guarded UPDATE** hoặc transaction không khớp với receipt. Không chỉ sửa assert thành **version >= 2** để “đỡ flaky”; hãy kiểm tra business transaction.

## 11. Hai kịch bản tách biệt: stock=0 và idempotent replay

### 11.1. Stock hết ngay từ đầu

Test này chứng minh mọi lời gọi có thể đi tới business rejection mà không insert row mồ côi:

~~~java
@Test
void zeroStockRejectsEveryDistinctRequest()
        throws Exception {
    jdbc.update(
        """
        UPDATE inventory_stock
        SET initial_quantity = 0, available = 0
        WHERE tenant_id = ? AND sku = ?
        """,
        tenant, sku
    );

    List<UUID> ids = java.util.stream.IntStream
        .range(0, 8)
        .mapToObj(i -> UUID.randomUUID())
        .toList();
    List<AttemptResult> outcomes = runBatch(ids, 1);

    assertEquals(8, outcomes.size());
    assertTrue(
        outcomes.stream().allMatch(r ->
            r.outcome() == OutcomeKind.BUSINESS_REJECTED
        ),
        describe(outcomes)
    );

    assertEquals(0, availableStock());
    assertEquals(0, storedRows().size());
    assertEquals(0L, totalReserved());
}
~~~

Tám business rejections **không phải lỗi hạ tầng**. API có thể trả 409 theo contract; một bộ kiểm thử health/availability khác vẫn cần xác nhận PostgreSQL thật sự đang hoạt động bình thường.

### 11.2. Tám requests sử dụng cùng một idempotency key

Đây là bài toán khác hẳn tám request IDs độc lập. Nếu stock=3, cùng payload, cùng tenant, **một operation mới** phải được commit; bảy lời gọi còn lại **replay**:

~~~java
@Test
void eightCallsWithSameRequestIdCommitOnlyOnce()
        throws Exception {
    UUID sharedId = UUID.randomUUID();
    List<UUID> sameIdEightTimes =
        java.util.Collections.nCopies(8, sharedId);

    List<AttemptResult> outcomes =
        runBatch(sameIdEightTimes, 1);

    assertEquals(8, outcomes.size());
    assertEquals(
        1,
        outcomes.stream().filter(r ->
            r.outcome() == OutcomeKind.COMMITTED
        ).count(),
        describe(outcomes)
    );
    assertEquals(
        7,
        outcomes.stream().filter(r ->
            r.outcome() == OutcomeKind.IDEMPOTENT_REPLAY
        ).count(),
        describe(outcomes)
    );

    assertEquals(2, availableStock());
    assertEquals(1, storedRows().size());
    assertEquals(1L, totalReserved());
    UUID persistedReservationId =
        storedRows().get(0).reservationId();

    assertTrue(outcomes.stream().allMatch(r ->
        persistedReservationId.equals(r.reservationId())
    ), describe(outcomes));
}
~~~

**Quan trọng về ngữ nghĩa:** Có **8 responses thành công về mặt HTTP/business**, nhưng chỉ có **1 operation mới**. Không tính tất cả 8 lần trả receipt như 8 reservations đã được tạo.

### 11.3. Cùng requestId nhưng khác payload

~~~java
@Test
void sameRequestIdWithDifferentQuantityIsConflict()
        throws Exception {
    UUID id = UUID.randomUUID();
    ReservationReceipt first =
        service.reserve(tenant, sku, id, 1);
    assertTrue(first.created());

    assertThrows(
        RequestConflictException.class,
        () -> service.reserve(tenant, sku, id, 2)
    );

    assertEquals(2, availableStock());
    assertEquals(1, storedRows().size());
    assertEquals(1L, totalReserved());
    assertEquals(first.reservationId(),
        storedRows().get(0).reservationId());
}
~~~

Trong production, payload fingerprint có thể bao gồm **user, tenant, SKU, quantity, destination, currency và mọi field ảnh hưởng business operation**. Nếu chỉ kiểm tra quantity mà bỏ qua một field có side effect, cùng idempotency key có thể được dùng lại với ý nghĩa khác.

### 11.4. Rollback khi stock không đủ

~~~java
@Test
void failedReservationRollsBackInsert()
        throws Exception {
    UUID id = UUID.randomUUID();

    assertThrows(
        StockUnavailableException.class,
        () -> service.reserve(tenant, sku, id, 5)
    );

    assertEquals(3, availableStock());
    assertTrue(storedRows().isEmpty());
    assertEquals(0L, totalReserved());
}
~~~

Test này có value đặc biệt: code INSERT trước rồi UPDATE sau, nên nếu transaction bị thiếu hoặc self-invocation khiến annotation không hoạt động, reservation row có thể tồn tại dù stock không đủ. Assert **không có row mồ côi** buộc đường rollback phải thật.

### 11.5. Bất biến giữa hai kịch bản phải khác

| Scenario | Số lời gọi | Request IDs riêng | Số operation mới | Replay | Stock cuối |
|---|---:|---:|---:|---:|---:|
| Tranh 3 đơn vị stock | 8 | 8 | 3 | 0 | 0 |
| Stock ban đầu 0 | 8 | 8 | 0 | 0 | 0 |
| Tất cả dùng cùng key | 8 | 1 | 1 | 7 | 2 |

Không viết một assertion generic “số thành công bằng số row” mà bỏ qua **replay semantics**. Với từng scenario, định nghĩa thành công là **new commit** hay **return of a previously committed result** trước khi so sánh.

## 12. Không đồng nhất thứ tự submit, bắt đầu, commit và hoàn tất

### 12.1. Có ít nhất bốn thứ tự khác nhau

Với mỗi task, ta có thể quan sát:

1. **Submission order:** main test thread đưa task vào executor.
2. **Start order:** worker thật sự bắt đầu thực thi.
3. **Commit order:** PostgreSQL transaction commit thành công.
4. **Completion/response order:** worker hoàn tất và caller nhận result.

Chúng **không nhất thiết giống nhau**. Task A submit trước B nhưng B có connection trước, commit trước; A có thể xử lý logic lâu hơn và trả response sau B. Nếu business contract không yêu cầu FIFO, test không nên assert thứ tự A, B, C cố định.

~~~mermaid
sequenceDiagram
    participant T as Test thread
    participant A as Worker A
    participant B as Worker B
    participant D as PostgreSQL
    T->>A: submit A
    T->>B: submit B
    B->>D: UPDATE stock (được lock trước)
    D-->>B: COMMIT
    A->>D: UPDATE stock (chờ lock)
    D-->>A: COMMIT hoặc 0 rows
    A-->>T: Future A completed
    B-->>T: Future B retrieved later
~~~

**Future.get theo thứ tự submit** chỉ quyết định thứ tự test đọc result, không phải thứ tự tasks kết thúc. Có thể dùng **CompletionService** để xử lý task nào hoàn tất trước, nhưng vẫn cần map kết quả về đúng requestId và verify đủ N results.

### 12.2. Khi nào dùng ExecutorCompletionService?

Nếu muốn quan sát **completion order** và không để một Future chậm ở đầu danh sách làm ẩn các results đã xong, có thể dùng:

~~~java
ExecutorService executor = Executors.newFixedThreadPool(8);
java.util.concurrent.ExecutorCompletionService<AttemptResult>
    completion = new java.util.concurrent.ExecutorCompletionService<>(
        executor
    );

// Submit tasks có requestId trong closure.
for (UUID id : requestIds) {
    completion.submit(() -> observeReservation(id, 1));
}

List<AttemptResult> completed = new ArrayList<>();
try {
    long deadline = System.nanoTime()
        + TimeUnit.SECONDS.toNanos(15);
    for (int i = 0; i < requestIds.size(); i++) {
        long remaining = deadline - System.nanoTime();
        if (remaining <= 0) {
            throw new TimeoutException("Batch deadline reached");
        }
        Future<AttemptResult> next =
            completion.poll(remaining, TimeUnit.NANOSECONDS);
        if (next == null) {
            throw new TimeoutException("No completed task in time");
        }
        completed.add(next.get()); // Có thể throw ExecutionException.
    }
} finally {
    executor.shutdownNow();
    if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
        throw new AssertionError("Executor did not stop");
    }
}
~~~

Ví dụ này là **biến thể minh họa**: muốn dùng như test harness hoàn chỉnh, còn phải giữ mapping từ các submitted Futures sang IDs và thu thập cả ExecutionException/timeout như mục 9. **Không dùng đồng thời đoạn này và runBatch cho cùng một set tasks**; đó là hai cách chạy khác nhau.

### 12.3. Dùng event history để phân tích thời điểm

Một audit/test event timeline có thể ghi:

~~~text
2026-12-12T03:00:01.001Z task=A stage=SUBMITTED
2026-12-12T03:00:01.004Z task=A stage=STARTED
2026-12-12T03:00:01.005Z task=B stage=STARTED
2026-12-12T03:00:01.008Z task=B stage=DB_COMMITTED
2026-12-12T03:00:01.009Z task=A stage=BUSINESS_REJECTED
2026-12-12T03:00:01.010Z task=A stage=RESPONSE_SENT
2026-12-12T03:00:01.013Z task=B stage=RESPONSE_RECEIVED
~~~

**Timestamps đo ở các process/hosts khác nhau không tự tạo một total order chính xác** vì clocks có thể lệch. Muốn xác định quan hệ happens-before trong test, dùng barriers, transaction sequence/version, commit markers hoặc causal correlation. Đừng kết luận B commit sau A chỉ vì log wall-clock trên một host ghi sau.

### 12.4. Một kết quả có thể được quan sát ở hai tầng

Ví dụ:

~~~text
Request A:
  server transaction COMMITTED
  server tạo receipt OK
  client mất TCP connection trước khi nhận receipt

Per-client outcome = TIMEOUT
Persisted outcome = COMMITTED
~~~

Hai observation không mâu thuẫn. Với HTTP API, có thể định nghĩa record riêng:

~~~java
record ApiAttemptResult(
    UUID requestId,
    Integer httpStatus,      // null nếu chưa có HTTP response.
    String publicCode,
    Throwable transportFailure,
    UUID reservationIdFromBody,
    Duration elapsed
) {}
~~~

Sau đó cross-check trạng thái DB theo requestId. Nếu HTTP timeout nhưng DB đã commit, **không tự biến timeout thành một 409 business rejection**, cũng không sinh requestId mới khi retry cùng ý định.

## 13. Bất biến cuối cùng không thay thế kiểm tra temporal consistency

### 13.1. Một hệ có thể đúng ở cuối nhưng sai trong quá trình

Giả sử một implementation sai:

~~~text
Stock = 1
A đọc stock=1
B đọc stock=1
A xác nhận reservation A
B xác nhận reservation B
A ghi stock=0
B ghi stock=0
Final stock=0
~~~

Nếu chỉ assert stock=0, test PASS giả. Nếu assert số reservations=1 và số outcomes COMMITTED=1, test bắt được vi phạm.

Nhưng còn một loại khác: system tạm thời **ghi stock=-1** rồi một transaction khác sửa về 0, cuối cùng rows/conservation nhìn có vẻ ổn. Nếu tất cả thao tác này được commit riêng, final snapshot không thấy thời gian âm. Cần **database CHECK constraint**, command-level guarded update, audit logs hoặc interleaving test để bảo vệ tính đúng đắn **ở mọi committed state**.

### 13.2. Safety và liveness là hai câu hỏi khác nhau

| Thuộc tính | Ví dụ | Cách kiểm tra |
|---|---|---|
| **Safety** | Stock không âm, không double reservation | DB constraints, guarded UPDATE, per-task receipts |
| **Liveness** | Một task cuối cùng có success/rejected/terminal failure | Deadline, executor termination, progress signal |
| **Consistency** | Receipt báo success thì DB có row tương ứng | Cross-check requestId/reservationId |
| **Isolation** | Hai tenants không ảnh hưởng nhau | Seed/query theo tenant, parallel tests |
| **Fairness** | Request đợi lâu không bị starvation mãi | Queue contract, bounded wait, workload test |
| **Durability** | Sau commit/restart vẫn có reservation | Restart/recovery integration tests |

Một test có 0 unexpected errors nhưng tất cả tasks bị **chặn mãi** sẽ không chứng minh liveness; một test có 8 completed tasks nhưng 4 reservations từ 3 stock sẽ không chứng minh safety.

### 13.3. Điều kiện tài nguyên cũng là bất biến

Ngoài dữ liệu nghiệp vụ:

- Executor phải **shutdown** và không còn live tasks trước khi cleanup.
- JDBC connections phải được trả về pool sau commit/rollback.
- Row locks không được giữ quá deadline nếu contract yêu cầu.
- Nếu dùng semaphore/bulkhead, permits phải được release sau success/failure/cancel.
- Nếu dùng distributed lease, stale owner không được ghi đè state sau khi mất ownership.
- Consumer pause/resume phải khôi phục sau fault test.

Test dữ liệu có thể PASS nhưng để lại 100 threads không dừng hoặc connection leak, làm các tests sau thất bại. Quan sát tài nguyên là một phần của module kiểm thử tích hợp.

### 13.4. Một test cuối cùng có thể che khuất chuyện commit ngoài dự kiến

Giả sử một HTTP handler trả 409 vì bị timeout, nhưng background worker vẫn commit reservation sau khi handler trả response. Nếu test đọc DB **ngay** rồi thấy không có row, nó PASS; 100 ms sau worker commit. Để kiểm tra:

1. Correlate operation ID qua handler/worker.
2. Đợi worker queue progress/terminal marker hoặc controlled completion.
3. Quan sát state sau marker.
4. Có test fault injection ở điểm commit-after-response.
5. Dùng idempotency/status lookup nếu outcome không chắc chắn.

Không lấy **không thấy row tại thời điểm t** làm chứng minh row **sẽ không bao giờ xuất hiện**, trừ khi đã kiểm soát việc mọi writer có liên quan đã dừng.

## 14. Controlled interleaving: ép lộ lost update thay vì hy vọng may mắn

### 14.1. Vì sao chạy nhiều threads chưa chắc bắt được race?

Nếu một đoạn code có bug race nhưng CPU chỉ chạy nó theo thứ tự:

~~~text
A SELECT, A UPDATE, A COMMIT
B SELECT, B UPDATE, B COMMIT
~~~

thì có thể không quan sát được lỗi. Race chỉ xuất hiện khi:

~~~text
A SELECT stock=1
B SELECT stock=1
A UPDATE stock=0
B UPDATE stock=0
~~~

Đó là một **interleaving cụ thể**, khác với “khởi chạy hai threads cùng lúc”. Muốn kiểm chứng chắc hơn, đặt test hook/barrier ở đúng vị trí sau khi cả hai đọc state nhưng trước khi ghi.

### 14.2. Ví dụ minh họa hành vi sai trên PostgreSQL thật

Đoạn test dưới cố ý **không gọi ReservationService an toàn**. Nó mô phỏng algorithm lỗi **SELECT, tính toán trong application, UPDATE mà không có guard**, để chứng minh một test chỉ nhìn stock cuối có thể false green:

~~~java
@Test
void unsafeReadModifyWriteCanLieAboutTwoSuccesses()
        throws Exception {
    jdbc.update(
        """
        UPDATE inventory_stock
        SET initial_quantity = 1, available = 1
        WHERE tenant_id = ? AND sku = ?
        """,
        tenant, sku
    );

    CountDownLatch bothRead = new CountDownLatch(2);
    CountDownLatch allowWrite = new CountDownLatch(1);
    ExecutorService pool = Executors.newFixedThreadPool(2);

    Callable<Boolean> unsafeOperation = () -> {
        int observed = jdbc.queryForObject(
            """
            SELECT available FROM inventory_stock
            WHERE tenant_id = ? AND sku = ?
            """,
            Integer.class, tenant, sku
        );
        bothRead.countDown();
        if (!allowWrite.await(5, TimeUnit.SECONDS)) {
            throw new TimeoutException("Read barrier expired");
        }
        if (observed < 1) return false;

        jdbc.update(
            """
            UPDATE inventory_stock
            SET available = ?
            WHERE tenant_id = ? AND sku = ?
            """,
            observed - 1, tenant, sku
        );
        return true;
    };

    try {
        Future<Boolean> a = pool.submit(unsafeOperation);
        Future<Boolean> b = pool.submit(unsafeOperation);
        assertTrue(bothRead.await(5, TimeUnit.SECONDS));
        allowWrite.countDown();

        assertTrue(a.get(5, TimeUnit.SECONDS));
        assertTrue(b.get(5, TimeUnit.SECONDS));
        assertEquals(0, availableStock());

        // Đã báo hai success nhưng chỉ có 1 đơn vị ban đầu.
        // Không tạo reservation rows: minh họa false green.
        assertEquals(0L, totalReserved());
    } finally {
        allowWrite.countDown();
        pool.shutdownNow();
        boolean stopped = pool.awaitTermination(
            5, TimeUnit.SECONDS
        );
        if (!stopped) workersQuiescent = false;
        assertTrue(stopped);
    }
}
~~~

**Đây là một demonstration của code sai, không phải test bảo đảm behavior của ReservationService production.** Nó cho thấy câu assert **stock == 0** vẫn PASS trong lúc hai tác vụ đều trả true từ một đơn vị hàng. Một test đầy đủ của business implementation phải đối chiếu **số successes, số rows và conservation**, khiến sự bất nhất lộ ra.

### 14.3. Kiểm thử implementation đúng dưới lịch ép

Với implementation production, ưu tiên **guarded SQL UPDATE** ở mục 6 và **CHECK constraint**, sau đó:

- Có thể chèn test-only hook trước khi gọi guarded UPDATE, để cả hai operations cùng đi tới điểm kiểm soát.
- Không đặt barrier bên trong một vùng đã giữ row lock nếu bên còn lại cần lấy lock đó mới chạm tới barrier: sẽ tự deadlock.
- Với **SELECT FOR UPDATE**, một task giữ lock; task khác không thể đi qua điểm SELECT-lock cho đến khi task đầu commit. Khi đó dùng latch ở **trước SELECT FOR UPDATE**, không đợi cả hai cùng giữ lock.
- Với optimistic locking, kiểm tra **version** và conflict/retry logic.

Thiết kế hook cần hiểu điểm đặt trong transaction để **không tạo tình huống bất khả thi** hoặc khiến test harness tự cài deadlock mà code thật không có.

### 14.4. Đừng để test clock đánh tráo happens-before

Một log thời gian 12:00:00.001 từ A và 12:00:00.000 từ B trên hai hosts không chứng minh B đã xảy ra trước A. Dùng:

- CountDownLatch/Phaser và checkpoints nội bộ.
- Database row version/sequence hoặc transaction metadata phù hợp.
- Trace span correlation và logical events.
- Controlled test hook trước/sau một hành động cụ thể.

Thông tin wall-clock chỉ hỗ trợ diagnostics, không thay cho một chứng minh ordering khi đồng hồ lệch hoặc instrumentation bị delay.

## 15. Transaction isolation, lock contention và lỗi ngoài dự kiến

### 15.1. Một row lock có thể là nguyên nhân tác vụ timeout

Giả sử task A giữ transaction lâu:

~~~text
Task A: BEGIN; UPDATE inventory_stock SET ...; (giữ lock)
Task B: BEGIN; UPDATE cùng tenant+sku; (đợi row lock)
Task B: statement_timeout hoặc lock_timeout
Task A: COMMIT
~~~

Nếu B ném database timeout, đó là **UNEXPECTED_FAILURE** hoặc retryable infrastructure/concurrency failure theo policy, **không tự tính thành BUSINESS_REJECTED**. B chưa có bằng chứng điều kiện stock không đủ; nó chỉ không hoàn thành truy vấn.

**Không giữ transaction qua network I/O dài** (HTTP, Kafka, S3) vì lock/connection bị chiếm và các tasks khác có thể hết deadline.

### 15.2. Test lock wait bằng hai transactions độc lập

Một bài integration test có thể:

1. Mở connection A, tắt autoCommit.
2. UPDATE inventory_stock của test tenant/SKU để giữ row lock.
3. Cho task B bắt đầu transaction khác và cố update cùng row.
4. Đồng bộ bằng progress signal; cấu hình PostgreSQL lock_timeout cho connection B hoặc deadline.
5. Quan sát task B ném lỗi lock timeout hoặc đợi tới khi A commit, **tùy contract**.
6. Rollback/commit A trong finally và đóng cả hai connections.
7. Cross-check stock/reservation cuối.

Không dùng một JdbcTemplate chạy trong **cùng test-managed transaction** rồi ngộ nhận đã tạo hai transactions độc lập. Cần **hai connections** hoặc hai threads gọi service qua proxy với transactions riêng.

### 15.3. @Transactional isolation không tự thay thế idempotency

Isolation level cao có thể ngăn một số anomalies, nhưng:

- **SERIALIZABLE** có thể gây serialization failure khi có tranh chấp; application cần xử lý retry phù hợp.
- Unique idempotency key vẫn cần để phân biệt request replay với operation mới.
- Một external HTTP charge **không rollback** khi JDBC transaction rollback.
- DB correctness không chứng minh HTTP caller đã nhận receipt.

Test nên phân loại serialization/deadlock errors riêng trong outcome và kiểm tra retry policy; không sửa expected result từ 3 successes sang “ít nhất 1 success” chỉ để qua test khi hệ thống đang ném lỗi ngoài dự kiến.

### 15.4. Kiểm thử transaction rollback dựa trên dữ liệu thật

Trong test **failedReservationRollsBackInsert**, INSERT reservation xảy ra trước khi UPDATE stock bị từ chối. Nếu transaction hoạt động đúng:

~~~text
PostgreSQL BEFORE:
  stock available=3
  reservations count=0

Command qty=5:
  INSERT reservations
  UPDATE stock WHERE available>=5 → 0 rows
  throw StockUnavailableException
  ROLLBACK

PostgreSQL AFTER:
  stock available=3
  reservations count=0
~~~

Đây là kiểm thử **transaction thật**, không phải chỉ assert một exception được ném. Một lỗi như đặt @Transactional nhầm trên private method hoặc self-invocation sẽ có nguy cơ để lại orphan row và test phát hiện bằng DB readback.

## 16. Quan sát tài nguyên và sự sống của worker

### 16.1. Thread pool saturation là một loại outcome khác

Ví dụ executor có **4 workers**, queue chứa thêm 100 tasks, nhưng test deadline chỉ 1 giây. Các tasks ở queue có thể bị TIMED_OUT/CANCELLED mà **chưa từng bắt đầu**. Không được ghi tất cả là business rejected, vì business logic chưa được thực thi.

| Trạng thái task | Lý do | Cách ghi nhận |
|---|---|---|
| Chưa được executor nhận | RejectedExecutionException | UNEXPECTED_FAILURE hoặc CAPACITY_REJECTED theo contract |
| Đang nằm queue chưa chạy | Worker pool bị bận | QUEUED/TIMED_OUT, chưa khẳng định business outcome |
| Đã bắt đầu nhưng đợi DB connection | Hikari pool saturation | INFRA_FAILURE/CAPACITY_TIMEOUT |
| Đã lấy connection nhưng đợi row lock | Lock contention | TIMEOUT/CONCURRENCY_FAILURE theo policy |
| Đã COMMIT DB nhưng chưa trả response | Response path bị lỗi | Client unknown outcome, DB COMMITTED |
| Đã trả business conflict | Đánh giá rule thành công | BUSINESS_REJECTED |

### 16.2. Không leak JDBC connections hoặc executor threads

Sau một batch phải quan sát:

- Executor đã terminated, không còn pending tasks thuộc test.
- Các JdbcTemplate operations đã commit/rollback và connections được trả về pool.
- Nếu dùng raw Connection để tiêm lock, mọi paths đều **rollback/close trong finally**.
- Timers, scheduled cleanup, listeners hoặc consumers của test được dừng/khôi phục có điều kiện.
- Không xóa container/DB fixture khi còn writer thực hiện network/transaction.

Test sử dụng JDBC connection pool Hikari có thể theo dõi metrics **active**, **idle**, **pending**, **total**. Tránh khẳng định pool active luôn bằng 0 **ngay tức thì** nếu health checks/other beans cũng dùng pool; đo có scope hoặc polling tới điều kiện đúng theo cấu hình test.

### 16.3. Khi pool full, không nhận định “stock hết”

Nếu Hikari có maxPoolSize=2 và hai tasks giữ connections, task thứ ba có thể gặp pool acquisition timeout. Nó chưa thể đánh giá stock; output hợp lý trong collector:

~~~text
requestId=K3
outcome=UNEXPECTED_FAILURE
failureCode=JDBC_POOL_ACQUIRE_TIMEOUT
cause=CannotGetJdbcConnectionException
committedReservation=unknown until verified
~~~

Một test chỉ đếm non-2xx HTTP responses là **8-3=5** sẽ gộp 409 stock unavailable với 503 database/pool unavailable, làm mất thông tin cần thiết.

### 16.4. Timeout không chỉ là một con số cứng

Các deadlines cần phù hợp:

- **Start barrier timeout**: thời gian mọi workers khởi chạy (CI scheduling).
- **Business operation timeout**: giới hạn hợp đồng của service/database/HTTP.
- **Batch deadline**: tổng thời gian collect outcomes.
- **Executor shutdown timeout**: thời gian chờ chấm dứt tasks sau test.
- **Eventual consistency deadline**: thời gian đợi consumer/CDC/projection.

Không lấy một con số 100 ms áp cho cả năm loại. Test nên có timeout lớn hơn noise của CI nhưng đủ ngắn để phát hiện hang; SLA/performance thresholds được đo trong suite riêng.

### 16.5. Cô lập test về tài nguyên thay vì cạn pool của cả module

Để thử Hikari saturation, tạo **DataSource/TestContext riêng** với pool cực nhỏ, timeout ngắn và fixture tự sở hữu. Nếu dùng chung pool với các test đang chạy song song, phép thử có thể khiến toàn module timeout và tạo false failures.

Một thiết kế deterministic:

~~~text
DataSource maxPoolSize=2
Task A giữ Connection A, signal acquiredA
Task B giữ Connection B, signal acquiredB
Test chờ cả hai signals
Task C cố acquire connection, đo outcome CAPACITY_TIMEOUT
Test thả A/B trong finally
Assert connections được trả, task C không ghi reservation
~~~

**Không** giữ transaction/connection lâu trong production chỉ để khiến test dễ tái hiện sự cố. Dùng test-only hook hoặc test-specific components và giải phóng tài nguyên tuyệt đối sau assertion.

### 16.6. Có cần assert mọi thread đã kết thúc trong một microsecond?

Không. Worker completion là **sự kiện**, không nên assert bằng sleep ngắn. Dùng:

~~~java
pool.shutdown();
boolean finished =
    pool.awaitTermination(5, TimeUnit.SECONDS);
assertTrue(finished);
~~~

Nếu thất bại, có thể gọi shutdownNow trong finally, nhưng **không coi cancel là một phép rollback**. Khi task dùng network/DB và không phản hồi interruption, cần runner cô lập có thể hủy process/container hoặc reconciliation theo requestId trước khi kết luận dữ liệu cuối.

### 16.7. ThreadLocal, security context và transaction context

Spring SecurityContext và transaction synchronization thường dùng thread-bound context. Khi chạy service trực tiếp qua executor:

- **Test không tự thừa hưởng authentication context** từ main thread.
- **Spring test-managed @Transactional không tự truyền** vào worker.
- Nếu code yêu cầu SecurityContext, cần truyền principal theo cách chính thức hoặc gọi API qua authenticated HTTP request.
- Không sử dụng InheritableThreadLocal/ThreadLocal tự chế để chia sẻ transaction giữa workers.
- Thread pool reuse có thể làm lộ tenant/security context nếu code không clear đúng cách.

Với kịch bản service-layer của bài, tenant được truyền như **tham số tường minh**. Nếu test HTTP, tenant phải được lấy từ JWT/principal đã xác minh và SQL lọc theo tenant. Hai mô hình test có phạm vi bảo đảm khác nhau.

## 17. Quan sát từng HTTP request thay vì chỉ gọi trực tiếp service

### 17.1. Tại sao cần thêm HTTP integration test?

Service-layer test ở mục 10 chứng minh transaction/SQL và classification của **service call**. Nhưng public API còn có:

- JSON binding, validation, idempotency header.
- Authentication/authorization và tenant scoping.
- Exception handler chuyển StockUnavailableException thành HTTP 409.
- HTTP 201 cho commit mới, 200 cho replay theo contract ví dụ.
- Request timeouts, gateway behavior và loss of response.

Một bug có thể khiến business service đúng nhưng HTTP controller trả **201 cho cả tám requests** vì catch exception sai. Vì vậy cần **thu thập HTTP outcome cho từng request**, rồi đọc lại PostgreSQL để cross-check.

### 17.2. Endpoint HTTP minh họa

Ví dụ bổ sung vào Spring Boot application (đây là một API contract riêng, không tự xuất hiện trong service test ở mục 7):

~~~java
import java.util.UUID;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;

record ReserveCommand(String sku, int quantity) {}

@RestController
@RequestMapping("/v1/reservations")
class ReservationController {
    private final ReservationService reservations;

    ReservationController(ReservationService reservations) {
        this.reservations = reservations;
    }

    @PostMapping
    @PreAuthorize("hasAuthority('SCOPE_reservations.write')")
    ResponseEntity<ReservationReceipt> reserve(
            @RequestHeader("Idempotency-Key") UUID requestId,
            @RequestBody ReserveCommand command,
            @AuthenticationPrincipal Jwt principal) {
        String tenant = principal.getClaimAsString("tenant_id");
        if (tenant == null || tenant.isBlank()) {
            throw new AccessDeniedException(
                "Verified tenant is required"
            );
        }

        ReservationReceipt receipt = reservations.reserve(
            tenant, command.sku(), requestId, command.quantity()
        );
        return ResponseEntity
            .status(receipt.created()
                ? HttpStatus.CREATED : HttpStatus.OK)
            .body(receipt);
    }
}
~~~

Exception handling ví dụ:

~~~java
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
class ReservationErrorAdvice {

    @ExceptionHandler(StockUnavailableException.class)
    ResponseEntity<ProblemDetail> stock(
            StockUnavailableException error) {
        ProblemDetail body = ProblemDetail.forStatusAndDetail(
            HttpStatus.CONFLICT, "Requested stock is unavailable"
        );
        body.setProperty("code", "STOCK_NOT_AVAILABLE");
        return ResponseEntity.status(HttpStatus.CONFLICT).body(body);
    }

    @ExceptionHandler(RequestConflictException.class)
    ResponseEntity<ProblemDetail> duplicate(
            RequestConflictException error) {
        ProblemDetail body = ProblemDetail.forStatusAndDetail(
            HttpStatus.CONFLICT,
            "Request ID was used with a different payload"
        );
        body.setProperty("code", "REQUEST_ID_CONFLICT");
        return ResponseEntity.status(HttpStatus.CONFLICT).body(body);
    }
}
~~~

Ứng dụng còn cần **SecurityFilterChain**, JWT resource server hoặc test authentication setup phù hợp và handling cho invalid JSON/header. Không coi đoạn controller/advice là toàn bộ cấu hình security. Một request 401/403 thường bị SecurityFilterChain xử lý **trước khi** controller chạy.

### 17.3. Thu thập kết quả HTTP tại cùng ranh giới

Một adapter cho MockMvc:

~~~java
record HttpAttempt(
    UUID requestId,
    Integer status,
    String errorCode,
    UUID receiptReservationId,
    Throwable failure
) {}

private HttpAttempt callViaMvc(
        MockMvc mvc,
        ObjectMapper json,
        UUID requestId) {
    try {
        MvcResult response = mvc.perform(
            post("/v1/reservations")
                .header("Idempotency-Key", requestId)
                .contentType(MediaType.APPLICATION_JSON)
                .content(
                    json.writeValueAsBytes(
                        new ReserveCommand(sku, 1)
                    )
                )
                .with(jwt()
                    .jwt(jwt -> jwt.claim(
                        "tenant_id", tenant
                    ))
                    .authorities(new SimpleGrantedAuthority(
                        "SCOPE_reservations.write"
                    ))
                )
        ).andReturn();

        int status = response.getResponse().getStatus();
        JsonNode body = json.readTree(
            response.getResponse().getContentAsString()
        );
        if (status == 201 || status == 200) {
            return new HttpAttempt(
                requestId, status, null,
                UUID.fromString(
                    body.path("reservationId").asText()
                ),
                null
            );
        }
        return new HttpAttempt(
            requestId, status,
            body.path("code").asText(),
            null, null
        );
    } catch (Throwable unexpected) {
        return new HttpAttempt(
            requestId, null, "UNEXPECTED", null, unexpected
        );
    }
}
~~~

Đoạn adapter dùng **MockMvc** với **spring-security-test jwt()**; cần imports MockMvc, MvcResult, JsonNode, ObjectMapper, MediaType, MockMvcRequestBuilders.post, SecurityMockMvcRequestPostProcessors.jwt và SimpleGrantedAuthority trong class test. **jwt() không kiểm chứng chữ ký JWT thật**; muốn thử JWT crypto/HTTP ingress qua socket, cần một suite khác với signed token và **RANDOM_PORT**.

### 17.4. Assertions ở tầng HTTP

Chạy tám lời gọi HTTP với barrier như mục 9 (đổi Callable nội dung thành callViaMvc) rồi kiểm tra:

- Tất cả tám HttpAttempt có đúng requestId và không có transport/serialization exception bất ngờ.
- Với tám IDs độc lập và stock=3: **3 responses 201** và **5 responses 409 STOCK_NOT_AVAILABLE**.
- **Không có HTTP 500/503** bị đếm nhầm thành expected business rejection.
- Tập requestId trả **201** bằng đúng tập requestId có reservation DB.
- Receipt reservationId trong mỗi 201 trùng reservationId của row tương ứng.
- Không có reservation nào được tạo cho requestId trả business rejection.

**MockMvc không mở TCP socket từ client tới API**, nên không chứng minh HTTP connection reset, gateway timeout hoặc response loss. Nó rất hữu ích cho API binding/security/exception-mapping + DB integration. Để thử transport thật ở ingress, chuyển sang **@SpringBootTest(webEnvironment=RANDOM_PORT)** và HTTP client/proxy thực.

### 17.5. Vì sao không khẳng định mỗi HTTP 409 là một business refusal thật?

Nếu ControllerAdvice catch tất cả RuntimeException rồi trả 409, HTTP status sẽ trông hợp lệ nhưng PostgreSQL có thể đã down. **Kết quả HTTP code chỉ là một lớp bằng chứng**; test cần kiểm tra errorCode, expected service exception classification, DB state, và một số negative tests tiêm lỗi hạ tầng để bảo đảm nó vẫn trả 5xx theo contract.

## 18. Bất biến theo tenant, SKU và nhiều nghiệp vụ độc lập

### 18.1. Cross-tenant isolation

Trong một hệ multi-tenant:

~~~text
Tenant A, SKU-X, stock=2
Tenant B, SKU-X, stock=5
4 requests A và 4 requests B chạy xen kẽ
~~~

Nếu SQL UPDATE chỉ lọc theo SKU mà quên tenant, test ở một tenant có thể PASS trong khi cross-tenant bị sai. Cần đọc lại theo **(tenant_id, sku)** riêng biệt:

\[
available_A + reserved_A = initial_A
\]

\[
available_B + reserved_B = initial_B
\]

Đồng thời tập requestIds thành công của A không được xuất hiện trong rows của B và ngược lại. Không suy ra isolation từ việc tổng stock của cả hai tenants vẫn bằng nhau.

### 18.2. Hai SKU cạnh tranh, không để bug bị bù nhau

Ví dụ:

~~~text
SKU-A initial 2, 4 requests
SKU-B initial 1, 4 requests

Đúng:
  SKU-A 2 commits, 2 rejects
  SKU-B 1 commit, 3 rejects
~~~

Một bug có thể over-reserve SKU-A thêm 1 và under-reserve SKU-B bớt 1; tổng 3 commits vẫn đúng, nhưng hàng theo SKU sai. Phải assert **per-key conservation**:

~~~sql
SELECT i.tenant_id, i.sku,
       i.initial_quantity, i.available,
       COALESCE(SUM(r.quantity), 0) AS reserved
FROM inventory_stock AS i
LEFT JOIN reservations AS r
  ON r.tenant_id = i.tenant_id
 AND r.sku = i.sku
WHERE i.tenant_id = :testTenant
GROUP BY i.tenant_id, i.sku,
         i.initial_quantity, i.available;
~~~

Với mỗi row trả về, assert **initial_quantity = available + reserved**. Trong hệ thống có restock/cancel/transfer, phương trình phải mở rộng theo ledger; không lấy một công thức đơn giản áp nhầm lên business state phức tạp.

### 18.3. Authentication không tự truyền qua ExecutorService

Nếu thực thi Controller qua HTTP, principal phải được kiểm tra **cho từng request**. Nếu chạy service trực tiếp với tham số tenant, bạn đang test business logic với tenant explicit, **không** test authentication. Việc capture SecurityContext ở main thread rồi cho workers dùng lại có thể làm thay đổi scope test và tạo rủi ro rò rỉ context khi threads được tái sử dụng.

### 18.4. Các tác vụ ngoài business scope không được vào phương trình

Nếu có background restock job, inventory reconciliation hoặc test khác cùng sửa SKU, conservation test sẽ không còn đơn giản. Cần:

- Fixture tenant/SKU riêng.
- Tắt job ngoài phạm vi hoặc thiết kế điểm kiểm soát được.
- Nếu job cần chạy, ghi nhận đầy đủ lượng nhập/xuất bằng ledger.
- Chỉ bắt đầu final assertion khi các writers liên quan đã đạt checkpoint.

Một test “đúng 3 commits từ stock=3” giả định **không có nguồn tăng stock** trong suốt đợt chạy.

## 19. Mở rộng sang Kafka/outbox: khi nào trạng thái cuối mới thật sự “cuối”?

### 19.1. Một business commit có thể sinh công việc bất đồng bộ

Giả sử mỗi reservation thành công phải phát sự kiện **ReservationCreated**, và một consumer cập nhật projection:

~~~mermaid
sequenceDiagram
    participant T as Concurrent test tasks
    participant A as Reservation service
    participant D as PostgreSQL source
    participant K as Kafka
    participant P as Projection consumer
    participant C as Consumer DB
    T->>A: 8 reserve commands
    A->>D: 3 successful DB commits + outbox intents
    A-->>T: 3 receipts / 5 business rejections
    Note over D,K: Publication async, có retry/duplicates
    D->>K: 3 unique eventIds, delivery at-least-once
    K->>P: Events, có thể redelivery
    P->>C: Inbox dedup + projection commit
    Note over T,C: Test chờ checkpoint rồi mới assert projection
~~~

Ngay sau tám service calls kết thúc, **PostgreSQL source** có thể đã có 3 reservations, nhưng **Kafka/consumer DB** có thể mới xử lý 1 hoặc 2 sự kiện. Nếu test lập tức assert consumer row count=3, nó có thể FAIL giả dù hệ đang hoạt động đúng theo eventual consistency contract.

Ngược lại, nếu test chỉ assert source DB có 3 rows rồi trả PASS, nó **chưa kiểm tra** broker publish, consumer, inbox idempotency hay projection.

### 19.2. Outbox intent phải ghi trong cùng local transaction

Một extension của schema ví dụ:

~~~sql
CREATE TABLE reservation_outbox (
    event_id UUID PRIMARY KEY,
    tenant_id VARCHAR(100) NOT NULL,
    request_id UUID NOT NULL,
    reservation_id UUID NOT NULL,
    event_type VARCHAR(80) NOT NULL,
    payload JSONB NOT NULL,
    state VARCHAR(24) NOT NULL DEFAULT 'PENDING',
    created_at TIMESTAMPTZ NOT NULL
        DEFAULT clock_timestamp(),
    CONSTRAINT uq_reservation_outbox_intent
        UNIQUE (tenant_id, request_id, event_type),
    CONSTRAINT fk_outbox_reservation
        FOREIGN KEY (reservation_id)
        REFERENCES reservations(reservation_id)
);
~~~

Để test outbox, **sửa ReservationService trong ứng dụng minh họa**: sau guarded UPDATE thành công và **trước transaction commit**, INSERT một outbox row có **eventId ổn định cho operation đó**. Khi command bị business rejected và transaction rollback, cả reservation và outbox row phải rollback.

**Không** gọi Kafka send trực tiếp rồi coi nó thuộc cùng JDBC transaction. PostgreSQL và Kafka không tham gia chung một atomic commit chỉ vì method được gắn @Transactional.

### 19.3. Bất biến source DB tức thời

Sau khi tất cả tasks kết thúc và DB transaction đã commit/rollback:

~~~text
3 COMMITTED outcomes từ tám distinct commands
3 reservation rows
3 outbox rows có unique (tenant, requestId, eventType)
0 outbox rows cho 5 BUSINESS_REJECTED commands
stock final=0
sum(reserved)=3
~~~

Cross-check phải dùng **tập requestId**, không chỉ count:

~~~sql
SELECT request_id
FROM reservation_outbox
WHERE tenant_id = :tenant
  AND event_type = 'ReservationCreated';
~~~

So sánh tập IDs này với tập requestIds của ba COMMITTED outcomes. Nếu count=3 nhưng có event cho một task bị từ chối và thiếu event cho task thành công, phép đếm đơn thuần sẽ bỏ sót bug.

### 19.4. Bất biến consumer sau khi đạt checkpoint

Consumer có thể:

- Nhận **cùng eventId** nhiều lần khi broker redeliver.
- Chạy trong một consumer group với partition ordering riêng.
- Ghi projection/inbox trong transaction DB riêng.
- Commit Kafka offset sau khi DB transaction hoàn tất theo policy.

Mong đợi ở consumer:

~~~text
unique reservation events đã được áp dụng = 3
unique inbox (consumerName, eventId) records = 3
projection rows cho đúng 3 reservationIds
không có projection cho 5 rejected requestIds
redelivery không gây extra business side effects
~~~

**Không assert số Kafka records trên topic luôn bằng đúng 3** nếu publisher có at-least-once retries và broker có thể chứa duplicate; điều quan trọng là **eventId ổn định và consumer idempotency**. Nếu contract yêu cầu broker-level exactly-once, phải cấu hình/test producer transaction, partitions, consumer read isolation và giới hạn bảo đảm riêng.

### 19.5. JUnit polling theo trạng thái thực

Nếu dự án có **Awaitility** và test consumer DB đã được cấu hình:

~~~java
// Đoạn minh họa trong suite có Kafka/Testcontainers,
// inboxRepository và projectionRepository thật.
Set<UUID> expectedReservationIds =
    committedResults.stream()
        .map(AttemptResult::reservationId)
        .collect(Collectors.toSet());

org.awaitility.Awaitility.await()
    .atMost(Duration.ofSeconds(20))
    .pollInterval(Duration.ofMillis(100))
    .untilAsserted(() -> {
        Set<UUID> actualIds =
            projectionRepository.reservationIdsForTenant(tenant);
        assertEquals(expectedReservationIds, actualIds);
        assertEquals(
            expectedReservationIds.size(),
            inboxRepository.distinctAppliedForTenant(tenant)
        );
    });
~~~

Đoạn trên **không nằm trong class ReservationConcurrencyIT nền tảng** vì repository/consumer chưa được khai báo ở các mục trước; nó minh họa extension khi triển khai Kafka thật. **Không** dùng một mock repository trả count=3 rồi tự nhận đã kiểm thử eventual processing.

### 19.6. Polling qua được một lần không chứng minh không có duplicate về sau

Giả sử consumer đã áp dụng ba events, nhưng một publisher còn **in-flight retries**. Test đạt expected set lúc t, rồi vài giây sau duplicate được gửi. Nếu inbox có unique constraint và transactional dedup, duplicate không tạo thêm side effect. Để chứng minh behavior này:

1. Gửi lại cùng eventId có kiểm soát.
2. Đợi consumer processing checkpoint (offset/ack/inbox update).
3. Assert projection và ledgers không đổi.
4. Kiểm tra đã thực sự thử duplicate, không phải duplicate chưa bao giờ được consumer đọc.

Một assertion “không thấy thêm row trong 200 ms” yếu hơn một **dedup constraint + replay integration test**.

### 19.7. Testcontainers nào cần cho trường hợp này?

Một suite có thể dùng **PostgreSQLContainer** cho source, PostgreSQL container/DB riêng cho consumer và **KafkaContainer/ConfluentKafkaContainer** phù hợp thư viện Testcontainers/versions của dự án. Spring TestContext và dynamic properties cần định tuyến producer, consumer và migrations đúng database.

Không đưa Kafka vào mọi test nếu bài chỉ kiểm tra guarded SQL update. Nhưng **khi kết luận về consumer idempotency**, phải chạy broker/consumer thật; một JUnit unit test của phương thức deserialize không đủ.

## 20. Những tài nguyên khác: file upload, cache, HTTP và leases

### 20.1. Hai uploads cùng dùng một object key

Một file API có thể có hai concurrent tasks dùng cùng uploadId:

~~~text
Task A: PUT object bytes-A
Task B: PUT object bytes-B
Task A: DB status READY, checksum-A
Task B: DB status READY, checksum-B hoặc bị từ chối
~~~

Nếu key được phép overwrite, DB có thể báo checksum-A nhưng object storage đang chứa bytes-B. Per-task HTTP 201 không chứng minh nội dung cuối đúng. Cần:

- Idempotency/unique upload session key và **attempt/generation** phù hợp.
- Không cho hai writers cùng quyền ghi đè một key của business operation.
- Cross-check **DB metadata + GET bytes thật + SHA-256**.
- Cleanup biết phân biệt READY với failed/incomplete operations.
- Reconciliation cho **late PUT** sau cleanup/delete.

Một upload đã ABORTED trong DB nhưng PUT cũ đến muộn có thể tạo orphan. Lease fencing của PostgreSQL **không tự hủy** network PutObject đã bắt đầu. Khi đó cần inventory/lifecycle reconciliation, không khẳng định “DELETE ACK nghĩa là object sẽ không xuất hiện nữa”.

### 20.2. Redis cache không nhất thiết là source of truth

Hai tasks cùng invalidate/update cache có thể tạo stale reads dù PostgreSQL stock đúng. Nếu Redis chỉ là cache:

- Bất biến business authoritative ở PostgreSQL.
- Cache có thể nhất thời stale theo consistency contract.
- Sau invalidation/refresh checkpoint, cache phải phản ánh version phù hợp.
- Không dùng cache read timeout như “key chắc chắn không tồn tại”.

Nếu Redis là distributed lock/rate limiter, tính đúng phải xét **TTL, lease extension, fencing, idempotency và failure policy**. Một Redis lock hết hạn không đồng nghĩa worker cũ đã dừng và không thể cập nhật DB.

### 20.3. Hai HTTP charges và unknown outcome

Giả sử hai tasks cùng paymentId, caller bị timeout sau khi payment gateway đã commit. Cả hai client-observed results có thể là TIMEOUT, trong khi provider DB chỉ có **một charge** nhờ idempotency. Bằng chứng phải gồm:

| Lớp | Cần thu thập |
|---|---|
| Mỗi HTTP attempt | requestId/paymentId, status hoặc transport failure, duration |
| Provider side effects | Charge rows theo paymentId, số tiền/tenant |
| Local operation state | PENDING/CONFIRMED/UNKNOWN/DECLINED |
| Reconciliation | Status lookup đã chạy và chuyển state chính xác |
| Bất biến cuối | Không double charge; tổng tiền khớp business intent |

**Không** phân loại SocketTimeoutException thành PAYMENT_DECLINED. Nếu remote đã commit và response thất lạc, kết quả là **UNKNOWN từ góc nhìn caller** cho đến khi query/reconcile.

### 20.4. Worker queues và lease ownership

Với job queue có nhiều workers, mỗi task nên ghi:

~~~text
jobId
workerId
leaseGeneration
startedAt
outcome=COMPLETED/RETRIED/REJECTED/FAILED
finalSideEffectId
~~~

Bất biến cuối có thể gồm **mỗi job có một terminal business effect**, dù có nhiều execution attempts. Dùng conditional updates dựa trên owner+generation, dedup key cho external side effects và lease reclaim có điều kiện. Không gộp **attempt count** với **unique processed job count**.

### 20.5. Khái niệm “final” phụ thuộc vào workflow boundary

| Workflow | Khi nào có thể chụp final snapshot có ý nghĩa? |
|---|---|
| Synchronous JDBC command | Sau tất cả Future hoàn tất/transactions kết thúc |
| HTTP API có background task | Sau task/operation terminal state hoặc checkpoint |
| Transactional outbox → Kafka | Source DB ngay sau commit; consumer projection sau progress signal |
| Redis cache update | Sau invalidation/refresh policy đạt trạng thái được định nghĩa |
| Multipart file upload | Sau Complete/Abort và cleanup/reconciliation theo contract |
| Saga/payment | Sau trạng thái terminal hoặc ghi rõ UNKNOWN/in-flight, không ép “done” |

Một lỗi kiểm thử phổ biến là lấy **kết quả trả về ở ranh giới A** rồi assert final invariant của **ranh giới B** trước khi B được phép bắt kịp theo contract.

## 21. Test matrix: mỗi failure scenario cần hai kiểu kiểm chứng

### 21.1. Bảng thiết kế trước khi viết thêm code

| Scenario | Per-task outcomes | Final DB/system invariant | Điều không được kết luận |
|---|---|---|---|
| 8 IDs khác, stock=3, qty=1 | 3 COMMITTED, 5 BUSINESS_REJECTED | 3 rows, stock=0, sum qty=3 | Không đoán task nào thắng |
| 8 IDs khác, stock=0 | 8 BUSINESS_REJECTED | 0 rows, stock=0 | Không coi mọi 409 là lỗi hạ tầng |
| 8 calls cùng ID/payload | 1 COMMITTED, 7 REPLAY | 1 row, stock=2 | Không đếm 8 HTTP successes thành 8 operations |
| Cùng ID nhưng payload khác | 1 COMMITTED, 1 CONFLICT | 1 row, không decrement lần hai | Không overwrite receipt cũ |
| 2 requests tranh 1 unit | 1 COMMITTED, 1 REJECTED | 1 row, stock=0 | Không assert A luôn thắng |
| Validation sai | N invalid/rejected rõ ràng | Không row, không stock write | Không gọi dependency nếu policy không yêu cầu |
| JDBC pool exhausted | Một số tasks CAPACITY/UNEXPECTED | Không có partial commit do lỗi mới | Không đổi pool timeout thành thiếu stock |
| Database lock timeout | Concurrency failure cụ thể | Commit/rollback theo transaction | Không giả zero update khi SQL không trả thành công |
| Serialization failure | Retryable error theo policy | Bất biến sau attempts/retries | Không coi transaction bị abort là business 409 |
| Future timeout/cancel | TIMED_OUT/CANCELLED | Chưa thể khẳng định final nếu writers còn chạy | Không xem interrupt như rollback |
| Response mất sau DB commit | Client TIMEOUT, server COMMITTED | Một reservation, replay ra receipt cũ | Không tạo requestId mới |
| Outbox publish retry | Source COMMITTED, publisher có retries | Một durable event intent, consumer dedup | Không assert Kafka topic chỉ có một record |
| Kafka consumer lag | API COMMITTED, consumer PENDING | Projection đạt expected IDs sau checkpoint | Không assert projection tức thì |
| Upload PUT muộn sau DELETE | API có thể FAILED/TIMEOUT | Object orphan cần reconciliation | Không khẳng định DELETE ACK dọn vĩnh viễn |
| Tenant isolation | Mỗi task gắn tenant | Conservation và rows theo tenant/SKU | Không chỉ assert tổng toàn database |

### 21.2. Thiết kế assertion cho failed tasks

Nếu một task trả UNEXPECTED_FAILURE, cần giữ:

~~~text
requestId
operationId / tenant / sku (test-safe)
exception class
root cause (internal only)
elapsed time
transaction/commit outcome (nếu xác minh được)
thread/worker info theo phạm vi logs
~~~

Không đưa full stack trace vào một String rồi tiếp tục assert stock=0; hãy **fail test có thông điệp kèm requestId và cause**. Kết quả của mọi Future phải xuất hiện trong report, kể cả những task ở giữa danh sách đã timeout.

### 21.3. Một test phải định nghĩa kết quả “mong đợi” theo failure policy

Ví dụ nếu service được phép tự retry serialization errors tối đa hai lần, per-task contract có thể là:

~~~text
One business command:
  attempt 1: serialization failure
  attempt 2: serialization failure
  attempt 3: COMMITTED

User-visible outcome: COMMITTED
Attempt count: 3
Business operation count: 1
~~~

Đếm ba attempts thành ba operations sai; ngược lại bỏ hết attempts cũng che dấu sự cố contention. Test có thể thu thập **một result cuối cho command** cùng một danh sách **attempt-level diagnostics**.

Một số errors như deadlock có thể được tự retry nếu policy cho phép, nhưng **không retry raw JDBC transaction có side effects ngoài database** khi không có idempotency/compensation.

## 22. Những anti-pattern khiến test song song PASS giả hoặc flaky

### 22.1. Bỏ qua Future exceptions

~~~java
for (int i = 0; i < 8; i++) {
    executor.submit(() -> operation());
}
executor.shutdown();
assertEquals(0, availableStock());
~~~

Sai vì không đợi tasks kết thúc và không gọi Future.get. Một lỗi SQL bất kỳ có thể bị cất trong Future mà main thread không biết.

### 22.2. Dùng Thread.sleep thay barrier

~~~java
startTasks();
Thread.sleep(150);
assertEquals(3, storedRows().size());
~~~

Sai vì **150 ms không đồng nghĩa tất cả tasks đã bắt đầu, kết thúc, commit hoặc được consumer xử lý**. Chạy trên laptop nhanh thì PASS, CI chậm có thể FAIL. Dùng Future.get/awaitTermination cho sync work; dùng progress/terminal state và polling deadline cho async work.

### 22.3. Dùng ArrayList chung mà không đồng bộ

~~~java
List<AttemptResult> shared = new ArrayList<>();
for (UUID id : ids) {
    executor.submit(() -> {
        shared.add(observeReservation(id, 1));
    });
}
~~~

ArrayList không thread-safe; concurrent appends có thể mất dữ liệu, gây corrupt structure hoặc visible state sai. Bài chọn **mỗi task trả AttemptResult qua Future, main thread tự append** nên không cần đồng bộ list. Nếu thật sự muốn concurrent collector, dùng ConcurrentLinkedQueue hoặc một concurrent collection phù hợp và vẫn đợi tất cả tasks trước khi đọc.

### 22.4. Khẳng định số response 201 bằng số DB rows một cách máy móc

Với idempotent replay, nhiều requests có thể đều trả success/receipt, nhưng chỉ **một row** được tạo. Cần biết contract trả 200/201 ra sao, và phân biệt **newly committed** với **replayed result**.

### 22.5. Bắt mọi exception rồi báo business rejection

~~~java
try {
    service.reserve(...);
    return "SUCCESS";
} catch (Exception any) {
    return "OUT_OF_STOCK";
}
~~~

Sai vì connection timeout, SQL bug và NullPointerException cũng bị tính là hết hàng. Kiểm thử có thể cho ra con số 3/5 đúng tình cờ nhưng đã **bỏ qua outage**. Chỉ catch exception nghiệp vụ đã định nghĩa; mọi loại khác thành **UNEXPECTED_FAILURE** làm test FAIL.

### 22.6. Assert trong worker nhưng không propagate về JUnit

~~~java
executor.submit(() -> {
    assertEquals(201, sendRequest().status());
});
// JUnit method kết thúc, Future chưa được get.
~~~

AssertionError xảy ra ở worker có thể bị giữ trong Future. Test harness phải gọi get và propagate/collect lỗi cho main JUnit thread. **assertAll** trên main thread sau khi thu thập đủ results có thể cho diagnostic tốt hơn.

### 22.7. Gắn @Transactional lên test và nghĩ nó bao trùm workers

Test-managed transaction được bind với thread của test. Tasks trong ExecutorService hoặc HTTP handler trên server thread không tự tham gia transaction đó; seed chưa commit có thể không nhìn thấy. Rollback cuối test cũng không rollback commit ở worker thread. Dùng fixture được commit và cleanup có chủ đích.

### 22.8. Đếm row toàn database

~~~sql
SELECT count(*) FROM reservations;
~~~

Nếu test A và B chạy song song trên cùng PostgreSQL, số row của B khiến A thấy count sai. Query phải lọc theo **tenant/testRunId/SKU/requestIds**. Không dùng TRUNCATE toàn database làm teardown khi parallel tests khác cũng sở hữu fixtures.

### 22.9. Tăng worker count vô hạn để “kiểm thử căng hơn”

Nếu pool N=1000 trong CI 2 vCPU, test phần lớn đang thử **thread scheduling, connection acquisition và CI quota**, không còn chỉ kiểm tra race của guarded UPDATE. Tách **concurrency correctness suite** với N nhỏ có barrier khỏi **load/saturation suite** có capacity targets và hạ tầng riêng.

### 22.10. Nhìn trạng thái cuối mà không kiểm tra tiến trình

Với Kafka/outbox, hiện projection count=3 không chứng minh worker đã xử lý đúng ba events nếu state đó có thể là fixture cũ. Cần:

- Test namespace riêng.
- IDs mới sinh.
- Consumer progress/offset/checkpoint.
- Cross-check expected event IDs và projection IDs.
- Kiểm tra duplicate/replay nếu contract là idempotent.

### 22.11. Dựa vào số task hoàn tất thay vì thành công thật

~~~java
assertTrue(future.isDone());
~~~

Chỉ chứng minh Future đã complete/cancel, không biết kết quả. Cần **get()** (hoặc CompletionStage handle/whenComplete với evidence), rồi phân loại business outcome và unexpected failures.

### 22.12. Giữ fixture cũ khi một lần test timeout

Khi batch đã timeout nhưng workers chưa dừng, main thread xóa fixtures hoặc test khác dùng lại tenant/SKU cũ có thể tạo lỗi đè chéo. Phải có **ownership**, terminal worker signal và cleanup an toàn. Nếu không thể bảo đảm shutdown, đánh dấu suite fail/inconclusive và cô lập/teardown cả test resource thay vì giả trạng thái ổn định.

## 23. Quan sát kết quả từng tác vụ để chẩn đoán CI

### 23.1. In bảng diagnostic nhỏ nhưng đầy đủ

Ví dụ báo cáo một batch:

~~~text
TestRun=reservation-concurrency-12
tenant=tenant-it-...
sku=sku-it-...
initialStock=3
submitted=8
readyAtBarrier=8
finished=8

requestId  outcome            elapsedMs  reservationId  cause
K1         COMMITTED          64         R1             -
K2         BUSINESS_REJECTED  72         -              StockUnavailable
K3         BUSINESS_REJECTED  76         -              StockUnavailable
K4         COMMITTED          61         R4             -
K5         BUSINESS_REJECTED  74         -              StockUnavailable
K6         COMMITTED          66         R6             -
K7         BUSINESS_REJECTED  80         -              StockUnavailable
K8         BUSINESS_REJECTED  82         -              StockUnavailable

DB available=0
DB reservationCount=3
DB reservedQty=3
successfulIds={K1,K4,K6}
persistedIds={K1,K4,K6}
~~~

Khi fail, report nên hiển thị **toàn bộ N results** cho batch nhỏ chứ không chỉ lỗi đầu tiên. Nếu có hàng nghìn tasks ở load test, tổng hợp thống kê và giữ **samples/correlation IDs** để không làm JUnit report khổng lồ.

### 23.2. Metrics nào hỗ trợ phân biệt liveness và resource saturation?

| Metric | Giúp xác định |
|---|---|
| tasks_submitted / tasks_started / tasks_completed | Có tasks nào nằm queue, chưa bắt đầu hoặc bị mất? |
| task_outcome_total{outcome} | Business success/rejection khác infrastructure failure |
| task_duration_seconds | Latency distribution, slow operations |
| executor_active / queue_size / rejected_total | Thread pool starvation/capacity |
| hikaricp_active / pending / idle | JDBC pool saturation |
| database_lock_wait_seconds | Lock contention, transaction kéo dài |
| transactions_committed / rolled_back | DB outcome, đối chiếu business receipts |
| idempotency_replays_total | Một operation được gọi lại nhiều lần |
| outbox_pending / consumer_lag | Async workflow chưa đạt checkpoint |
| retry_attempts_total{cause} | Retry storm/concurrency retry amplification |
| orphaned_operations_total | Operations còn UNKNOWN, chưa reconciliation |

Metrics có thể mang nhãn **low-cardinality** như outcome, dependency, route, không dùng raw UUID/tenantId làm Prometheus labels. IDs chỉ nằm trong structured logs/traces được kiểm soát quyền.

### 23.3. Vấn đề bảo mật trong báo cáo test

Không ghi full JWT, database password, raw HTTP Authorization, customer PII, file contents hoặc payment data vào assertion error. Dùng **requestId giả** và **tenant test**; nếu test chạy trên môi trường staging có dữ liệu thật, phải redaction và retention phù hợp. Không bật logging mọi SQL parameter để tìm race khi các parameters có thể chứa bí mật.

### 23.4. Một log chỉ có DONE không đủ

~~~text
worker=pool-4-thread-1 done
worker=pool-4-thread-2 done
~~~

DONE có thể nghĩa là worker kết thúc do exception hoặc business rejection. Cần outcome structured và link tới **requestId**, **transaction/receipt ID**. Khi có timeout, ghi rõ observed outcome và cách truy vấn authoritative state thay vì ghi “failed” một cách mơ hồ.

### 23.5. Dùng exception cause để điều tra đúng tầng

Nếu một task có:

~~~text
outcome=UNEXPECTED_FAILURE
cause=CannotGetJdbcConnectionException
~~~

thì test cần phân tích **pool/database availability**, không sửa assert expected rejects từ 5 thành 6. Nếu là unique conflict do hai requests cùng ID, đó có thể là **replay** nếu payload giống; nếu khác, là **idempotency conflict**. Cùng một số lượng results nhưng nguyên nhân khác nhau cần verdict khác nhau.

### 23.6. Trace theo request/operation ID qua nhiều thành phần

Một business intent có thể có:

~~~text
requestId=K
  → API HTTP attempt A, status=201
  → ReservationService transaction commit R
  → Outbox event E
  → Kafka records E (có thể nhiều copies)
  → Consumer inbox (consumerName, E)
  → Projection reservation R
~~~

Trong bài kiểm tra đồng thời, các IDs này cho phép phát hiện **Task X nhận receipt của Y**, một outbox event không khớp reservation, hoặc consumer apply nhầm tenant. Nếu chỉ kiểm tra tổng counts ở mọi tầng, lỗi mapping có thể không bị phát hiện.

### 23.7. Khi test thất bại cần ghi seed/lịch thực thi

Nếu stress test dùng input ngẫu nhiên:

- Ghi **random seed**, N tasks, initial stock, requested quantities và unique IDs test-safe.
- Ghi runtime/config: JDBC pool size, isolation, PostgreSQL image/version, worker count.
- Ghi outcome của từng task và committed row IDs.
- Giữ thông tin checkpoint/barrier đã tới; không chỉ timestamps.
- Không tạo lại random seed mới khi reproduce rồi kết luận bug biến mất.

Nếu không thể tái hiện một race ngẫu nhiên, hãy chuyển nó thành **controlled interleaving test** như mục 14.

## 24. CI: tính ổn định của kiểm thử đồng thời là một phần của chất lượng

### 24.1. Tách correctness, integration và load tests

| Test group | Nhiệm vụ | Mức tài nguyên gợi ý |
|---|---|---|
| **Unit/domain** | Validate input, phân loại outcome, conservation helper | Nhỏ; không cần container |
| **PostgreSQL integration** | Unique, transaction, concurrent UPDATE, lock behavior | Testcontainers, 2–16 tasks có kiểm soát |
| **HTTP integration** | Mỗi request status/body/security + DB invariant | MockMvc hoặc RANDOM_PORT theo tầng cần chứng minh |
| **Messaging integration** | Outbox/consumer IDs, replay, eventual projection | PostgreSQL + Kafka Testcontainers |
| **Resource saturation** | Hikari/HTTP pool, bulkhead/queue rejection | Pool cấu hình riêng, không ảnh hưởng suite khác |
| **Stress/load** | Throughput, fairness, latency percentiles | Runner/hạ tầng chuyên biệt, đo thay vì assertion timing cứng |

**Không cố chạy N=1000 trong mọi commit** nếu mục tiêu là chứng minh guarded SQL đúng. Một suite nhỏ deterministic có giá trị cao hơn nhiều lần tăng threads mà thiếu logs và deadlines.

### 24.2. Testcontainers và container image

CI cần:

- Container runtime được phép và đủ CPU/RAM.
- PostgreSQL image pin với version phù hợp migration/driver.
- Dynamic mapped ports, không hardcode host port.
- Fixture isolation theo tenant/testRunId.
- Chạy đúng Flyway/Liquibase migrations thật.
- Cleanup owned rows và chờ workers dừng trước khi container teardown.
- Không dùng production database, Kafka topics hoặc credentials.

Nếu Docker runtime không có sẵn, **không thay PostgreSQL bằng mock rồi báo integration concurrency PASS**. Có thể đánh dấu suite không chạy vì môi trường, nhưng báo cáo phải phân biệt **NOT RUN** với **PASS**.

### 24.3. Gradle/JUnit test task

Cấu trúc ví dụ:

~~~text
src/test/java/
  ReservationDomainTest.java
  ReservationOutcomeClassifierTest.java

src/integrationTest/java/
  ReservationConcurrencyIT.java
  ReservationApiConcurrencyIT.java
  ReservationOutboxConcurrencyIT.java

src/main/resources/db/migration/
  V1__inventory_and_reservations.sql
~~~

Một lệnh minh họa:

~~~bash
./gradlew test integrationTest
~~~

**integrationTest không có sẵn trong mọi Gradle project**: phải cấu hình JVM Test Suite hoặc source set/task riêng, hoặc dùng task test theo cách build hiện có. Không bật ignoreFailures để che các lỗi ẩn trong worker Futures.

### 24.4. JUnit parallel execution và fixture ownership

JUnit Jupiter có thể chạy methods/classes song song nếu được cấu hình. Batch runner của bài đã tự tạo worker threads, nên nếu **nhiều JUnit methods** cùng chạy parallel:

- Tổng thread/connection count có thể vượt xa dự kiến.
- Các tests dùng chung static fixture, circuit state hoặc MockWebServer mode có thể can thiệp nhau.
- Container test class có thể bị đóng khi context lớp khác vẫn cache.
- Truncate shared tables có thể xóa dữ liệu của test khác.

Giải pháp: dùng **namespace riêng**, tắt parallel cho những tests chủ động điều khiển shared dependency modes, hoặc giới hạn số integration forks. Không xem việc tắt toàn bộ parallel testing là cách thay thế cô lập dữ liệu lâu dài.

### 24.5. Chạy lặp có giá trị khi có bằng chứng thất bại

Một race dễ chỉ xuất hiện 1/1000 lần. Khi cần chạy lặp:

~~~text
For each iteration:
  tạo tenant/SKU/requestIds mới
  seed/commit database state
  barrier-release concurrent batch
  collect all futures and verify termination
  assert per-task outcomes + DB invariants
  cleanup owned fixtures
  record iteration number + random seed
~~~

Không reuse stock sau vòng trước khi kỳ vọng stock ban đầu vẫn bằng 3; không bỏ qua exception trong một vòng rồi tiếp tục mà chỉ report kết quả vòng cuối. Nếu một vòng fail, lưu diagnostic của vòng đó để tái hiện có kiểm soát.

### 24.6. Không đưa một ngưỡng hiệu năng cứng vào correctness test

Một assertion như “8 calls phải xong trong 100 ms” dễ bị CI CPU contention, cold classloading, PostgreSQL autovacuum và container startup ảnh hưởng. Dùng **timeout vừa đủ phát hiện hang** trong correctness suite, và đo P50/P95/P99/throughput trong performance suite trên hạ tầng đại diện.

Nếu timeout là **phần của business contract** (ví dụ API deadline 2 giây), cần test deadline theo đúng contract và báo failure, nhưng tránh suy luận mọi lần vượt deadline đều do business logic race.

## 25. Bài tập thực hành

### Bài tập A — Phân biệt per-task outcome và final state

Given stock=3 và tám requests với IDs khác nhau, mỗi request quantity=1.

~~~gherkin
Given inventory_stock.available = 3
And there are no reservation rows for this tenant
When 8 distinct reservation commands run concurrently
Then exactly 3 commands are newly COMMITTED
And exactly 5 commands are BUSINESS_REJECTED
And no command is TIMED_OUT or UNEXPECTED_FAILURE
And inventory_stock.available = 0
And totalReservedQuantity = 3
And committedRequestIds = persistedRequestIds
~~~

**Yêu cầu:** Viết JUnit test bằng PostgreSQL Testcontainers, dùng barrier, thu đủ tám Future results, không assert một UUID cụ thể phải thắng. Nếu test chỉ kiểm tra available=0, hãy mô tả ít nhất ba bug bị bỏ sót.

**Tiêu chí đạt:** Không một task nào “biến mất” khỏi outcome list; đối chiếu được từng committed requestId với đúng reservationId và quantity.

### Bài tập B — Future kết thúc nhưng không thành công

Cho năm tasks:

~~~text
T1 COMMITTED
T2 BUSINESS_REJECTED
T3 SQLException
T4 RuntimeException
T5 CANCELLED
~~~

Một developer chỉ kiểm tra cả năm Future.isDone()==true và cho test PASS.

Hãy viết hàm tổng hợp outcomes:

1. Dùng Future.get có deadline.
2. Bắt ExecutionException và giữ root cause.
3. Phân biệt CancellationException và TimeoutException.
4. Fail test vì T3/T4/T5 ngoài contract.
5. In bảng requestId/outcome/cause.
6. Không xóa fixture trước khi xác minh workers đã dừng.

**Tiêu chí đạt:** Không còn catch Exception rồi bỏ qua, và trạng thái cancel/timeout không bị gọi là business rejection.

### Bài tập C — Tái hiện lost update có kiểm soát

Given stock=1. Hai threads cùng đọc available=1, rồi mỗi thread UPDATE available về 0 bằng giá trị tính sẵn.

Hãy:

- Dùng **CountDownLatch bothRead** để cả hai đọc xong trước khi ghi.
- Thu kết quả từng thread: cả hai có thể trả true.
- Assert stock cuối bằng 0, nhưng số successes bằng 2 → phát hiện oversell.
- Thay code bằng UPDATE guarded WHERE available>=1.
- Chạy lại test để assert chỉ một success, một business rejection.
- Giải thích tại sao SELECT rồi UPDATE tách rời không đủ, và vì sao CHECK available>=0 không chặn lost update.

**Tiêu chí đạt:** Lỗi được phát hiện do per-task + invariant, không phải do tăng Thread.sleep hoặc tăng số threads ngẫu nhiên.

### Bài tập D — Idempotent replay không phải commit mới

Given stock=3. Tám requests cùng tenant, cùng requestId, cùng quantity=1.

Hãy:

1. Trả một receipt duy nhất với reservationId ổn định.
2. Đo đúng một transaction tạo reservation mới.
3. Phân loại bảy calls còn lại là IDEMPOTENT_REPLAY.
4. Assert DB có một row và stock còn 2.
5. Gửi lại cùng requestId nhưng quantity=2, assert conflict và không trừ stock thêm.
6. Nêu những trường payload khác ngoài quantity cần tính trong fingerprint ở hệ thống thật.

**Tiêu chí đạt:** Không suy “8 successes → 8 rows”. Phân biệt HTTP success, business operation mới và attempt count.

### Bài tập E — JDBC connection pool cạn

Cấu hình Hikari pool test-only có hai connections. Hai tasks giữ connections, task thứ ba cố lấy connection và timeout.

Hãy:

- Tách cấu hình pool nhỏ khỏi shared integration suite.
- Dùng latches để chắc chắn hai connections đã được giữ trước khi chạy task thứ ba.
- Thu outcome **CAPACITY_TIMEOUT/UNEXPECTED_FAILURE**, không đổi thành STOCK_NOT_AVAILABLE.
- Kiểm tra không có partial reservation row do operation chưa hoàn tất.
- Trong finally, giải phóng connections và chờ tasks dừng.
- Đọc Hikari active/pending metrics để chứng minh pool saturation.

**Tiêu chí đạt:** Test kiểm tra đúng năng lực tài nguyên, không làm các test khác mất kết nối.

### Bài tập F — Timeout sau DB commit

Một HTTP request có requestId=K đã commit reservation, nhưng client bị connection reset trước khi nhận response.

Hãy thiết kế:

~~~text
Client attempt #1:
  observed=TIMEOUT
  DB state: reservation K đã commit

Client attempt #2 (cùng key/payload):
  observed=SUCCESS/REPLAY
  DB state: vẫn đúng một reservation K
~~~

Yêu cầu có full HTTP server **RANDOM_PORT** và fault proxy/hook ở response path (không dùng MockMvc để giả kiểm tra TCP reset). Cross-check client outcome và committed DB outcome tách riêng. Giải thích vì sao tạo requestId mới khi retry có nguy cơ trừ hàng lần hai.

### Bài tập G — Tranh chấp lock

Một task A giữ PostgreSQL row lock trong transaction chưa commit; task B cố UPDATE cùng row, bị lock timeout.

Hãy:

- Bắt task B vào đúng điểm wait bằng hai transactions độc lập.
- Không đặt barrier ở điểm mà task B chỉ đến sau khi được lock.
- Quan sát PostgreSQL lock wait và timeout.
- Phân loại kết quả B là **concurrency/infrastructure failure**, không phải business rejection.
- Rollback/commit A trong finally và bảo đảm không leak connection.
- Đọc lại stock/reservations đúng scope tenant/SKU.

**Tiêu chí đạt:** Không cho cả hai tasks cùng trả success nếu chỉ còn một đơn vị hàng.

### Bài tập H — Hai tenants cùng SKU

Given:

~~~text
Tenant A / SKU-1 / initial 2
Tenant B / SKU-1 / initial 5
Tenant A sends 4 reservation commands
Tenant B sends 4 reservation commands
~~~

Hãy chạy đồng thời tám requests qua API đã xác thực tenant. Mục tiêu:

- A có 2 COMMITTED, 2 BUSINESS_REJECTED; available A=0.
- B có 4 COMMITTED, 0 BUSINESS_REJECTED; available B=1.
- Mỗi tenant có đúng rows và requestIds của chính mình.
- Không có SQL UPDATE hoặc SELECT thiếu tenant scope.
- Không dùng tổng reserved A+B để thay cho per-tenant invariants.

**Tiêu chí đạt:** Tách dữ liệu tenant bằng DB keys và assertions, không chỉ đổi chuỗi tenant trong HTTP header không đáng tin.

### Bài tập I — Kafka consumer chậm

Ba reservations đã commit và outbox có ba unique events; Kafka consumer mới xử lý một event khi API tasks hoàn thành.

Hãy:

1. Assert source DB và outbox ngay sau transaction.
2. Không assert projection phải ngay lập tức bằng 3 nếu contract eventual consistency.
3. Đợi consumer progress/checkpoint với deadline và polling.
4. Đối chiếu tập reservationIds trong projection với tập committed receipts.
5. Gửi lại cùng eventId, assert inbox dedup và không tạo side effect thứ hai.
6. Giải thích vì sao số Kafka records có thể lớn hơn số unique business operations.

**Tiêu chí đạt:** Không dùng Thread.sleep ngắn để kết luận consumer đã hoặc chưa xử lý.

### Bài tập J — Upload dở dang và object orphan

Hai tasks dùng cùng uploadId, một bị timeout trong khi storage PutObject đã được chấp nhận. Cleanup xóa object, nhưng PUT cũ hoàn tất muộn và object xuất hiện trở lại.

Hãy:

- Phân biệt **client-observed timeout** và **object-store committed bytes**.
- Không cho hai writers đồng thời ghi đè cùng object key nếu contract không hỗ trợ.
- Dùng generation/lease/idempotency session phù hợp.
- Assert DB READY/ABORTED state và object bytes/checksum ở storage thật.
- Thiết kế reconciliation cho ABORTED rows có late PUT.
- Nêu giới hạn của một lần DeleteObject ACK.

### Bài tập K — Stress test có thể tái hiện

Lập nhiều vòng, mỗi vòng:

~~~text
randomSeed = fixed or logged
initialStock = random 0..10
numberOfCommands = random 1..16
quantity = 1 per distinct command
~~~

Với mọi vòng **không có unexpected failures/timeouts**, kỳ vọng:

\[
committed=\min(initialStock,numberOfCommands)
\]

\[
rejected=numberOfCommands-committed
\]

\[
available=initialStock-committed
\]

Hãy ghi seed, kết quả từng task, số row và version. Cleanup mỗi fixture trước vòng tiếp theo, không đè lên dữ liệu vòng trước. Khi một vòng fail, lưu data để tạo controlled interleaving test riêng.

### Bài tập L — Review một test đang PASS giả

Đoạn code review:

~~~java
@Test
void passesButMayBeWrong() throws Exception {
    for (int i = 0; i < 8; i++) {
        pool.submit(() -> api.reserve(...));
    }
    Thread.sleep(200);
    assertTrue(stock() >= 0);
}
~~~

Hãy chỉ ra **tất cả** những vấn đề:

- Không chờ start/finish.
- Không kiểm tra Future exceptions.
- Không có requestId để correlate.
- Sleep không phải synchronization.
- Không đếm committed vs rejected.
- Không kiểm tra số reservation rows/tổng quantity.
- Không so tập success IDs với persisted IDs.
- Không đảm bảo shutdown/cleanup.
- Có thể đang test Hikari pool exhaustion thay vì race.
- Không có fixture namespace hoặc tenant isolation.

**Tiêu chí đạt:** Viết lại test có barrier, outcome collector, deadline, executor termination, per-task classification và DB invariants. Không chỉ sửa sleep từ 200 thành 2000 ms.

## 26. Checklist review: từng tác vụ và bất biến cuối cùng

### 26.1. Định nghĩa yêu cầu trước khi chạy đồng thời

- [ ] Có **danh sách task/request IDs** độc lập hoặc cố ý trùng để kiểm tra idempotency.
- [ ] Mỗi task có tenant, SKU/resource key, quantity và identity rõ.
- [ ] Có bảng contract phân biệt **COMMITTED**, **BUSINESS_REJECTED**, **IDEMPOTENT_REPLAY**, **UNEXPECTED_FAILURE**, **TIMED_OUT**, **CANCELLED**.
- [ ] Số expected success/rejection được tính từ business state ban đầu, không đoán từ scheduling.
- [ ] Không khẳng định task A phải thắng khi nghiệp vụ không yêu cầu FIFO.
- [ ] Test phân biệt business operation mới với HTTP attempt và retry attempt.
- [ ] Đã xác định source of truth và các hệ thống downstream cần checkpoint.

### 26.2. Thu thập toàn bộ kết quả

- [ ] Mỗi submit trả Future/CompletionStage được **giữ và theo dõi**.
- [ ] Không bỏ exception trong workers; dùng Future.get/handle để chuyển về test thread.
- [ ] Có **requestId** trong từng result, cả success và failure.
- [ ] Có duration/diagnostic cause an toàn để điều tra failures.
- [ ] Không catch mọi Exception rồi đổi thành expected business rejection.
- [ ] Không chỉ kiểm tra Future.isDone; kết quả có thể là exception/cancel.
- [ ] Có **start barrier** để biết bao nhiêu workers thật sự đạt điểm xuất phát.
- [ ] Barrier không đợi N tasks trên executor chỉ có ít hơn N workers.
- [ ] Có **deadline tổng** và timeout hữu hạn cho Futures, không chờ vô hạn.
- [ ] Timeout/cancel được ghi nhận **không chắc kết quả**, không tự kết luận rollback.
- [ ] Có chính sách khi worker không dừng; không assert final state như đã ổn định.
- [ ] Không dùng shared non-thread-safe ArrayList để workers cùng append.
- [ ] Kết quả thu thập không bỏ sót bất kỳ submitted task nào.

### 26.3. Bất biến database và cross-check

- [ ] PostgreSQL schema/test migration thật tạo unique key và CHECK constraints phù hợp.
- [ ] Guarded SQL UPDATE bảo vệ stock không âm và tránh lost update.
- [ ] Reservation insert và stock update dùng cùng **local DB transaction**.
- [ ] Transaction rollback không để lại reservation row mồ côi.
- [ ] Per-task outcomes không có unexpected DB/transport failures ẩn.
- [ ] Có readback **stock cuối, reservation rows, sum quantity, version** theo test tenant/SKU.
- [ ] Conservation equation có xét các nghiệp vụ khác (restock/cancel) nếu chúng hiện diện.
- [ ] Tập **successful requestIds** bằng đúng tập **persisted requestIds**.
- [ ] ReservationId/quantity của từng success khớp với row có cùng requestId.
- [ ] Không có row từ task BUSINESS_REJECTED nếu contract từ chối không ghi reservation.
- [ ] Với repeated requestId, có đúng một new commit và các replay không decrement thêm.
- [ ] Cùng requestId nhưng payload khác bị conflict, không ghi đè receipt.
- [ ] Không dùng tổng count toàn DB hoặc tổng tất cả SKUs/tenants để thay per-key assertions.
- [ ] Kiểm tra uniqueness/idempotency tại DB, không chỉ dùng synchronized local.

### 26.4. Concurrency/transaction/resource correctness

- [ ] JUnit test thread không mặc định @Transactional bao cả worker transactions.
- [ ] Fixture được commit trước khi threads/HTTP workers bắt đầu.
- [ ] Service thực sự được gọi qua Spring proxy, @Transactional không bị self-invocation bỏ qua.
- [ ] Các controlled interleavings không tự tạo deadlock do barrier đặt sau lock.
- [ ] Có test last-stock contention hoặc lost-update negative demonstration nếu thích hợp.
- [ ] Lock/serialization/pool errors không bị map thành STOCK_NOT_AVAILABLE.
- [ ] Executor shutdown/termination và release connections/permits có finally.
- [ ] Không chạy cleanup khi worker vẫn có thể insert/commit vào fixture.
- [ ] Có timeout và resource budgets phù hợp CI, không hardcode một SLA 100 ms cho mọi môi trường.
- [ ] Tách concurrency correctness test khỏi load/pool saturation test.
- [ ] Không đánh đồng sequential test PASS với mọi interleavings đều an toàn.

### 26.5. HTTP, messaging và những side effects ngoài database

- [ ] Nếu test HTTP, từng response có status, errorCode, requestId và receipt ID được ghi nhận.
- [ ] HTTP 409 business khác HTTP 503/504 dependency/transport failure.
- [ ] Mỗi HTTP success/rejection được cross-check với DB state.
- [ ] MockMvc được nhận diện là mock ingress; test socket thật dùng RANDOM_PORT/proxy khi cần.
- [ ] jwt() trong spring-security-test không bị coi là đã kiểm tra chữ ký JWT thật.
- [ ] Nếu dùng outbox, source reservation và event intent cùng local commit.
- [ ] Nếu dùng Kafka, test chờ **consumer progress/checkpoint** chứ không sleep rồi đoán.
- [ ] Kafka unique eventId và consumer inbox/dedup được kiểm tra khi có retries/redelivery.
- [ ] Không đòi số Kafka records bằng số unique business intents dưới at-least-once semantics.
- [ ] Với HTTP/payment timeout sau gửi request, giữ client outcome riêng với server committed outcome.
- [ ] Với file upload hoặc distributed leases, không xem DB fencing là phép hủy PUT/DELETE ngoài hệ.
- [ ] Có reconciliation hoặc terminal-operation lookup cho unknown outcomes.

### 26.6. CI, cô lập fixture và báo cáo

- [ ] Mỗi test dùng tenant/SKU/requestIds được sinh riêng, cleanup theo ownership.
- [ ] Không TRUNCATE shared tables khi test classes chạy parallel.
- [ ] Spring TestContext cache và Testcontainers lifecycle không để DataSource trỏ tới container đã stop.
- [ ] Gradle/JUnit task có cấu hình thực sự chạy integration tests.
- [ ] CI runner có Docker/container runtime; không báo PASS khi suite chưa được chạy.
- [ ] Log/assertion report liệt kê tất cả outcomes của batch nhỏ và root failure types.
- [ ] Random seeds/iterations được ghi để có thể reproduce.
- [ ] Không in secrets, JWT, payment details hoặc PII vào JUnit report.
- [ ] Khi một task timeout/exception, test FAIL đúng lý do, không nới assertion để che bug.
- [ ] Sau PASS có thể mô tả chính xác **đường đi thực được kiểm tra** (service → JDBC → PostgreSQL, hoặc API → DB → Kafka/consumer), không tuyên bố đã chứng minh mọi race.

**Ghi nhớ:** Một kiểm thử đồng thời đúng không hỏi duy nhất **“database cuối còn bao nhiêu?”** mà phải hỏi đồng thời **“mỗi tác vụ đã trả gì, có ngoại lệ nào bị giấu, công việc đã thực sự kết thúc chưa, và tất cả kết quả đó có khớp với những gì đã commit không?”**. Với **JUnit, Spring TestContext và PostgreSQL Testcontainers**, dùng **barrier có timeout, Future outcome collector, unique/idempotency constraints, transaction + guarded UPDATE và readback theo requestId** để chứng minh cả **per-task behavior** lẫn **final invariants**. Với Kafka, HTTP, cache hoặc object storage, xác định rõ **commit boundary, unknown outcome và checkpoint bất đồng bộ** trước khi kết luận hệ thống ở trạng thái cuối. Giữ fixture cô lập và báo đúng phạm vi bằng chứng để bộ kiểm thử ổn định trong CI.
