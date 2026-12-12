# Đối chiếu hành vi được kiểm tra bởi test slice và full integration test

## 1. Cùng một chức năng có thể được kiểm tra ở nhiều ranh giới

Một API tạo đơn hàng có thể được kiểm tra bằng nhiều kiểu test:

- @WebMvcTest kiểm tra route, validation, JSON và HTTP error mapping của controller.
- @DataJpaTest kiểm tra entity mapping, repository query, constraint và transaction với PostgreSQL.
- @RestClientTest kiểm tra cách HTTP client xây request và diễn giải response từ payment provider giả lập.
- @SpringBootTest kiểm tra wiring và luồng service trong application context đầy đủ.
- @SpringBootTest(RANDOM_PORT) kiểm tra request đi qua embedded HTTP server, service, database và các dependency đã cấu hình.
- Một test chạy trên môi trường đã deploy có thể kiểm tra nhiều service thực sự giao tiếp qua network; đó là phạm vi end-to-end rộng hơn.

Nếu tất cả đều có test tên createsOrder, rất dễ cho rằng chúng trùng nhau. Nhưng mỗi test có thể bảo vệ một hành vi khác nhau. Controller trả đúng JSON không chứng minh transaction đã commit; repository lưu đúng row không chứng minh HTTP security filter đã từ chối tenant sai; outbox có event không chứng minh Kafka consumer đã xử lý event.

Trong chương **Thực hành tổng hợp** của module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**, chúng ta học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài; thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu nhằm tạo bộ test ổn định trong CI.

Bài này tập trung vào câu hỏi: **một test slice chứng minh điều gì, full integration test chứng minh thêm điều gì, và làm sao chọn đúng mức bằng chứng cho từng hành vi?**

### Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt test slice, full application-context test, HTTP server integration test và deployed end-to-end test.
- Hiểu các Spring Boot slices như @WebMvcTest, @DataJpaTest, @JsonTest, @JdbcTest, @WebFluxTest và @RestClientTest.
- Phân biệt @SpringBootTest(MOCK) với @SpringBootTest(RANDOM_PORT).
- Nhận diện boundary nào thật, boundary nào đang được mock hoặc stub.
- Lập behavior/evidence matrix cho HTTP, validation, security, database, transaction, messaging và external clients.
- Viết cùng một business scenario ở slice và full integration level với oracle phù hợp.
- Tránh kết luận test slice thay thế được bằng full integration test chỉ vì cùng input/output.
- Hiểu transaction rollback trong test-managed transaction và request chạy ở server thread.
- Chọn test level theo risk, feedback speed, maintenance cost và CI stability.
- Xây bộ test nhiều tầng nhưng không nhân bản assertions vô ích.

## 2. Bốn khái niệm thường bị gọi chung là “integration test”

| Kiểu test | Phạm vi thường có | Ví dụ |
|---|---|---|
| Test slice | Một phần framework/app được cấu hình có chủ đích | MVC controller + converters + filters |
| Full application-context test | Hầu hết cấu hình/beans của ứng dụng được load | Service, repositories, clients, messaging config |
| HTTP server integration test | Full context + embedded server + socket | RANDOM_PORT và HTTP client thật |
| Deployed end-to-end test | Nhiều ứng dụng đã deploy, network/config thật hơn | API gateway → order service → payment sandbox |

Tên “full integration” trong team có thể mang nghĩa khác nhau. Vì vậy, khi review một test, hãy ghi **boundary thực tế** thay vì chỉ ghi annotation.

### Full context không đồng nghĩa mọi dependency đều thật

Một @SpringBootTest có thể dùng:

- PostgreSQL Testcontainers thật.
- Kafka Testcontainers thật.
- WireMock thay payment provider production.
- Mockito mock cho một gateway chưa thuộc scope.
- In-memory cache hoặc local filesystem.
- Embedded server hoặc mock web environment.

Đây vẫn có thể là integration test có giá trị. Nhưng kết luận phải giới hạn theo các dependency thật được kiểm tra. @SpringBootTest không tự biến mọi external dependency thành production-like service.

### Test slice không có nghĩa chỉ một class

@WebMvcTest có thể load controller, MVC infrastructure, converters, controller advice, filters và một phần security configuration theo cấu hình ứng dụng. @DataJpaTest có thể load entity, repositories và JPA infrastructure. Slice có nhiều component phối hợp nhưng cố ý giới hạn phần còn lại.

## 3. Bản đồ Spring Boot test slices

| Annotation | Trọng tâm | Những thứ thường được kiểm tra | Những thứ không tự chứng minh |
|---|---|---|---|
| @WebMvcTest | Spring MVC | Routing, binding, validation, serialization, exception mapping | Service/DB transaction thật |
| @WebFluxTest | Reactive web layer | Router/controller, codecs, reactive web behavior | Toàn bộ reactive pipeline và external services |
| @DataJpaTest | JPA persistence | Entity mapping, repositories, JPQL/SQL integration, constraints | HTTP/controller/messaging workflow |
| @JdbcTest | JDBC | SQL, row mapping, transaction với datasource | JPA và API |
| @JsonTest | JSON serialization | Jackson configuration, JSON shape | HTTP routing và business workflow |
| @RestClientTest | REST client | Request construction, converters, response/error handling | Provider production semantics |
| @SpringBootTest | Full app context | Bean wiring, auto-configuration, app composition | Network thật nếu web environment không mở server |
| @SpringBootTest(RANDOM_PORT) | Full context + embedded server | HTTP request qua socket và application flow | Deployed topology/production provider nếu còn stub |

Spring Boot cung cấp thêm các test slices tùy module và phiên bản. Hãy kiểm tra annotation/auto-configuration của version dự án thay vì giả định mọi slice có cùng behavior qua các bản Boot.

## 4. Đối chiếu @WebMvcTest và full HTTP test

Một controller tạo đơn có thể làm các việc:

1. Nhận POST /api/orders.
2. Bind JSON thành request DTO.
3. Validate quantity/product ID.
4. Lấy principal/tenant từ security context.
5. Gọi OrderService.
6. Chuyển kết quả thành JSON và 201 Created.
7. Trả Location header.

@WebMvcTest phù hợp để kiểm tra 1–4 và 6–7 ở MVC boundary, thường mock service ở bước 5. Full HTTP integration test có thể xác minh cả service và DB thật, tùy dependency setup.

### Ma trận hành vi

| Hành vi | @WebMvcTest | Full context + RANDOM_PORT |
|---|---|---|
| Route/method mapping | Có | Có |
| JSON binding/validation | Có | Có |
| Controller advice/error body | Có | Có |
| Security filter chain | Có thể, theo cấu hình slice | Có, theo full config |
| Service business rule | Thường mock; không chứng minh implementation thật | Có nếu service thật được inject |
| Transaction DB | Không nếu service/repository mock | Có nếu datasource/transaction thật |
| Response sau commit | Không | Có thể kiểm tra qua JDBC |
| Network socket/embedded server | Không, MockMvc mô phỏng servlet request | Có |
| Production gateway/TLS/load balancer | Không | Không, nếu chỉ embedded server |

### Một điểm quan trọng

@SpringBootTest(webEnvironment = MOCK) cùng @AutoConfigureMockMvc load full context nhưng vẫn dùng MockMvc. Nó **không** giống RANDOM_PORT. Có thể test wiring đầy đủ và MVC flow, nhưng request không đi qua một TCP socket tới embedded server.

