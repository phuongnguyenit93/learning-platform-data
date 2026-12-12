# @SpringBootTest và phạm vi cấu hình ứng dụng được nạp

Một integration test có thể chỉ cần xác minh `POST /api/orders` ghi đúng dữ liệu xuống PostgreSQL, nhưng khi đặt `@SpringBootTest` lên lớp test, ứng dụng có thể đồng thời khởi tạo HTTP client thanh toán, Kafka consumer, scheduler, cache và hàng loạt bean không liên quan. Bài test thất bại khi Kafka không chạy, dù điều đang cần kiểm tra chỉ là mapping và transaction của database. Ngược lại, nếu thay tất cả các collaborator bằng mock để khởi động nhanh, test có thể xanh nhưng không kiểm chứng tương tác thật.

**Vấn đề cốt lõi không phải là “`@SpringBootTest` nạp tất cả hay một phần” một cách tuyệt đối.** Annotation này khởi tạo một Spring Boot `ApplicationContext` từ **nguồn cấu hình được chọn**; các bean thực sự được nạp phụ thuộc vào component scan, imports, auto-configuration, conditional properties, profiles và các override của test.

Trong chương **Spring Boot và test slice** của học phần `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, bài viết hướng dẫn chọn phạm vi cấu hình để kiểm thử tích hợp giữa API, service, database, messaging và phụ thuộc bên ngoài. Các ví dụ sử dụng JUnit Jupiter, Spring TestContext, Testcontainers, fixture, transaction và chiến lược cô lập dữ liệu cho một bộ test ổn định trong CI.

**Sau bài học, người học cần:**

- Giải thích `@SpringBootTest` tìm và nạp cấu hình ứng dụng như thế nào.
- Phân biệt cấu hình root, component scan và auto-configuration với các thuộc tính của annotation.
- Chọn `webEnvironment`, test slice hoặc context riêng theo ranh giới muốn kiểm.
- Cấp thông tin PostgreSQL/broker từ Testcontainers mà không hardcode endpoint.
- Nhận biết khi context cache, test transaction hoặc mock làm mất ý nghĩa integration test.
- Tổ chức dữ liệu và pipeline để các test độc lập, có khả năng tái lập.

## 1. Hãy định nghĩa ranh giới test trước khi chọn annotation

Giả sử một ứng dụng xử lý đơn hàng:

```mermaid
flowchart LR
    CLIENT["HTTP client"] --> CTRL["OrderController"]
    CTRL --> SERVICE["OrderService"]
    SERVICE --> REPO["OrderRepository"]
    REPO --> DB[("PostgreSQL")]
    SERVICE --> PAY["PaymentGateway adapter"]
    PAY --> EXT["External payment HTTP"]
    SERVICE --> OUT["OutboxWriter"]
    OUT --> DB
    OUT --> PUB["Outbox publisher"]
    PUB --> BROKER[("Kafka / RabbitMQ")]
    BROKER --> CONSUMER["Inventory consumer"]
```

Không phải bài test nào cũng cần khởi tạo mọi thành phần của sơ đồ.

| Mục tiêu test | Những ranh giới phải thật | Thành phần có thể thay thế hoặc không nạp |
|---|---|---|
| Kiểm JSON, routing, validation | Spring MVC infrastructure và controller | Service, repository, broker nếu ngoài phạm vi |
| Kiểm tính toán trong `OrderService` | Service cùng collaborator thực sự liên quan | Network HTTP, database nếu logic hoàn toàn thuần |
| Kiểm API → service → PostgreSQL | MVC, service, repository, database engine, transaction/migration | Payment adapter bằng stub khi chưa kiểm payment |
| Kiểm HTTP client → payment contract | HTTP client thật, serialization/status mapping, HTTP stub qua socket | Database và broker nếu không liên quan |
| Kiểm outbox → broker → consumer | Transaction/outbox, serializer, broker, consumer, database đích | HTTP controller nếu không liên quan |
| Kiểm ingress, TLS, service discovery | Các service đã deploy và mạng/cấu hình tương ứng | Một số edge case dữ liệu có thể kiểm ở tầng thấp hơn |

**Nguyên tắc:** một bài test có giá trị khi nó giữ lại các phụ thuộc thật tại *ranh giới cần phát hiện lỗi*, đồng thời không vô tình phụ thuộc vào các hệ thống không thuộc ranh giới đó.

Đặt `@SpringBootTest` không tự làm cho bài test trở thành end-to-end test. Cần nhìn vào các bean, luồng thực thi và assertion. Ví dụ, khi repository là mock, bài test dùng full Spring context cũng không xác minh SQL, migration hay transaction PostgreSQL.

## 2. `@SpringBootTest` khởi tạo context từ đâu?

`@SpringBootTest` là annotation dành cho integration test dựa trên Spring Boot, tích hợp với Spring TestContext. Nó khởi tạo context sử dụng cơ chế Spring Boot, rồi cho phép JUnit inject các bean và thực thi test.

Trong một ứng dụng thường gặp:

```java
package com.example.checkout;

import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.SpringApplication;

@SpringBootApplication
public class CheckoutApplication {

    public static void main(String[] args) {
        SpringApplication.run(CheckoutApplication.class, args);
    }
}
```

`@SpringBootApplication` về cơ bản kết hợp các chức năng:

1. `@SpringBootConfiguration`: đánh dấu root cấu hình Spring Boot.
2. `@EnableAutoConfiguration`: kích hoạt auto-configuration theo dependency, properties và conditions.
3. `@ComponentScan`: tìm component trong package thích hợp theo quy tắc scan.

Chính các chức năng đó quyết định một phần lớn bean graph được tạo. Một test như:

```java
@SpringBootTest
class CheckoutContextIT {

    @Autowired
    OrderService orderService;
}
```

thường sử dụng cấu hình Boot tìm được thông qua package hierarchy của test class khi người viết không chỉ định `classes` tường minh. Boot tìm một lớp cấu hình `@SpringBootConfiguration` thích hợp bằng cách lần lên package tree trong các tình huống thông thường.

### 2.1. Đặt test trong package nào có thể làm thay đổi discovery

Một bố cục thường dùng:

```text
src/main/java/
  com/example/checkout/CheckoutApplication.java
  com/example/checkout/orders/OrderService.java
  com/example/checkout/payments/PaymentGateway.java

src/test/java/
  com/example/checkout/orders/OrderPersistenceIT.java
