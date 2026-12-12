# Kiểm tra dữ liệu còn lại sau khi test lỗi giữa chừng

> **Chương:** Dữ liệu và fixture  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài. Ví dụ sử dụng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để xây dựng bộ test ổn định trong CI.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **test bị lỗi/ngắt giữa chừng** với **nghiệp vụ thất bại giữa transaction** và xác định dữ liệu còn lại trong từng trường hợp.
2. Quan sát đúng dữ liệu thử nghiệm đã commit, dữ liệu nghiệp vụ không được commit, dữ liệu con theo khóa ngoại, outbox, broker và side effect ngoài database.
3. Thiết kế `runId`, `requestKey`, `eventId` và các truy vấn theo **quyền sở hữu dữ liệu** để tìm dữ liệu dư mà không đếm/xóa nhầm bản ghi của test khác.
4. Sử dụng `@AfterEach`, `try/finally`, `TransactionTemplate` và vòng đời Testcontainers đúng phạm vi; hiểu giới hạn của chúng khi process/JVM bị chấm dứt.
5. Viết ví dụ kiểm chứng rollback bằng JUnit và PostgreSQL thật; tách kiểm tra sản phẩm trước cleanup khỏi kiểm tra fixture sau cleanup.
6. Xây dựng quy trình phát hiện, ghi nhận và xử lý bản ghi mồ côi sau CI job lỗi, kể cả khi chạy song song.

## 2. Hai loại lỗi giữa chừng cần tách riêng

Cùng là “test FAIL” nhưng có những cơ chế khác nhau:

| Loại lỗi | Điều đã xảy ra | Dữ liệu có thể còn | Câu hỏi cần trả lời |
|---|---|---|---|
| **Lỗi nghiệp vụ** | Service đã bắt đầu ghi DB rồi dependency báo lỗi hoặc exception trước commit | Dữ liệu trong transaction nên rollback; dữ liệu đã commit trước đó có thể còn | Service bảo toàn tính nguyên tử không? |
| **Assertion/setup/test code lỗi** | Test đã seed fixture, gọi API hoặc query DB rồi ném lỗi trước khi chạy hết | Fixture đã commit; order/outbox có thể tồn tại nếu API đã thành công | Teardown có dọn phần thuộc test không? |
| **JVM/CI runner bị kill** | Tiến trình dừng do timeout cứng, crash hoặc job bị hủy | Mọi dữ liệu từng commit ở DB còn sống và các side effect ngoài JVM | Làm sao xác định và dọn dữ liệu sau khi process biến mất? |

Không có quy tắc “test thất bại thì database tự rollback”. **Rollback chỉ áp dụng cho transaction đang rollback**, không thu hồi customer fixture đã commit, Kafka event đã được broker nhận hay payment downstream đã commit.

Ví dụ, test tự tạo customer rồi gọi endpoint tạo order. Nếu endpoint ném exception giữa transaction, order có thể bị rollback đúng nhưng customer vẫn còn vì được seed trước đó. Trạng thái này **đúng trước cleanup**, nhưng **không nên tồn tại trong DB dùng chung sau khi cleanup hoàn tất**.

### Hai phép kiểm độc lập

- **Kiểm chứng sản phẩm:** Sau lỗi trong `POST /orders`, không tồn tại order, item hoặc outbox đã commit sai. Assertion này phải chạy **trước khi test cleanup**.
- **Kiểm chứng hạ tầng test:** Sau `@AfterEach`/cleanup, các row fixture thuộc test không còn. Nếu process bị kill và teardown không chạy, cần chính sách cô lập hoặc quét dữ liệu mồ côi.

Không thay thế phép kiểm thứ nhất bằng phép kiểm thứ hai. Nếu service commit sai một order rồi cleanup xóa order đó, một assertion chỉ chạy sau cleanup có thể báo PASS giả.

## 3. Vẽ bản đồ dữ liệu và các mốc commit

Xét hệ thống bán hàng:

~~~mermaid
flowchart LR
    C["customers (fixture Given)"] --> O["orders (service)"]
    O --> I["order_items (service)"]
    O --> E["outbox_events (service)"]
    E --> K["Kafka broker"]
    K --> P["Payment Service / payment DB"]
~~~

Trong ví dụ này, customer do test seed trước; đơn, chi tiết và outbox do API tạo; publisher đẩy event sang Kafka; payment consumer có thể commit dữ liệu ở hệ thống riêng.

