# Tách mã kiểm thử, fixture, client hỗ trợ và cấu hình môi trường

> **Chương:** Kiến trúc mã kiểm thử  
> **Phạm vi module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và các phụ thuộc bên ngoài. Bài học minh họa bằng Java, JUnit Jupiter, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu nhằm duy trì bộ test ổn định trong CI.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao một lớp integration test chứa toàn bộ SQL, JSON, cấu hình container và assertion thường khó hiểu, khó sửa và dễ gây rò trạng thái giữa các test.
2. Phân biệt trách nhiệm của **test case**, **fixture**, **client hỗ trợ**, **lớp quan sát/truy vấn** và **cấu hình môi trường test**.
3. Thiết kế cấu trúc mã kiểm thử theo ranh giới nghiệp vụ, tránh tạo một framework test phức tạp hơn chính tính năng đang kiểm chứng.
4. Tổ chức Spring TestContext và Testcontainers để các test dùng dependency thật có vòng đời rõ ràng, đồng thời tách HTTP stub và cấu hình CI ra khỏi nghiệp vụ.
5. Viết một tình huống tích hợp có setup độc lập, thực thi qua API, assertion trên dữ liệu đã lưu và cleanup có kiểm soát.

## 2. Vấn đề của một lớp kiểm thử làm mọi việc

Giả sử một hệ thống đơn hàng cung cấp `POST /orders`: service kiểm tra tồn kho trong PostgreSQL, lưu đơn và ghi sự kiện `OrderCreated` vào outbox để publisher đẩy lên broker. Một bài test ban đầu có thể viết tất cả trong `OrderCreationIT`:

- Khởi động PostgreSQL Testcontainers, đặt các property kết nối.
- Chèn sản phẩm, khách hàng, tồn kho bằng SQL.
- Tạo JSON request và gửi qua `MockMvc`.
- Query dữ liệu đơn, tồn kho và outbox sau request.
- Dọn dữ liệu trong `finally` hoặc `@AfterEach`.
- Chèn thêm WireMock, Kafka consumer, timeout khi số tình huống tăng lên.

Một vài test nhỏ có thể làm như vậy. Nhưng khi số tình huống tăng, những vấn đề sau thường xuất hiện:

| Triệu chứng | Nguyên nhân | Hệ quả |
|---|---|---|
| Mỗi test tự viết lại 20 dòng SQL seed | Không có fixture tái sử dụng | Lỗi dữ liệu, sửa schema phải sửa nhiều nơi |
| Mỗi test tự ghép JSON và URL | Không có client hỗ trợ | Sai field/endpoint, phản hồi khó đọc |
| Setup, gọi API và expected value trộn lẫn | Trách nhiệm không rõ | Người đọc khó thấy hành vi được bảo đảm |
| Container, port, credential nằm trong từng test | Môi trường test không được tập trung | Khởi tạo tốn thời gian, cấu hình không nhất quán |
| Dọn sạch cả bảng hoặc phụ thuộc ID cố định | Fixture không có quyền sở hữu dữ liệu | Test chạy song song gây lỗi ngẫu nhiên |
| Assertion ẩn trong helper `createValidOrder()` | Helper kiểm tra quá nhiều điều không liên quan | Test PASS/FAIL khó giải thích, khó thay kỳ vọng |

**Mục tiêu kiến trúc mã kiểm thử:** lớp test nên cho người đọc thấy nhanh **Given → When → Then**. Những thao tác kỹ thuật lặp lại có thể chuyển vào thành phần hỗ trợ, nhưng **ngữ nghĩa và kỳ vọng nghiệp vụ** phải còn dễ nhìn thấy ở test.

## 3. Năm vai trò nên phân tách

| Vai trò | Chịu trách nhiệm | Không nên chịu trách nhiệm |
|---|---|---|
| **Test case** | Nêu tình huống, dữ liệu quan trọng, hành động, assertion PASS/FAIL; chọn ranh giới | Khởi tạo container bằng tay hoặc lặp SQL/HTTP plumbing ở mọi test |
| **Fixture / test data builder** | Dựng Given, cung cấp dữ liệu duy nhất, cleanup phần dữ liệu thuộc test | Tự kiểm chứng kết quả cuối hoặc gọi quy tắc nghiệp vụ để tính expected value |
| **Client hỗ trợ** | Gửi request như một bên gọi thật trong ranh giới test, trả kết quả có thể đọc | Ẩn mọi assertion nghiệp vụ hoặc mặc định nuốt lỗi HTTP |
| **Probe / assertion helper** | Đọc trạng thái để test quan sát row, message, transaction và side effect; cung cấp assertion có ý nghĩa nếu cần | Tự tạo dữ liệu làm kết quả sai lệch hoặc sửa hệ thống trong lúc quan sát |
| **Cấu hình môi trường** | Cấp database/broker/stub, Spring profile, dynamic port, migration và lifecycle | Trộn các điều kiện đặc thù của từng case vào cấu hình dùng chung |

