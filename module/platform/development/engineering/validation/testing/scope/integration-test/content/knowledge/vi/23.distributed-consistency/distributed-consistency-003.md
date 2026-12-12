# Transactional outbox và quá trình chuyển sự kiện đến broker

> **Chương:** Nhất quán phân tán  
> **Module:** VALIDATION_TESTING_SCOPE_INTEGRATION_TEST  
> **Phạm vi học tập:** Thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài; sử dụng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để có bộ test ổn định trong CI.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích bài toán **dual write** khi một request vừa ghi PostgreSQL vừa phát Kafka event; phân biệt **mất sự kiện**, **sự kiện ma**, **phát trùng** và **thứ tự bị đảo**.
2. Thiết kế **transactional outbox** để lưu thay đổi nghiệp vụ và **ý định phát sự kiện** trong **cùng một transaction cơ sở dữ liệu**, rồi chuyển event sang broker bằng publisher riêng.
3. Mô tả trạng thái **PENDING → IN_FLIGHT → PUBLISHED**, cách claim theo batch với **FOR UPDATE SKIP LOCKED**, lease/timeout, retry/backoff, conditional acknowledgment và phục hồi sau process crash.
4. Hiểu giới hạn **at-least-once delivery**, **Kafka producer acknowledgments**, trường hợp không biết chắc outcome, **consumer inbox/idempotency**, aggregate ordering và version check.
5. So sánh **polling publisher** với **Change Data Capture (CDC)/Debezium**, biết khi nào phải kiểm thử connector, transaction log, checkpoint và schema evolution.
6. Viết **JUnit/Spring TestContext/Testcontainers** để chứng minh một giao dịch thành công hay rollback tạo đúng outbox row, publisher thực sự gửi Kafka record, consumer xử lý không trùng và các trường hợp cạnh tranh không phá invariant.
7. Lập kế hoạch failure injection, observability, dữ liệu fixture, cleanup, CI và vận hành outbox backlog mà không tự tuyên bố đã đạt exactly-once toàn hệ thống.

## 1. Bài toán dual write: một request, hai hệ thống độc lập

Giả sử Inventory Service nhận:

~~~http
POST /v1/reservations
Content-Type: application/json

{
  "orderId": "ORD-501",
  "sku": "SKU-42",
  "quantity": 2
}
~~~

Nó phải:

- Trừ **available** ở PostgreSQL và ghi reservation để giữ hàng.
- Phát **ReservationConfirmed** lên Kafka để Order Service cập nhật đơn hàng.

Một cách viết ngây thơ:

~~~java
@Transactional
public Reservation reserve(ReserveCommand command) {
    Reservation saved = repository.save(...);
    kafkaTemplate.send("reservations.confirmed", saved.orderId(), ...);
    return saved;
}
~~~

**@Transactional** thường bảo vệ transaction của **PostgreSQL**. Lệnh **KafkaTemplate.send(...)** không tự trở thành một thao tác atomic cùng transaction SQL chỉ vì nó nằm trong method. Hai tài nguyên có các đường commit, lỗi mạng và lifecycle riêng.

### 1.1. DB commit trước, Kafka gửi sau: nguy cơ mất sự kiện

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Inventory Service
    participant DB as PostgreSQL
    participant K as Kafka
    C->>S: POST reserve
    S->>DB: BEGIN, UPDATE stock, INSERT reservation
    DB-->>S: COMMIT thành công
    Note over S: Process crash trước khi Kafka send
    S-xK: Không publish được event
    Note over DB,K: DB có reservation, Kafka không có event
~~~

Đây là lỗi **missing event**: Order Service có thể không bao giờ biết reservation đã được tạo. Retry của HTTP client có thể giúp trong một số trường hợp, nhưng không thể là cơ chế đảm bảo: client có thể đã nhận response thành công hoặc không retry.

### 1.2. Kafka gửi trước, DB commit sau: nguy cơ sự kiện ma

~~~mermaid
sequenceDiagram
    participant S as Inventory Service
    participant K as Kafka
    participant DB as PostgreSQL
    S->>K: publish ReservationConfirmed
    K-->>S: broker acknowledgment
    S->>DB: UPDATE stock, INSERT reservation
    DB-->>S: ROLLBACK vì constraint/timeout
    Note over K,DB: Kafka có event, DB không có reservation
~~~

Đây là **ghost event**: consumer thấy thông báo về hành động chưa từng commit. Kafka acknowledgment không thể tự buộc PostgreSQL rollback một event đã lưu vào broker.

### 1.3. Retry không tự giải quyết dual write

Nếu database đã commit nhưng HTTP response hoặc Kafka ACK bị mất, hệ thống không luôn biết một thao tác đã thành công hay chưa. Một retry “gửi lại toàn bộ command” có thể làm **trừ stock hai lần** nếu thiếu idempotency. Một retry “chỉ gửi lại event” có thể gây **duplicate Kafka record**.

**Hai cơ chế khác nhau phải phối hợp:**

1. **Transactional outbox:** ghi ý định phát sự kiện **atomically cùng business state** trong database.
2. **Idempotency:** khiến việc **chạy lại command** hoặc **xử lý lại event** không nhân đôi side effects.

## 2. Transactional outbox thực sự bảo đảm điều gì?

### 2.1. Ý tưởng cốt lõi

Thay vì gửi Kafka bên trong business transaction, Inventory Service ghi vào bảng **outbox_events**:

~~~text
BEGIN PostgreSQL TRANSACTION
  UPDATE stock
  INSERT reservation
  INSERT outbox_events(eventId, eventType, aggregateId, payload)
COMMIT PostgreSQL

Outbox publisher (quy trình riêng)
  SELECT outbox chưa chuyển
  SEND event → Kafka
  Nhận broker ACK
  UPDATE outbox = PUBLISHED
~~~

Nếu PostgreSQL transaction rollback, cả reservation và outbox insert **cùng rollback**. Nếu commit thành công, outbox row còn đó để publisher tiếp tục sau crash/restart, miễn là dữ liệu DB được giữ bền vững và publisher có cơ chế retry/giám sát.

~~~mermaid
flowchart LR
    API[HTTP command] --> TX[PostgreSQL transaction]
    TX --> STOCK[(Stock & reservation)]
    TX --> OUTBOX[(Outbox event)]
    OUTBOX --> POLLER[Polling publisher]
    POLLER --> K[(Kafka broker)]
    K --> CONSUMER[Order consumer]
    CONSUMER --> INBOX[(Inbox + Order state)]
~~~

Các mũi tên từ transaction đến stock và outbox biểu diễn **cùng một commit**, còn chuyển outbox sang Kafka là **bước bất đồng bộ tách rời**.

### 2.2. Bảng bất biến cần kiểm tra

| Bất biến | Ý nghĩa | Bằng chứng integration test |
|---|---|---|
| **Committed business write ⇒ có outbox intent** | Reservation thành công luôn có row outbox tương ứng | Đọc PostgreSQL sau commit |
| **Rolled-back write ⇒ không có outbox intent** | Lỗi không tạo ghost event | Đọc cả stock/reservation/outbox |
| **Event ID ổn định qua retry** | Publisher không cấp ID mới khi gửi lại cùng intent | So sánh eventId DB/Kafka |
| **Không xóa intent trước broker ACK** | Lỗi publish không làm mất event | Tạo publish failure, kiểm tra row còn retryable |
| **ACK rồi crash ⇒ có thể phát lại** | Không claim exactly-once | Tạo ambiguous acknowledgment test |
| **Consumer idempotent** | Event trùng không tạo side effect trùng | Replay cùng eventId, assert DB đích |
| **Ordering có policy** | Event cũ không ghi đè state mới | Kiểm tra version/sequence per aggregate |
| **Không dùng Redis/Kafka làm transaction authority** | Invariant stock nằm tại PostgreSQL | Test concurrent commands với DB thật |

### 2.3. Delivery semantics: tối thiểu phải nói đúng

Transactional outbox thường được sử dụng để đạt **at-least-once publication** khi publisher liên tục chạy, broker/DB cuối cùng phục hồi và có retry đủ lâu:

- Không bỏ qua một outbox row đã commit chỉ vì process crash giữa DB và broker.
- Có khả năng **gửi trùng** khi publisher không biết chắc broker đã nhận hay chưa.
- Có **độ trễ** giữa DB commit và consumer nhìn thấy event.
- Không có distributed ACID transaction tự động giữa PostgreSQL, Kafka và database consumer.

**Không tuyên bố "exactly once end-to-end"** chỉ vì có outbox, Kafka idempotent producer hoặc Kafka transactions. Mỗi cơ chế đảm bảo một phạm vi khác nhau.

## 3. Hợp đồng nghiệp vụ và event envelope

### 3.1. Đặt tên event theo sự kiện đã xảy ra

Với lệnh giữ hàng, event nên phản ánh một sự kiện nghiệp vụ đã được commit:

~~~json
{
  "eventId": "018ecb67-eab7-7e2c-8c97-b7d3d2cc0101",
  "eventType": "inventory.reservation.confirmed",
  "schemaVersion": 1,
  "aggregateType": "Stock",
  "aggregateId": "tenant-A:SKU-42",
  "aggregateVersion": 8,
  "occurredAt": "2026-12-12T03:15:00Z",
  "tenantId": "tenant-A",
  "data": {
    "reservationId": "a364234d-5f0a-4ee3-9560-d62539b8d028",
    "orderId": "ORD-501",
    "sku": "SKU-42",
    "quantity": 2,
    "remaining": 1
  }
}
~~~

Đây là event JSON **minh họa**, UUID/timestamp chỉ phục vụ giải thích. Production nên chọn schema, names, versioning và dữ liệu cá nhân theo contract giữa producer/consumer.

| Trường | Vì sao cần |
|---|---|
| **eventId** | Khóa dedup/idempotency ở consumer; không thay mỗi lần publisher retry |
| **eventType** | Cho consumer biết loại business fact |
| **schemaVersion** | Tiến hóa payload có kiểm soát |
| **aggregateType/aggregateId** | Routing/partitioning, đối chiếu và truy vết |
| **aggregateVersion** | Xác định thứ tự logic của state một aggregate khi có policy |
| **occurredAt** | Thời điểm business fact được ghi nhận, không đồng nghĩa send time |
| **tenantId** | Hỗ trợ routing/authorization nếu được phép; cần validation ở consumer |
| **data** | Chỉ chứa field consumer thật sự cần |

Không đưa **password, JWT, refresh token, API key, thông tin thanh toán nhạy cảm** hoặc toàn bộ JPA entity vào event chỉ vì serializer có thể chuyển sang JSON.

### 3.2. Event key trên Kafka

Một Kafka record có thể có:

~~~text
topic = inventory.events.v1
key   = tenant-A:SKU-42
value = JSON event envelope
header event-id = 018ecb67-...
~~~

Nếu dùng cùng **aggregateId** làm Kafka key, những records của cùng aggregate thường được đưa vào **cùng partition** trong một topic theo partitioner/key routing ổn định. Kafka bảo toàn **thứ tự record trong partition**, nhưng thứ tự send của các publisher phải được kiểm soát riêng.

**Cùng key không tự bảo đảm đúng aggregate order** nếu nhiều poller có thể publish version 9 trước version 8. Thứ tự bắt đầu từ **nguồn tạo event và bộ publisher**, không chỉ từ Kafka.

### 3.3. Idempotency của command khác idempotency của event

- **Command key:** **tenantId + orderId** có thể nhận diện request giữ hàng đã xử lý. Constraint UNIQUE bảo đảm không giữ hai lần.
- **Event key:** **eventId** nhận diện một business fact đã tạo ra khi command commit. Hai lần publish **cùng eventId** phải được consumer xử lý như replay.
- **Aggregate version:** dùng để so sánh thứ tự state của một entity. Không thay cho eventId nếu một aggregate version có thể sinh nhiều event types hoặc nhiều intents.

Một hệ thống có thể dùng cả ba trong các bảng/records khác nhau để giải quyết **ba dạng trùng/lệch thứ tự**.

## 4. Thiết kế schema PostgreSQL cho business state và outbox

### 4.1. Bảng nguồn sự thật: stock và reservation

Giả định migration SQL đã được quản lý qua Flyway hoặc Liquibase:

~~~sql
CREATE TABLE inventory_stock (
    tenant_id VARCHAR(80) NOT NULL,
    sku VARCHAR(100) NOT NULL,
    available INTEGER NOT NULL CHECK (available >= 0),
    version BIGINT NOT NULL DEFAULT 0,
    PRIMARY KEY (tenant_id, sku)
);

CREATE TABLE reservations (
    reservation_id UUID PRIMARY KEY,
    tenant_id VARCHAR(80) NOT NULL,
    order_id VARCHAR(100) NOT NULL,
    sku VARCHAR(100) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    status VARCHAR(24) NOT NULL
        CHECK (status IN ('RESERVED', 'CANCELLED')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    CONSTRAINT uq_reservations_tenant_order
        UNIQUE (tenant_id, order_id),
    CONSTRAINT fk_reservation_stock
        FOREIGN KEY (tenant_id, sku)
        REFERENCES inventory_stock(tenant_id, sku)
);
~~~

Trong bài, **tenant_id + sku** xác định aggregate stock. Nếu domain của hệ thống định nghĩa aggregate theo reservation hoặc order thay vì stock, phải chọn **aggregateId/version** tương ứng nhất quán với ordering policy.

### 4.2. Bảng outbox phục vụ polling publisher

~~~sql
CREATE TABLE outbox_events (
    event_id UUID PRIMARY KEY,
    tenant_id VARCHAR(80) NOT NULL,
    aggregate_type VARCHAR(80) NOT NULL,
    aggregate_id VARCHAR(200) NOT NULL,
    aggregate_version BIGINT NOT NULL,
    event_type VARCHAR(140) NOT NULL,
    schema_version INTEGER NOT NULL CHECK (schema_version > 0),
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),

    status VARCHAR(20) NOT NULL DEFAULT 'PENDING'
        CHECK (status IN ('PENDING', 'IN_FLIGHT', 'PUBLISHED', 'DEAD')),
    delivery_attempts INTEGER NOT NULL DEFAULT 0
        CHECK (delivery_attempts >= 0),
    next_attempt_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    lease_owner VARCHAR(120),
    lease_until TIMESTAMPTZ,
    published_at TIMESTAMPTZ,
    last_error_code VARCHAR(80),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);

CREATE INDEX idx_outbox_pending
    ON outbox_events(next_attempt_at, created_at, event_id)
    WHERE status = 'PENDING';

CREATE INDEX idx_outbox_expired_leases
    ON outbox_events(lease_until, created_at, event_id)
    WHERE status = 'IN_FLIGHT';

CREATE INDEX idx_outbox_aggregate
    ON outbox_events(aggregate_type, aggregate_id, aggregate_version);
~~~

**Không dùng lại tên bảng outbox trong cùng project nếu đã có một bảng do Debezium quản lý với schema và retention khác.** Mẫu trên dành cho **polling với trạng thái/lease**, còn CDC outbox router thường dựa trên các **INSERT append-only** và config chuyển đổi sự kiện riêng.

### 4.3. Trạng thái outbox

~~~mermaid
stateDiagram-v2
    [*] --> PENDING: INSERT cùng business COMMIT
    PENDING --> IN_FLIGHT: Claim + lease trong DB transaction
    IN_FLIGHT --> PUBLISHED: Kafka ACK và update owner hợp lệ
    IN_FLIGHT --> PENDING: Publish lỗi + retry/backoff
    IN_FLIGHT --> IN_FLIGHT: Lease hết, worker khác reclaim
    IN_FLIGHT --> DEAD: Lỗi không thể phục hồi / vượt chính sách retry
    DEAD --> PENDING: Operator replay được kiểm soát
    PUBLISHED --> [*]: Retention/archival policy
~~~

Ý nghĩa:

- **PENDING:** một intent đã commit, chờ publisher.
- **IN_FLIGHT:** một worker đã claim row, có owner và deadline lease. Không đồng nghĩa broker nhận.
- **PUBLISHED:** worker đã nhận Kafka send acknowledgment thành công và **đã cập nhật row DB**.
- **DEAD:** bị cách ly sau lỗi không tự retry theo policy; cần alert và quy trình replay. Không phải event đã được Kafka nhận.

**Không xóa row ngay khi claim**. Nếu worker crash trước khi broker ACK, row phải còn để reclaim/retry. Một row **PUBLISHED** cũng cần retention đủ dài cho audit/troubleshooting và tránh phình bảng.

### 4.4. Outbox row phải có ID ổn định và payload bất biến

**eventId** nên được tạo **một lần khi transaction nghiệp vụ quyết định phát event**. Publisher đọc lại chính payload/eventId đó để gửi; không thay eventId hoặc JSON dựa theo thời điểm retry. Nếu serializer/payload schema thay đổi khi deploy, các row pending từ phiên bản cũ vẫn cần được gửi theo contract tương thích.

