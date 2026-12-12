# Giữ phạm vi tích hợp rõ khi chọn dependency thật hoặc thay thế

> **Chương:** HTTP và Spring MVC  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`  
> **Phạm vi học tập:** Thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài; thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu nhằm tạo bộ test ổn định trong CI.

Một bài test trả HTTP `201 Created` có thể kiểm chứng rất nhiều thứ — hoặc rất ít. Kết quả phụ thuộc vào việc request đi qua **controller, filter, service, repository và hạ tầng thật**, hay chỉ đi tới một controller sử dụng `OrderService` mock rồi trả response do test dựng sẵn. Cả hai cách đều có giá trị, nhưng **không được tuyên bố cùng một phạm vi đã kiểm chứng**.

Bài học tập trung vào quyết định: **giữ dependency nào là thật, thay dependency nào bằng mock/stub, và khẳng định được điều gì sau khi test PASS?**

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Xác định **đường thực thi công khai qua HTTP** và ranh giới tích hợp thực sự được kiểm tra trong Spring MVC.
2. Phân biệt `MockMvc`, `@WebMvcTest`, `@SpringBootTest` + `@AutoConfigureMockMvc` và `@SpringBootTest(RANDOM_PORT)`.
3. Chọn service, repository, PostgreSQL, HTTP provider và Kafka làm **dependency thật**, **mock**, **stub** hoặc **không tải**, tùy câu hỏi kiểm chứng.
4. Viết ví dụ JUnit 5 kiểm tra web contract với Mockito, và một integration test khác kiểm tra HTTP → Spring service → PostgreSQL bằng Testcontainers.
5. Sử dụng HTTP stub có cổng động để giữ adapter HTTP **thật**, nhưng kiểm soát response của hệ thống ngoài.
6. Giải thích những phần **chưa được kiểm chứng** như commit, transaction rollback, security filter, network/TLS, broker publishing và consumer handling.
7. Lập ma trận bằng chứng, rủi ro còn lại và kịch bản bổ sung đủ tin cậy khi chạy song song trong CI.

## 1. Chọn phạm vi bằng câu hỏi cần trả lời

Giả sử có yêu cầu đặt hàng:

> Một khách hàng gửi `POST /orders` với SKU đang bán và quantity hợp lệ thì nhận HTTP `201`, hệ thống tạo đúng một đơn hàng và một outbox event. Nếu Inventory trả hết hàng, API trả lỗi theo hợp đồng và không tạo đơn.

Ứng dụng có đường thực thi giả định:

```mermaid
flowchart LR
    CLIENT["HTTP client"] --> MVC["Spring MVC filters / controller"]
    MVC --> SVC["OrderService"]
    SVC --> INV["InventoryClient"]
    INV --> PROVIDER["Inventory HTTP API"]
    SVC --> REPO["OrderRepository"]
    REPO --> PG[("PostgreSQL")]
    SVC --> OUT["OutboxRepository"]
    OUT --> PG
    PG -.-> PUB["Outbox publisher"]
    PUB -.-> K[("Kafka broker")]
    K -.-> CONS["Consumer"]
```

Hãy tách yêu cầu thành những câu hỏi có thể kiểm chứng:

| Câu hỏi | Phần cần chạy thật | Phần có thể thay nếu ngoài mục tiêu |
|---|---|---|
| JSON sai quantity có trả `400` và error body đúng? | Spring MVC binding, validation, controller advice, filter cần kiểm tra | Service, DB, Inventory, Kafka |
| Controller gọi service với đúng request DTO? | Controller + Spring MVC | Service được mock để kiểm tra tham số |
| Service ghi order và outbox trong **cùng giao dịch**? | Service thật, repository thật, transaction manager, PostgreSQL | Inventory có thể HTTP stub; Kafka publisher chưa cần chạy |
| Inventory client gửi đúng URL/headers và xử lý `503`? | HTTP client adapter thật, serialization | Remote provider dùng HTTP stub |
| Request vào cổng HTTP thực và order được commit? | Embedded web server, filters, controller, service, PostgreSQL | Remote Inventory được stub có chủ đích |
| Broker nhận `OrderCreated` và consumer xử lý được? | Producer, Kafka broker, consumer, serializer, downstream persistence | Provider ngoài không liên quan |

Một test **không cần chạy mọi thành phần** để có giá trị. Ngược lại, test chỉ có thể khẳng định những ranh giới mà nó thực sự kích hoạt và quan sát.

## 2. Bốn loại dependency trong một HTTP integration test

Đừng dùng chung từ “mock” cho mọi trường hợp. Cách thay thế quyết định thứ mà test có thể kết luận.

| Loại | Ví dụ | Hành vi test thực sự dùng | Bằng chứng không có |
|---|---|---|---|
| **Dependency thật** | `OrderService` + `OrderRepository` + PostgreSQL Testcontainers | Code nghiệp vụ và SQL trên PostgreSQL | Nhà cung cấp Inventory ngoài nếu đã stub |
| **Mockito mock** | `@MockitoBean OrderService` | Behavior do `when(...).thenReturn(...)` hoặc `thenThrow(...)` dựng | Logic thật của service, transaction và repository |
| **Fake in-memory** | `Map<String, Order>` làm repository | State và semantics do fake tự cài đặt | Constraint, lock, MVCC, native SQL |
| **HTTP stub** | WireMock trên cổng động | Client gửi HTTP thật tới stub; stub trả response đã định nghĩa | Provider sản xuất, TLS/DNS tới provider thật |
| **Dependency bị loại khỏi context** | Kafka listener không load trong `@WebMvcTest` | Không có luồng thực thi tới thành phần đó | Startup/config/event handling của listener |
| **Embedded/test database** | H2 thay PostgreSQL | JDBC/JPA trên H2 | PostgreSQL dialect, migration và concurrency semantics |

### Phân biệt vị trí thay thế

Thay **service** bằng mock nghĩa là test dừng trước nghiệp vụ. Thay **Inventory HTTP provider** bằng stub có thể giữ **service và InventoryClient thật**, chỉ thay thế phía bên kia ranh giới mạng. Thay **PostgreSQL** bằng một mock repository thì test dừng trước persistence; dùng PostgreSQL Testcontainers giúp giữ database thật dù không cần dùng cơ sở dữ liệu chia sẻ.

Do đó, khi muốn kiểm chứng **HTTP → service → DB**, lựa chọn tốt thường là:

```text
Test HTTP client (thật)
    → Spring Boot server + MVC (thật)
    → OrderService (thật)
    → OrderRepository / OutboxRepository (thật)
    → PostgreSQL Testcontainers (thật)
    → InventoryClient (thật) → HTTP stub (thay provider ngoài)
    → Kafka publisher (chưa thuộc test này hoặc tách lifecycle)
