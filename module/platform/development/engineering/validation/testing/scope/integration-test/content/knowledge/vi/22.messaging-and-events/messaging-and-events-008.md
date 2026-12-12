# Retry, dead-letter queue và message không xử lý được

## Mục tiêu học tập

Trong một hệ thống dùng Kafka hoặc message broker tương đương, consumer không phải lúc nào cũng xử lý được message ngay lần đầu. Database có thể mất kết nối vài giây; dịch vụ HTTP downstream trả `503`; một event lại có JSON hỏng, thiếu trường quan trọng hoặc schema version mà consumer chưa hỗ trợ. **Retry mọi lỗi vô hạn** có thể làm nghẽn partition, lặp tác dụng phụ và khiến một message hỏng chặn tất cả message đứng sau. Ngược lại, **bỏ qua message gặp lỗi** có thể gây mất dữ liệu nghiệp vụ không thể phát hiện.

Bài này thuộc chương **Messaging và sự kiện** của module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**. Mục tiêu chung của module là học thiết kế kiểm thử tích hợp xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài bằng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để bộ test ổn định trong CI. Trọng tâm bài là thiết kế và kiểm chứng **retry, dead-letter queue/topic (DLQ/DLT), poison message, offset/ack và khả năng khôi phục**.

Sau bài học, bạn có thể:

- Phân loại lỗi **transient**, **permanent**, **deserialization**, **business**, **dependency** và xác định lỗi nào được retry.
- Giải thích số lần attempt, backoff, jitter, deadline, lag, consumer group, partition ordering, offset commit và tác dụng của retry lên throughput.
- Cấu hình Spring Kafka `DefaultErrorHandler` và `DeadLetterPublishingRecoverer` với DLT có tên, partition và serializer đúng.
- Hiểu điểm khác nhau giữa exception trong listener, lỗi deserializer **trước khi listener chạy**, blocking retry và non-blocking retry topics.
- Tạo consumer idempotent dùng PostgreSQL và xác minh không tạo hiệu ứng trùng khi message được giao lại.
- Viết integration test với Kafka + PostgreSQL Testcontainers, JUnit 5, Spring TestContext và Awaitility để kiểm happy path, poison message, retry exhaustion, DLT và replay.
- Thiết lập quy trình vận hành DLT: quan sát, phân loại, sửa nguyên nhân, redrive an toàn và chống replay vô hạn.

## 1. Vấn đề: một message thất bại ở đâu?

Giả sử Billing Service phát `InvoiceIssued`. Consumer của Reporting Service nhận sự kiện, ghi một read model ở PostgreSQL và có thể gọi dịch vụ thông báo.

~~~mermaid
sequenceDiagram
    participant P as Billing producer
    participant K as Kafka topic invoices.events
    participant C as Reporting consumer
    participant D as PostgreSQL
    participant H as External notification API
    participant X as Dead-letter topic
    P->>K: InvoiceIssued (eventId, invoiceId)
    K->>C: Deliver record
    C->>C: Deserialize + validate
    alt Hợp lệ và DB sẵn sàng
        C->>D: Transaction: dedupe + projection
        D-->>C: Commit
        C-->>K: Tiến độ offset/ack
    else Lỗi tạm thời
        C->>C: Backoff + retry có giới hạn
        C->>D: Thử lại xử lý
    else Lỗi không thể xử lý hoặc hết retry
        C->>X: Publish original record + metadata lỗi
        X-->>C: Broker ack
        C-->>K: Đánh dấu đã recover theo chính sách
    end
    Note over H: HTTP call bên ngoài không tự rollback theo DB
~~~

**Hai điều tuyệt đối không đánh đồng:**

- “Consumer method nhận được record” khác “business transaction đã commit”.
- “Record đã chuyển sang DLT” khác “nghiệp vụ đã hoàn tất thành công”.

DLT là vùng **cách ly lỗi để điều tra và phục hồi**; không phải thùng rác có thể quên. Khi chuyển DLT, cần có cảnh báo, chủ sở hữu xử lý và quy trình redrive nếu dữ liệu vẫn quan trọng.

## 2. Bốn trạng thái của một message

| Trạng thái | Nghĩa | Thực hành kiểm thử |
| --- | --- | --- |
| Đang ở topic chính | Producer đã gửi record vào broker | Dùng consumer observer kiểm key/value/headers |
| Đã được consumer đọc | Listener/container nhận record | Spy/metrics hoặc side effect/attempt probe có kiểm soát |
| Đã áp dụng hiệu ứng nghiệp vụ | DB transaction hoặc hành động bên ngoài thành công | Query PostgreSQL sau commit, kiểm remote fake nếu có |
| Đã recover sang DLT | Policy xác định không xử lý tiếp ở topic chính | Consumer observer đọc record DLT và kiểm chưa có success side effect |

Đây là các trạng thái khác nhau; một record có thể nằm ở topic chính lẫn DLT, và Kafka giữ record theo retention kể cả sau khi group commit offset. “Ack” không xóa record khỏi topic. RabbitMQ có cơ chế queue ack khác; không áp dụng cách hiểu offset Kafka vào RabbitMQ.

## 3. Phân loại lỗi trước khi viết retry

Việc retry có hợp lý hay không phụ thuộc **nguyên nhân và khả năng trạng thái sẽ thay đổi**:

| Nhóm | Ví dụ | Retry tự động? | Hướng cuối |
| --- | --- | --- | --- |
| Transient infrastructure | DB connection tạm lỗi, broker/network chập chờn | Có, giới hạn số attempt/thời gian | Thành công hoặc DLT/alert |
| Transient downstream | HTTP `429`/`503`, timeout ngắn | Có điều kiện, deadline và idempotency | Thành công hoặc DLT/alert |
| Permanent contract | JSON sai, kiểu field không phù hợp, enum lạ, schema version không hỗ trợ | Thường không | DLT/quarantine ngay |
| Permanent validation | Thiếu `invoiceId`, amount âm, tenant rỗng | Không, nếu retry không thể thay đổi payload | DLT và sửa producer/contract |
| Domain state tạm thời | Event tham chiếu invoice chưa materialize | Tùy consistency/ordering, bounded retry | Thành công hoặc workflow bù |
| Domain state không hợp lệ | Invoice đã hủy vĩnh viễn | Thường không; có thể audit/reject | DLT/rejection theo hợp đồng |
| Duplicate event | `eventId` đã được xử lý thành công | Không cần retry | Ack, không lặp side effect |
| Security/tenant violation | Producer không được phép, tenant mismatch | Không retry tự động vô hạn | Quarantine/audit an toàn |
| Code bug | `NullPointerException` không dự kiến | Không giả định là transient | Fail + alert, DLT khi policy quy định |

Không biến mọi `RuntimeException` thành một loại retryable. Ngược lại, cũng không tự động coi mọi lỗi HTTP 4xx đều vĩnh viễn: `429 Too Many Requests` thường có ngữ nghĩa transient; `409` có thể là conflict tạm hoặc vĩnh viễn tùy API.

### Quy tắc ra quyết định

~~~mermaid
flowchart TD
    A["Listener nhận record"] --> B{"Deserialize + contract hợp lệ?"}
    B -->|Không| C["PermanentMessageException"]
    C --> D["DLT/quarantine theo policy"]
    B -->|Có| E{"Event đã xử lý?"}
    E -->|Có| F["Ack không tạo thêm hiệu ứng"]
    E -->|Không| G["Áp dụng business operation"]
    G --> H{"Thành công?"}
    H -->|Có| I["Commit DB trước ack/offset"]
    H -->|Không| J{"Nguyên nhân retryable?"}
    J -->|Không| D
    J -->|Có| K{"Còn retry budget?"}
    K -->|Có| L["Backoff → xử lý lại"]
    L --> G
    K -->|Không| D
~~~

