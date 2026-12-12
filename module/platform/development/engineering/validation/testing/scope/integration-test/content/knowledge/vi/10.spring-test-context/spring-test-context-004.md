# @DynamicPropertySource để nối cấu hình hạ tầng động

> **Chương:** Spring TestContext  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — thiết kế integration test xác minh sự tương tác thật giữa API, service, database, messaging và dependency bên ngoài bằng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để chạy ổn định trong CI.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao endpoint, port, credential và tên tài nguyên của dependency kiểm thử phải được cấp **tại thời điểm chạy**, thay vì ghi cứng trong source code.
2. Khai báo đúng một phương thức `static @DynamicPropertySource` nhận `DynamicPropertyRegistry` và đăng ký thuộc tính qua `Supplier`.
3. Nối PostgreSQL Testcontainers, Kafka và HTTP stub vào Spring application context, đồng thời phân biệt cách dùng với `@ServiceConnection`, `@TestPropertySource` và profile.
4. Hiểu thứ tự khởi tạo, mức ưu tiên thuộc tính, cơ chế lazy evaluation và tác động của **Spring TestContext cache** lên vòng đời container/stub.
5. Thiết kế fixture, cleanup và assertion sau commit để test xác minh tích hợp thật, không chỉ chứng minh một URL đã được inject.
6. Phân tích các lỗi cấu hình thường gặp trên CI: connection refused, sai port, lấy property quá sớm, rò dữ liệu và dùng lại context trỏ vào dependency đã dừng.

## 1. Vì sao cấu hình động là yêu cầu của integration test?

Giả sử `Order API` chạy trong Spring Boot cần PostgreSQL và gọi `Payment API`. Trên máy A, PostgreSQL có thể được ánh xạ tới `127.0.0.1:49152`; trên CI, port có thể là `51627`. HTTP stub cũng chọn một port rảnh mỗi lần khởi tạo. Nếu file test ghi cứng `localhost:5432` hoặc `http://localhost:8089`, test sẽ chỉ chạy trong một môi trường nhất định, hoặc tệ hơn là kết nối vào dịch vụ khác đang nghe trên cùng port.

Vấn đề không chỉ nằm ở giá trị port. Spring phải biết địa chỉ **trước khi tạo `DataSource`, HTTP client, Kafka producer và các bean phụ thuộc**. Cập nhật biến Java sau khi context đã khởi tạo sẽ không bảo đảm các bean tự nhận giá trị mới.

`@DynamicPropertySource` là cơ chế của **Spring TestContext Framework** cho phép test đăng ký thuộc tính vào `Environment` của application context tại giai đoạn chuẩn bị context. Những thuộc tính này có thể lấy giá trị từ tài nguyên chỉ biết được sau khi runtime khởi tạo, chẳng hạn:

- JDBC URL, username, password của `PostgreSQLContainer`.
- Bootstrap servers của Kafka container.
- Base URL được WireMock hoặc MockWebServer cấp trên port ngẫu nhiên.
- Redis host/port, object-storage emulator endpoint.
- Namespace/topic/consumer group của một **test context**.

Nhờ vậy, mã nghiệp vụ chỉ cần đọc property như `spring.datasource.url` hay `app.payment.base-url`. Test là nơi **cấp giá trị kết nối**, còn service/repository/client giữ nguyên logic production.

## 2. Hiểu chính xác `@DynamicPropertySource`

### 2.1. Cú pháp cốt lõi

```java
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

class ExampleIntegrationTest {

    @DynamicPropertySource
    static void registerDynamicProperties(DynamicPropertyRegistry registry) {
        registry.add("app.remote.base-url",
                () -> "http://127.0.0.1:12345");
    }
}
```

Đây là đoạn **minh họa cú pháp**, không phải cấu hình khuyến nghị vì port đang được ghi cứng. Trong test thật, `Supplier` phải đọc endpoint do container hoặc stub thực sự cung cấp.

Các quy tắc quan trọng:

1. Method được đánh dấu `@DynamicPropertySource` là **`static`**, được Spring TestContext phát hiện khi chuẩn bị application context.
2. Nó nhận đúng một tham số kiểu `DynamicPropertyRegistry`.
3. `registry.add(String name, Supplier<Object> valueSupplier)` đăng ký tên thuộc tính và một hàm cung cấp giá trị.
4. `Supplier` thường được gọi **khi thuộc tính được resolve**, không nhất thiết ngay tại dòng `registry.add(...)`.
5. Các giá trị đăng ký được dùng bởi **Spring Environment/property binding**; chúng không tự thay đổi bean đã xây dựng trước đó và không tạo container.

### 2.2. `Supplier` khác một giá trị tĩnh

Ví dụ nên dùng khi đã khai báo `postgres`:

```java
registry.add("spring.datasource.url", postgres::getJdbcUrl);
registry.add("spring.datasource.username", postgres::getUsername);
registry.add("spring.datasource.password", postgres::getPassword);
```

