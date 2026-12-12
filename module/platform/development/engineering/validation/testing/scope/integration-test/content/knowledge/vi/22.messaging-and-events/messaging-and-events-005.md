# Acknowledgment, commit offset và thời điểm được xem là hoàn thành

## 1. Vì sao “đã nhận message” chưa có nghĩa “đã xử lý xong”?

Giả sử `OrderService` ghi đơn hàng vào PostgreSQL rồi phát sự kiện `OrderCreated` tới Kafka. Một consumer nhận event để tạo read model `order_projection`, gửi email hoặc cập nhật tồn kho. Trong log có thể thấy:

```text
Producer: "message sent successfully"
Consumer: "received event evt-42"
Consumer: "acknowledged evt-42"
API:      "order processing completed"
```

Bốn câu này **không nhất thiết** đang nói cùng một sự kiện kỹ thuật. Producer có thể mới nhận acknowledgment từ Kafka broker; consumer có thể mới poll record vào memory; consumer `acknowledge()` có thể mới yêu cầu container commit offset; PostgreSQL có thể chưa commit dữ liệu; email provider có thể nhận request nhưng chưa gửi thư thành công. Nếu nhóm không định nghĩa **điểm hoàn thành**, test rất dễ xanh dù dữ liệu thất lạc hoặc side effect bị lặp.

Trong chương **Messaging và sự kiện** thuộc module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, chúng ta thiết kế integration test để xác minh tương tác thật giữa **API, service, database, messaging và phụ thuộc bên ngoài**, sử dụng **JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu**. Bài này tập trung vào ba khái niệm hay bị lẫn:

1. **Acknowledgment (ACK):** tín hiệu thừa nhận tại một tầng xác định — producer, broker, consumer framework, application hoặc client.
2. **Commit offset:** consumer group lưu tiến độ đọc một Kafka partition; đây là **cursor**, không phải biên bản rằng mọi side effect đã thành công.
3. **Completion boundary:** điều kiện quan sát được để nghiệp vụ coi một thao tác đã hoàn thành, ví dụ database đã commit, event đã được publish, projection đã cập nhật hoặc người dùng đã nhận thông báo.

**Nguyên tắc:** trước khi viết assertion `completed=true`, phải hỏi “**tầng nào đã hoàn thành, bằng chứng nằm ở đâu và nếu process chết ngay sau đó thì điều gì được phát lại?**”

### Kết quả học tập

Sau bài này, bạn có thể:

- Phân biệt producer acknowledgment, consumer acknowledgment, Kafka offset commit, broker delivery và business completion.
- Giải thích offset `N`, committed offset `N+1`, consumer group, partition và vị trí đọc lại sau crash.
- Nhận diện cửa sổ lỗi khi **commit offset trước xử lý** hoặc **xử lý xong trước commit offset**.
- Cấu hình và kiểm tra Spring Kafka `AckMode.RECORD`, `BATCH`, `MANUAL` và `MANUAL_IMMEDIATE` phù hợp.
- Thiết kế consumer dùng PostgreSQL transaction và idempotent inbox/deduplication trước khi acknowledge.
- Phân biệt at-most-once, at-least-once và Kafka exactly-once semantics; không nhầm Kafka transaction với DB distributed transaction.
- Kiểm thử retry, DLT, poison message, partition rebalance, concurrency, backpressure và shutdown.
- Dùng Kafka + PostgreSQL Testcontainers/JUnit kiểm chứng producer ACK, DB commit và consumer group offset bằng các probes độc lập.
- Xây một ma trận sự cố/CI để biết **message nào được xem là hoàn tất** và khi nào cần replay.

## 2. Các tầng có thể gửi hoặc nhận một ACK

```mermaid
sequenceDiagram
    participant A as Order API
    participant P as Kafka Producer
    participant K as Kafka Broker
    participant C as Kafka Consumer
    participant D as PostgreSQL
    participant N as Notification Service
    A->>P: send OrderCreated(E)
    P->>K: Produce(E)
    K-->>P: Produce ACK (theo acks config)
    P-->>A: send future completed
    C->>K: poll partition offset 41
    K-->>C: record E, offset 41
    C->>D: BEGIN + apply E
    D-->>C: COMMIT projection/inbox
    C->>K: commit offset 42
    K-->>C: Offset commit confirmation
    C->>N: Optional downstream action
    N-->>C: Provider-specific response
```

Các mốc trong sơ đồ có ý nghĩa riêng:

| Mốc | Bằng chứng có thể có | **Không** tự chứng minh |
|---|---|---|
| API nhận `202 Accepted` | Request được chấp nhận để xử lý sau | Message đã nằm trên Kafka hoặc nghiệp vụ hoàn thành |
| Producer `send()` được gọi | Ứng dụng đã yêu cầu publish | Broker đã nhận; future có thể fail |
| Producer future thành công | Broker ACK theo cấu hình producer/topic | Consumer đã poll hoặc DB projection đã cập nhật |
| Consumer `poll()` trả record | Client nhận dữ liệu từ broker vào process | Listener đã xử lý an toàn |
| Listener xử lý xong | Method return hoặc future hoàn tất theo contract | DB đã commit nếu transaction chưa kết thúc |
| DB transaction commit | Row/inbox/projection durable trên DB theo cấu hình | Kafka group offset đã commit |
| `Acknowledgment.acknowledge()` | Listener báo container có thể xử lý ACK | Broker chắc chắn đã ghi offset trong mọi AckMode |
| Offset commit được xác nhận | Kafka group cursor đã tiến | Email được gửi; tất cả business side effects thành công |
| Event vào DLT | Failure được cách ly để xử lý tiếp | Business operation đã thành công |
| Client nhận notification | Message đã đến client theo transport | Người dùng đọc/hiểu; consumer replay được bảo đảm |

Đừng dùng một log `processed` chung cho tất cả tầng. Gắn tên rõ hơn: `producer_ack_received`, `db_commit_done`, `consumer_offset_committed`, `event_sent_to_dlt`, `client_delivery_observed`.

## 3. Kafka offset: vị trí record khác vị trí bắt đầu đọc tiếp

Một Kafka topic được chia thành các **partitions**. Mỗi record trong một partition có offset không âm do log gán; offset chỉ có ý nghĩa **trong partition ấy**, không là số thứ tự toàn topic.

Giả sử partition `orders-0` có:

```text
Partition orders-0
record E1   offset=40
record E2   offset=41
record E3   offset=42
record E4   offset=43

Consumer processed through offset 41
Group committed position = 42
Next position after restart = offset 42
```

**Committed offset thường là vị trí của record kế tiếp cần đọc**, không phải offset cuối đã xử lý. Vì vậy nếu một consumer xử lý thành công record offset 41, commit position `42` có thể biểu thị đã hoàn tất đến hết record 41 theo giao thức của group.

### 3.1. Offset và key không phải cùng định danh

- `topic` + `partition` + `offset` định vị một record trong log Kafka.
- `key` giúp chọn partition/ordering theo cách producer partitioner quyết định.
- `eventId` nhận diện **sự kiện nghiệp vụ**; cùng eventId có thể được publish lại ở offset mới.
- `requestId` liên kết với một yêu cầu; có thể có nhiều events trong cùng request.
- `consumer group ID` định danh nhóm subscribers chia partitions, không phải business user.

Để deduplicate nghiệp vụ, không chỉ lưu offset. Một event có thể xuất hiện lại ở **offset khác** sau republish, migration hoặc retry từ DLT. Dùng business eventId hợp lệ và schema/version policy.

### 3.2. Kafka lưu offset ở đâu?

Khi dùng group management, Kafka lưu committed offsets của consumer groups trong hệ thống quản lý offset của broker. Client có thể query qua `AdminClient.listConsumerGroupOffsets(...)` hoặc đọc thông qua consumer group APIs. Đây là **broker state**, không nằm tự động trong PostgreSQL của ứng dụng.

Một `SELECT COUNT(*) FROM order_projection` không chứng minh offset commit, và group offset đã tiến không chứng minh projection đúng.

### 3.3. `auto.offset.reset` không phải “reset từ đầu mỗi lần chạy”

