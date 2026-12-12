# Dependency được thay thế trong slice và phần chưa được kiểm chứng

> **Chương:** Spring Boot và test slice  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`  
> **Phạm vi:** Thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài; thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu nhằm tạo bộ test ổn định trong CI.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **test slice** cắt Spring application context tại đâu và vì sao một test slice chạy xanh không đồng nghĩa toàn hệ thống đã tích hợp đúng.
2. Nhận biết các bean, adapter, HTTP server, datasource và external dependencies **thật**, **bị loại khỏi context**, **được framework tự thay thế** hoặc **được test cung cấp bằng mock/stub**.
3. Thiết kế test có `@WebMvcTest`, `@DataJpaTest`, `@JsonTest`, `@RestClientTest` và phân biệt bằng chứng mà từng loại có thể cung cấp.
4. Dùng `@MockitoBean` trong các phiên bản Spring Framework hỗ trợ (hoặc `@MockBean` trong các dự án Spring Boot cũ) mà không nhầm mock interaction với persistence/transaction thực.
5. Biết khi nào phải mở rộng lên `@SpringBootTest` kết hợp `MockMvc`, `RANDOM_PORT`, Testcontainers, HTTP stub hoặc Kafka để kiểm tra đường thực thi thật.
6. Lập **ma trận phần đã kiểm chứng – phần còn rủi ro** và chọn integration tests bù đắp một cách có chủ đích.
7. Chẩn đoán test xanh giả do thiếu filter, context bị thay đổi, H2 thay PostgreSQL, transaction rollback giả định sai hoặc messaging không được kích hoạt.

## 1. Test slice là một cách chọn ranh giới kiểm chứng

Spring Boot có nhiều annotation kiểm thử dạng **slice**. Thay vì khởi động toàn bộ ứng dụng, chúng chỉ cấu hình một **phần ngữ cảnh** thích hợp với lớp đang kiểm tra: MVC controller, JPA persistence, JSON serialization hoặc HTTP client adapter.

Lợi ích là thời gian khởi động thấp, ít dependency khó kiểm soát và failure message tập trung. Đổi lại, các thành phần **ngoài slice không xuất hiện hoặc chỉ xuất hiện qua test double**, nên kết quả PASS phải được diễn giải đúng phạm vi.

Ví dụ một luồng tạo đơn:

```mermaid
flowchart LR
    HTTP["HTTP client"] --> MVC["Spring MVC controller"]
    MVC --> SVC["OrderService"]
    SVC --> INV["Inventory HTTP client"]
    SVC --> REPO["OrderRepository"]
    REPO --> DB[("PostgreSQL")]
    SVC --> OUT["Outbox publisher"]
    OUT --> K[("Kafka")]
```

Một `@WebMvcTest(OrderController.class)` có thể xác minh đường:

```text
MockMvc → Spring MVC mapping / converters / validation / controller
                                               |
                                        OrderService mock
```

Nhưng **không** tự xác minh đường:

```text
OrderService thật → JPA transaction → PostgreSQL → outbox → Kafka
```

Do đó, nên mô tả bằng câu **“đã xác minh request mapping, validation, HTTP response khi service trả X”**, không viết **“đã xác minh đặt hàng được lưu và event phát thành công”** khi chỉ mock service.

### Slice, integration test và end-to-end test không có ranh giới cố định tuyệt đối

Một slice test vẫn có thể là **integration test trong phạm vi hẹp**: nó tích hợp Spring MVC routing, argument resolvers, exception handling, JSON converters và controller thật. Một `@DataJpaTest` dùng PostgreSQL Testcontainers tích hợp JPA mapping, repository, transaction manager và DB thật. Nhưng việc **có dùng Spring context** hoặc **có dùng Testcontainers** không tự chứng minh toàn bộ đường API → DB → messaging.

Điều quyết định tên gọi hữu ích nhất là **ranh giới nào thực sự được chạy và oracle quan sát cái gì**.

## 2. Bốn trạng thái dependency cần phân loại rõ

“Dependency được thay thế” có nhiều ý nghĩa khác nhau:

| Trạng thái | Cơ chế thường gặp | Khi test PASS chứng minh được gì? | Không chứng minh được gì? |
|---|---|---|---|
| **Bean thật được nạp** | Controller, Jackson, JPA repository, transaction manager | Tương tác giữa các bean thật trong phạm vi đó | Bean ngoài context vẫn hoạt động đúng |
| **Bean không được nạp** | Slice loại service, scheduler, Kafka listener hoặc auto-configuration không thuộc phạm vi | Phần được nạp hoạt động không cần bean ngoài | Bean bị loại không lỗi cấu hình/runtime |
| **Bean được test thay bằng mock** | `@MockitoBean`/`@MockBean` | Caller gửi đúng tham số, phản ứng đúng theo **hành vi mock đã lập trình** | Implementation của bean thật, SQL, HTTP provider, side effect |
| **Hạ tầng được thay ngầm hoặc qua test config** | Embedded datasource trong `@DataJpaTest`, fake clock, in-memory broker | Hành vi trên dependency **đang được dùng trong test** | Tương thích hoàn toàn với dependency production |
| **Stub giao thức độc lập** | WireMock, MockRestServiceServer, contract server | Client tạo request/đọc response đúng với stub | Provider ngoài thật có hành vi y hệt stub |

**Không phải mọi test slice tự động sinh mock cho toàn bộ bean thiếu.** Ví dụ `@WebMvcTest` thường không tải `@Service` nghiệp vụ; nếu controller cần constructor-inject service, test phải cung cấp bean/mock phù hợp hoặc context có thể khởi tạo thất bại.

**Không phải mọi test slice tự động thay database.** `@DataJpaTest` thường có cơ chế auto-configure test datasource theo cấu hình và dependency hiện có; khi dùng PostgreSQL Testcontainers, cần bảo đảm không có embedded database tự động thay thế datasource đã khai báo.

### Sơ đồ đọc bằng chứng

```mermaid
flowchart TD
    T["Test chạy xanh"] --> B{"Ranh giới đang kiểm tra?"}
    B -->|"Web MVC slice"| W["Route, validation, converter, controller"]
    B -->|"JPA slice + PG thật"| J["Mapping, query, constraint, DB transaction"]
    B -->|"JSON slice"| JS["Serialization/deserialization theo cấu hình"]
    B -->|"Rest client slice"| RC["Request builder / client mapping tới stub"]
    B -->|"Full context HTTP + DB"| F["Request đi qua API/service/DB thật"]
    W --> R["Các adapter/mock ngoài slice còn rủi ro"]
    J --> R
    JS --> R
    RC --> R
    F --> P["Messaging/provider ngoài vẫn cần xác định thật hay double"]
