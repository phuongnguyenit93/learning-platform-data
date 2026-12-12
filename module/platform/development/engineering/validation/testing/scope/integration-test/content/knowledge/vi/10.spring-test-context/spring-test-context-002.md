# Khởi tạo context từ cấu hình có phạm vi rõ ràng

Khi dùng Spring TestContext, nhiều nhóm có thói quen đặt `@SpringBootTest` lên mọi lớp integration test vì “khởi động cả ứng dụng thì chắc chắn có đủ bean”. Cách đó có thể che giấu dependency không cần thiết, tăng thời gian chạy CI, làm một bài test repository phụ thuộc message broker hoặc cổng thanh toán, và khiến lỗi cấu hình khó khoanh vùng. Ở chiều ngược lại, nếu khởi tạo quá ít bean hoặc thay tất cả dependency bằng mock, bài test có thể xanh nhưng **không xác minh được tương tác thật** cần bảo vệ.

**Khởi tạo context từ cấu hình có phạm vi rõ ràng** là xác định trước đối tượng được kiểm thử và những ranh giới phải có implementation thật, rồi cấu hình Spring chỉ cung cấp những thành phần và thuộc tính cần thiết cho phạm vi đó. “Phạm vi” ở đây bao gồm **bean graph**, **profile/property**, **hạ tầng**, **vòng đời dữ liệu** và **mục tiêu assertion** — không chỉ là số lượng annotation trên test class.

Bài thuộc chương **Spring TestContext** của học phần `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`. Mục tiêu là thiết kế integration test xác minh tương tác giữa API, service, database, messaging và phụ thuộc bên ngoài bằng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu, sao cho chạy đáng tin trong CI.

## 1. Vì sao phạm vi ApplicationContext ảnh hưởng chất lượng test?

Xét ứng dụng đặt hàng có các thành phần sau:

```mermaid
flowchart LR
    HTTP["OrderController"] --> APP["OrderService"]
    APP --> REPO["OrderRepository"]
    REPO --> PG[("PostgreSQL")]
    APP --> PAY["PaymentGateway"]
    PAY --> EXT["Payment HTTP API"]
    APP --> OUT["OutboxWriter"]
    OUT --> PG
    OUT --> PUB["OutboxPublisher"]
    PUB --> MQ[("Message broker")]
    MQ --> CONS["InventoryConsumer"]
```

Ba mục tiêu test khác nhau:

- **Kiểm quy tắc service:** một đơn có `quantity = 0` bị từ chối. Có thể chỉ cần service và các collaborator có kiểm soát; không cần broker.
- **Kiểm API → service → PostgreSQL:** yêu cầu `POST /orders` phải lưu được đơn với schema thật. Cần Spring MVC, service, repository, migration và PostgreSQL. Có thể thay payment bằng một adapter được kiểm soát nếu payment không thuộc mục tiêu.
- **Kiểm outbox → broker → consumer:** cần producer, serializer, broker và consumer thật, cùng database nếu phải quan sát commit hoặc trạng thái nghiệp vụ.

Việc tất cả bài test dùng chung một `@SpringBootTest` rộng có những chi phí:

| Rủi ro | Biểu hiện |
|---|---|
| Quá nhiều bean không liên quan | Test khởi động chậm; chỉ một bean tích hợp bên ngoài lỗi làm nhiều bài test đỏ |
| Property khó kiểm soát | Test kết nối nhầm môi trường staging hoặc database của máy phát triển |
| Mock và stub rải rác | Không còn rõ đường đi nào là tương tác thật |
| Context cache phân mảnh | Các lớp khác nhau một annotation/property nhỏ tạo nhiều context riêng |
| Cấu hình của production vô tình bị vô hiệu | Test xanh vì security, migration hoặc messaging thật đã bị loại bỏ |
| Khó nhận biết phạm vi | Một assertion `HTTP 201` bị diễn giải sai thành “toàn bộ luồng thanh toán đã chạy” |

**Mục tiêu không phải làm context nhỏ nhất bằng mọi giá.** Mục tiêu là tạo context **nhỏ nhất đủ trung thực** với lỗi tích hợp cần phát hiện, rồi nêu rõ phần nào chưa được kiểm.

## 2. Spring TestContext thực sự làm gì?

Spring TestContext Framework cung cấp cơ chế liên kết lifecycle của framework test (như JUnit Jupiter) với `ApplicationContext`:

1. Xác định cấu hình context cần nạp.
2. Tạo hoặc tái sử dụng context từ cache khi thích hợp.
3. Chuẩn bị test instance và hỗ trợ dependency injection.
4. Áp dụng các `TestExecutionListener` liên quan, ví dụ quản lý transaction test.
5. Cho phép chạy từng test method, xử lý callback và dọn những phần thuộc lifecycle của test.
6. Đánh dấu context “dirty” nếu có yêu cầu tạo lại thay vì dùng cache.

```mermaid
sequenceDiagram
    participant J as JUnit Jupiter
    participant X as SpringExtension/TestContext
    participant C as ApplicationContext
    participant D as DB/Broker phụ thuộc
    J->>X: Chuẩn bị test instance
    X->>X: Xác định cấu hình + cache key
    alt Chưa có context tương thích trong cache
        X->>C: Tạo ApplicationContext
        C->>D: Khởi tạo kết nối cần thiết
        C-->>X: Context sẵn sàng
    else Context tương thích đã có
        X->>X: Lấy từ cache
    end
    X->>J: Inject các bean
    J->>C: Gọi service/controller qua test
    C->>D: Tương tác thật theo phạm vi test
    D-->>C: Kết quả
    C-->>J: Giá trị hoặc trạng thái
    J->>X: Kết thúc test method
```

Trong Spring Boot, `@SpringBootTest` tích hợp với TestContext và cơ chế tạo context của Spring Boot. JUnit có thể dùng `SpringExtension` thông qua meta-annotation trên những annotation hỗ trợ như `@SpringBootTest`; với Spring Framework thuần, `@SpringJUnitConfig` cũng kết hợp extension và cấu hình context.

Các khái niệm cần tách:

| Khái niệm | Vai trò | Không nên hiểu là |
|---|---|---|
| `ApplicationContext` | Registry của bean và cấu hình dependency injection | Một instance mới cho mọi test method |
| `SpringExtension` | Cầu nối lifecycle JUnit Jupiter và Spring TestContext | Công cụ tự khởi động database |
| `@ContextConfiguration` | Chỉ định cách và nguồn tạo context | Annotation tự bảo đảm integration test full-stack |
| `@SpringBootTest` | Khởi tạo Spring Boot context theo cấu hình ứng dụng | Tự động mở network HTTP server ở mọi chế độ |
| `@ActiveProfiles` | Chọn profile đang hoạt động cho context | Bằng chứng mọi bean đều dùng test endpoint |
| `@TestPropertySource` | Cấp properties riêng cho test | Phương tiện tạo database/broker thật |
| `@DynamicPropertySource` | Đăng ký property được tính động, phù hợp container | Cơ chế tự quản lý vòng đời container |
| `@DirtiesContext` | Báo context không còn tái sử dụng an toàn | Phương pháp mặc định để dọn record trong database |

## 3. Chọn nguồn cấu hình theo mục tiêu test

Trước khi viết annotation, trả lời bốn câu hỏi:

1. **Đầu vào và đầu ra cần quan sát là gì?** Gọi một service, gửi HTTP qua MockMvc hay nhận event từ broker?
2. **Bean nào bắt buộc là thật?** Controller, transaction manager, repository, HTTP client, serializer, consumer?
3. **Dependency nào được phép thay thế?** Một cổng thanh toán ngoài có thể dùng HTTP stub, nhưng repository không được mock khi đang kiểm constraint PostgreSQL.
4. **Nguồn cấu hình nào chịu trách nhiệm?** Cấu hình Spring nhỏ, Boot root configuration, test slice, profile và property động?

| Mục tiêu | Cấu hình khởi đầu hợp lý | Ranh giới được kiểm |
|---|---|---|
| Kiểm wiring và quy tắc tương tác vài bean | `@SpringJUnitConfig(classes = …)` | Dependency injection và tương tác giữa những bean được import |
| Kiểm MVC routing/binding/validation | `@WebMvcTest` với controller được chọn | Spring MVC slice; collaborator còn lại phải được cung cấp phù hợp |
| Kiểm JPA mapping/query với DB thật | `@DataJpaTest` + PostgreSQL Testcontainers | JPA/repository, schema và DB trong phạm vi slice |
| Kiểm API → service → repository → DB | `@SpringBootTest` + `@AutoConfigureMockMvc` + PostgreSQL | Application path thực qua MVC trong JVM |
| Kiểm HTTP server, filter và HTTP client network | `@SpringBootTest(webEnvironment = RANDOM_PORT)` | Embedded server chạy ở port thật |
| Kiểm producer → broker → consumer | Spring context chứa đúng producer/consumer + broker container | Messaging infrastructure và trạng thái downstream |
| Kiểm deployment/service discovery nhiều service | Stack đã deploy có kiểm soát | Network, config runtime, service-to-service |

Cách chọn không chỉ dựa vào tên annotation. Ví dụ, `@WebMvcTest` có thể khởi tạo nhiều thành phần web liên quan nhưng không cung cấp repository service thật theo mặc định; nếu đang kiểm API → PostgreSQL, dùng nó kèm mock repository không đạt mục tiêu dù vẫn là một Spring test hợp lệ.

## 4. Cấu hình context tối thiểu bằng `@SpringJUnitConfig`

Khi chỉ cần Spring Framework và một số bean rõ ràng, có thể khai báo `@Configuration` tường minh để không kích hoạt component scan toàn ứng dụng.

Ví dụ dưới đây dùng hai bean nhỏ, nhằm chứng minh tương tác và wiring qua context, **chưa phải test database integration**:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;

@SpringJUnitConfig(classes = OrderRulesContextIT.TestConfig.class)
class OrderRulesContextIT {

    @Autowired
    OrderRules rules;

    @Test
    void rejectsQuantityOutsideConfiguredLimit() {
        assertThat(rules.accepts(0)).isFalse();
        assertThat(rules.accepts(3)).isTrue();
        assertThat(rules.accepts(6)).isFalse();
    }

    @Configuration(proxyBeanMethods = false)
    static class TestConfig {
        @Bean
        OrderRules orderRules() {
            return new OrderRules(5);
        }
    }

    static class OrderRules {
        private final int maxItems;

        OrderRules(int maxItems) {
            this.maxItems = maxItems;
        }

        boolean accepts(int quantity) {
            return quantity > 0 && quantity <= maxItems;
        }
    }
}
```

Điểm quan trọng:

- `@SpringJUnitConfig` kết hợp `SpringExtension` với `@ContextConfiguration` cho JUnit Jupiter.
- `classes = …` xác định rõ nguồn bean trong context.
- Không cần `@SpringBootTest`, datasource hay broker vì không có ranh giới đó trong test.
- Tương tác thật giữa JUnit và Spring DI được kiểm, nhưng **không chứng minh** HTTP, SQL hoặc transaction.
- Có thể thay bean minh họa bằng adapter/service thật được import có chủ đích khi thiết kế một integration test lớp hẹp.

### 4.1. `@ContextConfiguration` và `@Import`

Có thể dùng `@ExtendWith(SpringExtension.class)` cùng `@ContextConfiguration(classes = …)`; `@SpringJUnitConfig` là dạng kết hợp thuận tiện.

```java
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.test.context.ContextConfiguration;
import org.springframework.test.context.junit.jupiter.SpringExtension;