```

Với cấu trúc này, test ở package con thường có thể tìm root application ở package cha. Nhưng nếu đặt test ở package không liên quan, Boot có thể không tìm thấy cấu hình và báo lỗi kiểu “Unable to find a @SpringBootConfiguration”.

Đừng chữa lỗi discovery bằng cách tùy ý component scan cả classpath. Nêu rõ root class phù hợp hoặc sắp xếp package test nhất quán.

### 2.2. Chỉ định `classes` là chọn *nguồn cấu hình*, chưa chắc giới hạn bean graph

```java
@SpringBootTest(classes = CheckoutApplication.class)
class OrderPersistenceIT {
    // Dùng root CheckoutApplication được chỉ định tường minh.
}
```

Đoạn code trên làm rõ nguồn cấu hình, **nhưng vẫn có thể nạp toàn bộ các bean được component scan bởi `CheckoutApplication` và toàn bộ auto-configuration thỏa điều kiện**. Không thể suy ra rằng test chỉ chứa `OrderService` và `OrderRepository`.

Muốn thật sự thu hẹp context, cần chọn nguồn cấu hình hẹp hơn, dùng các test slice phù hợp, điều chỉnh các điều kiện cấu hình hoặc import các bean được chọn.

### 2.3. Cấu hình nằm trong test class cũng ảnh hưởng discovery

Spring Boot và Spring TestContext có quy ước đối với cấu hình lồng trong lớp test. Một class lồng có `@Configuration` có thể được dùng như nguồn cấu hình test; ngược lại, `@TestConfiguration` dành cho các bean hỗ trợ test và có hành vi discovery/combination phù hợp với mục đích test.

Nếu định nghĩa cấu hình lồng chỉ để thêm một fake bean, nên dùng `@TestConfiguration` và import rõ khi cần, thay vì vô tình thay root application configuration bằng `@Configuration` lồng. Điều này giúp tránh tình huống test tưởng đã nạp ứng dụng nhưng thực chất chỉ có vài bean tự định nghĩa.

## 3. Những thành phần nào được nạp vào context?

Một hình dung đơn giản:

```mermaid
flowchart TD
    A["@SpringBootTest"] --> B["Chọn root config: classes / discovery"]
    B --> C["Component scan / explicit @Import"]
    B --> D["@EnableAutoConfiguration"]
    E["Profiles + properties"] --> C
    E --> D
    C --> F["Bean definitions và conditions"]
    D --> F
    G["Test customizers / bean overrides"] --> F
    F --> H["ApplicationContext dùng trong test"]
    H --> I["Controller, service, repository, client, listener..."]
```

Các nguồn cấu hình quan trọng:

| Nguồn | Ảnh hưởng | Câu hỏi cần trả lời |
|---|---|---|
| Root `@SpringBootConfiguration` | Điểm bắt đầu tạo context | Test đang dùng đúng application root không? |
| `@ComponentScan` | Đăng ký stereotype components | Có nạp cả consumer/scheduler không cần thiết không? |
| `@Import` / `@Bean` | Nạp bean/config cụ thể | Có bean thật nào đang bị thay bằng fake không? |
| Auto-configuration | Tạo infrastructure theo classpath và conditions | Có tự tạo datasource, Kafka listener, security filter không? |
| `@Profile` / `@ConditionalOnProperty` | Bật/tắt bean theo môi trường | Profile test có làm mất đường đi cần kiểm không? |
| `@TestConfiguration` | Thêm cấu hình dành riêng cho test | Có được import đúng và không thay sai bean không? |
| Test-time bean overrides | Thay collaborator trong context | Có mock nhầm repository/producer đang là mục tiêu test không? |
| Resource/property sources | Định nghĩa endpoint, schema, retry, feature flag | Giá trị đang lấy từ test hay môi trường ngoài? |

**Không đánh giá phạm vi chỉ bằng số bean.** Một context có 200 bean nhưng không gọi network ngoài có thể ổn định hơn context 30 bean mà khởi tạo một Kafka consumer phụ thuộc staging; điều quan trọng là dependency và side effect được kiểm soát.

## 4. Các thuộc tính chính của `@SpringBootTest`

Một số thuộc tính có ảnh hưởng trực tiếp đến cách tạo context:

| Thuộc tính | Vai trò | Lưu ý |
|---|---|---|
| `classes` | Chỉ định cấu hình sẽ dùng để xây context | Không tự thu hẹp scan nếu chọn root rộng |
| `webEnvironment` | Chọn mô hình web context/server | `MOCK` khác `RANDOM_PORT` về network và transaction |
| `properties` / `value` | Đặt properties trực tiếp trên test | Có thể làm các lớp khác nhau không chia sẻ cached context |
| `args` | Cấp command-line arguments cho application trong test | Khác với annotation chỉ đặt environment property |
| `useMainMethod` | Quy định cách dùng phương thức `main` trong quá trình khởi động, ở các Boot version hỗ trợ | Chỉ cần khi hành vi `main` là một phần cấu hình cần kiểm |

Ví dụ:

```java
@SpringBootTest(
    classes = CheckoutApplication.class,
    webEnvironment = SpringBootTest.WebEnvironment.MOCK,
    properties = {
        "checkout.payment.mode=stub",
        "checkout.retry.max-attempts=2"
    }
)
@ActiveProfiles("it")
class CheckoutIntegrationIT {
    // ...
}
```

`checkout.payment.mode` là property **giả định của ứng dụng**, không phải property chuẩn của Spring Boot. Nó chỉ có tác dụng nếu code production/test configuration đã dùng property này để chọn adapter.

### 4.1. `webEnvironment = MOCK`

Đây là giá trị mặc định được dùng trong các tình huống web thông thường của `@SpringBootTest`. Với servlet web stack, nó tạo mock web environment và không mở một cổng server HTTP thực như `RANDOM_PORT`.

Kết hợp với `@AutoConfigureMockMvc`, test gửi request qua `MockMvc` tới Spring MVC infrastructure trong process:

```java
@SpringBootTest(
    classes = CheckoutApplication.class,
    webEnvironment = SpringBootTest.WebEnvironment.MOCK
)
@AutoConfigureMockMvc
class OrderApiMockMvcIT {

