# Nhận diện flaky test do readiness, transaction và eventual consistency

## 1. Tại sao cùng một integration test có lúc xanh, có lúc đỏ?

Một bài kiểm thử đặt hàng gọi `POST /orders`, ghi một đơn vào PostgreSQL, phát `OrderCreated` qua Kafka rồi kiểm tra bảng projection của một consumer khác. Trên máy cá nhân, bài test luôn pass. Trên CI, cùng commit có thể thất bại theo ba cách:

1. Test gửi request quá sớm khi PostgreSQL vừa mở cổng nhưng migration chưa hoàn tất, Spring context chưa dựng xong hoặc Kafka listener chưa nhận partition.
2. Test tạo fixture bên trong transaction chưa commit, trong khi HTTP server hoặc consumer đọc bằng một transaction trên thread khác nên không nhìn thấy dữ liệu đó.
3. Request đã thành công và sự kiện đã được publish, nhưng projection được cập nhật bất đồng bộ; test assert ngay lập tức nên đôi lúc đến trước consumer.

Ba failure có bề ngoài giống nhau: `404`, `connection refused`, row chưa tồn tại, timeout hoặc expected state không khớp. Nhưng nguyên nhân và cách sửa hoàn toàn khác nhau. **Tăng `Thread.sleep` lên vài giây không phải quy trình chẩn đoán**: nó có thể che lỗi ở máy nhanh, vẫn fail ở CI chậm và tăng thời gian toàn suite.

Bài **“Nhận diện flaky test do readiness, transaction và eventual consistency”** thuộc chương **Chẩn đoán và bảo trì** trong mô-đun **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**. Mô-đun hướng đến kiểm thử tích hợp giữa API, service, database, messaging và phụ thuộc ngoài bằng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để CI đáng tin cậy.

### Sau bài này bạn có thể

- Nhận diện test flaky thật sự và phân biệt với lỗi nghiệp vụ có thể lặp lại.
- Phân loại failure thành readiness, transaction visibility/isolation, eventual consistency hoặc cross-test contamination.
- Đặt điều kiện “ready” đúng tầng: container, database/migration, Spring context, HTTP dependency, Kafka topic/consumer assignment.
- Giải thích vì sao `@Transactional` trên test method không rollback request HTTP/Kafka ở thread khác.
- Thiết kế fixture commit được và kiểm tra đọc bằng connection/transaction độc lập.
- Thay sleep cố định bằng readiness barrier, completion marker, polling deadline và failure diagnostics.
- Đọc bằng chứng từ stack trace, logs, timestamps, offsets, transaction IDs, SQL và metrics.
- Viết test tái hiện lỗi bằng fault injection hoặc latch thay vì “chạy đi chạy lại cho may”.
- Xây dựng checklist và runbook bảo trì bộ integration test trong CI.

## 2. “Flaky” là mô tả hiện tượng, không phải nguyên nhân gốc

Một **flaky test** cho kết quả pass/fail không ổn định với cùng phiên bản code, input và contract mong đợi, do timing, concurrency, tài nguyên, trạng thái còn sót hoặc dependency không được kiểm soát. Lưu ý “cùng code” chưa đồng nghĩa “cùng môi trường”: CI agent tải CPU cao, Docker startup chậm, broker rebalance hoặc database connection pool bị nghẽn đều có thể thay đổi lịch thực thi.

Phân biệt:

| Quan sát | Diễn giải ban đầu | Hành động đầu tiên |
| --- | --- | --- |
| Chạy riêng pass, cả suite fail | Có khả năng cross-test interference/cleanup/lifecycle | Kiểm tra fixture IDs, topic/group, static state |
| Thường fail ngay khi khởi động | Có thể readiness/configuration race | Xem timestamps startup và first operation |
| Chỉ fail khi dùng `@Transactional` trên test | Có thể test fixture chưa commit hoặc rollback sai phạm vi | Xem thread, transaction manager, connection |
| Fail khi assert DB sau Kafka ACK | Có thể eventual-consistency race | Kiểm tra processed event marker/version |
| Fail ở thời điểm gần timeout cố định | Có thể latency/backpressure hoặc chờ sai condition | Thu latency histogram và dependency state |
| Cùng dữ liệu sai ở mọi lần chạy | Có thể functional regression, không phải flaky | Kiểm tra invariant/SQL/logic |
| Thỉnh thoảng 500 do deadlock | Có thể race/locking bất thường | Lấy SQL state, lock graph, transaction logs |
| Pass sau rerun nhưng dữ liệu sai | Test assertion thiếu hoặc race chưa được phát hiện | Review assertions và side effects |

**Không tự động phân loại test thất bại lần đầu nhưng pass lần hai là lỗi infrastructure.** Một bug concurrency trong production code cũng có thể có triệu chứng đó. Retry giúp giữ evidence và phân loại, không thay thế root-cause analysis.

### 2.1. Những thứ phải giữ bất biến để so sánh hai lần chạy

- Commit SHA và dependency lockfile.
- Tên JUnit test, invocation parameters, tags và test task.
- JDK/Spring Boot/driver/Testcontainers/Kafka client versions.
- Docker images, schema migrations và profile môi trường.
- Fixture IDs, random seeds và fake clock configuration (nếu có).
- Số JUnit threads, JVM forks và CI shards.
- HTTP endpoint, Kafka topic/group, DB schema/connection.
- Những dependency thật hoặc mock/stub mà test sử dụng.

Nếu lần fail đi qua Kafka thật nhưng rerun dùng mock publisher, hai lần đó không cùng kiểm thử một contract.

## 3. Timeline: sẵn sàng, commit và hội tụ là ba mốc khác nhau

Một workflow tích hợp đi qua nhiều ranh giới:

~~~mermaid
sequenceDiagram
    participant J as JUnit test
    participant API as Spring API
    participant DB as PostgreSQL
    participant B as Kafka broker
    participant C as Kafka consumer
    participant R as Projection DB
    Note over J,R: R1: Dependencies/migrations/listeners ready
    J->>API: POST /orders
    API->>DB: BEGIN + INSERT order/outbox
    DB-->>API: COMMIT
    API-->>J: 201 Created
    Note over J,R: T1: Source transaction committed
    API->>B: Publish OrderCreated
    B-->>API: Broker ACK
    B->>C: Deliver event
    C->>R: BEGIN + update projection
    R-->>C: COMMIT
    Note over J,R: E1: Projection converged
    J->>R: Read projection and assert state/version
~~~

Đây là **một timeline minh họa**: nếu ứng dụng dùng transactional outbox, publisher có thể gửi Kafka sau khi API trả response, không nhất thiết trong request. Chức năng kiểm thử phải dựa vào contract thực tế.

Ba mốc quan trọng:

1. **Ready (R1):** thành phần đã có đủ điều kiện để nhận và xử lý thao tác mong đợi.
2. **Committed (T1):** trạng thái local/source-of-truth đã được commit, nhìn thấy theo isolation contract.
3. **Converged (E1):** hệ thống bất đồng bộ đã xử lý thông điệp và state của read model đạt giá trị cần kiểm tra.

**Không được suy** R1 từ “port đã mở”, T1 từ “entity đã flush” hoặc E1 từ “broker ACK”. Các mốc khác nhau nên cần các tín hiệu quan sát khác nhau.

### 3.1. Ba loại race gần giống nhau

~~~text
Readiness race:
  JUnit starts request BEFORE component is ready
  => connect/refused, topic missing, 503, schema missing

Transaction visibility race:
  JUnit inserts fixture but does NOT COMMIT
  Other thread/transaction reads fixture
  => row invisible / unexpected empty result

Eventual-consistency race:
  Source COMMIT succeeds
  Event is in transit / consumer not yet committed target
  JUnit asserts target too early
  => transient stale read, often passes on rerun
~~~

### 3.2. Câu hỏi phân biệt quan trọng nhất

Để điều tra một row bị thiếu, trước hết hỏi:

- **Row thuộc DB nào?** Source DB hay target projection DB?
- **Tại thời điểm đọc đã có commit ở DB đó chưa?**
- **Ai thực hiện đọc?** Test thread, HTTP server thread, Kafka listener thread, scheduled worker?
- **Có một dependency/lifecycle barrier nào chưa hoàn thành không?**
- **Hợp đồng đòi thấy dữ liệu ngay hay cho phép eventual?**

Trả lời đúng những câu này thường nhanh hơn tăng timeout rồi quan sát một lần pass.

## 4. Ma trận triệu chứng và phương pháp xác minh

| Triệu chứng trong CI | Giả thuyết chính | Quan sát cần lấy | Cách sửa có cơ sở |
| --- | --- | --- | --- |
| `Connection refused` vào PostgreSQL | Container/server chưa ready | Container state, healthcheck, JDBC connect timing | Wait strategy + connection probe |
| `relation "orders" does not exist` | Migrations chưa chạy/nhầm schema | Flyway history, schema, DataSource URL | Wait migration completion, thống nhất schema |
| HTTP 503 ngay sau startup | Service vẫn khởi tạo phụ thuộc | Readiness endpoint + app startup logs | Chờ app readiness đúng contract |
| Kafka `UNKNOWN_TOPIC_OR_PARTITION` | Topic chưa tồn tại/metadata chưa hội tụ | AdminClient describe topic, bootstrap servers | Provision topic và chờ metadata |
| Kafka event được gửi nhưng listener không nhận | Listener chưa assignment, group conflict, deserializer | Listener registry, assignment, offsets, group ID | Chờ assignment và cô lập group/topic |
| Test `SELECT` không thấy fixture | Uncommitted transaction hoặc sai DB/schema | Connection IDs, tx status, commit logs | Commit fixture trước cross-thread read |
| Test rollback nhưng DB vẫn có record | HTTP/listener thread ở transaction khác | Server transaction boundary, test annotations | Explicit cleanup theo owner |
| Assert target DB thiếu sau Kafka ACK | Consumer chưa commit target (eventual) | Inbox marker, consumer lag, projection version | Poll state/version tới deadline |
| `Awaitility timeout` dù row tồn tại | Poll sai DataSource, sai ID hoặc transaction snapshot | Query params, replica, isolation level | Sửa observed condition/transaction scope |
| Đôi khi row đã bị xóa | Test khác cleanup toàn bảng | Logs cleanup, fixture owner IDs, parallelism | Per-test isolation, scoped cleanup |
| Chỉ fail khi chạy song song | Shared state/DB locks/consumer groups | JUnit worker ID, locks, group assignment | Cô lập hoặc serialize đúng scope |
| Timeout nhưng HTTP provider đã xử lý | Unknown external outcome | Provider request ID/idempotency key, query status | Reconcile trước retry |

Ma trận là công cụ chọn hướng điều tra, không thay thế kiểm tra lỗi cụ thể. Một `404` có thể do URL sai, auth policy, fixture chưa commit hoặc projection chưa hội tụ; stack trace và timeline mới quyết định.

## 5. Readiness là hợp đồng nhiều tầng, không phải một cờ boolean

Một dependency thường có nhiều mốc tiến triển:

~~~mermaid
flowchart TD
    BOOT["Process/container started"] --> PORT["Network port listening"]
    PORT --> AUTH["Protocol/authentication works"]
    AUTH --> SCHEMA["Schema/migrations complete"]
    SCHEMA --> APP["Application beans initialized"]
    APP --> TOPIC["Topics/stubs/resources configured"]
    TOPIC --> ASSIGN["Consumer assigned / worker ready"]
    ASSIGN --> BEHAV["Business operation can succeed"]
~~~

Tùy loại test, không cần chờ đủ mọi tầng. Repository integration test thường cần PostgreSQL accept connections và schema đã được migrate. Kafka consumer integration test còn cần topic và listener assignment. Full HTTP integration test cần ứng dụng nhận request và những thành phần mà request phụ thuộc thực sự sẵn sàng.

### 5.1. Liveness và readiness khác nhau

- **Liveness:** process còn sống/không cần restart, không nhất thiết xử lý được yêu cầu.
- **Readiness:** service có thể nhận traffic hoặc một loại thao tác cụ thể.
- **Warm-up complete:** cache, consumer assignment, connections hoặc dữ liệu tham chiếu đã được khởi tạo theo contract.
- **Business readiness:** một thao tác end-to-end cụ thể thực sự có thể hoàn tất.

Một port TCP mở không chứng minh DB migration đã xong. Một endpoint `/actuator/health` trả 200 không nhất thiết chứng minh Kafka consumer đã được assign partition cần thiết. Đừng thay thế business signal bằng health check tổng quát nếu test cần một điều kiện mạnh hơn.

### 5.2. Không tạo check chỉ vì muốn “ngủ đủ”

Anti-pattern:

~~~java
@BeforeAll
static void waitForDependencies() throws Exception {
    Thread.sleep(4000); // Không chứng minh điều kiện readiness nào.
}
~~~

Đúng hơn là chờ điều kiện có thể kiểm chứng:

~~~java
await()
    .atMost(Duration.ofSeconds(20))
    .pollInterval(Duration.ofMillis(250))
    .untilAsserted(() ->
        assertThat(jdbc.queryForObject(
            "SELECT 1", Integer.class
        )).isEqualTo(1)
    );
~~~

Đây chỉ là **probe kết nối DB**, chưa chứng minh migration đã hoàn tất. Nếu test cần table `orders`, hãy bảo đảm migration mechanism của Spring khởi chạy xong và có thể kiểm tra schema/table version. Đừng dùng một SQL probe chung rồi kết luận mọi dependency đã business-ready.

## 6. Testcontainers: container started không đồng nghĩa migration hoặc listener ready

### 6.1. Một PostgreSQL Testcontainer được kết nối đúng tới Spring

Ví dụ minh họa Spring Boot 3/JUnit 5 và Testcontainers 1.x:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
@SpringBootTest
class OrdersRepositoryIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>(
            DockerImageName.parse("postgres:16-alpine")
        );

    @DynamicPropertySource
    static void configure(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Test
    void repositoryLoadsUsingRealPostgres() {
        // Inject repository/JdbcTemplate và assert nghiệp vụ.
    }
}
~~~

Mẫu này trình bày **dependency wiring**, chưa phải integration assertion đầy đủ. Trong ứng dụng thật cần repositories/schema migration, Spring context beans và đúng JDBC driver. Nếu Testcontainers major version khác, API KafkaContainer hoặc package có thể đổi; dùng phiên bản đã pin trong dự án.

### 6.2. Phân biệt các mốc startup

| Mốc | Thường được bảo đảm bởi | Chưa được bảo đảm |
| --- | --- | --- |
| Container start command trả thành công | Docker/Testcontainers lifecycle | SQL schema có đủ |
| PostgreSQL nhận JDBC connection | Postgres wait strategy/connection probe | Flyway/Liquibase migrations xong |
| Spring context refresh hoàn tất | TestContext loader | Listener đã nhận partition |
| Spring Kafka listener running | Kafka listener container lifecycle | Consumer assignment/partition processing ready |
| Test HTTP request đầu tiên thành công | App path theo test | Những async projections đã hội tụ |

Testcontainers wait strategy kiểm tra **tính sẵn sàng của container** theo điều kiện cấu hình (log/port/health), không kiểm tra mọi nghiệp vụ Spring đang dựng. Với PostgreSQLContainer, chờ JDBC readiness là cơ sở tốt, nhưng migration chạy phía Spring sau đó vẫn là bước riêng.

### 6.3. Spring context cache và static container lifecycle

Một lỗi rất khó đoán:

1. Class A dùng static `@Container` và `@DynamicPropertySource` để tạo DataSource trong Spring context.
2. JUnit/Testcontainers kết thúc Class A và dừng container.
3. Class B reuse cached Spring context có DataSource trỏ vào container đã dừng.
4. Request của B gặp `connection refused`, thường chỉ khi chạy full suite/thứ tự nhất định.

Đây là **lỗi lifecycle ownership**, không phải chỉ “DB startup chậm”. Cách xử lý: quản lý container sống đủ lâu khi context được reuse; tách context theo lifecycle hoặc dùng `@DirtiesContext` có mục đích để tránh reuse context đã mất dependency. `@DirtiesContext` dùng tràn lan lại làm suite chậm và có thể gây va chạm khi các test classes dùng context chung chạy song song.

### 6.4. Port và Docker resource

Sử dụng địa chỉ/port do Testcontainers cung cấp, không hardcode `localhost:5432`. Với CI chạy song song, nhiều containers có mapped ports khác nhau. Chờ Docker images, network creation và resource quotas theo health/log evidence, không ngủ cố định. Khi container startup fail, nên ghi logs và container exit state để phân biệt test logic với infrastructure failure.
## 7. Spring context và HTTP readiness: biết chính xác cái gì đã sẵn sàng

`@SpringBootTest(webEnvironment = RANDOM_PORT)` khởi động embedded web server thật, còn `MockMvc` thường gọi pipeline web trong cùng JVM mà không đi qua network port thật. Cả hai có ích, nhưng khi chẩn đoán **readiness/cross-thread transaction**, phải biết test đang dùng đường nào.

### 7.1. Test web với random port

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.ResponseEntity;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class OrdersHttpReadinessIT {

    @Autowired TestRestTemplate rest;

    @Test
    void healthEndpointAcceptsHttpRequests() {
        ResponseEntity<String> result =
            rest.getForEntity("/actuator/health", String.class);

        assertThat(result.getStatusCode().is2xxSuccessful()).isTrue();
    }
}
~~~

Ví dụ giả định Spring Boot Actuator và endpoint `/actuator/health` được bật cho test profile, không cần authentication trong ví dụ. Nếu API thực có security, hãy cấu hình client và credentials đúng thay vì tắt auth toàn hệ thống. Một response 200 cho health chỉ kiểm tra mức readiness mà endpoint đó định nghĩa; nó không chứng minh Kafka listener đã được assign hay projection đã nhận event.

### 7.2. Startup event và readiness state

Spring Boot có các trạng thái availability/lifecycle, nhưng test vẫn cần biết:

- Schema migrations có hoàn tất trước context ready không?
- Kafka listener container có đang chạy không, đã có assignment chưa?
- Scheduled worker có enabled trong test profile không?
- HTTP stub/provider base URL có được inject đúng trước khi client bean tạo không?
- Một lazy bean/connection có được khởi tạo ở request đầu tiên và tạo cold-start latency không?

Khi điều tra, ghi context startup completion, first request timestamp, listener start/assignment và thời điểm dependency fail. Nếu một test chỉ fail ở request đầu tiên, đó có thể là lazy initialization hoặc topic metadata readiness, không phải business latency thông thường.

### 7.3. Tránh health probe làm thay đổi scenario

Một test health endpoint trước mọi test có thể làm warm-up cache, connection pool hoặc lazy beans, khiến race chỉ biến mất chứ không được giải quyết. Readiness barrier nên được thiết kế rõ trong fixture/harness; nếu health probe là một phần của contract, việc nó warm-up có thể chấp nhận được, nhưng phải mô tả và ghi nhận.

## 8. Kafka readiness gồm broker, topic và consumer assignment

Kafka broker chấp nhận kết nối **không đồng nghĩa** listener test đã sẵn sàng. Sau khi tạo topic, consumer group phải join, được assign partition và bắt đầu poll. Gửi event ngay lúc Spring context vừa dựng có thể gây race nếu test giả định listener xử lý ngay tức khắc, mặc dù record nằm bền trên broker thì việc gửi sớm không tự làm mất record khi offset/retention và cấu hình đúng.

### 8.1. Các mốc cần phân biệt

~~~text
K0: Kafka container started
K1: Broker metadata reachable
K2: Topic "orders.events" exists with expected partitions
K3: Spring Kafka listener container running
K4: Consumer group joined; target partition assigned
K5: Event produced and broker acknowledged
K6: Consumer polled event
K7: Consumer transaction committed projection
K8: Offset committed, depending on listener ack policy
~~~

Một test xác minh **Kafka producer** có thể chỉ cần K0–K2 và broker ACK tại K5. Một test xác minh **consumer processing** cần quan sát tới K7 (và tới K8 nếu chính offset/commit là contract cần test). Không suy K7 từ K5.

### 8.2. Khung Testcontainers và listener readiness

~~~java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.kafka.config.KafkaListenerEndpointRegistry;
import org.springframework.kafka.test.utils.ContainerTestUtils;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.KafkaContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
@SpringBootTest
class OrderConsumerReadinessIT {

    @Container
    static final KafkaContainer kafka =
        new KafkaContainer(
            DockerImageName.parse("confluentinc/cp-kafka:7.6.1")
        );

    @DynamicPropertySource
    static void configure(DynamicPropertyRegistry registry) {
        registry.add("spring.kafka.bootstrap-servers",
            kafka::getBootstrapServers);
    }

    @Autowired KafkaListenerEndpointRegistry listeners;

    @BeforeEach
    void waitForRealPartitionAssignment() {
        var container = listeners.getListenerContainer(
            "order-projection-listener"
        );

        if (container == null) {
            throw new IllegalStateException(
                "Listener with required ID not registered"
            );
        }

        // 1 nếu listener group cần nhận một partition.
        ContainerTestUtils.waitForAssignment(container, 1);
    }

    @Test
    void consumesWhenListenerIsReady() {
        // Produce event and await target projection assertion.
    }
}
~~~

Đây là khung minh họa cho **Testcontainers 1.x và Spring Kafka test utilities theo version phù hợp**; class container và imports có thể thay đổi khi nâng major version. Ứng dụng phải thực sự có `@KafkaListener(id="order-projection-listener", topics="orders.events", ...)`, topic một partition được provision trước test, các serializers và `KafkaTemplate` đúng cấu hình. `ContainerTestUtils.waitForAssignment` phải chờ đúng tổng số partition assignments tương ứng topology thực tế. 