Trong trường hợp này, `postgres::getJdbcUrl` là method reference; code không lấy địa chỉ container trong lúc khai báo biến static. Khi Spring cần bind datasource, property được cung cấp từ container đã có endpoint thực.

**Điểm dễ nhầm:** lazy supplier **không tự khởi động container**. Container/stub phải được khởi tạo và sẵn sàng theo cơ chế vòng đời phù hợp (JUnit extension, initializer, fixture lifecycle). Nếu Spring resolve property khi dependency chưa sẵn sàng, việc lấy URL hoặc tạo connection có thể thất bại.

Không nên đặt hành động có tác dụng phụ trong supplier:

```java
// Phản ví dụ: tạo namespace mới mỗi lần property được lấy.
registry.add("app.integration.namespace",
        () -> "it-" + UUID.randomUUID());
```

Vì supplier có thể được gọi nhiều lần, các bean khác nhau có thể nhận namespace khác nhau. Hãy tính giá trị ổn định một lần cho **vòng đời context**:

```java
static final String NAMESPACE =
        "it-" + UUID.randomUUID().toString().substring(0, 12);

@DynamicPropertySource
static void register(DynamicPropertyRegistry registry) {
    registry.add("app.integration.namespace", () -> NAMESPACE);
}
```

Nếu cần ID khác nhau cho từng lần gọi HTTP hoặc từng test method, hãy tạo **request ID, correlation ID, fixture key** ở mức method, thay vì ép Spring context khởi tạo lại cho mỗi invocation.

### 2.3. Độ ưu tiên thuộc tính

Các thuộc tính được thêm qua `@DynamicPropertySource` có **độ ưu tiên cao** trong cơ chế phân giải cấu hình test của Spring, cao hơn những nguồn thường dùng như `@TestPropertySource`, system properties, environment variables và application property sources.

Điều này có ích khi test cần chắc chắn dùng URL của stub, nhưng cũng tạo rủi ro: nếu profile đang khai báo `app.payment.base-url` trỏ tới sandbox, một `@DynamicPropertySource` trong test vẫn có thể ghi đè property ấy để trỏ tới stub.

Vì vậy cần:

- Chỉ đăng ký các property cần override.
- Dùng test class/profile riêng cho **local stub** và **provider sandbox**.
- Kiểm tra giá trị hiệu lực khi chẩn đoán lỗi, nhưng **không in password/token**.
- Không giả định một thay đổi trong `application-test.yml` sẽ có hiệu lực khi có dynamic property cùng tên.

### 2.4. Nó không phải DI container riêng

`@DynamicPropertySource` chỉ đăng ký **cấu hình**. Nó không:

- Tạo database schema hoặc chạy Flyway/Liquibase thay cho ứng dụng.
- Sinh topic Kafka hoặc tự khởi động consumer.
- Đảm bảo dịch vụ trả kết quả nghiệp vụ đúng.
- Tạo secret thật hay tự kết nối sandbox.
- Reset dữ liệu, transaction, cache, mock hoặc stub sau mỗi test.

Một integration test đúng vẫn cần fixture, hành động và assertion qua ranh giới mục tiêu.

## 3. Vòng đời từ JUnit đến Spring TestContext

Với một lớp test dùng JUnit Jupiter, Spring Boot và Testcontainers, dòng chảy thường là:

```mermaid
flowchart TD
    A["JUnit Jupiter nhận diện test class"] --> B["Testcontainers extension<br/>quản lý static @Container"]
    B --> C["Container khởi động và có mapped port"]
    C --> D["Spring TestContext chuẩn bị<br/>ApplicationContext"]
    D --> E["@DynamicPropertySource<br/>đăng ký Supplier vào Environment"]
    E --> F["Spring tạo DataSource,<br/>HTTP client và các bean"]
    F --> G["Test dùng HTTP/JDBC/broker thực"]
    G --> H["Assert trạng thái sau commit<br/>và cleanup fixture"]
    H --> I["Kết thúc class: giải phóng<br/>context / container / stub"]
```

Sơ đồ mô tả **cách phối hợp phổ biến**, không thay thế việc xác minh vòng đời của extension và ứng dụng. Các phần việc có thể chồng lấn ở từng framework/version. Điều bắt buộc là dependency đã có thông tin kết nối hợp lệ **trước khi bean cần dùng nó khởi tạo**.

### 3.1. `@Container` static

Với JUnit 5 và `@Testcontainers`, một `static @Container` thường được khởi động trước các test trong class và dừng sau khi class hoàn tất. Container ở mức instance có vòng đời ngắn hơn. Trong ví dụ dùng chung Spring context, container static giúp các invocation của class dùng chung một PostgreSQL engine.

Lưu ý: **static không có nghĩa là container chạy suốt cả test suite**. Nếu Spring cache application context qua các class trong khi Testcontainers extension đã dừng container của class trước, datasource/client trong context được tái sử dụng có thể trỏ vào tài nguyên không còn tồn tại.

### 3.2. Spring context có thể được cache

