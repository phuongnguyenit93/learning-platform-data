# Ranh giới tích hợp trong pipeline reactive

> **Chương:** WebFlux và reactive  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài. Bài dùng Java, JUnit Jupiter, Spring TestContext, Testcontainers, fixture, transaction và dữ liệu cô lập để tạo bộ test đáng tin cậy trong CI.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Vẽ được các **ranh giới tích hợp** trong một luồng WebFlux: HTTP request, controller, Reactor publisher, service, R2DBC/database, WebClient và broker/consumer.
2. Giải thích sự khác nhau giữa **tạo publisher**, **subscribe**, **phát dữ liệu**, **hoàn tất**, **phát lỗi** và **hủy subscription**; không đồng nhất việc gọi method với side effect đã xảy ra.
3. Chọn đúng dụng cụ: `StepVerifier` cho tín hiệu của publisher, `WebTestClient` cho ranh giới HTTP, và probe database/broker để chứng minh side effect đã commit hoặc được xử lý.
4. Sử dụng Spring TestContext cùng PostgreSQL Testcontainers/R2DBC, fixture có khóa riêng và giao dịch reactive để kiểm thử luồng API → service → database.
5. Nhận biết rủi ro khi dùng `block()`, `subscribe()`, `onErrorResume`, `retryWhen`, `flatMap` hoặc giao dịch kiểu imperative trong pipeline reactive.
6. Thiết kế các phép thử về timeout, cancellation, backpressure, event messaging và idempotency có điều kiện hoàn tất rõ ràng trên CI.

## 2. Vì sao WebFlux cần một cách nhìn ranh giới khác?

Trong mã imperative, khi gọi `repository.save(order)`, người đọc thường kỳ vọng method chạy trong lúc lời gọi đang thực thi. Ở reactive, một service có thể trả:

~~~java
Mono<OrderReceipt> pending = orderService.create(request);
~~~

Lời gọi trên **có thể chỉ tạo một mô tả công việc**. Với publisher lạnh (*cold publisher*) điển hình của Reactor/R2DBC/WebClient, thao tác I/O thực tế bắt đầu khi có subscriber. `Mono` đại diện cho tối đa một giá trị hoặc tín hiệu hoàn tất/lỗi; `Flux` đại diện cho nhiều giá trị, hoàn tất hoặc lỗi. Vì vậy, test chỉ gọi `orderService.create(...)` mà không subscribe có thể PASS dù không hề insert đơn.

~~~mermaid
flowchart LR
    H[HTTP client] --> WC[WebFlux controller]
    WC --> P["Mono / Flux pipeline"]
    P --> S[Reactive service]
    S --> RD[R2DBC repository / DatabaseClient]
    RD --> DB[(PostgreSQL)]
    S --> W[WebClient]
    W --> X[HTTP dependency / stub]
    S --> OB[(Transactional outbox)]
    OB --> MB[(Broker)]
    MB --> C[Reactive consumer]
    C --> D[(Downstream state)]
~~~

Khi đọc sơ đồ, cần nêu rõ **đâu là dependency thật, đâu là stub**, thao tác nào nằm trong cùng transaction, và tín hiệu nào đã đủ để một test khẳng định thành công.

### 2.1. Một lời gọi có thể có nhiều mốc quan sát

| Mốc trong pipeline | Điều đã biết | Điều **chưa** thể kết luận |
|---|---|---|
| Service trả `Mono` | Publisher đã được xây dựng | Chưa chắc DB/HTTP đã được gọi |
| Subscriber bắt đầu | Pipeline được yêu cầu thực thi | Chưa chắc mọi side effect đã thành công |
| `onNext` phát `OrderReceipt` | Có dữ liệu được phát cho subscriber | Với một số thiết kế, transaction có thể vẫn đang hoàn tất |
| `onComplete` từ publisher đã bọc transaction | Luồng được báo hoàn tất thành công | Chưa chứng minh downstream Kafka consumer đã xử lý |
| `onError` | Pipeline báo lỗi | Side effect đã commit ở dependency ngoài transaction vẫn có thể còn |
| `cancel` | Subscriber ngừng yêu cầu/từ bỏ kết quả | Không tự chứng minh tất cả side effect đã được hoàn tác |
| HTTP `201` | WebFlux đã phát phản hồi theo handler/error mapping | Không chứng minh hệ thống khác nhận event nếu bất đồng bộ |

**Quy tắc:** chọn điểm kiểm tra theo **hợp đồng của hệ thống**, không chỉ theo loại tín hiệu Reactor.

### 2.2. Ranh giới tích hợp không đồng nghĩa ranh giới của một Java class

Một integration test có thể kiểm tra:

- WebFlux HTTP codecs, validation, route, handler và exception mapping.
- Service reactive + PostgreSQL qua R2DBC, bao gồm constraint, transaction và query thật.
- WebClient + HTTP provider stub ở ranh giới mạng.
- Publisher → Kafka → consumer → database downstream, nếu broker thực sự được khởi động.

Ngược lại, một `StepVerifier` chạy `Flux.just(1, 2, 3)` không phải integration test, dù sử dụng Reactor. Mức kiểm thử do **những thành phần thật tương tác** quyết định, không phải do API reactive xuất hiện trong test.

## 3. Nền tảng về tín hiệu và subscription

### 3.1. Publisher lạnh và side effect bị thực thi lại

~~~java
Mono<Long> count = databaseClient.sql(
        "select count(*) as n from orders")
    .map((row, meta) -> row.get("n", Long.class))
    .one();

// Chỉ xây publisher; chưa có câu lệnh SQL nếu publisher còn cold.

StepVerifier.create(count)
    .expectNextCount(1)
    .verifyComplete(); // Một subscription, SQL được thực thi.
~~~

Nếu test subscribe lần hai vào cùng cold publisher, SQL có thể chạy lần nữa. Với hành động ghi dữ liệu, **hai subscriptions có thể gây hai side effect**, trừ khi hệ thống bảo vệ bằng idempotency hoặc publisher đã được thiết kế/cache theo chủ đích.

~~~java
Mono<OrderReceipt> command = orderService.create(request);

// Hai subscribers có thể tạo hai lần thực thi business operation.
StepVerifier.create(command).expectNextCount(1).verifyComplete();
StepVerifier.create(command).expectNextCount(1).verifyComplete();
~~~

Đoạn trên là **cảnh báo**, không phải test được khuyến nghị. Hành vi cụ thể phụ thuộc publisher đã dùng `defer`, `cache`, hot source hay chia sẻ subscription như thế nào. Không tự thêm `cache()` vào một command publisher để “sửa trùng lặp”: cache có vòng đời, error caching và chia sẻ state riêng, không thay cho idempotency ở database/API.

### 3.2. Thứ tự và concurrency của operator

| Operator | Ý nghĩa nổi bật trong integration pipeline | Rủi ro cần kiểm tra |
|---|---|---|
| `map` | Biến đổi giá trị đồng bộ | Không tự subscribe hay chờ I/O mới |
| `flatMap` | Kết nối publisher bất đồng bộ, có thể cho nhiều nhánh chạy đồng thời | Thứ tự phát có thể khác thứ tự đầu vào |
| `concatMap` | Xử lý tuần tự từng publisher con | Ít song song hơn; thường dễ giữ thứ tự khi đó là hợp đồng |
| `then` | Chờ upstream hoàn tất, bỏ giá trị và chuyển sang bước tiếp | Nếu upstream lỗi, downstream thường không chạy |
| `Mono.when` | Đợi nhiều publisher hoàn tất, có thể subscribe song song | Không bảo đảm thứ tự ghi parent/child theo FK |
| `onErrorResume` | Biến tín hiệu lỗi thành publisher thay thế | Có thể làm transaction commit nếu lỗi được xử lý ở sai vị trí |
| `retryWhen` | Subscribe lại theo policy khi lỗi | Có thể lặp lại HTTP POST/DB write có side effect |
| `timeout` | Phát lỗi khi chờ quá lâu | Không bảo đảm tác vụ ngoại vi đã thực thi bị đảo ngược |
| `publishOn` / `subscribeOn` | Điều phối luồng thực thi trên scheduler | Không tự chuyển giao transaction thread-local kiểu imperative |