Sơ đồ phụ thuộc hợp lý:

```mermaid
flowchart TD
    T[Test case: Given / When / Then] --> F[Fixture: dựng dữ liệu]
    T --> C[Client: kích hoạt API/message]
    T --> P[Probe: đọc kết quả thực]
    E[Spring TestContext + cấu hình test] --> F
    E --> C
    E --> P
    F --> DB[(PostgreSQL thật)]
    C --> APP[Ứng dụng đang kiểm thử]
    APP --> DB
    APP --> O[(Outbox / broker)]
    P --> DB
    P --> O
```

**Không cần tạo đủ năm lớp cho mọi test.** Nếu chỉ có hai case nhỏ, có thể giữ vài helper riêng tư trong test. Tách thành lớp chung khi hành vi lặp lại, có vòng đời riêng, hoặc khi dùng chung sẽ làm test rõ ràng hơn.

## 4. Gợi ý cấu trúc thư mục

Một cách tổ chức theo tính năng và hạ tầng test:

```text
src/
└── test/
    ├── java/com/example/orders/
    │   ├── integration/
    │   │   ├── OrderCreationIT.java
    │   │   └── OrderIdempotencyIT.java
    │   └── support/
    │       ├── environment/
    │       │   └── IntegrationEnvironment.java
    │       ├── fixture/
    │       │   └── OrderFixture.java
    │       ├── client/
    │       │   └── OrderApiClient.java
    │       └── probe/
    │           └── OrderStateProbe.java
    └── resources/
        └── application-it.yml
```

Đây là sơ đồ **ví dụ**, không phải tên package bắt buộc. Với nhiều bounded context, có thể đặt fixture/client/probe trong `support/order/` và để hạ tầng dùng chung ở `support/environment/`.

Các lớp dưới `src/test` chỉ phục vụ kiểm thử; mã production không nên phải biết `OrderFixture` hay cấu hình Testcontainers. Nếu có quá nhiều module Java, có thể tách test-fixtures module hoặc sử dụng Gradle `java-test-fixtures`, nhưng chỉ khi việc dùng chung thật sự cần thiết và không tạo phụ thuộc vòng.

## 5. Ví dụ xuyên suốt và hợp đồng giả định

Để thấy rõ cách phân lớp, bài viết dùng một ứng dụng Spring Boot có hợp đồng minh họa:

1. `POST /orders` nhận JSON `{ "requestKey": "...", "sku": "...", "quantity": 2 }`.
2. Khi `sku` còn đủ hàng, API trả HTTP `201` với JSON `{ "orderId": "<UUID>", "status": "PENDING_PAYMENT" }`.
3. `OrderService` giảm tồn kho, ghi row vào `orders` và ghi `OrderCreated` vào `outbox_events` trong **cùng một transaction**.
4. Khi không đủ hàng, API trả `409` và không tạo đơn/outbox row; tồn kho không đổi.
5. Một publisher bất đồng bộ sẽ đẩy sự kiện từ outbox lên Kafka trong luồng riêng. Test API–database dưới đây cố ý **tắt publisher** để quan sát outbox ổn định. Kiểm thử Kafka được tổ chức trong một test riêng có broker thật.

Các bảng được giả định đã có migration:

```sql
-- Phác họa schema cho ví dụ (migration thực thuộc ứng dụng).
create table inventory (
    sku varchar(100) primary key,
    available integer not null check (available >= 0)
);

create table orders (
    id uuid primary key,
    request_key varchar(100) not null unique,
    sku varchar(100) not null references inventory(sku),
    quantity integer not null check (quantity > 0),
    status varchar(40) not null
);

create table outbox_events (
    id uuid primary key,
    aggregate_id uuid not null references orders(id),
    event_type varchar(80) not null,
    payload jsonb not null
);
```

Code dưới đây là **mẫu kiến trúc dành cho ứng dụng có controller/service/entity tương ứng**, không thể chạy độc lập khi chưa có project, migration, security và dependency phù hợp. Nó nhằm minh họa rõ trách nhiệm từng file.

## 6. Cấu hình môi trường: container và Spring profile

### 6.1. Hạ tầng test tập trung trong một cấu hình

Trong ví dụ Spring Boot 3.1+ với `spring-boot-testcontainers`, một cấu hình test quản lý PostgreSQL qua `@ServiceConnection`:

```java
// src/test/java/com/example/orders/support/environment/IntegrationEnvironment.java
package com.example.orders.support.environment;

import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.testcontainers.containers.PostgreSQLContainer;

@TestConfiguration(proxyBeanMethods = false)
public class IntegrationEnvironment {

    @Bean
    @ServiceConnection
    PostgreSQLContainer<?> postgres() {
        return new PostgreSQLContainer<>("postgres:16.4-alpine");
    }
}
```

