# Sự kiện đến muộn, đến sai thứ tự và thay đổi trạng thái

Trong một hệ thống phân tán, `OrderPaid` có thể được consumer nhìn thấy **trước** `OrderCreated`; `ShipmentDelivered` có thể đến sau một lần replay của `ShipmentInTransit`; hoặc một sự kiện hoàn tiền cũ được gửi lại sau khi đơn đã có kết quả mới. Khi consumer cập nhật trạng thái chỉ theo nguyên tắc “sự kiện nào đến sau thì ghi đè”, một projection có thể quay ngược, kích hoạt lại quy trình đã kết thúc hoặc tạo side effect trái nghiệp vụ.

**Sự kiện đến muộn, đến sai thứ tự và thay đổi trạng thái** là bài toán xác định **tính hợp lệ của một sự kiện đối với phiên bản và trạng thái hiện tại**, không đơn thuần là sắp xếp JSON records theo một timestamp. Một integration test đúng phải tạo ra những thứ tự nhận khác nhau, kiểm cả đường commit database và tiến độ consumer, rồi xác nhận rằng trạng thái cuối và các side effect thỏa invariant của nghiệp vụ.

Bài thuộc chương **Nhất quán phân tán** trong học phần `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`. Phạm vi học phần là kiểm thử tích hợp tương tác thật giữa API, service, database, messaging và phụ thuộc ngoài bằng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu trong CI. Ví dụ xuyên suốt dùng Java, Spring Boot, Kafka và PostgreSQL; các nguyên tắc áp dụng tương tự cho RabbitMQ, CDC, HTTP callbacks hoặc Redis Streams, nhưng hành vi delivery/ordering cụ thể phải được kiểm với từng transport.

**Kết quả học tập:** sau bài này, người học có thể:

- Phân biệt thời điểm sự kiện xảy ra, được ghi bền vững, được publish và được consumer áp dụng.
- Chỉ ra giới hạn của ordering trong Kafka partition/consumer group, retry topic, DLQ và các service khác nhau.
- Thiết kế event envelope có `eventId`, `aggregateId`, `aggregateVersion` và `occurredAt` với semantics rõ ràng.
- Định nghĩa state machine có transition hợp lệ, rule khi nhận stale event, duplicate và version gap.
- Dùng PostgreSQL unique constraints, inbox, conditional update/optimistic locking và transaction để bảo vệ projection.
- Biết lúc nào cần trì hoãn/buffer, truy vấn lại nguồn sự thật, replay/backfill hoặc phát correction/compensation thay vì bỏ qua.
- Viết integration tests tạo deliberate reordering với Kafka/PostgreSQL Testcontainers, JUnit và bounded polling.
- Kiểm eventual consistency, timeout, recovery, DLQ, idempotency và tài nguyên CI mà không lệ thuộc sleep hoặc thứ tự các test.

## 1. Một sự kiện đến sau chưa chắc mới hơn

Giả sử các sự kiện của một đơn hàng có thứ tự nghiệp vụ:

```text
OrderCreated(orderId=O, version=1)
OrderPaid(orderId=O, version=2)
OrderShipped(orderId=O, version=3)
OrderDelivered(orderId=O, version=4)
```

Một consumer xây bảng `order_projection` có thể nhìn thấy:

```text
Nhận thứ nhất: OrderCreated(v1)
Nhận thứ hai: OrderShipped(v3)
Nhận thứ ba: OrderPaid(v2)
Nhận thứ tư: OrderDelivered(v4)
Nhận thứ năm: OrderShipped(v3)  // replay/duplicate
```

Nếu handler luôn làm:

```sql
UPDATE order_projection
SET status = :incoming_status
WHERE order_id = :order_id;
```

trạng thái cuối có thể trở lại `SHIPPED` dù đã `DELIVERED`. Một trạng thái được ghi mới nhất trong database không có nghĩa nó đại diện cho **thực tại nghiệp vụ mới nhất**.

```mermaid
sequenceDiagram
    participant S as Order service
    participant K as Broker / retry / replay
    participant P as Projection consumer
    participant DB as PostgreSQL
    S->>K: v1 CREATED
    S->>K: v2 PAID
    S->>K: v3 SHIPPED
    S->>K: v4 DELIVERED
    K->>P: v1 CREATED
    P->>DB: state=CREATED, lastVersion=1
    K->>P: v3 SHIPPED
    Note over P: Thiếu v2: phải quyết định gap policy
    K->>P: v2 PAID
    K->>P: v4 DELIVERED
    K->>P: v3 SHIPPED (replay)
    Note over P,DB: Không được quay lại SHIPPED
```

Có ít nhất ba vấn đề độc lập:

1. **Late event:** sự kiện có thời điểm xảy ra hoặc version cũ nhưng được quan sát muộn.
2. **Out-of-order delivery:** chuỗi nhận không theo quan hệ nhân quả/aggregate sequence mong đợi.
3. **Invalid state transition:** sự kiện đến vào một trạng thái mà domain không cho phép áp dụng.

Chúng liên quan nhưng không đồng nghĩa: một event đến muộn có thể vẫn hợp lệ; một event đúng version vẫn có thể không được phép đổi trạng thái; một duplicate có thể mang cùng version và payload nhưng phải không tạo side effect lần hai.

## 2. Bốn mốc thời gian cần phân biệt

Một message thường trải qua nhiều đồng hồ và hàng đợi:

| Mốc | Ý nghĩa | Ai cung cấp? |
|---|---|---|
| `occurredAt` / event time | Khi sự kiện được xem là xảy ra ở domain source | Producer/domain service |
| `committedAt` | Khi transaction chứa thay đổi trở nên bền vững | Source database |
| `publishedAt` | Khi relay/broker ghi nhận việc publish | Publisher/broker |
| `receivedAt` / processing time | Khi một consumer nhận hoặc áp dụng event | Consumer |

Thực tế có thể có thêm `ingestedAt`, broker record timestamp, retry time, deadline và `appliedAt`. Đồng hồ giữa các hosts có thể lệch; event time từ thiết bị offline có thể chậm nhiều giờ; nguồn có thể publish sau transaction commit. Vì vậy **sort theo `occurredAt` không bảo đảm causal order**.

### 2.1. Event time và processing time có vai trò khác

Ví dụ thiết bị báo trạng thái giao hàng offline:

```text
10:00 Thiết bị ghi nhận DELIVERED nhưng mất mạng.
10:05 Dịch vụ hỗ trợ tạo case kiểm tra.
11:30 Thiết bị kết nối lại, upload DELIVERED(eventTime=10:00).
11:31 Consumer nhận event.
```

Sự kiện đến muộn nhưng có thể chứa sự thật đúng về thời điểm giao hàng. Hệ thống cần **bitemporal semantics** nếu phải lưu cả thời điểm xảy ra và thời điểm biết đến, không chỉ overwrite trạng thái hiện tại.

### 2.2. Quy tắc “last write wins” theo timestamp dễ sai

```sql
UPDATE order_projection
SET status = :status, occurred_at = :occurred_at
WHERE order_id = :id
  AND occurred_at < :occurred_at;
```

Câu lệnh trông có vẻ giải quyết stale events, nhưng:

- Hai producers có clock skew.
- Một event xảy ra sau chưa chắc là transition hợp lệ.
- Một correction event có thể được công bố muộn để sửa sự thật quá khứ.
- Một physical timestamp không thể hiện phiên bản của cùng aggregate.
- Hai events cùng timestamp vẫn có thể có thứ tự nhân quả.
- Business event và audit event có thể có clocks và semantics khác nhau.

Chỉ dùng last-write-wins khi domain thật sự cho phép **một total order nhất quán** và timestamp/source priority là policy đã được xác định, chẳng hạn telemetry snapshot với tie-breaker rõ. Đối với order/payment/inventory, thường cần version, state machine và transaction invariant.

## 3. Những nguyên nhân khiến sự kiện đến muộn hoặc sai thứ tự

| Nguồn | Tình huống | Hệ quả |
|---|---|---|
| Producer concurrency | Hai instances phát event cùng aggregate gần nhau | Thứ tự publish có thể khác thứ tự business commit |
| Transactional outbox relay | Lấy các outbox rows trong nhiều batches/workers | Publish order phải được điều phối nếu domain cần |
| Broker partitions | Events cùng aggregate bị gửi tới partitions khác | Không có order tổng giữa partitions |
| Multiple topics | `orders`, `payments`, `shipping` có pipeline riêng | Không có một total order giữa topics |
| Retry topic / DLQ | Event v2 lỗi, bị trì hoãn; v3 đi tiếp | Gap và out-of-order |
| Consumer rebalance | Record chưa hoàn tất được giao lại | Duplicate/redelivery |
| Network outage | Mobile/IoT/webhook client gửi sau khi online | Event time cách xa arrival time |
| Backfill/replay | Hệ thống nạp lại lịch sử sau recovery | Stale events và nhiều duplicate |
| CDC | Capture/publish changes ở các tables khác nhau | Thứ tự liên bảng phụ thuộc thiết kế CDC/transaction |
| Parallel consumer execution | Ứng dụng xử lý async bên ngoài consumer poll thread | Completion order khác poll order |
| Batch processing | Batches có latency/retry khác nhau | Event cũ commit sau event mới |
| External callback | Payment provider gửi callback trễ hoặc retry | State machine phải kiểm attempt/payment identity |

Một broker “đảm bảo thứ tự” có thể chỉ bảo đảm **một phạm vi hẹp**. Khi event vượt khỏi phạm vi đó — retry queues, nhiều topics, database và external provider — consumer không nên dựa vào thứ tự ngẫu nhiên để bảo vệ invariants.

## 4. Phạm vi ordering trong Kafka, RabbitMQ và các giao thức khác

### 4.1. Kafka: thứ tự theo topic-partition

Trong một Kafka topic partition, log records có offsets tăng dần. Consumer đọc records theo offset; nhưng điều đó không tự tạo total order **giữa partitions**, **giữa topics**, hoặc giữa hai business operations được commit ở nhiều databases.

Nếu muốn events của cùng order được ghi vào cùng partition, producer thường gửi:

```java
kafkaTemplate.send(
    "orders.events.v1",
    orderId.toString(), // partition key
    payload
);
```

Khi topic config/partitioner ổn định, cùng key thường được ánh xạ về cùng partition; cần xét thay đổi số partitions và producer partitioner settings. **Cùng partition không giải quyết mọi thứ**:

- Event v2 có thể được publish sau v3 do nhiều relay workers.
- Event v2 bị chuyển sang retry topic/DLT, rồi được redrive sau v3.
- Producer gửi duplicate v2 sau v4.
- Application tự dispatch xử lý record sang async executor, hoàn tất DB transactions khác poll order.
- Consumer của hai **different services** có tiến độ khác nhau; một service thấy v4 trước khi service khác hoàn tất v2.

Do đó, routing theo aggregate key là **một lớp phòng ngừa**, không phải bằng chứng consumer luôn có đúng trạng thái.

### 4.2. RabbitMQ: queue, ack, requeue và concurrency

RabbitMQ queue có thứ tự sắp xếp/delivery theo cấu hình, nhưng consumer concurrency, redelivery, priority và requeue có thể làm thứ tự **xử lý thành công** khác thứ tự publish. Không lấy delivery tag làm logical version của event; delivery tag gắn với channel, không phải aggregate sequence.

### 4.3. Redis Streams và HTTP callbacks

Redis Streams có ordered stream IDs trong một stream, nhưng mỗi consumer group có pending entries, redelivery/reclaim và concurrent consumers; business effect không tự có total order. HTTP callbacks từ provider có thể bị retry, đảo thứ tự giữa events và không có broker-managed offset. Ở cả hai, event identity, version và state transition vẫn cần được định nghĩa.

### 4.4. Ordering tại transport khác ordering tại domain

