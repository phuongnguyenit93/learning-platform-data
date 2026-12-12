# Consumer inbox hoặc cơ chế chống xử lý trùng

> **Chương:** Nhất quán phân tán  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`  
> **Định hướng:** Học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài. Thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu nhằm tạo bộ test ổn định trong CI.

Một thông điệp `OrderCreated` đã được xử lý thành công vẫn có thể được broker giao lại: consumer ghi database xong rồi ứng dụng bị dừng **trước khi xác nhận offset**, listener bị rebalance, hoặc producer gửi lặp vì chưa biết lần gửi đầu có thành công hay không. Nếu mỗi lần nhận đều tạo thêm một phiếu thưởng, trừ tiền hay gửi một email, hệ thống có thể phát sinh **tác dụng phụ trùng** dù mỗi thao tác đơn lẻ đều hợp lệ.

**Consumer inbox** là một trong những cách tạo bảo đảm *mỗi sự kiện logic chỉ kích hoạt tác dụng phụ nghiệp vụ mong muốn một lần* ở một consumer cụ thể. Inbox lưu dấu sự kiện đã được xử lý vào một cơ sở dữ liệu bền vững, lý tưởng nhất là **trong cùng transaction** với thay đổi nghiệp vụ. Cùng với ràng buộc unique và chiến lược ack/retry đúng, nó giúp xử lý delivery kiểu *at-least-once* mà không giả định broker sẽ chỉ gửi đúng một bản.

Tuy nhiên, inbox không phải phép màu bảo đảm *exactly-once* cho mọi hệ thống. Khi tác dụng phụ là một HTTP call, email hoặc ghi sang database khác, cần phân tích thêm những ranh giới commit không cùng transaction. Bài học này hướng dẫn nhận diện, thiết kế, **kiểm chứng bằng PostgreSQL/Kafka thật** và diễn giải đúng phần bảo đảm còn lại.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt message **delivery**, listener **attempt**, business **effect** và broker **ack/offset commit**; giải thích vì sao chúng có thể xảy ra nhiều lần.
2. So sánh *at-most-once*, *at-least-once*, Kafka *exactly-once semantics* và **effectively-once business processing**.
3. Xác định event identity ổn định, phạm vi deduplication theo consumer và nguy cơ hai sự kiện khác nhau dùng nhầm một key.
4. Thiết kế schema `consumer_inbox` có unique constraint, ghi marker và business state trong **một PostgreSQL transaction**.
5. Viết Spring `@Transactional`, JDBC `INSERT ... ON CONFLICT DO NOTHING`, Kafka listener và xử lý exception sao cho **không ack trước commit nghiệp vụ**.
6. Kiểm thử concurrent deliveries, crash trước/sau DB commit, retry, poison messages, DLQ, khôi phục consumer và event reprocessing có kiểm soát.
7. Tách bài kiểm tra service–database, Kafka–listener–database, HTTP–outbox–Kafka và external side effects theo oracle rõ ràng.
8. Dùng JUnit 5, Spring TestContext, PostgreSQL/Kafka Testcontainers, fixture riêng và polling có timeout để tránh flaky trong CI.
9. Giải thích giới hạn lưu trữ inbox, TTL, schema evolution, tenant boundary, idempotency của API và observability.

## 1. Tình huống xuyên suốt: OrderCreated đến consumer thông báo

Giả sử Orders API nhận `POST /orders`, trong cùng một PostgreSQL transaction ghi đơn hàng và outbox event. Outbox publisher gửi `OrderCreated` tới Kafka. `NotificationConsumer` đọc event, tạo một **notification intent** trong database để một worker khác gửi thông báo cho khách hàng.

```mermaid
flowchart LR
    U["HTTP client"] --> API["Orders API"]
    API --> DB[("Orders PostgreSQL")]
    DB --> O["Outbox publisher"]
    O --> K[("Kafka: order.events")]
    K --> C["NotificationConsumer"]
    C --> T["Transaction: claim inbox + create notification intent"]
    T --> P[("Notification PostgreSQL")]
    P --> W["Notification sender"]
    W --> EXT["Email/SMS provider"]
```

**Tại sao chỉ ghi notification intent mà chưa gửi email trong transaction?** PostgreSQL có thể rollback row và inbox marker với nhau; một HTTP call gửi email **không thể rollback** cùng PostgreSQL. Vì vậy ta tách **quyết định gửi** thành bản ghi bền vững, để worker gửi thực có idempotency/retry policy riêng.

Một thông điệp:

```json
{
  "eventId": "3b580f52-4baf-46cc-812f-c94fa2afed41",
  "eventType": "OrderCreated",
  "schemaVersion": 1,
  "orderId": "57a45c1e-d05e-4de5-af73-c8739e22d511",
  "customerId": "d8453b76-812a-4dc9-b58e-6321c584ac3f",
  "occurredAt": "2026-12-12T03:00:00Z"
}
```

`eventId` được **tạo một lần** khi sự kiện logic phát sinh; khi publish lại hoặc Kafka redeliver, **giữ nguyên** `eventId`. Nếu tạo UUID mới cho mỗi lần retry, consumer không thể dùng nó để nhận diện trùng.

### Phân biệt các định danh

| Định danh | Mục đích | Có thể dùng làm deduplication key? |
|---|---|---|
| `eventId` | Danh tính của một sự kiện logic cụ thể | **Có**, khi được ổn định từ producer và đủ duy nhất trong trust boundary |
| Kafka `topic/partition/offset` | Danh tính **bản ghi vật lý** trong Kafka | Chỉ phù hợp cho replay cùng Kafka record; không phát hiện producer publish cùng event hai offset |
| `orderId` | Danh tính aggregate/order | **Không đủ** nếu cùng order có nhiều sự kiện hợp lệ như Created, Paid, Cancelled |
| `requestId`/Idempotency-Key | Chống lặp một HTTP command | Có thể map sang event ID, nhưng semantics khác với message delivery |
| `correlationId` | Truy vết toàn luồng HTTP/message | Không nên dùng làm dedup key nếu một trace chứa nhiều events |
| `consumerName` | Định danh logic từng nghiệp vụ tiêu thụ event | Nên kết hợp eventId để tách độc lập các consumer |
| `tenantId` | Phân vùng dữ liệu và quyền truy cập | Cần policy tin cậy; không tự thay thế event identity |

## 2. Ba mức bảo đảm delivery và ý nghĩa thật

### At-most-once

Ứng dụng có thể xác nhận/advance offset **trước** khi side effect bền vững, hoặc chấp nhận mất thông điệp khi failure. Một event có thể **không được xử lý** nhưng ít bị giao lại. Không phù hợp khi phải bảo đảm ghi notification/ledger.

### At-least-once

Consumer chỉ xác nhận sau khi xử lý thành công; nếu crash hoặc ack bị mất, broker có thể giao lại. **Event được thử một hoặc nhiều lần**, nên business handler phải chịu được duplicates.

### Exactly-once

Cụm từ này phải nêu rõ **phạm vi**. Kafka hỗ trợ các cơ chế producer idempotence, Kafka transactions và exactly-once processing cho các pipeline phù hợp **trong Kafka**, ví dụ read–process–write records/topics và commit offsets cùng Kafka transaction. Điều đó **không tự làm PostgreSQL, email và HTTP provider trở thành một phần Kafka transaction**.

**Effectively-once ở cấp nghiệp vụ** là mục tiêu thực dụng: nhiều message attempts nhưng database **chỉ có một tác dụng phụ logic**. Inbox + unique constraint + transaction đồng nhất có thể đạt mục tiêu đó **trong database cùng transaction**, với điều kiện implementation và tests xác nhận.

| Mức | Broker có thể giao lặp? | DB side effect có thể lặp? | Cần làm gì? |
|---|---|---|---|
| At-most-once | Ít/không chủ động retry | Có thể không thực hiện side effect | Chấp nhận mất, hoặc đổi policy |
| At-least-once, handler chưa idempotent | **Có** | **Có** | Thêm dedup/unique/business invariant |
| At-least-once + inbox/DB atomic | **Có** | **Không**, trong invariant/schema được bảo vệ | Ack sau DB commit, theo dõi và kiểm thử |
| Kafka EOS pipeline | Theo phạm vi transactional Kafka | **Có thể** nếu external DB không tham gia | Inbox/DB dedup hoặc giao thức nhất quán khác |

**Không dùng “Kafka bật enable.idempotence=true” để chứng minh consumer không xử lý trùng.** Idempotent producer chủ yếu bảo vệ hành vi producer ghi vào Kafka trong những điều kiện của giao thức; nó không đồng nghĩa dedup consumer business effects.

## 3. Vì sao consumer nhận bản sao?

```mermaid
sequenceDiagram
    participant K as Kafka broker
    participant C as Consumer thread
    participant DB as PostgreSQL
    K->>C: Deliver E, offset=41
    C->>DB: BEGIN; inbox(E) + notification(E)
    DB-->>C: COMMIT thành công
    Note over C: Process bị kill trước khi offset commit
    K->>C: Redeliver E, offset=41
    C->>DB: INSERT inbox(E) ON CONFLICT
    DB-->>C: Duplicate => 0 insert, không tạo notification mới
    C-->>K: Ack / offset commit
```

Các nguyên nhân điển hình:

- Consumer commit PostgreSQL xong nhưng chết trước khi offset được commit.
- Rebalance/restart làm consumer khác đọc lại record chưa có committed offset.
- Offset commit thất bại hoặc metadata/consumer group thay đổi.
- Producer không chắc `send` thành công nên **publish lại cùng event** ở offset mới.
- Vận hành cố ý replay topic bằng group mới hoặc seek offset cũ.
- Retry topic, delayed retry hoặc error handler chuyển lại cùng payload.
- Duplicate do upstream workflow tạo **hai events logic khác ID** cho cùng business action — loại này inbox theo eventId đơn thuần có thể không chặn được.

Một test chỉ gọi listener method **hai lần trực tiếp** có thể xác nhận code idempotent ở lớp service, nhưng chưa chứng minh Kafka broker/container redeliver, group offset/ack/rebalance hoạt động đúng. Hãy tách test theo ranh giới cần chứng minh.

## 4. Inbox là gì và khác outbox ra sao?

| Mô hình | Được ghi bởi | Giải quyết | Atomic transaction quan trọng |
|---|---|---|---|
| **Transactional outbox** | Producer/Orders service | Không mất event khi DB đã commit nhưng publish broker lỗi | Business write + outbox row trong DB producer |
| **Consumer inbox** | Consumer/Notification service | Không áp dụng một event logic hai lần khi broker giao lặp | Inbox marker + side effect DB trong DB consumer |
| **Idempotent endpoint** | HTTP provider | Một HTTP request retry không tạo hai nghiệp vụ | Idempotency record + business mutation tại provider |
| **Dedup cache (Redis)** | Consumer/cache layer | Giảm kiểm tra trùng hoặc tối ưu ngắn hạn | Không đủ nếu không atomic với durable side effect |

```mermaid
flowchart LR
    A["Orders DB TX"] --> O["Orders outbox"]
    O --> K[("Kafka")]
    K --> I["Notification inbox TX"]
    I --> N["Notification DB row"]
    N --> P["Sender / external provider"]
