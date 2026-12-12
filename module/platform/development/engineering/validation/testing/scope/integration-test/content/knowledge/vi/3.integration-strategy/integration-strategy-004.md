# Chọn dependency thật, dịch vụ giả lập hoặc môi trường sandbox

> **Chương:** Chiến lược tích hợp  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — học cách thiết kế integration test xác minh tương tác thực giữa API, service, database, messaging và dịch vụ bên ngoài bằng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để chạy ổn định trong CI.

## Mục tiêu học tập

Hoàn thành bài này, bạn có thể:

1. Phân biệt **dependency thật**, **mock/stub/fake/emulator** và **sandbox** dựa trên ranh giới nào thực sự được kiểm chứng.
2. Chọn giải pháp phù hợp với rủi ro cần phát hiện: SQL/transaction, HTTP serialization, messaging, cấu hình hạ tầng hoặc hợp đồng với đối tác.
3. Thiết kế một bộ integration test có nhiều mức xác thực, thay vì buộc tất cả kịch bản gọi mọi dịch vụ thật.
4. Dùng PostgreSQL Testcontainers và HTTP stub trong Spring Boot/JUnit để giữ các ranh giới quan trọng chạy thật nhưng vẫn kiểm soát được dữ liệu và lỗi.
5. Quy định rõ các điều kiện phải thỏa trước khi đưa test dùng sandbox vào CI: tài khoản, giới hạn tốc độ, chi phí, dữ liệu test, cleanup, khả năng chạy lại và bằng chứng thất bại.

## 1. Vấn đề: “gọi dependency thật” chưa đủ để quyết định

Một endpoint `POST /orders` có thể đi qua controller, service, PostgreSQL, Kafka và payment provider. Nếu mọi test luôn kết nối đến tất cả các hệ thống này, bài kiểm thử dễ chậm, cần nhiều bí mật truy cập và thất bại vì mạng hoặc dịch vụ bên ngoài. Ngược lại, nếu mock toàn bộ repository, HTTP client và message publisher, bài kiểm thử có thể xanh dù SQL sai, payload HTTP khác hợp đồng, hoặc sự kiện không gửi được đến broker.

**Lựa chọn dependency phải bắt đầu từ lỗi cần phát hiện**. Ví dụ:

- Nếu cần phát hiện sai kiểu dữ liệu, câu SQL hoặc unique constraint, sử dụng **PostgreSQL thật** (thường qua Testcontainers).
- Nếu cần kiểm tra ứng dụng tạo HTTP header/body đúng và xử lý response `429`, `500`, timeout, dùng **HTTP client thật gọi một HTTP stub** có thể điều khiển trạng thái trả về.
- Nếu cần phát hiện sự khác biệt giữa payload của ứng dụng và hợp đồng thực tế với payment provider, cần **contract verification** hoặc gọi **sandbox do provider cung cấp**, tùy hợp đồng và khả năng kiểm soát.
- Nếu cần chứng minh sự kiện đến Kafka và consumer deserialize được, chạy **broker Kafka thật** trong một môi trường kiểm thử cô lập.

Do đó, không có quy tắc “càng thật càng tốt” cho mọi dependency. Điều cần tối ưu là **độ tin cậy của bằng chứng về hành vi mục tiêu** trong giới hạn thời gian, tài nguyên và mức tái lập của CI.

## 2. Hiểu đúng các lựa chọn

### 2.1. Dependency thật

**Dependency thật** là implementation chạy thực sự, được SUT gọi qua ranh giới có ý nghĩa trong kịch bản. Nó có thể là:

- Một PostgreSQL instance khởi chạy bằng Testcontainers: engine SQL, transaction và constraint thật.
- Kafka broker thật chạy trong container: protocol, producer/consumer, serialization và offset thật.
- Redis thật chạy cục bộ hoặc bằng container: TTL, eviction, lệnh và kiểu dữ liệu thật.
- Một microservice nội bộ chạy bằng executable/container riêng: HTTP/gRPC server, authentication, controller và persistence adapter thật.

**Thật không đồng nghĩa với production**. Container local vẫn là dependency thật đối với giao thức đang dùng, nhưng có thể khác production về phiên bản, replication, network policy, cấu hình, lượng tải hoặc cloud-managed feature. Bài test chỉ bảo đảm các hành vi đã được thực thi và assert trong cấu hình test.

### 2.2. Mock, stub, fake và emulator

Các thuật ngữ này có thể bị dùng lẫn nhau, nhưng đối với chiến lược integration test, sự khác biệt rất hữu ích:

| Loại | Cách hoạt động | Dùng khi | Chưa chứng minh |
| --- | --- | --- | --- |
| **Mock** | Đối tượng test double ghi nhận kỳ vọng/lời gọi, ví dụ Mockito mock interface `PaymentClient` | Kiểm tra điều phối logic trong service, unit test hoặc cô lập một nhánh không thuộc mục tiêu | HTTP transport, serialization, TLS, URL, header, provider |
| **Stub** | Trả kết quả định trước; có thể là **HTTP server stub** như WireMock hoặc MockWebServer | Điều khiển response/error của dependency ngoài, kiểm tra HTTP client chạy thật | Implementation phía đối tác |
| **Fake** | Implementation rút gọn nhưng có hành vi, ví dụ repository in-memory | Kiểm tra luồng nghiệp vụ cần trạng thái nhưng không nhắm đến DB engine | SQL dialect, constraint/transaction thật, vận hành của hệ thống được thay |
| **Emulator** | Mô phỏng một dịch vụ/platform qua API hoặc protocol, ví dụ local emulator cho cloud storage | Test SDK, cấu trúc request, nhiều nhánh API có thể chạy cục bộ | Toàn bộ quota, IAM, consistency, lỗi và đặc điểm vận hành của cloud thật |

Một fake database không tương đương PostgreSQL; một in-memory message channel không tương đương Kafka broker. Khi **tính đúng đắn phụ thuộc chính implementation** bị thay thế, sử dụng test double sẽ bỏ sót loại lỗi đang cần bắt.

Điểm phân biệt đặc biệt quan trọng: **mock trực tiếp HTTP client bean** chỉ chứng minh code đã gọi bean; **HTTP stub server** cho phép HTTP client thực gửi request qua mạng (thường là `localhost`), qua serializer, URL, header và lớp xử lý response. Đây là hai mức kiểm chứng khác nhau.

### 2.3. Sandbox

**Sandbox** là một môi trường do nhà cung cấp hoặc hệ thống sở hữu cung cấp để thử API/workflow mà không gây giao dịch production. Ví dụ: môi trường thanh toán thử nghiệm, tài khoản test để gửi thông điệp, hoặc môi trường staging của dịch vụ nội bộ. Sandbox có thể dùng implementation thật của provider, nhưng cũng có thể giả lập một phần hành vi production.

Sandbox thường hữu ích khi cần chứng minh:

- API request thực sự được provider chấp nhận (authentication, URL, header, schema).
- Các trạng thái nghiệp vụ/hợp đồng mà stub tự viết dễ giả định sai.
- SDK/client tương thích với phiên bản API và quy tắc kiểm tra của đối tác.
- Luồng webhook/callback được xử lý qua một môi trường kiểm thử của provider.

**Giới hạn:** sandbox không tự chứng minh sản phẩm hoạt động trong production. Sandbox có thể có hành vi, dữ liệu, quota, routing, timing, chính sách và phiên bản khác production. Cần ghi rõ kết luận rút ra từ kết quả sandbox.

### 2.4. Hai trục quyết định độc lập

Đừng xem “thật / stub / sandbox” như ba cấp độ luôn thay thế cho nhau. Có **hai câu hỏi**:

1. **Implementation nào chạy ở đầu bên kia ranh giới?** Thật, fake, emulator hay stub?
2. **Nó chạy ở đâu và do ai kiểm soát?** Trong JVM, local container, môi trường CI riêng, staging hay sandbox của bên thứ ba?

Ví dụ PostgreSQL Testcontainers là *implementation thật trong môi trường local cô lập*. Payment sandbox là *môi trường từ xa do provider quản lý*, có thể thực thi nhiều logic thật. WireMock là *HTTP stub local* nhưng HTTP client phía ứng dụng vẫn chạy thật.

## 3. Ma trận lựa chọn theo lỗi cần phát hiện