    @Autowired
    MockMvc mockMvc;
}
```

`MockMvc` giúp kiểm request mapping, JSON conversion, filter/handler, validation và service path được nạp trong context. Nó **không** kiểm cổng TCP, reverse proxy, TLS hoặc mọi hành vi riêng của HTTP server thật. Nếu dùng reactive stack, cần công cụ test tương ứng và chú ý các khác biệt giữa servlet/reactive.

### 4.2. `webEnvironment = RANDOM_PORT`

Ở chế độ này, Spring Boot khởi động embedded server trên cổng khả dụng; test có thể gửi HTTP qua network loopback.

```java
@SpringBootTest(
    classes = CheckoutApplication.class,
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class OrderApiHttpIT {

    @LocalServerPort
    int port;

    // Có thể dùng HTTP client/TestRestTemplate/WebTestClient phù hợp
    // để gửi request tới server tại port được cấp.
}
```

Import `@LocalServerPort` phụ thuộc phiên bản Spring Boot tương ứng. Các project dùng annotation/HTTP client khác cần chọn theo version và web stack.

**Khác biệt quan trọng:** request chạy trong server thread/transaction riêng; `@Transactional` trên test method thường không rollback được transaction server đã commit. Vì vậy fixture/cleanup phải được thiết kế như với một ứng dụng đang chạy thật.

### 4.3. `webEnvironment = DEFINED_PORT` và `NONE`

- **`DEFINED_PORT`** mở server ở cổng được cấu hình. Có thể phù hợp khi test bắt buộc dùng một port cố định, nhưng dễ xung đột giữa nhiều CI worker; nên ưu tiên `RANDOM_PORT` nếu không cần port cố định.
- **`NONE`** khởi tạo application context không có web environment. Phù hợp khi kiểm service, repository, batch hoặc application logic không cần HTTP stack.

| Mục tiêu | Chế độ nên cân nhắc | Điều không nên suy ra |
|---|---|---|
| Controller/service qua `MockMvc` | `MOCK` + `@AutoConfigureMockMvc` | Đã kiểm socket HTTP/TLS |
| HTTP client thật gọi embedded server | `RANDOM_PORT` | Tự động rollback DB sau test |
| Dịch vụ yêu cầu port định trước | `DEFINED_PORT` | Không có rủi ro port collision |
| Service/repository không cần web | `NONE` | Không có auto-configuration nào khác được tạo |

## 5. Khác biệt giữa `@SpringBootTest` và các test slice

Test slice chỉ khởi tạo một phần ứng dụng theo chức năng để giảm chi phí và làm rõ phạm vi. Slice không phải là một dạng `@SpringBootTest` “tự động nhỏ lại” bằng một thuộc tính; nó dùng tập annotation/auto-configuration phục vụ nhu cầu cụ thể.

| Annotation | Phạm vi thường gặp | Khi phù hợp |
|---|---|---|
| `@WebMvcTest` | MVC controller, converters, validation, filters và infrastructure liên quan | Contract HTTP/controller trong servlet stack |
| `@DataJpaTest` | JPA entities, repositories và thành phần persistence liên quan | Mapping, query, constraint ở tầng JPA |
| `@JdbcTest` | JDBC/JdbcTemplate infrastructure và test transaction theo slice | SQL/JDBC mapping |
| `@JsonTest` | JSON serialization/deserialization | Kiểm format DTO, Jackson module/config |
| `@RestClientTest` | Client-side REST components cùng HTTP stub support phù hợp | Contract với HTTP dependency |
| `@SpringBootTest` | Boot context theo root/configuration đã chọn | Tương tác qua nhiều lớp thật của ứng dụng |

Một slice thường **không khởi tạo toàn bộ service/repository**. Ví dụ:

```java
@WebMvcTest(OrderController.class)
class OrderControllerWebSliceTest {

    // Controller cùng web infrastructure được nạp.
    // OrderService cần được cung cấp qua cơ chế hợp lệ
    // như mock bean hoặc import cấu hình có chủ đích.
}
```

Khi `OrderService` bị mock, đây là test phù hợp để kiểm JSON/HTTP nhưng không chứng minh PostgreSQL constraint hay transaction.

### 5.1. `@DataJpaTest` và bẫy embedded database

`@DataJpaTest` hữu ích khi kiểm repository thật, nhưng tùy classpath/cấu hình Boot có thể thay datasource bằng embedded database. Nếu mục tiêu là **PostgreSQL-specific SQL**, hãy ngăn việc thay datasource ngoài ý muốn:

```java
@DataJpaTest
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE
)
class OrderRepositoryPostgresIT {
    // Cần cấu hình PostgreSQL thật (ví dụ Testcontainers)
    // và migration/schema phù hợp.
}
```

`replace = NONE` không tự khởi động PostgreSQL; nó chỉ yêu cầu cơ chế test không tự thay datasource. Cần có JDBC driver, endpoint được cấu hình và migration.

Các test persistence slice cũng thường được quản lý bởi test transaction rollback mặc định; muốn kiểm hành vi **sau commit** cần thiết kế riêng, không suy ra từ assertion chạy trong transaction chưa commit.

### 5.2. Đừng thay thế test tích hợp bằng việc nạp nhiều slice

Có thể có một web slice test kiểm HTTP 201 và một JPA slice test kiểm `save`, nhưng hai test đó chưa chắc phát hiện lỗi khi **service thực nối cả hai ranh giới**, ví dụ map sai một field trước khi lưu DB. Khi đó cần thêm một số bài `@SpringBootTest` với service/repository thật để bảo vệ đường đi xuyên lớp.

Đổi lại, không cần khởi động full context chỉ để kiểm mọi biến thể JSON sai kiểu; test slice giúp phản hồi nhanh hơn và xác định lỗi rõ hơn.

## 6. Ví dụ thực hành: API → service → PostgreSQL bằng `@SpringBootTest`

Giả sử ứng dụng có:

- `CheckoutApplication` là root Boot configuration.
- `POST /api/orders` nhận `customerId`, `sku`, `quantity` và trả `201 Created` với `id` UUID.
- `OrderController` gọi `OrderService` thật.
- `OrderService` ghi `OrderEntity` thông qua `OrderRepository`.
- Migration tạo schema và constraint trong PostgreSQL.
- Payment adapter có thể được cấu hình kiểm soát để không gọi provider thật.

Đây là **khung integration test minh họa**; những class domain/endpoints trên phải tồn tại trong project. Nếu ứng dụng yêu cầu authentication/security, test cần sử dụng chính sách bảo mật tương ứng, không vô hiệu hóa chỉ để có HTTP 201.

Một cấu hình dependency điển hình, với version do Spring Boot BOM/management phù hợp của project điều phối:

```kotlin
dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")

    // Tên artifact minh họa cho Testcontainers Java 1.x;
    // kiểm lại artifact/package nếu dự án dùng major version khác.
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:postgresql")

    // PostgreSQL JDBC driver cần có ở runtime của test/application.
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
```

Ví dụ lớp test:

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
    "checkout.payment.mode=stub"
})
class OrderApiPostgresIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine")
                    .withDatabaseName("orders_it");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired
    MockMvc mvc;

    @Autowired
    OrderRepository orderRepository;

    @Test
    void createsAndPersistsOrder() throws Exception {
        String customerId = "it-" + UUID.randomUUID();
        String request = """
            {
              "customerId": "%s",
              "sku": "book-01",
              "quantity": 2
            }
            """.formatted(customerId);

        var result = mvc.perform(post("/api/orders")
                    .contentType(MediaType.APPLICATION_JSON)
                    .content(request))
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.id").isNotEmpty())
                .andReturn();

        String id = JsonPath.read(
            result.getResponse().getContentAsString(), "$.id");

        var persisted = orderRepository.findById(
            UUID.fromString(id)
        );

        assertThat(persisted).isPresent();
        assertThat(persisted.orElseThrow().getCustomerId())
                .isEqualTo(customerId);
    }
}
```

