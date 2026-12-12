# Bao phủ luồng thành công cùng đường đi dữ liệu thực tế

## 1. Luồng thành công phải được kiểm chứng trên đường dữ liệu thật

Trong kiểm thử tích hợp, **luồng thành công** (*happy path*) là một tình huống có đầu vào hợp lệ, các điều kiện nghiệp vụ được đáp ứng và hệ thống tạo ra kết quả mong muốn. Nhưng việc một API trả HTTP `201 Created` hoặc một service trả object đúng **chưa đủ** để khẳng định các thành phần đã phối hợp thực sự. Dữ liệu có thể chưa được lưu xuống database, event có thể chưa đi vào broker, consumer có thể chưa nhận, hoặc response chỉ phản ánh trạng thái đang nằm trong bộ nhớ.

Bởi vậy, thiết kế tình huống kiểm thử cần kết hợp hai câu hỏi:

1. **Điều gì thành công về mặt nghiệp vụ?** Ví dụ: tạo một đơn hàng hợp lệ và xuất hiện trong danh sách đơn.
2. **Dữ liệu thực tế đi qua những lớp và ranh giới nào?** Ví dụ: HTTP request → controller → service → repository → PostgreSQL → event publisher → Kafka → consumer → projection.

Bài học thuộc chương **Thiết kế tình huống** của module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`. Phạm vi thực hành là dùng **JUnit 5, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu** để kiểm tra tương tác thật giữa API, service, database, messaging và các dependency; kết quả phải đủ ổn định để chạy lặp lại trên CI.

Sau bài này, người học có thể:

- Tách **kết quả cuối** khỏi **đường đi dữ liệu** dẫn tới kết quả đó.
- Xác định các mốc quan sát được ở HTTP, lớp nghiệp vụ, database và broker/consumer.
- Viết kịch bản Given–When–Then đi qua các thành phần thật, với fixture có kiểm soát.
- Dùng `@SpringBootTest(RANDOM_PORT)`, `TestRestTemplate`, PostgreSQL và Kafka Testcontainers để kiểm tra một luồng tích hợp.
- Kiểm chứng xử lý bất đồng bộ bằng điều kiện cuối thay vì thời gian chờ cố định.
- Diễn giải đúng giới hạn của bài test thành công và thiết kế bổ sung cho trường hợp lỗi, retry, transaction và các dependency ngoài.

## 2. Phân biệt “happy path đúng” và “đường dữ liệu đã chạy đúng”

Xét luồng tạo đơn hàng qua API. Client gửi:

```http
POST /api/orders HTTP/1.1
Content-Type: application/json

{
  "requestId": "it-7e24",
  "sku": "SKU-42",
  "quantity": 2
}
```

Ứng dụng trả HTTP `201 Created` với `id` và `requestId`. Đây là **một quan sát ở ranh giới API**. Chỉ dựa vào response chưa thể biết điều gì xảy ra ở các ranh giới tiếp theo:

| Điều muốn xác nhận | Quan sát chưa đủ | Quan sát có sức thuyết phục hơn |
|---|---|---|
| API nhận đầu vào đúng | Controller được gọi bằng mock | Gửi HTTP tới cổng đang chạy, kiểm tra status, header và body. |
| Service thực thi logic tạo đơn | Mock service trả một `OrderResponse` | Chạy service bean thật trong Spring context. |
| Đơn hàng được lưu | Entity sau lời gọi `save()` có ID | Query lại row bằng JDBC/transaction khác sau khi request đã hoàn tất. |
| Transaction hoàn tất | `save()` không ném lỗi khi test còn trong transaction | Truy vấn sau khi transaction của request commit; kiểm tra các bản ghi liên quan. |
| Event được gửi | Mockito xác nhận gọi `publish()` | Broker thật nhận record hoặc consumer thật tạo kết quả từ record. |
| Consumer xử lý xong | Producer gọi `send()` thành công | Kiểm tra side effect cuối của consumer, có chờ điều kiện bất đồng bộ. |
| Toàn luồng đúng dữ liệu | Mỗi lớp chỉ trả thành công | Cùng một `requestId`/`orderId`, SKU, số lượng xuất hiện đúng từ đầu vào đến trạng thái cuối. |

Không phải mọi test đều cần đi qua tất cả các bước. Một test nhỏ tập trung service–database vẫn là integration test hữu ích nếu đó là mục tiêu. Tuy nhiên, **khi đặt mục tiêu bao phủ đường dữ liệu thực tế**, phải đưa chính các ranh giới cần bảo vệ vào thực thi và có dấu vết kiểm chứng.

### Ba mức xác nhận một luồng thành công

- **Kết quả (*outcome*):** API trả đúng kết quả và bản ghi cuối tồn tại.
- **Đường đi (*path*):** các thành phần/giao thức quan trọng thật sự được đi qua (HTTP socket, JDBC, Kafka...).
- **Tính toàn vẹn (*data integrity*):** định danh, giá trị nghiệp vụ và mối liên hệ giữa các bản ghi không bị mất, đổi hoặc nhân đôi ngoài dự kiến.

Một test có thể đạt mức đầu tiên mà chưa chứng minh hai mức sau. Mô tả test và assertion cần phản ánh đúng mức đang đạt được.

## 3. Lập bản đồ đường đi dữ liệu của tình huống

Giả sử một hệ thống đặt hàng có kiến trúc:

- `POST /api/orders` nhận yêu cầu hợp lệ và chuyển cho `OrderService`.
- `OrderService` ghi bảng `orders` trong PostgreSQL.
- Trong cùng transaction, service ghi một bản ghi **transactional outbox** chứa `OrderCreated`.
- Sau commit, outbox relay phát event đến topic Kafka `orders.created`.
- `OrderProjectionConsumer` đọc event và cập nhật bảng `order_projection`.
- `GET /api/orders/{id}` trả thông tin đơn đã tạo.

Việc dùng outbox là **giả định kiến trúc của ví dụ** nhằm minh họa đường ghi DB rồi phát event. Nếu ứng dụng thật publish trực tiếp sau commit hoặc dùng cơ chế khác, bản đồ và các điểm quan sát cần được điều chỉnh tương ứng.

```mermaid
flowchart TD
    T["JUnit HTTP test"] -->|"POST /api/orders, HTTP thực"| C["OrdersController"]
    C --> S["OrderService"]
    S -->|"INSERT orders + outbox trong transaction"| D[("PostgreSQL Testcontainers")]
    D -->|"Đọc outbox sau commit"| R["Outbox relay"]
    R -->|"Publish record"| K[("Kafka Testcontainers")]
    K -->|"Consume OrderCreated"| U["OrderProjectionConsumer"]
    U -->|"UPSERT projection"| D
    T -->|"Query orders và projection"| D
    T -->|"GET /api/orders/{id}"| C