Với dữ liệu có quan hệ, **không** dùng `Mono.when(insertCustomer, insertOrder)` nếu order có khóa ngoại tới customer và cần customer tồn tại trước. Hãy nối trình tự:

~~~java
Mono<Void> setup = insertCustomer(customerId)
    .then(insertOrder(orderId, customerId))
    .then(insertOrderItem(itemId, orderId))
    .then();
~~~

Các hàm insert ở đây là **helper minh họa** trả `Mono<?>`; ví dụ nhấn mạnh rằng `then` thể hiện phụ thuộc trước–sau, còn `Mono.when` dùng khi các công việc độc lập có thể chạy đồng thời.

### 3.3. Backpressure và cancellation

Với `Flux`, subscriber có thể yêu cầu số phần tử theo nhu cầu (*backpressure*) và có thể cancel. Điều này quan trọng cho streaming API hoặc message consumer: một test chỉ kiểm tra ba phần tử đầu bằng `take(3)` có thể **hủy subscription trước khi publisher hoàn tất**.

Không kết luận “đã đọc hết stream”, “consumer xử lý tất cả message” hoặc “transaction đã commit” khi test chủ động dừng sớm. Với luồng hữu hạn, hãy xác định điều kiện `onComplete`; với stream vô hạn, hãy mô tả rõ cửa sổ quan sát, số phần tử và cách xử lý cancellation.

## 4. Phân định những ranh giới cần kiểm chứng

| Ranh giới | Đường thực thi | Dụng cụ | Oracle cần có |
|---|---|---|---|
| Pipeline thuần | Reactor operators, không I/O | `StepVerifier` | `onNext`, `onComplete`, `onError`, request/cancel |
| Service → PostgreSQL | Reactive service, R2DBC | `StepVerifier` + SQL probe | Rows đã commit, rollback, constraint |
| HTTP → WebFlux → service | Route, JSON codec, validation, service | `WebTestClient` | HTTP status/body/header và side effect |
| WebClient → provider | HTTP client và dependency bên ngoài | HTTP stub/server thật | Request, header, timeout, response mapping |
| API → DB → outbox | WebFlux, transaction reactive, R2DBC | HTTP test + SQL probe | Order/outbox cùng commit hoặc cùng rollback |
| Broker → consumer → DB | Kafka/RabbitMQ và handler | Testcontainers broker + DB probe | Event ID, offset/correlation và hiệu ứng cuối |
| Đa dịch vụ | HTTP/broker qua nhiều process | Integration/E2E riêng | Trạng thái xuyên dịch vụ theo hợp đồng |

Một test không nhất thiết chạy mọi dependency cùng lúc. Hãy chọn **ranh giới nhỏ nhất nhưng chứa đủ tương tác thật** để phát hiện lỗi mục tiêu, rồi ghi rõ phần nào đang được stub hoặc vô hiệu hóa có chủ đích.

## 5. Ví dụ xuyên suốt: tạo đơn hàng reactive

### 5.1. Hợp đồng minh họa

Giả sử một ứng dụng Spring Boot WebFlux xử lý:

1. Client gửi `POST /orders` với `requestKey`, `sku` và `quantity`.
2. Handler gọi service reactive; service dùng R2DBC PostgreSQL để giảm tồn kho **chỉ khi còn đủ**, tạo order và ghi `OrderCreated` vào outbox trong cùng **reactive transaction**.
3. Nếu thành công, API trả `201` với `orderId` và `status = PENDING_PAYMENT`.
4. Nếu thiếu hàng, API trả `409` với mã `INSUFFICIENT_STOCK`; database không có order/outbox mới.
5. Một worker có thể publish outbox lên Kafka sau commit, nhưng **không nằm trong phạm vi bài test API–DB**; profile test chỉ tắt worker khi ứng dụng hỗ trợ property tương ứng thật.

Schema PostgreSQL do migration của ứng dụng tạo:

~~~sql
create table inventory (
    sku varchar(100) primary key,
    available integer not null check (available >= 0)
);

create table orders (
    id uuid primary key,
    request_key varchar(120) not null unique,
    sku varchar(100) not null references inventory(sku),
    quantity integer not null check (quantity > 0),
    status varchar(40) not null
);

create table outbox_events (
    id uuid primary key,
    order_id uuid not null references orders(id),
    event_type varchar(80) not null,
    event_key varchar(120) not null unique
);
~~~

Đây là **schema và hợp đồng giả định cho bài học**, không phải mô tả code thực tế đang tồn tại trong repository. Các migration, controller, service và cấu hình cần được triển khai tương ứng trước khi chạy các đoạn test.

### 5.2. Ranh giới commit và publish

~~~mermaid
sequenceDiagram
    participant H as HTTP client
    participant C as WebFlux controller
    participant S as OrderService
    participant T as Reactive transaction
    participant DB as PostgreSQL
    participant K as Kafka publisher
    H->>C: POST /orders
    C->>S: create(...) -> Mono
    Note over C,S: Controller/WebFlux subscribe pipeline
    S->>T: Mở reactive transaction khi subscribe
    T->>DB: UPDATE inventory có điều kiện
    T->>DB: INSERT orders
    T->>DB: INSERT outbox
    T->>DB: COMMIT
    T-->>C: OrderReceipt / completion
    C-->>H: HTTP 201
    DB-->>K: Outbox có thể được đọc sau commit
    Note over K: Không có bảo đảm broker đã nhận từ HTTP 201
~~~

Tùy kiến trúc, tín hiệu `onNext` có thể xuất hiện trước khi transaction wrapper hoàn tất commit; điều cần chắc chắn ở oracle là **publisher do service/controller trả về đã hoàn tất thành công** và query độc lập đọc thấy dữ liệu đã commit. Không chỉ thấy một object `OrderReceipt` trong bộ nhớ rồi kết luận database đã hoàn tất transaction.

## 6. Viết transaction reactive đúng ranh giới

### 6.1. Không trộn transaction imperative với R2DBC một cách vô thức

Với Spring R2DBC, transaction được điều phối bởi `ReactiveTransactionManager` và trạng thái transaction được truyền qua **Reactor Context**, không phải chỉ dựa vào `ThreadLocal` theo kiểu JDBC imperative. Vì vậy:

- `DataSourceTransactionManager` dành cho JDBC không tự quản lý transaction trên `ConnectionFactory` R2DBC.
- `TransactionTemplate` là API imperative; với pipeline reactive, thường dùng `TransactionalOperator` hoặc `@Transactional` hoạt động với reactive transaction manager.
- Gọi `block()` ở giữa pipeline trên event-loop có thể gây lỗi và làm mất lợi ích non-blocking.
- Tự gọi `subscribe()` bên trong service có thể tạo một subscription tách rời, ngoài pipeline/transaction đang được điều phối.

### 6.2. Cấu hình `TransactionalOperator`

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.transaction.ReactiveTransactionManager;
import org.springframework.transaction.reactive.TransactionalOperator;

@Configuration
class ReactiveTransactionConfig {

    @Bean
    TransactionalOperator orderTransaction(
            ReactiveTransactionManager transactionManager) {
        return TransactionalOperator.create(transactionManager);
    }
}
~~~

