# Bổ sung cấu hình cần thiết mà không vô tình nạp toàn bộ ứng dụng

## 1. Bài toán: thiếu một bean, vì sao cả ứng dụng lại được khởi động?

Trong một kiểm thử controller, bạn chỉ muốn xác minh `POST /orders` với `quantity=0` trả HTTP 400. Test dùng `@WebMvcTest`, nhưng controller phụ thuộc `OrderService` và Spring báo `NoSuchBeanDefinitionException`. Cách chữa nhanh là chuyển sang `@SpringBootTest` hoặc thêm `@Import(ProductionApplicationConfig.class)` để hết lỗi.

Test có thể xanh, nhưng Spring có thể khởi tạo luôn datasource, Kafka consumer, scheduler, HTTP client hoặc migration không liên quan. Khi đó ca kiểm tra validation lại fail vì broker chưa lên hoặc scheduled job đụng dữ liệu test khác. Đây là dấu hiệu **cấu hình đã làm nở phạm vi kiểm thử**.

Trong module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**, người học thiết kế kiểm thử tích hợp xác minh tương tác thật giữa API, service, database, messaging và dependency bên ngoài. Công cụ thực hành gồm **JUnit 5, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu** để bộ test ổn định trên CI. Bài thuộc chương **Spring Boot và test slice** này trả lời câu hỏi:

> Làm sao cung cấp đúng cấu hình còn thiếu cho một test slice mà không kéo theo toàn bộ đồ thị bean của ứng dụng?

Sau bài học, bạn có thể:

- Chọn slice phù hợp cho MVC, JPA, JSON, JDBC và HTTP client.
- Phân biệt bean được slice cố ý load với bean bị loại khỏi scope.
- Bổ sung collaborator nhỏ bằng `@Import`, `@TestConfiguration`, `@Bean` hoặc mock boundary đúng chỗ.
- Kết hợp Testcontainers mà không biến mọi test thành `@SpringBootTest`.
- Kiểm tra scope của context, transaction boundary, trạng thái fixture và những rủi ro trên CI.
- Xác định khi nào phải dùng full integration test thay vì tiếp tục mở rộng slice.

**Nguyên tắc:** nếu một slice báo thiếu bean, hãy xác định **bean thuộc hợp đồng đang kiểm tra hay thuộc phần còn lại của hệ thống** trước khi bổ sung cấu hình.

## 2. Ví dụ xuyên suốt: ứng dụng Order

Giả sử ứng dụng Spring Boot có luồng:

1. `POST /orders` đến `OrderController`, được validate và chuyển tới `OrderService`.
2. Service ghi `orders` và `outbox_events` trong một transaction PostgreSQL.
3. Publisher gửi `order.created` lên Kafka.
4. `ReservationConsumer` gọi Inventory HTTP API để giữ hàng.
5. Consumer cập nhật trạng thái đơn thành `CONFIRMED` hoặc `REJECTED`.

```mermaid
flowchart LR
    CL["HTTP client"] --> C["OrderController"]
    C --> S["OrderService"]
    S --> DB[("PostgreSQL")]
    S --> O["Outbox"]
    O --> K[("Kafka")]
    K --> RC["ReservationConsumer"]
    RC --> I["Inventory HTTP"]
    RC --> DB
```

Ứng dụng thực tế còn có `SecurityFilterChain`, `@ControllerAdvice`, JSON modules, scheduled publishers, exception mappers, database migrations và nhiều bean `@Configuration`. **Không một test nào tự động cần tải tất cả chúng.**

| Mục tiêu | Ranh giới cần thật | Ranh giới có thể thay thế hoặc bỏ qua |
| --- | --- | --- |
| Event JSON đúng schema | Jackson/serializer/module của event | HTTP server, DB, Kafka |
| POST thiếu SKU trả 400 | Spring MVC, JSON, validation, filter thích hợp | OrderService có thể mock; DB/Kafka không cần |
| Unique constraint hoạt động | Hibernate/JPA, PostgreSQL và schema thật | Controller, Kafka, Inventory |
| HTTP client xử lý lỗi 503 | HTTP client và fake HTTP response/stub | Controller, outbox, broker |
| Order/outbox ghi atomic | Service, transaction, repository, PostgreSQL | Publisher/Kafka nếu không thuộc scope |
| Toàn flow API → Kafka → Inventory → DB | Các thành phần/protocol tương ứng chạy thật | Inventory bên ngoài có thể dùng HTTP stub |

**Slice vẫn có thể là integration test ở phạm vi hẹp.** Nó kiểm tra sự cộng tác giữa framework và các thành phần thuộc một boundary, nhưng không hứa chứng minh đường đi toàn hệ thống.

## 3. Spring Boot test slice thực chất làm gì?

`@WebMvcTest`, `@DataJpaTest`, `@JdbcTest`, `@JsonTest` và `@RestClientTest` là các bootstrap chuyên biệt của Spring Boot, sử dụng cơ chế chọn component, type-exclude filters và **auto-configuration theo phạm vi**. Chúng không đơn thuần là `@SpringBootTest` đã xóa ngẫu nhiên vài bean.

```mermaid
flowchart TD
    A["Định nghĩa mục tiêu test"] --> B{"Chọn slice"}
    B --> W["@WebMvcTest"]
    B --> J["@DataJpaTest"]
    B --> S["@JsonTest"]
    B --> R["@RestClientTest"]
    W --> M["MVC, converter, validator, web infrastructure"]
    J --> DB["JPA, repository, datasource, transaction"]
    S --> JSON["JSON mapper và test support"]
    R --> HTTP["HTTP client builder + mock server"]
    M --> X["Chỉ thêm bean thật sự cần"]
    DB --> X
    JSON --> X
    HTTP --> X
```

| Annotation | Tập trung kiểm tra | Không nên giả định |
| --- | --- | --- |
| `@WebMvcTest` | Controller, request mapping, JSON/validation, thành phần web phù hợp | Service, repository, Kafka tự có |
| `@DataJpaTest` | JPA entity/repository, datasource, transaction | HTTP server, listener, toàn domain services hiện diện |
| `@JdbcTest` | JDBC, datasource, transaction | JPA hay mọi custom repository tự được load |
| `@JsonTest` | JSON mapper, serializer/deserializer, JSON test utilities | Kafka broker/REST route đã chạy |
| `@RestClientTest` | Client HTTP, request/response mapping, mock HTTP server hỗ trợ | Ứng dụng mở HTTP server hoặc kết nối TCP thật |
| `@SpringBootTest` | Full Boot context theo configuration | Mọi endpoint mặc định đều an toàn cho CI |

