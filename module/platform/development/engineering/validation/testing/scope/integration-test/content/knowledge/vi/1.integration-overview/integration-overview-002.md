# Thành phần, module, hệ thống và ranh giới tích hợp

> **Chương:** Tổng quan tích hợp  
> **Phạm vi:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — thiết kế kiểm thử tích hợp để xác minh tương tác thực giữa API, service, database, messaging và phụ thuộc bên ngoài; thực hành với JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để test ổn định trong CI.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **thành phần** (*component*), **module**, **hệ thống** (*system*) và **ranh giới tích hợp** (*integration boundary*) trong một ứng dụng thực tế.
2. Đọc sơ đồ kiến trúc để nhận diện nơi phát sinh hợp đồng dữ liệu, giao thức, trạng thái và lỗi cần kiểm thử.
3. Chọn phạm vi kiểm thử tích hợp đủ để xác minh một tương tác thật mà không biến mọi bài test thành kiểm thử đầu cuối.
4. Thiết kế ví dụ tích hợp Spring Boot ↔ PostgreSQL và xác định phần nào cần kiểm thử riêng khi thêm Kafka hoặc dịch vụ HTTP bên ngoài.
5. Nhận diện các rủi ro về transaction, dữ liệu dùng chung, bất đồng bộ và môi trường CI.

## 1. Bốn khái niệm cần tách bạch

Các thuật ngữ này mô tả kiến trúc ở **những mức trừu tượng khác nhau**. Chúng không mặc nhiên quyết định loại test: một thành phần có thể chứa nhiều module; một hệ thống có thể có nhiều service triển khai độc lập; ranh giới tích hợp có thể xuất hiện cả bên trong cùng một tiến trình.

| Khái niệm | Câu hỏi nhận diện | Ví dụ trong ứng dụng đặt hàng | Điều cần quan sát khi test |
|---|---|---|---|
| **Thành phần (component)** | Đơn vị có trách nhiệm và giao diện tương đối rõ là gì? | `OrderService`, `InventoryGateway`, `OutboxPublisher` | Giá trị trao đổi, tác dụng phụ, quy tắc gọi và lỗi truyền qua giao diện |
| **Module** | Những lớp/thành phần nào được đóng nhóm theo một năng lực hoặc quy ước phụ thuộc? | Module `ordering` gồm API, domain, repository của đặt hàng | Hợp đồng giữa các module; module này có dùng đúng API của module kia không |
| **Hệ thống (system)** | Tập hợp các đơn vị phối hợp để thực hiện một mục tiêu nghiệp vụ và có phạm vi vận hành nào? | Hệ thống đặt hàng gồm API, cơ sở dữ liệu, publisher; phối hợp với hệ thống thông báo | Luồng nghiệp vụ xuyên thành phần, tiến trình và tài nguyên |
| **Ranh giới tích hợp (integration boundary)** | Tại đâu hai phía trao đổi dữ liệu, quyền điều khiển hoặc trạng thái qua một hợp đồng? | API ↔ service, ứng dụng ↔ PostgreSQL, publisher ↔ Kafka, consumer ↔ HTTP provider | Tính tương thích hợp đồng, ánh xạ dữ liệu, thời điểm, lỗi, retry và tính nhất quán |

### Thành phần không đồng nghĩa microservice

`OrderService` là một thành phần dù chỉ là một lớp chạy trong ứng dụng Spring Boot. Một microservice là **đơn vị triển khai/vận hành**, có thể chứa hàng chục thành phần và module. Ngược lại, một thư viện Java cũng có thể đóng vai trò thành phần được dùng qua một giao diện công khai.

### Module không nhất thiết có ranh giới mạng

Module `ordering` gọi module `inventory` qua một Java interface trong cùng JVM vẫn là tương tác giữa hai module. Nó khác với HTTP call: không có serialization hay network timeout, nhưng vẫn có thể có sai lệch hợp đồng về ý nghĩa dữ liệu, exception hoặc transaction.

### Hệ thống phụ thuộc vào góc nhìn

Với đội phát triển đặt hàng, PostgreSQL và Kafka có thể thuộc **môi trường vận hành** của hệ thống, còn dịch vụ gửi email là hệ thống bên ngoài. Với một sơ đồ toàn doanh nghiệp, đặt hàng và thông báo lại là hai hệ thống con. Hãy ghi rõ **phạm vi đang xét** trước khi tuyên bố “kiểm thử toàn hệ thống”.

