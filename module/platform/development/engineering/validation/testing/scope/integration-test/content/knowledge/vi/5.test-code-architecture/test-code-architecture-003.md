# Giữ điểm vào công khai của thành phần trong đường thực thi

> **Chương:** Kiến trúc mã kiểm thử  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`  
> **Phạm vi:** Thiết kế kiểm thử tích hợp nhằm xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài. Bài học sử dụng JUnit, Spring TestContext, Testcontainers, fixture, transaction và kỹ thuật cô lập dữ liệu để xây dựng test đáng tin cậy trong CI.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Xác định **điểm vào công khai** (*public entry point*) của thành phần theo hợp đồng thực tế, phân biệt với phương thức chỉ mang từ khóa `public` trong Java.
2. Thiết kế integration test bắt đầu từ đúng điểm vào của API, application service, message consumer hoặc adapter, thay vì gọi trực tiếp các bước nội bộ để tạo kết quả mong muốn.
3. Giải thích những cơ chế có thể bị bỏ qua khi test gọi tắt: routing, serialization, validation, authentication, Spring proxy, transaction, messaging acknowledgment và retry.
4. Chọn ranh giới chạy thật, ranh giới cần stub, fixture và oracle phù hợp để test vừa phản ánh hành vi thực vừa chạy ổn định trong CI.
5. Viết và nhận xét các bài test Spring Boot/JUnit/Testcontainers quan sát được kết quả đã commit ở PostgreSQL và hành vi bất đồng bộ của Kafka.
6. Nhận diện trường hợp gọi application service trực tiếp là đúng phạm vi, và trường hợp phải đi qua HTTP hoặc broker để chứng minh hợp đồng bên ngoài.

## 1. Điểm vào công khai là gì?

Một **điểm vào công khai của thành phần** là giao diện được thiết kế để thành phần khác hoặc tác nhân bên ngoài **khởi động một hành vi được hỗ trợ**. Giao diện này có thể là URL HTTP, API của application service, topic/message handler, command endpoint hay hợp đồng của repository/adapter. Khái niệm “công khai” ở đây nói về **hợp đồng sử dụng**, không chỉ về quyền truy cập của phương thức trong ngôn ngữ lập trình.

Ví dụ, một lớp Spring có các phương thức:

```java
@Service
public class OrderApplicationService {
    public OrderResult placeOrder(CreateOrderCommand command) {
        // Điểm vào nghiệp vụ được các thành phần khác sử dụng.
        return doPlaceOrder(command);
    }

    private OrderResult doPlaceOrder(CreateOrderCommand command) {
        // Bước xử lý nội bộ.
        // ...
    }
}
```

Nếu hợp đồng của module là `placeOrder(CreateOrderCommand)`, một integration test giữa module và database có thể gọi phương thức đó qua bean do Spring quản lý. Nó không nên dùng reflection để gọi `doPlaceOrder` và suy ra toàn bộ luồng đặt hàng hoạt động. Với client ngoài hệ thống, hợp đồng có thể là `POST /orders`; test gọi service trực tiếp không thể chứng minh HTTP endpoint đã nhận và xử lý request đúng.

| Thành phần | Điểm vào theo hợp đồng | Cách kích hoạt trong integration test | Điều chỉ kiểm tra nội bộ sẽ bỏ sót |
|---|---|---|---|
| REST API | HTTP method + route + JSON/body/header | HTTP client gửi request tới server test | Routing, JSON binding, filter, status, security |
| Application service/module | Phương thức công khai được hỗ trợ | Gọi bean được inject từ Spring context | Wiring giữa bean, interceptor/AOP nếu tự `new` đối tượng |
| Message consumer | Topic/queue + schema + header/key | Publish message tới broker thật | Deserialization, subscription, offset/ack, retry |
| Scheduled component | Scheduler trigger và job được cấu hình | Kích hoạt qua scheduling infrastructure hoặc test trigger tương đương | Cron/trigger wiring, locking, scheduling transaction |
| HTTP adapter/client | API của adapter, lời gọi HTTP ra ngoài | Gọi adapter bean với HTTP stub server | URL, request body, header, timeout, retry |
| Repository | Interface repository/JDBC operation | Gọi repository bean kết nối DB thật | Mapping, transaction, query, constraint |

**Quy tắc:** Bắt đầu test ở **điểm vào thấp nhất vẫn chứa toàn bộ ranh giới mà mục tiêu kiểm thử muốn chứng minh**. Không bắt mọi bài test đều phải chạy qua REST nếu mục tiêu chỉ là repository. Ngược lại, không kết luận một REST contract hoạt động khi test chỉ gọi application service.

## 2. Vì sao đường thực thi thật quan trọng?

Trong integration test, đầu vào kích hoạt một chuỗi hợp tác giữa nhiều phần. Mỗi phần có thể làm thay đổi dữ liệu, giao dịch, trạng thái hoặc cách lỗi được chuyển thành phản hồi. Khi test “nhảy cóc” vào giữa chuỗi, kết quả có thể vẫn xanh trong khi phần người dùng thực sự đi qua đang lỗi.

Xét một yêu cầu tạo đơn:

```mermaid
flowchart LR
    C["Client HTTP"] -->|"POST /orders"| F["Filter / Security"]
    F --> J["JSON binding / Validation"]
    J --> API["OrderController"]
    API --> S["OrderApplicationService proxy"]
    S --> R["OrderRepository"]
    S --> O["OutboxRepository"]
    R --> DB[("PostgreSQL")]
    O --> DB
    O -.->|"sau commit, publisher riêng"| K[("Kafka")]