Spring Boot quản lý lifecycle của container bean theo vòng đời application context và tự suy ra thông tin kết nối JDBC từ `@ServiceConnection`. Cách này giúp tránh một lỗi tinh vi: **container `static @Container` của từng test class bị dừng trong khi Spring TestContext vẫn được cache và cố tái sử dụng DataSource trỏ đến container đã dừng**. Với container bean thuộc context, vòng đời kết nối và context thường đồng bộ hơn. Khi chọn cách quản lý khác, cần chủ động kiểm soát vòng đời và cache.

Để cấu hình có tác dụng, import vào test:

```java
@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("it")
@Import(IntegrationEnvironment.class)
class OrderCreationIT {
    // Test methods được trình bày ở phần sau.
}
```

Profile minh họa:

```yaml
# src/test/resources/application-it.yml
spring:
  flyway:
    enabled: true
  jpa:
    hibernate:
      ddl-auto: validate

orders:
  outbox:
    publisher:
      enabled: false
```

`orders.outbox.publisher.enabled` là property **giả định**: ứng dụng cần thực sự hỗ trợ property đó (ví dụ bằng conditional configuration). Nếu không có cơ chế tắt publisher, phải điều chỉnh test để quan sát trạng thái outbox bền vững hoặc chạy tích hợp với broker thật. Đừng thêm một property mà ứng dụng bỏ qua rồi coi như dependency đã được cô lập.

**Tách loại cấu hình:**

- **Tĩnh:** feature flag cho profile `it`, Flyway, log level, timeout và các default chung.
- **Động:** JDBC URL và port từ Testcontainers, HTTP stub URL được cấp qua properties khi server test khởi động.
- **Riêng từng tình huống:** request key, SKU, mock HTTP response và message cần gửi; chúng thuộc fixture/test, **không đặt vào `application-it.yml`**.

Không hard-code URL `localhost:5432`, password dùng chung hoặc cổng Kafka cố định. Với CI, kiểm soát phiên bản image và bảo đảm runner cho phép khởi động container; nếu cần tái lập tuyệt đối, pin image bằng digest.

### 6.2. Khởi động ứng dụng đúng mức cần kiểm chứng

| Cấu hình | Kiểm chứng được | Lựa chọn khi |
|---|---|---|
| `@DataJpaTest` + PostgreSQL thật | Repository/JPA, mapping, query, constraint | Mục tiêu chủ yếu là tầng dữ liệu |
| `@SpringBootTest` + `@AutoConfigureMockMvc` | Routing Spring MVC, service, persistence; không mở HTTP socket | Mục tiêu API → service → database |
| `@SpringBootTest(webEnvironment = RANDOM_PORT)` + HTTP client | HTTP qua cổng server thật, filter và response qua mạng | Cần kiểm tra boundary socket/network |
| `@SpringBootTest` + Kafka Testcontainers | Publish/consume và serialization qua broker | Mục tiêu message delivery/consumer |

Tên annotation không tự chứng minh integration test tốt: một test chỉ mock repository không thể xác minh commit trên PostgreSQL dù dùng `@SpringBootTest`.

## 7. Fixture: dựng Given, sở hữu dữ liệu và dọn đúng phạm vi

Fixture nên cho phép người đọc diễn đạt điều kiện ban đầu bằng ngôn ngữ nghiệp vụ: `givenInventory(sku, 5)` rõ hơn việc lặp `jdbc.update(...)` trong từng test. Nó **không** nên chứa logic cần được kiểm thử, ví dụ tự tính tồn kho sau đặt hàng bằng chính hàm production.

```java
// src/test/java/com/example/orders/support/fixture/OrderFixture.java
package com.example.orders.support.fixture;

import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;

public final class OrderFixture {
    private final JdbcTemplate jdbc;

    public OrderFixture(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public String uniqueSku() {
        return "sku-it-" + UUID.randomUUID();
    }

    public String uniqueRequestKey() {
        return "req-it-" + UUID.randomUUID();
    }

    public void givenInventory(String sku, int available) {
        jdbc.update("insert into inventory(sku, available) values (?, ?)",
                sku, available);
    }

    // Ví dụ dành cho schema minh họa: xóa theo thứ tự khóa ngoại.
    // Chỉ gọi khi publisher/consumer không đồng thời xử lý dữ liệu này.
    public void cleanup(String sku, String requestKey) {
        jdbc.update("delete from outbox_events where aggregate_id in " +
                "(select id from orders where request_key = ?)", requestKey);
        jdbc.update("delete from orders where request_key = ?", requestKey);
        jdbc.update("delete from inventory where sku = ?", sku);
    }
}
```

