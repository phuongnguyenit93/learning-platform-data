# Rủi ro giữ giao dịch dữ liệu hoặc khóa lâu trong lúc chờ HTTP

> **Chương:** Thiết kế tầng tích hợp  
> **Module:** `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` — Thiết kế HTTP client tin cậy cho ứng dụng tích hợp dịch vụ, từ URI, header, phương thức và phản hồi đến xác thực, timeout, retry và quản lý kết nối. Thực hành JDK HttpClient, Spring RestClient/WebClient, xử lý lỗi, quan sát và kiểm thử các tình huống mạng bất thường.  
> **Trọng tâm:** Xác định và giảm rủi ro khi ứng dụng giữ giao dịch cơ sở dữ liệu (DB transaction), JDBC connection, row lock hoặc distributed lock trong thời gian chờ một HTTP service bên ngoài. Các ví dụ tham chiếu Java 17+, Spring/JPA, JDBC, Spring RestClient và WebClient. Chi tiết hành vi phụ thuộc ORM, transaction manager, database engine và provider API; các đoạn code cần được thích nghi với stack thực tế.

## 1. Tình huống điển hình: đối tác chậm khiến database nghẽn

Một hệ thống xử lý đơn hàng có yêu cầu đơn giản: cập nhật trạng thái đơn, gọi Inventory API để giữ hàng, rồi ghi nhận kết quả. Developer viết:

```java
@Transactional
public void confirmOrder(String orderId) {
    Order order = orderRepository.findByIdForUpdate(orderId)
            .orElseThrow();

    order.markConfirming();
    InventoryHold hold = inventoryClient.reserve(order);

    order.markReserved(hold.reservationId());
    orderRepository.save(order);
}
```

Trong ví dụ, `findByIdForUpdate` là phương thức repository dùng **pessimistic row lock** theo cấu hình JPA/database; `inventoryClient.reserve` gọi HTTP tới service khác. Nếu Inventory API mất 20 giây mới trả response, giao dịch DB có thể giữ row lock và connection trong phần lớn khoảng thời gian này. Nếu 100 requests tương tự đến đồng thời, một lỗi chậm ở downstream có thể biến thành:

- Chờ lock kéo dài và xung đột giữa requests trên cùng dữ liệu.
- JDBC connection pool cạn, requests mới không thể chạy truy vấn.
- Transaction age tăng, transaction log/MVCC version retention lớn.
- Deadlock hoặc lock timeout ở các transaction khác.
- Application threads giữ JDBC resources và chờ network response.
- DB throughput tụt dù CPU database không cao.
- Người dùng thấy timeout, retry lặp lại làm nghẽn thêm.

**Vấn đề cốt lõi:** thời gian transaction bao gồm thời gian đợi **một hệ thống không thuộc giao dịch DB**. Không có bảo đảm Inventory API sẽ phản hồi nhanh, hoặc một DB rollback sẽ hủy side effect đã xảy ra ở Inventory.

### 1.1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt transaction boundary, connection lifetime, row/table locks, optimistic versioning và distributed lock.
2. Giải thích vì sao external HTTP call trong `@Transactional` có thể làm tăng lock contention, connection pool saturation, deadlocks và tail latency.
3. Hiểu giới hạn: **DB rollback không tự rollback HTTP side effects**, và HTTP timeout không chứng minh đối tác chưa xử lý.
4. Tách DB transaction ngắn khỏi outbound HTTP với đúng sequencing và kiểm soát race.
5. Lựa chọn optimistic locking, state machine, reservation/lease, transactional outbox, saga hoặc status reconciliation theo nghiệp vụ.
6. Viết code Spring JPA + RestClient/WebClient tránh gọi mạng trong transaction đang mở.
7. Phân biệt transaction của imperative thread-bound code với reactive transaction context; không dùng `@Transactional` và `@Async` theo giả định sai.
8. Cấu hình timeout, retries, circuit breaker, bulkhead, queue và concurrency để giảm thời gian chờ và số requests in-flight.
9. Thiết kế idempotency key, correlation/operation ID, compensation và recovery cho các kết quả HTTP không xác định.
10. Kiểm thử bằng delayed HTTP server, thread synchronization, DB integration và failure injection để chứng minh transaction/lock được giải phóng.

## 2. Ba tài nguyên dễ bị giữ lâu phải phân biệt

```mermaid
flowchart LR
    A["Caller / order workflow"] --> B["Spring @Transactional service"]
    B --> C["JPA persistence context"]
    C --> D["JDBC connection"]
    D --> E["Database transaction"]
    E --> F["Row/index/table locks<br/>theo truy vấn và isolation"]
    B --> G["HTTP client call"]
    G --> H["Network / proxy / provider"]
    H -. "Slow / timeout / retry" .-> B
```

Không phải tất cả tài nguyên đều luôn bị giữ ngay từ đầu method. Cần hiểu lifecycle thực:

| Khái niệm | Khi nào được giữ? | Hậu quả nếu chờ HTTP |
| --- | --- | --- |
| Logical Spring transaction | Theo `@Transactional` interceptor/transaction manager | Transaction scope dài; có thể giữ resource synchronization/state |
| JDBC connection | Thường khi connection được lấy/bắt đầu thao tác DB; một số pool/ORM cấp phát lười | Pool connection bận, các request khác phải chờ |
| Database row lock | Khi statement như `SELECT ... FOR UPDATE` hoặc `UPDATE` khóa rows | Transaction khác cùng record chờ/timeout |
| Table/index/predicate locks | Tùy DB/isolation/execution plan | Có thể chặn nhiều operations ngoài record cụ thể |
| JPA persistence context | Từ EntityManager/session scope | Các entities managed tồn tại lâu, dirty checking/lazy load bất ngờ |
| Application mutex | Khi `synchronized`/`ReentrantLock` được acquire | Các threads khác bị chặn trong JVM |
| Distributed lease/lock | Sau khi cấp lease từ Redis/DB/service | Renewal/expiry/ownership và fencing phức tạp |
| HTTP connection | Khi HTTP client thực sự gửi request | Connection pool, socket, bandwidth bị chiếm |
| Worker thread | Trong blocking HTTP call | Executor/thread pool bị chiếm; khác với row lock |

**Nhận định có điều kiện:** Không được nói “hễ có `@Transactional` là JDBC connection và row lock luôn được giữ trong toàn method”. Việc lấy connection/lock phụ thuộc transaction manager, JPA flush, SQL đã thực thi, autocommit, isolation và pool. Tuy nhiên khi đã có SQL giữ DB resources, external wait có thể làm thời gian giữ chúng kéo dài đến lúc commit/rollback.

### 2.1. Khi `SELECT FOR UPDATE` thực sự khóa

Ví dụ PostgreSQL:

```sql
BEGIN;
SELECT id, status, version
FROM orders
WHERE id = 'ord-104'
FOR UPDATE;

-- Tại đây ứng dụng chờ HTTP 15 giây.
-- Những transaction khác cần lock cùng row có thể bị chặn.

UPDATE orders SET status = 'RESERVED'
WHERE id = 'ord-104';
COMMIT;
```

Lock bắt đầu khi statement được thực thi và có hiệu lực theo isolation/database; nó không bị giải phóng chỉ vì thread Java đang chờ network. Trong PostgreSQL, row-level locks từ `FOR UPDATE` thường giữ đến kết thúc transaction. Các database khác có lock modes và timing khác.

### 2.2. `@Transactional(readOnly = true)` không tự xóa nguy cơ

`readOnly=true` có thể là hint cho ORM/driver hoặc gợi ý DB transaction semantics theo manager; **không bảo đảm connection không bị giữ**, không đảm bảo mọi statement không lock, và không cấm network call. Nếu code đọc DB một lần rồi giữ transaction read-only trong 30 giây để gọi HTTP, nó vẫn có thể chiếm connection, transaction snapshot hoặc version-retention resources.

### 2.3. Không có row lock không đồng nghĩa transaction dài là vô hại

Ngay cả khi optimistic locking thay `FOR UPDATE`, một transaction mở lâu vẫn có thể gây:

- Connection exhaustion.
- Transaction timeout.
- Persistence context/session memory tăng.
- MVCC bloat hoặc áp lực vacuum/garbage collection tùy DB.
- Deadlock khi sau đó thực hiện ghi trong thứ tự lock không nhất quán.
- Khó quan sát transaction đang làm gì khi phần lớn thời gian không có SQL.

**Mục tiêu thực tế** không chỉ là “đổi pessimistic thành optimistic”, mà là **không giữ DB transaction quanh mạng không dự đoán được** nếu kiến trúc không bắt buộc.

## 3. Timeline: 100 ms DB work trở thành transaction 20 giây

```mermaid
sequenceDiagram
    participant C as Caller
    participant S as OrderService
    participant D as Database
    participant I as Inventory API
    C->>S: Confirm order
    S->>D: BEGIN + SELECT FOR UPDATE
    D-->>S: Row locked
    S->>D: UPDATE status=CONFIRMING
    S->>I: POST /reservations
    Note over S,I: 20s network wait / retry
    I-->>S: 201 Created
    S->>D: UPDATE status=RESERVED
    S->>D: COMMIT
    S-->>C: Success
```

Giả sử:

```text
DB read/update before HTTP   = 40 ms
HTTP response wait           = 20,000 ms
DB final update/commit       = 60 ms
---------------------------------------
Total open transaction ≈ 20,100 ms
```

Trong số đó, có khoảng 20 giây DB transaction **không làm việc DB có ích** mà chỉ đợi hệ thống khác. Khi traffic tăng, chờ resource nối tiếp tạo cascading failure.

### 3.1. Áp dụng Little's Law để hình dung connection pressure

Ở trạng thái ổn định, số operations đang thực thi/chờ trong phần được đo xấp xỉ:

\[
L \approx \lambda W
\]

Nếu 30 order confirmations/giây và mỗi transaction giữ JDBC connection 10 giây:

\[
L \approx 30 \times 10 = 300\ \text{connections}
\]

Đây là **nhu cầu concurrent connections xấp xỉ** trong mô hình mỗi transaction giữ một connection suốt khoảng đó, không phải capacity thực luôn đúng. Nếu Hikari pool chỉ có 30 connections, hệ thống sẽ đợi pool/timeout từ rất sớm. Ngược lại, nếu connection được cấp muộn và release sớm do kiến trúc khác, phải đo actual hold time thay vì lấy method duration làm connection duration.

### 3.2. Vì sao tăng pool không giải quyết nguyên nhân

Tăng từ 30 lên 300 connections có thể:

- Vượt giới hạn connection của database.
- Tạo thêm transactions đồng thời, tăng lock contention và memory.
- Đẩy backlog tới database/downstream.
- Làm tail latency và rollback cost xấu hơn.

Sizing pool cần dựa trên workload và DB capacity, nhưng bước thiết kế ưu tiên là **rút ngắn transaction** và giới hạn outbound concurrency. Không coi max pool size lớn là cách sửa architecture.

### 3.3. Retry có thể nhân thời gian giữ lock

Nếu client đặt:

```text
connect timeout = 3s
response timeout = 10s
max attempts = 3
backoff = 1s, 2s
```

Một outer transaction có thể giữ lock trong hàng chục giây, cộng cả backoff. Một retry policy an toàn cho network **trở thành nguy hiểm** khi thực thi bên trong transaction dài. Timeout giảm worst case mỗi attempt nhưng không biến việc giữ lock khi đợi HTTP thành an toàn.

## 4. Vì sao rollback DB không rollback tác động ở dịch vụ khác?

HTTP request không tự tham gia transaction DB đang mở. Spring `@Transactional` quản lý local resources theo transaction manager; nó không làm đối tác trở thành một participant của cùng atomic commit.

```mermaid
sequenceDiagram
    participant A as OrderService
    participant D as Orders DB
    participant P as Payment API
    A->>D: BEGIN + update paymentStatus
    A->>P: POST /charges
    P-->>A: 201 charge created
    A->>D: UPDATE order (fails)
    D-->>A: Constraint violation
    A->>D: ROLLBACK
    Note over P: Charge still exists unless independently reversed
```

**Sau rollback:**

- Database Orders quay về trạng thái trước transaction, theo DB semantics.
- Payment API có thể đã tạo charge; local DB rollback **không** thu hồi charge.
- Nếu response 201 bị mất, kết quả charge còn **không xác định** ở client, dù DB rollback.

### 4.1. Atomicity có giới hạn hệ thống

| Operation | Được local DB transaction bảo vệ? |
| --- | --- |
| Hai `UPDATE` trên cùng DB và cùng transaction manager | Thường có, nếu đúng transaction scope |
| `INSERT` order + `INSERT` outbox trong cùng DB transaction | Có thể atomic trong cùng DB |
| `INSERT` order rồi gọi REST Payment API | **Không** atomic cùng REST |
| Gọi hai REST APIs khác provider | Không tự có atomic commit |
| HTTP timeout sau POST | Không biết chắc server đã xử lý/commit hay chưa |
| `@Transactional` trên Spring service | Không tự kéo remote side effects vào DB rollback |

Distributed XA/2PC chỉ áp dụng khi **tất cả participants hỗ trợ giao thức và transaction coordinator**; HTTP REST business APIs thông thường không tham gia XA. Ngay cả khi có distributed transactions, phải đánh giá availability/locks/operational complexity. Đừng quảng bá “chỉ cần dùng 2PC” cho tích hợp HTTP bình thường.

### 4.2. Timeout không chứng minh thao tác chưa xảy ra

`POST /charges` sau 5 giây timeout có thể thuộc một trong các trường hợp:

1. Request chưa gửi tới upstream.
2. Request đã tới nhưng server chưa xử lý.
3. Server đã xử lý và commit, response chưa gửi.
4. Server đã commit, response được gửi nhưng mất trên đường về.
5. Proxy nhận request và xử lý chuyển tiếp theo cách client không thấy.

Vì vậy client phải có **idempotency key**, operation lookup, reconciliation hoặc compensation contract để phân biệt, thay vì gọi lại mù và tạo double charge.

## 5. Tư duy đúng: ba ranh giới độc lập

Một workflow nên tách rõ:

1. **Local transaction:** đảm bảo một tập thay đổi trên DB nội bộ được commit/rollback ngắn gọn.
2. **Remote operation:** gửi HTTP request có timeout, retry, idempotency và kết quả có thể không xác định.
3. **Workflow orchestration:** điều phối trạng thái dài hạn, compensation, timeout, reconciliation và recovery khi process crash.

```text
Receive business command
    -> validate / authorize
    -> short DB transaction: register intent
    -> COMMIT
    -> HTTP call outside DB transaction
    -> short DB transaction: persist outcome
    -> COMMIT
    -> publish/trigger next step safely
```

Đây là pattern **hai local transactions và một remote operation**, không phải một atomic transaction xuyên cả ba. Các race và failure gaps vẫn tồn tại; phải thiết kế idempotency/state machine.

### 5.1. Mô hình state của đặt chỗ

```mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> RESERVING: claim intent
    RESERVING --> RESERVED: provider confirmed
    RESERVING --> RECONCILING: timeout / outcome unknown
    RESERVING --> REJECTED: provider definitive reject
    RECONCILING --> RESERVED: reservation found
    RECONCILING --> REJECTED: definitive absence/failure
    RESERVED --> RELEASE_PENDING: cancel requested
    RELEASE_PENDING --> RELEASED: remote release confirmed
    RESERVED --> COMPLETED: local business completion
    REJECTED --> [*]
    RELEASED --> [*]
    COMPLETED --> [*]
```

Không tự đi `RESERVING → REJECTED` chỉ vì HTTP timeout nếu provider có thể đã commit. Trạng thái `RECONCILING` biểu thị cần kiểm tra kết quả từ operation ID/idempotency key.

### 5.2. Bắt buộc có dữ liệu correlation

Một workflow record thường cần:

| Field | Mục đích |
| --- | --- |
| `orderId` | Domain aggregate identity |
| `operationId` | Logical orchestration operation, tồn tại qua retries |
| `idempotencyKey` | Cùng remote logical effect được deduplicate |
| `state` | NEW/RESERVING/RECONCILING/RESERVED... |
| `version` | Optimistic concurrency hoặc fencing |
| `attemptCount` | Retry budget |
| `nextAttemptAt` | Durable retry scheduling |
| `remoteReservationId` | Provider resource ID nếu đã xác nhận |
| `lastErrorClass` | Safe diagnostic, không raw secrets |
| `updatedAt` | Audit/recovery ordering |