Spring Boot có thể tìm `@SpringBootConfiguration` gốc của ứng dụng khi tạo slice, nhưng việc biết cấu hình gốc **không đồng nghĩa** mọi `@Service` và `@Component` được tạo. Tập bean phụ thuộc slice filters, phiên bản Boot, security modules và những `@Import`/scan tùy chỉnh.

## 4. Chọn “đường cắt” trước khi sửa context

Trước khi thêm bean, trả lời:

1. **System under test (SUT):** thành phần hoặc protocol nào phải chạy thật?
2. **Hỗ trợ framework:** MVC converter, validator, JPA transaction, JSON module nào cần để kiểm tra SUT?
3. **Boundary ngoài scope:** collaborator nào có thể mock/stub?
4. **Không được start:** background publisher, unrelated datasource, external API client, listener nào?
5. **Bằng chứng:** assertion nào chứng minh kết quả chứ không chỉ context loads?

Ví dụ validation:

```text
SUT                = OrderController + MVC binding + Bean Validation
Framework thực     = MockMvc, Jackson, ControllerAdvice, filter có chủ đích
Boundary mock      = OrderService
Không được start   = PostgreSQL, Kafka consumer, outbox scheduler
Then               = 400 + error contract; OrderService không được gọi
```

Ví dụ transaction:

```text
SUT                = OrderService + transaction + outbox writer
Framework thực     = Spring transaction manager, JPA
Dependency thật    = PostgreSQL Testcontainers
Không cần          = HTTP controller, Kafka publisher, Inventory adapter
Then               = order và outbox cùng commit hoặc cùng rollback
```

Nếu test phải import liên tiếp service, repository, transaction manager, Kafka listener, HTTP client và scheduler, rất có thể **test không còn thuộc slice đã chọn**. Khi đó thiết kế một full integration test rõ ràng thường ít rủi ro hơn.

## 5. @WebMvcTest: mock đúng phần nằm ngoài web boundary

Giả sử controller:

```java
@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderService orders;

    OrderController(OrderService orders) {
        this.orders = orders;
    }

    @PostMapping
    ResponseEntity<CreateOrderResponse> create(
            @Valid @RequestBody CreateOrderRequest request) {
        OrderCreated result = orders.create(request);
        return ResponseEntity.accepted()
            .body(new CreateOrderResponse(result.orderId()));
    }
}
```

Với `@WebMvcTest(OrderController.class)`, Spring cố ý không tự nạp toàn bộ service layer. Vì vậy việc thiếu `OrderService` **không nhất thiết là bug**: nó chỉ là boundary phải được thay hoặc phạm vi test phải thay đổi.

### 5.1. Cấp collaborator bằng mock

Ví dụ cho những phiên bản Spring có hỗ trợ `@MockitoBean`:

```java
@WebMvcTest(OrderController.class)
class CreateOrderWebMvcTest {

    @Autowired MockMvc mvc;

    @MockitoBean OrderService orders;

    @Test
    void givenMissingSku_whenPostingOrder_thenReturns400WithoutCallingService()
            throws Exception {

        mvc.perform(post("/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"externalOrderId":"it-001","quantity":2}
                    """))
            .andExpect(status().isBadRequest());

        verifyNoInteractions(orders);
    }
}
```

`@MockitoBean` có trong những phiên bản Spring Framework mới; với dự án Spring Boot cũ sử dụng `@MockBean`, dùng annotation đúng phiên bản. Đoạn code giả định `CreateOrderRequest` có validation constraint buộc SKU không rỗng và security không chặn trước request. Bổ sung imports và domain classes cho dự án thật.

Test chứng minh **request mapping, JSON binding, validation, response 400** và việc service không được gọi. Nó **không chứng minh** service ghi PostgreSQL, outbox commit hay Kafka hoạt động.

### 5.2. Khi test trả 401/403 thay vì 400

Một web slice có thể bao gồm Spring Security filters. Nếu request chưa authenticated hoặc chưa có CSRF token theo policy, nó bị chặn trước validation.

- Nếu test cần kiểm chứng security: cấu hình test user/CSRF phù hợp (chẳng hạn Spring Security Test), giữ filter chain thật và assert behavior.
- Nếu scope chỉ là MVC binding: `@AutoConfigureMockMvc(addFilters = false)` có thể được dùng **có chủ đích** để không chạy servlet filters trong case đó. Không gọi nó là test authentication.

Không import toàn bộ security config chỉ để làm cho một test validation xanh; xác định ranh giới bảo mật có nằm trong mục tiêu hay không.

### 5.3. Bổ sung ControllerAdvice, converter, validator

`@WebMvcTest` có thể auto-detect các loại web components như `@ControllerAdvice` và `Converter`, tùy phạm vi scan/filters và phiên bản. Nếu một handler chuyên biệt chưa được nạp và thuộc contract:

```java
@WebMvcTest(OrderController.class)
@Import(OrderExceptionAdvice.class)
class CreateOrderErrorContractWebMvcTest {
    @Autowired MockMvc mvc;
    // Chỉ bổ sung advice đã xác định cần cho lỗi HTTP.
}
```

Kiểm tra xem advice đã được phát hiện chưa để tránh bean trùng. Import **đích danh** một mapper/validator độc lập khi cần; đừng import một `WebAndPersistenceConfiguration` có cả datasource hoặc Kafka beans.

## 6. @TestConfiguration: thêm bean nhỏ, có chủ ý

Khi controller hoặc converter cần một `Clock` để tạo timestamp ổn định, ta có thể bổ sung `Clock` thay vì khởi động scheduler:

```java
@WebMvcTest(OrderController.class)
@Import(CreateOrderWebMvcTest.FixedClockConfig.class)
class CreateOrderWebMvcTest {

    @MockitoBean OrderService orders;

    @TestConfiguration(proxyBeanMethods = false)
    static class FixedClockConfig {
        @Bean
        Clock testClock() {
            return Clock.fixed(
                Instant.parse("2030-01-01T00:00:00Z"),
                ZoneOffset.UTC
            );
        }
    }

    @Autowired Clock clock;

    @Test
    void usesFixedBusinessTime() {
        assertThat(Instant.now(clock))
            .isEqualTo(Instant.parse("2030-01-01T00:00:00Z"));
    }
}
```

Mẫu này minh họa việc cấp một bean nhỏ; để test được behavior của controller, controller/mapper thật cần inject `Clock` và assertion phải quan sát response dựa vào clock đó. Nếu có nhiều beans cùng type, có thể cần `@Primary` hoặc qualifier phù hợp; không bật bean overriding toàn cục chỉ để tránh hiểu rõ bean selection.

