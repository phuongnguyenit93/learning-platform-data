# Chọn điểm bắt đầu và điểm quan sát kết quả trong kiểm thử tích hợp

## 1. Mục tiêu học tập

Trong kiểm thử tích hợp (*integration testing*), một ca kiểm thử có giá trị khi nó kích hoạt được **tương tác thật giữa những thành phần cần kiểm chứng** và quan sát được **kết quả mà tương tác đó phải tạo ra**. Với ứng dụng Java/Spring, các thành phần thường là API, service, database, message broker, cache và HTTP client kết nối hệ thống bên ngoài.

Sau bài học này, bạn có thể:

- Xác định **điểm bắt đầu** (*entry point/stimulus*) phù hợp với mục tiêu kiểm thử.
- Chọn **điểm quan sát kết quả** (*observation point*) đủ đáng tin cậy để phát hiện lỗi tích hợp.
- Xác định ranh giới hệ thống và những phụ thuộc nào phải chạy thật, phụ thuộc nào có thể được thay thế có kiểm soát.
- Thiết kế các khẳng định (*assertion*) cho luồng đồng bộ, bất đồng bộ và giao dịch.
- Viết ca kiểm thử dùng JUnit, Spring TestContext, Testcontainers và fixture có tính cô lập, ổn định khi chạy trong CI.

## 2. Hai câu hỏi quyết định giá trị của một integration test

Giả sử chức năng tạo đơn hàng nhận một HTTP request, thực hiện kiểm tra nghiệp vụ, ghi PostgreSQL và tạo bản ghi *outbox* để gửi sự kiện về sau:

~~~mermaid
flowchart LR
    A[HTTP POST /orders] --> B[Controller]
    B --> C[Order service]
    C --> D[(PostgreSQL: orders)]
    C --> E[(PostgreSQL: outbox)]
    E -. Worker công bố .-> F[Message broker]
~~~

Một bài kiểm thử phải trả lời hai câu hỏi trước khi viết code:

1. **Bắt đầu ở đâu?** Gửi HTTP request qua controller, gọi trực tiếp service, phát một message hay kích hoạt một tác vụ nền?
2. **Nhìn vào đâu để biết hệ thống đúng?** HTTP response, trạng thái dữ liệu đã commit, message đã được phát, lời gọi HTTP ra ngoài hay kết quả truy vấn ở API khác?

Lựa chọn hai điểm này quyết định những lỗi mà bài kiểm thử có thể phát hiện. Nếu gọi thẳng `OrderService.placeOrder()`, bài kiểm thử không bao phủ việc định tuyến URL, JSON binding hoặc HTTP validation. Nếu chỉ kiểm tra HTTP `201 Created`, bài kiểm thử có thể bỏ sót lỗi ghi database hoặc không tạo outbox record. Nếu chỉ kiểm tra việc gọi một mock, bài kiểm thử chưa chứng minh được tương tác thật tại điểm được mock.

**Nguyên tắc cốt lõi:** chọn điểm bắt đầu sao cho luồng cần kiểm tra thực sự được đi qua; chọn điểm quan sát sao cho kết quả kiểm tra phản ánh đúng hợp đồng và rủi ro của luồng đó.

## 3. Hiểu đúng điểm bắt đầu, điểm quan sát và ranh giới kiểm thử

### 3.1. Điểm bắt đầu (entry point)

Điểm bắt đầu là giao diện hoặc sự kiện mà bài kiểm thử dùng để **kích hoạt hành vi** của hệ thống đang kiểm tra (*system under test*, SUT).

