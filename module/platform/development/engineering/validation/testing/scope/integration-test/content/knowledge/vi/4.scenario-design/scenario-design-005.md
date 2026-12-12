# Xác minh tác dụng phụ được tạo đúng và không tạo ngoài chủ đích

## 1. Mục tiêu của tình huống kiểm thử

Trong một hệ thống có API, service, database, message broker và các phụ thuộc bên ngoài, trả về HTTP thành công không đồng nghĩa mọi thay đổi cần thiết đã xảy ra. Một API có thể trả `201 Created` trong khi không ghi outbox; một request bị từ chối vẫn có thể làm thay đổi tồn kho; một consumer xử lý lại message có thể gửi email hai lần.

Vì vậy, thiết kế integration test phải trả lời đồng thời hai câu hỏi:

1. **Tác dụng phụ được phép hoặc bắt buộc đã xuất hiện đúng chưa?** Đúng vị trí, số lượng, nội dung, thời điểm và transaction?
2. **Có tác dụng phụ nào nằm ngoài hợp đồng đã bị tạo ra không?** Ghi dữ liệu khi yêu cầu sai, phát sự kiện trước commit, gọi dịch vụ ngoài nhiều lần, trừ tồn kho quá mức?

Bài học nằm trong chương **Thiết kế tình huống** của mô-đun **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**, tập trung xác minh tương tác thực giữa API, service, database, messaging và phụ thuộc bên ngoài bằng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu nhằm tạo bộ test ổn định trong CI.

Sau khi hoàn thành, người học có thể liệt kê và phân loại side effect của một nghiệp vụ; xây ma trận tình huống dương tính/âm tính; viết assertion vào database, Kafka, HTTP stub; kiểm tra rollback, idempotency, retry và sự kiện lặp; đồng thời hiểu giới hạn của phát biểu “không hề có tác dụng phụ”.

## 2. Side effect là gì và nên quan sát ở đâu?

**Tác dụng phụ (side effect)** là thay đổi hoặc tương tác có thể quan sát ngoài giá trị trả về của phương thức: ghi/sửa/xóa dữ liệu, publish message, gọi HTTP ra ngoài, đưa job vào queue, cập nhật cache, ghi audit, tạo file hoặc gửi thông báo.

| Ranh giới | Ví dụ | Bằng chứng phù hợp |
| --- | --- | --- |
| Database | INSERT `orders`, UPDATE `products.stock` | SQL đọc trạng thái thực sau commit, count và nội dung row |
| Giao dịch | Ghi `orders` + `outbox_events` cùng transaction | Cả hai commit hoặc cả hai rollback khi có lỗi |
| Message broker | Publish `OrderCreated` lên Kafka | Record đúng topic, key, schema, correlation ID |
| HTTP ngoài | Consumer gọi `POST /emails` | HTTP stub ghi nhận URL, headers, body, số request |
| Công việc nền | Lập lịch gửi thông báo/retry | Trạng thái job, queue hoặc bảng scheduling theo hợp đồng |
| Cache / audit | Invalidate cache, ghi audit nghiệp vụ | Key và thao tác phù hợp sự kiện, không sinh thừa |

Có ba nhóm yêu cầu đối với tác dụng phụ:

- **Bắt buộc:** một đơn hàng hợp lệ phải sinh bản ghi order và outbox cùng transaction.
- **Bị cấm:** dữ liệu đầu vào sai không được làm thay đổi stock hoặc gửi email xác nhận.
- **Có điều kiện:** event chỉ được publish sau commit; retry chỉ xảy ra sau lỗi có thể retry; ghi audit lỗi có thể là một tác dụng phụ *được phép* ngay khi nghiệp vụ bị từ chối nếu hợp đồng quy định.

Không nên yêu cầu “không có bất kỳ thay đổi nào” khi hệ thống có telemetry, security audit hoặc rate-limit counters được thiết kế hợp lệ. Phải ghi rõ **tác dụng phụ nghiệp vụ nào** bị cấm và **phạm vi quan sát** của test.