`@TestConfiguration` của Spring Boot được thiết kế để **bổ sung cấu hình test**. Nested static `@TestConfiguration` thường có thể được Spring Boot nhận diện; dùng `@Import` để thể hiện rõ nguồn cấu hình và tránh phụ thuộc vào các quy tắc phát hiện mơ hồ.

| Nhu cầu | Giải pháp thường phù hợp | Vì sao |
| --- | --- | --- |
| Một bean chỉ cho một test class | Nested static `@TestConfiguration` | Scope cục bộ, ít side effect |
| Nhiều class dùng chung custom formatter | Top-level `@TestConfiguration` + `@Import` | Tái sử dụng có chủ đích |
| Một payload nghiệp vụ đặc biệt | Fixture/builder trong test | Given sát assertion |
| Mapped port của Testcontainer | `@DynamicPropertySource` | Giá trị sinh lúc chạy, không hardcode |
| Service có nhiều dependency ngoài slice | Mock boundary hoặc chọn test khác | Tránh mở rộng bean graph |

**Không nhầm `@TestConfiguration` với `@Configuration` nested:** class `@Configuration` thông thường có thể ảnh hưởng cơ chế tìm primary application configuration của Spring Boot. Test-only configuration cần được khai báo theo cơ chế phù hợp.

## 7. @Import: import leaf bean thay vì kéo cả graph

`@Import` không tự bảo đảm dependency graph luôn nhỏ. Import một configuration có thể kéo những bean khác qua constructor, `@Bean`, `@Enable...`, `@ComponentScan` hoặc những import tiếp theo.

| Cần bổ sung | Cách an toàn hơn | Tránh |
| --- | --- | --- |
| Một `@ControllerAdvice` | `@Import(OrderExceptionAdvice.class)` | `@Import(WebAndDataConfig.class)` |
| Custom Jackson module | Import module/config JSON riêng | Import toàn messaging config |
| Business validator thuần Java | Import validator hoặc bean chuyên biệt | Import service cùng repository |
| Một mapper | Import class mapper độc lập | Kéo theo full domain graph |
| HTTP interceptor | Test configuration chỉ cấp interceptor | Import mọi HTTP clients |
| Test `Clock` | Fixed Clock bean | Bật scheduler chỉ để có clock |

Ví dụ:

```java
@WebMvcTest(OrderController.class)
@Import({
    OrderExceptionAdvice.class,
    OrderRequestNormalizer.class
})
class OrderRequestWebMvcTest {
    // ...
}
```

`OrderRequestNormalizer` ở đây là component minh họa, giả định độc lập với database. Nếu constructor cần `OrderRepository` thì nên xem lại thiết kế normalization, hoặc xác định bài test thực sự có cần persistence boundary không.

### 7.1. Đọc dấu hiệu slice bị nở ngoài ý muốn

- Test chỉ kiểm tra MVC nhưng đòi `spring.datasource.url`.
- Spring startup log có Kafka listener, Flyway migration hoặc scheduler.
- Context khởi tạo nhiều service/repository không thuộc phạm vi.
- Phải bổ sung ngày càng nhiều mock beans chỉ để context tải được.
- Có `@ComponentScan` rộng hoặc import chính class `@SpringBootApplication`.

Đừng tiếp tục chữa bằng cách thêm hàng loạt import. Hãy tìm bean **nhỏ nhất** thật sự cần hoặc xem lại scope.

## 8. Vì sao @ComponentScan có thể phá vỡ slice?

Một cấu hình kiểu:

```java
@TestConfiguration
@ComponentScan("com.example.orders")
class EverythingForTestConfiguration {
}
```

có thể đưa vào Spring context những component mà slice vốn cần loại. Tương tự, nếu `@SpringBootApplication` của ứng dụng khai báo `@ComponentScan` tùy chỉnh không bảo toàn type-exclude filters phục vụ test slice, slice có thể tải rộng hơn dự kiến.

Ưu tiên `@Import(SpecificMapper.class)` hoặc một `@Bean` nhỏ. Nếu application thực sự cần component scan tùy chỉnh, cần xem cách Spring Boot exclude filters được dùng trong phiên bản đó, không tự thêm `@ComponentScan` tại test để làm lỗi biến mất.

Khi review, mở đồ thị imports của một `@Configuration`: tên class có vẻ vô hại nhưng annotation `@EnableScheduling` hoặc `@Import(EverythingConfig.class)` bên trong có thể kích hoạt background jobs và service clients.

## 9. @DataJpaTest + PostgreSQL Testcontainers

Kiểm thử mapping, SQL và unique constraint trên PostgreSQL không cần start HTTP server hoặc Kafka:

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
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired OrderRepository repository;
    @Autowired EntityManager entityManager;

    @Test
    void givenValidOrder_whenSavingAndReloading_thenMappingIsPreserved() {
        String externalId = "it-" + UUID.randomUUID();
        Order order = OrderFixtures.pendingOrder(
            externalId, "BOOK-01", 2
        );

        repository.saveAndFlush(order);
        entityManager.clear();

        Order reloaded = repository.findByExternalOrderId(externalId)
            .orElseThrow();
        assertThat(reloaded.getSku()).isEqualTo("BOOK-01");
        assertThat(reloaded.getStatus()).isEqualTo(OrderStatus.PENDING);
    }
}
```

Mã minh họa cần repository/entity/fixture/schema/imports tương ứng. `@AutoConfigureTestDatabase(replace=NONE)` giúp không thay datasource thật bằng embedded database. Một số phiên bản Boot có quy tắc thay thế datasource được tinh chỉnh; vẫn phải xác minh test thực sự dùng PostgreSQL.

`@DataJpaTest` thông thường chạy mỗi test trong test-managed transaction rồi **rollback** mặc định. `saveAndFlush()` buộc SQL thực thi, hữu ích cho mapping và constraint, nhưng **không chứng minh commit**. Test qua HTTP server thread hoặc Kafka consumer nằm ngoài transaction của test có thể commit độc lập; không dựa vào rollback của `@DataJpaTest` để dọn các side effect đó.

### 9.1. Migration và schema thật

Khi mục tiêu gồm SQL dialect, JSONB, constraint hoặc Flyway/Liquibase migrations, dùng PostgreSQL thật và kiểm tra schema đã được tạo đúng:

- Với migration test, bắt đầu từ database/schema có trạng thái xác định (thường rỗng) và để migration production chạy.
- Không dùng `ddl-auto=create-drop` ở mọi test rồi tuyên bố đã kiểm chứng migration.
- Nếu chỉ test JPA mapping, schema của test vẫn cần tương ứng schema sản phẩm.
- Đừng import `Application.class` chỉ để “có migration”; thay bằng setup data layer phù hợp hoặc một integration test migration chuyên biệt.

Các auto-configuration migration có thể tham gia `@DataJpaTest` tùy dependencies/conditions; phải xác minh từ logs hoặc database state của phiên bản thực, không giả định.

## 10. @JdbcTest khi chỉ cần JDBC

`@JdbcTest` thích hợp khi repository tự dùng `JdbcTemplate`, không phụ thuộc JPA:

```java
@JdbcTest
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE
)
@Import(OrderJdbcRepository.class)
class OrderJdbcRepositoryIT {
    @Autowired JdbcTemplate jdbc;
    @Autowired OrderJdbcRepository repository;