@ExtendWith(SpringExtension.class)
@ContextConfiguration(classes = OrderRulesContextIT.TestConfig.class)
class ExplicitContextTest {
    // Các bean được tạo từ TestConfig.
}
```

Nếu test cần nhiều nhóm bean thật, có thể khai báo một `@Configuration` và dùng `@Import` để thêm bean/configuration cụ thể:

```java
@Configuration(proxyBeanMethods = false)
@Import({OrderRulesConfiguration.class, PricingAdapterConfiguration.class})
class SelectedComponentsConfig {
    // Không dùng @ComponentScan toàn module chỉ vì cần 2 nhóm bean.
}
```

Ở đây `OrderRulesConfiguration` và `PricingAdapterConfiguration` là các cấu hình giả định của hệ thống. `@Import` không tự “phát hiện đúng mọi phụ thuộc”: nếu thiếu bean bắt buộc, Spring sẽ báo lỗi khởi tạo, giúp lộ ra hợp đồng cấu hình chưa đầy đủ.

**Lưu ý:** với test của Spring Boot cần auto-configuration, JPA, migration hoặc MVC, khai báo `@ContextConfiguration` thuần mà thiếu bộ khởi tạo tương ứng có thể khiến những tính năng đó không hoạt động. Khi đó chọn test slice hoặc `@SpringBootTest` phù hợp thay vì vô tình xây lại toàn bộ Boot wiring bằng tay.

## 5. `@SpringBootTest`: chọn Boot root và web environment tường minh

`@SpringBootTest` phù hợp khi mục tiêu test liên quan nhiều lớp ứng dụng và cần Spring Boot auto-configuration thực tế. Một bước quan trọng để tránh nạp nhầm configuration là chỉ rõ **root configuration**.

Ví dụ:

```java
@SpringBootTest(
    classes = CheckoutApplication.class,
    webEnvironment = SpringBootTest.WebEnvironment.MOCK
)
@AutoConfigureMockMvc
@ActiveProfiles("it")
class OrderApiIntegrationIT {
    // ...
}
```

`CheckoutApplication` là class khởi động giả định của ứng dụng, thường có `@SpringBootApplication`. Việc truyền `classes = CheckoutApplication.class` giúp test nêu rõ entry point, nhưng **không làm component scan của root class tự nhiên nhỏ lại**. Nếu root class scan toàn bộ ứng dụng, context vẫn có thể chứa nhiều bean.

### 5.1. Bốn chế độ web environment

| Chế độ `@SpringBootTest` | Điều được tạo | Khi nên dùng |
|---|---|---|
| `MOCK` | Web application context mô phỏng cho phép test MVC trong process nếu có web stack | Test controller/filter/service qua MockMvc mà không cần socket HTTP |
| `RANDOM_PORT` | Khởi động embedded web server trên port khả dụng | Kiểm HTTP qua network loopback, client thực và transaction ở server thread |
| `DEFINED_PORT` | Khởi động embedded server theo port cấu hình | Chỉ khi cần port cố định và đã xử lý xung đột |
| `NONE` | Application context không có web environment | Test service/repository hoặc batch không cần HTTP stack |

`@AutoConfigureMockMvc` được dùng khi muốn test `MockMvc` với `@SpringBootTest`. `MOCK` không tự đồng nghĩa đã có bean `MockMvc` để inject trong mọi cấu hình.

**Cảnh báo transaction:** với `RANDOM_PORT`, request thường được xử lý ở thread/transaction server khác thread của test. `@Transactional` trên test **không tự rollback** thay đổi đã commit bởi server. Điều này rất quan trọng khi kết luận dữ liệu sạch sau mỗi method.

### 5.2. Nhìn rõ những gì bị loại và những gì vẫn chạy

Một test API → service → PostgreSQL có thể cần:

- Controller và converter của Spring MVC.
- Auth/filter thật nếu đó là một phần contract.
- Service và repository thật.
- Migration và transaction manager của PostgreSQL.
- Adapter thanh toán được kiểm soát tại ranh giới chưa nằm trong phạm vi.
- Producer/broker chỉ khi đang kiểm publish/consume.

Nếu root context chứa scheduler, consumer hoặc background publisher không thuộc mục tiêu, có thể cấu hình chúng **không hoạt động trong profile test** hoặc dùng context hẹp hơn, nhưng phải ghi rõ giới hạn. Không nên bật một property chung kiểu “disable everything” làm mất logic đang cần xác minh.

## 6. Test slice: phạm vi nhỏ nhưng phải giữ đúng ranh giới

Spring Boot cung cấp các test slice nhằm chỉ nạp phần cấu hình cần thiết cho một lớp chức năng.

### 6.1. `@WebMvcTest`

`@WebMvcTest(OrderController.class)` thường nạp MVC infrastructure, controller và những thành phần web liên quan. Nó không mặc định tạo đầy đủ service/repository/application beans. Nếu controller cần `OrderService`, test phải cung cấp collaborator theo một cách hợp lệ (ví dụ mock/override bean hoặc import cấu hình được chọn).

```java
@WebMvcTest(controllers = OrderController.class)
class OrderControllerContractTest {
    // Kiểm routing, JSON, validation, response status.
    // OrderService cần được cung cấp rõ ràng theo mục tiêu test.
}
```

Nếu mock toàn bộ service, đây chủ yếu là **web contract/slice test**, không phải kiểm chứng PostgreSQL. Nó hữu ích để nhận phản hồi nhanh, nhưng không thay thế test API → DB.

### 6.2. `@DataJpaTest`

`@DataJpaTest` phù hợp khi kiểm entity mapping, repository, query, database constraints và transaction ở tầng JPA. Cần chú ý hai mặc định có thể thay đổi ý nghĩa test:

1. Tùy các dependency/cấu hình, Boot có thể thay datasource bằng một embedded test database.
2. Các test dạng JPA slice thường được bọc transaction có rollback sau mỗi test.

Muốn chắc chắn kiểm PostgreSQL thật và không bị thay bằng in-memory database, có thể dùng:

```java
@DataJpaTest
@AutoConfigureTestDatabase(replace = AutoConfigureTestDatabase.Replace.NONE)
class OrderRepositoryPostgresIT {
    // Kết hợp connection properties của PostgreSQL Testcontainers.
}
```

`@AutoConfigureTestDatabase(replace = NONE)` chỉ ngăn datasource bị thay thế tự động; nó **không tạo PostgreSQL**. Cần cung cấp datasource/driver/migration từ Testcontainers hoặc môi trường kiểm thử đã kiểm soát.

Với mục tiêu kiểm commit thật hoặc side effect ngoài transaction, rollback tự động của slice có thể che lỗi chỉ xuất hiện lúc commit. Khi đó cần thiết kế test khác với transaction thực tế, hoặc kiểm bằng context/đường chạy phù hợp.

### 6.3. Chọn slice hay Boot full context?

| Câu hỏi | Nên thiên về slice | Nên thiên về full/selected integration context |
|---|---|---|
| Chỉ cần HTTP binding/validation? | Có, MVC slice | Khi phải xuyên tới DB/service thật |
| Chỉ cần JPA mapping/query? | Có, JPA slice với DB đúng engine | Khi cần service business transaction/callback |
| Cần nhiều auto-config beans và request path thật? | Thường không đủ | `@SpringBootTest` có phạm vi/adapter được mô tả |
| Cần gửi HTTP qua network? | MVC slice không kiểm mạng | `RANDOM_PORT` hoặc stack triển khai |
| Cần Kafka consumer xử lý event? | Web/JPA slice không đủ | Context chứa producer/consumer + broker thật |

“Slice” là một cách giảm phạm vi test, không phải tiêu chuẩn bắt buộc của mọi integration test.

## 7. Profile và properties: làm cho context tái lập được

### 7.1. `@ActiveProfiles` chọn cấu hình theo môi trường

Ví dụ:

```java
@ActiveProfiles("it")
@SpringBootTest(classes = CheckoutApplication.class)
class OrderServiceIT {
    // Context hoạt động với profile it.
}
```

Profile `it` có thể chọn bean và properties riêng, ví dụ một adapter thanh toán test, log level hoặc quy tắc migration. Nhưng chỉ có tên profile **không bảo đảm** datasource đã trỏ tới container test; phải kiểm property thực tế.

Một ví dụ file test profile (được trình bày để học, không tạo file ngoài bài):

```yaml
# src/test/resources/application-it.yml
spring:
  flyway:
    enabled: true
  jpa:
    hibernate:
      ddl-auto: validate

