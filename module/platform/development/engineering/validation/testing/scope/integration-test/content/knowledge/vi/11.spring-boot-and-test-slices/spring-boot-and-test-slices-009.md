# Lựa chọn slice, context chọn lọc hoặc full context theo mục tiêu

## 1. Bài kiểm thử cần bao nhiêu Spring context?

Một test kiểm tra JSON validation của controller có thể chỉ cần Spring MVC infrastructure. Một test kiểm tra JPA mapping cần entity manager, repository và PostgreSQL. Nhưng bài test xác minh HTTP request đi qua controller, service, transaction và database lại cần nhiều thành phần hơn. Nếu mọi test đều khởi động toàn bộ Spring Boot application, bộ test sẽ chậm, khó cô lập lỗi và đôi khi buộc phải cấu hình Kafka, Redis hoặc provider không liên quan. Nếu mọi test đều dùng slice rất hẹp, chúng ta có nguy cơ kết luận sai rằng toàn bộ đường tích hợp đã hoạt động dù những bean quan trọng chưa từng được nối với nhau.

Trong chương **Spring Boot và test slice** của module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, chúng ta lựa chọn môi trường JUnit/Spring TestContext để kiểm chứng tương tác thật giữa **API, service, database, messaging và dependency bên ngoài**. Trọng tâm là sử dụng **JUnit 5, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu** để thiết kế bài test có phạm vi rõ ràng, chạy ổn định trên CI và đưa ra bằng chứng đúng với mục tiêu.

**Nguyên tắc cốt lõi:** chọn context **nhỏ nhất vẫn giữ nguyên các ranh giới mà assertion phải chứng minh**. “Nhỏ nhất” không có nghĩa luôn dùng slice; đôi khi lựa chọn nhỏ nhất đáp ứng mục tiêu chính là full application context. Ngược lại, “full context” không tự chứng minh dependency thật đã chạy nếu các bean tương ứng bị mock hoặc đường dữ liệu chưa được kích hoạt.

### Sau bài này bạn có thể

1. Giải thích sự khác nhau giữa **test slice**, **context chọn lọc** và **full Spring Boot context**.
2. Chọn `@WebMvcTest`, `@DataJpaTest`, `@JdbcTest`, `@SpringJUnitConfig` hoặc `@SpringBootTest` phù hợp với mục tiêu.
3. Phân biệt `@SpringBootTest(webEnvironment = MOCK)` + MockMvc với `RANDOM_PORT` + HTTP client thật.
4. Xác định bean/configuration nào được tải, dependency nào được thay, và giới hạn bằng chứng của test.
5. Kết hợp PostgreSQL Testcontainers với JPA slice hoặc full context mà không vô tình dùng H2.
6. Nhận ra bẫy transaction rollback của slice, test-managed transaction, cache context và lifecycle container.
7. Xây dựng một ma trận suite cân bằng thời gian CI, khả năng chẩn đoán và độ tin cậy tích hợp.

## 2. “Slice”, “chọn lọc” và “full” là ba lựa chọn khác nhau

### 2.1. Test slice: Spring Boot cung cấp một tập tự động cấu hình chuyên biệt

Spring Boot có các annotation như `@WebMvcTest`, `@DataJpaTest`, `@JdbcTest`, `@JsonTest`, `@RestClientTest` và nhiều slice theo công nghệ. Chúng tập trung vào một lớp của ứng dụng, tự kích hoạt những thành phần hỗ trợ lớp đó và thường **không quét tất cả application services**.

Ví dụ:

- `@WebMvcTest(OrdersController.class)` tập trung vào controller và MVC, sử dụng MockMvc để gửi request mô phỏng tới Spring MVC.
- `@DataJpaTest` tập trung vào entity, JPA repository, EntityManager và cơ sở dữ liệu phục vụ persistence test.
- `@JsonTest` tập trung vào JSON serialization/deserialization, không khởi động HTTP server.

Một slice có thể thực hiện **kiểm thử tích hợp thật bên trong phạm vi được tải**. Chẳng hạn `@DataJpaTest` kết nối PostgreSQL Testcontainers có thể kiểm tra SQL/JPA mapping trên database thật. Nhưng nó **không tự kiểm tra** đường HTTP → controller → service → repository.

### 2.2. Context chọn lọc: người viết test chọn bean và configuration

Với `@SpringJUnitConfig` (hoặc `@ExtendWith(SpringExtension.class)` kết hợp `@ContextConfiguration`), bạn chỉ định trực tiếp những component/configuration cần có. Test này có thể rất gọn và làm rõ dependency graph giữa một vài bean.

Đặc điểm:

- Không tự động có đầy đủ Spring Boot auto-configuration nếu không chủ động import/cấu hình.
- Phải xác định bean phụ thuộc, `@Configuration`, datasource, transaction manager hoặc HTTP client cần thiết.
- Có thể dùng real service + real repository/datasource hoặc một test double ngoài phạm vi mục tiêu.
- Phù hợp khi muốn kiểm chứng wiring/behavior của **một cụm bean có ranh giới rõ**, thay vì toàn ứng dụng.

Context chọn lọc **không đồng nghĩa test slice**. Slice là các cấu hình có sẵn theo một công nghệ; selective context là phạm vi do nhóm chủ động thiết kế.

### 2.3. Full context: `@SpringBootTest`

`@SpringBootTest` nạp Spring Boot application context theo cấu hình ứng dụng được chọn. Nó thường là lựa chọn phù hợp khi cần xác minh nhiều tầng cùng hoạt động: controller, service, repository, transaction, security, serializer, event publisher và integration config.

Tuy nhiên:

- `webEnvironment = MOCK` không khởi động HTTP server thực đang lắng nghe TCP; có thể gắn MockMvc để thử qua Spring MVC trên context đủ rộng.
- `webEnvironment = RANDOM_PORT` khởi động embedded web server trên một cổng ngẫu nhiên; client như `TestRestTemplate` có thể gửi HTTP thực.
- Full context **không tự khởi động PostgreSQL, Kafka hay provider thật**; các dependency vẫn cần Testcontainers, service test hoặc một cơ chế thay thế được chỉ rõ.
- Full context có thể chậm hoặc khó cô lập hơn, đặc biệt nếu ứng dụng có nhiều startup hooks, scheduled tasks hay external clients.

### So sánh tổng quan