**Lưu ý:** ví dụ chờ assignment không thay assert processing hoàn tất. Listener có thể được assign nhưng xử lý event sau một khoảng thời gian. Dùng projection state hoặc processed marker để kiểm tra business result.

### 8.3. Topic provisioning trước khi đợi assignment

Có thể cấu hình topic trong Spring test context:

~~~java
@Bean
NewTopic ordersEventsTopic() {
    return TopicBuilder.name("orders.events")
        .partitions(1)
        .replicas(1)
        .build();
}
~~~

Trong dự án thật cần `KafkaAdmin` phù hợp và đảm bảo topic creation đã hoàn tất (hoặc AdminClient query/describe topic), rồi mới đợi assignment. Tạo topic trong `@Test` sau khi listener đã start có thể dẫn đến thêm metadata/assignment delay; đó không nhất thiết là bug nhưng tạo race nếu test không có readiness signal.

### 8.4. Consumer group collisions và test chạy song song

Hai integration test classes có thể sử dụng cùng topic `orders.events` và group `order-read-model` trên một Kafka broker chia sẻ. Khi cả hai listener containers join cùng group, mỗi partition chỉ được assign cho một member tại một thời điểm; test A publish nhưng listener B xử lý record, khiến test A timeout.

Biện pháp:

- Dùng topic/group riêng cho test suite hoặc test run.
- Nếu đang test application listener với group ID cố định, cấu hình namespace/properties trước khi context tạo.
- Không reset offset cho group dùng chung bởi test khác.
- Có thể dùng một Kafka container riêng cho nhóm tests nếu cần isolation mạnh.
- Đừng “sửa” bằng sleep hoặc luôn tăng partitions khi ordering contract có thể thay đổi.

### 8.5. Broker ACK khác business effect

~~~java
SendResult<String, String> sent =
    kafkaTemplate.send("orders.events", orderId, payload)
        .get(10, TimeUnit.SECONDS);

// Chỉ chứng minh producer send đã hoàn thành theo ack config.
assertThat(sent.getRecordMetadata().topic())
    .isEqualTo("orders.events");
~~~

Sau đó muốn biết consumer đã ghi read model thì phải quan sát **DB target** hoặc completion signal. Nếu producer ACK và target query thiếu, hãy kiểm tra group assignment, deserializer, retry/DLT, consumer transaction và projection lag theo timeline trước khi đổ lỗi broker.

## 9. HTTP dependency readiness: stub cũng có lifecycle

Khi service thật gọi HTTP provider ngoài, integration test thường dùng **real HTTP client** của ứng dụng và một local HTTP stub như WireMock. Ngay cả stub cũng có điểm không sẵn sàng:

- Server chưa start hoặc port chưa được bind.
- Spring client bean lấy URL cũ/fixed port trước khi test cập nhật dynamic property.
- Stub mappings được đăng ký **sau** khi app đã gửi startup request.
- Parallel test khác reset mappings/counters.
- Một request async chưa hoàn tất nhưng test verify số requests ngay.

### 9.1. Đúng thứ tự khởi tạo

~~~text
Create HTTP stub instance
→ Start stub server and determine actual port
→ Publish base URL to Spring context
→ Register deterministic mappings
→ Trigger application operation
→ Await expected HTTP effect or business state
→ Verify request count/arguments
→ Stop/reset only after owned work finishes
~~~

Trong JUnit/Spring, `@DynamicPropertySource` được evaluate khi Spring context được tạo; phải bảo đảm HTTP stub base URL đã sẵn đúng lúc bean client được bind. Chỉ sửa `System.setProperty` sau khi context đã dựng có thể không làm client bean đổi URL.

### 9.2. Stub matching có phân biệt từng test

Nếu nhiều tests cùng HTTP stub, chỉ verify “có một POST /payments” là thiếu chính xác. Dùng request ID/idempotency key/tenant ID riêng:

~~~json
{
  "orderId": "it-order-8b71",
  "paymentId": "it-payment-5d20",
  "idempotencyKey": "it-payment-5d20"
}
~~~

Đảm bảo test chỉ verify những requests thuộc mình và cleanup mapping/request journal theo scope. Với asynchronous HTTP call, đợi một completion signal hoặc verify với bounded polling theo API của stub. Không reset toàn cục khi test khác vẫn chạy.

### 9.3. Timeout là unknown outcome khi gọi provider thật

HTTP timeout không chứng minh provider chưa xử lý request. Với payment/shipment, phải dùng stable idempotency key hoặc reconciliation; retry bằng key mới có thể tạo side effect trùng. Nếu test bị fail “đôi lúc provider đã charge”, đó có thể là bug idempotency, không phải chỉ HTTP readiness.

## 10. Transaction trong Spring Test: thread và connection quyết định visibility

### 10.1. `@Transactional` trên JUnit test có ý nghĩa gì?

Spring TestContext có thể mở một **test-managed transaction** cho test method được đánh dấu `@Transactional`. Transaction đó thường gắn với test thread qua transaction synchronization/thread locals; nó được rollback sau test theo mặc định trừ khi cấu hình commit khác.

Điều nó **không** đảm bảo:

- Không bao phủ transaction trong HTTP server thread khi dùng `RANDOM_PORT`.
- Không bao phủ `@KafkaListener` xử lý trên container thread.
- Không rollback writes do scheduled worker hoặc async executor thực hiện ở thread khác.
- Không tự điều phối hai DataSources/transaction managers độc lập.

Vì thế test có thể tạo fixture trong test-managed transaction chưa commit, rồi gọi HTTP server hoặc gửi Kafka event để service khác đọc fixture: bên kia thường không thấy dữ liệu theo isolation mặc định.

### 10.2. Anti-pattern: fixture chưa commit

~~~java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
@Transactional
class OrderHttpIT {

    @Autowired JdbcTemplate jdbc;
    @Autowired TestRestTemplate rest;

    @Test
    void shouldFindOrder() {
        jdbc.update(
            "INSERT INTO orders(order_id, state) VALUES (?, ?)",
            "IT-ORDER-1", "CREATED"
        );

        // HTTP server xử lý request trên thread/transaction khác.
        var response = rest.getForEntity(
            "/orders/IT-ORDER-1", String.class
        );

        // Có thể 404 vì INSERT chưa commit.
        assertThat(response.getStatusCode().is2xxSuccessful())
            .isTrue();
    }
}
~~~

Nếu test chạy với `MockMvc` và servlet processing thực hiện trong cùng thread, hành vi transaction có thể khác; đó là lý do cùng test code hoặc cùng fixture nhưng chuyển từ `MockMvc` sang real HTTP lại lộ flaky/visibility issue. Không suy rằng MockMvc là server thật hoặc có cùng transaction semantics với network requests.

### 10.3. Vì sao `entityManager.flush()` không đủ?

`flush()` gửi pending SQL statements tới DB **trong transaction hiện tại**, nhưng không commit. Connection/transaction khác thường vẫn không thấy rows chưa commit dưới `READ COMMITTED`. Nếu assert thông qua một consumer thread, `flush` chưa giải quyết visibility. Cần commit fixture trước khi đưa signal cho consumer.

### 10.4. Rollback của test không dọn writes từ server thread

Nếu HTTP POST tạo order trong server transaction và commit, test-managed transaction của JUnit rollback sau test **không hoàn tác** server commit đó. Dữ liệu có thể còn lại và làm test khác fail. Cần cleanup theo owner, disposable DB hoặc một setup có transaction boundary thực sự bao trùm work (không thể chỉ dựa annotation trên test).

## 11. Chuẩn bị fixture đã commit trước khi gọi HTTP/Kafka

### 11.1. Dùng `TransactionTemplate` để commit chủ đích

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.support.TransactionTemplate;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class OrderFixtureVisibilityIT {

    @Autowired JdbcTemplate jdbc;
    @Autowired TransactionTemplate transactions;
    @Autowired TestRestTemplate http;

    private String orderId;

    @BeforeEach
    void createCommittedFixture() {
        orderId = "it-order-" + UUID.randomUUID();

        transactions.executeWithoutResult(status -> {
            jdbc.update(
                """
                INSERT INTO orders(order_id, state)
                VALUES (?, 'CREATED')
                """,
                orderId
            );
        });
        // TransactionTemplate đã hoàn tất và commit khi return.
    }

    @Test
    void serverCanReadFixtureFromAnotherThread() {
        ResponseEntity<OrderView> response =
            http.getForEntity(
                "/orders/" + orderId, OrderView.class
            );

        assertThat(response.getStatusCode().is2xxSuccessful())
            .isTrue();
        assertThat(response.getBody()).isNotNull();
        assertThat(response.getBody().state())
            .isEqualTo("CREATED");
    }

    @AfterEach
    void cleanupOwnedFixture() {
        if (orderId != null) {
            jdbc.update(
                "DELETE FROM orders WHERE order_id = ?",
                orderId
            );
        }
    }
}
~~~

`OrderView` là record/DTO của project; table và endpoint phải tồn tại trong application test. Ví dụ giả định test method **không** bị bao trong một outer `@Transactional`. Nếu `TransactionTemplate` dùng `PROPAGATION_REQUIRED` bên trong một test-managed transaction bao ngoài, nó sẽ join outer transaction thay vì commit độc lập. Khi cần tách rõ, dùng `PROPAGATION_REQUIRES_NEW` với transaction manager đúng DataSource và hiểu lock/snapshot side effects. Cách đơn giản là không đặt `@Transactional` trên full-stack HTTP/Kafka integration test.

### 11.2. Cleanup cần chờ async quiescence

Nếu OrderCreated event còn pending và consumer có thể ghi rows sau test, `@AfterEach` xóa order ngay khi HTTP assertion xong có thể gây foreign-key failure hoặc tạo orphan projection. Trước cleanup hãy chờ đủ completion markers hoặc dùng database/namespace disposable theo test. Chỉ xóa dữ liệu thuộc `orderId` của test, không `TRUNCATE` cả bảng trong suite đang chạy song song.

### 11.3. Kiểm chứng visibility từ một connection khác

Muốn chứng minh fixture đã commit, có thể dùng một service/API thật đọc trên thread khác, hoặc dùng hai independent DB connections/transactions và kiểm tra:

~~~text
Transaction A: INSERT fixture, no commit
Transaction B: SELECT fixture → absent under READ COMMITTED
Transaction A: COMMIT
Transaction B: new SELECT (READ COMMITTED statement) → present
~~~

Kết quả phụ thuộc isolation level, snapshot và DB engine. Một transaction B dùng `REPEATABLE READ` có thể tiếp tục nhìn snapshot cũ dù A đã commit. Nếu test polling nằm trong transaction B với snapshot cố định, đợi thêm thời gian không làm dữ liệu mới xuất hiện.

## 12. Isolation và polling: query mãi vẫn thấy snapshot cũ

Khi đối mặt `Awaitility timeout`, người ta hay tăng deadline. Nhưng nếu test đọc trong một transaction có snapshot cũ, nó sẽ không thấy update mới dù consumer đã commit.

### 12.1. Tình huống snapshot cố định