Spring TestContext cache application context theo cấu hình test/context. Các method trong cùng class thường dùng một context; những class khác với cấu hình tương đương cũng có thể dùng lại context. Dynamic property được đăng ký theo phương thức/metadata context, không phải một lời hứa rằng context sẽ được dựng lại mỗi khi một container/biến static đổi.

Hai cách xử lý thường gặp:

- **Vòng đời theo class:** dùng `@DirtiesContext(classMode = AFTER_CLASS)` khi container/stub được dừng cuối class để context cũ không bị lớp sau tái sử dụng. Đổi lại suite khởi tạo context thường xuyên hơn.
- **Vòng đời theo suite:** quản lý container và stub đủ lâu cho toàn bộ các context dùng chúng, với quy tắc khởi tạo/dừng và cô lập dữ liệu rõ ràng.

Nếu các test subclass kế thừa cùng một `@DynamicPropertySource` nhưng có các dynamic values khác nhau, context cache có thể gây nhầm lẫn. Spring khuyến nghị `@DirtiesContext` khi các subclass cần giá trị động khác nhau để bảo đảm context được tạo lại đúng cấu hình.

### 3.3. HTTP stub phải có trước lúc client bind URL

Một HTTP client Spring Boot thường được tạo khi context refresh. Nếu WireMock bắt đầu **trong `@BeforeEach`**, còn dynamic supplier được resolve trước đó, client có thể nhận URL rỗng hoặc stub chưa có port. Có thể khởi động stub trong một static initializer hoặc cơ chế quản lý sẵn trước context, sau đó dừng khi class kết thúc và xử lý context caching cho phù hợp.

## 4. Ví dụ tích hợp: PostgreSQL Testcontainers và WireMock

### 4.1. Giả định của ứng dụng mẫu

Giả sử ứng dụng Order có:

- `POST /orders` nhận `requestId`, `sku` và `quantity`.
- `OrderService` gọi `PaymentHttpClient` bằng HTTP tới `POST /charges`, sau đó ghi `orders` vào PostgreSQL.
- HTTP client lấy `app.payment.base-url` và `app.payment.api-token` từ Spring configuration.
- Khi provider (được stub trong test) trả `AUTHORIZED`, API trả `201 Created` và lưu `payment_status = 'AUTHORIZED'`.
- Schema/migration, driver PostgreSQL và bean client đã tồn tại trong ứng dụng.

Ta muốn **giữ HTTP server thật, client HTTP thật và PostgreSQL thật**, chỉ thay payment provider bằng HTTP stub có thể điều khiển.

### 4.2. Mẫu code JUnit 5 / Spring Boot

```java
import java.util.Map;
import java.util.UUID;

import com.github.tomakehurst.wiremock.WireMockServer;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.options;
import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class OrderDynamicPropertiesIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    static final WireMockServer paymentStub =
            new WireMockServer(options().dynamicPort());

    static final String namespace =
            "it-" + UUID.randomUUID().toString().substring(0, 12);

    static {
        // Khởi động trước khi Spring tạo payment client.
        paymentStub.start();
    }

    @DynamicPropertySource
    static void dynamicProperties(DynamicPropertyRegistry registry) {
        // Thông tin kết nối PostgreSQL do Testcontainers cấp.
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);

        // Cổng HTTP stub do WireMock cấp tại runtime.
        registry.add("app.payment.base-url", paymentStub::baseUrl);
        registry.add("app.payment.api-token", () -> "stub-only-token");

        // Giá trị ổn định theo Spring test context.
        registry.add("app.integration.namespace", () -> namespace);
    }

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;

    @BeforeEach
    void clearPaymentStub() {
        paymentStub.resetAll();
    }

    @AfterAll
    static void stopPaymentStub() {
        paymentStub.stop();
    }

    @Test
    void writesAuthorizedOrderThroughRealHttpAndDatabase() {
        String requestId = namespace + "-" + UUID.randomUUID();

        paymentStub.stubFor(post(urlEqualTo("/charges"))
                .withHeader("Authorization",
                        equalTo("Bearer stub-only-token"))
                .withRequestBody(matchingJsonPath(
                        "$.idempotencyKey", equalTo(requestId)))
                .willReturn(aResponse()
                        .withStatus(200)
                        .withHeader("Content-Type", "application/json")
                        .withBody("""
                                {"authorizationId":"auth-test-1",
                                 "status":"AUTHORIZED"}
                                """)));

        try {
            var response = http.postForEntity("/orders",
                    Map.of("requestId", requestId,
                           "sku", "BOOK-1",
                           "quantity", 1),
                    Map.class);

            assertThat(response.getStatusCode())
                    .isEqualTo(HttpStatus.CREATED);

            // HTTP client thực đã gửi request đến stub.
            paymentStub.verify(1, postRequestedFor(urlEqualTo("/charges"))
                    .withHeader("Authorization",
                            equalTo("Bearer stub-only-token"))
                    .withRequestBody(matchingJsonPath(
                            "$.idempotencyKey", equalTo(requestId))));

            // Trạng thái đã được commit trong PostgreSQL thật.
            Integer rows = jdbc.queryForObject("""
                    select count(*) from orders
                    where request_id = ?
                      and payment_status = 'AUTHORIZED'
                    """, Integer.class, requestId);
            assertThat(rows).isEqualTo(1);
        } finally {
            // Chỉ xóa fixture của lần chạy này; nếu schema có FK/outbox,
            // cleanup phải bao gồm các bảng liên quan theo thứ tự phù hợp.
            jdbc.update(
                    "delete from orders where request_id = ?", requestId);
        }
    }
}
```