| Ordering | Điều được sắp xếp | Có đủ bảo vệ order state? |
|---|---|---|
| Offset Kafka partition | Records trong log partition | Không, nếu producer publish không theo domain sequence |
| RabbitMQ queue delivery | Delivery trong điều kiện topology nhất định | Không, khi requeue/multiple consumers |
| Event timestamp | Thời gian theo nguồn | Không, vì clock skew và semantics |
| Aggregate version | Các thay đổi của cùng aggregate | Hữu ích nếu tăng nguyên tử tại source |
| Causal dependency | Event B phụ thuộc A | Cần kiểm dependency/operation identity |
| Domain transition | Đường trạng thái được phép | Bắt buộc cho correctness |

## 5. Event envelope cần identity và version đáng tin

Một event envelope minh họa:

```json
{
  "eventId": "31749725-ade4-4f82-888c-c047076cc8d4",
  "eventType": "OrderPaid",
  "schemaVersion": 1,
  "aggregateType": "Order",
  "aggregateId": "a8b3463a-4fdc-4b17-89f5-d83aa4e23165",
  "aggregateVersion": 2,
  "tenantId": "ad1cae5b-44a3-45d1-b58a-4c23f33c9490",
  "correlationId": "a6c0407a-3a40-4df9-a2e8-750e3c62d01a",
  "causationId": "77820915-7c43-4285-a9a4-a2548db35a92",
  "occurredAt": "2026-12-12T03:00:00Z",
  "payload": {
    "orderId": "a8b3463a-4fdc-4b17-89f5-d83aa4e23165",
    "paymentId": "pay-982",
    "amountMinor": 125000,
    "currency": "VND"
  }
}
```

| Trường | Ý nghĩa | Điểm cần kiểm |
|---|---|---|
| `eventId` | Identity của một logical event | Retry/re-publish giữ nguyên |
| `aggregateId` | Entity/aggregate được thay đổi | Routing và lookup đúng tenant |
| `aggregateVersion` | Sequence đã được commit của aggregate | Không có trùng/gap không giải thích |
| `eventType` | Loại thay đổi | Đúng state machine handler |
| `schemaVersion` | Phiên bản envelope/payload | Compatibility giữa producer/consumer |
| `tenantId` | Ranh giới data ownership | Không được bypass authz |
| `correlationId` | Một flow có thể có nhiều events | Không dùng làm dedup key duy nhất |
| `causationId` | Command/event làm phát sinh event | Phục vụ tracing, causal analysis |
| `occurredAt` | Event time theo domain | Không tự làm total order |
| `paymentId`/`commandId` | Business operation identity | Chống logical duplicate intent |

**Quan trọng:** `eventId` và `aggregateVersion` không được sinh lại tùy tiện mỗi khi outbox relay retry. Nếu source state được cập nhật trong PostgreSQL, version mới và outbox record nên được tạo trong **cùng transaction** với thay đổi state.

### 5.1. Version phải có phạm vi rõ

Một số thiết kế dùng version tăng liên tục **theo aggregate**: `Order A v1, v2, v3`; Order B cũng có `v1, v2`. Khi ấy không được so version giữa hai order khác nhau. Có thể cần composite identity `(tenantId, aggregateId, version)`.

Version không phải số tăng **theo topic**, không phải Kafka offset và không nhất thiết là số toàn hệ thống. Nếu có nhiều independent streams thay đổi cùng aggregate, phải xác định ai là source authority cấp version; hai services độc lập tự tăng version cục bộ sẽ không tạo thứ tự duy nhất đáng tin.

### 5.2. Missing event ID hoặc version là lỗi contract

Một consumer cần chọn policy:

- Thiếu `eventId` nhưng nghiệp vụ yêu cầu dedupe → reject/quarantine, không tự gán random ID lúc consume.
- Version bằng 0 hoặc null khi contract yêu cầu ≥1 → schema/validation error.
- Cùng `eventId` nhưng payload khác → integrity incident, không âm thầm ghi đè.
- Cùng aggregate/version nhưng event IDs khác và ý nghĩa mâu thuẫn → nguồn phát có conflict; cần investigation.
- Schema version mới chưa hỗ trợ → route compatibility failure/DLT, không parse nhầm thành default state.

## 6. Aggregate version phải được cấp nguyên tử

Nếu hai HTTP requests đồng thời cập nhật order từ version 7, không thể để cả hai cùng phát `aggregateVersion=8`. Source of truth cần optimistic lock, serialization, row locking hoặc một cơ chế có tính nguyên tử.

Ví dụ PostgreSQL:

```sql
UPDATE orders
SET state = :new_state,
    version = version + 1
WHERE id = :order_id
  AND tenant_id = :tenant_id
  AND version = :expected_version
RETURNING version;
```

Kết quả có đúng một row → request đã thắng compare-and-swap và nhận new version. Không có row → có thể entity không tồn tại, tenant mismatch hoặc concurrent update; caller phải phân biệt theo privacy/consistency contract thay vì tự giả sử đã thành công.

Transaction của source có thể:

```text
BEGIN
  UPDATE orders ... WHERE version = expected RETURNING version
  INSERT outbox_events(event_id, aggregate_id,
                       aggregate_version, event_type, payload)
COMMIT
```

Nếu outbox insert fail, order update phải rollback cùng transaction. Khi relay publish lại, nó sử dụng **version và event ID đã commit**, không tính version mới theo thời điểm gửi.

### 6.1. Unique constraint cho outbox version

Nếu mỗi aggregate version đại diện một logical state change event, có thể đặt:

```sql
CREATE TABLE outbox_events (
    event_id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    aggregate_id UUID NOT NULL,
    aggregate_version BIGINT NOT NULL,
    event_type TEXT NOT NULL,
    payload JSONB NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL,
    published_at TIMESTAMPTZ,
    UNIQUE (tenant_id, aggregate_id, aggregate_version)
);
```

**Không dùng constraint này cho mọi event model** nếu một state transition được phép sinh nhiều events có cùng aggregate version (ví dụ `OrderUpdated` và `InventoryAllocationRequested`). Khi đó cần sequence trong event stream hoặc unique tuple có `eventType`/`eventOrdinal` theo contract. Data model quyết định constraint chứ không ngược lại.

## 7. State machine không được viết thành chuỗi so sánh tùy tiện

Một ví dụ state machine của Order:

```mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> PAID: PaymentConfirmed
    CREATED --> CANCELLED: CancelBeforePayment
    PAID --> SHIPPED: ShipmentDispatched
    PAID --> REFUND_PENDING: RefundRequested
    SHIPPED --> DELIVERED: DeliveryConfirmed
    SHIPPED --> RETURN_PENDING: ReturnRequested
    DELIVERED --> RETURN_PENDING: ReturnRequested
    REFUND_PENDING --> REFUNDED: RefundCompleted
    RETURN_PENDING --> RETURNED: ReturnCompleted
    CANCELLED --> [*]
    REFUNDED --> [*]
    RETURNED --> [*]
```

Sơ đồ **minh họa**, không khẳng định mọi cửa hàng có cùng trạng thái. Một payment callback `Paid` có thể đến trễ sau `Cancelled`; hệ thống phải định nghĩa có tạo compensation refund, giữ payment evidence riêng, hay mở recovery workflow. **Không tự đổi `CANCELLED` thành `PAID` chỉ vì callback đến cuối.**

### 7.1. Không thể dùng “status có cấp độ cao hơn” cho mọi domain

Một enum có ordinal `CREATED=1`, `PAID=2`, `CANCELLED=3`, `REFUNDED=4` không biểu diễn một thứ tự nghiệp vụ tổng quát. `CANCELLED` và `PAID` có thể thuộc hai nhánh không so được; `RETURNED` không chỉ là “cao hơn” `DELIVERED`. Nếu so `incomingStatus.ordinal() > currentStatus.ordinal()`, code dễ chấp nhận transition sai.

Quyết định state change cần xét:

- Trạng thái hiện tại.
- Event type và operation identity.
- Aggregate version/sequence.
- Prerequisites business (payment, inventory, authorization).
- Event đã áp dụng chưa.
- Source authority và conflict policy.
- Một số domain có **compensating transitions** thay vì quay ngược.

### 7.2. Transition table rõ ràng

| Current state | Incoming event | Expected next state | Nếu không phù hợp |
|---|---|---|---|
| CREATED | PaymentConfirmed | PAID | Cần payment identity và policy |
| CREATED | ShipmentDispatched | Chưa đủ điều kiện | Buffer/reconcile nếu gap; không tự ship |
| PAID | ShipmentDispatched | SHIPPED | Áp dụng nếu đúng version |
| SHIPPED | DeliveryConfirmed | DELIVERED | Áp dụng nếu đúng version |
| DELIVERED | ShipmentDispatched cũ | DELIVERED | Stale/duplicate, không quay ngược |
| CANCELLED | PaymentConfirmed muộn | Giữ CANCELLED, xử lý compensation | Không overwrite |
| PAID | PaymentConfirmed lần nữa | PAID | Idempotent nếu cùng payment operation |
| RETURNED | DeliveryConfirmed cũ | RETURNED | Không mở lại delivery |
| CREATED | RefundCompleted | Invalid/gap | Quarantine/reconcile theo contract |

**Một case trong bảng chỉ có thể được quyết định chính xác khi có version/causal context.** Ví dụ `ShipmentDispatched` đến ở `CREATED` có thể là event v3 đang chờ v2, chứ không nhất thiết là dữ liệu hỏng.

## 8. Bảng xử lý theo phiên bản: new, duplicate, stale, gap, conflict

Giả sử projection có `lastAppliedVersion = k` cho một aggregate:

| Incoming version | Tình huống | Policy gợi ý |
|---|---|---|
| `k + 1` | Phiên bản tiếp theo | Kiểm transition + áp dụng nguyên tử |
| `k` | Có thể duplicate của phiên bản vừa áp dụng | Kiểm event identity/payload; no-op nếu khớp |
| Nhỏ hơn `k` | Stale/replay | Không overwrite; lưu metric/audit theo policy |
| Lớn hơn `k + 1` | Gap | Buffer/retry/fetch missing/snapshot; không commit tiến độ xử lý quá sớm |
| Bất kỳ, event ID đã được xử lý | Redelivery | No-op business effect; kiểm mismatch nếu cần |
| Trùng version nhưng payload trái ngược | Integrity conflict | Quarantine/alert, không chọn ngẫu nhiên |
| Đúng version nhưng transition không hợp lệ | Business rule violation | Reject/compensate/reconcile theo policy |

**Một kiểm tra version đơn lẻ không bảo đảm state machine đúng.** Ngược lại, chỉ kiểm transition có thể chấp nhận `PAID` cũ khi state vừa được replay thiếu data. Cần kết hợp sequence, identity và domain rule.

### 8.1. Tại sao `incomingVersion > currentVersion` là chưa đủ?

Giả sử current version = 1, incoming version = 4. Nếu chỉ cập nhật khi `4 > 1`, projection bỏ qua transitions v2–v3, có thể bỏ qua side effects như `PaymentCaptured` và `InventoryReserved`. Có những loại projection chỉ cần **latest snapshot** nên có thể nhảy version nếu event chứa toàn bộ state đầy đủ; với **delta events**, nhảy gap thường không hợp lệ.

**Hợp đồng event cần phân loại:**

- **Full snapshot/upsert**: chứa trạng thái đầy đủ ở một version, có thể cho phép áp dụng latest snapshot sau kiểm quyền/source và monotonic version.
- **Delta/command-like event**: chứa thay đổi tương đối như `increment balance by 5`, `reserve 2 items`; thường phải áp dụng đúng sequence hoặc dùng algebra idempotent được định nghĩa.
- **Notification event**: báo một sự thật để service quyết định nghiệp vụ khác; có thể cần causal dependencies thay vì version đơn.

## 9. Chọn policy khi thấy một version gap

Có bốn chiến lược chính; không có chiến lược đúng cho mọi service.

### 9.1. Tạm trì hoãn/buffer theo aggregate

