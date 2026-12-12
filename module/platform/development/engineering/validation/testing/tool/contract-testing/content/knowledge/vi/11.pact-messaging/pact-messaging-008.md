# Giới hạn bảo đảm về thứ tự, retry, acknowledgement và giao nhận

**Pact message contract testing** giúp một bên phát thông điệp (*message producer*) và một bên tiêu thụ (*message consumer*) thống nhất **nội dung và metadata của thông điệp**. Ví dụ, `billing-service` có thể xác nhận nó giải mã và xử lý được event `OrderCreated` do `order-service` phát ra, trong khi `order-service` được xác minh là có thể tạo một event tương thích với hợp đồng đó.

Tuy nhiên, một message contract **không phải** bài kiểm tra hoạt động của Kafka, RabbitMQ hoặc hạ tầng giao nhận thực tế. Nó không tự chứng minh thông điệp đến đúng thứ tự, được thử lại bao nhiêu lần, lúc nào được acknowledgement, liệu có bị phát lại hoặc mất trong sự cố, và tác động nghiệp vụ có được áp dụng đúng một lần hay không.

Bài học thuộc chương **Pact thông điệp** của chương trình contract testing Java/Spring với Pact, Pact Broker và Spring Cloud Contract. Mục tiêu là hiểu **Pact bảo vệ điều gì, không bảo vệ điều gì**, sau đó thiết kế các lớp kiểm thử và cơ chế ứng dụng bổ sung cho ordering, retry, acknowledgement và delivery semantics trong hệ thống bất đồng bộ.

## 1. Bối cảnh: một event đúng schema vẫn có thể dẫn tới kết quả sai

Giả sử sau khi đơn hàng được tạo, `order-service` phát event lên topic `order-events`. `billing-service` đọc event để tạo hóa đơn:

```mermaid
flowchart LR
    A[order-service] -->|OrderCreated| B[(Kafka topic)]
    B -->|poll / deliver| C[billing-service]
    C --> D[(Billing database)]
    C -->|commit offset / ack khi phù hợp| B
```

Event ví dụ:

```json
{
  "eventId": "evt-1001",
  "eventType": "OrderCreated",
  "schemaVersion": 2,
  "orderId": "O-700",
  "aggregateVersion": 12,
  "amount": 125000,
  "currency": "VND"
}
```

Giả sử message có metadata `contentType = application/json` và Kafka record key `O-700`. Consumer cần đọc `eventId` để nhận diện event, `orderId` để tìm đơn, `amount`/`currency` để tạo hóa đơn và `aggregateVersion` để nhận biết phiên bản trạng thái của đơn.

Một Pact message contract có thể giúp phát hiện:

- Producer đổi `orderId` thành `id` mà consumer không biết cách đọc.
- `amount` đổi từ số sang chuỗi, làm lỗi chuyển đổi kiểu.
- Trường `eventType` bị thay bằng giá trị ngoài tập consumer hỗ trợ.
- Metadata mà consumer dựa vào bị thay đổi, nếu đã được khai báo trong hợp đồng.

Nhưng một event hoàn toàn đúng cấu trúc vẫn có thể bị **gửi hai lần**, đến **sau một event mới hơn**, bị consumer xử lý rồi **chưa commit offset** trước khi tiến trình chết, hoặc được acknowledgement **quá sớm** trước khi ghi database. Pact không tự phát hiện các lỗi này.

## 2. Bốn nhóm bảo đảm cần tách khỏi message contract

| Chủ đề | Câu hỏi hệ thống phải trả lời | Pact message contract có tự kiểm chứng không? |
|---|---|---|
| **Nội dung thông điệp** | Body, type, format, metadata có tương thích producer/consumer không? | **Có, trong phạm vi interaction, matcher và metadata đã khai báo** |
| **Thứ tự (ordering)** | Event A và B có được quan sát/xử lý theo thứ tự cần thiết không? | **Không** |
| **Retry và redelivery** | Khi xử lý lỗi, hệ thống thử lại khi nào, bao nhiêu lần và có gửi lặp không? | **Không** |
| **Acknowledgement** | Offset/ack được xác nhận trước hay sau xử lý, khi lỗi thì sao? | **Không** |
| **Bảo đảm giao nhận (delivery)** | Có mất event, nhận trùng hoặc ghi tác động nghiệp vụ nhiều lần không? | **Không** |

Pact có thể kiểm tra **giá trị của field liên quan tới ordering/dedup**, chẳng hạn `eventId` và `aggregateVersion` có đúng kiểu hay không. Nhưng **field tồn tại** không đồng nghĩa broker đã giữ đúng thứ tự hoặc consumer đã xử lý trùng lặp đúng cách. Đây là khác biệt giữa *giao ước dữ liệu* và *giao ước thực thi phân tán*.