Một lỗi chỉ nên được đánh dấu `non-retryable` khi không có cơ sở cho rằng retry cùng input sẽ giúp. Với lỗi không rõ nguồn gốc, chính sách cần quy định có retry ngắn trước khi cách ly hay không, thay vì để retry vô tận.

## 4. Retry không đồng nghĩa redelivery và replay

Ba thuật ngữ thường bị dùng thay nhau:

- **Retry:** cơ chế chủ động xử lý lại một lần thất bại, có thể trong cùng listener container hoặc qua một retry topic.
- **Redelivery:** broker/container phân phối cùng record trở lại vì chưa có tiến độ ack/offset phù hợp hoặc sau rebalance/restart.
- **Replay/redrive:** chủ động phát hoặc đọc lại message đã lưu (trong topic chính/DLT/backup) phục vụ khôi phục hoặc reprocessing.

Một record Kafka có thể được xử lý nhiều lần dù ứng dụng **không cấu hình retry explicit**, ví dụ process crash sau khi DB commit nhưng trước khi offset commit. Consumer phải có idempotency cho các hiệu ứng không được phép lặp.

### Delivery semantics

| Semantics | Bảo đảm thực tế | Hệ quả |
| --- | --- | --- |
| At-most-once | Có thể mất message nhưng không chủ động lặp | Thường không phù hợp lệnh tài chính quan trọng |
| At-least-once | Record có thể được xử lý lại | Phải chống duplicate side effects |
| Exactly-once trong phạm vi cụ thể | Kafka transactions có thể hỗ trợ bảo đảm trong pipeline Kafka đã cấu hình | Không tự khiến PostgreSQL hoặc external HTTP chính xác một lần |

Đừng dựa vào `enable.idempotence=true` của Kafka producer để khẳng định consumer cập nhật SQL “exactly once”. Idempotent producer giúp tránh một số duplicate do producer retry **trong phạm vi producer session/protocol**, không thay thế bảng dedupe và giao dịch nghiệp vụ.

## 5. Blocking retry và non-blocking retry topics

### Blocking retry

Listener/container giữ record đang lỗi và thử lại với backoff theo error handler. Trong thời gian đó, việc xử lý những record khác trên cùng consumer thread/partition có thể bị trì hoãn.

~~~mermaid
flowchart LR
    T["Main topic partition"] --> R1["Attempt 1"]
    R1 -->|Fail| W1["Backoff"]
    W1 --> R2["Attempt 2"]
    R2 -->|Fail| W2["Backoff"]
    W2 --> R3["Attempt 3"]
    R3 -->|Fail| D["DLT"]
    R2 -->|Success| OK["Commit effect + progress"]
    R3 -->|Success| OK
~~~

Phù hợp cho các lỗi ngắn hạn: DB mất kết nối trong vài trăm mili-giây, một call RPC chỉ cần retry ngắn. Không phù hợp để giữ một partition chờ hàng giờ.

### Non-blocking retry topics

Một cấu hình như Spring Kafka `@RetryableTopic` có thể chuyển record thất bại sang topic retry để xử lý sau, cho phép consumer main topic tiến lên trong khi record lỗi chờ.

~~~mermaid
flowchart LR
    M["invoices.events"] -->|Fail| R1["invoices.events-retry"]
    R1 -->|Fail + delay| R2["invoices.events-retry-long"]
    R2 -->|Exhausted| D["invoices.events-dlt"]
    M -->|Success| S["Projection DB"]
    R1 -->|Success| S
    R2 -->|Success| S
~~~

**Đánh đổi quan trọng:** chuyển record sang topic retry khác có thể làm **mất thứ tự xử lý theo key** so với luồng gốc. Record kế tiếp của cùng invoice có thể đi qua main topic trước khi record cũ hoàn tất retry. Không chọn non-blocking retry cho aggregate yêu cầu ordering chặt nếu chưa có version check, dependency control hoặc giải pháp ordering riêng.

| Tiêu chí | Blocking retry | Retry topic |
| --- | --- | --- |
| Thời gian backoff | Ngắn/hữu hạn | Có thể hỗ trợ delay dài hơn |
| Ảnh hưởng main partition | Có thể chặn tiến độ | Main consumer có thể tiếp tục |
| Ordering theo aggregate | Thường dễ giữ hơn trong cùng partition | Cần kiểm vì retry đi qua topic khác |
| Số topics/consumers | Ít | Nhiều; cần quản lý deployment và lag |
| Quan sát | Listener attempts/backoff | Retry topic lag, record age, DLT |
| Độ phức tạp | Thấp hơn | Cao hơn: topology, naming, concurrency |

Dù chọn loại nào, phải định nghĩa **retry budget**, phân loại lỗi và hành vi khi broker/DLT publish thất bại.

## 6. Thiết kế retry budget: attempts, backoff, jitter và deadline

Không viết “retry 3 lần” mà không nói có tính lần đầu hay không. Ví dụ `FixedBackOff(200L, 2L)` trong Spring Kafka biểu diễn khoảng cách 200 ms và **hai lần retry sau lần xử lý đầu**, tức tối đa ba lần listener attempt theo luồng thông thường.

Các yếu tố cần tính:

- **Max attempts:** số lần xử lý tối đa (phân biệt first attempt và retries).
- **Backoff:** cố định, exponential hoặc theo `Retry-After` của HTTP dependency.
- **Jitter:** lệch ngẫu nhiên có kiểm soát để không làm các consumer cùng retry đồng bộ.
- **Total deadline:** không để tổng thời gian retry vượt thời hạn nghiệp vụ hoặc gây xử lý quá muộn.
- **Partition lag:** blocking retries tăng lag; giám sát lag và age của record.
- **Consumer liveness:** backoff dài có thể tương tác với poll/heartbeat/rebalance; dùng cơ chế pause/resume/error handler được framework hỗ trợ thay vì tự sleep rất lâu.
- **Idempotency:** mỗi attempt có thể đã thực hiện một phần side effect trước khi fail.

### Ví dụ tính ngân sách đơn giản

Nếu có lần đầu và hai retry, mỗi backoff là 200 ms, thời gian xử lý mỗi attempt có thể tới 500 ms, tổng thời gian *xấp xỉ tối đa* 3 × 500 + 2 × 200 = 1.900 ms, **chưa bao gồm** thời gian broker, scheduling, DB pool, DLT publish và rebalances. Không dùng phép tính này làm cam kết latency tuyệt đối khi external dependency có deadline riêng.

Với nghiệp vụ gửi email, retry sau vài giây hoặc phút có thể phù hợp; với xác nhận tồn kho đang biến động, event quá cũ có thể không còn giá trị. Policy phải đưa yếu tố **tuổi record** và thời hạn nghiệp vụ vào quyết định.

## 7. Event contract ví dụ: InvoiceIssued

Bài dùng Kafka và Spring Kafka làm ví dụ chính. Producer phát event từ Billing Service; Reporting Consumer lưu projection ở PostgreSQL.

~~~json
{
  "eventId": "94b0df2e-7cfa-4187-842e-ab992f6814a9",
  "eventType": "invoice.issued",
  "schemaVersion": 1,
  "invoiceId": "657ff3e5-11ad-4fa6-b160-c42a31cff18b",
  "tenantId": "tenant-a",
  "totalAmount": 149.90,
  "occurredAt": "2026-06-01T08:30:00Z"
}
~~~

| Field | Hợp đồng | Failure path |
| --- | --- | --- |
| `eventId` | UUID duy nhất, ổn định khi retry/replay | Missing/sai type → permanent |
| `eventType` | `invoice.issued` | Không hỗ trợ type → routing/reject |
| `schemaVersion` | Consumer này hỗ trợ `1` | Version mới chưa hỗ trợ → quarantine/DLT |
| `invoiceId` | UUID, dùng làm Kafka record key | Missing/key mismatch → permanent |
| `tenantId` | Không rỗng, thuộc tenant được phép | Security/contract failure |
| `totalAmount` | BigDecimal không âm | Âm/sai kiểu → permanent |
| `occurredAt` | Instant hợp lệ, contract timezone rõ | Sai định dạng → permanent |