Consumer nhận v5 khi projection mới ở v3; giữ v5 trong durable pending store và đợi v4. Khi v4 đến, áp dụng v4 rồi v5.

Ưu điểm: giữ đủ transitions. Rủi ro: bộ đệm không giới hạn, stuck aggregate khi v4 mất, contention giữa workers, và một event v5 có thể bị replay nhiều lần. Cần TTL/backlog, deadline, metrics và recovery path.

### 9.2. Retry delivery của event v5

Nếu broker/error handler có thể retry mà **không làm nghẽn toàn hệ thống**, consumer có thể throw retryable gap exception. Với Kafka, retry cùng partition có thể chặn các records sau nó; đưa v5 vào retry topic có thể để v6 đi trước và làm gap nặng hơn. Cần đánh giá latency/ordering contract.

### 9.3. Truy vấn source of truth hoặc snapshot

Khi thấy gap, consumer gọi authoritative service/read model hoặc dùng snapshot/version endpoint để đồng bộ projection tới version hiện tại, rồi xác định có cần xử lý event nữa không. Tốt cho projections chỉ cần state cuối; cần bảo vệ consistency của snapshot và kiểm version/ETag để không ghi đè state mới bằng response đến muộn.

### 9.4. Quarantine/DLT + reconciliation

Nếu gap kéo dài vượt retry budget, đưa event vào một durable retry/DLT/quarantine store và báo reconciliation. **Không ack rồi quên** nếu business effect cần bảo đảm. Khi replay sau khi đã sửa gap, giữ identity/version để xử lý đúng semantics.

| Policy | Phù hợp khi | Không phù hợp khi |
|---|---|---|
| Buffer | Missing event thường đến muộn ngắn hạn, cần đủ transitions | Không có storage/timeout/monitoring |
| Retry | Transient gap và order effect chấp nhận delay | Poison event chặn cả partition lâu dài |
| Fetch snapshot | Chỉ cần trạng thái cuối, nguồn có version đáng tin | Mỗi delta phải gây một side effect riêng |
| DLT/reconcile | Gap bất thường, cần vận hành có kiểm soát | Dùng DLT làm nơi bỏ quên dữ liệu |
| Skip stale | Version đã được áp dụng/irrelevant thật sự | Chưa xác nhận causal/business implications |

## 10. Lưu trạng thái projection và tiến độ một cách bền vững

Một read model nhận events cần dữ liệu để biết **đã áp dụng tới phiên bản nào**, thay vì chỉ có `status`:

```sql
CREATE TABLE order_projection (
    tenant_id UUID NOT NULL,
    order_id UUID NOT NULL,
    status VARCHAR(40) NOT NULL,
    last_version BIGINT NOT NULL DEFAULT 0,
    last_event_id UUID,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, order_id),
    CONSTRAINT ck_order_projection_version
        CHECK (last_version >= 0)
);

CREATE TABLE consumer_inbox (
    consumer_name TEXT NOT NULL,
    event_id UUID NOT NULL,
    tenant_id UUID NOT NULL,
    order_id UUID NOT NULL,
    event_version BIGINT NOT NULL,
    payload_hash TEXT,
    result VARCHAR(30) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);

CREATE INDEX idx_order_projection_state
    ON order_projection (tenant_id, status);
```

`last_version` có nghĩa là **phiên bản kế tiếp được phép áp dụng**, không nhất thiết là max version từng nhìn thấy. Nếu projection đang ở v2 và nhận v5, không được set `last_version=5` chỉ vì đã nhận v5; điều đó có thể làm v3–v4 bị loại bỏ mãi mãi.

### 10.1. Inbox và projection có trách nhiệm khác nhau

- `consumer_inbox` chứng minh event ID đã hoàn thành một outcome **bền vững** cho consumer này.
- `order_projection.last_version` chứng minh một **chuỗi trạng thái** đã được áp dụng đến version được ghi.
- Unique `(consumer_name,event_id)` chống redelivery của chính một event.
- Version check/unique `(tenant,order,version)` theo model chống replay event IDs khác nhau có cùng aggregate version.
- Business state machine chống transition không hợp lệ dù event mới.
- Outbox/operation table kiểm side effect ngoài projection.

### 10.2. Có nên giữ applied event history?

Nếu cần nhận diện duplicate cùng version nhưng event ID khác, có thể dùng bảng:

```sql
CREATE TABLE applied_order_versions (
    tenant_id UUID NOT NULL,
    order_id UUID NOT NULL,
    version BIGINT NOT NULL,
    event_id UUID NOT NULL,
    payload_hash TEXT NOT NULL,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, order_id, version),
    UNIQUE (event_id)
);
```

Bảng này làm bằng chứng event nào **thật sự** dẫn tới mỗi version. Khi nhận cùng version với payload hash/ID khác, consumer phát hiện conflict thay vì im lặng bỏ qua; khi replay lâu dài, retention của lịch sử cần tương thích domain audit/rebuild policy. Không xóa ledger quá sớm rồi tuyên bố vẫn có bảo đảm dedupe vĩnh viễn.

### 10.3. Multi-tenant identity phải được bảo vệ

Nếu `orderId` chỉ duy nhất trong tenant, primary key/lookup phải mang tenant ID. Nếu `orderId` là globally unique UUID, vẫn cần kiểm tenant authorization và isolation; không được cho một event với `tenantId` giả/khác nguồn tự ý cập nhật order của tenant khác.

## 11. Áp dụng version bằng transaction và compare-and-swap

Một cách tiếp cận đơn giản là đọc row với lock và chỉ áp dụng phiên bản **kế tiếp**.

```sql
-- Row tồn tại và đã có last_version = :expected.
UPDATE order_projection
SET status = :new_status,
    last_version = :incoming_version,
    last_event_id = :event_id,
    updated_at = now()
WHERE tenant_id = :tenant_id
  AND order_id = :order_id
  AND last_version = :incoming_version - 1;
```

Nếu affected rows = 1, compare-and-swap thành công. Nếu = 0, phải đọc lại để phân biệt:

- Bị worker khác áp dụng trước → có thể là duplicate/stale.
- Projection chưa có row → bootstrap thiếu.
- Phiên bản còn thiếu → gap.
- Tenant mismatch → policy/security issue.
- Cùng version nhưng event khác → integrity violation.

**Không coi rows updated = 0 đồng nghĩa “duplicate OK” trong mọi trường hợp.**

### 11.1. Khung service JUnit/Spring với transaction thực

Ví dụ dưới đây minh họa cách claim inbox và cập nhật projection cùng PostgreSQL transaction, đồng thời cố ý rollback marker nếu phát hiện gap. Các domain types `OrderEvent`, `OrderState`, `ApplyOutcome`, `GapPendingException` và repository methods cần được định nghĩa theo ứng dụng.

```java
@Service
public class OrderProjectionHandler {

    private static final String CONSUMER = "order-read-model-v1";

    private final JdbcTemplate jdbc;
    private final OrderTransitionPolicy transitions;

    public OrderProjectionHandler(
            JdbcTemplate jdbc,
            OrderTransitionPolicy transitions) {
        this.jdbc = jdbc;
        this.transitions = transitions;
    }

    @Transactional
    public ApplyOutcome apply(OrderEvent event) {
        validateEnvelope(event);

        int claimed = jdbc.update(
            """
            INSERT INTO consumer_inbox
                (consumer_name, event_id, tenant_id,
                 order_id, event_version, result)
            VALUES (?, ?, ?, ?, ?, 'APPLIED')
            ON CONFLICT (consumer_name, event_id)
            DO NOTHING
            """,
            CONSUMER,
            event.eventId(),
            event.tenantId(),
            event.orderId(),
            event.aggregateVersion()
        );

        if (claimed == 0) {
            return ApplyOutcome.DUPLICATE;
        }

        jdbc.update(
            """
            INSERT INTO order_projection
                (tenant_id, order_id, status, last_version)
            VALUES (?, ?, 'NONE', 0)
            ON CONFLICT (tenant_id, order_id) DO NOTHING
            """,
            event.tenantId(),
            event.orderId()
        );

        ProjectionRow current = jdbc.queryForObject(
            """
            SELECT status, last_version
              FROM order_projection
             WHERE tenant_id = ? AND order_id = ?
             FOR UPDATE
            """,
            (rs, rowNo) -> new ProjectionRow(
                OrderState.valueOf(
                    rs.getString("status")
                ),
                rs.getLong("last_version")
            ),
            event.tenantId(),
            event.orderId()
        );

        if (event.aggregateVersion()
                <= current.lastVersion()) {
            return ApplyOutcome.STALE;
        }

        if (event.aggregateVersion()
                != current.lastVersion() + 1) {
            throw new GapPendingException(
                event.orderId(),
                current.lastVersion(),
                event.aggregateVersion()
            );
        }

        OrderState next = transitions.nextState(
            current.status(),
            event
        );

        int changed = jdbc.update(
            """
            UPDATE order_projection
               SET status = ?,
                   last_version = ?,
                   last_event_id = ?,
                   updated_at = now()
             WHERE tenant_id = ?
               AND order_id = ?
               AND last_version = ?
            """,
            next.name(),
            event.aggregateVersion(),
            event.eventId(),
            event.tenantId(),
            event.orderId(),
            current.lastVersion()
        );

        if (changed != 1) {
            throw new ConcurrentModificationException(
                "Version changed while applying event"
            );
        }

        return ApplyOutcome.APPLIED;
    }

    private void validateEnvelope(OrderEvent e) {
        if (e.eventId() == null
                || e.aggregateVersion() <= 0
                || e.tenantId() == null
                || e.orderId() == null) {
            throw new IllegalArgumentException(
                "Invalid order event envelope"
            );
        }
    }
}
```

Ví dụ giả định `GapPendingException` là unchecked exception; Spring `@Transactional` thường rollback với unchecked exceptions theo mặc định. `OrderProjectionHandler` phải được gọi qua **Spring-managed proxy**. Không khởi tạo bằng `new` trong test rồi suy `@Transactional` vẫn có tác dụng.

### 11.2. Những giới hạn của khung code

Để dễ đọc, snippet đặt inbox result `APPLIED` trước khi phân nhánh `STALE` rồi commit. Trong sản phẩm thực tế nên:

- Cập nhật `consumer_inbox.result = 'STALE'` cho stale event khi đã quyết định thành công, để audit không nói sai.
- Kiểm duplicate `eventId` có cùng tenant/order/version/payload; không trả `DUPLICATE` mù nếu có mismatch.
- Lưu `applied_order_versions` nếu domain cần phát hiện same-version/different-event conflict.
- Đặt transition result và bất kỳ outbox event cần tạo trong cùng DB transaction.
- Tách validation error vĩnh viễn khỏi gap cần retry; không retry vô hạn invalid transition.
- Có policy tránh một event của aggregate khác/tenant khác giả mạo payload; message source và authz ranh giới phải đáng tin.
- Khi gap dùng **durable pending store**, đừng ném exception rồi mất record theo error-handler cấu hình.

### 11.3. Vì sao phải dùng row lock hoặc CAS?

Giả sử two threads cùng thấy `last_version=3` và nhận v4. Nếu không có lock/CAS/unique record, cả hai có thể tạo side effect song song. `SELECT ... FOR UPDATE` serialize updates trên một row; `UPDATE ... WHERE last_version=3` cung cấp điều kiện đồng thời tại database. Một số mô hình dùng optimistic locking JPA `@Version` thay cho JDBC CAS; **test concurrency bằng PostgreSQL thật** để bảo vệ behavior driver/isolation đang sử dụng.

## 12. Nếu phải lưu những events đến trước: durable gap buffer

Khi business cần xử lý đủ v2 rồi v3, không chỉ retry trong memory; có thể đưa v3 vào durable pending table.

