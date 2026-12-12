# Kiểm thử qua HTTP client khi server chạy trên cổng thật

## 1. Mục tiêu: kiểm chứng hành vi HTTP mà một lời gọi controller trực tiếp không thấy

Một controller có thể trả đúng DTO khi được gọi như một Java method, nhưng API thực tế vẫn lỗi: servlet filter từ chối request, JSON converter hiểu sai `Content-Type`, security không nhận token, exception mapping trả nhầm HTTP status, hoặc transaction đã commit nhưng response lại không đúng hợp đồng. Để phát hiện những vấn đề như vậy, test cần cho ứng dụng **mở HTTP server trên một cổng thật** và dùng HTTP client gửi request vào cổng đó.

Trong module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**, chúng ta học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa **API, service, database, messaging và dependency bên ngoài**. Các công cụ gồm **JUnit 5, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu** nhằm tạo bộ test ổn định trong CI. Bài thuộc chương **HTTP và Spring MVC** này tập trung vào kiểm thử HTTP inbound khi Spring Boot server chạy thực.

Sau bài học, bạn có thể:

- Phân biệt việc gọi controller, `MockMvc` và gửi HTTP qua socket tới server thật.
- Khởi chạy ứng dụng với `@SpringBootTest(webEnvironment = RANDOM_PORT)` và lấy cổng qua `@LocalServerPort`.
- Sử dụng `TestRestTemplate`, `RestClient` hoặc HTTP client khác để kiểm tra request/response trên mạng loopback.
- Kết hợp PostgreSQL Testcontainers, Spring TestContext và fixture để assert dữ liệu **đã commit** sau HTTP request.
- Kiểm tra headers, validation, error mapping, authentication, idempotency, transaction và những workflow bất đồng bộ.
- Cô lập dữ liệu, port, broker, HTTP stub và background jobs để suite ổn định khi chạy lặp hoặc song song trên CI.

**Nguyên tắc:** tên test và assertions phải chỉ ra **phần nào chạy thật**. Kiểm thử HTTP socket không tự đồng nghĩa với việc kiểm tra Kafka, database hay một external API thật; điều đó còn phụ thuộc vào cấu hình các dependency bên trong ứng dụng.

## 2. Sơ đồ: test chạy ở đâu và request đi qua những lớp nào?

Xét ứng dụng quản lý đơn hàng:

1. Client gọi `POST /orders`.
2. `OrderController` chuyển JSON thành command và gọi `OrderService`.
3. Service tạo `orders` và `outbox_events` trong một transaction PostgreSQL.
4. Outbox publisher gửi `order.created` tới Kafka.
5. Consumer gọi Inventory HTTP API và ghi trạng thái `CONFIRMED` hoặc `REJECTED`.

```mermaid
flowchart LR
    subgraph JVM["JVM chạy JUnit và Spring Boot test server"]
      J["JUnit test thread"]
      HC["HTTP client"]
      WS["Web server port ngẫu nhiên"]
      F["Servlet filters / Spring Security"]
      MVC["DispatcherServlet / MVC"]
      CTRL["OrderController"]
      S["OrderService"]
    end
    J --> HC
    HC -->|"HTTP qua loopback/TCP"| WS
    WS --> F
    F --> MVC
    MVC --> CTRL
    CTRL --> S
    S --> DB[("PostgreSQL Testcontainer")]
    S --> O["Outbox publisher"]
    O --> K[("Kafka Testcontainer")]
    K --> C["Reservation consumer"]
    C --> I["Inventory HTTP stub"]
    C --> DB
```

Ở đây HTTP client và web server thường nằm trong **cùng một JVM** nhưng chạy trên các thread khác nhau và trao đổi bằng HTTP qua cổng TCP thật. PostgreSQL, Kafka hoặc Inventory HTTP stub có thể chạy trong các Testcontainers riêng. Khi test dùng một process/container khác cho ứng dụng, topology và địa chỉ sẽ thay đổi; ta sẽ phân biệt ở phần môi trường.

### 2.1. “HTTP thật” chứng minh điều gì?

| Ranh giới | Được kiểm chứng nếu server thực chạy | Điều vẫn phải cấu hình/kiểm chứng riêng |
| --- | --- | --- |
| TCP listener của ứng dụng | Server lắng nghe, client kết nối tới port | TLS/proxy nếu dùng HTTP không mã hóa loopback |
| Servlet container / HTTP adapter | Request parsing, headers, status, filters, routing | Hành vi của reverse proxy, ingress, API gateway production |
| Spring MVC | Handler mapping, JSON converter, validation, advice | Dữ liệu DB hoặc Kafka nếu đã bị mock/tắt |
| Security | Filter chain và cơ chế xác thực nhận request thực | Quy tắc production nếu profile test bỏ filter |
| Service/database | Transaction và persistence nếu dùng service/repository thật | Commit phải được assert đúng thời điểm, từ nguồn dữ liệu phù hợp |
| Messaging | Broker và consumer nếu đã bật/cấu hình đúng | Việc trả HTTP 202 không chứng minh consumer đã xử lý |
| Dependency bên ngoài | HTTP outbound nếu client thật gọi stub/server thật | Tính tương thích với production external service nếu chỉ dùng stub |

Một bài `@SpringBootTest(RANDOM_PORT)` vẫn có thể không kiểm tra database nếu repository được thay bằng mock; ngược lại, một `@DataJpaTest` có thể kiểm chứng PostgreSQL thật mà không có server HTTP.

## 3. MockMvc, RANDOM_PORT và DEFINED_PORT: chọn theo hợp đồng

Các cách kích hoạt Spring Boot web environment khác nhau ở ranh giới thực:

| Phương án | Mở HTTP socket? | HTTP client tiếp cận bằng gì? | Phù hợp cho |
| --- | --- | --- | --- |
| Gọi trực tiếp controller method | Không | Lời gọi Java | Logic mỏng ở controller, không đủ để chứng minh HTTP |
| `@WebMvcTest` + `MockMvc` | Không | Mock servlet request/response | Mapping, converter, validation, exception handlers, filters được chọn |
| `@SpringBootTest(webEnvironment = MOCK)` + `MockMvc` | Không | Mock servlet environment | Tương tác MVC với context rộng hơn mà chưa cần socket |
| `@SpringBootTest(webEnvironment = RANDOM_PORT)` | **Có** | `http://localhost:<port>` hoặc địa chỉ bind phù hợp | HTTP inbound thực, servlet stack, transaction cross-thread |
| `@SpringBootTest(webEnvironment = DEFINED_PORT)` | **Có** | Cổng được cấu hình cố định | Kiểm tra port/cấu hình được định nghĩa chủ đích |
| `@SpringBootTest(webEnvironment = NONE)` | Không | Không có web server | Service/application context không cần web |

`@SpringBootTest` không phải lúc nào cũng tự mở listener: **mặc định web environment là `MOCK`** nếu bạn không chỉ định lựa chọn khác. Do đó, một test có `@SpringBootTest` mà không có `RANDOM_PORT` không được tự động gọi là HTTP-over-socket test.

### 3.1. Vì sao nên chọn RANDOM_PORT?

`RANDOM_PORT` yêu cầu server dùng một port khả dụng do hệ điều hành cấp (tương đương yêu cầu `server.port=0` trong cơ chế Boot thông dụng). Điều này:

- Giảm tranh cổng với ứng dụng đang chạy trên máy developer.
- Cho phép nhiều test worker/JVM chạy trên cùng runner mà không cố giữ port 8080.
- Tránh hardcode cổng trong code và cấu hình CI.
- Vẫn cho phép test truy vấn port thực tế qua `@LocalServerPort`.

Không tự chọn “port ngẫu nhiên” bằng `new Random().nextInt(...)` rồi set `server.port`: có khoảng thời gian giữa lúc chọn và lúc bind khiến test khác chiếm mất cổng. Hãy để server/kernel chọn port.

### 3.2. DEFINED_PORT có phù hợp không?

`DEFINED_PORT` cần thiết khi **hợp đồng cần đúng một port hoặc config bind cụ thể**, hoặc khi kiểm thử một service ngoài JVM có endpoint đã biết. Nó thường bất tiện trên CI vì các job tranh port, app dev đang chạy và môi trường container khác nhau. Mặc định cho integration test HTTP trong Spring Boot nên chọn `RANDOM_PORT`.