| Tiêu chí | Test slice | Context chọn lọc | Full `@SpringBootTest` |
|---|---|---|---|
| Cách chọn bean | Boot slice auto-config + giới hạn scanning | Test tự liệt kê config/component | Nạp app configuration theo quy ước Boot |
| Tốc độ tương đối | Thường nhanh hơn full | Phụ thuộc đồ thị bean tự chọn | Thường tốn startup hơn |
| Mức độ đại diện app thật | Một tầng được chọn | Một cụm tích hợp chủ đích | Nhiều tầng của app trong cùng context |
| Web server socket | Thường không, ví dụ `@WebMvcTest` | Chỉ khi tự cấu hình | Có nếu `RANDOM_PORT` hoặc `DEFINED_PORT` |
| Database thật | Có thể, nếu slice kết nối Testcontainers | Có thể, nếu tự wiring datasource | Có thể, nếu datasource trỏ DB thật |
| Security/filter/wiring toàn app | Không bảo đảm | Chỉ những bean đã chọn | Có nếu được nạp từ app config |
| Mục tiêu phù hợp | MVC contract, JPA/SQL, JSON, client serialization | Wiring/cụm service theo phạm vi | Hành trình xuyên nhiều lớp và integration config |
| Bằng chứng **không** tự có | Các tầng ngoài slice | Các bean/dependency bị loại | Dependency ngoài chưa chạy, luồng chưa được assert |

**Chi phí khởi động** chỉ là một tiêu chí. Một test nhanh nhưng bỏ qua ranh giới cần kiểm tra có giá trị thấp hơn một test full context thực sự phát hiện regression.

## 3. Bắt đầu từ mục tiêu kiểm chứng, không bắt đầu từ annotation

Trước khi quyết định loại context, hãy trả lời năm câu hỏi.

**1. Ranh giới nào là đối tượng kiểm tra?** HTTP mapping, validation, SQL migration, JPA mapping, service transaction, message producer/consumer hay cả chuỗi?

**2. Những thành phần nào phải chạy thật?** Có cần controller thật, security filter thật, transaction manager thật, PostgreSQL thực, Kafka broker thật, hay một external service có thể được thay bằng HTTP stub?

**3. Bằng chứng cuối được quan sát ở đâu?** MockMvc response, entity được reload, row PostgreSQL, record Kafka, projection sau consumer, HTTP response từ socket thật?

**4. Điều gì được phép thay thế?** Mock service có hợp lý khi test MVC mapping không? Có được thay REST provider bằng WireMock khi mục tiêu là error handling của client? Những thay thế này giới hạn kết luận ra sao?

**5. Rủi ro nào quan trọng hơn chi phí?** Nếu mục tiêu là phát hiện sai wiring sau refactor hoặc lỗi transaction commit, việc dùng slice quá hẹp có thể là tối ưu sai.

Một câu phát biểu mục tiêu tốt:

> “Khi client gửi POST /api/orders hợp lệ, ứng dụng phải trả 201 và commit đúng một row orders vào PostgreSQL thực; test chạy qua HTTP server thật nhưng payment provider được mô phỏng.”

Từ mục tiêu này, `@WebMvcTest` không đủ vì nó thường mock service và không chạy persistence. `@SpringBootTest(RANDOM_PORT)` + Testcontainers PostgreSQL + HTTP stub là ứng viên phù hợp.

Ngược lại:

> “Khi field quantity âm, OrdersController trả 400 với lỗi validation đúng cấu trúc; service không được gọi.”

`@WebMvcTest(OrdersController.class)` với mock service và MockMvc có thể chứng minh chính xác mục tiêu ấy, không cần khởi động PostgreSQL.

## 4. Sơ đồ lựa chọn theo ranh giới cần bảo vệ

```mermaid
flowchart TD
    A["Từ mục tiêu test và Then assertions"] --> B{"Chỉ cần HTTP mapping / validation / MVC filters?"}
    B -- "Có" --> W["@WebMvcTest + MockMvc"]
    B -- "Không" --> C{"Chủ yếu entity/JPA query/schema?"}
    C -- "Có" --> J["@DataJpaTest + DB đúng engine"]
    C -- "Không" --> D{"Chỉ cần một cụm bean/cấu hình được chọn?"}
    D -- "Có" --> S["@SpringJUnitConfig / @ContextConfiguration"]
    D -- "Không" --> E{"Cần full app wiring nhiều lớp?"}
    E -- "Có" --> F{"Có cần socket HTTP thật?"}
    F -- "Không" --> M["@SpringBootTest(MOCK) + MockMvc"]
    F -- "Có" --> H["@SpringBootTest(RANDOM_PORT) + HTTP client"]
    E -- "Không" --> O["Xác định lại mục tiêu/loại test"]
    W --> G["Ghi rõ dependency đã mock"]
    J --> G
    S --> G
    M --> G
    H --> G
    G --> T["Assert ở đúng ranh giới; không kết luận vượt phạm vi"]
```

Đây là **gợi ý lựa chọn**, không phải luật cứng. Một bài test controller phức tạp về security có thể dùng `@WebMvcTest` và import security config cần thiết, hoặc full context nếu mục tiêu là wiring security của app. Một bài test repository cần query thật có thể chọn `@DataJdbcTest` thay `@DataJpaTest` nếu ứng dụng dùng Spring JDBC chứ không dùng JPA.

## 5. `@WebMvcTest`: đúng chỗ cho controller và HTTP contract

Giả sử ứng dụng cung cấp:

- `POST /api/orders` nhận JSON với `sku` và `quantity`.
- Validation bắt `quantity >= 1`.
- `OrdersController` gọi `OrdersService.place(...)` rồi trả 201 và body `OrderReceipt`.

Khi mục tiêu chỉ là xác minh **routing, parsing, validation và response mapping**, có thể mock `OrdersService`. Ví dụ minh họa dùng Spring Framework 6.2+ có `@MockitoBean`; trên các phiên bản Spring Boot/Spring Framework cũ, dự án có thể dùng `@MockBean` theo version tương thích. Không trộn annotation của hai API mà chưa kiểm tra version project.

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@WebMvcTest(OrdersController.class)
class OrdersControllerWebSliceTest {

    @Autowired MockMvc mvc;

    @MockitoBean OrdersService ordersService;