Java DTO:

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

public record InvoiceIssuedEvent(
        UUID eventId,
        String eventType,
        int schemaVersion,
        UUID invoiceId,
        String tenantId,
        BigDecimal totalAmount,
        Instant occurredAt
) {}
~~~

**Không serialise trực tiếp JPA entity** làm event. Entity thay đổi theo ORM; payload cần một hợp đồng versioned. Với JSON, phải quy định cách xử lý unknown, null, missing và numeric precision. Với Avro/Protobuf/Schema Registry, còn cần contract về schema ID và compatibility mode.

### Key và headers

Kafka record **key** nên là `invoiceId` khi nghiệp vụ cần ordering của các sự kiện cùng invoice. Headers có thể có correlation ID, trace ID, schema ID và event type, nhưng không xem chúng đáng tin chỉ vì có mặt. Khi test, phải assert key được gửi đúng và event ID không bị thay giữa retry/redrive.

## 8. Schema PostgreSQL cho consumer idempotent

Tạo projection và bảng processed marker trong cùng database transaction:

~~~sql
CREATE TABLE invoice_projection (
    invoice_id UUID PRIMARY KEY,
    tenant_id VARCHAR(80) NOT NULL,
    total_amount NUMERIC(12, 2) NOT NULL
        CHECK (total_amount >= 0),
    applied_count INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE processed_invoice_events (
    consumer_name VARCHAR(80) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (consumer_name, event_id)
);
~~~

`applied_count` là cột quan sát dành cho ví dụ để thấy duplicate event **không được áp dụng lại**. Trong production, projection có thể chứa version/state khác thay vì counter này. Khi một invoice có nhiều event hợp lệ khác nhau, cần quy định state transition và ordering; không dùng duy nhất `invoiceId` làm dedupe key vì sẽ loại nhầm event hợp lệ.

### Vì sao processed marker phải cùng transaction?

| Cửa sổ lỗi | Marker và projection cùng transaction | Nếu tách transaction |
| --- | --- | --- |
| Projection update thất bại | Marker rollback theo | Marker có thể lưu trước, replay bị bỏ qua |
| Marker insert thất bại | Không cập nhật projection | Projection có thể ghi trước, replay gây trùng |
| Commit xong, offset chưa commit | Replay thấy marker và bỏ qua | Có thể lặp hiệu ứng |
| Hai consumer đồng thời cùng eventId | PK/unique giúp serialize xử lý trùng | Check-then-insert ngoài DB có race |

Idempotent processing bảo vệ **hiệu ứng business**, không làm biến mất duplicate record trên Kafka.

## 9. Consumer handler có giao dịch và chống duplicate

Ví dụ dùng `JdbcTemplate`, `@Transactional` và PostgreSQL `ON CONFLICT`:

~~~java
import java.math.BigDecimal;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

class PermanentMessageException extends RuntimeException {
    PermanentMessageException(String message) {
        super(message);
    }
    PermanentMessageException(String message, Throwable cause) {
        super(message, cause);
    }
}

@Service
class InvoiceProjectionHandler {
    private static final String CONSUMER = "invoice-projection-v1";

    private final JdbcTemplate jdbc;

    InvoiceProjectionHandler(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void apply(InvoiceIssuedEvent event) {
        validate(event);

        int inserted = jdbc.update("""
            INSERT INTO processed_invoice_events
                (consumer_name, event_id)
            VALUES (?, ?)
            ON CONFLICT (consumer_name, event_id)
                DO NOTHING
            """, CONSUMER, event.eventId());

        if (inserted == 0) {
            return; // Cùng eventId đã được áp dụng thành công.
        }

        jdbc.update("""
            INSERT INTO invoice_projection
                (invoice_id, tenant_id, total_amount, applied_count)
            VALUES (?, ?, ?, 1)
            ON CONFLICT (invoice_id) DO UPDATE SET
                tenant_id = EXCLUDED.tenant_id,
                total_amount = EXCLUDED.total_amount,
                applied_count =
                    invoice_projection.applied_count + 1
            """,
            event.invoiceId(), event.tenantId(),
            event.totalAmount());
    }

    private static void validate(InvoiceIssuedEvent e) {
        if (e == null
                || e.eventId() == null
                || e.invoiceId() == null
                || e.tenantId() == null
                || e.tenantId().isBlank()
                || e.totalAmount() == null
                || e.totalAmount().signum() < 0
                || e.occurredAt() == null
                || e.schemaVersion() != 1
                || !"invoice.issued".equals(e.eventType())) {
            throw new PermanentMessageException(
                "Invalid invoice event contract");
        }
    }
}
~~~

**Điều cần kiểm:**

1. Event hợp lệ insert đúng row với `tenant_id` và `total_amount`.
2. Cùng eventId phát lại không tăng `applied_count`.
3. Nếu SQL thứ hai throw exception, transaction rollback cả marker ở SQL thứ nhất; retry vẫn có thể xử lý.
4. Hai consumer đồng thời cùng eventId không làm tăng counter hai lần; DB unique constraint là bảo vệ thực.
5. Validation lỗi xảy ra trước mutation, được coi là permanent để đưa vào DLT.
6. Event có eventId mới nhưng invoiceId cũ là **một event mới**; handler mẫu tăng counter; hệ thống thật phải kiểm loại event/version để tránh state regression.

Một số hệ thống cần **serializable isolation**, optimistic locking, aggregate version hoặc explicit row lock để bảo vệ nhiều loại event có quan hệ thứ tự. Dedupe theo eventId không tự bảo đảm ordering.

## 10. Lỗi listener và lỗi deserialization là hai vị trí khác nhau

### Trường hợp A: nhận String, parse JSON bên trong listener

~~~java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

@Component
class InvoiceEventsListener {
    private final ObjectMapper mapper;
    private final InvoiceProjectionHandler handler;

    InvoiceEventsListener(
            ObjectMapper mapper,
            InvoiceProjectionHandler handler) {
        this.mapper = mapper;
        this.handler = handler;
    }

    @KafkaListener(
        topics = "${app.events.topic}",
        groupId = "${app.events.group-id}"
    )
    public void consume(ConsumerRecord<String, String> record) {
        InvoiceIssuedEvent event;
        try {
            event = mapper.readValue(
                    record.value(), InvoiceIssuedEvent.class);
        } catch (JsonProcessingException e) {
            throw new PermanentMessageException(
                    "Event JSON cannot be parsed", e);
        }

        // Bảo vệ khỏi payload không khớp metadata/key.
        if (event == null
                || event.invoiceId() == null
                || !event.invoiceId().toString()
                        .equals(record.key())) {
            throw new PermanentMessageException(
                    "Invoice key mismatch");
        }

        // Handler là Spring bean khác: @Transactional chạy qua proxy.
        handler.apply(event);
    }
}
~~~

Với `StringDeserializer`, broker record được deserialize thành String, nên JSON sai sẽ gây exception **trong listener** và đi qua error handler. Đây là một lựa chọn đơn giản cho bài test poison JSON.

### Trường hợp B: JsonDeserializer lỗi trước khi listener được gọi

Nếu cấu hình consumer value-deserializer là `JsonDeserializer<InvoiceIssuedEvent>`, malformed JSON có thể gây deserialization exception **trong Kafka client poll**, trước khi Spring Kafka gọi `@KafkaListener`. Khi đó `try/catch` bên trong listener **không thể bắt** lỗi; một container có thể bị kẹt cùng offset nếu cấu hình error handling không hỗ trợ deserialization failure.

Spring Kafka cung cấp `ErrorHandlingDeserializer` để bao lỗi delegate deserializer và chuyển thông tin lỗi thành header mà listener container/error handler có thể xử lý.

Ví dụ cấu hình hướng dẫn:

~~~yaml
spring:
  kafka:
    consumer:
      key-deserializer: org.apache.kafka.common.serialization.StringDeserializer
      value-deserializer: org.springframework.kafka.support.serializer.ErrorHandlingDeserializer
      properties:
        spring.deserializer.value.delegate.class: org.springframework.kafka.support.serializer.JsonDeserializer
        spring.json.value.default.type: com.example.messaging.InvoiceIssuedEvent
        spring.json.trusted.packages: com.example.messaging
~~~

Trong ứng dụng thật, sửa `com.example.messaging.InvoiceIssuedEvent` và trusted packages đúng package của project; không dùng `spring.json.trusted.packages: "*"` vô điều kiện. Với deserializer typed, error handler cần cấu hình DLT producer phù hợp **raw byte[]** (đối với record deserialization fail) và DTO/value thành công nếu gửi DLT cả hai loại; không giả định `KafkaTemplate<String,String>` luôn gửi được mọi failure payload.

**Quy tắc:** Xác định lỗi xảy ra **trước listener hay trong listener**, rồi chọn deserializer/error handler/DLT serializer và viết test thực sự gửi **raw malformed bytes** từ producer.

## 11. Spring Kafka DefaultErrorHandler: blocking retry có giới hạn

Ví dụ cho listener dùng String payload ở mục 10A:

~~~java
import org.apache.kafka.common.TopicPartition;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.kafka.listener.DefaultErrorHandler;
import org.springframework.kafka.listener.DeadLetterPublishingRecoverer;
import org.springframework.util.backoff.FixedBackOff;

@Configuration
class InvoiceKafkaFailureConfiguration {

    @Bean
    DefaultErrorHandler defaultErrorHandler(
            KafkaTemplate<String, String> template) {

        var recoverer = new DeadLetterPublishingRecoverer(
                template,
                (record, exception) -> new TopicPartition(
                    record.topic() + ".DLT",
                    record.partition()));

        // Lần đầu + tối đa 2 retries; mỗi backoff 200 ms.
        var handler = new DefaultErrorHandler(
                recoverer,
                new FixedBackOff(200L, 2L));

        // Poison/invalid contract được cách ly ngay.
        handler.addNotRetryableExceptions(
                PermanentMessageException.class);

        return handler;
    }
}
~~~

**Hành vi mong muốn:**

- Event hợp lệ: listener/handler thành công → commit database → container quản lý tiến độ offset/ack theo config.
- `PermanentMessageException`: không retry hai lần; recoverer publish record gốc sang `topic + ".DLT"`.
- Exception transient (ví dụ `DataAccessResourceFailureException`): error handler thử lại có giới hạn; hết ngân sách → publish DLT.
- DLT publisher thất bại: **không coi message đã recover thành công**. Phải cấu hình và test cơ chế xử lý recoverer error, offset/ack và alert theo Spring Kafka version thực.

### Vì sao chọn destination tường minh?

`DeadLetterPublishingRecoverer` có default naming/partition policy tùy phiên bản và cấu hình. Ở ví dụ, destination là `invoices.events.DLT` và **giữ partition nguồn**. Vì vậy DLT phải có **ít nhất cùng số partitions** với main topic. Nếu không, DLT publish có thể lỗi “invalid partition” và làm recovery thất bại.

Nếu muốn chọn partition tự động, có thể dùng `new TopicPartition(dltTopic, -1)` theo API của recoverer; khi đó record được gửi theo partitioner của producer, không bảo đảm giữ partition gốc. Chọn có chủ đích theo ordering/forensics contract.

### Không phụ thuộc chuỗi exception message

DefaultErrorHandler nhận wrapper exceptions trong một số trường hợp; Spring Kafka có cơ chế kiểm tra cause và các loại fatal mặc định ở những phiên bản cụ thể. Test phải chứng minh policy thực tế trên container/broker version đang dùng. Không so sánh nguyên văn “Connection refused” hoặc stack trace để quyết định permanent/transient.

## 12. Cấu hình listener, producer và topic

Application properties ví dụ:

~~~yaml
app:
  events:
    topic: invoices.events
    group-id: reporting-projection

spring:
  kafka:
    producer:
      key-serializer: org.apache.kafka.common.serialization.StringSerializer
      value-serializer: org.apache.kafka.common.serialization.StringSerializer
      acks: all
    consumer:
      key-deserializer: org.apache.kafka.common.serialization.StringDeserializer
      value-deserializer: org.apache.kafka.common.serialization.StringDeserializer
      auto-offset-reset: earliest
      enable-auto-commit: false
    listener:
      ack-mode: record
~~~

`enable-auto-commit=false` giao trách nhiệm quản lý progress cho listener container. `ack-mode: record` cho phép container xử lý tiến độ theo record và chính sách error handler, nhưng **không có nghĩa offset commit và DB commit atomic**. Test cần xác minh DB transaction đã commit, hành vi redelivery và DLT recovery theo runtime.

Tạo main topic và DLT với cùng partition count:

~~~java
import org.apache.kafka.clients.admin.NewTopic;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.kafka.config.TopicBuilder;

@Configuration
class InvoiceTopicConfiguration {
    @Bean
    NewTopic invoiceEvents(
            @Value("${app.events.topic}") String name) {
        return TopicBuilder.name(name)
                .partitions(3)
                .replicas(1)
                .build();
    }

    @Bean
    NewTopic invoiceEventsDlt(
            @Value("${app.events.topic}") String name) {
        return TopicBuilder.name(name + ".DLT")
                .partitions(3)
                .replicas(1)
                .build();
    }
}
~~~

Production cần chọn replication factor, min.insync.replicas, ACL, retention và partition count theo hạ tầng; container test một broker thường chỉ hỗ trợ replica factor 1. Khi tự động tạo topic bị tắt, migrations/provisioning môi trường phải tạo sẵn cả main và DLT.

## 13. DLT là gì và giữ lại những thông tin nào?

DLT/DLQ chứa message **không thể xử lý theo chính sách hiện tại**, thường kèm metadata lỗi. Nó giúp hệ thống tiếp tục xử lý record sau trong topic chính, đồng thời giữ bằng chứng để vận hành.

Một record DLT có thể gồm:

- **Key gốc** và raw payload gốc; không biến JSON sai thành object giả hợp lệ.
- **Original topic/partition/offset** nếu recoverer thêm metadata header.
- **Exception class/type** và stack trace hoặc message đã được hạn chế/kiểm soát.
- **Timestamp**, consumer/group/retry metadata theo config.
- **Correlation/event ID** khi parse được; nếu payload hỏng, cần một key riêng để tìm record.
- **Schema version** nếu contract có.

Các header cụ thể như `kafka_dlt-original-topic`, `kafka_dlt-exception-fqcn` có thể thay đổi giữa phiên bản/framework; không hardcode tên hoặc dữ liệu nhạy cảm vào public API nếu chưa xác nhận thư viện và cấu hình thực. Ở test, nên ưu tiên kiểm **topic, key, value, original routing metadata** hơn là toàn bộ stack trace.

**DLT không phải endpoint cho client cuối.** Nó cần quyền truy cập chặt, retention, mã hóa/chính sách PII và luồng xử lý vận hành. Không publish message nhạy cảm ra DLT/topic không có ACL tương ứng.

## 14. Offset, acknowledgment và các cửa sổ crash

~~~mermaid
sequenceDiagram
    participant K as Kafka broker
    participant C as Consumer
    participant D as PostgreSQL
    participant L as Dead-letter topic
    K->>C: Deliver record at offset N
    C->>D: BEGIN + apply eventId
    D-->>C: COMMIT
    Note over C,K: Crash tại đây có thể khiến record được giao lại
    C-->>K: Commit offset N+1
    opt Consumer lỗi trước DB commit
        C->>C: Retry hoặc recover
        C->>L: Publish failed record
        L-->>C: DLT ack
        C-->>K: Progress theo recovery policy
    end
~~~

Các trường hợp:

| Thứ tự sự kiện | Hậu quả | Biện pháp |
| --- | --- | --- |
| DB commit → crash trước offset commit | Record có thể được giao lại | Processed marker/idempotent effect |
| Offset commit → crash trước DB commit | Mất hiệu ứng nếu không redelivery | Tránh ack trước business commit |
| DLT publish thành công → crash trước offset progress | Cùng record có thể vào DLT lần nữa | DLT handling idempotent theo original identity |
| DLT publish thất bại → offset vẫn bị bỏ qua sai | Message có nguy cơ mất | Không coi recovery thành công, test failover/alert |
| Consumer restart sau outbox/DB schema change | Replay event cũ có thể không parse | Compatibility/replay test |

Với Kafka, committing offset thường biểu diễn **offset tiếp theo sẽ đọc**, không phải việc xóa record. Một nhóm consumer khác có thể đọc lại từ offset cũ trong retention. Không mong Kafka broker cung cấp atomicity với một JDBC transaction mà chưa xây dựng protocol rõ ràng.

## 15. Retry và idempotency khi có side effect bên ngoài

Nếu consumer gửi email, đặt hàng nhà vận chuyển hoặc gọi payment API, retry sau timeout có thể tạo nhiều hiệu ứng.

Ví dụ:

1. Consumer gọi `POST /payments`.
2. Payment provider đã charge thành công.
3. Response bị mất do timeout.
4. Consumer retry message.
5. Nếu gửi lại request không có idempotency key, khách hàng có thể bị charge hai lần.

**Thiết kế an toàn hơn:**

- Sử dụng `eventId` hoặc một business operation ID ổn định làm idempotency key khi provider hỗ trợ.
- Ghi trạng thái nghiệp vụ/attempt và reconciliation policy.
- Không trộn việc đã gửi request với việc chắc chắn provider chưa xử lý.
- Nếu muốn gọi API sau DB commit, dùng outbox/saga riêng thay vì giữ DB transaction qua network call chậm.
- Test bằng WireMock/MockWebServer: fail có kiểm soát, ghi nhận header idempotency key, xác minh số attempt và không làm phát sinh hành động “thành công” trùng.

Consumer idempotency ở **DB** không tự bảo vệ side effect HTTP nếu HTTP call xảy ra trước khi marker DB commit. Mỗi hệ thống bên ngoài cần một chiến lược idempotency hoặc compensation/reconciliation riêng.

## 16. Khi nào nên dùng @RetryableTopic?

Spring Kafka có non-blocking retry support để chuyển record sang các topic retry với delay. Ví dụ mang tính minh họa:

~~~java
import org.springframework.kafka.annotation.DltHandler;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.kafka.annotation.RetryableTopic;
import org.springframework.retry.annotation.Backoff;

@RetryableTopic(
    attempts = "4",
    backoff = @Backoff(delay = 1_000, multiplier = 2.0),
    include = {TransientProjectionException.class},
    exclude = {PermanentMessageException.class},
    dltTopicSuffix = ".DLT"
)
@KafkaListener(topics = "${app.events.topic}",
               groupId = "${app.events.group-id}")
public void listenWithRetryTopic(String payload) {
    // Parse, validate và apply trong service.
}

@DltHandler
public void handleDlt(String payload) {
    // Quarantine/alert; không coi business operation thành công.
}
~~~

**Đây là mẫu thay thế, không dùng đồng thời một cách vô thức với `DefaultErrorHandler` cùng listener**. API/configuration và cách Spring Kafka tạo retry/DLT topics thay đổi theo phiên bản. Cần kiểm chính xác annotation support, partition/topic naming, dlt handler signature, listener container factory và behavior khi record không retryable. `TransientProjectionException` là kiểu exception ứng dụng minh họa, không phải class Spring có sẵn.

Non-blocking retry không nhất thiết bảo toàn strict ordering cho các event cùng key. Nếu invoice có chuỗi `issued → paid → cancelled`, hãy test trường hợp event đầu bị đưa sang retry topic nhưng event sau được xử lý trước. Có thể cần version-based state machine, hàng đợi theo aggregate hoặc chọn blocking retry.

## 17. Kafka Testcontainers và PostgreSQL Testcontainers

Cấu hình integration test mục tiêu: chạy **broker thật + database thật**, không mock `KafkaTemplate`/`InvoiceProjectionHandler` trong các ca full integration.

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.kafka.KafkaContainer;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
@SpringBootTest
class InvoiceMessagingIT {
    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Container
    static KafkaContainer kafka = new KafkaContainer(
        DockerImageName.parse("apache/kafka-native:3.8.0"));

    @DynamicPropertySource
    static void kafkaProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.kafka.bootstrap-servers",
                kafka::getBootstrapServers);
        registry.add("app.events.topic",
                () -> "invoices.events.it");
        registry.add("app.events.group-id",
                () -> "invoice-projection-it");
    }

    @Autowired JdbcTemplate jdbc;
    @Autowired org.springframework.kafka.core.KafkaTemplate<String,String>
            kafkaTemplate;

    // @Test ở những phần sau được đặt trong class này.
}
~~~