| Điểm bắt đầu | Tác động được kích hoạt | Phù hợp khi cần kiểm tra |
| --- | --- | --- |
| HTTP endpoint qua `MockMvc` | DispatcherServlet, filter được cấu hình, controller, service và những bean liên quan | JSON binding, validation, controller–service–database |
| HTTP thật qua random port | Socket HTTP, HTTP server, filter, controller và downstream | Cấu hình mạng/HTTP thực, serialization, security filter |
| Public method của application service | Service và những adapter/repository thật bên dưới | Service–database, transaction, HTTP client mà không cần kiểm tra MVC |
| Phát message vào broker thử nghiệm | Producer/broker/consumer/listener và xử lý phía sau | Routing, serialization, consumer, ack/retry, tác động của sự kiện |
| Kích hoạt job/task bằng giao diện được thiết kế cho kiểm thử | Scheduler/job handler và phụ thuộc thực | Batch processing, job idempotency, dữ liệu và output |
| Gửi yêu cầu tới phụ thuộc bên ngoài mô phỏng | Callback/webhook hoặc inbound protocol | Đầu vào từ đối tác, xác thực và xử lý callback |

Một điểm bắt đầu **không nhất thiết là điểm xa nhất** của ứng dụng. Nếu yêu cầu chỉ kiểm tra mapping JPA và transaction trong service, gọi application service với database thật có thể là phạm vi vừa đủ. Nếu muốn kiểm tra JSON validation, phải bắt đầu từ HTTP hoặc ranh giới cung cấp hành vi tương đương.

### 3.2. Điểm quan sát (observation point)

Điểm quan sát là nơi bài kiểm thử thu thập bằng chứng để quyết định kết quả đúng hay sai. Một số điểm phổ biến:

| Điểm quan sát | Bằng chứng thu được | Giới hạn cần lưu ý |
| --- | --- | --- |
| HTTP status, header, response body | Hợp đồng API gửi cho caller | `200` hoặc `201` không tự chứng minh dữ liệu đã commit |
| Database query bằng repository/JDBC | Dữ liệu tồn tại, khóa/quan hệ và trạng thái nghiệp vụ | Cần truy vấn theo định danh của chính ca test; tránh phụ thuộc cấu trúc nội bộ không liên quan |
| Outbox table | Sự kiện đã được chuẩn bị và ghi cùng transaction | Chưa chứng minh worker đã publish sự kiện lên broker |
| Broker consumer/record được bắt từ topic thử nghiệm | Message thực sự xuất hiện trong broker | Chưa chứng minh consumer phía sau đã áp dụng thành công |
| Trạng thái sau khi message được xử lý | Tác dụng nghiệp vụ của consumer | Cần chờ trạng thái hội tụ, tránh assert ngay sau khi publish |
| HTTP stub server như WireMock | Ứng dụng gửi request đúng method, path, body, header tới phụ thuộc | Stub chỉ chứng minh phía client; không xác nhận hành vi hệ thống đối tác thật |
| Cache, file hoặc object storage thử nghiệm | Tài nguyên/kết quả được tạo hoặc cập nhật | Cần kiểm soát TTL, key, thời gian và namespace |

Không nên coi log hay trace là *oracle* chính nếu yêu cầu không định nghĩa nội dung log/trace là đầu ra. Chúng rất hữu ích để chẩn đoán khi bài test thất bại.

### 3.3. Ranh giới kiểm thử (test boundary)

Ranh giới gồm toàn bộ thành phần mà bài kiểm thử chủ ý chạy cùng nhau. Cần phân biệt:

- **Phụ thuộc cần xác minh**: phải chạy thật hoặc ở dạng đủ tương đương. Ví dụ, muốn chứng minh SQL, migration và transaction hoạt động với PostgreSQL thì dùng PostgreSQL trong Testcontainers.
- **Phụ thuộc nằm ngoài mục tiêu**: có thể thay bằng stub có thể kiểm soát. Ví dụ, nếu đang kiểm tra ứng dụng tạo yêu cầu thanh toán và xử lý HTTP response, WireMock giúp cố định phản hồi từ cổng thanh toán bên ngoài.
- **Đầu ra cần quan sát**: chỉ quan sát những gì thuộc hành vi đã cam kết hoặc trực tiếp phục vụ rủi ro đang kiểm tra.

Không có một ranh giới đúng cho mọi bài test. Cùng tính năng đặt hàng có thể cần nhiều bài test với điểm bắt đầu và điểm quan sát khác nhau.

## 4. Quy trình chọn điểm bắt đầu và điểm quan sát

### Bước 1: Viết một phát biểu hành vi có thể kiểm chứng

Dùng mẫu:

> Khi **[đầu vào/sự kiện]** xảy ra, hệ thống phải **[kết quả nghiệp vụ]**, được thể hiện qua **[bằng chứng quan sát được]**.

Ví dụ: “Khi API nhận yêu cầu tạo đơn hàng hợp lệ, đơn hàng phải được ghi với trạng thái `CREATED` và một sự kiện `OrderCreated` phải được lưu vào outbox trong cùng giao dịch.”

Phát biểu này chính xác hơn “kiểm tra OrderService hoạt động”.

### Bước 2: Chỉ ra rủi ro tích hợp cần phát hiện

Một số rủi ro thực tế:

- JSON field không map đúng vào DTO nên service nhận dữ liệu sai.
- Service gọi repository nhưng SQL/migration/constraint không tương thích với database thật.
- Tạo đơn hàng thành công nhưng outbox bị ghi ở transaction khác và mất tính nguyên tử.
- Producer publish message thành công nhưng consumer deserialize sai.
- HTTP client gửi sai header hoặc biến đổi request không đúng với hợp đồng đối tác.
- Xử lý bất đồng bộ gặp retry, trùng message hoặc thời gian chờ khiến trạng thái cuối sai.

### Bước 3: Chọn điểm bắt đầu bao phủ rủi ro

Hãy bắt đầu **ở phía trước mắt xích đang có rủi ro**, đủ xa để luồng đi qua mắt xích ấy:

- Muốn kiểm tra controller binding → gửi request HTTP.
- Muốn kiểm tra consumer deserialize và ghi DB → publish message vào broker.
- Muốn kiểm tra transaction của service → gọi service qua Spring bean thật, không thay repository bằng mock.
- Muốn kiểm tra scheduler có chạy đúng lịch → cần kiểm soát clock/scheduling; chỉ gọi handler sẽ không chứng minh được thời điểm kích hoạt.

### Bước 4: Chọn bằng chứng có ý nghĩa nghiệp vụ

Ưu tiên **kết quả ổn định nhìn thấy từ bên ngoài component đang kiểm tra**. Có thể kết hợp:

1. **Quan sát chính**: kết quả nghiệp vụ, ví dụ có một đơn hàng ở trạng thái `CREATED`.
2. **Quan sát bổ sung**: bằng chứng về seam tích hợp đang được kiểm tra, ví dụ có một outbox record tương ứng.
3. **Quan sát phụ trợ**: HTTP response, correlation ID, message metadata hoặc captured request để định vị lỗi.

Không cần assert mọi cột database, mọi lời gọi method hay mọi message trung gian. Mỗi assertion phải giúp chứng minh một yêu cầu hoặc ngăn một kiểu lỗi cụ thể.

### Bước 5: Chỉ định rõ lúc nào được phép quan sát

Hệ thống đồng bộ có thể cho phép kiểm tra ngay sau khi request trả về. Hệ thống bất đồng bộ cần định nghĩa **điều kiện hoàn tất** và **khoảng chờ hữu hạn**.

- Ghi DB trong transaction: chỉ kết luận “đã lưu bền vững” khi transaction đã commit và phép đọc độc lập nhìn thấy dữ liệu.
- Gửi message: producer nhận broker ack không có nghĩa consumer đã xử lý.
- Cập nhật eventual consistency: đợi trạng thái cuối bằng polling, không dùng một khoảng sleep cố định.

### Bước 6: Đảm bảo bằng chứng thuộc riêng ca test

Dùng ID duy nhất, fixture rõ ràng, dữ liệu được cô lập hoặc cleanup có kiểm soát. Một câu SQL kiểu `SELECT COUNT(*) FROM orders > 0` dễ đạt sai vì dữ liệu còn từ bài test trước. Nên truy vấn theo `client_order_id` do chính bài test vừa sinh.

## 5. Bảng thiết kế nhanh cho các luồng tích hợp phổ biến