`earliest`/`latest` điều khiển consumer sẽ bắt đầu ở đâu khi **không có committed offset hợp lệ** hoặc tình huống offset ngoài vùng retention theo policy. Nếu group đã có committed offset, đổi `auto.offset.reset=earliest` không bắt buộc nhóm quay về record đầu tiên.

Trong test, dùng một **group ID riêng** và topic/partition fixture được cô lập để kết luận có thể tái hiện. Đừng tái sử dụng group ID giữa các CI jobs rồi cho rằng cấu hình `earliest` làm suite sạch.

## 4. Acknowledgment của Kafka producer khác commit offset của consumer

Khi producer gọi:

```java
CompletableFuture<SendResult<String, String>> result =
    kafkaTemplate.send("order-events", "order-42", json);

SendResult<String, String> ack =
    result.get(10, TimeUnit.SECONDS);

RecordMetadata metadata =
    ack.getRecordMetadata();

assertThat(metadata.topic()).isEqualTo("order-events");
assertThat(metadata.partition()).isGreaterThanOrEqualTo(0);
assertThat(metadata.offset()).isGreaterThanOrEqualTo(0L);
```

Đây là **ví dụ về producer-side acknowledgment**. Future hoàn tất theo Kafka producer configuration; nó không đợi consumer group xử lý record.

### 4.1. Cấu hình `acks`

| Producer `acks` | Ý nghĩa rút gọn | Điều cần hiểu |
|---|---|---|
| `0` | Không đợi acknowledgment từ broker | Gửi thành công ở API không bảo đảm broker đã nhận |
| `1` | Đợi leader nhận/ghi theo semantics của leader | Có cửa sổ mất dữ liệu nếu leader fail trước replication phù hợp |
| `all` / `-1` | Đợi các in-sync replicas cần thiết theo broker/topic config | Mạnh hơn nhưng phụ thuộc `min.insync.replicas`, replication và failure model |

Khi cần durability, xem xét `enable.idempotence=true`, `acks=all`, replication factor và `min.insync.replicas` được cấu hình nhất quán. **ACK của producer không tự biến một consumer handler thành exactly-once và không bảo đảm external side effects.**

### 4.2. Ví dụ ba điểm khác nhau

```text
T0  Producer send() called
T1  Broker acks record (producer future completes)
T2  Consumer polls record
T3  Consumer DB transaction commits
T4  Consumer group offset commit succeeds
T5  Email provider accepts send request
```

Nếu business tuyên bố “order created” tại `T3`, không được đợi `T5` để nhận HTTP success trừ khi contract yêu cầu. Nếu business tuyên bố “email delivered”, ACK ở `T1`, `T3` hay provider HTTP 202 chưa đủ: cần provider delivery status hoặc callback tương ứng.

## 5. Ba chiến lược delivery: đánh đổi ở cửa sổ crash

### 5.1. Commit offset **trước** xử lý: có nguy cơ mất xử lý

```text
Poll record E @ offset 41
Commit group offset 42
Crash BEFORE business DB update
Restart reads from 42
E is skipped for this group
```

Đây là **at-most-once–like behavior** ở tầng xử lý: giảm nguy cơ chạy lại, nhưng một record có thể không được áp dụng. Chỉ phù hợp khi mất một số message được business chấp nhận hoặc có cơ chế phục hồi khác.

### 5.2. Xử lý **trước** commit offset: có nguy cơ lặp

```text
Poll record E @ offset 41
BEGIN DB transaction
Insert projection + processed_event
COMMIT DB successful
Crash BEFORE commit Kafka offset 42
Restart reads record @ offset 41 again
Handler attempts E again
```

Đây là **at-least-once processing** điển hình: replay là trạng thái bình thường sau crash. Vì vậy consumer phải **idempotent** hoặc có cơ chế chống side effect trùng.

### 5.3. “Exactly-once” cần xác định ranh giới

Kafka hỗ trợ idempotent producer và transactional processing để đạt exactly-once semantics cho **Kafka-to-Kafka read-process-write** khi cấu hình đúng. Tuy nhiên:

- Kafka transaction có thể atomically publish output Kafka records và commit **input offsets** trong cùng Kafka transaction.
- Nó **không** tự đưa PostgreSQL transaction, email, HTTP API đối tác hoặc Redis vào cùng atomic commit.
- Database cũng có transaction riêng; không có phép màu chỉ vì ứng dụng dùng `@Transactional`.
- Với external effects, cần thiết kế outbox, inbox/dedupe, saga/compensation hoặc một cơ chế distributed transaction được hỗ trợ rõ ràng.

Một tiêu chí thực tế: **“effectively once” ở domain** nếu cùng `eventId` được replay nhiều lần nhưng database/business effect chỉ thay đổi một lần.

### So sánh nhanh

| Thứ tự/chiến lược | Nguy cơ | Cách quan sát |
|---|---|---|
| Offset commit → DB work | Mất effect khi crash | Offset tiến nhưng DB không có effect |
| DB commit → offset commit | Duplicate delivery khi crash | Record replay, DB dedup ngăn effect trùng |
| Kafka transaction input+output | Atomic Kafka output và offset khi cấu hình đúng | `read_committed` consumer không thấy aborted output |
| DB transaction + dedup inbox | Business effect một lần trên DB | Unique eventId + projection được cập nhật một lần |
| Outbox + Kafka relay | DB row và outbox atomic, publish eventually | Row/outbox cùng commit, relay retry/idempotent |

## 6. Spring Kafka: container commit policy và listener acknowledgment

Spring Kafka `@KafkaListener` thường chạy trong listener container, nơi KafkaConsumer polling và offset commit được điều phối. Điều quan trọng là **cấu hình thực tế của container**, không chỉ sự tồn tại của method.

### 6.1. Các `AckMode` thường gặp

| AckMode | Ý nghĩa gần đúng | Khi nào phù hợp |
|---|---|---|
| `RECORD` | Container commit sau từng record được listener xử lý thành công, theo config | Xử lý tuần tự cần commit granularity theo record |
| `BATCH` | Commit sau các records của một poll được xử lý theo batch/container semantics | Nâng throughput, chấp nhận reprocessing nhiều records hơn khi crash |
| `TIME`/`COUNT`/`COUNT_TIME` | Commit khi đạt điều kiện thời gian/số record sau processing | Tuning throughput/latency; phải hiểu cửa sổ replay |
| `MANUAL` | Listener gọi `acknowledge()`; container xử lý commit khi đủ điều kiện của poll/batch | Chủ động báo hoàn tất nhưng không yêu cầu immediate commit |
| `MANUAL_IMMEDIATE` | Container cố commit ngay khi acknowledge trên consumer thread theo cấu hình | Cần rõ điểm ack; vẫn phải xem async/sync commit confirmation |

Từ Spring Kafka 2.3 trở đi, container thường đặt `enable.auto.commit=false` nếu không được cấu hình khác, vì container quản lý offsets. **Không áp quy tắc của raw KafkaConsumer `enable.auto.commit=true` lên Spring Kafka khi chưa đọc effective config.**

### 6.2. Manual acknowledgment không đồng nghĩa DB commit

Trong listener:

```java
@KafkaListener(
    id = "orderProjectionListener",
    topics = "order-created",
    groupId = "order-projection"
)
public void onMessage(
        ConsumerRecord<String, String> record,
        Acknowledgment acknowledgment) {

    projectionService.apply(record.value());  // DB transaction
    acknowledgment.acknowledge();              // Offset policy
}
```

Nếu `projectionService.apply(...)` là bean method thực sự chạy `@Transactional` và đã **return sau commit**, mới có ý nghĩa đặt acknowledgment phía sau. Nếu chỉ gọi `repository.save(...)` trong một transaction chưa commit, hoặc service bắt lỗi rồi trả success, thứ tự ở source code chưa chứng minh độ bền của dữ liệu.

Với `MANUAL`, `acknowledge()` có thể đánh dấu record để commit sau theo container; với `MANUAL_IMMEDIATE` trên đúng consumer thread, container có thể thực hiện commit ngay hơn. Nếu dùng async commit, dấu mốc listener gọi ack và **broker xác nhận commit** vẫn khác nhau. Khi test chính xác committed offset, hãy query broker group state sau khi commit thực sự xảy ra.