Không sinh idempotency key mới **cho mỗi HTTP retry**. Tạo ở logical business operation và lưu bền vững trước khi gọi mạng.

## 6. Anti-pattern: HTTP bên trong transaction đọc/ghi

### 6.1. Đoạn code dễ mắc

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class UnsafeCheckoutService {
    private final OrderRepository orders;
    private final PaymentClient payment;

    public UnsafeCheckoutService(
            OrderRepository orders, PaymentClient payment) {
        this.orders = orders;
        this.payment = payment;
    }

    @Transactional
    public void checkout(String orderId) {
        Order order = orders.lockById(orderId)
                .orElseThrow();
        order.markPaymentPending();

        // NGOÀI DB, có thể timeout/retry; row lock còn giữ.
        ChargeResult result = payment.charge(
                order.id(), order.total());

        order.markPaid(result.chargeId());
        // Commit chỉ xảy ra sau khi method return.
    }
}
```

Giả định `orders.lockById` dùng `@Lock(PESSIMISTIC_WRITE)` hoặc native `FOR UPDATE` và có transaction phù hợp. Đoạn này giữ transaction cho đến hết method; nếu HTTP call chậm, DB lock kéo dài; nếu payment đã thực hiện mà DB commit fail, remote charge vẫn tồn tại.

### 6.2. Vì sao `try/catch` không sửa được atomicity

```java
@Transactional
public void checkout(String orderId) {
    Order order = orders.lockById(orderId).orElseThrow();
    try {
        ChargeResult charge = payment.charge(...);
        order.markPaid(charge.chargeId());
    } catch (IOException ex) {
        order.markFailed();
    }
}
```

Code trên vẫn chờ HTTP trong transaction. Catch IOException còn có thể làm sai semantics: provider đã charge nhưng client thấy timeout, ứng dụng mark FAILED rồi khách hàng thử lại gây charge trùng. Nếu transaction được đánh dấu rollback-only bởi một exception/transaction participant khác, việc catch cũng không bảo đảm commit sẽ thành công.

### 6.3. Vì sao `REQUIRES_NEW` đặt sai chỗ còn tệ hơn

```java
@Transactional
public void checkout(...) {
    // Outer transaction giữ connection/lock.
    auditService.writeAuditRequiresNew(...);
    payment.charge(...);
}
```

Một `REQUIRES_NEW` thực sự qua Spring proxy sẽ suspend outer transaction và mở inner transaction riêng, có thể cần **connection thứ hai**. Nếu nhiều outer transactions vẫn giữ connections rồi cùng đòi inner connections, pool exhaustion/deadlock-like starvation càng dễ xảy ra. `REQUIRES_NEW` không tự giải phóng khóa của outer transaction, cũng không bao bọc được side effect HTTP.

### 6.4. Bẫy self-invocation của Spring proxy

```java
@Service
public class OrderService {
    public void process(String id) {
        this.saveIntentInTransaction(id); // Self-invocation.
        remoteCall(id);
    }

    @Transactional
    public void saveIntentInTransaction(String id) {
        // ...
    }
}
```

Với Spring proxy-based transaction management thông thường, gọi `this.saveIntentInTransaction` **không đi qua proxy** nên annotation trên method đó có thể không kích hoạt transaction như mong đợi. Dùng **bean khác** gọi qua Spring proxy hoặc `TransactionTemplate` để xác định transaction boundary rõ; không dựa vào ngữ nghĩa tự gọi.

### 6.5. Open Session in View và lazy loading

Trong web app JPA, Open Session in View nếu bật có thể giữ persistence context ngoài transaction của service. Lazy-loading trong serialization/view layer gây SQL bất ngờ hoặc kéo dài thời gian giữ session/connection tùy provider. Nó **không có nghĩa** một DB transaction luôn mở tới lúc HTTP response được gửi. Không dùng OSIV như cách giải quyết để gọi remote API trong transaction; chọn projection/DTO, fetch plan và explicit transaction boundary.

## 7. Quy tắc thiết kế: transaction ngắn, network ngoài transaction

### 7.1. Một câu quy ước trong code review

> **Không gọi HTTP bên ngoài, gửi message broker không transactionally coordinated, đợi Future, `Thread.sleep` hay chờ distributed RPC trong một DB transaction đang giữ tài nguyên, trừ khi có phân tích và chấp thuận rõ ràng.**

Quy ước cần tập trung vào **tài nguyên/độ dài/side effects**, không chỉ bám máy móc vào annotation. Có thể có transaction mở mà không lấy connection, nhưng architectural intent vẫn nên là DB work ngắn. Cũng có thể không có `@Transactional` nhưng code đã tự bắt đầu JDBC transaction hoặc giữ `synchronized`/distributed lock qua HTTP.

### 7.2. Chia phase rõ

```text
Phase A: preflight authorization, input validation
Phase B: short DB transaction
    - check order state/version
    - register durable RESERVING intent and idempotency key
    - commit
Phase C: remote HTTP call, NO DB transaction held
    - deadline, retries, rate budget, key
    - distinguish confirmed success/reject/unknown
Phase D: short DB transaction
    - verify operation ID/version and legal transition
    - persist confirmed outcome
    - commit
Phase E: async publish/next step with outbox if needed
```

### 7.3. Vẫn phải đối phó tranh chấp giữa B và D

Trong lúc service gọi HTTP, một request khác có thể hủy order, sửa tổng tiền hoặc user/tenant permissions. Do đó Phase D phải:

- Xác minh `operationId` hiện tại khớp logical operation đang hoàn tất.
- Kiểm tra version/state hiện hành (optimistic lock, compare-and-set).
- Không ghi đè trạng thái `CANCELLED` bằng `RESERVED` một cách ngây thơ.
- Nếu remote reservation đã xảy ra nhưng order không còn hợp lệ, lập lịch **compensation/release** hoặc reconciliation.
- Không giả định “không giữ lock qua HTTP” làm workflow tự trở thành race-free.

Thiết kế đúng cần **transaction ngắn cộng state machine/optimistic concurrency**, không chỉ tách HTTP ra khỏi method có annotation.

## 8. Phương án 1: hai giao dịch ngắn và một lời gọi HTTP ở giữa

Đây là phương án đơn giản khi caller cần trả kết quả gần đồng bộ và provider phản hồi khá nhanh, nhưng vẫn **không** đưa HTTP vào transaction.

### 8.1. Sơ đồ sequence

```mermaid
sequenceDiagram
    participant C as Checkout controller
    participant W as Workflow service
    participant T as Local DB transactions
    participant P as Inventory API
    C->>W: reserve(orderId)
    W->>T: Tx A: verify + create RESERVING op
    T-->>W: COMMIT, operationId/key
    W->>P: POST /reservations (same key)
    alt Confirmed 201
        P-->>W: reservationId
        W->>T: Tx B: CAS op and mark RESERVED
        T-->>W: COMMIT
    else Confirmed rejection
        P-->>W: 409 / domain rejection
        W->>T: Tx B: transition to REJECTED
    else Response unknown
        Note over W,P: Timeout, reset, lost response
        W->>T: Tx B: mark RECONCILING
    end
    W-->>C: domain result or accepted/pending
```

**Điểm có chủ ý:** giữa commit A và begin B không có local DB transaction đang mở bởi workflow service. Một outer `@Transactional` từ controller/caller có thể làm mất tính chất này; phải bảo đảm **không có transaction bọc toàn bộ orchestration**.

### 8.2. Kiến trúc cổng/port tách vai trò

```java
public record ReservationIntent(
        String orderId,
        String operationId,
        String idempotencyKey,
        long orderVersion,
        java.math.BigDecimal amount) {}

public record ReservationReceipt(
        String remoteReservationId,
        String providerOperationId) {}

public interface ReservationStatePort {
    ReservationIntent begin(String orderId);
    void confirm(ReservationIntent intent, ReservationReceipt receipt);
    void reject(ReservationIntent intent, String reasonCode);
    void markUnknown(ReservationIntent intent, String reasonCode);
}

public interface InventoryPort {
    ReservationReceipt reserve(ReservationIntent intent);
}
```

`ReservationStatePort` là adapter DB được triển khai bằng các transaction **riêng**, còn `InventoryPort` là adapter HTTP có timeout, authentication, idempotency và typed errors.

### 8.3. Orchestrator không có transaction

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.support.TransactionSynchronizationManager;

@Service
public final class ReservationWorkflow {
    private final ReservationStatePort states;
    private final InventoryPort inventory;

    public ReservationWorkflow(
            ReservationStatePort states,
            InventoryPort inventory) {
        this.states = states;
        this.inventory = inventory;
    }

    // KHÔNG @Transactional trên phương thức này.
    public void reserve(String orderId) {
        ReservationIntent intent = states.begin(orderId);

        // Assert chỉ nhằm phát hiện cấu hình sai trong ví dụ.
        if (TransactionSynchronizationManager
                .isActualTransactionActive()) {
            throw new IllegalStateException(
                    "Remote HTTP called inside a DB transaction");
        }

        try {
            ReservationReceipt receipt =
                    inventory.reserve(intent);
            states.confirm(intent, receipt);
        } catch (InventoryConfirmedRejection ex) {
            states.reject(intent, ex.safeReasonCode());
        } catch (InventoryOutcomeUnknown ex) {
            states.markUnknown(intent, ex.safeReasonCode());
        }
    }
}
```

Giả sử `InventoryConfirmedRejection` và `InventoryOutcomeUnknown` là exception types do HTTP adapter phân loại. Implementation thực cần **không bắt bừa mọi RuntimeException như một failure từ provider**, vì exception từ `states.confirm` sau khi remote đã thành công là một vấn đề khác. Nếu local commit B thất bại, remote effect có thể vẫn tồn tại; cần durable reconciliation theo `operationId` từ intent A.

**Cảnh báo:** `TransactionSynchronizationManager.isActualTransactionActive()` chỉ phản ánh Spring transaction hiện hành trong imperative thread-bound context; không chứng minh mọi tài nguyên DB/distributed lock đã được giải phóng, và không dùng để thay kiểm thử/trace thật. Khi dùng reactive transactions, xem mục 19.

### 8.4. Inner transaction phải đi qua Spring proxy

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

@Service
public final class JpaReservationStateAdapter
        implements ReservationStatePort {
    private final ReservationRepository repo;

    public JpaReservationStateAdapter(ReservationRepository repo) {
        this.repo = repo;
    }

    @Override
    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public ReservationIntent begin(String orderId) {
        // Validate state, create durable operation/idempotency key,
        // update order state/version; details depend on entity model.
        return repo.claimReservation(orderId);
    }

    @Override
    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void confirm(
            ReservationIntent intent, ReservationReceipt receipt) {
        repo.confirmIfCurrentOperation(intent, receipt);
    }

    @Override
    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void reject(
            ReservationIntent intent, String safeReasonCode) {
        repo.rejectIfCurrentOperation(intent, safeReasonCode);
    }

    @Override
    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void markUnknown(
            ReservationIntent intent, String safeReasonCode) {
        repo.reconcileIfCurrentOperation(intent, safeReasonCode);
    }
}
```

Ở đây `ReservationRepository` là **port/abstraction của bài**, không phải một giao diện Spring Data JPA có sẵn. Các method `claimReservation`, `confirmIfCurrentOperation`... phải thực thi SQL/JPA phù hợp. `REQUIRES_NEW` làm transaction độc lập khi gọi qua Spring proxy, nhưng **không phải hàng rào bảo vệ nếu một outer transaction vẫn đang mở**; kiến trúc phải cấm outer transaction quanh `ReservationWorkflow.reserve`. Trong những hệ thống không có outer transaction, `REQUIRED` cũng có thể phù hợp; `REQUIRES_NEW` được dùng để làm ranh giới minh bạch, không có nghĩa luôn là lựa chọn tối ưu.

### 8.5. Những lỗi còn lại của phương án đồng bộ

- Process crash **sau** commit A nhưng **trước** HTTP: intent đang RESERVING, cần worker quét operations tồn đọng.
- Process crash **sau** remote commit nhưng **trước** commit B: remote reservation đã tồn tại, DB chưa biết; phải reconcile.
- HTTP timeout: outcome unknown, không tự reject.
- Hai callers cùng order: claim operation phải atomic, không tạo hai active intent.
- User cancel trong lúc HTTP: không chắc remote effect bị hủy.
- Caller hết deadline: có thể trả 202/pending hoặc lỗi rõ, nhưng operation cần chủ sở hữu và recovery.

Vì vậy cách chia transaction là **điều kiện cần để giảm DB lock/connection wait**, chưa đủ cho crash consistency.

## 9. Phương án 2: TransactionTemplate xác định transaction boundary chính xác

Đối với imperative Spring, `TransactionTemplate` giúp thể hiện trực tiếp thời điểm transaction bắt đầu/kết thúc, tránh hiểu nhầm self-invocation.

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.support.TransactionTemplate;

@Service
public final class TemplateReservationWorkflow {
    private final TransactionTemplate transactions;
    private final ReservationRepository repo;
    private final InventoryPort inventory;

    public TemplateReservationWorkflow(
            TransactionTemplate transactions,
            ReservationRepository repo,
            InventoryPort inventory) {
        this.transactions = transactions;
        this.repo = repo;
        this.inventory = inventory;
    }

    public ReservationReceipt reserve(String orderId) {
        ReservationIntent intent = transactions.execute(
                tx -> repo.claimReservation(orderId));
        if (intent == null) {
            throw new IllegalStateException("Missing intent");
        }

        // No active TransactionTemplate callback here.
        ReservationReceipt receipt = inventory.reserve(intent);

        transactions.executeWithoutResult(tx ->
                repo.confirmIfCurrentOperation(intent, receipt));
        return receipt;
    }
}
```

Điểm tốt là network call nằm **ngoài hai callbacks**. Nhưng code ví dụ chỉ biểu diễn happy path; production phải catch typed provider outcomes, persist RECONCILING khi unknown, và xử lý local commit thất bại sau remote success. Cần chắc chắn `TransactionTemplate` được cấu hình đúng `PlatformTransactionManager`/isolation/timeout và **không bị outer transaction bao bọc**. Mặc định `TransactionTemplate` có thể dùng `PROPAGATION_REQUIRED` và tham gia outer transaction; nếu cần tách độc lập, cấu hình propagation phù hợp và bảo đảm outer transaction không giữ resources. 

### 9.1. Đừng nghĩ `TransactionTemplate` đóng mọi session liên quan

Trong Spring JPA có thể còn persistence context theo OSIV hoặc resources của caller khác. Chỉ có thể khẳng định transaction do template tạo/join đã đi qua callback; cần đo actual DB transactions/connection acquisition và xem outer scope. Không dùng một assertion trong code thay load/integration tests.

## 10. Optimistic concurrency: version check thay vì giữ row lock qua mạng

Khi không thể giữ row lock trong lúc HTTP, giữa Phase A và D có **concurrent modifications**. Optimistic locking thường là lựa chọn phù hợp.

### 10.1. Entity với `@Version`

```java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Version;

@Entity
public class OrderEntity {
    @Id
    private String id;
    @Version
    private long version;
    private String state;
    private String activeOperationId;
    private String remoteReservationId;

    protected OrderEntity() {}
    // Business methods/getters omitted.
}
```

Khi hai transactions cùng sửa một entity được JPA quản lý, optimistic version check có thể làm transaction sau bị `OptimisticLockException`/Spring `ObjectOptimisticLockingFailureException` thay vì ghi đè im lặng. Nhưng JPA `@Version` **không ngăn được concurrent remote side effects đã diễn ra trước khi entity update thất bại**.

### 10.2. Compare-and-set (CAS) trạng thái là một cách khác

Pseudo-SQL trên DB có hỗ trợ cú pháp tương ứng:

```sql
UPDATE orders
SET state = 'RESERVING',
    active_operation_id = :operation_id,
    version = version + 1
WHERE id = :order_id
  AND state = 'NEW'
  AND version = :expected_version;
```

