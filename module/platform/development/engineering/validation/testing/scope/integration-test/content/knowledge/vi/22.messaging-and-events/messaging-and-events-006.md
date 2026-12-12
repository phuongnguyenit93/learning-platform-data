# Message trùng, gửi lại và xử lý idempotent

Một consumer có thể xử lý thành công event `OrderPlaced`, commit một bản ghi vào PostgreSQL rồi bị ngắt kết nối **trước khi broker ghi nhận acknowledgment/offset**. Khi consumer được khởi động lại, chính message ấy được giao lần nữa. Nếu handler cứ trừ tồn kho hoặc phát email ở mỗi lần nhận, một đơn hàng có thể bị xử lý hai lần mặc dù broker vẫn đang hoạt động đúng theo cơ chế giao nhận được cấu hình.

**Message trùng, gửi lại và xử lý idempotent** là thiết kế sao cho việc nhận lại cùng một logical event hoặc lặp lại một yêu cầu nghiệp vụ không làm sinh side effect trái hợp đồng. Điều quan trọng không phải là cấm broker giao trùng, mà là **xác định ranh giới tin cậy**, **lưu dấu xử lý bền vững**, **đặt side effect trong transaction thích hợp** và **kiểm thử bằng broker/database thật** để chứng minh tính đúng sau retry, crash và concurrency.

Bài thuộc chương **Messaging và sự kiện** của học phần `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`. Học phần hướng tới thiết kế kiểm thử tích hợp giữa API, service, database, messaging và phụ thuộc bên ngoài, sử dụng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để chạy ổn định trong CI. Các ví dụ sử dụng Java, Spring Boot, PostgreSQL và Kafka; RabbitMQ được so sánh ở các ranh giới tương ứng. Tên topic, schema, annotations và dependencies là ví dụ, cần điều chỉnh theo phiên bản hệ thống thực.

**Kết quả học tập:** sau bài này, người học có thể:

- Giải thích vì sao `at-least-once` dẫn tới redelivery và vì sao một message xuất hiện hai lần chưa chắc là lỗi broker.
- Phân biệt `eventId`, `correlationId`, `idempotencyKey` và khóa nghiệp vụ.
- Thiết kế consumer idempotent bằng **inbox/processed-message ledger**, PostgreSQL unique constraint và transaction.
- Phân biệt deduplication kỹ thuật với idempotency ở mức tác dụng nghiệp vụ.
- Giải thích các giới hạn của Kafka idempotent producer, Kafka transactions, consumer offset và RabbitMQ acknowledgment.
- Kiểm các nhánh lỗi trước commit, sau commit nhưng trước ack, retry, DLQ, replay và concurrency.
- Dùng Kafka/PostgreSQL Testcontainers, JUnit và Spring TestContext để kiểm duplicate delivery và side effect đã commit.
- Tổ chức fixture và cleanup theo ownership để nhiều CI worker không gây nhiễu nhau.

## 1. Mô hình lỗi kinh điển: đã commit nhưng broker chưa biết

Giả sử Checkout phát event `OrderPlaced` để Inventory giữ hàng:

```mermaid
sequenceDiagram
    participant B as Message broker
    participant C as Inventory consumer
    participant DB as PostgreSQL
    B->>C: Deliver OrderPlaced(event-42)
    C->>DB: BEGIN; reserve stock; mark processed
    DB-->>C: COMMIT thành công
    Note over C,B: Process bị kill trước ACK/offset commit
    B->>C: Redeliver event-42 sau restart/rebalance
    C->>DB: Kiểm đã xử lý event-42
    DB-->>C: Đã xử lý; không trừ kho lần nữa
    C-->>B: ACK / hoàn thành để commit offset
```

Bộ test “gửi một event, thấy một reservation” chỉ kiểm đường tốt. Test đáng tin còn phải gửi cùng event thêm lần nữa hoặc tạo failure window tương đương và kiểm **số tác dụng nghiệp vụ vẫn là một**.

### 1.1. Phân biệt bốn loại lặp

| Hiện tượng | Ví dụ | Cách xử lý |
|---|---|---|
| **Broker redelivery** | Cùng Kafka record được consume lại sau offset chưa commit | Lưu dấu event đã xử lý; commit effect trước ack |
| **Producer duplicate** | Producer retry hoặc outbox relay phát hai records chứa cùng event ID | Consumer dedup theo event ID ổn định |
| **Logical duplicate request** | Hai HTTP requests cùng `Idempotency-Key` tạo đơn | Unique business request key, trả cùng kết quả |
| **Hai events khác ID nhưng cùng ý định** | `event-1` và `event-2` đều “reserve order-123” | Unique constraint theo `orderId` / business invariant |

Chỉ chống **cùng event ID** sẽ không bảo vệ nếu producer phát hai events khác ID cho cùng một logical command. Ngược lại, gộp mọi events có cùng `correlationId` sẽ làm mất những sự kiện hợp lệ liên tiếp trong một trace.

### 1.2. Idempotency không đồng nghĩa “xử lý mọi thứ một lần duy nhất”

Tính chất mong muốn thường được diễn đạt:

\[
f(f(s,e),e)=f(s,e)
\]

Với trạng thái \(s\), event \(e\) và hiệu ứng \(f\), áp dụng cùng logical event lần hai không làm thay đổi kết quả nghiệp vụ sau lần đầu. Trong hệ thống thực, side effects gồm database, cache, broker, email và payment provider; tính idempotent phải được đánh giá **theo từng ranh giới**, không chỉ theo số lần method Java được gọi.

Một số actions bản thân đã idempotent, chẳng hạn đặt `status = 'PAID'` khi có điều kiện hợp lệ; nhưng cộng `paid_count = paid_count + 1`, trừ `stock_available = stock_available - qty` hoặc gửi notification không tự idempotent.

## 2. Delivery semantics: at-most-once, at-least-once và exactly-once

| Semantics | Đặc tính mong đợi | Đánh đổi / giới hạn |
|---|---|---|
| **At-most-once** | Không redeliver theo đường bình thường sau khi coi message đã xử lý | Có thể mất message nếu ACK/offset đến trước side effect rồi process chết |
| **At-least-once** | Broker/client có thể giao lại cho đến khi xác nhận | Có duplicate; handler cần idempotency |
| **Exactly-once** trong một miền được định nghĩa | Một số thao tác Kafka stream/read-process-write có atomic/transaction guarantees | Không mặc định bao phủ PostgreSQL, email, REST call, payment |

Tên “exactly once” chỉ có nghĩa trong **phạm vi mà giao thức/transaction thực sự quản lý**. Kafka transactions có thể phối hợp records/offsets trong Kafka theo thiết kế phù hợp. Chúng **không tự gộp** một PostgreSQL commit và một Kafka offset commit vào cùng distributed transaction. Vì vậy, một ứng dụng Kafka → PostgreSQL thường vẫn cần idempotent consumer.

### 2.1. Cửa sổ lỗi có thể tạo duplicate hoặc mất message

```text
Nhận message
    |
    v
Xác minh / ghi database
    |
    v
Commit database
    |
    v
ACK / commit consumer offset
```

- Nếu ACK/offset được xác nhận **trước** DB commit và process chết: rủi ro **mất tác dụng nghiệp vụ**.
- Nếu DB commit **trước** ACK và process chết: rủi ro **redelivery**, cần idempotency.
- Nếu broker transaction và DB transaction độc lập: không có bảo đảm atomic tự động giữa hai bên.
- Nếu response/ack timeout, caller đôi khi **không biết** thao tác đã commit chưa; phải đối chiếu trạng thái thay vì giả định rollback.

Thực hành phổ biến là ưu tiên redelivery có kiểm soát kèm idempotent side effect thay vì đánh đổi bằng mất message.

## 3. Một message có thể bị giao lại từ đâu?

Các cơ chế cụ thể khác nhau theo broker và consumer library, nhưng những nguồn duplicate thường gặp gồm:

1. Publisher gửi thành công nhưng không nhận được confirmation, nên gửi lại.
2. Transactional outbox relay publish rồi chết trước khi đánh dấu record outbox đã publish.
3. Kafka consumer xử lý record và commit PostgreSQL nhưng chưa commit offset.
4. Consumer group rebalance khiến records chưa được commit offset được đọc lại.
5. RabbitMQ consumer bị disconnect hoặc `nack(requeue=true)` khiến message quay lại queue.
6. Handler throw exception và listener container/error handler tiến hành retry.
7. Operator replay một khoảng Kafka offset hoặc re-drive từ DLQ.
8. Network partition/timeout khiến client không rõ broker đã nhận publish chưa.
9. Hai lần tạo logical event từ cùng request do API retry thiếu idempotency.
10. Hai listeners/subscriptions cùng quan sát event nếu thiết kế topic/queue/group yêu cầu broadcast.

**Điểm phân biệt:** broadcast có chủ đích tới *hai consumer services khác nhau* không phải duplicate của cùng một consumer. Nếu Billing và Inventory cùng cần xử lý `OrderPlaced`, mỗi bên phải có namespace xử lý riêng; không được đặt một dedupe key toàn hệ thống khiến Inventory vô tình ngăn Billing.

## 4. Kafka và RabbitMQ: ack không giống nhau

Kafka và RabbitMQ có những mô hình điều phối khác nhau; viết test phải đúng broker đang sử dụng.

| Chủ đề | Kafka consumer group | RabbitMQ consumer |
|---|---|---|
| Định danh tiến độ | Offset theo topic-partition và consumer group | Delivery/ack trong channel/queue |
| Nhận lại message | Offset chưa commit, seek/rebalance/restart | Unacked delivery bị requeue/disconnect/nack |
| Xác nhận | Commit offset do client/container quản lý | `basicAck` hoặc ack mode/container policy |
| Retry | Error handler, seek/retry topics, offset strategy | Requeue, dead-letter exchange, delayed retry topology |
| Ordering | Thứ tự records trong từng partition | Thứ tự queue có thể ảnh hưởng bởi retry, concurrency, priority |
| “Đã đọc” khác “đã xử lý” | Poll record chưa có nghĩa DB commit | Deliver chưa có nghĩa consumer ack |
| Đọc lại lịch sử | Replay offsets/retention | Phụ thuộc queue/DLQ/topology, không giống Kafka log |
| Dedup nên dựa vào | Stable event/business identity | Stable event/business identity |

### 4.1. Kafka offset commit là tiến độ của consumer group

Kafka offset xác định vị trí sẽ đọc tiếp trên partition. Nếu consumer commit offset sau DB write nhưng crash xảy ra trước offset commit, record vẫn có thể được giao lại. Nếu bạn đổi `group.id` trong test để “đọc lại mọi event”, bạn có thể đang tạo một **consumer độc lập** chứ không phải tái tạo đúng retry của nhóm đang vận hành; cần ghi rõ mục tiêu.

**Không lấy offset làm idempotency key nghiệp vụ:** offset xác định bản ghi trong một topic-partition cụ thể, có thể thay đổi khi event được republish/replayed ở topic khác; nhiều broker records có thể chứa cùng eventId nhưng khác offset.

