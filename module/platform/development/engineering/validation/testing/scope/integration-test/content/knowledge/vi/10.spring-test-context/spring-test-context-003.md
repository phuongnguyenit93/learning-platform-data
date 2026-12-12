# Profiles, property sources và cấu hình riêng cho test

## 1. Vì sao cấu hình là một phần của kiểm thử tích hợp?

Một test có thể dùng PostgreSQL và Kafka bằng Testcontainers, nhưng vẫn vô tình kết nối vào database development hoặc một Inventory API thật nếu Spring ApplicationContext đọc nhầm cấu hình. Ngược lại, một test cần kiểm tra transaction thật có thể xanh giả vì profile test đã thay repository bằng mock. Trong cả hai trường hợp, assertions không đủ để bảo đảm kết quả: **cấu hình quyết định ranh giới nào thực sự được kiểm chứng**.

Trong module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**, người học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa **API, service, database, messaging và phụ thuộc bên ngoài**, thực hành **JUnit 5, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu** để có bộ test ổn định trong CI. Bài thuộc chương **Spring TestContext** này tập trung vào cách lựa chọn và kiểm chứng **profiles, property sources và cấu hình chỉ phục vụ test**.

Sau bài học, bạn có thể:

- Giải thích sự khác nhau giữa `@ActiveProfiles`, `application-<profile>.yml`, `@TestPropertySource`, `@SpringBootTest(properties = ...)` và `@DynamicPropertySource`.
- Thiết kế profile test nhất quán với mục tiêu tích hợp, không vô tình thay toàn bộ dependency bằng mock.
- Inject URL và credential động của PostgreSQL/Kafka/HTTP stub bằng Testcontainers và Spring TestContext.
- Dùng `@TestConfiguration`, `@Profile`, `@ConditionalOnProperty` và dependency injection có kiểm soát.
- Phân tích precedence, Spring context cache, profile inheritance và trạng thái tồn dư giữa các lớp test.
- Xây dựng ma trận cấu hình để chạy đáng tin trên laptop, Docker và CI runner sạch.

**Ý chính:** profile quyết định *những cấu hình/bean nào tham gia*, property sources quyết định *giá trị nào được chọn*, còn test phải chứng minh *bean thực sự sử dụng đúng giá trị*.

## 2. Tình huống xuyên suốt: Order API, database, broker và Inventory

Giả sử hệ thống Order có luồng:

1. `POST /orders` gọi Order Service.
2. Service ghi `orders` và `outbox_events` trong một transaction PostgreSQL.
3. Outbox publisher phát `order.created` lên Kafka.
4. Consumer nhận event và gọi `POST /reservations` tới Inventory HTTP API.
5. Consumer ghi trạng thái đơn, ví dụ `CONFIRMED` hoặc `REJECTED`.

```mermaid
flowchart LR
    J["JUnit + Spring TestContext"] --> A["Order API / Service"]
    A --> DB[("PostgreSQL Testcontainer")]
    A --> P["Outbox publisher"]
    P --> K[("Kafka Testcontainer")]
    K --> C["Reservation consumer"]
    C --> H["Inventory HTTP stub"]
    C --> DB
    CFG["Profiles + PropertySources"] -.-> A
    CFG -.-> C
```

Trong production, datasource có thể nằm trên managed PostgreSQL, Kafka là cluster riêng và Inventory là API của đội khác. Trong integration test, ta cần dùng **PostgreSQL và Kafka thật trong container** để kiểm tra SQL, schema, transaction, listener và serialization, nhưng **Inventory HTTP stub** để tạo phản hồi thành công, timeout và lỗi 503 có kiểm soát.

Nếu test kết nối sai một dependency, mục tiêu của nó thay đổi. Bởi vậy, cấu hình test là một **hợp đồng kiểm chứng**: ta phải biết chính xác dependency nào là thật, dependency nào được stub và tại sao.

## 3. Hiểu các tầng cấu hình Spring

Spring `Environment` có thể chứa nhiều `PropertySource`; khi có một key xuất hiện ở nhiều nơi, nguồn có thứ tự ưu tiên cao hơn quyết định giá trị hiệu lực. Spring Boot còn có cơ chế **Config Data** để đọc `application.yml`, `application.properties`, tài liệu theo profile và những nguồn cấu hình khác.

| Cơ chế | Nhiệm vụ chính | Ví dụ dùng trong integration test |
| --- | --- | --- |
| `@ActiveProfiles` | Chỉ định active profiles cho Spring TestContext | `@ActiveProfiles("integration")` |
| `application-integration.yml` | Cấu hình tĩnh dành cho profile, được Spring Boot Config Data nạp | Pool size nhỏ, retry policy test, feature flags |
| `@TestPropertySource` | Khai báo properties/locations cho test ApplicationContext | Override vài key của một lớp test |
| `@SpringBootTest(properties = ...)` | Thêm inline properties cho Spring Boot integration test | Chọn behavior cụ thể ở test class |
| `@DynamicPropertySource` | Đăng ký property động qua `Supplier` | JDBC URL, Kafka bootstrap URL, stub base URL |
| `@TestConfiguration` | Bổ sung bean phục vụ test | Fixed `Clock`, test-only adapter, recorder |
| Environment variables / JVM properties | Cấu hình runtime bên ngoài Spring test annotations | CI flags, proxy, credentials test được inject |

**Không nhầm profile với một PropertySource duy nhất.** `@ActiveProfiles("integration")` không tự tạo database, không tự làm `@Transactional` rollback mọi side effect, và không tự ngăn network đi ra ngoài. Profile chỉ là một phần quyết định tài liệu cấu hình và bean có điều kiện được chọn.

```mermaid
flowchart TD
    A["@ActiveProfiles: chọn profile"] --> B["Spring Boot Config Data + các nguồn properties"]
    D["@TestPropertySource / @SpringBootTest properties"] --> B
    E["@DynamicPropertySource: endpoint container động"] --> B
    B --> C["Spring Environment: giá trị effective"]
    C --> F["@ConfigurationProperties / @Value / Bean factory"]
    F --> G["DataSource, Kafka client, HTTP client, scheduler"]
    G --> H["Integration test: quan sát hành vi thật"]
```

Sơ đồ là mô hình suy nghĩ. Nó không biểu thị rằng tất cả properties có cùng ưu tiên hoặc tất cả được nạp đúng cùng một thời điểm. Với Spring Boot khác phiên bản, một số nguồn cấu hình và quy tắc override có thể khác; hãy kiểm tra version thực tế thay vì chép nguyên một bảng precedence tổng quát từ dự án khác.

## 4. Chọn profile bằng @ActiveProfiles

Với JUnit Jupiter và Spring TestContext, khai báo:

```java
@SpringBootTest
@ActiveProfiles("integration")
class OrderServiceIT {

    @Test
    void createsOrder() {
        // Test chạy với profile integration.
    }
}
```