**Vì sao fixture có khóa duy nhất?** Nếu hai test cùng tạo `BOOK-123` hoặc cùng idempotency key, chúng sẽ cạnh tranh hoặc vô tình đọc dữ liệu của nhau. Khóa ngẫu nhiên cho test giúp query và cleanup đúng owner, giảm lỗi do chạy lại và chạy song song. Với dữ liệu cần quan hệ phức tạp, có thể tạo `CustomerFixture`, `InventoryFixture`, builder cung cấp default rõ ràng hoặc `@Sql` để seed dữ liệu cố định cho từng test.

**Phân biệt setup và production path:** Nếu test muốn kiểm tra hành vi tạo đơn qua API, nên seed sẵn tồn kho bằng fixture độc lập thay vì tạo đơn bằng endpoint đang được kiểm tra rồi mới bắt đầu test. Ngược lại, một E2E test cần xác minh cả luồng đăng ký người dùng có thể cố ý dùng API/UI chuẩn để dựng tiền điều kiện. Lựa chọn phải tương ứng ranh giới và mục tiêu.

### 7.1. Cleanup và transaction

Fixture ở trên dùng SQL xóa đúng row của test. Đối với ứng dụng có nhiều bảng/foreign key, cần xóa theo thứ tự phù hợp hoặc cô lập bằng schema/container riêng. Nếu test cần quan sát việc **commit**, không đặt `@Transactional` lên toàn bộ test rồi mặc định rollback kết quả; rollback từ test-managed transaction cũng không tự hoàn tác request chạy ở thread khác hoặc message đã gửi broker.

Với bộ test chạy đồng thời, tránh `delete from orders` hay `TRUNCATE ... CASCADE` dùng chung. Khi muốn chia sẻ container để tăng tốc, việc chia sẻ hạ tầng **không đồng nghĩa** được chia sẻ trạng thái nghiệp vụ. Những test chủ động gây lỗi transaction cần có chiến lược cleanup khi test fail, khi retry và khi process bị dừng giữa chừng; schema tách biệt hoặc container ngắn hạn có thể an toàn hơn cleanup SQL thủ công.

## 8. Client hỗ trợ: kích hoạt hành vi qua boundary thật

Client hỗ trợ gom cơ chế gửi request và serialization; **không tự kết luận request thành công**, vì một số tình huống cố ý kỳ vọng `400`, `409` hoặc `503`.

```java
// src/test/java/com/example/orders/support/client/OrderApiClient.java
package com.example.orders.support.client;

import java.util.Map;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

public final class OrderApiClient {
    private final MockMvc mvc;
    private final ObjectMapper json;

    public OrderApiClient(MockMvc mvc, ObjectMapper json) {
        this.mvc = mvc;
        this.json = json;
    }

    public MvcResult createOrder(String requestKey, String sku, int quantity)
            throws Exception {
        byte[] body = json.writeValueAsBytes(Map.of(
                "requestKey", requestKey,
                "sku", sku,
                "quantity", quantity));

        return mvc.perform(post("/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content(body))
                .andReturn();
    }
}
```

`OrderApiClient` không gọi trực tiếp `OrderService.create()`: nó đi qua Spring MVC để kiểm chứng mapping và luồng service–database. `MockMvc` không mở cổng HTTP thật; khi mục tiêu gồm HTTP network, đổi client sang `TestRestTemplate`, `WebTestClient` hoặc HTTP client tương ứng và chạy ứng dụng trên random port.

Giữ client **mỏng**: cách mã hóa request, URL và header chung nên tập trung ở đây; còn expected status, số bản ghi, trạng thái đơn và mã lỗi nên được assert tại test. Có thể tạo response DTO để giảm thao tác parse nếu nhiều test sử dụng, nhưng không nên che thông tin lỗi hữu ích hoặc âm thầm retry request có thể gây side effect.

## 9. Probe: đọc trạng thái thực nhưng không can thiệp vào kết quả

Probe đóng vai trò adapter **chỉ đọc** để đưa kết quả thật từ database hoặc broker về test. Ví dụ:

```java
// src/test/java/com/example/orders/support/probe/OrderStateProbe.java
package com.example.orders.support.probe;

import org.springframework.jdbc.core.JdbcTemplate;

public final class OrderStateProbe {
    private final JdbcTemplate jdbc;

    public OrderStateProbe(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public long countOrdersByRequestKey(String requestKey) {
        Long count = jdbc.queryForObject(
                "select count(*) from orders where request_key = ?",
                Long.class, requestKey);
        return count.longValue();
    }

    public OrderRow findOrder(String requestKey) {
        return jdbc.queryForObject(
                "select id, sku, quantity, status from orders " +
                "where request_key = ?",
                (rs, rowNum) -> new OrderRow(
                        rs.getString("id"),
                        rs.getString("sku"),
                        rs.getInt("quantity"),
                        rs.getString("status")),
                requestKey);
    }

    public int availableStock(String sku) {
        Integer quantity = jdbc.queryForObject(
                "select available from inventory where sku = ?",
                Integer.class, sku);
        return quantity.intValue();
    }

    public long countOrderCreatedEvents(String orderId) {
        Long count = jdbc.queryForObject(
                "select count(*) from outbox_events " +
                "where aggregate_id = cast(? as uuid) " +
                "and event_type = 'OrderCreated'",
                Long.class, orderId);
        return count.longValue();
    }

    public record OrderRow(
            String orderId, String sku, int quantity, String status) {}
}
```

Probe không dùng `repository.save()` và không tự sửa dữ liệu. Đọc SQL bằng `JdbcTemplate` cũng giúp oracle ít phụ thuộc vào đúng repository mà production đang dùng để ghi; tuy nhiên test vẫn cần bảo trì khi schema thay đổi. Trường hợp muốn xác minh ánh xạ JPA, nên bổ sung repository-level test riêng.

Nếu một query có thể trả nhiều row ngoài ý muốn, `queryForObject` sẽ báo lỗi: đây có thể là tín hiệu hữu ích cho vi phạm uniqueness. Khi muốn kiểm chứng **không có row**, dùng `count...` và assert bằng `0` thay vì gọi `findOrder` rồi dựa vào exception.

## 10. Test case: giữ Given–When–Then và assertion ở một nơi

Kết hợp các thành phần đã tách:

```java
// src/test/java/com/example/orders/integration/OrderCreationIT.java
package com.example.orders.integration;

import com.example.orders.support.client.OrderApiClient;
import com.example.orders.support.environment.IntegrationEnvironment;
import com.example.orders.support.fixture.OrderFixture;
import com.example.orders.support.probe.OrderStateProbe;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.web.servlet.MockMvc;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("it")
@Import(IntegrationEnvironment.class)
class OrderCreationIT {
    @Autowired JdbcTemplate jdbc;
    @Autowired MockMvc mvc;
    @Autowired ObjectMapper json;

    private OrderFixture fixture;
    private OrderApiClient client;
    private OrderStateProbe probe;
    private String sku;
    private String requestKey;

    @BeforeEach
    void prepare() {
        fixture = new OrderFixture(jdbc);
        client = new OrderApiClient(mvc, json);
        probe = new OrderStateProbe(jdbc);
        sku = fixture.uniqueSku();
        requestKey = fixture.uniqueRequestKey();
    }

    @AfterEach
    void cleanup() {
        fixture.cleanup(sku, requestKey);
    }

    @Test
    void validOrderPersistsOrderInventoryAndOutbox() throws Exception {
        // Given: sản phẩm do chính test tạo, tồn kho là 5.
        fixture.givenInventory(sku, 5);

        // When: gửi request qua Spring MVC; không gọi service trực tiếp.
        var result = client.createOrder(requestKey, sku, 2);

        // Then: kiểm tra response và các trạng thái đã commit.
        assertThat(result.getResponse().getStatus()).isEqualTo(201);
        var body = json.readTree(result.getResponse().getContentAsByteArray());
        String orderId = body.path("orderId").asText();
        assertThat(orderId).isNotBlank();
        assertThat(body.path("status").asText())
                .isEqualTo("PENDING_PAYMENT");

        assertThat(probe.countOrdersByRequestKey(requestKey)).isEqualTo(1);
        var saved = probe.findOrder(requestKey);
        assertThat(saved.orderId()).isEqualTo(orderId);
        assertThat(saved.sku()).isEqualTo(sku);
        assertThat(saved.quantity()).isEqualTo(2);
        assertThat(saved.status()).isEqualTo("PENDING_PAYMENT");
        assertThat(probe.availableStock(sku)).isEqualTo(3);
        assertThat(probe.countOrderCreatedEvents(orderId)).isEqualTo(1);
    }

    @Test
    void insufficientStockLeavesNoOrderAndNoInventoryChange()
            throws Exception {
        // Given
        fixture.givenInventory(sku, 1);

        // When
        var result = client.createOrder(requestKey, sku, 2);

        // Then: cả trạng thái lỗi và không có side effect sai.
        assertThat(result.getResponse().getStatus()).isEqualTo(409);
        assertThat(probe.countOrdersByRequestKey(requestKey)).isZero();
        assertThat(probe.availableStock(sku)).isEqualTo(1);
        // Nếu outbox lưu requestKey, có thể thêm assert 0 event theo key.
    }
}
```