Kiểm tra `updatedRowCount == 1`. Nếu bằng 0, có người đã sửa/cancel/order không còn state phù hợp; không tiếp tục remote call cho một intent không được claim. SQL/JPA repository cần transaction quản lý concurrency đúng và kiểm tra unique active operations.

### 10.3. Phase D cũng phải CAS

```sql
UPDATE orders
SET state = 'RESERVED',
    remote_reservation_id = :remote_id,
    version = version + 1
WHERE id = :order_id
  AND state = 'RESERVING'
  AND active_operation_id = :operation_id;
```

Nếu updatedRowCount=0:

- Không đơn giản retry `UPDATE` bỏ điều kiện.
- Kiểm tra state hiện tại: có thể order đã CANCELLED, operation ID đã thay hoặc workflow được hoàn tất bởi worker khác.
- Nếu provider đã giữ hàng, cần release/compensate hoặc một reconciliation policy rõ.
- Đảm bảo chỉ một transition hợp lệ được công nhận.

**Idempotent HTTP calls không thay CAS DB; CAS DB cũng không làm HTTP side effect atomic.** Cần cả hai khi có concurrent callers và outcome unknown.

### 10.4. ABA và token thế hệ

Nếu order state đi `NEW → RESERVING → NEW → RESERVING`, chỉ kiểm `state=RESERVING` có thể nhận nhầm kết quả của operation cũ. Dùng `operationId`/generation/version để phân biệt các lượt. Đây cũng là lý do lưu `idempotencyKey` ổn định theo logical operation và kiểm tra nó ở Phase D.

## 11. Đổi lại: không giữ lock lâu, nhưng phải chấp nhận tranh chấp

### 11.1. Ví dụ hủy trong lúc đặt chỗ

```mermaid
sequenceDiagram
    participant A as Reserve workflow
    participant C as Cancel workflow
    participant D as Orders DB
    participant I as Inventory API
    A->>D: Tx A: RESERVING op=R1; commit
    A->>I: Reserve key=R1
    C->>D: Tx C: CANCELLED; commit
    I-->>A: 201 reservation=H7
    A->>D: Tx B: confirm only if state=RESERVING and op=R1
    D-->>A: 0 rows (state=CANCELLED)
    A->>I: Release reservation H7 (new operation)
    Note over A,I: Compensation may fail; persist RELEASE_PENDING
```

Remote reserve đã thành công nhưng local state không còn được phép đánh dấu RESERVED. **Không force update để “giữ cho đồng bộ”.** Chuyển sang compensation/reconciliation có durable state, idempotent release và bounded retries.

### 11.2. Khi nào dùng pessimistic lock ngắn?

Một row lock vẫn rất hữu ích để:

- Kiểm tra và claim một order operation atomically trong vài milliseconds.
- Phân bổ sequence hoặc local resource capacity bên trong DB.
- Ngăn hai transactions cùng thay đổi state critical.

Sau khi commit claim, **giải phóng row lock rồi mới gọi HTTP**. Không cần loại bỏ mọi khóa; cần giới hạn vùng critical section.

### 11.3. Khi nào yêu cầu strict serializability?

Nếu business bắt buộc kết quả final của nhiều systems tuân thủ một invariant thời gian thực không được vi phạm, local two-phase workflow + HTTP thông thường có thể không đủ. Cần đánh giá:

- Đưa invariant vào một authoritative service.
- Reservation/escrow protocol và exclusive ownership.
- Provider API hỗ trợ atomic conditional operation.
- Saga với trạng thái pending và compensation.
- Những yêu cầu consistency mà giao thức hiện có không thể đảm bảo.

Không hứa “eventual consistency” sẽ sửa mọi vấn đề: với payment/stock, có thể phải **thiết kế trạng thái pending rõ ràng và không cho hành động không thể đảo ngược** trước khi xác nhận.

## 12. Transactional outbox: ghi ý định bền vững trước khi gửi HTTP

Nếu remote call có thể lâu, dễ timeout hoặc cần retry qua restart, **transactional outbox** thường phù hợp hơn synchronous workflow.

### 12.1. Ý tưởng

Trong cùng local DB transaction:

```text
BEGIN
  UPDATE orders SET state='RESERVING'...
  INSERT INTO outbox(
      event_id, operation_id, destination, payload_ref,
      status='PENDING', next_attempt_at=...
  )
COMMIT
```

Sau commit, một dispatcher/worker đọc outbox, lấy quota permit/bulkhead, gọi HTTP **ngoài transaction đọc/claim**, rồi ghi trạng thái kết quả bằng một transaction ngắn khác.

```mermaid
flowchart LR
    A["Checkout command"] --> B["Short DB Tx"]
    B --> C["Order RESERVING"]
    B --> D["Outbox event PENDING"]
    D --> E["Commit"]
    E --> F["Outbox dispatcher"]
    F --> G["HTTP client / provider"]
    G --> H["Outcome handler"]
    H --> I["Short DB Tx: update order + outbox"]
    I --> J["Ack / retry / reconcile"]
```

**Atomic guarantee quan trọng:** intent và outbox message được commit **cùng** database transaction, giúp tránh lỗi “order đã commit nhưng không có durable signal để gọi remote”. Sau đó dispatcher dùng **at-least-once delivery**, không phải exactly-once side effect tự động.

### 12.2. Outbox record tối thiểu

```sql
CREATE TABLE integration_outbox (
    event_id              VARCHAR(80) PRIMARY KEY,
    operation_id          VARCHAR(80) NOT NULL,
    aggregate_id          VARCHAR(80) NOT NULL,
    destination_alias     VARCHAR(80) NOT NULL,
    payload_reference     VARCHAR(200) NOT NULL,
    status                VARCHAR(32) NOT NULL,
    attempts              INTEGER NOT NULL DEFAULT 0,
    next_attempt_at       TIMESTAMP WITH TIME ZONE NOT NULL,
    lease_owner           VARCHAR(80),
    lease_until           TIMESTAMP WITH TIME ZONE,
    created_at            TIMESTAMP WITH TIME ZONE NOT NULL,
    updated_at            TIMESTAMP WITH TIME ZONE NOT NULL
);
```

Cú pháp trên là **minh họa SQL kiểu PostgreSQL**; constraints/indexes, partitioning, JSON payload, timezone và retention cần theo DB/version. Nên có unique constraint phù hợp để tránh hai active operations cho cùng aggregate nếu nghiệp vụ yêu cầu.

### 12.3. Worker claim nhanh, không giữ DB lock khi gửi

Một thiết kế phổ biến với DB hỗ trợ `SKIP LOCKED`:

```sql
BEGIN;
SELECT event_id
FROM integration_outbox
WHERE status = 'PENDING'
  AND next_attempt_at <= CURRENT_TIMESTAMP
ORDER BY created_at
FOR UPDATE SKIP LOCKED
LIMIT 20;

-- Update những IDs đã chọn thành IN_PROGRESS,
-- gán lease_owner và lease_until nếu dùng lease.
COMMIT;

-- Sau COMMIT: gọi HTTP cho từng operation, KHÔNG trong transaction.
```

`SKIP LOCKED` thích hợp cho queue-like workers ở DB hỗ trợ nhưng có semantics không phải snapshot-consistent general query. Không giữ `SELECT ... FOR UPDATE` transaction mở trong lúc thực hiện HTTP; nếu làm vậy, outbox chỉ chuyển chỗ giữ lock chứ không giải quyết vấn đề.

### 12.4. Một worker chết sau remote commit

```text
Outbox worker:
  1. Claim event E1.
  2. POST /reservations with idempotencyKey=R1.
  3. Provider commits reservation.
  4. Worker crashes before marking E1 SENT.
  5. Lease expires, another worker reclaims E1.
```

Worker mới **có thể gửi lại** cùng operation. Chỉ khi provider hỗ trợ **idempotency/deduplication hoặc status lookup** thì side effect mới được bảo vệ. Outbox là cơ chế **durable at-least-once attempt scheduling**, không tự biến provider thành exactly-once.

### 12.5. Transactional outbox và message broker

Một biến thể là commit outbox event rồi publish lên Kafka/RabbitMQ và consumer gọi HTTP. Broker/consumer có thể redeliver; cần idempotent consumer và business operation key. Không phát message trực tiếp trong transaction rồi cho rằng broker publish và DB commit có cùng atomicity, trừ khi dùng cơ chế phối hợp đã kiểm chứng và chấp nhận giới hạn.

## 13. Spring `@TransactionalEventListener(AFTER_COMMIT)`: hữu ích nhưng không bền vững mặc định

Spring hỗ trợ chạy listener theo pha transaction:

```java
@TransactionalEventListener(phase =
        TransactionPhase.AFTER_COMMIT)
public void onOrderIntentCommitted(OrderIntentEvent event) {
    remoteGateway.reserve(event.operationId());
}
```

Ưu điểm: tránh gửi HTTP **trước khi** local transaction commit. Nhưng:

- Event mặc định có thể chỉ nằm **trong memory**; process crash sau commit trước callback sẽ mất remote request nếu không có outbox/recovery.
- Listener có thể chạy đồng bộ trên thread commit, làm caller chờ HTTP dù DB đã commit; lifecycle resources/transaction synchronization của framework cần được hiểu.
- Thực hiện DB writes mới trong callback sau commit có bẫy: resources còn gắn với transaction đã hoàn tất; muốn persist kết quả độc lập có thể cần transaction mới qua đúng proxy/transaction manager.
- `@Async` có thể thay thread/context nhưng cũng **không tự tạo durable delivery**, không bảo đảm ordering và có thể mất events khi process chết.

**Kết luận:** AFTER_COMMIT phù hợp cho hậu xử lý best-effort hoặc để kích hoạt outbox dispatcher; không thay transactional outbox khi việc gọi đối tác là yêu cầu nghiệp vụ không được mất.

### 13.1. Tách latency của caller khỏi job durable

Một HTTP API của bạn có thể trả:

```http
HTTP/1.1 202 Accepted
Location: /operations/reserve-R1
Content-Type: application/json

{"operationId":"R1","status":"PENDING"}
```

Caller poll/subscribe trạng thái operation sau đó; dispatcher thực hiện HTTP theo SLA của job. `202` chỉ là “đã nhận để xử lý”, không được coi là remote reservation đã thành công. Nếu business bắt buộc synchronous response, cần có budget thấp và recovery cho unknown outcomes.

## 14. Saga và compensation: local transactions không đủ cho chuỗi nhiều dịch vụ

Workflow có thể gồm:

```text
Reserve inventory -> Authorize payment -> Create shipment
```

Một saga xem mỗi operation là một bước độc lập và có **compensating action** khi bước sau thất bại. Không giả định compensation = rollback transaction:

| Bước forward | Bước compensation nếu hợp đồng hỗ trợ |
| --- | --- |
| Reserve inventory | Release reservation |
| Authorize payment | Void authorization |
| Capture payment | Refund (không tương đương void, có phí/thời gian) |
| Create shipment | Cancel shipment nếu chưa giao |

Một số hành động **không thể đảo ngược đầy đủ**: email đã gửi, hàng đã giao, charge đã settle, notification đã phát. Saga có thể yêu cầu manual remediation, compensation một phần hoặc workflow chuyển trạng thái business đặc biệt.

### 14.1. Saga state machine không giữ một DB transaction xuyên toàn flow

```mermaid
stateDiagram-v2
    [*] --> STARTED
    STARTED --> INVENTORY_RESERVED
    INVENTORY_RESERVED --> PAYMENT_AUTHORIZED
    PAYMENT_AUTHORIZED --> SHIPMENT_CREATED
    SHIPMENT_CREATED --> COMPLETED
    INVENTORY_RESERVED --> COMPENSATING: Payment rejected
    PAYMENT_AUTHORIZED --> COMPENSATING: Shipment rejected
    COMPENSATING --> COMPENSATED: All required reversals confirmed
    COMPENSATING --> RECONCILING: Compensation timeout / unknown
    RECONCILING --> COMPENSATED: Outcome verified
    RECONCILING --> MANUAL_REVIEW: Irrecoverable failure
```

Mỗi state transition được ghi trong **local DB transaction ngắn**. HTTP calls và backoff/scheduling nằm bên ngoài. Saga cần operation IDs, idempotency keys cho forward/compensation, timeouts và replay logic.

### 14.2. Choreography và orchestration

- **Orchestration:** một coordinator quyết định step kế tiếp, retry, compensation và trạng thái toàn flow; dễ quan sát thứ tự, nhưng coordinator phải durable.
- **Choreography:** services phản ứng với events và phát events mới; phân quyền tốt nhưng dễ khó theo dõi lỗi, duplicate messages và compensation ordering.

Không có lựa chọn duy nhất tốt cho mọi hệ thống. Với tích hợp HTTP nhiều providers và yêu cầu audit/reconciliation, orchestration có durable state thường dễ chứng minh correctness hơn một chuỗi callbacks rời rạc.

### 14.3. Idempotency cho compensation

`POST /reservations/{id}/release` có thể thành công rồi mất response; retry phải theo operation key riêng cho **release** hoặc theo API idempotent resource semantics, không dùng bừa key “reserve” để làm “release”. Một reservation không được release hai lần gây trạng thái sai; một charge không được refund hai lần nếu provider contract không bảo đảm idempotency.

## 15. Lựa chọn pattern theo yêu cầu consistency và latency

| Bài toán | Pattern thường phù hợp | Đánh đổi |
| --- | --- | --- |
| GET external data để hiển thị, chưa ghi DB | HTTP call trước, validate, rồi DB transaction ngắn nếu cần | Dữ liệu có thể đổi trước commit; cần version/business validation |
| Đọc DB để dựng request outbound idempotent, caller cần response | Claim/snapshot DB ngắn → HTTP → finalize DB ngắn | Có gap và races cần operation ID/CAS |
| Ghi business intent rồi chắc chắn phải gọi provider dù process crash | Transactional outbox + durable dispatcher | Eventual completion, thêm queue/operations dashboard |
| Chuỗi nhiều provider với rollback business | Saga với compensation/reconciliation | Không thực sự atomic, compensation có thể thất bại |
| Một call chỉ làm enrichment không critical | HTTP trước/sau DB transaction tùy data dependencies | Có thể trả dữ liệu stale/partial theo policy |
| Payment/stock reservation có duplicate side effects nguy hiểm | Provider idempotency + status lookup + durable state | Phụ thuộc hợp đồng provider và retention window |
| Concurrent order mutation | Short DB locks + optimistic CAS/version | Có conflict, phải giải quyết với domain state machine |
| Không cần external result cho request đồng bộ | 202 Accepted + outbox/durable workflow | Caller phải poll/callback operation |
| Provider chỉ hỗ trợ request không idempotent, không lookup | Manual reconciliation/operational controls; cân nhắc lại thiết kế | Không thể hứa exactly-once khi response mất |

### 15.1. “Gọi HTTP trước transaction” cũng có rủi ro

```text
HTTP reserve -> DB begin -> DB commit fails
```

Không giữ DB lock nhưng vẫn có remote effect trước local commit. Cần operation ID/idempotency/compensation, không đơn giản nói “đảo thứ tự là xong”.

### 15.2. “Commit DB trước HTTP” cũng có rủi ro

```text
DB commit: order marked PAID
HTTP charge: failed / timed out
```

Nếu ghi **final state** trước khi remote result được xác nhận, DB nói dối nghiệp vụ. Phải ghi **intent/pending state** trước, và chỉ chuyển final state sau confirmation hoặc authoritative reconciliation.

### 15.3. Không dùng lock làm workflow coordinator

Một khóa dài có thể tạo ảo giác rằng chỉ có một worker điều khiển business operation, nhưng:

- Process có thể chết.
- Lease có thể hết hạn.
- External effect không rollback khi mất lock.
- Lock vô tình cản user cancellation trong nhiều phút.
- Khác replicas không chia sẻ JVM mutex.

Workflow record bền vững + logical owner/lease/fencing + CAS thường rõ ràng hơn giữ lock suốt cả cuộc gọi HTTP.

## 16. Spring RestClient: adapter HTTP bên ngoài DB transaction

Một HTTP gateway nên chịu trách nhiệm **transport và provider contract**, không tự mở/sửa order transaction.

### 16.1. Typed result và lỗi rõ ràng