## 5. Cùng một behavior: controller trả 422 khi quantity bằng 0

Đây là một behavior phù hợp để kiểm tra nhanh bằng MVC slice:

```java
@WebMvcTest(OrderController.class)
class OrderControllerValidationTest {

    @Autowired MockMvc mvc;

    @MockitoBean
    OrderService orderService;

    @Test
    void zeroQuantity_returns422WithoutCallingService()
            throws Exception {

        mvc.perform(post("/api/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"productId":"P-100","quantity":0}
                    """))
            .andExpect(status().isUnprocessableEntity())
            .andExpect(jsonPath("$.code")
                .value("INVALID_QUANTITY"));

        verifyNoInteractions(orderService);
    }
}
```

@MockitoBean có trong Spring Framework mới và Spring Boot versions tương ứng; với project cũ có thể dùng cơ chế mock bean được hỗ trợ ở version đó. Cần import static post, status, jsonPath, Mockito verify và cấu hình test phù hợp.

### Test này chứng minh gì?

- Controller route nhận POST.
- JSON request bind được.
- Validation/error mapping tạo status và error code đúng.
- Controller không gọi service nếu validation được thực hiện trước lời gọi.

### Test này chưa chứng minh gì?

- PostgreSQL không có order/outbox.
- Một background job không được enqueue bởi filter/side effect khác.
- Full application security configuration giống production.
- Request đi qua network socket.
- Một service-level business validation dựa trên DB cũng trả đúng.

verifyNoInteractions(orderService) là invocation evidence trong process. Nó không phải database readback. Nếu có code khác ngoài controller có thể enqueue side effect, cần một test boundary phù hợp khác.

## 6. Security trong slice test cần cấu hình đúng phạm vi

@WebMvcTest có thể bao gồm security filters/configuration được Spring Boot/Spring Security nhận diện hoặc import vào slice. Tuy nhiên, custom SecurityFilterChain, method security, tenant resolver hoặc filter được khai báo trong cấu hình ngoài slice có thể không tự được nạp.

Khi test 401/403:

- Xác minh filter chain cần thiết có trong test context.
- Dùng test principal/authorization đúng contract.
- Không chỉ dùng annotation test user rồi kết luận token parsing/JWT signature đã được kiểm tra.
- Nếu cần kiểm JWT decoder, issuer/audience hoặc claim mapping, cấu hình decoder thật hoặc test double có contract rõ.
- Nếu cần chứng minh cấu hình security toàn ứng dụng, thêm full context/server test.
- Assert response không rò dữ liệu và service không được gọi khi quyền bị từ chối.

### Ví dụ một test slice và một full test có vai trò khác

- Slice: role thiếu quyền → controller endpoint trả 403, service không được gọi.
- Full HTTP: token/tenant thực tế theo security config → request của tenant B không đọc được order tenant A và không tạo side effect.

Cả hai test có thể cùng trả 403 nhưng bảo vệ các failure modes khác nhau.

## 7. @DataJpaTest: persistence slice có thể dùng database thật

@DataJpaTest tập trung vào JPA. Nó thường cấu hình entity/repository, TestEntityManager và transaction test-managed. Theo mặc định, test được bao trong transaction và rollback sau mỗi test method. Điều này tiện cho isolation, nhưng không phải bằng chứng rằng một HTTP server thread khác cũng tham gia transaction ấy.

Ví dụ:

```java
@DataJpaTest
@Testcontainers
class OrderRepositoryTest {

    @Container
    @ServiceConnection
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired OrderRepository orders;
    @Autowired TestEntityManager entityManager;

    @Test
    void findsOrdersByTenantAndStatus() {
        UUID tenantId = UUID.randomUUID();

        OrderEntity order = new OrderEntity(
            UUID.randomUUID(),
            tenantId,
            "P-100",
            2,
            new BigDecimal("250000.00"),
            OrderStatus.CONFIRMED
        );

        entityManager.persist(order);
        entityManager.flush();
        entityManager.clear();

        List<OrderEntity> found =
            orders.findByTenantIdAndStatus(
                tenantId, OrderStatus.CONFIRMED
            );

        assertThat(found)
            .extracting(OrderEntity::getProductId)
            .containsExactly("P-100");
    }
}
```

Đây là ví dụ minh họa; constructor, repository method và entity mapping phụ thuộc project. @ServiceConnection cần Spring Boot/Testcontainers integration tương ứng (Spring Boot 3.1+). Nếu version dự án chưa hỗ trợ, có thể cấu hình datasource bằng @DynamicPropertySource.

### Test này chứng minh gì?

- Mapping entity sang PostgreSQL schema hoạt động.
- Repository query trả dữ liệu đúng.
- Constraints/SQL/JPQL tương tác với database engine thật.
- Flush có thể làm lộ lỗi SQL/constraint trước khi test kết thúc.

### Chưa chứng minh gì?

- HTTP route/security/controller.
- Service transaction boundary trong một request thật.
- Commit bền vững sau khi API trả response.
- Outbox relay hoặc Kafka consumer.
- Payment provider side effect.

flush() gửi thay đổi xuống database nhưng transaction test-managed vẫn có thể rollback. clear() loại persistence context cache, nhưng vẫn không đồng nghĩa transaction đã commit.

## 8. Phân biệt flush, commit và visibility từ transaction khác

Ba trạng thái này không được dùng thay nhau:

| Mốc | Ý nghĩa | Có thể rollback? |
|---|---|---|
| Entity được persist trong persistence context | Thay đổi đang được quản lý | Có |
| flush() | SQL được gửi tới DB trong transaction hiện tại | Có |
| Transaction commit | Database chấp nhận commit | Không rollback bằng transaction cũ |
| Connection khác đọc sau commit | Quan sát durable state theo isolation/replica path | Phản ánh committed state nhìn thấy được |

Trong @DataJpaTest, test thường chạy trong transaction do Spring TestContext quản lý. Nếu mục tiêu là kiểm repository mapping, rollback cuối test rất hữu ích. Nếu mục tiêu là kiểm commit boundary, cần thiết kế test commit thật và readback qua transaction/connection khác, đồng thời cleanup có scope.

### Một lỗi suy luận phổ biến

Test gọi repository save(), rồi findById() trả entity đúng. Entity có thể vẫn nằm trong first-level cache. Không được dùng điều đó để kết luận row đã commit. Dùng flush/clear để kiểm SQL/ORM behavior; dùng transaction commit và fresh read để kiểm durability.

## 9. @RestClientTest: test HTTP client mà không cần full application

Payment client có trách nhiệm tạo request:

- URL/path đúng.
- Header idempotency/correlation đúng.
- JSON payload đúng amount/currency.
- Parse provider response.
- Map 4xx/5xx/timeout thành lỗi domain theo policy.

@RestClientTest có thể cấu hình client slice với MockRestServiceServer cho các loại client được hỗ trợ. Ví dụ:

```java
@RestClientTest(PaymentRestClient.class)
class PaymentRestClientTest {

    @Autowired PaymentRestClient client;
    @Autowired MockRestServiceServer server;

    @Test
    void authorize_sendsIdempotencyKeyAndMapsResponse() {
        server.expect(requestTo("/authorizations"))
            .andExpect(method(HttpMethod.POST))
            .andExpect(header(
                "Idempotency-Key", "checkout-K1"
            ))
            .andRespond(withSuccess(
                """
                {"authorizationId":"A-10","status":"AUTHORIZED"}
                """,
                MediaType.APPLICATION_JSON
            ));

        PaymentAuthorization result =
            client.authorize(
                new AuthorizePayment("checkout-K1", "250000.00")
            );

        assertThat(result.authorizationId())
            .isEqualTo("A-10");
        assertThat(result.status())
            .isEqualTo(PaymentStatus.AUTHORIZED);

        server.verify();
    }
}
```

