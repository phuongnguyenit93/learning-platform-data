# Xác minh bất biến nghiệp vụ thay vì chỉ kiểm tra từng lời gọi

## 1. Vì sao một test kiểm tra lời gọi vẫn có thể xanh khi nghiệp vụ sai?

Hãy xét một hệ thống đặt hàng sử dụng Spring Boot, PostgreSQL, Kafka, Redis và HTTP payment provider:

~~~text
POST /orders → OrderService
  → PostgreSQL: order + transactional outbox
  → Kafka: OrderRequested
  → InventoryService: giữ hàng
  → PaymentService: thu tiền
  → Kafka: PaymentSucceeded / PaymentFailed
  → OrderProjector: read model + Redis
  → GET /orders/{id}: trạng thái cuối
~~~

Một bài test kiểu:

~~~java
verify(inventoryGateway).reserve(any());
verify(paymentGateway).charge(any());
verify(kafkaTemplate).send(anyString(), any());
~~~

chỉ chứng minh các hàm trên mock đã được gọi. Chúng không chứng minh: PostgreSQL đã COMMIT, consumer xử lý record, đơn hàng không bị xác nhận khi thiếu hàng, không double-charge khi retry, không tạo hai orders cùng request, sự kiện out-of-order không ghi lùi state, hoặc API/read model đã hội tụ đúng.

**Bất biến nghiệp vụ (business invariant) là một mệnh đề về trạng thái/hành vi hệ thống phải giữ theo chính sách đã định, không phải một danh sách method calls.** Integration test đáng tin phải kiểm tra hậu quả qua ranh giới thật: API, transaction, broker, database, cache và service ngoài được stub an toàn.