**Đọc test từ trên xuống:** setup chỉ tạo object hỗ trợ và định danh riêng; mỗi test thể hiện rõ dữ liệu ban đầu, request được gửi, trạng thái phải có và không được có. SQL nằm trong fixture/probe, HTTP plumbing nằm trong client, PostgreSQL nằm trong cấu hình môi trường.

Hai điểm cần thận trọng khi áp dụng:

1. `@AfterEach` dùng cơ chế dọn SQL theo schema ví dụ. Nếu ứng dụng có consumer, scheduler hoặc publisher còn hoạt động trên các row này, phải tắt chúng trong profile tương ứng hoặc dùng vùng dữ liệu/container tách biệt; không xóa dữ liệu đang được xử lý.
2. Không gắn `@Transactional` lên toàn class nếu cần chứng minh dữ liệu **đã commit** sau request. `MockMvc` thực thi trong cùng process và có thể tham gia test-managed transaction tùy cách triển khai; dùng ranh giới transaction đúng mục tiêu và truy vấn từ kết nối độc lập khi cần xác minh commit/after-commit nghiêm ngặt.

## 11. Khi bài test cần Kafka và HTTP dependency

### 11.1. Client cho messaging

Một kiểm thử producer–broker–consumer nên có ba thành phần hỗ trợ tương tự:

- **`EventFixture`:** tạo event có `eventId`, `orderId` và payload hợp lệ/bất hợp lệ; biết cách gửi event đầu vào trong test consumer.
- **`KafkaTestClient`:** publish/subscribe bằng topic, serializer và consumer group riêng; không giả định message đầu tiên là của test.
- **`EventProbe`:** đọc/đợi message theo correlation ID với timeout hữu hạn; khi mục tiêu là consumer side effect, query database downstream để kiểm tra trạng thái đã thay đổi.

Ví dụ một assertion bất đồng bộ ở **test case**:

```java
// Giả mã: eventProbe là helper do dự án triển khai.
await().atMost(Duration.ofSeconds(10)).untilAsserted(() -> {
    var event = eventProbe.findByOrderId(orderId);
    assertThat(event).isNotNull();
    assertThat(event.type()).isEqualTo("OrderCreated");
    assertThat(event.orderId()).isEqualTo(orderId);
});
```

`eventProbe.findByOrderId` không phải API mặc định của Kafka/Awaitility. Helper phải xử lý poll/offset đúng cách và giữ message đã đọc để lần đợi kế tiếp không làm mất bằng chứng. Ngưỡng `10` giây chỉ là ví dụ; lựa chọn thật dựa trên cam kết xử lý và tài nguyên CI. Đừng dùng `Thread.sleep` để đoán broker đã hoàn tất.

Đối với at-least-once delivery, một `eventId` có thể được giao nhiều lần. Hãy kiểm chứng **một hiệu ứng nghiệp vụ cuối cùng** ở consumer (ví dụ chỉ một payment row) thay vì mặc định broker chuyển phát vật lý đúng một lần.

### 11.2. HTTP stub và phạm vi của test

Khi `OrderService` gọi inventory API ngoài ứng dụng, thay fixture database inventory bằng một **HTTP stub** (ví dụ WireMock). Nên gom lifecycle và base URL vào environment; từng test chỉ định phản hồi:

```java
// Trích đoạn giả định wireMock đã được quản lý trong cấu hình test.
wireMock.stubFor(get(urlEqualTo("/stock/BOOK-123"))
    .willReturn(aResponse()
        .withStatus(200)
        .withHeader("Content-Type", "application/json")
        .withBody("{\"available\":5}")));

// Sau khi client gọi /orders, test kiểm chứng request tới stub:
wireMock.verify(1, getRequestedFor(urlEqualTo("/stock/BOOK-123")));
```

Lưu ý `wireMock` phải được khởi động/đóng đúng vòng đời, port động của nó phải được inject vào HTTP client qua property test, và stub state cần reset giữa test. Mã trên là **trích đoạn**; phần import/lifecycle sẽ phụ thuộc phiên bản WireMock. Test này xác minh cách HTTP client của ứng dụng ứng xử với server mô phỏng. Nó **không** bảo đảm inventory provider bên ngoài còn tương thích; dùng contract verification hoặc kiểm thử provider riêng cho cam kết đó.

### 11.3. Ranh giới nào nên chạy thật?

| Rủi ro muốn phát hiện | Thành phần thật nên có | Thành phần có thể kiểm soát/giả lập |
|---|---|---|
| Mapping API và transaction persistence | Spring MVC/service + PostgreSQL | Publisher, payment service |
| Ghi/đọc Kafka và serialization | Producer + Kafka broker + consumer test | Payment UI, inventory provider |
| Retry/timeout của HTTP client | HTTP client thật + stub server HTTP | Provider thực trên Internet |
| Consumer xử lý trùng | Consumer + broker + database downstream | Giao diện người dùng |
| Hành trình mua hàng toàn hệ thống | Frontend, API, service và dependencies liên quan trong môi trường tích hợp | Hệ thống ngoài phạm vi theo chính sách môi trường |