```

## 3. Ma trận các Spring Boot test slice thường gặp

| Annotation / cách chạy | Phần được tập trung cấu hình | Dependency thường bị loại hoặc thay | Bằng chứng cốt lõi | Bằng chứng còn thiếu |
|---|---|---|---|---|
| `@WebMvcTest` | MVC controllers, web MVC infrastructure, serializer, validation, filters được đưa vào context | Service/repository thường không được scan; service có thể được mock | Routing, status, validation, headers, response JSON, exception mapping | Service algorithm, transaction, DB/HTTP/Kafka thực |
| `@WebFluxTest` | WebFlux controllers/functional web layer theo cấu hình | Downstream service/repository có thể được mock | Reactive route, body, validation/error mapping | Broker/DB thực, network server nếu client chỉ bind vào context |
| `@DataJpaTest` | Entity, Spring Data JPA repositories, JPA/transaction infrastructure | MVC/controller/service không thuộc scope; DB có thể được thay bằng embedded | Entity mapping, repository query, constraint trên DB được chọn | HTTP mapping, service orchestration, Kafka; DB production nếu đang dùng H2 |
| `@JdbcTest` | JDBC infrastructure/JdbcTemplate | Các layer không thuộc JDBC slice; DB test có thể embedded | SQL/JDBC conversion và thao tác DB | ORM mapping, API, messaging |
| `@JsonTest` | JSON mapper và serialization infrastructure | Controller/service/DB không cần nạp | JSON shape, (de)serialization, custom serializer/module | HTTP status, controller advice, DB |
| `@RestClientTest` | HTTP client bean/JSON/mocking REST server theo phiên bản và config | Remote provider được thay bằng mock HTTP server; app server/DB thường không nạp | Client request headers/body/URL, response handling | Network thật, TLS/DNS, provider business semantics |
| `@SpringBootTest` + `@AutoConfigureMockMvc` | Ứng dụng rộng hơn, HTTP qua MockMvc in-process | Có thể vẫn thay bean bằng mock; không mở cổng thật ở web environment MOCK | Controller → service → repository **nếu đều là bean thật** | TCP/server binding, dependency nào vẫn bị mock |
| `@SpringBootTest(RANDOM_PORT)` | Context đầy đủ hơn, embedded web server cổng động | Vẫn có thể mock bean, dùng H2 hoặc stub ngoài | HTTP qua socket, các bean thật đang được nối | Bất kỳ phần nào còn bị mock, stub, disabled hoặc excluded |

Annotation **không phải hợp đồng đầy đủ về bean được load**: auto-configuration, explicit imports, test security config, filter definitions và cấu hình theo phiên bản Spring Boot có thể thay đổi. Khi nghi ngờ, kiểm tra application context thực tế và sự có mặt của các bean chịu trách nhiệm tại ranh giới đang kiểm thử.

### Chọn slice theo câu hỏi kiểm thử

| Câu hỏi | Điểm bắt đầu phù hợp |
|---|---|
| “POST /orders thiếu quantity trả lỗi JSON 400 đúng contract?” | `@WebMvcTest`, có validation và controller advice phù hợp |
| “Custom Jackson serializer đổi field thành snake_case đúng không?” | `@JsonTest` |
| “Repository query tìm order theo status và date hoạt động trên PostgreSQL?” | `@DataJpaTest` + Testcontainers PostgreSQL |
| “Inventory client gửi đúng header Authorization và xử lý HTTP 503?” | `@RestClientTest` + mock HTTP server hoặc HTTP stub tùy scope |
| “POST /orders thực sự ghi order/outbox trong một transaction?” | `@SpringBootTest` + PostgreSQL thật + request entry point |
| “Request tạo đơn dẫn tới consumer Kafka cập nhật projection?” | Integration test có Kafka broker, producer/consumer thật và kiểm tra eventual result |

## 4. `@WebMvcTest`: controller thật, service mock

Giả sử một controller nhận JSON tạo đơn, gọi `OrderService` rồi trả HTTP `201 Created`. Test tập trung vào mapping, validation và JSON response, nên cung cấp `OrderService` mock.

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import java.util.UUID;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@WebMvcTest(OrderController.class)
class OrderControllerWebSliceTest {

    @Autowired MockMvc mvc;
    @Autowired ObjectMapper mapper;
    @MockitoBean OrderService orderService;

    @Test
    void postValidOrderReturns201AndJsonId() throws Exception {
        UUID id = UUID.randomUUID();
        when(orderService.create(any(CreateOrderRequest.class)))
            .thenReturn(new CreateOrderResult(id));

        mvc.perform(post("/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"requestId":"req-001","sku":"BOOK-001","quantity":2}
                    """))
            .andExpect(status().isCreated())
            .andExpect(content().contentTypeCompatibleWith(
                MediaType.APPLICATION_JSON))
            .andExpect(jsonPath("$.orderId").value(id.toString()));

        verify(orderService).create(any(CreateOrderRequest.class));
    }
}
```

**Điều kiện ví dụ:** ứng dụng giả định có `OrderController`, `OrderService`, `CreateOrderRequest`, `CreateOrderResult` và mapping contract đúng như đoạn test. Đoạn mã dùng `@MockitoBean` của **Spring Framework 6.2+** (thường đi cùng Spring Boot 3.4+); với các dự án Spring Boot cũ hơn có thể cần `org.springframework.boot.test.mock.mockito.MockBean`. Không dùng lẫn import theo phiên bản một cách tùy tiện. Để build, cần JUnit Jupiter, Spring Boot Test, Mockito, Jackson và MockMvc đúng dependency.

Nếu security yêu cầu authentication hoặc CSRF, request tạo đơn có thể trả `401`/`403` thay vì `201`. Test phải cấu hình principal/CSRF **đúng hợp đồng** hoặc tạo một test riêng xác minh bảo mật. Không mặc định vô hiệu hóa filters chỉ để happy path xanh.

### Test này kiểm chứng được

- `/orders` map tới controller method mong muốn.
- Body JSON được parse thành request và truyền đến service mock.
- Controller chuyển kết quả mock thành status, header/content-type và JSON response đúng như kỳ vọng.
- Một phần MVC converters, validation, exception handler và security **thực sự có trong slice** được thực thi.

### Test này không kiểm chứng được

- `OrderService.create(...)` có kiểm tra tồn kho, idempotency hoặc transaction chính xác.
- JPA query và constraint có khớp PostgreSQL thật.
- Order/outbox có được commit nguyên tử.
- HTTP client adapter gọi Inventory API thật hoặc stub qua socket.
- Kafka event được serialize, publish, consume hoặc retry đúng.

Lệnh `verify(orderService).create(any())` chỉ chứng minh lời gọi **tới mock**, không chứng minh dữ liệu được lưu. Nếu cần kiểm tra mapping tham số chính xác, dùng `ArgumentCaptor` hoặc `argThat` có predicate rõ; tránh `any()` cho cả nội dung request khi chính việc chuyển field mới là điều muốn kiểm chứng.

## 5. Validation, security và advice trong web slice

Một web slice tốt không chỉ là test `201` cho happy path. Nó cần thể hiện đủ những lớp web mà bạn muốn đưa vào ranh giới.

### Kiểm thử lỗi đầu vào

Giả sử DTO có validation `quantity >= 1`:

```java
@Test
void negativeQuantityIsRejectedBeforeCallingService() throws Exception {
    mvc.perform(post("/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {"requestId":"req-invalid","sku":"BOOK-001","quantity":-1}
                """))
        .andExpect(status().isBadRequest());

    verifyNoInteractions(orderService);
}
```

**Chỉ đúng khi validation được kích hoạt** (ví dụ controller dùng `@Valid` và DTO có constraint tương ứng). Nếu test thất bại vì validation không chạy, không nên sửa bằng cách lập trình service mock ném exception: như thế test không còn chứng minh controller đã từ chối request trước service.

### Controller advice

Nếu ứng dụng có `@RestControllerAdvice` map `OrderNotFoundException` thành JSON `404`, hãy bảo đảm advice đó **nằm trong context test** (ví dụ được component filter chọn hoặc `@Import` phù hợp), sau đó test nội dung error contract. Không giả định tất cả advice/cross-cutting aspects của production đều hiện diện trong mỗi `@WebMvcTest`.

### Security filter chain

`MockMvc` có thể đi qua Spring Security filter chain khi security được cấu hình trong slice. Cách chạy `@AutoConfigureMockMvc(addFilters = false)` hoặc tắt security auto-configuration cho test có thể hợp lý trong một phép kiểm tra rất hẹp, nhưng **không thể dùng kết quả này làm bằng chứng authorization/CSRF đã đúng**.

Nếu logic JWT filter, request-id filter hoặc tenant routing filter bị exclude, rủi ro tương ứng còn nguyên. Tách riêng một web-security test hoặc mở rộng context khi cần kiểm tra filter và controller phối hợp.

## 6. Mock, stub, fake và adapter thật: thay đúng thứ cần thay

