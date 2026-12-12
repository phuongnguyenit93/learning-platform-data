# Tích hợp reactive database, HTTP client hoặc message consumer

## 1. Vì sao integration test reactive cần tư duy khác?

Trong ứng dụng Spring WebFlux, một endpoint có thể nhận HTTP request, ghi PostgreSQL qua R2DBC, gọi một nhà cung cấp bên ngoài qua `WebClient` và xử lý sự kiện từ Kafka. Code thường được biểu diễn bằng `Mono` và `Flux`, nhưng các publisher này **không mặc nhiên chạy ngay khi được tạo**.

Một integration test có thể “xanh” nhưng vẫn sai nếu chỉ kiểm tra đã tạo được `Mono`, chưa thực sự subscribe; hoặc test gọi `block()` ở nơi production không được phép block; hoặc Kafka consumer đã nhận message nhưng chưa commit giao dịch database mà test vội xác nhận offset. Ngược lại, một test được thiết kế đúng có thể phát hiện lỗi mapping R2DBC, SQL, transaction context, HTTP timeout, serialization, retry và bất đồng bộ mà unit test với mock không bắt được.

Bài thuộc chương **WebFlux và reactive** của module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`. Mục tiêu của module là học cách thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài; thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu nhằm tạo bộ test ổn định trong CI.

Trọng tâm của bài là ba ranh giới có thể xuất hiện riêng hoặc kết hợp:

1. **Reactive database:** controller/service → R2DBC repository hoặc `DatabaseClient` → PostgreSQL thật.
2. **Reactive HTTP client:** service → `WebClient` → HTTP server/stub thực chạy qua socket.
3. **Reactive message consumer:** broker → consumer reactive → service → database/HTTP side effect → acknowledgement/commit.

### Mục tiêu học tập

Sau bài, bạn có thể:

- Giải thích khác biệt giữa xây dựng publisher và việc publisher thực thi khi được subscribe.
- Chọn đúng phạm vi test: operator, R2DBC slice, WebFlux slice, WebClient contract, Kafka consumer hoặc full integration.
- Dùng JUnit Jupiter, `StepVerifier` và `WebTestClient` để quan sát kết quả reactive có timeout.
- Cấu hình PostgreSQL Testcontainers cho kết nối `r2dbc:postgresql://...`, tránh nhầm JDBC với R2DBC.
- Kiểm tra transaction reactive, rollback, fixture đã commit và cleanup đúng phạm vi.
- Kiểm tra WebClient qua HTTP stub thực, gồm request, response, error mapping và retry có kiểm soát.
- Hiểu thứ tự xử lý message, backpressure, idempotency và thời điểm commit offset.
- Tránh lỗi blocking event loop, subscribe sai vị trí, test flaky do race và môi trường CI.

## 2. Mô hình tư duy: reactive pipeline là mô tả công việc

### 2.1. `Mono` và `Flux` biểu diễn điều gì?

Trong Project Reactor:

- `Mono<T>` biểu diễn luồng phát **tối đa một phần tử** và tín hiệu hoàn tất/lỗi.
- `Flux<T>` biểu diễn luồng có **0 đến nhiều phần tử** và tín hiệu hoàn tất/lỗi.
- Pipeline thường có tính **lazy**: các thao tác nguồn liên quan I/O bắt đầu theo subscription, tùy loại publisher nóng/lạnh và cơ chế riêng.
- Một subscriber có thể yêu cầu số lượng phần tử và nhận `onNext`, `onError` hoặc `onComplete` theo Reactive Streams protocol.

Ví dụ:

~~~java
Mono<String> result = Mono.fromSupplier(() -> {
    System.out.println("Source invoked");
    return "ok";
}).map(String::toUpperCase);

// Chỉ dựng pipeline: source chưa được gọi.
~~~

Khi một subscriber subscribe, supplier mới được chạy:

~~~java
StepVerifier.create(result)
        .expectNext("OK")
        .verifyComplete();
~~~

Không nên khái quát “mọi publisher chỉ chạy khi subscribe”: một hot source hoặc hành động được thực hiện **trước khi tạo Mono** có thể đã bắt đầu công việc. Điều quan trọng trong test là phải hiểu **khi nào side effect xảy ra**.

### 2.2. Vì sao gọi service method chưa đủ để kiểm tra tích hợp?

Sai:

~~~java
@Test
void createsOrder() {
    Mono<Order> result = orderService.create(command);

    assertThat(result).isNotNull();  // Chỉ chứng minh có object Mono.
}
~~~

Cách này không bắt buộc pipeline chạy, nên có thể chưa hề gửi SQL, gọi HTTP client hoặc publish message.

Tốt hơn:

~~~java
@Test
void createsOrder() {
    Mono<Order> result = orderService.create(command);

    StepVerifier.create(result)
            .assertNext(order ->
                    assertThat(order.status()).isEqualTo("CREATED"))
            .verifyComplete();
}
~~~

Với ranh giới integration, còn phải **quan sát hệ thống thật**: truy vấn database theo ID, đọc request trên HTTP stub hoặc kiểm tra trạng thái sau consumer, không chỉ xem kết quả Java object.

### 2.3. Luồng xử lý nhiều dependency

~~~mermaid
flowchart LR
    C[HTTP Client] --> W[WebFlux Handler]
    W --> S[Reactive Order Service]
    S --> D[R2DBC Repository / DatabaseClient]
    D --> PG[(PostgreSQL Testcontainer)]
    S --> H[WebClient]
    H --> EXT[HTTP Stub Server]
    K[(Kafka Broker)] --> MC[Reactive Message Consumer]
    MC --> S
    S --> OBS[Business state / events]
~~~

Đây là sơ đồ các ranh giới có thể kết hợp. **Không phải mọi test cần khởi động tất cả dependency**: test R2DBC không cần Kafka nếu hành vi cần bảo vệ chỉ là SQL, và test HTTP client có thể dùng stub độc lập mà không cần Spring Boot full context.

## 3. Chọn loại test reactive theo rủi ro

| Rủi ro cần bảo vệ | Phạm vi test | Thành phần thật tối thiểu | Điểm quan sát |
| --- | --- | --- | --- |
| `map`, `flatMap`, `filter` sai | Reactor operator test | Publisher/operator | `StepVerifier` signal sequence |
| Query/mapping PostgreSQL sai | R2DBC slice | R2DBC driver + PostgreSQL | Row, constraint, transaction outcome |
| WebFlux routing/validation sai | `@WebFluxTest` | Handler/router, codec, advice | `WebTestClient` status, header, body |
| HTTP client gửi sai JSON/header | HTTP client contract | `WebClient` + socket stub | Recorded request + decoded response |
| Service tạo order và outbox trong cùng reactive transaction | Service integration | Service + R2DBC/PostgreSQL | State sau transaction commit/rollback |
| Consumer giải mã message và ghi DB | Messaging integration | Broker + consumer + DB | Offset/processing state theo event ID |
| WebFlux API → service → DB | Full WebFlux integration | Reactive web app + PostgreSQL | HTTP response + DB state |
| API → HTTP client → broker/database | Full boundary test | Chỉ dependency thật liên quan | Contract của từng seam, correlation ID |

**Nguyên tắc chọn scope:** chỉ khởi động đủ các phụ thuộc để lỗi cần bảo vệ có khả năng xuất hiện và được quan sát. Việc test có `Mono` không tự làm nó trở thành integration test.

### 3.1. Reactive slice so với full app

- `@DataR2dbcTest`: tập trung vào Spring Data R2DBC và database-related infrastructure, không tự tải mọi controller/service của ứng dụng.
- `@WebFluxTest`: tập trung vào WebFlux controllers/routes, codecs và web test components theo cấu hình, không tự tải toàn bộ R2DBC/Kafka application.
- `@SpringBootTest(webEnvironment = RANDOM_PORT)`: tạo application context rộng và khởi chạy HTTP server thật theo WebFlux khi dự án được cấu hình là reactive web application.
- `WebTestClient.bindToServer()`: gửi request qua HTTP socket thật.
- `WebTestClient.bindToApplicationContext()` hoặc slice auto configuration: chạy request qua test infrastructure không yêu cầu mở socket.

Khi dự án có cả Spring MVC và WebFlux trên classpath, Spring Boot có thể chọn Servlet/MVC mặc định; phải xác nhận **web application type** thật đang chạy trước khi gọi một bài test là WebFlux integration.

## 4. Test reactive với `StepVerifier`: những phép kiểm tra cần thiết

### 4.1. Success, empty, error và completion

~~~java
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

StepVerifier.create(Mono.just("PAID"))
        .expectNext("PAID")
        .verifyComplete();

StepVerifier.create(Mono.<String>empty())
        .verifyComplete();

StepVerifier.create(Mono.<String>error(
                new IllegalStateException("duplicate")))
        .expectError(IllegalStateException.class)
        .verify();
~~~