### 4.2. RabbitMQ delivery tag chỉ có ý nghĩa trong channel

Với manual ack, `deliveryTag` dùng xác nhận delivery trên channel cụ thể; không phải identity bền vững của logical event. Một message được redeliver có thể có delivery tag khác. Đừng lưu delivery tag vào inbox làm dedupe key.

Khi listener nhận event rồi làm DB commit, ack nên xảy ra theo policy **sau khi** DB transaction thành công. Nếu listener throw và container chọn nack/requeue, redelivery phải an toàn. Nếu dùng DLX/DLQ, kiểm topology và điều kiện dead-letter thực tế; không mặc định mọi lỗi tự động đến DLQ.

## 5. Event envelope: phải có identity bền vững

Một event contract minh họa:

```json
{
  "eventId": "ce9e2745-d11b-46a6-8ba5-99bce7a4093e",
  "eventType": "OrderPlaced",
  "schemaVersion": 1,
  "aggregateType": "Order",
  "aggregateId": "4d2df24e-1f71-4b1c-b07d-d7f361eaa02c",
  "aggregateVersion": 3,
  "tenantId": "6a944ef6-e383-48b0-9bb1-e8fa7f6052f8",
  "correlationId": "27e3988b-c34d-4a09-b6a8-11caf9e93fde",
  "causationId": "e14ca670-2a56-43ef-b4ac-273722cc52c6",
  "occurredAt": "2026-12-12T03:00:00Z",
  "payload": {
    "orderId": "4d2df24e-1f71-4b1c-b07d-d7f361eaa02c",
    "sku": "book-001",
    "quantity": 2
  }
}
```

Các trường có vai trò khác nhau:

| Trường | Vai trò | Có dùng để dedupe? |
|---|---|---|
| `eventId` | Định danh một **logical event** | Có, trong namespace consumer phù hợp |
| `aggregateId` | Resource sở hữu state | Có thể tham gia business uniqueness |
| `aggregateVersion` | Thứ tự/version state của aggregate | Dùng kiểm thứ tự, stale/out-of-order |
| `correlationId` | Liên kết nhiều hoạt động trong một flow | **Không** dùng đơn lẻ để dedupe |
| `causationId` | Event/command trước tạo ra event này | Không thay thế eventId |
| `tenantId` | Ranh giới multi-tenant | Có thể là thành phần composite ownership key |
| `schemaVersion` | Phiên bản định dạng payload | Không phải message identity |
| `idempotencyKey` | Identity của request/command tạo side effect | Cần nếu chống logical duplicate requests |

### 5.1. Producer phải giữ `eventId` khi retry

Nếu outbox relay gửi lại **cùng một event**, nó phải giữ `eventId` đã lưu. Đừng sinh UUID mới trong mỗi lần `KafkaTemplate.send(...)` retry, vì consumer sẽ tưởng đó là logical event mới.

Một request mới có thể dẫn tới event khác `eventId`; khi cùng business command bị API retry, cần **request idempotency** ở phía producer/order service để không sinh nhiều events cho cùng ý định.

### 5.2. Cùng `eventId` nhưng payload khác: bất thường cần phát hiện

Nếu hai records có cùng `eventId` nhưng khác `quantity`, có thể là producer bug, data corruption hoặc contract violation. Nếu consumer chỉ “đã thấy ID nên bỏ qua” thì có thể che bug đáng kể. Có thể lưu thêm `payload_hash` hoặc schema/version và kiểm mismatch theo chính sách:

- **Cùng event ID + cùng canonical payload:** duplicate hợp lệ; không làm lại side effect.
- **Cùng event ID + payload mâu thuẫn:** ghi metric/security diagnostic và xử lý như data integrity violation; không tự dùng payload mới đè trạng thái cũ.
- **Cùng order ID + event ID khác:** xem business operation có nên thực hiện hai lần hay chỉ một lần; không áp dụng một quy tắc chung cho mọi event type.

Nếu dùng hash, phải định nghĩa canonical serialization để tránh hai biểu diễn JSON tương đương cho hashes khác nhau. Không dùng một hash yếu tùy tiện để quyết định sự kiện quan trọng giống nhau.

## 6. Ba tầng idempotency phải thiết kế riêng

**Tầng 1 — Transport redelivery:** cùng record hoặc event ID đến nhiều lần. Bảo vệ bằng inbox ledger, event ID và transaction.

**Tầng 2 — Business intent:** hai events có thể khác event ID nhưng cùng logical command (ví dụ reserve cùng order). Bảo vệ bằng unique business key, state-machine preconditions, idempotency key và domain rules.

**Tầng 3 — External side effects:** email, payment provider, webhook hoặc broker publish. PostgreSQL unique constraint không tự chống double-charge nếu mỗi retry lại gọi payment API. Cần provider-side idempotency key, outbox, saga/reconciliation hoặc chính sách tương ứng.

```mermaid
flowchart TD
    E["OrderPlaced event"] --> D{"Inbox đã nhận eventId?"}
    D -- "Có" --> ACK["Không làm lại DB effect; ACK"]
    D -- "Chưa" --> T["PostgreSQL transaction"]
    T --> B{"Order đã được reserve?"}
    B -- "Có" --> M["Ghi nhận event đã tiêu thụ; không trừ kho lần nữa"]
    B -- "Chưa" --> U["Reserve / update stock có constraint"]
    U --> O["Insert outbox event cần publish"]
    M --> C["Commit inbox cùng transaction"]
    O --> C
    C --> ACK
```

Trong cùng một consumer service, handler có thể cần cả **inbox uniqueness** lẫn **business uniqueness**. Unique event ID bảo vệ redelivery; unique `reservation.order_id` bảo vệ hai messages khác ID cùng cố tạo một reservation.

## 7. PostgreSQL inbox/processed-message ledger

Một thiết kế phổ biến lưu những events đã xử lý thành công theo consumer name:

```sql
CREATE TABLE processed_messages (
    consumer_name VARCHAR(100) NOT NULL,
    event_id UUID NOT NULL,
    tenant_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    payload_hash TEXT,
    PRIMARY KEY (consumer_name, event_id)
);

CREATE INDEX idx_processed_messages_time
    ON processed_messages (processed_at);
```

`consumer_name` xác định nghiệp vụ consumer, ví dụ `inventory-reservation-v1`. Hai services khác nhau có thể xử lý cùng eventId mà không ngăn nhau. Nếu event IDs chỉ duy nhất **trong từng tenant**, composite primary key phải bao gồm `tenant_id`; nhưng nếu eventId đã được hợp đồng bảo đảm global uniqueness, có thể kiểm tenant tương ứng trong ledger và xử lý eventId bị tái sử dụng giữa tenants như contract violation.

### 7.1. Reserve inventory có unique business key

```sql
CREATE TABLE inventory_stock (
    sku TEXT PRIMARY KEY,
    available BIGINT NOT NULL,
    CONSTRAINT ck_stock_nonnegative CHECK (available >= 0)
);

CREATE TABLE inventory_reservations (
    reservation_id UUID PRIMARY KEY,
    order_id UUID NOT NULL UNIQUE,
    sku TEXT NOT NULL,
    quantity BIGINT NOT NULL CHECK (quantity > 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

Các constraints có mục đích khác nhau:

- `processed_messages(consumer_name,event_id)` chống xử lý lại **cùng event**.
- `inventory_reservations.order_id UNIQUE` chống tạo hai reservations cho cùng order khi producer lỡ phát hai events khác ID.
- `inventory_stock.available >= 0` bảo vệ invariant tồn kho ngay tại database.
- `quantity > 0` kiểm tính hợp lệ input trước khi trừ tồn.
- `inventory_stock.sku PK` định danh row bị tranh chấp.

Nếu nghiệp vụ cho phép nhiều reservations trên cùng order (ví dụ từng line item), unique key phải thay thành cặp `(order_id, line_id)` hoặc natural key tương ứng. Không copy constraints mà không đối chiếu domain contract.

## 8. Transaction xử lý inbox và nghiệp vụ phải là một

Phương án sai:

```text
INSERT processed_messages  -- transaction A commit
UPDATE inventory_stock     -- transaction B lỗi / rollback
=> Lần retry thấy event đã xử lý, bỏ qua, mất reservation.
```

Phương án đúng cho side effect **chỉ trong một PostgreSQL database**:

```text
BEGIN
  INSERT processed_messages (dedupe gate)
  UPDATE inventory_stock (conditional)
  INSERT inventory_reservations
  INSERT outbox_events (nếu phát tiếp)
COMMIT
Sau đó mới ACK/offset commit theo broker/container policy.
```

Nếu một bước DB lỗi trước commit, inbox marker cũng rollback, lần retry còn cơ hội thực hiện lại. Nếu DB commit thành công nhưng ack lỗi, lần redelivery thấy inbox marker và không làm lại side effect.

### 8.1. SQL claim event qua `ON CONFLICT DO NOTHING`

```sql
INSERT INTO processed_messages
    (consumer_name, event_id, tenant_id, payload_hash)
VALUES
    ('inventory-reservation-v1', :event_id, :tenant_id, :payload_hash)
ON CONFLICT (consumer_name, event_id)
DO NOTHING
RETURNING event_id;
```

Nếu không có row được trả, eventId đã tồn tại trong ledger. Dù vậy, handler vẫn cần kiểm payload/tenant tương ứng theo policy nếu có khả năng event ID bị tái sử dụng sai. `ON CONFLICT DO NOTHING` không biến mọi lỗi dữ liệu khác thành duplicate hợp lệ.

PostgreSQL unique index giúp điều phối race giữa hai transactions cùng insert `consumer_name,event_id`: một transaction có thể phải chờ transaction kia commit/rollback trước khi kết quả conflict được xác định. Chỉ làm `SELECT exists` rồi `INSERT` là **check-then-act race**, không đủ cho concurrent consumers.

## 9. Ví dụ service idempotent với Spring transaction và JDBC

Sau đây là khung minh họa cho một listener nhận `OrderPlaced` đã được parse/validate. Đối với PostgreSQL schema ở mục 7, service có thể dùng `JdbcTemplate`:

```java
@Service
public class ReserveInventoryHandler {

    private static final String CONSUMER =
        "inventory-reservation-v1";

    private final JdbcTemplate jdbc;
    private final OutboxRepository outbox;

    public ReserveInventoryHandler(
            JdbcTemplate jdbc,
            OutboxRepository outbox) {
        this.jdbc = jdbc;
        this.outbox = outbox;
    }

