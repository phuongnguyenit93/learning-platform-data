# Tách cấu hình endpoint, credential và namespace khỏi mã test

> **Chương:** Môi trường và dependency  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và các phụ thuộc bên ngoài. Bài học sử dụng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu nhằm tạo bộ integration test có thể chạy lặp lại trong CI.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt rõ **endpoint**, **credential** và **namespace**; xác định ai sở hữu, ai cấp phát và vòng đời của từng loại cấu hình.
2. Giữ URL, port, connection string và thông tin xác thực của dependency ngoài **khỏi các giá trị cố định trong mã kiểm thử**.
3. Cấu hình Spring Boot/Spring TestContext để nhận địa chỉ Testcontainers, HTTP stub hoặc sandbox tại thời điểm chạy.
4. Thiết kế namespace riêng cho database, Kafka, Redis, object storage và fixture để giảm va chạm dữ liệu khi test chạy lại hoặc chạy song song.
5. Đặt nguyên tắc bảo vệ secret, kiểm soát endpoint và dọn tài nguyên để test có thể chạy trên máy lập trình viên lẫn CI.
6. Chẩn đoán lỗi do sai cấu hình mà không nhầm với lỗi nghiệp vụ, transaction hoặc cơ chế messaging.

## 1. Tại sao phải tách cấu hình khỏi mã test?

Một bài integration test không chỉ gọi hàm Java. Nó khởi tạo Spring context, mở kết nối JDBC, giao tiếp HTTP, tạo hoặc đọc Kafka message và có thể kết nối dịch vụ bên ngoài. Nếu địa chỉ, credential và tên tài nguyên bị viết cứng trong mã test, test sẽ phụ thuộc vào máy chạy và dễ can thiệp trạng thái của bài khác.

Ví dụ kém an toàn và khó tái lập:

```java
// Minh họa phản ví dụ: không làm theo.
String jdbcUrl = "jdbc:postgresql://localhost:5432/orders";
String password = "company-db-password";
String paymentUrl = "https://api.payment.example/charges";
String topic = "orders-production";

// Một ngày nào đó test chạy trên CI, localhost không có PostgreSQL;
// hoặc cấu hình bị sao chép và request chạm nhầm dịch vụ thật.
```

Các giá trị trên trộn lẫn ba vấn đề khác nhau:

- **Endpoint** là *kết nối tới đâu*: host, port, URL, database, broker bootstrap server, base path hoặc protocol.
- **Credential** là *ai được quyền kết nối*: API token, password, client certificate, OAuth credential hoặc IAM role.
- **Namespace** là *tài nguyên nào thuộc lần chạy này*: schema, database, topic, consumer group, cache key prefix, bucket path, queue name, tenant/test-run ID.

Ba loại cấu hình có vòng đời khác nhau. Một địa chỉ container có thể thay đổi theo mỗi lần chạy; một credential sandbox thường được cấp và xoay vòng riêng; một namespace cần đủ duy nhất để hai test không đọc hoặc xóa dữ liệu của nhau.

**Nguyên tắc trọng tâm:** Mã test mô tả **hành vi cần kiểm chứng**. Môi trường chạy chịu trách nhiệm cung cấp **đích kết nối, quyền truy cập và phạm vi tài nguyên**. Spring TestContext hoặc một lớp cấu hình tập trung nối hai phần ấy với nhau.

## 2. Phân loại cấu hình trước khi thiết kế test

| Loại | Ví dụ | Nguồn thích hợp | Có được ghi cứng trong mã? |
| --- | --- | --- | --- |
| Endpoint database | JDBC URL, username, port | `@ServiceConnection`/`@DynamicPropertySource` từ Testcontainers hoặc cấu hình môi trường | Không ghi cứng port/container host |
| Endpoint HTTP ngoài | `payment.base-url`, URL stub, sandbox base URL | HTTP stub khởi tạo ở cổng ngẫu nhiên; env var cho sandbox | Không gắn vào test nghiệp vụ |
| Messaging endpoint | Kafka `bootstrap.servers`, schema registry URL | KafkaContainer/RedpandaContainer hoặc cấu hình hệ thống test | Không mặc định `localhost:9092` |
| Credential thật | Password, API key, access token, TLS private key | Secret manager, CI secret, env var hoặc workload identity | **Không** ghi vào mã, YAML commit, log hoặc assertion message |
| Credential giả dùng cục bộ | `local-stub-token`, test username giả | Test fixture hoặc dynamic property của HTTP stub | Có thể dùng chuỗi giả vô hại, ghi rõ phạm vi |
| Namespace | `it-<run-id>`, Kafka group, Redis key prefix, schema | Bộ cấp phát tài nguyên của test/CI | Quy tắc đặt tên có thể nằm trong code; **giá trị cố định dùng chung** không phù hợp |
| Hành vi test | Timeout, retry budget, bật/tắt background worker | Profile test, test property hoặc fixture | Được cấu hình trong code/profile nếu không chứa thông tin nhạy cảm |