| Cách thay | Ví dụ | Thích hợp khi | Rủi ro nếu diễn giải quá mức |
|---|---|---|---|
| **Mockito mock** | `@MockitoBean OrderService` | Muốn kiểm tra caller và response mapping độc lập logic service | Test chỉ chạy kịch bản do `when(...).thenReturn(...)` dựng |
| **Mockito spy** | `@MockitoSpyBean` trên bean theo cơ chế hỗ trợ | Cần quan sát một bean thật có thay đổi một phần | Partial stub có thể che hành vi và khiến setup khó hiểu |
| **Fake in-memory** | Repository bằng `Map` | Bài test thuật toán/domain độc lập DB | Không có SQL constraint, isolation, transaction |
| **HTTP stub** | WireMock Inventory | Muốn client gửi HTTP thật nhưng kiểm soát provider response | Chưa chứng minh provider ngoài triển khai đúng contract |
| **Mock HTTP client test support** | `MockRestServiceServer` | Chọn response và kiểm tra request của HTTP client trong JVM | Không kiểm tra TCP/TLS/DNS thật |
| **Testcontainers real dependency** | PostgreSQL/Kafka/Redis containers | Muốn chạy protocol, SQL, transaction hoặc broker semantics thật | Không tự kiểm tra hệ thống ngoài container hoặc contract end-to-end |
| **Live sandbox** | Provider staging theo tài khoản thử nghiệm | Kiểm tra hợp đồng với provider thật | Chập chờn do môi trường, quota, dữ liệu và side effects |

**Quy tắc:** test double nên xuất hiện ở ranh giới **ngoài điều đang muốn chứng minh**. Nếu bạn đang kiểm tra JPA transaction, **đừng mock repository**. Nếu kiểm tra JSON mapping của controller, mock service có thể hoàn toàn hợp lý.

Tuy nhiên **mock càng đúng với kỳ vọng đang được hard-code, test càng dễ xanh**. Cần bổ sung phép kiểm chứng tương thích giữa mock/stub assumption và implementation thật (contract tests, integration tests hoặc kiểm tra provider) theo rủi ro của hệ thống.

## 7. `@JsonTest`: kiểm chứng schema JSON, không phải HTTP

JSON slice hữu ích khi contract có trường tên khác Java property, định dạng ngày giờ, enum, polymorphic type, custom module hoặc quy tắc bỏ field null.

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.json.JsonTest;
import org.springframework.boot.test.json.JacksonTester;

import static org.assertj.core.api.Assertions.assertThat;

@JsonTest
class OrderCreatedJsonTest {
    @Autowired JacksonTester<OrderCreatedEvent> json;

    @Test
    void writesOrderIdAndSchemaVersion() throws Exception {
        OrderCreatedEvent event = new OrderCreatedEvent(
            "event-001", "order-001", 2);

        assertThat(json.write(event))
            .extractingJsonPathStringValue("$.orderId")
            .isEqualTo("order-001");
        assertThat(json.write(event))
            .extractingJsonPathNumberValue("$.schemaVersion")
            .isEqualTo(2);
    }
}
```

**Điều kiện ví dụ:** `OrderCreatedEvent` là DTO giả định có schema và serializer phù hợp; test dùng `JacksonTester` từ Spring Boot test utilities và Jackson. Có thể thêm `assertThat(json.write(event)).isEqualToJson("...")` khi muốn so khớp payload wire contract cụ thể.

### Đã kiểm chứng

Serialization/deserialization thông qua JSON mapper được cấu hình trong slice, bao gồm các module được nạp. Nếu đối tượng có field `schemaVersion`, có thể kiểm tra hình dạng và giá trị JSON.

### Chưa được kiểm chứng

- Controller hoặc Kafka producer **thực sự dùng đúng mapper/module** dưới full context.
- HTTP status, Content-Type, header, exception handling.
- Schema registry, broker serialization, Kafka headers, consumer deserialization và compatibility với phiên bản cũ.
- DB transaction và side effects.

Khi test event compatibility, giữ các payload v1/v2 độc lập. Một `@JsonTest` roundtrip Java object v2 → JSON → Java object v2 không tự chứng minh consumer chấp nhận **raw v1 payload**.

## 8. `@DataJpaTest`: repository thật nhưng database nào?

`@DataJpaTest` chọn JPA entities, Spring Data repositories, JPA/Hibernate và transaction infrastructure, không tải toàn bộ controller/service như một `@SpringBootTest` thông thường. Một số dự án có embedded DB trên test classpath; test data source auto-configuration có thể **thay thế DataSource bằng H2/HSQL/Derby** theo quy tắc cấu hình.

Nếu production dùng PostgreSQL, việc một JPA test chạy xanh trên H2 **không đảm bảo**:

- Kiểu dữ liệu `jsonb`, `uuid`, array hoặc enum mapping tương thích.
- SQL native query, dialect, `ON CONFLICT`, `RETURNING`, CTE và functions chạy đúng.
- Unique constraint, index, foreign key, check constraint giống production.
- Isolation, locking và rollback semantics phản ánh PostgreSQL.
- Flyway/Liquibase migration và schema thực sự chạy được trên DB đích.

### Chọn database thật bằng Testcontainers

Ví dụ này dùng PostgreSQL container và cấu hình test không cho embedded DB thay thế datasource.

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.jdbc.AutoConfigureTestDatabase;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;

@DataJpaTest
@Testcontainers
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE)
class OrderRepositoryPostgresSliceIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_it")
            .withUsername("it")
            .withPassword("it");

    @DynamicPropertySource
    static void registerDb(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired OrderRepository repository;

    @Test
    void savesAndFindsOrderThroughJpa() {
        String requestId = "it-" + UUID.randomUUID();
        OrderEntity entity = OrderEntity.newOrder(
            requestId, "BOOK-001", 2);

        repository.saveAndFlush(entity);

        OrderEntity loaded = repository.findByRequestId(requestId)
            .orElseThrow();
        assertThat(loaded.getQuantity()).isEqualTo(2);
        assertThat(loaded.getRequestId()).isEqualTo(requestId);
    }
}
```

**Điều kiện:** `OrderEntity` và `OrderRepository` là mã giả định của dự án; repository phải có method `findByRequestId`, schema/migration/sequence tương ứng phải được nạp trong JPA slice. Cần JUnit, Spring Data JPA, PostgreSQL JDBC, Testcontainers và AssertJ. Spring Boot chỉ tự chạy migrations theo cấu hình auto-configuration thực tế được chọn; hãy xác minh migration đã chạy thay vì đoán.

### Bằng chứng mà test này có

- Repository thật thao tác qua JPA/Hibernate.
- `saveAndFlush` ép các SQL đang chờ trong persistence context xuống DB; test đọc lại thông qua repository.
- PostgreSQL container đảm bảo SQL/dialect/constraint đúng với engine được chọn.
- Test không phải mock repository hoặc fake collection.

### Những gì chưa được chứng minh

- Controller chuyển JSON request thành domain object đúng.
- `OrderService` gọi repository, kiểm tra business rules, dùng isolation/propagation đúng.
- Giao dịch HTTP từ server thread được commit và nhìn thấy sau request.
- Kafka producer/consumer hoặc HTTP adapter đến Inventory thật.

**Quan trọng về transaction:** `@DataJpaTest` thường chạy từng test trong một test-managed transaction và **rollback sau test**. Vì vậy `saveAndFlush()` không đồng nghĩa `commit()`; một test slice có thể xác minh SQL phát sinh và ràng buộc được kiểm tra ở flush, nhưng chưa chắc đã kiểm tra được tác dụng tại **commit boundary**. Một số constraint có thể được kiểm tra deferred tới commit; muốn thử commit cần thiết kế transaction explicit hoặc kiểm thử integration thích hợp.

### Spring Boot `@ServiceConnection` có phải thay thế mặc định không?

Ở các phiên bản Spring Boot hỗ trợ Testcontainers integration (ví dụ Boot 3.1+), `@ServiceConnection` có thể cung cấp connection details từ container mà không cần khai báo thủ công `@DynamicPropertySource`. Nhưng nó **không biến JPA slice thành full application test**, cũng không bảo đảm replacement của test database luôn đúng nếu đang có cấu hình khác. Khi dùng, hãy kiểm tra dependency module và version Boot cụ thể, cùng lifecycle của container. Cách `@DynamicPropertySource` ở trên minh họa rõ nơi cấu hình URL, nên dễ nhìn thấy cổng động của PostgreSQL.