## 3. Ví dụ xuyên suốt: tạo đơn, outbox, Kafka và email

Giả sử Spring Boot nhận `POST /orders` với `customerId`, `items` và header `Idempotency-Key`. Service đọc giá và tồn kho từ PostgreSQL, kiểm tra điều kiện mua, sau đó trong **một transaction** ghi đơn, giảm tồn kho và thêm `outbox_events` chứa `OrderCreated`. Sau commit, outbox publisher phát sự kiện lên Kafka; notification consumer gọi Email API qua HTTP.

~~~mermaid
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
    S->>DB: SELECT price, stock
    Note over S,DB: Giao dịch bắt đầu
    S->>DB: INSERT orders
    S->>DB: UPDATE stock
    S->>DB: INSERT outbox_events
    S->>DB: COMMIT
    S-->>API: orderId
    API-->>Client: HTTP 201
    P->>DB: Load committed outbox
    P->>K: Publish OrderCreated
    K-->>N: Deliver event
    N->>E: POST /emails
    E-->>N: 202 Accepted
~~~

Giả định hợp đồng của ví dụ:

- API chỉ trả `201` sau khi giao dịch tạo đơn đã commit; số tiền dựa trên giá **đọc từ DB**, không tin giá do client tự gửi.
- Với request hợp lệ số lượng 2 và tồn kho ban đầu 7, sau commit có **một order**, tồn kho còn **5**, **một outbox** gắn đúng `orderId`. Publisher và consumer chạy bất đồng bộ.
- Input không hợp lệ hoặc không đủ tồn kho dẫn tới phản hồi lỗi theo hợp đồng; không tạo đơn, không trừ tồn kho, không có `OrderCreated`.
- Request gửi lại với cùng khóa idempotency trong đúng phạm vi phải được xử lý theo hợp đồng; ví dụ này giả định giữ **một đơn** và **một lần giảm tồn kho**.
- Kafka/outbox có thể đưa đến **at least once delivery**. Consumer cần xử lý duplicate event; không mặc định bảo đảm email ngoài hệ thống được gửi đúng một lần.

### Hợp đồng tác dụng phụ cho từng đường đi

| Tình huống | Phản hồi và trạng thái được phép | Thay đổi bắt buộc | Thay đổi bị cấm |
| --- | --- | --- | --- |
| Tạo đơn hợp lệ | HTTP 201 + orderId | 1 order, stock giảm đúng quantity, 1 outbox | Tạo order/outbox thừa; gửi email trước commit |
| Quantity = 0 | HTTP 400 | Không có thay đổi nghiệp vụ | Order, stock giảm, outbox, event, email |
| SKU không tồn tại | HTTP 4xx theo hợp đồng | Không có order | Stock update, outbox, event, email |
| Hết hàng | Lỗi nghiệp vụ đã quy định | Dữ liệu tồn kho giữ nguyên | Stock âm, order mồ côi, event xác nhận |
| Ghi outbox bị lỗi SQL | Transaction rollback | Order/stock/outbox khôi phục trạng thái đầu | Order commit mà thiếu outbox; Kafka event |
| Request bị gửi lại | Kết quả nhất quán theo idempotency contract | Giữ đơn cũ và một lần trừ stock | Order mới, giảm stock lần nữa |
| Publisher không kết nối Kafka | Outbox còn retryable | Lưu trạng thái gửi chưa hoàn tất | Xóa sự kiện hoặc đánh dấu published sai |
| Consumer nhận lại event | Theo chính sách khử trùng | Kết quả xử lý nhất quán | Thông báo/bút toán ngoài hệ thống bị nhân đôi trái hợp đồng |
| Email API trả 503 | Retry/DLQ theo chính sách | Giữ dấu vết thất bại và khả năng phục hồi | Ghi nhận email đã gửi thành công |

Quan trọng: **HTTP 201 không chứng minh email đã gửi** vì phần notification bất đồng bộ. **Kafka acknowledgment không chứng minh consumer đã xử lý xong**. **HTTP 202 Accepted từ Email API không chứng minh người nhận đã nhận email**. Assertion phải dùng ý nghĩa chính xác của từng mốc.