`@ActiveProfiles` do Spring TestContext xử lý; không phải annotation của JUnit thuần. Trong Spring Boot, `application-integration.yml` có thể được nạp cùng cấu hình gốc. Tên `integration`, `it` hoặc `test` là lựa chọn của dự án, không phải tên bắt buộc của framework.

### 4.1. Dùng profile cho điều gì?

Những nhu cầu phù hợp:

- Sử dụng cấu hình timeout/retry ngắn hơn nhưng vẫn đúng cơ chế production để test nhanh.
- Kích hoạt một bean hoặc một adapter đặc thù cần kiểm chứng trong môi trường integration.
- Vô hiệu hóa job nền **không thuộc** ranh giới đang test, thông qua cờ ứng dụng được khai báo rõ.
- Chọn logging/observability cho test, giảm nhiễu và hỗ trợ điều tra.
- Tách cấu hình test khỏi endpoint staging/production, tránh kết nối nhầm.

Những nhu cầu **không nên mặc định giải quyết chỉ bằng profile**:

- Sinh dynamic JDBC URL/host port của container: sử dụng `@DynamicPropertySource` hoặc cơ chế Testcontainers–Spring Boot phù hợp.
- Xóa dữ liệu của test trước: dùng transaction/cleanup/namespace rõ ràng.
- Thay mọi repository thật bằng mock: điều này làm mất ý nghĩa integration test nếu repository là ranh giới cần kiểm chứng.
- Cấp secrets/credential production: test phải dùng tài nguyên và identity phù hợp môi trường kiểm thử.

### 4.2. @Profile áp dụng vào bean

```java
@Configuration(proxyBeanMethods = false)
class InventoryIntegrationConfiguration {

    @Bean
    @Profile("integration")
    InventoryDiagnostics inventoryDiagnostics() {
        return new InventoryDiagnostics();
    }
}
```

Bean `InventoryDiagnostics` chỉ tham gia khi profile `integration` đang active. Nếu một bean chính của production cần được chọn theo điều kiện, có thể dùng `@Profile("prod")` hoặc `@ConditionalOnProperty`, nhưng tránh giả định rằng `!prod` là môi trường an toàn: một runner mới không bật profile nào cũng thỏa mãn điều kiện phủ định đó.

**Hành vi bean selection nên rõ ràng và kiểm thử được.** Nếu test chạy dưới profile `integration` mà vẫn cần HTTP client thật, hãy giữ bean client thật và chỉ thay **base URL** trỏ tới stub; không thay client bằng mock để test xanh giả.

### 4.3. Multiple profiles và inheritance

```java
@ActiveProfiles({"integration", "kafka"})
@SpringBootTest
class OrderCreatedConsumerIT {
    // ...
}
```

Nhiều profile cho phép kết hợp cấu hình. Nhưng nếu chúng khai báo trùng property, thứ tự override phụ thuộc cách Spring/Boot tải config data, profile activation và nguồn giá trị; đừng thiết kế bài test dựa vào xung đột không được ghi rõ.

Trong hệ thống có base test class, `@ActiveProfiles` có cơ chế kế thừa theo cấu hình annotation; một subclass có thể nhận profiles từ superclass. Có thể điều chỉnh `inheritProfiles = false` khi không muốn kế thừa. Hãy kiểm tra **active profiles thực tế** lúc test chạy, không suy từ annotation đặt tại một class con.

## 5. Cấu hình tĩnh bằng application-integration.yml

Trong Spring Boot, một cách phổ biến là đặt file cấu hình test trên classpath test:

```text
src/
  main/resources/application.yml
  test/resources/application-integration.yml
```

Nội dung minh họa của `application-integration.yml`:

```yaml
spring:
  datasource:
    hikari:
      maximum-pool-size: 4
  jpa:
    open-in-view: false
  flyway:
    enabled: true
  kafka:
    consumer:
      auto-offset-reset: earliest

order:
  inventory:
    connect-timeout: 500ms
    response-timeout: 800ms
  outbox:
    enabled: false
    poll-interval: 200ms
```

Đây là **ví dụ về file trong tài liệu**, không phải tệp cần được tạo trong nhiệm vụ hiện tại. Các `order.*` là **application-specific properties**: chúng chỉ có tác dụng khi code ứng dụng thật sự bind và sử dụng chúng. Ví dụ `order.outbox.enabled: false` phải được nối với điều kiện tạo bean hoặc scheduling phù hợp; nếu application không đọc property này thì publisher vẫn có thể chạy.

Các nguyên tắc khi viết file:

- Giữ cấu hình tĩnh, ổn định giữa máy cá nhân và CI: timeout, pool size, feature flag có chủ đích.
- Không đặt JDBC URL, host port Testcontainers, token production hoặc URL staging cố định vào đây.
- Chạy migration giống production khi mục tiêu test gồm schema/transaction.
- Không tự đổi `spring.jpa.hibernate.ddl-auto` sang `create-drop` nếu cần chứng minh Flyway/Liquibase migration thực.
- Chỉ dùng cấu hình Kafka `auto-offset-reset` theo mục đích test, đồng thời cô lập group/topic; đặt `earliest` không tự làm message của test khác biến mất.

### 5.1. Profile-specific file không phải chỗ kích hoạt profile

Không dựa vào `spring.profiles.active: integration` trong chính `application-integration.yml`: tài liệu chỉ được lựa chọn **sau khi** profile được xác định, và một số thuộc tính kích hoạt profile có giới hạn nơi được khai báo trong cơ chế Config Data hiện đại.

Dùng `@ActiveProfiles("integration")`, cờ runtime có chủ đích hoặc cơ chế profile activation do dự án quy định. Một số tính năng như profile groups và `spring.config.activate.on-profile` thuộc Spring Boot Config Data; hãy dùng đúng vị trí và hiểu chúng khác `@ActiveProfiles` trong test.

### 5.2. application.yml ở main và test classpath

Nếu cả `src/main/resources` và `src/test/resources` có file cùng tên, classpath/resource resolution và cấu hình build có thể làm tài liệu test thay thế nội dung gốc thay vì chỉ bổ sung. Thiết kế dễ hiểu hơn là để các giá trị chung trong main `application.yml` và những override dành cho test trong file theo profile `application-integration.yml`, trừ khi thật sự muốn thay nguyên bộ cấu hình.

## 6. @TestPropertySource cho override có phạm vi hẹp

`@TestPropertySource` là cơ chế của **Spring TestContext Framework**, hữu ích khi một lớp cần override vài properties mà không muốn tạo thêm một profile:

```java
@SpringBootTest
@ActiveProfiles("integration")
@TestPropertySource(properties = {
    "order.inventory.response-timeout=250ms",
    "order.retry.max-attempts=2"
})
class InventoryTimeoutIT {

    @Test
    void timesOutWithinConfiguredBudget() {
        // ...
    }
}
```

Những key `order.*` là contract của ứng dụng minh họa; cần xác nhận HTTP client/retry scheduler thực sự sử dụng chúng.

