# Smoke test cho kết nối và integration test cho hành vi

## 1. Vì sao phải tách kiểm tra kết nối khỏi kiểm tra hành vi?

Trong một hệ thống Spring Boot có API, service, PostgreSQL, Kafka và dịch vụ HTTP bên ngoài, việc ứng dụng khởi động thành công **chưa chứng minh** một nghiệp vụ chạy đúng. Chẳng hạn, ứng dụng có thể kết nối được PostgreSQL nhưng ghi thiếu bản ghi outbox; cũng có thể kết nối được Kafka nhưng publish sai topic hoặc consumer đọc sai schema.

Chiến lược kiểm thử tích hợp hiệu quả tách hai câu hỏi:

- **Smoke test cho kết nối:** “Thành phần và đường kết nối cần thiết có sẵn, có thể được ứng dụng sử dụng ở mức tối thiểu hay không?”
- **Integration test cho hành vi:** “Khi các thành phần thực sự phối hợp, dữ liệu, giao dịch, sự kiện và tác dụng phụ có đúng với hợp đồng nghiệp vụ hay không?”

Hai nhóm bổ sung cho nhau. Smoke test giúp phát hiện nhanh lỗi cấu hình và hạ tầng; integration test hành vi phát hiện lỗi ở *sự phối hợp* mà kiểm tra kết nối không thể thấy. Bài học thuộc chương **Chiến lược tích hợp** của mô-đun **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**, hướng tới kiểm tra tương tác thực giữa API, service, database, messaging và các phụ thuộc bên ngoài bằng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để chạy ổn định trong CI.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt smoke test, integration test hành vi, unit test và end-to-end test theo **mục tiêu xác minh**, không chỉ theo framework sử dụng.
2. Xây bộ smoke test nhỏ, nhanh, có giới hạn thời gian, phản ánh kết nối thực từ ứng dụng tới dependency.
3. Thiết kế integration test khẳng định **bất biến nghiệp vụ**, commit/rollback, schema, mapping, message và hành vi khi lỗi.
4. Chọn dependency thật, container hoặc stub phù hợp với ranh giới đang kiểm thử.
5. Phân tầng các bài test trong CI để thất bại có ý nghĩa, dữ liệu độc lập và kết quả ít biến động.

## 2. Định nghĩa và ranh giới

| Tiêu chí | Smoke test cho kết nối | Integration test cho hành vi |
| --- | --- | --- |
| Câu hỏi chính | Đã kết nối và thực hiện thao tác tối thiểu được chưa? | Các thành phần phối hợp có tạo đúng trạng thái và kết quả chưa? |
| Phạm vi thường gặp | Khởi tạo Spring context; datasource query đơn giản; broker metadata; HTTP health/handshake | HTTP → service → DB; giao dịch order + outbox; publisher → Kafka; consumer → HTTP API |
| Dữ liệu | Không cần hoặc chỉ dùng dữ liệu kiểm tra nhỏ, dễ thu hồi | Fixture có ý nghĩa nghiệp vụ, đầu vào hợp lệ và không hợp lệ |
| Assertion | Đường kết nối hoạt động, xác thực thành công, nhận kết quả tối thiểu đúng định dạng | Response, dòng dữ liệu, bản tin, ranh giới transaction, tác dụng phụ và tình huống lỗi |
| Chi phí mong muốn | Rất ngắn, ít thao tác, báo lỗi sớm | Tốn tài nguyên hơn vì đi qua nhiều lớp và có thể cần chờ sự kiện bất đồng bộ |
| Lỗi bắt được | Sai URL, DNS, port, chứng chỉ, credential, thiếu broker, kết nối DB không thành công | SQL/mapping sai, ghi không nguyên tử, sự kiện sai payload, xử lý trùng, retry hoặc rollback sai |
| Điều **không** chứng minh được | Hành vi nghiệp vụ chạy đúng | Hệ thống production luôn sẵn sàng hay mọi dịch vụ ngoài vận hành ổn định |