~~~text
T0: Test starts REPEATABLE READ transaction, reads projection version=2.
T1: Consumer commits projection version=3 in another transaction.
T2: Test polls SELECT version repeatedly inside its original transaction.
T3: Test still sees version=2 until transaction ends.
T4: Awaitility timeout (false negative).
~~~

PostgreSQL `READ COMMITTED` sử dụng snapshot mới cho mỗi statement; `REPEATABLE READ` giữ snapshot trong transaction. JPA first-level persistence context cũng có thể trả entity đang managed/cached mà không query lại; cần clear/refresh khi muốn quan sát DB state mới. Không suy rằng mọi call `repository.findById` đều là một network round trip tới DB.

### 12.2. Polling qua transaction mới

Đối với eventual assertion, có thể tạo mỗi attempt một fresh transaction hoặc JDBC read ngoài transaction kéo dài:

~~~java
await()
    .atMost(Duration.ofSeconds(20))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() -> {
        Long version = jdbc.queryForObject(
            """
            SELECT version
            FROM order_projection
            WHERE order_id = ?
            """,
            Long.class, orderId
        );

        assertThat(version).isEqualTo(expectedVersion);
    });
~~~

Ví dụ này giả định không có test-managed outer transaction và query JDBC được thực hiện với transaction/autocommit phù hợp. Nếu test method bị `@Transactional` bao ngoài, JDBC trên cùng thread có thể vẫn dùng connection của outer transaction. Hãy bỏ outer transaction hoặc tổ chức polling qua transaction manager/connection độc lập đúng mục đích.

### 12.3. Transaction visibility khác transaction correctness

Một row chưa thấy vì chưa commit là bình thường; nhưng một event vẫn không được ghi sau khi consumer đã xử lý thành công có thể là lỗi transaction/exception rollback. Chẩn đoán cần so mốc transaction commit, exception logs, SQL state và processed marker, không chỉ câu “database eventual”.
## 13. Transaction rollback, `@Sql`, propagation và fixture teardown

### 13.1. `@Sql` không tự giải quyết mọi vấn đề visibility

Spring Test hỗ trợ `@Sql` để chuẩn bị/cleanup dữ liệu. Tuy nhiên semantics phụ thuộc vào `@SqlConfig(transactionMode=...)`, transaction manager, script execution timing và test-managed transactions. Nếu test dùng JDBC/DataSource khác với application endpoint, một script chạy thành công nhưng dữ liệu có thể nằm trong schema/DB khác.

Ví dụ chú thích quan trọng:

~~~java
@Sql(
    scripts = "/sql/order-fixtures.sql",
    config = @SqlConfig(
        transactionMode = SqlConfig.TransactionMode.ISOLATED
    )
)
@Test
void readsCommittedFixturesViaHttp() {
    // Với transaction manager/data source phù hợp,
    // @Sql được chạy trong transaction độc lập rồi commit.
}
~~~

Mẫu này cần cả `@Sql` và `@SqlConfig` imports của Spring Test, transaction manager được xác định và script tương thích môi trường. `ISOLATED` có ích khi phải commit fixture trước request cross-thread; nhưng không sử dụng nó vô điều kiện vì nó cũng thay đổi cleanup/rollback behavior. Nên mô tả rõ tại sao chọn isolation mode.

### 13.2. `REQUIRES_NEW` không làm mọi giao dịch “an toàn”

`PROPAGATION_REQUIRES_NEW` tạo transaction mới khi có transaction hiện hành và phù hợp transaction manager; nhưng nếu outer transaction đang giữ lock row mà inner transaction cần, inner có thể chờ hoặc deadlock. Nếu hệ thống nhiều DataSources, cần biết transaction manager của từng thao tác. Không chèn `REQUIRES_NEW` khắp test suite chỉ để row xuất hiện; hãy bắt đầu bằng bỏ `@Transactional` khỏi full-stack tests và tạo fixture đã commit đơn giản.

### 13.3. Test rollback và production commit là những mục tiêu khác nhau

Một repository test có thể dựa rollback để dọn fixture nếu toàn bộ thao tác nằm trong cùng test-managed transaction. Nhưng một integration test xác minh:

~~~text
HTTP request
  → server transaction commits Order
  → outbox publisher
  → Kafka consumer
  → target database commit
~~~

không thể dùng rollback của JUnit test thread làm sạch mọi side effects. Dùng ownership IDs và cleanup từng domain hoặc môi trường tách biệt (database/container/topic) để dọn an toàn.

### 13.4. Test pollution từ cleanup dùng toàn bộ bảng

Anti-pattern:

~~~java
@AfterEach
void clearEverything() {
    jdbc.execute("TRUNCATE TABLE orders CASCADE");
}
~~~

Nếu hai test classes chạy song song, test A có thể xóa dữ liệu mà test B đang dùng. Đây là cross-test contamination chứ không phải eventual consistency. Thay bằng cleanup theo `orderId`, giữ test-owned IDs, hoặc dùng disposable database. Đừng dùng `FLUSHALL` với Redis chung hay xóa topic Kafka chung làm “cleanup nhanh”.

## 14. Khi nào event được phát: flush, commit, after-commit và outbox

Có một chuỗi ba bước thường bị hiểu sai:

1. Application thực hiện thay đổi entity/SQL.
2. Database transaction commit.
3. Application publish sự kiện tới Kafka hoặc processor nội bộ.

Nếu publication xảy ra trước commit, consumer có thể đọc reference chưa tồn tại hoặc nhìn thấy write cuối cùng rollback. Nếu publication xảy ra sau commit, có khoảng thời gian mà source đã commit nhưng Kafka chưa có event; đây là **eventual progression** bình thường nếu contract và reliability mechanism được thiết kế đúng.

### 14.1. `@TransactionalEventListener(AFTER_COMMIT)`

Ví dụ Spring event callback:

~~~java
@TransactionalEventListener(
    phase = TransactionPhase.AFTER_COMMIT
)
public void onOrderCreated(OrderCreated event) {
    publisher.publish(event);
}
~~~

Callback chỉ chạy sau transaction commit (khi event được phát trong transaction phù hợp), giúp tránh gửi event của transaction rollback. Nhưng **nó không làm database commit và Kafka publish thành một atomic commit**. Process có thể chết ngay sau DB commit nhưng trước publish. Để có reliable publication, thường cần transactional outbox hoặc cơ chế có độ bền tương đương.

### 14.2. Transactional outbox làm thay đổi test assertion

Nếu application ghi outbox row cùng transaction với Order:

~~~mermaid
flowchart LR
    API["Order API"] --> TX["PostgreSQL transaction"]
    TX --> O[("orders")]
    TX --> OB[("outbox_events")]
    OB --> P["Publisher/CDC"]
    P --> K[("Kafka")]
    K --> C["Consumer"]
    C --> READ[("projection")]
~~~

Test có thể assert thành các checkpoint:

1. Sau HTTP success: Order state và outbox row **đã commit**.
2. Publisher thấy pending row và gửi event: Kafka broker đã ACK.
3. Consumer áp event: target projection **đã commit**.
4. Kafka offset commit: kiểm tra nếu đó là boundary bắt buộc của case.

Test không cần và không nên giả định cả bốn checkpoint cùng xảy ra trước HTTP response nếu API contract chỉ cam kết bước 1. Nếu outbox row không xuất hiện sau source commit, đây có thể là lỗi transaction atomicity, không phải chỉ cần await lâu hơn.

### 14.3. Test fault injection sau DB commit

Nếu muốn kiểm tra độ bền khi publisher crash, đặt test hook tại **đúng crash window** (sau broker ACK, trước mark-published) hoặc sau source commit trước publisher. Cho publisher khởi động lại và kiểm tra event không mất/duplicate được dedup. Không dùng một `sleep` ngẫu nhiên rồi kill process và mặc định đã tạo ra đúng lịch thực thi cần test.

## 15. Eventual consistency: chỉ chờ những trạng thái hợp đồng cho phép

Một hệ thống eventually consistent có thể trả nguồn dữ liệu mới ngay sau command, nhưng read model/cache/replica vẫn ở version cũ trong một khoảng thời gian. Test phải hỏi hai điều:

- **Mục tiêu gì phải cuối cùng đúng?** Ví dụ projection có `orderId=O-42`, `version=5`, `state=PAID`.
- **Trong deadline nào?** Ví dụ 15 giây cho test broker/database trong CI. Deadline là policy test được chọn, không phải một bảo đảm toán học của eventual consistency.

### 15.1. State chưa đúng không nhất thiết là failure ngay

~~~text
T0  DB source commits OrderPaid(version=5)
T1  Publisher reads outbox
T2  Broker ACK
T3  Consumer polls event
T4  Consumer writes projection
T5  Projection transaction commits
T6  Query projection returns PAID/version=5
~~~

Nếu test query tại T2, projection cũ là điều có thể xảy ra. Chờ tới T6 bằng condition có ý nghĩa. Nhưng nếu T6 không bao giờ đến, deadline cần fail và cung cấp chẩn đoán (source version, outbox pending, event ID, consumer lag, SQL state), không được “đợi đến khi xanh bằng mọi giá”.

### 15.2. Presence không đủ; phải so version và business state

Anti-pattern:

~~~java
await().atMost(Duration.ofSeconds(20))
    .until(() -> projectionExists(orderId));
~~~

Row có thể tồn tại từ event cũ hoặc từ test khác. Đúng hơn:

~~~java
await()
    .atMost(Duration.ofSeconds(20))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() -> {
        var rows = jdbc.queryForList(
            """
            SELECT state, version FROM order_projection
            WHERE order_id = ?
            """,
            orderId
        );

        assertThat(rows).hasSize(1);
        assertThat(rows.get(0).get("state"))
            .isEqualTo("PAID");

        Number version = (Number) rows.get(0).get("version");
        assertThat(version.longValue()).isEqualTo(5L);
    });
~~~

`queryForList` trả danh sách rỗng khi row chưa tồn tại, nên `assertThat(rows).hasSize(1)` tạo một assertion có thể được Awaitility thử lại. Nếu dùng `queryForObject` và row chưa tồn tại, `EmptyResultDataAccessException` có thể cần được cấu hình ignore/retry có chủ đích hoặc thay bằng query trả list như ví dụ. Không ignore mọi exception vì như vậy có thể che SQL syntax errors hoặc schema mismatch tới hết deadline.

### 15.3. “Hội tụ” cần giới hạn cập nhật mới và nguồn sự kiện

Một test chỉ đợi tới state PAID rồi thoát có thể không phát hiện event cũ tới muộn ghi lùi state. Nếu contract yêu cầu monotonic version, hãy có test riêng gửi out-of-order events và xác minh projection không ghi lùi. Nếu event là delta cần xử lý tuần tự, không dùng snapshot last-write-wins vô điều kiện.

### 15.4. Không đánh đồng retry với convergence

Retry tăng tính bền trước transient failure nhưng không bảo đảm consumer tiến triển nếu có poison message, DLT không được redrive hoặc offset bị commit sai. Khi await timeout, kiểm tra event có ở broker không, consumer có xử lý/rollback/DLT không, target DB có marker không. Từng điểm cho biết bài test đang sai timing hay hệ thống thật sự mất liveness.

