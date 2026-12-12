# Tiêm bean thật và thay thế dependency có chủ đích

## 1. Tại sao lựa chọn bean quyết định giá trị của integration test?

Trong Spring Boot, một lớp có thể được tạo bằng `new`, được Mockito mô phỏng hoặc được Spring quản lý như một bean thật. Ba cách này không tương đương khi kiểm thử tích hợp. Nếu bạn tạo `new OrderService(...)` thủ công, test có thể bỏ qua transaction proxy, cấu hình bean, validation hoặc behavior của adapter. Nếu thay repository bằng mock, test không còn xác minh mapping SQL, constraint hay tính nguyên tử trên PostgreSQL. Ngược lại, nếu bật tất cả bean và gọi mọi dịch vụ ngoài thật, test trở nên khó tái hiện, phụ thuộc network và có thể tạo tác dụng phụ ngoài chủ đích.

Câu hỏi chính của bài không phải “mock hay không mock?”, mà là:

> **Ranh giới nào test cần xác minh bằng tương tác thật, và ranh giới nào có thể thay bằng một dependency kiểm soát được mà vẫn bảo toàn mục tiêu kiểm thử?**

Bài thuộc chương **Spring TestContext** trong mô-đun **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**, hướng tới thiết kế kiểm thử tích hợp giữa API, service, database, messaging và phụ thuộc bên ngoài bằng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để tạo bộ test ổn định trong CI.

Sau khi học, bạn sẽ có thể:

1. Dùng Spring TestContext tiêm **bean do container quản lý** vào JUnit thay vì tự khởi tạo thủ công.
2. Phân biệt real bean, Mockito mock/spy, fake bean và HTTP stub theo ranh giới được kiểm chứng.
3. Dùng `@MockitoBean` và `@TestConfiguration` có chủ đích, không làm mất các tích hợp cần test.
4. Kết hợp bean thật với PostgreSQL/Kafka Testcontainers và Spring `@DynamicPropertySource`.
5. Kiểm tra wiring, bean ambiguity, qualifier, proxy transaction, context cache và state isolation.
6. Thiết kế một bộ test gồm các cấp độ để không có dependency nào bị mock xuyên suốt mọi nơi mà không được kiểm chứng thật.

## 2. Bean thật nghĩa là gì?

Một **Spring bean thật** là đối tượng được Spring `ApplicationContext` tạo hoặc quản lý, với cấu hình, dependency injection, bean post-processors và proxy tương ứng. “Thật” ở đây có nghĩa là **không bị thay bằng Mockito double ở ranh giới đang xét**; không nhất thiết mọi phụ thuộc bên dưới nó đều phải là tài nguyên production.

Ví dụ:

- `OrderController`, `OrderService` và `OrderRepository` đều là bean thật; PostgreSQL nằm trong Testcontainers. Đây là đường kiểm thử tích hợp HTTP → service → database có giá trị.
- `OrderService` là bean thật nhưng `ShippingQuoteClient` được thay bằng Mockito mock. Test vẫn kiểm tra controller, service, persistence và transaction; nó **không** kiểm tra khả năng serialize/gửi HTTP thật của shipping adapter.
- `ShippingQuoteClient` là bean thật được cấu hình trỏ tới WireMock. Khi test gọi qua service, HTTP client thực sự gửi request, nhưng đầu bên kia là stub kiểm soát được. Test kiểm tra thêm phần HTTP request/response mapping.
- `KafkaTemplate` là mock thì không kiểm tra serializer, topic, broker ACL, offset hoặc consumer. Nếu mục tiêu là đường publisher/consumer, dùng Kafka thật trong môi trường test.

| Thành phần | Bean trong Spring? | Tương tác bên ngoài thực? | Điều test kiểm chứng |
| --- | --- | --- | --- |
| `@Autowired OrderService` nguyên bản | Có | Tùy adapter bên dưới | Wiring, proxy và xử lý của service |
| Mockito `@Mock` tạo trong JUnit thuần | Không tự động | Không | Hành vi được mô phỏng, không chứng minh Spring wiring |
| Spring `@MockitoBean ShippingQuoteClient` | Có, dưới dạng mock thay bean | Không qua adapter bị thay | Caller của gateway, xử lý response/lỗi giả lập |
| `@TestConfiguration` cung cấp fake | Có, dưới dạng implementation thử nghiệm | Tùy fake | Hành vi caller theo contract của fake |
| Bean HTTP client thật → WireMock | Có | Có HTTP trên mạng test | URL, header, body, timeout, serialize/deserialize |
| Spring Data repository → PostgreSQL Testcontainers | Có | Có truy cập DB qua JDBC | Mapping, SQL, constraint, commit/rollback |
| Producer/consumer thật → Kafka Testcontainers | Có | Có giao tiếp broker | Schema, topic, key, acknowledgment, delivery |

**Quy tắc đọc phạm vi:** hãy mô tả bài test theo các ranh giới **thật sự đã đi qua**, không chỉ theo annotation. Một `@SpringBootTest` vẫn có thể là test gần unit nếu hầu hết repository và adapter đều bị mock.

## 3. Sơ đồ quyết định: giữ thật hay thay thế?