```sql
CREATE TABLE pending_order_events (
    tenant_id UUID NOT NULL,
    order_id UUID NOT NULL,
    aggregate_version BIGINT NOT NULL,
    event_id UUID NOT NULL,
    payload JSONB NOT NULL,
    first_seen_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    retry_after TIMESTAMPTZ NOT NULL DEFAULT now(),
    attempt_count INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (tenant_id, order_id, aggregate_version),
    UNIQUE (event_id)
);

CREATE INDEX idx_pending_order_retry
    ON pending_order_events (retry_after, first_seen_at);
```

**Cần hai loại uniqueness** nếu eventId và version đều có ý nghĩa riêng: một eventId không được tạo hai pending rows, một aggregate/version không chứa hai events mâu thuẫn mà bị chọn tùy tiện.

### 12.1. Luồng nhận v3 khi current là v1

```text
1. Nhận OrderShipped(v3), đọc projection last_version=1.
2. Không update state; không tạo InventoryReserved/Email/Payment effect.
3. Lưu pending event v3 và thông tin gap cần v2 trong DB transaction.
4. ACK broker sau khi pending row commit (theo policy).
5. Khi OrderPaid(v2) đến, áp dụng v2 rồi drain v3
   trong các transaction được khóa đúng aggregate.
6. Nếu v2 không đến trong SLA, reconciliation job truy vấn nguồn.
7. Sau khi projection đạt v3, pending row được xóa/đánh dấu resolved.
```

**Điểm then chốt:** nếu ACK broker ở bước 4 thì **pending store chính là điểm lưu giữ bền vững thay thế broker**, cần có retry scheduler/owner lease/metrics và khả năng khởi động lại. Không ACK rồi chỉ để event v3 trong một Java `HashMap`; process crash sẽ làm mất event.

### 12.2. Hai chiến lược transaction

**Chiến lược A — Không ACK, dùng broker retry:** handler phát `RetryableGapException`, transaction (bao gồm inbox marker) rollback; broker/error handler giữ event hoặc chuyển retry topology bền vững. Phù hợp với một số workloads, nhưng có thể chặn partition và cần giới hạn attempts.

**Chiến lược B — ACK sau khi buffer đã commit:** ghi event vào pending store rồi cho broker tiến độ; process riêng drain khi prerequisite có mặt. Hữu ích khi không muốn v3 chặn những events độc lập. Đổi lại, ứng dụng phải chịu trách nhiệm đầy đủ về durability, leases, backlog, dedupe và failure recovery của pending queue.

Không chọn “ACK rồi bỏ qua v3” khi v3 chứa effect bắt buộc chưa được xử lý.

### 12.3. Drain pending không được chạy song song mù

Hai workers thấy v2 đã đến rồi cùng drain v3:

- Khóa row projection hoặc dùng CAS version.
- Claim pending record bằng row lock/lease có hạn nếu cần.
- Apply transition + mark resolved/delete pending trong cùng transaction khi có thể.
- Nếu process chết sau commit nhưng trước xóa pending, lần sau phải idempotent.
- Không giữ transaction/lock khi gọi HTTP service chậm.
- Tránh hot aggregate tạo queue vô hạn; có backpressure/size limits.

## 13. Stale event vẫn có thể chứa thông tin quan trọng

Ví dụ projection đã ở `DELIVERED(v4)`, rồi nhận `OrderPaid(v2)`. Về **order status**, v2 là stale, không được ghi đè. Nhưng nó có thể mang `paymentId` quan trọng cho audit/settlement và một consumer khác cần xử lý nó.

Do đó cần phân biệt:

- **Stale đối với projection A:** bỏ qua thay đổi state của projection.
- **Mới đối với consumer B:** Billing ledger có thể chưa xử lý payment event.
- **Audit event:** nên được giữ nếu contract yêu cầu history đầy đủ.
- **Business correction:** sự kiện mới có thể nhắm sửa dữ liệu cũ theo một version mới, không bị xóa vì `occurredAt` cũ.

Không dùng một global “seen events” table để chặn tất cả services cùng xử lý event. Dedupe key thường là `(consumerName,eventId)`; một sự kiện có thể cần được áp dụng độc lập cho order projection, billing ledger và analytics.

### 13.1. Không dùng `eventVersion <= currentVersion` làm business no-op toàn cục

Một event `PaymentRefunded` có event time cũ nhưng là update mới đã được source cấp `aggregateVersion=5`; nó phải qua transition policy, không được loại dựa vào timestamp. Nếu source phát correction event mới, nên có `correctionOfEventId`/causation và version mới rõ, để các consumers biết nó sửa gì mà không thay đổi bản ghi sự kiện lịch sử bất biến.

### 13.2. Side effect nên gắn với transition đã commit

Không gửi email “order shipped” **trước khi** transaction xác nhận transition v3 hợp lệ. Nếu handler nhận v3 stale hoặc duplicate mà vẫn gửi email, projection tuy đúng nhưng khách hàng nhận thông báo lặp/sai. Ghi side-effect intent vào outbox **cùng transaction** với transition hoặc dùng idempotent provider key ở boundary bên ngoài.

## 14. Transactional outbox và thứ tự publish

Outbox thường được dùng để atomic hóa việc ghi domain state và event row trong PostgreSQL:

```text
BEGIN
  UPDATE orders SET status=?, version=version+1 WHERE ...
  INSERT INTO outbox_events(eventId, aggregateId, version, payload)
COMMIT

OUTBOX RELAY:
  read committed rows -> publish Kafka -> mark published
```

Outbox đảm bảo event row tồn tại khi source transaction commit, nhưng **không tự đảm bảo các relay workers publish theo version** khi đọc song song.

### 14.1. Một thứ tự publish bị đảo như thế nào?

```mermaid
sequenceDiagram
    participant DB as Outbox PostgreSQL
    participant R1 as Relay Worker 1
    participant R2 as Relay Worker 2
    participant K as Kafka
    DB-->>R1: Select Order O version 2
    DB-->>R2: Select Order O version 3
    Note over R1: Publish v2 chậm vì retry
    R2->>K: Publish v3
    R1->>K: Publish v2
    Note over K: Cùng partition nhưng v3 ở trước v2 trong log
```

Nếu domain cần version order trong Kafka topic:

- Đảm bảo một source/relay stream có thứ tự theo aggregate.
- Route theo `aggregateId` cùng partition và giữ producer semantics đúng.
- Dùng CDC đọc outbox có commit-order semantics phù hợp nhưng vẫn kiểm mapping.
- Tránh concurrent relays publish different versions của cùng aggregate mà không sequencing.
- Dùng downstream version/gap validation để bảo vệ khi retry/replay phá order.

**Không chỉ đặt `ORDER BY created_at` trên một câu SQL rồi khẳng định publish-order** nếu có nhiều workers, row locks, cùng timestamps hoặc failures.

### 14.2. Phát lại outbox có thể tạo duplicate

Relay publish v3 thành công rồi chết trước khi đánh dấu `published_at`, nên v3 được publish lại. Consumer cần dùng **cùng eventId/aggregateVersion** để dedupe và tránh side effect lặp. Nếu relay tạo version mới khi retry, consumer không thể biết đó là cùng logical event.

## 15. Tính nhất quán giữa nhiều aggregates cần causal dependencies

Aggregate version chỉ có ý nghĩa **trong một aggregate stream**. Một workflow có `PaymentConfirmed` ở Payment aggregate và `OrderShipped` ở Shipment aggregate không tự có tổng thứ tự toàn hệ thống.

Ví dụ:

```text
Payment P-1 v7: CAPTURED
Order O-1 v3: PAID
Shipment S-1 v4: DISPATCHED
Order O-1 v4: SHIPPED
```

Thứ tự cần bảo đảm có thể là **quan hệ nhân quả**:

```text
PaymentCaptured(P-1)
    -> OrderPaymentRecorded(O-1)
        -> ShippingAuthorized(O-1)
            -> ShipmentDispatched(S-1)
```

Một consumer nhận `ShipmentDispatched` khi chưa thấy `OrderPaymentRecorded` không thể chỉ so `Payment.version=7` với `Shipment.version=4`, vì hai sequences không cùng miền.

### 15.1. Dùng operation identity, correlation và prerequisite state

- `correlationId` liên kết các bước trong một business flow, không phải total order.
- `causationId` giúp xác định event nào gây ra event mới.
- Saga/Process Manager lưu workflow state và xác định prerequisite.
- Nếu dependency chưa đến, lưu pending step/retry/reconcile, không giả định “không thấy” nghĩa là “chưa từng xảy ra”.
- Mỗi step có idempotency key để chịu duplicate callbacks và command retry.
- Business invariant được bảo vệ tại nơi có source authority, không chỉ ở message ordering.

### 15.2. Saga compensation không phải “điều chỉnh timestamp”

Nếu shipment đã bắt đầu mà payment thất bại được phát hiện muộn, hệ thống có thể cần `ReturnRequested`, `PaymentDisputeOpened` hoặc một compensating command. Không sửa trạng thái lịch sử thành “chưa từng ship” chỉ để bỏ event trái trình tự; việc đó phá audit trail và làm các service khác không giải thích được side effects đã xảy ra.

## 16. CRDT, commutative updates và khi nào ordering ít quan trọng hơn

Không phải mọi event stream đều cần total order. Nếu operation **commutative**, có thể áp dụng theo nhiều thứ tự mà kết quả như nhau; ví dụ thêm một phần tử duy nhất vào set có thể cho cùng kết quả sau khi dedupe.

Tuy nhiên, những phép toán phải xét đầy đủ properties:

- **Commutativity:** `a ∘ b = b ∘ a`, thứ tự không đổi kết quả.
- **Idempotency:** áp dụng cùng operation hai lần không đổi kết quả sau lần đầu.
- **Associativity:** cách nhóm operations không đổi kết quả.
- **Monotonicity:** state mới bổ sung kiến thức theo một partial order, tránh quay ngược.

`INCR balance by 5` có tính commutative với `INCR balance by 3` trong một số giả định nhưng **không idempotent khi duplicate**; `SET status=SHIPPED` có thể idempotent với cùng value nhưng không commutative với `SET status=CANCELLED`.

CRDT/snapshot merge hữu ích cho một số hệ thống replicated state, không phải giải pháp mặc định cho payment, inventory reservation hay refund. Viết test dựa trên invariant của domain, không chọn toán tử chỉ vì có tên “eventual consistency”.

## 17. Late correction, replay và phiên bản schema

Khi phát hiện event cũ sai nội dung, có các lựa chọn:

1. Phát **CorrectionEvent** mới với eventId mới, causal reference tới event cũ và aggregateVersion mới.
2. Phát compensating event nếu side effect đã xảy ra.
3. Rebuild projection từ event history đã sửa theo quy trình có audit và version policy.
4. Nếu snapshot authoritative có thể cung cấp full state, cập nhật projection theo snapshot version và ghi reconciliation evidence.

**Không âm thầm chỉnh sửa bytes của một event đã được publish với cùng eventId** nếu consumers có thể đã xử lý nó; điều đó khiến các copies khác nhau của “cùng event” mâu thuẫn.

### 17.1. Schema compatibility khi replay lịch sử

Replay event v1 payload do serializer cũ tạo vào consumer mới:

- Có thể thiếu field hiện nay được yêu cầu.
- Có enum values hoặc naming conventions khác.
- Có `schemaVersion` cũ nhưng vẫn hợp lệ về mặt lịch sử.
- Có timestamp zone/precision khác.
- Có validation rules hiện tại không thể áp dụng nguyên xi cho sự kiện lịch sử.

Cần schema upcaster/compatibility adapter **trước khi áp dụng state transition**, với test golden messages từ phiên bản cũ. Không coi parse thành công là đủ: mapping có thể tạo default sai và làm projection đổi trạng thái.

### 17.2. Rebuild không được tạo side effect lần nữa

Replay hàng triệu events để rebuild read model **không nên tự gửi lại emails/charge payments**. Tách projection update thuần khỏi external side-effect emitter, có replay mode hoặc idempotency boundary rõ. Test rebuild cần assert projection cuối đúng và outbox notifications không bị tạo lại ngoài ý muốn.