| Điểm xảy ra lỗi | Trạng thái có thể quan sát sau lỗi | Kỳ vọng đúng phụ thuộc hợp đồng |
|---|---|---|
| Test fail ngay sau seed customer | Customer có thể đã commit | Teardown dọn fixture, hoặc job sau phát hiện orphan |
| Service lỗi sau insert order nhưng trước commit | Order/item/outbox chỉ tồn tại trong transaction chưa commit và có thể rollback | Không thấy các row này từ transaction đọc độc lập |
| Database đã commit nhưng HTTP response thất lạc | Order/outbox vẫn tồn tại, dù client timeout | Retry với idempotency key không được tạo thêm hiệu ứng |
| Publisher gửi Kafka trước khi DB rollback | Broker vẫn có event cho order không tồn tại | Tránh dual-write không nguyên tử; cân nhắc transactional outbox |
| Consumer ghi payment rồi test bị ngắt | Payment có thể đã commit ở database downstream | Cần ownership và cleanup/cô lập downstream |
| CI kill JVM trước `@AfterEach` | Fixture và dữ liệu đã commit vẫn có thể còn | DB riêng theo job hoặc cơ chế phát hiện/dọn orphan |

Mỗi loại dữ liệu nên có thông tin: **ai tạo, thuộc transaction nào, correlation ID nào, ai có trách nhiệm cleanup và bao giờ được dọn**.

## 4. Định nghĩa oracle: thế nào là “dữ liệu còn lại”?

Một test không nên assert `select count(*) from orders = 0` trên database chia sẻ vì có thể tồn tại dữ liệu hợp lệ từ test khác. Hãy nhận diện **chính xác phạm vi thuộc test**:

- `runId` — định danh của lần chạy, hiển thị trong log CI.
- `caseId` hoặc `requestKey` — định danh nghiệp vụ của từng tình huống.
- `customerId`/`orderId` — khóa để theo quan hệ FK.
- `eventId`/`correlationId` — định danh truy vết outbox, Kafka và side effect downstream.
- Trạng thái nền trước When: chưa có order với key, tồn kho bằng giá trị Given, chưa có event cùng correlation.

Ví dụ tiêu chí:

~~~gherkin
Scenario: Không còn đơn dở sau khi service thất bại
  Given customer C của test đã được commit
    And chưa có đơn với request key K
  When POST /orders với key K gặp lỗi trước commit
  Then API trả lỗi theo hợp đồng
    And transaction đọc độc lập thấy 0 order mang K
    And không có order item thuộc thao tác K
    And không có outbox event thuộc thao tác K
    And customer C vẫn còn cho đến khi fixture cleanup
~~~

Nếu schema không có correlation key ở outbox và order chưa có ID được lưu lại, sẽ **không có oracle đáng tin** để kết luận không tồn tại outbox event độc lập. Cần bổ sung cơ chế truy vết hoặc giải thích giới hạn, thay vì đếm toàn bảng và gọi đó là bằng chứng.

## 5. Schema PostgreSQL của ví dụ

Giả sử một ứng dụng Spring Boot có các migration sau:

~~~sql
create table customers (
    id uuid primary key,
    email varchar(255) not null unique
);

create table orders (
    id uuid primary key,
    customer_id uuid not null references customers(id),
    request_key varchar(120) not null unique,
    status varchar(40) not null
);

create table order_items (
    id uuid primary key,
    order_id uuid not null references orders(id),
    sku varchar(100) not null,
    quantity integer not null check (quantity > 0)
);

create table outbox_events (
    id uuid primary key,
    order_id uuid not null references orders(id),
    event_type varchar(80) not null,
    payload jsonb not null
);
~~~

Đây là **schema minh họa**, không phải nội dung một repository đã được đọc. Tên bảng/constraint và cách sinh UUID cần điều chỉnh theo migration thực. Với schema này, thứ tự cleanup thông thường khi không có `ON DELETE CASCADE` là:

~~~mermaid
flowchart LR
    I[order_items] --> O[orders]
    E[outbox_events] --> O
    O --> C[customers]
~~~

Nghĩa là xóa child trước parent: `order_items` và `outbox_events` trước `orders`, sau đó `customers`. Nếu hệ thống có payment/stock reservation ngoài database này, chúng cần chính sách riêng; không được coi việc xóa order là đã xóa mọi side effect.

### 5.1. Truy vấn dấu vết trước cleanup

~~~sql
-- Đơn của thao tác đang kiểm thử.
select id, customer_id, status
from orders
where request_key = :requestKey;

-- Những item thuộc đơn của thao tác đó.
select i.id, i.sku, i.quantity
from order_items i
join orders o on o.id = i.order_id
where o.request_key = :requestKey;

-- Outbox đang gắn với order đã tồn tại.
select e.id, e.event_type, e.payload
from outbox_events e
join orders o on o.id = e.order_id
where o.request_key = :requestKey;

-- Fixture cha được tạo trong Given.
select id, email
from customers
where id = :customerId;
~~~