## 3. Pact message interaction được thực thi như thế nào?

Trong một dạng kiểm thử **asynchronous message** của Pact:

1. Consumer team khai báo event cần nhận: nội dung, metadata và matching rules.
2. Consumer test tạo **message mẫu theo Pact** rồi đưa vào **mã xử lý message thật** của consumer để kiểm tra việc giải mã/xử lý. Không cần Kafka/RabbitMQ broker thật ở bước này.
3. Pact được sinh và có thể publish lên Pact Broker cùng consumer version.
4. Provider verification gọi **đường tạo message thật** của producer để nhận body/metadata, sau đó so với Pact.
5. Kết quả provider verification có thể được publish kèm provider version.

```mermaid
flowchart TD
    A[Consumer Pact test: message mẫu + handler thật]
    B[Pact file có body, metadata, matching rules]
    C[Pact Broker]
    D[Provider verification: tạo message thật]
    E[So message với Pact]
    F[Kiểm thử khác: broker / offset / ack / retry]
    A --> B --> C --> D --> E
    D -. không thay thế .-> F
```

Mô hình này **khác HTTP provider verification**: không nhất thiết có một HTTP target để Pact gửi request; verifier có thể gọi phương thức tạo message hoặc message provider được cấu hình phù hợp với Pact JVM. Bài kiểm thử vẫn cần dùng **mã producer/consumer thật ở ranh giới tạo hoặc xử lý payload**, không tự dựng một JSON tương thích bằng tay rồi coi đó là bằng chứng ứng dụng production hoạt động.

### Ví dụ Pact Java DSL cho một asynchronous message

Khung định nghĩa với Pact JVM dùng `MessagePactBuilder`:

```java
@Pact(consumer = "billing-service", provider = "order-service")
MessagePact orderCreatedPact(MessagePactBuilder builder) {
    return builder
        .expectsToReceive("an OrderCreated message")
        .withContent(new PactDslJsonBody()
            .stringType("eventId", "evt-1001")
            .stringValue("eventType", "OrderCreated")
            .integerType("schemaVersion", 2)
            .stringType("orderId", "O-700")
            .integerType("aggregateVersion", 12)
            .integerType("amount", 125000)
            .stringValue("currency", "VND"))
        .withMetadata(Map.of("contentType", "application/json"))
        .toPact();
}
```

Đây là **ví dụ Java DSL minh họa**, cần đặt trong consumer test có Pact message/JUnit integration, bổ sung import và dependency tương ứng. Tên module, annotation, cấu trúc metadata và API có thể khác tùy **phiên bản Pact JVM, Pact specification (V3/V4) và loại message interaction**. Mẫu trên mô tả **một thông điệp**, không khởi động Kafka và không tạo một test đa sự kiện có thứ tự.

Trong mẫu:

- `stringType("eventId", ...)` cho phép ID khác giá trị minh họa nhưng yêu cầu kiểu chuỗi; nếu định dạng ID là phần giao ước, phải khai báo matcher mạnh hơn.
- `stringValue("eventType", "OrderCreated")` giữ giá trị cố định mà consumer dùng để phân nhánh.
- `integerType("aggregateVersion", 12)` chỉ yêu cầu kiểu số nguyên, **không chứng minh các version đến theo thứ tự 11 → 12 → 13**.
- `contentType` là metadata Pact ở ví dụ này; tên header thực tế trên Kafka/RabbitMQ có thể được ánh xạ bởi serializer/adapter. Pact không tự kiểm chứng mapping đó trên broker.

Một test riêng có thể kiểm tra consumer handler giải mã event mẫu và gọi dịch vụ nghiệp vụ đúng, nhưng điều đó không chứng minh listener đã subscribe topic, commit offset hay nhận redelivery như kỳ vọng.

## 4. Giới hạn thứ nhất: Pact không bảo đảm thứ tự event

Giả sử `order-service` phát theo thứ tự nghiệp vụ:

```text
OrderCreated  (orderId=O-700, aggregateVersion=12)
OrderPaid     (orderId=O-700, aggregateVersion=13)
OrderCancelled(orderId=O-700, aggregateVersion=14)
```

Nếu consumer nhận `OrderCancelled` trước `OrderCreated`, việc xử lý có thể thất bại hoặc đưa trạng thái database về giá trị cũ. Ba Pact message contracts đều có thể **PASS riêng lẻ** vì mỗi event đúng schema, nhưng **không có bằng chứng thứ tự giữa các event**.

