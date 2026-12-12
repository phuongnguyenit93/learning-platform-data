# Ordering, partition và giới hạn thứ tự thực thi

## 1. Khi sự kiện đến đúng thứ tự nhưng dữ liệu cuối cùng vẫn sai

Một ứng dụng Spring Boot nhận yêu cầu cập nhật trạng thái đơn hàng. Service ghi PostgreSQL, sau đó sự kiện `OrderStatusChanged` đi qua Kafka tới một consumer cập nhật bảng tổng hợp dùng cho API đọc. Tưởng tượng ba sự kiện:

~~~text
Order O-100:
  v1 = CREATED
  v2 = PAID
  v3 = SHIPPED
~~~

Broker có thể lưu chúng theo đúng thứ tự `v1 → v2 → v3` trong cùng một partition. Nhưng một consumer nhận `v1` rồi giao công việc cho thread pool; job v1 xử lý chậm hơn job v2 và v3. Cuối cùng, job v1 ghi đè trạng thái `SHIPPED` thành `CREATED`. Kafka **không vi phạm thứ tự log**; ứng dụng đã làm mất thứ tự **hoàn thành side effect**.

Một lỗi khác: producer phân phối tất cả sự kiện của một order vào hai partition khác nhau, rồi kỳ vọng các consumer đồng bộ trên toàn topic. Kafka không có thứ tự toàn cục qua các partitions. Test chỉ kiểm tra “đã nhận đủ ba messages” rất dễ xanh mặc dù bảng projection có trạng thái cuối sai.

Bài **“Ordering, partition và giới hạn thứ tự thực thi”** thuộc chương **Messaging và sự kiện** của mô-đun **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**. Mục tiêu của mô-đun là học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc ngoài; dùng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để tạo bộ test ổn định trong CI.

### Kết quả học tập

Sau bài, người học có thể:

1. Phân biệt thứ tự **tạo event**, **commit DB**, **append broker**, **deliver**, **xử lý**, **commit offset** và **ghi side effect**.
2. Giải thích giới hạn ordering trong Kafka partition, topic và consumer group.
3. Chọn message key theo aggregate để các events liên quan đi vào một partition khi partitioning được giữ ổn định.
4. Hiểu ảnh hưởng của producer retry, idempotence, `max.in.flight.requests.per.connection` và transaction đối với thứ tự.
5. Phân tích listener concurrency, asynchronous handoff, rebalance, failure, retry và dead-letter topic.
6. Thiết kế outbox publisher, version/sequence guard, deduplication và cơ chế xử lý event tới muộn.
7. Viết JUnit với Kafka và PostgreSQL Testcontainers để kiểm chứng thứ tự ở từng tầng, không chỉ đếm message.
8. Xây dựng test deterministic, fixture riêng, cleanup và chiến lược chạy song song trong CI.

## 2. Có nhiều loại “thứ tự” cần mô tả tường minh

| Thứ tự | Do thành phần nào quyết định? | Câu hỏi cần hỏi | Có được Kafka tự bảo đảm? |
| --- | --- | --- | --- |
| **Business sequence** | Aggregate/domain | Order có đi từ CREATED → PAID → SHIPPED? | Không |
| **Transaction commit order** | Database | Hai cập nhật nào commit trước? | Không |
| **Publish/append order** | Producer và broker | Records được append vào một partition theo thứ tự nào? | Có thứ tự log **trong partition** |
| **Delivery/read order** | Consumer fetch/poll | Consumer nhận những offsets nào trước? | Theo offset trong partition; không có total order giữa partitions |
| **Start execution order** | Listener/executor | Handler nào bắt đầu trước? | Không nếu ứng dụng tự song song hóa |
| **Completion order** | Business code/DB/network | Side effect nào commit xong trước? | Không |
| **Offset commit order** | Consumer group | Broker nhớ đã xử lý tới offset nào? | Không chứng minh DB side effect cùng transaction |
| **External event order** | HTTP, Kafka, email, payment | Đối tác nhận tác động nào trước? | Không có bảo đảm tổng quát |

Ví dụ:

~~~text
Một partition có log:
  offset 41: Order O-100 / v1
  offset 42: Order O-100 / v2
  offset 43: Order O-100 / v3

Consumer poll nhận theo thứ tự 41,42,43.
Thread pool:
  v1 mất 400 ms
  v2 mất  80 ms
  v3 mất  20 ms

Thứ tự commit PostgreSQL:
  v3 → v2 → v1

Projection cuối: v1 (SAI).
~~~

Vì vậy, khi nghe yêu cầu “giữ đúng thứ tự”, phải hỏi **thứ tự của cái gì, trong phạm vi khóa nào, tới ranh giới nào và khi có lỗi thì xử lý ra sao?** Không được diễn giải yêu cầu như một boolean `ordering=true` của broker.

### Thứ tự không đồng nghĩa đúng một lần

- **Ordering:** sự kiện cùng logical stream được quan sát và/hoặc áp dụng theo quan hệ trước–sau được định nghĩa.
- **At-least-once:** event có thể được giao lại, nên duplicate là tình huống bình thường cần chịu được.
- **At-most-once:** có thể mất event nếu commit offset trước side effect rồi crash.
- **Exactly-once:** cần xác định chính xác *phạm vi*; Kafka transactions/Streams có thể cung cấp semantics cụ thể trong Kafka, nhưng một POST HTTP, database khác hoặc email không tự tham gia vào transaction broker.

Một hệ thống có thể xử lý events theo thứ tự append đúng nhưng vẫn có duplicate; hoặc deduplicate tốt mà vẫn áp version cũ sau version mới.

## 3. Kafka log: thứ tự được định nghĩa trong một partition

Một Kafka topic được chia thành một hoặc nhiều **partitions**. Mỗi partition là một log có thứ tự; broker gán **offset** tăng theo từng partition cho records được append. Offset không phải số thứ tự toàn topic.

~~~mermaid
flowchart LR
    P["Producer"] --> TOPIC["orders.events"]
    TOPIC --> A["Partition 0"]
    TOPIC --> B["Partition 1"]
    TOPIC --> C["Partition 2"]
    A --> A1["offset 10: O-1/v1"]
    A --> A2["offset 11: O-1/v2"]
    B --> B1["offset 6: O-2/v1"]
    B --> B2["offset 7: O-2/v2"]
    C --> C1["offset 19: O-3/v1"]
~~~

Các điều cần nhớ:

- `partition=0,offset=11` chỉ có ý nghĩa với partition 0 của topic tương ứng.
- Không thể khẳng định `partition 0 offset 11` xảy ra trước `partition 1 offset 7` bằng cách so hai số offset.
- Broker lưu một **thứ tự append** trên mỗi partition; nó không hiểu business event v1/v2 hoặc version do ứng dụng quy định.
- Hai producers độc lập gửi cùng một aggregate có thể cạnh tranh; thứ tự broker thấy không nhất thiết phản ánh “người dùng bấm nút trước” hoặc thời điểm transaction nguồn commit.
- Producer thành công khi broker ack theo policy không có nghĩa một consumer đã xử lý xong hoặc PostgreSQL projection đã commit.
- Consumers thuộc **những group khác nhau** có thể tiến độ hoàn toàn khác nhau, dù cùng đọc một partition log.

### Ordering guarantee cần phát biểu chính xác

Một phát biểu đúng:

> Với những records đã được append thành công vào **cùng một Kafka partition**, Kafka lưu và cung cấp chúng theo thứ tự offset của partition đó. Ứng dụng muốn bảo toàn thứ tự side effect còn phải có consumer processing và failure policy tương thích.

Một phát biểu sai:

> Kafka bảo đảm mọi event trên topic được xử lý xong đúng thứ tự business, kể cả khi có retry, nhiều partitions, nhiều consumers hoặc external APIs.

## 4. Message key và khả năng giữ các events cùng aggregate

Giả sử yêu cầu nghiệp vụ là: **mọi event cho một order phải có thể xử lý theo version của order**, còn hai orders khác nhau có thể chạy song song.

Chiến lược thường dùng:

~~~text
topic: orders.events
message key: orderId
value: {
  "eventId": "...",
  "orderId": "O-100",
  "aggregateVersion": 3,
  "state": "SHIPPED"
}
~~~

Khi Kafka producer dùng partitioner mặc định nhất quán với serialization của key và số partition không thay đổi, cùng một byte key thường được map vào cùng một partition.

~~~mermaid
flowchart TD
    A["orderId O-100"] --> K["Serialize key ổn định"]
    K --> H["Partitioner"]
    H --> P["Partition 1"]
    P --> V1["O-100 v1"]
    V1 --> V2["O-100 v2"]
    V2 --> V3["O-100 v3"]
    B["orderId O-200"] --> K2["Partitioner"]
    K2 --> P0["Partition 0 hoặc 1"]
~~~

**Quan trọng:**

1. Key phải là **ID aggregate**, không phải eventId ngẫu nhiên. Key `eventId` làm các events cùng order có thể đi vào nhiều partitions.
2. Null key có thể được phân phối theo chiến lược riêng và không đảm bảo affinity của cùng order.
3. Các record có key khác nhau **vẫn có thể** cùng partition do hash collision/bucket mapping; partition không phải một khóa riêng cho từng order.
4. Đổi cách serialize key, dùng custom partitioner hoặc tăng số partitions có thể làm **key cũ chuyển partition** trong các lần gửi mới.
5. Nếu cùng order được publish bởi hai đường producer khác nhau với các key encodings khác nhau (ví dụ `"0012"` và `"12"`), key affinity hỏng.
6. Có cùng partition chưa chứng minh producer phát v1 trước v2 theo business sequence. Phải bảo vệ thứ tự phát event từ nguồn.

### Tăng partitions có thể phá kỳ vọng lịch sử theo key

Giả sử `hash(key) mod 4 = 1` trước khi tăng topic từ 4 lên 8 partitions. Key ấy có thể sang partition khác khi partition count đổi. Event v1/v2 cũ vẫn ở partition 1, event v3 mới có thể vào partition 5. Consumer group có thể đọc v3 và v2 đồng thời; thứ tự business bị phá.

Không nên xem thay số partitions là một thao tác hiệu năng vô hại đối với topic có strict per-key ordering. Các lựa chọn gồm migration topic mới, giai đoạn draining/dual-read có policy, explicit partition routing có version, hoặc downstream version guard đủ mạnh. Phải test tình huống topology thay đổi nếu hệ thống vận hành tính năng này.

