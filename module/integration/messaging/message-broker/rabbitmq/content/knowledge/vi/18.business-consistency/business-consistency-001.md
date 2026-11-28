# Tính lũy đẳng và tác động của việc xử lý lại cùng thông điệp trong RabbitMQ

## 1. Vấn đề thực tế: một event được xử lý hai lần có nguy hiểm không?

**Order Service** phát event `OrderPaid` để **Billing Service** lập hóa đơn. RabbitMQ đã giao event, Billing đã ghi hóa đơn thành công vào database, nhưng kết nối đến broker bị ngắt **trước khi consumer ACK tới nơi**. RabbitMQ không thể biết chắc nghiệp vụ đã commit nên có thể giao lại event đó.

Nếu handler chỉ có:

```java
// Ví dụ SAI nếu gọi nhiều lần sinh nhiều invoice.
invoiceRepository.save(new Invoice(orderId, amount));
```

thì một đơn hàng có thể phát sinh **hai hóa đơn**. Với các nghiệp vụ nhạy cảm hơn, hậu quả là **thu tiền hai lần, cộng điểm thưởng hai lần, gửi email hai lần hoặc trừ tồn kho hai lần**.

Điểm mấu chốt: **RabbitMQ đảm bảo và quan sát trạng thái của delivery/ACK, không tự làm transaction chung với database và API bên ngoài**. Để phát lại an toàn, business handler phải có **tính lũy đẳng (idempotency)**.

Trong chương **Nhất quán nghiệp vụ** của module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`, ta học cách xây dựng hệ thống nhắn tin bất đồng bộ sử dụng exchange, queue, binding, routing, Java hoặc Spring AMQP; vận dụng publisher confirm, consumer acknowledgement, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm. Chủ đề ở đây là **“Tính lũy đẳng và tác động của việc xử lý lại cùng thông điệp”**; đây không chỉ là kỹ thuật tránh log trùng mà là bảo vệ **kết quả nghiệp vụ** trước mọi dạng retry/redelivery/replay.

### Sau bài học, bạn có thể

1. Định nghĩa tính lũy đẳng tại **business-effect level** và phân biệt với delivery deduplication.
2. Chỉ ra khi nào một message được xử lý lại: mất ACK, consumer crash, publisher confirm không rõ, NACK/requeue, retry queue, DLQ replay, lỗi failover.
3. Chọn **eventId**, `businessOperationId` và khóa lũy đẳng đúng phạm vi; tránh dùng `deliveryTag` hoặc `redelivered` làm nguồn sự thật.
4. Xây **transactional inbox/processed_events + nghiệp vụ** bằng ràng buộc unique trong database.
5. Hiểu race “check-then-act” và vì sao **INSERT ... ON CONFLICT** trong cùng transaction tốt hơn kiểm tra tồn tại rồi ghi riêng.
6. Viết consumer RabbitMQ Java client với manual ACK **sau database commit**, xử lý duplicate như thành công không tạo tác dụng phụ.
7. Viết listener Spring AMQP với `@Transactional`, Spring `AUTO` acknowledgement và DLX/nhánh lỗi rõ ràng.
8. Bảo vệ tác động **ngoài database** (HTTP thanh toán, email, inventory) bằng idempotency key, outbox và đối soát.
9. Bảo vệ thứ tự sự kiện theo `aggregateVersion`, phân biệt duplicate với stale event và missing event.
10. Kiểm thử concurrent duplicates, crash windows, retry, DLQ replay, cluster failover; giám sát bằng chỉ số nghiệp vụ.

> **Phạm vi:** RabbitMQ AMQP 0-9-1, consumer acknowledgement, publisher confirms và Java/Spring AMQP. Thuật ngữ “exactly once” trong bài luôn được đánh giá **theo ranh giới tác động nghiệp vụ**, không đồng nhất với một message chỉ xuất hiện một lần trên mạng.

## 2. Tính lũy đẳng là gì?

Một phép xử lý `f` có tính lũy đẳng khi lặp lại **cùng một yêu cầu có cùng danh tính nghiệp vụ** không làm thay đổi kết quả sau lần thành công đầu tiên:

\[
f(f(S,e),e) = f(S,e)
\]

Trong đó:

- `S` là trạng thái trước khi xử lý.
- `e` là một event có **danh tính ổn định**.
- `f(S,e)` là trạng thái sau khi áp dụng event.
- Áp dụng lại **cùng e** không được tạo tác dụng phụ mới.

Ví dụ:

```text
Trạng thái ban đầu:
  invoice_count(orderId=O-1001) = 0

Nhận OrderPaid(eventId=E-500, orderId=O-1001):
  tạo invoice #INV-1
  invoice_count = 1

RabbitMQ giao lại đúng E-500:
  phát hiện E-500 đã xử lý
  KHÔNG tạo invoice #INV-2
  invoice_count vẫn = 1

Consumer ACK delivery được giao lại.
```

### 2.1. Lũy đẳng theo kết quả, không phải “không bao giờ gọi lại code”

Một consumer lũy đẳng vẫn có thể:

- Parse JSON nhiều lần.
- Kiểm tra database nhiều lần.
- Ghi log mỗi lần nhận.
- Tăng `duplicate_seen_total` khi gặp bản trùng.
- ACK các delivery khác nhau của cùng event.

Nhưng nó **không lặp lại business effect** như invoice creation, capture payment hoặc inventory decrement.

### 2.2. Một số phép toán có/không có tính lũy đẳng

| Phép toán | Lũy đẳng tự nhiên? | Vì sao / cách sửa |
| --- | --- | --- |
| `SET status='PAID'` | **Có điều kiện** | Lặp lại cùng giá trị không đổi state, nhưng không đủ bảo vệ thứ tự event |
| `SET amount=100` | Có theo giá trị | Không tự bảo đảm đúng người/đúng version |
| `balance = balance + 100` | **Không** | Event trùng cộng tiền nhiều lần; cần eventId/unique guard |
| `stock = stock - 1` | **Không** | Duplicate trừ kho nhiều lần |
| `INSERT invoice(...)` không unique | **Không** | Mỗi lần tạo một row |
| `INSERT ... ON CONFLICT DO NOTHING` theo stable key | **Có điều kiện** | Chỉ nếu conflict key gắn đúng một business operation |
| HTTP `POST /payments/capture` | Không mặc định | Cần provider idempotency key và/hoặc reconciliation |
| Gửi email | Thường không | Có thể gửi hai email; dùng dedupe theo notification ID, provider support hoặc chấp nhận at-least-once |
| Đặt một feature flag = true | Thường có | Nhưng cần kiểm tra side effects kích hoạt bởi thay đổi flag |
| Ghi log “đã xử lý” | Có thể được ghi nhiều lần | Không đồng nghĩa đã commit business transaction |

**Chú ý:** Một câu SQL `UPDATE ... SET status='PAID'` có vẻ lũy đẳng, nhưng event đến trễ sau `REFUNDED` có thể làm state chuyển ngược về `PAID`. Do đó **idempotency không thay thế ordering và validation của state transition**.

## 3. Vì sao RabbitMQ có thể giao hoặc xuất hiện message trùng?

### 3.1. Consumer đã commit nhưng ACK thất lạc

```mermaid
sequenceDiagram
    participant Q as RabbitMQ Queue
    participant C as Billing Consumer A
    participant DB as Billing Database
    participant B as Billing Consumer B
    Q-->>C: Deliver E-500 (tag=17)
    C->>DB: BEGIN, create invoice, COMMIT
    DB-->>C: COMMIT OK
    C--xQ: basic.ack(tag=17) thất lạc
    Note over Q: Connection / channel đóng
    Q-->>B: Redeliver E-500 (new tag)
    B->>DB: EventId E-500 đã xử lý?
    DB-->>B: Có → no-op
    B->>Q: ACK bản được giao lại
```

**Đây là lý do căn bản không được lập luận “đã dùng manual ACK thì chỉ xử lý một lần”.** Manual ACK giúp không mất việc khi consumer chết trước khi ACK, nhưng tạo khả năng **redelivery sau business commit**.

### 3.2. Publisher không nhận được confirm, rồi gửi lại

```mermaid
sequenceDiagram
    participant P as Order Publisher
    participant Q as RabbitMQ
    participant C as Billing Consumer
    P->>Q: Publish eventId E-500
    Q--xP: Publisher confirm ACK không tới
    Note over P: Timeout là trạng thái UNKNOWN
    P->>Q: Retry publish cùng E-500
    Q-->>C: Copy 1 của E-500
    Q-->>C: Copy 2 của E-500
```

RabbitMQ có thể chứa **hai message copies riêng biệt** cùng business event ID. Cả hai deliveries có thể có `redelivered=false` vì **mỗi copy được giao lần đầu**.

Vì vậy dedupe chỉ khi `redelivered=true` **không đủ** cho tình huống publisher republish. Tài liệu RabbitMQ khuyến nghị consumer thiết kế idempotent vì publisher recovery có thể phát bản trùng khi confirm bị mất.

### 3.3. NACK, cancel, failover và retry/DLQ replay

Các nguyên nhân khác:

- Consumer gửi `basicNack(tag,false,true)` hoặc `basicReject(tag,true)`, yêu cầu requeue.
- Consumer crash/reconnect khi delivery còn Unacked.
- Channel bị đóng do protocol error hoặc acknowledgement timeout.
- Quorum queue failover và delivery chưa ACK được giao lại.
- Service phát từ outbox sau restart vì chưa đánh dấu bản ghi “sent”.
- Retry exchange/queue hoặc scheduler phát lại một business event.
- Operator replay DLQ để phục hồi tác vụ lỗi.
- Một upstream service tự publish hai copies với cùng nội dung (hoặc cùng business operation nhưng event ID khác).

**Không phải mọi bản trùng đều là broker redelivery.** Do đó cần tách khái niệm “same delivery được giao lại” với “hai physical messages tương ứng cùng business effect”.

### 3.4. Local retry không tự tạo delivery mới

Nếu handler thực thi:

```java
for (int attempt = 1; attempt <= 3; attempt++) {
    try {
        processBusiness(event);
        break;
    } catch (TransientDatabaseException e) {
        // Attempt tiếp theo trong cùng callback.
    }
}
```

thì broker vẫn nhìn thấy **một delivery Unacked** cho tới ACK/NACK. Nhưng side effect có thể bị gọi nhiều lần — nên **local retry cũng phải lũy đẳng**.

## 4. Bốn cửa sổ crash và điều phải xảy ra

Giả sử event `E-500` tạo invoice. Handler dùng database transaction và manual consumer ACK.

| Thời điểm lỗi | Trạng thái DB | Trạng thái ACK | Sau khi nhận lại | Kết quả mong muốn |
| --- | --- | --- | --- | --- |
| Trước khi BEGIN | Chưa ghi | Chưa ACK | Xử lý như lần đầu | Một invoice |
| Sau INSERT nhưng **trước COMMIT** | Transaction rollback khi connection chết | Chưa ACK | Chạy transaction mới | Một invoice |
| **Sau COMMIT, trước ACK** | Đã ghi invoice + dedupe marker | Chưa chắc ACK đến broker | Nhận diện duplicate, no-op, ACK | **Vẫn một invoice** |
| ACK đã tới broker | Đã commit | Broker loại delivery | Không redeliver do ACK này, nhưng bản publish khác vẫn có thể đến | **Vẫn một invoice** |

### 4.1. Tại sao không ACK trước khi commit?

```text
SAI:
  Receive E-500
  ACK RabbitMQ
  Begin DB transaction
  Crash trước COMMIT