**Không để một field mutable trong business entity bị load lại và ghi đè payload cũ** khi retry: event **ReservationConfirmed** phải diễn tả reservation tại lúc commit tương ứng, không âm thầm thành sự kiện của trạng thái hiện tại.

## 5. Business transaction: ghi reservation và outbox atomically

### 5.1. Data transfer objects và business exceptions

Ví dụ dùng **Spring Boot 3.x**, **Spring JDBC**, **PostgreSQL**, **Jackson**, Java records và transaction manager phù hợp:

~~~java
import java.util.UUID;

record ReserveCommand(
    String tenantId,
    String orderId,
    String sku,
    int quantity
) {}

record ReservationReceipt(
    UUID reservationId,
    String tenantId,
    String orderId,
    String sku,
    int quantity,
    String status
) {}

record StockAfterWrite(int available, long version) {}

class OutOfStockException extends RuntimeException {
    OutOfStockException(String sku) {
        super("Insufficient stock for SKU: " + sku);
    }
}

class IdempotencyConflictException extends RuntimeException {
    IdempotencyConflictException(String orderId) {
        super("orderId already used with another payload: " + orderId);
    }
}
~~~

**Quan trọng:** **tenantId** trong một HTTP endpoint phải được lấy từ identity/security context đã xác minh, không chỉ lấy tin tưởng từ JSON body. Bài minh họa service nhận tenantId đã qua authorization; test controller/authentication đầy đủ cần bổ sung khi đường HTTP là phạm vi kiểm tra.

### 5.2. Lưu reservation và outbox trong cùng phương thức @Transactional

~~~java
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.UUID;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class ReservationCommandService {
    private final JdbcTemplate jdbc;
    private final ObjectMapper json;

    ReservationCommandService(
            JdbcTemplate jdbc, ObjectMapper json) {
        this.jdbc = jdbc;
        this.json = json;
    }

    @Transactional
    public ReservationReceipt reserve(ReserveCommand input) {
        if (input.quantity() <= 0) {
            throw new IllegalArgumentException(
                "quantity must be positive"
            );
        }
        if (input.tenantId() == null || input.tenantId().isBlank()
                || input.orderId() == null || input.orderId().isBlank()
                || input.sku() == null || input.sku().isBlank()) {
            throw new IllegalArgumentException("required key is blank");
        }

        UUID reservationId = UUID.randomUUID();
        int inserted = jdbc.update(
            """
            INSERT INTO reservations(
                reservation_id, tenant_id, order_id,
                sku, quantity, status
            )
            VALUES (?, ?, ?, ?, ?, 'RESERVED')
            ON CONFLICT (tenant_id, order_id) DO NOTHING
            """,
            reservationId,
            input.tenantId(), input.orderId(),
            input.sku(), input.quantity()
        );

        if (inserted == 0) {
            ReservationReceipt prior = jdbc.query(
                """
                SELECT reservation_id, tenant_id, order_id,
                       sku, quantity, status
                FROM reservations
                WHERE tenant_id = ? AND order_id = ?
                """,
                (rs, row) -> new ReservationReceipt(
                    rs.getObject("reservation_id", UUID.class),
                    rs.getString("tenant_id"),
                    rs.getString("order_id"),
                    rs.getString("sku"),
                    rs.getInt("quantity"),
                    rs.getString("status")
                ),
                input.tenantId(), input.orderId()
            ).stream().findFirst().orElseThrow(
                () -> new IllegalStateException(
                    "Idempotency row not visible after conflict"
                )
            );

            if (!prior.sku().equals(input.sku())
                    || prior.quantity() != input.quantity()) {
                throw new IdempotencyConflictException(input.orderId());
            }

            // Retry tương đương: không trừ stock,
            // không tạo thêm outbox event.
            return prior;
        }

        List<StockAfterWrite> changed = jdbc.query(
            """
            UPDATE inventory_stock
            SET available = available - ?,
                version = version + 1
            WHERE tenant_id = ?
              AND sku = ?
              AND available >= ?
            RETURNING available, version
            """,
            (rs, row) -> new StockAfterWrite(
                rs.getInt("available"),
                rs.getLong("version")
            ),
            input.quantity(),
            input.tenantId(),
            input.sku(),
            input.quantity()
        );

        if (changed.size() != 1) {
            // RuntimeException làm rollback INSERT reservation.
            throw new OutOfStockException(input.sku());
        }

        StockAfterWrite stock = changed.get(0);
        UUID eventId = UUID.randomUUID();
        String aggregateId =
            input.tenantId() + ":" + input.sku();

        Map<String, Object> event = Map.of(
            "eventId", eventId.toString(),
            "eventType", "inventory.reservation.confirmed",
            "schemaVersion", 1,
            "aggregateType", "Stock",
            "aggregateId", aggregateId,
            "aggregateVersion", stock.version(),
            "occurredAt", Instant.now().toString(),
            "tenantId", input.tenantId(),
            "data", Map.of(
                "reservationId", reservationId.toString(),
                "orderId", input.orderId(),
                "sku", input.sku(),
                "quantity", input.quantity(),
                "remaining", stock.available()
            )
        );

        jdbc.update(
            """
            INSERT INTO outbox_events(
                event_id, tenant_id, aggregate_type,
                aggregate_id, aggregate_version,
                event_type, schema_version, payload
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, CAST(? AS jsonb))
            """,
            eventId,
            input.tenantId(),
            "Stock",
            aggregateId,
            stock.version(),
            "inventory.reservation.confirmed",
            1,
            encode(event)
        );

        // Không gọi Kafka ở đây.
        return new ReservationReceipt(
            reservationId,
            input.tenantId(), input.orderId(),
            input.sku(), input.quantity(),
            "RESERVED"
        );
    }

    private String encode(Map<String, Object> event) {
        try {
            return json.writeValueAsString(event);
        } catch (JsonProcessingException e) {
            throw new IllegalStateException(
                "Cannot serialize outbox event", e
            );
        }
    }
}
~~~

### 5.3. Đọc đúng transaction boundary

Trong ví dụ:

1. **INSERT reservation** kiểm tra UNIQUE theo **tenant_id + order_id**; một replay tương đương trả reservation đã có.
2. **UPDATE stock ... WHERE available >= quantity** trừ hàng theo điều kiện ngay trong PostgreSQL, không đọc giá trị Redis để quyết định.
3. **INSERT outbox_event** xảy ra trước commit, cùng DataSource và transaction.
4. Nếu bất kỳ bước nào thất bại theo RuntimeException mặc định, transaction rollback **stock, reservation và outbox**.
5. Nếu commit thành công, row outbox ở trạng thái **PENDING**. Kafka chưa nhất thiết nhận event ngay lúc method trả về.

**@Transactional không phải distributed transaction**: nó bao trùm các thao tác JDBC sử dụng cùng transaction manager/connection. Nếu outbox được ghi qua một database khác, hoặc service gửi HTTP/Kafka trong cùng method, những side effects bên ngoài không tự rollback cùng PostgreSQL.

**Không dùng self-invocation** khi cần Spring proxy áp dụng @Transactional. Test nên gọi Spring bean thật từ một bean khác/JUnit context, không chỉ tự gọi method trong cùng class.

### 5.4. Ba failure cases có thể quan sát trực tiếp

| Điểm lỗi | Sau rollback/commit | PostgreSQL | Kafka |
|---|---|---|---|
| quantity ≤ 0 trước INSERT | Request bị từ chối | Không đổi | Chưa gửi |
| INSERT reservation thành công, UPDATE stock không đủ | Cùng transaction rollback | Không reservation mới, stock/outbox không đổi | Chưa gửi |
| INSERT outbox lỗi (JSON/constraint/DB unavailable) | Cùng transaction rollback | Không có business commit mới | Chưa gửi |
| Cả ba SQL thao tác thành công và commit | PENDING intent bền vững | Reservation + stock + outbox có mặt | Có thể vẫn chưa gửi |

**Test quan trọng:** Chỉ assert HTTP status hay method return value không đủ. Phải SELECT **ba bảng** từ connection/transaction độc lập sau khi service hoàn tất, xác định row nào đã commit.

### 5.5. Idempotency key và outbox event ID không cùng vai trò

Hai request cùng orderId/payload có thể được xử lý qua một database UNIQUE và trả **cùng reservationId**. Chúng không tạo hai outbox rows. Trong khi đó, nếu một publisher retry event của reservation đó, nó phải phát lại với **cùng eventId** thay vì tạo một ID mới.

Nếu ứng dụng cho phép hủy reservation và sau đó giữ lại với cùng orderId, business contract phải quy định idempotency key có thể được tái sử dụng hay không. Không tự xóa unique row để “giải quyết xung đột” nếu client cũ vẫn có thể retry và nhân đôi tác động.

## 6. Publisher là một state machine độc lập với business request

### 6.1. Vì sao không giữ database transaction mở trong lúc gửi Kafka?

Một publisher sai thiết kế:

~~~text
BEGIN PostgreSQL transaction
  SELECT outbox FOR UPDATE
  kafkaTemplate.send(...).get(timeout)
  UPDATE outbox status = PUBLISHED
COMMIT
~~~

Nếu broker chậm hàng giây, worker giữ **row locks và connection DB** trong suốt network wait. Khi tăng số worker, connection pool và lock contention có thể trở thành điểm nghẽn. Việc Kafka ACK trước DB commit vẫn có nguy cơ phát trùng sau crash/rollback.

Một mô hình polling phù hợp hơn:

1. **Claim transaction ngắn:** chọn một batch row, gắn lease owner/deadline, commit.
2. **Publish ngoài PostgreSQL transaction:** gửi Kafka, chờ acknowledgment với deadline.
3. **Mark transaction ngắn:** chỉ cập nhật status nếu lease/attempt vẫn thuộc worker.

Như vậy không giữ row lock trong suốt thời gian network I/O. Nhưng việc tách transaction chính là lý do phải chấp nhận duplicate trong một số failure windows.

### 6.2. Lease, owner và attempt number

Ví dụ row:

~~~text
event_id          = EVT-1
status            = IN_FLIGHT
lease_owner       = publisher-5
lease_until       = 2026-12-12T03:15:30Z
delivery_attempts = 2
~~~

Ý nghĩa:

- **lease_owner** là nhận diện một worker instance/claim được hệ thống cấp.
- **lease_until** là deadline sau đó row có thể được worker khác lấy lại.
- **delivery_attempts** tăng mỗi lần claim và có thể đóng vai trò một **claim-generation fencing check** trong câu UPDATE status.

Nếu worker A giữ lease 30 giây nhưng Kafka send chậm 40 giây, worker B có thể reclaim cùng event. Cả A và B vẫn có thể gửi đến broker. Conditional acknowledgment bảo vệ **trạng thái row DB** không bị stale owner ghi đè, **không thể thu hồi bản ghi Kafka A đã gửi**.

### 6.3. Vòng đời row khi process crash

| Lúc process crash | Database thấy gì? | Hành động sau restart | Rủi ro |
|---|---|---|---|
| Trước claim | PENDING | Worker mới claim | Không mất intent |
| Sau claim commit, trước send | IN_FLIGHT, còn lease | Sau lease timeout reclaim | Delay đến khi lease hết |
| Sau send, trước Kafka ACK | IN_FLIGHT | Reclaim và retry | Không biết broker đã nhận hay chưa |
| Sau Kafka ACK, trước markPublished | IN_FLIGHT | Reclaim và retry | **Duplicate record** có thể xảy ra |
| Sau markPublished commit | PUBLISHED | Không publish tiếp theo policy | Consumer vẫn có thể chưa xử lý |

Trạng thái **PUBLISHED** chỉ nói một publisher đã được broker acknowledgment phù hợp rồi đánh dấu DB thành công. Nó **không chứng minh consumer đã xử lý**, hay tất cả replicas của broker đã sống sót qua mọi thảm họa. Cần chọn **acks** và cấu hình Kafka durability phù hợp.

## 7. Claim nhiều outbox rows an toàn bằng PostgreSQL

### 7.1. Vì sao không SELECT rồi UPDATE không khóa?

Một cách sai trong hệ có hai workers:

~~~text
Worker A: SELECT event WHERE status=PENDING → EVT-1
Worker B: SELECT event WHERE status=PENDING → EVT-1
Worker A: UPDATE EVT-1 status=IN_FLIGHT
Worker B: UPDATE EVT-1 status=IN_FLIGHT
Hai workers cùng gửi event ngay lập tức.
~~~

Phải điều phối claim ở PostgreSQL. **SELECT ... FOR UPDATE SKIP LOCKED** giúp nhiều workers bỏ qua những row đang bị transaction khác khóa, nhưng **SKIP LOCKED không tự bảo đảm FIFO tuyệt đối** và cũng không tự xử lý hàng đang lease khi worker chết.

### 7.2. Câu SQL claim trong một transaction ngắn

~~~sql
WITH eligible AS (
    SELECT event_id
    FROM outbox_events
    WHERE
        (
            status = 'PENDING'
            AND next_attempt_at <= clock_timestamp()
        )
        OR (
            status = 'IN_FLIGHT'
            AND lease_until < clock_timestamp()
        )
    ORDER BY created_at, event_id
    FOR UPDATE SKIP LOCKED
    LIMIT :batch_size
)
UPDATE outbox_events AS o
SET status = 'IN_FLIGHT',
    lease_owner = :worker_id,
    lease_until =
        clock_timestamp() + (:lease_seconds * INTERVAL '1 second'),
    delivery_attempts = delivery_attempts + 1,
    updated_at = clock_timestamp()
FROM eligible
WHERE o.event_id = eligible.event_id
RETURNING
    o.event_id,
    o.tenant_id,
    o.aggregate_id,
    o.aggregate_version,
    o.event_type,
    o.payload::text AS payload_json,
    o.delivery_attempts;
~~~

Đây là SQL PostgreSQL có named parameters dành cho **NamedParameterJdbcTemplate** hoặc framework hỗ trợ tương đương; không thể dán nguyên **:batch_size** vào psql mà không bind giá trị.

**Đặc điểm:**

- Claim và update row diễn ra trong một SQL statement và một DB transaction ngắn.
- Mỗi claimant hợp lệ giữ row locks khi chọn; worker khác dùng SKIP LOCKED để bỏ qua.
- Những row IN_FLIGHT đã quá hạn lease có thể được reclaim.
- **delivery_attempts** tăng và được trả về để dùng ở bước acknowledgment.
- Thời gian trong ví dụ lấy từ **PostgreSQL clock_timestamp()**, giảm phụ thuộc clock lệch giữa workers.

**Giới hạn:** Khi nhiều publisher cùng claim, không thể giả định mọi event cùng aggregate được gửi **đúng version order**. Query ORDER BY quyết định thứ tự chọn tương đối, không tạo serial dispatch per aggregate trên nhiều workers. Phần 10 bàn riêng về ordering.

### 7.3. Mark PUBLISHED với ownership fencing

Chỉ đánh dấu thành công sau khi nhận **Kafka send future acknowledgment thành công**:

~~~sql
UPDATE outbox_events
SET status = 'PUBLISHED',
    published_at = clock_timestamp(),
    lease_owner = NULL,
    lease_until = NULL,
    updated_at = clock_timestamp()
WHERE event_id = :event_id
  AND status = 'IN_FLIGHT'
  AND lease_owner = :worker_id
  AND delivery_attempts = :attempt;
~~~

Nếu row count = **0**, worker không còn sở hữu claim hợp lệ hoặc row đã thay trạng thái. Phải **ghi metric/log có correlation eventId**, không nói “sent+marked” khi thực tế DB chưa cập nhật. Dẫu vậy, Kafka có thể đã nhận event; một worker mới sau đó có thể gửi lại.

### 7.4. Mark retryable failure với backoff

~~~sql
UPDATE outbox_events
SET status = 'PENDING',
    lease_owner = NULL,
    lease_until = NULL,
    next_attempt_at =
        clock_timestamp() + (:backoff_seconds * INTERVAL '1 second'),
    last_error_code = :safe_error_code,
    updated_at = clock_timestamp()
WHERE event_id = :event_id
  AND status = 'IN_FLIGHT'
  AND lease_owner = :worker_id
  AND delivery_attempts = :attempt;
~~~

**last_error_code** nên là enum/mã ngắn như **KAFKA_TIMEOUT** hoặc **SERIALIZATION_ERROR** được kiểm soát, không lưu raw exception chứa credential, payload khách hàng hay host nội bộ.

Với lỗi vĩnh viễn (event payload không thể serialize, schema version không được hỗ trợ), cần chuyển sang **DEAD/quarantine** và alert thay vì retry vô hạn. Muốn replay từ DEAD, cần quy trình review, bảo tồn eventId và audit người thao tác.

### 7.5. Lease và timeout phải được thiết kế cùng nhau

Nếu thời gian Kafka send timeout **10 giây** nhưng lease chỉ **2 giây**, worker khác có thể reclaim trong khi worker cũ vẫn chờ. Điều đó tăng duplicate rate.