checkout:
  retry:
    max-attempts: 2
```

Trong ví dụ này, PostgreSQL URL sẽ được cung cấp động qua Testcontainers. Không đưa production password hoặc URL bí mật vào source code test.

### 7.2. `@TestPropertySource` áp dụng override riêng cho test

```java
@TestPropertySource(properties = {
    "checkout.retry.max-attempts=2",
    "checkout.order-expiry=PT10M"
})
class RetryPolicyIT {
    // ...
}
```

Property từ `@TestPropertySource` có mức ưu tiên cao trong TestContext so với nhiều nguồn cấu hình hệ thống thông thường. Tuy nhiên, đừng suy luận toàn bộ thứ tự override chỉ từ một ví dụ; Spring Boot còn các nguồn cấu hình test/command line khác và có thể thay đổi theo cách khởi tạo. Trong bài test, nên xác minh property đã được inject khi nó quyết định hành vi.

Nếu hai lớp có property khác nhau, chúng có thể **không tái sử dụng cùng cached context**, dù đều dùng một root `@SpringBootTest`. Đó là hệ quả bình thường của việc có cấu hình thực sự khác.

### 7.3. `@DynamicPropertySource` cho endpoint động

Testcontainers thường gán cổng host động. Dùng `@DynamicPropertySource` để kết nối Spring context đúng container:

```java
@DynamicPropertySource
static void registerDbProperties(DynamicPropertyRegistry registry) {
    registry.add("spring.datasource.url", postgres::getJdbcUrl);
    registry.add("spring.datasource.username", postgres::getUsername);
    registry.add("spring.datasource.password", postgres::getPassword);
}
```

Phương thức phải có chữ ký và vị trí phù hợp Spring TestContext, thông thường là `static`. Các supplier được dùng để lấy thông tin container, nên vòng đời container phải được thiết kế tương thích lúc Spring truy cập property. Dynamic properties có precedence cao hơn `@TestPropertySource`; do đó không nên vừa đăng ký JDBC URL động vừa kỳ vọng JDBC URL tĩnh ở `@TestPropertySource` ghi đè nó.

**Không hardcode `localhost:5432`** chỉ vì một lần chạy cục bộ thành công: test có thể vô tình dùng database của lập trình viên hoặc trùng cổng trên CI.

## 8. Ví dụ thực hành: context API → service → PostgreSQL

Giả sử hệ thống có Spring Boot root `CheckoutApplication`, endpoint `POST /api/orders` nhận JSON `customerId`, `sku`, `quantity`, trả `201 Created` với `id` là UUID; có repository thật `OrderRepository`. Mục tiêu test là xác minh request đi qua controller/service và dữ liệu được lưu trong PostgreSQL thật.

Đây là **khung tích hợp cần domain code hiện hữu**: các class `CheckoutApplication`, `OrderRepository` và endpoint phải được cung cấp bởi ứng dụng; migration/driver, security và adapter ngoài cũng phải có cấu hình phù hợp.

Dependency test tiêu biểu (ví dụ Testcontainers Java 1.x và Spring Boot được quản lý bằng BOM tương thích):

```kotlin
dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:postgresql")

    // Driver PostgreSQL phải có trong test runtime classpath.
    // Nếu dùng migration, thêm Flyway/Liquibase phù hợp.
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
```

Bài test:

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import java.util.UUID;

import com.jayway.jsonpath.JsonPath;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.context.TestPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest(
    classes = CheckoutApplication.class,
    webEnvironment = SpringBootTest.WebEnvironment.MOCK
)
@AutoConfigureMockMvc
@ActiveProfiles("it")
@TestPropertySource(properties = {
    "checkout.payment.mode=stub",
    "spring.jpa.open-in-view=false"
})
class OrderApiPostgresContextIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine")
                    .withDatabaseName("orders_it");

    @DynamicPropertySource
    static void database(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired
    MockMvc mvc;

    @Autowired
    OrderRepository orders;

    @Test
    void createOrderPersistsThroughSelectedContext() throws Exception {
        String customerId = "it-" + UUID.randomUUID();

        String request = """
            {
              "customerId": "%s",
              "sku": "book-01",
              "quantity": 2
            }
            """.formatted(customerId);

        var response = mvc.perform(post("/api/orders")
                    .contentType(MediaType.APPLICATION_JSON)
                    .content(request))
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.id").isNotEmpty())
                .andReturn();

        String id = JsonPath.read(
            response.getResponse().getContentAsString(), "$.id");

        var persisted = orders.findById(UUID.fromString(id));

        assertThat(persisted).isPresent();
        assertThat(persisted.orElseThrow().getCustomerId())
                .isEqualTo(customerId);
    }
}
```

