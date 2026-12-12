# Vẽ đường đi của lời gọi, dữ liệu và tác dụng phụ

## 1. Mục tiêu của bản đồ tích hợp

Trong kiểm thử tích hợp (*integration testing*), biết một API trả về HTTP 201 chưa đủ để kết luận toàn bộ luồng hoạt động đúng. Cùng một yêu cầu có thể đi qua controller, service, cơ sở dữ liệu, giao dịch, message broker và một API bên ngoài. Một lỗi tại bất kỳ ranh giới nào cũng có thể tạo ra trạng thái sai dù từng hàm riêng lẻ đều vượt qua unit test.

**Vẽ đường đi của lời gọi, dữ liệu và tác dụng phụ** là cách mô tả một nghiệp vụ dưới ba góc nhìn liên quan chặt chẽ:

| Góc nhìn | Câu hỏi cần trả lời | Dấu vết nên quan sát |
| --- | --- | --- |
| **Lời gọi** (*call path*) | Thành phần nào gọi thành phần nào, theo thứ tự nào? Đâu là lời gọi đồng bộ, đâu là xử lý bất đồng bộ? | HTTP request/response, phương thức service, truy vấn SQL, publish/consume message, HTTP outbound |
| **Dữ liệu** (*data flow*) | Dữ liệu bắt đầu ở đâu, được kiểm tra hoặc biến đổi thế nào, lưu ở đâu, và định danh nào nối các bước? | Request body, ID, khóa idempotency, giá/thuế tính lại, bản ghi DB, payload sự kiện, correlation ID |
| **Tác dụng phụ** (*side effects*) | Sau lời gọi, điều gì thay đổi hoặc được phát ra ngoài tiến trình? Khi lỗi xảy ra, thay đổi nào phải được giữ hoặc hoàn tác? | INSERT/UPDATE, commit/rollback, bản tin Kafka, yêu cầu gửi email, trạng thái xử lý, audit/log có ý nghĩa nghiệp vụ |

Bản đồ hữu ích khi nó chỉ rõ **ranh giới tích hợp**, **thời điểm commit**, **điều kiện thành công** và **điểm có thể quan sát để viết assertion**. Không cần liệt kê mọi hàm nội bộ; hãy làm rõ các bước mà dữ liệu hoặc quyền kiểm soát đi qua một thành phần khác.

Sau bài này, người học có thể tự lập sơ đồ chuỗi lời gọi, theo dõi dữ liệu xuyên suốt hệ thống, đánh dấu tác dụng phụ, xây ma trận tình huống lỗi và chọn bài kiểm thử tích hợp phù hợp bằng JUnit, Spring TestContext, Testcontainers và các công cụ mô phỏng HTTP bên ngoài.

## 2. Ví dụ xuyên suốt: tạo đơn hàng và gửi thông báo

Giả sử ứng dụng Spring Boot nhận yêu cầu `POST /orders`. Một khách hàng gửi danh sách SKU và số lượng; ứng dụng lấy giá chuẩn từ PostgreSQL, tạo đơn hàng và ghi một bản ghi *outbox* trong **cùng giao dịch**. Sau commit, một tiến trình xuất bản outbox lên Kafka. Consumer tiếp nhận sự kiện rồi gọi dịch vụ email qua HTTP.

Các giả định về hợp đồng của ví dụ:

- Request chứa `customerId`, `items[]` và header `Idempotency-Key`. Service không tin giá do client tự gửi; giá và tồn kho được đọc từ database.
- `orders` và `outbox_events` được ghi trong một giao dịch PostgreSQL. Phản hồi `201 Created` chỉ được trả sau khi giao dịch tạo đơn thành công.
- Outbox publisher phát `OrderCreated` lên topic Kafka `order-created`. Đây là luồng **bất đồng bộ**: HTTP 201 không bảo đảm email đã gửi.
- Consumer gọi HTTP Email API. Khi kiểm thử, thay dịch vụ email thật bằng HTTP stub có thể kiểm tra request; không gửi email thật.
- `eventId` dùng để nhận biết sự kiện lặp. Nếu nhà cung cấp email hỗ trợ khóa idempotency, dùng khóa đó cho yêu cầu gửi email; chỉ lưu dấu vết xử lý trong DB không tự bảo đảm email ngoài hệ thống được gửi đúng một lần.