## 18. Thử đúng thứ tự vào consumer: kiểm ranh giới thực sự

Một bài test gửi v1, v2, v3 rồi assert `SHIPPED` chỉ kiểm happy path. Để xác nhận out-of-order handling, cần **cố ý tạo thứ tự quan sát khác thứ tự nghiệp vụ**:

```text
Order domain sequence: v1 CREATED → v2 PAID → v3 SHIPPED

Test delivery sequence:
  E(v1) → E(v3) → E(v2) → E(v3 duplicate)
```

Tùy policy, kết quả mong đợi:

- Sau v1: projection = CREATED, version = 1.
- Khi v3 đến: **không** nhảy sang SHIPPED; pending/retry/gap được ghi nhận.
- Khi v2 đến: projection = PAID, version = 2.
- Khi v3 được replay/drain: projection = SHIPPED, version = 3.
- Khi v3 duplicate đến: version và side effects không đổi.
- Khi v2 replay đến sau v3: không quay lại PAID.

### 18.1. Hai loại thứ tự cần test riêng

**Thứ tự chuyển vào handler:** gọi trực tiếp `handler.apply(event)` theo sequence định trước. Kiểm state/version/transaction rất nhanh, deterministic nhưng không kiểm broker serialization/consumer offset.

**Thứ tự record trong broker:** gửi v1, v3, v2 trên cùng partition (hoặc lên retry topics đúng topology), chờ consumer và assert committed state. Kiểm broker/listener/ACK/retry wiring, nhưng dễ có nhiều failure modes hơn. Không suy rằng hai kiểu test chứng minh hoàn toàn cùng một ranh giới.

### 18.2. Cần quan sát outcome của từng event, không chỉ trạng thái cuối

Ví dụ test gửi E1 và E3 rất nhanh; query database thấy version 1 rồi test pass vì “state không nhảy qua 3”. Nhưng E3 có thể chưa được giao. Để tránh false positive:

1. Có test-only probe/ledger cho **event đã nhận** và **outcome bền vững** (`APPLIED`, `PENDING`, `STALE`, `DUPLICATE`).
2. Đợi signal rằng E3 đã đi qua gap path trước khi kiểm state vẫn ở v1.
3. Đợi E2 applied và E3 drained trước khi kiểm state v3.
4. Kiểm pending queue không còn event và side effects đúng số lượng.
5. Không dùng sleep fixed rồi đọc một snapshot có thể là quá sớm.

## 19. Tổ chức JUnit, Spring TestContext và PostgreSQL Testcontainers

Với Spring Boot 3.x và PostgreSQL, một bộ test handler có thể chỉ cần database container và application context đủ hẹp. Ví dụ Gradle Kotlin DSL với dependency management tương thích:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-jdbc")
    runtimeOnly("org.postgresql:postgresql")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:postgresql")
    testImplementation("org.awaitility:awaitility")
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
```

Ví dụ tọa độ theo Testcontainers Java 1.x và các phiên bản tương thích; cần đối chiếu BOM, Java/JUnit version khi dùng major mới. PostgreSQL migrations (Flyway/Liquibase) phải tạo schema thật `order_projection`, `consumer_inbox` và các tables cần kiểm. Không dùng H2 rồi tuyên bố đã kiểm PostgreSQL row locking/`ON CONFLICT`/transaction isolation.

### 19.1. Spring TestContext + dynamic PostgreSQL connection

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest(classes = OrderProjectionApplication.class)
class OrderProjectionPostgresIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("projection_it");

    @DynamicPropertySource
    static void datasource(DynamicPropertyRegistry props) {
        props.add(
            "spring.datasource.url",
            postgres::getJdbcUrl
        );
        props.add(
            "spring.datasource.username",
            postgres::getUsername
        );
        props.add(
            "spring.datasource.password",
            postgres::getPassword
        );
    }

    @Autowired
    OrderProjectionHandler handler;

    @Autowired
    JdbcTemplate jdbc;

    @Test
    void gapDoesNotSkipMissingVersion() {
        UUID tenant = UUID.randomUUID();
        UUID order = UUID.randomUUID();

        OrderEvent v1 = event(
            tenant, order, 1, EventType.ORDER_CREATED
        );
        OrderEvent v2 = event(
            tenant, order, 2, EventType.PAYMENT_CONFIRMED
        );
        OrderEvent v3 = event(
            tenant, order, 3, EventType.SHIPMENT_DISPATCHED
        );

        assertThat(handler.apply(v1))
            .isEqualTo(ApplyOutcome.APPLIED);

        assertThrows(
            GapPendingException.class,
            () -> handler.apply(v3)
        );

        assertState(tenant, order, "CREATED", 1L);

        assertThat(handler.apply(v2))
            .isEqualTo(ApplyOutcome.APPLIED);
        assertState(tenant, order, "PAID", 2L);

        assertThat(handler.apply(v3))
            .isEqualTo(ApplyOutcome.APPLIED);
        assertState(tenant, order, "SHIPPED", 3L);

        assertThat(handler.apply(v2))
            .isIn(
                ApplyOutcome.DUPLICATE,
                ApplyOutcome.STALE
            );
        assertState(tenant, order, "SHIPPED", 3L);
    }

    private OrderEvent event(
            UUID tenant,
            UUID order,
            long version,
            EventType type) {

        return new OrderEvent(
            UUID.randomUUID(),
            tenant,
            order,
            version,
            type,
            java.time.Instant.now()
        );
    }

    private void assertState(
            UUID tenant,
            UUID order,
            String state,
            long version) {

        String actualState = jdbc.queryForObject(
            """
            SELECT status
              FROM order_projection
             WHERE tenant_id = ? AND order_id = ?
            """,
            String.class,
            tenant,
            order
        );

        Long actualVersion = jdbc.queryForObject(
            """
            SELECT last_version
              FROM order_projection
             WHERE tenant_id = ? AND order_id = ?
            """,
            Long.class,
            tenant,
            order
        );

        assertThat(actualState).isEqualTo(state);
        assertThat(actualVersion).isEqualTo(version);
    }
}
```

**Đây là integration test skeleton**, dựa trên `OrderProjectionHandler` ở mục 11, `OrderProjectionApplication`/migrations và những domain records/enums cần được tạo trong dự án thật. Ví dụ `event(...)` tự tạo `eventId` mới mỗi lần, ngoại trừ event instances v1/v2/v3 được tái sử dụng khi muốn test redelivery. Sửa `event(...)` để truyền explicit ID khi test payload conflict. `OrderTransitionPolicy` phải cho `NONE → CREATED → PAID → SHIPPED`.

### 19.2. Điều đoạn test trên chứng minh

- PostgreSQL thật thực thi inbox claim, `ON CONFLICT`, transaction rollback khi gap và update projection.
- E3 không làm state nhảy v1 → v3 trước khi E2 xuất hiện.
- Sau khi E2 có mặt, E3 có thể được áp dụng và replay không quay ngược state.
- Query `JdbcTemplate` sau lời gọi Spring service quan sát committed state **nếu không có test-managed transaction bao ngoài**.

**Không tự chứng minh:** Kafka broker thực đã giao v3 trước v2, consumer group commit đúng hay durable pending queue chạy scheduler. Các ranh giới đó cần test riêng.

### 19.3. Tránh false positive do test `@Transactional`

Không đặt `@Transactional` trên JUnit method đang định chứng minh service đã **commit** rồi đọc row cùng test-managed transaction. Spring test transaction có thể rollback sau test, khiến after-commit listeners không chạy và việc đọc trong cùng transaction nhìn thấy dữ liệu chưa commit. Nếu mục tiêu là committed state, gọi handler qua Spring proxy, đợi method hoàn tất rồi đọc bằng transaction/connection độc lập. Với event processor chạy trên thread riêng, test transaction còn ít liên quan hơn.

## 20. Kiểm inbox rollback khi gặp version gap

Ví dụ ở mục 11 insert inbox trước khi kiểm version; `GapPendingException` phải làm rollback marker. Nếu marker còn tồn tại sau exception, retry v3 sẽ bị coi là duplicate và **mất transition v3**.

Một test bắt buộc:

```java
@Test
void gapRollsBackInboxMarker() {
    UUID tenant = UUID.randomUUID();
    UUID order = UUID.randomUUID();

    OrderEvent v1 = event(
        tenant, order, 1, EventType.ORDER_CREATED
    );
    OrderEvent v3 = event(
        tenant, order, 3, EventType.SHIPMENT_DISPATCHED
    );

    handler.apply(v1);

    assertThrows(
        GapPendingException.class,
        () -> handler.apply(v3)
    );

    Long markerCount = jdbc.queryForObject(
        """
        SELECT COUNT(*)
          FROM consumer_inbox
         WHERE consumer_name = ?
           AND event_id = ?
        """,
        Long.class,
        "order-read-model-v1",
        v3.eventId()
    );

    assertThat(markerCount).isZero();
}
```

Đây là test của **retry-without-ACK strategy**. Nếu thiết kế dùng **durable pending queue + ACK**, test mong event v3 có pending row đã commit và **không được** kỳ vọng inbox trống theo cùng cách; cần chọn semantics rõ cho `RECEIVED`/`PENDING`/`APPLIED`.

### 20.1. Nếu database đã lưu pending, marker mang nghĩa gì?

Một inbox row với `result='PENDING'` có thể cho biết consumer đã **nhận** event nhưng chưa **áp dụng**. Nếu handler kiểm `eventId` tồn tại rồi return ngay, sự kiện sẽ không bao giờ chuyển từ pending thành applied. Cần state machine cho processing record:

```text
RECEIVED -> PENDING_MISSING_VERSION -> APPLYING -> APPLIED
                        |                  |
                        +-> QUARANTINED     +-> FAILED_RETRYABLE
```

Áp dụng pending event phải nhìn vào `processing status`, không chỉ `exists(eventId)`. Unique constraint vẫn bảo vệ concurrent inserts nhưng không được biến pending marker thành “đã hoàn tất nghiệp vụ”.

## 21. Test duplicate, stale và conflicting events tách riêng

Có ba test khác nhau, đều cần:

### 21.1. Duplicate chính eventId

- Send E2 hai lần với **cùng eventId, aggregateVersion, payload**.
- Assert E2 áp dụng một lần, lastVersion không tăng lần hai.
- Nếu transition tạo outbox side effect, downstream outbox row chỉ có một logical notification.
- Nếu test broker, chờ cả hai deliveries được xử lý, không chỉ chờ state đầu tiên.

### 21.2. Stale event khác eventId

- Apply E1, E2, E3.
- Gửi một legacy/replay E2b với new eventId nhưng version 2.
- Kỳ vọng projection vẫn v3 và không tạo side effect thêm.
- Dùng `applied_order_versions` để biết E2b là một record sai identity hay một historical event hợp lệ khác nếu contract cho phép.

### 21.3. Same version, conflicting payload

- Apply E2 với `paymentId=A`.
- Gửi E2b với `aggregateVersion=2` nhưng `paymentId=B` hoặc khác event type.
- Kỳ vọng integrity conflict được phát hiện, không chỉ `return STALE`.
- Assert conflict diagnostic/metric/DLT hoặc audit record theo policy.
- Không cập nhật state, không phát side effect B.
- Không lưu cả hai như những “đã áp dụng” versions độc lập.

**Quan trọng:** sample `OrderProjectionHandler` ở mục 11 cần thêm bảng `applied_order_versions` hoặc truy vấn event history để đáp ứng case conflict này. Một test thất bại ở đây là **tín hiệu cần mở rộng thiết kế**, không phải lý do nới assertion.

## 22. Kiểm concurrency và optimistic locking bằng PostgreSQL thật

Hai consumers độc lập có thể gọi handler với **cùng event** hoặc hai events cạnh tranh cho cùng aggregate. Không dùng mock repository để khẳng định database lock/CAS hoạt động.

Ví dụ đồng thời hai threads gọi E2:

```java
@Test
void concurrentDuplicateDoesNotApplyTwice()
        throws Exception {

    UUID tenant = UUID.randomUUID();
    UUID order = UUID.randomUUID();
    OrderEvent created = event(
        tenant, order, 1, EventType.ORDER_CREATED
    );
    OrderEvent paid = event(
        tenant, order, 2, EventType.PAYMENT_CONFIRMED
    );

    handler.apply(created);

    ExecutorService executor =
        Executors.newFixedThreadPool(2);

    CountDownLatch start = new CountDownLatch(1);

    try {
        Future<ApplyOutcome> first =
            executor.submit(() -> {
                start.await();
                return handler.apply(paid);
            });

        Future<ApplyOutcome> second =
            executor.submit(() -> {
                start.await();
                return handler.apply(paid);
            });

        start.countDown();

        ApplyOutcome a = first.get(10, TimeUnit.SECONDS);
        ApplyOutcome b = second.get(10, TimeUnit.SECONDS);

        assertThat(java.util.List.of(a, b))
            .containsExactlyInAnyOrder(
                ApplyOutcome.APPLIED,
                ApplyOutcome.DUPLICATE
            );

        assertState(tenant, order, "PAID", 2L);

    } finally {
        executor.shutdownNow();
    }
}
```

Kỳ vọng `APPLIED` và `DUPLICATE` giả định helper `apply` đã implement đúng inbox unique constraint, không có thêm transient exception từ DB pool/timeouts. Với lỗi lock timeout hoặc deadlock tùy tải, một policy retry có thể cần thiết; test vẫn phải kết luận **một logical effect** và không báo “đúng” nếu một thread lỗi nhưng test bỏ qua future.

Đồng bộ start bằng latch giúp tăng khả năng va chạm nhưng không cam kết cả hai threads đứng đúng trước câu SQL. Nếu cần tái tạo race ở điểm cụ thể, dùng test-only barriers/hook hoặc PG advisory-lock orchestration trong **database container riêng** với timeout hữu hạn. Không dùng `Thread.sleep(20)`.

### 22.1. Chuyển trạng thái v2 và v3 concurrent

Đồng thời gửi v2 và v3 khi current v1:

- Nếu v3 đến trước, nó phải được pending/retry, không nhảy state.
- Nếu v2 đến trước, v3 có thể apply ngay sau.
- Với cả hai interleavings, cuối cùng phải hội tụ về v3 nếu events được delivered/durable và retry/reconcile hoàn tất.
- Không chỉ assert state cuối mà bỏ qua một transient side effect không hợp lệ trong quá trình xử lý.

Đây là **convergence property** quan trọng hơn sự may rủi của lịch thread trong một lần chạy.

## 23. Kafka Testcontainers: kiểm cả listener và broker tiến độ

Khi muốn kiểm đường Kafka thật, bổ sung Spring Kafka và Testcontainers module tương thích:

```kotlin
dependencies {
    implementation("org.springframework.kafka:spring-kafka")
    testImplementation("org.springframework.kafka:spring-kafka-test")
    testImplementation("org.testcontainers:kafka")
}
```

Dưới đây là cấu hình Testcontainers Java 1.x minh họa; ở các major versions mới, package/class và image support có thể khác, cần dùng BOM/class đúng version:

```java
@Testcontainers
@SpringBootTest(classes = OrderProjectionApplication.class)
class OrderProjectionKafkaIT {

    @Container
    static final PostgreSQLContainer<?> db =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("projection_kafka_it");

    @Container
    static final KafkaContainer kafka =
        new KafkaContainer(
            DockerImageName.parse(
                "confluentinc/cp-kafka:7.6.1"
            )
        );

    @DynamicPropertySource
    static void infra(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", db::getJdbcUrl);
        registry.add("spring.datasource.username", db::getUsername);
        registry.add("spring.datasource.password", db::getPassword);
        registry.add(
            "spring.kafka.bootstrap-servers",
            kafka::getBootstrapServers
        );
    }

    @Autowired
    KafkaTemplate<String, String> kafkaTemplate;

    @Autowired
    JdbcTemplate jdbc;

    // Ứng dụng phải có KafkaAdmin/topic, listener,
    // decoder, projection handler và migration thật.
}
```

Các domain classes, KafkaAdmin/topic và test lifecycle phải tồn tại, không thể compile skeleton độc lập mà thiếu cấu hình. Kafka listener cần có policy **gap handling** rõ:

- Với **retry model**, không cho offset commit khi gap chưa giải quyết, nhưng test gửi v3 trước v2 trên cùng partition có thể bị block. Cần retry topology có khả năng nhận v2 hoặc reconciliation khác.
- Với **durable-buffer model**, listener ghi E3 vào `pending_order_events` rồi trả success; offset có thể tiến. E2 áp dụng xong kích hoạt drain E3.
- Với **full snapshot model**, chỉ nhảy gap khi snapshot chứa đủ state và business cho phép.

### 23.1. Test v1, v3, v2 qua broker với durable pending

Ví dụ logic cho một listener đã triển khai `acceptOrBuffer(event)`:

```java
String topic = "orders.events.v1";
String key = orderId.toString();

kafkaTemplate.send(topic, key, json(v1))
    .get(10, TimeUnit.SECONDS);

kafkaTemplate.send(topic, key, json(v3))
    .get(10, TimeUnit.SECONDS);

await().atMost(Duration.ofSeconds(10))
    .untilAsserted(() -> {
        assertThat(pendingCount(v3.eventId()))
            .isEqualTo(1);
        assertState(tenantId, orderId, "CREATED", 1L);
    });

kafkaTemplate.send(topic, key, json(v2))
    .get(10, TimeUnit.SECONDS);

await().atMost(Duration.ofSeconds(20))
    .untilAsserted(() -> {
        assertState(tenantId, orderId, "SHIPPED", 3L);
        assertThat(pendingCount(v3.eventId()))
            .isZero();
        assertThat(outboxCount(orderId, "OrderShipped"))
            .isEqualTo(1);
    });
```

`json(...)`, `pendingCount(...)` và `outboxCount(...)` là **test helpers giả định**, và listener cần được thiết kế theo buffer strategy ở mục 12. Đoạn này chỉ có ý nghĩa nếu test đã xác minh E3 thực sự đi qua pending path trước khi gửi E2; nếu không, test có thể pass do timing may mắn.

### 23.2. Đừng dùng “DB state = v1” làm bằng chứng v3 đã được nhận

Nếu test gửi v3 rồi thấy state v1, có thể consumer chưa poll v3. Cần pending row/probe cho E3 hoặc một marker xác nhận **outcome bền vững**. Tương tự, khi nhận v3 sau khi E2 đã apply, state v3 không chứng minh một duplicate sau đó đã được xử lý: chờ completion của lần delivery cần kiểm.

### 23.3. Startup/assignment/offset trong CI

Kafka container ready không đảm bảo consumer group đã được assigned partition. Chờ test listener readiness/assignment hoặc dùng Spring Kafka test utilities phù hợp. `auto-offset-reset=earliest` chỉ tác dụng khi group chưa có committed offset; không tự rewind group mỗi test. Nếu test-owned broker/class có topic mới, group IDs có thể cố định trong suite; nếu broker được CI workers chia sẻ, topic/group cần namespace/ownership độc lập.

## 24. Retry, DLT và các bước khôi phục

Một event v4 đến khi projection v1 có thể là transient gap; một event `PaymentConfirmed` bất hợp lệ sau `REFUNDED` có thể là domain conflict cần điều tra. Không nên đưa cả hai vào cùng một retry loop vô hạn.

| Phân loại | Ví dụ | Đường xử lý |
|---|---|---|
| Gap có khả năng sớm được lấp | v3 tới trước v2 | Buffer/retry có budget và metric |
| Dependency transient | Database tạm unavailable | Backoff/retry có giới hạn |
| Duplicate hợp lệ | Same event ID/payload | No-op + commit progress |
| Stale snapshot | Event version cũ hơn current | Không overwrite; audit nếu cần |
| Integrity conflict | Same version nhưng payload khác | Quarantine/alert, không auto pick winner |
| Invalid transition | `CANCELLED → PAID` không có compensation rule | Reconciliation/compensating flow |
| Schema không hỗ trợ | Unknown required field/enum | DLT/compatibility handling |
| Missing source event kéo dài | v2 chưa bao giờ được publish | Fetch source truth/backfill/incident |
| Replay sau inbox retention | Event cũ được nhìn như mới | Business uniqueness/version guard |

### 24.1. DLT không phải dấu hiệu “đã xử lý xong”

Khi event vào dead-letter topic/queue, có nghĩa workflow cần vận hành tiếp. Bản ghi cần giữ identity, aggregate/version, original topic/offset nếu phù hợp, exception category, schema version và correlation ID. DLT có retention, quyền truy cập và redrive policy. Re-drive phải giữ logical eventId/version nếu nó vẫn là cùng sự kiện.

Nếu consumer commit main-topic offset sau khi DLT publish **thất bại**, có rủi ro mất event. Test cần kiểm recoverer/ack semantics của Spring Kafka version tương ứng thay vì giả định DLT luôn thành công.

### 24.2. Không để một aggregate lỗi chặn tất cả aggregates

Nếu v3 của order A bị gap, consumer không nhất thiết phải block events của order B mãi mãi. Cần lựa chọn:

- Một aggregate partitioning/routing policy nếu scale đủ.
- Durable pending per aggregate.
- Retry topic có backoff và correlation/sequence.
- Quarantine + reconciliation worker.
- Alert khi một aggregate pending quá lâu.

Đổi lại, xử lý out-of-order qua retry topics đòi **version guard** mạnh hơn vì retry path thường không giữ relative order của main topic.

## 25. Eventual consistency là điều cần đo được

Một projection nhận events sau một thời gian không nhất thiết phải cập nhật **tức thì** khi API source transaction vừa commit. Nhưng “eventual” không có nghĩa có thể chờ vô hạn và bỏ qua SLA.

Một hệ thống cần xác định:

- **Consistency boundary**: sau source DB commit, khi nào read model được phép stale?
- **Convergence condition**: khi mọi events bắt buộc đã tới, projection cuối có đúng không?
- **Staleness budget**: tối đa bao lâu được phép chậm theo contract/service-level objective?
- **Gap detection deadline**: khi thiếu version bao lâu thì retry/fetch/quarantine?
- **Recovery**: consumer restart, replay và reconciliation có phục hồi được không?
- **User-facing semantics**: API trả `202 Accepted`, `PENDING`, phiên bản read model hoặc retry advice thế nào?

### 25.1. Test convergence thay vì chờ một thời điểm tuyệt đối

Với Awaitility:

```java
await()
    .atMost(Duration.ofSeconds(20))
    .pollInterval(Duration.ofMillis(100))
    .untilAsserted(() -> {
        ProjectionRow current =
            projectionRepository.find(tenantId, orderId);

        assertThat(current.lastVersion())
            .isEqualTo(4L);
        assertThat(current.status())
            .isEqualTo(OrderState.DELIVERED);
    });
```

Bài này quan sát state cuối trong bounded deadline và sẽ fail nếu projection không hội tụ. Nhưng nó **không tự chứng minh không có trạng thái sai tạm thời**. Nếu contract cấm `DELIVERED → SHIPPED` trong bất cứ thời điểm nào, cần thêm audit/transition history hoặc invariant enforcement tại database, rồi assert không có update sai; polling chỉ nhìn state cuối có thể bỏ sót transient regressions.

### 25.2. Không giải quyết flaky bằng cách tăng timeout vô hạn

Nếu một suite thỉnh thoảng cần 60 giây vì consumer restart, tăng timeout từ 5 lên 120 giây có thể che bug assignment, retry storm hoặc deadlock. Cần log event IDs, received/applied version, pending queue age, consumer lag, transaction errors và DLT outcomes để biết vì sao không hội tụ.

**Không chọn một con số SLA tùy tiện như sự thật của mọi hệ thống.** Ví dụ `20 giây` ở snippets chỉ là timeout test; production SLO phải dựa vào yêu cầu nghiệp vụ và capacity.