## 9. `@RestClientTest`: HTTP client thật tới server giả lập

`@RestClientTest` hướng vào tầng client adapter. Nếu ứng dụng dùng `RestTemplate` hoặc `RestClient` theo cách framework hỗ trợ, Spring Boot có thể cấu hình `MockRestServiceServer` để **chặn request của client và trả response lập trình sẵn trong JVM**.

Ví dụ client Inventory giả định gọi `GET /api/inventory/{sku}` trên provider:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.client.RestClientTest;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.*;

@RestClientTest(InventoryClient.class)
class InventoryClientSliceTest {

    @Autowired InventoryClient client;
    @Autowired MockRestServiceServer server;

    @Test
    void parsesInventoryAvailability() {
        server.expect(requestTo(
                "https://inventory.example.test/api/inventory/BOOK-001"))
            .andExpect(method(HttpMethod.GET))
            .andRespond(withSuccess(
                "{\"available\":true}", MediaType.APPLICATION_JSON));

        boolean available = client.isAvailable("BOOK-001");
        assertThat(available).isTrue();
        server.verify();
    }
}
```

**Điều kiện của ví dụ:** `InventoryClient` phải là bean được test slice tạo, dùng HTTP client phù hợp với `MockRestServiceServer`, và có base URL cùng API như đã giả định. Nếu client được tạo bằng factory riêng không đi qua builder/config được auto-configuration instrument, mock server có thể **không chặn request**. Kiểm tra dependency và HTTP client API của phiên bản Spring Boot dự án.

### Đã kiểm chứng

Adapter lập đúng method/URL theo cấu hình, giải mã JSON đúng và trả kết quả mong đợi khi dependency trả `200`. Có thể thêm test xử lý `404`, `429`, `503`, malformed JSON, headers và mapping exception.

### Chưa kiểm chứng

- DNS/network, TLS handshake, proxy và HTTP server thật.
- Inventory provider có thực sự cung cấp đúng response/contract không.
- `OrderService` có gọi adapter ở đúng thời điểm trong transaction không.
- Retry, timeout, circuit breaker và idempotency ngoài những phần **đã được kích hoạt và quan sát** trong slice.

Khi muốn kiểm thử HTTP request đi qua socket thật nhưng vẫn kiểm soát provider response, dùng WireMock hoặc stub HTTP thực sự lắng nghe ở **dynamic port**, rồi cấu hình client tới endpoint đó. Cách này mở rộng boundary đến network stack, nhưng **provider thực** vẫn chưa được kiểm chứng.

## 10. `@WebFluxTest`, `@JdbcTest` và slice tùy biến

### Reactive web slice

`@WebFluxTest` tập trung vào WebFlux controller và reactive web infrastructure. `WebTestClient` có thể bind tới application context **mà không đi qua network socket thật**. Vì vậy:

- Có thể test routing, validation, response bodies, reactive error mapping trong web layer.
- Một `Mono`/`Flux` do service mock trả về không chứng minh DB reactive driver, Redis, Kafka, transaction hoặc backpressure thật.
- Muốn kiểm tra request qua TCP/Netty và downstream real dependencies, dùng cấu hình Spring Boot tích hợp tương ứng (chẳng hạn `RANDOM_PORT` và runtime thực) với những adapter không bị mock.
- Khi test timeout/cancellation/backpressure, phải thực sự đặt dữ liệu và scheduler vào điều kiện cần kiểm tra; một `StepVerifier` trên `Flux.just(...)` quá đơn giản không chứng minh network flow.

### JDBC slice

`@JdbcTest` thường phù hợp để kiểm tra `JdbcTemplate`, SQL và một số mapping JDBC. Nó không chứng minh JPA entity mappings hay controller/service orchestration. Như với JPA, cần xác định DB được sử dụng là embedded hay PostgreSQL thật; muốn đánh giá SQL đặc thù PostgreSQL hoặc transaction semantics, nên dùng Testcontainers PostgreSQL.

### Slice tự tạo bằng `@Import` có nguy cơ làm boundary rộng hơn

Nếu `@WebMvcTest` thất bại do thiếu service, một phản ứng dễ gặp là `@Import` toàn bộ service/repository configuration để “context chạy được”. Nhưng khi service kéo theo datasource, Kafka producer, scheduling và HTTP client, test có thể trở thành **context gần như đầy đủ nhưng với lifecycle lộn xộn**.

Đó không hẳn là sai nếu có chủ đích, song phải đổi mô tả boundary và quản lý hạ tầng thật. Nếu mục tiêu chỉ là MVC contract, cung cấp mock service hoặc một collaborator có phạm vi phù hợp sẽ rõ ràng hơn.

## 11. Full context không có nghĩa mọi dependency đều thật

`@SpringBootTest` yêu cầu khởi tạo application context rộng hơn slice. Tuy nhiên một full-context test vẫn có thể bị biến thành **test của mock orchestration** nếu thay hết collaborators ở ranh giới quan trọng.

| Cấu hình | Đường thực thi thực tế | Bằng chứng thiếu |
|---|---|---|
| `@SpringBootTest` mặc định, MockMvc nếu auto-configure | Có thể chạy web layer/beans trong JVM nhưng không phải HTTP socket | Cổng mạng/TCP và những bean đang mock |
| `@SpringBootTest(RANDOM_PORT)` + `TestRestTemplate` | HTTP qua server thật, từ client test | DB nếu DataSource là H2/mock; Inventory/Kafka nếu stub |
| `@SpringBootTest(RANDOM_PORT)` + `@MockitoBean OrderService` | HTTP thật tới controller rồi mock service | Logic nghiệp vụ, DB transaction, outbox |
| `@SpringBootTest(RANDOM_PORT)` + PostgreSQL Testcontainers | HTTP, service và DB thật **nếu không mock chúng** | Provider ngoài, broker/consumer nếu không tham gia |
| HTTP + PostgreSQL + Kafka Testcontainers | Có thể kiểm tra API → DB → producer → broker → consumer | Live provider ngoài và các thành phần bị thay, timeout/traffic production |

### Test dùng MockMvc trong full context

```java
@SpringBootTest
@AutoConfigureMockMvc
class OrderApiFullContextMockMvcIT {
    @Autowired MockMvc mvc;