### Sơ đồ chuỗi lời gọi

```mermaid
sequenceDiagram
    autonumber
    actor Client
    participant API as OrderController
    participant S as OrderService
    participant DB as PostgreSQL
    participant P as OutboxPublisher
    participant K as Kafka
    participant N as NotificationConsumer
    participant E as Email API

    Client->>API: POST /orders + Idempotency-Key
    API->>S: createOrder(command)
    S->>DB: SELECT products (giá, tồn kho)
    DB-->>S: Dữ liệu sản phẩm
    Note over S,DB: Bắt đầu giao dịch ghi
    S->>DB: INSERT orders
    S->>DB: INSERT outbox_events (OrderCreated)
    S->>DB: COMMIT
    DB-->>S: Commit thành công
    S-->>API: orderId, trạng thái CREATED
    API-->>Client: HTTP 201 + orderId
    loop Chuyển outbox sau commit
        P->>DB: SELECT outbox chưa phát
        DB-->>P: eventId, payload
        P->>K: Publish OrderCreated
        K-->>P: Broker acknowledgment
        P->>DB: Đánh dấu outbox đã phát
    end
    K-->>N: Deliver OrderCreated
    N->>E: POST /emails (eventId làm idempotency key)
    E-->>N: HTTP 202
    N->>DB: Ghi nhận eventId đã xử lý
```

Đường **liền** trước phản hồi HTTP là phần đồng bộ của thao tác tạo đơn. Phần outbox → Kafka → consumer → Email API có thể diễn ra sau đó, lặp lại hoặc tạm thời thất bại. Các bước khôi phục, retry và xử lý trùng sẽ quyết định hệ thống có giữ đúng bất biến nghiệp vụ hay không.

### Sơ đồ đường đi dữ liệu

```mermaid
flowchart LR
    A["HTTP: customerId, items, requestKey"] --> B["OrderService: validate + tính tiền"]
    C[("products: giá và tồn kho")] -->|"Đọc dữ liệu chuẩn"| B
    B -->|"Ghi cùng transaction"| D[("orders")]
    B -->|"Ghi cùng transaction"| E[("outbox_events")]
    E -->|"Sau commit"| F["OutboxPublisher"]
    F --> G[("Kafka: OrderCreated")]
    G --> H["NotificationConsumer"]
    H -->|"HTTP + eventId"| I["Email API"]
```

Ở đây, `requestKey` đi từ HTTP vào bảng đơn hàng để hỗ trợ xử lý yêu cầu lặp, còn `eventId` gắn với outbox và message để hỗ trợ xử lý giao nhận lặp. **Hai định danh giải quyết hai bài toán khác nhau**: tạo trùng đơn và xử lý trùng sự kiện.

## 3. Lập bảng truy vết một yêu cầu

Sơ đồ giúp nhìn tổng thể; bảng truy vết (*trace table*) giúp xác định chính xác cần kiểm tra điều gì tại mỗi ranh giới.