`expectNext` chứng minh giá trị được phát; `verifyComplete` còn yêu cầu tín hiệu hoàn tất thành công. Nếu chỉ quan sát phần tử đầu tiên mà không đợi completion, lỗi xuất hiện về sau có thể bị bỏ sót.

### 4.2. Đặt giới hạn thời gian để tránh treo CI

Một publisher do consumer/service kết nối sai có thể không bao giờ hoàn tất. Dùng giới hạn thời gian khi verify:

~~~java
StepVerifier.create(service.findOrder(orderId))
        .assertNext(order ->
                assertThat(order.status()).isEqualTo("CREATED"))
        .expectComplete()
        .verify(Duration.ofSeconds(10));
~~~

Đây là timeout của **phép kiểm thử**, không thay thế timeout thực của JDBC/R2DBC, HTTP client hoặc Kafka consumer. Chọn mức hợp lý dựa trên môi trường CI, không “sửa” lỗi race bằng timeout rất lớn.

### 4.3. Kiểm tra backpressure có chủ đích

Với một `Flux` hữu hạn:

~~~java
Flux<Integer> values = Flux.range(1, 5);

StepVerifier.create(values, 0)
        .thenRequest(2)
        .expectNext(1, 2)
        .thenRequest(3)
        .expectNext(3, 4, 5)
        .verifyComplete();
~~~

`initialRequest = 0` giúp xác minh publisher chỉ phát khi có demand theo Reactive Streams semantics. Tuy nhiên, chỉ điều đó chưa chứng minh driver SQL, HTTP client hoặc Kafka broker ngoài thực tế đáp ứng backpressure đúng dưới tải; các ranh giới I/O cần test chuyên biệt.

### 4.4. Virtual time: hữu ích nhưng không thay thế integration thực

~~~java
StepVerifier.withVirtualTime(() ->
        Mono.delay(Duration.ofMinutes(5))
                .map(value -> "EXPIRED"))
    .thenAwait(Duration.ofMinutes(5))
    .expectNext("EXPIRED")
    .verifyComplete();
~~~

Virtual time hữu ích để test retry/backoff/timeout operator khi scheduler được kiểm soát. Nó **không làm PostgreSQL, WebClient socket hoặc Kafka broker chạy bằng đồng hồ ảo**, và có thể thất bại nếu publisher được tạo trước khi virtual scheduler được thiết lập hoặc dùng scheduler không chịu sự điều khiển của virtual time.

## 5. Tích hợp database reactive bằng R2DBC

### 5.1. R2DBC khác JDBC ở đâu?

JDBC thường dùng mô hình blocking connection/query. R2DBC cung cấp API giao tiếp với relational database qua reactive streams và hỗ trợ driver không blocking cho protocol tương ứng.

| Khía cạnh | JDBC/JPA | R2DBC |
| --- | --- | --- |
| Kiểu API phổ biến | `Connection`, `JdbcTemplate`, `JpaRepository` | `ConnectionFactory`, `DatabaseClient`, `ReactiveCrudRepository` |
| Cách chờ kết quả | Call thường block thread | Publisher được subscribe; xử lý bất đồng bộ |
| ORM | JPA/Hibernate có entity lifecycle, lazy loading | Spring Data R2DBC mapping, không phải JPA ORM |
| Transaction context | Thường thread-bound qua JDBC transaction manager | Gắn với Reactor Context qua `ReactiveTransactionManager` |
| Bài test thông thường | AssertJ/JUnit với call đồng bộ | `StepVerifier` hoặc `WebTestClient` |
| Database thật | PostgreSQL JDBC driver | PostgreSQL R2DBC driver |
| Migration | Flyway/Liquibase thường qua JDBC | Vẫn thường cần JDBC datasource riêng để chạy migration |

Một test R2DBC phải dùng **R2DBC driver/connection** để thực sự xác minh luồng reactive. Không chỉ đặt return type `Mono` quanh lời gọi `JdbcTemplate` rồi kết luận I/O đã non-blocking.

### 5.2. Dependencies thường cần

Trong dự án Spring Boot dùng BOM/dependency management tương thích:

~~~xml
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-webflux</artifactId>
  </dependency>

  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-r2dbc</artifactId>
  </dependency>

  <dependency>
    <groupId>org.postgresql</groupId>
    <artifactId>r2dbc-postgresql</artifactId>
    <scope>runtime</scope>
  </dependency>

  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
  </dependency>

  <dependency>
    <groupId>io.projectreactor</groupId>
    <artifactId>reactor-test</artifactId>
    <scope>test</scope>
  </dependency>

  <dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>junit-jupiter</artifactId>
    <scope>test</scope>
  </dependency>

  <dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>postgresql</artifactId>
    <scope>test</scope>
  </dependency>
</dependencies>
~~~

Đây là dependencies minh họa theo hệ Spring Boot 3.x/Testcontainers 1.x thường gặp; artifact/versions cần đồng bộ với BOM và phiên bản ứng dụng thật. Nếu migration dùng Flyway/Liquibase có thể phải thêm PostgreSQL JDBC driver và khai báo datasource/migration connection riêng: đừng mặc định công cụ JDBC migration sẽ chạy qua R2DBC `ConnectionFactory`.

### 5.3. PostgreSQL Testcontainers và R2DBC URL

`PostgreSQLContainer` biết cách khởi động PostgreSQL server thật trong Docker. Nhưng **`postgres.getJdbcUrl()` trả URL có prefix `jdbc:postgresql:`**, không dùng trực tiếp được làm `spring.r2dbc.url`.

R2DBC cần địa chỉ dạng:

~~~text
r2dbc:postgresql://<host>:<mapped-port>/<database-name>
~~~

Ví dụ JUnit + Testcontainers cung cấp properties:

~~~java
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
abstract class PostgresR2dbcBaseIT {

    @Container
    static final PostgreSQLContainer<?> POSTGRES =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void r2dbcProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.r2dbc.url", () ->
                "r2dbc:postgresql://"
                    + POSTGRES.getHost()
                    + ":" + POSTGRES.getMappedPort(5432)
                    + "/" + POSTGRES.getDatabaseName());

        registry.add("spring.r2dbc.username", POSTGRES::getUsername);
        registry.add("spring.r2dbc.password", POSTGRES::getPassword);
    }
}
~~~

Đây là **mẫu cấu hình**. Khi nhiều lớp kế thừa cùng base, cần xem vòng đời `@Container` và Spring context cache: JUnit extension có thể stop container sau từng lớp trong khi context được cache. Nếu suite muốn reuse Spring context qua nhiều lớp, cân nhắc container sống đủ lâu (singleton per-JVM không bị extension stop sau class) hoặc container được Spring Boot test infrastructure quản lý cùng vòng đời context.

Không hardcode cổng host `5432`. `getMappedPort(5432)` nhận cổng host do Testcontainers cấp cho container port 5432.

### 5.4. Migration phải sẵn sàng trước khi test query

Một PostgreSQL container mới thường không có bảng nghiệp vụ. Cần schema theo ứng dụng:

~~~sql
CREATE TABLE orders (
    id UUID PRIMARY KEY,
    client_order_id VARCHAR(120) NOT NULL UNIQUE,
    status VARCHAR(30) NOT NULL
);

CREATE TABLE outbox_events (
    id UUID PRIMARY KEY,
    aggregate_key VARCHAR(120) NOT NULL,
    event_type VARCHAR(80) NOT NULL
);
~~~

Ví dụ schema tối giản; trong dự án thực hãy chạy **migration đã version** thay vì để mỗi test ngẫu nhiên tạo bảng.

Lưu ý: Spring Boot có thể cấu hình Flyway/Liquibase với một **JDBC datasource riêng** dù ứng dụng chính dùng R2DBC. Nếu muốn test migration thật, cần bảo đảm công cụ migration thực thi đúng database và hoàn thành **trước** khi R2DBC test bắt đầu. Một test chỉ tạo DDL bằng `DatabaseClient` không tự chứng minh migration sản phẩm có thể triển khai.

## 6. Ví dụ `@DataR2dbcTest` + PostgreSQL thật

### 6.1. Khi nào dùng data slice?

`@DataR2dbcTest` tập trung vào R2DBC-related auto configuration, repositories và database interaction. Nó không tự khởi chạy đầy đủ HTTP server hoặc Kafka listeners.

Giả sử có model:

~~~java
import java.util.UUID;
import org.springframework.data.annotation.Id;
import org.springframework.data.relational.core.mapping.Table;

@Table("orders")
public record OrderRow(
        @Id UUID id,
        String clientOrderId,
        String status) {
}
~~~

Với Spring Data R2DBC, cần chú ý mapping tên cột như `client_order_id` theo naming strategy/converters của dự án. Đối với schema khác, khai báo `@Column("client_order_id")` nếu cần rõ ràng. Một record immutable có yêu cầu về constructor/ID mapping; ví dụ minh họa dựa trên mapping được cấu hình phù hợp.

Repository:

~~~java
import java.util.UUID;
import org.springframework.data.repository.reactive.ReactiveCrudRepository;
import reactor.core.publisher.Mono;

