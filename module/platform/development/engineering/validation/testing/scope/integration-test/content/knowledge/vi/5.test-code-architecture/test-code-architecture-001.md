# Tổ chức integration test theo ranh giới và khả năng cần bảo vệ

## 1. Vì sao kiến trúc mã kiểm thử quan trọng?

Trong ứng dụng Spring, một yêu cầu nghiệp vụ có thể đi qua HTTP API, application service, repository, database, message broker và HTTP client gọi hệ thống đối tác. Kiểm thử tích hợp (*integration test*) giúp kiểm tra sự phối hợp thực sự giữa những thành phần này. Tuy nhiên, khi số lượng test tăng lên, vấn đề không còn là viết được một bài test chạy xanh mà là **tìm đúng test, hiểu test bảo vệ điều gì, sửa test khi hợp đồng thay đổi và tránh làm hỏng test khác**.

Ví dụ, nghiệp vụ đặt hàng gồm:

~~~mermaid
flowchart LR
    A[HTTP POST /orders] --> B[Order application service]
    B --> C[(PostgreSQL: orders)]
    B --> D[(PostgreSQL: outbox)]
    D --> E[Outbox publisher]
    E --> F[(Kafka)]
    F --> G[Payment consumer]
    G --> C
    B --> H[Shipping HTTP client]
    H --> I[Shipping provider]
~~~

Nếu toàn bộ test được đặt trong `ApplicationIntegrationTest` với hàng chục phương thức, cùng một cấu hình khởi động Kafka, PostgreSQL và mock của mọi service, các vấn đề sẽ xuất hiện:

- Lập trình viên sửa transaction tạo đơn nhưng không biết test nào bảo vệ tính nguyên tử giữa bảng `orders` và `outbox`.
- Một thay đổi ở HTTP provider làm nhiều bài test không liên quan phải khởi tạo lại context.
- Fixture được chia sẻ và chỉnh sửa giữa các test khiến kết quả phụ thuộc thứ tự chạy.
- Test khẳng định một lời gọi mock nhưng tên lại tuyên bố “đã gửi event qua Kafka”.
- Khi CI thất bại, phải đọc mã thiết lập dài để biết hệ thống thực sự được kiểm tra ở đâu.