## 26. Xác minh “không quay ngược” bằng lịch sử transitions

Projection hiện tại chỉ chứa state cuối; một handler có thể ghi sai `PAID` sau `DELIVERED` rồi nhanh chóng sửa lại `DELIVERED`. Nếu test chỉ query cuối, bug sẽ bị bỏ sót.

Có thể dùng audit table/test observer:

```sql
CREATE TABLE projection_transitions (
    tenant_id UUID NOT NULL,
    order_id UUID NOT NULL,
    from_version BIGINT NOT NULL,
    to_version BIGINT NOT NULL,
    from_status VARCHAR(40) NOT NULL,
    to_status VARCHAR(40) NOT NULL,
    event_id UUID NOT NULL,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, order_id, to_version)
);
```

Nếu ứng dụng cần audit thật, hãy ghi transition row **cùng transaction** với projection update. Khi test tạo v1,v3,v2 và replay:

```text
Expected committed transitions:
  NONE(v0) -> CREATED(v1)
  CREATED(v1) -> PAID(v2)
  PAID(v2) -> SHIPPED(v3)

Not allowed:
  CREATED(v1) -> SHIPPED(v3)
  SHIPPED(v3) -> PAID(v2)
  SHIPPED(v3) -> SHIPPED(v3) với side effect thứ hai
```

Test có thể query `projection_transitions` để assert **exact sequence**. Nếu không cần bảng audit production, sử dụng test-only transition probe trong handler nhưng phải rõ probe không bền vững nếu process chết; với bug sau crash, DB audit tốt hơn.

## 27. Event-time windows và late data trong stream processing

Có một nhóm bài toán khác cũng gọi là **late event**: tổng hợp dữ liệu theo cửa sổ thời gian. Ví dụ cần đếm orders được tạo trong khoảng 10:00–10:05 theo event time, dù message tới lúc 10:12.

```text
Event A: occurredAt=10:01, arrivedAt=10:02
Event B: occurredAt=10:04, arrivedAt=10:12
Event C: occurredAt=10:06, arrivedAt=10:07

Window [10:00,10:05):
  A và B đều thuộc cửa sổ này theo event time,
  dù B đến sau cả C.
```

Một stream processor phải định nghĩa **grace/allowed lateness** và điều gì xảy ra khi cửa sổ được xem là đã đóng:

- Trong grace period: chấp nhận late record và cập nhật window result.
- Ngoài grace: drop/quarantine hoặc phát correction/recalculation theo policy.
- Khi cần kết quả “final” để phát báo cáo: chọn thời điểm finalize và cách sửa lại kết quả về sau.

### 27.1. Kafka Streams stream time khác wall-clock

Kafka Streams có stream-time semantics theo task/records timestamps; không được đồng nhất với đồng hồ tường hoặc một global watermark bất biến cho mọi partitions. Khi test window/grace, phải đặt **record timestamp** đúng với timestamp extractor/topology, không chỉ sửa `occurredAt` trong JSON rồi đoán Kafka Streams sẽ dùng nó.

`TopologyTestDriver` thích hợp để kiểm topology và timestamp behavior có kiểm soát; Kafka Testcontainers cần cho một số bài kiểm runtime/broker thật. Không lấy một test driver xanh làm bằng chứng Kafka group/rebalance/TLS hoạt động.

### 27.2. Không trộn window lateness với aggregate transition

Một `OrderShipped` cũ có thể vẫn cần cập nhật báo cáo historical windows nhưng không được làm order projection quay từ `DELIVERED` về `SHIPPED`. Analytics consumer và state machine consumer có **hai chính sách khác nhau**:

| Consumer | Chính sách late event |
|---|---|
| Order projection | Version + state transition, không rollback status |
| Analytics window | Grace, correction và event time |
| Billing ledger | Event/payment identity + consistency invariants |
| Notification | Transition mới được commit + idempotent delivery |
| Audit | Lưu sự kiện lịch sử, đối chiếu occurred/received times |

Đừng áp dụng một global cutoff theo timestamp để loại events trên tất cả consumers.

## 28. Metrics và observability cho distributed consistency

Một consumer group có Kafka lag bằng 0 nhưng projection vẫn sai nếu còn pending gap trong database hoặc có events nằm ở DLT.

| Metric/observation | Giúp trả lời |
|---|---|
| `events_received_total` | Consumer có nhận deliveries không? |
| `events_applied_total` | Có bao nhiêu state transitions thực sự commit? |
| `events_duplicate_total` | Redelivery/replay nhiều thế nào? |
| `events_stale_total` | Bao nhiêu versions cũ đến sau state mới? |
| `events_gap_total` | Bao nhiêu missing-sequence conditions? |
| `events_conflict_total` | Same ID/version nhưng payload khác? |
| `pending_event_count` | Bao nhiêu events đang chờ? |
| `oldest_pending_age_seconds` | Có aggregate nào bị kẹt quá SLA? |
| `projection_version_lag` | Source version khác applied version bao xa? |
| `outbox_pending_age_seconds` | Producer/relay publish chậm? |
| `reconciliation_failures_total` | Recovery có thất bại lặp lại? |
| `transition_rejections_total` | Domain policy chặn events nào? |
| `convergence_duration_seconds` | Sau source commit, read model hội tụ bao lâu? |

Không dùng `orderId` hoặc `eventId` làm metrics labels vì cardinality cao; chúng phù hợp trong structured logs/traces có retention và redaction thích hợp. Ghi incoming version, expected version, current version, event type, outcome, retry attempt, Kafka topic/partition/offset và correlation ID để điều tra.

### 28.1. Những cảnh báo quan trọng

- Gap tồn tại vượt thời gian nghiệp vụ cho phép.
- Pending queue hoặc DLT tăng dù Kafka group lag thấp.
- Nhiều same-version/different-payload conflicts.
- Consumer retry storm làm aggregate khác bị block.
- Replay tạo lại outbox side effects không được phép.
- Source và projection versions chênh lệch lâu.
- Khách hàng quan sát state quay ngược (nếu invariant cấm).

Không báo động mọi stale event như một lỗi production: replay/backfill có chủ đích có thể tạo nhiều stale events hợp lệ; cần phân loại theo context vận hành.

## 29. Cô lập fixture và hạ tầng khi CI chạy song song

Consistency tests có state trong PostgreSQL projection/inbox/pending/outbox, Kafka topic/group/offsets, background reconciliation worker và cả Spring cached context. Mỗi scope phải có **owner**.

| Resource | Quy tắc fixture | Cleanup |
|---|---|---|
| `tenantId`/`orderId` | UUID riêng per scenario | Xóa rows theo IDs sở hữu |
| `eventId` | ID mới per logical event, giữ nguyên khi retry | Inbox/audit theo IDs |
| `aggregateVersion` | Chuỗi theo một aggregate duy nhất | Không dùng version global |
| Kafka topic | Test-owned nếu shared broker | Delete chỉ khi thuộc ownership |
| Kafka group | Tách nếu muốn independent consumers | Không reset offsets group khác |
| PostgreSQL database | Container riêng hoặc schema/test rows riêng | Teardown/owner-scoped delete |
| Reconciliation scheduler | Có thể tạm dừng/dẫn lệnh theo test scope | Stop trước cleanup |
| Probe/fault hook | Cấu hình theo event ID | Reset sau terminal outcome |
| Outbox relay | Test-owned process/container | Dừng trước xóa rows |
| Redis/HTTP fake | Namespace/port động | Teardown theo invocation |
| Spring context | Connection tới containers còn sống | Close/cache đúng lifecycle |

### 29.1. Không dùng chung topic/group cố định khi không chủ ý

Nếu bốn workers dùng broker chung với `orders.events.v1` và `order-read-model-v1`, partition assignment có thể khiến worker A xử lý record của B. UUID khác giúp nhận biết data nhưng không ngăn listener chạm dữ liệu của worker khác trước khi filter. Ưu tiên broker container riêng hoặc topic/group riêng với application properties tương ứng.

### 29.2. Cleanup sau khi writers đã dừng

1. Đợi expected applied/pending/terminal states.
2. Stop test-owned listener, relay, retry/drain scheduler.
3. Cleanup PostgreSQL rows theo `tenantId`/`orderId`/`eventIds`, giữ FK order.
4. Reset fault probes và metrics theo invocation.
5. Hủy test-owned topics/containers nếu có.
6. Không `TRUNCATE` shared tables hay xóa offsets của group worker khác.

`@Transactional` trên test method không rollback transaction do listener thread riêng commit. `@DirtiesContext` chỉ quản lý Spring context cache, không xóa committed messages/rows.

### 29.3. Container lifecycle và Spring context cache

Một `@Container static` thường có vòng đời JUnit class, trong khi Spring TestContext có thể cache `ApplicationContext` qua classes. Nếu cached DataSource/Kafka client trỏ tới mapped port của container đã stop, chạy riêng từng class có thể xanh nhưng cả suite lỗi. Cần container sống ít nhất bằng context tương ứng hoặc không reuse context sau khi container dừng. Tránh chữa bằng sleep/tăng timeout.

## 30. Ma trận kiểm thử event late/out-of-order

| ID | Tình huống | Bằng chứng cần có |
|---|---|---|
| D01 | v1→v2→v3 theo thứ tự | Projection version 3, state hợp lệ |
| D02 | v3 đến trước v2 | Không nhảy gap hay tạo side effect sớm |
| D03 | v2 đến sau khi v3 pending | Drain v3, hội tụ state cuối |
| D04 | Replay v2 sau state v3 | Không quay về PAID |
| D05 | Duplicate cùng `eventId` | Inbox dedupe, side effect một lần |
| D06 | Same version, different eventId | Integrity policy rõ, không chọn ngẫu nhiên |
| D07 | Same eventId, payload khác | Detect conflict, không overwrite |
| D08 | Event thiếu version/ID | Validation/quarantine |
| D09 | Timestamp rất cũ, version mới | Xử lý theo version/domain policy |
| D10 | Timestamp mới, version cũ | Không overwrite do last-write-wins |
| D11 | Gap exception trong transaction | Inbox marker rollback |
| D12 | ACK sau buffer commit | Pending row bền vững |
| D13 | Consumer restart khi có pending | Drain tiếp, không mất event |
| D14 | Two drain workers | Một transition committed |
| D15 | Two handlers same event concurrent | Unique constraint + CAS đúng |
| D16 | v2/v3 concurrent | Interleavings hội tụ, không bỏ v2 |
| D17 | Outbox publish v3 trước v2 | Consumer gap detection |
| D18 | Outbox relay republish v3 | Stable IDs, không duplicate |
| D19 | Retry topic trễ hơn main topic | Stale/gap policy đúng |
| D20 | DB rollback giữa inbox/projection | Không còn partial effect |
| D21 | Commit xong rồi offset fail | Redelivery idempotent |
| D22 | Gap quá thời gian budget | Reconcile/DLT và alert |
| D23 | Replay history đầy đủ | Projection đúng, không gửi lại payment/email |
| D24 | Schema v1 event replay vào consumer mới | Upcaster/compatibility đúng |
| D25 | Correction event mới | Version, audit, causation chính xác |
| D26 | Payment callback muộn sau cancel | Compensating flow hợp lệ |
| D27 | Two aggregate causal dependencies | Saga chờ prerequisite |
| D28 | Stream window late trong grace | Window được cập nhật |
| D29 | Stream window ngoài grace | Drop/quarantine/correction theo contract |
| D30 | Kafka lag thấp nhưng pending cao | Observability phát hiện |
| D31 | Stale transition rồi nhanh chóng được sửa | Audit bắt regression tạm thời |
| D32 | 4 CI workers song song | Không chia sẻ fixtures ngoài ý muốn |
| D33 | Cached context trỏ container dừng | Lifecycle lỗi được ngăn |
| D34 | DLQ/replay với business uniqueness | Không tạo effect thứ hai |
| D35 | HTTP webhook duplicate/out-of-order | Version/business idempotency đúng |