public interface OrderRepository
        extends ReactiveCrudRepository<OrderRow, UUID> {

    Mono<OrderRow> findByClientOrderId(String clientOrderId);
}
~~~

### 6.2. Test R2DBC bằng `DatabaseClient` và StepVerifier

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.data.r2dbc.DataR2dbcTest;
import org.springframework.r2dbc.core.DatabaseClient;
import reactor.test.StepVerifier;

@DataR2dbcTest
class OrderR2dbcIT extends PostgresR2dbcBaseIT {

    @Autowired DatabaseClient database;

    @Test
    void writesAndReadsOrderThroughPostgres() {
        UUID id = UUID.randomUUID();
        String businessKey = "it-" + UUID.randomUUID();

        var pipeline = database.sql("""
                    INSERT INTO orders(id, client_order_id, status)
                    VALUES (:id, :key, :status)
                    """)
                .bind("id", id)
                .bind("key", businessKey)
                .bind("status", "PENDING")
                .fetch()
                .rowsUpdated()
                .then(database.sql("""
                    SELECT status FROM orders
                    WHERE client_order_id = :key
                    """)
                        .bind("key", businessKey)
                        .map((row, metadata) ->
                                row.get("status", String.class))
                        .one());

        StepVerifier.create(pipeline)
                .expectNext("PENDING")
                .expectComplete()
                .verify(Duration.ofSeconds(10));
    }
}
~~~

**Điều kiện chạy:** project cần cấu hình Spring Data R2DBC, schema/migrations có bảng `orders`, Docker/Testcontainers chạy được và class test ở package phù hợp. `@DataR2dbcTest` có thể áp dụng default database initialization/configuration phụ thuộc Spring Boot version; hãy xác minh nó thật sự dùng `spring.r2dbc.url` từ Testcontainers.

Mẫu này minh họa reactive SQL subscription thực. Nó kiểm tra insert/query trên PostgreSQL, nhưng chưa chứng minh HTTP controller hoặc Kafka consumer hoạt động.

### 6.3. Vấn đề cleanup trong R2DBC test

Không nên mặc định `@DataR2dbcTest` tự rollback mọi test như `@DataJpaTest`. Spring TestContext test-managed transaction truyền thống dựa vào `PlatformTransactionManager` và thread-bound context; reactive transactions dùng `ReactiveTransactionManager` với Reactor Context. Vì thế, **đừng dựa vào `@Transactional` trên test method để giả định toàn bộ reactive publisher sẽ tự rollback**.

Nếu test dùng shared container, hãy cleanup theo `businessKey`, hoặc dùng schema/container riêng cho nhóm phá dữ liệu. Có thể tạo cleanup publisher ở `@AfterEach` và subscribe có kiểm soát từ JUnit test thread:

~~~java
@AfterEach
void cleanMyFixture() {
    if (businessKey != null) {
        StepVerifier.create(
                database.sql("""
                        DELETE FROM orders
                        WHERE client_order_id = :key
                        """)
                    .bind("key", businessKey)
                    .fetch()
                    .rowsUpdated())
            .expectNextCount(1)
            .verifyComplete();
    }
}
~~~

Đây là **khung minh họa** nếu `businessKey` là field được gán trong mỗi test. `rowsUpdated()` thường phát một số biểu diễn lượng row xóa, kể cả khi giá trị bằng 0; `expectNextCount(1)` kiểm tra publisher đã phát một kết quả, không kiểm tra đúng một row bị xóa. Nếu cleanup cần yêu cầu xóa đúng một row, hãy assert **giá trị emitted** (ví dụ `assertNext(count -> assertThat(count).isEqualTo(1L))` theo kiểu số mà API trả về).

Với schema có foreign keys/outbox, dọn theo thứ tự phụ thuộc hoặc transaction riêng. Không `TRUNCATE` bảng shared khi các test chạy song song.

## 7. Reactive transaction: commit/rollback dựa trên subscription

### 7.1. Transaction context không gắn với thread theo cách JDBC

Trong Spring Reactive Transaction Management:

- `R2dbcTransactionManager` triển khai `ReactiveTransactionManager` cho R2DBC.
- Transaction state được truyền qua **Reactor Context** trong publisher chain.
- `TransactionalOperator` hoặc `@Transactional` trên phương thức **trả reactive publisher** có thể tạo transaction cho các thao tác khi publisher được subscribe.
- Các thao tác DB phải tham gia **cùng reactive chain/context** để thuộc cùng transaction.
- Một lời gọi `subscribe()` tách biệt bên trong service có thể thoát khỏi thứ tự/transaction đang mong đợi.

### 7.2. Ví dụ atomic order + outbox

Giả sử service cần ghi `orders` và `outbox_events` nguyên tử:

~~~java
import org.springframework.transaction.reactive.TransactionalOperator;
import reactor.core.publisher.Mono;

public class ReactiveOrderService {

    private final OrderRepository orders;
    private final OutboxRepository outbox;
    private final TransactionalOperator tx;

    public ReactiveOrderService(
            OrderRepository orders,
            OutboxRepository outbox,
            TransactionalOperator tx) {
        this.orders = orders;
        this.outbox = outbox;
        this.tx = tx;
    }

    public Mono<OrderRow> create(CreateOrderCommand command) {
        OrderRow order = command.toRow();

        return orders.save(order)
                .flatMap(saved ->
                        outbox.save(OutboxEvent.orderCreated(saved))
                                .thenReturn(saved))
                .as(tx::transactional);
    }
}
~~~

`OutboxRepository`, `OutboxEvent` và `CreateOrderCommand` là các kiểu domain giả định; ví dụ tập trung vào cấu trúc transaction. `as(tx::transactional)` áp dụng transaction operator lên **một reactive pipeline**, không subscribe độc lập từng thao tác.

Nếu dùng `@Transactional` trên reactive service được Spring quản lý qua proxy:

~~~java
@Transactional
public Mono<OrderRow> create(CreateOrderCommand command) {
    return orders.save(command.toRow())
            .flatMap(saved ->
                    outbox.save(OutboxEvent.orderCreated(saved))
                            .thenReturn(saved));
}
~~~

Phải có `ReactiveTransactionManager` phù hợp, phương thức được gọi qua Spring proxy và publisher nằm trong transactional execution. Tự gọi method qua `this.create(...)` từ cùng bean hoặc tạo pipeline ngoài proxy có thể không áp dụng annotation như mong đợi.

### 7.3. Anti-pattern: subscribe riêng trong service

Sai:

~~~java
public Mono<OrderRow> create(CreateOrderCommand command) {
    outbox.save(OutboxEvent.from(command)).subscribe();
    return orders.save(command.toRow());
}
~~~

Ở đây:

1. `outbox.save(...).subscribe()` bắt đầu một luồng độc lập.
2. Luồng đó không được nối bằng `flatMap` vào luồng trả về.
3. Caller không đợi outbox hoàn tất và không kiểm soát lỗi của subscription tách biệt.
4. Transaction operator bao ngoài `orders.save(...)` không nhất thiết bao gồm outbox write.
5. Test có thể kiểm tra order sớm hơn outbox, gây race.

Tốt hơn: **compose** bằng `flatMap`, `then`, `zipWhen` hoặc operator phù hợp và chỉ subscribe ở boundary do framework/lifecycle quản lý.

### 7.4. Test rollback thật thay vì chỉ test failure signal

Một test phát hiện lỗi trả về không đủ chứng minh database không để lại order.

Quy trình đề xuất:

~~~text
Given:
  clientOrderId = UUID, DB chưa có order theo ID đó.
  Cấu hình constraint/fault để outbox write thất bại.
When:
  Subscribe vào service.create(command).
Then:
  Publisher kết thúc bằng error mong đợi.
  Query PostgreSQL bằng một subscription/connection độc lập:
    orders theo clientOrderId = 0
    outbox_events theo aggregate key = 0
Finally:
  Cleanup dữ liệu phụ nếu scenario có tạo.
~~~

Khi negative SQL làm PostgreSQL transaction ở trạng thái lỗi, để transaction manager rollback hoàn tất rồi mới dùng connection độc lập để quan sát. Không tiếp tục query trên một transaction đã aborted.

### 7.5. Phân biệt R2DBC transaction và Kafka transaction

Reactive database transaction **không tự bao trùm** việc publish Kafka hoặc gọi HTTP provider. Nếu cần nhất quán giữa DB và Kafka, cân nhắc transactional outbox, idempotency và xử lý retry phù hợp. Đừng kết luận chỉ vì `TransactionalOperator` bao quanh `orders.save().then(kafkaSend)` thì hai hệ thống có atomic commit chung.

## 8. WebFlux API integration test với WebTestClient

### 8.1. WebTestClient có hai kiểu quan sát

`WebTestClient` có thể gắn với WebFlux application context/controller hoặc gửi HTTP qua socket thật. Đây là những scope khác nhau:

| Kiểu dùng | Đường thực thi | Bảo vệ tốt | Không chứng minh |
| --- | --- | --- | --- |
| `WebTestClient.bindToController(...)` | Controller test setup được chỉ định | Routing/codec/validation controller | Toàn bộ bean wiring/production network |
| `@WebFluxTest` + `WebTestClient` | WebFlux slice context | Endpoint/JSON/errors/filter thuộc slice | Service/R2DBC/Kafka ngoài slice |
| `WebTestClient.bindToApplicationContext(...)` | WebFlux context | Các handler/filter/codec được nạp | Socket HTTP thực |
| `WebTestClient.bindToServer()` | HTTP client → host:port thật | Server socket, HTTP transport + ứng dụng chạy | Proxy/TLS prod nếu không nằm trong môi trường test |

Nếu test phải xác minh WebFlux server và PostgreSQL, chọn full application context + `RANDOM_PORT` và R2DBC datasource thật.

### 8.2. Ví dụ HTTP → WebFlux handler → R2DBC

Giả định ứng dụng có:

- `POST /api/orders` nhận JSON `clientOrderId`, `sku`, `quantity`.
- Controller trả `201 Created` và body có `clientOrderId`.
- Service lưu order ở PostgreSQL qua R2DBC.
- `orders` đã được tạo bằng migration và một SKU reference thích hợp tồn tại.

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.http.MediaType;
import org.springframework.r2dbc.core.DatabaseClient;
import org.springframework.test.web.reactive.server.WebTestClient;
import reactor.test.StepVerifier;

@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class CreateOrderWebFluxIT extends PostgresR2dbcBaseIT {

    @LocalServerPort int port;
    @Autowired DatabaseClient database;

    @Test
    void createsOrderOverHttpAndPersistsIt() {
        String clientOrderId = "it-" + UUID.randomUUID();

        WebTestClient client = WebTestClient.bindToServer()
                .baseUrl("http://localhost:" + port)
                .responseTimeout(Duration.ofSeconds(10))
                .build();

        client.post()
                .uri("/api/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .accept(MediaType.APPLICATION_JSON)
                .bodyValue("""
                        {
                          "clientOrderId": "%s",
                          "sku": "BOOK-001",
                          "quantity": 2
                        }
                        """.formatted(clientOrderId))
                .exchange()
                .expectStatus().isCreated()
                .expectHeader()
                    .contentTypeCompatibleWith(MediaType.APPLICATION_JSON)
                .expectBody()
                .jsonPath("$.clientOrderId")
                    .isEqualTo(clientOrderId);

        StepVerifier.create(database.sql("""
                    SELECT status FROM orders
                    WHERE client_order_id = :id
                    """)
                .bind("id", clientOrderId)
                .map((row, metadata) ->
                        row.get("status", String.class))
                .one())
            .expectNext("CREATED")
            .expectComplete()
            .verify(Duration.ofSeconds(10));
    }
}
~~~

Đây là **test minh họa cho ứng dụng đã có endpoint, schema, service, reactive web stack và migrations**; không phải lớp chạy độc lập nếu các thành phần đó chưa tồn tại. Nếu database record chỉ được ghi bất đồng bộ sau khi trả `201`, cần polling có deadline thay vì assert ngay, nhưng API phải định nghĩa rõ contract về thời điểm persistence.

### 8.3. Những điều WebTestClient thực sự chứng minh

- HTTP server của test khởi động và nhận request qua socket.
- Request JSON được decode thành input type phù hợp.
- Reactive handler/service hoàn thành công việc cần thiết để trả response.
- JSON response được encode và trả đúng HTTP status/headers.
- Khi kết hợp database probe, row của chính test tồn tại trong PostgreSQL thật.

Nhưng test này chưa chứng minh Kafka broker nhận event nếu code không kích hoạt/quan sát Kafka. Nếu thêm outbox publisher, kiểm tra nó trong một scenario riêng có broker và correlation ID.

### 8.4. Làm sạch dữ liệu sau API test

Không dựa vào `@Transactional` trên test method để rollback request được server xử lý trên thread khác. Tạo `clientOrderId` mới trong mỗi test và cleanup theo ID qua R2DBC sau khi request hoàn thành.

Nếu không thể cleanup an toàn do background processor, phải chờ job dừng hoặc hoàn tất, hoặc cấp schema/database/container riêng. Không reset database chung trong lúc test chạy song song.

## 9. Tích hợp WebClient với HTTP server giả lập thực

### 9.1. Vì sao mock `WebClient` quá sâu thường ít giá trị?

`WebClient` gồm nhiều bước: xây request, gắn headers, query params, serialize body, gửi HTTP, nhận status, deserialize response và ánh xạ lỗi. Mock các fluent interfaces như `RequestHeadersUriSpec`, `RequestHeadersSpec`, `ResponseSpec` có thể khiến test chỉ xác minh code gọi method của mock, không phát hiện:

- Path hoặc query parameter encoding sai.
- Header `Content-Type`, `Accept` hoặc authorization sai.
- Codec không đọc được JSON thực.
- Response status 4xx/5xx được ánh xạ thành exception sai.
- Timeout, retry hoặc backoff không phù hợp.
- Client vô tình gửi hai request sau một lần retry.

Một **HTTP stub server qua socket**, như MockWebServer hoặc WireMock, giúp kiểm tra hợp đồng HTTP mà không phụ thuộc nhà cung cấp thật trên Internet.

### 9.2. Ví dụ WebClient + MockWebServer

Ví dụ dùng OkHttp MockWebServer với API tương thích phiên bản đang dùng:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.test.StepVerifier;

class ProviderWebClientIT {

    @Test
    void sendsCorrectPathAndDecodesResponse() throws Exception {
        try (MockWebServer server = new MockWebServer()) {
            server.start();
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .addHeader("Content-Type", "application/json")
                    .setBody("""
                            {"availability":"IN_STOCK"}
                            """));

            WebClient client = WebClient.builder()
                    .baseUrl(server.url("/").toString())
                    .build();

            var result = client.get()
                    .uri("/api/stock?sku={sku}", "BOOK-001")
                    .retrieve()
                    .bodyToMono(String.class);

            StepVerifier.create(result)
                    .expectNextMatches(body ->
                            body.contains("IN_STOCK"))
                    .verifyComplete();

            RecordedRequest sent =
                    server.takeRequest(5, TimeUnit.SECONDS);

            assertThat(sent).isNotNull();
            assertThat(sent.getMethod()).isEqualTo("GET");
            assertThat(sent.getPath())
                    .isEqualTo("/api/stock?sku=BOOK-001");
        }
    }
}
~~~

**Lưu ý dependency/phiên bản:** API `MockWebServer`/`MockResponse`, khả năng dùng try-with-resources và package names phụ thuộc bản OkHttp MockWebServer. Với phiên bản chưa hỗ trợ `AutoCloseable`, dùng `MockWebServer server = new MockWebServer();`, `server.start()` và `server.shutdown()` trong `finally`. Ví dụ minh họa khái niệm HTTP stub thực qua loopback socket; dự án phải dùng dependency tương thích.

Phép kiểm tra body bằng `contains` mang tính minh họa. Trong test hợp đồng nghiêm túc, deserialize thành DTO với codec thực rồi assert **đúng field/schema**, không chỉ tìm một chuỗi bất kỳ trong JSON.

### 9.3. Kiểm tra lỗi từ provider

`WebClient.retrieve()` mặc định tạo error signal cho nhiều HTTP status 4xx/5xx, thường là `WebClientResponseException` hoặc subtype. Ví dụ:

~~~java
server.enqueue(new MockResponse()
        .setResponseCode(503)
        .setBody("temporary unavailable"));

Mono<String> response = client.get()
        .uri("/api/stock?sku=BOOK-001")
        .retrieve()
        .bodyToMono(String.class);

StepVerifier.create(response)
        .expectError(WebClientResponseException.ServiceUnavailable.class)
        .verify();
~~~

Giả định `server` và `client` đã được tạo như ví dụ trước; cần import `WebClientResponseException`. Nếu code dùng `onStatus` để map `503` sang exception domain, assertion phải mong đợi **domain exception**, không buộc giữ exception mặc định.

### 9.4. Timeout thực và timeout trong test là hai thứ khác nhau

- **Production timeout:** áp vào HTTP transport/response hoặc reactive pipeline để request không treo vô hạn, ví dụ Reactor Netty `responseTimeout` hoặc `Mono.timeout` theo contract.
- **Test timeout:** `StepVerifier.verify(Duration.ofSeconds(...))` giúp test CI không treo.
- **Stub delay:** dùng để mô phỏng provider chậm, so sánh kết quả với chính sách timeout thực của client.

Không nên chọn timeout của client chỉ dựa vào thông số `verify(Duration)`. Hai giới hạn bảo vệ hai tầng khác nhau.

### 9.5. Retry có thể làm side effect lặp