## 2. Ranh giới tích hợp xuất hiện ở đâu?

Xét luồng: khách tạo đơn qua REST API; dịch vụ ghi đơn và sự kiện vào PostgreSQL; một publisher đẩy sự kiện lên Kafka; consumer của hệ thống thông báo gọi nhà cung cấp email.

```mermaid
flowchart LR
    Client[Khách hàng] -->|HTTP/JSON| API[Orders API]
    subgraph Ordering[Hệ thống đặt hàng]
        API -->|Gọi phương thức| S[OrderService]
        S -->|JDBC/JPA| DB[(PostgreSQL: orders)]
        S -->|Cùng giao dịch DB| OB[(PostgreSQL: outbox)]
        OB -->|Đọc sự kiện chờ gửi| Pub[OutboxPublisher]
    end
    Pub -->|Producer / topic orders.created| K[(Kafka)]
    K -->|Consumer| Notify[NotificationService]
    Notify -->|HTTPS| Email[Email provider]
```

Trong sơ đồ, có ít nhất sáu điểm cần xem xét:

| Ranh giới | Hợp đồng quan trọng | Rủi ro điển hình | Bằng chứng test có giá trị |
|---|---|---|---|
| Client → Orders API | HTTP method, URL, JSON schema, validation, mã trạng thái | `400` bị trả thành `500`; field bị bỏ qua | Response thực và trạng thái lưu trữ phù hợp với request |
| API → `OrderService` | DTO → domain, quy tắc nghiệp vụ, ngoại lệ | Mapping sai số lượng, lỗi xử lý bị nuốt | Luồng qua web layer tới logic thật tạo đúng đơn |
| Service → PostgreSQL | Schema, kiểu dữ liệu, constraint, khóa ngoại, transaction | Lưu sai kiểu, thiếu migration, rollback không như dự kiến | Query dữ liệu thật và xác nhận constraint thực thi |
| Service → outbox | Ghi đơn và sự kiện trong cùng transaction | Có đơn nhưng không có sự kiện, hoặc có sự kiện cho đơn rollback | Commit thành công có cả hai bản ghi; thất bại không để lại bản ghi nửa vời |
| Publisher → Kafka → Consumer | Topic, key, serialization, schema, acknowledgment, retry | Consumer đọc sai payload, trùng thông điệp, mất thứ tự | Consumer thật nhận sự kiện và tạo hiệu ứng mong đợi, kể cả khi có retry |
| Consumer → Email provider | HTTPS, authentication, timeout, response, rate limit | Xử lý sai `429`/`5xx`, gửi lặp | Request đúng hợp đồng; phản ứng trước lỗi có kiểm soát |

**Quy tắc trọng tâm:** ranh giới là **nơi hai phía phải đồng ý với nhau về một hợp đồng**, không đơn thuần là một đường nối trên sơ đồ. Khi vượt ranh giới mạng hoặc tiến trình, thêm các yếu tố như serialization, độ trễ, lỗi tạm thời và eventual consistency. Khi vượt ranh giới lưu trữ, thêm schema, constraint, isolation và commit/rollback.

### Phân biệt ba loại ranh giới hay bị lẫn

- **Ranh giới mã nguồn:** package/module/interface. Kiểm thử tích hợp giữa hai module kiểm tra cách chúng cộng tác, nhưng không chứng minh network hay database hoạt động.
- **Ranh giới tiến trình/triển khai:** REST, gRPC, broker, RPC. Ở đây xuất hiện kết nối, serialization, version, timeout và retry.
- **Ranh giới sở hữu dữ liệu:** một service ghi dữ liệu của mình; service khác truy cập qua API/event. Test không nên dựa vào việc đọc trực tiếp database riêng của hệ thống bên ngoài nếu đó không phải hợp đồng được hỗ trợ.

Một luồng thực tế thường đi qua **nhiều** loại ranh giới. Khi viết test, nêu rõ những ranh giới nào là thật và những ranh giới nào đang được thay bằng test double.

## 3. Xác định phạm vi của integration test

Một bài integration test đáng tin cậy cần **ít nhất một tương tác thực giữa các đơn vị** đang được kiểm tra. “Thực” ở đây có nghĩa giao diện/hạ tầng liên quan được thực thi đúng cơ chế sản phẩm sử dụng, thay vì chỉ cấu hình mock để trả giá trị định sẵn.

Ví dụ:

| Bài test | Thành phần/hạ tầng thật | Ranh giới đã chứng minh | Chưa chứng minh |
|---|---|---|---|
| Gọi `OrderService` với `OrderRepository` được mock | Service | Logic trong service, giả định về repository | JPA mapping, SQL, schema, transaction |
| `@DataJpaTest` + PostgreSQL Testcontainers | JPA/repository + PostgreSQL thật | Repository ↔ database | REST mapping, toàn luồng tạo đơn |
| `@SpringBootTest` + HTTP test client + PostgreSQL Testcontainers | API, service, repository, PostgreSQL | HTTP → application → persistence | Kafka và email nếu chưa tham gia test |
| Spring Boot + Kafka Testcontainers + consumer thật | Producer, broker, consumer | Publish/subscribe, serialization, listener | Provider bên ngoài nếu được stub |
| Chạy qua nhiều dịch vụ đang triển khai | Nhiều tiến trình và tài nguyên | Hợp đồng và phối hợp xuyên dịch vụ | Chưa mặc nhiên bao phủ mọi lỗi, mọi cấu hình production |

**Unit, integration, contract và end-to-end (E2E)** trả lời những câu hỏi khác nhau. Unit test tập trung một đơn vị logic. Integration test xác minh sự cộng tác tại ranh giới được chọn. Contract test tập trung vào lời hứa giữa provider và consumer (có thể kiểm tra mỗi phía độc lập). E2E test kiểm tra hành trình người dùng xuyên hệ thống. Chúng bổ sung nhau; tên annotation không quyết định tuyệt đối loại test.

### Chọn ranh giới theo rủi ro

Đối với mỗi tương tác, đặt câu hỏi:

1. **Dữ liệu đi qua đâu?** JSON, DTO, entity, SQL row, Avro/JSON event?
2. **Ai sở hữu hợp đồng?** Provider, consumer hay schema/database chung?
3. **Điều gì dễ sai khi tích hợp?** Version, cấu hình, transaction, mapping, timeout, retry, idempotency?
4. **Bằng chứng quan sát được là gì?** HTTP response, database row, event đã tiêu thụ, request tới provider?
5. **Cần giữ thật những gì?** Ví dụ dùng PostgreSQL thật để bắt lỗi SQL dialect; dùng HTTP stub có kiểm soát để mô phỏng `503` của email provider.

Không cần bật tất cả các dependency ở mọi test. Test toàn luồng dễ chậm và khó xác định lỗi; test từng ranh giới với tài nguyên thật giúp khoanh vùng lỗi, sau đó dùng một số ít bài xuyên hệ thống để kiểm tra phối hợp tổng thể.

## 4. Ví dụ: HTTP → Spring Boot → PostgreSQL thật

Giả sử ứng dụng có endpoint `POST /orders`, trả `201 Created` cùng trường `id`, bảng `orders` lưu đơn và bảng `outbox_events` lưu sự kiện `OrderCreated`. Yêu cầu nghiệp vụ: **đơn và sự kiện phải được ghi trong cùng transaction**.

Test dưới đây là **mẫu minh họa để điều chỉnh theo API/schema thực tế**, không phải mã có thể chạy độc lập khi chưa có ứng dụng, migration và dependency tương ứng.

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
class OrderApiIntegrationTest {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_it")
            .withUsername("it")
            .withPassword("it");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;

    @Test
    void creatingOrder_persistsOrderAndOutboxEvent() {
        String customerId = UUID.randomUUID().toString();
        var request = Map.of(
            "customerId", customerId,
            "sku", "book-001",
            "quantity", 2
        );

        ResponseEntity<JsonNode> response =
            http.postForEntity("/orders", request, JsonNode.class);

        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.CREATED);
        assertThat(response.getBody()).isNotNull();
        UUID orderId = UUID.fromString(response.getBody().path("id").asText());

        Integer orders = jdbc.queryForObject(
            "SELECT COUNT(*) FROM orders WHERE id = ? AND customer_id = ?",
            Integer.class, orderId, customerId
        );
        Integer events = jdbc.queryForObject(
            "SELECT COUNT(*) FROM outbox_events " +
            "WHERE aggregate_id = ? AND event_type = 'OrderCreated'",
            Integer.class, orderId
        );