**Điều kiện chạy:** Java 17+, Spring Boot/Spring Kafka phiên bản tương thích, driver PostgreSQL, Flyway/Liquibase migration, Spring Boot Testcontainers, Testcontainers Kafka/PostgreSQL/JUnit, Awaitility và Docker/container runtime. `@ServiceConnection` cho PostgreSQL cần Spring Boot 3.1+. Namespace `org.testcontainers.kafka.KafkaContainer` yêu cầu Testcontainers phiên bản mới hỗ trợ image Kafka native; project cũ có thể dùng namespace/class image tương ứng khác. Không trộn ví dụ từ hai major versions mà chưa kiểm compatibility.

Với các test ở dưới, ứng dụng phải có bean/topic config/serializer từ những phần trước, và Hibernate nếu sử dụng phải dùng migration-first (`ddl-auto=validate`). Một số ví dụ đặt trong các class khác nhau để không lẫn lifecycle; chúng là các mảnh cấu hình cần ghép lại trong dự án minh họa, không phải chương trình độc lập copy một lần là chạy.

## 18. Gửi message thật và quan sát side effect ở DB

Mẫu test dùng Spring Kafka producer và Awaitility:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import com.fasterxml.jackson.databind.ObjectMapper;
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

@Autowired ObjectMapper mapper;