Xét luồng giả định: HTTP `POST /orders` → `OrderService` → `OrderRepository` → PostgreSQL; service lấy phí vận chuyển qua `ShippingQuoteClient`; sau khi tạo đơn sẽ ghi `outbox_events` và publisher gửi `OrderCreated` lên Kafka.

~~~mermaid
flowchart LR
    H["JUnit HTTP client"] --> C["OrderController (real)"]
    C --> S["OrderService (real)"]
    S --> R["OrderRepository (real)"]
    R --> DB[("PostgreSQL Testcontainers")]
    S --> Q{"ShippingQuoteClient"}
    Q --> M["Mockito mock / test fake"]
    Q --> W["Real HTTP client → WireMock"]
    S --> O[("Outbox real, same DB transaction")]
    O --> P["Outbox publisher"]
    P --> K[("Kafka Testcontainers")]
~~~

Chọn ranh giới theo mục tiêu:

| Mục tiêu test | Giữ thật | Thay thế/cô lập có chủ đích |
| --- | --- | --- |
| Validation và routing của API | Controller, service và cấu hình Spring MVC | Dependency ngoài không liên quan đến validation |
| Transaction tạo đơn và outbox | Controller/service/repository, PostgreSQL, transaction manager | Shipping service ngoài qua mock/fake; publisher nền có thể tắt trong test này |
| Mapping HTTP shipping API | `ShippingQuoteClient` thật và JSON/HTTP serializer | Shipping server bên ngoài qua WireMock |
| Publish `OrderCreated` | Outbox publisher, serializer, Kafka producer, Kafka broker | Email API hoặc hệ ngoài không thuộc phạm vi |
| Consumer xử lý Kafka và gửi email | Kafka consumer thật, HTTP client thật | Email API ngoài qua HTTP stub |
| Thuần tính tiền | Hàm tính tiền/service nhỏ | Mock repository/adapter hoặc không cần Spring context |
| Workflow xuyên nhiều lớp | Các bean và broker/DB cần kiểm tra | Chỉ các hệ ngoài không thể kiểm soát an toàn |

Một ứng dụng có thể có **nhiều bài integration test với các ranh giới khác nhau**, thay vì một bài test ôm trọn tất cả phụ thuộc và khó debug.

## 4. Spring TestContext tạo, tiêm và tái sử dụng bean như thế nào?

Khi JUnit Jupiter chạy lớp có `@SpringBootTest`, Spring TestContext được kích hoạt thông qua cơ chế tích hợp của Spring Boot với JUnit. Nó xây dựng hoặc tái sử dụng `ApplicationContext` dựa trên cấu hình test, rồi tiêm bean vào các trường/constructor được hỗ trợ.

~~~java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class OrderContextIT {
    @Autowired OrderService orderService;
    @Autowired OrderRepository orderRepository;

    @Test
    void usesManagedBeans() {
        assertThat(orderService).isNotNull();
        assertThat(orderRepository).isNotNull();
    }
}
~~~

Test này chỉ chứng minh Spring context khởi tạo và có thể resolve bean; nó **chưa** chứng minh tạo đơn, đọc DB hoặc giao dịch thành công. Đừng coi `assertNotNull` là một integration test đầy đủ. Hãy thêm hành động thật và kiểm tra trạng thái thật khi đó là mục tiêu.

### 4.1. Không tạo đối tượng thủ công để thay cho Spring wiring

~~~java
// Không phù hợp nếu mục tiêu là kiểm tra wiring hoặc @Transactional.
OrderService service = new OrderService(repository, shippingClient);
~~~

Một đối tượng tạo bằng `new` có thể không đi qua Spring AOP proxy, `@Transactional`, security, event listeners và các điểm tùy chỉnh của application context. Với Spring transaction dùng proxy, lời gọi phải đi qua **bean proxy**; ngay cả lời gọi `this.someTransactionalMethod()` trong cùng một bean cũng không tự đi qua proxy.

Do đó, nếu mục tiêu là xác minh transaction, sử dụng bean được Spring cung cấp và quan sát kết quả trên database thật.

### 4.2. @SpringBootTest, @WebMvcTest và @DataJpaTest khác nhau

| Annotation | Phạm vi chủ yếu | Phù hợp | Không nên suy diễn |
| --- | --- | --- | --- |
| `@SpringBootTest` | Application context rộng, thường gần ứng dụng thật | Integration qua service/repository/broker và HTTP nếu có server | Mọi dependency ngoài tự động được kiểm chứng |
| `@WebMvcTest` | Slice MVC, controller, converter, validation liên quan | Kiểm tra request mapping, HTTP status/JSON ở lớp MVC | Repository/service tự động chạy thật |
| `@DataJpaTest` | Slice JPA/repository và transaction test | Query, mapping entity, persistence layer | Controller và broker nằm trong phạm vi |
| JUnit + Mockito không Spring | Object và mock tự tạo | Unit test thuật toán | Spring wiring, config và proxy đã được kiểm chứng |

Dùng slice test khi đó là mục tiêu; nếu đề bài yêu cầu **API → service → database thật**, chọn cấu hình đủ thành phần và không thay cả service/repository bằng mock.

## 5. Mockito ở trong và ngoài Spring context

### 5.1. Phân biệt @Mock, @InjectMocks và @MockitoBean