~~~java
Mono<String> response = client.get()
        .uri("/api/stock?sku={sku}", sku)
        .retrieve()
        .bodyToMono(String.class)
        .retryWhen(Retry.backoff(2, Duration.ofMillis(100))
                .filter(this::isTransientProviderFailure));
~~~

Ví dụ giả định `sku` và hàm `isTransientProviderFailure` được định nghĩa. `retryWhen` **resubscribe** upstream; mỗi subscription có thể gửi lại HTTP request.

- Với `GET` idempotent, retry thường dễ thiết kế hơn.
- Với `POST` tạo thanh toán, retry có thể tạo nhiều side effects nếu server không hỗ trợ idempotency key.
- Không retry mọi exception: `400` do request sai không được xử lý như lỗi mạng tạm thời.
- Cần kiểm tra giới hạn số lần thử, backoff, timeout tổng và request count ở stub.
- Test không nên bỏ qua lỗi cuối bằng một `onErrorResume` trả giá trị “success” giả nếu hợp đồng không quy định fallback.

## 10. Message consumer reactive: từ record đến database commit

### 10.1. Định nghĩa boundary cần kiểm tra

Giả sử Kafka gửi `PaymentCaptured(eventId, orderId)`; consumer cần:

1. Nhận message với key, headers, payload đúng.
2. Deserialize thành event domain.
3. Xử lý nghiệp vụ và ghi PostgreSQL thông qua R2DBC.
4. Hoàn tất **transaction database**.
5. Xác nhận/commit Kafka offset sau khi xử lý thành công.
6. Khi lỗi tạm thời, thực hiện retry hoặc dead-letter policy có kiểm soát.

Một test chỉ xác minh phương thức `handle(event)` trả `Mono.empty()` chưa chứng minh Kafka broker, deserializer, assignment, offset hoặc consumer lifecycle.

### 10.2. Thứ tự quan trọng

~~~mermaid
sequenceDiagram
    participant T as Integration Test
    participant K as Kafka Broker
    participant C as Reactive Consumer
    participant DB as PostgreSQL
    T->>DB: Tạo fixture orderId=X và commit
    T->>K: Publish PaymentCaptured(E, X)
    K->>C: Deliver record
    C->>DB: R2DBC update trạng thái + ledger(E)
    DB-->>C: Transaction committed
    C->>K: Acknowledge/commit offset
    T->>DB: Await state of X/E
    DB-->>T: Order PAID, ledger có E
~~~

**Lưu ý:** nhiều Kafka clients có cơ chế acknowledge nội bộ/batch commit không đồng nghĩa broker đã lưu offset ngay lập tức. Khi cần test chính xác commit semantics phải biết client đang dùng Spring Kafka listener, Reactor Kafka hay thư viện khác và cấu hình commit tương ứng.

### 10.3. Ví dụ Reactor Kafka về thứ tự commit

Với **Reactor Kafka** `KafkaReceiver`, một xử lý record có thể được thiết kế:

~~~java
Flux<Void> processing = receiver.receive()
        .concatMap(record ->
                paymentService.apply(record.value())
                        .then(record.receiverOffset().commit()));
~~~

Ở đây:

- `receiver` là `KafkaReceiver<String, PaymentCaptured>` đã cấu hình bootstrap servers, group ID, deserializers và subscription.
- `paymentService.apply(...)` trả `Mono<Void>` chỉ complete khi transaction nghiệp vụ cần thiết đã hoàn tất.
- `ReceiverOffset.commit()` trả về publisher cho một thao tác commit, nên `then(...)` chỉ chạy sau khi `apply` hoàn tất thành công.
- `concatMap` giữ thứ tự xử lý theo chuỗi nhận trong ví dụ và giảm rủi ro commit tiến trước xử lý, nhưng đánh đổi throughput.

**Đây không phải một consumer hoàn chỉnh để copy nguyên vào production.** Cần có error handling, retry policy, partition rebalance behavior, cancellation/shutdown và quản lý subscription trong lifecycle bean. Một `Flux` đọc Kafka thường không kết thúc tự nhiên; code phải có thành phần chủ sở hữu quá trình subscribe/stop thay vì gọi `.subscribe()` vô quản lý trong service hoặc JUnit test.

### 10.4. Xử lý lỗi phải không commit nhầm

Sai về ý nghĩa:

~~~java
receiver.receive()
    .flatMap(record ->
        paymentService.apply(record.value())
            .onErrorResume(error -> Mono.empty())
            .then(record.receiverOffset().commit()));
~~~

Nếu `apply` lỗi nhưng `onErrorResume` thay lỗi bằng completion, offset vẫn có thể được commit; record thất bại có nguy cơ bị bỏ qua vĩnh viễn.

Nếu policy muốn ghi vào dead-letter topic rồi mới commit, cần **bằng chứng publish DLT thành công** trước khi commit offset. Nếu policy muốn retry, giữ lỗi và kiểm soát cách consumer tạm dừng/retry/resume; tránh vòng retry vô hạn che lỗi dữ liệu độc hại.

### 10.5. Ordering, `flatMap` và consumer groups

`flatMap` có thể thực thi nhiều record đồng thời, khiến completion/commit không còn theo thứ tự phát ban đầu. Nếu hai event sửa cùng một order, race có thể làm trạng thái sai.

- `concatMap` đơn giản, tuần tự, nhưng có thể làm giảm throughput.
- Có thể serialize theo partition/key hoặc dùng `groupBy`/concurrency có kiểm soát nếu thực sự cần, nhưng phải hiểu ordering và rebalance.
- Consumer group và Kafka partitions quyết định record nào đi tới consumer instance nào.
- Một `eventId` riêng và idempotency ledger giúp consumer chịu được redelivery.
- Không coi việc “broker đã nhận” là “consumer đã xử lý” hoặc “offset đã durable commit”.

### 10.6. Idempotency khi Kafka redeliver

Một mô hình phổ biến:

~~~text
Given:
  Order X đang PENDING, đã commit.
  Event E chưa xuất hiện trong payment_ledger.
When:
  Publish PaymentCaptured(eventId=E, orderId=X) hai lần.
Then:
  Order X thành PAID.
  payment_ledger có đúng một tác động cho E.
  Consumer hoàn tất xử lý cả hai deliveries theo policy.
~~~

Unique key ở database cho `eventId` có thể giúp chống duplicate side effects, nhưng cần kết hợp transaction và xử lý constraint errors đúng cách. Nếu test chỉ chờ ledger count = 1 ngay sau delivery đầu, nó có thể pass trước khi delivery thứ hai được xử lý. Cần quan sát tín hiệu processing/offset hoặc công cụ đồng bộ đủ mạnh để biết kịch bản đã hoàn tất.

## 11. Tổ chức integration test Kafka consumer + R2DBC

### 11.1. Phân biệt hai test cấp độ

**Test A — Consumer logic/persistence boundary:**

- Gọi một handler reactive với event object hợp lệ.
- Dùng PostgreSQL R2DBC Testcontainers.
- Assert ledger/order state sau transaction, error handling, idempotency.
- Không nhất thiết khởi động Kafka.

**Test B — Broker/consumer integration:**

- Start Kafka Testcontainers + PostgreSQL Testcontainers.
- Cấu hình consumer thật với group ID, topic, deserializer phù hợp.
- Publish record thật, chờ consumer subscription/assignment.
- Assert state PostgreSQL cuối cùng và semantics retry/commit theo hợp đồng.
- Dọn đúng fixture, không reset topic/offset dùng chung tùy tiện.

Test A giúp định vị lỗi nghiệp vụ/R2DBC; Test B kiểm chứng broker-client wiring và message delivery. Cả hai có giá trị khác nhau.

### 11.2. Tạo fixture đã commit trước khi publish

Nếu JUnit tạo order trong một reactive transaction chưa complete rồi publish Kafka event, consumer ở connection khác có thể không nhìn thấy order.

Quy trình đúng:

~~~text
1. Subscription fixture INSERT order X.
2. Chờ transaction fixture COMMIT hoàn tất.
3. Chờ consumer đã subscribe/partition assigned nếu cần.
4. Publish event E cho order X, chờ producer acknowledgment.
5. Await order X trở thành PAID trong database.
6. Assert payment ledger theo eventId E.
7. Đảm bảo consumer hoàn tất mọi xử lý liên quan trước cleanup.
8. Dọn data theo orderId/eventId của test.
~~~

Producer acknowledgment **không thay thế** bước 5. Dùng polling có deadline và correlation ID, không dùng `Thread.sleep(5000)` với hy vọng consumer chạy xong.

### 11.3. Probe reactive với polling bounded

Ví dụ Awaitility có thể lặp phép quan sát từ một probe tạo publisher mới mỗi lần:

~~~java
await()
    .atMost(Duration.ofSeconds(20))
    .pollInterval(Duration.ofMillis(250))
    .untilAsserted(() -> {
        String status = orderProbe.statusOf(orderId)
                .block(Duration.ofSeconds(3));

        assertThat(status).isEqualTo("PAID");
    });
~~~