### 8.1. Phạm vi đã được xác định ở đâu?

| Thành phần | Cấu hình chịu trách nhiệm |
|---|---|
| Root Boot context | `classes = CheckoutApplication.class` |
| Web stack không mở cổng HTTP | `webEnvironment = MOCK` |
| Khả năng dùng `MockMvc` | `@AutoConfigureMockMvc` |
| Test profile | `@ActiveProfiles("it")` |
| Policy adapter payment | Property `checkout.payment.mode=stub` — **chỉ có tác dụng nếu ứng dụng đã định nghĩa cơ chế chọn adapter** |
| PostgreSQL thật | `PostgreSQLContainer` |
| JDBC properties | `@DynamicPropertySource` |
| Entity/repository/transaction | Spring Boot/JPA hoặc Spring Data configuration thực của ứng dụng |
| Kết quả quan sát | `HTTP 201` và record đã lưu từ repository thật |

Property `checkout.payment.mode=stub` là **quy ước giả định** của ứng dụng, không phải property chuẩn của Spring Boot. Nó chỉ hữu ích khi code có điều kiện cấu hình được định nghĩa rõ và không làm giả hành vi mà test đang cần xác minh. Trong hệ thống thực tế, có thể chọn adapter qua bean configuration/`@Profile` hoặc một test bean tùy mục tiêu.

### 8.2. Test này chưa chứng minh gì?

- `MockMvc` không kiểm cổng TCP, TLS, reverse proxy hoặc HTTP client thực gọi vào embedded server.
- Không có assertion event/broker, nên không chứng minh đường messaging.
- Payment stub không chứng minh provider sandbox trả đúng response ngoài đời.
- Không tự động chứng minh race condition hoặc isolation khi nhiều request chạy song song.

Việc ghi rõ **ranh giới đã kiểm** và **ranh giới chưa kiểm** giúp tránh đánh giá độ phủ của một annotation vượt quá điều nó thật sự thực hiện.

## 9. Thay bean trong test: đúng ranh giới, không làm mất độ trung thực

Khi Spring context cần một dependency bên ngoài nhưng bài test không nhằm kiểm dependency đó, có thể cung cấp implementation thử nghiệm. Hai cách phổ biến:

1. **Fake/stub có hành vi xác định** tại interface rõ ràng, ví dụ `PaymentGateway`.
2. **Mock bean** tại ranh giới không phải đối tượng kiểm thử, ví dụ service phụ trợ trong MVC slice.

### 9.1. Cấu hình test bean qua `@TestConfiguration`

Spring Boot cung cấp `@TestConfiguration` để định nghĩa bean dành riêng cho test. Có thể import tường minh:

```java
@TestConfiguration(proxyBeanMethods = false)
class PaymentGatewayStubConfig {

    @Bean
    @Primary
    PaymentGateway paymentGateway() {
        return request -> PaymentResult.approved("stub-payment");
    }
}
```

Ví dụ này giả định interface `PaymentGateway` nhận một request và trả `PaymentResult`, đồng thời app cho phép bean thay thế theo cách cấu hình đã chọn. `@Primary` chỉ ưu tiên khi có **nhiều bean cùng type** trong dependency injection; nó không nhất thiết giải quyết xung đột bean name hoặc những trường hợp bean cần qualifier rõ ràng.

Một test có thể thêm `@Import(PaymentGatewayStubConfig.class)` nếu phù hợp. Nếu dùng một cấu hình test khác cho mỗi lớp, context cache key có thể khác nhau, gây nhiều lần startup. Đặt cấu hình test dùng chung ở phạm vi rõ ràng giúp tiết kiệm hơn mà không đánh mất tính dễ hiểu.

### 9.2. Mockito bean và tương thích phiên bản

Một số phiên bản Spring Boot hỗ trợ `@MockBean`, trong khi các phiên bản Spring Framework/Boot mới có cơ chế `@MockitoBean`. Tên annotation, deprecation và hỗ trợ phụ thuộc version. Trước khi chọn, kiểm version framework của dự án; **không mặc định có thể thay hai annotation qua lại mà không kiểm tra**.

Về mặt chiến lược:

- Ở MVC slice, mock service có thể phù hợp khi chỉ kiểm request binding và response.
- Ở integration test API → DB, mock `OrderRepository` sẽ bỏ mất ranh giới database mà test phải xác minh.
- Ở test HTTP client, mock phương thức `PaymentClient.pay()` bỏ mất serialization, HTTP status mapping và network; dùng HTTP stub qua giao thức thật phù hợp hơn.

Dù dùng mock hay fake, cần ghi rõ điều gì bị thay và vì sao. Một test được đặt tên `OrderDatabaseIT` nhưng mock repository là **mismatch giữa tên, mục tiêu và hành vi**.

## 10. Context cache: vì sao test toàn suite khác với chạy từng lớp?

Spring TestContext cache cho phép tái sử dụng `ApplicationContext` giữa các lớp test có cấu hình được coi là tương đương. Điều này có thể giảm đáng kể thời gian startup, nhưng cần hiểu ranh giới cache.

Những yếu tố tham gia xác định context có thể gồm:

- Cấu hình classes/locations và context loader.
- Active profiles.
- Test property sources hoặc inline test properties.
- Context initializers và context hierarchy.
- Context customizers, bao gồm cấu hình từ Boot test hoặc các cơ chế override bean/động.

