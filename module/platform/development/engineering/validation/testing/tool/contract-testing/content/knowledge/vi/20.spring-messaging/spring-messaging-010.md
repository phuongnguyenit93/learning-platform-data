# Phân biệt stub messaging với broker thông điệp thật

Trong ứng dụng Java/Spring, một consumer có thể nhận message từ Kafka, RabbitMQ hoặc một hệ thống messaging khác. Khi viết test, nhóm thường không muốn khởi động toàn bộ hạ tầng chỉ để kiểm tra một handler. Vì vậy, họ dùng message stub, mock producer, Spring Cloud Stream Test Binder hoặc Spring Cloud Contract Stub Runner để tạo message mẫu và đưa vào luồng xử lý.

Những công cụ này giúp kiểm tra consumer một cách nhanh và ổn định, nhưng **message stub không phải broker thật**. Stub có thể cung cấp payload, headers và destination theo kịch bản đã định nghĩa; nó không tự tái hiện đầy đủ việc broker lưu message, phân phối đến consumer group, quản lý offset/acknowledgment, retry, dead-letter, partition, ordering, persistence, replication hoặc bảo mật kết nối.

Trong phạm vi contract testing bằng Java/Spring, Pact, Pact Broker và Spring Cloud Contract, cần phân biệt ba câu hỏi:

- **Consumer hiểu message như thế nào?** Có thể kiểm tra bằng message stub hoặc test binder.
- **Producer phát message đúng hợp đồng không?** Cần chạy provider/producer verification trên code tạo message và kiểm tra payload, headers, destination theo contract.
- **Broker thật vận chuyển và quản lý message ra sao?** Cần integration test với broker thật hoặc môi trường tương đương, vì stub không thể chứng minh các đặc tính vận hành của broker.

Bài học này tập trung vào sự khác nhau giữa stub messaging và broker thông điệp thật, vai trò của Spring Cloud Contract Stub Runner và Spring Cloud Stream Test Binder, các semantics cần kiểm thử với Kafka/RabbitMQ, cách chọn tầng test phù hợp và cách đưa bằng chứng vào CI/CD.

## 1. Message stub và message broker là hai thành phần khác nhau

**Message stub** là thành phần giả lập một message hoặc một tương tác messaging theo dữ liệu được định nghĩa trước. Nó thường tồn tại trong test process hoặc một test server, không nhất thiết có queue/topic thật.

**Message broker** là hạ tầng nhận, định tuyến, lưu trữ và phân phối message giữa producer và consumer. Broker có topology, quyền truy cập, delivery semantics, retry behavior và trạng thái vận hành riêng.

| Đặc điểm | Message stub/test binder | Broker thật |
|---|---|---|
| Mục đích | Cô lập producer/consumer trong test | Vận chuyển message giữa các ứng dụng |
| Nơi chạy | Thường trong JVM hoặc test process | Broker service/container/cluster |
| Message storage | Có thể chỉ giữ trong bộ nhớ | Có cơ chế lưu trữ/retention theo broker |
| Routing | Mô phỏng destination/label | Dựa trên topic, partition, exchange, queue, binding |
| Consumer groups | Thường không mô phỏng đầy đủ | Có semantics thật tùy broker |
| Acknowledgment/offset | Có thể không có hoặc mô phỏng đơn giản | Là cơ chế vận hành cốt lõi |
| Retry/DLQ | Có thể dựng scenario giả | Cần cấu hình broker/framework và kiểm tra thực tế |
| Ordering | Theo cách test harness cung cấp | Có giới hạn cụ thể, ví dụ theo Kafka partition |
| Replication/failover | Không chứng minh được | Là thuộc tính của broker deployment |
| Security/ACL/TLS | Thường không đại diện production | Có thể kiểm tra với cấu hình thật |
| Tốc độ | Nhanh, deterministic | Chậm hơn, phụ thuộc hạ tầng |
| Bằng chứng | Logic ứng dụng xử lý message mẫu | Tích hợp với broker và semantics đã kiểm thử |

Một stub có thể trả đúng message JSON chỉ vì test đã định nghĩa JSON đó. Nó không cần broker phải lưu message, không cần consumer group commit offset và cũng không cần producer nhận broker acknowledgment.

## 2. Ba tầng kiểm thử messaging

Một chương trình contract testing tốt không bắt mọi test phải khởi động Kafka hoặc RabbitMQ. Hãy phân tầng theo câu hỏi cần xác minh.

```mermaid
flowchart TD
    A[Message contract source] --> B[Consumer stub / test binder]
    A --> C[Producer contract verification]
    B --> D[Consumer handler/client tests]
    C --> E[Real producer code emits message]
    E --> F[Verify payload, headers, destination]
    D --> G[Consumer behavior evidence]
    F --> H[Producer contract evidence]
    I[Real broker integration tests] --> J[Delivery, routing, ack, retry, ordering]
    G --> K[Combined release evidence]
    H --> K
    J --> K
```

**Tầng 1 — Consumer test với stub/test binder:** kiểm tra handler parse payload, map domain object, xử lý trạng thái và lỗi. Tầng này thường nhanh và phù hợp chạy trên mỗi pull request.

**Tầng 2 — Producer contract verification:** kích hoạt code producer thật, thu message được phát ra qua test harness và so sánh với contract. Tầng này kiểm tra producer có tạo đúng payload, headers và destination mà consumer cần không.

**Tầng 3 — Broker integration test:** dùng Kafka/RabbitMQ thật để kiểm tra việc publish, route, consume, ack, retry, DLQ và các semantics vận hành liên quan.

Ba tầng bổ sung cho nhau. Không nên lấy PASS ở tầng 1 để tuyên bố tầng 2 hoặc tầng 3 đã được xác minh.

## 3. Ví dụ xuyên suốt: ReservationCreated event