## 4. Ví dụ hợp đồng HTTP của Order

Để bài tự chứa, giả sử API áp dụng contract sau (đây là **domain minh họa**, không phải tiêu chuẩn bắt buộc):

| Request | Điều kiện | Response dự kiến | Side effect |
| --- | --- | --- | --- |
| `POST /orders` | JSON hợp lệ, `externalOrderId` mới | `202 Accepted`, body có `orderId` | Order và outbox được commit |
| `POST /orders` | Thiếu `sku` | `400 Bad Request` với error code | Không tạo order |
| `POST /orders` | `quantity` là 0 hoặc âm | `400 Bad Request` | Không tạo order |
| `POST /orders` | Trùng `externalOrderId` | `409 Conflict` (theo contract ví dụ) | Không tạo bản sao thứ hai |
| `GET /orders/{id}` | ID tồn tại | `200 OK`, trạng thái nghiệp vụ | Không mutation |
| `GET /orders/{id}` | ID không tồn tại | `404 Not Found` | Không mutation |

Payload mẫu:

```http
POST /orders HTTP/1.1
Host: localhost:<dynamic-port>
Content-Type: application/json
Accept: application/json
X-Correlation-ID: it-order-123

{"externalOrderId":"it-order-123","sku":"BOOK-1","quantity":2}
```

Response mẫu:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /orders/67b4a9df-2480-47d0-a5c2-9d31523a0999

{"orderId":"67b4a9df-2480-47d0-a5c2-9d31523a0999","status":"PENDING"}
```

`202 Accepted` ở đây diễn đạt rằng server đã nhận và ghi nhận yêu cầu, nhưng workflow giữ hàng có thể tiếp tục sau đó. Một hệ thống khác có thể trả 201 hoặc 200 theo contract; test phải kiểm tra API đang được xây dựng chứ không áp đặt status bất kỳ.

## 5. Khởi chạy HTTP server và PostgreSQL Testcontainer

Mẫu chuẩn: JUnit Jupiter + Spring Boot Test + PostgreSQL Testcontainers + `@LocalServerPort` + HTTP client.

```java
@Testcontainers
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
@ActiveProfiles("integration")
class CreateOrderHttpIT {

    @Container
    static final PostgreSQLContainer<?> POSTGRES =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void configureDataSource(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", POSTGRES::getJdbcUrl);
        registry.add("spring.datasource.username", POSTGRES::getUsername);
        registry.add("spring.datasource.password", POSTGRES::getPassword);
    }

    @LocalServerPort
    int port;

    @Autowired
    TestRestTemplate rest;

    @Autowired
    JdbcTemplate jdbc;

    @Test
    void serverUsesAllocatedPort() {
        assertThat(port).isGreaterThan(0);
    }
}
```

Các import, dependencies, domain entity, migration và configuration cụ thể không được lặp đầy đủ ở đây. Ví dụ giả định ứng dụng Spring Boot đã có `@SpringBootConfiguration`, web server Servlet như Tomcat, driver PostgreSQL và datasource auto-configuration.

**Đọc đúng đoạn mã:**

- `@SpringBootTest(RANDOM_PORT)` khởi tạo **toàn ApplicationContext của ứng dụng** và server HTTP thật.
- `@LocalServerPort` lấy port sau khi embedded server đã khởi động; không gọi `port` từ static initializer/`@BeforeAll` để giả định port đã sẵn.
- `@Container static` yêu cầu Testcontainers Jupiter extension quản lý PostgreSQL theo vòng đời class.
- `@DynamicPropertySource` đăng ký suppliers để Spring lấy URL và credentials được container cung cấp.
- `TestRestTemplate` là HTTP client hỗ trợ integration test được Spring Boot cấu hình cho `RANDOM_PORT`; các URL tương đối được thực thi tới test server của context.
- `JdbcTemplate` được dùng để kiểm tra trạng thái database qua một client truy vấn độc lập với request.

Nếu dự án có Kafka consumer, outbox scheduled publisher hoặc Inventory client khởi tạo ngay khi context load, những dependency đó cũng cần cấu hình rõ. Cách khai báo chỉ PostgreSQL ở trên là **khung lớp mẫu**, không phải lời hứa rằng mọi full application đều có thể khởi động chỉ với một dependency.

### 5.1. Spring TestContext khác JUnit request thread

JUnit chạy test method ở test thread; embedded web server nhận HTTP request trong request thread riêng. `TestRestTemplate` gửi request qua socket tới server; `OrderService` và transaction manager chạy trong server thread. Đây là khác biệt nền tảng so với việc gọi trực tiếp `orderService.create(...)` từ test.

### 5.2. Kiểm tra effective endpoint, không hardcode 8080

Không viết `http://localhost:8080` trừ khi server đã được cấu hình chủ đích để dùng port đó. Với `TestRestTemplate`, có thể dùng đường dẫn tương đối như `/orders` khi nó được Boot auto-configure cho test web server. Với HTTP client khác, bạn cần ghép base URL với **port được inject**.

## 6. Gửi request bằng TestRestTemplate

`TestRestTemplate` là một client HTTP thuận tiện cho integration test dùng Spring Boot. Nó hỗ trợ request/response qua server thật mà không yêu cầu mock servlet.

Ví dụ request JSON:

```java
String externalId = "it-" + UUID.randomUUID();

CreateOrderRequest request =
    new CreateOrderRequest(externalId, "BOOK-1", 2);

HttpHeaders headers = new HttpHeaders();
headers.setContentType(MediaType.APPLICATION_JSON);
headers.setAccept(List.of(MediaType.APPLICATION_JSON));
headers.set("X-Correlation-ID", externalId);

HttpEntity<CreateOrderRequest> entity =
    new HttpEntity<>(request, headers);

ResponseEntity<CreateOrderResponse> response = rest.exchange(
    "/orders",
    HttpMethod.POST,
    entity,
    CreateOrderResponse.class
);

assertThat(response.getStatusCode())
    .isEqualTo(HttpStatus.ACCEPTED);
assertThat(response.getBody()).isNotNull();
assertThat(response.getBody().orderId()).isNotNull();
```

Ở đây `CreateOrderRequest`/`CreateOrderResponse` là kiểu domain giả định. Nếu DTO dùng Java record, Jackson của dự án phải được cấu hình phù hợp. Các request có `Content-Type: application/json` và `Accept: application/json` rõ, giúp lỗi chuyển đổi JSON hoặc content negotiation được phát hiện.

### 6.1. TestRestTemplate và các response 4xx/5xx

`TestRestTemplate` được thiết kế thân thiện với test: thông thường **không ném exception chỉ vì nhận HTTP 4xx/5xx** như một số client `RestTemplate`/`RestClient.retrieve()` có mặc định xử lý status khác. Nhờ vậy bạn có thể nhận `ResponseEntity` rồi assert status và error body.

Tuy nhiên, lỗi transport như DNS failure, connection refused hoặc read timeout vẫn có thể phát sinh exception. Phân biệt “server đã trả một status lỗi hợp lệ” với “client chưa nhận được response HTTP”.

Ví dụ:

```java
HttpEntity<String> request = new HttpEntity<>(
    "{\"externalOrderId\":\"it-1\",\"quantity\":2}",
    jsonHeaders()
);

ResponseEntity<String> response = rest.exchange(
    "/orders",
    HttpMethod.POST,
    request,
    String.class
);

assertThat(response.getStatusCode())
    .isEqualTo(HttpStatus.BAD_REQUEST);
assertThat(response.getBody()).contains("sku");
```

`jsonHeaders()` là helper minh họa đặt `Content-Type/Accept` theo contract. Trong test thực, giá trị external ID cũng nên riêng để tránh trùng dữ liệu của test khác.

## 7. Dùng RestClient khi muốn kiểm soát HTTP client

