# Giữ integration test chạy được độc lập và theo cả suite

## 1. Vấn đề: một test xanh khi chạy riêng nhưng đỏ khi chạy cùng nhau

Một integration test có thể chạy thành công khi chọn riêng trong IDE nhưng thất bại khi chạy toàn bộ suite trong CI. Ngược lại, một test có thể chỉ chạy thành công trong suite vì âm thầm phụ thuộc dữ liệu được test trước đó tạo ra. Cả hai dấu hiệu đều cho thấy **kiến trúc test chưa cô lập trạng thái và vòng đời phụ thuộc**.

Ví dụ trong ứng dụng Spring Boot quản lý đơn hàng:

- Test A tạo một sản phẩm có SKU cố định `SKU-01` rồi gửi `POST /orders`.
- Test B giả định database rỗng và đếm tổng số đơn hàng.
- Test C kiểm tra consumer Kafka bằng một consumer group cố định đã dùng trong test khác.
- Test D bật cấu hình Spring khác nhưng sử dụng lại `ApplicationContext` được cache từ lớp trước.
- Test E xác minh HTTP stub có đúng một request, trong khi request journal vẫn giữ request của test trước.

Nếu chạy từng test trên môi trường mới, nhiều test sẽ xanh. Khi chạy toàn suite, chúng có thể tranh dữ liệu, dùng sai offset, đọc sai kết nối hoặc thấy tác dụng phụ còn sót. Bản thân logic nghiệp vụ có thể hoàn toàn đúng; vấn đề nằm ở môi trường và thiết kế test.

Bài này thuộc chương **Kiến trúc mã kiểm thử** của mô-đun **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**, hướng tới xây integration test kiểm chứng tương tác thực giữa API, service, database, messaging và phụ thuộc bên ngoài bằng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu trong CI.

**Mục tiêu học tập:** sau bài này, bạn có thể thiết kế một test chạy được độc lập ở mức phương thức và lớp, chạy an toàn khi ghép suite hoặc bật song song, quản lý vòng đời container/context chính xác, tổ chức fixture có thể tái tạo và phát hiện nguyên nhân khiến test phụ thuộc thứ tự chạy.

## 2. Định nghĩa tính độc lập có thể kiểm chứng

Một test `T` được xem là độc lập về mặt kết quả khi hành vi và assertion của nó chỉ dựa trên:

1. Hợp đồng của hệ thống dưới kiểm thử.
2. Fixture, cấu hình và dependency do test hoặc harness khai báo rõ.
3. Các trạng thái nền được phép dùng chung và không thay đổi theo thứ tự thực thi.

Nó **không** được cần một test khác chạy trước, cũng không làm hỏng giả định của test khác chạy sau.

| Mức chạy | Câu hỏi bắt buộc trả lời | Dấu hiệu lỗi |
| --- | --- | --- |
| Một phương thức test | Chỉ chọn method này có chạy được không? | Thiếu fixture do `@Test` khác tạo |
| Một lớp test | Các method chạy theo thứ tự bất kỳ có ổn không? | Test 2 đọc row hoặc stub journal của test 1 |
| Nhiều lớp trong một suite | Các lớp có thể dùng chung Spring context và container an toàn không? | Container đã stop nhưng datasource cached vẫn trỏ vào port cũ |
| Suite chạy song song | Các test đồng thời có chồng lấn dữ liệu, topic, consumer group không? | Deadlock, false count, record của test khác |
| Chạy lại trên CI | Kết quả có giống nhau khi máy nhanh/chậm và chạy lặp không? | Timeout, sleep cứng, phụ thuộc giờ hoặc Internet |

Độc lập **không bắt buộc** mỗi test luôn có container riêng. Có thể dùng chung một PostgreSQL hoặc một `ApplicationContext` để giảm chi phí, miễn là mọi test **cô lập trạng thái có thể thay đổi** và vòng đời của tài nguyên dùng chung dài hơn vòng đời các test sử dụng nó.

### Các bất biến quan trọng