### Key affinity cũng có chi phí

Một customer/order “nóng” có nhiều events sẽ tập trung vào một partition. Nếu workload cần xử lý mọi event của cùng aggregate đúng thứ tự, một phần tải không thể song song hóa tùy tiện mà vẫn giữ guarantee ấy. Cần chọn số partitions và aggregate granularity theo throughput thực, tránh lấy random eventId làm key chỉ để “cân bằng hơn” rồi đánh đổi consistency.

## 5. Producer: gửi theo thứ tự chưa đủ nếu cấu hình retry sai

Ngay cả khi một producer gọi:

~~~java
kafkaTemplate.send("orders.events", "O-100", "v1");
kafkaTemplate.send("orders.events", "O-100", "v2");
~~~

Hai lệnh gọi `send` bất đồng bộ không có nghĩa consumer đã nhận hoặc business handler đã xử lý xong. Cần phân biệt send invocation, record append/ack và downstream effects.

### 5.1. Retry có thể đổi thứ tự nếu không có idempotent producer

Một tình huống cổ điển:

~~~text
Producer gửi batch A (v1) tới partition P.
Producer gửi batch B (v2) tới P khi A còn in-flight.

A gặp lỗi có thể retry.
B được broker append thành công.
A retry thành công sau đó.

Broker log có thể thành: v2 → v1.
~~~

Cơ chế **idempotent producer** của Kafka dùng producer ID/sequence number để chống duplicate do retries và duy trì ordering trong những ràng buộc được Kafka client hỗ trợ.

Các cấu hình thường cần xem:

~~~properties
spring.kafka.producer.acks=all
spring.kafka.producer.properties.enable.idempotence=true
spring.kafka.producer.properties.max.in.flight.requests.per.connection=5
spring.kafka.producer.properties.delivery.timeout.ms=120000
~~~

Lưu ý:

- Với idempotence, Kafka yêu cầu các điều kiện tương thích như `acks=all`, retries hợp lệ và `max.in.flight.requests.per.connection` không vượt ngưỡng được Kafka hỗ trợ (thông dụng là tối đa 5). Các default thực tế tùy client version và cấu hình, **đừng chỉ suy ra từ một snippet**.
- `acks=all` là chính sách ack/durability, **không** đồng nghĩa consumer hoàn tất.
- Idempotence bảo vệ **một producer session và các partitions** trong phạm vi protocol; không tự deduplicate hai events nghiệp vụ có `eventId` khác nhau hoặc hai producer instances độc lập.
- Producer failure/restart, split brain hoặc application retry của cùng command vẫn cần event ID/version/idempotency ở application.
- `get()` trên future của send chỉ chờ kết quả publish, không chứng minh thứ tự DB commit hoặc xử lý từ downstream.
- Kafka producer transaction có phạm vi Kafka/consumer offsets tương ứng; PostgreSQL/HTTP side effects cần cơ chế khác.

### 5.2. Lựa chọn khi có nhiều producers cho cùng aggregate

Nếu writer A và writer B cùng update một order, thứ tự Kafka append có thể không tương ứng thứ tự trạng thái business muốn áp. Giải quyết ở **nguồn**:

- Dùng transaction/locking hoặc optimistic concurrency control để cấp `aggregateVersion` tuần tự hợp lệ.
- Đảm bảo outbox event đi cùng transaction thay đổi trạng thái.
- Xây publisher strategy không đảo sự kiện của cùng aggregate.
- Consumer không chỉ tin “record mới poll sau” mà còn check version/business transition.
- Với nhiều hệ nguồn, cần xác định một authority cấp sequence hoặc protocol merge; Kafka partition key không tự tạo business total order.

## 6. Consumer group: mỗi partition có chủ xử lý trong group, không có thứ tự toàn group

Trong một Kafka consumer group ổn định, mỗi partition thường được gán cho **một consumer member** của group ở một thời điểm. Nếu topic có 3 partitions, group có 5 consumer instances, ít nhất 2 instances có thể không có partition nào. Tăng listener concurrency từ 1 lên 20 khi topic có 3 partitions không thể làm 20 instances xử lý đồng thời **cùng một partition** một cách bình thường.

~~~mermaid
flowchart LR
    P0["Partition 0"] --> C0["Consumer A"]
    P1["Partition 1"] --> C1["Consumer B"]
    P2["Partition 2"] --> C2["Consumer C"]
    C0 --> DB[("PostgreSQL")]
    C1 --> DB
    C2 --> DB
~~~

**Tuy nhiên:**

- Hai partitions có thể được xử lý song song, và thứ tự hoàn thành giữa A/B/C không được broker cam kết.
- Một consumer member có thể sở hữu nhiều partitions và poll records từ nhiều partitions; không nên suy ra tất cả records trong batch có global ordering.
- Rebalance có thể thu hồi và gán lại partition; work-in-progress, offset commits và duplicate có thể phát sinh từ crash/timeout/ownership chuyển giao.
- Nếu listener offload work tới executor rồi **trả thành công trước khi job kết thúc**, Kafka container có thể advance/ack offsets trong khi side effect chưa commit.
- Với consumer group khác, cùng event có thể được xử lý ở tiến độ khác; không đồng bộ thời điểm giữa microservices.

### Spring Kafka concurrency

~~~properties
spring.kafka.listener.concurrency=3
spring.kafka.consumer.enable-auto-commit=false
spring.kafka.listener.ack-mode=record
spring.kafka.consumer.auto-offset-reset=earliest
~~~

Với listener container phù hợp, concurrency 3 có thể tạo tối đa 3 consumer threads, mỗi thread xử lý các partitions được assign. `ack-mode=record` là một lựa chọn commit sau mỗi record được listener xử lý thành công; commit offset về Kafka có thể là async/sync tùy container config, và **không tự nằm trong PostgreSQL transaction**.

Đừng gọi property `concurrency=3` là “mỗi order sẽ có 3 threads”. Mỗi record từ cùng partition trong synchronous listener thường được invoke tuần tự trên một consumer thread, trong khi partitions khác có thể xử lý song song.

## 7. Điểm dễ làm hỏng thứ tự: listener giao việc cho executor

Ví dụ phản tác dụng:

~~~java
@KafkaListener(topics = "orders.events", groupId = "orders-read-model")
void onEvent(OrderEvent event) {
    executor.submit(() -> projectionService.apply(event));
    // Trả khỏi listener ngay, mặc dù DB update chưa hoàn tất.
}
~~~

Nếu listener container tin method đã xử lý thành công khi nó return, offset có thể được ghi nhận trong khi worker chưa làm xong. Ngoài rủi ro mất event khi process crash, các jobs trên thread pool có thể hoàn tất sai thứ tự cho cùng aggregate.

Cách an toàn cho một consumer đơn giản:

~~~java
@KafkaListener(
    topics = "orders.events",
    groupId = "orders-read-model"
)
public void onEvent(String payload) {
    OrderEvent event = objectMapper.readValue(
        payload, OrderEvent.class
    );
    projectionService.applySynchronously(event);
    // Chỉ return khi local DB transaction đã hoàn tất.
}
~~~

Đoạn trên là **mẫu thiết kế**: `objectMapper` và `projectionService` là dependencies của bean, exception parsing cần được Spring Kafka error handler xử lý, và offset commit policy phải được cấu hình phù hợp. Không copy method thiếu try/catch checked exception vào class mà kỳ vọng compile nguyên trạng; một triển khai thật có thể khai báo throws, mapping lỗi hoặc dùng message converter.

Nếu throughput buộc phải song song hóa trong cùng partition, cần **keyed/striped executor** hoặc pipeline có serialization theo aggregate, kết hợp ack coordination, backpressure, xử lý lỗi và rebalance. Đây là một kiến trúc riêng, không thể tạo guarantee chỉ bằng `CompletableFuture.runAsync`.

### Quy tắc về async completion

Nếu event v2 của cùng order phải chờ v1, concurrency controller phải giữ trật tự **completion/commit**, không chỉ bắt đầu v1 trước. Một queue có thứ tự theo key có thể giúp, nhưng nếu v1 fail, phải có policy rõ: block v2, retry v1, hoặc xử lý event theo absolute version/snapshot có thể bỏ qua v1 an toàn.

## 8. Failure/retry/DLT: lỗi một record làm thứ tự thế nào?

Giả sử partition P lưu:

~~~text
offset 100: order O-100 v1
offset 101: order O-100 v2
offset 102: order O-100 v3
~~~

Consumer fail khi xử lý offset 101. Có nhiều chính sách:

| Chính sách | Điều xảy ra | Hệ quả ordering |
| --- | --- | --- |
| **Blocking retry** | Giữ/seek lại offset 101 trước khi tiếp 102 | Có thể duy trì áp dụng v2 trước v3, nhưng partition bị chậm |
| **Non-blocking retry topic** | Chuyển v2 sang retry topic, main consumer tiến tới v3 | v3 có thể áp trước v2; per-aggregate order không còn mặc định |
| **DLT sau số lần retry** | v2 được đưa dead-letter, main topic tiếp 102 | Có khoảng trống; muốn replay cần policy về version và state |
| **Skip và commit** | Bỏ 101, tiếp 102 | Dễ mất business effect nếu v2 là delta bắt buộc |
| **Pause partition** | Dừng nhận thêm trong partition khi xử lý lỗi | Giữ ranh giới nhưng giảm throughput |
| **Quarantine aggregate** | Chặn riêng O-100, cho các keys khác tiến | Cần queue/state phức tạp và kiểm soát ack |

Spring Kafka có `DefaultErrorHandler`/retry mechanisms và `DeadLetterPublishingRecoverer`, nhưng **việc đưa một record vào DLT không đồng nghĩa consumer đã áp dụng toàn bộ business transitions theo thứ tự**. DLT là nơi lưu lỗi để xử lý tiếp, không phải chứng minh tính đúng đắn dữ liệu downstream.

### Một ví dụ sai thường gặp

~~~text
v1 SUCCESS → projection CREATED.
v2 FAIL, chuyển retry topic.
v3 SUCCESS → projection SHIPPED.
v2 RETRY LATER → projection PAID.      (sai nếu overwrite vô điều kiện)
~~~