### 6.1. Đường đi nào đã được kiểm?

```text
MockMvc request
    -> Spring MVC request mapping + conversion
    -> OrderController thật
    -> OrderService thật
    -> OrderRepository thật
    -> PostgreSQL thật trong Testcontainers
    -> đọc lại dữ liệu từ repository
```

Những giả định quan trọng:

- `checkout.payment.mode=stub` là property **riêng của ứng dụng giả định**; chỉ hoạt động khi code có bean configuration tương ứng. Không thể dùng property lạ để tự thay một payment gateway.
- `@SpringBootTest(classes = CheckoutApplication.class)` có thể tạo nhiều bean khác; phải kiểm các scheduler/consumer bị khởi động ngoài ý muốn.
- `@AutoConfigureMockMvc` không mở cổng server thật; muốn kiểm HTTP network thì dùng `RANDOM_PORT`.
- `@DynamicPropertySource` truyền URL/credential thực của PostgreSQL container, tránh kết nối nhầm database cá nhân.
- Với test đang xác minh commit, **không đặt `@Transactional` trên test chỉ để rollback dữ liệu** nếu việc đó làm sai mục tiêu. Dùng fixture/cơ chế cleanup thích hợp.

### 6.2. Điều chưa được khẳng định

Bài test trên không tự chứng minh:

- Cổng thanh toán ngoài trả đúng dữ liệu qua HTTP.
- Kafka broker hoặc inventory consumer xử lý event.
- TLS, reverse proxy, ingress và service discovery đúng khi triển khai.
- Race condition hay tính nhất quán khi nhiều request đồng thời.

Mỗi loại rủi ro cần một số bài integration/contract/deployment test ở ranh giới tương ứng. Đặt tên test và mô tả Given–When–Then phù hợp với **hành vi thực đã chạy**, không chỉ với annotation.

## 7. Muốn thu hẹp context thật sự: chọn test root riêng hoặc import có chủ đích

Nếu ứng dụng có hàng trăm bean, root `CheckoutApplication` quét toàn bộ module, thì truyền chính root đó vào `classes` **không tạo context hẹp**. Khi cần một Boot context nhỏ vẫn dùng auto-configuration, có thể khai báo root riêng dành cho test.

Ví dụ cấu trúc minh họa:

```java
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.context.annotation.Import;

@SpringBootConfiguration
@EnableAutoConfiguration
@Import({
    OrderService.class,
    JdbcOrderRepository.class,
    OrderTransactionConfiguration.class
})
class OrderPersistenceTestApplication {
    // Không khai báo @ComponentScan toàn ứng dụng.
    // Chỉ import các bean/config cần cho ranh giới đang kiểm.
}
```

Sau đó:

```java
@SpringBootTest(
    classes = OrderPersistenceTestApplication.class,
    webEnvironment = SpringBootTest.WebEnvironment.NONE
)
class SelectedOrderServiceIT {
    // ...
}
```

Các class `OrderService`, `JdbcOrderRepository` và `OrderTransactionConfiguration` là **tên giả định**. Nếu chúng cần bean khác, phải import/configure đầy đủ. Ngoài ra, `@EnableAutoConfiguration` vẫn có thể tạo nhiều bean infrastructure tùy classpath, properties và conditions; test root riêng giảm component scanning nhưng không có nghĩa chỉ tồn tại đúng ba bean. Không nên cấu hình exclude auto-configuration mù quáng rồi vô tình loại transaction manager hoặc message serialization cần kiểm.

### 7.1. Khi nào không nên tạo root test riêng?

Một root hẹp giúp giảm dependency nhưng có thể **lệch** cấu hình production nếu tự xây toàn bộ repository, transaction manager và mapping. Khi mục tiêu là kiểm auto-configuration của ứng dụng thật, hãy sử dụng root thực hoặc một test slice được Spring Boot hỗ trợ.

Quy tắc thực tiễn:

- **Component wiring hẹp:** cấu hình/import tường minh.
- **MVC/JPA/JSON chức năng hẹp:** ưu tiên test slice phù hợp.
- **Luồng nhiều tầng và Boot wiring thực:** `@SpringBootTest` từ application root.
- **Cấu hình triển khai/network:** test ở môi trường có các service được triển khai.

## 8. `@TestConfiguration`, bean override và giới hạn của mock

Một ứng dụng có thể cần payment gateway để khởi tạo `OrderService`, nhưng bài test chỉ nhằm kiểm PostgreSQL. Có thể thay adapter ở **ranh giới ngoài phạm vi** bằng một implementation có hành vi xác định.

Ví dụ cấu hình test:

```java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;

@TestConfiguration(proxyBeanMethods = false)
class PaymentStubConfiguration {

    @Bean
    @Primary
    PaymentGateway paymentGateway() {
        return request ->
            PaymentResult.approved("stub-payment-id");
    }
}
```

Import vào lớp test:

```java
@Import(PaymentStubConfiguration.class)
@SpringBootTest(classes = CheckoutApplication.class)
class OrderPersistenceWithStubIT {
    // ...
}
```

`PaymentGateway` và `PaymentResult` là interface/type ví dụ của ứng dụng. Cấu hình `@Primary` chỉ đặt ưu tiên injection khi có nhiều bean cùng type; nếu app có qualifier, bean name conflict hoặc điều kiện khác thì cần xử lý đúng cơ chế đó. Không nên copy cấu hình rồi giả định nó chắc chắn thay mọi implementation payment.

### 8.1. `@MockBean` và `@MockitoBean` phụ thuộc phiên bản

