# Chia bộ test nhanh và bộ test cần hạ tầng đầy đủ

## 1. Vấn đề cần giải quyết

Trong module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, mục tiêu của kiểm thử tích hợp là xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài. JUnit, Spring TestContext, Testcontainers, fixture và cơ chế cô lập dữ liệu giúp chúng ta thực hiện điều đó, nhưng không phải ca kiểm thử nào cũng cần khởi động toàn bộ ứng dụng và nhiều dịch vụ phụ trợ.

Giả sử một ứng dụng đặt hàng có các bước:

~~~mermaid
flowchart LR
    C[HTTP client] --> A[Orders API]
    A --> S[Order service]
    S --> DB[(PostgreSQL)]
    S --> O[(Outbox)]
    O --> P[Outbox publisher]
    P --> K[(Kafka)]
    K --> W[Payment consumer]
    W --> DB
    S --> H[HTTP client]
    H --> EXT[Delivery provider]
~~~

Mỗi lần sửa một điều kiện validation, nếu phải đợi PostgreSQL, Kafka, Redis và nhiều container khác khởi động mới nhận được kết quả test, vòng phản hồi của lập trình viên trở nên chậm. Ngược lại, nếu mọi bài test đều dùng mock, một lỗi migration, transaction, Kafka serialization hoặc cấu hình HTTP client có thể chỉ xuất hiện ở staging.

Vì vậy, cần chia **bộ test chạy nhanh** và **bộ test cần hạ tầng đầy đủ** theo *ranh giới tích hợp và rủi ro*, rồi gắn chúng vào các mốc thực thi phù hợp trong CI.

Sau bài học, bạn có thể:

- Giải thích khi nào một bài kiểm thử được xếp vào nhóm nhanh hoặc nhóm cần hạ tầng.
- Xác định tương tác nào cần phụ thuộc thật, tương tác nào có thể dùng stub/fake mà vẫn kiểm tra đúng mục tiêu.
- Tổ chức JUnit 5 tags, Spring TestContext, Testcontainers và lệnh chạy Gradle cho hai nhóm.
- Thiết kế fixture, transaction và cô lập dữ liệu để hai nhóm ổn định khi chạy song song.
- Chọn chính sách CI cân bằng tốc độ, mức tin cậy và khả năng chẩn đoán lỗi.

## 2. Hiểu đúng hai nhóm kiểm thử

Việc “nhanh” hay “cần hạ tầng đầy đủ” là một **quyết định tổ chức thực thi**, không phải nhãn tuyệt đối về chất lượng kiểm thử.

| Khía cạnh | Bộ test nhanh (*fast lane*) | Bộ test cần hạ tầng (*infra lane*) |
| --- | --- | --- |
| Câu hỏi trọng tâm | Phần hành vi hoặc seam hẹp có hoạt động đúng không? | Các thành phần thật có phối hợp đúng trong môi trường gần thực tế không? |
| Điểm bắt đầu thường gặp | Public service method, Spring MVC slice, HTTP client với stub | API của ứng dụng, producer/consumer, job hoặc service với DB/broker thật |
| Spring context | Có thể không cần context hoặc chỉ load test slice | Thường load nhiều bean hoặc toàn bộ application context |
| Phụ thuộc | In-process fake/mock hoặc HTTP stub có kiểm soát; đôi khi một phụ thuộc nhẹ | PostgreSQL/Kafka/Redis/message broker thật bằng Testcontainers hoặc môi trường test tương đương |
| Lỗi thường phát hiện | Mapping, validation, service orchestration, request/response contract ở phạm vi test | SQL/migration, transaction, routing broker, serializer, cấu hình tích hợp, eventual consistency |
| Chi phí | Startup thấp, chạy thường xuyên | Startup và tài nguyên cao hơn; cần quản lý container, state và timeout |
| Khi chạy | Mỗi lần sửa code, pre-commit hoặc bước đầu của PR | PR khi thay đổi liên quan, bộ kiểm thử bắt buộc trước merge, chạy đầy đủ theo lịch tùy mức rủi ro |
| Giới hạn | Không chứng minh một phụ thuộc thật đang tích hợp đúng nếu phụ thuộc đó bị thay thế | Không tự động chứng minh mọi dịch vụ production hoặc E2E xuyên toàn hệ thống |

**Không đồng nhất nhóm test với unit test và integration test.** Một `@WebMvcTest` chạy rất nhanh nhưng vẫn tích hợp Spring MVC, routing, validation và serialization; nó không kiểm tra database nếu service bị mock. Ngược lại, một test Spring Data JPA với PostgreSQL thật có thể chạy khá nhanh sau khi container đã sẵn sàng, nhưng vẫn thuộc nhóm cần hạ tầng vì tính đúng đắn phụ thuộc PostgreSQL thực.

Các cách gọi “fast”, “infra”, “component”, “contract” hoặc “integration” là quy ước nhóm; khi đặt tag cần ghi rõ hệ thống nào thật, hệ thống nào được thay thế và bài test chứng minh điều gì.

## 3. Chọn nhóm theo rủi ro tích hợp

### 3.1. Bắt đầu từ hành vi, không bắt đầu từ công cụ

Trước khi chọn `@SpringBootTest` hay `@WebMvcTest`, hãy điền ba câu:

1. **Tương tác nào có nguy cơ lỗi?** Ví dụ HTTP JSON binding, SQL PostgreSQL, transaction, Kafka serializer, gọi REST đối tác.
2. **Ranh giới nào phải chạy thật để phát hiện lỗi đó?** Ví dụ dùng PostgreSQL thay vì H2 nếu rủi ro nằm ở SQL dialect hoặc constraint.
3. **Điểm quan sát nào chứng minh kết quả?** Ví dụ HTTP response, trạng thái DB đã commit, message broker nhận được hoặc state sau consumer xử lý.

Nếu lỗi liên quan trực tiếp đến một thành phần bên ngoài, test tương ứng phải kết nối tới thành phần đủ thật. Không cần chạy các thành phần không liên quan chỉ để tăng cảm giác “integration”.

### 3.2. Ma trận quyết định

| Rủi ro hoặc yêu cầu | Nhóm đề xuất | Điểm bắt đầu | Điểm quan sát và phụ thuộc |
| --- | --- | --- | --- |
| Kiểm tra `@Valid`, JSON mapping, status HTTP | Nhanh | `MockMvc` qua `@WebMvcTest` | HTTP status/body; service được mock theo ranh giới |
| Logic phân nhánh hoặc mapping DTO ở application service | Nhanh | Gọi public service | Output và tương tác với fake/stub, không kết luận về DB thật |
| HTTP client gửi đúng header, path và payload | Nhanh hoặc hạ tầng tùy cấu hình | Gọi client/service thật | Stub HTTP như WireMock nhận request; không cần gọi Internet |
| Mapping JPA, transaction isolation, PostgreSQL constraint | Hạ tầng | Repository/service | PostgreSQL Testcontainers, DB state sau commit |
| Flyway/Liquibase và schema khi khởi động | Hạ tầng | Khởi động Spring context | Migration chạy được trên database thật, truy vấn schema/data hợp lệ |
| Ghi order và outbox phải nguyên tử | Hạ tầng | API/service | Cả hai bảng cùng commit hoặc cùng rollback trên PostgreSQL |
| Kafka producer serializer và topic routing | Hạ tầng | Gọi producer/service | Test consumer đọc đúng record trong broker |
| Kafka consumer xử lý event và ghi DB | Hạ tầng | Publish event vào broker | Dữ liệu sau xử lý, quan sát bằng polling có timeout |
| Redis TTL, serialization, cache invalidation | Hạ tầng | API/service | Redis thật và hành vi cache theo thời gian/khóa |
| Xử lý phản hồi 429/500 từ đối tác | Nhanh nếu chỉ cần client behavior | Gọi HTTP client/service | WireMock trả mã lỗi, assert retry/fallback hoặc result |
| Tương thích hợp đồng với phiên bản thật của đối tác | Kiểm thử contract/đối tác riêng | Hợp đồng provider hoặc sandbox | Xác minh contract tại bên cung cấp; không suy diễn từ stub nội bộ |

Bảng chỉ nêu vị trí mặc định để khởi đầu. Ví dụ HTTP client có thể thuộc infra lane nếu cần kiểm tra TLS, proxy, service discovery hoặc cấu hình mạng thực. Ngược lại, không nhất thiết phải start Kafka để kiểm tra riêng hàm chuyển đổi một DTO sang event.

### 3.3. Sơ đồ ra quyết định

~~~mermaid
flowchart TD
    A[Chọn một hành vi và rủi ro] --> B{Lỗi có phụ thuộc vào DB, broker,\ncache hoặc hạ tầng thật?}
    B -- Có --> I[Infra lane: chạy thành phần cần thiết bằng\nTestcontainers hoặc test environment]
    B -- Không --> C{Spring routing, validation,\nserialization có là mục tiêu?}
    C -- Có --> S[Fast lane: Spring test slice]
    C -- Không --> F[Fast lane: unit/component test\nvới fake hoặc stub]
    I --> O[Assert kết quả ở ranh giới thật]
    S --> O2[Assert hợp đồng ở slice được test]
    F --> O3[Assert hành vi của component]
~~~

Một endpoint có thể có **nhiều bài test bổ sung cho nhau**: một bài nhanh cho validation, một bài infra cho transaction và một bài infra cho message routing. Không cần biến chúng thành một bài khổng lồ.

## 4. Xây fast lane có ích thật sự

### 4.1. Các dạng bài test thường dùng

- **JUnit không Spring context:** kiểm tra luật nghiệp vụ và orchestration thuần Java với fake/stub. Đây thường là unit/component test hỗ trợ chiến lược kiểm thử tích hợp.
- **Spring MVC slice:** `@WebMvcTest` khởi tạo MVC infrastructure liên quan, kiểm tra HTTP mapping, DTO validation và JSON conversion; service có thể được mock.
- **Data test slice:** `@DataJpaTest` kiểm tra repository/JPA. Nếu cần PostgreSQL thật thì **dù là slice** vẫn xếp vào infra lane.
- **HTTP client test với stub:** HTTP client thật thực hiện request đến WireMock; kết quả phản hồi được chủ động mô phỏng. Có thể chạy nhanh khi không cần các container lớn.
- **Kiểm tra serialization đơn lẻ:** kiểm tra object mapper/serializer và schema trên dữ liệu mẫu; không thay thế bài test broker integration.

### 4.2. Ví dụ Spring MVC slice chạy nhanh