| Chặng | Lời gọi / dữ liệu đầu vào | Đọc, ghi hoặc chuyển đổi | Tác dụng phụ và điều cần xác minh |
| --- | --- | --- | --- |
| 1. HTTP vào | `POST /orders`, body và request key | Parse JSON, kiểm tra field bắt buộc | Dữ liệu không hợp lệ phải bị từ chối trước khi tạo đơn |
| 2. Service → DB | `sku` và `quantity` | Đọc giá, tồn kho; tính `totalAmount` từ dữ liệu chuẩn | Không lấy tổng tiền do client tự khai |
| 3. Service → DB | `orderId`, dữ liệu đơn, `eventId` | INSERT `orders` và `outbox_events` trong cùng transaction | Hoặc cả hai được commit, hoặc cả hai rollback |
| 4. Commit → HTTP | `orderId`, trạng thái tạo đơn | Commit thành công rồi tạo response | HTTP 201 đi kèm một đơn đã lưu bền vững |
| 5. Publisher → DB | Outbox trạng thái pending | Đọc payload để gửi | Không tạo sự kiện chỉ nằm trong bộ nhớ trước commit |
| 6. Publisher → Kafka | `eventId`, `orderId`, payload | Serialize và publish; nhận acknowledgment | Đúng topic và schema; lỗi gửi phải còn khả năng retry |
| 7. Kafka → Consumer | `eventId`, `orderId` | Deserialize, kiểm tra trùng | Xử lý được ít nhất một lần và chịu được message lặp |
| 8. Consumer → HTTP ngoài | Email request, idempotency key | Chuyển sự kiện thành payload HTTP | Gửi đến đúng endpoint, dữ liệu đúng và không lộ thông tin không cần thiết |
| 9. Consumer → DB | `eventId` và kết quả xử lý | Ghi nhận trạng thái xử lý | Retry không làm hệ thống mất dấu sự kiện hoặc ghi nhận nhầm thành công |

Bảng trên làm rõ một điểm quan trọng: **gọi phương thức thành công** khác với **tác dụng phụ đã bền vững**. Ví dụ, `repository.save()` chưa bảo đảm bản ghi đã commit. Kafka acknowledgment xác nhận broker nhận bản tin theo cấu hình, không bảo đảm consumer đã gửi email thành công. HTTP 202 từ Email API cũng có thể chỉ là “đã nhận yêu cầu”, không phải “người nhận đã đọc email”.

## 4. Quy trình vẽ đường đi từng bước

### Bước 1 — Chọn một yêu cầu và điểm kết thúc quan sát

Viết một câu nghiệp vụ có thể kiểm chứng: “Khi khách hàng đặt hai sản phẩm hợp lệ, hệ thống lưu đúng một đơn hàng và một sự kiện `OrderCreated`; sự kiện sau đó tạo yêu cầu gửi email.”

Nêu rõ điểm bắt đầu (`POST /orders`), kết quả đồng bộ (HTTP 201, đơn hàng và outbox) và kết quả bất đồng bộ (Kafka message, HTTP email). Nếu không phân biệt hai thời điểm này, test dễ chờ email ngay sau HTTP 201 rồi thất bại ngẫu nhiên.

### Bước 2 — Đi theo từng ranh giới kỹ thuật

Dựa vào route/controller, service, repository, transaction boundary, publisher, consumer và HTTP client, vẽ mũi tên theo thứ tự thực tế. Với mỗi mũi tên, ghi phương thức hoặc giao thức: HTTP, method call, JDBC/JPA, Kafka publish/consume, HTTP outbound.

Đánh dấu mũi tên **đồng bộ** khi caller phải đợi kết quả trước khi tiếp tục; đánh dấu **bất đồng bộ** khi một hàng đợi, job hoặc broker tách rời hai phía. Không gộp “service → gửi email” thành một bước nếu phía giữa thực tế có commit, outbox và Kafka.

### Bước 3 — Theo dõi nguồn gốc và phép biến đổi dữ liệu

Chọn một số trường có ý nghĩa nghiệp vụ rồi ghi lại nơi chúng xuất hiện:

| Trường | Nguồn gốc đáng tin cậy | Hành trình và quy tắc |
| --- | --- | --- |
| `customerId` | Danh tính đã xác thực hoặc thông tin được kiểm tra theo hợp đồng API | Được gắn vào đơn; không mặc nhiên tin một ID tùy ý từ client trong hệ thống có phân quyền |
| `sku`, `quantity` | Request sau validation | Dùng để truy vấn giá/tồn kho; phải kiểm tra số lượng dương và khả dụng |
| `unitPrice` | Bảng sản phẩm hoặc dịch vụ giá có thẩm quyền | Tạo `totalAmount` ở server, không lấy giá client |
| `requestKey` | HTTP header | Có phạm vi duy nhất được quy định, thường gắn với người gọi/loại thao tác; chống tạo đơn lặp |
| `orderId` | Ứng dụng/DB sinh khi tạo đơn | Xuất hiện trong response, outbox payload và message |
| `eventId` | Outbox khi tạo sự kiện | Giữ nguyên qua publisher, broker, consumer và yêu cầu email để truy vết, khử trùng |