### 6.3. Manual ACK cần container factory

```java
@Bean
ConcurrentKafkaListenerContainerFactory<String, String>
orderListenerFactory(
        ConsumerFactory<String, String> consumerFactory) {

    var factory =
        new ConcurrentKafkaListenerContainerFactory<String, String>();

    factory.setConsumerFactory(consumerFactory);
    factory.getContainerProperties().setAckMode(
        ContainerProperties.AckMode.MANUAL_IMMEDIATE
    );
    return factory;
}
```

Listener chọn `containerFactory="orderListenerFactory"` nếu dự án dùng factory riêng. Imports và các serializer/deserializer, error handler, concurrency, commit sync/async và Kafka config được khai báo ở ứng dụng thực. Nếu chỉ thêm `Acknowledgment` parameter nhưng factory vẫn dùng AckMode không hỗ trợ manual, test có thể fail runtime hoặc không có semantics mong đợi.

### 6.4. Không đồng thời quản lý commit hai nơi thiếu kiểm soát

Đừng để raw client auto commit chạy riêng trong khi code lại giả định Spring container manual ack là nguồn commit duy nhất. Cần kiểm tra effective `enable.auto.commit`, listener factory, error handler, transaction manager và listener return type. Một cấu hình duy nhất có trách nhiệm xác định progress sẽ dễ test và vận hành hơn.

## 7. Thời điểm listener hoàn thành có thể khác thời điểm business hoàn thành

### 7.1. Listener đồng bộ

Với code đồng bộ:

```java
public void consume(Event event, Acknowledgment ack) {
    projectionService.applyAndCommit(event);
    ack.acknowledge();
}
```

Đường này đúng **chỉ nếu** `applyAndCommit` thật sự kết thúc DB transaction trước khi return, và mọi side effects quan trọng nằm trong contract đó. Một callback gửi email async được kick off rồi trả ngay **chưa chứng minh email hoàn thành**.

### 7.2. Listener bất đồng bộ

Phản ví dụ:

```java
public void consume(Event event, Acknowledgment ack) {
    CompletableFuture.runAsync(() -> apply(event));
    ack.acknowledge(); // Nguy hiểm: work chưa hoàn tất.
}
```

Nếu process crash sau ack nhưng trước khi task async ghi DB, message có thể bị skip khi restart. Với Spring Kafka hỗ trợ async listener return types/async acknowledgment theo version, cần dùng đúng contract của framework, quản lý thứ tự offset và chờ result thực trước khi commit.

**Không gọi `acknowledge()` từ thread tùy ý** khi không hiểu consumer thread, pending acknowledgments, `asyncAcks` và gap handling. Kafka commit/rebalance có semantics riêng cho từng partition, không phải chỉ là một boolean cho mỗi message.

### 7.3. Batch listener và partial success

Nếu một poll nhận offsets 40, 41, 42 và xử lý 40/41 thành công nhưng 42 lỗi, không được commit “đã xong đến 43” nếu 42 chưa được giải quyết. Partial acknowledgment, nack hoặc error handler có semantics khác giữa listener record/batch và phiên bản Spring Kafka. Hãy thiết kế test với các record cụ thể, xác nhận offset được phép tiến tới đâu và điều gì sẽ được replay.

## 8. Idempotent consumer: bảo vệ DB trước duplicate delivery

Giả sử event `OrderCreated` có `eventId` dạng UUID. Chỉ rely vào Kafka offset để chống trùng chưa đủ: cùng business event có thể xuất hiện ở offset khác hoặc qua DLT replay. Một inbox/dedupe table trong PostgreSQL giúp bảo vệ.

### 8.1. Schema giả định

```sql
CREATE TABLE processed_event (
    event_id UUID PRIMARY KEY,
    source_topic VARCHAR(200) NOT NULL,
    source_partition INTEGER NOT NULL,
    source_offset BIGINT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE order_projection (
    order_id UUID PRIMARY KEY,
    customer_id UUID NOT NULL,
    status VARCHAR(32) NOT NULL,
    event_version BIGINT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

Bảng `processed_event` ghi nhận business events đã được xử lý ở **database này**. Một unique `event_id` ngăn cùng event được áp dụng hai lần. `event_version` giúp bảo vệ projection khỏi một event cũ tới trễ (nếu contract có version theo aggregate).

### 8.2. Một DB transaction cho inbox + effect

```java
import java.util.UUID;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderProjectionService {

    private final JdbcTemplate jdbc;

    public OrderProjectionService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void apply(OrderCreated event, String topic,
                      int partition, long offset) {

        int claimed = jdbc.update(
            """
            INSERT INTO processed_event(
                event_id, source_topic,
                source_partition, source_offset
            ) VALUES (?, ?, ?, ?)
            ON CONFLICT (event_id) DO NOTHING
            """,
            event.eventId(), topic, partition, offset
        );

        if (claimed == 0) {
            // Business event này đã được xử lý ở DB.
            return;
        }

        jdbc.update(
            """
            INSERT INTO order_projection(
                order_id, customer_id, status, event_version
            ) VALUES (?, ?, ?, ?)
            ON CONFLICT (order_id) DO UPDATE SET
                status = EXCLUDED.status,
                event_version = EXCLUDED.event_version,
                updated_at = CURRENT_TIMESTAMP
            WHERE order_projection.event_version
                    < EXCLUDED.event_version
            """,
            event.orderId(), event.customerId(),
            event.status(), event.version()
        );
    }
}
```

Record domain giả định:

```java
public record OrderCreated(
    UUID eventId,
    UUID orderId,
    UUID customerId,
    String status,
    long version
) {}
```

**Tại sao một transaction quan trọng?** Nếu inbox marker commit trước projection update rồi update fail, retry sẽ thấy `event_id` đã xử lý và bỏ qua effect, gây mất dữ liệu. Khi cùng transaction: cả inbox + projection commit, hoặc cả hai rollback. Một test phải chủ động gây lỗi sau khi insert inbox để chứng minh rollback marker.

### 8.3. Ordering theo aggregate và duplicate không giống nhau

Một event cũ `version=1` đến sau `version=2` là **out-of-order event**. Điều kiện `WHERE existing.event_version < incoming.version` tránh viết lùi status. Nhưng một business policy có thể yêu cầu phát hiện missing intermediate version, không được bỏ qua; khi ấy cần event store/reconciliation riêng.

Khi duplicate eventId đã có, handler không được tạo external side effects lần nữa. Nếu gửi email ngoài DB transaction, một inbox row duy nhất **chưa đủ** để bảo đảm email chỉ gửi một lần nếu gửi trước/giữa các bước. Cần outbox cho side effect hoặc idempotency key của provider.

## 9. Listener mẫu: commit DB xong mới acknowledge

Mẫu Spring Kafka:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.kafka.support.Acknowledgment;
import org.springframework.stereotype.Component;

@Component
public class OrderProjectionListener {

    private final ObjectMapper json;
    private final OrderProjectionService service;

    public OrderProjectionListener(
            ObjectMapper json, OrderProjectionService service) {
        this.json = json;
        this.service = service;
    }

    @KafkaListener(
        id = "orderProjectionListener",
        topics = "order-created",
        groupId = "order-projection",
        containerFactory = "orderListenerFactory"
    )
    public void onRecord(
            ConsumerRecord<String, String> record,
            Acknowledgment acknowledgment) throws Exception {

        OrderCreated event = json.readValue(
            record.value(), OrderCreated.class
        );

        service.apply(
            event,
            record.topic(),
            record.partition(),
            record.offset()
        );

        // Chỉ sau khi service transaction return thành công.
        acknowledgment.acknowledge();
    }
}
```

**Các giả định:**