Một số phiên bản Spring Boot sử dụng `@MockBean` để thay bean trong context. Các dòng Spring Framework/Boot mới cung cấp `@MockitoBean`; API hỗ trợ và lộ trình deprecation khác nhau theo version. Hãy chọn annotation phù hợp với **phiên bản project thực tế**, không ghép các ví dụ từ hai major/framework version mà không kiểm tra.

Quan trọng hơn tên annotation là **nơi đặt mock**:

| Mock tại đâu? | Với mục tiêu API → PostgreSQL | Lý do |
|---|---|---|
| `OrderRepository` | Không phù hợp | Mất ranh giới SQL và transaction cần kiểm |
| `OrderService` | Không phù hợp | Mất luồng nghiệp vụ cần kiểm |
| `PaymentGateway` ngoài phạm vi | Có thể phù hợp | Tránh phụ thuộc provider thật, nếu không kiểm HTTP contract |
| Message publisher | Chỉ khi messaging ngoài phạm vi | Không dùng để tuyên bố đã kiểm broker |
| Clock/ID generator | Có thể phù hợp khi cần dữ liệu ổn định | Không xóa các behavior khác cần đo |

Mock/override thay đổi bean definitions và có thể ảnh hưởng **context cache key**. Rải cấu hình mock khác nhau theo từng lớp cũng làm nhiều context không thể dùng chung, khiến suite chậm hơn.

### 8.2. HTTP stub khác với mock method của HTTP client

Nếu đang kiểm lỗi status code, JSON response sai schema hoặc retry của payment API, hãy giữ **HTTP client thật** và dùng HTTP stub như WireMock/MockWebServer để trả response qua giao thức HTTP. Mock trực tiếp `PaymentClient.charge()` trả object hợp lệ sẽ bỏ qua serialization, URL, header và timeout — đúng cho unit test nhưng chưa đúng cho integration test ở ranh giới HTTP.

## 9. Profiles, properties và điều kiện nạp bean

Một `@SpringBootTest` có thể khác hoàn toàn về bean graph nếu profile/properties thay đổi.

```java
@ActiveProfiles("it")
@SpringBootTest(
    classes = CheckoutApplication.class,
    properties = {
        "checkout.outbox.enabled=true",
        "checkout.payment.mode=stub"
    }
)
class CheckoutProfileIT {
    // ...
}
```

Cần xác định:

- Bean nào mang `@Profile("it")` hoặc có conditional property.
- Có scheduler/consumer nào tự chạy khi context start hay không.
- Transaction manager và datasource có được khởi tạo theo đúng database hay không.
- Feature flags có làm mất nhánh code mà test muốn xác minh hay không.
- Các test khác nhau property có vô tình tạo nhiều context cache riêng hay không.

### 9.1. Property có thể đến từ nhiều nơi

| Nguồn | Ví dụ | Khi nên dùng |
|---|---|---|
| `application.yml` | Defaults dành cho ứng dụng | Cấu hình chung không nhạy cảm |
| `application-it.yml` | Retry policy, log level, feature flag test | Cấu hình test được version control |
| `@ActiveProfiles` | `it` | Chọn tập cấu hình/profile của context |
| `@SpringBootTest(properties = …)` | Property inline theo test class | Nhánh đặc thù của scenario |
| `@TestPropertySource` | Property hoặc file nguồn riêng của Spring test | Thay đổi có chủ đích, cần hiểu precedence |
| `@DynamicPropertySource` | JDBC URL/port được cấp lúc runtime | Testcontainers, HTTP stub port động |
| Environment/CI secret | Token sandbox/quyền truy cập | Thông tin nhạy cảm hoặc chạy theo job |

Không đưa token production hoặc connection string có mật khẩu thật vào nguồn test. Khi cần provider sandbox, lấy secret từ cơ chế CI được phép; không ghi nội dung token vào test report.

### 9.2. `@DynamicPropertySource` cho Testcontainers

```java
@DynamicPropertySource
static void properties(DynamicPropertyRegistry registry) {
    registry.add("spring.datasource.url", postgres::getJdbcUrl);
    registry.add("spring.datasource.username", postgres::getUsername);
    registry.add("spring.datasource.password", postgres::getPassword);
}
```

Các property được cấp động sẽ được Spring đọc khi dựng context; cơ chế này có precedence riêng trong Spring TestContext và thường cao hơn các nguồn test property thông thường. Không mong chờ một JDBC URL tĩnh ở file profile ghi đè nguồn động nếu đang dùng chúng song song mà không hiểu rõ thứ tự.

Một số phiên bản Spring Boot hỗ trợ `@ServiceConnection` kết hợp dependency Spring Boot Testcontainers để cung cấp connection details cho container được nhận diện:

```java
// Minh họa cho Spring Boot có hỗ trợ ServiceConnection:
// @Container
// @ServiceConnection
// static PostgreSQLContainer<?> postgres =
//         new PostgreSQLContainer<>("postgres:16-alpine");
```

Chọn `@DynamicPropertySource` hoặc service connection theo version/cấu hình ứng dụng và tránh hai nguồn cùng điều khiển một datasource mà không có chủ đích. `@ServiceConnection` không tự cấp mọi property tùy biến của application.

## 10. Component scan, auto-configuration và những side effect khi context start

Không phải mọi lỗi do `@SpringBootTest` đều xảy ra trong test method. Một số bean hành động **ngay khi context khởi tạo**:

- `@PostConstruct` hoặc callback khởi tạo thực hiện kết nối mạng.
- Scheduler được bật và xử lý job định kỳ.
- Kafka/Rabbit listener bắt đầu tiêu thụ message.
- ApplicationRunner/CommandLineRunner seed dữ liệu.
- Database migration chạy trước khi test bắt đầu.
- Cache warmer hoặc HTTP client kiểm tra dependency.
- Health check hoặc service discovery registration tạo network calls.

Do đó, dù method test chỉ gọi repository, root context rộng vẫn có thể tạo side effect ngoài phạm vi.

### 10.1. Kiểm soát bằng cách nào?

1. Ưu tiên **test slice hoặc context hẹp** nếu luồng cần kiểm không dùng các thành phần ngoài.
2. Nếu cần full root, dùng properties/bean conditions được định nghĩa rõ để chỉ vô hiệu những thành phần thực sự không thuộc mục tiêu.
3. Giữ thành phần thật khi nó thuộc ranh giới cần xác minh; ví dụ test consumer không nên tắt Kafka listener.
4. Chọn adapter test tại biên external service, không mock repository/transaction manager khi kiểm database.
5. Log bean/config quan trọng hoặc viết một số assertion kiểm đã nạp đúng implementation, tránh “xanh giả”.

