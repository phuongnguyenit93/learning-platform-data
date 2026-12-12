# Kiểm tra broker mất kết nối hoặc consumer khởi động lại

## 1. Vấn đề: consumer chạy lại không có nghĩa nghiệp vụ sẽ chỉ chạy một lần

Một Order Service publish sự kiện `order.created` vào Kafka. Consumer nhận sự kiện, gọi Inventory để giữ hàng và ghi Order sang trạng thái `CONFIRMED`. Trong lúc consumer đã commit PostgreSQL nhưng **chưa commit Kafka offset**, kết nối broker bị mất hoặc tiến trình consumer dừng đột ngột. Khi consumer gia nhập group trở lại, Kafka có thể giao lại chính sự kiện ấy. Nếu không có idempotency, Inventory bị giữ hàng hai lần. Nếu offset lại được xác nhận **trước** khi business transaction commit, consumer có thể làm mất hiệu ứng nghiệp vụ khi crash ở khoảng giữa.

Một kiểm thử chỉ dùng Mockito `verify(reservationHandler).handle(event)` một lần hoặc một `@KafkaListener` đang chạy ổn định không kiểm tra được những failure windows đó. Cần xác minh giao thức broker thật, consumer lifecycle thật và dữ liệu đã commit từ một reader độc lập.

Bài này nằm trong chương **Messaging và sự kiện**, thuộc module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**: học thiết kế kiểm thử tích hợp nhằm xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài; thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để tạo bộ test ổn định trong CI.

Sau bài học, bạn có thể:

- Phân biệt **broker mất kết nối**, **consumer bị restart**, **consumer group rebalance**, **listener pause/stop**, **network partition** và **producer mất acknowledgement**.
- Xác định đúng các mốc: message đến broker, được poll/deliver, business transaction commit, consumer acknowledgement/offset commit.
- Dựng Kafka/ PostgreSQL Testcontainers hoặc RabbitMQ Testcontainer và chèn lỗi bằng proxy/checkpoint có kiểm soát.
- Thử consumer restart **trước xử lý**, **đang xử lý**, **sau DB commit nhưng trước offset ack**, **sau offset ack**; kiểm chứng mất mát/trùng lặp theo contract.
- Thiết kế consumer idempotent với inbox/processed-event ledger, transaction và stable operation key để xử lý redelivery.
- Phân loại retry, Dead Letter Topic/Queue (DLT/DLQ), poison messages, commit policy, listener readiness và cleanup trên CI.
- Giải thích phạm vi thật của Kafka producer idempotence/transactions và vì sao chúng không tự bảo đảm exactly-once trên PostgreSQL + HTTP Inventory.

**Mấu chốt:** “Consumer đã gọi handler” không phải “business transaction đã commit”; “broker đã ack publish” không phải “consumer đã xử lý”; “consumer đã dừng” không phải “tác dụng phụ đã rollback”.

## 2. Ví dụ xuyên suốt và bất biến cần bảo vệ

Một luồng Order → Inventory có những thành phần:

```mermaid
flowchart LR
    API["POST /orders"] --> SVC["OrderService"]
    SVC --> DB[("PostgreSQL: orders + outbox")]
    DB --> PUB["Outbox publisher"]
    PUB --> K[("Kafka: order.created")]
    K --> C["Reservation consumer"]
    C --> INV["Inventory HTTP/gRPC"]
    C --> LEDGER[("PostgreSQL: inbox / order status")]
    C --> K
```

Sự kiện có envelope minh họa:

```json
{
  "eventId": "evt-6f42",
  "eventType": "order.created",
  "eventVersion": 1,
  "occurredAt": "2026-12-01T08:00:00Z",
  "tenantId": "tenant-A",
  "orderId": "ord-314",
  "reservationOperationKey": "reserve:ord-314:v1",
  "items": [
    {"sku": "BOOK-001", "quantity": 2}
  ]
}
```

Trước khi viết test, định nghĩa các **invariants**:

1. **At-least-once delivery được chịu đựng:** một event có thể đến nhiều lần nhưng nghiệp vụ chỉ có **một hiệu ứng hợp lệ** trên mỗi operation ID.
2. **Không xác nhận quá sớm:** consumer không commit offset như đã xử lý thành công nếu DB chưa commit và không có recovery protocol tương đương.
3. **Retry giữ danh tính:** mọi retry/redelivery của cùng reservation phải gửi **cùng idempotency key** tới Inventory.
4. **Trạng thái cuối quan sát được:** sau sự cố và recovery, Order hoặc `CONFIRMED` đúng, hoặc ở trạng thái retryable/failed theo contract; không mãi “treo” mà không có dấu vết.
5. **Không ảnh hưởng bài khác:** event IDs, topic/group, rows, idempotency ledger và mock provider state không va chạm giữa các test runs.

Với một event `E`, ta thường muốn:

\[
\operatorname{count}(\text{committed business effect of } E) = 1
\]

trên đường thành công, ngay cả khi:

\[
\operatorname{count}(\text{consumer deliveries of } E) \ge 1
\]

Đếm **delivery**, **handler invocation**, **Inventory HTTP request**, **PostgreSQL committed update** là các phép đo **khác nhau**. Không chọn một số đếm làm đại diện cho tất cả.

### 2.1. Kịch bản thành công lý tưởng

```mermaid
sequenceDiagram
    participant O as Order/outbox
    participant K as Kafka broker
    participant C as Consumer
    participant P as PostgreSQL
    participant I as Inventory
    O->>K: Publish event E
    K-->>O: Producer ack
    K->>C: Poll/deliver E
    C->>P: BEGIN, check inbox
    C->>I: POST reserve key=K
    I-->>C: Reservation response
    C->>P: Commit order state + processed event
    P-->>C: COMMIT OK
    C->>K: Commit offset/ack
```

Thứ tự này mô tả một cách tổ chức phổ biến, **không phải một distributed atomic transaction**. Giữa HTTP Inventory, DB commit và Kafka offset commit vẫn có các failure windows; vì thế cần idempotency, outcome reconciliation và retry policy.

## 3. Broker disconnect, consumer restart và rebalance: ba loại sự cố khác nhau

| Sự cố | Broker có còn lưu messages không? | Consumer có còn chạy không? | Hậu quả đặc trưng |
| --- | --- | --- | --- |
| Client mất TCP connection tới broker | Có thể broker vẫn bình thường | Có thể vẫn chạy, đang reconnect | Poll/send/commit bị gián đoạn, in-flight outcome chưa rõ |
| Broker process dừng hoặc node unavailable | Phụ thuộc replication/topology | Consumer có thể còn chạy | Metadata/leader change, retry, availability |
| Consumer process bị kill/crash | Broker còn | Không, cho đến khi restart | Offset chưa commit có thể bị replay |
| Listener container `stop()` có chủ đích | Broker còn | JVM có thể còn | Graceful stop; in-flight processing phụ thuộc lifecycle |
| Consumer group rebalance | Broker còn | Consumer có thể còn chạy | Partition ownership chuyển, commit/revoke timing quan trọng |
| Consumer `pause()` | Broker còn | Consumer còn polling/heartbeating tùy framework | Dừng nhận records mới, **không** đảo ngược records đã xử lý |
| Network partition một chiều | Broker có thể còn | Consumer còn | Client/broker nhìn khác nhau về tình trạng connection |
| Authentication/ACL lỗi | Broker còn | Consumer có thể fail/startup loop | Không phải outage transient để retry vô hạn |

**Broker unavailable** và **consumer restart** không đồng nghĩa. Khi broker tạm không reachable, một consumer đang sống có thể tự reconnect không cần restart. Khi consumer crash, broker có thể hoàn toàn khỏe nhưng messages vẫn được giao lại dựa trên committed offset. Rebalance có thể xảy ra do membership/heartbeats/poll cadence thay đổi ngay cả khi không có broker outage.

### 3.1. Kafka khác hàng đợi kiểu RabbitMQ

Kafka giữ log records theo topic partition/retention và consumer group tracking offset. RabbitMQ (AMQP 0-9-1) thường quản lý deliveries và `basicAck`/`basicNack` theo channel; unacknowledged deliveries có thể được requeue khi channel đóng. Vì vậy “đọc xong chưa ack sẽ được phát lại” nghe giống nhau, nhưng **thời điểm, cách xác nhận và cách lấy lại message** không giống. Phần sau dùng Kafka làm ví dụ chính và đối chiếu RabbitMQ riêng.

## 4. Mốc thời gian nào là chứng cứ?

```text
t0  Event E committed in outbox
t1  Producer calls send(E)
t2  Broker persists/acks E according to configuration
t3  Consumer poll receives E
t4  Business processing begins
t5  Inventory may have committed a reservation
t6  PostgreSQL Order/inbox transaction COMMITs
t7  Kafka offset acknowledgement/commit completes
```

Không phải tất cả mốc đều xảy ra nếu có lỗi, và **không phải tất cả đều được quan sát trực tiếp**. Đặt fault giữa mỗi cặp có thể cho outcome khác nhau:

| Failure window | Kết quả có thể | Điều test phải đối soát |
| --- | --- | --- |
| Trước `t1` | Event chỉ nằm trong outbox | Publisher có quét lại sau recovery? |
| Giữa `t1`–`t2` | Broker có thể đã ghi nhưng producer chưa thấy ack | Event ID/dedupe, producer retry |
| Sau `t2`, trước `t3` | Event ở broker nhưng consumer chưa nhận | Consumer startup/partition assignment |
| Giữa `t3`–`t4` | Poll được nhưng chưa xử lý | Restart đọc lại từ committed offset |
| Giữa `t4`–`t5` | Business có thể chưa có effect | Retry theo policy |
| Sau `t5`, trước `t6` | Inventory effect có thể tồn tại, Order DB chưa commit | Stable reservation key/reconciliation |
| Sau `t6`, trước `t7` | Business effect đã commit, offset chưa | **Redelivery phải idempotent** |
| Sau `t7` | Offset và DB có thể đều committed | Không tự phát lại trừ khi replay/reseek/new group |

Với Spring Kafka, `Acknowledgment.acknowledge()` và thời điểm offset **thật sự được commit** phụ thuộc `AckMode`, sync/async commit, listener container configuration và lifecycle. **Đếm lời gọi `acknowledge()` không nhất thiết bằng một offset commit được broker xác nhận**. Nếu test cần chứng minh mốc `t7`, quan sát committed group offset qua consumer/admin API hoặc kiểm soát ack mode rõ ràng.

## 5. Delivery guarantees: không nói “exactly once” quá rộng

| Phạm vi | Semantics phổ biến | Điều không được tự suy |
| --- | --- | --- |
| Kafka producer ack | Broker nhận/ghi record theo `acks` và cluster config | Consumer đã xử lý |
| Kafka idempotent producer | Hạn chế duplicate do producer retry trong phạm vi session/protocol | HTTP Inventory không double reservation |
| Kafka transactions | Atomic visibility của một nhóm Kafka writes và offsets khi cấu hình đúng | PostgreSQL + HTTP cùng ACID transaction |
| Consumer at-least-once | Record có thể được giao lại | Handler chạy duy nhất một lần |
| Consumer at-most-once | Có thể mất effect nếu xác nhận trước xử lý | Business chắc chắn thành công |
| Inbox/idempotency | Business mutation lặp cùng event được dedupe | Mọi hệ thống phụ ngoài đều tự idempotent |
| Transactional outbox | DB business state + intent publish cùng commit | Kafka record không bao giờ bị duplicate |

### 5.1. Kafka offset và PostgreSQL commit là hai commit khác nhau

Kafka consumer group offset là checkpoint **vị trí đọc**. PostgreSQL `COMMIT` là mốc transaction làm business rows trở thành committed state. Không có annotation `@Transactional` đơn giản nào tự khiến hai commit này cộng thêm HTTP Inventory thành một global atomic transaction.

### 5.2. “Exactly once processing” luôn cần nói rõ giới hạn

Kafka có khả năng giao dịch và exactly-once semantics cho một số luồng **Kafka đọc → xử lý → ghi Kafka** khi cấu hình và sử dụng đúng, bao gồm transaction boundaries và `read_committed` của consumer theo yêu cầu. Nhưng nếu consumer gọi external HTTP provider hoặc update PostgreSQL ở transaction riêng, cần thiết kế idempotency/outbox/inbox/reconciliation. Một bài test nhận mỗi event một lần trên môi trường khỏe không chứng minh exactly-once khi crash.

## 6. Thiết kế bộ test theo ranh giới lỗi, không theo tên exception

Phân chia test thành các tầng:

| Tầng | Test chứng minh gì? | Công cụ phù hợp |
| --- | --- | --- |
| Handler unit | Business rule, idempotency key generation, classification | JUnit 5, fakes |
| Repository IT | Unique constraint, inbox atomicity, rollback | PostgreSQL Testcontainers |
| Kafka adapter IT | Producer send, consumer receive, offset/ack, group assignment | Kafka Testcontainers |
| Lifecycle IT | Listener stop/start, process restart, rebalance | Spring TestContext + Kafka Testcontainers |
| Network fault IT | Disconnect/reconnect, latency, broker unreachable | Toxiproxy/test network |
| Full-flow IT | Order/outbox → Kafka → consumer → Inventory → DB | Spring Boot, Postgres/Kafka Testcontainers, HTTP stub |
| Recovery/CI IT | Retries, DLT, restart idempotency, fixture isolation | Cô lập worker, event IDs, bounded polling |

**Không cần chạy full-flow cho mọi đường lỗi.** Một test Kafka listener có thể dùng handler stub nếu chỉ chứng minh offset commit; nhưng khi mục tiêu là “không có duplicate order effect”, phải đọc committed PostgreSQL state hoặc provider ledger thực. Mỗi test nên công bố rõ ranh giới nó kiểm chứng và điều nó **chưa** kiểm chứng.