Nếu application dùng Spring `RestClient`, test cũng có thể dùng một instance riêng được tạo sau khi `@LocalServerPort` có giá trị:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class OrderRestClientIT {

    @LocalServerPort
    int port;

    RestClient client;

    @BeforeEach
    void createHttpClient() {
        client = RestClient.builder()
            .baseUrl("http://localhost:" + port)
            .build();
    }

    @Test
    void canReadUnknownOrderAsHttpResponse() {
        UUID missingId = UUID.randomUUID();

        ResponseEntity<String> response = client.get()
            .uri("/orders/{id}", missingId)
            .exchange((request, httpResponse) ->
                ResponseEntity.status(httpResponse.getStatusCode())
                    .headers(httpResponse.getHeaders())
                    .body(new String(
                        httpResponse.getBody().readAllBytes(),
                        StandardCharsets.UTF_8
                    ))
            );

        assertThat(response.getStatusCode())
            .isEqualTo(HttpStatus.NOT_FOUND);
    }
}
```

Ví dụ này minh họa xử lý response **trực tiếp trong `exchange`**, thay vì dùng `retrieve()` có thể ném `RestClientResponseException` khi gặp 4xx/5xx. Đoạn mã cần Java 9+ cho `readAllBytes()` và imports phù hợp. `OrderRestClientIT` vẫn cần cấu hình các dependency bắt buộc của full context tương tự các ví dụ khác.

Bạn có thể dùng `retrieve().onStatus(...)` với error handler theo chính sách, hoặc test exception mapping của `RestClient.retrieve()` như một hợp đồng riêng. **Không viết test chờ `ResponseEntity<ErrorDto>` từ `retrieve()` trên 400 khi chưa cấu hình status handling**.

### 7.1. Cách chọn HTTP client

| Client | Điểm mạnh | Điều cần chú ý |
| --- | --- | --- |
| `TestRestTemplate` | Được Boot cấu hình cho test server; dễ assert 4xx/5xx | Spring Boot Test-specific; semantics khác `RestClient.retrieve()` |
| `RestClient` | Fluent synchronous client, có thể dùng chính request factory của ứng dụng | Tự cấu hình base URL; error handler có thể ném exception |
| Java `HttpClient` | API JDK, kiểm tra HTTP socket độc lập Spring | Tự xử lý JSON, redirect, timeout và headers |
| `WebTestClient` | Fluent assertions; có thể bind tới server đang chạy | Phải chắc chắn bind tới **server URL thật**, không chỉ application context |
| `MockMvc` | Tốc độ, MVC diagnostics, không cần socket | Không chứng minh HTTP listener, TLS hoặc TCP |

Trong một suite, hãy dùng client nhất quán với mục tiêu: để kiểm tra **giao thức HTTP inbound**, một client độc lập với implementation server là có ích; khi kiểm tra chính `RestClient` của ứng dụng, dùng client construction/config thực của sản phẩm.

## 8. Happy path: POST thành công và dữ liệu thực sự được commit

Khi test `POST /orders` trả 202, chỉ assert status và body mới chứng minh phần HTTP. Với phạm vi HTTP → service → PostgreSQL, ta cần xác minh hàng dữ liệu **đã được commit**.

```java
@Test
void givenValidOrder_whenPostingHttp_thenOrderAndOutboxAreCommitted() {
    String externalId = "it-" + UUID.randomUUID();

    CreateOrderRequest payload =
        new CreateOrderRequest(externalId, "BOOK-1", 2);

    ResponseEntity<CreateOrderResponse> response = rest.exchange(
        "/orders",
        HttpMethod.POST,
        new HttpEntity<>(payload, jsonHeaders()),
        CreateOrderResponse.class
    );

    assertThat(response.getStatusCode())
        .isEqualTo(HttpStatus.ACCEPTED);
    assertThat(response.getBody()).isNotNull();
    UUID orderId = response.getBody().orderId();

    Integer orders = jdbc.queryForObject(
        "SELECT count(*) FROM orders WHERE id = ?",
        Integer.class,
        orderId
    );
    Integer outboxEvents = jdbc.queryForObject(
        "SELECT count(*) FROM outbox_events WHERE aggregate_id = ?",
        Integer.class,
        orderId.toString()
    );

    assertThat(orders).isEqualTo(1);
    assertThat(outboxEvents).isEqualTo(1);
}
```

Các cột `aggregate_id`, trạng thái, kiểu dữ liệu và contract response được **giả định**. Dự án cần đổi SQL theo schema thật; nếu outbox publisher xóa event ngay sau khi publish, cần tắt publisher ngoài phạm vi test **hoặc** kiểm tra bằng chứng event/ledger thích hợp thay vì đếm row có thể đã bị dọn. Đừng tự tắt publisher trong test full-flow cần kiểm tra Kafka.

**Tại sao có thể kiểm chứng commit ở đây?** Khi một HTTP response đồng bộ trả về sau transaction service thành công, query từ test thread qua `JdbcTemplate` với transaction riêng hoặc auto-commit có thể quan sát dữ liệu đã commit. Nhưng nếu ứng dụng trả 202 **trước khi** ghi DB, cần Awaitility và xác định mốc commit theo contract. Không suy đoán transaction luôn hoàn thành trước HTTP response ở mọi kiến trúc.

### 8.1. Nếu contract dùng 201 Created và Location

Với API tạo tài nguyên đồng bộ, một hợp đồng khác có thể là:

```java
assertThat(response.getStatusCode())
    .isEqualTo(HttpStatus.CREATED);
URI location = response.getHeaders().getLocation();
assertThat(location).isNotNull();
assertThat(location.getPath()).startsWith("/orders/");
```

Không áp dụng assertion 201/Location lên API chủ ý trả 202 theo workflow bất đồng bộ. Chọn một contract nhất quán, kiểm tra status, URL, body và DB state theo contract đó.

## 9. Negative path: HTTP validation và không phát sinh side effect

Một yêu cầu sai không nên tạo order, outbox event hoặc một external reservation ngoài ý muốn.

```java
@Test
void givenMissingSku_whenPostingHttp_thenReturns400WithoutPersisting() {
    String externalId = "it-" + UUID.randomUUID();
    String body = """
        {"externalOrderId":"%s","quantity":2}
        """.formatted(externalId);

    HttpEntity<String> request = new HttpEntity<>(
        body,
        jsonHeaders()
    );

    ResponseEntity<String> response = rest.exchange(
        "/orders",
        HttpMethod.POST,
        request,
        String.class
    );

    assertThat(response.getStatusCode())
        .isEqualTo(HttpStatus.BAD_REQUEST);

    Integer count = jdbc.queryForObject(
        "SELECT count(*) FROM orders WHERE external_order_id = ?",
        Integer.class,
        externalId
    );
    assertThat(count).isZero();
}
```

Ví dụ giả định controller áp `@Valid` hoặc một validation policy từ chối `sku` thiếu. Java text block và `String.formatted` cần phiên bản Java hiện đại. Để mạnh hơn, có thể assert error code, field path và `Content-Type` của error response (ví dụ `application/problem+json` nếu API dùng Problem Details).

**Đừng chỉ assert 400.** Nếu service đã lưu order rồi mới throw validation exception, response vẫn có thể là 400 trong khi DB bị bẩn. Việc assert **không tồn tại side effect** là một phần của integration contract.

### 9.1. Ma trận lỗi HTTP nên tách riêng

| Điều kiện | Status thường thấy nếu contract quy định | Assertion bổ sung |
| --- | --- | --- |
| JSON không parse được | 400 | Error schema và không ghi DB |
| Thiếu field bắt buộc | 400 | Field-level error và không ghi DB |
| Sai media type | 415 | Không gọi service/không ghi DB |
| `Accept` không được hỗ trợ | 406 nếu negotiation không đáp ứng | Header/body phù hợp |
| Dùng HTTP method sai | 405 | `Allow` header nếu có |
| Trùng business key | 409 trong ví dụ | Không nhân đôi order hoặc reservation |
| Tài nguyên không tồn tại | 404 | Không leak thông tin ngoài contract |
| Không xác thực | 401 tùy security contract | `WWW-Authenticate` nếu policy yêu cầu |
| Không đủ quyền | 403 tùy security contract | Không có side effect |

Mã trạng thái cụ thể phụ thuộc API contract, security và exception mapping; chẳng hạn `422 Unprocessable Content` có thể được chọn cho một số lỗi semantic validation. Đừng viết tests chỉ dựa vào “status đúng theo ý kiến chung” mà không thống nhất hợp đồng của dịch vụ.

## 10. Headers, cookies, content negotiation và encoding

HTTP thật đáng giá vì nó kiểm tra nhiều đặc tính không xuất hiện khi gọi controller như một method:

- `Content-Type`: server có parse JSON đúng, có trả media type phù hợp không?
- `Accept`: client yêu cầu định dạng nào và response có tương thích không?
- `Location`: tài nguyên mới được trỏ đúng đường dẫn không?
- `Cache-Control`/`ETag`: response GET có đúng caching policy không?
- `Set-Cookie`: session và cookie attributes có đúng contract không?
- `X-Correlation-ID` hoặc trace headers: được chấp nhận/propagate theo quy định không?
- UTF-8, ký tự tiếng Việt, Unicode surrogate/escaping: JSON round-trip có bảo toàn dữ liệu không?
- Compression/redirect handling: hành vi server/client có đúng khi bật tương ứng không?

Ví dụ:

```java
HttpHeaders headers = new HttpHeaders();
headers.setContentType(MediaType.APPLICATION_JSON);
headers.setAccept(List.of(MediaType.APPLICATION_JSON));
headers.set("X-Correlation-ID", "it-" + UUID.randomUUID());