- Spring listener container thực dùng `MANUAL_IMMEDIATE` (hoặc policy manual đã được thống nhất).
- `OrderProjectionService` là Spring bean khác, gọi qua proxy `@Transactional` nên khi method return thành công, commit đã kết thúc theo transaction manager.
- Spring Boot data source và Flyway/Liquibase chạy migration tương ứng.
- `OrderCreated` JSON parse được; malformed JSON phải có error handler/DLT policy, không để poison pill retry mãi vô hạn.
- Topic/group và IDs được cấu hình rõ khi đưa vào production. Ở ví dụ topic cố định chỉ để dễ đọc; suite chạy song song cần topic/group riêng.
- Ack là tín hiệu cho container; nếu cần **bằng chứng broker commit**, dùng AdminClient query group offsets hoặc test restart với group ID đó.

### Nếu `apply(...)` ném lỗi thì sao?

Không đi đến `acknowledge()` trong listener. Container/error handler quyết định retry, seek, DLT, pause hoặc stop theo cấu hình. Bằng chứng đúng là **DB không partial commit** và record không bị bỏ qua ngoài failure policy — không phải “listener đã log exception”.

### Nếu listener bắt exception rồi return?

```java
try {
    service.apply(event, topic, partition, offset);
} catch (Exception ignored) {
    // Sai nếu vẫn acknowledge hoặc framework coi return là success.
}
acknowledgment.acknowledge();
```

Điều này biến business failure thành một ACK thành công. Nếu yêu cầu ghi lỗi vào DLT, phải thực hiện recovery path thực, verify DLT publish theo policy rồi mới để source offset tiến. Nếu cần tạm dừng partition, không được ack trước khi có quyết định recover rõ.

## 10. Failure matrix: crash ở đâu dẫn tới điều gì?

| Thời điểm crash/failure | PostgreSQL inbox/projection | Kafka group offset | Kết quả dự kiến |
|---|---|---|---|
| Trước poll | Chưa có effect | Không đổi | Record được poll lần sau |
| Sau poll, trước bắt đầu DB transaction | Chưa có | Không nên tiến | Replay cùng record |
| Trong DB transaction trước commit | Transaction rollback | Không nên tiến | Replay và xử lý lại |
| Sau DB commit, trước gọi ack | Effect đã bền | Chưa commit tương ứng | Replay; inbox dedupe |
| Sau gọi ack, trước broker xác nhận commit | Effect đã bền | Có thể đã hoặc chưa tiến | Replay có thể xảy ra; dedupe vẫn cần |
| Sau broker commit | Effect đã bền | Đã tiến | Group bình thường đi tiếp |
| Sau DLT publish thành công nhưng trước source commit | Business effect có thể chưa thành công | Source offset có thể chưa tiến | Có nguy cơ DLT duplicate, cần idempotency |
| Source committed nhưng DLT publish fail | Business effect chưa xử lý | Đã tiến (nếu config sai) | **Có thể mất đường recovery** |

Test phải cố tạo các failure windows có ý nghĩa, không nhất thiết chạy fault injection ở mọi PR. Với production reliability, ít nhất cần regression cho **DB rollback trước ACK** và **duplicate replay sau DB commit**.

### “Exactly one INSERT” chưa chứng minh không duplicate delivery

Khi inbox dedupe hoạt động, cùng event có thể được listener gọi hai lần nhưng projection vẫn một row. Đây là hành vi **mong muốn** ở at-least-once. Test nên có hai loại metrics:

- `delivery_count`/handler invocation có thể lớn hơn 1.
- `business_effect_count` phải đúng 1 theo idempotency contract.

Đừng fail chỉ vì listener nhận lại một record; hãy fail nếu effect bị lặp trái yêu cầu.

## 11. RabbitMQ consumer acknowledgment khác Kafka commit offset

Một hệ thống messaging có thể dùng RabbitMQ thay Kafka; thuật ngữ “ACK” giống nhưng ý nghĩa khác.

| Khía cạnh | Kafka | RabbitMQ queue truyền thống |
|---|---|---|
| Tiến độ tiêu thụ | Group committed offset theo partition | Broker theo dõi message delivery đang unacked cho consumer/channel |
| ACK consumer | Commit offset theo group hoặc framework container | `basicAck(deliveryTag, multiple)` xác nhận delivery trên channel |
| Khi consumer chết trước ACK | Group resume từ committed position | Message unacked có thể được requeue/redeliver |
| Khi ACK xong rồi crash trước DB commit | Group có thể skip record | Queue có thể đã xóa/đánh dấu message hoàn tất |
| Duplicate delivery | Có, do retry/rebalance/replay | Có, do redelivery/requeue/connection failure |
| Vị trí đọc lại | Offset partition | Không có semantic “commit offset N+1” tương đương |
| Failure isolation | Retry topics/DLT/error handler | Nack/requeue/DLX/TTL policy |

Với RabbitMQ:

- **Consumer `basicAck`** khác **publisher confirm**. Publisher confirm chỉ phản ánh broker đã xử lý publish theo durability/routing policy, không chứng minh consumer xử lý.
- Delivery tag có phạm vi trên một channel; không giữ lại tag rồi ACK qua channel khác.
- `basicNack`/`basicReject` có `requeue` điều khiển redelivery; requeue vô hạn cho poison message là một lỗi vận hành.
- Auto ACK trước khi xử lý có nguy cơ mất business effect; manual ACK sau DB commit có thể redeliver.
- Queue durability, message persistence và quorum/classic queue policy ảnh hưởng durability, không được đánh đồng ACK với “message tồn tại mãi”.

**Không dùng một câu “ACK = commit offset” cho tất cả broker.** Bài này đi sâu Kafka vì offset là khái niệm native của Kafka; với RabbitMQ phải thiết kế test theo delivery/ack/requeue/dead lettering của queue.

## 12. Retry, poison message và DLT: “hoàn thành với lỗi” nghĩa gì?

Một số message thất bại vì sự cố tạm thời (DB down, 503 từ dịch vụ ngoài). Một số là **không thể xử lý** bằng cùng code (JSON malformed, unsupported schema version, missing required field).

### 12.1. Nhóm lỗi để quyết định

| Loại | Ví dụ | Hành vi tham khảo |
|---|---|---|
| Transient dependency | DB connection timeout, Kafka temporary failure | Retry hữu hạn với backoff, không commit như success |
| Business conflict có thể reconcile | Entity missing vì event tới sớm | Retry bounded hoặc pending reconciliation theo contract |
| Permanent schema error | JSON sai, event type/version không hỗ trợ | DLT/quarantine + alert; tránh loop vô hạn |
| Security/data integrity | Event giả mạo, tenant mismatch | Reject/isolate/audit; không tự coi là thành công |
| Non-idempotent side effect ambiguity | HTTP timeout sau khi provider nhận POST | Reconciliation/idempotency key; không retry mù |

### 12.2. Dead Letter Topic không phải thành công nghiệp vụ

Nếu message được gửi vào `order-created.DLT`, hệ thống có thể coi **quy trình xử lý ở main consumer** đã được *recovered/isolated*; không được coi order projection đã cập nhật thành công.

Phân biệt metrics và API status:

```text
business_processed = false
failure_isolated_in_dlt = true
main_consumer_may_advance = true
requires_operator_or_replay = true
```

Nếu error handler publish DLT rồi container commit source offset theo cấu hình, đó là một **decision boundary** cần test: DLT record phải thực sự được broker nhận trước khi main consumer bỏ qua source record, hoặc có một cơ chế recover không mất dữ liệu theo thiết kế. Chi tiết handler, transactional recoverer, ack-on-error và commit behavior phụ thuộc Spring Kafka version/config; không suy từ tên class `DefaultErrorHandler` rằng mọi failure đều tự thành DLT.

### 12.3. Test negative phải nhìn ít nhất ba nơi

1. **Business DB:** không có effect/partial inbox marker ngoài contract.
2. **Source group offset:** chưa tiến khi retry vẫn phải tiếp tục, hoặc tiến theo DLT recovery policy.
3. **DLT:** có record chứa eventId, source topic/partition/offset và reason đã làm sạch (không leak secrets).

Nếu chỉ assert listener đã nhận exception, test không chứng minh message không bị nuốt.

## 13. Kafka transaction và các kiểu “commit” khác nhau

Ứng dụng có thể có:

- **DB transaction**: PostgreSQL `BEGIN/COMMIT/ROLLBACK`.
- **Kafka producer transaction**: publish nhiều Kafka records và commit input group offsets atomically bằng cơ chế Kafka khi cấu hình đúng.
- **Consumer group offset commit**: tiến cursor, có thể diễn ra qua container/transaction.
- **HTTP provider action**: có thể hoàn thành riêng, không tham gia hai transaction trên.
- **Local in-memory ACK**: chỉ là lời gọi method/callback.

### 13.1. Kafka-to-Kafka exactly-once flow

```mermaid
sequenceDiagram
    participant C as Kafka Consumer
    participant T as Kafka Transactional Producer
    participant K as Kafka Broker
    C->>K: poll input offset 41
    K-->>C: input record
    C->>T: begin transaction
    T->>K: produce transformed output
    T->>K: send input offsets + group metadata
    T->>K: commit transaction
    K-->>C: Output + offset atomic visibility
```

Với Kafka clients, consumer đọc output bằng `isolation.level=read_committed` mới tránh nhìn dữ liệu từ aborted transactions. `read_uncommitted` có thể nhìn records chưa commit/aborted tùy semantics, nên test transactional guarantee phải đặt đúng isolation level.

Spring Kafka cung cấp cơ chế container transactions/EOS, nhưng API/config thay đổi giữa các major versions; muốn kiểm tra chính xác phải kiểm tra Spring Kafka version, `KafkaTransactionManager`/listener container factory, producer transactional IDs, `sendOffsetsToTransaction` policy, retries và broker prerequisites.

### 13.2. Vì sao PostgreSQL không tự nằm trong Kafka transaction?

Một sequence như:

```text
DB COMMIT successful
Kafka transaction ABORTED
```

vẫn có thể xảy ra nếu không có một giải pháp atomic cross-resource rõ ràng. Chỉ bật `@Transactional` trên method xử lý có cả JDBC và Kafka **không mặc nhiên** tạo một distributed 2PC transaction.

Hai chiến lược thông dụng:

- **Transactional outbox:** producer ghi business row + outbox trong một DB transaction; relay publish Kafka với retry. Duplicate publish là điều có thể xảy ra, nên consumer idempotent.
- **Transactional inbox:** consumer ghi marker `processed_event` và business effect trong một DB transaction; Kafka offset commit sau DB commit. Replay không nhân đôi effect.

Cả hai giúp đạt behavior thực dụng đáng tin mà không tuyên bố tất cả hệ thống ngoài đều exactly-once.

## 14. HTTP API hoặc job nên báo “hoàn thành” lúc nào?

Một hệ thống phát event có thể trả HTTP `202 Accepted` ngay sau khi enqueued hoặc sau khi outbox commit. Một workflow khác chỉ trả `200/201` sau khi business DB đã commit.

| Contract trả cho caller | Mốc nên xác định | Bằng chứng cần kiểm tra |
|---|---|---|
| `202 Accepted`: queued | Request được ghi vào queue/outbox durable theo chính sách | Outbox/queue record được xác nhận; không suy là processed |
| `201 Created`: order persisted | Order row đã commit | Query PostgreSQL theo requestId sau API call |
| `202 Processing`: async consumer pending | Job state chuyển queued/processing | Job table/message ID và status endpoint |
| `200 Completed`: projection ready | Consumer đã cập nhật projection, đáp ứng điều kiện nghiệp vụ | Read model thật đã phản ánh event/version |
| `200 Notified`: user notification delivered | Cần định nghĩa delivered = broker ACK, WebSocket send, client ACK hay provider receipt | Assertion ở chính boundary được cam kết |
| Failure isolated to DLT | Main consumer đã giải quyết failure path, chưa business success | DLT record + source offset + incident status |

**Bài học:** status `done` trên database, success log ở consumer và Kafka offset commit không tự đồng nghĩa. Hãy định nghĩa state machine:

```mermaid
stateDiagram-v2
    [*] --> Accepted
    Accepted --> DurableQueued: outbox/queue persisted
    DurableQueued --> Published: broker ACK
    Published --> Processing: consumer polled
    Processing --> BusinessCommitted: DB transaction success
    BusinessCommitted --> OffsetCommitted: consumer group progress
    Processing --> RetryPending: transient error
    RetryPending --> Processing: retry/replay
    Processing --> DeadLettered: permanent failure isolated
    DeadLettered --> Processing: manual replay
    OffsetCommitted --> [*]
```

Đây là **một sơ đồ quan sát**, không nhất thiết mọi app phải triển khai tất cả states. Business có thể xem hoàn thành tại `BusinessCommitted`, còn `OffsetCommitted` là progress kỹ thuật có thể trễ hơn. Khi một consumer chỉ gửi Kafka output, completion boundary tương ứng lại khác.

## 15. Phân vùng, concurrency và quy tắc contiguous offset

Một consumer group có thể xử lý nhiều partitions đồng thời, nhưng committed offset được theo dõi **riêng cho từng topic-partition**.

### Ví dụ xử lý bất đồng bộ nguy hiểm

```text
Partition P0:
  offset 100 -> async task still running
  offset 101 -> async task finished
  offset 102 -> async task finished

Bad commit position: 103
Crash now -> offset 100 effect is lost
```

Muốn commit position 103, tất cả records liên quan từ committed position cũ đến 102 phải được giải quyết theo chính sách group. Commit “qua lỗ hổng” offset 100 làm mất cơ hội replay nếu task 100 chưa xong.

### Spring Kafka `asyncAcks`

Ở một số phiên bản, Spring Kafka hỗ trợ asynchronous acknowledgments/out-of-order ACK với container tạm ngừng hoặc theo dõi pending offsets cho đến khi có thể commit contiguous progress. Điều này có tradeoff throughput, pause và duplicate risk khi crash. Không chỉ bật `asyncAcks` để rồi bỏ qua ordering constraints; test phải cố tạo **offset N chậm, N+1 nhanh**, kiểm tra broker commit không vượt N chưa được xử lý.

### Rebalance khi consumer chết hoặc partitions đổi chủ

Nếu consumer mất group membership trong khi xử lý, partition có thể được gán lại cho instance khác. Listener cũ có thể vẫn đang ghi DB, và consumer mới có thể nhận lại record. Cần:

- Idempotent business transaction.
- Poll/processing model phù hợp `max.poll.interval.ms` và heartbeat.
- Stop/shutdown handling tránh commit stale offsets không còn ownership.
- Cô lập task không được phép tiếp tục effect sau khi ownership bị mất nếu nghiệp vụ cần fencing.
- Theo dõi rebalance events và retries, không giả định callback được gọi đúng một lần.

## 16. Consumer lag: theo dõi nhưng đừng dùng làm completion duy nhất

Lag thường được ước lượng từ log end offset và committed/consumer position theo topic-partition. Ví dụ:

```text
log end offset = 150
group committed offset = 146
lag ≈ 4 records
```

Lag thấp có thể nghĩa consumer đang theo kịp; **lag = 0 không chứng minh business state đúng** nếu:

- Auto commit đã tiến trước khi DB write xong.
- Listener nuốt exception nhưng container coi success.
- DLT recovery làm group tiến dù business effect chưa thành công.
- Outbox/event schema bị sai, listener ghi sai dữ liệu.
- Không có consumer nào chạy nhưng offset hoặc query đang stale/cached.

Để xác nhận completion, kết hợp **broker cursor** với **DB readback**, event IDs và application status.

### Metrics cần tách

| Metric/event | Ý nghĩa | Khi nào hữu ích |
|---|---|---|
| `records_polled_total` | Đã fetch bao nhiêu records | Phát hiện consumer im lặng |
| `business_commits_total` | DB/application effect đã commit | Theo dõi throughput thực |
| `duplicate_event_total` | Replay bị inbox dedupe | Phân biệt at-least-once với bug double effect |
| `offset_commit_success_total` | Group cursor commit thành công | Phát hiện lag tiến chậm |
| `offset_commit_failure_total` | Coordinator/commit errors | Điều tra rebalance, timeout |
| `retry_attempts_total` | Xử lý lại theo policy | Phát hiện transient failure |
| `dlt_publish_total` | Đã cách ly failed records | Không nhầm với business success |
| `consumer_lag` | Độ trễ theo records | Capacity, backlog và vận hành |
| `processing_latency` | Poll → DB/business finish | Timeout/SLO |
| `completion_latency` | Event created → domain-completed | SLO nghiệp vụ |