### 6.1. Kịch bản ưu tiên

Tối thiểu nên có một happy path trước khi fault injection, sau đó:

1. Broker unavailable trước khi producer publish và trước khi consumer poll.
2. Consumer restart khi event chưa được commit offset.
3. Consumer mất sau PostgreSQL commit nhưng trước offset commit.
4. Consumer restart sau offset commit, không phát lại event đã ack theo cùng group/offset.
5. Broker reconnect rồi backlog được xử lý hết theo deadline.
6. Duplicate/redelivered event không tạo duplicate business effect.
7. Event lỗi vĩnh viễn không làm consumer kẹt mãi, được đưa tới retry/DLT theo policy.

### 6.2. Không lấy kết quả không có message trong vài trăm ms làm bằng chứng mất mát

Kafka consumer có thể đang join group, nhận partition assignment hoặc chờ backoff, nên `poll` chưa nhận record không chứng minh broker đã mất dữ liệu. Dùng bounded condition, assignment/readiness barriers và committed offset/record state thay vì `Thread.sleep` rồi assert `null`.

## 7. Khởi động Kafka và PostgreSQL thật bằng Testcontainers

Để test broker disconnect và consumer restart có ý nghĩa, ít nhất broker phải là **instance thật** do test quản lý, không chỉ `KafkaTemplate` mock. Với Order workflow có DB, sử dụng cả PostgreSQL Testcontainer:

```java
@Testcontainers
@SpringBootTest
@ActiveProfiles("integration")
class ReservationConsumerRecoveryIT {

    static final String RUN_ID = UUID.randomUUID()
        .toString().replace("-", "");

    @Container
    static final PostgreSQLContainer<?> POSTGRES =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("order_it")
            .withUsername("order_it")
            .withPassword("ephemeral-test-only");

    @Container
    static final KafkaContainer KAFKA =
        new KafkaContainer(
            DockerImageName.parse("confluentinc/cp-kafka:7.7.1")
        );

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.datasource.url", POSTGRES::getJdbcUrl
        );
        registry.add(
            "spring.datasource.username", POSTGRES::getUsername
        );
        registry.add(
            "spring.datasource.password", POSTGRES::getPassword
        );
        registry.add(
            "spring.kafka.bootstrap-servers",
            KAFKA::getBootstrapServers
        );
        registry.add(
            "app.kafka.orders-topic",
            () -> "order-created-it-" + RUN_ID
        );
        registry.add(
            "app.kafka.reservation-group",
            () -> "reservation-it-" + RUN_ID
        );
    }
}
```

Đây là **khung cấu hình**, chưa phải một test có assertion. `KafkaContainer` class/package và image compatibility phụ thuộc phiên bản Testcontainers của dự án; có thể dùng Kafka container module/provider tương đương (ví dụ Confluent/Apache Kafka container). Image được pin theo policy, không dùng `latest` tùy ý. Tên properties `app.kafka.*` là ví dụ custom; application thật phải sử dụng chúng khi tạo topics/listeners.

### 7.1. Broker readiness là nhiều hơn container process started

`KAFKA.start()` và port reachable chưa chắc topic/consumer đã sẵn sàng. Một test có thể cần:

1. Kafka broker khởi động, metadata reachable.
2. Topic test được tạo với partition count/replication factor tương thích.
3. Spring listener container được khởi động.
4. Consumer group **đã nhận partition assignment**.
5. Producer có thể publish và nhận ack.
6. Mới bắt đầu fault scenario hoặc publish test event.

Nếu publish sớm với `auto.offset.reset=latest` trong một group hoàn toàn mới mà consumer chưa có committed offset/assignment, records có thể bị bỏ qua tùy thứ tự bootstrap. **Đợi assignment** hoặc cấu hình offset/startup rõ ràng.

### 7.2. Standalone broker có giới hạn

Kafka container một broker đủ kiểm tra producer/consumer network I/O, group offset, retry, consumer restart và reconnect tới **cùng broker**. Nó **không chứng minh** leader election, replication durability, ISR shrink, broker rolling upgrade hay failover trong cluster nhiều brokers. Khi yêu cầu liên quan multi-broker failover, phải dựng topology nhiều brokers thích hợp và fault đúng node/leader.

### 7.3. Container lifecycle phải đi cùng Spring TestContext

Spring TestContext có thể cache `ApplicationContext` giữa nhiều classes. Nếu context giữ `bootstrap.servers` của Kafka container class A đã stop nhưng được reuse trong class B, listener sẽ reconnect sai endpoint. Có hai hướng: container sống đủ lâu cho cached context dùng nó, hoặc tách context khi dynamic properties/ports khác nhau. `@DirtiesContext` có thể giải quyết một số lifecycle mismatch, nhưng không tự xóa broker topics hoặc database rows.

## 8. Tách IDs và event fixtures để việc đọc lại không ảnh hưởng test khác

Một bộ fixture có thể có:

```java
record OrderEventFixture(
    String eventId,
    String orderId,
    String tenantId,
    String operationKey
) {
    static OrderEventFixture fresh() {
        String run = UUID.randomUUID().toString();
        String orderId = "it-order-" + run;
        return new OrderEventFixture(
            "it-event-" + run,
            orderId,
            "tenant-it-" + run,
            "reserve:" + orderId
        );
    }
}
```

Sử dụng **eventId riêng cho mỗi nghiệp vụ**, nhưng giữ eventId/operationKey **không đổi giữa redelivery/retries của cùng event**. Khi muốn kiểm tra xử lý duplicate, gửi lại cùng event (hoặc kiểm soát broker redelivery) rồi đếm committed effects. Nếu mỗi lần gửi lại bạn sinh event ID mới, consumer có thể coi đó là hai events hợp lệ và dedupe test sẽ đưa ra kết luận sai.

### 8.1. Nên cố định hay sinh ngẫu nhiên topic/group?

| Cách | Lợi ích | Đổi lại |
| --- | --- | --- |
| Topic/group per test method | Isolation mạnh, dễ reset | Metadata/topic startup nhiều, CI chậm |
| Topic per suite, group per class | Cân bằng startup/isolation | Cần event IDs riêng và filtering |
| Một shared topic/group cho mọi tests | Tăng tốc startup | Dễ xung đột offsets, late messages, parallel tests |
| Disposable Kafka per class | Isolation network/broker tốt | Tốn Docker startup/resources |

Nếu test cần **restart consumer giữ cùng group/offset**, không đổi group ID giữa hai lần start; thay group ID tạo một group mới, không phải restart của consumer cũ. Ngược lại, nếu test cần quan sát raw retained event từ đầu để debug, có thể dùng một **inspection group khác**, nhưng kết quả của inspection group không chứng minh offset của business consumer group.

### 8.2. Chọn partition key ổn định cho Order

Khi các sự kiện cùng order phải giữ thứ tự theo một partition, producer có thể dùng `orderId` làm record key. Nhưng ordering của Kafka chỉ được bảo đảm theo partition với những điều kiện thích hợp; một consumer group có nhiều members không tạo global ordering giữa tất cả partitions. Test rebalance cần biết partition assignment và key/partition của records đang quan sát.

### 8.3. Không cho fixture “rò” ngoài test

Dữ liệu đã commit sau HTTP/Kafka listener không bị rollback bởi test-managed `@Transactional` ở JUnit thread. Cleanup theo `orderId`, `eventId`, topic/group ownership hoặc disposable containers, và **chờ consumer quiescent** trước khi xóa rows. Không `TRUNCATE` toàn database dùng chung khi chạy parallel.

## 9. Quan sát consumer sẵn sàng và trạng thái đã commit

Test không nên dựa vào `Thread.sleep(2000)` trước khi publish. Một readiness oracle có thể dựa vào Kafka listener container assignment:

```java
@Autowired
KafkaListenerEndpointRegistry listenerRegistry;

void awaitPartitionAssignment(String listenerId) {
    MessageListenerContainer container =
        listenerRegistry.getListenerContainer(listenerId);

    assertThat(container).isNotNull();
    await()
        .atMost(Duration.ofSeconds(15))
        .pollInterval(Duration.ofMillis(100))
        .untilAsserted(() -> {
            assertThat(container.isRunning()).isTrue();
            assertThat(
                container.getAssignedPartitions()
            ).isNotEmpty();
        });
}
```

API `getAssignedPartitions()` thuộc các container implementations/versions phù hợp; với concurrent containers hoặc Spring Kafka versions khác, có thể cần lắng `ConsumerPartitionAssignedEvent`, inspection child containers hoặc dùng `ContainerTestUtils.waitForAssignment` trong test support. Điều cần chứng minh là **partition assignment thật**, không chỉ Spring bean đã tạo.

### 9.1. Assert business commit từ connection độc lập

```java
void awaitOneCommittedEffect(String eventId) {
    await()
        .atMost(Duration.ofSeconds(20))
        .pollInterval(Duration.ofMillis(200))
        .untilAsserted(() ->
            assertThat(
                jdbc.queryForObject(
                    """
                    SELECT count(*)
                    FROM processed_events
                    WHERE event_id = ?
                    """,
                    Integer.class,
                    eventId
                )
            ).isEqualTo(1)
        );
}
```

`processed_events` là schema minh họa, `jdbc` được cấu hình tới **PostgreSQL Testcontainer thật**. Method này chứng minh row có mặt và đã được reader nhìn thấy; nếu test reader chạy trong cùng `REPEATABLE READ` snapshot cũ hoặc cùng uncommitted transaction, có thể không quan sát đúng. Dùng `READ COMMITTED`/transaction mới theo contract khi polling.

**Nhắc lại:** một `count(*)=1` trong processed-events không tự chứng minh Order đã CONFIRMED hoặc Inventory chỉ tạo một reservation. Với full-flow test, cần thêm assertions trên những resource thực.

### 9.2. Đếm delivery không được nhầm với xử lý nghiệp vụ

Trong test, có thể dùng một test-only probe ghi `eventId` mỗi lần listener thực nhận event, một ledger DB với unique event ID để đếm processed once và một WireMock request journal để đếm Inventory HTTP calls. Bảng quan sát:

| Đo lường | Ví dụ kết quả | Diễn giải |
| --- | ---: | --- |
| Consumer deliveries | 2 | Event có thể đã được giao lại |
| Handler calls | 2 | Listener đã vào handler hai lần |
| Inbox processed row | 1 | Dedupe trong DB thành công |
| Inventory HTTP requests | 1 hoặc 2 | Phụ thuộc checkpoint/idempotency |
| Inventory committed reservations | 1 | Provider-side idempotency thành công |

**Chọn nguồn dữ liệu kiểm tra đúng ranh giới**: Mockito probe của handler có thể đo calls, không thay thế committed database assertion.

## 10. Baseline: Kafka consumer xử lý thành công trước khi tạo lỗi

Trước khi ngắt broker hoặc restart listener, phải chứng minh hệ thống hoạt động khi khỏe:

```java
@Test
void givenHealthyBroker_whenPublishing_thenOrderBecomesConfirmed()
        throws Exception {
    OrderEventFixture fixture = OrderEventFixture.fresh();
    arrangeCommittedPendingOrder(fixture);
    stubInventorySuccess(fixture);
    awaitPartitionAssignment("reservation-listener");

    kafkaTemplate
        .send(
            topic,
            fixture.orderId(),
            jsonEvent(fixture)
        )
        .get(10, TimeUnit.SECONDS);

    await()
        .atMost(Duration.ofSeconds(20))
        .untilAsserted(() -> {
            assertThat(
                readCommittedOrderStatus(fixture.orderId())
            ).isEqualTo("CONFIRMED");

            assertThat(
                countProcessedEvents(fixture.eventId())
            ).isEqualTo(1);
        });

    verifyInventoryRequestsUseOperationKey(fixture);
}
```

`kafkaTemplate`, `topic`, `arrangeCommittedPendingOrder`, `stubInventorySuccess` và các readers là **test infrastructure/domain helpers minh họa**, phải được hiện thực bằng beans/migrations và Inventory HTTP stub. Test đang kiểm tra event đi từ Kafka vào consumer và business effects đã commit; nó **không chứng minh** broker failover hay consumer restart vì chưa có fault.

### 10.1. Producer ack khác consumer completed

`KafkaTemplate.send(...).get(...)` thành công theo broker ack configuration nhưng consumer có thể chưa nhận hoặc chưa commit. Trong test dùng `await()` trên committed business state để chờ kết quả cuối, không lấy producer ack làm assertion kết thúc full-flow.

### 10.2. Cần chẩn đoán baseline trước khi fault injection

Nếu baseline đã fail, kiểm tra serializers, topic, group, partition assignment, database migrations, Inventory stub URL, `@KafkaListener` auto-startup và token/config cần thiết. Một test disconnect không thể khoanh vùng lỗi nếu chính happy path chưa xác định được readiness và event correlation.

## 11. Listener lifecycle: stop/start không phải kill process

Trong Spring Kafka, `KafkaListenerEndpointRegistry` cho phép truy cập listener container theo `id` và quản lý lifecycle. Một test có thể stop rồi start listener:

```java
@Autowired KafkaListenerEndpointRegistry registry;

void restartListenerGracefully(String listenerId) {
    MessageListenerContainer container =
        Objects.requireNonNull(
            registry.getListenerContainer(listenerId)
        );

    container.stop();
    await()
        .atMost(Duration.ofSeconds(15))
        .untilAsserted(() ->
            assertThat(container.isRunning()).isFalse()
        );

    container.start();
    awaitPartitionAssignment(listenerId);
}
```

