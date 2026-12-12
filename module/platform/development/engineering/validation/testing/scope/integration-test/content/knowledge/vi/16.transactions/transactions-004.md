# HTTP request, thread mới hoặc xử lý nền ngoài transaction của test

> **Chương:** Giao dịch  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`  
> **Định hướng:** Học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài. Thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu nhằm tạo bộ test ổn định trong CI.

Một integration test có annotation `@Transactional` thường được Spring TestContext **tự rollback khi test kết thúc**. Nhưng một HTTP request đi vào embedded server qua socket, một công việc chạy bằng `@Async`, một `@Scheduled` job hoặc Kafka listener có thể sử dụng **thread khác và transaction khác**. Dữ liệu do các thành phần đó đã commit **không tự bị rollback** cùng transaction của JUnit.

Đây là một trong những nguyên nhân gây test “xanh khi chạy riêng, đỏ khi chạy cả suite”: fixture được tạo nhưng server không thấy, dữ liệu cũ còn sót sau test, hoặc assertion chạy trước khi worker nền kết thúc.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **test-managed transaction**, **Spring-managed application transaction** và transaction được mở **bằng chương trình**.
2. Giải thích vì sao transaction context của Spring thường gắn với **thread**, không tự truyền tới HTTP server thread, executor hoặc listener.
3. Phân biệt `MockMvc` chạy **đồng bộ trong test thread** với `TestRestTemplate` gọi `@SpringBootTest(RANDOM_PORT)` qua socket.
4. Thiết kế fixture đã commit để request hoặc worker nền nhìn thấy; kiểm tra side effect bằng kết nối/transaction độc lập.
5. Viết JUnit 5 + Spring TestContext + PostgreSQL Testcontainers để xác minh dữ liệu do HTTP request commit vẫn còn sau test transaction rollback.
6. Phân tích `@Async`, `@TransactionalEventListener`, `@Scheduled`, message listener và transaction propagation.
7. Thực hiện synchronization, polling, timeout, cleanup và idempotency đúng cách khi kiểm thử background processing.
8. Giới hạn kết luận của bài test: một HTTP `201` không tự chứng minh Kafka consumer xong, còn một transaction test rollback không chứng minh tính nguyên tử của các tác dụng phụ ngoài database.

## 1. Ba chủ thể có thể mở transaction

Giả sử một Orders API gọi service, ghi order và outbox lên PostgreSQL, sau đó publisher gửi event tới Kafka.

```mermaid
flowchart LR
    J["JUnit test thread"] -->|"HTTP client"| H["Spring Boot server thread"]
    H --> S["OrderService @Transactional"]
    S --> DB[("PostgreSQL")]
    DB -.-> W["Outbox worker / listener thread"]
    W --> K[("Kafka")]
    J -.->|"JdbcTemplate trong test"| DB
```

Các transaction có thể phát sinh:

| Chủ thể | Ai khởi tạo? | Gắn với gì? | Ai commit/rollback? |
|---|---|---|---|
| **Test-managed** | Spring TestContext khi test được cấu hình `@Transactional` | Thường là JUnit test thread | Framework rollback mặc định khi test kết thúc, trừ khi cấu hình commit |
| **Application-managed** | Spring transaction interceptor khi gọi service được proxy quản lý | Thread thực thi lời gọi, transaction manager tương ứng | Interceptor commit khi method hoàn tất bình thường hoặc rollback theo quy tắc |
| **Programmatic** | Code dùng `TransactionTemplate` / `PlatformTransactionManager` | Scope được code tạo ra | Code/transaction template quyết định commit hoặc rollback |
| **Database transaction trực tiếp** | JDBC `setAutoCommit(false)`/SQL `BEGIN` | Database connection cụ thể | `commit()`/`rollback()` trên connection |

**Điểm mấu chốt:** hai phương thức cùng có `@Transactional` **không có nghĩa chúng tham gia cùng một transaction** nếu được chạy trên các threads khác nhau, hoặc nếu propagation chủ động tạo giao dịch mới.

### Transaction không đồng nghĩa “mọi side effect của test”

Rollback PostgreSQL không đảo ngược một HTTP request đã gửi tới hệ thống ngoài, một email đã gửi, một Kafka record đã được broker nhận hoặc một file đã ghi ra đĩa. Ngay cả khi code nghiệp vụ phát sinh các tác dụng phụ đó trong khoảng thời gian một transaction DB đang mở, chúng vẫn có **commit/ack boundary riêng**.

Để kiểm chứng tính nhất quán liên hệ giữa DB và messaging, thường cần outbox, idempotency và các integration tests quan sát rõ từng boundary; không dựa vào một rollback annotation bao trùm mọi thành phần.

## 2. Vòng đời transaction của một JUnit test trong Spring TestContext

Với Spring TestContext Framework, ví dụ:

```java
@SpringBootTest
@Transactional
class OrderRepositoryIT {

    @Autowired OrderRepository repository;

    @Test
    void savesAnOrder() {
        repository.save(OrderEntity.example());
        // Test-managed transaction thường sẽ rollback khi test kết thúc.
    }
}
```

Mô tả hành vi thông thường:

1. Spring TestContext tạo một **test-managed transaction** trước khi chạy test method.
2. `@BeforeEach` và `@AfterEach` thông thường thực thi trong phạm vi transaction của test theo cơ chế Spring TestContext và JUnit lifecycle tương ứng.
3. Repository/JDBC thao tác trong cùng thread, với transaction manager phù hợp, có thể **tham gia transaction đó**.
4. Sau test, Spring TestContext **rollback mặc định** transaction do framework quản lý.

Đừng suy từ `@SpringBootTest` rằng luôn có rollback: **không có `@Transactional` phù hợp thì mặc định không có test-managed transaction**. Spring Boot không tự bọc mọi test method trong một transaction.

### Các trường hợp cần đọc kỹ

- `@Rollback(false)` hoặc `@Commit` thay hành vi kết thúc test-managed transaction thành **commit**; không dùng đại trà nếu test phải cô lập.
- `@BeforeTransaction` và `@AfterTransaction` được dùng để setup/check **ngoài** test-managed transaction, thích hợp để kiểm chứng trạng thái committed và cleanup theo đúng lifecycle.
- `@BeforeAll`/`@AfterAll` thường không tự được thực thi trong test-managed transaction của từng method.
- Khi test gọi `TestTransaction`, có thể chủ động flag commit/rollback, kết thúc và bắt đầu lại transaction trong **test thread**.
- Nếu service dùng `REQUIRES_NEW`, `NOT_SUPPORTED` hoặc công việc chạy ở thread khác, code có thể **không ở trong transaction đang được test quản lý** dù caller được đánh dấu `@Transactional`.
- Việc rollback/commit tùy thuộc transaction manager và resource đang sử dụng. Một JPA transaction trên datasource A không tự quản lý message broker hay datasource B.

### Transaction propagation dễ gây nhầm

| Propagation | Khi được gọi trong test transaction hiện có | Hệ quả cho test |
|---|---|---|
| `REQUIRED` (thường mặc định) | Tham gia transaction hiện có nếu dùng cùng manager/thread | Có thể bị rollback theo test |
| `REQUIRES_NEW` | Tạm treo transaction hiện có và mở transaction mới | Transaction mới **có thể commit độc lập** |
| `NOT_SUPPORTED` | Chạy không trong transaction, tạm treo transaction caller | Lệnh JDBC có thể auto-commit tùy cấu hình |
| `SUPPORTS` | Tham gia nếu đã có transaction; không tự mở khi chưa có | Hành vi khác nhau giữa test và request thật |
| `MANDATORY` | Đòi transaction đang tồn tại | Có thể PASS khi test có `@Transactional` nhưng FAIL ở entry point không có transaction |

Nếu kết luận về rollback là mục tiêu, kiểm tra **transaction thực tế và propagation** thay vì chỉ kiểm tra sự hiện diện của annotation.

## 3. Spring transaction gắn với thread như thế nào?

Trong mô hình **imperative** dùng `PlatformTransactionManager`, Spring thường gắn thông tin transaction/resources vào thread hiện tại (thông qua cơ chế tương tự `TransactionSynchronizationManager`). Khi luồng thực thi chuyển sang một thread mới, **không có quy tắc tự động sao chép transaction** sang thread đó.

```text
Test thread J
  ├─ BEGIN test transaction TX-J
  ├─ INSERT fixture (chưa commit)
  ├─ submit async task ───────────────> Worker thread W
  │                                      ├─ không tự nhận TX-J
  │                                      ├─ mở connection/transaction khác
  │                                      └─ không thấy fixture chưa commit
  ├─ assert trong TX-J: thấy fixture
  └─ ROLLBACK TX-J