| Điều cần chứng minh | Lựa chọn ưu tiên | Vì sao | Bài kiểm thử bổ sung nếu cần |
| --- | --- | --- | --- |
| JPA mapping, native SQL, migration, constraint, locking | DB engine thật bằng Testcontainers | Sai khác SQL dialect, transaction và constraint xuất hiện trên engine thật | Staging kiểm tra cấu hình managed DB, replication hoặc permission |
| HTTP client tạo URL, JSON, header và xử lý 4xx/5xx | HTTP client thật + HTTP stub | Quan sát request thực và trả response có kiểm soát | Contract test/sandbox để tránh stub lệch provider |
| Payment API có chấp nhận payload/token hiện tại không | Sandbox provider; kết hợp contract verification cho cấu trúc dữ liệu | Bằng chứng xác thực và xử lý token đến từ môi trường provider; contract test giúp phát hiện lệch schema | Kiểm tra vận hành sau triển khai có kiểm soát |
| Kafka serialization, topic/key, producer và consumer | Kafka broker thật trong container | Giao thức và serialization/broker behavior thật | Staging cho ACL, topology, broker config đặc thù |
| Logic service có gọi repository đúng không | Mock dependency ở unit test | Không cần chạy hệ thống ngoài để kiểm tra điều phối nội bộ | Test DB thật riêng để chứng minh persistence |
| Redis TTL, key format, invalidation, Lua script | Redis thật | Fake map trong bộ nhớ không thực thi TTL và các lệnh Redis | Staging cho cluster/failover và policy vận hành |
| S3 client upload đúng metadata, key, stream | Emulator hoặc sandbox tùy mục tiêu | Emulator phù hợp nhiều đường chạy API local | Cloud sandbox để xác minh IAM, bucket policy, sự khác biệt provider |
| Microservice A gọi B qua hợp đồng thực | B chạy thật hoặc contract test độc lập | Phát hiện lệch serialization, authentication, wire contract | End-to-end chọn lọc với staging |
| Email được format và yêu cầu gửi đúng | HTTP/SMTP stub thu request | Tránh gửi email thật, tái lập được lỗi | Provider sandbox với mailbox/test address để kiểm tra tích hợp |
| Hoàn tiền/thanh toán thất bại giữa hai bước | Stub dựng kịch bản lỗi cho test resilience; sandbox cho tương thích | Cần chủ động tạo timeout/500/duplicate để kiểm tra compensation | Smoke test từng luồng provider hỗ trợ |

**Không gộp mọi bảo đảm vào một test.** Ví dụ, để bảo vệ tích hợp với provider, bạn có thể cần cả test client với stub (đầy đủ nhánh lỗi, nhanh và tái lập) **và** một số bài sandbox (xác nhận hợp đồng thật). Mỗi bài bảo vệ một rủi ro khác nhau.

## 4. Quy trình đưa ra quyết định

### Bước 1: Xác định mục tiêu và ranh giới SUT

Viết câu mô tả có thể kiểm chứng:

> Khi khách hàng tạo đơn, service lưu đúng một đơn hàng trong PostgreSQL và xử lý phản hồi `AUTHORIZED` từ payment API; khi payment timeout, service không đánh dấu đơn đã thanh toán.

Điểm vào có thể là `POST /checkout`, và kết quả là HTTP status cùng bản ghi database sau commit. Với mục tiêu này, **PostgreSQL thật** và **HTTP stub của payment** là một lựa chọn hợp lý.

Nếu thay mục tiêu thành “provider thật chấp nhận idempotency key và tạo một giao dịch test”, phải có bài kiểm thử khác dùng sandbox hoặc hợp đồng thực, không thể suy ra từ HTTP stub.

### Bước 2: Lập bản đồ dependency và đánh dấu mỗi cạnh

```mermaid
flowchart LR
    T["JUnit HTTP test"] -->|"HTTP thật"| API["Checkout API"]
    subgraph SUT["Ứng dụng Spring Boot"]
        API --> Service["CheckoutService"]
        Service --> Repo["OrderRepository"]
        Service --> Client["PaymentHttpClient"]
        Service --> Pub["Event publisher"]
    end
    Repo -->|"SQL/JDBC thật"| PG[("PostgreSQL<br/>Testcontainers")]
    Client -->|"HTTP thật"| Stub["Payment HTTP stub<br/>WireMock"]
    Pub -.->|"kịch bản test Kafka riêng"| Kafka["Kafka thật<br/>Testcontainers"]
    Client -.->|"bài kiểm tra hợp đồng riêng"| Sandbox["Payment sandbox<br/>nhà cung cấp"]
```

Chú ý: Kafka và sandbox trong sơ đồ là **các hướng kiểm thử riêng**, không buộc phải có trong test API → PostgreSQL → payment stub đang xét. Với mỗi kịch bản, cần chỉ rõ các cạnh thật, giả lập và ngoài phạm vi.

### Bước 3: Xác định lỗi nào chỉ dependency thật mới làm lộ ra

Tự hỏi:

- Lỗi có liên quan đến **engine/giao thức** không (SQL type, transaction isolation, Kafka record format, Redis expiry)?
- Lỗi có liên quan đến **cấu hình triển khai** không (IAM, ACL, TLS, secret, mạng, topology)?
- Lỗi có liên quan đến **hợp đồng của provider** không (field bắt buộc, trạng thái nghiệp vụ, version API)?
- Cần mô phỏng **lỗi hiếm** và kiểm chứng xử lý lỗi không (timeout, `429`, `503`, response sai định dạng)?