Nếu ứng dụng có cơ chế xóa order nhưng giữ event độc lập, phép JOIN trên chỉ tìm được event của những order **còn tồn tại**. Cần giữ `orderId` hoặc correlation key để query event không còn phụ thuộc row parent.

### 5.2. Cái gì còn được phép tồn tại tạm thời?

| Dữ liệu | Sau lỗi nghiệp vụ, trước cleanup | Sau cleanup của test |
|---|---|---|
| Customer chỉ được seed làm Given | Thường còn, nếu setup đã commit | Không còn nếu thuộc riêng test |
| Order chưa được commit do lỗi transaction | Không có | Không có |
| Order đã commit hợp lệ trước lỗi của test code | Có thể còn | Không còn trong DB dùng chung nếu test sở hữu nó |
| Outbox cùng transaction rollback | Không có row đã commit | Không có |
| Event đã publish sang Kafka | Có thể còn theo retention | Không tự biến mất vì xóa dữ liệu PostgreSQL |

## 6. Thiết kế ownership trước lần ghi đầu tiên

Nếu test chết trước khi nhận HTTP response, bạn vẫn phải biết dữ liệu nào do nó tạo. Vì vậy, hãy sinh và ghi nhận khóa **trước khi seed**:

~~~java
String runId = "it-" + UUID.randomUUID();
UUID customerId = UUID.randomUUID();
String customerEmail = runId + "@example.test";
String requestKey = runId + "-create-order";
~~~

Có thể log `runId` ngay khi tạo test fixture (không log dữ liệu nhạy cảm). Nếu JVM chết, log CI là căn cứ xác định phần dữ liệu cần điều tra. Dùng UUID riêng cho mỗi test để chạy đồng thời; không tái sử dụng một email như `test@example.com` trên mọi test.

| Dữ liệu | Ai tạo | Mốc commit | Ai dọn |
|---|---|---|---|
| Customer | Fixture | Trước request, transaction setup | Test teardown/job cleanup |
| Order/item | OrderService | Transaction của request | Teardown nếu test dùng DB chung |
| Outbox | OrderService | Cùng transaction tạo đơn nếu thiết kế outbox đúng | Publisher hoặc cleanup chuyên biệt |
| Kafka message | Broker | Sau khi producer publish | Topic/test environment/retention, không phải JDBC rollback |
| Payment downstream | PaymentService | Transaction downstream | Cleanup/cô lập downstream |

Thay vì chỉ lưu `orderId` nhận từ API, hãy giữ thêm `requestKey` và `customerId` vì khi API chưa trả response, những ID này vẫn cho phép tìm dấu vết.

## 7. Vòng đời JUnit và giới hạn của teardown

Trong tình huống thông thường, JUnit Jupiter gọi `@AfterEach` sau test method thất bại bởi assertion hoặc exception khi engine vẫn điều khiển vòng đời. Tuy nhiên `@AfterEach` và khối `finally` **không được bảo đảm** khi JVM bị kill, mất điện, process crash hoặc runner hủy job cứng.

~~~java
import java.util.UUID;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class FixtureLifecycleExampleTest {
    private UUID ownerId;
    private String requestKey;

    @BeforeEach
    void initializeOwnership() {
        ownerId = UUID.randomUUID();
        requestKey = "it-" + UUID.randomUUID();
    }

    @Test
    void oneScenario() {
        // seedOwnerData(ownerId);
        // invokeApplication(requestKey);
        // AssertionError vẫn có thể xảy ra.
    }

    @AfterEach
    void removeOwnedData() {
        if (ownerId != null) {
            // Thực tế phải gọi cleanup(ownerId, requestKey).
        }
    }
}
~~~

Đoạn trên là **khung vòng đời**, không có thao tác cleanup thật vì helper thuộc dự án chưa được triển khai. Đừng sao chép comment rồi cho rằng test đã được cô lập.

Với resource chỉ sống trong một method, `try/finally` thích hợp hơn:

~~~java
var temporary = createTemporaryResource();
try {
    performAssertions(temporary);
} finally {
    closeTemporaryResource(temporary);
}
~~~

Cả hai cách đều cần thiết kế thêm cho trường hợp process chết. Với CI, **cô lập database/container per job** đáng tin cậy hơn việc kỳ vọng một callback Java luôn được thực thi.

### 7.1. Chẩn đoán trước rồi cleanup

Khi test lỗi, một trình tự hữu ích là:

1. Thu thập `runId`, `requestKey` và correlation ID đã log từ đầu.
2. Query trạng thái thuộc owner trước cleanup để tìm nguyên nhân và làm assertion về lỗi nghiệp vụ.
3. Ghi số row, trạng thái, SQL exception và event ID vừa đủ vào log/artifact test.
4. Cleanup đúng owner, tuân thủ khóa ngoại, không nuốt exception cleanup.
5. Nếu cần lưu bằng chứng lâu hơn, lưu trong artifact hoặc DB của job cô lập, tránh giữ rác trong shared test database.