Hoặc chỉ tới một file `.properties` thuộc classpath:

```java
@TestPropertySource(
    locations = "classpath:integration-order.properties"
)
class OrderSettingsIT {
    // File trên phải tồn tại trong test resources thực tế.
}
```

`@TestPropertySource` mặc định hỗ trợ các định dạng property resource mà Spring TestContext xử lý. **Không giả định có thể trỏ trực tiếp tới file YAML rồi được nạp tự động giống Spring Boot Config Data**; hỗ trợ YAML qua annotation này cần cơ chế `PropertySourceFactory` thích hợp hoặc nên dùng `application-integration.yml` của Spring Boot.

### 6.1. Khác nhau giữa @ActiveProfiles và @TestPropertySource

| Câu hỏi | @ActiveProfiles | @TestPropertySource |
| --- | --- | --- |
| Chọn profile đang active? | Có | Không trực tiếp |
| Chọn bean gắn `@Profile`? | Có, thông qua active profile | Không phải chức năng chính |
| Override trực tiếp một property? | Thường gián tiếp qua profile config | Có |
| Hợp khi nhiều class chia sẻ cấu hình? | Có thể dùng annotation/meta-annotation chung | Có thể kế thừa hoặc dùng annotation chung |
| Tạo endpoint ngẫu nhiên của container? | Không | Không thuận tiện; dùng dynamic source |

Test class kế thừa cũng có thể kế thừa `@TestPropertySource` locations/inline properties theo cấu hình. Khi một subclass yêu cầu phạm vi riêng, có các thuộc tính `inheritLocations` và `inheritProperties`; đừng thêm nhiều lớp override chồng nhau mà không kiểm tra giá trị thực tại runtime.

## 7. @SpringBootTest(properties = ...) và lựa chọn phạm vi

Spring Boot cung cấp inline test properties:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
    properties = {
        "order.outbox.enabled=false",
        "order.inventory.response-timeout=500ms"
    }
)
@ActiveProfiles("integration")
class CreateOrderHttpIT {
    // ...
}
```

Cách này thuận tiện cho **một Spring Boot test class**. `@TestPropertySource` là cơ chế Spring TestContext tổng quát, có thể dùng ngoài `@SpringBootTest`. Không cần dùng cả hai để set cùng một property nếu không có lý do cụ thể: một key có nhiều override ở nhiều tầng khiến người khác khó biết giá trị nào hiệu lực.

**Quy tắc lựa chọn thực dụng:**

- **Cấu hình dùng chung** cho nhiều test: file profile trên classpath test.
- **Vài khác biệt tĩnh** của một lớp: inline `@TestPropertySource` hoặc `@SpringBootTest(properties = ...)`.
- **Endpoint hoặc credential sinh sau khi container start**: `@DynamicPropertySource`, hoặc tích hợp Testcontainers của Spring Boot nếu phiên bản hỗ trợ.
- **Thay behavior của bean**: `@TestConfiguration`, `@Primary`, `@Import` hay conditional bean đúng hợp đồng.

Tách quyết định này giúp reviewer biết giá trị nào là mặc định, cái nào là chủ ý riêng của một test và cái nào là kết quả runtime.

## 8. @DynamicPropertySource: nối container thật vào Spring

Mapped port của PostgreSQL, Kafka hoặc Inventory stub thường thay đổi trên mỗi lần chạy. Đặt chúng trong YAML tĩnh là sai; Spring TestContext cung cấp `@DynamicPropertySource` để đăng ký `Supplier` lấy giá trị khi cần.

Ví dụ dùng PostgreSQL Testcontainers và một HTTP stub bằng container:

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
    static void testEndpoints(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.datasource.url", POSTGRES::getJdbcUrl
        );
        registry.add(
            "spring.datasource.username", POSTGRES::getUsername
        );
        registry.add(
            "spring.datasource.password", POSTGRES::getPassword
        );
        registry.add(
            "order.inventory.base-url",
            () -> "http://" + INVENTORY.getHost()
                + ":" + INVENTORY.getMappedPort(8080)
        );
    }
}
```

Code minh họa giả định có dependencies JUnit Jupiter, Spring Boot Test, Testcontainers, PostgreSQL driver, WireMock image và các import tương ứng. `order.inventory.base-url` là key tùy ứng dụng; HTTP client phải thực sự bind nó.

`@DynamicPropertySource` thông dụng là **static method**, nhận `DynamicPropertyRegistry`, đăng ký `Supplier` thay vì đọc endpoint lúc field mới được khai báo. Giá trị trong `Supplier` được resolve khi Spring cần, bởi vậy phải bảo đảm container đã **start** vào thời điểm giá trị được sử dụng. Khi dùng `@Testcontainers` và `@Container static`, lifecycle extension thường được phối hợp với context bootstrap theo mẫu được hỗ trợ; không tự dừng container trước khi context còn sử dụng datasource/HTTP client.

### 8.1. Kafka Testcontainers

Với Kafka broker thực:

```java
@Container
static final KafkaContainer KAFKA =
    new KafkaContainer(
        DockerImageName.parse("confluentinc/cp-kafka:7.8.0")
    );

@DynamicPropertySource
static void kafkaEndpoint(DynamicPropertyRegistry registry) {
    registry.add(
        "spring.kafka.bootstrap-servers",
        KAFKA::getBootstrapServers
    );
}
```

Đoạn này nên được tích hợp vào class/suite đã có `@Testcontainers` thay vì khai báo hai `@DynamicPropertySource` trùng key. API Kafka container và artifact hỗ trợ thay đổi tùy phiên bản Testcontainers; một số bộ thư viện dùng `ConfluentKafkaContainer`. Chọn một loại hợp lệ cho phiên bản build thực tế, và không giả định class code trên tự chạy khi chưa cấu hình image/module đúng.

Khi client chạy **trong JVM test trên host**, `getBootstrapServers()` cung cấp endpoint theo cơ chế Testcontainers. Nếu Order app chạy **trong container khác**, cần Kafka internal listener được quảng bá đúng hostname/port của Docker network; không copy một host-mapped bootstrap URL vào container app và xem nó luôn hoạt động.

### 8.2. @ServiceConnection trong Spring Boot

Một số phiên bản Spring Boot có **Testcontainers service connections** qua `@ServiceConnection` và module test phù hợp. Với những container/service type được hỗ trợ, framework có thể suy ra `ConnectionDetails` để kết nối datasource hoặc broker, giảm code đăng ký bằng `@DynamicPropertySource`.

Không mặc định mọi HTTP stub tùy biến hoặc mọi GenericContainer đều tự được nhận diện. Nếu ứng dụng có property `order.inventory.base-url`, rất có thể bạn vẫn cần `@DynamicPropertySource` hoặc cấu hình test riêng để chuyển URL đó. Chọn một cơ chế nối datasource duy nhất nếu có thể, tránh properties và connection details gây khó chẩn đoán khi cùng cấu hình một client.