    @Test
    void orderApiUsesRealService() throws Exception {
        mvc.perform(post("/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"requestId":"it-example","sku":"BOOK-001","quantity":2}
                    """))
            .andExpect(status().isCreated());
    }
}
```

Ví dụ cần các imports tương ứng và fixture/DB/Inventory phù hợp. Dù context đầy đủ và service có thể thật, `MockMvc` không phải HTTP request qua socket. Hơn nữa, một assertion `201` đơn lẻ chưa đủ chứng minh order/outbox đã được ghi đúng; muốn kiểm chứng persistence cần query DB theo request ID.

### Test qua socket và DB thật

```mermaid
flowchart LR
  TEST["JUnit TestRestTemplate"] -->|"HTTP tới RANDOM_PORT"| API["Spring Boot HTTP server"]
  API --> SERVICE["OrderService thật"]
  SERVICE --> REPO["OrderRepository thật"]
  REPO --> DB[("PostgreSQL Testcontainers")]
  SERVICE --> OUT[("Outbox table")]
  SERVICE -.->|"có thể stub"| INV["Inventory provider"]
```

Ở cấu hình này, **Inventory được stub vẫn là một ranh giới chưa kiểm chứng với provider thật**, nhưng phần API → DB có thể kiểm chứng bằng hành vi và SQL cuối cùng. Việc nêu rõ một dependency stub không hạ giá trị test; nó khiến kết luận chính xác và giúp chọn bài bù đắp tiếp theo.

## 12. Ví dụ integration test bù đắp web slice bằng HTTP + PostgreSQL

Giả sử `OrderControllerWebSliceTest` đã kiểm tra HTTP response mapping với `OrderService` mock. Để chứng minh đường ghi dữ liệu thật, bổ sung một test sử dụng PostgreSQL Testcontainers.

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
class OrderApiPostgresIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_it")
            .withUsername("it")
            .withPassword("it");

    @DynamicPropertySource
    static void registerDb(DynamicPropertyRegistry properties) {
        properties.add("spring.datasource.url", postgres::getJdbcUrl);
        properties.add("spring.datasource.username", postgres::getUsername);
        properties.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired TestRestTemplate client;
    @Autowired JdbcTemplate jdbc;

    @Test
    void postOrderCommitsOrderAndOutbox() {
        String requestId = "it-" + UUID.randomUUID();
        var request = Map.of(
            "requestId", requestId,
            "sku", "BOOK-001",
            "quantity", 2
        );

        ResponseEntity<JsonNode> response =
            client.postForEntity("/orders", request, JsonNode.class);

        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.CREATED);
        assertThat(response.getBody()).isNotNull();

        UUID orderId = UUID.fromString(
            response.getBody().path("orderId").asText());

        Long orderCount = jdbc.queryForObject(
            "SELECT COUNT(*) FROM orders " +
            "WHERE id = ? AND request_id = ?",
            Long.class, orderId, requestId);
        Long outboxCount = jdbc.queryForObject(
            "SELECT COUNT(*) FROM outbox_events " +
            "WHERE aggregate_id = ? AND event_type = ?",
            Long.class, orderId, "OrderCreated");

        assertThat(orderCount).isEqualTo(1L);
        assertThat(outboxCount).isEqualTo(1L);
    }
}
```

**Giả định rõ ràng:** dự án phải có `POST /orders`, JSON request/response như ví dụ, migrations tạo bảng `orders` và `outbox_events`, service/repository thật, SKU fixture hợp lệ và Inventory dependency được cấu hình phù hợp. Test này chưa được chạy hoặc compile trong repository cụ thể; nó minh họa kiến trúc và oracle. Cần các dependency JUnit 5, Spring Boot Test/JDBC, AssertJ và PostgreSQL Testcontainers.

### Sự khác nhau về bằng chứng

| Test | Controller | Service | Repository | PostgreSQL | HTTP socket | Kafka |
|---|---|---|---|---|---|---|
| `OrderControllerWebSliceTest` | Thật | **Mock** | Vắng | Vắng | Không | Vắng |
| `OrderRepositoryPostgresSliceIT` | Vắng | Vắng | Thật | Thật | Không | Vắng |
| `OrderApiPostgresIT` | Thật | Thật nếu không mock | Thật | Thật | Có | Chưa được khẳng định |

Từng bài test có giá trị riêng. Chạy xanh **hai slice tách biệt** không chứng minh controller đã gọi đúng service/repository production hay đúng transaction boundary; bài **full-context integration** là lớp bằng chứng nối hai ranh giới đó.

### Bổ sung failure path nếu kiểm tra atomicity

Test happy path có **một order + một outbox** chỉ chứng minh hai row cùng tồn tại sau request thành công. Để kiểm chứng **rollback**, tạo lỗi bên trong cùng DB transaction khi ghi outbox (ví dụ constraint violation có kiểm soát), rồi assert **không có order hoặc outbox nào đã commit** cho request ID đó. Không tạo lỗi Kafka publish **sau commit** rồi cho rằng nó có thể rollback row đã commit trong DB.

## 13. Đo phần rủi ro còn lại sau mỗi slice

Trong một feature thực, có thể có nhiều test slice đều PASS nhưng hệ thống vẫn lỗi tại điểm nối giữa chúng. Đó không phải vì slice test “vô ích”, mà vì **mỗi test trả lời một câu hỏi hẹp**.

Giả sử yêu cầu `REQ-ORDER-01`: “Một yêu cầu đặt hàng hợp lệ trả `201`, tạo đúng một order và outbox event; consumer cuối cùng tạo một notification, không lặp khi event được giao lại.”

| Bằng chứng | Test đang có | Điều đã biết | Rủi ro chưa được kiểm chứng |
|---|---|---|---|
| Request JSON được bind đúng | `@WebMvcTest` | Controller nhận field và trả response | Service xử lý/transaction thực |
| Entity mapping và query đúng | `@DataJpaTest` trên PostgreSQL | ORM hoạt động với schema thật | Controller/service orchestration |
| Inventory adapter parse `200`/`503` | `@RestClientTest` | Logic client đối với response giả lập | Provider thật, network, timeout vận hành |
| Outbox event JSON serialize đúng | `@JsonTest` | Jackson mapping của payload | Producer gửi, consumer nhận đúng schema thực tế |
| HTTP → orders/outbox thật | `@SpringBootTest(RANDOM_PORT)` + PostgreSQL | API/service/DB commit trên đường thực tế | Kafka publishing/consumer và provider ngoài |
| Kafka → notification thật | Spring + Kafka Testcontainers + repository | Broker/consumer/deserializer và side effect | HTTP → outbox → Kafka nếu mới test consumer bằng event dựng tay |
| HTTP → outbox → broker → consumer | Integration scenario đầy đủ | Tương tác chuỗi đã quan sát trong môi trường test | Contract provider bên ngoài, load, HA, failure modes chưa tạo |

### Điểm dễ bị bỏ sót: hai bên cùng được test nhưng dây nối chưa được test

Ví dụ:

- Web slice có `@MockitoBean OrderService` và `verify(service).create(any())`.
- JPA slice chứng minh `OrderRepository.saveAndFlush()` hoạt động.

**Khoảng trống:** service implementation có thể gọi sai repository method, thiếu `@Transactional`, bỏ outbox hoặc dùng DTO khác giữa hai lớp. Không test nào ở trên buộc **controller thật gọi service thật rồi ghi DB thật**.

Vì vậy một full-path integration test có thể cần thiết dù cả hai slice đều xanh. Đổi lại, không cần copy toàn bộ bảng validation của web slice thành nhiều full-context tests nếu rủi ro tương ứng đã được xử lý tốt ở web layer.

### Từ test case đến câu phát biểu kiểm chứng được

| Câu khẳng định | Độ chính xác |
|---|---|
| “Web slice PASS nên tính năng đặt hàng hoạt động.” | **Quá rộng**: service, DB và messaging chưa chạy |
| “Web slice PASS khi mock service trả ID, controller trả `201` và JSON ID.” | **Đúng phạm vi** |
| “JPA slice trên PostgreSQL PASS nên API transaction rollback đúng.” | **Không đủ**: API/server transaction chưa chạy |
| “HTTP IT tạo order và outbox; query DB sau request thấy cả hai.” | **Đúng với happy path** |
| “Kafka IT xử lý event v2 đúng, consumer tạo một notification theo event ID.” | **Đúng nếu consumer thật được kích hoạt và side effect được đọc** |
| “Tất cả môi trường production đều không thể lỗi.” | **Không thể suy ra** từ bộ test hữu hạn |

## 14. TestContext caching, override và ngữ cảnh không giống production

Spring TestContext cache `ApplicationContext` để tránh khởi động lại liên tục. Cơ chế này giúp giảm thời gian CI nhưng cần được hiểu khi test slices hoặc full-context tests có bean overrides và dynamic endpoint.

### Mock bean có thể thay đổi context được cache

Nếu một class khai báo `@MockitoBean OrderService` còn class khác không khai báo, tập bean definition/override của hai tests không giống nhau. Spring có thể sử dụng các context cache keys khác nhau theo cấu hình. Không nên giả định “hai test đều `@WebMvcTest` nên chắc chắn cùng context”.

Ngược lại, nếu context được tái sử dụng và một collaborator có state mutable chung, các test có thể ảnh hưởng nhau. Hãy tránh state tĩnh không được reset, fixture phụ thuộc thứ tự hoặc reset HTTP stub trong lúc test khác đang dùng nó.

### Override một bean đúng tên và đúng type

Khi có nhiều implementation của `InventoryClient`, chỉ ghi type mà không xác định bean mục tiêu có thể gây nhầm lẫn hoặc lỗi setup. Tùy Spring version và bean override mechanism, cần qualifier/bean name rõ ràng. Các cơ chế như `@MockitoBean(enforceOverride = true)` ở những phiên bản hỗ trợ giúp yêu cầu **bean thực sự tồn tại để bị thay thế**, tránh vô tình tạo mock mới thay vì override collaborator dự kiến.

Mục tiêu không phải “mock được mọi thứ”, mà là làm cho dependency diagram của test **đúng với chủ đích**.

### Dynamic endpoint và container lifecycle

`@DynamicPropertySource` thường được dùng để truyền `getJdbcUrl()` từ PostgreSQL Testcontainers và URL từ HTTP stub. Khi context được cache, URL đã resolve có thể còn trỏ tới container **đã dừng** ở class trước; test chạy riêng xanh nhưng suite báo `Connection refused`.

Giải pháp là thiết kế container lifecycle khớp context/suite, hoặc quản lý hủy context có chủ đích. `@DirtiesContext` giúp đánh dấu context không dùng lại trong tình huống cần thiết, nhưng lạm dụng nó làm test chậm. Không giữ Testcontainers `static @Container` class-scoped rồi để context cached dùng lại dependency đã stop.

### Bean chưa từng được tạo trong slice vẫn có thể lỗi ở full context

Một controller slice không tải Kafka listener, scheduler, workflow configuration hoặc datasource migration; vì thế nó không phát hiện được:

- Sai cấu hình `@KafkaListener`, serializer hoặc consumer group.
- Thiếu environment variable của một adapter ngoài.
- Circular dependency trong bean graph ngoài MVC slice.
- Flyway migration lỗi trên PostgreSQL thật.
- AOP/transaction proxy chỉ hoạt động khi bean được gọi từ caller ngoài.

Ít nhất cần có context smoke test hoặc full-path integration test ở phạm vi thích hợp để phát hiện startup/wiring failures không thuộc slice.

## 15. Transaction, fixture và những kết luận xanh giả

### JPA slice thường rollback; HTTP request thật thường commit

`@DataJpaTest` thường có test-managed transaction rollback sau mỗi method. Đó là cách cô lập dữ liệu thuận tiện khi kiểm tra mapping/query. Nhưng với `@SpringBootTest(RANDOM_PORT)`, HTTP request vào server chạy ở thread khác test caller, có thể mở transaction riêng và **commit trước khi trả response**.

`@Transactional` trên method JUnit không tự rollback thay đổi server đã commit. Vì vậy:

- Dùng `requestId`/`eventId` khác nhau cho các scenarios.
- Seed fixture riêng hoặc hủy container/schema theo lifecycle.
- Cleanup bằng khóa của scenario khi dùng DB chung; tránh `TRUNCATE` toàn bảng giữa nhiều test song song.
- Nếu kiểm tra commit/rollback, query từ transaction/connection độc lập sau khi hành vi đã hoàn tất.

### JPA first-level cache có thể che kết quả database

Giả sử `repository.findById(id)` trả entity vào persistence context, sau đó một transaction khác sửa row. Khi đọc lại cùng entity bằng repository trong context cũ, bạn có thể nhận lại object cached. Test nhận cùng dữ liệu **không đủ chứng minh `REPEATABLE READ`**.

Để kiểm tra isolation, dùng hai transactions độc lập trên PostgreSQL thật, thiết lập isolation rõ, điều phối lịch đọc/commit và có oracle SQL. Khi test JPA mapping, sử dụng `flush()`/`clear()` phù hợp để chắc chắn assertion truy vấn database chứ không chỉ đọc entity đã có trong cache.

### Một mock repository cũng có thể vô tình che lỗi logic

Ví dụ:

```java
when(orderRepository.save(any(OrderEntity.class)))
    .thenAnswer(call -> call.getArgument(0));
```

Mock trả về chính object đã truyền vào dù entity thiếu cột bắt buộc, vi phạm foreign key hoặc unique request ID. Unit test có thể vẫn PASS, nhưng không được kết luận persistence hợp lệ. Bài `@DataJpaTest` với PostgreSQL thật và migration thật sẽ phát hiện nhiều lỗi mà mock không thể mô phỏng trọn vẹn.

### Fixture không đúng là nguyên nhân thất bại, không phải lý do bỏ boundary

Nếu full-path IT thất bại do Inventory provider không sẵn sàng, có thể thay provider bên ngoài bằng **HTTP stub đúng contract** để giữ phần HTTP → service → PostgreSQL thật. Không cần mock OrderService hay repository để “giảm đau” nếu chính các phần đó là mục tiêu.

Nhưng cần ghi nhận rõ: test với Inventory stub **chưa chứng minh Inventory thật tương thích**. Một bài consumer/provider contract hoặc integration sandbox riêng nên xử lý phần rủi ro đó.

## 16. Bảng lỗi và cách nhận diện phần bị thay thế

| Triệu chứng | Nguyên nhân có thể | Bước điều tra |
|---|---|---|
| `@WebMvcTest` startup lỗi thiếu `OrderService` | Service không được scan vào slice | Cung cấp mock hoặc import collaborator có chủ đích |
| Web slice `201` xanh nhưng API production `500` | Service/repository/DB chưa được chạy | Thêm HTTP + service + DB integration test |
| Test invalid request trả `403` thay vì `400` | Security filter/CSRF chạy trước validation | Cấu hình authentication/CSRF đúng contract, test riêng security |
| Web slice `400` như mong đợi nhưng full context không | Advice/filter/validator khác nhau giữa contexts | So thành phần auto-configuration và explicit imports |
| JPA slice xanh trên H2, fail PostgreSQL | Dialect/schema/constraint khác | Chạy JPA slice với PostgreSQL Testcontainers |
| JPA `saveAndFlush` xanh, lỗi xuất hiện lúc commit | Constraint deferred hoặc commit hooks | Test transaction commit thật ở ranh giới phù hợp |
| Rest client test xanh, production timeout | Stub không kiểm chứng DNS/TLS/network/provider | Test HTTP socket/sandbox với timeouts có kiểm soát |
| JSON test xanh, Kafka consumer deserialize lỗi | Wire format/schema/header/mapper khác | Publish raw payload qua Kafka Testcontainers tới listener thật |
| Full-context `@SpringBootTest` xanh nhưng DB không có data | Repository hoặc service vẫn bị mock; chỉ assert response | Inspect bean replacement; query PostgreSQL theo request ID |
| Full-context class 1 xanh, class 2 `Connection refused` | Container dừng trong khi Spring context cache endpoint | Đồng bộ container/context lifecycle |
| Chạy riêng xanh, chạy suite song song fail | Static fixture, consumer group, port hoặc cleanup chung | Namespace và ownership theo scenario |
| HTTP IT có `@Transactional` nhưng DB vẫn còn row | Server thread đã commit riêng | Dùng cleanup theo key hoặc DB riêng; không dựa vào rollback test |

### Checklist nhanh để audit test mới nhận bàn giao

Với một test class bất kỳ, hãy trả lời:

1. **Annotation khởi động loại context gì?** `@WebMvcTest`, `@DataJpaTest` hay `@SpringBootTest`?
2. **Bean nào là mock/spy/fake?** Liệt kê rõ type/qualifier.
3. **Dependency nào hoàn toàn không xuất hiện?** Kafka listener, DB, adapter, scheduler?
4. **Database thực chất là gì?** H2, PostgreSQL Testcontainers hay DB chạy bên ngoài?
5. **HTTP có đi qua network socket không?** `MockMvc` hay `TestRestTemplate`?
6. **Assertion dựa vào gì?** Mock invocation, JSON, SQL sau commit hay Kafka consumer side effect?
7. **Có tình huống lỗi nào có thể xảy ra ngoài slice mà test không thể phát hiện?**

Sau bước audit, đổi các câu claim quá rộng thành câu mô tả chính xác, rồi thiết kế **ít test bổ sung nhất nhưng đóng được khoảng rủi ro quan trọng**.

## 17. Chọn integration tests bù đắp theo rủi ro thay vì phủ mọi thứ hai lần

Không nên biến mọi web-slice test thành `@SpringBootTest` chỉ để cảm thấy “test sâu hơn”. Làm vậy thường tạo nhiều context startup tốn thời gian, dữ liệu setup lặp và suite CI chậm nhưng vẫn có thể bỏ sót broker/provider.

Hãy phân lớp theo **mục tiêu kiểm tra**:

```mermaid
flowchart TD
    R["Yêu cầu nghiệp vụ / contract"] --> S["Slice tests: nhanh, phản hồi tập trung"]
    R --> B["Boundary integration tests: nối thành phần thật"]
    R --> E["End-to-end critical path: số lượng hạn chế"]
    S --> WS["MVC / JSON / JPA / client mapping"]
    B --> BI["HTTP + service + DB, Kafka consumer, provider stub"]
    E --> EI["Luồng liên hoàn trên môi trường đại diện"]
    WS --> M["Ma trận bằng chứng và khoảng trống"]
    BI --> M
    EI --> M
```

### Quy tắc chọn

1. **Nhiều biến thể input ở cùng web contract** → để đa số case trong `@WebMvcTest` (400, 401/403, enum sai, body thiếu, path/query binding).
2. **Nhiều biến thể SQL/dialect/constraint** → để trong `@DataJpaTest` trên DB thật.
3. **Client mapping lỗi 429/503, malformed JSON** → `@RestClientTest` hoặc HTTP stub theo rủi ro network.
4. **Giao điểm giữa controller–service–repository** → ít nhất một integration test qua public entry point cho mỗi happy/error transaction quan trọng.
5. **Event thật, retry, consumer group và idempotency** → Kafka Testcontainers hoặc môi trường broker tương đương; assert side effect cuối theo `eventId`.
6. **Compatibility với provider sống** → contract test hoặc sandbox integration có kiểm soát, không tự suy ra từ stub.

### Hai loại failure path ưu tiên

**Ghi DB bị lỗi giữa giao dịch:** Khi order được insert nhưng outbox insert thất bại **trước commit**, DB phải rollback cả hai thay đổi theo transactional contract. Web slice mock service không thể chứng minh điều này, và một happy-path full IT chỉ chứng minh commit thành công. Cần test failure injection vào đúng vị trí với PostgreSQL thật.

**Consumer nhận lại cùng event:** Broker có thể giao lại event sau crash/rebalance. Consumer phải xử lý theo idempotency contract để không tạo hai notifications. `@JsonTest` giúp biết payload deserialize được, nhưng không thử consumer offset/ack, DB writes và retry path. Cần test kích hoạt listener qua messaging phù hợp và quan sát DB sau các lần xử lý.

### Khi kết hợp với Kafka, oracle phải theo kết quả thực

```java
// Ví dụ assertion sau khi producer đã publish event thật lên broker test
// và listener đã được cấu hình với đúng topic/consumer group.
await().atMost(Duration.ofSeconds(15)).untilAsserted(() -> {
    assertThat(notificationRepository.countByEventId(eventId))
        .isEqualTo(1L);
});
```

Đây là đoạn assertion minh họa với Awaitility; `notificationRepository`/`eventId` thuộc ứng dụng giả định. Không đủ chứng minh Kafka nếu chỉ gọi thẳng `listener.handle(event)`. Để kiểm tra xử lý lặp, phải có bằng chứng **lần giao lại đã thực sự đi vào consumer** trước khi kết luận side effect không tăng; chỉ thấy một row ngay sau lần publish đầu tiên có thể là false positive.

## 18. Thực hành: lập ma trận dependency thay thế cho Orders

**Bối cảnh:** Orders service có controller, application service, repository, PostgreSQL, Inventory HTTP client và outbox/Kafka. Nhóm đã viết:

- `OrderControllerWebSliceTest` dùng `@WebMvcTest` và `@MockitoBean OrderService`.
- `OrderRepositoryPostgresSliceIT` dùng `@DataJpaTest` nhưng ban đầu chạy H2; sau đó nâng lên PostgreSQL Testcontainers.
- `InventoryClientSliceTest` dùng `@RestClientTest` và `MockRestServiceServer`.
- `OrderCreatedJsonTest` dùng `@JsonTest` cho event v2.

Cả bốn test đều xanh. Tuy nhiên một lỗi production cho thấy `POST /orders` trả `201` nhưng **outbox row không tồn tại** khi một feature flag được bật.

### Nhiệm vụ A — Truy tìm phần chưa được kiểm chứng

Lập bảng với cột: **test**, **bean thật**, **bean bị mock/loại khỏi context**, **hạ tầng thật**, **oracle**, **rủi ro còn lại**.

Gợi ý:

| Test | Bean thật | Đã thay/vắng | Hạ tầng | Phần không thể suy ra |
|---|---|---|---|---|
| Web slice | Controller + MVC | Service mock, repo vắng | Không DB | Outbox/transaction của service |
| JPA slice trên PostgreSQL | Entity/repository | Controller/service vắng | DB thật | Luồng gọi service và feature flag |
| Rest client slice | Inventory adapter | Provider mock | Mock HTTP server | Provider thật/timeout network |
| JSON slice | Mapper | Kafka producer/consumer vắng | Không broker | Publish/consume thực |

**Câu hỏi:** lỗi thiếu outbox có thể lọt qua cả bốn test vì lý do gì? Câu trả lời phải dựa trên đường thực thi cụ thể, không chỉ nói “cần thêm test tích hợp”.

### Nhiệm vụ B — Viết test nối đường thực thi

Thiết kế `@SpringBootTest(RANDOM_PORT)` với PostgreSQL Testcontainers, fixture SKU riêng, bật feature flag giống case gây lỗi và gửi request bằng `TestRestTemplate`. Sau request:

1. Assert `201` và body/ID.
2. Query `orders` theo `requestId` và `orderId`.
3. Query `outbox_events` theo `aggregate_id`.
4. Assert đúng một order và đúng một outbox record **đã commit**.
5. Khi có lỗi trong cùng transaction, assert không có row của scenario sau rollback.

**Phân định:** Inventory có thể dùng HTTP stub nhưng service/repository/DB/outbox phải thật. Tài liệu test phải nói rõ provider thật và Kafka publish vẫn chưa được chứng minh.

### Nhiệm vụ C — Không che lỗi bằng thay thêm dependency

Một người đề nghị thêm `@MockitoBean OrderRepository` vào integration test để nó chạy nhanh hơn. Hãy giải thích tại sao khi đó test **không còn khả năng** tìm lỗi thiếu outbox/transaction đúng mục tiêu. Đề xuất giữ web slice cho các case nhanh và chỉ dùng full integration ở một số luồng rủi ro cao.

### Nhiệm vụ D — Kiểm tra nâng cấp DB schema

Trong một JPA slice khác, H2 cho test PASS nhưng PostgreSQL trả lỗi với cột `jsonb` và câu SQL `ON CONFLICT`. Hãy giải thích:

1. Vì sao test H2 không thể bảo đảm PostgreSQL compatibility?
2. Cách đổi sang `@AutoConfigureTestDatabase(replace = NONE)` cùng PostgreSQL Testcontainers.
3. Vì sao `saveAndFlush` vẫn chưa phải bằng chứng commit khi test transaction rollback?
4. Khi nào phải viết riêng **schema migration test** từ dữ liệu legacy?

### Nhiệm vụ E — Kiểm tra event và consumer

Test JSON v2 xanh nhưng notification không được tạo. Thiết kế một Kafka Testcontainers test gửi event thật tới topic có namespace riêng; chờ side effect trong DB bằng polling hữu hạn và kiểm tra consumer group/event ID. Nếu muốn kiểm tra compatibility v1, gửi **raw v1 payload**, không đơn giản deserialize/serialize lại một event v2 đã có mặc định.

### Tiêu chí nghiệm thu

| Mục tiêu | Bằng chứng phải cung cấp |
|---|---|
| Mô tả scope test | Liệt kê bean thật, mock, excluded, database và HTTP/broker boundary |
| Test MVC | Routing/validation/status/JSON, không tuyên bố DB persistence |
| Test JPA | Repository mapping/query trên PostgreSQL được chọn, migrations phù hợp |
| Test HTTP + DB | Server thật qua port động, service thật, order/outbox commit được query |
| Test rollback | Lỗi tạo **trong DB transaction**, không còn side effect dở dang |
| Test Kafka | Event qua broker/consumer thật, assert side effect theo event ID |
| Test song song CI | Fixture, topic/group, request ID và container lifecycle độc lập |

## 19. Quy trình review test slice và mở rộng coverage trong CI

Một quy trình thực dụng để giữ thời gian suite hợp lý:

1. **Bắt đầu từ requirement/bug:** phát biểu điều kiện đầu vào và kết quả cuối cần kiểm chứng, không bắt đầu bằng việc chọn annotation.
2. **Vẽ đường thực thi thực tế:** HTTP/MVC → service → DB/HTTP adapter → outbox/Kafka, đánh dấu thành phần nào cần chạy thật.
3. **Chọn slice phù hợp:** MVC cho contract web, JPA cho persistence, JSON cho payload, REST client cho adapter.
4. **Ghi rõ dependency được thay hoặc vắng:** class/bean name, mock/stub response và lý do thay.
5. **Viết oracle phù hợp:** với slice, assert ranh giới hẹp; với integration, assert DB row/event/HTTP outcome thật.
6. **Lập ma trận residual risk:** phần nào chưa chạy và rủi ro cao nhất nếu chỉ dựa vào slice?
7. **Bổ sung ít test full-path nhưng chất lượng:** ưu tiên transaction commit/rollback, request ID/idempotency, provider error và Kafka message processing.
8. **Giữ fixture độc lập:** UUID per scenario, SQL seed đúng schema, `@TempDir` cho file, dynamic port cho stub/Testcontainers, không xóa tài nguyên dùng chung.
9. **Kiểm tra runtime CI:** Java/build wrapper, Docker availability, image version, DB migrations, timing/readiness, log và report.
10. **Đọc bằng chứng:** test count thực thi, status, assertions và ranh giới được chạy; không coi build PASS do 0 tests hoặc skipped là coverage.

### Tổ chức pipeline theo chi phí

| Nhóm test | Mục tiêu | Tần suất gợi ý | Lý do |
|---|---|---|---|
| Web/JSON slice | Phản hồi nhanh về API payload/validation | Mỗi pull request | Context hẹp, dễ chẩn đoán |
| JPA/client slice | Mapping và query/adapter | Mỗi pull request nếu chi phí hợp lý | Phát hiện SQL/contract lỗi sớm |
| HTTP + DB IT | Nối service–persistence, commit/rollback | Mỗi pull request đối với luồng quan trọng | Đóng gap giữa các slice |
| Kafka/provider integration | Retry, event compatibility, network semantics | Theo criticality/khả năng hạ tầng CI | Bắt lỗi ở broker/adapter |
| Full end-to-end | Một số hành trình nghiệp vụ trọng yếu | Gate hoặc giai đoạn chuyên biệt | Chi phí cao, không thay thế các test hẹp |

Đây là hướng dẫn tổ chức, không phải lịch chạy bắt buộc. Nếu hệ thống chủ yếu dựa vào Kafka, broker integration tests có thể cần chạy trên **mọi pull request**. Nếu một provider ngoài có sandbox không ổn định, contract/provider integration có thể có pipeline riêng; không lấy điều đó làm lý do bỏ qua toàn bộ logic HTTP adapter trong CI.

### Các lỗi CI cần ghi nhận thay vì che giấu

- `No qualifying bean` ở web slice: service chưa được cấp mock hoặc bean không thuộc slice; không ép load toàn app theo phản xạ.
- `Connection refused` ở full-context DB test: mapped port, Testcontainers lifecycle và context cache, không phải lỗi controller routing.
- HTTP response sai khi bật security: filter chain khác giữa slice và full context.
- Kafka timeout: listener/topic/group/serialization/readiness, không phải luôn do `Awaitility` timeout quá ngắn.
- Test chỉ xanh với H2: cần kiểm chứng PostgreSQL dialect/migration, không nên tắt một constraint để chiều theo embedded DB.
- Test chạy riêng xanh nhưng suite song song fail: fixture, port, context/cache hoặc cleanup xung đột; không thêm sleep như cách sửa mặc định.

## 20. Checklist cuối bài: tuyên bố đúng điều test đã chứng minh

- [ ] Đã xác định mục tiêu test là web mapping, JSON, JPA, HTTP adapter hay toàn luồng tích hợp.
- [ ] Đã liệt kê bean thật và bean bị loại khỏi Spring application context của slice.
- [ ] Đã chỉ rõ `@MockitoBean`/`@MockBean` đang **thay thế bean nào** và version Spring hỗ trợ.
- [ ] Đã kiểm tra các mock/stub được cấu hình theo contract thực, không tự cấp hành vi “đẹp” làm test xanh giả.
- [ ] `@WebMvcTest` kiểm tra đúng validation, controller advice, JSON và security filters **được nạp**.
- [ ] Không nói web slice chứng minh service, repository, transaction hoặc Kafka hoạt động.
- [ ] `@DataJpaTest` dùng đúng engine khi test SQL/constraint/isolation của PostgreSQL; không ngộ nhận H2.
- [ ] Đã phân biệt `saveAndFlush` với transaction commit và test rollback mặc định.
- [ ] `@RestClientTest` có oracle về request/response của adapter; không suy ra provider ngoài đã được kiểm tra.
- [ ] `@JsonTest` có fixture theo phiên bản payload; không suy ra Kafka consumer compatibility.
- [ ] `MockMvc` được nhận diện là in-process, không phải HTTP qua cổng TCP thật.
- [ ] Full-context test không vô tình mock service/repository ở phần đang muốn kiểm chứng.
- [ ] HTTP + PostgreSQL test dùng Testcontainers URL/cổng động và query dữ liệu sau request.
- [ ] Test rollback tác động trước DB commit và xác minh không có state nửa chừng.
- [ ] Test messaging qua broker thật khi mục tiêu là consumer offset, retry hoặc event propagation.
- [ ] Context cache, dynamic properties và container/stub lifecycle được quản lý nhất quán.
- [ ] Fixture/request ID/event ID riêng theo scenario; cleanup không phá dữ liệu test khác.
- [ ] Đã lập ma trận “đã kiểm chứng/chưa kiểm chứng” cho yêu cầu có rủi ro cao.
- [ ] Pipeline CI xác nhận test thật sự executed và có log/báo cáo khi fail.
- [ ] Đã mô tả phần rủi ro ngoài phạm vi bằng ngôn ngữ chính xác, không đánh đồng PASS với coverage toàn hệ thống.

**Kết luận:** Test slice giúp kiểm tra nhanh và sâu **một phần** của Spring Boot, nhưng chính việc chỉ tải một phần context và thay collaborator khiến nhiều tương tác **chưa được thực thi**. Một `@WebMvcTest` với `OrderService` mock chứng minh web contract, không chứng minh database commit; một `@DataJpaTest` trên PostgreSQL chứng minh JPA mapping/query, không chứng minh HTTP orchestrates đúng; một `@RestClientTest` với HTTP mock không chứng minh provider thật; và `@JsonTest` không chứng minh Kafka consumer đã chạy. Cách xây dựng bộ test đáng tin cậy là **giữ các slice có mục tiêu rõ, công khai dependency được thay thế, rồi bổ sung integration tests qua API/service/database/messaging thật tại các khoảng rủi ro quan trọng**.