Giả sử Inventory Service phát sự kiện khi giữ hàng thành công. Order Service tiêu thụ sự kiện để cập nhật trạng thái đơn hàng.

Payload mẫu:

```json
{
  "eventId": "evt-test-801",
  "eventType": "ReservationCreated",
  "reservationId": "res-test-801",
  "orderId": "ord-test-801",
  "sku": "SKU-TEST-801",
  "quantity": 2,
  "occurredAt": "2026-12-12T10:30:00Z"
}
```

Metadata message:

| Metadata | Giá trị ví dụ | Consumer có thể dùng để |
|---|---|---|
| Destination/topic | `inventory.reservations` | Subscribe đúng kênh |
| Message key | `ord-test-801` | Partitioning/correlation |
| Content type | `application/json` | Chọn deserializer |
| Event type | `ReservationCreated` | Chọn handler |
| Schema/version | `1` | Chọn cách parse payload |
| Correlation ID | `corr-test-801` | Truy vết workflow |
| Event ID | `evt-test-801` | Deduplication/idempotency |

Stub có thể cung cấp payload và headers này cho Order Service test. Nhưng để biết Inventory Service thực sự publish vào Kafka topic đúng, dùng key đúng và broker phân phối message đến consumer group, cần test trên broker hoặc producer boundary thích hợp.

## 4. Message stub độc lập hoạt động như thế nào?

Một test có thể trực tiếp gửi message mẫu vào handler:

```java
@Test
void handlesReservationCreated() {
    ReservationCreated event =
        new ReservationCreated(
            "evt-test-801",
            "res-test-801",
            "ord-test-801",
            "SKU-TEST-801",
            2
        );

    reservationHandler.handle(event);

    verify(orderRepository).markReserved(
        "ord-test-801",
        "res-test-801"
    );
}
```

Đây là unit test gọi handler trực tiếp, không có broker, serialization hay message envelope.

Một mức cao hơn có thể dùng Spring Cloud Stream Test Binder để gửi message qua function/binding trong ứng dụng. Nhưng test binder vẫn là implementation test trong bộ nhớ; nó không tương đương Kafka/RabbitMQ cluster.

Message stub hữu ích khi muốn:

- Tạo payload chính xác và lặp lại được.
- Kiểm tra handler xử lý event hợp lệ/không hợp lệ.
- Kiểm tra optional field, enum mới hoặc field bị thiếu.
- Mô phỏng event trùng lặp.
- Kiểm tra lỗi deserialize hoặc validation.
- Kiểm tra business logic không phụ thuộc thời điểm broker.
- Giữ test nhanh và không cần Docker/cluster.

## 5. Spring Cloud Stream Test Binder là gì?

Spring Cloud Stream cung cấp test binder để chạy các binding/message channels trong test mà không cần kết nối broker bên ngoài. Test có thể gửi message vào input destination và đọc message từ output destination.

Ví dụ khái niệm với function consumer:

```java
@Bean
Consumer<Message<ReservationCreated>> reservationCreated(
        ReservationHandler handler) {
    return message -> handler.handle(message.getPayload());
}
```

Trong test, có thể dùng các abstraction như `InputDestination` và `OutputDestination` của Spring Cloud Stream Test Binder:

```java
@SpringBootTest
@EnableTestBinder
class ReservationConsumerTest {

    @Autowired
    InputDestination input;

    @Test
    void processesReservationCreated() {
        byte[] payload = """
            {
              "eventId": "evt-test-801",
              "eventType": "ReservationCreated",
              "reservationId": "res-test-801",
              "orderId": "ord-test-801",
              "sku": "SKU-TEST-801",
              "quantity": 2
            }
            """.getBytes(StandardCharsets.UTF_8);

        input.send(
            MessageBuilder.withPayload(payload)
                .setHeader("contentType", "application/json")
                .build(),
            "reservationCreated-in-0"
        );

        // Assert kết quả xử lý qua repository/test probe.
    }
}
```

Đây là ví dụ định hướng; annotation, binding name, function configuration và cách autowire destination phụ thuộc phiên bản Spring Cloud Stream. Một số cấu hình dùng `@EnableTestBinder` trên test configuration; cần khớp dependency/test binder version đang dùng.

Test Binder giúp chạy qua cơ chế binding của Spring Cloud Stream và serialization/conversion đã cấu hình cho test. Tuy vậy, nó không tự kiểm tra Kafka partition, broker acknowledgments, replication, consumer group rebalancing hay Rabbit exchange/queue bindings trên broker thật.

### 5.1. Test Binder có thể kiểm tra gì?

- Function được bind đúng input/output destination logic.
- Message payload được chuyển tới consumer function.
- Handler xử lý message và tạo output như kỳ vọng.
- Header ứng dụng được truyền qua abstraction của binder.
- Một số conversion/serialization behavior theo cấu hình test.

### 5.2. Test Binder không thể chứng minh gì?

- Kafka broker nhận record và lưu theo replication policy.
- Producer nhận acknowledgment theo `acks` cấu hình.
- Consumer group commit offset.
- Rebalance hoạt động đúng khi instance tăng/giảm.
- RabbitMQ exchange route vào queue theo binding thật.
- Durable queue/message tồn tại qua restart.
- TLS, SASL, ACL hoặc network policy production hoạt động.
- Retry topic/DLQ được cấu hình đúng trong cluster.

## 6. Spring Cloud Contract messaging stub

Spring Cloud Contract hỗ trợ contract cho message interactions. Tùy cấu hình messaging integration, contract có thể mô tả:

- Trigger hoặc precondition để producer phát message.
- Destination/channel mà message được gửi tới.
- Payload body.
- Message headers.
- Matching rules cho dữ liệu động.
- Consumer/producer side của message contract.

Một contract Groovy minh họa:

```groovy
Contract.make {
    description 'Publish ReservationCreated event'

    label 'reservation-created'

    input {
        triggeredBy('publishReservationCreated()')
    }

    outputMessage {
        sentTo('inventory.reservations')
        headers {
            header('contentType', 'application/json')
            header('eventType', 'ReservationCreated')
        }
        body(
            eventId: 'evt-test-801',
            eventType: 'ReservationCreated',
            reservationId: 'res-test-801',
            orderId: 'ord-test-801',
            sku: 'SKU-TEST-801',
            quantity: 2
        )
    }
}
```

Ví dụ minh họa SCC Groovy messaging DSL. Cách khai báo trigger, headers, destination và test base cần khớp phiên bản SCC và messaging module/binder mà provider sử dụng.

SCC có thể sinh producer-side test để gọi trigger trong test base, thu message qua abstraction/message verifier và so sánh với output message contract. Từ contract cũng có thể tạo stub behavior cho consumer workflow được hỗ trợ.

**Điều đó vẫn chưa tự chứng minh broker thật vận chuyển message.** Nếu message verifier đang dùng test binder/in-memory channel, kết quả chứng minh producer phát message đúng qua test abstraction đã cấu hình, không phải broker cluster đã route/persist/ack message.

## 7. Provider/producer verification cần kích hoạt producer thật

Với message contract, provider ở đây thường là ứng dụng phát message. Generated test phải kích hoạt luồng nghiệp vụ hoặc trigger producer, rồi quan sát message được tạo ra.

Ví dụ base test class có thể cung cấp method cho contract trigger:

```java
@SpringBootTest
public abstract class MessagingContractBase {

    @Autowired
    ReservationPublisher reservationPublisher;

    public void publishReservationCreated() {
        reservationPublisher.publish(
            new ReservationCreatedCommand(
                "evt-test-801",
                "res-test-801",
                "ord-test-801",
                "SKU-TEST-801",
                2
            )
        );
    }
}
```

Tên method cần khớp với `triggeredBy` trong contract. Đây là cách minh họa cho việc kích hoạt producer code; SCC test base thực tế còn cần cấu hình message verifier/binder để bắt message gửi ra.

Không nên viết trigger method tự gửi một payload hardcode thẳng vào test output channel, bỏ qua producer implementation. Nếu làm vậy, generated test chỉ xác minh method test base chứ không xác minh business code cần bảo vệ.

Một producer verification có ý nghĩa cần đi qua đúng phần code tạo message: mapping domain event, serializer, metadata, routing destination abstraction và headers mà ứng dụng sở hữu.

## 8. Stub Runner cho messaging khác broker thật

Spring Cloud Contract Stub Runner có thể tải stub artifacts và cung cấp cơ chế trigger message stub cho consumer test. Consumer test có thể gọi một label/trigger, sau đó nhận message từ test messaging infrastructure.

Ví dụ khái niệm:

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example:inventory-service:4.2.0:stubs",
    stubsMode = StubRunnerProperties.StubsMode.REMOTE
)
class OrderEventConsumerTest {

    @Autowired
    StubTrigger stubTrigger;