Vì vậy, hai lớp cùng viết `@SpringBootTest` nhưng một lớp khác `@ActiveProfiles`, property hoặc cấu hình mock có thể không dùng chung context.

### 10.1. Cache context không có nghĩa cache database là an toàn

Context có thể chứa connection pool tới PostgreSQL container. Nếu Testcontainers/JUnit dừng container sau test class A mà Spring vẫn giữ cached context, class B được gán context đó có thể kết nối tới port không còn hoạt động:

```mermaid
sequenceDiagram
    participant A as Test Class A
    participant TC as PostgreSQL Container
    participant CACHE as Spring Context Cache
    participant B as Test Class B
    A->>TC: Start container trên mapped port X
    A->>CACHE: Tạo context có datasource port X
    A->>TC: Class A kết thúc -> Stop container
    B->>CACHE: Nhận cached context tương thích
    B->>CACHE: Datasource vẫn trỏ tới port X
    B-->>B: Connection failure nếu container đã dừng
```

Các cách xử lý:

- Thiết kế **vòng đời container tương thích với vòng đời context** mà nó phục vụ.
- Gom test dùng cùng cấu hình và container vào phạm vi được quản lý rõ.
- Khi dùng container cấp suite, quản lý shutdown, phiên bản và reset dữ liệu tường minh.
- Chỉ dùng `@DirtiesContext` để loại context khi có lý do; dùng tràn lan sẽ giảm hiệu quả cache.
- Khi test riêng xanh nhưng suite đỏ, kiểm lifetime của datasource/broker và cache trước khi tăng timeout.

**Đặc biệt với `@DynamicPropertySource`:** nếu các lớp con thừa kế cùng phương thức dynamic properties nhưng giá trị thực có thể thay đổi giữa các lớp, cần bảo đảm context được tạo lại phù hợp khi property cũ không còn hợp lệ. Tránh xem dynamic property supplier là cam kết rằng context sẽ tự đổi datasource khi container khác được cấp.

### 10.2. `@DirtiesContext` không phải cleanup fixture

`@DirtiesContext` đánh dấu context không thể tái sử dụng an toàn, nên nó có thể bị đóng và tạo lại khi cần. Nó **không** xóa tự động:

- Order đã commit trong PostgreSQL dùng chung.
- Message đã gửi vào broker.
- Redis key hoặc file do test tạo.
- Transaction do server thread/consumer riêng thực hiện.

Fixture và side effect phải có cleanup/isolation độc lập. Nếu chỉ để dọn một vài row sau test mà luôn làm dirty context, suite có thể chậm đáng kể nhưng dữ liệu vẫn còn.

## 11. Transaction và dữ liệu test trong context có phạm vi rõ

### 11.1. Transaction của test khác transaction nghiệp vụ

Trong Spring TestContext, các test được cấu hình transaction thích hợp có thể chạy bên trong **test-managed transaction** và rollback theo mặc định sau khi test method hoàn thành.

Điều đó thuận tiện khi kiểm JPA repository trong cùng transaction, nhưng không chứng minh rằng:

- Service sẽ commit đúng trên một HTTP request qua server thread độc lập.
- Side effect Kafka/HTTP đã được thu hồi khi DB rollback.
- Một thao tác `REQUIRES_NEW` sẽ rollback cùng test transaction.
- Dữ liệu được nhìn thấy bởi transaction khác trước hoặc sau commit.

**Nếu mục tiêu là kiểm thời điểm commit**, hãy để application transaction thực sự commit rồi quan sát dữ liệu ở transaction khác hoặc qua endpoint độc lập. `@Transactional` trên test có thể khiến một số event listener gắn với `AFTER_COMMIT` không chạy nếu transaction test luôn bị rollback.

### 11.2. Cô lập fixture theo phạm vi

| Tài nguyên | Chiến lược điển hình |
|---|---|
| PostgreSQL tables | UUID/key riêng cho test; query theo ownership; cleanup có thứ tự hoặc database/schema riêng |
| Kafka/RabbitMQ | Event/correlation ID riêng; topic/queue/group theo chính sách isolation |
| Redis | Prefix theo run/worker/test; không `FLUSHDB` trên instance dùng chung |
| HTTP stub | Stub mapping và request journal được reset theo từng test |
| File/object storage | Prefix path theo invocation; cleanup chỉ dữ liệu sở hữu |
| Scheduler/background task | Dừng/điều phối tác vụ trước khi cleanup state nếu có thể |

Ví dụ fixture theo nghiệp vụ:

```text
Given:
  customerId = it-<UUID mới>
  orderId chưa tồn tại trong database test
  payment adapter chỉ dùng stub theo contract của test

When:
  POST /api/orders với quantity=2

Then:
  HTTP 201
  order đã commit có customerId và quantity đúng
  không có bản ghi nào khác được tạo bởi cùng request ID

Cleanup:
  xóa dữ liệu thuộc test hoặc hủy database riêng;
  không dùng TRUNCATE toàn bảng trên môi trường dùng chung.
```

Khi chạy song song, đặt tên khác nhau thôi chưa đủ nếu test cùng thay đổi trạng thái toàn cục (schema, configuration, topic, static cache). Phải chọn cấp cô lập phù hợp, hoặc điều phối concurrency có chủ đích.

## 12. Context hierarchy: chỉ dùng khi có ranh giới thực sự

Spring TestContext hỗ trợ context hierarchy cho kiến trúc cần parent/child context, ví dụ một context chứa các bean nền tảng và một web context con chứa MVC components.

```text
Parent ApplicationContext
  ├─ DataSource, transaction manager (theo thiết kế)
  └─ Shared infrastructure bean
          |
          v
Child WebApplicationContext
  ├─ Controllers
  ├─ Handler mappings
  └─ Web-specific adapters
```

Phân cấp này có thể hữu ích khi ứng dụng thật cũng có nhiều context hoặc khi test cần tái sử dụng parent đúng ranh giới. Tuy nhiên, **không cần tạo context hierarchy chỉ để “tối ưu” mọi test Spring Boot**. Nó làm phức tạp inheritance, bean lookup và phạm vi cache/dirties, trong khi một test slice hoặc cấu hình tường minh thường dễ bảo trì hơn.