Giả sử endpoint `POST /api/orders` nhận DTO có `@NotBlank` trên `sku`, controller dùng `@Valid` và gọi `OrderApplicationService` nếu request hợp lệ. Ta muốn chứng minh MVC trả `400 Bad Request` cho request thiếu `sku` mà không khởi động database.

~~~java
import static org.mockito.Mockito.verifyNoInteractions;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.Tag;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.http.MediaType;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(OrderController.class)
@Tag("fast")
class OrderControllerMvcTest {

    @Autowired
    MockMvc mockMvc;

    @MockitoBean
    OrderApplicationService orderApplicationService;

    @Test
    void missingSkuIsRejectedBeforeCallingService() throws Exception {
        mockMvc.perform(post("/api/orders")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {
                                  "clientOrderId": "request-001",
                                  "quantity": 2
                                }
                                """))
                .andExpect(status().isBadRequest());

        verifyNoInteractions(orderApplicationService);
    }
}
~~~

**Giả định của ví dụ:** ứng dụng đã có `OrderController` và `OrderApplicationService`; DTO áp dụng Bean Validation; test context có cấu hình MVC phù hợp. `@MockitoBean` thuộc Spring Framework 6.2+ (thường đi cùng Spring Boot 3.4+); dự án dùng bản cũ phải chọn cơ chế mock bean tương ứng. Nếu ứng dụng bật Spring Security/CSRF, cần cấu hình authentication và CSRF cho request trước khi đánh giá kết quả validation.

Bài test này phát hiện lỗi liên quan MVC binding/validation và việc từ chối request không hợp lệ. Nó **không** chứng minh database, transaction, HTTP server socket hoặc service lưu đơn thành công. Nhiệm vụ đó thuộc bài khác.

### 4.3. Tiêu chí fast lane

Một test nên thuộc fast lane khi:

- Không cần dịch vụ ngoài process có vòng đời tốn kém, hoặc chỉ dùng stub nhỏ có thể khởi tạo nhanh.
- Không cần mạng Internet, credentials đối tác hoặc Docker để chạy.
- Không phụ thuộc vào đồng hồ thật, thứ tự test khác hay dữ liệu chung.
- Chạy lại trong bất kỳ thứ tự nào vẫn cho cùng kết quả.
- Assert một hành vi/hợp đồng cụ thể, báo lỗi đủ rõ để sửa nhanh.

Không ép bài test có phụ thuộc PostgreSQL/Kafka thật thành fast lane chỉ vì nó chạy 300 ms trên máy đã có container. Cách phân nhóm phải rõ ràng và duy trì được trên CI sạch.

## 5. Xây infra lane để kiểm tra đường đi thực

### 5.1. Lựa chọn hạ tầng theo đúng seam

`Testcontainers` cho phép chạy PostgreSQL, Kafka, Redis và phụ thuộc khác trong container. Spring TestContext dùng cấu hình runtime để app kết nối đến container. Ưu điểm là kiểm tra với engine thực, phiên bản cụ thể và cấu hình gần thực tế hơn mock.

Tuy nhiên, **infra lane không có nghĩa là khởi chạy mọi hạ tầng của hệ thống cho từng test**. Ví dụ:

- Bài test `service → PostgreSQL` chỉ cần Spring beans liên quan và PostgreSQL.
- Bài test `API → service → PostgreSQL + outbox` cần application context và PostgreSQL; không cần Kafka nếu chưa kiểm tra publisher.
- Bài test `Kafka producer → broker → consumer → PostgreSQL` cần cả Kafka và PostgreSQL.
- Bài test kết nối HTTP đối tác thường dùng WireMock, trừ khi chủ đích kiểm tra kết nối đến sandbox/provider thật.

Cách chia theo seam vừa tăng khả năng định vị lỗi, vừa giảm thời gian và tài nguyên.

### 5.2. Ví dụ: kiểm thử API và PostgreSQL thật

Giả sử ứng dụng cung cấp `POST /api/orders`, lưu đơn trong `orders` và ghi event `OrderCreated` vào `outbox_events` trong cùng transaction. Test kích hoạt HTTP qua Spring MVC, rồi đọc database bằng JDBC.

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.UUID;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Tag("infra")
@SpringBootTest
@AutoConfigureMockMvc
@Testcontainers
class OrderPersistenceInfraTest {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired
    MockMvc mockMvc;

    @Autowired
    JdbcTemplate jdbcTemplate;

    @Test
    void creatingOrderPersistsOrderAndOutboxEvent() throws Exception {
        String clientOrderId = UUID.randomUUID().toString();
        String body = """
                {
                  "clientOrderId": "%s",
                  "sku": "BOOK-001",
                  "quantity": 1
                }
                """.formatted(clientOrderId);

        mockMvc.perform(post("/api/orders")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(body))
                .andExpect(status().isCreated());

        Integer orderCount = jdbcTemplate.queryForObject(
                """
                SELECT COUNT(*)
                FROM orders
                WHERE client_order_id = ? AND status = ?
                """,
                Integer.class, clientOrderId, "CREATED");

        Integer outboxCount = jdbcTemplate.queryForObject(
                """
                SELECT COUNT(*)
                FROM outbox_events
                WHERE aggregate_key = ? AND event_type = ?
                """,
                Integer.class, clientOrderId, "OrderCreated");

        assertThat(orderCount).isEqualTo(1);
        assertThat(outboxCount).isEqualTo(1);
    }
}
~~~

**Điều kiện áp dụng:** schema, tên cột, contract API và migration khớp với ứng dụng thực; dependencies đã có Spring Boot Test, Testcontainers và PostgreSQL JDBC driver; Docker hoặc container runtime tương thích sẵn sàng. Đây là ví dụ để tùy chỉnh, không phải mã có thể ghép nguyên vẹn vào mọi dự án.

Phần được chứng minh: Spring MVC gọi service, truy cập PostgreSQL thật và tạo ra đúng bản ghi của yêu cầu này. Việc chạy Flyway/Liquibase khi khởi tạo context cũng có thể được bao phủ nếu ứng dụng cấu hình migration tương ứng.

Phần **chưa** được chứng minh: event đã đến Kafka, consumer đã xử lý, TLS/network HTTP thực hoặc transaction tự động rollback trong tình huống lỗi. Các mục tiêu đó cần bài test khác. `MockMvc` chạy trong Spring test process; khi cần kiểm tra socket/network thật, dùng `@SpringBootTest(webEnvironment = RANDOM_PORT)` và HTTP client đến cổng thực.

### 5.3. Bất đồng bộ: broker ack khác hoàn tất nghiệp vụ

Một bài infra lane cho Kafka consumer thường có luồng:

~~~mermaid
sequenceDiagram
    participant T as JUnit test
    participant K as Kafka Testcontainer
    participant C as Spring listener
    participant D as PostgreSQL
    T->>D: Tạo fixture order=PENDING
    T->>K: Publish PaymentCaptured(eventId)
    K-->>T: Producer ack
    K->>C: Consumer nhận message
    C->>D: Commit order=PAID
    loop Poll có thời hạn
        T->>D: Query theo orderId
        D-->>T: Trạng thái hiện tại
    end
    T->>T: Assert PAID và paymentId đúng
~~~

Phần lõi, giả sử đã có KafkaTemplate, fixture, bảng và container:

~~~java
String eventId = UUID.randomUUID().toString();

kafkaTemplate.send(
        "payment.captured",
        eventId,
        new PaymentCaptured(eventId, orderId))
    .get(5, TimeUnit.SECONDS);  // Broker ack, chưa phải consumer hoàn tất.

await()
    .atMost(Duration.ofSeconds(15))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() -> {
        String status = jdbcTemplate.queryForObject(
                "SELECT status FROM orders WHERE id = ?",
                String.class,
                orderId);
        assertThat(status).isEqualTo("PAID");
    });
~~~

`await()` là Awaitility. Đoạn mã là minh họa, cần imports và cấu hình serializer/deserializer tương ứng. Không dùng `Thread.sleep(...)` như cách chờ mặc định; nó vừa làm test chậm không cần thiết, vừa gây flakiness khi CI thay đổi tải.

### 5.4. Với giao dịch, kiểm tra kết quả đã commit

Trong JUnit/Spring, `@Transactional` đặt trên test có thể tạo transaction mà test framework rollback cuối test. Điều này phù hợp với một số data slice, nhưng **không phải bằng chứng** cho hành vi commit thực của ứng dụng:

- Với MVC mock và cùng thread, phép đọc của test có thể thấy dữ liệu trong transaction chưa commit.
- Với HTTP server hoặc consumer thread riêng, transaction của test thường không bao bọc xử lý phía server/consumer.
- Nếu cần kiểm tra tính nguyên tử giữa `orders` và `outbox_events`, phải có case lỗi được kiểm soát để assert cả hai cùng rollback, với phép quan sát tách biệt sau khi transaction kết thúc.

Vì thế, hãy xác định transaction boundary ngay trong thiết kế test. Đừng chọn `@Transactional` chỉ để “dọn data miễn phí” khi bạn đang kiểm tra commit, retry hoặc concurrency.

## 6. Cách phân nhóm JUnit 5 và chạy bằng Gradle

### 6.1. Quy ước tag

JUnit 5 có annotation `@Tag`. Một quy ước đơn giản:

- `@Tag("fast")`: test không cần hạ tầng ngoài process theo chính sách của nhóm.
- `@Tag("infra")`: test cần PostgreSQL/Kafka/Redis hoặc phụ thuộc thật khác.
- Có thể gắn tag ở **class** khi mọi test trong class cùng nhóm, tránh sao chép annotation.
- Không gắn cả hai tag cho cùng một test nếu hai lane dùng bộ lọc loại trừ nhau, trừ khi chủ ý cho chạy ở cả hai.

Ví dụ:

~~~java
@Tag("fast")
@WebMvcTest(OrderController.class)
class OrderControllerMvcTest {
    // ...
}

@Tag("infra")
@SpringBootTest
@Testcontainers
class OrderPersistenceInfraTest {
    // ...
}
~~~

Tên tag nên ngắn, nhất quán và được CI công nhận. Đảm bảo mọi test có ý nghĩa đều thuộc một nhóm; test bị bỏ tag có thể không chạy nếu CI chỉ chạy `includeTags`.

### 6.2. Mẫu Gradle Kotlin DSL với một test source set

Trong dự án dùng Gradle với Java plugin và JUnit Platform, có thể cấu hình `build.gradle.kts` theo mẫu:

~~~kotlin
tasks.test {
    useJUnitPlatform {
        excludeTags("infra")
    }
}

val infraTest by tasks.registering(Test::class) {
    description = "Runs tests requiring real infrastructure"
    group = "verification"

    testClassesDirs = sourceSets["test"].output.classesDirs
    classpath = sourceSets["test"].runtimeClasspath

    useJUnitPlatform {
        includeTags("infra")
    }

    shouldRunAfter(tasks.test)
}
~~~

Trong mẫu này:

- `./gradlew test` chạy các test **không gắn** tag `infra`, gồm cả `fast` và test không tag. Quy định này giúp tránh vô tình bỏ qua các bài test cũ nhưng cần rà soát để test cần Docker không bị bỏ tag.
- `./gradlew infraTest` chạy đúng nhóm gắn `infra`.
- `./gradlew test infraTest` chạy hai nhóm. `shouldRunAfter` chỉ thiết lập thứ tự khi cả hai task được yêu cầu; nó **không** tự thêm `infraTest` vào `check`.
- Nếu dự án dùng Maven, có thể áp dụng ý tưởng tương tự qua Surefire/Failsafe cùng JUnit tags, nhưng cấu hình plugin phải phù hợp với convention hiện có.

Việc dùng một source set là lựa chọn đơn giản để bắt đầu. Dự án lớn có thể tách `src/test` và `src/integrationTest` để quản lý dependency, fixture và runtime rõ ràng hơn; khi đó phải cấu hình thêm source set, classpath và task cho lane mới.

### 6.3. Lưu ý quan trọng khi test bị skip

Không chỉ dựa vào kết quả xanh của `./gradlew test`. Nếu `infraTest` chưa chạy, kết quả đó chỉ xác nhận fast lane. Trong CI cần hiển thị riêng số test được thực thi, số test bị bỏ và kết quả từng lane. Khi tạo test infra mới, cần thử lệnh `./gradlew infraTest` để bảo đảm JUnit phát hiện đúng class và tag.

## 7. Thiết kế pipeline CI theo tốc độ và rủi ro

Một pipeline thường gồm:

~~~mermaid
flowchart LR
    A[Pull request] --> B[Compile + static checks]
    B --> C[Fast lane]
    C --> D{Fast pass?}
    D -- Không --> X[Fail sớm]
    D -- Có --> E[Infra lane]
    E --> F{Infra pass?}
    F -- Không --> X
    F -- Có --> G[Cho phép merge theo chính sách]
    H[Scheduled run] --> I[Full infra suite và báo cáo xu hướng]
~~~

Mục tiêu là **fail nhanh với lỗi dễ tìm**, rồi xác minh các tích hợp quan trọng trước khi cho phép thay đổi đi tiếp.

Một chính sách tham khảo:

| Sự kiện | Chạy gì | Lý do |
| --- | --- | --- |
| Trên máy lập trình viên | Fast lane thường xuyên; infra lane liên quan khi sửa seam | Phản hồi gần code vừa sửa |
| Mọi pull request | Compile, static checks, fast lane | Bắt lỗi cơ bản sớm |
| PR thay đổi SQL/migration/transaction, messaging, hạ tầng, serialization | Infra lane liên quan và các nhóm rủi ro được ảnh hưởng | Không chờ đến đêm mới phát hiện lỗi tích hợp nghiêm trọng |
| PR trước merge vào nhánh chính | Các infra test bắt buộc theo chính sách dự án | Tăng độ tin cậy của nhánh chính |
| Nightly/scheduled | Full infra suite và các tổ hợp cấu hình nặng | Bao phủ rộng và theo dõi flakiness |
| Trước phát hành | Toàn bộ lane bắt buộc, contract/provider hoặc E2E riêng nếu sản phẩm yêu cầu | Xác minh các ranh giới ngoài phạm vi integration suite |

Ví dụ đoạn lệnh CI cơ bản:

~~~bash
./gradlew test
./gradlew infraTest
~~~

Có thể triển khai hai lệnh ở hai job riêng và đặt job infra chạy sau fast, hoặc chạy song song khi runner đủ tài nguyên và cả hai lane đều báo lỗi độc lập. Nếu chạy song song, cần bảo đảm không chia sẻ dữ liệu/container theo cách gây race condition.

**Không đẩy toàn bộ bài infra quan trọng sang nightly.** Nếu một thay đổi schema làm hỏng tính năng cốt lõi, test liên quan phải là gate của pull request/merge. Nightly là lớp bổ sung cho suite nặng, ít liên quan đến thay đổi hoặc tổ hợp cấu hình rộng.

### 7.1. Tránh dùng một ngưỡng thời gian làm tiêu chí duy nhất

Không có con số cố định nào như “test dưới 1 giây là fast” đúng cho mọi tổ chức. Đo thời gian toàn lane, thời gian startup container, P50/P95 và tỷ lệ thất bại không ổn định trên chính CI đang dùng. Có thể đặt mục tiêu vận hành nội bộ, ví dụ fast lane phục vụ phản hồi trong vài phút và infra lane hoàn thành trong ngân sách cho phép của PR. Những con số đó là **mục tiêu cần đo và điều chỉnh**, không phải đặc tính của JUnit hay Spring.

## 8. Tối ưu infra lane mà không làm mất độ tin cậy

### 8.1. Tái sử dụng Spring context và container có chủ đích

Spring TestContext cache application context nếu cấu hình tương thích. Testcontainers cũng cho phép tổ chức container theo vòng đời phù hợp.

- Dùng cùng cấu hình test khi không cần khác biệt, tránh tạo nhiều context chỉ vì cấu hình test class không cần thiết.
- Gom những bài test có cùng dependency set vào một nhóm test có fixture rõ ràng.
- Không dùng `@DirtiesContext` bừa bãi vì nó làm context reload, thường tăng đáng kể thời gian.
- Cân nhắc container class-scoped hoặc suite-scoped khi không làm mất cô lập. Một container dùng chung không có nghĩa là các test được phép dùng chung dữ liệu nghiệp vụ.
- Khi dùng `@DynamicPropertySource` cùng container có vòng đời class và Spring context cache, cần chú ý lifecycle: context được tái sử dụng với URL/port của container đã dừng có thể gây lỗi khó chẩn đoán. Chọn chiến lược container/context nhất quán.

**Tăng tốc không được làm test phụ thuộc thứ tự chạy.** Nếu chạy lại một test độc lập sau khi suite hoàn tất mà nó thất bại, thiết kế fixture hoặc quản lý vòng đời cần được chỉnh.

### 8.2. Dùng hạ tầng đúng mức

Một test chỉ kiểm tra PostgreSQL không nên khởi tạo Kafka. Một test chỉ kiểm tra HTTP mapping không cần `@SpringBootTest` nguyên ứng dụng. Một test Kafka consumer không nên khởi động dịch vụ đối tác thật nếu chỉ cần stub.

Tổ chức class hoặc nhóm theo dependency set:

| Nhóm | Hạ tầng cần | Mục đích |
| --- | --- | --- |
| `mvc-fast` | Spring MVC slice | Request mapping, validation, response |
| `db-infra` | PostgreSQL | Repository, migration, constraint, transaction |
| `message-infra` | Kafka + DB khi có persistence | Producer/consumer, event processing, idempotency |
| `cache-infra` | Redis + DB nếu liên quan | Cache serialization, TTL, invalidation |
| `external-http` | HTTP client và WireMock | Request/response và failure handling |
| `workflow-infra` | Các phụ thuộc của luồng đang kiểm tra | Đường đi nghiệp vụ nhiều seam quan trọng |

Bảng này mô tả các **nhóm con** có thể dùng để lọc thêm; chúng không nhất thiết là JUnit tag thực tế của mọi dự án.

## 9. Cô lập dữ liệu và fixture là điều kiện để tách lane thành công

Chạy test nhanh hay chậm đều cần dữ liệu độc lập, nhưng infra lane dễ gặp state leakage hơn do database/broker/cache có thể sống lâu hơn từng test.

### 9.1. Mỗi test sở hữu ID riêng

Sử dụng `UUID` cho `clientOrderId`, `eventId`, `correlationId` hoặc namespace cache. Khi kiểm tra kết quả, truy vấn theo ID của test.

**Không nên:**

~~~sql
SELECT COUNT(*) FROM orders;
~~~

Query này có thể đếm cả dữ liệu từ bài test khác.

**Nên:**

~~~sql
SELECT COUNT(*)
FROM orders
WHERE client_order_id = :clientOrderId;
~~~

Khi cần assertion idempotency, dùng cùng `eventId` trong nhiều lần gửi của **chính một** test, rồi kiểm tra chỉ phát sinh một tác động nghiệp vụ.

### 9.2. Chọn chiến lược cleanup theo ranh giới

| Tình huống | Chiến lược thường phù hợp | Điều cần tránh |
| --- | --- | --- |
| Test cùng thread, transaction được framework quản lý | Rollback nếu đúng với mục tiêu kiểm tra | Dùng rollback để “chứng minh commit” |
| API thật, consumer thread hoặc job bất đồng bộ | Dọn dữ liệu sau test, tạo schema riêng hoặc dùng container DB riêng | Tin rằng transaction của test rollback được dữ liệu server |
| PostgreSQL dùng chung trong suite | Fixture theo ID, cleanup có thứ tự FK, schema/namespace độc lập | `TRUNCATE` bảng dùng chung ngay khi test khác đang chạy |
| Kafka topic dùng chung | Message key/eventId duy nhất, consumer group isolation khi cần | Dùng chung group/offset làm kết quả phụ thuộc test khác |
| Redis dùng chung | Key prefix riêng và TTL hợp lý, cleanup theo prefix của test | `FLUSHALL` trong khi test khác đang sử dụng |
| HTTP stub dùng chung | Reset stub theo test hoặc cấp stub riêng | Assertion bắt nhầm request từ test khác |

Không có một phương án cleanup tối ưu cho mọi bộ test. Chọn theo chi phí, khả năng chạy song song và tính đúng đắn của điểm quan sát.

### 9.3. Ngăn race condition và flakiness

- Không assert trạng thái của consumer ngay sau producer ack; dùng polling theo điều kiện cuối.
- Với job theo thời gian, inject `Clock` hoặc chủ động kích hoạt job nếu mục tiêu là handler logic.
- Không dùng network public hoặc sandbox đối tác cho những bài test cần chạy ổn định trong mọi PR.
- Đặt timeout hữu hạn, ghi rõ điều kiện thành công; không retry toàn bộ suite để che lỗi nền.
- Khi test fail, thu log container, log ứng dụng, correlation ID và dữ liệu trạng thái trước/sau cho chẩn đoán.
- Nếu một test “lúc được lúc không”, xem đó là lỗi cần sửa; không chuyển nó sang nhóm ít chạy chỉ để giữ pipeline xanh.

## 10. Quan sát và đo sức khỏe của hai lane

Tối ưu chỉ dựa vào tổng thời gian chạy thường dẫn đến việc xóa những test có giá trị cao. Cần quan sát đồng thời độ nhanh và mức độ tin cậy.

| Chỉ số | Cách diễn giải | Hành động khi bất thường |
| --- | --- | --- |
| Tổng thời gian fast lane | Tốc độ nhận phản hồi cơ bản | Rà soát context startup hoặc test đang kéo infra vào |
| Thời gian infra lane/P95 | Chi phí gate của PR trong điều kiện tải thực | Kiểm tra số container, context cache, fixture và polling |
| Số test thực thi mỗi nhóm | Có thực sự chạy đúng tag/filter không? | Phát hiện test bị skip hoặc filter sai |
| Flakiness/re-run rate | Mức độ đáng tin của kết quả | Tìm shared state, race, network và timeout |
| Lỗi được phát hiện theo seam | Giá trị từng nhóm test | Tăng test đúng vùng có rủi ro, tránh trùng lặp vô ích |
| Thời gian chẩn đoán khi fail | Có định vị lỗi đủ rõ không? | Thu logs, correlation ID, phân nhỏ bài quá rộng |
| Chi phí runner và tài nguyên | Pipeline có vượt giới hạn CI không? | Điều chỉnh parallelism, container reuse, phân job |

Đừng lấy số lượng test infra nhiều làm thành công tự thân. Một bài infra phát hiện migration mismatch quan trọng hơn nhiều bài chỉ lặp lại cùng kiểm tra HTTP 201.

## 11. Một tình huống thiết kế từ đầu đến cuối

Yêu cầu: “Khách hàng đặt đơn qua API; đơn hàng và event outbox phải được ghi nguyên tử; publisher chuyển event sang Kafka; consumer cập nhật trạng thái đơn khi nhận thanh toán; dịch vụ vận chuyển nhận yêu cầu HTTP.”

Đề xuất phân rã:

| Bài test | Lane | Bắt đầu | Quan sát chính | Có/không cần hạ tầng |
| --- | --- | --- | --- | --- |
| Thiếu SKU trả `400` | Fast | `POST /api/orders` qua `@WebMvcTest` | HTTP 400, service không được gọi | Không cần PostgreSQL/Kafka |
| Mapping DTO sang command đúng | Fast | Controller/service boundary | Command hoặc output của component | Fake/mock theo boundary |
| HTTP shipping client gửi đúng payload | Fast | Gọi shipping client/service | WireMock ghi nhận request, stub response được xử lý | Stub HTTP, không cần Internet |
| Order và outbox cùng commit | Infra | `POST /api/orders` | Dòng trong hai bảng PostgreSQL | PostgreSQL Testcontainers |
| Lỗi ghi outbox làm rollback order | Infra | API/service với lỗi có kiểm soát | Không có partial commit | PostgreSQL Testcontainers |
| Publisher gửi sự kiện đúng topic/key | Infra | Kích hoạt publisher | Record đọc được từ Kafka | Kafka Testcontainers, DB nếu publisher đọc outbox |
| Consumer nhận payment event | Infra | Publish Kafka message | Order chuyển `PAID` theo event ID | Kafka + PostgreSQL |
| Message trùng không thanh toán hai lần | Infra | Gửi trùng cùng event ID | Chỉ một tác động nghiệp vụ | Kafka + PostgreSQL |

Chúng ta thu được các bài test có mục tiêu riêng, mỗi bài báo lỗi rõ seam hơn một bài lớn làm tất cả bước từ API đến broker, DB và nhà vận chuyển.

### 11.1. Lựa chọn cho pull request

- Sửa validation ở controller: chạy fast lane ngay; infra lane bắt buộc vẫn theo chính sách merge của dự án.
- Sửa Flyway migration hoặc repository query: chạy `db-infra` liên quan trên PR.
- Sửa event schema, serializer hoặc listener: chạy `message-infra` trên PR.
- Sửa cấu hình HTTP client: chạy bài external HTTP với WireMock; nếu ảnh hưởng TLS/proxy/provider contract, bổ sung test tích hợp phù hợp.
- Sửa transaction/outbox: chạy bài thành công **và** rollback failure path trước merge.

Luôn cân nhắc **ảnh hưởng xuyên seam**: một thay đổi có vẻ nằm ở controller nhưng đổi định dạng trường JSON mà consumer dùng thì vẫn cần test producer/consumer hoặc contract liên quan.

## 12. Những cách chia bộ test gây hiểu nhầm

| Cách làm | Vấn đề | Hướng sửa |
| --- | --- | --- |
| “Tất cả integration test đều dùng `@SpringBootTest`” | Chậm, nạp những bean không liên quan | Chọn test slice/ranh giới phù hợp |
| “Có mock thì không được gọi là integration test” | Bỏ qua tích hợp giữa các thành phần thật của slice | Mô tả rõ phạm vi thật và phụ thuộc bị thay thế |
| “H2 chạy được nên PostgreSQL production chắc chạy được” | SQL dialect, index, lock, migration khác nhau | Chạy DB engine thật cho rủi ro persistence |
| “Container đã warm nên test này thuộc fast lane” | Phụ thuộc Docker và runtime vẫn tồn tại trên CI sạch | Phân nhóm theo nhu cầu hạ tầng và thời gian thực tế |
| “Full infra nghĩa là gọi trực tiếp mọi hệ thống ngoài Internet” | Flaky, phụ thuộc đối tác và credentials | Dùng Testcontainers/stub; kiểm thử provider riêng khi cần |
| “Chỉ chạy infra vào ban đêm” | PR có thể merge lỗi transaction/schema | Gate infra theo thay đổi quan trọng |
| “Test chạy xanh nên transaction chắc commit” | Test transaction có thể rollback sau assertion | Kiểm chứng transaction boundary và dữ liệu đã commit |
| “Sleep 5 giây đủ để Kafka consumer chạy” | Máy CI chậm có thể fail; máy nhanh lãng phí | Poll trạng thái với timeout hữu hạn |
| “Dùng một DB sạch chung cho mọi test song song” | Cleanup giữa các test làm mất dữ liệu nhau | Tách schema/fixture/key hoặc giới hạn parallelism |
| “Retry CI đến khi xanh” | Che flaky test và giảm lòng tin vào gate | Chẩn đoán nguyên nhân, theo dõi flakiness |

## 13. Checklist khi bổ sung một bài kiểm thử

Trước khi merge một test mới, tự kiểm tra:

- [ ] Tên test diễn tả rõ hành vi nghiệp vụ hoặc seam được kiểm tra.
- [ ] Đã xác định rủi ro mà bài test phải phát hiện.
- [ ] Đã chọn điểm bắt đầu bao phủ rủi ro và điểm quan sát đủ để kết luận.
- [ ] Biết chính xác thành phần nào chạy thật, thành phần nào mock/stub.
- [ ] Đã chọn fast/infra theo nhu cầu hạ tầng; tag phù hợp với lệnh CI.
- [ ] Bài test không bị bỏ qua do thiếu tag hoặc cấu hình filter sai.
- [ ] Fixture có ID/correlation riêng; không phụ thuộc thứ tự test hoặc dữ liệu tồn dư.
- [ ] Transaction, cleanup và parallelism phù hợp với thread/host thật.
- [ ] Với xử lý bất đồng bộ, đã có điều kiện hoàn tất và timeout hữu hạn.
- [ ] Hành vi lỗi quan trọng như rollback, retry, duplicate đã có test thích hợp.
- [ ] Log và thông tin khi fail đủ để chẩn đoán.
- [ ] Test được chạy tại mốc CI phù hợp với mức rủi ro trước khi thay đổi đi tiếp.

## 14. Bài tập thực hành

**Bài 1 — Xếp nhóm.** Hãy phân loại các ca sau và giải thích ranh giới:

1. DTO của `POST /orders` thiếu trường `sku`; server phải trả `400`.
2. Một migration thêm unique index trên `orders.client_order_id`.
3. Kafka consumer nhận hai event thanh toán có cùng ID và không được ghi nhận tiền hai lần.
4. HTTP client gửi `Authorization` header tới WireMock.
5. Service tính tổng tiền đơn hàng từ danh sách mặt hàng không đọc database.

**Gợi ý:** (1) fast MVC slice; (2) infra PostgreSQL; (3) infra Kafka + DB; (4) fast HTTP client + stub nếu chỉ kiểm tra request; (5) fast unit/component test. Nếu (4) muốn kiểm tra TLS/mạng thực, phạm vi sẽ khác.

**Bài 2 — Đánh giá độ tin cậy.** Một test Kafka publish event rồi `Thread.sleep(1000)` và assert có một bản ghi bất kỳ trong bảng `payments`. Giải thích hai nguyên nhân gây false positive/flakiness.

**Gợi ý:** sleep không đồng bộ với consumer nên máy chậm có thể thất bại; query không có event ID/payment ID có thể đọc nhầm dữ liệu bài test khác. Sửa bằng unique ID, polling theo trạng thái cuối và timeout.

**Bài 3 — Thiết kế CI.** Dự án có 180 fast tests (trung bình vài chục mili giây mỗi bài), 35 PostgreSQL tests và 12 Kafka tests. Hãy đề xuất command/task chạy khi developer sửa controller validation, khi PR sửa migration và khi merge vào nhánh chính. Giải thích vì sao không nên xóa các test PostgreSQL chỉ để rút ngắn CI.

**Gợi ý:** fast lane chạy thường xuyên; migration PR phải chạy PostgreSQL infra lane; chính sách merge chạy các infra gate quan trọng (và toàn bộ nếu ngân sách cho phép). Dùng test group và container/context reuse, không đánh đổi khả năng phát hiện lỗi schema/transaction.

## 15. Tổng kết

Chia test theo **rủi ro tích hợp và phụ thuộc cần xác minh**, rồi mới tối ưu thời gian chạy:

- Fast lane đem lại phản hồi thường xuyên từ JUnit/component test và Spring test slice, đủ để phát hiện lỗi hợp đồng ở phạm vi hẹp.
- Infra lane dùng Spring TestContext, Testcontainers và dữ liệu cô lập để xác minh SQL, transaction, broker, cache và các đường đi tương tác thật có rủi ro cao.
- CI phải chạy đúng lane ở đúng thời điểm; test quan trọng về tính đúng đắn trước merge không nên chỉ để nightly.
- Fixture, transaction boundary, unique ID, timeout và cleanup quyết định độ tin cậy của kết quả, bất kể test thuộc nhóm nào.

Một chiến lược tốt giúp lập trình viên nhận phản hồi nhanh cho thay đổi nhỏ, đồng thời bảo vệ các ranh giới mà mock hoặc fake không thể xác minh thay cho hệ thống thật.