Bài học này thuộc chương **Kiến trúc mã kiểm thử** của module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`. Trọng tâm là **tổ chức mã integration test theo ranh giới tích hợp và khả năng nghiệp vụ cần bảo vệ**, áp dụng với JUnit, Spring TestContext, Testcontainers, fixture, transaction, dữ liệu cô lập và vận hành ổn định trong CI.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **khả năng nghiệp vụ** (*business capability*) và **ranh giới tích hợp** (*integration boundary*).
2. Đặt tên, chia thư mục, cấu hình và nhóm test để mỗi bài có mục đích rõ ràng.
3. Thiết kế lớp hỗ trợ gồm **fixture**, **driver/client**, **probe/observer** và **infrastructure config** có trách nhiệm độc lập.
4. Chọn đúng điểm kích hoạt, thành phần chạy thật, phụ thuộc thay thế và kết quả cần quan sát.
5. Tạo ví dụ kiểm thử Spring Boot + PostgreSQL Testcontainers có thể đọc, bảo trì và mở rộng.
6. Tránh lỗi phổ biến về shared state, transaction, Spring context cache và xử lý bất đồng bộ.

## 2. Hai trục tổ chức: khả năng và ranh giới

### 2.1. Khả năng cần bảo vệ là gì?

Một **khả năng** là hành vi mang ý nghĩa cho người sử dụng hoặc hệ thống khác, có quy tắc và kết quả có thể kiểm chứng.

Ví dụ trong hệ thống đặt hàng:

- **Đặt đơn**: request hợp lệ tạo đúng một order.
- **Giữ tính nguyên tử của đơn và outbox**: hoặc ghi cả hai, hoặc không ghi gì.
- **Ghi nhận thanh toán**: event hợp lệ chuyển đơn sang `PAID` một lần.
- **Tạo vận đơn**: yêu cầu đúng được gửi sang đối tác và tracking code được lưu.
- **Ngăn tạo đơn trùng**: cùng idempotency key không tạo thêm đơn trái với hợp đồng.

Khả năng được mô tả bằng câu hỏi **“Người dùng hoặc hệ thống phụ thuộc được bảo đảm điều gì?”**. Tên test nên diễn đạt điều đó để người bảo trì không cần biết trước thiết kế nội bộ.

### 2.2. Ranh giới tích hợp là gì?

**Ranh giới** là chỗ hai thành phần giao tiếp qua một hợp đồng cụ thể: HTTP request/response, repository–database, transaction, broker message, cache hoặc API bên ngoài.

| Ranh giới | Các thành phần tham gia | Lỗi có thể xuất hiện | Điểm quan sát phù hợp |
| --- | --- | --- | --- |
| HTTP → Spring MVC | JSON, filter, controller, validation | Sai URL, deserialize, security, status | HTTP status/body/header |
| Service → PostgreSQL | Service, transaction manager, JDBC/JPA, schema | Sai SQL, constraint, transaction | Dữ liệu đã commit, lỗi constraint |
| Service → Outbox | Transaction và hai bảng liên quan | Ghi nửa chừng, outbox thiếu | Trạng thái của cả order và outbox |
| Publisher → Kafka | Serializer, topic, producer, broker | Sai topic/key/payload, cấu hình | Record đọc từ broker |
| Kafka → Consumer → DB | Deserializer, listener, retry, repository | Consumer không chạy, xử lý trùng | Business state sau khi consumer xử lý |
| HTTP client → Provider | Request mapping, URL, auth, error handling | Sai header/path/body, sai fallback | Captured request ở stub và state kết quả |
| Service → Redis | Cache key, serialization, TTL | Cache sai, stale data | Key/value/TTL và hành vi sau invalidation |

Khả năng trả lời **bảo vệ việc gì**, còn ranh giới trả lời **cần chạy qua chỗ nào để phát hiện lỗi**. Một khả năng có thể cần nhiều bài test tại các ranh giới khác nhau; một ranh giới có thể phục vụ nhiều khả năng.

### 2.3. Ghép hai trục thành test có mục đích cụ thể

Ví dụ với khả năng tạo đơn:

| Tên ca test gợi ý | Khả năng | Ranh giới chính | Điều được chứng minh |
| --- | --- | --- | --- |
| `rejectsOrderWithoutSku` | Đặt đơn hợp lệ | HTTP → MVC | Request không hợp lệ trả `400` |
| `createsOrderWithOutboxEvent` | Tạo đơn và phát sinh sự kiện | API → service → PostgreSQL | Order và outbox record cùng được lưu |
| `rollsBackOrderWhenOutboxInsertFails` | Tính nguyên tử | Service transaction → PostgreSQL | Không có partial commit |
| `publishesOrderCreatedWithCorrectKey` | Công bố sự kiện | Outbox publisher → Kafka | Broker nhận đúng event/key |
| `doesNotCreateDuplicateOrderForSameKey` | Idempotency | API → DB uniqueness | Không có duplicate order |

Không cần ghép tất cả vào một bài kiểm thử rất lớn. Mỗi bài có **một cam kết chính**, các assertion bổ sung chỉ nên làm rõ cam kết đó.

## 3. Nguyên tắc thiết kế kiến trúc test

### 3.1. Đi từ hành vi đến điểm bắt đầu và điểm quan sát

Trước khi viết code, hoàn thành phát biểu:

> Khi **[tác nhân/đầu vào]** đi vào **[ranh giới đang kiểm tra]**, hệ thống phải tạo ra **[kết quả có thể quan sát]** trong điều kiện **[fixture và phụ thuộc]**.

Ví dụ: “Khi client gửi `POST /api/orders` hợp lệ, hệ thống trả `201`, lưu order trạng thái `CREATED` và ghi một outbox event tương ứng trong PostgreSQL.”

Từ đó xác định:

1. **Điểm bắt đầu:** gọi API, gọi application service, publish message hay chạy job.
2. **Thành phần thật cần đi qua:** MVC, service, transaction, database, broker, HTTP client.
3. **Phụ thuộc có thể thay thế:** provider bên ngoài dùng stub nếu mục tiêu chỉ là outbound client.
4. **Điểm quan sát:** HTTP response, database commit, broker record, outbound request hay trạng thái nghiệp vụ cuối cùng.
5. **Định danh của test:** order ID, event ID, correlation ID hoặc namespace dành riêng.
6. **Điều nằm ngoài phạm vi:** chẳng hạn outbox tồn tại chưa chứng minh Kafka đã nhận message.

### 3.2. Một test nên thất bại vì một nhóm nguyên nhân có liên quan

Nếu test “tạo đơn, thanh toán, gửi email, tạo vận đơn” thất bại, nguyên nhân có thể nằm ở rất nhiều seam. Với tích hợp phức tạp, vẫn cần một số test luồng rộng; nhưng những rủi ro cốt lõi nên có bài test hẹp hơn, phản hồi có thể chẩn đoán.

Ưu tiên những bài có điểm kiểm tra rõ ràng:

- Order API + DB: phát hiện sai validation, transaction và persistence.
- Outbox publisher + Kafka: phát hiện sai producer config, topic, serializer.
- Kafka consumer + DB: phát hiện sai deserializer, xử lý trùng, commit.
- Shipping client + HTTP stub: phát hiện request/response mapping, retry/fallback.

### 3.3. Chia sẻ cơ chế, giữ scenario ở gần test

Những thứ **có thể tái sử dụng** gồm container config, fixture factory ổn định, HTTP client cho test và các probe đọc trạng thái. Những thứ **nên nằm ngay trong test** gồm dữ liệu đầu vào quan trọng, hành vi mong đợi, lý do của assertion và các nhánh nghiệp vụ.

Một helper tên `assertEverythingIsCorrect()` không giúp người đọc biết test đang bảo vệ điều gì. Helper `countOrderCreatedEvents(clientOrderId)` hữu ích hơn vì tên thể hiện một phép quan sát cụ thể.

## 4. Tổ chức thư mục theo khả năng và ranh giới

Một cấu trúc tham khảo cho ứng dụng Java/Spring:

~~~text
src/
└── test/
    ├── java/com/example/shop/
    │   ├── ordering/
    │   │   ├── placement/
    │   │   │   ├── PlaceOrderApiIntegrationTest.java
    │   │   │   ├── OrderOutboxAtomicityIntegrationTest.java
    │   │   │   └── PlaceOrderValidationMvcTest.java
    │   │   └── idempotency/
    │   │       └── DuplicateOrderIntegrationTest.java
    │   ├── payment/
    │   │   ├── CapturePaymentConsumerIntegrationTest.java
    │   │   └── DuplicatePaymentEventIntegrationTest.java
    │   ├── shipping/
    │   │   └── ShippingProviderHttpIntegrationTest.java
    │   └── support/
    │       ├── infrastructure/
    │       │   ├── PostgresIntegrationConfig.java
    │       │   └── KafkaPostgresIntegrationConfig.java
    │       ├── fixture/
    │       │   ├── OrderFixture.java
    │       │   └── PaymentEventFixture.java
    │       ├── driver/
    │       │   └── OrdersApiDriver.java
    │       └── probe/
    │           ├── OrderDbProbe.java
    │           └── OutboxDbProbe.java
    └── resources/
        ├── application-test.yml
        └── contracts/
            └── payment-captured-v1.json
~~~

Đây là mô hình đề xuất, không phải cấu trúc bắt buộc. Có thể thay `ordering` bằng tên bounded context/module thật, hoặc chuyển mã test sang source set `integrationTest` khi dự án lớn. Ý nghĩa của cấu trúc là:

- **`ordering/placement`:** người sửa tính năng đặt đơn tìm thấy các test bảo vệ nó.
- **`payment`:** test consumer và idempotency nằm cạnh khả năng xử lý thanh toán.
- **`shipping`:** ranh giới với provider được đặt cạnh khả năng tạo vận đơn.
- **`support/infrastructure`:** quản lý cách khởi tạo phụ thuộc test.
- **`support/fixture`:** xây dữ liệu trạng thái trước.
- **`support/driver`:** kích hoạt hành vi qua public interface.
- **`support/probe`:** đọc bằng chứng từ thành phần đích.

Thư mục test không cần phản chiếu một cách máy móc `controller/service/repository` trong production. Cấu trúc hoàn toàn theo tầng dễ dẫn đến việc test khả năng “đặt đơn” bị rải ở ba thư mục, khiến reviewer khó xác định hợp đồng được bảo vệ đủ hay chưa.

### 4.1. Khi nào thêm thư mục theo ranh giới?

Một khả năng có quá nhiều ranh giới hoặc nhiều kiểu test có thể được chia tiếp:

~~~text
ordering/placement/
├── api/
│   └── PlaceOrderApiIntegrationTest.java
├── persistence/
│   └── OrderOutboxAtomicityIntegrationTest.java
└── messaging/
    └── OrderCreatedPublisherIntegrationTest.java
~~~

Chỉ thêm cấp thư mục khi nó giải quyết vấn đề tìm kiếm và sở hữu test. Với ba file, thư mục phẳng thường dễ đọc hơn. Không nên tạo hàng chục thư mục chỉ có một file vì một mẫu kiến trúc trừu tượng.

### 4.2. Quy ước tên lớp và tên phương thức

Tên lớp nên chứa **khả năng + ranh giới/loại hành vi**; tên phương thức nên diễn đạt **kết quả**:

~~~java
class OrderOutboxAtomicityIntegrationTest {

    @Test
    void savesOrderAndOutboxEventInTheSameTransaction() { /* ... */ }

    @Test
    void rollsBackOrderWhenOutboxWriteFails() { /* ... */ }
}
~~~

So sánh với những tên khó bảo trì:

~~~java
class IntegrationTest2 {
    @Test
    void testService1() { /* ... */ }
}
~~~

Đối với nhóm test chạy bằng Gradle/JUnit Platform, nên dùng hậu tố được quy ước rõ, ví dụ `*IntegrationTest` hoặc `*MvcTest`; kết hợp JUnit 5 `@Tag` nếu CI phân nhóm theo hạ tầng.

## 5. Bốn loại mã hỗ trợ: infrastructure, fixture, driver, probe

Cần tách bốn trách nhiệm này vì chúng thay đổi bởi các nguyên nhân khác nhau.

~~~mermaid
flowchart TB
    T[Integration test: Given When Then] --> F[Fixture: tạo trạng thái trước]
    T --> D[Driver: kích hoạt hành vi]
    T --> P[Probe: quan sát kết quả]
    F --> I[Infrastructure: DB broker HTTP stub]
    D --> S[System under test]
    S --> I
    P --> I
~~~

| Thành phần | Trách nhiệm | Ví dụ tốt | Không nên làm |
| --- | --- | --- | --- |
| Infrastructure config | Dựng DB/broker, cấp connection properties, quản lý lifecycle | `PostgresIntegrationConfig` | Tự tạo order fixture và assert nghiệp vụ |
| Fixture/factory | Tạo input và trạng thái đã biết cho một scenario | `OrderFixture.pendingOrder(id)` | Khởi động container, lưu state toàn cục |
| Driver/client | Kích hoạt public interface theo đúng protocol | `OrdersApiDriver.placeOrder(input)` | Trực tiếp sửa bảng để mô phỏng API thành công |
| Probe/observer | Đọc trạng thái hoặc bằng chứng từ system under test | `OrderDbProbe.findStatus(id)` | Tự thay đổi state, ép retry hoặc bắt test pass |
| Test scenario | Nói rõ Given/When/Then và cam kết chính | `rejectsDuplicateEventId` | Giấu toàn bộ kỳ vọng bên trong framework riêng |

### 5.1. Infrastructure config: chỉ khai báo những phụ thuộc cần thiết

Với bài test PostgreSQL thật, có thể dùng Testcontainers và Spring Boot test support. Ví dụ cho **Spring Boot 3.1+** với dependency `spring-boot-testcontainers` và PostgreSQL Testcontainers:

~~~java
package com.example.shop.support.infrastructure;

import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.testcontainers.containers.PostgreSQLContainer;

@TestConfiguration(proxyBeanMethods = false)
public class PostgresIntegrationConfig {

    @Bean
    @ServiceConnection
    PostgreSQLContainer<?> postgresContainer() {
        return new PostgreSQLContainer<>("postgres:16-alpine");
    }
}
~~~

`@ServiceConnection` cho phép Spring Boot cung cấp connection details từ container cho các auto-configuration được hỗ trợ. Với ứng dụng dùng framework khác hoặc không có tiện ích này, có thể cấu hình qua `@DynamicPropertySource` và quản lý container rõ ràng.

Tạo cấu hình hạ tầng khác khi test thực sự cần thêm Kafka:

~~~text
support/infrastructure/
├── PostgresIntegrationConfig.java
├── KafkaIntegrationConfig.java
└── KafkaPostgresIntegrationConfig.java
~~~

Không bắt `PlaceOrderApiIntegrationTest` phải khởi động Kafka chỉ vì một test consumer cần Kafka. Cũng không nên dựng nhiều lớp cấu hình cho cùng một dependency set nếu chúng không mang ý nghĩa khác nhau.

### 5.2. Fixture: dữ liệu tối thiểu, giàu ý nghĩa

Fixture nên khiến precondition dễ thấy:

~~~java
package com.example.shop.support.fixture;

import java.util.UUID;

public final class OrderFixture {
    private OrderFixture() {}

    public static NewOrderRequest validOrder() {
        return new NewOrderRequest(
                UUID.randomUUID().toString(),
                "BOOK-001",
                2);
    }

    public record NewOrderRequest(
            String clientOrderId,
            String sku,
            int quantity) {}
}
~~~

**Phân biệt hai việc:**

- `OrderFixture.validOrder()` **tạo dữ liệu đầu vào**, chưa tác động vào hệ thống.
- `OrderStateSetup.persistPendingOrder(...)` **thiết lập trạng thái database**; chỉ dùng cho scenario mà việc tạo order qua API không nằm trong mục tiêu test, chẳng hạn chuẩn bị trạng thái đầu cho Kafka consumer.

Fixture nên thể hiện những giá trị quyết định hành vi trong test. Nếu kiểm tra duplicate key, giữ rõ cùng một key qua hai request. Nếu kiểm tra quantity không hợp lệ, để `quantity = 0` ngay trong test hoặc factory tên `orderWithInvalidQuantity()`, tránh một setter ẩn trong helper.

### 5.3. Driver: nói bằng ngôn ngữ của giao diện công khai

Driver phục vụ việc tạo HTTP request, publish message hoặc kích hoạt job:

~~~java
public final class OrdersApiDriver {
    private final MockMvc mvc;
    private final ObjectMapper json;

    public OrdersApiDriver(MockMvc mvc, ObjectMapper json) {
        this.mvc = mvc;
        this.json = json;
    }

    public ResultActions placeOrder(Object input) throws Exception {
        return mvc.perform(post("/api/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content(json.writeValueAsString(input)));
    }
}
~~~

Trong ví dụ này, mã gọi `post` đến từ `MockMvcRequestBuilders.post`, `ResultActions` từ Spring Test và `ObjectMapper` từ Jackson. Driver **không nên quyết định request nào phải được chấp nhận**; test sẽ gọi `andExpect(status().isCreated())` hoặc `andExpect(status().isBadRequest())` theo scenario. Giữ assertion trong test giúp người đọc biết hợp đồng cần bảo vệ.

Không tạo driver nếu chỉ có một test với một request rất ngắn. Mã hỗ trợ chỉ có ích khi nó loại bỏ sự lặp lại thực sự hoặc đóng gói protocol phức tạp.

### 5.4. Probe: quan sát bằng chứng độc lập với đường kích hoạt

Probe có thể dùng JDBC, repository đọc, HTTP GET, test consumer hoặc WireMock request journal để xác nhận tác động sau khi hệ thống xử lý.

~~~java
package com.example.shop.support.probe;

import org.springframework.jdbc.core.JdbcTemplate;

public final class OrderDbProbe {
    private final JdbcTemplate jdbc;

    public OrderDbProbe(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public int countOrders(String clientOrderId) {
        Integer count = jdbc.queryForObject(
                """
                SELECT COUNT(*)
                FROM orders
                WHERE client_order_id = ?
                """,
                Integer.class, clientOrderId);
        return count;
    }

    public int countOutboxEvents(String clientOrderId) {
        Integer count = jdbc.queryForObject(
                """
                SELECT COUNT(*)
                FROM outbox_events
                WHERE aggregate_key = ? AND event_type = 'OrderCreated'
                """,
                Integer.class, clientOrderId);
        return count;
    }
}
~~~

Probe trả về dữ liệu. Test là nơi quyết định “phải bằng một”, “phải rỗng” hoặc “phải chuyển sang trạng thái PAID”. Điều đó tránh kết hợp lẫn lộn giữa truy vấn, logic kiểm tra và cleanup.

Nếu mục tiêu kiểm tra API-only contract, probe có thể là HTTP response; không nhất thiết luôn có database probe. Ngược lại, nếu mục tiêu là DB persistence, chỉ kiểm tra repository mock sẽ không đủ.

## 6. Ví dụ hoàn chỉnh: bảo vệ khả năng tạo đơn và outbox

### 6.1. Hợp đồng giả định

Ứng dụng có `POST /api/orders` nhận `clientOrderId`, `sku`, `quantity`, trả `201 Created` và JSON chứa `clientOrderId`, `status`. Service phải ghi cả order và outbox record trong cùng transaction ở PostgreSQL.

Phạm vi bài test:

- **When:** gửi request qua Spring MVC.
- **Thành phần thật:** controller, service, transaction manager, persistence và PostgreSQL.
- **Then:** HTTP trả `201`, database có đúng một order trạng thái `CREATED` và đúng một `OrderCreated` outbox record gắn với ID đã gửi.
- **Không kết luận:** Kafka đã nhận sự kiện hoặc HTTP socket/TLS thực đã hoạt động. `MockMvc` chạy qua Spring MVC test infrastructure.

### 6.2. Test sử dụng fixture và probe

~~~java
package com.example.shop.ordering.placement;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.example.shop.support.fixture.OrderFixture;
import com.example.shop.support.infrastructure.PostgresIntegrationConfig;
import com.example.shop.support.probe.OrderDbProbe;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.ResultActions;
import org.springframework.http.MediaType;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

@Tag("infra")
@SpringBootTest
@AutoConfigureMockMvc
@Import(PostgresIntegrationConfig.class)
class PlaceOrderApiIntegrationTest {

    @Autowired MockMvc mvc;
    @Autowired ObjectMapper json;
    @Autowired JdbcTemplate jdbc;

    @Test
    void createsOrderAndCorrespondingOutboxEvent() throws Exception {
        // Given: dữ liệu riêng của scenario, không dựa vào test khác.
        var input = OrderFixture.validOrder();
        var db = new OrderDbProbe(jdbc);

        // When: thực sự đi qua Spring MVC và service.
        ResultActions result = mvc.perform(post("/api/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content(json.writeValueAsString(input)));

        // Then: kiểm tra hợp đồng HTTP.
        result.andExpect(status().isCreated())
                .andExpect(jsonPath("$.clientOrderId")
                        .value(input.clientOrderId()))
                .andExpect(jsonPath("$.status").value("CREATED"));

        // Then: kiểm tra persistence và outbox trên PostgreSQL thật.
        assertThat(db.countOrders(input.clientOrderId()))
                .isEqualTo(1);
        assertThat(db.countOutboxEvents(input.clientOrderId()))
                .isEqualTo(1);
    }
}
~~~

Ví dụ giả định tên controller, schema, migration và contract đã tồn tại đúng như mô tả. Nó cần những thư viện test tương ứng với JUnit 5, Spring Boot Test, Spring JDBC, AssertJ, Jackson, Testcontainers và PostgreSQL. Nếu ứng dụng dùng Spring Security, phải thêm authentication/CSRF test setup cho endpoint theo cấu hình thực.

**Vì sao cấu trúc này dễ bảo trì?**

- Test nằm trong `ordering/placement`, tên cho biết khả năng được bảo vệ.
- Fixture tạo dữ liệu ở gần trạng thái đầu mà test cần.
- Điểm kích hoạt là giao diện công khai của API.
- Probe chỉ đóng gói SQL dùng để quan sát; assertion nghiệp vụ vẫn hiện ra trong test.
- Config PostgreSQL nằm tại một nơi có trách nhiệm hạ tầng.
- Không cần Kafka vì test chỉ bảo vệ sự tồn tại của outbox record.

**Giới hạn quan trọng:** ca thành công trên chưa chứng minh đầy đủ yêu cầu “hai bảng rollback cùng nhau khi lỗi”. Cần thêm test lỗi làm outbox insert thất bại có kiểm soát, rồi kiểm tra cả hai bảng không có bản ghi sau khi transaction kết thúc. Tổ chức test này cạnh bài thành công trong `OrderOutboxAtomicityIntegrationTest`.

### 6.3. Trường hợp rollback thuộc cùng khả năng nhưng scenario riêng

~~~text
Given:
  Đầu vào tạo đơn với clientOrderId = X
  Hệ thống có điều kiện gây lỗi ghi outbox có kiểm soát
When:
  Gửi request tạo đơn qua API hoặc gọi application service
Then:
  Nhận lỗi theo hợp đồng của hệ thống
  Không có order X được commit
  Không có outbox OrderCreated cho X
~~~

Nếu sử dụng kỹ thuật *failure injection*, đảm bảo chính transaction/persistence thật đang được kiểm tra. Mock toàn bộ repository có thể chỉ kiểm tra điều khiển ngoại lệ ở service, không chứng minh PostgreSQL rollback.

## 7. Tổ chức test messaging theo khả năng consumer và producer

Messaging cần phân biệt ranh giới theo chiều đi:

~~~mermaid
flowchart LR
    O[(Outbox DB)] --> P[Publisher]
    P --> K[(Kafka)]
    K --> C[Payment listener]
    C --> D[(Orders DB)]
    T1[Test producer] -. quan sát record .-> K
    T2[Test consumer] -. quan sát state .-> D
~~~

### 7.1. Producer test

- **Khả năng:** công bố `OrderCreated`.
- **Điểm bắt đầu:** kích hoạt publisher xử lý outbox fixture.
- **Phụ thuộc thật:** publisher/serializer và Kafka; cần PostgreSQL nếu publisher đọc outbox.
- **Điểm quan sát:** test consumer đọc đúng topic, key, version và payload từ Kafka.
- **Không kết luận:** downstream consumer đã xử lý thành công.

### 7.2. Consumer test

- **Khả năng:** ghi nhận thanh toán khi nhận `PaymentCaptured`.
- **Điểm bắt đầu:** publish message vào broker thử nghiệm.
- **Phụ thuộc thật:** Kafka, listener/deserializer, service và DB.
- **Điểm quan sát:** order thay đổi `PENDING → PAID` và gắn đúng payment ID.
- **Không kết luận:** producer production đã tạo message đúng, nếu producer không thuộc test.

Một đoạn scenario cho consumer với JUnit/Awaitility (giả định các helper đã có cấu hình Kafka + DB và fixture đã commit):

~~~java
@Test
void capturedPaymentMovesOrderToPaid() throws Exception {
    String orderId = orderStateSetup.persistPendingOrder();
    String eventId = UUID.randomUUID().toString();

    kafkaTemplate.send(
            "payments.captured",
            orderId,
            new PaymentCaptured(eventId, orderId))
        .get(5, TimeUnit.SECONDS);

    await()
        .atMost(Duration.ofSeconds(15))
        .pollInterval(Duration.ofMillis(200))
        .untilAsserted(() ->
            assertThat(orderDbProbe.statusOf(orderId)).isEqualTo("PAID"));
}
~~~

Đây là **mẫu scenario**, không phải lớp Java độc lập: `orderStateSetup`, `kafkaTemplate`, `PaymentCaptured` và `orderDbProbe` phải được triển khai phù hợp dự án. Ack từ `send().get(...)` chỉ chứng minh producer hoàn tất theo cấu hình, chưa chứng minh consumer đã xử lý. Điều kiện chờ phải là trạng thái nghiệp vụ cuối, không phải một `Thread.sleep(...)` cố định.

### 7.3. Tránh để messaging test dùng chung state ẩn

Nếu nhiều bài test cùng topic, phải xác định cách tách `eventId`, message key, consumer group và offset. Đừng để bài A đọc message của bài B. Các chiến lược thường gặp gồm topic hoặc consumer group test riêng, correlation key duy nhất, reset offset có kiểm soát và giới hạn parallelism cho những test không thể cô lập.

Chỉ dùng container và fixture chung nếu lifecycle rõ ràng; state nghiệp vụ phải vẫn độc lập giữa các scenario.

## 8. Tổ chức test HTTP phụ thuộc bên ngoài

Một khả năng khác là tạo vận đơn qua HTTP client. Giả sử application service gửi request tới shipping provider, sau đó lưu tracking code. Trong integration test nội bộ, có thể giữ **HTTP client thật** và thay provider bằng **HTTP stub như WireMock**.

~~~mermaid
flowchart LR
    T[Test: create shipment] --> S[Shipping service]
    S --> C[HTTP client thật]
    C --> W[WireMock: phản hồi có kiểm soát]
    S --> D[(Shipment DB)]
    T -. verify request .-> W
    T -. verify tracking .-> D
~~~

Cách tổ chức:

~~~text
shipping/
├── ShippingProviderHttpIntegrationTest.java
└── fixtures/
    ├── provider-success.json
    └── provider-rate-limit.json
~~~

Một test điển hình:

1. **Given:** stub trả `201` và tracking code `TRK-123` khi nhận request đúng.
2. **When:** kích hoạt service/API tạo vận đơn, giữ HTTP client thật.
3. **Then:** WireMock nhận đúng path, method, headers và JSON; shipment trong DB được lưu tracking code `TRK-123`.
4. **Negative path:** stub trả `429` hoặc timeout; test xác minh retry/fallback và state theo hợp đồng.

Probe ở đây gồm **request journal của stub** và **database readback**. Chúng cho biết request do client tạo đã đi qua giao thức HTTP và service xử lý response thế nào. Chúng **không chứng minh** shipping provider thực ngoài môi trường test đáp ứng đúng; việc đó cần contract verification hoặc kiểm tra riêng với provider.

Không nên đặt cấu hình WireMock vào `BaseIntegrationTest` áp dụng cho tất cả các tính năng khác, vì như vậy đặt hàng không gọi provider cũng phải mang theo stub và các thuộc tính của nó.

## 9. Test kit nên chia sẻ bao nhiêu?

Một số dự án sớm tạo một “framework test” với rất nhiều builder, base class, annotation tùy chỉnh và DSL. Abstraction quá sớm khiến người đọc phải điều hướng qua nhiều file để biết test đang làm gì.

### 9.1. Chỉ trích xuất khi cơ chế lặp lại đã ổn định

**Nên trích xuất**:

- Testcontainer configuration với dependency set được dùng lặp lại.
- Helper cấp ID/correlation duy nhất.
- Fixture factory tạo trạng thái chuẩn nhiều bài dùng.
- Probe đọc order hoặc outbox theo định danh.
- Client/driver cho API, Kafka hoặc HTTP protocol phức tạp.

**Giữ trong scenario**:

- Dữ liệu đặc biệt gây ra hành vi.
- Điều kiện thành công và thất bại.
- Thứ tự hành động mang ý nghĩa nghiệp vụ.
- Assertion về status, event type, quantity, trạng thái đã commit.
- Giới hạn mà bài test có thể kết luận.

### 9.2. Chọn composition trước inheritance

Dễ có một lớp cha như:

~~~java
abstract class BaseIntegrationTest {
    // PostgreSQL + Kafka + Redis + WireMock + authentication
    // Fixture toàn cục và @BeforeEach dọn mọi bảng
}
~~~

Thiết kế này tạo phụ thuộc ẩn: mọi test khởi động nhiều dịch vụ, subclass khó thay hạ tầng, cleanup tác động ngoài ý muốn.

Tốt hơn là chọn dependency theo nhu cầu từng lớp:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
@Import(PostgresIntegrationConfig.class)
class PlaceOrderApiIntegrationTest {
    // Chỉ cần PostgreSQL.
}
~~~

Với test messaging cần Kafka + PostgreSQL, dùng `@Import(KafkaPostgresIntegrationConfig.class)` hoặc một composed annotation có trách nhiệm rõ. Không tạo nhiều annotation tùy chỉnh chỉ để giấu ba dòng annotation thông dụng.

### 9.3. Một abstraction có “giá sử dụng”

Trước khi thêm helper, hỏi:

- Người viết test có còn nhìn thấy rõ Given/When/Then không?
- Tên helper mô tả thao tác hay che mất assertion?
- Helper tạo shared mutable state không?
- Helper phụ thuộc vào implementation private của production không?
- Nếu đổi hợp đồng API, mã test cần sửa ở những vị trí hợp lý không?

Ví dụ, `ordersApi.placeOrder(request)` là driver ổn định nếu nhiều test cùng dùng HTTP endpoint. Nhưng `testEverythingForOrder(request)` vừa gửi HTTP, vừa đọc DB, vừa assert event, vừa cleanup thì gom quá nhiều trách nhiệm.

## 10. Transaction và dữ liệu cô lập là một phần của kiến trúc

### 10.1. Không dùng rollback để che trạng thái thật

Trong Spring TestContext, `@Transactional` đặt ở test có thể tạo transaction test rồi rollback. Điều này hữu ích với một số repository test, nhưng dễ dẫn đến kết luận sai khi mục tiêu là xác minh commit:

- Với `MockMvc` chạy cùng thread, phần xử lý có thể tham gia transaction test, nên test đọc được dữ liệu chưa commit.
- Với HTTP server hoặc consumer ở thread khác, transaction test không tự bao phủ các transaction phía server.
- Một test cần chứng minh atomic rollback phải quan sát trạng thái **sau khi transaction được kết thúc**, không chỉ assert rằng method `save` đã được gọi.

Vì vậy, với API/service integration test xác minh commit, đừng thêm `@Transactional` theo thói quen. Thiết kế cleanup hoặc schema độc lập rõ ràng hơn.

### 10.2. Mỗi bài test tự sở hữu dữ liệu

Dùng khóa duy nhất cho dữ liệu phát sinh:

~~~java
String clientOrderId = UUID.randomUUID().toString();
String eventId = UUID.randomUUID().toString();
~~~

Query phải gắn với khóa của scenario:

~~~sql
SELECT status
FROM orders
WHERE client_order_id = ?;
~~~

Tránh khẳng định “bảng `orders` có dữ liệu” bằng `COUNT(*) > 0`; kết quả có thể do test khác để lại.

### 10.3. Các chiến lược cleanup

| Tình huống | Cách làm có thể phù hợp | Nguy cơ cần kiểm soát |
| --- | --- | --- |
| Test repository với transaction rollback hợp lệ | Dùng test-managed rollback | Không dùng để kiểm tra commit thực |
| API/server và DB thật | Dọn record theo ID, schema riêng hoặc container riêng | Không xóa record của test khác |
| Consumer Kafka → DB | Fixture được commit trước publish, cleanup sau khi consumer hoàn tất | Race khi consumer còn đang chạy |
| Test dùng Redis | Key prefix riêng, cleanup theo prefix | `FLUSHALL` ảnh hưởng test song song |
| Test dùng topic Kafka chung | Key/eventId riêng, consumer group phù hợp | Offset hoặc message bị test khác đọc |
| HTTP stub dùng chung | Reset mappings/request journal đúng vòng đời | Test A bắt nhầm request của test B |

Nếu test chạy song song, không dùng cleanup kiểu `TRUNCATE orders` khi các test khác còn truy cập chung schema. Cân nhắc isolation theo container/schema riêng, khóa/namespace hoặc giảm parallelism tại nhóm không thể cách ly.

### 10.4. Fixture qua API hay trực tiếp vào database?

Câu trả lời phụ thuộc ranh giới cần bảo vệ:

- Khi test **API tạo đơn**, gửi request qua API để tạo đơn; không chỉ insert trực tiếp rồi kết luận API đúng.
- Khi test **consumer xử lý thanh toán**, có thể tạo một order `PENDING` bằng setup repository/JDBC nếu mục tiêu là listener + DB và API tạo đơn đã có test riêng.
- Khi test **JPA mapping/schema**, có thể dùng repository hoặc JDBC để thiết lập dữ liệu, nhưng assertion phải bảo vệ tương tác thật đang được kiểm tra.

Fixture setup qua đường ngắn nhất hợp lệ thường làm test nhanh và tập trung hơn. Tuy nhiên, nếu dùng SQL trực tiếp để tạo state không thể xuất hiện trong production, phải ghi rõ lý do.

## 11. Spring TestContext và vòng đời container

### 11.1. Tránh mỗi lớp test tạo một context không cần thiết

Spring TestContext cache application context cho các lớp có cấu hình tương thích. Những thứ có thể thay cache key gồm cấu hình context, active profiles, properties, test overrides và các customizers. Nếu mỗi lớp `@SpringBootTest` có properties hoặc mock riêng tùy tiện, ứng dụng có thể khởi động lại nhiều lần.

Nên:

- Giữ config tương thích khi các test thật sự có cùng dependency set.
- Dùng `@DirtiesContext` khi test thực sự làm bẩn Spring context, không dùng như biện pháp cleanup dữ liệu mặc định.
- Không thay các Spring bean tùy tiện giữa test bằng state mutable toàn cục.
- Chia context của database test và messaging test khi chúng có dependency set khác nhau.

### 11.2. Đồng bộ vòng đời container với context

Có hai phong cách phổ biến:

1. **Container do Spring quản lý** qua `@Bean` + `@ServiceConnection` khi dùng Spring Boot có hỗ trợ. Vòng đời gắn với context.
2. **Container do JUnit/Testcontainers quản lý** qua `@Testcontainers`, `@Container` và properties động.

Cả hai đều có thể đúng. Cần hiểu rủi ro khi container static gắn vòng đời **một test class** nhưng Spring context chứa URL/port lại được cache và tái sử dụng ở class khác sau khi container cũ dừng. Khi đó test sau có thể dùng connection settings tới container không còn chạy.

Đừng khắc phục lỗi bằng cách đặt container static mutable trong helper tùy tiện. Chọn một mô hình lifecycle thống nhất; nếu muốn tái sử dụng context, bảo đảm container sống đủ lâu và việc cleanup vẫn độc lập.

### 11.3. Không coi việc “khởi động tất cả” là thước đo chất lượng

Một bài `@WebMvcTest` có thể bảo vệ JSON validation tốt hơn một `@SpringBootTest` dài dòng chỉ assert HTTP `200`. Một bài service + PostgreSQL test phát hiện constraint thực mà mock repository không phát hiện được. Thiết kế đúng là **đủ thành phần thật để kiểm tra ranh giới quan trọng**, không phải số container càng nhiều càng tốt.

## 12. Thiết kế assertion để bảo vệ hợp đồng, không khóa chặt implementation

Một test bền vững nên chứng minh **đầu ra có thể quan sát**:

~~~text
Given: order X đang PENDING
When: nhận PaymentCaptured(eventId=E, orderId=X)
Then: order X chuyển PAID, gắn paymentId đúng
And: gửi lại E không làm tăng số lần ghi nhận thanh toán
~~~

Trong khi đó, các assertion kiểu:

~~~java
verify(orderRepository, times(1)).save(any());
verify(eventHandler).handle(any());
~~~

chỉ chứng minh tương tác với mock, nếu các thành phần đã mock. Chúng có thể có giá trị trong unit/component test, nhưng không thay thế bằng chứng database hoặc broker thật của integration test.

### 12.1. Khi cần kiểm tra chi tiết nội bộ?

Có thể assert chi tiết nội bộ nếu chính nó là **hợp đồng tích hợp**: topic Kafka, event schema version, idempotency key, unique constraint, HTTP authentication header hoặc outbox atomicity. Không nên assert private method nào được gọi và thứ tự các lời gọi không ảnh hưởng hành vi.

### 12.2. Tránh xác nhận bằng cùng một đường có thể sai

Nếu producer và test cùng dùng một bộ serializer có lỗi giống nhau để tạo rồi đọc event, test có thể tự xác nhận dữ liệu sai. Với yêu cầu tương thích message/contract, có thể dùng payload mẫu chuẩn độc lập hoặc consumer giải mã theo schema contract đã xác nhận. Với database, nên cân nhắc quan sát qua JDBC/SQL độc lập nếu mục tiêu là xác minh persistence mapping, tránh kiểm tra duy nhất qua cùng method repository đang được thử.

### 12.3. Quan sát sự kiện bất đồng bộ bằng điều kiện cuối

Với consumer, job hoặc outbox publisher, không khẳng định ngay sau khi gửi:

~~~java
kafkaTemplate.send(topic, key, event).get(5, TimeUnit.SECONDS);
// Chỉ chứng minh broker đã phản hồi theo producer settings.
~~~

Dùng Awaitility hoặc polling có deadline để chờ business state:

~~~java
await()
    .atMost(Duration.ofSeconds(15))
    .untilAsserted(() -> assertThat(orderProbe.statusOf(orderId))
            .isEqualTo("PAID"));
~~~

Không gắn timeout quá dài để che lỗi. Thời gian phù hợp phải được đo và điều chỉnh theo CI.

## 13. Khả năng truy vết từ yêu cầu đến test

Cấu trúc theo khả năng cho phép liên hệ trực tiếp yêu cầu và bài test:

| Khả năng | Điều kiện/hợp đồng | Test bảo vệ | Hạ tầng cần |
| --- | --- | --- | --- |
| Đặt đơn | Request thiếu `sku` bị từ chối | `PlaceOrderValidationMvcTest` | Spring MVC slice |
| Đặt đơn | Order + outbox cùng tồn tại | `PlaceOrderApiIntegrationTest` | PostgreSQL |
| Tính nguyên tử | Ghi outbox lỗi khiến order rollback | `OrderOutboxAtomicityIntegrationTest` | PostgreSQL |
| Công bố event | `OrderCreated` có key/payload đúng | `OrderCreatedPublisherIntegrationTest` | Kafka, có thể thêm DB |
| Ghi nhận thanh toán | Event chuyển order sang `PAID` | `CapturePaymentConsumerIntegrationTest` | Kafka + PostgreSQL |
| Idempotency | Event trùng không tạo tác động trùng | `DuplicatePaymentEventIntegrationTest` | Kafka + PostgreSQL |
| Vận chuyển | Request provider đúng hợp đồng | `ShippingProviderHttpIntegrationTest` | HTTP stub, DB nếu có lưu kết quả |

Bảng trên là **bản đồ bảo vệ** (*test coverage map*) ở mức hành vi, hữu ích khi review thay đổi. Nó không thay thế coverage theo dòng code và không tuyên bố rằng chỉ có một bài test đã chứng minh toàn hệ thống.

### 13.1. Thêm tag nhưng không để tag quyết định kiến trúc thư mục

JUnit 5 có `@Tag`:

~~~java
@Tag("infra")
@SpringBootTest
class PlaceOrderApiIntegrationTest { /* ... */ }

@Tag("fast")
@WebMvcTest(OrderController.class)
class PlaceOrderValidationMvcTest { /* ... */ }
~~~

Thư mục/cấu trúc package cho biết **khả năng nào đang được bảo vệ**. Tag cho biết **chính sách chạy** (nhanh, cần hạ tầng, nhóm rủi ro). Hai việc này khác nhau, có thể phối hợp.

Nếu CI dùng Gradle, có thể tạo task test lọc `includeTags("infra")` và task khác loại trừ tag này. Nhưng phải kiểm tra test được discovery và chạy đúng; không suy luận test đã được thực thi chỉ vì build thành công. Cùng một test không nên bị vô tình bỏ khỏi mọi lane do thiếu tag.

### 13.2. Khi nào tách thành module/source set riêng?

Bắt đầu với `src/test/java` là đủ cho nhiều dự án. Khi suite tăng, cân nhắc `src/integrationTest/java` hoặc module kiểm thử riêng nếu cần:

- Dependency test khác biệt lớn (Testcontainers, Kafka, WireMock).
- Chính sách CI chạy khác biệt và cần hạ tầng riêng.
- Có nhiều test kit chung giữa các module.
- Cần hạn chế dependency của bài API test với implementation của module khác.

Nếu tách source set, cần cấu hình Gradle/Maven test discovery, classpath, report và fixture tương ứng. Không nhất thiết tách chỉ vì tên “integration test”; hãy cân nhắc chi phí duy trì build và khả năng tìm code theo capability.

## 14. Các phản mẫu kiến trúc thường gặp

| Phản mẫu | Vì sao có vấn đề | Cách sửa |
| --- | --- | --- |
| Một `AllIntegrationTests` chứa mọi kịch bản | Không có khả năng sở hữu rõ, khó chẩn đoán | Tách lớp theo capability và seam |
| Test package phản chiếu duy nhất `controller/service/repository` | Hành vi nghiệp vụ bị phân tán | Đặt test theo bounded context/capability, chia seam khi cần |
| Base class khởi động DB + Kafka + Redis cho mọi test | Lãng phí hạ tầng và phụ thuộc ẩn | Config hạ tầng tối thiểu theo nhóm |
| Helper `runScenarioAndAssertAll` | Che precondition và kết quả quan trọng | Tách fixture, driver, probe; giữ Then trong test |
| Shared mutable fixture static | Test phụ thuộc thứ tự và chạy song song thất bại | Fixture tạo mới theo test, ID duy nhất |
| Chỉ `verify(mock).save(...)` cho bài test persistence | Không xác minh SQL/transaction | Dùng PostgreSQL thật và DB probe |
| Gọi trực tiếp listener để tuyên bố Kafka integration | Không kiểm tra broker, routing, deserialize | Publish message vào broker test và chờ state |
| Dùng `@Transactional` trên mọi test API | Dễ xác nhận dữ liệu chưa commit | Thiết kế commit boundary và cleanup rõ |
| Dùng `Thread.sleep` chờ consumer | Chậm và flaky | Poll trạng thái cuối với deadline |
| Stub tất cả phụ thuộc, kể cả seam cần kiểm tra | Test không phát hiện cấu hình thật | Giữ component quan trọng chạy thật |
| Assert toàn bộ record/các internal call không cần thiết | Test vỡ khi refactor vô hại | Assert hợp đồng và business state |
| Dùng cleanup toàn bảng khi chạy song song | Test xóa state của nhau | Cô lập schema/ID/container hoặc điều chỉnh parallelism |

## 15. Quy trình thêm một integration test vào dự án

Khi có yêu cầu mới, thực hiện theo trình tự:

1. **Đặt tên khả năng:** ví dụ “Ghi nhận thanh toán một lần”.
2. **Viết cam kết:** nhận hai bản sao của event `PaymentCaptured(E)` vẫn chỉ tạo một tác động nghiệp vụ.
3. **Xác định rủi ro:** Kafka listener, duplicate processing, DB uniqueness/transaction.
4. **Chọn điểm bắt đầu:** publish message vào Kafka thử nghiệm.
5. **Chọn điểm quan sát:** payment ledger hoặc order state sau khi consumer hoàn tất.
6. **Chọn hạ tầng:** Kafka + PostgreSQL thật; service ngoài phạm vi có thể dùng stub nếu cần.
7. **Đặt file test:** `payment/DuplicatePaymentEventIntegrationTest.java`.
8. **Tạo fixture:** order `PENDING` đã commit, `eventId` duy nhất cho scenario.
9. **Viết Given/When/Then rõ:** gửi hai lần cùng ID; await state cuối; kiểm tra không có hai tác động.
10. **Trích xuất hỗ trợ cần thiết:** setup state và probe theo ID, không trích xuất assertion nghiệp vụ.
11. **Đảm bảo cô lập:** message key/group, cleanup và timeout phù hợp parallel CI.
12. **Đưa vào đúng nhóm chạy:** JUnit tag và job CI; xác minh test thật sự được thực thi.

Một review tốt nên kiểm tra được khả năng nào được bảo vệ chỉ bằng tên lớp và phần Given/When/Then, sau đó đọc driver/probe khi cần hiểu ranh giới kỹ thuật.

## 16. Bài tập thực hành

### Bài tập 1 — Sắp xếp lại cấu trúc test

Dự án hiện có:

~~~text
src/test/java/com/example/shop/
├── ControllerTest.java
├── ServiceIntegrationTest.java
├── DatabaseIT.java
└── CommonBaseIntegrationTest.java
~~~

`ControllerTest` kiểm tra validation đặt đơn và tạo vận đơn; `ServiceIntegrationTest` kiểm tra thanh toán lặp và outbox; `DatabaseIT` kiểm tra unique constraint. Hãy đề xuất tên lớp/thư mục mới theo khả năng và ranh giới, giữ config hạ tầng trong `support/infrastructure`.

**Gợi ý đáp án:** nhóm `ordering/placement` (validation và outbox), `ordering/idempotency` (constraint chống đơn trùng nếu đúng yêu cầu), `payment` (event trùng), `shipping` (tạo vận đơn). Chỉ tách support cho helper thực sự chia sẻ; không ép mọi test dùng chung base class.

### Bài tập 2 — Tìm assertion sai phạm vi

Một bài test đặt tên `publishesOrderCreatedToKafka` nhưng chỉ gọi `orderService.createOrder(...)` và kiểm tra `outboxRepository.save(...)` bằng mock. Hãy chỉ ra điểm chưa được chứng minh.

**Gợi ý đáp án:** chưa có broker, serializer, producer/topic và record thực; bài test chỉ thấy một lời gọi mock. Muốn bảo vệ Kafka publishing, cần kích hoạt publisher qua giao diện thích hợp và đọc record từ Kafka thật bằng test consumer. Nếu mục tiêu chỉ là outbox persistence, đổi tên và dùng PostgreSQL thật.

### Bài tập 3 — Tổ chức fixture và probe

Một test consumer dùng `SELECT COUNT(*) FROM payments` rồi assert lớn hơn 0 sau khi publish event. CI đôi khi xanh dù consumer đã ngừng hoạt động. Hãy sửa setup và assertion.

**Gợi ý đáp án:** tạo order ID và event ID riêng, fixture order `PENDING` đã commit, publish message với ID ấy, polling trạng thái theo order ID/event ID; assert payment ledger có **đúng một** tác động tương ứng. Không dựa vào tổng số bản ghi của cả suite.

### Bài tập 4 — Tối ưu hạ tầng mà vẫn giữ ranh giới

Một base test class khởi động PostgreSQL, Kafka và Redis; cả test validation HTTP cũng thừa hưởng. Hãy đề xuất composition config theo các capability và giải thích khi nào một test cần nhiều container cùng lúc.

**Gợi ý đáp án:** HTTP validation dùng MVC slice; API + persistence dùng PostgreSQL; Kafka consumer + persistence dùng Kafka và PostgreSQL; chỉ dùng Redis nếu behavior liên quan cache. Tối ưu việc chia sẻ context/container nhưng không chia sẻ trạng thái nghiệp vụ giữa test.

## 17. Checklist đánh giá kiến trúc test

- [ ] Mỗi lớp test có tên cho biết **khả năng và ranh giới** được bảo vệ.
- [ ] Test nằm cạnh capability mà developer sẽ sửa khi yêu cầu thay đổi.
- [ ] Điểm bắt đầu bao phủ đúng giao diện đang có rủi ro.
- [ ] Phụ thuộc thật và phụ thuộc thay thế được lựa chọn rõ ràng.
- [ ] Assertion chính kiểm tra hợp đồng hoặc business state, không chỉ lời gọi mock.
- [ ] Fixture, driver, probe và infrastructure config không gánh lẫn trách nhiệm.
- [ ] Scenario giữ Given/When/Then dễ đọc, không bị helper che khuất.
- [ ] Fixture dùng ID riêng, không có shared mutable state bất ngờ.
- [ ] Có cách quan sát trạng thái đã commit khi mục tiêu là transaction.
- [ ] Messaging/job bất đồng bộ có điều kiện chờ và timeout hữu hạn.
- [ ] Context/container lifecycle khớp với cách tái sử dụng trong Spring TestContext.
- [ ] Cleanup và parallelism không làm bài test xóa hoặc đọc nhầm dữ liệu khác.
- [ ] JUnit/CI phát hiện và chạy đúng bài test theo tag/source set đã cấu hình.
- [ ] Khi test thất bại, log/correlation và ranh giới giúp định vị nguyên nhân.
- [ ] Biết rõ bài test **chưa chứng minh** những thành phần nào ngoài phạm vi.

## 18. Kết luận

Tổ chức integration test bền vững cần **hai trục nhất quán**:

- **Khả năng nghiệp vụ cần bảo vệ** quyết định test thuộc nhóm nào và tên scenario thể hiện cam kết gì.
- **Ranh giới tích hợp** quyết định test phải đi qua interface nào, cần phụ thuộc thật nào và quan sát bằng chứng ở đâu.

Bên trong mỗi capability, giữ mã hỗ trợ có vai trò cụ thể: infrastructure để chạy môi trường, fixture để tạo dữ liệu, driver để kích hoạt hành vi và probe để quan sát kết quả. JUnit, Spring TestContext, Testcontainers, transaction và cơ chế cô lập dữ liệu sẽ tạo ra bộ test dễ hiểu, đủ tin cậy và dễ duy trì khi chạy trong CI.