## 16. Awaitility: deadline, polling, diagnostics và anti-pattern

Awaitility là lựa chọn tiện lợi cho assertions bất đồng bộ trong JUnit. Dùng **bounded polling** để test đợi đúng điều kiện, không phụ thuộc một mốc sleep cố định.

### 16.1. Một predicate phải quan sát hệ thống, không chỉ mock

~~~java
await()
    .alias("order projection reaches PAID at version 5")
    .pollInterval(Duration.ofMillis(250))
    .atMost(Duration.ofSeconds(15))
    .untilAsserted(() -> {
        var snapshot = projectionReader.get(orderId);

        assertThat(snapshot).isPresent();
        assertThat(snapshot.get().state()).isEqualTo("PAID");
        assertThat(snapshot.get().version()).isEqualTo(5L);
    });
~~~

Giả định `projectionReader.get` trả Optional và query thực sự đọc target DB qua transaction mới/connection phù hợp. Polling một mock invocation khi mục tiêu là DB projection không chứng minh tác dụng phụ đã commit.

### 16.2. Deadline theo business/CI budget

Một deadline quá thấp tạo flaky do container startup/load; deadline quá lớn làm CI chậm và che stalls. Chọn dựa trên:

- Typical và tail processing latency khi dependency healthy.
- Startup/assignment overhead đã chờ riêng (không cộng nhầm vào processing).
- CI agent resource quota và concurrency.
- Expected retry/backoff policy.
- Business correctness contract/SLO nếu áp dụng.

Nếu SLA ứng dụng là “projection sau tối đa 3 giây”, không tự đặt timeout 2 phút rồi kết luận tuân SLA; có thể có margin kỹ thuật cho CI test harness nhưng phải báo metric latency riêng. **Không tăng deadline vô hạn để biến bug thành pass.**

### 16.3. Polling query phải side-effect free

Không gọi lại `POST /orders` trong predicate polling; mỗi vòng có thể tạo thêm order, event hoặc payment. Predicate nên chỉ đọc trạng thái; nếu phải trigger retry/republish, đó là một scenario riêng có control rõ.

### 16.4. Nếu query có lỗi nghiêm trọng, fail rõ

`untilAsserted` được thiết kế thử lại assertion chưa đạt; nhưng nếu database trả permission denied, wrong schema, malformed SQL hoặc dependency vĩnh viễn lỗi, nên fail nhanh hoặc ít nhất lưu last exception rõ. Không cấu hình `ignoreExceptions()` mọi loại chỉ để tránh tạm thời lỗi “row not found”.

Một mẫu chẩn đoán thất bại có ích:

~~~text
Await orderId=it-219 version>=5 state=PAID (15s)
Last observed: version=4, state=PENDING
Outbox: eventId=evt-901 publishedAt=present
Kafka: topic=orders.events partition=2 offset=418
Consumer: group=order-read-model lag=6, lastError=DB_TIMEOUT
Target DB: processed marker for evt-901=absent
~~~

Thông tin này phải được lấy từ nguồn đáng tin và không log token, PII hoặc payload nhạy cảm. Không tự điền giá trị suy đoán vào failure report.

## 17. Negative assertions trong hệ thống bất đồng bộ cần completion barrier

Một trường hợp quan trọng trong integration testing là **chứng minh điều không xảy ra**, ví dụ request invalid không phát Kafka event hoặc retry không tạo duplicate payment.

Sai lầm phổ biến:

~~~java
sendInvalidRequest();
assertThat(paymentEventsCount()).isZero();
~~~

Consumer/publisher có thể chưa kịp chạy; test xanh ngay cả khi payment event sẽ xuất hiện một lát sau. Dùng barrier để biết hệ thống đã xử lý đủ phạm vi có thể tạo side effect:

- Transaction request đã commit/rollback.
- Outbox publisher đã quét qua quyết định tương ứng hoặc outbox event absence đã được kiểm chứng ở source.
- Kafka consumer đã xử lý tới **watermark** sau event cần kiểm tra.
- Background job liên quan đã hoàn tất hoặc được pause/quiesce có chủ đích.
- Producer/HTTP stub request stream đã được quan sát tới completion marker.

### 17.1. Ví dụ watermark

~~~text
Topic partition P:
  offset 20  InvalidOrderRequested
  offset 21  TestBarrier(id=B-5)

Consumer processed barrier B-5, committed DB marker.
→ Mọi record trước B-5 trên cùng partition đã được consumer tuần tự
  đi qua theo contract, có thể assert no invalid-side-effect.
~~~

Barrier theo Kafka partition chỉ có ý nghĩa nếu listener xử lý tuần tự theo partition và không giao async work vẫn pending khi đánh dấu barrier. Nó **không** tự chứng minh các partitions khác đã hoàn tất, hoặc external side effects trên worker pool đã kết thúc. Thiết kế barrier phải phù hợp graph thật.

### 17.2. Source-side negative assertion có thể mạnh hơn

Nếu invalid request phải bị từ chối trước khi transaction ghi outbox, assert source DB không có outbox row sau khi request đã trả và transaction kết thúc là một kiểm chứng trực tiếp hơn việc đợi broker “không có event”. Nếu hệ thống có async validator/scheduler, cần thêm policy rõ về thời điểm quyết định và completion.

### 17.3. Đợi khoảng im lặng không thay thế business barrier

`during(Duration.ofSeconds(2))` của Awaitility hoặc sleep kiểm tra trạng thái không thay đổi trong một cửa sổ có giới hạn; nó có ích cho yêu cầu **bounded absence**, nhưng không chứng minh “không bao giờ” nếu event có thể tới sau 10 giây. Ưu tiên barrier/transaction invariant; dùng quiet window chỉ khi contract nêu rõ thời gian và có lý do.

## 18. Thứ tự sự kiện và eventual consistency: stale write hay test timing?

Khi consumer nhận event v5 trước v4, projection có thể:

- Với **full-state snapshot**, áp v5 và từ chối v4 nếu nó tới sau.
- Với **delta event**, yêu cầu v4 được áp trước v5 hoặc phải buffer/replay/reconcile.
- Với **immutable fact** như `PaymentCaptured`, dedup theo event/business action ID, không bỏ qua vì “version thấp”.

Một integration test flaky có thể chỉ xảy ra khi parallelism cao hoặc Kafka retry topic làm event tới muộn. Nếu projection chuyển từ v5 về v4, đây là **bug monotonicity/version guard**, không phải chỉ “eventual” nên được phép sai mãi.

### 18.1. Khi test cần xác minh ordering

Hãy gửi cụ thể events có cùng aggregate ID nhưng version đảo thứ tự bằng producer test, chờ listener processing, rồi kiểm tra state cuối. Không giả định Kafka bảo đảm total ordering giữa mọi partitions hoặc nhiều topics. Kafka ordering theo partition và append order; use-case domain ordering phải dựa trên partition key, sequence/version và consumer semantics.

### 18.2. Version guard minh họa

~~~sql
INSERT INTO order_projection(order_id, version, state)
VALUES (:id, :version, :state)
ON CONFLICT (order_id)
DO UPDATE SET
    version = EXCLUDED.version,
    state = EXCLUDED.state
WHERE order_projection.version < EXCLUDED.version;
~~~

Câu lệnh thích hợp cho **full-state snapshot**. Nếu event chỉ mang delta, không dùng câu lệnh này để bỏ qua các bản cập nhật cộng dồn còn thiếu. Test cần xác định event semantics trước khi chọn assertion.
## 19. Bài integration test Kafka → PostgreSQL ít flaky hơn bằng Testcontainers

Xét bài toán: consumer nhận `OrderStateChanged` qua Kafka và cập nhật bảng `order_projection` trong PostgreSQL. Đích kiểm thử không phải chỉ “producer gửi được Kafka” mà là **event được consumer thực sự xử lý và transaction PostgreSQL commit đúng state/version**.

### 19.1. Schema test và event contract

Sử dụng migration của ứng dụng để tạo tables trước khi JUnit test method chạy. Schema tối thiểu minh họa:

~~~sql
CREATE TABLE order_projection (
    order_id VARCHAR(120) PRIMARY KEY,
    state VARCHAR(40) NOT NULL,
    version BIGINT NOT NULL
);

CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(100) NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Event full-state:

~~~java
public record OrderStateChanged(
    String eventId,
    String orderId,
    long version,
    String state
) {}
~~~

Nếu table `processed_events` dùng event ID unique theo consumer, việc giao lại cùng event không làm lặp side effect. Với delta event, ví dụ này cần thay version strategy để không bỏ qua update chưa áp.

### 19.2. Handler transaction: inbox + projection cùng commit