@Test
void validMessageCommitsProjectionAndMarker() throws Exception {
    UUID invoiceId = UUID.randomUUID();
    UUID eventId = UUID.randomUUID();

    InvoiceIssuedEvent event = new InvoiceIssuedEvent(
            eventId, "invoice.issued", 1,
            invoiceId, "tenant-a",
            new BigDecimal("149.90"), Instant.now());

    String json = mapper.writeValueAsString(event);
    kafkaTemplate.send(
            "invoices.events.it",
            invoiceId.toString(), json)
        .get(10, TimeUnit.SECONDS);

    await().atMost(Duration.ofSeconds(15))
        .untilAsserted(() -> {
            var row = jdbc.queryForMap("""
                SELECT tenant_id, total_amount, applied_count
                FROM invoice_projection
                WHERE invoice_id = ?
                """, invoiceId);

            assertThat(row.get("tenant_id")).isEqualTo("tenant-a");
            assertThat((BigDecimal) row.get("total_amount"))
                .isEqualByComparingTo("149.90");
            assertThat(((Number) row.get("applied_count")).intValue())
                .isEqualTo(1);

            Integer processed = jdbc.queryForObject("""
                SELECT COUNT(*) FROM processed_invoice_events
                WHERE consumer_name = ? AND event_id = ?
                """, Integer.class,
                "invoice-projection-v1", eventId);
            assertThat(processed).isEqualTo(1);
        });
}
~~~