```

Ở luồng thực tế, các lỗi có thể xuất hiện tại từng chặng:

- **HTTP và serialization:** sai path, sai content type, field JSON không ánh xạ vào DTO, response thiếu header hoặc trả mã lỗi không đúng.
- **Filter/security:** yêu cầu chưa xác thực vẫn được xử lý, hoặc thiếu quyền nhưng lại vượt qua kiểm tra.
- **Validation:** bean validation không được gọi, thông báo lỗi bị chuyển thành `500` thay vì phản hồi hợp đồng.
- **Spring dependency injection/proxy:** bean bị wire nhầm, advice `@Transactional`, `@Validated` hoặc retry không chạy theo cấu hình mong đợi.
- **Persistence:** SQL dialect, migration, unique constraint, isolation và commit khác giả định.
- **Outbox/messaging:** tạo order mà không ghi event; đánh dấu publish thành công khi broker chưa nhận; consumer nhận lại event và tạo tác dụng phụ trùng.

### Một cặp test có kết luận khác nhau

**Test gọi tắt vào giữa luồng:**

```java
// Minh họa: chỉ kiểm tra logic service, không kiểm tra REST contract.
OrderResult result = orderService.placeOrder(command);
assertThat(result.orderId()).isNotNull();
```

**Test đi qua điểm vào REST:**

```java
// Minh họa: gửi HTTP thật vào ứng dụng đang chạy cổng ngẫu nhiên.
ResponseEntity<OrderResponse> response =
    http.postForEntity("/orders", requestBody, OrderResponse.class);

assertThat(response.getStatusCode()).isEqualTo(HttpStatus.CREATED);
assertThat(response.getBody().orderId()).isNotNull();
```

Test đầu tiên có thể hoàn toàn đúng khi mục tiêu là **service contract**. Test thứ hai cần thiết khi muốn chứng minh **client thực sự gửi HTTP và ứng dụng xử lý hợp đồng request/response**. Để chứng minh ghi DB, cả hai còn cần assertion trên trạng thái lưu trữ hoặc tác dụng phụ quan sát được; chỉ có `orderId` trong kết quả chưa đủ.

## 3. Chọn điểm vào theo mục tiêu và ranh giới

Trước khi viết code, hãy hoàn thành câu: “Khi **tác nhân X** sử dụng **giao diện Y**, hệ thống phải tạo **kết quả Z**, được quan sát tại **nơi W**.”

| Mục tiêu kiểm thử | Điểm vào phù hợp | Phần nên chạy thật | Bằng chứng kết quả |
|---|---|---|---|
| JSON validation và HTTP status | `POST /orders` | Controller, binding, validator, service liên quan | Status/body lỗi; không có dữ liệu được ghi |
| Quy tắc nghiệp vụ và transaction của module | `OrderApplicationService.placeOrder` qua Spring bean | Service, repository, PostgreSQL | Order + outbox commit/rollback đúng |
| Unique constraint và mapping JPA | `OrderRepository.save`/`findBy...` | JPA/repository, PostgreSQL | Constraint lỗi đúng; dữ liệu đọc lại đúng |
| HTTP adapter xử lý timeout | `InventoryGateway.check` | HTTP client thật, cấu hình timeout; stub HTTP server | Request tới stub, lỗi/retry/response mapping |
| Kafka consumer thực sự đọc sự kiện | Topic `orders.created` | Serializer, broker, listener, persistence consumer | Side effect sau khi consumer xử lý |
| Phối hợp nhiều service | REST/sự kiện được tài liệu hóa ở biên hệ thống | Các service và dependency liên quan | Trạng thái cuối của hành trình xuyên service |

Chỉ giữ **đúng những phụ thuộc cần thật** để chứng minh giả thuyết lỗi. Nếu mục tiêu là transaction PostgreSQL, có thể dùng HTTP stub cho dịch vụ Inventory. Nếu mục tiêu là giao thức HTTP client, có thể thay backend nghiệp vụ ngoài bằng WireMock. Nếu mục tiêu là Kafka serialization và listener, một lời gọi trực tiếp đến phương thức `onMessage` là không đủ.

### Ba câu hỏi kiểm tra đường đi

1. **Ai là người gọi thật?** Browser gọi REST, module khác gọi bean, broker gọi listener, hay scheduler gọi job?
2. **Thành phần nào phải được thực thi để kết luận có giá trị?** Ví dụ endpoint cần cả routing, binding, validation, service, persistence; listener cần broker, deserializer, consumer container.
3. **Có đường tắt nào trong test vô tình né được lỗi?** Test tự insert row thay API; gọi private helper; gọi listener như Java method; mock luôn repository nhưng kết luận về transaction.

## 4. Thiết kế test đi qua REST endpoint thật

Giả sử ứng dụng Spring Boot có hợp đồng minh họa:

- `POST /orders` nhận `clientRequestId` (khóa idempotency), `customerId`, `sku` và `quantity`.
- Với dữ liệu hợp lệ, API trả `201 Created` cùng `orderId`; PostgreSQL ghi một row `orders` và một row `outbox_events` trong cùng transaction.
- `quantity` phải lớn hơn 0; request sai trả `400 Bad Request` và không tạo order.
- Khi Kafka tạm ngừng, row outbox đã commit vẫn còn để publisher gửi lại sau; vì vậy response HTTP không đồng nghĩa event đã được consumer nhận.

Các field và trạng thái trên là **giả định giảng dạy**. Để chạy trên một dự án thực, hãy thay theo hợp đồng, migration, kiểu khóa và fixture của dự án đó.

### Ví dụ JUnit + Spring TestContext + PostgreSQL Testcontainers

```java
import com.fasterxml.jackson.databind.JsonNode;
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