| Kịch bản/rủi ro | Điểm bắt đầu | Điểm quan sát chính | Hệ thống thật cần có |
| --- | --- | --- | --- |
| Tạo đơn hàng qua REST | `POST /orders` | HTTP contract và đơn hàng đã ghi DB | Spring MVC, service, PostgreSQL |
| Atomic write và outbox | API hoặc service tạo đơn | Cả order và outbox sau commit; khi fail cả hai không được lưu | Service transaction, PostgreSQL |
| Consumer xử lý thanh toán | Publish `PaymentCaptured` | Order chuyển sang `PAID` theo payment ID | Message broker, consumer, DB |
| Tích hợp REST với dịch vụ vận chuyển | Gọi API tạo shipment | Bản ghi shipment và outbound request được WireMock ghi nhận | HTTP client thật, application service; stub cho đối tác |
| JPA mapping với schema thực | Gọi repository/service | Dữ liệu có thể lưu và đọc lại, constraints có hiệu lực | Spring Data/JPA, PostgreSQL, migrations |
| Cache-aside | Gọi service/API đọc dữ liệu | Giá trị trả về và cache key/value theo yêu cầu | Redis, database, service |
| Tác vụ xử lý định kỳ | Kích hoạt job qua scheduler trong môi trường kiểm soát | Kết quả DB/message/file sau khi job kết thúc | Job implementation và các phụ thuộc có rủi ro |

Một số bài cần điểm quan sát ở nhiều nơi. Ví dụ, khi yêu cầu là **nguyên tử giữa order và outbox**, chỉ nhìn một bảng là chưa đủ.

## 6. Ví dụ hoàn chỉnh: HTTP là điểm bắt đầu, database và outbox là điểm quan sát

### 6.1. Hợp đồng giả định

Ứng dụng Spring Boot cung cấp:

- `POST /api/orders` với `clientOrderId`, `sku`, `quantity`.
- Trả `201 Created` và body chứa `clientOrderId`, `status: "CREATED"` khi thành công.
- Ghi một dòng vào bảng `orders`.
- Ghi một dòng `OrderCreated` vào bảng `outbox_events` **trong cùng transaction**.
- PostgreSQL được cấp bởi Testcontainers; migration của ứng dụng tạo bảng khi khởi động.

Sơ đồ điểm bắt đầu và quan sát:

~~~mermaid
flowchart TB
    T[Test: POST /api/orders qua MockMvc] --> MVC[Spring MVC]
    MVC --> S[Order service + @Transactional]
    S --> O[(orders)]
    S --> X[(outbox_events)]
    MVC --> R[HTTP 201 + response body]
    Q[Test: JDBC query bằng clientOrderId] --> O
    Q --> X
    Q --> R
~~~

Bài kiểm thử sau là ví dụ tham khảo cho Java 17+, JUnit 5, Spring Boot và Testcontainers. Tên schema, endpoint và JSON phải khớp ứng dụng thực tế.

### 6.2. Mã kiểm thử

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@SpringBootTest
@AutoConfigureMockMvc
@Testcontainers
class CreateOrderIntegrationTest {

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
    MockMvc mockMvc;

    @Autowired
    JdbcTemplate jdbcTemplate;

    @Test
    void creatingOrderPersistsOrderAndOutboxEvent() throws Exception {
        String clientOrderId = UUID.randomUUID().toString();

        String requestBody = """
                {
                  "clientOrderId": "%s",
                  "sku": "BOOK-01",
                  "quantity": 2
                }
                """.formatted(clientOrderId);

        // Điểm bắt đầu: HTTP endpoint của ứng dụng.
        mockMvc.perform(post("/api/orders")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(requestBody))
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.clientOrderId").value(clientOrderId))
                .andExpect(jsonPath("$.status").value("CREATED"));

        // Điểm quan sát 1: đơn hàng được lưu theo ID của chính test.
        Integer orderCount = jdbcTemplate.queryForObject(
                """
                SELECT COUNT(*)
                FROM orders
                WHERE client_order_id = ? AND status = ?
                """,
                Integer.class, clientOrderId, "CREATED");

        // Điểm quan sát 2: outbox record tương ứng đã được lưu.
        Integer outboxCount = jdbcTemplate.queryForObject(
                """
                SELECT COUNT(*)
                FROM outbox_events
                WHERE aggregate_key = ? AND event_type = ?
                """,
                Integer.class, clientOrderId, "OrderCreated");

        assertThat(orderCount).isEqualTo(1);
        assertThat(outboxCount).isEqualTo(1);
    }
}
~~~