```

Outbox đảm bảo quan hệ **DB producer → ý định publish**; inbox đảm bảo quan hệ **một event nhận được → một thay đổi DB consumer**. Hai mô hình bổ trợ nhau nhưng **chưa tự bảo đảm external email/payment đúng một lần**. Với side effect bên ngoài, cần thêm idempotency của provider, trạng thái bền vững và/hoặc mô hình phục hồi.

## 5. Phân biệt bốn thời điểm “đã xong”

| Mốc | Bằng chứng có thể đo | Vì sao chưa đủ |
|---|---|---|
| Producer gửi `send(...)` | Future thành công/broker ack tùy cấu hình | Consumer chưa chắc đã đọc |
| Listener bắt đầu xử lý | Metric attempt/log/trace với eventId | DB transaction có thể rollback |
| Consumer DB transaction commit | Inbox marker và business row visible từ connection độc lập | Broker offset có thể chưa commit; event có thể được giao lại |
| Kafka ack/offset commit | Consumer group position/offset evidence | Không tự chứng minh DB side effect nếu ack sớm |

**Invariant trọng tâm:** một consumer đã trả thành công cho Kafka **chỉ sau khi transaction xử lý event hoàn tất**, hoặc error handling có policy rõ. Nếu ghi inbox thành công rồi ack trước khi ghi business row, crash tạo ra trạng thái “đánh dấu đã xử lý nhưng tác dụng phụ chưa có”.

## 6. Thiết kế ranh giới của consumer: nhận đúng và chỉ đúng một tác dụng phụ

Ví dụ NotificationConsumer tạo một hàng `order_notifications` cho mỗi `OrderCreated`. Chúng ta muốn:

1. Với event E hợp lệ, lần đầu tạo đúng **một** notification intent và **một** inbox marker.
2. Với E được giao lại 2, 20 hoặc 200 lần, số notification logic **vẫn là một**.
3. Nếu business write thất bại, inbox insert phải **rollback**, cho phép retry thật sự ở lần sau.
4. Nếu worker bị kill sau DB commit nhưng trước Kafka ack, redelivery phải phát hiện duplicate và hoàn tất không có side effect mới.
5. Nếu event sai schema hoặc thiếu required fields, không được giả “đã xử lý thành công”; chuyển retry/DLT theo error policy.
6. Với hai consumers khác nhau cùng đọc E để làm hai công việc khác nhau, **mỗi consumer được xử lý E một lần**.

Một consumer idempotent không đồng nghĩa tất cả events cùng `orderId` chỉ được xử lý một lần. `OrderCreated`, `OrderPaid` và `OrderCancelled` là ba business transitions khác nhau, mỗi loại cần xử lý theo event identity/version/ordering tương ứng.

### Danh tính logic của consumer

Ví dụ `notification-intent-v1`, `analytics-projector-v2`. Hai consumer cùng eventId có thể có marker riêng nếu composite key gồm `consumer_name, event_id`. Không vô tình dùng **chung consumerName** cho hai nghiệp vụ thật sự khác nhau, làm bên thứ hai bỏ qua sự kiện hợp lệ.

Ngược lại, khi deploy thêm instance của **cùng một** consumer, phải giữ **cùng consumerName và cùng dedup database**; đặt tên theo pod ID khiến mỗi instance coi cùng E là event mới, mất bảo vệ.

## 7. PostgreSQL schema: ràng buộc unique là trọng tài cuối cùng

Schema minh họa, áp dụng qua migration chính thức của dự án:

```sql
CREATE TABLE consumer_inbox (
    consumer_name TEXT NOT NULL,
    event_id UUID NOT NULL,
    aggregate_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);

CREATE INDEX idx_consumer_inbox_processed_at
    ON consumer_inbox(processed_at);