Nếu dữ liệu đổi kiểu hoặc đơn vị (ví dụ tiền từ số thập phân sang số nguyên theo đơn vị nhỏ nhất), ghi rõ quy tắc chuyển đổi. Các lỗi mapping, timezone, rounding, JSON schema thường chỉ lộ ra khi nối các thành phần thật.

### Bước 4 — Khoanh mọi tác dụng phụ

Đánh dấu các thao tác có thể quan sát từ bên ngoài hàm đang chạy: ghi database, cập nhật cache, gửi message, gọi API ngoài, tạo file, lập lịch job. Phân biệt tác dụng phụ **đã commit**, **đang chờ** và **có khả năng lặp**.

Trong ví dụ, bất biến cốt lõi là:

1. Có đơn hàng mới thì phải có outbox tương ứng sau commit.
2. Transaction thất bại thì không có cả đơn hàng lẫn outbox được commit.
3. Publish thất bại không làm mất outbox chưa gửi; publisher có thể retry.
4. Message có thể được giao nhiều lần, nên consumer và tác dụng phụ ngoài phải có chính sách chống trùng phù hợp.

### Bước 5 — Gắn lỗi vào đúng vị trí trên bản đồ

Tại mỗi ranh giới, tự hỏi: “Nếu timeout, rollback, process crash hoặc nhận message lặp đúng lúc này, trạng thái bền vững là gì?”

Ví dụ, publisher có thể **đã gửi thành công lên Kafka nhưng bị crash trước khi đánh dấu outbox đã phát**. Khi chạy lại, publisher phát lại sự kiện. Cơ chế outbox thường cho bảo đảm giao nhận **at least once**; vì thế consumer phải chịu được bản tin trùng. Việc lưu `eventId` đã xử lý chỉ giúp ngăn tác dụng phụ nếu việc kiểm tra/đánh dấu được thiết kế đúng; khi gọi email ngoài transaction, cần thêm cơ chế idempotency ở Email API hoặc chấp nhận và xử lý nguy cơ gửi lặp.

### Bước 6 — Đặt điểm quan sát để viết assertion

Không chỉ assert giá trị trả về từ phương thức. Ở mỗi ranh giới, chọn bằng chứng trực tiếp:

- **API:** mã trạng thái, response schema, khóa định danh.
- **Database:** bản ghi thật, số lượng row, giá trị, quan hệ order–outbox, trạng thái trước/sau commit.
- **Message broker:** topic, event key, schema, `eventId`, payload.
- **Consumer và hệ thống ngoài:** HTTP request được stub ghi nhận, header, body, retry, kết quả cuối.
- **Xử lý lỗi:** trạng thái cuối sau rollback, timeout hoặc xử lý trùng; không suy ra kết quả chỉ từ mock invocation.

### Bước 7 — Dùng bản đồ như hợp đồng giữa các test

Bản đồ là cơ sở chọn phạm vi: test nhỏ đi qua HTTP + service + PostgreSQL; test khác đi qua outbox + broker; test khác kiểm chứng broker + consumer + HTTP stub. Một bài end-to-end trong môi trường cô lập có thể nối tất cả. Không cần ép mọi tình huống lỗi đi qua toàn bộ hệ thống nếu có thể chứng minh chính xác tại ranh giới gây lỗi.

## 5. Từ bản đồ thành ma trận kiểm thử tích hợp