Broker: đã xử lý E-500.
Database: không có invoice.
→ Mất business effect.
```

### 4.2. Tại sao không chỉ “commit rồi ACK” là đủ?

```text
VẪN CẦN LŨY ĐẲNG:
  Receive E-500
  COMMIT invoice
  Crash trước khi ACK tới broker
  Receive lại E-500
  Nếu không dedupe: tạo thêm invoice
```

**Thứ tự đúng là COMMIT trước ACK, cộng với idempotency guard trong cùng transaction.** Không có một lời gọi JDBC `commit()` nào làm consumer ACK RabbitMQ trở thành một transaction atomically shared với DB.

## 5. Business identity: chọn khóa lũy đẳng nào?

### 5.1. `eventId` khác `deliveryTag` và `correlationId`

| Trường | Ai tạo? | Phạm vi | Dùng làm khóa dedupe? |
| --- | --- | --- | --- |
| `eventId` trong payload/header | Domain producer / transactional outbox | Một logical event xuyên retry/replay | **Có**, nếu ổn định và unique theo contract |
| AMQP `messageId` | Producer tự đặt, không phải broker tự sinh | Metadata của message | **Có điều kiện**, khi producer cam kết stable |
| `businessOperationId` / payment ID | Domain/service gọi API | Một tác vụ có side effect ngoài | **Có**, thường tốt hơn eventId cho payment |
| `orderId` | Domain | Một aggregate có nhiều events | **Không dùng một mình** nếu cần xử lý nhiều events cho một order |
| `aggregateVersion` | Domain | Sequence trong một aggregate | Kết hợp `orderId` để kiểm soát thứ tự |
| `correlationId` | App tracing/RPC | Có thể gộp nhiều events | Không mặc định là unique per event |
| `deliveryTag` | Broker trên mỗi consumer channel | Một delivery trên một channel | **Không**: đổi khi redelivery/reconnect |
| `redelivered` | Broker boolean | Hint về delivery | **Không**: không bao quát duplicate copies |
| Event timestamp | Producer | Một mốc thời gian | **Không**: clock skew, collision |

### 5.2. Producer phải tạo danh tính **trước lần publish đầu tiên**

Ví dụ payload:

```json
{
  "eventId": "7de4abf0-b26a-4f18-9ad3-c1e497318970",
  "eventType": "order.paid.v1",
  "orderId": "ORD-1001",
  "aggregateVersion": 5,
  "paymentId": "PAY-2009",
  "amount": "125.00",
  "currency": "USD",
  "occurredAt": "2026-11-28T02:00:00Z"
}
```

Producer gắn AMQP properties:

```java
AMQP.BasicProperties props =
    new AMQP.BasicProperties.Builder()
        .messageId(event.eventId().toString())
        .type("order.paid.v1")
        .contentType("application/json")
        .deliveryMode(2)
        .build();
```

Khi publisher gặp UNKNOWN confirm, **retry cùng eventId**, không gọi `UUID.randomUUID()` lần nữa để biến event cũ thành “event mới”. Để ổn định qua restart, lưu eventId trong **outbox row cùng DB transaction tạo sự kiện**.

### 5.3. Khóa phải được scope theo consumer/business effect

Một event `OrderPaid(E-500)` có thể được:

- Billing Consumer dùng để tạo invoice.
- Loyalty Consumer dùng để cộng điểm.
- Analytics Consumer dùng để cập nhật báo cáo.

Nếu có **một bảng processed_events dùng chung** chỉ lưu `event_id`, Billing xử lý trước có thể vô tình khiến Loyalty nghĩ đã xử lý và bỏ qua.

Khóa thường phù hợp:

```text
PRIMARY KEY (consumer_name, event_id)

("billing.invoice.v1", E-500)
("loyalty.points.v1", E-500)
("analytics.order-paid.v2", E-500)
```

Những consumer khác nhau có thể xử lý cùng event độc lập. Khi thay business effect/version consumer, cân nhắc thay `consumer_name` hoặc migration có kiểm soát — không tự xóa dedupe history để “chạy lại cho chắc”.

### 5.4. Payload đã thay nhưng dùng lại cùng eventId thì sao?

Nếu producer phát hai payload khác nhau với cùng `eventId` do bug, dedupe theo ID có thể che lỗi dữ liệu. Hãy:

- Định nghĩa `eventId` bất biến cho một logical event.
- Có thể lưu `payload_hash` hoặc `schema_version` cùng dedupe record.
- Khi duplicate ID nhưng hash/business fields khác, **không âm thầm coi là cùng event**; báo lỗi contract/security và chuyển sang điều tra.
- Không dùng hash payload **một mình** làm identity: hai nghiệp vụ hợp lệ có thể có body giống nhau.

## 6. Bốn mức độ idempotency

### 6.1. Mức A — Tác vụ tự nhiên đã lũy đẳng

Ví dụ đặt một giá trị cố định nếu trạng thái phù hợp:

```sql
UPDATE subscription
SET enabled = TRUE
WHERE subscription_id = :id
  AND state_version = :expected_version;
```

Cùng version không thể cập nhật hai lần nếu `state_version` được tăng đúng khi commit. Nhưng side effects như sending notification vẫn cần bảo vệ riêng.

### 6.2. Mức B — Ràng buộc unique của business resource

Nếu contract “mỗi order có tối đa một invoice”:

```sql
CREATE UNIQUE INDEX uq_invoice_order_id
ON invoices(order_id);
```

Khi message trùng cố insert invoice thứ hai, database ngăn duplicate. Tuy nhiên **việc SQL báo unique violation không tự nói đây là duplicate hợp lệ hay business conflict**. Phải phân biệt:

- Cùng `eventId`, cùng order/amount: retry duplicate hợp lệ.
- Event khác, cùng order, amount khác: **mâu thuẫn nghiệp vụ**, không ACK tùy tiện.
- Invoice đã tồn tại nhưng side-effect khác chưa hoàn tất: cần reconcile/workflow, không chỉ bỏ qua.

### 6.3. Mức C — Transactional inbox / processed-events

Mỗi consumer lưu `eventId` đã xử lý **trong cùng transaction** với business effect. Event trùng sẽ không áp dụng lại.

Đây là cách phổ biến nhất cho những event làm thay đổi **một database** theo mô hình at-least-once delivery.

### 6.4. Mức D — Idempotency end-to-end xuyên nhiều hệ thống

Khi handler gọi payment provider, gửi email hoặc publish event tiếp:

- Database unique constraint không thể rollback **payment API** đã xử lý.
- Cần **idempotency key ở API đích**, hoặc **transactional outbox** để tách tác động.
- Khi provider không hỗ trợ idempotency, cần bước read/reconcile, unique business operation và đôi khi **compensation**, không thể hứa exactly-once tuyệt đối.

**Kết luận:** “Đã dùng inbox table” chỉ bảo vệ những tác động được đưa vào **transaction cùng inbox**, chưa tự bảo vệ side effects bên ngoài.

## 7. Những chiến lược dedupe trông đúng nhưng dễ sai

| Mẫu | Rủi ro | Cách đúng hơn |
| --- | --- | --- |
| `if (!exists(eventId)) { insertInvoice(); markProcessed(); }` với hai transaction | Hai consumers đều thấy absent, cùng chạy | Unique constraint và transaction atomic |
| Đánh dấu processed **trước** business commit | Crash khiến event bị coi done nhưng nghiệp vụ chưa làm | Dedupe marker + effect cùng transaction |
| Mark processed **sau** business commit riêng | Crash giữa hai commits → duplicate side effect | Cùng transaction, nếu cùng DB |
| Redis `SETNX` có TTL 5 phút cho invoice tồn tại vĩnh viễn | Retry sau TTL lại tạo tác động | Durable DB unique và retention theo replay horizon |
| Dedupe bằng `redelivered=true` | Publisher duplicate copies có thể đều false | Stable eventId và domain check |
| Dedupe bằng `deliveryTag` | Tag thay đổi trên channel mới | Event ID ổn định |
| `SELECT exists` rồi `INSERT` không lock/unique | Race check-then-act | Constraint độc lập với app concurrency |
| Catch mọi `DataIntegrityViolationException` rồi ACK | Có thể che conflict khác | Phân loại theo constraint / business state |
| Ghi `processed_events` rồi gọi HTTP payment | DB commit có thể làm mất payment sau crash | Outbox/workflow + provider idempotency key |
| Tạo mới `eventId` khi republish DLQ | Mất history dedupe | Giữ event ID cũ; ghi `replayAttemptId` riêng |
| ACK duplicate trước khi kiểm tra business state | Marker sai/thiếu effect bị bỏ qua | Marker/effect atomic và reconcile |
| Dedupe mãi không có retention policy | Bảng tăng vô hạn | Retention có cơ sở, archive/replay policy |

## 8. Transactional inbox: bất biến mạnh nhất trong một database

### 8.1. Bất biến

Với mỗi bộ khóa `(consumer_name, event_id)`:

> Hoặc **cả marker processed và business effect cùng commit**, hoặc **cả hai cùng rollback**. Không tồn tại trạng thái bền “processed=true nhưng nghiệp vụ chưa thực thi” do chính transaction này.

```mermaid
flowchart TD
    D["RabbitMQ Delivery<br/>eventId=E-500"] --> TX["BEGIN DB transaction"]
    TX --> INS{"INSERT processed_events<br/>ON CONFLICT DO NOTHING"}
    INS -->|"0 row: đã xử lý"| NOOP["COMMIT no-op"]
    INS -->|"1 row: event mới"| BUSINESS["Validate + ghi invoice"]
    BUSINESS --> OUTBOX["Có thể ghi outbox event<br/>trong cùng transaction"]
    OUTBOX --> COMMIT["COMMIT DB"]
    NOOP --> ACK["ACK RabbitMQ"]
    COMMIT --> ACK
    BUSINESS -->|"Bất kỳ lỗi nào"| ROLLBACK["ROLLBACK DB<br/>KHÔNG ACK thành công"]
```

### 8.2. Vì sao marker được insert **đầu transaction**?

Đây là cách dùng database unique index như **cổng phân xử cạnh tranh**:

- Consumer A và B cùng xử lý `E-500`.
- A insert marker trước nhưng **chưa commit**.
- B cố insert cùng unique key, database sẽ xử lý conflict/đợi outcome của A theo isolation semantics.
- Nếu A commit, B insert được `0 rows` → duplicate, không chạy business effect.
- Nếu A rollback, B có thể trở thành người xử lý event mới.

Bắt buộc có **unique constraint ở database**. Một dấu `synchronized` trong JVM không an toàn khi có nhiều pods hoặc process.

### 8.3. Thứ tự operations trong một transaction

```text
RabbitMQ deliver E-500
  BEGIN TRANSACTION
    INSERT processed_events(Billing,E-500) ON CONFLICT DO NOTHING

    if inserted=0:
        COMMIT
        return DUPLICATE

    validate business state
    INSERT invoice(...)
    INSERT outbox_event(invoice.created, ...)
  COMMIT