- **Tự thiết lập:** test tạo chính dữ liệu đầu vào mà nó cần.
- **Không cần thứ tự:** đảo thứ tự chạy không thay đổi expected result.
- **Không gây nhiễm:** dữ liệu, event và HTTP request từ test này không làm assertion của test khác thay đổi.
- **Không phụ thuộc thời gian ngẫu nhiên:** xử lý bất đồng bộ có điểm hoàn thành và timeout rõ.
- **Sở hữu tài nguyên rõ ràng:** ai start/stop container, ai reset HTTP stub, ai dọn fixture đều được xác định.
- **Có thể tái tạo:** khi fail, một người khác có thể chạy đúng method/class trong môi trường cô lập để điều tra.

## 3. Bản đồ các nguồn trạng thái chia sẻ

Trong integration test, nhiều trạng thái được chia sẻ ngoài ý muốn hơn là chỉ một bảng database.

| Nguồn | Cách nó gây phụ thuộc giữa test | Biện pháp chính |
| --- | --- | --- |
| PostgreSQL tables | SKU, request key, order ID cố định; assertion `COUNT(*)` toàn bảng | ID riêng, truy vấn theo khóa, schema/database riêng hoặc cleanup có kiểm soát |
| Sequence, auto-increment | Test giả định ID mới luôn là `1` | Không assert ID cụ thể; dùng ID được response/DB trả |
| Spring TestContext cache | Bean singleton hoặc datasource giữ trạng thái cũ qua lớp test | Cấu hình context nhất quán; reset state; `@DirtiesContext` có mục đích |
| Testcontainers lifecycle | Container theo lớp đã bị dừng nhưng context cached vẫn dùng JDBC URL cũ | Dùng một chiến lược vòng đời nhất quán cho toàn suite hoặc buộc tạo lại context |
| Kafka topic và offsets | Consumer group cũ đã commit offset; record cũ còn trên topic | Group và correlation ID riêng; offset/test topic có chủ đích |
| HTTP stub | Request journal hoặc scenario state chưa reset | Reset theo test; stub riêng khi chạy song song |
| Cache, scheduler, queue | Job hoặc entry còn sót sau test | Tắt tác vụ không thuộc phạm vi; dùng namespace/key riêng hoặc cleanup |
| Clock, timezone, random | Assertion phụ thuộc giờ hệ thống hoặc dữ liệu ngẫu nhiên không lưu seed | Cố định Clock khi cần; inject clock; log seed/correlation ID |
| External API | Rate limit, biến động mạng, dữ liệu tài khoản thử nghiệm | Dùng HTTP stub cho phần ngoài phạm vi; dành test contract riêng |
| Static variables | Bộ đếm và collections trong JVM tồn tại qua test | Tránh state mutable static hoặc reset có kiểm soát |

Một lời gọi `@BeforeEach` không tự giải quyết tất cả. Nó chỉ chạy trước method, không bảo đảm rằng Kafka consumer khác đã dừng, transaction HTTP đã hoàn tất hay Spring context có cấu hình đúng.

## 4. Phân tầng kiến trúc mã test

Nên phân tách các trách nhiệm đủ rõ để một method dễ đọc và có thể chạy độc lập:

~~~mermaid
flowchart TD
    T["JUnit test method: Arrange - Act - Assert"]
    F["Fixture factory: unique IDs, seed data"]
    API["Order API client: HTTP request"]
    A["Assertion helpers: DB / Kafka / HTTP stub"]
    B["Test base / harness: Spring context + containers"]
    D[("PostgreSQL Testcontainers")]
    K[("Kafka Testcontainers")]
    H["HTTP stub: Email API"]
    T --> F
    T --> API
    T --> A
    F --> D
    API --> B
    A --> D
    A --> K
    A --> H
    B --> D
    B --> K
    B --> H
~~~

- **Test method** kể câu chuyện nghiệp vụ: tạo fixture, gọi API hoặc publish message, kiểm tra response cùng tác dụng phụ.
- **Fixture builder/factory** chỉ tạo dữ liệu có ý nghĩa và định danh mới cho mỗi test. Không lưu dữ liệu nghiệp vụ vào mutable static map.
- **API/test client** tập trung chi tiết header, endpoint, serialization; không tự setup trạng thái xuyên test.
- **Assertion helper** cung cấp những truy vấn hoặc phép verify phản ánh hợp đồng. Không che giấu retry vô hạn hay bỏ qua lỗi.
- **Test harness/base** sở hữu container, Spring property và phụ thuộc chung. Nó không được âm thầm tạo một “đơn hàng mặc định” rồi yêu cầu mọi test dựa vào đó.