    @Transactional
    public void handle(OrderPlaced event) {
        int claimed = jdbc.update(
            """
            INSERT INTO processed_messages
                (consumer_name, event_id, tenant_id)
            VALUES (?, ?, ?)
            ON CONFLICT (consumer_name, event_id)
            DO NOTHING
            """,
            CONSUMER,
            event.eventId(),
            event.tenantId()
        );

        if (claimed == 0) {
            return; // Redelivery: đã commit ở lần trước.
        }

        int updated = jdbc.update(
            """
            UPDATE inventory_stock
               SET available = available - ?
             WHERE sku = ?
               AND available >= ?
            """,
            event.quantity(),
            event.sku(),
            event.quantity()
        );

        if (updated != 1) {
            throw new InsufficientStockException(event.sku());
        }

        jdbc.update(
            """
            INSERT INTO inventory_reservations
                (reservation_id, order_id, sku, quantity)
            VALUES (?, ?, ?, ?)
            """,
            UUID.randomUUID(),
            event.orderId(),
            event.sku(),
            event.quantity()
        );

        outbox.insertInventoryReserved(event);
    }
}
```

`OrderPlaced`, `OutboxRepository`, `InsufficientStockException` là domain types giả định cần định nghĩa; snippet dùng Java text blocks và Spring Framework phiên bản phù hợp. `OutboxRepository` phải dùng **cùng transaction/datasource** nếu muốn outbox commit nguyên tử với stock/reservation/inbox. Với dữ liệu thật, cần validation `quantity > 0`, `tenantId`, `eventId`, input schema và policy khi thiếu stock trước khi xử lý.

### 9.1. Vì sao duplicate branch không trừ kho?

Lần đầu, marker được insert (affected rows = 1), các thay đổi nghiệp vụ chạy trong cùng transaction. Lần thứ hai, `ON CONFLICT DO NOTHING` trả affected rows = 0, handler kết thúc mà không trừ stock thêm. Đây là idempotency đối với **cùng eventId**.

### 9.2. Vì sao marker không che business failure?

Nếu `UPDATE inventory_stock` không cập nhật row nào và handler throw unchecked exception, Spring transaction thông thường rollback toàn bộ transaction, bao gồm marker mới insert. Lần redelivery có thể thử lại. Nhưng đây là hai điều kiện cần phân biệt: **thiếu stock vĩnh viễn** có thể là business failure không nên retry vô hạn; cần phân loại poison/permanent failure và lưu kết quả nghiệp vụ có chủ đích (ví dụ rejection event) hoặc DLQ/reconciliation theo contract.

### 9.3. Business duplicate với eventId khác

Hai events khác ID nhưng có cùng `orderId` có thể cùng vào handler, cả hai qua inbox claim của riêng mình. Unique constraint trên `inventory_reservations.order_id` sẽ làm một transaction fail, **nhưng nếu nó fail sau khi đã trừ stock**, transaction phải rollback để stock không mất thêm. Một event đó không nên bị retry vô hạn chỉ vì business state đã thành công qua event khác; cần quyết định “already reserved” một cách bền vững và ghi nhận event/metric theo domain policy.

Không chỉ bắt unique violation rồi return trong một transaction PostgreSQL đã lỗi: transaction có thể ở trạng thái aborted/rollback-only. Tốt hơn là thiết kế **business idempotent operation** rõ ràng, kiểm existing reservation với đúng order payload, thực hiện insert atomically và xử lý conflict bằng cơ chế phù hợp.

## 10. Hai lớp bảo vệ đồng thời: event identity và business key

`eventId` giúp biết “đã xử lý chính event này chưa”. `orderId` hoặc `reservationKey` giúp biết “ý định nghiệp vụ này đã có kết quả chưa”. Khi nguồn có thể tạo logical duplicate events với ID khác nhau, consumer cần cả hai.

### 10.1. Business reservation là một state machine

Xét một order duy nhất:

```text
NOT_RESERVED
    |
    +-- Reserve(orderId, sku, qty) --> RESERVED
    |
RESERVED
    +-- Duplicate cùng payload --> RESERVED (no-op)
    +-- Duplicate payload khác --> CONFLICT / INVESTIGATE
    +-- Cancel có eventId riêng --> RELEASED
    |
RELEASED
    +-- Repeated cancel --> RELEASED (no-op)
```

Có thể dùng PostgreSQL `UNIQUE (order_id, line_id)` và khóa business key, đồng thời so sánh giá trị `sku`/`quantity` của reservation đã có. Nếu gặp cùng order/line nhưng payload khác, **không âm thầm coi là duplicate thành công**.

### 10.2. “Read then write” không đủ cho concurrency

Anti-pattern:

```java
if (!reservationRepository.existsByOrderId(orderId)) {
    stockRepository.decrease(sku, quantity);
    reservationRepository.save(
        new Reservation(orderId, sku, quantity)
    );
}
```

Hai transactions có thể cùng đọc `exists=false` rồi cùng trừ stock. Dù unique constraint ở bước insert cuối giúp chặn hai reservations, nếu stock update đã commit trong transaction khác hoặc error handling không rollback đúng, side effect có thể sai.

**Giải pháp:** dựa vào unique constraint/atomic upsert, transaction và domain state transition có điều kiện. Với một database chung, áp dụng các write operations atomically và kiểm outcome; với nhiều databases/services, cần saga/outbox/idempotency riêng ở từng boundary.

### 10.3. Một cách tổ chức business idempotency

1. Bắt đầu transaction của handler.
2. Claim event ID trong inbox.
3. Kiểm hoặc tạo business operation theo natural unique key bằng cơ chế atomic.
4. Nếu operation đã tồn tại, so sánh payload/semantics và xác định no-op hoặc conflict.
5. Chỉ thay đổi stock khi đã xác định lần này là lần tạo reservation đầu tiên.
6. Ghi outbox result trong cùng DB transaction.
7. Commit.
8. Chỉ sau đó mới cho broker ghi nhận xử lý.

Không coi “trả HTTP 200 hoặc listener không throw” là đủ; cần kiểm committed data, quantity và downstream effects.

## 11. Ordering: duplicate và out-of-order không phải một lỗi

Với Kafka, thứ tự của records được bảo đảm **trong một partition** theo các điều kiện của producer/broker, không phải thứ tự toàn bộ topic giữa nhiều partitions. Nếu muốn các events của cùng order có thứ tự ổn định, publisher thường dùng `orderId` làm partition key. Tuy vậy, retry, DLQ/replay, external producers hoặc multiple topics vẫn có thể tạo out-of-order observations.

Ví dụ:

```text
OrderPlaced(order-1, aggregateVersion=1)
OrderPaid(order-1, aggregateVersion=2)
OrderCancelled(order-1, aggregateVersion=3)
```

Nếu consumer đã cập nhật state ở version 3 rồi nhận event version 2 do replay, không nên đưa order quay ngược về PAID.

### 11.1. Lưu version cuối đã áp dụng

```sql
CREATE TABLE order_projection (
    order_id UUID PRIMARY KEY,
    state VARCHAR(32) NOT NULL,
    last_version BIGINT NOT NULL CHECK (last_version >= 0)
);
```

Một cập nhật có điều kiện:

```sql
UPDATE order_projection
SET state = :new_state,
    last_version = :incoming_version
WHERE order_id = :order_id
  AND last_version = :incoming_version - 1;
```

Kết quả affected rows = 0 có thể là **duplicate/stale event**, **gap event**, **order chưa tồn tại**, hoặc concurrency conflict. Không tự gộp chúng thành “đã xử lý”:

- Incoming version bằng last applied: kiểm event/payload identity, có thể là duplicate.
- Incoming version nhỏ hơn last applied: stale event, cần policy bỏ qua/kiểm lại.
- Incoming version lớn hơn last applied + 1: gap, có thể phải chờ/retry hoặc fetch snapshot.
- Incoming version = last applied + 1: áp dụng nếu transition hợp lệ.
- Resource chưa tồn tại: cần xử lý create event hoặc bootstrap theo contract.

Dedupe eventId và kiểm aggregate version giải quyết **hai bài toán khác nhau**.

### 11.2. Không dựa vào timestamp để sửa toàn bộ ordering

`occurredAt` do producer ghi có thể chịu clock skew, không đồng nhất giữa services và không có total order đáng tin. Đối với state machines nghiêm ngặt, dùng version/sequence gắn với aggregate source of truth hoặc cơ chế ordering được thiết kế. Test cần bao gồm stale, gap, duplicate và concurrent events.

## 12. Listener Spring Kafka: transaction ở đâu, ack ở đâu?

Với Spring for Apache Kafka, phương thức `@KafkaListener` được container gọi khi record đến. Container/error handler có thể quyết định retry, seek, delivery attempts và offset commits theo cấu hình. Một cách tổ chức rõ:

```java
@Component
public class OrderPlacedListener {

    private final ObjectMapper mapper;
    private final ReserveInventoryHandler handler;

    public OrderPlacedListener(
            ObjectMapper mapper,
            ReserveInventoryHandler handler) {
        this.mapper = mapper;
        this.handler = handler;
    }

    @KafkaListener(
        topics = "orders.placed.v1",
        groupId = "inventory-reservation-v1"
    )
    public void receive(String json) throws Exception {
        OrderPlaced event =
            mapper.readValue(json, OrderPlaced.class);

        handler.handle(event);
        // handler.handle() trả về sau khi Spring DB transaction
        // đã hoàn tất, nếu gọi qua Spring-managed proxy.
        // Listener trả về bình thường -> container ACK/commit offset
        // theo AckMode và error handler được cấu hình.
    }
}
```

Trong ví dụ này, `handler` là Spring bean có method public `@Transactional`. Nếu tạo handler bằng `new` hoặc dùng self-invocation khiến transaction proxy bị bỏ qua, code không còn transaction boundary dự kiến.

**Cần cấu hình rõ:**

- Consumer `enable.auto.commit=false` nếu dùng container-managed offsets theo chính sách của dự án.
- Listener `AckMode.RECORD`, `BATCH`, `MANUAL` hoặc `MANUAL_IMMEDIATE` tùy semantics mong muốn.
- Error handler retry/backoff/DLT cho những exceptions có thể hồi phục.
- Concurrency và partition assignment; không suy rằng nhiều threads cùng xử lý một partition tại cùng thời điểm.
- Serialization/deserialization failure, vì lỗi có thể xảy ra **trước khi** gọi listener.
- Nếu dùng Kafka transactions, phân biệt Kafka transaction với PostgreSQL transaction.

### 12.1. Vì sao thường không commit offset trước business commit?

Nếu listener báo success trước khi DB transaction commit, container có thể đánh dấu tiến độ dù side effect chưa bền vững; khi process chết sẽ mất operation. Thiết kế synchronous handler với DB transaction commit trước listener return là một lựa chọn giúp redelivery an toàn.

Vẫn cần fault-injection test tại ranh giới **sau DB commit, trước consumer progress commit** vì đây là cửa sổ sinh duplicate dù code hoạt động đúng.

### 12.2. Manual ack không phải phép màu

Ví dụ nếu cần manual acknowledgment:

```java
@KafkaListener(
    topics = "orders.placed.v1",
    groupId = "inventory-reservation-v1"
)
public void onMessage(
        ConsumerRecord<String, String> record,
        Acknowledgment acknowledgment) throws Exception {

    OrderPlaced event =
        mapper.readValue(record.value(), OrderPlaced.class);

    handler.handle(event);  // DB commit trước.
    acknowledgment.acknowledge();
}
```

Chỉ dùng `acknowledgment.acknowledge()` khi listener container đã được cấu hình manual AckMode phù hợp. Ack trong Spring Kafka có thể đánh dấu tiến độ/commit theo container semantics, không đồng nhất với việc broker đã xác nhận một durable side effect ở hệ khác. Nếu throw trước ack, redelivery/retry do error handler quyết định.

### 12.3. RabbitMQ listener

Với Spring AMQP `@RabbitListener`, có thể dùng container acknowledgment tự động theo success/exception hoặc manual `basicAck`/`basicNack` với channel delivery tag. Quy tắc nghiệp vụ vẫn là **DB transaction commit trước khi ACK**; RabbitMQ delivery tag không phải dedup key. Việc reject/requeue/DLQ tùy policy và topology, không có một mapping Kafka offset → RabbitMQ delivery tag đơn giản.

## 13. Transactional outbox ở phía producer

Consumer idempotent chỉ là một nửa hệ thống. Nếu OrderService cần vừa commit order trong PostgreSQL vừa phát `OrderPlaced` sang Kafka, mô hình không có outbox dễ gặp dual-write failure:

```text
Transaction DB COMMIT order thành công
Kafka publish thất bại
=> Order tồn tại nhưng không có event.
```

Hoặc chiều ngược lại:

```text
Kafka publish thành công
DB transaction rollback
=> Consumer nhận event cho order không tồn tại.
```

Một **transactional outbox** ghi order và event row trong cùng DB transaction; relay độc lập đọc outbox và publish.

```mermaid
sequenceDiagram
    participant API as Order API
    participant DB as PostgreSQL
    participant REL as Outbox relay
    participant MQ as Kafka
    participant CON as Inventory consumer
    API->>DB: BEGIN; INSERT order; INSERT outbox
    DB-->>API: COMMIT
    REL->>DB: Fetch unpublished outbox
    REL->>MQ: Publish OrderPlaced(event-42)
    MQ-->>REL: Broker confirmation
    Note over REL: Relay crash trước khi đánh dấu sent
    REL->>MQ: Publish lại OrderPlaced(event-42)
    MQ->>CON: Giao cả hai records
    CON->>DB: Inbox + business idempotency