## 4. Xác định “đúng” theo số lượng, nội dung và thời điểm

Để kiểm tra side effect có chủ đích, đừng chỉ kiểm tra “có ít nhất một bản ghi”. Hãy ràng buộc chặt hơn:

| Thuộc tính | Kiểm tra cụ thể |
| --- | --- |
| Số lượng | Chính xác 1 order, 1 outbox cho request key; không thêm bản ghi thứ hai |
| Giá trị | Tổng tiền = đơn giá chuẩn × số lượng; stock giảm đúng số đã bán |
| Liên kết | `outbox.order_id` trùng `orders.id`; event mang đúng `orderId` và `eventId` |
| Thời điểm | Không publish sự kiện cho giao dịch rollback; commit xong mới được xử lý bất đồng bộ |
| Tính nguyên tử | Lỗi ghi outbox làm rollback cả order lẫn stock |
| Phạm vi | Không có event/message/email cho **requestKey/eventId** bị từ chối |
| Khả năng xử lý lại | Replay cùng eventId không tạo kết quả nghiệp vụ trùng trái hợp đồng |
| Điều kiện lỗi | Timeout và HTTP 5xx không bị ghi nhận thành success khi chưa có bằng chứng |

Có thể mô tả thay đổi số học là `delta = trạng_thái_sau - trạng_thái_trước`. Ví dụ, nếu stock ban đầu 7 và tạo đơn số lượng 2, `delta(stock) = -2`. Với request không hợp lệ, `delta(stock) = 0`. Test chỉ kiểm tra status code sẽ bỏ sót sự sai khác này.

Nếu cần kiểm tra tổng tiền, so sánh kiểu decimal chính xác (chẳng hạn `BigDecimal.isEqualByComparingTo` trong AssertJ), không so sánh số thực dấu phẩy động cho tiền.

## 5. Phương pháp thiết kế tình huống: Arrange – Act – Observe – Assert

### Bước 1: Arrange — tạo dữ liệu và dấu vết riêng

Tạo `requestKey`, SKU, `eventId` và các định danh test riêng. Thiết lập stock và giá có thể tính trước. Nếu test quan sát Kafka, dùng topic/group hoặc correlation ID riêng. Với HTTP stub, reset request journal ở phạm vi fixture.

Tránh đếm toàn bảng khi CI chạy song song: side effect từ test khác sẽ làm kết quả sai. Nếu phải so sánh tổng số record trước/sau, đảm bảo database/schema dành riêng cho bài test và không có worker nền khác tác động.

### Bước 2: Act — thực hiện một yêu cầu hoặc chèn lỗi rõ ràng

Gửi request thật đến `/orders`, hoặc publish một Kafka record khi mục tiêu là kiểm thử consumer. Để thử rollback, lỗi cần xảy ra **sau ít nhất một thao tác ghi trong transaction**. Chỉ tạo validation error tại controller rồi assert “không có order” **không chứng minh** transaction rollback đúng.

### Bước 3: Observe — chờ mốc hoàn thành phù hợp

Với nhánh HTTP đồng bộ, sau khi request trả về thì đọc DB sau commit. Với Kafka/email, đợi marker xử lý, trạng thái outbox/DLQ hoặc request được HTTP stub ghi nhận. Sử dụng polling với deadline hữu hạn, không dùng `Thread.sleep` cố định.

Đối với negative assertion, hãy xác minh **nhánh tạo side effect đã hoàn thành hoặc chắc chắn bị chặn trước điểm enqueue**, rồi mới kiểm tra không có side effect. Kết luận “không có message trong 100 ms” quá yếu khi publisher có thể còn pending.

### Bước 4: Assert — kiểm tra cả bắt buộc và bị cấm

Ví dụ với `requestKey=K` và SKU `S`:

~~~text
Tạo đơn hợp lệ:
  HTTP status                              = 201
  orders WHERE request_key = K            = 1 row
  orders.total_amount                      = số tiền tính từ DB
  products.stock(S) sau - trước            = -quantity
  outbox WHERE request_key = K             = 1 row
  outbox.order_id                          = orders.id