Có thể sửa bằng version-aware projection nếu event chứa **full state snapshot** (v3 mới hơn, không cho v2 ghi lùi), nhưng nếu event là `StockDecreasedBy(5)` hoặc `MoneyDebited(100)` thì v2 không được tùy tiện bỏ qua. Tính đúng đắn phụ thuộc semantics của event.

### Policy cần hỏi trước khi chọn retry

1. Event biểu diễn *trạng thái tuyệt đối* hay *biến đổi cộng dồn*?
2. Có `aggregateVersion`/sequence liên tục, có thể detect gap không?
3. Side effect có idempotent không, và duplicate xử lý ra sao?
4. Có thể giữ một partition chờ một event lỗi bao lâu?
5. Khi DLT/replay, version cũ có còn hợp lệ không?
6. Kafka offset ack có được commit **sau** khi PostgreSQL side effect thành công?
7. Khi consumer rebalance, work đang chạy được dừng/tiếp nhận thế nào?

## 9. Event version, idempotency và thứ tự business

Một record nên có metadata độc lập với Kafka offset:

~~~json
{
  "eventId": "evt-7af8",
  "aggregateId": "order-O-100",
  "aggregateVersion": 3,
  "eventType": "OrderStateChanged",
  "state": "SHIPPED",
  "occurredAt": "2026-12-12T10:15:00Z",
  "schemaVersion": 1
}
~~~

Các trường có mục đích khác nhau:

- `eventId`: deduplicate một **logical event** khi broker giao lại.
- `aggregateId`: grouping key/partition key, ownership và lookup projection.
- `aggregateVersion`: **thứ tự logic của thay đổi** trên một aggregate, nếu được cấp tuần tự trong transaction.
- `occurredAt`: thời gian domain ghi nhận, không phải công cụ ordering đủ mạnh vì clock có thể lệch hoặc trùng.
- `schemaVersion`: phiên bản **hợp đồng payload**, không phải business sequence.
- Kafka offset: thứ tự append của một partition, không nên làm business aggregate version.

### Full-state event khác delta event

Ví dụ full-state:

~~~json
{"aggregateId":"O-100","aggregateVersion":3,"state":"SHIPPED"}
~~~

Nếu projection đang ở v1 mà nhận v3 trước v2, nó có thể cập nhật thẳng lên SHIPPED **nếu** business contract quy định v3 chứa toàn bộ trạng thái cần cho projection. Khi v2 tới muộn, bỏ qua v2 bằng version guard.

Ví dụ delta:

~~~json
{"aggregateId":"O-100","aggregateVersion":3,"stockDecreasedBy":2}
~~~

Nếu projection chưa áp v2, áp v3 ngay có thể làm thiếu delta. Với delta events, thường phải chờ version kế tiếp, replay history hoặc thiết kế riêng đảm bảo cộng dồn chính xác và deduplicate. Không dùng quy tắc “last write wins” cho tiền, tồn kho hoặc tác động không thể đảo ngược một cách tùy tiện.

### Bảng trạng thái cập nhật full-state projection

| Projection hiện tại | Event đến | Quy tắc áp dụng | Kết quả |
| --- | --- | --- | --- |
| Chưa có | v1 CREATED | Insert | v1 CREATED |
| v1 CREATED | v2 PAID | Version mới hơn | v2 PAID |
| v2 PAID | v2 PAID duplicate | Ignore/no-op | v2 PAID |
| v3 SHIPPED | v2 PAID late | Reject/no-op | v3 SHIPPED |
| v1 CREATED | v3 SHIPPED | Có thể apply nếu snapshot đầy đủ | v3 SHIPPED |
| v1 CREATED | v3 delta | Không tự apply an toàn | Chờ gap/replay |

**Version không tự bảo vệ business correctness** nếu nguồn không cấp version đúng, có version gap không xử lý, hoặc record mang payload không đủ để apply độc lập.

## 10. Transactional outbox: bảo toàn ý định phát, chưa bảo toàn mọi thứ tự

Một cách làm dễ mất event:

~~~text
1. UPDATE orders trong PostgreSQL.
2. COMMIT.
3. kafkaTemplate.send(...).
4. Process crash trước bước 3.
→ DB đổi nhưng Kafka không có event.
~~~

Hoặc ngược lại:

~~~text
1. kafkaTemplate.send(...).
2. Kafka ack.
3. UPDATE orders.
4. PostgreSQL rollback.
→ Downstream nhận event của thay đổi không được commit.
~~~

**Transactional outbox** đặt thay đổi domain và bản ghi sự kiện vào **cùng PostgreSQL transaction**:

~~~mermaid
flowchart LR
    API["OrderService"] --> TX["PostgreSQL transaction"]
    TX --> ORDER[("orders")]
    TX --> OUTBOX[("outbox_events")]
    OUTBOX --> PUB["Publisher hoặc CDC"]
    PUB --> KAFKA[("Kafka orders.events")]
    KAFKA --> PROJ["Projection consumer"]
    PROJ --> READDB[("Read model PostgreSQL")]
~~~

Điều outbox cung cấp:

- Nếu DB rollback, không có committed outbox event.
- Nếu DB commit, ý định phát event được lưu bền.
- Publisher có thể retry sau crash, vì outbox row vẫn còn cho tới khi được đánh dấu/ack theo policy.

Nhưng outbox **không tự đảm bảo**:

- Publish đúng một lần lên Kafka (publisher có thể gửi lại sau broker ack rồi crash trước mark-published).
- Publish events theo `aggregateVersion` nếu nhiều publisher workers claim rows không điều phối.
- Đúng thứ tự business nếu hai transactions cùng aggregate cấp version sai.
- Consumer side effects chỉ xảy ra một lần trong PostgreSQL khác hoặc dịch vụ HTTP.
- Không có event version gap trong dữ liệu nguồn.

### Outbox ID tăng không phải đồng hồ commit

Hai transactions có thể cấp identity/sequence ID trước rồi commit theo thứ tự khác. Vì vậy, `ORDER BY outbox.id` không phải lúc nào cũng bằng **thứ tự commit** của thay đổi domain. Nếu business cần trình tự per aggregate, hãy dùng version được cấp bằng optimistic locking/row locking trong transaction, rồi thiết kế outbox publisher/CDC phù hợp và consumer kiểm tra sequence.

### Đừng quét outbox bằng offset khi filter thay đổi

Phản ví dụ:

~~~sql
SELECT *
FROM outbox_events
WHERE published = false
ORDER BY id
LIMIT 100 OFFSET 100;
~~~

Nếu batch trước đã được đánh dấu `published=true`, tập filter thu nhỏ; tăng OFFSET có thể bỏ sót event. Dùng claim/lease pattern, seek phù hợp hoặc CDC, luôn thiết kế idempotency/recovery. `FOR UPDATE SKIP LOCKED` hữu ích với nhiều publishers nhưng có thể làm worker bỏ qua row đang khóa và publish event sau trước — không có FIFO tuyệt đối. Nếu cần **per-aggregate event order**, còn phải điều phối theo aggregate và checkpoint/version.

## 11. Schema mẫu: order, outbox, projection và processed-event ID

Giả sử một service tạo/cập nhật đơn hàng trong PostgreSQL, ghi event trong cùng transaction, rồi một publisher chuyển outbox sang Kafka. Consumer cập nhật một read model khác. Ví dụ chỉ mô tả **full-state events**; nếu sự kiện là delta, quy tắc xử lý gap sẽ nghiêm ngặt hơn.

~~~java
public record OrderStateEvent(
    String eventId,
    String orderId,
    long aggregateVersion,
    String state
) {}
~~~

Schema PostgreSQL minh họa (nên được áp dụng qua Flyway/Liquibase migration thật):

~~~sql
CREATE TABLE orders (
    order_id VARCHAR(100) PRIMARY KEY,
    aggregate_version BIGINT NOT NULL DEFAULT 0,
    state VARCHAR(30) NOT NULL
);

CREATE TABLE outbox_events (
    event_id VARCHAR(100) PRIMARY KEY,
    order_id VARCHAR(100) NOT NULL REFERENCES orders(order_id),
    aggregate_version BIGINT NOT NULL,
    event_type VARCHAR(60) NOT NULL,
    payload JSONB NOT NULL,
    published BOOLEAN NOT NULL DEFAULT FALSE,
    UNIQUE (order_id, aggregate_version)
);

CREATE TABLE order_projection (
    order_id VARCHAR(100) PRIMARY KEY,
    aggregate_version BIGINT NOT NULL,
    state VARCHAR(30) NOT NULL
);

CREATE TABLE processed_event_ids (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(100) NOT NULL,
    aggregate_id VARCHAR(100) NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);

CREATE INDEX idx_processed_event_aggregate
    ON processed_event_ids(aggregate_id);
~~~

- `orders.aggregate_version` là business sequence do source transaction cấp, không phải Kafka offset.
- `outbox_events` lưu ý định phát event bền cùng update; unique `(order_id,aggregate_version)` phù hợp giả định một event trên mỗi transition.
- `order_projection` chứa state mới nhất consumer đã áp và version tương ứng.
- `processed_event_ids` chống side effect lặp khi cùng logical `eventId` bị giao lại.
- Không đặt order/customer `IT-...` trong migration sản phẩm; fixture test tạo riêng và cleanup theo owner.

### 11.1. Command cập nhật state và outbox atomically

~~~java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderStateCommandService {

    private final JdbcTemplate jdbc;
    private final ObjectMapper json;

    public OrderStateCommandService(
            JdbcTemplate jdbc, ObjectMapper json) {
        this.jdbc = jdbc;
        this.json = json;
    }

    @Transactional
    public void changeState(
            String orderId, long expectedVersion,
            String nextState) {

        // Authorization và business transition phải được
        // kiểm tra ở tầng ứng dụng trước UPDATE.
        int changed = jdbc.update(
            """
            UPDATE orders
            SET state = ?,
                aggregate_version = aggregate_version + 1
            WHERE order_id = ?
              AND aggregate_version = ?
            """,
            nextState, orderId, expectedVersion
        );

        if (changed != 1) {
            throw new IllegalStateException(
                "Order not found or optimistic version conflict"
            );
        }

        long version = expectedVersion + 1;
        String eventId = UUID.randomUUID().toString();
        OrderStateEvent event = new OrderStateEvent(
            eventId, orderId, version, nextState
        );

        final String payload;
        try {
            payload = json.writeValueAsString(event);
        } catch (JsonProcessingException ex) {
            throw new IllegalStateException(
                "Cannot serialize outbox event", ex
            );
        }

        jdbc.update(
            """
            INSERT INTO outbox_events(
                event_id, order_id, aggregate_version,
                event_type, payload
            ) VALUES (
                ?, ?, ?, 'OrderStateChanged', CAST(? AS jsonb)
            )
            """,
            eventId, orderId, version, payload
        );
    }
}
~~~