Tách cấu hình **không đồng nghĩa chuyển chuỗi hardcode từ Java sang một file YAML rồi coi là xong**. Nếu YAML commit vẫn chứa token thật, URL production hoặc topic dùng chung, rủi ro vẫn còn. Cần xác định **nguồn cấp phát** và **vòng đời** của từng giá trị.

## 3. Một mô hình cấu hình dễ vận hành

Tổ chức thành ba lớp trách nhiệm:

1. **Hợp đồng cấu hình ứng dụng:** Ứng dụng chỉ biết các tên thuộc tính như `app.payment.base-url`, `app.payment.api-token`, `spring.datasource.url`, `spring.kafka.bootstrap-servers` và `app.integration.namespace`. Chúng được inject vào bean; business logic không tự đọc biến môi trường tùy tiện.
2. **Môi trường kiểm thử:** Spring profile và JUnit extension quyết định dependency nào được chạy, địa chỉ nào được cấp, worker nào bật, thời hạn chờ nào được dùng.
3. **Bộ cấp phát runtime:** Testcontainers trả host/port JDBC, HTTP stub trả địa chỉ cổng ngẫu nhiên, CI cấp sandbox secret/namespace, test fixture cấp business key và correlation ID riêng.

```mermaid
flowchart LR
    Code["Ứng dụng / mã test<br/>không chứa địa chỉ cố định"] --> Names["Tên thuộc tính<br/>app.payment.base-url<br/>spring.datasource.*<br/>app.integration.namespace"]
    TC["Testcontainers<br/>host, mapped port, JDBC"] --> Registry["Spring TestContext<br/>cấu hình theo runtime"]
    Stub["HTTP stub<br/>dynamic port"] --> Registry
    Env["CI / secret manager<br/>sandbox URL + secret"] --> Registry
    Run["Test runner<br/>run ID + resource prefix"] --> Registry
    Registry --> Names
    Names --> Dep["Dependency được chọn<br/>PostgreSQL / Kafka / HTTP"]
```

### Cấu hình tĩnh khác với giá trị runtime

Thích hợp để lưu trong profile `integration`: timeout, bộ retry, mức log, cấu hình bật/tắt scheduled job, serializer dùng trong test. Nên cấp tại runtime: port container, URL stub, secret sandbox, namespace của lần chạy.

Ví dụ **cấu hình minh họa** trong `src/test/resources/application-integration.yml`:

```yaml
spring:
  config:
    activate:
      on-profile: integration

app:
  payment:
    connect-timeout: 1s
    response-timeout: 3s
  background-jobs:
    enabled: false
```

Không thêm password, token, host production hay port ngẫu nhiên vào file này. Những khóa `app.*` là ví dụ thuộc tính do ứng dụng tự định nghĩa; muốn có hiệu lực, code ứng dụng phải thực sự đọc và áp dụng chúng.

Trong Spring, `@DynamicPropertySource` cung cấp giá trị động có độ ưu tiên cao so với nhiều cấu hình ứng dụng thông thường. Với Spring Boot hỗ trợ `@ServiceConnection`, một container được khai báo phù hợp có thể tự cung cấp chi tiết kết nối database vào ứng dụng. Nếu dùng cả hai cơ chế cho cùng một thuộc tính kết nối, cần kiểm tra nguồn nào đang được chọn và tránh chồng chéo khó hiểu.

## 4. Thiết kế endpoint theo ranh giới kiểm thử

### 4.1. Database: không đoán host và port

Testcontainers thường ánh xạ port trong container sang một port rảnh trên máy chạy. Ví dụ container dùng port PostgreSQL `5432` bên trong, nhưng endpoint bên ngoài có thể là `localhost:49173` hoặc giá trị khác. Hardcode `localhost:5432` trong test sẽ làm mất khả năng chạy song song hoặc chạy trên CI.

Trong Spring Boot **3.1+**:

```java
@Container
@ServiceConnection
static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");
```

Spring Boot tự cấp connection details cho các thành phần tương ứng khi có module tích hợp Testcontainers phù hợp. Ở một dự án không dùng `@ServiceConnection`, có thể tự đăng ký thông tin bằng `@DynamicPropertySource`:

```java
@Container
static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

@DynamicPropertySource
static void configureDatabase(DynamicPropertyRegistry registry) {
    registry.add("spring.datasource.url", postgres::getJdbcUrl);
    registry.add("spring.datasource.username", postgres::getUsername);
    registry.add("spring.datasource.password", postgres::getPassword);
}
```

Hai đoạn là **hai lựa chọn thay thế** cho cùng một test, không cần đặt cả hai trong một class. Password do container cấp cho database test có thể được truyền qua runtime; đó không phải lý do để ghi nó ra log hoặc commit vào repository.

### 4.2. HTTP stub: giữ client thật, cấp base URL lúc chạy

Một test gọi dịch vụ thanh toán có thể khởi động WireMock trên cổng ngẫu nhiên, rồi dùng `paymentStub.baseUrl()` để cấu hình HTTP client thật. Test có thể điều khiển 200, 429, 500, lỗi mạng và timeout mà không tạo giao dịch thanh toán thật.