```

Sơ đồ mô tả **đường thực thi mong đợi**, không phải kết quả đã được chứng minh trước khi test chạy. Các bước kiểm thử sẽ kích hoạt luồng và thu thập bằng chứng ở những điểm quan trọng.

| Mốc | Dữ liệu vào/ra | Thành phần cần thật | Cách quan sát |
|---|---|---|---|
| A. API nhận lệnh | `requestId`, `sku`, `quantity` | Embedded HTTP server, controller | HTTP status/body; lỗi mapping sẽ làm request không đạt yêu cầu. |
| B. Lưu đơn | `orderId`, trạng thái, các trường nghiệp vụ | Service, repository, PostgreSQL | Query DB sau request để khẳng định row đã commit. |
| C. Chuẩn bị event | `OrderCreated` gắn `orderId` và `requestId` | Outbox writer/relay theo thiết kế | Bản ghi outbox hoặc log/audit phù hợp; không dựa duy nhất vào lời gọi mock. |
| D. Phát/nhận event | Key, topic, payload, headers | Kafka và consumer thật | Quan sát broker bằng consumer test hoặc side effect có quan hệ rõ với event. |
| E. Tạo projection | `orderId`, `requestId`, trạng thái | Consumer, repository, PostgreSQL | Awaitility chờ row projection đúng dữ liệu. |
| F. Đọc lại API | `GET /api/orders/{id}` | HTTP server, lớp đọc dữ liệu | Response khớp bản ghi đã commit. |

Không nhất thiết viết một assertion ở **mọi** phương thức trong chuỗi. Nên ưu tiên các **ranh giới có nguy cơ chuyển đổi, mất hoặc đổi dữ liệu**: HTTP JSON, commit, message serialization, consumer và persistence cuối. Với một giao tiếp cần chứng minh trực tiếp (chẳng hạn topic/key/event schema), nên quan sát chính giao tiếp đó; chỉ thấy projection cuối không luôn đủ để kết luận cụ thể về format của record Kafka.

## 4. Thiết kế scenario Given–When–Then có thể chạy lặp lại

### 4.1. Given — tạo trạng thái hợp lệ, tối thiểu và có định danh riêng

Giả định đầu vào:

- `sku = SKU-42`, `quantity = 2` là giá trị hợp lệ theo domain.
- `requestId` được tạo riêng mỗi lượt chạy, ví dụ `it-<UUID>`.
- Migration đã tạo `orders`, `outbox` và `order_projection`.
- Kafka topic `orders.created` đã tồn tại hoặc ứng dụng tạo nó trong lúc khởi động.
- Worker outbox/consumer được bật trong cấu hình test và đã sẵn sàng.
- Không tồn tại row `orders` nào mang `requestId` mới.

Fixture không nên dựa vào dữ liệu có sẵn trên máy lập trình viên hoặc dữ liệu tạo bởi test chạy trước. Nếu domain cần khách hàng hoặc tồn kho, dùng fixture riêng được tạo trước và ghi nhận ID; nếu dùng dịch vụ ngoài để xét tồn kho thì mô tả rõ dependency đó được chạy thật hay được thay thế bằng stub.

### 4.2. When — kích hoạt luồng từ ranh giới cao nhất muốn kiểm tra

Từ test, gọi **HTTP thật** đến ứng dụng chạy với cổng ngẫu nhiên:

```text
When: POST /api/orders
Body: {requestId, sku: "SKU-42", quantity: 2}
```

Đừng gọi trực tiếp `OrderService.placeOrder()` nếu mục tiêu cụ thể là chứng minh HTTP routing, JSON serialization hoặc web security. Gọi service trực tiếp phù hợp khi đang kiểm tra riêng tích hợp service–repository.

### 4.3. Then — nối các bằng chứng bằng cùng một định danh

Đặt assertion theo thứ tự có ý nghĩa:

1. **API:** trả `201 Created`, response có `id` hợp lệ, `requestId` khớp với đầu vào.
2. **Database:** đọc lại `orders` và xác nhận `id`, `requestId`, `sku`, `quantity` khớp; đây là quan sát sau HTTP response, khi transaction tạo đơn được kỳ vọng đã commit.
3. **Messaging bất đồng bộ:** chờ `order_projection` được tạo/cập nhật từ event `OrderCreated` với cùng `orderId` và `requestId`.
4. **API đọc:** gọi `GET /api/orders/{id}` và xác nhận nội dung khớp với đơn đã ghi.

Các assertion trên tạo thành một **chuỗi nhân quả có thể kiểm tra** vì cùng một `requestId` xuyên suốt; tuy nhiên nếu hệ thống có nhiều con đường có thể tạo projection thì cần thêm bằng chứng trực tiếp từ Kafka hoặc trace/correlation ID để quy kết chính xác luồng.

### 4.4. Gherkin cho tình huống

```gherkin
Feature: Tạo đơn hàng và đồng bộ projection

  Scenario: Đơn hợp lệ đi qua API, DB, Kafka và consumer
    Given PostgreSQL và Kafka test đã sẵn sàng
    And SKU-42 có thể đặt số lượng 2 theo fixture
    And chưa có đơn nào mang requestId của lượt test
    When client gửi POST /api/orders với requestId, SKU-42, quantity 2
    Then API trả 201 cùng orderId và requestId tương ứng
    And bảng orders lưu đúng requestId, SKU và quantity
    And consumer xử lý OrderCreated và tạo projection của orderId
    And GET /api/orders/{id} trả đơn đúng dữ liệu ban đầu