Bài thuộc chương **Nhất quán phân tán**, trong module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`. Phạm vi là thiết kế integration test xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài; thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để giữ bộ test ổn định trong CI.

### Kết quả học tập

Sau bài này, bạn có thể:

1. Diễn đạt safety invariant, liveness property và eventual convergence với phạm vi/timing rõ ràng.
2. Thiết kế oracle độc lập từ DB/outbox/event ledger, provider simulator và read API.
3. Xây kiểm thử no-duplicate, conservation, valid transitions, no-loss và tenant safety.
4. Phân biệt thời điểm send, broker ack, DB commit, message processing và cache update.
5. Dùng Testcontainers, Spring TestContext, JUnit, Awaitility, HTTP stub và concurrency barriers.
6. Tái hiện retry, crash window, duplicate/reordered events và compensation errors.
7. Đánh giá coverage của test theo bất biến thay vì chỉ theo lời gọi hoặc HTTP status.
8. Cô lập fixture, topic/group, payment intents, cleanup và CI diagnostics.

## 2. Định nghĩa bất biến theo nghiệp vụ và thời gian

Ví dụ các yêu cầu:

- **No duplicate:** một ý định mua `(tenantId, requestId)` tạo tối đa một committed order.
- **No over-reservation:** số lượng giữ hợp lệ không vượt kho có thể phân bổ theo mô hình inventory đã chọn.
- **No double charge:** một `paymentIntentId` chỉ tạo một successful business charge.
- **Valid confirmation:** order chỉ được `CONFIRMED` khi reservation và payment authorization/capture đã hợp lệ theo policy.
- **No silent loss:** order đã commit có durable work item để tiếp tục orchestration hoặc đã có terminal outcome.
- **Tenant isolation:** event/read model không làm lộ hoặc sửa dữ liệu tenant khác.
- **Eventual progress:** khi các dependencies khỏe và không có lỗi vĩnh viễn, order cuối cùng đạt kết quả terminal trong deadline được công bố.
- **Monotonic version:** replay event cũ không đưa state về version thấp hơn.

Một mệnh đề bất biến cần ghi rõ **phạm vi** (một order, tenant, SKU, customer, payment intent), **điểm quan sát authoritative** và **mốc thời gian**.

### 2.1. Safety khác liveness

| Loại | Ví dụ | Cách kiểm |
| --- | --- | --- |
| Safety | Không có hai successful charges cho cùng intent | Query payment ledger/provider state sau mọi retries |
| Safety | Không CONFIRMED thiếu reservation hợp lệ | Kiểm order + inventory + payment records |
| Safety | Không tạo order duplicate với cùng request ID | DB unique constraint và concurrency test |
| Safety | Event của tenant B không sửa order tenant A | Negative end-to-end test |
| Liveness | Order hợp lệ cuối cùng được xử lý | Bounded poll tới terminal outcome |
| Liveness | Outbox committed cuối cùng được dispatch/retried | Đo backlog và progress trong thời hạn |
| Convergence | Read projection cuối cùng phản ánh order đúng | Đối chiếu projection/API với authoritative DB |
| Monotonicity | Version 2 không bị event version 1 ghi đè | Test reordered deliveries |

**Safety** yêu cầu không xuất hiện trạng thái cấm; **liveness** yêu cầu tiến triển. Việc cuối cùng thấy `CONFIRMED` không chứng minh trước đó không từng double-charge rồi refund. Nếu chính sách cấm hai successful charges ở mọi thời điểm, phải xem ledger sự kiện charge, không chỉ net balance cuối.

### 2.2. Không dùng “eventually” vô thời hạn

Một contract có thể ghi:

~~~text
Given:
  POST order K đã tạo order O và outbox transaction COMMIT.
  Kafka và payment stub đang sẵn sàng.
When:
  Relay và listeners chạy bình thường.
Then:
  Trong deadline 15 giây của IT environment,
  O đạt CONFIRMED hoặc một trạng thái FAILED/REJECTED hợp lệ;
  không có duplicate business effects;
  projection cuối cùng khớp trạng thái authoritative.
~~~

15 giây là **deadline của bài test**, không tự động bằng production SLO. Nếu external payment thực có thời gian xử lý nhiều phút, test nên dùng simulator có phản hồi kiểm soát được và tách stage dài hạn theo mục tiêu.

## 3. Mô hình workflow mẫu và nguồn dữ liệu authoritative

~~~mermaid
flowchart LR
    C[Client] --> A[Order API]
    A --> DB[(Orders + outbox PostgreSQL)]
    DB --> REL[Outbox relay]
    REL --> K[Kafka]
    K --> INV[Inventory handler]
    INV --> IS[(Inventory ledger)]
    INV --> PAY[Payment HTTP adapter]
    PAY --> ST[Controlled payment stub]
    PAY --> K
    K --> CO[Order coordinator]
    CO --> DB
    DB --> PROJ[Projection updater]
    PROJ --> RED[(Read model / Redis)]
    RED --> C
~~~

Đây là **mô hình học tập**: không phải hệ thống nào cũng có mỗi box thành một microservice. Trong bài integration test có thể dựng một Spring Boot context, PostgreSQL + Kafka Testcontainers, một HTTP stub và read projection trên DB.

### 3.1. State machine minh họa

~~~text
PENDING
  ├─ hết hàng → REJECTED
  └─ giữ hàng thành công → RESERVED
                         ├─ payment thành công → CONFIRMED
                         └─ payment thất bại → COMPENSATING
                                                  └─ release hàng → FAILED
~~~

Các transitions `REJECTED → CONFIRMED`, `FAILED → CONFIRMED` bởi event cũ, hoặc `CONFIRMED → RESERVED` bởi replay không được phép theo policy ví dụ. Một version monotonic lớn hơn chưa đồng nghĩa transition hợp lệ.

### 3.2. Nguồn sự thật của từng điều kiện

| Sự thật | Nguồn cần quan sát | Không đủ nếu chỉ kiểm |
| --- | --- | --- |
| Order đã tồn tại và commit | PostgreSQL orders | Java object trả từ service |
| Inventory đã giữ hàng | Inventory DB/ledger | Mock `reserve()` |
| Payment có đúng một charge | Provider simulator/ledger | Mock `charge()` |
| Event có ý định gửi bền vững | Transactional outbox committed row | `publishEvent()` |
| Broker nhận record | Kafka producer ack/broker | Gọi `send()` chưa đợi |
| Consumer xử lý thành công | Business DB/processed-event ledger | Producer future hoàn tất |
| API đọc đã hội tụ | Read projection + HTTP API | Kafka offset commit |
| Không lộ tenant khác | Authorization-aware HTTP + DB fixture | `isAuthenticated()` |

**Tránh oracle vòng tròn:** không lấy expected status từ cùng Redis entry đang bị nghi ngờ rồi so sánh với một API cũng đọc chính entry đó. So sánh với nguồn authoritative hoặc ledger độc lập.

## 4. Chuyển yêu cầu sang phép kiểm có thể bác bỏ

Yêu cầu: “Mỗi đơn hàng với một requestId được xử lý đúng một lần, không bán quá số lượng hàng và không thu tiền hai lần.”

Diễn đạt:

~~~text
I1  Với mỗi (tenantId, requestId):
    COUNT(committed orders) <= 1.

I2  Với mỗi SKU:
    0 <= reserved_units <= total_units.
    Và reserved_units bằng SUM(active reservation quantity)
    theo cùng mô hình inventory.

I3  Với mỗi paymentIntentId:
    COUNT(successful charges) <= 1.

I4  Nếu order.status == CONFIRMED:
    reservation ACTIVE && payment authorized/succeeded.

I5  Nếu order đã commit và chưa terminal:
    Có durable work item hoặc recovery mechanism khả thi.

I6  Khi broker/payment stub khỏe:
    trạng thái nghiệp vụ cuối và read model hội tụ trong deadline.
~~~

### 4.1. Cần kiểm ít nhất ba thứ

1. **Scope:** IDs thuộc test và tenant nào, SKU nào, request key nào?
2. **Timing:** kiểm sau command response, sau commit hay khi downstream settled?
3. **Independent evidence:** query SQL, HTTP stub event ledger, broker record, API response.

Một test:

~~~java
assertThat(result.status()).isEqualTo("CONFIRMED");
~~~

chỉ chứng minh object/response có field đó. Nó chưa chứng minh reservation tồn tại, charge chỉ một lần, state durable hay projection không downgrade sau message khác.

### 4.2. Predicate đúng không có nghĩa kiểm mọi thời điểm

Một integration test có thể kiểm hàng trăm interleavings được điều khiển, nhưng không chứng minh định lý “luôn luôn đúng” cho mọi trạng thái production. Hãy kết hợp **DB constraints, transactional design, version fencing, idempotency** với các tests cố tình tạo race/failure windows. Báo cáo chính xác mức độ bằng chứng thay vì gọi một HTTP happy path là proof of distributed correctness.

## 5. Những phản ví dụ của verification theo lời gọi

### 5.1. Provider timeout rồi retry làm charge kép

~~~text
T1: charge(intent=K) thực sự thành công ở provider.
T2: Response timeout, client không biết kết quả.
T3: Client retry charge(K).
T4: Provider tạo successful charge thứ hai.
T5: Order chuyển CONFIRMED.
~~~

Có thể gọi `charge()` hai lần theo đúng retry configuration nhưng invariant `COUNT(successful charges for K) <= 1` bị vi phạm. Test phải quan sát **provider simulator stateful** hoặc idempotency behavior được kiểm soát, không chỉ method invocation count.

### 5.2. Broker đã giao nhưng database chưa commit

~~~text
T1: Kafka poll E.
T2: Listener ACK/commit offset trước business transaction.
T3: Database write fail và rollback.
T4: Listener restart không replay E.
T5: Order kẹt PENDING mãi.
~~~

`verify(handler).handle(E)` vẫn có thể pass. Test phải kiểm database committed state, offset/recovery policy và eventual progress.

### 5.3. Stale event ghi lùi projection

~~~text
E2: OrderConfirmed(version=2) → projection CONFIRMED.
E1: OrderReserved(version=1) đến muộn → projection RESERVED.
~~~

Assert ngay sau E2 sẽ pass trước khi E1 tới. Test cần gửi E1 sau E2, đợi consumer xử lý cả hai rồi xác minh `version=2` và `status=CONFIRMED`.

### 5.4. Compensation được gọi nhưng không hoàn tất

~~~text
Payment failed.
Saga calls release(reservationId).
Network timeout.
Saga marks order FAILED.
Inventory still has ACTIVE reservation.
~~~

`verify(release)` không chứng minh hàng đã quay về kho. Test cần kiểm reservation state, inventory aggregate và trạng thái compensation sau bounded recovery.

## 6. Những mốc commit không cùng một giao dịch

~~~mermaid
sequenceDiagram
    participant C as Client
    participant O as Order Service
    participant D as PostgreSQL
    participant K as Kafka
    participant L as Listener
    participant R as Read Model
    C->>O: POST /orders with requestId
    O->>D: BEGIN; INSERT order + outbox
    O->>D: COMMIT
    D-->>O: COMMIT OK
    O-->>C: 202 PENDING
    O->>K: Relay outbox E
    K-->>O: Producer ack
    K-->>L: Deliver E
    L->>D: Update business state + COMMIT
    L->>R: Refresh projection / cache
    R-->>C: Eventually terminal state
~~~

- Kết thúc body `@Transactional` chưa đồng nghĩa transaction đã COMMIT.
- PostgreSQL COMMIT không chứng minh Kafka đã nhận record.
- Kafka producer ack không chứng minh consumer xử lý, hoặc DB commit.
- Kafka offset commit không chứng minh side effect remote HTTP đúng.
- DB state mới không đồng nghĩa Redis/read projection cập nhật tức thì.
- Saga compensation có thể đang `IN_PROGRESS` khi HTTP API đã phản hồi.

### 6.1. Không assert instant equality trên pipeline eventual

~~~java
mvc.perform(post("/api/orders") /* ... */)
    .andExpect(status().isAccepted());

// Không nên đọc projection ngay và đòi CONFIRMED
// nếu contract là xử lý bất đồng bộ.
~~~

Dùng bounded polling chờ outcome; nhưng safety checks phải đánh giá đúng invariant chứ không chờ tới khi các lỗi thoáng qua biến mất.

### 6.2. “Cuối cùng đúng” không xóa lịch sử vi phạm

Nếu có hai charges và một refund, net balance có thể đúng trong khi “không charge hai lần” đã sai. Test provider stub/ledger phải đếm toàn bộ successful attempts, không chỉ tổng tiền cuối. Tương tự, hai reservation ACTIVE rồi một RELEASE có thể đã oversell trong khoảng thời gian mà kết quả cuối không thể hiện.

## 7. Các mức test bổ sung nhau

| Mức test | Bảo vệ hiệu quả | Khoảng trống |
| --- | --- | --- |
| Unit/state-machine | Business transition conditions | Broker/DB commit, network |
| Mockito interaction | Adapter arguments và branch calls | Real durability/ordering |
| HTTP contract stub | HTTP method/body/retry semantics | Nhà cung cấp thật/DB coherence |
| Repository integration | Constraints, SQL, transaction isolation | Event delivery end-to-end |
| Kafka + PostgreSQL Testcontainers | Message processing + durable DB effects | Read cache/API nếu không test |
| Full API + broker + DB + stateful stub | Cross-boundary invariants trên topology test | Multi-region/vendor production SLA |
| Fault injection/concurrency | Race/failure windows cụ thể | Mọi interleaving có thể xảy ra |
| Property-based sequence | Nhiều combinations của actions/events | Timing thật nếu chỉ dùng in-memory |

Không bắt buộc dựng mọi dependency cho mọi test. Chọn **bất biến trước**, rồi chọn những boundaries cần quan sát để chứng minh hoặc bác bỏ nó.

## 8. Ràng buộc dữ liệu là một phần của bất biến

Một schema PostgreSQL minh họa (không phải migration bắt buộc của mọi ứng dụng):

~~~sql
CREATE TABLE orders (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    request_id UUID NOT NULL,
    sku VARCHAR(64) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    status VARCHAR(24) NOT NULL
        CHECK (status IN (
            'PENDING','RESERVED','CONFIRMED',
            'REJECTED','COMPENSATING','FAILED'
        )),
    reservation_id UUID,
    payment_intent_id UUID,
    version BIGINT NOT NULL DEFAULT 0,
    UNIQUE (tenant_id, request_id)
);

CREATE TABLE order_outbox (
    event_id UUID PRIMARY KEY,
    aggregate_id UUID NOT NULL REFERENCES orders(id),
    tenant_id UUID NOT NULL,
    event_type VARCHAR(64) NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    dispatched_at TIMESTAMPTZ
);

CREATE TABLE processed_events (
    consumer_name VARCHAR(80) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (consumer_name, event_id)
);
~~~

`UNIQUE (tenant_id, request_id)` bảo vệ no-duplicate theo tenant tại database. Nếu mỗi request ID có scope toàn cầu, constraint phải thay đổi. Ledger `processed_events` dùng cả consumer name: một event có thể hợp lệ đối với nhiều subscribers khác nhau.

### 8.1. Inventory ledger

~~~sql
CREATE TABLE inventory_stock (
    sku VARCHAR(64) PRIMARY KEY,
    total_units INTEGER NOT NULL CHECK (total_units >= 0),
    reserved_units INTEGER NOT NULL DEFAULT 0
        CHECK (reserved_units >= 0),
    CHECK (reserved_units <= total_units)
);

CREATE TABLE inventory_reservations (
    id UUID PRIMARY KEY,
    order_id UUID NOT NULL UNIQUE,
    sku VARCHAR(64) NOT NULL REFERENCES inventory_stock(sku),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    state VARCHAR(20) NOT NULL
        CHECK (state IN ('ACTIVE', 'RELEASED'))
);
~~~

CHECK constraint giới hạn một row `reserved_units`, nhưng không tự bảo đảm counter bằng tổng `ACTIVE` reservations. Phải kiểm cả aggregate ledger và counter, cùng transaction update; nếu kho nằm ở một service/database khác, quan sát đúng authoritative inventory service.

### 8.2. Payment intent và ledger

~~~sql
CREATE TABLE payment_intents (
    intent_id UUID PRIMARY KEY,
    order_id UUID NOT NULL UNIQUE,
    amount_minor BIGINT NOT NULL CHECK (amount_minor > 0),
    currency CHAR(3) NOT NULL,
    status VARCHAR(20) NOT NULL
);

CREATE TABLE payment_charges (
    charge_id UUID PRIMARY KEY,
    intent_id UUID NOT NULL REFERENCES payment_intents(intent_id),
    provider_ref VARCHAR(120) NOT NULL UNIQUE,
    outcome VARCHAR(20) NOT NULL
);

CREATE UNIQUE INDEX uq_successful_charge_per_intent
    ON payment_charges(intent_id)
    WHERE outcome = 'SUCCEEDED';
~~~

DB index bảo vệ ledger nội bộ, **không chứng minh remote provider không double-charge**. Nếu provider đã thu hai lần nhưng app lưu một row, business invariant vẫn sai. Test cần provider simulator có state và hỗ trợ idempotency để quan sát business effects thực, không chỉ local DB count.

### 8.3. Version fence chưa đủ cho state-machine consistency

~~~sql
UPDATE orders
SET status = :nextStatus,
    version = :incomingVersion
WHERE id = :orderId
  AND tenant_id = :tenantId
  AND version < :incomingVersion;
~~~

Version guard từ chối một event cũ nếu order đã ở version cao hơn. Nó không tự cấm event mới version cao chuyển `FAILED` thành `CONFIRMED` trái policy. Phải kiểm cả transition hợp lệ, ideally atomically với update.

## 9. Giữ counter và ledger nhất quán trong một DB transaction

Nếu Inventory được quản lý trong một PostgreSQL database, một reserve transaction có thể:

~~~java
@Service
public class StockReservationService {
    private final JdbcTemplate jdbc;

    public StockReservationService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public boolean reserve(
            UUID reservationId, UUID orderId,
            String sku, int quantity) {

        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity");
        }

        int changed = jdbc.update("""
            UPDATE inventory_stock
            SET reserved_units = reserved_units + ?
            WHERE sku = ?
              AND total_units - reserved_units >= ?
            """, quantity, sku, quantity);

        if (changed == 0) {
            return false;
        }

        jdbc.update("""
            INSERT INTO inventory_reservations(
                id, order_id, sku, quantity, state)
            VALUES (?, ?, ?, ?, 'ACTIVE')
            """, reservationId, orderId, sku, quantity);

        return true;
    }
}
~~~

Guarded SQL update ngăn vượt capacity khi hai transactions cạnh tranh một SKU row. Insert reservation ở **cùng transaction**: nếu insert lỗi và transaction rollback, counter cũng được phục hồi.

**Giới hạn quan trọng:** code trên chưa idempotent. Khi duplicate event đến cho cùng order, update counter sẽ chạy trước khi insert conflict. Nếu exception buộc transaction rollback đúng, counter không tăng bền vững; nếu code nuốt exception hoặc transaction không áp dụng, có thể bị sai. Production cần giao thức idempotent đã test, như lookup/unique key + transaction rollback + retry điều khiển. `@Transactional` cần được gọi qua Spring proxy; self-invocation có thể bypass.

### 9.1. Release phải idempotent

~~~sql
UPDATE inventory_reservations
SET state = 'RELEASED'
WHERE id = :reservationId
  AND state = 'ACTIVE'
RETURNING sku, quantity;
~~~

Chỉ khi có row chuyển từ ACTIVE sang RELEASED mới decrement counter **trong cùng transaction**. Lần release thứ hai không thay counter. Test kiểm số hàng đã trả, không chỉ `verify(release)` được gọi hai lần.

### 9.2. Một số điều kiện concurrency

- Hai orders khác nhau cạnh tranh số units cuối: tổng reservation không được vượt kho.
- Hai duplicate requests cùng order: chỉ một reservation được tạo.
- Reserve và release đồng thời: counter không âm và ledger/counter không lệch.
- Một transaction fail ở insert reservation: counter update trước đó phải rollback.
- Lock order/timeout/retry được định nghĩa rõ; không biến deadlock thành loop không giới hạn.

## 10. Atomic order + outbox không có nghĩa Kafka atomic cùng DB

Phản mẫu:

~~~java
repository.save(order);
kafkaTemplate.send("orders", json);
~~~

Một local JPA/JDBC transaction **không** tự kết hợp broker và database thành một XA transaction. Có failure windows:

~~~text
DB COMMIT → process crash → chưa gửi Kafka.
Kafka send thành công → DB ROLLBACK → consumer thấy event cho order không tồn tại.
~~~

Transactional outbox ghi cả order và intent gửi event trong **một DB transaction**:

~~~java
@Service
public class OrderCommandService {
    private final JdbcTemplate jdbc;
    private final ObjectMapper mapper;

    public OrderCommandService(
            JdbcTemplate jdbc, ObjectMapper mapper) {
        this.jdbc = jdbc;
        this.mapper = mapper;
    }

    @Transactional
    public UUID create(
            UUID tenantId, UUID requestId,
            String sku, int quantity) {

        UUID orderId = UUID.randomUUID();
        UUID eventId = UUID.randomUUID();

        jdbc.update("""
            INSERT INTO orders(
                id, tenant_id, request_id,
                sku, quantity, status, version)
            VALUES (?, ?, ?, ?, ?, 'PENDING', 0)
            """, orderId, tenantId, requestId, sku, quantity);

        String json = toJson(
            new OrderRequested(eventId, tenantId,
                orderId, sku, quantity));

        jdbc.update("""
            INSERT INTO order_outbox(
                event_id, aggregate_id, tenant_id,
                event_type, payload)
            VALUES (?, ?, ?, 'OrderRequested', CAST(? AS jsonb))
            """, eventId, orderId, tenantId, json);

        return orderId;
    }

    private String toJson(Object event) {
        try {
            return mapper.writeValueAsString(event);
        } catch (JsonProcessingException ex) {
            throw new IllegalArgumentException(ex);
        }
    }
}

public record OrderRequested(
    UUID eventId, UUID tenantId, UUID orderId,
    String sku, int quantity) {}
~~~

Đây là domain sketch; cần imports và Bean setup thực. Nếu duplicate `requestId` gây unique violation, service phải map đúng idempotent HTTP response hoặc trả conflict theo contract; đoạn mẫu chưa làm bước đó. Serialization bằng ObjectMapper tránh nối user inputs vào JSON trực tiếp.

### 10.1. Outbox chỉ giải quyết loss một phần; duplicate vẫn xảy ra

~~~text
PostgreSQL COMMIT order + outbox E.
Relay gửi E tới Kafka, broker ACK.
Relay crash trước UPDATE outbox dispatched_at.
Relay khởi động lại → gửi E lần nữa.
~~~

Outbox durable intent giúp retry sau crash, nhưng consumer phải chịu được duplicate. Không viết test `verify(kafka.send, times(1))` rồi tuyên bố effectively-once business effect.

## 11. Consumer cần ledger idempotency cùng transaction nghiệp vụ

~~~java
@Service
public class InventoryReservedHandler {
    private final JdbcTemplate jdbc;

    public InventoryReservedHandler(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void apply(
            UUID eventId, UUID orderId,
            UUID tenantId, UUID reservationId) {

        int first = jdbc.update("""
            INSERT INTO processed_events(consumer_name, event_id)
            VALUES ('inventory-reserved-handler', ?)
            ON CONFLICT DO NOTHING
            """, eventId);

        if (first == 0) {
            return; // Duplicate event, không lặp business effect.
        }

        int updated = jdbc.update("""
            UPDATE orders
            SET status='RESERVED',
                reservation_id=?,
                version=version+1
            WHERE id=? AND tenant_id=? AND status='PENDING'
            """, reservationId, orderId, tenantId);

        if (updated != 1) {
            throw new IllegalStateException(
                "Invalid order state or tenant");
        }
    }
}
~~~

Handler giả định đã có **InventoryReserved event hợp lệ từ nguồn tin cậy**, và reservation ID thật sự tương ứng order/tenant/quantity; cần validate/provenance trong production. Nếu handler nhận `OrderRequested` mà chuyển RESERVED trước khi kho giữ hàng, nó đã sai business invariant.

DB transaction giữ ledger và update atomic. Phản mẫu:

~~~text
COMMIT processed_events(eventId=E)
Business UPDATE fail/ROLLBACK
Replay E → ledger đã có → skip vĩnh viễn
~~~

Vì vậy hai writes phải ở cùng transaction, không dùng transaction propagation khác khiến ledger commit riêng. Nếu service khác giữ ledger ở database độc lập, cần một recovery/reconciliation protocol thay vì hứa local transaction bao cả hai.

### 11.1. At-least-once delivery không đồng nghĩa duplicate business effect

Kafka/RabbitMQ có thể redeliver E. Handler idempotent có thể tạo effectively-once **business effect trong phạm vi đã định**. Điều này khác khẳng định broker chỉ giao event đúng một lần. Test phải xác minh đã xảy ra ít nhất hai attempts/deliveries thật **và** DB effect vẫn đúng một, không assert count=1 trước khi duplicate event được xử lý.

## 12. Chọn hạ tầng từ bất biến

| Bất biến | Test boundaries cần thiết |
| --- | --- |
| Một order cho mỗi requestId | PostgreSQL + concurrent commands |
| Order/outbox atomic | PostgreSQL + forced rollback |
| No oversell | Inventory DB + concurrent reserves |
| One successful charge | Stateful payment stub + ledger |
| Duplicate event không tăng hiệu ứng | Kafka + DB + attempts evidence |
| Outbox relay crash không mất event | DB outbox + broker + fail/restart |
| Projection không downgrade | Real event handler + DB/cache |
| Order đạt terminal state | Full selected pipeline + bounded polling |
| Cross-tenant safety | Auth/API + scoped DB/consumer |
| Compensation release thành công | Inventory ledger + saga outcome |

**Bắt đầu từ quy tắc**, không bắt đầu từ danh sách mocks rồi suy ngược thành “integration coverage”.

## 13. Spring TestContext + PostgreSQL/Kafka Testcontainers

Khung một lớp JUnit 5 / Spring Boot 3.x:

~~~java
@SpringBootTest
@Testcontainers
@AutoConfigureMockMvc
class OrderInvariantIT {

    @Container
    static final PostgreSQLContainer<?> DB =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Container
    static final KafkaContainer KAFKA =
        new KafkaContainer(
            DockerImageName.parse("apache/kafka:3.8.0"));

    static final String TOPIC = "it.orders." +
        UUID.randomUUID().toString().replace("-", "");

    static final String GROUP = "it.order-consumer." +
        UUID.randomUUID().toString().replace("-", "");

    @DynamicPropertySource
    static void props(DynamicPropertyRegistry r) {
        r.add("spring.datasource.url", DB::getJdbcUrl);
        r.add("spring.datasource.username", DB::getUsername);
        r.add("spring.datasource.password", DB::getPassword);
        r.add("spring.kafka.bootstrap-servers",
              KAFKA::getBootstrapServers);
        r.add("it.orders-topic", () -> TOPIC);
        r.add("it.orders-group", () -> GROUP);
    }

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;
    @Autowired KafkaTemplate<String, String> kafka;
}
~~~

Cần imports, Spring Kafka/Testcontainers/PG dependencies, schema migrations và listener wiring tương ứng. KafkaContainer class/package và supported Docker image thay đổi theo Testcontainers version; ví dụ dùng Kafka module có class `org.testcontainers.kafka.KafkaContainer`. Test class trên không phải project hoàn chỉnh có thể chạy độc lập.

### 13.1. Listener cũng phải dùng topic/group riêng

~~~java
@KafkaListener(
    topics = "${it.orders-topic}",
    groupId = "${it.orders-group}")
public void receive(String json) {
    handler.process(json);
}
~~~

Placeholder bắt đầu bằng ký tự dollar sẽ được ghi thật trong Markdown. Spring context cần tạo topic trước listener startup, và test chờ assignment/readiness phù hợp. `auto.offset.reset=latest` có thể bỏ qua record gửi quá sớm trước consumer assignment; dùng topic trống + earliest hoặc chờ assignment theo contract.

### 13.2. Container/context lifecycle

Static `@Container` thường sống theo test class, trong khi Spring TestContext có thể cache context qua các classes. Nếu context reuse Kafka/DB clients sau container stop, ports có thể không còn. Chọn container lifetime ít nhất bằng context, Spring-managed containers hoặc `@DirtiesContext` đúng trường hợp. Không dùng `@DirtiesContext` làm cleanup fixture.

### 13.3. Không dùng production endpoint mặc định

`spring.kafka.bootstrap-servers`, datasource URL và payment provider URL cần trỏ tới Testcontainers/stub được test sở hữu. Không để env/staging default fallback. Không có provider credentials thật trong PR CI.

## 14. Fixture riêng cho mỗi bất biến

Mỗi scenario tạo UUID khác nhau cho `tenantId`, `requestId`, `orderId`, `eventId`, `paymentIntentId` và correlation ID. Nếu kiểm cạnh tranh stock, hai orders phải tranh **cùng một SKU có số lượng giới hạn** do test sở hữu.

~~~java
UUID tenantId = UUID.randomUUID();
UUID requestId = UUID.randomUUID();
UUID orderId = UUID.randomUUID();
UUID eventId = UUID.randomUUID();
UUID paymentIntentId = UUID.randomUUID();
String sku = "it-" + UUID.randomUUID();
String traceId = "it-" + UUID.randomUUID();
~~~

### 14.1. Fixture committed và cleanup an toàn

- Seed rows đã **COMMIT** trước khi consumer thread/process độc lập đọc chúng.
- Không dùng `@Transactional` ở JUnit method để tạo fixture chưa commit rồi đợi Kafka consumer.
- Dừng producers/outbox relay/listeners/async tasks thuộc test trước khi xóa DB rows.
- Xóa theo exact IDs/keys, không `TRUNCATE` toàn bảng hoặc `FLUSHDB` Redis shared.
- Topic/group Kafka và HTTP provider stub có namespace riêng; không xóa tất cả topics có prefix `it.` khi parallel suites cùng chạy.
- Lưu failure logs trước cleanup, tránh làm mất root cause.

## 15. Oracle SQL phải dựa trên khóa nghiệp vụ

### 15.1. No duplicate order

~~~sql
SELECT COUNT(*)
FROM orders
WHERE tenant_id=:tenantId AND request_id=:requestId;
~~~

Kỳ vọng 1 sau khi mọi duplicate requests hoàn tất. Nếu chỉ query theo orderId của response đầu, có thể bỏ sót order thứ hai có ID khác.

### 15.2. Conservation inventory

~~~sql
SELECT total_units, reserved_units
FROM inventory_stock WHERE sku=:sku;
~~~

~~~sql
SELECT COALESCE(SUM(quantity), 0)
FROM inventory_reservations
WHERE sku=:sku AND state='ACTIVE';
~~~

Assert `0 <= reserved_units <= total_units` và reserved counter bằng tổng active ledger. Nếu inventory nằm ở database/service khác, phải quan sát nguồn authoritative đó.

### 15.3. Event ledger, outbox và valid confirmation

~~~sql
SELECT COUNT(*) FROM processed_events
WHERE consumer_name=:consumer AND event_id=:eventId;

SELECT event_type, dispatched_at
FROM order_outbox WHERE aggregate_id=:orderId;

SELECT status, reservation_id, payment_intent_id
FROM orders
WHERE tenant_id=:tenantId AND id=:orderId;
~~~

Một `CONFIRMED` cần reservation và payment thực hợp lệ, không chỉ IDs khác null. `processed_events` count=1 không chứng minh handler không double-charge ngoài transaction. `dispatched_at` không chứng minh downstream consumer đã commit.

## 16. HTTP integration test: cùng request key chỉ một committed order

Giả sử API `POST /api/tenants/{tenantId}/orders` dùng `Idempotency-Key`; Spring Boot + MockMvc + PostgreSQL Testcontainers:

~~~java
@Test
void repeatingCreateIsIdempotent() throws Exception {
    UUID tenant = UUID.randomUUID();
    UUID request = UUID.randomUUID();
    String body = """
        {"sku":"BOOK-001","quantity":2}
        """;

    mvc.perform(post("/api/tenants/{t}/orders", tenant)
            .header("Idempotency-Key", request.toString())
            .contentType(MediaType.APPLICATION_JSON)
            .content(body))
        .andExpect(status().isAccepted());

    mvc.perform(post("/api/tenants/{t}/orders", tenant)
            .header("Idempotency-Key", request.toString())
            .contentType(MediaType.APPLICATION_JSON)
            .content(body))
        .andExpect(status().is2xxSuccessful());

    Integer count = jdbc.queryForObject("""
        SELECT COUNT(*) FROM orders
        WHERE tenant_id=? AND request_id=?
        """, Integer.class, tenant, request);

    assertThat(count).isEqualTo(1);
}
~~~

Đây là fragment định nghĩa **mục tiêu** cho API idempotent, không phải lời khẳng định mẫu `create` ở mục 10 đã xử lý duplicate. Cần auth/tenant fixture, idempotency response/retry implementation và imports đúng. Với same key nhưng payload khác, API phải định nghĩa conflict hoặc replay result, không lặng lẽ tạo order mới.

### 16.1. Vì sao verify repository.save chưa đủ?

Một call `save` có thể tạo nhiều rows qua cascade; hai calls có thể chỉ commit một row do unique constraint. Bất biến là **số business orders committed cho key**, không phải số method calls.

## 17. Eventual assertion: đợi processing có deadline

Producer ack không đồng nghĩa consumer DB commit. Test Kafka + PostgreSQL:

~~~java
@Test
void eventEventuallyUpdatesProjection() throws Exception {
    UUID tenant = UUID.randomUUID();
    UUID order = UUID.randomUUID();
    UUID event = UUID.randomUUID();

    seedCommittedOrderWithValidPrerequisites(tenant, order);

    String json = serializeEvent(
        event, tenant, order, "CONFIRMED", 2L);

    kafka.send(TOPIC, order.toString(), json)
        .get(10, TimeUnit.SECONDS);

    await()
        .atMost(Duration.ofSeconds(15))
        .pollInterval(Duration.ofMillis(150))
        .untilAsserted(() -> {
            Integer count = jdbc.queryForObject("""
                SELECT COUNT(*) FROM order_projection
                WHERE tenant_id=? AND order_id=?
                """, Integer.class, tenant, order);

            assertThat(count).isEqualTo(1);

            String state = jdbc.queryForObject("""
                SELECT status FROM order_projection
                WHERE tenant_id=? AND order_id=?
                """, String.class, tenant, order);

            assertThat(state).isEqualTo("CONFIRMED");
        });
}
~~~

Helpers, projection schema và event serialization/listener là code cần implement tương ứng trong ứng dụng. Trong flow có payment/reservation, seed điều kiện hợp lệ trước `OrderConfirmed`; không dùng event giả không có tiền điều kiện để chứng minh saga đúng. Nếu chỉ test read projector, có thể seed state đã xác minh và test riêng ranh giới projection.

### 17.1. Bounded polling không có nghĩa che mọi lỗi

- Dùng `COUNT(*)` trước SELECT để không ném row-not-found liên tục.
- Nếu schema/migration sai, fail rõ thay vì retry suốt deadline.
- Không dùng `basicGet` trên queue RabbitMQ đang thuộc service listener: test có thể cướp message.
- Không dùng Kafka observer **cùng consumer group** với handler: nó có thể tranh partition.
- Đợi in-flight processing hoàn tất trước cleanup; không coi `send().get()` là completion.

### 17.2. Liveness và safety phải có assertions riêng

Projection đạt `CONFIRMED` chỉ chứng minh một trạng thái cuối. Phải thêm count successful charges/reservation state/event ledger sau mọi retries để bảo vệ safety.

## 18. Stateful HTTP payment simulator kiểm business effect

Một HTTP stub chỉ enqueue 200 responses không biết provider đã thu tiền mấy lần. Dùng stateful simulator có ledger theo `paymentIntentId`:

~~~text
POST /charges (Idempotency-Key=P):
  Nếu P đã có successful charge:
    return cùng charge reference, không tạo charge mới.
  Nếu chưa:
    tạo đúng một charge record và return reference.

Fault mode:
  Ghi charge thành công ở simulator.
  Delay/drop response để client timeout.
  Khi client retry với cùng P, trả existing charge.
~~~

Có thể implement bằng MockWebServer `Dispatcher` hoặc WireMock custom stateful extension. Với concurrent requests, dùng atomic map update (`computeIfAbsent` hoặc synchronized) để simulator không tự nhân đôi charges do race.

### 18.1. Scenario timeout sau side effect

~~~text
Given: Provider simulator có 0 charges của intent P.
When:
  App gửi charge(P).
  Provider tạo successful charge và mất response.
  App retry charge(P) với cùng idempotency key.
Then:
  Provider ledger có đúng 1 successful charge(P).
  Có thể có 2 HTTP attempts (hợp lệ).
  Order đạt outcome theo business policy.
~~~

Nếu provider thật không hỗ trợ idempotency, retry mù là nguy hiểm; cần query-by-reference hoặc reconciliation contract. Không đánh đồng “charge() gọi một lần” với “không double-charge”.

### 18.2. Ledger cục bộ không chứng minh remote state

Nếu provider đã thu tiền nhưng OrderService DB fail, local payment table có thể không ghi row. Test phải quan sát **simulator-owned ledger**, không kết luận “0 charges” chỉ từ PostgreSQL của OrderService.

## 19. Replay, duplicate và event cũ đến muộn

### 19.1. Chờ cả hai deliveries được xử lý

~~~java
String payload = serializeEvent(
        eventId, tenantId, orderId, "RESERVED", 1L);

kafka.send(TOPIC, orderId.toString(), payload)
        .get(10, TimeUnit.SECONDS);
kafka.send(TOPIC, orderId.toString(), payload)
        .get(10, TimeUnit.SECONDS);
~~~

Một processed ledger count=1 ngay sau hai sends **không chứng minh** consumer đã xử lý cả hai. Cần test-owned attempt probe theo eventId, completion signal hoặc bằng chứng consumer committed position qua cả hai offsets. Sau đó mới assert business effect đúng một, không có duplicate payment/stock changes.

### 19.2. Reordering và monotonic versions

~~~text
E2: OrderConfirmed(version=2) được xử lý trước.
E1: OrderReserved(version=1) được gửi đến muộn.
Đợi cả hai event xử lý.
Expected: projection vẫn CONFIRMED, version=2.
~~~

Nếu version 2 không hợp lệ vì payment chưa thành công, phải seed valid authoritative state trước. Version fence chỉ ngăn downgrade, không thay thế state-transition validation.

### 19.3. Conflicting duplicate IDs

Hai messages cùng eventId nhưng khác payload/tenant là một tình huống lỗi. Consumer không nên âm thầm dùng ledger eventId để bỏ qua corruption mà không theo dõi; có thể so event fingerprint, log/audit hoặc đưa vào DLT theo contract. Test phải xác minh không ghi nhầm dữ liệu tenant khác.

## 20. Trạng thái trung gian hợp lệ và trạng thái thực sự sai

Trong eventual consistency, không phải mọi replica/bảng bằng nhau ngay lập tức:

| Trạng thái | Hợp lệ khi nào? | Oracle |
| --- | --- | --- |
| PENDING, outbox chưa dispatch | DB vừa commit, relay chưa chạy | Durable outbox tồn tại |
| RESERVED, payment pending | Kho đã giữ hàng, payment đang tiến hành | Reservation ACTIVE, chưa CONFIRMED |
| Payment succeeded, order chưa CONFIRMED | Coordinator/projection chậm | Có work item có thể phục hồi |
| CONFIRMED thiếu reservation | **Sai** theo policy ví dụ | Safety violation |
| FAILED còn ACTIVE reservation | Tạm hợp lệ nếu compensation vẫn pending | Compensation work + deadline |
| FAILED, reservation ACTIVE, không còn work | **Sai** theo policy release bắt buộc | Permanent stock leak |
| Projection còn version thấp hơn | Cho phép trong eventual SLA | Bounded convergence |
| Projection bị event cũ ghi lùi | Sai nếu monotonicity là invariant | Out-of-order regression |

“Cuối cùng đúng” không biện minh một trạng thái cấm từng xảy ra. Nhưng không nên coi `PENDING` hoặc `RESERVED` là sai khi workflows vẫn đang chạy trong giới hạn đã định.

### 20.1. Phân biệt pending và stuck

Nếu payment simulator chưa trả kết quả, RESERVED có thể hợp lệ. Nếu payment đã trả FAILED và không có retry/compensation work còn tồn tại, việc order đứng vĩnh viễn ở RESERVED là liveness failure. Test cần kiểm contract recovery, không chỉ một status string.

## 21. Fault matrix theo vị trí trước/sau side effect

| Fault injection point | Rủi ro | Bất biến |
| --- | --- | --- |
| Trước PostgreSQL COMMIT | Order/outbox chưa bền | Atomic rollback |
| Sau DB COMMIT, trước Kafka relay | Pending outbox | No-loss recovery |
| Sau Kafka ACK, trước outbox mark | Replay duplicate | Effectively-once business effect |
| Consumer DB write fail trước broker ACK | Redelivery | No partial DB effect |
| Consumer DB COMMIT, offset chưa commit | Event được đọc lại | Idempotency |
| Provider đã charge, response mất | Unknown remote outcome | No double-charge |
| Kho reserve thành công, payment fail | Hàng cần trả lại | Compensation |
| Release đã thành công, response mất | Retry release | Không decrement hai lần |
| Redis lỗi sau DB commit | Read stale | Fallback/repair/TTL contract |
| Event cũ đến muộn | Projection downgrade | Version + transition checks |
| Process restart giữa saga | Durable work pending | Resume/reconciliation |
| Network partition kéo dài | Pending có thể bị kẹt | Bounded failure/degraded policy |

### 21.1. Inject sau đúng hiệu ứng

Kịch bản “provider đã thu tiền nhưng client timeout” phải để simulator **ghi successful charge trước khi** cắt/trễ HTTP response. Nếu ném exception trước request, test đang kiểm tình huống chưa hề charge — đó là case khác, cần oracle khác.

### 21.2. Không gây lỗi trên broker/container dùng chung

Stop Kafka broker, kill PostgreSQL hay chặn network chỉ khi test sở hữu resource và không phá parallel tests. Dùng dedicated Testcontainers instance, Toxiproxy hoặc test-specific fault hook. Không gọi side effects ngẫu nhiên lên production/sandbox ngoài scope.

### 21.3. DB rollback không thu hồi remote effects

Spring `@Transactional` rollback PostgreSQL nhưng không rollback email đã gửi, charge đã xử lý hoặc Kafka publish độc lập. Test cần quan sát từng system boundary và compensation policy, không chỉ exception.

## 22. Saga compensation cần kiểm hàng đã được trả

~~~mermaid
sequenceDiagram
    participant S as Order Saga
    participant I as Inventory
    participant P as Payment Stub
    participant D as PostgreSQL
    S->>I: Reserve 2 units
    I-->>S: Reservation R ACTIVE
    S->>P: Charge intent P
    P-->>S: Declined
    S->>D: COMPENSATING + durable release task
    S->>I: Release R
    I-->>S: Released / Already released
    S->>D: FAILED
~~~

### 22.1. Kịch bản retry mất response

~~~text
Given:
  Stock S total=2, reserved=0.
  Order O quantity=2.
  Payment simulator trả permanent decline.
  Release(R) thực hiện side effect thành công,
  nhưng response lần đầu bị mất.
When:
  Saga retry Release(R).
Then:
  Reservation R = RELEASED.
  Stock reserved_units = 0.
  SUM(active reservation quantity) = 0.
  Order đạt FAILED theo chính sách.
  Không có successful charge.
  Hai release attempts nhưng một business decrement.
~~~

`verify(release)` không chứng minh inventory ledger đã chuyển. Nếu inventory là một service khác, dùng stateful stub/test instance với authoritative reservation state, không mock void method rồi coi như đã trả hàng.

### 22.2. Không phải compensation nào cũng hoàn tác hoàn toàn

Refund có thể đang processing, phí giao dịch có thể không thu hồi, email gửi rồi không thể rút lại. Cần phân biệt `REFUND_REQUESTED`, `REFUNDED`, `MANUAL_REPAIR_REQUIRED` hoặc business terminal states phù hợp. Test “đã gọi refund” không chứng minh provider đã hoàn tiền.

## 23. Concurrency: những lỗi check-then-act chỉ xuất hiện khi chạy song song

~~~text
Thread A: SELECT không có order cho request K.
Thread B: SELECT không có order cho request K.
Thread A: INSERT order OA.
Thread B: INSERT order OB.
~~~

`UNIQUE(tenant_id,request_id)` tại PostgreSQL là hàng rào chịu được concurrent inserts. API phải xử lý unique conflict/race bằng một outcome idempotency hợp lệ, không trả duplicate business effect.

### 23.1. Barrier thay Thread.sleep

~~~java
ExecutorService pool = Executors.newFixedThreadPool(2);
CountDownLatch ready = new CountDownLatch(2);
CountDownLatch go = new CountDownLatch(1);

UUID tenant = UUID.randomUUID();
UUID request = UUID.randomUUID();
List<Future<CommandResult>> responses = new ArrayList<>();

try {
    for (int i = 0; i < 2; i++) {
        responses.add(pool.submit(() -> {
            ready.countDown();
            if (!go.await(5, TimeUnit.SECONDS)) {
                throw new AssertionError("Barrier timeout");
            }
            return invokeCreateApi(tenant, request);
        }));
    }

    assertThat(ready.await(5, TimeUnit.SECONDS)).isTrue();
    go.countDown();

    for (Future<CommandResult> response : responses) {
        assertAllowedOutcome(
            response.get(10, TimeUnit.SECONDS));
    }

    assertThat(countCommittedOrders(tenant, request))
        .isEqualTo(1);
} finally {
    go.countDown();
    pool.shutdownNow();
    pool.awaitTermination(5, TimeUnit.SECONDS);
}
~~~

Đây là skeleton có `CommandResult`/helpers và imports cần triển khai. Một request có thể trả 200/202 idempotent replay, hoặc 409 conflict theo contract. Đừng ép cả hai phải trả 201 rồi làm test sai oracle. Sau khi hai requests settle, còn phải kiểm outbox/charge ledger để đảm bảo không có effect ngoài transaction dù chỉ một order row được commit.

### 23.2. Race giữ unit hàng cuối cùng

Seed stock S total=1, reserved=0. Hai orders khác nhau cùng reserve 1 unit:

- Tối đa một ACTIVE reservation.
- `0 <= reserved_units <= 1` và bằng tổng ACTIVE ledger.
- Order thắng đi tiếp; order thua không CONFIRMED.
- Nếu business bắt buộc reserve trước payment, order thua không bị charge.
- Không có duplicate outbox/payment effect từ rejected request.

Hai orders dùng hai SKU khác nhau **không kiểm tra race** tranh cùng nguồn khan hiếm.

## 24. Read model và Redis: hội tụ không đồng nghĩa linearizability

### 24.1. Định nghĩa read consistency cần bảo vệ

- **Eventual consistency:** read model có thể cũ rồi hội tụ theo thời gian.
- **Read-your-writes:** client vừa ghi có cách đọc kết quả của chính mình.
- **Monotonic reads:** client không bị chuyển ngược từ version mới về cũ.
- **Strong consistency:** một read sau write theo thứ tự toàn cục nhìn thấy state mới; cache-aside thông thường không đảm bảo điều này.

~~~text
PostgreSQL order O: CONFIRMED version 3
Read model:          RESERVED version 2
After event handling (within test deadline):
  GET /orders/O → CONFIRMED version >= 3
Then deliver a late event version 2:
  GET /orders/O must not downgrade
~~~

Test cần observe projection/API và authoritative source. Một assertion GET đúng ngay sau event v3 chưa chứng minh late event v2 không thể ghi đè.

### 24.2. Stale cache repopulation race

~~~text
Reader R1 Redis miss → SELECT DB version 2 → pause.
Writer COMMIT DB version 3 → Redis DEL.
Reader R1 resumes → SET Redis version 2.
Next reader GET Redis version 2 (stale).
~~~

Invalidate sau commit không tự chặn race này. Nếu policy yêu cầu monotonic reads, dùng generation/version-aware cache write, fencing hoặc bypass/authoritative read theo trường hợp. Test deterministic với barrier giữa SELECT và cache SET rồi verify effect, không chỉ mock `@CacheEvict`.

### 24.3. Tenant/resource scope

Một event/Redis key/read projection cần giữ tenant ID và object ID theo trust boundary. Event của tenant B không được mutate row tenant A bằng một order ID khai sai. Kiểm negative qua consumer DB changes và HTTP authorization; không chỉ dựa vào token hợp lệ hay một tenant path do caller cung cấp.

## 25. Kiểm no-loss bằng durable work lifecycle

Một command đã commit nhưng chưa terminal cần một đường tiếp tục:

~~~text
Committed order PENDING
  → undispatched outbox record
  → Kafka record accepted
  → consumer processing / retry / DLT
  → compensation or reconciliation task
  → terminal CONFIRMED / REJECTED / FAILED
~~~

Không nhất thiết ở mọi thời điểm một order đều có outbox row pending: row có thể được mark dispatched/archived khi message đã được nhận, hoặc task đã chuyển tới state khác. **No-loss oracle phải theo state machine của durable work**, không chỉ `COUNT(outbox)=1`.

### 25.1. Crash sau Kafka ACK trước outbox mark

1. Seed committed order + outbox E.
2. Cho relay publish E tới Kafka thành công.
3. Dừng relay tại checkpoint trước `dispatched_at` update.
4. Restart relay và xác nhận E có thể được gửi lại.
5. Chờ consumer xử lý hoặc skip **cả hai deliveries**.
6. Assert đúng một business effect, outbox progress và không stuck work.

Nếu fault hook ném exception **trước** Kafka send, test không mô phỏng đúng failure window này.

### 25.2. Poison event phải có recovery contract

Event sai schema hoặc tenant invalid cần retry bounded, DLT/quarantine/audit theo policy. Không để vô hạn requeue chặn toàn partition/queue. Đặt DLT/retry topic riêng cho scenario; test không thể dùng shared `orders.dlt` rồi nhầm poison messages của test khác.

## 26. Observability gắn với bất biến chứ không chỉ số lần gọi

Một trace có giá trị cần liên kết cùng một ý định nghiệp vụ xuyên các thành phần:

~~~text
trace=it-42 tenant=T request=K order=O event=E
phase=order-db-commit status=PENDING version=0
phase=outbox-relay-attempt event=E
phase=kafka-ack topic=it.orders.X partition=0 offset=12
phase=inventory-reserve-success reservation=R quantity=2
phase=payment-attempt intent=P attempt=2
phase=payment-result providerRef=CR success=true
phase=order-db-commit status=CONFIRMED version=3
phase=projection-applied version=3
~~~

Khi test thất bại, log “`handler called`” không trả lời được event nào đã được xử lý, đã commit chưa, hay provider có thu tiền hai lần. Nên quan sát:

- **Idempotency key:** nhóm những requests cùng ý định.
- **Event ID và version:** xác định replay/out-of-order.
- **Order/tenant/SKU/intent:** scope dữ liệu và bảo vệ cross-tenant.
- **DB transaction outcome:** commit/rollback, version trước/sau.
- **Broker coordinates:** topic/group/partition/offset hoặc queue/delivery tag.
- **Remote provider reference:** phát hiện success bên ngoài dù local DB fail.
- **Outbox age/retry status:** khả năng tiếp tục workflow.
- **Projection version và lag:** eventual convergence.

Không log raw JWT, credentials, payment card data, khách hàng thật hoặc payload nhạy cảm. Synthetic test IDs phù hợp hơn PII.

### 26.1. Các metrics gợi ý

| Metric | Bất biến được giám sát |
| --- | --- |
| Idempotent request conflicts/duplicates suppressed | Một order per request |
| Inventory reservation conflicts | Không oversell |
| Successful charge count per intent | Không double-charge |
| Invalid state transition rejected | Valid confirmation |
| Outbox pending age/backlog | No-loss/liveness |
| Saga terminal latency | Progress |
| Stale event versions discarded | Monotonicity |
| Projection lag | Eventual convergence |
| DLT/poison message rate | Recoverability |
| Unauthorized tenant event attempts | Tenant safety |

Một metric đếm 0 violations không tự chứng minh toàn hệ thống đúng nếu instrumentation chưa bao mọi paths. Trong test, **independent DB/provider assertions** vẫn là nguồn bằng chứng chính.

## 27. Kết hợp nhiều cấp test trong CI

| Tầng | Trường hợp nên chạy | Đặc điểm |
| --- | --- | --- |
| Unit/state-machine | Valid/invalid transitions | Nhanh, không DB |
| Database integration | Unique key, stock CAS, outbox atomicity | PostgreSQL Testcontainers |
| Broker integration | Kafka duplicate, replay, retry/DLT | Kafka + PostgreSQL |
| HTTP provider contract | Timeout after charge, idempotent retry | Stateful local stub |
| Selected full flow | API → outbox → Kafka → payment/inventory → projection | Chậm hơn, bằng chứng end-to-end |
| Fault injection | Crash relay, Redis outage, stuck compensation | Cần owned resources |
| Long-running/soak | High concurrency, rebalances/restarts | Tách stage theo rủi ro |

Không cần mọi unit test dựng Kafka/Redis. Ngược lại, không thay tất cả integration tests bằng Mockito và chỉ nhìn coverage dòng code. **Chọn bất biến cần bảo vệ và tối thiểu những ranh giới phải dùng thật.**

### 27.1. Readiness rồi mới đưa event vào hệ thống

~~~text
1. Start owned PostgreSQL/Kafka/Redis/HTTP stub.
2. Wait database migrations, topic metadata, listener assignment.
3. Inject dynamic endpoints trước Spring context startup.
4. Commit synthetic fixture.
5. Trigger request/event với correlation ID.
6. Poll business outcome trong deadline.
7. Assert safety từ authoritative sources.
8. Stop owned background work.
9. Cleanup owned rows/keys/topics/stub state.
10. Close Spring context/containers đúng lifecycle.
~~~

Spring TestContext có thể cache ApplicationContext, trong khi static JUnit `@Container` dừng sau class. Cần container lifetime khớp context lifetime hoặc context riêng. Không dùng `@DirtiesContext` thay cleanup DB fixtures.

### 27.2. Test discovery và artifacts

Với Maven Failsafe, tên `*IT` phải được execution nhận trong phase `integration-test`/`verify`. Nếu 0 integration tests được phát hiện mà build vẫn success, không có bất biến nào được bảo vệ. Lưu JUnit reports, broker logs, query snapshots theo owned IDs, provider stub journal và failure trace đã redacted. Nếu một eventual assertion timeout, báo **last state** (PENDING/RESERVED), eventId và outbox/consumer status để tìm đúng failure window.

### 27.3. CI deadline không phải production SLO

Deadline 10–20 giây trong Testcontainers là ngưỡng kỹ thuật để tránh job treo, không tự chứng minh real-world latency SLO. Nên đo latency thực ở production/staging theo contract và có kiểm soát riêng. Khi CI thiếu CPU gây flaky, điều chỉnh resource/readiness hợp lý thay vì dùng unbounded polling.

## 28. Các phản mẫu cần loại bỏ

| Phản mẫu | Rủi ro | Hướng kiểm chứng tốt hơn |
| --- | --- | --- |
| `verify(kafkaTemplate).send` | Broker có thể chưa nhận | Producer ack + consumer outcome |
| `verify(paymentGateway).charge` | Remote side effect chưa/đã lặp | Stateful provider ledger |
| `verify(inventory.release)` | Hàng chưa chắc được trả | Reservation ledger + counter |
| Chỉ assert HTTP 202 | Async chưa xử lý | Bounded terminal outcome |
| Chỉ assert final CONFIRMED | Có thể double-charge trước đó | Successful-charge event history |
| Query theo returned orderId | Có thể có duplicate order ID khác | Count theo requestId |
| Chỉ query local payment DB | Provider đã charge nhưng app chưa ghi | Remote simulator reference |
| Assert ledger=1 ngay sau second send | Duplicate đang pending | Completion/attempt evidence |
| Chỉ test event v2, không gửi v1 đến muộn | Bỏ sót state downgrade | Reordering test |
| Chỉ test requests tuần tự | Bỏ sót check-then-act race | Concurrent barriers |
| `Thread.sleep` thay readiness | CI timing ngẫu nhiên | Assignment + bounded polling |
| Dùng test-managed transaction bao cả async flow | Fixture/commit bị che | Seed committed, observe separately |
| Dùng Redis mock trong cache convergence | Không kiểm stale fill/network | Real Redis Testcontainer |
| Shared topic/group giữa tests | Rò messages và offsets | Namespace theo class/run |
| Delete fixture khi listener còn hoạt động | Late writes tái tạo dữ liệu | Stop work trước cleanup |
| Global topic deletion/DB truncate | Phá tests khác | Exact ownership registry |
| Chỉ check version, bỏ transition policy | Event mới vẫn có thể đưa state sai | Atomic transition guard |
| Bắt mọi exception rồi báo SUCCESS | Che partial failure | Policy outcome và failure states rõ |
| Bỏ qua negative/failure paths | Happy path không đủ | Fault matrix theo risk |
| Thấy metric 0 rồi kết luận correctness | Instrumentation có thể thiếu | Independent authoritative checks |

## 29. Bài tập thực hành

### Bài 1 — Mock pass, invariant fail

Order CONFIRMED, cả `reserve()` và `charge()` mocks từng được gọi, nhưng inventory ledger không có ACTIVE reservation.

**Yêu cầu:** viết oracle phải quan sát nguồn nào. **Gợi ý:** trạng thái order, reservation authoritative và payment ledger.

### Bài 2 — Hai POST cùng Idempotency-Key

Cùng tenant/request ID nhưng hai HTTP requests đồng thời.

**Yêu cầu:** thiết kế latches, response contract và SQL COUNT. **Gợi ý:** database unique constraint, idempotent replay/409 và outbox cardinality.

### Bài 3 — Một unit hàng, hai orders

Hai đơn cạnh tranh một SKU có total=1.

**Yêu cầu:** xác minh không oversell ngay cả khi cả hai read stock cùng lúc. **Gợi ý:** guarded UPDATE, transaction ledger, final count và order outcome.

### Bài 4 — Provider thành công nhưng response timeout

Lần charge đầu xử lý xong nhưng trả timeout; client retry.

**Yêu cầu:** stub phải lưu gì? **Gợi ý:** idempotency key và successful charge reference; distinguish attempts from effects.

### Bài 5 — DB commit rồi crash trước Kafka send

Order/outbox committed, relay chưa gửi.

**Yêu cầu:** test no-loss sau restart. **Gợi ý:** pending outbox và eventual consumer state, không đòi Kafka tức thì.

### Bài 6 — Kafka send rồi crash trước outbox mark

Relay gửi thành công, restart phát lại event.

**Yêu cầu:** kiểm duplicate và invariant. **Gợi ý:** đợi cả deliveries, processed-event ledger và business effect đúng một.

### Bài 7 — Offset commit trước DB

Consumer committed offset rồi DB rollback.

**Yêu cầu:** bất biến nào bị phá? **Gợi ý:** no-loss/liveness, cần retry/recovery architecture.

### Bài 8 — Old event ghi lùi read projection

Version 2 CONFIRMED rồi nhận version 1 RESERVED.

**Yêu cầu:** oracle và timing. **Gợi ý:** chờ cả hai handlers rồi verify version/state không lùi.

### Bài 9 — Release timeout sau khi đã trả hàng

Inventory release side effect thành công nhưng response mất, saga retry.

**Yêu cầu:** bảo vệ điều gì? **Gợi ý:** counter giảm một lần, reservation RELEASED, terminal order hợp lệ.

### Bài 10 — Redis stale repopulation

Reader đọc DB version 2 trước commit; writer commit version 3 và DEL; reader ghi lại v2.

**Yêu cầu:** dựng race deterministic. **Gợi ý:** hook sau DB read trước Redis SET, version fence/generation.

### Bài 11 — Payment simulator chỉ trả 200

Mockito/Web stub luôn success nhưng không có ledger.

**Yêu cầu:** test còn thiếu điều gì? **Gợi ý:** stateful remote-effect simulator, fault after charge and retry.

### Bài 12 — Từng vượt stock rồi đã bù trừ

Hai reservations ACTIVE khi stock có một unit; một reservation được RELEASED trước khi test kết thúc.

**Yêu cầu:** vì sao final reserved=1 chưa đủ? **Gợi ý:** safety đã bị phá ở intermediate state; dùng guarded DB transaction/concurrency.

### Bài 13 — Event khác tenant

Event mang tenant A và order ID B, consumer có privileged DB account.

**Yêu cầu:** test gì để không cross-tenant write? **Gợi ý:** scoped SQL, source trust và negative no-side-effect assertion.

### Bài 14 — Read model timeout nhưng Kafka send đã ACK

Projection chưa CONFIRMED khi deadline hết.

**Yêu cầu:** cần thu những bằng chứng nào? **Gợi ý:** outbox pending, Kafka coordinates/assignment, consumer exceptions, DB state, provider ledger.

### Bài 15 — Một E2E test chỉ assert 200

Team chạy một full-flow test tốn nhiều giây, chỉ kiểm HTTP status.

**Yêu cầu:** đề xuất ma trận test theo bất biến. **Gợi ý:** state-machine unit, DB atomicity, Kafka duplicate, provider idempotency, selected full end-to-end.

## 30. Checklist xác minh bất biến nghiệp vụ

- [ ] Bất biến được viết bằng scope, điều kiện và mốc thời gian rõ.
- [ ] Phân biệt safety, liveness, convergence và monotonicity.
- [ ] Xác định authoritative source của order, inventory, payment và outbox.
- [ ] Không dùng invocation count làm oracle business effect.
- [ ] Phân biệt DB COMMIT, producer ACK, consumer ACK/offset và Redis update.
- [ ] UNIQUE/CHECK/CAS hoặc transaction guards phù hợp bất biến dữ liệu.
- [ ] Ledger idempotency và business write dùng cùng DB transaction khi cần.
- [ ] Không hứa một local transaction bao Kafka, Redis hoặc HTTP provider.
- [ ] Outbox intent được commit cùng business record.
- [ ] Test relay crash trước/ sau broker ack theo đúng failure point.
- [ ] Consumer duplicate không tăng business effect.
- [ ] Test duplicate chờ cả processing attempts trước final assertions.
- [ ] Out-of-order events có version và state-transition guard.
- [ ] No-oversell test tranh đúng một SKU khan hiếm.
- [ ] Payment test phân biệt HTTP attempts và successful charges.
- [ ] Provider side effect thành công nhưng response mất có case riêng.
- [ ] Compensation idempotent, stock và ledger đúng sau retry.
- [ ] Projection/API hội tụ trong deadline đã công bố.
- [ ] Nếu yêu cầu monotonic read, test stale Redis refill race.
- [ ] Tenant/resource scope được giữ trong Kafka events/SQL/read model.
- [ ] Negative operation không có outbox/charge/stock side effect trái phép.
- [ ] Test fixture dùng tenant/request/event/order/payment IDs riêng.
- [ ] Testcontainers và listeners ready trước produce khi cần.
- [ ] Không có test-managed transaction che dữ liệu chưa commit ở consumer.
- [ ] Polling read-only không tranh Rabbit queue/Kafka consumer group.
- [ ] Fault injection nằm đúng trước/sau business side effect.
- [ ] Cleanup stop background tasks trước khi xóa rows/topics.
- [ ] CI không cấp production provider credentials hoặc gọi thật ngoài scope.
- [ ] Failure logs có eventId/requestId/orderId và last known state.
- [ ] JUnit/CI thực sự chạy `*IT` tests, không 0 tests xanh giả.
- [ ] Không tăng deadline vô hạn để che deadlock/stuck saga.
- [ ] Kết luận correctness giới hạn ở topology và scenarios đã kiểm.

## 31. Tổng kết

**Xác minh bất biến nghiệp vụ là chuyển từ “hàm nào đã được gọi?” sang “trạng thái và tác động nào thực sự được commit, bao nhiêu lần, ở hệ thống nào và sau mốc thời gian nào?”.** Trong hệ thống phân tán, send thành công không đồng nghĩa consumer đã commit, payment chưa double-charge hay read model đã hội tụ.

Hãy xác định bất biến trước: một order cho request key, không oversell, không double-charge, không xác nhận sai, không mất durable work, không ghi lùi projection và đạt terminal outcome đúng hạn. Chọn oracle độc lập phù hợp: PostgreSQL constraint/ledger, transactional outbox, Kafka, stateful HTTP simulator, Redis và HTTP read API.

Với JUnit, Spring TestContext, Testcontainers, bounded polling và deterministic concurrency/fault injection, bộ integration test có thể chứng minh **dữ liệu và hiệu ứng nghiệp vụ quan trọng vẫn đúng theo contract dù có retry, duplicate, delay, rollback, crash và message đến không theo thứ tự**. Đó là nền tảng của kiểm thử nhất quán phân tán đáng tin cậy trong CI.