Tách lớp hỗ trợ giúp thay cấu hình dependency theo **mục tiêu kiểm thử**, không vô tình nâng mọi test thành E2E chậm và khó chẩn đoán.

## 12. Tối ưu Spring TestContext và Testcontainers một cách có kiểm soát

### 12.1. Context cache không phải dữ liệu test dùng chung

Spring TestContext thường cache context giữa những test có cấu hình tương đương. Khởi động ít context giúp suite nhanh hơn, nhưng **trạng thái database vẫn phải cô lập**. Sửa application property theo từng test class, lạm dụng `@DirtiesContext` hoặc tạo các cấu hình Spring khác nhau không cần thiết có thể làm cache miss và tăng đáng kể thời gian chạy.

Một chiến lược thực dụng:

1. Dùng một cấu hình hạ tầng chuẩn cho các bài API–database có cùng ranh giới.
2. Dùng fixture định danh riêng và cleanup an toàn thay vì khởi động context mới cho mọi method.
3. Chỉ dùng `@DirtiesContext` khi test thực sự làm thay đổi bean/configuration cần tái tạo, không dùng nó để dọn dữ liệu nghiệp vụ.
4. Nếu cần lỗi cạnh tranh, dữ liệu có scope riêng nhưng database/lock là thật; không vô hiệu concurrency bằng transaction rollback bên ngoài.
5. Nếu test cần dừng/bật broker hoặc làm mất database có chủ đích, chạy trong context/container cô lập để không ảnh hưởng test khác.

### 12.2. Tránh phụ thuộc vào trạng thái toàn cục

Không giữ `static` mutable fixture hoặc một `Map` chứa expected value bị chia sẻ giữa các test. Tránh test phụ thuộc vào ID auto-increment bắt đầu từ `1`, thứ tự method, default timezone, clock thực hay message còn trong topic từ lần chạy trước. Nếu có parallel test, những biến mutable của scenario nên là biến trong mỗi JUnit test instance hoặc method. Các bean dùng chung phải thread-safe hoặc tránh bị sửa cấu hình runtime từ một test khác.

## 13. Kiến trúc suite và CI

Về mục tiêu chạy và thời gian phản hồi, có thể tổ chức:

| Nhóm | Quy mô ranh giới | Chạy khi nào | Yêu cầu hạ tầng |
|---|---|---|---|
| Unit (`*Test`) | Logic/service đơn lẻ | Mọi commit/PR | Không cần database/broker |
| Repository integration (`*RepositoryIT`) | Repository + PostgreSQL | PR và thay đổi query/schema | PostgreSQL Testcontainers |
| API integration (`*ApiIT`, `*CreationIT`) | Spring MVC + service + DB | PR hoặc pipeline bắt buộc | PostgreSQL + migration |
| Messaging integration (`*KafkaIT`) | Producer/consumer + broker | PR liên quan và nhánh chính theo chính sách | Kafka Testcontainers, DB nếu cần |
| E2E | Hành trình xuyên hệ thống | Trước/sau triển khai theo rủi ro | Môi trường triển khai và dữ liệu test |

Tên file là **quy ước tham khảo**, phải đối chiếu cấu hình Maven Surefire/Failsafe hoặc Gradle test task; công cụ build không nhất thiết tự phát hiện `*IT` ở cùng giai đoạn với `*Test`. Chọn pipeline sao cho các integration test thực sự được chạy và báo lỗi đúng nơi, không chỉ compile rồi bỏ qua.

Checklist trước khi đưa suite vào CI:

- [ ] Test mô tả **Given–When–Then** và expected value ngay tại nơi dễ đọc.
- [ ] Fixture seed dữ liệu tối thiểu, có khóa sở hữu và cleanup rõ ràng.
- [ ] Client hỗ trợ chuyển tải đúng giao thức; không che status thất bại và không retry side effect vô điều kiện.
- [ ] Probe truy vấn trạng thái thật ở đúng thời điểm; không tự sửa trạng thái để test PASS.
- [ ] PostgreSQL/broker dùng image có phiên bản; migration chạy thật; CI runner chạy được container.
- [ ] Spring profile test không dùng credential production; URL động lấy từ container/stub.
- [ ] Các event/HTTP call ngoài ranh giới được kiểm soát rõ, tránh Internet và phụ thuộc chung không ổn định.
- [ ] Test chạy đơn lẻ, chạy lại, chạy cùng suite và song song (khi bật) vẫn độc lập.
- [ ] Bất đồng bộ có timeout hữu hạn, correlation ID và log chẩn đoán vừa đủ.