**Điểm phân biệt là điều được chứng minh, không phải nhãn test.** Một phép thử dùng PostgreSQL Testcontainers với `SELECT 1` là smoke test; cũng PostgreSQL đó nhưng kiểm chứng `POST /orders` sinh đúng đơn hàng và sự kiện outbox là integration test hành vi. Một API trả `200 OK` từ `/actuator/health` có thể là smoke check nếu health indicator thật sự kiểm tra dependency liên quan; nó không thay cho việc kiểm chứng nghiệp vụ.

### So với unit test và end-to-end test

- **Unit test** cô lập một đơn vị logic: ví dụ tính tổng tiền, dùng stub/mocks cho database. Nó trả lời câu hỏi về thuật toán hoặc quy tắc nội bộ.
- **Smoke test tích hợp** chọn một đường kết nối nhỏ để kiểm tra cấu hình/hạ tầng: ví dụ Spring `JdbcTemplate` thực thi câu SQL đơn giản qua datasource thật.
- **Integration test hành vi** kiểm chứng hợp đồng khi từ hai thành phần trở lên thực sự tương tác: ví dụ request HTTP tạo dữ liệu, transaction commit và outbox tương ứng.
- **End-to-end test** đi qua một hành trình người dùng gần với môi trường triển khai thực tế, có thể gồm UI và nhiều dịch vụ. Phạm vi rộng làm việc xác định nguyên nhân khi lỗi khó hơn.

Smoke test có thể chạy sau deploy để kiểm tra readiness của môi trường; smoke test trong CI thường dùng dependency dành riêng cho test hoặc container cục bộ. Không nên để CI thường xuyên ghi dữ liệu vào dịch vụ production.

## 3. Ví dụ xuyên suốt: đặt hàng và thông báo

Giả sử hệ thống nhận `POST /orders` với `customerId`, `items` và header `Idempotency-Key`. Service lấy giá sản phẩm từ PostgreSQL, tính tiền, ghi `orders` và `outbox_events` trong cùng transaction. Sau commit, publisher phát `OrderCreated` lên Kafka; consumer nhận message và gọi Email API.

```mermaid
flowchart LR
    Client["HTTP Client"] --> API["Order API"]
    API --> S["OrderService"]
    S --> DB[("PostgreSQL: products, orders")]
    S --> OB[("PostgreSQL: outbox_events")]
    OB --> P["Outbox Publisher"]
    P --> K[("Kafka: order-created")]
    K --> N["Notification Consumer"]
    N --> E["Email API / HTTP Stub"]
```

Có thể kiểm tra hệ thống này ở hai độ sâu:

| Ranh giới | Smoke test kết nối | Integration test hành vi |
| --- | --- | --- |
| Spring context → PostgreSQL | Ứng dụng tạo được datasource; `SELECT 1` trả `1` | API tạo đơn; đọc giá chuẩn; đúng tổng tiền; commit `orders` và `outbox_events` |
| Application → Kafka | Kafka client xác thực, lấy metadata broker/topic hoặc thực hiện round trip tối thiểu trên topic test | Publisher gửi `OrderCreated` đúng schema/key/topic; consumer đọc và xử lý nội dung |
| Consumer → Email API | HTTP client kết nối được tới endpoint kiểm tra phù hợp, với TLS/credential trong môi trường test | Consumer gửi đúng endpoint, header, body; xử lý `202`, `429`, `5xx` và timeout theo hợp đồng |
| HTTP Client → Order API | Endpoint chính của ứng dụng phản hồi được hoặc readiness đủ điều kiện | HTTP status, response body, dữ liệu DB và outbox cùng phản ánh một lệnh tạo đơn |
| Transaction DB | Ứng dụng có quyền truy cập/ghi thử trong schema test nếu cần | Ghi outbox thất bại thì toàn bộ giao dịch tạo đơn rollback |

**Vì sao phải có cả hai?** `SELECT 1` vẫn trả về thành công nếu bảng `orders` thiếu constraint cần thiết. Kafka metadata vẫn đọc được nếu publisher serialize sai JSON. Email health endpoint vẫn trả `200` nếu consumer bỏ quên `Idempotency-Key`. Các lỗi này chỉ bị lộ khi kiểm tra hành vi thật.