Thiết kế thường:

- Lease đủ dài so với send timeout, processing overhead và độ dao động hệ thống.
- Batch size/concurrency được giới hạn theo Kafka producer capacity.
- Với publish rất lâu, có cơ chế **lease renewal** hoặc giảm batch/timeout, nhưng renewal cũng phải conditional theo owner/attempt.
- Mọi network wait có deadline; không giữ worker/thread vô hạn.
- Sau crash vẫn có cơ chế reclaim dựa trên DB time.

Không thể chỉ tăng lease thật lớn rồi xem là an toàn: khi process chết, event sẽ chờ hết lease mới được chuyển, làm tăng **outbox lag**.

## 8. Hiện thực OutboxStore bằng Spring JDBC

### 8.1. Record đại diện cho một claim

~~~java
import java.util.UUID;

record OutboxClaim(
    UUID eventId,
    String tenantId,
    String aggregateId,
    long aggregateVersion,
    String eventType,
    String payloadJson,
    int attempt
) {}
~~~

**attempt** được lấy từ giá trị **delivery_attempts** sau khi câu SQL claim tăng lên, không phải số retry cục bộ của một JVM. Worker khác reclaim phải tăng attempt và có cùng **eventId**.

### 8.2. Repository claim và conditional status updates

~~~java
import java.util.List;
import java.util.Map;

import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Transactional;

@Repository
class OutboxStore {
    private final NamedParameterJdbcTemplate jdbc;

    OutboxStore(NamedParameterJdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public List<OutboxClaim> claimBatch(
            String workerId, int batchSize, int leaseSeconds) {
        if (batchSize < 1 || batchSize > 500 || leaseSeconds < 1) {
            throw new IllegalArgumentException(
                "Invalid claim parameters"
            );
        }

        return jdbc.query(
            """
            WITH eligible AS (
                SELECT event_id
                FROM outbox_events
                WHERE
                    (status = 'PENDING'
                     AND next_attempt_at <= clock_timestamp())
                    OR
                    (status = 'IN_FLIGHT'
                     AND lease_until < clock_timestamp())
                ORDER BY created_at, event_id
                FOR UPDATE SKIP LOCKED
                LIMIT :batchSize
            )
            UPDATE outbox_events AS o
            SET status = 'IN_FLIGHT',
                lease_owner = :workerId,
                lease_until = clock_timestamp()
                    + (:leaseSeconds * INTERVAL '1 second'),
                delivery_attempts = delivery_attempts + 1,
                updated_at = clock_timestamp()
            FROM eligible
            WHERE o.event_id = eligible.event_id
            RETURNING
                o.event_id,
                o.tenant_id,
                o.aggregate_id,
                o.aggregate_version,
                o.event_type,
                o.payload::text AS payload_json,
                o.delivery_attempts
            """,
            Map.of(
                "workerId", workerId,
                "batchSize", batchSize,
                "leaseSeconds", leaseSeconds
            ),
            (rs, row) -> new OutboxClaim(
                rs.getObject("event_id", java.util.UUID.class),
                rs.getString("tenant_id"),
                rs.getString("aggregate_id"),
                rs.getLong("aggregate_version"),
                rs.getString("event_type"),
                rs.getString("payload_json"),
                rs.getInt("delivery_attempts")
            )
        );
    }

    @Transactional
    public int markPublished(String workerId, OutboxClaim claim) {
        return jdbc.update(
            """
            UPDATE outbox_events
            SET status = 'PUBLISHED',
                published_at = clock_timestamp(),
                lease_owner = NULL,
                lease_until = NULL,
                updated_at = clock_timestamp()
            WHERE event_id = :id
              AND status = 'IN_FLIGHT'
              AND lease_owner = :workerId
              AND delivery_attempts = :attempt
            """,
            Map.of(
                "id", claim.eventId(),
                "workerId", workerId,
                "attempt", claim.attempt()
            )
        );
    }

    @Transactional
    public int scheduleRetry(
            String workerId,
            OutboxClaim claim,
            int backoffSeconds,
            String safeErrorCode) {
        if (backoffSeconds < 0) {
            throw new IllegalArgumentException(
                "backoffSeconds must not be negative"
            );
        }
        return jdbc.update(
            """
            UPDATE outbox_events
            SET status = 'PENDING',
                lease_owner = NULL,
                lease_until = NULL,
                next_attempt_at = clock_timestamp()
                    + (:backoffSeconds * INTERVAL '1 second'),
                last_error_code = :errorCode,
                updated_at = clock_timestamp()
            WHERE event_id = :id
              AND status = 'IN_FLIGHT'
              AND lease_owner = :workerId
              AND delivery_attempts = :attempt
            """,
            Map.of(
                "id", claim.eventId(),
                "workerId", workerId,
                "attempt", claim.attempt(),
                "backoffSeconds", backoffSeconds,
                "errorCode", safeErrorCode
            )
        );
    }
}
~~~

**Cẩn thận với @Transactional:** Những method này phải được gọi qua **Spring-managed bean proxy** từ publisher khác bean. Không dùng một method tự gọi **this.claimBatch(...)** rồi tin rằng annotation luôn tạo transaction mới.

**Vì sao cần commit claim trước khi publish?** Transaction của **claimBatch** kết thúc khi method trả về cho publisher; Kafka send được thực hiện sau đó, ngoài DB transaction. Một pooler muốn tối ưu throughput có thể publish các claims song song, nhưng vẫn phải giới hạn concurrency và xử lý ordering per aggregate.

### 8.3. Trả về 0 từ markPublished không có nghĩa broker chưa nhận

Nếu worker A bị quá lease, worker B reclaim với attempt cao hơn, A có thể đã nhận ACK từ broker nhưng **markPublished(A, attempt cũ) = 0**. Điều đó chỉ nói rằng A **không còn quyền cập nhật outbox row**. B có thể sẽ gửi lại event. Không sửa code bằng cách bỏ điều kiện attempt/owner để A “đánh dấu cho xong”, vì dễ đạp lên trạng thái của worker khác.

### 8.4. Retry, backoff và DEAD/quarantine

Một publisher cần chọn chính sách khi:

- Kafka tạm timeout/network unavailable: retry với **exponential backoff + jitter** trong giới hạn.
- Broker trả lỗi cấu hình, topic không tồn tại, permission bị từ chối: alert; có thể cần can thiệp thay vì retry vô hạn.
- Payload/schema không hợp lệ: không biến event thành dữ liệu mới tùy tiện; đưa **DEAD/quarantine** có audit nếu vượt chính sách.
- Kafka đã ACK nhưng update PostgreSQL lỗi: row vẫn có thể ở IN_FLIGHT; phải để lease reclaim, chấp nhận potential duplicate.

Mẫu **scheduleRetry** ở trên minh họa đường retryable; code production cần thêm logic phân loại **transient/permanent**, ngưỡng attempts, trường trạng thái DEAD và alert. Không lưu **exception.toString()** nếu nó có thể chứa event payload, PII hoặc secrets.

## 9. Kafka publisher: gửi ngoài transaction và đợi acknowledgment

### 9.1. Cấu hình producer theo mục tiêu durability

Một cấu hình Spring Kafka minh họa:

~~~yaml
spring:
  kafka:
    producer:
      acks: all
      properties:
        enable.idempotence: true
        max.in.flight.requests.per.connection: 5
        delivery.timeout.ms: 10000
        request.timeout.ms: 5000
      key-serializer: org.apache.kafka.common.serialization.StringSerializer
      value-serializer: org.apache.kafka.common.serialization.StringSerializer
~~~

Các số timeout chỉ là ví dụ, **phải kiểm tra tính tương thích giữa delivery.timeout, request.timeout, linger, retries, lease duration và broker configuration**. Kafka có các quy tắc ràng buộc riêng giữa producer properties, và cấu hình được chọn phụ thuộc phiên bản client/broker. **acks=all** cùng replication/min.insync.replicas phù hợp giúp tăng durability, nhưng không đảm bảo không có duplicate end-to-end khi DB status update thất bại.

**Idempotent producer** giúp Kafka giảm duplicate do **internal producer retries** trong phạm vi phiên producer/partition tương ứng. Nó **không** tự suy ra event retry ở lần chạy process tiếp theo là cùng một Kafka producer sequence; consumer vẫn cần dedup theo **eventId**.

### 9.2. OutboxPublisher dùng KafkaTemplate thực

~~~java
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

import org.apache.kafka.clients.producer.ProducerRecord;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.stereotype.Component;

@Component
class OutboxPublisher {
    static final String TOPIC = "inventory.events.v1";

    private final OutboxStore store;
    private final KafkaTemplate<String, String> kafka;
    private final String workerId =
        "publisher-" + UUID.randomUUID();

    OutboxPublisher(
            OutboxStore store,
            KafkaTemplate<String, String> kafka) {
        this.store = store;
        this.kafka = kafka;
    }

    public int publishBatch() {
        // Mỗi claim transaction đã commit trước vòng publish này.
        var batch = store.claimBatch(workerId, 4, 60);
        int acknowledged = 0;

        for (OutboxClaim claim : batch) {
            boolean published = publishOne(claim);
            if (published) {
                acknowledged++;
            }
        }
        return acknowledged;
    }

    private boolean publishOne(OutboxClaim claim) {
        ProducerRecord<String, String> record =
            new ProducerRecord<>(
                TOPIC,
                claim.aggregateId(),
                claim.payloadJson()
            );
        record.headers().add(
            "event-id",
            claim.eventId().toString()
                .getBytes(StandardCharsets.UTF_8)
        );
        record.headers().add(
            "event-type",
            claim.eventType()
                .getBytes(StandardCharsets.UTF_8)
        );

        try {
            // Blocking có deadline CHỈ ở worker thread;
            // không dùng trên Netty event loop hay HTTP handler.
            kafka.send(record).get(8, TimeUnit.SECONDS);

            int changed = store.markPublished(workerId, claim);
            return changed == 1;

        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            tryScheduleRetry(claim, "PUBLISH_INTERRUPTED");
            return false;

        } catch (ExecutionException | TimeoutException error) {
            tryScheduleRetry(claim, "KAFKA_SEND_FAILED");
            return false;

        } catch (RuntimeException error) {
            // Có thể lỗi trong Kafka send HOẶC DB markPublished.
            // Nếu DB không khả dụng, retry update cũng có thể fail.
            tryScheduleRetry(claim, "OUTBOX_PUBLISH_FAILED");
            return false;
        }
    }

    private void tryScheduleRetry(
            OutboxClaim claim, String safeCode) {
        try {
            int seconds = Math.min(
                60, Math.max(1, claim.attempt() * 2)
            );
            store.scheduleRetry(
                workerId, claim, seconds, safeCode
            );
        } catch (RuntimeException storeUnavailable) {
            // Cần metric/alert/log redacted trong production.
            // Lease expiry sẽ cho phép reclaim khi DB hồi phục.
        }
    }
}
~~~

**Đây là publisher tối thiểu có ranh giới rõ**, chưa phải implementation production hoàn chỉnh:

- **publishBatch** chạy theo yêu cầu. Để chạy định kỳ cần **@Scheduled** hoặc scheduler được quản lý riêng; phải có backpressure, leader/worker policy nếu cần.
- **KafkaTemplate.send** trả future ở Spring Kafka 3.x. **get(8, TimeUnit.SECONDS)** chờ acknowledgment có deadline, **không** đặt trong JDBC transaction.
- Chỉ sau future thành công mới gọi **markPublished**; failure của DB mark vẫn có thể dẫn đến duplicate.
- Worker ID được tạo theo instance; claim attempt + workerId dùng cho fencing ở DB.
- Production phải thêm **structured metrics/logs**, dead-letter policy, send header/schema validation, retry jitter và shutdown graceful.
- Vì batch claim nhiều rows rồi gửi tuần tự, một event cuối batch có thể vượt lease trước khi tới lượt. Cần chọn **batch size × worst-case send time** phù hợp lease hoặc renew lease/sắp xếp workload. Ví dụ đặt batch 4, send wait mỗi event tối đa 8 giây và lease 60 giây để có biên dự phòng minh họa; trong tải thật, DB latency/GC/producer retries/concurrency vẫn phải được đo và timeout được cấu hình đồng bộ.

### 9.3. Cấu hình scheduler tránh chạy tự động trong một số integration tests

Để kiểm soát các bài test một cách deterministic, có thể tách scheduler:

~~~java
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
@ConditionalOnProperty(
    name = "app.outbox.scheduler-enabled",
    havingValue = "true"
)
class ScheduledOutboxJob {
    private final OutboxPublisher publisher;

    ScheduledOutboxJob(OutboxPublisher publisher) {
        this.publisher = publisher;
    }

