# Quản lý helper dùng chung mà không che khuất quá nhiều chi tiết

> **Chương:** Kiến trúc mã kiểm thử  
> **Phạm vi:** Kiểm thử tích hợp của API, service, database, messaging và các phụ thuộc bên ngoài bằng JUnit, Spring TestContext, Testcontainers; chú trọng fixture, transaction, cô lập dữ liệu và tính ổn định trong CI.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Xác định thao tác nào nên đưa vào **helper dùng chung** và thao tác nào phải giữ trong test để người đọc hiểu ngay điều kiện, hành động và kết quả.
2. Phân biệt helper cho **fixture**, **client kích hoạt**, **probe quan sát**, **cấu hình môi trường** và helper cho assertion.
3. Thiết kế API helper nhỏ, có tên diễn đạt đúng tác dụng và không âm thầm sửa dữ liệu, retry, swallow exception hay assert ngoài phạm vi đã công bố.
4. Refactor một bài integration test từ cấu trúc “một helper làm tất cả” thành các bước Given–When–Then rõ ràng, dùng PostgreSQL thật qua Testcontainers.
5. Đặt nguyên tắc quản lý vòng đời và phiên bản helper để các test chạy độc lập, chạy song song và có kết quả ổn định trên CI.

## 2. Tại sao helper vừa cần thiết vừa có thể gây hại?

Một integration test thường cần nhiều thao tác lặp lại: tạo customer, sản phẩm và tồn kho; khởi động PostgreSQL/Kafka; gửi HTTP request; đọc database; đợi message; xóa fixture. Helper giúp tập trung các thao tác kỹ thuật và giảm số chỗ phải sửa khi schema hoặc giao thức thay đổi.

Nhưng helper thiết kế không tốt có thể che mất **bằng chứng** mà bài test phải cung cấp. Ví dụ:

```java
@Test
void createsOrder() {
    orderHelper.runHappyPath();
}
```

Người đọc không biết `runHappyPath()` tạo trạng thái nào, gửi request gì, phụ thuộc nào là thật, assert ở đâu, có kiểm tra commit không, có tự retry khi lỗi không. Nếu helper tự sửa dữ liệu đầu vào cho phù hợp hoặc bắt lỗi rồi chỉ log, bài test có thể xanh dù sản phẩm sai.

Ngược lại, test không có helper thường chứa hàng chục dòng SQL, JSON, cấu hình container và thao tác polling lặp lại; thay đổi schema hoặc format event khiến hàng loạt test phải sửa.

**Mục tiêu:** dùng helper để giấu **cơ chế lặp lại**, đồng thời giữ **ngữ nghĩa quan trọng của tình huống** ngay trong test.

| Cần nhìn thấy tại test | Có thể đưa vào helper |
|---|---|
| SKU nào, tồn kho ban đầu bao nhiêu, request key nào | Câu SQL `INSERT` để seed tồn kho |
| Endpoint/hành động nào được gọi, số lượng đặt | Cách serialize JSON, thiết lập `Content-Type` |
| Dự kiến HTTP `201` hay `409` | Cách dùng `MockMvc` và trả `MvcResult` |
| Đơn phải có trạng thái gì, tồn kho còn bao nhiêu | Câu SQL đọc row và chuyển thành DTO |
| Cần quan sát outbox hay broker, đợi tối đa bao lâu | Cách poll consumer, lọc correlation ID, đọc event |
| Quy tắc nghiệp vụ chịu kiểm chứng | Port động của container, migration và lifecycle stub |

## 3. Nguyên tắc thiết kế helper minh bạch

### 3.1. Mỗi helper có một mục đích dễ gọi tên

Tên tốt mô tả **tác dụng thực sự**:

- `fixture.givenStock(sku, 5)`: tạo tiền điều kiện tồn kho.
- `api.createOrder(requestKey, sku, 2)`: kích hoạt request và **trả kết quả thô**, kể cả lỗi.
- `probe.findOrder(requestKey)`: chỉ đọc trạng thái lưu trữ.
- `events.awaitEvent(eventId, timeout)`: quan sát event theo định danh, với timeout do test quyết định.

Tên đáng nghi:

- `prepareEverything()`, `executeScenario()`, `verifySuccess()` hoặc `handleAllErrors()`: ranh giới và hành động khó xác định.
- `createOrder()` trong fixture nhưng âm thầm gọi API production rồi assert `201`: trộn Given, When và Then.
- `readOrder()` nhưng khi không thấy row thì tự insert row mẫu: phép quan sát đã làm thay đổi điều cần kiểm tra.

### 3.2. Tham số và giá trị trả về phải lộ quyết định quan trọng

Tránh helper tự chọn `quantity=1`, retry ba lần, chờ 30 giây hoặc tự đặt expected status mà test không nhìn thấy. Giá trị mặc định chấp nhận được nếu thực sự là thao tác kỹ thuật an toàn; với một lựa chọn nghiệp vụ, nên truyền tham số rõ ràng.