```

**Điều có thể xảy ra ở PostgreSQL `READ COMMITTED`:** thread J nhìn thấy row do chính transaction của nó vừa insert, trong khi W dùng connection riêng **không nhìn thấy** row chưa commit. Worker có thể trả “not found”, tạo lỗi foreign key hoặc chỉ chạy mà không xử lý gì.

Không nên truyền cùng một JDBC `Connection` hoặc một JPA `EntityManager` từ test thread sang worker để “chia sẻ transaction”. Các tài nguyên đó có lifecycle và yêu cầu thread-safety riêng; cách này không mô phỏng application architecture đúng.

### Ngoại lệ cần phân biệt

Trong ứng dụng reactive dùng Reactor và `ReactiveTransactionManager`, transaction context có thể truyền qua **Reactor context** chứ không theo đúng mô hình ThreadLocal imperative. Bài này tập trung vào Spring MVC, JDBC/JPA, `@Transactional` imperative và executor; không áp dụng quy tắc thread ở trên một cách máy móc cho reactive flows.

## 4. `MockMvc` và HTTP qua `RANDOM_PORT` là hai đường khác nhau

Một sự nhầm lẫn rất phổ biến là mọi request được tạo từ JUnit đều chạy ở thread khác. Thực tế **đường thực thi của công cụ test quyết định**.

| Cách gọi | Request chạy ở đâu? | Có thể tham gia test transaction? | Điều chưa tự chứng minh |
|---|---|---|---|
| `new OrderController(...).create(...)` | Gọi Java trực tiếp trong test thread | Có, nếu collaborator dùng cùng transaction context | Không có Spring MVC routing/filter/serialization |
| `MockMvc.perform(...)` đồng bộ | Thường trong test thread, qua MVC stack in-process | **Có thể**, nếu dùng cùng manager và propagation `REQUIRED` | TCP/server socket, background worker khác thread |
| `@SpringBootTest` + `@AutoConfigureMockMvc` | Full context hơn nhưng `MockMvc` vẫn in-process | **Có thể** ở request đồng bộ | HTTP socket, commit boundary thực của server thread |
| `@SpringBootTest(RANDOM_PORT)` + `TestRestTemplate` | Embedded server xử lý request qua thread riêng | **Không tự tham gia** test-managed transaction | Kafka/DB provider khác nếu bị thay hoặc không chạy |
| `WebTestClient` bind vào context | In-process reactive web path theo cấu hình | Không nên suy theo quy tắc `MockMvc` imperative | Network socket nếu không dùng live server |

### Với `MockMvc`, transaction rollback đôi khi che mất lỗi

```java
@SpringBootTest
@AutoConfigureMockMvc
@Transactional
class InProcessOrderTest {
    @Autowired MockMvc mvc;