    @Scheduled(fixedDelay = 500)
    void tick() {
        publisher.publishBatch();
    }
}
~~~

Ứng dụng cần có **@EnableScheduling** trong cấu hình phù hợp nếu bật scheduled job. Trong JUnit full integration, đặt **app.outbox.scheduler-enabled=false** để test có thể tự gọi **publishBatch()** tại thời điểm mong muốn. Với production, config phải bật job theo quyết định triển khai; không để một publisher “có code” nhưng không chạy.

### 9.4. Kafka ACK đang xác nhận điều gì?

Trong mô hình producer:

~~~text
Inventory DB commit
  → outbox PENDING
  → Kafka broker ghi record theo acks policy
  → producer future completed successfully
  → DB update status=PUBLISHED
  → consumer đọc record
  → consumer DB COMMIT
  → Kafka offset được ack/commit theo policy
~~~

**Producer future success** không tương đương với **consumer DB commit**. Để biết event đã được xử lý ở Order Service, phải có tín hiệu riêng như inbox row, projection state, callback/ack business hoặc một contract trạng thái.

### 9.5. Polling interval và độ trễ

Nếu polling mỗi 500 ms, event có thể đợi gần một chu kỳ trước khi được claim; dưới tải lớn, queueing, broker latency và consumer lag còn làm chậm hơn. **Polling interval không phải SLA end-to-end**. Cần đo:

- Thời gian từ DB commit đến claim.
- Claim đến Kafka ACK.
- Kafka ACK đến outbox markPublished.
- Kafka append đến consumer commit.
- Tổng thời gian từ business commit đến business projection phía nhận.

Một test chỉ thấy Kafka record sau 2 giây **không chứng minh** 99.9% events production sẽ đến trong 2 giây. Đây là chức năng/độ trễ trong topology test, không phải performance SLA.

## 10. Thứ tự sự kiện và phiên bản aggregate

### 10.1. PostgreSQL update có thứ tự version

Khi update cùng stock row, câu SQL:

~~~sql
UPDATE inventory_stock
SET available = available - :quantity,
    version = version + 1
WHERE tenant_id = :tenant_id
  AND sku = :sku
  AND available >= :quantity
RETURNING available, version;
~~~

trả **version mới** sau update. Hai transaction cùng sửa một row sẽ được PostgreSQL điều phối theo locking/isolation; những updates commit có thể lần lượt tạo version 8, version 9.

Nếu cả hai outbox inserts nằm trong cùng transaction với các updates, database có row version 8 và 9 tương ứng.

### 10.2. Nhưng nhiều poller có thể gửi version 9 trước version 8

~~~text
T1: Worker A claim EVT-v8, Kafka chậm
T2: Worker B claim EVT-v9, Kafka nhanh
T3: Kafka append EVT-v9
T4: Kafka append EVT-v8
~~~

Dù cùng Kafka key, broker ghi theo **thứ tự send thực tế**, không tự sắp xếp dựa trên **aggregateVersion**. Nếu consumer áp dụng payload **available=3** của v8 sau khi đã áp dụng **available=1** của v9, projection sẽ lùi.

**FOR UPDATE SKIP LOCKED** không giải quyết per-aggregate ordering khi nhiều rows của một aggregate có thể được claim riêng.

### 10.3. Ba chiến lược tùy nghiệp vụ

| Phương pháp | Phù hợp | Giới hạn |
|---|---|---|
| **Per-aggregate ordered dispatch** | Consumer xử lý event dạng delta, cần tuần tự đầy đủ | Cần tránh nhiều workers phát chồng event cùng aggregate; có thể giảm throughput |
| **Consumer version-aware projection** | Event mang snapshot tuyệt đối (available/version), có thể bỏ stale updates | Không đủ nếu event mang tác động không giao hoán hoặc thiếu intermediate events |
| **CDC theo DB commit log** | Muốn đọc changes theo stream transaction đã commit | Connector/partitioning/SMT/consumer topology vẫn quyết định thứ tự end-to-end |

Với projection chứa **giá trị tuyệt đối** và version:

~~~sql
INSERT INTO stock_projection(
    tenant_id, sku, available, version
)
VALUES (:tenant_id, :sku, :available, :version)
ON CONFLICT (tenant_id, sku)
DO UPDATE
SET available = EXCLUDED.available,
    version = EXCLUDED.version
WHERE stock_projection.version < EXCLUDED.version;
~~~

Nếu projection hiện đang có version 9, event version 8 sẽ **không ghi đè**. Nhưng nếu event là **“giảm available 2 đơn vị”** thay vì snapshot, bỏ version 8 có thể bỏ sót side effect; cần đảm bảo **đủ events và thứ tự** hoặc tính commutative/idempotent của operation.

### 10.4. Key, partition và rebalancing

Nếu Kafka topic có nhiều partitions, chọn key ổn định theo aggregate giúp records cùng key nằm trong một partition tại một thời điểm theo partitioner. Tuy nhiên:

- Đổi số partitions có thể làm key map sang partition khác đối với records tương lai.
- Publisher concurrent hoặc retry có thể đưa records vào broker không đúng nghiệp vụ order.
- Consumer dùng async parallel handlers có thể áp event sai thứ tự dù poll từ cùng partition.
- Replay sau khi delete/recreate topic hoặc dùng nhiều topics cũng thay đổi giả định.

Nếu thứ tự là **business invariant bắt buộc**, cần mô hình rõ key/partition, publisher serialization, consumer application ordering và các bài test với nhiều concurrent workers/rebalance.

## 11. Consumer inbox: dedup event trong transaction của hệ thống đích

### 11.1. Tại sao dedup ở producer là chưa đủ?

Một outbox event có thể được Kafka nhận hai lần:

~~~text
Publisher → Kafka send EVT-100
Kafka ACK thành công
Publisher crash trước markPublished
Outbox EVT-100 vẫn IN_FLIGHT
Worker khác reclaim và gửi lại EVT-100
Kafka có hai records với cùng eventId
~~~

Consumer phải hiểu **cùng eventId là cùng một sự kiện nghiệp vụ**, không được tạo hai order updates, gửi hai email hoặc cộng/trừ một giá trị hai lần. Kafka consumer group/offset và producer idempotence không tự bảo vệ transaction ở một database khác.

### 11.2. Inbox và projection tables

Trong database của **consumer** (ví dụ Order Projection Service), tạo:

~~~sql
CREATE TABLE consumer_inbox (
    consumer_name VARCHAR(100) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE stock_projection (
    tenant_id VARCHAR(80) NOT NULL,
    sku VARCHAR(100) NOT NULL,
    available INTEGER NOT NULL,
    version BIGINT NOT NULL,
    PRIMARY KEY (tenant_id, sku)
);
~~~

**consumer_name** nên nhận diện độc lập từng consumer có side effect khác nhau. Nếu hai service/processor cần áp cùng event, không dùng chung một inbox key không đúng phạm vi và khiến processor thứ hai bị bỏ qua.

Trong hệ thống thật, **consumer_inbox** và **stock_projection** thường thuộc database riêng của consumer. Để các method integration test ở mục 14 và 16 có thể dùng cùng Testcontainers database nhằm minh họa handler, **migration của test application phải tạo thêm hai bảng consumer** bên cạnh ba bảng source; đây là sự đơn giản hóa topology có chủ đích, không có nghĩa source và consumer bắt buộc dùng chung database.

### 11.3. Consumer xử lý inbox và projection trong cùng transaction

~~~java
import java.util.UUID;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class StockProjectionHandler {
    private final JdbcTemplate jdbc;
    private final ObjectMapper json;

    StockProjectionHandler(
            JdbcTemplate jdbc, ObjectMapper json) {
        this.jdbc = jdbc;
        this.json = json;
    }

    @Transactional
    public void apply(String eventJson) {
        JsonNode event;
        try {
            event = json.readTree(eventJson);
        } catch (Exception ex) {
            throw new IllegalArgumentException(
                "Unsupported event JSON", ex
            );
        }

        if (!"inventory.reservation.confirmed".equals(
                event.path("eventType").asText()
            )) {
            throw new IllegalArgumentException(
                "Unsupported event type"
            );
        }
        if (event.path("schemaVersion").asInt() != 1) {
            throw new IllegalArgumentException(
                "Unsupported schema version"
            );
        }

        UUID eventId = UUID.fromString(
            event.path("eventId").asText()
        );
        String tenantId = event.path("tenantId").asText();
        String sku = event.path("data").path("sku").asText();
        long version = event.path("aggregateVersion").asLong();
        int remaining =
            event.path("data").path("remaining").asInt();

        // Trong production: thêm schema validation,
        // kiểm tra trust của topic/producer/tenant và domain constraints.
        int inserted = jdbc.update(
            """
            INSERT INTO consumer_inbox(consumer_name, event_id)
            VALUES ('stock-projection', ?)
            ON CONFLICT DO NOTHING
            """,
            eventId
        );
        if (inserted == 0) {
            return; // Replay cùng eventId: không áp side effect.
        }

        jdbc.update(
            """
            INSERT INTO stock_projection(
                tenant_id, sku, available, version
            )
            VALUES (?, ?, ?, ?)
            ON CONFLICT (tenant_id, sku)
            DO UPDATE
            SET available = EXCLUDED.available,
                version = EXCLUDED.version
            WHERE stock_projection.version < EXCLUDED.version
            """,
            tenantId, sku, remaining, version
        );
        // Nếu update projection lỗi, inbox INSERT cũng rollback.
    }
}
~~~

**Hai lớp bảo vệ khác nhau:**

1. **Inbox PRIMARY KEY (consumer_name, event_id):** cùng eventId không được áp lần hai.
2. **Projection upsert WHERE version tăng:** một event cũ với **eventId khác** nhưng aggregateVersion nhỏ hơn không ghi đè snapshot mới.

Trong phương án này, projection là **snapshot tuyệt đối** của remaining stock. Nếu consumer còn gửi email, gọi API ngoài DB hoặc làm side effect không rollback được, inbox/transaction DB **không tự đảm bảo** side effect ngoài sẽ chỉ xảy ra một lần. Có thể cần outbox ở phía consumer, idempotency key cho remote API, hoặc workflow bù trừ theo nghiệp vụ.

### 11.4. Hook Kafka listener và offset acknowledgment

~~~java
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

@Component
class StockProjectionListener {
    private final StockProjectionHandler handler;

    StockProjectionListener(StockProjectionHandler handler) {
        this.handler = handler;
    }

    @KafkaListener(
        topics = "inventory.events.v1",
        groupId = "stock-projection"
    )
    public void onEvent(ConsumerRecord<String, String> record) {
        handler.apply(record.value());
        // Trả về thành công sau khi @Transactional handler hoàn tất.
        // Container acknowledgment policy phải cấu hình phù hợp.
    }
}
~~~

**Thứ tự cần thiết:** Consumer không đánh dấu offset là đã hoàn tất trước khi **handler DB commit**. Nếu offset đã commit nhưng DB chưa ghi xong rồi process crash, record có thể không được xử lý lại. Nếu DB commit rồi crash trước offset commit, record có thể được đọc lại; **consumer_inbox** cho phép bỏ qua duplicate.

Với Spring Kafka, default ack mode, manual acknowledgment, error handler/retry/DLT và transaction settings thay đổi theo container config. **Test phải xác nhận behavior của listener container trong dự án**, không lấy comment trong method làm bằng chứng offset luôn được commit đúng thời điểm.

### 11.5. Dead-letter queue ở consumer khác DEAD ở producer

Một record đã **PUBLISHED** thành công nhưng consumer không hiểu **schemaVersion** có thể bị đưa vào Kafka DLT hoặc quarantine của consumer. Điều đó **không** có nghĩa outbox producer phải quay lại **PENDING** để gửi event liên tục.

Hai nơi có failure policy riêng:

| Nơi | Failure ví dụ | Trạng thái/xử lý |
|---|---|---|
| Publisher | Không gửi được Kafka | Outbox retry/backoff/DEAD |
| Kafka broker | Topic/ACL/replication lỗi | Producer future failed/timeout |
| Consumer | Payload schema không được hỗ trợ | Consumer retry/DLT/alert |
| Consumer DB | Transaction rollback | Không commit inbox/offset, retry theo policy |
| External API trong consumer | Phản hồi không chắc chắn | Remote idempotency/outbox hoặc saga logic |

Đừng đặt một cờ **"event processed = true"** duy nhất và dùng nó để kết luận cả producer, broker, consumer và business projection đều đã hoàn tất.

## 12. CDC/Debezium: con đường khác để chuyển outbox sang broker

### 12.1. Polling publisher và CDC khác nhau ở đâu?

**Polling publisher** là Java worker chủ động SELECT những row PENDING rồi gửi Kafka và cập nhật trạng thái. **Change Data Capture** dùng connector như Debezium đọc **transaction log/WAL** của database, chuyển những database changes đã commit thành events.

~~~mermaid
flowchart TD
    A[Business transaction] --> B[(PostgreSQL outbox INSERT)]
    B --> C{Publication strategy}
    C -->|Polling| P[Worker SELECT/claim/send]
    C -->|CDC| W[PostgreSQL WAL / logical decoding]
    W --> D[Debezium connector]
    P --> K[(Kafka)]
    D --> SMT[Outbox Event Router / transform]
    SMT --> K
    K --> CON[Idempotent consumers]
~~~

Một Debezium outbox event router thường dùng **outbox table thiết kế cho INSERT immutable events**, với các field ID, aggregate type/key, event type và payload theo config SMT. Không nhất thiết giữ **status/lease/published_at** như mẫu polling ở mục 4.

### 12.2. Ưu và nhược điểm

| Tiêu chí | Polling publisher | CDC/Debezium |
|---|---|---|
| Phụ thuộc vào DB | JDBC queries và row locks | WAL/logical replication, slot/connector |
| Thành phần vận hành | App worker/scheduler | Debezium/Connect hoặc embedded engine |
| Tín hiệu order | Chọn/claim order, cần tự bảo vệ per aggregate | DB change log/commit order là nguồn; routing/consumer vẫn cần bảo vệ |
| Khi process chết | Reclaim lease/poll lại | Connector resume từ offset/checkpoint |
| Row cleanup | Status/retention logic | Retention/cleanup ảnh hưởng snapshot/WAL và connector |
| Rủi ro chính | DB polling load, lease/duplicate | Replication slot/WAL growth, connector lag, snapshots, offset state |
| Test cần có | JDBC+broker+worker | PostgreSQL WAL+connector+Kafka+SMT |

Không nói CDC tự tạo exactly-once end-to-end. Connector có thể phát lại record khi restart, task rebalance hoặc sau khi offset checkpoint bị trễ so với delivery. Consumer vẫn phải idempotent.

### 12.3. Những cấu hình CDC cần được hiểu trước khi triển khai

Với PostgreSQL:

- Logical replication/WAL settings, publication, replication slot, connector user permissions.
- Connector offset storage và cách recover/restart.
- Snapshot policy khi connector mới bắt đầu hoặc mất offsets.
- Outbox table routing/transform schema, key, eventId và payload.
- Schema migration của outbox; connector/SMT có nhận được các field mới không?
- Retention và cleanup table: xóa row khi nào để không mất event trước khi connector bắt kịp?
- Giám sát **replication slot lag/WAL disk growth** khi connector ngừng chạy.

Đây là những quyết định vận hành **khác** với lease/status của polling publisher. Đừng chạy đồng thời **polling sender và CDC sender trên cùng những outbox inserts** mà không có chiến lược rõ: hai con đường có thể phát cùng event.

### 12.4. Bằng chứng integration test riêng cho CDC

Một test chỉ:

~~~text
BEGIN → INSERT outbox → COMMIT
SELECT outbox → row tồn tại
~~~

**không chứng minh Debezium đã đọc WAL hay route event ra Kafka**. Với CDC, suite cần:

1. PostgreSQL test instance bật logical replication theo version phù hợp.
2. Connector/SMT có config thực.
3. Kafka broker/test topic.
4. Ghi outbox trong transaction và commit.
5. Poll topic có deadline, assert **eventId/key/payload**.
6. Rollback một transaction khác và assert **không có event ứng với rollback** trong phạm vi quan sát test.
7. Restart/recreate connector theo scenario, kiểm tra replay/offset và consumer dedup.

**Kafka topic chưa có một record trong 2 giây không đủ để chứng minh “không bao giờ publish”** nếu connector còn lag. Test negative asynchronous cần có tín hiệu connector đã catch up đến mốc WAL/offset, hoặc cách kiểm soát thực thi có bằng chứng rõ; không chỉ sleep và mong không thấy gì.

### 12.5. Nếu broker là RabbitMQ hoặc một hệ message khác?

Transactional outbox không phụ thuộc riêng Kafka: phần **business transaction + outbox insert** vẫn giữ nguyên. Nhưng bước publication/ack phải dùng **cơ chế thực của broker**:

- Với **RabbitMQ**, publisher cần xét **publisher confirms**, mandatory publishing/returned messages khi route không hợp lệ, exchange/queue bindings và consumer acknowledgments. **Publisher confirm** không đồng nghĩa một consumer nghiệp vụ đã commit DB.
- Với **managed queues** như Amazon SQS, phải xét acknowledgement/send response, visibility timeout, redelivery, dedup window theo loại queue và consumer delete/ack semantics.
- Với Kafka, producer future/acks, partition key, offsets, consumer group và transactional/idempotent producer có phạm vi riêng.

Không copy nguyên mã **KafkaTemplate.send(...).get(...)** hoặc các câu khẳng định Kafka partition ordering sang RabbitMQ/SQS. Hãy giữ bất biến chung: **không đánh dấu outbox đã gửi trước khi có tín hiệu publish thành công phù hợp broker**, chấp nhận ambiguous outcome/duplicate và dùng consumer idempotency.

## 13. Ma trận failure windows toàn tuyến

| Điểm xảy ra lỗi | Business DB | Outbox DB | Kafka | Consumer DB | Kỳ vọng khôi phục |
|---|---|---|---|---|---|
| Lỗi trước business COMMIT | Rollback | Rollback | Không gửi | Không đổi | Client sửa request/retry theo contract |
| COMMIT thành công, publisher chưa chạy | Đã commit | PENDING | Chưa có | Chưa đổi | Worker chạy sau sẽ gửi |
| Publisher claim rồi crash trước send | Đã commit | IN_FLIGHT lease | Chưa có | Chưa đổi | Reclaim sau lease |
| Send timeout, broker chưa nhận | Đã commit | Retryable | Không có | Chưa đổi | Gửi lại cùng eventId |
| Send timeout nhưng broker đã nhận | Đã commit | Retryable | Có thể đã có | Có thể đã xử lý | Gửi lại, consumer dedup |
| Broker ACK, DB markPublished lỗi | Đã commit | IN_FLIGHT/retryable | Đã có | Có thể đã xử lý | Gửi lại, dedup |
| DB markPublished thành công | Đã commit | PUBLISHED | Đã ACK | Có thể chưa xử lý | Consumer tiếp tục |
| Consumer DB commit, offset chưa commit | Đã commit | PUBLISHED | Có record | Đã áp lần 1 | Redelivery → inbox skip |
| Consumer ghi inbox rồi projection lỗi | Đã commit | PUBLISHED | Có record | Cùng transaction rollback | Retry sẽ xử lý lại |
| Event version 8 đến sau version 9 | Đã commit | PUBLISHED | Có cả hai | Đã có v9 | Watermark ngăn v8 ghi đè |
| Consumer DLQ do schema không hợp lệ | Đã commit | PUBLISHED | Có record | Không áp | Operator sửa schema/replay có audit |

**Đọc ma trận theo từng ranh giới:** Một nơi đánh dấu “thành công” không đồng nghĩa tất cả nơi còn lại đã xong. Cách kiểm thử tốt là **tiêm lỗi ngay trước/sau mỗi commit/ack boundary** và đọc state thật của từng thành phần có liên quan.

## 14. JUnit + Spring TestContext + PostgreSQL Testcontainers: chứng minh atomicity

### 14.1. Phạm vi của DB integration test

Bộ test đầu tiên **chưa bật outbox scheduler** và **chưa yêu cầu Kafka broker**. Nó cần:

- Spring Boot application context thật.
- Flyway/Liquibase migrations tạo ba bảng source ở mục 4; để chạy thêm test inbox trong cùng class như mục 16, test schema cũng cần hai bảng consumer ở mục 11.
- **ReservationCommandService** thật, không mock JDBC/repository.
- **PostgreSQLContainer** và dynamic datasource properties.
- **JdbcTemplate** đọc state sau khi service trả về/throw.
- Một fixture riêng cho mỗi method và cleanup có kiểm soát.

Mục tiêu là chứng minh **business write và outbox intent cùng commit/rollback**, không phải Kafka delivery. Nếu chỉ có DB tests xanh, không được tuyên bố publisher đã kết nối được Kafka.

### 14.2. Full DB integration test

~~~java
import java.util.List;
import java.util.UUID;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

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

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

@Testcontainers
@SpringBootTest(properties = {
    "app.outbox.scheduler-enabled=false",
    "spring.kafka.listener.auto-startup=false",
    "spring.kafka.admin.auto-create=false"
})
class ReservationOutboxDatabaseIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void postgresProperties(
            DynamicPropertyRegistry registry) {
        registry.add(
            "spring.datasource.url", postgres::getJdbcUrl
        );
        registry.add(
            "spring.datasource.username", postgres::getUsername
        );
        registry.add(
            "spring.datasource.password", postgres::getPassword
        );
    }

    @Autowired ReservationCommandService commands;
    @Autowired JdbcTemplate jdbc;
    @Autowired OutboxStore outbox;

    private final String token = UUID.randomUUID().toString();
    private final String tenant = "tenant-it-" + token;
    private final String sku = "SKU-IT-" + token;
    private final String order = "ORD-IT-" + token;

    @BeforeEach
    void seed() {
        jdbc.update(
            """
            INSERT INTO inventory_stock(
                tenant_id, sku, available, version
            )
            VALUES (?, ?, 3, 0)
            """,
            tenant, sku
        );
    }

    @AfterEach
    void cleanup() {
        jdbc.update(
            """
            DELETE FROM consumer_inbox
            WHERE event_id IN (
                SELECT event_id FROM outbox_events
                WHERE tenant_id = ?
            )
            """,
            tenant
        );
        jdbc.update(
            "DELETE FROM stock_projection WHERE tenant_id = ?",
            tenant
        );
        // Những row do test này tạo, theo đúng FK ownership.
        jdbc.update(
            "DELETE FROM outbox_events WHERE tenant_id = ?",
            tenant
        );
        jdbc.update(
            "DELETE FROM reservations WHERE tenant_id = ?",
            tenant
        );
        jdbc.update(
            "DELETE FROM inventory_stock WHERE tenant_id = ?",
            tenant
        );
    }

    private int available() {
        return jdbc.queryForObject(
            """
            SELECT available FROM inventory_stock
            WHERE tenant_id = ? AND sku = ?
            """,
            Integer.class, tenant, sku
        );
    }

    private long stockVersion() {
        return jdbc.queryForObject(
            """
            SELECT version FROM inventory_stock
            WHERE tenant_id = ? AND sku = ?
            """,
            Long.class, tenant, sku
        );
    }

    private int reservationCount() {
        return jdbc.queryForObject(
            "SELECT count(*) FROM reservations WHERE tenant_id = ?",
            Integer.class, tenant
        );
    }

    private int outboxCount() {
        return jdbc.queryForObject(
            "SELECT count(*) FROM outbox_events WHERE tenant_id = ?",
            Integer.class, tenant
        );
    }

    @Test
    void successfulCommandAtomicallyCreatesBusinessAndOutboxRows() {
        ReservationReceipt receipt = commands.reserve(
            new ReserveCommand(tenant, order, sku, 2)
        );

        assertEquals("RESERVED", receipt.status());
        assertEquals(1, available());
        assertEquals(1, stockVersion());
        assertEquals(1, reservationCount());
        assertEquals(1, outboxCount());

        String status = jdbc.queryForObject(
            """
            SELECT status FROM outbox_events
            WHERE tenant_id = ?
            """,
            String.class, tenant
        );
        assertEquals("PENDING", status);

        String payload = jdbc.queryForObject(
            """
            SELECT payload::text FROM outbox_events
            WHERE tenant_id = ?
            """,
            String.class, tenant
        );
        assertTrue(payload.contains(receipt.reservationId().toString()));
        assertTrue(payload.contains(order));
        assertTrue(payload.contains("\"aggregateVersion\": 1")
            || payload.contains("\"aggregateVersion\":1"));
    }

    @Test
    void outOfStockRollsBackReservationAndOutbox() {
        assertThrows(
            OutOfStockException.class,
            () -> commands.reserve(
                new ReserveCommand(tenant, order, sku, 4)
            )
        );

        assertEquals(3, available());
        assertEquals(0, stockVersion());
        assertEquals(0, reservationCount());
        assertEquals(0, outboxCount());
    }

    @Test
    void invalidQuantityDoesNotCreateIntent() {
        assertThrows(
            IllegalArgumentException.class,
            () -> commands.reserve(
                new ReserveCommand(tenant, order, sku, 0)
            )
        );
        assertEquals(3, available());
        assertEquals(0, reservationCount());
        assertEquals(0, outboxCount());
    }

    @Test
    void retrySameCommandDoesNotCreateSecondEvent() {
        ReserveCommand command =
            new ReserveCommand(tenant, order, sku, 2);

        ReservationReceipt first = commands.reserve(command);
        UUID eventId = jdbc.queryForObject(
            "SELECT event_id FROM outbox_events WHERE tenant_id = ?",
            UUID.class, tenant
        );
        ReservationReceipt second = commands.reserve(command);

        assertEquals(
            first.reservationId(), second.reservationId()
        );
        assertEquals(
            eventId,
            jdbc.queryForObject(
                """
                SELECT event_id FROM outbox_events
                WHERE tenant_id = ?
                """,
                UUID.class, tenant
            )
        );
        assertEquals(1, available());
        assertEquals(1, stockVersion());
        assertEquals(1, reservationCount());
        assertEquals(1, outboxCount());
    }

    @Test
    void sameKeyWithDifferentPayloadIsRejected() {
        commands.reserve(
            new ReserveCommand(tenant, order, sku, 2)
        );

        assertThrows(
            IdempotencyConflictException.class,
            () -> commands.reserve(
                new ReserveCommand(tenant, order, sku, 1)
            )
        );

        assertEquals(1, available());
        assertEquals(1, reservationCount());
        assertEquals(1, outboxCount());
    }

    @Test
    void claimHasOwnershipAndAttemptFencing() {
        commands.reserve(
            new ReserveCommand(tenant, order, sku, 1)
        );

        OutboxClaim first = outbox
            .claimBatch("publisher-A", 1, 30)
            .get(0);

        assertEquals(1, first.attempt());
        assertTrue(
            outbox.claimBatch("publisher-B", 1, 30).isEmpty()
        );

        // Giả lập A chết/lease hết một cách xác định,
        // không sleep 30 giây trong CI.
        jdbc.update(
            """
            UPDATE outbox_events
            SET lease_until =
                clock_timestamp() - INTERVAL '1 second'
            WHERE event_id = ?
            """,
            first.eventId()
        );

        OutboxClaim second = outbox
            .claimBatch("publisher-B", 1, 30)
            .get(0);

        assertEquals(first.eventId(), second.eventId());
        assertEquals(2, second.attempt());
        assertEquals(
            0, outbox.markPublished("publisher-A", first)
        );
        assertEquals(
            1, outbox.markPublished("publisher-B", second)
        );

        String persisted = jdbc.queryForObject(
            "SELECT status FROM outbox_events WHERE event_id = ?",
            String.class, first.eventId()
        );
        assertEquals("PUBLISHED", persisted);
    }
}
~~~

### 14.3. Điều bài test chứng minh và không chứng minh

**successfulCommand...** chứng minh transaction PostgreSQL commit **cùng lúc ở mức DB** cho reservation, stock và outbox. **outOfStock...** chứng minh rollback cả ba thay đổi.

**retrySameCommand...** chứng minh idempotency business key **không tạo outbox mới**. **claimHasOwnership...** kiểm tra lease/reclaim và attempt fencing của bảng outbox nhưng **không có Kafka broker**: việc test tự gọi **markPublished** chỉ kiểm tra SQL update, **không** chứng minh broker đã ACK.

**Không dùng @Transactional trên JUnit test method** ở bộ test này. Nếu test-managed transaction tự rollback sau method, một SELECT trong cùng transaction có thể thấy dữ liệu chưa commit và làm test lẫn lộn giữa **flush** và **durable commit**.

### 14.4. Kiểm tra hai request đồng thời

Một method bổ sung có thể dùng hai Java worker threads gọi service bean:

~~~java
@Test
void twoCommandsForLastUnitCannotBothCommit()
        throws Exception {
    jdbc.update(
        """
        UPDATE inventory_stock SET available = 1
        WHERE tenant_id = ? AND sku = ?
        """,
        tenant, sku
    );

    ExecutorService pool = Executors.newFixedThreadPool(2);
    CountDownLatch ready = new CountDownLatch(2);
    CountDownLatch begin = new CountDownLatch(1);

    Callable<Boolean> taskA = () ->
        attemptReserve(ready, begin, "ORD-A-" + token);
    Callable<Boolean> taskB = () ->
        attemptReserve(ready, begin, "ORD-B-" + token);

    try {
        Future<Boolean> a = pool.submit(taskA);
        Future<Boolean> b = pool.submit(taskB);
        assertTrue(ready.await(5, TimeUnit.SECONDS));
        begin.countDown();

        int successes = (a.get(15, TimeUnit.SECONDS) ? 1 : 0)
            + (b.get(15, TimeUnit.SECONDS) ? 1 : 0);

        assertEquals(1, successes);
        assertEquals(0, available());
        assertEquals(1, reservationCount());
        assertEquals(1, outboxCount());
    } finally {
        begin.countDown();
        pool.shutdownNow();
    }
}

private boolean attemptReserve(
        CountDownLatch ready,
        CountDownLatch begin,
        String chosenOrder) throws Exception {
    ready.countDown();
    if (!begin.await(5, TimeUnit.SECONDS)) {
        throw new IllegalStateException("Barrier timed out");
    }
    try {
        commands.reserve(
            new ReserveCommand(tenant, chosenOrder, sku, 1)
        );
        return true;
    } catch (OutOfStockException expected) {
        return false;
    }
}
~~~

Đây là **method và helper bổ sung** trong class **ReservationOutboxDatabaseIT**, dùng imports đã có. Hai tasks bắt đầu gần đồng thời, nhưng barrier trước lời gọi method **chưa ép hai transaction overlap đúng tại SQL UPDATE**. Muốn kiểm tra một interleaving cụ thể, bổ sung test hook ở đúng ranh giới transaction/lock và timeout/finally an toàn.

Khi test timeout, đừng xóa fixture trong khi background worker vẫn có thể commit. Đảm bảo tasks đã dừng hoặc hủy môi trường test độc quyền để không tạo false positive ở method kế tiếp.

### 14.5. Không nhầm atomicity của outbox với atomicity của toàn distributed workflow

DB test trên chứng minh:

~~~text
Inventory PostgreSQL:
  stock + reservation + outbox
  cùng COMMIT/ROLLBACK
~~~

Nó **không** chứng minh:

~~~text
Inventory PostgreSQL + Kafka broker + Order PostgreSQL
  cùng một distributed COMMIT
~~~

Nếu team muốn đo end-to-end, phải thêm Kafka broker/consumer thật và test state của consumer DB. Phần tiếp theo làm điều đó theo từng mức, không gộp mọi status vào một assertion.

## 15. Kafka Testcontainers: chứng minh publisher thực sự chuyển event

### 15.1. Phạm vi và dependency

Ở tầng này, test dùng:

- PostgreSQL Testcontainers chứa **business tables/outbox** và migration thật.
- Kafka Testcontainers chứa **broker thật**, không mock KafkaTemplate.
- Spring Boot context có **KafkaTemplate**, **OutboxStore**, **OutboxPublisher** thật.
- Scheduler outbox **tắt** để test tự xác định lúc nào gửi.
- Một **KafkaConsumer thử nghiệm** đọc topic và kiểm tra eventId, key, payload.

Trong các phiên bản Testcontainers hiện hành, ví dụ có thể dùng module **org.testcontainers.kafka.KafkaContainer** với image **apache/kafka** phù hợp. Các bản Testcontainers cũ có package/constructor khác; phải chọn version theo BOM của project và xác nhận image được hỗ trợ. Không có một tên package KafkaContainer áp dụng cho mọi version.

### 15.2. Cấu hình Kafka topic trong ứng dụng

Với topic có tên cố định trong publisher minh họa:

~~~java
import org.apache.kafka.clients.admin.NewTopic;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class InventoryKafkaTopicConfig {
    @Bean
    NewTopic inventoryEventsTopic() {
        return new NewTopic(
            OutboxPublisher.TOPIC,
            1,
            (short) 1
        );
    }
}
~~~

Trong **test Kafka standalone** có một broker, replication factor=1 là hợp lý. **Không** lấy cấu hình này làm hướng dẫn durability production: production thường cần replication, min.insync.replicas, ACL và chiến lược nâng topic/broker riêng. Nếu tổ chức provision topics bên ngoài application, không nhất thiết để app tự tạo topic; test cần tạo topic bằng cách tương ứng.

### 15.3. JUnit test từ DB outbox đến Kafka record

~~~java
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

import org.apache.kafka.clients.consumer.ConsumerConfig;
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.clients.consumer.ConsumerRecords;
import org.apache.kafka.clients.consumer.KafkaConsumer;
import org.apache.kafka.common.serialization.StringDeserializer;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.kafka.KafkaContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

@Testcontainers
@SpringBootTest(properties = {
    "app.outbox.scheduler-enabled=false",
    "spring.kafka.listener.auto-startup=false"
})
class OutboxKafkaPublisherIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Container
    static final KafkaContainer kafka =
        new KafkaContainer(
            DockerImageName.parse("apache/kafka:3.8.0")
        );