    @Test
    void handlesReservationCreatedStub() {
        boolean triggered =
            stubTrigger.trigger("reservation-created");

        assertThat(triggered).isTrue();

        // Xác minh Order Service đã cập nhật trạng thái.
    }
}
```

Đây là ví dụ minh họa; cần cấu hình messaging binder/message verifier phù hợp để message stub được gửi tới destination mà consumer test lắng nghe. API trigger và package cụ thể phụ thuộc SCC Stub Runner version.

Stub Runner thêm những khả năng mà mock message tự viết không có sẵn:

- Resolve stub artifact theo Maven coordinates/version.
- Tải stub từ repository.
- Chọn stub version có thể tái lập.
- Trigger message theo label.
- Quản lý lifecycle stub trong test.
- Tái sử dụng cùng contract-derived message examples giữa nhiều consumer tests.

Nhưng Stub Runner không phải Kafka broker. Khi trigger thành công, điều đó không tự chứng minh Kafka đã lưu record, RabbitMQ đã route message hoặc consumer group đã commit offset.

## 9. Kafka thật có những semantics nào cần kiểm tra?

Kafka là distributed event log. Producer ghi record vào topic/partition; consumer đọc record và quản lý tiến độ bằng offset. Những đặc tính sau không được message stub đơn giản chứng minh.

### 9.1. Topic và partition

Topic được chia thành partitions. Ordering được đảm bảo trong phạm vi một partition, không phải toàn bộ topic. Nếu producer chọn key theo order ID, các event của cùng order thường được route cùng partition theo partitioner/configuration, nhưng cần kiểm tra key và partitioning thực tế.

Ví dụ Spring Kafka producer:

```java
kafkaTemplate.send(
    "inventory.reservations",
    "ord-test-801",
    reservationCreatedEvent
);
```

Stub có thể assert message destination và key nếu contract abstraction mô tả chúng, nhưng không chứng minh broker đã chọn partition đúng theo cấu hình cluster hoặc record đã được replicate.

### 9.2. Acknowledgments và durability

Producer property `acks` ảnh hưởng khi producer coi send là thành công. `acks=all` yêu cầu acknowledgment từ in-sync replicas theo cấu hình broker; hiệu quả thực tế còn phụ thuộc replication factor, min ISR và broker settings.

Một stub trả future success ngay lập tức không chứng minh producer nhận acknowledgment từ broker hoặc dữ liệu có độ bền mong muốn.

### 9.3. Consumer group và offset

Kafka consumer group chia partitions giữa các consumer instances. Offset xác định vị trí đọc. Test binder không mô phỏng đầy đủ:

- Rebalance khi instance join/leave.
- Commit tự động/thủ công.
- Redelivery khi process chết trước commit.
- Offset reset và replay.
- Consumer lag.
- Nhiều instance cùng group.

Những behavior này cần broker integration tests với nhiều consumer instances hoặc môi trường đại diện.

## 10. RabbitMQ thật có những semantics nào cần kiểm tra?

RabbitMQ định tuyến message qua exchanges, bindings và queues. Producer thường publish vào exchange với routing key; exchange quyết định message được route đến queue nào.

Ví dụ:

```java
rabbitTemplate.convertAndSend(
    "inventory.events",
    "reservation.created",
    reservationCreatedEvent
);
```

Các khía cạnh cần kiểm tra với broker thật:

- Exchange type: direct, topic, fanout hoặc headers.
- Binding key và routing pattern.
- Queue durable/auto-delete/exclusive.
- Persistent delivery mode và broker persistence.
- Publisher confirms và returned messages khi không route được.
- Consumer acknowledgment, nack/requeue.
- Prefetch và consumer concurrency.
- Dead-letter exchange (DLX) và dead-letter queue.
- TTL, expiration và retry topology.
- Connection recovery và channel lifecycle.

Một test stub có thể trả message như thể nó đã được route tới consumer, nhưng không kiểm tra exchange/queue binding có cấu hình đúng hay không.

### 10.1. Kafka và RabbitMQ không có cùng mô hình

| Khái niệm | Kafka | RabbitMQ |
|---|---|---|
| Routing | Topic/partition và key | Exchange, routing key, binding, queue |
| Consumer progress | Offset theo partition | Acknowledgment từng delivery |
| Ordering | Trong một partition | Phụ thuộc queue và consumer/concurrency |
| Retry | Thường qua retry topic/consumer logic | Nack/requeue, TTL/DLX, retry queue |
| Replay | Đọc lại từ offset | Không mặc định như Kafka; cần thiết kế queue/replay riêng |
| Retention | Topic retention/compaction | Queue lifecycle/ack/delete và persistence |
| Consumer group | Là khái niệm nền tảng | Consumers cạnh tranh trên queue; semantics khác |

Không dùng một bài test in-memory để suy ra hai broker có behavior giống nhau.

## 11. Delivery semantics: at-most-once, at-least-once và idempotency

Message stub thường chỉ gửi một message và chờ handler xử lý. Nó không tự tạo duplicate, crash window hoặc redelivery theo cơ chế broker.

Ba kiểu delivery thường gặp:

- **At-most-once:** message có thể bị mất nhưng không được xử lý lặp theo semantics đã chọn.
- **At-least-once:** message có thể được giao lại; consumer phải chịu được duplicate.
- **Exactly-once/effectively-once:** cần định nghĩa phạm vi rất cụ thể. Kafka transactions có thể hỗ trợ exactly-once trong một số luồng Kafka-to-Kafka; side effects sang database/HTTP service vẫn cần idempotency hoặc coordination riêng.

Consumer cần có chiến lược idempotency nếu một event có thể được xử lý nhiều lần. Ví dụ lưu event ID đã xử lý trong database với unique constraint hoặc inbox table.

Ví dụ kiểm tra idempotent handler:

```java
@Transactional
public void handle(ReservationCreated event) {
    if (processedEventRepository.existsById(event.eventId())) {
        return;
    }

    orderRepository.markReserved(
        event.orderId(),
        event.reservationId()
    );

    processedEventRepository.save(
        new ProcessedEvent(event.eventId())
    );
}
```

Ví dụ trên minh họa logic; cần bảo đảm check, side effect và insert event ID được bảo vệ trong cùng transaction/unique constraint phù hợp. Unit test gọi handler hai lần có thể kiểm tra logic idempotency, nhưng broker integration test mới kiểm tra redelivery/ack behavior trong topology đã cấu hình.

## 12. Retry, backoff và dead-letter queue

Một consumer có thể thất bại vì lỗi tạm thời (database unavailable) hoặc lỗi vĩnh viễn (payload không hợp lệ). Cách broker/framework xử lý retry ảnh hưởng trực tiếp delivery behavior.

| Tình huống | Hành vi mong đợi | Cần test gì? |
|---|---|---|
| Dependency timeout | Retry có giới hạn/backoff | Số lần retry, delay, không tạo side effect trùng |
| Payload sai schema | Không retry vô hạn | Reject/quarantine/DLQ theo policy |
| Business conflict tạm thời | Retry hoặc defer | Điều kiện retry và idempotency |
| Consumer process chết | Message có thể được giao lại | Ack/offset timing |
| Retry hết số lần | Chuyển DLQ hoặc xử lý cảnh báo | Routing và payload/headers DLQ |

Stub có thể mô phỏng handler nhận cùng một payload hai lần hoặc trả lỗi từ dependency. Nhưng nó không chứng minh broker thật đã chuyển message vào DLQ, gắn original routing metadata, giữ TTL hoặc retry đúng lịch.

Cần broker integration test cho những policy này, nhất là khi thay đổi binder, listener container hoặc broker topology.

## 13. Ordering và concurrency

Nếu nghiệp vụ yêu cầu các event của cùng order theo thứ tự, cần xác định:

- Producer dùng key/correlation nào.
- Kafka partitioner có giữ cùng key trong một partition không.
- Consumer concurrency có làm thứ tự xử lý thay đổi không.
- RabbitMQ có nhiều consumers cùng queue không.
- Retry/requeue có làm message cũ được xử lý sau message mới không.
- Event timestamp có phải thứ tự authoritative hay chỉ là metadata.

Một stub test gửi tuần tự event A rồi B có thể xác minh handler logic theo trình tự đó. Nó không chứng minh broker/consumer concurrency sẽ duy trì thứ tự tương tự dưới tải.

Ví dụ test broker nên gửi nhiều event có cùng key và xác minh thứ tự theo partition; nếu dùng nhiều partitions, cần chỉ rõ phạm vi ordering mong muốn.

## 14. Serialization và message headers

Contract messaging cần mô tả không chỉ payload mà cả metadata consumer sử dụng:

- Content type/serializer.
- Event type/name.
- Schema version.
- Message key/correlation ID.
- Partition/routing key nếu là cam kết.
- Timestamp/trace context.
- Tenant hoặc source identifier nếu cần.
- Header dùng để chọn deserializer hoặc handler.

Một test binder có thể kiểm tra conversion theo Spring configuration. Nhưng Kafka serializer/deserializer thật, schema registry compatibility, Rabbit converter và broker header mapping cần integration tests phù hợp.

Ví dụ Spring message envelope:

```java
Message<ReservationCreated> message =
    MessageBuilder.withPayload(event)
        .setHeader("eventType", "ReservationCreated")
        .setHeader("schemaVersion", "1")
        .setHeader("correlationId", "corr-test-801")
        .build();