```

### 13.1. Stable event ID phải được lưu trong outbox

```sql
CREATE TABLE outbox_events (
    event_id UUID PRIMARY KEY,
    aggregate_id UUID NOT NULL,
    event_type TEXT NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    published_at TIMESTAMPTZ
);

CREATE INDEX idx_outbox_pending
    ON outbox_events (created_at)
    WHERE published_at IS NULL;
```

Relay đọc outbox có thể publish một event nhiều lần do crash/network timeout. `event_id` phải giữ nguyên khi retry và không đổi payload. Đánh dấu `published_at` sau broker confirmation làm giảm nguy cơ mất event, **không loại bỏ hoàn toàn duplicate** do failure window.

### 13.2. Relay concurrency và `SKIP LOCKED`

Khi nhiều relay workers cùng quét outbox, có thể dùng row locking/claim mechanism như `FOR UPDATE SKIP LOCKED` trong transaction phù hợp để tránh cùng publish một record trong một lượt bình thường. Tuy nhiên:

- Không giữ PostgreSQL transaction khóa row quá lâu nếu network publish chậm.
- Nếu claim/lease hết hạn hoặc process chết, record phải có thể được retry.
- Một relay có thể publish thành công rồi crash trước khi cập nhật DB; **consumer vẫn phải idempotent**.
- Cần theo dõi lag và DLQ/retry của publisher, không xóa outbox row ngay khi publish bắt đầu.

## 14. External side effects không nằm trong DB transaction

Giả sử consumer nhận `PaymentRequested` rồi gọi payment provider. Nếu provider charge thành công nhưng response timeout, consumer retry cùng message có thể charge lại.

**Không thể chỉ viết:**

```text
BEGIN PostgreSQL
  INSERT processed_messages
  HTTP POST /payments/charge
COMMIT PostgreSQL
```

PostgreSQL rollback không tự hoàn tác charge HTTP đã thực hiện. Việc ghi inbox cùng transaction không biến một external HTTP call thành atomic.

### 14.1. Thiết kế an toàn hơn

1. Xây stable provider-side idempotency key theo business operation (`paymentId`, `orderId` + operation type).
2. Gửi **cùng** key cho mọi retry cùng operation, theo cơ chế provider hỗ trợ.
3. Lưu intent và trạng thái operation bền vững.
4. Nếu kết quả request timeout không rõ, query/reconcile với provider trước khi quyết định retry theo hợp đồng.
5. Không giữ một PostgreSQL transaction mở vô hạn khi chờ provider.
6. Có compensation/saga đối với những actions không thể rollback.
7. Test với provider HTTP stub ở tầng contract và, nếu cho phép, sandbox riêng cho provider thật.

### 14.2. “Đã ghi inbox” không phải luôn “đã hoàn tất external effect”

Nếu handler ghi marker processed rồi enqueue việc gọi provider sau DB commit, marker chỉ chứng minh **việc nhận message đã được chấp nhận để xử lý tiếp**, không chứng minh provider đã hoàn tất. Cần state machine riêng cho downstream job, retry policy và idempotency key. Không đặt marker name “processed” với semantics mập mờ; có thể tách `inbox_received`, `operation_state` và `outbox_dispatched`.

## 15. Retry: phân loại transient, permanent và unknown outcome

Một retry policy tốt dựa vào **khả năng thay đổi outcome** nếu thử lại, không chỉ exception class.

| Nhóm | Ví dụ | Xử lý thường gặp |
|---|---|---|
| Transient infrastructure | DB connection timeout, broker tạm unavailable | Retry có giới hạn/backoff, theo policy |
| Transient concurrency | Lock timeout, serialization failure | Retry transaction có giới hạn và jitter |
| Permanent malformed event | JSON sai schema, thiếu mandatory fields | DLT/DLQ/quarantine và alert |
| Permanent business rejection | Không đủ tồn kho, order invalid state | Domain rejection/result event hoặc DLQ theo contract |
| Unknown outcome | Commit/HTTP response timeout sau external effect | Reconcile/idempotency, không retry mù |
| Code bug | NullPointerException/invalid mapping | Chặn retry storm, DLQ/alert sau budget |
| Dependency outage kéo dài | IdP/payment/broker mất nhiều phút | Circuit breaker/backoff, giữ event an toàn |

Không dùng `catch (Exception ignored)` rồi trả thành công để container commit offset: như vậy message hỏng có thể mất mà không có record failure. Cũng không retry vô hạn một malformed payload vì chỉ gây poison loop và làm block partition/queue.

### 15.1. Backoff + jitter + retry budget

Ví dụ backoff theo lũy thừa:

\[
d_n = \min(d_{\max}, d_0 \cdot 2^n)
\]

Jitter giúp tránh nhiều consumers retry đồng thời khi dependency phục hồi. Ngoài delay, cần **giới hạn số lần, tổng thời gian hoặc tuổi của message**; nếu quá budget, chuyển sang terminal failure/DLQ với correlation ID và evidence. Đừng tăng retry count chỉ để test “hết đỏ”; cần xác định nguyên nhân và latency budget.

### 15.2. Retry ở nhiều tầng có thể nhân lên

Producer retry, broker redelivery, listener error handler, service-level `@Retryable` và HTTP-client retry có thể lồng nhau. Ví dụ mỗi tầng retry 3 lần có thể tạo nhiều hơn mong đợi số calls downstream.

Với side effects không idempotent, lặp chồng tầng là rủi ro nghiêm trọng. Quy định **tầng sở hữu retry** cho từng dependency; test đếm attempts theo đúng boundary, không chỉ đếm số lần method outer được gọi.

## 16. Dead-letter queue/topic: trạng thái cuối hay bãi bỏ quên?

DLQ hoặc Kafka dead-letter topic (DLT) giữ thông tin message không thể xử lý theo retry policy. Nó không phải giải pháp tự động cho “exactly once”, và không được xem là message đã hoàn tất nghiệp vụ.

Một DLT record nên giữ đủ context được phép:

- Original `eventId`/payload hoặc pointer bền vững đến payload.
- Topic/partition/offset hoặc queue/routing context.
- Consumer name, attempt count, error category/reason.
- Correlation ID, tenant scope đã xử lý an toàn.
- Schema version và thời điểm lỗi.
- Redrive/replay history và trạng thái đã được xử lý hay chưa.

Không đẩy credentials/PII không cần thiết vào DLQ hoặc logs; DLQ có chính sách truy cập, retention và deletion tương ứng.

### 16.1. Replay từ DLQ phải giữ event identity

Một operator sửa nguyên nhân lỗi rồi redrive event. Nếu event vẫn mang cùng `eventId`:

- Nếu trước đó DB transaction rollback sạch: inbox không có marker; redrive có thể xử lý lần đầu.
- Nếu DB commit rồi ack/DLT bị lỗi: inbox đã có marker; redrive là no-op với business effect.
- Nếu một phần external effect đã xảy ra: cần reconciliation theo business operation, không chỉ inbox.
- Nếu payload được “sửa” thủ công, phải quyết định version/new event ID và audit; không âm thầm đổi ý nghĩa của cùng eventId.

### 16.2. DLQ không loại trừ cần alert

Một partition/queue có thể tiếp tục chạy trong khi hàng nghìn messages bị đưa vào DLQ. Nếu dashboard chỉ báo consumer alive, nhóm có thể bỏ lỡ mất chức năng nghiệp vụ. Theo dõi DLT depth, age, reason distribution, số lần redrive và reconciliation lag.

## 17. Retention của inbox: dedupe marker sống bao lâu?

Một thiết kế có TTL bảy ngày cho `processed_messages` có thể là đủ khi broker retention chỉ hai ngày và policy không cho replay lịch sử. Nhưng nếu operator có thể redrive event từ archive sau sáu tháng, marker đã xóa khiến duplicate có thể được xử lý lại.

| Dữ liệu | Chính sách retention cần tính tới |
|---|---|
| Kafka topic | Retention time/size, compacted topic semantics |
| RabbitMQ DLQ | TTL/queue policy và manual requeue |
| Outbox | Relay retry window, audit, archival |
| Inbox | Thời gian tối đa có thể nhận lại event ID |
| Business uniqueness row | Vòng đời order/payment/reservation |
| External provider idempotency | Provider-supported key retention |
| Archived replay | Backfill hoặc manual reprocessing nhiều tháng/năm |

**Không có một TTL chung an toàn cho mọi hệ thống.** Nếu lưu ledger hữu hạn, phải duy trì invariant nghiệp vụ bền hơn (unique order/payment ID) hoặc thiết kế replay-safe procedure. Trước khi xóa inbox cũ, đánh giá retention, legal/audit needs, số lượng row và index/storage cost.

### 17.1. Inbox cleanup không phải “xóa hết để test sạch”

Trong test riêng biệt, hủy PostgreSQL container sau scenario hoặc xóa row theo owned event IDs là hợp lý. Trên môi trường thật, cleanup ledger có thể ảnh hưởng khả năng chống duplicate của các events cũ. Không dùng `TRUNCATE processed_messages` trên DB shared để reset test nếu có worker khác hoặc dữ liệu cần bảo vệ.

## 18. Kiểm thử theo tầng: không biến mọi ca thành end-to-end test

Không phải mọi kiểm thử idempotency đều cần Kafka, PostgreSQL và payment sandbox cùng lúc. Chọn tầng dựa trên ranh giới rủi ro.

| Tầng | Test harness | Bằng chứng có được | Giới hạn |
|---|---|---|---|
| Unit domain handler | JUnit + fake repository | Business state transitions và duplicate policy | Không kiểm DB unique/transaction |
| Repository integration | PostgreSQL Testcontainers + JdbcTemplate/JPA | Unique constraint, rollback, concurrency | Không kiểm broker redelivery |
| Listener contract | Kafka/Rabbit broker test + fake handler | Serialization, topic/queue, ack/retry wiring | Không kiểm DB commit |
| Consumer integration | Broker + PostgreSQL Testcontainers | Event → listener → DB/inbox/outbox | Không chứng minh external payment |
| Outbox integration | PostgreSQL + broker | Relay retry và stable event ID | Chưa chứng minh downstream consumer |
| Provider side-effect contract | HTTP stub + operation ledger | Stable idempotency key, unknown outcomes | Không thay thế payment production |
| Deployment smoke | Real broker/schema/config trong môi trường được cấp | ACL, TLS, endpoints, network, topic topology | Không cần mọi edge case |

**Một test có thể chỉ kiểm behavior ở hai tầng và vẫn rất giá trị.** Điều quan trọng là test name và báo cáo không đánh đồng “đã gọi handler hai lần” với “đã kiểm Kafka redelivery sau crash”.

### 18.1. Bộ case ưu tiên

1. Cùng eventId được xử lý hai lần → chỉ một reservation, một outbox effect.
2. EventId mới nhưng orderId cũ, payload giống → không trừ stock lại.
3. EventId mới nhưng business key cũ, payload khác → conflict được phát hiện.
4. DB rollback trong khi tạo reservation → inbox marker cũng rollback.
5. Commit DB rồi listener throw trước ack → event được retry nhưng side effect vẫn một.
6. Hai threads/processes đồng thời xử lý cùng event → unique constraint ngăn double apply.
7. Malformed payload → phân loại permanent và đi đúng DLT/DLQ.
8. Re-drive từ DLT → cùng event ID và không làm lại side effect đã commit.
9. Outbox relay phát cùng event hai lần → consumer vẫn đúng.
10. Event đến sai aggregate version → không làm state quay ngược.

## 19. Chuẩn bị dự án Spring Kafka, JUnit và PostgreSQL Testcontainers

Ví dụ Gradle Kotlin DSL, tương ứng một tổ hợp Spring Boot/Spring Kafka/Testcontainers Java tương thích:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-jdbc")
    implementation("org.springframework.kafka:spring-kafka")
    runtimeOnly("org.postgresql:postgresql")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.kafka:spring-kafka-test")

    // Ví dụ tọa độ theo Testcontainers Java 1.x.
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:postgresql")
    testImplementation("org.testcontainers:kafka")

    testImplementation("org.awaitility:awaitility")
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
```

