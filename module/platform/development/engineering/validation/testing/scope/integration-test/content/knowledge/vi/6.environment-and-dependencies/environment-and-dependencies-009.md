# Dọn tài nguyên sau khi test thành công, thất bại hoặc bị hủy

## 1. Tại sao cleanup là một phần của hợp đồng integration test?

Một integration test không chỉ gọi phương thức Java. Nó có thể khởi động Spring `ApplicationContext`, mở connection pool, tạo PostgreSQL container, ghi dữ liệu, publish Kafka message, đăng ký consumer group, dựng HTTP stub, tạo file tạm và kích hoạt background job. Nếu những tài nguyên này không được thu hồi hoặc cô lập đúng, **một test đã kết thúc vẫn có thể làm sai kết quả của test tiếp theo**.

Ví dụ, test tạo đơn hàng gửi `POST /orders`, ghi `orders` và `outbox_events`. Test bị fail ở assertion cuối nhưng dữ liệu đã commit. Nếu chỉ dọn dữ liệu khi test pass, lần chạy sau có thể gặp lỗi unique constraint; nếu xóa toàn bộ bảng dùng chung, nó có thể xóa luôn fixture của test song song. Nếu pipeline bị hủy giữa chừng, các callback teardown trong JVM có thể không kịp chạy.

Chủ đề **“Dọn tài nguyên sau khi test thành công, thất bại hoặc bị hủy”** thuộc chương **Môi trường và dependency** của mô-đun **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**. Mục tiêu là thiết kế bộ kiểm thử tích hợp giữa API, service, database, messaging và phụ thuộc ngoài bằng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu, để kết quả ổn định trong CI.

Kết thúc bài học, bạn có thể:

1. Phân loại tài nguyên theo phạm vi sở hữu: một thao tác, một test method, một test class, một test suite hoặc một CI job.
2. Chọn đúng điểm cleanup cho khi test **pass**, **fail**, **aborted** và **bị hủy đột ngột**.
3. Dùng `try-with-resources`, JUnit lifecycle callbacks, Testcontainers và cleanup độc lập ở CI đúng vai trò.
4. Dọn dữ liệu PostgreSQL, Kafka, HTTP stub, file tạm và tác vụ nền mà không ảnh hưởng test chạy song song.
5. Thiết kế cleanup có thể chạy lại, có giới hạn thời gian và báo lỗi rõ ràng.

## 2. Phân biệt tài nguyên, trạng thái và quyền sở hữu

Không phải mọi trạng thái cần được “xóa sạch”. Cần biết **ai tạo**, **ai dùng** và **ai chịu trách nhiệm thu hồi**.

| Loại tài nguyên/trạng thái | Ví dụ | Chủ sở hữu hợp lý | Thời điểm thu hồi |
| --- | --- | --- | --- |
| Tài nguyên trong một thao tác | `Connection` tự mở, stream, HTTP response | Đoạn code mở tài nguyên | Kết thúc scope bằng `try-with-resources` |
| Fixture của một test | SKU, order, idempotency key, file đầu vào | Test method hoặc fixture object | `@AfterEach` / `close()` sau assertion |
| Stub dành riêng cho một test | WireMock server, request journal | Test method/extension | Sau khi xử lý bất đồng bộ hoàn tất |
| Container theo class | PostgreSQL hoặc Kafka `@Container` static | JUnit/Testcontainers extension | Sau các test của class |
| Container dùng chung trong JVM | PostgreSQL test suite dùng chung | Suite harness | Khi JVM test hoàn tất |
| Tài nguyên của CI job | Namespace tạm, cloud DB tạm, bucket test riêng | CI job có nhãn/quyền sở hữu | `finally`/cleanup job; TTL khi job bị kill |
| Dữ liệu dùng chung có chủ đích | Migration, bảng danh mục bất biến | Fixture nền hoặc môi trường test | Theo vòng đời môi trường, không xóa từ từng test |
| Background worker | Outbox publisher, Kafka consumer, scheduler | Spring context hoặc test harness | Dừng hoặc quiesce trước khi dọn dependency |

**Nguyên tắc sở hữu:** thành phần tạo tài nguyên phải định nghĩa rõ cách thu hồi và các thành phần dùng tài nguyên không được kết thúc vòng đời của nó quá sớm. Nếu nhiều test dùng chung PostgreSQL container, một test không được gọi `stop()` làm đứt datasource của các test khác.

### Điều gì được xem là “sạch”?

Một lần cleanup thành công không nhất thiết có nghĩa mọi bảng đều rỗng. Điều cần bảo đảm là:

- Không còn fixture do test sở hữu gây ảnh hưởng về sau, hoặc fixture được cô lập trong một môi trường sẽ bị loại bỏ trọn vẹn.
- Không còn task/consumer dùng tài nguyên sắp bị hủy.
- Không còn request journal, offset hoặc state của stub làm nhiễm assertion của test khác.
- Connection, stream, socket, thread và container được đóng trong vòng đời đúng.
- Cleanup thất bại được báo cáo, có dấu vết để tìm tài nguyên còn sót.

Đối với môi trường dùng chung và chạy song song, “sạch” nên hiểu là **không để lại ảnh hưởng vượt khỏi namespace của test**; lệnh `TRUNCATE` toàn bộ bảng có thể phá vỡ yêu cầu này.

## 3. Bốn đường kết thúc test và mức bảo đảm cleanup

| Kết quả chạy | Ví dụ | Cơ chế thường chạy được | Giới hạn |
| --- | --- | --- | --- |
| **Pass** | Mọi assertion đạt | `finally`, `AutoCloseable.close()`, `@AfterEach`, `@AfterAll`, extension teardown | Cleanup vẫn có thể thất bại và làm kết quả test không đạt |
| **Fail** | `AssertionError`, exception từ API/test | Các callback teardown do JUnit quản lý và scope `finally` vẫn chạy khi stack unwind bình thường | Không được che mất lỗi gốc; không được xóa nhầm dữ liệu khác |
| **Aborted** | JUnit `Assumptions.assumeTrue(...)` không thỏa | JUnit thông thường vẫn thực hiện callback `@AfterEach` cho test đã bắt đầu | Chỉ bảo đảm trong vòng đời mà test engine còn điều khiển được |
| **Bị hủy đột ngột** | CI kill JVM, máy tắt, OOM, container runtime mất kết nối | Cơ chế cleanup ngoài tiến trình, TTL, resource lease, cleanup job | `@AfterEach`, `finally` và JVM shutdown hook **không được bảo đảm chạy** |

Phân biệt “aborted” theo JUnit với “bị hủy” theo hạ tầng là quan trọng. `TestAbortedException` được JUnit xử lý như một kết quả test. Ngược lại, nếu runner bị kết thúc cưỡng bức hoặc host ngừng hoạt động, JUnit không còn khả năng gọi callback Java.

Không nên tuyên bố `@AfterEach` chạy “trong mọi tình huống”. Nó là cơ chế chính cho đường kết thúc thông thường, **không thay thế** thiết kế thu hồi tài nguyên ở lớp CI/hạ tầng.

### Sơ đồ vòng đời

~~~mermaid
flowchart TD
    A["Tạo môi trường test"] --> B["Tạo fixture và tài nguyên"]
    B --> C["Chạy SUT / assertion"]
    C --> D{"JUnit vẫn kiểm soát?"}
    D -->|"Pass, fail, aborted"| E["finally / close / @AfterEach"]
    E --> F["@AfterAll / extension dừng container theo scope"]
    F --> G["Thu hồi hoàn tất hoặc báo lỗi teardown"]
    D -->|"Runner/host bị kill"| H["Không trông đợi Java callback"]
    H --> I["CI cleanup job / lease / TTL / janitor"]
    I --> G
~~~

## 4. Dọn tài nguyên theo đúng thứ tự phụ thuộc

Các tài nguyên thường phụ thuộc lẫn nhau. Đóng PostgreSQL trước khi consumer hoàn tất ghi trạng thái xử lý có thể tạo thêm lỗi. Dọn outbox trước khi publisher đang poll có thể khiến test khác đọc sai.

Thứ tự đề xuất với một integration test có Spring Boot + PostgreSQL + Kafka + Email HTTP stub:

1. **Ngăn phát sinh tác vụ mới** trong phạm vi test: dừng kích hoạt publisher, scheduler hoặc producer do test sở hữu.
2. **Chờ công việc đang chạy hoàn tất** hoặc chủ động cancel và xác nhận worker đã dừng, với deadline hữu hạn.
3. **Kiểm tra và chụp bằng chứng** cần thiết: HTTP requests, Kafka records, trạng thái DB, DLQ; đừng xóa dữ liệu trước assertion cuối.
4. **Thu hồi fixture theo quan hệ phụ thuộc**: bản ghi con trước bản ghi cha, subscription/consumer trước khi xóa topic, stub journal sau khi hết request.
5. **Đóng client và tài nguyên runtime**: consumer/producer, HTTP client, file stream, socket.
6. **Dừng container theo vòng đời đã khai báo**, thường để Testcontainers/JUnit extension thực hiện.
7. **Thu hồi môi trường của job** bằng cleanup ngoài JVM nếu test process dừng bất thường.

Trong hệ thống bất đồng bộ, “ngăn phát sinh tác vụ mới” có thể đòi hỏi test switch, cơ chế drain queue hoặc tách container/topic/namespace; không phải ứng dụng nào cũng hỗ trợ trực tiếp. Khi không kiểm soát được tác vụ nền, dùng môi trường test riêng để xóa cả môi trường sau khi tác vụ kết thúc.

