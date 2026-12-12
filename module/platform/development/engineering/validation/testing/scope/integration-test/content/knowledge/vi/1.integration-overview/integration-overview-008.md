# Lộ trình từ một kết nối đơn giản đến luồng tích hợp nhiều thành phần

## 1. Mục tiêu và bối cảnh

Một bài kiểm thử đơn vị có thể chứng minh rằng `OrderService` gọi `OrderRepository.save()` và `EventPublisher.publish()` với tham số đúng. Tuy nhiên, bài kiểm thử đó **chưa chứng minh** Spring đã mở transaction đúng, câu lệnh SQL chạy được trên PostgreSQL, dữ liệu được commit trước khi gửi sự kiện, Kafka chuyển được thông điệp đến consumer hay client HTTP xử lý đúng phản hồi từ hệ thống ngoài. Đó là khoảng trống mà **kiểm thử tích hợp (integration testing)** cần lấp đầy.

Trong phạm vi **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**, chúng ta học cách thiết kế và triển khai bài kiểm thử để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài. Công cụ thực hành gồm **JUnit 5**, **Spring TestContext**, **Testcontainers**, fixture, transaction và cơ chế cô lập dữ liệu nhằm xây dựng bộ test đáng tin cậy trên CI.

Sau bài học, bạn có thể:

- Chia một luồng nghiệp vụ lớn thành các ranh giới tích hợp có thể kiểm thử độc lập.
- Đi từ một kết nối service–database đến API, messaging và HTTP bên ngoài theo thứ tự tăng dần độ phức tạp.
- Chọn thành phần chạy thật, thành phần thay bằng test double và xác định bằng chứng cần kiểm tra ở mỗi mốc.
- Viết kiểm thử JUnit/Spring với database thật bằng Testcontainers và xử lý luồng bất đồng bộ bằng điều kiện chờ rõ ràng.
- Thiết kế fixture, transaction, khóa định danh và cleanup để bài kiểm thử không ảnh hưởng lẫn nhau.
- Đưa các bài kiểm thử vào CI theo nhiều tầng, có khả năng chẩn đoán khi xảy ra lỗi.

**Nguyên tắc xuyên suốt:** tăng số thành phần thực tế **chỉ khi** tầng kiểm thử ngay trước đó đã chứng minh được hợp đồng của nó. Một kịch bản tích hợp lớn không thay thế những bài kiểm thử ranh giới nhỏ: khi thất bại, ta vẫn cần biết lỗi xuất hiện ở đâu.

## 2. Ví dụ xuyên suốt: đặt hàng và giữ tồn kho

Giả sử một hệ thống thương mại có các thành phần sau:

1. Client gửi `POST /orders` với `externalOrderId`, `sku`, `quantity`.
2. `OrderController` gọi `OrderService`. Trong **một transaction PostgreSQL**, service tạo đơn ở trạng thái `PENDING_RESERVATION` và ghi bản ghi `outbox_events` mang sự kiện `order.created`.
3. Một tiến trình publisher đọc outbox đã commit, gửi sự kiện vào Kafka rồi ghi nhận trạng thái phát sự kiện.
4. `ReservationConsumer` nhận sự kiện và gọi HTTP đến dịch vụ tồn kho: `POST /reservations`, kèm khóa idempotency.
5. Khi tồn kho trả về kết quả giữ hàng thành công, consumer cập nhật đơn thành `CONFIRMED`. Khi hết hàng, đơn chuyển `REJECTED`. Lỗi tạm thời phải được retry theo chính sách của ứng dụng.

Sơ đồ luồng:

```mermaid
flowchart LR
    A[Client] -->|POST /orders| B[OrderController]
    B --> C[OrderService]
    C -->|transaction| D[(PostgreSQL: orders)]
    C -->|cùng transaction| E[(PostgreSQL: outbox_events)]
    E --> F[OutboxPublisher]
    F -->|order.created| G[(Kafka)]
    G --> H[ReservationConsumer]
    H -->|POST /reservations| I[Dịch vụ tồn kho]
    H -->|cập nhật trạng thái| D
```

Mô hình này có ba loại tính nhất quán cần phân biệt:

- **Nội bộ database:** `orders` và `outbox_events` phải cùng commit hoặc cùng rollback.
- **Giữa database và Kafka:** hai hệ thống không tự động nằm trong một transaction chung. Outbox giúp tránh trạng thái đơn đã commit nhưng sự kiện chưa có dấu vết cần phát; publisher vẫn có khả năng gửi lặp khi retry.
- **Giữa Kafka và HTTP bên ngoài:** consumer có thể xử lý lặp hoặc gặp timeout. Cần idempotency key, xử lý lỗi và trạng thái cuối cùng có thể quan sát được.

Đây là **hệ thống minh họa** để học cách thiết kế test; tên entity, endpoint, property và bảng cần điều chỉnh theo dự án thực tế. Không cần xây dựng toàn bộ kiến trúc trên ngay từ bài test đầu tiên.

## 3. Vẽ bản đồ ranh giới trước khi viết test

Một ranh giới tích hợp là nơi dữ liệu hoặc hành vi đi qua hai thành phần có hợp đồng riêng: service → JDBC, HTTP → controller, producer → broker, consumer → HTTP client. Với mỗi ranh giới, hãy ghi lại **đầu vào, quan sát được gì, loại lỗi có thể xuất hiện và loại test phù hợp**.