    @Test
    void validJson_returns201AndMappedResponse() throws Exception {
        when(ordersService.place(any(CreateOrderRequest.class)))
            .thenReturn(new OrderReceipt("ord-31", "SKU-42", 2));

        mvc.perform(post("/api/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"sku":"SKU-42","quantity":2}
                    """))
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.orderId").value("ord-31"))
            .andExpect(jsonPath("$.quantity").value(2));
    }

    @Test
    void quantityZero_returns400BeforeCallingService() throws Exception {
        mvc.perform(post("/api/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"sku":"SKU-42","quantity":0}
                    """))
            .andExpect(status().isBadRequest());

        verifyNoInteractions(ordersService);
    }
}
```

**Giả định để ví dụ có thể chạy:** `OrdersController` có mapping và validation như mô tả, `CreateOrderRequest`/`OrderReceipt` là các DTO ứng dụng; class và package phải điều chỉnh theo dự án. Nếu có Spring Security trên classpath, filter và yêu cầu CSRF/authentication có thể khiến request không được cho phép; cần cấu hình security test phù hợp (ví dụ mock user, CSRF token khi cần) hoặc diễn đạt rõ chính sách filter muốn kiểm tra, **không** tắt tất cả filter chỉ để test xanh.

### Test này chứng minh được gì?

- MVC nhận JSON và route đúng controller được nạp trong slice.
- Validation và response mapping của các component nằm trong slice phù hợp với kỳ vọng.
- Controller tương tác với mock service như điều kiện đã cấu hình.

### Test này chưa chứng minh điều gì?

- `OrdersService` xử lý nghiệp vụ thật.
- Repository ghi PostgreSQL, transaction commit hoặc migration thành công.
- Message Kafka được phát hoặc consumer chạy.
- Một HTTP request đi qua socket/network thật, vì MockMvc thực hiện request thông qua MVC test infrastructure trong JVM.

Một quy tắc: **nếu mock service và assert 201 thì chỉ suy ra controller trả 201 khi service mock trả receipt**. Không được đặt tên test như `endToEndOrderIsPersisted` khi database chưa từng được sử dụng.

## 6. `@DataJpaTest`: persistence integration trong phạm vi JPA

Giả sử muốn phát hiện lỗi mapping cột `request_id`, unique constraint hoặc JPQL query trên PostgreSQL. Slice JPA là lựa chọn phù hợp nếu test cần:

- JPA entity mapping và repository thật.
- EntityManager và các auto-configuration hỗ trợ persistence.
- SQL/migration hoặc schema setup đúng engine.
- Không cần controller, HTTP socket, Kafka consumer hoặc toàn bộ service graph.

### 6.1. Cẩn thận chuyện embedded database

Khi dự án có H2/HSQL/Derby và dùng `@DataJpaTest` mặc định, Spring Boot có thể thay datasource bằng embedded test database tùy auto-configuration và dependencies. Nếu mục tiêu là **PostgreSQL**, phải đảm bảo slice kết nối PostgreSQL Testcontainers:

```java
import java.util.UUID;
import jakarta.persistence.EntityManager;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.boot.test.autoconfigure.jdbc.AutoConfigureTestDatabase;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@DataJpaTest
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE
)
class OrderRepositoryJpaSliceIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_jpa_it");

    @DynamicPropertySource
    static void database(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired OrderRepository repository;
    @Autowired EntityManager entityManager;

    @Test
    void findByRequestId_loadsMappedQuantityFromPostgres() {
        String requestId = "it-" + UUID.randomUUID();

        // Entity/repository và migration là các thành phần thực của app.
        repository.saveAndFlush(
            new OrderEntity(requestId, "SKU-42", 2)
        );
        entityManager.clear();

        var reloaded = repository.findByRequestId(requestId);

        assertThat(reloaded).isPresent();
        assertThat(reloaded.orElseThrow().getQuantity()).isEqualTo(2);
    }
}
```

**Giả định:** `OrderEntity` có constructor như ví dụ, `OrderRepository` là một Spring Data JPA repository với `findByRequestId(String)` trả `Optional<OrderEntity>`; app có migration/schema phù hợp. Mã chỉ minh họa cách chọn slice và datasource, không tự chứa định nghĩa entity/repository.

### 6.2. Điều gì phải được kiểm tra ngoài annotation?

- `@AutoConfigureTestDatabase(replace = NONE)` giữ datasource đã cấu hình thay vì vô tình dùng embedded database.
- `@DynamicPropertySource` đưa JDBC URL/credentials của PostgreSQL container vào Spring context.
- Migration/schema đúng được áp dụng trong slice. **Không tự giả định** Flyway/Liquibase hay data SQL setup đã hoạt động nếu test profile loại chúng.
- `saveAndFlush()` ép SQL được đồng bộ với DB; `entityManager.clear()` buộc việc đọc lại không chỉ lấy entity đang ở first-level cache.
- **`@DataJpaTest` thường là transactional và rollback test sau mỗi method.** Vì vậy việc thấy row được đọc trong cùng test transaction chứng minh mapping/query, **chưa chứng minh use case tự commit thành công khi gọi qua HTTP hoặc trong transaction độc lập**.

Nếu mục tiêu là xác minh commit/rollback của một service với transaction boundary riêng, nên viết test service integration không có transaction bao quanh từ JUnit, hoặc dùng full context/selected context quản lý chính xác ranh giới đó.

### 6.3. Slice persistence khác theo công nghệ

| Annotation | Phạm vi tiêu biểu | Điều thường chưa được kiểm tra |
|---|---|---|
| `@DataJpaTest` | JPA entity, EntityManager, Spring Data JPA repository | Controller, toàn service orchestration, broker, external HTTP. |
| `@JdbcTest` | JDBC + DataSource/JdbcTemplate và các thiết lập test hỗ trợ | JPA mapping hoặc web flow. |
| `@DataJdbcTest` | Spring Data JDBC repository và config liên quan | JPA/Hibernate, controller, broker. |
| `@DataMongoTest` | MongoDB mapping/repository, tùy stack và connection thực | SQL transaction và PostgreSQL path. |
| `@JsonTest` | Jackson/JSON binding trong phạm vi serialization | Controller routing, filter, DB. |

Không nên dùng một annotation chỉ vì tên nghe gần với “integration test”. Hãy xác định **đường dữ liệu phải quan sát** và engine thật được dùng.

## 7. Context chọn lọc với `@SpringJUnitConfig`

Khi test chỉ cần một nhóm nhỏ các Spring-managed beans và muốn kiểm chứng wiring/interaction của chúng, có thể tự xây context thay vì dùng Boot full context hoặc một slice theo công nghệ.

Ví dụ một `PriceQuoteService` nhận `DiscountPolicy` và `Clock`. Mục tiêu là xem Spring DI nối đúng hai dependency, trong đó thời gian được cố định để kết quả tái lập:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;

import static org.assertj.core.api.Assertions.assertThat;

@SpringJUnitConfig(classes = PricingWiringIT.SelectedBeans.class)
class PricingWiringIT {

    @Autowired PriceQuoteService pricing;

    @Test
    void selectedBeans_applyPolicyAtFixedClock() {
        var quote = pricing.quote("SKU-42", 100_000L);
        assertThat(quote.discountedTotal()).isEqualTo(90_000L);
    }

    @Configuration(proxyBeanMethods = false)
    static class SelectedBeans {

        @Bean
        Clock clock() {
            return Clock.fixed(
                Instant.parse("2026-01-15T10:00:00Z"),
                ZoneOffset.UTC
            );
        }

        @Bean
        DiscountPolicy discountPolicy() {
            return new TenPercentDiscountPolicy();
        }

        @Bean
        PriceQuoteService pricing(
            DiscountPolicy discountPolicy, Clock clock) {
            return new PriceQuoteService(discountPolicy, clock);
        }
    }
}
```