**Giới hạn:** `block()` ở đây là ví dụ tại **JUnit test thread**, dùng để nối Awaitility đồng bộ với một probe reactive, không phải code chạy trên Reactor Netty event loop hay consumer pipeline. Trong production reactive handler, không dùng `block()`. Có thể dùng một chiến lược kiểm tra thuần Reactor như `Flux.interval(...).flatMap(...).filter(...).next().timeout(...)` nếu muốn tránh blocking cả ở test infrastructure.

### 11.4. Topic, group và fixture ownership

Khi dùng một Kafka container cho nhiều test:

| Thành phần | Cách cô lập gợi ý | Lỗi cần tránh |
| --- | --- | --- |
| Business event | `eventId` và `orderId` riêng | Nhận nhầm event của test khác |
| Kafka key | Thường gắn entity ID | Thứ tự xử lý không phù hợp |
| Test probe consumer | Group riêng nếu cần đọc độc lập | Probe đẩy offset của listener application |
| Application listener | Group theo ứng dụng/contract đang thử | Thay group tùy tiện làm mất ý nghĩa test |
| Topic | Topic riêng hoặc correlation key đủ mạnh | Xóa topic dùng chung khi test khác đang chạy |
| Postgres ledger | Unique event ID, cleanup scoped | Query count toàn bảng làm pass giả |
| Container lifecycle | Theo class/JVM/context với readiness | Spring context giữ connection tới container đã dừng |

Không tạo ngẫu nhiên consumer group cho **application listener** nếu mục tiêu cần kiểm tra đúng group/rebalance behavior của ứng dụng. Tách group theo mục đích và contract, không theo thói quen.

## 12. Concurrency, scheduling và blocking event loop

### 12.1. `Mono` không biến code blocking thành non-blocking

Sai trong reactive handler:

~~~java
public Mono<Order> create(CreateOrderRequest request) {
    // JDBC call blocking đang chạy trước khi Mono được trả về.
    Order saved = jdbcRepository.save(request.toOrder());
    return Mono.just(saved);
}
~~~

Phương thức trên có thể block Reactor Netty event loop vì JDBC call thực thi đồng bộ trước khi tạo `Mono`.

Thậm chí nếu bọc:

~~~java
return Mono.fromCallable(() -> jdbcRepository.save(order));
~~~

thì blocking vẫn có thể xảy ra trên thread thực hiện subscription nếu không chuyển sang scheduler dành cho blocking work. Nếu buộc phải gọi legacy blocking API, có thể dùng `subscribeOn(Schedulers.boundedElastic())` có cân nhắc, nhưng **đó không thay JDBC bằng R2DBC** và không giải quyết mọi vấn đề tải.

### 12.2. Chủ động dùng R2DBC khi rủi ro là non-blocking DB I/O

Với `ReactiveCrudRepository` hoặc `DatabaseClient` + R2DBC driver, database work được biểu diễn qua Publisher. Nhưng phải xem tất cả thành phần trong chain: một JSON converter tùy chỉnh, encryption library, filesystem call hoặc remote SDK blocking cũng có thể gây nghẽn event loop.

### 12.3. Dùng BlockHound nếu dự án có chính sách

BlockHound (khi tương thích với JDK/framework) có thể phát hiện một số thao tác blocking trên những thread không được phép. Nó là công cụ bổ sung, không phải bảo đảm phát hiện mọi blocking operation. Khi bật trong test cần chú ý classloading, environment và false positives; không đưa trực tiếp vào tất cả CI jobs mà không đo hiệu quả.

### 12.4. Concurrency làm dữ liệu test đụng nhau

Khi consumer `flatMap` chạy nhiều event hoặc CI chạy nhiều class song song:

- Không sử dụng chung một `orderId` hoặc Redis key cho các scenario độc lập.
- Không xóa toàn bảng PostgreSQL trong `@AfterEach` khi consumer test khác đang xử lý.
- Không reset HTTP stub mappings nếu test khác đang gửi request.
- Không dùng `expectNext` với thứ tự cố định nếu contract chỉ bảo đảm tập hợp events, không bảo đảm ordering.
- Nếu nghiệp vụ yêu cầu ordering theo key, test rõ hai event cùng key và trạng thái cuối, không chỉ đếm số messages.

## 13. Context propagation và trace trong reactive chain

### 13.1. ThreadLocal không tự theo qua scheduler boundary

Trong reactive pipeline, execution có thể chuyển thread khi `publishOn`, `subscribeOn` hoặc I/O callback diễn ra. Một correlation ID chỉ được lưu trong `ThreadLocal` từ thread HTTP request không mặc nhiên hiện diện ở thread R2DBC hoặc Kafka handler sau đó.

Reactor cung cấp `Context` để gắn metadata theo subscription. Ví dụ:

~~~java
Mono<String> trace = Mono.deferContextual(context ->
        Mono.just(context.get("traceId")));

StepVerifier.create(
        trace.contextWrite(Context.of("traceId", "it-trace-123")))
    .expectNext("it-trace-123")
    .verifyComplete();
~~~

Cần import `reactor.util.context.Context`, `reactor.core.publisher.Mono` và `reactor.test.StepVerifier`.

Test tracing end-to-end có thể:

1. Gửi HTTP `X-Correlation-Id` duy nhất.
2. Kiểm tra log/trace context hoặc headers được truyền xuống WebClient.
3. Kiểm tra Kafka event headers nếu contract yêu cầu.
4. Query record/trace theo correlation ID, không theo log tổng toàn suite.

Không đưa credentials, token hoặc dữ liệu cá nhân nhạy cảm vào tracing/log chỉ để làm test dễ debug.

### 13.2. Context chỉ có tác dụng trong chain được compose

Nếu service tự gọi `subscribe()` tách biệt, metadata trong Reactor Context của subscriber ban đầu có thể không truyền như mong đợi. Đồng thời, MDC bridge là cơ chế riêng cần hỗ trợ của framework/instrumentation; không mặc định mọi logging library tự tích hợp Reactor Context.

## 14. Failure path: điều gì cần assert?

### 14.1. Reactive database error

Ví dụ insert vi phạm unique constraint:

- Publisher phải phát error phù hợp.
- Nếu nằm trong transaction, transaction phải rollback.
- Một truy vấn riêng sau khi xử lý xong không được thấy partial state ngoài hợp đồng.
- Test không tiếp tục sử dụng một transaction đã bị database đánh dấu aborted.

Không assert loại exception quá cụ thể ở tầng driver nếu ứng dụng cố ý map sang domain error; chọn điểm quan sát đúng abstraction.

### 14.2. HTTP provider trả lỗi

Ví dụ HTTP 503:

- `WebClient` map status đúng.
- Retry có số lần hữu hạn và chỉ khi retryable.
- Không tạo trùng payment nếu method không idempotent.
- Nếu cần fallback, response/body thể hiện contract fallback và logs đủ để debug.
- Stub ghi nhận số request chính xác theo scenario, không phải request bất kỳ của suite.

### 14.3. Consumer lỗi sau khi đọc message

Một consumer fail trước DB commit cần:

- Không xác nhận offset như đã xử lý thành công nếu policy yêu cầu redelivery.
- Có retry bounded hoặc dead-letter strategy rõ.
- Không tạo duplicate side effects khi record được gửi lại.
- Có metric/log/correlation đủ để tìm message và trạng thái DB.
- Test chờ business outcome cuối, không chỉ đợi producer acknowledgment.

### 14.4. Cancellation và timeout

Reactive cancellation không nhất thiết hoàn tác mọi side effect ngoài hệ thống. Ví dụ `Mono.timeout` có thể cancel subscription HTTP nhưng server bên ngoài **vẫn có thể đã xử lý yêu cầu**. Vì vậy retry sau timeout, nhất là với create/payment API, cần idempotency key, hợp đồng và test riêng.

Tương tự, client cancel R2DBC publisher không được coi là bảo đảm một transaction đã rollback nếu không xác minh transaction semantics của driver/operator.

## 15. Readiness và tài nguyên CI

### 15.1. “Container started” chưa đủ

Với PostgreSQL Testcontainers cần DB nhận R2DBC connection, migration hoàn tất và bảng sẵn sàng. Với Kafka cần broker metadata, topic, consumer assignment nếu test cần delivery. Với HTTP stub cần server đã lắng nghe và mappings được thiết lập.

Đừng sửa flakiness bằng sleep cứng. Dùng wait strategy của Testcontainers khi phù hợp và polling có timeout cho những điều kiện nghiệp vụ/consumer state.

### 15.2. Giới hạn thời gian ở nhiều tầng

| Tầng | Cơ chế nên cân nhắc | Mục tiêu |
| --- | --- | --- |
| Container startup | Testcontainers wait/startup timeout | Phát hiện hạ tầng chưa ready |
| Database operation | Driver/pool/query timeout theo config | Tránh truy vấn treo |
| WebClient transport | Connect/response timeout | Giới hạn I/O tới provider |
| Reactive pipeline | `timeout(...)` có chủ đích | Deadline ở level nghiệp vụ |
| StepVerifier | `verify(Duration)` | Không treo test JVM |
| Async consumer assertion | Bounded polling/Awaitility | Chờ trạng thái cuối |
| CI job | Job timeout + log artifacts | Tránh runner bị chiếm vô hạn |