Quantity không hợp lệ:
  HTTP status                              = 400
  orders WHERE request_key = K            = 0 row
  products.stock(S) sau - trước            = 0
  outbox WHERE request_key = K             = 0 row
  Kafka OrderCreated của K                 = 0 (sau mốc hoàn tất)
  Email request của K                      = 0 (sau mốc hoàn tất)
~~~

Đối với sự kiện ngoài hệ thống, phải kiểm tra cả **nội dung** và **số lượng**, không chỉ kiểm tra phương thức của mock được gọi hay không. Repository mock không chứng minh ghi/rollback trên database thật, và mocked Kafka client không chứng minh record đến broker.

## 6. Ví dụ test với JUnit, Spring TestContext và PostgreSQL Testcontainers

Ví dụ dưới đây dùng PostgreSQL thật trong container và gọi HTTP qua một Spring Boot server cổng ngẫu nhiên. Giả định có migration tạo ba bảng:

- `products(sku, unit_price, stock)`;
- `orders(id, request_key, total_amount, ...)`;
- `outbox_events(id, order_id, request_key, event_type, payload, ...)`.

Hợp đồng API: `POST /orders` nhận `customerId`, `items` và header `Idempotency-Key`; quantity bằng 0 trả HTTP `400`. Service lấy giá từ DB, trừ tồn kho, ghi order và outbox trong cùng transaction. Cần dependency Spring Boot Test, JUnit Jupiter, Spring JDBC, PostgreSQL driver và Testcontainers JUnit Jupiter/PostgreSQL.

~~~java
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
class OrderSideEffectsIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void database(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired JdbcTemplate jdbc;
    @Autowired TestRestTemplate http;

    String newSku() {
        return "IT-" + UUID.randomUUID();
    }

    String newRequestKey() {
        return "req-" + UUID.randomUUID();
    }

    void seedProduct(String sku, int stock) {
        jdbc.update(
            "INSERT INTO products(sku, unit_price, stock) VALUES (?, ?, ?)",
            sku, new BigDecimal("125000.00"), stock
        );
    }

    long countOrders(String key) {
        return jdbc.queryForObject(
            "SELECT COUNT(*) FROM orders WHERE request_key = ?",
            Long.class, key
        );
    }

    long countOutbox(String key) {
        return jdbc.queryForObject(
            "SELECT COUNT(*) FROM outbox_events WHERE request_key = ?",
            Long.class, key
        );
    }

    int stockOf(String sku) {
        return jdbc.queryForObject(
            "SELECT stock FROM products WHERE sku = ?",
            Integer.class, sku
        );
    }

    HttpHeaders headers(String key) {
        var headers = new HttpHeaders();
        headers.set("Idempotency-Key", key);
        return headers;
    }

    @Test
    void success_createsOnlyExpectedSideEffects() {
        String sku = newSku();
        String key = newRequestKey();
        seedProduct(sku, 7);

        var payload = Map.of(
            "customerId", "C-001",
            "items", List.of(Map.of("sku", sku, "quantity", 2))
        );

        var response = http.exchange(
            "/orders", HttpMethod.POST,
            new HttpEntity<>(payload, headers(key)),
            String.class
        );

        assertThat(response.getStatusCode())
            .isEqualTo(HttpStatus.CREATED);
        assertThat(countOrders(key)).isEqualTo(1L);
        assertThat(stockOf(sku)).isEqualTo(5);
        assertThat(countOutbox(key)).isEqualTo(1L);

        BigDecimal amount = jdbc.queryForObject(
            "SELECT total_amount FROM orders WHERE request_key = ?",
            BigDecimal.class, key
        );
        assertThat(amount).isEqualByComparingTo("250000.00");

        Long linkedOutbox = jdbc.queryForObject(
            """
            SELECT COUNT(*)
            FROM outbox_events e
            JOIN orders o ON o.id = e.order_id
            WHERE o.request_key = ?
              AND e.request_key = ?
              AND e.event_type = 'OrderCreated'
            """,
            Long.class, key, key
        );
        assertThat(linkedOutbox).isEqualTo(1L);
    }

    @Test
    void invalidQuantity_createsNoBusinessSideEffects() {
        String sku = newSku();
        String key = newRequestKey();
        seedProduct(sku, 7);

        var payload = Map.of(
            "customerId", "C-001",
            "items", List.of(Map.of("sku", sku, "quantity", 0))
        );

        var response = http.exchange(
            "/orders", HttpMethod.POST,
            new HttpEntity<>(payload, headers(key)),
            String.class
        );

        assertThat(response.getStatusCode())
            .isEqualTo(HttpStatus.BAD_REQUEST);
        assertThat(countOrders(key)).isZero();
        assertThat(countOutbox(key)).isZero();
        assertThat(stockOf(sku)).isEqualTo(7);
    }
}
~~~