**Giả định:** `PriceQuoteService`, `DiscountPolicy`, `TenPercentDiscountPolicy` và kết quả `quote(...)` là các class của ứng dụng có hợp đồng đã mô tả. Đây là ví dụ về **selected bean wiring**, không phải test persistence; không có PostgreSQL, HTTP server hoặc Kafka.

### 7.1. Nếu context chọn lọc cần DB thật

Bạn có thể import một repository implementation, datasource, transaction manager và cấu hình migration có liên quan, dùng PostgreSQL Testcontainers. Nhưng cần xác định rõ:

- Bean nào được đưa vào context và bean nào bị loại.
- Datasource/transaction manager nào đang quản lý SQL.
- Migration/schema được khởi tạo bằng cơ chế nào.
- Fixture được commit hay chỉ tồn tại trong transaction test.
- Có đang vô tình tái tạo nửa cấu hình production và bỏ sót transaction/security interceptor quan trọng hay không?

Không có lợi ích thực sự khi phải tự import hàng chục bean và auto-configuration chỉ để tránh `@SpringBootTest`. Khi đồ thị chọn lọc trở nên phức tạp, một full context hoặc slice được Boot hỗ trợ có thể rõ ràng và ít sai hơn.

### 7.2. `@SpringJUnitConfig` không phải `@SpringBootTest` thu nhỏ

`@SpringJUnitConfig` kết hợp hỗ trợ JUnit Jupiter của Spring TestContext với `@ContextConfiguration`. Nó **không tự khởi động** mọi Boot auto-configuration, không tự tạo `TestRestTemplate` hoặc một web server. Nếu muốn bean tự động cấu hình nào, bạn phải chủ động cung cấp/import chúng hoặc dùng cấu hình phù hợp.

Chọn context có chủ đích để đảm bảo test không pass nhờ dependency giả nhưng cũng không fail vì bean ngoài phạm vi chưa được nạp.

## 8. Full context với MockMvc: kiểm tra nhiều tầng không cần socket HTTP

Một mức trung gian rất hữu ích là dùng **full application context** nhưng gửi request qua **MockMvc**:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.MOCK
)
@AutoConfigureMockMvc
class OrderApplicationMockMvcIT {

    @Autowired MockMvc mvc;