Đây là **graceful listener lifecycle**, không phải mô phỏng sát một JVM `SIGKILL`:

- `stop()` có thể chờ/hỗ trợ hoàn tất in-flight processing, commit offsets theo container configuration và giải phóng consumer group.
- Một consumer bị process kill đột ngột có thể không hoàn tất những bước graceful đó.
- Nếu test cố tạo lỗi **trước offset commit**, gọi `stop()` có thể không đạt failure window mong muốn.

Vì thế hãy tách hai tên test:

1. `givenListenerStopped_whenBrokerHasEvents_thenRestartConsumesBacklog`: thử khả năng khởi động lại **bình thường** và đọc backlog.
2. `givenConsumerCrashesAfterDbCommitBeforeOffsetCommit_thenRedeliveryIsIdempotent`: thử crash window bằng **quy trình/fault injection có thể kiểm soát mốc commit**.

### 11.1. Pause/resume không tương đương stop/start

`pause()` của Spring Kafka container thường yêu cầu consumer tạm ngừng delivery records nhưng vẫn duy trì cơ chế poll/heartbeat để quản lý group theo implementation. `stop()` rời/đóng listener container, có thể trigger rebalance. Nếu muốn mô phỏng “consumer chưa xử lý vì tạm ngừng”, pause phù hợp hơn; nếu muốn mô phỏng “consumer process không tồn tại”, pause chưa đủ.

### 11.2. Ranh giới giữa application và broker

Dừng listener trong cùng JVM giữ các beans, connection pools, static caches và JVM memory còn nguyên. Một **real process restart** phải tạo consumer instance mới, có thể khác state của local dedupe cache. Muốn chứng minh durability của inbox/offset, hãy dùng ít nhất một scenario với consumer process/container độc lập hoặc restart context có lifecycle được kiểm soát.

## 12. Kiểm thử backlog sau khi consumer tạm dừng rồi khởi động lại

Đây là bài test đơn giản nhưng rất có ích: consumer **không chạy lúc event được publish**, sau đó start lại và phải xử lý event từ Kafka.

### 12.1. Chuẩn bị offset policy rõ

Với group chưa có committed offset, `auto.offset.reset=earliest` giúp đọc records có sẵn khi group bắt đầu. Với group đã có offset, Kafka ưu tiên committed offset đó; `earliest` không ép phát lại từ đầu mỗi lần restart.

```yaml
spring:
  kafka:
    consumer:
      enable-auto-commit: false
      auto-offset-reset: earliest
```

Đây là cấu hình **minh họa** cho test listener có commit offset do container quản lý. `enable-auto-commit=false` không tự quy định chính xác thời điểm commit: Spring Kafka container `AckMode`, retry/error handler và listener lifecycle vẫn quyết định behavior. Tránh tái dùng group đã có offset từ run trước nếu đang thử backlog.

### 12.2. JUnit test ở listener boundary

```java
@Test
void givenStoppedConsumer_whenPublishing_thenRestartProcessesBacklog()
        throws Exception {
    MessageListenerContainer listener =
        Objects.requireNonNull(
            registry.getListenerContainer("reservation-listener")
        );
    listener.stop();
    await()
        .atMost(Duration.ofSeconds(10))
        .untilAsserted(() ->
            assertThat(listener.isRunning()).isFalse()
        );

    OrderEventFixture event = OrderEventFixture.fresh();
    arrangeCommittedPendingOrder(event);
    stubInventorySuccess(event);

    kafkaTemplate
        .send(topic, event.orderId(), jsonEvent(event))
        .get(10, TimeUnit.SECONDS);

    // Broker giữ record; business consumer đang dừng.
    assertThat(countProcessedEvents(event.eventId()))
        .isZero();

    listener.start();
    awaitPartitionAssignment("reservation-listener");
    awaitOneCommittedEffect(event.eventId());
    assertThat(readCommittedOrderStatus(event.orderId()))
        .isEqualTo("CONFIRMED");
}
```

Các helpers là ví dụ test fixture. Nếu các listeners khác trong cùng group vẫn chạy và được gán partition chứa event, event có thể được xử lý ngay cả khi một listener container bị dừng; test phải kiểm soát **toàn bộ members/assignment liên quan**. Ngoài ra, khi broker còn sống nhưng consumer dừng, `kafkaTemplate.send().get()` là producer ack độc lập với consumer.

### 12.3. Cleanup khi test fail

Đừng để listener bị stop nếu assertion ném exception trước `listener.start()`. Dùng `try/finally` để restore listener hoặc để test suite có container/context riêng và lifecycle cleanup. Nếu restart bị lỗi, báo failure chứ không âm thầm nuốt exception; một listener bị dừng có thể làm nhiều tests tiếp theo time out.

## 13. Crash sau DB commit nhưng trước offset commit: bài kiểm tra quan trọng nhất

Một failure window tiêu biểu:

```mermaid
sequenceDiagram
    participant K as Kafka
    participant C1 as Consumer instance A
    participant DB as PostgreSQL
    participant C2 as Consumer instance B
    K->>C1: Deliver event E at offset 27
    C1->>DB: BEGIN / update Order + inbox E
    DB-->>C1: COMMIT successful
    Note over C1: Checkpoint: DB committed, offset not committed
    C1--xK: Process crash / connection closed
    Note over K: Group committed offset still before E
    C2->>K: Join same group, receive partition
    K->>C2: Redeliver event E
    C2->>DB: Detect event E already processed
    C2->>K: Ack/commit offset after dedupe
```

### 13.1. Điều kiện để tái hiện đúng

- Group có committed offset **trước event E**.
- Consumer A đã poll E, xử lý và **DB transaction hoàn tất commit**.
- Chưa có offset commit bao trùm E.
- Consumer A bị **crash/kill thực** hoặc lỗi được chèn trước acknowledgement (không chỉ gọi graceful stop có thể auto-commit).
- Consumer B khởi động **cùng group ID**; nhận partition chứa E.
- DB vẫn giữ committed row/inbox E xuyên restart.

Nếu thay group ID khi restart, Kafka sẽ tạo một group mới và có thể replay records theo reset policy; đó là một **replay test khác**, chưa chứng minh xử lý cùng group sau crash.

### 13.2. Dùng checkpoint tại ranh giới commit, không dùng sleep

Trong worker process test có thể thiết kế test-only hook:

```java
void handleWithControlledCheckpoint(
        OrderCreated event,
        Acknowledgment acknowledgment) {
    // Business method đi qua Spring proxy/TransactionTemplate.
    reservationProcessor.processAndCommit(event);

    checkpoint.signal("db-committed", event.eventId());
    checkpoint.awaitPermission("allow-offset-ack", event.eventId());

    acknowledgment.acknowledge();
}
```

`checkpoint` là test seam **có điều kiện chỉ bật trên test environment**; không phải API Spring có sẵn. Hook phải chạy **sau khi transaction đã commit thực**, ví dụ service `@Transactional` được gọi qua proxy và trả về sau commit hoặc một `TransactionTemplate.execute(...)` đã kết thúc. Nếu hook đặt ngay sau `repository.saveAndFlush()` **trong cùng transaction**, nó chứng minh flush chứ không phải commit.

### 13.3. Crash worker là thao tác khác stop listener

Thiết kế đáng tin có **consumer process/container riêng**, còn JUnit điều phối ở process khác:

1. Khởi động Kafka/PostgreSQL test, seed event E và committed group baseline.
2. Khởi động consumer A với same group và manual ack semantics.
3. Đợi checkpoint `db-committed:E` từ consumer A.
4. Kiểm tra group committed offset chưa vượt qua E, bằng Admin/consumer offset inspection khi có thể.
5. Kill consumer A **không graceful**; barrier không bị release để ack.
6. Khởi động consumer B với cùng group/config và DB.
7. Chờ partition assignment và delivery của E tới B.
8. Assert inbox một row/Order một effect; Inventory không tạo duplicate reservation.
9. Chờ committed offset sau successful processing, không để test kết thúc ở “listener called twice”.

Tùy runtime, việc kill một container/process có thể kích hoạt timeout/rebalance mất vài giây; dùng readiness/assignment events và overall deadline. Đừng kill JVM chứa **chính JUnit test** nếu cần nó tiếp tục assertions.

### 13.4. Đâu là kết luận hợp lệ?

Nếu probe ghi consumer A đã xử lý E, B đã nhận E lần nữa và DB vẫn có **một** business effect, test chứng minh **tính idempotent của handler khi redelivery trong failure window ấy**. Nó không tự chứng minh provider external idempotency nếu Inventory chưa được đo. Cần thêm provider ledger/request journal nếu operation phát HTTP write.

## 14. Thiết kế consumer idempotent bằng PostgreSQL inbox/processed-event ledger

Một ledger tối thiểu có thể dùng khóa duy nhất theo consumer và event:

```sql
CREATE TABLE processed_events (
    consumer_name TEXT NOT NULL,
    event_id TEXT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
```

Khóa `(consumer_name,event_id)` giúp một sự kiện có thể được các consumer nghiệp vụ **khác nhau** xử lý độc lập, trong khi cùng consumer dedupe redelivery. Trong hệ multi-tenant, phải xem event ID có globally unique theo contract hay cần thêm `tenant_id`/producer identity vào unique key.

### 14.1. Kiểm tra atomicity của inbox + business update

```java
@Service
class OrderEventProcessor {
    private final JdbcTemplate jdbc;

    OrderEventProcessor(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void processAndCommit(OrderCreated event) {
        int inserted = jdbc.update(
            """
            INSERT INTO processed_events(consumer_name, event_id)
            VALUES (?, ?)
            ON CONFLICT DO NOTHING
            """,
            "reservation-consumer",
            event.eventId()
        );

        if (inserted == 0) {
            return; // Đã xử lý business operation này.
        }

        jdbc.update(
            """
            UPDATE orders
            SET status = 'CONFIRMED'
            WHERE order_id = ?
            """,
            UUID.fromString(event.orderId())
        );
    }
}
```

Đây là **ví dụ tập trung vào transaction PostgreSQL**. Nó giả định `orders.order_id` kiểu UUID, `processed_events` cùng datasource/transaction manager, event hợp lệ và row order đã tồn tại. Trong sản phẩm, cần kiểm tra số rows update, tenant/authorization, trạng thái transition hợp lệ và xử lý lỗi; không commit inbox marker nếu business operation không thực sự hoàn thành.

**Atomicity:** `INSERT processed_events` và `UPDATE orders` nằm trong **cùng DB transaction** khi method `@Transactional` được gọi qua Spring proxy. Nếu update ném lỗi, inbox insert rollback theo transaction; redelivery có thể thử lại. Dùng PostgreSQL Testcontainer để kiểm tra unique constraint/transaction thật, không chỉ Mockito verification.

### 14.2. Concurrent duplicate deliveries

Hai workers có thể nhận cùng event gần như đồng thời (ví dụ replay/group restart hoặc duplicate producer records). Unique constraint của PostgreSQL giúp serialize/giải quyết insert conflict theo isolation. Test phải chạy concurrent handlers trên DB thật và assert:

- Một xử lý thành công business transition.
- Các bản duplicate không tạo effect mới.
- Transaction đang lock/đợi unique constraint có timeout/backoff phù hợp.
- Nếu một worker fail và rollback, worker khác có cơ hội xử lý; không để `processed` marker commit trước khi business complete.

### 14.3. Inbox không bảo vệ được HTTP effect xảy ra trước DB marker

Nếu `processAndCommit` **gọi Inventory HTTP trước khi ghi/commit inbox**, Inventory có thể commit reservation nhưng DB transaction rollback hoặc connection đứt, dẫn tới retry gọi Inventory lần nữa. Inbox chỉ bảo vệ effects được commit **trong cùng PostgreSQL transaction**. Với side effect ngoài DB cần **provider idempotency key**, một durable reservation workflow state/outbox hoặc reconciliation; không mô tả inbox SQL như một transaction distributed toàn cục.

### 14.4. Kiểm tra marker không phải ghi “đã xử lý” quá sớm

Phản ví dụ:

```text
INSERT processed_events(E) COMMIT
CALL Inventory (timeout/fail)
UPDATE orders status (never executes)
```

Khi Kafka redeliver E, consumer nhìn thấy marker và bỏ qua, dù nghiệp vụ chưa xong. Giải pháp: transaction atomic marker + local business state **chỉ sau completion thích hợp**, hoặc lưu state machine `PENDING/IN_PROGRESS/COMPLETED/RETRYABLE` với lease/recovery semantics, không dùng boolean processed một cách máy móc.

## 15. Manual acknowledgement trong Spring Kafka: kiểm tra đúng mốc

Khi muốn chủ động kiểm soát ack sau commit, có thể dùng container factory cấu hình `AckMode.MANUAL_IMMEDIATE` hoặc `MANUAL` theo semantics cần thiết, với `enable.auto.commit=false`.