import java.util.Map;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrderHttpEntryPointIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_it")
            .withUsername("it")
            .withPassword("it");

    @DynamicPropertySource
    static void registerDatabase(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;

    @Test
    void validHttpRequest_createsOrderAndOutboxEvent() {
        String clientRequestId = "it-" + UUID.randomUUID();
        var request = Map.of(
            "clientRequestId", clientRequestId,
            "customerId", "customer-01",
            "sku", "BOOK-001",
            "quantity", 2
        );

        ResponseEntity<JsonNode> response =
            http.postForEntity("/orders", request, JsonNode.class);

        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.CREATED);
        assertThat(response.getBody()).isNotNull();
        UUID orderId =
            UUID.fromString(response.getBody().path("orderId").asText());

        Long orders = jdbc.queryForObject(
            "SELECT COUNT(*) FROM orders " +
            "WHERE id = ? AND client_request_id = ? " +
            "AND sku = ? AND quantity = ?",
            Long.class, orderId, clientRequestId, "BOOK-001", 2
        );
        Long outboxEvents = jdbc.queryForObject(
            "SELECT COUNT(*) FROM outbox_events " +
            "WHERE aggregate_id = ? AND event_type = ?",
            Long.class, orderId, "OrderCreated"
        );

        assertThat(orders).isEqualTo(1L);
        assertThat(outboxEvents).isEqualTo(1L);
    }

    @Test
    void invalidQuantity_returns400_withoutPersistingOrder() {
        String clientRequestId = "it-" + UUID.randomUUID();
        var request = Map.of(
            "clientRequestId", clientRequestId,
            "customerId", "customer-01",
            "sku", "BOOK-001",
            "quantity", 0
        );

        ResponseEntity<String> response =
            http.postForEntity("/orders", request, String.class);

        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.BAD_REQUEST);
        Long orders = jdbc.queryForObject(
            "SELECT COUNT(*) FROM orders WHERE client_request_id = ?",
            Long.class, clientRequestId
        );
        assertThat(orders).isZero();
    }
}
```

**Các giả thiết để chuyển mẫu thành test chạy được:** dự án có endpoint, DTO, schema/migration đúng như mô tả; `BOOK-001` hợp lệ; nếu có lời gọi Inventory API, cần thiết lập một HTTP stub trả đủ hàng; dependencies của Spring Boot Test, Spring JDBC, JUnit 5, AssertJ và Testcontainers đã được thêm vào cấu hình build; môi trường CI cung cấp container runtime tương thích.

### Đường thực thi và oracle của ví dụ

1. `TestRestTemplate` gửi HTTP thật vào server ở cổng ngẫu nhiên: test đi qua routing, JSON binding, validation, controller và phần xử lý được cấu hình.
2. Spring TestContext khởi tạo application context; `@DynamicPropertySource` cấu hình datasource tới PostgreSQL chạy trong Testcontainers.
3. `JdbcTemplate` quan sát **dữ liệu sau request**, vì response và hai row đã lưu là các bằng chứng độc lập hơn việc chỉ assert DTO.
4. `clientRequestId` được tạo riêng cho từng test, tránh kết luận nhầm dựa trên dữ liệu của bài test khác.
5. Test thành công **không tự chứng minh** rollback nếu ghi outbox lỗi, Kafka publish, retry/idempotency hay behavior production; các đường đó cần bài test riêng.

Để test validation kết luận cả “không có outbox”, event schema cần một **correlation key** truy vấn được (`clientRequestId` hoặc một khóa gắn với request). Nếu chỉ truy vấn `orders` mà không kiểm tra được outbox, kết luận được hỗ trợ mới là “không tạo order”, chưa phải “không có tác dụng phụ nào”.

### Kiểm tra security và hợp đồng HTTP khi cần

Nếu endpoint yêu cầu xác thực, test phải gửi token/session hoặc credentials qua HTTP như client thật. Một test chỉ gọi `OrderController.createOrder(...)` trực tiếp **không đi qua security filter chain**. Hãy có ít nhất những case theo hợp đồng: chưa xác thực → `401`, không đủ quyền → `403` và request hợp lệ có quyền → thành công. Mã phản hồi ở đây là quy ước thường gặp; ứng dụng cụ thể có thể có hợp đồng khác.

Không sử dụng mock security context để kết luận cơ chế xác thực HTTP toàn tuyến đã hoạt động nếu chính luồng filter/token đang là mục tiêu của test; mock authentication phù hợp hơn với bài test logic authorization ở tầng hẹp.

## 5. Khi điểm vào là application service công khai

Không phải mọi integration test đều cần web server. Nếu hợp đồng giữa hai module là `OrderApplicationService.placeOrder(...)`, gọi **bean do Spring cung cấp** là điểm vào đúng của module. Điều này cho phép một test nhỏ hơn, có thể chẩn đoán lỗi persistence/transaction rõ hơn một full HTTP test.

```java
@SpringBootTest
class OrderServiceTransactionIT {