Ví dụ phụ thuộc loại HTTP client/configuration của ứng dụng và @RestClientTest version. MockRestServiceServer kiểm request/response ở client boundary, thường không tạo một external provider process thật trên TCP. Nếu client dùng WebClient, custom transport hoặc cần kiểm timeout/network behavior qua socket, chọn test setup tương ứng, chẳng hạn WireMock với adapter thật.

### Test slice này bảo vệ

- URI/request construction.
- Header và serialization.
- Response mapping và error handling trong client code.

### Nó không bảo vệ

- Provider production authorization/settlement.
- Payment ledger state.
- Order DB transaction.
- Retry orchestration giữa nhiều services.

Một full integration test có thể ghép application với WireMock server qua HTTP socket để kiểm wiring/configuration; nó vẫn không chứng minh semantics production provider.

## 10. @JsonTest: serialization là contract riêng

Khi API trả OrderResponse, có thể kiểm:

- Field names, enum representation, null inclusion.
- Date/time format và timezone.
- Decimal representation.
- Custom serializers/deserializers.
- Versioned event JSON.

@JsonTest giúp tập trung vào JSON components và object mapper configuration. Nó có thể bắt lỗi wire contract nhanh hơn full context.

Ví dụ:

```java
@JsonTest
class OrderResponseJsonTest {

    @Autowired JacksonTester<OrderResponse> json;

    @Test
    void serializesStableApiFields() throws Exception {
        OrderResponse response = new OrderResponse(
            "O-100",
            "CONFIRMED",
            new BigDecimal("250000.00")
        );

        assertThat(json.write(response))
            .extractingJsonPathStringValue("$.orderId")
            .isEqualTo("O-100");

        assertThat(json.write(response))
            .extractingJsonPathStringValue("$.status")
            .isEqualTo("CONFIRMED");
    }
}
```

Constructor và record/class fields là ví dụ. Test JSON slice không chứng minh controller chọn đúng DTO hoặc HTTP content negotiation; cần MVC test cho việc đó. Nếu serializer config chỉ được import ở full app context, đảm bảo slice load đúng config liên quan.

## 11. @WebFluxTest và reactive full integration

Với WebFlux, cần phân biệt:

- @WebFluxTest: slice của reactive web layer.
- WebTestClient bind vào application context: có thể test reactive web stack mà không cần mở TCP server.
- @SpringBootTest(RANDOM_PORT) + WebTestClient: gọi embedded server qua HTTP.
- Deployed E2E: gọi service đã triển khai.

Một WebFlux slice có thể kiểm reactive controller, codecs, validation và error mapping; không tự chứng minh backpressure xuyên Kafka/database hoặc network timeout của external provider.

### Không biến reactive pipeline thành blocking test

Nếu application dùng Reactor, assertion cần subscribe/await đúng semantics, giới hạn thời gian và tránh .block() tùy tiện trong event-loop. Test slice có thể xác minh Mono/Flux output, còn full integration test cần xác minh resource lifecycle, cancellation, timeout và transaction/reactive context khi đó là contract.

## 12. Full @SpringBootTest không nhất thiết mở HTTP port

Các cấu hình phổ biến:

| Cấu hình | Context | Web runtime | Client test thường dùng |
|---|---|---|---|
| @SpringBootTest mặc định | Full | Theo web application type, thường mock web environment trong test | Có thể kết hợp MockMvc |
| @SpringBootTest(webEnvironment = MOCK) | Full | Mock servlet/reactive environment | MockMvc/context-bound client |
| @SpringBootTest(webEnvironment = RANDOM_PORT) | Full | Embedded server trên port ngẫu nhiên | TestRestTemplate/WebTestClient |
| @SpringBootTest(webEnvironment = DEFINED_PORT) | Full | Embedded server trên port cấu hình | HTTP client; dễ va chạm port |
| @SpringBootTest(webEnvironment = NONE) | Full non-web | Không web server | Direct bean/service invocation |

Cấu hình chính xác phụ thuộc ứng dụng servlet hay reactive và Spring Boot version. Với integration suite song song, RANDOM_PORT thường tránh xung đột host port hơn DEFINED_PORT.

### Full context + MockMvc vẫn có giá trị

Nó có thể bắt bean wiring, security config, controller advice, service integration và repository wiring trong full context. Nhưng MockMvc không tạo cùng network boundary như embedded server + TCP client. Nếu bug cần kiểm actual server connector, port binding, HTTP stack hoặc socket behavior, chọn RANDOM_PORT.

## 13. Full HTTP integration test: response và database phải được đối chiếu

Ví dụ một request tạo đơn qua embedded server:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
@Testcontainers
class OrderApiIntegrationTest {

    @Container
    @ServiceConnection
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;
    @Autowired ObjectMapper mapper;