## 5. JUnit: cleanup trên đường pass, fail và aborted

### 5.1. Chọn callback theo phạm vi

| Công cụ | Phạm vi và hành vi | Trường hợp nên dùng |
| --- | --- | --- |
| `try-with-resources` | `AutoCloseable.close()` khi thoát khỏi block bình thường hoặc do exception | Connection tự mở, stream, client cục bộ |
| `try/finally` | `finally` khi stack được unwind bình thường | Thu hồi resource không implement `AutoCloseable` |
| `@BeforeEach` | Tạo fixture trước test method | Khởi tạo dữ liệu/ID riêng |
| `@AfterEach` | Teardown sau mỗi method dưới sự quản lý JUnit | Dọn row, reset stub, giải phóng tài nguyên của method |
| `@BeforeAll` / `@AfterAll` | Mở/đóng tài nguyên chung theo class | Server stub/class-scoped resource |
| JUnit extension `BeforeEachCallback` / `AfterEachCallback` | Đóng gói lifecycle dùng lại cho nhiều lớp | Harness phức tạp cần một chính sách teardown chung |
| `@TempDir` | JUnit cung cấp thư mục tạm theo scope được hỗ trợ | File fixture thay vì tự quản lý đường dẫn toàn cục |

**Không dùng thứ tự test để cleanup hộ nhau.** Một method phải chạy riêng được, bất kể `@TestMethodOrder` hoặc test khác có chạy trước hay không.

### 5.2. Mẫu try-with-resources cho tài nguyên ngắn hạn

~~~java
@Test
void readsFixtureWithoutLeakingStreams(@TempDir Path tempDir)
        throws IOException {
    Path fixture = tempDir.resolve("payload.json");
    Files.writeString(fixture, "{\"orderId\":\"O-1\"}");

    try (InputStream input = Files.newInputStream(fixture)) {
        String payload = new String(input.readAllBytes(), StandardCharsets.UTF_8);
        assertThat(payload).contains("O-1");
    }
    // InputStream được đóng cả khi assertion ném exception.
    // JUnit quản lý việc dọn @TempDir theo cấu hình lifecycle.
}
~~~

Với `AutoCloseable`, nếu cả phần thân và `close()` đều ném exception, Java giữ exception chính và gắn exception đóng tài nguyên dưới dạng *suppressed exception*. Điều này giúp không đánh mất ngữ cảnh lỗi gốc. Không nên bắt mọi exception của cleanup rồi bỏ qua mà không ghi nhận.

### 5.3. Ví dụ tích hợp Spring Boot, PostgreSQL Testcontainers và @AfterEach

Giả sử ứng dụng có `POST /orders` và migration tạo:

- `products(sku, unit_price, available_qty)`;
- `orders(id, request_key, total_amount, ...)`;
- `outbox_events(id, order_id, request_key, event_type, ...)`.

Bài test dưới đây chứng minh **fixture được thu hồi cả khi assertion thất bại** trong điều kiện JUnit còn điều khiển execution. Dữ liệu do test tạo có `sku` và `requestKey` riêng. Một property giả định tắt outbox publisher để không còn background job đọc dữ liệu đang dọn; trong dự án thật phải dùng đúng cơ chế cấu hình của ứng dụng.

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.math.BigDecimal;
import java.util.List;
import java.util.Map;
import java.util.UUID;

import org.junit.jupiter.api.AfterEach;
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
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
    properties = "app.outbox.publisher.enabled=false"
)
class OrderCleanupIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void datasource(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired JdbcTemplate jdbc;
    @Autowired TestRestTemplate http;

    private String sku;
    private String requestKey;

    @BeforeEach
    void setUpFixture() {
        sku = "SKU-" + UUID.randomUUID();
        requestKey = "req-" + UUID.randomUUID();

        jdbc.update(
            "INSERT INTO products(sku, unit_price, available_qty) " +
            "VALUES (?, ?, ?)",
            sku, new BigDecimal("125000.00"), 7
        );
    }

    @Test
    void createsOrderAndOutbox() {
        var headers = new HttpHeaders();
        headers.set("Idempotency-Key", requestKey);

        var payload = Map.of(
            "customerId", "C-001",
            "items", List.of(Map.of("sku", sku, "quantity", 2))
        );

        var response = http.exchange(
            "/orders", HttpMethod.POST,
            new HttpEntity<>(payload, headers), String.class
        );

        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.CREATED);

        Long count = jdbc.queryForObject(
            "SELECT COUNT(*) FROM orders WHERE request_key = ?",
            Long.class, requestKey
        );
        assertThat(count).isEqualTo(1L);
    }

    @AfterEach
    void removeOwnedFixture() {
        // Chỉ xóa dữ liệu của test hiện tại, theo thứ tự khóa ngoại.
        // Lệnh DELETE theo key không lỗi nếu row chưa được tạo.
        if (requestKey != null) {
            jdbc.update(
                "DELETE FROM outbox_events WHERE request_key = ?",
                requestKey
            );
            jdbc.update(
                "DELETE FROM orders WHERE request_key = ?",
                requestKey
            );
        }
        if (sku != null) {
            jdbc.update("DELETE FROM products WHERE sku = ?", sku);
        }
    }
}
~~~