Các tọa độ Testcontainers Kafka, class `KafkaContainer`, Docker image và Spring Kafka API có thể thay đổi giữa major versions. Ví dụ bên dưới sử dụng convention phổ biến của **Testcontainers Java 1.x**; không trộn ngẫu nhiên với Testcontainers 2.x mà không kiểm dependency BOM/class package. Với RabbitMQ, dùng Testcontainers RabbitMQ module và Spring AMQP tương ứng, không dùng `KafkaContainer` để giả lập ack của RabbitMQ.

### 19.1. Cấu hình listener, không dựa vào auto-commit mơ hồ

Một cấu hình test tương ứng listener synchronous thành công mới ghi nhận record:

```yaml
spring:
  kafka:
    consumer:
      enable-auto-commit: false
      auto-offset-reset: earliest
      group-id: inventory-reservation-v1
      key-deserializer: org.apache.kafka.common.serialization.StringDeserializer
      value-deserializer: org.apache.kafka.common.serialization.StringDeserializer
    producer:
      key-serializer: org.apache.kafka.common.serialization.StringSerializer
      value-serializer: org.apache.kafka.common.serialization.StringSerializer
    listener:
      ack-mode: record
```

Ví dụ này dùng string JSON payload; dự án có thể dùng Avro/Protobuf/JSON deserializers khác và một error-handling deserializer. `auto-offset-reset=earliest` **chỉ có tác dụng khi group chưa có offset hợp lệ**; nó không tự đảm bảo mỗi test đọc lại record cũ. Trên broker shared, dùng group/topic ownership phù hợp; trên container disposable riêng, fixed group có thể chấp nhận cho **một integration suite độc lập**.

### 19.2. Topic và consumer group thuộc ai?

Đối với một Kafka container dùng riêng cho một test class, có thể tạo topic:

```java
@TestConfiguration(proxyBeanMethods = false)
class KafkaItTopics {
    @Bean
    NewTopic orderPlacedTopic() {
        return TopicBuilder
            .name("orders.placed.v1")
            .partitions(1)
            .replicas(1)
            .build();
    }
}
```

Cấu hình này cần Spring Kafka admin/producer/consumer beans đúng phiên bản. Một topic partition đủ cho nhiều duplicate cases nhưng không phù hợp để kiểm phân phối nhiều partitions/concurrency scaling. Khi dùng shared Kafka, không dùng tên topic/group cố định như trên giữa nhiều workers trừ khi **muốn** chúng chia sẻ.

## 20. Testcontainers: dùng broker và DB thật

Khung JUnit/Spring integration test:

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import java.time.Duration;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.KafkaContainer;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
@SpringBootTest(classes = CheckoutApplication.class)
class KafkaDuplicatePostgresIT {

    @Container
    static final PostgreSQLContainer<?> db =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("inventory_it");

    @Container
    static final KafkaContainer kafka =
        new KafkaContainer(
            DockerImageName.parse(
                "confluentinc/cp-kafka:7.6.1"
            )
        );

    @DynamicPropertySource
    static void connections(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", db::getJdbcUrl);
        registry.add("spring.datasource.username", db::getUsername);
        registry.add("spring.datasource.password", db::getPassword);
        registry.add(
            "spring.kafka.bootstrap-servers",
            kafka::getBootstrapServers
        );
    }

    @Autowired
    KafkaTemplate<String, String> publisher;

    @Autowired
    JdbcTemplate jdbc;

    @Autowired
    ObjectMapper json;

    @Autowired
    ListenerAttemptProbe probe;

    // Bài test cụ thể ở phần tiếp theo.
}
```

**Giả định bắt buộc:** `CheckoutApplication` có listener, handler, migrations, KafkaAdmin/topic và beans cần thiết; `ListenerAttemptProbe` là test-only diagnostic hook sẽ được thiết kế ở mục sau. Không copy code như một file độc lập rồi cho rằng những domain classes/fixtures tự tồn tại.

Nếu Kafka/Testcontainers image không sẵn hoặc CI không có container runtime, test phải báo infrastructure problem rõ ràng; không thay `KafkaContainer` bằng mock rồi vẫn gọi kết quả là broker integration.

### 20.1. Readiness là điều kiện, không phải sleep

Broker container “đang chạy” không đồng nghĩa consumer đã được assigned partition. Một test phát record trước khi consumer sẵn sàng vẫn có thể hoạt động với `earliest`, nhưng timing và group state có thể khiến test khó chẩn đoán. Khi cần điều phối chính xác, đợi consumer assignment/actuator/test listener hook hoặc dùng Spring Kafka test utilities tương ứng, có deadline hữu hạn.

Không dùng `Thread.sleep(1000)` rồi hy vọng consumer join group. Test cần phân biệt “chưa nhận event” và “đã nhận, xử lý lỗi”.

### 20.2. Spring TestContext cache và container lifecycle

JUnit `@Container static` thường sống trong phạm vi test class; Spring có thể cache `ApplicationContext` qua các classes. Một cached `DataSource` hoặc Kafka client vẫn trỏ mapped ports của container đã stop sẽ gây lỗi khi chạy toàn suite.

Chọn một trong các phương án có chủ đích:

- Container sống đủ dài cho mọi contexts dùng nó.
- Context được đóng/không reuse sau khi container dừng.
- Các classes có dynamic connection khác dùng context riêng.
- Những test destructive/fault injection dùng test-owned container thay vì reset broker chung.

`@DirtiesContext` chỉ ảnh hưởng context lifecycle, không xóa các messages đã được publish lên broker shared hoặc những rows đã commit vào PostgreSQL.

## 21. Integration test duplicate publish: chờ cả hai lần xử lý

Một bài test dễ xanh giả:

```java
publisher.send(topic, key, eventJson);
publisher.send(topic, key, eventJson);

await().untilAsserted(() ->
    assertThat(reservationCount(orderId)).isEqualTo(1L)
);
```

Nếu consumer mới xử lý record đầu tiên lúc assertion chạy, count = 1 nhưng record thứ hai chưa được đọc. Test sẽ pass mà không kiểm duplicate.

Cần một **observable completion marker** cho cả hai deliveries, rồi mới assert business state.

### 21.1. Test-only probe trong listener

Một helper minh họa:

```java
final class ListenerAttemptProbe {

    private final ConcurrentMap<UUID, AtomicInteger> completed =
        new ConcurrentHashMap<>();

    void afterSuccessfulHandle(UUID eventId) {
        completed.computeIfAbsent(
            eventId, id -> new AtomicInteger()
        ).incrementAndGet();
    }

    int completedCount(UUID eventId) {
        AtomicInteger count = completed.get(eventId);
        return count == null ? 0 : count.get();
    }