Ví dụ giả định Spring Boot đã cung cấp `R2dbcTransactionManager`/`ReactiveTransactionManager` thích hợp cho `ConnectionFactory` của ứng dụng. Nếu có nhiều connection factory/transaction manager, cần chọn đúng bean theo phạm vi.

### 6.3. Service dùng các thao tác nối tiếp trong cùng transaction

~~~java
import java.util.UUID;
import org.springframework.r2dbc.core.DatabaseClient;
import org.springframework.stereotype.Service;
import org.springframework.transaction.reactive.TransactionalOperator;
import reactor.core.publisher.Mono;

@Service
public class ReactiveOrderService {
    private final DatabaseClient db;
    private final TransactionalOperator tx;

    public ReactiveOrderService(
            DatabaseClient db, TransactionalOperator tx) {
        this.db = db;
        this.tx = tx;
    }

    public Mono<OrderReceipt> create(
            String requestKey, String sku, int quantity) {
        // defer: mỗi subscription tự tạo ID và chuỗi thao tác.
        return Mono.defer(() -> {
            UUID orderId = UUID.randomUUID();
            UUID eventId = UUID.randomUUID();

            return db.sql(
                    "update inventory " +
                    "set available = available - :quantity " +
                    "where sku = :sku and available >= :quantity")
                .bind("quantity", quantity)
                .bind("sku", sku)
                .fetch().rowsUpdated()
                .flatMap(changed -> {
                    if (changed.longValue() != 1L) {
                        return Mono.error(
                            new InsufficientStockException(sku));
                    }

                    return db.sql(
                            "insert into orders(" +
                            "id, request_key, sku, quantity, status) " +
                            "values (:id, :key, :sku, :qty, :status)")
                        .bind("id", orderId)
                        .bind("key", requestKey)
                        .bind("sku", sku)
                        .bind("qty", quantity)
                        .bind("status", "PENDING_PAYMENT")
                        .fetch().rowsUpdated()
                        .then(db.sql(
                                "insert into outbox_events(" +
                                "id, order_id, event_type, event_key) " +
                                "values (:id, :orderId, :type, :eventKey)")
                            .bind("id", eventId)
                            .bind("orderId", orderId)
                            .bind("type", "OrderCreated")
                            .bind("eventKey", requestKey)
                            .fetch().rowsUpdated())
                        .thenReturn(new OrderReceipt(
                            orderId, "PENDING_PAYMENT"));
                });
        }).as(tx::transactional);
    }
}

record OrderReceipt(UUID orderId, String status) {}

final class InsufficientStockException extends RuntimeException {
    InsufficientStockException(String sku) {
        super("INSUFFICIENT_STOCK: " + sku);
    }
}
~~~

**Ý nghĩa thiết kế:** `UPDATE`, `INSERT orders` và `INSERT outbox` được ghép bằng `flatMap`/`then` rồi bọc **cả publisher** bằng `TransactionalOperator`. Nếu một insert gặp lỗi constraint, transaction rollback cả thao tác giảm tồn. Nếu stock không đủ, `Mono.error` làm transaction kết thúc theo đường lỗi, không tạo order/outbox.

**Điều kiện của snippet:** ví dụ giả định quantity được validate dương ở HTTP/API boundary; nếu quantity âm, điều kiện `available >= quantity` có thể cho cập nhật sai. Trong hệ thống thật phải kiểm tra input trước khi ghi và bảo đảm ràng buộc nghiệp vụ đầy đủ. Unique `request_key` bảo vệ duplicate insert ở DB nhưng service vẫn cần chính sách idempotency rõ cho request gửi lại.

**Giới hạn:** ví dụ không bao gồm auth, request validation, structured error response, retry policy, consumer hay migration. Đó là các thành phần ứng dụng cần triển khai riêng. Cách dùng `rowsUpdated()` và `longValue()` giúp đọc số row update ngay trong reactive pipeline; provider/phiên bản khác nhau có thể biểu diễn kiểu số nguyên cụ thể khác nhau.

### 6.4. Controller WebFlux và error mapping

~~~java
import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import reactor.core.publisher.Mono;

record CreateOrderRequest(
        String requestKey, String sku, int quantity) {}

@RestController
@RequestMapping("/orders")
class ReactiveOrderController {
    private final ReactiveOrderService orders;

    ReactiveOrderController(ReactiveOrderService orders) {
        this.orders = orders;
    }

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    Mono<OrderReceipt> create(@RequestBody Mono<CreateOrderRequest> body) {
        return body.flatMap(req -> orders.create(
            req.requestKey(), req.sku(), req.quantity()));
    }
}

@RestControllerAdvice
class ReactiveOrderErrors {
    @ExceptionHandler(InsufficientStockException.class)
    @ResponseStatus(HttpStatus.CONFLICT)
    Map<String, String> insufficient(InsufficientStockException error) {
        return Map.of("code", "INSUFFICIENT_STOCK");
    }
}
~~~

WebFlux sẽ subscribe publisher trả về từ controller theo HTTP processing lifecycle; controller không cần tự `subscribe()`. Một exception được truyền qua pipeline được xử lý ở error mapping theo cấu hình WebFlux. Không gọi `block()` trong controller để ép service reactive thành imperative.

## 7. Spring TestContext và PostgreSQL Testcontainers cho R2DBC

### 7.1. Test cần những phụ thuộc nào?

Ví dụ dùng Spring Boot 3.1+ với `spring-boot-testcontainers` và `@ServiceConnection` khi phiên bản có factory phù hợp cho R2DBC PostgreSQL. Phụ thuộc Gradle minh họa:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-webflux'
    implementation 'org.springframework.boot:spring-boot-starter-data-r2dbc'
    runtimeOnly 'org.postgresql:r2dbc-postgresql'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'io.projectreactor:reactor-test'
    testImplementation 'org.springframework.boot:spring-boot-testcontainers'
    testImplementation 'org.testcontainers:postgresql'
}
~~~

Các phiên bản nên được quản lý bằng Spring Boot BOM và policy của dự án. Nếu dự án dùng Flyway/Liquibase để migration, cơ chế migration có thể **cần JDBC driver và cấu hình migration riêng**, dù nghiệp vụ dùng R2DBC; không giả định việc thêm R2DBC driver đủ để Flyway kết nối. Nếu container không được factory nhận diện hoặc Boot cũ, dùng `@DynamicPropertySource` để cung cấp các property `spring.r2dbc.*` đúng chuẩn phiên bản.

Spring Boot 3.1 là mốc giới thiệu `@ServiceConnection`, không phải bảo đảm mọi phiên bản Spring Boot và Testcontainers về sau có chung class/module/API. Khi triển khai thực, đối chiếu tài liệu cho phiên bản dự án đang sử dụng.

### 7.2. Container bean gắn với Spring context

~~~java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.testcontainers.containers.PostgreSQLContainer;

@TestConfiguration(proxyBeanMethods = false)
public class PostgresReactiveITConfig {

    @Bean
    @ServiceConnection
    PostgreSQLContainer<?> postgres() {
        return new PostgreSQLContainer<>("postgres:16-alpine");
    }
}
~~~

Khi import configuration này, Spring Boot có thể lấy connection details của container để tạo `ConnectionFactory` mà reactive repository/`DatabaseClient` sử dụng. Không hard-code cổng `5432` ở phía JVM vì Testcontainers ánh xạ host port động.

**Phải kiểm tra bằng truy vấn thật:** việc container start PASS không chứng minh ConnectionFactory của ứng dụng đang kết nối đúng nó. Khi có nhiều database hoặc profile test, dễ cấu hình nhầm endpoint.

### 7.3. Smoke test R2DBC thật

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.r2dbc.core.DatabaseClient;
import reactor.test.StepVerifier;