Nếu rủi ro nằm ở engine/giao thức, dùng dependency thật hoặc đủ tương đương. Nếu rủi ro nằm ở xử lý lỗi phía ứng dụng, test double ở **ranh giới giao thức** thường điều khiển được tình huống tốt hơn. Nếu rủi ro nằm ở hợp đồng thực tế của provider, đưa sandbox/contract verification vào chiến lược.

### Bước 4: Đánh giá kiểm soát và chi phí

Xét thời gian khởi tạo, chi phí giao dịch, số lần retry, tình trạng mạng, giới hạn tốc độ, dữ liệu tồn dư, yêu cầu secret, khả năng chạy song song và khả năng chẩn đoán. Một dependency có thể rất thật nhưng không phù hợp chạy ở mọi pull request.

### Bước 5: Ghi ranh giới và bằng chứng chấp nhận

Ví dụ bản ghi lựa chọn ngắn:

```text
Kịch bản: Checkout trả AUTHORIZED và lưu trạng thái thanh toán.
SUT: REST API, Spring service, repository, PaymentHttpClient.
THẬT: HTTP server, PostgreSQL 16, JDBC/JPA, HTTP client.
GIẢ LẬP: Payment provider ở ranh giới HTTP bằng WireMock.
NGOÀI PHẠM VI: API payment provider thực, Kafka publication.
PASS: HTTP 201; DB lưu trạng thái tương ứng sau commit;
      WireMock nhận đúng một POST có idempotency key/payload.
TÁCH RIÊNG: Contract/sandbox test kiểm tra tương thích provider.
CÔ LẬP: request ID riêng mỗi test; reset stub; DB cleanup hoặc schema riêng.
```

## 5. Thực hành: PostgreSQL thật + payment HTTP stub trong Spring Boot

Giả sử hệ thống có `POST /checkout` nhận `requestId`, `sku` và `quantity`. Checkout service gửi `POST /charges` bằng HTTP client đến `payment.api.base-url`, lưu `payment_status` vào bảng `orders` và trả HTTP 201 khi được chấp thuận.

Mục tiêu của ví dụ: **tích hợp thật từ HTTP vào Spring Boot và PostgreSQL, đồng thời kiểm tra HTTP request tới payment stub**. Ví dụ minh họa cần được điều chỉnh cho DTO, schema, authentication, migration và logic ứng dụng cụ thể; đây chưa phải một dự án hoàn chỉnh có thể chạy độc lập.

Với Spring Boot **3.1+**, JUnit Jupiter, AssertJ, Testcontainers và WireMock, test có thể được cấu trúc như sau:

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
class CheckoutIntegrationIT {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    // HTTP stub chạy cổng ngẫu nhiên; phía client của ứng dụng vẫn dùng HTTP thật.
    static final WireMockServer paymentStub =
            new WireMockServer(options().dynamicPort());