```java
// Mơ hồ: amount, timeout, expected status bị ẩn.
helpers.createPaymentSuccessfully();

// Rõ ý nghĩa: test định nghĩa dữ liệu và oracle.
var response = payments.createPayment(paymentKey, orderId, 125_000);
assertThat(response.status()).isEqualTo(201);
assertThat(paymentProbe.amountOf(paymentKey)).isEqualTo(125_000);
```

Helper client không nên tự bỏ qua phản hồi `4xx/5xx`, vì nhiều kịch bản tích hợp cố tình kiểm tra đường lỗi.

### 3.3. Phân biệt “dựng”, “kích hoạt” và “quan sát”

Một helper có thể đụng database khi **seed fixture**, và helper khác có thể đụng cùng database khi **đọc kết quả**. Hai hành động có bản chất khác nhau và nên được đặt tên/phân lớp khác nhau:

```mermaid
flowchart LR
    T[Test Given–When–Then] --> F[Fixture / Builder]
    T --> C[Client kích hoạt]
    T --> P[Probe chỉ đọc]
    F --> DB[(PostgreSQL)]
    C --> APP[Spring API + Service]
    APP --> DB
    APP --> O[(Outbox / Kafka)]
    P --> DB
    P --> O
    E[Environment / Spring TestContext] --> F
    E --> C
    E --> P
```

**Fixture** thiết lập Given. **Client** kích hoạt When qua ranh giới đã chọn. **Probe** cung cấp dữ liệu cho Then. **Test** tự quyết định PASS/FAIL. **Environment** cấp dependency thật và vòng đời có thể lặp lại.

### 3.4. Không dùng helper làm một “ngôn ngữ bí mật”

Một API như `scenario.withKnownUser().withAnySku().whenOkay().shouldBeGood()` có vẻ ngắn, nhưng khó tìm giá trị và kiểm tra liệu thao tác nào đang được giả lập. Ưu tiên từ vựng nghiệp vụ đơn giản, có tham số cụ thể:

```java
String sku = fixture.newSku();
fixture.givenStock(sku, 5);
var response = api.createOrder(key, sku, 2);
assertThat(response.getResponse().getStatus()).isEqualTo(201);
assertThat(probe.available(sku)).isEqualTo(3);
```

Việc lặp lại vài assertion quan trọng thường **tốt hơn** ẩn hoàn toàn expected value bên trong một DSL phức tạp.

## 4. Chọn mức tái sử dụng hợp lý

Không phải đoạn code nào xuất hiện hai lần cũng cần đưa vào một `BaseIntegrationTest`. Khi muốn trích xuất, hãy cân nhắc:

| Tình huống | Nên làm | Vì sao |
|---|---|---|
| Hai test cùng cần sinh UUID | Hàm nhỏ hoặc dùng `UUID.randomUUID()` trực tiếp | Trừu tượng thêm có thể không đem lại lợi ích |
| Nhiều test seed cùng schema với FK phức tạp | `OrderFixture` hoặc `CustomerFixture` | Tập trung quy tắc seed, dễ sửa migration |
| Nhiều test gọi cùng endpoint | `OrderApiClient` mỏng | Tập trung route/header/serialization |
| Nhiều test query cùng bảng | `OrderProbe` có DTO rõ ràng | Giảm SQL lặp, giữ assertion ở test |
| Nhiều test dùng PostgreSQL thật | Cấu hình `@TestConfiguration` / Testcontainers chung theo ranh giới | Kiểm soát version, port và lifecycle |
| Chỉ một test dùng quy trình dữ liệu đặc biệt | Helper private trong chính test hoặc code trực tiếp | Dễ đọc hơn một API chung chỉ có một caller |
| Một số test cần Kafka, số khác chỉ cần DB | Cấu hình hỗ trợ riêng theo phạm vi | Không ép mọi test khởi động broker |

**Tiêu chí trích xuất:** helper làm giảm lặp lại *cơ chế* và không làm tăng số bước cần truy tìm để hiểu expected value. Nếu sửa helper khiến các test khác thay đổi ngữ nghĩa không mong muốn, ranh giới tái sử dụng có lẽ quá rộng.

## 5. Ví dụ xuyên suốt: kiểm thử tạo đơn hàng

### 5.1. Hợp đồng của ứng dụng minh họa

Giả định ứng dụng Spring Boot có hành vi:

1. `POST /orders` nhận `requestKey`, `sku`, `quantity`.
2. Nếu SKU còn hàng, service giảm tồn kho, tạo đơn `PENDING_PAYMENT`, ghi `OrderCreated` vào outbox trong **cùng transaction PostgreSQL**, rồi trả HTTP `201` với `orderId`.
3. Nếu thiếu tồn kho, API trả `409`, không lưu đơn/outbox và không giảm tồn.
4. `requestKey` là duy nhất cho thao tác tạo đơn; retry cùng key và payload không tạo hiệu ứng thứ hai.
5. Một publisher có thể chuyển outbox lên Kafka bất đồng bộ, nhưng **không nằm trong phạm vi** test API–database dưới đây; trong profile test publisher được tắt bằng cơ chế ứng dụng thực sự hỗ trợ.