@SpringBootTest
@Import(PostgresReactiveITConfig.class)
class ReactivePostgresConnectionIT {
    @Autowired DatabaseClient db;

    @Test
    void applicationDatabaseClientUsesRealPostgres() {
        var server = db.sql("select version() as version")
            .map((row, meta) -> row.get("version", String.class))
            .one();

        StepVerifier.create(server)
            .assertNext(value -> assertThat(value)
                .contains("PostgreSQL"))
            .verifyComplete();
    }
}
~~~

Test này xác minh **application DatabaseClient được Spring inject** thực hiện truy vấn thực tới PostgreSQL. Nó không xác minh schema đã migration đầy đủ, transaction của service hay HTTP endpoint. Những phép kiểm đó thuộc các bài integration riêng ở phạm vi rộng hơn.

## 8. `WebTestClient`: kiểm chứng ranh giới HTTP thực

### 8.1. Hai chế độ rất khác nhau

| Cách tạo WebTestClient | Điều được kiểm tra | Điều không nên suy ra |
|---|---|---|
| Bind trực tiếp một handler/controller/router | Routing/codec/handler tùy chế độ bind | Không mặc nhiên có toàn Spring context hay socket HTTP thật |
| Bind vào Spring ApplicationContext | WebFlux request handling trong context | Không mở cổng TCP HTTP thực |
| `@SpringBootTest(webEnvironment = RANDOM_PORT)` và client trỏ server | HTTP qua server port thật + WebFlux pipeline | External services vẫn có thể được stub; transaction downstream độc lập |

Nếu cần xác minh WebClient, HTTP listener, network decoding/filter và server, chọn môi trường **RANDOM_PORT**. Nếu chỉ cần controller/service integration nhanh, chế độ bind vào application context có thể đủ; phải nêu ranh giới cụ thể.

### 8.2. Tạo fixture bằng R2DBC trong setup

Ví dụ integration test dưới đây dựa trên migration phần 5 và controller/service phần 6. Fixture seed tồn kho đã commit **trước khi request bắt đầu**:

~~~java
import java.time.Duration;
import java.util.UUID;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.http.MediaType;
import org.springframework.r2dbc.core.DatabaseClient;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.web.reactive.server.WebTestClient;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@AutoConfigureWebTestClient
@ActiveProfiles("it")
@Import(PostgresReactiveITConfig.class)
class CreateOrderReactiveIT {

    @Autowired WebTestClient web;
    @Autowired DatabaseClient db;

    private String sku;
    private String key;

    @BeforeEach
    void seed() {
        sku = "it-sku-" + UUID.randomUUID();
        key = "it-req-" + UUID.randomUUID();

        db.sql(
            "insert into inventory(sku, available) " +
            "values (:sku, :available)")
            .bind("sku", sku)
            .bind("available", 5)
            .fetch().rowsUpdated()
            .block(Duration.ofSeconds(10));
    }

    @AfterEach
    void cleanup() {
        // Child trước parent, giới hạn đúng requestKey và SKU.
        db.sql(
            "delete from outbox_events where order_id in " +
            "(select id from orders where request_key = :key)")
            .bind("key", key)
            .fetch().rowsUpdated()
            .then(db.sql(
                "delete from orders where request_key = :key")
                .bind("key", key).fetch().rowsUpdated())
            .then(db.sql(
                "delete from inventory where sku = :sku")
                .bind("sku", sku).fetch().rowsUpdated())
            .block(Duration.ofSeconds(10));
    }