## 9. Thứ tự ưu tiên property: hiểu nguyên tắc, kiểm tra kết quả

Khi một key xuất hiện ở nhiều nguồn, Spring đọc property theo thứ tự `PropertySource` trong `Environment`. Một số mốc thường gặp:

1. **Dynamic test properties** đăng ký qua `@DynamicPropertySource` có mức ưu tiên cao hơn những property source thông thường như `@TestPropertySource`, environment variables, JVM system properties và application property sources theo hợp đồng Spring TestContext.
2. **Inline test properties** từ `@TestPropertySource` và những cơ chế Spring Boot test annotation thường dùng để override cấu hình ứng dụng cho một test context.
3. **Spring Boot Config Data**, environment variables, JVM properties, command-line arguments và những nguồn khác có precedence do phiên bản Spring Boot và cách khởi động xác định.
4. `application-integration.yml` bổ sung các giá trị theo profile nhưng không được giả định ghi đè mọi nguồn runtime có quyền ưu tiên cao hơn.

**Đây không phải bảng thứ tự tuyệt đối giữa mọi nguồn và mọi phiên bản.** Ví dụ source từ command line, JSON environment, config import, test properties và các hook khởi động có thể có quy tắc riêng. Khi một giá trị ảnh hưởng tính đúng của test, hãy đọc `Environment` của context đang chạy và xác nhận behavior của bean thật, không suy ra chỉ từ thứ tự file.

### Ví dụ khi ba nơi định nghĩa một URL

```text
application-integration.yml:
  order.inventory.base-url = http://localhost:9999

@TestPropertySource:
  order.inventory.base-url = http://localhost:8088

@DynamicPropertySource:
  order.inventory.base-url = http://<container-host>:<mapped-port>
```

Với setup này, dynamic property đăng ký đúng sẽ là nguồn được chọn cho key theo cơ chế TestContext. Nhưng nếu Spring HTTP client được tạo bằng một **URL hardcode** hoặc đọc property từ config khác, việc `Environment.getProperty(...)` đúng vẫn **không chứng minh** client dùng URL đó. Cần có test HTTP thực kiểm tra stub nhận request.

### 9.1. Không trộn các cơ chế chỉ để “chắc ăn”

Nếu profile đã cấu hình retry timeout là 500 ms, không cần chép cùng key vào `@TestPropertySource` rồi lại vào `@SpringBootTest(properties)` trừ khi test thật sự muốn override. Một key chỉ nên có **một nơi sở hữu chính**, và những override phải có lý do thể hiện trong test.

Các giá trị có thể bị đánh lừa bởi naming: `ORDER_INVENTORY_BASE_URL` là dạng environment variable phù hợp relaxed binding của Spring Boot cho `order.inventory.base-url` trong nhiều trường hợp; tuy nhiên phải kiểm tra tên thực, nguồn binding và casing theo version. Không nên tự suy đoán biến môi trường được chuyển đổi theo mọi cách khác nhau rồi âm thầm fallback sang URL production.

## 10. Xác minh cấu hình đã được bind vào client thật

Một test xác nhận `Environment` là một **diagnostic check** hữu ích:

```java
@Autowired Environment environment;

@Test
void usesIntegrationProfileAndContainerInventoryUrl() {
    assertThat(environment.getActiveProfiles())
        .contains("integration");

    String url = environment.getRequiredProperty(
        "order.inventory.base-url"
    );
    assertThat(url).startsWith("http://");
    assertThat(url).doesNotContain("inventory.prod.example");
}
```

Nhưng test mạnh hơn phải gọi **client đang được ứng dụng dùng**:

```java
@Autowired InventoryClient client;

@Test
void givenInventoryStub_whenReserving_thenActualClientCallsStub() {
    String orderId = "it-" + UUID.randomUUID();
    arrangeInventoryStubReturnsReserved(orderId);

    Reservation result = client.reserve(
        orderId, "BOOK-1", 2
    );

    assertThat(result.status()).isEqualTo("RESERVED");
    assertInventoryStubReceivedRequestFor(orderId);
}
```

`InventoryClient`, `Reservation` và hai helper là API minh họa theo domain. Để chứng minh môi trường đúng, HTTP phải đi qua socket thực tới stub được cấu hình, chứ không chỉ `verify(mockClient)`. Nếu cần kiểm tra TLS/proxy, phải cấu hình endpoint TLS/proxy thật trong test theo cơ chế sản phẩm đang dùng.

Đối với database, nên chạy migration thật trên PostgreSQL Testcontainers và assert dữ liệu đã commit hoặc constraint/truy vấn phù hợp. `@DataJpaTest` thường rollback transaction của test; điều đó không đồng nghĩa đã chứng minh commit của service ở một HTTP server thread khác.

## 11. Cấu hình bean riêng cho test bằng @TestConfiguration

Properties thay đổi các giá trị cấu hình; khi cần bổ sung một bean có logic riêng cho test, có thể dùng **Spring Boot `@TestConfiguration`**. Nó thích hợp cho những đối tượng không làm mất ranh giới cần kiểm chứng, như fixed `Clock` để kiểm tra business expiry hoặc một recorder để thu thập side effect.

```java
@SpringBootTest
@ActiveProfiles("integration")
@Import(OrderTimeIT.FixedTimeConfiguration.class)
class OrderTimeIT {

    @TestConfiguration(proxyBeanMethods = false)
    static class FixedTimeConfiguration {
        @Bean
        @Primary
        Clock testClock() {
            return Clock.fixed(
                Instant.parse("2030-01-01T10:00:00Z"),
                ZoneOffset.UTC
            );
        }
    }

    @Autowired Clock clock;

    @Test
    void usesFixedBusinessTime() {
        assertThat(Instant.now(clock))
            .isEqualTo(Instant.parse("2030-01-01T10:00:00Z"));
    }
}
```

Ví dụ giả định application có thể inject `Clock` vào nơi tính thời gian nghiệp vụ. `@Primary` giúp Spring chọn bean này khi có nhiều candidates và injection theo type; nếu production code inject theo qualifier/tên bean cố định thì cần điều chỉnh tương ứng. `@TestConfiguration` nằm trong test sources; Spring Boot thường xử lý nested static test configuration theo quy tắc riêng, còn `@Import` làm ý định sử dụng rõ ràng.

**Không dùng** bean test thay repository thật nếu mục tiêu là kiểm tra transaction và persistence. Nếu unit test chỉ cần fake repository, gọi đó là unit/slice test đúng phạm vi. Ngược lại, fake `Clock` hoàn toàn hợp lý khi cần đo logic hết hạn mà vẫn dùng PostgreSQL/Kafka thật.

### 11.1. @Configuration vs @TestConfiguration