Trong JUnit thuần, Mockito có `@Mock` và `@InjectMocks` để tạo object/mock ngoài Spring. Chúng phù hợp với unit test, nhưng `@Mock` đặt lên field JUnit **không tự động thay bean Spring** mà controller/service sử dụng.

Trong Spring Framework hiện đại, `@MockitoBean` của package `org.springframework.test.context.bean.override.mockito` cho phép thay bean trong `ApplicationContext` bằng Mockito mock. Một số phiên bản Spring Boot cũ dùng `@MockBean` của Spring Boot Test. **Chọn annotation phù hợp phiên bản Spring Framework/Spring Boot đang có**, không tự trộn import của hai đời API.

~~~java
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@SpringBootTest
class OrderServiceIT {
    @Autowired OrderService orderService;

    // Bean ShippingQuoteClient mà OrderService tiêm vào sẽ là mock.
    @MockitoBean
    ShippingQuoteClient shippingQuoteClient;
}
~~~

Nếu context có đúng một bean thuộc type `ShippingQuoteClient`, override theo type thường đủ. Nếu có nhiều bean cùng type hoặc dùng qualifier/name, cần chỉ định đúng bean. Nếu test có chủ ý thay **một bean bắt buộc phải đã tồn tại**, dùng tùy chọn `enforceOverride = true` (trong các phiên bản hỗ trợ) để tránh vô tình tạo mock mới thay vì thay bean đích.

### 5.2. Vì sao enforceOverride hữu ích?

Một cấu hình sai thường gặp: bạn định mock adapter đang được production service sử dụng, nhưng test context thực tế không có bean đó; mock mới được tạo và test vẫn khởi động. Khi đó test không còn chứng minh mình đã thay đúng dependency.

~~~java
// Khi dùng Spring Framework có hỗ trợ thuộc tính này:
@MockitoBean(enforceOverride = true)
ShippingQuoteClient shippingQuoteClient;
~~~

Dòng này báo cấu hình lỗi sớm nếu không có bean phù hợp để override. Nó đặc biệt hữu ích trong integration test nơi việc thay đúng cổng HTTP là một phần yêu cầu an toàn: không được vô tình gọi hệ thống ngoài thật.

**Lưu ý:** việc override có thể phụ thuộc tên bean, qualifier, bean scope và context hierarchy. Đọc thông báo lỗi của Spring khi có hai bean cùng interface, đừng thêm `@Primary` hoặc tên bean ngẫu nhiên chỉ để test khởi động.

### 5.3. Mockito mock khác spy

- **Mock** không chạy method thật trừ khi được cấu hình. Nó thường dùng để thay gateway ngoài, trả về response hoặc ném lỗi có kiểm soát.
- **Spy** bọc một instance thật và thông thường method thật vẫn chạy; nó phù hợp khi cần quan sát hoặc stub một phần rất hẹp, nhưng dễ kích hoạt side effect ngoài ý muốn trong lúc cấu hình stub.
- `@MockitoSpyBean` trong Spring TestContext có thể wrap bean thật trong các phiên bản hỗ trợ. Với spy, khi muốn tránh thực thi method lúc khai báo stubbing, thường dùng `doReturn(...).when(spy).method(...)` thay vì `when(spy.method(...)).thenReturn(...)`.

Không spy service có `@Transactional` một cách tùy tiện để “đếm số lần gọi”; proxy/AOP và phép gọi nội bộ có thể khiến test khó hiểu. Ưu tiên assertion trên DB, HTTP response, Kafka record hoặc HTTP stub khi mục tiêu là behavior.

## 6. Ví dụ thực hành: bean API/service/repository thật, chỉ mock HTTP gateway

### 6.1. Hợp đồng minh họa

Giả sử ứng dụng Spring Boot có các thành phần production sau:

- `OrderController` nhận `POST /orders` với `customerId`, `destinationZone` và `items[]`.
- `OrderService` lấy giá sản phẩm từ PostgreSQL, gọi bean `ShippingQuoteClient.quote(zone, quantity)` để biết phí vận chuyển, rồi trong một transaction ghi `orders` và `outbox_events`.
- `OrderRepository`/JDBC layer thật ghi database và các constraint.
- `ShippingQuoteClient` có implementation production gọi HTTP tới dịch vụ tính phí ngoài.
- Trong test này, outbox publisher được **tạm dừng** để kiểm tra riêng transaction và không xử lý Kafka bất đồng bộ.

Các bảng giả định: `products(sku, unit_price, stock)`; `orders(id, request_key, total_amount, ...)`; `outbox_events(id, order_id, request_key, event_type, ...)`. Tên bảng, cấu hình và hợp đồng HTTP là ví dụ, không phải framework tự tạo sẵn.

Test yêu cầu JUnit Jupiter, Spring Boot Test, Mockito, PostgreSQL Testcontainers, PostgreSQL driver, JDBC và Docker runtime. Với `@MockitoBean`, dự án phải dùng phiên bản Spring Framework hỗ trợ annotation đó; phiên bản cũ có thể dùng cơ chế mock bean tương ứng.