## 17. Testcontainers: Kafka thật + PostgreSQL thật theo đúng phạm vi

Để có bằng chứng offset commit, **mock `Acknowledgment` trong unit test là không đủ**. Cần Kafka broker thật hoặc một môi trường integration có consumer coordinator thực. Với PostgreSQL, dùng engine thật để xác minh transaction và unique constraints.

### 17.1. Những tài nguyên và cấu hình phải có

- Kafka broker Testcontainers, image/version tương thích thư viện Kafka client.
- PostgreSQL Testcontainers cho `processed_event` và `order_projection`.
- Spring Boot context có `KafkaTemplate`, `@KafkaListener`, container factory manual ACK và transaction manager DB.
- Migration thật (Flyway/Liquibase) tạo bảng/constraints.
- Test topic/consumer group có namespace riêng khi chạy song song.
- Producer serializer và consumer deserializer theo event contract.
- Listener đã được assign partition trước khi test gửi event nếu muốn tránh readiness races.

Ví dụ cấu trúc:

```java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest
class OrderProjectionMessagingIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("messaging_it");

    // Thêm KafkaContainer tương ứng version Testcontainers:
    // static final KafkaContainer kafka = ...;

    @DynamicPropertySource
    static void dependencies(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);

        // registry.add("spring.kafka.bootstrap-servers",
        //              kafka::getBootstrapServers);
    }

    // @Autowired KafkaTemplate<String,String> producer;
    // @Autowired JdbcTemplate jdbc;
    // @Autowired KafkaListenerEndpointRegistry listeners;
}
```

Đây là **khung hướng dẫn**, không phải class đầy đủ: chưa tạo Kafka container, topic, group, publisher/consumer config, migration và assertions. Không tuyên bố “đã dùng Kafka thật” nếu dòng container và property vẫn nằm trong comment. Tên package KafkaContainer thay đổi theo phiên bản Testcontainers; cần chọn module/container phù hợp dependency thực tế.

### 17.2. Cách dùng KafkaContainer phù hợp version

Một số dòng Testcontainers hỗ trợ `org.testcontainers.kafka.KafkaContainer` và Kafka image được hỗ trợ; phiên bản cũ dùng class/package khác. Khi áp dụng, kiểm tra:

- Image hỗ trợ KRaft/ZooKeeper theo cấu hình test.
- Bootstrap servers được lấy qua `getBootstrapServers()`, không hard-code `localhost:9092`.
- Topic được tạo chủ động bằng `NewTopic` bean/AdminClient hoặc test setup.
- Partitions/replication factor tương thích single-node Kafka test.
- Spring Kafka consumer group ID và serializer/deserializer trỏ đúng container.

Nếu dependency là Kafka thật mà có Docker unavailable, required integration test nên **fail hoặc được báo rõ là blocked**, không âm thầm mock Kafka rồi vẫn gọi đó là committed-offset verification.

## 18. JUnit integration test: phân biệt producer ACK, DB completion và offset commit

Một test kỹ thuật có thể chia thành **ba assertions độc lập**, thay vì chỉ kiểm tra consumer nhận một event:

1. `KafkaTemplate.send(...).get(...)` trả metadata: producer ACK.
2. PostgreSQL có inbox/projection đúng `eventId` sau consumer transaction.
3. Kafka consumer group committed offset vượt offset record đã publish **cho đúng partition**.

### 18.1. Gửi event và quan sát projection

```java
UUID eventId = UUID.randomUUID();
UUID orderId = UUID.randomUUID();
UUID customerId = UUID.randomUUID();

String payload = """
    {
      "eventId":"%s",
      "orderId":"%s",
      "customerId":"%s",
      "status":"created",
      "version":1
    }
    """.formatted(eventId, orderId, customerId);

SendResult<String, String> sendResult =
    producer.send(
        topicName, orderId.toString(), payload
    ).get(10, TimeUnit.SECONDS);

RecordMetadata sent = sendResult.getRecordMetadata();
assertThat(sent.topic()).isEqualTo(topicName);
assertThat(sent.offset()).isGreaterThanOrEqualTo(0L);

// Chờ business DB effect có thể quan sát, không ngủ cố định.
await().atMost(Duration.ofSeconds(15))
    .untilAsserted(() -> {
        Long inboxCount = jdbc.queryForObject(
            """
            SELECT COUNT(*) FROM processed_event
            WHERE event_id = ?
            """,
            Long.class, eventId
        );

        String status = jdbc.queryForObject(
            """
            SELECT status FROM order_projection
            WHERE order_id = ?
            """,
            String.class, orderId
        );

        assertThat(inboxCount).isEqualTo(1L);
        assertThat(status).isEqualTo("created");
    });
```

Đoạn code giả định `producer`, `jdbc`, `topicName` là test fixtures đã được inject; imports `UUID`, `Duration`, `SendResult`, `RecordMetadata`, `TimeUnit`, Awaitility/AssertJ được thêm trong dự án. Nó kiểm tra **broker publish + DB completion**. Chưa kiểm tra offset commit; cần probe riêng bên dưới.

### 18.2. Query committed group offsets qua AdminClient

```java
TopicPartition partition = new TopicPartition(
    sent.topic(), sent.partition()
);

try (AdminClient admin = AdminClient.create(
        Map.of(
            AdminClientConfig.BOOTSTRAP_SERVERS_CONFIG,
            kafka.getBootstrapServers()
        )
    )) {

    await().atMost(Duration.ofSeconds(15))
        .untilAsserted(() -> {
            Map<TopicPartition, OffsetAndMetadata> offsets =
                admin.listConsumerGroupOffsets(groupId)
                    .partitionsToOffsetAndMetadata()
                    .get(5, TimeUnit.SECONDS);

            OffsetAndMetadata committed = offsets.get(partition);

            assertThat(committed).isNotNull();

            // Committed position phải vượt offset đã xử lý.
            assertThat(committed.offset())
                .isGreaterThan(sent.offset());
        });
}
```

Đây là **probe theo Kafka consumer group**, không phải method `Acknowledgment` mock. Nó đòi hỏi:

- `kafka` là KafkaContainer thực, `groupId` là group của listener.
- Listener đã được assign và xử lý đúng record.
- Không có concurrent tests khác làm group offset tiến trên cùng partition khiến assertion xanh giả.
- Khi một partition có nhiều records, `committed.offset > sent.offset` chỉ chứng minh group cursor đã tiến quá record đó; phải **kết hợp inbox/projection assertion** để chứng minh effect.
- Broker/clients và ACL phải cho phép AdminClient đọc offsets.
- Với transactional Kafka listener, kiểm tra visibility/commit theo transaction config tương ứng.

### 18.3. Tránh race khi gửi ngay sau startup

Một listener container được start chưa chắc đã **assigned** topic partition. Có thể chờ assignment qua `KafkaListenerEndpointRegistry` và utility của `spring-kafka-test` như `ContainerTestUtils.waitForAssignment(...)` (theo version), hoặc dùng một readiness barrier được ứng dụng/test hỗ trợ.

Nếu consumer group dùng `auto.offset.reset=latest` và record được publish **trước lần assignment đầu**, listener mới có thể bắt đầu ở cuối log và không đọc record test. Đây là harness race, không phải bằng chứng business consumer bỏ event khi đã subscribe hợp lệ.

## 19. Crash-injection tests: khi nào cần mô phỏng failure thật?

Một integration test thành công và đọc offset chưa bảo vệ cửa sổ giữa DB commit và ACK. Để kiểm tra reliability, cần fault injection có chủ đích, tránh kill process ngẫu nhiên rồi kỳ vọng race tự xảy ra.

### 19.1. Lỗi giữa DB transaction

**Given:** record E, DB fixture sạch.

**When:** handler insert `processed_event` rồi gặp lỗi trước update `order_projection`, trong **cùng DB transaction**.