**Điều cần hiểu từ ví dụ:**

- `@AfterEach` được JUnit gọi theo đường kết thúc bình thường kể cả khi một assertion trong `createsOrderAndOutbox` fail. Phần dọn chạy sau khi test method kết thúc.
- Nếu `@BeforeEach` gặp lỗi khi chèn fixture sau khi đã sinh `sku` và `requestKey`, teardown vẫn có thể dọn dữ liệu đã được tạo trong các trường hợp JUnit quản lý được lifecycle; việc `DELETE` không thấy row là an toàn.
- `@Container` static để Testcontainers extension quản lý PostgreSQL theo vòng đời class. `@DirtiesContext(AFTER_CLASS)` giúp tránh cached Spring context giữ datasource trỏ tới container đã dừng khi các class khác có thể tái sử dụng cấu hình context; cần đánh giá thêm chiến lược context/container ở suite thực.
- Property `app.outbox.publisher.enabled=false` là **giả định** phục vụ ví dụ, không phải thuộc tính chuẩn của Spring Boot. Nếu không có, cần kiểm soát job nền bằng cơ chế thực tế.
- Tránh `@Transactional` trên test method như một giải pháp dọn dữ liệu khi dùng `RANDOM_PORT`: transaction của request HTTP chạy trong server thread khác nên đã commit độc lập.
- Tên bảng, cột và HTTP contract là giả định minh họa; phải chỉnh cho migration thực. Ví dụ tập trung vào lifecycle và DB cleanup, chưa xác minh broker/email.

**Cảnh báo về cleanup thất bại:** nếu database không còn kết nối khi `@AfterEach` chạy, câu lệnh DELETE có thể fail. Đó là lỗi teardown cần được báo cáo; nó không được biến thành thông báo “test pass”. Nếu fixture tạo nhiều resource độc lập, nên có cơ chế thử dọn từng resource và tổng hợp lỗi để một lỗi đầu tiên không làm bỏ hết các bước còn lại.

## 6. Cleanup dữ liệu PostgreSQL có an toàn khi chạy cả suite?

### 6.1. Tránh reset toàn bảng trong môi trường dùng chung

Một phương pháp dễ viết nhưng nguy hiểm khi chạy song song:

~~~sql
-- Không phù hợp nếu hai test dùng chung database/schema.
TRUNCATE TABLE outbox_events, orders, products RESTART IDENTITY CASCADE;
~~~

Lệnh này có thể xóa dữ liệu test khác vừa tạo, reset sequence và tạo kết quả thất thường. Nó chỉ thích hợp khi test **sở hữu riêng toàn bộ database/schema**, không có consumer hoặc test khác đang sử dụng.

Thay vào đó, chọn một trong các cách:

| Chiến lược | Lợi ích | Điều kiện sử dụng |
| --- | --- | --- |
| Request key/SKU duy nhất + DELETE theo khóa | Nhẹ, dễ áp dụng cho nhiều test | Tất cả row cần có dấu vết sở hữu; xử lý đúng FK |
| Schema riêng cho từng test/class | Dữ liệu tách rõ khi chạy song song | Migration và datasource phải hỗ trợ schema riêng |
| PostgreSQL container riêng | Cô lập mạnh, có thể loại bỏ toàn bộ trạng thái | Chi phí startup/memory cao hơn |
| Transaction test rollback | Nhanh cho test repository/service trong cùng transaction | Không thể rollback transaction của request HTTP chạy thread khác |
| Ephemeral database theo CI job | Cô lập cả suite khỏi job khác | Có cơ chế hủy và dọn khi job bị cancel |

### 6.2. Đảm bảo cleanup không che lỗi nghiệp vụ

Cleanup là một bước có thể thất bại; báo cáo cần thể hiện **lỗi test gốc** lẫn **lỗi teardown**. Không viết:

~~~java
@AfterEach
void cleanup() {
    try {
        jdbc.update("DELETE FROM orders");
    } catch (Exception ignored) {
        // Sai: nuốt lỗi và xóa toàn bảng.
    }
}
~~~