| Ranh giới | Hợp đồng cần xác minh | Tại sao mock thuần túy chưa đủ? |
| --- | --- | --- |
| Service → PostgreSQL | Mapping, ràng buộc unique/FK, câu SQL, commit/rollback | Mock repository không chạy SQL, schema hay transaction thật |
| HTTP → Spring Controller | Route, JSON, validation, status code, header | Gọi trực tiếp method controller không đi qua HTTP stack |
| Outbox → Kafka | Serialization, topic, key, bootstrap, producer gửi được | Mock publisher không kiểm tra broker và cấu hình client |
| Kafka → Consumer | Deserialization, listener, retry, xử lý lặp | Gọi trực tiếp consumer method bỏ qua broker và offset |
| Consumer → API tồn kho | HTTP method/path/body/header, timeout, lỗi 4xx/5xx | Mock Java interface bỏ qua network, JSON và HTTP protocol |
| Toàn luồng | Trạng thái cuối cùng đúng sau nhiều bước bất đồng bộ | Các test đơn lẻ không chứng minh các bước nối với nhau |

**Quy tắc chọn thực/mô phỏng:**

- Chạy **PostgreSQL thật trong Testcontainers** nếu mục đích là xác minh SQL, schema, transaction hoặc đặc tính của PostgreSQL.
- Chạy **Kafka thật trong Testcontainers** nếu mục đích là xác minh việc gửi/nhận thông điệp, serialization hoặc consumer group.
- Dùng **WireMock/MockWebServer** cho HTTP của bên thứ ba để tạo phản hồi, độ trễ và lỗi một cách kiểm soát được; yêu cầu HTTP thực vẫn đi qua socket tới server giả lập.
- Chỉ gọi sandbox/service thật của đối tác ở một nhóm test riêng khi thực sự cần kiểm chứng tương thích với hệ thống đối tác; nhóm này thường chậm và dễ bị ảnh hưởng bởi mạng, dữ liệu, hạn mức hoặc lịch bảo trì.

Vì thế, “integration test” **không đồng nghĩa** với “mọi phụ thuộc đều chạy trên hạ tầng production”. Cần giữ phần tích hợp **đang được kiểm chứng** là thật, đồng thời kiểm soát những phần không thuộc mục tiêu.

## 4. Thang tăng trưởng: sáu mốc kiểm thử

| Mốc | Phạm vi đang chạy | Tình huống tối thiểu | Bằng chứng để chuyển mốc |
| --- | --- | --- | --- |
| **1. Repository ↔ DB** | JPA/JDBC + PostgreSQL | Lưu, truy vấn lại, vi phạm unique | Bản ghi đọc lại đúng; ràng buộc schema thực hoạt động |
| **2. Service ↔ DB** | Spring service + transaction + PostgreSQL | Ghi `orders` và `outbox_events`; cố tình gây lỗi | Cả hai bảng commit cùng nhau hoặc cùng rollback |
| **3. HTTP ↔ Service ↔ DB** | HTTP server + Spring context + PostgreSQL | `POST /orders`, JSON hợp lệ/không hợp lệ | Status/body đúng và trạng thái DB đúng |
| **4. Outbox ↔ Kafka ↔ Consumer** | Publisher, broker, listener, DB | Phát `order.created` và nhận/giải mã | Sự kiện đi đúng topic/key/schema; consumer thể hiện tác động mong đợi |
| **5. Consumer ↔ HTTP ngoài** | Consumer + HTTP client thật + HTTP stub | Tồn kho trả 200, 409, 503, timeout | Request đúng; phân loại lỗi, retry và idempotency đúng |
| **6. Toàn luồng** | HTTP, PostgreSQL, outbox, Kafka, consumer, HTTP stub | Một đơn thành công và một luồng lỗi | Trạng thái cuối cùng và các bất biến đúng qua toàn chuỗi |

Không nên nhảy thẳng tới mốc 6. Nếu test toàn luồng thất bại do một cột database bị sai tên, việc có sẵn test ở mốc 1 sẽ giúp khoanh vùng nhanh hơn rất nhiều.

### Mốc 1 — Một kết nối thực với database

**Mục tiêu:** chứng minh entity/repository và schema thực tương thích. Đây thường là bước nhỏ nhất có giá trị cao khi ứng dụng dựa vào SQL, JPA hoặc những đặc tính riêng của PostgreSQL.

Với JUnit 5, Spring Data JPA, Spring TestContext và Testcontainers, bộ khung có thể viết như sau:

```java
@Testcontainers
@DataJpaTest
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE
)
class OrderRepositoryIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry properties) {
        properties.add("spring.datasource.url", postgres::getJdbcUrl);
        properties.add("spring.datasource.username", postgres::getUsername);
        properties.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired
    OrderRepository orders;

    @Autowired
    EntityManager entityManager;

    @Test
    void saveAndReloadPreservesOrderState() {
        String key = "it-" + UUID.randomUUID();
        Order order = new Order(
            UUID.randomUUID(), key, "BOOK-1", 2,
            OrderStatus.PENDING_RESERVATION
        );

        orders.saveAndFlush(order);
        entityManager.clear(); // tránh chỉ đọc đối tượng từ persistence context

        Order reloaded = orders.findByExternalOrderId(key)
            .orElseThrow();

        assertThat(reloaded.getStatus())
            .isEqualTo(OrderStatus.PENDING_RESERVATION);
        assertThat(reloaded.getQuantity()).isEqualTo(2);
    }
}
```