    @Test
    void createsOrder_andCommitsExpectedState()
            throws Exception {

        UUID tenantId = seedAuthenticatedTenant();
        HttpHeaders headers =
            authenticatedJsonHeaders(tenantId);
        headers.set(
            "Idempotency-Key",
            UUID.randomUUID().toString()
        );

        ResponseEntity<String> response =
            http.exchange(
                "/api/orders",
                HttpMethod.POST,
                new HttpEntity<>(
                    """
                    {"productId":"P-100","quantity":2}
                    """,
                    headers
                ),
                String.class
            );

        assertThat(response.getStatusCode())
            .isEqualTo(HttpStatus.CREATED);

        JsonNode body = mapper.readTree(response.getBody());
        UUID orderId = UUID.fromString(
            body.path("orderId").asText()
        );

        Map<String, Object> row = jdbc.queryForMap(
            """
            SELECT tenant_id, product_id, quantity,
                   total_amount, status
            FROM orders
            WHERE order_id = ?
            """,
            orderId
        );

        assertThat(row.get("tenant_id")).isEqualTo(tenantId);
        assertThat(row.get("product_id")).isEqualTo("P-100");
        assertThat(row.get("quantity")).isEqualTo(2);
        assertThat((BigDecimal) row.get("total_amount"))
            .isEqualByComparingTo("250000.00");
        assertThat(row.get("status")).isEqualTo("CONFIRMED");
    }
}
```

Đây là khung minh họa, không phải test có thể build độc lập nếu thiếu application classes, migration, auth fixture và schema. Product P-100 cần fixture unit price 125000 VND đã được seed độc lập; seedAuthenticatedTenant() phải tạo trạng thái mà security configuration thực sự tin cậy. Không tự giả định một header tenant tùy ý là authentication hợp lệ.

### Hành vi mới được chứng minh

- HTTP request đi qua embedded server.
- Full application wiring và controller/service path được sử dụng.
- Response ID liên kết với committed PostgreSQL row.
- Business fields trong DB khớp oracle độc lập.

### Vẫn chưa chứng minh

- Payment provider nếu adapter bị mock hoặc không được gọi.
- Kafka broker/consumer nếu messaging chưa bật.
- Eventual projection nếu chưa await.
- Production gateway/TLS/routing nếu chạy embedded server cục bộ.
- Tính đúng đắn của mọi error/authorization branch.

## 14. Full integration test không tự động mạnh hơn ở mọi khía cạnh

Một full test có thể yếu hơn một slice test nếu:

- Nó chỉ assert status 2xx, không kiểm body hay DB.
- Nó mock repository hoặc service quan trọng.
- Nó dùng H2 thay PostgreSQL nhưng production phụ thuộc JSONB/locking/constraint semantics.
- Nó không seed đúng tenant/role.
- Nó không xác minh event consumer.
- Nó có nhiều assertions nhưng dùng expected value lấy từ chính production service.
- Nó chạy trong context không có security filters cần thiết.
- Nó bị @Disabled hoặc không được required CI task discover.

Một @DataJpaTest với PostgreSQL thật, constraint thật và query assertions độc lập có thể là bằng chứng tốt hơn một @SpringBootTest dùng in-memory DB và mock service.

**Độ mạnh của test đến từ boundary + oracle + assertion + isolation**, không phải annotation hoặc số lượng beans được load.

## 15. Behavior matrix cho một use case tạo đơn

| Hành vi | Slice phù hợp | Full integration bổ sung |
|---|---|---|
| JSON binding/required fields | @WebMvcTest | Có thể xác nhận qua HTTP |
| Validation quantity 0 | MVC slice + parameterized | Một negative IT xác minh no side effects |
| DTO JSON format | @JsonTest | Response wire contract nếu cần |
| Repository tenant query | @DataJpaTest + PostgreSQL | HTTP security + tenant data path |
| Unique constraint | @DataJpaTest + PostgreSQL | Concurrent request nếu cần |
| Service pricing rule | Unit/service test với oracle | HTTP–DB scenario đại diện |
| Order transaction commit | Có thể test persistence/service slice | RANDOM_PORT + fresh JDBC readback |
| Order + outbox atomicity | Repository/transaction-focused IT | Full request workflow nếu risk yêu cầu |
| Kafka publish | Relay/broker integration | Full flow từ API đến broker |
| Kafka consumer replay | Consumer IT + broker/DB | Deployed E2E nếu cần topology |
| Payment request construction | @RestClientTest | WireMock socket + app wiring |
| Payment outcome unknown | Stateful fake + orchestration IT | Sandbox/E2E theo risk |
| Cross-tenant access | MVC security slice | Full HTTP security + DB ownership |
| TLS/gateway/deployment config | Không đủ | Deployed smoke/E2E |

Không cần full integration test cho mọi giá trị input. Một vài test đại diện xuyên boundary, kết hợp nhiều slice tests cho equivalence classes, thường cho feedback nhanh và diagnosis tốt hơn.

## 16. Chọn scope theo câu hỏi cần trả lời

Trước khi viết test, hoàn thành câu:

> “Nếu regression X xảy ra, tôi cần quan sát boundary Y để chứng minh Z.”

Ví dụ:

| Câu hỏi | Test scope |
|---|---|
| JSON field quantity parse đúng không? | @WebMvcTest hoặc @JsonTest tùy lỗi |
| Repository filter tenant đúng không? | @DataJpaTest |
| Service tính discount đúng không? | Unit/service test với oracle |
| Spring wiring của order service có đủ bean không? | Full context test |
| Request qua actual HTTP server có commit order không? | RANDOM_PORT + JDBC |
| Outbox relay gửi record tới Kafka không? | Relay + Kafka Testcontainers |
| Consumer xử lý replay không nhân effect? | Consumer + Kafka + DB |
| Payment client tạo request đúng không? | @RestClientTest |
| Provider timeout sau authorization có được reconcile không? | Stateful provider fake + orchestration IT |
| Deployed gateway route/secret/network policy đúng không? | Staging smoke/E2E |

Nếu không nêu được boundary cần quan sát, test có thể đang quá rộng hoặc quá hẹp.

## 17. Không đánh đồng “slice” với “mock tất cả”

Slice test có thể dùng dependency thật trong phạm vi slice:

- @DataJpaTest có thể dùng PostgreSQL Testcontainers.
- @WebMvcTest có thể dùng Spring Security filter chain và real Jackson configuration.
- @JsonTest dùng ObjectMapper modules thực được nạp trong slice.
- @RestClientTest kiểm client adapter thật trong app, dù provider response được mock.

Ngược lại, full context có thể thay một dependency bằng Mockito mock. Phân loại test dựa **đối tượng nào thật và boundary nào bị thay thế**.

### Bảng mô tả dependency

| Dependency | Slice | Full integration |
|---|---|---|
| Controller | Real trong MVC slice | Real nếu không mock |
| Service | Thường mock trong MVC slice | Real nếu bean thật được load |
| Repository | Ngoài MVC slice | Real hoặc mock tùy config |
| PostgreSQL | Không trong MVC slice | Testcontainers nếu cấu hình |
| Kafka | Ngoài MVC slice | Broker thật nếu container bật |
| Payment provider | Không trong MVC slice | WireMock/stateful fake/sandbox |
| Security | Slice config subset | Full config nếu context đầy đủ |

Tài liệu test nên ghi rõ dependency real/mock, thay vì đặt nhãn “integration” cho tất cả.

## 18. Transaction rollback trong test slice và full HTTP test

@DataJpaTest thường chạy trong transaction test-managed, rollback sau method. Điều này giúp test repository không để lại rows. Nhưng một @SpringBootTest(RANDOM_PORT) test gửi HTTP request đến server:

- JUnit test chạy trên test thread.
- HTTP request được xử lý ở server thread.
- Service transaction được mở/commit theo request.
- Listener @KafkaListener hoặc @Async có transaction riêng.
- JUnit rollback không rollback các transactions ở thread/process khác.

### Hệ quả khi chọn test scope

Nếu cần kiểm repository operation rollback trong một transaction, @DataJpaTest phù hợp. Nếu cần kiểm HTTP request commit và response, dùng full HTTP test và cleanup theo operation ID hoặc container/schema disposable. Không gắn @Transactional lên test HTTP rồi giả định server row sẽ rollback.

### Ví dụ lựa chọn

- Slice: persist entity, flush để kiểm constraint, test transaction rollback mặc định.
- Full: POST qua server, sau response đọc committed row bằng JdbcTemplate/fresh connection, rồi cleanup scoped.
- Async: chờ job/event terminal state trước khi dọn fixture.

## 19. Test slice và full integration có thể cùng dùng Testcontainers

@DataJpaTest + PostgreSQL Testcontainers chứng minh persistence với engine production-like hơn H2. @SpringBootTest(RANDOM_PORT) + cùng loại container có thể chứng minh request → service → DB.

Hai tests không trùng chỉ vì cùng dùng container:

- Repository test kiểm JPQL, mapping, constraint và query edge cases.
- HTTP integration test kiểm controller/service wiring, request context, transaction commit và response mapping.

### Quản lý lifecycle

- @Container static thường gắn container với lifecycle test class.
- @ServiceConnection hỗ trợ tự cấu hình connection details trong Spring Boot versions tương ứng.
- @DynamicPropertySource có thể đăng ký dynamic URL/credentials khi cần.
- Spring TestContext cache có thể giữ context lâu hơn container lifecycle nếu tổ chức class không cẩn thận.
- Shared singleton container giảm startup nhưng cần namespace data và lifecycle owner rõ.
- Container isRunning() chưa chứng minh schema migration hoặc application readiness.

Không copy cùng một Testcontainers setup vào mọi class mà không xét context reuse và cleanup.

## 20. Khi nào @SpringBootTest(MOCK) đủ, khi nào cần RANDOM_PORT?

### Dùng full context + MockMvc khi:

- Cần toàn bộ bean configuration/service/repository wiring.
- Cần kiểm controller advice, filters, security config.
- Không cần socket, server connector, port binding hoặc actual HTTP transport.
- Muốn test nhanh hơn server startup.

### Dùng RANDOM_PORT khi:

- Cần xác minh embedded server nhận HTTP request qua socket.
- Cần kiểm actual server filters/connector behavior trong local app.
- Cần kiểm serialization/content negotiation qua HTTP client.
- Muốn chứng minh response tương ứng với transaction đã commit trong request thread.
- Cần kiểm server/client timeout behavior ở mức local transport.

### Dùng deployed E2E khi:

- Gateway, service discovery, TLS, network policies, deployment config hoặc service-to-service routing là risk.
- Nhiều service cần chạy như trong môi trường triển khai.
- Cần kiểm external sandbox hoặc real credentials theo quy trình an toàn.

Không chọn RANDOM_PORT chỉ vì tên nghe “thật hơn”; nếu câu hỏi chỉ là controller validation, MVC slice có thể đủ.

## 21. Messaging: test slice không thể thay consumer integration

Một @DataJpaTest xác minh outbox row không chứng minh Kafka nhận event. Một relay unit test verify kafkaTemplate.send() không chứng minh broker đã ACK. Một producer test không chứng minh consumer cập nhật projection.

### Chia boundary rõ

```mermaid
flowchart LR
    A["Order API"] --> B["Order + outbox transaction"]
    B --> C["Outbox relay"]
    C --> D[("Kafka broker")]
    D --> E["Consumer"]
    E --> F[("Inbox + projection DB")]