**Điều test thực sự chứng minh:** khi dùng schema và hợp đồng giả định, test thành công kiểm tra tồn kho, order và outbox sau request; test invalid kiểm tra không có các thay đổi đó. Cả hai đều đi qua HTTP server và database thật.

**Giới hạn cần nêu rõ:**

1. `app.outbox.publisher.enabled=false` là *test switch giả định*, chỉ dùng nếu dự án hỗ trợ. Mục đích là tách phần ghi outbox khỏi publisher nền để assertion DB ổn định. Test trên **chưa** kiểm chứng Kafka/email.
2. Phải điều chỉnh tên bảng, cột, migration, dữ liệu và HTTP contract theo ứng dụng thật. Đoạn mã là mẫu tích hợp, không phải test có thể chạy độc lập khi thiếu ứng dụng.
3. Mỗi test tạo SKU/request key riêng. Container chỉ tồn tại theo vòng đời lớp test; với lớp test chia sẻ DB cho nhiều nhóm test khác phải có cleanup/schema riêng phù hợp.
4. Với `RANDOM_PORT`, transaction của HTTP request chạy trên luồng/server riêng. Thêm `@Transactional` vào test method không rollback các thay đổi đã commit trong request. Đừng dựa vào test rollback để cô lập side effect trong trường hợp này.
5. Muốn chứng minh cả payload outbox, bổ sung assertion kiểm tra JSON, `eventId` và `orderId` đúng. Hai test trên cũng chưa kiểm chứng rollback khi lỗi xảy ra *giữa* transaction.

## 7. Kiểm chứng tính nguyên tử và điểm commit

Validation test có thể thất bại trước khi bắt đầu transaction, vì vậy nó không phát hiện một bug như “đã ghi đơn và trừ tồn kho nhưng outbox lỗi vẫn giữ lại đơn”.

~~~mermaid
flowchart TD
    A["Bắt đầu transaction"] --> B["INSERT orders"]
    B --> C["UPDATE stock"]
    C --> D["INSERT outbox"]
    D --> E{"Ghi outbox thành công?"}
    E -->|Có| F["COMMIT"]
    E -->|Không| G["ROLLBACK"]
    F --> H["Outbox publisher đọc sự kiện đã commit"]
    G --> I["Không còn order, update stock, outbox"]
~~~

Để xác minh rollback **thật**, gây lỗi có kiểm soát ở `INSERT outbox` **sau khi** service đã thực hiện các lệnh ghi trước đó. Một cách là dùng database constraint/failpoint chỉ tồn tại trong test, rồi thực hiện HTTP request. Đọc trạng thái DB từ một kết nối mới sau khi request kết thúc:

~~~text
Trước request:
  stock(S) = 7
  order(K) = 0
  outbox(K) = 0

Sau lỗi ghi outbox:
  stock(S) = 7
  order(K) = 0
  outbox(K) = 0
  Kafka OrderCreated(K) = không tồn tại sau khi xác nhận nhánh publish bị chặn
~~~