CREATE TABLE order_notifications (
    id UUID PRIMARY KEY,
    event_id UUID NOT NULL UNIQUE,
    order_id UUID NOT NULL,
    customer_id UUID NOT NULL,
    template TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

Với PostgreSQL, `PRIMARY KEY (consumer_name, event_id)` đảm bảo **hai transactions cạnh tranh cùng một key không thể cùng commit hai markers**. Ràng buộc `UNIQUE(event_id)` ở bảng notification là **defense in depth** cho side effect tương ứng, không thay thế logic phân biệt consumer nếu sau này nhiều nghiệp vụ cần nhiều effects cùng event.

Trong hệ thống multi-tenant, có thể dùng schema `(consumer_name, tenant_id, event_id)` nhưng chỉ khi **event identity/trust boundary được xác định rõ**. Nếu `eventId` được bảo đảm globally unique bởi trusted producer, thêm tenant vào key không tự làm an toàn hơn; nếu tenant claim do payload không tin cậy cung cấp, attacker có thể thay tenant để vượt dedup. Khi đó phải xác thực nguồn/ACL/tenant ownership trước khi xử lý.

**Không chỉ làm `SELECT COUNT(*)` rồi `INSERT`** để tránh trùng. Hai threads đều có thể đọc 0 trước khi một thread insert. Unique constraint + atomic insert là điểm cần thiết, kể cả khi service có thêm pre-check để tối ưu.

## 8. Thao tác atomic: claim inbox và ghi nghiệp vụ trong cùng transaction

Trong PostgreSQL, ta có thể dùng:

```sql
INSERT INTO consumer_inbox
    (consumer_name, event_id, aggregate_id)
VALUES
    ('notification-intent-v1', :eventId, :orderId)
ON CONFLICT (consumer_name, event_id) DO NOTHING;
```

Điều quan trọng là kiểm tra **số row thực sự insert**:

- `1`: transaction hiện tại nhận quyền xử lý event E; **chưa được ack ngay**, vì business effect chưa commit.
- `0`: marker cho E đã có một transaction khác commit (hoặc một transaction cạnh tranh thắng sau khi chờ unique lock); bỏ qua tác dụng phụ của E trong **consumer này**.
- SQLException khác (DB down, deadlock, lock timeout, schema error): **ném lỗi** để transaction rollback và broker có thể retry theo policy, **không** coi mọi lỗi SQL là “duplicate”.

PostgreSQL xử lý cạnh tranh trên unique index: nếu transaction A đã insert marker nhưng **chưa commit**, transaction B dùng cùng key có thể phải chờ kết quả A. Nếu A commit, B nhận conflict và không insert; nếu A rollback, B có cơ hội insert. Đây là một phần của tính atomic, nhưng cần timeout/lock/connection-pool sizing cho CI.

### Cách viết service minh họa với Spring JDBC

Giả định payload đã deserialize đúng kiểu:

```java
import java.util.UUID;
import com.fasterxml.jackson.annotation.JsonIgnoreProperties;

@JsonIgnoreProperties(ignoreUnknown = true)
public record OrderCreatedEvent(
    UUID eventId,
    UUID orderId,
    UUID customerId,
    String eventType,
    int schemaVersion
) {}
```

Record minh họa chỉ lấy những fields consumer cần; `@JsonIgnoreProperties(ignoreUnknown = true)` cho phép bỏ qua field mở rộng như `occurredAt` trong envelope ví dụ. **Không được** vì vậy bỏ validation của các trường bắt buộc hoặc cho phép một `schemaVersion` không được hỗ trợ; hệ thống yêu cầu schema strict có thể thay bằng schema registry/validator tương ứng.

Service chạy qua Spring-managed proxy và sử dụng **cùng datasource/transaction manager** cho inbox và notification:

```java
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderCreatedInboxService {
    private static final String CONSUMER = "notification-intent-v1";
    private final JdbcTemplate jdbc;

    public OrderCreatedInboxService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void apply(OrderCreatedEvent event) {
        if (event == null ||
            event.eventId() == null ||
            event.orderId() == null ||
            event.customerId() == null ||
            !"OrderCreated".equals(event.eventType()) ||
            event.schemaVersion() != 1) {
            throw new IllegalArgumentException(
                "Unsupported or invalid OrderCreated event");
        }

        int claimed = jdbc.update(
            """
            INSERT INTO consumer_inbox
                (consumer_name, event_id, aggregate_id)
            VALUES (?, ?, ?)
            ON CONFLICT (consumer_name, event_id) DO NOTHING
            """,
            CONSUMER, event.eventId(), event.orderId());

        if (claimed == 0) {
            // Event đã xử lý thành công ở consumer logic này.
            return;
        }

        jdbc.update(
            """
            INSERT INTO order_notifications
                (id, event_id, order_id, customer_id, template)
            VALUES (?, ?, ?, ?, ?)
            """,
            UUID.randomUUID(), event.eventId(),
            event.orderId(), event.customerId(), "ORDER_CREATED");

        // Transaction interceptor commit SAU KHI method trở về.
        // Không gửi email/HTTP ngay trong transaction này.
    }
}
```

### Những điều code này làm đúng

1. **Validation trước claim**: event malformed không bị đánh dấu hoàn tất.
2. **Unique claim**: 2 consumer threads không thể cùng insert thành công một `(consumer_name,event_id)`.
3. **Inbox + notification cùng transaction**: cả hai được commit hoặc cả hai rollback.
4. **Duplicate branch chỉ return**: listener có thể coi đây là success, tiến tới ack; không tạo notification mới.
5. **DB-side effect có eventId UNIQUE bổ sung**: nếu handler có bug hoặc consumer name bị đổi ngoài ý muốn, hệ thống còn một lớp bảo vệ logic.

### Những điều code này chưa làm

- Không gửi email thật, không xác minh provider bên ngoài đã nhận.
- Không đảm bảo các sự kiện **khác ID** nhưng trùng business command được nhận diện là duplicate. Cần invariant nghiệp vụ riêng.
- Không xử lý event schema v2, cancellation, ordering hay reprocessing chủ đích.
- Không xác thực message producer/tenant: cần Kafka ACL, signed/trusted source policy, schema validation và business authorization nếu đa tenant.
- Không tự chọn retry/DLT policy của Kafka listener.
- Không giải quyết tác dụng phụ ở **database khác**, vì hai DB không tự thuộc một local transaction.

**Điều kiện kỹ thuật:** `@Transactional` phải thực sự được Spring AOP kích hoạt. Nếu dùng `new OrderCreatedInboxService(jdbc)` hoặc bean tự gọi method proxy theo self-invocation không đi qua interceptor, sẽ không có guarantee transaction như trên. Test phải dùng bean thật trong Spring context, không gọi private method hoặc gán datasource giả.

## 9. Không đánh dấu `PROCESSED` trong một transaction rồi làm nghiệp vụ ở transaction khác

Anti-pattern rất phổ biến:

```text
BEGIN TX-1
INSERT inbox(eventId=E, status=PROCESSED)
COMMIT TX-1

BEGIN TX-2
INSERT notification(E)
<crash trước COMMIT>

Broker redeliver E
SELECT inbox(E) -> PROCESSED
=> bỏ qua E, notification chưa từng được commit
```

Inbox không chỉ cần unique key, mà **transaction boundary** phải bao phủ tác dụng phụ được nó bảo vệ. Nếu công việc lâu không thể gói vào một transaction, cần tách:

- Transaction A ghi nhận **durable pending work** hoặc event receipt ở trạng thái `RECEIVED`.
- Worker claim work bằng lease/lock với state machine và retry.
- Transaction B commit business effect và chuyển trạng thái terminal **cùng transaction**, hoặc dùng dedup key ở business table.
- Chỉ coi work hoàn tất khi có bằng chứng terminal bền vững, không khi vừa enqueue.

Một design `PENDING/PROCESSING/PROCESSED/FAILED` hữu ích cho workflow dài, nhưng cũng phải xử lý **lease expiry, crash, retry và concurrent owners**. Không đơn giản để `status=PROCESSING` vĩnh viễn khiến mọi duplicate sau đó bị bỏ qua.

### Khi nào state machine thích hợp?

| Điều kiện | Marker atomic tối giản | Inbox state machine / durable work queue |
|---|---|---|
| Một transaction DB ngắn, có thể commit cùng side effect | **Phù hợp** | Có thể dư thừa |
| Gọi HTTP provider lâu, không có DB transaction chung | Không đủ | Có thể phù hợp với outbox/idempotency |
| Workflow cần retry kéo dài giờ/ngày | Không đủ nếu chỉ marker | Cần state, attempts, nextRetryAt/lease |
| Có thể replay sau bug fix theo nghiệp vụ | Cần cơ chế reset/version riêng | State/reprocessing có audit |
| Một event sinh nhiều independent side effects | Một marker cho tất cả chỉ nếu atomic cùng DB | Mỗi effect cần marker/outbox phù hợp |

## 10. Kafka listener phải để transaction xử lý hoàn tất trước khi báo thành công

Ví dụ Spring Kafka listener (Spring Boot + `spring-kafka`):

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

@Component
public class OrderEventsListener {
    private final ObjectMapper json;
    private final OrderCreatedInboxService inbox;

    public OrderEventsListener(
            ObjectMapper json, OrderCreatedInboxService inbox) {
        this.json = json;
        this.inbox = inbox;
    }

    @KafkaListener(
        topics = "${app.kafka.order-created-topic}",
        groupId = "notification-intent-v1")
    public void onRecord(ConsumerRecord<String, String> record)
            throws JsonProcessingException {
        OrderCreatedEvent event = json.readValue(
            record.value(), OrderCreatedEvent.class);
        inbox.apply(event);
        // Spring listener container chỉ thấy method thành công
        // sau khi service.apply(...) đã kết thúc transaction.
    }
}
```

**Chú ý cấu hình:** `@KafkaListener` placeholder ở đây là Spring property `${app.kafka.order-created-topic}`, không phải tên topic literal. Topic cần được tạo bằng `KafkaAdmin/NewTopic` hoặc test setup. `groupId` là tên Kafka consumer group, có thể **trùng** nhưng không phải luôn bắt buộc trùng `consumer_name` trong inbox: group quản lý phân phối records giữa instances, còn inbox key quản lý nghiệp vụ dedup trên database.

Để tránh auto-commit offset ngoài tầm kiểm soát, một cấu hình minh họa:

```properties
spring.kafka.consumer.enable-auto-commit=false
spring.kafka.consumer.auto-offset-reset=earliest
spring.kafka.listener.ack-mode=record
spring.kafka.consumer.properties.isolation.level=read_committed
```

`ack-mode=record` khiến container commit/ack offset theo từng record đã xử lý thành công **theo cơ chế Spring Kafka và cấu hình container cụ thể**. Không được suy rằng một exception từ listener sẽ bị commit offset bình thường: error handler/retry/DLT của Spring Kafka có thể có semantics khác, cần test thực.

`isolation.level=read_committed` liên quan tới việc consumer đọc các Kafka records từ **Kafka transactions** đã commit, không phải Postgres transaction của handler. Nó **không** biến một commit DB thành Kafka offset commit nguyên tử.

### Không bắt lỗi rồi return success tùy tiện

```java
@KafkaListener(topics = "${app.kafka.order-created-topic}")
void wrong(String payload) {
    try {
        inbox.apply(json.readValue(payload, OrderCreatedEvent.class));
    } catch (Exception e) {
        log.error("Failed event", e);
        // BUG nếu return làm container coi record là đã xử lý xong!
    }
}
```

Khi catch rồi return bình thường, container có thể ack/commit offset dù transaction nghiệp vụ đã rollback. Phải phân loại **retryable** / **non-retryable** errors và đặt `DefaultErrorHandler`, backoff, recoverer/DLT phù hợp. Không “chữa” poison message bằng cách âm thầm biến thành processed marker.

### Không bao giờ lấy Kafka offset làm toàn bộ idempotency key

Nếu producer publish cùng eventId E tại offsets 41 và 55, dedup theo `topic+partition+offset` coi đây là hai records khác nhau và tạo duplicate. Dùng `eventId` ổn định ở business event envelope; Kafka offset hữu ích để chẩn đoán, nhưng không thay logical event identity.

## 11. Ma trận crash: ranh giới DB commit và offset commit

| Crash ở đâu? | Inbox row | Business row | Broker có thể redeliver? | Kết quả mong muốn |
|---|---|---|---|---|
| Trước khi bắt đầu DB transaction | Không | Không | Có | Lần sau xử lý bình thường |
| Sau insert inbox nhưng **trước** business insert, chưa commit | Rollback | Không | Có | Lần sau xử lý bình thường |
| Sau business insert, chưa commit | Rollback cả hai | Rollback | Có | Lần sau xử lý bình thường |
| Sau DB commit nhưng **trước offset commit** | Đã commit | Đã commit | **Có** | Lần sau no-op, không side effect trùng |
| Sau offset commit | Đã commit | Đã commit | Thường không replay cùng group nếu offset bền vững | Hoàn tất |
| DB commit fail nhưng listener return success | Không/rollback | Không/rollback | Offset có thể bị commit sai | **Lỗi thiết kế, nguy cơ mất việc** |
| External HTTP side effect xong nhưng inbox chưa commit | Rollback/chưa có | External effect đã xảy ra | Có | Có nguy cơ effect trùng: cần provider idempotency |

**Chỉ tiêu kiểm thử quan trọng nhất** thường không phải “Kafka không bao giờ giao lại”, mà là **redelivery sau DB commit không làm tăng số business effects**, và **failure trước commit không làm inbox chặn retry**.

## 12. Tại sao test phải tránh `@Transactional` trên JUnit method?

Một Spring TestContext test đánh dấu `@Transactional` tạo **test-managed transaction** trong JUnit thread và thường rollback mặc định. Nếu test gọi `OrderCreatedInboxService.apply(...)` đồng bộ trong cùng thread, `@Transactional(REQUIRED)` có thể tham gia transaction test, nghĩa là **sẽ không commit thật**. Bài test vẫn thấy inbox/notification rows qua connection cùng transaction rồi kết luận sai rằng Kafka listener cũng sẽ commit.

Với integration test muốn chứng minh commit/retry:

- Không đặt `@Transactional` trên test method đó khi gọi service/HTTP/worker và cần quan sát committed state.
- Gọi bean thật qua Spring proxy; transaction service tự commit khi hoàn tất.
- Assert bằng JDBC `JdbcTemplate` sau call, qua kết nối/transaction độc lập.
- Nếu test gọi Kafka qua broker, listener chạy ở consumer thread khác, có transaction riêng; rollback của JUnit method không tự dọn rows consumer đã commit.
- Cleanup theo `eventId` riêng trong `@AfterEach` hoặc dùng PostgreSQL container/schema riêng; không dựa vào rollback JUnit.

**Cảnh báo:** `@DirtiesContext` làm Spring application context được xây lại, nhưng **không xóa** inbox rows đã commit trong PostgreSQL hoặc Kafka messages/offsets. Nó cũng có thể làm suite chậm hơn đáng kể nếu lạm dụng.

## 13. JUnit + PostgreSQL Testcontainers: duplicate và transaction rollback

Mục tiêu đầu tiên là chứng minh **atomicity ở tầng service–database**, không cần Kafka. Nhờ đó lỗi SQL/transaction được chẩn đoán riêng trước khi đưa broker, consumer group và offset vào test.

Ví dụ giả định dự án có Spring Boot, `OrderCreatedInboxService` ở mục 8, migrations tạo hai bảng ở mục 7, PostgreSQL JDBC driver, JUnit Jupiter, AssertJ và Testcontainers. Không đọc/ghi những file đó trong tác vụ biên soạn này; các lớp dưới là **hướng dẫn tích hợp vào dự án học viên**, chưa phải kết quả chạy build.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@Testcontainers
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.NONE,
    properties = {
        "spring.kafka.listener.auto-startup=false",
        "spring.datasource.hikari.maximum-pool-size=12"
    })
class InboxPostgresIT {
    @Container
    static final PostgreSQLContainer<?> pg =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("inbox_it")
            .withUsername("it")
            .withPassword("it");

    @DynamicPropertySource
    static void db(DynamicPropertyRegistry p) {
        p.add("spring.datasource.url", pg::getJdbcUrl);
        p.add("spring.datasource.username", pg::getUsername);
        p.add("spring.datasource.password", pg::getPassword);
    }

    @Autowired OrderCreatedInboxService inbox;
    @Autowired JdbcTemplate jdbc;
    final List<UUID> usedEventIds = new ArrayList<>();

    OrderCreatedEvent newEvent() {
        UUID eventId = UUID.randomUUID();
        usedEventIds.add(eventId);
        return new OrderCreatedEvent(
            eventId, UUID.randomUUID(), UUID.randomUUID(),
            "OrderCreated", 1);
    }

    long count(String table, UUID eventId) {
        String sql = switch (table) {
            case "consumer_inbox" ->
                "SELECT count(*) FROM consumer_inbox WHERE event_id = ?";
            case "order_notifications" ->
                "SELECT count(*) FROM order_notifications WHERE event_id = ?";
            default -> throw new IllegalArgumentException(table);
        };
        return jdbc.queryForObject(sql, Long.class, eventId);
    }

    @Test
    void sequentialDuplicateHasExactlyOneDbEffect() {
        OrderCreatedEvent e = newEvent();

        inbox.apply(e);
        inbox.apply(e);
        inbox.apply(e);

        assertThat(count("consumer_inbox", e.eventId())).isEqualTo(1);
        assertThat(count("order_notifications", e.eventId()))
            .isEqualTo(1);
    }

    @Test
    void concurrentDuplicateHasExactlyOneDbEffect()
            throws Exception {
        OrderCreatedEvent e = newEvent();
        int concurrentCalls = 8;
        CountDownLatch start = new CountDownLatch(1);
        ExecutorService workers =
            Executors.newFixedThreadPool(concurrentCalls);
        try {
            List<Future<?>> futures = new ArrayList<>();
            for (int i = 0; i < concurrentCalls; i++) {
                futures.add(workers.submit(() -> {
                    if (!start.await(10, TimeUnit.SECONDS)) {
                        throw new IllegalStateException(
                            "Start gate timeout");
                    }
                    inbox.apply(e); // Spring bean/proxy thật.
                    return null;
                }));
            }
            start.countDown();
            for (Future<?> f : futures) {
                f.get(20, TimeUnit.SECONDS);
            }
        } finally {
            start.countDown();
            workers.shutdownNow();
        }
        assertThat(count("consumer_inbox", e.eventId())).isEqualTo(1);
        assertThat(count("order_notifications", e.eventId()))
            .isEqualTo(1);
    }

    @Test
    void businessInsertFailureRollsBackInboxClaim() {
        OrderCreatedEvent e = newEvent();

        // Chiếm trước UNIQUE event_id của business table,
        // nhưng CHƯA tạo inbox marker: tạo lỗi thật ở bước thứ hai.
        jdbc.update(
            """
            INSERT INTO order_notifications
                (id, event_id, order_id, customer_id, template)
            VALUES (?, ?, ?, ?, ?)
            """,
            UUID.randomUUID(), e.eventId(),
            e.orderId(), e.customerId(), "PREEXISTING");

        assertThatThrownBy(() -> inbox.apply(e))
            .isInstanceOf(DataIntegrityViolationException.class);

        // Service transaction đã rollback claim dù claim chạy trước.
        assertThat(count("consumer_inbox", e.eventId())).isZero();

        jdbc.update(
            "DELETE FROM order_notifications WHERE event_id = ?",
            e.eventId());
        inbox.apply(e); // Retry sau khi lỗi đã được loại bỏ.

        assertThat(count("consumer_inbox", e.eventId())).isEqualTo(1);
        assertThat(count("order_notifications", e.eventId()))
            .isEqualTo(1);
    }

    @AfterEach
    void cleanOnlyThisTestsEvents() {
        for (UUID eventId : usedEventIds) {
            jdbc.update(
                "DELETE FROM order_notifications WHERE event_id = ?",
                eventId);
            jdbc.update(
                "DELETE FROM consumer_inbox WHERE event_id = ?",
                eventId);
        }
    }
}
```

### Vì sao test này có giá trị?

- Dùng **PostgreSQL thật**, không dùng in-memory `Map<UUID, Boolean>` để giả concurrency.
- Không đặt `@Transactional` ở JUnit methods, nên transaction của `inbox.apply(...)` có thể **commit độc lập**.
- Test concurrent chạy qua **Spring proxy** và cạnh tranh unique constraint thật; không dựa vào `synchronized` trong một JVM.
- Test business failure gây **lỗi ràng buộc SQL thật** ở bước thứ hai, chứng minh marker insert của bước đầu **không được commit**.
- Sau lỗi được loại bỏ, cùng event ID có thể retry và tạo business effect, vì inbox không còn marker chặn.
- Fixture IDs riêng, cleanup theo ownership, không `TRUNCATE` các bảng dùng chung.

### Giới hạn phải ghi rõ

Test này **chưa chạy Kafka**; nó không chứng minh offset/ack/rebalance. `@SpringBootTest` có thể nạp thêm beans theo application thực, vì vậy cần test profile tắt listener/side effect ngoài scope, migrations đúng schema và DB pool đủ kết nối cho 8 threads. `@DirtiesContext` tránh reuse context với datasource tới container có lifecycle theo class; nó **không thay thế** cleanup database.

Nếu bắt exception và tiếp tục chạy thêm SQL trong **chính transaction** PostgreSQL sau một unique violation, transaction có thể ở trạng thái aborted. Ở đây exception được phép đi ra khỏi `@Transactional`, Spring rollback transaction; test cleanup dùng **connection/transaction khác sau khi method kết thúc**.

### Tránh kết luận quá mức từ test concurrent

Tám calls đi qua cùng service bean và database unique index cho bằng chứng **in-process concurrency**. Nó chưa chứng minh behavior của hai application instances ở hai JVM/hosts khác nhau; tuy nhiên nếu cả hai cùng dùng một PostgreSQL schema và cùng composite key, unique constraint là **điểm điều phối shared**. Khi multi-instance behavior có ý nghĩa vận hành, có thể chạy hai consumers thật qua cùng DB/broker trong bài test khác.

## 14. Kafka Testcontainers: từ publish duplicate đến consumer thật

Sau khi service–DB đã được kiểm chứng, thêm Kafka broker và `@KafkaListener`. Bài end-to-end chỉ có giá trị nếu producer, broker, consumer, inbox và database **đều thực sự nằm trên đường đi**.

Ví dụ dùng Testcontainers phiên bản có `ConfluentKafkaContainer` (kiểm tra chính xác package/API theo bản được khóa trong dự án). Một class integration test tối giản:

```java
import java.time.Duration;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.kafka.config.TopicBuilder;
import org.springframework.kafka.core.KafkaTemplate;
import org.apache.kafka.clients.producer.ProducerRecord;
import org.apache.kafka.clients.admin.NewTopic;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.kafka.ConfluentKafkaContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;
import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

@Testcontainers
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
@SpringBootTest(properties = {
    "spring.kafka.consumer.auto-offset-reset=earliest",
    "spring.kafka.consumer.enable-auto-commit=false",
    "spring.kafka.listener.ack-mode=record"
})
@Import(InboxKafkaIT.TopicSetup.class)
class InboxKafkaIT {
    static final String TOPIC = "order-created-it-" + UUID.randomUUID();

    @Container
    static final PostgreSQLContainer<?> pg =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Container
    static final ConfluentKafkaContainer kafka =
        new ConfluentKafkaContainer(
            DockerImageName.parse("confluentinc/cp-kafka:7.6.1"));

    @DynamicPropertySource
    static void endpoints(DynamicPropertyRegistry p) {
        p.add("spring.datasource.url", pg::getJdbcUrl);
        p.add("spring.datasource.username", pg::getUsername);
        p.add("spring.datasource.password", pg::getPassword);
        p.add("spring.kafka.bootstrap-servers",
            kafka::getBootstrapServers);
        p.add("app.kafka.order-created-topic", () -> TOPIC);
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class TopicSetup {
        @Bean
        NewTopic topic() {
            return TopicBuilder.name(TOPIC)
                .partitions(1).replicas(1).build();
        }
    }

    @Autowired KafkaTemplate<String, String> producer;
    @Autowired ObjectMapper mapper;
    @Autowired JdbcTemplate jdbc;

    @Test
    void twoKafkaRecordsWithSameLogicalEventCreateOneEffect()
            throws Exception {
        UUID eventId = UUID.randomUUID();
        OrderCreatedEvent e = new OrderCreatedEvent(
            eventId, UUID.randomUUID(), UUID.randomUUID(),
            "OrderCreated", 1);
        String payload = mapper.writeValueAsString(e);

        producer.send(TOPIC, eventId.toString(), payload)
            .get(10, TimeUnit.SECONDS);
        producer.send(TOPIC, eventId.toString(), payload)
            .get(10, TimeUnit.SECONDS);

        await().atMost(Duration.ofSeconds(20))
            .untilAsserted(() -> {
                Long notifications = jdbc.queryForObject(
                    "SELECT count(*) FROM order_notifications " +
                    "WHERE event_id = ?",
                    Long.class, eventId);
                Long markers = jdbc.queryForObject(
                    "SELECT count(*) FROM consumer_inbox " +
                    "WHERE consumer_name = ? AND event_id = ?",
                    Long.class, "notification-intent-v1", eventId);
                assertThat(notifications).isEqualTo(1L);
                assertThat(markers).isEqualTo(1L);
            });
    }
}
```

**Điều kiện chạy của ví dụ:** Spring Boot/Kafka producer–consumer JSON/String serializers phù hợp, `@EnableKafka`/listener infrastructure được cấu hình, schema migration, JUnit/Testcontainers Kafka module, Awaitility, Spring Kafka `KafkaAdmin`, DB driver và Docker engine sẵn sàng. `ConfluentKafkaContainer` và image/tag là một lựa chọn minh họa; cần đối chiếu compatibility với Testcontainers version đã khóa. `TopicSetup` có thể tạo topic trước khi listener subscribe nhờ Spring KafkaAdmin; nếu app quản lý topics ở nơi khác, dùng test setup tương đương.

### Một lỗ hổng oracle của bài test hai records

Hai producer futures thành công chỉ xác nhận Kafka **đã nhận hai records** theo ack policy; database có một notification **có thể đã xuất hiện ngay sau khi listener xử lý bản ghi thứ nhất**, trong khi bản thứ hai chưa được consumer đọc. Nếu test kết thúc ở thời điểm đó, assertion “hai deliveries đã được xử lý không trùng” là **chưa đủ**.

Để làm oracle chặt, cần thêm bằng chứng rằng **cả hai attempts của listener đã kết thúc**: một test-only counter/probe được cập nhật sau khi `inbox.apply(...)` trở về, metrics Spring Kafka theo partition/offset, hoặc một test listener interceptor được gắn đúng scope. Chờ completed-attempt count ≥2 rồi mới assert notification count==1. Tránh đo “consumer method bắt đầu” vì attempt thứ hai có thể đang chạy khi DB được kiểm tra.

### Điểm mạnh và điểm yếu của từng bài

| Test | Bằng chứng chắc chắn | Chưa tự chứng minh |
|---|---|---|
| `InboxPostgresIT` duplicate tuần tự | Service xử lý same event nhiều lần chỉ một DB effect | Kafka broker/group |
| `InboxPostgresIT` concurrent | Unique constraint/transaction chịu cạnh tranh | Multi-pod, offset commit |
| `InboxPostgresIT` failure rollback | Inbox không commit khi DB effect lỗi | Kafka retry policy |
| `InboxKafkaIT` hai records | Kafka send + ít nhất một consumer business effect thật | Hai listener attempts đều hoàn tất nếu thiếu probe |
| `InboxKafkaIT` + completed-attempt probe | Hai listener attempts đều hoàn tất, DB effect một lần | Process kill sau commit trước ack nếu chưa inject |

**Không sửa test false positive bằng `Thread.sleep(2000)`.** Dùng signal hoặc state/metric có ý nghĩa, Awaitility có timeout và ghi rõ điều kiện “lần thứ hai đã hoàn tất”.

## 15. Fault injection: crash sau PostgreSQL commit nhưng trước Kafka ack

Đây là điểm lỗi điển hình nhất mà inbox cần chịu được. Test đơn thuần publish hai bản sao đã chứng minh một số yếu tố dedup, nhưng chưa tạo đúng thời điểm failure **sau DB commit – trước offset commit**.

### Tạo điểm chặn đúng vị trí

```text
Listener nhận event E
  → inbox.apply(E)
       BEGIN DB TX
       INSERT consumer_inbox(E)
       INSERT notification(E)
       COMMIT DB TX
  → [FAULT HOOK: kill hoặc throw exception đúng một lần]
  → listener return success / container offset commit
```

Điểm fault phải nằm **sau khi `inbox.apply(E)` trả về thành công** và **trước khi container coi xử lý record thành công**. Nếu fault nằm **bên trong** `@Transactional` trước commit, test đó chỉ đo rollback/retry *trước* commit, không phải cửa sổ crash cần kiểm chứng.

Có hai mức thử:

1. **Deterministic listener exception**: inject một `FailureAfterCommitHook` ở cuối listener, ném `RuntimeException` đúng một lần sau khi transaction DB đã commit. Spring Kafka error handler sẽ retry/redeliver theo config; lần sau `inbox.apply(E)` trả no-op. Dễ chạy trong CI, không mô phỏng process kill/kernel/network thật.
2. **Real process kill/restart**: chạy consumer trong container/process riêng, có test control channel để phát tín hiệu sau DB commit; kill consumer trước offset ack; restart cùng group và trỏ cùng PostgreSQL, kiểm tra duplicate không tạo effect mới. Mạnh hơn nhưng tốn công orchestration và dễ flaky nếu không điều phối bằng signal.

### Snippet fault hook trong listener test configuration

Một cách có thể làm mà không sửa business service:

```java
// Khái niệm integration-test hook: listener gọi sau service.apply().
// Nếu hook throw thì DB transaction đã commit, còn listener thất bại.
if (testFaults.shouldFailAfterCommit(event.eventId())) {
    throw new IllegalStateException(
        "Synthetic crash window after DB commit");
}
```

Hãy dùng một implementation test-only theo `@Profile("inbox-fault-it")` hoặc interface hook có no-op production. **Đừng cho test code đó chạy trong production**. State của hook phải thread-safe, fail **đúng một lần** theo event ID (ví dụ `ConcurrentHashMap<UUID, AtomicBoolean>`), không theo timestamp hay sleep.

### Oracle cần đủ ba điều kiện

1. Lần đầu listener đã gọi service và **hai rows đã commit** trước khi throw.
2. Kafka/Spring error handler đã kích hoạt **một lần thử thứ hai** cho cùng logical event E; có probe completed-attempt, log/test event hoặc metrics rõ.
3. Sau lần thứ hai hoàn tất, `consumer_inbox(E) = 1` và `order_notifications(E) = 1`; offset tiếp tục tiến theo policy, event không bị retry vô hạn.

Nếu test chỉ thấy một DB row, có thể lần thứ hai chưa chạy; nếu chỉ thấy hai attempts nhưng chưa biết transaction đầu commit, có thể đang thử case rollback trước commit. **Cần bằng chứng ở đúng cả ba ranh giới**.

### Tại sao không chủ động ack rồi kill?

Nếu manual acknowledgment xảy ra **trước** DB commit, crash có thể khiến Kafka bỏ qua event khi restart. Đó là anti-pattern, không phải test bảo đảm inbox. Khi thực sự dùng `Acknowledgment.acknowledge()` hoặc batch listener, cần test thứ tự ack chính xác theo cấu hình container và error handler.

## 16. Retry, backoff, poison message và Dead Letter Topic

Không phải failure nào cũng retry vô hạn:

| Nhóm lỗi | Ví dụ | Hành vi thường phù hợp |
|---|---|---|
| **Transient DB** | PostgreSQL failover, deadlock, pool timeout | Retry có giới hạn, backoff và quan sát |
| **Transient downstream** | Service tạm `503`, Kafka broker unavailable | Retry theo budget/idempotency, hoặc durable pending work |
| **Schema/validation permanent** | JSON malformed, thiếu event ID, schema version không được hỗ trợ | Quarantine/DLT + alert, không chặn partition vô hạn |
| **Authorization/source invalid** | Producer không tin cậy, tenant không hợp lệ | Từ chối an toàn, audit/DLT theo bảo mật |
| **Unique duplicate** | `ON CONFLICT` marker E đã có | **Success/no-op**, không retry như lỗi |
| **Application bug** | NPE/parser mapping | Fail + quan sát, không đánh dấu inbox thành success |

### Ví dụ chính sách Spring Kafka ErrorHandler

Đây là một cách cấu hình minh họa, cần topic DLT đã được tạo và serializer/template phù hợp:

```java
import org.apache.kafka.common.TopicPartition;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.kafka.listener.DefaultErrorHandler;
import org.springframework.kafka.listener.DeadLetterPublishingRecoverer;
import org.springframework.util.backoff.FixedBackOff;

@Configuration
class ConsumerErrorPolicy {

    @Bean
    DefaultErrorHandler inboxErrorHandler(
            KafkaTemplate<Object, Object> template) {
        var recoverer = new DeadLetterPublishingRecoverer(
            template,
            (record, exception) -> new TopicPartition(
                record.topic() + ".DLT", record.partition()));

        var handler = new DefaultErrorHandler(
            recoverer, new FixedBackOff(500L, 3L));

        handler.addNotRetryableExceptions(
            IllegalArgumentException.class);
        return handler;
    }
}
```

**Phiên bản và phạm vi:** API `DefaultErrorHandler`, `DeadLetterPublishingRecoverer`, template types và error classification phụ thuộc Spring Kafka version, deserializer path và cấu hình. Khi dùng `ErrorHandlingDeserializer`, lỗi deserialize có thể được chuyển dưới dạng header/exception trước khi listener method được gọi; không phải mọi malformed JSON đều xuất hiện như `IllegalArgumentException` ở service. Cần **test DLT và commit/seek behavior thật** cho từng loại lỗi, thay vì chỉ tạo bean và tin nó hoạt động.

### Lỗi DLT không được âm thầm mất

Khi recoverer publish DLT nhưng Kafka/DLT topic unavailable, không được coi record đã recovered nếu chưa có bảo đảm theo error handler policy. Cần xác định:

- DLT topic có partition tương ứng hay routing khác, serializer/schema phù hợp không?
- Record và metadata nào được đưa vào DLT; có chứa PII/token không?
- DLT publish thất bại thì container retry, stop hay log và bỏ?
- Offset của nguồn được commit khi nào sau recover thành công?
- Vận hành re-drive DLT tạo event ID cũ hay mới; consumer có chính sách replay thế nào?

### Vì sao error thường xuyên xảy ra không được biến thành duplicate?

`ON CONFLICT DO NOTHING` chỉ xử lý unique key của inbox. Nếu database trả `Connection refused`, timeout hoặc transaction rollback do constraint khác, code phải **throw**. Không nên viết `catch(DataAccessException e) { return; }` — nó biến failure thành “đã xử lý”, tạo mất dữ liệu.

## 17. Tác dụng phụ ở hệ thống ngoài: inbox không đủ để gửi email đúng một lần

Giả sử thay vì ghi `order_notifications`, consumer làm:

```java
@Transactional
public void process(OrderCreatedEvent event) {
    claimInbox(event);
    emailProvider.sendWelcomeEmail(event.customerId());
    // Giả sử DB transaction rollback ở đây.
}
```

Nếu email provider đã gửi nhưng DB rollback, Kafka redeliver E. Inbox marker không còn, consumer gọi provider lần hai. Kết quả: **hai email**.

Ngược lại, nếu commit inbox trước khi gọi provider, rồi process crash, provider có thể **chưa được gọi**, trong khi inbox chặn lần sau. Cả hai thứ tự đều có lỗi nếu không có thêm giao thức.

### Mô hình bền vững hơn: inbox + intent/outbox tại consumer

```mermaid
flowchart LR
    K[("Kafka OrderCreated")] --> C["Notification consumer"]
    C --> T["One PostgreSQL transaction"]
    T --> I[("Inbox marker E")]
    T --> N[("Notification intent / outbox N")]
    N --> S["Sender worker"]
    S --> P["Email provider"]
    P -.->|"request idempotency key N nếu được hỗ trợ"| S
```

Consumer chỉ tạo **một intent N** cho E. Sender có một durable state machine (pending/in-flight/sent/retry), và nếu provider hỗ trợ idempotency key, sử dụng **cùng N** qua các retries.

### Giới hạn vẫn còn

Nếu provider thực sự đã gửi email nhưng response bị mất, sender không chắc có nên retry. Nếu provider **không hỗ trợ idempotency** hoặc query status, không thể đồng thời đảm bảo “không bao giờ gửi trùng” và “không bao giờ bỏ sót” trong mọi trường hợp mạng chỉ bằng một local PostgreSQL transaction. Cần chọn semantics, reconciliation và UX nghiệp vụ thích hợp.

Với payment/refund, provider idempotency và uniqueness constraints là yêu cầu quan trọng; không nên chấp nhận trùng side effect với lập luận “Kafka at-least-once nên trùng là bình thường”.

### Một email provider mock không đủ chứng minh delivery

`verify(emailClient).send(...)` kiểm tra lời gọi vào mock, **không** kiểm tra HTTP request hoặc provider đã gửi email. Nếu cần kiểm tra adapter, dùng HTTP stub/server thật và assert idempotency key, headers, retry/failure handling. Nếu cần tương thích provider sandbox, tạo bài contract test riêng, không gọi production với dữ liệu thật trong CI.

## 18. Event identity: chống duplicate đúng, không bỏ mất event hợp lệ

**Đặt unique key sai có thể tệ ngang không có dedup**:

| Khóa chọn | Lỗi có thể xảy ra |
|---|---|
| Chỉ `orderId` | `OrderPaid` bị bỏ qua vì `OrderCreated` đã xử lý |
| Chỉ `eventType` | Mọi `OrderCreated` sau bản đầu bị bỏ qua |
| Chỉ Kafka offset | Duplicate cùng event logic ở offset khác lọt qua |
| `eventId` được sinh lại lúc retry producer | Trùng nghiệp vụ có hai IDs, inbox không chặn |
| `consumer_name + eventId` ổn định | Thích hợp cho mỗi logical consumer, nhưng phải xử lý ID collisions/payload mismatches |
| `tenantId + eventId` từ payload không xác thực | Attacker có thể thay tenant để qua dedup policy |

### Event ID lặp nhưng payload khác

Giả sử E được xử lý thành công với `orderId=A`, sau đó một producer bug gửi `eventId=E` nhưng `orderId=B`. Service tối giản ở mục 8 chỉ nhìn unique marker rồi return, nên **bỏ qua B**. Nếu contract yêu cầu mỗi `eventId` phải có nội dung cố định, nên lưu fingerprint/canonical payload hash hoặc các identity fields quan trọng:

```sql
-- Cấu trúc minh họa khi thiết kế từ đầu:
CREATE TABLE consumer_inbox_strict (
    consumer_name TEXT NOT NULL,
    event_id UUID NOT NULL,
    aggregate_id UUID NOT NULL,
    payload_sha256 CHAR(64) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
```

Khi nhận duplicate:

1. So sánh identity/`payload_sha256` với marker đã commit.
2. Nếu cùng nội dung canonical, no-op.
3. Nếu cùng eventId nhưng payload **khác**, ghi conflict/alert và quyết định quarantine theo policy; không âm thầm coi là duplicate hợp lệ.

**Cẩn trọng:** fingerprint phải dựa trên serialization canonical được định nghĩa rõ (các field nghiệp vụ, thứ tự ổn định, encoding/version), không hash raw JSON bytes khi producer có thể đổi whitespace/thứ tự fields mà semantics không đổi. Không đưa raw PII vào log chỉ để so sánh payload.

### Dedup sự kiện khác ID nhưng cùng business command

Hai sự kiện `OrderCreated` có `eventId=E1/E2` nhưng cùng orderId có thể do producer đã xử lý **hai HTTP retries** mà không có idempotency ở upstream. Inbox per-event coi chúng là hai events hợp lệ. Nếu một order chỉ được tạo một lần, nên có thêm:

- Idempotency key ở Orders API/source, được lưu bền vững cùng command outcome.
- Unique business invariant theo `orderId` hoặc business operation ID ở DB consumer.
- Kiểm tra event type/version và aggregate state machine trước khi thay đổi.
- Audit các collisions khác thường thay vì chỉ dựa vào inbox marker.

**Hai lớp bảo vệ khác nhau:** inbox giải quyết **lặp cùng event**; business invariant/idempotency giải quyết **lặp cùng hành động dù event ID khác nhau**.

## 19. Ordering, phiên bản aggregate và concurrent events

Inbox chặn duplicate **không tự đảm bảo thứ tự**. Một aggregate có thể có events:

```text
OrderCreated(orderId=O, aggregateVersion=1)
OrderPaid(orderId=O, aggregateVersion=2)
OrderCancelled(orderId=O, aggregateVersion=3)
```

Nếu consumer thấy `OrderCancelled(version=3)` trước `OrderPaid(version=2)`, nó có thể:

- Từ chối/chờ event thiếu (gap) theo state machine.
- Cập nhật projection với **version monotonic**: chỉ chấp nhận event mới hơn theo policy; cần xử lý business transition logic, không chỉ so số.
- Lưu pending events rồi xử lý theo thứ tự khi đủ phụ thuộc.
- Thiết kế consumers giao hoán/commutative nếu domain cho phép.

### Một cập nhật version có điều kiện

```sql
UPDATE order_projection
   SET status = :newStatus,
       aggregate_version = :newVersion
 WHERE order_id = :orderId
   AND aggregate_version < :newVersion;
```

Đoạn SQL chỉ mang ý nghĩa **chống overwrite trạng thái mới bằng event cũ**. Nó **không** thay thế invariant business transition: một `OrderCancelled` đến trước `OrderPaid` có thể cần các rules khác nhau, và việc bỏ qua mọi version cũ có thể làm mất side effects độc lập của từng event. Phải thiết kế theo domain; test ordering và duplicate là **hai ma trận riêng**.

### Kafka key và ordering

Kafka giữ thứ tự records trong **một partition**. Dùng `orderId` làm Kafka key có thể đưa events cùng order vào một partition trong một topic theo partitioner/config, nhưng không bảo đảm thứ tự toàn topic, giữa topics hoặc xuyên qua các producers/downstream retry streams. Nếu có retry/DLT topics, records có thể quay lại **sai thứ tự**; cần test tình huống này.

## 20. Inbox retention và reprocessing có chủ đích

Inbox tăng dần theo thời gian; lưu mãi mọi event có thể tốn storage/index và ảnh hưởng DB performance. Nhưng **xóa marker quá sớm** khiến replay cũ được coi như mới.

### Bài toán retention horizon

```text
Producer event E at T0
  Kafka normal retention: ví dụ 7 ngày
  Retry/DLT replay: có thể sau 30 ngày
  Manual disaster recovery replay: có thể sau 90 ngày
  Inbox TTL: nếu chỉ 3 ngày → E replay sau 7 ngày gây duplicate
```

Các số trên chỉ minh họa; retention phải dựa trên **khung thời gian redelivery/replay thực tế và rủi ro business**. Với các nghiệp vụ tài chính hoặc audit, marker/ledger có thể cần tồn tại theo kỳ hạn dài hơn và có chính sách lưu trữ/archival có kiểm soát.

### Những chiến lược phổ biến

| Chiến lược | Ưu điểm | Hạn chế |
|---|---|---|
| Giữ inbox vĩnh viễn | Dễ chứng minh replay rất cũ vẫn dedup | Storage/index tăng, privacy/retention policy |
| TTL có horizon đủ dài | Tiết kiệm storage | Replay ngoài horizon có thể tái thực hiện |
| Partition inbox theo thời gian | Dễ quản lý khối lượng, pruning | Cần đảm bảo unique semantics trên partition keys |
| Archive marker/tombstone | Giữ bằng chứng dedup lâu hơn | Cần đường tra cứu archive đáng tin và atomicity khi restore |
| Business uniqueness bền vững | Bảo vệ invariant dù inbox đã xóa | Không áp dụng cho mọi side effect hoặc nhiều events hợp lệ |

Với PostgreSQL partitioned tables, ràng buộc unique trên partitioned parent có hạn chế liên quan partition key; **không được** giả định giữ unique `(consumer_name,event_id)` xuyên mọi partitions nếu partitioning scheme không hỗ trợ. Cần thử concurrency/replay sau pruning trên **cấu trúc dữ liệu thật**.

### Khi cần sửa bug rồi replay lịch sử

Inbox đúng sẽ **chặn** event đã xử lý ở version cũ. Để reprocess có chủ đích, cần quy trình:

1. Xác định business effect cần rebuild/backfill và consumer version.
2. Quyết định dùng **consumer logical name mới** (ví dụ `analytics-projector-v2`) hay clear marker cho tập event có kiểm soát.
3. Chuẩn bị database idempotency/invariant cho effects hiện có; không xóa marker bừa rồi replay toàn bộ.
4. Chạy rehearsal trên dữ liệu synthetic/backfill staging, có audit số events/effects.
5. Kiểm tra không gửi lại email/payment khi chỉ muốn rebuild read model.

**Không tái sử dụng producer `eventId` mới cho lịch sử** chỉ để qua inbox; như vậy đánh mất danh tính logic và khả năng theo dấu replay.

## 21. Consumer group, partition, concurrency và rebalance

Một group có nhiều consumer instances chia partitions; trong điều kiện bình thường cùng partition được gán cho một consumer của group. Tuy nhiên **rebalance và in-flight processing** có thể tạo khoảng overlap, retry hoặc stale owner:

- Instance A nhận E, bắt đầu DB transaction lâu.
- Group rebalance khiến B nhận lại E hoặc record liên quan.
- A/B cùng tranh inbox unique key trong PostgreSQL.
- Unique constraint đảm bảo **chỉ một** transaction marker cho cùng `consumer_name,eventId` được commit.

**Nhưng** nếu A/B cùng thực hiện **external side effect trước inbox commit**, unique constraint sẽ không bảo vệ side effect đó. Vì vậy local DB transaction và đưa external work ra một durable intent là trọng tâm, không chỉ dựa vào Kafka group assignment.

### Concurrency cần kiểm tra thêm

| Rủi ro | Test phù hợp |
|---|---|
| Hai threads cùng E | PostgreSQL concurrency test dùng latch/8 workers |
| Hai pods cùng E | Hai consumer processes/containers dùng một DB |
| Rebalance khi đang xử lý | Stop/kill một consumer, chuyển partition, chờ completion |
| Listener chạy quá `max.poll.interval.ms` | Tạo xử lý dài có kiểm soát, xem rebalance/retry |
| Pool hết connections do nhiều transactions | Test concurrency với pool/pending metrics và timeout |
| Kafka retry topic làm đổi thứ tự | Publish v1/v2 events và quan sát aggregate version |
| Cùng group nhưng hai consumer khác nghiệp vụ | Thiết kế group tách nếu cả hai cần nhận mọi record |

Một bài Kafka E2E có một partition, một consumer và hai sends tuần tự **chưa chứng minh** cluster rebalance hoặc cạnh tranh giữa instances; nó chỉ chứng minh đường đi của topology đã thiết lập.

## 22. Ranh giới outbox → Kafka → inbox: đừng gộp thành “một transaction”

Trong một hệ thống thực, thường có **ít nhất ba** transaction/commit domains:

```mermaid
sequenceDiagram
    participant API as Orders API
    participant ODB as Orders PostgreSQL
    participant PUB as Outbox publisher
    participant K as Kafka
    participant CON as Notification consumer
    participant NDB as Notification PostgreSQL
    API->>ODB: TX-A: INSERT order + outbox
    ODB-->>API: COMMIT TX-A
    PUB->>ODB: Load pending outbox
    PUB->>K: Publish E
    K-->>PUB: Broker ack
    PUB->>ODB: Update outbox as published (TX-B)
    Note over PUB,K: PUB có thể crash giữa send ack và TX-B
    K->>CON: Deliver E
    CON->>NDB: TX-C: inbox(E) + notification(E)
    NDB-->>CON: COMMIT TX-C
    CON-->>K: Commit offset
    Note over CON,K: CON có thể crash giữa TX-C và offset ack
```

### Hai cửa sổ gây duplicate

1. **Outbox publisher crash sau Kafka broker ack, trước khi đánh dấu published trong PostgreSQL:** publisher có thể gửi E lại; Kafka xuất hiện hai records có cùng logical `eventId` ở offset khác.
2. **Consumer crash sau PostgreSQL commit, trước Kafka offset ack:** Kafka có thể giao lại một hoặc nhiều records.

Inbox xử lý cả hai **nếu cùng logical event ID** được giữ ổn định và consumer dùng cùng marker table/transaction. Nó không sửa lỗi producer tạo E1/E2 cho cùng một business operation; cần producer idempotency và invariants khác.

### Test từng boundary để chẩn đoán được

| Test | Đường thực thi | Oracle |
|---|---|---|
| Orders HTTP → DB/outbox | `@SpringBootTest(RANDOM_PORT)`, PostgreSQL Testcontainers | Order + outbox cùng commit; failure rollback cả hai |
| Outbox publisher → Kafka | Outbox pending, publisher thật, broker Testcontainers | Kafka record có event ID cố định; retry không làm mất event |
| Kafka → Inbox/notification DB | Broker + listener + PostgreSQL thật | Một logical DB effect dù duplicate |
| Notification intent → external provider | Worker + HTTP provider stub/sandbox | Idempotency key, retry, provider side effect theo contract |
| Full pipeline | Tất cả các ranh giới đã chọn | HTTP/DB/outbox/Kafka/inbox/intent cùng correlation ID |

Không dùng một test duy nhất có 12 mocks rồi kết luận đã chứng minh toàn bộ distributed consistency. Ngược lại, full pipeline test không thay thế những **failure-injection tests cô lập** vì khi fail thường khó biết transaction nào vi phạm.

## 23. Ma trận trường hợp kiểm thử inbox theo rủi ro

| ID | Given | Fault/action | Expected oracle |
|---|---|---|---|
| `INBOX-01` | DB trống, E hợp lệ | `apply(E)` lần đầu | 1 inbox marker, 1 notification |
| `INBOX-02` | E đã commit | `apply(E)` lần thứ hai | Cả hai counts vẫn 1 |
| `INBOX-03` | DB trống | Hai threads tranh E | Chỉ một DB effect, không unique violation bật ra ngoài |
| `INBOX-04` | DB trống | Business SQL lỗi sau claim | Inbox rollback, notification không được thêm |
| `INBOX-05` | Lỗi SQL đã được sửa | Retry **cùng eventId** | Claim thành công, side effect được tạo |
| `INBOX-06` | Kafka topic thật | Hai records cùng E, khác offsets | Hai listener attempts hoàn tất; 1 DB effect |
| `INBOX-07` | DB commit thành công | Listener throw trước ack | Redelivery no-op, 1 DB effect |
| `INBOX-08` | Transaction đang mở | Kill process **trước DB commit** | Không marker/effect, restart xử lý E |
| `INBOX-09` | Keypair/tenant/source hợp lệ | Event payload thiếu `eventId` | Reject/DLT, không insert marker hoặc effect |
| `INBOX-10` | E đã xử lý với aggregate A | Nhận E với aggregate B | Alert/conflict theo strict identity policy |
| `INBOX-11` | E1/E2 khác IDs, cùng business command | Cả hai được giao | Business invariant bảo vệ, không chỉ inbox |
| `INBOX-12` | Hai logical consumers | Cùng event E tới cả hai | Mỗi consumer được một effect tương ứng |
| `INBOX-13` | Consumer đang chuyển owner | Kafka rebalance | Không duplicate DB effect |
| `INBOX-14` | Event v1 đã xử lý | Replay v1 + event v2 hợp lệ | Duplicate v1 bị bỏ qua, v2 xử lý đúng state |
| `INBOX-15` | Retry/DLT bật | Poison JSON | DLT/retry policy rõ, không giả processed |
| `INBOX-16` | Kafka broker tạm unreachable | Listener/producer reconnect | Không ack sai, giữ durable state |
| `INBOX-17` | Inbox marker vẫn còn | Kafka replay sau 30 ngày | Không tạo effect mới trong retention policy |
| `INBOX-18` | Inbox marker bị purge | Replay cũ | Business invariant hoặc retention test phát hiện rủi ro |
| `INBOX-19` | Consumer tạo durable notification intent | Provider timeout sau khi đã thực hiện | Provider idempotency/reconciliation; không hứa exactly-once mù |
| `INBOX-20` | Hai ứng dụng cùng DB | Concurrent same event | Unique constraint shared, không phụ thuộc lock JVM |

### Oracle đa lớp

| Tầng | Bằng chứng chính | Tránh false positive |
|---|---|---|
| Producer/Kafka | Futures/broker records + eventId | `send()` success không chứng minh consumer đã xử lý |
| Listener attempts | Số lần **hoàn tất** handler, group/offset/probe | DB count 1 trước khi attempt thứ hai chạy |
| Inbox table | `(consumer_name,eventId)` tồn tại sau commit | Row trong test-managed TX chưa commit |
| Business table | Notification/ledger row chỉ 1 và field đúng | Chỉ assert marker không chứng minh side effect |
| Transaction rollback | DB không có marker sau injected failure | Exception log không tự chứng minh rollback |
| Broker ack | Listener/group offset theo policy | Return success không tự chứng minh offset đã commit ngay |
| External provider | Idempotency key + provider-visible effect | Mockito `verify` không chứng minh provider delivery |
| Concurrency | Multiple actual threads/instances + DB constraints | Hai calls tuần tự không tạo race |

## 24. Chẩn đoán sự cố: cùng một triệu chứng, nhiều nguyên nhân

| Triệu chứng | Khả năng gốc | Điều cần kiểm tra |
|---|---|---|
| Hai notifications với cùng eventId | Không có unique, inbox và effect khác transaction, consumerName thay đổi | Migration/unique constraint, transaction manager và SQL count |
| Inbox 1 row, notification 0 row | Marker commit trước business, hoặc app logic bỏ effect | Transaction boundaries, DB failure sequence |
| Inbox 0, notification 1 row | Business effect commit ở transaction khác | Propagation `REQUIRES_NEW`, datasource khác |
| Inbox 1, provider gửi hai emails | External side effect không atomic/idempotent | Intent/outbox, provider idempotency key |
| Kafka listener không thấy records | Topic/group/config/offset khởi tạo sai | Bootstrap servers, subscriptions, auto-offset-reset và group |
| Test assert count 1 quá sớm | Consumer mới xử lý attempt đầu | Completed-attempt probe/offset evidence |
| Poison event retry vô hạn | Error handler không phân loại/permanent failure | Deserializer, DLT, retry counts |
| Không retry khi PostgreSQL tạm lỗi | Listener catch exception và return, ack sớm | Exception propagation, error handler/ack mode |
| Hai events khác ID cùng một order tạo hai effects | Dedup theo event ID đúng nhưng thiếu business uniqueness | Request idempotency, unique business operation |
| Kafka offset đã commit nhưng DB row không có | Ack trước DB commit hoặc swallowed exception | Container ack mode, listener, transaction |
| Test local PASS, CI timeout | Pool nhỏ, unique-lock wait, Kafka readiness, Docker chậm | Hikari pending, thread dump, container readiness |
| Test sau gặp duplicate key | Dữ liệu đã commit chưa cleanup, fixed event ID | Dynamic IDs, DB/container lifecycle |
| Schema v2 bị bỏ qua | Consumer validation sai, marker key quá rộng, error handler swallowed | schemaVersion, event identity, DLT |
| Replay sau purge tạo effect mới | Inbox retention ngắn hơn replay horizon | Marker lifecycle, immutable business invariant |
| Kafka exactly-once bật nhưng email vẫn trùng | EOS chỉ bao phủ Kafka transaction, external effect ngoài phạm vi | End-to-end boundary và provider contract |

### Điều tra có căn cứ

Khi tìm lỗi, thu thập **các mốc** (tất cả dùng correlation ID/event ID synthetic hoặc được redacted):

```text
T0 producer created eventId E
T1 publisher sent Kafka record (topic/partition/offset)
T2 consumer attempt #1 began
T3 BEGIN DB transaction (consumer_name, E)
T4 inbox claim result = 1
T5 notification insert result = 1
T6 COMMIT DB transaction
T7 listener returned / fault injected / exception
T8 Kafka offset commit result
T9 consumer attempt #2 began
T10 inbox claim result = 0 (duplicate)
T11 listener #2 completed
T12 DB count inbox=1, notifications=1
```

Không dùng log `"processed event E"` được in **trước** DB commit làm bằng chứng transaction đã commit. Với lỗi hiếm, log nên thể hiện transaction phase, listener attempts, unique conflict, retry/DLT outcome. Tránh ghi toàn bộ payload nếu có PII, secrets hoặc dữ liệu nhạy cảm.

## 25. Fixture, tài nguyên và isolation trong CI

Một test message consumer có thể tác động tới Kafka topic/group/offset, PostgreSQL rows, background workers và external stubs. Nếu không quản lý ownership, bộ test sẽ “xanh riêng, đỏ cả suite”.

### Nguyên tắc cô lập

- Tạo `eventId`/`orderId`/`customerId` **ngẫu nhiên hoặc xác định riêng theo scenario**; trong một retry test phải **giữ cùng eventId** qua tất cả attempts.
- Topic riêng mỗi test class/suite khi cần; tránh reset/truncate một topic đang được listener của test khác sử dụng.
- Consumer group theo scope test khi bạn muốn đo lại từ đầu; **consumerName trong inbox** phải phù hợp nghiệp vụ, đừng thay theo pod ID.
- PostgreSQL Testcontainers/schema riêng hoặc cleanup theo event IDs sở hữu; không `TRUNCATE consumer_inbox` toàn cục khi tests khác đang chạy.
- Không dùng `@Transactional` ở JUnit test method rồi trông chờ rollback của transactions đã commit trong Kafka listener thread.
- Dùng `@DynamicPropertySource` hoặc `@ServiceConnection` phù hợp Spring Boot version để cấp mapped ports; không hard-code `localhost:9092` hoặc `5432` trên host.
- Spring TestContext có context cache; tránh tái sử dụng context trỏ tới static `@Container` đã stop. `@DirtiesContext` khi thật cần, không dùng nó thay DB/Kafka cleanup.
- Khi fault injection stop/restart consumer hoặc container, mỗi test phải có lifecycle rõ; không để phụ thuộc đã stop ảnh hưởng class kế tiếp.
- Trong concurrent tests, pool DB phải có đủ connections và có timeout hữu hạn; không để latch/worker threads treo khi test thất bại.
- Consumer có thể tiếp tục nhận messages **sau khi JUnit assertion hoàn tất**; chờ completion/terminal state và ngăn late writes trước cleanup.
- Dùng test-only IdP/credentials, synthetic events; tránh đẩy messages vào topic production hoặc provider thật.

### Readiness đúng là condition, không phải sleep tùy tiện

Một producer gửi message ngay khi broker khởi động có thể thành công, trong khi consumer listener container chưa join group/assignment. Một test **một message duy nhất** có thể vẫn được nhận khi group join nếu offset reset đúng, nhưng tùy topic/offset/group, có thể bị bỏ qua. Khi kiểm tra message delivery, hãy:

1. Tạo topic trước khi listener bắt đầu subscribe hoặc xác nhận topic ready.
2. Xác nhận consumer container đã assigned partitions hoặc dùng Spring Kafka test utilities phù hợp.
3. Publish events có ID riêng sau readiness.
4. Chờ **business/attempt completed** với Awaitility và timeout.
5. Thu metrics/consumer lag nếu timeout, không chỉ tăng `Thread.sleep`.

Nếu class test dùng `auto-offset-reset=latest` và gửi event **trước** khi group được assign, consumer có thể không nhận. `earliest` với topic/group mới giảm một số race nhưng không thay thế readiness và isolation.

### Kiểm soát background side effects

Nếu notification sender đang đọc `order_notifications` trong lúc test muốn assert có một pending row, sender có thể chuyển/xóa row trước khi JUnit query. Giải pháp:

- Scope test HTTP/Kafka → **notification intent**: tắt sender hoặc cấu hình sender không tiêu thụ dữ liệu test; claim chỉ tới DB intent.
- Scope sender: kiểm tra riêng pending → sending → sent/retry với provider stub thật.
- Scope full pipeline: bật sender, assert **terminal state** hoặc durable delivery receipt thay vì assert pending row tức thời.

Không tắt sender trong full pipeline rồi tuyên bố đã kiểm tra email delivery. Không bật sender khi test chỉ cần marker transaction nếu nó làm oracle bị race vô ích.

### Gợi ý CI pipeline và cách đặt tên

| Test suite | Đích | Thời gian/độ ổn định thường kỳ vọng |
|---|---|---|
| `InboxPolicyUnitTest` | Event validation, dedup key, state decision | Nhanh, không có Docker |
| `InboxPostgresIT` | Real unique constraint, rollback, concurrency | Cần PostgreSQL Testcontainers |
| `InboxKafkaIT` | Real broker → listener → DB, retry/ack | Cần Kafka + PostgreSQL, timeouts có kiểm soát |
| `InboxCrashRecoveryIT` | Crash/restart sau commit trước ack | Có thể cần container/process orchestration, chạy chọn lọc |
| `OutboxToInboxPipelineIT` | HTTP → DB/outbox → broker → inbox | Full integration; nên có observability tốt |
| `NotificationProviderContractIT` | HTTP provider idempotency/timeout | Stub hoặc sandbox, chạy theo contract |

### Lệnh chạy minh họa cho người học

Nếu Maven Failsafe đã được cấu hình chạy `*IT`:

```bash
./mvnw "-Dit.test=InboxPostgresIT" verify
./mvnw "-Dit.test=InboxKafkaIT" verify
```

Nếu Gradle có task `integrationTest` đã được định nghĩa:

```bash
./gradlew integrationTest --tests "com.example.notifications.InboxPostgresIT"
./gradlew integrationTest --tests "com.example.notifications.InboxKafkaIT"
```

**Đây là lệnh tham khảo**, không phải lệnh worker chạy trong phiên soạn bài. Package/task/plugin phải tồn tại trong project thực; xem JUnit report để biết test methods **đã chạy** thay vì skipped/0 tests. Việc build thành công một mình không chứng minh inbox idempotency.

## 26. Bài thực hành có hướng dẫn

**Bối cảnh:** Orders API dùng PostgreSQL transactional outbox rồi publish `OrderCreated` vào Kafka. Notification service có Spring Kafka listener và PostgreSQL riêng, nhận event và tạo notification intent. Yêu cầu là notification intent chỉ có **một bản ghi logic** cho mỗi event, kể cả khi Kafka giao lại. Sau đó sender có thể gọi email provider.

### Bài 1 — Nhận diện bốn mốc và phát hiện crash window

Cho trình tự:

```text
T1 Kafka delivers E (offset=71)
T2 consumer begins DB transaction
T3 INSERT inbox(E)
T4 INSERT notification(E)
T5 COMMIT DB transaction
T6 process crashes
T7 broker redelivers E (offset=71)
T8 listener resumes
```

Yêu cầu:

1. Tại T6, inbox và business row đã commit chưa?
2. Tại T7, consumer nên làm gì với E?
3. Nếu tại T3 insert marker đã commit **riêng**, rồi crash ở T4, kết quả sẽ khác thế nào?
4. Tại sao offset commit không được suy trực tiếp từ DB commit?

**Đáp án định hướng:** T5 đã commit cả hai; lần sau `ON CONFLICT` trả 0 và listener thành công không thêm effect. Nếu marker commit sớm, business chưa tồn tại nhưng replay bị chặn → mất việc. PostgreSQL và Kafka offsets thuộc hai commit domains riêng.

### Bài 2 — Viết inbox atomic với PostgreSQL

Thiết kế bảng `consumer_inbox` và `order_notifications` như mục 7. Viết `@Transactional` method làm đúng thứ tự:

1. Validate required fields và `schemaVersion`.
2. `INSERT ... ON CONFLICT (consumer_name,event_id) DO NOTHING`.
3. Nếu insert 0, xử lý duplicate theo policy (tùy yêu cầu có so payload hash).
4. Nếu insert 1, ghi notification.
5. Nếu SQL notification fail, exception phải khiến transaction rollback.

**Tiêu chí nghiệm thu:** Gọi cùng event ba lần tuần tự cho counts inbox/notification đều 1; gây lỗi SQL ở bước hai thì inbox count 0; loại bỏ lỗi và retry cùng event ID được thành công.

### Bài 3 — Hai threads xử lý đồng thời một event

Cho hai workers nhận E **cùng lúc**. Vì sao đoạn sau sai?

```java
if (!repository.existsByEventId(eventId)) {
    notificationRepository.save(new Notification(eventId));
    inboxRepository.save(new Inbox(eventId));
}
```

**Đáp án định hướng:** Hai threads có thể cùng đọc false. Dùng unique key/atomic insert, transaction, và **thực thi test concurrency bằng PostgreSQL thật**. Nếu logic cần query trước vì performance, unique constraint vẫn phải là trọng tài cuối cùng.

Thực hành dùng `CountDownLatch` cho 8 threads bắt đầu, `Future.get(timeout)` đợi hoàn tất, assert hai counts==1. Lập luận vì sao chỉ `synchronized` không đủ khi chạy nhiều JVM/pods.

### Bài 4 — Đo đúng hai deliveries đã hoàn tất qua Kafka

Publish hai Kafka records ở **hai offsets** nhưng có cùng `eventId`. Hãy mở rộng `InboxKafkaIT`:

- Gắn completed-attempt probe vào cuối listener **sau `inbox.apply(E)` trả về**.
- Chờ completed-attempt count = 2 bằng Awaitility.
- Assert PostgreSQL có đúng một inbox row và một notification intent.
- Chạy thêm scenario unique `eventId=E2` với cùng `orderId` để kiểm chứng business rule có chấp nhận hai events khác ID hay không.

**Đáp án định hướng:** Không lấy “producer futures=2 + notification=1” làm bằng chứng cả hai listener attempts đã xong; nó có thể chỉ đang nhìn kết quả attempt đầu.

### Bài 5 — Test crash sau DB commit trước ack

Đặt hook trong listener ngay sau `OrderCreatedInboxService.apply(E)`. Hook ném exception **một lần** cho E. Đảm bảo:

1. DB commit của lần đầu hoàn tất.
2. Listener nhận exception, Spring Kafka error handler retry theo config.
3. Lần retry gặp marker E đã commit.
4. Sau hai completed attempts, business row count = 1 và inbox count = 1.

Với bài mở rộng, chạy consumer trong container/process riêng, kill đúng thời điểm bằng signal, restart cùng group. Phân biệt **throw exception** với **process kill** và giải thích vì sao kết quả DB giống nhau không chứng minh infrastructure failover giống nhau.

### Bài 6 — Lỗi dữ liệu không được đánh dấu completed

Publish:

```json
{
  "eventId": null,
  "eventType": "OrderCreated",
  "schemaVersion": 99
}
```

Yêu cầu:

- Nêu hai lý do reject: event ID thiếu và schema version không hỗ trợ.
- Cấu hình policy retry/permanent error/DLT phù hợp.
- Assert **không có inbox/notification row** cho record invalid.
- Đảm bảo DLT đã nhận record (nếu contract yêu cầu), và không test “đã xử lý” chỉ vì Kafka offset có thể đã advance sau recover.
- Nếu có PII trong payload, giới hạn nội dung DLT/log và chính sách bảo quản.

**Đáp án định hướng:** Poison message được quarantine theo policy; không gán UUID mới, không nuốt exception và trả success như event hoàn chỉnh.

### Bài 7 — Hai loại duplicate khác nhau

Cho:

```text
E1: eventId=abc, orderId=O, eventType=OrderCreated
E1': eventId=abc, orderId=O, eventType=OrderCreated  (redelivery)
E2: eventId=xyz, orderId=O, eventType=OrderCreated  (producer bug?)
E3: eventId=def, orderId=O, eventType=OrderPaid
```

Phân tích:

- E1' là duplicate theo event identity; inbox chặn.
- E2 khác event ID nhưng có thể là duplicate business command; cần unique business invariant hoặc producer idempotency.
- E3 là một event business khác hợp lệ; dedup theo `orderId` sẽ sai.

Thiết kế thêm `business_operation_id`/`aggregateVersion` hoặc constraint thích hợp và giải thích vì sao không thể dùng một khóa đơn lẻ cho mọi loại lặp.

### Bài 8 — Xử lý email provider bị mất response

Sender đã gọi provider với request key N, provider **đã gửi email**, nhưng TCP reset trước khi response tới app. Notification DB vẫn ở trạng thái `SENDING`.

Hãy đề xuất:

1. Cách lưu notification intent bền vững trước provider call.
2. Cách retry bằng **cùng idempotency key N** nếu provider hỗ trợ.
3. Cách query provider status hoặc reconcile nếu endpoint cho phép.
4. Cách đánh dấu trạng thái trong DB và xử lý duplicate callbacks.
5. Những bảo đảm **không thể tuyệt đối** nếu provider không có idempotency/query receipt.

**Đáp án định hướng:** Inbox tại Kafka consumer bảo đảm tạo một intent, nhưng sender/provider là **một consistency boundary mới**; không thể lấy DB transaction cục bộ để rollback email đã gửi.

### Bài 9 — Retention và replay lịch sử

Inbox marker giữ 14 ngày, Kafka DLT có thể replay sau 60 ngày. Hãy trả lời:

- Một event 30 ngày tuổi được redrive thì có nguy cơ gì?
- Cần tăng retention, archive, hoặc business uniqueness thế nào?
- Nếu cần rebuild projection v2, có nên xóa toàn bộ marker inbox v1 không?
- Khi partition bảng theo ngày, unique `(consumer_name,event_id)` có còn global guarantee không?

**Đáp án định hướng:** Replay ngoài 14 ngày có thể tạo effect trùng nếu không còn marker/invariant khác. Backfill projection v2 nên dùng consumer/version riêng và giới hạn side effects, không phát lại email/payment ngoài ý muốn. Kiểm chứng unique constraints trên schema partitioned thực.

### Bài 10 — Viết báo cáo coverage một integration test

Điền bảng đánh giá:

```text
Test: InboxKafkaIT.twoKafkaRecordsWithSameLogicalEventCreateOneEffect
Real dependencies:
  Kafka Testcontainers; Spring Kafka listener; JdbcTemplate;
  PostgreSQL Testcontainers; Spring transaction manager
Stimulus:
  Two broker records with same logical eventId
Evidence:
  Producer futures; completed listener attempts >= 2;
  inbox marker count = 1; notification intent count = 1
Excluded:
  Producer HTTP/outbox; process kill/rebalance; email provider;
  legacy event replay after inbox retention purge
Residual risk:
  Different eventIds for duplicate business action;
  provider idempotency; multi-instance operation
```

**Tiêu chí đạt:** report không tuyên bố test đã kiểm tra process crash, email delivery hoặc producer idempotency nếu chưa kích hoạt những ranh giới đó.

### Tiêu chí nghiệm thu toàn bộ phần thực hành

| Nội dung | Bằng chứng cụ thể |
|---|---|
| At-least-once | Chỉ rõ đường broker giao lại và offset commit |
| Inbox schema | Unique `(consumer_name,event_id)`, migration đúng |
| Atomicity | Inbox marker + side effect commit/rollback cùng transaction |
| Duplicate | Sequential/concurrent calls cho đúng một business row |
| Failure | Fault trước commit cho phép retry; fault sau commit ngăn duplicate |
| Kafka | Broker/listener thật khi claim về delivery/ack |
| Poison event | Schema validation, bounded retry, DLT policy |
| External effect | Idempotency/intent/reconciliation; không hứa exactly-once mù |
| Retention | Horizon phù hợp replay, dữ liệu được xử lý theo policy |
| CI | Mapped ports, group/topic/IDs riêng, timeout/readiness và cleanup |

## 27. Checklist trước khi đưa consumer inbox vào bộ kiểm thử tích hợp

- [ ] Đã định nghĩa **logical event identity** được giữ nguyên qua publish/retry/redelivery.
- [ ] Đã phân biệt eventId, Kafka topic/partition/offset, orderId, requestId và correlationId.
- [ ] `consumer_name` là tên **nghiệp vụ tiêu thụ logic** ổn định, không sinh theo pod/instance.
- [ ] Các logical consumers khác nhau không vô tình dùng chung marker và bỏ qua việc hợp lệ.
- [ ] Bảng `consumer_inbox` có unique/primary key được **database thật** enforce.
- [ ] Không dùng `SELECT exists` rồi insert như cơ chế dedup duy nhất.
- [ ] Inbox marker và **business DB effect** được ghi bằng cùng datasource/transaction manager trong một transaction.
- [ ] Spring `@Transactional` thực sự chạy qua proxy; không bị self-invocation hoặc tự tạo bean bỏ qua advice.
- [ ] Exception DB/validation thực sự rollback transaction, không bị catch-and-swallow để listener trả success.
- [ ] Branch duplicate là no-op có kiểm soát, không tạo tác dụng phụ mới.
- [ ] Logic phân biệt conflict payload/aggregate với bản sao cùng event ID khi domain yêu cầu.
- [ ] Có business uniqueness/invariant riêng khi hai eventIds khác nhau đại diện một command trùng.
- [ ] Đã kiểm tra propagation `REQUIRES_NEW` hoặc datasource thứ hai không tách marker khỏi business effect ngoài ý muốn.
- [ ] Kafka listener chỉ hoàn tất thành công sau commit DB; ack/offset policy được kiểm chứng.
- [ ] `enable-auto-commit`, `ack-mode`, retry/error handler được cấu hình rõ theo Spring Kafka version.
- [ ] Không giả định Kafka EOS/idempotent producer đã bao phủ PostgreSQL hoặc HTTP provider.
- [ ] Test một event lần đầu tạo 1 marker/1 business effect với giá trị field đúng.
- [ ] Test same event nhiều lần tuần tự không làm tăng business effect.
- [ ] Test cạnh tranh ít nhất hai threads/instances trên DB unique constraint thật.
- [ ] Có kiểm thử business SQL fail **sau inbox claim** và marker rollback.
- [ ] Có thử retry cùng event ID sau lỗi được khắc phục.
- [ ] Kafka integration test thực sự gửi hai records cùng event ID và xác nhận **hai listener attempts đã hoàn tất**.
- [ ] Nếu claim crash recovery, đã inject failure đúng **sau DB commit, trước offset commit**.
- [ ] Không dùng `Thread.sleep` làm bằng chứng offset/worker đã hoàn tất; có probe/terminal state và timeout.
- [ ] Malformed schema/eventId missing phải bị reject; không tạo marker “đã xử lý”.
- [ ] Retryable vs permanent errors được phân loại; DLT flow/ack semantics được test khi thuộc phạm vi.
- [ ] Producer, Kafka và consumer được tách thành những commit boundaries rõ.
- [ ] External email/payment/HTTP side effect **không** được coi là rollback được cùng inbox.
- [ ] Với external delivery, dùng durable intent/outbox, provider idempotency/reconciliation khi có thể.
- [ ] Consumer không nhầm event version/ordering với dedup; có state transition/version policy theo domain.
- [ ] Inbox retention dài đủ cho replay/DLT horizon hoặc có business protection còn bền.
- [ ] Khi reprocessing/backfill, có consumer version/ownership rõ, không gửi trùng side effects nhạy cảm.
- [ ] Multi-tenant/source authentication được xác minh trước khi tin event ID/payload.
- [ ] Kafka topic/group/offset, PostgreSQL schema, event fixtures có scope riêng trong CI.
- [ ] Test method không dùng rollback của JUnit làm bằng chứng transaction của listener đã commit.
- [ ] Spring TestContext cache không tái sử dụng các mapped ports của container đã stop.
- [ ] Consumer readiness, retry timers, thread pools và database pool có timeout hữu hạn.
- [ ] Background sender không xóa/đổi state mà test đang assert nếu không thuộc scope.
- [ ] Logs/metrics có eventId, consumer name, duplicate/retry counts và commit/failure stages nhưng không lộ PII/secrets.
- [ ] Báo cáo CI xác nhận test methods thực sự executed, không skipped hoặc 0 tests.
- [ ] Kết luận nêu rõ đâu là **at-least-once delivery**, đâu là **effectively-once database effect**, đâu là residual risk.

## 28. Tổng kết

**Consumer inbox giải quyết một vấn đề rất cụ thể của nhất quán phân tán: cùng một sự kiện logic có thể được giao nhiều lần nhưng thay đổi nghiệp vụ bên trong một database transaction không được thực hiện trùng.** Điểm cốt lõi không phải chỉ có một bảng `processed_messages`, mà là **event identity ổn định + unique constraint trong database thật + inbox marker và business effect được commit/rollback cùng transaction**. Broker offset/ack thường là commit boundary khác, vì vậy redelivery sau database commit phải là một no-op an toàn, còn failure trước commit phải để lại cơ hội retry.

Để kiểm thử đáng tin, bắt đầu từ JUnit/Spring/PostgreSQL Testcontainers cho duplicate tuần tự, cạnh tranh và rollback, sau đó đi qua Kafka Testcontainers để xác minh listener thật, retries và offset semantics. Khi muốn chứng minh **crash sau DB commit nhưng trước ack**, phải inject lỗi đúng điểm và đợi đủ bằng chứng hai attempts. Đừng chỉ nhìn một row còn lại mà kết luận cả hai records đã được xử lý.

Đối với **email, payment, HTTP provider, Kafka topic khác hoặc database khác**, inbox ở PostgreSQL **không tạo transaction phân tán một cách tự động**. Hãy dùng durable intent/outbox, idempotency của provider và reconciliation theo yêu cầu; tránh hứa “exactly once” ngoài phạm vi mà test thực sự có thể chứng minh. Đồng thời phải tính tới business duplicate khác event ID, sự kiện sai thứ tự, retention/purge, reprocessing và cô lập dữ liệu giữa các tests trong CI.

**Câu hỏi tự đánh giá:** Nếu consumer commit DB nhưng crash trước offset ack, hệ thống có tạo notification thứ hai không? Nếu marker inbox đã commit nhưng business insert chưa commit, replay có bị bỏ mất không? Nếu producer gửi hai event IDs khác nhau cho cùng một order command, ai bảo vệ invariant? Và nếu email provider đã gửi nhưng response mất, inbox của Kafka consumer có đủ bảo đảm không gửi lại không? Một thiết kế tốt phải trả lời bằng **transaction boundaries và test evidence cụ thể**, không chỉ bằng tên annotation hoặc cấu hình Kafka.