**Không nên** thêm một cấu hình “disable-all-integrations=true” rồi vẫn gọi bài test là full integration test. Tên bài test phải phản ánh phạm vi thật được tạo.

## 11. Context cache: hiệu năng và rủi ro vòng đời container

Spring TestContext có cache các `ApplicationContext` có cấu hình tương thích. Cache giúp nhiều lớp test không phải khởi động application context lại liên tục.

Những yếu tố có thể ảnh hưởng cache key gồm:

- Root configuration classes/locations.
- Active profiles.
- Inline test properties và nguồn property tương ứng.
- Context initializers/customizers.
- Bean overrides/mocks trong test.
- Context hierarchy và cấu hình khác mà framework xem là đặc trưng context.

Khi hai test cùng `@SpringBootTest` nhưng khác profile hoặc mock definitions, chúng có thể không chia sẻ context. Ngược lại, test tưởng dùng hạ tầng khác nhau nhưng vẫn nhận **cached context** nếu cấu hình được framework coi là tương thích.

### 11.1. Lỗi giữa `@Container static` và cached Spring context

Xét hai lớp test cùng dùng configuration tương thích:

```mermaid
sequenceDiagram
    participant A as Test Class A
    participant PG as PostgreSQL Container
    participant CACHE as Spring Context Cache
    participant B as Test Class B
    A->>PG: Start container tại mapped port 32xxx
    A->>CACHE: Tạo context/DataSource dùng port 32xxx
    A->>PG: Test class kết thúc; container dừng
    B->>CACHE: Nhận context được cache
    B->>CACHE: DataSource còn trỏ tới port 32xxx
    B-->>B: Connection refused hoặc timeout
```

Với JUnit Jupiter Testcontainers extension, container `@Container static` thường có vòng đời **một test class**. Trong khi đó Spring context có thể sống trong cache qua nhiều class. Điều này có thể gây lỗi khi chạy cả suite nhưng không xảy ra lúc chạy riêng.

Giải pháp là chọn một mô hình vòng đời thống nhất:

- Container cấp class và context không bị dùng lại sau khi container dừng.
- Container cấp suite/nhóm test với lifecycle do code quản lý rõ, phù hợp context cache.
- Làm mới context khi giá trị connection details đã đổi và cached context không còn hợp lệ.
- Chỉ dùng `@DirtiesContext` khi thật sự cần, vì nó làm tăng thời gian khởi tạo và không dọn dữ liệu ngoài context.

Nếu nhiều test dùng chung container, phải reset fixture và cô lập key/transaction thích hợp. **Container tồn tại lâu hơn không đồng nghĩa dữ liệu tự sạch hơn.**

### 11.2. `@DirtiesContext` không dọn database

`@DirtiesContext` yêu cầu Spring TestContext bỏ hoặc đóng context theo thời điểm được chỉ định. Nó không tự xóa:

- Order đã commit trong PostgreSQL.
- Message trong Kafka/RabbitMQ.
- Redis keys hoặc object storage.
- HTTP request đã gửi tới provider.
- Transaction độc lập do consumer/scheduler thực hiện.

Cleanup và isolation phải được quản lý riêng, ngay cả khi context được tạo mới cho mỗi class.

## 12. Transaction: `@Transactional` trên test không phải lời hứa rollback toàn bộ

Spring TestContext có thể mở **test-managed transaction** và rollback sau test method nếu test được cấu hình `@Transactional` trong điều kiện thích hợp.

Điều đó có thể phù hợp với repository/JPA slice test, nhưng cần phân biệt:

| Tình huống | Có thể rollback bởi transaction của test? | Điều cần kiểm |
|---|---|---|
| Test gọi repository trong cùng thread/transaction | Thường có | Flush/constraint và state sau test |
| `MockMvc` gọi application logic đồng bộ trong cùng thread | Có thể tham gia transaction test, tùy cấu hình | Test có chứng minh commit thật không? |
| `RANDOM_PORT`, server thread xử lý request | Không tự động | Dữ liệu đã commit cần cleanup riêng |
| Service dùng `REQUIRES_NEW` | Có thể commit riêng | Transaction boundary và dữ liệu cuối |
| Kafka consumer/`@Async` xử lý message | Không tự động | Side effect và transaction của worker |
| HTTP request ra payment stub/provider | Không | Provider/stub state và retry |
| Outbox listener kích hoạt sau commit | Test rollback có thể khiến callback không chạy | Kiểm riêng hành vi sau commit |

Nếu bài test cần chứng minh **`@TransactionalEventListener(AFTER_COMMIT)` hoặc transactional outbox**, không nên đặt test trong một transaction luôn rollback rồi kết luận không có event là đúng. Cần tạo commit thật và quan sát sự kiện/trạng thái ở transaction/consumer phù hợp.

### 12.1. Cô lập dữ liệu không chỉ bằng rollback

Một fixture tốt có:

- UUID/correlation ID riêng cho từng test invocation.
- Database/schema hoặc resource riêng khi cần.
- Query và cleanup **theo ownership** thay vì `TRUNCATE` tài nguyên dùng chung.
- Chờ xử lý async với timeout hữu hạn trước khi cleanup.
- Key idempotency được dùng lại **trong cùng kịch bản retry**, nhưng khác với các request logic độc lập.
- Cơ chế cleanup cho job bị hủy hoặc container test bị mất.

Ví dụ:

```text
Given:
  customerId = it-<UUID>
  requestId = <UUID> riêng
  database đã migration trên PostgreSQL Testcontainers

When:
  POST /api/orders, quantity=2

Then:
  HTTP 201
  order đã commit với customerId/requestId của test
  nếu có outbox assertion: đúng một outbox event của requestId

Cleanup:
  xóa các row và side effect thuộc requestId của test
  hoặc hủy database/container riêng theo vòng đời
```

Khi nhiều CI worker chạy song song trên database/broker dùng chung, `SELECT COUNT(*) FROM orders` dễ bị nhiễu bởi dữ liệu worker khác. Nên query theo ID/tenant/test scope hoặc dùng tài nguyên hoàn toàn riêng nếu cần đo aggregate.

## 13. `@SpringBootTest` kết hợp messaging và HTTP dependency

Một context Boot rộng có thể khởi tạo listener và client thật. Trước khi quyết định thay bằng fake, cần phân biệt ranh giới cần kiểm.

### 13.1. Producer/consumer với broker thật

Khi mục tiêu là kiểm publish/consume:

1. Khởi tạo broker tương thích qua Testcontainers hoặc môi trường kiểm thử được kiểm soát.
2. Cấp bootstrap servers/AMQP endpoint động từ container cho Spring context.
3. Bật producer, serializer, listener và consumer thực sự liên quan.
4. Phát message với `eventId` và `correlationId` riêng.
5. Đợi trạng thái cuối ở database hoặc observable của consumer.
6. Kiểm duplicate, retry và dead-letter flow nếu contract yêu cầu.

Ví dụ assertion asynchronous theo ý tưởng:

```java
// Sau khi publish OrderCreated có orderId riêng:
await()
    .atMost(Duration.ofSeconds(15))
    .untilAsserted(() ->
        assertThat(
            reservationRepository.existsByOrderId(orderId)
        ).isTrue()
    );
```

Đoạn này cần Awaitility và các bean/fixture có trong hệ thống; 15 giây là minh họa, phải hiệu chỉnh theo CI. **Không dùng Thread.sleep cố định** để “đợi may mắn” khi consumer xử lý không đồng bộ.

### 13.2. HTTP dependency qua stub

Với HTTP client thanh toán, giữ client thật nếu muốn kiểm:

- URL, method, header và body serialization.
- Response status mapping.
- Timeout, retry và idempotency.
- JSON thiếu field, sai kiểu hoặc giá trị mặc định.
- Không đánh dấu `PAID` khi provider trả response lỗi.

Có thể sử dụng WireMock/MockWebServer trên port động, cấp base URL qua property test/dynamic property. Một mock ở cấp method trả `PaymentResult.approved()` có thể đúng cho unit test nhưng không kiểm HTTP protocol.

### 13.3. Đừng “full stack” mọi tình huống

Khi kiểm `@SpringBootTest` API → PostgreSQL, có thể để messaging ngoài phạm vi nếu business path đó không cần khẳng định event. Khi kiểm broker, không cần khởi động cả web server. Cách chia test như vậy thường ít flaky hơn, báo lỗi rõ ràng hơn và giảm thời gian chạy CI.

## 14. Chẩn đoán khi context khác với dự kiến

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Không tìm thấy `@SpringBootConfiguration` | Test nằm ngoài package hierarchy thích hợp hoặc chưa chỉ định root | Kiểm package và `classes` |
| Nạp root nhưng thiếu bean quan trọng | Bean bị profile/condition loại hoặc scan/import chưa đúng | Kiểm profile, condition, configuration và bean graph |
| `NoUniqueBeanDefinitionException` | Có nhiều bean cùng type | Xem qualifier, bean name, `@Primary`/override |
| `@WebMvcTest` thiếu repository | Slice chỉ nạp web components | Chuyển sang integration context khi cần DB |
| `@DataJpaTest` chạy H2 thay PostgreSQL | Datasource bị auto-replace | Kiểm `@AutoConfigureTestDatabase(replace = NONE)` và datasource |
| Test xanh nhưng payment provider ngoài lỗi | Test đang dùng fake/method mock | Bổ sung HTTP contract/sandbox test |
| Test fail khi Kafka không chạy dù chỉ kiểm JPA | Root khởi tạo listener/bean không liên quan | Test slice/context hẹp hoặc conditions rõ |
| `Connection refused` tới PostgreSQL trong CI | URL hardcode, container chưa sẵn sàng hoặc đã dừng | Kiểm JDBC URL động, readiness/lifetime |
| Chạy một lớp xanh, cả suite đỏ | Context cache dùng endpoint container đã dừng hoặc fixture trùng | Kiểm cache và vòng đời tài nguyên |
| Transaction test không phát sự kiện `AFTER_COMMIT` | Test rollback thay vì commit | Kiểm transaction boundary bằng test phù hợp |
| Test từ `RANDOM_PORT` để lại dữ liệu | Server commit ngoài test transaction | Dùng cleanup/DB riêng |
| CI quá chậm khi nhiều lớp chạy | Context variants do profile/mock/props khác nhau | Chuẩn hóa cấu hình khi an toàn, đo startup |
| `@DirtiesContext` dùng nhưng data vẫn còn | Annotation không xóa DB/broker | Cleanup state riêng theo ownership |

**Quy trình debug có thứ tự:**

1. Xác nhận test đang dùng `@SpringBootTest` với root và web environment nào.
2. Xem exception gốc của `Failed to load ApplicationContext`, không chỉ dòng wrapper.
3. Kiểm profiles/properties và conditions có bật đúng bean hay không.
4. Kiểm bean nào bị thay bằng mock/fake; đối chiếu với ranh giới cần kiểm.
5. Nếu có database/broker, xác minh container runtime, readiness, host/mapped port và schema.
6. Kiểm context cache/lifecycle khi lỗi chỉ xuất hiện khi chạy nhiều class.
7. Kiểm transaction, fixture và side effect khi assertion về dữ liệu sai.
8. Không tăng timeout hoặc thêm mock khi chưa xác định nguyên nhân.

## 15. Chiến lược chạy `@SpringBootTest` trong CI

Một pipeline tốt không cần ép mọi test dùng một context. Thay vào đó, phân tầng theo giá trị và chi phí:

| Tầng | Kiểu test | Phạm vi/hạ tầng | Nhịp chạy gợi ý |
|---|---|---|---|
| Fast unit/bean | Unit hoặc Spring context chọn ít bean | Không cần hạ tầng ngoài | Mỗi commit |
| Web/JSON contract | `@WebMvcTest`, `@JsonTest` | Web/serialization slice | Mỗi PR |
| Persistence integration | `@DataJpaTest` + PostgreSQL | Engine/constraint/migration thật | Mỗi PR |
| API → DB integration | `@SpringBootTest` + MockMvc + PostgreSQL | Controller/service/repository/DB | Mỗi PR ở luồng quan trọng |
| Messaging integration | Context chọn producer/consumer + broker | Broker thật, async side effect | PR liên quan hoặc pipeline integration |
| Deployment smoke | Các service đã triển khai | Network/TLS/service discovery | Sau deploy |

Các nguyên tắc vận hành:

- Đo thời gian startup context và suite, nhất là p50/p95 thay vì đo cảm tính.
- Giữ cấu hình context giống nhau **khi ranh giới và điều kiện test thực sự giống nhau** để tận dụng cache.
- Không khởi tạo broker cho mọi test validation nếu broker không nằm trong mục tiêu.
- Pin image/container version tương thích và chạy migration thật ở test DB.
- Dùng fixture độc lập và chờ xử lý async theo điều kiện cuối.
- Không bật container reuse trong CI chỉ để giảm thời gian nếu không có chiến lược reset/ownership rõ.
- Thu log, test reports, container diagnostics trước khi cleanup.
- Chạy các nhóm cần Docker trên runner có quyền/container runtime phù hợp; thiếu hạ tầng phải báo lỗi rõ, không âm thầm bỏ test.