ResponseEntity<String> response = rest.exchange(
    "/orders",
    HttpMethod.POST,
    new HttpEntity<>(
        "{\"externalOrderId\":\"it-123\",\"sku\":\"SÁCH-1\",\"quantity\":2}",
        headers
    ),
    String.class
);

assertThat(response.getHeaders().getContentType())
    .isCompatibleWith(MediaType.APPLICATION_JSON);
```

Đây chỉ là minh họa content negotiation/Unicode, không dùng external ID cố định trong suite chạy chung DB. Với kiểm thử nghiêm ngặt, kiểm tra JSON fields bằng Jackson/JsonPath thay vì so sánh raw JSON string nếu thứ tự properties hoặc whitespace không thuộc contract.

### 10.1. Cookie và session

Một request độc lập không tự giữ cookie qua nhiều lượt. Nếu test cần session-based authentication hoặc CSRF cookie, client phải có **cookie store** hoặc lấy `Set-Cookie` rồi gửi lại `Cookie` trong request kế tiếp. `TestRestTemplate` không nên bị giả định luôn tái sử dụng session/cookie giống browser; hãy cấu hình request factory/cookie handling hoặc sử dụng client được thiết kế cho kịch bản đó.

Khi response chứa `HttpOnly`, `Secure`, `SameSite` hoặc `Path`, assert theo contract và môi trường chạy (HTTP và HTTPS có hành vi cookie khác nhau). Không bỏ filter authentication chỉ vì khó tái hiện phiên login bằng HTTP client.

### 10.2. Redirects

Một số HTTP clients tự follow 3xx tùy cấu hình. Nếu cần chứng minh chính xác `302`/`307` hoặc `Location`, **tắt auto-follow redirects** hoặc sử dụng client/request factory trả về response 3xx đầu tiên. Nếu test chỉ quan tâm kết quả cuối cùng, follow redirect là lựa chọn khác nhưng phải nêu rõ boundary được kiểm chứng.

## 11. Security: request thật không dùng security context của test thread

Một bẫy quan trọng: `@WithMockUser` trong Spring Security Test có thể phù hợp với `MockMvc`, nhưng với HTTP client đi qua socket thật, authentication cần được trình bày bằng **cơ chế mà server nhận từ HTTP request**.

Test thread và server request thread có `SecurityContext` khác nhau. Không mặc định `@WithMockUser` ở JUnit method khiến HTTP request trên server được xác thực.

| Cơ chế production | Cách test ở cổng thật |
| --- | --- |
| Bearer JWT | Gửi `Authorization: Bearer <test-token>` hợp lệ theo issuer/key của môi trường test |
| HTTP Basic | Client gửi Basic auth tới test user store, không dùng tài khoản production |
| Session/cookie | Thực hiện login/test token flow rồi gửi cookie và CSRF token đúng quy trình |
| mTLS | Cấu hình client certificate và server trust policy, gửi HTTPS request thật |
| API key | Gửi header/key test được cấp cho test environment |

Nếu scope là validation không liên quan security, có thể cấu hình test-only security policy nhưng phải tuyên bố test **không kiểm chứng authentication**. Nếu scope là authentication/authorization, giữ filters và kiểm tra cả positive/negative paths bằng identity test phù hợp.

### 11.1. Ví dụ HTTP bearer header

```java
HttpHeaders headers = jsonHeaders();
headers.setBearerAuth(testJwtFor("customer-it-001"));

ResponseEntity<String> response = rest.exchange(
    "/orders",
    HttpMethod.POST,
    new HttpEntity<>(validOrderRequest(), headers),
    String.class
);
```

`testJwtFor` là helper **giả định** cung cấp token hợp lệ qua test identity provider hoặc test signing key theo cấu hình ứng dụng; không phải API Spring có sẵn. Không hardcode token production hoặc tắt signature verification để cho request qua. Với JWT, có thể cần cấu hình issuer/audience/JWK set test sao cho server vẫn đi qua đúng security filter chain.

## 12. Transaction boundary: vì sao @Transactional trên test chưa đủ?

Một lỗi kiến thức phổ biến: đặt `@Transactional` lên HTTP integration test rồi nghĩ rằng Spring sẽ rollback toàn bộ dữ liệu do `POST /orders` tạo ra sau khi method kết thúc.

Điều đó **không đúng** cho HTTP server request chạy trên thread khác.

```mermaid
sequenceDiagram
    participant T as JUnit test thread
    participant S as HTTP server thread
    participant DB as PostgreSQL
    T->>T: test-managed transaction (nếu có)
    T->>S: POST /orders qua TCP
    S->>DB: BEGIN service transaction
    S->>DB: INSERT orders + outbox
    S->>DB: COMMIT
    S-->>T: HTTP 202
    T->>DB: SELECT committed state
    T->>T: rollback test transaction
    Note over T,DB: Rollback test thread không rollback COMMIT của server
```

Với `@DataJpaTest` hoặc test service gọi đồng bộ trong test thread, test-managed transaction có thể bao lấy các thao tác trong test, và Spring TestContext thường rollback theo mặc định. Nhưng khi request đi qua socket, application transaction được mở/commit trong **server thread**. Kafka listener và scheduler cũng có transaction riêng.

Vì vậy, với HTTP integration:

1. Thường **không đặt `@Transactional` lên test method** trừ khi có mục tiêu đặc biệt, để tránh đọc nhầm state cache hoặc snapshot chưa nhất quán.
2. Tạo `externalOrderId` duy nhất theo test, không dùng key chia sẻ.
3. Kiểm tra response và trạng thái DB sau mốc commit xác định.
4. Dọn dữ liệu đã commit qua cleanup có chủ đích hoặc database/schema riêng.
5. Nếu service trả 202 trước xử lý async, dùng polling có giới hạn để đợi state cuối.

### 12.1. Không nhầm flush với commit

`repository.saveAndFlush(order)` trong transaction của test làm SQL được gửi tới DB, có thể kích hoạt constraint. Nó **không đồng nghĩa** transaction đã commit. Với HTTP endpoint, bằng chứng commit nên đọc từ nguồn dữ liệu bên ngoài transaction tạo dữ liệu hoặc kiểm chứng workflow qua HTTP GET độc lập.

### 12.2. Không biến dữ liệu cleanup thành mục tiêu chính

Nếu test gửi HTTP thành công rồi gọi `DELETE FROM orders` không có điều kiện, nó có thể xóa dữ liệu mà test khác đang dùng, nhất là khi CI chạy parallel. Chỉ dọn những resource test sở hữu, cùng outbox, retry state và external stub effects có liên quan.

## 13. HTTP 202 và workflow bất đồng bộ: accepted không phải confirmed

Trong luồng Order, response `202 Accepted` có thể chỉ chứng minh server đã **ghi nhận yêu cầu**, còn outbox publisher, Kafka consumer và Inventory vẫn tiếp tục sau đó. Một test chỉ assert HTTP 202 không kiểm chứng đầy đủ tương tác giữa API → DB → Kafka → dependency bên ngoài.

Sơ đồ hai giai đoạn:

```mermaid
sequenceDiagram
    participant T as JUnit HTTP client
    participant API as Order HTTP server
    participant DB as PostgreSQL
    participant K as Kafka
    participant I as Inventory HTTP stub
    T->>API: POST /orders
    API->>DB: INSERT order PENDING + outbox / COMMIT
    API-->>T: 202 Accepted + orderId
    DB->>K: Outbox publisher sends order.created
    K->>I: Consumer calls POST /reservations
    I-->>K: 200 RESERVED
    K->>DB: UPDATE order CONFIRMED / COMMIT
    T->>API: GET /orders/{id} (poll)
    API-->>T: 200 + CONFIRMED