    // Đăng ký Testcontainers datasource theo setup của class/suite.
}
```

`OrderJdbcRepository` là class minh họa; `@JdbcTest` không tự component scan mọi repository tùy biến. Import **đúng class cần kiểm tra**, không kéo tất cả domain services. Nếu code phụ thuộc `EntityManager`/JPA mapping, `@DataJpaTest` có thể phù hợp hơn là import Hibernate vào JDBC slice.

Các slice cho data technologies khác cũng theo nguyên tắc này: chọn công nghệ cần kiểm chứng, thêm đúng collaborator và cô lập dữ liệu.

## 11. @JsonTest: chỉ bổ sung JSON module cần kiểm tra

Để kiểm tra event `order.created` serialize đúng contract:

```java
@JsonTest
class OrderCreatedJsonTest {
    @Autowired JacksonTester<OrderCreatedEvent> json;

    @Test
    void givenOrderEvent_whenSerializing_thenContainsContractFields()
            throws IOException {
        OrderCreatedEvent event = new OrderCreatedEvent(
            "order-1", "BOOK-01", 2
        );
        assertThat(json.write(event))
            .hasJsonPath("$.orderId");
    }
}
```

Code minh họa domain event và JSON tester; assertion contract đầy đủ cần kiểm tra **giá trị**, enum, timestamp, required fields và backward compatibility. Nếu cần custom Jackson serializer/module:

```java
@JsonTest
@Import(OrderEventJsonConfig.class)
class OrderCreatedJsonTest {
    // OrderEventJsonConfig chỉ cấp những JSON modules cần thiết.
}
```

Không import `OrderMessagingConfig` có cả Kafka producer/consumer chỉ để có một serializer. JSON slice không tự chứng minh event đã publish đúng Kafka topic hoặc đã được consumer xử lý; viết messaging integration test riêng cho điều đó.

## 12. @RestClientTest: kiểm tra client-side HTTP mà không nạp server

`@RestClientTest` cung cấp hỗ trợ client-side HTTP và `MockRestServiceServer` cho những loại RestClient/RestTemplate được Spring Boot tích hợp. Giả sử ứng dụng có:

```java
final class InventoryHttpClient {
    private final RestClient http;

    InventoryHttpClient(RestClient.Builder builder,
                        InventoryProperties properties) {
        this.http = builder
            .baseUrl(properties.baseUrl())
            .build();
    }

    Reservation reserve(String orderId, String sku, int quantity) {
        return http.post()
            .uri("/reservations")
            .contentType(MediaType.APPLICATION_JSON)
            .body(new ReservationRequest(orderId, sku, quantity))
            .retrieve()
            .body(Reservation.class);
    }
}
```

`InventoryProperties` là kiểu config giả định; cần đảm bảo slice cấp được bean này (ví dụ `@EnableConfigurationProperties(InventoryProperties.class)` trong cấu hình nhỏ) hoặc chuyển sang constructor nhận base URL rõ ràng. Điều quan trọng là client được tạo **từ builder đã gắn mock server**, không tạo một HTTP client khác bypass setup.

Ví dụ test mapping:

```java
@RestClientTest(InventoryHttpClient.class)
@TestPropertySource(
    properties = "inventory.base-url=https://inventory.test"
)
@EnableConfigurationProperties(InventoryProperties.class)
class InventoryHttpClientTest {

    @Autowired InventoryHttpClient client;
    @Autowired MockRestServiceServer server;