## 16. Bài tập: ba phạm vi context cho cùng một nghiệp vụ

**Tình huống:** Checkout API có yêu cầu tạo đơn, lưu PostgreSQL, gọi payment adapter và phát `OrderCreated` sau commit. Hiện tất cả test dùng `@SpringBootTest` từ root application; CI khởi động Kafka và payment mock cho cả các test kiểm JSON.

### Yêu cầu thiết kế

Tạo ba nhóm test:

**Nhóm A — Web contract:**

- Dùng `@WebMvcTest(OrderController.class)`.
- Kiểm JSON thiếu `quantity` hoặc sai kiểu trả mã lỗi theo API contract.
- Controller và validation thật; service có collaborator được cấu hình đúng cho web slice.
- Không khởi động PostgreSQL/Kafka chỉ để test binding.

**Nhóm B — API → DB integration:**

- Dùng `@SpringBootTest(classes = CheckoutApplication.class, webEnvironment = MOCK)` và `@AutoConfigureMockMvc`.
- PostgreSQL thật qua Testcontainers; migration chạy trước assertions.
- OrderService và repository thật; payment adapter được kiểm soát vì chưa thuộc mục tiêu.
- Assert HTTP response **và** dữ liệu committed, không chỉ verify mock.

**Nhóm C — Outbox → messaging:**

- Context chứa outbox/publisher, broker và consumer thật liên quan.
- Tạo event với correlation ID riêng; xác minh event được gửi sau commit.
- Thử rollback transaction và duplicate delivery theo contract.
- Không khởi động HTTP server nếu mục tiêu không cần HTTP.

Bảng kết quả mong đợi:

| Nhóm | Annotation/nguồn context | Các bean thật quan trọng | Điều chưa được kiểm |
|---|---|---|---|
| A | `@WebMvcTest` | MVC, controller, converters/validation | Repository transaction và broker |
| B | `@SpringBootTest` + MockMvc | MVC, service, repository, PostgreSQL | HTTP provider thật, consumer broker |
| C | Context tích hợp messaging có phạm vi rõ | Outbox, publisher, broker, consumer/DB đích | Full network deployment nếu không chạy stack |

### 16.1. Một kịch bản tự kiểm

Sau khi thiết kế, trả lời:

1. Nếu test B chuyển thành `@WebMvcTest` và repository bị mock, còn kiểm PostgreSQL constraint được không?
2. Nếu thêm `@SpringBootTest(classes = CheckoutApplication.class)`, liệu Spring Boot có tự ngừng scan package payments không?
3. Nếu test B có `@Transactional` trên method, có còn kiểm chính xác behavior `AFTER_COMMIT` không?
4. Nếu hai class dùng cùng cached context nhưng container của class thứ nhất đã dừng, điều gì xảy ra?
5. Nếu test C bật listener thật nhưng dùng chung Kafka topic/group với worker khác, cần làm gì để cô lập?
6. Nếu test A chạy nhanh còn B chậm, nên tối ưu phần nào trước khi quyết định bỏ PostgreSQL thật?
7. Nếu `@SpringBootTest(properties = "checkout.payment.mode=stub")` không có code nào đọc property ấy, nó thay thế payment adapter được không?

Một thiết kế tốt có thể mô tả cho từng nhóm: **mục tiêu, nguồn context, bean thật, dependency được thay, dữ liệu sở hữu và assertion ở ranh giới cuối**.

## 17. Checklist trước khi chốt bài integration test

- [ ] Đã định nghĩa lỗi/tương tác thật cần phát hiện.
- [ ] Biết `@SpringBootTest` đang dùng root class từ `classes` hay từ configuration discovery.
- [ ] Đã xem phạm vi component scan, imports, auto-configuration và conditional beans.
- [ ] Không hiểu nhầm `classes = Application.class` là tự thu hẹp toàn bộ bean graph.
- [ ] Đã chọn `MOCK`, `RANDOM_PORT`, `DEFINED_PORT` hoặc `NONE` phù hợp mục tiêu.
- [ ] Khi dùng `MockMvc`, không tuyên bố đã kiểm TCP/TLS/reverse proxy.
- [ ] Test slice được dùng khi chỉ cần MVC/JPA/JSON/HTTP client ở phạm vi hẹp.
- [ ] Repository/service/consumer cần kiểm thật không bị mock vô ý.
- [ ] Profile/property/bean override có chủ sở hữu rõ, không tạo xung đột không giải thích được.
- [ ] Container PostgreSQL/broker dùng connection details động, không hardcode cổng host.
- [ ] Migration/schema thực được chạy khi test nhắm vào persistence.
- [ ] Context cache và lifecycle Testcontainers tương thích, nhất là khi chạy cả suite.
- [ ] `@DirtiesContext` không bị dùng như cách cleanup dữ liệu.
- [ ] Test-managed transaction không che mất commit/event/side effect thật.
- [ ] Fixture có ID riêng; cleanup chỉ xóa dữ liệu do test sở hữu.
- [ ] Test async có bounded wait, event/correlation ID và chẩn đoán khi timeout.
- [ ] CI phân tầng test theo mức hạ tầng, không bỏ test chỉ vì runner thiếu Docker.
- [ ] Báo cáo test nêu rõ những ranh giới đã và chưa được kiểm.

## Kết luận

`@SpringBootTest` **khởi tạo Spring Boot ApplicationContext từ cấu hình được lựa chọn**, chứ không tự xác định một phạm vi kiểm thử “đủ thật” cho mọi mục tiêu. Root class, component scan, auto-configuration, profiles, conditional beans và test overrides quyết định những thành phần thực sự xuất hiện. Muốn kiểm một ranh giới hẹp, hãy cân nhắc test slice hoặc cấu hình chọn bean; muốn kiểm nhiều lớp API → service → database, dùng `@SpringBootTest` với những dependency thật đúng mục tiêu. Khi kết hợp web environment phù hợp, connection details của Testcontainers, transaction, fixture và context cache có vòng đời nhất quán, nhóm phát triển có thể tạo các integration test vừa có độ trung thực cần thiết, vừa đủ nhanh và ổn định để chạy thường xuyên trong CI.