- `@Configuration` là cấu hình bean thông thường, có thể được component scan tùy package và setup.
- `@TestConfiguration` là công cụ Spring Boot giúp mô tả cấu hình chỉ phục vụ test, với hành vi quét/import phù hợp môi trường test.
- Một class `@Configuration` nested trong test đôi khi có thể thay thế cách Spring Boot tìm cấu hình ứng dụng chính, làm test không load đủ beans dự kiến. Dùng `@TestConfiguration` khi muốn **bổ sung** cấu hình test theo quy ước của Spring Boot.
- Tránh bật bean definition overriding toàn cục chỉ để ghi đè bean không rõ ràng; ưu tiên `@Primary`, tên/qualifier hoặc một conditional composition rõ ràng, và test xác minh bean được chọn.

## 12. @ConditionalOnProperty và kiểm soát tác vụ nền

Trong một full integration test, đôi khi outbox publisher/scheduler cần chạy thật để kiểm chứng event. Nhưng trong test chỉ kiểm tra API validation, cùng scheduler có thể đọc dữ liệu fixture chưa chuẩn bị xong và gây race.

Một cách thiết kế ứng dụng chủ đích hỗ trợ việc bật/tắt:

```java
@Configuration(proxyBeanMethods = false)
class OutboxPublisherConfiguration {

    @Bean
    @ConditionalOnProperty(
        prefix = "order.outbox",
        name = "enabled",
        havingValue = "true",
        matchIfMissing = true
    )
    OutboxPublisher outboxPublisher(
            OutboxRepository repository,
            KafkaTemplate<String, String> kafka) {
        return new OutboxPublisher(repository, kafka);
    }
}
```

Trong test chỉ cần API/database:

```java
@SpringBootTest(properties = "order.outbox.enabled=false")
class CreateOrderHttpIT {
    // Không khởi tạo OutboxPublisher bean qua condition này.
}
```

Đây là **ví dụ ứng dụng được thiết kế để hỗ trợ flag**, không phải thuộc tính mặc định của Spring. Nếu publisher thực tế được tạo ở nơi khác hoặc @Scheduled method nằm trong bean khác, cờ này chưa đủ. Một bài kiểm thử kết nối Kafka phải bật publisher khi đó chính là ranh giới đang được kiểm tra.

Khi tắt background worker để cô lập bài test, cần bảo đảm test không vô tình mất một phần quan trọng của đường nghiệp vụ. Ví dụ kiểm tra outbox transaction có thể tắt publisher mà vẫn kiểm tra insert outbox; full-flow thì phải bật publisher và assert consumer kết thúc xử lý.

## 13. Test slices và cấu hình: nhẹ hơn không có nghĩa giả lập hơn

Spring Boot có những test slice như `@DataJpaTest` hoặc `@WebMvcTest`, và full context `@SpringBootTest`.

| Mục tiêu | Lựa chọn thường dùng | Điều cần kiểm tra cấu hình |
| --- | --- | --- |
| JPA mapping, constraint, SQL | `@DataJpaTest` + PostgreSQL Testcontainers | `@AutoConfigureTestDatabase(replace = NONE)`, datasource thật |
| Controller validation, MVC contract | `@WebMvcTest` | Service thường được giả lập hoặc cung cấp có chủ đích; không tuyên bố đã kiểm tra DB |
| Service transaction + outbox | `@SpringBootTest` hoặc cấu hình test vừa đủ | PostgreSQL thật, transaction đúng, publisher được kiểm soát |
| Kafka listener + DB | `@SpringBootTest` + Kafka/PostgreSQL Testcontainers | Topic/group, broker URL, consumer readiness |
| HTTP client adapter | Spring context gọn + WireMock/HTTP stub | Base URL, timeout, serialization, error mapping |
| API → Kafka → Inventory đầy đủ | `@SpringBootTest(RANDOM_PORT)` + nhiều dependencies | Tất cả endpoint, feature flags và asynchronous workers đúng |

Với `@DataJpaTest`, một số cấu hình mặc định có thể **thay datasource bằng embedded database** nếu dependency phù hợp. Đặt `@AutoConfigureTestDatabase(replace = AutoConfigureTestDatabase.Replace.NONE)` khi mục tiêu là PostgreSQL Testcontainers; đồng thời xác minh ứng dụng không âm thầm dùng H2.

```java
@Testcontainers
@DataJpaTest
@ActiveProfiles("integration")
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE
)
class OrderRepositoryIT {

    @Container
    static final PostgreSQLContainer<?> POSTGRES =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void registerDb(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", POSTGRES::getJdbcUrl);
        registry.add("spring.datasource.username", POSTGRES::getUsername);
        registry.add("spring.datasource.password", POSTGRES::getPassword);
    }

    // Test insert/flush/query trên PostgreSQL thật.
}
```

Các import và repository/fixture chưa được mô tả ở đoạn code này. `@DataJpaTest` có test-managed transaction rollback mặc định; `saveAndFlush` có thể giúp kiểm tra constraint/mapping, **không tự chứng minh commit**. Với HTTP server thread hoặc Kafka listener xử lý transaction riêng, rollback của JUnit test thread không xóa dữ liệu đã commit ở luồng khác.

## 14. Spring TestContext cache: tốc độ và nguy cơ dùng nhầm endpoint

Spring TestContext cache `ApplicationContext` khi các test có cấu hình đủ tương đương. Điều này giảm thời gian startup nhưng tạo một vấn đề khi container của lớp A dừng trước khi context cached bị hủy.

```mermaid
sequenceDiagram
    participant A as Test Class A
    participant DB1 as PostgreSQL A
    participant CTX as Spring Context Cache
    participant B as Test Class B
    participant DB2 as PostgreSQL B
    A->>DB1: start, mapped port P1
    A->>CTX: tạo DataSource với URL P1
    A->>DB1: stop sau class
    B->>DB2: start, mapped port P2
    B->>CTX: reuse context/cached DataSource P1
    CTX--xDB1: Connection refused hoặc timeout
```

**Một property được cung cấp bằng Supplier không đồng nghĩa mọi bean tự cập nhật giá trị khi container đổi.** Khi Spring đã tạo DataSource, Kafka client hoặc HTTP client từ URL ban đầu, bean có thể giữ endpoint đó suốt vòng đời context. Việc gọi `@DynamicPropertySource` ở class khác chưa chắc khiến cached context được tạo lại theo runtime value.

### 14.1. Hai hướng thiết kế đúng

1. **Container singleton theo test JVM/context:** resource sống ít nhất bằng context dùng chung; mỗi test có business key/schema/topic hoặc cleanup riêng. Tránh dùng `@Container` extension để stop singleton sau class đầu nếu context còn cần nó.
2. **Container riêng và context riêng theo class:** tách cấu hình context một cách có chủ đích hoặc sử dụng `@DirtiesContext` khi cần, chấp nhận chi phí tạo lại Spring context.

Không dùng `@DirtiesContext` cho mọi test nếu không cần: nó có thể làm suite chậm đáng kể. Cũng đừng trộn global static mutable properties với context cache rồi kỳ vọng song song an toàn.