    @Test
    void validOrder_returns201ThroughApplicationBeans() throws Exception {
        mvc.perform(post("/api/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"requestId":"it-31","sku":"SKU-42","quantity":2}
                    """))
            .andExpect(status().isCreated());
    }
}
```

**Giới hạn ví dụ:** phải cung cấp fixture, datasource và các dependency cần thiết cho app; `requestId` cố định không phù hợp cho chạy lặp/suite song song nếu không cô lập DB. Test mẫu chỉ chỉ ra **kiểu context và cách gọi**. Trong một test thực tế, dùng ID duy nhất, dọn row, assert dữ liệu DB và cấu hình external provider đúng như mục tiêu.

Cách này có thể kiểm chứng wiring của controller → service → repository trong full app context khi repository và DB đều thật. Nhưng nó **không gửi HTTP qua TCP socket**, nên không chứng minh các yếu tố chỉ xuất hiện ở kết nối network hoặc embedded server runtime thực.

### `@WebMvcTest` + MockMvc khác `@SpringBootTest` + MockMvc

Cả hai dùng API `MockMvc` nhưng **đồ thị bean** khác nhau. `@WebMvcTest` giới hạn vào MVC slice và thường cần mock service; `@SpringBootTest` có thể nạp service/repository thật. Vì vậy cần review không chỉ lời gọi `mvc.perform(...)` mà cả annotation, beans và các dependency bị thay thế.

## 9. Full context với `RANDOM_PORT`: HTTP thật tới PostgreSQL thật

Nếu mục tiêu là bảo vệ luồng **client → embedded HTTP server → Spring MVC → service → transaction → PostgreSQL**, chọn full context với cổng ngẫu nhiên và Testcontainers PostgreSQL. Đây là một ví dụ hoàn chỉnh hơn để thấy khác biệt với slice.

Giả định ứng dụng có:

- `POST /api/orders` nhận `requestId`, `sku` và `quantity`.
- Nếu hợp lệ, service lưu bảng `orders(id, request_id, sku, quantity)` bằng PostgreSQL và trả 201.
- Migration sản phẩm tạo schema và controller ánh xạ JSON sang record `OrderResponse`.

```java
import java.util.UUID;

import org.junit.jupiter.api.AfterEach;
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

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class OrderHttpPostgresIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_full_it");

    @DynamicPropertySource
    static void database(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;

    private String requestId;

    @Test
    void createOrder_returns201AndPersistsExactlyOneRow() {
        requestId = "it-" + UUID.randomUUID();

        var payload = new CreateOrderRequest(
            requestId, "SKU-42", 2
        );

        ResponseEntity<OrderResponse> response =
            http.postForEntity(
                "/api/orders", payload, OrderResponse.class
            );

        // HTTP thật: điều kiện API.
        assertThat(response.getStatusCode())
            .isEqualTo(HttpStatus.CREATED);
        assertThat(response.getBody()).isNotNull();
        assertThat(response.getBody().requestId())
            .isEqualTo(requestId);

        // Persistence thật: kiểm tra dữ liệu đã được lưu.
        Long count = jdbc.queryForObject(
            """
            SELECT COUNT(*) FROM orders
            WHERE request_id = ? AND sku = ? AND quantity = ?
            """,
            Long.class, requestId, "SKU-42", 2
        );
        assertThat(count).isEqualTo(1L);
    }

    @AfterEach
    void cleanup() {
        if (requestId != null) {
            jdbc.update(
                "DELETE FROM orders WHERE request_id = ?",
                requestId
            );
        }
    }

    record CreateOrderRequest(
        String requestId, String sku, int quantity
    ) {}

    record OrderResponse(
        Long id, String requestId
    ) {}
}
```

### 9.1. Bằng chứng test này mang lại

- Embedded server nhận HTTP request trên **cổng ngẫu nhiên thật** trong môi trường test.
- JSON → controller → service → repository phải được wiring đủ để trả HTTP 201.
- PostgreSQL Testcontainers nhận dữ liệu thật, JDBC probe đọc đúng row theo request ID.
- Nếu transaction của server commit trước response theo hợp đồng đồng bộ, row có thể được quan sát sau HTTP response.

**Bằng chứng không tự có:** Kafka producer và consumer, external payment HTTP, retry, outbox, lỗi rollback hoặc hiệu năng. Full context không đồng nghĩa mọi dependency ngoài đã chạy thật; nếu code path chưa đi qua message broker, test không xác nhận messaging.

### 9.2. Test-managed transaction không rollback transaction server

Không gắn `@Transactional` lên test HTTP rồi trông đợi server-created row tự bị rollback. Test method chạy ở **luồng JUnit**, request thực xử lý ở **luồng web server khác**, với transaction riêng. Vì vậy:

- Fixture cần commit trước HTTP request để server có thể đọc.
- Cleanup phải xóa dữ liệu đã commit hoặc dùng database/schema cô lập.
- Nếu có outbox/consumer async, đợi xử lý và cleanup theo FK/thứ tự thích hợp.
- Không chỉ dùng repository cache để suy luận row đã bền vững; JDBC probe là bằng chứng rõ hơn cho trạng thái persistence.

## 10. Testcontainers và `@ServiceConnection`: gắn dependency đúng lớp

Trong cả JPA slice và full context, dependency test cần được kết nối chính xác. Những vấn đề thường xảy ra khi test trỏ nhầm H2, PostgreSQL chạy trên host port khác hoặc Spring context bị cache với URL container đã dừng.

### 10.1. Kết nối động

`@DynamicPropertySource` đưa datasource URL/username/password vào Spring Environment khi Spring TestContext xây dựng context. Đây là cách linh hoạt khi sử dụng Testcontainers. Với các dự án Spring Boot hỗ trợ `@ServiceConnection` (Spring Boot 3.1+ cùng module integration tương thích), có thể sử dụng service connection metadata cho các container được hỗ trợ thay cho việc khai báo mọi property thủ công.

Không giả định hai cơ chế luôn được kết hợp tự động theo ý muốn. Chọn cơ chế phù hợp với phiên bản và xác minh datasource/Kafka bootstrap servers thực sự trỏ đúng container.

### 10.2. Container ready khác app ready

- Testcontainers quản lý khởi động service trong container.
- Spring context phải tạo datasource, transaction manager, bean và migration phù hợp.
- Fixture của scenario phải tồn tại và đã commit nếu HTTP server hoặc consumer ở luồng khác cần đọc.
- Sau Act, assertion mới xác minh business outcome.

Với Kafka, broker ready không đồng nghĩa topic đã có, listener đã assign partition hoặc consumer đã cập nhật projection. Nếu kiểm tra đường Kafka thật, cần readiness theo topic/consumer và Awaitility cho kết quả bất đồng bộ.

### 10.3. Context cache và container lifecycle

Spring TestContext có cơ chế cache `ApplicationContext` giữa các test có cấu hình tương thích. Trong khi đó, `@Container` static của Testcontainers JUnit thường có lifecycle theo test class. Khi context cache trỏ datasource tới port của một container đã dừng, test class khác có thể fail ngẫu nhiên khi chạy cả suite.

Thiết kế cần thống nhất phạm vi sống của container và context: chọn cách chia sẻ container ở scope phù hợp, dùng context riêng cho cấu hình khác nhau hoặc cơ chế quản lý lifecycle được dự án hỗ trợ. Không sửa bằng `Thread.sleep(...)` nếu URL hiện trỏ tới container đã dừng.

## 11. Messaging và dependency ngoài: lựa chọn context theo chuỗi bằng chứng

### 11.1. Ví dụ bốn mục tiêu về Kafka

| Mục tiêu | Context có thể chọn | Bằng chứng và giới hạn |
|---|---|---|
| Xác nhận serializer tạo đúng JSON cho `OrderCreated` | `@JsonTest` hoặc context rất nhỏ | Đúng serialization trong phạm vi code; không chứng minh Kafka broker nhận record. |
| Xác nhận producer bean/config gửi record tới broker | Context chọn lọc có Kafka config + Kafka Testcontainers, hoặc full context | Broker có record với topic/key/payload kỳ vọng nếu probe thật; chưa chứng minh consumer nghiệp vụ chạy. |
| Xác nhận consumer đọc event và cập nhật projection DB | Context có listener thực + Kafka/PostgreSQL Testcontainers | Khi listener và DB thật, có thể assert trạng thái projection; không nhất thiết kiểm tra HTTP route. |
| Xác nhận POST → DB/outbox → Kafka → consumer → projection | Full context hoặc integration environment đủ các bean và services cần thiết | Bằng chứng xuyên chuỗi nếu chạy producer, broker, consumer và assert final state. |

### 11.2. Không thay mock bằng “full context” theo tên gọi

Một `@SpringBootTest` có `@MockitoBean KafkaTemplate`, rồi `verify(mockKafkaTemplate).send(...)`, chỉ chứng minh app gọi mock trong context đầy đủ. Nó không chứng minh record đã được publish tới broker. Nếu mục tiêu là network messaging, cần Kafka Testcontainers hoặc broker test thực và quan sát record/dữ liệu hậu quả.

### 11.3. External HTTP provider: chọn thay thế có chủ đích

Khi muốn kiểm tra client xử lý response 200/400/500, timeout và headers, WireMock/MockWebServer có thể là dependency HTTP thật trên local socket, dù **provider nghiệp vụ thực đã được thay thế**.

- `@RestClientTest` phù hợp cho một số test client/serialization trên các API Spring hỗ trợ.
- Full context + WireMock phù hợp khi muốn kiểm tra service orchestration với stub provider.
- Sandbox/provider thật chỉ cần khi mục tiêu yêu cầu contract/behavior bên ngoài và môi trường an toàn, ổn định.

Luôn ghi rõ: **thành phần nào thực, thành phần nào mock, thành phần nào HTTP stub**, và điều đó giới hạn kết luận của test ra sao.

## 12. Bảng quyết định từ scenario thực tế

| Scenario cần bảo vệ | Lựa chọn khuyến nghị ban đầu | Assertion quan trọng | Tránh kết luận quá mức |
|---|---|---|---|
| Controller từ chối quantity âm với HTTP 400 | `@WebMvcTest` | Status + validation response; service không gọi | Không chứng minh DB hoặc business transaction. |
| JSON datetime/enum trong DTO serialize đúng | `@JsonTest` | JSON fields và round-trip quy tắc | Không chứng minh HTTP routing. |
| Query JPA theo `requestId` trên PostgreSQL | `@DataJpaTest` + Testcontainers | Reload entity và field/query thật | Không chứng minh use case commit qua HTTP. |
| Spring Data JDBC lưu/đọc aggregation | `@DataJdbcTest` + database phù hợp | SQL/mapping row thật | Không kiểm tra JPA hoặc controller. |
| Wiring service với policy và clock | `@SpringJUnitConfig` | Bean interactions, kết quả quy tắc | Không kiểm tra Boot full auto-config. |
| Security filter, validation và service mapping cùng app | `@SpringBootTest(MOCK)` + MockMvc | Response/filter + side effect với DB nếu có | Chưa có TCP HTTP server. |
| API tạo order thực lưu PostgreSQL | `@SpringBootTest(RANDOM_PORT)` + PostgreSQL | HTTP 201 + row đúng, commit | Kafka/provider ngoài nếu chưa test. |
| Kafka consumer tạo projection | Context có listener + Kafka/Postgres Testcontainers | Topic/record + projection đúng | Không chứng minh HTTP nếu không đi qua API. |
| Rollback lỗi sau hai SQL UPDATE | Context có service proxy + DB thật; test không tự `@Transactional` | Exception + snapshot DB trước/sau | Test rollback tự động của slice có thể che bug. |
| E2E staging nhiều service | Môi trường hệ thống, không chỉ một Spring context | Observable contract xuyên service | Context trong một JVM không thay topology thật. |

**Không có một annotation “tốt nhất” cho mọi mục tiêu.** Cùng một ứng dụng có thể và nên có nhiều loại test trong các tầng CI khác nhau.

## 13. Transaction và test data: ảnh hưởng của việc chọn context

### 13.1. Persistence slice thường rollback mặc định

`@DataJpaTest` và một số data slices thường mở test-managed transaction và rollback sau mỗi method. Đây là cơ chế giúp test repository độc lập, nhưng:

- Query trong cùng transaction có thể thấy row chưa commit.
- Kết quả xanh không đủ chứng minh service tự commit đúng ranh giới.
- Exception/constraint ở bước flush/commit có thể xuất hiện khác thời điểm kỳ vọng.
- Nếu dùng listener hoặc HTTP request ở luồng khác, fixture chưa commit có thể vô hình.

Khi test cần xác minh commit thật, cân nhắc thiết kế không có transaction bao ngoài từ JUnit, hoặc điều khiển transaction rõ ràng bằng công cụ test (ví dụ `TestTransaction` khi phù hợp) và đọc trạng thái sau commit.

### 13.2. Full context không tự rollback

`@SpringBootTest` chỉ nạp context; **không có quy tắc chung rằng mọi test SpringBootTest tự rollback dữ liệu**. Nếu bạn chủ động thêm `@Transactional` lên test, hành vi phụ thuộc cách gọi SUT và transaction boundary.

- Gọi service trực tiếp trong cùng thread: service có thể tham gia transaction do test mở.
- Gọi HTTP server với `RANDOM_PORT`: request xử lý trong thread/transaction khác.
- Kafka consumer: listener xử lý async, thường có transaction riêng.

Vì vậy cần cleanup riêng hoặc database/schema cô lập cho tests có side effect đã commit.

### 13.3. Cô lập dữ liệu đúng mục tiêu

Dùng `requestId`/`eventId` duy nhất cho mỗi scenario, query đúng ID thay vì `SELECT COUNT(*)` toàn bảng. Nếu test chạy song song, xem xét scope container/schema, transaction isolation và test fixture conflict. Khi consumer có thể ghi trễ, phải chờ side effect hoàn tất hoặc dừng/cô lập worker trước teardown.

### 13.4. Không để annotation “cứu” một fixture sai

Nếu slice bị fail do thiếu datasource hoặc controller slice thiếu service bean, phải xác minh lựa chọn context. Đừng tự động thêm `@SpringBootTest` chỉ để có đủ bean hoặc thêm `@MockitoBean` vào service quan trọng rồi tuyên bố “test tích hợp hoàn tất”. Mỗi thay đổi có thể làm **thay đổi phạm vi bằng chứng**.

## 14. Hiệu năng, context cache và độ ổn định CI

Một suite có thể bị chậm vì nhiều context khác nhau được khởi động lặp, chứ không chỉ vì mỗi test chạy chậm.

### Những yếu tố làm context khác nhau

Spring TestContext cache được chia sẻ theo **khóa cấu hình** có nhiều thành phần như classes, active profiles, test properties, initializers, context customizers và cách bean overrides được áp dụng. Hai class có cấu hình khác nhau có thể không dùng chung cache.

- Mỗi test thêm `@MockBean`/`@MockitoBean` với kiểu mock khác có thể thay context customization và làm giảm reuse.
- `@DirtiesContext` ép đóng/loại context khỏi cache; chỉ dùng khi thực sự cần vì state không thể reset an toàn.
- Profile/properties thay đổi giữa class có thể khởi tạo nhiều context tốn thời gian.
- Một context cache được tái dùng nhưng container đã stop có thể gây lỗi kết nối. **Tái dùng cache chỉ đúng khi dependency còn sống.**

### Giữ suite hợp lý

1. Dùng slice cho test tập trung vào MVC/JPA/JSON và chạy nhiều case trên context cùng cấu hình.
2. Dùng chọn lọc cho một cụm wiring có phạm vi ổn định, không tự dựng một bản sao nửa vời của production.
3. Dành full context + Testcontainers cho đường tích hợp và startup/wiring có giá trị kiểm chứng cao.
4. Tái sử dụng fixture helper nhưng tránh chia sẻ mutable data giữa test.
5. Dùng Testcontainers image/tag có chủ đích, readiness đúng giao thức và timeout hữu hạn.
6. Tách lỗi provision (Docker/DB không ready) khỏi lỗi assertion nghiệp vụ.
7. Đo thời gian boot context, số context mới, độ trễ container và tổng job trước khi tối ưu.

**Không hy sinh ranh giới quan trọng chỉ để giảm vài giây CI.** Nên giảm sự trùng lặp không cần thiết, giữ một số full-context smoke/integration cases và nhiều slice cases tập trung.

## 15. Những lựa chọn sai thường gặp

### Sai lầm 1 — Dùng `@WebMvcTest` để “chứng minh DB lưu đơn”

Service trong slice thường bị mock hoặc thiếu; HTTP 201 chỉ đến từ mock response, không có row DB. **Sửa:** đổi mục tiêu thành controller contract, hoặc sử dụng context có service/repository/DB thật và assert persistence.

### Sai lầm 2 — Dùng `@DataJpaTest` rồi cho rằng HTTP endpoint hoạt động

JPA slice không tải controller, filter hay embedded HTTP server. **Sửa:** bổ sung full context/MockMvc hoặc RANDOM_PORT test phù hợp.

### Sai lầm 3 — Gọi mọi `@SpringBootTest` là end-to-end

Full context trong JVM không tự cung cấp broker/provider thật. HTTP MockMvc cũng không qua socket. **Sửa:** ghi rõ boundary thực và dependency bị thay; chỉ gọi E2E khi môi trường/bằng chứng tương xứng.

### Sai lầm 4 — Test JPA vô tình chuyển sang H2

Mapping/query tương thích H2 chưa chắc tương thích PostgreSQL production. **Sửa:** `@AutoConfigureTestDatabase(replace = NONE)` với datasource Testcontainers đúng, xác nhận migration và engine thực.

### Sai lầm 5 — Mock chính thành phần đang cần kiểm tra

Nếu mục tiêu là transaction của `OrdersService` mà `OrdersService` bị mock, test có thể pass không dùng transaction manager. **Sửa:** giữ SUT và dependency ở ranh giới cần kiểm chứng là thật; chỉ thay phần không thuộc mục tiêu.

### Sai lầm 6 — Chọn context quá nhỏ rồi thêm hàng loạt `@Import` để vá thiếu bean

Selected context lúc này khó đại diện cấu hình thật, lại phải tự mô phỏng rất nhiều auto-config. **Sửa:** cân nhắc full context hoặc thiết kế lại test thành các mục tiêu hẹp thực sự độc lập.

### Sai lầm 7 — Dùng rollback test để chứng minh server commit

Test-managed transaction có thể rollback mọi thứ sau test, tạo bằng chứng giả. **Sửa:** test commit/rollback trong boundary thực, sau đó query dữ liệu đã commit bằng connection/ngữ cảnh phù hợp.

### Sai lầm 8 — Thiếu security test setup rồi tắt filter để hết 403

Nếu security filter là mục tiêu, tắt toàn bộ filter đã loại phần cần kiểm tra. **Sửa:** dùng authentication/CSRF fixture và import config đúng; chỉ tắt filter khi chủ động giới hạn phạm vi ở mapping/validation khác.

### Sai lầm 9 — Dùng static Testcontainers per-class nhưng context cache qua class khác

Context có thể giữ datasource port của container đã dừng. **Sửa:** thống nhất lifecycle context/container, không giải quyết bằng sleep.

### Sai lầm 10 — CI chỉ chạy unit tests dù có full-context IT

Những bài test nặng có thể không được phát hiện vì task/source set hoặc tag filter. **Sửa:** cấu hình Gradle `integrationTest` hoặc Maven Failsafe, verify XML report có required testcases, không skipped.

## 16. Bài thực hành: chọn context cho sáu tình huống

**Bối cảnh:** dịch vụ đơn hàng Spring Boot có `OrdersController`, `OrdersService`, `OrderRepository` (PostgreSQL), `OutboxPublisher`, Kafka consumer cập nhật `order_projection`, và HTTP inventory provider được thay bằng WireMock trong test.

### Tình huống A — Controller từ chối JSON thiếu trường

**Mục tiêu:** gửi `POST /api/orders` thiếu `quantity` và assert 400 cùng field error. Không kiểm tra database.

**Đề xuất:** `@WebMvcTest(OrdersController.class)` + MockMvc, mock service ở boundary ngoài MVC; giữ validation/security như phạm vi yêu cầu. Không khởi động PostgreSQL chỉ vì app có repository.

### Tình huống B — Query JPA lọc đơn theo customer

**Mục tiêu:** trên PostgreSQL thật, query repository chỉ trả order thuộc customer hiện tại; test có dữ liệu hai customer.

**Đề xuất:** `@DataJpaTest` + PostgreSQL Testcontainers + `replace = NONE`. Seed hai customer, save/flush/clear rồi query và assert. Ghi rõ test không chứng minh controller.

### Tình huống C — Policy giá và thời gian

**Mục tiêu:** `PriceQuoteService` chọn đúng discount policy theo thời điểm cố định; không phụ thuộc web/DB.

**Đề xuất:** `@SpringJUnitConfig` với các beans cần thiết, inject fixed `Clock`. Assert kết quả, không khởi tạo toàn bộ application.

### Tình huống D — API lưu đơn và commit

**Mục tiêu:** POST thật trả 201 và tạo đúng một order trong PostgreSQL sau khi server phản hồi.

**Đề xuất:** `@SpringBootTest(RANDOM_PORT)` + TestRestTemplate + Testcontainers PostgreSQL, fixture đã commit, readback JDBC, cleanup theo requestId. Không đặt `@Transactional` trên test rồi dựa vào rollback.

### Tình huống E — Filter, controller, service, repository cùng ứng dụng

**Mục tiêu:** kiểm tra security/filter và service wiring với database nhưng không yêu cầu HTTP socket thật.

**Đề xuất:** `@SpringBootTest(MOCK)` + `@AutoConfigureMockMvc`, dùng datasource test thực và auth/CSRF fixture phù hợp. Khẳng định cả response và DB nếu đó là mục tiêu.

### Tình huống F — Consumer Kafka cập nhật projection

**Mục tiêu:** phát event vào Kafka thật, listener Spring xử lý và ghi projection trong PostgreSQL.

**Đề xuất:** context có listener, serializer/deserializer, Kafka và PostgreSQL thật; full context hoặc selective integration context nếu đủ đúng wiring. Dùng Testcontainers cho broker/DB, readiness cho listener và Awaitility assert projection; không chỉ verify mock `KafkaTemplate`.

### Câu hỏi mở rộng

1. Với mỗi tình huống, bean nào phải chạy **thật**? Bean nào có thể mock/stub?
2. Nếu đổi từ slice sang full context, bằng chứng nào mới xuất hiện và chi phí nào tăng?
3. Nếu giữ MockMvc nhưng chuyển `@WebMvcTest` sang `@SpringBootTest`, giới hạn HTTP socket có thay đổi không?
4. Khi dùng PostgreSQL Testcontainers, làm sao phát hiện test vô tình chuyển về embedded H2?
5. Test nào cần kiểm chứng transaction commit/rollback thực, và fixture phải dọn thế nào?
6. Trong CI, làm sao xác nhận tất cả integration tests cần thiết thực sự đã chạy, thay vì bị skip vì Docker hoặc tag?

**Tiêu chí đạt:** lựa chọn context phải đi từ assertion mong muốn, không phải từ sở thích annotation; mọi kết luận phải nêu được ranh giới thật/giả và cách quan sát hậu quả.

## 17. Checklist trước khi merge một integration test Spring

- [ ] Tên test và assertion xác định ranh giới nào cần chứng minh?
- [ ] Đã chọn slice, selective context hay full context dựa trên mục tiêu?
- [ ] Nếu `@WebMvcTest`, có hiểu service/repository nào bị mock hoặc không được nạp?
- [ ] Nếu `@DataJpaTest`, có dùng đúng database engine, migration và query thật?
- [ ] Nếu selective context, đã liệt kê đủ bean/configuration và giới hạn evidence?
- [ ] Nếu `@SpringBootTest(MOCK)` + MockMvc, không tuyên bố đã dùng HTTP socket thật?
- [ ] Nếu cần HTTP thật, đã dùng `RANDOM_PORT` và một HTTP client tới embedded server?
- [ ] Dependency ngoài như PostgreSQL/Kafka/provider đã được khai báo thật, mock hay HTTP stub?
- [ ] Assertions kiểm tra outcome trên response, DB, broker hoặc projection đúng mục tiêu?
- [ ] Có phân biệt transaction của JUnit với transaction service/server/consumer?
- [ ] Fixture đã commit trước lúc thread khác cần đọc, ID riêng và cleanup đúng scope?
- [ ] JPA test có flush/clear khi cần kiểm chứng query DB thay vì first-level cache?
- [ ] Context cache và Testcontainers lifecycle không tạo endpoint đã dừng?
- [ ] Security/filter configuration có được giữ khi đó là ranh giới mục tiêu?
- [ ] Các test chạy được riêng, trong suite và trong CI theo tag/task phù hợp?
- [ ] Có đọc JUnit XML để đảm bảo required tests không bị skip hoặc filter mất?
- [ ] Đã ghi giới hạn bằng chứng, rủi ro không được bao phủ và lý do chọn phạm vi?
- [ ] Khi test fail, có thể phân biệt setup/context failure với behavior assertion failure?

## 18. Câu hỏi tự kiểm tra

**1. `@WebMvcTest` có phải unit test thuần Java không?** Không hẳn. Nó dùng Spring MVC slice với các thành phần Spring thật trong phạm vi được tải, nhưng thường thay service bằng mock và không khởi động toàn app hay DB.

**2. `@DataJpaTest` kết nối PostgreSQL Testcontainers có được gọi là integration test không?** Có, nó kiểm tra JPA/repository và PostgreSQL thật trong phạm vi persistence; tuy nhiên không chứng minh HTTP/controller hoặc service workflow.

**3. Vì sao cần `@AutoConfigureTestDatabase(replace = NONE)` trong ví dụ JPA?** Để tránh cơ chế thay datasource bằng embedded test database làm thay đổi engine khi mục tiêu là PostgreSQL thật.

**4. `@SpringJUnitConfig` có tự động nạp toàn bộ auto-configuration của Spring Boot không?** Không. Nó sử dụng Spring TestContext theo config được khai báo; phải import/cung cấp các bean và infrastructure cần thiết.

**5. `@SpringBootTest(MOCK)` với MockMvc có gửi request qua socket HTTP thực không?** Không. Nó chạy MVC request trong test infrastructure cùng JVM, dù có thể dùng full application context.

**6. `@SpringBootTest(RANDOM_PORT)` có nghĩa mọi dependency ngoài như Kafka đều là thật không?** Không. Nó khởi động HTTP server và context; broker/provider vẫn phụ thuộc cấu hình và Testcontainers/stub được cung cấp.

**7. Vì sao `@DataJpaTest` rollback mặc định có thể làm test commit xanh giả?** Bởi rollback cuối test có thể do test-managed transaction, trong khi use case thật chưa được chứng minh tự commit/rollback đúng ranh giới.

**8. Nếu một controller slice trả 403, có nên tắt mọi security filter không?** Chỉ khi bạn chủ ý loại security khỏi phạm vi. Nếu test cần bảo vệ security, phải cấp authentication/CSRF fixture và cấu hình đúng.

**9. Tại sao hai test dùng cùng một full context annotation vẫn có thể khởi tạo hai context?** Vì cache key còn phụ thuộc classes, profiles, properties, overrides và các context customizers khác.

**10. Chọn slice hay full context có giải quyết được việc Testcontainers container dừng trước khi context cache ngừng dùng nó không?** Không. Cần thiết kế lifecycle container và Spring context nhất quán.

**11. Dùng `@MockitoBean KafkaTemplate` trong full context rồi verify send có chứng minh broker nhận event không?** Không. Nó chỉ chứng minh lời gọi mock; cần broker thật và probe/outcome phù hợp.

**12. Tiêu chí quan trọng nhất để chọn loại context là gì?** Những ranh giới phải thực sự vận hành để assertion có thể chứng minh hợp đồng mục tiêu, với chi phí và khả năng chẩn đoán hợp lý.

**Kết luận:** Lựa chọn **test slice, context chọn lọc hay full Spring Boot context** là quyết định về **phạm vi bằng chứng**, không chỉ về tốc độ test. Dùng slice khi kiểm chứng một tầng, context chọn lọc khi cần một cụm bean cụ thể, và full context khi yêu cầu wiring xuyên nhiều lớp; lựa chọn `MOCK` hay `RANDOM_PORT` theo nhu cầu HTTP thực. Kết hợp đúng PostgreSQL/Kafka Testcontainers, transaction boundary, fixture và CI verification để mỗi bài test trả lời chính xác điều nó được thiết kế chứng minh — không ít hơn và cũng không quá phạm vi thực tế.