### Kafka: thứ tự chủ yếu được xét trong partition

Kafka lưu record theo thứ tự offset **trong một partition**. Không có một thứ tự toàn cục được bảo đảm giữa nhiều partition. Muốn các event của **cùng một order** đi vào cùng partition, producer thường dùng `orderId` làm **record key** và cấu hình phân vùng nhất quán. Tuy nhiên:

- Hai order khác nhau ở các partition khác nhau không có một thứ tự quan sát chung.
- Nhiều consumer cùng group xử lý các partition khác nhau song song; thời điểm ghi database có thể khác thời điểm record đến.
- Nếu ứng dụng tự đưa message vào thread pool hoặc thực hiện bất đồng bộ sau `poll`, có thể làm đảo thứ tự hoàn tất ngay cả khi record được lấy lần lượt.
- Thay đổi số partition hoặc chiến lược partitioning có thể ảnh hưởng sự phân bố các event mới; không coi key đơn thuần là bảo đảm vĩnh viễn cho toàn bộ lịch sử.
- Retry ở tầng producer/consumer, reprocessing hoặc chuyển sang retry topic có thể thay đổi **thứ tự xử lý nghiệp vụ**.

### RabbitMQ: cần xét queue, consumer cạnh tranh và requeue

RabbitMQ có thứ tự khi thông điệp nằm trong queue theo điều kiện cụ thể, nhưng nhiều consumer, `prefetch`, acknowledgement bất đồng bộ, reject/requeue, priority hoặc các luồng retry có thể khiến **thứ tự xử lý hoàn tất** khác thứ tự publish. Không thể suy diễn một bảo đảm ordering tuyệt đối chỉ từ việc sử dụng một queue.

### Cách bảo vệ logic thứ tự ở tầng ứng dụng

Nếu nghiệp vụ yêu cầu state tăng dần theo version, có thể kiểm tra:

```java
record OrderEvent(
    String eventId,
    String orderId,
    long aggregateVersion,
    String eventType
) {}

void applyOrderEvent(OrderEvent event) {
    long currentVersion = orderProjection.currentVersion(event.orderId());

    if (event.aggregateVersion() <= currentVersion) {
        return; // Event cũ hoặc trùng đã được xử lý.
    }

    if (event.aggregateVersion() != currentVersion + 1) {
        throw new MissingPrecedingEventException(event.orderId());
    }

    orderProjection.apply(event);
}
```

Đây là **pseudocode nghiệp vụ minh họa**, không phải implementation concurrency-safe: khi xử lý thật cần transaction và cơ chế atomic compare-and-update/locking phù hợp, đảm bảo hai worker không cùng cập nhật một version. Nếu có khoảng trống version, tùy nghiệp vụ có thể đưa vào bộ đệm, phát retry hoặc đồng bộ lại snapshot; không mặc định throw mãi mà không có kế hoạch xử lý.

**Pact bảo vệ schema của `aggregateVersion`; kiểm thử ứng dụng/broker mới bảo vệ quy tắc tăng version.**

## 5. Giới hạn thứ hai: retry và redelivery không nằm trong hợp đồng message

Một consumer có thể xử lý lỗi theo các cách:

1. Retry ngay trong cùng lần nhận với số lần giới hạn.
2. Ném exception để framework/broker phát lại message.
3. Đưa vào retry topic/queue có backoff.
4. Chuyển vào dead-letter topic/queue (DLT/DLQ) sau số lần hoặc thời gian cho phép.
5. Dừng hoặc cảnh báo khi gặp lỗi không thể xử lý.

Pact **không gửi message qua Kafka để kích hoạt retry**, không quản lý bộ đếm retry và không chứng minh dead-letter hoạt động. Một Pact test thành công chỉ cho biết handler hiểu một **dạng payload** và producer có thể tạo dạng đó.

### Phân biệt lỗi tạm thời và lỗi không thể sửa bằng retry

| Lỗi | Ví dụ | Chính sách thường phù hợp |
|---|---|---|
| **Transient** | Database ngắt kết nối, API phụ thuộc tạm thời trả `503` | Retry có giới hạn, backoff/jitter theo chính sách |
| **Permanent / poison message** | Payload vi phạm schema, enum không hỗ trợ, dữ liệu bắt buộc thiếu | Không retry vô hạn; ghi lỗi, DLQ và điều tra |
| **Race / thiếu điều kiện** | `OrderPaid` đến khi chưa có `OrderCreated` | Buffer/retry hoặc khôi phục state theo thiết kế |
| **Duplicate** | Event có `eventId` đã được xử lý | Nhận diện và bỏ qua tác động trùng, có thể xác nhận đã xử lý |

