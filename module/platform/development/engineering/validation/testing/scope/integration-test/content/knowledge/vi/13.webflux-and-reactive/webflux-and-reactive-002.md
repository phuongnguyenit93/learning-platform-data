# WebTestClient khi gắn với ứng dụng và khi gọi server thật

## 1. Cùng WebTestClient, hai kiểu bằng chứng khác nhau

Trong Spring WebFlux, `WebTestClient` là công cụ kiểm thử HTTP có API fluent để tạo request, nhận response và đưa ra assertions. Điểm dễ nhầm là **cùng một câu lệnh `webTestClient.get().uri(...).exchange()` có thể chạy theo hai mô hình khác nhau**:

- **Gắn trực tiếp với controller, router function hoặc Spring application context** (*mock-server binding*): WebTestClient đưa request vào chuỗi xử lý WebFlux **trong cùng JVM**, không mở cổng TCP và không gửi HTTP qua network.
- **Gắn với một địa chỉ server đang lắng nghe** (*live-server binding*): WebTestClient hoạt động như HTTP client, gửi request qua socket thực tới embedded Netty/server của ứng dụng hoặc một server bên ngoài.

Hai kiểu đều có giá trị, nhưng bằng chứng không tương đương. Bài test controller trả HTTP 400 khi body không hợp lệ **không cần** khởi động server thật. Ngược lại, test muốn chứng minh cấu hình cổng, HTTP codec thực thi qua transport và giao tiếp với ứng dụng đang nghe network **phải sử dụng live server**.

Trong chương **WebFlux và reactive** của module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, mục tiêu học tập là thiết kế kiểm thử tích hợp xác minh tương tác thật giữa **API, service, database, messaging và dependency bên ngoài**. JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu là các công cụ hỗ trợ tạo bộ test có tín hiệu đáng tin trên CI.

**Nguyên tắc chọn kiểu bind:** quyết định dựa trên **ranh giới cần kiểm chứng**, không chỉ vì cả hai kiểu dùng cùng API WebTestClient.

### Kết quả học tập

Sau bài này, người học có thể:

1. Mô tả các cách bind `WebTestClient.bindToController`, `bindToRouterFunction`, `bindToApplicationContext` và `bindToServer`.
2. Giải thích khác biệt giữa `@WebFluxTest`, `@SpringBootTest(MOCK)` và `@SpringBootTest(RANDOM_PORT)`.
3. Xác định thành phần nào chạy thật, thành phần nào được mock trong từng kiểu binding.
4. Viết test request/response reactive sử dụng status, header, JSONPath và body assertions.
5. Viết integration test với HTTP server thật, WebFlux application và PostgreSQL R2DBC Testcontainers.
6. Kiểm tra streaming (SSE/`Flux`), timeout, cancellation và business outcome bất đồng bộ bằng công cụ phù hợp.
7. Tránh các lỗi về transaction, dữ liệu chưa commit, blocking event loop, context cache và container lifecycle.
8. Báo cáo chính xác giới hạn bằng chứng để CI không “xanh giả” vì test chưa đi qua boundary mong muốn.

## 2. Bản đồ các tầng trong một WebFlux integration test

Giả sử ứng dụng quản lý đơn hàng cung cấp `POST /api/orders`. Controller gọi `OrderService`, service ghi PostgreSQL qua R2DBC và có thể phát `OrderCreated` tới Kafka. Client gửi JSON, server trả `201 Created` cùng `requestId`.

```mermaid
flowchart LR
    A["WebTestClient"] --> B{"Kiểu bind?"}
    B -->|"Mock-server binding"| C["WebFlux HTTP handler\ntrong JVM"]
    B -->|"Live-server binding"| D["HTTP TCP socket\nlocalhost:randomPort"]
    D --> E["Embedded reactive server"]
    E --> C
    C --> F["Controller / RouterFunction"]
    F --> G["OrderService"]
    G --> H[("PostgreSQL / R2DBC")]
    G --> I[("Kafka / Messaging")]
```

**Đường thực thi được chọn bởi cách bind:**

- `bindToController` có thể cung cấp một controller và những thành phần WebFlux test framework thiết lập quanh controller; service không được cung cấp nếu bạn chưa khai báo/mock.
- `bindToApplicationContext` dùng WebFlux handler infrastructure từ Spring context mà test đã xây dựng. Nó **không tự mở socket**.
- `bindToServer` gửi request tới **server thực** theo `baseUrl`. Cách server đó được tạo, sử dụng database nào và có kích hoạt Kafka hay không là vấn đề **cấu hình môi trường test**, không phải do bản thân client tự quyết định.

### Ma trận lựa chọn nhanh

| Mục tiêu test | Thiết lập phù hợp | Qua TCP thực? | Bằng chứng chính |
|---|---|---:|---|
| Controller đọc JSON, validate và trả status | `bindToController` hoặc `@WebFluxTest` | Không | Handler/controller/codec/validation theo cấu hình test. |
| Functional endpoint qua `RouterFunction` | `bindToRouterFunction` | Không | Route/function và handler logic đã khai báo. |
| Filter/codec/security + controller trong context được chọn | `bindToApplicationContext` | Không | Các bean/chuỗi xử lý có trong context. |
| Full application wiring nhưng không cần HTTP socket | `@SpringBootTest(MOCK)` + `@AutoConfigureWebTestClient` | Không | Nhiều tầng trong full context, không gồm transport socket. |
| WebFlux HTTP server nhận request thật | `@SpringBootTest(RANDOM_PORT)` + `bindToServer` | Có | Embedded server và full HTTP request/response path đã được gọi. |
| Dịch vụ thực chạy riêng hoặc container ngoài | `bindToServer` + URL được cấp | Có | HTTP contract của server ở địa chỉ đó; các dependency khác phải xác minh riêng. |

Một bài **mock-bound** vẫn có thể là integration test đúng nghĩa nếu nhiều bean thật phối hợp trong context, hoặc test một phần HTTP pipeline của WebFlux. Một bài **live-bound** cũng có thể thiếu kiểm chứng database thật nếu app trỏ vào mock repository. Tên annotation hay API gọi không thay thế được việc khai báo **ranh giới thực**.

## 3. WebTestClient gồm những phần nào?

`WebTestClient` cung cấp một fluent API thường có ba pha:

1. **Arrange:** xây client, base URL, default headers và trạng thái fixture.
2. **Act:** tạo request qua `get()`/`post()`/`put()`, đặt URI/body/headers, rồi `exchange()`.
3. **Assert:** kiểm tra `expectStatus()`, `expectHeader()`, `expectBody()`, `jsonPath(...)`, hoặc trả về `FluxExchangeResult` để kiểm tra body streaming.

Ví dụ khung chung:

```java
webTestClient.post()
    .uri("/api/orders")
    .contentType(MediaType.APPLICATION_JSON)
    .bodyValue("""
        {"requestId":"it-01","sku":"SKU-42","quantity":2}
        """)
    .exchange()
    .expectStatus().isCreated()
    .expectHeader().contentTypeCompatibleWith(MediaType.APPLICATION_JSON)
    .expectBody()
    .jsonPath("$.requestId").isEqualTo("it-01");
```