RabbitMQ consumer ACK sau COMMIT.
```

Nếu một SQL statement lỗi sau marker insert, rollback phải rollback **cả marker lẫn invoice/outbox**.

### 8.4. Không gộp DB transaction và RabbitMQ ACK bằng cách gọi ACK “ở giữa”

Thứ tự sau không hợp lệ:

```text
BEGIN DB
INSERT processed_event
BASIC.ACK RabbitMQ      ← lỗi: broker có thể chấp nhận ACK
INSERT invoice
ROLLBACK DB
```

Khi DB rollback mà ACK đã tới broker, event có thể mất nghiệp vụ. **Đừng ACK trong transaction còn có thể rollback**; phải return khỏi transaction boundary rồi ACK.

## 9. PostgreSQL schema minh họa có tính nhất quán

Ví dụ SQL này chọn một hợp đồng cụ thể: event `order.paid.v1` tạo **một** invoice trên mỗi `order_id`. Có thể dùng PostgreSQL 14+ hoặc version tương thích.

```sql
CREATE TABLE IF NOT EXISTS processed_events (
    consumer_name VARCHAR(120) NOT NULL,
    event_id      UUID NOT NULL,
    order_id      VARCHAR(120) NOT NULL,
    payload_hash  VARCHAR(128) NOT NULL,
    processed_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE IF NOT EXISTS invoices (
    invoice_id UUID PRIMARY KEY,
    order_id VARCHAR(120) NOT NULL UNIQUE,
    amount NUMERIC(19, 2) NOT NULL CHECK (amount > 0),
    currency CHAR(3) NOT NULL,
    status VARCHAR(24) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS outbox_events (
    outbox_id UUID PRIMARY KEY,
    aggregate_id VARCHAR(120) NOT NULL,
    event_type VARCHAR(120) NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    published_at TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS idx_outbox_unpublished
    ON outbox_events (created_at)
    WHERE published_at IS NULL;
```

### 9.1. Khóa chính và unique constraint có ý nghĩa khác nhau

- `processed_events(consumer_name,event_id)`: cùng event xử lý tối đa một lần **bởi consumer nghiệp vụ**.
- `invoices(order_id) UNIQUE`: cùng đơn không tạo hai invoices, **kể cả khi producer lỗi gắn event ID mới**.
- `outbox_events(outbox_id)`: mỗi logical downstream event có ID riêng, được publish lại với ID ổn định khi confirm UNKNOWN.
- `payload_hash`: có thể phát hiện hai payload bất nhất nhưng cùng event ID.

Không dùng `processed_events` làm nơi lưu duy nhất thông tin nghiệp vụ; invoice/outbox/bảng trạng thái chính vẫn là nguồn sự thật.

### 9.2. SQL atomic guard

```sql
INSERT INTO processed_events
  (consumer_name, event_id, order_id, payload_hash)
VALUES
  (:consumerName, :eventId, :orderId, :payloadHash)
ON CONFLICT (consumer_name, event_id)
DO NOTHING;
```

Nếu số rows inserted bằng 0, consumer phải kiểm tra marker cũ khi contract yêu cầu so hash và order ID trước khi xem là duplicate hợp lệ. Với audit nghiêm ngặt, **không nên chỉ coi conflict là success mà không so dữ liệu**.

### 9.3. Race thử nghiệm với hai transactions

```text
T1 (consumer A)                 T2 (consumer B)
-------------------------       ---------------------------
BEGIN                           BEGIN
INSERT marker E-500
                                INSERT marker E-500
                                (đợi unique conflict)
INSERT invoice O-1001
COMMIT
                                INSERT returns 0 row
                                SELECT existing marker/hash
                                COMMIT no-op

Kết quả: 1 invoice, 1 processed event.
```

**Cách sai:**

```text
A: SELECT EXISTS(eventId) → false
B: SELECT EXISTS(eventId) → false
A: INSERT invoice
B: INSERT invoice
A: INSERT processed marker
B: INSERT processed marker → conflict

Nếu B đã commit effect trước conflict (vì tách transactions),
có thể đã tạo tác dụng trùng hoặc lệch trạng thái.
```

### 9.4. Retention của dedupe history

Dedupe table lớn dần; không được xóa marker chỉ vì nó cũ hơn một ngày khi:

- Retry queue có retention bảy ngày.
- DLQ có thể replay sau sáu tháng.
- Outbox có thể giữ pending/resend nhiều tuần.
- Backup restore có thể làm message xuất hiện lại sau thảm họa.

Chính sách an toàn cần một **duplicate horizon**: thời gian tối đa mà logical event có thể quay lại, cộng biên độ downtime/DR. Nếu phải purge marker, giữ **business uniqueness** (ví dụ invoices.order_id) và/hoặc archive dedupe data đủ để chống replay lịch sử.

## 10. Chỉ “ON CONFLICT DO NOTHING” có thể che mâu thuẫn hợp đồng

Giả sử:

```text
E-500, order O-1001, amount=125.00
E-500, order O-9999, amount=9000.00 (lỗi producer / replay sai)
```

Cùng `eventId` nhưng nội dung khác là **inconsistent duplicate**. Nếu SQL chỉ trả 0 rows rồi ACK, bản sai có thể bị bỏ qua âm thầm.

Mẫu xử lý:

```text
inserted == 1:
  apply business effect
  commit

inserted == 0:
  SELECT persisted orderId, payloadHash for (consumer,eventId)
  IF both match incoming:
      commit, return DUPLICATE
  ELSE:
      raise ContractViolation
      send to incident/DLQ (không ACK như success)
```

### 10.1. Hash phải ổn định, không phụ thuộc JSON formatting

Nếu producer serialize cùng object thành JSON với khác thứ tự field/whitespace, hash raw bytes có thể khác dù ý nghĩa bằng nhau. Có hai lựa chọn:

1. Dùng **canonical JSON** với schema/serialization ổn định và hash bytes đó.
2. Hash một tập business fields rõ ràng: `eventType`, `orderId`, `amount`, `currency`, `aggregateVersion`, sau khi canonicalize.

Mục đích của hash ở đây là **phát hiện eventId bị tái sử dụng sai**, không phải thay eventId bằng hash.

### 10.2. Không dùng lỗi unique trên invoices làm tín hiệu duplicate vô điều kiện

Nếu cùng order bị gửi hai **business events khác nhau**: `E-500` invoice amount 125 và `E-501` invoice amount 999, unique invoice order ID phải báo conflict. Không được “bỏ qua exception vì đã có invoice” khi amount/operation không khớp.

Để phân biệt, truy vấn invoice hiện có rồi so business key và contract, ghi alert/reconciliation. Nếu schema cho phép hợp pháp nhiều invoice trên cùng order (phân kỳ/thuế), **đổi unique key và domain policy** thay vì áp máy móc một invoice/order.


## 11. Java client + JDBC: consumer lũy đẳng với manual ACK

Đoạn Java sau minh họa một **consumer runtime component** dùng RabbitMQ Java client, Jackson và JDBC. Nó không mở một database giả hoặc in log rồi coi đã commit: caller phải cung cấp `DataSource` đã được cấu hình tới PostgreSQL chứa schema ở mục 9.

### 11.1. Hợp đồng message và dependency

Message mẫu:

```json
{
  "eventId": "7de4abf0-b26a-4f18-9ad3-c1e497318970",
  "orderId": "ORD-1001",
  "amount": 125.00,
  "currency": "USD"
}
```

Maven dependencies tham khảo (chọn phiên bản được dự án phê duyệt):

```xml
<dependencies>
  <dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>amqp-client</artifactId>
    <version>5.25.0</version>
  </dependency>
  <dependency>
    <groupId>com.fasterxml.jackson.core</groupId>
    <artifactId>jackson-databind</artifactId>
    <version>2.18.4</version>
  </dependency>
  <dependency>
    <groupId>org.postgresql</groupId>
    <artifactId>postgresql</artifactId>
    <version>42.7.5</version>
  </dependency>
</dependencies>
```

Các phiên bản chỉ minh họa API Java tương thích; hãy theo BOM/security policy thực tế. Nếu không dùng connection pool, vẫn có thể truyền một `DataSource` JDBC hợp lệ. Với production nên dùng pool được giới hạn, metrics và timeout.

### 11.2. Implementation có transaction

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.Channel;

import javax.sql.DataSource;
import java.io.IOException;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.util.HexFormat;
import java.util.Locale;
import java.util.Objects;
import java.util.UUID;

public final class JdbcIdempotentBillingConsumer {
    private static final String CONSUMER = "billing.invoice.v1";
    private static final ObjectMapper JSON = new ObjectMapper();

    public record OrderPaid(
            UUID eventId,
            String orderId,
            BigDecimal amount,
            String currency) {}

    public enum Outcome { APPLIED, DUPLICATE }

    public static String register(
            Channel consumerChannel,
            DataSource dataSource) throws IOException {

        Objects.requireNonNull(dataSource);
        consumerChannel.basicQos(4);

        return consumerChannel.basicConsume(
            "billing.order-paid.q",
            false, // manual ACK
            (consumerTag, delivery) -> {
                long tag =
                        delivery.getEnvelope().getDeliveryTag();

                // 1. Phân loại payload lỗi trước transaction.
                OrderPaid event;
                try {
                    event = JSON.readValue(
                            delivery.getBody(), OrderPaid.class);
                    validate(event);
                } catch (JsonProcessingException |
                         IllegalArgumentException badPayload) {
                    // Bắt buộc provision DLX/DLQ. Không retry JSON sai.
                    consumerChannel.basicNack(tag, false, false);
                    return;
                }

                Outcome outcome;
                try {
                    // 2. BEGIN → marker + invoice + outbox → COMMIT.
                    outcome = processInDb(dataSource, event);
                } catch (Exception failure) {
                    // Ví dụ lab: chuyển message sang DLX/DLQ
                    // nếu transaction không thành công.
                    // Production cần PHÂN LOẠI SQL transient / conflict,
                    // delayed retry, alert và retry budget.
                    System.err.println(
                            "Processing failed for "
                            + event.eventId() + ": " + failure);
                    consumerChannel.basicNack(tag, false, false);
                    return;
                }

                // 3. ACK chỉ sau COMMIT; KHÔNG bao ACK trong try/catch
                // xử lý DB rồi NACK cùng tag nếu ACK I/O có kết quả
                // UNKNOWN (ACK có thể đã tới broker).
                consumerChannel.basicAck(tag, false);
                System.out.println(
                        "eventId=" + event.eventId()
                        + " outcome=" + outcome);
            },
            cancelled -> System.out.println(
                    "Consumer cancelled: " + cancelled));
    }

    private static void validate(OrderPaid event) {
        if (event == null ||
                event.eventId() == null ||
                event.orderId() == null ||
                event.orderId().isBlank() ||
                event.currency() == null ||
                event.currency().length() != 3 ||
                event.amount() == null ||
                event.amount().signum() <= 0) {
            throw new IllegalArgumentException(
                    "Invalid order.paid event");
        }
    }

    private static String identityHash(OrderPaid e)
            throws Exception {
        // Canonical business fields: không hash raw JSON whitespace.
        String canonical =
                "order.paid.v1" + "|" + e.orderId()
                + "|" + e.amount().stripTrailingZeros()
                                .toPlainString()
                + "|" + e.currency().toUpperCase(Locale.ROOT);
        byte[] digest = MessageDigest
                .getInstance("SHA-256")
                .digest(canonical.getBytes(StandardCharsets.UTF_8));
        return HexFormat.of().formatHex(digest);
    }

    private static Outcome processInDb(
            DataSource dataSource, OrderPaid event)
            throws Exception {

        String hash = identityHash(event);

        try (Connection db = dataSource.getConnection()) {
            db.setAutoCommit(false);

            try {
                // Insert marker trong cùng transaction với invoice.
                int inserted;
                try (PreparedStatement ps = db.prepareStatement(
                        "INSERT INTO processed_events " +
                        "(consumer_name, event_id, order_id, " +
                        " payload_hash) VALUES (?, ?, ?, ?) " +
                        "ON CONFLICT (consumer_name, event_id) " +
                        "DO NOTHING")) {
                    ps.setString(1, CONSUMER);
                    ps.setObject(2, event.eventId());
                    ps.setString(3, event.orderId());
                    ps.setString(4, hash);
                    inserted = ps.executeUpdate();
                }

                if (inserted == 0) {
                    // Đây có thể là duplicate hợp lệ
                    // hoặc reused eventId với payload khác.
                    String storedOrder;
                    String storedHash;
                    try (PreparedStatement ps = db.prepareStatement(
                            "SELECT order_id, payload_hash " +
                            "FROM processed_events " +
                            "WHERE consumer_name=? AND event_id=?")) {
                        ps.setString(1, CONSUMER);
                        ps.setObject(2, event.eventId());

                        try (ResultSet rs = ps.executeQuery()) {
                            if (!rs.next()) {
                                throw new IllegalStateException(
                                        "Dedupe marker unexpectedly absent");
                            }
                            storedOrder = rs.getString(1);
                            storedHash = rs.getString(2);
                        }
                    }

                    if (!event.orderId().equals(storedOrder) ||
                            !hash.equals(storedHash)) {
                        throw new IllegalStateException(
                                "Same eventId with different business data");
                    }

                    db.commit();
                    return Outcome.DUPLICATE;
                }

                UUID invoiceId = UUID.randomUUID();

                try (PreparedStatement ps = db.prepareStatement(
                        "INSERT INTO invoices " +
                        "(invoice_id, order_id, amount, currency, status) " +
                        "VALUES (?, ?, ?, ?, ?)")) {
                    ps.setObject(1, invoiceId);
                    ps.setString(2, event.orderId());
                    ps.setBigDecimal(3, event.amount());
                    ps.setString(4, event.currency());
                    ps.setString(5, "CREATED");
                    ps.executeUpdate(); // UNIQUE(order_id) bảo vệ thêm
                }

                // Outbox có cùng DB transaction; KHÔNG publish
                // RabbitMQ trực tiếp trong transaction rồi tin atomic.
                UUID outboxId = UUID.randomUUID();
                String outgoingJson = JSON.writeValueAsString(
                        java.util.Map.of(
                            "eventId", outboxId.toString(),
                            "eventType", "invoice.created.v1",
                            "invoiceId", invoiceId.toString(),
                            "orderId", event.orderId()));

                try (PreparedStatement ps = db.prepareStatement(
                        "INSERT INTO outbox_events " +
                        "(outbox_id, aggregate_id, event_type, payload) " +
                        "VALUES (?, ?, ?, CAST(? AS jsonb))")) {
                    ps.setObject(1, outboxId);
                    ps.setString(2, event.orderId());
                    ps.setString(3, "invoice.created.v1");
                    ps.setString(4, outgoingJson);
                    ps.executeUpdate();
                }

                db.commit();
                return Outcome.APPLIED;

            } catch (Exception failure) {
                db.rollback();
                throw failure;
            }
        }
    }
}
```

### 11.3. Các giới hạn của snippet

Đoạn code có ý nghĩa kiểm chứng transaction, nhưng **chưa phải chương trình production chạy độc lập**:

- Caller phải tạo/configure `DataSource`, PostgreSQL schema, RabbitMQ connection và **consumer channel sống dài hạn**.
- Queue `billing.order-paid.q` và DLX/DLQ được tạo bởi provisioner/IaC; runtime consumer chỉ cần quyền đọc.
- Lỗi SQL transient đang được **NACK không requeue** cho dễ quan sát. Production cần phân loại lỗi, retry có backoff/giới hạn và DLQ/parking tương ứng; **nếu DLX thiếu, message có thể bị discard**.
- Không tự bắt rồi ACK mọi `Exception`: chỉ ACK khi `processInDb` đã commit hoặc xác nhận duplicate hợp lệ.
- `identityHash` chỉ là canonicalization minh họa; cần hợp đồng chuẩn hóa amount/currency/order ID/version dùng chung với producer.
- Nếu `db.commit()` ném lỗi vì mất kết nối, trạng thái commit **có thể chưa rõ**. Không được quyết định “chưa commit chắc chắn” chỉ từ exception; message quay lại sẽ được idempotency guard phân xử.
- Nếu một event khác với **eventId mới** cố tạo invoice cùng order, unique `invoices.order_id` làm transaction rollback; đây là conflict nghiệp vụ cần reconcile thay vì coi là retry duplicate.
- ACK/NACK phải dùng **đúng channel nhận** và `multiple=false`, đặc biệt khi các worker khác xử lý song song.
- Ví dụ không có queue ownership/graceful shutdown/recovery manager; hãy cancel consumer, drain inflight, rồi đóng channel/connection đúng lifecycle.

### 11.4. Vì sao marker có thể commit trước khi ACK?

Vì marker và invoice nằm **trong cùng database transaction**, sau `db.commit()` chúng cùng tồn tại. Nếu ACK mất, lần sau `INSERT ... ON CONFLICT DO NOTHING` trả 0 → hash khớp → no-op → ACK bản được giao lại.

Nếu lỗi trước commit, rollback xóa **cả marker và invoice/outbox**. Sau đó delivery được đưa vào recovery path có thể xử lý thật, không bị marker giả chặn.

## 12. Thử nghiệm với Java: một event, hai physical messages

Để kiểm chứng idempotency, bạn có thể publish **hai copies với cùng eventId**. Đó là trường hợp quan trọng vì cả hai delivery đều có thể có `redelivered=false`.

### 12.1. Publisher Java tối giản cho lab

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import java.nio.charset.StandardCharsets;

public final class PublishDuplicateLab {
    static void publishTwice(
            Channel publisherChannel,
            String queue,
            String sameJson,
            String stableEventId) throws Exception {

        publisherChannel.confirmSelect();

        AMQP.BasicProperties props =
            new AMQP.BasicProperties.Builder()
                .contentType("application/json")
                .messageId(stableEventId)
                .deliveryMode(2)
                .build();

        byte[] body =
            sameJson.getBytes(StandardCharsets.UTF_8);

        // Default exchange: routing key = tên queue.
        publisherChannel.basicPublish(
            "", queue, true, props, body);
        publisherChannel.basicPublish(
            "", queue, true, props, body);

        publisherChannel.waitForConfirmsOrDie(10_000);
    }
}
```

**Điều kiện:** `queue` phải tồn tại và producer có quyền write. Lab cần queue được provision trong vhost test, không bao giờ dùng tên queue production. `mandatory=true` không thay thế việc xử lý `basic.return`; ví dụ giả định queue có route hợp lệ. Publisher confirms bảo vệ đường gửi nhưng **không làm hai copies biến thành một**.

### 12.2. Kết quả cần đối soát

Với hai physical copies cùng `eventId=E-500`:

```text
RabbitMQ:
  deliveries received = 2
  broker redelivered flags có thể đều là false
  consumer ACKs (cho mỗi delivery) = 2

Database:
  processed_events(E-500, billing.invoice.v1) = 1 row
  invoices(orderId=ORD-1001)                 = 1 row
  outbox_events(invoice.created for O-1001) = 1 row

Metrics:
  applied_total   += 1
  duplicate_total += 1
```

Không coi số ACKs bằng số invoices. Một consumer lũy đẳng **ACK bản duplicate hợp lệ** sau khi xác minh DB đã hoàn thành; không NACK nó vô hạn.

### 12.3. Thử hai consumer đồng thời

Đặt hai consumers trên **hai channels** cùng queue và publish nhiều copies trùng ID. Dù hai callback đi vào DB đồng thời, **database unique constraint** phải đảm bảo chỉ một transaction được thực thi business effect.

Nếu code chỉ có `if (!processed)` ở Redis/local cache mà không có DB constraint, test concurrent duplicates rất dễ xuất hiện hai invoices.

## 13. Spring AMQP: `@Transactional` và container ACK

Spring AMQP giúp tách rạch ròi **database transaction** khỏi **RabbitMQ consumer acknowledgement**. Với Spring `AcknowledgeMode.AUTO`, container ACK sau khi listener hoàn tất thành công, trong khi service `@Transactional` commit/rollback khi phương thức service kết thúc.

### 13.1. Cấu hình listener

```yaml
spring:
  rabbitmq:
    listener:
      type: simple
      simple:
        concurrency: 2
        max-concurrency: 2
        prefetch: 4
        acknowledge-mode: auto
        default-requeue-rejected: false
```

Ý nghĩa:

- Hai consumers có thể xử lý các events đồng thời, **unique constraints** mới là chốt chặn duplicate race.
- Prefetch chỉ giới hạn **delivery Unacked**, không bảo đảm một event được nhận đúng một lần.
- Spring `AUTO` **không phải AMQP autoAck=true**. Với listener đồng bộ, container thông thường ACK sau khi listener return thành công.
- `default-requeue-rejected: false`: exception thường đi vào reject không requeue; cần **DLX/DLQ được provision** nếu không muốn discard. Không copy setting này vào production khi chưa có recovery topology.
- Nếu muốn retry transient, cấu hình retry advice/recoverer phù hợp; đừng tạo hot requeue loop không giới hạn.

### 13.2. Service transaction giữ marker và invoice cùng nhau

Bản sau dùng `JdbcTemplate` để tránh phụ thuộc ORM-specific unique violation logic. Tên bảng khớp schema mục 9.

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.math.BigDecimal;
import java.util.Map;
import java.util.UUID;

@Service
public class BillingTransactionalService {

    public record OrderPaid(
        UUID eventId,
        String orderId,
        BigDecimal amount,
        String currency) {}

    public enum Result { APPLIED, DUPLICATE }

    private static final String CONSUMER = "billing.invoice.v1";

    private final JdbcTemplate jdbc;

    public BillingTransactionalService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public Result apply(OrderPaid event, String payloadHash) {

        int inserted = jdbc.update(
            "INSERT INTO processed_events " +
            "(consumer_name, event_id, order_id, payload_hash) " +
            "VALUES (?, ?, ?, ?) " +
            "ON CONFLICT (consumer_name, event_id) DO NOTHING",
            CONSUMER, event.eventId(),
            event.orderId(), payloadHash);

        if (inserted == 0) {
            Map<String, Object> previous = jdbc.queryForMap(
                "SELECT order_id, payload_hash " +
                "FROM processed_events " +
                "WHERE consumer_name=? AND event_id=?",
                CONSUMER, event.eventId());

            if (!event.orderId().equals(previous.get("order_id")) ||
                !payloadHash.equals(previous.get("payload_hash"))) {
                // Exception phải làm DB transaction rollback.
                throw new IllegalStateException(
                    "eventId reused with different payload");
            }
            return Result.DUPLICATE;
        }

        UUID invoiceId = UUID.randomUUID();
        jdbc.update(
            "INSERT INTO invoices " +
            "(invoice_id, order_id, amount, currency, status) " +
            "VALUES (?, ?, ?, ?, ?)",
            invoiceId, event.orderId(),
            event.amount(), event.currency(), "CREATED");

        // SQL outbox event cùng DB transaction:
        UUID outboxId = UUID.randomUUID();
        jdbc.update(
            "INSERT INTO outbox_events " +
            "(outbox_id, aggregate_id, event_type, payload) " +
            "VALUES (?, ?, ?, " +
            "CAST(jsonb_build_object(" +
            "'eventId', CAST(? AS text), " +
            "'invoiceId', CAST(? AS text), " +
            "'orderId', CAST(? AS text)) AS jsonb))",
            outboxId, event.orderId(), "invoice.created.v1",
            outboxId, invoiceId, event.orderId());

        return Result.APPLIED;
    }
}
```

**Lưu ý SQL:** `jsonb_build_object` đã trả về JSONB, nên có thể viết gọn mà không cần CAST ngoài; ví dụ nhấn mạnh payload được tạo **trong cùng DB transaction** và không cần gọi RabbitMQ trong service. Ứng dụng thực tế nên chuẩn hóa format outbox và version schema.

### 13.3. Listener parse và gọi service khác bean

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;

import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.HexFormat;
import java.util.Locale;

@Component
public class BillingOrderPaidListener {
    private final BillingTransactionalService service;
    private final ObjectMapper mapper;

    public BillingOrderPaidListener(
            BillingTransactionalService service,
            ObjectMapper mapper) {
        this.service = service;
        this.mapper = mapper;
    }

    @RabbitListener(queues = "billing.order-paid.q")
    public void onDelivery(String json) {
        BillingTransactionalService.OrderPaid event;

        try {
            event = mapper.readValue(
                json, BillingTransactionalService.OrderPaid.class);
        } catch (JsonProcessingException ex) {
            // Permanent invalid JSON; phải có DLX/DLQ.
            throw new AmqpRejectAndDontRequeueException(
                "Invalid JSON", ex);
        }

        // Production: validate và canonicalize theo business contract.
        if (event.eventId() == null ||
            event.orderId() == null ||
            event.amount() == null ||
            event.amount().signum() <= 0 ||
            event.currency() == null) {
            throw new AmqpRejectAndDontRequeueException(
                "Invalid required business fields");
        }

        String canonical =
                "order.paid.v1|" + event.orderId() + "|"
                + event.amount().stripTrailingZeros()
                                .toPlainString()
                + "|" + event.currency().toUpperCase(Locale.ROOT);

        String hash;
        try {
            byte[] digest = MessageDigest
                .getInstance("SHA-256")
                .digest(canonical.getBytes(StandardCharsets.UTF_8));
            hash = HexFormat.of().formatHex(digest);
        } catch (java.security.NoSuchAlgorithmException ex) {
            throw new IllegalStateException("SHA-256 missing", ex);
        }

        // Transaction interceptor ở bean KHÁC:
        // DB COMMIT xảy ra trước khi method này return.
        // Container ACK sau listener return thành công.
        service.apply(event, hash);
    }
}
```

**Ràng buộc cần nhớ:** `@Transactional` thường hoạt động qua Spring proxy. Nếu gọi phương thức `@Transactional` bằng `this.apply(...)` nội bộ trong cùng bean (self-invocation) hoặc sai transaction manager, transaction có thể không được áp dụng như mong muốn. Cần kiểm tra integration test bằng DB transaction thật.

### 13.4. Vì sao không thể coi Spring Rabbit transaction là XA với DB?

Spring AMQP có cơ chế giao dịch cho channel RabbitMQ và đồng bộ transaction với nguồn khác, nhưng **không tự tạo một distributed XA transaction mạnh** giữa RabbitMQ và mọi database/API. Spring documentation mô tả việc phối hợp với DB như **best-effort one-phase commit** trong một số cấu hình; vẫn có cửa sổ lỗi sau một bên commit.

Vì vậy kiến trúc trên chọn **DB transaction atomic cho marker + invoice + outbox**, rồi cho RabbitMQ **ACK sau listener thành công**. Nếu ACK mất, redelivery được xử lý an toàn nhờ idempotency.

### 13.5. Khi callback trả về một future bất đồng bộ

Ví dụ sai khi không cấu hình async contract:

```java
@RabbitListener(queues = "billing.order-paid.q")
public void consume(String json) {
    CompletableFuture.runAsync(
        () -> service.processBusiness(json));
    // Trả về NGAY: container có thể ACK trước DB commit.
}
```

Nếu thật sự dùng async-return types được Spring hỗ trợ, phải cấu hình đúng phiên bản, acknowledgement mode và exception propagation; không tự `fire-and-forget` rồi cho rằng message còn Unacked cho đến khi future hoàn tất.

## 14. Spring `AUTO`, `MANUAL`, retry và idempotency

### 14.1. Ba chế độ ACK khác nhau

| Chế độ | Ai ACK? | Lưu ý |
| --- | --- | --- |
| `AcknowledgeMode.AUTO` | Container khi listener thành công | Phù hợp với synchronous listener + transactional service |
| `AcknowledgeMode.MANUAL` | Code listener qua `Channel` và delivery tag | Phải ACK sau transaction đã hoàn tất |
| `AcknowledgeMode.NONE` | RabbitMQ auto-ack | Rủi ro mất event khi consumer crash trước business commit |

**Không nhầm `AUTO` ở Spring với `autoAck=true` ở RabbitMQ**. Đây là nhầm lẫn thường khiến người học chọn sai độ tin cậy.

### 14.2. Với manual ACK và Spring @Transactional

Nếu listener có `@Transactional` trực tiếp trên chính method và gọi `channel.basicAck` *bên trong method* trước khi transaction interceptor commit, ACK có thể xảy ra **trước DB commit**. Cách an toàn:

- Đặt nghiệp vụ transaction ở **service method khác bean**.
- Listener gọi service; service return **sau khi transaction commit**.
- Sau khi nhận kết quả, listener mới ACK tag qua cùng channel.

Hoặc dùng Spring container `AUTO` cho synchronous flow như mục 13. Không chỉ kiểm tra annotation rồi khẳng định “ACK đã xảy ra sau commit”.

### 14.3. Duplicate không nhất thiết là lỗi cần DLQ

Với event cùng ID, cùng payload/business effect đã commit:

```text
Received E-500 again
  → DB guard trả DUPLICATE
  → transaction kết thúc thành công
  → container ACK delivery
  → increment duplicate_seen_total
```

**Không NACK vô hạn** đối với duplicate hợp lệ, vì retry không thể khiến nó trở thành event mới.

### 14.4. Khi lỗi trước commit

Nếu SQL timeout, DB deadlock hoặc transient API failure trước khi effect commit:

- Để transaction rollback.
- Đừng ghi marker thành “done” ngoài transaction.
- Throw exception tới retry/advice/container.
- Áp retry có **budget và backoff**, rồi dead-letter/delayed retry khi exhausted.
- Không requeue nóng vô hạn nếu dependency outage.
- Với unknown DB commit result, **để lần giao sau đối chiếu unique marker**, không tạo một eventId mới.

## 15. Tác động bên ngoài DB: idempotency khó hơn nhiều

### 15.1. Một transaction DB không thể rollback HTTP payment đã thành công

```mermaid
sequenceDiagram
    participant C as Consumer
    participant DB as Local Database
    participant API as Payment Provider
    C->>DB: BEGIN
    C->>DB: INSERT processed E-500
    C->>API: Capture payment PAY-2009
    API-->>C: Payment committed OK
    C->>DB: INSERT invoice → SQL error
    C->>DB: ROLLBACK (marker mất)
    Note over API: Payment vẫn đã thu
    Note over C: Retry E-500 có thể gọi capture lần nữa
```

Đây là **dual-write problem**. Marker+invoice atomic **không** đồng nghĩa marker+payment provider atomic.

### 15.2. Dùng idempotency key tại API đích

Nếu payment provider hỗ trợ idempotency key:

```http
POST /payments/capture
Idempotency-Key: capture-PAY-2009
Content-Type: application/json

{"paymentId":"PAY-2009","amount":"125.00","currency":"USD"}
```

Khi timeout hoặc retry, gửi lại **cùng key cho cùng logical operation**. Provider có thể trả lại kết quả lần trước thay vì thu thêm.

Điều kiện:

- Đọc và kiểm tra **idempotency semantics, thời gian lưu key và conflict behavior** của provider cụ thể.
- Key nên đại diện cho **capture operation**, không tự động dùng global eventId nếu một event có nhiều side effects khác nhau.
- Không gửi payload khác với key cũ; thường provider sẽ từ chối hoặc cần điều tra.
- Nếu provider retention ngắn hơn khả năng replay, cần **reconciliation và bản ghi operation** của riêng ứng dụng.

### 15.3. Saga/operation state khi outcome UNKNOWN

Một mô hình:

```text
payment_operations:
  operation_id=CAPTURE-PAY-2009  (unique)
  status=PENDING | IN_PROGRESS | SUCCEEDED | FAILED | UNKNOWN
  provider_reference=...
  next_retry_at=...
  attempt_count=...

Consumer:
  - ghi operation intent vào DB (idempotent)
  - ACK sau khi intent commit nếu hợp đồng là "accepted for async work"
  - worker riêng thực hiện capture với stable key
  - nếu timeout → UNKNOWN, reconcile với provider
  - chỉ chuyển SUCCEEDED sau khi có kết quả đáng tin cậy
```

Cần lease/timeout/fencing khi có nhiều workers; không giữ một AMQP delivery Unacked nhiều giờ để đợi provider.

### 15.4. Transactional outbox cho sự kiện phát tiếp

Trong transaction tạo invoice, ghi một outbox row `InvoiceCreated`. Worker publisher đọc pending rows, publish tới RabbitMQ với `messageId=outbox_id`, chờ publisher confirm (và xử lý mandatory return), rồi đánh dấu sent.

```mermaid
flowchart LR
    Q["OrderPaid queue"] --> C["Billing consumer"]
    C --> TX["DB transaction<br/>processed + invoice + outbox"]
    TX --> ACK["ACK input delivery"]
    TX --> PUB["Outbox relay"]
    PUB -->|"publish confirmed"| EX["invoice.events exchange"]
    EX --> OTHER["Downstream queues"]
```

Nếu confirm thất lạc, relay có thể gửi bản copy `InvoiceCreated` lần nữa. **Consumer phía sau cũng phải idempotent** dựa trên stable `outbox_id/eventId`.

Đừng publish sự kiện xuống broker **trong DB transaction** rồi coi hai commits là atomic. Outbox là cách chọn **at-least-once publish + idempotent consumers**, không phải lời hứa exactly-once transport.

### 15.5. Email/notification có “exactly once” không?

Nhiều email providers không cung cấp idempotency semantics mạnh cho mọi API. Có thể áp:

- Unique `notification_operation_id` ở ứng dụng.
- Notification outbox và trạng thái gửi.
- Provider message ID, dedupe key hoặc read-back API nếu được hỗ trợ.
- Chấp nhận và công bố **at-least-once sends** nếu không thể xác nhận outcome từ provider.
- Reconciliation/manual escalation cho email giao dịch pháp lý/quan trọng.

**Không khẳng định “đã có processed_events thì gửi email đúng một lần”** nếu email được gửi ngoài DB transaction.

## 16. Idempotency và thứ tự xử lý là hai bất biến khác nhau

### 16.1. Duplicate event khác out-of-order event

```text
Order state hiện tại: version=3

Nhận lại event version=3, eventId cũ:
  DUPLICATE → no-op

Nhận event version=2 (chưa từng xử lý trong consumer này):
  STALE / OUT-OF-ORDER → cần chính sách rõ

Nhận event version=5 khi version=3:
  GAP (thiếu version=4) → defer/alert/reconcile
```

**Cùng eventId** nghĩa là xử lý lại **cùng logical event**. **Version cũ** có thể là event hợp lệ bị giao trễ, không phải duplicate; không được đơn giản “bỏ qua mọi version ≤ current” nếu nghiệp vụ cần audit hoặc side effects khác.

### 16.2. Version guard nguyên tử

Với một projection mà `last_version` tăng liền kề cho mỗi event:

```sql
UPDATE order_projection
SET
    status = :next_status,
    last_version = :incoming_version
WHERE
    order_id = :order_id
    AND last_version = :incoming_version - 1;
```

Nếu affected rows:

- **1**: version kế tiếp được áp dụng.
- **0**: phải phân biệt missing event, stale, duplicate hoặc entity chưa tạo.
- Không được tự “ACK thành công” khi trạng thái không thể xác minh.

### 16.3. Durable inbox cho events tới không đúng thứ tự

```text
Database state lastVersion=3
Nhận v5:
  lưu event vào pending_inbox(orderId,version=5)
  commit inbox → ACK delivery

Nhận v4:
  apply v4 → state lastVersion=4
  tìm pending v5
  apply v5 → state lastVersion=5
```

Với durable inbox, ACK mang nghĩa **đã ghi nhận công việc bền vững**, không nhất thiết business effect cuối cùng đã thực thi ngay. SLO phải đo từ event created đến **final business commit**, không dừng ở inbox commit.

### 16.4. Priority và competing consumers làm vấn đề nặng hơn

- Nhiều consumers có thể commit v2 trước v1.
- Message priority có thể khiến event “mới” được deliver trước event “cũ”.
- Requeue hoặc retry queue có thể đẩy một event đến muộn.
- Single Active Consumer giảm số active subscribers nhưng **không tự serialize** các task nếu listener delegate song song.
- Quorum queue tăng độ bền message, **không tạo exactly-once business state**.

Nếu cần strict ordering per `orderId`, dùng ordered lane/partition, synchronous processing hoặc version guard + durable inbox. Idempotency chỉ xử lý **lặp cùng event**.

## 17. Broker settings, consumer flow control và hiệu quả của dedupe

### 17.1. Prefetch và số consumer

Một consumer với `prefetch=1` chỉ giữ một delivery Unacked; nhiều consumer/replicas vẫn có thể đồng thời nhận **copies của cùng logical event** hoặc các events khác nhau.

```text
2 replicas × 4 consumers/replica × prefetch 10
≈ 80 Unacked deliveries tiềm năng trên cả deployment.
```

Trong số đó có thể tồn tại hai copies cùng `eventId`. **Chỉ database constraint xuyên tất cả replicas** mới đảm bảo unique business effect.

### 17.2. Quorum queue và publisher confirms

Quorum queue replicate message theo consensus, giúp bảo vệ độ bền khi đủ majority. Publisher confirms cho biết broker đã chấp nhận publish theo semantics queue; consumer ACK chỉ nói broker được phép bỏ delivery sau khi application xử lý.

Chúng **không đồng nghĩa business exactly-once**:

- Confirm timeout → producer có thể republish duplicate.
- Consumer ACK timeout/loss → broker có thể redeliver.
- Quorum leader failover → unacked deliveries cần recovery.
- Nếu caller dùng AMQP autoAck=true, message có thể mất business effect sau crash dù queue là quorum.

### 17.3. Retry và DLX

Nếu consumer gặp lỗi:

| Trường hợp | Nên làm gì? | Liên quan lũy đẳng |
| --- | --- | --- |
| Database transient trước commit | Rollback, retry có giới hạn/backoff | EventId vẫn giữ nguyên |
| Database commit không rõ | Không sinh ID mới, retry/reconcile | Unique marker phân xử |
| Duplicate hợp lệ | Return success, ACK | Không retry nóng |
| Same eventId khác payload | Contract violation, alert/DLQ | Không ACK như duplicate bình thường |
| Permanent invalid schema | Reject không requeue → DLQ nếu configured | Không ghi processed=true khi chưa có effect |
| Provider timeout sau side effect | Reconcile/idempotency key | Không nhân side effect |
| DLQ replay sau 30 ngày | Giữ logical event ID | Dedupe retention phải đủ |
| Retry queue TTL quay lại main | Xử lý cùng event ID, tăng attempt metadata | Không reset idempotency |

**DLX không tự bảo đảm tồn tại một DLQ.** Cần topology exchange, binding và queue đích đúng. `basicNack(tag,false,false)` khi không có DLX phù hợp có thể làm message bị discard.

### 17.4. “Xử lý một lần” có thể đồng nghĩa nhiều delivery nhưng một effect

Một hệ thống theo at-least-once delivery có thể có:

```text
physical deliveries  = 5
same logical event ID = E-500
handler invocations   = 5
DB invoice inserts    = 1
outbox entries        = 1
consumer ACKs         = 5
```

Đây có thể là **hành vi đúng và đáng mong muốn**. Không cố ép `handlerInvocations=1` bằng cách tắt retry/redelivery; hãy làm **business effect count=1** cho một logical event, đồng thời quan sát lý do duplicate deliveries để tối ưu tải.


## 18. Phép thử tính lũy đẳng phải kiểm tra **bất biến business**

### 18.1. Từ yêu cầu sản phẩm tới invariant đo được

Với hợp đồng một invoice trên mỗi paid order:

```text
INVARIANT A:
  count(invoices where order_id='ORD-1001') <= 1

INVARIANT B:
  count(processed_events where
        consumer_name='billing.invoice.v1'
        and event_id='E-500') <= 1

INVARIANT C:
  Invoice exists AND processed marker exists
  phải cùng commit hoặc cùng rollback.

INVARIANT D:
  Nếu input E-500 được giao lại 10 lần,
  invoice amount / status không bị áp lại sai.

INVARIANT E:
  Một event có eventId giống nhưng business fields khác
  phải được phát hiện như contract violation.
```

Chỉ test `consumer ACK count` hoặc “không thấy exception” không chứng minh những invariant trên. **Database state mới là phép đo chính**.

### 18.2. Ma trận lỗi theo crash window

| Inject lỗi | Điều phải kiểm chứng | Dấu hiệu thất bại |
| --- | --- | --- |
| Kill consumer trước BEGIN | Message được giao lại, ghi invoice một lần | Message mất hoặc không có invoice sau recovery |
| Kill sau insert marker nhưng trước commit | Marker và invoice rollback cùng nhau | Marker “done” còn nhưng invoice không có |
| Kill sau insert invoice trước commit | Không còn orphan invoice khi rollback | Invoice xuất hiện mà không có marker |
| Kill sau commit trước ACK | Redelivery là duplicate hợp lệ | Invoice/outbox bị ghi thêm |
| Lost/UNKNOWN publisher confirm | Producer resend cùng eventId | Consumer tạo nhiều invoices |
| Publish hai copies giống nhau | Dedupe áp dụng dù `redelivered=false` | Bản thứ hai tạo effect mới |
| Hai consumers đồng thời nhận duplicate | Unique constraint phân xử atomic | Cả hai insert thành công |
| Một copy cùng ID nhưng amount khác | Được phát hiện conflict | Bản sai bị ACK như duplicate |
| DB transaction deadlock | Rollback, retry theo budget | Marker tồn tại mà effect chưa commit |
| DLQ replay sau nhiều ngày | Idempotent, không side effect lần nữa | Dedupe TTL quá ngắn |
| Quorum failover khi unacked | Có redelivery, không duplicate effect | Invoice nhân đôi |
| Consumer callback mất ACK | Channel recovery, no-op duplicate | ACK/tag sai channel |
| Crash sau local API side effect | Dedupe/reconcile ở provider | Payment bị capture hai lần |
| Retry event version=5 trước version=4 | Business version guard | Projection version vượt hoặc đảo |
| Remove message from DLQ and republish với ID mới | Test phải thất bại theo policy | Replay phá danh tính logical event |

### 18.3. Test không được nhầm “event mới” với duplicate

Nếu event cùng orderId nhưng **eventId mới** và business meaning khác, việc từ chối bởi unique invoice key có thể đúng nhưng phải ghi rõ là **business conflict**, không tính vào `duplicate_total`.

Phân loại outcome tối thiểu:

```text
APPLIED_NEW
DUPLICATE_SAME_EVENT
CONTRACT_CONFLICT_SAME_ID
BUSINESS_CONFLICT_NEW_ID
STALE_VERSION
MISSING_VERSION
TRANSIENT_FAILURE
PERMANENT_FAILURE
DEAD_LETTERED
UNKNOWN_COMMIT_RESULT
```

Outcome riêng giúp vận hành phân biệt “lũy đẳng hoạt động” với “mọi lỗi bị bỏ qua”.

## 19. Lab kiểm chứng từ RabbitMQ tới PostgreSQL

Lab dùng **vhost, queue và database riêng**. Không xóa hoặc replay message production.

### 19.1. Chuẩn bị

1. Provision PostgreSQL schema mục 9 trong **database lab**.
2. Provision exchange/queue `billing.order-paid.q` cùng DLX/DLQ trong **RabbitMQ vhost lab**.
3. Start một instance consumer Java hoặc Spring (đã cấu hình DataSource và quyền broker).
4. Publish một `OrderPaid` có ID cố định và body hợp lệ.
5. Publish lại cùng bản, sau đó dùng **hai consumers** hoặc hai replicas để kiểm tra concurrent handling.
6. Kiểm tra database bằng SQL bên dưới.

Tài khoản runtime consumer chỉ cần quyền phù hợp để consume; provisioning schema/queue là quyền khác. **Không hardcode passwords/token** vào source code hoặc article exercises.

### 19.2. Truy vấn sau lần nhận đầu và lần nhận trùng

```sql
SELECT
    consumer_name,
    event_id,
    order_id,
    payload_hash,
    processed_at
FROM processed_events
WHERE event_id =
    '7de4abf0-b26a-4f18-9ad3-c1e497318970'::uuid;

SELECT
    invoice_id,
    order_id,
    amount,
    currency,
    status
FROM invoices
WHERE order_id = 'ORD-1001';

SELECT
    outbox_id,
    aggregate_id,
    event_type,
    published_at
FROM outbox_events
WHERE aggregate_id = 'ORD-1001';
```

**Kỳ vọng với một logical event được giao 2–10 lần:**

- Một marker cho `billing.invoice.v1` + eventId.
- Một invoice cho orderId.
- Một outbox intent cho `InvoiceCreated` do event này phát sinh.
- Không có event nào bị ACK trước commit trong đường xử lý thành công.
- Các delivery duplicate hợp lệ đều được ACK **sau khi xác nhận marker và business identity**.

### 19.3. Inject crash sau commit trước ACK

Trong **test build**, thêm một hook ngay sau khi `processInDb(...)` return nhưng trước `basicAck(...)`:

```java
// CHỈ trong môi trường lab, không deploy production:
Outcome outcome = processInDb(dataSource, event);

if (testHookCrashAfterCommit) {
    // Simulate process termination before ACK.
    Runtime.getRuntime().halt(77);
}

consumerChannel.basicAck(tag, false);
```

Khi consumer restart:

```text
RabbitMQ redeliver E-500
DB processed_events đã có E-500
Processor trả DUPLICATE_SAME_EVENT
Không chèn invoice/outbox mới
ACK delivery được giao lại
```

**Không thực thi `halt` trên service production.** Có thể thay bằng cách kiểm soát lifecycle của test container hoặc kill process trong hạ tầng thử nghiệm, có guard rails để không ảnh hưởng hệ thống khác.

### 19.4. Inject rollback trước commit

Tạo một lỗi có kiểm soát trong test ngay sau khi chèn marker và trước khi tạo invoice/commit:

```java
// Test-only, trong cùng DB transaction:
insertProcessedMarker(...);
throw new RuntimeException("Simulated before-commit failure");
// DB transaction phải rollback marker.
```

Sau đó kiểm tra marker **không tồn tại**. Nếu marker vẫn còn, code đã dùng nhiều transactions hoặc auto-commit sai, và có nguy cơ “đã xử lý giả” khiến message bị bỏ qua vĩnh viễn.

### 19.5. Test concurrent duplicate thật

Dùng hai consumer instances trên cùng queue lab, phát nhiều physical copies cùng eventId. Bằng unique constraints:

- Tối đa một transaction tạo marker.
- Tối đa một invoice.
- Tối đa một outbox event.
- Các consumer còn lại nhận diện duplicate và ACK.

Lặp ít nhất vài chục lần với các mức concurrency khác nhau. Không dùng race output ngẫu nhiên làm duy nhất bằng chứng; **assert constraints và DB state** sau mỗi run.

## 20. Runbook khi người vận hành gặp duplicate hoặc lệch trạng thái

### 20.1. Message bị xử lý lại nhiều lần

1. Kiểm tra `eventId` có ổn định xuyên producer retries không.
2. Đối chiếu `messageId`, `redelivered`, publisher attempt và broker consumer logs.
3. Kiểm tra nguồn: publisher confirmed UNKNOWN, consumer channel reconnect, retry queue, DLQ replay hoặc upstream duplicate.
4. Đọc `processed_events` trong DB cùng phạm vi consumer.
5. Nếu marker có nhưng effect thiếu, điều tra transaction boundary hoặc migration; **không xóa marker mù quáng**.
6. Nếu effect trùng, dừng nguồn side effect (đặc biệt payment), xác định business operation ID và reconcile.
7. Sửa application guard và tái chạy integration tests trước khi replay.

### 20.2. Trường hợp “marker có, invoice không có”

Trong mô hình một DB transaction đúng, điều này **không thể là outcome bền của riêng transaction thành công**. Nghi ngờ:

- Marker và invoice được ghi ở hai transactions khác nhau.
- Handler catch exception nhưng commit marker.
- Có thao tác thủ công sửa/xóa invoice sau đó.
- Schema/backup/restore khác thời điểm.
- Logic event “processed” khác nghĩa so với việc invoice đã hoàn thành.
- Replication lag hoặc đọc từ read replica chưa đồng bộ.

Không tự động xóa marker và replay ngay; xác định **source of truth, dấu vết audit và business compensation**.

### 20.3. Trường hợp “invoice có, marker không có”

Nguyên nhân thường thấy:

- Invoice được tạo trước rồi marker ghi ở transaction khác.
- Code bỏ qua exception khi chèn marker.
- Operator xóa markers để chạy backfill.
- Restore chỉ một phần database.

Rủi ro: replay sẽ cố tạo invoice lần nữa; unique `order_id` có thể chặn nhưng event vẫn kẹt retry. Cần reconcile invoice/eventId, ghi sửa marker **trong transaction có kiểm soát** và audit thay đổi.

### 20.4. Khi DLQ cần replay

Một quy trình an toàn:

1. Định danh queue nguồn, error reason, retry count và event ID.
2. Phân loại lỗi permanent/transient/contract conflict.
3. Khắc phục dependency/code/data trước khi replay.
4. Preserve event ID, business operation ID và payload contract; ghi replay batch/attempt ID riêng.
5. Kiểm tra `processed_events` và business state trước khi phát lại.
6. Giới hạn tốc độ replay, tránh overload hoặc thay đổi thứ tự per aggregate.
7. Dùng publisher confirms và mandatory returns; không ACK/xóa DLQ trước khi bảo đảm bản replay được nhận theo hợp đồng.
8. Đối soát sau replay: applied mới, duplicates, contract conflicts, DLQ residual, business SLO.

**Không dùng replay làm biện pháp sửa tất cả lỗi nghiệp vụ:** Event thiếu/bị đảo thứ tự có thể đòi sửa dữ liệu nguồn và thực hiện reconciliation trước.

## 21. Monitoring và audit đúng phạm vi business effect

### 21.1. Broker metrics không đủ

RabbitMQ Management/Prometheus có thể cung cấp:

- `messages_ready` và `messages_unacknowledged`.
- Delivery, ACK, redelivery và requeue rates.
- Publisher confirms và returns.
- Queue depth, consumer count và consumer capacity.
- Quorum/cluster health, memory/disk alarms.
- DLX/DLQ backlog nếu queue được monitoring.

Những số đo này **không biết invoice đã tạo đúng một lần hay payment bị capture hai lần**. Cần metrics ở application/database.

### 21.2. Metrics gợi ý ở consumer

| Metric | Ý nghĩa | Cảnh báo |
| --- | --- | --- |
| `business_event_applied_total` | Event mới thật sự commit | Giảm bất thường khi incoming giữ nguyên |
| `business_event_duplicate_total` | Cùng eventId và payload đã xử lý | Spike khi publisher reconnect/DLQ replay |
| `business_event_conflict_total` | ID trùng nhưng payload khác hoặc business conflict | **Phải điều tra ngay** |
| `business_inbox_rollback_total` | Transaction không hoàn tất | DB outage / migration |
| `business_effect_double_apply_total` | Vi phạm invariant nếu phát hiện | Severity cao |
| `invoice_unique_conflict_total` | Unique order ID chặn conflict | Phân biệt duplicate với producer bug |
| `consumer_ack_after_commit_total` | Đường ACK khi DB đã commit | Correlate broker ACK events |
| `business_commit_latency_p99` | Thời gian tạo effect | SLA nghiệp vụ |
| `duplicate_check_latency_p99` | Chi phí guard | Unique hot spots/DB contention |
| `outbox_pending_age_seconds` | Outbox chưa publish | Relay/confirm problems |
| `external_unknown_outcome_total` | HTTP timeout nhưng side effect chưa rõ | Reconciliation cần chạy |
| `replay_batch_duplicate_ratio` | Tỷ lệ duplicate trong DLQ replay | Retention và nguồn replay |
| `idempotency_marker_retention_days` | Thời gian giữ markers | Có đủ duplicate horizon không? |

Đây là **tên metric do bài đề xuất**, không tự xuất hiện trong RabbitMQ exporter hoặc Spring actuator. Dữ liệu monitor phải giới hạn cardinality: không gắn `eventId` hoặc `orderId` làm label Prometheus cho mỗi event, vì sẽ tăng cardinality vô hạn.

### 21.3. Log structured có thể đối soát nhưng không lộ dữ liệu nhạy cảm

```text
eventId=7de4abf0-b26a-4f18-9ad3-c1e497318970
eventType=order.paid.v1
consumer=billing.invoice.v1
orderRefHash=sha256:...
brokerRedelivered=true
deliveryTag=17
transactionOutcome=COMMITTED_DUPLICATE
invoiceCountForOrder=1
outboxIntentCount=1
processingMs=42
```

`deliveryTag` chỉ có phạm vi channel, không dùng làm eventId. Với payload/payment, hạn chế thông tin cá nhân, số tài khoản, token hoặc secrets trong logs/DLQ. Giữ audit theo quyền truy cập, retention và quy định của tổ chức.

### 21.4. Cảnh báo nghiệp vụ quan trọng hơn ACK rate đẹp

Một dashboard `ACK/s=1000` có thể che việc handler đã ACK sớm và không tạo invoice. Hãy đối chiếu:

```text
Source event count (logical, unique)
  ↕
RabbitMQ routed/delivered count (physical copies)
  ↕
Processed marker count (per consumer)
  ↕
Invoice/balance/operation count (business effects)
  ↕
Outbox / downstream completion count
```

Sự khác biệt giữa **physical deliveries** và **logical events** là bình thường khi có duplicates. Sự khác biệt giữa **logical business events đã được chấp nhận** và **business effects cuối cùng** phải được giải thích bởi trạng thái pending/error/compensation rõ ràng.

## 22. Những anti-pattern cần tránh

| Anti-pattern | Hậu quả | Nguyên tắc thay thế |
| --- | --- | --- |
| “RabbitMQ đã confirm nên sẽ không trùng” | Publisher confirm mất vẫn có duplicate resend | Stable eventId, idempotent consumer |
| “Manual ACK đảm bảo exactly-once” | Crash sau commit trước ACK tạo redelivery | Commit + idempotency + ACK |
| “Chỉ dedupe khi redelivered=true” | Duplicate physical publishes đều có thể false | Check identity cho mọi delivery |
| “Dùng deliveryTag làm message ID” | Tag đổi khi reconnect/channel | Event ID từ domain |
| “Một orderId = một eventId” | Không xử lý được nhiều events/order | EventId và aggregateVersion |
| “SELECT trước rồi INSERT” | Race giữa 2 consumers | Unique constraint + atomic insert |
| “Marker commit trước effect” | Event bị bỏ qua dù effect chưa xảy ra | Cùng transaction |
| “Effect commit trước marker riêng” | Retry tạo effect trùng | Cùng transaction |
| “Redis TTL một giờ bảo vệ replay một năm” | Key hết hạn, duplicate phát sinh | Durable uniqueness/retention |
| “Duplicate = NACK requeue” | Hot loop không bao giờ thành event mới | ACK duplicate hợp lệ |
| “Unique invoice violation luôn là success” | Che amount conflict hoặc producer lỗi | Business compare và alert |
| “ACK trong @Transactional listener trước return” | ACK có thể trước DB commit | Transaction service riêng rồi ACK |
| “Spring AUTO là AMQP autoAck” | Có thể chọn sai acknowledgement | Hiểu container semantics |
| “Gọi HTTP payment trong DB tx là atomic” | HTTP side effect không rollback | Idempotency key + saga/outbox |
| “Outbox tự tạo exactly-once publish” | Relay resend khi confirm UNKNOWN | Downstream idempotent |
| “Quorum queue đảm bảo một lần” | Replication không ngăn redelivery | Dedupe effect |
| “Xóa processed_events để replay” | Khả năng double business effect | Audit/reconciliation/retention policy |
| “Đổi eventId khi replay DLQ” | Mất dedupe history | Giữ logical ID, attempt ID riêng |
| “Dùng cùng consumer_name cho mọi service” | Một service có thể chặn service khác | Key scope theo consumer/effect |
| “Cùng ID thì bỏ qua dù payload khác” | Che corruption/contract bug | Payload hash/business verification |
| “Bật nhiều consumers thì synchronized đủ” | Khóa chỉ trong một JVM | DB constraint xuyên replicas |
| “Retry SQL transaction đã rollback-only” | Lỗi lặp dù dependency khỏe | New transaction per attempt |
| “Chỉ kiểm tra ACK rate” | Không phát hiện invoice duplicate/missing | Business invariants và reconciliation |

## 23. Bài tập tự kiểm tra và đáp án

**Câu 1.** Billing đã commit invoice rồi crash trước ACK. RabbitMQ có thể giao lại event không?

**Đáp án:** Có. Delivery còn Unacked có thể requeue khi channel/connection đóng. Consumer phải phát hiện duplicate và ACK bản giao lại.

**Câu 2.** Publisher publish event `E-1`, broker nhận nhưng confirm mất. Publisher publish lại `E-1`. Cờ `redelivered` của hai copies có thể đều false không?

**Đáp án:** Có. Mỗi physical copy có thể được broker deliver lần đầu. Không dedupe chỉ dựa vào cờ này.

**Câu 3.** Vì sao `deliveryTag` không dùng làm dedupe key?

**Đáp án:** Tag chỉ có phạm vi channel nhận, không phải danh tính domain; thay đổi khi message được giao qua channel khác.

**Câu 4.** Handler cộng `balance=balance+100` khi nhận `E-1`. Nếu E-1 đến ba lần, điều gì xảy ra nếu không có guard?

**Đáp án:** Balance có thể tăng 300 thay vì 100. Cần eventId/unique marker trong transaction cập nhật balance.

**Câu 5.** Cùng một `OrderPaid E-1` được Billing và Loyalty xử lý. Nên lưu dedupe key thế nào?

**Đáp án:** Theo `(consumer_name, event_id)` để hai business consumers có thể áp effect độc lập.

**Câu 6.** Hai consumers cùng `SELECT exists(E-1)=false`. Điều gì xảy ra nếu cả hai ghi side effect?

**Đáp án:** Race check-then-act; có thể double apply. Dùng unique constraint và transaction atomic.

**Câu 7.** Marker đã commit trong transaction A; invoice ghi transaction B và thất bại. Event replay có thể bị chặn sai không?

**Đáp án:** Có. Marker giả chỉ “done” trong khi invoice chưa tạo. Hai writes phải cùng transaction nếu cùng DB.

**Câu 8.** Sau `INSERT processed_events ON CONFLICT DO NOTHING` trả 0, có thể ACK ngay mà không kiểm tra gì trong mọi hệ thống không?

**Đáp án:** Không. Với contract nghiêm ngặt cần xác minh stored order/payload hash để không che event ID tái sử dụng sai.

**Câu 9.** Cùng eventId nhưng orderId khác, được xem là duplicate hợp lệ không?

**Đáp án:** Không. Đây là contract violation, cần cảnh báo/DLQ hoặc reconciliation.

**Câu 10.** `invoices(order_id) UNIQUE` có thể bảo vệ nếu producer phát hai event IDs khác nhau cho cùng logical order không?

**Đáp án:** Có thể chặn tạo invoice thứ hai, nhưng phải phân loại liệu đó là duplicate ở tầng business hay một event hợp lệ khác; không tự ACK mọi conflict.

**Câu 11.** Vì sao `@Transactional` trên listener có manual ACK ở giữa method chưa chắc an toàn?

**Đáp án:** Transaction interceptor có thể commit **sau khi method trả về**, còn code đã ACK từ bên trong. Đặt transaction ở service khác bean rồi ACK khi service return thành công.

**Câu 12.** Spring `AcknowledgeMode.AUTO` có giống RabbitMQ `autoAck=true` không?

**Đáp án:** Không. Spring AUTO thường ACK khi synchronous listener hoàn tất; broker autoAck xác nhận ngay khi delivery.

**Câu 13.** Nếu DB commit thành công rồi consumer ACK bị mất, có nên xóa marker cho phép xử lý lại không?

**Đáp án:** Không. Giữ marker, duplicate no-op rồi ACK bản mới, trừ khi có quy trình correction/audit đặc biệt.

**Câu 14.** Transaction DB có rollback payment capture đã được HTTP provider xử lý không?

**Đáp án:** Không. Dùng provider idempotency key, reconciliation hoặc workflow/saga.

**Câu 15.** Tại sao dùng `eventId` trực tiếp làm HTTP idempotency key đôi khi chưa đủ?

**Đáp án:** Một event có thể dẫn đến nhiều operations; key nên scope theo **business operation** như payment capture, refund hoặc notification.

**Câu 16.** Outbox worker nhận UNKNOWN publisher confirm. Có thể gửi lại outbox row không?

**Đáp án:** Có thể phải resend cùng stable outbox ID; consumer phía sau idempotent để xử lý duplicate copies.

**Câu 17.** Event v5 tới khi projection đang ở version 3. Idempotency theo eventId đủ để áp dụng v5 không?

**Đáp án:** Không. Đây là version gap; cần v4, durable pending inbox hoặc reconciliation trước khi apply v5.

**Câu 18.** Nếu `processed_events` được purge sau 7 ngày nhưng DLQ replay sau 90 ngày, rủi ro?

**Đáp án:** Event cũ không còn dedupe marker và có thể tạo lại effect, trừ khi business unique constraints/archived history vẫn bảo vệ.

**Câu 19.** Một event được local retry 4 lần trong cùng delivery, điều gì xảy ra với delivery tag?

**Đáp án:** Giữ nguyên, trừ khi broker thực sự redeliver qua cơ chế khác. Local attempts vẫn có thể tạo side effects nếu không idempotent.

**Câu 20.** Quorum queue có đảm bảo không có duplicate effect sau leader failover không?

**Đáp án:** Không. Quorum tăng độ bền/availability khi có majority, nhưng unacked deliveries vẫn có thể redeliver.

**Câu 21.** Hai replicas dùng cùng `synchronized(eventId)` trong JVM. Có đủ tránh race không?

**Đáp án:** Không. Locks JVM không trải qua replicas; DB unique constraint hoặc distributed mechanism thật sự được kiểm chứng mới bảo vệ.

**Câu 22.** Một duplicate hợp lệ đã được DB xử lý hoàn tất. Consumer nên NACK requeue hay ACK?

**Đáp án:** **ACK** sau khi xác minh kết quả cũ; NACK requeue làm lặp vô ích.

**Câu 23.** Khi DB báo unique invoice conflict cho eventId mới, có nên phân loại nó vào `duplicate_total` không?

**Đáp án:** Không tự động. Cần đọc business state, đối chiếu event và amount; có thể là conflict cần điều tra.

**Câu 24.** Nếu listener launch `CompletableFuture` rồi return ngay trong Spring AUTO, điều gì có thể xảy ra?

**Đáp án:** Container có thể ACK trước khi async DB commit, nếu chưa dùng contract async return đúng phiên bản.

**Câu 25.** Thiết kế idempotency tốt phải kiểm thử điều gì ngoài số ACK?

**Đáp án:** Invariant về số invoice/balance/payment, atomic marker+effect, payload conflict, concurrent duplicate, crash after commit before ACK, DLQ replay và downstream side effects.

## 24. Checklist triển khai production

- **Đã xác định logical event identity** ổn định từ producer/outbox?
- **Đã định nghĩa scope consumer/effect** cho dedupe key, tránh một service chặn service khác?
- **Đã kiểm tra `messageId` thực sự do producer tạo ổn định**, không tự assume broker cấp?
- **Có unique constraint/database guard** xuyên nhiều consumers/replicas?
- **Marker và DB business effect cùng một transaction**, rollback/commit đồng nhất?
- **Consumer ACK sau DB commit**, không ACK trước hoặc trong transaction còn có thể rollback?
- **Spring AUTO/MANUAL được cấu hình đúng**, không nhầm với broker autoAck?
- **Có phương án xử lý UNKNOWN commit result** và redelivery, không sinh eventId mới?
- **Duplicate hợp lệ được ACK như success**, không hot requeue?
- **Có phát hiện eventId reused với payload/business data khác**, không nuốt contract violation?
- **Có business uniqueness guard** (invoice/order/payment IDs) ngoài event-level dedupe?
- **Có stable idempotency key cho external API**, provider retention và reconciliation?
- **Nếu có publish downstream**, dùng outbox/relay có confirm, downstream idempotent?
- **Đã tách idempotency với ordering**, có version guard hoặc ordered lane per key khi cần?
- **Có retry budget/backoff/DLQ**, không dùng NACK requeue vô hạn?
- **Có DLX/DLQ provisioned và tested** trước khi reject không requeue?
- **Có prefetch/concurrency hữu hạn** và tránh unbounded executor?
- **Đã kiểm thử các crash windows**, đặc biệt after COMMIT before ACK?
- **Đã thử duplicate publisher copies với redelivered=false** và concurrent deliveries?
- **Đã kiểm thử failover/reconnect và DLQ replay lịch sử**, không chỉ test happy path?
- **Dedupe retention ≥ replay/DR horizon**, có archive/backfill/audit plan?
- **Có metrics APPLIED/DUPLICATE/CONFLICT**, business commit latency và invariants?
- **Có reconciliation runbook** khi marker/business state khác nhau?
- **Log không chứa secrets/PII**, quản lý quyền vhost và DB least privilege?
- **Có rollback plan cho thay đổi consumer_name/schema/uniqueness rules**, không tự xóa markers?

## 25. Tổng kết

**Tính lũy đẳng không có nghĩa message chỉ được giao một lần. Nó có nghĩa cùng một sự kiện nghiệp vụ được xử lý lại vẫn không tạo thêm tác dụng phụ sai.**

Năm nguyên tắc trung tâm:

1. **Chấp nhận at-least-once và khả năng duplicate:** Publisher confirm thất lạc có thể tạo hai copies; consumer ACK thất lạc có thể tạo redelivery. `redelivered=false` không phải bằng chứng một business event chỉ xuất hiện một lần.
2. **Dùng stable eventId và business operation ID:** Không dùng deliveryTag, timestamp hoặc correlationId một cách mù quáng; scope dedupe theo consumer/business effect.
3. **Bảo vệ bằng database transaction + unique constraint:** Marker, invoice và outbox phải commit/rollback cùng nhau. **ACK chỉ sau COMMIT**; khi nhận duplicate hợp lệ, no-op và ACK.
4. **Tác động ngoài DB cần cơ chế riêng:** HTTP payments/email không rollback cùng transaction DB; phải có provider idempotency key, reconciliation, saga/durable job hoặc compensating process.
5. **Idempotency khác ordering và durability:** Quorum queues, publisher confirms, retry/DLQ, prefetch hay Single Active Consumer không thay thế việc kiểm tra business version, uniqueness và crash windows.

Bất biến cần nhớ:

\[
\text{Nhiều physical deliveries của cùng event}
\;\Longrightarrow\;
\text{Tối đa một business effect hợp lệ theo contract.}
\]

**Câu hỏi cuối:** *Nếu cùng một `OrderPaid` được publish hai bản, xử lý đồng thời bởi hai pods, database commit xong nhưng ACK thất lạc, rồi DLQ được replay sáu tháng sau, hệ thống có chứng minh chỉ tạo một invoice và không gọi capture payment lần nữa không?* Nếu chưa, cơ chế lũy đẳng vẫn chưa hoàn chỉnh.

### Tài liệu tham khảo chính thức

- [RabbitMQ — Reliability Guide: Duplicate Messages and Idempotent Consumers](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Consumers and Consumer Cancellation](https://www.rabbitmq.com/docs/consumers)
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch)
- [RabbitMQ — Publisher Guide: Routing and Mandatory Returns](https://www.rabbitmq.com/docs/publishers)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Negative Acknowledgements](https://www.rabbitmq.com/docs/nack)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [Spring AMQP — Transactions](https://docs.spring.io/spring-amqp/reference/amqp/transactions.html)
- [Spring AMQP — Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html)
- [Spring AMQP — Resilience and Error Recovery](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html)
- [Spring AMQP — Asynchronous Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html)
- [PostgreSQL — INSERT / ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html)
- [PostgreSQL — Transaction Isolation and Unique Constraints](https://www.postgresql.org/docs/current/transaction-iso.html)