Các tên `Order`, `OrderRepository`, constructor và column là ví dụ theo domain giả định; đoạn mã bỏ phần import. Cần có dependency tương ứng cho JUnit, Spring Data JPA, Spring Test, Testcontainers PostgreSQL và driver PostgreSQL. Cấu hình migration của ứng dụng (Flyway/Liquibase) nên được áp dụng cho database test; một schema tự tạo trong test khác production có thể che giấu lỗi migration.

`@DataJpaTest` tải **một phần** Spring context dành cho persistence và mặc định chạy mỗi test trong transaction được rollback khi test kết thúc. Điều này rất hữu ích cho repository test, nhưng **chưa chứng minh commit thực sự diễn ra**. `saveAndFlush()` chỉ đẩy lệnh SQL xuống database trong transaction hiện hành; `flush` không tương đương `commit`. Muốn xác minh hành vi sau commit, hãy viết test mốc 2/3 để transaction của ứng dụng thực sự hoàn tất rồi kiểm tra từ một truy vấn độc lập.

Ngoài happy path, hãy kiểm thử một ràng buộc quan trọng: hai đơn có cùng `externalOrderId` phải bị chặn bởi unique constraint (hoặc được xử lý idempotent theo hợp đồng). Test này giúp phát hiện khác biệt giữa validation ở Java và ràng buộc thật của database.

### Mốc 2 — Service và ranh giới transaction

**Mục tiêu:** chứng minh thao tác nghiệp vụ gồm nhiều lệnh ghi vẫn có tính nguyên tử. Ví dụ, `createOrder()` cần thêm một hàng vào `orders` và một hàng vào `outbox_events` trong cùng transaction.

Kiểm thử ít nhất hai đường đi:

1. **Thành công:** sau khi service trả về, truy vấn từ transaction mới thấy đúng một đơn và một outbox event tương ứng.
2. **Thất bại ở bước ghi outbox:** ép xảy ra ngoại lệ phù hợp chính sách rollback của Spring, rồi chứng minh không còn đơn “mồ côi”. Nếu đây là checked exception, hãy kiểm tra cấu hình `rollbackFor`; rollback mặc định của Spring chủ yếu áp dụng cho `RuntimeException` và `Error`.

Hình dung cấu trúc một bài test transaction:

```java
@Test
void outboxFailureRollsBackOrderCreation() {
    String key = "it-" + UUID.randomUUID();
    // Fixture: cấu hình điểm lỗi có kiểm soát ở bước insert outbox.

    assertThatThrownBy(() -> orderService.createOrder(
        new CreateOrderCommand(key, "BOOK-1", 2)
    )).isInstanceOf(OutboxWriteException.class);

    assertThat(countOrdersByExternalId(key)).isZero();
    assertThat(countOutboxByExternalId(key)).isZero();
}
```

Các helper `count...` và điểm gây lỗi phải do dự án triển khai. Ưu tiên một failure có ý nghĩa ở tầng persistence (ví dụ constraint thực) khi mục tiêu là transaction. Nếu inject lỗi bằng test double ở một collaborator, cần ghi rõ test chứng minh rollback của service khi collaborator ném exception, chứ chưa kiểm tra toàn bộ SQL của collaborator đó.

**Lưu ý quan trọng:** đừng mặc định gắn `@Transactional` lên mọi `@SpringBootTest`. Test có transaction bao ngoài có thể làm thay đổi thời điểm commit, che mất lỗi after-commit và khiến bạn tưởng service rollback đúng trong khi test framework mới là bên rollback.

### Mốc 3 — HTTP thật tới database thật

**Mục tiêu:** xác minh đường đi request qua HTTP server, JSON binding, validation, controller, service và database. Dùng `@SpringBootTest(webEnvironment = RANDOM_PORT)` để mở server trên cổng ngẫu nhiên; gọi qua một HTTP client thật. Đối với test chỉ tập trung API/database, cấu hình profile test phải cô lập các listener/publisher không thuộc phạm vi (nếu ứng dụng cung cấp công tắc cấu hình đó).

```java
@Testcontainers
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class CreateOrderApiIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry properties) {
        properties.add("spring.datasource.url", postgres::getJdbcUrl);
        properties.add("spring.datasource.username", postgres::getUsername);
        properties.add("spring.datasource.password", postgres::getPassword);
    }

    @LocalServerPort
    int port;

    @Autowired
    JdbcTemplate jdbc;

    @Test
    void postOrderPersistsOrderAndOutboxEvent() {
        String externalId = "it-" + UUID.randomUUID();
        RestClient client = RestClient.create("http://localhost:" + port);

        ResponseEntity<CreateOrderResponse> response = client.post()
            .uri("/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .body(Map.of(
                "externalOrderId", externalId,
                "sku", "BOOK-1",
                "quantity", 2
            ))
            .retrieve()
            .toEntity(CreateOrderResponse.class);

        assertThat(response.getStatusCode())
            .isEqualTo(HttpStatus.ACCEPTED);

        UUID orderId = Objects.requireNonNull(response.getBody()).orderId();

        Integer orderCount = jdbc.queryForObject(
            """
            SELECT count(*) FROM orders
            WHERE id = ? AND external_order_id = ?
              AND status = 'PENDING_RESERVATION'
            """,
            Integer.class, orderId, externalId
        );

        Integer eventCount = jdbc.queryForObject(
            """
            SELECT count(*) FROM outbox_events
            WHERE aggregate_id = ? AND event_type = 'order.created'
            """,
            Integer.class, orderId
        );

        assertThat(orderCount).isEqualTo(1);
        assertThat(eventCount).isEqualTo(1);
    }

    record CreateOrderResponse(UUID orderId) {}
}
```