**Then:** không có inbox marker, không có projection effect; listener không ACK success; sau fix/retry record được xử lý thành công.

Điểm quan trọng là lỗi được kích hoạt sau inbox insert; nếu test chỉ cố tình parse invalid JSON **trước transaction**, nó chưa kiểm tra rollback atomicity.

### 19.2. DB commit thành công nhưng ACK chưa thực hiện

**Given:** event E chưa được group commit.

**When:** handler apply DB và commit, nhưng fault-injection barrier chặn ngay trước acknowledgment rồi consumer process/container bị dừng hoặc record được replay có kiểm soát.

**Then:** event có thể được giao lại; `processed_event.event_id` unique; projection không bị áp dụng lần hai; cuối cùng group offset tiến sau khi replay thành công.

Nếu dùng test-only hook, hook nên nằm ở **ranh giới sau DB commit trước ack** và không viết logic khác production quá nhiều. Không dùng `Thread.sleep` để “hy vọng kill đúng thời điểm”.

### 19.3. DLT recovery

**Given:** event có schema sai/unsupported version, retry policy hữu hạn.

**When:** listener không xử lý được và error handler thực publish DLT.

**Then:** DLT có record cùng eventId và nguồn; business DB không bị mutate; source group offset tiến **theo recovery contract**, không như business success. Nếu DLT producer fail, không được tự xem recovery hoàn thành.

### 19.4. Shutdown/rebalance

**Given:** consumer đang xử lý record dài và một instance khác join group.

**When:** rebalance/revocation diễn ra.

**Then:** không commit offset qua record chưa xử lý; DB idempotency bảo vệ duplicate; processing không bị treo vĩnh viễn. Chạy với timeouts có hạn và assert trạng thái group sau settle.

## 20. Cô lập dữ liệu, topic, group và transaction cho CI

### 20.1. Dùng identity riêng cho mỗi kịch bản

- `eventId` UUID riêng cho mỗi business event.
- `orderId`/`requestId` riêng, không dựa vào thứ tự offset tuyệt đối.
- Group ID riêng cho test class/run khi không chủ động kiểm tra resume behavior.
- Topic riêng hoặc test namespace/partition có ownership rõ.
- PostgreSQL database/schema hoặc fixture keys riêng.
- DLT và retry topic cũng phải có cleanup/isolation, không chỉ source topic.

### 20.2. Không truncate DB trong lúc consumer còn ghi

Nếu JUnit xóa `order_projection` rồi listener từ event test trước commit lại row sau đó, test sau sẽ thấy dữ liệu rác. Với async consumers:

1. Chờ scenario đạt terminal state (committed/recovered/DLT).
2. Pause/stop consumer và relay nếu cần.
3. Cleanup đúng FK/inbox/outbox/projection theo ownership.
4. Resume listeners khi fixture/migrations đã sẵn sàng.
5. Không reset toàn database dùng chung khi test chạy song song.

### 20.3. `@Transactional` của JUnit có giới hạn

Test `@SpringBootTest` có Kafka listener chạy trên thread/transaction khác JUnit. Rollback test-managed transaction không hoàn tác DB transaction đã commit bên consumer. Dùng fixture đã commit và cleanup theo eventId, hoặc database disposable Testcontainers.

### 20.4. Không dùng offset tuyệt đối làm expected

Một topic có thể đã được ghi trước hoặc retention đã thay đổi; offset không luôn bắt đầu từ 0 trên mọi run. Assert theo **RecordMetadata.offset()** của event vừa publish và committed offset của group **sau khi** event đó thực sự được xử lý, không assert `offset == 0`.

### 20.5. Bảo vệ build khỏi false green

- Đảm bảo Gradle/Maven chạy class `*IT`, JUnit Jupiter engine và test source set.
- Xem JUnit XML có required tests, không skip vì Docker unavailable.
- Khi Kafka/PostgreSQL không start được, phân loại failure là **infrastructure/setup**, không kết luận consumer code sai.
- Log sanitized topic, partition, offset, group ID, eventId, DB row count và DLT decision.
- Không log payload chứa PII, credentials hay token thật.

## 21. Khi nào nên coi “đã hoàn thành” ở một hệ thống thực?

Một câu hỏi thực tế là **“HTTP API có được trả success sau Kafka producer ACK không?”** Câu trả lời phụ thuộc hợp đồng.

### Ví dụ A — API chỉ cần nhận yêu cầu

API ghi job/outbox durable, trả `202 Accepted` và một `jobId`. Caller poll `GET /jobs/{id}` để biết trạng thái. Producer/consumer tiếp tục xử lý. Khi test HTTP 202, chỉ assert job được lưu; không ép phải có projection ngay.

### Ví dụ B — API bảo đảm order đã tạo

API ghi order row PostgreSQL trong transaction và trả `201 Created` sau commit. Kafka notification có thể đến sau. Test 201 cần query row committed; không cần đợi Kafka consumer nếu contract không hứa projection đã ready tại 201.

### Ví dụ C — API bảo đảm projection đọc được

Nếu caller chỉ được trả `200 Completed` khi read model đã sẵn sàng, app cần một cơ chế phối hợp business completion (job state, polling/waiting bounded, callback/response) và test projection đúng. **Consumer group offset tiến** chưa đủ làm điều kiện hoàn thành nếu DB projection có thể sai.

### Ví dụ D — Workflow gửi thanh toán/email

Một downstream provider trả HTTP 202 nghĩa request được nhận, không phải tiền đã settle hoặc email đã delivered. Cần sự kiện/callback từ provider hoặc trạng thái đối soát phù hợp. Kafka ACK/offset commit không tự cấp bằng chứng cuối.

**Bài học quản trị contract:** tài liệu API, event schema, metrics và test assertions phải thống nhất **definition of done** ở cùng một tầng.

## 22. Bài thực hành: xác minh ba ranh giới hoàn thành của OrderCreated

**Bối cảnh:** service `orders` ghi PostgreSQL và outbox; relay publish `OrderCreated`; consumer `projection-service` cập nhật `order_projection` trên PostgreSQL và manual ACK Kafka.

### Bài A — Producer ACK chưa phải consumer completion

**Given:** một Kafka topic/test group mới và database không có order projection cho `eventId=E`.

**When:** producer publish E và `KafkaTemplate.send(...).get(...)` trả metadata.

**Then:** ghi nhận broker ACK gồm topic/partition/offset. Không assert projection ngay tại thời điểm ACK; chờ DB readback riêng và đo time to completion.

**Câu hỏi:** Nếu event bị đưa vào DLT, producer send thành công còn DB projection vẫn trống; trạng thái hệ thống nên báo thế nào?

### Bài B — DB rollback trước ACK

**Given:** service transaction insert processed_event marker rồi cố tình gặp lỗi khi cập nhật projection.

**When:** Kafka listener xử lý E.

**Then:** cả marker và projection rollback; acknowledgment không xảy ra theo success path; retry/DLT policy đúng. Test cần readback trên PostgreSQL thật.

**Câu hỏi:** Vì sao chỉ kiểm tra exception type của service bằng Mockito không chứng minh PostgreSQL transaction rollback?

### Bài C — Replay sau DB commit, trước ACK

**Given:** một event E được xử lý và commit DB, offset chưa commit do fault-injection.

**When:** consumer restart/replay E.

**Then:** chỉ một inbox marker và một business effect; group offset cuối cùng tiến qua E; duplicate delivery được ghi nhận nhưng không tạo duplicate business side effect.

**Câu hỏi:** Vì sao at-least-once delivery và effectively-once database effect có thể cùng đúng?

### Bài D — Out-of-order versions

**Given:** order version 2 đã được applied, version 1 đến trễ với eventId khác.

**When:** listener xử lý event version 1.

**Then:** projection không quay lại trạng thái cũ; quyết định ignore/reconcile/missing events tuân theo policy. Không dùng `eventId` unique đơn thuần để chống event ordering khác ID.

### Bài E — DLT là completion nào?

**Given:** malformed event không thể parse, retry giới hạn.

**When:** recovery path gửi record vào DLT.