```

Để kiểm tra cả luồng, một test nên có hai nhóm assertion:

- **HTTP đầu vào:** POST nhận payload, trả status/body/headers theo contract, tạo đúng business identifier.
- **Hậu điều kiện cuối:** order chuyển trạng thái cuối đúng, event không bị xử lý sai, idempotency/side effect được bảo đảm.

### 13.1. Chờ qua GET HTTP thay vì đọc database trực tiếp

Nếu muốn test từ góc nhìn **API consumer**, polling một endpoint GET thật là hợp lý:

```java
@Test
void givenInventoryAccepts_whenPostingOrder_thenEventuallyConfirmed() {
    String externalId = "it-" + UUID.randomUUID();
    arrangeInventoryAcceptsReservation(externalId);

    ResponseEntity<CreateOrderResponse> created = rest.exchange(
        "/orders",
        HttpMethod.POST,
        new HttpEntity<>(
            new CreateOrderRequest(externalId, "BOOK-1", 2),
            jsonHeaders()
        ),
        CreateOrderResponse.class
    );

    assertThat(created.getStatusCode())
        .isEqualTo(HttpStatus.ACCEPTED);
    UUID orderId = Objects.requireNonNull(
        created.getBody()
    ).orderId();

    await()
        .atMost(Duration.ofSeconds(20))
        .pollInterval(Duration.ofMillis(250))
        .untilAsserted(() -> {
            ResponseEntity<OrderView> current = rest.getForEntity(
                "/orders/{id}",
                OrderView.class,
                orderId
            );

            assertThat(current.getStatusCode())
                .isEqualTo(HttpStatus.OK);
            assertThat(current.getBody()).isNotNull();
            assertThat(current.getBody().status())
                .isEqualTo("CONFIRMED");
        });
}
```

`arrangeInventoryAcceptsReservation`, `CreateOrderRequest`, `CreateOrderResponse` và `OrderView` là helpers/types minh họa; cần hiện thực bằng hợp đồng của dự án. Test phải thực sự bật publisher, consumer, Kafka Testcontainer và Inventory stub đúng chỗ. Nếu chỉ muốn kiểm tra API/DB, hãy viết test khác có phạm vi hẹp hơn.

**Tại sao dùng Awaitility?** Nó đợi một **điều kiện có thể quan sát** trong giới hạn, không chờ một số giây cố định rồi đoán consumer đã chạy. Thời gian tối đa phải dựa vào policy retry/CI; không nâng lên vô hạn để che lỗi kết nối hoặc deadlock.

### 13.2. Race khi publish event và consumer chưa sẵn sàng

Broker đã start không có nghĩa Kafka listener đã subscribe hoặc được assign partition. Nếu test phát event quá sớm và consumer dùng offset policy không phù hợp, một event có thể không được xử lý theo kỳ vọng test.

Hãy:

1. Đợi topic tồn tại/ready và listener được khởi động theo cơ chế framework đang dùng.
2. Khi cần, xác nhận consumer assignment/ready signal trước khi publish.
3. Dùng topic/group/event ID tách biệt phù hợp để tránh offset của test khác.
4. Kiểm tra trạng thái nghiệp vụ sau commit thay vì chỉ đếm số lần `send`.

Trạng thái `PENDING` của order ngay sau POST không nhất thiết là lỗi nếu contract cho phép workflow bất đồng bộ.

### 13.3. Đừng lạm dụng polling

Một test lỗi HTTP validation cần trả 400 đồng bộ không nên dùng Awaitility để đợi 400. Ngược lại, một consumer có retry và backoff hợp lệ không nên bị assert `CONFIRMED` ngay sau POST. Phân loại phần nào **đồng bộ**, phần nào **eventually consistent** trước khi viết assertions.

## 14. External HTTP dependency: server inbound thật, Inventory outbound cũng thật

Một full integration test có thể dùng hai đường HTTP riêng:

1. **Inbound:** JUnit client → Order Spring Boot embedded server trên port thật.
2. **Outbound:** Order HTTP client → Inventory HTTP stub server trên port thật.

Nếu dùng `MockRestServiceServer` cho outbound, bài test vẫn có inbound HTTP thật nhưng **chưa kiểm chứng socket của outbound client**. Đó có thể là lựa chọn đúng cho scope; cần mô tả chính xác để không đánh đồng.

### 14.1. WireMock Testcontainer cho Inventory

Một setup minh họa:

```java
@Testcontainers
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
@ActiveProfiles("integration")
class OrderWithInventoryHttpIT {

    @Container
    static final PostgreSQLContainer<?> POSTGRES =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Container
    static final GenericContainer<?> INVENTORY =
        new GenericContainer<>(
            DockerImageName.parse("wiremock/wiremock:3.10.0")
        )
            .withExposedPorts(8080)
            .waitingFor(
                Wait.forHttp("/__admin/mappings")
                    .forPort(8080)
                    .forStatusCode(200)
            );

    @DynamicPropertySource
    static void endpoints(DynamicPropertyRegistry properties) {
        properties.add(
            "spring.datasource.url",
            POSTGRES::getJdbcUrl
        );
        properties.add(
            "spring.datasource.username",
            POSTGRES::getUsername
        );
        properties.add(
            "spring.datasource.password",
            POSTGRES::getPassword
        );
        properties.add(
            "inventory.base-url",
            () -> "http://" + INVENTORY.getHost()
                + ":" + INVENTORY.getMappedPort(8080)
        );
    }