    @Test
    void acceptsAnOrder() throws Exception {
        mvc.perform(post("/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"requestId":"it-001","sku":"BOOK-001","quantity":1}
                    """))
            .andExpect(status().isCreated());
        // Nếu controller -> service REQUIRED chạy đồng bộ cùng thread,
        // service có thể tham gia test transaction TX-J.
        // Rollback mặc định chưa chứng minh order đã COMMIT như HTTP thật.
    }
}
```

Đoạn test là ví dụ cấu trúc: cần imports MockMvc/MediaType/static request builders, controller/service, fixture và config thực. Khi JUnit mở transaction cho test, logic `REQUIRED` cùng thread có thể tham gia transaction đang mở; `@TransactionalEventListener(AFTER_COMMIT)` **chưa chắc được kích hoạt** vì test rollback, và các commit-time validations có thể chưa chạy.

### Với `MockMvc`, không phải mọi xử lý đều cùng thread

Nếu Spring MVC chuyển sang asynchronous request handling, `Callable`/`DeferredResult`/executor được kích hoạt, hoặc controller phát job `@Async`, phần công việc đó có thể chạy thread khác. `MockMvc` vẫn không đồng nghĩa “mọi hoạt động request đều chia sẻ TX-J”. Cần kiểm tra điểm chuyển thread và cách test chờ async result (`asyncDispatch` khi thích hợp).

## 5. HTTP thực qua embedded server: rollback không đi ngược qua socket

Một test `@SpringBootTest(RANDOM_PORT)` gọi API bằng `TestRestTemplate`:

```mermaid
sequenceDiagram
    participant J as JUnit thread
    participant HTTP as Spring Boot server thread
    participant DB as PostgreSQL
    J->>J: BEGIN TX-J (nếu test @Transactional)
    J->>HTTP: POST /orders qua TCP
    HTTP->>DB: BEGIN TX-S trong OrderService
    HTTP->>DB: INSERT orders + outbox
    DB-->>HTTP: COMMIT TX-S
    HTTP-->>J: 201 Created
    J->>DB: SELECT order theo requestId
    J->>J: ROLLBACK TX-J
    Note over J,DB: TX-J rollback không đảo ngược TX-S đã commit
```

### Hai lỗi trái ngược

**Lỗi A — Fixture server không nhìn thấy:** test có `@Transactional`, insert product bằng `JdbcTemplate` trong TX-J nhưng chưa commit, sau đó gọi HTTP. Server thread mở connection khác nên không thấy product; API trả `404` hoặc lỗi foreign key.

**Lỗi B — Cleanup không xóa dữ liệu:** test gọi HTTP tạo order trong TX-S (đã commit), rồi trông chờ rollback TX-J để dọn order. Test sau gặp duplicate `requestId`, số row sai hoặc nhìn thấy event còn tồn.

Lời giải không phải tăng isolation hoặc timeout theo cảm giác; trước hết phải xác định **transaction owner** của từng thao tác.

### Câu khẳng định đúng sau khi test

- Test chỉ assert `201`: chứng minh HTTP endpoint phản hồi như kỳ vọng trong setup, chưa chắc persistence đúng.
- Test query PostgreSQL bằng connection độc lập sau request: có thể chứng minh row đã được commit và visible sau request, nếu service/repository thật.
- Test thấy một outbox row: chứng minh outbox được ghi, **không tự chứng minh Kafka broker đã nhận event**.
- Test gửi request gây lỗi trong DB transaction và sau đó không thấy order/outbox: có bằng chứng rollback cho failure path đó.

## 6. Kiểu dữ liệu và fixture của ví dụ Orders

Các ví dụ sau dùng ứng dụng minh họa, **không giả định repository thực tế đã có những class hoặc bảng này**:

```text
POST /orders
  body: { "requestId": "...", "sku": "...", "quantity": 1 }
  success: 201 { "orderId": "<UUID>" }

products(sku PRIMARY KEY, status)
orders(id UUID PRIMARY KEY, request_id UNIQUE, sku, quantity)
outbox_events(id, aggregate_id UUID, event_type, payload, status)
```

Luồng xử lý giả định:

1. `OrderService` kiểm tra SKU hợp lệ, business validation và idempotency.
2. Trong một transaction, ghi `orders` rồi `outbox_events`.
3. Commit DB **trước khi** trả success hoặc theo hợp đồng đồng bộ tương đương.
4. Publisher nền có thể đọc outbox và gửi `OrderCreated` đến Kafka.

Không được chỉ dựa trên bảng tên để khẳng định code tồn tại: điều kiện chạy thực tế là dự án có Spring Boot app, migration, JUnit Jupiter, Spring Boot Test/JDBC, AssertJ, PostgreSQL JDBC driver và Testcontainers. Trong bài học này, code là **minh họa để tùy chỉnh**, không phải kết quả build/test của repository.

## 7. Ví dụ JUnit: HTTP commit vẫn tồn tại sau test rollback

Bài test sau **cố ý** mở test-managed transaction để thể hiện ranh giới. `@BeforeTransaction` seed product ở ngoài TX-J, test gửi HTTP tới server thật, rồi `@AfterTransaction` kiểm tra sau khi Spring đã rollback TX-J. **Với integration test HTTP thông thường, không nhất thiết phải đặt `@Transactional` trên test**; mẫu này dành riêng để chứng minh transaction ownership.

```java
import com.fasterxml.jackson.databind.JsonNode;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.context.transaction.AfterTransaction;
import org.springframework.test.context.transaction.BeforeTransaction;
import org.springframework.transaction.annotation.Transactional;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import java.util.Map;
import java.util.UUID;
import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class HttpCommitOutsideTestTransactionIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_it")
            .withUsername("it")
            .withPassword("it");

    @DynamicPropertySource
    static void datasource(DynamicPropertyRegistry props) {
        props.add("spring.datasource.url", postgres::getJdbcUrl);
        props.add("spring.datasource.username", postgres::getUsername);
        props.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;

    String requestId;
    String sku;
    UUID orderId;

    @BeforeTransaction
    void seedOutsideTestTransaction() {
        String suffix = UUID.randomUUID().toString();
        requestId = "it-" + suffix;
        sku = "BOOK-" + suffix;
        jdbc.update(
            "INSERT INTO products(sku, status) VALUES (?, ?)",
            sku, "ACTIVE");
        // Câu INSERT auto-commit khi không có transaction khác;
        // HTTP server thread sẽ đọc được fixture đã commit.
    }

    @Test
    @Transactional
    void postOrderCommitsInItsOwnServerTransaction() {
        ResponseEntity<JsonNode> response = http.postForEntity(
            "/orders",
            Map.of("requestId", requestId,
                   "sku", sku, "quantity", 1),
            JsonNode.class);

        assertThat(response.getStatusCode())
            .isEqualTo(HttpStatus.CREATED);
        assertThat(response.getBody()).isNotNull();
        orderId = UUID.fromString(
            response.getBody().path("orderId").asText());

        // Test thread hiện vẫn trong TX-J.
        // Tuyệt đối không kết luận TX-J sở hữu commit của server.
    }

    @AfterTransaction
    void verifyAfterTestRollbackAndCleanUp() {
        if (requestId == null) return;

        try {
            if (orderId != null) {
                Long orders = jdbc.queryForObject(
                    "SELECT COUNT(*) FROM orders " +
                    "WHERE id = ? AND request_id = ?",
                    Long.class, orderId, requestId);
                Long outbox = jdbc.queryForObject(
                    "SELECT COUNT(*) FROM outbox_events " +
                    "WHERE aggregate_id = ? AND event_type = ?",
                    Long.class, orderId, "OrderCreated");

                // Spring đã rollback TX-J, nhưng TX-S từ HTTP
                // vẫn được commit nên dữ liệu vẫn tồn tại.
                assertThat(orders).isEqualTo(1L);
                assertThat(outbox).isEqualTo(1L);
            }
        } finally {
            // Cleanup ngoài TX-J, chỉ trong dữ liệu của scenario.
            jdbc.update(
                "DELETE FROM outbox_events WHERE aggregate_id IN " +
                "(SELECT id FROM orders WHERE request_id = ?)",
                requestId);
            jdbc.update(
                "DELETE FROM orders WHERE request_id = ?",
                requestId);
            jdbc.update("DELETE FROM products WHERE sku = ?", sku);
        }
    }
}
```

### Những giả định phải giữ khi áp dụng

- Bảng `products`, `orders`, `outbox_events` và contract `POST /orders` tồn tại theo ví dụ. Cần migration, JDBC driver và cấu hình service thật.
- Chọn test profile **không có publisher xóa hoặc chuyển outbox bất đồng bộ** trong lúc đo, hoặc thay oracle bằng trạng thái bền vững phù hợp với implementation. Bài test ở đây chỉ chứng minh HTTP → DB/outbox, chưa thử Kafka.
- `@BeforeTransaction` và `@AfterTransaction` được Spring TestContext gọi cho method test chạy với **test-managed transaction**. Chúng thực thi **ngoài** transaction đó.
- Với các câu `jdbc.update(...)` dùng auto-commit khi không có transaction, fixture có thể quan sát được qua connection khác. Nếu có proxy/transaction manager bổ sung hoặc infrastructure đặc biệt, phải kiểm tra setup thực sự commit.
- Cleanup giả định không có FK/row khác phụ thuộc order và không có worker đồng thời đang dùng dữ liệu scenario; dự án thực cần xóa theo thứ tự FK đầy đủ hoặc dùng database/container riêng.
- `@DirtiesContext` dùng ở đây để tránh tái sử dụng context có JDBC URL trỏ tới `@Container` static bị dừng sau class. Không nên lạm dụng với các contexts không gặp vấn đề lifecycle.

**Quan trọng:** `@AfterTransaction` ở trên kiểm tra persistence chỉ khi test method đã thu được `orderId`. Trong production-quality test, hãy đảm bảo failure path cũng thu thập bằng chứng và cleanup thích hợp; đừng lấy điều kiện `if (orderId != null)` làm cách bỏ qua assertion của một HTTP failure. Method test đã assert `201` và body trước đó, nên HTTP failure vẫn khiến JUnit FAIL.

### Phiên bản gọn hơn cho bài HTTP → DB thông thường

Trong đa số trường hợp không cần mở TX-J:

```java
@Test
void createOrderThroughHttp() {
    // Seed fixture qua JdbcTemplate, để auto-commit.
    // Gửi HTTP tới RANDOM_PORT, query PostgreSQL sau response.
    // Assert dữ liệu đã commit và cleanup theo requestId trong finally.
    // Không dùng @Transactional ở test method.
}
```

Cách này tránh nhầm lẫn giữa test rollback và server commit. Test ở mục 7 được giữ như **bài chứng minh ranh giới**, không phải công thức bắt buộc cho mọi HTTP IT.

## 8. Một tình huống ngược: fixture chưa commit làm HTTP fail

Code sau có vấn đề nếu toàn bộ setup và test cùng nằm trong test transaction:

```java
@Test
@Transactional
void wrongSetupForRealHttp() {
    jdbc.update(
        "INSERT INTO products(sku,status) VALUES (?,?)",
        "BOOK-NOT-COMMITTED", "ACTIVE");

    // Test thread nhìn thấy sản phẩm; HTTP server thread chưa chắc thấy.
    ResponseEntity<String> result = http.postForEntity(
        "/orders",
        Map.of("requestId", "id-1",
               "sku", "BOOK-NOT-COMMITTED",
               "quantity", 1),
        String.class);
}
```

Ở PostgreSQL với isolation thông thường, INSERT đang nằm trong TX-J chưa commit nên query ở TX-S **không thấy row**. Test này có thể thành công nếu vô tình dùng cơ sở dữ liệu hoặc cấu hình khác, nhưng đó không phải thiết kế ổn định.

### Bốn cách setup fixture đúng

1. Seed trong `@BeforeTransaction` (khi test có TX-J) để insert commit trước khi HTTP.
2. Không dùng test-managed transaction cho HTTP IT; dùng `JdbcTemplate` auto-commit trong `@BeforeEach` hoặc ngay trong test.
3. Dùng `TransactionTemplate` mở và commit một transaction **riêng** trước request.
4. Dùng `@Sql` với cấu hình transaction mode `ISOLATED` **khi phù hợp với Spring TestContext và transaction manager của dự án**; kiểm tra script thực sự chạy và commit trước request.

Không sử dụng một global fixture chung dễ trùng key chỉ để tránh transaction setup. Với các tests chạy song song, dùng SKU/request ID riêng và cô lập dữ liệu.

## 9. `TransactionTemplate`: commit fixture và cleanup có chủ đích

`TransactionTemplate` giúp tạo một transaction ngắn, có ranh giới rõ, không phụ thuộc vào annotation của test method.

```java
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

class FixtureWriter {
    private final JdbcTemplate jdbc;
    private final TransactionTemplate tx;

    FixtureWriter(JdbcTemplate jdbc, PlatformTransactionManager manager) {
        this.jdbc = jdbc;
        this.tx = new TransactionTemplate(manager);
    }

    void seedProduct(String sku) {
        tx.executeWithoutResult(status -> {
            jdbc.update(
                "INSERT INTO products(sku,status) VALUES (?,?)",
                sku, "ACTIVE");
        }); // Commit khi callback thành công và không có transaction ngoài.
    }
}
```

### Khi nào mẫu trên thực sự mở transaction mới?

`TransactionTemplate` mặc định dùng propagation `REQUIRED`. Nếu `seedProduct(...)` được gọi khi **đã có TX-J**, template có thể **tham gia TX-J** và cuối callback không tạo commit độc lập. Khi muốn fixture commit bất kể đang được gọi từ một test transaction, cấu hình:

```java
TransactionTemplate isolatedFixtureTx =
    new TransactionTemplate(transactionManager);
isolatedFixtureTx.setPropagationBehavior(
    TransactionDefinition.PROPAGATION_REQUIRES_NEW);

isolatedFixtureTx.executeWithoutResult(status -> {
    jdbc.update(
        "INSERT INTO products(sku,status) VALUES (?,?)",
        sku, "ACTIVE");
});
```

Lệnh `REQUIRES_NEW` tạm treo TX-J và commit một transaction mới khi callback thành công. Nhưng **cần hiểu ràng buộc FK/visibility**: nếu fixture mới phụ thuộc vào row chỉ vừa được insert trong TX-J chưa commit, transaction mới không nhìn thấy row đó. Đừng dùng `REQUIRES_NEW` để che một lịch setup dữ liệu sai.

### Cẩn trọng connection pool

Khi TX-J đang giữ một database connection và `REQUIRES_NEW` cần thêm connection, pool phải đủ tài nguyên. Nếu mọi test thread cùng giữ TX-J và chờ một connection cho transaction mới, pool exhaustion hoặc deadlock do chờ tài nguyên có thể xuất hiện. Điều đó củng cố lựa chọn **không bọc HTTP test bằng TX-J** khi không cần.

### `TestTransaction` dùng để điều khiển transaction do Spring TestContext tạo

`TestTransaction` hữu ích nếu một test đặc biệt cần tạo dữ liệu trong TX-J, **commit/rollback có chủ đích** rồi tiếp tục test:

```java
@Test
@Transactional
void commitFixtureBeforeRealHttp() {
    jdbc.update(
        "INSERT INTO products(sku,status) VALUES (?,?)",
        sku, "ACTIVE");

    TestTransaction.flagForCommit();
    TestTransaction.end();  // Kết thúc TX-J và commit fixture.

    // Ở đây gửi HTTP; server đọc được product đã commit.
    // Có thể TestTransaction.start() để bắt đầu test-managed TX mới
    // nếu có lý do rõ ràng, nhưng nó không sở hữu TX server.
}
```

Cần import `org.springframework.test.context.transaction.TestTransaction`. Test này cũng yêu cầu `sku` được khởi tạo độc lập và hạ tầng phù hợp; code là snippet giải thích hành vi. `TestTransaction` chỉ điều khiển **test-managed transaction của thread hiện tại**, không kết thúc transaction của HTTP server hoặc worker thread.

## 10. `@Sql` fixture và thời điểm commit

Một số test dùng:

```java
@Sql(
    scripts = "/sql/seed-products.sql",
    config = @SqlConfig(
        transactionMode = SqlConfig.TransactionMode.ISOLATED))
@Test
@Transactional
void requestSeesCommittedFixture() {
    // HTTP request qua RANDOM_PORT ...
}
```

Với cấu hình phù hợp, `ISOLATED` yêu cầu `SqlScriptsTestExecutionListener` chạy SQL script trong **transaction riêng được commit** sau khi script hoàn tất; đó là một lựa chọn để setup fixture được HTTP server thread nhìn thấy. Mặc định của `@Sql` không nên được suy ra như một commit độc lập khi nó đang tham gia test transaction.

**Không lạm dụng script global:** script seed một SKU cố định trong DB chung có thể gây unique conflict ở lần chạy lại. Nếu dữ liệu phải dynamic per scenario, `@BeforeTransaction`/`TransactionTemplate` với ID sinh mới thường dễ cô lập hơn.

Khi có nhiều scripts trước/sau test, cần xác định rõ thời điểm chạy (`BEFORE_TEST_METHOD`/`AFTER_TEST_METHOD`), transaction mode và thứ tự FK. `@Sql` không tự làm sạch Kafka topics, external HTTP stubs hay file output.

## 11. Thread mới không kế thừa TX-J: một thí nghiệm nhỏ

Để **quan sát** sự khác biệt transaction thay vì chỉ nói về nó, tạo một row trong test-managed transaction chưa commit, rồi đọc từ một worker thread sử dụng `JdbcTemplate`. Với PostgreSQL mặc định `READ COMMITTED`, worker không thấy row chưa commit của test thread.

```java
import java.util.UUID;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

@Test
@Transactional
void workerThreadCannotSeeUncommittedTestFixture()
        throws Exception {
    String id = "fixture-" + UUID.randomUUID();
    jdbc.update(
        "INSERT INTO demo_fixture(id) VALUES (?)", id);

    // Chính test thread nhìn thấy bản ghi chưa commit của mình.
    Long inTest = jdbc.queryForObject(
        "SELECT COUNT(*) FROM demo_fixture WHERE id = ?",
        Long.class, id);
    assertThat(inTest).isEqualTo(1L);

    ExecutorService executor = Executors.newSingleThreadExecutor();
    try {
        Future<Long> otherThread = executor.submit(() ->
            jdbc.queryForObject(
                "SELECT COUNT(*) FROM demo_fixture WHERE id = ?",
                Long.class, id));

        Long externallyVisible = otherThread.get(10, TimeUnit.SECONDS);
        assertThat(externallyVisible).isZero();
    } finally {
        executor.shutdownNow();
    }
}
```

**Điều kiện:** PostgreSQL thật, bảng `demo_fixture(id PRIMARY KEY)` được tạo sẵn bằng migration/setup đã commit, test-managed transaction được Spring kích hoạt, pool có ít nhất hai kết nối khả dụng và worker sử dụng database/transaction manager phù hợp. Đây là snippet tích hợp vào một test class có `JdbcTemplate`, không phải source file Java hoàn chỉnh.

### Diễn giải test

- Trong test thread, JDBC query tham gia TX-J nên nhìn thấy INSERT của chính TX-J.
- Trong worker thread, Spring transaction context của TX-J **không được truyền qua executor**; database connection khác không nhìn thấy row chưa commit.
- Khi test kết thúc, TX-J rollback và row cũng không còn đối với các connections khác.
- Timeout hữu hạn trên `Future.get` giúp tránh CI treo nếu pool không cấp được connection.

**Không nên** sửa test để worker nhìn thấy fixture bằng cách cho worker dùng cùng `Connection` của test thread. Khi nghiệp vụ thực phải chạy nền, fixture cần commit trước hoặc transaction của worker phải được thiết kế theo dữ liệu đã commit.

### Pool size là tiền điều kiện quan trọng

Nếu test thread giữ connection TX-J trong lúc chờ worker và pool chỉ có **một** connection, worker không thể mượn connection mới cho đến khi TX-J kết thúc. Test treo/chạm timeout mà không hề đi tới vấn đề snapshot. Với test concurrency, kiểm tra pool size, thời gian chờ connection và cách mỗi worker sở hữu transaction riêng.

## 12. `@Async`: transaction không đi theo lời gọi qua executor

Một application service có thể tạo order rồi yêu cầu background worker cập nhật read model hoặc gửi notification:

```java
@Service
class OrderService {
    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    @Transactional
    public UUID create(CreateOrderCommand command) {
        Order order = orders.save(Order.from(command));
        events.publishEvent(new OrderCreatedInDb(order.getId()));
        return order.getId();
    }
}
```

Nếu một listener gọi worker `@Async` ngay khi event được publish **trước commit**, worker có thể chạy rất sớm và query database khi order **chưa visible**. Độ trễ vài millisecond trên laptop không phải hợp đồng bảo đảm.

### Sai lầm: publish công việc nền ngay giữa transaction

```text
T1 (OrderService): BEGIN
T1: INSERT orders (chưa commit)
T1: submit async job --------------------> T2 worker
                                           T2: SELECT order -> not found
T1: COMMIT
```

Tại PostgreSQL `READ COMMITTED`, worker dùng connection riêng chưa đọc được row chưa commit. Nếu worker phát event tới Kafka ngay, event có thể đến consumer **trước khi DB commit**, và nếu T1 sau đó rollback, consumer có thể nhận event về một order không tồn tại.

### Đúng hơn khi mục tiêu là hành động sau commit

Một giải pháp trong cùng process là dùng `@TransactionalEventListener(phase = AFTER_COMMIT)` để bắt đầu công việc **sau khi transaction nguồn commit**:

```java
record OrderCreatedInDb(UUID orderId) {}

@Component
class OrderAfterCommitListener {
    private final ProjectionDispatcher dispatcher;

    OrderAfterCommitListener(ProjectionDispatcher dispatcher) {
        this.dispatcher = dispatcher;
    }

    @TransactionalEventListener(
        phase = TransactionPhase.AFTER_COMMIT)
    public void onOrderCommitted(OrderCreatedInDb event) {
        dispatcher.schedule(event.orderId());
    }
}

@Service
class ProjectionDispatcher {
    private final ProjectionWriter writer;

    ProjectionDispatcher(ProjectionWriter writer) {
        this.writer = writer;
    }

    @Async("projectionExecutor")
    public void schedule(UUID orderId) {
        writer.writeProjection(orderId);
    }
}

@Service
class ProjectionWriter {
    @Transactional
    public void writeProjection(UUID orderId) {
        // Đọc orders đã commit, ghi projection ở transaction mới.
    }
}
```

**Điều kiện mẫu:** có imports phù hợp cho Spring events, `@Async`, `@Transactional`, `@Service`, `@Component`, transaction phase và một executor bean tên `projectionExecutor`. Spring phải bật asynchronous method execution (ví dụ `@EnableAsync` theo cấu hình). Đây là mô hình minh họa, chưa phải code chạy được độc lập.

### Vì sao phân thành ba beans?

- `OrderService` có transaction DB sở hữu việc tạo order.
- `OrderAfterCommitListener` nhận notification **sau commit**, nhưng không đồng nghĩa nó đang ở một transaction mới để ghi DB.
- `ProjectionDispatcher` chuyển công việc sang executor; `@Async` phải được gọi qua Spring proxy để có hiệu lực theo proxy mode.
- `ProjectionWriter` là bean khác, để lời gọi `@Transactional` đi qua proxy và tạo transaction **trong worker thread**, thay vì dùng transaction cũ đã commit.

Với `@Async`, thread worker mới thường không có transaction của caller, nên `@Transactional(REQUIRED)` trên `ProjectionWriter` có thể mở một transaction mới. Nếu cần propagation rõ ràng, có thể chọn `REQUIRES_NEW` theo policy; đừng cho rằng tự gắn thêm nó luôn tốt hơn.

### Những giới hạn của event listener sau commit

1. Listener `AFTER_COMMIT` **không chạy khi transaction rollback**. Test `@Transactional` + `MockMvc` đồng bộ có thể rollback thay vì commit, làm listener không bao giờ kích hoạt.
2. Nếu listener không dùng `@Async`, callback sau commit có thể chạy **đồng bộ trong thread commit**, nhưng transaction nguồn đã hoàn tất về mặt commit.
3. Một số resources của transaction vừa commit có thể vẫn còn gắn thread trong giai đoạn after-completion. Nếu callback cần ghi database, hãy tạo **transaction độc lập phù hợp**, không giả định nó được commit như một phần transaction nguồn.
4. `AFTER_COMMIT` không bảo đảm công việc nền bền vững trước process crash: nếu app chết sau DB commit nhưng trước/sau khi enqueue trong process, job có thể mất. Với tác vụ cần độ tin cậy cao, dùng **transactional outbox/queue durable**.
5. Nếu method `@Transactional` bị gọi bằng **self-invocation** hoặc bean tự tạo bằng `new`, proxy advice có thể không kích hoạt; phải kiểm chứng wiring thật.

## 13. `@TransactionalEventListener` và các phase

Các phase thường gặp:

| Phase | Thời điểm tương đối với DB transaction | Kỳ vọng kiểm chứng |
|---|---|---|
| `BEFORE_COMMIT` | Trước khi commit | Logic có thể tham gia quá trình commit nhưng lỗi có thể làm transaction thất bại; không phù hợp tác dụng phụ không thể rollback |
| `AFTER_COMMIT` | Khi commit đã thành công | Phù hợp kích hoạt tác vụ hậu commit; cần kiểm tra delivery/lifecycle riêng |
| `AFTER_ROLLBACK` | Khi transaction đã rollback | Cleanup/telemetry compensating tùy thiết kế; không được giả định DB write thuộc transaction cũ vẫn commit |
| `AFTER_COMPLETION` | Sau khi transaction hoàn tất dù commit hay rollback | Logging/metrics hoặc cleanup theo hợp đồng |

`@TransactionalEventListener` mặc định gắn với transaction đang hoạt động; nếu publish event khi **không có transaction**, listener mặc định có thể **không được gọi**, trừ khi dùng `fallbackExecution = true` theo thiết kế. Việc bật fallback thay đổi semantics và nên được kiểm chứng riêng.

### Oracle cần tách thành hai phần

Với test tạo order qua HTTP:

1. **DB oracle:** request trả success, order/outbox đã commit trong PostgreSQL.
2. **Async oracle:** listener chạy sau commit và projection/notification thực sự có row tương ứng.

Chỉ assert DB row chưa đủ chứng minh hậu commit job xong; chỉ assert mock `verify(dispatcher).schedule(...)` chưa đủ chứng minh worker đã ghi projection. Chọn loại oracle theo ranh giới đang test.

## 14. `@Scheduled`, job nền, Spring Batch: không thuộc TX-J

Một `@Scheduled(fixedDelay = ...)` method thường chạy qua scheduler executor, không phải JUnit test thread. Nếu phương thức đó dùng service `@Transactional` qua proxy hoặc `TransactionTemplate`, nó có transaction của chính job, có thể commit **sau khi test kết thúc**.

```text
JUnit:
  seed job row, call HTTP, assert response, rollback TX-J, finish

Scheduler thread:
  wake up, SELECT queued jobs, run @Transactional service,
  UPDATE job status, COMMIT (thời điểm không cố định so với JUnit)
```

Nếu test không điều phối scheduler, những tình huống này rất dễ tạo flaky:

- Test đếm 1 outbox row nhưng publisher nền đã chuyển trạng thái hoặc xóa row.
- Test cleanup row khi job đang xử lý, gây foreign-key violation hoặc job fail.
- Worker dùng shared queue/job ID từ test trước.
- CI chậm khiến scheduler chạy thêm một vòng trong lúc test đang assert.

### Chiến lược kiểm thử worker nền

**Test A — Order transaction:** tắt/không khởi chạy scheduler **bằng property hoặc test configuration được ứng dụng hỗ trợ**, ghi order/outbox thật rồi assert DB. Kết luận đúng chỉ ở boundary HTTP → DB.

**Test B — Publisher/worker:** dựng row outbox đã commit, kích hoạt worker qua điểm vào phù hợp hoặc cho scheduler có kiểm soát chạy, quan sát broker/DB outcome. Kiểm tra retry, idempotency và failure policy.

**Test C — Full flow:** bật toàn chuỗi HTTP → outbox → publisher → broker → consumer; chờ end-state với timeout, rồi khẳng định đường liên thông đã thực sự diễn ra.

Không “tắt nền” trong full-flow test rồi tuyên bố đã kiểm tra event propagation. Ngược lại, không cần giữ scheduler luôn bật trong mọi bài kiểm tra JSON validation vì như thế chỉ thêm nhiễu ngoài phạm vi.

### Không tự dùng `@DirtiesContext` như công cụ xóa dữ liệu

`@DirtiesContext` đánh dấu Spring application context cần được tạo lại; nó **không rollback những row đã commit ở PostgreSQL**, không xóa Kafka topic và không đảo ngược email. Dù context mới, dữ liệu lưu bên ngoài vẫn có thể tồn tại.

## 15. Kafka listener, queue consumer và transaction riêng

Khi publisher gửi event `OrderCreated` tới Kafka, consumer thường chạy trên listener container thread. Transaction của HTTP request (hoặc test thread) **không tự đi theo event qua broker**.

```mermaid
sequenceDiagram
    participant J as JUnit / HTTP client
    participant S as Orders service
    participant DB as PostgreSQL
    participant P as Outbox publisher
    participant K as Kafka
    participant C as Consumer thread
    J->>S: POST /orders
    S->>DB: INSERT order + outbox; COMMIT
    S-->>J: 201 Created
    P->>DB: Đọc outbox đã commit
    P->>K: Publish OrderCreated
    K->>C: Deliver record
    C->>DB: BEGIN TX-C; ghi notification
    DB-->>C: COMMIT TX-C
    Note over J,C: J nhận 201 không đồng nghĩa TX-C đã commit
```

### Hai sự kiện “đã hoàn tất” khác nhau

- **Order API hoàn tất:** server đã hoàn thành phần synchronous của request, theo hợp đồng.
- **Consumer hoàn tất:** listener đã nhận event, deserialize, xử lý và commit side effect/ack phù hợp.

Không thể đo thành công consumer chỉ bằng việc HTTP trả `201` hoặc producer mock được gọi. Consumer có thể lỗi schema, retry, không được subscribe đúng topic hoặc bị dead-letter mà HTTP vẫn success.

### Ví dụ oracle chờ tác dụng phụ

```java
// Ví dụ trong test đã khởi động Kafka Testcontainers,
// publish OrderCreated tới broker và bật listener thật.
await().atMost(Duration.ofSeconds(15)).untilAsserted(() -> {
    Long n = jdbc.queryForObject(
        "SELECT COUNT(*) FROM notifications WHERE event_id = ?",
        Long.class, eventId);
    assertThat(n).isEqualTo(1L);
});
```

Đây là snippet cần Awaitility, `JdbcTemplate`, fixture/event ID và consumer thật. `Awaitility` đợi **trạng thái quan sát được**, không tự bảo đảm broker đúng khi record chưa được publish. Test phải kích hoạt luồng thực, có event key/topic/headers phù hợp, consumer group rõ ràng và log đủ để điều tra khi timeout.

### Message redelivery và idempotency

Với broker/consumer dùng cơ chế *at-least-once*, một record có thể được giao lại. Test cần:

1. Tạo `eventId` riêng cho scenario và publish record lần đầu.
2. Đợi side effect hoàn tất, ví dụ đúng một row `notifications(event_id)`.
3. Tạo **lần giao lại cùng event ID** qua đường thực được chọn.
4. Chứng minh listener đã nhận/xử lý hoặc đã từ chối bản sao theo policy.
5. Assert DB không có side effect logic trùng và offset/ack/dead-letter nếu thuộc yêu cầu.

Chỉ assert số row vẫn bằng một ngay sau khi gửi bản sao nhưng **chưa xác nhận listener đã chạy** là false positive. Kafka offset và DB commit không tự là một distributed transaction thống nhất; chọn orchestration/transactional outbox/inbox và idempotency theo kiến trúc.

## 16. HTTP đã trả response nhưng công việc nền còn chạy

Phân biệt hai kiểu API:

| Hợp đồng HTTP | Thời điểm có thể trả response | Oracle cần kiểm chứng |
|---|---|---|
| **Đồng bộ**: tạo order và commit trước response | Sau khi service transaction commit xong hoặc theo contract hoàn tất | HTTP status, order/outbox committed sau response |
| **Bất đồng bộ**: chấp nhận yêu cầu và xếp job | Có thể trả `202 Accepted` trước khi background worker xử lý xong | `202` + job/correlation ID, rồi eventually completed/failed theo deadline |
| **Đồng bộ DB, bất đồng bộ event** | DB commit xong; Kafka consumer hoàn tất sau đó | HTTP+DB assertion trước, consumer outcome sau |
| **Async trước DB commit** (thiết kế nguy hiểm nếu không có protocol rõ) | Job có thể bắt đầu với state chưa committed | Cần tránh race bằng outbox/after-commit hoặc thiết kế giao thức bền vững |

Không được lấy HTTP `202` làm bằng chứng order đã tồn tại ở database hoặc consumer đã xử lý. Ngược lại, nếu contract là `201` với order đã commit, assertion DB ngay sau response có ý nghĩa khi service thật và DB thật nằm trên đường thực thi.

### Hợp đồng về eventual consistency

Một API có thể công bố rằng order được tạo ngay, còn index/notification sẽ xuất hiện sau một khoảng thời gian hữu hạn. Test nên ghi rõ:

```text
Given: POST /orders với requestId duy nhất
When:  HTTP trả 201 và order row đã commit
Then:  await projection row theo orderId tối đa 15 giây
And:   projection phản ánh đúng status/amount
```

“15 giây” trong ví dụ là **giới hạn test**, không mặc nhiên là SLO production. Nếu yêu cầu có deadline 2 giây thì test phải dựa trên deadline đó và đo có căn cứ; không tăng timeout tùy tiện để che slow consumer.

### Nếu background job thất bại sau response?

Một lần HTTP success vẫn có thể kèm lỗi worker nền:

- Event publish lên Kafka thất bại do broker không sẵn sàng.
- Consumer deserialize sai schema hoặc gặp lỗi DB và retry.
- Notification provider trả `429`, job chuyển trạng thái retry/dead-letter.
- Worker bị dừng khi ứng dụng restart.

Bài test HTTP synchronous không đủ chứng minh toàn bộ nhánh này. Cần test riêng cho retry, dead-letter/idempotency và recovery, dựa trên **durable state**, không chỉ vào log “job started”.

## 17. Đồng bộ test bất đồng bộ mà không phụ thuộc `Thread.sleep`

Một sleep cố định như `Thread.sleep(1000)` có hai vấn đề: trên CI chậm có thể vẫn chưa đủ, còn trên máy nhanh làm suite tốn thời gian vô ích. Nếu test cần phối hợp worker, hãy dùng **đúng công cụ cho loại điều kiện**.

| Cần bảo đảm | Công cụ thường phù hợp | Hạn chế |
|---|---|---|
| Worker **đã bắt đầu** trước khi test làm bước tiếp theo | `CountDownLatch`/`Phaser` | Không chứng minh worker đã commit |
| Hai workers đã đọc chung trạng thái trước khi ghi | `CyclicBarrier` hoặc latch theo phase | Cần timeout và cleanup nếu một worker fail |
| Worker task đã trả kết quả | `Future.get(timeout)`, `CompletableFuture` có completion/timeout | Future hoàn tất không tự chứng minh DB commit nếu task chỉ enqueue việc |
| DB row xuất hiện sau consumer processing | Awaitility polling theo ID | Phải có event/worker thật được kích hoạt |
| HTTP async controller hoàn thành trong MockMvc | `asyncDispatch` sau async-start | Không thay thế test qua TCP/server thật |
| Kafka consumer đã nhận bản sao | Metrics/test probe/ack bền vững hoặc side effect đủ phân biệt | Tránh đo lặp bằng row count duy nhất |

### Mẫu đồng bộ sau commit bằng latch

Ví dụ dùng `TransactionTemplate` để commit row rồi mới cho worker truy vấn. Worker có thread riêng và không nhận TX-J.

```java
@Test
void backgroundReaderSeesFixtureCommittedBeforeSignal()
        throws Exception {
    String id = "fixture-" + UUID.randomUUID();
    CountDownLatch releasedAfterCommit = new CountDownLatch(1);
    ExecutorService workers = Executors.newSingleThreadExecutor();

    try {
        Future<Long> observed = workers.submit(() -> {
            if (!releasedAfterCommit.await(10, TimeUnit.SECONDS)) {
                throw new AssertionError("Fixture commit signal timed out");
            }
            return jdbc.queryForObject(
                "SELECT COUNT(*) FROM demo_fixture WHERE id = ?",
                Long.class, id);
        });

        fixtureTx.executeWithoutResult(status -> {
            jdbc.update("INSERT INTO demo_fixture(id) VALUES (?)", id);
        });
        // Callback hoàn tất; trong test không có TX-J,
        // hoặc fixtureTx đã dùng REQUIRES_NEW khi cần thiết.
        releasedAfterCommit.countDown();

        assertThat(observed.get(10, TimeUnit.SECONDS))
            .isEqualTo(1L);
    } finally {
        releasedAfterCommit.countDown();
        workers.shutdownNow();
        jdbc.update("DELETE FROM demo_fixture WHERE id = ?", id);
    }
}
```

Code minh họa giả định `fixtureTx` là `TransactionTemplate` đã được cấu hình tạo/commit transaction riêng, `jdbc` là Spring `JdbcTemplate`, bảng `demo_fixture` có sẵn và test không có TX-J đang giữ fixture. Nếu điều kiện ấy không đúng thì lập luận “callback xong nghĩa là commit” chưa đủ.

**Điều test đã chứng minh:** worker thread nhìn thấy row sau khi fixture transaction đã commit; latch kiểm soát thứ tự **commit → worker SELECT**. Nó **không** chứng minh logic Kafka consumer hoặc scheduler hoạt động, vì test trực tiếp tạo worker thread cho phép đo JDBC visibility.

### Với work queue thực, không đặt latch bừa vào production

Khi kiểm tra job scheduler/consumer, tốt hơn dùng:

1. Setup durable fixture và commit.
2. Kích hoạt **điểm vào thực** của worker, hoặc một test-only trigger có phạm vi.
3. Poll trạng thái hoàn thành bền vững qua DB/broker.
4. Ghi rõ timeout và log giai đoạn xử lý khi thất bại.

Không viết test mà `CountDownLatch.countDown()` được gọi **trước** bước commit cần chứng minh, rồi cho rằng worker đã xử lý thành công chỉ vì latch bằng 0.

## 18. Transaction rollback, after-commit và tác dụng phụ: ma trận lỗi

| Tình huống | TX-J | Transaction app/worker | Kết luận đúng |
|---|---|---|---|
| JUnit `@Transactional` gọi repository `REQUIRED` đồng bộ | Rollback sau test | Tham gia TX-J nếu cùng manager/thread | DB write đó có thể bị rollback |
| JUnit `@Transactional` gọi `MockMvc` đồng bộ → service `REQUIRED` | Rollback sau test | Có thể tham gia TX-J | Không chứng minh server commit/AFTER_COMMIT hoạt động |
| JUnit `@Transactional` gửi HTTP qua `RANDOM_PORT` | Rollback sau test | TX-S ở server thread commit độc lập | Row TX-S vẫn có thể còn sau test |
| Test tạo fixture chưa commit rồi gọi HTTP | Rollback sau test | Server TX-S không thấy fixture | Lỗi “not found” có thể do setup, không do API |
| Test submit executor rồi rollback | Rollback | Worker transaction riêng, có thể commit | Worker side effect không tự bị rollback |
| Service commit, listener `AFTER_COMMIT` chạy sync | Không liên quan hoặc TX-J nếu cùng thread | Callback sau commit; ghi DB cần transaction phù hợp | Callback chạy không có nghĩa đã ghi DB bền vững |
| Service commit, listener `@Async` chạy nền | Không liên quan | Worker mở transaction mới khi được proxy cấu hình | Test phải chờ và assert side effect riêng |
| Kafka publisher sau commit lỗi | Không liên quan | DB TX-S đã commit; broker send fail | Không thể “rollback order” bằng TX-J |
| Consumer nhận duplicate event | Không liên quan | TX-C riêng cho mỗi lần xử lý | Bất biến idempotency phải được kiểm tra trong DB |

### Ví dụ lỗi làm test “xanh giả”

Một test `@Transactional` dùng `MockMvc` gọi service, rồi `verify(kafkaProducerMock).send(...)` và kết luận “event đã được phát sau commit”. Nếu code thật dựa vào `@TransactionalEventListener(AFTER_COMMIT)`, test-managed rollback có thể khiến listener không chạy, hoặc test đã thay publisher bằng mock nên không có broker transaction thực. Kết luận đó cần được thu hẹp thành “đường mock được gọi trong setup đã chọn”, nếu thực sự có gọi.

Ngược lại, một test có `@Transactional` gọi HTTP thật, sau đó test rollback nhưng DB vẫn có order: không nên kết luận Spring rollback bị lỗi; cần nhận diện TX-S của server đã commit riêng.

## 19. Thread context khác transaction context

Các ngữ cảnh thường có cơ chế quản lý riêng:

| Context | Thường gắn với | Có tự đảm bảo transaction được truyền? |
|---|---|---|
| Spring transaction (imperative) | Thread-local resources / transaction synchronization | Không khi chuyển sang worker thread |
| Spring Security `SecurityContext` | Thường thread-local theo cấu hình | Không; có executor wrappers để truyền security context, nhưng **không truyền DB transaction** |
| MDC/logging correlation | Thường thread-local logging context | Không; cần propagation khi muốn log theo request |
| `RequestContextHolder` | Request attributes gắn thread theo kiểu thông thường | Không; không thay thế transaction context |
| Reactor context | Reactive subscriber chain | Khác mô hình ThreadLocal, cần quy tắc reactive riêng |

Ví dụ `DelegatingSecurityContextAsyncTaskExecutor` có thể truyền security context phù hợp cho `@Async` nhưng **không biến TX-J thành transaction của worker**. Tương tự, việc copy MDC để log `requestId` không làm JDBC connection của test thread được worker sử dụng.

### Thiết kế correlation cho integration tests

Nên dùng ID do test tạo:

```text
requestId = "it-" + random UUID
orderId   = UUID do service trả, được xác minh qua DB
eventId   = ID event bền vững, correlation tới order
jobId     = ID trạng thái job nền
```

Test có thể theo dấu request → DB row → outbox → Kafka → notification bằng các ID này. Tránh tìm “row mới nhất” bằng `ORDER BY created_at DESC LIMIT 1` trong suite song song: row đó có thể thuộc test khác.

## 20. Isolation và cleanup trong CI

Một test sở hữu nhiều loại tài nguyên:

| Tài nguyên | Cách cô lập | Cleanup đúng |
|---|---|---|
| PostgreSQL rows đã commit | `requestId`/`sku`/`eventId` riêng, schema/container riêng khi cần | Xóa theo khóa scenario và thứ tự FK; hoặc hủy container riêng |
| Test-managed TX-J | Spring TestContext rollback mặc định | Không dựa vào rollback để xóa commit của TX-S |
| Async executor jobs | Executor/test trigger theo scenario; wait completion | Shutdown và cancel còn lại, không để worker ghi sau cleanup |
| HTTP stub | Cổng động, mappings theo scenario, request journal riêng | Reset/stop khi không có test khác dùng |
| Kafka topics/consumer group | Topic/group hoặc key namespace theo scope test | Tránh xóa topic đang dùng chung; quản lý container/lifecycle |
| File output | JUnit `@TempDir` và tên riêng | Cleanup chỉ trong temp dir được cấp |
| Spring ApplicationContext | Cấu hình/profile và dynamic endpoint ổn định | `@DirtiesContext` khi cần, không coi nó là DB cleanup |

### Checklist cleanup sau work bất đồng bộ

1. Chờ một trạng thái **hoàn tất đã được xác nhận**: DB committed result, listener acknowledgment hoặc job terminal state phù hợp.
2. Khi test fail, hủy/cancel workers còn lại có kiểm soát để tránh ghi vào DB **sau** cleanup.
3. Không reset WireMock, xóa topic hoặc truncate bảng trong khi listener/background worker đang chạy.
4. Cleanup theo ownership: một scenario không xóa hàng hoặc message của scenario khác.
5. Với failure injection, phục hồi các toggles/profile không có shared mutable state; tốt hơn dùng test-specific app context/container.

### Testcontainers và Spring context cache

Nếu static `@Container` được JUnit stop sau một class, còn Spring TestContext cache context có `spring.datasource.url` trỏ tới mapped port cũ, class kế tiếp có thể bị `Connection refused`. Hãy đồng bộ vòng đời container với context hoặc dùng `@DirtiesContext` khi cần. **Dùng DB container thật không tự giải quyết transaction/fixture isolation**, và `@DirtiesContext` không tự xóa các row ở database ngoài.

### Parallelism và pool configuration

Khi nhiều test methods đồng thời:

- Mỗi method cần fixture/correlation namespace riêng.
- Nếu mỗi test giữ TX-J và chờ worker/`REQUIRES_NEW`, pool có thể bị thiếu connections.
- Scheduler/consumer có thể cùng đọc queue chung; cần ownership/lease hoặc chạy test có cô lập.
- Database cleanup không nên dùng `TRUNCATE` các bảng chia sẻ giữa các tests còn hoạt động.
- Không sử dụng cổng cố định nếu HTTP server/containers có thể chạy song song.

## 21. Phân loại lỗi khi test HTTP, thread và job nền

| Triệu chứng | Khả năng gốc | Điều cần kiểm chứng |
|---|---|---|
| `MockMvc` PASS, `RANDOM_PORT` 404 | Fixture chưa commit, profile khác, security filter hoặc mapping khác | Transaction setup/visibility trước HTTP, log server |
| HTTP trả 201 nhưng test sau báo duplicate requestId | Server commit ngoài TX-J | Cleanup theo ID, không trông chờ test rollback |
| Async worker không thấy order | Job bắt đầu trước commit hoặc query sai DB | after-commit/outbox, connection/transaction riêng |
| `@TransactionalEventListener` không chạy trong test | Test-managed TX-J rollback, không commit, hoặc publish ngoài TX | Transaction phase và fallbackExecution |
| Test chờ Future timeout | Pool chỉ có một connection hoặc worker bị lock | Pool size, SQL locks, thread dump, timeout |
| Worker chạy nhưng DB không có projection | Lỗi transaction của worker/commit/exception | SQLSTATE, async exception handling, DB side effect |
| Mockito `verify` PASS nhưng Kafka không có record | Producer/adapter là mock | Kafka Testcontainers producer integration |
| Kafka consumer lâu thấy notification | Listener chưa subscribe/ready, message schema sai, retry | Topic/group, serializer, consumer readiness, dead-letter |
| Test fail ngẫu nhiên khi chạy cả suite | Scheduler job hoặc cleanup dùng chung | Namespace, fixture isolation, background lifecycle |
| `@Async` không chạy async | Self-invocation, chưa bật async, bean không qua proxy | Spring wiring và executor config |
| Test chỉ PASS khi tăng `sleep` | Race/readiness chưa được đồng bộ | Latch, Future timeout, Awaitility/terminal state |
| Sau `@DirtiesContext` row vẫn tồn tại | DB commit ở ngoài Spring context | DB cleanup hoặc container isolation |

### Quan sát thay vì suy đoán

Khi failure khó tái hiện, ghi lại tối thiểu:

- Method/test run ID và `requestId` của scenario.
- Thread thực thi (test/server/worker), transaction phase và chỗ xảy ra commit/rollback.
- JDBC datasource/connection URL ở mức metadata **không kèm credentials**.
- Event ID, topic/consumer group, retry/dead-letter state nếu liên quan.
- Thời điểm fixture commit, request response, worker start và side effect committed.
- Exception gốc, SQLSTATE và log readiness; không chỉ stack trace của timeout wrapper.

Những bằng chứng này giúp phân biệt **visibility problem**, **race**, **dependency readiness** và **business bug**. Không đưa token/password hoặc payload thật có PII vào log/artifact CI.

## 22. Ma trận kịch bản nên có trong bộ integration tests

Với Orders API, đừng tạo một test duy nhất cố gắng chứng minh mọi thứ từ HTTP đến Kafka khi không có cơ chế chẩn đoán từng giai đoạn. Thay vào đó, mỗi kịch bản cần chỉ rõ transaction và oracle.

| ID | Kịch bản | Giao dịch/threads thật | Oracle và điều chưa được chứng minh |
|---|---|---|---|
| `TX-01` | Repository save trong `@Transactional` test | TX-J, cùng thread | Kiểm tra mapping/SQL trong TX-J; **không** chứng minh HTTP server commit |
| `TX-02` | Fixture chưa commit, HTTP server đọc | TX-J và TX-S khác threads | TX-S không thấy fixture ở isolation phù hợp; không tự kết luận endpoint sai |
| `TX-03` | Fixture commit trước HTTP request | TX-setup + TX-S | HTTP tạo order; DB row committed; chưa chứng minh consumer |
| `TX-04` | HTTP commit rồi JUnit test rollback | TX-J và TX-S | Row TX-S vẫn tồn tại sau TX-J rollback; cleanup riêng |
| `TX-05` | `MockMvc` sync với service `REQUIRED` | Có thể cùng TX-J | Mapping/service path; không chứng minh commit lifecycle HTTP qua socket |
| `TX-06` | Background reader trước commit | TX-S và TX-worker | Worker không thấy row chưa commit; cần thiết kế after-commit/outbox |
| `TX-07` | `@TransactionalEventListener(AFTER_COMMIT)` | TX-S và callback sau commit | Listener kích hoạt sau commit; side effect cần assert riêng |
| `TX-08` | `@Async` ghi projection | TX-S và TX-worker | Await projection committed; không suy chỉ từ việc job được submit |
| `TX-09` | Outbox publisher gửi Kafka | TX-outbox-read + broker send | Record tới broker; consumer business behavior cần test riêng |
| `TX-10` | Kafka listener xử lý event | Listener thread + TX-consumer | DB side effect theo event ID; producer/API chưa chắc thuộc luồng |
| `TX-11` | Consumer nhận lại cùng event | Ít nhất hai lần delivery; TX-consumer riêng | Không có side effect lặp sau khi xác nhận cả hai lần đã được xử lý |
| `TX-12` | HTTP tạo order, DB ghi outbox gặp lỗi | TX-S thất bại trước commit | Không còn order/outbox committed; không liên quan rollback của TX-J |

### Tiêu chí chọn đúng test

Nếu đang kiểm tra **JPA mapping**, một `@DataJpaTest` trên PostgreSQL có rollback mặc định là hữu ích và nhanh. Nếu đang kiểm tra **API commit**, dùng request thật và DB oracle sau request. Nếu đang kiểm tra **async/event**, phải chạy worker/broker theo setup và đợi kết quả. Tên test, annotation hoặc chữ `integration` không thay thế được câu hỏi “giao dịch nào đã commit và bên nào quan sát được nó?”.

## 23. Bài thực hành có hướng dẫn: ba đường thực thi, ba kết quả

**Bối cảnh:** OrderService có `@Transactional`, API `POST /orders` dùng Spring MVC, dữ liệu lưu PostgreSQL Testcontainers. Sau khi commit, service phát `OrderCreatedInDb`; listener `AFTER_COMMIT` gọi `@Async` để cập nhật `order_projection`. Một publisher khác đọc outbox và gửi `OrderCreated` sang Kafka. Sử dụng `requestId` mới cho mỗi scenario.

### Bài 1 — Vì sao fixture không visible?

Cho:

```text
JUnit test TX-J:
  INSERT products('BOOK-001')     -- chưa commit
  POST /orders qua TestRestTemplate

Server thread TX-S:
  SELECT products('BOOK-001')     -- không thấy row
  trả lỗi
```

Yêu cầu:

1. Vẽ hai transaction và xác định transaction sở hữu INSERT.
2. Giải thích vì sao test thread query sản phẩm có thể thấy row nhưng server không thấy.
3. Sửa setup bằng `@BeforeTransaction`, `TransactionTemplate` hoặc seed auto-commit đúng cách.
4. Nêu lý do **không** nên dùng chung một connection từ test sang server.

**Đáp án định hướng:** TX-J chưa commit; server dùng TX-S/connection khác. Fixture cần commit trước request và được cô lập bằng SKU/ID riêng. Việc share JDBC connection qua threads sai lifecycle và không phản ánh kiến trúc HTTP thật.

### Bài 2 — Vì sao rollback không dọn order?

Một test đánh dấu `@Transactional` gọi `POST /orders` qua `RANDOM_PORT` và nhận `201`. Sau khi test kết thúc, row vẫn có trong PostgreSQL.

Yêu cầu:

1. Phân biệt rollback TX-J với commit TX-S.
2. Viết kiểm tra ở `@AfterTransaction` để đọc row **sau rollback TX-J**.
3. Thiết kế cleanup theo `requestId` và thứ tự FK.
4. Giải thích vì sao đổi từ `TestRestTemplate` sang `MockMvc` có thể làm test behavior khác.

**Đáp án định hướng:** socket request được server thread xử lý, TX-S commit độc lập. `MockMvc` đồng bộ có thể tham gia TX-J trong cùng thread, làm thay đổi hành vi commit hooks và rollback; không phải phép thay thế tương đương.

### Bài 3 — Sau commit nhưng projection chưa xuất hiện

HTTP trả `201`, `orders` có row nhưng `order_projection` chưa có. Code có listener `AFTER_COMMIT` gọi `@Async`.

Yêu cầu:

1. Liệt kê các khả năng: listener không được đăng ký, event phát ngoài transaction, executor chưa chạy, worker lỗi DB, context/profile khác, transaction worker không commit.
2. Tạo test chờ `order_projection` theo `orderId` bằng polling có timeout.
3. Phân biệt “listener đã schedule job” với “projection transaction đã commit”.
4. Nêu khi nào phải dùng outbox thay cho chỉ event in-memory.

**Đáp án định hướng:** assert bền vững trên DB sau khi worker hoàn tất. `AFTER_COMMIT` giúp tránh đọc row chưa commit nhưng không làm job durable khi process crash. Outbox phù hợp khi không được đánh mất notification công việc hậu commit.

### Bài 4 — Kiểm chứng Kafka consumer không tạo trùng

Một event `OrderCreated` có `eventId=E`, `orderId=O`. Kafka giao lại E.

Yêu cầu:

1. Publish qua Kafka Testcontainers và bật listener thật.
2. Đợi notification row theo event ID E.
3. Gửi lại đúng E trong cùng scenario.
4. Đảm bảo listener đã đi qua điểm xử lý của bản sao trước khi kiểm tra idempotency.
5. Assert đúng một notification logic, kể cả khi hai deliveries xảy ra.

**Đáp án định hướng:** cùng event ID cho redelivery *trong cùng test*; event ID khác giữa các tests. Không coi một row sau lần gửi đầu tiên là bằng chứng listener đã nhận bản sao.

### Bài 5 — Tìm sai lầm trong CI

Xem đoạn test giả định:

```java
@Test
@Transactional
void shouldCreateOrder() throws Exception {
    jdbc.update("INSERT INTO products ..."); // fixture chưa commit
    ResponseEntity<String> r = http.postForEntity(
        "/orders", request, String.class);
    Thread.sleep(1500);
    assertThat(r.getStatusCode()).isEqualTo(HttpStatus.CREATED);
}
```

Hãy chỉ ra ít nhất **sáu** vấn đề:

- Fixture chưa commit nên HTTP server có thể không thấy.
- Kết quả `201` không kiểm tra order/outbox đã commit.
- `Thread.sleep` không đồng bộ với worker lifecycle.
- Transaction rollback ở test không xóa DB writes từ HTTP server.
- Không thấy fixture/request ID duy nhất và cleanup theo scenario.
- Không có oracle cho async projection/Kafka hoặc lỗi job.
- Lệnh test chưa chứng minh đúng dependency thật/Testcontainers nào đang chạy.

**Cách thiết kế lại:** seed đã commit, request ID riêng, HTTP real server, query DB order/outbox, chờ background side effect nếu thuộc scope, cleanup có kiểm soát và báo cáo chính xác phần messaging còn ngoài phạm vi.

### Điều kiện nghiệm thu của bài thực hành

| Nội dung | Bằng chứng phải thể hiện |
|---|---|
| Thread/transaction diagram | TX-J, TX-S và TX-worker được tách rõ |
| Fixture visibility | Dữ liệu đã commit trước khi server/worker đọc |
| HTTP test | Cổng động, service/repository thật, DB query sau request |
| Transaction rollback | Kiểm tra DB sau failure trước commit và phân biệt TX-J với TX-S |
| Async completion | Polling/await theo ID, timeout hữu hạn, không sleep cố định |
| Messaging | Kafka broker/listener thật khi khẳng định consumer hoạt động |
| Isolation CI | UUID, schema/container/consumer group và cleanup đúng ownership |
| Báo cáo | Nêu chính xác đã chứng minh gì, chưa chứng minh gì |

## 24. Lệnh chạy và bằng chứng trong CI

Tùy dự án dùng Maven Surefire/Failsafe hoặc Gradle task test/integrationTest, có thể chạy riêng class để điều tra:

```bash
# Maven: chỉ khi dự án đã cấu hình Failsafe chạy *IT ở verify.
./mvnw "-Dit.test=HttpCommitOutsideTestTransactionIT" verify

# Gradle: chỉ khi dự án đã cấu hình task integrationTest.
./gradlew integrationTest --tests "com.example.orders.HttpCommitOutsideTestTransactionIT"
```

Không nên chạy Gradle/Maven trong phạm vi biên soạn tài liệu của worker; các lệnh trên dành cho người học trong repository phù hợp. Với Maven `verify`, các plugin/test suite ở lifecycle trước đó **vẫn có thể chạy**; filter Failsafe không đồng nghĩa toàn build chỉ chạy một method.

Trong test report/CI artifact, kiểm tra class/method thực sự được **executed**, không phải 0 tests, skipped hoặc chỉ build success do cache. Nếu `@TransactionalEventListener` hoặc `@Async` là phần của oracle, báo cáo cần có evidence về việc listener đã chạy và side effect đã commit, chứ không chỉ HTTP status.

### Chẩn đoán khi local PASS, CI FAIL

1. Đối chiếu JDK, dependency versions, Spring active profile và container image.
2. Kiểm tra Docker runtime, PostgreSQL URL và dynamic HTTP ports.
3. Kiểm tra scheduler/consumer đã bật/tắt đúng boundary chưa.
4. Kiểm tra pool size khi test thread giữ transaction và worker cần connection riêng.
5. So dữ liệu fixture, request/event IDs và cleanup của parallel suite.
6. Đọc timestamps ở các giai đoạn insert, commit, event publish, consume và assertion.
7. Nếu lỗi `Connection refused` khi class sau chạy, kiểm tra lifecycle Testcontainers vs Spring context cache.

**Không nên** chữa lỗi CI bằng cách tăng timeout vô điều kiện, thêm sleep hoặc mock cả service/repository. Những cách đó có thể làm biến mất đúng lỗi tích hợp đang cần phát hiện.

## 25. Checklist trước khi hoàn tất bài test liên quan transaction và thread

- [ ] Đã xác định rõ transaction nào là **test-managed**, transaction nào do app/worker tạo.
- [ ] Đã kiểm tra method test có `@Transactional` hay không; không mặc định mọi `@SpringBootTest` tự rollback.
- [ ] Nếu dùng `MockMvc`, đã hiểu request đồng bộ có thể chạy cùng thread và tham gia TX-J.
- [ ] Nếu dùng HTTP `RANDOM_PORT`, đã hiểu server transaction không tự thuộc TX-J.
- [ ] Fixture cần cho server/worker đã được commit **trước** khi component đó đọc.
- [ ] `TransactionTemplate` sử dụng propagation đúng, không lầm `REQUIRED` với transaction độc lập.
- [ ] Khi cần, đã dùng `@BeforeTransaction`/`@AfterTransaction` hoặc `TestTransaction` có chủ đích.
- [ ] Không chia sẻ JDBC `Connection` hoặc JPA `EntityManager` mutable giữa test và worker threads.
- [ ] Không dựa vào test rollback để dọn row đã commit ở server, listener hoặc worker.
- [ ] Với `@Async`, đã kiểm tra proxy, executor và transaction boundary của worker.
- [ ] Với `@TransactionalEventListener`, đã phân biệt `AFTER_COMMIT` với `AFTER_ROLLBACK` và commit hooks.
- [ ] Đã kiểm tra effect của self-invocation/proxy và propagation `REQUIRES_NEW` khi liên quan.
- [ ] Đã nêu rõ background job có thể hoàn tất **sau** HTTP response.
- [ ] Các tác vụ bất đồng bộ được chờ bằng state/probe có timeout hữu hạn thay vì sleep cố định.
- [ ] Kafka broker/consumer thật được chạy nếu claim là event đã được xử lý.
- [ ] Idempotency được kiểm tra bằng cùng event ID trong scenario và side effect không trùng.
- [ ] DB transaction rollback không bị coi là cách rollback Kafka/email/provider calls.
- [ ] Testcontainers/HTTP stub/topic/schema có scope và lifecycle phù hợp Spring TestContext cache.
- [ ] Dữ liệu và cleanup có ownership riêng cho mỗi test/job song song trong CI.
- [ ] Report ghi rõ test executed, committed state, các transaction boundary và các phần chưa kiểm chứng.

## 26. Tổng kết

**Transaction của JUnit test không phải transaction của toàn hệ thống.** Trong Spring MVC/JDBC/JPA imperative, test-managed transaction thường được gắn với test thread và rollback mặc định; `MockMvc` đồng bộ có thể dùng cùng thread, nhưng HTTP request qua `RANDOM_PORT`, `@Async`, `@Scheduled` và Kafka listener thường vận hành trên những threads/transactions riêng. Chúng có thể **không nhìn thấy dữ liệu chưa commit** và cũng có thể **commit dữ liệu không bị rollback khi test kết thúc**.

Để có integration test đáng tin, hãy **commit fixture trước khi component khác cần đọc**, khởi chạy đúng HTTP/worker/broker boundary, kiểm tra kết quả từ một kết nối hoặc trạng thái bền vững độc lập, đồng bộ bằng polling/latch có giới hạn và cleanup theo scenario. Với luồng HTTP → DB → outbox → messaging, phân biệt rõ **DB commit**, **event publish** và **consumer side effect**. Mỗi test nên trả lời được: **Ai mở transaction? Ai commit hoặc rollback? Thành phần khác nhìn thấy dữ liệu khi nào? Và phần nào vẫn chưa được kiểm chứng?**