### 4.3. Vì sao đây là integration test có ý nghĩa?

1. `@SpringBootTest(RANDOM_PORT)` mở HTTP server thực trong test; `TestRestTemplate` thực hiện request qua ranh giới HTTP.
2. `PostgreSQLContainer` cung cấp PostgreSQL engine thật và port động. `@DynamicPropertySource` lấy đúng JDBC URL/credential do container cấp, không đoán `localhost:5432`.
3. `PaymentHttpClient` của ứng dụng dùng cùng property name trong production và test. Trong test, base URL được đổi thành WireMock nhưng HTTP serialization, header, status handling và client code vẫn thực thi.
4. `paymentStub.verify(...)` quan sát request thật đến stub; truy vấn SQL xác minh trạng thái thật sau commit.
5. `requestId` duy nhất cô lập fixture; `paymentStub.resetAll()` cô lập mapping và request journal mỗi test; cleanup DB tách riêng vì server đã commit dữ liệu.

**Giới hạn bằng chứng:** test trên không kiểm tra provider thật, TLS/authentication đối với provider, Kafka delivery hoặc hành vi production database cluster. Nếu cần, tạo test sandbox/contract hoặc messaging riêng. `@DynamicPropertySource` không mở rộng những ranh giới được kiểm tra; nó chỉ giúp nối dependency đúng cách.

**Về khả năng chạy:** code là mẫu cho Spring Boot, Testcontainers và WireMock tương thích; endpoint, schema, DTO, property name, transaction, migration và thư viện cần được điều chỉnh theo project cụ thể. Ví dụ giả định Spring Boot 3.1+ hoặc phiên bản tương thích, Java 17+ và WireMock hỗ trợ API đang dùng.

## 5. Dùng `@ServiceConnection` khi nào?

Từ Spring Boot 3.1, `@ServiceConnection` hỗ trợ tạo **connection details** cho những dịch vụ container được Spring Boot nhận diện. Với PostgreSQL, có thể thay ba JDBC property trong ví dụ bằng:

```java
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;

@Container
@ServiceConnection
static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");
```

Khi có `spring-boot-testcontainers` và loại container được hỗ trợ, Spring Boot có thể dùng connection details này để tạo datasource. Lúc đó phương thức `@DynamicPropertySource` của ví dụ chỉ cần các property **ứng dụng tự định nghĩa** như HTTP stub base URL, API token giả và namespace:

```java
@DynamicPropertySource
static void dynamicProperties(DynamicPropertyRegistry registry) {
    registry.add("app.payment.base-url", paymentStub::baseUrl);
    registry.add("app.payment.api-token", () -> "stub-only-token");
    registry.add("app.integration.namespace", () -> namespace);
}
```

**Không tự động dùng cả `@ServiceConnection` và `@DynamicPropertySource` cho cùng datasource nếu không có lý do rõ ràng.** Chúng đi qua các cơ chế cấu hình khác nhau (connection details và Environment properties); khi cùng tồn tại, phải biết thành phần ứng dụng nào đọc cái nào, tránh hai endpoint không nhất quán.

| Tình huống | Gợi ý |
| --- | --- |
| PostgreSQL/Redis/Kafka container thuộc nhóm Spring Boot hỗ trợ và dùng Boot 3.1+ | Ưu tiên `@ServiceConnection` khi phù hợp |
| Dịch vụ tự viết, custom HTTP client, base URL của stub | `@DynamicPropertySource` cho tên property của ứng dụng |
| Dùng Spring TestContext mà không có Spring Boot Testcontainers integration | `@DynamicPropertySource` là cơ chế tổng quát |
| Cần endpoint/credential từ staging hoặc sandbox có sẵn | Profile + cấu hình môi trường/secret manager; dynamic registration chỉ khi có ích |

`@DynamicPropertySource` thuộc Spring TestContext; nó **không yêu cầu** project phải sử dụng Spring Boot 3.1+. `@ServiceConnection` mới là cơ chế tích hợp của Spring Boot với Testcontainers ở các phiên bản hỗ trợ.

## 6. Nối Kafka, Redis và các dependency khác

### 6.1. Kafka bootstrap server và namespace

Với bài test producer/consumer, broker phải chạy thực khi mục tiêu là xác minh Kafka protocol, serialization, topic/key/offset. Cấu hình có thể tương tự:

```java
// Giả định đã khai báo static Kafka container được JUnit quản lý,
// topic/group name có vòng đời ổn định cho test context:
static final String TOPIC = "it-" + UUID.randomUUID() + ".orders";
static final String GROUP = "it-" + UUID.randomUUID() + ".projection";

@DynamicPropertySource
static void registerMessaging(DynamicPropertyRegistry registry) {
    registry.add("spring.kafka.bootstrap-servers",
            kafka::getBootstrapServers);
    registry.add("app.events.order-topic", () -> TOPIC);
    registry.add("app.events.consumer-group", () -> GROUP);
}
```

Đây là **đoạn minh họa**, không phải class có thể compile độc lập: biến `kafka` phải là container/đối tượng đã được tạo phù hợp với module Testcontainers đang sử dụng, và code ứng dụng phải đọc `app.events.order-topic`/`app.events.consumer-group`. Nếu chạy test producer/consumer, phải tạo topic hoặc thiết kế auto-creation chủ đích, bảo đảm consumer đã sẵn sàng trước khi phát event, và kiểm chứng tác dụng phụ với polling có deadline.

**Phân biệt hai chuyện:** `spring.kafka.bootstrap-servers` chỉ hướng kết nối broker; `TOPIC`/`GROUP` là tên tài nguyên để cô lập dữ liệu/offset. Nối đúng broker chưa đủ nếu hai suite vẫn chia sẻ topic/group và đọc nhầm sự kiện.

### 6.2. Redis host/port

Với một Redis container, các property có thể là:

```java
registry.add("spring.data.redis.host", redis::getHost);
registry.add("spring.data.redis.port", redis::getFirstMappedPort);
registry.add("app.cache.key-prefix", () -> NAMESPACE + ":");
```

Đây là ví dụ cho **Spring Boot 3.x** nếu ứng dụng dùng thuộc tính tương ứng và Redis container đã được khai báo. Mapped port chỉ hợp lệ khi container đã khởi động. Key prefix giúp tách dữ liệu nhưng không thay cho cơ chế reset/cleanup và không bảo vệ khỏi lệnh `FLUSHALL` trên Redis dùng chung.

### 6.3. Dịch vụ cloud emulator hoặc HTTP mock

Với S3 emulator, local cloud service hoặc HTTP stub, khai báo thuộc tính của client ứng dụng (ví dụ `app.storage.endpoint`). Vẫn cần quyết định những gì test thực sự chứng minh: emulator cho thấy SDK/serialization phù hợp với implementation mô phỏng, không tự chứng minh IAM, quota và hành vi cloud thực; HTTP stub kiểm tra client qua giao thức HTTP nhưng không chứng minh provider thật tương thích.

## 7. Dữ liệu động và cấu hình không nên trộn lẫn

| Dữ liệu | Ví dụ | Nên được tạo khi nào? | Vì sao |
| --- | --- | --- | --- |
| **Endpoint dùng cho context** | JDBC URL, stub base URL | Trước khi bean cần dùng kết nối được tạo | DataSource/client thường bind cấu hình khi context refresh |
| **Secret test cục bộ** | Password của Testcontainers, token stub giả | Lúc dependency khởi tạo; truyền qua registry | Không cần hardcode token/port của hệ thống ngoài |
| **Sandbox secret** | Token nhà cung cấp | CI secret manager/workload identity | Không commit, không log, phải có quyền tối thiểu |
| **Namespace theo context** | Topic name, Redis prefix | Một lần theo vòng đời context | Bean producer/consumer có thể chốt resource name lúc khởi tạo |
| **Fixture theo invocation** | `requestId`, `eventId`, SKU riêng | `@BeforeEach` hoặc trong mỗi `@Test` | Ngăn dữ liệu test trước ảnh hưởng test sau |
| **Kết quả/bằng chứng** | HTTP status, DB rows, broker record | Sau khi hành động thực hoàn tất | Thu thập sau commit/consume để có ý nghĩa |

Một lỗi điển hình là dùng `registry.add("app.events.topic", () -> UUID...)` rồi thấy producer và consumer nối hai topic khác nhau. Supplier **không phải bộ cấp ID cho từng request**. Nếu cần biến đổi property giữa các test, hãy thiết kế các context/lớp tách biệt hoặc một lớp runtime context riêng cho từng request theo đúng kiến trúc.

## 8. So sánh với các cơ chế cấu hình của Spring TestContext

| Cơ chế | Cấp giá trị vào đâu? | Dùng khi | Điều cần lưu ý |
| --- | --- | --- | --- |
| `@ActiveProfiles("integration")` | Kích hoạt profile, chọn property sources/beans tương ứng | Chọn cấu hình test tĩnh, timeout, mức log | Profile không tự biết port container động |
| `application-integration.yml` | Property source của Spring Boot profile | Cấu hình không nhạy cảm, ít thay đổi | Không commit token thật hoặc production endpoint |
| `@TestPropertySource` | Property source của TestContext | Override giá trị đã biết trong test | Không tiện lấy mapped port chỉ xuất hiện lúc chạy |
| `@DynamicPropertySource` | Dynamic test property source với supplier | JDBC URL, stub URL, Kafka bootstrap, namespace theo context | Phải quản lý lifecycle, method static, source có ưu tiên cao |
| `@ServiceConnection` | Spring Boot connection details | Container dịch vụ được Boot hỗ trợ | Phụ thuộc Spring Boot/testcontainers integration; không thay mọi custom property |
| Biến môi trường/secret manager | Runtime config của tiến trình hoặc workload | Sandbox URL, credential, identity | Cần fail-fast và chống rò secret |