### 14.2. Cái gì góp phần tạo cache key?

Spring TestContext dùng thông tin như context configuration, active profiles, test property sources và một số context customizers để xác định context có thể dùng lại. Các phương thức đăng ký dynamic properties có thể tham gia vào việc cấu hình context, nhưng **giá trị runtime của một container mới không nhất thiết là một cache key mới**.

Do đó nên dùng annotation/configuration thống nhất giữa các class thực sự chia sẻ một container; với những class cần endpoint riêng, làm vòng đời context rõ ràng. Các test extension tự đổi system properties của cả JVM giữa các class là nguồn flaky khác cần loại bỏ.

### 14.3. Context cache khác container reuse

Tái sử dụng Spring context không đồng nghĩa database sạch. Ngược lại, Testcontainers có thể giữ PostgreSQL chạy trong JVM nhưng Spring vẫn phải tạo một context khác khi profiles/test properties khác nhau. Hãy đo hai chi phí này riêng; đừng gộp tất cả dưới từ “reuse”.

## 15. Cấu hình kế thừa và base class: tránh trạng thái ẩn

Một base class có thể gom một số cấu hình tích hợp:

```java
@ActiveProfiles("integration")
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
abstract class BaseOrderIntegrationIT {
    // Shared test configuration, nếu mọi subclass cùng scope.
}
```

Điều này hữu ích nếu mọi subclass cần cùng topology, nhưng nguy hiểm nếu base class cũng:

- Start Kafka cho mọi test dù có lớp chỉ cần repository.
- Đăng ký hai property sources cùng key nhưng nguồn nào ưu tiên không rõ.
- Bật/disable publisher mà test con không biết.
- Dùng static PostgreSQL container rồi teardown trước lúc cached context còn hoạt động.
- Có `@BeforeEach` tạo hàng dữ liệu/ gửi event không được mọi test yêu cầu.

Ưu tiên **hạ tầng dùng chung theo mục tiêu** thay vì một base class “khởi động cả thế giới”. Ví dụ tách `PostgresIntegrationSupport` và cấu hình Kafka dành riêng cho messaging. Khi cần reuse annotation, có thể tạo composed annotation phù hợp nhưng phải hiểu các thuộc tính Spring TestContext có được kế thừa và merge theo cách nào.

**Quy tắc thiết kế:** đọc class test phải xác định được profile, effective properties chính và dependencies thật mà không phải mở nhiều lớp kế thừa với side effect ẩn.

## 16. Tránh environment drift giữa laptop và CI

Những nguồn gây khác biệt:

| Nguồn thay đổi | Hiện tượng | Biện pháp |
| --- | --- | --- |
| `SPRING_PROFILES_ACTIVE` từ máy developer | Test tải nhầm bean/config | Dùng `@ActiveProfiles` rõ ràng, kiểm tra active profiles hiệu lực |
| JVM `-D...` ở CI | Override property ngoài dự kiến | Document các override hợp lệ, assert endpoint thực |
| `application.yml` thuộc môi trường khác | Base URL staging/production bị thừa kế | Dynamic test endpoint và fail-fast khi URL không thuộc test |
| Docker mapped port ngẫu nhiên | `localhost:5432` hardcode thất bại | `getJdbcUrl()`, `getHost()`, `getMappedPort()` |
| Spring context cache | DataSource/HTTP client giữ URL container đã stop | Đồng bộ lifecycle hoặc tách context |
| Proxy/DNS của runner | HTTP client đi qua proxy sai hoặc không resolve | Bypass/cấu hình theo client thật, kiểm tra connectivity |
| TLS truststore/cert | Local tin CA, CI không tin | Test CA và trust config xác định; không tắt verification |
| Secrets/config import ngoài | Test phụ thuộc tài khoản thật | Cấp test credentials và ngăn kết nối production |
| Kafka topic/group tồn dư | Message cũ hoặc offset cũ ảnh hưởng ca mới | Namespace riêng, readiness và cleanup |
| Scheduler/retry worker | Side effect xảy ra sau teardown | Flag điều khiển hoặc chờ quiescent theo scope |

Một bộ integration test không nên cần “máy của một người nào đó đã cấu hình sẵn”. Nó phải tự xác định dependency được phép dùng, và thất bại rõ khi Docker/network/credential test không sẵn sàng.

### 16.1. Cấu hình bảo mật và secret

- Không commit password production, API key hoặc truststore password thật vào test resources.
- Testcontainers có thể sinh credential riêng cho database test; Spring lấy qua supplier/connection details.
- Nếu cần proxy hoặc TLS client certificate, dùng secret chuyên biệt cho môi trường test, quy trình cấp phát có kiểm soát và giới hạn log.
- Không tắt TLS hostname verification hoặc `trustAll` để “tránh CI flaky”.
- Không log toàn bộ `Environment` vì có thể chứa credential. Chỉ log hoặc assert một **allowlist** key không nhạy cảm và mask phần bí mật.

Một endpoint test đáng tin phải có cơ chế **fail closed**: nếu dynamic URL không được cấu hình, test nên lỗi rõ ràng thay vì fallback sang staging/production.

## 17. Profile và property cho Kafka, transaction và async workflow

Khi integration test có Kafka, các properties ảnh hưởng lớn tới hành vi:

- `spring.kafka.bootstrap-servers`: phải trỏ tới broker test đúng topology.
- Consumer `group.id`: cần isolation theo class/suite khi sử dụng chung broker.
- Topic name: tạo/đăng ký đúng nơi, tránh topic production.
- `auto.offset.reset`: chỉ là fallback khi group chưa có offset; không thay thế việc đợi consumer sẵn sàng.
- Auto startup của listener: bật/tắt theo scope đang kiểm tra; một test chỉ kiểm tra repository có thể không cần listener.

Với transaction:

- Cấu hình datasource test phải trỏ tới đúng PostgreSQL; test migration và constraint nên dùng dialect thật.
- Nếu code sản phẩm dùng Flyway/Liquibase, nên kiểm tra migration trên DB sạch thay vì tạo schema tự động rồi khẳng định đã kiểm chứng migration.
- `@Transactional` trên `@DataJpaTest` có thể rollback fixture của test thread, nhưng HTTP request và Kafka consumer thường có transaction riêng.
- `@TestPropertySource` không tự đổi transaction boundary hoặc khiến message đã publish được rollback.

Với async workflow, một test đúng phải xác minh trạng thái cuối qua polling có giới hạn:

```java
await()
    .atMost(Duration.ofSeconds(15))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() ->
        assertThat(loadCommittedOrderStatus(orderId))
            .isEqualTo(OrderStatus.CONFIRMED)
    );
```

`loadCommittedOrderStatus` là helper minh họa phải truy vấn một transaction/kết nối phù hợp **sau commit**. Không dùng `Thread.sleep(5000)` thay cho chờ điều kiện. Nếu một test disable background consumer bằng property, thì không được vẫn đặt tên hoặc assertion cho rằng đã kiểm thử consumer thật.