    @Test
    void givenReservedResponse_whenCallingInventory_thenParsesResult() {
        server.expect(requestTo(
                "https://inventory.test/reservations"))
            .andExpect(method(HttpMethod.POST))
            .andRespond(withSuccess(
                """
                {"reservationId":"res-1","status":"RESERVED"}
                """,
                MediaType.APPLICATION_JSON
            ));

        Reservation actual = client.reserve(
            "order-1", "BOOK-01", 2
        );

        assertThat(actual.status()).isEqualTo("RESERVED");
        server.verify();
    }
}
```

Đoạn mã áp dụng với version Spring Boot/Framework hỗ trợ `RestClient` và test support tương ứng. Nếu HTTP adapter dùng Reactor `WebClient` hoặc HTTP client được dựng bằng factory riêng, cách mock/khởi tạo sẽ khác; không giả định mọi client tự được bind vào `MockRestServiceServer`.

**Giới hạn quan trọng:** `MockRestServiceServer` thường mô phỏng HTTP response ở tầng client, **không chứng minh DNS, TLS handshake, TCP connection refused, proxy hoặc network timeout thật**. Muốn kiểm tra transport/network, dùng WireMock/MockWebServer lắng nghe socket thật hoặc fault proxy như Toxiproxy và một bài HTTP integration test tương ứng.

## 13. Khi nào giữ slice, khi nào chọn @SpringBootTest?

Chọn scope dựa trên **hợp đồng**, không chỉ chọn annotation tạo context nhanh nhất:

| Câu hỏi kiểm thử | Lựa chọn khởi đầu | Bằng chứng cần quan sát |
| --- | --- | --- |
| Request không có `sku` trả 400? | `@WebMvcTest` | MockMvc status/body, service không được gọi |
| Converter của một enum trong JSON hoạt động? | `@JsonTest` | JSON serialize/deserialize theo contract |
| JPA unique constraint trên PostgreSQL hoạt động? | `@DataJpaTest` + Testcontainers | SQL được flush, DB từ chối duplicate |
| Row mapper JDBC đọc giá trị null đúng? | `@JdbcTest` | JDBC kết nối DB đúng và mapping đúng |
| Inventory client gửi đúng header/body? | `@RestClientTest` | Request journal của mock HTTP server |
| Service ghi order và outbox atomic? | `@SpringBootTest` hoặc context tích hợp tối thiểu | Transaction service commit/rollback thật |
| HTTP server thật có route, port và filter đúng? | `@SpringBootTest(RANDOM_PORT)` | HTTP request qua socket thật |
| Kafka consumer xử lý một event thật? | `@SpringBootTest` + Kafka Testcontainers hoặc context chuyên biệt | Broker/listener/DB state |
| API → outbox → Kafka → Inventory → DB đúng? | Full integration test | Trạng thái cuối, message, side effect và idempotency |

**Đừng ép một slice cho tới khi nó trở thành toàn bộ ứng dụng.** Nếu phải import liên tục service, transaction manager, repository, scheduler, Kafka template và consumer, nên chọn full integration context được cô lập. Một bộ kiểm thử tốt có **nhiều lớp kiểm chứng**, không yêu cầu tất cả đều chạy bằng cùng annotation.

### 13.1. MockMvc không có nghĩa là đã chạy HTTP server

`MockMvc` có thể chạy phần lớn Spring MVC stack nhưng không bắt buộc mở TCP socket. Nó thích hợp cho request binding, validation, exception handler và filter phù hợp; không phải cách chứng minh DNS/TLS/proxy inbound hay container-to-container connectivity.

Với `@SpringBootTest(webEnvironment=RANDOM_PORT)`, ứng dụng chạy HTTP server trên cổng động; dùng HTTP client thật tới cổng đó. Trong dạng test này, request chạy ở **server thread**, có transaction riêng. Test-managed rollback trên JUnit method không tự đảo ngược một transaction đã commit từ server thread.

## 14. @SpringBootTest đúng scope khi full context cần thiết

`@SpringBootTest` không phải phản mẫu mặc định. Nó phù hợp khi test thực sự cần nhiều tầng, nhưng phải kiểm soát những bean ngoài mục tiêu:

```java
@Testcontainers
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
    properties = {
        "order.outbox.publisher.enabled=false",
        "order.inventory.retry.max-attempts=1"
    }
)
@ActiveProfiles("integration")
class CreateOrderHttpIT {
    // Cấu hình PostgreSQL Testcontainer và các assertions HTTP/DB.
}
```

Các key `order.*` là **application-specific**: chúng chỉ có hiệu lực nếu code ứng dụng thực sự bind vào condition/scheduler/retry config. Nếu scope là full outbox/Kafka flow, phải bật publisher và consumer theo đúng kiến trúc. Đừng tắt thành phần đang được kiểm chứng chỉ để test xanh.

Hướng tổ chức:

- Giữ `application-integration.yml` cho cấu hình tĩnh và test profile an toàn.
- Inject endpoint runtime bằng `@DynamicPropertySource` hoặc service connection của phiên bản Spring Boot hỗ trợ.
- Bổ sung test `Clock`/stub Inventory chỉ khi chúng là dependency ngoài phạm vi, không thay JPA hoặc Kafka đang được kiểm chứng bằng mock.
- Xác minh `@ConditionalOnProperty` thật sự kiểm soát bean/worker cần thiết.
- Chạy test trên runner sạch, không mặc định có DB hoặc broker trên laptop.

### 14.1. @SpringBootTest(classes = ...) và @ContextConfiguration

Khi muốn một context tích hợp có tập bean giới hạn, có thể chỉ định `classes` cho `@SpringBootTest` hoặc dùng `@ExtendWith(SpringExtension.class)` + `@ContextConfiguration(classes = ...)`. Tuy vậy:

- `@SpringBootTest` vẫn dùng cơ chế bootstrap Spring Boot, không trở thành `@DataJpaTest` chỉ nhờ khai báo vài classes.
- `@ContextConfiguration` cung cấp Spring TestContext cơ bản; nó không tự thêm mọi Spring Boot auto-configuration.
- Bạn phải chịu trách nhiệm về transaction manager, datasource, converters và những collaborators cần thiết nếu chọn context thủ công.

Chỉ dùng đường này khi có lý do thiết kế rõ, không phải để che lỗi thiếu bean trong một `@WebMvcTest` vốn có thể giải quyết bằng một mock boundary.

## 15. Dùng Testcontainers mà không mở rộng mọi test

Testcontainers cấp **dependency thật**, không bắt buộc mở full context. Một `@DataJpaTest` hoàn toàn có thể dùng PostgreSQL container; một HTTP adapter test có thể chạy WireMock trên cổng ngẫu nhiên.

```java
@Testcontainers
@DataJpaTest
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE
)
class OrderRepositoryIT {

    @Container
    static final PostgreSQLContainer<?> POSTGRES =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", POSTGRES::getJdbcUrl);
        registry.add("spring.datasource.username", POSTGRES::getUsername);
        registry.add("spring.datasource.password", POSTGRES::getPassword);
    }
}
```

`@DynamicPropertySource` đăng ký suppliers cho endpoint động. Trong những phiên bản Spring Boot hỗ trợ, `@ServiceConnection` có thể tự tạo connection details cho container/service type phù hợp; không phải mọi `GenericContainer` hoặc client tùy biến đều tự được nhận dạng. Nếu application dùng `inventory.base-url` riêng, vẫn phải inject URL đó có chủ đích.

### 15.1. Spring context cache và vòng đời container

Spring TestContext có thể cache `ApplicationContext` giữa những class có cấu hình tương đương. Nếu class A dùng một `static @Container` rồi JUnit extension dừng container khi class kết thúc, cached `DataSource` của context A có thể vẫn giữ port đó. Class B start container khác nhưng vô tình reuse context cũ sẽ gặp `Connection refused`.

```mermaid
sequenceDiagram
    participant A as TestClass A
    participant DB1 as PostgreSQL A
    participant CTX as Cached Spring Context
    participant B as TestClass B
    participant DB2 as PostgreSQL B
    A->>DB1: start - mapped port P1
    A->>CTX: tạo DataSource với P1
    A->>DB1: stop sau class
    B->>DB2: start - mapped port P2
    B->>CTX: dùng lại DataSource P1
    CTX--xDB1: Connection refused