```java
@Bean
ConcurrentKafkaListenerContainerFactory<String, String>
manualAckKafkaListenerContainerFactory(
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

Và listener:

```java
@KafkaListener(
    id = "reservation-listener",
    topics = "${app.kafka.orders-topic}",
    groupId = "${app.kafka.reservation-group}",
    containerFactory = "manualAckKafkaListenerContainerFactory"
)
public void onMessage(
        ConsumerRecord<String, String> record,
        Acknowledgment ack) {
    OrderCreated event = decodeAndValidate(record.value());
    processor.processAndCommit(event); // DB transaction completed.
    ack.acknowledge();
}
```

`@KafkaListener` ở đây dùng Spring placeholders `app.kafka.orders-topic` và `app.kafka.reservation-group` của test config. Imports/gói API theo Spring Kafka version; `processor` và `decodeAndValidate` là collaborators minh họa.

**Lưu ý về semantics:** `MANUAL_IMMEDIATE` có thể commit ngay khi `acknowledge()` được gọi trên consumer thread, nhưng tính đồng bộ và kết quả commit chịu ảnh hưởng `syncCommits`, broker availability và configuration. `MANUAL` có thể batch ack/commit theo cơ chế container. Muốn chứng minh offset đã commit, truy vấn committed group offset sau khi event xử lý, không chỉ spy `ack.acknowledge()`.

### 15.1. Không mix auto commit và manual ack tùy tiện

Nếu `enable.auto.commit=true`, broker offset có thể được commit theo cadence của Kafka client không tương ứng với business transaction, làm checkpoint “DB commit trước ack” không đáng tin. Với Spring Kafka containers, mặc định và hỗ trợ liên quan Kafka versions có thể khác; test cần assert **effective consumer properties và ack mode** trong context đang chạy.

### 15.2. Error handler có thể làm offset tiến lên ngoài mong đợi

`DefaultErrorHandler`, retry/recoverer, DLT recoverer và `ackAfterHandle`/commitRecovered có thể quyết định offset được coi là recovered sau lỗi. Nếu bài test cần redelivery của event sau restart, hãy kiểm soát error handler và retry policy. Một `@KafkaListener` ném exception **không bảo đảm** event luôn ở lại offset chưa commit mãi mãi.

### 15.3. Offset là partition-scoped

Kafka lưu offset theo `(group, topic, partition)`. Commit `offset n+1` biểu thị vị trí tiếp theo cần đọc theo semantics; nó không xác nhận một message ID toàn cục. Khi quan sát consumer restart, ghi lại topic, partition, record offset và group ID; không chỉ ghi `eventId`.

## 16. Kiểm tra consumer restart sau offset commit

Sau khi handler thành công và offset được commit, một restart cùng group thường **không giao lại** record đã được xác nhận, nếu không có `seek`/offset reset/replay theo policy:

1. Publish event E và chờ business completed.
2. Quan sát committed offset của group/partition đã vượt E.
3. Dừng và restart consumer theo lifecycle test.
4. Đợi assignment.
5. Kiểm tra E không bị xử lý lại do restart thông thường.
6. Publish event F mới và xác minh listener tiếp tục hoạt động.

Điểm (5) là negative condition khó chứng minh chỉ bằng `sleep` ngắn; có thể assert **committed offset trước/sau restart** và consumer được assignment, sau đó publish **sentinel event F** để chứng minh consumer hoạt động và tiến lên mà không xử lý E lại. Dùng probe delivery count với một observation window đã định nghĩa, không khẳng định “không thể redeliver E trong mọi tình huống tương lai”.

### 16.1. Đừng gọi seek-to-beginning là restart thông thường

Nếu test restart với `seekToBeginning()`, xóa committed group offsets hoặc đổi group ID, Kafka có thể replay record E theo thiết kế. Đó là test **replay/backfill**, và consumer idempotency vẫn phải chịu được; nhưng không nên diễn giải là consumer restart bình thường đã làm mất offset.

### 16.2. Graceful shutdown có thể hoàn tất record đang xử lý

Trong Spring Kafka, `stop()` thường là graceful lifecycle operation. Nếu muốn test **crash trước offset commit**, hãy dùng worker process/kill checkpoint hoặc chính sách fault rõ. Nếu muốn test **graceful shutdown**, assert listener hoàn tất/dừng trong shutdown timeout và không để message xử lý dở bị mất, theo container configuration.

## 17. Broker mất kết nối khi producer đang gửi: acknowledgement có thể không chắc chắn

Producer Kafka gửi record theo cơ chế bất đồng bộ. Có ít nhất ba kết quả khác nhau:

- **Không kết nối được broker trước khi gửi:** record có thể chưa được broker nhận.
- **Record đã tới broker nhưng acknowledgement thất lạc:** producer có thể nhận lỗi/timeout dù record đã nằm trong log.
- **Producer nhận success ack:** xác nhận theo `acks`/cluster configuration, không có nghĩa consumer đã xử lý hay PostgreSQL đã commit.

```mermaid
sequenceDiagram
    participant P as Kafka producer
    participant K as Kafka broker
    participant C as Consumer
    P->>K: Produce event E
    K->>K: Append record E
    Note over P,K: Ack bị mất do network reset
    P--xK: Timeout / request failed
    P->>K: Producer retry theo config
    K-->>P: Ack eventual
    K->>C: E có thể được delivered
```

### 17.1. Các timeout/ack cấu hình khác nhau

| Thuộc tính hoặc API | Tầng kiểm soát | Không được suy ra |
| --- | --- | --- |
| `acks=all` | Broker xác nhận theo ISR/replication policy | Consumer đã commit |
| `enable.idempotence=true` | Kafka producer protocol dedupe theo scope | HTTP Inventory exactly once |
| `request.timeout.ms` | Chờ response một request produce | Tổng retry budget luôn bằng giá trị ấy |
| `delivery.timeout.ms` | Upper bound delivery theo producer configuration | Record không tồn tại khi future fail |
| `max.block.ms` | Blocking khi metadata/buffer availability hạn chế | Broker chưa nhận record trước đó |
| `KafkaTemplate.send(...)` | Future cho asynchronous send | Đồng nghĩa message đã persisted |
| `future.get(5, SECONDS)` | Giới hạn thời gian **caller chờ future** | Hủy producer send hoặc rollback broker write |

Các ràng buộc giữa `delivery.timeout.ms`, `request.timeout.ms`, `linger.ms` và retries tùy Kafka client version; test nên kiểm tra effective settings. Đừng hạ `delivery.timeout.ms` quá thấp để CI chạy nhanh rồi vô tình tạo behavior khác production mà bài học không đề cập.

### 17.2. Kiểm tra producer recovery với Testcontainers

Một scenario:

1. Producer được cấu hình với broker test thật và `eventId=E`.
2. Làm broker không reachable qua proxy ở network path thực **trước khi gửi**.
3. Thử `send` và chờ outcome có deadline; assert lỗi/retention retry policy đúng.
4. Khôi phục network; test producer gửi lại (hoặc outbox publisher retry) theo cùng logical event ID.
5. Dùng Kafka inspection consumer với group riêng để kiểm tra event E và các bản ghi nếu có.
6. Dùng business consumer có inbox dedupe và assert **một committed effect** dù E xuất hiện nhiều lần.

Đặc biệt, **broker log append count** không nhất thiết bằng số lời gọi `send`; producer retries có thể được Kafka idempotence protocol dedupe. Với network fault sau append/before ack, test cần kiểm soát chính xác mốc ack nếu muốn gọi đó là bài test “lost acknowledgement”, không đơn giản stop broker rồi giả định lỗi xảy ra đúng cửa sổ.

### 17.3. Outbox chống mất ý định publish, không chống mọi duplicate

Nếu Order đã commit `orders` + `outbox` nhưng Kafka down, publisher giữ event ở trạng thái retryable. Khi broker trở lại, publisher gửi và đánh dấu published theo delivery policy. Cửa sổ **Kafka đã ack, DB cập nhật marker published bị lỗi** có thể dẫn tới gửi lại sau restart. Vì vậy event ID và consumer dedupe cần nhất quán; không tuyên bố outbox cho exactly-once end-to-end.

## 18. Broker disconnect khi consumer đang chạy: kiểm tra reconnect và backlog

Broker outage tạm thời thường tạo log network/reconnect ở Kafka client và có thể tác động `poll`, offset commits hoặc group coordinator. Nếu consumer JVM vẫn sống, client có thể tự reconnect sau khi broker trở lại, **không cần restart listener**.

### 18.1. Kịch bản broker unreachable → healthy

```text
Given:
  Kafka broker healthy, topic/group ready.
  Consumer đã nhận partition assignment.
  Event E1 đã xử lý thành công.

When:
  Cắt đường TCP consumer -> broker (fault proxy riêng).
  Tạo event E2 bằng producer có đường khác hoặc outbox pending.
  Xác minh consumer chưa thể đọc E2 trong outage window.
  Khôi phục kết nối broker.

Then:
  Consumer reconnect/rejoin group.
  E2 được nhận và xử lý thành công trong deadline.
  DB/inbox chỉ có một business effect cho E2.
  Các lỗi kết nối không gây xử lý trùng ngoài policy.
```

**Lưu ý topology:** nếu cùng proxy chặn producer và consumer, producer có thể **không gửi E2 vào broker** trong thời gian outage; lúc đó cần giữ E2 ở outbox hoặc publish sau khôi phục. Đừng assert “consumer bỏ sót event” khi chính producer chưa publish được.

### 18.2. Test muốn kiểm tra điều gì?

| Câu hỏi | Oracle phù hợp |
| --- | --- |
| Client thực sự mất broker connectivity? | Proxy state, client metrics/logs, failed poll/commit/connect |
| Broker có lưu E2 trong outage? | Admin/inspection consumer qua đường kết nối còn tốt |
| Consumer reconnect thành công? | Partition assignment/rejoin, consumed sentinel |
| Messages backlog được xử lý? | Committed business rows, inbox entries |
| Offset đã commit? | Admin group offset inspection |
| Không có duplicate effect? | Unique ledger/provider state, không chỉ handler count |

### 18.3. Không nhầm reconnect với restart

Một consumer có thể rơi vào chu kỳ disconnect/connect nhiều lần khi network chập chờn. Nếu test chỉ restart Spring context sau đó rồi thấy xử lý được E2, nó chứng minh **startup mới hoạt động**, chưa chứng minh client đang chạy có khả năng reconnect. Cần ít nhất một test recovery **giữ nguyên consumer process/JVM**.

### 18.4. Broker đơn lẻ không đo failover

Một Kafka Testcontainer đơn lẻ bị stop rồi start có thể đổi mapped port hoặc cần khởi tạo lại broker storage tùy cách lifecycle được thực hiện. Bài test đó khác với việc một broker trong cluster nhiều node chết rồi partition leader chuyển node khác. Đừng dùng kết quả single-broker stop/start để kết luận cluster failover/ISR durability đã đạt.

## 19. Toxiproxy: tiêm lỗi kết nối Kafka mà không nhầm đường mạng

Toxiproxy có thể inject latency, timeout, packet loss, bandwidth limit hoặc cut connection giữa application và dependency. Với Kafka, cấu hình phức tạp hơn HTTP: bootstrap server chỉ là **điểm discovery**; client nhận `advertised.listeners`/metadata rồi có thể kết nối **trực tiếp** tới broker advertised address, bypass proxy.

```mermaid
flowchart LR
    C["Kafka consumer"] --> PX["Toxiproxy"]
    PX --> B["Kafka broker"]
    C -.->|"Bypass nếu metadata chỉ broker address trực tiếp"| B
```

### 19.1. Điều kiện để fault có hiệu lực

- Consumer/producer được cấu hình sử dụng **endpoint qua proxy**, không dùng broker direct endpoint.
- Broker metadata trả advertised endpoint mà client có thể truy cập **thông qua proxy** hoặc dùng Kafka-aware network setup phù hợp.
- Proxy chặn đúng connection của client cần test, không cắt nhầm AdminClient/producer vẫn đang tạo fixture.
- Có metric/connection evidence chứng minh requests thật đi qua proxy.
- Test dùng một fault proxy riêng hoặc có ownership rõ, không chặn brokers đang phục vụ tests khác.

Trong topology Kafka với nhiều broker leaders/partitions, một proxy đơn lẻ trước bootstrap không đủ để fault mọi broker connection. Cần set up proxies/advertised listeners theo topology hoặc chọn fault ở network namespace phù hợp. Đây là **điểm thường làm fault test PASS giả**: proxy bị cắt nhưng consumer vẫn đọc bình thường vì đã bypass.

### 19.2. Không dùng `KafkaContainer.stop(); start()` như bài test reconnect duy nhất

Stop container có thể gây mất broker state hoặc thay endpoint tùy lifecycle. Nếu cố test network outage tạm và giữ record durability, proxy/controlled network partition thường sát hơn. Nếu muốn test broker process crash, dùng một container/cluster setup hỗ trợ restart với data volume và advertised endpoints ổn định; phải đo broker readiness trước khi chờ consumer recovery.

### 19.3. Network reset có thể để commit outcome chưa rõ

Offset commit request có thể đã tới broker nhưng ack trả về bị mất. Consumer có thể báo commit failure/timeout trong khi committed offset đã tiến lên. Test phải phân biệt **client error** với **group offset thực lưu**. Đọc committed offsets từ một AdminClient/inspection connection độc lập sau khi network phục hồi, không chỉ dựa vào error callback.

## 20. Consumer group rebalance và in-flight records

Rebalance xảy ra khi group membership hoặc partition ownership thay đổi (ví dụ thêm consumer, crash một member, session timeout, poll interval violation). Đây là một tình huống riêng so với “broker chết”.

### 20.1. Kịch bản hai consumers và partition ownership

```text
Topic: order.created, 2 partitions
Group: reservation-it

Before:
  Consumer A owns partition 0
  Consumer B owns partition 1

During:
  A crashes while processing offset 27 on partition 0.
  Group detects loss and reassigns partition 0.

After:
  B may own partition 0 and 1.
  B resumes partition 0 from committed offset.
  E at 27 may be processed again if not committed.