    @Autowired OrderApplicationService orders;
    @Autowired JdbcTemplate jdbc;

    @Test
    void placeOrder_writesOrderAndOutbox() {
        String requestId = "service-" + UUID.randomUUID();
        var command = new CreateOrderCommand(
            requestId, "customer-01", "BOOK-001", 2
        );

        OrderResult result = orders.placeOrder(command);

        assertThat(result.orderId()).isNotNull();
        // Tiếp tục query orders/outbox trên DB thật để xác minh commit.
    }
}
```

Đoạn ngắn này là **minh họa cấu trúc test**; `OrderApplicationService`, `CreateOrderCommand`, `OrderResult` và cấu hình datasource là API giả định của ứng dụng. Để thực thi cần tích hợp database thật (chẳng hạn Testcontainers), fixture, migration và assertion đầy đủ.

**Vì sao inject bean quan trọng?** Trong Spring, các cơ chế như `@Transactional`, method validation hoặc retry có thể được thực hiện qua proxy/advice. Tự tạo `new OrderApplicationService(...)` có thể bypass cơ chế Spring dù logic Java vẫn chạy. Ngay cả khi inject bean, cần hiểu **self-invocation**: một phương thức trong cùng object gọi một phương thức khác qua `this` thường không đi qua proxy kiểu Spring AOP, nên advice đặt ở phương thức nội bộ có thể không được áp dụng như kỳ vọng.

**Giới hạn:** gọi application service không xác minh route HTTP, request body deserialization, servlet filter hay HTTP status mapping. Đặt tên test và báo cáo kết quả theo **ranh giới service → database**, tránh gọi nó là “REST endpoint integration test”.

## 6. Khi điểm vào là message: publish qua broker

Một message listener có thể trông như một phương thức công khai:

```java
@KafkaListener(topics = "orders.created", groupId = "notifications")
public void handle(OrderCreatedEvent event) {
    // Xử lý event và lưu kết quả.
}
```

Gọi `handler.handle(event)` trực tiếp **không đi qua Kafka**. Cách đó có thể dùng làm unit test xử lý event, nhưng không kiểm chứng consumer group, topic, key, deserializer, listener container, acknowledgment, retry hoặc giao lại message.

Khi mục tiêu là tích hợp messaging, kích hoạt qua topic:

```mermaid
flowchart LR
    T["Test producer"] -->|"OrderCreated / eventId"| K[("Kafka Testcontainers")]
    K -->|"Deserializer + listener container"| L["Notification listener"]
    L --> DB[("Notification DB")]
    DB --> A["Test assertion: 1 effect theo eventId"]
```

Ví dụ các dòng chính của một test sau khi đã khởi tạo Spring context, Kafka Testcontainers, serializer/consumer và schema event:

```java
String eventId = UUID.randomUUID().toString();
OrderCreatedEvent event = new OrderCreatedEvent(
    eventId, orderId, customerId
);

kafkaTemplate.send("orders.created", orderId.toString(), event)
    .get(10, TimeUnit.SECONDS);