Ví dụ:

```java
@ActiveProfiles("integration")
@TestPropertySource(properties = {
    "app.payment.connect-timeout=1s",
    "app.background-jobs.enabled=false"
})
@SpringBootTest
class PaymentIntegrationIT {
    // @DynamicPropertySource được khai báo nếu cần endpoint động.
}
```

`@TestPropertySource` phù hợp với những tham số tĩnh, còn base URL phụ thuộc port từ WireMock là trường hợp điển hình cho `@DynamicPropertySource`. Những tên `app.*` chỉ là ví dụ; ứng dụng phải thực sự có bean sử dụng các property đó.

## 9. Bẫy thường gặp và cách chẩn đoán

### 9.1. Đăng ký property sau khi context đã khởi tạo

**Triệu chứng:** HTTP client vẫn gọi URL mặc định dù `@BeforeEach` đã sửa biến static.

**Nguyên nhân:** client được tạo khi Spring context refresh; thay biến Java sau đó không thay đổi binding trước đó.

**Cách xử lý:** khởi động stub/container và cung cấp base URL qua dynamic property trước khi context tạo client. Nếu muốn endpoint khác cho mỗi invocation, dùng test class/context riêng hoặc thiết kế client hỗ trợ endpoint theo request có chủ đích.

### 9.2. Supplier lấy mapped port của container chưa chạy

**Triệu chứng:** lỗi port chưa ánh xạ hoặc không kết nối được database trong lúc tạo datasource.

**Nguyên nhân:** container lifecycle chưa bảo đảm tài nguyên khởi động trước khi property được đọc.

**Cách xử lý:** khai báo `@Testcontainers` + static `@Container` đúng, hoặc tự quản lý start sớm theo một chiến lược nhất quán. Không gọi `getMappedPort` với giả định container có thể chưa chạy.

### 9.3. Spring context cache trỏ đến container đã dừng

**Triệu chứng:** test class đầu pass, class sau fail `Connection refused` dù cùng `@DynamicPropertySource`.

**Nguyên nhân:** context cache giữ `DataSource`/client, trong khi container/stub của class trước đã dừng.

**Cách xử lý:** căn chỉnh vòng đời resource với context cache; dùng `@DirtiesContext(AFTER_CLASS)` khi tài nguyên sống theo class, hoặc dùng container/stub có vòng đời suite được quản lý rõ. `@DirtiesContext` có chi phí khởi tạo lại context, cần cân nhắc.

### 9.4. Hai nguồn cấu hình cùng ghi một property

**Triệu chứng:** sửa `application-integration.yml` nhưng test vẫn kết nối tới endpoint cũ.

**Nguyên nhân:** dynamic property cùng tên có ưu tiên cao.

**Cách xử lý:** rà soát profile, `@TestPropertySource` và `@DynamicPropertySource`; dùng một nguồn cấp kết nối làm chủ cho mỗi kịch bản. Không chuyển URL sandbox thành URL production mặc định nếu biến thiếu.

### 9.5. Cố định port và truy cập nhầm `localhost`

**Triệu chứng:** chạy local được nhưng CI container không kết nối vào `127.0.0.1`.

**Nguyên nhân:** `localhost` là network namespace của tiến trình/container đang chạy. Khi test JVM chạy trong một container riêng, `localhost` không nhất thiết là host chạy Docker daemon hay container dependency.

**Cách xử lý:** lấy `getJdbcUrl()`/`getHost()`/`getMappedPort()` hoặc endpoint thực phù hợp topology; không tự ghép `localhost:5432`. Với nhiều container trong cùng Docker network, sử dụng alias/service DNS được cấu hình thay vì port ánh xạ ra host.

### 9.6. Cho rằng truyền đúng URL nghĩa là test đã kiểm chứng đúng

**Triệu chứng:** context load thành công nhưng migration lỗi, repository không lưu, hoặc Kafka consumer chưa nhận được event.

**Nguyên nhân:** property injection chỉ giúp **nối đường**. Bảo đảm tích hợp đòi hỏi các hành động và assertion quan sát được.

**Cách xử lý:** gọi API/service thật; kiểm tra bản ghi đã commit, request HTTP tới stub, topic và consumer khi đúng phạm vi. Đối với async flow, dùng polling có deadline; không dùng `Thread.sleep` cố định thay cho bằng chứng.

### 9.7. In secret khi debug

**Triệu chứng:** token/password xuất hiện trong test logs, stack trace tùy chỉnh hoặc CI artifacts.

**Cách xử lý:** chỉ log loại môi trường, tên property và endpoint không nhạy cảm; che `Authorization`, `password`, private key và dữ liệu cá nhân. Credential thật của sandbox phải được cấp qua CI secret manager và không được dùng trong test gọi stub.