    void clear(UUID eventId) {
        completed.remove(eventId);
    }
}
```

Cần imports `UUID`, `ConcurrentHashMap`, `ConcurrentMap`, `AtomicInteger`. Trong application test configuration, cung cấp probe cho **chính listener đang được kiểm**, ví dụ qua interface `ListenerProgressHook` có implementation no-op ở production. Không tạo một `@KafkaListener` thứ hai cùng group chỉ để đếm messages: listener phụ có thể **nhận thay records** của listener chính và thay đổi hành vi test.

Listener gọi `probe.afterSuccessfulHandle(event.eventId())` **sau khi** `handler.handle(event)` trả về và transaction handler đã commit; bảo đảm probe chỉ là diagnostic nhẹ, không tự gây lỗi. Probe đếm **deliveries đã hoàn tất handler**, không khẳng định Kafka consumer offset đã được broker commit.

### 21.2. Gửi cùng event hai lần và assert side effects

Ví dụ đặt trong class ở mục 20:

```java
@Test
void duplicateEventOnlyReservesStockOnce()
        throws Exception {

    UUID eventId = UUID.randomUUID();
    UUID orderId = UUID.randomUUID();
    UUID tenantId = UUID.randomUUID();
    String sku = "it-" + UUID.randomUUID();

    jdbc.update(
        "INSERT INTO inventory_stock(sku, available) "
            + "VALUES (?, ?)",
        sku, 10L
    );

    OrderPlaced event = new OrderPlaced(
        eventId, orderId, tenantId, sku, 2L
    );

    String payload = json.writeValueAsString(event);

    // Cả hai broker records đều có cùng logical eventId.
    publisher.send(
        "orders.placed.v1",
        orderId.toString(),
        payload
    ).get(10, TimeUnit.SECONDS);

    publisher.send(
        "orders.placed.v1",
        orderId.toString(),
        payload
    ).get(10, TimeUnit.SECONDS);

    await().atMost(Duration.ofSeconds(20))
        .untilAsserted(() ->
            assertThat(probe.completedCount(eventId))
                .isGreaterThanOrEqualTo(2)
        );

    Long stock = jdbc.queryForObject(
        "SELECT available FROM inventory_stock "
            + "WHERE sku = ?",
        Long.class,
        sku
    );

    Long reservations = jdbc.queryForObject(
        "SELECT COUNT(*) FROM inventory_reservations "
            + "WHERE order_id = ?",
        Long.class,
        orderId
    );

    Long processed = jdbc.queryForObject(
        "SELECT COUNT(*) FROM processed_messages "
            + "WHERE consumer_name = ? AND event_id = ?",
        Long.class,
        "inventory-reservation-v1",
        eventId
    );

    assertThat(stock).isEqualTo(8L);
    assertThat(reservations).isEqualTo(1L);
    assertThat(processed).isEqualTo(1L);
}
```

Đây là một **skeleton cần fixture/beans thực**. `OrderPlaced` phải khớp Java record/class và JSON deserializer của listener; topic phải được tạo trước publish; `ListenerAttemptProbe` phải được inject vào listener và test theo lifecycle. Với code `ReserveInventoryHandler` ở mục 9, một sự kiện thành công tạo reservation và giảm stock, còn lần thứ hai trả về ngay do inbox conflict.

**Bài test này kiểm hai lần publish cùng eventId** và listener xử lý cả hai; nó **chưa tái hiện đầy đủ** broker redelivery của *cùng một Kafka record do offset chưa commit*. Cần bài fault-injection riêng cho ranh giới đó.

### 21.3. Cleanup sau test không phá worker khác

Nếu dùng Kafka/PostgreSQL containers **riêng cho class**, có thể hủy container sau class. Nếu dùng database chung, cleanup chỉ xóa rows theo `orderId`, `eventId`, `sku` và tenant IDs do test sở hữu, theo thứ tự FK phù hợp. Không `TRUNCATE inventory_stock`, `DELETE FROM processed_messages` toàn bảng hoặc thay consumer group offsets dùng chung.

## 22. Fault injection: commit xong nhưng listener thất bại trước ack

Để kiểm chính failure window gây redelivery, cài một **test-only hook** trong listener ngay sau khi business transaction hoàn tất, nhưng trước khi listener trả về bình thường.

```java
@KafkaListener(
    topics = "orders.placed.v1",
    groupId = "inventory-reservation-v1"
)
public void onOrderPlaced(String json) throws Exception {
    OrderPlaced event =
        mapper.readValue(json, OrderPlaced.class);

    handler.handle(event); // DB transaction đã hoàn tất.

    faultHook.maybeFailOnceAfterCommit(event.eventId());

    probe.afterSuccessfulHandle(event.eventId());
}
```

Trong production, `faultHook` không gây lỗi; trong test, nó ném một exception **chỉ một lần cho một eventId mục tiêu**. Spring Kafka listener error handler được cấu hình có retry/seek phù hợp, nhận lại record và chạy `handler.handle`. Lần hai, inbox marker chặn thay đổi DB lặp; listener hoàn tất và offset có thể được ghi nhận.

### 22.1. Kịch bản deterministic

1. Đặt fixture stock 10, event E quantity 2.
2. Configure fault hook cho event E: fail một lần **sau handler commit**.
3. Publish E một lần lên Kafka.
4. Đợi hook ghi nhận 2 listener attempts và ít nhất 1 final success với timeout.
5. Assert stock còn 8, reservation count = 1, inbox count = 1.
6. Assert outbox InventoryReserved count = 1 nếu handler sinh event.
7. Kiểm listener không bị stuck/retry vô hạn và Kafka offset đã tiến theo policy.
8. Cleanup test hook/counters theo eventId, không để ảnh hưởng test khác.

**Đừng thực hiện fault injection bằng cách shutdown Kafka/DB chung của toàn CI.** Khi cần test process crash/rebalance thật, dùng test-owned container/process và kiểm trạng thái sau restart. Hook này kiểm listener retry path sát boundary, còn crash process cần hạ tầng mạnh hơn.

### 22.2. Kiểm chính error handler

Ở Spring Kafka, một `DefaultErrorHandler` có thể được cấu hình với backoff và dead-letter recoverer, nhưng API và semantics thay đổi theo phiên bản. Cần test riêng:

- Bao nhiêu attempts trước khi recoverer/DLT xử lý.
- Recoverer publish thất bại thì offset/record được xử lý thế nào.
- Transient exceptions có được retry không.
- Permanent/deserialization failures có đi đúng DLT không.
- Những exceptions không nên retry đã được khai báo đúng.
- Listener thread có bị block quá lâu hoặc ngăn records khác tiến độ không.

Không chỉ quan sát “test hết lỗi” rồi suy rằng DLT policy đúng; hãy đọc DLT bằng consumer độc lập hoặc diagnostic hook của error handler, kiểm original eventId/error headers và số lần thử.

## 23. Concurrency test: hai handlers chạy cùng một event

Broker group thường chỉ gán một Kafka partition cho một consumer cùng nhóm tại một thời điểm, nhưng crash/rebalance/retry và các delivery paths khác nhau vẫn khiến concurrent processing cần được cân nhắc. Test trực tiếp **application service + PostgreSQL** để kiểm unique constraint trong hai transactions.

Khung thử:

```java
@Test
void concurrentInvocationsHaveOneDatabaseEffect()
        throws Exception {

    UUID eventId = UUID.randomUUID();
    UUID orderId = UUID.randomUUID();
    String sku = "it-" + UUID.randomUUID();

    seedCommittedStock(sku, 10L);

    OrderPlaced event = new OrderPlaced(
        eventId,
        orderId,
        UUID.randomUUID(),
        sku,
        2L
    );

    ExecutorService executor =
        Executors.newFixedThreadPool(2);

    CountDownLatch start = new CountDownLatch(1);

    try {
        Future<?> first = executor.submit(() -> {
            start.await();
            handler.handle(event);
            return null;
        });

        Future<?> second = executor.submit(() -> {
            start.await();
            handler.handle(event);
            return null;
        });

        start.countDown();

        first.get(10, TimeUnit.SECONDS);
        second.get(10, TimeUnit.SECONDS);

        assertCommittedStock(sku, 8L);
        assertReservationCount(orderId, 1L);
        assertInboxCount(eventId, 1L);
    } finally {
        executor.shutdownNow();
    }
}
```

Giả định helpers seed/assert và `handler` là **Spring-managed bean được proxy `@Transactional`**; test method không bọc một transaction không commit. Mỗi thread lấy transaction/connection riêng từ pool, database có đủ connections, và `start.await()` trong `Callable` cho phép propagate checked exception. Không tạo handler bằng `new ReserveInventoryHandler(...)` rồi cho rằng annotation transaction vẫn hoạt động.

Điểm cốt lõi: PostgreSQL unique constraint chặn hai inserts cùng inbox key và business effect trong cùng transaction. Nếu một invocation đợi lock quá timeout, test cần báo lỗi và phân tích policy retry, không sửa bằng sleep tùy ý.

### 23.1. Thử hai event IDs khác nhau nhưng cùng business intent

Tạo E1 và E2 với cùng `orderId`, cùng `sku`/`quantity` nhưng khác `eventId`. Kỳ vọng nghiệp vụ có thể là một reservation, stock giảm một lần, cả hai events được ghi nhận theo policy.

**Với handler tối giản ở mục 9, test này có thể phát hiện bug**: event thứ hai qua inbox claim và cố insert reservation trùng unique key sau khi update stock, làm transaction rollback và có thể bị retry không cần thiết. Phải cải tiến handler theo business key chứ không chỉ nới retry.

Một cách thiết kế:

```sql
INSERT INTO inventory_reservations
    (reservation_id, order_id, sku, quantity)
VALUES
    (:reservation_id, :order_id, :sku, :quantity)