Bên cạnh rủi ro xóa dữ liệu ngoài phạm vi, việc bỏ qua exception làm suite trông “xanh” trong khi trạng thái còn sót. Nên log theo correlation ID, nêu tài nguyên nào chưa dọn được và để JUnit đánh dấu teardown không thành công. Trong CI, môi trường riêng theo job có thể được thu hồi ở lớp ngoài ngay cả khi cleanup bên trong fail.

### 6.3. Đảm bảo dữ liệu đã commit trước khi dọn

Khi gọi HTTP qua `RANDOM_PORT`, request chạy trong thread/server độc lập. Đọc trạng thái DB sau khi nhận response và chỉ cleanup sau các assertion; nếu có consumer hoặc scheduler đang sử dụng row đó, trước tiên phải quiesce/dừng task tương ứng.

Một số transaction có trigger, outbox publisher hoặc after-commit callback làm phát sinh tác vụ sau response. Do đó chỉ chờ response có thể chưa đủ để xóa fixture an toàn nếu ứng dụng còn xử lý bất đồng bộ. Chọn mốc hoàn thành phù hợp với luồng thực.

## 7. Cleanup Kafka, consumer group và message bất đồng bộ

Kafka làm bài toán cleanup khó hơn một bảng database vì record có thể còn tồn tại theo retention ngay cả khi test đã kết thúc.

| Tài nguyên Kafka | Việc cần làm | Sai lầm phổ biến |
| --- | --- | --- |
| `KafkaConsumer` test | `close()` trong scope/teardown; bảo đảm không còn poll | Để thread poll chạy sau khi topic/DB bị dọn |
| `KafkaProducer` test | `flush()` khi cần ghi nhận kết quả, sau đó `close()` | Đóng trước khi kiểm tra ACK hoặc bỏ mặc callback |
| Topic test | Dùng topic riêng; xóa nếu test sở hữu và broker cho phép | Xóa topic dùng chung hoặc cho rằng delete hoàn tất ngay |
| Consumer group | Dùng group ID riêng theo test hoặc scenario | Tái sử dụng group đã commit offset, bỏ lỡ record |
| Kafka records | Filter bằng `eventId`/`correlationId`; dùng retention/topic cô lập | Cố “xóa từng record” khỏi log để reset test |
| Outbox publisher | Dừng quét hoặc chờ hoàn tất xử lý trước khi cleanup DB | Publisher đọc row sau khi test đã xóa |
| DLQ | Assert và dọn/loại bỏ cùng namespace test | Message của test cũ ảnh hưởng test retry |

**Kafka không giống bảng SQL:** không nên dựa vào giả định có thể xóa một record riêng sau test. Thực tế thường cô lập theo topic/group/correlation ID, đóng client và để topic/container hết vòng đời; xóa topic (nếu có) có thể bất đồng bộ và phụ thuộc broker configuration.

Ví dụ ý tưởng:

~~~java
String eventId = UUID.randomUUID().toString();
String consumerGroup = "it-" + UUID.randomUUID();

try (KafkaConsumer<String, String> consumer = new KafkaConsumer<>(props)) {
    consumer.subscribe(List.of("orders-test-topic"));
    // Chờ partition assignment có timeout, publish eventId,
    // poll theo deadline, assert đúng record và payload.
}
// Consumer được close kể cả khi assertion ném exception.
~~~

Nếu đang có Spring Kafka listener tự chạy, đóng một `KafkaConsumer` do test tạo **không dừng listener của ứng dụng**. Phải quản lý listener container/scheduler theo vòng đời application context hoặc cấu hình test riêng. Khi test tắt listener để kiểm tra producer, test khác phải cấu hình bật listener và kiểm tra hành vi consumer.

## 8. Cleanup HTTP stub, request journal và phụ thuộc ngoài

WireMock hoặc HTTP stub tương đương có hai dạng trạng thái: **server/socket** và **request journal/scenario state**.

- Nếu stub tạo riêng cho từng method, dừng stub sau khi request/assertion hoàn tất.
- Nếu stub dùng chung theo class, reset request journal và scenario state ở thời điểm không còn request của test trước; tránh reset chung khi các test đang chạy song song.
- Nếu cần parallel, dùng stub instance/port riêng hoặc filter request theo `eventId`/`Idempotency-Key` để không đếm request của test khác.
- Stub phải thay thế đúng URL thực sự được HTTP client dùng; một test dọn stub thành công không chứng minh ứng dụng không gọi nhầm API production.

Ví dụ khi stub **không bị dùng song song**:

~~~java
@BeforeEach
void resetStub() {
    wireMock.resetAll();
}

@AfterEach
void cleanupStubState() {
    // Sau khi consumer đã hoàn tất hoặc bị dừng có kiểm soát.
    wireMock.resetAll();
}
~~~