Vì update aggregate và insert outbox nằm trong **cùng Spring-managed PostgreSQL transaction**, lỗi insert hoặc serialize ném runtime exception sẽ rollback cả transaction. Điều kiện optimistic version giúp tránh hai writers đều thành công với cùng version kỳ vọng; nó không tự sắp thứ tự publish của **nhiều outbox publisher workers**.

**Giới hạn:** code chưa triển khai state machine hợp lệ, HTTP controller, event publisher, authorization hoặc Kafka transactions. Nó chỉ minh họa cách cấp aggregateVersion và lưu event **trong cùng DB transaction**.

## 12. Consumer Spring Kafka: version guard và idempotency trong PostgreSQL

Listener synchronous nhận Kafka record, xác nhận key trùng `orderId`, parse payload và gọi một service transaction để cập nhật projection. Không offload sang executor rồi trả success trước khi DB commit.

### 12.1. Listener giữ thứ tự processing trong partition

~~~java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.Objects;
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

@Component
public class OrderProjectionListener {

    private final ObjectMapper json;
    private final OrderProjectionService projection;

    public OrderProjectionListener(
            ObjectMapper json,
            OrderProjectionService projection) {
        this.json = json;
        this.projection = projection;
    }

    @KafkaListener(
        topics = "orders.events",
        groupId = "orders-read-model"
    )
    public void onEvent(ConsumerRecord<String, String> record) {
        final OrderStateEvent event;
        try {
            event = json.readValue(
                record.value(), OrderStateEvent.class
            );
        } catch (JsonProcessingException ex) {
            throw new IllegalArgumentException(
                "Invalid event JSON", ex
            );
        }

        if (!Objects.equals(record.key(), event.orderId())) {
            throw new IllegalArgumentException(
                "Message key must match aggregateId"
            );
        }

        projection.apply(event);
        // Chỉ return sau khi transaction của projection hoàn tất.
    }
}
~~~

### 12.2. Một transaction bảo vệ dedup và version

~~~java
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
    public void apply(OrderStateEvent event) {
        if (event.eventId() == null
                || event.eventId().isBlank()
                || event.orderId() == null
                || event.orderId().isBlank()
                || event.aggregateVersion() <= 0) {
            throw new IllegalArgumentException(
                "Invalid event identity or version"
            );
        }

        int inserted = jdbc.update(
            """
            INSERT INTO processed_event_ids(
                consumer_name, event_id, aggregate_id
            ) VALUES ('orders-read-model', ?, ?)
            ON CONFLICT (consumer_name, event_id) DO NOTHING
            """,
            event.eventId(), event.orderId()
        );

        if (inserted == 0) {
            return; // Duplicate của cùng logical eventId.
        }

        jdbc.update(
            """
            INSERT INTO order_projection(
                order_id, aggregate_version, state
            ) VALUES (?, ?, ?)
            ON CONFLICT (order_id)
            DO UPDATE SET
                aggregate_version = EXCLUDED.aggregate_version,
                state = EXCLUDED.state
            WHERE order_projection.aggregate_version
                  < EXCLUDED.aggregate_version
            """,
            event.orderId(),
            event.aggregateVersion(),
            event.state()
        );
    }
}
~~~

Đây là một **full-state projection**: nếu v3 SHIPPED tới trước v2 PAID, projection có thể lên v3; v2 tới muộn không ghi lùi nhờ điều kiện version. Với duplicate cùng `eventId`, insert processed ID thất bại vì unique constraint và xử lý trở thành no-op. Nếu transaction projection lỗi, insert processed ID rollback cùng update.

Với **delta event**, không được dùng phiên bản này để “skip mọi event cũ” một cách tùy tiện. Ví dụ `MoneyDebited(500)` cần đảm bảo mỗi delta được áp đúng một lần, có sequence continuity và recovery khi thiếu event. Full snapshot và delta có hợp đồng ordering khác nhau.

### 12.3. Ack offset sau thành công vẫn có cửa sổ duplicate

~~~properties
spring.kafka.consumer.enable-auto-commit=false
spring.kafka.listener.ack-mode=record
spring.kafka.consumer.auto-offset-reset=earliest

# Nếu producer sử dụng Kafka transactions:
spring.kafka.consumer.properties.isolation.level=read_committed
~~~

Với listener xử lý synchronous và Spring Kafka container config phù hợp, record được ack sau khi listener return thành công. Tuy nhiên, **PostgreSQL commit và Kafka offset commit không atomic**:

~~~text
Kafka giao offset 100.
Consumer ghi projection + processed ID và DB COMMIT.
Process crash trước khi commit Kafka offset.
Restart nhận lại offset 100.
processed_event_ids nhận ra duplicate, no-op.
Kafka offset được commit sau lần xử lý thành công.
~~~

Đây là at-least-once delivery cùng idempotent DB side effect, **không phải exactly-once delivery end-to-end**.

Một lỗi khác:

~~~java
// PHẢN VÍ DỤ: nuốt lỗi rồi return bình thường.
@KafkaListener(topics = "orders.events")
void consume(String body) {
    try {
        service.apply(body);
    } catch (Exception ex) {
        log.warn("Cannot apply event", ex);
        // Container có thể coi record đã xử lý!
    }
}
~~~

Lỗi không được phép biến thành “success” trừ khi business policy xác định rõ record có thể bỏ qua. Dùng error handler/backoff/DLT phù hợp và kiểm tra việc advance offset cùng hậu quả version gap.

## 13. JUnit + Kafka Testcontainers: kiểm chứng thứ tự thực trong broker

Không nên kiểm tra thứ tự Kafka bằng cách mock `KafkaTemplate` rồi assert hai lệnh gọi theo thứ tự. Điều đó chỉ chứng minh **lệnh send được gọi**, không xác minh partition log, offset hay delivery. Với test ordering thuộc broker, hãy dùng Kafka thật trong Testcontainers.

### 13.1. Topic riêng hai partitions, producer và consumer thật

Ví dụ dùng JUnit Jupiter, AssertJ, Apache Kafka Java clients và **KafkaContainer API của Testcontainers 1.x**. Với Testcontainers 2.x, module/container class có thể chuyển sang `org.testcontainers.kafka.ConfluentKafkaContainer`; chọn dependency tương thích image và phiên bản dự án.

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Properties;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

import org.apache.kafka.clients.admin.AdminClient;
import org.apache.kafka.clients.admin.AdminClientConfig;
import org.apache.kafka.clients.admin.NewTopic;
import org.apache.kafka.clients.consumer.ConsumerConfig;
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.clients.consumer.KafkaConsumer;
import org.apache.kafka.clients.producer.KafkaProducer;
import org.apache.kafka.clients.producer.ProducerConfig;
import org.apache.kafka.clients.producer.ProducerRecord;
import org.apache.kafka.common.TopicPartition;
import org.apache.kafka.common.serialization.StringDeserializer;
import org.apache.kafka.common.serialization.StringSerializer;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.KafkaContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
class KafkaPartitionOrderingIT {

    @Container
    static final KafkaContainer kafka =
        new KafkaContainer(DockerImageName.parse(
            "confluentinc/cp-kafka:7.6.1"
        ));

    @Test
    void ordersRecordsByOffsetInsideEachPartition()
            throws Exception {

        String topic = "it-ordering-" + UUID.randomUUID();

        try (AdminClient admin = AdminClient.create(Map.of(
                AdminClientConfig.BOOTSTRAP_SERVERS_CONFIG,
                kafka.getBootstrapServers()))) {

            admin.createTopics(
                List.of(new NewTopic(topic, 2, (short) 1))
            ).all().get(15, TimeUnit.SECONDS);
        }

        Properties producerConfig = new Properties();
        producerConfig.put(
            ProducerConfig.BOOTSTRAP_SERVERS_CONFIG,
            kafka.getBootstrapServers()
        );
        producerConfig.put(
            ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
            StringSerializer.class.getName()
        );
        producerConfig.put(
            ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
            StringSerializer.class.getName()
        );
        producerConfig.put(ProducerConfig.ACKS_CONFIG, "all");
        producerConfig.put(
            ProducerConfig.ENABLE_IDEMPOTENCE_CONFIG, true
        );

        try (KafkaProducer<String, String> producer =
                 new KafkaProducer<>(producerConfig)) {

            for (int version = 1; version <= 3; version++) {
                // Ép partition để kiểm tra broker ordering;
                // đây chưa phải test partitioner production.
                producer.send(new ProducerRecord<>(
                    topic, 0, "order-A", "A-v" + version
                )).get(10, TimeUnit.SECONDS);
                producer.send(new ProducerRecord<>(
                    topic, 1, "order-B", "B-v" + version
                )).get(10, TimeUnit.SECONDS);
            }
        }

        Properties consumerConfig = new Properties();
        consumerConfig.put(
            ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG,
            kafka.getBootstrapServers()
        );
        consumerConfig.put(
            ConsumerConfig.GROUP_ID_CONFIG,
            "it-group-" + UUID.randomUUID()
        );
        consumerConfig.put(
            ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
            StringDeserializer.class.getName()
        );
        consumerConfig.put(
            ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
            StringDeserializer.class.getName()
        );
        consumerConfig.put(
            ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, false
        );

        TopicPartition p0 = new TopicPartition(topic, 0);
        TopicPartition p1 = new TopicPartition(topic, 1);

        Map<Integer, List<String>> values = new HashMap<>();
        values.put(0, new ArrayList<>());
        values.put(1, new ArrayList<>());

        try (KafkaConsumer<String, String> consumer =
                 new KafkaConsumer<>(consumerConfig)) {

            consumer.assign(List.of(p0, p1));
            consumer.seekToBeginning(List.of(p0, p1));

            Instant deadline = Instant.now().plusSeconds(15);

            while (values.get(0).size() + values.get(1).size() < 6
                    && Instant.now().isBefore(deadline)) {
                for (ConsumerRecord<String, String> record :
                        consumer.poll(Duration.ofMillis(250))) {
                    values.get(record.partition()).add(record.value());
                }
            }
        }

        assertThat(values.get(0))
            .containsExactly("A-v1", "A-v2", "A-v3");
        assertThat(values.get(1))
            .containsExactly("B-v1", "B-v2", "B-v3");

        // KHÔNG assert interleaving toàn topic:
        // [A-v1, B-v1, A-v2, B-v2, ...].
    }
}
~~~