Mẫu này giả định PostgreSQL dùng cột UUID, response có `orderId`, bảng outbox **giữ bản ghi** sau khi publish, và các class/domain tương ứng đã tồn tại. Đây là ví dụ tham chiếu cần điều chỉnh cho schema thực, không phải tệp test chạy được trên mọi dự án.

Điểm đáng chú ý: HTTP request được xử lý ở **thread/transaction riêng** với thread chạy JUnit. Gắn `@Transactional` lên test method sẽ **không tự rollback** những thay đổi mà server đã commit. Hãy dùng dữ liệu định danh riêng, cleanup rõ ràng hoặc database cô lập cho nhóm test.

Kiểm thử thêm request `quantity = 0`, thiếu `sku`, JSON sai định dạng và trùng `externalOrderId`. Mỗi trường hợp nên kiểm tra **cả HTTP contract** (ví dụ 400/409 theo đặc tả) **và tác động dữ liệu** (không sinh đơn/outbox ngoài ý muốn).

### Mốc 4 — Messaging: từ outbox đến Kafka và consumer

**Mục tiêu:** chứng minh thông điệp thực sự được serialize, gửi qua broker và xử lý bởi listener. Với Kafka, dùng một broker Testcontainers riêng cho tập test và đăng ký bootstrap server vào Spring context:

```java
// Đặt trong lớp test tích hợp có @Testcontainers.
@Container
static final KafkaContainer kafka =
    new KafkaContainer(
        DockerImageName.parse("confluentinc/cp-kafka:7.8.0")
    );

@DynamicPropertySource
static void kafkaProperties(DynamicPropertyRegistry properties) {
    properties.add(
        "spring.kafka.bootstrap-servers",
        kafka::getBootstrapServers
    );
}
```

API/lớp container Kafka phụ thuộc phiên bản Testcontainers; trên phiên bản mới có thể dùng `ConfluentKafkaContainer`. Cần đồng bộ dependency, package import và Docker image với bộ thư viện của dự án. Ngoài broker, tạo topic theo cấu hình test hoặc cơ chế quản lý topic của ứng dụng, tránh phụ thuộc topic có sẵn trên máy lập trình.

Nên tách **producer test** và **consumer test** trước khi nối cả hai:

- **Producer test:** tạo một outbox event đã commit, kích hoạt publisher, rồi dùng consumer chuyên dụng của test đọc đúng topic và xác nhận `eventId`, `orderId`, schema/version, Kafka key. Nếu dùng consumer nhóm mới, đặt `group.id` riêng và xác định rõ `auto.offset.reset`; đăng ký consumer/assignment trước thời điểm publish để tránh mất quan sát.
- **Consumer test:** publish một sự kiện hợp lệ trực tiếp vào broker, đợi consumer cập nhật trạng thái nghiệp vụ mong đợi; sau đó thử payload lỗi, sự kiện trùng và sự kiện không tương thích. Đừng chỉ kiểm tra method listener có được gọi hay không.

Trong hệ thống bất đồng bộ, không dùng `Thread.sleep(2000)` rồi hy vọng broker đã xử lý xong. Hãy chờ **điều kiện kết quả**, ví dụ với Awaitility:

```java
await()
    .atMost(Duration.ofSeconds(15))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() ->
        assertThat(loadOrderStatus(orderId))
            .isEqualTo(OrderStatus.CONFIRMED)
    );
```

Timeout là **giới hạn chờ**, không phải cam kết hệ thống phải mất chừng đó thời gian. Bắt đầu bằng ngưỡng phù hợp môi trường CI, ghi nhận độ trễ thực tế và chỉ tăng ngưỡng khi có bằng chứng. Nếu hết hạn, log `orderId`, `eventId`, topic, offset (nếu có), trạng thái outbox và trạng thái đơn để chẩn đoán.

**Đừng nhầm “đã publish” với “đã xử lý nghiệp vụ”.** Kafka producer nhận ACK không chứng minh consumer đã cập nhật DB; consumer đã nhận message cũng không chứng minh đã gọi tồn kho thành công. Bằng chứng cuối cùng phải phù hợp mục tiêu của từng test.

### Mốc 5 — Gọi phụ thuộc HTTP bên ngoài

**Mục tiêu:** chạy HTTP client của ứng dụng thật nhưng điều khiển phản hồi của dịch vụ tồn kho bằng HTTP stub server như WireMock. Test phải xác minh request thực tế gửi đến stub:

```java
// Ví dụ minh họa khi đã khởi tạo WireMockServer trên cổng ngẫu nhiên.
inventoryStub.stubFor(post(urlEqualTo("/reservations"))
    .withHeader("Idempotency-Key", matching(".+"))
    .willReturn(okJson("""
        {"reservationId":"r-123","status":"RESERVED"}
        """)));

// Kích hoạt xử lý order.created qua đường thực tế đã cấu hình.
await()
    .atMost(Duration.ofSeconds(15))
    .untilAsserted(() -> {
        assertThat(loadOrderStatus(orderId))
            .isEqualTo(OrderStatus.CONFIRMED);

        assertThat(inventoryStub.findAll(
            postRequestedFor(urlEqualTo("/reservations"))
                .withHeader(
                    "Idempotency-Key",
                    equalTo(orderId.toString())
                )
        )).isNotEmpty();
    });
```

Địa chỉ base URL của HTTP client phải trỏ tới `inventoryStub.baseUrl()` thông qua property của Spring test, thay vì URL staging/production. Chỉ stub **phía server**; client, JSON encoder, timeout và error handler của ứng dụng vẫn chạy thật.

Xây dựng bảng đáp ứng đầu vào–đầu ra trước khi viết assertions:

| Phản hồi từ tồn kho | Hành vi mong đợi | Điều cần chứng minh |
| --- | --- | --- |
| 200 + body hợp lệ | Chuyển `CONFIRMED` | HTTP body được parse và trạng thái được lưu |
| 409 hết hàng (theo hợp đồng) | Chuyển `REJECTED` | Không retry vô hạn một lỗi nghiệp vụ xác định |
| 503 tạm thời | Retry/backoff theo chính sách | Không đánh dấu thành công sớm; có thể hoàn tất khi server hồi phục |
| Timeout hoặc mất kết nối | Retry hoặc đưa vào trạng thái có thể phục hồi | Không làm mất sự kiện; có observability cho lần thử |
| 200 + JSON sai schema | Xử lý lỗi parse có kiểm soát | Không ghi trạng thái thành công khi chưa hiểu phản hồi |
| Cùng sự kiện phát lại | Không giữ hàng hai lần về mặt nghiệp vụ | Idempotency key ổn định và hiệu ứng bên ngoài được chống trùng |

Không mặc định “gọi HTTP đúng một lần”. Khi delivery có thể là **at-least-once**, một consumer có thể retry sau khi bên ngoài đã xử lý nhưng trước khi commit trạng thái nội bộ. Phải tách **số request đã gửi** khỏi **số lần hiệu ứng nghiệp vụ được tạo**. Muốn khẳng định “giữ hàng đúng một lần”, cần hợp đồng idempotency thật từ dịch vụ tồn kho hoặc một stub có logic mô phỏng idempotency và kiểm chứng bản ghi hiệu ứng.

### Mốc 6 — Nối toàn bộ luồng với bằng chứng end-to-end trong phạm vi tích hợp

Ở mốc này, bắt đầu từ HTTP request và quan sát kết quả sau khi đã đi qua outbox, Kafka, consumer và HTTP stub. Cấu hình chạy gồm:

- Spring Boot với server cổng ngẫu nhiên và các bean production cần thiết.
- PostgreSQL Testcontainers, schema migration thật và dữ liệu khởi tạo có kiểm soát.
- Kafka Testcontainers và topic test.
- WireMock/MockWebServer làm dịch vụ tồn kho, với phản hồi xác định.
- JUnit 5 + Awaitility để phát lệnh, chờ trạng thái và kiểm tra bất biến.

**Kịch bản tích hợp thành công có cấu trúc Arrange–Act–Assert:**

```text
Arrange
  - Sinh externalOrderId duy nhất cho lần chạy test.
  - Stub POST /reservations trả RESERVED.
  - Đảm bảo broker, topic, DB và publisher/consumer đã sẵn sàng.

Act
  - POST /orders qua HTTP; nhận 202 và orderId.

Assert sớm (đồng bộ)
  - Response hợp đồng đúng.
  - orders và outbox_events có bản ghi tương ứng sau commit.

Assert cuối (bất đồng bộ, dùng polling có timeout)
  - Kafka event đã được consumer xử lý (thể hiện qua trạng thái).
  - HTTP stub thấy request đúng orderId và Idempotency-Key.
  - orders.status = CONFIRMED.
  - Không có hai hiệu ứng giữ hàng cho cùng idempotency key.
```

Trong test này, không nhất thiết phải đọc độc lập mọi message Kafka nếu trạng thái và dấu vết HTTP đã chứng minh consumer xử lý. Việc kiểm tra chi tiết topic, key và payload nên nằm ở producer/consumer test mốc 4; lặp lại mọi assertion trong test toàn luồng sẽ làm test khó duy trì.

**Kịch bản lỗi tiêu biểu:** stub trả 503 trong hai lần đầu, sau đó 200. Kiểm tra đơn không biến thành `CONFIRMED` trước khi nhận phản hồi hợp lệ; sau retry, trạng thái tiến tới `CONFIRMED`; outbox/sự kiện không bị mất và không có hiệu ứng giữ hàng trùng. Chính sách retry là một phần của hợp đồng ứng dụng nên test phải phù hợp cấu hình thật, kể cả giới hạn số lần thử hoặc chuyển sang dead-letter topic.