**Retry không đồng nghĩa với giao nhận đúng một lần.** Retry làm tăng khả năng hệ thống xử lý được lỗi tạm thời nhưng đồng thời làm tăng khả năng **xử lý lặp**. Consumer nên được thiết kế **idempotent** ở những nơi message có thể bị redeliver.

Một bài integration test cần gây lỗi có kiểm soát, quan sát số lần attempt, thời gian backoff, trạng thái cuối cùng và nơi đặt message thất bại. Không cần bắt contract test làm nhiệm vụ mô phỏng toàn bộ broker.

## 6. Giới hạn thứ ba: acknowledgement là hành vi của broker/client

**Acknowledgement (ack)** nói cho broker hoặc client runtime biết message đã được chấp nhận xử lý theo một mốc cụ thể. Nó **không tự đồng nghĩa** với transaction nghiệp vụ đã commit thành công. Cách biểu diễn ack khác giữa Kafka và RabbitMQ:

| Hệ thống | Cơ chế liên quan | Điểm cần hiểu |
|---|---|---|
| **Kafka consumer** | Consumer offset và thời điểm commit offset | Không có ack từng message giống RabbitMQ; commit offset đánh dấu tiến độ tiêu thụ partition trong consumer group |
| **RabbitMQ consumer** | `basicAck`, `basicNack`, `basicReject`, requeue | Xác nhận hoặc từ chối delivery; thời điểm và hành vi requeue ảnh hưởng phát lại |
| **Kafka producer** | Cấu hình `acks` cho việc broker ghi record | **Khác** consumer offset commit; producer `acks` không chứng minh consumer xử lý thành công |

Nhầm lẫn thường gặp là viết “Kafka ack thành công” mà không nói rõ đó là **producer acknowledgement** hay **consumer commit offset**.

### Hai thứ tự thao tác đều có rủi ro

```text
Tình huống A: commit/ack trước, ghi database sau
  nhận event -> commit offset/ack -> ghi DB
                               X crash
  -> message có thể không được phát lại, tác động nghiệp vụ bị mất

Tình huống B: ghi database trước, commit/ack sau
  nhận event -> commit DB -> commit offset/ack
                       X crash trước ack
  -> message có thể phát lại, tác động có nguy cơ bị ghi trùng
```

Thường ưu tiên **hoàn tất xử lý bền vững rồi mới xác nhận tiến độ tiêu thụ** và kết hợp cơ chế idempotency, nhưng chi tiết phụ thuộc broker, transaction manager, listener configuration và yêu cầu nghiệp vụ.

Một Pact message interaction dù có field `eventId` vẫn **không** kiểm tra được thời điểm ack, commit offset, consumer group rebalance hoặc crash ở giữa hai thao tác này.

## 7. Giới hạn thứ tư: at-most-once, at-least-once, exactly-once

Ba thuật ngữ dễ bị quảng bá quá mức:

| Cách diễn đạt | Ý nghĩa khái quát | Rủi ro / điều kiện cần lưu ý |
|---|---|---|
| **At-most-once** | Một delivery được xử lý không quá một lần trong mô hình đã định | Có thể mất message khi xác nhận tiến độ trước xử lý |
| **At-least-once** | Message có thể được phát lại để tăng khả năng xử lý thành công | Có thể nhận trùng; cần idempotency |
| **Exactly-once** | Hiệu ứng hoặc xử lý được đảm bảo một lần **trong phạm vi cơ chế đã định nghĩa** | Không mặc nhiên bao trùm DB ngoài, email, payment hoặc mọi side effect |

Ví dụ Kafka có idempotent producer và transaction để cung cấp các cơ chế xử lý chính xác hơn **trong những phạm vi Kafka hỗ trợ** (đặc biệt khi phối hợp read-process-write giữa các topic và offset theo cấu hình đúng). Điều đó **không tự bảo đảm** một lệnh trừ tiền trong database ngoài Kafka chỉ xảy ra đúng một lần. Cần thêm cơ chế giao dịch/đồng bộ, idempotency key và giám sát side effects.

Khái niệm nên phân biệt:

- **Exactly-once delivery:** phát biểu về số lần một message được chuyển đến; phải xác định ranh giới và tính khả thi cụ thể.
- **Exactly-once processing effect:** tác động nghiệp vụ được áp dụng đúng một lần dù có thể nhận một message nhiều lần; có thể đạt trong phạm vi tài nguyên được kiểm soát với dedup/transaction phù hợp.
- **Pact verification:** kiểm tra khả năng tương thích payload/metadata; **không xác minh hai bảo đảm trên**.