```

Nếu consumer phụ thuộc `schemaVersion`, contract phải bảo vệ field/header đó. Nếu header chỉ do infrastructure thêm và không phải cam kết consumer, tránh khóa nó một cách không cần thiết.

## 15. Message contract không phải broker topology contract

Một message contract thường bảo vệ payload, headers và semantics mà producer/consumer trao đổi. Nó không tự mô tả toàn bộ hạ tầng:

| Nội dung | Message contract | Broker integration test |
|---|---|---|
| Field payload | Có | Có thể kiểm tra thêm |
| Field type/required/optional | Có | Có thể kiểm tra thêm |
| Event type/schema version | Có nếu consumer dùng | Có thể kiểm tra thêm |
| Destination/channel logic | Có thể có | Có, qua topology thật |
| Kafka topic partition count | Thường không | Có |
| Replication factor/min ISR | Không | Có |
| Rabbit exchange/queue binding | Không đầy đủ | Có |
| Consumer group rebalance | Không | Có |
| Offset/ack behavior | Không đầy đủ | Có |
| Retry/DLQ routing | Chỉ mô tả expectation payload nếu cần | Có |
| TLS/SASL/ACL | Không | Có |
| Broker failover | Không | Có |

Không mở rộng contract để chứa mọi cấu hình cluster. Những thuộc tính infrastructure cần test và quản lý bằng configuration/topology-as-code cùng broker integration tests.

## 16. Kiểm thử producer với contract và test binder

Với Spring Cloud Contract messaging, generated provider test có thể trigger producer code và dùng message verifier/test binder để thu output message. Test so sánh destination, headers và payload với contract.

Ví dụ producer:

```java
@Component
class ReservationPublisher {

    private final StreamBridge streamBridge;

    ReservationPublisher(StreamBridge streamBridge) {
        this.streamBridge = streamBridge;
    }

    void publish(ReservationCreated event) {
        streamBridge.send(
            "reservationCreated-out-0",
            MessageBuilder.withPayload(event)
                .setHeader("eventType", "ReservationCreated")
                .setHeader("schemaVersion", "1")
                .build()
        );
    }
}
```

Test contract cần trigger method thực sự gọi publisher, rồi bắt output từ binding. Nếu test base tự tạo message mẫu và gửi vào output destination, producer implementation không được kiểm tra.

Tùy Spring Cloud Stream/SCC version, cần cấu hình binder và message verifier tương ứng. Test binder là lựa chọn nhẹ cho contract verification message ở application boundary, nhưng phạm vi của nó không gồm broker cluster semantics.

## 17. Kiểm thử consumer bằng Stub Runner messaging

Consumer có thể dùng stub artifact để kích hoạt message theo label. Một test flow:

1. Khởi động Spring consumer context.
2. Stub Runner resolve artifact version đã pin.
3. Stub trigger gửi message theo label.
4. Consumer listener nhận message qua binder/test messaging setup.
5. Handler deserialize và xử lý payload.
6. Test xác minh domain side effect.

Ví dụ khái niệm:

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example:inventory-service:4.2.0:stubs",
    stubsMode = StubRunnerProperties.StubsMode.REMOTE
)
class ReservationEventConsumerTest {

    @Autowired
    StubTrigger trigger;

    @Test
    void consumesReservationCreated() {
        boolean sent = trigger.trigger("reservation-created");

        assertThat(sent).isTrue();

        // Chờ/kiểm tra order state trong test database.
    }
}
```

Ví dụ phụ thuộc cấu hình messaging binder và API của Stub Runner version. Test phải đảm bảo consumer subscription đã sẵn sàng trước khi trigger message; nếu trigger quá sớm, test có thể flaky.

Stub Runner giúp dùng cùng message examples từ contract source. Nhưng nếu binder là in-memory, kết quả chỉ chứng minh consumer xử lý message qua test transport đó, không phải consumer đã subscribe vào Kafka/Rabbit production topology.

## 18. Broker integration test với Testcontainers

Khi cần kiểm tra broker semantics, có thể khởi chạy broker thật trong test bằng Testcontainers. Điều này thường cân bằng giữa khả năng tái lập và việc không phụ thuộc một cluster dùng chung.

Ví dụ Kafka container (minh họa; image/API cần khớp phiên bản Testcontainers đang dùng):

```java
@Testcontainers
@SpringBootTest
class ReservationKafkaIntegrationTest {

    @Container
    static KafkaContainer kafka =
        new KafkaContainer(
            DockerImageName.parse("apache/kafka-native:3.8.0")
        );

    @DynamicPropertySource
    static void kafkaProperties(
            DynamicPropertyRegistry registry) {
        registry.add(
            "spring.kafka.bootstrap-servers",
            kafka::getBootstrapServers
        );
    }

    // Test publish và consume qua Kafka broker thật.
}
```

Tên class/container image có thể khác giữa Testcontainers versions; một số dự án dùng module Kafka hoặc image tương thích Confluent/Apache. Cần pin version và cấu hình listener/serializer đúng.

Với RabbitMQ, có thể dùng RabbitMQ container tương ứng, tạo exchange/queue/bindings và chạy producer/consumer thật.

Broker integration test có thể xác minh:

- Producer kết nối và publish thành công.
- Record/message được route tới topic/queue đúng.
- Consumer thực sự nhận message.
- Ack/offset được commit theo cấu hình.
- Retry/DLQ behavior.
- Durable message/queue nếu yêu cầu.
- Key/routing key và metadata.
- Restart/reconnect behavior trong phạm vi test.

### 18.1. Testcontainers không tự chứng minh production cluster

Một broker container đơn lẻ không tái hiện đầy đủ cluster production có nhiều brokers, replication, failover, ACL phức tạp hoặc network partition. Dùng nó cho semantics cơ bản; các thuộc tính cluster cần environment test hoặc chaos/resilience tests phù hợp.

## 19. Ví dụ broker integration test với Kafka

Một integration test có thể tạo topic riêng, publish event và đợi consumer nhận:

```java
@Test
void publishesReservationCreatedToKafka() {
    ReservationCreated event =
        new ReservationCreated(
            "evt-test-801",
            "res-test-801",
            "ord-test-801",
            "SKU-TEST-801",
            2
        );

    kafkaTemplate.send(
        "inventory.reservations",
        "ord-test-801",
        event
    ).join();

    ReservationCreated received =
        testConsumer.poll(Duration.ofSeconds(5));

    assertThat(received.eventId()).isEqualTo("evt-test-801");
    assertThat(received.orderId()).isEqualTo("ord-test-801");
}
```

Ví dụ minh họa, bỏ qua setup topic, consumer properties, serialization và cleanup. Khi triển khai thực, cần:

- Tạo topic trước test hoặc dùng auto-create có kiểm soát.
- Consumer group/offset mới để tránh đọc message cũ.
- Chờ polling theo deadline thay vì sleep cố định.
- Đóng consumer/producer và cleanup.
- Dùng topic riêng theo test run để chạy song song.
- Kiểm tra key/partition/headers nếu đó là requirement.

## 20. Ví dụ broker integration test với RabbitMQ

Với RabbitMQ, test cần xác minh exchange và binding thật. Một luồng:

1. Tạo durable topic exchange `inventory.events`.
2. Tạo queue `order.reservation-created`.
3. Bind queue bằng routing key `reservation.created`.
4. Producer publish message vào exchange.
5. Consumer nhận message từ queue.
6. Xác minh payload và acknowledgment.
7. Nếu message không match binding, xác minh behavior unroutable/mandatory return hoặc alternate exchange theo policy.

Ví dụ publish:

```java
rabbitTemplate.convertAndSend(
    "inventory.events",
    "reservation.created",
    event,
    message -> {
        message.getMessageProperties()
            .setDeliveryMode(MessageDeliveryMode.PERSISTENT);
        message.getMessageProperties()
            .setHeader("eventType", "ReservationCreated");
        return message;
    }
);
```

Test broker thật có thể xác minh persistent delivery mode được thiết lập và message đến queue. Nhưng durability thực tế còn phụ thuộc durable queue, broker persistence, confirms, replication/quorum queue và cấu hình deployment. Một header hoặc delivery mode trong test không tự chứng minh toàn bộ resilience của production.

## 21. Acknowledgment và xử lý lỗi khác nhau giữa stub và broker

Trong Kafka, offset commit và consumer processing có thể tách rời. Nếu consumer commit trước khi side effect hoàn tất, process crash có thể làm mất việc xử lý. Nếu commit sau, message có thể được giao lại và consumer cần idempotency.

Trong RabbitMQ, consumer ack/nack xác nhận delivery. Nếu process chết trước ack, message có thể được requeue/redeliver tùy cấu hình. Nack với requeue liên tục có thể tạo vòng lặp nóng.

Message stub thường gọi handler một lần và đợi return. Nó không tự kiểm tra timing giữa side effect và ack/commit. Để kiểm tra semantics đó:

- Gửi message qua broker thật.
- Tạo failure point có kiểm soát trước/sau side effect.
- Restart consumer hoặc đóng channel.
- Quan sát redelivery/offset.
- Xác minh idempotency và không mất side effect.
- Kiểm tra retry/DLQ theo policy.

Không dùng unit test gọi handler hai lần để kết luận broker acknowledgment được cấu hình đúng.

## 22. Transactional outbox và broker boundary

Nhiều ứng dụng cần cập nhật database và publish event như một thao tác logic. Nếu code commit database trước nhưng publish thất bại, hệ thống có thể có dữ liệu mới mà không có event. Nếu publish trước rồi database rollback, consumer có thể nhận event cho thay đổi chưa được commit.

Transactional outbox giải quyết vấn đề bằng cách ghi business data và outbox row trong cùng database transaction; relay sau đó publish outbox record tới broker.

Stub messaging không chứng minh outbox relay, database transaction và broker publish được phối hợp đúng.

Test phù hợp có thể gồm:

- Unit test mapping outbox event.
- Database integration test xác minh business row và outbox row commit/rollback cùng nhau.
- Broker integration test xác minh relay publish record và đánh dấu outbox đã gửi.
- Failure test dừng relay sau publish nhưng trước mark-sent để kiểm tra duplicate/idempotency.
- Consumer test xác minh duplicate event không tạo side effect lặp.

Exactly-once end-to-end không thể được suy ra chỉ từ một stub hoặc từ Kafka transaction property. Phải xác định ranh giới transaction và thiết kế idempotency rõ ràng.

## 23. Schema registry và compatibility không phải broker delivery

Kafka có thể dùng Avro, Protobuf hoặc JSON Schema cùng schema registry. Broker nhận record nhưng schema registry quyết định cách schema được đăng ký/đọc và compatibility policy.

Message stub có thể chứa JSON đã deserialize; nó không tự kiểm tra:

- Schema ID/subject/version.
- Serializer thực tế đăng ký schema nào.
- BACKWARD/FORWARD/FULL compatibility policy.
- Consumer có đọc được schema version mới không.
- Registry authentication/authorization.
- Schema evolution qua nhiều deployed consumer versions.