await().atMost(Duration.ofSeconds(15)).untilAsserted(() -> {
    assertThat(notificationRepository.countByEventId(eventId))
        .isEqualTo(1L);
});
```

`kafkaTemplate`, `notificationRepository`, `orderId` và `customerId` trong đoạn minh họa được chuẩn bị bởi fixture; `await()` đến từ Awaitility. `Future.get(...)` xác nhận phần gửi theo cách producer được cấu hình, **không đồng nghĩa consumer đã hoàn tất**. Assertion polling sau đó kiểm chứng side effect mà consumer tạo ra.

Để kiểm tra **idempotency**, gửi lại **cùng `eventId`** và chờ bằng chứng consumer đã xử lý hoặc từ chối lần giao lại theo cơ chế quan sát được; rồi xác nhận chỉ một tác dụng phụ logic. Đếm ngay sau lần publish thứ hai mà chưa biết consumer đã đọc nó có thể cho test xanh giả.

### Giao nhận và retry là một phần của ranh giới

Kiểm thử nên xác định rõ giả định giao nhận:

- Khi consumer ném exception trước khi ack/commit offset, hệ thống retry hoặc chuyển dead-letter theo chính sách nào?
- Nếu processing thành công nhưng crash trước ack, liệu event có được giao lại? Ứng dụng có khóa idempotency hoặc unique constraint không?
- Nếu topic có nhiều partition, liệu key có giữ những message cần thứ tự trong cùng partition không?
- Khi message có `schemaVersion` không được hỗ trợ, listener từ chối/ghi lỗi ra sao?

Những hành vi này không thể được kết luận chỉ từ một phương thức listener được gọi trực tiếp. Một integration test qua broker thật nên dùng key/event ID riêng, topic hoặc consumer group được cô lập phù hợp và polling có timeout. Khi môi trường dùng Kafka Testcontainers, cần cấu hình bootstrap server đúng container để cả test producer và Spring consumer cùng truy cập.

## 7. Có thể stub phụ thuộc ngoài mà vẫn giữ đường đi thật

“Giữ điểm vào công khai” **không có nghĩa mọi dependency của thế giới bên ngoài đều phải chạy thật trong mọi test**. Mục đích là giữ nguyên **đường thực thi có liên quan đến ranh giới đang đánh giá**.

Ví dụ kiểm thử `InventoryGateway` phải dùng HTTP client thật của ứng dụng, nhưng Inventory provider có thể được thay bằng WireMock/HTTP stub có kiểm soát:

```mermaid
flowchart LR
    Test["Test gọi public API hoặc gateway"] --> S["Spring bean thật"]
    S --> C["HTTP client thật"]
    C --> W["WireMock / HTTP stub"]
    S --> DB[("PostgreSQL thật nếu thuộc phạm vi")]
```

Với cách này, test có thể kiểm tra URL, HTTP method, header, JSON serialization, timeout, lỗi `429/503` và retry có giới hạn. Nếu mock thẳng `InventoryGateway.checkAvailability()` rồi assert giá trị trả về, test **không chứng minh** HTTP adapter hoạt động.

| Ranh giới mục tiêu | Nên chạy thật | Phụ thuộc có thể thay thế | Điều chưa được chứng minh |
|---|---|---|---|
| REST contract của Orders API | HTTP server, controller, binding, validation | Inventory API bằng stub | Khả năng tương thích với provider thật |
| Order transaction | Spring service, repository, PostgreSQL | Email/Inventory nếu không thuộc transaction | Kafka publish, xử lý trên hệ thống ngoài |
| HTTP adapter của Inventory | HTTP client, serialization, error handler | Inventory provider bằng stub HTTP | TLS/auth/rate limit hoặc hành vi provider ngoài đời |
| Kafka consumer | Broker, deserializer, listener, persistence nếu cần | Email provider bằng HTTP stub | Email thực sự được gửi ngoài sandbox |
| Logic tính giá trong domain | Domain class/function | Mock collaborator khi hợp lý | HTTP/DB/Kafka, cấu hình Spring |

**Vị trí thay thế dependency là quan trọng:** Stub **phía ngoài ranh giới** để giữ đoạn cần chứng minh chạy thật. Không stub cả chính adapter hoặc service đang là đối tượng kiểm thử.

Trong một hệ thống microservice, có thể dùng contract test để bổ sung bảo đảm provider–consumer và một số bài sandbox test có chọn lọc. Test HTTP adapter với stub không tự chứng minh hệ thống provider thật đang hoạt động hay tuân đúng tất cả phiên bản hợp đồng.

## 8. Tổ chức mã test để không vô tình tạo đường tắt

Một kiến trúc mã kiểm thử dễ bảo trì thường phân chia:

1. **Fixture / Given:** tạo dữ liệu ban đầu và trạng thái dependency cần thiết.
2. **Driver / When:** kích hoạt **đúng điểm vào công khai** đã chọn.
3. **Assertions / Then:** quan sát response, DB, broker hoặc side effect qua ranh giới thích hợp.
4. **Infrastructure setup:** Testcontainers, Spring context, stub server và cấu hình kết nối.

Ví dụ trình tự:

```text
Given:
  - clientRequestId riêng cho test
  - sản phẩm BOOK-001 đã được fixture cho phép đặt
  - PostgreSQL container và migration đã sẵn sàng
When:
  - HTTP POST /orders bằng test HTTP client
Then:
  - 201 Created, orderId hợp lệ
  - orders có đúng 1 row cho clientRequestId
  - outbox_events có đúng 1 OrderCreated cho orderId