    @DynamicPropertySource
    static void dependencies(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.datasource.url", postgres::getJdbcUrl
        );
        registry.add(
            "spring.datasource.username", postgres::getUsername
        );
        registry.add(
            "spring.datasource.password", postgres::getPassword
        );
        registry.add(
            "spring.kafka.bootstrap-servers",
            kafka::getBootstrapServers
        );
    }

    @Autowired ReservationCommandService commands;
    @Autowired OutboxPublisher publisher;
    @Autowired JdbcTemplate jdbc;

    private final String token = UUID.randomUUID().toString();
    private final String tenant = "TENANT-KAFKA-" + token;
    private final String sku = "SKU-KAFKA-" + token;
    private final String order = "ORD-KAFKA-" + token;

    @BeforeEach
    void seed() {
        jdbc.update(
            """
            INSERT INTO inventory_stock(
                tenant_id, sku, available, version
            )
            VALUES (?, ?, 3, 0)
            """,
            tenant, sku
        );
    }

    @AfterEach
    void cleanup() {
        jdbc.update(
            "DELETE FROM outbox_events WHERE tenant_id = ?",
            tenant
        );
        jdbc.update(
            "DELETE FROM reservations WHERE tenant_id = ?",
            tenant
        );
        jdbc.update(
            "DELETE FROM inventory_stock WHERE tenant_id = ?",
            tenant
        );
    }

    private KafkaConsumer<String, String> newObserver() {
        Map<String, Object> props = new HashMap<>();
        props.put(
            ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG,
            kafka.getBootstrapServers()
        );
        props.put(
            ConsumerConfig.GROUP_ID_CONFIG,
            "observer-" + UUID.randomUUID()
        );
        props.put(
            ConsumerConfig.AUTO_OFFSET_RESET_CONFIG,
            "earliest"
        );
        props.put(
            ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG,
            false
        );
        props.put(
            ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
            StringDeserializer.class.getName()
        );
        props.put(
            ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
            StringDeserializer.class.getName()
        );
        return new KafkaConsumer<>(props);
    }

    private ConsumerRecord<String, String> pollForEvent(
            KafkaConsumer<String, String> consumer,
            UUID expectedEventId) {

        long deadline =
            System.nanoTime() + TimeUnit.SECONDS.toNanos(15);
        while (System.nanoTime() < deadline) {
            ConsumerRecords<String, String> records =
                consumer.poll(Duration.ofMillis(250));

            for (ConsumerRecord<String, String> record : records) {
                var header = record.headers()
                    .lastHeader("event-id");
                if (header != null && expectedEventId.toString()
                        .equals(new String(
                            header.value(),
                            StandardCharsets.UTF_8
                        ))) {
                    return record;
                }
            }
        }
        throw new AssertionError(
            "Kafka did not deliver expected eventId"
        );
    }

    @Test
    void publisherMovesCommittedOutboxRowToRealKafka() {
        ReservationReceipt receipt = commands.reserve(
            new ReserveCommand(tenant, order, sku, 2)
        );
        UUID eventId = jdbc.queryForObject(
            "SELECT event_id FROM outbox_events WHERE tenant_id = ?",
            UUID.class, tenant
        );

        String before = jdbc.queryForObject(
            "SELECT status FROM outbox_events WHERE event_id = ?",
            String.class, eventId
        );
        assertEquals("PENDING", before);

        try (KafkaConsumer<String, String> observer = newObserver()) {
            observer.subscribe(List.of(OutboxPublisher.TOPIC));

            int published = publisher.publishBatch();
            assertEquals(1, published);

            ConsumerRecord<String, String> record =
                pollForEvent(observer, eventId);

            assertEquals(
                tenant + ":" + sku,
                record.key()
            );
            assertTrue(
                record.value().contains(
                    receipt.reservationId().toString()
                )
            );
            assertTrue(
                record.value().contains(eventId.toString())
            );
        }

        String after = jdbc.queryForObject(
            "SELECT status FROM outbox_events WHERE event_id = ?",
            String.class, eventId
        );
        assertEquals("PUBLISHED", after);
        assertEquals(
            1,
            jdbc.queryForObject(
                """
                SELECT count(*) FROM reservations
                WHERE tenant_id = ? AND order_id = ?
                """,
                Integer.class, tenant, order
            )
        );
    }
}
~~~