Tránh xây abstraction quá sớm: vài helper rõ tên thường hiệu quả hơn một “framework test nội bộ” có nhiều lớp che giấu trạng thái. Mỗi dữ liệu sử dụng trong assertion phải truy được về fixture của test.

## 5. Thiết kế fixture tự đủ và có định danh riêng

### 5.1. Mỗi test tạo dữ liệu mà chính nó sử dụng

Một cách đơn giản là sinh ID riêng theo mỗi test:

~~~java
String requestKey = "it-" + UUID.randomUUID();
String sku = "SKU-" + UUID.randomUUID();
String eventId = UUID.randomUUID().toString();
~~~

Sau đó:

- Seed `products` với `sku` mới.
- Gửi request có `requestKey` mới.
- Query `orders`/`outbox_events` theo chính `requestKey` và kiểm tra liên kết `orderId`.
- Khi kiểm tra Kafka hoặc HTTP outbound, lọc bằng `eventId` hoặc correlation ID tương ứng.

**Không dùng giá trị “ngẫu nhiên” như một cách thay cho assertion.** Giá, stock, quantity và expected amount nên là số biết trước để kết quả có thể kiểm tra chính xác. ID riêng giúp cô lập; dữ liệu nghiệp vụ xác định giúp dễ debug.

### 5.2. Cleanup phải tôn trọng quyền sở hữu

| Cách cô lập | Phù hợp khi | Lưu ý |
| --- | --- | --- |
| Database/container riêng cho class hoặc suite | Test có nhiều thao tác ghi, dùng migration thật | Tốn thời gian khởi động; xác định vòng đời rõ |
| Schema riêng cho mỗi test/class | Chạy song song, cần tách dữ liệu nhưng dùng cùng server | Phải cấu hình search path/migration theo schema |
| Cleanup theo request key hoặc ID | Fixture nhỏ trong DB dùng chung | Xóa theo quan hệ khóa ngoại; không xóa dữ liệu test khác |
| Transaction rollback do test quản lý | Test repository/service **cùng transaction test** | Không rollback HTTP request chạy ở server thread riêng |
| Unique ID + assertion theo ID | Nhiều bài test có dữ liệu cùng tồn tại | Cần dọn theo chính sách để tránh dữ liệu tích lũy dài hạn |

Một lỗi phổ biến là `@BeforeEach` chạy `TRUNCATE orders` trong database chung. Nếu hai test chạy song song, test A có thể xóa row mà test B vừa tạo. Nếu muốn reset toàn schema, hãy đảm bảo **database riêng hoặc cơ chế tuần tự hóa** trước, thay vì trông chờ thứ tự thực thi.

### 5.3. Không phụ thuộc auto-increment hay thứ tự SELECT

Tránh:

~~~java
// Không ổn: phụ thuộc test khác chưa ghi vào bảng và sequence ban đầu.
assertThat(order.getId()).isEqualTo(1L);

// Không ổn: query không có ORDER BY nhưng giả định phần tử đầu tiên.
Order first = repository.findAll().get(0);
~~~

Thay bằng đọc `orderId` của chính request rồi query theo khóa, hoặc so sánh dữ liệu qua khóa nghiệp vụ duy nhất. Khi thứ tự là một phần hợp đồng, SQL cần `ORDER BY` và assertion phải nói rõ thứ tự được kỳ vọng.

## 6. Vòng đời Testcontainers và Spring TestContext

### 6.1. Một bẫy khi chạy nhiều lớp

Xét hai lớp `OrderApiIT` và `OrderCancellationIT` cùng khởi tạo Spring context có cùng cache key. Mỗi lớp tự khai báo một `static @Container PostgreSQLContainer`; JUnit extension có thể dừng container của lớp đầu khi lớp đó kết thúc, trong khi Spring TestContext cache giữ `ApplicationContext` và connection pool. Lớp kế tiếp tái sử dụng context nhưng database port trước đã đóng.

Hệ quả: **mỗi lớp chạy riêng đều xanh**, chạy cả suite lại có thể lỗi kết nối. Đây là ví dụ về *lệch vòng đời*: context sống lâu hơn dependency mà nó giữ.

Hai chiến lược phổ biến:

1. **Container dùng chung trong một JVM test:** một lớp hỗ trợ sở hữu PostgreSQL container và start duy nhất, các lớp cùng dùng một datasource; container tồn tại trong vòng đời JVM test. Test data phải cô lập theo key/schema. Spring context cache có thể tái sử dụng ổn định nếu các cấu hình tương thích.
2. **Container và context theo từng lớp:** mỗi lớp có database riêng và không tái sử dụng một cached context trỏ về container đã dừng; có thể dùng `@DirtiesContext` với phạm vi thích hợp hoặc cấu hình tạo context tách biệt. Chi phí startup và memory cao hơn.

Không trộn hai chiến lược một cách tình cờ. `@DirtiesContext` là giải pháp khi **thực sự cần làm mới context**, không phải annotation gắn cho mọi test để “chữa” mọi hiện tượng nhiễm dữ liệu; nó làm chậm suite và không tự dọn Kafka/HTTP stub.

### 6.2. Ví dụ harness PostgreSQL sống suốt JVM test

Ví dụ sau **không** đặt `@Container` lên PostgreSQL vì ta chủ động cho container sống cùng JVM test. Trong mỗi fork JVM riêng, container và Spring context sẽ được tạo riêng. Testcontainers quản lý container trong phiên test; tránh cơ chế reuse bằng `withReuse(true)` khi cần trạng thái sạch có thể dự đoán trên CI.

~~~java
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;

public abstract class PostgreSqlIntegrationSupport {

    protected static final PostgreSQLContainer<?> POSTGRES =
            new PostgreSQLContainer<>("postgres:16-alpine");

    static {
        POSTGRES.start();
    }

    @DynamicPropertySource
    static void datasourceProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", POSTGRES::getJdbcUrl);
        registry.add("spring.datasource.username", POSTGRES::getUsername);
        registry.add("spring.datasource.password", POSTGRES::getPassword);
    }
}
~~~

Đối với ứng dụng Spring Boot thực, migration phải chạy được trong test profile, datasource phải nhận các property trên và Docker/container runtime cần sẵn sàng. Nếu các lớp dùng chung harness này nhưng khác bean override hoặc Spring properties, context cache có thể tạo các context riêng; nên hiểu cấu hình của từng lớp.

**Chú ý về Spring context cache:** cache key phụ thuộc cấu hình test context và customizer, không đơn giản chỉ phụ thuộc tên lớp. Không lưu thông tin về test hiện tại vào singleton bean rồi mong context được dựng mới mỗi lần. Nếu dùng `@DynamicPropertySource` ở superclass nhưng các subclass tạo giá trị khác nhau mà context cache không nhận diện được, cần thay đổi chiến lược vòng đời hoặc dùng `@DirtiesContext` có mục đích.

## 7. Ví dụ hai test HTTP + PostgreSQL tự chạy độc lập

Giả định ứng dụng có endpoint `POST /orders`, lấy giá từ `products`, tạo `orders` và `outbox_events` trong một PostgreSQL transaction. Số lượng không hợp lệ trả HTTP 400. Schema test giả định:

- `products(sku, unit_price, available_qty)`;
- `orders(id, request_key, total_amount, ...)`;
- `outbox_events(id, order_id, request_key, event_type, ...)`.

Trong phạm vi ví dụ, publisher được tắt qua một **property giả định** `app.outbox.publisher.enabled=false` để không chạy nền và xóa/đánh dấu outbox trong lúc test assertion. Nếu ứng dụng không có cấu hình đó, cần dùng cơ chế thật của dự án hoặc kiểm tra kết quả publish trong test khác.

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

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
    properties = "app.outbox.publisher.enabled=false"
)
class OrderIsolationIT extends PostgreSqlIntegrationSupport {

    @Autowired
    JdbcTemplate jdbc;

    @Autowired
    TestRestTemplate http;

    private String newSku() {
        return "SKU-" + UUID.randomUUID();
    }

    private String newKey() {
        return "order-" + UUID.randomUUID();
    }

    private void seedProduct(String sku, int quantity) {
        jdbc.update(
            """
            INSERT INTO products (sku, unit_price, available_qty)
            VALUES (?, ?, ?)
            """,
            sku, new BigDecimal("125000.00"), quantity
        );
    }

    private long orderCount(String requestKey) {
        return jdbc.queryForObject(
            "SELECT COUNT(*) FROM orders WHERE request_key = ?",
            Long.class, requestKey
        );
    }