        assertThat(orders).isEqualTo(1);
        assertThat(events).isEqualTo(1);
    }
}
```

### Test này thực sự xác minh điều gì?

- `TestRestTemplate` gửi HTTP vào ứng dụng chạy ở **random port**: web layer, validation và mapping được thực thi thật.
- Spring TestContext tạo application context và kết nối tới PostgreSQL do **Testcontainers** khởi chạy; các migration của ứng dụng phải được áp dụng vào cơ sở dữ liệu test.
- Truy vấn `JdbcTemplate` xác minh **hiệu ứng đã lưu**, không chỉ xác minh response. Khi request đi qua HTTP, mã xử lý chạy ngoài transaction của phương thức test, vì thế test có thể quan sát dữ liệu đã commit.
- Hai assertion kiểm tra trạng thái thành công. Để chứng minh **tính nguyên tử khi lỗi**, cần thêm một kịch bản buộc ghi outbox thất bại và kiểm tra đơn **không** được commit; chỉ thấy hai row khi thành công là chưa đủ để chứng minh rollback.

**Giới hạn có chủ đích:** ví dụ chưa khởi chạy Kafka, publisher và consumer. Nó chứng minh việc ghi outbox cùng đơn, **không** chứng minh sự kiện đã được phát lên broker hay gửi email. Nếu `aggregate_id` hoặc `id` không phải UUID ở schema thật, cần thay kiểu và câu SQL cho phù hợp.

### Kiểm thử failure path cho transaction

Một kịch bản có ý nghĩa là làm cho thao tác ghi sự kiện vào outbox thất bại **bên trong cùng transaction nghiệp vụ** (chẳng hạn vi phạm constraint qua fixture được kiểm soát). Gửi request tạo đơn và xác nhận:

1. API phản hồi lỗi theo hợp đồng; không giả định mọi lỗi phải trả cùng một HTTP status.
2. Không có bản ghi `orders` thuộc request đó.
3. Không có bản ghi outbox tương ứng.

Đừng tạo lỗi *sau* khi transaction đã commit rồi kết luận rằng rollback phải xóa đơn; vị trí lỗi quyết định kết quả hợp lệ. Nếu quy trình dùng saga/eventual consistency thay cho một transaction, phải kiểm thử **hành vi bù trừ** hoặc trạng thái trung gian phù hợp, không áp đặt atomicity xuyên database và broker.

## 5. Mở rộng ranh giới sang messaging và dịch vụ bên ngoài

### Kafka: bất đồng bộ làm thay đổi tiêu chí thành công

Giả sử `OutboxPublisher` đọc `outbox_events`, phát `OrderCreated` vào topic `orders.created`, và `NotificationService` tiêu thụ sự kiện. Một integration test đầy đủ cho đoạn này có thể dùng **Kafka Testcontainers**, producer/publisher thật và listener thật.

Trình tự kiểm tra điển hình:

1. Chuẩn bị một `orderId` mới và sự kiện outbox tương ứng.
2. Kích hoạt publisher thật; dùng broker Kafka thật trong container.
3. **Chờ có giới hạn** cho đến khi consumer ghi bản ghi xử lý hoặc tạo một hiệu ứng có thể quan sát. Dùng công cụ polling như Awaitility, không `Thread.sleep` với thời lượng cố định.
4. Xác minh `key`, `eventType`, `schemaVersion`, `orderId` và dữ liệu nghiệp vụ tại consumer; chỉ kiểm tra “topic có message” là chưa đủ nếu mục tiêu là consumer xử lý đúng.
5. Thử giao lại cùng `eventId` và kiểm tra hành vi **idempotent** (ví dụ chỉ có một notification record), theo đúng bảo đảm giao nhận của thiết kế.

Ví dụ ý tưởng assertion bất đồng bộ:

```java
await().atMost(Duration.ofSeconds(15)).untilAsserted(() -> {
    assertThat(notificationRepository.countByOrderId(orderId)).isEqualTo(1);
});
```

Đoạn trên giả định test đã khởi tạo Kafka, publisher, consumer và repository thật; `await()` là của Awaitility. `15` giây là **giới hạn test ví dụ**, cần hiệu chỉnh bằng quan sát CI, không phải SLA của sản phẩm. Test phải thất bại nếu điều kiện không xảy ra trong giới hạn đó.

Với hệ thống chấp nhận *at-least-once delivery*, message có thể được giao lặp. Không mặc định “mỗi event chỉ được nhận đúng một lần”. Hãy xác minh cách ứng dụng dùng `eventId`/unique constraint hoặc bảng processed-events để không lặp tác dụng phụ; nếu cần kiểm tra thứ tự, phải xét partition key và hợp đồng ordering thực tế.

### HTTP provider: quyết định dùng bản thật hay giả lập ở đâu

Với dịch vụ gửi email/thanh toán bên ngoài, test CI thông thường nên dùng **HTTP stub server có kiểm soát** như WireMock để thực thi HTTP client thật (URL, header, body, timeout, response parsing) nhưng chủ động tạo response `200`, `400`, `429`, `503` hoặc network timeout. Test riêng có thể dùng sandbox của nhà cung cấp để xác nhận tương thích thực tế; sandbox có thể chậm, thiếu ổn định hoặc có hạn mức.

Điểm quan trọng: nếu mock trực tiếp phương thức `EmailGateway.send()`, bạn **không** kiểm tra được serialization, HTTP header, timeout và retry ở lớp adapter. Nếu dùng HTTP stub, bạn kiểm tra được adapter ↔ giao thức HTTP, nhưng **chưa chứng minh** provider thật tuân theo hợp đồng. Consumer-driven contract test hoặc một số bài sandbox test có thể bù phần rủi ro này.

## 6. Thiết kế dữ liệu test, transaction và tính cô lập

### Fixture phải đủ dùng và dễ nhận biết

Một fixture tốt thể hiện trạng thái tối thiểu cần cho kịch bản: khách hợp lệ, SKU có thể đặt, dữ liệu kho tương ứng. Tên và ID nên giúp phân biệt từng test; dữ liệu thừa tạo phụ thuộc ẩn và khó hiểu khi test hỏng.

| Kỹ thuật | Khi phù hợp | Điều phải chú ý |
|---|---|---|
| Unique ID per test (`UUID`) | Test ghi dữ liệu, chạy song song | Truy vấn/assertion phải lọc đúng ID của chính test |
| Database/container riêng theo nhóm test | Cần cô lập schema, migration, constraint | Chi phí khởi động và tái sử dụng Spring context |
| Fixture SQL hoặc repository setup | Cần graph dữ liệu nhất quán | Giữ fixture độc lập, rõ constraint và thứ tự insert |
| Cleanup có kiểm soát | Dùng lại database giữa nhiều test | Tránh `TRUNCATE` toàn cục khi các test đang chạy song song |
| Transaction rollback từ test | Repository/service call **cùng transaction test** | Không giả định rollback được request HTTP chạy ở thread/transaction khác |

Trong Spring TestContext, `@Transactional` trên phương thức test thường tạo **test-managed transaction** và tự rollback sau test. Điều này hữu ích với nhiều test repository. Nhưng với `@SpringBootTest(webEnvironment = RANDOM_PORT)`, HTTP request đi qua server ở thread khác; transaction phía server thường commit độc lập, nên rollback của thread test **không dọn được dữ liệu đã commit**. Cần dữ liệu riêng hoặc cleanup có cơ chế phù hợp.

**Cô lập không chỉ là database:** topic Kafka, consumer group, message key, cổng HTTP mock, cache, Redis namespace và tài nguyên môi trường cũng có thể rò trạng thái. Chọn định danh riêng theo test/suite hoặc quản lý vòng đời tài nguyên rõ ràng.

### Spring context và container lifecycle

Spring TestContext có thể cache application context giữa các lớp test; container `static @Container` của JUnit thường dừng khi lớp test kết thúc. Nếu một context cached vẫn giữ URL/connection tới container đã dừng và được tái sử dụng bởi lớp khác, test kế tiếp có thể hỏng khó đoán. Hãy chọn chiến lược vòng đời nhất quán: container riêng cho context/suite, hoặc cho phép context đóng khi vòng đời container kết thúc. Tránh dùng tùy tiện `@DirtiesContext` cho mọi test vì chi phí khởi tạo cao.

## 7. Những dấu hiệu test tích hợp không đáng tin cậy

| Dấu hiệu | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Chạy local được, CI hỏng ngẫu nhiên | Race condition, timing, shared state | Chờ theo điều kiện có timeout; cô lập ID/tài nguyên; ghi log hữu ích |
| H2 xanh nhưng PostgreSQL production lỗi | Khác SQL dialect, JSONB, khóa và constraint | Dùng cùng loại database bằng Testcontainers cho ranh giới persistence quan trọng |
| HTTP trả `201` nhưng không có dữ liệu đúng | Chỉ assert status, bỏ qua side effect | Kiểm tra database hoặc effect có thể quan sát qua contract |
| “Kafka test” chỉ verify mock `send()` | Không đi qua broker/serializer | Dùng broker thật khi mục tiêu là giao tiếp Kafka |
| Test trùng đơn hoặc thông báo lặp | Retry không idempotent, dữ liệu test trùng | Dùng event ID, constraint, kiểm thử gửi lại message |
| Test đọc record từ bài khác | Dùng chung dữ liệu/topic, thiếu correlation | Fixture riêng; lọc `orderId`/`eventId`, consumer group riêng khi cần |
| Test rất chậm | Khởi động lại mọi context/container | Tái sử dụng tài nguyên theo phạm vi an toàn, phân lớp test theo ranh giới |

### Giữ ổn định trong CI

Testcontainers cần môi trường có container runtime tương thích và đủ tài nguyên. Ghim image version có chủ đích; cấu hình health/readiness phù hợp; đảm bảo migration được chạy trước assertion. Khi lỗi, lưu đủ log ứng dụng, PostgreSQL/broker và thông tin correlation ID để chẩn đoán. Không dựa vào cổng cố định, thứ tự chạy test, clock hệ thống hoặc kết nối Internet không kiểm soát.

Chạy một bộ integration test tại pull request cho các ranh giới quan trọng và có thể tách bài xuyên nhiều dịch vụ nặng hơn vào pipeline riêng. Phân tách theo **chi phí và giá trị xác minh**, không đơn thuần theo annotation.

## 8. Bài tập thiết kế ranh giới

**Bối cảnh:** API nhận yêu cầu đặt hàng, gọi một module kiểm kho trong cùng JVM, lưu PostgreSQL, ghi outbox, phát Kafka và tiêu thụ ở hệ thống giao hàng.

**Nhiệm vụ A — Vẽ bản đồ tích hợp:** đánh dấu các thành phần/module/hệ thống và năm ranh giới quan trọng nhất. Với mỗi ranh giới, ghi hợp đồng và một lỗi tích hợp mà unit test thuần mock có thể bỏ sót.

**Nhiệm vụ B — Chọn ba test có giá trị cao:**

1. Test repository dùng PostgreSQL Testcontainers: verify constraint không cho trùng mã đơn nghiệp vụ.
2. Test HTTP → service → PostgreSQL: verify cả row đơn và outbox sau `201`; thêm failure path để verify rollback.
3. Test publisher → Kafka → consumer: verify payload, side effect và idempotency khi phát lại `eventId`.

Với từng test, ghi rõ **phần thật**, **phần được stub/mock**, **bằng chứng PASS**, **dữ liệu tạo trước** và **cách cô lập**. Giải thích vì sao HTTP provider giả lập ở test số 3 có thể chấp nhận được nếu mục tiêu đang xét là Kafka, và cần bài test nào để kiểm tra HTTP adapter riêng.

**Nhiệm vụ C — Chẩn đoán:** một test gắn `@Transactional` gọi `POST /orders` bằng `TestRestTemplate`. Sau test, row vẫn còn trong database. Hãy giải thích thread/transaction boundary liên quan và đề xuất cách cô lập dữ liệu đúng cho CI.

## 9. Danh sách kiểm tra trước khi coi một integration test là đạt

- [ ] Đã chỉ rõ ranh giới và hợp đồng cần kiểm chứng.
- [ ] Đã nêu rõ dependency nào thật, dependency nào được stub/mock và giới hạn bằng chứng.
- [ ] Đã kiểm tra **kết quả có thể quan sát**, không chỉ số lần gọi phương thức.
- [ ] Có ít nhất một kịch bản sai/lỗi cho ranh giới có rủi ro cao.
- [ ] Nếu có transaction: xác định điểm commit, rollback và thread của request.
- [ ] Nếu bất đồng bộ: chờ có giới hạn, correlation ID, retry và idempotency phù hợp.
- [ ] Fixture và tài nguyên độc lập đủ để chạy lại hoặc chạy song song.
- [ ] Test chạy được trong môi trường CI với image, schema, cấu hình và log được kiểm soát.

**Ghi nhớ:** giá trị của integration test nằm ở việc tạo bằng chứng rằng **một hợp đồng qua ranh giới cụ thể hoạt động đúng trong điều kiện gần thực tế**. Khi phạm vi được mô tả chính xác, kết quả test cho biết điều gì đã được xác minh và còn cần test ở đâu.