    @LocalServerPort int serverPort;
}
```

`inventory.base-url` là property **giả định** được Order HTTP client thực sự bind. Testcontainers `getHost()` và `getMappedPort(8080)` dùng cho **Order app chạy trong host JVM**. Nếu Order app chạy trong một container khác, nó cần endpoint/alias **trong Docker network**, không tự dùng host-mapped URL.

Mẫu trên chỉ khai báo hạ tầng. Để kiểm tra workflow, bài test còn phải cấu hình WireMock mappings trước khi POST và đọc request journal sau đó. Mỗi case cần một external ID riêng, reset mappings/scenario state khi dùng chung server và kiểm soát publisher/consumer.

### 14.2. Gây lỗi tại đúng tầng

| Lỗi cần mô phỏng ở Inventory | Cách tạo | Điều test HTTP inbound nên quan sát |
| --- | --- | --- |
| Inventory trả 200 + body hợp lệ | WireMock 200 response | Order cuối cùng `CONFIRMED` |
| Inventory trả 503 | Stub `503 Service Unavailable` | Retry theo policy; order chưa được xác nhận sai |
| Inventory trả 200 + JSON không hợp lệ | Stub malformed body | Client phân loại lỗi parse; state giữ nhất quán |
| Inventory phản hồi chậm | Stub response delay > read timeout | Timeout/retry có giới hạn |
| TCP bị reset | Fault proxy/Toxiproxy hoặc server đóng socket | Connection exception được phân loại; không coi là HTTP 503 |
| DNS không phân giải | Cấu hình endpoint không thể resolve từ nơi client chạy | Lỗi DNS; không mong một HTTP response status |
| TLS certificate không tin cậy | HTTPS stub với CA test chưa được trust | TLS handshake thất bại; không tắt verification |

Một WireMock trả 503 **không kiểm chứng** connection refused, DNS error hay TCP reset. Hãy dùng một fault model phù hợp nếu mục tiêu liên quan mạng.

### 14.3. Stub khác production API ở những điểm nào?

HTTP stub cho phép kiểm soát lỗi và request journal, nhưng có thể không mô phỏng đầy đủ authentication, DNS, TLS, rate limiting hay side effect của Inventory thực. Nếu interoperability với provider là mục tiêu quan trọng, thêm contract tests hoặc bài kiểm thử với môi trường provider được cho phép. Không dựa vào sandbox production hoặc API key thật một cách vô tình.

## 15. Kiểm tra idempotency qua HTTP thật

Một client có thể gửi lại `POST /orders` khi bị mất response. Với `externalOrderId` hoặc `Idempotency-Key`, ứng dụng cần một policy rõ:

- Trả về cùng resource/result cho request trùng hợp lệ; hoặc
- Trả lỗi business conflict có định nghĩa; hoặc
- Áp quy tắc riêng cho payload khác dùng chung key.

Test cần assert **kết quả sau hai request**, không chỉ status của request thứ hai.

```java
@Test
void givenSameKey_whenPostingTwice_thenDoesNotCreateDuplicateOrder() {
    String externalId = "it-" + UUID.randomUUID();
    CreateOrderRequest payload =
        new CreateOrderRequest(externalId, "BOOK-1", 2);

    ResponseEntity<String> first = rest.exchange(
        "/orders",
        HttpMethod.POST,
        new HttpEntity<>(payload, jsonHeaders()),
        String.class
    );
    ResponseEntity<String> second = rest.exchange(
        "/orders",
        HttpMethod.POST,
        new HttpEntity<>(payload, jsonHeaders()),
        String.class
    );

    assertThat(first.getStatusCode())
        .isEqualTo(HttpStatus.ACCEPTED);
    assertThat(second.getStatusCode())
        .isIn(HttpStatus.ACCEPTED, HttpStatus.CONFLICT);

    Integer count = jdbc.queryForObject(
        "SELECT count(*) FROM orders WHERE external_order_id = ?",
        Integer.class,
        externalId
    );
    assertThat(count).isEqualTo(1);
}
```

`isIn(ACCEPTED, CONFLICT)` ở đây chỉ diễn đạt **hai policy có thể lựa chọn**; trong một test production thực phải thay bằng **một status duy nhất theo hợp đồng**. Nếu ứng dụng hỗ trợ trả lại cùng order ID, assert cả identifier và payload; nếu trả 409, assert error code/conflict reason. Không để một assertion quá lỏng cho phép hai hành vi trái contract.

Với Kafka at-least-once delivery, kiểm chứng idempotency còn cần kiểm tra **một hiệu ứng giữ hàng nghiệp vụ** cho cùng operation key, không chỉ đếm hàng `orders`.

## 16. Response thời gian thực: lỗi HTTP và lỗi transport khác nhau

HTTP client có thể gặp ba dạng kết quả:

1. **HTTP response bình thường:** 200/201/202 với body/header được parse thành công.
2. **HTTP response báo lỗi:** 400/401/403/409/500/503...; server vẫn giao tiếp HTTP và trả status.
3. **Không có HTTP response hợp lệ:** connection refused, DNS failure, TLS handshake exception, connect/read timeout hoặc socket reset.

Vì vậy, một test `givenServerUnavailable_thenReturns503` không hợp lý nếu bạn cố **dừng web server**: khi không có server lắng nghe, client thường nhận connection refused, không phải HTTP 503. Muốn test controller trả 503, server phải **đang chạy** và một handler/filter/gateway phải chủ động trả 503 theo contract.

### 16.1. Tìm hiểu lỗi qua endpoint quan sát được

Ví dụ với API global error handling:

```json
{
  "code": "ORDER_VALIDATION_FAILED",
  "message": "Invalid order request",
  "details": [
    {"field": "sku", "reason": "must not be blank"}
  ],
  "correlationId": "it-order-123"
}
```

Khi assert, hãy tách các yếu tố:

- HTTP status: `400`.
- Media type: `application/json` hoặc `application/problem+json` theo contract.
- Error code: ổn định và có ý nghĩa cho client.
- Details: chứa field path/rule đúng, tránh phụ thuộc thứ tự danh sách nếu không cần.
- Correlation ID: client hoặc server tạo theo policy, được trả/ghi log đúng.
- Không lộ stack trace, password, SQL query chứa dữ liệu nhạy cảm hoặc nội dung exception nội bộ.

Không chỉ `contains("error")` trên raw body nếu API có JSON schema rõ ràng. Dùng Jackson hoặc JSON assertions để kiểm tra fields và tránh lỗi do whitespace/thứ tự.

### 16.2. Kiểm thử timeout phải có timeout phía client

Nếu HTTP client không cấu hình connect/read timeout phù hợp, test “server chậm” có thể treo rất lâu và block CI. Thiết lập timeout có chủ đích, mô phỏng delay phù hợp và assert loại lỗi/behavior, không assert “chính xác 500 ms” trên runner có scheduling jitter.

Khi ứng dụng trả `202` rồi xử lý async, không dùng network timeout của HTTP client để làm tiêu chí hoàn tất nghiệp vụ: HTTP response timeout và timeout của workflow là hai khái niệm khác.

## 17. Web server readiness và địa chỉ binding

Spring Boot `RANDOM_PORT` khởi động web server khi ApplicationContext sẵn sàng theo quá trình bootstrap. Tuy nhiên, nếu ứng dụng có startup listeners, async initialization hoặc dependency ngoài chưa ready, một request đầu có thể thất bại dù port đã được bind. Test cần:

- Đảm bảo dependency Testcontainers đã đạt wait strategy phù hợp trước khi context dùng chúng.
- Với database, migration/schema cần sẵn sàng, không chỉ TCP port mở.
- Với Kafka, consumer readiness/assignment cần được xét riêng nếu workflow phụ thuộc.
- Nếu API có readiness endpoint, có thể kiểm tra nó theo contract trước phần nghiệp vụ cần readiness cao hơn.
- Tránh `Thread.sleep(5000)` thay cho điều kiện có thể quan sát.

### 17.1. Port nào được inject?

`@LocalServerPort` dành cho port HTTP server của ứng dụng trong web environment phù hợp. Nếu Spring Boot quản lý **management/actuator server trên port riêng**, địa chỉ/port management có thể cần annotation/property riêng. Đừng mặc định một port phục vụ cả application và management endpoints khi cấu hình phân tách.

### 17.2. localhost chỉ đúng khi client chạy ở host JVM

Khi JUnit và embedded server ở cùng host:

```text
JUnit HTTP client (host JVM) --> http://localhost:<@LocalServerPort>
```

Khi application chạy trong Docker container riêng:

```text
JUnit trên host --> http://<dockerHost>:<mappedHostPort>
Container khác cùng network --> http://<serviceAlias>:<containerPort>
```

Không dùng `localhost` trong container app để gọi PostgreSQL container: `localhost` thuộc namespace của **container app**, không phải DB. Tương tự, khi Testcontainers chạy với remote Docker daemon, host để kết nối mapped port có thể không phải localhost; dùng `container.getHost()` và `getMappedPort(...)`.

### 17.3. HTTP và HTTPS là hai mức kiểm thử khác nhau

Một test truy cập `http://localhost:<port>` chứng minh HTTP socket, nhưng **không kiểm chứng TLS**. Nếu cần kiểm tra TLS termination, certificate chain, SAN, client truststore hoặc mTLS, phải chạy server HTTPS/test proxy tương ứng và cho client thực xác minh certificate. Không tắt hostname verification chỉ để một test HTTPS xanh.

## 18. Fixture, cleanup và chạy song song an toàn

Kiểm thử qua HTTP thật thường là nơi dữ liệu sống lâu hơn method test: request đã commit, scheduled publisher có thể tiếp tục chạy, Kafka consumer có thể cập nhật DB **sau khi** response trả về.

Một fixture đúng cần phân biệt:

| Tài nguyên | Cách tạo | Cách cô lập | Rủi ro nếu dùng chung |
| --- | --- | --- | --- |
| `externalOrderId`, `eventId` | Sinh UUID per test | Key riêng | Duplicate key, đọc nhầm order |
| PostgreSQL rows | POST hoặc setup có chủ đích | Schema/database hoặc cleanup theo ID | Test khác xóa row |
| Outbox records | Service transaction | Theo aggregate/event ID | Publisher xử lý sau teardown |
| Kafka topic/group | Infrastructure setup | Scope theo suite hoặc test khi cần | Message cũ, offset sai, consumer đọc chéo |
| Inventory WireMock | Setup per test | Server riêng hoặc reset mappings/scenarios/journal | Test 503→200 bị ảnh hưởng state cũ |
| Redis/cache | Setup riêng | Prefix key / instance riêng | Cache hit, rate-limit state |
| Spring singleton | Context startup | Context/bean state riêng hoặc reset có kiểm soát | Circuit breaker hoặc in-memory cache tồn dư |
| HTTP session/cookie | Client login/setup | Client cookie jar riêng | Test vô tình reuse session |