```

Hai thiết kế đúng về vòng đời:

1. Container singleton sống ít nhất bằng cached context đang dùng nó; **cô lập dữ liệu** theo class/test.
2. Container riêng theo class đi kèm context riêng, dùng cấu hình phân biệt hoặc `@DirtiesContext` có chủ đích khi cần.

Không đặt `@DirtiesContext` lên mọi test để “chắc chắn”, vì thời gian tạo context tăng mạnh. Cũng không nên dùng một PostgreSQL singleton rồi gọi `TRUNCATE` trên bảng chung trong các test chạy song song.

### 15.2. Fixture vẫn cần tách biệt

```java
String externalOrderId = "it-order-" + UUID.randomUUID();
String eventId = UUID.randomUUID().toString();
String idempotencyKey = "reserve:" + externalOrderId;
```

ID riêng bảo vệ các truy vấn và correlation, nhưng không tự ngăn worker quét mọi pending order hoặc một test xóa bảng toàn cục. Khi chạy integration flow, dùng schema/database/topic/group riêng nếu cần, đợi background jobs hoàn tất trước cleanup và assert business state sau commit.

## 16. Profiles, property sources và điều kiện tạo bean

Ngay trong slice, Spring TestContext vẫn sử dụng những cơ chế chọn cấu hình:

```java
@WebMvcTest(OrderController.class)
@ActiveProfiles("integration")
@TestPropertySource(properties = {
    "order.api.max-items=10"
})
class OrderValidationWebMvcTest {
    // ...
}
```

Phân biệt vai trò:

- `@ActiveProfiles` chọn active profiles, ảnh hưởng profile config và beans có `@Profile`; **không biến slice thành full context**.
- `@TestPropertySource` override một vài test properties; đặt property **không tự sinh ra bean** đang bị slice loại khỏi scope.
- `@DynamicPropertySource` cấp endpoint sinh lúc runtime, ví dụ JDBC URL Testcontainers.
- `@TestConfiguration`/`@Import` thêm bean, nhưng import một config lớn vẫn có thể kéo cả graph.
- `@ConditionalOnProperty` chỉ hoạt động nếu ứng dụng thực sự áp điều kiện ấy lên bean/worker.

Nếu test dùng nhiều nơi cùng override một key — YAML profile, `@SpringBootTest(properties)`, `@TestPropertySource` và `@DynamicPropertySource` — hãy xác minh property effective trong `Environment` **và** behavior của client thực. Một bean đã được dựng từ URL hardcode không nhất thiết dùng giá trị Environment bạn vừa kiểm tra.

**Không bật bean definition overriding toàn cục** chỉ để xử lý một lớp test khó nạp. Hãy chọn rõ candidate, `@Primary` khi thích hợp, mock bean đúng boundary hoặc refactor wiring.

## 17. Kiểm tra context không nạp những thứ ngoài scope

Test xanh chưa chứng minh context gọn. Có thể bổ sung những guard assertions phản ánh chính sách thực của slice:

```java
@WebMvcTest(OrderController.class)
class OrderControllerScopeTest {

    @Autowired ApplicationContext context;
    @MockitoBean OrderService orders;

    @Test
    void webSliceDoesNotInstantiateDataSourceOrKafkaTemplate() {
        assertThat(
            context.getBeanNamesForType(DataSource.class)
        ).isEmpty();

        assertThat(
            context.getBeanNamesForType(KafkaTemplate.class)
        ).isEmpty();
    }
}
```

Nếu test suite này được thiết kế không có database và broker, việc xuất hiện `DataSource` hoặc `KafkaTemplate` là dấu hiệu scope nở. Nhưng **không phải mọi web slice của mọi dự án đều bắt buộc giống nhau**: assertions phải khớp phạm vi được thống nhất.

Một vài phép đo khác:

```java
@Autowired ConfigurableApplicationContext context;

@Test
void reportsContextConfiguration() {
    int beanCount = context.getBeanDefinitionCount();
    String[] activeProfiles =
        context.getEnvironment().getActiveProfiles();

    assertThat(beanCount).isPositive();
    assertThat(activeProfiles).contains("integration");
}
```

Đây là diagnostic example, cần test class thật có `@ActiveProfiles("integration")`. Không hardcode **số lượng bean tuyệt đối** làm pass/fail vì nó thay đổi theo Spring Boot version và dependencies. Thay vào đó, theo dõi startup trend, context cache hit/miss và sự tồn tại của những bean cần/không cần.

### 17.1. Tìm dấu hiệu startup bất thường

- Xem root cause khi Spring báo `Failed to load ApplicationContext`.
- Kiểm tra log/condition evaluation và profile đang active.
- Bật debug logger `org.springframework.test.context.cache` khi cần quan sát context caching.
- Đếm số container khởi động và xác định bean nào giữ port/datasource cũ.
- Kiểm tra có Kafka listener, scheduler hoặc external HTTP client nào được mở dù test không cần.

Một bài slice đơn giản không nên phụ thuộc network broker hoặc migration chỉ vì import không được kiểm soát.

## 18. Các phản mẫu thường gặp

| Phản mẫu | Hậu quả | Thay thế |
| --- | --- | --- |
| Chuyển ngay sang `@SpringBootTest` khi web slice thiếu service | Full app startup, dễ phụ thuộc DB/Kafka | Mock service boundary hoặc import leaf collaborator |
| `@Import(Application.class)` trong slice | Kéo component scan/auto-config rộng | Import một mapper/advice/config nhỏ |
| `@ComponentScan` toàn package trong test | Bỏ qua ranh giới slice | `@Import` đích danh hoặc `@Bean` cụ thể |
| Mock repository trong test transaction | Không kiểm tra SQL/transaction thật | Dùng repository + PostgreSQL Testcontainers |
| Dùng H2 cho PostgreSQL-specific behavior | Bỏ sót lỗi dialect/constraint | `@DataJpaTest` với PostgreSQL thật |
| `@RestClientTest` rồi tuyên bố đã kiểm tra TLS | Mock HTTP response không có socket | Stub HTTPS thực khi cần test transport |
| Disable security nhưng nói đã xác minh phân quyền | Security boundary bị bỏ qua | Test với filters và identity thật phù hợp |
| Context loads là assertion duy nhất | Không kiểm tra hợp đồng nghiệp vụ | Assert mapping, SQL, JSON, message, state |
| `@DirtiesContext` trên mọi method | Không tận dụng cache, suite chậm | Cô lập fixture/bean state và dùng khi cần |
| Mỗi lần thiếu bean lại thêm 4 mock | Che dependency graph sai scope | Kiểm tra lại ranh giới cần test |
| Reuse singleton với cleanup global khi parallel | Tests xóa state của nhau | Namespace riêng hoặc giảm parallelism |

**Tên và assertions phải đúng với scope:** `CreateOrderWebMvcTest` có thể chứng minh controller validation, nhưng không được đặt tên `persistsOrderAndPublishesKafkaEvent` nếu service là mock.

## 19. Chẩn đoán NoSuchBeanDefinitionException theo phạm vi

Giả sử log báo:

```text
UnsatisfiedDependencyException:
  OrderController requires OrderService