Câu lệnh này **không nói lên kiểu transport**. Phải nhìn nơi `webTestClient` được xây dựng hoặc bean được Spring Boot cấu hình:

```java
// Request được xử lý qua mock WebFlux server (không mở TCP).
WebTestClient mockClient =
    WebTestClient.bindToController(controller).build();

// Request đi tới server đang thực sự lắng nghe network.
WebTestClient liveClient =
    WebTestClient.bindToServer()
        .baseUrl("http://localhost:8080")
        .build();
```

Cả hai cho phép assertions giống nhau, nhưng các lỗi có khả năng bị phát hiện khác nhau. Một lỗi SSL/TLS handshake, connection pool hoặc cổng server không mở sẽ **không bị phát hiện** trong chế độ mock-bound.

## 4. `bindToController`: tập trung vào controller và WebFlux infrastructure

`WebTestClient.bindToController(...)` cho phép cung cấp một hoặc nhiều controller trực tiếp, dùng các thành phần WebFlux test framework phù hợp để xử lý request. Cách này hữu ích khi muốn kiểm tra mapping, JSON decoding, bean validation, response status và exception handler trong phạm vi nhỏ.

Giả sử controller có hợp đồng:

- `POST /api/orders` nhận `CreateOrderRequest(requestId, sku, quantity)`.
- `quantity` phải ít nhất là 1.
- Controller gọi một `ReactiveOrderService` và trả response có `id`, `requestId`.
- Service cung cấp `Mono<OrderReceipt>`.

Ví dụ xây controller độc lập với HTTP socket:

```java
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import org.springframework.test.web.reactive.server.WebTestClient;
import reactor.core.publisher.Mono;

class OrderControllerBindingTest {

    private final ReactiveOrderService service =
        request -> Mono.just(new OrderReceipt("ord-31", request.requestId()));

    private final WebTestClient client = WebTestClient
        .bindToController(new OrderController(service))
        .build();

    @Test
    void validRequest_returnsCreatedResponse() {
        String requestId = UUID.randomUUID().toString();

        client.post()
            .uri("/api/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .bodyValue(new CreateOrderRequest(
                requestId, "SKU-42", 2
            ))
            .exchange()
            .expectStatus().isCreated()
            .expectBody()
            .jsonPath("$.id").isEqualTo("ord-31")
            .jsonPath("$.requestId").isEqualTo(requestId);
    }
}
```

Các kiểu `OrderController`, `ReactiveOrderService`, `CreateOrderRequest` và `OrderReceipt` là class/hợp đồng **giả định của ứng dụng**; đoạn minh họa chỉ mô tả test binding. Nếu controller dùng constructor thực khác hoặc có validation/exception mapping phụ thuộc config thêm, phải khai báo cho đúng.

### Khi nào chọn cách này?

- Có một controller với hành vi độc lập dễ mô phỏng.
- Mục tiêu là HTTP mapping/codec/validation, không phải logic persistence.
- Muốn khởi tạo nhanh, dễ thấy lỗi do controller.
- Cần kiểm soát một service test double mà không kéo toàn Spring application context vào bài test.

### Giới hạn bằng chứng

Chỉ những controller/handler, codec, advice/filter đã được cấu hình trong binding được kiểm tra. Client không biết cổng Netty/Undertow của app có mở được không, DB có migrate được không hay Kafka broker có sẵn sàng không. Nếu gọi service giả trả `Mono.just(...)`, HTTP 201 **không chứng minh** rằng service thật đã ghi PostgreSQL.

## 5. `bindToRouterFunction`: kiểm tra functional endpoints

WebFlux có thể khai báo routes theo mô hình functional API:

```java
RouterFunction<ServerResponse> routes = RouterFunctions.route()
    .GET("/api/health/demo", request ->
        ServerResponse.ok().bodyValue("ready"))
    .build();

WebTestClient client = WebTestClient
    .bindToRouterFunction(routes)
    .build();

client.get()
    .uri("/api/health/demo")
    .exchange()
    .expectStatus().isOk()
    .expectBody(String.class).isEqualTo("ready");
```

Đoạn trên giả định có imports cho `RouterFunctions`, `RouterFunction`, `ServerResponse` và `WebTestClient`. Cách bind này phù hợp khi mục tiêu là functional routing/filter/handler composition của **router function đã khai báo**. Không cần khởi động HTTP server thật, cũng không mặc định kiểm tra toàn bộ router beans được đăng ký trong ứng dụng production.

Nếu muốn kiểm tra security filter, global error handler hoặc cấu hình codecs thực của app, sử dụng `bindToApplicationContext` hoặc một WebFlux test slice/full context phù hợp, thay vì giả định router function đơn lẻ tự chứa mọi chính sách.

## 6. `@WebFluxTest` và `bindToApplicationContext`: gắn với Spring context

### 6.1. WebFlux test slice

`@WebFluxTest` tập trung vào controller/WebFlux infrastructure. Spring Boot thường cung cấp `WebTestClient` cho slice này để kiểm tra controller **không cần socket HTTP**.

Ví dụ dùng Spring Framework 6.2+/Spring Boot có hỗ trợ `@MockitoBean`. Ở phiên bản cũ hơn, dự án có thể đang dùng `@MockBean`; chọn annotation tương thích với stack thực tế.

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.WebFluxTest;
import org.springframework.http.MediaType;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.reactive.server.WebTestClient;
import reactor.core.publisher.Mono;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.when;

@WebFluxTest(controllers = OrderController.class)
class OrderControllerWebFluxSliceTest {

    @Autowired WebTestClient client;

    @MockitoBean ReactiveOrderService service;