### 18.1. Cleanup đúng thời điểm

Không xóa order ngay sau khi nhận 202 nếu đang test consumer eventual completion. Theo thứ tự:

1. Gửi request với business key riêng.
2. Chờ workflow đạt trạng thái cần assert hoặc trạng thái lỗi được ghi nhận.
3. Ghi nhận kết quả cuối từ HTTP GET/DB committed read.
4. Đảm bảo publisher/consumer/retry job không còn làm việc với key đó hoặc đã được cô lập.
5. Cleanup đúng ID, hoặc để database/container disposable được hủy khi suite kết thúc.

Khi chạy parallel, `TRUNCATE orders` trong `@AfterEach` có thể xóa hàng đang dùng của test khác. Cleanup theo key hoặc isolation ở mức schema/database thường an toàn hơn.

### 18.2. Spring context cache cũng là trạng thái dùng chung

Nếu nhiều test classes có cấu hình context tương đương, Spring có thể reuse ApplicationContext. Một `DataSource`/HTTP client singleton giữ URL/port của container đã bị stop là lỗi thường gặp. Cần:

- Cho container dùng chung sống ít nhất bằng context được chia sẻ; **hoặc**
- Tạo context riêng khi mỗi class cần container/endpoint riêng, ví dụ `@DirtiesContext` có chủ đích.

Đừng lạm dụng `@DirtiesContext` vì làm tăng startup time. Nhưng cũng đừng dùng context cache để biện minh cho việc test phụ thuộc dữ liệu của class trước.

## 19. Thiết kế CI đáng tin cho HTTP qua cổng thật

Một workflow CI nên có những đặc tính:

| Hạng mục | Kỳ vọng | Cách kiểm tra |
| --- | --- | --- |
| Port | Được cấp động, không cố định 8080 | `RANDOM_PORT` và `@LocalServerPort` |
| Runtime | Embedded server khởi động trong process test | Test gửi request HTTP thật thành công |
| Database | PostgreSQL đúng version/schema test | Testcontainers, migration và DB assertions |
| Messaging | Kafka thật nếu scope yêu cầu | Broker endpoint, consumer assignment, eventual state |
| External API | Stub có kiểm soát | Request journal, response/failure scenario |
| Test profile | Không kết nối production/staging | Effective properties, allowlist endpoints |
| Fixtures | Không phụ thuộc order/event cũ | Business key riêng, chạy lặp/đổi thứ tự |
| Parallelism | Không có shared mutable state xung đột | Topic/group/schema/stub isolation |
| Resource cleanup | Không rò containers/process/port | Teardown, runner clean state |
| Failure diagnostics | Có HTTP status, correlation ID, DB state | Test report, sanitized logs, container logs |

### 19.1. Không “giảm lỗi CI” bằng cách bỏ ranh giới thật

Một test có tên `CreateOrderHttpIT` mà bị chuyển từ `RANDOM_PORT` sang `MockMvc` để chạy nhanh hơn đã **đổi phạm vi kiểm chứng**. Điều này có thể hợp lý khi chủ động tách thành `CreateOrderWebMvcTest`, nhưng phải giữ lại những test thực sự cần HTTP socket, filter chain và server thread transaction.

Tương tự, không thay PostgreSQL Testcontainer bằng H2 nếu cần kiểm tra transaction/constraint/SQL đặc thù PostgreSQL; không thay Kafka broker bằng mock nếu cần kiểm tra consumer group và event delivery.

### 19.2. Lưu dấu vết hỗ trợ điều tra

Khi test fail, thông tin hữu ích gồm:

- Tên test thể hiện condition → interaction → expected result.
- Application server port; loại client và URL effective (đã sanitize).
- HTTP method, path, status, content type, correlation ID và response error code.
- PostgreSQL transaction/row state liên quan; orderId/externalOrderId/eventId.
- Kafka topic, group, offset khi có; readiness và retry/dead-letter state.
- WireMock request journal và scenario state nếu Inventory là stub.
- Container lifecycle, Spring context ID hoặc dấu hiệu datasource trỏ port cũ.

Không dump password DB, bearer token, cookies phiên hoặc PII thực vào log CI. Một lỗi test chạy HTTP thật thường khó chẩn đoán hơn nếu chỉ in “expected 202 but was 500” mà không có error body.

## 20. Ma trận tình huống gợi ý cho một bộ HTTP integration tests

| Mã | Given | When qua HTTP client thật | Then quan sát được |
| --- | --- | --- | --- |
| `HTTP01` | JSON tạo order hợp lệ | POST /orders | Status/body đúng, order/outbox theo contract |
| `HTTP02` | Thiếu SKU | POST /orders | 400, field error, DB không có order |
| `HTTP03` | Quantity không dương | POST /orders | 400, không có side effect |
| `HTTP04` | JSON không parse được | POST /orders | 400, error schema, không ghi DB |
| `HTTP05` | Content-Type sai | POST /orders | 415 nếu contract/framework quy định |
| `HTTP06` | Accept không tương thích | POST/GET | 406 nếu content negotiation không đáp ứng |
| `HTTP07` | ID không tồn tại | GET /orders/{id} | 404 và error body phù hợp |
| `HTTP08` | Trùng external ID | POST hai lần | Policy idempotency/conflict, một bản ghi |
| `HTTP09` | Không có token | POST protected endpoint | 401, không có mutation |
| `HTTP10` | Token thiếu quyền | POST protected endpoint | 403, không có mutation |
| `HTTP11` | Có quyền hợp lệ | POST protected endpoint | Request đi qua filter, tạo order theo contract |
| `HTTP12` | Inventory trả success | POST rồi polling GET | Order eventually CONFIRMED |
| `HTTP13` | Inventory 503 tạm thời | POST rồi polling GET/DB | Retry và trạng thái đúng policy |
| `HTTP14` | Inventory trả body sai | POST rồi kiểm tra state | Không xác nhận success sai |
| `HTTP15` | Kafka consumer chưa ready | Bật/publish theo workflow | Test chờ assignment; không mất event do race |
| `HTTP16` | Outbox write lỗi | POST /orders | Response lỗi theo contract, không commit một nửa |
| `HTTP17` | Unicode trong SKU/note | POST rồi GET | Giá trị không bị hỏng encoding |
| `HTTP18` | Request có correlation header | POST /orders | Propagation/tracing theo contract |
| `HTTP19` | Ứng dụng sử dụng session | Login rồi POST | Cookie/CSRF flow hợp lệ |
| `HTTP20` | Chạy nhiều class/song song | Gửi request với ID riêng | Không tranh port, không đọc nhầm dữ liệu |

Không phải API nào cũng phải triển khai toàn bộ ma trận. Chọn ca theo hợp đồng thực và ranh giới module; ưu tiên một số test sâu có bằng chứng commit/side effect thay vì chỉ tăng số method assert status.

## 21. Quy trình chẩn đoán lỗi HTTP integration test

```mermaid
flowchart TD
    A["HTTP integration test thất bại"] --> B{"HTTP client có response?"}
    B -->|Không| C["Kiểm tra host/port, server bind, TLS, DNS, timeout"]
    B -->|Có| D{"HTTP status đúng?"}
    D -->|Không| E["Kiểm tra filter/security, MVC, JSON, advice, route"]
    D -->|Có| F{"Response headers/body đúng?"}
    F -->|Không| G["Kiểm tra converter, content negotiation, serialization"]
    F -->|Có| H{"Dữ liệu/side effect đúng?"}
    H -->|Không| I["Kiểm tra commit, fixture, Kafka, retry, background jobs"]
    H -->|Có| J["PASS theo phạm vi đã định nghĩa"]
```

### Lỗi A: Connection refused ở localhost:8080

Bạn dùng `@SpringBootTest(RANDOM_PORT)` nhưng HTTP client hardcode 8080. Thay bằng port lấy qua `@LocalServerPort`, hoặc dùng `TestRestTemplate` đã được Boot cấu hình theo server test.

Nếu client đang chạy **trong một container khác**, `localhost` không trỏ về Spring Boot server container. Sử dụng network alias/port phù hợp với nơi client chạy.