~~~java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderProjectionHandler {

    private final JdbcTemplate jdbc;

    public OrderProjectionHandler(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void apply(OrderStateChanged event) {
        int firstTime = jdbc.update(
            """
            INSERT INTO processed_events(consumer_name, event_id)
            VALUES ('order-projection', ?)
            ON CONFLICT (consumer_name, event_id) DO NOTHING
            """,
            event.eventId()
        );

        if (firstTime == 0) {
            return;
        }

        jdbc.update(
            """
            INSERT INTO order_projection(order_id, state, version)
            VALUES (?, ?, ?)
            ON CONFLICT (order_id) DO UPDATE SET
                state = EXCLUDED.state,
                version = EXCLUDED.version
            WHERE order_projection.version < EXCLUDED.version
            """,
            event.orderId(), event.state(), event.version()
        );
    }
}
~~~

Nếu projection update lỗi, toàn transaction rollback bao gồm processed-event marker. Listener không được commit Kafka offset như success trong trường hợp đó. Nếu DB commit nhưng offset chưa commit, event có thể được giao lại; inbox khiến nó thành no-op. Điều này phù hợp với **at-least-once delivery và idempotent local effects**.

### 19.3. Listener đồng bộ: return sau commit

~~~java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

@Component
public class OrderProjectionListener {

    private final ObjectMapper json;
    private final OrderProjectionHandler handler;

    public OrderProjectionListener(
            ObjectMapper json,
            OrderProjectionHandler handler) {
        this.json = json;
        this.handler = handler;
    }

    @KafkaListener(
        id = "order-projection-listener",
        topics = "orders.events",
        groupId = "order-projection-it"
    )
    public void onRecord(ConsumerRecord<String, String> record)
            throws JsonProcessingException {

        OrderStateChanged event = json.readValue(
            record.value(), OrderStateChanged.class
        );

        if (!record.key().equals(event.orderId())) {
            throw new IllegalArgumentException(
                "Event key must match orderId"
            );
        }

        handler.apply(event);
    }
}
~~~

Ví dụ giả định `StringDeserializer` cho record value, `StringSerializer` cho producer và ObjectMapper được Spring cấu hình đúng. Listener xử lý đồng bộ, nên method chỉ return khi transaction trong `handler.apply` đã xong. Với business code thực, group ID nên được cấu hình bằng property và namespace phù hợp; ID ở đây chỉ dành cho một broker test cô lập.

### 19.4. JUnit/Testcontainers test: chờ assignment, send, chờ projection

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import com.fasterxml.jackson.databind.ObjectMapper;
import java.time.Duration;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.kafka.config.KafkaListenerEndpointRegistry;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.kafka.test.utils.ContainerTestUtils;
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
    "spring.kafka.consumer.enable-auto-commit=false",
    "spring.kafka.listener.ack-mode=record",
    "spring.kafka.consumer.auto-offset-reset=earliest"
})
class OrderProjectionReliabilityIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Container
    static final KafkaContainer kafka =
        new KafkaContainer(DockerImageName.parse(
            "confluentinc/cp-kafka:7.6.1"
        ));

    @DynamicPropertySource
    static void dependencies(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url",
            postgres::getJdbcUrl);
        registry.add("spring.datasource.username",
            postgres::getUsername);
        registry.add("spring.datasource.password",
            postgres::getPassword);
        registry.add("spring.kafka.bootstrap-servers",
            kafka::getBootstrapServers);
    }

    @Autowired KafkaListenerEndpointRegistry listeners;
    @Autowired KafkaTemplate<String, String> producer;
    @Autowired JdbcTemplate jdbc;
    @Autowired ObjectMapper json;

    @BeforeEach
    void awaitListenerAssignment() {
        var listener = listeners.getListenerContainer(
            "order-projection-listener"
        );

        assertThat(listener)
            .as("Kafka listener must be registered")
            .isNotNull();

        ContainerTestUtils.waitForAssignment(listener, 1);
    }

    @Test
    void waitsForCommittedProjectionNotJustBrokerAck()
            throws Exception {

        String orderId = "it-order-" + UUID.randomUUID();
        String eventId = "it-event-" + UUID.randomUUID();

        String payload = json.writeValueAsString(
            new OrderStateChanged(eventId, orderId, 5, "PAID")
        );

        producer.send("orders.events", orderId, payload)
            .get(10, TimeUnit.SECONDS);

        // Broker ACK không phải projection COMMIT.
        await()
            .alias("order projection committed at version 5")
            .pollInterval(Duration.ofMillis(200))
            .atMost(Duration.ofSeconds(20))
            .untilAsserted(() -> {
                List<Map<String, Object>> rows =
                    jdbc.queryForList(
                        """
                        SELECT state, version FROM order_projection
                        WHERE order_id = ?
                        """,
                        orderId
                    );

                assertThat(rows).hasSize(1);
                assertThat(rows.get(0).get("state"))
                    .isEqualTo("PAID");
                Number version = (Number)
                    rows.get(0).get("version");
                assertThat(version.longValue()).isEqualTo(5L);

                Long markerCount = jdbc.queryForObject(
                    """
                    SELECT COUNT(*) FROM processed_events
                    WHERE consumer_name = 'order-projection'
                      AND event_id = ?
                    """,
                    Long.class,
                    eventId
                );
                assertThat(markerCount).isEqualTo(1L);
            });
    }
}
~~~

### 19.5. Những giả định để ví dụ chạy được

- Đây là **integration-test skeleton** cho Spring Boot, Spring Kafka, Awaitility, AssertJ, JUnit 5, PostgreSQL/Testcontainers 1.x; project cần khai báo dependencies tương thích.
- Application tạo bảng qua migrations và phải có producer/consumer serializers/deserializers phù hợp.
- Topic `orders.events` với **một partition** phải được tạo trước lúc chờ listener assignment (qua `NewTopic` bean/KafkaAdmin hoặc test provisioning). Không phụ thuộc auto-create mơ hồ.
- Group `order-projection-it` chạy trên broker riêng của class, tránh cạnh tranh với tests khác.
- Spring context lifecycle được đánh dấu dirty sau class để giảm nguy cơ reuse context trỏ vào containers đã dừng. Chiến lược lifecycle thực tế phải xét toàn suite.
- Không dùng `@Transactional` trên test method vì test đang quan sát commit của consumer thread. Database container là tài nguyên disposable cho class; fixture IDs là duy nhất, không dùng global cleanup phá test khác.
- Đoạn test không assert HTTP boundary. Nếu scenario bắt buộc API → DB → outbox → Kafka → read model, cần một test khác kích hoạt API/command thật và kiểm tra source/outbox cùng projection.
- Test code chỉ minh họa cách cấu trúc, chưa được build/run trong bài viết; cần điều chỉnh theo schema và phiên bản đã pin.

### 19.6. Vì sao bài test ít flaky hơn?

- Chờ **listener assignment** thay vì đoán bằng sleep.
- Dùng event ID/order ID riêng, hạn chế cross-test contamination.
- Producer future ACK chứng minh record đã được broker nhận.
- Chờ target DB state/version/processed marker thực tế bằng deadline rõ.
- Không nhầm transaction rollback của JUnit với consumer transaction.
- Nếu timeout, có thể kiểm tra event ID, broker lag, consumer errors và target DB để phân loại.

**Quan trọng:** polling giúp test phản ánh eventual contract, nhưng không sửa consumer bị mất event hoặc sai transaction. Nếu event không bao giờ được xử lý, test vẫn phải fail.

## 20. Tái hiện flaky bằng fault injection có điểm dừng xác định

Chạy một test một trăm lần có thể thu thập evidence, nhưng không tạo được chính xác race cần kiểm tra. Để chứng minh lỗi liên quan readiness, transaction hoặc eventual processing, hãy điều phối bằng hooks/latches/barriers.

### 20.1. Readiness injection

- Khởi động dependency chậm có chủ đích bằng fault proxy hoặc readiness gate riêng.
- Cho ứng dụng tạo context nhưng giữ Kafka topic/consumer assignment chưa ready.
- Kiểm tra test harness **chờ điều kiện đúng** thay vì ngủ cố định.
- Bật dependency/allow assignment rồi xác minh test tiến triển.

Không dùng Docker/network faults trên infrastructure dùng chung của CI; tạo environment isolation và teardown.

### 20.2. Transaction injection

~~~java
CountDownLatch beforeCommit = new CountDownLatch(1);
CountDownLatch allowCommit = new CountDownLatch(1);

// Transaction A insert fixture rồi signal beforeCommit.
// Test trên connection B phải không thấy fixture trước commit.
// Release allowCommit; A COMMIT.
// Connection B đọc lại qua transaction mới và thấy fixture.
~~~

Đây là pseudocode về orchestration, không phải đoạn test hoàn chỉnh. Đặt latches đúng vị trí trong production/test seam, bảo đảm timeout và release trong `finally`. Với PostgreSQL `READ COMMITTED`, B có snapshot theo statement; với `REPEATABLE READ`, cần mở transaction mới nếu muốn thấy commit sau đó.

### 20.3. Eventual processing injection

- Consumer nhận record nhưng dừng tại hook trước target DB transaction commit.
- Test xác minh broker ACK đã xảy ra nhưng projection còn cũ.
- Release hook, consumer commit.
- Await projection version mới; test pass.
- Lặp với consumer exception/rollback để chứng minh deadline fail có chẩn đoán.

Test này chứng minh **khác biệt giữa broker ACK và consumer commit** theo lịch thực thi xác định.

### 20.4. Khóa timeout và cleanup

Mọi latch/fault injection phải có:

- Timeout để không treo CI.
- `try/finally` release hoặc stop.
- Resource ownership rõ: topic, container, DB row, listener instance.
- Tách test hook khỏi production behavior hoặc bật chỉ trong test profile.
- Log điểm hook được chạm tới để biết có thực sự tạo đúng crash window hay không.

Nếu kill process ngẫu nhiên, có thể nó chết trước khi tới điểm muốn kiểm tra. Không gọi test đó là bằng chứng về một crash window cụ thể khi không có hook/ack xác nhận.
## 21. Thu thập bằng chứng để phân biệt readiness, transaction và eventual lag

Trong một bài integration test thất bại, thông điệp `Expected 1 row but found 0` chưa đủ để phân loại. Cần đặt quan sát trên **timeline có cùng correlation ID**:

| Mốc | Bằng chứng nên giữ | Nếu thiếu |
| --- | --- | --- |
| Test bắt đầu | Test ID, run ID, JVM fork, thread, fixture ID | Không xác định scope lỗi |
| Container sẵn sàng | Start/ready timestamps, container logs, mapped address | Không phân biệt startup race |
| Spring context ready | Profile, datasource URL/DB name, migrations status | Có thể test sai environment |
| Kafka topic/listener ready | Topic partitions, listener ID, assignments, group | Có thể gửi vào consumer chưa join hoặc group nhầm |
| Fixture commit | Transaction ID/commit event, source row ID/version | Không biết dữ liệu đã nhìn thấy được chưa |
| HTTP response | Status, request/correlation ID, server processing timestamp | Không liên kết request với DB write |
| Broker ACK | Topic, partition, offset, event ID | Không biết event thật sự vào broker |
| Consumer handling | Poll/handler start, retry attempts, exception, DLT | Không phân biệt lag với permanent failure |
| Target DB commit | Projection ID/version/state, inbox marker | Không biết eventual convergence đã xảy ra |
| Assert timeout | Last observed value, deadline, polling count, SQL source | Không biết test đang chờ sai điều kiện |

Nếu source DB có order version 5, outbox row đã commit nhưng Kafka không có event, vấn đề nằm ở publisher/CDC/broker. Nếu Kafka có record nhưng không có consumer assignment hoặc DLT đang tăng, cần xử lý listener. Nếu consumer đã commit projection version 5 mà test vẫn đọc version 4, hãy kiểm tra **test query đang trỏ database/replica nào hoặc đang bị snapshot/JPA cache giữ dữ liệu cũ**.

### 21.1. Structured log nên có cùng một khóa truy vết

Ví dụ synthetic fields:

~~~json
{
  "testRunId": "ci-8021",
  "testCase": "OrderProjectionReliabilityIT",
  "orderId": "it-order-9a1f",
  "eventId": "it-event-07e9",
  "aggregateVersion": 5,
  "topic": "orders.events",
  "partition": 0,
  "offset": 481,
  "consumerGroup": "order-projection-it",
  "phase": "projection-commit",
  "elapsedMillis": 742
}
~~~

Không ghi toàn bộ HTTP body chứa PII, bearer tokens, credentials hoặc raw payment data. Tránh dùng mỗi `orderId/eventId` làm metric label vì cardinality cao; có thể đưa vào logs/traces có retention, còn metrics dùng labels hữu hạn như suite, event type, service và outcome.

### 21.2. Đồng hồ và thứ tự thời gian

Timestamps giữa nhiều containers/hosts có thể chênh vì clock skew. Dùng:

- **Monotonic clock** trong cùng process để đo duration (như `System.nanoTime()`).
- Correlation IDs và domain versions/offsets để suy quan hệ xử lý.
- Wall-clock timestamps để hỗ trợ điều tra đa hệ thống, nhưng không dùng chúng thay phiên bản/sequence của aggregate.