### 13.2. Kết luận và giới hạn

Bài test chứng minh Kafka broker đã append/read records theo order được gửi **trong mỗi partition**. Nó không chứng minh một global order xuyên partitions, cũng chưa kiểm tra Spring `@KafkaListener`, database transaction hoặc key hashing mặc định.

Topic test có UUID riêng, consumer group riêng và port động từ Testcontainers. Không cần dùng `Thread.sleep`; poll tới deadline rồi assert kết quả. Trong một suite thật, tránh cấu hình topic dùng chung giữa tests nếu có code cleanup/retention/reassignment gây tranh chấp.

### 13.3. Kiểm tra key affinity là test khác

Trong test trên, partition được chỉ định trực tiếp. Để xác minh ứng dụng giữ sự kiện của cùng `orderId` trong một partition, gửi **không chỉ định partition**:

~~~java
var first = producer.send(new ProducerRecord<>(
    topic, "O-100", "event-v1"
)).get(10, TimeUnit.SECONDS);

var second = producer.send(new ProducerRecord<>(
    topic, "O-100", "event-v2"
)).get(10, TimeUnit.SECONDS);

assertThat(first.partition()).isEqualTo(second.partition());
~~~

Phải chạy bằng **serializer/partitioner/topology đúng như production** và giữ partition count ổn định. Nếu tăng số partitions hoặc đổi key bytes, affinity có thể đổi. Đừng dùng test explicit partition ở phần trước để kết luận hash partitioner của ứng dụng hoạt động đúng.

## 14. Spring Boot + Kafka và PostgreSQL Testcontainers: bảo vệ projection

Một test cao hơn phải đi qua Spring Kafka listener thật và PostgreSQL thật. Mục tiêu không phải đoán order broker tự đảo records mà là **chủ động phát version out-of-order** rồi chứng minh version guard giữ read model đúng.

~~~mermaid
flowchart LR
    T["JUnit KafkaTemplate"] --> K[("Kafka Testcontainers")]
    K --> L["Spring @KafkaListener"]
    L --> S["OrderProjectionService @Transactional"]
    S --> P[("PostgreSQL Testcontainers")]
    P --> T
~~~

### 14.1. Cấu hình topic và serializer

Nếu application có quyền tạo topic trong môi trường test:

~~~java
import org.apache.kafka.clients.admin.NewTopic;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.kafka.config.TopicBuilder;

@Configuration
class OrderEventTopicConfiguration {
    @Bean
    NewTopic ordersEvents() {
        return TopicBuilder.name("orders.events")
            .partitions(2)
            .replicas(1)
            .build();
    }
}
~~~

Production có thể quản lý topic bằng Terraform/IaC/Kafka platform; việc tạo topic trong test **không phải lệnh thay đổi production topology**.

~~~properties
spring.kafka.producer.key-serializer=org.apache.kafka.common.serialization.StringSerializer
spring.kafka.producer.value-serializer=org.apache.kafka.common.serialization.StringSerializer
spring.kafka.consumer.key-deserializer=org.apache.kafka.common.serialization.StringDeserializer
spring.kafka.consumer.value-deserializer=org.apache.kafka.common.serialization.StringDeserializer
spring.kafka.consumer.enable-auto-commit=false
spring.kafka.consumer.auto-offset-reset=earliest
spring.kafka.listener.ack-mode=record
spring.kafka.listener.concurrency=2
~~~

### 14.2. JUnit kiểm tra v3 không bị v2 tới sau ghi lùi

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import com.fasterxml.jackson.databind.ObjectMapper;
import java.time.Duration;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.KafkaContainer;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
@SpringBootTest(properties = {
    "spring.kafka.listener.ack-mode=record",
    "spring.kafka.consumer.enable-auto-commit=false"
})
class OrderProjectionConsumerIT {

    @Container
    static final KafkaContainer kafka =
        new KafkaContainer(DockerImageName.parse(
            "confluentinc/cp-kafka:7.6.1"
        ));

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void dependencies(DynamicPropertyRegistry registry) {
        registry.add("spring.kafka.bootstrap-servers",
            kafka::getBootstrapServers);
        registry.add("spring.datasource.url",
            postgres::getJdbcUrl);
        registry.add("spring.datasource.username",
            postgres::getUsername);
        registry.add("spring.datasource.password",
            postgres::getPassword);
    }

    @Autowired KafkaTemplate<String, String> producer;
    @Autowired JdbcTemplate jdbc;
    @Autowired ObjectMapper json;

    private String orderId;

    private void send(String eventId, long version, String state)
            throws Exception {

        OrderStateEvent event = new OrderStateEvent(
            eventId, orderId, version, state
        );

        producer.send(
            "orders.events",
            orderId,
            json.writeValueAsString(event)
        ).get(10, TimeUnit.SECONDS);
    }

    @Test
    void olderLateEventCannotOverwriteNewerProjection()
            throws Exception {
        orderId = "it-order-" + UUID.randomUUID();

        // Kafka append order = v1, v3, v2 đúng như send.
        // Business aggregateVersion deliberately out-of-order.
        send("evt-" + UUID.randomUUID(), 1, "CREATED");
        send("evt-" + UUID.randomUUID(), 3, "SHIPPED");
        send("evt-" + UUID.randomUUID(), 2, "PAID");

        await().atMost(Duration.ofSeconds(20))
            .untilAsserted(() -> {
                var rows = jdbc.query(
                    """
                    SELECT aggregate_version, state
                    FROM order_projection WHERE order_id = ?
                    """,
                    (rs, rowNum) -> new Object[] {
                        rs.getLong("aggregate_version"),
                        rs.getString("state")
                    },
                    orderId
                );

                assertThat(rows).hasSize(1);
                assertThat(rows.get(0)[0]).isEqualTo(3L);
                assertThat(rows.get(0)[1]).isEqualTo("SHIPPED");

                Long processedCount = jdbc.queryForObject(
                    """
                    SELECT COUNT(*) FROM processed_event_ids
                    WHERE aggregate_id = ?
                    """,
                    Long.class, orderId
                );
                assertThat(processedCount).isEqualTo(3L);
            });
    }

    @AfterEach
    void cleanupOwnedProjection() {
        if (orderId != null) {
            jdbc.update(
                "DELETE FROM processed_event_ids WHERE aggregate_id = ?",
                orderId
            );
            jdbc.update(
                "DELETE FROM order_projection WHERE order_id = ?",
                orderId
            );
        }
    }
}
~~~

### 14.3. Vì sao cần chờ cả ba events đã được xử lý?

`KafkaTemplate.send(...).get()` chỉ chờ Kafka broker ack, không chứng minh listener đã ghi DB. Nếu chỉ assert projection version 3 sau event v3, test có thể **kết thúc trước khi event v2 xử lý**, nên chưa chứng minh stale version không ghi lùi.

`await().untilAsserted(...)` kiểm tra projection còn v3 đồng thời processed count = 3 cho **chính orderId**. Khi listener synchronous và transactions như phần 12, điều này chứng minh mọi logical event trong test đã đi qua handler, không phụ thuộc sleep đoán mò.

### 14.4. Phạm vi và lifecycle

- Ví dụ cần schema migration, listener/service phần 12, Spring Kafka Admin config và ObjectMapper.
- `KafkaContainer` thuộc Testcontainers 1.x; với 2.x cần chọn package/module tương thích.
- `@DirtiesContext(AFTER_CLASS)` giúp tránh cached Spring context trỏ tới container đã dừng, nhưng có chi phí.
- Bài test chưa đi qua inbound API hoặc outbox publisher; nó **không** tự chứng minh nguồn phát v1/v2/v3 đúng.
- Topic/group trong ví dụ tĩnh; nếu chạy nhiều test contexts song song trên cùng cluster, dùng tên topic/group theo suite hoặc container riêng để tránh consumer groups cạnh tranh không chủ đích.
- Khi test fail giữa chừng, listener có thể vẫn xử lý; cần tài nguyên disposable hoặc shutdown listener trước cleanup nếu có fault injection/async work.
- Event đây là full-state snapshot; với delta, cùng cách skip version cũ sẽ không còn đúng.

## 15. Duplicate, event gap và hai kiểu consumer khác nhau

Một hệ thống at-least-once cần chịu được **cùng eventId giao lại**, nhưng quyết định xử lý **version gap** phụ thuộc loại payload.

### 15.1. Duplicate event phải được kiểm tra ở DB, không chỉ verify số lần callback

Kịch bản:

~~~text
offset 10: eventId=e1, order=O-100, version=1, state=CREATED
offset 11: eventId=e1, order=O-100, version=1, state=CREATED

Consumer nhận cả hai messages.
processed_event_ids chỉ nên có một row e1.
order_projection chỉ có state CREATED/version 1.
Không phát hai email, không trừ tồn kho hai lần.
~~~

Trong test thực, nên gửi cả hai records qua Kafka và chờ một **barrier record** sau chúng trong cùng partition/aggregate để biết duplicate cũng đã được consumer đi qua. Chỉ assert bảng `processed_event_ids` có 1 row **ngay sau lần gửi đầu** chưa chứng minh message thứ hai đã được xử lý.

Với side effect ngoài PostgreSQL, một dedup table trong DB chưa chắc bảo vệ nếu handler đã gọi HTTP/email trước khi ghi dedup row rồi crash. Có thể cần inbox/outbox, idempotency key ở provider, transaction staging hoặc command/result state machine.

### 15.2. Version gap là tín hiệu cần phân loại