```

| Test | Bằng chứng |
|---|---|
| Persistence slice | Outbox row commit/rollback |
| Relay integration | Broker nhận eventId |
| Consumer integration | Event deserialize và projection commit |
| Replay integration | Cùng event E hai lần nhưng một effect |
| Full API-to-event | API request tạo durable intent và event được xử lý nếu test chờ terminal |

Khi test slice không khởi động Kafka, đó là giới hạn scope có chủ đích. Đừng ghi “Kafka tested” trong report chỉ vì repository lưu outbox.

## 22. External HTTP: client slice và full app với WireMock

@RestClientTest tập trung request mapping/response conversion. Full context + WireMock server có thể kiểm:

- App property payment.base-url được bind đúng.
- HTTP adapter thật được inject vào service.
- Auth/signature/idempotency headers được truyền.
- Timeout/retry configuration trong context.
- Provider response được map vào order workflow.
- Payment ledger fake ghi một authorization khi retry cùng key.

### Phân biệt các nguồn

1. Mockito mock gateway: method invocation trong process.
2. MockRestServiceServer: request expectation ở client test harness, tùy client type.
3. WireMock qua socket: HTTP request tới fake server.
4. Stateful provider fake/sandbox ledger: business effect đã được ghi nhận theo contract.

Không phải mọi test đều cần mức 4. Nhưng khi requirement nói “một authorization duy nhất”, journal request một lần chưa đủ; cần stateful fake hoặc provider sandbox evidence.

## 23. Ví dụ negative behavior ở hai mức

**Requirement:** quantity không hợp lệ phải trả 422 và không tạo order, không ghi outbox, không gọi payment.

### MVC slice

Kiểm status/error code và verify service không được gọi:

```java
@WebMvcTest(OrderController.class)
class OrderValidationSliceTest {

    @Autowired MockMvc mvc;

    @MockitoBean
    OrderService service;