```

### Fixture được phép thao tác trực tiếp ở đâu?

Fixture **có thể** ghi SQL hoặc gọi repository để dựng dữ liệu **trước khi** kích hoạt hành vi, nếu thao tác đó không chính là thứ mà test đang chứng minh. Ví dụ insert SKU có sẵn để thử `POST /orders` là setup hợp lý. Nhưng tự insert `orders`, rồi gọi riêng outbox publisher, sau đó tuyên bố “API tạo đơn và outbox đúng” là **đi vòng qua hành vi cần kiểm tra**.

Phân biệt hai loại thao tác:

- **Setup:** dựng tiền điều kiện mà test cần để chạy ổn định, có dấu vết rõ ràng.
- **Act:** chỉ **một đường thực thi chính** bắt đầu ở public entry point của thành phần được kiểm tra.

Cleanup và assertion có thể dùng đường quan sát nội bộ (SQL query) khi mục tiêu là kiểm chứng dữ liệu đã ghi. Cách đọc DB không biến test thành “bypass” vì **hành vi cần kiểm tra vẫn được kích hoạt qua điểm vào đúng**. Tuy nhiên không nên đọc trực tiếp database của một hệ thống ngoài nếu đó không phải hợp đồng truy cập được hỗ trợ.

### Tránh helper che mất ý nghĩa test

Tên helper nên nói rõ nó làm gì:

```java
// Setup: tạo fixture, không phải hành vi đang được kiểm chứng.
fixtures.productAvailable("BOOK-001");

// Act: đường thực thi chính qua public entry point.
OrderResponse response = orderApiClient.createOrder(request);