    private long outboxCount(String requestKey) {
        return jdbc.queryForObject(
            "SELECT COUNT(*) FROM outbox_events WHERE request_key = ?",
            Long.class, requestKey
        );
    }

    private int stock(String sku) {
        return jdbc.queryForObject(
            "SELECT available_qty FROM products WHERE sku = ?",
            Integer.class, sku
        );
    }

    private HttpHeaders headers(String requestKey) {
        var h = new HttpHeaders();
        h.set("Idempotency-Key", requestKey);
        return h;
    }

    private Map<String, Object> orderPayload(String sku, int quantity) {
        return Map.of(
            "customerId", "C-001",
            "items", List.of(
                Map.of("sku", sku, "quantity", quantity)
            )
        );
    }

    @Test
    void validOrder_persistsItsOwnData() {
        String sku = newSku();
        String key = newKey();
        seedProduct(sku, 7);

        var response = http.exchange(
            "/orders",
            HttpMethod.POST,
            new HttpEntity<>(orderPayload(sku, 2), headers(key)),
            String.class
        );

        assertThat(response.getStatusCode())
            .isEqualTo(HttpStatus.CREATED);
        assertThat(orderCount(key)).isEqualTo(1L);
        assertThat(outboxCount(key)).isEqualTo(1L);
        assertThat(stock(sku)).isEqualTo(5);

        BigDecimal total = jdbc.queryForObject(
            "SELECT total_amount FROM orders WHERE request_key = ?",
            BigDecimal.class, key
        );
        assertThat(total).isEqualByComparingTo("250000.00");
    }

    @Test
    void invalidOrder_doesNotDependOnAnyPreviousTest() {
        String sku = newSku();
        String key = newKey();
        seedProduct(sku, 7);

        var response = http.exchange(
            "/orders",
            HttpMethod.POST,
            new HttpEntity<>(orderPayload(sku, 0), headers(key)),
            String.class
        );

        assertThat(response.getStatusCode())
            .isEqualTo(HttpStatus.BAD_REQUEST);
        assertThat(orderCount(key)).isZero();
        assertThat(outboxCount(key)).isZero();
        assertThat(stock(sku)).isEqualTo(7);
    }
}
~~~

Vì sao hai method này có thể chạy riêng và trong suite?

- Mỗi method seed dữ liệu của **chính nó** và sinh `sku`, `requestKey` mới; không có `@BeforeAll` viết một order chung để method khác dùng.
- Mỗi assertion lọc theo đúng request key, tránh tổng số order của các method khác.
- Không có `@TestMethodOrder` hoặc tên method thể hiện thứ tự bắt buộc.
- PostgreSQL container sống đủ lâu cho context được cache; cấu hình datasource chỉ một lần ở harness.
- Phần đồng bộ được kiểm tra sau HTTP response, khi giao dịch nghiệp vụ được giả định đã commit theo hợp đồng.

**Giới hạn của ví dụ:** Đây là mẫu dựa trên schema, HTTP contract và test switch giả định. Chưa gồm Kafka/consumer, lỗi rollback, request trùng, concurrency của tồn kho hoặc cleanup dài hạn. Các row fixture được giữ trong database test có vòng đời JVM; nếu suite rất lớn hoặc dùng DB lâu dài, áp dụng cleanup theo khóa riêng hoặc schema tách biệt để tránh tích lũy dữ liệu.

### Vì sao không gắn @Transactional để xóa dữ liệu HTTP tự động?

Ở `@SpringBootTest(webEnvironment = RANDOM_PORT)`, HTTP request chạy trên thread/server riêng, transaction do ứng dụng quản lý. `@Transactional` ở method JUnit chỉ kiểm soát transaction của chính method test; nó **không rollback** giao dịch HTTP đã commit. Đừng dùng nó làm cơ chế cô lập cho loại test này. Với repository test cùng transaction, rollback của Spring TestContext có thể hữu ích nhưng cũng có thể che lỗi chỉ phát sinh ở commit.

## 8. Khi có Kafka, scheduler và HTTP stub

### 8.1. Kafka: consumer group, offset và event riêng

Một consumer test có thể xanh khi chạy riêng nhưng đỏ trong suite vì:

- Test 1 và test 2 dùng cùng consumer group và topic; consumer của hai test cạnh tranh partition hoặc commit offset ảnh hưởng nhau.
- Record cũ còn trên topic; test đọc nhầm event đã phát ở một run khác.
- Consumer chưa được subscribe/assign xong khi test gửi message; với `auto.offset.reset=latest`, record có thể bị bỏ qua nếu offset được thiết lập sau khi record xuất hiện.
- Publisher hoặc consumer chạy nền tiếp tục xử lý sau khi method trước kết thúc.

Thiết kế tốt xác định: **ai sở hữu topic và group**, bắt đầu đọc từ offset nào, khi nào consumer sẵn sàng, event nào thuộc test và điều kiện nào đánh dấu consumer đã xử lý. Có thể dùng group ID riêng theo test, topic riêng hoặc chia sẻ broker với correlation ID duy nhất. Khi nhiều consumer dùng chung topic, filter bằng `eventId` và kiểm soát offset chứ không assert “bản tin đầu tiên đọc được là của tôi”.

Ví dụ giả mã:

~~~java
String eventId = UUID.randomUUID().toString();
String groupId = "it-consumer-" + UUID.randomUUID();

// Tạo consumer với groupId riêng, subscribe/assign và đảm bảo sẵn sàng.
// Publish record chứa eventId.
// Poll có deadline, chỉ chọn record có eventId đã tạo.
// Assert key, payload và trạng thái xử lý đúng.
~~~

Đây là **pseudocode về lifecycle**, không phải API trọn vẹn của Kafka client. Khi cần kiểm tra serializer, producer và consumer thực, dùng Kafka Testcontainers; tránh mock toàn bộ đường broker rồi kết luận integration thành công.

### 8.2. HTTP stub: request journal cũng là trạng thái

Nếu hai method dùng chung một WireMock server và đều assert `verify(1, postRequestedFor(...))`, method sau có thể thấy request của method trước. Có hai cách:

- Reset journal trước mỗi test **khi server không được dùng đồng thời**.
- Dùng stub instance/port riêng cho từng test, hoặc assert theo header `X-Correlation-ID`/`Idempotency-Key` riêng trong môi trường chạy song song.

Một ví dụ assertion theo khóa sự kiện:

~~~java
wireMock.verify(
    1,
    postRequestedFor(urlEqualTo("/emails"))
        .withHeader("Idempotency-Key", equalTo(eventId))
);
~~~

Với một consumer bất đồng bộ, cần chờ bằng điều kiện có timeout (ví dụ Awaitility) trước khi kiểm tra request đã xuất hiện. Assertion “không có request” phải được thực hiện sau mốc xử lý hoàn tất; không thấy request trong một khoảng rất ngắn không chứng minh request sẽ không xuất hiện sau đó.

### 8.3. Scheduler và cache

Một scheduler có thể quét outbox pending và tự động publish trong khi test đang assert. Khi phạm vi test là **transaction tạo order**, có thể cấu hình tắt publisher trong test profile. Khi phạm vi là **outbox publisher**, bật publisher và kiểm tra broker, nhưng fixture và thời điểm kích hoạt phải được kiểm soát.

Với cache in-memory hoặc singleton, mỗi test cần một key riêng hoặc cleanup. `@DirtiesContext` có thể loại bỏ bean state nhưng không xóa record DB, Kafka message hay request journal ở dịch vụ ngoài. Đừng coi nó là cơ chế cô lập tổng quát.

## 9. Chạy độc lập không có nghĩa là bỏ cleanup

Một test được phép giữ dữ liệu trong container tạm thời nếu container bị hủy ở cuối phạm vi phù hợp và toàn suite không phụ thuộc trạng thái tồn tại đó. Tuy nhiên:

- Suite lớn có thể tạo quá nhiều dữ liệu, ảnh hưởng tốc độ query và constraint.
- Các test quản lý dữ liệu chung (ví dụ tồn kho SKU cố định) không thể dựa vào UUID của các request khác.
- Trong CI chạy song song với database dùng chung, cleanup toàn bảng sẽ gây đua.

**Quy tắc thực hành:** kết hợp *ID riêng để phân biệt* với *cleanup có quyền sở hữu* khi cần. Nếu muốn chạy parallel, chọn namespace/schema/container riêng hoặc cleanup chỉ các row do test đã tạo, tuân thủ khóa ngoại và chờ background tasks hoàn tất.