Không nên đặt tất cả timeout cùng giá trị rồi hy vọng không xung đột. Deadline bên ngoài thường phải đủ bao phủ thời gian cho cleanup và diagnostics; lỗi timeout phải có thông tin giúp biết tầng nào đã hết hạn.

### 15.3. Container và Spring context cache

Spring TestContext có thể giữ `ApplicationContext` giữa các lớp, trong khi JUnit Testcontainers extension có thể stop static `@Container` sau mỗi lớp. Nếu R2DBC `ConnectionFactory` được cache nhưng PostgreSQL cũ đã dừng, lớp sau có thể gặp connection refused.

Chọn một trong các chiến lược:

- Container per-JVM sống ít nhất bằng context cần dùng nó.
- Container bean do Spring quản lý cùng context nếu phiên bản hỗ trợ.
- Container/context riêng có chủ đích với teardown đồng bộ.
- Không để dynamic property supplier trả endpoint mới trong khi context cũ vẫn giữ connection factory đã tạo từ giá trị trước.

### 15.4. Reactive resource cleanup

Ngoài Docker container, test có thể tạo:

- WebClient connection pools/Netty resources.
- Kafka receiver subscriptions/consumer threads.
- R2DBC connection pools.
- HTTP stub servers.
- Background schedulers hoặc event processors.

Các tài nguyên này cần lifecycle do Spring/test infrastructure quản lý; không tạo mỗi test một unmanaged consumer `.subscribe()` không có `Disposable`/shutdown. Nếu test không đóng Kafka consumer, suite có thể treo dù assertions đã xong.

### 15.5. Không dựa vào thứ tự hoặc môi trường “sạch ngẫu nhiên”

- Sinh `clientOrderId` và `eventId` riêng theo scenario.
- Dùng fixture setup rõ ràng, commit trước khi actor khác cần đọc.
- Query/cleanup đúng ID.
- Dùng stub mappings có ownership riêng hoặc server riêng.
- Không trông chờ test A chạy trước test B.
- Tính tới Maven/Gradle worker JVM forks và CI jobs riêng.

## 16. Những phản mẫu thường gặp

| Phản mẫu | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| Chỉ `assertNotNull(service.method())` | Publisher có thể chưa thực thi | Subscribe bằng StepVerifier và assert side effect thực |
| `subscribe()` trong service để ghi DB/message | Tách lỗi, mất thứ tự/transaction/context | Compose bằng `flatMap`/`then`, subscribe tại lifecycle boundary |
| Dùng `block()` trong WebFlux handler/event loop | Nghẽn thread, giảm throughput hoặc lỗi runtime | Giữ chain reactive, cách ly legacy blocking đúng scheduler khi bất khả kháng |
| Dùng JDBC URL cho `spring.r2dbc.url` | Driver không kết nối đúng | Tạo R2DBC URL từ host/mapped port |
| Tưởng `@Transactional` trên JUnit test rollback R2DBC toàn chain | State bị lưu lại ngoài dự tính | Reactive transaction operator và cleanup theo ID |
| Test rollback trên DB nhưng tự tin Kafka cũng atomic | Hai hệ thống không chung atomic commit | Outbox/idempotency/recovery test |
| WebClient mock fluent internals | Bỏ sót HTTP media type/header/codec | Dùng HTTP stub qua socket và recorded requests |
| `retryWhen` cho mọi 4xx và POST | Tạo duplicate side effects | Retry có filter, cap và idempotency |
| Chỉ đợi producer ACK | Consumer có thể chưa xử lý | Poll business state/processing signals |
| ACK offset trước DB commit | Mất message khi DB lỗi | Commit offset sau transaction thành công |
| `onErrorResume(... -> Mono.empty())` rồi ACK | Che lỗi nghiệp vụ, mất record | Policy retry/DLT và commit có điều kiện |
| `flatMap` không kiểm soát order/concurrency | Race, commit/ordering sai | Concurrency/key partition strategy rõ |
| Virtual time để chứng minh database/network hoạt động | Không test I/O thật | Dùng Testcontainers/HTTP stub thực |
| Truy vấn toàn bảng để assert | Pass giả do dữ liệu test khác | Filter theo ID riêng |
| `Thread.sleep` để chờ consumer | Flaky hoặc chậm | Await có deadline trên state cuối |
| Không đóng reactive consumer/subscriptions | CI test JVM treo, rò tài nguyên | Lifecycle-managed Disposable/receiver, teardown |
| Dùng MockMvc làm mặc định cho WebFlux | Kiểm tra sai web stack | Dùng WebTestClient với phạm vi phù hợp |

## 17. Quy trình thiết kế một bài integration test reactive

Áp dụng theo từng bước:

1. **Xác định hợp đồng:** ví dụ “`PaymentCaptured(E,X)` làm order X thành PAID đúng một lần”.
2. **Vẽ ranh giới cần bảo vệ:** broker → consumer → R2DBC DB; HTTP provider không liên quan thì không khởi động.
3. **Chọn dữ liệu:** order X phải tồn tại và đã commit; event E chưa xử lý.
4. **Cấp dependency thật:** Kafka + PostgreSQL Testcontainers, driver/cấu hình tương thích.
5. **Sẵn sàng hạ tầng:** PostgreSQL migration, Kafka topic, consumer assigned.
6. **Kích hoạt sự kiện:** publish E và chờ producer acknowledgment như một bước, không xem đó là kết quả cuối.
7. **Quan sát:** poll R2DBC query theo X/E đến PAID và ledger count = 1 trong deadline.
8. **Kiểm tra failure path:** DB lỗi thì không commit offset sai; thử duplicate E để xác minh idempotency.
9. **Cleanup:** kết thúc processing rồi xóa fixture thuộc X/E, giữ data dùng chung bất biến.
10. **Chạy CI:** test nhiều lần, có thể bật parallel với isolation phù hợp; lưu broker/DB logs khi fail.

### 17.1. Mẫu Given–When–Then cho WebClient

~~~text
Given:
  HTTP stub server chạy trên random port.
  Enqueue JSON response 200 đúng schema.
  Service được cấu hình base URL của stub.
When:
  Subscribe service.fetchAvailability("BOOK-001").
Then:
  Publisher phát Availability(IN_STOCK) rồi complete.
  Stub nhận đúng một GET /api/stock?sku=BOOK-001.
  Header/Accept/auth phù hợp.
Finally:
  Shutdown stub server và dispose client resource nếu do test sở hữu.
~~~

### 17.2. Mẫu Given–When–Then cho R2DBC

~~~text
Given:
  PostgreSQL Testcontainer ready; migrations hoàn thành.
  clientOrderId riêng của test, DB chưa có record này.
When:
  Subscribe service.createOrder(command).
Then:
  Publisher hoàn tất với order ID đúng.
  Query connection mới thấy 1 order và 1 outbox event.
  Với failure case, không có partial commit.
Finally:
  Cleanup đúng record của test; không truncate shared tables.
~~~

## 18. Thực hành kết hợp nhiều tầng mà không test trùng

Một tính năng đặt hàng có thể được chia thành các phép kiểm tra:

| Test | Điểm bắt đầu | Thành phần thật | Assertion chính |
| --- | --- | --- | --- |
| `OrderRepositoryR2dbcIT` | Repository/DatabaseClient | PostgreSQL R2DBC | Mapping, constraints, query |
| `OrderServiceTransactionIT` | Reactive service | R2DBC + transaction manager | Order/outbox atomicity |
| `OrderWebFluxApiIT` | HTTP socket | WebFlux + R2DBC | 201, JSON, DB state |
| `ShippingWebClientIT` | WebClient/service | HTTP stub socket | Path/header/body, error mapping |
| `PaymentHandlerR2dbcIT` | Handler(event object) | R2DBC | Idempotent DB effects |
| `PaymentConsumerKafkaIT` | Kafka broker record | Kafka consumer + R2DBC | State sau delivery và offset policy |
| `OrderingEndToEndIT` | HTTP request | Những seam cần thiết | Kết quả cuối theo correlation ID |

Không cần biến mọi test thành end-to-end xuyên Kafka, PostgreSQL, Redis và HTTP provider. Test theo seam giúp phản hồi nhanh, ranh giới đúng và lỗi có thể định vị.

### 18.1. Test API kết thúc trước Kafka thì sao?

Nếu API chỉ cam kết “đã ghi outbox” và trả `202 Accepted`, HTTP assertion nên kiểm tra acceptance và outbox persistence, **không** đòi Kafka consumer xử lý hoàn tất ngay trong cùng response trừ khi hợp đồng thật sự quy định. Một test messaging riêng kiểm chứng eventual effect sau khi event được publish.

### 18.2. Không nhầm backpressure với message broker semantics