```

Partition assignment thực phụ thuộc assignor (range/cooperative-sticky, static membership, phiên bản Kafka) và số members/partitions. Không hardcode “consumer B chắc chắn nhận partition 0” nếu group có nhiều members hoặc assignor khác; chờ assignment event và inspect actual ownership.

### 20.2. `session.timeout.ms` và `max.poll.interval.ms` đo hai vấn đề

| Cấu hình | Phạm vi | Triệu chứng thường gặp |
| --- | --- | --- |
| `session.timeout.ms` | Broker/coordinator xem member còn sống qua heartbeats | Member bị loại khi mất heartbeat |
| `heartbeat.interval.ms` | Cadence gửi heartbeat (theo client/group protocol) | Tốc độ phát hiện membership liên quan config |
| `max.poll.interval.ms` | Khoảng cách tối đa giữa poll calls của consumer | Processing/blocking quá lâu có thể gây group rebalance |
| `max.poll.records` | Số records tối đa trả về mỗi poll | Ảnh hưởng thời gian xử lý batch |

Thời điểm rebalance và behavior có thể thay đổi với group protocol/consumer client version; **đừng chỉ rút session timeout cực thấp** để “tạo crash” nếu thực ra gây flaky group join trên CI. Sử dụng controlled process kill hoặc member join/leave rồi chờ assignment.

### 20.3. Cooperative vs eager rebalance

Với cooperative rebalancing, một số partitions có thể được revoke/assign theo nhiều bước để giảm gián đoạn; với eager rebalance, ownership thay đổi rộng hơn. Test phải quan sát các events/callbacks thực tế và đảm bảo handler không ghi duplicate side effects, thay vì assert đúng một thứ tự callback cố định cho mọi Kafka version.

### 20.4. `onPartitionsRevoked` không phải cơ chế rollback từ xa

Nếu consumer đã gọi Inventory rồi partition bị revoke, callback không thể tự thu hồi reservation tại provider. Có thể dùng callback để commit/flush state/stop new processing theo policy, nhưng business recovery vẫn cần idempotency/compensation. Không gọi `onPartitionsRevoked` rồi coi E chưa từng được xử lý.

## 21. Poison messages, retry và Dead Letter Topic/Queue sau restart

Một event có JSON invalid, schema không tương thích hoặc vi phạm domain contract có thể khiến consumer fail liên tục. Nếu sau restart cùng offset nó vẫn fail, listener có thể bị kẹt **poison-pill loop** mà không xử lý được backlog sau event.

### 21.1. Phân loại lỗi và chọn hành vi

| Lỗi | Thường làm gì? | Điều test phải kiểm tra |
| --- | --- | --- |
| Broker temporarily unavailable | Reconnect/backoff | Không đưa business event vào DLT chỉ vì broker outage |
| PostgreSQL connection transient | Retry theo budget | Không commit offset quá sớm |
| Inventory HTTP 503 | Retry/delay/durable recovery | Stable idempotency key |
| Invalid JSON/schema | Không retry vô hạn | Error handling/deserialization recovery hoặc DLT |
| Unknown required event type | Reject/quarantine theo contract | Không vô tình bỏ qua không audit |
| Data violates domain invariant | Fail/park/review hoặc reject theo contract | Không tạo business effect giả |
| Unauthorized Kafka principal/ACL | Fail configuration, alert | Không coi là lỗi transient mãi |

### 21.2. Spring Kafka error handler và DLT minh họa

```java
@Bean
DefaultErrorHandler orderErrorHandler(
        KafkaTemplate<Object, Object> template) {
    DeadLetterPublishingRecoverer recoverer =
        new DeadLetterPublishingRecoverer(
            template,
            (record, error) -> new TopicPartition(
                record.topic() + ".DLT",
                record.partition()
            )
        );

    DefaultErrorHandler handler = new DefaultErrorHandler(
        recoverer,
        new FixedBackOff(200L, 2L)
    );
    handler.addNotRetryableExceptions(
        InvalidOrderEventException.class
    );
    return handler;
}
```

Đây là mẫu minh họa dùng Spring Kafka/ Spring Framework versions hỗ trợ. `FixedBackOff(200L,2L)` trong Spring backoff diễn tả khoảng 200 ms và tối đa **hai lần thực hiện backoff/retry** theo semantics API; listener retry thực có thể chịu ảnh hưởng error handler/record processing. DLT `<topic>.DLT` cần được tạo với số partitions và serializers/phân vùng tương thích; nếu topic chưa có đúng partition index, recoverer cũng có thể fail.

**Quan trọng:** lỗi deserialization có thể xảy ra **trước khi listener method được gọi**. Cần `ErrorHandlingDeserializer`/container error handler phù hợp nếu muốn chuyển poison bytes sang DLT; `try/catch` trong listener không nhận được một record mà deserializer đã loại ở poll path.

### 21.3. Offset sau khi recover lên DLT

Khi error handler “recover” thành công, container có thể tiến offset theo `ackAfterHandle`, manual-ack and `commitRecovered` policies. DLT publish cũng là một operation có thể fail khi broker down; nếu offset tiến lên **trước khi DLT được lưu** theo contract, message có thể bị mất khỏi đường xử lý. Một DLT integration test phải assert cả:

1. Record lỗi xuất hiện ở DLT với correlation metadata hợp lệ.
2. Committed offset của business group tiến theo recovery policy.
3. Record hợp lệ **sau poison event** được xử lý.
4. Không tạo Order/Inventory effect cho poison event.

### 21.4. DLT không phải nơi xóa lỗi vĩnh viễn

DLT là đường cách ly/hậu kiểm; cần owner, alert, retention, schema, ACL, replay policy, idempotency và cách xử lý dữ liệu nhạy cảm. Chỉ thấy DLT record tồn tại không đồng nghĩa vấn đề đã được giải quyết. Khi replay DLT, event ID/operation key phải được giữ hoặc biến đổi theo một contract rõ ràng để không gây duplicate effect.

## 22. Kafka transactions và giới hạn của “exactly-once”

Một luồng **consume Kafka → transform → produce Kafka** có thể sử dụng Kafka transactions, transactional producer và offset trong cùng Kafka transaction. Khi cấu hình đúng, consumer downstream dùng `isolation.level=read_committed` chỉ thấy committed transactional records, và offset được gửi vào transaction theo semantics của framework.

```mermaid
sequenceDiagram
    participant K as Kafka input topic
    participant C as Stream consumer
    participant T as Kafka transaction
    participant O as Kafka output topic
    K->>C: Read record E
    C->>T: Begin Kafka transaction
    C->>O: Produce derived event F
    C->>T: Send consumed offset to transaction
    T-->>O: Commit Kafka writes + offset
```

Đó là **atomicity trong Kafka domain** theo configuration. Không nên mở rộng kết luận sang hệ thống có PostgreSQL/Inventory mà không có protocol bổ sung:

```text
Kafka offset + Kafka output topic  -> có thể nằm trong Kafka transaction
PostgreSQL orders / inbox          -> DB transaction khác
Inventory HTTP reservation         -> remote side effect khác
```

### 22.1. Hai failure windows trong mô hình DB + Kafka

| Thứ tự | Nếu crash giữa hai commit | Rủi ro |
| --- | --- | --- |
| PostgreSQL commit rồi Kafka offset commit | Event có thể redeliver | Duplicate processing nếu không có inbox/idempotency |
| Kafka offset commit rồi PostgreSQL commit | Event có thể không redeliver dù DB chưa commit | Mất business effect |

Các frameworks có thể điều phối thứ tự commit giữa transaction managers, nhưng **không tự tạo distributed two-phase commit** cho tất cả dependencies. Một test phải cố ý chèn failure ở hai cửa sổ, không chỉ assert `@Transactional` hiện diện.

### 22.2. Cần kiểm tra cấu hình thực

Với Kafka transactions/EOS, test cần xác minh những yếu tố liên quan:

- Producer transactional ID/prefix, idempotence, Kafka client/broker compatibility.
- Container transaction manager và listener factory thực sự dùng transaction.
- Offset được gửi/commit theo đường transactional processing mong đợi.
- Consumer đọc transactional topic với `read_committed` khi contract yêu cầu.
- Transaction aborted không bị đọc như committed output.
- Không dùng một `transactional.id` cố định chung cho nhiều concurrent producer instances khiến fencing ngoài ý muốn.

Test chỉ nhìn một output record sau happy path chưa chứng minh transaction abort/recovery. Chèn lỗi sau produce trước transaction commit, assert output chưa visible với `read_committed` consumer và input được xử lý lại theo protocol, không duplicate business effect.

### 22.3. Kafka Streams khác custom @KafkaListener

Kafka Streams có processing guarantees và state stores riêng; một `@KafkaListener` custom consumer với JDBC, HTTP calls và manual ack **không tự hưởng toàn bộ Kafka Streams exactly-once guarantee**. Khi chuyển thiết kế, phải xác định framework, transactional IDs, state store changelogs và boundaries cụ thể.

## 23. RabbitMQ/AMQP: unacked delivery khi channel hoặc connection mất

Với RabbitMQ/AMQP 0-9-1, một consumer nhận message từ queue và có thể:

- `basicAck(deliveryTag,false)`: xác nhận delivery đã được xử lý.
- `basicNack(deliveryTag,false,true)`: từ chối và yêu cầu requeue (tùy chính sách).
- `basicReject(deliveryTag,false)`: từ chối không requeue, có thể đi DLX theo cấu hình.
- Sử dụng auto-ack mode ở protocol level, trong đó broker có thể coi delivery đã hoàn thành trước khi business commit.

Khi **consumer channel/connection đóng** mà delivery vẫn unacked, broker thường requeue delivery để consumer khác nhận. Đó không phải Kafka offset; `deliveryTag` có phạm vi **channel**, không dùng làm event ID/idempotency key xuyên reconnect.

```mermaid
sequenceDiagram
    participant R as RabbitMQ
    participant A as Consumer A
    participant DB as PostgreSQL
    participant B as Consumer B
    R->>A: Deliver message M (tag=42)
    A->>DB: Commit business effect of M
    Note over A,R: A loses connection before basicAck
    R->>R: Requeue unacked M
    R->>B: Redeliver M (new tag)
    B->>DB: Deduplicate by stable messageId
    B->>R: basicAck(new delivery tag)
```

### 23.1. RabbitMQ Testcontainers

```java
@Testcontainers
@SpringBootTest
class RabbitConsumerRestartIT {

    @Container
    static final RabbitMQContainer RABBIT =
        new RabbitMQContainer(
            DockerImageName.parse(
                "rabbitmq:3.13-management-alpine"
            )
        );

    @DynamicPropertySource
    static void rabbit(DynamicPropertyRegistry registry) {
        registry.add("spring.rabbitmq.host", RABBIT::getHost);
        registry.add(
            "spring.rabbitmq.port",
            RABBIT::getAmqpPort
        );
        registry.add(
            "spring.rabbitmq.username",
            RABBIT::getAdminUsername
        );
        registry.add(
            "spring.rabbitmq.password",
            RABBIT::getAdminPassword
        );
    }
}
```

Đây là khung minh họa dùng Testcontainers RabbitMQ module theo versions tương thích. Các API credential có thể khác theo version, và admin account trong container disposable không đồng nghĩa setup ACL production-like. Khi cần test permissions, provision application principal riêng, exchange/queue/vhost test scope và positive/negative ACL cases.

### 23.2. Manual acknowledgement trong Spring AMQP

```java
@RabbitListener(
    queues = "${app.amqp.orders-queue}",
    ackMode = "MANUAL"
)
public void handle(
        OrderCreated event,
        Channel channel,
        @Header(AmqpHeaders.DELIVERY_TAG) long deliveryTag)
        throws IOException {
    processor.processAndCommit(event);
    channel.basicAck(deliveryTag, false);
}
```

Mẫu này giả định listener nhận DTO đã deserialize thành công, queue/binding đã provision và `processor.processAndCommit` hoàn tất DB transaction. Nếu processing fail, cần cấu hình nack/reject/retry/DLX và exception handler có chủ đích. Không gọi `basicAck` trong `finally` khi business transaction chưa thành công.

### 23.3. Test mất connection đúng thời điểm

1. Publish message M có `messageId`/operation key tổng hợp riêng.
2. Consumer A nhận M, commit DB effect; dùng checkpoint **trước `basicAck`**.
3. Đóng/kill channel hoặc consumer process; không gửi ack.
4. Chờ RabbitMQ broker requeue/redeliver M theo queue settings.
5. Consumer B (cùng queue) nhận M, kiểm tra inbox và không tạo duplicate.
6. Ack M bằng **deliveryTag mới** trên channel B.
7. Assert queue không còn unacked/ready delivery thuộc M sau recover theo contract.

Với `prefetch` lớn hoặc nhiều messages đồng thời, broker có thể requeue nhiều deliveries khi channel đóng; dùng queue/test scope riêng, kiểm soát prefetch và message IDs để tránh assertions nhầm.

### 23.4. RabbitMQ publisher confirm khác consumer ack

Publisher confirm từ broker là bằng chứng broker đã tiếp nhận publish theo settings; consumer `basicAck` là xác nhận riêng của **delivery tới một consumer**. Mất publisher confirm có thể dẫn đến producer publish lại, ngay cả khi message đã được enqueue. Cần dùng stable message IDs/dedupe và không lấy publisher confirm success làm bằng chứng handler DB đã commit.

### 23.5. DLX, TTL và requeue vô hạn

`basicNack(requeue=true)` vô điều kiện có thể tạo hot loop với poison message. Queue dead-letter policy, retry queues với TTL, max redeliveries/headers hoặc Spring AMQP retry/recoverer phải được thiết kế rõ. Test xác minh poison message đi DLQ theo policy và message hợp lệ phía sau vẫn được xử lý, không chỉ đo consumer đã ném exception.

## 24. Inventory HTTP sau broker restart: duplicate requests khác duplicate reservations

Consumer có thể gọi `POST /reservations` trước khi ghi marker processed vào PostgreSQL. Khi broker disconnect hoặc consumer restart đúng lúc, lần xử lý sau có thể gọi HTTP thêm lần nữa. Hai số đếm khác nhau:

\[
\text{HTTP requests received by Inventory} \ge
\text{Inventory business reservations committed}
\]

Trong contract idempotent, số requests có thể là 2–3 trong khi chỉ một reservation được tạo. Một HTTP stub trả success hai lần **chưa chứng minh provider** đang dedupe; phải có provider-stateful test hoặc Inventory implementation + test DB.

### 24.1. Giữ operation key ổn định xuyên Kafka redelivery

```java
record ReservationRequest(
    String orderId, String sku, int quantity
) {}