Một fixture nên có thể mở rộng với mã dọn dẹp theo ID:

~~~java
// Ví dụ ý tưởng: chỉ xóa fixture do test sở hữu, theo thứ tự FK.
// Không chạy lệnh này nếu worker nền vẫn có thể truy cập những row đó.
jdbc.update("DELETE FROM outbox_events WHERE request_key = ?", key);
jdbc.update("DELETE FROM orders WHERE request_key = ?", key);
jdbc.update("DELETE FROM products WHERE sku = ?", sku);
~~~

Đoạn mã không phải chính sách cleanup chung cho mọi schema: có thể còn bảng audit, foreign key hoặc cascade cần giải quyết. Nếu test cần xác minh lịch sử bền vững sau commit, đừng dọn trước khi assertion hoàn tất.

## 10. Kiểm tra tính độc lập bằng nhiều chế độ chạy

Đừng kết luận test độc lập chỉ vì một lần CI xanh. Thực hiện các cách chạy sau trong quy trình phát triển (cú pháp build cần điều chỉnh theo Gradle/Maven, tên package và source set thực tế):

~~~powershell
# Chạy đúng một method: không có test khác tạo dữ liệu hộ.
.\gradlew.bat test --tests "com.example.OrderIsolationIT.validOrder_persistsItsOwnData"

# Chạy cả class: các method phải độc lập với nhau.
.\gradlew.bat test --tests "com.example.OrderIsolationIT"

# Chạy cả bộ test trong task đã cấu hình.
.\gradlew.bat test
~~~

Nếu dự án đặt integration test ở source set/task `integrationTest`, thay tên task `test` cho đúng; không giả định mọi dự án đều chạy integration test trong task `test`. Các dòng trên là hướng dẫn sử dụng, không phải lệnh đã được chạy hay kết quả kiểm thử được xác nhận trong bài.

Nên kiểm tra cả:

1. **Method đơn lẻ**: chạy từ môi trường mới.
2. **Class đơn lẻ**: nhiều method, không áp đặt thứ tự.
3. **Suite tuần tự**: nhiều class chia sẻ Spring context/cache và lifecycle container.
4. **Suite song song** nếu CI bật parallel: chủ động thử cạnh tranh fixture, topic, group, HTTP stub.
5. **Chạy lặp**: thử nhiều lần để phát hiện race và phụ thuộc timing.
6. **Đảo thứ tự** hoặc random order trong một lần kiểm tra có chủ đích: phát hiện giả định ngầm do test trước để lại.

JUnit 5 mặc định không cam kết thứ tự như mã nguồn; `@TestMethodOrder` có thể hữu ích khi **thứ tự là mục tiêu nghiệp vụ của một scenario duy nhất**, nhưng không nên dùng để che phụ thuộc giữa các test vốn được mô tả là độc lập.

## 11. Chẩn đoán khi “chạy riêng xanh, chạy suite đỏ”

| Triệu chứng | Khả năng cao | Cách kiểm tra |
| --- | --- | --- |
| `Unique constraint violation` khi chạy cả suite | SKU/request key cố định hoặc cleanup thiếu | Log khóa, query fixture cũ, chuyển sang ID riêng |
| `Connection refused` chỉ ở lớp thứ hai | Testcontainers dừng trước cached Spring context | Kiểm tra container lifecycle, cached ApplicationContext và JDBC URL |
| Đếm được 2 order thay vì 1 | Assertion đếm toàn bảng hoặc request bị gửi lặp | Filter theo requestKey, kiểm tra idempotency |
| Kafka record không đến test consumer | Group/offset/subscription race hoặc topic sai | Kiểm tra group ID, assignment, offset và correlation ID |
| WireMock thấy nhiều request hơn dự kiến | Journal dùng chung hoặc retry ngoài ý muốn | Tách stub/reset có kiểm soát; lọc theo eventId |
| Timeout chỉ trên CI | Chờ cố định, CPU contention, container startup chậm | Wait condition với deadline, xem trạng thái xử lý |
| Test thay đổi kết quả khi đảo thứ tự | Dữ liệu/bean state bị dùng chéo | Kiểm tra mutable static, singleton, @BeforeAll, @AfterEach |
| Test trước fail làm test sau fail hàng loạt | Cleanup chỉ chạy ở cuối happy path hoặc tài nguyên bị đóng sớm | Dùng lifecycle hooks/finally phù hợp, quản lý quyền sở hữu |
| Test pass trong suite nhưng fail riêng | Fixture hoặc cấu hình chỉ được lớp trước tạo | Tự tạo dữ liệu tại method/base harness có hợp đồng rõ |