Schema minh họa được tạo bằng Flyway/Liquibase:

```sql
create table inventory (
    sku varchar(100) primary key,
    available int not null check (available >= 0)
);
create table orders (
    id uuid primary key,
    request_key varchar(120) not null unique,
    sku varchar(100) not null references inventory(sku),
    quantity int not null check (quantity > 0),
    status varchar(40) not null
);
create table outbox_events (
    id uuid primary key,
    aggregate_id uuid not null references orders(id),
    event_type varchar(80) not null,
    payload jsonb not null
);
```

Đây là **hợp đồng giả định để minh họa**, không phải mô tả một repository cụ thể. Các class và endpoint ví dụ cần được ánh xạ tới dự án thực tế trước khi chạy. Mục tiêu là hiểu thiết kế helper và cách kiểm tra tương tác thật với JUnit, Spring TestContext và Testcontainers.

### 5.2. Phương án khó đọc: helper làm cả Given, When, Then

```java
@Test
void createOrder() throws Exception {
    helper.createDefaultOrderAndVerifyEverything();
}
```

Giả sử phương thức này seed sản phẩm tồn kho 5, tạo key ngẫu nhiên, gửi request quantity 2, `assert 201`, kiểm tra database, dọn tất cả bảng và còn retry khi thấy timeout. Người bảo trì không thể biết chỉ từ test:

- Vì sao quantity là 2 và expected tồn kho là 3?
- Một lỗi database đang bị retry hay được báo thất bại ngay?
- Assertion đang kiểm tra outbox đã commit hay consumer Kafka đã xử lý?
- Nếu thêm điều kiện thiếu tồn kho, helper có tự chuyển sang luồng thành công khác không?

Đó là dấu hiệu helper đã **giấu hành vi cần bảo đảm**, dù trông test rất ngắn.

### 5.3. Bố cục code theo trách nhiệm

```text
src/test/java/com/example/orders/
  integration/
    CreateOrderIT.java
  support/
    environment/
      PostgresITConfiguration.java
    fixture/
      OrderFixture.java
    client/
      OrderApiClient.java
    probe/
      OrderProbe.java
src/test/resources/
  application-it.yml
```

Đây là cấu trúc gợi ý. Nếu suite nhỏ, các helper có thể là class cùng package hoặc private method; không bắt buộc tạo mọi thư mục. Quan trọng là **trách nhiệm** và cách test gọi chúng.

## 6. Helper môi trường: cấp dependency, không mang dữ liệu tình huống

Với Spring Boot 3.1+ có `spring-boot-testcontainers`, có thể dùng một `@TestConfiguration` để Spring quản lý PostgreSQL container trong vòng đời context:

```java
// support/environment/PostgresITConfiguration.java
package com.example.orders.support.environment;

import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.testcontainers.containers.PostgreSQLContainer;

@TestConfiguration(proxyBeanMethods = false)
public class PostgresITConfiguration {

    @Bean
    @ServiceConnection
    PostgreSQLContainer<?> postgres() {
        return new PostgreSQLContainer<>("postgres:16.4-alpine");
    }
}
```

Một profile test có thể bật migration, validate schema và vô hiệu publisher của ứng dụng minh họa:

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

Property `orders.outbox.publisher.enabled` là **ví dụ**: ứng dụng phải có mã cấu hình thực sự đọc nó. Nếu ứng dụng không hỗ trợ, cần chọn cách cô lập khác hoặc chạy publisher/broker thật. Đừng giả định một property tự đặt sẽ khiến background job ngừng chạy.

Khi dùng `@ServiceConnection`, thông tin kết nối được lấy từ container; tránh đặt `localhost:5432` hoặc thông tin đăng nhập production trong file test. Với Spring TestContext cache, việc gắn container vào lifecycle context giúp giảm nguy cơ context tái sử dụng một DataSource trỏ tới container đã bị dừng ở class trước. Tuy nhiên vẫn phải cô lập **dữ liệu**, vì chia sẻ context/container không bảo đảm mỗi test có database trống.

**Không đặt request key, stock=5 hay expected status trong cấu hình môi trường.** Đây là dữ liệu riêng từng tình huống, thuộc Given/Then của test.

## 7. Fixture helper: dựng Given có quyền sở hữu rõ

Fixture tạo dữ liệu nền trực tiếp bằng SQL để test không phải đi qua chính đường tạo đơn mà nó đang cần xác minh:

```java
// support/fixture/OrderFixture.java
package com.example.orders.support.fixture;

import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;

public final class OrderFixture {
    private final JdbcTemplate jdbc;

    public OrderFixture(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public String newSku() {
        return "sku-it-" + UUID.randomUUID();
    }

    public String newRequestKey() {
        return "req-it-" + UUID.randomUUID();
    }

    public void givenStock(String sku, int available) {
        jdbc.update("insert into inventory(sku, available) values (?, ?)",
                sku, available);
    }

    public void cleanup(String sku, String requestKey) {
        jdbc.update(
            "delete from outbox_events where aggregate_id in " +
            "(select id from orders where request_key = ?)", requestKey);
        jdbc.update("delete from orders where request_key = ?", requestKey);
        jdbc.update("delete from inventory where sku = ?", sku);
    }
}
```

Những điều fixture này **không** làm: gọi `POST /orders`, tự xác nhận HTTP `201`, tự tính expected tồn kho sau đặt hàng, xóa tất cả `orders` hoặc cố tái sử dụng một `requestKey` toàn cục.

Điểm hạn chế cần nhận biết: `cleanup` chỉ phù hợp với **schema minh họa và bài test không có worker async đang thao tác trên cùng dữ liệu**. Trong hệ thống nhiều bảng FK, cần thêm thứ tự xóa, transaction cleanup thích hợp hoặc chuyển sang schema/container độc lập. Không `TRUNCATE` bảng dùng chung khi chạy song song.

Nên giữ các giá trị `sku` và `requestKey` trong phạm vi **mỗi test instance/method**. Nếu fixture lưu chúng vào `static` mutable state thì có thể va chạm khi JUnit chạy parallel.

## 8. Client helper: gửi request, trả đủ thông tin cho test

Client đóng gói HTTP plumbing nhưng không ẩn status và không khẳng định request phải thành công:

```java
// support/client/OrderApiClient.java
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

    public MvcResult createOrder(String key, String sku, int quantity)
            throws Exception {
        byte[] body = json.writeValueAsBytes(Map.of(
                "requestKey", key, "sku", sku, "quantity", quantity));
        return mvc.perform(post("/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content(body))
            .andReturn();
    }
}
```

Test nhận `MvcResult` nên có thể tự assert `201`, `409`, mã lỗi hoặc body. Việc mock HTTP response ngay trong helper client sẽ làm mất mục tiêu integration API → service → database. `MockMvc` đi qua Spring MVC nhưng **không mở cổng mạng**; nếu mục tiêu là HTTP socket thật, sử dụng `RANDOM_PORT` và HTTP client tương ứng.

Đừng thêm retry mặc định vào `createOrder`. Với hành động có side effect, retry âm thầm có thể che lỗi idempotency và tạo thêm đơn. Nếu cần kiểm tra retry, test phải thể hiện số lần gọi và expected behavior rõ ràng.

## 9. Probe helper: chỉ đọc kết quả thật

Probe truy vấn PostgreSQL để cung cấp bằng chứng cho assertion. Nó không seed dữ liệu, không gọi ứng dụng để “sửa” trạng thái và không tự đặt expected value:

```java
// support/probe/OrderProbe.java
package com.example.orders.support.probe;

import org.springframework.jdbc.core.JdbcTemplate;

public final class OrderProbe {
    private final JdbcTemplate jdbc;

    public OrderProbe(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public long countByRequestKey(String key) {
        Long n = jdbc.queryForObject(
                "select count(*) from orders where request_key = ?",
                Long.class, key);
        return n.longValue();
    }

    public OrderRow findByRequestKey(String key) {
        return jdbc.queryForObject(
                "select id, sku, quantity, status from orders " +
                "where request_key = ?",
                (rs, row) -> new OrderRow(
                        rs.getString("id"),
                        rs.getString("sku"),
                        rs.getInt("quantity"),
                        rs.getString("status")),
                key);
    }

    public int available(String sku) {
        Integer n = jdbc.queryForObject(
                "select available from inventory where sku = ?",
                Integer.class, sku);
        return n.intValue();
    }

    public long outboxCountFor(String orderId) {
        Long n = jdbc.queryForObject(
                "select count(*) from outbox_events " +
                "where aggregate_id = cast(? as uuid) " +
                "and event_type = 'OrderCreated'",
                Long.class, orderId);
        return n.longValue();
    }

    public record OrderRow(
            String id, String sku, int quantity, String status) {}
}
```

Đọc bằng `JdbcTemplate` cho oracle tương đối độc lập với repository đang ghi dữ liệu. Nếu hệ thống yêu cầu kiểm tra JPA mapping cụ thể, bổ sung repository integration test. Với “không có đơn”, gọi `countByRequestKey` rồi assert bằng `0`; đừng dựa vào exception của `findByRequestKey` để đoán trạng thái.

**Lưu ý về transaction:** `repository.save()` hoặc `flush()` không chứng minh dữ liệu đã commit. Với test cần xác minh persistence/after-commit, không bao test bằng `@Transactional` rollback mặc định; quan sát sau request hoàn tất bằng kết nối/transaction độc lập khi cần. Các side effect HTTP hoặc Kafka ở thread/process khác không bị rollback chỉ vì test rollback.