void reserveFor(OrderCreated event) {
    String key = event.reservationOperationKey();
    inventoryRestClient.post()
        .uri("/reservations")
        .header("Idempotency-Key", key)
        .body(new ReservationRequest(
            event.orderId(), event.sku(), event.quantity()
        ))
        .retrieve()
        .toBodilessEntity();
}
```

`inventoryRestClient` là `RestClient` đã cấu hình base URL test, DTOs là domain minh họa. Không tạo `UUID.randomUUID()` **bên trong mỗi attempt** làm idempotency key. Operation key có thể cần `tenantId`, request version và reservation sequence để không dedupe nhầm hai nghiệp vụ hợp lệ khác nhau.

### 24.2. Test “provider đã commit nhưng consumer crash”

| Bước | Hành động | Quan sát |
| --- | --- | --- |
| 1 | Publish E, Consumer A gọi Inventory key K | WireMock/provider journal nhận request |
| 2 | Provider ghi một reservation và commit | Provider ledger count(K)=1 |
| 3 | Fault làm response mất, consumer không commit DB/offset | Client timeout/unknown outcome |
| 4 | Consumer A crash, B start cùng group | E redelivered |
| 5 | B gọi lại Inventory key K | Hai HTTP requests có cùng K |
| 6 | Provider trả result cũ theo idempotency | Provider ledger vẫn count(K)=1 |
| 7 | B commit Order/inbox rồi offset | Committed business state đúng |

Nếu chỉ có WireMock stateless scenario và không có provider ledger, bước (2), (6) vẫn là **assumption** chứ chưa phải integration evidence. Có thể xây một test provider stateful nhỏ và test nó, hoặc dùng Inventory service thật kết nối test database.

### 24.3. Không giữ PostgreSQL transaction mở lâu chờ remote Inventory

Gọi Inventory trong một DB transaction dài có thể giữ locks và connection khi remote server timeout. Cân nhắc workflow `PENDING_RESERVATION`/durable intent, idempotency key và separate status commits theo business contract. Test cần assert transitions/hậu quả của crash giữa các mốc thay vì mặc định một `@Transactional` bao cả HTTP là an toàn.

## 25. Fault injection phải trúng đúng cửa sổ, không chỉ trúng endpoint

```mermaid
flowchart TD
    A["Chọn fault"] --> B{"Muốn chứng minh mốc nào?"}
    B --> C["Producer before/after broker append"]
    B --> D["Consumer before/after DB commit"]
    B --> E["Consumer before/after offset ack"]
    B --> F["Inventory before/after provider commit"]
    C --> G["Checkpoint / proxy / broker instrumentation"]
    D --> G
    E --> G
    F --> G
    G --> H["Chèn fault và kiểm tra committed state"]
```

Các công cụ có vai trò khác nhau:

| Công cụ | Tạo/điều khiển | Bằng chứng không tự có |
| --- | --- | --- |
| WireMock/HTTP test server | HTTP 503, delay, drop/reset trong khả năng stub | Broker Kafka đã ack record |
| Kafka Testcontainers | Kafka client/broker semantics | Network outage nếu không inject fault |
| RabbitMQ Testcontainers | Queue/channel, ack/requeue thật | PostgreSQL exactly-once |
| Toxiproxy | TCP latency/cut giữa client/dependency | Fault đúng Kafka path nếu advertised endpoint bypass |
| Process/container kill | Consumer crash thật | Đã crash đúng mốc DB/offset nếu không checkpoint |
| Test-only latch/barrier | Dừng tại “đã DB commit, chưa ack” | Distributed atomicity tự nhiên |
| JdbcTemplate independent reader | Committed PostgreSQL state | HTTP provider effect nếu không được query |
| Kafka AdminClient | Group offsets/metadata | Listener business completion |

### 25.1. Ví dụ checkpoint có thời hạn

```java
final class ProcessingCheckpoint {
    final CountDownLatch dbCommitted = new CountDownLatch(1);
    final CountDownLatch allowAck = new CountDownLatch(1);

    void afterCommitBeforeAck() throws InterruptedException {
        dbCommitted.countDown();
        if (!allowAck.await(20, TimeUnit.SECONDS)) {
            throw new IllegalStateException(
                "No permission to acknowledge event"
            );
        }
    }
}
```

Nếu checkpoint nằm trong **một process riêng**, JUnit controller cần một kênh nhận tín hiệu/checkpoint (test HTTP endpoint, file/event test IPC, gRPC test control...) thay vì chia sẻ JVM `CountDownLatch`. Với same-process adapter test, latch hữu ích cho timing nhưng **không mô phỏng kill toàn consumer JVM**.

### 25.2. Đợi checkpoint, rồi mới cắt kết nối

Không thực hiện:

```text
send(event)
sleep(400ms)
kill(consumer)
```

vì dưới CI load, kill có thể xảy ra trước khi consumer poll hoặc sau khi offset đã commit. Thay bằng:

```text
send(event)
wait until consumer checkpoint("db-committed-before-ack", eventId)
assert offset not advanced
kill consumer without graceful ack
start replacement same group
await assignment and redelivery
assert committed business state exactly once
```

Nếu không thể chèn checkpoint ở thời điểm đó, hãy thành thật đặt scope bài test là **random crash/recovery robustness**, không khẳng định đã tái hiện một commit window cụ thể.

### 25.3. Luôn giải phóng barrier trong teardown

Dùng `try/finally` để release test latches hoặc kill test worker đúng cách nếu assertion fail. Không để một worker block mãi rồi chạy test khác trên cùng broker/group. Nếu intentional kill, phải chắc chắn JUnit controller còn sống và network resources thuộc riêng test.

## 26. Chẩn đoán test broker disconnect/consumer restart bị fail

```mermaid
flowchart TD
    A["Không thấy kết quả mong đợi sau fault"] --> B{"Producer có broker ack/event persisted?"}
    B -->|Không/không rõ| P["Outbox, producer future, Kafka broker connectivity, topic"]
    B -->|Có| C{"Consumer có assignment và thấy event?"}
    C -->|Không| G["Group ID, committed offset, reset policy, ACL, readiness"]
    C -->|Có| D{"Handler có thực hiện và DB commit?"}
    D -->|Không| DB["Exception, transaction rollback, retry/error handler, deadlock"]
    D -->|Có| E{"Offset có commit đúng thời điểm?"}
    E -->|Không| ACK["Ack mode, broker connectivity, redelivery, rebalance"]
    E -->|Có| F{"Side effect ngoài DB có đúng?"}
    F -->|Không| INV["Inventory idempotency, timeout, operation key"]
    F -->|Có| OK["PASS theo ranh giới đã kiểm chứng"]