// Assert: kết quả có thể quan sát qua HTTP và persistence.
assertions.orderCreated(response, request.clientRequestId());
```

Những helper trên là **mã minh họa cho thiết kế test**, không phải API thư viện mặc định. Nếu `orderApiClient.createOrder` chỉ gọi `OrderService.placeOrder` trong cùng JVM, tên “ApiClient” có thể gây hiểu nhầm là đang test REST. Driver phải dùng đúng giao thức mà tên test tuyên bố.

## 9. Transaction, AOP và những chỗ dễ lệch khi test Spring

Giữ public entry point quan trọng đặc biệt khi Spring thêm hành vi ở proxy hoặc infrastructure. Hãy phân biệt bốn trường hợp:

| Cách kích hoạt | Điều kiện được thực thi | Rủi ro nếu kết luận quá rộng |
|---|---|---|
| `new OrderService(...)` | Logic Java do test dựng, không tự có Spring advice | `@Transactional`/`@Retryable`/DI có thể không chạy |
| Gọi bean `@Autowired OrderService` | Bean/proxy Spring và collaborator thật theo context | Không chứng minh HTTP routing/filter nếu không có HTTP |
| Gọi trực tiếp `@RestController` method | Logic controller và collaborator được gọi trực tiếp | Bỏ qua HTTP binding, security filter, response converter |
| Gửi HTTP tới `RANDOM_PORT` | Servlet web path, bean/proxy và downstream theo cấu hình | Chưa chứng minh broker/ngoại hệ nếu stub hoặc chưa tham gia |

### Transaction của test khác transaction của server

Trong Spring TestContext, `@Transactional` đặt trên test thường tạo một **test-managed transaction** và tự rollback sau test. Điều này hữu ích cho các bài repository được gọi trong cùng thread. Nhưng khi `TestRestTemplate` gọi server qua `RANDOM_PORT`, request được xử lý trong **server thread** và có thể commit transaction độc lập. Rollback trong test thread **không xóa dữ liệu server đã commit**.

Vì vậy:

- Không dựa vào `@Transactional` của test để cleanup dữ liệu do REST call tạo ra.
- Dùng request/correlation ID riêng cho từng ca và truy vấn dữ liệu theo chính ID đó.
- Dùng database/schema riêng hoặc cleanup có kiểm soát khi cần; tránh `TRUNCATE` tài nguyên chung lúc test đang chạy song song.
- Khi kiểm tra rollback nghiệp vụ, kích hoạt lỗi **trước commit tại đường thực thi cần kiểm tra**; xác minh dữ liệu sau khi request kết thúc bằng một truy vấn độc lập.

Nếu outbox publisher chạy bất đồng bộ, có thể cần tắt hoặc cấu hình an toàn cơ chế publish trong test chỉ tập trung transaction, để event không bị consumer khác xử lý khiến assertion khó dự đoán. Khi làm vậy, ghi rõ rằng **phần messaging chưa được chứng minh**.

### Self-invocation và advice

Nếu một service có phương thức ngoài `placeOrder` gọi `this.persistOrder(...)`, còn `@Transactional` chỉ đặt trên `persistOrder`, lời gọi nội bộ có thể không đi qua Spring proxy. Một test chỉ gọi `persistOrder` trực tiếp từ ngoài bean có thể xanh vì đi qua proxy, trong khi luồng `placeOrder` thật lại không áp dụng transaction như mong đợi.

Do đó, khi mục tiêu là giao dịch của luồng đặt hàng, **gọi điểm vào mà sản phẩm thực sự dùng** và gây lỗi tại đúng bước giao dịch. Không “chữa” test bằng cách gọi thẳng phương thức được annotate để tạo kết quả xanh.

## 10. Các phản ví dụ và cách sửa

| Phản ví dụ | Vì sao chưa chứng minh tích hợp mong muốn | Cách sửa |
|---|---|---|
| Dùng reflection gọi private method tạo đơn | Bỏ qua interface và điều phối phía trên | Gọi public application service hoặc HTTP API đúng mục tiêu |
| Tự `new` Spring service có `@Transactional` | Không kiểm tra Spring proxy và cấu hình bean | Inject bean từ Spring context và kết nối DB thật |
| Test gọi `controller.createOrder(dto)`, tuyên bố REST pass | Không qua JSON converter, filter, HTTP route/status | Gửi HTTP qua TestRestTemplate/WebTestClient phù hợp |
| Dùng H2 để kết luận SQL PostgreSQL production đúng | Dialect, schema, constraint có thể khác | Chạy PostgreSQL Testcontainers nếu DB là ranh giới cần chứng minh |
| Gọi `listener.handle(event)` trực tiếp, tuyên bố Kafka pass | Không qua topic, deserializer, ack/retry | Publish tới broker thật, assert side effect của consumer |
| Chỉ `verify(repository.save(...))` | Không xác minh dữ liệu được commit hoặc constraint | Query DB sau request; thêm failure path rollback |
| Tự insert order để test “create order API” | Đường tạo đơn của API bị bỏ qua | Gọi `POST /orders`; chỉ dùng SQL cho fixture không thuộc hành vi cần test |
| Test `@Transactional` qua HTTP nhưng nghĩ sẽ rollback | Server transaction khác test thread | Dữ liệu riêng/cleanup; đo trạng thái sau commit |
| Chờ Kafka bằng `Thread.sleep(1000)` | Phụ thuộc tốc độ máy/CI, có thể false negative | Poll kết quả theo điều kiện với timeout |
| Dùng mock gateway khi mục tiêu là HTTP timeout | Không kiểm chứng HTTP client thật | HTTP stub server, cấu hình URL/timeout và kiểm tra retry |

**Ngoại lệ hợp lý:** một test **đơn vị** được phép gọi private logic qua interface đã tách ra, sử dụng mocks, hoặc gọi handler như Java method nếu chỉ đánh giá logic của handler. Vấn đề không nằm ở công cụ mà ở việc **kết luận vượt quá phần thực tế đã được thực thi**.

## 11. Bảo đảm test ổn định khi đi qua điểm vào thật

Test có nhiều thành phần thật dễ gặp race condition hoặc phụ thuộc trạng thái. Không nên giảm giá trị kiểm chứng bằng cách gọi tắt để né sự bất ổn; hãy thiết kế **cô lập, readiness và oracle** đúng:

| Mối nguy CI | Cách tổ chức test |
|---|---|
| Hai test cùng dùng `clientRequestId` | Dùng UUID riêng; verify theo correlation ID |
| Test dùng chung database hoặc topic | Database/schema/topic/group riêng ở mức cần thiết, hoặc cleanup tuần tự có kiểm soát |
| Kafka consumer xử lý chậm | Poll side effect có timeout; log `eventId`, không ngủ thời lượng cố định |
| PostgreSQL chưa sẵn sàng/migration chưa chạy | Để container readiness và migration kết thúc trước khi Act |
| Dịch vụ ngoài không ổn định | Dùng HTTP stub với response/timeouts định trước cho adapter tests |
| Test không biết producer/consumer nào tạo row | Correlation key, event ID riêng, assertion dữ liệu chính xác |
| Spring context cache dùng lại sau khi container lớp trước đã dừng | Quản lý lifecycle container phù hợp lifecycle của context/suite |
| Retry che giấu lỗi | Kiểm tra retry count, timeout và kết quả cuối theo chính sách; không retry test vô hạn |

Ghim phiên bản image/database phù hợp, đảm bảo cùng migration, ghi log server và container khi test thất bại. Nếu authentication, feature flag hoặc endpoint path thay đổi, test nên bộc lộ sự thay đổi qua điểm vào công khai. Nếu bài test chỉ truy cập phương thức nội bộ, thay đổi breaking contract có thể đi qua CI mà không bị phát hiện.

### Khi nào nên tách các test?

Một suite chỉ cần một số bài **HTTP → service → PostgreSQL** đại diện cho hợp đồng công khai, kết hợp nhiều bài repository/service nhỏ hơn để kiểm tra các failure path cụ thể, và những bài **Kafka → consumer** tập trung messaging. Cách tổ chức theo ranh giới vừa giảm thời gian chạy CI vừa giúp biết chính xác lỗi nằm ở đâu.

Đặt tên test theo **điểm vào + điều kiện + kết quả quan sát**, ví dụ:

- `postOrders_withValidRequest_commitsOrderAndOutbox`;
- `placeOrder_whenOutboxInsertFails_rollsBackOrder`;
- `ordersCreated_whenEventRedelivered_doesNotDuplicateNotification`.

Nhìn tên phải đoán được ranh giới đang được chứng minh. Không dùng “`endToEnd`” cho bài chỉ khởi tạo controller với một repository mock.

## 12. Thực hành: thiết kế lại test đang đi đường tắt

**Bối cảnh:** Dịch vụ thanh toán cung cấp `POST /payments`. Controller parse request, kiểm tra authorization, gọi `PaymentApplicationService`, ghi PostgreSQL và tạo `PaymentAuthorized` trong outbox. Publisher đẩy event lên Kafka; consumer đối soát trạng thái thanh toán.

Đội hiện có ba test:

```java
// Test A: tự tạo service, chỉ kiểm tra có mã thanh toán.
PaymentService service = new PaymentService(mockRepository);
assertThat(service.create(command).id()).isNotNull();