Reactive Streams backpressure kiểm soát demand trong publisher/subscriber chain. Kafka còn có partitions, consumer offsets, polls, buffers và commit semantics. Một test `thenRequest(1)` trên `Flux` chưa đủ chứng minh consumer xử lý record không mất/trùng dưới rebalance hoặc tải cao; cần integration test tương ứng.

## 19. Bài tập thực hành

### Bài tập 1 — Publisher chưa được subscribe

Một test gọi:

~~~java
Mono<Order> operation = service.createOrder(command);
assertThat(operation).isNotNull();
~~~

**Câu hỏi:** vì sao test này có thể pass dù PostgreSQL không có order mới? Viết lại điểm quan sát.

**Gợi ý:** chỉ tạo pipeline chưa đảm bảo nguồn được chạy; dùng `StepVerifier` để subscribe và assert completion, sau đó query database theo ID riêng.

### Bài tập 2 — Nhầm JDBC URL với R2DBC

Cấu hình:

~~~java
registry.add("spring.r2dbc.url", postgres::getJdbcUrl);
~~~

**Câu hỏi:** sai ở đâu? Hãy sửa URL.

**Gợi ý:** `getJdbcUrl()` trả `jdbc:postgresql://...`. R2DBC cần `r2dbc:postgresql://host:mappedPort/database`, đồng thời username/password đúng.

### Bài tập 3 — Transaction bị tách vì subscribe

Service:

~~~java
Mono<Order> create(Command command) {
    outbox.save(event).subscribe();
    return orders.save(order).as(tx::transactional);
}
~~~

**Câu hỏi:** khi outbox save lỗi, liệu order có rollback theo không? Hãy sửa.

**Gợi ý:** không có đảm bảo; hai subscriptions độc lập. Compose `orders.save(...).flatMap(saved -> outbox.save(...).thenReturn(saved)).as(tx::transactional)`.

### Bài tập 4 — Consumer commit sai thời điểm

Consumer:

~~~java
receiver.receive()
    .flatMap(record ->
        record.receiverOffset().commit()
            .then(paymentService.apply(record.value())));
~~~

**Câu hỏi:** tình huống mất message nào có thể xảy ra?

**Gợi ý:** offset có thể được commit trước khi DB update hoàn tất; DB fail thì record đã được xem là xử lý. Đổi thành xử lý và commit nghiệp vụ trước rồi mới commit offset, thêm retry/DLT.

### Bài tập 5 — WebClient retry có thể tạo trùng

Service gọi `POST /payments` qua WebClient và dùng `retryWhen` cho mọi timeout. Stub ghi nhận hai POST giống nhau sau một lần thử.

**Câu hỏi:** đây có luôn là bug client không? Cần bảo vệ thế nào?

**Gợi ý:** retry resubscribe và gửi lại request; nếu thao tác không idempotent thì có nguy cơ tạo hai payment. Dùng idempotency key, retry policy và kiểm tra side effect phía provider.

### Bài tập 6 — Test sử dụng `@Transactional` trên JUnit method

Một test `@DataR2dbcTest` thêm `@Transactional` và giả định các câu SQL R2DBC do reactive service chạy sẽ rollback tự động sau method.

**Câu hỏi:** giả định đó đáng tin không?

**Gợi ý:** không mặc định. Test-managed transaction trong Spring TestContext thường dựa vào thread-bound `PlatformTransactionManager`; reactive transaction dựa vào Reactor Context. Dùng `ReactiveTransactionManager`/`TransactionalOperator` cho service transaction và cleanup theo ID.

### Bài tập 7 — StepVerifier với source vô hạn

Test subscribe vào `KafkaReceiver.receive()` và gọi `verifyComplete()` mà không có termination condition.

**Câu hỏi:** vì sao CI treo? Nên quan sát điều gì?

**Gợi ý:** consumer stream có thể không bao giờ hoàn tất. Điều chỉnh lifecycle và test boundary, dùng bounded business-state assertion hoặc termination/cancellation có chủ đích, không chờ broker stream complete.

### Bài tập 8 — Race khi test chạy song song

Hai test Kafka dùng cùng `eventId="PAY-001"`, cùng query `SELECT COUNT(*) FROM payment_ledger` và cùng cleanup `DELETE FROM payment_ledger` toàn bảng.

**Câu hỏi:** test nào có thể fail/pass giả và sửa thế nào?

**Gợi ý:** cả hai có thể ảnh hưởng lẫn nhau. Sinh event ID riêng, query/cleanup theo ownership, không xóa toàn bảng khi các lớp chạy song song.

### Bài tập 9 — HTTP test xanh nhưng sản phẩm vẫn sai

`@WebFluxTest` mock `OrderService` và nhận `201` đúng JSON. Production bị lỗi mapping R2DBC khiến order không lưu.

**Câu hỏi:** test hiện tại bảo vệ điều gì và thiếu test nào?

**Gợi ý:** test bảo vệ WebFlux routing/validation/JSON theo cấu hình slice, không bảo vệ R2DBC persistence. Thêm service/database IT với PostgreSQL Testcontainers hoặc HTTP→R2DBC full integration test.

## 20. Checklist review integration test reactive

- [ ] Đã nêu rõ boundary cần kiểm tra: R2DBC, WebClient, message consumer hoặc full WebFlux flow.
- [ ] Test subscribe thật vào reactive publisher, không chỉ assert object `Mono` tồn tại.
- [ ] `StepVerifier` kiểm tra cả giá trị, error và completion khi phù hợp.
- [ ] Test có timeout hữu hạn; không dựa vào sleep cố định.
- [ ] Không dùng `block()` trong code chạy trên event loop/WebFlux handler/consumer path.
- [ ] Nếu dùng legacy blocking API, đã xác định scheduler và giới hạn tài nguyên.
- [ ] PostgreSQL Testcontainers dùng R2DBC URL/driver đúng, không nhầm JDBC URL.
- [ ] Migration/schema đã ready trước query và không bị test-generated schema che lỗi sản phẩm.
- [ ] Transaction reactive dùng `ReactiveTransactionManager`/`TransactionalOperator` hoặc proxy semantics đúng.
- [ ] Không có subscription tách biệt làm thoát khỏi transaction/correlation/error handling.
- [ ] Không coi test-managed `@Transactional` truyền thống là rollback tự động cho toàn R2DBC chain.
- [ ] Assertion database được thực hiện sau transaction hoàn tất, qua điểm quan sát phù hợp.
- [ ] Fixture có orderId/eventId riêng, cleanup theo ownership.
- [ ] WebClient dùng HTTP stub thực khi cần kiểm tra header/path/codec/status.
- [ ] Retry policy được lọc theo lỗi có thể thử lại, có cap/backoff và idempotency.
- [ ] HTTP timeout và test timeout được đặt ở đúng tầng.
- [ ] Consumer đã được subscribe/assigned khi test phụ thuộc vào việc nhận record.
- [ ] Kafka offset được commit/ack theo policy **sau** xử lý nghiệp vụ thành công.
- [ ] Test redelivery/idempotency không pass sớm trước khi bản sao thứ hai xử lý.
- [ ] Parallelism/ordering/backpressure được xác định rõ theo contract.
- [ ] Có lifecycle để stop receiver/subscriptions, HTTP stubs, pools và containers.
- [ ] Spring context cache không giữ R2DBC `ConnectionFactory` tới container đã stop.
- [ ] CI lưu logs và thông tin correlation để phân biệt startup, subscription, transaction, HTTP và message errors.
- [ ] Dùng `WebTestClient` đúng scope: slice, application context hay HTTP server thật.
- [ ] Không tuyên bố test HTTP slice đã chứng minh persistence hoặc messaging nếu các seam đó chưa chạy.

## 21. Tổng kết

**Integration test reactive cần xác minh cả ba điều: publisher được thực thi, side effect thật đã hoàn tất và trạng thái cuối có thể quan sát được qua ranh giới phù hợp.** `Mono` hoặc `Flux` không tự bảo đảm SQL, HTTP request hay message processing đã diễn ra chỉ vì phương thức Java trả về một publisher.

Với **R2DBC**, dùng PostgreSQL Testcontainers, connection URL reactive, `StepVerifier` và transaction context đúng để kiểm tra query, mapping, atomicity và rollback. Với **WebClient**, dùng HTTP stub chạy qua socket và kiểm tra path, headers, codec, timeout, retry cùng idempotency. Với **message consumer**, đợi fixture commit, consumer ready, xử lý nghiệp vụ thành công rồi mới xác nhận offset theo policy; kiểm tra state theo event ID chứ không chỉ theo producer acknowledgment.

Tổ chức test theo ranh giới thật cần bảo vệ, cô lập fixture, kiểm soát subscription và lifecycle của tài nguyên, sử dụng timeout/polling có giới hạn và thu diagnostics trên CI. Đó là cách xây dựng bộ kiểm thử tích hợp WebFlux/reactive vừa có hiệu quả thực thi vừa đáng tin cậy.