**Lỗi vĩnh viễn:** stub trả 409 hết hàng. Kiểm tra đơn `REJECTED` và không retry vô hạn. Nếu hệ thống thiết kế cơ chế bù trừ thay vì cập nhật trạng thái trực tiếp, hãy kiểm tra các sự kiện bù trừ tương ứng. Không áp đặt một state machine khác với thiết kế thật.

## 5. Tổ chức mã kiểm thử để không bị trùng cấu hình

Một cấu trúc dễ bảo trì có thể là:

```text
src/test/java/.../
  repository/OrderRepositoryIT.java
  service/OrderServiceTransactionIT.java
  api/CreateOrderApiIT.java
  messaging/OutboxPublisherIT.java
  messaging/ReservationConsumerIT.java
  flow/CreateOrderFlowIT.java
  support/
    IntegrationInfrastructure.java
    OrderFixtures.java
    DatabaseAssertions.java
```

`IntegrationInfrastructure` chịu trách nhiệm khởi chạy/cung cấp địa chỉ database, broker và stub theo cơ chế dự án chọn (ví dụ `@DynamicPropertySource`, `@ServiceConnection` khi phiên bản Spring Boot hỗ trợ). `OrderFixtures` chỉ tạo dữ liệu đúng hợp đồng, không giấu quá nhiều hành vi nghiệp vụ trong helper. `DatabaseAssertions` hỗ trợ truy vấn trạng thái sau commit.

**Không phải test nào cũng cần cùng một Spring context.** Repository test dùng slice như `@DataJpaTest`; API/full flow dùng `@SpringBootTest`. Spring TestContext có cơ chế cache context giữa các lớp có cấu hình tương đương, nên hạn chế thay đổi property hoặc annotation tùy tiện làm mất khả năng tái sử dụng. Chỉ dùng `@DirtiesContext` khi test thật sự để lại trạng thái Spring context không thể khôi phục, vì đánh dấu bẩn làm khởi tạo lại context và tăng thời gian CI.

Với `@ServiceConnection` và Testcontainers, Spring Boot có thể tự gắn thông tin kết nối của một số container được hỗ trợ. Nếu dùng `@DynamicPropertySource`, phải đăng ký **đủ** những property cần thiết; không phối hợp hai cách một cách mơ hồ. Chọn một quy ước thống nhất cho codebase.

## 6. Fixture, transaction và cô lập dữ liệu: điều kiện để test ổn định

### Thiết kế fixture theo hợp đồng

Fixture tốt phải ngắn, có chủ đích và dễ hiểu. Ví dụ:

```java
String externalId = "it-order-" + UUID.randomUUID();
String eventId = UUID.randomUUID().toString();
CreateOrderRequest request =
    new CreateOrderRequest(externalId, "BOOK-1", 2);
```

- Sử dụng ID duy nhất để tránh test A va vào dữ liệu test B; giữ ID trong log khi xảy ra lỗi.
- Tạo vừa đủ dữ liệu cho ca kiểm thử: nếu test retry, đừng khởi tạo thêm nhiều đơn không liên quan.
- Cố định `Clock` bằng dependency injection khi cần kiểm tra expiration/backoff hoặc timestamp; tránh assertion phụ thuộc thời gian thực với độ chính xác mili-giây.
- Seed reference data bằng migration hoặc builder/fixture có tên rõ ràng; không lấy dữ liệu tình cờ còn lại sau test khác.
- Nếu dùng UUID hay dữ liệu ngẫu nhiên, log seed/ID cần thiết để tái hiện; không để randomness quyết định đường đi nghiệp vụ.

### Chọn cách dọn dữ liệu phù hợp tầng test

| Loại test | Cách cô lập thường phù hợp | Điểm cần chú ý |
| --- | --- | --- |
| Repository slice | Transaction rollback mặc định | Chỉ áp dụng cho công việc trong transaction của test |
| Service transaction | Giao dịch do service sở hữu; rollback/cleanup có kiểm soát | Không để transaction test bao ngoài che commit |
| HTTP qua cổng thật | ID riêng + cleanup hoặc DB riêng cho suite | Request chạy ở thread/transaction khác |
| Kafka consumer | Topic/group và ID sự kiện riêng; kiểm tra kết quả với ID riêng | Không giả định offset/topic trống nếu dùng chung broker |
| Toàn luồng | DB/broker riêng cho suite hoặc job; isolation theo business key | Phải xử lý tác vụ nền chưa hoàn tất trước khi cleanup |

Không tùy tiện `TRUNCATE` bảng dùng chung khi các test đang chạy song song. `TRUNCATE ... CASCADE` đặc biệt nguy hiểm nếu xóa dữ liệu fixture của test khác. Các lựa chọn an toàn hơn gồm database/schema độc lập theo suite, tắt parallelism cho nhóm dùng chung trạng thái, cleanup có điều kiện theo khóa bài test hoặc thiết kế môi trường throwaway.

**Ranh giới transaction thường bị hiểu sai:**