`resetAll()` đặt lại cả stub mappings và request journal; nếu mappings cố định dùng chung theo class thì cần đăng ký lại tại `@BeforeEach` hoặc chỉ reset đúng phần state cần thiết. Chọn API reset cụ thể theo phiên bản WireMock đang dùng; không reset mappings đang được test khác cần sử dụng.

Đối với hệ thống ngoài thật (ví dụ một sandbox của Email API), chỉ cleanup được tài nguyên nếu nhà cung cấp hỗ trợ xóa hoặc có TTL; không nên gửi yêu cầu thật chỉ để kiểm tra tích hợp hằng ngày. Với các test PR, dùng HTTP stub để tránh tác dụng phụ không cần thiết.

## 9. Test bị hủy: chiến lược thu hồi ngoài JVM

### 9.1. Vì sao @AfterEach không đủ?

Khi CI cancel job, hệ thống có thể gửi tín hiệu kết thúc mềm trước khi kill tiến trình; nhưng thời gian grace, child process và quyền nhận tín hiệu khác nhau theo runner. Khi JVM bị kill cưỡng bức, máy mất điện hoặc container runtime ngừng, **không có bảo đảm** callback Java hay JVM shutdown hook được chạy.

Với Testcontainers, cơ chế quản lý vòng đời container giúp giải phóng container do test tạo trong nhiều tình huống. Tuy nhiên không nên phụ thuộc tuyệt đối vào teardown của tiến trình test để thu hồi mọi tài nguyên khi Docker host, runner hoặc cơ chế cleanup gặp sự cố. Ngoài ra, Testcontainers không quản lý hộ database/schema hoặc tài nguyên cloud bên ngoài Docker.

### 9.2. Thiết kế hai lớp cleanup

~~~mermaid
flowchart TB
    A["CI job bắt đầu"] --> B["Tạo runId / namespace riêng"]
    B --> C["Khởi tạo PostgreSQL / Kafka / HTTP stub"]
    C --> D["JUnit test"]
    D --> E{"Tiến trình còn điều khiển được?"}
    E -->|"Có"| F["JUnit teardown + try/finally"]
    E -->|"Không"| G["Cleanup ngoài tiến trình"]
    F --> H["CI post-job cleanup"]
    G --> I["TTL / lease / janitor"]
    H --> I
    I --> J["Dọn tài nguyên cùng runId còn sót"]
~~~

Một thiết kế bền vững cho CI thường có:

1. **Run ID duy nhất** cho job, được dùng trong tên database/schema/topic/namespace hoặc metadata/labels của resource.
2. **Teardown tại nơi tạo** tài nguyên: JUnit/JVM đóng object và container trên đường kết thúc thông thường.
3. **Cleanup job hoặc bước cuối** của CI cố gắng chạy dù bước test fail; nếu runner còn hoạt động, nó xóa resource gắn với run ID.
4. **TTL/lease/janitor độc lập** thu hồi môi trường test quá hạn kể cả khi runner biến mất, với quyền hạn chỉ giới hạn trên tài nguyên test.
5. **Theo dõi cleanup failure** bằng log/metrics hoặc danh sách resource còn sót để điều tra.

Không suy diễn rằng một `finally` trong file cấu hình CI luôn chạy nếu runner/host chết. TTL/lease hoặc job dọn độc lập là phương án xử lý khoảng trống đó. Với container Testcontainers cục bộ, cần hiểu cơ chế dọn của Docker/runner và chính sách runner ephemeral; với tài nguyên cloud, cần cơ chế thu hồi riêng theo provider.

### 9.3. Không nhầm cleanup với việc bỏ qua lỗi

Nếu test fail, CI cần giữ exit status/report là thất bại; cleanup được phép chạy sau đó. Không sửa pipeline thành “luôn xanh” chỉ vì cleanup thành công. Ngược lại, nếu test pass nhưng cleanup thất bại, đó vẫn là vấn đề hạ tầng/test harness cần được báo cáo hoặc cảnh báo theo mức độ ảnh hưởng.

Tài nguyên có chi phí hoặc ảnh hưởng ngoài phạm vi test cần được gắn nhãn chính xác để có thể thu hồi, nhưng lệnh xóa chỉ nhắm vào namespace mà **chính job** sở hữu. Không dùng cleanup job để quét/xóa resource sản xuất hoặc môi trường dùng chung ngoài quyền sở hữu của job.

## 10. Cleanup phải idempotent và chịu được lỗi giữa chừng

Một cleanup tốt có thể chạy lần thứ hai mà không gây hại, vì teardown bên trong và janitor bên ngoài có thể cùng gặp một resource.

Ví dụ, thao tác `DELETE FROM ... WHERE request_key = ?` trả về 0 row khi dữ liệu đã được dọn thường là kết quả hợp lệ. Với container/topic/namespace, kiểm tra “không tồn tại” và không coi đó là thất bại; nhưng phải giới hạn resource theo ID/owner rõ ràng.