Bắt đầu với D01–D08, D11–D16; bổ sung Kafka/outbox D17–D21; vận hành/replay D22–D35 theo rủi ro và hạ tầng có sẵn. Không cần tạo một bài end-to-end lớn cho mỗi biến thể pure state machine.

## 31. Chẩn đoán nhanh lỗi phân tán

| Triệu chứng | Nghi ngờ | Kiểm chứng |
|---|---|---|
| Order quay từ DELIVERED về SHIPPED | Handler ghi theo arrival order | Transition audit + `last_version` |
| v3 bị drop dù v2 sau đó đến | Gap bị ACK mà không có pending durable | Inbox/pending/error handler |
| Kafka offsets đúng nhưng DB commit đảo | Async executor/transactions riêng | Process completion order |
| Kafka cùng key vẫn đảo business order | Outbox publish concurrency/retry topic | Source versions vs broker offsets |
| Bảng projection version nhảy 1→4 | Chỉ kiểm incoming > current | Delta/snapshot contract |
| Event version cũ nhưng notification được gửi lại | Side effect phát trước version check/commit | Outbox rows, provider key |
| Same version payload khác không báo lỗi | Stale branch bỏ qua conflicts | Applied version history/hash |
| Kafka lag 0 nhưng UI stale | Pending/DLT/relay lag | Pending oldest age, source version |
| Consumer bị kẹt mãi ở một event | Retry loop không có budget | Error handler/DLT policy |
| Replay lại tạo payment | Rebuild không tách external effect | Idempotency/replay mode |
| Late correction không được áp dụng | Lọc theo timestamp | New aggregate version/causation |
| Order A gap làm Order B đứng yên | Retry chặn partition | Buffer/retry topology |
| Suite lỗi khi chạy song song | Topic/group/fixture/context collision | Per-worker ownership |
| Context reuse báo Connection refused | Container đã stop | Context/container lifetime |
| Event cũ sau 90 ngày được coi mới | Inbox retention quá ngắn | Business unique/version guard |
| Hai aggregates dùng số version để so sánh | Sai scope sequence | Saga/correlation/prerequisites |

**Trình tự debug:** lấy aggregate ID/tenant, đọc source version, projection version và transition audit, đối chiếu event IDs/versions/timestamps, đọc outbox/topic/partition/offset, kiểm inbox/pending/DLT, xác minh transaction outcomes và business side effects, rồi mới thay retry/timeout configuration. Không dùng timeout tăng dài như cách che lỗi nguồn.

## 32. Thực hành: v3 đến trước v2 khi xây Order read model

**Bối cảnh:** source tạo events `OrderCreated(v1)`, `OrderPaid(v2)` và `OrderShipped(v3)`. Kafka consumer xây read model trong PostgreSQL và ghi outbox email sau transition đúng. Có pending store và một reconciler drain theo aggregate.

### 32.1. Given–When–Then

```text
Given:
  Kafka/PostgreSQL Testcontainers đã chạy và migrations xong.
  Order O, tenant T, event IDs E1/E2/E3 là fixtures riêng.
  Projection ban đầu NONE(version 0).
  Source/version authority đã commit v1,v2,v3 theo thứ tự.

When:
  Gửi E1 và đợi APPLIED(v1).
  Gửi E3 trước E2 và đợi PENDING(v3).
  Kiểm projection vẫn CREATED(v1).
  Gửi E2 và đợi v2 APPLIED + v3 drained.
  Replay E3, E2 lần nữa.

Then:
  Projection cuối SHIPPED(version 3).
  Transition history có đúng 3 transitions theo version.
  Không có CREATED→SHIPPED hoặc SHIPPED→PAID.
  Không có duplicate outbox/email effects.
  Inbox/pending thể hiện terminal outcomes đúng.
  Consumer không chặn vô hạn events của order khác.
```

### 32.2. Biến thể bài tập

**A. Same-version conflict:** tạo E2b version 2 với paymentId khác và event ID mới, assert conflict alert/quarantine, không ghi đè.

**B. Cancel và payment muộn:** khi order CANCELLED mà Payment aggregate gửi callback muộn, dùng Saga quyết định refund/compensation thay vì chuyển order sang PAID vô điều kiện.

**C. Rebuild:** xóa **chỉ** projection test-owned, replay E1–E3, assert state cuối đúng nhưng không tạo external payment/email calls.

**D. Crash khi pending:** sau E3 được buffer bền vững, restart consumer và drain E2 rồi E3, kiểm pending không mất.

**E. Missing v2 vĩnh viễn:** hết gap deadline, assert reconciliation query/source fetch hoặc DLT; không để test treo.

**F. Concurrent:** cho v2/v3 tới gần đồng thời, assert state vẫn hội tụ với mọi interleavings quan sát được.

### 32.3. Tiêu chí chấp nhận

- E3 thực sự đã tới **gap branch** trước khi gửi E2; không suy từ trạng thái v1 đơn thuần.
- Assertions đọc committed DB state sau transaction boundary.
- Có audit check cho **absence of forbidden transient transitions**.
- Broker test có readiness, timeout, logging và cleanup rõ.
- UUID/event IDs được reuse đúng cho replay, không vô tình tạo logical event khác.
- Không đụng dữ liệu/test topics của workers khác.
- Bài test có thể lặp lại và chạy song song mà không phụ thuộc thứ tự methods.

## 33. Câu hỏi tự đánh giá

1. Vì sao nhận sự kiện sau không đồng nghĩa sự kiện mới hơn?
2. `occurredAt`, `committedAt` và `receivedAt` khác nhau như thế nào?
3. Kafka bảo đảm thứ tự ở phạm vi nào? Tại sao same partition key chưa đủ?
4. Khi v3 đến ở state v1, tại sao `incomingVersion > currentVersion` không đủ?
5. Full-state snapshot khác delta event thế nào khi có gap?
6. Vì sao không dùng enum ordinal hoặc last-write-wins cho mọi domain?
7. `aggregateVersion` và `eventId` giải quyết hai vấn đề khác nhau ra sao?
8. Một source phải cấp aggregate version nguyên tử như thế nào?
9. Vì sao outbox relay có thể publish v3 trước v2 dù DB commit đúng?
10. Buffer event rồi ACK cần đảm bảo điều gì để không mất event khi crash?
11. Inbox marker được commit trước gap processing có thể gây mất event vì sao?
12. `SELECT FOR UPDATE`/optimistic CAS hỗ trợ concurrency ra sao?
13. Rows affected = 0 trong conditional UPDATE có bao nhiêu khả năng nguyên nhân?
14. Same-version/different-payload cần được xử lý thế nào?
15. Vì sao một stale event vẫn có thể quan trọng với consumer khác?
16. Khi correction event đến muộn, nên cấp version mới hay sửa bytes lịch sử?
17. Vì sao replay read model không được gửi lại external side effects?
18. Event-time window và state machine có cùng chính sách lateness không?
19. Kafka Streams stream time có phải wall-clock toàn hệ thống không?
20. Hai aggregates có thể so version số học trực tiếp không?
21. Saga cần lưu prerequisite/causal information nào?
22. Tính commutative có đồng nghĩa idempotent không?
23. Vì sao Kafka consumer lag bằng 0 không chứng minh read model hội tụ?
24. Vì sao chỉ poll state cuối có thể bỏ sót transient regression?
25. Làm sao kiểm E3 đã thực sự vào pending branch trước khi E2 được gửi?
26. `@Transactional` trên JUnit test có chứng minh listener thread đã commit không?
27. Vì sao shared topic/group giữa CI workers vẫn nguy hiểm dù event IDs là UUID?
28. Cần dừng những background processes nào trước cleanup?
29. IdP/Redis/payment provider có thể làm distributed consistency khó hơn như thế nào?
30. Khi missing event không bao giờ xuất hiện, hệ thống nên có recovery policy gì?

## 34. Checklist kiểm thử cuối bài

- [ ] Có source authority và aggregate version semantics rõ ràng.
- [ ] `eventId` được giữ nguyên qua retry/replay/outbox publish.
- [ ] Không so aggregate versions giữa các aggregates khác nhau.
- [ ] Phân biệt event time, processing time và commit/publish time.
- [ ] Không dùng timestamp/LWW thay thế state machine khi domain không cho phép.
- [ ] Có bảng transitions hợp lệ và test các nhánh không hợp lệ.
- [ ] Source DB version update và outbox insert cùng transaction.
- [ ] Không nhảy gap tùy tiện cho delta events.
- [ ] Inbox dedupe theo consumer/event identity phù hợp.
- [ ] Same-version/different-payload conflict được nhận diện.
- [ ] Có strategy gap rõ: retry, durable buffer, snapshot hoặc reconcile.
- [ ] Nếu ACK sau buffer, pending store phải bền vững và có recovery.
- [ ] Nếu gap exception, inbox marker phải rollback.
- [ ] Có unique constraint/row lock/CAS chống concurrent apply sai.
- [ ] Side effect gắn với transition đã commit, không chạy trước version guard.
- [ ] Outbox relay không sinh eventId/version mới khi retry cùng logical event.
- [ ] Replay rebuild không gửi lại payment/email nếu không được contract cho phép.
- [ ] Late correction được biểu diễn có audit và causal identity.
- [ ] Saga có prerequisite/idempotency phù hợp cross-aggregate changes.
- [ ] Event-time windows có grace/late policy test riêng.
- [ ] Có metric pending oldest age, gap, stale, conflict và convergence.
- [ ] Test chờ E3 gap branch chạy, không chỉ đọc snapshot lúc consumer chưa nhận.
- [ ] Có test DB rollback của inbox marker và outbox.
- [ ] Có test concurrency dùng PostgreSQL engine thật.
- [ ] Có ít nhất một broker integration test điều khiển out-of-order delivery.
- [ ] Assertions đọc committed state, không chỉ test transaction chưa commit.
- [ ] Polling/async waits có timeout và diagnostics; không dùng sleep cố định.
- [ ] Fixture tenant/order/event IDs riêng cho từng invocation.
- [ ] Kafka topic/group có ownership, không phá data CI workers khác.
- [ ] Listeners/relays/reconciler dừng trước cleanup.
- [ ] Spring TestContext cache và container lifecycle tương thích.
- [ ] Logs/metrics không chứa secrets/PII không cần thiết.
- [ ] Tests chạy độc lập, trong suite, lặp lại và song song mà không phụ thuộc thứ tự.
- [ ] Báo cáo giới hạn rõ đã kiểm handler/DB, Kafka broker, replay hay deployment.

## Kết luận

**Một sự kiện đến muộn hoặc sai thứ tự không tự nó là lỗi; lỗi xuất hiện khi ứng dụng dùng thứ tự nhận làm thứ tự nghiệp vụ và cập nhật trạng thái trái hợp đồng.** Muốn xử lý an toàn cần aggregate identity/version bền vững, state machine rõ, phân loại duplicate–stale–gap–conflict, giao dịch và ràng buộc dữ liệu đủ mạnh, cùng chiến lược khôi phục khi thiếu phiên bản.

Ordering theo Kafka partition giảm một số trường hợp đảo thứ tự nhưng không thay thế idempotency, outbox, reconciliation hoặc causal dependencies giữa nhiều services. Timestamp hữu ích cho event-time analytics nhưng không thể tự bảo vệ order/payment/inventory state machine.

Trong **integration test**, hãy cố tình đưa v3 đến trước v2, replay sự kiện cũ, mô phỏng crash sau commit, kiểm concurrent application và audit những transitions bị cấm. Kết hợp **JUnit, Spring TestContext, Kafka/PostgreSQL Testcontainers**, các fixture có ownership rõ và bounded polling để kiểm cả trạng thái cuối lẫn side effects. Nhờ vậy bộ test phát hiện lỗi nhất quán phân tán thật mà không tự tạo ra nhiễu giữa các worker chạy song song trong CI.