| Tình huống | Ranh giới cần đi qua bằng thành phần thật | Kết quả phải xác minh |
| --- | --- | --- |
| Tạo đơn hợp lệ | HTTP → Spring service → PostgreSQL | HTTP 201; đúng `orders` và đúng một `outbox_events` cùng order ID; tổng tiền tính từ giá trong DB |
| Payload thiếu/không hợp lệ | HTTP → validation → persistence | HTTP 4xx theo hợp đồng; không có đơn/outbox mới |
| SKU không tồn tại hoặc hết hàng | Service → repository → DB | Kết quả lỗi nghiệp vụ rõ ràng; không commit đơn và outbox |
| Ghi outbox lỗi giữa transaction | Service → PostgreSQL, gây lỗi ghi có kiểm soát | Toàn transaction rollback; không tồn tại đơn mồ côi |
| Kafka tạm ngừng | Outbox publisher → broker | Outbox vẫn có thể retry; không được đánh dấu thành công khi chưa nhận xác nhận cần thiết |
| Publisher phát lại cùng `eventId` | Kafka → consumer | Consumer áp dụng chính sách chống trùng; không tạo kết quả nghiệp vụ trùng không mong muốn |
| Email API timeout/5xx | Consumer → HTTP stub | Retry/backoff hoặc DLQ theo hợp đồng; trạng thái xử lý không bị đánh dấu thành công sai |
| Hai test chạy liên tiếp | Fixture → DB/broker | Kết quả không phụ thuộc dữ liệu còn sót hoặc thứ tự chạy test |

**Chọn phạm vi test theo câu hỏi.** Muốn biết mapping JPA, constraint và transaction có đúng thì phải dùng database thật hoặc Testcontainers. Muốn biết Kafka serialization, topic, consumer group và giao nhận có đúng thì dùng broker thật trong môi trường test. Muốn biết nội dung HTTP gửi ra có đúng thì dùng HTTP stub kiểm tra request; không cần gọi nhà cung cấp email trên Internet.

## 6. Thực hành bằng JUnit, Spring TestContext và Testcontainers