Đối với các ứng dụng dùng `RestClient`, `WebClient` hoặc OpenFeign, hãy bảo đảm client lấy `base-url` từ cấu hình inject. Nếu production code tự tạo `new URL("https://...")` trong mỗi method, test rất khó thay endpoint và nguy cơ chạm nhầm hệ thống ngoài cao.

**Mock trực tiếp `PaymentClient` và HTTP stub là hai loại bằng chứng khác nhau.** Mock chỉ xác nhận lời gọi nội bộ; HTTP stub còn kiểm tra routing, header, JSON serialization và phản hồi thực qua giao thức HTTP.

### 4.3. Messaging: endpoint và tên tài nguyên là hai vấn đề

Với Kafka, cần quản lý cả:

- **Bootstrap server** — đi tới broker nào? Giá trị thường lấy từ Kafka Testcontainers.
- **Topic name và consumer group** — đọc/ghi vào tài nguyên nào? Cần quy ước theo lần chạy hoặc bài test.

Ví dụ minh họa với Kafka Testcontainers trong một lớp kiểm thử dành riêng cho messaging:

```java
@Container
static KafkaContainer kafka =
        new KafkaContainer(
                DockerImageName.parse("confluentinc/cp-kafka:7.7.1"));

static final String runNamespace =
        "it-" + UUID.randomUUID().toString().substring(0, 12);

@DynamicPropertySource
static void kafkaProperties(DynamicPropertyRegistry registry) {
    registry.add("spring.kafka.bootstrap-servers",
            kafka::getBootstrapServers);
    registry.add("app.events.order-topic",
            () -> runNamespace + ".orders.created");
    registry.add("app.events.consumer-group",
            () -> runNamespace + ".orders.projection");
}
```

**Giả định:** Class đã import `KafkaContainer`, `DockerImageName`, `UUID`, dùng `@Testcontainers` và phiên bản Testcontainers tương thích với image/module. Kafka topics phải được **tạo trước khi producer/consumer sử dụng** bằng cơ chế provisioning phù hợp của ứng dụng/test; chỉ đăng ký tên topic không tự tạo được topic trong mọi cấu hình. Với Kafka module đời mới, lựa chọn image/container class có thể khác; khi áp dụng phải dùng API phù hợp phiên bản thư viện thực của dự án.

Nếu consumer group cố định giữa các lần chạy, consumer ở test sau có thể kế thừa offset của test trước. Một group riêng giúp cô lập offset; còn topic chung vẫn cần định danh sự kiện hoặc topic riêng để tránh đọc nhầm dữ liệu.

## 5. Cấp credential đúng mức và đúng môi trường

**Credential là dữ liệu bí mật và có quyền hạn**, không phải fixture nghiệp vụ thông thường. Ngay cả test ở sandbox cũng có thể tạo giao dịch, ghi dữ liệu, bị rate limit hoặc phát email vào mailbox thử nghiệm.

### 5.1. Quy tắc sử dụng

- **Test local với stub:** sử dụng token giả như `local-stub-token` nếu cần kiểm tra header auth; không cần token thật của provider.
- **Test sandbox:** lấy credential qua biến môi trường do CI secret manager/workload identity cấp; tách riêng tài khoản, scope và hạn mức khỏi production.
- **Test database container:** để Testcontainers cấp thông tin kết nối hoặc dùng tài khoản cô lập chỉ có quyền cần thiết.
- **Test security/authentication thực:** dùng issuer, khóa/certificate hoặc identity test có kiểm soát; không bỏ qua xác thực rồi tuyên bố đã kiểm tra security integration.

### 5.2. Profile riêng cho sandbox

Ví dụ `src/test/resources/application-sandbox.yml`:

```yaml
spring:
  config:
    activate:
      on-profile: sandbox

app:
  payment:
    base-url: ${PAYMENT_SANDBOX_BASE_URL}
    api-token: ${PAYMENT_SANDBOX_API_TOKEN}
    connect-timeout: 3s
    response-timeout: 10s
  integration:
    namespace: ${IT_NAMESPACE}
```

Ở đây `PAYMENT_SANDBOX_BASE_URL`, `PAYMENT_SANDBOX_API_TOKEN` và `IT_NAMESPACE` là **tên biến môi trường**, chưa phải giá trị. Việc không cung cấp giá trị mặc định cho URL/credential giúp bài test sandbox **không khởi động âm thầm với một endpoint khác**. Khi chạy thật, nên bổ sung kiểm tra URL thuộc allowlist sandbox và tài khoản có quyền tối thiểu.

Không làm các việc sau: đưa token vào `application-sandbox.yml` trong Git; đưa token vào tên test; in toàn bộ `Environment`/HTTP Authorization header; gửi token vào báo cáo test; tái sử dụng production credential để “tiện xác minh”.

### 5.3. Dữ liệu được ghi log

Khi test lỗi, điều hữu ích để log là loại môi trường, tên profile, host **đã che thông tin nhạy cảm**, namespace, correlation ID, mã HTTP, retry attempt và tên dependency. Không log toàn bộ request body có thông tin cá nhân hoặc header/token.

Một thông điệp chẩn đoán hợp lý:

```text
IT checkout failed:
  profile=integration
  dependency=payment-stub
  target=127.0.0.1:<dynamic-port>
  namespace=it-3f2a9d
  requestId=it-3f2a9d-42
  observedStatus=503
  expectedStatus=201
```