NoSuchBeanDefinitionException: OrderService
```

Quy trình:

1. `OrderService` có thuộc boundary cần kiểm tra không?
2. Nếu chỉ test MVC: mock service và giữ controller thật.
3. Nếu cần real service: nó phụ thuộc repository, transaction, Kafka hay HTTP client nào?
4. Nếu thiếu mapper/formatter nhỏ: import riêng component hoặc tạo test bean.
5. Nếu thiếu web/security bean: kiểm tra slice auto-configure hay import đúng config nhỏ.
6. Nếu phải kéo nhiều subsystem: đổi scope sang full integration test.

```mermaid
flowchart TD
    A["Slice báo thiếu bean"] --> B{"Bean thuộc boundary cần thật?"}
    B -->|Không| C["Mock/stub boundary hoặc bỏ dependency"]
    B -->|Có| D{"Độc lập và ít dependencies?"}
    D -->|Có| E["@Import leaf bean / @TestConfiguration"]
    D -->|Không| F{"Cần nhiều subsystem thật?"}
    F -->|Có| G["Thiết kế full integration test cô lập"]
    F -->|Không| H["Tách adapter/mapper và chọn slice phù hợp"]
    C --> I["Kiểm tra context shape + business assertions"]
    E --> I
    G --> I
    H --> I
```

**Phân biệt các nguyên nhân** khi `Failed to load ApplicationContext`:

- `NoSuchBeanDefinitionException`: collaborator ngoài phạm vi hoặc bean config chưa được import.
- Bean definition conflict/override: hai bean cùng tên hoặc `@Primary`/qualifier không rõ.
- Datasource/migration exception: persistence bị load sai scope hoặc DB chưa sẵn sàng.
- Kafka timeout: listener được start ngoài mục tiêu, broker URL/advertised listener sai.
- Security failure: filter/provider chưa được cấu hình đúng.

Đừng áp một giải pháp duy nhất `@SpringBootTest` cho mọi nguyên nhân.

## 20. Fixture, transaction và async side effects

Slice nhỏ giúp giảm số trạng thái phải dọn, nhưng **không tự bảo đảm test độc lập**. Khi dùng PostgreSQL hoặc broker thật:

- Fixture dùng external ID riêng theo test; không dựa vào order/event còn lại từ ca trước.
- Với `@DataJpaTest`, rollback test transaction phù hợp với repository test, nhưng không thay cho cleanup của HTTP/Kafka worker.
- Với Kafka, cô lập group/topic/event ID theo scope; chờ consumer assignment trước khi publish và chờ kết quả thay vì sleep cố định.
- Với WireMock stateful scenarios, reset mapping/request journal theo test hoặc dùng stub server riêng nếu chạy song song.
- Không để retry/scheduler tiếp tục ghi dữ liệu sau khi test teardown.

Ví dụ chờ trạng thái nghiệp vụ đã commit:

```java
await()
    .atMost(Duration.ofSeconds(15))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() ->
        assertThat(loadCommittedOrderStatus(orderId))
            .isEqualTo(OrderStatus.CONFIRMED)
    );
```

`loadCommittedOrderStatus` là helper minh họa phải truy vấn một transaction/kết nối độc lập phù hợp. Không assert một JPA entity trong persistence context cũ rồi suy ra Kafka consumer đã commit. Không dùng `Thread.sleep(5000)` để che race hoặc lỗi readiness.

## 21. Tổ chức build và CI cho nhiều mức test

Có thể tổ chức repository:

```text
src/test/java/com/example/orders/
  web/CreateOrderWebMvcTest.java
  json/OrderCreatedJsonTest.java
  client/InventoryHttpClientTest.java
  persistence/OrderRepositoryIT.java
  service/OrderTransactionIT.java
  flow/OrderReservationFlowIT.java
```

Tên `*IT` là **quy ước**, không tự khiến Gradle hoặc Maven chạy test ở phase riêng. CI cần cấu hình source set/task hoặc runner phù hợp; JUnit `@Tag("integration")` cũng chỉ lọc được nếu build thực sự sử dụng tags.

| Nhóm | Hạ tầng | Chi phí tương đối | Bằng chứng |
| --- | --- | --- | --- |
| JSON slice | Jackson/JSON support | Thấp | Contract JSON |
| MVC slice | Spring MVC/MockMvc | Thấp–vừa | Mapping, validation, HTTP shape |
| HTTP client slice | RestClient + mock HTTP server | Thấp–vừa | Request/response mapping |
| JPA slice | PostgreSQL Testcontainers | Vừa | SQL/mapping/constraints |
| Service integration | Spring services + PostgreSQL | Vừa–cao | Atomicity, transaction |
| Full-flow integration | API + DB + Kafka + HTTP stub | Cao | End-to-end business state |

Những test nhẹ chạy thường xuyên giúp phát hiện validation/serialization regression sớm; full-flow tests được dành cho hợp đồng xuyên ranh giới thật sự. Không thay mọi integration test bằng unit mocks chỉ để giảm CI time.

### 21.1. Checklist CI tối thiểu

- Pin image và giữ Spring Boot/JUnit/Testcontainers versions tương thích.
- Docker runtime/Testcontainers được cung cấp trên runner; dynamic ports không bị hardcode.
- Test không trỏ tới production hoặc phụ thuộc container/credentials còn trên laptop.
- Test isolation cho DB, Kafka, HTTP stub và scheduler đúng mức chạy song song.
- Khi fail, giữ root cause của Spring context, container logs và correlation IDs cần thiết (đã loại secret).
- Theo dõi số lần context load/container start khi thay đổi cấu hình test.

## 22. Quy trình từ slice lỗi đến slice đúng

**Bước 1 — Nêu hợp đồng.** Ví dụ `POST /orders` thiếu `sku` trả HTTP 400 theo JSON error schema và không gọi `OrderService`.

**Bước 2 — Khởi tạo đúng slice.** `@WebMvcTest(OrderController.class)`, inject `MockMvc`, mock `OrderService` bằng annotation đúng phiên bản.

**Bước 3 — Bổ sung web-only collaborator.** Nếu cần `OrderExceptionAdvice` và một `ErrorCodeMapper` thuần Java, import chúng riêng hoặc cấp mapper trong `@TestConfiguration`; tránh `OrderApplication`.

**Bước 4 — Kiểm tra scope.** Assert `DataSource` và `KafkaTemplate` vắng mặt nếu đây là policy của slice. Xem Spring log nếu test vẫn khởi tạo listener hay scheduler.

**Bước 5 — Kiểm tra behavior.** Thực hiện MockMvc request, assert status/body, xác minh mock service không có interaction.

**Bước 6 — Test ranh giới kế tiếp riêng.** `@DataJpaTest` chứng minh PostgreSQL constraint; service/full-flow integration chứng minh transaction, Kafka và Inventory.

Sơ đồ chọn quyết định:

```mermaid
flowchart TD
    R["Xác định hành vi cần test"] --> A{"Chỉ MVC/JPA/JSON/client HTTP?"}
    A -->|Có| B["Chọn slice phù hợp"]
    A -->|Không| C["Thiết kế full integration test"]
    B --> D{"Có bean thiếu?"}
    D -->|Không| E["Assert behavior thật"]
    D -->|Có| F{"Bean ngoài scope?"}
    F -->|Có| G["Mock/stub boundary"]
    F -->|Không| H["Import bean/config nhỏ"]
    G --> E
    H --> I{"Import kéo subsystem khác?"}
    I -->|Không| E
    I -->|Có| J["Thu hẹp import hoặc đổi scope"]
    J --> B
    C --> E