**Then:** DLT có thông tin event và nguồn, consumer group xử lý main topic theo policy, trạng thái business vẫn failed/pending reconciliation. Không công bố `order_processed=true` khi effect chưa xảy ra.

### Phiếu bằng chứng cần nộp

| Boundary | Expected | Probe/assertion |
|---|---|---|
| Producer → broker | Broker ACK theo producer config | `SendResult.RecordMetadata` |
| Broker → consumer | Consumer assigned, record được poll | Listener probe/record metadata |
| Consumer → DB | Inbox + projection commit một lần | JDBC query theo `eventId`/`orderId` |
| Listener → Kafka group | Offset commit sau DB completion | AdminClient group offsets |
| Failure → DLT | Poison message được cách ly | DLT consumer/probe và metadata |
| Replay/duplicate | Business effect không bị nhân đôi | Unique inbox + projection version |
| API status | Accepted/Created/Completed đúng contract | HTTP + DB/job-state assertions |
| CI | Required test chạy, isolation hoạt động | JUnit XML, topic/group/test IDs |

**Tiêu chí hoàn thành:** ít nhất một integration test dùng **Kafka broker thật và PostgreSQL thật**, tách ba assertions producer ACK, DB committed effect và group offset commit; một negative test chứng minh không ACK thành công trước khi effect hoàn tất; mô tả rõ phần nào chưa được chứng minh khi dùng mock hoặc DLT.

## 23. Checklist trước khi merge

- [ ] Đã định nghĩa ACK thuộc producer, broker, listener, consumer group hay business client?
- [ ] Đã ghi rõ completed = durable queued, DB committed, projection ready hay delivered?
- [ ] Với Kafka, phân biệt record offset N và committed **next position** N+1?
- [ ] Consumer group, topic, partition và eventId được theo dõi riêng?
- [ ] Không lấy `KafkaTemplate.send` success làm bằng chứng consumer xử lý xong?
- [ ] Không lấy `acknowledge()` call làm bằng chứng broker offset commit chắc chắn?
- [ ] Không commit offset trước khi DB/business effect đã đạt completion boundary?
- [ ] Nếu dùng `MANUAL`/`MANUAL_IMMEDIATE`, factory, listener và thread semantics đúng?
- [ ] Không bật raw consumer auto commit trái với container ownership?
- [ ] Nếu có async work, ack chỉ xảy ra sau completion thật và không commit qua offset gap?
- [ ] DB inbox marker + business effect nằm trong **cùng** transaction?
- [ ] EventId dedup và aggregate version/ordering có test với replay/out-of-order?
- [ ] Retry/DLT policy có giới hạn, không nuốt exception thành success?
- [ ] DLT publish failure không khiến source record mất recovery trái contract?
- [ ] Kafka transaction được hiểu đúng phạm vi Kafka-to-Kafka, không giả làm atomic với DB?
- [ ] Outbox/inbox có bảo vệ dual-write/crash windows khi cần?
- [ ] Rebalance/shutdown không commit offset khi processing chưa hoàn tất?
- [ ] Dùng group ID/topic/DB fixture riêng cho integration tests chạy song song?
- [ ] Testcontainers broker và PostgreSQL thật khởi động; migration/assignment ready?
- [ ] Có probe offset từ broker và query DB sau transaction, không chỉ mock listener?
- [ ] Timeout, Awaitility/polling, DLT và cleanup không phụ thuộc `Thread.sleep` tùy ý?
- [ ] CI thực sự chạy required tests và lưu log sanitized có topic/partition/offset/eventId?
- [ ] Không gọi record vào DLT là “business processed successfully”?

## 24. Câu hỏi tự kiểm tra

**1. Producer ACK ở `acks=all` có chứng minh consumer đã xử lý không?** Không. Nó chỉ xác nhận publish theo broker replication/ack policy; consumer và DB là các mốc sau.

**2. Consumer poll record offset 41, committed offset 42 nghĩa gì?** Theo mô hình nhóm thông thường, 42 là vị trí kế tiếp cần đọc; records trước 42 được nhóm coi đã tiến qua.

**3. Tại sao commit offset trước DB update nguy hiểm?** Crash sau offset commit nhưng trước effect khiến consumer restart bỏ qua record chưa xử lý.

**4. Tại sao commit DB trước offset có thể làm replay?** Crash giữa hai commit khiến Kafka chưa biết tiến độ, nên record được giao lại.

**5. Replay có nhất thiết tạo double business effect không?** Không nếu service có inbox/unique event ID và effect trong cùng DB transaction.

**6. `acknowledge()` có chắc broker đã commit ngay không?** Không trong mọi mode; `MANUAL`/`MANUAL_IMMEDIATE` và sync/async commit có semantics khác.

**7. Spring Kafka container có luôn bật Kafka `enable.auto.commit=true` không?** Không. Các version hiện đại thường tự quản lý offset với auto commit disabled nếu không cấu hình ngược.

**8. Có thể commit offset 103 khi offset 100 đang xử lý chưa xong không?** Không an toàn nếu record 100 chưa được giải quyết, vì restart có thể skip nó.

**9. Kafka exactly-once có tự bao gồm PostgreSQL và email không?** Không. Kafka EOS chủ yếu bảo vệ transactional Kafka processing/output/offset, không tự là cross-resource atomic commit.

**10. `eventId` unique có thay thế aggregate ordering/version không?** Không. Hai sự kiện khác ID có thể đến sai thứ tự; cần version/cursor hoặc rule hòa giải.

**11. Vì sao inbox marker phải commit cùng projection update?** Nếu marker được commit trước effect rồi effect fail, retry sẽ coi event đã xử lý và bỏ qua sai.

**12. DLT record có nghĩa business task thành công chưa?** Chưa. Nó cho biết failure được cách ly; business effect có thể chưa xảy ra.

**13. Khi group lag bằng 0, projection chắc đúng không?** Không. Auto commit, swallowed errors, DLT recoveries hoặc data bugs có thể khiến offset tiến mà DB sai.

**14. RabbitMQ basicAck có phải commit Kafka offset không?** Không. RabbitMQ ACK xác nhận delivery trên queue/channel; Kafka theo dõi group offsets từng partition.

**15. KafkaProducer future success và AdminClient group offset probe kiểm tra cùng tầng không?** Không. Future kiểm tra producer broker ACK; AdminClient kiểm tra consumer group progress.

**16. `auto.offset.reset=earliest` có tự phát lại mọi record với group ID cũ không?** Không. Committed offset hiện có thường được sử dụng nếu hợp lệ.

**17. Nếu consumer handler làm việc async, nên ack lúc nào?** Sau khi công việc và các side effect thuộc contract đã thực sự hoàn thành, theo cơ chế ack/offset order được framework hỗ trợ.

**18. Có nên coi HTTP 202 là “consumer đã ghi DB xong” không?** Không mặc định. 202 thường chỉ xác nhận accepted; cần contract rõ và status/projection probe riêng.

**19. Integration test bền cần quan sát những gì?** Producer ACK, business DB commit, committed group offset, cùng eventId và failure recovery nếu thuộc scope.

**20. Câu hỏi quan trọng nhất khi nghe “message done” là gì?** **Done ở ranh giới nào, ai xác nhận, trạng thái nào đã bền và crash ngay sau đó sẽ gây replay hay mất effect?**

**Kết luận:** Acknowledgment, Kafka commit offset và business completion là **ba mốc khác nhau**. Producer ACK không nói consumer đã xử lý; listener ACK không tự chứng minh broker đã lưu cursor; offset tiến không bảo đảm PostgreSQL, email hay read model đúng. Thiết kế đáng tin thường đặt business DB transaction + idempotent inbox trước consumer offset commit, dùng outbox cho publish từ DB, kiểm tra retry/DLT và định nghĩa completion boundary của API rõ ràng. Với JUnit, Spring Kafka, PostgreSQL/Kafka Testcontainers, fixture cô lập, readback DB và AdminClient offset probes, bộ integration test mới tạo được bằng chứng thực tế rằng hệ thống **hoàn thành đúng việc cần làm**, kể cả khi xảy ra crash, replay và rebalance.