## 10. Test case sau khi tách helper

Test đọc được từ trên xuống: dữ liệu Given, thao tác When, kết quả Then. Các kỳ vọng quan trọng xuất hiện **ngay trong phương thức test**:

```java
// integration/CreateOrderIT.java
package com.example.orders.integration;

import com.example.orders.support.client.OrderApiClient;
import com.example.orders.support.environment.PostgresITConfiguration;
import com.example.orders.support.fixture.OrderFixture;
import com.example.orders.support.probe.OrderProbe;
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
@Import(PostgresITConfiguration.class)
class CreateOrderIT {
    @Autowired JdbcTemplate jdbc;
    @Autowired MockMvc mvc;
    @Autowired ObjectMapper json;

    private OrderFixture fixture;
    private OrderApiClient api;
    private OrderProbe probe;
    private String sku;
    private String key;

    @BeforeEach
    void setUp() {
        fixture = new OrderFixture(jdbc);
        api = new OrderApiClient(mvc, json);
        probe = new OrderProbe(jdbc);
        sku = fixture.newSku();
        key = fixture.newRequestKey();
    }

    @AfterEach
    void tearDown() {
        fixture.cleanup(sku, key);
    }

    @Test
    void validOrderCommitsOrderStockAndOutbox() throws Exception {
        // Given
        fixture.givenStock(sku, 5);

        // When
        var result = api.createOrder(key, sku, 2);

        // Then: chính test nêu kỳ vọng nghiệp vụ.
        assertThat(result.getResponse().getStatus()).isEqualTo(201);
        var body = json.readTree(result.getResponse().getContentAsByteArray());
        String orderId = body.path("orderId").asText();
        assertThat(orderId).isNotBlank();
        assertThat(body.path("status").asText())
                .isEqualTo("PENDING_PAYMENT");

        assertThat(probe.countByRequestKey(key)).isEqualTo(1);
        var saved = probe.findByRequestKey(key);
        assertThat(saved.id()).isEqualTo(orderId);
        assertThat(saved.sku()).isEqualTo(sku);
        assertThat(saved.quantity()).isEqualTo(2);
        assertThat(saved.status()).isEqualTo("PENDING_PAYMENT");
        assertThat(probe.available(sku)).isEqualTo(3);
        assertThat(probe.outboxCountFor(orderId)).isEqualTo(1);
    }

    @Test
    void insufficientStockDoesNotPersistOrder() throws Exception {
        // Given
        fixture.givenStock(sku, 1);

        // When
        var result = api.createOrder(key, sku, 2);

        // Then: lỗi có chủ đích, không bị client helper nuốt.
        assertThat(result.getResponse().getStatus()).isEqualTo(409);
        assertThat(probe.countByRequestKey(key)).isZero();
        assertThat(probe.available(sku)).isEqualTo(1);
    }
}
```

Nếu cần assert **không có outbox event** khi request bị từ chối, event hoặc outbox phải mang một correlation key cho phép truy vấn theo request bị từ chối. Không thể xác nhận điều đó một cách tin cậy bằng cách query outbox theo `orderId` khi không tồn tại order ID. Đếm tổng số event trong database dùng chung cũng có thể phản ánh event của test khác. Khi schema không hỗ trợ truy vết, hãy ghi nhận giới hạn quan sát và bổ sung correlation ID theo yêu cầu của hệ thống.

Đây là **mẫu có cấu trúc rõ** phụ thuộc ứng dụng minh họa, không phải đoạn test đã được chạy trên repository này. Với security thực tế, client cũng cần cung cấp authentication tương ứng; với outbox publisher hoạt động, cần thay cách quan sát hoặc cô lập publisher có chủ đích.

## 11. Helper cho messaging và HTTP dependency

### 11.1. Đối với Kafka: helper trả sự kiện để test tự assert

Kiểm thử tích hợp có broker thật thường cần:

- `EventFixture`: tạo event với `eventId`, `orderId`, version, correlation ID và payload hợp lệ/sai mục tiêu.
- `KafkaTestClient`: publish/subscribe theo topic, serializer và consumer group riêng; quản lý offset và lifecycle.
- `EventProbe`: poll message theo key với timeout, trả event quan sát được; nếu kiểm chứng consumer side effect thì đọc database downstream.

Một API helper dễ hiểu:

```java
Duration timeout = Duration.ofSeconds(10);
OrderCreated event = eventProbe.awaitOrderCreated(orderId, timeout);

assertThat(event.orderId()).isEqualTo(orderId);
assertThat(event.eventVersion()).isEqualTo(1);
```

Helper `awaitOrderCreated` là **hợp đồng cần tự triển khai**, không phải method có sẵn của Kafka/Testcontainers. Nó cần tránh bỏ mất message do polling, giới hạn timeout và đưa nguyên nhân thất bại có ích (topic, key, offset, correlation ID). Test quyết định giới hạn chờ và các trường phải đúng.