### 9.8. Test song song dùng chung namespace và cleanup

**Triệu chứng:** test pass riêng nhưng fail ngẫu nhiên khi chạy toàn suite.

**Nguyên nhân:** container được share, còn fixture/topic/group/Redis prefix lại không tách; teardown của test này xóa dữ liệu của test khác.

**Cách xử lý:** dùng request ID, event ID, schema/topic/group hoặc prefix theo run/context; chỉ dọn tài nguyên đã được cấp cho test. Không `TRUNCATE`, `FLUSHALL` hay xóa topic dùng chung nếu không sở hữu độc quyền.

### Bảng đối chiếu lỗi

| Lỗi quan sát | Cần kiểm tra trước tiên | Hướng sửa |
| --- | --- | --- |
| `Connection refused` khi tạo `DataSource` | Container có chạy không; JDBC URL nào có hiệu lực? | Lifecycle + dynamic JDBC properties |
| `IllegalStateException` khi lấy mapped port | Container đã start chưa? | Start/wait trước khi property resolve |
| HTTP client gọi host ngoài ý muốn | Property binding, dynamic override, profile | Một nguồn cấp URL; kiểm tra allowlist khi sandbox |
| Kafka nhận nhầm event | Topic, group ID, event correlation, offset | Namespace riêng và assert đúng event |
| Context test sau lỗi nhưng test trước pass | Resource đã dừng, cache reuse | `@DirtiesContext` hoặc shared lifecycle |
| Assertion DB dao động | Fixture trùng, transaction/cleanup không đúng | Dữ liệu riêng; commit trước khi đọc |
| Sandbox test 401/429 | Secret/scope/quota/endpoint | Kiểm tra config an toàn, tách lỗi provider khỏi lỗi nghiệp vụ |

## 10. Transaction, fixture và test bất đồng bộ

Giả sử test gọi `POST /orders` qua HTTP server thực. Dù test JUnit có `@Transactional`, transaction gắn trên method test **không tự rollback** các transaction đã commit trong thread xử lý HTTP của server. `@DynamicPropertySource` cũng không thay đổi quy tắc ấy.

Một chiến lược phù hợp:

1. Seed fixture với business key riêng và **commit trước HTTP request**; tránh giữ lock trong transaction của test khi server cần đọc cùng row.
2. Thực hiện HTTP request bằng client thật vào server Spring Boot.
3. Đọc database sau khi response có ý nghĩa commit, hoặc polling khi yêu cầu nghiệp vụ thực thi bất đồng bộ.
4. Truy vấn đúng business/correlation key để không đọc nhầm dữ liệu từ test khác.
5. Cleanup theo thứ tự khóa ngoại hoặc dùng database/schema riêng; đợi worker bất đồng bộ hoàn tất nếu có.

Nếu test Kafka producer/consumer, việc registry cấp đúng `bootstrap-servers` **không đồng nghĩa** producer đã publish và consumer đã xử lý. Cần xác minh record hoặc hiệu ứng downstream. Dùng điều kiện chờ như:

```java
// Minh họa; orderId, repository và Awaitility được cấu hình ở test thật.
await().atMost(Duration.ofSeconds(15)).untilAsserted(() -> {
    var state = orderReadModelRepository.findByOrderId(orderId);
    assertThat(state).isPresent();
    assertThat(state.get().status()).isEqualTo("RESERVED");
});
```

Với message có thể được giao lại, assert **tác dụng phụ idempotent**, không mặc định listener chỉ được gọi một lần. Nếu không có dữ liệu đầu ra quan sát được, bài test cần bổ sung cơ chế ghi nhận/bộ đọc test thay vì dùng wait không giới hạn.

## 11. Bài tập: thay hardcode bằng dynamic properties

### Đề bài

Bạn nhận một lớp integration test có cấu hình:

```java
@SpringBootTest
class SubscriptionIT {
    // Phản ví dụ: hardcode hạ tầng, dễ hỏng trên CI.
    static final String JDBC = "jdbc:postgresql://localhost:5432/subscriptions";
    static final String KAFKA = "localhost:9092";
    static final String PAYMENT = "http://localhost:8089";
}
```

Ứng dụng có `POST /subscriptions`, lưu PostgreSQL, ghi outbox và dùng payment HTTP client. Một test messaging khác cần Kafka thật.

**Yêu cầu:**

1. Giữ PostgreSQL thực nhưng chạy từ Testcontainers với port ngẫu nhiên.
2. Để client HTTP thực gọi WireMock ở port ngẫu nhiên, xử lý `AUTHORIZED` và `503` trong hai test riêng.
3. Trong test messaging, lấy bootstrap servers từ Kafka Testcontainers và dùng topic/group namespace riêng.
4. Giữ mỗi business key riêng theo test, không xóa dữ liệu của runner khác.
5. Nêu rõ khi nào phải dùng `@DirtiesContext`, khi nào nên dùng vòng đời resource chung.

### Một lời giải mẫu cho phần cấu hình