Để điều tra, log `requestKey`, `eventId`, tên topic/group và mốc transaction/publish của **test thất bại**. Tránh in mật khẩu, token hoặc dữ liệu cá nhân thật vào CI logs.

## 12. Bài tập: sửa một bộ test phụ thuộc thứ tự

Giả sử có ba test:

~~~java
@Test
void createProduct() {
    productRepository.save(new Product("SKU-1", 100));
}

@Test
void createOrder() {
    orderApi.post("/orders", order("SKU-1", 2));
    assertThat(orderRepository.count()).isEqualTo(1);
}

@Test
void sendNotification() {
    publisher.publishPending();
    assertThat(emailStub.allRequests()).hasSize(1);
}
~~~

Những vấn đề cần chỉ ra:

- `createOrder` cần `createProduct` chạy trước, không tự tạo fixture.
- `sendNotification` cần `createOrder` chạy trước và phụ thuộc background publisher.
- `count()` trên toàn bảng phụ thuộc dữ liệu từ test khác.
- `SKU-1` và HTTP stub request journal có thể còn từ lần chạy trước.
- Không xác định rõ transaction đã commit và notification đã hoàn tất trước assertion.

Hãy thiết kế lại thành các test độc lập:

| Test | Fixture tự chuẩn bị | Act | Assertion độc lập |
| --- | --- | --- | --- |
| Tạo đơn | SKU riêng, giá và tồn kho rõ ràng, requestKey riêng | Gửi POST orders | Count theo requestKey, stock, outbox và response |
| Publish event | Tạo **outbox đã commit** riêng với eventId riêng | Kích hoạt publisher | Kafka record đúng topic/schema/eventId |
| Gửi email | Gửi Kafka record test riêng và HTTP stub thuộc test | Cho consumer xử lý | Đúng một HTTP request theo eventId sau khi xử lý xong |

Nếu ba bước thực chất tạo thành **một workflow end-to-end không thể tách**, hãy đặt chúng trong **một test** gồm ba pha rõ ràng và assertion ở từng pha, thay vì chia thành ba `@Test` rồi bắt JUnit chạy theo thứ tự.

## 13. Checklist review kiến trúc test

- [ ] Mỗi test tạo fixture mà mình cần, không đọc dữ liệu do một test khác sinh.
- [ ] ID, request key, eventId và Kafka correlation ID được phân biệt theo test.
- [ ] Assertion lọc theo định danh của test, không giả định toàn database/topic rỗng.
- [ ] Container, Spring context và client có chiến lược lifecycle nhất quán khi chạy nhiều class.
- [ ] Không có mutable static shared state bất ngờ; mọi singleton/job được reset hoặc cô lập đúng phạm vi.
- [ ] Không lạm dụng `@Transactional` để giả định rollback request HTTP chạy khác thread.
- [ ] Kafka topic/consumer group/offset và HTTP stub journal không nhiễm chéo.
- [ ] Test bất đồng bộ chờ điều kiện có timeout thay vì `Thread.sleep` cố định.
- [ ] Cleanup chỉ đụng dữ liệu test sở hữu hoặc chạy trong môi trường riêng.
- [ ] Method, class và suite đều chạy được; nếu bật song song thì đã kiểm thử tương tranh.
- [ ] Khi test fail, có thể tái hiện bằng đúng method/class và truy vết fixture của test.
- [ ] Test chia sẻ hạ tầng có chủ đích, trong khi trạng thái nghiệp vụ được cô lập.

**Kết luận:** giữ integration test chạy được độc lập và theo cả suite là bài toán về **ranh giới sở hữu trạng thái**. Một bộ test đáng tin cậy có thể dùng chung Spring TestContext và Testcontainers để tiết kiệm tài nguyên, nhưng mỗi bài test phải tự thiết lập dữ liệu, kiểm soát tác dụng phụ và không để giả định của mình phụ thuộc vào bài test khác. Đó là nền tảng để kiểm thử tích hợp vừa có giá trị kỹ thuật vừa ổn định trong CI.