```

Trong báo cáo test, viết rõ **“Inventory provider được thay bằng HTTP stub; producer/consumer Kafka không thuộc bài kiểm chứng”** để tránh suy luận quá phạm vi.

## 3. Chọn `MockMvc` hay HTTP server thực?

Trong Spring MVC, “test HTTP” có hai nghĩa khác nhau:

- **HTTP semantics in-process:** `MockMvc` mô phỏng request/response qua `DispatcherServlet` và web MVC infrastructure, nhưng không cần mở socket TCP.
- **HTTP request qua socket thật:** `@SpringBootTest(webEnvironment = RANDOM_PORT)` khởi động embedded web server; `TestRestTemplate` hoặc HTTP client gọi cổng đang lắng nghe.

| Cấu hình test | Context khởi động | Có TCP socket của app? | Những thành phần được bảo đảm? |
|---|---|---|---|
| `@WebMvcTest(OrderController.class)` + `MockMvc` | MVC slice tập trung controller | **Không** | MVC trong slice; service thường phải mock/cấp bean |
| `@SpringBootTest` + `@AutoConfigureMockMvc` | Context ứng dụng rộng hơn | Thông thường **không**, khi web environment mặc định `MOCK` | Bean thật nào được load; những bean bị mock vẫn là mock |
| `@SpringBootTest(RANDOM_PORT)` + `TestRestTemplate` | Full context + embedded server | **Có** | HTTP stack và các bean thật đang được cấu hình |
| `@DataJpaTest` + PostgreSQL Testcontainers | JPA slice | **Không** | Mapping, repository, SQL trên DB thật |
| `@RestClientTest` + mock HTTP server | HTTP client slice | Không cần socket tới provider | Request/response mapping của client tới mock server |

**Chú ý:** `@SpringBootTest` không tự chứng minh “tất cả dependencies đều thật”. Một bean override như `@MockitoBean OrderRepository` vẫn thay repository; một cấu hình in-memory database vẫn không phải PostgreSQL; một Kafka listener được disable sẽ không được kiểm chứng chỉ vì context đủ rộng.

### Khi nào không cần TCP?

Muốn kiểm tra `@RequestMapping`, Jackson, `@Valid`, exception handler, query/path params và response status? `MockMvc` có thể đủ và nhanh hơn.

Muốn kiểm tra port binding, HTTP encoding thực, servlet container behavior, reverse proxy forwarding, servlet filters trên server, cookies/redirects qua network hoặc HTTP client từ process khác? Cần bài test **khởi động server thật**. Dù vậy, một embedded server test chưa tái hiện toàn bộ TLS/proxy/CDN hoặc ingress của production.

## 4. Điểm vào công khai và “đường đi” mà test chạm tới

Điểm vào công khai của hệ thống là nơi client thật tương tác, chẳng hạn `POST /orders`. Có hai hướng kiểm tra hợp lý:

1. **Web contract:** kiểm tra request được parse/validate, controller gọi một collaborator và response đúng.
2. **Business integration:** gửi request vào API thật, sau đó kiểm chứng state được commit/side effect tương ứng.

Không nên tự gọi `new OrderController(serviceMock).create(dto)` rồi tuyên bố đã kiểm tra Spring MVC. Lời gọi Java trực tiếp bỏ qua `DispatcherServlet`, Jackson, conversion, validation, servlet filters và error handling ở lớp web.

### Mẫu contract giả định để dùng xuyên suốt

Các ví dụ sau sử dụng ứng dụng Orders minh họa, **không giả định repository của người học có sẵn các class này**:

```java
// Các kiểu minh họa của hợp đồng API.
record CreateOrderRequest(
    String requestId,
    String sku,
    int quantity
) {}

record CreateOrderResponse(UUID orderId) {}

interface OrderService {
    UUID create(CreateOrderRequest request);
}

@RestController
@RequestMapping("/orders")
class OrderController {
    private final OrderService service;

    OrderController(OrderService service) {
        this.service = service;
    }

    @PostMapping
    ResponseEntity<CreateOrderResponse> create(
            @Valid @RequestBody CreateOrderRequest request) {
        UUID id = service.create(request);
        return ResponseEntity.status(HttpStatus.CREATED)
            .body(new CreateOrderResponse(id));
    }
}
```

Để kiểm tra validation một cách thực chất, DTO của hệ thống cần constraint phù hợp (ví dụ `@NotBlank` trên `sku` và `@Min(1)` trên `quantity`). Java record ở trên được rút gọn cho dễ đọc, **chưa tự kích hoạt lỗi validation** nếu không có các constraint đó. Các đoạn code sau cần imports, application beans và phụ thuộc đúng phiên bản Spring của dự án.

## 5. `@WebMvcTest`: controller thật, service được thay thế

Một web-slice test có thể khai báo service mock rõ ràng:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.http.MediaType;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

import java.util.UUID;

import static org.mockito.ArgumentMatchers.argThat;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@WebMvcTest(OrderController.class)
class OrderControllerWebTest {
    @Autowired MockMvc mvc;
    @MockitoBean OrderService service;

    @Test
    void mapsRequestToServiceAndResponds201() throws Exception {
        UUID id = UUID.randomUUID();
        when(service.create(argThat(request ->
            request != null
                && request.quantity() == 2
                && request.sku().equals("BOOK-001"))))
            .thenReturn(id);

        mvc.perform(post("/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"requestId":"it-001","sku":"BOOK-001","quantity":2}
                    """))
            .andExpect(status().isCreated())
            .andExpect(content().contentTypeCompatibleWith(
                MediaType.APPLICATION_JSON))
            .andExpect(jsonPath("$.orderId").value(id.toString()));

        verify(service).create(argThat(request ->
            request != null
                && request.requestId().equals("it-001")
                && request.sku().equals("BOOK-001")
                && request.quantity() == 2));
    }
}
```

**Phiên bản:** `@MockitoBean` thuộc cơ chế bean override của Spring Framework 6.2 trở lên (phù hợp các phiên bản Spring Boot mới hỗ trợ). Một dự án Spring Boot cũ có thể dùng `org.springframework.boot.test.mock.mockito.MockBean` thay thế. Không phối trộn imports khi version không tương thích.

### Test này đã kiểm chứng

- `POST /orders` được Spring MVC định tuyến đến controller.
- JSON được chuyển thành `CreateOrderRequest` để gọi service mock.
- Controller trả HTTP `201`, Content-Type và field `orderId` tương ứng.
- Phần web infrastructure **có mặt trong slice** (converter, exception advice, filters/security nếu được load) tham gia thực thi.

### Test này chưa kiểm chứng

- Code thật của `OrderService.create` có chạy hay không.
- Kiểm tra tồn kho, idempotency và business authorization.
- Transaction propagation/rollback, SQL mapping và constraint trên PostgreSQL.
- Outbox/Kafka publish hoặc HTTP Inventory provider.

Lời gọi `verify(service)` kiểm chứng **tương tác với Mockito mock**, không phải evidence về một row được ghi. Khi mục tiêu là request mapping, mock service hoàn toàn hợp lý; khi mục tiêu là persistence, mock service là **sai vị trí thay thế**.

## 6. Lỗi đầu vào, security filter và controller advice

Một controller test chỉ có happy path `201` dễ bỏ sót hợp đồng về lỗi. Nếu API yêu cầu `quantity >= 1`, test nên gửi input invalid qua web layer:

```java
// Giả định CreateOrderRequest.quantity có @Min(1).
@Test
void rejectsNonPositiveQuantityBeforeCallingService() throws Exception {
    mvc.perform(post("/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {"requestId":"it-invalid","sku":"BOOK-001","quantity":0}
                """))
        .andExpect(status().isBadRequest());

    verifyNoInteractions(service);
}
```

Với đoạn trên, cần static import `org.mockito.Mockito.verifyNoInteractions` và validation dependency. Nếu DTO không có constraint hoặc controller thiếu `@Valid`, HTTP `400` sẽ không tự xuất hiện. Không nên sửa bằng cách cho mock service ném exception rồi khẳng định đây là bằng chứng MVC validation.

### Security có thể là ranh giới bắt buộc

Nếu Spring Security có filter chain yêu cầu authentication/CSRF, `MockMvc` có thể trả `401`/`403` thay vì `201`. Hãy setup principal/token/CSRF hợp lệ khi test happy path và có test riêng cho request không hợp lệ. Vô hiệu hóa filters bằng `@AutoConfigureMockMvc(addFilters = false)` chỉ hợp lý nếu **cố ý loại security khỏi phạm vi**; từ bài test ấy không thể kết luận authorization/CSRF đã đúng.