Nếu dùng schema registry, bổ sung tests với serializer/deserializer và registry test instance hoặc contract/schema compatibility checks. Message contract có thể bảo vệ payload semantics; schema registry kiểm tra một lớp compatibility khác.

## 24. Security: stub không thay thế broker authentication

Một test binder hoặc stub in-memory thường không cần TLS, SASL, certificate, ACL hay broker credentials. Vì vậy, test xanh không chứng minh production connection hoạt động.

Broker integration/security tests nên xác minh các khía cạnh liên quan:

- Kafka SASL/TLS hoặc mTLS nếu được dùng.
- Topic ACL cho producer/consumer identities.
- RabbitMQ vhost/user/permissions.
- TLS certificate trust/rotation.
- Secret injection và không log credential.
- Message-level signature/encryption nếu có.
- Tenant isolation và authorization.

Không lưu broker password, client secret, private key hoặc production token trong contract message, fixture, stub artifact hay CI log. Dùng test credentials riêng và quyền tối thiểu.

## 25. Khi nào test binder đủ, khi nào cần broker thật?

| Câu hỏi | Test binder/stub đủ? | Cần broker thật? |
|---|---|---|
| Handler parse payload đúng? | Có | Không bắt buộc |
| Mapping domain object đúng? | Có | Không bắt buộc |
| Optional field/null xử lý đúng? | Có | Không bắt buộc |
| Consumer xử lý event trùng lặp ở tầng business? | Có thể, nếu gọi lặp có kiểm soát | Cần thêm broker test để xác minh redelivery |
| Producer tạo payload/header đúng? | Có thể, qua producer verification và message verifier | Broker test bổ sung khi cần transport metadata |
| Kafka partition/key đúng? | Không đầy đủ | Có |
| Rabbit exchange/queue binding đúng? | Không | Có |
| Offset/ack behavior đúng? | Không | Có |
| Retry/DLQ thực tế đúng? | Không đầy đủ | Có |
| Broker restart/reconnect/failover? | Không | Có |
| TLS/SASL/ACL? | Không | Có |
| Consumer group rebalance? | Không | Có |

Đừng khởi động broker thật cho mọi handler unit test. Nhưng cũng đừng bỏ broker integration test nếu release phụ thuộc delivery guarantees, routing, ordering hoặc security.

## 26. CI/CD: phân tầng nhanh và chậm

Một pipeline phù hợp có thể:

```mermaid
flowchart TD
    A[Pull request] --> B[Unit tests]
    B --> C[Message stub / Test Binder]
    C --> D[Consumer contract tests]
    D --> E[Producer contract verification]
    E --> F[Merge/release candidate]
    F --> G[Broker integration tests with containers]
    G --> H[Retry/DLQ/ack/security checks]
    H --> I[Compatibility and deployment gates]
    I --> J[Deploy and record version]
```

Cách phân tầng:

- **Mỗi PR:** unit tests, test binder/stub tests, contract source validation, producer/consumer contract tests có thể chạy nhanh.
- **Main branch/nightly:** broker integration tests với Testcontainers, retry/DLQ, serialization và routing.
- **Release candidate:** security/ACL, broker config validation, deployment compatibility và smoke tests trong môi trường gần production.
- **Production:** observability và monitoring cho lag, redelivery, DLQ, publish failure, consumer errors.

Không nên để test broker chậm làm mất feedback nhanh cho mọi thay đổi nhỏ; nhưng phải có owner và lịch chạy để broker tests không bị bỏ quên.

### 26.1. Chỉ publish evidence cho test thực sự chạy

Report cần phân biệt:

- Consumer stub test PASS.
- Producer message contract verification PASS.
- Kafka/Rabbit broker integration PASS.
- Security/topology checks PASS.
- Deployment compatibility PASS.

Không gộp tất cả thành “messaging contract verified” nếu một số tầng chưa chạy.

## 27. Chẩn đoán khi stub test xanh nhưng broker test fail

| Triệu chứng | Có thể do | Kiểm tra |
|---|---|---|
| Consumer test binder PASS, Kafka consumer không nhận | Topic/subscription/consumer group config | Topic, group ID, bootstrap servers |
| Stub gửi message được, Rabbit queue trống | Exchange/binding/routing key sai | Exchange type, binding, queue name |
| Payload stub parse được, broker payload lỗi | Serializer/deserializer/schema mismatch | Content type, schema ID, trusted packages |
| Message đến nhưng xử lý hai lần | At-least-once/redelivery, ack timing | Offset/ack, idempotency |
| Message bị mất sau restart | Commit/persistence/ack policy | Producer acks, replication, durable queue |
| Retry test binder pass, DLQ không nhận | Retry/DLX topology sai | Retry topic, DLX, TTL, routing |
| Ordering trong test đúng, production đảo | Partition/concurrency/requeue | Kafka key/partition, consumer concurrency |
| CI broker container pass, staging fail | ACL/TLS/network/config khác | Credentials, certificates, broker config |
| Consumer nhận event nhưng schema mới fail | Schema registry/version compatibility | Subject/version/serializer |
| Outbox test stub pass, event không publish | Relay/transaction/broker failure | Outbox poller, DB state, publisher result |

Bắt đầu bằng cách xác định test nào đã pass và test nào fail. Không sửa message contract chỉ để khắc phục một lỗi topology nếu payload/header vẫn đúng.

## 28. Anti-pattern khi dùng stub thay broker

**Gọi test binder là Kafka test.** Binder in-memory không chứng minh broker semantics.

**Dùng một JSON fixture cho cả producer và consumer rồi kết luận contract hai phía đã verify.** Producer code có thể chưa chạy.

**Tự gửi message mẫu từ test base trong producer verification.** Generated test không còn kích hoạt producer implementation thật.