## 4. Thiết kế smoke test có tín hiệu rõ ràng

### 4.1. Chọn phép thử nhỏ nhất có ý nghĩa

Một smoke test tốt phải đi qua **đúng đường kết nối mà ứng dụng sử dụng**, không chỉ chứng minh container đang chạy. Ví dụ:

- **PostgreSQL:** dùng `DataSource` hoặc `JdbcTemplate` được Spring cấu hình để chạy `SELECT 1`; có thể kiểm tra thêm migration/schema ở một bài riêng nếu đó là điều kiện readiness.
- **Kafka:** dùng cấu hình producer/admin client thật của ứng dụng để lấy metadata; nếu cần kiểm chứng quyền publish/consume, gửi message sentinel trong topic riêng và dọn/để hết hạn theo chính sách, tránh ghi vào topic nghiệp vụ.
- **HTTP outbound:** dùng cấu hình HTTP client thật để gọi endpoint health/handshake được hợp đồng công bố trên stub hoặc môi trường thử nghiệm. Kiểm tra TLS, authentication và timeout trong môi trường tương ứng.
- **Spring ApplicationContext:** kiểm tra application context khởi tạo đủ bean thiết yếu; **chỉ chạy `@SpringBootTest` mà không gọi dependency chưa chắc đã chứng minh kết nối**, vì client có thể khởi tạo kết nối muộn.

Không biến smoke test thành một kịch bản nghiệp vụ dài. Smoke nên có ít fixture, không gây tác dụng phụ lâu dài và cho phép kết luận nhanh thành phần nào gặp sự cố.

### 4.2. Đặt assertion và giới hạn thời gian đúng trọng tâm

Ví dụ về smoke test tốt cho database:

- Kết nối qua cấu hình datasource thực tế trong Spring TestContext.
- Chạy một truy vấn ngắn có khả năng phát hiện lỗi credential, host, port hoặc kết nối.
- Assert giá trị trả về thay vì chỉ assert “không có exception”.
- Nếu có timeout, phải có thời hạn hữu hạn, thông điệp lỗi nêu rõ dependency.

Nếu thử HTTP ngoài, chỉ coi `2xx` là đạt khi phù hợp hợp đồng của endpoint. `401 Unauthorized` ở endpoint cần authentication là **thất bại cấu hình**, dù server thực sự trả lời được. Tương tự, `200 OK` từ một load balancer không chứng minh ứng dụng phía sau xử lý được nghiệp vụ.

### 4.3. Điều gì không nên nằm trong smoke?

Không cần tạo đơn, publish message thật, chờ consumer xử lý rồi gửi email chỉ để biết PostgreSQL đang kết nối. Nếu định nghĩa smoke là một luồng nghiệp vụ tối giản, hãy ghi rõ tên là *business smoke* và chấp nhận chi phí lớn hơn; đừng nhầm nó với kiểm tra kết nối thuần túy.

Smoke test cũng không nên trở thành phép đo hiệu năng, quét toàn bộ schema, truy vấn bảng dữ liệu lớn hoặc cơ chế giám sát hệ thống thay thế cho monitoring. Khi smoke thất bại, cần đọc được nguyên nhân ở lớp hạ tầng/cấu hình mà nó kiểm tra.

## 5. Thiết kế integration test khẳng định hành vi

### 5.1. Bắt đầu bằng bất biến nghiệp vụ

Với nghiệp vụ tạo đơn, các điều kiện quan trọng gồm:

1. Đơn hàng hợp lệ được lưu với tổng tiền tính từ giá chuẩn trong database, không phụ thuộc giá tự khai từ client.
2. `orders` và `outbox_events` được commit cùng nhau; một phần không tồn tại bền vững khi phần còn lại rollback.
3. Cùng một `Idempotency-Key` trong đúng phạm vi định danh không tạo hai đơn khi request bị gửi lại, nếu đó là hợp đồng API.
4. Kafka message `OrderCreated` chứa đúng `orderId`, `eventId` và schema cần thiết.
5. Khi email API lỗi tạm thời, consumer thực hiện retry hoặc đưa sang hàng đợi lỗi theo chính sách; không tự ý đánh dấu thành công.
6. Khi broker giao lại cùng `eventId`, consumer xử lý trùng theo hợp đồng. Outbox thường có giao nhận **at least once**; không được mặc nhiên suy ra “exactly once” cho email.