ON CONFLICT (order_id) DO NOTHING;
```

Trong cùng transaction, nếu rows affected = 1, mới trừ stock có điều kiện và ghi outbox; nếu rows affected = 0, đọc reservation hiện tại và **so sánh payload**. Payload khớp → no-op, inbox marker commit; payload mâu thuẫn → ghi integrity incident/route DLT theo policy, không âm thầm coi là success. Nếu stock update fail sau insert, rollback cả reservation mới và inbox. Thiết kế chi tiết còn tùy tenant-scope, line items và data model; domain state machine là nguồn xác định đúng.

### 23.2. Không dùng time-based assertions để mô phỏng race

Hai calls có thể nối đuôi mà vẫn test được sequential duplicate; muốn ép tranh chấp tại một điểm chính xác, dùng barrier/test hook trước insert hoặc DB advisory lock/test synchronization **trong database container riêng**, và đặt timeout hữu hạn. Đừng cố tái tạo race bằng `Thread.sleep(20)` rồi coi kết quả xanh là bảo đảm concurrency.

## 24. Một ma trận lỗi đầy đủ cho consumer

Khi chỉ test duplicate bằng cách gọi handler hai lần, ta có thể bỏ sót đường retry thực. Nên mô hình hóa ít nhất các failure points sau:

| Điểm lỗi | Database state có thể có | Broker progress | Kiểm chứng quan trọng |
|---|---|---|---|
| Trước parse/deserialization | Chưa thay đổi | Record có thể retry/DLT | Permanent parse error theo policy |
| Sau parse, trước inbox insert | Chưa thay đổi | Chưa ack | Retry xử lý lần đầu |
| Sau inbox insert, trước business update | Chưa commit | Chưa ack | Inbox rollback nếu handler lỗi |
| Sau stock update, trước reservation insert | Chưa commit nếu cùng TX | Chưa ack | Stock rollback với transaction |
| Sau reservation insert, trước outbox insert | Chưa commit | Chưa ack | Reservation rollback |
| Sau DB commit, trước listener return | Đã commit cả inbox/effect | Chưa ack | Redelivery no-op |
| Sau listener return, trước offset durable | Đã commit | Chưa rõ durable progress | Redelivery vẫn an toàn |
| Producer publish rồi mất ack | Broker có thể đã lưu | Publisher retry | Stable eventId + consumer dedup |
| Outbox relay publish rồi crash | Event đã có trên broker | Outbox chưa marked published | Relay resend cùng eventId |
| Replay sau nhiều ngày | Inbox có thể hết retention | Record mới/old offset | Business uniqueness/retention policy |
| External provider timeout | Side effect có thể đã xảy ra | Listener có thể retry | Provider idempotency + reconcile |
| DLQ publish thất bại | Main message chưa được recover an toàn | Phụ thuộc handler | Không commit/ack trước khi terminal state bền vững |

### 24.1. Test rollback marker một cách có chủ đích

Tạo `OrderPlaced` với `quantity` vượt tồn kho và khiến `handler.handle` throw trong transaction:

1. Seed stock 1, event quantity 2.
2. Gọi handler/service qua Spring proxy.
3. Assert exception domain đúng.
4. Query `processed_messages` sau rollback: **0 rows** cho event đó.
5. Query stock: vẫn 1.
6. Query reservations/outbox: không có effect trái contract.
7. Nếu business rule là “hết kho” mang tính permanent, kiểm listener route rejection/DLT/result theo policy; đừng đợi retry vô hạn.

Bài này kiểm DB atomicity; nó không cần Kafka nếu chưa kiểm broker error handling.

### 24.2. Test malformed message tại đúng tầng

Nếu Kafka `value-deserializer` throw trước khi listener method được gọi, một `try/catch` trong `@KafkaListener` không thể bắt lỗi đó. Cần cấu hình error-handling deserializer, recoverer hoặc producer/DLT policy phù hợp với Spring Kafka version.

Khi cố ý gửi bytes sai schema:

- Assert listener business method **không** ghi reservation.
- Assert broker retry/DLT behavior theo cấu hình.
- Assert original record/correlation context được giữ khi chuyển DLT.
- Đảm bảo record poison không chặn toàn partition vô hạn.
- Không coi một exception ở consumer startup là lỗi message mà không có bằng chứng.

### 24.3. Out-of-order tests

Tạo `OrderPaid(v3)`, `OrderPlaced(v1)` hoặc replay `OrderCancelled(v4)` theo sequence riêng. Assert projection không lùi version, gap detection/retry policy rõ. Khi test mong order-specific ordering của Kafka, cần gửi records cùng partition key và dùng topic có đủ partitions phù hợp; không suy thứ tự cross-partition.

## 25. Quan sát idempotency thay vì chỉ đếm exceptions

Một consumer có thể ghi nhận duplicate là **đường vận hành bình thường** ở at-least-once delivery, không phải error nghiêm trọng mỗi lần. Nhưng tỷ lệ duplicate tăng đột ngột có thể báo publisher crash/retry storm hoặc offset commit lỗi.

### 25.1. Metrics hữu ích

| Metric | Ý nghĩa | Gợi ý phân loại |
|---|---|---|
| `messages_received_total` | Records/deliveries đi vào consumer | Theo topic/consumer group |
| `messages_processed_total` | Business effects được commit mới | Theo event type/outcome |
| `messages_duplicate_total` | Inbox conflict + payload khớp | Theo consumer, event type |
| `messages_conflict_total` | Cùng ID/key nhưng payload mâu thuẫn | Alert data integrity |
| `handler_retries_total` | Retry attempts | Theo exception category |
| `messages_dead_lettered_total` | Records vào DLT/DLQ | Theo reason |
| `consumer_lag` | Records chờ xử lý | Theo group/partition |
| `outbox_oldest_pending_age` | Event chưa được publish | Theo publisher |
| `inbox_marker_insert_latency` | Latency ghi dedupe | Theo database |
| `process_to_ack_latency` | Cửa sổ từ commit tới ack/progress | Theo listener/broker |
| `reconciliation_pending_total` | External unknown outcome | Theo provider/operation |

Đừng gắn raw `eventId`, `orderId` hoặc user ID vào **metric labels** vì cardinality vô hạn; dùng correlation ID trong structured logs/traces có retention và redaction phù hợp.

### 25.2. Log ở một lần xử lý

Một log line nên có `eventId`/hash, `consumerName`, event type/schemaVersion, correlation ID, processing outcome (`NEW`, `DUPLICATE`, `CONFLICT`, `RETRY`, `DLT`), attempt number, transaction outcome và error category. Không dump raw access token, payment credentials hoặc toàn payload chứa PII vào log.

Trong môi trường CI, có thể ghi topic/partition/offset và consumer group để điều tra redelivery. Nhưng offset **không phải** identity toàn cục của event; không dùng nó để loại duplicates từ outbox republish.

## 26. Fixture và cô lập dữ liệu cho CI song song

Integration test broker + DB chạm nhiều state lâu sống hơn một method:

- Kafka topic, group offsets, retained records.
- PostgreSQL stock, reservation, inbox và outbox rows.
- Background listeners/publishers/retry tasks.
- Test probe counters và fault-injection flags.
- External HTTP stub/email/payment requests.
- Spring context cache và container connection endpoints.

Một phương án có độ cô lập mạnh là **mỗi test class/suite có PostgreSQL/Kafka containers riêng**, với `eventId`, `orderId`, `tenantId`, `sku` riêng cho mỗi test invocation. Khi nhiều tests share container có chủ đích, cần topic/group hoặc correlation filtering để không nhận messages của scenario khác.

### 26.1. Phân biệt topic/group và business fixture

| Resource | Ownership cần định nghĩa | Cleanup |
|---|---|---|
| Event ID | Mỗi logical event; giữ nguyên khi retry | Ledger/outbox theo event ID |
| Business order ID | Mỗi test scenario; giữ nguyên trong duplicate attempts | Reservation/order rows |
| SKU fixture | Cấp riêng nếu test sửa tồn kho | Stock row + reservations |
| Kafka topic | Theo test class/run khi broker shared | Delete topic có điều kiện hoặc container teardown |
| Kafka consumer group | Theo service/test scope, không tự thay giữa retries | Group offsets theo topology |
| PostgreSQL database | Test class/run/container | Hủy DB/container, hoặc delete rows owned |
| Fault hook/probe | Theo event ID/test invocation | Reset marker sau terminal outcome |
| DLT events | Theo correlation/event ID | DLT retention/cleanup có ownership |
| Outbox relay | Test-owned process/consumer | Stop trước teardown |
| Spring context | Gắn tới container connection còn sống | Close đúng lifecycle |

### 26.2. Không dùng tên Kafka topic cố định trên broker chung

Nếu bốn CI workers dùng chung một Kafka broker và topic `orders.placed.v1`/group `inventory-reservation-v1`, chúng có thể chia partition và xử lý record của worker khác. Không thể khẳng định mỗi test sẽ tự nhận record nó vừa publish. Cần chọn:

- Test-owned broker/container riêng.
- Test-owned topic và group; ứng dụng wiring phải dùng đúng các properties ấy.
- Hoặc một suite mô phỏng **chính việc nhiều consumers cùng group chia partition** với fixture ownership/rebalance rõ.

Chỉ prefix event IDs mà không thay shared consumer group/topic có thể giúp database filtering, nhưng listener vẫn có thể đọc event ngoài scenario và tạo side effects không thuộc test; cần chính sách routing/filter an toàn, không coi UUID là giải pháp duy nhất.

### 26.3. Cleanup phải diễn ra sau khi listeners/relays dừng

Một test có thể `DELETE FROM inventory_reservations` trước khi Kafka listener xử lý xong; vài milliseconds sau, listener ghi lại row. Thứ tự:

1. Đợi trạng thái terminal/offset hoặc test hook mà contract yêu cầu.
2. Stop/disable test-owned listeners, relay và background jobs.
3. Dọn PostgreSQL rows theo owned IDs, tôn trọng FK/transaction.
4. Dọn topic/group hoặc hủy test-owned broker/container.
5. Reset metrics/probes/fault flags theo invocation.
6. Kiểm không xóa dữ liệu worker khác.

`@Transactional` trên JUnit test method không tự rollback transaction độc lập do listener chạy ở thread khác; `@DirtiesContext` không xóa Kafka records hay committed PostgreSQL data.

### 26.4. Không phụ thuộc thứ tự test

Một bài test không được yêu cầu “test tạo topic” phải chạy trước “test xử lý event”, trừ khi cố ý xây một suite stateful được quản lý như một scenario. Thay vì dựa vào `@TestMethodOrder` để che dependency, hãy dùng setup deterministic, test-owned resources và sẵn sàng cleanup khi assertion fail.

## 27. Những anti-pattern làm test xanh giả hoặc gây lỗi production

| Anti-pattern | Rủi ro | Thay bằng |
|---|---|---|
| Gửi message một lần rồi assert count=1 | Không kiểm duplicate | Gửi/nhận hai lần, xác minh completion |
| Assert DB count=1 ngay sau publish lần hai | Record thứ hai có thể chưa xử lý | Probe/terminal progress + bounded wait |
| Dedupe bằng offset/deliveryTag | Chỉ có nghĩa ở transport/channel/group | Stable event ID + consumer scope |
| Dedupe bằng correlation ID | Một trace có nhiều events | Event ID cho inbox; business key riêng |
| Sinh eventId mới trên outbox retry | Consumer không nhận ra duplicate | Giữ ID từ outbox row |
| SELECT exists rồi INSERT | Race giữa hai consumers | DB unique constraint + atomic write |
| Đánh dấu inbox commit trước business update | Lỗi business làm mất message | Inbox + effect cùng transaction |
| Ack trước DB commit | Process crash có thể mất effect | DB commit trước ack |
| Lưu inbox marker xong gọi payment và tin đã atomic | External call không thuộc DB TX | Provider idempotency/reconcile |
| Chỉ bảo vệ eventId | Hai event IDs cùng logical order vẫn trừ kho | Unique business key + state machine |
| Bỏ qua duplicate có payload khác | Che data corruption | Hash/semantic comparison, conflict alert |
| Coi Kafka EOS bao phủ PostgreSQL | Không có DB+Kafka transaction mặc định | Inbox/outbox/DB constraints |
| Retry mọi exception vô hạn | Poison loop, lag | Error classification, budgets, DLT |
| Nuốt exception và return success | Broker đánh dấu xử lý dù DB fail | Throw/recover an toàn |
| DLT publish fail nhưng vẫn commit offset | Có thể mất record | Test durable handoff/recoverer failure |
| Replay event với ID mới tùy ý | Tạo side effect mới | Giữ identity hoặc versioned correction event |
| Inbox TTL ngắn hơn replay window | Event cũ trở thành “mới” | Retention/business uniqueness plan |
| Dùng `Thread.sleep` chờ consumer | Flaky theo scheduling | Awaitility/assignment/probe có timeout |
| Shared topic/group không có ownership | CI workers tranh partition/record | Test-owned broker/topic/group |
| `TRUNCATE` mọi fixture tables | Xóa data worker khác | Cleanup theo test-owned IDs |
| Dùng mock Kafka để tuyên bố broker ack đúng | Không có offset/rebalance/transport | Kafka Testcontainers |
| Dùng H2 để kiểm PostgreSQL unique/locking | Semantics khác engine | PostgreSQL Testcontainers |
| Chỉ assert listener return không throw | Chưa chứng minh committed effect | Query DB/inbox/outbox độc lập |
| Gửi event khác ID trong test “same-event redelivery” | Kiểm một case khác | Phân biệt same ID vs same business intent |
| Không kiểm event out-of-order | Projection có thể bị lùi trạng thái | Aggregate version/state checks |
| Không shutdown consumer/relay trước cleanup | Writer tạo dữ liệu sau cleanup | Lifecycle coordination |

## 28. Bài thực hành: Checkout phát `OrderPlaced` hai lần

**Bối cảnh:** Order API ghi `purchase_orders` và `outbox_events` trong PostgreSQL. Outbox relay gửi `OrderPlaced` sang Kafka. Inventory consumer trừ `inventory_stock.available` và tạo `inventory_reservations`, đồng thời ghi `InventoryReserved` vào outbox mới. CI chạy hai Kafka/PostgreSQL test groups song song.

### 28.1. Mục tiêu dữ liệu

```text
Given:
  Order O, tenant T, SKU S được tạo riêng cho test.
  Inventory stock(S) = 10.
  Event E = OrderPlaced(eventId=E, orderId=O, sku=S, qty=2).
  Inbox chưa có entry (inventory-reservation-v1,E).