### 15.4. Những gì bài Kafka test đã chứng minh

Test này kiểm tra đường:

~~~text
ReservationCommandService → PostgreSQL COMMIT
PostgreSQL outbox row PENDING
OutboxPublisher claim/send
Kafka broker thật nhận record
Publisher đánh dấu PUBLISHED sau send future success
~~~

Các assertions gồm:

- Broker topic nhận record có **đúng eventId** từ DB.
- Key dùng aggregate ID đúng tenant+SKU.
- Payload có reservationId và eventId đúng.
- Status outbox chuyển **PENDING → PUBLISHED** sau Kafka acknowledgment.
- Business reservation vẫn tồn tại sau publication.

**Phạm vi chưa gồm:** một consumer production tự động đọc event, consumer DB commit, Kafka failover, replication factor nhiều brokers và crash trong mọi cửa sổ. Bộ test dùng **observer KafkaConsumer** để xác minh broker delivery, không coi observer là Order Service thật.

### 15.5. Đảm bảo topic sẵn sàng và fixture độc lập

Ví dụ dùng **NewTopic bean** để Spring KafkaAdmin tạo topic khi context khởi động. Nếu project không dùng KafkaAdmin hoặc topic được provision bên ngoài, test phải tạo topic qua **AdminClient** và đợi createTopics completion trước khi gọi publisher.

Kafka Testcontainers tách broker khỏi môi trường bên ngoài, nhưng topic cố định có thể chứa events từ **những test methods trước** trong cùng class. Observer dùng groupId mới/earliest và **lọc đúng eventId**, không lấy “record đầu tiên của topic” rồi so sánh mù quáng.

Nếu suite chạy nhiều classes với các Kafka containers riêng nhưng Spring TestContext cache tái sử dụng context cũ, producer có thể trỏ vào broker đã dừng. Phải quản lý **context/container lifecycle** và dynamic properties đồng bộ.

### 15.6. Test không gửi event nếu business transaction rollback

Phần DB test ở mục 14 đã chứng minh rollback không tạo outbox row. Muốn nối với Kafka:

1. Tạo một **eventId/command ID duy nhất** cho scenario thất bại.
2. Thực thi reserve quantity vượt stock, assert rollback.
3. Trigger publisher.
4. Bảo đảm không có record mang eventId/command ID đó trong topology được kiểm soát.

**Cần cẩn thận:** Không nhìn thấy record trong 500 ms không đủ để khẳng định một hệ async sẽ **không bao giờ** gửi. Với polling publisher được **test chủ động trigger, scheduler đã tắt**, có thể khẳng định batch không có row để gửi và eventId không tồn tại trong DB. Nếu dùng Kafka/CDC tự động, cần tín hiệu progress/checkpoint phù hợp thay cho sleep tùy ý.

## 16. Failure injection: ACK rồi crash, lease và event trùng

### 16.1. Mô phỏng crash sau broker ACK trước DB markPublished

Đây là failure window quan trọng nhất để hiểu **at-least-once**:

~~~text
1. PostgreSQL: EVT-1 PENDING.
2. Worker A claim EVT-1: IN_FLIGHT, attempt=1.
3. Worker A gửi EVT-1, Kafka ACK thành công.
4. Worker A crash trước khi gọi markPublished.
5. Lease A hết hạn.
6. Worker B reclaim EVT-1, attempt=2.
7. Worker B gửi lại EVT-1, Kafka ACK.
8. Outbox chuyển PUBLISHED; broker có thể đã chứa 2 records.
~~~

Không cần thực sự kill một JVM ở giữa hai lệnh nếu mục tiêu là kiểm tra đúng interleaving: test có thể **gửi record bằng KafkaTemplate thật và cố ý bỏ bước markPublished**, chỉnh lease trong database test rồi chạy publisher như worker mới.

### 16.2. Mẫu JUnit cho duplicate publication có chủ đích

Đoạn sau bổ sung cho class **OutboxKafkaPublisherIT** ở mục 15; thêm hai field:

~~~java
@Autowired OutboxStore outbox;
@Autowired org.springframework.kafka.core.KafkaTemplate<String, String> kafkaTemplate;
~~~

và method:

~~~java
@Test
void ackBeforeDbMarkCanCauseDuplicateKafkaRecords()
        throws Exception {
    commands.reserve(
        new ReserveCommand(tenant, order, sku, 1)
    );
    OutboxClaim first = outbox
        .claimBatch("crashing-worker", 1, 30).get(0);

    // Worker A đã gửi thành công nhưng giả lập crash
    // bằng cách KHÔNG gọi outbox.markPublished.
    kafkaTemplate.send(
        OutboxPublisher.TOPIC,
        first.aggregateId(),
        first.payloadJson()
    ).get(10, TimeUnit.SECONDS);

    // Đưa lease về quá khứ có kiểm soát, tránh sleep 30s.
    jdbc.update(
        """
        UPDATE outbox_events
        SET lease_until = clock_timestamp() - INTERVAL '1 second'
        WHERE event_id = ?
        """,
        first.eventId()
    );

    // Worker B thực chất là OutboxPublisher bean với owner khác.
    assertEquals(1, publisher.publishBatch());

    // Cả hai sends có cùng payload/eventId. Đọc Kafka thật.
    int copies = 0;
    try (KafkaConsumer<String, String> observer = newObserver()) {
        observer.subscribe(List.of(OutboxPublisher.TOPIC));
        long deadline =
            System.nanoTime() + TimeUnit.SECONDS.toNanos(15);

        while (System.nanoTime() < deadline && copies < 2) {
            for (ConsumerRecord<String, String> record :
                    observer.poll(Duration.ofMillis(250))) {
                if (record.value().contains(
                        first.eventId().toString())) {
                    copies++;
                }
            }
        }
    }
    assertEquals(2, copies);

    assertEquals(
        "PUBLISHED",
        jdbc.queryForObject(
            "SELECT status FROM outbox_events WHERE event_id = ?",
            String.class, first.eventId()
        )
    );
}
~~~

**Phạm vi của test:** Nó mô phỏng chính xác trạng thái giữa broker ACK và DB status update, nhưng không kill process thật hay kiểm tra tự động restart. Event lần đầu gửi qua **KafkaTemplate**, event lần hai qua **OutboxPublisher**. Vì cùng JSON chứa eventId, test thấy hai copies thật trong broker.

Lần send đầu trong snippet **không đặt event-id header**, trong khi publisher có header đó; test lọc theo **eventId trong payload**. Trong hệ thống thực, nên luôn phát cùng header/envelope schema ở tất cả lần gửi, còn ví dụ chỉ cố ý tách thao tác để kiểm tra failure window.

### 16.3. Test inbox xử lý replay và đảo version

Đoạn sau là **một method bổ sung cho ReservationOutboxDatabaseIT** (đã bổ sung cleanup consumer_inbox/stock_projection trong fixture), cần inject **StockProjectionHandler**:

~~~java
@Autowired StockProjectionHandler projection;

@Test
void consumerInboxDedupsAndProjectionNeverRegresses() {
    commands.reserve(
        new ReserveCommand(tenant, order, sku, 1)
    );
    String eventV1 = jdbc.queryForObject(
        """
        SELECT payload::text FROM outbox_events
        WHERE tenant_id = ? AND aggregate_version = 1
        """,
        String.class, tenant
    );

    commands.reserve(
        new ReserveCommand(
            tenant, "ORD-SECOND-" + token, sku, 1
        )
    );
    String eventV2 = jdbc.queryForObject(
        """
        SELECT payload::text FROM outbox_events
        WHERE tenant_id = ? AND aggregate_version = 2
        """,
        String.class, tenant
    );

    // Sự kiện mới đến trước sự kiện cũ.
    projection.apply(eventV2);
    projection.apply(eventV1);
    projection.apply(eventV2); // Replay chính cùng eventId.

    Integer availableAtConsumer = jdbc.queryForObject(
        """
        SELECT available FROM stock_projection
        WHERE tenant_id = ? AND sku = ?
        """,
        Integer.class, tenant, sku
    );
    Long consumerVersion = jdbc.queryForObject(
        """
        SELECT version FROM stock_projection
        WHERE tenant_id = ? AND sku = ?
        """,
        Long.class, tenant, sku
    );
    Integer processedEvents = jdbc.queryForObject(
        """
        SELECT count(*) FROM consumer_inbox
        WHERE consumer_name = 'stock-projection'
          AND event_id IN (
              SELECT event_id FROM outbox_events
              WHERE tenant_id = ?
          )
        """,
        Integer.class, tenant
    );

    assertEquals(1, availableAtConsumer);
    assertEquals(2, consumerVersion);
    assertEquals(2, processedEvents);
}
~~~

**Điều được chứng minh:** Handler thực hiện **inbox insert + projection upsert trong cùng PostgreSQL transaction**, không áp lại eventId cũ và không lùi snapshot v2 về v1.

**Giới hạn:** Trong bài test này, source tables và consumer tables nằm cùng một PostgreSQL Testcontainers database để tập trung kiểm chứng handler, nhưng đó **không phải topology liên service độc lập**. Muốn kiểm tra actual Kafka listener, offset handling hoặc Order Service dùng database riêng, cần full Kafka + consumer integration với broker và **database/connection của consumer** thật theo kiến trúc.

### 16.4. Test consumer listener end-to-end

Một suite mở rộng có thể bật:

~~~text
spring.kafka.listener.auto-startup=true
app.outbox.scheduler-enabled=false
~~~

và dựng **Kafka topic qua NewTopic/AdminClient trước khi test**, sau đó:

1. Ghi reservation/outbox transaction trong PostgreSQL nguồn.
2. Gọi publisher thủ công, xác nhận event broker đã được ACK.
3. Dùng polling hữu hạn trên **consumer DB** để đợi **stock_projection.version** đạt expected version.
4. Gửi lại **cùng eventId** qua KafkaTemplate để kiểm tra listener replay thật.
5. Đợi consumer process/commit và xác minh inbox row count=1, projection không thay đổi sai.
6. Nếu muốn test offset commit, dùng consumer container settings và restart/rebalance scenario có kiểm soát, không chỉ nhìn projection.

Với asynchronous system, không dùng **Thread.sleep(5000)** rồi kết luận event đã được xử lý. Dùng await/poll với deadline, assert state và thu thập Kafka/DB logs nếu hết hạn. **Nếu consumer chưa xử lý nhưng event đã đến broker**, failure nằm ở tầng khác với publisher.

### 16.5. Những lỗi có thể tiêm một cách có kiểm soát

| Điểm tiêm lỗi | Kỹ thuật test | Điều cần assert |
|---|---|---|
| Trong business DB transaction | Quantity không đủ/constraint failure | Không reservation/outbox |
| Ngay sau business commit | Tắt scheduler trước, kiểm tra PENDING | Intent vẫn được lưu |
| Sau claim trước send | Claim rồi không gửi, ép lease hết | Worker khác reclaim |
| Sau broker ACK trước DB mark | Gửi Kafka rồi không mark | Duplicate record, eventId giữ nguyên |
| Trong send khi broker unavailable | Network proxy/fault injection hoặc broker test bị cô lập | Retryable status, không xóa intent |
| Lúc markPublished DB unavailable | Fault injection ở repository/DB connection | Broker có thể đã có, DB reclaim |
| Consumer sau inbox INSERT trước business update | Throw trong cùng @Transactional handler | Inbox rollback cùng projection |
| Consumer sau DB commit trước offset commit | Simulate redelivery/restart | Inbox skip duplicate |
| Out-of-order event | Áp v2 trước v1 | Version watermark không lùi |
| Event schema lạ | Gửi schemaVersion không hỗ trợ | Quarantine/DLT theo policy |

**Độ mạnh bằng chứng khác nhau:** Chỉnh lease bằng SQL test là đủ để kiểm tra **reclaim logic**, nhưng chưa phải test tác động của network partition dài. Muốn thử broker outage thực, dùng Kafka Testcontainers với fault proxy hoặc hạ tầng test độc quyền; không dừng một shared broker/container giữa lúc các test classes khác đang dùng.

### 16.6. Cẩn trọng với thời gian và thời điểm Kafka ACK

Trong các tình huống send timeout, outcome có thể là:

- Broker thật sự chưa ghi event.
- Broker đã ghi nhưng response/ACK không đến producer.
- Producer nhận ACK nhưng DB connection hỏng khi update trạng thái.

**Không thể phân biệt bằng cách bắt một TimeoutException rồi suy ra broker chắc chắn chưa nhận.** Publisher phải retry với cùng eventId và consumer dedup. Đây chính là lý do cần test tình huống mơ hồ **ACK đã có nhưng mark DB chưa có**.

## 17. Vận hành và bảo mật outbox trong một hệ thống đa tenant

### 17.1. Outbox chứa dữ liệu nghiệp vụ, không phải một debug dump

Outbox payload thường được lưu **dưới dạng JSONB** trong database, sau đó đưa sang Kafka và có thể tồn tại nhiều ngày theo retention policy. Nếu ghi toàn bộ request/HTTP headers/JPA entity vào đó, một dòng outbox có thể chứa:

- **Authorization Bearer JWT**, refresh token hoặc API key.
- Email, địa chỉ, số điện thoại hay thông tin thanh toán không cần cho consumer.
- Tenant IDs, user IDs và audit metadata ngoài phạm vi được phép.
- Internal URL/host/stack trace trong các event về failure.
- Trường mới từ JPA entity được serializer tự thêm khi deploy.

Vì vậy nên **thiết kế explicit event DTO/envelope**, allowlist trường cần thiết, version hóa schema và áp dụng **data minimization**. Bảng outbox, Kafka topics, object storage/logs và consumer DLQ đều cần access control và retention phù hợp.

### 17.2. Tenant isolation trong producer và consumer

Ví dụ dùng **aggregateId = tenantId + ":" + sku** để tránh trộn các SKU trùng tên ở tenants khác nhau. Nhưng điều này không tự bảo đảm authorization:

- HTTP command phải lấy tenant từ security context đã xác thực.
- SQL trong source service phải có **tenant_id guard** và DB constraint.
- Consumer phải có trust model với producer/topic, không tin một JSON tenantId tùy ý từ nguồn không kiểm soát.
- Projection/inbox keys phải bao gồm tenant đúng nơi business identity cần.
- Dead-letter inspection và replay tooling không cho operator tenant-B xem payload tenant-A nếu không được cấp phép.

Một Kafka topic **chứa nhiều tenants** có thể phù hợp với kiến trúc nhất định, nhưng ACL/topic partition không tự thay thế application-level tenant authorization. Khi dùng topic riêng theo tenant, lại phải cân nhắc số lượng topics/partitions và lifecycle.

### 17.3. Hạn chế thông tin trong last_error_code và logs

Nên lưu:

~~~text
event_id=...
attempt=3
status=PENDING
error_code=KAFKA_ACK_TIMEOUT
worker_id=publisher-5
duration_ms=...
~~~

Không lưu nguyên:

~~~text
Authorization=Bearer eyJ...
payload={"customerEmail":"...", "paymentCard":"..."}
JDBC URL=jdbc:postgresql://prod-db.internal/...
SQLException: full SQL with secrets
~~~

Trong error response của HTTP API, không phản chiếu Kafka broker host, outbox table names hoặc exact retry state. Một request business đã commit có thể trả success theo contract trong khi delivery diễn ra bất đồng bộ; việc publisher lỗi được ghi vào **monitoring, metrics, outbox state**, không chuyển thành stack trace trong response.

### 17.4. Event schema evolution

Giả sử phiên bản 1:

~~~json
{
  "eventType": "inventory.reservation.confirmed",
  "schemaVersion": 1,
  "data": {
    "sku": "SKU-42",
    "quantity": 2,
    "remaining": 1
  }
}
~~~

Phiên bản 2 muốn thêm **warehouseId**:

~~~json
{
  "eventType": "inventory.reservation.confirmed",
  "schemaVersion": 2,
  "data": {
    "sku": "SKU-42",
    "warehouseId": "WH-1",
    "quantity": 2,
    "remaining": 1
  }
}
~~~

Những outbox rows **PENDING từ trước deploy** vẫn có schemaVersion=1. Publisher không nên âm thầm biến chúng thành v2 bằng cách deserialize rồi ghi một envelope khác mà không có migration/contract rõ ràng. Consumer cần đọc các versions còn hợp lệ trong **delivery+replay window**, hoặc có quy trình migrate/quarantine được kiểm soát.

**Thay đổi kiểu hoặc ý nghĩa của field** nguy hiểm hơn thêm field optional: consumer cũ có thể hiểu quantity theo đơn vị khác. Event schema governance cần được đánh giá song song với DB schema migration.