Không nên viết trong tài liệu kiến trúc rằng “Pact test PASS nên event được xử lý exactly once”. Đây là hai loại bằng chứng không tương đương.

## 8. Ví dụ Spring Kafka: ack sau xử lý, dedup bằng eventId

Trong hệ thống nhận event `OrderCreated`, một hướng thiết kế thực dụng là:

1. Listener nhận record và giải mã bằng **serializer thực tế** của consumer.
2. Service nghiệp vụ ghi event ID vào bảng đã xử lý và áp dụng tác động **trong cùng một transaction database**.
3. Sau khi service trả về thành công (transaction đã hoàn tất), listener mới acknowledge/commit tiến độ.
4. Nếu listener bị crash sau commit DB nhưng trước ack, redelivery xảy ra; event ID đã lưu giúp không tạo hóa đơn thêm lần nữa.

Ví dụ mã Java/Spring mang tính cấu trúc:

```java
record OrderCreatedEvent(
    String eventId,
    String eventType,
    int schemaVersion,
    String orderId,
    long aggregateVersion,
    long amount,
    String currency
) {}

@Component
class OrderCreatedListener {

    private final ObjectMapper mapper;
    private final BillingEventService billing;

    OrderCreatedListener(ObjectMapper mapper, BillingEventService billing) {
        this.mapper = mapper;
        this.billing = billing;
    }

    @KafkaListener(
        topics = "order-events",
        groupId = "billing-service")
    void onRecord(
            ConsumerRecord<String, String> record,
            Acknowledgment ack) throws Exception {

        OrderCreatedEvent event =
            mapper.readValue(record.value(), OrderCreatedEvent.class);

        billing.applyOnce(event);
        ack.acknowledge(); // Sau khi xử lý bền vững thành công.
    }
}
```

Đoạn listener **giả định** container Spring Kafka đã cấu hình chế độ manual acknowledgement thích hợp (ví dụ `AckMode.MANUAL` hoặc `MANUAL_IMMEDIATE` theo yêu cầu) và error handler được thiết kế rõ ràng. Chỉ có tham số `Acknowledgment` không đủ để suy ra chế độ ack; cách và thời điểm offset thực sự được commit còn tùy container/broker và cấu hình.

Service nghiệp vụ:

```java
@Service
class BillingEventService {

    private final ProcessedEventRepository processed;
    private final InvoiceRepository invoices;

    BillingEventService(
            ProcessedEventRepository processed,
            InvoiceRepository invoices) {
        this.processed = processed;
        this.invoices = invoices;
    }

    @Transactional
    public void applyOnce(OrderCreatedEvent event) {
        // insertIfAbsent là thao tác atomic/unique-key do dự án xây dựng.
        boolean firstProcessing =
            processed.insertIfAbsent(event.eventId());

        if (!firstProcessing) {
            return; // Event đã được áp dụng; không tạo hóa đơn lần hai.
        }

        invoices.insertForOrder(
            event.orderId(), event.amount(), event.currency());
    }
}
```

`ProcessedEventRepository.insertIfAbsent` và `InvoiceRepository.insertForOrder` là **phương thức minh họa do dự án tự xây dựng**, không phải API có sẵn của Spring Data. Cần một **unique constraint** trên event ID và transaction bao quanh cả bản ghi dedup lẫn hóa đơn. Chỉ làm `existsById` rồi `save` bằng hai thao tác rời rạc **không an toàn khi hai worker xử lý đồng thời**. Cần xử lý đúng kết quả insert-if-absent/vi phạm unique key theo database đang dùng.

Nếu hai event khác ID cùng yêu cầu tạo hóa đơn cho một order, dedup theo `eventId` **chưa đủ** để chống tạo hóa đơn hai lần. Nghiệp vụ có thể cần thêm unique key `orderId` hoặc idempotency key đặc thù. Nếu có tác động ngoài transaction (gửi email, gọi payment API), cần thêm outbox hoặc cơ chế idempotency phù hợp; transaction database cục bộ không tự bao trùm các hệ thống đó.

**Pact có thể kiểm tra `eventId`, `orderId` và `amount` trong message. Nó không chạy cơ chế ack, transaction hay unique constraint ở đoạn code trên.**

## 9. Vì sao retry làm idempotency trở thành yêu cầu thiết kế?

Xét một lần chạy thực tế:

```text
t0: Kafka chuyển evt-1001 đến billing-service.
t1: Billing ghi hóa đơn và lưu evt-1001 vào bảng processed_events.
t2: Billing crash trước khi commit consumer offset.
t3: Sau restart/rebalance, Kafka chuyển lại evt-1001.
t4: Billing thấy evt-1001 đã xử lý -> bỏ qua ghi hóa đơn.
t5: Billing commit offset thành công.
```