Không được ghi secret vào log dù log chỉ nằm trong CI: artifact có thể được lưu lâu, tải xuống hoặc chia sẻ rộng hơn phạm vi người nắm credential.

## 6. Namespace: cô lập *tài nguyên*, không chỉ đổi tên test

Một namespace là tập quy tắc đặt tên giúp biết tài nguyên nào thuộc về một test hoặc một lần chạy. Tùy dependency, namespace có thể là database/schema thực, tên topic, consumer group, bucket prefix, cache key prefix, tenant ID, hoặc correlation ID.

### 6.1. Chọn đúng cấp cô lập

| Tài nguyên | Cấp cô lập khả thi | Điều cần kiểm tra |
| --- | --- | --- |
| PostgreSQL | Container/database riêng, schema riêng, hoặc dòng dữ liệu với key riêng | Migration đúng schema, search path, cleanup, khóa ngoại, transaction |
| Kafka | Topic + consumer group riêng, hoặc topic dùng chung với correlation ID riêng | Offset không chia sẻ ngoài ý muốn; topic provisioning/cleanup, broker retention |
| Redis | Database riêng khi phù hợp, hoặc key prefix riêng | Prefix được áp dụng cho **mọi** key; TTL/cleanup; không dùng `FLUSHALL` trên Redis chung |
| Object storage | Bucket dành riêng cho test hoặc prefix chứa run ID | Chỉ xóa object thuộc prefix; chú ý lifecycle và eventual consistency |
| Queue/topic cloud | Tài nguyên test riêng nếu được phép, kèm giới hạn tạo tài nguyên | Cleanup theo ownership, quota, IAM, region |
| HTTP stub | Server/port hoặc state riêng theo test class | Reset stubs/request journal; không để request bài khác lọt vào |
| Tenant/domain entity | Tenant ID hoặc business key riêng | Tenant ID chỉ cô lập nếu ứng dụng thực thi tenant filtering đúng |

**Tên có prefix khác nhau không tự bảo đảm cô lập.** Ví dụ Redis key vẫn có thể bị collision nếu một code path quên áp dụng prefix; Kafka group ID riêng không ngăn consumer đọc record từ topic chung; tenant ID không thay cho database permission. Với bài test có rủi ro cao, cô lập bằng resource thực hoặc kiểm tra đầy đủ mọi đường truy cập dữ liệu.

### 6.2. Cấu trúc một namespace

Một quy ước phổ biến:

```text
namespace = "it-" + <runId> + "-" + <workerId>

Ví dụ:
  it-1842-w03
  orders topic: it-1842-w03.orders.created
  consumer group: it-1842-w03.orders.projection
  redis key: it-1842-w03:order:123
  s3 prefix: it-1842-w03/orders/
```

Tên nên đáp ứng giới hạn ký tự/độ dài của dependency, khó đụng nhau giữa các runner và đủ dễ nhận ra để dọn dữ liệu. Nếu cần chạy song song nhiều method trong một class, có thể bổ sung test ID hoặc correlation ID riêng cho từng method.

**Namespace per-class và per-test không hoán đổi hoàn toàn:** nếu Spring context dùng property `app.integration.namespace`, giá trị cấu hình thường được chốt khi context khởi tạo. Thay đổi một biến `static` giữa các test method không làm context, producer, connection pool hoặc bean cấu hình tự động được tạo lại. Một namespace ổn định cho mỗi context, kết hợp business ID/fixture riêng từng method, thường dễ quản lý hơn.

### 6.3. Ownership và cleanup

Muốn dọn đúng, phải biết tài nguyên **thuộc** lần chạy nào:

```text
Allocate  -> provision namespace/resources
Prepare   -> insert fixtures; create topic/queue if needed
Exercise  -> call API / send event
Assert    -> read only resources and IDs in scope
Cleanup   -> delete resources owned by this namespace
Expire    -> TTL/lifecycle policy dọn phần còn sót nếu job bị kill
```

Không chạy `TRUNCATE`, `DROP SCHEMA CASCADE`, `FLUSHALL` hay xóa toàn bộ bucket trên môi trường **dùng chung** trừ khi đó là tài nguyên được cấp riêng hoàn toàn và việc xóa đã được xác định là an toàn. Khi test chạy song song, dọn theo correlation/business key hoặc tài nguyên sở hữu riêng.

## 7. Ví dụ tích hợp Spring Boot: PostgreSQL thật + HTTP stub cổng động

**Giả định của ví dụ:**

- Ứng dụng nhận `POST /checkout`, gọi payment HTTP client ở `POST /charges` rồi lưu `payment_status` vào bảng `orders`.
- HTTP client của ứng dụng lấy `app.payment.base-url` và `app.payment.api-token` từ Spring configuration (ví dụ `@ConfigurationProperties`).
- Request có `requestId` dùng làm idempotency key, test kiểm tra bản ghi theo `request_id`.
- Dịch vụ ngoài được thay bằng WireMock; PostgreSQL dùng engine thật qua Testcontainers; schema do migration của ứng dụng chuẩn bị.