Ví dụ dưới đây kiểm chứng riêng phần **HTTP → Spring Boot → PostgreSQL → outbox**. Giả định ứng dụng có migration tạo các bảng `products(sku, unit_price, available_qty)`, `orders(request_key, total_amount, ...)` và `outbox_events(event_type, ...)`; tên cột, API response và business rule cần chỉnh theo ứng dụng thật. Test chạy với PostgreSQL thật trong container, sử dụng Spring TestContext để khởi tạo ứng dụng.

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.math.BigDecimal;
import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.BeforeEach;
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
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class CreateOrderIntegrationTest {

    @Container
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired
    TestRestTemplate http;

    @Autowired
    JdbcTemplate jdbc;

    @BeforeEach
    void prepareFixture() {
        // Ví dụ cho môi trường test được cô lập; dọn theo thứ tự FK.
        jdbc.update("DELETE FROM outbox_events");
        jdbc.update("DELETE FROM orders");
        jdbc.update("DELETE FROM products");
        jdbc.update(
                "INSERT INTO products (sku, unit_price, available_qty) VALUES (?, ?, ?)",
                "SKU-1", new BigDecimal("250000"), 10);
    }

    @Test
    void createsOrderAndOutboxInOneCommittedTransaction() {
        var headers = new HttpHeaders();
        headers.set("Idempotency-Key", "it-order-001");

        var request = Map.of(
                "customerId", "C-001",
                "items", List.of(Map.of("sku", "SKU-1", "quantity", 2)));

        var response = http.exchange(
                "/orders",
                HttpMethod.POST,
                new HttpEntity<>(request, headers),
                String.class);

        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.CREATED);

        Long orderCount = jdbc.queryForObject(
                "SELECT COUNT(*) FROM orders WHERE request_key = ?",
                Long.class, "it-order-001");
        Long eventCount = jdbc.queryForObject(
                "SELECT COUNT(*) FROM outbox_events WHERE event_type = ?",
                Long.class, "OrderCreated");
        BigDecimal total = jdbc.queryForObject(
                "SELECT total_amount FROM orders WHERE request_key = ?",
                BigDecimal.class, "it-order-001");

        assertThat(orderCount).isEqualTo(1L);
        assertThat(eventCount).isEqualTo(1L);
        assertThat(total).isEqualByComparingTo("500000");
    }
}
```

Đây là mã mẫu để minh họa cách đặt assertion, không phải bài test có thể chạy độc lập khi chưa có API, schema, migration và dependency tương ứng. Trong bộ test thực tế, cần kiểm tra thêm `outbox_events.order_id` trỏ đến đúng đơn vừa tạo, payload chứa đúng `orderId`/`eventId`, và thử lỗi ghi outbox để xác minh rollback. Đặt tên fixture, cột và bản tin khớp hợp đồng ứng dụng.

**Lưu ý về transaction trong test:** Với `@SpringBootTest(webEnvironment = RANDOM_PORT)`, request HTTP được xử lý ở luồng/server riêng. Gắn `@Transactional` lên phương thức test **không làm giao dịch của request tự động rollback**. Điều này có lợi khi muốn quan sát commit thật, nhưng đòi hỏi cleanup/fixture rõ ràng. Ngược lại, test repository chạy trong transaction rollback mặc định có thể che giấu lỗi chỉ xuất hiện tại commit, constraint deferred hoặc xử lý sau commit. Chọn cơ chế transaction dựa trên mục tiêu test.

Đối với phần bất đồng bộ, có thể chạy Kafka bằng Testcontainers, dùng một consumer test độc lập để đọc topic hoặc dùng HTTP stub quan sát yêu cầu từ notification consumer. Chỉ assert điều kiện cuối trong khoảng chờ có giới hạn:

```java
// Minh họa assertion chờ điều kiện trong test Kafka -> Consumer -> HTTP stub.
// emailStub là fixture HTTP stub của bộ test thực tế.
await().atMost(Duration.ofSeconds(15)).untilAsserted(() -> {
    assertThat(emailStub.receivedRequests("/emails"))
            .anySatisfy(request -> {
                assertThat(request.header("Idempotency-Key"))
                        .isEqualTo(expectedEventId);
                assertThat(request.body()).contains(expectedOrderId);
            });
});
```

Đoạn sau là **pseudocode theo ý tưởng của Awaitility**, vì `emailStub` là adapter do bộ test cung cấp. Dùng cơ chế polling có timeout thay vì `Thread.sleep(5000)`; dữ liệu và sự kiện bất đồng bộ không có thời gian hoàn tất cố định. Nếu test chỉ cần chứng minh publisher đưa message lên Kafka, đọc từ Kafka; nếu cần chứng minh consumer gọi Email API, quan sát trực tiếp HTTP stub.

## 7. Thiết kế fixture và cô lập để test chạy ổn định trong CI

### Cô lập dữ liệu và định danh

Mỗi test cần fixture tối thiểu: sản phẩm, tồn kho, khách hàng, khóa yêu cầu và trạng thái outbox. Tạo ID/request key riêng, dọn dữ liệu theo thứ tự khóa ngoại hoặc dùng database/schema tách biệt. Với test chạy song song, tránh các bảng dùng chung bị xóa lẫn nhau; cách cô lập nên tương thích cấu hình parallel trong CI.

Khi dùng message broker, mỗi test cần cách phân biệt sự kiện bằng `eventId` hoặc `correlationId`. Consumer group, offset và topic phải được kiểm soát theo phạm vi test; nếu test dùng lại topic, assertion chỉ lọc message liên quan. Kiểm tra cả trạng thái DB trước và sau tác động, vì một response đúng không loại trừ dữ liệu còn sót.

### Mô phỏng phụ thuộc bên ngoài có chủ đích

- Dùng **Testcontainers PostgreSQL** khi cần kiểm tra SQL, constraint, migration và commit/rollback như môi trường vận hành.
- Dùng **Testcontainers Kafka** khi cần kiểm tra serialization, broker acknowledgment, topic, producer/consumer và giao nhận lặp.
- Dùng **HTTP stub** như WireMock khi cần kiểm tra HTTP outbound, timeout, 4xx/5xx và header/body; phản hồi của stub có thể chủ động gây lỗi.
- Dùng **Spring TestContext** và các cấu hình test để ghép các thành phần trên vào ứng dụng; không mock repository hay Kafka client ở một test đang tuyên bố kiểm tra chính ranh giới đó.

Container/fixture cần được khởi động và reset nhất quán; ghim phiên bản image, tránh phụ thuộc Internet và thời gian hệ thống khi kiểm thử, chỉ chờ bằng điều kiện có timeout. Nếu phải xác minh lịch retry/backoff, kiểm soát clock/scheduler hoặc thiết kế thời gian test riêng thay vì đợi nhiều phút.

### Kiểm tra cả thành công lẫn lỗi có khả năng xảy ra giữa chặng

Một tình huống đặc biệt quan trọng là **crash giữa publish và cập nhật trạng thái outbox**. Message có thể đã đến Kafka dù outbox còn `PENDING`. Kiểm tra retry và xử lý trùng, không kỳ vọng bảo đảm “exactly once” chỉ vì đã dùng outbox. Tương tự, consumer có thể gửi HTTP thành công rồi crash trước khi ghi nhận xử lý; việc khử trùng phía DB không giải quyết hoàn toàn tác dụng phụ đã thực hiện ở hệ thống ngoài. Ghi rõ hợp đồng idempotency với bên nhận và test tình huống replay khi nó được hỗ trợ.

## 8. Những sai lầm dễ gặp khi vẽ bản đồ và viết test

| Sai lầm | Vì sao sai | Cách sửa |
| --- | --- | --- |
| Chỉ vẽ Controller → Service → Repository | Bỏ qua commit, outbox và các hệ thống bên ngoài | Vẽ đến tận tác dụng phụ có ý nghĩa với nghiệp vụ |
| Coi `save()` là commit | Lỗi transaction/constraint có thể xảy ra muộn hơn | Kiểm tra trạng thái sau commit, thử tình huống rollback |
| Coi HTTP 201 là email đã gửi | Phần thông báo chạy bất đồng bộ | Tách assertion đồng bộ và assertion eventual |
| Mock mọi dependency trong “integration test” | Không kiểm tra được SQL, broker, HTTP contract thật | Giữ thành phần thật tại ranh giới đang kiểm thử |
| Assert số lần gọi mock thay vì kết quả lưu/publish | Mock invocation không chứng minh trạng thái bền vững | Assert DB row, message và HTTP request thật/stub |
| Dùng sleep cố định | CI nhanh/chậm khác nhau, gây flaky test | Poll điều kiện với timeout rõ ràng |
| Bỏ qua replay/timeout | Retry dễ nhân đôi tác dụng phụ | Test sự kiện trùng, mất ACK, 5xx và khả năng khôi phục |
| Dùng fixture chung không reset | Test phụ thuộc thứ tự chạy | Cô lập dữ liệu, request key, offset và trạng thái consumer |

## 9. Checklist hoàn thiện bản đồ

Trước khi chuyển từ phân tích sang viết bộ kiểm thử, tự trả lời các câu hỏi sau:

1. Điểm vào và kết quả đồng bộ của yêu cầu là gì? Phần nào diễn ra bất đồng bộ?
2. Những thành phần nào thực sự đi qua ranh giới tiến trình, database, broker hoặc mạng?
3. Mỗi dữ liệu quan trọng được sinh ở đâu, được kiểm tra ở đâu, và thay đổi hình dạng ở bước nào?
4. Những phép ghi nào thuộc cùng một transaction? Commit hoặc rollback xảy ra lúc nào?
5. Sự kiện nào có thể được publish hoặc deliver nhiều lần? Định danh nào hỗ trợ idempotency?
6. Khi lỗi tại mỗi chặng, hệ thống phải giữ trạng thái gì để retry hoặc bù trừ?
7. Có thể quan sát tác dụng phụ bằng assertion nào: database, message, HTTP stub hay trạng thái nghiệp vụ?
8. Fixture, cleanup, timeout và cấu hình CI đã đủ để một bài test chạy độc lập chưa?

Một bản đồ tốt giúp người viết test chuyển từ câu hỏi “hàm này có chạy không?” sang câu hỏi chính xác hơn: **“Một yêu cầu thực đi qua những ranh giới nào, biến đổi dữ liệu ra sao và để lại những tác dụng phụ có thể kiểm chứng nào, kể cả khi lỗi hoặc chạy lại?”** Đó là nền tảng để xác định phạm vi và mục tiêu của kiểm thử tích hợp ổn định.