Hai lần nhận là điều hoàn toàn có thể xảy ra trong mô hình **at-least-once**. Mục tiêu thực tế không phải cấm broker phát lại, mà là làm cho **hiệu ứng nghiệp vụ** an toàn khi phát lại.

Một bài integration test phải mô phỏng **trạng thái crash/redelivery** hoặc ít nhất đưa cùng message hai lần qua listener/handler với storage thật, sau đó xác nhận chỉ có một invoice. Một Pact test xử lý một example event một lần không đủ để kết luận điều đó.

Đối với các lệnh gây tác động không thể đảo ngược như thanh toán, cũng cần idempotency ở hệ thống nhận request (ví dụ payment provider hỗ trợ idempotency key) chứ không chỉ trong consumer database. Nếu email được gửi sau khi commit DB nhưng trước commit offset, redelivery có thể gửi email lần nữa nếu không có cơ chế dedup/outbox cho email.

## 10. Kiểm thử thứ tự, retry và ack bằng cách nào?

Các lớp kiểm thử bổ sung cho Pact nên được chọn theo rủi ro:

| Mục tiêu | Bài kiểm thử phù hợp | Bằng chứng cần quan sát |
|---|---|---|
| Body và metadata phù hợp consumer | **Pact message consumer/provider tests** | Handler/producer thực xử lý/tạo message khớp hợp đồng |
| Serializer, topic, key, headers và binding | **Integration test với broker thật dành cho test** | Record được gửi/nhận ở đúng topic/queue với key/header và encoding |
| Thứ tự event trong cùng aggregate | **Integration/scenario test** với cùng key/partition | State cuối đúng, version không bị đảo trong điều kiện dự kiến |
| Redelivery sau lỗi tạm thời | **Integration test** với handler thất bại có kiểm soát | Retry/backoff, số lần attempt và eventual success |
| Poison message và dead-letter | **Integration test** với payload không xử lý được | Message tới DLT/DLQ theo chính sách, không retry vô hạn |
| Ack trước/sau commit | **Failure-injection test** hoặc kiểm thử transaction | Không mất effect hoặc effect trùng khi crash ở ranh giới |
| Idempotency | **Concurrency/integration test** với storage thật | Cùng event xử lý lặp nhưng effect chỉ ghi một lần |
| Producer không làm mất event khi commit DB | **Outbox/integration test** | Event được lưu bền vững và relay có thể retry |
| Hành vi toàn tuyến qua nhiều dịch vụ | **End-to-end test** có phạm vi giới hạn | Thông điệp đi qua broker và hệ thống đạt kết quả nghiệp vụ |

**Testcontainers** có thể dùng để chạy Kafka/RabbitMQ và database dành riêng cho bộ test Spring. `EmbeddedKafka` cũng có thể phù hợp cho một số mục tiêu, nhưng không thay thế hoàn toàn các đặc tính của môi trường production nhiều broker/partition nếu ứng dụng phụ thuộc vào chúng. Không nên dùng broker production hoặc shared staging để inject lỗi/dừng tiến trình.

### Một ma trận kịch bản integration cần có

Giả sử consumer xử lý `OrderCreated`:

```text
CASE 1: Nhận evt-1001 một lần
  -> tạo đúng 1 hóa đơn và xác nhận tiến độ.

CASE 2: Nhận lại evt-1001
  -> không tạo hóa đơn lần hai.

CASE 3: Nhận version 14 trước version 13 của cùng order
  -> không ghi đè state mới bằng state cũ; xử lý gap theo chính sách.

CASE 4: DB tạm thời lỗi rồi hồi phục
  -> retry theo cấu hình, cuối cùng thành công, không bị mất effect.

CASE 5: Payload sai schema không thể deserialize
  -> ghi nhận lỗi / DLT theo chính sách, tránh retry vô hạn.

CASE 6: Crash sau commit DB nhưng trước commit offset
  -> message có thể được phát lại, DB không có hóa đơn trùng.
```

Đây là **đề cương kịch bản**, không phải các bước đã được chạy. Khi hiện thực trong CI, cần ranh giới quan sát rõ (số record, offset, trạng thái DB, DLT, số attempt) và giới hạn thời gian retry để tránh test không ổn định.

## 11. Producer có thể mất event dù Pact message contract vẫn PASS

Vấn đề tồn tại ngay cả trước khi message tới broker:

```text
order-service:
  1. Commit đơn hàng thành công vào database.
  2. Chuẩn bị phát OrderCreated.
  3. Tiến trình crash trước khi gửi Kafka.
```

Pact có thể xác minh method tạo event `OrderCreated` trả payload hợp lệ, nhưng **không chứng minh event đã được publish sau database commit**. Nếu việc ghi order và gửi event không có cơ chế phối hợp, hệ thống có thể có đơn hàng nhưng không có event để billing xử lý.

Một mẫu giải quyết phổ biến là **transactional outbox**:

1. Cùng một transaction database, ghi đơn hàng và bản ghi event vào bảng `outbox`.
2. Một relay đọc outbox và publish lên broker, có thể retry khi lỗi.
3. Chỉ đánh dấu/tiến độ outbox theo một cơ chế bền vững sau khi broker xác nhận theo mức đã cấu hình.
4. Consumer dùng idempotency/dedup vì relay vẫn có thể publish lặp nếu crash giữa publish và cập nhật tiến độ outbox.

Outbox cải thiện tính nhất quán giữa database và việc phát event nhưng **không bảo đảm consumer chỉ nhận một lần**. Pact cũng không kiểm tra transaction outbox trừ khi nhóm viết thêm các bài test phù hợp.

## 12. Vai trò của Pact Broker và CI/CD

Trong một quy trình Java/Spring:

```text
Consumer CI
  -> chạy handler thật với message mẫu do Pact cung cấp
  -> sinh Pact cho payload/metadata
  -> publish theo consumer version

Provider CI
  -> lấy Pact liên quan từ Pact Broker
  -> dùng code producer thật tạo message
  -> xác minh body/metadata theo matcher
  -> publish verification result theo provider version

Broker integration CI
  -> chạy Kafka/RabbitMQ test + database test
  -> kiểm tra key/partition, retry, ack/offset, DLT, dedup, outbox

Deployment gate
  -> xét tương thích message contract của các version
  -> đồng thời xét kết quả integration/failure tests theo yêu cầu
```

**Pact Broker** lưu hợp đồng và kết quả xác minh theo phiên bản, có thể hỗ trợ `can-i-deploy` khi được cấu hình phù hợp. Nó **không phải hệ thống theo dõi thứ tự message, offset commit hay DLQ**; một phiên bản provider đã PASS Pact không có nghĩa broker giao nhận message đúng như dự kiến trong mọi tình huống.

Một breaking change như producer đổi `amount` thành chuỗi hoặc xóa `eventId` có thể bị Pact phát hiện nếu consumer contract đã mô tả các trường đó. Một regression khiến listener ack quá sớm hoặc producer phát trùng event **không nhất thiết làm Pact fail**; cần integration tests và telemetry vận hành để nhận biết.

### So sánh với Spring Cloud Contract

Spring Cloud Contract cũng có thể dùng contract DSL để kiểm tra message content và sinh provider tests/stub tương ứng. Nhưng **stub message đúng cấu trúc không tự xác minh cơ chế Kafka/RabbitMQ giao nhận, retry hoặc acknowledgement**. Bất kể dùng Pact hay Spring Cloud Contract, phải kiểm thử phần transport và hiệu ứng nghiệp vụ bằng công cụ/phép thử phù hợp với hạ tầng thực.

## 13. Các ngộ nhận thường gặp và cách sửa

| Khẳng định sai | Vì sao sai? | Cách diễn đạt chính xác hơn |
|---|---|---|
| “Pact message test PASS nên các event tới đúng thứ tự.” | Mỗi interaction kiểm tra message, không mô phỏng chuỗi delivery | “Pact xác minh nội dung; ordering được kiểm thử riêng.” |
| “Có `eventId` là đảm bảo không xử lý trùng.” | ID chỉ giúp nhận diện; code phải lưu/check atomic | “Consumer có dedup/idempotency được integration test chứng minh.” |
| “Kafka `acks=all` nghĩa là billing đã xử lý.” | Đây là ack của producer về ghi record phía broker | “Producer write acknowledgement khác consumer processing/offset commit.” |
| “Commit offset là commit hóa đơn.” | Offset và database là các hệ thống/transaction khác nhau | “Cần kiểm tra ranh giới commit và cơ chế retry/dedup.” |
| “At-least-once có nghĩa không bao giờ mất event.” | Phụ thuộc retention, durability, policy và producer–broker path | “Đảm bảo được nêu trong phạm vi cấu hình và failure model cụ thể.” |
| “Exactly-once của Kafka áp dụng cho cả external payment.” | Cơ chế Kafka không tự bao trùm tác động ngoài Kafka | “Phạm vi exactly-once phải được định nghĩa và kiểm thử rõ.” |
| “Retry luôn giải quyết được lỗi.” | Poison message có thể bị thử vô hạn; retry tạo duplicate | “Phân loại lỗi, giới hạn retry và có DLT/DLQ.” |
| “Pact Provider verify message nghĩa là producer đã publish đúng topic.” | Verifier có thể chỉ gọi code tạo message | “Cần broker integration test kiểm tra topic, key và serializer thực.” |
| “Một consumer test handler chứng minh ack đã chạy.” | Handler test có thể không đi qua listener container | “Ack/offset cần test với broker, listener và cấu hình runtime.” |