Test chứng minh listener nhận được event qua Kafka và DB projection/marker đã commit. Nó **chưa** tự chứng minh consumer offset commit bền vững hay retry/DLT được thực thi. Đối với test về retry, phải bổ sung failure injection và quan sát attempts.

**Cẩn thận với cleanup:** Test này commit row từ listener thread. Transaction ở method test (nếu có) không tự rollback row đó. Dùng per-test invoice ID, cleanup tường minh trong transaction riêng hoặc database/schema riêng, không `deleteAll()` trên môi trường chia sẻ.

## 19. Test poison JSON → DLT, không đụng business DB

Cách kiểm đáng tin cậy:

1. Khởi động broker và topic chính + DLT.
2. Dùng một **observer consumer group riêng** subscribe DLT và đợi partition assignment.
3. Gửi raw malformed JSON vào topic chính với key duy nhất.
4. Poll DLT bằng deadline; lọc theo key hoặc correlation ID của test.
5. Assert DLT chứa raw payload và (nếu policy) metadata original topic.
6. Assert không có projection/processed marker thành công.
7. Gửi tiếp event hợp lệ và chứng minh listener vẫn tiếp tục xử lý.

Ví dụ helper tạo observer consumer:

~~~java
import java.util.Properties;
import java.util.UUID;
import org.apache.kafka.clients.consumer.ConsumerConfig;
import org.apache.kafka.clients.consumer.KafkaConsumer;
import org.apache.kafka.common.serialization.StringDeserializer;

static KafkaConsumer<String, String> newObserver(
        String bootstrapServers) {
    Properties props = new Properties();
    props.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG,
            bootstrapServers);
    props.put(ConsumerConfig.GROUP_ID_CONFIG,
            "dlt-observer-" + UUID.randomUUID());
    props.put(ConsumerConfig.AUTO_OFFSET_RESET_CONFIG, "earliest");
    props.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
            StringDeserializer.class);
    props.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
            StringDeserializer.class);

    return new KafkaConsumer<>(props);
}
~~~

Test với observer chạy trong thread JUnit (KafkaConsumer không thread-safe):

~~~java
import java.time.Duration;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;
import org.apache.kafka.clients.consumer.ConsumerRecord;

@Test
void malformedJsonIsQuarantinedInDlt() throws Exception {
    String uniqueKey = UUID.randomUUID().toString();
    String raw = "{\"eventId\":\"not-a-uuid\",\"broken\":";

    try (var observer = newObserver(kafka.getBootstrapServers())) {
        observer.subscribe(List.of("invoices.events.it.DLT"));

        // poll() thực hiện group join/assignment.
        await().atMost(Duration.ofSeconds(10))
            .until(() -> {
                observer.poll(Duration.ofMillis(100));
                return !observer.assignment().isEmpty();
            });

        kafkaTemplate.send(
            "invoices.events.it", uniqueKey, raw)
            .get(10, TimeUnit.SECONDS);

        AtomicReference<ConsumerRecord<String, String>> found =
            new AtomicReference<>();

        await().atMost(Duration.ofSeconds(15))
            .until(() -> {
                for (var record :
                        observer.poll(Duration.ofMillis(200))) {
                    if (uniqueKey.equals(record.key())) {
                        found.set(record);
                    }
                }
                return found.get() != null;
            });

        assertThat(found.get()).isNotNull();
        assertThat(found.get().value()).isEqualTo(raw);
        assertThat(found.get().topic())
            .isEqualTo("invoices.events.it.DLT");
    }

    // Có thể kiểm thêm không có marker/projection; vì payload hỏng
    // không có invoiceId hợp lệ, dùng test-specific key/metadata
    // hoặc instrumentation để loại trừ mọi success side effect.
}
~~~

Nếu test suite tạo nhiều event, không assert “DLT chỉ có một record” trên topic dùng chung; lọc theo key unique. Group observer riêng giúp không tranh partition với listener chính. Bounded poll tránh `Thread.sleep` tùy ý.

### Khi message đã bị deserialize lỗi trước listener

Test trên với `StringDeserializer` khiến malformed JSON ném từ listener. Nếu dự án dùng `ErrorHandlingDeserializer` với typed value, cần **test riêng raw bytes** và kiểm DLT producer serializer có thể xuất raw payload. Không tái sử dụng test StringDeserializer rồi kết luận đã bao phủ lỗi trong Kafka deserializer.

## 20. Retry transient: cần đo attempts chứ không chỉ nhìn state cuối

Một test đưa dependency đang lỗi 503 hoặc DB fault tạm thời rồi quan sát projection xuất hiện **không tự chứng minh retry đúng số lần**. Có thể do request đầu đã thành công, test dùng fixture cũ hoặc handler vô tình retry vô hạn.

Thiết kế **fault injection có kiểm soát**:

- Dùng một test-only bean/adapter `InvoiceProcessingGate` được gọi **trước DB mutation**, với map `eventId → số lần cần fail`.
- Chỉ event ID của test bị fail. Không dùng global boolean có thể làm hỏng các test khác đang chạy.
- Với event cụ thể, fail hai lần bằng `TransientProjectionException` (runtime), lần thứ ba cho qua.
- Dùng thread-safe `ConcurrentHashMap<UUID, AtomicInteger>` vì listener chạy trong Kafka container thread.
- Sau khi handler ghi projection, kiểm counter attempts = 3 và `applied_count = 1`.
- Xóa fault injection state ở `@AfterEach`, bảo đảm không ảnh hưởng event mới.

Pseudo-API của gate:

~~~java
interface InvoiceProcessingGate {
    void beforeApply(UUID eventId);
}

class TransientProjectionException extends RuntimeException {
    TransientProjectionException(String message) {
        super(message);
    }
}

// Test-only gate: setFailures(eventId, 2)
// beforeApply(eventId) lần 1, 2 -> throw TransientProjectionException
// trước DB mutation; lần 3 -> return normally.
~~~

Có thể tiêm gate bằng constructor vào `InvoiceProjectionHandler` và cung cấp NOOP bean ở production. Test tự kiểm rằng handler được gọi và exception thực sự phát ra; không mock Kafka listener hay repository trong nhóm này.

### Retry exhausted

Cấu hình `FixedBackOff(200L, 2L)` sẽ cho phép một lần đầu và hai lần retry trong trường hợp được phân loại retryable. Nếu gate tiếp tục throw ở tất cả attempts:

1. DLT phải nhận event gốc của fixture.
2. Không có processed marker/projection thành công.
3. Instrumentation ghi nhận số attempts theo policy.
4. Consumer có thể xử lý record hợp lệ tiếp theo sau recovery.
5. Nếu DLT publish fail, test không được tự coi record đã được xử lý thành công.

Số attempts chính xác có thể chịu ảnh hưởng của rebalance/restart/container restart và cách framework khởi tạo delivery attempt; test cần tạo điều kiện ổn định, đo tại ranh giới handler thay vì suy đoán từ số message trên broker.

## 21. Consumer redelivery, replay và kiểm chứng idempotency

Gửi **cùng eventId** hai lần qua Kafka thật:

~~~java
@Test
void duplicateEventDoesNotApplyBusinessEffectTwice()
        throws Exception {
    UUID invoiceId = UUID.randomUUID();
    UUID eventId = UUID.randomUUID();

    InvoiceIssuedEvent event = new InvoiceIssuedEvent(
            eventId, "invoice.issued", 1,
            invoiceId, "tenant-a",
            new BigDecimal("10.00"), Instant.now());

    String json = mapper.writeValueAsString(event);

    kafkaTemplate.send(
        "invoices.events.it", invoiceId.toString(), json)
        .get(10, TimeUnit.SECONDS);

    await().atMost(Duration.ofSeconds(15))
        .untilAsserted(() -> assertThat(
            jdbc.queryForObject("""
                SELECT applied_count FROM invoice_projection
                WHERE invoice_id = ?
                """, Integer.class, invoiceId)).isEqualTo(1));

    kafkaTemplate.send(
        "invoices.events.it", invoiceId.toString(), json)
        .get(10, TimeUnit.SECONDS);

    // Phải có tín hiệu test-only chứng minh lần giao thứ hai đã
    // được consumer quan sát, trước khi kết luận dedupe đúng.
    // Có thể dùng attempt probe hoặc controlled restart/replay.

    // Sau tín hiệu đó:
    assertThat(jdbc.queryForObject("""
        SELECT applied_count FROM invoice_projection
        WHERE invoice_id = ?
        """, Integer.class, invoiceId)).isEqualTo(1);
}
~~~

**Cảnh báo false positive:** Nếu chỉ assert `applied_count == 1` ngay sau lần gửi thứ hai, test có thể kết thúc **trước khi consumer nhận record thứ hai**. Phải có một barrier/attempt probe/offset observation chứng minh duplicate branch đã chạy. Producer future thành công chỉ chứng minh broker ack, không chứng minh consumer đã xử lý lần thứ hai.

### EventId và business operation ID

Nếu producer tạo **eventId mới** khi retry cùng một business command, dedupe theo eventId sẽ không chặn duplicate command. Lúc đó cần thêm idempotency key của command (ví dụ invoice issuance request ID) hoặc uniqueness constraint nghiệp vụ. Test phải phân biệt **replay cùng event** với **hai event khác nhau có cùng ý nghĩa nghiệp vụ**.

## 22. Không để DLT trở thành vòng lặp vô hạn

Một anti-pattern:

~~~text
Main → DLT → consumer DLT tự publish lại Main
  ↑                          |
  └──────────── forever ─────┘
~~~

Nếu không có kiểm tra điều kiện, cùng một poison message có thể đi qua chu trình vô hạn và tạo retry storm.

Quy trình redrive an toàn:

1. **Phát hiện:** alert theo DLT rate, oldest age, số tenant/aggregate bị ảnh hưởng.
2. **Phân loại:** malformed JSON, version mới, lỗi credential, thiếu dữ liệu tham chiếu, code bug.
3. **Quyết định:** discard có audit theo policy, backfill dữ liệu, sửa producer/consumer, hoặc redrive sau khi nguyên nhân đã được khắc phục.
4. **Bảo toàn identity:** giữ `eventId`, `invoiceId`, key, tenant và source metadata; thêm redrive ID/attempt header được kiểm soát.
5. **Giới hạn:** batch size, rate, max redrive attempts, feature flag và manual approval cho dữ liệu nhạy cảm.
6. **Chọn đích:** topic chính, một recovery topic hay consumer specialized theo nhu cầu ordering và offset.
7. **Theo dõi:** xác nhận projection/business effect và processed marker sau redrive.
8. **Đóng vòng:** ghi kết quả vào audit ticket; không xóa nguồn bằng chứng trước khi policy retention cho phép.

Một message invalid theo schema mà chưa sửa producer hoặc consumer **sẽ vẫn invalid sau redrive**. DLT không thay thế kế hoạch schema evolution.

## 23. RabbitMQ: cùng nguyên tắc nhưng ack/routing khác Kafka

Với RabbitMQ, có thể dùng:

- Exchange và routing key đưa message tới queue.
- Consumer manual ack/nack.
- DLX (dead-letter exchange) và DLQ (dead-letter queue).
- Retry bằng TTL + dead-letter routing hoặc delayed message plugin/policy tùy hệ thống.

~~~mermaid
flowchart LR
    P["Publisher"] --> E["Main exchange"]
    E --> Q["Main queue"]
    Q --> C["Consumer"]
    C -->|Ack thành công| OK["Business effect"]
    C -->|Nack/reject, dead-letter| DLX["DLX"]
    DLX --> D["DLQ"]
    D -->|Redrive có kiểm soát| E
~~~

| Rủi ro | Kafka | RabbitMQ |
| --- | --- | --- |
| Retry policy | Error handler, seek/backoff, retry topics | Requeue, retry queue/TTL/delayed routing |
| Progress | Offset của consumer group | Ack/nack của delivery |
| Dead-letter | DLT theo convention/topic producer | DLX/DLQ qua policy/binding |
| Poison loop | Main/retry topic chạy lại vô hạn | Requeue/DLX loop vô hạn |
| Thứ tự | Trong Kafka partition | Queue ordering chịu ảnh hưởng concurrency/requeue |
| Cần test | Topic, partition, offset, DLT | Binding, routing, ack/nack, TTL, DLQ |

Không dùng `basicNack(requeue=true)` vô hạn để xử lý permanent JSON lỗi. Với AMQP, cần cấu hình dead-letter routing phù hợp, lưu redelivery count và có tiêu chí ngừng. Integration test sử dụng RabbitMQ Testcontainers khi production thực sự dùng RabbitMQ; không suy hành vi của nó từ Kafka example.

## 24. Quan sát, metrics và bảo mật cho retry/DLT

Trong production, broker vẫn chạy nhưng một lượng lớn event có thể bị cách ly âm thầm nếu thiếu metrics/alert.

Các tín hiệu nên theo dõi:

- `consumer_attempts` / retry count theo nhóm lỗi có cardinality thấp.
- DLT arrival rate, DLT backlog/oldest record age.
- Consumer group lag, max poll interval/rebalances.
- Số transient failures hồi phục sau retry so với retry exhausted.
- Thời gian từ `occurredAt` đến business projection commit.
- Số duplicate eventId được bỏ qua.
- Tỷ lệ schema/validation failure theo `schemaVersion` hoặc event type đã whitelist.
- Thất bại khi chính DLT producer không publish được.
- External API timeout/rate limiting khi consumer gọi dependency.

Không dùng `eventId`, `invoiceId`, email hoặc raw exception message làm **metrics labels**, vì cardinality cao và nguy cơ lộ dữ liệu. Những ID này có thể nằm ở structured logs/traces với phân quyền, retention và redaction thích hợp.

### DLT là dữ liệu nhạy cảm

Message DLT có thể chứa nguyên payload, exception class, request headers và metadata producer. Phải áp dụng ACL, encryption, retention, masking, auditing và quyền redrive. Không ghi token/secret vào Kafka headers; không công khai DLT dashboard cho mọi user.

## 25. Các tình huống dễ làm test xanh giả

| Anti-pattern | Vì sao sai | Cách kiểm đúng |
| --- | --- | --- |
| Mock `KafkaTemplate.send` rồi gọi là integration | Không kiểm broker/topic/serializer | Kafka Testcontainers + observer consumer |
| Gọi trực tiếp `listener.consume(json)` | Bỏ qua container/deserializer/offset/DLT | Publish record vào Kafka thật |
| `Thread.sleep(1000)` trước assertion | Flaky, phụ thuộc tốc độ máy | Awaitility/bounded poll theo DB/DLT state |
| Assert DLT chỉ có 1 record toàn topic | Topic có dữ liệu cũ/test khác | Lọc key/event ID/test namespace |
| Assert DB count sau lần gửi duplicate nhưng chưa đợi delivery thứ hai | False positive do async | Attempt probe/barrier hoặc offset observation |
| Test có `@Transactional` rồi seed parent row | Consumer thread khác không thấy uncommitted row | Commit fixture trước khi publish |
| Dùng cùng group cho observer và listener | Tranh partition, làm listener không nhận record | Group observer riêng |
| Dùng same topic/group cho nhiều test parallel | Lẫn offsets, rebalance | Topic/group namespace, tắt parallel hoặc cô lập broker |
| Retry mọi exception vô hạn | Poison block partition và gây DLT backlog | Classifier + finite attempts |
| Thử DLT bằng malformed JSON nhưng listener nhận typed value lỗi trước method | Không test handler ở đúng vị trí | `ErrorHandlingDeserializer` + raw payload test |
| DLT serializer không xử lý raw bytes | Recovery fail dù handler config đúng | Producer/serializer DLT theo kiểu value thực |
| Ack offset trước DB commit | Mất hiệu ứng khi crash | Commit DB trước progress, idempotency |
| DLT publish fail mà vẫn commit offset | Lost event | Test recovery error path |
| Redrive đổi eventId | Dedupe không còn bảo vệ | Giữ identity, thêm metadata redrive riêng |