    static {
        paymentStub.start();
    }

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry registry) {
        registry.add("payment.api.base-url", paymentStub::baseUrl);
    }

    @Autowired
    TestRestTemplate http;

    @Autowired
    JdbcTemplate jdbc;

    @BeforeEach
    void resetStub() {
        paymentStub.resetAll();
    }

    @AfterAll
    static void stopStub() {
        paymentStub.stop();
    }

    @Test
    void approvedPaymentIsPersisted() {
        String requestId = UUID.randomUUID().toString();

        paymentStub.stubFor(post(urlEqualTo("/charges"))
                .withRequestBody(matchingJsonPath(
                        "$.idempotencyKey", equalTo(requestId)))
                .willReturn(okJson("""
                        {"authorizationId":"auth-test-1",
                         "status":"AUTHORIZED"}
                        """)));

        var response = http.postForEntity(
                "/checkout",
                Map.of("requestId", requestId,
                       "sku", "BOOK-1",
                       "quantity", 1),
                Map.class);

        assertThat(response.getStatusCode())
                .isEqualTo(HttpStatus.CREATED);

        // Đã chạy qua client HTTP thật và stub nhận được request.
        paymentStub.verify(1, postRequestedFor(urlEqualTo("/charges"))
                .withRequestBody(matchingJsonPath(
                        "$.idempotencyKey", equalTo(requestId))));

        // Đọc trạng thái từ PostgreSQL thật sau khi endpoint trả response.
        String status = jdbc.queryForObject(
                "select payment_status from orders where request_id = ?",
                String.class, requestId);
        assertThat(status).isEqualTo("AUTHORIZED");
    }
}
```

**Dependency test cần chuẩn bị:** `spring-boot-starter-test`, `spring-boot-testcontainers`, `org.testcontainers:junit-jupiter`, `org.testcontainers:postgresql` và WireMock có API `WireMockServer`; ứng dụng cần JDBC driver PostgreSQL, `JdbcTemplate` và migration/schema tương ứng. Java text block `"""` yêu cầu Java 15+ (thực tế Spring Boot 3.x dùng Java 17+).

Giải thích ranh giới kiểm thử:

1. `@SpringBootTest(RANDOM_PORT)` dùng HTTP server thật để gọi endpoint, không gọi trực tiếp method controller.
2. `@ServiceConnection` cấu hình connection tới PostgreSQL container mà ứng dụng sử dụng. Nếu mục tiêu bao gồm migration/constraint, phải để Flyway/Liquibase hoặc cơ chế schema thực chạy trong test.
3. `@DynamicPropertySource` thay base URL của payment client bằng địa chỉ HTTP stub trên cổng ngẫu nhiên. Client thật vẫn serialize JSON, thực hiện HTTP và parse response.
4. `paymentStub.verify(...)` xác minh request thực đến stub với idempotency key đúng; `JdbcTemplate` đọc trạng thái đã lưu trong database.
5. `paymentStub.resetAll()` tách expectation/recorded requests giữa các test. `requestId` riêng giảm đụng khóa nhưng **không tự làm sạch bảng**; cần cleanup hoặc database/schema cô lập theo chính sách của bộ test.

**Phạm vi không được suy diễn:** test trên chưa kiểm tra payment provider thật, token của provider, TLS với provider, giao dịch thanh toán production, Kafka hay mọi nhánh lỗi. Các nhánh này cần test riêng nếu có rủi ro tương ứng.

### Biến thể: kiểm thử lỗi bên ngoài có kiểm soát

Nếu payment API trả `503 Service Unavailable`, ta có thể thay stub của kịch bản bằng:

```java
paymentStub.stubFor(post(urlEqualTo("/charges"))
        .willReturn(aResponse()
                .withStatus(503)
                .withHeader("Content-Type", "application/json")
                .withBody("{\"error\":\"unavailable\"}")));
```

Sau đó kiểm tra HTTP response và trạng thái đơn hàng phù hợp hợp đồng nghiệp vụ, số lần retry cho phép và việc không đánh dấu thanh toán thành công. Có thể dùng `withFixedDelay(...)` để tạo phản hồi chậm hơn **client timeout** được cấu hình, nhưng phải định nghĩa deadline hợp lý để test không treo.

Không nên gom toàn bộ `200`, `400`, `429`, `500`, disconnect và timeout vào một test dài. Mỗi nhánh lỗi nên có fixture và assertion riêng, được đặt tên theo hành vi; như vậy dễ nhận diện kịch bản hỏng trong CI.

## 6. Khi nào cần sandbox thay cho stub?

Ví dụ payment HTTP stub có thể trả:

```json
{
  "authorizationId": "auth-test-1",
  "status": "AUTHORIZED"
}
```

Ứng dụng xử lý response ấy đúng **không** đồng nghĩa provider thật chấp nhận request. Có thể provider thực tế yêu cầu header idempotency, một trường bổ sung, phiên bản API khác hoặc các giá trị trạng thái khác. Cần một nguồn xác nhận độc lập:

- **Hợp đồng API/consumer-driven contract:** so sánh kỳ vọng client với OpenAPI/schema hoặc kiểm chứng hợp đồng cùng provider. Contract do nhóm client tự viết mà không có provider verification vẫn có thể sai.
- **Provider sandbox:** thực hiện một số giao dịch test hợp lệ và tình huống lỗi mà sandbox hỗ trợ; assert request, response và callback thực tế.
- **Smoke test sau triển khai:** xác minh kết nối/cấu hình đặc thù môi trường triển khai khi được phép, có ranh giới và tài khoản test an toàn.

Sandbox đặc biệt hữu ích khi kiểm tra authentication, webhook signature, callback URL và quy tắc dữ liệu thực của provider. Tuy nhiên, sandbox thường không thích hợp để ép mọi nhánh lỗi khó tái tạo như timeout đúng 3 giây, race condition và cùng một response 500 lặp lại theo đúng số lần. **Stub** phù hợp hơn để tái hiện chính xác các kịch bản điều khiển lỗi.

### Quy tắc vận hành sandbox

| Hạng mục | Điều cần thiết kế trước |
| --- | --- |
| **Tách môi trường** | Base URL, credentials và account chỉ dành cho sandbox, không nhận nhầm production endpoint |
| **Quản lý secret** | Lấy token từ secret manager/CI environment, không ghi khóa vào repository hoặc log |
| **Dữ liệu thử** | Dùng định danh test và dữ liệu được phép sử dụng, tránh PII hoặc giao dịch thật |
| **Cleanup** | Xóa/đóng test entity theo khả năng của provider; thiết kế trường hợp sandbox không hỗ trợ rollback |
| **Idempotency** | Gắn request key riêng cho mỗi lần chạy; hiểu được giới hạn replay của provider |
| **Rate limit/chi phí** | Giới hạn tần suất, quy mô và concurrency; tránh kiểm thử tải vào sandbox không được phép |
| **Độ sẵn sàng** | Timeout có giới hạn, retry có điều kiện; phân biệt outage của sandbox với lỗi của ứng dụng |
| **Bằng chứng** | Lưu request ID, correlation ID và mã lỗi đã che dữ liệu nhạy cảm để debug |
| **Phiên bản** | Ghi API version và ngày/nguồn hợp đồng, tránh kỳ vọng đã lỗi thời |
| **Quyền chạy** | Xác định ai/nhánh pipeline được phép gọi sandbox và cách bật/tắt có chủ đích |

Một test sandbox thất bại vì outage bên thứ ba **vẫn cần được báo**; không nên bỏ qua thất bại hoặc tự động đổi sang pass. Nhưng cần phân loại rõ **lỗi hợp đồng**, **mạng/credential/quota** và **phụ thuộc sandbox**, để biết ai phải xử lý.

## 7. Kết hợp nhiều mức kiểm thử trong pipeline

Một chiến lược thực dụng phân bố các bảo đảm theo độ xác thực và chi phí:

| Nơi chạy | Mục tiêu | Dependency phù hợp | Tiêu chí |
| --- | --- | --- | --- |
| **Mỗi commit/PR** | Phản hồi nhanh, tái lập | PostgreSQL/Kafka/Redis Testcontainers cho ranh giới quan trọng; HTTP stub cho provider ngoài | Thời gian ổn định, không phụ thuộc external credential/mạng bên thứ ba |
| **Merge/main hoặc pipeline tích hợp riêng** | Kiểm tra các kịch bản liên service quan trọng | Nhiều service thật trong môi trường cô lập, contract verification | Quan sát lỗi tương thích giữa các thành phần |
| **Lịch định kỳ / trước release** | Xác nhận thực tế provider và drift hợp đồng | Sandbox + một số bài smoke có dữ liệu test | Credential và endpoint được quản lý; kết quả có thể phân loại |
| **Staging / sau triển khai** | Phát hiện cấu hình hạ tầng, quyền, network, secrets | Các dependency theo topology môi trường | Chỉ chạy các hành vi có thể kiểm soát, tránh tác dụng phụ production |

Đây là **cách tổ chức đề xuất**, không phải quy tắc cứng. Nếu một hợp đồng provider quan trọng và sandbox đủ ổn định, một số sandbox test có thể là điều kiện bắt buộc trước release. Ngược lại, không nên bắt mọi PR chờ sandbox không ổn định khi đã có lớp test tái lập bao phủ logic client.

### Quy tắc phân loại thất bại

Ghi thông tin đủ để nhận biết:

- **Sai nghiệp vụ hoặc mapping:** request/response/DB assertion không khớp → lỗi ứng dụng cần sửa.
- **Sai tích hợp:** khác schema, SQL constraint, broker serialization, provider contract → lỗi tương thích cần điều tra.
- **Môi trường test:** container không lên, thiếu Docker, thiếu secret, sandbox không sẵn sàng → sự cố hạ tầng hoặc cấu hình.
- **Không xác định được:** bằng chứng/timeout thiếu rõ ràng → sửa khả năng chẩn đoán của test, không tự mặc định đó là lỗi flaky vô hại.

Test chạy với sandbox không cần được loại khỏi quan sát chất lượng chỉ vì nó “thường flaky”. Tách báo cáo, quản lý retry có giới hạn và xử lý nguyên nhân gốc sẽ cho tín hiệu đáng tin cậy hơn.

## 8. Các bẫy kỹ thuật khi trộn dependency thật và giả lập

### 8.1. Ứng dụng gọi nhầm endpoint thật

Nếu cấu hình payment base URL trong profile test không được thay đúng, một test tưởng đang dùng stub có thể gọi endpoint ngoài. Cần cố định và assert cấu hình test, dùng cổng ngẫu nhiên và bảo đảm stub đã sẵn sàng trước khi client được khởi tạo. Với hệ thống nhạy cảm, có thể chặn network egress không thuộc allowlist của test.

### 8.2. Mock ở ranh giới quá gần code

Ví dụ `@MockitoBean`/`@MockBean` thay `PaymentHttpClient` rồi `verify(charge(...))` sẽ bỏ qua serialization/HTTP. Cách đó vẫn hữu ích trong unit/service test, nhưng không thể được báo cáo là đã xác minh HTTP integration. Nếu mục tiêu là REST client, để HTTP client thật và đặt stub ở đầu bên kia đường mạng.

### 8.3. Transaction làm che kết quả sau commit

Test repository chạy cùng transaction của Spring TestContext có thể rollback thuận tiện, nhưng khi `RANDOM_PORT` gọi HTTP server thật, request xử lý trong transaction/thread riêng. `@Transactional` trên method test **không tự rollback dữ liệu server đã commit**. Chọn cleanup, truncate/reset theo đúng thứ tự khóa ngoại, hoặc schema/database cô lập. Khi kiểm tra outbox và event phát **sau commit**, phải đợi commit thực rồi mới xác minh.

### 8.4. Đánh đồng outbox row với message đã tới broker

Nếu mục tiêu là messaging, xác minh database có row outbox chưa đủ. Cần chạy relay thật, broker thật và đầu đọc/consumer test có khả năng thu đúng event. Kiểm chứng key, schema, payload, group, khả năng đọc sau khi publish và hành vi khi retry/duplicate.

### 8.5. Dữ liệu dùng chung khiến test đụng nhau

PostgreSQL container dùng chung giữa nhiều test có thể tiết kiệm thời gian, nhưng bảng, idempotency key và migration phải được quản lý. WireMock server cũng cần reset stub và request journal giữa test. Đối với Kafka, cần group ID/topic hoặc correlation ID phù hợp để tránh nhận nhầm event từ bài khác. Không nên dựa vào thứ tự chạy test.

### 8.6. Bất đồng bộ và chờ cố định

Nếu service phát event rồi consumer cập nhật database, dùng polling có deadline theo điều kiện thực tế (ví dụ Awaitility). `Thread.sleep(5000)` không chứng minh hoàn thành: máy CI chậm có thể chưa xong, máy nhanh lại phí thời gian. Deadline phải dựa trên SLO kiểm thử và thông tin quan sát, không đặt vô hạn.

### 8.7. Stub quá dễ dãi, gây “pass giả”

Nếu WireMock match mọi `POST` và trả `200`, URL, JSON, header hoặc idempotency key sai vẫn có thể pass. Hãy đặt stub match đúng method/path/header/body quan trọng; verify request sau test. Với contract quan trọng, tạo schema/fixture từ nguồn được quản lý và bổ sung contract hoặc sandbox test để kiểm tra drift.

### 8.8. Container thật nhưng cấu hình khác production

PostgreSQL 16 container có thể bắt lỗi SQL của ứng dụng, nhưng không tự kiểm tra database production version khác, TLS, replication, permission hạn chế hay failover. Chọn image/version nhất quán và bổ sung staging test cho phần hạ tầng mà container local không thể đại diện.

## 9. Bài thực hành quyết định phạm vi

**Bối cảnh:** Hệ thống `Subscription` nhận `POST /subscriptions`, lưu bản ghi qua JPA/PostgreSQL, gửi `SubscriptionCreated` lên Kafka, consumer gọi dịch vụ email ngoài, và cache trạng thái trong Redis.

Đội phát triển đưa ra bốn mục tiêu:

1. “Phát hiện lỗi transaction và unique constraint khi đăng ký trùng `customerId + planId`.”
2. “Chứng minh event `SubscriptionCreated` có thể được consumer deserialize và lưu trạng thái.”
3. “Chứng minh HTTP client gửi email đúng JSON, header và xử lý `429` theo retry policy.”
4. “Xác nhận email provider chấp nhận credentials và payload theo phiên bản API đang dùng.”

**Một phương án phù hợp:**

| Mục tiêu | SUT/ranh giới thật | Stub/sandbox | Bằng chứng PASS |
| --- | --- | --- | --- |
| **1. Ràng buộc DB** | Service, JPA, PostgreSQL Testcontainers; migration thật | Email, Kafka, Redis ngoài phạm vi nếu đường chạy không cần | Tạo hợp lệ thành công; đăng ký trùng bị từ chối theo hợp đồng; DB không có bản ghi trùng sau commit |
| **2. Kafka** | Kafka container, serializer, listener, service, DB nếu consumer cần lưu | Producer upstream có thể là test publisher; email ngoài phạm vi | Consumer đọc được đúng event và ghi trạng thái; kiểm tra replay/duplicate |
| **3. HTTP email client** | Email HTTP client, JSON serializer, HTTP transport | WireMock/MockWebServer trả `200`/`429`/`500` | Request đúng method/header/body, retry có giới hạn, không gửi tác dụng phụ sai |
| **4. Provider compatibility** | Email client gọi endpoint thử nghiệm của provider | **Sandbox** của provider | Provider chấp nhận auth, payload và trả kết quả hợp lệ theo hợp đồng hiện hành |

**Câu hỏi tự kiểm tra:** Nếu mục tiêu (3) dùng Mockito mock `EmailClient` và kiểm tra `send` đã được gọi, còn thiếu điều gì? **Trả lời:** chưa có bằng chứng về URL, HTTP method, JSON serialization, authorization header, timeout hoặc việc xử lý `429` qua HTTP. Nếu mục tiêu (4) dùng WireMock do đội phát triển viết, còn thiếu bằng chứng gì? **Trả lời:** provider thật có thể yêu cầu hoặc trả về hành vi khác; cần contract verification/sandbox test để kiểm chứng tính tương thích.

### Bài tập mở rộng

Hãy xây dựng bảng cho một hệ thống mới gồm API, PostgreSQL, Redis, Kafka và một payment provider. Với mỗi dependency, ghi:

```text
Dependency:
Rủi ro cần bắt:
Chế độ: thật / stub / fake / emulator / sandbox / ngoài phạm vi
Môi trường chạy:
Giải thích lựa chọn:
Assertion quan sát sau ranh giới:
Dữ liệu fixture + cách cleanup:
Giới hạn bằng chứng:
Nhóm test/pipeline:
```

Nếu chưa chỉ ra được một assertion **sau ranh giới**, nhiều khả năng bạn chưa xác định đủ mục tiêu để lựa chọn dependency.

## 10. Checklist trước khi triển khai test

- [ ] Tôi đã diễn đạt rõ lỗi muốn phát hiện và kết quả cần quan sát.
- [ ] Tôi đã phân biệt **SUT**, dependency thật, dependency giả lập và thành phần ngoài phạm vi cho *từng kịch bản*.
- [ ] Tôi dùng DB/broker/cache thật ở nơi cần kiểm chứng đặc tính của chính engine hoặc protocol.
- [ ] Nếu kiểm tra HTTP client, tôi để client thật gửi request đến HTTP stub và verify dữ liệu ở ranh giới.
- [ ] Tôi có test contract/sandbox cho các hợp đồng bên thứ ba quan trọng mà stub không đủ chứng minh.
- [ ] Tôi biết sandbox khác production ở điểm nào và không dùng kết quả sandbox để khẳng định quá mức.
- [ ] Tôi quản lý endpoint, credential, secret, version, timeout, quota và tác dụng phụ của sandbox.
- [ ] Tôi thiết kế fixture, cleanup, idempotency key và cô lập cho test chạy song song.
- [ ] Tôi hiểu transaction boundary; không phụ thuộc vào rollback test khi request HTTP chạy ở server thread.
- [ ] Nếu kiểm tra messaging/bất đồng bộ, tôi có bằng chứng ở broker/consumer và polling có deadline.
- [ ] Tôi tách test nhanh, tái lập trong PR khỏi test môi trường từ xa khi có lý do rõ ràng.
- [ ] Báo cáo CI đủ thông tin để phân loại lỗi ứng dụng, hợp đồng và hạ tầng.

## Tổng kết

Chọn dependency trong integration test là một quyết định về **bằng chứng**. Chạy dependency thật ở nơi đặc tính của engine, transaction hoặc protocol có thể gây lỗi. Dùng stub/fake/emulator có chủ đích để điều khiển những ranh giới không phải trọng tâm, nhưng hiểu rõ những gì chúng bỏ qua. Dùng sandbox hoặc contract verification khi cần xác nhận hành vi phía provider, cùng cơ chế quản lý môi trường để tránh test mất tính tái lập. Với cách tổ chức này, bộ JUnit/Spring TestContext/Testcontainers kiểm tra được các tích hợp quan trọng trong CI mà vẫn dễ cô lập, giải thích và bảo trì.