- `@Transactional` trên test repository giúp rollback dữ liệu được tạo trong chính test transaction.
- `@Transactional` trên service đảm bảo các repository call tham gia transaction phù hợp nếu được gọi qua Spring proxy và không gặp cấu hình propagation bất ngờ.
- Request HTTP thực hoặc Kafka listener chạy ở thread riêng và không thừa hưởng transaction của JUnit test method.
- Khi kiểm chứng commit, nên truy vấn bằng kết nối/transaction độc lập sau khi thao tác chính hoàn tất. `flush` chưa đủ.

### Kiểm tra khả năng chạy lặp và chạy song song

Một bài test “xanh” một lần chưa đủ. Chạy lại nhiều lần trong cùng một JVM và trên runner sạch giúp phát hiện phụ thuộc thứ tự, timestamp và offset. Với test bất đồng bộ, chú ý race condition giữa việc tạo fixture, consumer startup và cleanup; đảm bảo có tín hiệu readiness rõ ràng. Parallelism chỉ nên bật khi shared state đã được cô lập thực sự.

## 7. Thiết kế assertions theo tầng, không dựa vào độ trễ may rủi

Phân biệt ba nhóm assertion:

1. **Đồng bộ:** ngay sau HTTP response hoặc service call, kiểm tra status, body, lỗi validation và dữ liệu đã commit.
2. **Bất đồng bộ:** dùng polling cho đến khi có kết quả nghiệp vụ (`CONFIRMED`, `REJECTED`), hoặc có dấu vết HTTP/event chứng minh đã xử lý.
3. **Bất biến:** không có hai đơn cùng `externalOrderId`, không có đơn không có outbox khi tạo thành công, không có hai lần giữ hàng về mặt nghiệp vụ cho một idempotency key.

Tránh các assertion yếu:

```java
// Yếu: không kiểm chứng kết quả tích hợp
verify(orderRepository).save(any());

// Yếu: chờ cố định 5 giây không chứng minh điều kiện đã đạt
Thread.sleep(5000);

// Mạnh hơn: kiểm tra trạng thái cuối cùng qua DB thật
await().atMost(Duration.ofSeconds(15))
    .untilAsserted(() ->
        assertThat(findStatusByOrderId(orderId))
            .isEqualTo(OrderStatus.CONFIRMED));
```

Thử nghiệm “không xảy ra sự kiện” cần cẩn thận hơn: nếu yêu cầu là “sau 409 không retry”, phải có **cửa sổ quan sát** được quy định từ retry policy, hoặc kiểm tra trạng thái terminal không còn lịch retry. Việc quan sát không thấy request trong vài mili-giây không chứng minh rằng nó sẽ không xuất hiện sau đó.

Với duplicate/replay, nên kiểm tra cả trạng thái DB lẫn effect ledger hoặc API stub có mô hình idempotency. Với thứ tự sự kiện, tránh khẳng định Kafka đảm bảo thứ tự toàn cục; thứ tự thường chỉ có ý nghĩa **trong cùng partition**, tùy key và cấu hình producer/consumer.

## 8. Ma trận trường hợp kiểm thử nên có

| Nhóm | Dữ liệu/kích hoạt | Kỳ vọng cốt lõi |
| --- | --- | --- |
| Happy path | Đơn hợp lệ, tồn kho đủ | HTTP 202, có outbox, cuối cùng `CONFIRMED` |
| Validation | `quantity <= 0`, thiếu `sku` | HTTP lỗi hợp đồng; không ghi bản ghi ngoài ý muốn |
| Unique/idempotency API | Gửi lại cùng `externalOrderId` | Kết quả theo đặc tả; không tạo hai đơn nghiệp vụ |
| Atomic transaction | Ghi outbox thất bại | Đơn và outbox cùng rollback |
| Schema/serialization | Sai field/phiên bản event | Reject/quarantine/DLQ theo hợp đồng; không ghi sai dữ liệu |
| Kafka redelivery | Phát lại cùng `eventId` | Không tạo hiệu ứng giữ hàng trùng |
| HTTP lỗi nghiệp vụ | Tồn kho trả 409 | Chuyển `REJECTED`, không retry vô hạn |
| HTTP lỗi tạm thời | 503 rồi 200 | Retry có giới hạn, cuối cùng `CONFIRMED` |
| Crash giữa chừng | Đã gọi HTTP, chưa ghi trạng thái | Replay an toàn nhờ idempotency |
| Concurrency | Hai request cùng business key | Unique constraint/locking/idempotency giữ đúng bất biến |
| Khởi động chậm | Broker hoặc stub chưa ready | Test chờ readiness, không thất bại ngẫu nhiên |

Không cần dồn tất cả ca vào một class `CreateOrderFlowIT`. Các ca lỗi riêng của HTTP adapter nằm tốt hơn ở mốc 5; các ca schema/topic thuộc mốc 4; chỉ giữ một số hành trình có ý nghĩa nghiệp vụ ở mốc 6.

## 9. Tích hợp vào CI: nhanh, tái hiện được và dễ chẩn đoán

Một pipeline phù hợp thường có các lớp sau:

```mermaid
flowchart TD
    A[Build và unit tests] --> B[Repository và transaction IT]
    B --> C[API + DB / messaging + broker IT]
    C --> D[Luồng tích hợp nhiều thành phần]
    D --> E[Đóng gói / phát hành khi mọi gate PASS]
```