### 6.3. Điều bài kiểm thử chứng minh và điều chưa chứng minh

Bài test này bao phủ đường đi từ Spring MVC vào service, thao tác với PostgreSQL thật và việc lưu outbox record. Kiểm tra HTTP response cho biết caller nhận đúng hợp đồng; JDBC độc lập kiểm tra dữ liệu của đơn hàng và outbox tồn tại sau khi request hoàn tất.

Một số ranh giới cần hiểu chính xác:

- `MockMvc` chạy xử lý web qua Spring test infrastructure, **không mở HTTP server và không kiểm tra socket/TLS/network thực**. Nếu network boundary là mục tiêu, dùng `@SpringBootTest(webEnvironment = RANDOM_PORT)` với HTTP client thực.
- Có outbox record **không đồng nghĩa** message đã được publish lên Kafka/RabbitMQ. Muốn kiểm tra worker publish thì cần thêm bài test bắt đầu từ worker hoặc luồng kích hoạt của nó và quan sát broker.
- Hai assert “cùng tồn tại” trên trường hợp thành công **chưa đủ** để chứng minh atomic rollback. Cần thêm tình huống lỗi có chủ đích, rồi xác nhận **cả order và outbox đều không commit**.
- Không thêm `@Transactional` vào test một cách máy móc khi mục tiêu là chứng minh dữ liệu **đã commit**. Với một số cấu hình test/Spring MVC cùng thread, test transaction có thể làm assertion nhìn thấy dữ liệu chưa commit, sau đó rollback; với HTTP thật hoặc worker ở thread khác, rollback của test lại không bao phủ transaction bên server.

Việc tạo `UUID` riêng và query theo ID ấy giúp tránh đọc nhầm dữ liệu từ ca khác. Bộ test thực tế vẫn cần chiến lược dọn dữ liệu/fixture phù hợp với CI: schema riêng, truncate có kiểm soát, container riêng hoặc cơ chế cleanup nhất quán.

### 6.4. Biến thể khi muốn kiểm tra service–database

Nếu mục tiêu chỉ là transaction và JPA mapping, điểm bắt đầu có thể là bean `OrderApplicationService` lấy qua `@Autowired`. Khi đó quan sát vẫn là PostgreSQL và outbox. Bài test ngắn hơn và lỗi được khoanh vùng tốt hơn, nhưng không còn chứng minh HTTP routing, JSON mapping hay response serialization. Hai kiểu test bổ sung cho nhau khi sản phẩm có cả hai nhóm rủi ro.

## 7. Ví dụ bất đồng bộ: broker là điểm bắt đầu, trạng thái DB là điểm quan sát

Giả sử consumer nhận `PaymentCaptured` từ Kafka và cập nhật `orders.status` thành `PAID`. Nếu chỉ gọi trực tiếp method của listener, bài test có thể bỏ qua cấu hình topic, consumer group và message deserialization. Muốn kiểm tra toàn bộ đoạn tích hợp ấy, hãy publish message vào **broker test thật**.

~~~mermaid
flowchart LR
    T[Test publish PaymentCaptured] --> K[(Kafka test broker)]
    K --> C[Spring Kafka listener]
    C --> D[(PostgreSQL: orders)]
    V[Test poll order status] --> D
~~~

Ví dụ phần lõi của test (giả sử đã dựng fixture order, cấu hình KafkaTemplate, serializers, listener và database bằng Spring TestContext/Testcontainers):

~~~java
String paymentId = UUID.randomUUID().toString();

// Điểm bắt đầu: broker nhận message thật; chờ ack của producer.
kafkaTemplate.send(
        "payments.captured",
        paymentId,
        new PaymentCaptured(paymentId, orderId)
).get(5, TimeUnit.SECONDS);