```

Gherkin giúp mô tả nghiệp vụ, nhưng không tự cung cấp khả năng cách ly DB, khởi động Kafka hoặc chờ async. Những phần đó nằm trong mã test và fixture.

## 5. Ví dụ JUnit 5 + Spring Boot + PostgreSQL/Kafka Testcontainers

Ví dụ sau tập trung vào **một kịch bản tích hợp xuyên HTTP → database → Kafka consumer → database**. Giả định ứng dụng đã triển khai các endpoint, migration, topic, outbox relay và consumer theo mô tả ở mục 3. Tên bảng, field và response record là **hợp đồng minh họa**, cần điều chỉnh theo dự án; đây không phải đoạn code khẳng định có thể biên dịch độc lập khi chưa có ứng dụng tương ứng.

Ví dụ dùng Spring Boot 3.x, JUnit Jupiter, AssertJ, Awaitility và Testcontainers có module PostgreSQL/Kafka. Môi trường phải hỗ trợ Docker.

```java
import java.time.Duration;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.kafka.KafkaContainer;
import org.testcontainers.utility.DockerImageName;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

@Testcontainers
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrderHappyPathIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_it");

    @Container
    static final KafkaContainer kafka =
        new KafkaContainer(DockerImageName.parse("apache/kafka:3.8.0"));

    @DynamicPropertySource
    static void dependencies(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
        registry.add("spring.kafka.bootstrap-servers",
                     kafka::getBootstrapServers);
    }

    // Khách HTTP thật, base URL trỏ tới RANDOM_PORT của ứng dụng.
    @Autowired TestRestTemplate http;

    // Đọc trực tiếp từ cùng PostgreSQL test, độc lập với repository cache.
    @Autowired JdbcTemplate jdbc;

    @Test
    void validOrder_flowsThroughHttpDatabaseAndKafkaConsumer() {
        String requestId = "it-" + UUID.randomUUID();

        var command = new CreateOrderRequest(requestId, "SKU-42", 2);

        ResponseEntity<OrderResponse> created =
            http.postForEntity("/api/orders", command, OrderResponse.class);

        // Mốc 1: HTTP boundary.
        assertThat(created.getStatusCode()).isEqualTo(HttpStatus.CREATED);
        OrderResponse body = created.getBody();
        assertThat(body).isNotNull();
        assertThat(body.id()).isNotNull();
        assertThat(body.requestId()).isEqualTo(requestId);

        Long orderId = body.id();

        // Mốc 2: Dữ liệu đã lưu, được query bằng JDBC sau HTTP response.
        Long persisted = jdbc.queryForObject(
            """
            SELECT COUNT(*)
            FROM orders
            WHERE id = ?
              AND request_id = ?
              AND sku = ?
              AND quantity = ?
            """,
            Long.class, orderId, requestId, "SKU-42", 2
        );
        assertThat(persisted).isEqualTo(1L);

        // Mốc 3: Consumer bất đồng bộ tạo projection sau khi đọc Kafka.
        await()
            .atMost(Duration.ofSeconds(20))
            .pollInterval(Duration.ofMillis(200))
            .untilAsserted(() -> {
                Long projections = jdbc.queryForObject(
                    """
                    SELECT COUNT(*)
                    FROM order_projection
                    WHERE order_id = ?
                      AND request_id = ?
                    """,
                    Long.class, orderId, requestId
                );
                assertThat(projections).isEqualTo(1L);
            });

        // Mốc 4: API đọc lại từ hệ thống sau khi các bước hoàn tất.
        ResponseEntity<OrderResponse> loaded = http.getForEntity(
            "/api/orders/{id}", OrderResponse.class, orderId
        );
        assertThat(loaded.getStatusCode()).isEqualTo(HttpStatus.OK);
        assertThat(loaded.getBody()).isNotNull();
        assertThat(loaded.getBody().id()).isEqualTo(orderId);
        assertThat(loaded.getBody().requestId()).isEqualTo(requestId);
    }

    record CreateOrderRequest(
        String requestId, String sku, int quantity
    ) {}

    record OrderResponse(
        Long id, String requestId, String status
    ) {}
}
```

### 5.1. Những dependency thực sự được dùng trong ví dụ

| Dependency | Trạng thái trong test | Bằng chứng khi assertion pass |
|---|---|---|
| HTTP server/controller | **Thật**, ứng dụng chạy `RANDOM_PORT` | Request và response đã qua HTTP transport của Spring Boot. |
| Spring service/repository | **Thật**, được nạp bởi `@SpringBootTest` | Logic liên quan được kích hoạt qua đường API. |
| PostgreSQL | **Engine thật** trong Testcontainers | DB chứa row khớp dữ liệu đầu vào sau request. |
| Outbox relay | **Giả định chạy thật** trong ứng dụng test | Khi chỉ consumer tạo projection từ Kafka, việc truyền event được kiểm tra gián tiếp; muốn xác định chính xác topic/key/payload thì cần observer khác. |
| Kafka broker | **Engine thật** trong Testcontainers | Đường xử lý broker → consumer được kiểm tra thông qua kết quả cuối, theo kiến trúc đã mô tả. |
| Consumer/projection | **Thật** trong ứng dụng test | Dữ liệu projection cuối xuất hiện và liên hệ đúng với order. |
| Hệ thống bên ngoài khác (payment, inventory, shipping) | **Không thuộc scenario mẫu** | Không được tuyên bố đã xác minh chúng. |

**Về phiên bản:** tên package `org.testcontainers.kafka.KafkaContainer` tương ứng các phiên bản Testcontainers hiện đại hỗ trợ image `apache/kafka`. Với dự án dùng Testcontainers cũ, kiểm tra API của module Kafka tương thích; không sửa ví dụ bằng cách thay tùy tiện image/package mà chưa xác minh.

### 5.2. Tại sao test này tốt hơn chỉ kiểm tra HTTP 201?

Một response đúng không bảo đảm PostgreSQL đã có hàng, và một row đúng không bảo đảm pipeline event đã có kết quả. Ví dụ tăng mức bằng chứng bằng cách:

- Dùng HTTP client thật, không mock controller.
- Query database thật, không mock repository hoặc chỉ assert object trả về.
- Đợi consumer tạo dữ liệu cuối qua broker thật, không mock `publish()`.
- Đối chiếu cùng `requestId` từ API tới database và projection.

Tuy nhiên, test vẫn chỉ chứng minh **kịch bản thành công đã chạy** trong cấu hình container. Nó không tự chứng minh đầy đủ các tính chất của hệ phân tán: giao event đúng một lần, khả năng retry sau crash, thứ tự message dưới tải, TLS, phân quyền hay topology production.

### 5.3. Nếu muốn xác minh record Kafka trực tiếp

Projection xuất hiện giúp xác minh luồng có side effect cuối mong đợi, nhưng assertion trên projection **không kiểm tra rõ** event key, header, topic hoặc toàn bộ JSON payload. Khi hợp đồng event là mục tiêu, thêm **test consumer độc lập** với consumer group riêng:

1. Đảm bảo topic được tạo và test consumer đã được assign partition **trước khi** kích hoạt `POST`; điều này tránh bỏ sót record do timing.
2. Phát request có `requestId` riêng, poll record từ đúng topic với timeout hữu hạn.
3. Assert key, event type, schema version, `orderId`, `requestId` và các field nghiệp vụ.
4. Dùng group ID duy nhất, đóng consumer trong `finally`/try-with-resources để tránh ảnh hưởng test khác.

Không nên giả định consumer độc lập nhận record bằng cách chỉ gọi `subscribe()` rồi ngay lập tức gửi request: partition assignment diễn ra bất đồng bộ. Nếu kiểm tra kết quả cuối là đủ cho mục tiêu nghiệp vụ, không cần thêm probe Kafka vào mọi case.

## 6. Thiết kế fixture phản ánh dữ liệu đi qua các lớp

Một fixture cho happy path cần **vừa hợp lệ, vừa giúp nhận ra lỗi mapping và trộn dữ liệu**. Dùng các giá trị khác nhau có chủ đích:

| Dữ liệu | Giá trị ví dụ | Mục đích kiểm chứng |
|---|---|---|
| `requestId` | `it-<UUID>` | Ghép request, đơn và event; tránh đụng test chạy song song. |
| `sku` | `SKU-42` | Phát hiện field bị bỏ hoặc thay sai khi mapping. |
| `quantity` | `2` | Kiểm tra kiểu số, business mapping và lưu database. |
| `orderId` | Do database/ứng dụng sinh | Đảm bảo truy xuất theo định danh thật trả về. |
| `eventId` | UUID do publisher sinh nếu kiến trúc hỗ trợ | Kiểm tra trace, duplicate handling và consumer idempotency trong test bổ sung. |

Nếu cần chứng minh nhiều dòng dữ liệu, hãy tạo fixture có hai SKU, số lượng khác nhau và đối chiếu tổng tiền/khoản mục theo nghiệp vụ. Đừng mở rộng fixture quá mức cho một test đường đi cơ bản; dữ liệu không liên quan khiến thất bại khó chẩn đoán và cleanup phức tạp.

**Mỗi assertion nên đối chiếu giá trị ở hai ranh giới khác nhau**: requestId trong JSON với row DB; orderId trong row orders với projection; quantity từ request với giá trị lưu. Assertion kiểu “row count lớn hơn 0” dễ cho test pass vì dữ liệu cũ hoặc vì test khác tạo row.

### Kỹ thuật làm rõ nguyên nhân dữ liệu sai

Khi một trường bị đổi giữa request và database, cần xác định bước biến đổi nào gây lỗi:

```text
JSON request (SKU-42, quantity=2)
    ↓ JSON deserialization + validation