Đây là ví dụ **mẫu cấu trúc**; endpoint, DTO, schema và tên property phải khớp dự án thực tế. Ví dụ dùng Spring Boot 3.1+, JUnit Jupiter, AssertJ, PostgreSQL Testcontainers và WireMock tương thích.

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
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.options;
import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@ActiveProfiles("integration")
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class CheckoutConfigurationIT {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    static final WireMockServer paymentStub =
            new WireMockServer(options().dynamicPort());

    static final String namespace =
            "it-" + UUID.randomUUID().toString().substring(0, 12);

    static {
        paymentStub.start(); // Sẵn sàng trước khi Spring đọc dynamic properties.
    }

    @DynamicPropertySource
    static void runtimeProperties(DynamicPropertyRegistry registry) {
        registry.add("app.payment.base-url", paymentStub::baseUrl);
        registry.add("app.payment.api-token",
                () -> "local-stub-token"); // Chỉ là fixture giả.
        registry.add("app.integration.namespace", () -> namespace);
    }

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;

    @BeforeEach
    void resetStub() {
        paymentStub.resetAll();
    }

    @AfterAll
    static void stopStub() {
        paymentStub.stop();
    }

    @Test
    void checkoutUsesRuntimeEndpointAndIsolatedRequestKey() {
        String requestId = namespace + "-" + UUID.randomUUID();

        paymentStub.stubFor(post(urlEqualTo("/charges"))
                .withHeader("Authorization",
                        equalTo("Bearer local-stub-token"))
                .withRequestBody(matchingJsonPath(
                        "$.idempotencyKey", equalTo(requestId)))
                .willReturn(okJson("""
                        {"authorizationId":"test-auth-1",
                         "status":"AUTHORIZED"}
                        """)));

        var response = http.postForEntity(
                "/checkout",
                Map.of("requestId", requestId, "sku", "BOOK-1",
                       "quantity", 1),
                Map.class);

        assertThat(response.getStatusCode())
                .isEqualTo(HttpStatus.CREATED);

        paymentStub.verify(1, postRequestedFor(urlEqualTo("/charges"))
                .withHeader("Authorization",
                        equalTo("Bearer local-stub-token"))
                .withRequestBody(matchingJsonPath(
                        "$.idempotencyKey", equalTo(requestId))));

        String dbStatus = jdbc.queryForObject("""
                select payment_status from orders
                where request_id = ?
                """, String.class, requestId);
        assertThat(dbStatus).isEqualTo("AUTHORIZED");
    }
}
```

### Điểm kỹ thuật cần rút ra

1. **Không hardcode port:** `@ServiceConnection` cấp PostgreSQL connection details; `WireMockServer(options().dynamicPort())` cấp HTTP endpoint thực của stub.
2. **Secret thật không xuất hiện:** Header trong ví dụ dùng chuỗi `local-stub-token` chỉ phục vụ HTTP stub. Khi dùng sandbox, property sẽ được cấp qua biến môi trường/secret manager và không đưa vào source.
3. **Namespace gắn với context:** `namespace` được sinh một lần cho lớp test; `requestId` thêm một định danh riêng của method. Điều này hỗ trợ cô lập fixture, nhưng **không thay thế cleanup DB**.
4. **Kết quả được quan sát ở ranh giới:** verify HTTP request mà stub thực nhận, sau đó đọc trạng thái PostgreSQL thật. Chỉ kiểm tra mã HTTP 201 không đủ.
5. **Spring context caching:** test có dependency được khởi động/dừng theo vòng đời class. `@DirtiesContext(AFTER_CLASS)` tránh lưu lại context liên kết với một stub/container đã dừng để lớp khác vô tình dùng tiếp, nhưng làm tăng chi phí khởi tạo. Trong bộ test lớn, có thể thiết kế container/stub chung có vòng đời phù hợp với context cache.
6. **Cleanup:** ứng dụng thực tế cần xóa fixture theo `requestId` (và các bảng liên quan), hoặc dùng schema/database riêng. Không giả định `@Transactional` trên test HTTP sẽ rollback transaction do server commit.

Trong một dự án thực, cần khai báo đúng test dependencies: `spring-boot-starter-test`, `spring-boot-testcontainers`, `org.testcontainers:junit-jupiter`, `org.testcontainers:postgresql`, thư viện WireMock phù hợp và JDBC driver. Nếu muốn dùng `@ConfigurationProperties`, phải bảo đảm bean cấu hình được đăng ký bằng `@ConfigurationPropertiesScan` hoặc `@EnableConfigurationProperties`.

### Thay đầu bên kia ranh giới nhưng giữ nguyên kịch bản

Ở kịch bản tương thích provider, vẫn dùng `app.payment.base-url` và `app.payment.api-token`. Thay nguồn cấu hình từ WireMock sang môi trường sandbox, có secret/URL test hợp lệ, và **không** bật đồng thời cơ chế override `@DynamicPropertySource` trỏ vào stub. Chọn môi trường cần chạy thông qua profile hoặc lớp test riêng.

**Không dùng fallback sang production** nếu biến sandbox trống. Với endpoint quan trọng, nên fail-fast khi thiếu hoặc khi host không thuộc allowlist của môi trường. Bảo đảm các external call chỉ tới đúng đích được cấp cho test.

## 8. Kịch bản CI và yêu cầu tái lập

Một pipeline integration test thường có hai nhóm:

| Nhóm | Endpoint | Credential | Namespace | Tần suất gợi ý |
| --- | --- | --- | --- | --- |
| **Integration local/PR** | Testcontainers, HTTP stub chạy cùng job | Credential giả hoặc do container cấp | Theo job/class/worker và fixture | Mỗi PR/commit |
| **Contract/sandbox** | Base URL provider sandbox được cấp qua cấu hình CI | Secret riêng, quyền tối thiểu, có thời hạn/rotation | Theo run và account test đã phân vùng | Theo lịch, trước release hoặc gate có điều kiện |

Để chạy ổn định trong CI:

- **Khởi tạo dependency tự động:** container tạo ở runtime, port động, readiness/health check thay vì ngủ một khoảng cố định.
- **Giới hạn thời gian:** timeout cho network request, poll bất đồng bộ với deadline và điều kiện kết thúc rõ ràng; tránh `Thread.sleep(...)` cố định.
- **Không rò cấu hình:** không in credential khi ứng dụng startup hoặc test thất bại; che Authorization headers và connection secrets.
- **Cô lập tài nguyên:** namespace của runner không bị trùng; không reset database/topic/queue của job khác.
- **Cấu hình reproducible:** cố định image/phiên bản quan trọng, migration và serializer; ghi dependency version khi điều tra lỗi.
- **Dọn khi thất bại:** cố gắng cleanup trong `finally`/`@AfterEach`/`@AfterAll`, kết hợp TTL/lifecycle policy cho job bị hủy bất ngờ.
- **Không đặt secret vào build cache/artifact:** log, report, test snapshot và dump cần loại hoặc che dữ liệu nhạy cảm.

### Bảng đối chiếu một bài test giữa local và CI

| Hạng mục | Máy lập trình viên | CI runner |
| --- | --- | --- |
| PostgreSQL | Container do test khởi tạo; cổng động | Cùng image/container, cổng động |
| Payment HTTP | WireMock local; URL sinh khi khởi tạo | WireMock trong job; URL sinh khi khởi tạo |
| Identity giả | `local-stub-token` | Cùng giá trị fixture vô hại |
| Namespace | UUID theo class + key theo test | Run ID/worker ID + key theo test |
| Secret sandbox | Không cần cho test local | Chỉ cấp cho job sandbox được phép |
| Kết quả PASS | Assertions HTTP + DB + stub | Cùng assertions, không phụ thuộc port cố định |

Nếu test phải biết trước “máy A sử dụng port 5432” hay “CI sử dụng địa chỉ DB cố định”, cấu hình chưa được tách đúng. Sự khác biệt giữa local/CI nên nằm ở **nguồn cấp phát runtime và quyền truy cập**, còn hành vi kiểm thử giữ nguyên.

## 9. Kiểm chứng cấu hình và phát hiện lệch môi trường

Để biết một test đang thực sự kiểm tra dependency nào, nên thực hiện một số kiểm tra trước khi gửi request:

1. **Giá trị bắt buộc có tồn tại?** Endpoint phải là URI hợp lệ; credential sandbox phải có mặt; namespace không rỗng.
2. **Đích có đúng loại môi trường?** Test sandbox chỉ được nối đến miền sandbox đã cho phép; test local chỉ dùng địa chỉ stub/container được cấp.
3. **Tài nguyên đã sẵn sàng?** Migration hoàn tất, database có bảng cần thiết, topic được tạo, stub chạy và phản hồi đúng mapping.
4. **Namespace có được sử dụng nhất quán?** Producer/consumer dùng cùng topic; cache prefix xuất hiện trong mọi key; cleanup dùng đúng namespace đã cấp.
5. **Thông tin nào hiện ra khi lỗi?** Có tên dependency, kiểu lỗi kết nối/permission/timeout và correlation ID, nhưng không có token hay password.

Đối với cấu hình cần fail-fast, có thể dùng binding `@ConfigurationProperties` và Bean Validation (ví dụ `@NotBlank` với credential sandbox, `@NotNull` với URI), kết hợp kiểm tra allowlist host tùy môi trường. Chỉ kiểm tra cú pháp URI không đủ để ngăn một URL production hợp lệ bị dùng nhầm.

### Phân loại thất bại theo nguồn

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm tra |
| --- | --- | --- |
| `Connection refused` tới `localhost:5432` | Test hardcode port hoặc container chưa sẵn sàng | Kiểm tra nguồn JDBC URL và readiness của container |
| `401 Unauthorized` khi gọi sandbox | Sai/thiếu token, scope hoặc dùng credential của môi trường khác | Kiểm tra secret binding, tài khoản, scope; không log token |
| Test gửi request nhưng stub không thấy | App vẫn trỏ URL cũ, profile bị override hoặc client tạo sớm | Kiểm tra property binding và thứ tự khởi tạo stub/context |
| Kafka consumer không nhận event | Sai topic, group ID, endpoint, chưa tạo topic hoặc chưa subscribe | Xác nhận namespace/topic/group/offset từ config runtime |
| Test pass riêng nhưng fail khi chạy song song | Namespace trùng hoặc cleanup xóa dữ liệu bài khác | Kiểm tra ownership, transaction, key và quy tắc cleanup |
| Test bất đồng bộ fail ngẫu nhiên | Polling quá ngắn, resource contention, dữ liệu lẫn giữa test | Kiểm tra deadline, correlation ID, log và resource isolation |
| Spring context sử dụng URL của stub đã dừng | Context cache tồn tại lâu hơn stub/container theo class | Căn chỉnh vòng đời; dùng `@DirtiesContext` khi cần hoặc tài nguyên chia sẻ có kiểm soát |
| Sandbox thất bại khi PR từ nhánh ngoài | CI không cấp secret cho workflow không tin cậy | Tách job sandbox và quy định rõ điều kiện kích hoạt |

Các lỗi trên là **tín hiệu cần điều tra**, không phải lý do tự động tăng timeout hoặc bỏ qua test. Khi chẩn đoán, cần phân biệt lỗi cấu hình với lỗi nghiệp vụ hoặc assertion vi phạm tính nhất quán.

## 10. Những phản ví dụ thường gặp

### 10.1. Để test tự sửa `application.yml` khi chạy

Sửa file cấu hình trong repository theo port/tài khoản runtime sẽ gây tranh chấp và tạo thay đổi không mong muốn trên máy lập trình viên. Thay bằng `@DynamicPropertySource`, `@ServiceConnection` hoặc cấu hình từ môi trường; không biến source tree thành nơi ghi trạng thái chạy test.

### 10.2. Viết toàn bộ cấu hình trong business logic

Code như `if (testMode) paymentUrl = "http://localhost:8089"` khiến ứng dụng phụ thuộc test và dễ gây điều kiện sai ở production. Hãy inject endpoint dưới dạng cấu hình; profile quyết định giá trị, logic nghiệp vụ chỉ thực hiện hành vi.

### 10.3. Sử dụng cùng tên topic/Redis key cho tất cả pipeline

Các job chạy đồng thời có thể tiêu thụ nhầm event hoặc xóa dữ liệu của nhau. Namespace theo run và group ID riêng giúp phân vùng, đồng thời vẫn cần kiểm tra topic provisioning và event correlation.

### 10.4. Trộn token giả và credential thật

Một unit/integration test chạy với stub có thể chấp nhận credential giả để assert header. Sandbox cần credential được provider cấp. Không suy ra rằng việc stub chấp nhận `Bearer local-stub-token` chứng minh OAuth, TLS, chữ ký hay scope thật hoạt động.

### 10.5. Tin rằng namespace thay thế bảo mật

Prefix theo tên nhóm không phải cơ chế phân quyền. Một service có quyền xóa toàn bộ database/bucket vẫn có thể gây ảnh hưởng ngoài namespace nếu code cleanup bị lỗi. Với tài nguyên chia sẻ, áp dụng nguyên tắc least privilege và giới hạn API cleanup.

### 10.6. Gắn `@Transactional` rồi cho rằng mọi tài nguyên được rollback

Trong `@SpringBootTest(RANDOM_PORT)`, HTTP request xử lý ở server thread/transaction riêng với test; broker, HTTP provider và Redis cũng không nằm trong cùng transaction JDBC. Khi test ghi qua HTTP hoặc messaging, cần cleanup theo tài nguyên thực, đợi tác vụ nền hoàn tất khi cần, và không trông chờ rollback chung.

### 10.7. Thay đổi dynamic property theo từng method trong cùng context

Spring context caching có thể giữ bean/client đã tạo với giá trị cũ. Nếu cần nhiều endpoint hoặc namespace khác nhau, dùng context riêng theo lớp, cấu hình cấp request nếu kiến trúc hỗ trợ, hoặc một bộ test riêng. Hạn chế tạo/destroy context tùy tiện vì tăng thời gian chạy.

## 11. Bài tập thực hành

**Tình huống:** Ứng dụng Subscription có `POST /subscriptions`. Service lưu PostgreSQL, gửi `SubscriptionCreated` lên Kafka, consumer ghi Redis, đồng thời một HTTP client gọi dịch vụ email bên ngoài. Các bài test chạy song song trên hai CI runner.

Một đề xuất ban đầu:

```text
PostgreSQL = localhost:5432
Kafka      = localhost:9092
topic      = subscriptions
group      = subscription-worker
Redis key  = subscription:<id>
Email URL  = https://api.email-provider.example/send
Token      = real-ci-token-committed-in-config
```

**Yêu cầu:** thay bằng chiến lược cấu hình runtime và namespace an toàn.

### Lời giải mẫu

| Thành phần | Cách cấp cấu hình | Cách cô lập | Bằng chứng cần kiểm chứng |
| --- | --- | --- | --- |
| PostgreSQL | Testcontainers + `@ServiceConnection` | Database/schema riêng theo job hoặc fixture key riêng | Dữ liệu subscription đã commit và migration chạy đúng |
| Kafka | Kafka container + dynamic bootstrap servers | Topic và consumer group mang run/worker ID; event có correlation ID | Record đến broker/consumer đúng topic/key/payload |
| Redis | Redis container + host/port runtime | Key prefix theo namespace; cleanup trong phạm vi prefix | Consumer cập nhật đúng key, TTL nếu thuộc mục tiêu |
| Email HTTP client | HTTP stub với dynamic URL cho PR; sandbox URL từ env cho contract test | Stub reset request journal; sandbox dùng account/mailbox test | HTTP request đúng; sandbox test xác minh hợp đồng khi cần |
| Credentials | Không dùng token thật cho stub; sandbox secret do CI cung cấp | Quyền tối thiểu, tách production, che log | Chỉ bài sandbox dùng credential hợp lệ và đúng endpoint |
| Test data | Sinh `subscriptionId`, `eventId`, namespace riêng | Cleanup dựa trên ownership; không xóa toàn bộ resource chung | Hai runner không đọc/xóa dữ liệu của nhau |

Một namespace theo run có thể là:

```text
CI_RUN_ID=1842, CI_WORKER_ID=03
IT_NAMESPACE=it-1842-w03