Không nên dùng:

```java
// Che mốc kiểm chứng và timeout; một helper làm nhiều bước.
kafkaHelper.publishWaitConsumeAndVerifyEverything();
```

**Phân biệt mốc quan sát:** outbox row đã commit, broker đã nhận và consumer đã xử lý là ba kết quả khác nhau. Probe đọc broker không chứng minh database downstream đã cập nhật payment. Với delivery at-least-once, có thể nhận trùng message; tiêu chí quan trọng thường là **một hiệu ứng nghiệp vụ** sau xử lý trùng, chứ không khẳng định broker chỉ gửi đúng một bản vật lý.

### 11.2. Đối với HTTP stub: lifecycle chung, response riêng từng case

Giả sử `OrderService` gọi HTTP Inventory API. Nên đặt việc khởi tạo WireMock server/port động trong environment, còn response `200`, `404`, `429`, `503` hoặc timeout thuộc từng tình huống:

```java
// Trích đoạn: wireMock được khởi tạo và inject base URL trước khi test.
wireMock.stubFor(get(urlEqualTo("/stock/" + sku))
    .willReturn(aResponse()
        .withStatus(503)
        .withHeader("Content-Type", "application/json")
        .withBody("{\"error\":\"UNAVAILABLE\"}")));

var response = api.createOrder(key, sku, 2);
assertThat(response.getResponse().getStatus()).isEqualTo(503);
assertThat(probe.countByRequestKey(key)).isZero();
```

Đây là trích đoạn minh họa, không bao gồm khởi tạo, reset mappings, import và cấu hình retry. Với HTTP stub, cần đảm bảo mỗi test có stub state riêng hoặc reset đúng lúc. Không nên để helper cố tình đổi `503` thành `200` để “giảm flaky”. Nếu muốn test retry, số lần và giới hạn thời gian phải là kỳ vọng có thể quan sát ở test.

**Ranh giới bằng chứng:** stub chứng minh HTTP client phản ứng đúng với response giả lập. Nó không chứng minh provider ngoài hệ thống đang thực sự tương thích; contract verification hoặc kiểm thử provider riêng phụ trách việc đó.

## 12. Khi nào có thể đặt assertion vào helper?

Nguyên tắc “assertion ở test” không có nghĩa cấm mọi assertion helper. Có trường hợp quy tắc **ổn định, lặp lại và có tên thể hiện đầy đủ ý nghĩa** nên được tách:

```java
assertOrderPersisted(
        probe.findByRequestKey(key),
        orderId, sku, 2, "PENDING_PAYMENT");
```

Nhưng helper này phải minh bạch về điều nó kiểm tra. Không nên đặt tên `assertEverythingOkay()` rồi âm thầm kiểm tra cả inventory, Kafka và payment. Một lựa chọn khác là giữ các assertion quan trọng tại test và chỉ đóng gói cơ chế đọc dữ liệu trong `probe`; cách đó thường dễ bảo trì hơn khi expected value khác nhau giữa case.

| Mẫu helper assertion | Đánh giá | Điều kiện |
|---|---|---|
| `assertThatOrderRowMatches(actual, expected)` | Có thể chấp nhận | `expected` hiện rõ trong test; thông báo lỗi cho biết field sai |
| `assertApiContract(response, 201, expectedStatus)` | Có thể chấp nhận | Không ẩn các expected khác; có ích khi hợp đồng lặp lại |
| `assertHappyPath()` | Nên tránh | Không biết field nào được kiểm tra và dữ liệu nào là expected |
| `verifySystemIsHealthy()` sau khi tạo đơn | Không đủ | Health/liveness không chứng minh trạng thái nghiệp vụ |
| Helper bắt exception và chỉ ghi log | Sai mục tiêu | Làm test PASS khi tương tác quan trọng đã thất bại |

Một helper assertion tốt giúp **giải thích lỗi**; helper gây hại làm mất dấu vết **vì sao PASS/FAIL**.

## 13. Quy tắc vận hành: lifecycle, isolation, lỗi và CI

### 13.1. Dữ liệu dùng chung là nguy cơ lớn hơn code dùng chung

Chia sẻ helper và database container có thể an toàn nếu mỗi test có `sku`, `requestKey` và `eventId` riêng. Chia sẻ **mutable state** giữa test thì dễ gây lỗi ngẫu nhiên:

| Nguy cơ | Tác động | Cách kiểm soát |
|---|---|---|
| `static String currentOrderId` bị test khác ghi đè | Assertion đọc đơn của test khác | Giữ ID trong method/test instance |
| Helper có `currentResponse` mutable dùng chung | Race khi chạy song song | Trả response cho caller; không lưu global |
| Cleanup toàn bảng | Test khác mất fixture | Cleanup theo khóa sở hữu hoặc schema/container riêng |
| Spring TestContext cache kết nối tới container đã dừng | Lỗi ngẫu nhiên giữa class | Quản lý lifecycle container phù hợp vòng đời context |
| Consumer dùng group/offset cũ | Đọc message cũ hoặc bỏ sót message | Group/offset và correlation ID riêng |
| Helper tự sleep cố định | Flaky dưới tải CI | Poll điều kiện với timeout hữu hạn |
| Helper thay config Spring runtime | Test sau bị ảnh hưởng | Profile/context khác khi thực sự cần; hạn chế `@DirtiesContext` |

Không coi `@Transactional` trên test là cơ chế cleanup vạn năng: một request ở server thread khác hoặc một message đã publish không tự rollback theo transaction của test. Khi kiểm chứng commit/after-commit, test phải quan sát từ giao dịch độc lập hoặc một ranh giới đã hoàn tất.

### 13.2. Helper không được làm mờ nguyên nhân thất bại

Một lớp helper dùng chung nên:

1. Ném exception có nguyên nhân gốc hoặc báo lỗi có ngữ cảnh (request key, topic, SQL operation) thay vì catch rồi bỏ qua.
2. Trả response/error nguyên bản hoặc DTO đủ thông tin để test assert đường lỗi.
3. Với polling, báo timeout cùng correlation ID, số message đã đọc và dữ liệu chẩn đoán phù hợp; không chờ vô hạn.
4. Không tự động retry thao tác tạo đơn hay thanh toán trừ khi test đang **cố ý kiểm chứng retry**.
5. Không log dữ liệu nhạy cảm, token hoặc password khi bổ sung thông tin để debug.

Ví dụ không nên làm:

```java
try {
    api.createOrder(key, sku, 2);
} catch (Exception e) {
    System.out.println("Request thất bại, tiếp tục...");
}
```

Sau đoạn đó, test có thể vẫn chạy và PASS vì không còn kiểm tra kết quả request. Nếu failure là một phần của kịch bản, hãy lấy phản hồi thực và assert lỗi; nếu không, để exception làm test FAIL.

### 13.3. Helper có hợp đồng và owner rõ ràng

Trong repository nhiều nhóm, helper dùng chung nên có:

- **Tên và trách nhiệm** dễ tìm; API public tối thiểu và tài liệu ngắn về side effect.
- **Ví dụ caller** cho tình huống bình thường và đường lỗi; cảnh báo khi helper seed hoặc xóa dữ liệu.
- **Thay đổi tương thích**: khi sửa schema/test protocol, cập nhật probe/fixture cùng các test liên quan; không âm thầm thay expected status trong helper để toàn suite xanh.
- **Ranh giới package/module** hợp lý: helper Kafka nằm gần test messaging; helper API nằm gần feature; configuration thực sự chung mới chia sẻ rộng.
- **Người chịu trách nhiệm** bảo trì khi migration, message schema, image container hoặc Spring Boot version thay đổi.

Không bắt buộc viết test riêng cho mọi method helper một dòng. Những helper phức tạp có rủi ro riêng (ví dụ polling Kafka không bỏ mất event, cleanup theo FK, giả lập clock và fault injection) có thể cần kiểm tra hoặc sử dụng có chủ đích trong suite để phát hiện lỗi của công cụ test.

## 14. Quy trình refactor helper gây che khuất

Giả sử bắt đầu từ:

```java
@Test
void retriesDoNotDuplicateOrders() {
    orderHelper.runIdempotencyScenario();
}
```

Nên refactor theo các bước:

1. **Đọc implementation helper và các caller** để xác định thao tác nào là Given, When, Then; ghi nhận hidden retry, transaction và cleanup.
2. **Tách đầu vào quan trọng** thành tham số hoặc biến trong test: `requestKey`, SKU, quantity, số lần gửi.
3. **Tách side effect**: seed trong fixture, request trong client, query trong probe; giữ assertion ở test.
4. **Giữ ý nghĩa hợp đồng**: khi gửi cùng key hai lần, chỉ một đơn được commit, tồn kho giảm một lần, phản hồi cùng `orderId`.
5. **Xóa đường cũ đã thay thế** sau khi chuyển hết caller và kiểm chứng suite liên quan; tránh giữ hai helper có ngữ nghĩa gần giống nhưng khác mặc định.

Phiên bản dễ đọc hơn:

```java
String sku = fixture.newSku();
String key = fixture.newRequestKey();
fixture.givenStock(sku, 5);

var first = api.createOrder(key, sku, 2);
var second = api.createOrder(key, sku, 2);

assertThat(first.getResponse().getStatus()).isEqualTo(201);
// Giả định hợp đồng idempotency trả 200 cho lần gửi lại.
assertThat(second.getResponse().getStatus()).isEqualTo(200);
String id1 = json.readTree(first.getResponse().getContentAsString())
        .path("orderId").asText();
String id2 = json.readTree(second.getResponse().getContentAsString())
        .path("orderId").asText();
assertThat(id2).isEqualTo(id1);
assertThat(probe.countByRequestKey(key)).isEqualTo(1);
assertThat(probe.available(sku)).isEqualTo(3);
assertThat(probe.outboxCountFor(id1)).isEqualTo(1);
```