    @Test
    void successfulOrderCommitsStockOrderAndOutbox() {
        // When: test client đi qua HTTP server và WebFlux handler.
        web.post().uri("/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .bodyValue(new CreateOrderRequest(key, sku, 2))
            .exchange()
            .expectStatus().isCreated()
            .expectBody()
            .jsonPath("$.orderId").isNotEmpty()
            .jsonPath("$.status").isEqualTo("PENDING_PAYMENT");

        // Then: quan sát database thật bằng reactive probe.
        StepVerifier.create(countOrders(key))
            .expectNext(1L)
            .verifyComplete();

        StepVerifier.create(stockOf(sku))
            .expectNext(3)
            .verifyComplete();

        StepVerifier.create(countOutbox(key))
            .expectNext(1L)
            .verifyComplete();
    }

    @Test
    void insufficientStockDoesNotPersistOrder() {
        web.post().uri("/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .bodyValue(new CreateOrderRequest(key, sku, 6))
            .exchange()
            .expectStatus().isEqualTo(409)
            .expectBody()
            .jsonPath("$.code").isEqualTo("INSUFFICIENT_STOCK");

        StepVerifier.create(countOrders(key))
            .expectNext(0L).verifyComplete();
        StepVerifier.create(countOutbox(key))
            .expectNext(0L).verifyComplete();
        StepVerifier.create(stockOf(sku))
            .expectNext(5).verifyComplete();
    }

    private Mono<Long> countOrders(String requestKey) {
        return db.sql(
            "select count(*) as n from orders " +
            "where request_key = :key")
            .bind("key", requestKey)
            .map((row, meta) ->
                ((Number) row.get("n")).longValue())
            .one();
    }

    private Mono<Long> countOutbox(String requestKey) {
        return db.sql(
            "select count(*) as n from outbox_events " +
            "where event_key = :key")
            .bind("key", requestKey)
            .map((row, meta) ->
                ((Number) row.get("n")).longValue())
            .one();
    }

    private Mono<Integer> stockOf(String productSku) {
        return db.sql(
            "select available from inventory where sku = :sku")
            .bind("sku", productSku)
            .map((row, meta) ->
                row.get("available", Integer.class))
            .one();
    }
}
~~~

**Lưu ý:** `block(Duration)` ở `@BeforeEach`/`@AfterEach` chạy trong **JUnit test thread** để hoàn tất việc seed/cleanup là lựa chọn có chủ đích; không bê cách này vào Netty event-loop hoặc service reactive. Nếu method setup/teardown thực thi trong một môi trường đã là non-blocking event-loop, cần thiết kế lifecycle tương ứng.

Trong một suite thực, nên tách `ReactiveOrderFixture`, `ReactiveOrderProbe` và HTTP client/helper để giảm SQL trùng, nhưng test vẫn phải cho thấy quantity, trạng thái và expected value ngay tại case.

### 8.3. Điều kiện để đoạn test tương ứng hành vi thật

Ví dụ giả định:

- Ứng dụng có mã controller/service tương thích và Spring scan đúng package.
- Đã có migration tạo inventory/orders/outbox và driver R2DBC PostgreSQL.
- Publisher outbox không xử lý/xóa row trong lúc API–DB test đọc nó (chẳng hạn được tắt bởi profile `it` **có property thật**).
- Không có background job khác cùng sửa SKU do test sở hữu.
- `requestKey` và `sku` độc lập giữa các method, kể cả lúc CI chạy song song.

Nếu những điều kiện này không được đáp ứng, lỗi sẽ thuộc cấu hình/fixture hoặc phạm vi kiểm thử, không thể mặc định là lỗi `@ServiceConnection` hay ReactiveTransactionManager.

### 8.4. Quan sát khi request kết thúc, không chỉ khi nhận giá trị

`WebTestClient.exchange()` thực thi HTTP và `expectBody()` kiểm tra phản hồi, nhưng **ngữ nghĩa transaction phụ thuộc pipeline server**. Sau khi test client đã đọc hết body thành công, việc query trạng thái committed từ kết nối độc lập là bằng chứng bổ sung cho persistence. Nếu service trả HTTP trước khi ghi DB ngoài luồng bằng `subscribe()` thủ công, test có thể thấy body thành công nhưng chưa thấy row — đó là lỗi ranh giới cần phát hiện.

## 9. `StepVerifier`: tín hiệu, lỗi, thời gian và side effect

### 9.1. Tín hiệu kết quả của service

~~~java
StepVerifier.create(service.create(requestKey, sku, 2))
    .assertNext(receipt -> {
        assertThat(receipt.orderId()).isNotNull();
        assertThat(receipt.status())
            .isEqualTo("PENDING_PAYMENT");
    })
    .verifyComplete();
~~~

Đoạn này subscribe và kiểm chứng publisher của service, nhưng nếu cần chứng minh insert/transaction, phải dùng **probe database thật** sau khi publisher hoàn tất. Chỉ nhận `OrderReceipt` không đủ nếu service có side effect chạy độc lập ngoài pipeline.

### 9.2. Test đường lỗi đúng loại

~~~java
StepVerifier.create(service.create(requestKey, sku, 99))
    .expectError(InsufficientStockException.class)
    .verify();

// Sau lỗi, query PostgreSQL để chứng minh không có order/outbox.
~~~

Test phải chuẩn bị tồn kho nhỏ hơn quantity và xác nhận database baseline. Nếu service chuyển lỗi thành kết quả fallback theo hợp đồng, nên kiểm tra expected fallback; đừng áp đặt `onError` khi API được thiết kế trả một kết quả lỗi có cấu trúc.

### 9.3. Timeout của test khác timeout nghiệp vụ

~~~java
StepVerifier.create(stream)
    .expectNextCount(3)
    .verifyComplete();
~~~

Trong integration suite, cần tránh chờ vô hạn. `StepVerifier` cho phép `verify(Duration.ofSeconds(...))` hoặc các phương thức xác minh có timeout theo phiên bản API. **Test timeout** báo phép kiểm không hoàn tất; **operator `timeout` trong pipeline nghiệp vụ** là một phần logic ứng dụng, có thể dẫn đến retry/fallback. Không tự đặt `timeout` vào publisher dưới kiểm thử chỉ để test xanh, vì việc đó có thể thay đổi hành vi cần quan sát.

### 9.4. Virtual time dùng khi nào?

`StepVerifier.withVirtualTime` hữu ích để thử `delay`/`interval` hoặc retry backoff dựa trên scheduler có thể điều khiển, nhưng **không thay thế thời gian thật của PostgreSQL, TCP, Kafka hoặc Docker**. Với integration test có I/O thật:

- Dùng timeout hữu hạn thực tế.
- Dùng tín hiệu/correlation ID và polling theo điều kiện.
- Không trông chờ virtual clock làm một database transaction commit nhanh hơn.

### 9.5. Backpressure với Flux nhiều phần tử

~~~java
StepVerifier.create(stream, 0)
    .thenRequest(1)
    .expectNextMatches(item -> item.id() != null)
    .thenRequest(2)
    .expectNextCount(2)
    .thenCancel()
    .verify();
~~~

Đây là **ví dụ kiểm tra yêu cầu/cancellation**; `stream` và `item` là publisher/domain type giả định. Nó kiểm tra một hành vi subscriber, **không chứng minh stream có tổng cộng ba phần tử** vì test đã cancel. Nếu kiểm thử WebFlux streaming endpoint, cần quan sát bằng `WebTestClient.returnResult(...)`/`getResponseBody()` và xác định rõ có cần hoàn tất hay chỉ quan sát một cửa sổ.

## 10. Transaction, Reactor Context và xử lý lỗi

### 10.1. Vì sao `@Transactional` trên method trả Mono vẫn có điều kiện?

Spring có hỗ trợ reactive transaction advice khi:

1. Bean thực sự được Spring quản lý và lời gọi đi qua proxy tương ứng.
2. Có `ReactiveTransactionManager` phù hợp.
3. Method tham gia transaction theo kiểu reactive, trả publisher được support.
4. Pipeline **được subscribe** và tài nguyên I/O tham gia cùng reactive transaction context.

~~~java
@Transactional
public Mono<OrderReceipt> createOrder(CreateOrderRequest req) {
    return repository.save(toEntity(req))
        .flatMap(this::writeOutbox)
        .map(this::toReceipt);
}
~~~

Đây là phác thảo; repository/mapper thuộc ứng dụng. Trong proxy mode thông thường, gọi method annotated từ **cùng class** (self-invocation) có thể bỏ qua transaction advice. Và vì việc thực thi reactive xảy ra khi subscribe, test cần kiểm tra cả tín hiệu publisher lẫn commit/rollback thực tế.

### 10.2. Rủi ro `onErrorResume` đặt trong transaction

Giả sử một nhánh đã insert order nhưng thao tác sau gặp lỗi:

~~~java
// Nguy hiểm nếu hợp đồng yêu cầu rollback mọi thao tác khi lỗi.
return insertOrder()
    .then(callDependency())
    .onErrorResume(ex -> Mono.just(fallbackReceipt()))
    .as(tx::transactional);
~~~

Ở đây `onErrorResume` **bên trong** transaction wrapper đã chuyển `onError` thành `onNext/onComplete`. Nếu không có điều kiện rollback khác, transaction có thể commit những thao tác đã chạy, mặc dù dependency bị lỗi.

Nếu hợp đồng yêu cầu rollback khi dependency lỗi, đặt phương án xử lý **bên ngoài** transaction:

~~~java
return insertOrder()
    .then(callDependency())
    .as(tx::transactional)
    .onErrorResume(DependencyUnavailableException.class,
        ex -> Mono.just(fallbackReceipt()));
~~~

Khi đó upstream transaction có cơ hội quan sát lỗi và rollback trước khi publisher phía ngoài trả fallback. **Nhưng** callback bên ngoài không tự biến mọi side effect HTTP đã xảy ra thành rollback; và exception nào được catch/loại nào bị đổi thành tín hiệu hoàn tất vẫn phụ thuộc code thật. Một phương án khác là thiết kế lỗi nghiệp vụ rõ ràng, để controller advice chuyển exception thành HTTP response sau khi transaction rollback.

### 10.3. Vì sao `subscribe()` bên trong service là bẫy?

~~~java
// Không nên làm trong command service:
public Mono<OrderReceipt> createOrder(CreateOrderRequest req) {
    db.sql("insert into orders ...")
        .fetch().rowsUpdated()
        .subscribe(); // Tách riêng subscription và cách xử lý lỗi.

    return Mono.just(new OrderReceipt(
        UUID.randomUUID(), "PENDING_PAYMENT"));
}
~~~

Đây là **mã minh họa antipattern**, câu SQL chưa có bind/column hợp lệ. Nó cho thấy phương thức có thể báo thành công ngay mà không chờ insert hoàn tất; lỗi của subscription tách rời có thể không về caller và không nằm trong transaction dự kiến. Thay vào đó, **return publisher đã composition** bằng `flatMap`/`then` và để boundary bên ngoài subscribe.

### 10.4. Reactor Context không phải Java ThreadLocal

Reactive transaction thường gắn với Reactor Context. Pipeline có thể chuyển scheduler khi subscribe/dispatch mà vẫn giữ context nếu được composition đúng. Ngược lại, code tự dùng `ThreadLocal` để lưu connection/tenant/request ID như trong imperative stack có thể bị sai khi có chuyển thread.

Với security/logging/tracing, nên dùng những API reactive/context propagation được framework hỗ trợ; không giả định mọi phiên bản Spring/Reactor tự động truyền mọi giá trị `ThreadLocal`. Nếu cần bắt lỗi context mất trong test, kiểm tra **identity/tenant, transaction và trace ID** ở đúng các boundary, không chỉ nhìn thấy log trên thread hiện tại.

## 11. Ranh giới HTTP ngoài ứng dụng: `WebClient` và stub

### 11.1. Mô hình tích hợp

Giả sử một service cần gọi Inventory Provider để xác nhận SKU trước khi tạo đơn:

~~~mermaid
flowchart LR
    C[WebFlux controller] --> S[Order service]
    S --> WC[WebClient]
    WC --> HTTP[HTTP Inventory Provider hoặc WireMock]
    S --> DB[(R2DBC PostgreSQL)]
~~~

`WebClient` trả publisher, vì vậy gửi request thật cũng thường phụ thuộc subscription:

~~~java
public Mono<StockResponse> checkStock(String sku) {
    return webClient.get()
        .uri("/stock/{sku}", sku)
        .retrieve()
        .bodyToMono(StockResponse.class);
}
~~~

`StockResponse` là DTO của ứng dụng. Trong test service-only, có thể đưa WireMock/MockWebServer làm **HTTP dependency có server thật**, thay vì mock WebClient hoàn toàn, để kiểm tra URL encoding, headers, status mapping, JSON decoding, timeout và retry. Khi test yêu cầu tương thích provider, cần contract test hoặc provider integration riêng; một stub chỉ xác minh phản ứng của consumer đối với response đã cấu hình.

### 11.2. Trường hợp cần test

| HTTP dependency trả về | Khi đó pipeline nên làm gì? | Oracle của integration test |
|---|---|---|
| `200` body hợp lệ | Dùng dữ liệu phản hồi, tiếp tục nghiệp vụ | Request gửi đúng path/header và DB state đúng |
| `404` không tìm thấy SKU | Chuyển thành lỗi nghiệp vụ theo hợp đồng | API status/error code và không tạo order |
| `429` rate limit | Retry/backoff nếu policy cho phép | Số request và thời gian retry trong giới hạn |
| `503` tạm thời | Fail hoặc retry có budget, không nhân đôi side effect | Không có row commit một phần |
| Connect timeout/read timeout | Pipeline báo lỗi cụ thể hoặc fallback theo hợp đồng | Thời gian chờ hữu hạn, không treo CI |
| Response JSON sai schema | Decode/error mapping được kiểm chứng | Không chuyển lỗi format thành thành công giả |

Khi stub tạo `503` sau khi service đã ghi nháp, nên assert các row trong transaction đã rollback **trước cleanup**. Nếu service chỉ gọi provider trước khi mở DB transaction, test chưa kiểm chứng rollback sau write; cần xác định đúng vị trí fault injection theo flow thật.

### 11.3. Retry HTTP không đồng nghĩa retry transaction an toàn

~~~java
Mono<StockResponse> response = checkStock(sku)
    .retryWhen(
        Retry.backoff(2, Duration.ofMillis(100))
            .filter(this::isTransientHttpError));
~~~

`isTransientHttpError` là policy giả định của ứng dụng. Khi retry chỉ bao quanh **GET an toàn**, dễ kiểm soát hơn retry toàn bộ `POST /orders`. Nếu retry một pipeline đã trừ inventory hoặc gửi Kafka event, mỗi subscription có thể lặp side effect; phải thiết kế idempotency và transaction boundary. Không retry exception như validation error hoặc unique conflict một cách mù quáng.

**Kiểm tra số lần request** ở HTTP stub và **kiểm tra DB sau hoàn tất**. Chỉ assert retry operator có mặt trong source code không chứng minh backoff hay cách xử lý lỗi đúng hợp đồng.

## 12. Cancellation và timeout khi pipeline đã có side effect

### 12.1. Cancellation có thể xảy ra từ HTTP client

Một client đóng kết nối hoặc mất kiên nhẫn có thể khiến subscription phía WebFlux bị cancel. Với Spring reactive transactions, cancellation là tín hiệu quan trọng và có thể dẫn tới rollback transaction còn đang hoạt động theo cơ chế framework. Tuy nhiên:

- Một DB transaction **đã commit trước cancellation** không bị đảo ngược.
- HTTP request gửi sang provider có thể đã được provider xử lý dù caller cancel.
- Kafka event đã được broker ghi nhận không tự bị thu hồi.
- Một tác vụ đã tách rời bằng `subscribe()` hoặc được lập lịch ngoài luồng có thể vẫn chạy.

Vì vậy, một test chỉ thấy publisher cancel không được kết luận “không có side effect” nếu chưa quan sát database và dependency ngoài transaction.

### 12.2. Thiết kế cancellation test

Nếu pipeline là stream dài/không giới hạn:

1. Tạo publisher có thể kiểm soát điểm phát dữ liệu bằng `TestPublisher` hoặc nguồn test dành riêng.
2. Dùng `StepVerifier` để phát request hữu hạn, kiểm tra phần tử, rồi cancel.
3. Ghi nhận callback `doOnCancel` nếu cần kiểm tra thông báo hủy.
4. Nếu có DB transaction, query trạng thái **sau khi transaction hoàn tất rollback/cleanup**; không đo ngay khi tín hiệu cancel chưa được upstream xử lý.
5. Đảm bảo cleanup ngay cả khi test timeout.

~~~java
AtomicBoolean cancelled = new AtomicBoolean();
Flux<Long> stream = Flux.interval(Duration.ofMillis(100))
    .doOnCancel(() -> cancelled.set(true));

StepVerifier.create(stream)
    .expectNext(0L, 1L)
    .thenCancel()
    .verify(Duration.ofSeconds(3));

assertThat(cancelled).isTrue();
~~~

Đây là ví dụ **thử tín hiệu cancellation trong Reactor**, không có PostgreSQL hoặc WebFlux HTTP nên **không phải integration test**. Các class `AtomicBoolean`, `Flux`, `Duration`, `StepVerifier` cần import phù hợp. Muốn kiểm chứng hủy HTTP request hoặc transaction R2DBC thật, phải khởi động ứng dụng/dependency và điều khiển điểm hủy qua client; kết quả có thể phụ thuộc commit timing.

### 12.3. Negative assertion bất đồng bộ cần mốc kết thúc

“Không thấy event tại thời điểm t” khác với “event sẽ không bao giờ đến”. Nếu consumer đang xử lý chậm, một query `count(payment) = 0` ngay sau lỗi là **bằng chứng yếu**. Cần xác định một trong các mốc có thể quan sát:

- Consumer đã ack hoặc hoàn tất xử lý event tương ứng.
- Event đã đi vào DLQ theo hợp đồng.
- Publisher đã hoàn tất/được xác minh không phát event từ outbox sau rollback.
- Một cửa sổ thời gian được hợp đồng chính thức cho phép, có giới hạn rõ.

Không dùng `Thread.sleep(5000)` và khẳng định tuyệt đối khi hệ thống không cung cấp tín hiệu xử lý xong.

## 13. Broker và consumer: boundary mới sau HTTP/DB

### 13.1. Ba thành quả khác nhau

Một luồng sự kiện có tối thiểu ba mốc:

1. **Order/outbox đã commit** trong PostgreSQL.
2. **Broker đã nhận** `OrderCreated` từ publisher.
3. **Consumer đã xử lý** event và commit payment hoặc trạng thái downstream.

~~~mermaid
sequenceDiagram
    participant API as WebFlux API
    participant DB as PostgreSQL
    participant Pub as Outbox Publisher
    participant K as Kafka
    participant Pay as Payment Consumer
    API->>DB: Transaction: order + outbox
    DB-->>API: COMMIT
    API-->>API: HTTP 201
    Pub->>DB: Đọc outbox đã commit
    Pub->>K: Gửi OrderCreated(eventId)
    K-->>Pub: Ghi nhận message
    K->>Pay: Deliver event (có thể lặp)
    Pay->>Pay: Kiểm tra idempotency
    Pay-->>K: Ack / commit offset theo policy
~~~

Nếu chỉ chạy `StepVerifier` trên `publisher.send(...)`, bạn có thể quan sát tín hiệu của producer, nhưng chưa chắc consumer đã commit kết quả nghiệp vụ. Muốn kiểm chứng bên nhận, dùng broker Testcontainers cùng handler thật và probe database downstream.

### 13.2. Một phép thử consumer đáng tin

Giả sử test publish `OrderCreated` với `eventId` độc nhất:

~~~java
// Pseudocode: eventClient, paymentProbe là helper thuộc dự án.
UUID eventId = UUID.randomUUID();
UUID orderId = UUID.randomUUID();

eventClient.publishOrderCreated(eventId, orderId);

await().atMost(Duration.ofSeconds(10)).untilAsserted(() -> {
    assertThat(paymentProbe.countPaymentsForOrder(orderId))
        .isEqualTo(1);
});
~~~

Đây là pseudocode về event client/probe; việc publish từ helper phải có phương thức chờ kết quả phù hợp, không **fire-and-forget** rồi bỏ qua lỗi. Probe thuộc database downstream phải đọc bằng kết nối/transaction độc lập, sau commit.

Với **delivery at-least-once**, publisher/consumer có thể xử lý event trùng. Test nên publish cùng eventId hai lần trong kịch bản riêng và assert **chỉ một hiệu ứng payment nghiệp vụ**, thay vì mặc định broker chỉ phân phối đúng một message vật lý.

### 13.3. Dữ liệu và tài nguyên phải được cô lập

- Topic hoặc consumer group dùng trong test cần cấu hình có chủ đích, tránh tranh offset với test khác.
- Mọi event có `eventId`, `orderId` và correlation ID đủ để lọc/quan sát.
- Không xóa toàn bộ topic hoặc truncate bảng của consumer khác nếu suite chạy song song.
- Test case API–DB không nên khởi động Kafka nếu chỉ cần chứng minh outbox được ghi.
- Test case broker/consumer phải thực sự có broker, serializer và listener tương ứng, không thay chúng bằng mock rồi gọi là messaging integration.

## 14. Anti-pattern làm sai ranh giới reactive

| Anti-pattern | Vì sao test có thể cho kết quả sai | Cách sửa |
|---|---|---|
| Chỉ gọi `service.create()` rồi không subscribe | Không kích hoạt cold publisher, SQL/HTTP không chạy | `StepVerifier` hoặc `WebTestClient` |
| Gọi `subscribe()` trong service | Tách lifetime, exception và transaction khỏi caller | Return publisher đã composition |
| `block()` trong controller/event-loop | Chặn thread xử lý request, gây lỗi/giảm throughput | Non-blocking composition; block chỉ ở test thread có chủ đích |
| Dùng `Thread.sleep` để đợi Kafka/DB | Timing không ổn định trên CI | Condition-based waiting, timeout hữu hạn |
| `Mono.when` cho insert parent/child | Không bảo đảm thứ tự FK | `then`, `flatMap` hoặc transaction rõ |
| Đặt `onErrorResume` bên trong transaction rồi trả success | Có thể commit dữ liệu đã ghi dù lỗi xảy ra | Để lỗi tới transactional boundary rồi map response ở ngoài |
| `retryWhen` quanh command có side effect chưa idempotent | Có thể tạo order/message trùng | Retry scope đúng, unique key, outbox và giới hạn lần retry |
| Chỉ assert HTTP `201` | Không biết order/outbox đã commit hay chưa | SQL probe sau request, kiểm tra side effect |
| Chỉ assert `onNext` | Không biết publisher có hoàn tất hoặc báo lỗi khi commit | `verifyComplete`/`expectError` và DB probe |
| Dùng JDBC blocking trong event-loop | Tranh thread/connection, không còn reactive end-to-end | R2DBC hoặc cô lập blocking boundary đúng cách |
| Dùng `@Transactional` imperative cho reactive chain | Transaction có thể không theo Reactor Context | ReactiveTransactionManager và TransactionalOperator |
| Dùng `StepVerifier.withVirtualTime` với container thật | Virtual time không điều khiển Docker/network | Integration test timeout thực |
| Test `@Transactional` rollback mặc định rồi assert after-commit | Test tự che đi commit/event mà production tạo | Fixture commit trước request, probe transaction độc lập |

### 14.1. Mất dữ liệu vì gọi API ngoài transaction

Một câu SQL rollback chỉ bao gồm những thao tác thực sự tham gia transaction đó. Ví dụ:

~~~java
return dbInsertDraft()
    .then(webClient.post()
        .uri("/charge")
        .retrieve()
        .bodyToMono(PaymentReply.class))
    .as(tx::transactional);
~~~

Nếu `/charge` đã tạo payment ở hệ thống ngoài rồi transaction PostgreSQL của ứng dụng rollback, payment đó có thể vẫn tồn tại. Bọc `WebClient` trong `TransactionalOperator` **không biến HTTP provider thành resource thuộc PostgreSQL transaction**. Cần thiết kế orchestration, outbox/saga/compensation hoặc stub boundary phù hợp với yêu cầu.

### 14.2. Lỗi bị nuốt có thể làm test PASS giả

~~~java
return saveOrder()
    .onErrorResume(error -> {
        log.warn("Unable to save", error);
        return Mono.empty(); // Pipeline hoàn tất thay vì báo lỗi.
    });
~~~

Nếu business rule yêu cầu fail khi không lưu được, `Mono.empty()` chỉ khiến upstream không phát dữ liệu nhưng **báo hoàn tất**, làm test `verifyComplete()` PASS giả. Cần assert đúng cả số phần tử, loại lỗi và trạng thái database; tránh helper chỉ kiểm tra “không throw exception”.

## 15. Ma trận kiểm thử integration cho một hệ thống reactive

| Case | Boundary thực | Given/When | Then |
|---|---|---|---|
| RX-01 | Reactor thuần | Cold `Mono.defer` có side effect đếm lần subscribe | Một subscription → một lần thực thi |
| RX-02 | R2DBC → PostgreSQL | Service ghi order và outbox | Cả hai row commit đúng theo key |
| RX-03 | Transaction R2DBC | Insert order rồi forced error trước commit | Không còn order/outbox, tồn kho rollback |
| RX-04 | WebFlux HTTP → DB | POST hợp lệ bằng WebTestClient | HTTP `201`, stock/order/outbox đã commit |
| RX-05 | WebFlux HTTP → DB | Quantity vượt stock | HTTP `409`, không có order/outbox |
| RX-06 | WebClient → HTTP stub | Provider trả `503` hoặc timeout | Error mapping/retry có budget, không commit sai |
| RX-07 | Reactor cancellation | Subscriber cancel giữa streaming | Tín hiệu cancel đúng; DB được kiểm tra theo commit timing |
| RX-08 | Broker → consumer | Nhận `OrderCreated` | Payment side effect sau consumer hoàn tất |
| RX-09 | Broker duplicate delivery | Gửi cùng eventId hai lần | Một hiệu ứng nghiệp vụ downstream |
| RX-10 | Retry HTTP/client | Cùng requestKey gửi lại sau mất response | Không tạo order hoặc outbox trùng |

**Không gom toàn bộ case vào một test dài.** Mỗi bài test nên có một boundary chính, dependency thật cần thiết và oracle đầy đủ. Việc WebFlux xuất hiện không đồng nghĩa cả suite đều phải chạy Kafka/Payment Service.

## 16. Kiểm soát fixture, transaction và CI

### 16.1. Tách dữ liệu test khỏi cấu hình chung

- Tạo SKU, requestKey, eventId và correlation ID mới cho mỗi method, giữ trong biến thuộc test.
- Nếu fixture có FK, tạo parent trước child bằng pipeline có thứ tự; dọn child trước parent.
- Seed bằng một transaction đã commit trước HTTP request nếu server thread cần đọc dữ liệu.
- Đừng dùng `TRUNCATE` trên database Testcontainers được chia sẻ khi JUnit chạy song song.
- Dùng SQL probe theo owner, không assert `count(*)` toàn bảng khi có nhiều test.
- Với outbox publisher đang chạy, xác định đúng oracle: row vẫn còn, row chuyển trạng thái hoặc broker đã nhận event; đừng đặt kỳ vọng trái lifecycle của publisher.

### 16.2. Spring TestContext, container và thread

- `@SpringBootTest` khởi tạo context thật, nhưng việc mock một service hay kết nối nhầm DB vẫn làm giảm boundary được kiểm chứng.
- Spring context có thể được cache; container bean và ConnectionFactory phải sống hợp lệ trong thời gian context tái sử dụng.
- Testcontainers cần Docker daemon, quyền pull image, CPU/RAM và host networking từ process JUnit.
- Netty event-loop không phải nơi chạy JDBC blocking hoặc `block()`.
- Reactive Context giúp truyền transaction trong pipeline đúng cách; mã tự sinh thread/subscribe riêng dễ phá vỡ chuỗi truyền context.
- Test không tự khởi động publisher/broker thừa nếu chỉ kiểm tra repository/API → DB.

### 16.3. Timeout và điều kiện PASS trên CI

| Hành động | Giới hạn cần có | Quan sát khi lỗi |
|---|---|---|
| Container startup | Startup timeout hợp lý theo runner/image | Docker/container logs |
| HTTP WebTestClient request | Response timeout theo cấu hình test | HTTP request ID, status, server logs |
| StepVerifier | `verify(Duration)` hoặc timeout tương ứng | Tín hiệu cuối, operator bị treo |
| Kafka consumer probe | Poll/await timeout và correlation ID | Topic, partition, offset, eventId |
| Test cleanup | Không chờ vô hạn, fail rõ nếu không dọn được | SQLSTATE, row owner còn lại |

Không tăng timeout vô hạn hoặc retry toàn bộ test đến khi xanh. Với flaky test, cần xác định Docker thiếu tài nguyên, shared state, scheduler race, transaction commit timing hay consumer offset trùng.

## 17. Bài tập thực hành

### Bài tập A — Tìm ranh giới bị bỏ quên

Cho service:

~~~java
public Mono<OrderReceipt> place(CreateOrderRequest req) {
    Mono<Void> write = inventory.reserve(req.sku(), req.quantity())
        .then(orders.insert(req))
        .then(outbox.insert(req));

    write.subscribe();
    return Mono.just(new OrderReceipt(
        UUID.randomUUID(), "PENDING_PAYMENT"));
}
~~~

**Yêu cầu:**

1. Chỉ ra ít nhất ba vấn đề: detached subscription, không bảo đảm transaction, lỗi ghi không truyền về client, receipt có thể được phát trước commit và ID có thể không khớp row.
2. Viết lại để return publisher có `then`/`flatMap`, đưa cả ba write vào `TransactionalOperator`.
3. Đặt assertion kiểm chứng order/outbox đã commit và stock chính xác.
4. Giải thích vì sao `StepVerifier` chỉ kiểm tra receipt vẫn chưa đủ khi write bị tách khỏi pipeline.

**Hướng giải:** dùng `Mono.defer` nếu cần sinh ID theo subscription, rồi compose reserve → insert order → insert outbox bằng publisher được **return**, bọc một reactive transaction. Chỉ trả `OrderReceipt` sau chuỗi viết thành công; test subscribe đến `verifyComplete()` và query PostgreSQL độc lập.

### Bài tập B — Quyết định cách test ba mục tiêu

Bạn cần kiểm tra:

1. `onErrorResume` chuyển lỗi validation thành DTO lỗi.
2. WebFlux controller thực thi route, deserialize JSON, gọi service và trả HTTP `409`.
3. Kafka consumer nhận event và ghi một payment.

Hãy chọn:

- (1) `StepVerifier` nếu chỉ kiểm tra operator/publisher.
- (2) `WebTestClient` với context/WebFlux server theo ranh giới, thêm DB probe nếu cần xác minh side effect.
- (3) Broker Testcontainers + consumer bean thật + database probe; không dùng chỉ `StepVerifier` trên `Mono.just(event)`.

### Bài tập C — Reactive transaction và retry

Giả sử `createOrder(req)` thực thi ba câu SQL cùng transaction nhưng bị optimistic-lock/serialization failure. Một developer thêm:

~~~java
return createOrder(req)
    .retryWhen(Retry.max(3));
~~~

Hãy trả lời:

- Mỗi retry có transaction mới thực sự không, hay publisher cũ đang nằm trong transaction đã rollback-only?
- Điều gì xảy ra nếu lần đầu đã gửi Kafka message trước khi transaction rollback?
- `requestKey` và unique constraint có ngăn tạo hai order logic không?
- Những exception nào có thể retry, những exception nào phải fail ngay?
- Test cần assert tổng số order/outbox/event và trạng thái đã commit nào?

**Gợi ý:** đặt retry ở **boundary bên ngoài** publisher đã được transaction wrapper quản lý, phân loại lỗi transient, giới hạn retry/backoff, đọc lại state trong lần subscribe mới và dùng idempotency/outbox. Với lỗi validation, không retry. Nếu message đã publish ngoài transaction, phải dùng cơ chế đảm bảo nhất quán/compensation phù hợp; retry DB không thu hồi message cũ.

### Checklist tự đánh giá

- [ ] Tôi phân biệt việc tạo `Mono` với việc subscribe và hoàn tất.
- [ ] Tôi xác định rõ HTTP, service, database, external HTTP và broker là các ranh giới khác nhau.
- [ ] Tôi sử dụng `StepVerifier` cho publisher và `WebTestClient` cho HTTP theo đúng mức test.
- [ ] Tôi dùng database/broker thật khi cần chứng minh commit, FK, serialization hoặc delivery.
- [ ] Tôi không gọi `block()` trên event-loop và không gọi `subscribe()` tách rời trong service.
- [ ] Tôi nối các thao tác có phụ thuộc bằng `then`/`flatMap`, không song song hóa sai thứ tự FK.
- [ ] Tôi phân biệt reactive transaction với JDBC imperative transaction.
- [ ] Tôi đặt `onErrorResume`/`retryWhen` ở boundary không làm sai rollback và idempotency.
- [ ] Tôi xem xét cancellation, timeout, backpressure và mốc hoàn tất khi viết assertion.
- [ ] Fixture có owner riêng, cleanup đúng, không gây nhiễm dữ liệu test song song.
- [ ] Tôi không đồng nhất HTTP `201`, outbox đã commit, Kafka broker nhận và consumer xử lý.
- [ ] Tôi có log/correlation ID và timeout hữu hạn để chẩn đoán lỗi CI.

## 18. Tổng kết

Ranh giới tích hợp trong một pipeline reactive không nằm ở từng lời gọi Java mà nằm ở **nơi publisher được subscribe, nơi I/O thật xảy ra, nơi transaction commit/rollback và nơi kết quả có thể được quan sát độc lập**. Dùng `StepVerifier` để kiểm tra tín hiệu Reactor, `WebTestClient` để kiểm tra WebFlux HTTP, R2DBC/PostgreSQL Testcontainers để chứng minh trạng thái bền vững và broker thật khi kiểm tra messaging. Khi kết hợp publisher composition đúng, reactive transaction, fixture cô lập, correlation ID và timeout có giới hạn, bộ integration test có thể phát hiện cả lỗi tuần tự hóa, retry, cancellation và side effect phân tán mà vẫn ổn định trong CI.