### 17.5. Consumer side effects ngoài database

Nếu Order Service nhận **ReservationConfirmed** rồi gọi một API thanh toán, việc inbox ghi trong DB cùng projection không tự làm remote charge “exactly once”. Ví dụ:

~~~text
Consumer gọi Payment API → timeout
Payment API đã thu tiền, nhưng caller không nhận được kết quả
Consumer rollback inbox rồi retry
Payment API bị gọi lần hai
~~~

Phải dùng **idempotency key** được Payment API chấp nhận, hoặc thiết kế workflow bù trừ/saga với business state rõ. Outbox của Inventory giải quyết **atomic business state + event intent** ở Inventory; nó không loại bỏ mọi dual-write ở consumer.

### 17.6. Retention và quyền replay

Các rows PUBLISHED giữ lâu có thể làm bảng outbox lớn nhanh và tăng chi phí index/vacuum. Một chính sách vận hành nên xác định:

- Bao lâu giữ **PUBLISHED** để đối soát và recovery.
- Bao lâu giữ **DEAD** và ai được replay.
- Có archive theo partition/time nếu volume lớn không.
- Không xóa **PENDING/IN_FLIGHT** do chúng “quá cũ” khi chưa xử lý.
- Replay từ Kafka/topic hoặc từ outbox có sinh trùng eventId không và consumer sẽ xử lý thế nào.
- Cơ chế audit: operator, lý do, timestamp, eventId và action.

**Xóa outbox rows là một quyết định dữ liệu và compliance**, không phải một cách “làm sạch” CI/production giống nhau.

## 18. Observability: đo được độ trễ và backlog chứ không chỉ số lượng gửi

### 18.1. Những metrics quan trọng

| Metric | Mục đích | Dấu hiệu cần điều tra |
|---|---|---|
| **outbox_pending_count** | Số intents chưa gửi | Tăng liên tục có thể do poller/broker quá tải |
| **outbox_oldest_pending_age_seconds** | Tuổi intent chờ lâu nhất | SLA sự kiện bắt đầu bị vi phạm |
| **outbox_inflight_expired_count** | Lease quá hạn | Worker crash, timeout hoặc lease quá ngắn |
| **outbox_publish_attempts_total** | Tổng số claim/send | Retry rate tăng |
| **outbox_publish_success_total** | ACK + markPublished | Đối chiếu với throughput |
| **outbox_publish_failures_total{code}** | Phân loại lỗi | Broker/permission/serialization |
| **outbox_dead_count** | Sự kiện bị cách ly | Cần alert và replay có kiểm soát |
| **kafka_producer_request_latency** | Độ trễ broker ACK | Lease timeout, producer congestion |
| **kafka_consumer_lag** | Consumer chậm | Broker có event nhưng projection cũ |
| **inbox_duplicate_event_total** | Số lần replay/duplicate được bỏ qua | Retry/ack issue hoặc expected redelivery |
| **projection_version_rejected_total** | Out-of-order stale snapshot bị bỏ qua | Publishing/order topology |

Không chỉ đo **publisher throughput**: hệ thống có thể gửi 10.000 events/giây trong khi tạo 20.000 intents/giây, backlog vẫn tăng và độ trễ cuối cùng ngày càng lớn.

### 18.2. SQL quan sát backlog

~~~sql
SELECT status, count(*) AS total
FROM outbox_events
GROUP BY status
ORDER BY status;
~~~

~~~sql
SELECT
    count(*) AS pending,
    EXTRACT(EPOCH FROM (
        clock_timestamp() - MIN(created_at)
    )) AS oldest_pending_age_seconds
FROM outbox_events
WHERE status = 'PENDING';
~~~

~~~sql
SELECT
    count(*) AS expired_inflight
FROM outbox_events
WHERE status = 'IN_FLIGHT'
  AND lease_until < clock_timestamp();
~~~

Nếu không có PENDING row, **MIN(created_at)** là NULL và age cũng NULL; monitoring phải xử lý điều này thay vì giả một giá trị vô hạn hoặc lỗi dashboard.

### 18.3. Correlation IDs xuyên hệ thống

Một luồng có thể mang:

~~~text
HTTP requestId
  → reservationId / orderId
  → outbox.eventId
  → Kafka record header event-id
  → consumer inbox.eventId
  → consumer projection/audit
~~~

**eventId** cần giữ nguyên giữa publish attempts và redeliveries. Nếu consumer logs có eventId, có thể điều tra vì sao stock đã giữ nhưng Order Service chưa đổi: publisher PENDING? Kafka ACK? consumer lag? inbox conflict? hay business handler đã fail?

Không đưa JWT/raw payload nhạy cảm vào trace baggage hoặc HTTP response để đạt correlation. Dùng IDs không chứa bí mật và logs có quyền truy cập/retention phù hợp.

### 18.4. Alarms theo độ tuổi, không chỉ lỗi tức thời

Một broker outage ngắn có thể gây một vài lỗi send rồi tự phục hồi. Tuy nhiên, một connector/publisher bị tắt âm thầm có thể **không ném lỗi nào** mà outbox PENDING vẫn tăng. Alert nên có:

- **Oldest pending age** vượt mục tiêu cho từng mức ưu tiên.
- Pending count hoặc tốc độ tăng cao bất thường.
- Expired leases kéo dài.
- DEAD rows xuất hiện.
- Kafka consumer lag vượt ngân sách.
- Producer/consumer error-rate và dependency health.

Mỗi alert cần runbook: xác định source DB, outbox status, broker state, consumer offsets, các bản ghi bị trùng và quy tắc replay an toàn.

### 18.5. Backpressure và fairness

Một poller cứ claim 500 rows rồi chờ broker chậm có thể:

- Chiếm nhiều database rows/lease trong khi gửi tuần tự.
- Làm outbox của tenant có volume lớn lấn át tenant khác.
- Tạo DB write amplification do cập nhật status/attempt nhiều lần.
- Tăng duplicate nếu lease hết trước khi đến lượt cuối batch.

Giải pháp phụ thuộc workload: batch nhỏ, concurrency giới hạn, partition theo aggregate/tenant, fairness policy, lease renewal có điều kiện, metrics theo tenant và cơ chế phát cảnh báo khi backlog tăng.

**Không để RabbitMQ/Kafka send time quyết định giữ một PostgreSQL transaction mở hàng phút**; đó là lý do claim/send/mark được tách rõ.

## 19. Tổ chức integration suite và CI

### 19.1. Ma trận test theo mức bằng chứng

| Suite | Thành phần thật | Bằng chứng | Không chứng minh |
|---|---|---|---|
| **Business unit** | Logic Java, dependencies có thể mock | Validate input/payload builder | DB transaction và Kafka |
| **DB outbox integration** | Spring TestContext + PostgreSQL Testcontainers | Cùng commit/rollback, UNIQUE, claim/lease SQL | Broker nhận event |
| **Kafka publisher integration** | PostgreSQL + Kafka Testcontainers + KafkaTemplate | ACK/record/eventId/key + outbox PUBLISHED | Consumer nghiệp vụ đã xử lý |
| **Consumer inbox integration** | PostgreSQL consumer + handler thật | Dedup/transaction/version projection | Listener Kafka/offset khi chỉ gọi handler |
| **Full broker-to-consumer** | Kafka listener + consumer DB thật | Redelivery và projection sau consumer commit | Mọi broker failover production |
| **CDC integration** | PostgreSQL WAL + Debezium + Kafka | Outbox INSERT chuyển thành broker record | Consumer end-to-end nếu không chạy |
| **Fault injection** | DB/Kafka/proxy/hook theo scenario | Retry/crash/unknown ACK handling | Bảo đảm toàn bộ mọi failure window |
| **Performance/resilience** | Workload/topology đại diện | Lag/throughput/backpressure/p95 | Chính xác cho mọi dữ liệu production |

### 19.2. Gradle test tasks

Một project có thể tổ chức:

~~~text
src/test/java/
  ReservationDomainTest.java

src/integrationTest/java/
  ReservationOutboxDatabaseIT.java
  OutboxKafkaPublisherIT.java
  StockProjectionListenerIT.java

src/test/resources/
  application-integration.yml
~~~

**Đây là cấu trúc gợi ý, không phải yêu cầu tạo thêm file trong lượt worker này.** Gradle chỉ biết task **integrationTest** khi project đã cấu hình JVM Test Suite/source set hoặc task tương ứng. Ví dụ lệnh CI tham khảo:

~~~bash
./gradlew test integrationTest
~~~

Nếu project không có integrationTest task, phải cấu hình hoặc đặt tests trong task đang chạy. CI nên fail khi SQL/Kafka assertion sai, không bật **ignoreFailures** cho gate quan trọng.

### 19.3. Điều kiện CI cho PostgreSQL và Kafka Testcontainers

- CI runner có container runtime được phép, đủ disk/RAM/CPU cho PostgreSQL và Kafka.
- Pin image/version theo compatibility matrix; không lấy **latest** không kiểm soát.
- Kafka bootstrap servers và PostgreSQL URL/credentials lấy **động** từ containers.
- Flyway/Liquibase migration chạy thật trên database test trống.
- Topic tạo theo cách xác định (NewTopic/AdminClient), không phụ thuộc auto-create topic khi test cần ordering.
- Outbox scheduler được tắt ở các tests muốn tự điều khiển interleaving; consumer listener cũng chỉ bật khi test đúng listener.
- Mỗi test có tenant/SKU/orderId/eventId riêng, Kafka observer có groupId riêng.
- Không dùng **TRUNCATE** hoặc Kafka topic deletion chung giữa các test classes đang chạy parallel.
- JUnit HTTP/DB tests không đặt transaction test bao trùm khiến server/worker không thấy fixture chưa commit.
- Test asynchronous dùng polling có deadline và điều kiện kết thúc có ý nghĩa; không dùng sleep cố định làm assertion chính.
- Log/CI artifact có redaction để không lộ secrets, PII hay toàn bộ event payload nếu policy cấm.

### 19.4. Spring TestContext cache và container lifecycle

Spring TestContext có thể tái sử dụng một ApplicationContext giữa những classes cùng cấu hình. Nếu class A có static PostgreSQL/Kafka container đã dừng nhưng context vẫn giữ DataSource/ProducerFactory với URL cũ, class B có thể fail **connection refused** khó hiểu.

Giải pháp phải đồng bộ **context cache lifecycle với Testcontainers lifecycle**, ví dụ dùng container chung theo test suite/module, hoặc bảo đảm context không bị tái sử dụng với connection details chết. **@DirtiesContext** chỉ evict context; nó **không** xóa outbox rows hoặc Kafka records đã được tạo.

### 19.5. Transaction trong JUnit và server/worker

Một test method gắn **@Transactional** có thể giữ fixture trong uncommitted transaction, trong khi **@Scheduled OutboxPublisher** hoặc Kafka consumer ở thread khác không thấy row đó. Test có thể sai hoặc “đợi mãi” dù publisher đúng.

Với full integration nơi publisher/HTTP/Kafka listeners chạy ở thread khác:

1. Seed fixture rồi **commit** trước khi kích hoạt worker.
2. Đừng dựa vào rollback của test-managed transaction để dọn side effects ở Kafka hoặc thread khác.
3. Dùng cleanup theo ownership/foreign keys và chờ async consumers hoàn tất.
4. Đọc lại database từ connection/transaction phù hợp sau khi worker báo thành công.

### 19.6. Test tính ổn định và tốc độ

Không để một JVM class duy nhất luôn chạy Kafka + PostgreSQL + Debezium nếu bài test chỉ cần kiểm tra Java validation. Tách suites theo scope:

- Test nhanh cho pull request thường xuyên.
- DB/Kafka integration để chặn regression contract.
- CDC/chaos/resilience suite theo release gate hoặc môi trường chuyên biệt.

Một JUnit test tốt dùng **timeouts để chặn treo**, không assert latency tuyệt đối như “Kafka phải nhận event trong 10 ms” trên shared CI runners. Tốc độ và SLA được kiểm tra bằng workload/performance tests với môi trường có kiểm soát.

## 20. Anti-pattern và hướng chẩn đoán

### 20.1. Những cách làm sai dễ xuất hiện

| Anti-pattern | Hậu quả | Cách làm phù hợp |
|---|---|---|
| Gửi Kafka trong @Transactional JDBC rồi tin rằng cùng commit | Ghost/missing event khi crash | INSERT outbox cùng business transaction |
| DB COMMIT rồi Kafka send không có outbox | Crash làm mất event | Durable outbox intent |
| Kafka send rồi DB UPDATE | Event mô tả hành động rollback | Không phát event nghiệp vụ trước commit |
| Xóa outbox ngay sau SELECT | Crash trước send làm mất intent | Claim có lease, giữ row |
| Mark PUBLISHED trước Kafka ACK | Broker lỗi nhưng DB nói đã gửi | Mark sau future ACK thành công |
| Catch TimeoutException và coi chắc chắn chưa gửi | Có thể đã append vào broker | Retry cùng eventId, consumer dedup |
| Retry tạo một eventId mới | Consumer không nhận ra duplicate | eventId bất biến từ lúc outbox INSERT |
| Kafka idempotent producer nghĩa là exactly-once end-to-end | Consumer có thể áp side effect hai lần | Inbox/idempotency và DB transaction |
| Consumer commit offset trước DB commit | Crash làm mất business update | Ack sau xử lý theo listener policy |
| Consumer ghi inbox ngoài transaction của projection | Có thể ghi marker xong rồi mất side effect | Inbox + projection cùng DB transaction |
| Chỉ SELECT EXISTS inbox rồi INSERT | Hai consumer có thể cùng xử lý | UNIQUE + INSERT ... ON CONFLICT |
| SKIP LOCKED có nghĩa FIFO toàn hệ thống | Concurrent workers có thể đảo version | Ordered dispatch hoặc version-aware consumer |
| Dùng Kafka key giống nhau là đủ bảo đảm version order | Publisher gửi sai thứ tự | Kiểm soát thứ tự trước broker |
| Lease expire là worker cũ đã dừng | Worker cũ vẫn có thể send | Owner+attempt fencing DB, consumer dedup |
| Gửi 500 messages tuần tự với lease 10s | Các claims cuối hết lease khi đang chờ | Batch/timeout/lease/backpressure phù hợp |
| Ghi raw exception vào last_error_code | Lộ thông tin, index/DB phình | Mã lỗi an toàn, logs redacted |
| Dùng Kafka record ACK làm bằng chứng Order DB đã commit | Consumer có thể đang lag | Kiểm tra inbox/projection của consumer |
| Debezium + polling cùng emit một outbox insert | Có thể phát đôi event từ hai pipelines | Chọn một publication strategy hoặc dedup rõ |
| Xóa WAL/outbox khi CDC lag | Có thể mất change trước connector | Theo dõi offset/slot lag và retention |
| Test chỉ SELECT outbox rồi báo Kafka integration PASS | Broker chưa chạy | Kafka Testcontainers và observer/consumer thật |
| Test @Transactional JUnit khiến publisher không thấy fixture | Uncommitted data ngoài worker transaction | Commit fixture trước worker |
| Dùng Thread.sleep làm cách duy nhất kiểm tra async | CI flaky, không có progress proof | Poll có deadline và state/offset signal |
| FLUSH/DELETE toàn outbox cho mọi CI workers | Test khác bị xóa dữ liệu | Fixture ownership, isolation |

### 20.2. Bảng chẩn đoán theo triệu chứng

| Triệu chứng | Nguyên nhân có thể | Bước kiểm tra đầu |
|---|---|---|
| Reservation có trong DB, không có outbox row | INSERT outbox ngoài transaction/bug path | Kiểm tra service transaction và SQL paths |
| Outbox PENDING tăng, Kafka trống | Scheduler tắt, publisher lỗi, topic/ACL sai | Poller health, pending age, broker config |
| Outbox IN_FLIGHT lâu | Worker crash, lease quá dài, deadlock | lease_until, worker logs, DB clock |
| Outbox PUBLISHED nhưng consumer DB không đổi | Consumer lag, parse/schema lỗi, DLQ | Topic record, consumer group offsets, inbox |
| Event đến Kafka hai lần | ACK rồi mark DB lỗi, lease reclaim | Cùng eventId? attempt/owner logs |
| Projection có version cũ hơn source | Event out-of-order, consumer bug | aggregateVersion/key/partition/inbox |
| Kafka send timeout nhưng record vẫn có | ACK bị mất/delivery outcome unknown | Broker observer, retry dedup |
| Poller gửi cực chậm | DB claim contention, send block, pool cạn | Query timing, locks, Kafka send latency |
| PUBLISHED rows làm DB phình | Thiếu archival/retention | Row count/index bloat/cleanup policy |
| CDC WAL storage tăng | Replication slot không advance, connector lag | Debezium connector state, slot retained WAL |
| Consumer replay tạo duplicate reservation | Không có inbox/business unique key | Consumer DB constraints/offset ordering |
| Test Kafka chạy riêng xanh, cả suite lỗi connection refused | Context cache giữ bootstrap URL cũ | Testcontainers lifecycle + Spring context cache |
| Lỗi parser cho event cũ sau deploy | Schema evolution không tương thích | schemaVersion và outstanding outbox rows |