Tương tự, nhiều lớp test kế thừa một base test class có `@ContextConfiguration`, `@ActiveProfiles` hoặc `@TestPropertySource` cần chú ý cơ chế inheritance/merge của các annotation. Một lớp con thêm profile hoặc dynamic property khác có thể tạo context khác hoặc làm context cached không còn tương thích với container của lớp cha.

## 13. Chẩn đoán khi context không khởi động hoặc dùng sai cấu hình

| Triệu chứng | Giả thuyết nên kiểm | Cách tiếp cận |
|---|---|---|
| `NoSuchBeanDefinitionException` | Context hẹp không khai báo bean cần thiết | Xác định dependency graph và `@Import`/bean configuration cần thêm |
| `NoUniqueBeanDefinitionException` | Có nhiều bean cùng type, injection mơ hồ | Kiểm `@Qualifier`, `@Primary` và strategy override |
| `ApplicationContext` khởi động cực chậm | Component scan/auto-config nạp dependency không liên quan | Thu hẹp root config/test slice; kiểm log context |
| `@WebMvcTest` không có repository | Slice cố ý không nạp persistence | Dùng test khác khi mục tiêu là API → DB |
| `@DataJpaTest` dùng H2 thay vì PostgreSQL | Datasource bị auto-replace | `@AutoConfigureTestDatabase(replace = NONE)` và cấu hình PostgreSQL thật |
| Property thay nhưng test không đổi hành vi | Property override hoặc bean đã được tạo từ config khác | Kiểm property source, active profile, giá trị đã inject |
| Lỗi `Connection refused` trên CI | Datasource/broker endpoint sai, container chưa readiness | Dùng property động, mapped port/host đúng, chờ health |
| Test lớp B fail sau khi lớp A kết thúc | Cached context còn trỏ đến container đã dừng | Soát container lifetime và cache key |
| `@DirtiesContext` được dùng nhưng DB vẫn bẩn | Nó không dọn database | Cleanup/isolation riêng |
| Test xanh với fake nhưng deployment lỗi | Ranh giới thật chưa được kiểm | Bổ sung integration/contract/deployment test phù hợp |
| Test transaction xanh nhưng listener không chạy | Test rollback, không có commit thật | Viết test commit ở ranh giới thích hợp |
| CI suite có nhiều context tương tự | Profile/property/mock config bị phân mảnh | Chuẩn hóa cấu hình, tận dụng cache khi an toàn |

### 13.1. Quy trình debug tuần tự

1. **Xem nguyên nhân sâu nhất** trong exception khi load context, không chỉ đọc dòng “Failed to load ApplicationContext”.
2. Xác định test đang dùng `@SpringJUnitConfig`, slice hay `@SpringBootTest` và root class nào.
3. Kiểm các bean thật/mocks/stubs đang có và những bean test kỳ vọng nhưng chưa được nạp.
4. Kiểm active profile, property nguồn nào được ưu tiên và connection details thực.
5. Nếu có Testcontainers, xác minh image, startup, host, mapped port, container lifetime và readiness.
6. Nếu context cache đang hoạt động, xem test nào chia sẻ cấu hình và container đã còn sống hay không.
7. Nếu lỗi dữ liệu, kiểm transaction, isolation và cleanup sau method khác.
8. Chỉ sau khi xác định nguyên nhân mới thay cấu hình hoặc timeout; lưu log đủ để tái hiện.

## 14. Tối ưu cho CI mà không hy sinh ranh giới tích hợp

Cấu hình context có phạm vi rõ giúp chọn đúng **tầng phản hồi**:

| Tầng | Loại context | Khi chạy | Giá trị |
|---|---|---|---|
| Fast logic/wiring | `@SpringJUnitConfig` hoặc unit test không cần Spring | Mỗi commit | Phản hồi nhanh, lỗi dễ khoanh vùng |
| Web contract | `@WebMvcTest` | Mỗi PR | JSON, validation, routing, status |
| Persistence integration | `@DataJpaTest` + PostgreSQL container | Mỗi PR liên quan DB | Query, mapping, constraint/migration |
| API → DB integration | `@SpringBootTest` + MockMvc + PostgreSQL | Mỗi PR quan trọng | Hành vi qua nhiều lớp ứng dụng |
| Messaging integration | Context chứa producer/consumer + broker thật | PR hoặc pipeline liên quan | Serialization, publish/consume, retry |
| Deployed smoke | Hệ thống triển khai với network thật | Sau deploy | Cấu hình ingress, security và kết nối thực |

Tối ưu context không chỉ là giảm số bean:

- Chọn cùng profile/tuỳ chỉnh khi các test thật sự có cùng nhu cầu để sử dụng cache.
- Không tạo mock bean mới theo từng lớp nếu có một cấu hình ổn định có thể dùng chung.
- Chỉ dùng `@DirtiesContext` khi test sửa chính context/singleton theo cách không thể reset đúng.
- Cấp container một vòng đời tương thích với context và schema cần kiểm.
- Tạo fixture nhỏ, ID riêng; không load toàn bộ dataset production cho mỗi test.
- Dùng bounded polling cho xử lý bất đồng bộ thay vì ngủ cố định.
- Ghi p50/p95 startup context và suite duration, theo dõi flaky rate và số lần rerun.
- Không bỏ test PostgreSQL thực chỉ để thay bằng H2 nếu rủi ro nằm ở SQL dialect hoặc transaction của PostgreSQL.

Việc nhét mọi thứ vào một context rồi tận dụng cache có thể giảm startup nhưng tăng coupling và nhiễu từ dependency không liên quan. Cân đối **chi phí startup** với **khả năng chẩn đoán và độ trung thực**.

## 15. Bài thực hành: thiết kế ba context cho một tính năng

**Tình huống:** ứng dụng có `OrderController`, `OrderService`, `OrderRepository` dùng PostgreSQL, `PaymentGateway` qua HTTP và `OrderCreatedPublisher` qua broker. Nhóm muốn kiểm tính năng tạo đơn nhưng CI đang khởi động tất cả service cho mọi bài test.