`200` ở lần gửi lại là **quy ước của ví dụ**, không phải hành vi HTTP bắt buộc cho mọi API idempotent. Nếu sản phẩm trả `201` hoặc `202` cho retry theo hợp đồng, test phải dùng giá trị đó. Trong test thật, cần đặt đoạn này trong scope có cleanup và cấu hình như `CreateOrderIT` ở trên.

Điểm quan trọng không phải số dòng ít nhất, mà là một reviewer có thể đối chiếu trực tiếp **yêu cầu → hành động → assertion**.

## 15. Bài tập tự thực hành

**Bối cảnh:** `PaymentService` gọi HTTP Order API để xác minh `orderId`, sau đó lưu payment vào PostgreSQL và ghi `PaymentRequested` vào outbox. Một lớp `PaymentHelper` hiện có các phương thức `setupAndPay()`, `verifyHappyPath()`, `retryUntilSuccess()` và `clearDatabase()`.

**Yêu cầu:** thiết kế lại helper để hai test sau rõ ràng:

1. **Đơn hợp lệ:** Order API stub trả `200`; gửi POST thanh toán; API trả mã thành công theo hợp đồng; đúng một payment row có `amount=125000` và một outbox event liên kết `paymentId`.
2. **Order API timeout:** stub giả lập timeout; API trả lỗi/fallback đã thống nhất; không tạo payment hoặc outbox mới; số lần retry không vượt giới hạn cấu hình.

Hãy phân loại mỗi trách nhiệm:

| Thành phần | Việc nên làm |
|---|---|
| `PaymentFixture` | Sinh `paymentKey`, tạo dữ liệu khách hàng/đơn cần thiết do test sở hữu |
| `OrderApiStub` | Cấu hình `200`, timeout và ghi nhận request; reset state theo test |
| `PaymentApiClient` | Gửi POST thanh toán, trả HTTP response đầy đủ |
| `PaymentProbe` | Chỉ đọc payment/outbox đã commit bằng khóa của test |
| `PaymentITEnvironment` | Cấp PostgreSQL Testcontainers, port HTTP stub và cấu hình Spring |
| `PaymentCreationIT` | Chọn Given/When, assert status, payment row, event, retry và absence of side effects |

**Câu hỏi mở:** Khi nào việc thêm helper `assertNoPaymentWasCreated()` là hợp lý? Một câu trả lời tốt cần chỉ rõ helper được phép kiểm tra những bảng/hiệu ứng nào, khóa truy vấn do ai truyền vào, liệu nó có vô tình dọn dữ liệu hay không, và expected value có dễ nhìn thấy từ test hay không.

## 16. Checklist trước khi chấp nhận helper dùng chung

- [ ] Tên helper diễn đạt đầy đủ việc nó làm; không ẩn nhiều giai đoạn Given–When–Then trong một lời gọi.
- [ ] Test vẫn cho thấy dữ liệu đầu vào, hành động nghiệp vụ và expected value.
- [ ] Fixture chỉ tạo và dọn dữ liệu **thuộc test**; không làm thay kết quả đang quan sát.
- [ ] Client trả cả success/error; không nuốt exception, đổi status hay tự retry ngoài ý muốn.
- [ ] Probe có tính đọc thuần, truy vấn bằng correlation key và không giả định database dùng riêng hoàn toàn.
- [ ] Assertion helper (nếu có) có tên và tham số tường minh, báo lỗi dễ chẩn đoán.
- [ ] Lifecycle PostgreSQL/Kafka/WireMock, dynamic port, Spring context và timeout được kiểm soát.
- [ ] Không có `static` mutable state dùng chung gây race giữa các test.
- [ ] Test pass khi chạy riêng, chạy lại và chạy cùng suite/CI trong mức song song được hỗ trợ.
- [ ] Thay đổi helper không âm thầm đổi hợp đồng nghiệp vụ mà nhiều test đang kỳ vọng.

## 17. Tổng kết

Helper dùng chung tốt giúp test tập trung vào hành vi nhưng không làm mờ bằng chứng kiểm thử. Trong kiểm thử tích hợp, hãy **tách fixture để dựng Given, client để thực hiện When, probe để quan sát Then và environment để quản lý phụ thuộc thật**. Giữ các giá trị nghiệp vụ, expected status, trạng thái đã commit và tác động bất đồng bộ dễ nhìn thấy trong test. Khi helper nhỏ, có vòng đời và side effect rõ ràng, các bài kiểm thử JUnit/Spring/Testcontainers sẽ dễ đọc, dễ sửa, ít phụ thuộc thứ tự và đáng tin cậy hơn trên CI.