// Điểm quan sát: hiệu ứng nghiệp vụ của consumer đã xuất hiện trong DB.
await()
        .atMost(Duration.ofSeconds(10))
        .pollInterval(Duration.ofMillis(200))
        .untilAsserted(() -> {
            String status = jdbcTemplate.queryForObject(
                    "SELECT status FROM orders WHERE id = ?",
                    String.class,
                    orderId);
            assertThat(status).isEqualTo("PAID");
        });
~~~

Đoạn trên dùng Awaitility; đây là phần minh họa để ghép vào test đã có cấu hình và imports thích hợp, không phải một lớp test độc lập.

Những điều cần phân biệt:

- `send(...).get(...)` chứng minh broker xác nhận việc nhận message theo cấu hình producer; **không phải** consumer đã hoàn thành.
- `await().untilAsserted(...)` chờ kết quả cuối với deadline, tránh phụ thuộc vào thứ tự scheduling cố định.
- Fixture phải chứa đúng `orderId` và có trạng thái ban đầu khác `PAID`. Khi cần phân biệt event từ ca khác, lưu và kiểm tra cả `paymentId`.
- Nếu yêu cầu xử lý trùng message, gửi **cùng event ID** hai lần rồi kiểm tra chỉ có một tác động nghiệp vụ. Không mặc định mọi hệ thống messaging tự cung cấp *exactly-once business effect*.
- Nếu yêu cầu là đảm bảo publish ra topic (không phải consumer xử lý), đổi điểm quan sát thành test consumer đọc broker, với key/topic/payload/correlation phù hợp.

## 8. Chọn điểm quan sát khi có phụ thuộc bên ngoài

Với luồng `POST /shipments` → service → HTTP client gọi nhà vận chuyển → lưu shipment, thông thường không nên phụ thuộc mạng hoặc tài khoản sandbox của nhà vận chuyển trong tất cả integration test của ứng dụng.

Có thể cấu hình một HTTP stub server (ví dụ WireMock) trả lời theo hợp đồng của nhà vận chuyển:

1. **Điểm bắt đầu:** gửi `POST /shipments` vào ứng dụng.
2. **Tương tác thực sự muốn kiểm tra:** service dùng HTTP client được cấu hình thật để gửi request tới URL của stub, đọc response và cập nhật dữ liệu.
3. **Điểm quan sát:** xác nhận shipment có trạng thái phù hợp trong database và WireMock đã nhận request với path, header, payload đúng hợp đồng.
4. **Những gì chưa được chứng minh:** dịch vụ nhà vận chuyển đang hoạt động đúng trong production; phần đó thuộc contract test/provider test hoặc kiểm thử riêng với môi trường đối tác.

Tương tự, nếu bài test kiểm tra database mapping, không thay repository bằng mock. Nếu bài test kiểm tra Redis cache, phải có Redis test instance; chỉ `verify(cacheClient).put(...)` không kiểm tra serialization, TTL hoặc hành vi của Redis.

## 9. Thiết kế assertion và cô lập dữ liệu để chạy ổn định trong CI

### 9.1. Assertion phải mô tả kết quả có ý nghĩa

Ưu tiên:

~~~text
Request tạo order với clientOrderId = X
→ HTTP 201, body nói CREATED
→ DB có đúng 1 order X ở trạng thái CREATED
→ DB có đúng 1 outbox event OrderCreated ứng với X
~~~

Tránh:

~~~text
Request tạo order
→ verify(orderRepository).save(any())
→ verify(outboxRepository).save(any())
~~~

Cách thứ hai chỉ chứng minh tương tác với mock nếu repository bị mock; nó không chứng minh SQL, constraint, transaction hoặc commit.

### 9.2. Dùng correlation để gắn hành vi với kết quả

Đầu vào và phép kiểm tra nên chia sẻ một khóa truy vết như `clientOrderId`, `eventId` hoặc `correlationId`. Trong luồng nhiều event, kiểm tra **message của ca test** thay vì “đã có một message nào đó”. Một assertion đếm tổng bản ghi dễ phụ thuộc dữ liệu cũ và các test chạy song song.

### 9.3. Thiết kế fixture rõ trạng thái trước và sau

Ví dụ với consumer:

- **Given:** order A tồn tại, `status = PENDING`, chưa có `paymentId`.
- **When:** publish event `PaymentCaptured(paymentId=P, orderId=A)`.
- **Then:** order A thành `PAID` và gắn `paymentId=P`; order B không đổi nếu có.

Sử dụng Testcontainers hoặc môi trường cô lập để dựng database/broker. Khi chia sẻ container giữa các test, phải bảo đảm key/fixture/cleanup không tạo xung đột; không giả định rollback của test sẽ hoàn tác thao tác ở consumer thread hoặc HTTP server thread.

### 9.4. Kiểm soát thời gian thay vì đoán

Với processing bất đồng bộ:

- Poll theo **điều kiện nghiệp vụ** với timeout hữu hạn.
- Timeout phải phù hợp với CI nhưng không quá dài đến mức che lỗi.
- Không dùng `Thread.sleep(5000)` như cơ chế đồng bộ mặc định.
- Khi kiểm tra timeout, retry, TTL hoặc scheduler, dùng `Clock` được inject hoặc clock giả lập nếu thiết kế hỗ trợ.
- Xác nhận **trạng thái cuối** thay vì đếm số lần retry nội bộ, trừ khi số lần retry là hợp đồng cần kiểm tra.

### 9.5. Kiểm tra cả hướng thất bại

Một integration test chất lượng thường có ca dương và ca âm tương ứng với rủi ro:

| Ca | Đầu vào | Điểm quan sát cần có |
| --- | --- | --- |
| Thành công | Request hợp lệ | HTTP hợp đồng, dữ liệu đã commit |
| Validation fail | Thiếu trường bắt buộc | HTTP 400, không có dữ liệu mới theo ID |
| Constraint fail | Trùng idempotency key | Không phát sinh thêm order/outbox ngoài chính sách cho phép |
| Outbox write fail | Lỗi được tạo có kiểm soát trong transaction | Không có partial commit |
| Consumer retry | Message nhận lại sau lỗi tạm thời | Kết quả cuối đúng và không nhân đôi tác động |

Chỉ mô phỏng lỗi ở một seam nếu chính seam đó là thứ muốn kiểm tra. Ví dụ, thay outbox repository bằng mock để ép exception có thể hữu ích cho việc kiểm tra xử lý lỗi ở service nhưng không chứng minh được rollback khi database thật gặp constraint hay write failure.

## 10. Các sai lầm thường gặp khi chọn điểm bắt đầu và điểm quan sát

| Sai lầm | Hệ quả | Cách chỉnh |
| --- | --- | --- |
| Gọi thẳng private/internal method dù rủi ro nằm ở HTTP binding | Không kiểm tra đúng seam | Bắt đầu từ HTTP endpoint nếu cần bao phủ MVC |
| Chỉ assert `200/201` | Có thể bỏ sót persistence/message | Quan sát thêm output thực đúng với yêu cầu |
| Mock chính database/broker đang muốn kiểm tra | Integration test biến thành test tương tác mock | Sử dụng phụ thuộc thật bằng Testcontainers hoặc test instance |
| Xem outbox record như bằng chứng broker đã nhận message | Kết luận vượt quá ranh giới được test | Tạo bài test riêng cho publisher → broker |
| Assert ngay sau khi publish message | Test chập chờn do consumer bất đồng bộ | Poll kết quả bằng Awaitility và deadline |
| Query dữ liệu không gắn với input của test | Có thể pass do fixture cũ hoặc test khác | Dùng ID/correlation duy nhất |
| Dùng `@Transactional` trên test rồi kết luận dữ liệu đã commit | Test có thể đọc dữ liệu chưa commit | Kiểm tra transaction boundary và phép đọc độc lập |
| Assert quá nhiều chi tiết nội bộ | Test dễ hỏng sau refactor không đổi hành vi | Ưu tiên hợp đồng, state và observable effects |
| Dùng HTTP thật trong mọi test dù chỉ cần database | Tăng chi phí, khó chẩn đoán | Chọn entry point hẹp nhất vẫn bao phủ rủi ro |
| Chỉ kiểm tra ca thành công | Không phát hiện partial commit/retry/duplicate | Thêm negative path theo rủi ro thực tế |