CreateOrderRequest (SKU-42, 2)
    ↓ controller/service mapping
Order entity (SKU-42, 2)
    ↓ JPA mapping + transaction
orders row (SKU-42, 2)
    ↓ event mapping + serialization
OrderCreated (SKU-42, 2)
    ↓ consumer mapping
order_projection row (SKU-42, 2)
```

Không nhất thiết truy cập trực tiếp entity nội bộ trong bài test HTTP; đó là công cụ gỡ lỗi khi kết quả không khớp. Test nên bảo vệ **hành vi và hợp đồng tại các ranh giới**, để có thể refactor implementation mà không phải sửa toàn bộ test.

## 7. Transaction, commit và tính nhất quán khi happy path có messaging

### 7.1. Thành công đồng bộ không đồng nghĩa thành công bất đồng bộ

Khi API trả HTTP `201`, transaction tạo order có thể đã commit nhưng event chưa được publish, hoặc event đã vào Kafka nhưng consumer chưa cập nhật projection. Vì vậy test phải tách rõ:

- **Điểm đồng bộ:** API trả response; kiểm tra đơn tồn tại trong DB.
- **Điểm cuối bất đồng bộ:** consumer đã áp dụng event; chờ projection theo điều kiện với deadline.
- **Giới hạn về thời gian:** nếu projection không xuất hiện trong 20 giây, test fail và cung cấp log; timeout là chính sách kiểm thử, không phải bằng chứng hệ thống cam kết SLA 20 giây.

### 7.2. Tại sao không gắn `@Transactional` vào test HTTP?

`@Transactional` trên phương thức test thường mở transaction ở **luồng JUnit**, trong khi HTTP request được xử lý bởi **luồng server**. Transaction phía server không nằm trong transaction của test. Rollback khi test kết thúc **không xóa** những row server đã commit.

Cách phù hợp cho kịch bản HTTP + Kafka là dùng database/schema test riêng, tạo ID riêng và dọn trạng thái theo ID hoặc hủy container sau suite. Nếu có nhiều test trên cùng database, có thể dùng cleanup sau khi consumer hoàn thành; đồng thời cô lập topic/group để message của test khác không tạo side effect muộn.

### 7.3. Vì sao chọn transactional outbox?

Nếu service ghi đơn vào PostgreSQL rồi publish Kafka ngoài transaction DB, có thể xảy ra:

1. DB commit thành công.
2. Process crash trước khi publish.
3. Đơn tồn tại nhưng không có event.

Transactional outbox ghi **order và outbox record trong cùng một DB transaction**; relay publish sau commit. Cách này giảm rủi ro “đã ghi đơn nhưng mất ý định publish”, song vẫn có thể phát trùng khi retry. Consumer phải xử lý idempotent nếu cần.

**Giới hạn của happy path:** test thành công một lần không chứng minh outbox không mất sự kiện dưới crash/restart hoặc consumer chống duplicate đúng. Cần test lỗi và recovery riêng, kiểm tra retry/DLQ và duplicate event trên broker thật.

### 7.4. Chờ điều kiện đúng cách

Đối với consumer bất đồng bộ, tránh:

```java
Thread.sleep(5000);
assertThat(projectionRepository.findByOrderId(orderId)).isPresent();
```

`Thread.sleep` sẽ luôn đợi đủ năm giây, nhưng vẫn có thể không đủ khi CI chậm. Thay bằng:

```java
await()
    .atMost(Duration.ofSeconds(20))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() -> {
        assertThat(projectionRepository.findByOrderId(orderId))
            .isPresent();
    });