Tương tự, nếu ứng dụng có `@RestControllerAdvice` chuyển lỗi domain thành response thống nhất, đảm bảo advice được nạp trong slice. Lỗi `404` trả từ mock exception chỉ chứng minh **mapping của advice đối với exception đã dựng**, không chứng minh service thật có ném exception ấy trong tình huống nghiệp vụ tương ứng.

## 7. `@SpringBootTest` + `@AutoConfigureMockMvc`: service thật, không nhất thiết có HTTP socket

Một cách mở rộng khỏi web slice là chạy application context rộng hơn, nhưng vẫn gửi request qua `MockMvc`:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class OrderApiInProcessIT {

    @Autowired MockMvc mvc;

    @Test
    void createsOrderThroughSpringBeanGraph() throws Exception {
        mvc.perform(post("/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"requestId":"example-unique-id",
                     "sku":"BOOK-001","quantity":2}
                    """))
            .andExpect(status().isCreated());
    }
}
```

**Đây là ví dụ cấu trúc**, cần fixture SKU, datasource, Inventory provider/stub và các bean ứng dụng. ID cố định `example-unique-id` chỉ giúp dễ đọc; code test thực cần ID riêng theo scenario.

### Điều khác `@WebMvcTest`

Controller có thể gọi **service thật**, repository thật và các bean được scan trong application context, nếu không có mock override hoặc test configuration thay thế chúng. Nhưng bạn vẫn cần kiểm tra:

- Datasource là PostgreSQL thật hay H2/embedded?
- `InventoryClient` gọi provider thật, HTTP stub hay Mockito mock?
- `OrderService`/`OrderRepository` có bị `@MockitoBean` thay không?
- Outbox publisher có chạy nền, và Kafka listener có được enable hay không?
- Assertion chỉ nhìn HTTP status hay đọc dữ liệu đã commit?

### Điều không khác

`MockMvc` xử lý request **in-process**; nó không kiểm thử thực tế web server đang lắng nghe TCP, routing qua network hoặc TLS handshake. Nếu rủi ro nằm ở servlet container, HTTP port hoặc client ngoài process, hãy thêm bài `RANDOM_PORT`.

**Đừng nhầm “full context” với “end-to-end”.** Full context là hình dạng Spring bean graph; end-to-end là phạm vi tương tác được kích hoạt và quan sát. Một full context có Kafka/DB bị mock vẫn không kiểm chứng Kafka/DB.

## 8. `RANDOM_PORT`: chứng minh request thực sự đi qua HTTP

Khi cần kiểm chứng HTTP public entry point qua server đang lắng nghe, dùng:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrderApiHttpIT {
    @Autowired TestRestTemplate client;

    @Test
    void sendsHttpRequestToRealServer() {
        // TestRestTemplate gửi tới embedded server đã chọn cổng động.
        ResponseEntity<String> response =
            client.getForEntity("/actuator/health", String.class);
        // Chỉ assert endpoint trên nếu ứng dụng có Actuator/health thực.
    }
}
```

Ví dụ chỉ minh họa cơ chế `RANDOM_PORT`/`TestRestTemplate`; nó không phải bằng chứng giao dịch đặt hàng, và endpoint `/actuator/health` phải được ứng dụng bật. Có thể dùng `@LocalServerPort` khi cần cổng thực để cấu hình client khác.

**Sự khác biệt quan trọng:** cổng ngẫu nhiên của embedded server Spring không liên quan tới cổng được Docker map cho PostgreSQL. Nếu PostgreSQL là Testcontainers, ứng dụng trong JVM nhận URL qua `postgres.getJdbcUrl()`; test HTTP gọi app qua `TestRestTemplate` hoặc `localhost:localServerPort`.

### Cổng HTTP động giải quyết điều gì?

- Tránh xung đột giữa các server trong cùng máy/CI.
- Cho phép nhiều test application contexts mở server với cổng khác nhau.
- Khi có HTTP client thực, kiểm tra request/response encoding, servlet stack và một phần server configuration.

**Cổng động không tự cô lập dữ liệu**: hai tests vẫn có thể dùng chung PostgreSQL schema, Kafka topic, HTTP stub mappings hoặc file output. Request ID/namespace riêng vẫn cần thiết.

### Không tăng phạm vi ngẫu nhiên

Một test cần chứng minh `@RequestBody` bind JSON có thể giữ `MockMvc`. Dùng `RANDOM_PORT` khi đang cần chứng minh **tích hợp HTTP server** hoặc đường HTTP thực tới service/DB. Ngược lại, một `RANDOM_PORT` test chỉ assert `200` từ mock service chưa đủ để kiểm tra business transaction.

## 9. Chọn điểm thay thế hợp lý: giữ InventoryClient thật, stub provider ngoài

Đây là mẫu cân bằng thường hữu ích cho Orders API: muốn kiểm tra **request HTTP → controller → service → PostgreSQL**, nhưng Inventory provider ngoài không ổn định hoặc không có tài khoản thử nghiệm phù hợp. Ta vẫn dùng **InventoryClient thật** (URL, method, headers, mapping response), chỉ thay server bên ngoài bằng **WireMock**.

```mermaid
flowchart LR
    T["JUnit HTTP client"] -->|"HTTP real port"| C["Spring MVC"]
    C --> S["OrderService thật"]
    S --> G["InventoryClient thật"]
    G -->|"HTTP tới cổng động"| W["WireMock Inventory stub"]
    S --> R["Order/Outbox repositories thật"]
    R --> DB[("PostgreSQL Testcontainers")]
    S -.-> P["Publisher chưa thuộc boundary"]
```

### Ví dụ phối hợp Testcontainers và WireMock

Code dưới đây minh họa một test theo hướng trên. Giả định ứng dụng sử dụng property `inventory.base-url` để cấu hình InventoryClient, endpoint `GET /api/inventory/{sku}` trả JSON `{"available":true}`, API `POST /orders` trả `{"orderId":"..."}`, và migration đã tạo bảng `products`, `orders`, `outbox_events`.

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.github.tomakehurst.wiremock.WireMockServer;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import java.util.Map;
import java.util.UUID;

import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.options;
import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrderApiBoundaryIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_it")
            .withUsername("it")
            .withPassword("it");

    static final WireMockServer inventory =
        new WireMockServer(options().dynamicPort());

    static {
        // Start trước khi Spring context resolve inventory.base-url.
        inventory.start();
    }

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
        registry.add("inventory.base-url", inventory::baseUrl);
    }

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;

    @Test
    void orderUsesRealHttpServiceDatabaseAndStubbedInventory() {
        String suffix = UUID.randomUUID().toString();
        String sku = "BOOK-" + suffix;
        String requestId = "it-" + suffix;

        // Chỉ seed dữ liệu tham chiếu: không tự insert order.
        jdbc.update(
            "INSERT INTO products (sku, status) VALUES (?, ?)",
            sku, "ACTIVE");

        inventory.stubFor(get(urlEqualTo("/api/inventory/" + sku))
            .willReturn(okJson("{\"available\":true}")));

        ResponseEntity<JsonNode> response = http.postForEntity(
            "/orders",
            Map.of("requestId", requestId, "sku", sku, "quantity", 2),
            JsonNode.class);

        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.CREATED);
        assertThat(response.getBody()).isNotNull();
        UUID id = UUID.fromString(
            response.getBody().path("orderId").asText());

        Long orders = jdbc.queryForObject(
            "SELECT COUNT(*) FROM orders WHERE id = ? AND request_id = ?",
            Long.class, id, requestId);
        Long outbox = jdbc.queryForObject(
            "SELECT COUNT(*) FROM outbox_events " +
            "WHERE aggregate_id = ? AND event_type = ?",
            Long.class, id, "OrderCreated");

        assertThat(orders).isEqualTo(1L);
        assertThat(outbox).isEqualTo(1L);
        inventory.verify(1, getRequestedFor(
            urlEqualTo("/api/inventory/" + sku)));
    }

    @AfterAll
    static void stopInventory() {
        inventory.stop();
    }
}
```

**Giới hạn và điều kiện:** đây là code **mẫu kiến trúc**, chưa được compile/chạy trong repository cụ thể. Cần application và DTO thực, migrations/schema, Spring/JUnit/JDBC/AssertJ, PostgreSQL Testcontainers, WireMock, network runtime và cấu hình InventoryClient đọc đúng property. Nếu app có Inventory response schema khác, endpoint hoặc auth khác, hãy sửa stub **theo hợp đồng thật**, không ép production code chạy theo response tự nghĩ ra.

### Phân tích bằng chứng của ví dụ

| Bằng chứng được quan sát | Điều có thể kết luận |
|---|---|
| `TestRestTemplate` nhận `201` từ `RANDOM_PORT` | Server HTTP, Spring MVC và đường request được kích hoạt |
| WireMock nhận một `GET` đúng URL | InventoryClient thật đã gửi HTTP tới stub theo hợp đồng request được cấu hình |
| `orders` có đúng row theo `requestId` | Persistence sau request trên PostgreSQL thật |
| `outbox_events` có row liên kết order | Outbox được ghi ở happy path |
| Provider Inventory ngoài không được gọi | Test **chưa** chứng minh compatibility với provider thật |
| Không có assert Kafka broker/consumer | Test **chưa** chứng minh outbox đã publish hay consumer xử lý |

**Cẩn trọng lifecycle:** Ví dụ dùng WireMock server tĩnh và đóng ở `@AfterAll`; `@DirtiesContext` giúp tránh reuse Spring context có `inventory.base-url` trỏ tới stub đã dừng. Trong suite thật, hãy bảo đảm class không chạy methods song song cùng reset stub; dùng SKU/URL riêng cho mappings. Tùy dự án, có thể dùng WireMock JUnit extension hoặc quản lý stub bằng test configuration phù hợp. Không tự gọi `resetAll()` khi những tests khác đang sử dụng cùng stub.

**Cẩn trọng outbox:** Nếu ứng dụng có publisher nền tự xóa hoặc chuyển outbox ngay sau commit, assertion “outbox còn đúng một row” có thể không còn phù hợp. Với bài chỉ kiểm tra HTTP → DB atomic write, tách/disable publisher có chủ đích hoặc assert trạng thái bền vững theo thiết kế thật; bài publish Kafka thuộc scenario khác.

## 10. Vì sao không mock cả `InventoryClient` và `OrderRepository`?

Giả sử test được viết như sau:

```java
@SpringBootTest(webEnvironment =
    SpringBootTest.WebEnvironment.RANDOM_PORT)
class TooBroadClaimIT {
    @MockitoBean OrderService service;
    @MockitoBean OrderRepository repository;
    @MockitoBean InventoryClient inventoryClient;

    // Test có thể trả 201 theo mock nhưng không ghi gì xuống DB.
}
```

Dù test có một embedded HTTP server thực, phần lớn luồng nghiệp vụ và persistence đã bị loại khỏi đường thực thi. Nó chỉ có giá trị nếu câu hỏi là **HTTP wiring hoặc controller behavior trong full context**, không thể dùng để khẳng định “hệ thống tạo đơn và outbox chính xác”.

### Ba lựa chọn thay thế và giá trị của mỗi lựa chọn

| Thay thế ở đâu? | Vẫn giữ được gì? | Mất bằng chứng nào? |
|---|---|---|
| `OrderService` → Mockito mock | Spring MVC routing, controller và HTTP server | Toàn bộ service, repository, transaction, Inventory orchestration |
| `InventoryClient` → Mockito mock | Controller, service, PostgreSQL transaction có thể vẫn thật | URL/header/serialization/HTTP errors thật của Inventory client |
| Inventory **provider** → WireMock | Controller, service, HTTP client adapter, PostgreSQL đều có thể thật | Compatibility với provider môi trường ngoài, DNS/TLS thực |
| PostgreSQL → H2 | Service, repository/JPA trên H2 | PostgreSQL dialect, native queries, constraint và MVCC cụ thể |
| Kafka producer → mock | HTTP → service → DB/outbox nếu vẫn thật | Kafka serialization, network, retries, broker acks |

Chọn **ranh giới thay thế xa nhất có thể khỏi hành vi đang kiểm chứng** nhưng đủ để test độc lập và ổn định. Ví dụ muốn bắt lỗi request header của InventoryClient thì không mock client; hãy stub server để giữ request formation thật.

### Tránh “test toàn context” nhưng chỉ xác nhận số mock calls

Một `@SpringBootTest(RANDOM_PORT)` với service/repository thật nên có assertion sau request lên DB hoặc event state. Nếu chỉ `verify(mock).called()`, đang bỏ qua cơ hội kiểm tra phần tích hợp mà test tốn nhiều thời gian khởi tạo. Ngược lại, một web slice nhỏ cho đúng câu hỏi thường nhanh hơn và rõ hơn.

## 11. Kiểm tra nhánh lỗi mà không làm mất phạm vi tích hợp

Happy path chỉ là một nửa hợp đồng API. Những lỗi như hết tồn kho, provider `503`, request trùng idempotency key và database transaction failure thường cho thấy có chọn dependency thay thế đúng hay không.

### Trường hợp A: request sai — ưu tiên web slice

**Given:** `quantity=0` vi phạm `@Min(1)`. **When:** gọi `POST /orders`. **Then:** controller trả lỗi validation và không gọi service. Phạm vi cần thiết là Spring MVC validation và error mapping; không cần khởi động PostgreSQL/Kafka cho từng trường hợp giá trị sai nếu service chưa được gọi.

### Trường hợp B: provider hết hàng — giữ client HTTP thật

**Given:** Inventory HTTP stub trả body `{"available":false}`. **When:** tạo order. **Then:** API trả mã lỗi được **hợp đồng nghiệp vụ** quy định và không tạo order/outbox cho request. Service thật phải xử lý response của InventoryClient thật.

```java
// Đoạn mã bổ sung cho OrderApiBoundaryIT ở mục 9.
String sku = "BOOK-" + UUID.randomUUID();
String requestId = "it-" + UUID.randomUUID();

jdbc.update(
    "INSERT INTO products (sku, status) VALUES (?, ?)",
    sku, "ACTIVE");

inventory.stubFor(get(urlEqualTo("/api/inventory/" + sku))
    .willReturn(okJson("{\"available\":false}")));

ResponseEntity<JsonNode> response = http.postForEntity(
    "/orders",
    Map.of("requestId", requestId, "sku", sku, "quantity", 1),
    JsonNode.class);

// Ví dụ hợp đồng định nghĩa 409 cho tình huống hết hàng.
assertThat(response.getStatusCode()).isEqualTo(HttpStatus.CONFLICT);

Long count = jdbc.queryForObject(
    "SELECT COUNT(*) FROM orders WHERE request_id = ?",
    Long.class, requestId);
assertThat(count).isZero();
```

Đoạn code giả định doanh nghiệp chọn `409 Conflict` khi hết hàng và không tạo order. Nếu hệ thống dùng `422` hoặc error contract khác, đổi oracle theo yêu cầu đã xác nhận; không tự chọn status để test xanh. Nếu ứng dụng có audit record cho request thất bại, một row audit là chấp nhận được khi hợp đồng cho phép, nhưng **không được tạo một order đã xác nhận sai**.

### Trường hợp C: Inventory trả `503` — kiểm tra policy hồi phục

HTTP stub có thể trả status `503`, header `Retry-After` hoặc cố tình giữ kết nối chậm. Kiểm tra application behavior theo policy:

| Chính sách ứng dụng | Điều cần assert |
|---|---|
| Fail fast và trả lỗi upstream | HTTP status/error body phù hợp, không tạo order ngoài ý muốn |
| Retry hữu hạn | Số lần gọi upstream nằm trong giới hạn; không phát sinh nhiều đơn |
| Circuit breaker | Khi mở circuit, request fail/fallback theo hợp đồng, không treo vô hạn |
| Fallback từ cache | Giá trị cache phải đủ mới và phù hợp quy tắc, không tự coi hết hàng/còn hàng |
| Timeout | Có deadline và error response; không chờ vô hạn hoặc leak resources |

Nếu mock `InventoryClient` ném `RuntimeException` ngay, test có thể kiểm tra **service branch** nhưng không kiểm chứng HTTP status-to-exception mapping, header, timeout hay retry ở client adapter. Để kiểm tra những phần ấy, giữ adapter thật và dùng HTTP stub theo giao thức.

### Trường hợp D: request trùng

Hai HTTP requests cùng `requestId` có thể đến đồng thời. Test sử dụng service/DB thật mới kiểm chứng được unique constraint, transaction isolation và logic idempotency. Một web slice dùng mock trả cùng `orderId` ở hai lần gọi **không chứng minh** database ngăn tạo hai row.

Khi test replay, **giữ request ID trong cùng scenario** nhưng tạo ID mới giữa các scenarios. Oracle phải nêu rõ hợp đồng: trả lại cùng response, trả `409` hay trạng thái chờ, và tổng số order/outbox bền vững được phép.

## 12. Các ranh giới HTTP dễ bị bỏ sót khi thay dependency

Một route đúng không đủ để kết luận HTTP interface được bảo vệ và tương tác chuẩn ở các khía cạnh khác.

| Ranh giới | Test nên chạy thật | Nếu bị loại/mocking thì còn rủi ro gì? |
|---|---|---|
| **Authentication** | Spring Security filter chain, authentication setup | `401`/`403`/redirect, token verification khác production |
| **Authorization** | Principal/roles/tenant và policy service nếu đó là mục tiêu | User có thể truy cập dữ liệu tenant khác |
| **CSRF** | Servlet security và `POST` mutation | Test tắt filters không phát hiện CSRF policy |
| **Validation** | Jackson, Bean Validation, controller advice | Dữ liệu lỗi lọt vào service hoặc response sai |
| **Headers** | Content-Type, Accept, correlation ID, caching/security headers | Proxy/client không trao đổi đúng hợp đồng |
| **Encoding** | HTTP client/server thực, charset, non-ASCII | Body/file hoặc path/query bị chuyển mã sai |
| **Cookies & redirect** | Servlet server/session behavior nếu có | Client không giữ session/redirect như dự kiến |
| **Size/time limits** | Server/client configuration và dependency chậm có kiểm soát | Request treo, body quá lớn hoặc client không áp timeout |
| **Error format** | `@RestControllerAdvice`, `ProblemDetail`/custom error DTO | Lỗi business bị trả HTTP `500` không đúng hợp đồng |

Nếu validation hiện diện nhưng security bị tắt, hãy mô tả test là **validation ngoài security boundary**. Nếu kiểm tra authorization, một HTTP integration test với principal hoặc token phù hợp và service thật có thể cần thiết vì policy không chỉ nằm ở controller.

### Phân biệt xác thực từ unit helper và HTTP filter chain

Ví dụ `@WithMockUser` có thể cấp test authentication context cho một `MockMvc` test có Spring Security support; nó không chứng minh JWT filter đọc chữ ký token qua HTTP header thật. Nếu rủi ro là token parser, issuer/audience, signature hoặc tenant claims, cần test có filter thật và một token thử nghiệm hợp lệ/không hợp lệ theo đúng cấu hình xác thực đang dùng.

Ngược lại, nếu mục tiêu chỉ là kiểm tra controller mapping khi đã có user authenticated, `@WithMockUser` là công cụ hợp lý để giảm chi phí setup.

### Một request có thể bị filter từ chối trước khi tới controller

Khi test status `400` cho body invalid nhưng thực tế nhận `403`, không nên kết luận validation sai ngay: có thể request thiếu CSRF hoặc authorization. Hãy đọc response/filter chain và setup điều kiện security đúng. Sau đó mới đánh giá validation.

## 13. Transaction của test thread khác transaction của HTTP server

Một nguồn kết luận sai thường gặp trong Spring integration tests:

```java
@SpringBootTest(webEnvironment =
    SpringBootTest.WebEnvironment.RANDOM_PORT)
@Transactional
class MisleadingRollbackIT {
    // TestRestTemplate chạy HTTP request ở server thread,
    // không cùng transaction với test-managed transaction của JUnit.
}
```

Spring TestContext có thể mở transaction cho **test thread** và rollback khi method kết thúc. Nhưng request gửi qua `TestRestTemplate` được embedded server xử lý trong **thread khác**, có transaction riêng nếu service khai báo `@Transactional`. Dữ liệu server đã commit **không bị rollback** chỉ vì test method có `@Transactional`.

```mermaid
sequenceDiagram
    participant J as JUnit test thread
    participant H as HTTP server thread
    participant DB as PostgreSQL
    J->>H: POST /orders
    H->>DB: BEGIN; INSERT orders; INSERT outbox
    DB-->>H: COMMIT thành công
    H-->>J: 201 Created
    J->>DB: SELECT kiểm tra order/outbox
    Note over J,DB: Rollback test thread không đảo ngược commit của H
```

### Hệ quả cho thiết kế fixture

- Dữ liệu `Given` phải được commit trước khi HTTP server đọc nếu setup đang trong một test transaction chưa commit. Nếu không, server có thể **không thấy fixture** hoặc bị chặn bởi lock.
- Dùng `requestId`/SKU có UUID riêng và cleanup có phạm vi, hoặc dùng container/schema riêng theo test class.
- Query oracle trên dữ liệu **đã commit**; không chỉ đọc entity cached trong JPA persistence context của test.
- Tránh `TRUNCATE` toàn bảng ở `@AfterEach` nếu có nhiều tests dùng chung DB song song.

### Test rollback phải gây lỗi đúng thời điểm

Để chứng minh order và outbox **atomic trong PostgreSQL**:

1. Seed fixture hợp lệ để request đi qua validation và Inventory.
2. Gây lỗi khi ghi outbox **bên trong transaction ghi order** (ví dụ lỗi constraint có kiểm soát).
3. Gửi HTTP request qua controller/service thật.
4. Assert response lỗi theo hợp đồng; sau đó query DB bằng connection khác.
5. Assert **không có order/outbox bền vững** cho `requestId`.

Nếu gây lỗi khi publisher phát Kafka **sau DB commit**, order/outbox không thể tự rollback vì transaction đã kết thúc. Đó là test failure path của outbox publishing, không phải bài rollback DB.

### `saveAndFlush` khác `commit`

Trong `@DataJpaTest`, `saveAndFlush` có thể gửi SQL xuống PostgreSQL nhưng test vẫn rollback cuối method. Một constraint deferred tới commit hoặc logic đồng bộ sau commit sẽ không được chứng minh đầy đủ chỉ bằng flush. Khi claim cần commit boundary, phải đưa commit vào test design và quan sát trạng thái từ transaction khác.

## 14. Kafka và outbox: ranh giới messaging không tự xuất hiện vì có HTTP

Nhiều hệ thống sử dụng outbox để giảm rủi ro DB commit thành công nhưng message Kafka phát thất bại. Phải tách các lời khẳng định:

| Test setup | Có thể kết luận | Chưa thể kết luận |
|---|---|---|
| HTTP → DB + row outbox | Order/outbox được ghi theo transaction của happy path | Broker nhận event |
| Publisher mock; assert `verify(send)` | Code gọi mock với event đã dựng | Kafka producer/serializer/network thực |
| Publisher thật + Kafka Testcontainers | Message có thể tới broker thử nghiệm | Consumer đã xử lý message |
| Listener thật + Kafka Testcontainers | Consumer deserialize/handle event theo setup | HTTP → outbox → publisher được nối nếu chỉ gửi event bằng tay |
| Full flow HTTP → DB → publisher → Kafka → consumer | Có thể quan sát business flow trong môi trường test | Provider production, HA, mạng production, race chưa được dựng |

Khi test mục tiêu là **consumer side effect**, đợi bằng polling có timeout theo event ID thay vì `Thread.sleep`:

```java
// Giả định event thật đã được publish tới Kafka Testcontainers.
await().atMost(Duration.ofSeconds(15)).untilAsserted(() -> {
    assertThat(notificationRepository.countByEventId(eventId))
        .isEqualTo(1L);
});
```

Đây là mẫu dùng Awaitility; repository/event ID thuộc ứng dụng giả định. Để kiểm tra redelivery/idempotency, cần chứng minh **lần gửi lại đã đi qua listener** trước khi assert tác dụng phụ không tăng. Một row notification duy nhất ngay sau lần đầu chưa chứng minh event thứ hai đã được xử lý.

### Không để publisher nền làm bẩn bài HTTP → DB

Trong class kiểm tra transaction order/outbox, có thể tắt publisher nền bằng property test được ứng dụng hỗ trợ hoặc cô lập worker lifecycle, để row outbox không bị xử lý giữa thời điểm commit và assertion. Đây là **quyết định boundary có chủ đích**, không phải cách che lỗi: bài Kafka end-to-end riêng sẽ bật publisher và broker thật để kiểm chứng phần còn lại.

## 15. Provider HTTP: stub đúng contract, không phải “mọi response đều 200”

Một HTTP stub chỉ đáng tin khi mô phỏng **hợp đồng có cơ sở**. Nếu provider thật trả `202 Accepted` cùng task ID, nhưng test dựng `200 OK` cùng body boolean, client có thể được code sai mà test vẫn xanh.

Thiết kế stub phải chú ý:

- HTTP method và URL/path/query chính xác, bao gồm encoding của SKU có ký tự đặc biệt.
- Header `Authorization`, `Accept`, `Content-Type`, correlation ID và timeout.
- Response status/body/error schema đúng theo phiên bản hợp đồng.
- Các trường hợp provider trả `404`, `409`, `429`, `503` hoặc dữ liệu malformed theo điều kiện được phép.
- Retry/backoff, giới hạn thời gian, circuit-breaker nếu yêu cầu ứng dụng có.
- Nguyên tắc idempotency nếu client có thể gửi lại request mutating.

### Chọn hình thức HTTP test double

| Cơ chế | HTTP socket tới provider giả? | Khi nào phù hợp? |
|---|---|---|
| Mockito mock `InventoryClient` | Không | Chỉ muốn service orchestration và branch behavior |
| `MockRestServiceServer` | Không, intercept request theo client integration | Tập trung request builder/response parser trong JVM |
| WireMock/HTTP server động | Có, tới HTTP stub | Kiểm tra URL/headers/serialization và network stack ở client |
| Provider sandbox/staging | Có, tới provider do bên ngoài vận hành | Kiểm chứng compatibility/live behavior với quota/contract đã quản lý |

**Đừng giả định “có socket là đã test provider”.** WireMock vẫn là một server do test điều khiển, khác provider thật ở authentication, rate limit, timing, TLS, error body hoặc behavior khi deployment thay đổi. Cần contract testing hoặc kiểm tra sandbox phù hợp đối với phần tích hợp đó.

## 16. Tính đúng của URL, cổng và vị trí mạng

Một sai lầm thường gặp là dùng cùng một hostname cho mọi client, trong khi ứng dụng Spring và dependency có thể nằm ở các vị trí khác nhau.

| Client | Server | Endpoint đúng về nguyên tắc |
|---|---|---|
| JVM test | Spring Boot `RANDOM_PORT` trong cùng JVM | `TestRestTemplate` hoặc `localhost:@LocalServerPort` |
| Spring Boot JVM | PostgreSQL Testcontainers | `postgres.getJdbcUrl()` |
| Spring Boot JVM | WireMock chạy trong JVM | `inventory.baseUrl()` chứa cổng động |
| JVM test | App container do Testcontainers khởi động | `app.getHost()` + `app.getMappedPort(8080)` |
| App container | PostgreSQL container trong cùng Docker network | `orders-db:5432` nếu DB có network alias `orders-db` |
| App container | HTTP stub container cùng Docker network | `inventory-mock:8080` theo alias và cổng nội bộ |

Không đưa `orders-db:5432` vào Spring Boot JVM trên host rồi kỳ vọng Docker alias phân giải được; cũng không đưa `localhost:5432` vào app container và nghĩ nó sẽ trỏ tới PostgreSQL container khác. **Host mapped port** và **network alias + internal port** phục vụ các vị trí client khác nhau.

Nếu test pass local nhưng fail CI, kiểm tra cổng động, Docker availability, `getHost()`, network alias và lifecycle trước khi tăng timeout một cách thiếu căn cứ.

## 17. Ma trận quyết định: dependency thật, dependency thay thế và phần rủi ro còn lại

Một ma trận giúp reviewer phân biệt **tên class test** với **bằng chứng test thật sự tạo ra**. Đây là ma trận minh họa cho yêu cầu `REQ-ORDER-01` đã nêu ở đầu bài.

| Kịch bản | Điểm vào / công cụ | Component thật | Component thay thế/không chạy | Oracle | Phần rủi ro còn lại |
|---|---|---|---|---|---|
| `WEB-VALID` | `@WebMvcTest` + MockMvc | MVC, controller, JSON | Service mock, DB/Kafka vắng | `201`, body, request mapping | Service/DB/transaction |
| `WEB-INVALID` | `@WebMvcTest` + MockMvc | Validation/advice đã load | Service mock | `400`, service không gọi | Hành vi error khi service thật ném lỗi |
| `SEC-AUTH` | MVC với security thật | Security filter + controller | Service mock nếu ngoài scope | `401/403` đúng policy | Business authorization nếu nằm trong service |
| `HTTP-DB-OK` | `RANDOM_PORT` + HTTP client | Web, service, repositories, PostgreSQL | Inventory provider HTTP stub; Kafka chưa chạy | `201`, order + outbox committed | Provider ngoài, broker/consumer |
| `HTTP-DB-ROLLBACK` | `RANDOM_PORT` + injected DB fault | Service transaction + PostgreSQL | Inventory stub, publisher không chạy | Không có order/outbox sau lỗi | Kafka delivery/retry |
| `HTTP-UPSTREAM-503` | `RANDOM_PORT` + WireMock | InventoryClient, service, web | Provider ngoài stub | Error policy, số HTTP attempts, DB state | Provider thực, rate limit production |
| `DB-QUERY` | `@DataJpaTest` + PostgreSQL | Entity/repository, SQL/DB | Controller/service vắng | Query/constraint trên PG | HTTP/service orchestration |
| `EVENT-CONSUMER` | Kafka Testcontainers | Kafka listener, deserializer, DB side effect | HTTP controller không chạy | Notification theo event ID | HTTP → producer → broker |
| `HTTP-FULL-FLOW` | HTTP + DB + Kafka Testcontainers | Toàn chuỗi trong môi trường test | Inventory provider có thể stub | Order và consumer outcome | Provider production và failure modes chưa dựng |

### Cách đọc ma trận

Một ô “dependency vắng” **không phải lỗi** nếu câu hỏi kiểm chứng nằm ngoài dependency đó. Vấn đề là **claim**: không được lấy PASS của `WEB-VALID` để nói `OrderService` đã ghi order, cũng không lấy PASS của `HTTP-DB-OK` để nói Kafka consumer đã xử lý event.

Một bài integration tốt không nhất thiết là bài dài nhất. Nó là bài có **phạm vi hợp lý**, fixture đủ, setup ổn định và oracle chứng minh đúng hành vi quan trọng. Khi nhiều slice đã chứng minh mapping và JSON, ta có thể dành ít full-path tests cho những điểm nối có rủi ro transaction, wiring hoặc concurrency cao thay vì lặp lại tất cả input permutations.

### Mẫu ghi quyết định cho pull request

```text
Requirement: REQ-ORDER-01 / tạo đơn thành công
Test: OrderApiBoundaryIT.orderUsesRealHttpServiceDatabaseAndStubbedInventory
Public entry: POST /orders qua server RANDOM_PORT
Real: controller, filter đã bật, service, repository, PostgreSQL,
      InventoryClient, HTTP transport tới WireMock
Replaced: Inventory provider ngoài bằng WireMock
Excluded: Kafka publisher/consumer khỏi scenario này
Oracle: HTTP 201; 1 orders row; 1 outbox row; 1 GET inventory stub
Not proven: provider production; Kafka publish/consume; DB rollback
Follow-up test: DB rollback; Kafka consumer; provider contract
```

Mẫu này giúp các reviewer thấy được **điểm cắt**, không cần dựa vào tên “integration” hoặc một annotation cụ thể.

## 18. Giữ phạm vi ổn định khi chạy trong CI

Khi chuyển từ IDE sang CI, test không nên vô tình đổi từ PostgreSQL thật sang H2, từ WireMock sang provider staging, hoặc tắt mất security filters chỉ để vượt lỗi môi trường. Điều đó làm **thay đổi bằng chứng** mà test kiểm tra.

### Ba dạng sai lệch thường gặp

**1. Cấu hình môi trường:** Máy local có `INVENTORY_BASE_URL` trỏ tới sandbox, CI dùng property test trỏ tới stub, một số profiles lại tạo `@MockitoBean InventoryClient`. Ba tình huống khác nhau phải được đặt tên hoặc cấu hình rõ; cùng một class không nên âm thầm đổi boundary theo môi trường.

**2. Spring TestContext cache:** Một context có datasource/stub URL động được cache để tái sử dụng, nhưng PostgreSQL container hoặc WireMock instance đã stop cuối class trước. Class sau có thể nhận `Connection refused`. Cần khớp lifecycle container với context, tách context khi property thay đổi, hoặc dùng `@DirtiesContext` có chủ đích. Không thêm annotation dọn context vào mọi test một cách mù quáng vì chi phí startup.

**3. Dữ liệu/namespace dùng chung:** Hai tests chạy song song cùng reset WireMock, xóa bảng `orders`, dùng chung request ID hoặc Kafka group. `RANDOM_PORT` không ngăn được lỗi này. Cần fixture riêng, stub mappings theo SKU/ID và cleanup theo ownership; với destructive DB tests có thể dùng PostgreSQL container/schema riêng.

### Checklist môi trường thực thi

| Điều kiện | Cách xác minh | Nếu sai sẽ xảy ra gì? |
|---|---|---|
| Container runtime khả dụng | Testcontainers tạo được PostgreSQL container | Test không khởi động dependency |
| Image/version DB phù hợp | Pin image version được hỗ trợ, migrations chạy | SQL/constraint khác mong đợi |
| Cổng động được truyền đúng | `getJdbcUrl()`, `WireMockServer.baseUrl()`, `TestRestTemplate` | Connection refused hoặc gọi sai server |
| Security/validation nhất quán | Active profile, filter/advice chain có chủ đích | Status `403`/`400` thay đổi bất ngờ |
| Fixture độc lập | `requestId`, SKU, event ID duy nhất theo scenario | Unique conflicts, false positives |
| Publisher/consumer có lifecycle rõ | Bật/tắt theo đúng boundary | Outbox race, event thừa, flaky assert |
| Context cache an toàn | Container/stub còn sống khi context dùng URL | Class chạy riêng PASS nhưng suite FAIL |
| Async assertions hữu hạn | Polling theo event ID với timeout | Flaky sleep hoặc CI treo |
| Test báo đúng kết quả | JUnit report có test executed, không skipped | Build xanh nhưng không kiểm chứng |

### Một nguyên tắc cho lỗi chỉ xuất hiện trên CI

Thay vì tăng `Thread.sleep(5000)` hoặc bật retry vô hạn, hãy xác định **client/server nằm ở đâu, dependency đã sẵn sàng chưa, fixture nào thuộc test và action nào thật sự kết thúc**. Với PostgreSQL, đọc transaction đã commit; với Kafka, đợi consumer side effect; với WireMock, kiểm tra request journal theo URL/ID. Timeout phải có giới hạn và để lại log tương quan với scenario.

## 19. Bài thực hành: chọn dependency theo ranh giới Orders API

**Bối cảnh:** Bạn sở hữu `POST /orders` của một Spring Boot service. API nhận `requestId`, `sku`, `quantity`, kiểm tra Inventory qua HTTP, ghi `orders` và `outbox_events` trong PostgreSQL, sau đó publisher gửi event lên Kafka. Có bốn yêu cầu:

- `REQ-A`: body sai `quantity` phải trả lỗi validation chuẩn.
- `REQ-B`: nếu Inventory còn hàng, tạo đúng một order và một outbox record.
- `REQ-C`: nếu lỗi ghi outbox trước commit, toàn bộ order transaction rollback.
- `REQ-D`: consumer nhận `OrderCreated` phải tạo một notification, không tạo lặp khi nhận lại event.

### Phần A — Chọn lớp test nhỏ nhất

Với `REQ-A`, viết `@WebMvcTest` dùng `MockMvc` và `@MockitoBean OrderService`. Test các payload: thiếu SKU, quantity bằng 0, quantity âm và JSON sai type. Chỉ giữ các case mà contract/validation thật quy định; assert HTTP status, error body và **service không bị gọi** khi request bị từ chối ở web layer.

**Câu hỏi:** nếu security filter trả `403` trước validation, cần setup gì để test đúng `REQ-A`? Khi nào nên thêm một bài test security riêng thay vì tắt filter?

### Phần B — Nối HTTP → service → PostgreSQL

Với `REQ-B`, viết `@SpringBootTest(RANDOM_PORT)` và PostgreSQL Testcontainers. Chạy `OrderService`/repository thật, dùng WireMock với cổng động làm Inventory provider. Tạo SKU/request ID mới, seed duy nhất dữ liệu tham chiếu, gọi HTTP và kiểm tra:

1. `201` và body chứa order ID hợp lệ.
2. Có đúng một order theo request ID và đúng một outbox record liên kết.
3. Inventory HTTP stub ghi nhận đúng method/URL và các header bắt buộc theo contract.
4. Không giả định Kafka đã nhận event; xác định riêng bài kiểm chứng publisher/consumer.

**Câu hỏi:** nếu thay `OrderRepository` bằng mock vì Testcontainers khởi động chậm, test còn chứng minh được `REQ-B` không? Vì sao?

### Phần C — Gây lỗi và kiểm tra transaction

Với `REQ-C`, gây lỗi ghi outbox **trong transaction** sau khi tạo order tạm thời. Dùng request ID riêng, gọi API qua HTTP và query DB sau khi request hoàn tất. Assert **không còn order/outbox đã commit**.

**Câu hỏi:** vì sao một failure của Kafka publisher sau commit không phải bằng chứng transaction rollback? Vì sao `@Transactional` đặt trên test method không tự dọn request do server thread commit?

### Phần D — Kiểm tra messaging

Với `REQ-D`, xây dựng Kafka Testcontainers test kích hoạt listener thật bằng event có `eventId` riêng; chờ notification row tương ứng và quan sát hành vi redelivery. Gửi lại **cùng event ID trong scenario**, nhưng dùng ID khác giữa các scenarios. Bắt buộc xác nhận message thứ hai đã được consumer xử lý hoặc từ chối có chủ đích trước khi kết luận không có tác dụng phụ trùng.

**Câu hỏi:** nếu chỉ `verify(kafkaTemplateMock).send(...)` trong HTTP IT, phần nào của `REQ-D` vẫn chưa được kiểm chứng?

### Phần E — Lập ma trận kết quả

Điền bảng sau dựa trên chính các bài test bạn viết:

| Test | HTTP thật? | Service thật? | PostgreSQL thật? | Inventory provider thật? | Kafka broker/consumer thật? | Oracle |
|---|---|---|---|---|---|---|
| `WEB-VALIDATION` | Không, MockMvc | Không, mock | Không | Không | Không | `400` và mock không gọi |
| `HTTP-ORDER-IT` | Có | Có | Có | Không, WireMock | Không trong scenario | `201` + order/outbox + request stub |
| `HTTP-ROLLBACK-IT` | Có | Có | Có | Có thể stub | Không cần | Không có partial commit |
| `KAFKA-CONSUMER-IT` | Không cần | Listener/service thật | Tùy side effect | Không liên quan | Có | Notification và idempotency theo event ID |

**Tiêu chí đạt:** có thể giải thích bằng một câu cụ thể **dependency nào được thay, vì sao, và điều gì vẫn chưa được chứng minh** cho từng test. Không thêm mock vào thành phần chính chỉ để làm bài nhanh xanh.

## 20. Những cách làm tạo cảm giác tích hợp nhưng không có bằng chứng

| Cách làm | Vì sao thiếu bằng chứng | Hướng sửa |
|---|---|---|
| Đặt tên `OrderIntegrationTest` nhưng chỉ `@WebMvcTest` + mock service | Test chỉ chạy MVC boundary | Đổi mô tả scope hoặc bổ sung HTTP → DB test |
| Dùng `@SpringBootTest` nhưng mock repository | Không có SQL, constraint hay transaction thật | Giữ repository/DB thật khi mục tiêu là persistence |
| Chỉ assert HTTP `201` | Không thấy order/outbox đã commit hay chưa | Query theo request/order ID |
| Stub Inventory bằng boolean trả về từ Mockito | Không kiểm tra HTTP client adapter | Dùng HTTP stub khi cần verify request/response protocol |
| Dùng H2 để tuyên bố PostgreSQL transaction đúng | Khác dialect, constraint, MVCC | Dùng PostgreSQL Testcontainers |
| Xóa hết tables ở `@AfterEach` | Có thể xóa dữ liệu test song song | Cleanup theo scenario hoặc container riêng |
| Dùng `localhost:5432` cố định cho Testcontainers | Mapping host port là động | `getJdbcUrl()` |
| Tắt security filters ở mọi test | Không kiểm tra authentication/authorization | Giữ filter theo yêu cầu hoặc có bộ security tests riêng |
| Dùng outbox row để tuyên bố Kafka consumer xử lý | Chưa có bằng chứng broker/consumer | Thêm Kafka test và oracle side effect |
| Gây lỗi Kafka sau commit rồi đợi DB rollback | Transaction DB đã hoàn tất | Gây lỗi **trước DB commit** để test atomic rollback |
| Test chỉ pass khi chạy sau class khác | Fixture hoặc context dependency ngầm | Setup độc lập; lifecycle rõ |
| Retry vô hạn khi CI flaky | Che timing và bug thực | Điều phối readiness, await hữu hạn, log nguyên nhân |

## 21. Checklist review một HTTP/Spring MVC integration test

- [ ] Câu hỏi kiểm chứng đã xác định **public entry point** và business invariant/HTTP contract cần assert.
- [ ] Đã liệt kê bean **thật**, **mock/spy/fake**, **HTTP stub** và bean **không load**.
- [ ] `MockMvc` được mô tả là **in-process**, không tuyên bố đã kiểm tra TCP/socket.
- [ ] `RANDOM_PORT` được dùng khi mục tiêu cần embedded HTTP server thật; client lấy port động.
- [ ] Web slice có validation, advice và security filter đúng phạm vi đã chọn.
- [ ] Không tuyên bố service/DB/Kafka đúng chỉ vì Mockito verify thành công.
- [ ] Với test transaction, service, repository và PostgreSQL thật vẫn nằm trên đường thực thi.
- [ ] Dùng PostgreSQL Testcontainers khi kiểm tra PostgreSQL SQL/constraint/isolation; không ngộ nhận H2.
- [ ] InventoryClient được giữ thật nếu cần kiểm tra URL/header/serialization; provider có thể được stub theo hợp đồng.
- [ ] HTTP stub dùng cổng động, chỉ trả response có cơ sở; không tự xem stub là provider production.
- [ ] Test assertion kiểm tra response **và** dữ liệu/side effect đã commit theo request/event ID.
- [ ] `@Transactional` ở test thread không bị nhầm với server transaction của HTTP request.
- [ ] Bài rollback gây lỗi bên trong DB transaction trước commit và đọc lại trạng thái sau failure.
- [ ] Outbox row không bị coi là bằng chứng Kafka broker/consumer đã xử lý.
- [ ] Nếu test messaging, có broker/consumer thật và polling theo side effect với timeout.
- [ ] Fixture, request ID, SKU, event ID và stub mappings có phạm vi để chạy song song.
- [ ] Spring TestContext caching tương thích với lifecycle container và stub; không reuse endpoint đã dừng.
- [ ] Port, profile, image version, migrations, security và test dependencies nhất quán trên local/CI.
- [ ] Có ma trận **đã kiểm chứng / chưa kiểm chứng / bài bổ sung** cho các yêu cầu rủi ro cao.
- [ ] Test báo rõ số cases thực thi, không lấy 0 tests/skipped hoặc mock-only PASS làm bằng chứng hệ thống.

**Kết luận:** Giữ phạm vi tích hợp rõ không đồng nghĩa “càng nhiều dependency thật càng tốt”, mà là **giữ thật mọi thành phần cần thiết để chứng minh yêu cầu và chỉ thay những dependency ngoài phạm vi với lý do minh bạch**. `@WebMvcTest` giúp kiểm tra web contract nhanh; `@SpringBootTest(RANDOM_PORT)` có thể kiểm tra đường HTTP thực; PostgreSQL Testcontainers kiểm tra persistence/transaction; HTTP stub giữ client adapter thật nhưng thay provider; Kafka Testcontainers kiểm tra message handling. Với mỗi bài test, hãy nêu chính xác **đường nào được kích hoạt, oracle nào được quan sát và rủi ro nào vẫn còn**, từ đó xây dựng bộ integration tests ổn định, có thể giải thích và đáng tin cậy trong CI.