    @Test
    void invalidQuantityIsRejectedBeforeService()
            throws Exception {

        mvc.perform(post("/api/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"productId":"P-100","quantity":0}
                    """))
            .andExpect(status().isUnprocessableEntity())
            .andExpect(jsonPath("$.code")
                .value("INVALID_QUANTITY"));

        verifyNoInteractions(service);
    }
}
```

### Full HTTP integration

Gửi request tới server, sau response query database/outbox theo unique operation ID và inspect provider journal theo correlation key. Đây mới là evidence rằng toàn workflow không tạo các side effects bị cấm trong scope đã cấu hình.

Nếu validation chắc chắn nằm ở MVC binding trước service invocation, slice test đủ cho controller behavior. Full negative IT vẫn hữu ích khi có filters, audit, middleware hoặc async enqueue có thể tạo side effect trước/sau controller.

## 24. Positive behavior: full integration nên kiểm những gì?

Với POST /orders, một full HTTP–DB test đại diện nên:

- Kiểm status chính xác, content type, location và body fields.
- Parse ID từ response.
- Readback committed row bằng connection mới hoặc JdbcTemplate sau transaction.
- Kiểm tenant, product, quantity, amount, currency, status.
- Kiểm outbox intent nếu contract yêu cầu.
- Dùng expected amount từ fixture độc lập, không gọi production pricing service để tự tính expected.
- Không query latest row hoặc global count.
- Nếu có Kafka/provider, tách assertions theo completion boundary.
- Thu correlation IDs để chẩn đoán khi fail.

Không cần full integration test lặp mọi quantity invalid/valid combinations nếu MVC/domain slices đã kiểm equivalence classes và critical cross-boundary effects có đại diện.

## 25. Behavior equivalence: lúc nào một slice test thay được một full test?

Câu trả lời phụ thuộc **hành vi mục tiêu**, không phải annotation.

| Behavior mục tiêu | Slice có thể thay? | Điều kiện |
|---|---|---|
| JSON serialization của DTO | Thường có | Slice load đúng ObjectMapper/modules |
| Controller validation | Thường có | Validation config/filters cần thiết nằm trong slice |
| Repository query | Có thể | Persistence slice dùng engine/DB phù hợp |
| SQL dialect/constraint | Có thể | PostgreSQL thật nếu production phụ thuộc PostgreSQL semantics |
| Bean wiring toàn app | Không | Cần full context hoặc wiring integration phù hợp |
| Request qua embedded socket | Không | Cần RANDOM_PORT/server thực |
| Commit qua HTTP request thread | Không | Cần request tới server và committed readback |
| Kafka consumer replay | Không | Cần broker/consumer path thật hoặc harness tương đương |
| Provider request mapping | Có thể | Client slice kiểm đúng adapter contract |
| Provider + app property wiring/retry | Thường cần full context + stub server | Để kiểm cấu hình app/client thực |
| Deployed gateway/TLS | Không | Cần deployed environment |

### Tiêu chuẩn thay thế

Một test mới chỉ thay test cũ nếu:

1. Cùng requirement/contract version.
2. Cùng failure mode quan trọng.
3. Quan sát boundary đủ mạnh.
4. Oracle/assertions tương đương hoặc mạnh hơn.
5. Test mới được discover và chạy trong required CI gate.
6. Không mất security, concurrency, rollback hoặc async semantics.

Nếu chỉ trùng input/response nhưng boundary khác, đó chưa phải equivalence.

## 26. Chọn số lượng tests theo risk, không theo quota

Một chiến lược thực dụng:

- Nhiều unit tests cho business calculations và edge cases.
- Nhiều slice tests cho MVC, JSON, persistence, client mapping.
- Một số full context tests cho wiring/configuration.
- Một số full HTTP–DB tests cho critical workflows.
- Một số messaging/provider tests cho failure windows và eventual consistency.
- Ít deployed E2E tests cho deployment topology và cross-service smoke.

Tỉ lệ cụ thể tùy hệ thống. Không áp dụng “70/20/10” hoặc một pyramid cố định như KPI. Một module phụ thuộc nhiều vào SQL dialect có thể cần nhiều PostgreSQL persistence tests; module có nhiều event contracts có thể cần nhiều consumer tests.

## 27. Đừng để slice test trở thành false green

Những nguyên nhân thường gặp:

- Mock service trả object đã hard-code, controller chỉ serialize.
- Test dùng @WithMockUser nhưng production JWT claim mapping sai.
- @WebMvcTest không load custom converter/advice thật.
- @DataJpaTest dùng H2 trong khi production dùng PostgreSQL JSONB, locking hoặc collation khác.
- Test persistence chỉ đọc entity từ persistence context cache.
- @RestClientTest kiểm request body nhưng không kiểm error/retry semantics.
- @JsonTest không load module serialization dùng trong full app.
- Full context test thay repository/client quan trọng bằng mock.
- @Disabled hoặc tag filter khiến test không chạy trong CI.

### Cách tăng độ tin cậy

- Ghi dependency thật/mock trong test description hoặc docs.
- Dùng fixture/expected values độc lập.
- Dùng Testcontainers engine phù hợp với production khi database semantics quan trọng.
- Xác minh bean/configuration cần thiết thực sự có trong slice.
- Assert negative interactions cùng state khi yêu cầu không side effects.
- Kiểm test report để biết invocation có chạy.

## 28. Full integration cũng có thể tạo false green

Một test @SpringBootTest dài không tự động mạnh:

- Nó có thể dùng H2 hoặc embedded broker thay vì production-compatible engine.
- Nó có thể gọi service trực tiếp thay vì HTTP.
- Nó có thể mock OrderRepository.
- Nó có thể chỉ assert response status is 2xx.
- Nó có thể không chờ async consumer.
- Nó có thể dùng một shared DB row từ test trước.
- Nó có thể bị @Transactional rollback test thread trong khi server đã commit.
- Nó có thể assert request journal rồi gọi đó là provider business success.

Đặt tên FullIntegrationTest không làm bằng chứng mạnh lên. Viết test report với boundary thật và các điều chưa được kiểm tra.

## 29. Test slice và full test có thể chia sẻ fixture nhưng không chia sẻ state

Nên chia sẻ fixture builders và expected domain examples:

```java
final class OrderFixtures {

    static CreateOrderRequest validRequest() {
        return new CreateOrderRequest("P-100", 2);
    }

    static BigDecimal expectedTotal() {
        return new BigDecimal("250000.00");
    }
}
```

Nhưng tránh dùng một static mutable tenantId, order entity hoặc WireMock server state chung cho mọi test. Fixture factory nên tạo identity mới cho mỗi scenario; dữ liệu business expected có thể cố định nếu đó là oracle.

### Fixture cần tương thích với test level

- MVC slice: request JSON và security principal.
- JPA slice: entity/related rows đã seed trong transaction test.
- Full HTTP: tenant/account/product đã commit để server thread đọc được.
- Kafka: eventId, topic/group và consumer readiness.
- Provider: idempotency key riêng và fake ledger scope.

Không dùng fixture của slice có uncommitted entity để kỳ vọng full HTTP server thread nhìn thấy nó.

## 30. Testcontainers và context cache: lifecycle phải khớp

Một test slice và một full context class có thể cùng dùng PostgreSQL Testcontainer. Cần tránh:

- Container dừng sau class nhưng Spring context còn cached và tái sử dụng datasource URL cũ.
- Nhiều forks tạo nhiều containers/pools ngoài budget.
- Fixed host ports gây collision.
- Migration chạy lặp và lock schema dùng chung.
- Reusable container giữ data từ lần chạy trước.
- Cleanup truncate schema trước khi async workers kết thúc.

Các cách tổ chức có thể gồm container per class, shared singleton per JVM hoặc suite-level resource owner. Chọn dựa trên lifecycle, parallelism và isolation; không có một pattern đúng cho mọi module.

## 31. Đo runtime và độ ổn định theo từng test level

| Metric | Slice | Full integration |
|---|---|---|
| Context startup | Thường nhỏ hơn | Thường lớn hơn |
| External service startup | Thường không cần | Có thể nhiều containers/stubs |
| Feedback latency | Nhanh cho mapping/query nhỏ | Chậm hơn do nhiều boundaries |
| Failure diagnosis | Hẹp, dễ định vị | Có thể khó xác định hop lỗi |
| Environment sensitivity | Thấp hơn nếu dependency ít | Cao hơn |
| Isolation requirements | Framework/global state | DB, broker, ports, provider, async |
| Flake sources | Mock/config/ordering | Timing/network/container/transaction |
| CI frequency | Có thể chạy thường xuyên | Chọn gate/schedule theo cost và risk |

Không nên bỏ full integration chỉ vì nó chậm. Hãy tối ưu container/context reuse, fixture, readiness và test selection mà vẫn giữ boundary quan trọng. Ngược lại, không nên dùng full context cho mọi input permutation nếu slice test đủ oracle.

## 32. Cách tổ chức CI cho nhiều test levels

Một pipeline thường có thể chia:

```mermaid
flowchart TD
    A["Compile + unit tests"] --> B["Test slices"]
    B --> C["Persistence/client integration"]
    C --> D["Critical full HTTP integration"]
    D --> E["Messaging / provider failure scenarios"]
    E --> F["Deployed smoke / E2E"]
    F --> G["Release decision"]
```

Đây là một thứ tự gợi ý, không phải bắt buộc. Có thể chạy một số suites song song nếu resources/isolation cho phép; có thể chạy deployed E2E theo schedule hoặc pre-release. Điều quan trọng:

- Required PR gate phải chứa test thay thế cho critical risks.
- Không để full integration tests chỉ chạy thủ công nhưng docs lại tuyên bố luôn được bảo vệ.
- Không để CI task discover zero tests mà vẫn xanh.
- Report tách slice, persistence, full HTTP, messaging và E2E.
- Giữ test artifacts/correlation IDs khi failure.
- Đặt budget thời gian và owner cho quarantined tests.

## 33. Cách đọc một test report: annotation không phải evidence

Ví dụ test report ghi:

```text
OrderApiTest.createOrder
  annotation: @SpringBootTest
  webEnvironment: MOCK
  client: MockMvc
  database: H2
  repository: real
  kafka: disabled
  payment: Mockito mock
  assertions:
    status = 201
    JSON orderId not blank
```

Một test như vậy chứng minh full Spring context + MVC request path trong môi trường đó, và repository bean có thể được wired. Nhưng nó không chứng minh PostgreSQL dialect, actual HTTP socket, Kafka publish/consume hoặc provider request.

Một report khác:

```text
OrderApiIT.createOrder
  annotation: @SpringBootTest(RANDOM_PORT)
  client: TestRestTemplate
  database: PostgreSQL Testcontainers
  kafka: Kafka Testcontainers
  payment: WireMock over HTTP
  assertions:
    HTTP contract
    committed order + outbox
    Kafka consumer projection
    provider request/ledger fake
```

Report thứ hai có boundary rộng hơn, nhưng vẫn không chứng minh production payment provider semantics hoặc deployed gateway/TLS nếu dùng WireMock và embedded server. **Hãy đọc cấu hình và assertions, không chỉ annotation.**

## 34. Bài thực hành tổng hợp: chọn test level cho checkout

**Bối cảnh:** API Spring Boot nhận request tạo order; PostgreSQL lưu order; outbox relay publish Kafka; consumer tạo fulfillment projection; payment adapter gọi provider HTTP.

### Scenario A — JSON field binding

Input quantity là chuỗi sai kiểu.

- Test: @WebMvcTest.
- Assert: 400 theo contract, error code/field.
- Không cần PostgreSQL/Kafka nếu validation/binding kết thúc ở MVC.
- Thêm full IT chỉ khi custom filter/middleware có side effect hoặc wiring là risk.

### Scenario B — Quantity bằng 0

- Test slice: 422 + INVALID_QUANTITY, service không được gọi.
- Full negative IT đại diện: không order/outbox/provider side effect theo operation ID.
- Không lặp mọi giá trị invalid bằng full context nếu MVC parameterized suite đã cover equivalence classes.

### Scenario C — Repository tenant query

- Test: @DataJpaTest + PostgreSQL Testcontainers.
- Seed order cho tenant A/B.
- Assert repository query tenant A không trả row B.
- Full security test: token tenant B không thể GET order tenant A.

### Scenario D — Commit order và outbox

- Test: @SpringBootTest(RANDOM_PORT) + PostgreSQL.
- POST thật qua embedded server.
- Assert 201/body/Location.
- Fresh JDBC readback order và outbox cùng operation.
- Fault injection test riêng nếu cần chứng minh rollback atomicity.

### Scenario E — Kafka consumer replay

- Test: Kafka Testcontainers + consumer thật + projection DB.
- Publish event E hai lần.
- Await inbox/projection terminal state.
- Assert một logical business effect.
- Không thay bằng verify(kafkaTemplate.send()).

### Scenario F — Payment timeout sau authorization

- Test client slice: mapping 503/timeout theo adapter contract.
- Full orchestration IT: stateful provider fake ghi authorization rồi làm mất response.
- Retry cùng idempotency key; assert một ledger authorization và order reconciliation đúng.

### Scenario G — Deployment routing

- Test: deployed smoke/E2E.
- Gọi gateway URL trong môi trường test.
- Assert routing, auth, TLS/cert/config và cross-service behavior.
- Không cố mô phỏng tất cả điều này trong @WebMvcTest.

### Phiếu quyết định

| Behavior | Test level | Dependency thật | Mock/stub | Completion evidence |
|---|---|---|---|---|
| JSON binding | MVC slice | MVC/Jackson | Service | Status/error JSON |
| JPA query | Persistence slice | PostgreSQL | External services | JDBC/JPA rows |
| HTTP create | Full HTTP IT | Server + PostgreSQL | Payment/Kafka nếu ngoài scope | Response + committed row |
| Outbox publish | Relay IT | PostgreSQL + Kafka | External payment | Broker record |
| Consumer replay | Consumer IT | Kafka + projection DB | Other services | Inbox + one projection effect |
| Payment recovery | Orchestration IT | App + DB | Stateful provider fake | Provider ledger + reconciled order |
| Gateway/TLS | Deployed E2E | Deployed topology | Theo environment | Gateway response + service state |

**Tiêu chí đạt:** với mỗi critical behavior, chỉ ra được test nào chạy trong CI, boundary nào thật, expected oracle là gì và điều gì vẫn chưa được chứng minh.

## 35. Thực hành: viết cùng behavior ở hai cấp

Chọn behavior: **tenant không được xem order của tenant khác**.

### Slice version

- Dùng @WebMvcTest.
- Nạp security config/filters cần thiết.
- Mock service để trả forbidden/not found theo policy hoặc verify service không được gọi nếu security chặn trước.
- Assert status và error body không rò order details.

### Full HTTP version

- Khởi động full app với RANDOM_PORT.
- Seed tenant A và order O trong PostgreSQL, commit fixture.
- Tạo token/identity thật theo test security configuration cho tenant B.
- Gửi GET qua HTTP client.
- Assert 403/404 theo contract.
- JDBC readback chứng minh order A không bị thay đổi.
- Kiểm audit/event side effects nếu security contract quy định.
- Không dùng header X-Tenant tùy ý thay token nếu production không tin header đó.

### So sánh

Slice kiểm MVC/security wiring trong phạm vi slice. Full test kiểm security config, identity mapping, DB ownership và request thread. Nếu cả hai đều cần thiết, hãy ghi mục tiêu khác nhau; không xóa một test chỉ vì cùng trả 403.

## 36. Review test thay thế: bảng câu hỏi bắt buộc

| Câu hỏi | Nếu trả lời “không” |
|---|---|
| Replacement giữ cùng contract/version? | Chưa thể thay |
| Failure mode chính có còn được kích hoạt? | Cần bổ sung fault/scenario |
| Boundary thật có tương đương? | Không tuyên bố equivalence |
| Mock/stub có làm mất dependency cần kiểm? | Chọn test khác hoặc thêm test |
| Oracle/assertions tương đương hoặc mạnh hơn? | Sửa expected/assertions |
| DB state được đọc sau commit khi cần? | Chưa chứng minh durability |
| Messaging có consumer evidence khi cần? | Chưa chứng minh completion |
| Provider side effect có outcome evidence khi cần? | Request invocation chưa đủ |
| Security/tenant context có thật theo scope? | Chưa chứng minh access control |
| Test được discover trong required CI? | Chưa thay thế được |
| Test isolation/cleanup chạy parallel-safe? | Sửa trước khi tăng concurrency |
| Failure diagnostics đủ để xác định boundary? | Thêm evidence phù hợp |

## 37. Các lỗi thường gặp khi chọn test level

### Sai lầm 1 — Cho rằng full context luôn tốt hơn slice

Full context chậm hơn và có nhiều nguồn flake; nó không tự đảm bảo assertions mạnh. **Sửa:** chọn boundary theo câu hỏi.

### Sai lầm 2 — Cho rằng slice chỉ là unit test có Spring

Slice có thể kiểm tra nhiều framework components thật, như MVC pipeline hoặc JPA với database thật. **Sửa:** mô tả boundary thực.

### Sai lầm 3 — @SpringBootTest bị gọi là HTTP integration dù dùng MockMvc

MockMvc không mở TCP socket. **Sửa:** ghi webEnvironment, client và server lifecycle; dùng RANDOM_PORT nếu cần socket.

### Sai lầm 4 — @DataJpaTest dùng H2 nhưng kết luận PostgreSQL production behavior

Dialect, locking, JSONB, collation và constraints có thể khác. **Sửa:** PostgreSQL Testcontainers khi semantics phụ thuộc PostgreSQL.

### Sai lầm 5 — flush() bị coi là commit

Flush vẫn trong transaction. **Sửa:** commit và readback qua connection/transaction độc lập.

### Sai lầm 6 — Mock service được coi là test business workflow

Mock chỉ xác nhận controller interaction/response mapping. **Sửa:** full service integration khi business rule cần kiểm.

### Sai lầm 7 — Producer ACK được coi là consumer completion

Broker nhận record không chứng minh projection đã commit. **Sửa:** consumer + DB readback.

### Sai lầm 8 — WireMock request được coi là payment authorization

HTTP request tới fake server không đồng nghĩa ledger effect. **Sửa:** stateful fake hoặc sandbox evidence khi requirement nói authorization.

### Sai lầm 9 — Một full IT được dùng cho mọi input permutation

Suite chậm và diagnosis khó. **Sửa:** parameterized slice tests + critical full IT.

### Sai lầm 10 — Dùng @Transactional rollback để dọn HTTP server state

Server transaction ở thread khác. **Sửa:** cleanup scoped hoặc disposable DB/container.

### Sai lầm 11 — Không ghi rõ mock boundaries

Tên “integration” gây hiểu lầm. **Sửa:** ghi dependency real/mock/stub trong test docs/report.

### Sai lầm 12 — Chỉ nhìn test count/coverage

Không biết requirement/failure mode nào được bảo vệ. **Sửa:** behavior/evidence matrix.

## 38. Checklist review trước khi merge

- [ ] Test ghi rõ hành vi/contract mục tiêu, không chỉ tên annotation?
- [ ] Đã phân biệt slice, full context, HTTP server integration và deployed E2E?
- [ ] @WebMvcTest có đủ controller advice, converters, filters và security config cần thiết?
- [ ] Mock service trong MVC slice được ghi rõ và không bị hiểu là business service thật?
- [ ] @DataJpaTest dùng database engine phù hợp với semantics cần kiểm?
- [ ] PostgreSQL-specific behavior được test trên PostgreSQL khi cần?
- [ ] Test phân biệt persist, flush, commit và fresh read?
- [ ] @RestClientTest kiểm đúng loại client/transport của ứng dụng?
- [ ] JSON serialization slice load đúng ObjectMapper modules/config?
- [ ] @SpringBootTest(MOCK) không bị gọi nhầm là socket/network test?
- [ ] RANDOM_PORT dùng khi cần embedded server/socket boundary?
- [ ] Full context không mock dependency quan trọng mà test tuyên bố kiểm?
- [ ] Test ghi rõ dependency real, mock, stub và in-memory?
- [ ] Expected values độc lập với production calculation?
- [ ] HTTP response được đối chiếu với committed DB state khi behavior yêu cầu?
- [ ] Security/tenant tests xác minh identity/claims đúng theo contract?
- [ ] @Transactional test không bị dùng nhầm để rollback server/listener transaction?
- [ ] Outbox intent khác Kafka publish và consumer completion?
- [ ] Provider request journal khác business ledger/effect?
- [ ] Async tests chờ terminal state theo deadline?
- [ ] Testcontainers lifecycle khớp Spring context cache?
- [ ] Fixture đã commit nếu server thread cần đọc?
- [ ] Cleanup theo test/operation ID, không xóa state của tests khác?
- [ ] Tests chạy song song không chia sẻ mutable state ngoài kiểm soát?
- [ ] Required CI task discover và thực thi test, không bị skip/disabled?
- [ ] Replacement test giữ cùng failure mode/boundary/oracle trước khi xóa test cũ?
- [ ] Reports nêu rõ behavior đã và chưa được chứng minh?
- [ ] Không tuyên bố staging/provider production behavior từ embedded server/WireMock?

## 39. Câu hỏi tự kiểm tra

**1. @WebMvcTest chủ yếu kiểm tra điều gì?** MVC pipeline như routing, binding, validation, serialization, controller advice và security components được đưa vào slice.

**2. @WebMvcTest với mocked service chứng minh service business rule không?** Không. Nó kiểm controller boundary và interaction với test double.

**3. @DataJpaTest có thể dùng PostgreSQL thật không?** Có, có thể tích hợp PostgreSQL Testcontainers; slice vẫn giới hạn vào persistence layer.

**4. Vì sao @DataJpaTest thường rollback cuối test?** Nó chạy test-managed transaction để cô lập database changes; điều này tiện cho repository tests nhưng không tự chứng minh commit production workflow.

**5. flush() có phải commit không?** Không. SQL được gửi trong transaction hiện tại, vẫn có thể rollback.

**6. @SpringBootTest(MOCK) và RANDOM_PORT khác gì?** Cả hai có full context; MOCK dùng mock web environment/client như MockMvc, RANDOM_PORT mở embedded server trên port ngẫu nhiên.

**7. Full application context có nghĩa Kafka và payment provider đều thật không?** Không. Dependency có thể mock/stub/disable; cần ghi rõ boundary.

**8. @RestClientTest thường giúp kiểm gì?** Request construction, headers, converters và response/error mapping của HTTP client trong scope được hỗ trợ.

**9. @JsonTest thay được @WebMvcTest không?** Không hoàn toàn; JSON slice kiểm serializer, MVC slice kiểm cả route/binding/error mapping.

**10. Khi nào cần RANDOM_PORT?** Khi cần chứng minh embedded server/socket/HTTP request path hoặc server transaction boundary.

**11. Một HTTP 201 có chứng minh order đã commit không?** Chưa. Cần fresh readback từ source of truth theo order ID sau request transaction.

**12. Một outbox row có chứng minh Kafka consumer đã xử lý không?** Không. Cần broker/consumer/inbox/projection evidence theo scope.

**13. WireMock verify một request có chứng minh payment đã authorize không?** Không. Nó chứng minh fake HTTP server nhận request; business outcome cần ledger/stateful fake hoặc sandbox.

**14. Vì sao @Transactional trên test không rollback dữ liệu từ HTTP RANDOM_PORT?** Server xử lý trên thread/transaction khác.

**15. Có cần chạy mọi validation input bằng full integration test không?** Không. Dùng slice/parameterized tests cho equivalence classes, giữ full IT cho side-effect/risk boundary quan trọng.

**16. Khi nào @DataJpaTest có thể mạnh hơn một @SpringBootTest?** Khi nó dùng PostgreSQL thật và assertion chính xác cho SQL/constraints trong khi full test dùng H2/mock hoặc assertion yếu.

**17. Full context + MockMvc có thể kiểm bean wiring không?** Có, nhưng không kiểm actual TCP server connector như RANDOM_PORT.

**18. Một test slice có thể thay full integration test khi nào?** Khi requirement chỉ nằm trong boundary slice và không phụ thuộc behavior bị loại khỏi context.

**19. Vì sao phải ghi mock/stub boundaries?** Để người đọc biết kết luận nào được chứng minh và dependency nào chưa được kiểm.

**20. Câu hỏi quan trọng nhất khi chọn test level là gì?** **Regression nào cần bắt, boundary nào tạo bằng chứng đủ mạnh, và test đang dùng dependency thật hay test double ở mỗi boundary?**

**Kết luận:** Test slice và full integration test bổ trợ nhau vì chúng trả lời những câu hỏi khác nhau. Slice tests cho feedback nhanh và tập trung vào MVC, JSON, persistence hoặc HTTP client; full application-context tests kiểm wiring rộng hơn; RANDOM_PORT thêm embedded server/socket boundary; deployed E2E mới kiểm topology đã triển khai. Không đo độ mạnh bằng annotation hay số lượng beans: hãy mô tả behavior, failure mode, oracle và từng dependency thật/mock. Với JUnit, Spring TestContext, PostgreSQL/Kafka Testcontainers, fixture và transaction được quản lý đúng, một bộ test nhiều tầng có thể giữ bằng chứng ở đúng ranh giới, chạy ổn định trong CI và tránh cả việc thiếu integration coverage lẫn việc lặp full context không cần thiết.