**Không cleanup trước khi kiểm tra transaction nghiệp vụ.** Làm vậy có thể xóa mất những row mà test đang cần phát hiện là dữ liệu commit sai.

## 8. Cleanup theo khóa và thứ tự FK

Một helper cleanup chỉ đụng những row mà test sở hữu:

~~~java
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;

public final class OrderCleanup {
    private final JdbcTemplate jdbc;

    public OrderCleanup(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public void removeOwnedData(String requestKey, UUID customerId) {
        // Child theo order của requestKey.
        jdbc.update(
            "delete from outbox_events where order_id in " +
            "(select id from orders where request_key = ?)",
            requestKey);
        jdbc.update(
            "delete from order_items where order_id in " +
            "(select id from orders where request_key = ?)",
            requestKey);
        // Parent: order trước customer.
        jdbc.update(
            "delete from orders where request_key = ?",
            requestKey);
        jdbc.update(
            "delete from customers where id = ?",
            customerId);
    }
}
~~~

Helper trên chỉ đúng với **schema minh họa**, nơi customer là dữ liệu riêng của một test và không có phụ thuộc khác. Nếu customer dùng chung giữa nhiều tình huống, không được xóa nó. Nếu schema thêm FK, phải cập nhật thứ tự xóa. Tránh `TRUNCATE` hoặc `deleteAll()` đối với database dùng chung.

### 8.1. Cleanup nguyên tử bằng TransactionTemplate

~~~java
TransactionTemplate tx = new TransactionTemplate(transactionManager);
tx.executeWithoutResult(status -> {
    cleanup.removeOwnedData(requestKey, customerId);
});
~~~

Nếu một câu DELETE gây FK violation, transaction cleanup có thể rollback các bước dọn đã làm, thay vì để database ở trạng thái xóa dở. Cần **báo lỗi** và cập nhật dependency graph; không bắt exception rồi xem test như PASS.

### 8.2. Xác nhận trạng thái sau cleanup

~~~sql
select count(*) from orders where request_key = :requestKey;
select count(*) from customers where id = :customerId;

-- Nếu cần kiểm tra child sau khi order đã bị xóa:
-- lưu orderId trước cleanup, rồi query bằng orderId đó,
-- thay vì JOIN qua một order không còn tồn tại.
~~~

Trong schema có FK thật, PostgreSQL thường chặn child mồ côi nếu constraint không bị vô hiệu hoặc trì hoãn chưa hoàn tất. Khi kiểm tra cleanup ở một schema có outbox độc lập, phải kiểm tra thêm event trực tiếp theo correlation ID.

## 9. Kiểm thử rollback giữa nhiều thao tác với PostgreSQL Testcontainers

Ví dụ sau kiểm chứng **transaction JDBC**: khi có exception sau khi insert order và outbox, PostgreSQL không để lại dữ liệu commit một phần. Đây là một database integration test về cơ chế transaction, **chưa thay thế test đi qua service/API thực của ứng dụng**.

Giả sử đã có Spring Boot 3.1+, Java 17+, Spring JDBC, JUnit Jupiter, AssertJ, module Testcontainers PostgreSQL và `spring-boot-testcontainers`; migration của ứng dụng đã tạo các bảng phần 5. Docker Engine cần chạy được image PostgreSQL.

### 9.1. Cấu hình container thuộc Spring TestContext

~~~java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.testcontainers.containers.PostgreSQLContainer;

@TestConfiguration(proxyBeanMethods = false)
class PgIntegrationConfig {

    @Bean
    @ServiceConnection
    PostgreSQLContainer<?> postgres() {
        return new PostgreSQLContainer<>("postgres:16-alpine");
    }
}
~~~

Spring Boot lấy connection details của container, không cần hard-code `localhost:5432`. Nếu dùng Testcontainers trực tiếp thay cho Spring Boot integration, phải quản lý lifecycle/port/JDBC URL theo cách tương ứng. Tái sử dụng Spring context **không đồng nghĩa database sạch** giữa các method test.

### 9.2. Test cố ý lỗi sau khi ghi dữ liệu

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

@SpringBootTest
@Import(PgIntegrationConfig.class)
class RollbackAfterPartialWriteIT {

    @Autowired JdbcTemplate jdbc;
    @Autowired PlatformTransactionManager transactionManager;