Nếu order còn nhưng outbox bị rollback, transaction boundary sai hoặc có một thao tác ghi chạy ngoài transaction. Nếu event đã publish trước commit rồi DB rollback, consumer có thể thấy một đơn không tồn tại. Đây là lý do cần đưa outbox vào **cùng transaction**, còn publisher chỉ đọc dữ liệu đã commit.

Không nên “chứng minh rollback” bằng cách mock toàn bộ repository. Mock có thể hữu ích để điều khiển lỗi trong test khác, nhưng assertion về atomicity và constraint của database nên dựa vào DB thật ở đúng ranh giới cần xác minh.

## 8. Kiểm tra không có message/email ngoài chủ đích

### 8.1. Kafka record và giới hạn của negative assertion

Trong test có Kafka Testcontainers, publisher cần sử dụng producer thật; test consumer đọc topic test và lọc bằng `eventId` hoặc `requestKey`. Với nhánh hợp lệ, assert topic, key, schema và payload; với nhánh lỗi, cần xác nhận publisher không có outbox tương ứng hoặc nhánh xử lý đã hoàn thành mà không enqueue sự kiện.

Ví dụ, “chưa thấy message sau 200 ms” **không** phải bằng chứng mạnh: publisher có thể đợi một giây trước khi chạy. Để kiểm chứng không có side effect, kết hợp hai tín hiệu:

- **Nguồn:** không tồn tại outbox hoặc job có thể sinh sự kiện cho request đã bị từ chối.
- **Đích:** sau khi mốc xử lý hoàn tất, không quan sát được Kafka record mang correlation ID trong khoảng quan sát hợp lý với hợp đồng.

Không suy rộng từ kết quả test hữu hạn thành bảo đảm “không bao giờ có message”.

### 8.2. HTTP stub để quan sát tác dụng phụ ngoài hệ thống

Có thể thay Email API bằng WireMock để kiểm tra các request gửi ra ngoài mà không gửi email thật:

~~~java
import static com.github.tomakehurst.wiremock.client.WireMock.*;

// Trong fixture đã tạo WireMockServer, ứng dụng đã trỏ email URL về stub.
void assertOneEmail(WireMockServer stub, String eventId) {
    stub.verify(1, postRequestedFor(urlEqualTo("/emails"))
        .withHeader("Idempotency-Key", equalTo(eventId)));
}

void assertNoEmail(WireMockServer stub) {
    stub.verify(0, postRequestedFor(urlEqualTo("/emails")));
}
~~~

Các phương thức trên là ví dụ về **WireMock request journal**; test thực tế phải có dependency WireMock, import `WireMockServer` và bảo đảm mọi đường HTTP outbound của consumer đi qua stub. Trước khi `verify(0, ...)`, phải xác nhận message lỗi/invalid đã bị xử lý xong (hoặc không thể được enqueue). Nếu nhánh hợp lệ xử lý bất đồng bộ, dùng polling có timeout chờ `verify(1, ...)` thành công.

Khi stub trả `503` hoặc timeout, quan sát cả số request retry, trạng thái xử lý và DLQ. Không ghi `SENT` khi nhà cung cấp chưa tiếp nhận yêu cầu theo hợp đồng. HTTP `202` chỉ chứng minh nhà cung cấp đã **nhận yêu cầu**, không chứng minh email được người nhận mở.

### 8.3. Retry, duplicate và giới hạn exactly-once

Một sự cố thực tế: publisher gửi thành công lên Kafka rồi bị dừng trước khi cập nhật outbox thành `PUBLISHED`. Khi khởi động lại, nó có thể phát lại cùng sự kiện. Consumer cũng có thể gọi Email API thành công rồi bị dừng trước khi ghi nhận đã xử lý `eventId`. Do đó, bảng processed event **không tự bảo đảm** email được gửi đúng một lần nếu tác dụng phụ HTTP nằm ngoài transaction.

Nếu Email API hỗ trợ idempotency key, chuyển `eventId` làm khóa và xác minh replay không tạo thêm tác dụng phụ ở phía đích. Nếu không hỗ trợ, phải mô tả rõ mức bảo đảm, chiến lược xử lý trùng hoặc bù trừ. Không khẳng định “exactly once end-to-end” chỉ vì đã dùng outbox và Kafka.