### 6.2. Mã minh họa

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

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
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
    properties = "app.outbox.publisher.enabled=false"
)
class OrderApiWithShippingMockIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void database(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;

    // Chỉ bean gọi hệ thống phí vận chuyển ngoài bị thay.
    @MockitoBean(enforceOverride = true)
    ShippingQuoteClient shippingQuoteClient;

    private String sku;
    private String requestKey;

    @BeforeEach
    void fixture() {
        sku = "SKU-" + UUID.randomUUID();
        requestKey = "it-order-" + UUID.randomUUID();

        jdbc.update(
            "INSERT INTO products(sku, unit_price, stock) VALUES (?, ?, ?)",
            sku, new BigDecimal("100000.00"), 5
        );
    }

    @Test
    void createsOrderInRealDatabaseWithControlledShippingQuote() {
        // Arrange: chỉ mô phỏng kết quả từ dịch vụ bên ngoài.
        when(shippingQuoteClient.quote(eq("HCM"), eq(2)))
            .thenReturn(new BigDecimal("15000.00"));

        var headers = new HttpHeaders();
        headers.set("Idempotency-Key", requestKey);

        var request = Map.of(
            "customerId", "C-IT",
            "destinationZone", "HCM",
            "items", List.of(Map.of("sku", sku, "quantity", 2))
        );

        // Act: đi qua HTTP, controller, service và repository thật.
        var response = http.exchange(
            "/orders",
            HttpMethod.POST,
            new HttpEntity<>(request, headers),
            String.class
        );

        // Assert: response và trạng thái đã commit.
        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.CREATED);

        Long count = jdbc.queryForObject(
            "SELECT COUNT(*) FROM orders WHERE request_key = ?",
            Long.class, requestKey
        );
        BigDecimal total = jdbc.queryForObject(
            "SELECT total_amount FROM orders WHERE request_key = ?",
            BigDecimal.class, requestKey
        );
        Long outbox = jdbc.queryForObject(
            "SELECT COUNT(*) FROM outbox_events WHERE request_key = ?",
            Long.class, requestKey
        );
        Integer remaining = jdbc.queryForObject(
            "SELECT stock FROM products WHERE sku = ?",
            Integer.class, sku
        );

        assertThat(count).isEqualTo(1L);
        assertThat(total).isEqualByComparingTo("215000.00");
        assertThat(outbox).isEqualTo(1L);
        assertThat(remaining).isEqualTo(3);

        verify(shippingQuoteClient).quote("HCM", 2);
    }

    @AfterEach
    void cleanupOwnedRows() {
        // Lược đồ giả định: outbox được liên kết qua request_key.
        // Chỉ xóa dữ liệu test này, không xóa fixture của test khác.
        if (requestKey != null) {
            jdbc.update(
                "DELETE FROM outbox_events WHERE request_key = ?",
                requestKey
            );
            jdbc.update(
                "DELETE FROM order_items WHERE order_id IN " +
                "(SELECT id FROM orders WHERE request_key = ?)",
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

**Giải thích những gì đang là thật và giả:**

| Ranh giới | Cách triển khai trong test | Assertion bảo vệ điều gì? |
| --- | --- | --- |
| HTTP input → Spring MVC | Server `RANDOM_PORT` thật, `TestRestTemplate` thật | Request mapping, serialization, status |
| Controller → service → repository | Spring bean thật | Wiring, xử lý nghiệp vụ, transaction proxy |
| Repository → PostgreSQL | JDBC + PostgreSQL Testcontainers thật | SQL, schema, commit, số tiền và stock |
| Service → `ShippingQuoteClient` | Mockito mock thay bean trong context | Caller dùng phí vận chuyển `15000.00`, đúng tham số |
| Service → outbox DB | Database thật | Sự kiện outbox được ghi cùng nghiệp vụ |
| Shipping client → remote HTTP | **Không kiểm tra trong test này** | Cần test adapter HTTP riêng |
| Outbox publisher → Kafka | **Không kiểm tra trong test này** | Cần test Kafka thật riêng |

**Không nên kết luận rằng test trên đã xác minh dịch vụ tính phí vận chuyển hoặc Kafka.** Nó xác minh đúng một luồng tích hợp đã chọn, với hai dependency ngoài phạm vi bị kiểm soát.

### 6.3. Những giả định phải điều chỉnh khi áp dụng

- `app.outbox.publisher.enabled=false` là property **do ứng dụng giả định cung cấp** để tắt publisher trong bài test này, không phải cấu hình chuẩn của Spring Boot. Nếu không có, cần kiểm soát publisher bằng cách khác hoặc kiểm tra outbox trạng thái phù hợp.
- `ShippingQuoteClient`, `quote()`, cấu trúc bảng và hợp đồng API đều là ví dụ. Mã chỉ chạy khi ứng dụng có bean, migration và class tương ứng.
- `@MockitoBean(enforceOverride=true)` yêu cầu có bean `ShippingQuoteClient` tương thích để thay. Nếu interface có nhiều implementation, phải chọn tên/qualifier đúng.
- Giá sản phẩm `100000.00` × 2 cộng shipping `15000.00` cho tổng `215000.00` là **quy tắc giả định**; hệ thống thực tế có thể tính thuế hoặc chiết khấu khác.
- `@AfterEach` dọn theo request key. Nếu có bảng khác hoặc worker nền dùng row, phải dọn theo thứ tự foreign key và dừng/đợi xử lý trước khi xóa.
- Với HTTP `RANDOM_PORT`, giao dịch xử lý request ở server thread; `@Transactional` gắn vào method JUnit **không rollback** dữ liệu HTTP đã commit. Cleanup theo owner hoặc database riêng là cần thiết.
- `@DirtiesContext(AFTER_CLASS)` phục vụ trường hợp context Spring có thể được cache lâu hơn PostgreSQL container theo class; nó có chi phí và không phải annotation phải có trên mọi test.

## 7. Khi nào mock bean, khi nào dùng HTTP stub?

### 7.1. Mock interface là một ranh giới hẹp

Thay `ShippingQuoteClient` bằng Mockito giúp tạo phản hồi nhanh, dễ ép lỗi và độc lập mạng. Khi mục tiêu là kiểm tra service/transaction với điều kiện từ shipping, đây là lựa chọn hợp lý.

Ví dụ tình huống lỗi:

~~~java
when(shippingQuoteClient.quote("HCM", 2))
    .thenThrow(new ShippingUnavailableException("simulated outage"));

// Gửi request thật.
// Nếu hợp đồng API quy định HTTP 503 khi shipping tạm lỗi:
// assert status == 503;
// assert orders(requestKey) == 0;
// assert outbox(requestKey) == 0;
// assert stock không đổi.
~~~

Tình huống trên chỉ có ý nghĩa khi test dùng bean thật của service và database. Nếu `OrderService` cũng bị mock, test không còn xác minh nghiệp vụ rollback.

### 7.2. Khi muốn kiểm tra HTTP client, dùng WireMock hoặc HTTP stub

Nếu mục tiêu là xác minh chính adapter `HttpShippingQuoteClient`, hãy giữ nó là bean thật và cấu hình outbound URL trỏ tới HTTP stub. Thay bằng Mockito ở chính interface đó sẽ làm bỏ qua những lỗi quan trọng: sai path, authentication header, JSON schema, timeout, retry hoặc serialize/deserialize.

Ví dụ ý tưởng:

~~~java
// Giả định shippingStub (WireMockServer) đã start trước Spring context.
@DynamicPropertySource
static void shippingProperties(DynamicPropertyRegistry registry) {
    registry.add("clients.shipping.base-url", shippingStub::baseUrl);
}

// Stub HTTP:
// GET /shipping/quotes?zone=HCM&quantity=2
// -> 200 {"amount":15000.00}
//
// Gọi bean HttpShippingQuoteClient thật qua OrderService.
// Verify HTTP stub nhận đúng path/header và ứng dụng đọc amount đúng.
~~~

Tên property và HTTP contract hoàn toàn phụ thuộc ứng dụng. Test này cần cơ chế setup server stub, response mapping và reset request journal theo từng test để chạy ổn định trong suite; đoạn mã trên là pseudocode thiết kế, không phải test hoàn chỉnh.

### 7.3. Quy tắc lựa chọn ở từng lớp

| Mục tiêu | Thay thế phù hợp | Không nên làm |
| --- | --- | --- |
| Service phản ứng đúng khi shipping từ chối | `@MockitoBean` gateway | Mock cả service đang cần kiểm tra |
| Gateway gửi đúng JSON/headers qua HTTP | HTTP stub, giữ adapter thật | Mock chính gateway rồi tuyên bố HTTP contract đã đúng |
| SQL và transaction của repository | PostgreSQL thật | Mock repository rồi kết luận DB pass |
| Kafka serializer/topic/key | Kafka Testcontainers | Mock `KafkaTemplate` rồi kết luận broker pass |
| Tính toán thuần | Unit test với object đơn giản | Khởi động Spring context, DB, broker không cần thiết |
| Notification consumer → Email API | Kafka thật + HTTP stub | Gửi email thật trong PR CI |

Một chiến lược tốt có **bài test cho từng ranh giới**. Mock một dependency ở bài test A không phải vấn đề nếu bài test B kiểm tra chính dependency đó bằng tài nguyên test phù hợp.

## 8. @TestConfiguration và fake bean có chủ đích

Không phải tình huống nào cũng cần Mockito. Một **fake** có trạng thái và logic xác định thường phù hợp khi muốn dùng lại cùng implementation cho nhiều case, hoặc cần mô phỏng hợp đồng sâu hơn một chuỗi `when(...).thenReturn(...)`.

### 8.1. Test-only configuration và @Import

Giả sử service cần một `Clock` để xác định ngày hết hạn đơn hàng. Ta có thể cung cấp một bean `Clock` cố định trong test:

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;
import org.springframework.context.annotation.Import;

@TestConfiguration(proxyBeanMethods = false)
class FixedClockConfig {
    @Bean
    @Primary
    Clock fixedClock() {
        return Clock.fixed(
            Instant.parse("2026-01-15T10:00:00Z"),
            ZoneOffset.UTC
        );
    }
}

@SpringBootTest
@Import(FixedClockConfig.class)
class OrderExpiryIT {
    @Autowired Clock clock;
    @Autowired OrderService orderService;

    @Test
    void usesDeterministicTime() {
        assertThat(clock.instant())
            .isEqualTo(Instant.parse("2026-01-15T10:00:00Z"));
        // Gọi service thật và xác minh nghiệp vụ hết hạn.
    }
}
~~~

`@TestConfiguration` là cấu hình chỉ dành cho test; `@Import` giúp thể hiện rõ nơi áp dụng. `@Primary` ưu tiên clock fake nếu đồng thời có bean `Clock` thông thường được tiêm theo type. Nhưng nó **không bảo đảm loại bỏ hoặc ngăn khởi tạo bean clock production**; nếu production bean có tác dụng phụ lúc startup, cần cấu hình điều kiện/profile hoặc cơ chế bean override phù hợp.

**Đặt tên bean và qualifier rõ** nếu ứng dụng có nhiều `Clock`. Nếu production service tiêm bằng `@Qualifier("businessClock")`, thêm `@Primary` vào bean tên khác có thể không làm service nhận bean giả.

### 8.2. Fake không phải lúc nào cũng an toàn hơn mock

Một fake có thể có state nội bộ (map, counter, queue) và được Spring context cache tái sử dụng qua nhiều test. Nếu không reset, kết quả test phụ thuộc thứ tự thực thi. Khi fake xử lý nhiều request song song, cần cân nhắc thread safety. Ưu điểm của fake là có thể mô phỏng một hợp đồng nhỏ; nhược điểm là phải duy trì sự tương thích với hợp đồng thật.

### 8.3. @Primary không đồng nghĩa thay bean gốc

~~~java
@TestConfiguration
class TestGatewayConfig {
    @Bean
    @Primary
    ShippingQuoteClient deterministicQuoteClient() {
        return (zone, quantity) -> new BigDecimal("15000.00");
    }
}
~~~

Với một interface functional thích hợp, đoạn này tạo thêm implementation được ưu tiên khi tiêm theo type. **Bean production vẫn có thể được đăng ký và khởi tạo**, và các injection point theo bean name/qualifier có thể không chọn fake. Nếu yêu cầu là chắc chắn không bao giờ kết nối ra shipping ngoài, nên có cơ chế điều kiện để bean production không được tạo, dùng bean override phù hợp hoặc khóa outbound network trong môi trường test.

Dùng `@Primary` để chọn bean, không dùng như bằng chứng rằng thành phần ngoài đã bị loại khỏi context.

## 9. Qualifier, bean name và tình huống có nhiều implementation

Trong ứng dụng thực tế, có thể có `DomesticShippingQuoteClient` và `InternationalShippingQuoteClient` cùng triển khai `ShippingQuoteClient`. Khi đó `@Autowired ShippingQuoteClient` không đủ để biết chọn bean nào nếu không có `@Primary` hoặc qualifier.

~~~java
@Service
class OrderService {
    private final ShippingQuoteClient shipping;

    OrderService(
        @Qualifier("domesticShippingQuoteClient")
        ShippingQuoteClient shipping
    ) {
        this.shipping = shipping;
    }
}
~~~

Đối với test, cần override **chính bean** mà service dùng:

~~~java
@MockitoBean(name = "domesticShippingQuoteClient",
             enforceOverride = true)
ShippingQuoteClient shipping;
~~~

Cú pháp này minh họa cơ chế chọn theo tên trong Spring Framework có hỗ trợ `@MockitoBean`. Khi đặt theo name, phải chắc chắn bean đó có type tương thích. Nếu field name được dùng như một qualifier fallback, hai lớp test dùng tên field khác nhau có thể tạo ra cấu hình context cache khác nhau dù type mock giống nhau.

**Chiến lược chẩn đoán khi inject nhầm bean:**

1. Xác định các bean của interface trong context và bean name thực tế.
2. Kiểm tra `@Qualifier`, `@Primary` và profile/conditional properties.
3. Nếu thay bean, dùng target name hoặc qualifier rõ ràng và yêu cầu override bean có sẵn khi thích hợp.
4. Chạy request thật rồi quan sát hệ quả, không chỉ kiểm tra field mock tồn tại.
5. Không sửa production wiring tùy tiện để test “dễ inject” hơn nếu làm sai hợp đồng.

## 10. Context cache và trạng thái của test double

Spring TestContext cache `ApplicationContext` để tránh startup lại cho mỗi lớp test. Đây là tối ưu quan trọng, nhưng tạo ra hai nhóm rủi ro:

1. **Mock/fake state:** stubbing, invocation history và in-memory state có thể tồn tại lâu hơn một method nếu không có cơ chế reset thích hợp.
2. **Dependency lifecycle:** context đã tạo connection pool hoặc HTTP client trỏ tới PostgreSQL container/stub của class trước; khi tài nguyên đó dừng, lớp sau tái dùng context cũ và kết nối thất bại.

### 10.1. Không dùng global mutable state để cấu hình các test

~~~java
// Rủi ro khi chạy parallel hoặc dùng lại context:
System.setProperty("clients.shipping.base-url", oneTestStubUrl);
~~~

Đổi property sau khi bean đã tạo không làm bean tự đọc lại URL nếu nó giữ giá trị trong field. Thay vào đó, dùng `@DynamicPropertySource` hoặc test configuration phù hợp **trước context startup**. Không phụ thuộc `@BeforeEach` để sửa global system property cho các application context chia sẻ.

### 10.2. Cách giữ test độc lập

- Dùng fixture có request key/SKU/event ID riêng; truy vấn DB theo ID của test.
- Stubbing Mockito đặt trong từng test hoặc setup rõ; không cho method khác phụ thuộc vào stubbing test trước.
- Hiểu cơ chế reset của phiên bản Spring Mockito test integration đang sử dụng; nếu reset thủ công, không reset mock trong lúc một request async vẫn đang xử lý.
- Reset HTTP stub request journal khi stub không dùng đồng thời; khi parallel, cân nhắc stub riêng/correlation ID.
- Với container class-scoped, đảm bảo Spring context không sống lâu hơn datasource/client đã dừng. Có thể dùng `@DirtiesContext(classMode = AFTER_CLASS)` khi phù hợp, chấp nhận chi phí.
- Tránh rải `@DirtiesContext` cho mọi test: annotation này làm context bị loại khỏi cache, **không dọn hộ database, topic Kafka hoặc request journal bên ngoài**.

### 10.3. Mock bean cũng ảnh hưởng context cache key

Cấu hình bean override là một phần cấu hình test context. Hai lớp có tập `@MockitoBean` hoặc qualifier khác nhau có thể cần các context riêng. Điều này bình thường khi chúng kiểm tra ranh giới khác nhau. Nhưng nếu tùy tiện đổi tên field hoặc thêm mock tràn lan, số context tăng, suite chậm và việc debug khó hơn.

Nên tổ chức các lớp có chung cấu hình phù hợp; không ép tái sử dụng một context khi dependency test có vòng đời khác nhau.

## 11. Tác dụng phụ, transaction và test hai chiều

Giữ bean thật có ý nghĩa vì hành vi thật phải tạo hoặc không tạo tác dụng phụ đúng hợp đồng. Ví dụ khi `ShippingQuoteClient` bị từ chối/timeout:

| Tình huống | Bean thật cần chạy | Dependency thay thế | Assertion hành vi |
| --- | --- | --- | --- |
| Shipping quote trả phí 15.000 | Controller, service, repository, DB | Mockito shipping gateway | Một order đúng tổng tiền, stock giảm, một outbox |
| Shipping gateway trả lỗi tạm thời | Controller, service, DB transaction | Mockito ném exception đã mô phỏng | Response theo contract; không có order/outbox/stock update ngoài dự kiến |
| Ghi outbox bị lỗi | Service, repository, DB transaction thật | Shipping mock trả hợp lệ; DB gây lỗi có kiểm soát | Order và stock rollback; không publish |
| Gateway HTTP mapping sai | HTTP shipping adapter thật | HTTP server ngoài thay bằng WireMock | Header/path/JSON/timeout đúng |
| Kafka publish lỗi | Outbox publisher, Kafka producer, broker | Hệ ngoài khác có thể stub | Outbox retryable, không đánh dấu published sai |

Một request trả HTTP 4xx/5xx không tự chứng minh DB không thay đổi. Kiểm tra database **sau khi HTTP request kết thúc và transaction hoàn tất**. Một Mockito `verify(service).create(...)` cũng không chứng minh transaction commit: verify chỉ nói rằng một phương thức được gọi.

Khi test lỗi xảy ra sau một phần lệnh ghi, cần fault injection đúng điểm để xác minh rollback thật; validation error bị chặn ở controller không đủ để kiểm tra atomicity giữa `orders` và `outbox_events`.

## 12. Những lỗi phổ biến khi thay dependency

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Mock `OrderService` trong bài API → DB | Bỏ qua nghiệp vụ và transaction | Giữ service/repository thật; chỉ thay gateway ngoài |
| Mock `JpaRepository` rồi tuyên bố SQL đúng | Không đi qua database | PostgreSQL Testcontainers và assertion sau commit |
| Dùng Mockito `@Mock` rồi tưởng service Spring nhận mock | Service vẫn dùng bean Spring khác | Dùng `@MockitoBean` hoặc cấu hình test Spring đúng |
| Dùng `@MockitoBean` nhưng bean target không tồn tại | Có thể tạo mock mới mà không override đúng | Dùng `enforceOverride = true`/name/qualifier phù hợp |
| Có nhiều bean cùng interface | Override nhầm implementation hoặc context không khởi động | Chọn bean name hoặc qualifier rõ |
| Dùng `@Primary` mà nghĩ bean production không được tạo | Bean production có thể vẫn gọi dịch vụ ngoài lúc init | Dùng conditional/profile/bean override hoặc khóa network |
| Mock HTTP client trong bài test JSON/timeout | Không kiểm tra wire protocol | Adapter thật + WireMock |
| Mock KafkaTemplate trong test publisher | Không kiểm tra topic/serializer/broker | Kafka Testcontainers |
| Spy bean có side effect khi `when(spy.method())` | Method thật chạy trong lúc khai báo stub | Dùng `doReturn` hoặc chuyển sang mock/fake thích hợp |
| `new OrderService(...)` để test Spring transaction | Không đi qua proxy | Lấy bean Spring qua `@Autowired` |
| Thay URL bằng `System.setProperty` sau context startup | Bean đã giữ URL cũ | `@DynamicPropertySource` trước khởi tạo |
| Dùng `@Transactional` trên test HTTP mong rollback DB | Server request ở thread/transaction khác | Cleanup theo ID hoặc database riêng |
| Mock dùng chung còn stubbing cũ | Test phụ thuộc thứ tự | Setup/reset đúng lifecycle, cô lập test |
| Bật tất cả dependency thật ngoài Internet | Test flaky, tạo tác dụng phụ không mong muốn | Dùng container/stub theo ranh giới và khóa production URL |

## 13. Bài tập áp dụng: thiết kế ranh giới bean cho hệ thống thanh toán

Một Spring Boot service có:

- `PaymentController` nhận `POST /payments`.
- `PaymentService` kiểm tra invoice và số tiền.
- `InvoiceRepository`, `PaymentRepository` lưu PostgreSQL.
- `FraudScreeningClient` gọi HTTP tới bên đánh giá rủi ro.
- `PaymentOutboxPublisher` gửi `PaymentCaptured` vào Kafka.
- `LedgerConsumer` gọi Ledger API qua HTTP.

Hãy thiết kế ít nhất **bốn test**. Với mỗi test ghi rõ bean thật, bean/dịch vụ được thay, fixture và assertion:

| Test | Bean/tài nguyên thật | Thay thế có chủ đích | Assertion trọng yếu |
| --- | --- | --- | --- |
| Tạo payment hợp lệ | Controller, service, repository, PostgreSQL | `FraudScreeningClient` mock trả chấp nhận; tắt publisher nếu có | Một payment, invoice PAID và outbox trong cùng transaction |
| Fraud từ chối | Controller, service, PostgreSQL | Fraud mock trả kết quả từ chối | HTTP/business error đúng; không có payment/outbox, invoice không đổi |
| Fraud HTTP contract | `HttpFraudScreeningClient` thật | Fraud HTTP server bằng WireMock | URL, header, JSON, timeout/retry đúng |
| Publish payment event | Outbox publisher, Kafka producer/broker thật | Ledger API không trong phạm vi | `PaymentCaptured` đúng topic/key/payload, outbox state đúng |
| Consumer → Ledger | Kafka consumer + HTTP client thật | Ledger API ngoài bằng HTTP stub | Đúng một request theo `eventId`, xử lý lỗi/replay theo contract |

**Câu hỏi suy luận:** nếu thay `PaymentRepository` bằng mock trong test đầu tiên, bạn còn chứng minh được ràng buộc unique của idempotency key, transaction update invoice + outbox và dữ liệu sau commit không? Câu trả lời là **không**. Những điều đó đòi hỏi repository và database thật ở ranh giới test.

**Bài tập mở rộng:** hãy giải thích khi nào `@MockitoBean(name=...)` cần thiết, và vì sao một `@TestConfiguration` tạo thêm bean `@Primary` vẫn có thể để bean HTTP production được khởi tạo. Nêu cơ chế kiểm soát outbound an toàn trong CI.

## 14. Checklist review trước khi chạy CI

- [ ] Đã mô tả ranh giới nào **phải là bean/tài nguyên thật** và ranh giới nào được phép thay.
- [ ] Controller, service, repository thật ở test xác minh HTTP → transaction → PostgreSQL.
- [ ] Thay dependency ngoài đúng một interface/bean phù hợp, không mock lan lên phần nghiệp vụ cần kiểm tra.
- [ ] Mockito `@Mock` của unit test không bị nhầm với bean override của Spring TestContext.
- [ ] `@MockitoBean`/`@TestConfiguration` sử dụng theo phiên bản Spring phù hợp.
- [ ] Với nhiều implementation, đã chọn đúng bean name/qualifier; dùng `enforceOverride` khi cần.
- [ ] Không nghĩ `@Primary` đồng nghĩa production bean bị loại bỏ.
- [ ] Nếu kiểm tra HTTP client, dùng adapter thật và HTTP stub, không mock chính client cần kiểm tra.
- [ ] Nếu kiểm tra Kafka, dùng Kafka broker thật và serializer/consumer trong phạm vi.
- [ ] PostgreSQL Testcontainers được cấu hình bằng endpoint động, schema/migration đúng.
- [ ] Fixture riêng theo request key/event ID, assertion dùng dữ liệu sau commit.
- [ ] Không dựa vào rollback của JUnit method để dọn transaction HTTP của server.
- [ ] Mock/fake state, HTTP stub journal và Spring context cache có vòng đời rõ.
- [ ] Có test cả happy path, lỗi dependency và tác dụng phụ không được phép.
- [ ] Không có cấu hình test nào khiến outbound client vô tình gọi production.
- [ ] Chạy một method, một class và cả suite đều cho kết quả tương ứng với cùng hợp đồng.

**Nguyên tắc cốt lõi:** Spring TestContext giúp chạy **bean thật** theo wiring của ứng dụng, nhưng chất lượng integration test phụ thuộc vào ranh giới mà bạn cố ý giữ hoặc thay thế. Hãy để controller, service, repository, database và messaging hoạt động thật khi đó là đối tượng kiểm chứng; chỉ mock hoặc fake những dependency nằm ngoài mục tiêu, và dùng HTTP stub khi cần kiểm tra adapter qua giao thức. Nêu chính xác những gì test **đã** và **chưa** chứng minh để bộ test đáng tin cậy trong CI.