### 20.3. Điều tra một incident cụ thể

**Tình huống:** API POST reserve trả thành công. Inventory PostgreSQL có reservation, Order Service chưa cập nhật sau vài phút.

Thứ tự điều tra hữu ích:

1. Xác nhận **reservationId/orderId** đã commit, đọc chính database authoritative.
2. Tìm **outbox eventId** tương ứng. Nếu không có, kiểm tra transaction writer/exception path.
3. Xem **status, attempts, next_attempt_at, lease_until, published_at** của event.
4. Nếu PENDING/IN_FLIGHT, xem publisher scheduler, DB locks, retries và Kafka connectivity.
5. Nếu PUBLISHED, tìm Kafka record bằng **eventId** và đúng topic/key.
6. Kiểm tra consumer group lag/offset và container errors.
7. Kiểm tra **consumer_inbox** và **stock_projection/order state** tại database đích.
8. Nếu event bị replay, xác nhận cùng **eventId** và idempotent behavior.
9. Nếu event bị gửi không đúng version, kiểm tra publisher concurrency, partition key và projection version.
10. Khi cần replay, thực hiện theo runbook có audit; không tự sửa outbox status để làm dashboard xanh.

**Không kết luận chỉ từ một HTTP 200:** Đó có thể là bằng chứng reservation đã commit, nhưng nếu contract là eventual delivery, phải kiểm tra riêng thời điểm Order Service đã hoàn tất.

### 20.4. Khi outbox backlog tăng nhưng không có errors

Không có exception không có nghĩa pipeline khỏe. Có thể scheduler bị disable, connector stopped, Kafka credentials đổi hoặc consumer giữ offset nhưng không xử lý business event.

Nên có **heartbeat/synthetic event** phù hợp và alert **oldest pending age**, đồng thời bảo đảm synthetic events không tạo business side effects hoặc làm nhiễu metrics.

### 20.5. Không sửa Flyway history, outbox status hoặc Kafka offset một cách tùy tiện

Khi cần khôi phục sau failure:

- **Flyway history** phản ánh migration đã áp dụng, không phải nơi sửa để bỏ qua lỗi.
- **Outbox status** phản ánh attempts/ACK theo policy, không phải cờ để operator set PUBLISHED bằng tay khi chưa kiểm chứng broker.
- **Kafka offset** là consumer progress; reset có thể replay nhiều records và cần inbox/idempotency.

Mọi thao tác sửa trực tiếp DB/offset trong production cần runbook, phê duyệt và quan sát tác động, không biến thành “cách khắc phục tạm” từ một CI test thất bại.

## 21. Bài tập thực hành

### Bài tập A — Chỉ ra hai failure windows của dual write

Inventory Service có:

~~~text
BEGIN PostgreSQL
  UPDATE stock
  INSERT reservation
COMMIT
kafkaTemplate.send("reservation-confirmed", event)
~~~

Hãy:

1. Vẽ sequence diagram khi process crash **ngay sau COMMIT trước send**.
2. Đổi thứ tự gửi Kafka **trước COMMIT**, chỉ ra ghost event khi SQL rollback.
3. Thiết kế migration outbox để lưu intent cùng transaction.
4. Viết Given–When–Then cho một test commit thành công và một test rollback.
5. Phân biệt idempotency của client command với idempotency consumer event.

**Tiêu chí đạt:** Không nói “thêm @Transactional vào method là giải quyết được cả PostgreSQL và Kafka”.

### Bài tập B — Thiết kế claim với SKIP LOCKED và lease

Có hai publishers **P-A** và **P-B**, mỗi publisher claim 20 events. Một publisher có thể chết sau claim.

Hãy thiết kế:

- DDL outbox gồm status, lease_owner, lease_until, delivery_attempts.
- SQL claim transaction ngắn bằng **FOR UPDATE SKIP LOCKED**.
- SQL markPublished chỉ thành công với đúng owner/attempt.
- SQL retry/backoff khi Kafka send thất bại.
- Test hai workers không đồng thời claim một row còn lease hợp lệ.
- Test worker B reclaim sau khi lease A hết và A không thể markPublished bằng attempt cũ.

Giải thích vì sao lease không bảo đảm một worker cũ đã ngừng gửi Kafka.

### Bài tập C — Kafka ACK nhưng PostgreSQL status chưa cập nhật

Cho:

~~~text
Outbox eventId=EVT-42, status=IN_FLIGHT
Kafka đã ACK EVT-42
Publisher crash trước UPDATE status=PUBLISHED
Worker khác retry EVT-42
~~~

Hãy xác định:

1. Event được gửi bao nhiêu lần trong một lịch hợp lệ?
2. Vì sao **producer idempotence** không tự chặn mọi duplicate sau process restart?
3. Consumer inbox schema cần có unique key gì?
4. Dùng Kafka Testcontainers viết test thấy hai records cùng eventId nhưng chỉ một side effect.
5. Kết luận delivery semantics thực sự đã chứng minh.

### Bài tập D — Giao dịch rollback không tạo ghost event

Stock available=1. Request giữ quantity=2.

Hãy viết JUnit integration test trên PostgreSQL Testcontainers để assert:

~~~text
stock.available = 1
reservations cho orderId mới = 0
outbox_events cho orderId mới = 0
~~~

Sau đó kích hoạt publisher khi scheduler đã tắt theo test policy và xác minh không có event từ command lỗi. Không chỉ assert một exception Java mà bỏ qua SQL readback.

### Bài tập E — Event v2 đến trước v1

Một stock aggregate có:

~~~text
v1: available=2
v2: available=1
~~~

Kafka/consumer áp v2 trước v1.

Thiết kế:

1. Projection table có version.
2. SQL UPSERT không cho version thấp ghi đè version cao.
3. EventId inbox dedup.
4. Test v2 → v1 → v2 replay với assertions ở DB.
5. Giải thích vì sao giải pháp trên **không đủ** khi payload chỉ là delta “decrease by 1”.
6. Xác định khi nào cần per-aggregate ordered dispatch hoặc tái xây state từ nguồn authoritative.

### Bài tập F — So sánh polling và Debezium

Một hệ đang dùng polling publisher, muốn chuyển sang Debezium để giảm truy vấn DB.

Hãy đánh giá:

- Outbox DDL có cần đổi từ status/lease sang insert-only không?
- PostgreSQL logical replication/WAL/slot cần những quyền/cấu hình gì?
- Connector offset/restart/snapshot hoạt động như thế nào?
- Khi connector ngừng lâu, vì sao WAL disk có thể tăng?
- Nếu bật cả hai publication paths trong giai đoạn chuyển tiếp, consumer có xử lý duplicate không?
- Bộ test nào chứng minh CDC thực sự chuyển **committed insert** sang Kafka, và rollback không tạo event?

### Bài tập G — Outbox backlog và alert

Hệ thống tạo 3.000 intents/phút, publisher chỉ chuyển 2.000 events/phút. Sau một giờ, backlog tăng bao nhiêu nếu các yếu tố khác giữ nguyên? Hãy:

1. Tính backlog tăng mỗi phút và mỗi giờ.
2. Thiết kế metric **pending_count**, **oldest_pending_age**, **expired_lease_count**.
3. Đề xuất alert theo thời gian chờ chứ không chỉ exception rate.
4. Phân tích tăng batch size/concurrency có thể tạo lock/lease/ordering/DB pressure thế nào.
5. Nêu cách xác định bottleneck nằm ở PostgreSQL claim hay Kafka producer.

### Bài tập H — Consumer gọi API thanh toán

Order Consumer nhận event rồi gọi Payment API; API timeout nhưng thực tế đã thu tiền. Consumer retry, có nguy cơ thu hai lần.

Hãy:

- Chỉ ra tại sao inbox trong PostgreSQL chưa đủ để bảo đảm remote charge exactly once.
- Thiết kế idempotency key cho Payment API hoặc saga compensation phù hợp.
- Xác định transaction boundary ở Order DB và outbox mới (nếu cần).
- Viết integration test với remote test server có thể mô phỏng “đã xử lý nhưng response mất”.
- Chỉ ra sự khác biệt giữa **at-least-once event delivery** và **at-most-once business effect**.

### Bài tập I — Phát hiện data leakage trong outbox

Một developer serialize toàn bộ HTTP request vào outbox, gồm:

~~~json
{
  "authorization": "Bearer eyJ...",
  "customerEmail": "alice@example.invalid",
  "cardNumber": "4111...",
  "quantity": 2
}
~~~

Hãy:

1. Xác định những field không nên đưa vào Kafka/outbox.
2. Thiết kế explicit event DTO có tối thiểu field consumer cần.
3. Đề xuất fixture với marker giả để test payload không chứa secrets.
4. Xác định nơi cần kiểm tra data leakage: PostgreSQL JSONB, Kafka record, consumer logs, DLQ, CI artifacts.
5. Đề xuất retention/ACL phù hợp.

### Bài tập J — Thiết kế release gate

Một thay đổi thêm **warehouseId** vào ReservationConfirmed schema. Hãy lên kế hoạch:

- Unit tests validate event builder.
- DB integration test kiểm tra outbox JSON schemaVersion.
- Kafka integration test đọc event thật.
- Contract test với consumer cũ đọc pending schemaVersion=1.
- Consumer inbox/dedup test replay.
- Multi-instance test khi publishers gửi cùng aggregate theo version.
- CDC connector test nếu dùng WAL.
- Observability và kế hoạch rollback/replay nếu downstream chưa sẵn sàng.

**Tiêu chí đạt:** Không chỉ nói “schema JSON mới hợp lệ” rồi coi đã tương thích với toàn bộ consumer.

## 22. Checklist review transactional outbox và quá trình chuyển sự kiện đến broker

### 22.1. Business transaction và intent

- [ ] Đã xác định rõ hai tài nguyên trong bài toán dual write: **business database** và **message broker**.
- [ ] **Reservation/stock và outbox insert** dùng cùng PostgreSQL database transaction/transaction manager.
- [ ] Không gửi Kafka trước khi business transaction commit để tránh ghost event.
- [ ] Không gửi Kafka sau commit theo cách không có durable intent để tránh missing event.
- [ ] Khi business transaction rollback, cả reservation/stock và outbox đều rollback.
- [ ] Sau COMMIT, outbox có row PENDING trước khi publisher gửi.
- [ ] Event ID được tạo một lần và **bất biến qua retries**.
- [ ] Business command có idempotency key/UNIQUE phù hợp; cùng orderId/payload không sinh hai reservations hoặc events.
- [ ] Atomic conditional UPDATE hoặc concurrency control bảo vệ stock invariant.
- [ ] Event payload phản ánh business fact tại lúc commit, không tự load state mới hơn rồi thay payload khi retry.
- [ ] Event type, aggregate key, version và schemaVersion đã có contract.

### 22.2. Publisher và broker

- [ ] Claim SQL dùng **FOR UPDATE SKIP LOCKED** và transaction DB ngắn khi có nhiều publishers.
- [ ] Claim có **lease_owner, lease_until, delivery_attempts** và reclaim khi worker chết.
- [ ] Publisher không giữ PostgreSQL transaction mở trong lúc chờ Kafka network ACK.
- [ ] **PUBLISHED** chỉ được set sau broker acknowledgment thành công.
- [ ] MarkPublished/scheduleRetry có **owner+attempt fencing** để stale worker không ghi đè row.
- [ ] Lease duration phù hợp batch size, send timeout, latency và backpressure; worker có deadline.
- [ ] Khi Kafka timeout, **không suy luận broker chắc chắn chưa nhận**.
- [ ] Retry phát **cùng eventId**, có backoff/jitter, phân loại transient/permanent errors.
- [ ] DEAD/quarantine có alert, retry policy và thao tác replay được audit.
- [ ] Kafka producer acks/idempotence/retries/serialization/ACL được cấu hình theo broker/client version.
- [ ] Topic/key/partition và thứ tự publisher phù hợp aggregate ordering contract.
- [ ] Không dùng Kafka producer idempotence để tuyên bố exactly-once side effects toàn hệ thống.
- [ ] Có chính sách retention/archival cho PUBLISHED và xử lý PENDING/IN_FLIGHT cũ.

### 22.3. Consumer và version

- [ ] Consumer nhận diện event theo **eventId**, không chỉ theo Kafka offset.
- [ ] Inbox có **UNIQUE (consumer_name, event_id)** hoặc khóa dedup tương đương theo scope.
- [ ] Inbox insert và business/projection update nằm trong **cùng consumer DB transaction**.
- [ ] Kafka offset/ACK được xử lý sau business commit theo listener policy.
- [ ] Redelivery sau consumer DB commit không tạo side effect lần hai.
- [ ] Out-of-order payload snapshot có version/high-watermark guard nếu cần.
- [ ] Nếu event là delta hoặc workflow bắt buộc thứ tự, có chiến lược ordered delivery đủ mạnh.
- [ ] Consumer không dùng event có schemaVersion lạ mà không xử lý lỗi/quarantine đúng.
- [ ] DLT, inbox dedup và outbox producer DEAD được phân biệt rõ.
- [ ] Remote API side effects trong consumer có idempotency/saga policy riêng.

### 22.4. CDC và vận hành

- [ ] Nếu dùng Debezium, PostgreSQL WAL/logical replication, connector, offsets và SMT được test thật.
- [ ] Không bật đồng thời polling publisher và CDC cho cùng intent mà thiếu chiến lược dedup.
- [ ] Có theo dõi replication slot/WAL retention khi connector lag.
- [ ] Outbox JSON/event schema evolution tương thích với pending rows và consumer đang chạy.
- [ ] Không ghi tokens, passwords, payment details hoặc PII không cần thiết vào outbox/Kafka/logs.
- [ ] Tenant context được xác minh, routing/projected data có tenant isolation.
- [ ] Có metrics pending_count, oldest_pending_age, expired_leases, attempts, dead_count, publisher failures và consumer lag.
- [ ] Có correlation từ request/orderId đến outbox eventId, Kafka record và consumer inbox.
- [ ] Có runbook xử lý backlog, broker outage, replay/retention và duplicate incidents.

### 22.5. JUnit, Testcontainers và CI

- [ ] Có DB integration test chứng minh **business state + outbox** cùng commit/rollback bằng PostgreSQL thật.
- [ ] Có negative test quantity không đủ và constraint failure, đọc lại tất cả bảng liên quan.
- [ ] Có test retry cùng command bảo đảm một reservation/outbox intent.
- [ ] Có SQL claim test hai workers, lease expiry, reclaim và stale-owner fencing.
- [ ] Có Kafka Testcontainers test đọc **eventId/key/payload** thật từ topic và kiểm tra PUBLISHED sau ACK.
- [ ] Có test **Kafka ACK trước DB mark** để chứng minh duplicate có thể xảy ra và consumer xử lý đúng.
- [ ] Có inbox replay test và out-of-order version test trên database thật.
- [ ] Khi test listener/CDC end-to-end, thực sự khởi chạy broker/connector/consumer; không chỉ mock.
- [ ] Async assertions có polling + deadline và tín hiệu progress phù hợp; không dùng sleep làm bằng chứng chính.
- [ ] Scheduler/consumer auto-startup được điều khiển theo phạm vi từng suite.
- [ ] Fixture có tenant/orderId/eventId riêng, cleanup đúng ownership và transaction boundary.
- [ ] Spring TestContext cache tương thích với vòng đời PostgreSQL/Kafka Testcontainers.
- [ ] CI chạy đúng Gradle/JUnit tasks, có Docker/container runtime, pinned images và JUnit reports.
- [ ] Logs/test artifacts không lộ event payload nhạy cảm hoặc credentials.
- [ ] Kết luận test nêu rõ đang chứng minh **DB atomicity**, **Kafka publication**, **consumer processing** hay **resilience/ordering**, không đánh đồng chúng.

**Ghi nhớ:** **Transactional outbox không biến PostgreSQL và Kafka thành một distributed transaction.** Nó bảo đảm **business state và ý định phát sự kiện** được ghi bằng **một database commit**. Sau đó, **polling publisher hoặc CDC** chuyển intent tới broker một cách có khả năng retry, thường cần chấp nhận **at-least-once delivery**. Bởi vậy **eventId ổn định, inbox idempotency, aggregate ordering/version, lease fencing, metrics và recovery policy** quan trọng ngang với outbox table. Hãy dùng **JUnit, Spring TestContext và Testcontainers PostgreSQL/Kafka** để kiểm chứng từng ranh giới commit, acknowledgment, rollback và replay trên hệ thống thật, đồng thời giữ fixture cô lập và kết luận chính xác phạm vi bằng chứng trong CI.