```java
public final class InventoryConfirmedRejection
        extends RuntimeException {
    private final String reasonCode;
    public InventoryConfirmedRejection(String reasonCode) {
        super("Inventory rejected reservation");
        this.reasonCode = reasonCode;
    }
    public String safeReasonCode() { return reasonCode; }
}

public final class InventoryOutcomeUnknown
        extends RuntimeException {
    private final String reasonCode;
    public InventoryOutcomeUnknown(
            String reasonCode, Throwable cause) {
        super("Inventory outcome is unknown", cause);
        this.reasonCode = reasonCode;
    }
    public String safeReasonCode() { return reasonCode; }
}
```

Các reason codes phải là chuỗi cố định an toàn như `TIMEOUT_AFTER_SEND`, `CONNECT_INTERRUPTED`, `UPSTREAM_5XX_AMBIGUOUS` hoặc `UNEXPECTED_SUCCESS_PAYLOAD`; **không** đưa raw provider body, credential hoặc order/customer data vào exception message.

### 16.2. RestClient reserve operation (minh họa)

```java
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.transaction.support.TransactionSynchronizationManager;

public final class RestInventoryGateway implements InventoryPort {
    private final RestClient http;

    public RestInventoryGateway(RestClient http) {
        this.http = http;
    }

    @Override
    public ReservationReceipt reserve(ReservationIntent intent) {
        if (TransactionSynchronizationManager
                .isActualTransactionActive()) {
            throw new IllegalStateException(
                    "Do not call Inventory API inside DB transaction");
        }

        try {
            return http.post()
                    .uri("/reservations")
                    .contentType(MediaType.APPLICATION_JSON)
                    .header("Idempotency-Key",
                            intent.idempotencyKey())
                    .body(new ReserveRequest(
                            intent.orderId(), intent.amount()))
                    .retrieve()
                    .body(ReservationReceipt.class);
        } catch (RestClientResponseException ex) {
            int status = ex.getStatusCode().value();
            if (status == 409) {
                // Chỉ là confirmed rejection nếu provider contract
                // nói 409 ở endpoint này là lỗi nghiệp vụ chắc chắn.
                throw new InventoryConfirmedRejection(
                        "PROVIDER_CONFLICT");
            }
            throw new InventoryOutcomeUnknown(
                    "PROVIDER_HTTP_UNCERTAIN", ex);
        } catch (ResourceAccessException ex) {
            throw new InventoryOutcomeUnknown(
                    "NETWORK_OUTCOME_UNKNOWN", ex);
        }
    }

    private record ReserveRequest(
            String orderId, java.math.BigDecimal amount) {}
}
```

**Đây là skeleton minh họa**, chưa phải full production adapter:

- `body(ReservationReceipt.class)` có thể trả `null` hoặc data invalid; phải kiểm tra status/headers, body schema, remote ID và association với original operation.
- `409` có thể nghĩa **duplicate/idempotency conflict**, không nhất thiết reservation bị từ chối; không hardcode phân loại nếu chưa đọc hợp đồng.
- `4xx` khác 409 có thể là bad request, auth error, quota error; `429` và `Retry-After` phải có typed handling/scheduling riêng.
- `5xx`, lost response hoặc timeout cần check idempotency/status lookup; không đơn giản tạo key mới.
- HTTP connect, response và overall deadline phải được cấu hình tại connector/workflow.
- `ResourceAccessException` có thể có nguyên nhân local I/O/transport khác nhau; phân loại failure phase nếu cần.
- TransactionSynchronizationManager check không thay test; reactive transactions và các locks khác không được đo bằng check này.

### 16.3. Xác minh provider response trước khi commit

Sau khi nhận `201` và receipt, kiểm tra:

```text
receipt.remoteReservationId != null / not blank
receipt.providerOperationId matches expected operation (if provider echoes it)
received status and content-type match contract
amount/currency/items and tenant returned by provider are consistent
response size/body decode bounded
```

Không commit trạng thái `RESERVED` dựa trên HTTP 201 với body rỗng khi hợp đồng bắt buộc reservation ID. Response bị hỏng có thể khiến outcome **unknown**, cần reconciliation thay vì cứ coi remote chưa xử lý.

### 16.4. Connection pool không thay transaction control

RestClient có thể dùng JDK HttpClient, Apache HC5, Reactor Netty hoặc factory khác tùy cấu hình. HTTP connection pooling tối ưu kết nối outbound; nó **không** làm DB connection/row lock được giải phóng. Ngược lại, JDBC pool và HTTP pool là hai nhóm tài nguyên khác nhau, có thể cùng bị cạn khi external service chậm.

## 17. JDK HttpClient và HTTP futures: bất đồng bộ không tự đóng transaction

### 17.1. Phản mẫu: dùng `sendAsync` rồi `join` trong transaction

```java
@Transactional
public void processOrder(String id) {
    OrderEntity order = repo.lockById(id).orElseThrow();
    HttpResponse<String> response = http.sendAsync(
            requestFor(order),
            HttpResponse.BodyHandlers.ofString())
            .join(); // Vẫn block trong transaction.
    applyResponse(order, response);
}
```

Vì gọi `join()` trong transactional method, thread vẫn chờ và transaction vẫn mở; chỉ đổi API từ `send` sang `sendAsync` **không** rút ngắn transaction.

### 17.2. Phản mẫu: callback async thao tác trên managed entity

```java
@Transactional
public void processOrder(String id) {
    OrderEntity order = repo.findById(id).orElseThrow();
    http.sendAsync(requestFor(order),
            HttpResponse.BodyHandlers.ofString())
        .thenAccept(response -> {
            order.setState("RESERVED");
            // Sai: callback chạy ngoài transaction/thread
            // chứa persistence context, có race/lost update.
        });
}
```

JPA managed entity/persistence context không được tự chuyển giữa threads như một shared mutable object. Callback có thể chạy sau transaction đã commit, thay đổi state không được persisted, hoặc cạnh tranh với request khác.

### 17.3. Cách đúng với CompletableFuture

```text
Tx A: commit immutable ReservationIntent
    -> http.sendAsync(request built from intent)
    -> classify response/error
    -> submit durable outcome handling job
    -> Tx B: reload current entity by ID; CAS/check operation ID
```

Chỉ truyền **immutable IDs/value snapshots** qua async boundary, không truyền live EntityManager/managed JPA entities. Một future chưa có durable ownership có thể mất khi process restart; nếu external effect critical, kết hợp outbox/saga.

### 17.4. Cancellation của future

`CompletableFuture.cancel(true)`/timeout có thể khiến client ngừng theo dõi hoặc cố hủy HTTP exchange, nhưng không đảm bảo remote server rollback. Đặt operation thành `RECONCILING` khi chưa xác minh remote state; không kết luận `CANCELLED` chỉ dựa vào Java future.

## 18. Reactive WebClient và transaction boundaries

### 18.1. Reactive HTTP không tự tránh DB lock

`WebClient` không block event-loop trong đường HTTP async đúng, nhưng nếu bọc toàn bộ chain bằng một **reactive DB transaction** thì transaction có thể kéo dài khi chain đợi remote response:

```java
Mono<Void> unsafe = transactionalOperator.transactional(
        repository.loadForUpdate(orderId)
                .flatMap(order -> webClient.post()
                        .uri("/reservations")
                        .bodyValue(toRequest(order))
                        .retrieve()
                        .bodyToMono(ReservationReceipt.class))
                .flatMap(receipt ->
                        repository.updateReservation(receipt)));
```

Nếu `repository` thực sự là reactive DB access và `transactionalOperator` scope bao cả pipeline, reactive transaction context/resource có thể vẫn mở trong lúc đợi WebClient. **Không block thread** không đồng nghĩa **không giữ transaction/DB resource**.

### 18.2. Reactive transaction context khác thread-bound JPA

- Imperative Spring `PlatformTransactionManager` thường gắn transaction với thread qua `TransactionSynchronizationManager`.
- Reactive `ReactiveTransactionManager`/`TransactionalOperator` liên kết transaction với **Reactor Context**, không thể suy chỉ bằng thread-local check.
- Một `Mono` lạnh không thực thi gì khi chỉ được xây dựng; transaction mở khi subscription đi qua operator, tùy manager.
- `publishOn`/`subscribeOn` không phải phép giải phóng transaction; làm việc trong transactional publisher vẫn có thể giữ resource.

### 18.3. Hai transaction operators riêng với network ở giữa

```java
import reactor.core.publisher.Mono;
import org.springframework.transaction.reactive.TransactionalOperator;

public Mono<ReservationReceipt> reserveReactive(
        String orderId,
        ReactiveOrderRepository orders,
        ReactiveInventoryPort inventory,
        TransactionalOperator transactions) {

    Mono<ReservationIntent> claim = transactions.transactional(
            orders.claimReservation(orderId));

    return claim
            .flatMap(intent -> inventory.reserve(intent)
                    .flatMap(receipt ->
                            transactions.transactional(
                                    orders.confirmIfCurrentOperation(
                                            intent, receipt))
                                    .thenReturn(receipt)));
}
```

Điểm phân tách nằm ở **hai publishers giao dịch riêng**: `claim` hoàn tất/commit trước khi `flatMap` gọi `inventory.reserve`, sau đó một transaction mới ghi kết quả. Đảm bảo không có outer `TransactionalOperator` bao toàn returned publisher, và không dùng một reactive DB session/transaction đã mở để chia sẻ ngoài scope. Code này chỉ thể hiện happy path; bổ sung unknown outcome, confirmed reject và durable state/recovery.

### 18.4. Không dùng blocking JPA trong event loop

```java
// Phản mẫu nếu JPA là blocking:
return webClient.get()
        .uri("/items/42")
        .retrieve()
        .bodyToMono(ItemDto.class)
        .map(dto -> jpaRepository.save(map(dto)));
```

Gọi JPA blocking trên Reactor Netty event-loop gây stall các requests khác. Nếu hệ thống vẫn dùng JPA, chạy DB phase trên bounded worker scheduler/executor; không mang transaction thread-bound qua async callback. Với R2DBC, sử dụng reactive DB driver/transaction manager đúng context. Cả hai hướng vẫn cần **network ngoài transaction**.

### 18.5. `@Transactional` + `@Async` không phải một magic boundary

Khi gọi method annotated `@Async` qua proxy, code chạy ở executor khác và imperative transaction không tự được truyền sang như cùng transaction gốc. Tùy thứ tự proxies/annotations, method `@Transactional` có thể tạo transaction ở async thread. Không suy “vì async nên không giữ DB lock” hoặc “vì @Transactional trên caller nên callback cùng commit”. Kiểm thử behavior thực bằng transaction manager/connection metrics, và chủ động tách beans/phase boundaries.

### 18.6. Đừng tự `subscribe()` để gọi HTTP sau commit

```java
@Transactional
public void saveIntent(String id) {
    repo.save(...);
    webClient.post().uri(...).retrieve()
        .bodyToMono(Void.class)
        .subscribe(); // Orphan remote operation.
}
```

Subscription có thể chạy **trước khi local transaction commit**, không có durable owner, error handler, cancellation/retry/trace context hoặc recovery. Dùng outbox hoặc job orchestrator có ownership; không coi fire-and-forget subscription là ranh giới transaction đúng.

## 19. Distributed lock và lease khi phải điều phối một job

### 19.1. JVM mutex không bảo vệ multi-replica workflow

`synchronized(orderId)` không hoạt động như per-order distributed lock; nó chỉ khóa một Java object monitor trong một JVM, thậm chí dùng String không đúng identity còn nguy hiểm. Hai pods có thể xử lý cùng order đồng thời dù mỗi pod tự khóa.

### 19.2. Không giữ Redis lock qua một HTTP call dài nếu không có thiết kế lease

```text
Acquire lease TTL=5s
HTTP response takes 20s
Lease expires at 5s
Worker B acquires lease and repeats side effect
Worker A finally receives success
```

Nếu renewal hoạt động, lease có thể tồn tại trong lúc mạng chậm nhưng vẫn có split-brain khi GC pause, partition hoặc clock issue. Không coi giữ/renew Redis lock là bằng chứng remote service loại bỏ operation từ worker cũ.

### 19.3. Fencing token

Một coordinator có thể phát **fencing token tăng đơn điệu** cho mỗi lease owner:

```text
Worker A token=41
Lease A expires
Worker B token=42
Provider/storage receives write token=42 -> accept
Worker A resumes with token=41 -> reject stale writer
```

Fencing chỉ có hiệu lực nếu **tài nguyên nhận write thực sự kiểm tra token và từ chối token cũ**. Phần lớn REST providers không hỗ trợ fencing token tùy ý; khi đó cần idempotency/operation ownership theo API contract hoặc giảm mức bảo đảm đã hứa.

### 19.4. DB row claim + lease có thể tốt hơn global lock

Một job/outbox worker có thể claim pending record bằng short transaction, giữ owner/lease expiry và CAS generation, **đóng transaction trước HTTP**, rồi finalize bằng CAS. Lợi ích: durability, inspectability và recovery rõ hơn giữ distributed lock suốt network.

## 20. Deadlocks, lock timeouts và isolation levels

### 20.1. Deadlock khi nhiều transactions giữ khóa theo thứ tự khác nhau

```text
Transaction A: lock ORDER 1 -> wait HTTP -> lock INVENTORY 2
Transaction B: lock INVENTORY 2 -> wait HTTP -> lock ORDER 1
```

Tùy DB/isolation, hai transactions có thể rơi vào deadlock. Giữ lock qua external wait làm cửa sổ xung đột rộng hơn. Giải pháp:

- Quy định thứ tự acquire locks nhất quán khi cần nhiều rows/tables.
- Giữ critical transaction ngắn.
- Tránh nested DB transactions trong khi outer giữ locks.
- Có retry **toàn bộ DB transaction** khi DB báo deadlock/serialization failure, không tự retry remote side effect trong vùng đó.
- Idempotent business operation nếu transaction phải được thực thi lại.

### 20.2. Isolation level không cứu network dependency

| Isolation/locking | Điều có thể giúp | Điều không giải quyết |
| --- | --- | --- |
| READ COMMITTED | Giảm một số xung đột so với isolation chặt hơn, tùy DB | Remote outcome atomicity |
| REPEATABLE READ | Nhất quán snapshot theo DB semantics | External side effects ngoài DB |
| SERIALIZABLE | Bảo vệ serializable DB transactions nếu đúng engine/usage | HTTP service không tự tham gia DB serialization |
| SELECT FOR UPDATE | Khóa rows cần claim/mutate | Khóa dài do HTTP wait, remote rollback |
| Optimistic @Version | Phát hiện lost update/commit conflict | Hai remote charges đã xảy ra trước conflict |
| Unique constraint | Ngăn duplicate operation/key ở DB | Provider duplicate nếu không idempotent |

Không chỉ giảm isolation để “đỡ lock” khi business invariant thật sự yêu cầu serializability. Tốt hơn là thiết kế transaction ngắn và constraint chính xác.

### 20.3. Lock timeout không phải HTTP timeout

Các timeout độc lập:

- **Lock timeout:** DB query đợi row/table lock lâu quá mức.
- **Statement timeout:** DB SQL statement chạy/đợi quá thời hạn.
- **Transaction timeout:** tổng DB transaction vượt ngưỡng, tùy manager/DB.
- **JDBC pool acquire timeout:** chờ lấy connection từ pool.
- **HTTP connect timeout:** tạo TCP/TLS connection quá lâu.
- **HTTP response/read timeout:** chờ headers/data vượt ngưỡng cụ thể.
- **Overall workflow deadline:** toàn bộ bước DB/HTTP/backoff/reconcile có thời hạn riêng.

Một HTTP timeout 5 giây **không thay** DB lock timeout; một transaction timeout 30 giây **không hủy** remote side effect đã commit.

## 21. Timeout budget và retry: giảm rủi ro giữ tài nguyên ngoài ý muốn

### 21.1. Một deadline tổng cho logical operation

Giả sử user-facing checkout có deadline 8 giây:

```text
input validation and auth             0.2s
Tx A: claim intent                    0.1s
HTTP inventory call                   up to 4.0s
possible short retry/backoff          up to 1.5s
Tx B: store confirmed outcome         0.2s
response serialization/queue reserve  0.5s
uncertainty/clock/network margin      1.5s
------------------------------------------
total budget                          8.0s
```