```java
// Trong test class đã khai báo postgres, paymentStub và namespace:
@DynamicPropertySource
static void testConnections(DynamicPropertyRegistry registry) {
    registry.add("spring.datasource.url", postgres::getJdbcUrl);
    registry.add("spring.datasource.username", postgres::getUsername);
    registry.add("spring.datasource.password", postgres::getPassword);
    registry.add("app.payment.base-url", paymentStub::baseUrl);
    registry.add("app.integration.namespace", () -> namespace);
}
```

Đối với Kafka, thêm `registry.add("spring.kafka.bootstrap-servers", kafka::getBootstrapServers)` vào **lớp test messaging có khai báo Kafka container phù hợp**. Nếu app cần topic/group name, đăng ký thêm các property thực của ứng dụng, đồng thời bảo đảm provisioning topic và consumer readiness.

**Đáp án về kiểm chứng:** Trong bài API → DB, không chỉ assert HTTP 201; phải xác minh subscription/outbox row tương ứng sau commit. Trong bài HTTP client, verify request thực đến WireMock, payload và trạng thái nghiệp vụ sau `503`. Trong bài Kafka, xác minh event qua broker và tác dụng downstream với correlation ID. Không có bước nào được suy ra chỉ từ việc registry đã trả đúng URL.

### Câu hỏi tự đánh giá

- **Vì sao dùng `Supplier` thay vì tạo URL cố định?** Vì địa chỉ/port dependency chỉ được biết tại runtime, và property được resolve khi Spring cần cấu hình.
- **Có thể khởi động WireMock trong `@BeforeEach` rồi mới cấp base URL cho bean không?** Không nên nếu bean đã được tạo trước `@BeforeEach`; phải có endpoint hợp lệ trước lúc context tạo client.
- **Static `@Container` có tự bảo đảm Spring context không còn cache sau class?** Không; context cache và container lifecycle là hai cơ chế khác nhau.
- **Đăng ký `spring.datasource.url` có làm schema tự tồn tại không?** Không; migration/schema phải được ứng dụng hoặc test chuẩn bị.
- **Tại sao gọi `@DynamicPropertySource` cho mỗi invocation của `@ParameterizedTest` là không phù hợp?** Vì nó gắn với việc chuẩn bị context, không phải cơ chế cập nhật property riêng cho mỗi method; hãy truyền dữ liệu biến thể qua fixture/request.
- **Nếu test muốn kiểm tra provider thật, WireMock đủ chưa?** Chưa; cần contract verification hoặc sandbox test có credential test và endpoint được kiểm soát.

## 12. Checklist đưa bài kiểm thử vào CI

- [ ] Method `@DynamicPropertySource` là `static` và nhận đúng `DynamicPropertyRegistry`.
- [ ] Mỗi property name khớp bean/configuration thực của ứng dụng; không dùng tên `app.*` tự đặt mà không có code đọc.
- [ ] Supplier lấy địa chỉ thực từ container/stub, không ghi cứng port động.
- [ ] Container/stub sẵn sàng trước khi Spring resolve endpoint hoặc tạo client.
- [ ] Không dùng supplier sinh ID/namespace khác nhau mỗi lần property được đọc.
- [ ] Tôi kiểm tra nguồn property có ưu tiên cao nhất và tránh override ngoài ý muốn từ profile/sandbox.
- [ ] Tôi chỉ dùng `@ServiceConnection` khi Spring Boot và container type hỗ trợ, không chồng chéo cấu hình datasource.
- [ ] Spring context cache và container/stub lifecycle khớp nhau; `@DirtiesContext` được dùng có lý do.
- [ ] Fixture, request ID và event ID riêng theo invocation; teardown chỉ dọn dữ liệu của test.
- [ ] Test HTTP qua server thật không trông chờ rollback của transaction method JUnit.
- [ ] Khi test messaging, topic/group/consumer readiness và eventual consistency được thiết kế rõ.
- [ ] Cấu hình sandbox/credential thật đến từ secret manager và không xuất hiện trong log/source.
- [ ] Assertions kiểm tra kết quả ở ranh giới cần xác minh, không chỉ context load hoặc property được inject.
- [ ] Khi test lỗi, báo cáo đủ thông tin để phân biệt lỗi cấu hình, hạ tầng, transaction và nghiệp vụ.

## Ghi nhớ

`@DynamicPropertySource` nối Spring TestContext với **thông tin hạ tầng chỉ xuất hiện lúc chạy** thông qua `DynamicPropertyRegistry` và các `Supplier`. Kết hợp đúng với JUnit, Testcontainers, WireMock và Spring context lifecycle, nó giúp một bộ test dùng HTTP, SQL và messaging thật mà không phụ thuộc cổng máy lập trình viên hay CI runner. Tuy nhiên, đăng ký property chỉ là **bước kết nối**: một integration test đáng tin cậy còn cần môi trường sẵn sàng, fixture cô lập, hiểu ranh giới transaction, kiểm tra tác dụng phụ sau commit/consume và dọn dữ liệu an toàn.