// Test B: gọi controller như một phương thức Java.
assertThat(controller.createPayment(dto).getStatusCode())
    .isEqualTo(HttpStatus.CREATED);

// Test C: gọi listener trực tiếp.
paymentListener.handle(event);
verify(reconciliationRepository).save(any());
```

Các ví dụ trên là pseudocode để đánh giá thiết kế; không giả định các lớp/cấu hình đã tồn tại trong dự án.

### Yêu cầu

1. Với **Test A**, xác định bằng chứng thu được và vì sao chưa chứng minh transaction. Chọn một **application-service integration test** sử dụng Spring bean + PostgreSQL Testcontainers, gây lỗi ghi outbox và xác minh **không commit payment**.
2. Với **Test B**, thay driver bằng HTTP client gửi `POST /payments` tới server test ở cổng ngẫu nhiên. Thử request thiếu quyền và request hợp lệ; xác minh status, response body và row đã commit.
3. Với **Test C**, đưa Kafka Testcontainers vào phạm vi, publish event qua topic, chờ side effect theo `eventId` và gửi lại event để kiểm tra idempotency.
4. Với mỗi test mới, ghi rõ **Given**, **When (public entry point)**, **Then (oracle)**, dependency thật, dependency stub, fixture và điều test chưa chứng minh.
5. Tạo ID riêng cho payment/event; nêu chiến lược cleanup và chờ bất đồng bộ để các bài chạy lại, chạy song song được trong CI.

### Mẫu đáp án định hướng

| Test | Điểm vào | Phần thật | Oracle quan trọng | Giới hạn |
|---|---|---|---|---|
| A cải tiến | `PaymentApplicationService.authorize` qua Spring bean | Service/proxy + PostgreSQL | Không tồn tại payment/outbox khi transaction thất bại | Chưa kiểm tra HTTP auth/serialization |
| B cải tiến | `POST /payments` qua HTTP | Filter, controller, service, PostgreSQL | `401/403` nếu thiếu quyền theo hợp đồng; `201` + payment row khi hợp lệ | Chưa chứng minh Kafka publish |
| C cải tiến | Kafka topic `payments.authorized` | Broker, serializer, listener, consumer persistence | Một kết quả đối soát cho một `eventId` sau cả hai lần publish | Chưa chứng minh provider thanh toán bên ngoài |

Người đánh giá cần chỉ ra **đường thực thi của Act**. Nếu setup ghi thẳng payment vào DB để test API mà không gửi HTTP, bài test không đạt mục tiêu B. Nếu chỉ assert method call của listener, bài test không đạt mục tiêu C.

## 13. Checklist review kiến trúc mã integration test

- [ ] Mục tiêu test nêu rõ hợp đồng cần chứng minh và **tác nhân gọi thật**.
- [ ] Lệnh **Act** bắt đầu tại public entry point theo đúng giao thức hoặc interface của ranh giới mục tiêu.
- [ ] Test không gọi tắt vào private/internal helper làm bỏ qua routing, validation, AOP, transaction hay message infrastructure cần kiểm chứng.
- [ ] Component/dependency cần thật đã được chạy thật; mock/stub chỉ thay ở ranh giới có chủ đích.
- [ ] Nếu Spring proxy là một phần của hành vi, test sử dụng bean do Spring quản lý.
- [ ] Nếu kiểm tra REST, test gửi HTTP và quan sát status/header/body đúng hợp đồng.
- [ ] Nếu kiểm tra database, test dùng schema/migration và loại DB tương ứng; assertion quan sát dữ liệu sau commit.
- [ ] Nếu kiểm tra messaging, test publish/consume qua broker và quan sát side effect, retry/ack khi thuộc phạm vi.
- [ ] Fixture dựng tiền điều kiện, **không thay thế hành vi đang được kiểm tra**.
- [ ] Test dùng correlation ID/fixture riêng, chờ bất đồng bộ có timeout và cleanup phù hợp CI.
- [ ] Tên test và báo cáo nêu rõ những điều **được chứng minh** và **chưa được chứng minh**.

**Ghi nhớ:** Trong integration test, điểm vào công khai là nơi hành vi thật bắt đầu từ góc nhìn của bên sử dụng thành phần. Giữ điểm đó trong đường thực thi giúp bài test quan sát được đúng hợp đồng và cơ chế tích hợp đang phục vụ người dùng hoặc hệ thống khác. Chọn ranh giới đủ thật, kích hoạt qua giao diện được hỗ trợ và kiểm tra kết quả tại nơi có thể quan sát: đó là nền tảng của bộ integration test có giá trị và ổn định trong CI.