    @Test
    void createOrder_returns201AndMappedJson() {
        when(service.create(any(CreateOrderRequest.class)))
            .thenReturn(Mono.just(
                new OrderReceipt("ord-31", "it-31")
            ));

        client.post()
            .uri("/api/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .bodyValue("""
                {"requestId":"it-31","sku":"SKU-42","quantity":2}
                """)
            .exchange()
            .expectStatus().isCreated()
            .expectBody()
            .jsonPath("$.id").isEqualTo("ord-31")
            .jsonPath("$.requestId").isEqualTo("it-31");
    }
}
```

**Điều test chứng minh:** controller, route/HTTP codec trong slice và cách mapping response hoạt động với một `ReactiveOrderService` đã mock.

**Điều test không chứng minh:** `ReactiveOrderService` thật, R2DBC repository, PostgreSQL transaction hoặc broker. Với Spring Security/WebFlux Security trên classpath, phải thiết lập authentication/CSRF phù hợp cho test hoặc khai báo rõ vì sao filter ngoài scope; không tùy tiện tắt filter khi security là đối tượng muốn kiểm chứng.

### 6.2. Gắn vào ApplicationContext bằng WebTestClient builder

Khi bạn có một Spring WebFlux `ApplicationContext` hợp lệ:

```java
import org.springframework.context.ApplicationContext;
import org.springframework.test.web.reactive.server.WebTestClient;

WebTestClient client =
    WebTestClient.bindToApplicationContext(applicationContext)
        .configureClient()
        .responseTimeout(Duration.ofSeconds(10))
        .build();

client.get()
    .uri("/api/orders/ord-31")
    .exchange()
    .expectStatus().isOk();
```

Đây là ví dụ minh họa cách dựng client, giả định biến `applicationContext` là một WebFlux context với route `GET /api/orders/ord-31` và các imports cần thiết. Nếu context chỉ chứa những bean không đủ để dựng WebFlux handler chain, builder sẽ không thể cung cấp hành vi kỳ vọng.

**Điểm khác `bindToController`:** application-context binding sử dụng bean/filter/codec/router được nạp trong Spring context đó. Nó thích hợp để kiểm tra **cấu hình nội bộ đã chọn**, không tự chuyển request sang TCP.

### 6.3. Full Spring context nhưng vẫn không có socket

Ví dụ:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.MOCK
)
@AutoConfigureWebTestClient
class OrderApplicationMockBindingIT {

    @Autowired WebTestClient client;

    @Test
    void callsWebFluxPipelineWithoutTcpServer() {
        client.get()
            .uri("/api/orders/ord-31")
            .exchange()
            .expectStatus().isOk();
    }
}
```

Với ứng dụng **reactive WebFlux** và môi trường Spring Boot phù hợp, `@AutoConfigureWebTestClient` cấu hình một client để kiểm tra WebFlux pipeline trong context mock. Phải cung cấp dữ liệu `ord-31` hoặc thay URI theo fixture test thật; ví dụ này chỉ minh họa lựa chọn binding.

Một bài full-context/mock-bound có thể chạy service, repository và transaction thật nếu datasource đã được cấu hình như vậy. Nhưng **không bao gồm khả năng phát hiện lỗi ở socket/embedded server transport**, vì request chưa ra khỏi JVM.

## 7. `bindToServer`: gọi một HTTP server đang chạy thật

Để kiểm tra HTTP path thực, sử dụng:

```java
WebTestClient client = WebTestClient.bindToServer()
    .baseUrl("http://localhost:8080")
    .responseTimeout(Duration.ofSeconds(10))
    .build();
```

Khi gọi `exchange()`, client mở kết nối thông qua HTTP client connector tới endpoint đã cho. Những gì có thể kiểm tra thêm gồm:

- Embedded server thực sự bind port và nhận HTTP request.
- Request serialization và response decoding qua network transport.
- HTTP status, header, cookie, content type, body và response timeout ở phía client.
- Hành vi của những filter/middleware được server thực sự triển khai.
- Mối tương tác với PostgreSQL, Kafka hoặc provider nếu request đi qua các nhánh ấy và test có assertions phù hợp.

Nhưng dù gọi qua TCP thật, test chạy trên `localhost` trong JVM/CI **không chứng minh** ingress production, TLS termination, reverse proxy, CDN, service mesh, firewall hoặc load balancer ở môi trường triển khai. Phạm vi mạng chỉ là đường client tới embedded/server đích đang chạy trong test.

### 7.1. Server có thể ở đâu?

| Server | Cách lấy URL | Giới hạn quan trọng |
|---|---|---|
| `@SpringBootTest(RANDOM_PORT)` | `@LocalServerPort` rồi ghép `http://localhost:<port>` | Kiểm tra embedded server thật, không có production ingress. |
| `@SpringBootTest(DEFINED_PORT)` | Cổng ứng dụng đã cấu hình | Dễ xung đột khi suite chạy song song; thường không cần cho IT. |
| App container Testcontainers | `getHost()` và `getMappedPort(containerPort)` | Cần chờ readiness/health của app container và cấu hình mạng/host phù hợp. |
| Staging/sandbox service | URL môi trường được cấp | State/credentials/network có thể thay đổi; phải cô lập fixture và tôn trọng rủi ro. |

**Khuyến nghị cho CI:** dùng `RANDOM_PORT` thay vì cổng cố định khi test nhúng ứng dụng, để tránh va chạm giữa các job/test song song. Đừng hard-code `localhost:8080` cho mọi lần chạy.

## 8. Mẫu JUnit live HTTP test với Spring Boot WebFlux

Một integration test HTTP thật thường có cấu trúc:

```java
import java.time.Duration;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class OrderHttpLiveIT {

    @LocalServerPort int port;

    WebTestClient client;

    @BeforeEach
    void createLiveClient() {
        client = WebTestClient.bindToServer()
            .baseUrl("http://localhost:" + port)
            .responseTimeout(Duration.ofSeconds(10))
            .build();
    }

    @Test
    void fetchOrder_goesThroughRealHttpServer() {
        client.get()
            .uri("/api/orders/ord-31")
            .exchange()
            .expectStatus().isOk()
            .expectHeader().contentTypeCompatibleWith(
                MediaType.APPLICATION_JSON
            )
            .expectBody()
            .jsonPath("$.id").isEqualTo("ord-31");
    }
}
```

Đoạn trên là **khung cho cách bind** và cần import `MediaType`, đồng thời cần một order `ord-31` tồn tại trong fixture. Một bài test hoàn chỉnh phải seed dữ liệu, quản lý transaction/cleanup và đối chiếu kết quả thực với hợp đồng ứng dụng.

### So sánh với full-context mock binding

| Nội dung | `@SpringBootTest(MOCK)` + WebTestClient context-bound | `@SpringBootTest(RANDOM_PORT)` + `bindToServer` |
|---|---|---|
| Nạp full app beans | Có, theo cấu hình | Có, theo cấu hình |
| Sử dụng WebFlux handler/filter | Có | Có, qua HTTP server |
| Mở HTTP listening socket | Không | Có |
| Kiểm tra TCP connection tới server | Không | Có |
| Sử dụng PostgreSQL thật | Có thể, nếu cấu hình | Có thể, nếu cấu hình |
| Kiểm tra TLS ingress production | Không | Không mặc định |
| Thích hợp | Controller/filter/app wiring không cần network | API integration qua real HTTP path |

Trong một số ứng dụng có cả Spring MVC và Spring WebFlux starter, Spring Boot có thể ưu tiên MVC application type theo quy ước. Nếu mục tiêu là WebFlux reactive server, cần xác nhận ứng dụng thực sự sử dụng **reactive web application context**, không kết luận từ việc có dependency WebFlux/WebClient.

## 9. Kết nối PostgreSQL R2DBC thật với WebFlux server

WebFlux và Reactor không bắt buộc phải dùng database reactive, nhưng nếu mục tiêu là **non-blocking HTTP → reactive service → R2DBC PostgreSQL**, cần kiểm tra đúng R2DBC driver và transaction path. JPA/JDBC truyền thống là blocking và không tự chuyển thành reactive chỉ vì controller trả `Mono`.

Giả sử:

- Controller `POST /api/orders` trả HTTP 201 và JSON chứa `requestId`.
- Service dùng Spring Data R2DBC/`DatabaseClient` ghi bảng `orders`.
- Migration đã tạo bảng `orders(id, request_id, sku, quantity)` với `request_id` duy nhất.
- Dependency test có `r2dbc-postgresql`, driver PostgreSQL JDBC khi dùng Flyway và Testcontainers PostgreSQL.
- Không có service/messaging ngoài scope bắt buộc để app khởi động.

### 9.1. Cấu hình R2DBC endpoint từ Testcontainers

Với PostgreSQL Testcontainers, `getJdbcUrl()` dùng cho JDBC. **Không đưa trực tiếp `jdbc:postgresql:...` vào `spring.r2dbc.url`**; R2DBC cần URL thuộc dạng `r2dbc:postgresql://...`. Trong ví dụ này chúng ta dựng R2DBC URL từ host và mapped port do container cung cấp, đồng thời cung cấp JDBC URL riêng cho Flyway nếu dự án dùng Flyway để migrate schema.

```java
@Testcontainers
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class OrderReactivePostgresIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_reactive_it");

    @DynamicPropertySource
    static void postgresProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.r2dbc.url", () ->
            "r2dbc:postgresql://" + postgres.getHost() + ":"
                + postgres.getMappedPort(5432) + "/"
                + postgres.getDatabaseName()
        );
        registry.add("spring.r2dbc.username", postgres::getUsername);
        registry.add("spring.r2dbc.password", postgres::getPassword);

        // Chỉ cần khi ứng dụng dùng Flyway theo JDBC.
        registry.add("spring.flyway.url", postgres::getJdbcUrl);
        registry.add("spring.flyway.user", postgres::getUsername);
        registry.add("spring.flyway.password", postgres::getPassword);
    }

    @LocalServerPort int port;
    @Autowired DatabaseClient databaseClient;

    WebTestClient client;
    String requestId;

    @BeforeEach
    void setupClient() {
        client = WebTestClient.bindToServer()
            .baseUrl("http://localhost:" + port)
            .responseTimeout(Duration.ofSeconds(10))
            .build();
    }

    @Test
    void createOrder_persistsThroughRealHttpAndR2dbc() {
        requestId = "it-" + UUID.randomUUID();

        client.post()
            .uri("/api/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .bodyValue(new CreateOrderRequest(
                requestId, "SKU-42", 2
            ))
            .exchange()
            .expectStatus().isCreated()
            .expectBody()
            .jsonPath("$.requestId").isEqualTo(requestId);

        Mono<Long> count = databaseClient.sql("""
                SELECT COUNT(*) AS total
                FROM orders
                WHERE request_id = :requestId
                  AND sku = :sku
                  AND quantity = :quantity
                """)
            .bind("requestId", requestId)
            .bind("sku", "SKU-42")
            .bind("quantity", 2)
            .map((row, metadata) ->
                ((Number) row.get("total")).longValue())
            .one();

        StepVerifier.create(count)
            .expectNext(1L)
            .verifyComplete();
    }

    @AfterEach
    void cleanup() {
        if (requestId != null) {
            StepVerifier.create(databaseClient.sql("""
                    DELETE FROM orders WHERE request_id = :requestId
                    """)
                .bind("requestId", requestId)
                .fetch()
                .rowsUpdated())
                .expectNextCount(1)
                .verifyComplete();
        }
    }

    record CreateOrderRequest(
        String requestId, String sku, int quantity
    ) {}
}
```

### 9.2. Những import và điều kiện cần bổ sung

Đoạn code tập trung vào **cấu hình và đường tương tác**, giả định có các imports JUnit Jupiter, Spring Boot Test, `@LocalServerPort`, `@Autowired`, `@DynamicPropertySource`, `DatabaseClient`, `WebTestClient`, `MediaType`, Testcontainers, Reactor `Mono`/`StepVerifier` và `java.util.UUID/Duration`. Ứng dụng cần controller/service, cấu hình R2DBC và schema/migration tương ứng; đoạn mã không thể tự chạy nếu thiếu những thành phần đó.

**Điều quan trọng trong trường hợp R2DBC + Flyway:**

- Flyway sử dụng JDBC connection của PostgreSQL nếu được cấu hình; `spring.flyway.url` không thay `spring.r2dbc.url`.
- Spring Boot và các starter tương ứng phải có auto-configuration hỗ trợ R2DBC/Flyway như dự án yêu cầu.
- `@DynamicPropertySource` chỉ là cơ chế cung cấp property; không tự bật migration hoặc tạo bảng.
- Nếu chỉ khai báo R2DBC và không có Flyway/JDBC/SQL initialization, hãy cung cấp cách tạo schema test đã được chuẩn hóa thay vì giả định PostgreSQL container tự có bảng `orders`.

### 9.3. Bằng chứng của test live + R2DBC

1. HTTP client đi qua TCP tới embedded server trên cổng ngẫu nhiên.
2. Controller/service đã nhận request và trả 201.
3. `DatabaseClient` sử dụng đường R2DBC đọc lại dữ liệu thật trên PostgreSQL container.
4. Assertion `COUNT(*) = 1` kiểm tra đúng `requestId`/`sku`/`quantity` sau response.
5. Fixture và cleanup theo ID hạn chế ảnh hưởng giữa những lần chạy.

**Giới hạn:** test không tự kiểm tra Kafka/outbox nếu không có thành phần và assertions cho chúng. Nếu service sử dụng eventual consistency và trả response trước khi ghi DB hoàn tất, query tức thì có thể không đúng hợp đồng; phải xem semantics của API và dùng một điều kiện chờ hữu hạn cho outcome tương ứng.

## 10. Tại sao `StepVerifier` không thay thế `WebTestClient`?

Hai công cụ bổ sung cho nhau:

- `WebTestClient` tạo HTTP request và có assertions cho status, headers, cookies và HTTP body.
- `StepVerifier` kiểm tra dòng tín hiệu Reactive Streams (onNext, onComplete, onError, cancellation), thường dùng với `Mono`/`Flux` hoặc body stream lấy từ WebTestClient.

Một test service thuần reactive:

```java
Mono<OrderReceipt> result = orderService.create(request);

StepVerifier.create(result)
    .assertNext(receipt -> {
        assertThat(receipt.id()).isNotBlank();
        assertThat(receipt.requestId()).isEqualTo(request.requestId());
    })
    .verifyComplete();
```

Nó kiểm tra **Publisher của service** nhưng không tự kiểm tra HTTP route, content type hay transport. Ngược lại, WebTestClient `expectStatus().isCreated()` có thể pass nhưng không kiểm tra đầy đủ side effect đã commit vào database; cần query/StepVerifier tương ứng.

### 10.1. Reactive publisher chỉ làm việc khi được subscribe

Một lỗi test điển hình:

```java
// Sai: Mono này không được subscribe, nên truy vấn có thể chưa chạy.
Mono<Long> count = repository.countByRequestId(requestId);

// Sai: chỉ tạo publisher, không có assertion và không có subscription.
repository.save(new Order(...));
```

Để kiểm tra, subscribe bằng `StepVerifier` hoặc để WebFlux infrastructure thực hiện subscription khi request đi qua HTTP handler. Không tự gọi `subscribe()` rồi kết thúc test lập tức vì side effect chưa chắc hoàn tất và lỗi có thể bị nuốt trong luồng async.

### 10.2. Dùng timeout hữu hạn

```java
StepVerifier.create(
    repository.countByRequestId(requestId)
)
    .expectNext(1L)
    .expectComplete()
    .verify(Duration.ofSeconds(5));
```

Giới hạn thời gian giúp CI không treo vô hạn khi publisher không phát tín hiệu. Tuy nhiên, mỗi timeout thuộc một tầng: HTTP response timeout, DB client timeout, StepVerifier expectation timeout và chờ eventual consistency có ý nghĩa riêng. Không chỉ tăng tất cả timeout để che lỗi readiness, backpressure hoặc transaction.

## 11. Kiểm thử streaming `Flux` và Server-Sent Events

Với WebFlux, response có thể là một luồng dữ liệu dài hoặc vô hạn, chẳng hạn `GET /api/events` trả `text/event-stream`. Khi đó `expectBody()` kiểu aggregate toàn bộ nội dung có thể không phù hợp, vì stream không bao giờ kết thúc.

Cách tiếp cận phù hợp: nhận `FluxExchangeResult<T>` rồi dùng StepVerifier kiểm tra một số item và chủ động hủy subscription.

```java
import java.time.Duration;
import org.springframework.http.MediaType;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.codec.ServerSentEvent;
import org.springframework.test.web.reactive.server.FluxExchangeResult;
import reactor.test.StepVerifier;

FluxExchangeResult<ServerSentEvent<OrderEvent>> result =
    client.get()
        .uri("/api/orders/events")
        .accept(MediaType.TEXT_EVENT_STREAM)
        .exchange()
        .expectStatus().isOk()
        .expectHeader().contentTypeCompatibleWith(
            MediaType.TEXT_EVENT_STREAM
        )
        .returnResult(
            new ParameterizedTypeReference<
                ServerSentEvent<OrderEvent>>() {}
        );

StepVerifier.create(result.getResponseBody())
    .expectNextMatches(event ->
        event.data() != null
            && "ORDER_CREATED".equals(event.data().type()))
    .thenCancel()
    .verify(Duration.ofSeconds(10));
```

**Giả định:** server có route SSE, `OrderEvent` có accessor `type()` và fixture đã bảo đảm có event để quan sát. Với một stream nóng, client có thể subscribe **sau** lúc event xảy ra; cần điều phối subscription/readiness hoặc tạo event sau khi người nhận đã sẵn sàng. Nếu không, timeout có thể do test setup chứ không phải bug sản phẩm.

### Cần ghi nhận điều gì khi SSE test fail?

- HTTP status và content type ban đầu.
- Thời điểm client subscribe và server publish.
- Event ID/key, thứ tự, số event kỳ vọng.
- Có nhận `onError`, `onComplete` hay bị timeout trước `onNext`.
- Client cancellation có đóng kết nối/giải phóng resource như mong đợi không.
- Nếu event đến từ Kafka, broker/topic/consumer readiness và transaction commit.

### Tránh chờ vô hạn hoặc bỏ qua cancellation

Đừng gọi `expectBodyList(...)` cho một stream không kết thúc. Sử dụng `returnResult(...)`, kiểm tra hữu hạn và `thenCancel()`/`take(n)` tùy hợp đồng. Với streaming, việc test tự hủy subscription không mặc nhiên là lỗi; đó có thể là hành vi cleanup đúng.

## 12. Kiểm thử `Mono.error`, HTTP error mapping và reactive timeout

Trong ứng dụng WebFlux, một lỗi nghiệp vụ có thể biểu diễn bằng một `Mono.error(...)`. Test cần kiểm tra nó được biến thành HTTP response đúng, không tự mặc định mọi error đều là 500.

Ví dụ hợp đồng:

- `OrderNotFoundException` được exception handler của app ánh xạ thành HTTP 404.
- JSON error có `code = "ORDER_NOT_FOUND"`.
- Không phát side effect ngoài ý muốn khi truy vấn order không tồn tại.

```java
client.get()
    .uri("/api/orders/{id}", "missing-order")
    .exchange()
    .expectStatus().isNotFound()
    .expectHeader().contentTypeCompatibleWith(MediaType.APPLICATION_JSON)
    .expectBody()
    .jsonPath("$.code").isEqualTo("ORDER_NOT_FOUND");
```

Test này chỉ hợp lệ khi ứng dụng có exception mapper tương ứng. Nếu handler trả 500 mặc định, phải điều chỉnh code sản phẩm/hợp đồng thay vì đổi expected cho test pass.

### 12.1. Hai kiểu timeout cần phân biệt

| Tín hiệu timeout | Vị trí xảy ra | Cần kiểm tra |
|---|---|---|
| WebTestClient response timeout | Client không nhận response theo deadline | HTTP server, handler subscription, downstream, network, policy timeout. |
| Reactor `timeout(...)` trong service | Pipeline chưa phát item theo deadline trong logic ứng dụng | Scheduler, dependency, semantics retry/fallback. |
| StepVerifier verification timeout | Publisher/body stream không đạt expected signal | Subscription, backpressure, event readiness, fixture. |
| DB query không trả kết quả đúng hạn | R2DBC/JDBC connection/query bị chậm hoặc treo | Database, query, locks, pool và transaction. |
| Eventual consistency deadline | Projection chưa đạt trạng thái mong đợi sau Act | Kafka producer/consumer, outbox, DB commit, observer. |

Một timeout không chứng minh ngay “Netty hỏng” hay “Kafka hỏng”. Cần xác định pipeline đã đến đâu bằng correlation ID, log request, query, message key và event.

### 12.2. Retry trong publisher cũng là behavior cần test

Ví dụ `retryWhen` có thể phát lại lời gọi tới dependency; nếu request tạo order không idempotent, retry có thể tạo trùng. Bài test nên assert số lần gọi và trạng thái DB/event phù hợp với hợp đồng retry. Không sử dụng retry toàn test suite như cách che sự thiếu readiness hoặc race condition.

## 13. Transaction reactive, R2DBC và HTTP server

### 13.1. Reactive transaction nằm trong Reactor Context

Với Spring reactive transaction management và R2DBC, trạng thái transaction được gắn với **Reactor Context** của publisher được subscribe, không đơn giản dựa trên ThreadLocal như nhiều luồng xử lý imperative. Ví dụ:

```java
@Service
class ReactiveOrderServiceImpl {

    private final OrderRepository orders;
    private final OutboxRepository outbox;

    @Transactional
    public Mono<Order> create(CreateOrderRequest command) {
        return orders.save(new Order(command))
            .flatMap(saved ->
                outbox.save(new OutboxEvent(saved))
                    .thenReturn(saved)
            );
    }
}
```

Đây là **mã minh họa**, giả định repositories trả reactive types, một `ReactiveTransactionManager` thích hợp được cấu hình và method được gọi qua Spring proxy. Trong mô hình đúng, khi pipeline được subscribe, hai thao tác có thể tham gia cùng reactive transaction, commit khi publisher hoàn tất thành công và rollback khi error theo quy tắc giao dịch.

Cần đặc biệt chú ý:

- Một method `@Transactional` trả `Mono` nhưng không được subscribe có thể không thực thi các thao tác mong đợi.
- Việc gọi `subscribe()` bên trong service để chạy outbox save “fire and forget” có thể **tách** side effect khỏi pipeline/transaction gốc.
- Một publisher được trả về và được controller/WebFlux infrastructure subscribe đúng cách sẽ hoạt động theo lifecycle request.
- Nếu ứng dụng sử dụng nhiều `ReactiveTransactionManager`, resource/transaction boundary nào được chọn cần được xác minh.
- Sự kiện Kafka hoặc HTTP call bên ngoài không tự tham gia local PostgreSQL transaction; dùng outbox/compensation khi cần tính nhất quán xuyên hệ thống.

### 13.2. Test transaction thật: cần quan sát dữ liệu sau hoàn tất

Để kiểm chứng rollback, đừng chỉ assert `StepVerifier.expectError(...)`. Nếu service đã ghi một row rồi publisher phát `onError`, phải query PostgreSQL sau khi reactive transaction rollback và assert không còn row mới. Lỗi business ở HTTP có thể trả 4xx/5xx nhưng DB vẫn commit sai nếu ranh giới transaction bị cấu hình không đúng.

Tương tự, một reactive test gọi service trực tiếp bằng `StepVerifier` có thể kiểm chứng transaction của service, nhưng không tự kiểm chứng controller/HTTP mapping. Chọn WebTestClient live nếu hợp đồng yêu cầu cả đường HTTP.

### 13.3. Blocking trong event loop gây timeout và false failure

WebFlux có thể dùng Reactor Netty event loops. Gọi `Thread.sleep`, blocking JDBC hoặc `Mono.block()` bên trong request handler/event-loop path có thể chặn thread phục vụ nhiều request hoặc gây lỗi do blocking không được phép trong một số scheduler.

- Ưu tiên R2DBC hoặc reactive client cho luồng non-blocking.
- Nếu buộc phải dùng blocking API, thiết kế scheduling thích hợp và đánh giá tác động, không gọi trực tiếp trên event loop.
- `StepVerifier.verify(...)` là thao tác chờ **trên luồng JUnit test** và khác với việc gọi `block()` trong production handler.
- Đừng sửa test timeout bằng cách tăng deadline trong khi code sản phẩm block event loop.

Test với nhiều concurrent HTTP requests có thể giúp phát hiện starvation/latency, nhưng cần fixture độc lập và có metrics/log để quy nguyên nhân.

## 14. Test giả và test thật: phải ghi rõ dependency được thay

Để chọn binding đúng, hãy lập danh sách tất cả dependency trong scenario:

| Thành phần | Trong controller slice | Trong full mock-bound | Trong full live-bound |
|---|---|---|---|
| WebFlux routing/codec | Có trong phạm vi slice | Có theo full app context | Có qua server thực |
| Controller bean | Có nếu được chọn | Có theo app config | Có theo app config |
| Reactive service | Thường mock hoặc import chọn lọc | Có nếu app khai báo | Có nếu app khai báo |
| R2DBC PostgreSQL | Không mặc định | Có thể là thật nếu cấu hình | Có thể là thật nếu cấu hình |
| Kafka producer/consumer | Không mặc định | Theo app config và broker test | Theo app config và broker test |
| External HTTP provider | Thường ngoài phạm vi | Stub/mock hoặc thật theo cấu hình | Stub/mock hoặc thật theo cấu hình |
| TCP network request tới app | **Không** | **Không** | **Có** |
| Production ingress/TLS topology | Không | Không | Không mặc định |

**Ví dụ:** `@SpringBootTest(RANDOM_PORT)` mà thay `OrderRepository` bằng mock rồi assert JSON 201 thì có bằng chứng về HTTP server/controller path nhưng **không có bằng chứng về ghi PostgreSQL thật**. Ngược lại, `bindToApplicationContext` với real R2DBC repository có thể kiểm chứng nhiều tầng persistence nhưng không kiểm tra socket.

Với external HTTP provider như shipping/pricing:

- WireMock/MockWebServer trả HTTP thật từ stub có thể giúp kiểm tra WebClient URI, header, JSON và xử lý lỗi.
- Mock WebClient builder có thể chỉ kiểm tra tương tác được cấu hình, không chứng minh network contract.
- Sandbox provider thật có thể biến động state/rate-limit, cần tài khoản thử và dữ liệu an toàn.

Không nâng cấp tên test thành “E2E toàn hệ thống” chỉ vì dùng `bindToServer`.

## 15. Fixture, cleanup và tính ổn định trên CI

### 15.1. Dữ liệu phải sẵn sàng trước HTTP request

Nếu controller chạy ở server thread/reactive pipeline riêng, dữ liệu fixture nằm trong một transaction test chưa commit có thể không nhìn thấy được. Với R2DBC/HTTP test:

1. Seed dữ liệu theo ID duy nhất và **đợi publisher insert hoàn tất/commit**.
2. Gửi WebTestClient live HTTP request.
3. Query kết quả qua database/repository thật; nếu outcome async, chờ điều kiện hữu hạn.
4. Cleanup theo ID bằng publisher được subscribe/verify hoặc cô lập database/schema.

Không cho rằng `@Transactional` trên phương thức JUnit sẽ rollback dữ liệu đã commit bởi HTTP server trong transaction khác. Test-managed transaction imperative và reactive transaction có scope khác nhau; phải xác minh transaction manager/semantics thực tế.

### 15.2. Đừng lẫn readiness với outcome

- PostgreSQL container đang chạy chưa có nghĩa migration hoàn tất.
- Reactive application context đã load chưa có nghĩa server port listening.
- `RANDOM_PORT` server ready chưa có nghĩa listener Kafka đã nhận partition.
- WebTestClient nhận HTTP 202 chưa có nghĩa async projection hoàn tất.

Mỗi chặng cần một loại bằng chứng phù hợp: Testcontainers wait strategy, Spring startup, HTTP status, broker metadata/listener readiness, StepVerifier hoặc Awaitility cho trạng thái cuối.

### 15.3. Nguy cơ context cache và container lifecycle

Spring TestContext cache có thể tái dùng application context, còn `@Container` static theo JUnit test class có thể dừng khi class kết thúc. Nếu context được tái dùng với R2DBC URL/container port đã dừng, test sau sẽ fail trong suite dù chạy đơn lẻ pass.

Giải pháp nằm ở **thiết kế vòng đời container/context nhất quán**, không phải `Thread.sleep`. Chọn scope container phù hợp, tránh chia sẻ mutable fixture, kiểm soát active profiles/properties và chỉ dùng `@DirtiesContext` khi có lý do rõ ràng.

### 15.4. Các tín hiệu nên lưu trên CI

- Test class/method, runId/requestId, commit và active profile.
- Mode binding: controller/router/context hoặc live-server.
- Với live-server: base URL logic, random port, status/headers/body đã làm sạch.
- Image PostgreSQL/Kafka, migration, R2DBC connection target (che credentials).
- Expected/actual, error chain, timeout layer và điều kiện polling.
- Với SSE: subscription timestamp, event ID, cancellation.
- Với Kafka: topic/group/key, publish/consume log và DB projection state.

Không đưa token, Authorization header, password, cookie hoặc PII thật vào artifacts. Nếu test fail trước Act, ghi rõ provisioning/startup/fixture failure thay vì gọi đó là lỗi business API.

## 16. Các lỗi thường gặp khi dùng WebTestClient

### Lỗi 1 — Tuyên bố “đã gọi server thật” trong `bindToApplicationContext`

Client đã đi qua WebFlux handler trong JVM, không qua socket. Hãy sửa mô tả phạm vi hoặc chuyển sang `bindToServer` với server listening nếu test cần network.

### Lỗi 2 — Dùng `@WebFluxTest` rồi kết luận PostgreSQL hoạt động

Repository/service thường chưa được nạp hoặc đã bị mock. Cần context có real service/repository/DataSource và assertion sau request trên DB thật.

### Lỗi 3 — Hard-code `localhost:8080` trong `RANDOM_PORT` test

Cổng do Spring cấp ngẫu nhiên, nên test có thể gửi tới server khác hoặc port không mở. Dùng `@LocalServerPort` hoặc client được framework cấu hình từ đúng server.

### Lỗi 4 — Cho JDBC URL vào R2DBC property

`spring.r2dbc.url` cần URL R2DBC, không phải JDBC. Sử dụng đúng driver/protocol và lấy host/mapped port động từ Testcontainers.

### Lỗi 5 — Tạo `Mono` mà không subscribe rồi assert dữ liệu

Publisher lazy có thể chưa thực thi. Dùng StepVerifier hoặc giao publisher cho WebFlux runtime subscribe đúng cách. Không tự gọi `subscribe()` fire-and-forget trong test rồi kết luận trước khi side effect hoàn tất.

### Lỗi 6 — Cố aggregate vô hạn SSE stream

`expectBody()` với stream không hoàn tất có thể treo hoặc tràn bộ nhớ. Dùng `returnResult(...)`, StepVerifier, deadline hữu hạn và cancellation.

### Lỗi 7 — Tin status 201 đủ chứng minh commit

Nếu controller trả 201 nhưng database write diễn ra bất đồng bộ hoặc đã rollback sai, response assertion không bắt được. Assert DB row/projection qua đúng source và semantics của API.

### Lỗi 8 — Dùng `withVirtualTime` cho HTTP/socket thật

Reactor virtual time kiểm soát các scheduler/publisher được tạo trong phạm vi virtual scheduler, không làm Docker, TCP, database hay OS clock chạy nhanh. Dùng virtual time cho logic time-based cô lập, không coi đó là cách rút ngắn chờ end-to-end qua network.

### Lỗi 9 — Mock mất bean đang cần kiểm tra

Mock `ReactiveOrderService` đúng khi chỉ muốn xác minh controller validation. Nhưng nếu mục tiêu là transaction/order persistence, mock service làm biến mất ranh giới sản phẩm cần bảo vệ.

### Lỗi 10 — Test bị skip vì Docker hoặc không được build phát hiện

Một test `*IT` chỉ có giá trị nếu Gradle/Maven task được cấu hình chạy nó và report JUnit xác nhận execution. Nếu CI tự skip khi thiếu Docker, kết quả không chứng minh WebFlux + PostgreSQL đã hoạt động.

## 17. Bài thực hành: chọn đúng binding cho bốn kịch bản

**Bối cảnh:** ứng dụng Spring Boot WebFlux quản lý order, lưu PostgreSQL bằng R2DBC, phát event Kafka và cung cấp SSE stream cho khách hàng. Có thêm một shipping service HTTP bên ngoài, được mô phỏng bằng HTTP stub trong CI.

### Kịch bản A — Xác minh controller validation

**Yêu cầu:** gửi `POST /api/orders` với `quantity = 0`; trả 400, service không được gọi. Không cần database.

**Hướng chọn:** `@WebFluxTest(OrderController.class)` với WebTestClient mock-bound và service mock. Assert status/error JSON và `verifyNoInteractions(service)` nếu validation contract đảm bảo dừng trước service.

**Không kết luận:** repository lưu row, server bind port hoặc shipping API có hoạt động.

### Kịch bản B — Xác minh route và filter được gắn trong context

**Yêu cầu:** auth filter, exception mapper và router function đăng ký trong application context phải tạo response 401/403/200 đúng policy; không cần HTTP socket.

**Hướng chọn:** `bindToApplicationContext` trong WebFlux context phù hợp hoặc `@SpringBootTest(MOCK)` + `@AutoConfigureWebTestClient`. Bảo đảm filter/security beans được nạp. Nếu test authentication, sử dụng mock authentication được hỗ trợ trong mode test, không tắt filter.

**Không kết luận:** TLS/ingress production hoặc port thực đã mở.

### Kịch bản C — Xác minh HTTP 201 và dữ liệu PostgreSQL

**Yêu cầu:** client gửi HTTP qua TCP tới embedded server, nhận 201, rồi đọc R2DBC DB và thấy row đúng `requestId` đã commit.

**Hướng chọn:** `@SpringBootTest(RANDOM_PORT)`, `bindToServer`, PostgreSQL Testcontainers, R2DBC connection động, migration đúng và StepVerifier query DB. Dùng fixture/test ID riêng, cleanup đủ.

**Không kết luận:** Kafka consumer đã xử lý event nếu chưa có assertion.

### Kịch bản D — Xác minh SSE và Kafka consumer

**Yêu cầu:** client SSE subscribe, hệ thống xử lý `OrderCreated` trên Kafka và đẩy một notification đúng `eventId` qua stream.

**Hướng chọn:** server thật, Kafka Testcontainers, listener readiness/topic fixture, `FluxExchangeResult` + `StepVerifier` kiểm tra event và hủy subscription. Chờ client đã subscribe trước khi kích hoạt event nếu publisher là hot stream.

**Không kết luận:** chỉ một stream item đã nhận là đủ bảo đảm exactly-once processing hoặc không có event trùng; cần test riêng cho duplicate/retry nếu contract yêu cầu.

### Bài nâng cao: đối chiếu hai test cùng endpoint

Hãy viết hai bản test cho `GET /api/orders/{id}`:

- Bản 1: `@WebFluxTest` + mocked `ReactiveOrderService` trả order giả lập.
- Bản 2: `RANDOM_PORT` + real R2DBC PostgreSQL, fixture đã commit.

Cả hai đều có `expectStatus().isOk().expectBody().jsonPath("$.id")`. Giải thích **vì sao assertions nhìn giống nhau nhưng bằng chứng khác nhau**, lỗi nào bản 2 có thể bắt mà bản 1 không bắt được, và tại sao vẫn nên giữ bản 1 trong bộ test để chẩn đoán lỗi controller nhanh hơn.

## 18. Checklist review trước khi merge WebFlux integration test

- [ ] Tên test diễn đạt ranh giới cần kiểm chứng và outcome kỳ vọng?
- [ ] Đã ghi rõ WebTestClient dùng controller, router, application context hay live-server binding?
- [ ] Nếu dùng `bindToApplicationContext`/`@WebFluxTest`, không tuyên bố đã thử TCP?
- [ ] Nếu cần HTTP thật, đã có `RANDOM_PORT`/URL server và `bindToServer` phù hợp?
- [ ] Test sử dụng đúng WebFlux application context, không vô tình chuyển sang MVC?
- [ ] Service/repository/filter quan trọng được chạy thật hay mock theo mục tiêu, có khai báo giới hạn?
- [ ] Đã kiểm tra status, header, body/error contract, không chỉ gọi `exchange()`?
- [ ] Nếu dùng PostgreSQL thật, Testcontainers đã ready và R2DBC URL không bị nhầm với JDBC?
- [ ] Migration và fixture đúng schema, đã commit trước khi HTTP/server/consumer cần đọc?
- [ ] Có subscribe/verify mọi reactive publisher quan trọng, tránh fire-and-forget vô kiểm soát?
- [ ] DB/outbox/projection sau Act được quan sát bằng assertion riêng khi mục tiêu yêu cầu?
- [ ] SSE/`Flux` dài có deadline và cleanup/cancellation, không aggregate vô hạn?
- [ ] Timeout được phân loại theo HTTP, Reactor, DB hay eventual consistency?
- [ ] Transaction boundary đúng reactive `Reactor Context`, không giả định DB rollback hoàn tác Kafka/HTTP?
- [ ] Không block event-loop bằng JDBC/`Thread.sleep`/`block()` trong production handler?
- [ ] Test IDs và fixtures cô lập khi chạy song song; cleanup thực thi sau fail?
- [ ] Spring TestContext cache và Testcontainers lifecycle nhất quán?
- [ ] JUnit/Gradle/Maven thực sự phát hiện/chạy test; required IT không bị skip vì Docker?
- [ ] Log/report đủ để tái hiện lỗi và không tiết lộ secret?

## 19. Câu hỏi tự kiểm tra

**1. WebTestClient dùng `bindToController` có gửi HTTP qua TCP không?** Không. Nó gọi WebFlux handler chain trong test framework, không có server socket thực.

**2. `@WebFluxTest` có chứng minh `ReactiveOrderService` ghi PostgreSQL không?** Không khi service được mock/không nạp. Nó kiểm tra MVC/WebFlux slice theo cấu hình và giới hạn đã khai báo.

**3. `bindToApplicationContext` khác `bindToController` thế nào?** Nó sử dụng WebFlux infrastructure/filter/bean từ Spring context đã xây dựng thay vì chỉ các controller và cấu hình hỗ trợ đã cung cấp trực tiếp. Cả hai thường không dùng TCP.

**4. `@SpringBootTest(MOCK)` có tương đương `RANDOM_PORT` không?** Không. MOCK dùng mock web environment trong JVM; RANDOM_PORT khởi động embedded web server trên cổng ngẫu nhiên.

**5. `bindToServer` có tự bảo đảm Kafka và PostgreSQL là thật không?** Không. Nó chỉ đảm bảo request qua HTTP tới server; dependency khác do cấu hình app/test quyết định.

**6. Vì sao không dùng `postgres.getJdbcUrl()` cho `spring.r2dbc.url`?** Vì JDBC và R2DBC có URL/driver khác nhau. R2DBC cần connection string theo R2DBC protocol.

**7. Vì sao test R2DBC chỉ tạo `repository.save(order)` mà không subscribe có thể không ghi dữ liệu?** Vì reactive Publisher thường lazy: không có subscription thì work chưa chạy.

**8. WebTestClient nhận HTTP 201 đã đủ chứng minh một consumer Kafka tạo projection chưa?** Chưa. Cần broker/consumer thực và assert trạng thái projection/event theo hợp đồng.

**9. Với SSE không kết thúc, cách kiểm tra body phù hợp là gì?** Nhận body `Flux` qua `returnResult(...)`, dùng StepVerifier kiểm tra tín hiệu cần thiết trong deadline và chủ động cancel.

**10. Virtual time có làm HTTP và PostgreSQL Testcontainers nhanh hơn không?** Không. Nó áp dụng cho logic reactive scheduler được kiểm soát trong test, không thay thế thời gian của socket, container, database hoặc hệ điều hành.

**11. `@Transactional` trên reactive service có thể thiếu tác dụng nếu tự `subscribe()` bên ngoài pipeline không?** Có thể. Việc tự tạo subscription mới có thể tách flow khỏi Reactor Context/transaction scope; cần giữ pipeline có cấu trúc và kiểm tra transaction thực.

**12. Khi test pass đơn lẻ nhưng fail trong suite vì R2DBC connection refused, điều gì cần điều tra?** Container lifecycle, cached Spring context giữ endpoint cũ, dynamic mapped port, datasource config và readiness; đừng vội kết luận controller sai.

**13. Tại sao `@SpringBootTest(RANDOM_PORT)` trên localhost không chứng minh cấu hình production ingress/TLS?** Vì test chỉ đi qua embedded server và đường network local; ingress, proxy và TLS termination production chưa hiện diện.

**14. Nguyên tắc chọn binding nào quan trọng nhất?** Chọn kiểu kiểm thử nhỏ nhất vẫn thực thi **đúng những ranh giới mà assertion được dùng để chứng minh**, rồi ghi rõ thành phần nào thật, mock hoặc stub.

**Kết luận:** WebTestClient có thể kiểm tra WebFlux request/response khi **gắn trực tiếp với controller, router, application context** hoặc khi **gửi HTTP tới server thật**. Cú pháp assertion gần giống nhau nhưng phạm vi bằng chứng khác nhau. Hãy dùng mock-bound cho HTTP mapping/filter và selected/full context khi không cần network; dùng `bindToServer` với `RANDOM_PORT` khi phải kiểm tra socket HTTP thực. Kết hợp đúng reactive subscription, StepVerifier, R2DBC PostgreSQL Testcontainers, fixture, transaction, SSE cancellation và CI execution để test phản ánh hành vi tích hợp thực sự — không nhầm một response được mô phỏng với một hệ thống đã vận hành đầy đủ.