| State đã áp | Event tới | Full-state snapshot | Delta/balance event |
| --- | --- | --- | --- |
| v1 | v2 | Áp v2 | Áp v2 nếu ID chưa thấy |
| v1 | v3, thiếu v2 | Có thể áp v3 nếu snapshot đủ | Không áp ngay; cần v2/reconcile |
| v3 | v2 late | Bỏ qua v2 | Không thể chỉ bỏ nếu v2 chưa từng áp |
| v3 | v3 duplicate | Bỏ qua | Chống duplicate bằng event ID/version |
| Chưa có | v5 | Chỉ áp nếu v5 đủ tự mô tả | Cần bootstrap/snapshot trước |
| v3 | v4 của aggregate khác | Xử lý độc lập | Xử lý độc lập nhưng theo key scope |

Ví dụ SQL cho **delta phải đúng version liền kề**:

~~~sql
UPDATE aggregate_totals
SET amount_minor = amount_minor + :delta,
    applied_version = :incoming_version
WHERE aggregate_id = :aggregate_id
  AND applied_version = :incoming_version - 1;
~~~

Nếu affected rows = 0, phải phân biệt duplicate/late, gap, aggregate chưa tồn tại và conflict. Không tự commit Kafka offset như thành công cho một missing delta rồi hy vọng event sau tự sửa số dư. Có thể pause/quarantine aggregate, replay, rebuild từ source snapshot hoặc báo lỗi để xử lý có kiểm soát.

### 15.3. Idempotency phải gắn với business action

- Kafka offset là vị trí trong log, **không** phải logical business event ID.
- `eventId` giúp nhận ra một event bị publish/deliver nhiều lần.
- `aggregateVersion` xác định thứ tự trạng thái của cùng aggregate.
- `idempotencyKey` của HTTP payment/fulfillment có thể trùng với command ID, nhưng không mặc định giống event ID.
- Với update absolute state, version guard có thể đủ cho projection; với hoạt động tài chính, phải bổ sung ledger/inbox uniqueness và reconciliation phù hợp.

**Test cần assert kết quả nghiệp vụ** (số dư, state, audit, số bản ghi) thay vì chỉ assert callback được gọi một lần.

## 16. Crash, rebalance và offset commit: nơi duplicate xuất hiện

Kịch bản:

~~~mermaid
sequenceDiagram
    participant K as Kafka partition P
    participant A as Consumer A
    participant DB as PostgreSQL
    participant B as Consumer B
    K->>A: offset 100
    A->>DB: BEGIN; apply event; COMMIT
    Note over A: Crash trước khi commit Kafka offset
    K->>B: Partition P được reassigned
    K->>B: Giao lại offset 100
    B->>DB: Dedup eventId / version guard
    DB-->>B: No-op thành công
    B->>K: Commit offset sau xử lý
~~~

Ở group ổn định, một partition có một owner trong group; **rebalance chuyển owner** không bảo đảm công việc bất đồng bộ trong process cũ tự dừng hoặc side effect cũ chưa commit. Nếu listener offload tác vụ, thế hệ cũ và mới có thể ghi DB chồng lấn. Hãy đặt correctness ở transaction/idempotency/version policy thay vì tin tưởng vòng đời consumer.

### 16.1. Commit offset trước DB làm mất event

~~~text
Consumer poll offset=100.
Application commit Kafka offset=101.
DB write thất bại.
Process restart bắt đầu từ offset=101.
→ Business effect offset=100 bị bỏ sót.
~~~

Ngược lại, commit DB trước offset có thể tạo duplicate khi crash. Vì Kafka và PostgreSQL không có chung transaction thông thường, bài toán được giải bằng **at-least-once + idempotent effect**, không bằng cách đổi tùy ý hai lệnh commit.

### 16.2. Manual acknowledgment không tự tạo atomicity

`Acknowledgment.acknowledge()` cho phép application quyết định lúc báo xử lý thành công trong Spring Kafka container được cấu hình manual ack. Nhưng:

- Ack trước DB commit: có nguy cơ mất effect.
- Ack sau DB commit: có nguy cơ duplicate khi process chết ở giữa.
- Ack từ async threads cần tuân thủ policy/order của container, không được giả định ack mọi offset tùy ý mà vẫn chính xác.
- Với batch listener hoặc acknowledgment đặc biệt, cần hiểu điều kiện commit/reseek của version Spring Kafka thực dùng.

### 16.3. Rebalance test phải có điểm dừng điều khiển được

Để tái hiện lỗi:

1. Consumer A nhận một record, dừng bằng latch **trước DB commit**.
2. Làm A mất quyền sở hữu partition theo một kịch bản kiểm soát (shutdown member/timeout trong môi trường test riêng).
3. Consumer B được gán partition, bắt đầu nhận/redeliver theo offset committed cuối.
4. Mở A nếu cần để phát hiện stale worker side effects.
5. Assert cuối cùng không có duplicate business effect hoặc regression version.
6. Release mọi latch trong `finally`, dừng listener containers và cleanup resource.

**Đừng dùng một sleep ngắn và tự suy ra rebalance đã xảy ra.** Có thể dùng Spring Kafka listener container events, assignment callbacks, broker group state hoặc controllable test harness để xác minh chính xác thời điểm ownership đổi.

## 17. Kafka transactions và phạm vi của exactly-once semantics

Kafka hỗ trợ idempotent producer và transactions. Khi dùng pipeline đọc Kafka → xử lý → ghi Kafka, một transaction có thể gắn **output records** và **consumed offsets** vào cùng transaction Kafka theo cơ chế được hỗ trợ.

~~~text
Kafka transaction:
  Consume input topic offset 100.
  Produce output topic event Y.
  Commit Kafka transaction (offset + output).
~~~

Với consumer `isolation.level=read_committed`, records từ Kafka transactions bị abort sẽ không được đọc như đã commit. Tuy nhiên, Kafka transaction **không tự bao gồm**:

- PostgreSQL cập nhật `orders` hoặc `order_projection`.
- Redis cache invalidation.
- HTTP POST tạo shipment/charge.
- Gửi email/SMS.
- Ghi file vào object storage hoặc một DB khác.

### 17.1. Hai transaction riêng vẫn có crash window

~~~text
BEGIN PostgreSQL;
UPDATE orders;
COMMIT PostgreSQL;

BEGIN Kafka transaction;
PRODUCE OrderUpdated;
COMMIT Kafka;
~~~

Nếu crash giữa hai commits, database đã đổi mà Kafka chưa có event. Outbox giải quyết bằng cách lưu ý định phát trong cùng DB transaction; publisher retry sau. Ở chiều Kafka → PostgreSQL, dedup và version guard bảo vệ side effect khi redelivery.

### 17.2. Khi nào cần test Kafka transactions?

- Gửi output event trong Kafka transaction rồi abort, assert consumer `read_committed` **không** nhìn thấy event.
- Gửi committed transaction, assert event và consumed offset theo pipeline đã định.
- Gây lỗi lúc producer restart, xét `transactional.id` và producer fencing theo tài liệu client.
- Xác minh không gọi nghiệp vụ ngoài transaction (email/HTTP) trước khi biết commit outcome.
- Không gọi một test broker transactions là bằng chứng “exactly once payment”.

**Định nghĩa phạm vi exactly-once luôn phải kèm tài nguyên và side effect.** Nếu yêu cầu “mỗi đơn chỉ phát một email”, Kafka exactly-once Kafka→Kafka không đủ; email provider còn cần idempotency/business state riêng.

## 18. Nhiều outbox publishers có thể phá per-aggregate publication order

Hai committed rows trong outbox:

~~~text
order O-100, version 7, event e7
order O-100, version 8, event e8
~~~

Publisher A claim e7 và bị network pause. Publisher B claim e8, gửi broker thành công trước. Kafka lưu `e8` rồi `e7` nếu cả hai cùng key và B publish trước A. Broker giữ **đúng thứ tự append**, nhưng thứ tự business version bị đảo ở đường publisher.

### 18.1. Bảng lựa chọn

| Cách tổ chức publisher | Lợi ích | Hạn chế |
| --- | --- | --- |
| Một publisher tuần tự cho mọi events | Đơn giản, dễ reasoning | Throughput thấp và dễ nghẽn |
| Serial publishing theo `aggregateId` | Giữ version ordering trên một aggregate | Lease/lock/ownership phức tạp |
| CDC theo transaction log | Bám ordering từ log nguồn theo connector semantics | Phải hiểu route tới Kafka partitions và config |
| Nhiều workers với `SKIP LOCKED` | Throughput cao, tránh đợi row bị khóa | Có thể publish version sau trước |
| Chỉ version guard downstream | Không ghi lùi full-state projection | Không thể bảo toàn từng delta effect |
| Sequence gap detection + replay | Phát hiện thiếu events | Cần buffering/repair và backpressure |

Không có `ORDER BY aggregate_version` trong SQL nào làm các workers phân tán trở thành một critical section tự động. Một worker có thể giữ v7, worker khác lấy v8 nhờ `SKIP LOCKED`. Nếu cần per-aggregate FIFO, phải thiết kế **serialization lúc claim/publish** hoặc downstream protocol chịu được out-of-order (với semantics thích hợp).

### 18.2. Test nhiều publishers cần tạo cạnh tranh thật

Một fault injection test có thể chặn worker A ngay sau claim v7; để B cố claim v8; sau đó quan sát broker append order và projection state. Khi policy cần FIFO, assert B **không** publish v8 trước khi v7 được xử lý/ack theo policy. Nếu kiến trúc chỉ cam kết eventual full-state convergence, assert projection không ghi lùi khi v7 đến muộn.

Phải đặt latch đúng chỗ: chỉ dùng thread sleep sau khi start workers không tạo bằng chứng về thứ tự. Kiểm tra cả lock/lease expiration, retry và trạng thái `published` khi broker ack rồi DB update trạng thái không thành công.

### 18.3. Debezium/CDC không tự cho global total order

Một CDC connector có thể bảo toàn các quan hệ thứ tự trong source change log theo cấu hình, nhưng khi events đi vào nhiều topics/partitions, nhiều connector tasks hoặc consumers, **không** thể tự suy ra tổng thứ tự business trên mọi dịch vụ. Routing key, partition count, transaction metadata, source commit order và downstream apply order đều cần được kiểm tra riêng.

## 19. Cross-partition, cross-topic và cross-service: không có đồng hồ chung

Một order có thể sinh các event qua nhiều topics:

~~~text
orders.events:        OrderPaid(O-100,v2)
payments.events:      PaymentCaptured(P-20)
shipping.events:      ShipmentCreated(S-30)
notifications.events: EmailRequested(E-40)
~~~