### Lỗi B: HTTP 404 dù route tồn tại

Kiểm tra request path, `server.servlet.context-path`, `spring.mvc.servlet.path`, version prefix, HTTP method, controller mappings và host/port đang gọi. Một route chỉ được bật trong profile khác cũng có thể không tồn tại trong test context.

Không chỉ tăng timeout: HTTP 404 là response hợp lệ, cần kiểm tra routing contract.

### Lỗi C: HTTP 401/403 khi mong 400

Request bị filter chain/security từ chối trước validation. Với HTTP socket thật, `@WithMockUser` trên test thread thường không cấp authentication cho server thread. Cấp credential/token/cookie test phù hợp, hoặc chủ động định nghĩa scope test MVC khác không kiểm tra security.

### Lỗi D: HTTP 415 khi mong 202

Client thiếu `Content-Type: application/json` hoặc dùng media type server không hỗ trợ. Đặt header đúng và kiểm tra converter của Spring MVC thực tế.

### Lỗi E: HTTP 202 nhưng DB không có order

Xem contract và thời điểm commit: service có thể ghi async; `@Transactional` có thể rollback vì exception; test có thể query sai database hoặc sai schema; consumer/worker có thể làm thay đổi row. Đọc effective datasource URL, migration, transaction logs và trạng thái theo external ID.

Nếu contract đòi commit trước 202, thiếu row ngay sau response là lỗi cần xử lý. Nếu contract cho phép xử lý deferred, dùng polling có giới hạn.

### Lỗi F: Kafka consumer không chạy hoặc chạy quá sớm

Kiểm tra broker bootstrap URL, advertised listener, topic/group, offset policy, listener assignment và việc publisher đã bật hay chưa. HTTP 202 không chứng minh event đã được xử lý. Không dùng `Thread.sleep` cố định thay cho readiness.

### Lỗi G: Test class thứ hai bị lỗi datasource

Spring TestContext cache có thể tái sử dụng `DataSource` trỏ tới mapped port của container đã dừng. Cần thống nhất vòng đời context/container hoặc tạo context riêng. Không giải quyết bằng việc tăng connection timeout.

## 22. Bài tập thực hành

### Bài tập A — Chuyển MockMvc thành kiểm thử socket thật

Cho một test `@WebMvcTest` kiểm tra `POST /orders` trả 400 khi thiếu SKU, hãy viết thêm một test:

1. Dùng `@SpringBootTest(webEnvironment=RANDOM_PORT)`.
2. Inject `@LocalServerPort` và `TestRestTemplate`.
3. Gửi body JSON qua HTTP socket.
4. Assert status/body/content type.
5. Kiểm tra database không có order tương ứng, với fixture key riêng.

Giải thích **điều mới được kiểm chứng**: server listener, servlet request thread và wiring thực của context; **điều chưa được kiểm chứng** nếu Kafka đã tắt.

### Bài tập B — Commit và rollback qua HTTP

Tạo hai kịch bản:

- Success: order và outbox được commit cùng transaction.
- Failure: outbox insert thất bại, order cũng không được commit.

Kiểm tra response và committed database state qua `JdbcTemplate`/GET độc lập, không trông cậy vào `@Transactional` trên JUnit method. Cô lập dữ liệu, chủ động kiểm soát publisher nền và nêu rõ tiêu chí PASS.

### Bài tập C — 202 rồi polling tới CONFIRMED

Kết hợp PostgreSQL + Kafka Testcontainers + Inventory WireMock:

1. HTTP client POST /orders nhận 202 và orderId.
2. Inventory stub nhận `POST /reservations` và trả một reservation hợp lệ.
3. Consumer xử lý event, order chuyển thành CONFIRMED.
4. HTTP client polling `GET /orders/{id}` qua port thật cho tới kết quả cuối.
5. Kiểm tra idempotency key hoặc business effect nếu event được phát lại.

Với test này, không được mock toàn bộ `OrderService` hoặc tắt Kafka consumer rồi vẫn gọi nó là full-flow integration.

### Bài tập D — Phân biệt response lỗi và lỗi mạng

Thiết kế hai test riêng:

- Server đang chạy trả HTTP 503 có error contract; client nhận `ResponseEntity` và assert 503.
- Server không lắng nghe hoặc fault proxy cắt socket; client gặp connection refused/reset, không có HTTP status.

Giải thích vì sao hai kết quả đòi hai kiểu assertion và thiết lập fault khác nhau.

### Câu hỏi tự kiểm tra

1. `@SpringBootTest` không chỉ định `webEnvironment` có bảo đảm HTTP server socket thật không?
2. Vì sao `@LocalServerPort` phù hợp hơn hardcode `localhost:8080`?
3. `MockMvc` kiểm chứng phần nào giống HTTP thật, và phần nào nó không kiểm chứng?
4. Vì sao `TestRestTemplate` hữu ích khi assert status HTTP 400/500?
5. Khi dùng `RestClient.retrieve()`, điều gì có thể xảy ra trước khi bạn nhận `ResponseEntity` cho HTTP 404?
6. `@Transactional` trên test method có rollback commit của HTTP server thread không? Vì sao?
7. Một HTTP response 202 chứng minh Kafka consumer đã xử lý đơn chưa?
8. Tại sao `@WithMockUser` trên test method không tự xác thực request chạy qua socket?
9. Khi nào test cần WireMock/Toxiproxy thật thay vì `MockRestServiceServer`?
10. Vì sao bạn phải reset WireMock scenario và cô lập database/Kafka khi chạy parallel?

## 23. Checklist trước khi merge

- [ ] Test dùng `RANDOM_PORT` khi mục tiêu là HTTP socket thật, không dùng nhầm `MOCK`.
- [ ] HTTP client gọi đúng port được cấp; không hardcode 8080.
- [ ] Client có phương án xử lý 4xx/5xx theo semantics của thư viện đang dùng.
- [ ] Request kiểm tra method/path/headers/JSON/body theo contract thực.
- [ ] Response assertions gồm status, content type, headers, JSON contract khi cần.
- [ ] Security filter/authentication/CSRF được chạy đúng phạm vi; không nhầm security context của JUnit thread.
- [ ] Test không chỉ assert 202 mà có bằng chứng DB commit/outbox khi đó là mục tiêu.
- [ ] Với workflow async, đợi trạng thái cuối bằng Awaitility hoặc polling có giới hạn.
- [ ] PostgreSQL/Kafka và external stub được nối bằng endpoint test, không gọi nhầm production/staging.
- [ ] WireMock/Toxiproxy gây lỗi đúng tầng: HTTP response khác DNS/TCP/TLS failure.
- [ ] `@Transactional` trên test không bị dùng như cách dọn committed side effects của server thread.
- [ ] Fixture có external ID/event ID riêng; cleanup đúng dữ liệu và không xóa của test khác.
- [ ] Publisher/consumer/scheduler có vòng đời rõ, không ghi dữ liệu sau teardown.
- [ ] Spring context cache và Testcontainers lifecycle không giữ URL/port đã dừng.
- [ ] Runner CI dùng dynamic ports, không phụ thuộc service chạy sẵn trên laptop.
- [ ] Test report/log có correlation ID, status và committed state khi fail, không chứa secrets.
- [ ] Tên test thể hiện đúng phạm vi: MVC mock test, HTTP socket IT hoặc full-flow IT.

## 24. Tổng kết

**Kiểm thử qua HTTP client khi server chạy trên cổng thật** giúp xác minh những ranh giới mà lời gọi controller trực tiếp hoặc `MockMvc` không bao phủ đầy đủ: socket, servlet request thread, filter chain, content negotiation và cách giao dịch nghiệp vụ thực hiện khi request đến từ bên ngoài. `@SpringBootTest(webEnvironment=RANDOM_PORT)`, `@LocalServerPort` và một HTTP client như `TestRestTemplate` hoặc `RestClient` là nền tảng của phương pháp này. Kết hợp với PostgreSQL/Kafka Testcontainers, HTTP stub có kiểm soát, fixture độc lập và polling trạng thái đã commit sẽ biến test HTTP thành **bằng chứng tích hợp có ý nghĩa**, không chỉ là test nhận được status mong muốn. Luôn chọn phạm vi rõ ràng, cấu hình endpoint theo nơi client chạy, và đảm bảo test lặp lại được trên CI sạch.