Các con số minh họa; production dùng p95/p99 measurements, provider SLAs và caller deadlines. Nếu HTTP timeout hơn 6 giây, toàn workflow có thể vượt SLA dù DB transaction đều ngắn.

### 21.2. Deadline đo từ monotonic clock

```java
import java.time.Duration;

public final class WorkflowDeadline {
    private final long start = System.nanoTime();
    private final long durationNanos;

    public WorkflowDeadline(Duration budget) {
        if (budget.isNegative() || budget.isZero()) {
            throw new IllegalArgumentException("budget");
        }
        durationNanos = budget.toNanos();
    }

    public Duration remaining() {
        long elapsed = System.nanoTime() - start;
        long left = durationNanos - elapsed;
        return left <= 0
                ? Duration.ZERO : Duration.ofNanos(left);
    }
}
```

`System.nanoTime()` dùng để tính elapsed time trong **cùng JVM**, không truyền giá trị nanoTime sang service khác. Nếu budget có thể cực lớn, giới hạn độ lớn để tránh overflow. Dùng remaining time để chọn HTTP timeout/permit wait, không reset budget khi retry.

### 21.3. Retry delay không được nằm trong DB transaction

```java
// Phản mẫu: lock vẫn được giữ trong cả backoff.
@Transactional
public void unsafe(String id) {
    Order order = repo.lockById(id).orElseThrow();
    for (int attempt = 0; attempt < 3; attempt++) {
        try {
            remoteCall(order); break;
        } catch (TransientRemoteException ex) {
            Thread.sleep(1000);
        }
    }
}
```

Trong production, code này còn phải xử lý checked interruption; nó chỉ minh họa **lỗi bố trí sleep/retry dưới transaction**, không phải đoạn hoàn chỉnh có thể biên dịch nguyên xi. Đúng hơn: commit DB claim rồi scheduler chờ ngoài transaction, mỗi attempt đi qua quota/bulkhead/timeout; khi có kết quả, mở transaction ngắn để finalize.

### 21.4. Retry-After và quota

Nếu Inventory API trả `429` với `Retry-After: 30`:

- Không giữ row lock, JDBC connection hoặc bulkhead permit trong 30 giây chờ.
- Checkpoint workflow ở `THROTTLED` hoặc `PENDING_RETRY`, đặt `nextAttemptAt`.
- Khi scheduler đến hạn, yêu cầu quota permit **mới**, không phát hàng loạt requests đồng thời.
- Nếu inbound request deadline chỉ còn 3 giây, trả pending/deferred status thay vì giả đã hoàn thành.
- Không đánh dấu reservation FAILED chắc chắn nếu HTTP request có thể đã được xử lý trước 429 hay timeout; phụ thuộc provider semantics.

### 21.5. Retry idempotency key phải xuyên qua crash

```text
operationId = reserve-ord-104-v3
idempotencyKey = 77f1...stable...

attempt 1 -> timeout
attempt 2 -> provider receives same key
worker crash
attempt 3 by recovered worker -> same key
```

Key sinh một lần và lưu trong workflow record. Với payment/inventory, không sinh key mới tại `Mono.defer`/`Retry`/HTTP request factory; nếu khác key, retry có thể thành **new business operation**.

### 21.6. Timeout cuối không phải transaction cleanup toàn hệ thống

Khi caller timeout:

- DB transaction A có thể đã commit.
- Remote call có thể còn processing.
- Worker có thể đang retry hoặc đã được cancel.
- Outbox event vẫn pending.
- Operation state cần thể hiện truth hiện tại.

Caller có thể query operation ID thay vì lập tức gửi một checkout command mới. Thiết kế API nên hỗ trợ `GET /operations/{id}` hoặc callback/correlation để tránh duplicate actions.

## 22. Bulkhead, queue, circuit breaker và connection pools

### 22.1. Chậm ở downstream không nên chiếm toàn bộ tài nguyên

Một Inventory API có latency tăng lên 30 giây. Nếu OrderService cho phép 500 concurrent HTTP calls:

```text
500 callers -> each waiting Inventory -> 500 application threads/futures
DB Tx held?             NO (if boundary designed correctly)
HTTP resources consumed YES
Memory/queue pressure   YES
Provider stress         YES
```

Đã tách transaction đúng vẫn cần **HTTP-side isolation** để không chuyển vấn đề sang connection/thread/executor pools. Dùng:

- HTTP concurrency/bulkhead cap.
- Rate limiter theo provider quota.
- Connect/response/overall timeouts.
- Circuit breaker để fail/defer sớm khi downstream hỏng.
- Bounded queues và work admission.
- Retry budget/backoff có jitter.
- Durable scheduler cho operations phải tiếp tục sau caller disconnect.

### 22.2. Bulkhead không phải DB lock

| Cơ chế | Bảo vệ | Khi nào release |
| --- | --- | --- |
| DB row lock | Consistency của data critical section | Kết thúc DB transaction |
| Hikari JDBC pool | Số database connections active | Khi connection được trả về pool |
| HTTP connection pool | Sockets kết nối provider | Khi HTTP response/body lifecycle hoàn tất |
| HTTP bulkhead semaphore | Số outbound operations in-flight | Sau complete/error/cancel của network attempt |
| Rate limiter | Số HTTP attempts/đơn vị thời gian | Theo algorithm refill/window, không “release” như semaphore |
| Job queue | Work backlog và fairness | Khi work được claim/processed theo policy |

Không giữ HTTP bulkhead permit trong nhiều phút `Retry-After`; release và xếp lại lịch. Không giữ DB transaction trong lúc chờ HTTP bulkhead permit.

### 22.3. Circuit breaker không rollback remote operation

Circuit breaker open có thể ngăn **attempt mới**, nhưng operation đang in-flight có thể đã tạo side effect. Với `CallNotPermittedException`, request không được gửi bởi circuit breaker ở layer tương ứng; tuy nhiên nếu có các tầng retries/proxies trước đó, vẫn cần xác định operation có attempt nào đã được gửi.

Đừng tự chuyển `RECONCILING → FAILED` chỉ vì circuit breaker mở, cũng không tự chạy compensation khi chưa xác minh side effect trước đó.

### 22.4. Two pools, two failure patterns

```text
Symptoms: Hikari active=max, pending>0, DB locks increasing
Likely:   DB transactions / connections held during HTTP wait.

Symptoms: Hikari normal, outbound HTTP pool pending=max,
          bulkhead full, provider latency high
Likely:   DB boundary improved, but external concurrency still too high.
```

Hai tình huống có thể xuất hiện đồng thời. Dùng tracing và pool/lock metrics để xác định layer nào đang saturated thay vì chỉ tăng một config toàn cục.

## 23. Kiểm soát database và ORM trong Spring

### 23.1. Flush có thể tạo lock sớm

JPA có thể trì hoãn SQL `UPDATE` tới flush/commit, nhưng một query hoặc `saveAndFlush` có thể kích hoạt flush sớm. Nếu code gọi HTTP **sau flush nhưng trước commit**, update locks có thể được giữ trong suốt thời gian HTTP wait.

```java
@Transactional
public void unsafe(String id) {
    Order order = repo.findById(id).orElseThrow();
    order.setState("RESERVING");
    repo.flush();             // SQL UPDATE có thể đã thực thi.
    remoteInventory.reserve(id); // Lock có thể còn giữ.
}
```

Ngược lại, bỏ `flush()` không làm code “đúng”: commit vẫn nằm sau HTTP, transaction vẫn mở và implicit flush có thể xảy ra trước khi bạn nghĩ.

### 23.2. Hikari pool metrics và timeout

Khi dùng HikariCP, cần quan sát:

- Active/idle/pending JDBC connections.
- Connection acquisition wait duration và timeout count.
- Connection usage/hold time nếu instrumentation cung cấp.
- Long-running transactions trên DB.
- DB statement/query latency, lock wait và deadlocks.

Tên metrics cụ thể phụ thuộc Micrometer/Actuator/Hikari version; không hardcode tên meter chỉ vì thấy một tutorial. Trong Spring Boot, kiểm tra registry thực tế. `connectionTimeout` của Hikari quy định thời gian **chờ lấy connection**, không phải thời gian tối đa transaction được phép mở.

### 23.3. Database-side observability

Với PostgreSQL, có thể kiểm tra views như `pg_stat_activity`, `pg_locks`, `pg_stat_statements` (nếu extension được cấu hình), cùng settings `lock_timeout`/`statement_timeout`/`idle_in_transaction_session_timeout`. Ví dụ query chỉ để quan sát:

```sql
SELECT pid,
       state,
       wait_event_type,
       wait_event,
       now() - xact_start AS transaction_age,
       now() - query_start AS statement_age
FROM pg_stat_activity
WHERE datname = current_database()
  AND xact_start IS NOT NULL
ORDER BY xact_start;
```

Không chạy query chẩn đoán nặng hoặc ghi dữ liệu nhạy cảm ra monitoring rộng rãi; quyền truy cập `pg_stat_activity` có giới hạn. Với MySQL/InnoDB, dùng `performance_schema`/`information_schema`/engine status tương ứng; cú pháp và semantics khác PostgreSQL.

### 23.4. `idle in transaction` đáng chú ý

Nếu một JDBC transaction đã chạy SQL rồi ứng dụng chờ HTTP mà không gửi SQL mới, database có thể thấy kết nối **idle in transaction**. Điều đó không chứng minh ứng dụng “không làm gì”; thread đang chờ network. Cần correlate request trace với database PID/connection metadata nếu được phép để tìm đoạn code giữ transaction lâu.

### 23.5. Transaction timeout là guardrail, không phải sửa thiết kế

Cấu hình `@Transactional(timeout=...)` hay DB statement/lock timeout có thể giới hạn thiệt hại, nhưng:

- Transaction manager có thể áp timeout theo cách khác nhau với JPA/JDBC statements.
- Timeout có thể được phát hiện khi SQL tiếp theo chạy, không hẳn interrupt ngay HTTP call.
- Remote HTTP side effect vẫn có thể commit dù transaction timeout/rollback.
- Một timeout quá nhỏ có thể tăng rollback/retry storms.

**Cần tách network ra khỏi DB transaction trước**, sau đó mới tune timeouts.

### 23.6. Session/persistence context không nên qua thread boundary

Không truyền entity managed, lazy proxy, `EntityManager` hoặc `Connection` cho `CompletableFuture` callbacks, `@Async` executors, WebClient pipelines hoặc outbox worker khác. Chỉ truyền immutable DTO/IDs/version/operation metadata; load lại entity bằng transaction mới khi finalize.

## 24. Trường hợp sử dụng DB locks có ích nhưng phải giới hạn

### 24.1. Claim một job bền vững bằng short lock

```text
Tx A:
  SELECT job ... FOR UPDATE SKIP LOCKED
  UPDATE job SET lease_owner=?, state='RUNNING', generation=gen+1
  COMMIT
External HTTP call (no DB Tx)
Tx B:
  UPDATE job SET state='DONE' WHERE id=? AND generation=?
  COMMIT
```

Đây là cách dùng row lock **đúng phạm vi**: serialize quyền claim trong milliseconds, không dùng row lock để “bao bọc” toàn bộ job network.

### 24.2. `SKIP LOCKED` không bảo đảm fairness tuyệt đối

Nhiều workers có thể skip cùng rows bị lock và ưu tiên rows khác. Với queue, có thể chấp nhận; với processing cần thứ tự nghiêm ngặt (ví dụ per-order event order), phải thiết kế partition/key ordering, sequence checks hoặc single logical owner. Không dùng `SKIP LOCKED` như câu lệnh thần kỳ cho exactly-once ordering.

### 24.3. Khi phải đọc giá trị trước HTTP

Giả sử order amount/lines được đọc ở Tx A, commit rồi gửi tới Payment API. Trong lúc đó giá có thể bị sửa. Có hai mô hình:

1. **Immutable order snapshot:** khi checkout bắt đầu, khóa business snapshot của amount/currency/items, mọi mutation về sau là operation mới. Đây là mô hình thường an toàn hơn cho payment.
2. **Mutable with version:** lưu version đọc tại Tx A; trước finalize kiểm tra version và quyết định compensate/reconcile nếu thay đổi.

Không chỉ đọc lần đầu rồi tin amount sẽ giữ nguyên; cũng không giữ row lock 30 giây để “chắc giá không đổi” nếu có thể thiết kế immutable snapshot.

### 24.4. Đừng dùng khóa làm phần mềm timeout control

Một thread chờ `FOR UPDATE` có thể tự hết lock timeout; điều đó không có nghĩa remote HTTP đang chạy ở thread khác đã bị hủy hay provider rollback. Locks giải quyết **quyền sửa dữ liệu nội bộ**, không phải deadline của external operation.

## 25. Các failure windows khi tách transaction: không được bỏ qua

### 25.1. Bảng sự cố theo thời điểm

| Thời điểm lỗi | DB nội bộ | Provider bên ngoài | Cần xử lý |
| --- | --- | --- | --- |
| Trước commit intent (Tx A) | Không có intent | Chưa gọi HTTP | Trả lỗi local, không gửi request |
| Sau Tx A, trước gửi HTTP | Intent RESERVING | Chưa chắc có request | Worker tiếp tục từ durable intent |
| Trong lúc gửi HTTP | Intent RESERVING | Có thể chưa nhận/nhận một phần | Retry theo idempotency và outcome policy |
| Provider trả 201, trước Tx B | Intent RESERVING | Reservation đã tạo | Confirm Tx B; nếu crash thì reconcile |
| Provider xử lý nhưng response mất | Intent RESERVING | Outcome unknown | Lookup theo key/operation ID; không tạo operation mới |
| Tx B bị conflict sau provider 201 | Intent/state bị worker khác sửa | Reservation tồn tại | Compensation/reconcile, không force overwrite |
| Tx B commit thành công rồi caller mất response | RESERVED | Reservation tồn tại | Caller query operation, không gọi reserve lại với key mới |
| Compensation thành công nhưng local write fail | RELEASE_PENDING | Reservation có thể đã release | Lookup/confirm compensation sau restart |
| Outbox event được publish rồi worker crash trước ACK | PENDING/IN_PROGRESS | Remote effect có thể đã xảy ra | At-least-once retry cùng key, dedupe |
| User cancel sau Tx A | RESERVING/CANCEL_REQUESTED | HTTP có thể đang in-flight | Quản lý cancellation state, release nếu cần |
| API key hết hạn giữa retry | PENDING_RETRY | Operation có thể đã xảy ra | Auth refresh có giới hạn, giữ logical key |
| Quota cạn | PENDING_RETRY/THROTTLED | Chưa biết nếu vừa có 429 | Retry-After + shared admission, không giữ DB lock |

### 25.2. Unknown outcome là trạng thái nghiệp vụ thật

```text
Attempt sent       : YES
HTTP 201 received  : NO
Provider committed : UNKNOWN
Safe next action   : status lookup / same-key retry per contract
```

Không map `IOException`/`TimeoutException` trực tiếp thành `DECLINED` hoặc `REJECTED`. Với một hệ thống không hỗ trợ lookup/idempotency, có thể cần **manual reconciliation** và trạng thái pending rõ cho người dùng, thay vì hứa sẽ xử lý exactly once.

### 25.3. Persist trạng thái unknown cũng có thể thất bại

Ví dụ provider trả response bị mất, ứng dụng muốn `markUnknown` nhưng database lại timeout. Vì intent đã commit ở Tx A, recovery worker có thể quét những operations stuck ở `RESERVING` và query provider. **Không dựa duy nhất vào một catch block trong JVM** để bảo đảm reconciliation được thực hiện.

### 25.4. Không mất dữ liệu khi retry jobs

Nếu source job/event tồn tại trong outbox, worker phải có:

1. Số attempts và retry budget.
2. `nextAttemptAt`/provider cooldown.
3. Lease/owner/fencing generation.
4. Idempotency key đã persisted.
5. Trạng thái `UNKNOWN/RECONCILING` khi cần.
6. Deadline/retention window phù hợp business.
7. Quy tắc chuyển sang `MANUAL_REVIEW` khi không còn cách xác nhận.