Hãy thiết kế ba lớp test:

### A. Kiểm request validation

- Mục tiêu: `quantity = -1` trả mã lỗi theo API contract.
- Phạm vi: Spring MVC slice, controller và validation; collaborator được cung cấp theo contract.
- Không cần PostgreSQL hoặc broker trừ khi test phải chứng minh side effect không xảy ra.
- Assertion: HTTP status và field error phù hợp, không gọi bước nghiệp vụ nếu đầu vào không hợp lệ.

### B. Kiểm API → DB

- Mục tiêu: tạo đơn hợp lệ trả `201` và record được commit trong PostgreSQL.
- Phạm vi: `@SpringBootTest(classes = CheckoutApplication.class)`, `@AutoConfigureMockMvc`, PostgreSQL Testcontainers.
- Thanh toán chưa thuộc mục tiêu: adapter được kiểm soát theo contract.
- Assertion: HTTP response, entity persisted, constraint và trạng thái đúng.
- Isolation: customer ID/order ID riêng, cleanup theo ownership.

### C. Kiểm sự kiện sau commit

- Mục tiêu: `OrderCreated` chỉ được phát khi transaction lưu đơn hoàn tất theo cơ chế của hệ thống.
- Phạm vi: service, outbox/publisher, PostgreSQL và broker thật.
- Không chỉ mock `publish()`; cần quan sát event và transaction thực.
- Assertion: event hợp lệ tới broker sau commit; transaction rollback không tạo sự kiện tương ứng theo outbox/design; consumer side effect đúng nếu thuộc test.

Một bảng quyết định:

| Lớp test | Nguồn context | Bean thật bắt buộc | Phụ thuộc có thể thay | Điều không chứng minh |
|---|---|---|---|---|
| A | `@WebMvcTest` | Controller, MVC/validation | Service tùy mục tiêu | Persistence và broker |
| B | `@SpringBootTest` | API/service/repository/DB | Payment HTTP stub | Provider ngoài và consumer |
| C | Context tích hợp messaging đã chọn | DB/outbox/producer/broker (consumer khi cần) | Payment adapter nếu không liên quan | Toàn bộ network deployment |

### 15.1. Tự kiểm tra cấu hình khi thay đổi một annotation

Hãy trả lời:

1. Nếu chuyển B thành `@WebMvcTest` nhưng vẫn mock repository, bài test còn chứng minh dữ liệu đã commit không?
2. Nếu thêm `@Transactional` lên B, có vô tình che lỗi commit hoặc `AFTER_COMMIT` event không?
3. Nếu test B chạy riêng xanh nhưng chạy sau lớp A đỏ, context nào đang bị cache và container nào đã dừng?
4. Nếu thay `@DynamicPropertySource` bằng URL `localhost:5432`, rủi ro nào xuất hiện trên CI và máy phát triển?
5. Nếu cùng root config nhưng mỗi lớp có `@TestPropertySource` khác nhau, điều gì có thể xảy ra với context cache?
6. Nếu payment provider thật trả body sai schema nhưng B dùng fake gateway, cần thêm bài test ở ranh giới nào?

**Kết quả mong đợi:** mỗi lớp có thể mô tả bằng một câu “có những bean thật nào, những bean nào được thay, kết quả nào phải quan sát, và phụ thuộc ngoài được cấp bởi đâu”. Nếu không trả lời được, phạm vi context chưa đủ rõ.

## 16. Checklist trước khi hoàn tất integration test dùng Spring TestContext

- [ ] Đã xác định ranh giới nghiệp vụ/tương tác cần chứng minh.
- [ ] Đã chọn `@SpringJUnitConfig`, slice hay `@SpringBootTest` theo mục tiêu, không theo thói quen.
- [ ] Nguồn context và root class được chỉ định rõ khi cần.
- [ ] Các bean bắt buộc cho assertion là implementation thật.
- [ ] Mock/stub/fake chỉ nằm tại ranh giới được phép thay, có lý do rõ.
- [ ] Active profile, test property và dynamic properties có chủ sở hữu, tránh override mâu thuẫn.
- [ ] Database/broker container được cấp đúng runtime/version và connection details động.
- [ ] Web environment được chọn theo mục tiêu: MockMvc hay network HTTP thật.
- [ ] Test không hiểu nhầm rollback của test transaction là rollback mọi side effect.
- [ ] Spring context cache và vòng đời container có thể cùng tồn tại an toàn.
- [ ] `@DirtiesContext` không bị lạm dụng làm cleanup database.
- [ ] Fixture có ID riêng và phương án dọn dữ liệu sau commit/async.
- [ ] Test chạy riêng và chạy trong suite có kết quả nhất quán.
- [ ] JUnit/Gradle/Maven/CI chạy đúng nhóm test cần thiết, không bỏ qua test chỉ vì thiếu hạ tầng.
- [ ] Có log, correlation ID và dữ liệu chẩn đoán khi context, network hay transaction lỗi.
- [ ] Thời gian startup, flaky rate và độ phủ ranh giới thật được theo dõi theo thời gian.

## Kết luận

**Khởi tạo Spring TestContext từ cấu hình có phạm vi rõ ràng** giúp integration test vừa kiểm chứng được tương tác thật, vừa tránh phụ thuộc không cần thiết. Hãy xác định mục tiêu trước, chọn `@SpringJUnitConfig`, test slice hoặc `@SpringBootTest` tương ứng, quản lý profile/property động, rồi đảm bảo những bean và hạ tầng nằm trong ranh giới kiểm thử thật sự hoạt động. Context cache, transaction, Testcontainers và fixture phải có vòng đời tương thích; nếu không, test dễ xanh giả hoặc thất bại ngẫu nhiên khi chạy toàn suite. Khi phạm vi được thể hiện rõ ở cấu hình và assertion, nhóm phát triển có thể xây bộ kiểm thử API–service–database–messaging có khả năng chẩn đoán tốt, tái lập được và đủ ổn định để chạy thường xuyên trong CI.