## 9. Ma trận tình huống cần có trong một bộ test

| Mã | Tác động hoặc lỗi | Tác dụng phụ cần có | Tác dụng phụ phải không có | Bằng chứng chính |
| --- | --- | --- | --- | --- |
| SE-01 | Tạo đơn hợp lệ | 1 order, stock giảm đúng, 1 outbox | Bản ghi thừa | PostgreSQL sau commit |
| SE-02 | Quantity = 0 | Lỗi 400 | Order, stock update, outbox, event, email | Response + DB + broker/stub tùy phạm vi |
| SE-03 | SKU không tồn tại | Lỗi nghiệp vụ | Order, outbox, message | DB và broker |
| SE-04 | Thiếu tồn kho | Không thay đổi tồn kho | Stock âm, order mồ côi | DB |
| SE-05 | SQL lỗi khi ghi outbox | Rollback cả order và stock | Partial commit, publish | DB sau lỗi + Kafka |
| SE-06 | Gửi lại cùng request key | Một đơn, stock giảm một lần | Order mới, update stock lần nữa | DB theo request key |
| SE-07 | Hai request tranh SKU cuối | Số đơn được chấp nhận phù hợp stock | Oversell, lost update | DB + concurrent requests |
| SE-08 | Kafka không có sẵn | Outbox còn khả năng retry | Mất outbox, đánh dấu gửi thành công sai | Outbox + broker |
| SE-09 | Crash sau publish trước cập nhật outbox | Retry/replay theo thiết kế | Tác dụng phụ consumer trùng trái hợp đồng | Kafka + consumer + stub |
| SE-10 | Email API trả 503 | Retry/backoff hoặc DLQ | Ghi success giả | HTTP stub + trạng thái |
| SE-11 | Message sai schema | DLQ hoặc xử lý lỗi đúng hợp đồng | Gửi email sai payload | DLQ + HTTP stub |
| SE-12 | Consumer nhận lại eventId | Không sinh nghiệp vụ trùng trái hợp đồng | Thông báo hoặc bút toán thừa | Processed state + stub |

Bộ tối thiểu nên có cặp SE-01/SE-02 để xác minh hai chiều; SE-05 để thử tính nguyên tử; SE-06 để kiểm tra idempotency. Khi module có Kafka/consumer, bổ sung các trường hợp replay và lỗi ngoài hệ thống; tránh chỉ kiểm tra happy path.

## 10. Cô lập dữ liệu và bảo đảm kết quả ổn định trong CI

**Dữ liệu riêng:** mỗi test có `requestKey`, SKU, `eventId`/`correlationId` riêng. Truy vấn theo khóa của test; tránh đếm toàn bảng hoặc `TRUNCATE` trong database dùng chung khi test song song.

**Transaction thật:** giữ PostgreSQL Testcontainers và migration tương ứng; dùng request HTTP qua server thật khi muốn kiểm tra commit/rollback. Đừng lạm dụng rollback tự động của test method vì có thể che các lỗi chỉ xuất hiện tại commit.

**Ranh giới rõ ràng:** test transaction có thể tắt publisher bằng cấu hình test (nếu ứng dụng hỗ trợ) để kiểm tra outbox bền vững; test publisher/consumer khác sẽ dùng Kafka thật. HTTP outbound dùng stub nhưng phải cấu hình HTTP client thật đi qua stub.

**Không phụ thuộc thời gian cố định:** với xử lý bất đồng bộ, dùng Awaitility hoặc cơ chế polling tương đương và deadline hữu hạn. Hãy đợi một **điều kiện nghiệp vụ** như event processed, outbox published, DLQ record xuất hiện; không ngủ tùy ý rồi đếm request.

**Lỗi có kiểm soát:** dùng HTTP stub trả 429/503, Kafka container/broker test hoặc DB constraint/failpoint để kiểm tra retry và rollback. Tránh phụ thuộc vào downtime thật của bên thứ ba. Không gửi thông báo hoặc gọi thanh toán production trong CI.