### 25.5. Sai lầm “commit DB nhanh là kết quả chắc chắn”

Hai transactions ngắn chỉ giới hạn local resources. Tính nhất quán end-to-end đến từ **protocol và business state machine**. Không dùng “transaction B commit thành công” làm bằng chứng provider không xử lý thêm asynchronous steps sau response 202.

## 26. API contract giúp giảm nhu cầu khóa dài

### 26.1. Idempotency key cho POST có side effect

```http
POST /v1/reservations HTTP/1.1
Host: inventory.partner.example
Idempotency-Key: reserve-ord-104-op-17
Content-Type: application/json

{"orderId":"ord-104","sku":"P-42","quantity":2}
```

**Phải biết hợp đồng provider**:

- Scope của key: một account, tenant, API key, endpoint hay toàn hệ thống?
- Key retention window: bao lâu? Có expiry sớm không?
- Same key + same payload trả cùng result hay chỉ ngăn duplicate?
- Same key + different payload bị reject theo quy tắc nào?
- Concurrent requests cùng key được xử lý ra sao?
- Có status endpoint/operation ID để reconcile khi response mất không?
- Một 409 có nghĩa duplicate in progress, state conflict hay final business rejection?

Không chỉ thêm header `Idempotency-Key` rồi giả định provider hỗ trợ deduplication. Nếu provider không hỗ trợ, cần có protocol khác hoặc thừa nhận hạn chế về outcome unknown.

### 26.2. Conditional update bằng version/ETag phía provider

Một provider hỗ trợ `If-Match` có thể cho phép chỉ cập nhật resource nếu version chưa đổi:

```http
PATCH /v1/reservations/H7 HTTP/1.1
If-Match: "reservation-v3"
Content-Type: application/json

{"action":"release"}
```

`412 Precondition Failed` có thể nghĩa resource đã đổi. Đây là một cơ chế concurrency ở **provider resource**, không có nghĩa đã đạt atomicity giữa provider và database nội bộ. Nếu bạn dùng ETag, phải bảo đảm semantics/version thuộc đúng resource và tenant.

### 26.3. API status cho long-running operation

```http
POST /v1/exports HTTP/1.1
Idempotency-Key: export-op-42

HTTP/1.1 202 Accepted
Location: /v1/operations/export-op-42
```

Ứng dụng lưu operation ID và poll/callback theo deadline/job policy. Không giữ local DB transaction trong toàn khoảng đợi export có thể kéo dài phút/giờ. Cũng không coi 202 nghĩa export đã hoàn tất.

### 26.4. Reservation có expiry giúp xử lý compensation

Với inventory, một reservation có server-enforced expiry/lease có thể giảm thiệt hại nếu OrderService crash trước release. Tuy nhiên:

- Expiry phải do provider thực thi, không chỉ timer ở client.
- Có thể phát sinh việc hết lease trong khi payment còn xử lý.
- Gia hạn cần API idempotent và operation ownership rõ.
- Trạng thái RESERVED trong DB không nên tồn tại vô hạn nếu provider lease đã hết.

### 26.5. API không hỗ trợ status lookup

Nếu chỉ có POST và HTTP response, không có idempotency hoặc GET status, không thể từ lỗi timeout suy chắc remote effect đã xảy ra hay chưa. Cần xác định trước business có chấp nhận uncertainty/reconciliation thủ công không; không che hạn chế bằng DB transaction dài hay retry tự động.

## 27. Kiểm thử ranh giới transaction khi HTTP đang bị chặn

Một unit test chỉ kiểm tra tên method `@Transactional` không chứng minh row lock đã giải phóng. Cần kết hợp:

1. Test transaction context khi HTTP adapter được gọi.
2. Test DB thực với **hai kết nối/threads độc lập** và HTTP response được giữ lại bằng latch.
3. Test một transaction thứ hai có thể truy cập/lock đúng row trước khi HTTP hoàn tất.
4. Test rollback/commit failure sau remote success và reconciliation.

### 27.1. Unit test: tại điểm gửi HTTP không có Spring imperative transaction

Ví dụ giả lập state adapter lưu trong memory, nhưng dùng `TransactionTemplate` thật trong một Spring test context để xác minh boundary:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import org.springframework.transaction.support.TransactionTemplate;
import org.springframework.transaction.support.TransactionSynchronizationManager;

class TransactionBoundaryTest {
    private final TransactionTemplate transactions;
    private final InventoryPort inventory;

    TransactionBoundaryTest(
            TransactionTemplate transactions,
            InventoryPort inventory) {
        this.transactions = transactions;
        this.inventory = inventory;
    }

    @Test
    void httpCallIsOutsideTransaction() {
        ReservationIntent intent = transactions.execute(tx -> {
            assertTrue(TransactionSynchronizationManager
                    .isActualTransactionActive());
            return new ReservationIntent(
                    "ord-104", "op-17", "stable-key-17", 3L,
                    new java.math.BigDecimal("19.90"));
        });

        assertNotNull(intent);
        assertFalse(TransactionSynchronizationManager
                .isActualTransactionActive());
        inventory.reserve(intent);
        assertFalse(TransactionSynchronizationManager
                .isActualTransactionActive());
    }
}
```

Đoạn test trên **chỉ mô tả mẫu kiểm thử**: JUnit mặc định không constructor-inject `TransactionTemplate`/`InventoryPort` nếu không có Spring Test extension/configuration. Trong project, dùng `@SpringBootTest`/`@Autowired` hoặc tạo các dependencies bằng tay. Đừng annotate test method `@Transactional`, vì framework test transaction sẽ bao toàn test và làm điều kiện `assertFalse` không còn đúng.

### 27.2. Integration test bằng delayed HTTP server + DB thật

Hãy dùng PostgreSQL Testcontainers (hoặc DB integration environment tương đương) với pool đủ ≥2 connections, và một HTTP stub như MockWebServer có thể **chặn response** bằng `CountDownLatch`:

```text
Test thread 1:
  reserve(orderId) asynchronously
  Tx A: claim row, COMMIT
  HTTP request reaches mock server, mock blocks response

Test thread 2:
  BEGIN separate DB transaction
  SELECT same order FOR UPDATE, with short lock timeout
  Assert lock acquired before mock HTTP response released
  ROLLBACK

Test thread 1:
  mock releases HTTP response
  Tx B: confirm result
  Assert business state RESERVED
```

**Đây mới là bằng chứng trực tiếp** rằng transaction/lock được đóng trước external HTTP wait trong thiết kế kiểm thử. Nếu application dùng optimistic version và không có row lock, đo DB connection usage và query/transaction state tương ứng thay vì luôn `FOR UPDATE`.

### 27.3. JUnit latches: không phụ thuộc `Thread.sleep(500)`

Một skeleton đồng bộ hóa fake provider response:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import org.junit.jupiter.api.Test;

class DelayedInventoryStubTest {
    @Test
    void providerResponseCanBeHeldWhileOtherWorkRuns()
            throws Exception {
        CountDownLatch requestEntered = new CountDownLatch(1);
        CountDownLatch releaseProvider = new CountDownLatch(1);
        AtomicBoolean otherDbTransactionCompleted =
                new AtomicBoolean(false);

        Thread call = new Thread(() -> {
            requestEntered.countDown();
            try {
                if (!releaseProvider.await(3, TimeUnit.SECONDS)) {
                    throw new AssertionError("Stub timed out");
                }
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            }
        });
        call.start();

        try {
            assertTrue(requestEntered.await(1, TimeUnit.SECONDS));
            // Real integration test: run a second DB transaction here,
            // acquiring a row lock while mocked HTTP response is blocked.
            otherDbTransactionCompleted.set(true);
            assertTrue(otherDbTransactionCompleted.get());
        } finally {
            releaseProvider.countDown();
            call.join(3000);
        }
        assertFalse(call.isAlive());
    }
}
```

**Giới hạn được nói rõ:** Skeleton này chỉ minh họa cách dùng latch thay random sleeps; **không chứng minh DB locks đã release** vì `otherDbTransactionCompleted` chỉ là marker. Phải bổ sung Testcontainers DB + actual SQL ở mục 27.2 trước khi coi test là bảo đảm transaction boundary.

### 27.4. Negative test: thiết kế sai phải biểu lộ lock wait

Ở môi trường test cô lập:

1. Tx A chạy `SELECT FOR UPDATE`, giữ transaction.
2. Tx A gọi mock HTTP đang block.
3. Tx B cố `SELECT FOR UPDATE` cùng row và có DB lock timeout ngắn.
4. Assert Tx B bị chặn/timeout trong khi Tx A chưa commit.
5. Release HTTP và commit/rollback Tx A, rồi xác minh lock được giải phóng.

Negative test giúp team hiểu **tại sao** pattern sai nguy hiểm, nhưng không nên chạy kiểu này trên production database. Dùng test isolation, DB lock timeout và cleanup chắc chắn để tránh làm CI treo.

### 27.5. Test caller không bị bao bởi outer transaction

Với `ReservationWorkflow.reserve`, một controller/service khác có thể vô tình thêm `@Transactional` ở bên ngoài:

```java
@Transactional
public void controllerLikeOperation(String orderId) {
    reservationWorkflow.reserve(orderId);
}
```

Mặc dù workflow không annotated, **outer transaction vẫn active** trong cùng thread. Test phải xác minh orchestration được gọi từ non-transactional entrypoint hoặc có kiến trúc dispatch ngoài scope (durable outbox) khi caller đang trong transaction. Không dựa vào annotation absence ở inner method.

## 28. Fault injection: test remote success nhưng local commit thất bại

### 28.1. Quan trọng hơn việc chỉ kiểm 200

Một happy-path test thường chỉ nhìn thấy:

```text
POST /reservations -> 201
orders.state       -> RESERVED
```

Nhưng failure nguy hiểm nhất thường là **provider thành công trong khi DB không commit**:

```text
Tx A: RESERVING op=R1 committed
HTTP POST: provider creates reservation H7
Tx B: UPDATE fails (DB down / OptimisticLockException)
Result: remote H7 exists, local RESERVING remains
```

Nếu test chỉ assert exception từ `reserve`, nó bỏ qua remote side effect. Cần assert:

- Durable operation vẫn tồn tại với key R1.
- Recovery worker phát hiện stale RESERVING.
- Reconciliation query provider theo R1/H7 và xử lý.
- Final state không tạo reservation thứ hai.
- Nếu order đã CANCELLED, release/compensation được ghi bền vững.

### 28.2. Trạng thái HTTP lỗi nhưng remote đã commit

Fixture HTTP server nhận request, ghi một record vào in-memory idempotency store, rồi đóng connection trước response:

```mermaid
sequenceDiagram
    participant W as Worker
    participant P as Mock provider
    participant S as Idempotency store
    W->>P: POST key=R1
    P->>S: Record operation R1 -> H7
    S-->>P: Commit success
    P--xW: Connection reset; no 201
    W->>P: GET status by key R1
    P->>S: Lookup R1
    S-->>P: H7 already created
    P-->>W: H7 confirmed
    W->>W: Tx B confirm H7
```

Expected:

1. Exactly **one logical reservation** tại server store.
2. Client có thể tạo nhiều HTTP attempts nhưng tất cả dùng cùng R1.
3. Local DB không chuyển thẳng REJECTED vì IOException.
4. Recovery hoàn tất sau crash mà không cần giữ DB transaction qua HTTP.
5. Nếu provider không có lookup/idempotency, test phải minh họa trường hợp **không thể chứng minh remote outcome** và chuyển manual review.

### 28.3. Test optimistic conflict sau remote success

Fixture:

```text
Tx A: order state=RESERVING, operation=R1; commit
HTTP call: response delayed
Concurrent Tx: cancel order; commit
HTTP call: 201 reservation=H7
Tx B: CAS expected RESERVING/R1 -> 0 rows
Expected:
  - order remains cancelled according to domain transition policy
  - workflow creates durable release/compensation action
  - reservation H7 must not be silently orphaned
```

Đây là lý do không thể giải quyết bằng cách bỏ CAS ở Tx B để “đỡ conflict”: làm vậy biến late HTTP result thành **lost update**.

### 28.4. Test outbox at-least-once và crash recovery

| Fault | Expected |
| --- | --- |
| Crash trước Tx A commit | Không có outbox event/intent nửa vời |
| Crash sau Tx A commit trước publish | Outbox worker vẫn tìm thấy event |
| Crash sau HTTP success trước ACK | Replay cùng key, provider dedupe |
| Hai workers claim cùng event | Chỉ một active claim lease/generation ở cùng thời điểm theo protocol |
| Lease hết trước worker A hoàn tất | Worker A bị fencing/CAS từ chối ghi stale outcome |
| Worker ghi kết quả rồi crash trước xóa event | Re-processing idempotent, không tạo duplicate side effect |
| Provider 429/503 | Backoff và quota gating, không giữ DB lock lúc chờ |
| DB outage khi update result | Reconciliation/retry durable, không giả remote thất bại |
| Cancel event sau reserve | Compensation được persisted, không biến trạng thái thành completed sai |
| Idempotency key hết hạn ở provider | Dừng blind replay; status lookup/manual remediation theo policy |

### 28.5. Test transaction duration dưới tải

Một kiểm thử tải cần thu thập đồng thời:

- p50/p95/p99 **DB transaction duration**.
- p50/p95/p99 **JDBC connection hold time** nếu có instrumentation.
- Row lock wait time và số deadlocks/serialization failures.
- Hikari active/pending/acquire timeout.
- Outbound HTTP latency, timeouts, concurrent calls.
- Rate limit 429/503 và retry amplification.
- End-to-end order workflow latency.

So sánh cùng load profile cho **anti-pattern** và **transaction-split** implementation ở môi trường kiểm thử. Kỳ vọng transaction-split giảm thời gian giữ DB resources ngay cả khi downstream latency cao; không kỳ vọng HTTP latency tự giảm nếu provider vẫn chậm.

### 28.6. Test async/reactive cancellation

Với WebClient hoặc JDK `sendAsync`:

1. Bắt đầu remote call sau Tx A commit.
2. Hủy caller subscription/future trước khi provider trả.
3. Xác minh không có DB transaction bị giữ trong khoảng đó.
4. Xác minh HTTP/worker resources được release theo transport semantics.
5. Xác minh operation vẫn có owner/recovery nếu remote side effect critical.
6. Xác minh không kết luận remote rollback chỉ vì caller cancel.

Các tests cần phân biệt **cancel client-side** với **cancel confirmed by provider API**.

## 29. Security: một transaction ngắn cũng cần context và secrets đúng

### 29.1. Không ghi tokens vào outbox payload

Outbox là durable storage, thường tồn tại lâu hơn access token. Tránh lưu:

```json
{
  "authorization": "Bearer <secret-token>",
  "url": "https://provider.example/api?signature=<presigned-secret>",
  "customerCardNumber": "<sensitive-data>"
}
```

Nên lưu **destination alias, operation ID, payload reference và business-safe fields tối thiểu**, rồi lấy token đúng audience/scope tại thời điểm dispatch. Nếu payload bắt buộc chứa PII, mã hóa at rest, hạn chế quyền đọc và có retention/erase policy.

### 29.2. Auth context có thể thay đổi trước worker chạy

Tx A được user A phê duyệt lúc 10:00, worker gọi provider lúc 10:05. Trong thời gian đó, user bị thu hồi quyền hoặc tenant bị khóa. Thiết kế phải quyết định:

- Operation dựa trên **authorization quyết định lúc nhận command** hay phải reauthorize trước dispatch?
- Service-to-service token có đúng audience/scope tại thời điểm gọi?
- Operation record chứa identity/tenant đã xác thực, nhưng không lưu raw bearer token.
- Nếu policy đổi, worker cancel/reconcile hay vẫn hoàn tất operation đã được duyệt?

Đây là quyết định nghiệp vụ/security, không để “đã có outbox event” trở thành bypass authorization.

### 29.3. URI allowlist và SSRF

Provider response hoặc outbox payload có thể chứa `callbackUrl`, `nextLink` hoặc `statusUrl`. Không cho worker tự gọi arbitrary absolute URLs với token/tin cậy network:

- Cấu hình approved scheme/host/port và origin identity.
- TLS hostname verification, mTLS khi được yêu cầu.
- Cấm cross-origin redirects không được duyệt.
- Chặn private/loopback/link-local destinations ở egress boundary khi có input chưa tin cậy.
- Không forward bearer token qua redirect hoặc status URL từ payload nếu không nằm trong contract.

Một DB transaction tách đúng nhưng worker dùng SSRF vẫn là một tích hợp nguy hiểm.

### 29.4. Không ghi dữ liệu nhạy cảm vào logs/traces

Tránh log raw request/response bodies chứa order/customer/payment data, Authorization headers, cookies, idempotency keys nếu được coi là secret, presigned URLs hoặc full query strings. Dùng:

```json
{
  "operation": "inventory.reserve",
  "provider": "inventory-partner",
  "workflowState": "RECONCILING",
  "httpOutcome": "TIMEOUT_UNKNOWN",
  "databaseTransactionActiveAtHttpCall": false,
  "retryAttempt": 2,
  "traceId": "safe-correlation-id",
  "remoteReferencePresent": false
}
```

Không gắn `orderId`/`tenantId` tùy ý vào metrics labels có cardinality cao; log có thể chứa hashed/redacted reference khi chính sách cho phép.

### 29.5. Race giữa auth, dữ liệu và HTTP

Nếu OrderService đọc tenant/amount trước HTTP, sau đó worker khác đổi ownership/amount, Tx B phải kiểm tra operation generation/context hoặc xử lý compensation. **Một authorized command không cho phép kết quả cũ ghi đè dữ liệu hiện tại** mà không qua state transition rules.

## 30. Observability: phân biệt DB wait với HTTP wait

### 30.1. Trace spans giúp thấy transaction bao quanh HTTP

```text
HTTP SERVER span: checkout                          9.2s
  Spring transaction span (suspicious)              9.0s
    SQL SELECT FOR UPDATE                            15ms
    HTTP CLIENT POST inventory                       8.5s
    SQL UPDATE                                       10ms
  JDBC COMMIT                                         5ms
```

Nếu database transaction span chồng toàn bộ client HTTP span, đó là dấu hiệu **nên kiểm tra**. Không phải mọi tracing instrumentation tự tạo chính xác DB transaction spans; cần correlation qua Micrometer/observability và DB metrics.

Sau khi tách:

```text
Checkout workflow                                      9.2s
  Tx A: claim intent                                  25ms
  HTTP CLIENT POST inventory                           8.5s
  Tx B: finalize                                      30ms
```

End-to-end latency có thể vẫn 9 giây, nhưng JDBC connection/row lock pressure giảm đáng kể. **Không chỉ đo latency tổng** mà bỏ qua resource hold time.

### 30.2. Metrics gợi ý

| Metric | Ý nghĩa |
| --- | --- |
| `db_transaction_duration_seconds` | Tuổi transaction theo operation/role |
| `db_lock_wait_seconds` | Wait khi tranh chấp locks |
| `db_deadlocks_total` | Deadlocks do DB phát hiện |
| `jdbc_pool_active` | Active JDBC connections |
| `jdbc_pool_pending` | Requests chờ connection |
| `jdbc_pool_acquire_seconds` | Thời gian lấy connection |
| `http_client_duration_seconds` | Thời gian network attempt |
| `http_client_inflight` | Outbound calls đang chạy |
| `http_client_timeouts_total` | Timeouts theo loại |
| `workflow_state_age_seconds` | Tuổi pending/reconciling operations |
| `outbox_pending_events` | Backlog pending |
| `outbox_lease_expired_total` | Leases hết hạn |
| `reconciliation_attempts_total` | Số lần tra cứu state ở provider |
| `compensation_pending_total` | Remote effects cần đảo ngược |
| `idempotency_conflicts_total` | Provider duplicate/mismatch outcomes |
| `workflow_retry_attempts_total` | Retry amplification |

Đây là **tên gợi ý**; metrics thực từ Hikari, Spring, Micrometer, OpenTelemetry và DB tùy version/configuration. Không đo một metric “time spent inside @Transactional” rồi khẳng định toàn bộ thời gian là DB lock; kết hợp SQL/lock/connection events để suy nguyên nhân.

### 30.3. Các dấu hiệu production

| Dấu hiệu | Chẩn đoán ưu tiên |
| --- | --- |
| Hikari active=max, pending tăng, HTTP p99 cao | Tìm transaction giữ connection trong network wait |
| DB `idle in transaction` kéo dài | Xem thread/call stack giữa SQL statements |
| Deadlocks tăng khi provider chậm | Kiểm tra locks held qua HTTP và thứ tự lock |
| HTTP 429 tăng nhưng DB pool bình thường | Rate limiter/retry storm phía HTTP |
| Outbox pending tăng, DB pool bình thường | Provider outage/quota, worker capacity thấp |
| RESERVING lâu hơn SLA, không có worker | Recovery/scheduler ownership gap |
| Remote reservation tồn tại nhưng DB REJECTED | Outcome classification/compensation bug |
| Hai reservations cùng order | Idempotency/duplicate claim race |
| JDBC connections thấp nhưng request threads cao | Blocking HTTP wait/worker pool bottleneck |
| Reactive event loop blocked | Blocking JPA hoặc heavy validation trên event-loop |

### 30.4. Alerts có thể hành động

Ví dụ:

- `db transaction p99 > threshold` **đồng thời** `HTTP p99 tăng`.
- Hikari pending > 0 trong nhiều cửa sổ, acquisition timeouts > 0.
- `RESERVING/RECONCILING` state age vượt SLA và recovery worker không tiến triển.
- Outbox oldest pending age vượt ngưỡng.
- Compensation failure age > SLA.
- Remote provider quota 429 tăng sau một deployment đổi retry policy.

Đặt thresholds theo baseline vận hành, DB capacity và provider SLA; không có con số universal đúng cho mọi hệ thống.

### 30.5. Incident response khi lock đang bị giữ qua HTTP

1. Xác định HTTP caller operations và DB transactions có duration dài.
2. Tìm SQL đã acquire locks, xem `wait_event`/deadlock/connection pool metrics.
3. Kiểm tra client timeout/retry/backoff và number of in-flight requests.
4. Nếu cần mitigation, giới hạn admission/bulkhead, giảm/disable retries, chuyển background jobs sang pause/defer.
5. Không kill DB transactions hàng loạt nếu không biết remote effects đã commit; thao tác đó có thể tạo orphan charges/reservations.
6. Sau khi ổn định, chạy reconciliation cho `UNKNOWN` outcomes và repair state.
7. Cải tiến kiến trúc tách transaction, thêm outbox/idempotency và kiểm thử regression.

## 31. Hai mươi phản mẫu và cách sửa

### 31.1. `@Transactional` bọc cả DB và HTTP

```java
@Transactional
public void reserve() {
    repo.lockAndUpdate();
    provider.reserve(); // Network call trong transaction.
}
```

**Vấn đề:** Connection/row lock có thể bị giữ suốt network wait. **Sửa:** commit DB intent trước HTTP, finalize ở transaction riêng, có operation/state/idempotency.

### 31.2. `sendAsync().join()` trong transaction

Đổi sang HTTP future nhưng `join()` trong method transactional vẫn block. **Sửa:** thoát transaction trước khi await result, không truyền managed entity qua callback; job critical cần durable ownership.

### 31.3. Giữ `SELECT FOR UPDATE` rồi retry với backoff

```java
@Transactional
void unsafe() {
    lockRow();
    for (...) {
        try { callHttp(); }
        catch (...) { sleep(backoff); }
    }
}
```

**Vấn đề:** Lock giữ thêm mọi backoff. **Sửa:** retry scheduler nằm ngoài transaction, mỗi attempt lấy quota/bulkhead rồi release resources.

### 31.4. Transaction `readOnly` được coi là không giữ connection

`@Transactional(readOnly=true)` không đồng nghĩa zero JDBC resource. **Sửa:** đo actual transaction/connection duration; hoàn tất DB read trước network.

### 31.5. Dùng `REQUIRES_NEW` trong outer transaction dài

**Vấn đề:** Outer vẫn giữ connection/locks; inner có thể cần connection thứ hai, gây pool starvation. **Sửa:** bỏ outer scope khỏi orchestrator, chỉ dùng các DB phase transactions độc lập đúng mục đích.

### 31.6. Self-invocation làm tưởng đã mở/đóng transaction

`this.saveIntent()` với `@Transactional` trên method cùng bean có thể bypass Spring proxy. **Sửa:** bean/adapter riêng gọi qua proxy hoặc `TransactionTemplate`; xác minh bằng tests.

### 31.7. DB rollback được coi là hủy payment

**Vấn đề:** Remote charge đã commit vẫn còn. **Sửa:** idempotency/status lookup/compensating refund hoặc void với durable state; không đồng nhất DB atomicity với REST atomicity.

### 31.8. Timeout được coi là provider từ chối

**Vấn đề:** Provider có thể đã xử lý request. **Sửa:** outcome `UNKNOWN`/`RECONCILING`, tra cứu theo operation key; không chuyển FAILED chắc chắn nếu thiếu bằng chứng.

### 31.9. Ghi final state trước HTTP

```text
Tx: order.state=PAID; commit
HTTP charge: fail
```

**Vấn đề:** Database khẳng định hành động chưa chắc xảy ra. **Sửa:** ghi `PAYMENT_PENDING`/intent; chỉ mark paid khi provider confirmed hoặc reconciliation.

### 31.10. Tách HTTP ra nhưng không kiểm tra version/state

**Vấn đề:** Trong lúc chờ, order đã bị hủy; response cũ overwrite CANCELLED bằng RESERVED. **Sửa:** Tx B CAS theo `operationId`/state/version, nếu conflict thì compensation.

### 31.11. Truyền JPA entity sang callback async

**Vấn đề:** Persistence context/thread safety/lazy loading và lost update. **Sửa:** truyền immutable ID/version/snapshot; reload dưới transaction mới khi finalize.

### 31.12. `subscribe()` trong transactional method để “khỏi chờ”

**Vấn đề:** Request có thể chạy trước commit, orphan subscription, thiếu error/recovery. **Sửa:** transactional outbox hoặc durable orchestrator; không dùng fire-and-forget để thay ownership.

### 31.13. `@TransactionalEventListener(AFTER_COMMIT)` được coi là guaranteed delivery

**Vấn đề:** Crash giữa commit và callback có thể làm mất event; listener không mặc nhiên durable. **Sửa:** outbox trong cùng commit, listener chỉ làm tín hiệu đánh thức.

### 31.14. Outbox worker giữ transaction trong lúc gọi HTTP

**Vấn đề:** Worker `FOR UPDATE SKIP LOCKED` rồi gọi provider trước COMMIT; đã chuyển anti-pattern sang worker. **Sửa:** claim/lease + commit, gửi HTTP ngoài transaction, sau đó Tx B finalize.

### 31.15. Outbox được coi là exactly-once remote side effect

**Vấn đề:** Worker có thể crash sau remote success trước local ACK. **Sửa:** provider idempotency cùng logical key hoặc lookup; mặc định outbox xử lý at-least-once.

### 31.16. Distributed lock TTL ngắn hơn HTTP và không fencing

**Vấn đề:** Lease hết, worker khác gửi lại trong lúc worker cũ vẫn đang chạy. **Sửa:** fencing nếu provider hỗ trợ, CAS/operation ownership và idempotency; tránh giữ lock suốt network.

### 31.17. Tăng JDBC pool để “sửa” 30 giây HTTP timeout

**Vấn đề:** Tăng DB concurrency/lock contention, không làm downstream nhanh hơn. **Sửa:** transaction split, timeout budgets và HTTP bulkheads; sizing pool sau load tests.

### 31.18. Tin circuit breaker open nghĩa không có side effect

**Vấn đề:** Các attempts trước có thể đã gửi; breaker chỉ chặn attempts mới ở layer tương ứng. **Sửa:** lưu operation state và reconcile; không tự discard unknown outcome.

### 31.19. TransactionalOperator bọc cả WebClient chain

**Vấn đề:** Reactive transaction vẫn có thể giữ DB connection/context trong khi Mono đợi HTTP. **Sửa:** đặt operator quanh từng DB Mono ngắn, HTTP publisher nằm **ngoài**.

### 31.20. Đánh dấu business success ngay khi nhận HTTP 202

**Vấn đề:** Provider mới chấp nhận job, chưa hoàn tất. **Sửa:** lưu remote operation ID, poll/callback và state machine; không giữ local transaction trong lúc đợi remote job.

## 32. Bài tập tình huống và đáp án định hướng

### A — 50 người checkout, provider response 12 giây

Hikari pool có 20 connections. Mỗi request `@Transactional` lock order rồi gọi HTTP.

**Định hướng:** Connection saturation và lock wait là khả năng lớn. Đo connection hold time, DB transaction ages và HTTP latency; tách claim commit trước HTTP, finalize ngắn sau, giới hạn outbound concurrency và job queue.

### B — DB commit lỗi sau khi payment 201

Payment API trả 201 và charge ID, nhưng Tx B ném constraint exception.

**Định hướng:** Không giả charge được rollback. Intent Tx A phải còn bền vững; reconcile charge và xác định finalize/reversal. Nếu business không chấp nhận charge thì void/refund theo contract, có audit.

### C — Client timeout sau POST

Client không nhận response, provider có thể đã tạo reservation.

**Định hướng:** `UNKNOWN`, status lookup theo stable key hoặc retry cùng key nếu provider deduplication cho phép. Không tạo operation key mới mỗi attempt.

### D — `@Transactional(readOnly=true)` rồi gọi HTTP

Service đọc DB, gọi HTTP mất 30 giây và nghĩ không thể giữ DB connection vì read-only.

**Định hướng:** Read-only chỉ là hint/configuration theo manager; transaction/persistence context/connection vẫn có thể tồn tại. Đưa DB read ra short transaction; chuyển kết quả thành immutable snapshot trước call.

### E — `REQUIRES_NEW` trong outer checkout transaction

Outer đã khóa order; inner audit transaction lấy connection khác. Khi tăng tải, Hikari pending tăng mạnh.

**Định hướng:** Outer vẫn giữ resources, inner thêm demand; bỏ outer transaction khỏi workflow, kiểm soát số đồng thời, cân nhắc outbox audit trong cùng short Tx nếu yêu cầu atomic.

### F — Self-invocation bị bypass

Một service gọi `this.beginTx()`, kỳ vọng commit intent trước outbound call nhưng thực tế `@Transactional` trên `beginTx` không chạy.

**Định hướng:** Spring proxy không intercept self-call. Tách transaction methods sang bean khác qua proxy hoặc `TransactionTemplate`; test actual transaction active/commit boundary.

### G — WebClient reactive trả Mono nhưng transaction vẫn dài

`TransactionalOperator.transactional(loadFromDb().flatMap(order -> webClient.post(...)))`.

**Định hướng:** Reactive transaction context scope bao HTTP publisher; không block thread nhưng vẫn có thể giữ DB resources. Transactionalize DB Monos **riêng**, HTTP ở giữa và không outer wrapper.

### H — Worker gửi HTTP trong SQL `FOR UPDATE SKIP LOCKED`

Outbox worker claim 20 rows và giữ DB transaction mở cho tới khi provider phản hồi.

**Định hướng:** Đây vẫn là transaction dài; claim/lease + commit trong milliseconds, sau đó HTTP, rồi short Tx finalize. Dùng generation/fencing để tránh stale worker updates.

### I — Process crash sau outbox COMMIT, trước dispatch

Order đã RESERVING, outbox event PENDING chưa gửi.

**Định hướng:** Outbox scanner/dispatcher tìm lại record; event vẫn tồn tại. Không cần user request lại để kích hoạt. Test lease/nextAttemptAt/recovery.

### J — Worker crash sau provider 201, trước outbox ACK

Operation sẽ được retry bởi worker khác.

**Định hướng:** At-least-once delivery, stable idempotency key và provider dedupe/status lookup. Đếm logical provider reservations, không chỉ HTTP attempts.

### K — User hủy order khi HTTP còn chờ

Tx A đã commit RESERVING, Inventory API tiếp tục chậm; hủy order commit CANCELLED.