**Không kiểm tra destination/key/headers.** Consumer có thể parse payload nhưng producer route sai.

**Chỉ kiểm tra một lần delivery.** Duplicate, redelivery và idempotency chưa được bảo vệ.

**Bỏ qua ack/offset.** Handler pass nhưng message có thể bị mất hoặc xử lý lại trong production.

**Giả định ordering toàn topic.** Kafka ordering chỉ trong partition; Rabbit ordering phụ thuộc queue/concurrency/redelivery.

**Mock DLQ như một list trong memory.** Không chứng minh routing và retention thật.

**Dùng broker dùng chung không cô lập test.** Consumer group/offset/message của test khác gây flaky behavior.

**Không pin broker/image version.** CI và local chạy semantics khác nhau.

**Đưa credential vào test fixture.** Stub artifacts và reports có thể bị phân phối rộng.

## 29. Bài thực hành: kiểm tra ReservationCreated ở ba tầng

Giả sử Inventory Service phát ReservationCreated và Order Service tiêu thụ.

### Tầng A — Consumer handler test

- Tạo message mẫu với event ID, reservation ID, order ID và quantity tổng hợp.
- Gọi handler hoặc gửi qua Spring Cloud Stream Test Binder.
- Kiểm tra Order Service đánh dấu đúng order/reservation.
- Gửi lại cùng event ID để kiểm tra idempotency logic.
- Kiểm tra unknown event type hoặc schema version không hỗ trợ.

Kết quả: bằng chứng consumer logic xử lý message mẫu.

### Tầng B — Producer contract verification

- Viết message contract mô tả label, destination, headers và payload.
- Base class trigger method gọi ReservationPublisher thật.
- Test binder/message verifier thu message output.
- So sánh destination, event type, schema version, key/header nếu contract có, payload field/type.
- Dùng matcher cho ID/time động, exact match cho event type và enum quan trọng.

Kết quả: bằng chứng producer code phát message đúng contract ở application boundary.

### Tầng C — Broker integration test

- Khởi chạy Kafka hoặc RabbitMQ container có version pin.
- Tạo topic/partition hoặc exchange/queue/binding cần thiết.
- Publish event qua producer thật.
- Consume qua listener thật.
- Kiểm tra key/routing, headers, serialization, delivery và ack/offset.
- Thử consumer restart/failure để xác minh redelivery/idempotency nếu đây là requirement.
- Kiểm tra retry/DLQ khi policy áp dụng.

Kết quả: bằng chứng tích hợp broker trong cấu hình test đã chạy.

### Bảng kết quả cần báo cáo

| Tầng | PASS có nghĩa gì? | Không được suy ra |
|---|---|---|
| Consumer stub | Handler/client xử lý message mẫu đúng | Producer thật đã phát message |
| Producer contract | Producer tạo message đáp ứng contract | Broker đã persist/route/ack |
| Broker integration | Broker và ứng dụng tích hợp đúng trong scenario test | Mọi cluster failure/production load đều an toàn |

## 30. Checklist chọn stub hay broker thật

- [ ] Mục tiêu là kiểm tra logic handler hay broker transport semantics?
- [ ] Test dùng WireMock/message stub, Spring Cloud Stream Test Binder hay SCC Stub Runner?
- [ ] Test report gọi đúng tên loại test?
- [ ] Producer verification có kích hoạt producer implementation thật?
- [ ] Message contract kiểm tra payload, headers và destination consumer cần?
- [ ] Stub example dùng dữ liệu tổng hợp, không chứa secret/PII?
- [ ] Test binder version và binding names được pin/cấu hình rõ?
- [ ] Có broker integration tests cho topic/partition hoặc exchange/queue?
- [ ] Có test key/routing key nếu routing phụ thuộc chúng?
- [ ] Có test serialization/deserialization bằng serializer thật?
- [ ] Có test acknowledgment/offset nếu delivery guarantee quan trọng?
- [ ] Có test duplicate/redelivery và idempotency?
- [ ] Có test retry/DLQ topology nếu policy yêu cầu?
- [ ] Ordering requirement được giới hạn đúng partition/queue semantics?
- [ ] Có kiểm tra durable/persistent message khi cần?
- [ ] Có test TLS/SASL/ACL ở environment phù hợp?
- [ ] Broker image/config version được pin?
- [ ] Test data/topic/queue/consumer group được cô lập khi chạy song song?
- [ ] Không dùng test binder PASS thay cho broker integration evidence?
- [ ] Không dùng stub message thay cho provider/producer verification?
- [ ] CI phân tầng test nhanh/chậm và có owner cho broker suite?
- [ ] Reports phân biệt consumer, producer, broker và deployment evidence?

## 31. Kết luận

Message stub, Spring Cloud Stream Test Binder và Spring Cloud Contract Stub Runner giúp kiểm tra consumer/producer message interactions nhanh, cô lập và lặp lại được. Chúng phù hợp để bảo vệ payload, headers, destination logic và cách ứng dụng xử lý event. Tuy nhiên, chúng không thay thế broker thông điệp thật.

Kafka và RabbitMQ có semantics riêng về routing, partition/queue, ordering, offset/acknowledgment, retry, DLQ, persistence, replication, transactions và security. Những đặc tính đó cần broker integration tests với broker thật hoặc môi trường tương đương. Một consumer test với stub PASS không chứng minh producer đã phát message; một producer contract test qua in-memory verifier cũng không chứng minh broker đã lưu hoặc phân phối message.

**Hãy dùng stub/test binder cho logic và contract interactions; dùng provider verification để xác minh producer code; dùng broker integration tests để xác minh vận chuyển và vận hành.** Khi CI/CD báo cáo tách bạch ba loại bằng chứng này, nhóm Java/Spring có thể phát hiện contract drift mà vẫn kiểm tra đúng các rủi ro messaging trước khi phát hành.