## 26. Ma trận integration test tối thiểu

| Fixture | Kỳ vọng retry | Kỳ vọng DLT | Kỳ vọng DB |
| --- | --- | --- | --- |
| Valid invoice v1 | Không | Không | Một projection + marker |
| Same eventId gửi lại | Không cần xử lý business lại | Không | `applied_count=1` |
| JSON malformed | Không retry theo policy | Một record, giữ raw body | Không ghi projection |
| Unsupported schemaVersion | Không retry | DLT với metadata version | Không ghi projection |
| Amount âm/tenant trống | Không retry | DLT/quarantine | Không ghi marker |
| DB connection fail 1 attempt rồi hồi phục | Retry ngắn | Không | Một lần business effect |
| DB fail liên tục đến hết budget | Finite attempts | DLT | Không marker bị ghi nửa chừng |
| DLT broker/publisher fail | Recovery phải báo lỗi | Không thể giả vờ thành công | Không bỏ mất event |
| HTTP downstream `503` rồi `200` | Retry theo policy | Không nếu hồi phục | Không trùng external action |
| Timeout sau external side effect | Không retry mù | Theo reconciliation policy | Idempotency key bảo vệ |
| Consumer restart sau DB commit/offset chưa commit | Redelivery có thể xảy ra | Không cần nếu dedupe | Một hiệu ứng |
| Two events same invoice, version 1 rồi 2 | Theo ordering policy | Không nếu hợp lệ | Projection version mới nhất |
| Event producer mới, consumer cũ | Theo compatibility policy | DLT nếu không hỗ trợ | Không deserialize nhầm |
| Cross-tenant/wrong key | Permanent/security rejection | Quarantine | Không lộ hoặc trộn dữ liệu |
| Replay từ DLT sau khi sửa lỗi | Không lặp vô hạn | Audit redrive | Hiệu ứng đúng một lần |

Nên chia nhóm kiểm thử theo ranh giới (serializer, producer/broker, consumer/DB, retry/DLT, full journey) để mỗi lỗi có nguyên nhân rõ ràng. Những test có chi phí broker/container lớn có thể gom ở một suite riêng, nhưng không làm mất những failure modes có rủi ro cao.

## 27. Bài thực hành

**Bối cảnh:** Billing Service phát `InvoiceIssuedEvent` vào Kafka. Reporting Service tiêu thụ, lưu `invoice_projection` và `processed_invoice_events` trong PostgreSQL. Hệ thống cần retry lỗi DB tạm thời và chuyển message không hợp lệ hoặc retry exhausted sang DLT.

Thực hiện:

1. Định nghĩa event contract theo mục 7 và migration PostgreSQL theo mục 8.
2. Cấu hình topic chính `invoices.events.it` và DLT `invoices.events.it.DLT`, cùng partition count.
3. Implement listener dùng `StringDeserializer`, parse JSON trong listener và throw `PermanentMessageException` cho malformed/invalid event.
4. Implement handler `@Transactional` ghi processed marker + projection atomically, duplicate eventId phải không tăng `applied_count`.
5. Cấu hình `DefaultErrorHandler` với finite backoff/retries, classifier non-retryable và `DeadLetterPublishingRecoverer` route DLT tường minh.
6. Dùng Kafka và PostgreSQL Testcontainers; gửi event thật bằng `KafkaTemplate`.
7. Viết test happy path, dùng Awaitility đợi projection, kiểm tenant/amount/marker.
8. Viết DLT observer group riêng, gửi raw malformed JSON, assert key/value DLT và không có business side effect.
9. Thiết kế test-only fault gate theo eventId, fail hai lần rồi thành công; assert attempts và projection chỉ áp dụng một lần.
10. Cho fault gate fail đến hết retry budget; assert DLT có event và không có marker/projection nửa chừng.
11. Gửi duplicate eventId, dùng probe xác nhận lần giao thứ hai đã được thấy, rồi assert idempotent effect.
12. Thử schemaVersion chưa hỗ trợ, key mismatch, tenant ID rỗng và event type lạ; mỗi trường hợp phải được phân loại đúng.
13. Nếu dùng `@RetryableTopic` thay blocking retry, kiểm ordering khi hai record cùng invoice đi qua topic khác nhau.
14. Mô tả quy trình redrive từ DLT sau khi sửa dữ liệu/code; giữ eventId và giới hạn max redrive attempts.
15. Chạy suite nhiều lần với topic/group/ID test cô lập, cleanup database và giới hạn thời gian đợi.

**Tiêu chí hoàn thành:** Test chứng minh record đã đi qua **broker thật**, retry tạm thời có hạn mức, permanent message vào đúng DLT, DLT record giữ identity/payload cần phục hồi và **database không ghi trạng thái thành công sai**. Duplicate delivery không tạo duplicate effect; failure recovery được quan sát chứ không bị bỏ qua.

## 28. Checklist trước khi review

| Câu hỏi | Bằng chứng mong đợi |
| --- | --- |
| Có phân biệt transient và permanent errors? | Bảng classifier + test từng loại |
| Retry budget có rõ số attempts/backoff/deadline? | Config và attempt probe |
| Có tránh retry poison message vô hạn? | Invalid JSON/version → DLT |
| Lỗi xảy ra trước hay trong listener? | String parsing hoặc ErrorHandlingDeserializer đúng cấu hình |
| DLT topic có tồn tại, đúng partition/serializer? | NewTopic + observer test |
| DLT publish fail có được xử lý? | Không commit progress giả khi recovery fail |
| Có giữ raw payload, key và metadata cần điều tra? | DLT consumer assertion |
| Có chống duplicate hiệu ứng nghiệp vụ? | Processed marker và idempotent DB transaction |
| Có kiểm crash window DB commit trước offset? | Redelivery/replay test |
| Có phân biệt DB transaction và Kafka ack? | Assert cả data state và offset/retry policy |
| Có kiểm external HTTP idempotency khi dùng? | Idempotency key + WireMock |
| Non-blocking retry có làm mất ordering? | Same-key version/order test |
| Có quy trình redrive không lặp vô hạn? | Audit, approval, limit, preserve event ID |
| Có alert/metrics DLT/lag/retry? | Observability contract và vận hành |
| Có tránh rò dữ liệu trong DLT/log? | ACL, retention, redaction |
| Có Kafka/PostgreSQL thật trong integration test? | Testcontainers + Spring TestContext |
| Test async dùng bounded wait? | Awaitility/consumer.poll với deadline |
| Fixture và consumer group có cô lập? | UUID, group observer riêng, cleanup |
| Có tách thử nghiệm retry/DLT với happy path? | Những test có mục tiêu rõ |
| Có biết test chưa chứng minh điều gì? | Không suy ra exactly-once ngoài DB/Kafka scope |

**Ghi nhớ:** Retry bảo vệ trước **lỗi có thể hồi phục**; DLT bảo vệ trước **message không thể xử lý theo chính sách hiện tại**; idempotency bảo vệ trước **message được giao lại**. Kiểm thử tích hợp phải quan sát đúng ranh giới: broker đã nhận gì, listener đã thử bao nhiêu lần, database có commit hay rollback, DLT lưu gì và liệu có thể phục hồi mà không tạo thêm tác dụng phụ sai.