```

## 23. Bài tập thực hành và tự kiểm tra

### Bài tập A — Bổ sung đúng một bean

`OrderController` cần `OrderService`, `OrderExceptionAdvice` và `CurrencyFormatter`. Viết `@WebMvcTest` kiểm tra `sku` thiếu trả HTTP 400:

1. Vẽ ranh giới MVC và những dependency không cần load.
2. Mock `OrderService`, import `CurrencyFormatter` thật nếu nó tham gia format.
3. Bổ sung `OrderExceptionAdvice` nếu slice chưa nạp.
4. Assert status/error JSON và rằng DB/Kafka không được tạo.
5. Giải thích vì sao import `OrderApplication` là một sửa lỗi có tác dụng phụ lớn.

### Bài tập B — Persistence slice với DB thật

Tạo `OrderRepositoryIT` bằng `@DataJpaTest`, PostgreSQL Testcontainers, `@DynamicPropertySource`, `@AutoConfigureTestDatabase(replace=NONE)`. Assert một unique constraint và field mapping. Phân biệt `saveAndFlush` với commit và giải thích vì sao không thể kết luận HTTP transaction đã commit.

### Bài tập C — So sánh mock HTTP và HTTP qua socket

Viết `@RestClientTest` kiểm tra Inventory client gửi đúng JSON/header và phân loại HTTP 503. Sau đó mô tả bài test khác dùng WireMock thật (cổng động) để kiểm tra timeout, TLS hoặc connection reset. Nêu **kết quả riêng** mà từng bài chứng minh.

### Bài tập D — Khi nào nên chuyển sang full context?

Chọn giải pháp phù hợp:

| Yêu cầu | Hướng tiếp cận |
| --- | --- |
| Thiếu quantity trả 400 | MVC slice |
| Event version cũ vẫn parse | JSON slice |
| Outbox write lỗi làm rollback order | Service + DB integration |
| Kafka event redelivery không giữ hàng hai lần | Broker + consumer + DB + provider idempotency test |

### Câu hỏi tự kiểm tra

1. Vì sao `@WebMvcTest` không tự cung cấp mọi `@Service`?
2. Khi nào mock `OrderService` là đúng, khi nào nó che mất mục tiêu kiểm thử?
3. Import một leaf bean khác import một `@Configuration` có `@ComponentScan` ở điểm nào?
4. `@TestConfiguration` khác `@SpringBootTest` về phạm vi trách nhiệm ra sao?
5. Vì sao dùng H2 có thể bỏ sót lỗi SQL khi production là PostgreSQL?
6. Vì sao `@RestClientTest` không chứng minh TLS hoặc lỗi socket thật?
7. Vì sao MockMvc request không tương đương HTTP server qua TCP?
8. Khi cached datasource giữ port container đã dừng, tăng timeout có sửa được không?
9. Làm sao phát hiện một MVC test vô tình start Kafka listener?
10. Những dấu hiệu nào cho thấy nên dừng thêm import và chuyển sang full integration test?

## 24. Checklist trước khi merge test slice

- [ ] Mô tả rõ boundary nào thật, boundary nào mock/stub.
- [ ] Annotation slice phù hợp mục tiêu, không mặc định `@SpringBootTest` cho mọi ca.
- [ ] Thiếu một service trong web slice không được chữa bằng import toàn application.
- [ ] `@Import` chỉ cấp leaf collaborator, không kích hoạt `@ComponentScan` toàn hệ thống.
- [ ] `@TestConfiguration` có phạm vi rõ, không vô tình start scheduled worker.
- [ ] Annotation mock phù hợp version và đúng boundary.
- [ ] Test security biết filter có đang chạy; không tuyên bố đã kiểm chứng auth khi filter bị disable.
- [ ] JPA slice dùng đúng database thật nếu mục tiêu có PostgreSQL SQL/constraint/migration.
- [ ] HTTP client slice không bị dùng để tuyên bố transport/network đã được test.
- [ ] JSON slice chỉ kiểm tra serializer/contract, không tự nói Kafka delivery đã đúng.
- [ ] Context không có datasource, Kafka template/listener hoặc HTTP client ngoài scope theo policy.
- [ ] Testcontainers endpoints động và Spring context cache có vòng đời tương thích.
- [ ] Fixture được cô lập; transaction và async side effects được kiểm tra sau commit.
- [ ] CI chạy trên môi trường sạch với dynamic ports và logs đủ chẩn đoán.
- [ ] Những full-flow tests cần thiết vẫn tồn tại để xác minh các thành phần thật cùng hoạt động.

## 25. Tổng kết

Bổ sung cấu hình cho Spring Boot test slice là bài toán **giữ đúng ranh giới**. `@WebMvcTest`, `@DataJpaTest`, `@JdbcTest`, `@JsonTest` và `@RestClientTest` cung cấp phần framework phù hợp cho mục tiêu hẹp; `@Import` và `@TestConfiguration` thêm những dependency nhỏ; mock/stub chỉ thay ranh giới không thuộc phạm vi. Khi phải xác minh transaction nhiều lớp, Kafka consumer, HTTP server qua socket và hành trình API → database → messaging → external API, chọn integration context phù hợp thay vì ép một slice thành full application không kiểm soát. **Một test đáng tin phải chứng minh đúng điều tên gọi hứa hẹn, kết nối đúng dependency và không tải những phần còn lại chỉ vì cấu hình chưa được thiết kế.**