## 14. Thiết kế quan sát và vận hành cho những gì Pact không thấy

Để các bảo đảm runtime có thể kiểm tra và giám sát, nên đặt ra một số tín hiệu:

- **Event identity:** `eventId` ổn định giữa các lần retry, `orderId` hoặc aggregate key, schema version rõ ràng.
- **Ordering signal:** `aggregateVersion` hoặc sequence number có ý nghĩa; theo dõi gap và event cũ nếu consumer phụ thuộc thứ tự.
- **Retry signal:** attempt count, loại lỗi, tổng thời gian retry và số message chuyển DLT.
- **Ack/offset signal:** consumer lag, thời gian giữa nhận và commit, lỗi commit, rebalance và số lần redelivery.
- **Idempotency signal:** số duplicate event bị phát hiện, số lần vi phạm unique key hoặc duplicate side effect.
- **Producer reliability:** độ trễ outbox relay, bản ghi pending, publish failure, retry và DLQ/alert.

Log và trace nên có correlation ID hoặc event ID, nhưng **không ghi secret, dữ liệu thanh toán hay payload nhạy cảm vào log**. Mục tiêu là phân biệt lỗi compatibility (schema/message metadata) với lỗi vận hành (retry, ordering, broker downtime) và lỗi hiệu ứng nghiệp vụ (double charge, missing invoice).

Một Pact failure cần được xử lý như tín hiệu thay đổi giao ước. Một spike consumer lag hoặc DLT có thể xuất hiện **ngay cả khi Pact PASS** và cần cảnh báo riêng.

## 15. Checklist thiết kế message contract và bảo đảm giao nhận

- [ ] Pact kiểm tra các field và metadata mà consumer thực sự dùng; message producer/consumer tests chạy mã thật ở ranh giới xử lý/tạo event.
- [ ] Không diễn giải một message Pact interaction thành phép kiểm tra thứ tự của nhiều event.
- [ ] Nếu cần ordering theo aggregate, đã xác định key/partition hoặc cơ chế sequence/version phù hợp.
- [ ] Consumer xử lý event cũ, trùng hoặc thiếu event trước theo chính sách rõ ràng.
- [ ] Retry có phân loại transient/permanent, có giới hạn và có đường xử lý poison message.
- [ ] Cơ chế Kafka offset commit hoặc RabbitMQ ack/nack đã được cấu hình và kiểm thử phù hợp.
- [ ] Đã xem xét crash ở ranh giới **DB commit ↔ ack/offset commit**.
- [ ] Idempotency/dedup sử dụng khóa nghiệp vụ và unique constraint/transaction đủ an toàn khi có nhiều worker.
- [ ] Có kịch bản integration với broker test cho topic/queue, key, serializer, retry, DLT và redelivery.
- [ ] Những side effect ngoài database có idempotency/outbox hoặc biện pháp tương đương theo yêu cầu.
- [ ] Khẳng định at-most-once/at-least-once/exactly-once luôn ghi rõ **phạm vi và điều kiện**.
- [ ] Pact Broker ghi kết quả theo đúng consumer/provider version, còn integration/failure tests được theo dõi riêng trong CI.
- [ ] Có telemetry cho lag, duplicate, retry, DLT và outbox; không dựa hoàn toàn vào trạng thái Pact PASS.

**Kết luận:** Pact message contract chủ yếu bảo vệ **hình dạng và ý nghĩa dữ liệu mà hai dịch vụ trao đổi**. Thứ tự xử lý, retry, acknowledgement và bảo đảm giao nhận là vấn đề của broker, cấu hình listener/producer, transaction và mã nghiệp vụ; chúng có thể sai dù tất cả Pact message tests đều xanh. Một chiến lược contract testing đáng tin trong Java/Spring cần **kết hợp Pact với broker integration tests, failure injection, idempotency và quan sát vận hành** để bảo vệ cả tính tương thích lẫn hiệu ứng nghiệp vụ của hệ thống bất đồng bộ.