When:
  Publish E hai lần qua Kafka hoặc tạo redelivery
  sau DB commit trước offset progress.

Then:
  stock(S) = 8 (không phải 6).
  Chỉ một inventory_reservation thuộc O.
  Chỉ một inbox marker cho (consumer,E).
  Chỉ một downstream business outbox event tương ứng.
  Listener hoàn thành cả duplicate path và broker tiến độ an toàn.
  Không có state thuộc scenario khác bị thay đổi.
```

### 28.2. Bài tập tăng độ khó

**Bài 1 — EventId duplicate:** gửi E cùng ID/payload hai lần, kiểm probe hai lần và committed side effects một lần.

**Bài 2 — Logical duplicate:** tạo E2 với eventId mới nhưng cùng orderId/sku/quantity; triển khai business-level duplicate no-op và kiểm stock không giảm thêm.

**Bài 3 — Conflicting duplicate:** tạo E3 với cùng orderId nhưng quantity khác; đảm bảo không ghi đè reservation, không trừ kho và có conflict diagnostic/DLT theo policy.

**Bài 4 — DB rollback:** chặn stock update bằng insufficient stock hoặc lỗi constraint; kiểm inbox marker, reservation và outbox rollback.

**Bài 5 — Crash window:** chèn test hook ném một lần sau handler DB commit; cấu hình listener retry; kiểm cuối cùng vẫn chỉ một effect.

**Bài 6 — Race:** dùng hai independent transactions/threads gọi handler với cùng E, đồng bộ điểm bắt đầu, kiểm unique constraint xử lý đúng.

**Bài 7 — Outbox relay:** mô phỏng relay publish E rồi lỗi trước mark sent; publish lại E, kiểm consumer idempotent.

**Bài 8 — Poison event:** gửi JSON sai schema/quantity âm, kiểm retry budget, DLT headers và không có reservation.

**Bài 9 — Replay cũ:** tái gửi E sau khi tăng retention window giả định; phân tích nếu inbox cleanup đã xóa marker, business uniqueness còn bảo vệ không.

**Bài 10 — Event order:** gửi order events v1, v3 rồi v2; kiểm projection không áp dụng v2 sau v3 nếu policy không cho.

### 28.3. Acceptance matrix

| ID | Input | Expected DB effect | Expected listener/broker behavior |
|---|---|---|---|
| M01 | E một lần | Một reservation | Success/ack |
| M02 | E cùng ID hai lần | Một reservation | Hai deliveries an toàn |
| M03 | E cùng ID khác payload | Không chấp nhận mutation trái contract | Conflict/DLT/alert |
| M04 | E2 khác ID, cùng business key | Không trừ kho lần hai | No-op hoặc business conflict theo policy |
| M05 | SQL failure trước commit | Không có marker/effect | Retry hoặc permanent handling |
| M06 | Fail sau DB commit, trước ack | Một marker/effect | Redelivery no-op |
| M07 | Hai consumers xử lý E concurrent | Một marker/effect | Một winner, một no-op |
| M08 | Outbox publish duplicate | Một downstream effect | Stable eventId |
| M09 | Malformed JSON | Không có reservation | DLT phù hợp |
| M10 | DLT publish failure | Không mất record lặng lẽ | Recoverer/offset policy đúng |
| M11 | Redis/payment external call uncertain | Không double-charge | Reconciliation/provider key |
| M12 | Out-of-order aggregate events | Không sai state/version | Gap/stale policy |
| M13 | CI groups song song | Mỗi scenario chỉ tác động data của mình | Không cross-worker collisions |

## 29. Câu hỏi tự đánh giá

1. Vì sao DB commit thành công nhưng Kafka offset chưa commit có thể làm event được giao lại?
2. “At-least-once” có phải lỗi thiết kế broker không? Vì sao?
3. Kafka exactly-once semantics có tự bảo vệ side effect ở PostgreSQL không?
4. RabbitMQ delivery tag và Kafka offset có phù hợp làm business dedup key không?
5. Vì sao `correlationId` không thay thế `eventId`?
6. Hai events khác ID nhưng cùng `orderId` cần lớp bảo vệ gì ngoài inbox?
7. Vì sao marker xử lý phải nằm trong **cùng DB transaction** với business effect?
8. Trong PostgreSQL, `SELECT exists` rồi `INSERT` có chống được hai handlers concurrent không?
9. Khi `ON CONFLICT DO NOTHING` trả 0, đã chắc payload hợp lệ và giống bản trước chưa?
10. Vì sao không nên retry vô hạn khi `quantity <= 0`?
11. Nếu payment API timeout sau khi charge, điều gì cần kiểm trước retry?
12. Vì sao relay có thể gửi cùng outbox event hai lần dù đã chờ Kafka broker confirmation?
13. Kafka partition key ảnh hưởng ordering của events cùng order như thế nào?
14. Nếu `aggregateVersion=2` đến sau state version 3, handler nên làm gì?
15. Vì sao một test publish hai lần nhưng chỉ đợi row count = 1 có thể pass giả?
16. Listener fault hook sau DB commit giúp kiểm ranh giới nào?
17. Vì sao test-level `@Transactional` không dọn transaction của Kafka listener thread?
18. Khi nào nên dùng test-owned Kafka container thay vì shared topic/group?
19. Nếu inbox markers chỉ giữ 7 ngày nhưng manual replay có thể xảy ra sau 90 ngày, rủi ro gì?
20. Làm thế nào phân biệt duplicate event bình thường với duplicate có payload mâu thuẫn?
21. Tại sao DLT không đồng nghĩa nghiệp vụ đã hoàn tất?
22. Metric `duplicate_total` tăng đột ngột có thể báo lỗi vận hành nào?
23. Lỗi deserialization xảy ra trước listener cần test bằng cơ chế nào?
24. Một action email/payment ngoài PostgreSQL có thể được bảo vệ bằng inbox transaction đơn lẻ không?
25. Vì sao cleanup phải chờ consumer/relay dừng trước khi xóa fixture?

## 30. Checklist trước khi cho chạy ổn định trong CI

- [ ] Có định nghĩa `eventId` ổn định và producer giữ nguyên qua retry/outbox republish.
- [ ] Phân biệt message redelivery, producer duplicate và logical duplicate command.
- [ ] Consumer inbox key bao gồm namespace consumer phù hợp; không chặn consumer khác.
- [ ] Có business unique key/constraint khi nhiều event IDs có thể đại diện cùng operation.
- [ ] Cùng eventId nhưng payload khác được phát hiện, không âm thầm bỏ qua.
- [ ] Inbox claim và side effect trong **cùng database transaction** khi cùng DB.
- [ ] Transaction failure làm rollback cả marker và business change.
- [ ] ACK/consumer offset progression chỉ sau khi commit side effect theo policy.
- [ ] Spring listener transaction proxy, ack mode và error handler được cấu hình rõ.
- [ ] Kafka/RabbitMQ semantics không bị đánh đồng; không dùng offset/delivery tag làm event ID.
- [ ] Retry policies có phân loại transient/permanent, backoff/jitter/budget.
- [ ] Poison events và deserialization failures có đường DLT/DLQ/alert được test.
- [ ] DLT recoverer failure không làm mất record lặng lẽ.
- [ ] Replay/redrive giữ original event ID hoặc tạo correction event có audit rõ.
- [ ] Inbox retention tương thích broker/outbox/manual replay window.
- [ ] Kafka EOS không bị hiểu là atomic với PostgreSQL/external provider.
- [ ] Outbox relay giữ stable eventId và có cơ chế retry/publish confirmation.
- [ ] External payment/email/webhook có provider idempotency/reconciliation phù hợp.
- [ ] Event ordering/aggregate version được xác định khi projection phụ thuộc thứ tự.
- [ ] Test duplicate đợi **cả hai deliveries được xử lý** trước khi assert.
- [ ] Có failure injection sau DB commit nhưng trước broker progress, không chỉ gửi hai records.
- [ ] Có concurrency test dùng PostgreSQL unique constraints/transactions thật.
- [ ] Negative test kiểm DB committed state, inbox/outbox và stock không sai.
- [ ] Broker, DB, topics, groups, ids và fault hooks có lifecycle/ownership rõ.
- [ ] Không dùng shared test data hay `TRUNCATE` toàn bảng giữa nhiều workers.
- [ ] Không phụ thuộc `Thread.sleep`; mọi async await có timeout hữu hạn.
- [ ] Spring TestContext cache không trỏ tới container đã dừng.
- [ ] Metrics tách NEW/DUPLICATE/CONFLICT/RETRY/DLT và không chứa labels cardinality cao.
- [ ] Không ghi secrets/PII vào events logs/DLT không có retention policy.
- [ ] Suite chạy độc lập, toàn bộ, lặp lại và song song mà không phụ thuộc thứ tự.
- [ ] Báo cáo nêu đúng đã kiểm handler, DB, broker ack/offset, outbox hay external provider.

## Kết luận

**Message bị gửi lại là điều phải thiết kế để chịu được, không phải một ngoại lệ chỉ xảy ra khi broker hỏng.** Khi producer nhận timeout, outbox relay restart, Kafka consumer rebalance hoặc RabbitMQ message bị requeue, cùng logical event có thể đi qua handler nhiều lần. “Exactly once” ở một miền broker không mặc định bảo vệ được database, payment hoặc side effects bên ngoài.

Cốt lõi của consumer idempotent là **event identity ổn định + unique constraint + inbox marker cùng transaction với business effect + business key protection + ACK đúng ranh giới**. Cùng với transactional outbox, retry có giới hạn, DLT/reconciliation, aggregate ordering và quan sát được trạng thái sau commit, các cơ chế này làm cho duplicate thành một tình huống có kết quả dự đoán được.

Trong kiểm thử tích hợp, hãy dùng **JUnit, Spring TestContext, Kafka/RabbitMQ và PostgreSQL Testcontainers** để phát cùng event nhiều lần, tạo lỗi đúng cửa sổ giữa commit và ack, kiểm concurrent processing và đọc lại committed database state. Khi fixture, consumer group, topic và container có quyền sở hữu riêng cho mỗi scenario/CI worker, bộ test sẽ phát hiện được double effect thật mà không tự tạo ra lỗi ngẫu nhiên giữa các bài test song song.