**Dọn sạch fixture:** container/schema riêng hoặc cleanup có thứ tự khóa ngoại. Reset HTTP stub journal, consumer group/offset/topic test theo quy ước. Nếu test chạy song song, bảo đảm cleanup không xóa dữ liệu của test khác.

### Phân biệt lỗi sản phẩm với lỗi test

| Triệu chứng | Nguyên nhân cần xem xét |
| --- | --- |
| HTTP đúng nhưng stock sai | Transaction/service hoặc logic cập nhật dữ liệu |
| Order có nhưng outbox thiếu | Ranh giới transaction hoặc lỗi ghi outbox |
| Outbox đúng nhưng không thấy Kafka record | Publisher, serializer, topic, broker, retry |
| Kafka record đúng nhưng email sai | Consumer mapping, HTTP client, contract ngoài |
| Test âm tính pass thỉnh thoảng | Kiểm tra quá sớm; publisher chưa chạy; correlation ID chưa lọc |
| Test fail khi CI song song | Fixture/consumer group/topic dùng chung, cleanup chồng chéo |

## 11. Bài tập áp dụng

Một API `POST /payments` nhận lệnh thu tiền. Khi hợp lệ, service ghi `payments`, chuyển `invoices.status` sang `PAID` và ghi `PaymentCaptured` vào outbox trong cùng transaction. Publisher gửi Kafka; consumer gọi Ledger API để hạch toán.

Thiết kế ít nhất bốn trường hợp theo mẫu **Arrange → Act → Expected → Forbidden → Evidence**:

| Trường hợp | Expected | Forbidden |
| --- | --- | --- |
| Thu tiền hợp lệ | Một payment, invoice PAID, một outbox liên quan | Payment hoặc outbox thứ hai |
| Invoice không tồn tại | Trả lỗi theo contract | Payment, thay đổi invoice, event Ledger |
| Ghi outbox lỗi | Rollback payment và invoice | Invoice PAID nhưng không có event |
| Consumer replay `PaymentCaptured` | Trạng thái xử lý nhất quán | Hai bút toán Ledger cho cùng payment nếu hợp đồng cấm |

Câu hỏi mở rộng: nếu Ledger API trả HTTP 202 rồi consumer bị crash trước khi ghi trạng thái xử lý, test nào có thể chứng minh không hạch toán trùng? Hãy xét hợp đồng idempotency và cơ chế tra cứu trạng thái của Ledger; không tự giả định ngoài những gì quan sát được.

## 12. Checklist hoàn thành thiết kế test

- [ ] Đã phân loại tác dụng phụ tại DB, transaction, broker, HTTP ngoài và job nền.
- [ ] Mỗi tình huống có rõ **phải có**, **không được có** và điều kiện được phép.
- [ ] Assertion khẳng định số lượng, giá trị, liên kết và thời điểm sau commit.
- [ ] Input invalid và lỗi nghiệp vụ không gây side effect ngoài hợp đồng.
- [ ] Có tình huống lỗi giữa transaction để kiểm chứng rollback thật.
- [ ] Có test idempotency với request key và replay cùng eventId.
- [ ] Tác dụng phụ Kafka/HTTP được quan sát bằng broker thật hoặc HTTP stub phù hợp.
- [ ] Negative assertion chỉ được đưa ra sau một mốc hoàn thành đủ mạnh.
- [ ] Fixture và định danh được cô lập để chạy ổn định trong CI.
- [ ] Test không gọi dịch vụ thật gây chi phí hoặc gửi thông báo ngoài chủ đích.

Một bài integration test tốt vừa xác minh **tác dụng phụ cần thiết được tạo đúng**, vừa xác minh **tác dụng phụ bị cấm không xuất hiện trong phạm vi đã kiểm soát**. Định nghĩa ranh giới, transaction, định danh và điểm quan sát chính xác sẽ giúp phát hiện lỗi mà chỉ kiểm tra response hoặc mock invocation không thể phát hiện.