Cần lưu ý:

- **Tính idempotent:** chạy lại không thay đổi resource của người khác; resource đã vắng mặt được xem là hoàn tất.
- **Thứ tự phụ thuộc:** đóng consumer và dừng tác vụ nền trước khi xóa DB hoặc topic mà chúng đang dùng.
- **Deadline:** không chờ vô hạn khi broker/DB đang hỏng; chặn trên thời gian cleanup.
- **Thử hết các resource độc lập:** nếu dọn DB thất bại, vẫn thử đóng HTTP stub hoặc file handles; tổng hợp lỗi cleanup.
- **Giữ lỗi gốc:** trong report nên có lỗi test và lỗi cleanup; tránh exception teardown che khuất nguyên nhân test thất bại.
- **Không sửa dữ liệu ngoài phạm vi:** không `DROP DATABASE` nếu database là môi trường shared, kể cả khi test fail.

### Lược đồ quản lý ownership

~~~text
CI runId = ci-4821
  |-- Spring test JVM
      |-- Test method requestKey = order-a7f...
      |    |-- product SKU = SKU-a7f...
      |    |-- order/outbox WHERE request_key = ...
      |    |-- HTTP stub requests WHERE X-Correlation-ID = ...
      |-- Test class
      |    |-- PostgreSQL container / Kafka container
      |-- Test suite
           |-- Spring ApplicationContext(s)
  |-- CI-owned namespace = test-ci-4821
  |-- cleanup job or TTL janitor owns fallback deletion
~~~

Sơ đồ này là **mô hình trách nhiệm**, không bắt buộc mọi dự án phải tạo đủ từng lớp. Điều quan trọng là tài nguyên nào cũng có owner, scope và cơ chế thu hồi tương ứng.

## 11. Race condition và async: đợi đúng mốc trước khi dọn

Một nguyên nhân flaky test thường gặp là **teardown cạnh tranh với tác vụ nền**.

Diễn tiến có lỗi:

~~~mermaid
sequenceDiagram
    participant T as JUnit Test
    participant S as OrderService
    participant P as OutboxPublisher
    participant DB as PostgreSQL
    T->>S: POST /orders
    S->>DB: Commit order + outbox
    S-->>T: 201
    T->>DB: DELETE fixture
    P->>DB: SELECT pending outbox
    DB-->>P: Không có dữ liệu / FK lỗi
    Note over T,P: Cleanup bắt đầu trước khi async hoàn tất
~~~

Để tránh lỗi này, một trong các cách:

- Trong test chỉ kiểm tra DB transaction, **tắt publisher** bằng test profile nếu có và kiểm tra outbox đã commit trước khi xóa.
- Trong test publisher/consumer, **đợi trạng thái hoàn thành** (`PUBLISHED`, `PROCESSED`, DLQ hay HTTP stub request) bằng polling có timeout rồi mới teardown.
- Dùng **container/database/topic riêng** cho test và đóng toàn bộ ứng dụng/consumer trước khi hủy môi trường.
- Với tác vụ không thể hủy, ghi rõ phạm vi sở hữu và để môi trường ephemeral bị loại bỏ như một đơn vị sau khi luồng nền kết thúc.

Không lấy `Thread.sleep(2000)` làm điều kiện hoàn thành. CI có thể nhanh hoặc chậm hơn nhiều lần. “Không có message trong 2 giây” không chứng minh sự kiện sẽ không xuất hiện muộn hơn.

## 12. Các lỗi cleanup thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân khả dĩ | Hướng xử lý |
| --- | --- | --- |
| Test riêng xanh, suite fail vì dữ liệu trùng | Fixture không được dọn hoặc ID cố định | Sinh ID riêng; cleanup theo key, tránh count toàn bảng |
| `Connection refused` ở class tiếp theo | Container class-scoped đã stop nhưng Spring context cached còn datasource cũ | Đồng bộ vòng đời context/container; tách context hoặc dùng harness chung |
| Fail sau `@AfterEach` | Foreign key, background worker hoặc DB đã dừng | Dọn theo FK; quiesce worker; kiểm tra thứ tự teardown |
| WireMock thấy nhiều request | Request journal dùng chung chưa reset | Reset đúng lúc hoặc lọc theo eventId/stub riêng |
| Kafka consumer đọc record cũ | Topic/group/offset tái sử dụng | Group và correlation ID riêng, quản lý offset rõ |
| CI có container/resource mồ côi | Runner kill, teardown không chạy hoặc lỗi cleanup | Job cleanup + lease/TTL + phát hiện resource còn sót |
| Cleanup xóa dữ liệu test khác | `TRUNCATE`/`resetAll` dùng chung khi parallel | Phân vùng resource hoặc tuần tự hóa test cần reset toàn cục |
| Test fail nhưng log không thấy lỗi ban đầu | Exception trong cleanup che lỗi gốc | Giữ test report cả lỗi chính và teardown, tổng hợp suppressed failures |
| Test bị timeout và sau đó còn ghi DB | Background task chưa dừng dù test method kết thúc | Quản lý lifecycle/interrupt/đợi dừng trước cleanup |
| Dữ liệu test tích lũy, suite chậm dần | Chỉ dựa vào UUID mà không thu hồi container/dataset | TTL, cleanup theo owner và kiểm tra vòng đời môi trường |