Ngay cả khi từng topic giữ order trong partition riêng, hệ thống không tự có **global happens-before relation** giữa bốn topics. Một consumer đọc `ShipmentCreated` trước `OrderPaid` có thể là behavior bình thường tùy producer và broker timing.

Nếu nghiệp vụ yêu cầu quan hệ nhân quả:

- Xác định correlation/causation IDs và source-of-truth state machine.
- Dùng choreography với idempotent handlers hoặc orchestration/saga khi cần phối hợp các bước.
- Đảm bảo event đủ dữ liệu/references để xử lý khi dependency chưa tới, hoặc có retry/parking.
- Không dựa vào wall clock timestamp từ nhiều services để sắp tuyệt đối; clocks có thể lệch.
- Nếu có một authority cấp global sequence, xem rõ trade-off throughput/bottleneck và consistency; không coi nó là tính năng mặc định của Kafka.
- Với pipeline nhiều topic, test đúng các thứ tự có thể xảy ra, không chỉ happy path đúng “trình tự mong muốn”.

### Một ví dụ causality bug

~~~text
T1: PaymentCaptured được ghi.
T2: OrderPaid sẽ được cập nhật trong DB.
T3: Notification consumer thấy PaymentCaptured trước OrderPaid.
T4: Notification query DB và thấy order chưa PAID.
T5: Consumer gửi mail sai hoặc bỏ qua vĩnh viễn.
~~~

Các cách sửa có thể gồm phát event chỉ sau commit source, dùng outbox, retry với trạng thái chưa sẵn sàng, hoặc gửi message chứa state cần thiết từ một source được tin cậy. Đừng “sửa” bằng cách thêm 500 ms sleep trong consumer rồi tin rằng mọi cloud latency đều dưới mức đó.

## 20. Kiểm thử sự kiện có side effect ngoài DB

Một consumer có thể:

1. Nhận `OrderShipped` từ Kafka.
2. Gọi HTTP provider gửi SMS.
3. Ghi PostgreSQL `notification_sent=true`.
4. Ack Kafka offset.

Nếu SMS provider đã nhận request nhưng client timeout trước bước 3, Kafka sẽ redeliver event. Nếu consumer gửi SMS lại với một idempotency key mới, người dùng nhận hai tin nhắn. Đây không chỉ là ordering, mà là **unknown external outcome + duplicate side effect**.

### 20.1. Thiết kế bảo vệ

- Gắn một idempotency key ổn định với business action (ví dụ `notification:order-O-100:shipped`).
- Nếu provider hỗ trợ idempotency hoặc lookup-by-reference, sử dụng đúng contract đó.
- Lưu trạng thái gửi qua outbox/notification table, ghi cùng transaction của business intent khi thích hợp.
- Thực thi retry với deadline, backoff và phân biệt permanent vs transient errors.
- Khi nhiều phiên bản event đến muộn, kiểm tra liệu side effect cũ còn hợp lệ không.
- Có reconciliation job cho trường hợp provider đã thực hiện hành động nhưng response/DB acknowledgment bị mất.

### 20.2. Test ranh giới thật nào?

| Mục tiêu | Thành phần giữ thật | Có thể stub gì? |
| --- | --- | --- |
| Kafka redelivery và eventId dedup | Kafka + PostgreSQL Testcontainers | SMS/HTTP provider |
| HTTP adapter timeout/idempotency | Real HTTP client + local HTTP stub | Provider sandbox |
| Kafka + DB + HTTP side effect | Consumer/DB/adapter thật | HTTP provider endpoint bằng WireMock |
| Provider sandbox contract | HTTP adapter + sandbox theo quyền được cấp | Kafka/DB có thể không cần |
| End-to-end notification delivery | Các tài nguyên thật theo policy | Không biến test mọi PR thành gọi SMS thật |

Test nên assert **cả kết quả đúng và điều không được xảy ra**: không gửi SMS lần hai khi event replay, không gửi mail trước khi order trạng thái hợp lệ và không commit processed ID trước khi local DB transaction thành công.

## 21. Ma trận kiểm thử ordering: chứng minh đúng tầng, đúng hợp đồng

Một integration suite tốt không chỉ có test “gửi 3 messages, nhận đủ 3”. Nó phải chọn đúng **thứ tự được bảo đảm** và kiểm tra trạng thái cuối khi có lỗi, retry, crash hoặc side effect không cùng transaction.

| Tình huống | Dữ liệu/thiết lập | Assertion bắt buộc | Ranh giới thực |
| --- | --- | --- | --- |
| Một partition, ba records | Explicit partition 0, v1/v2/v3 | Offsets/values theo thứ tự trong partition | Kafka broker |
| Hai partitions | A ở P0, B ở P1 | A-v1→v3 và B-v1→v3, không assert global interleaving | Kafka broker |
| Cùng aggregate key | Gửi không ép partition, key O-100 | Mọi records của O-100 có cùng partition khi topology cố định | Producer + broker |
| Khác aggregates | Key O-100, O-200 | Có thể xử lý song song mà state mỗi aggregate đúng | Consumer group + DB |
| Producer retry | Fault injection/retriable error | Không đảo thứ tự trên partition theo configured producer policy | Producer + Kafka |
| Version business sai thứ tự | Append v1,v3,v2 của O-100 | Read model vẫn v3 nếu full snapshot | Kafka + PostgreSQL |
| Duplicate eventId | Gửi e1 hai lần | Một logical side effect, inbox dedup đúng | Kafka + DB |
| Duplicate version với eventId khác | Hai records cùng aggregateVersion | Không ghi lùi/nhân side effect; source vi phạm invariant được phát hiện nếu cần | DB constraints + projection |
| Delta v3 tới trước v2 | Gap trên aggregate | Không bỏ qua v2; quarantine/retry/replay theo policy | Consumer + DB |
| Poison message | JSON hỏng/field thiếu | Error handler không ack như thành công sai | Kafka listener |
| Blocking retry | v2 fail trước v3 | V3 không được apply trước v2 khi semantics yêu cầu | Listener error handling |
| Retry topic / DLT | v2 được dời đi | Gap được phát hiện; không tự gọi “đúng thứ tự” | Kafka + DLT/recovery |
| Crash sau DB commit | Offset chưa commit | Redelivery không lặp side effect | Kafka + DB + process lifecycle |
| Rebalance giữa xử lý | Hai consumer members | Không ghi lùi/nhân effect khi owner đổi | Kafka group + DB |
| Outbox rollback | Command DB throw exception | Không có committed domain update/outbox row | Spring transaction + PostgreSQL |
| Outbox crash sau broker ack | Published flag chưa update | Gửi lại không làm consumer áp hai lần | DB + publisher + Kafka + consumer |
| Nhiều publishers | Hai versions cùng aggregate | Đúng ordering policy, hoặc downstream chống stale | DB lock/lease + Kafka |
| Kafka transaction abort | Input/output transactional | `read_committed` không đọc aborted records | Kafka transaction |
| External HTTP timeout | Provider đã xử lý nhưng response mất | Stable idempotency/reconciliation; không duplicate action | HTTP stub + Kafka + DB |
| Hai group đọc cùng topic | Group A/B độc lập | Tiến độ khác nhau không gây suy đoán đồng bộ | Kafka consumer groups |

### Viết assertion theo dạng “sau khi đã xử lý đủ”

Phản ví dụ dễ flaky:

~~~java
producer.send(topic, key, payload).get();
assertThat(projectionState(key)).isEqualTo("PAID");
~~~

Broker ack không chờ listener. Dùng polling có deadline và **barrier/processed count** nếu muốn chứng minh event tới muộn đã thực sự được xử lý:

~~~java
await().atMost(Duration.ofSeconds(20))
    .untilAsserted(() -> {
        assertThat(processedCountFor(orderId))
            .isEqualTo(expectedEventCount);
        assertThat(projectionState(orderId))
            .isEqualTo("SHIPPED");
    });
~~~

Đây là **mã khung**: `processedCountFor`/`projectionState` cần được định nghĩa ở test helper. Nếu duplicate có cùng eventId, count processed IDs **không tăng**; dùng một barrier event cuối trong cùng key/partition, hoặc một test instrumentation nhận diện completion/ack của duplicate, để không nhầm “đã thấy e1 lần đầu” với “đã xử lý cả lần redelivery”.

## 22. Giữ test độc lập và ổn định trên CI

### 22.1. Fixture phải có owner và phạm vi

- Topic probe có tên `it-ordering-<runId>` khi phù hợp, tránh dùng topic chung với tests khác.
- Nếu test consumer ứng dụng có topic cố định, dùng **Kafka container riêng cho class/suite** hoặc cấu hình topic/group riêng theo instance; đừng để hai Spring contexts cạnh tranh cùng group trên một broker chung ngoài chủ đích.
- Dùng `orderId` và `eventId` riêng cho từng method, không hard-code `O-1` cho mọi tests chạy song song.
- PostgreSQL fixture được tạo sau migrations; rollback test method chỉ dọn dữ liệu **trong cùng transaction**, không dọn các writes đã commit ở consumer thread.
- Cleanup rows theo `aggregate_id`/`event_id`, đúng thứ tự FK; không `TRUNCATE` bảng chung khi parallel.
- Không dùng `AdminClient.deleteTopics` trên topic do test khác dùng.
- Với fault injection/rebalance/long retries, ưu tiên container/database disposable hoặc dừng listeners/publishers trước cleanup để không race.
- Không giả định Kafka offset bắt đầu từ 0 trên topic đã dùng hoặc consumer group chưa từng commit. Dùng topic/group mới hoặc seek xác định.

### 22.2. Startup readiness là một điều kiện riêng

Kafka container “running” không nhất thiết có nghĩa application listener đã subscribe/assigned partition và sẵn sàng xử lý. Khi test gửi events ngay lúc context khởi tạo, records vẫn tồn tại trong broker, nhưng `auto.offset.reset=latest` và group chưa có committed offset có thể khiến test bỏ qua records cũ.

Chọn chiến lược:

1. Với test topic/group mới cần đọc fixture phát trước consumer start, cấu hình `auto.offset.reset=earliest`.
2. Hoặc chờ listener đã được assign partitions bằng Spring Kafka test utilities/assignment callbacks trước khi gửi.
3. Dùng consumer group ID riêng cho test để tránh committed offset cũ.
4. Kiểm tra topic creation/metadata sẵn sàng trước khi send.
5. Không dùng `Thread.sleep(1000)` coi là readiness check.