Những điều kiện này phải được kiểm tra ở nơi quan sát được: **response HTTP**, **database sau commit**, **message broker**, **HTTP request do stub ghi lại** hoặc **trạng thái xử lý bền vững**.

### 5.2. Chọn đúng dependency thật và stub

Sử dụng thành phần thật tại ranh giới đang nghiên cứu:

| Điều cần chứng minh | Cấu hình test nên chọn | Vì sao |
| --- | --- | --- |
| Entity mapping, SQL, unique constraint, transaction | PostgreSQL thật qua Testcontainers | H2 hoặc mock repository có thể khác PostgreSQL về constraint, JSON, transaction |
| HTTP endpoint → service → repository | `@SpringBootTest` + real DB; `MockMvc` hoặc server port ngẫu nhiên | Kiểm tra binding/validation, wiring và kết quả dữ liệu |
| Publish/consume, serializer, topic, consumer group | Kafka thật qua Testcontainers | Mock `KafkaTemplate` không kiểm chứng đường đi qua broker |
| HTTP client tạo request, retry, timeout | WireMock hoặc HTTP stub tương đương | Quan sát URL/header/body và ép các phản hồi lỗi mà không gửi yêu cầu ra Internet |
| Thuần tính toán số tiền | Unit test không cần container | Logic nội bộ nên được kiểm tra nhanh và dễ định vị |

Nếu mục tiêu là kiểm chứng đường truyền HTTP thật (port, HTTP stack, serialization ở transport), chạy server tại `RANDOM_PORT` và dùng HTTP client. `MockMvc` đi qua tầng MVC nhưng không mở socket HTTP, vì thế nên mô tả chính xác phạm vi khi đặt tên test.

### 5.3. Thiết kế test cho cả đường thành công và đường lỗi

| Kịch bản | Điều cần thiết lập | Assertion hành vi |
| --- | --- | --- |
| Tạo đơn hợp lệ | Sản phẩm có giá và tồn kho hợp lệ | `201`; đúng một order và outbox; amount chính xác |
| SKU không tồn tại | Database không có SKU | Lỗi nghiệp vụ/HTTP 4xx theo hợp đồng; không ghi order/outbox |
| Outbox ghi lỗi | Gây lỗi có kiểm soát trong cùng transaction | Order và outbox đều không commit |
| Gửi trùng request | Cùng idempotency key và payload theo hợp đồng | Không tạo thêm order mới; trả kết quả nhất quán |
| Kafka tạm ngắt | Publisher không nhận ACK theo thời hạn | Sự kiện còn khả năng retry; không mất outbox |
| Broker giao trùng | Publish hai message có cùng `eventId` | Không tạo tác dụng phụ trùng ngoài mức hợp đồng cho phép |
| Email API trả `429`/`503` | HTTP stub lập trình đáp lỗi | Có retry/backoff hoặc DLQ theo hợp đồng; không ghi trạng thái success sai |
| Email API trả `202` | HTTP stub tiếp nhận request | Consumer ghi nhận “API đã nhận yêu cầu” theo hợp đồng, không khẳng định email đã đến hộp thư |

Trong luồng bất đồng bộ, một kết quả HTTP 201 chỉ chứng minh phần đồng bộ đã thành công theo hợp đồng. Không được assert email đã gửi ngay khi request trả về nếu publisher/consumer chạy độc lập.

## 6. Thực hành JUnit, Spring TestContext và Testcontainers

### 6.1. Cấu hình môi trường dùng chung cho hai loại test

Mã dưới đây minh họa **cùng một PostgreSQLContainer** phục vụ hai mức assertion: một smoke test kiểm tra kết nối và một integration test kiểm tra nghiệp vụ. Giả sử ứng dụng Spring Boot dùng PostgreSQL, có API `POST /orders` và migration tạo các bảng:

- `products(sku, price, stock)`
- `orders(id, request_key, total_amount, ...)`
- `outbox_events(id, order_id, event_type, payload, ...)`

Trong ví dụ, `POST /orders` nhận JSON với `customerId` và `items[]`, header `Idempotency-Key`, trả `201 Created` sau khi commit; sự kiện `OrderCreated` chứa SKU và order ID. Đây là **hợp đồng minh họa**; phải đổi SQL, tên field, cơ chế idempotency và cấu hình theo dự án thực tế.

Bộ test cần các dependency tương thích: JUnit Jupiter, Spring Boot Test, Spring JDBC, Testcontainers PostgreSQL/JUnit Jupiter và PostgreSQL JDBC driver. Migration chạy khi ứng dụng test khởi tạo context; Docker/container runtime phải khả dụng trên máy chạy CI.

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.math.BigDecimal;
import java.util.List;
import java.util.Map;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
    properties = "app.outbox.publisher.enabled=false"
)
class OrderIntegrationIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired
    JdbcTemplate jdbc;

    @Autowired
    TestRestTemplate http;

    @Test
    void smoke_canReachPostgresqlThroughApplicationDatasource() {
        Integer result = jdbc.queryForObject("SELECT 1", Integer.class);

        assertThat(result).isEqualTo(1);
    }

    @Test
    void integration_createsOrderAndOutboxWithCorrectAmount() {
        String requestKey = "it-" + UUID.randomUUID();
        String sku = "SKU-" + UUID.randomUUID().toString().substring(0, 8);

        // Fixture duy nhất cho test này, trong database container cô lập.
        jdbc.update(
            "INSERT INTO products(sku, price, stock) VALUES (?, ?, ?)",
            sku, new BigDecimal("149000.00"), 5
        );

        HttpHeaders headers = new HttpHeaders();
        headers.set("Idempotency-Key", requestKey);

        Map<String, Object> request = Map.of(
            "customerId", "C-001",
            "items", List.of(Map.of("sku", sku, "quantity", 2))
        );

        var response = http.exchange(
            "/orders",
            HttpMethod.POST,
            new HttpEntity<>(request, headers),
            String.class
        );

        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.CREATED);

        Long orderCount = jdbc.queryForObject(
            "SELECT COUNT(*) FROM orders WHERE request_key = ?",
            Long.class, requestKey
        );
        BigDecimal amount = jdbc.queryForObject(
            "SELECT total_amount FROM orders WHERE request_key = ?",
            BigDecimal.class, requestKey
        );
        Long outboxCount = jdbc.queryForObject(
            """
            SELECT COUNT(*)
            FROM outbox_events e
            JOIN orders o ON o.id = e.order_id
            WHERE o.request_key = ? AND e.event_type = 'OrderCreated'
            """,
            Long.class, requestKey
        );

        assertThat(orderCount).isEqualTo(1L);
        assertThat(amount).isEqualByComparingTo("298000.00");
        assertThat(outboxCount).isEqualTo(1L);
    }
}
```

**Đọc kết quả của hai test khác nhau:** `smoke_canReachPostgresqlThroughApplicationDatasource` chứng minh Spring đã truy vấn được PostgreSQL thật. `integration_createsOrderAndOutboxWithCorrectAmount` đi qua HTTP endpoint, service, mapping và giao dịch; khẳng định kết quả bền vững thay vì chỉ kiểm tra method call.

**Giới hạn cần nắm rõ:**

- `app.outbox.publisher.enabled=false` chỉ là ví dụ về *test switch* nếu ứng dụng có hỗ trợ. Mục đích là tạm dừng publisher để kiểm tra riêng transaction và outbox. Nếu publisher còn hoạt động và xóa outbox sau publish, assertion đếm outbox có thể bị race; lúc đó điều chỉnh phạm vi hoặc kiểm tra trạng thái bản tin ở một test khác.
- Test trên kiểm chứng **đường thành công**, chưa chứng minh rollback khi outbox lỗi, idempotency hay Kafka. Những trường hợp đó cần các test riêng.
- Vì request chạy trong server thread của `RANDOM_PORT`, `@Transactional` đặt trên test method **không rollback** transaction HTTP của ứng dụng. Fixture phải cô lập và dọn dữ liệu rõ ràng; ở đây container và request key/SKU riêng giúp giảm va chạm, container được bỏ sau lớp test.
- Dữ liệu mẫu, schema và HTTP contract chỉ phục vụ giải thích. Không nên copy nguyên mã vào dự án khi chưa đối chiếu migration và cấu hình startup.

### 6.2. Phép kiểm tra hành vi khi có Kafka và HTTP ngoài

Đối với luồng publish và consume, dùng Kafka Testcontainers + HTTP stub trong bộ test riêng. Điều cần xác minh, theo thứ tự:

1. **Producer test:** ghi outbox thật, chạy publisher, nhận Kafka record thuộc đúng topic; assert `eventId`, `orderId`, message key và payload. Smoke metadata Kafka không thể thay thế bước này.
2. **Consumer test:** gửi record hợp lệ qua Kafka thật, kiểm tra HTTP stub nhận đúng `POST /emails`, header idempotency và JSON body. Chủ động cấu hình stub trả `202`, `429`, `503`, timeout.
3. **Recovery test:** sau lỗi broker, outbox còn dữ liệu để retry; phát lại cùng `eventId` và quan sát hành vi trùng theo hợp đồng. Với Email API ngoài, cần idempotency ở nhà cung cấp hoặc giải pháp tương đương để hạn chế tác dụng phụ trùng.

Đoạn pseudocode JUnit sau mô tả **kiểu assertion**, trong đó `emailStub` do fixture WireMock/HTTP stub cung cấp:

```java
// Consumer đã nhận Kafka record; test chờ HTTP stub có request
// tương ứng với eventId được gửi, không dùng Thread.sleep cố định.
await().atMost(Duration.ofSeconds(15)).untilAsserted(() -> {
    var requests = emailStub.findRequests("/emails", expectedEventId);

    assertThat(requests).hasSize(1);
    assertThat(requests.get(0).header("Idempotency-Key"))
            .isEqualTo(expectedEventId);
    assertThat(requests.get(0).body())
            .contains(expectedOrderId);
});
```

Ở đây `await()` minh họa Awaitility còn `emailStub.findRequests(...)` là phương thức giả định của fixture; không phải API có sẵn của WireMock. Bài test thực tế phải thay bằng phép verify HTTP stub thích hợp. Chờ theo **điều kiện có timeout**, tránh `Thread.sleep` vì lịch xử lý Kafka/consumer trong CI không cố định.

## 7. Chiến lược chạy trong CI

Một chiến lược rõ ràng phân loại thời điểm chạy theo **chi phí và nguyên nhân thất bại**:

```mermaid
flowchart TD
    A["Commit / Pull Request"] --> B["Unit tests"]
    B --> C["Smoke: AppContext + kết nối container"]
    C --> D["Integration: HTTP - Service - PostgreSQL"]
    D --> E["Integration: Kafka + HTTP stub"]
    E --> F["Build artifact / đủ điều kiện merge"]
    F --> G["Deploy staging"]
    G --> H["Smoke môi trường staging"]
    H --> I["Integration / E2E trọng yếu theo lịch hoặc release"]