**Điều kiện môi trường:** runner phải cho phép Testcontainers truy cập một Docker-compatible container runtime; có khả năng kéo các image được khóa phiên bản, đủ CPU/RAM/disk, và không dùng cổng cố định có thể xung đột. Không yêu cầu người chạy test cài PostgreSQL/Kafka riêng trên máy. Khi khả thi, giữ image cache để rút ngắn thời gian khởi động.

**Cách nhóm bài test:** đặt tên lớp `*IT` hoặc gắn JUnit tag `integration` theo quy ước build. Với Maven, có thể cấu hình Failsafe chạy trong pha `integration-test`/`verify`; với Gradle, tạo task/source set `integrationTest`. Chỉ ghi lệnh như `./mvnw verify` hoặc `./gradlew integrationTest` vào tài liệu dự án khi plugin/task tương ứng đã cấu hình; bản thân JUnit không tự tạo task ấy.

**Quan sát khi fail:** lưu test report, log ứng dụng, log container/broker, trạng thái outbox, HTTP request journal từ WireMock và correlation ID. Hạn chế log dữ liệu nhạy cảm. Khi test timeout, thông báo lỗi có ít nhất: test case, business key, trạng thái hiện thời, điều kiện chờ và thời gian đã chờ.

**Giảm flaky test theo nguyên nhân, không theo may rủi:**

| Triệu chứng | Nguyên nhân thường gặp | Cách khắc phục |
| --- | --- | --- |
| Chạy riêng xanh, chạy chung đỏ | Dữ liệu dùng chung, consumer group/offset chung | ID/topic/group riêng hoặc cô lập suite |
| Fail khi CI tải cao | Cổng cứng, startup race, timeout không thực tế | Random port, readiness check, Awaitility |
| Đôi lúc không đọc được message | Consumer subscribe sau khi event gửi; offset reset không phù hợp | Thiết lập assignment/subscription và offset rõ ràng |
| Test xanh dù DB chưa commit | Test đang đọc trong cùng transaction/persistence context | Truy vấn từ transaction độc lập sau commit |
| Test chậm bất thường | Spring context liên tục bị tạo lại; mỗi method khởi động container | Dùng context/container có vòng đời hợp lý |
| Fail sau khi retry | Thiếu idempotency; test đếm số request thay vì hiệu ứng | Dùng business key, effect ledger và assertion theo hợp đồng |

Nếu buộc phải retry một **test** do lỗi hạ tầng nhất thời, cần ghi nhận tỷ lệ lần chạy đầu thất bại và sửa nguyên nhân. Retry toàn bộ test suite không phải cách thay thế cho isolation và synchronization.

## 10. Kế hoạch thực hành theo phiên

Một lộ trình học có thể triển khai theo sáu phiên, mỗi phiên chỉ mở rộng một ranh giới:

| Phiên | Bài thực hành chính | Sản phẩm cần có |
| --- | --- | --- |
| 1 | Chạy PostgreSQL Testcontainers; test repository và unique constraint | `OrderRepositoryIT` xanh, chạy lại được |
| 2 | Tạo order + outbox trong cùng transaction; kiểm thử rollback | `OrderServiceTransactionIT` chứng minh tính nguyên tử |
| 3 | Mở HTTP server `RANDOM_PORT`; kiểm tra request/response và DB | `CreateOrderApiIT` với happy/invalid case |
| 4 | Thêm Kafka; kiểm tra producer, event schema và consumer | Hai test mốc 4 với broker thật |
| 5 | Thêm HTTP stub; xử lý 200/409/503/timeout và idempotency | `ReservationConsumerIT` có failure cases |
| 6 | Chạy luồng đầy đủ; thêm báo cáo CI và log chẩn đoán | `CreateOrderFlowIT` ổn định trên runner sạch |

Ở mỗi phiên, đặt câu hỏi: “**Nếu test này xanh, ta biết chắc điều gì đã được kiểm chứng?**” Nếu câu trả lời chỉ là “không ném exception”, assertion còn quá yếu. Nếu thất bại không giúp chỉ ra ranh giới lỗi, có thể test đã ôm quá nhiều thành phần.

### Bài tập tự kiểm tra

1. Vì sao `saveAndFlush()` trong `@DataJpaTest` chưa đủ để chứng minh transaction được commit?
2. Nếu HTTP test đã trả 202 và có đơn trong DB, vì sao vẫn cần một test Kafka riêng?
3. Khi consumer đã gọi API tồn kho thành công nhưng crash trước khi lưu trạng thái, những điều kiện nào giúp replay an toàn?
4. Vì sao `Thread.sleep()` làm bộ test dễ flaky hơn việc chờ `orders.status = CONFIRMED`?
5. Đâu là điểm khác biệt giữa “WireMock được gọi đúng hai lần” và “giữ hàng đúng một lần”?
6. Nếu test pass trên laptop nhưng fail khi chạy song song trong CI, hãy liệt kê ba nguồn shared state cần kiểm tra trước.

**Tiêu chí hoàn thành bài:** người học xây dựng được một chuỗi test từ service–database tới luồng HTTP–database–messaging–HTTP, mỗi mốc có assertion phù hợp ranh giới; biết khi nào sử dụng Testcontainers, Spring TestContext và HTTP stub; kiểm chứng transaction/commit, retry, idempotency; và giải thích được cách fixture, isolation, polling cùng log giúp tập test ổn định trong CI.