topic          = it-1842-w03.subscriptions
consumer group = it-1842-w03.subscription-projection
redis key      = it-1842-w03:subscription:sub-91
fixture key    = it-1842-w03-sub-91
```

**Các câu hỏi tự đánh giá:**

1. Vì sao tạo topic riêng nhưng giữ consumer group cố định vẫn có thể gây nhiễu khi chia sẻ cùng topic ở test khác? Vì group ID quản lý offset/phân phối trong cùng group; bài kiểm thử cần thiết kế cả topic và group theo phạm vi thực.
2. Vì sao token `local-stub-token` là chấp nhận được trong test local nhưng không được dùng để khẳng định tích hợp thật với email provider? Vì stub chỉ xác nhận request và logic xử lý phía ứng dụng, không xác minh credential hoặc authorization của provider.
3. Vì sao thêm prefix Redis chưa đủ nếu dùng lệnh `FLUSHALL` trong cleanup? Vì lệnh tác động toàn Redis server, xóa cả key ngoài namespace.
4. Vì sao đổi biến môi trường sau khi Spring context đã khởi tạo có thể không làm client đổi endpoint? Vì bean có thể đã bind/đóng băng cấu hình; cần cấp config trước khi khởi tạo hoặc tạo context phù hợp.
5. Nếu test gọi HTTP và sau đó đọc database, tại sao không chỉ dựa vào `@Transactional` trên JUnit? Vì HTTP server chạy transaction khác; rollback của test thread không phủ toàn luồng.

## 12. Checklist trước khi đưa integration test vào CI

- [ ] Tôi nêu rõ endpoint nào do Testcontainers, stub, sandbox hoặc CI cung cấp; không viết cứng host/port runtime vào test.
- [ ] Mã nghiệp vụ lấy endpoint và credential từ Spring configuration, không tự dựng URL theo chế độ test.
- [ ] Credential thật chỉ đến từ secret manager/CI identity/env được bảo vệ và có quyền tối thiểu.
- [ ] Test local có thể chạy hoàn chỉnh với credential giả khi chỉ dùng stub.
- [ ] Sandbox test fail-fast nếu thiếu URL/token hoặc endpoint không thuộc môi trường được phép.
- [ ] Namespace được cấp đủ duy nhất theo job/worker/context và được áp dụng nhất quán vào tài nguyên.
- [ ] Topic/group, Redis prefix, database/schema hoặc fixture key được cô lập theo rủi ro của test.
- [ ] Tôi biết ai sở hữu mỗi resource và cleanup chỉ tác động đúng dữ liệu đó.
- [ ] Dynamic property được đăng ký trước khi client/bean được khởi tạo; vòng đời stub/container phù hợp Spring context cache.
- [ ] Không log password, token, private key, Authorization header hoặc dữ liệu nhạy cảm khi test thất bại.
- [ ] Transaction/commit, worker bất đồng bộ và polling có deadline được tính tới trước khi cleanup.
- [ ] CI có thể chạy đồng thời nhiều job và lặp lại test mà không phụ thuộc vào thứ tự hoặc dữ liệu từ lần trước.
- [ ] Khi test lỗi, báo cáo đủ thông tin môi trường và correlation ID để xác định ranh giới hỏng.

## Ghi nhớ

Tách **endpoint**, **credential** và **namespace** khỏi mã test là nền tảng của bộ integration test đáng tin cậy. Endpoint được cấp tại runtime từ Testcontainers, HTTP stub hoặc sandbox; credential thật được quản lý như secret có quyền hạn; namespace mô tả rõ tài nguyên thuộc về mỗi lần chạy và cách dọn chúng. Spring TestContext kết nối những giá trị ấy với ứng dụng thông qua property binding, `@ServiceConnection` và `@DynamicPropertySource`. Khi cấu hình và vòng đời resource được kiểm soát, JUnit có thể kiểm tra sự phối hợp thật giữa API, service, database và messaging một cách lặp lại, cô lập và dễ chẩn đoán trong CI.