```

### Tình huống A: Producer send success nhưng consumer không nhận

Kiểm tra topic/partition, group ID, `auto.offset.reset`, committed group offset, listener `autoStartup`, assignment và consumer serialization. Nếu test publish trước khi group mới được assignment với `latest`, record có thể nằm trước vị trí start của group. Đừng đổi `auto.offset.reset` trong production một cách vội vàng; sửa fixture/readiness của test.

### Tình huống B: Consumer restart nhận event hai lần

Đây có thể là hành vi **đúng** của at-least-once khi offset chưa commit. Câu hỏi cần hỏi là:

- DB đã commit một hay hai effects?
- Inbox unique key có ngăn processing lần hai?
- Inventory có bị reserve hai lần hay chỉ nhận hai requests với một effect?
- Group/partition/offset của event có khớp bản đã nhận trước?

Nếu business effect chỉ một, không coi delivery count=2 là lỗi nghiệp vụ. Nếu application contract tuyên bố không bao giờ redeliver, phải xác minh đó có phải giả định sai về Kafka semantics.

### Tình huống C: Test stop listener nhưng backlog vẫn bị xử lý

Có thể một consumer member khác cùng group đang chạy, hoặc listener stop hoàn tất một batch record đã poll. Kiểm tra **toàn bộ consumer members** và partition ownership, không chỉ registry container đầu tiên. Với tests về một consumer duy nhất, chỉ khởi động đúng một member, hoặc kiểm soát group/test topic riêng.

### Tình huống D: Test kill consumer nhưng event không redeliver

Kiểm tra committed offset đã vượt event **trước khi kill**, error handler/auto commit, consumer B có dùng **cùng group ID** không, event còn trong retention không và B đã được assignment chưa. Nếu offset đã commit, crash sau đó không mặc định gây replay. Nếu consumer B dùng group khác với `auto.offset.reset=latest`, cũng có thể bỏ qua event cũ.

### Tình huống E: Toxiproxy cắt connection mà consumer vẫn xử lý

Kafka client có thể đã đọc advertised broker endpoint và kết nối **bypass proxy**. Cần xem topology, metadata, client connection metrics và proxy traffic; không kết luận client resilient chỉ vì application vẫn đọc event khi proxy không nằm trên data path.

### Tình huống F: Sau broker recovery, Spring listener không hoạt động

Kiểm tra listener container `isRunning`, Kafka group membership, partition assignment, bootstrap/advertised listeners, authentication/ACL và consumer error handler có bị stop do fatal error không. Một lỗi `AuthorizationException` hoặc invalid credentials không thể được sửa bằng reconnect vô hạn; đó là security/config failure.

### Tình huống G: DLT có event nhưng offset vẫn quay lại poison

DLT publish có thể fail hoặc recovered offset chưa được commit theo `ackAfterHandle`/ack mode. Kiểm tra `DeadLetterPublishingRecoverer`, DLT partition, serializers, producer ack và group committed offset. Đừng chỉ tăng retry count khi event schema sai vĩnh viễn.

### Tình huống H: DB có two processed rows với cùng eventId

Kiểm tra unique key có bao gồm đúng consumer/tenant ID, event ID có bị biến đổi giữa retries, transactions có dùng cùng datasource/schema và migration đã áp dụng chưa. Nếu chỉ dùng in-memory `Set<String>` để dedupe, process restart sẽ mất state; cần ledger bền vững.

### Tình huống I: Redis cache/session báo trạng thái cũ sau restart

Consumer có thể cập nhật PostgreSQL nhưng Redis invalidation xảy ra sau commit và bị lỗi khi broker/worker restart. Đọc **committed PostgreSQL** trước khi kết luận event mất, rồi kiểm tra cache consistency policy, TTL/retry hoặc durable invalidation intent; không đồng nhất cache miss/stale cache với chưa xử lý event.

### Tình huống J: CI chạy riêng xanh, chạy cả suite bị timeout

Các nguyên nhân thường gặp: Testcontainers lifecycle không phù hợp Spring context cache; shared topic/group và late messages; WireMock request journal chưa reset; background listener còn chạy khi test khác cleanup DB; Kafka broker/image startup quá tải; latches chưa release; destructively stopped shared broker. Kiểm tra ownership/lifecycle trước khi chỉ tăng timeout.

## 27. Observability: đo tại broker, consumer, DB và provider

Một diagnostic event hữu ích cho test:

```text
testRunId             = it-24e9
eventId               = evt-24e9
orderId               = ord-24e9
topic                 = order.created.it
partition             = 1
recordOffset          = 27
consumerGroup         = reservation-it-24e9
consumerInstance      = worker-b
deliveryAttempt       = 2
groupCommittedOffset  = 28
businessDbCommitted   = true
inboxEffectCount      = 1
inventoryRequestCount = 2
inventoryEffectCount  = 1
failurePhase          = after_db_commit_before_offset_ack
finalOrderStatus      = CONFIRMED
```

Các giá trị trên chỉ là **một kịch bản minh họa**. `groupCommittedOffset=28` có nghĩa checkpoint kế tiếp trên partition sau record offset 27, không phải event ID 28. Khi log production, không đưa raw PII, bearer tokens, Kafka SASL passwords hay dữ liệu nhạy cảm trong payload ra logs; IDs động cũng không nên thành metric labels cardinality cao.

### 27.1. Các phép đo và nguồn bằng chứng

| Phép đo | Nguồn |
| --- | --- |
| Producer send invoked | Test adapter/producer interceptor |
| Producer acknowledged | Kafka future/callback, RecordMetadata |
| Record tồn tại tại broker | Inspection consumer/Admin/record scan hợp lệ |
| Listener started | Spring container state |
| Partition assigned | Assignment callback/container introspection |
| Delivery count của event | Consumer test probe keyed eventId |
| Committed offset | Kafka AdminClient/independent consumer group offset inspection |
| Business effect committed | PostgreSQL reader transaction độc lập |
| Provider HTTP requests | WireMock/provider access log |
| Provider reservation committed | Provider ledger/test database |
| Broker disconnect/reconnect | Fault proxy + Kafka client/broker connection metrics |

Không phải tất cả measurements có thể được thu cùng một test; chọn theo scope. Ví dụ broker connection metrics có thể chỉ cho biết client disconnect nhưng không chứng minh record đã commit.

### 27.2. Offset inspection qua AdminClient

Một phương pháp kiểm chứng offset group theo `TopicPartition`:

```java
TopicPartition tp = new TopicPartition(topic, partition);
try (AdminClient admin = AdminClient.create(
        Map.of(
            AdminClientConfig.BOOTSTRAP_SERVERS_CONFIG,
            kafkaBootstrapServers
        ))) {
    Map<TopicPartition, OffsetAndMetadata> offsets = admin
        .listConsumerGroupOffsets(groupId)
        .partitionsToOffsetAndMetadata()
        .get(10, TimeUnit.SECONDS);

    OffsetAndMetadata committed = offsets.get(tp);
    assertThat(committed).isNotNull();
    assertThat(committed.offset())
        .isGreaterThan(eventRecordOffset);
}
```

Đây là Kafka AdminClient API pattern thông dụng, phải điều chỉnh theo Kafka client version vì API method overloads có thể thay đổi. Tự tạo `AdminClient` dùng connection khác nhưng chung broker; nếu broker đang down, không thể đòi query offset thành công cho đến khi connection hồi phục. Với nhiều partitions, không so sánh offset của partition này với record ở partition khác.

### 27.3. Không biến absence assertion thành bằng chứng tuyệt đối

Ví dụ “không có event DLT trong 300 ms” không chứng minh nó sẽ không bao giờ xuất hiện. Nếu muốn assert không có unwanted side effect, cần **terminal/quiescent checkpoint**, invariant ở database và consumer đã xử lý sentinel record sau event cần xét hoặc một observation window được mô tả. Bounded polling tốt cho eventual presence; absence dưới concurrency cần thêm đồng bộ/lifecycle evidence.

## 28. CI isolation: không để bài kiểm tra outage phá cả suite

Một test chủ động ngắt broker/kill consumer/đóng channel **không thể vô tư dùng shared infrastructure**.

| State chung | Lỗi thường gặp | Biện pháp |
| --- | --- | --- |
| Kafka topic/group | Event tests khác bị consume/rebalance | Topic/group riêng hoặc IDs và assignment có kiểm soát |
| Test broker container | Một test stop broker của cả suite | Disposable broker riêng cho destructive test |
| Spring listener registry | Listener còn stop sau failed test | Restore `try/finally` hoặc context riêng |
| Toxiproxy | Toxic chưa reset/địa chỉ proxy bị bypass | Proxy riêng, verify route, cleanup |
| PostgreSQL orders/inbox | Test B xóa rows của A | Unique IDs, cleanup theo owner |
| Inventory WireMock | Scenario request count lẫn | Server per-test, reset khi không concurrent |
| RabbitMQ queues | Unacked redelivery từ test trước | Queue/vhost riêng, drain/recovery policy |
| Kafka producer transactional IDs | Producer fencing bất ngờ giữa test workers | Prefix unique per producer/session |
| Cached ApplicationContext | Client còn trỏ container đã stop | Align container/context lifetime |
| Background retries | Late processing sau teardown | Quiescence checkpoints và resource ownership |

### 28.1. Nguyên tắc cleanup

1. Ngừng tạo events hoặc requests mới cho operation thuộc test.
2. Đợi consumer/HTTP retry workers đến terminal/quiescent state, hoặc kill isolated processes.
3. Restore network proxy toxics; verify healthy endpoint nếu suite còn dùng.
4. Restore listener state chỉ khi nó được dùng chung có chủ đích.
5. Dọn rows/cache keys/topics/queues của **chính test** theo ownership.
6. Dừng/dispose containers được test tạo, không xóa resource của parallel test.

Khi test chạy với broker/container riêng cho mỗi class, có thể hủy toàn bộ environment sau class thay cho cleanup từng topic. Nhưng nếu có Spring context cache hoặc process lắng nghe broker lâu hơn container, phải bảo đảm không reuse stale client.

### 28.2. Parallelism có chủ đích

Tests chỉ publish/consume các event IDs riêng trên topic chung có thể chạy parallel nếu listener fixture và cleanup bảo đảm isolation. Tests **stop broker** hoặc **reset toàn bộ group/topic/producer state** nên được cô lập ở container riêng hoặc chạy tuần tự theo test suite. Không sử dụng `@DirtiesContext` tràn lan để “chữa” mọi shared state: nó tăng startup cost và không dọn data ở broker.

### 28.3. Resource budgets và timeouts

- Docker image/broker startup readiness có deadline riêng.
- Consumer group assignment/rejoin có bounded wait (không đòi đúng 100 ms).
- Kafka producer future dùng timeout đủ chẩn đoán.
- Business outcome polling dùng deadline theo contract/CI workload.
- Test-wide JUnit `@Timeout` là guardrail, **không phải broker/client delivery timeout**.
- Không dùng cùng một timeout nhỏ cho TLS handshake, group join, DB commit và HTTP reserve.
- Log trạng thái **ở mốc fail**: topic, group, partition, offset, broker availability, listener state và committed DB effect.

### 28.4. Security của broker test

Kafka Testcontainers mặc định có thể không bật SASL/ACL, nên bài test reconnect thường **không kiểm tra authentication**. Khi security là một phần của mục tiêu, dùng broker test đã bật SASL/TLS/ACL và test đúng principal. Kết nối bị từ chối vì `TopicAuthorizationException` hoặc SASL credentials sai khác với broker tạm down; reconnect vô hạn không sửa quyền.

### 28.5. Không thử fault trên production/shared staging ngoài ý muốn

Luôn trỏ Kafka/DB/proxy và Inventory tới môi trường test được phép. Không kill broker/flush topics/xóa consumer groups của staging dùng chung nếu chưa có quyền và scope. Với full-flow test destructive, ưu tiên Testcontainers disposable và synthetic IDs/credentials, không đọc secret production để tránh thiết lập khó.

## 29. Ma trận kiểm thử broker disconnect và consumer restart

Ma trận sau mô tả **Given–When–Then** với ranh giới đo lường rõ. Không nhất thiết tất cả đều nằm trong một class hoặc chạy full-flow.

| Mã | Given | When | Then / bằng chứng |
| --- | --- | --- | --- |
| `MSG01` | Kafka healthy, listener assigned | Publish event E | Producer ack, consumer DB effect một lần |
| `MSG02` | Consumer đã stop, broker healthy | Publish E rồi start listener | Backlog E được xử lý |
| `MSG03` | Consumer mới, group chưa offset | Publish trước assignment với `earliest` | E được đọc theo reset policy |
| `MSG04` | Group đã committed offset | Restart same group | Resume từ committed offset, không replay đã ack ngoài policy |
| `MSG05` | E poll rồi chưa xử lý/ack | Kill consumer | E redeliver sau restart same group |
| `MSG06` | DB transaction đang chạy | Crash trước DB commit | Rollback/không có processed marker |
| `MSG07` | DB commit E, offset chưa commit | Crash consumer | Redelivery E, một business effect |
| `MSG08` | DB commit E và offset commit | Graceful restart | E không bị xử lý lại do restart bình thường |
| `MSG09` | Inbox unique constraint | Gửi duplicate E đồng thời | Một committed marker + business mutation |
| `MSG10` | Inbox insert rồi business update fail | Rollback DB transaction | Không có orphan processed marker |
| `MSG11` | Inventory effect commit, response mất | Consumer restart | Stable key, một provider reservation |
| `MSG12` | Cùng event E redelivered | Retry Inventory với key khác | Test phát hiện duplicate-risk bug |
| `MSG13` | Producer send pending | Broker unreachable trước send | Bounded error/retry, outbox còn retryable |
| `MSG14` | Broker append E, ack mất | Producer retry | EventId stable, no duplicate business effect |
| `MSG15` | Kafka outage, consumer JVM còn | Khôi phục connection | Consumer reconnect, backlog xử lý |
| `MSG16` | Kafka outage, consumer bị stop | Recover broker rồi restart | Listener assigned, flow tiếp tục |
| `MSG17` | Test Toxiproxy cắt Kafka | Consumer còn đọc được | Test phát hiện proxy bypass nếu route sai |
| `MSG18` | Group A có 2 consumers | Kill consumer sở hữu partition | Partition reassign, event idempotent |
| `MSG19` | Processing lâu vượt poll interval | Consumer group bị ảnh hưởng | Detect rebalance, xử lý in-flight đúng policy |
| `MSG20` | Topic nhiều partitions | Restart/rebalance | Ordering chỉ trong partition được bảo vệ |
| `MSG21` | Poison JSON record | Consumer poll | ErrorHandlingDeserializer/DLT theo policy |
| `MSG22` | Poison message giữa E1, E2 | Handler error/recover | E2 tiếp tục được xử lý |
| `MSG23` | DLT topic chưa provision đúng | Recover poison record | Test phát hiện DLT publish failure |
| `MSG24` | DLT recover thành công | Consumer commit offset | DLT+group offset state đúng |
| `MSG25` | Kafka transactional output | Abort transaction sau send | `read_committed` không đọc aborted output |
| `MSG26` | Same transactional ID bị overlap | Producer mới fence producer cũ | Fencing được xử lý theo policy |
| `AMQP01` | RabbitMQ queue có M, consumer manual ack | Business commit rồi channel close | M requeue/redeliver, một effect |
| `AMQP02` | RabbitMQ consumer auto-ack | Crash sau delivery trước DB commit | Test chỉ ra rủi ro mất effect |
| `AMQP03` | Unacked M trên channel A | Reconnect consumer B | Delivery tag mới, ack trên đúng channel |
| `AMQP04` | Poison message | `basicNack`/DLX theo policy | DLT/DLQ và consumer progress đúng |
| `AMQP05` | Publisher confirm lost | Retry publish M | Stable message ID, dedupe business |
| `HTTP01` | Inventory HTTP 503→201 | Kafka consumer retries HTTP | Request count/operation key đúng |
| `HTTP02` | Inventory HTTP timeout after commit | Kafka redelivery | Một provider effect, Order eventually consistent |
| `DB01` | PostgreSQL connection lost trước commit | Consumer handles E | Không commit false processed marker |
| `DB02` | PostgreSQL commit succeeded, ack pending | Consumer crash | DB effect survives, Kafka replay tolerated |
| `CI01` | Hai tests parallel với IDs/group riêng | Một test stop broker riêng | Test còn lại không bị ảnh hưởng |
| `CI02` | Spring context cached | Kafka Testcontainer của class trước stop | Không dùng stale bootstrap endpoint |
| `CI03` | Fault proxy đang bật | Test fail giữa scenario | Teardown reset toxic/đóng connections |
| `CI04` | Background consumer còn retry | Test cleanup | Không xóa row test khác/không late side effects |
| `CI05` | Broker security enabled | Principal thiếu Kafka ACL | Authorization failure phân biệt disconnect |

### 29.1. Cách tổ chức thành bộ test vừa đủ

- **Policy/unit:** generation of stable `eventId`/operation key, retry decisions, state machine.
- **PostgreSQL IT:** inbox unique constraint, transaction rollback, concurrent duplicates.
- **Kafka IT:** producer ack, listener restart, offset, group assignment, rebalance.
- **RabbitMQ IT:** manual ack, channel-close redelivery, queue DLX.
- **Full-flow critical:** DB + Kafka + Inventory HTTP stateful provider, thử crash window có checkpoint.
- **Network fault:** Kafka client through proxy, reconnect/recovery với process giữ nguyên.
- **CI resilience:** classes chạy parallel có ownership và container lifecycle.

Không dùng full-flow test chậm cho mỗi lỗi JSON/validation; nhưng cũng không dùng unit test của helper để tuyên bố đã xử lý broker disconnect thật.

## 30. Bài tập thực hành có thứ tự và tiêu chí nghiệm thu

### Bài A — Baseline Kafka Testcontainer và consumer group

1. Khởi động Kafka Testcontainer với topic `order-created-it-<runId>`, group `reservation-it-<runId>`.
2. Chạy Spring Boot listener thật, đợi partition assignment.
3. Ghi một Order `PENDING` trong PostgreSQL Testcontainer.
4. Publish `order.created` có `eventId`, `orderId`, operation key.
5. Assert producer ack bằng metadata, listener nhận event và DB order thành `CONFIRMED`.
6. Ghi topic, partition, offset, committed group offset sau xử lý.

**Nghiệm thu:** một business effect đã commit; producer ack và consumer commit được chứng minh riêng; test không phụ thuộc `Thread.sleep`.

### Bài B — Listener stop/start và backlog

1. Chạy baseline, giữ topic/group nguyên vẹn.
2. Stop **toàn bộ listener instances của group** trong test scope, xác minh không còn consumer member xử lý partition chứa E.
3. Publish E2 khi listener đã stop; producer vẫn ack.
4. Start listener trở lại và đợi assignment.
5. Assert E2 eventually processed và committed DB state đúng.
6. Thử chạy cùng test với một member khác còn active; giải thích vì sao kết quả thay đổi.

**Nghiệm thu:** biết test đang thử graceful restart hay một consumer member replacement, không nhầm chúng với crash đúng cửa sổ offset.

### Bài C — Crash sau DB commit trước offset commit

Dùng Spring Kafka listener manual acknowledgement và một consumer process/container riêng:

1. Seed group committed offset trước E; khởi động consumer A và đợi assignment.
2. Listener A nhận E, gọi `OrderEventProcessor.processAndCommit(E)`.
3. Signal checkpoint **sau commit** nhưng trước `ack.acknowledge()`.
4. Từ JUnit controller, query PostgreSQL reader mới để xác minh processed marker E đã commit.
5. Inspect group committed offset **chưa vượt** E.
6. Kill process A không graceful.
7. Start consumer B cùng group, chờ redelivery E.
8. Assert handler B nhận E nhưng DB chỉ có một committed business effect.
9. Assert offset tiến sau B hoàn tất.

**Nghiệm thu:** có bằng chứng cả ba mốc **DB committed / offset not committed / redelivery**, không chỉ “gọi listener hai lần”.

### Bài D — Hai consumers và rebalance

1. Tạo topic nhiều partitions và hai consumer members cùng group.
2. Ghi actual assignment; publish event vào partition được consumer A sở hữu.
3. Cho A processing ở checkpoint, rồi stop/kill A theo loại fault đang học.
4. Đợi rebalance; xác minh member còn lại hoặc replacement được assign partition.
5. Kiểm tra processing/offset theo committed position và inbox dedupe.
6. Thêm một record mới vào cùng partition; xác minh thứ tự theo contract nếu logic yêu cầu.

**Nghiệm thu:** không hardcode assignment dựa trên tên consumer; testcase không phụ thuộc thứ tự callbacks cố định.

### Bài E — Broker mất kết nối rồi phục hồi

1. Dùng Kafka container có topology compatible với fault proxy/advertised listeners.
2. Chứng minh application kết nối **qua proxy**, không bypass.
3. Publish E1 khi healthy, nhận ack và xử lý thành công.
4. Tạo fault cắt consumer-to-broker path (producer dùng đường khác nếu cần).
5. Publish E2 qua đường broker healthy hoặc giữ pending ở outbox.
6. Khôi phục proxy; đợi consumer reconnect/reassign.
7. Assert E2 xử lý trong deadline và committed DB state đúng.
8. Restore fault proxy trong `finally`, tránh ảnh hưởng test kế tiếp.

**Nghiệm thu:** test chứng minh reconnect của **cùng consumer đang chạy** và backlog recovery, không chỉ start process mới.

### Bài F — Poison-pill và DLT

1. Tạo topic + `.DLT` tương thích, cấu hình ErrorHandlingDeserializer khi cần.
2. Publish một event hợp lệ E1, một record JSON invalid X, một event hợp lệ E2.
3. Dùng DefaultErrorHandler với retry budget finite và DLT recoverer.
4. Assert X vào DLT đúng số lần theo contract, không tạo DB effect.
5. Assert E2 vẫn xử lý và committed offset tiến sau recovery.
6. Làm broker/DLT unavailable lúc recover, xem policy có ngăn offset tiến quá sớm không.

**Nghiệm thu:** không có poison-loop vô hạn và không “bỏ qua” record lỗi trước khi DLT publish hoàn thành theo contract.

### Bài G — RabbitMQ channel crash trước basicAck

1. Dựng RabbitMQ Testcontainer, queue riêng và consumer manual ack.
2. Publish M có stable message ID.
3. Consumer A commit một row Postgres rồi dừng tại checkpoint trước `basicAck`.
4. Đóng channel hoặc kill consumer A.
5. Consumer B nhận redelivery, kiểm tra `redelivered` flag nếu phù hợp và **không** dùng lại delivery tag cũ.
6. Assert một business effect rồi ack bằng channel/tag mới.
7. So sánh với auto-ack hoặc `basicNack(requeue=false)` theo policy.

**Nghiệm thu:** phân biệt AMQP delivery acknowledgement với Kafka group offsets.

### Bài H — Inventory đã reserve nhưng response mất

1. Chạy Inventory test provider có trạng thái/bảng reservations.
2. Consumer gửi request key K; provider commit reservation một lần.
3. Test proxy làm mất HTTP response sau commit.
4. Consumer fail/restart hoặc Kafka event redelivery.
5. Request retry vẫn dùng K; provider trả duplicate-safe result theo contract.
6. Assert provider ledger có một reservation và Order committed `CONFIRMED`.

**Nghiệm thu:** không lấy HTTP request count làm bằng chứng single business effect; provider implementation/state được kiểm tra.

### Câu hỏi tự kiểm tra

1. Kafka producer ack và consumer offset commit khác nhau ở đâu?
2. Vì sao consumer có thể nhận lại event sau khi PostgreSQL đã commit?
3. Vì sao consumer offset commit trước DB commit có thể gây mất business effect?
4. `@KafkaListener` xử lý event xong có đồng nghĩa committed group offset đã tiến không?
5. `AckMode.MANUAL_IMMEDIATE` và `enable.auto.commit` ảnh hưởng failure window thế nào?
6. `auto.offset.reset=earliest` có làm group đã có committed offset replay từ đầu không?
7. Vì sao `listener.stop()` chưa chứng minh kill process trước ack?
8. Dùng group mới để đọc lại message có phải kiểm tra restart cùng group không?
9. Khi nào cùng event cần một inbox unique constraint?
10. Vì sao processed marker phải commit cùng business mutation nếu dùng để dedupe?
11. Inbox có tự ngăn duplicate Inventory HTTP reservation không?
12. Kafka producer `enable.idempotence` có giải quyết exactly-once PostgreSQL không?
13. Tại sao producer future timeout không chứng minh broker chưa append event?
14. Proxy chỉ cắt bootstrap endpoint có thể không ảnh hưởng Kafka client đang chạy vì sao?
15. `max.poll.interval.ms` và session heartbeat timeout khác nhau như thế nào?
16. Poison event lỗi deserialize trước `@KafkaListener` cần xử lý ở đâu?
17. Tại sao DLT publish và business group offset phải được xem cùng nhau?
18. RabbitMQ `basicAck` dùng delivery tag thuộc phạm vi nào?
19. Vì sao RabbitMQ unacked message có thể được giao lại sau channel close?
20. Khi CI chạy parallel, những tài nguyên nào nguy hiểm nếu stop/reset dùng chung?

## 31. Checklist trước khi merge bài kiểm thử broker disconnect/consumer restart

### 31.1. Hợp đồng message và identity

- [ ] Topic/partition/group/queue và event ID được xác định, không dùng tên mơ hồ trong assertions.
- [ ] Event schema có version, producer/consumer serializers tương thích và thử failure hợp lệ.
- [ ] `eventId` giữ nguyên khi Kafka redelivery hoặc producer retry cùng event.
- [ ] Inventory/idempotency operation key giữ nguyên xuyên tất cả HTTP attempts và consumer restarts.
- [ ] Consumer đã có test happy path qua broker thật trước fault injection.
- [ ] Không coi Kafka producer ack là bằng chứng consumer đã xử lý.

### 31.2. Kafka offsets và listener lifecycle

- [ ] Consumer group ID ổn định khi test **restart cùng group**; đổi group ID chỉ khi chủ đích kiểm tra replay/new group.
- [ ] `auto.offset.reset` được hiểu đúng: chỉ áp dụng khi không có committed offset hoặc offset không còn hợp lệ theo policy.
- [ ] Topic được tạo trước khi publish; listener đã nhận partition assignment.
- [ ] `enable.auto.commit`, Spring Kafka `AckMode`, `syncCommits` và error handler phù hợp test.
- [ ] Kiểm tra committed group offset tại đúng topic/partition, không chỉ spy `ack.acknowledge()`.
- [ ] Đã phân biệt graceful `listener.stop()/start()` với crash process không graceful.
- [ ] Bài test crash có checkpoint xác nhận **DB commit đã xong, offset chưa commit**.
- [ ] Test khôi phục consumer cùng group/partition và chứng minh redelivery khi expected.
- [ ] Test sau offset commit không nhận nhầm replay do `seek`/reset/group mới.
- [ ] Group rebalance được quan sát theo actual assignment, không hardcode thứ tự callback/consumer owner.

### 31.3. Database và hiệu ứng nghiệp vụ

- [ ] PostgreSQL Testcontainer dùng schema/migrations/unique constraints thật.
- [ ] Inbox/processed-event marker commit cùng business update hoặc dùng durable state machine có recovery.
- [ ] Concurrent duplicate event không tạo hai committed business effects.
- [ ] Reader kiểm tra committed state là transaction/connection độc lập, không chỉ JPA persistence context cũ.
- [ ] `@Transactional` của JUnit thread không bị suy là rollback của Kafka listener/HTTP server thread.
- [ ] Một Inventory HTTP timeout không bị coi là bằng chứng provider chưa tạo reservation.
- [ ] Nếu producer/consumer recovery cần retry, external provider idempotency được test bằng committed provider ledger khi thuộc scope.
- [ ] Offset acknowledgement không được xác nhận thành công trước khi durable business processing đạt hợp đồng.
- [ ] Kafka transactions/EOS chỉ được tuyên bố trong phạm vi Kafka được cấu hình, không áp lên PostgreSQL + HTTP.

### 31.4. Broker outage và mạng

- [ ] Broker disconnect test dùng Kafka Testcontainer/fault proxy hoặc cluster test phù hợp, không chỉ mock exception.
- [ ] Toxiproxy thực sự nằm trong Kafka data path; advertised listeners không bypass proxy.
- [ ] Không trộn broker unavailable với lỗi SASL/ACL/certificate/serialization.
- [ ] Có test client reconnect **giữ nguyên process**, và riêng test process restart nếu cần.
- [ ] Broker readiness sau recovery và consumer partition assignment có bounded wait.
- [ ] Producer ack uncertainty được đối soát bằng event ID/consumer state, không suy rollback từ timeout.
- [ ] Khi kiểm tra multi-broker failover, topology đủ nhiều brokers; standalone broker không bị xem là replica failover test.
- [ ] Test timeout/backoff có deadline phù hợp và không `Thread.sleep` đoán race.

### 31.5. Poison messages, DLT và RabbitMQ

- [ ] Error handler/retry budget hữu hạn, phân biệt transient và permanent failures.
- [ ] Deserialization errors trước listener được xử lý qua đúng converter/ErrorHandlingDeserializer.
- [ ] DLT topic/partition/serializer/ACL tồn tại và được assert với broker acknowledgement phù hợp.
- [ ] Sau DLT recovery, offset tiến theo policy và message hợp lệ tiếp theo được xử lý.
- [ ] RabbitMQ consumer ack mode phù hợp; unacked delivery redeliver sau channel close được kiểm tra.
- [ ] RabbitMQ delivery tag không được dùng làm business idempotency key.
- [ ] AMQP publisher confirm và consumer `basicAck` được phân biệt.
- [ ] Tránh hot loop `basicNack(requeue=true)` với poison message; có DLQ/retry policy.

### 31.6. CI isolation, cleanup và báo cáo

- [ ] Mỗi test/worker có eventId, operationId, orderId và namespace/owner phù hợp.
- [ ] Destructive fault test không stop broker/consumer shared của tests đang chạy parallel.
- [ ] Spring context cache và Testcontainers lifecycle tương thích, không giữ endpoint đã dừng.
- [ ] Không reset shared WireMock scenario/group/topic trong lúc test khác đang sử dụng.
- [ ] Fault proxy toxics/barriers được reset/release trong `finally` khi test fail.
- [ ] Background workers đã quiescent hoặc thuộc resource disposable trước khi cleanup data.
- [ ] Không `TRUNCATE`/xóa rows của test khác; cleanup theo exact IDs hoặc disposable DB.
- [ ] CI diagnostics có eventId, topic/partition/offset, group, delivery count, committed DB/provider state và failure phase.
- [ ] Logs/artifacts không chứa bearer token, SASL secret, PII hoặc payload nhạy cảm.
- [ ] Test failure rõ là broker/transport, deserialization, authorization, offset, DB commit hay provider side effect.
- [ ] Báo cáo không hứa “exactly once end-to-end” nếu chưa có bằng chứng qua mọi dependency.

## 32. Tổng kết

**Kiểm tra broker mất kết nối hoặc consumer khởi động lại** không chỉ là dừng Kafka container, bật lại listener và thấy event được xử lý. Một bài integration test có giá trị phải chỉ ra **sự cố xảy ra ở đâu trong chuỗi publish → broker ack → poll/delivery → business processing → PostgreSQL commit → Kafka offset commit**, bởi mỗi failure window cho hành vi recover và rủi ro trùng/mất effect khác nhau.

Với **Kafka**, broker outage có thể được client tự reconnect khi consumer JVM còn chạy; consumer crash có thể khiến records chưa được commit offset được giao lại; group rebalance chuyển quyền sở hữu partitions; poison event cần error handling/DLT đúng policy. `listener.stop()` là graceful lifecycle, không thay thế checkpoint + process kill nếu mục tiêu là crash **sau DB commit, trước offset commit**. Kafka producer idempotence/transactions giúp trong phạm vi Kafka phù hợp nhưng không tự làm PostgreSQL và Inventory HTTP trở thành một distributed ACID transaction.

Với **RabbitMQ**, trọng tâm là `basicAck/basicNack`, channel, prefetch và unacknowledged delivery được requeue khi connection mất; nó không dùng Kafka group offset. Dù giao thức nào, **inbox/processed-event ledger**, unique business keys, stable external operation key và provider idempotency giúp xử lý redelivery an toàn. Cần đếm riêng **message deliveries, producer acknowledgements, committed offsets, database effects và provider reservations**.

Đối với module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**, hãy phối hợp **JUnit 5, Spring TestContext, Kafka/RabbitMQ/PostgreSQL Testcontainers, Toxiproxy, Inventory HTTP stub hoặc test provider stateful, deterministic checkpoints và bounded polling**. Trên CI, cô lập topic/group/rows/connections, tránh tác động destructive lên broker chung, dọn worker/fault state theo ownership. Kết luận đáng tin nhất là: **sau broker disconnect hoặc consumer restart ở đúng mốc đã kiểm chứng, hệ thống có thể phục hồi, không bỏ sót nghiệp vụ đã cam kết, không tạo hiệu ứng nghiệp vụ trùng và để lại trạng thái bền vững đúng hợp đồng**.