## 18. Ma trận cấu hình theo mục tiêu kiểm thử

Một suite có thể mô tả phạm vi và profile minh bạch:

| Suite | Profile | Property/bean overrides chính | Dependency thật | Không cần/được thay thế |
| --- | --- | --- | --- | --- |
| `OrderRepositoryIT` | `integration` | JDBC URL động, embedded DB replace disabled | PostgreSQL Testcontainer | HTTP/Kafka không cần tải |
| `OrderTransactionIT` | `integration` | Outbox publisher disabled nếu chỉ đo atomic insert | PostgreSQL, transaction thật | Kafka có thể không cần |
| `CreateOrderHttpIT` | `integration` | Web `RANDOM_PORT`, DB URL động, feature flags có chủ ý | HTTP server + PostgreSQL | Inventory/Kafka nếu không thuộc scope |
| `OrderCreatedConsumerIT` | `integration,kafka` | Kafka bootstrap/topic/group động, Inventory base URL | Kafka + PostgreSQL + HTTP stub | Inventory thật ở staging không cần |
| `InventoryClientIT` | `integration` | Stub URL/timeout theo test | HTTP client thật, WireMock server | Full Spring context nếu không cần |
| `OrderReservationFlowIT` | `integration,kafka` | DB, Kafka, stub endpoint; publisher/consumer enabled | API + DB + Kafka + HTTP client | Không mock những ranh giới đang kiểm chứng |

Profile và tên suite chỉ là quy ước thiết kế; dùng annotation nào, job CI nào phải khớp build của dự án. Điều đáng kiểm tra là **topology thực tế** có đúng như bảng không.

### 18.1. Một class không nên dùng profile chỉ để quyết định “mọi thứ là giả”

`@ActiveProfiles("test")` có thể tiện cho unit/slice tests, nhưng integration test cần nhiều dependency thật. Nếu profile test thay tất cả repositories, broker và HTTP clients bằng mocks, một full-flow test sẽ không còn là integration test như tên gọi. Thay **đúng phụ thuộc bên ngoài chưa thuộc phạm vi hoặc cần điều khiển lỗi**, và giữ những ranh giới nghiệp vụ cần chứng minh chạy thật.

## 19. Chẩn đoán cấu hình sai một cách có hệ thống

Khi kết quả không giống kỳ vọng, dùng thứ tự:

1. **Profile:** Spring context thực tế active những profile nào? Có profile kế thừa ngoài dự kiến không?
2. **Property source:** key cần tìm có trong `Environment` không? Giá trị nào đang có hiệu lực? Nguồn được khai báo ở đâu?
3. **Bean:** có đúng loại bean đang được inject không? `@Primary`, `@Profile`, conditional bean hoặc test configuration có chọn sai adapter không?
4. **Endpoint:** HTTP client/Kafka producer/DataSource đang kết nối tới host/port nào? Có Docker network, proxy, TLS hay mapped port không?
5. **Lifecycle:** container đã start/readiness chưa, context có giữ URL container cũ không?
6. **Data:** migration đã chạy trên database nào, transaction của test có chứa dữ liệu commit từ server thread không?
7. **Async:** Kafka listener đã subscribe, group/topic đúng chưa; scheduler/retry còn hoạt động sau teardown không?

Sơ đồ:

```mermaid
flowchart TD
    A["Test dùng sai dependency / unexpected behavior"] --> B{"Profile effective đúng?"}
    B -->|Không| C["Sửa @ActiveProfiles / inheritance"]
    B -->|Có| D{"Environment property đúng?"}
    D -->|Không| E["Kiểm tra source/precedence/Config Data"]
    D -->|Có| F{"Bean thực dùng property đúng?"}
    F -->|Không| G["Kiểm tra binding, @Primary, @Profile, cached context"]
    F -->|Có| H{"Endpoint reachable / ready?"}
    H -->|Không| I["Kiểm tra Docker, DNS, Kafka listener, proxy/TLS"]
    H -->|Có| J["Kiểm tra transaction, fixture, async assertions"]
```

### Lỗi A: “Local qua, CI báo Connection refused”

`application-integration.yml` chứa `localhost:5432`, trong khi Testcontainers ánh xạ PostgreSQL tới cổng động. Cần đăng ký JDBC URL bằng `POSTGRES::getJdbcUrl`. Nếu URL đã đúng, xem lại cached DataSource có trỏ container bị stop hoặc CI runner không truy cập mapped host port không.

### Lỗi B: “Đã set property false nhưng scheduler vẫn chạy”

`order.outbox.enabled=false` không có tác dụng nếu app không bind property vào `@ConditionalOnProperty` hoặc cơ chế scheduling. Cần chứng minh bean/scheduler thực được disable; không chỉ nhìn giá trị key trong YAML.

### Lỗi C: “Test tưởng dùng PostgreSQL nhưng chạy H2”

`@DataJpaTest` tự động chọn embedded datasource khi dependency và default phù hợp. Đặt `@AutoConfigureTestDatabase(replace = NONE)`, inject URL Testcontainers và chạy assertion về SQL/constraint thực.

### Lỗi D: “Test class thứ hai thất bại dù container mới đã start”

Spring context cache vẫn giữ DataSource/HTTP client với mapped port cũ. Dùng singleton resource có vòng đời nhất quán với context hoặc tách/đánh dấu dirty context, đồng thời cô lập dữ liệu của từng class.

### Lỗi E: “@TestPropertySource trỏ YAML nhưng giá trị không xuất hiện”

`@TestPropertySource` mặc định không xử lý YAML theo cùng cách với Boot Config Data. Đưa YAML vào `application-integration.yml` hoặc cấu hình PropertySourceFactory thích hợp, rồi assert `Environment` và bean.

### Lỗi F: “Kafka bootstrap qua nhưng consumer không thấy event”

Bootstrap đúng chưa đủ; broker metadata/advertised listener phải truy cập được, consumer cần subscribe/assignment đúng, group offset và topic phải phù hợp. Test phải có fixture độc lập và chờ kết quả thay vì dựa vào `Thread.sleep`.

## 20. Quy trình xây dựng một cấu hình integration test đáng tin

**Bước 1 — Định nghĩa ranh giới test.** Viết một dòng: “Test này dùng PostgreSQL và Kafka thật, Inventory là HTTP stub, Order HTTP server thật”. Những component ngoài scope có thể tắt theo policy; không lẫn lộn mock và thật.

**Bước 2 — Chọn profile.** Ví dụ `integration` cho mọi integration suite, cộng `kafka` khi thực sự cần chức năng khác. Dùng `@ActiveProfiles` rõ ràng, không phụ thuộc environment variable tình cờ có trên laptop.

**Bước 3 — Tách cấu hình tĩnh và động.** Timeout, pool size, feature flag đặt trong profile file; datasource URL, Kafka bootstrap, Inventory stub URL đến từ Testcontainers/dynamic source hoặc connection details.