## 11. Mẫu thiết kế một ca integration test

Trước khi viết JUnit, có thể điền biểu mẫu ngắn sau vào mô tả kịch bản:

~~~text
Tên kịch bản:
Hành vi nghiệp vụ kỳ vọng:
Rủi ro tích hợp cần phát hiện:
Điểm bắt đầu (API / service / event / job):
Các thành phần thực sự chạy trong ranh giới test:
Phụ thuộc được stub (nếu có) và lý do:
Fixture/trạng thái trước:
Thao tác kích hoạt (When):
Điểm quan sát chính (Then):
Điểm quan sát bổ sung:
Dấu hiệu riêng của ca test (ID/correlation):
Đồng bộ hay bất đồng bộ? Điều kiện hoàn tất/timeout:
Chiến lược cô lập và dọn dữ liệu:
Ca thất bại cần kiểm tra:
Điều nằm ngoài phạm vi mà test không kết luận:
~~~

Mẫu này giúp reviewer phát hiện sớm bài test “đang kiểm tra điều gì”, thay vì phải đọc hết implementation.

## 12. Bài tập vận dụng

**Bài tập 1 — Tạo đơn hàng và outbox.** Hệ thống nhận `POST /orders`, lưu order, lưu outbox trong một transaction và worker công bố lên Kafka. Mục tiêu: phát hiện lỗi thiếu outbox record khi order được lưu. Hãy chọn entry point, observation point và dependency thật.

**Gợi ý đáp án:** bắt đầu từ API hoặc application service; dùng PostgreSQL thật; quan sát cả order và outbox theo ID riêng sau khi transaction kết thúc. Chưa cần Kafka vì rủi ro đang xét là atomic persistence, không phải publisher.

**Bài tập 2 — Consumer xử lý trùng.** Hai bản sao cùng một sự kiện thanh toán có thể đến broker. Yêu cầu nghiệp vụ: order chỉ được ghi nhận thanh toán một lần. Hãy quyết định điểm quan sát để chứng minh idempotency.

**Gợi ý đáp án:** gửi hai message có cùng `eventId` vào broker test; quan sát database/order/payment ledger sau khi xử lý hội tụ, kiểm tra chỉ có một tác động nghiệp vụ. Kiểm tra đếm callback/mock listener không thay thế được xác nhận business state.

**Bài tập 3 — Tích hợp HTTP bên thứ ba.** Service gửi yêu cầu tạo vận đơn và lưu tracking code theo response. CI không được gọi Internet. Hãy chọn ranh giới phù hợp.

**Gợi ý đáp án:** bắt đầu từ API hoặc application service; giữ HTTP client thật; trỏ endpoint tới WireMock; quan sát outbound request và tracking code lưu DB. Ghi rõ bài test chưa chứng minh availability hoặc kết quả phía hệ thống nhà vận chuyển thật.

## 13. Tự kiểm tra trước khi hoàn tất test

- [ ] Điểm bắt đầu có đi qua đúng thành phần và giao diện đang có rủi ro?
- [ ] Ít nhất một điểm quan sát phản ánh kết quả nghiệp vụ, thay vì chỉ lời gọi mock?
- [ ] Những phụ thuộc cần tích hợp đã chạy thật với cấu hình đủ tương đương?
- [ ] Assertion phân biệt được kết quả của ca test này bằng ID/correlation?
- [ ] Nếu có transaction, bài test có phân biệt “đã gọi save” với “đã commit”?
- [ ] Nếu có messaging/job, bài test chờ điều kiện cuối với timeout hữu hạn?
- [ ] Fixture, data cleanup và việc chạy song song có được kiểm soát?
- [ ] Giới hạn của bài test đã được nêu rõ để không suy luận quá phạm vi?

**Ghi nhớ:** chất lượng của integration test được quyết định chủ yếu bởi **đường đi thật được kích hoạt** và **bằng chứng đúng được quan sát**. Chọn hai điểm này dựa trên hành vi và rủi ro, rồi mới chọn JUnit, Spring TestContext, Testcontainers, fixture và kỹ thuật assertion phù hợp.