    @Test
    void runtimeErrorBeforeCommitLeavesNoOrderOrOutbox() {
        UUID customerId = UUID.randomUUID();
        UUID orderId = UUID.randomUUID();
        UUID eventId = UUID.randomUUID();
        String requestKey = "it-" + UUID.randomUUID();

        // Given: fixture được commit trước transaction cần kiểm chứng.
        jdbc.update(
            "insert into customers(id, email) values (?, ?)",
            customerId, "it-" + customerId + "@example.test");

        try {
            TransactionTemplate tx =
                    new TransactionTemplate(transactionManager);

            // When: cố ý ném exception sau hai INSERT cùng transaction.
            assertThatThrownBy(() -> tx.executeWithoutResult(status -> {
                jdbc.update(
                    "insert into orders(id, customer_id, request_key, status) " +
                    "values (?, ?, ?, ?)",
                    orderId, customerId, requestKey, "PENDING_PAYMENT");
                jdbc.update(
                    "insert into outbox_events(" +
                    "id, order_id, event_type, payload) " +
                    "values (?, ?, ?, cast(? as jsonb))",
                    eventId, orderId, "OrderCreated", "{}");
                throw new IllegalStateException("fault before commit");
            })).isInstanceOf(IllegalStateException.class)
              .hasMessageContaining("fault before commit");

            // Then: tx.executeWithoutResult đã kết thúc bằng rollback.
            // Các query dưới đây nằm ngoài transaction vừa rollback.
            Integer orderRows = jdbc.queryForObject(
                "select count(*) from orders where request_key = ?",
                Integer.class, requestKey);
            Integer outboxRows = jdbc.queryForObject(
                "select count(*) from outbox_events where order_id = ?",
                Integer.class, orderId);
            assertThat(orderRows).isZero();
            assertThat(outboxRows).isZero();

            Integer customerRows = jdbc.queryForObject(
                "select count(*) from customers where id = ?",
                Integer.class, customerId);
            assertThat(customerRows).isEqualTo(1);
        } finally {
            // Cleanup Given ngay cả khi assertion ở trên thất bại.
            new TransactionTemplate(transactionManager)
                .executeWithoutResult(status ->
                    new OrderCleanup(jdbc).removeOwnedData(
                        requestKey, customerId));
        }
    }
}
~~~

**Điều đã được chứng minh:** các câu `INSERT` cho order/outbox cùng tham gia transaction được Spring quản lý; khi callback ném `IllegalStateException`, transaction rollback. Query sau đó không thấy các row. Customer được insert và commit **trước** transaction lỗi nên vẫn còn, rồi được dọn trong `finally`.

**Điều chưa được chứng minh:** request HTTP thực có sử dụng transaction đúng hay không; ngoại lệ nào được service bắt/chuyển đổi; broker đã nhận message hay chưa. Ví dụ không có `@Transactional` trên test method để tránh test-managed transaction bao trùm và làm mờ thời điểm commit.

### 9.3. Vì sao quan sát sau rollback phải độc lập?

Truy vấn qua cùng persistence context/JPA EntityManager khi transaction chưa kết thúc có thể thấy entity chưa commit hoặc cached state. Nếu yêu cầu là “dữ liệu bền vững sau request”, test nên quan sát **sau khi request/transaction đã hoàn tất**, từ transaction độc lập hoặc connection không tham gia transaction chưa commit.

Trong ví dụ, các truy vấn nằm sau khi `TransactionTemplate` đã kết thúc và không nằm trong test-managed transaction; đó là một ranh giới phù hợp để kiểm tra rollback.

## 10. Kiểm chứng lỗi thật qua API và phụ thuộc ngoài

Với test nghiệp vụ, đừng chỉ tự viết SQL rồi ném lỗi trong test. Hãy **kích hoạt đúng đường đi sản phẩm**. Giả sử `OrderService` tạo bản nháp rồi gọi HTTP Risk/Inventory API; khi dependency trả `503`, hợp đồng ứng dụng yêu cầu rollback và API trả lỗi `DEPENDENCY_UNAVAILABLE`.

~~~gherkin
Scenario: Dependency lỗi sau bước ghi nháp
  Given customer C đã được commit trong PostgreSQL
    And request key K chưa xuất hiện
    And dependency HTTP được cấu hình trả 503
  When client gửi POST /orders với customer C và key K
  Then HTTP trả 503 kèm mã DEPENDENCY_UNAVAILABLE
    And không có order có request key K đã commit
    And không có order item và outbox event thuộc thao tác K
    And customer fixture C vẫn tồn tại đến khi teardown
~~~

Trong một dự án thực, dùng WireMock hoặc HTTP stub khác để tiêm lỗi **tại ranh giới HTTP được ứng dụng thật gọi**, không trực tiếp chỉnh database để tạo kết quả mong muốn rồi coi đó là bằng chứng service đã rollback.

~~~java
// Mã minh họa: api, riskStub và probe do project triển khai.
riskStub.givenHttpStatusFor(requestKey, 503);

var response = api.createOrder(customerId, requestKey);
assertThat(response.status()).isEqualTo(503);
assertThat(response.errorCode()).isEqualTo("DEPENDENCY_UNAVAILABLE");

assertThat(probe.countOrdersByKey(requestKey)).isZero();
assertThat(probe.countItemsByRequestKey(requestKey)).isZero();
assertThat(probe.countOutboxByCorrelation(requestKey)).isZero();
~~~

Các helper trên là **API giả định**, không phải method có sẵn của Spring hoặc WireMock. Đặc biệt, `countOutboxByCorrelation` đòi hỏi outbox có khóa correlation. Schema ví dụ phần 5 chỉ có `order_id`, nên cần lưu `orderId` được tạo trước khi có lỗi, hoặc bổ sung correlation ID trong schema/hợp đồng sự kiện. Nếu không thể quan sát outbox theo key, ghi rõ **lỗ hổng quan sát** thay vì khẳng định test đã chứng minh “không có event”.

Không được giả định bất kỳ lần nhận HTTP `503` nào cũng có SQL write trước đó. Nếu service kiểm tra dependency **trước khi bắt đầu transaction**, negative assertion vẫn hữu ích nhưng không kiểm chứng tình huống rollback sau write. Cần thiết kế điểm lỗi dựa trên luồng xử lý thật.

## 11. Khi process bị kill: không có teardown bảo đảm tuyệt đối

Các tình huống như CI timeout cứng, JVM crash, máy hết tài nguyên hoặc job bị hủy có thể chấm dứt process trước khi các callback Java được chạy:

- `@AfterEach` và `@AfterAll` có thể không được gọi.
- Khối `finally` cũng không được bảo đảm.
- Container Testcontainers có cơ chế dọn tài nguyên thường qua resource reaper, nhưng không bảo đảm mọi bố trí Docker/CI đều có cleanup ngay hoặc tuyệt đối.
- Nếu dùng database dùng chung hoặc Testcontainers container có bật reuse, dữ liệu đã commit có thể còn qua lần chạy tiếp theo.
- Kafka event, cache và side effect của hệ thống ngoài database vẫn có vòng đời riêng.

### 11.1. Chiến lược đề phòng

Ưu tiên các cơ chế theo mức cô lập, từ cao xuống thấp:

1. **Database/schema/container riêng cho CI job** khi test có nhiều side effect hoặc cleanup thủ công không đáng tin.
2. Vòng đời Testcontainers gắn với JUnit hoặc Spring TestContext; hạn chế container reuse trong CI trừ khi có kế hoạch cô lập rõ.
3. `runId` có thể truy vết, được tạo/log trước seed và được gắn vào khóa tự nhiên hoặc cột test ownership.
4. Bộ kiểm tra orphan ở đầu hoặc cuối job tiếp theo, chỉ tìm dữ liệu thuộc những run đã kết thúc bất thường.
5. Các dependency ngoài phạm vi được stub hoặc đưa vào môi trường thử nghiệm độc lập; không gọi payment production hay gửi email thực.

~~~mermaid
flowchart TD
    A[Tạo runId, ghi log] --> B[Seed fixture đã commit]
    B --> C[Chạy API và assertion]
    C --> D{JUnit còn điều khiển tiến trình?}
    D -->|Có| E[Snapshot theo owner rồi cleanup]
    D -->|Không: runner kill| F[Teardown có thể không chạy]
    E --> G[Kiểm tra không còn row thuộc owner]
    F --> H[Job sau tìm orphan bằng runId]
    H --> I[Report và cleanup theo chính sách]
~~~

Nếu hệ thống sử dụng Testcontainers **reusable containers**, cần hiểu cơ chế reuse và cleanup khác vòng đời mặc định. Một môi trường developer dùng lại database để tăng tốc có thể hữu ích, nhưng không nên áp dụng mặc nhiên cho CI nơi các job cần cách ly dữ liệu.

## 12. Quét dữ liệu mồ côi sau lần chạy lỗi

Giả sử mọi fixture customer có email prefix `it-<runId>-...` và mọi request mang `request_key` tương ứng. Sau khi một CI job thất bại mà teardown không thực thi, ta có thể **chỉ đọc** trong đúng môi trường test:

~~~sql
-- :prefix lấy từ log của run bị ngắt, ví dụ 'it-run-482-'.
select id, email
from customers
where email like :prefix || '%';

select id, request_key, status
from orders
where request_key like :prefix || '%';
~~~

Hạn chế của cách dùng `LIKE`: ký tự `%` và `_` trong prefix là wildcard; cần escape nếu giá trị có thể chứa chúng. Thực tế, một cột `test_run_id` trong database **dành riêng cho test**, hoặc registry ánh xạ run ID đến các bản ghi sở hữu, có thể đáng tin hơn. Không tùy tiện thêm cột này vào schema production chỉ để chiều theo tiện ích kiểm thử.

Một job có thể chết **sau insert customer nhưng trước khi gọi POST**, khi đó không có order/request key nào để truy ngược. Vì vậy, registry/log owner phải chứa thông tin parent fixture, không chỉ order ID nhận từ API.

### 12.1. Quy trình xử lý orphan an toàn

1. Xác định chính xác database test, run ID và tình trạng job đã kết thúc; tránh quét nhầm môi trường production.
2. Kiểm tra có job khác vẫn đang sở hữu những bản ghi cùng prefix không.
3. Truy vấn và lưu lại snapshot có giới hạn: số lượng record, ID, status, correlation ID; không ghi token hoặc thông tin nhạy cảm.
4. Xác nhận dữ liệu thực sự mồ côi (không phải fixture còn đang phục vụ một bài test chậm).
5. Cleanup đúng owner, xóa child trước parent, hoặc hủy schema/database của job.
6. Kiểm tra lại sau cleanup; nếu còn rác hoặc cleanup fail, báo lỗi rõ thay vì đánh dấu PASS.

Một rule TTL theo thời gian có thể hỗ trợ nhưng **không thay thế ownership**. Không xóa mọi row cũ hơn một khoảng cố định nếu job dài vẫn đang chạy hoặc runner song song chia sẻ database.

### 12.2. Đánh đổi giữa làm sạch và giữ bằng chứng

Nếu luôn xóa sạch ngay cả khi test FAIL, có thể mất thông tin debug. Giải pháp là thu snapshot của **phần thuộc test** vào artifact log, hoặc chạy trong DB/container cô lập cho phép tạm giữ snapshot rồi hủy toàn bộ hạ tầng sau khi điều tra. Không giữ dữ liệu lỗi không thời hạn trong database CI dùng chung.

## 13. Outbox, Kafka và dữ liệu ngoài PostgreSQL

Một integration test có broker hoặc consumer phải định nghĩa “dữ liệu còn lại” **trên từng hệ thống**:

| Thành phần | Điều có thể còn | Điểm quan sát | Cách cô lập/dọn |
|---|---|---|---|
| PostgreSQL | Order, item, outbox, fixture | SQL theo ID/key | Transaction đúng, cleanup theo FK |
| Kafka | Event đã publish hoặc event trùng | Consumer test theo topic/group/offset/eventId | Topic/group riêng, retention phù hợp, idempotent consumer |
| Payment DB | Payment do consumer đã commit | Query theo orderId/eventId | Database test riêng hoặc cleanup tương ứng |
| Cache/Redis | Key mang dữ liệu thử nghiệm | Query đúng namespace/key | Xóa key thuộc owner, không `FLUSHALL` môi trường chung |
| HTTP provider ngoài | Reservation, thanh toán, webhook | API kiểm tra/contract hoặc stub logs | Stub/sandbox, hoặc thao tác bù được thiết kế |

**Rollback PostgreSQL không thu hồi Kafka message.** Nếu application publish message trước commit, broker có thể nhận event dù transaction database rollback sau đó. Transactional outbox giúp giảm dual-write không nhất quán bằng cách ghi event vào cùng DB transaction với order rồi publish sau commit. Tuy nhiên outbox không tự bảo đảm consumer chỉ nhận một lần; cần `eventId` và idempotency.

### 13.1. Negative assertion đối với bất đồng bộ

Khi kiểm tra “không có payment” sau lỗi, một câu query ngay lập tức có thể trả `0` dù consumer vẫn sẽ ghi payment muộn hơn. Vì vậy:

- Xác định rõ mốc nghiệp vụ/consumer đã **xử lý xong** (ack, trạng thái processing, DLQ, hoặc một tín hiệu hoàn tất có thể quan sát).
- Đặt timeout hữu hạn cho việc chờ mốc hoàn tất.
- Kiểm tra trạng thái cuối sau mốc đó, không dựa vào `Thread.sleep` cố định.
- Nếu không có tín hiệu hoàn tất, kết luận phải được giới hạn theo khoảng quan sát và chính sách hệ thống, không tuyên bố “sẽ không bao giờ có payment”.

~~~java
// Pseudocode: paymentProbe là helper cần do dự án triển khai.
await().atMost(Duration.ofSeconds(10)).untilAsserted(() -> {
    var payment = paymentProbe.findByOrderId(orderId);
    assertThat(payment.status()).isEqualTo("PENDING");
});
~~~

Đây là ví dụ **positive assertion** chờ payment xuất hiện. Với negative assertion, cần đồng bộ theo mốc hoàn tất, không thể thay bằng việc đợi ngắn rồi đếm bằng 0.

## 14. Xác định phạm vi cleanup cho từng loại integration test

| Loại bài test | Ranh giới được kiểm tra | Chiến lược dữ liệu phù hợp |
|---|---|---|
| Repository test | JPA/JDBC → PostgreSQL | Test-managed rollback khi đúng phạm vi; hoặc DB riêng |
| API–DB test | Controller → service → PostgreSQL | Fixture commit độc lập, negative assertion trước cleanup |
| Publisher test | Outbox → broker | Key/eventId riêng, broker Testcontainers, kiểm tra offset/topic |
| Consumer test | Broker → handler → payment DB | Data ownership ở downstream, đợi hiệu ứng nghiệp vụ |
| E2E nhiều service | Luồng xuyên dịch vụ | Môi trường cô lập và kế hoạch reset/compensation rõ |

Không bao test API/consumer cần kiểm chứng **after-commit** trong một transaction rollback của test rồi mặc định dữ liệu ngoài thread sẽ tự biến mất. Khi dùng Spring TestContext, `@Transactional` trên test có ngữ nghĩa khác với transaction được tạo bên trong HTTP server thread hoặc message listener.

### Checklist trước khi đưa vào CI

- [ ] Tạo và log run ID/correlation key **trước** khi seed dữ liệu.
- [ ] Trạng thái Given được xác minh; dữ liệu test chỉ thuộc một owner xác định.
- [ ] Sau lỗi nghiệp vụ, assert không có dữ liệu commit sai **trước khi cleanup**.
- [ ] Negative assertion dùng kết nối/transaction độc lập đúng thời điểm.
- [ ] `@AfterEach` hoặc `finally` cleanup theo FK và chỉ dữ liệu của test.
- [ ] Cleanup thất bại thì báo FAIL, không nuốt exception.
- [ ] Test chạy song song không dùng cùng email/request key hoặc cleanup toàn bảng.
- [ ] Có phương án runner kill: database/schema riêng hoặc orphan scan theo run ID.
- [ ] Outbox, Kafka, payment/cache/HTTP side effects được đánh giá theo ranh giới riêng.
- [ ] Test có thông tin chẩn đoán đủ để tìm dữ liệu dư, nhưng không log bí mật.
- [ ] Kiểm chứng độc lập, chạy lại và chạy trong CI không phụ thuộc dữ liệu test trước.

## 15. Bài tập thực hành

**Bối cảnh:** một hệ thống thanh toán có bảng `customers`, `orders`, `payments`, `payment_attempts` và `outbox_events`. Test:

1. Seed customer và order rồi commit để chuẩn bị Given.
2. Gửi `POST /payments` với idempotency key riêng.
3. HTTP gateway trả timeout **sau khi service ghi nháp payment attempt**.
4. Assertion của test thất bại vì API không trả mã đúng hợp đồng.
5. Runner CI bị hủy trước `@AfterEach`.

**Nhiệm vụ:** xác định dữ liệu nào được phép còn trước cleanup, dữ liệu nào phải rollback khi service lỗi, thứ tự dọn theo FK, cùng cách tìm orphan khi không có teardown. Hãy xem xét thêm trường hợp gateway đã tạo giao dịch bên ngoài nhưng ứng dụng không nhận được response.

**Gợi ý trả lời:** Customer/order Given đã commit vẫn còn nếu database được giữ lại. Payment và payment attempt chỉ rollback nếu chúng thuộc cùng transaction service chưa commit; HTTP timeout **không chứng minh** rollback đã xảy ra. Outbox đã commit, event đã publish và giao dịch ở gateway phải quan sát riêng. Cleanup theo phụ thuộc từ child đến parent, ví dụ `payment_attempts → payments → orders → customers`, đồng thời xử lý outbox theo FK thực. Với runner bị kill, cần database riêng theo job hoặc orphan scan dựa vào run ID/correlation ID đã log trước seed; gateway phải dùng sandbox hoặc thao tác bù, không thể “dọn” bằng xóa row local.

## 16. Tổng kết

Kiểm tra dữ liệu còn lại sau khi test lỗi giữa chừng đòi hỏi **hai trách nhiệm độc lập**: chứng minh ứng dụng không commit trạng thái sai khi nghiệp vụ thất bại và bảo đảm fixture không làm ô nhiễm các lần chạy test khác. Hãy tạo khóa sở hữu trước khi seed, quan sát trạng thái nghiệp vụ trước cleanup, đặt transaction đúng ranh giới và dọn theo khóa ngoại. Đồng thời, phải chuẩn bị phương án khi `@AfterEach` không thể chạy vì JVM/CI bị ngắt và kiểm tra side effect ngoài PostgreSQL theo correlation ID. Cách kết hợp JUnit, Spring TestContext, PostgreSQL Testcontainers, fixture và CI có cô lập sẽ giúp phát hiện lỗi rollback, outbox và dữ liệu mồ côi một cách đáng tin cậy.