**Bước 4 — Bảo vệ ranh giới bean.** Dùng `@TestConfiguration` cho `Clock` và bean test-specific thật sự cần; không mock nhầm repository/consumer đang được kiểm tra. Đảm bảo conditional flags ứng dụng thật sự được sử dụng.

**Bước 5 — Định nghĩa ownership và lifecycle.** Nếu nhiều class share Spring context, container phải sống đủ lâu; nếu container theo class, cache/configuration phải tương ứng. ID/topic/group/stub scenario phải cô lập.

**Bước 6 — Xác minh cả config và behavior.** Có thể assert active profile và URL effective, nhưng vẫn cần gửi HTTP thật/SQL thật/Kafka event và đọc business outcome.

**Bước 7 — Chạy trên CI sạch.** Không có DB hay credentials còn lại từ máy dev; lưu log chọn lọc, không in secret. Khi fail, xem lần lượt profile → property → bean → endpoint → transaction/async.

## 21. Bài tập thực hành

### Bài 1 — Profile và timeout

Tạo `application-integration.yml` theo thiết kế của ứng dụng với `order.inventory.response-timeout=800ms`. Viết class `InventoryTimeoutIT` dùng `@ActiveProfiles("integration")`, override timeout còn `250ms` bằng `@TestPropertySource`. Cho HTTP stub delay `500ms` và kiểm tra **client thực** timeout. Giải thích vì sao assertion `Environment.getProperty(...) == "250ms"` chưa đủ.

### Bài 2 — PostgreSQL Testcontainers

Tạo `OrderRepositoryIT` bằng `@DataJpaTest`, `@AutoConfigureTestDatabase(replace=NONE)` và `@DynamicPropertySource`. Kiểm tra một unique constraint và phép đọc/ghi JSONB hoặc kiểu PostgreSQL đặc thù nếu schema dự án có. So sánh với test chạy embedded database để giải thích ranh giới nào không tương đương.

### Bài 3 — Full-flow với ba nguồn properties

Tạo `OrderReservationFlowIT` dùng PostgreSQL, Kafka, Inventory stub. Cố tình đặt `order.inventory.base-url` trong file profile và `@TestPropertySource` ở các địa chỉ không reachable, rồi đăng ký endpoint container qua `@DynamicPropertySource`. Kiểm tra giá trị effective **và** việc Inventory stub thực sự nhận HTTP request. Sau đó bỏ dynamic property để quan sát cách test thất bại và giải thích nguyên nhân.

### Bài 4 — Spring context cache

Thiết kế hai lớp có cấu hình Spring tương tự nhưng mỗi lớp tạo PostgreSQL container riêng. Quan sát nguy cơ context/DataSource giữ endpoint của class trước. Đề xuất hai giải pháp: shared container JVM-scoped với dữ liệu độc lập, hoặc context riêng theo class. So sánh thời gian startup và tính cô lập.

### Câu hỏi tự kiểm tra

1. `@ActiveProfiles` khác `@TestPropertySource` ở chức năng nào?
2. Vì sao không nên đặt mapped port Testcontainers cố định trong `application-integration.yml`?
3. `@DynamicPropertySource` đăng ký `Supplier` thay vì chỉ gán một string để làm gì?
4. Vì sao đọc đúng URL từ `Environment` chưa chắc HTTP client đã dùng URL đó?
5. `@TestConfiguration` và `@Profile` giải quyết hai vấn đề khác nhau ra sao?
6. Vì sao test HTTP chạy qua `RANDOM_PORT` có thể commit dữ liệu mà `@Transactional` trên JUnit method không rollback?
7. Cần thay đổi gì để test `@DataJpaTest` thật sự sử dụng PostgreSQL Testcontainers thay vì embedded DB?
8. Vì sao một cached Spring context có thể giữ URL container đã dừng?
9. Khi chạy Kafka test, vì sao `bootstrap-servers` đúng chưa đủ để bảo đảm consumer nhận event?
10. Làm sao chứng minh một feature flag đã tắt worker chứ không chỉ xuất hiện trong file config?

## 22. Checklist trước khi đưa cấu hình test vào CI

- [ ] Test mô tả rõ dependency nào là thật và dependency nào được stub/mock.
- [ ] `@ActiveProfiles` chọn profile rõ ràng; kiểm tra inheritance/combination.
- [ ] File profile chỉ chứa cấu hình tĩnh phù hợp môi trường kiểm thử.
- [ ] `@TestPropertySource`/`@SpringBootTest(properties)` chỉ override key cần cho lớp.
- [ ] Dynamic JDBC URL, Kafka bootstrap và HTTP stub URL được inject bằng cơ chế phù hợp Testcontainers.
- [ ] Không hardcode mapped port, địa chỉ production/staging hoặc secrets trong test resource.
- [ ] Xác minh effective property **và** bean/client thực sự sử dụng giá trị ấy.
- [ ] Không thay repository thật bằng mock khi test mục tiêu là SQL/transaction.
- [ ] `@TestConfiguration` bổ sung bean có trách nhiệm rõ, không ghi đè mơ hồ.
- [ ] Flags cho publisher/consumer/scheduler được ứng dụng đọc thật; test bật/tắt đúng phạm vi.
- [ ] Container lifecycle tương thích Spring context cache, không giữ endpoint đã stop.
- [ ] PostgreSQL migration, Kafka topic/group, HTTP stub và fixture được cô lập phù hợp.
- [ ] Hiểu ranh giới rollback test-managed transaction so với HTTP/Kafka worker transaction.
- [ ] Test bất đồng bộ chờ business outcome có giới hạn thay vì sleep cố định.
- [ ] Không tắt TLS verification hoặc proxy policy chỉ để che lỗi môi trường.
- [ ] CI chạy được từ runner sạch; log đủ profile/endpoint đã sanitize để chẩn đoán.
- [ ] Cấu hình được review như code nghiệp vụ, không phải “thứ vô hình chỉ để test xanh”.

## 23. Tổng kết

**Profiles, property sources và cấu hình test** tạo nên ranh giới thực của mọi integration test trong Spring. `@ActiveProfiles` chọn nhóm cấu hình và bean; Spring Boot Config Data cung cấp giá trị tĩnh; `@TestPropertySource` và `@SpringBootTest(properties)` override phạm vi test; `@DynamicPropertySource` hoặc cơ chế service connection nối endpoint Testcontainers động; `@TestConfiguration` bổ sung bean test-only. Chỉ khi những cơ chế đó được phối hợp với **vòng đời Spring context**, **transaction thật**, **fixture cô lập** và **assertions trên hành vi thực**, bộ test mới vừa đáng tin vừa ổn định trên CI. Đừng dừng ở việc đọc đúng một property: hãy xác minh ứng dụng đã kết nối đúng dependency và tạo đúng kết quả nghiệp vụ.