Đừng kết luận “consumer commit trước producer send” chỉ vì hai timestamps từ hai host không đồng bộ hiển thị ngược nhau.

### 21.3. Metrics cần cho CI

- Container startup/readiness duration.
- Spring context cache hit/miss và startup duration.
- JDBC connection acquisition pending/timeout.
- PostgreSQL lock wait, deadlock, transaction duration.
- Kafka consumer group lag, rebalance count và partition assignments.
- Outbox oldest pending age.
- Projection end-to-end latency từ source commit tới target commit.
- Awaitility deadline misses phân loại theo failure reason.
- First-attempt flake rate và pass-after-retry.
- Background worker/scheduler errors không làm JUnit test thread fail trực tiếp.

Thực hiện instrumentation vừa đủ; logs quá nhiều trên mỗi polling attempt có thể ảnh hưởng timing và tạo thêm I/O bottleneck.

## 22. Cây quyết định chẩn đoán một integration test flaky

~~~mermaid
flowchart TD
    F["Test pass/fail thất thường"] --> C{"Lỗi trước khi request/event được nhận?"}
    C -->|"Có"| R["Kiểm tra container, schema, Spring app, topic, listener readiness"]
    C -->|"Không"| V{"Source data đã commit và nhìn thấy từ transaction mới?"}
    V -->|"Không"| T["Kiểm tra test @Transactional, flush != commit, DataSource, isolation"]
    V -->|"Có"| A{"Workflow có asynchronous hop?"}
    A -->|"Có"| E["Kiểm tra broker ACK, consumer, outbox, processed marker, target version"]
    A -->|"Không"| I["Kiểm tra functional assertion và shared fixture"]
    E --> H{"Đã tới target commit?"}
    H -->|"Không"| L["Chẩn đoán lag/retry/DLT/permanent failure"]
    H -->|"Có"| Q["Kiểm tra test query, snapshot/JPA cache và wait condition"]
    R --> RE["Tạo readiness barrier và rerun"]
    T --> RE2["Commit fixture đúng scope rồi rerun"]
    L --> RE3["Sửa consumer/timeout policy rồi rerun"]
    I --> RE4["Cô lập fixture và xác minh business invariant"]
    Q --> RE5["Dùng fresh transaction + đúng target DB"]
~~~

### 22.1. Trình tự triage 10 phút đầu tiên

1. **Đọc lỗi chính xác:** connection/SQL exception, assertion mismatch, await timeout hay process crash?
2. **Khoanh thời điểm:** lỗi ở setup/startup, trong HTTP request, hay sau broker ACK?
3. **Kiểm tra nguồn thật:** JDBC URL/schema, Kafka topic/group, HTTP stub base URL có đúng môi trường?
4. **Kiểm tra commit:** fixture/source đã commit? Test đang đọc qua transaction khác/snapshot nào?
5. **Kiểm tra async path:** event ID có ở outbox/broker, consumer có nhận, target DB đã commit?
6. **Kiểm tra contamination:** chỉ fail khi chạy full suite/parallel? Có global cleanup/shared state?
7. **Chọn một phép thử phân biệt:** readiness gate, committed fixture, fresh query, barrier hay isolate namespace.
8. **Rerun với evidence:** giữ nguyên commit/versions và ghi điều kiện đã thay đổi.

Nếu chỉ một trong các bước làm test pass, chưa chắc đã chứng minh root cause. Ví dụ thêm 10 giây sleep có thể che cả readiness lẫn eventual lag; dùng trạng thái quan sát được mới phân biệt.

### 22.2. Phép thử phân biệt ba nhóm

| Giả thuyết | Thay đổi có kiểm soát | Kết quả ủng hộ giả thuyết |
| --- | --- | --- |
| Container chưa ready | Thêm health/JDBC readiness gate, không tăng business timeout | Lỗi setup biến mất; readiness timestamp trước first operation |
| Schema chưa migrate | Chờ Flyway/Liquibase completion | Không còn lỗi missing table, schema version đúng |
| Kafka listener chưa assign | Chờ `waitForAssignment` đúng partition | Test không còn phụ thuộc startup timing |
| Test fixture chưa commit | Tách fixture transaction và commit trước request | HTTP/consumer thread nhìn thấy row |
| Snapshot/JPA stale | Poll qua fresh transaction, clear persistence context khi cần | Thấy version mới mà không tăng timeout |
| Eventual-consistency race | Poll target state/version thay assert ngay | Pass trong bounded deadline; lag được đo |
| Event mất vĩnh viễn | Không thay đổi dù await và consumer logs báo lỗi | Cần sửa logic/retry/offset, không chỉ chờ |
| Shared cleanup | Unique fixture IDs + remove TRUNCATE | Fail theo thứ tự/parallel biến mất |
| Resource saturation | Hạ parallelism, đo DB/CPU pressure | Timeout giảm tương ứng với contention |

## 23. CI flake triage: đo first-attempt, không “rerun đến khi xanh”

Một suite có 500 integration tests mà mỗi tuần báo vài failures chỉ xảy ra ở CI rất dễ bị coi là “nhiễu”. Cần ghi đầy đủ để phát hiện regression:

- **First-attempt pass rate:** bao nhiêu test runs pass ngay lần đầu?
- **Pass-after-retry:** bao nhiêu test runs chỉ xanh khi retry?
- **Failure class:** readiness/transaction/eventual/shared state/infra/product bug.
- **Run context:** commit, JDK, Docker images, CPU/RAM quota, fork/shard.
- **Time to trusted green:** bao gồm retries và triage.
- **Top flake offenders:** test IDs thường fail và độ trễ p95.

### 23.1. Không auto-retry vô hạn

Retry có thể hữu ích để cung cấp thêm dữ liệu nhưng cần giới hạn, giữ cả lần fail đầu tiên và không giảm nghiêm ngặt acceptance gate cho test quan trọng. Nếu retry che một concurrency bug hiếm, pipeline xanh có thể cho phép code lỗi đi vào production.

Quarantine chỉ nên dùng có thời hạn, owner và replacement coverage. Không xóa test khỏi suite mà vẫn báo “đủ integration coverage”.

### 23.2. Chạy cùng test ở ba hình thái

| Chế độ | Mục đích | Điều dễ phát hiện |
| --- | --- | --- |
| Một test, một JVM | Baseline theo contract | Regression hoặc dependency readiness độc lập |
| Lặp test trong cùng JVM | Race trong fixture/cache/lifecycle | State leak, stale context, timing |
| Cả suite song song | Interference/resource pressure | Trùng IDs, topic/group, cleanup chéo |

Nếu test chỉ fail khi song song, đó là bằng chứng để điều tra concurrency, không phải giấy phép thay mọi async assertions bằng sleep. Nếu test fail ngay trong một lần chạy riêng khi CI cold-start, ưu tiên kiểm tra readiness và startup/provisioning.

### 23.3. Biết khi nào task không chạy

Một CI pipeline có thể “xanh” vì integrationTest task bị SKIPPED/UP-TO-DATE/FROM-CACHE hoặc test discovery không chọn class. Đây không phải flaky assertion, nhưng vẫn là vấn đề chất lượng evidence. Đối chiếu test dự kiến với test discovered/executed và report artifacts; không dùng 0 failure để kết luận test đã chứng minh các integration boundaries.

### 23.4. Fault injection có riêng profile

Các tests cố ý chặn container/listener hoặc tạo database lock nên được cô lập, có deadline, teardown và CI cadence phù hợp. Một test chaos làm chậm cả broker chia sẻ sẽ khiến các test khác thất bại và tạo flaky infrastructure không liên quan. Chạy fault tests trên resources thuộc riêng scenario.

## 24. Những cách “sửa flaky” nên tránh

| Cách sửa tạm | Vì sao nguy hiểm | Thay bằng |
| --- | --- | --- |
| `Thread.sleep(5000)` trước test | Không chứng minh readiness, chậm và vẫn race | Chờ dependency readiness có tên |
| `Thread.sleep(5000)` sau Kafka send | Không chứng minh consumer commit | Poll projection/inbox marker |
| Tăng timeout lên vài phút | Che lag/permanent failure và chậm CI | Đo latency + deadline có cơ sở |
| Catch mọi exception trong polling | Che schema/auth/SQL error | Retry chỉ trạng thái chưa đạt |
| Gắn `@Transactional` cho full HTTP test để rollback | Không rollback server/listener thread | Committed fixture + scoped cleanup |
| Gọi `flush()` để “cho consumer thấy” | Flush chưa commit | Explicit transaction boundary |
| Reset DB/topic/Redis toàn cục | Xóa data test khác | IDs/namespaces riêng |
| Tắt parallel execution toàn suite | Che contamination và giảm tốc | Cô lập test, serialize chỉ resource thực sự chung |
| Retry vô hạn tới khi xanh | Che bug và lãng phí CI | First-attempt evidence, bounded retry |
| Mock Kafka/DB khi test đang xác minh chúng | Mất integration boundary cần chứng minh | Testcontainers + contract thật |
| Chỉ assert HTTP 200 | Không kiểm tra DB/event side effect | Assert source/target state/version |
| Chỉ assert “row có tồn tại” | Có thể stale/nhầm tenant | Assert ID, version, state, ownership |
| Dùng cùng Kafka group/topic nhiều tests | Competing consumers, rebalance | Per-suite topic/group |
| Dùng test method transaction để poll | Có thể giữ snapshot cũ | Fresh read transaction/connection |
| Dùng fixed port | CI parallel conflict | Dynamic ports từ Testcontainers/stub |
| Bỏ lỗi vì pass trên máy cá nhân | Không khớp environment và tải CI | Giữ logs, phân loại bằng chứng |

### 24.1. Một bản sửa đúng phải có test chống tái phát

Sau khi xác định root cause, thêm assertion hoặc harness check để lỗi không lặp. Ví dụ:

- Startup race → test chờ Kafka assignment và ghi failed readiness nếu timeout.
- Fixture commit race → test đọc fixture từ server thread sau commit.
- Consumer lag race → poll đúng target version, timeout có log event ID/lag.
- Stale snapshot → query target qua fresh connection, test riêng cho isolation semantics.
- Global cleanup → stress test chạy đồng thời với IDs riêng và kiểm tra không contamination.

Thay đổi tên test hoặc tăng sleep không đảm bảo lỗi được sửa nếu không có bằng chứng chuyển từ trạng thái sai sang đúng.
## 25. Bài tập: xử lý ba loại flake trong luồng đặt hàng

Ứng dụng có:

- `Orders API` (Spring Boot) ghi `orders` và `outbox_events` vào PostgreSQL.
- Outbox publisher gửi `OrderCreated` tới Kafka.
- `OrderProjectionListener` đọc Kafka và ghi `order_projection` vào database.
- `PaymentClient` gọi HTTP stub để kiểm tra phương thức thanh toán.
- Bộ JUnit dùng `@SpringBootTest(RANDOM_PORT)`, PostgreSQL/Kafka Testcontainers, Awaitility và một số tests chạy song song.