### 22.3. Awaitility/polling phải có deadline và dấu hiệu tiến độ

~~~text
deadline = 20 s
poll state every 100–300 ms, theo timeout policy
assert:
  processed logical IDs đủ
  projection version/state đúng
  no forbidden side effects
nếu timeout:
  báo topic, partition, group, offset lag, orderId an toàn
  không dump credentials hoặc dữ liệu nhạy cảm
~~~

Không đặt timeout vô hạn. Để CI ổn định, chọn thời hạn dựa trên workload/container start và giữ các lỗi infrastructure có thông tin chẩn đoán. Một thất bại bất đồng bộ phải fail test, không chỉ `log.warn` rồi báo xanh.

### 22.4. Đọc đúng metric ordering/lag

| Chỉ số | Giúp phát hiện | Không tự chứng minh |
| --- | --- | --- |
| Consumer lag per partition | Group xử lý chậm hoặc bị block | Business order chính xác |
| Last applied aggregateVersion | Projection đang ở phiên bản nào | Không có missing delta trước đó |
| Duplicate event count | Tỷ lệ redelivery/publisher retry | Idempotent side effects ngoài DB |
| Gap/quarantine count | Out-of-order/missing versions | Gap có được repair hay không |
| DLT age/size | Lỗi chưa được giải quyết | Events đã áp dụng đúng |
| Outbox pending age | Publisher trì hoãn | Kafka append theo version |
| Retry attempts | Faults và backoff | Không tạo external duplicate |
| Rebalance frequency | Churn/consumer instability | Correctness ở DB khi race |

Log correlation có thể gồm `eventId`, `aggregateId`, `partition`, `offset` và `aggregateVersion` (nếu chúng không chứa PII); đừng log bearer token, Kafka credentials, payment card numbers, full customer payload hoặc dữ liệu cá nhân nhạy cảm.

## 23. Bài tập thực hành: PaymentCaptured và OrderShipped

Một hệ thống thương mại điện tử có:

~~~mermaid
flowchart TD
    API["POST /orders và /payments"] --> DB[("PostgreSQL orders/payments/outbox")]
    DB --> PUB["Outbox publisher 3 workers"]
    PUB --> K[("Kafka: orders.events, payments.events")]
    K --> C1["Order projection consumer 4 threads"]
    K --> C2["Fulfillment consumer 2 threads"]
    C1 --> READ[("Read model PostgreSQL")]
    C2 --> SHIP["Shipping HTTP provider"]
~~~

Định nghĩa kịch bản:

- Order `O-77` lần lượt có `v1 CREATED`, `v2 PAID`, `v3 SHIPPED`.
- Cả ba events đều dùng key `O-77` trên `orders.events`.
- Outbox publisher A claim v2 nhưng bị timeout. Publisher B gửi v3 trước.
- Consumer đọc v3 khi read model mới ở v1.
- v2 đi vào retry topic và tới muộn.
- Fulfillment consumer gọi HTTP provider tạo shipping label; provider tạo label rồi response bị timeout.
- Consumer crash sau khi HTTP provider hoàn tất nhưng trước Kafka offset commit.

### Yêu cầu

1. Vẽ quan hệ thứ tự: DB version, outbox commit, Kafka append, consumer start/completion, HTTP side effect và offset commit.
2. Giải thích tại sao key `O-77` **không** sửa được vấn đề B publish v3 trước A publish v2.
3. Nêu cách dùng optimistic locking để source cấp aggregateVersion không bị tranh chấp.
4. Đề xuất cách claim/publish outbox để giữ thứ tự per aggregate nếu bắt buộc.
5. Thiết kế full-state projection với SQL version guard. Khi v3 tới trước v2, state cuối phải là gì?
6. Nếu events là `StockDecreasedBy(...)` thay vì full-state, thiết kế policy xử lý gap v2.
7. Viết JUnit + Kafka Testcontainers chứng minh v1/v2/v3 giữ order khi nằm trong **một partition**, không assert order xuyên partitions.
8. Viết Spring Boot + PostgreSQL/Kafka Testcontainers kiểm tra v1, v3, v2 vẫn giữ projection SHIPPED/v3.
9. Dùng processed-event table để kiểm tra duplicate eventId từ redelivery sau crash.
10. Khi record v2 vào retry topic/DLT, làm sao tránh việc consumer main áp v3 sai với delta?
11. Thiết kế HTTP idempotency key cố định khi fulfillment gửi lại request tạo label sau unknown timeout.
12. Chọn các test cho PR, nightly/reliability, và metrics cần quan sát ở production.

### Gợi ý giải

| Vấn đề | Hướng xử lý |
| --- | --- |
| Key/partition | Cùng key + topology cố định đưa vào cùng partition, không tự tạo business order |
| Source sequence | Optimistic version hoặc lock trong source DB transaction |
| Outbox order | Per-aggregate worker serialization/claim hoặc CDC contract được kiểm chứng |
| Projection | Full-state event version mới hơn mới được UPSERT |
| Delta gap | Chờ v2/replay/reconcile, không skip mù quáng |
| Duplicate | Unique `(consumer,eventId)` và atomic DB transaction |
| Poison message | Error handler + retry/DLT + gap recovery policy |
| Crash sau DB commit | Redelivery là bình thường, dedup chống ghi lặp |
| Crash sau HTTP success | Stable idempotency key và provider lookup/reconciliation |
| Kafka test | Broker thật; assert per-partition append/poll order |
| Integration test | Listener/DB thật, chờ đủ processed IDs trước assert |
| CI | Resource riêng, deadline, không sleep, logs an toàn |
| Monitoring | Lag, aggregateVersion, gap, DLT age, retry/duplicate |

**Câu hỏi suy luận A:** Kafka bảo đảm partition 0 xử lý offset 42 trước offset 43, vậy có thể bỏ `aggregateVersion` khỏi read model không?

**Không.** Offset thuộc broker append order, không phải source business order. Publisher có thể gửi version 3 trước version 2 và async side effects có thể commit ngược. Version còn giúp ngăn stale replay khi rebalances/retries.

**Câu hỏi suy luận B:** Consumer đã bật Kafka exactly-once transaction, có được bỏ idempotency ở HTTP shipping provider không?

**Không.** Kafka transaction không tự bao gồm external HTTP side effects. Timeout sau khi provider tạo shipment là unknown outcome; cần idempotency/reconciliation riêng.

**Câu hỏi suy luận C:** Đưa event vào DLT có nghĩa là event sau được phép xử lý mà không ảnh hưởng tính đúng đắn?

**Không phải luôn luôn.** Với full-state snapshot có version guard, một số trường hợp có thể hội tụ đúng. Với delta, bỏ một event có thể làm số dư/tồn kho sai; phải xử lý gap và replay.

## 24. Checklist review ordering và tiêu chí hoàn thành

- [ ] Xác định ordering cần bảo vệ theo aggregate, tenant hay toàn topic; không viết mơ hồ.
- [ ] Phân biệt source business version, commit order, Kafka append offset và completion order.
- [ ] Mọi event cần ordering theo aggregate có key ổn định, không phải random eventId.
- [ ] Serializer/partitioner và partition count được kiểm soát; đánh giá rủi ro khi tăng partitions.
- [ ] Không so offsets ở hai partitions để suy ra global order.
- [ ] Producer retry/idempotence, `acks` và `max.in.flight` được cấu hình theo version client thật.
- [ ] Không coi producer send future completion là consumer processing completion.
- [ ] Source cấp `aggregateVersion` bằng transaction/locking có semantics rõ.
- [ ] Domain update và outbox insert cùng PostgreSQL transaction nếu cần atomic intent.
- [ ] Outbox publisher có recovery, claim/lease, idempotency và per-aggregate order policy.
- [ ] Consumer không giao async work rồi return success trước khi side effects commit.
- [ ] Spring Kafka listener concurrency được hiểu là concurrency giữa partitions, không mặc định cùng key.
- [ ] Ack/offset commit chỉ sau thành công theo policy, có test crash window.
- [ ] Lỗi listener không bị nuốt rồi coi như success.
- [ ] Retry/DLT policy không tạo gap không được xử lý đối với delta events.
- [ ] Duplicate `eventId` được xử lý idempotent trong transaction side effect.
- [ ] Version cũ không được ghi đè projection full-state mới.
- [ ] Với delta events, version continuity và reconciliation được định nghĩa.
- [ ] Rebalance/crash có bài test đủ mạnh khi business yêu cầu.
- [ ] Kafka transaction được gọi đúng phạm vi, không hứa exactly once cho DB/HTTP.
- [ ] Multiple topics/consumer groups không bị ngộ nhận có total ordering.
- [ ] External HTTP/email side effects có idempotency key và unknown outcome handling.
- [ ] Có broker test thực với Kafka Testcontainers và per-partition assertions.
- [ ] Có consumer + PostgreSQL Testcontainers test cho projection, duplicate, late event.
- [ ] Test fixtures có `aggregateId`/`eventId`/topic namespace riêng khi chạy song song.
- [ ] Container/test lifecycle tương thích Spring TestContext cache và listener background threads.
- [ ] Consumer readiness được xác minh; không dựa vào sleep hoặc offset reset không rõ.
- [ ] Async tests có deadline, assert cả completion/barrier và dữ liệu cuối.
- [ ] Không xóa topic, bảng, group của test khác khi parallel.
- [ ] Kafka credentials, payload nhạy cảm và private user data không lộ vào CI logs.
- [ ] Khi fail, có metadata partition/offset/group/version/lag để điều tra mà không tiết lộ secrets.

**Kết luận:** Kafka bảo đảm thứ tự record theo **offset trong từng partition**, không tự bảo đảm business transition order, transaction commit order hoặc thứ tự hoàn thành side effect xuyên nhiều workers, topics và hệ thống. Key theo aggregate, idempotent producer và synchronous listener giúp tạo nền tảng đúng; transactional outbox giải quyết ý định phát bền, còn version guard/inbox/dedup/replay giải quyết duplicate và out-of-order theo semantics event. Integration test cần dùng **Kafka và PostgreSQL thật**, phân biệt broker append order với business correctness, chủ động tạo failure/rebalance/version gap và kiểm tra trạng thái cuối cùng với polling có deadline để bộ test ổn định trong CI.