**Định hướng:** Tx B xác minh state/op ID trước RESERVED. Nếu remote 201, ghi durable release/compensation; không ghi đè cancel.

### L — `@Async` callback sửa managed entity

Method transactional tạo JPA entity, gửi vào `CompletableFuture.thenAccept` rồi setter sau 3 giây.

**Định hướng:** Không chia sẻ managed entity/persistence context giữa threads; callback reload entity trong transaction mới, CAS theo operationId/version.

### M — Provider trả 429 Retry-After 60 giây

Request OrderService có deadline còn 5 giây, code định `Thread.sleep(60000)` trong transaction.

**Định hướng:** Không giữ DB resources để chờ quota; checkpoint PENDING_RETRY với `nextAttemptAt` ngoài transaction, 202/defer cho caller và shared quota gate.

### N — Outbox worker mất lease khi đang gọi provider

Worker A lease 5 giây, HTTP mất 20 giây, worker B claim lại.

**Định hướng:** Lease expiry tạo duplicate-attempt risk; version/fencing/CAS local, idempotency remote, timeout policy. Renewal có thể cần nhưng không bảo đảm provider chặn old worker.

### O — Payment provider không hỗ trợ idempotency

HTTP response mất, không có status endpoint.

**Định hướng:** Không thể chứng minh exactly-once outcome; ngừng blind retry, chuyển RECONCILING/MANUAL_REVIEW, thỏa thuận protocol khác hoặc chấp nhận business ambiguity rõ ràng.

### P — JPA `saveAndFlush()` rồi HTTP

Developer cho rằng flush đã ghi DB nên transaction gần xong và gọi HTTP trong cùng method.

**Định hướng:** Flush không phải commit; row locks có thể giữ đến kết thúc transaction. Commit trước HTTP bằng short Tx và dùng workflow state.

### Q — DB lock timeout 2 giây, HTTP timeout 30 giây

Nhóm nghĩ transaction không thể giữ lock >2 giây vì đã set lock timeout.

**Định hướng:** Lock timeout thường áp dụng lúc **chờ lấy lock**, không nhất thiết giới hạn thời gian **giữ lock đã có**. DB statement/transaction timeout khác HTTP timeout; tách network là giải pháp kiến trúc.

### R — Response 202 được coi đã giữ hàng

Inventory API trả 202 và operation ID, worker mark RESERVED.

**Định hướng:** 202 chỉ accepted; lưu PENDING_REMOTE/operation ID, poll hoặc callback xác nhận final status, không giữ DB transaction trong lúc chờ.

### S — Deadlocks tăng theo HTTP p99

Hai transactions khóa Order và Inventory rows theo thứ tự ngược nhau rồi gọi HTTP.

**Định hướng:** Giảm transaction duration và định nghĩa consistent lock order; DB deadlock retry phải replay **local DB transaction**, không tự replay remote charge/reserve.

### T — Circuit breaker mở sau 10 failures

Service mark tất cả outbox operations FAILED, kể cả operations từng gửi remote call trước khi breaker mở.

**Định hướng:** Breaker open chỉ chặn future attempts. Những operations đã gửi nhưng outcome unknown vẫn cần reconciliation; không được kết luận remote rollback.

### U — Cả ứng dụng đang chậm nhưng DB CPU chỉ 5%

Hikari active=max, pending cao, `idle in transaction` hàng chục giây, HTTP p99 25 giây.

**Định hướng:** DB không nhất thiết bận CPU khi connections/transactions chờ mạng; tìm transaction spans bao HTTP, lock acquisition và pool wait. Tách transaction, thêm HTTP bulkhead, không tăng pool tùy ý.

### V — Status lookup chậm hơn caller SLA

Sau POST timeout, provider yêu cầu tra cứu trạng thái 30–60 giây sau.

**Định hướng:** Không giữ caller connection/DB transaction 60 giây; commit RECONCILING, trả operation ID/pending, durable scheduler poll theo policy.

### W — Immutable snapshot vs sửa order giữa checkout

Tx A lấy total USD 19.90, sau đó một worker đổi order total trước Tx B. Remote đã charge 19.90.

**Định hướng:** Freeze/order snapshot cho payment intent hoặc CAS version ở Tx B; nếu change hợp lệ dẫn tới mismatch, cần compensating/refund hoặc reconciliation. Không mark PAID với total mới mà bỏ qua actual charged amount.

### X — Compensation cũng timeout

Remote reservation 201 nhưng DB order cancelled; workflow gửi release, nhận timeout.

**Định hướng:** `RELEASE_PENDING/RECONCILING`, idempotency key cho release hoặc status lookup; không tự đánh dấu RELEASED. Quản lý expiry/retention và manual review nếu không thể xác định.

## 33. Checklist thiết kế và vận hành trước khi đưa vào production

### Ranh giới transaction

- [ ] Vẽ rõ mọi đường `BEGIN → SQL → COMMIT/ROLLBACK` của operation.
- [ ] Không có HTTP/network waits, sleeps/backoff, external RPC hoặc blocking queue trong DB transaction đang giữ resources nếu không có lý do được thẩm định.
- [ ] HTTP client layer được gọi từ orchestration **không bị outer `@Transactional` bao quanh**.
- [ ] Kiểm tra self-invocation của Spring proxy; transaction methods đi qua đúng bean/proxy hoặc dùng `TransactionTemplate`.
- [ ] Nếu dùng `REQUIRES_NEW`, đã đánh giá outer connection/locks và pool demand.
- [ ] Không nhầm `flush()` với commit; hiểu khi nào SQL lấy row locks.
- [ ] Không coi `@Transactional(readOnly=true)` là không giữ connection hoặc snapshot.
- [ ] Không dùng OSIV/lazy loading để che transaction boundary sai.
- [ ] Đã đo actual DB transaction age, lock wait và connection hold time khi provider chậm.
- [ ] Lock/statement/transaction/pool acquire timeouts được cấu hình riêng, không nhầm với HTTP timeout.

### Concurrency và dữ liệu nội bộ

- [ ] Intent được claim atomically với row lock ngắn, CAS/version hoặc unique constraint.
- [ ] Logical `operationId` và idempotency key được lưu trước remote attempt.
- [ ] Phase D verify operation ID, generation/version và legal domain state transition.
- [ ] Concurrent cancel/modify trong lúc HTTP đang chờ có test riêng.
- [ ] Không force overwrite order mới bằng kết quả của operation cũ.
- [ ] Managed JPA entity/EntityManager/Connection không truyền qua async/thread boundary.
- [ ] Nếu dùng lease, có owner/generation/expiry và crash recovery.
- [ ] Nếu dùng fencing, resource đích thực sự validate token; không giả Redis lock thay được provider idempotency.
- [ ] Có immutable business snapshot cho amount/currency/items khi external action phụ thuộc chúng.

### Remote HTTP client

- [ ] Outbound destination/redirects theo egress allowlist; TLS verification/mTLS và token audience đúng.
- [ ] Connection pooling, connect timeout, response/body timeout và overall deadline được xác định.
- [ ] Retry chỉ các lỗi phù hợp với method/idempotency semantics.
- [ ] 429/503 `Retry-After`/backoff được thực hiện **ngoài** DB transaction và bulkhead slot.
- [ ] Max attempts, retry budget, quota và concurrency cap được quản lý toàn provider.
- [ ] HTTP response 200/201/202 được phân biệt, body/headers được validate trước final DB state.
- [ ] Cancel/timeout không bị hiểu là provider rollback hoặc definite rejection.
- [ ] Không sinh idempotency key mới cho mỗi retry/future subscription.
- [ ] Chỉ dùng client call blocking trên worker threads có capacity; không block Reactor event-loop.
- [ ] Error body được giới hạn và redacted; không log token, PII hoặc raw payload không cần thiết.

### Outbox, saga và recovery

- [ ] Khi remote action bắt buộc, intent + outbox message được commit atomic trong cùng local DB.
- [ ] Worker claim/lease qua short transaction rồi commit **trước khi gửi HTTP**.
- [ ] Outbox delivery được xem là at-least-once, không hứa exactly-once remote effect.
- [ ] Worker crash trước/sau HTTP, sau provider commit và trước local ACK đều có recovery path.
- [ ] Các operations stuck ở RESERVING/RECONCILING được scanner tìm và xử lý.
- [ ] Confirmed rejection và unknown outcomes được phân loại khác nhau.
- [ ] Saga có compensations có idempotency/expiry; biết bước nào không đảo ngược hoàn toàn.
- [ ] Compensation timeout cũng có durable pending state và reconciliation.
- [ ] API 202/polling state được dùng khi operation dài hơn caller SLA.
- [ ] Không coi `@TransactionalEventListener(AFTER_COMMIT)` hoặc `@Async` là durable delivery.
- [ ] Outbox payload được minimize/encrypt theo sensitivity; worker fetch scoped token khi dispatch.

### Reactive và asynchronous code

- [ ] `sendAsync`/`CompletableFuture` không được `join/get` trong DB transaction.
- [ ] Không update managed JPA entities từ `thenAccept` hoặc another thread.
- [ ] `TransactionalOperator` chỉ bao **các DB publisher riêng**, không bao outbound WebClient network wait.
- [ ] Không tự `subscribe()` vào WebClient Mono như fire-and-forget trong transactional service.
- [ ] Blocking JPA chạy trên đúng executor/scheduler, không trên Reactor Netty event-loop.
- [ ] Cancellation/exception giải phóng HTTP connection, buffer, bulkhead permit và local worker resources.
- [ ] Không tiếp tục orphan operation sau caller disconnect nếu workflow không có durable owner.

### Kiểm thử

- [ ] Test delayed HTTP response và **separate DB transaction** chứng minh row lock đã release trước response.
- [ ] Test không có imperative transaction tại HTTP call; test cũng phát hiện outer transaction wrapper.
- [ ] Test remote 201 nhưng Tx B fail.
- [ ] Test remote commit nhưng response mất, retry cùng key và reconciliation.
- [ ] Test user cancel giữa remote call, CAS conflict và compensating release.
- [ ] Test crash giữa Tx A/outbox commit và dispatch.
- [ ] Test worker crash sau remote commit trước ACK/recovery.
- [ ] Test lease expiry/stale worker cannot overwrite newer generation.
- [ ] Test provider 429 Retry-After không giữ DB transaction/lock/HTTP bulkhead permit.
- [ ] Test circuit breaker open, timeouts, 503, retries và quota dưới tải.
- [ ] Test reactive transaction boundary bằng R2DBC integration nếu dùng reactive stack.
- [ ] Test DB long transaction metrics, Hikari pool saturation và deadlocks ở isolated load environment.

### Quan sát và incident recovery

- [ ] Metrics tách HTTP latency khỏi JDBC connection hold time, DB lock wait và transaction age.
- [ ] Dashboard có outbox oldest pending age, RECONCILING backlog và compensation failures.
- [ ] Alerts khi JDBC pending/acquire timeouts tăng trùng với HTTP p99.
- [ ] Có trace/correlation ID qua DB intent, HTTP attempts, provider operation và outbox event.
- [ ] Không đưa API key/token/raw order IDs vào labels có cardinality cao.
- [ ] Có runbook xử lý orphan reservations/charges khi kill process hoặc DB transaction.
- [ ] Chạy reconciliation **trước khi** replay mù những operations outcome unknown.
- [ ] Có data remediation procedure nếu state nội bộ và provider đã lệch.

## 34. Lưu đồ chọn thiết kế phù hợp

```mermaid
flowchart TD
    A["Cần gọi HTTP liên quan DB state"] --> B{"Đang ở DB transaction?"}
    B -- "Có" --> C["Rút HTTP ra khỏi transaction / lập intent"]
    B -- "Không" --> D{"Remote call tạo side effect?"}
    C --> D
    D -- "Không, chỉ đọc" --> E["HTTP read với timeout + validate"]
    E --> F["Short DB Tx để dùng snapshot + check version"]
    D -- "Có" --> G{"Cần guaranteed dispatch qua process crash?"}
    G -- "Có" --> H["Tx A: intent + transactional outbox; commit"]
    G -- "Không" --> I["Tx A: durable intent; commit"]
    H --> J["Dispatcher: no DB Tx during HTTP"]
    I --> J
    J --> K{"Provider outcome?"}
    K -- "201 confirmed" --> L["Tx B: CAS confirm state"]
    K -- "Definitive reject" --> M["Tx B: reject per contract"]
    K -- "Timeout/unknown" --> N["Persist/retain RECONCILING"]
    N --> O{"Status lookup / idempotent replay supported?"}
    O -- "Có" --> P["Query/retry same key with budget"]
    O -- "Không" --> Q["Manual reconciliation / business pending"]
    P --> K
    L --> R{"Concurrent cancellation/version conflict?"}
    R -- "Không" --> S["COMPLETED"]
    R -- "Có" --> T["Durable compensation / saga"]
    T --> U["Release/void/refund + reconcile"]
```

Trong sơ đồ, các nhánh đều cần HTTP security, concurrency limits, deadlines và observability. Một `201` chỉ được coi là confirmed business effect **nếu hợp đồng endpoint xác nhận như vậy và response đã được validate**; `202` thường cần theo dõi trạng thái remote trước khi chuyển final. `Tx B` luôn phải kiểm tra current operation/version/state, không dùng result của operation cũ để overwrite concurrent changes.

### 34.1. Quy trình code review nhanh trong năm câu hỏi

1. **Trong lúc HTTP client đang chờ response, còn JDBC connection, row lock, entity session, mutex hay lease nào bị giữ không?**
2. **Nếu provider đã commit nhưng client thấy timeout hoặc DB commit thất bại, hệ thống đối soát và phục hồi bằng khóa nào?**
3. **Khi một request khác hủy/sửa order giữa hai transactions, ai quyết định transition hợp lệ và compensation?**
4. **Process crash ở bất kỳ vị trí nào có làm mất operation hoặc tạo duplicate remote effect không?**
5. **Tôi có thể chứng minh transaction được giải phóng qua HTTP delay bằng integration test DB + HTTP stub, không chỉ bằng annotation/giả định không?**

Nếu chưa trả lời được các câu này, việc thêm `@Transactional` quanh HTTP call hoặc chuyển sang `sendAsync` chưa làm workflow đáng tin cậy hơn.

## 35. Kết luận

**Rủi ro giữ giao dịch dữ liệu hoặc khóa lâu trong lúc chờ HTTP** bắt nguồn từ việc kéo dài một vùng tài nguyên nội bộ có khả năng khóa và commit/rollback rõ ràng sang một hành động network không dự đoán được thời gian, kết quả hoặc side effect. Dù Spring `@Transactional` giúp giữ nhất quán thay đổi trên DB nội bộ, nó **không** làm HTTP response trở thành một participant của DB transaction và **không** khiến rollback local thu hồi reservation, charge hay shipment đã tạo bên ngoài.

Một thiết kế tích hợp tin cậy thường thực hiện:

```text
Validate command + authorization
       ↓
Short Tx A: claim intent, version + idempotency key
       ↓ COMMIT (release DB locks and connection)
Outbound HTTP (timeout, retry budget, quota, bulkhead)
       ↓
Classify confirmed success / definite reject / outcome unknown
       ↓
Short Tx B: CAS current operation + persist outcome
       ↓ COMMIT
Recovery / reconciliation / compensation if needed
```

Với operation quan trọng phải sống qua restart, transactional outbox và durable saga coordinator bổ sung khả năng dispatch/recovery, nhưng remote effect vẫn cần **idempotency/status lookup** và nghiệp vụ có thể phải chấp nhận `RECONCILING`. Với concurrent changes, optimistic version/CAS và compensation giữ cho late response không ghi đè trạng thái mới. Với hệ thống reactive, transaction scope cũng phải kết thúc trước khi network publisher đợi HTTP; không block event-loop và không coi reactive là tự động tránh database locks.

**Nguyên tắc cuối:** **Giữ database transaction ngắn; không giữ row lock, connection hoặc distributed lease lâu chỉ để chờ HTTP; đừng hứa atomicity xuyên REST khi protocol không hỗ trợ.** Kiểm chứng bằng delayed-network integration tests, real DB lock measurements, HTTP attempt counts và recovery scenarios — không chỉ bằng việc nhìn thấy annotation `@Transactional` hay HTTP 200 thành công.