Ba bài test sau thường fail ở CI.

### 25.1. Tình huống A — readiness

Log mẫu:

~~~text
10:00:00.000 Testcontainers: Kafka container started
10:00:00.200 Spring context: started
10:00:00.220 Test: sent OrderCreated eventId=evt-17
10:00:00.260 Test: assert projection row -> not found
10:00:01.100 Kafka listener: assigned partition orders.events-0
10:00:01.190 Kafka listener: processed evt-17
10:00:01.205 Projection DB: committed version=1
~~~

**Câu hỏi:**

1. Kafka container started chứng minh điều gì?
2. Consumer đã sẵn sàng lúc test assert chưa?
3. Test có nên pass nếu event được xử lý sau khi assertion thất bại không?
4. Sửa test thế nào để kiểm tra đúng eventual contract?

**Gợi ý:** chờ listener assignment nếu test cần kiểm chứng readiness; sau producer ACK, poll projection đúng event ID/order ID/version. Đặt deadline rõ, ghi last observed state khi timeout. Nếu consumer theo at-least-once và record đã được broker lưu, việc gửi trước assignment không tự làm mất record; failure chính của test ở đây là assert quá sớm.

### 25.2. Tình huống B — transaction visibility

Test:

~~~java
@Transactional
@Test
void orderIsVisibleThroughHttp() {
    jdbc.update(
        "INSERT INTO orders(order_id, state) VALUES (?, ?)",
        "O-100", "CREATED"
    );

    var response = http.getForEntity(
        "/orders/O-100", String.class
    );

    assertThat(response.getStatusCode().is2xxSuccessful()).isTrue();
}
~~~

CI trả `404` dù kiểm tra SQL trong test thread thấy row tồn tại.

**Câu hỏi:**

1. Ai đang giữ transaction chứa INSERT?
2. Server xử lý HTTP request ở connection/transaction nào?
3. `jdbc.flush()` hoặc `EntityManager.flush()` có giải quyết visibility không?
4. Sau khi sửa setup, cần cleanup như thế nào để không làm test khác fail?

**Gợi ý:** bỏ test-managed outer transaction cho full-stack scenario, tạo fixture bằng `TransactionTemplate` đã commit hoặc transaction-isolated setup, dùng unique order ID và cleanup theo owner sau khi async work hoàn tất. Không tin rollback của test thread sẽ xóa writes do HTTP server transaction đã commit.

### 25.3. Tình huống C — eventual consistency hay bug consumer?

Timeline:

~~~text
10:03:00.000 HTTP POST /orders -> 201
10:03:00.050 Orders DB: order v4 COMMIT
10:03:00.090 Outbox: event evt-400 published
10:03:00.110 Kafka producer: ACK topic orders.events offset 921
10:03:00.130 Test: projection query -> v3 PENDING
10:03:02.500 Kafka consumer: handling evt-400
10:03:02.520 Projection DB: COMMIT v4 CREATED
10:03:20.000 Test: Awaitility timeout waiting v4 PAID
~~~

**Câu hỏi:**

1. Assertion tại `10:03:00.130` có được phép fail ngay không?
2. Tại `10:03:02.520`, projection đã hội tụ theo contract nào?
3. Nếu source event là `OrderCreated(state=CREATED)` nhưng test kỳ vọng `PAID`, đây có chắc là timing flake không?
4. Những dữ liệu nào cần đọc trước khi tăng deadline?

**Gợi ý:** bước đầu cần phân biệt eventual lag v3 → v4 với **mismatch business contract** `CREATED` vs `PAID`. Nếu event chỉ cam kết `CREATED`, đợi `PAID` vô hạn sẽ không đúng. Kiểm tra event payload, source state, outbox row, consumer logs, projection version/state và các business transitions trước khi thay timeout.

### 25.4. Nhiệm vụ triển khai

1. Viết một test JUnit với PostgreSQL Testcontainers để chứng minh row chưa commit không được nhìn thấy trên connection độc lập.
2. Thêm một test với fixture đã commit và HTTP request trên server thread.
3. Dùng Kafka Testcontainers tạo topic một partition và chờ listener assignment.
4. Publish event có `eventId`/`orderId` riêng; assert producer ACK và target projection commit bằng Awaitility.
5. Gửi duplicate event ID và xác minh inbox marker/business effect không tăng.
6. Chạy test ba lần: chạy riêng, lặp trong cùng JVM và chạy cả suite song song.
7. Ghi logs có test ID, event ID, DB URL/schema, topic/partition/offset và last observed version.
8. Cố ý chặn consumer trước target COMMIT bằng latch; xác minh test chờ, rồi release để pass.
9. Tạo một negative scenario “invalid request không phát event” và xác định completion barrier phù hợp.
10. Viết bảng phân loại root cause thay vì chỉ tăng timeout.

### 25.5. Tiêu chí nghiệm thu

- Không có `Thread.sleep` cố định dùng làm readiness/convergence barrier.
- PostgreSQL/Kafka là dependencies thật ở các ranh giới đang kiểm tra.
- Không có outer test-managed transaction che fixture visibility.
- Fixture/topic/group/test IDs có scope rõ, không cleanup toàn cục.
- Assertions so đúng state/version và side effects, không chỉ “row tồn tại”.
- Failure report có last observed values, dependency readiness và transaction context.
- Test fail khi consumer xử lý sai hoặc vĩnh viễn không hội tụ, thay vì retry vô hạn.
- Kết quả chạy riêng và chạy full suite nhất quán trong cùng contract.

## 26. Checklist chẩn đoán và bảo trì flaky integration tests

### Readiness

- [ ] Xác định dependency nào phải ready trước thao tác đầu tiên.
- [ ] Chờ container/JDBC readiness bằng signal thực, không dựa vào port mở đơn thuần.
- [ ] Xác nhận Flyway/Liquibase/schema migrations hoàn tất trước query nghiệp vụ.
- [ ] Kiểm tra Spring context và application HTTP readiness ở mức phù hợp.
- [ ] Topic Kafka tồn tại và có partition count mong đợi.
- [ ] Kafka listener container có ID đúng và đã assignment đủ partitions.
- [ ] HTTP stub được start, inject đúng URL và register mappings trước request.
- [ ] Không reuse Spring context trỏ tới Testcontainer đã dừng.
- [ ] Startup/readiness timeout có log container, schema và listener state.
- [ ] Không dùng fixed sleep làm bằng chứng readiness.

### Transaction và fixture

- [ ] Biết fixture được tạo trong transaction nào, có commit chưa.
- [ ] Phân biệt JUnit test thread, HTTP server thread, Kafka listener thread và background worker.
- [ ] Không giả định `@Transactional` trên test rollback DB writes của server/consumer.
- [ ] Không coi `flush()` tương đương `commit()`.
- [ ] Nếu dùng `@Sql`, biết transaction mode, DataSource và transaction manager.
- [ ] Với polling, tránh long-lived `REPEATABLE READ` snapshot/JPA persistence context stale.
- [ ] Dùng fixture ID riêng và cleanup theo owner; không `TRUNCATE` bảng chung.
- [ ] Chờ async completion trước cleanup hoặc dùng môi trường disposable.
- [ ] Database URL/schema/tenant trong test khớp dependency mà app đang dùng.
- [ ] Giải thích rõ khi nào `REQUIRES_NEW` thật sự cần, không lạm dụng.

### Eventual consistency và Kafka

- [ ] Phân biệt source DB commit, outbox row, broker ACK, consumer processing và target DB commit.
- [ ] Test producer không bị nhầm thành test consumer business effect.
- [ ] Event có event ID, aggregate ID/version và correlation metadata rõ.
- [ ] Awaitility/polling dùng deadline, interval và predicate kiểm tra state/version thực.
- [ ] Polling không tạo side effect mới hoặc vô tình giữ snapshot cũ.
- [ ] Không ignore mọi exception chỉ để polling tiếp.
- [ ] Consumer exception/retry/DLT/offset state được quan sát khi timeout.
- [ ] Duplicate event không tạo duplicate business effect nếu contract yêu cầu idempotency.
- [ ] Version guard phù hợp full-state snapshot hay delta.
- [ ] Negative assertion có completion barrier hoặc bounded absence contract.
- [ ] Không đánh đồng eventual consistency với sự cố mất event vĩnh viễn.

### CI và khả năng tái hiện

- [ ] Lưu commit, JDK/Spring/Testcontainers versions, Docker images và CI profile.
- [ ] Báo first-attempt failures riêng với pass-after-retry.
- [ ] Chạy test riêng, repeated và full suite để nhận diện contamination.
- [ ] Không dùng cùng topic/group/Redis prefix/fixed port cho concurrent tests thiếu cô lập.
- [ ] Collect logs: container readiness, DB transactions, Kafka assignment/offset, target version.
- [ ] Theo dõi Hikari pending, PostgreSQL locks, consumer lag và Docker resources.
- [ ] Fault injection dùng latch/hook xác định, timeout và `finally` teardown.
- [ ] Không biến một regression nghiệp vụ thành “flake infrastructure” chỉ vì rerun xanh.
- [ ] Quarantine có owner, expiry và replacement coverage nếu được phép.
- [ ] Có acceptance gate đối chiếu tests dự kiến với discovered/executed/reported.
- [ ] Khi timeout, failure message cho biết điều kiện đang chờ và trạng thái cuối.
- [ ] Một bản sửa flaky được chứng minh bằng test chống tái phát, không chỉ tăng timeout.

## 27. Kết luận: tìm mốc sai trước khi chỉnh thời gian chờ

Để xử lý flaky integration test, hãy phân biệt ba câu hỏi:

1. **Readiness:** hệ thống đã sẵn sàng *nhận và thực hiện thao tác này* chưa?
2. **Transaction:** dữ liệu cần kiểm tra đã được *commit và nhìn thấy trong transaction/connection tương ứng* chưa?
3. **Eventual consistency:** sau khi source commit, *đường bất đồng bộ đã hội tụ tới đúng state/version trong deadline hợp đồng* chưa?

Nếu readiness chưa đạt, chờ đúng readiness signal. Nếu fixture chưa commit, sửa transaction boundary và cách tạo fixture. Nếu source đã commit nhưng projection chưa hội tụ, dùng bounded polling và quan sát broker/consumer/target DB. Nếu projection không bao giờ đúng, cần điều tra logic, message loss, offset, retry, stale snapshot và state machine thay vì kéo dài sleep.

Một bộ integration test bền vững trong **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST** không chỉ chạy qua API, Spring service, PostgreSQL, Kafka và HTTP dependencies thật. Nó còn phải **chứng minh đúng mốc readiness, đúng commit boundary và đúng eventual outcome**, đồng thời giữ đủ logs/metadata để phân biệt lỗi timing với bug nghiệp vụ. Khi điều kiện chờ và quan sát được thiết kế chính xác, flaky failures trở thành các tình huống có thể giải thích, tái hiện và sửa tận gốc thay vì những lần CI “đỏ ngẫu nhiên”.