```

| Nơi chạy | Kiểm tra ưu tiên | Mục tiêu |
| --- | --- | --- |
| Local developer | Unit + smoke cục bộ + test hành vi liên quan thay đổi | Phản hồi sớm, dễ tái hiện lỗi |
| Mỗi Pull Request | Unit, smoke container, integration test trọng yếu với DB/Kafka/stub | Bắt lỗi cấu hình và hợp đồng tích hợp trước merge |
| Sau merge hoặc theo lịch | Bộ integration rộng hơn, retry/replay, dữ liệu biên | Bắt hồi quy ở ranh giới phức tạp |
| Sau deploy staging | Smoke kết nối với dependency staging, có giới hạn tác dụng phụ | Kiểm tra cấu hình/deployment sau thay đổi môi trường |
| Trước release khi cần | Hành trình nghiệp vụ quan trọng xuyên dịch vụ | Tăng độ tin cậy ở mức hệ thống |

Không phải dự án nào cũng cần đủ năm bước. Quyết định dựa trên mức độ rủi ro và thời gian CI chấp nhận được. Với module có nhắn tin bất đồng bộ, nên có một số test hành vi Kafka chạy tự động trên PR vì các lỗi serialization, consumer group hoặc retry không xuất hiện trong DB smoke test.

### Kết quả fail cần cho biết phải kiểm tra chỗ nào

| Triệu chứng | Giả thuyết ưu tiên | Bước chẩn đoán |
| --- | --- | --- |
| Smoke PostgreSQL fail | Sai datasource URL, credential, driver, DB chưa sẵn sàng | Kiểm tra Testcontainers startup, application property và lỗi kết nối |
| Smoke pass nhưng tạo đơn fail | SQL/migration, validation, business rule, constraint, transaction | Xem HTTP response, SQL exception, DB rows sau thao tác |
| Smoke Kafka pass nhưng producer test fail | Topic, ACL publish, serializer, key hoặc schema | Quan sát record thực trên topic test và lỗi producer |
| Producer pass nhưng consumer test fail | Deserialize, subscription/offset, logic consumer, HTTP client | Kiểm tra consumer log, record, HTTP stub requests |
| Chỉ fail ngẫu nhiên trên CI | Fixture chung, race, wait cố định, xung đột consumer group, timeout quá sát | Chạy lại trong môi trường cô lập, kiểm tra correlation ID và thời điểm commit |

Đây là cách dùng test theo tầng để định vị lỗi. **Smoke pass không cho phép bỏ qua integration test**, và smoke fail không nhất thiết chứng minh nghiệp vụ sai; nó cho thấy ranh giới kết nối cần thiết chưa có điều kiện để kiểm tra tiếp.

## 8. Giữ bộ test ổn định và có khả năng tái hiện

### Fixture và cô lập dữ liệu

- Tạo fixture nhỏ, có ý nghĩa và dùng **ID/request key duy nhất** cho mỗi test. Khi test chạy song song, không dùng `TRUNCATE` chung trong một database chia sẻ giữa các test đang chạy.
- Dùng PostgreSQL Testcontainers với migration thực của ứng dụng để kiểm tra gần đúng dialect, constraint và mapping; chốt version image và giữ cấu hình CI nhất quán.
- Với Kafka, định danh mỗi message bằng `eventId`/`correlationId`; kiểm soát topic, consumer group, offset và dữ liệu còn sót. Test chỉ đọc record của chính mình.
- Dùng HTTP stub thay cho dịch vụ email thật; thiết kế phản hồi thành công, timeout và lỗi có kiểm soát. Không phụ thuộc mạng Internet bên ngoài hoặc tài khoản production để chạy PR.
- Với thao tác bất đồng bộ, chờ condition bằng polling có deadline; đừng assert quá sớm ngay sau HTTP 201 và đừng dùng sleep cố định.

### Transaction và tác dụng phụ

Một lần gọi `repository.save()` không đồng nghĩa dữ liệu đã commit. Test cần quan sát database sau thao tác và đưa vào ma trận tình huống rollback có kiểm soát. Nếu một transaction ghi `orders` thành công nhưng ghi `outbox_events` lỗi, không được để lại đơn hàng mồ côi. Test connection chỉ khẳng định database trả lời, không bao giờ khẳng định tính nguyên tử này.

Tương tự, Kafka ACK cho publisher biết broker đã nhận bản tin theo mức xác nhận cấu hình; nó **không xác nhận consumer đã hoàn thành gửi email**. HTTP `202 Accepted` từ dịch vụ email có thể chỉ cho biết yêu cầu được tiếp nhận; không chứng minh email đã được chuyển tới người nhận. Assertion phải dùng ngôn ngữ đúng với điều mà hệ thống thực sự quan sát được.

### Timeout, readiness và retry

- Chờ container sẵn sàng theo chiến lược Testcontainers, hạn chế thao tác phụ thuộc thời gian startup ngoài ý muốn.
- Đặt timeout hữu hạn cho JDBC, Kafka, HTTP client và assertion bất đồng bộ; thông số nên phù hợp môi trường CI và hợp đồng hệ thống.
- Retry chỉ áp dụng cho lỗi tạm thời và phải có backoff/giới hạn. Test cần chứng minh hệ thống dừng hoặc chuyển DLQ khi vượt giới hạn, không retry vô hạn.
- Tránh dùng retry của chính test runner để che lỗi sản phẩm; khi một test flaky, điều tra dữ liệu, timing, trạng thái consumer và fixture.
- Với health/readiness endpoint, phân biệt **liveness** (tiến trình sống) và **readiness** (đủ điều kiện nhận traffic). Không đánh đồng HTTP 200 từ liveness với tất cả dependency đã sẵn sàng.

## 9. Bài tập áp dụng

Bạn có một Spring Boot service xử lý `POST /payments`, lưu `payments` vào PostgreSQL và phát `PaymentCaptured` lên Kafka. Consumer gọi HTTP Ledger API để ghi sổ.

**Yêu cầu:** viết tối thiểu hai smoke checks và ba integration test hành vi.

Một lời giải tham khảo:

| Loại | Tên test gợi ý | Assertion chính |
| --- | --- | --- |
| Smoke | `databaseAccessibleFromSpringDatasource` | `JdbcTemplate` trả kết quả từ truy vấn đơn giản |
| Smoke | `kafkaMetadataAccessibleFromConfiguredClient` | Kafka client lấy metadata hợp lệ từ broker test |
| Integration | `capturePaymentPersistsPaymentAndOutbox` | API phản hồi đúng; payment/outbox commit cùng nhau |
| Integration | `outboxPublishProducesPaymentCapturedEvent` | Topic/key/schema và `paymentId` đúng trên Kafka thật |
| Integration | `ledgerFailureRetainsRetryableState` | HTTP stub trả lỗi; consumer không ghi thành công sai và vẫn có đường retry/DLQ |

Mở rộng: thêm một test gây lỗi ghi outbox để kiểm tra rollback và một test phát lại `eventId` để kiểm tra chính sách idempotency của consumer. Giải thích mỗi test dùng dependency thật hoặc stub nào và vì sao.

## 10. Checklist trước khi chấp nhận chiến lược test

1. Smoke checks có thật sự đi qua đường kết nối được ứng dụng dùng, với assertion có ý nghĩa và timeout hữu hạn?
2. Mỗi smoke test có một mục tiêu nhỏ, ít tác dụng phụ và thông báo lỗi chỉ rõ dependency?
3. Các hành vi quan trọng có assertion trên DB sau commit, broker record hoặc HTTP stub thay vì chỉ assert mock invocation?
4. Test có bao phủ rollback, retry, message duplicate và phản hồi lỗi của dependency quan trọng?
5. Fixture, request key, topic/consumer group và cleanup có đủ cô lập khi CI chạy lặp hoặc song song?
6. Phạm vi dùng `MockMvc`, `RANDOM_PORT`, Testcontainers và HTTP stub có được mô tả đúng?
7. CI có thể chạy không cần kết nối tới production hoặc thực hiện tác dụng phụ ngoài ý muốn?
8. Khi test fail, tên test và assertion có giúp xác định lớp kết nối hay hành vi nghiệp vụ bị lỗi?

**Nguyên tắc cốt lõi:** smoke test chứng minh *có thể đi qua một kết nối cần thiết*; integration test hành vi chứng minh *các thành phần phối hợp để tạo ra kết quả đúng*. Khi chọn đúng phạm vi, dùng dependency thật tại ranh giới cần kiểm chứng và cô lập fixture trong CI, hai loại test tạo ra tín hiệu nhanh và đáng tin cậy cho chất lượng tích hợp.