```

Đoạn trên minh họa Awaitility với repository của ứng dụng giả định. Test sẽ tiếp tục ngay khi điều kiện đúng và thất bại với deadline rõ ràng nếu không đạt. Chọn timeout theo đặc tính hệ thống test và độ trễ CI đã đo được, không tăng vô hạn để che lỗi consumer hay fixture.

## 8. Khi nào dùng MockMvc, gọi bean trực tiếp hoặc HTTP thực?

Ba hình thức đều có ích nhưng tạo ra mức bao phủ khác nhau:

| Phương pháp | Entry point | Kiểm tra được | Chưa kiểm tra |
|---|---|---|---|
| Gọi `OrderService` trực tiếp với repository thật | Java method | Logic service, transaction cùng luồng, JPA/PostgreSQL | HTTP routing, JSON contract, security filter trên HTTP server. |
| `MockMvc` + Spring MVC thật | Request mô phỏng trong tiến trình | Controller mapping, validation, HTTP status/body logic, service/DB nếu không mock | TCP socket, cổng HTTP thực, proxy/TLS. |
| `@SpringBootTest(RANDOM_PORT)` + HTTP client | HTTP socket thật | HTTP transport tới embedded server, controller, service và các dependency thật được bật | External network/proxy/TLS production nếu test chỉ chạy trên localhost. |

Khi bài học hướng tới **đường dữ liệu API → service → database**, `RANDOM_PORT` là lựa chọn trực quan. Khi cần xác định lỗi persistence nhanh, một test service–repository riêng thường hiệu quả hơn. Việc phối hợp nhiều mức test giúp bảo vệ đường thành công mà không biến mọi assertion thành kịch bản đa service tốn thời gian.

## 9. Kiểm tra dependency ngoài mà không làm sai lệch phạm vi

Một đơn hàng thật có thể cần gọi payment, inventory hoặc shipping provider. Với test tích hợp CI:

- **Nếu rủi ro là tương tác HTTP:** dùng HTTP stub server như WireMock, nhưng giữ HTTP client thực; kiểm tra request JSON, path, header, response parsing và happy path.
- **Nếu rủi ro là tương thích hai service tự quản lý:** chạy cả hai service trong môi trường test/container với dữ liệu riêng.
- **Nếu rủi ro là hợp đồng đối tác:** bổ sung consumer-driven contract test hoặc một số smoke test với sandbox provider khi phù hợp.

Ví dụ một test dùng WireMock cho payment nhưng PostgreSQL và Kafka thật **không thể** kết luận payment provider thật đã duyệt giao dịch. Hãy ghi bảng dependency:

```text
THẬT: HTTP server ứng dụng, OrderService, PostgreSQL, Kafka, consumer.
THAY THẾ: Payment API được mô phỏng bằng WireMock trên cổng local.
KHÔNG KIỂM TRA: Payment provider production, mạng public, TLS production.
BẰNG CHỨNG: Order được lưu và phát event khi HTTP stub trả APPROVED.
```

Nếu chính đường payment là điều cần kiểm chứng, viết một test riêng cho provider/sandbox; đừng dùng cùng một “happy path end-to-end” để ngụ ý tất cả ranh giới đều thật.

## 10. Các lỗi thiết kế khiến happy path xanh giả

### 10.1. Mock chính thành phần cần tích hợp

Nếu test mock `OrderRepository` trong khi mục tiêu là lưu order, kết quả xanh không xác nhận schema, SQL, constraint hoặc transaction. Hãy giữ thành phần chứa rủi ro ở dạng thật.

### 10.2. Chỉ assert object trả về

Một entity có ID do ứng dụng gán hoặc do persistence context giữ có thể trông đúng trước khi commit. Với API HTTP, query DB sau response để quan sát row đã lưu; nếu cần kiểm tra transaction commit, không dựa vào rollback mặc định của test cùng luồng.

### 10.3. Dùng dữ liệu cũ và assert không gắn định danh

`assertThat(count).isGreaterThan(0)` có thể pass do row tồn tại từ test trước. Hãy dùng `requestId` duy nhất, lọc đúng row và đối chiếu field quan trọng.

### 10.4. Dùng `Thread.sleep` hoặc deadline vô hạn

Chờ cố định vừa làm test chậm vừa dễ flake. Chờ điều kiện qua Awaitility có giới hạn; khi timeout, thu thập thông tin topic, consumer group, container logs và correlation ID để tìm ranh giới hỏng.

### 10.5. Chỉ xác nhận gọi publish mock

`verify(eventPublisher).publish(...)` xác minh tương tác với mock, không xác minh message thực đi qua Kafka. Muốn bảo vệ Kafka và consumer phải dùng broker thật, quan sát record hoặc trạng thái do consumer cập nhật.

### 10.6. Không kiểm soát thời điểm listener đã sẵn sàng

API có thể trả `201` trước khi consumer subscribe thành công. Nếu test dùng consumer tự viết để quan sát topic, cần chờ partition assignment trước khi POST. Nếu dùng consumer ứng dụng, bảo đảm listener/container ready và topic đã tạo; đừng che lỗi startup bằng sleep lớn.

### 10.7. Container và Spring context có vòng đời không khớp

Spring TestContext có thể cache context giữa các test class trong khi Testcontainers theo class đã dừng. Khi context cache vẫn giữ địa chỉ datasource/broker của container cũ, test sau có thể lỗi không ổn định. Dùng chiến lược lifecycle nhất quán theo class hoặc suite, và giới hạn việc chia sẻ context với container đã dừng.

### 10.8. Test này chạy song song với test khác dùng cùng topic/group

Consumer khác có thể lấy message, một test có thể thấy projection của test kia, hoặc record đến trễ sau cleanup. Hãy dùng `requestId` riêng, group/topic cách ly khi cần, và xác định rõ chính sách chạy song song; không mặc định Kafka tự cô lập theo test method.

## 11. Kiểm thử luồng thành công ổn định trên CI

Một suite happy path đáng tin cần đáp ứng các tiêu chí sau:

| Khía cạnh | Thực hành |
|---|---|
| Provisioning | Runner có Docker/Testcontainers; dependency được khởi động trước khi tạo Spring context, readiness được xác nhận. |
| Cấu hình kết nối | Lấy JDBC URL và Kafka bootstrap servers động từ container; HTTP ứng dụng dùng cổng ngẫu nhiên. |
| Schema | Chạy migration thực tế trên cùng engine DB mà hệ thống sử dụng; không lặng lẽ chuyển sang H2 khi mục tiêu là PostgreSQL. |
| Fixture | Dữ liệu tối thiểu, hợp lệ, ID duy nhất; seed các điều kiện nghiệp vụ còn thiếu. |
| Isolation | Database/schema hoặc khóa dữ liệu riêng; topic/group độc lập khi cần, tránh test phụ thuộc thứ tự. |
| Transaction | Phân biệt transaction JUnit, HTTP server và Kafka consumer; cleanup rõ đối với bản ghi đã commit. |
| Async | Dùng Awaitility và deadline đo được; tạo topic và chờ consumer sẵn sàng, không sleep tùy ý. |
| Quan sát | Lưu requestId/orderId/eventId, assertion failure, log ứng dụng, container, broker và truy vấn DB cần thiết. |
| Tốc độ | Giữ một số ít luồng xuyên nhiều dependency; các nhánh nhỏ test ở mức hẹp hơn để tối ưu pipeline. |

**Chiến lược phân tầng hợp lý:** một kịch bản xuyên HTTP–DB–Kafka bảo vệ đường dữ liệu quan trọng nhất, vài test tích hợp service–DB kiểm tra các biến thể nghiệp vụ, và test HTTP client/broker riêng để xác minh contract chi tiết. Chọn độ rộng theo rủi ro thay vì cố gắng đưa mọi nhánh vào một test duy nhất.

## 12. Bài thực hành: lập bộ scenario thành công cho dịch vụ đặt hàng

**Hệ thống:** `OrdersController` nhận POST; `OrderService` ghi `orders` và `outbox`; relay phát `OrderCreated` lên Kafka; consumer cập nhật `order_projection`; `GET /api/orders/{id}` cho phép đọc lại.

### Yêu cầu 1 — thiết kế ba scenario

Hãy mô tả Given–When–Then và điểm quan sát cho các tình huống:

1. **HP-01 — Tạo đơn cơ bản:** một SKU hợp lệ, số lượng 2, kiểm tra POST → DB → projection.
2. **HP-02 — Bảo toàn dữ liệu nhiều dòng:** hai dòng sản phẩm có SKU/số lượng khác nhau; kiểm tra không lẫn field khi lưu và serialize event.
3. **HP-03 — Đọc sau tạo:** tạo đơn, gọi GET theo orderId, kiểm tra response tương ứng với hàng đã commit.

Đối với mỗi scenario, phân biệt **thành phần thật** và **dependency được thay thế**, đặt assertion gắn ID riêng, và thiết kế cleanup phù hợp.

### Yêu cầu 2 — chọn bằng chứng tối thiểu

Điền bảng:

| Scenario | Bằng chứng đồng bộ | Bằng chứng bất đồng bộ | Trường hợp chưa được chứng minh |
|---|---|---|---|
| HP-01 | HTTP 201; row `orders` đúng ID/SKU/quantity | Projection từ consumer đúng `orderId` | Crash giữa commit/publish, duplicate event, tải lớn |
| HP-02 | Các dòng `order_items` đúng thứ tự/ID/quantity theo contract | Message/projection mang đúng từng SKU và số lượng | Out-of-order/retry và schema version khác |
| HP-03 | GET 200 với dữ liệu khớp đơn đã lưu | Không bắt buộc nếu chỉ kiểm tra query sync | Consumer/broker nếu kịch bản không quan sát chúng |

Bảng là gợi ý trả lời; nếu API cho phép item không có thứ tự, **không assert thứ tự** ngoài hợp đồng. Khi mục tiêu là độ chính xác payload, phải quan sát record Kafka trực tiếp hoặc có projection đầy đủ field cần xác minh.

### Yêu cầu 3 — giải thích thất bại

- **HTTP 201 nhưng không thấy row DB:** kiểm tra datasource/schema, transaction, endpoint có dùng fake repository không; xem liệu assert query đúng database và requestId.
- **Row DB có nhưng không xuất hiện projection:** kiểm tra outbox, relay, Kafka topic, consumer group, serializer và consumer exception; xác minh dữ liệu đã commit và listener ready.
- **Projection xuất hiện nhưng sai SKU:** đối chiếu request, row source, event payload và consumer mapper; không kết luận lỗi ở lớp DB trước khi xem ranh giới chuyển dữ liệu.
- **Chỉ flake trên CI:** kiểm tra thời gian khởi động container/topic, vòng đời context, tranh chấp dữ liệu và deadline; dùng log có ID tương quan để định vị.

## 13. Checklist review tình huống luồng thành công

- [ ] Nghiệp vụ thành công có tiêu chí rõ: HTTP response, bản ghi hay trạng thái cuối.
- [ ] Bản đồ dữ liệu nêu được entry point, các thành phần và ranh giới quan trọng.
- [ ] Các dependency bắt buộc cho mục tiêu đều chạy thật; mock/stub được công khai cùng giới hạn bằng chứng.
- [ ] Fixture hợp lệ, được tạo độc lập và có ID riêng cho từng lượt test.
- [ ] Assertion ở ranh giới HTTP kiểm tra status, ID và nội dung cần thiết.
- [ ] Assertion DB đọc dữ liệu sau thao tác đã hoàn tất, gắn đúng ID và các field trọng yếu.
- [ ] Khi có messaging, broker/consumer thật được kiểm tra bằng record hoặc side effect cuối; điều kiện async có timeout rõ ràng.
- [ ] Mỗi kết quả được nối bằng requestId/orderId/eventId hoặc liên hệ nghiệp vụ tương đương.
- [ ] Transaction và cleanup phân biệt JUnit thread, HTTP server và consumer bất đồng bộ.
- [ ] Mục tiêu và giới hạn của test pass được mô tả trung thực; case lỗi/retry được giao cho các test riêng.
- [ ] Test có thể chạy đơn lẻ, chạy cùng suite và trên CI mà không phụ thuộc thứ tự hoặc dữ liệu cũ.

### Câu hỏi tự kiểm tra

**1. HTTP 201 có đủ để chứng minh PostgreSQL đã ghi đúng dữ liệu không?** Không; cần quan sát row đã commit ở đúng database và đối chiếu các trường từ request.

**2. Tại sao test Kafka consumer cần chờ theo điều kiện?** Vì xử lý bất đồng bộ có độ trễ thay đổi; assertion tức thời có thể chạy trước consumer, còn sleep cố định không đáng tin.

**3. Mock publisher có thể đại diện cho một happy path qua broker thật không?** Không. Nó chỉ xác minh lời gọi đến mock, không kiểm tra serialization, broker hoặc consumer.

**4. Vì sao nên dùng `requestId` duy nhất và giữ nguyên qua các lớp?** Để nối bằng chứng từ API, DB và event/projection, tránh dữ liệu cũ và phát hiện mapping sai.

**5. Một test thành công xuyên HTTP–DB–Kafka có chứng minh hệ thống chịu được crash và duplicate event không?** Không. Đây là luồng thành công trong điều kiện test; recovery, retry, idempotency và fault injection cần test riêng.

**Kết luận:** Thiết kế happy path tích hợp tốt bắt đầu từ **đường dữ liệu thật**, chọn một luồng nghiệp vụ có giá trị, xác định các ranh giới cần chạy thật và đặt assertion ở những điểm có thể quan sát. Kết hợp HTTP thực, service/repository, PostgreSQL, Kafka/consumer với fixture, transaction và cách chờ bất đồng bộ đúng sẽ cho bằng chứng cụ thể, tái lập được trên CI và có giới hạn rõ ràng.