## 13. Bài tập thực hành

Một hệ thống thanh toán có `POST /payments`, PostgreSQL `payments` + `outbox_events`, Kafka topic `payment-captured` và consumer gọi HTTP Ledger API. Bộ test dùng một PostgreSQL container cho cả suite, Kafka container theo class và HTTP stub dùng chung.

**Tình huống A:** một test fail sau khi `payments` đã commit.  
**Tình huống B:** một test bị JUnit abort bởi `assumeTrue(false)` sau khi tạo fixture.  
**Tình huống C:** CI job bị cancel khi consumer đang poll Kafka.  
**Tình huống D:** hai test chạy song song đều muốn reset HTTP stub.

Hãy viết cho mỗi tình huống:

1. Ai sở hữu từng resource và fixture?
2. Cơ chế teardown nào có thể chạy, cơ chế nào không được bảo đảm?
3. Thứ tự dừng worker, xác minh tác dụng phụ, xóa fixture và đóng tài nguyên ra sao?
4. Cần correlation ID, namespace hoặc TTL nào để không đụng test khác?

**Gợi ý thiết kế:**

| Tình huống | Phương án phù hợp |
| --- | --- |
| A — assertion fail | `@AfterEach` dọn row theo request key, đóng local resources; JUnit báo test failure dù cleanup thành công |
| B — JUnit aborted | `@AfterEach` vẫn dọn fixture khi engine kiểm soát lifecycle; dùng cleanup idempotent vì fixture có thể chưa tạo đủ |
| C — CI cancel/kill | Ngăn/đóng worker khi có cơ hội; tài nguyên theo job run ID và cleanup ngoài JVM/TTL thu hồi phần còn sót |
| D — parallel stub | Mỗi test dùng stub riêng hoặc lọc request theo correlation ID; không `resetAll` trên stub đang được test khác dùng |

Mở rộng: thiết kế một test fault injection làm `@AfterEach` thất bại khi database mất kết nối. Hãy mô tả report kỳ vọng và cơ chế thu hồi DB ở mức container/job sau đó.

## 14. Checklist trước khi đưa integration test vào CI

- [ ] Mỗi resource có owner, scope, cơ chế dọn và thời điểm kết thúc rõ ràng.
- [ ] Test fixture được dọn ngay cả khi assertion thất bại hoặc test aborted trong vòng đời JUnit.
- [ ] `try-with-resources` hoặc `finally` đóng tài nguyên ngắn hạn; `@AfterEach`/`@AfterAll` xử lý scope JUnit.
- [ ] Không giả định callback Java sẽ chạy khi JVM/runner bị kill cưỡng bức.
- [ ] Có fallback cleanup ngoài tiến trình (runner cleanup, ephemeral environment, TTL/lease) cho resource sống lâu hoặc tốn chi phí.
- [ ] Cleanup theo request key/schema/topic/namespace thuộc quyền sở hữu, không xóa toàn bộ dữ liệu dùng chung.
- [ ] Dừng hoặc đợi background worker trước khi xóa DB, Kafka topic và HTTP stub mà worker còn dùng.
- [ ] Đóng Kafka consumers/producers, HTTP clients và file streams theo đúng scope.
- [ ] Test song song không cùng reset global stub hoặc truncate shared database.
- [ ] Cleanup idempotent, có deadline và báo lỗi khi thất bại.
- [ ] Không che lỗi test ban đầu khi teardown cũng gặp lỗi.
- [ ] Kiểm tra chạy một method, một class và cả suite; xác minh không còn tác dụng phụ gây nhiễm sau khi chạy.

**Nguyên tắc cốt lõi:** cleanup là phần của kiến trúc kiểm thử tích hợp, không chỉ là vài dòng `DELETE` ở cuối test. Trong đường thực thi JUnit bình thường, dùng lifecycle callbacks và quản lý resource theo scope. Khi CI hoặc JVM có thể dừng đột ngột, thiết kế quyền sở hữu và cơ chế thu hồi độc lập. Chỉ khi đó bộ test mới có thể chạy lặp, chạy theo suite và hoạt động ổn định trước các lỗi thật của môi trường.