## 14. Dấu hiệu phân tách quá mức và cách sửa

Tách trách nhiệm không đồng nghĩa phải tạo nhiều lớp trừu tượng. Một số dấu hiệu đang làm quá:

| Dấu hiệu | Hạn chế | Cách cải thiện |
|---|---|---|
| `TestBase extends AbstractBase extends ContainerBase` | Khó biết fixture/context đến từ đâu | Ưu tiên composition và một cấu hình import rõ ràng |
| `ScenarioBuilder` tự gọi API, query DB rồi assert tất cả | Test chỉ còn một dòng, ẩn hành vi | Trả dữ liệu hoặc kết quả cho test tự khẳng định |
| `OrderFixture.createSuccessOrder()` gọi luôn logic production | Given phụ thuộc đúng tính năng đang test | Seed trực tiếp tối thiểu, tách việc kích hoạt ở client |
| Mỗi feature thêm một Testcontainers config giống hệt | Tốn context và khó cập nhật version | Dùng cấu hình chia sẻ theo ranh giới phù hợp |
| Một helper chứa nhiều nhánh `if` cho 50 kịch bản | Helper khó hiểu như code production | Tạo helper nhỏ theo thao tác cụ thể; dữ liệu case ở test |
| Dùng mock thay database vì setup chậm | Bỏ sót migration/SQL/transaction | Tối ưu reuse context/container; vẫn dùng dependency thật tại nơi cần |

Một quy tắc kiểm tra thiết kế: **người đọc test có thể nhận ra đầu vào, hành động và kết quả trong khoảng vài chục dòng không?** Nếu phải mở năm file mới hiểu expected value, ranh giới hỗ trợ đã che mất mục tiêu kiểm thử.

## 15. Bài tập áp dụng

**Bối cảnh:** Một `PaymentService` gọi HTTP `Order API` để xác nhận đơn hợp lệ, lưu `Payment` trong PostgreSQL, ghi outbox `PaymentRequested`, sau đó một publisher chuyển message sang Kafka. Hiện tại mỗi test tự khởi động WireMock, chèn payment bằng SQL, tạo JSON và assert bằng query dài trong cùng class.

**Yêu cầu thực hành:**

1. Thiết kế thư mục `integration/`, `support/fixture`, `support/client`, `support/probe`, `support/environment`.
2. Viết hai tình huống: (a) Order API trả `200`, payment được lưu và outbox tồn tại; (b) Order API trả `404`, payment không được tạo và không có outbox event.
3. Chỉ rõ helper nào tạo `paymentKey`, helper nào stub Order API, client nào gửi request và probe nào query payment.
4. Chỉ rõ phần nào dùng dependency thật, phần nào dùng stub, và vì sao một bài test có `HTTP 201` chưa đủ chứng minh outbox đã commit.

### Gợi ý cấu trúc lời giải

```text
PaymentCreationIT
  Given: paymentFixture.newKey() + orderApiStub.givenOrderExists(...)
  When:  paymentApiClient.createPayment(...)
  Then:  assert HTTP status, paymentStateProbe.findByKey(...),
         paymentStateProbe.countOutbox(...)

PaymentCreationIT (order không tồn tại)
  Given: paymentFixture.newKey() + orderApiStub.givenOrderNotFound(...)
  When:  paymentApiClient.createPayment(...)
  Then:  assert lỗi theo hợp đồng,
         paymentStateProbe.countByKey(key) == 0,
         paymentStateProbe.countOutboxByKey(key) == 0
```

**Tự đánh giá:** Fixture có được dùng để dự đoán kết quả của chính code production không? Client có để test nhìn thấy phản hồi lỗi không? Probe có chỉ đọc trạng thái đã commit không? Cấu hình môi trường có độc lập với dữ liệu riêng từng test không? Nếu trả lời được các câu hỏi này, kiến trúc test đã dễ kiểm chứng và bảo trì hơn.

## 16. Tổng kết

Một bộ integration test tốt cần vừa kiểm tra **tương tác thật** vừa cho thấy rõ **hành vi được bảo đảm**. Tách test case, fixture, client hỗ trợ, probe và cấu hình môi trường giúp người đọc theo dõi Given–When–Then, thay đổi schema hoặc giao thức ở một chỗ và kiểm soát lifecycle của PostgreSQL, Kafka hay HTTP stub. Cấu trúc chỉ có giá trị khi giữ được hai nguyên tắc: **test sở hữu dữ liệu của mình** và **assertion bám vào kết quả quan sát được sau ranh giới phù hợp**. Từ đó, bộ test có thể phát hiện lỗi mapping, transaction, messaging và tích hợp bên ngoài mà vẫn ổn định trong CI.
