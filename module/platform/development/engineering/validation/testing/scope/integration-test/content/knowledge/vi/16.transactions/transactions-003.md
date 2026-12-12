# Kiểm tra commit thực sự và tác dụng phụ sau commit

## 1. Vấn đề cốt lõi: lưu thành công không có nghĩa dữ liệu đã commit

Một bài test gọi `orderRepository.saveAndFlush(order)`, truy vấn lại thấy đơn hàng và báo xanh. Nhưng khi một HTTP request hoặc Kafka consumer chạy ở transaction khác, nó không đọc được đơn. Một bài test khác thấy `POST /orders` trả HTTP 202 rồi kết luận đơn đã được lưu và event đã tới Kafka; thực tế database có thể chỉ vừa ghi outbox, còn publisher chưa gửi gì. Một bài test nữa mock `KafkaTemplate.send(...)`, xác minh method được gọi rồi cho rằng người dùng đã nhận được thông báo, dù broker đang mất kết nối.

Ba ví dụ trên có cùng lỗi suy luận: **nhầm giữa thao tác đã được gọi, dữ liệu đã flush, transaction đã commit và tác dụng phụ đã thực sự xảy ra**.

Trong module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**, chúng ta học cách thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa **API, service, database, messaging và các phụ thuộc bên ngoài**. Công cụ gồm **JUnit 5, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu** để bộ test ổn định trong CI. Bài thuộc chương **Giao dịch** này tập trung vào **kiểm tra commit thực sự và tác dụng phụ sau commit**.

Sau bài, bạn có thể:

- Phân biệt `save`, `flush`, `commit`, `rollback`, visibility từ transaction khác và xác nhận hiệu ứng bên ngoài.
- Thiết kế assertion kiểm chứng **committed state** trên PostgreSQL thật, thay vì chỉ đọc dữ liệu chưa commit trong persistence context.
- Hiểu test-managed transaction của Spring TestContext và vì sao rollback của test thread không rollback HTTP server thread/Kafka worker thread.
- Sử dụng `TestTransaction`, `TransactionTemplate`, `@Commit` hoặc transaction độc lập **đúng mục đích**.
- Phân tích `TransactionSynchronization.afterCommit`, `@TransactionalEventListener`, transaction propagation và giới hạn của chúng.
- Viết integration tests cho **transactional outbox**, Kafka delivery, HTTP side effect, retry và idempotency.
- Thiết kế fixture/cleanup có quyền sở hữu, polling có giới hạn và bài test đáng tin khi chạy CI song song.

**Nguyên tắc:** một lời khẳng định như “đơn đã được commit” hoặc “event đã được xử lý” phải có **bằng chứng quan sát được từ ranh giới độc lập**, không dựa vào việc một method có tên `save`, `publish` hay `send` đã được gọi.

## 2. Ví dụ xuyên suốt: Order, outbox, Kafka và Inventory

Giả sử ứng dụng Order có hành trình:

1. Client gửi `POST /orders`.
2. `OrderService` tạo order trạng thái `PENDING` và một outbox record `order.created` trong **cùng PostgreSQL transaction**.
3. Service commit transaction, API trả `202 Accepted`.
4. Outbox publisher đọc những event đã commit, gửi `order.created` tới Kafka.
5. Kafka consumer đọc event, gọi Inventory HTTP API để giữ hàng.
6. Khi Inventory chấp nhận, consumer commit trạng thái order thành `CONFIRMED`.

```mermaid
flowchart LR
    CLIENT["HTTP client"] --> API["Order API"]
    API --> TX["OrderService transaction"]
    TX --> DB[("PostgreSQL: orders + outbox")]
    DB --> PUB["Outbox Publisher"]
    PUB --> K[("Kafka broker")]
    K --> CON["Reservation Consumer"]
    CON --> INV["Inventory HTTP API"]
    CON --> DB
```

**Có nhiều mốc cần phân biệt**, không phải chỉ một “thành công”:

| Mốc | Đã có bằng chứng gì? | Chưa được chứng minh |
| --- | --- | --- |
| `repository.save()` trả object | Java/JPA thao tác với entity thành công theo thời điểm đó | SQL đã chạy, transaction commit |
| `saveAndFlush()` hoàn tất | SQL cần thiết được flush và constraint có thể đã được DB kiểm tra | Transaction commit, consumer khác thấy dữ liệu |
| Spring transaction manager hoàn tất commit | Transaction chứa order/outbox đã commit nếu không có commit error | Kafka đã nhận, Inventory đã giữ hàng |
| Transaction khác truy vấn thấy order/outbox | Dữ liệu commit đã visible theo isolation/replica path đã dùng | Event đến broker |
| Producer nhận Kafka broker acknowledgement | Broker ghi nhận produce theo cấu hình acks/producer | Consumer xử lý business effect |
| Consumer commit state `CONFIRMED` | Workflow trong DB đạt trạng thái nghiệp vụ mong đợi | Provider bên ngoài hoàn toàn không còn duplicate side effect nếu chưa kiểm chứng |

Khi viết test, hãy chọn **mốc cuối được phép tuyên bố**. Một bài kiểm thử repository có thể dừng ở constraint/SQL; một test service atomicity phải kiểm tra commit/rollback; một full-flow integration test phải đi xa hơn tới consumer outcome.

## 3. Vòng đời transaction: flush, commit, rollback và visibility

Một transaction PostgreSQL thông thường tiến qua các bước:

```mermaid
sequenceDiagram
    participant T as Application transaction
    participant EM as JPA EntityManager
    participant DB as PostgreSQL
    participant R as Reader transaction khác
    T->>EM: save(order)
    EM->>DB: INSERT khi flush (thời điểm tùy cấu hình)
    Note over T,DB: SQL đã chạy nhưng TX vẫn mở
    R->>DB: SELECT order theo READ COMMITTED
    DB-->>R: Chưa nhìn thấy row chưa commit
    T->>DB: COMMIT
    DB-->>T: Commit thành công
    R->>DB: SELECT mới
    DB-->>R: Nhìn thấy row đã commit
```

### 3.1. `save()` làm được gì?

Trong Spring Data JPA, `save()` có thể `persist` hoặc `merge` một entity trong persistence context. Tùy ID strategy, flush mode và provider, SQL có thể được thực thi ngay hoặc được trì hoãn. **Không suy ra commit từ kết quả trả về của `save()`.**

### 3.2. `flush()` làm được gì?

`EntityManager.flush()` và `repository.saveAndFlush()` yêu cầu đồng bộ các thay đổi pending với database **trong transaction hiện tại**. SQL thường được gửi, unique/FK/NOT NULL constraints không deferred có thể được kiểm tra, nhưng transaction vẫn có thể rollback. Một số constraints PostgreSQL có thể được deferrable và chỉ báo lỗi ở commit; vì vậy ngay cả `flush` thành công cũng không chứng minh **mọi ràng buộc tại commit** đã qua.

### 3.3. `commit()` làm được gì?

Commit là bước kết thúc transaction thành công, khiến các thay đổi thuộc transaction trở thành committed state theo transaction isolation và quy tắc database. Test nên quan sát kết quả bằng **kết nối/transaction độc lập**, sau khi operation chứa transaction đã hoàn tất.

### 3.4. Đọc từ connection khác có chắc nhìn thấy không?

Ở PostgreSQL `READ COMMITTED`, mỗi statement có snapshot của dữ liệu committed tại thời điểm statement bắt đầu. Sau khi writer commit, **statement mới** từ reader thông thường có thể nhìn thấy dữ liệu đó. Nhưng ở `REPEATABLE READ`/`SERIALIZABLE`, một reader transaction đã bắt đầu trước commit có thể giữ snapshot cũ; đọc qua replica còn phụ thuộc replication lag. Vì thế assertion “không thấy row” cần phân biệt chưa commit với **reader snapshot hoặc read replica chưa cập nhật**.

Trong test commit trên PostgreSQL primary, thường dùng reader connection mới với `READ COMMITTED`, không giữ một test transaction cũ rồi truy vấn nhiều lần.

### 3.5. Rollback và side effect

Rollback chỉ đảo các thay đổi **nằm trong transaction đó**. Một HTTP request đã gửi ra Inventory, một Kafka record đã được broker chấp nhận hoặc một email đã gửi không được PostgreSQL rollback tự động. Tương tự, một thao tác database dùng `REQUIRES_NEW` và đã commit có thể còn tồn tại dù outer transaction rollback.

## 4. Thiết kế assertion theo “bằng chứng”, không theo tên API

| Điều bạn muốn nói | Assertion phù hợp | Assertion chưa đủ |
| --- | --- | --- |
| Entity có dữ liệu hợp lệ | Assert fields trong domain object | Tự đặt field rồi khẳng định persistence |
| SQL/constraint hoạt động | Flush và quan sát DB/exception trên PostgreSQL thật | Mock repository `save` |
| Transaction đã commit | Query từ reader độc lập **sau completion** | `saveAndFlush`, `entityManager.find` cùng persistence context |
| Hai bảng ghi atomic | Gây lỗi có chủ đích, assert cả hai cùng có hoặc cùng không sau transaction | Assert một hàng tồn tại trong cùng TX |
| Outbox event được persist | Query outbox committed row | `eventPublisher.publishEvent` được gọi |
| Broker đã nhận event | Producer acknowledgement hoặc consumer đọc từ broker thật | `KafkaTemplate.send()` chỉ được mock verify |
| Consumer đã xử lý event | Observe committed business state, idempotency record hoặc outbound effect phù hợp | Broker nhận message nhưng consumer không chạy |
| HTTP side effect đã xảy ra | HTTP stub request journal hoặc provider test API/DB state | Chỉ assert client method được gọi |
| Retry không nhân đôi hiệu ứng | Hai attempts cùng key, một effect nghiệp vụ | Một response cuối thành công |

**Không có một assertion tổng quát chứng minh mọi thứ.** Hãy chọn nguồn quan sát nằm ngoài nơi đang tạo trạng thái: một JPA object chưa commit không thể làm bằng chứng cho database commit; một fake event publisher không thể chứng minh Kafka delivery.

## 5. Bẫy lớn: @Transactional trên Spring test mặc định rollback

Spring TestContext có thể tạo **test-managed transaction** khi một test chạy với `@Transactional` và transaction manager phù hợp. Với `@DataJpaTest`, Spring Boot thường cấu hình test transactional theo mặc định; test transaction được rollback sau method trừ khi có chỉ thị commit.

```java
@DataJpaTest
class OrderRepositoryIT {
    @Autowired OrderRepository orders;
    @Autowired EntityManager entityManager;

    @Test
    void givenOrder_whenFlush_thenCanReadInsideTestTransaction() {
        String externalId = "it-" + UUID.randomUUID();
        orders.saveAndFlush(OrderFixtures.pendingOrder(externalId));
        entityManager.clear();

        Order actual = orders.findByExternalId(externalId).orElseThrow();
        assertThat(actual.getStatus()).isEqualTo(OrderStatus.PENDING);
    }
}
```

**Điều được chứng minh:** insert/truy vấn JPA và constraint được áp dụng đến mức đã flush trong transaction của test.

**Điều chưa được chứng minh:** một consumer/HTTP request chạy từ transaction khác nhìn thấy row; writer đã commit; callback sau commit đã chạy. Khi test kết thúc, row thường bị rollback.

### 5.1. Clear persistence context không tạo ra transaction độc lập

`entityManager.clear()` giúp buộc lần đọc sau không lấy entity từ first-level persistence context, nhưng transaction vẫn là **test transaction đang mở**. Nó có thể đọc các thay đổi chưa commit của chính mình. `flush` + `clear` rất hữu ích cho kiểm tra SQL/mapping, **không phải bài kiểm tra committed visibility**.

### 5.2. @Commit và @Rollback(false) dùng khi nào?

Bạn có thể thay chính sách rollback bằng `@Commit` hoặc `@Rollback(false)` trong test được Spring quản lý. Nhưng:

```java
@DataJpaTest
@Commit
class CommitInsteadOfRollbackIT {
    // Test-managed transaction sẽ commit thay vì rollback,
    // theo cấu hình transaction manager tương ứng.
}
```

Annotation này đổi cách Spring **kết thúc test transaction**, không tự bảo đảm một assertion được thực hiện **trước khi test kết thúc** đã quan sát commit. Nó cũng có thể để lại dữ liệu thật trong database test; cần isolation/cleanup rõ. Không rải `@Commit` lên cả suite chỉ để “kiểm tra commit”.

### 5.3. @BeforeEach và @AfterEach nằm trong transaction nào?

Với Spring test-managed transaction, transaction lifecycle thường bắt đầu trước `@BeforeEach` của JUnit và kết thúc sau `@AfterEach`, do sự phối hợp giữa Spring TestContext và JUnit callbacks. Vì vậy fixture tạo trong `@BeforeEach` có thể nằm trong test transaction; `@BeforeAll`/`@AfterAll` không nên được giả định nằm trong một transaction cho từng test.

Spring còn có `@BeforeTransaction` và `@AfterTransaction` cho code chạy **ngoài** test-managed transaction; chúng hữu ích khi cần quan sát dữ liệu trước hoặc sau commit/rollback một cách có chủ ý.

## 6. Điều khiển test transaction bằng TestTransaction

Spring TestContext cung cấp `TestTransaction` để điều khiển một **test-managed transaction đang active**. Ví dụ:

```java
@DataJpaTest
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE
)
class CommitVisibilityIT {
    @Autowired OrderRepository orders;
    @Autowired JdbcTemplate jdbc;

    @Test
    void givenOrder_whenTestTransactionCommits_thenIndependentReadSeesIt() {
        String externalId = "it-" + UUID.randomUUID();
        assertThat(TestTransaction.isActive()).isTrue();

        orders.saveAndFlush(OrderFixtures.pendingOrder(externalId));

        TestTransaction.flagForCommit();
        TestTransaction.end(); // Kết thúc test-managed TX bằng commit.

        Integer count = jdbc.queryForObject(
            "SELECT count(*) FROM orders WHERE external_order_id = ?",
            Integer.class,
            externalId
        );
        assertThat(count).isEqualTo(1);
    }
}
```

Ví dụ giả định datasource thực là PostgreSQL Testcontainers đã được đăng ký tại class/suite, schema đã sẵn sàng và `TestTransaction` hoạt động với test transactional manager. Sau `TestTransaction.end()`, cùng test thread **không còn test-managed transaction đó**; `JdbcTemplate` truy vấn như một operation riêng theo configuration, giúp quan sát row đã commit. Nếu cần, có thể `TestTransaction.start()` để khởi tạo test transaction khác; không gọi `end()` khi `isActive() == false`.

**Hạn chế/cleanup:** test này cố ý commit dữ liệu. Nó phải dùng disposable DB/schema hoặc cleanup đúng row/quan hệ phụ thuộc, không dựa vào rollback cuối test. Nếu quá trình commit thất bại, `end()` có thể ném exception, và test cần báo đó là lỗi commit thật.

### 6.1. Cần @AfterTransaction để kiểm tra sau commit?

Một mẫu khác là `@Commit` kết hợp `@AfterTransaction` để kiểm tra dữ liệu sau khi test-managed transaction hoàn tất:

```java
@DataJpaTest
class CommittedOrderIT {
    @Autowired OrderRepository orders;
    @Autowired JdbcTemplate jdbc;
    String externalId;

    @Test
    @Commit
    void createsOrder() {
        externalId = "it-" + UUID.randomUUID();
        orders.saveAndFlush(OrderFixtures.pendingOrder(externalId));
    }

    @AfterTransaction
    void checkCommittedOrder() {
        if (externalId == null) return; // Demo dùng một test method.
        Integer count = jdbc.queryForObject(
            "SELECT count(*) FROM orders WHERE external_order_id = ?",
            Integer.class,
            externalId
        );
        assertThat(count).isEqualTo(1);
    }
}
```

Đây là hình thức minh họa callback transaction, cần thiết kế class/lifecycle cho nhiều test methods và cleanup dữ liệu đã commit. `@AfterTransaction` chạy ngoài test transaction tương ứng, thích hợp để chứng minh visibility từ một operation độc lập. Khi có nhiều methods/chạy parallel, không giữ state chung trong static field; mỗi test có identifier riêng và scope rõ.

### 6.2. Khi nào nên tránh TestTransaction?

Với test API qua `@SpringBootTest(RANDOM_PORT)`, server thread có transaction riêng; điều khiển `TestTransaction` ở JUnit thread **không điều khiển commit của HTTP request**. Hãy kiểm tra HTTP response, committed DB state và side effects trực tiếp, thay vì gọi `TestTransaction.end()` để “commit hộ” server.

## 7. PostgreSQL Testcontainers: cần đúng database, schema và reader

Để chứng minh commit/rollback đúng database dialect, test cần một PostgreSQL instance thật thay vì mock repository hoặc embedded DB khác semantics.

```java
@Testcontainers
@DataJpaTest
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE
)
class OrderPersistenceIT {
    @Container
    static final PostgreSQLContainer<?> POSTGRES =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void postgresProps(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", POSTGRES::getJdbcUrl);
        registry.add("spring.datasource.username", POSTGRES::getUsername);
        registry.add("spring.datasource.password", POSTGRES::getPassword);
    }

    @Autowired OrderRepository orders;
    @Autowired JdbcTemplate jdbc;
}
```

Đoạn mã là khung hạ tầng, không chứa test method. Thêm dependency Spring Boot Test, Spring Data JPA, Testcontainers/JUnit Jupiter/PostgreSQL, driver, JUnit và assertions; schema/migration phải phù hợp với ứng dụng.

- `@AutoConfigureTestDatabase(replace = NONE)` ngăn slice thay datasource cần kiểm tra bằng embedded database.
- `@DynamicPropertySource` cấp JDBC URL/username/password tại runtime; không hardcode `localhost:5432`.
- Migration của sản phẩm nên chạy thật nếu test cần chứng minh trạng thái schema; không ngầm dùng `ddl-auto=create-drop` thay cho Flyway/Liquibase khi mục tiêu là migration.
- Nếu dùng PostgreSQL primary để kiểm tra commit, reader phải truy vấn **cùng database/schema đúng**. Một datasource read replica có thể cho kết quả trễ, gây nhầm thành commit thất bại.
- Dùng mapped port `POSTGRES.getJdbcUrl()` khi ứng dụng chạy trong host JVM; nếu ứng dụng chạy trong Docker container khác, cần Docker network address phù hợp.

### 7.1. Fixture transaction cũng cần commit khi setup khác thread

Nếu `@BeforeEach` tạo `Order` trong test-managed transaction chưa commit rồi HTTP server thread cần đọc order đó, server thread có thể **không thấy** row. Hãy commit fixture qua `TransactionTemplate`/setup transaction độc lập, hoặc tạo fixture bằng chính API và đợi operation commit. Đừng chữa bằng cách tắt isolation hay thêm `Thread.sleep`.

## 8. Atomicity: order và outbox phải cùng commit hoặc cùng rollback

Một mô hình transactional outbox lưu đơn hàng và event cần phát vào **cùng database transaction**:

```java
@Service
class OrderService {
    private final OrderRepository orders;
    private final OutboxRepository outbox;

    OrderService(OrderRepository orders, OutboxRepository outbox) {
        this.orders = orders;
        this.outbox = outbox;
    }

    @Transactional
    public OrderId create(CreateOrder command) {
        Order order = orders.save(
            Order.pending(command.externalId(),
                          command.sku(),
                          command.quantity())
        );
        outbox.save(
            OutboxEvent.orderCreated(order.getId(),
                                    UUID.randomUUID())
        );
        return new OrderId(order.getId());
    }
}
```

Code là ví dụ Java/Spring Data JPA của domain Order. Điều kiện để **cùng transaction**: hai repository dùng cùng transactional datasource/transaction manager và gọi qua proxy `@Transactional` đúng cách. Nếu một repository dùng datasource/transaction manager khác, hoặc có `REQUIRES_NEW`/async side effect, chỉ nhìn thấy annotation `@Transactional` **chưa chứng minh atomicity**.

### 8.1. Kiểm tra đường thành công và commit thật

Để gọi service ở **ngoài test-managed transaction**, có thể dùng `@SpringBootTest` không đặt `@Transactional` lên test, rồi đọc lại bằng JDBC:

```java
@SpringBootTest
class OrderTransactionIT {
    @Autowired OrderService service;
    @Autowired JdbcTemplate jdbc;

    @Test
    void givenValidOrder_whenCreating_thenOrderAndOutboxAreCommitted() {
        String externalId = "it-" + UUID.randomUUID();

        OrderId id = service.create(
            new CreateOrder(externalId, "BOOK-1", 2)
        );

        Integer orderCount = jdbc.queryForObject(
            "SELECT count(*) FROM orders WHERE external_order_id = ?",
            Integer.class, externalId
        );
        Integer outboxCount = jdbc.queryForObject(
            "SELECT count(*) FROM outbox_events WHERE aggregate_id = ?",
            Integer.class, id.value().toString()
        );

        assertThat(orderCount).isEqualTo(1);
        assertThat(outboxCount).isEqualTo(1);
    }
}
```

Test giả định repository/schema/DTO và PostgreSQL thật đã được cấu hình. Nếu test không nằm trong transaction nào, service `@Transactional` thông thường tự mở rồi commit trước khi trả về; query mới có thể thấy dữ liệu. Nếu outbox publisher chạy đồng thời và xóa/đánh dấu record ngay sau commit, assertion đếm outbox cần kiểm soát publisher **ngoài phạm vi** hoặc kiểm tra trạng thái event ledger thay vì giả định row luôn còn.

### 8.2. Kiểm tra rollback khi outbox insert lỗi

Gây lỗi **trên database thật** (chẳng hạn unique constraint hoặc CHECK constraint của outbox) sao cho transaction thất bại **sau khi Order được persist**:

```java
@Test
void givenOutboxConstraintViolation_whenCreating_thenNoOrderIsCommitted() {
    String externalId = "it-" + UUID.randomUUID();
    arrangeOutboxConstraintFailureFor(externalId);

    assertThatThrownBy(() ->
        service.create(new CreateOrder(externalId, "BOOK-1", 2))
    ).isInstanceOf(DataIntegrityViolationException.class);

    assertThat(countCommittedOrders(externalId)).isZero();
    assertThat(countCommittedOutboxEvents(externalId)).isZero();
}
```

`arrangeOutboxConstraintFailureFor` và các reader helpers là **giả định**, cần gây đúng constraint **trong transaction đang kiểm tra**; nếu setup lỗi trước lúc order insert thì test không chứng minh atomic rollback. Exception thực có thể là `TransactionSystemException`, `DataIntegrityViolationException` hoặc loại được ứng dụng map tùy thời điểm flush/commit; chọn assertion đủ chặt theo tầng thực mà không cố định stack trace không ổn định.

### 8.3. Vì sao không dùng mock OutboxRepository để chứng minh atomicity?

Một mock ném exception khi `outbox.save()` chứng minh service truyền lỗi/đi theo control flow đó; nhưng nó không chứng minh **PostgreSQL transaction đã rollback row**. Để kiểm tra atomicity thực, cần database thật, lỗi đến từ DB hoặc một tình huống transaction rollback thật, rồi quan sát committed state từ connection/transaction độc lập.

## 9. HTTP request trên cổng thật: transaction thuộc server thread

Với `@SpringBootTest(webEnvironment = RANDOM_PORT)`, HTTP client gửi request qua TCP đến embedded server. JUnit test method và HTTP request handler chạy ở **những thread khác nhau**. Nếu controller gọi `@Transactional` service, transaction của service thường được quản lý trên **server thread**, không phải transaction của JUnit method.

```mermaid
sequenceDiagram
    participant J as JUnit test thread
    participant HTTP as HTTP server thread
    participant DB as PostgreSQL
    J->>HTTP: POST /orders qua TCP
    HTTP->>DB: BEGIN
    HTTP->>DB: INSERT orders
    HTTP->>DB: INSERT outbox_events
    HTTP->>DB: COMMIT
    HTTP-->>J: 202 Accepted + orderId
    J->>DB: SELECT ở reader độc lập
    DB-->>J: Đã thấy dữ liệu committed
```

### 9.1. Mẫu test HTTP + PostgreSQL Testcontainers

```java
@Testcontainers
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
    properties = "order.outbox.publisher.enabled=false"
)
@ActiveProfiles("integration")
class CreateOrderHttpCommitIT {

    @Container
    static final PostgreSQLContainer<?> POSTGRES =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void dbProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", POSTGRES::getJdbcUrl);
        registry.add("spring.datasource.username", POSTGRES::getUsername);
        registry.add("spring.datasource.password", POSTGRES::getPassword);
    }

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;
    @LocalServerPort int port;

    @Test
    void givenValidRequest_whenPosting_thenResponseAndRowsAreCommitted() {
        String externalId = "it-" + UUID.randomUUID();

        ResponseEntity<CreateOrderResponse> response =
            http.postForEntity(
                "/orders",
                new CreateOrderRequest(externalId, "BOOK-1", 2),
                CreateOrderResponse.class
            );

        assertThat(port).isGreaterThan(0);
        assertThat(response.getStatusCode())
            .isEqualTo(HttpStatus.ACCEPTED);
        UUID orderId = Objects.requireNonNull(
            response.getBody()
        ).orderId();

        Integer orderCount = jdbc.queryForObject(
            "SELECT count(*) FROM orders WHERE id = ?",
            Integer.class, orderId
        );
        Integer outboxCount = jdbc.queryForObject(
            "SELECT count(*) FROM outbox_events WHERE aggregate_id = ?",
            Integer.class, orderId.toString()
        );

        assertThat(orderCount).isEqualTo(1);
        assertThat(outboxCount).isEqualTo(1);
    }
}
```

Đây là khung minh họa: tên HTTP endpoint, status 202, DTO, bảng/cột `aggregate_id` và cờ `order.outbox.publisher.enabled` là **contract giả định của ứng dụng**. Cờ chỉ có tác dụng nếu code sản phẩm thực sự đọc và dùng nó để điều khiển publisher. Đoạn code chưa hiển thị bean migrations, Spring Security hay Inventory/Kafka dependencies nếu application bắt buộc chúng phải tồn tại; hãy cấu hình đúng phạm vi.

**Điểm quan trọng:** không thêm `@Transactional` trên method này chỉ để cleanup. HTTP server đã commit row độc lập; rollback của test method không thu hồi row đó. Test nên dùng database/schema disposable hoặc cleanup chính xác theo `externalId` sau khi background jobs quiescent.

### 9.2. Nếu endpoint trả 202 trước khi DB commit thì sao?

Contract `202 Accepted` có thể chỉ hứa request **được tiếp nhận**, chứ chưa hoàn tất ghi DB hoặc workflow. Nếu implementation xử lý tạo order bất đồng bộ, truy vấn ngay sau response có thể chưa thấy row mà vẫn đúng contract.

Khi đó cần:

1. Xác định rõ lúc nào operation được coi là accepted/durable.
2. Chờ state có thể quan sát (`GET /orders/{id}`, DB committed query hoặc job status).
3. Dùng Awaitility với giới hạn thời gian hợp lý.
4. Không tự đổi bài test thành “commit đồng bộ” nếu API contract là deferred.

Hai test khác nhau — **API acceptance** và **eventual durable state** — cho bằng chứng khác nhau. Không gộp chúng trong một assertion không có mốc thời gian.

## 10. Reader độc lập: phân biệt query thật với cache và snapshot cũ

Để xác minh commit, nguồn quan sát cần đủ độc lập với nơi đang ghi. Với ứng dụng JPA, những nguồn gây nhầm:

| Kiểu đọc | Có thể thấy dữ liệu chưa commit? | Điểm cần kiểm soát |
| --- | --- | --- |
| `entityManager.find` trong writer TX | **Có** | First-level cache và own writes |
| `repository.find` trong cùng TX | **Có** | Dù `clear()`, vẫn cùng transaction |
| `JdbcTemplate` trong cùng test TX | **Có** | Spring có thể reuse connection thread-bound |
| `JdbcTemplate` **sau** `TestTransaction.end()` | Thông thường chỉ thấy committed state | Đúng datasource, isolation, transaction mới |
| `TransactionTemplate` độc lập sau writer completion | Có thể dùng để đọc committed state | Đảm bảo writer đã kết thúc, không join outer TX cũ |
| Truy vấn từ HTTP GET vào server | Thường là transaction/request riêng | Cache, consistency và replica path |
| Read replica | Có thể trễ so với primary | Replication lag, không suy thành rollback |

### 10.1. TransactionTemplate để viết fixture đã commit

Khi một test HTTP/Kafka cần order fixture **đã commit trước khi worker đọc**, có thể dùng một transaction setup độc lập:

```java
@Autowired TransactionTemplate transactionTemplate;
@Autowired OrderRepository orders;

String createCommittedOrderFixture() {
    String externalId = "it-" + UUID.randomUUID();

    transactionTemplate.executeWithoutResult(status ->
        orders.saveAndFlush(
            OrderFixtures.pendingOrder(externalId)
        )
    );
    // Sau executeWithoutResult thành công, transaction do
    // template khởi tạo đã hoàn tất nếu không join một outer TX.
    return externalId;
}
```

**Điều kiện:** test method không đang nằm trong transaction ngoài mà template dùng propagation `REQUIRED` để join. Nếu có outer test transaction, template mặc định có thể **tham gia** thay vì commit độc lập. Với setup riêng, cấu hình transaction template/transaction manager và propagation tường minh, hoặc thực hiện setup ngoài test-managed transaction. Không tự thêm `REQUIRES_NEW` ở mọi nơi: nó tạo transaction khác và có thể làm test che lỗi atomicity mà ta đang cố phát hiện.

### 10.2. TransactionTemplate cho committed read

Nếu cần đọc từ một transaction tách khỏi writer:

```java
@Autowired PlatformTransactionManager transactionManager;
@Autowired JdbcTemplate jdbc;

int countCommittedOrders(String externalId) {
    TransactionTemplate reader =
        new TransactionTemplate(transactionManager);
    reader.setPropagationBehavior(
        TransactionDefinition.PROPAGATION_REQUIRES_NEW
    );
    reader.setIsolationLevel(
        TransactionDefinition.ISOLATION_READ_COMMITTED
    );
    reader.setReadOnly(true);

    Integer count = reader.execute(status ->
        jdbc.queryForObject(
            "SELECT count(*) FROM orders WHERE external_order_id = ?",
            Integer.class,
            externalId
        )
    );
    return Objects.requireNonNull(count);
}
```

Ví dụ reader này dùng Spring transaction manager hỗ trợ JDBC datasource tương ứng. `REQUIRES_NEW` tách reader khỏi transaction đang gắn với test thread; **nếu writer chưa commit**, reader đúng ra *không thấy* row. Không dùng reader mới để chứng minh commit nếu chính việc gọi test method vẫn chưa hoàn tất transaction writer.

**Cẩn trọng connection pool:** `REQUIRES_NEW` giữ outer TX connection trong lúc lấy connection mới. Nếu pool chỉ có một connection và outer TX đang giữ connection, test có thể bị chặn/timeout vì cạn pool; cần thiết kế pool/transaction hợp lý. Không dùng read-only flag như một phương thức bảo mật hoặc như bằng chứng DB thực sự chặn writes.

### 10.3. Đọc thật chưa đủ nếu kiểm tra sai nguồn

Nếu `orders` được ghi vào PostgreSQL container A nhưng query của test kết nối PostgreSQL container B hoặc H2 mặc định, kết quả sai không có nghĩa writer rollback. Trước khi kết luận, kiểm tra effective JDBC URL, schema, datasource routing và transaction manager. Không ghi password/secret vào log để debug.

## 11. After-commit callback: khi nào nó chạy?

Spring transaction synchronization có những callback liên quan kết thúc giao dịch. Một `TransactionSynchronization` có thể đăng ký trong transaction đang active:

```java
@Transactional
public OrderId create(CreateOrder command) {
    OrderId id = persistOrderAndOutbox(command);

    TransactionSynchronizationManager.registerSynchronization(
        new TransactionSynchronization() {
            @Override
            public void afterCommit() {
                auditPublisher.signalCommitted(id);
            }
        }
    );
    return id;
}
```

**Đọc đúng ý nghĩa:** `afterCommit()` được gọi **sau khi transaction manager commit thành công** ở một transaction synchronization phù hợp, nhưng trước khi toàn bộ quá trình cleanup/completion kết thúc. Nó không làm `auditPublisher.signalCommitted` trở thành một phần của PostgreSQL transaction vừa commit.

### 11.1. Các giai đoạn và điều gì đã chắc chắn

| Hook / phase | Thời điểm mang tính khái niệm | Được phép kết luận |
| --- | --- | --- |
| `beforeCommit(...)` | Trước thử commit | Transaction **chưa** commit, hook có thể được gọi rồi rollback |
| `beforeCompletion()` | Trước completion | Không chứng minh outcome thành công |
| `afterCommit()` | Sau commit thành công | Writer TX đã commit; external side effect vẫn có thể lỗi |
| `afterCompletion(status)` | Sau completion commit hoặc rollback | Biết status manager quan sát; dùng để cleanup |
| `@TransactionalEventListener(AFTER_COMMIT)` | Listener gắn phase sau commit | Side effect listener chạy theo framework scheduling/registration, không tự mang atomicity |

Không giả định mọi transaction manager, event publication mechanism và async executor đều có chính xác timing giống nhau. Tên callback cũng không phải câu trả lời về **độ bền Kafka event** hoặc HTTP request đã tới provider.

### 11.2. Một lỗi quan trọng: afterCommit ném exception

Giả sử service đã commit order rồi `afterCommit` gọi một notifier đồng bộ và notifier ném exception. Transaction database **không bị rollback ngược thời gian** chỉ vì notifier fail. Tùy cách transaction manager/callback và exception mapping, exception sau commit có thể truyền ra call stack khiến HTTP endpoint trả 500, dù order đã commit.

Đây là case phải kiểm tra:

- **DB state:** order/outbox row có thể đã commit.
- **HTTP response:** có thể báo lỗi dù commit thành công.
- **Retry:** client có thể gửi lại request, dễ tạo duplicate nếu không có idempotency.
- **Observability:** log cần phân biệt `COMMITTED_BUT_NOTIFICATION_FAILED` với `ORDER_TRANSACTION_ROLLED_BACK`.

Nếu hệ thống không cho phép trạng thái này làm mất event, hãy dùng transactional outbox hoặc cơ chế durable intent thay vì coi một callback trong RAM là bảo đảm delivery.

## 12. @TransactionalEventListener: event trong memory và phase sau commit

Spring có `@TransactionalEventListener` để chạy event listener theo phase của transaction:

```java
public record OrderCreatedDomainEvent(
    UUID orderId, String externalId
) {}

@Service
class OrderService {
    private final ApplicationEventPublisher events;

    @Transactional
    public OrderId create(CreateOrder command) {
        OrderId id = persistOrderAndOutbox(command);
        events.publishEvent(new OrderCreatedDomainEvent(
            id.value(), command.externalId()
        ));
        return id;
    }
}

@Component
class OrderCreatedListener {
    @TransactionalEventListener(
        phase = TransactionPhase.AFTER_COMMIT
    )
    public void onCreated(OrderCreatedDomainEvent event) {
        // Được gọi theo after-commit phase,
        // nhưng chưa phải durable broker delivery.
        metrics.incrementOrdersCommitted();
    }
}
```

Các collaborators/method `persistOrderAndOutbox` và `metrics` là minh họa. Event được publish qua Spring application event bus trong process; nó **không** mặc nhiên là Kafka record và không tồn tại bền vững qua process crash.

### 12.1. Các phase khác nhau

| Phase | Phù hợp | Rủi ro |
| --- | --- | --- |
| `BEFORE_COMMIT` | Kiểm tra/sửa một phần state cần gắn với transaction | Transaction vẫn có thể rollback; không gửi email/Kafka như “đã commit” |
| `AFTER_COMMIT` | Ghi metric, phát signal kích hoạt xử lý durable outbox | Chưa bảo đảm delivery; callback crash/error sau commit |
| `AFTER_ROLLBACK` | Cleanup/telemetry cho transaction thất bại | Không dùng như bằng chứng order đã commit |
| `AFTER_COMPLETION` | Cleanup bất kể commit/rollback | Cần kiểm tra outcome nếu behavior khác nhau |

Mặc định `@TransactionalEventListener` có thể **không được gọi** nếu không có transaction đang hoạt động, trừ khi dùng `fallbackExecution = true` theo thiết kế phù hợp. Test nên kiểm tra cả đường **có transaction** và **không có transaction** nếu application cần cả hai; không bật fallback chỉ để che lỗi event publication sai ranh giới.

### 12.2. Không đặt DB write thiếu transaction trong afterCommit

Một điểm dễ bỏ sót: tại phase after-commit, transactional resources có thể **vẫn đang bound với thread** trước cleanup. Code ghi DB trong listener có thể tham gia resource cũ nhưng không có commit tiếp theo để persist như người viết kỳ vọng.

Nếu sau commit thực sự cần **một DB transaction mới**, hãy chuyển thao tác vào bean/proxy khác có `@Transactional(propagation = REQUIRES_NEW)` hoặc dùng transaction template với propagation tương ứng:

```java
@Service
class PostCommitAuditWriter {
    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void recordCommittedOrder(UUID orderId) {
        auditRepository.save(new AuditRecord(orderId));
    }
}
```

`PostCommitAuditWriter` cần được gọi **qua Spring proxy từ bean khác**, không tự gọi một method `@Transactional` trên cùng object (`self-invocation`) rồi mong AOP bật `REQUIRES_NEW`. Và hãy nhớ: audit mới là **transaction độc lập**, nên nếu nó fail, transaction order trước đó vẫn đã commit.

### 12.3. @Async làm thay đổi cách kiểm tra

Nếu listener chạy qua `@Async` hoặc một executor, test thread không thể giả định callback xong ngay sau method service trả về. Dùng Awaitility/observable marker để chờ completion, cấu hình executor và lỗi theo policy. `@TransactionalEventListener` không tự bảo đảm exception của một async callback được ném lại về HTTP caller.

Đừng viết test theo cách đếm `verify(notificationService).send(...)` ngay lập tức rồi gọi đó là chắc chắn “sau commit” nếu listener thực thi bất đồng bộ. Cần quan sát **commit đã xảy ra trước** thời điểm listener bắt đầu hoặc để side effect chỉ được đọc từ committed outbox.

## 13. Phân biệt REQUIRES_NEW, REQUIRED và transaction gốc

Trong Spring, propagation quyết định operation có tham gia transaction hiện tại hay tạo transaction khác. Một số trường hợp thường gây lỗi:

| Propagation | Khi đang có outer transaction | Hệ quả cần test |
| --- | --- | --- |
| `REQUIRED` | Tham gia transaction hiện tại | Một rollback của outer có thể rollback toàn bộ writes cùng TX |
| `REQUIRES_NEW` | Suspend outer và mở transaction độc lập | Inner commit có thể tồn tại dù outer rollback |
| `NESTED` | Dùng savepoint khi transaction manager/driver hỗ trợ | Không tương đương một global transaction độc lập |
| `NOT_SUPPORTED` | Chạy ngoài transaction hiện tại | DB actions có thể auto-commit từng statement |
| `MANDATORY` | Yêu cầu transaction đang tồn tại | Có thể fail rõ khi được gọi sai ngữ cảnh |

Đừng đồng nhất `NESTED` và `REQUIRES_NEW`. Trong một transaction JDBC có savepoint, rollback về savepoint không mở commit visibility độc lập; support của Spring/JPA/transaction manager khác nhau.

### 13.1. Ví dụ “audit commit nhưng order rollback”

```java
@Service
class OrderWorkflow {
    private final AuditService audit;
    private final OrderRepository orders;

    @Transactional
    public void createThenFail(String externalId) {
        orders.save(OrderFixtures.pendingOrder(externalId));
        audit.recordAttempt(externalId); // REQUIRES_NEW
        throw new IllegalStateException("simulate business failure");
    }
}

@Service
class AuditService {
    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void recordAttempt(String externalId) {
        auditRepository.save(new AttemptRecord(externalId));
    }
}
```

Nếu dùng hai bean qua Spring AOP proxy, cùng transaction manager và một database hỗ trợ transaction phù hợp, `recordAttempt` có thể commit độc lập; outer order transaction rollback. Test nên query **cả hai bảng sau khi method fail**:

- `orders` không có row của externalId.
- `attempt_audit` có row đã commit theo contract.

Nhưng nếu audit inner transaction **phải đọc row order chưa commit của outer** để tạo FK, nó thường không thấy row đó; test cần thiết kế schema và sequencing đúng. Tránh dùng `REQUIRES_NEW` làm “phương pháp sửa lỗi listener” mà không xét isolation, FK và connection pool.

### 13.2. Checked exception, runtime exception và rollback rules

Mặc định Spring `@Transactional` thường rollback khi một unchecked `RuntimeException` hoặc `Error` thoát ra, còn checked exception có thể không gây rollback trừ khi cấu hình `rollbackFor` hoặc rule tương ứng. Ngoài ra, code có thể `catch` exception rồi không đánh dấu rollback-only, dẫn đến commit một phần theo logic.

Khi test, đừng chỉ gây **một** loại exception rồi suy rằng “mọi lỗi đều rollback”. Kiểm tra các lớp lỗi domain và rollback rules thực của ứng dụng; phát hiện transaction bị đánh dấu rollback-only có thể dẫn tới `UnexpectedRollbackException` khi outer cố commit.

## 14. Transactional outbox: biến ý định gửi event thành dữ liệu bền vững

Một event listener `AFTER_COMMIT` gọi Kafka trực tiếp vẫn có khoảng trống lỗi:

```text
1. PostgreSQL COMMIT thành công.
2. Process crash trước khi afterCommit callback gửi Kafka.
3. Không còn event trong RAM để gửi lại.
```

**Transactional outbox** lưu một bản ghi cần publish cùng transaction với order:

```mermaid
sequenceDiagram
    participant APP as OrderService
    participant DB as PostgreSQL
    participant POLL as Outbox Publisher
    participant K as Kafka
    APP->>DB: BEGIN
    APP->>DB: INSERT orders
    APP->>DB: INSERT outbox_events
    APP->>DB: COMMIT
    DB-->>APP: Committed
    POLL->>DB: SELECT unpublished committed events
    DB-->>POLL: Event payload / key / ID
    POLL->>K: Produce event
    K-->>POLL: Acknowledgement
    POLL->>DB: Mark published / update attempt
```

Đây là kiến trúc **at-least-once publication** thường gặp; nếu publisher crash sau Kafka ack nhưng trước khi đánh dấu published, event có thể được gửi lại. Không tuyên bố exactly-once business effect chỉ vì có outbox. Consumer phải idempotent hoặc có cơ chế dedupe/business invariant đủ mạnh.

### 14.1. Test outbox có ba mục tiêu khác nhau

1. **Atomic persistence:** `orders` và `outbox_events` cùng commit hoặc cùng rollback trên PostgreSQL thật.
2. **Outbox publisher delivery:** publisher đọc **committed** outbox record, gửi broker thật, nhận acknowledgement và cập nhật trạng thái outbox.
3. **Consumer outcome:** consumer xử lý event, cập nhật business state/idempotency record đã commit; duplicate delivery không gây tác dụng phụ trùng.

Không gộp ba mục tiêu vào một test chỉ gọi `service.create()` rồi `verify(kafkaTemplate).send`. Một mock send không chứng minh broker hoặc consumer.

### 14.2. Kiểm tra “không publish trước commit”

Để chứng minh publisher không thấy outbox chưa commit:

- Tạo order/outbox trong một transaction **đang mở** trên PostgreSQL primary.
- Cho publisher thử polling qua **connection khác** ở isolation thích hợp.
- Assert publisher chưa nhận row/event này khi transaction chưa commit.
- Commit transaction.
- Cho publisher poll tiếp; assert event được chọn/gửi theo policy.

**Lưu ý:** nếu cùng test thread dùng Spring `JdbcTemplate` mà vô tình join writer transaction, reader có thể thấy row chưa commit và test cho kết luận sai. Tách transaction/connection có chủ đích; không sử dụng `Thread.sleep` để thay một checkpoint đồng bộ đáng tin.

### 14.3. Publisher marking strategy cũng cần được kiểm tra

Nếu publisher dùng `SELECT ... FOR UPDATE SKIP LOCKED` để phối hợp nhiều workers, cần kiểm tra worker concurrency và lock behavior trên PostgreSQL thật; H2 hoặc mock repository có thể không mô phỏng đúng. Khi Kafka send lỗi, record phải còn có thể retry; không mark published trước khi có bằng chứng send theo policy. Nếu broker ack đến rồi update DB fail, retry có thể tạo duplicate — test cần xác minh consumer idempotency.

## 15. Kafka: broker acknowledgement không phải consumer commit

Một `KafkaTemplate.send(...)` thường trả về future; việc **gọi method** khác với việc future hoàn tất. Producer acknowledgement theo `acks`/idempotence/config cho biết broker đã nhận ghi theo hợp đồng Kafka producer, nhưng **không bảo đảm business consumer đã commit dữ liệu**.

```java
@Test
void givenCommittedOutbox_whenPublishing_thenBrokerReceivesEvent()
        throws Exception {
    String eventId = UUID.randomUUID().toString();
    String orderId = "it-" + UUID.randomUUID();

    SendResult<String, String> ack = kafkaTemplate
        .send(
            "order.created.it",
            orderId,
            eventJson(eventId, orderId)
        )
        .get(10, TimeUnit.SECONDS);

    assertThat(ack.getRecordMetadata().topic())
        .isEqualTo("order.created.it");
}
```

Đoạn code minh họa cần Kafka Testcontainers, topic test riêng, `KafkaTemplate<String,String>`, serializer và helper `eventJson`. Gọi `get(10, SECONDS)` trong **JUnit test thread** có timeout là một cách kiểm tra broker ack, không phải pattern nên áp vào Reactor Netty event-loop hoặc production business logic. Với Spring Kafka version khác nhau, API future và `SendResult` có thể khác; chọn theo dependencies thực.

**Bằng chứng:** broker producer API trả ack của record gửi đi. **Chưa phải bằng chứng:** consumer đúng group đã nhận, xử lý, commit offset và cập nhật PostgreSQL.

### 15.1. Kafka consumer integration trên Testcontainers

```java
@Testcontainers
@SpringBootTest
class OrderConsumerIT {
    @Container
    static final KafkaContainer KAFKA =
        new KafkaContainer(
            DockerImageName.parse("confluentinc/cp-kafka:7.8.0")
        );

    @DynamicPropertySource
    static void broker(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.kafka.bootstrap-servers",
            KAFKA::getBootstrapServers
        );
    }
}
```

Đây là hạ tầng minh họa, chưa phải test hoàn chỉnh. Một số phiên bản Testcontainers cung cấp `ConfluentKafkaContainer` thay cho lớp ở ví dụ; phải chọn module/API/image tương thích. Ngoài broker, consumer có thể cần PostgreSQL Testcontainers, migrations và HTTP Inventory stub để startup đủ dependency.

Một bài test consumer có ý nghĩa nên:

1. Đảm bảo Kafka topic đã tạo và listener được assign trước khi publish.
2. Dùng `eventId`, `orderId` và key riêng theo test; nếu broker dùng chung, cân nhắc topic/group isolation.
3. Gửi event qua producer thật và đợi broker ack khi phạm vi bao gồm publisher.
4. Chờ consumer hoàn tất bằng **business state đã commit**, không chỉ bằng một method mock được gọi.
5. Nếu gửi lại cùng event, assert idempotency effect.

**Đừng nhầm commit offset với commit DB.** Một consumer có thể commit DB rồi crash trước khi commit offset (event sẽ phát lại); hoặc commit offset sai thời điểm trước khi DB commit (có nguy cơ mất hiệu ứng). Dùng test fault injection để kiểm tra chính sách ordering/retry.

### 15.2. Nếu dùng Kafka transactions thì sao?

Kafka producer transactions có thể phối hợp một số thao tác Kafka `send`/offset theo API, nhưng **không tự tạo một global ACID transaction với PostgreSQL và Inventory HTTP**. Ngay cả khi producer có `transactional.id` và broker có exactly-once processing semantics ở một topology Kafka phù hợp, business side effects bên ngoài vẫn cần cơ chế idempotency/outbox/saga theo phạm vi.

Không khẳng định “đã bật Kafka transactions nên order row và reservation bên ngoài luôn atomic”. Hãy kiểm tra từng commit boundary và failure window.

## 16. HTTP side effect sau commit: gọi Inventory không phải một phần của DB TX

Một tác dụng phụ phổ biến sau khi nhận Kafka event là gọi Inventory HTTP API. Trong một test dùng WireMock/MockWebServer trên port thật, ta có thể quan sát:

- HTTP client thực gửi đúng method/path/headers/body.
- Request có `Idempotency-Key` ổn định khi retry.
- Provider stub nhận request theo request journal.
- Response 201/409/429/503 được map đúng domain state.
- Consumer commit trạng thái cuối tương ứng vào PostgreSQL.

Nhưng **HTTP stub request journal không chứng minh provider production đã tạo reservation**. Muốn kiểm tra business effect thực của Inventory provider, cần một provider integration test với database hoặc API quan sát được thuộc provider trong test environment được phép.

### 16.1. Gửi request trước DB commit tạo rủi ro gì?

Giả sử một `@Transactional` service làm:

```java
@Transactional
public void reserveAndCreateOrder(CreateOrder command) {
    inventoryClient.reserve(command);  // HTTP side effect bên ngoài
    orderRepository.save(Order.pending(command));
    // DB có thể rollback sau khi Inventory đã giữ hàng.
}
```

Nếu transaction PostgreSQL rollback do constraint, Inventory **vẫn có thể đã giữ hàng**. Không thể dùng `@Transactional` để thu hồi HTTP side effect.

Các hướng thiết kế tốt hơn tùy domain:

- **Transactional outbox:** commit order + durable intent, xử lý Inventory sau qua consumer và state machine.
- **Saga/compensation:** nếu reservation đã xảy ra rồi bước sau fail, thực thi hoàn tác được thiết kế (ví dụ release reservation), có retry/idempotency.
- **Idempotency + reconciliation:** khi response mất/timeout, đọc trạng thái theo operation key trước khi lặp side effect.

### 16.2. Timeout hoặc HTTP 500 không bảo đảm DB rollback

Nếu Inventory xử lý thành công rồi TCP bị ngắt trước response, client thấy timeout nhưng reservation có thể đã tồn tại. Tương tự, Order commit DB rồi callback sau commit lỗi, client có thể thấy HTTP 500 dù order đã commit. Test nên có case **client không biết kết quả nhưng business effect đã xảy ra**:

```text
Client POST order
  -> Order COMMIT
  -> afterCommit notifier lỗi
  -> Client nhận error / không nhận response
  -> Client retry với cùng Idempotency-Key
  -> Kỳ vọng: không có duplicate order hay reservation
```

Không thiết kế test theo giả định “mọi timeout đồng nghĩa transaction không commit”. Sự không chắc chắn ở biên giới mạng là lý do cần idempotency key, correlation ID và khả năng kiểm tra committed state.

### 16.3. WireMock 503 khác connection refused

Một stub trả HTTP 503 nghĩa là HTTP server **đã nhận request và trả status**. Connection refused/DNS/TLS failure nghĩa là không có response HTTP hợp lệ. Để kiểm tra resilience sau commit, phải tạo fault ở đúng tầng: WireMock response cho 503/malformed JSON, fault proxy như Toxiproxy hoặc socket server setup cho TCP reset/timeout, HTTPS test server cho TLS.

## 17. Ma trận lỗi: trước commit, tại commit và sau commit

Để biết test cần assert gì, phân loại lỗi theo **mốc thời gian**:

| Thời điểm lỗi | PostgreSQL order/outbox | Kafka/HTTP effect | Assertion trọng tâm |
| --- | --- | --- | --- |
| Validation thất bại trước DB write | Không tạo row | Không tạo effect | HTTP 400, committed DB không có record |
| Unique constraint fail khi flush | Transaction rollback theo policy | Không được phát event đã commit | Không có committed order/outbox |
| Outbox insert fail sau order insert | **Cả hai rollback** nếu cùng TX | Không được gửi event như đã commit | Atomicity trên PostgreSQL thật |
| DB commit fail (ví dụ deferred constraint) | Không có commit thành công | Không được coi như order thành công | Assert commit failure, không nhầm với flush success |
| Commit thành công, callback notifier lỗi | **Đã commit** | Notifier có thể chưa chạy xong | Query committed state; retry/idempotency |
| Commit thành công, process crash trước publish | **Đã commit**, outbox tồn tại | Kafka chưa nhận | Publisher có thể hồi phục và publish từ outbox |
| Kafka broker từ chối send | Order/outbox đã commit | Chưa có broker ack | Outbox còn retryable, không mark published sớm |
| Kafka ack xong, update outbox fail | Order/outbox đã commit | Broker có thể đã nhận event | Redelivery có thể xảy ra; consumer idempotency |
| Consumer DB commit xong, offset commit fail | Consumer state **đã commit** | Event có thể được giao lại | Dedupe/idempotency trên reprocessing |
| Inventory xử lý request nhưng response timeout | Order có thể đã commit | Reservation có thể đã xảy ra | Reconciliation/idempotency, không mặc định retry an toàn |
| Consumer crash trước DB commit | Order còn PENDING hoặc state trước đó | Provider side effect có thể đã xảy ra | State machine, retry/compensation theo contract |

### 17.1. Test mỗi “cửa sổ lỗi” một cách kiểm soát

Không đủ để chỉ dùng `throw new RuntimeException()` ở đầu method. Test muốn chứng minh rollback của outbox phải đảm bảo **order insert đã diễn ra trong cùng transaction rồi outbox write mới lỗi**. Test muốn chứng minh Kafka ack–DB marker gap phải đảm bảo **broker đã ack trước khi marker DB update thất bại**.

Các cách tạo fault có chủ đích:

- Database constraint / trigger test fixture / fail point trong repository adapter để gây lỗi sau bước cụ thể.
- Một publisher test seam hoặc callback kiểm soát checkpoint trước/ sau Kafka acknowledgement.
- WireMock response scenarios để tạo 503→201; Toxiproxy cho latency/reset ở tầng socket.
- Consumer process/state machine test seam để tái hiện “DB commit xong, offset chưa commit”.
- Barrier/latch có giới hạn để tạo race condition có kiểm soát thay vì `Thread.sleep`.

Không làm những test phá process/kill broker chung một cách ngẫu nhiên trong suite parallel; dùng resource test riêng và cleanup/stop policy rõ ràng.

### 17.2. “Không có side effect” cần đợi đúng quãng quan sát

Một assertion `count == 0` được thực hiện **ngay lập tức** có thể xanh dù background publisher sẽ tạo event một giây sau. Đối với yêu cầu “không bao giờ publish sau rollback”, test cần một cách quan sát hoặc đồng bộ:

1. Gây rollback rồi biết transaction đã hoàn tất.
2. Chạy/drain publisher theo cơ chế điều khiển được, hoặc quan sát một cửa sổ xử lý đã định theo SLA.
3. Assert không có committed outbox record/event của transaction đã rollback.
4. Kiểm tra publisher không phát record có correlation ID đó.

Không nên dùng `Thread.sleep(5000)` để gọi đó là bằng chứng tuyệt đối “không bao giờ”; với event-driven test, kiểm tra durable source, publisher checkpoint và invariant thường mạnh hơn một phép chờ im lặng tùy ý.

## 18. Chờ tác dụng phụ sau commit: Awaitility và committed reads

Tác dụng phụ qua Kafka, outbox, retry, HTTP hoặc scheduler thường **eventually consistent**. Để kiểm chứng, đợi điều kiện nghiệp vụ trong giới hạn và query **committed state**:

```java
@Test
void givenInventoryReserved_whenOrderIsCommitted_thenEventuallyConfirmed() {
    String externalId = "it-" + UUID.randomUUID();
    arrangeInventorySuccess(externalId);

    UUID orderId = submitOrderViaHttp(externalId);

    await()
        .atMost(Duration.ofSeconds(20))
        .pollInterval(Duration.ofMillis(200))
        .untilAsserted(() -> {
            String status = readCommittedOrderStatus(orderId);
            assertThat(status).isEqualTo("CONFIRMED");
        });

    verifyInventoryReceivedOperation(externalId);
}
```

Các helpers `arrangeInventorySuccess`, `submitOrderViaHttp`, `readCommittedOrderStatus` và `verifyInventoryReceivedOperation` chỉ là API minh họa. Test thực phải bật Kafka/outbox/consumer, chạy Testcontainers và HTTP stub đúng topology, đợi readiness trước khi publish.

### 18.1. Vì sao không đọc JPA entity đã load từ trước?

Một entity được load vào persistence context của test có thể vẫn giữ trạng thái `PENDING` dù consumer transaction đã commit `CONFIRMED`. Muốn kiểm tra trạng thái cuối, dùng reader transaction mới, `EntityManager.clear()/refresh` với transaction phù hợp hoặc HTTP GET gọi service đọc database. `clear` không thay thế **transaction isolation**; đừng giữ một `REPEATABLE READ` snapshot cũ trong vòng polling.

### 18.2. Timeout của polling có ý nghĩa gì?

`Awaitility.atMost(...)` là **deadline của test** để quan sát kết quả; không tự sửa retry policy của producer/consumer hoặc read timeout của Inventory client. Tính thời gian dựa trên policy backoff, startup readiness và CI budget. Đặt timeout quá ngắn gây flaky, quá dài làm lỗi cấu hình khó phát hiện; luôn log status cuối, eventId, attempts và relevant error code khi fail.

### 18.3. Chờ “sau commit” không đồng nghĩa với “sau test method”

Trong synchronous `@Transactional` service, method có thể trả về sau commit do Spring AOP wrapping. Trong HTTP endpoint reactive/asynchronous hoặc một workflow dựa trên queues, method có thể trả về **trước khi** DB commit ở một operation riêng. Nói rõ mốc cần chờ: service TX completion, durable outbox, Kafka ack, consumer DB commit hoặc provider effect.

## 19. Kiểm tra @TransactionalEventListener đúng phase

Một test phase listener không nên chỉ `verify(listener).handle(...)`, vì như vậy chưa biết handler chạy trước hay sau commit. Muốn chứng minh **AFTER_COMMIT**:

### 19.1. Xây một listener quan sát committed state

```java
@Component
class CommittedOrderProbe {
    private final JdbcTemplate jdbc;
    private final BlockingQueue<UUID> observed =
        new LinkedBlockingQueue<>();

    @TransactionalEventListener(
        phase = TransactionPhase.AFTER_COMMIT
    )
    public void onCreated(OrderCreatedDomainEvent event) {
        UUID id = event.orderId();
        Integer count = readUsingIndependentTransaction(id);
        if (count != null && count == 1) {
            observed.add(id);
        }
    }

    // Hàm readUsingIndependentTransaction() được minh họa,
    // phải tách khỏi transaction gốc bằng transaction manager
    // /connection phù hợp.
}
```

`readUsingIndependentTransaction` là helper cần hiện thực đúng isolation (ví dụ `TransactionTemplate` với `REQUIRES_NEW` hoặc một datasource reader); chỉ có `JdbcTemplate` field **không tự làm một truy vấn độc lập** khi resource cũ vẫn bound trong after-commit callback. `BlockingQueue` là probe minh họa cho bài test, không phải hệ thống messaging bền vững.

### 19.2. Kiểm tra đường rollback không kích hoạt afterCommit

Hai ca bổ sung cho nhau:

1. **Commit case:** tạo order transaction, chờ probe nhận `orderId`, reader độc lập thấy committed row.
2. **Rollback case:** gây lỗi transaction, assert probe **không có** `orderId` đó; reader độc lập không thấy row.

Việc chứng minh “không nhận được event” cần cơ chế kiểm soát executor/phase hoặc một time window hợp lý, không chỉ `queue.poll()` tức thì. Trong một listener đồng bộ cùng thread, sau khi transaction completion trả về có thể kiểm tra state; với `@Async`, cần awaiting/coordination trước khi kết luận.

### 19.3. Tại sao queue in-memory chỉ là probe?

Queue trong JVM giúp test quan sát listener, nhưng nếu process crash sau DB commit, queue có thể mất dữ liệu. Một test dùng probe chỉ cho bằng chứng về callback phase, **không chứng minh reliable event delivery**. Kiểm thử durable publication phải dựa trên outbox/queue broker thật.

## 20. Fixture và cleanup khi dữ liệu đã commit

Test commit thật khác repository slice rollback-by-default: sau một API HTTP request hoặc một `@Commit` test, dữ liệu vẫn có thể tồn tại trong PostgreSQL test database. Cần quy định quyền sở hữu:

| Tài nguyên | Chủ sở hữu trong test | Phương án cô lập/cleanup |
| --- | --- | --- |
| Order và outbox row | `externalOrderId`/aggregate ID duy nhất | Cleanup theo ID theo thứ tự FK hoặc disposable schema |
| Kafka event | Topic/event ID/group của suite | Topic/group namespace hoặc broker disposable |
| Consumer idempotency record | Operation key từ test | Cleanup cùng operation hoặc database riêng |
| Inventory HTTP stub | Test class/instance | Reset mappings, scenarios, journal đúng scope |
| Retry job | Scheduler/test workflow | Đợi quiescent, cancel đúng job hoặc cô lập scheduler |
| Spring context/DataSource | TestContext | Vòng đời container tương thích cached context |
| File/cache/Redis key | Prefix/namespace test | Xóa chính xác key, TTL hoặc isolated instance |

### 20.1. Dọn row phải xét quan hệ và hoạt động nền

```java
void deleteOrderFixture(UUID orderId) {
    transactionTemplate.executeWithoutResult(status -> {
        jdbc.update(
            "DELETE FROM outbox_events WHERE aggregate_id = ?",
            orderId.toString()
        );
        jdbc.update(
            "DELETE FROM orders WHERE id = ?",
            orderId
        );
    });
}
```

Đây là cleanup minh họa, giả định schema outbox và khóa ngoại đúng. Hệ thống thực có thể còn `inventory_reservations`, `inbox_dedup`, retry records hoặc audit rows với FK; cleanup phải theo quan hệ thật và chỉ xóa dữ liệu test sở hữu. Nếu `transactionTemplate` join một test transaction vẫn rollback, cleanup có thể không được commit; chọn setup phù hợp.

**Cảnh báo:** đừng cleanup trong `@AfterEach` khi consumer vẫn đang xử lý order. Nếu worker cập nhật row sau cleanup, test khác có thể thấy dữ liệu được tạo lại hoặc error rò ra ngoài. Chờ workflow quiescent hoặc dùng database/schema độc lập theo test.

### 20.2. Chạy song song: không TRUNCATE bảng chung

Với suite parallel, `TRUNCATE orders CASCADE` ở teardown của test A có thể xóa dữ liệu của test B. Dùng một trong các cách:

- Mỗi test có business key riêng và cleanup có điều kiện.
- Một schema/database riêng cho từng test class hoặc worker khi cần.
- Testcontainers theo class/JVM với isolation rõ; những test destructive chạy riêng.
- Giảm parallelism cho nhóm test cùng mutable global resource không thể cô lập.

Không giả định UUID riêng giải quyết được mọi race: publisher có thể quét **mọi pending outbox**, scheduler có thể dùng global lock, WireMock reset có thể xóa mọi mappings. Cần xem toàn bộ shared state.

### 20.3. @DirtiesContext không xóa dữ liệu DB

`@DirtiesContext` khiến Spring TestContext không tái sử dụng context đã đánh dấu dirty, nhưng không tự `TRUNCATE` PostgreSQL, reset Kafka offset hoặc clear WireMock scenarios. Không dùng nó như một chiến lược data cleanup. Nó hữu ích khi context thực sự có state/endpoint cũ hoặc bean configuration cần khởi tạo lại; áp dụng rộng làm suite chậm.

## 21. Spring context cache và vòng đời Testcontainers

Nếu class A dùng `@Container static` PostgreSQL, sau class Testcontainers extension có thể stop container A. Spring TestContext vẫn có thể giữ ApplicationContext với `DataSource` trỏ tới mapped port A; class B có configuration cache tương tự và container B mới, nhưng context cũ vẫn trỏ port đã dừng.

```mermaid
sequenceDiagram
    participant A as Test Class A
    participant DB1 as PostgreSQL A
    participant CTX as Cached Spring Context
    participant B as Test Class B
    participant DB2 as PostgreSQL B
    A->>DB1: Start at mapped port P1
    A->>CTX: DataSource(P1)
    A->>DB1: Stop after class
    B->>DB2: Start at mapped port P2
    B->>CTX: Reuse DataSource(P1)
    CTX--xDB1: Connection refused
```

Hai thiết kế thường an toàn hơn:

1. **Singleton container theo test JVM** có vòng đời ít nhất bằng context được chia sẻ; giữ cleanup dữ liệu theo test.
2. **Container và Spring context theo class**: cấu hình cache/context khác nhau hoặc `@DirtiesContext` có chủ đích để không tái sử dụng datasource cũ.

Không coi `@DynamicPropertySource` là cam kết mọi bean sẽ tự cập nhật khi mapped port đổi: một `DataSource` singleton thường giữ URL đã dùng lúc bean được tạo. Đối với bài commit thực, lỗi `Connection refused` ở reader class thứ hai không phải bằng chứng transaction chưa commit; đó có thể là **lifecycle mismatch**.

## 22. Phân biệt kết quả HTTP, database, Kafka và external provider

Một full-flow test có bốn “vùng sự thật”:

| Tầng | Điều kiểm chứng | Cách đo |
| --- | --- | --- |
| HTTP ingress | Client được chấp nhận/từ chối theo contract | HTTP status, headers, body |
| PostgreSQL | Durable domain state và atomicity | Committed read qua transaction độc lập |
| Kafka | Event record được publish/tiếp nhận | Broker ack, consumer subscription/record |
| Inventory HTTP | Reservation request/effect được xử lý | Stub request journal hoặc provider test state |

**Không tráo assertion giữa các tầng**:

- HTTP 202 không đủ thay cho DB commit.
- Committed outbox không đủ thay cho broker ack.
- Broker ack không đủ thay cho consumer DB commit.
- HTTP 201 từ WireMock không đủ thay cho provider production tạo reservation.
- Consumer DB `CONFIRMED` không tự chứng minh network provider side effect không bị nhân đôi trừ khi có idempotency assertion.

Test không cần chứng minh mọi tầng cùng lúc, nhưng tên và kết luận phải đúng phạm vi. Ví dụ:

| Tên test | Phạm vi bằng chứng đúng |
| --- | --- |
| `whenFlushing_thenUniqueConstraintRejectsDuplicate()` | SQL/constraint trong transaction test |
| `whenServiceReturns_thenOrderAndOutboxAreCommitted()` | Commit/atomicity khi service synchronous |
| `whenPostingViaHttp_thenCommittedOrderIsVisible()` | HTTP server thread và committed DB state |
| `whenPublishingOutbox_thenKafkaBrokerAcknowledges()` | Durable outbox → producer/broker |
| `whenConsumingEvent_thenOrderEventuallyConfirmed()` | Kafka consumer và committed final business state |
| `whenRetryingInventory_thenSameOperationKeyHasSingleEffect()` | HTTP retry và idempotency qua ranh giới đã quan sát |

## 23. Chẩn đoán commit hoặc after-commit side effect không đúng

```mermaid
flowchart TD
    A["Test tuyên bố commit hoặc side effect nhưng thất bại"] --> B{"Writer TX đã hoàn tất chưa?"}
    B -->|Chưa| C["Kiểm tra flush, test TX rollback, async timing"]
    B -->|Rồi| D{"Reader độc lập thấy committed state?"}
    D -->|Không| E["Kiểm tra rollback, isolation, schema, datasource/replica"]
    D -->|Có| F{"Outbox row / afterCommit signal có?"}
    F -->|Không| G["Kiểm tra event publication, phase, cờ publisher"]
    F -->|Có| H{"Kafka ack/consumer effect có?"}
    H -->|Không| I["Kiểm tra broker, topic, group, listener, retry"]
    H -->|Có| J{"External Inventory effect đúng?"}
    J -->|Không| K["Kiểm tra HTTP status, timeout, idempotency"]
    J -->|Có| L["PASS theo phạm vi đã định"]
```

### Lỗi A: Repository test đọc thấy row, test HTTP không thấy

Repository test có thể dùng transaction của JUnit chưa commit; HTTP server thread dùng connection khác nên không thấy. Dùng fixture đã commit nếu HTTP handler phải đọc nó, hoặc tạo dữ liệu qua HTTP trước. Không tắt transaction isolation để “cho thấy row”.

### Lỗi B: saveAndFlush xanh, cuối test DB rỗng

Nếu test dùng `@DataJpaTest`, rollback mặc định là hành vi đúng. Bạn chưa kiểm tra commit. Dùng `TestTransaction.flagForCommit(); end()` hoặc bài service/HTTP test không nằm trong test-managed TX, rồi đọc committed state độc lập.

### Lỗi C: @TransactionalEventListener(AFTER_COMMIT) không chạy

Kiểm tra method có thực sự chạy trong transaction do Spring quản lý không, event có được publish trong transaction không, event listener có được đăng ký, có `fallbackExecution` phù hợp không, có async executor không, và transaction đã commit hay rollback. Đừng ép listener chạy `BEFORE_COMMIT` chỉ để xanh.

### Lỗi D: afterCommit gửi notification lỗi, order vẫn tồn tại

Đây có thể là **committed-then-side-effect-failed**. Check DB committed row, notifier status, error propagation, retry policy và idempotency key. Sử dụng transactional outbox nếu cần bảo đảm có durable intent để gửi lại.

### Lỗi E: Kafka producer ack rồi consumer chưa update DB

Producer ack không đồng nghĩa consumer đã xử lý. Kiểm tra topic/key, group, partition assignment, serializer, listener readiness, retry/DLQ và transaction của consumer. Dùng Awaitility trên committed business state thay vì `verify(send())` mock.

### Lỗi F: CI đôi lúc thấy 0 row sau commit

Kiểm tra test có đọc từ replica chậm, giữ snapshot `REPEATABLE READ` cũ, dùng cache/persistence context, hay trỏ datasource container khác không. Nếu contract là async, hãy polling có giới hạn; nếu commit synchronous mà reader primary mới vẫn không thấy, xem rollback/commit failure.

### Lỗi G: Chạy riêng xanh, chạy parallel đỏ

Kiểm tra shared DB cleanup, publisher quét toàn outbox, Kafka group/topic reuse, WireMock global reset, Spring context cache và static mutable fixtures. Không tăng timeout như biện pháp đầu tiên khi các test đang xóa dữ liệu của nhau.

## 24. Chiến lược kiểm thử commit/after-commit trong CI

Một pipeline ổn định cần nhiều **tầng bằng chứng**. Chạy tất cả bằng một full-flow test làm lỗi khó khoanh vùng; chỉ dùng mock tests lại không kiểm chứng transaction/broker thật.

| Tầng test | Công cụ/thiết lập | Câu hỏi trả lời | Chi phí tương đối |
| --- | --- | --- | --- |
| Domain/service logic | JUnit 5, fake collaborators có chủ đích | Khi nào yêu cầu tạo order bị từ chối? | Thấp |
| Repository constraint | `@DataJpaTest` + PostgreSQL Testcontainers | SQL, unique/FK/NOT NULL thực hoạt động? | Vừa |
| Transaction atomicity | `@SpringBootTest`/context vừa đủ + PostgreSQL | Order/outbox cùng commit hoặc rollback? | Vừa |
| After-commit phase | Spring TestContext + listener/probe độc lập | Listener có chạy sau commit và không chạy sau rollback? | Vừa |
| Outbox publisher | PostgreSQL + Kafka Testcontainers | Publisher đọc committed row, broker ack, retry đúng? | Vừa–cao |
| HTTP integration | `RANDOM_PORT` + real HTTP client + PostgreSQL | Request thread commit state quan sát được? | Vừa–cao |
| Consumer integration | Kafka + PostgreSQL + Inventory stub | Consumer xử lý, commit và idempotency đúng? | Cao |
| Full-flow | HTTP → DB → outbox → Kafka → Inventory → DB | Hành trình nghiệp vụ hoàn tất trong môi trường test? | Cao |

Một pipeline có thể chạy tầng nhẹ sớm, các focused integration tests theo nhóm, rồi full-flow cho critical paths. Không yêu cầu tất cả chạy tuần tự; một số jobs độc lập có thể chạy song song khi resource isolation đủ mạnh.

### 24.1. Điều kiện nền

- JUnit Jupiter được chạy trên JUnit Platform; Maven/Gradle có test task/source set phù hợp.
- Spring Boot/Spring TestContext, JDBC/JPA, PostgreSQL driver, Spring Kafka và Testcontainers versions tương thích.
- Docker runtime có sẵn trên CI runner; không phụ thuộc PostgreSQL hoặc Kafka còn chạy trên laptop.
- Schema/migration được áp dụng xác định trên DB test; image versions được pin theo policy.
- Kết nối dùng dynamic properties/mapped ports, không hardcode `localhost:5432` nếu không có bảo đảm topology.
- Fixture có unique identifiers; tránh sleep cố định; async tests chờ committed state với timeout.
- Container logs, HTTP error body, broker topic/group, correlation ID và transaction error được lưu khi fail, **không lộ secret**.

### 24.2. Tên test và CI tag phải có nghĩa

```java
@Tag("integration")
@Testcontainers
@SpringBootTest
class OrderOutboxAtomicityIT {
    // ...
}
```

`@Tag("integration")` chỉ có tác dụng lọc nếu build thực sự cấu hình tag filtering. Suffix `*IT` là convention, không tự tạo Gradle `integrationTest` task hoặc Maven Failsafe execution. Khi tách suite, bảo đảm những test được dùng làm release gate **thực sự đã chạy** và report không bỏ sót những class theo naming convention.

### 24.3. Nếu phải tăng tốc suite, tối ưu đúng tầng

- Reuse Docker image pull cache và static container theo class/JVM khi được cô lập.
- Dùng context cache Spring hợp lý với vòng đời container.
- Chỉ khởi chạy Kafka ở test cần broker; repository constraint test không cần Kafka.
- Dùng focused tests cho nhiều error branches, full-flow cho một số hành trình cốt lõi.
- Không tắt publisher/consumer trong bài test tuyên bố kiểm chứng chúng.
- Không thay PostgreSQL bằng mock repository khi cần chứng minh commit thật.
- Không đặt `@DirtiesContext` trên mọi test rồi che chi phí bằng timeout lớn.

## 25. Ma trận tình huống: commit và tác dụng phụ sau commit

Một bộ integration test có thể bao gồm những trường hợp sau, tùy contract của ứng dụng:

| Mã | Given | When | Then / bằng chứng |
| --- | --- | --- | --- |
| `TX01` | Order hợp lệ | `saveAndFlush` trong test TX | SQL/mapping hoạt động, **chưa kết luận commit** |
| `TX02` | Test TX có row pending | Query từ reader độc lập trước commit | Không nhìn thấy row theo `READ COMMITTED` |
| `TX03` | Row đã commit bằng `TestTransaction` | Query reader độc lập | Thấy đúng committed row |
| `TX04` | Order + outbox hợp lệ | Service TX commit | Cả hai rows tồn tại sau commit |
| `TX05` | Outbox insert vi phạm constraint | Service TX rollback | Không có order/outbox row |
| `TX06` | Deferred constraint lỗi ở commit | Commit transaction | Không suy thành công từ flush |
| `TX07` | HTTP POST hợp lệ | Server thread xử lý | 202 và committed row visible |
| `TX08` | HTTP POST invalid | Controller/service từ chối | 4xx, không có committed effect |
| `TX09` | HTTP request 202 async | Poll committed state | Eventually visible/đạt trạng thái theo contract |
| `TX10` | Transaction rollback | Publish Spring domain event | AFTER_COMMIT listener không tạo effect |
| `TX11` | Transaction commit | Publish Spring domain event | AFTER_COMMIT listener thấy committed row |
| `TX12` | After-commit notifier fail | Service đã commit | DB còn row; failure/retry được xử lý |
| `TX13` | Audit `REQUIRES_NEW` | Outer rollback | Audit còn, order không còn, theo contract |
| `TX14` | Outbox row chưa commit | Publisher poll khác connection | Không gửi event đó |
| `TX15` | Outbox row committed | Publisher poll + Kafka send | Broker ack, marker đúng policy |
| `TX16` | Broker gửi lỗi | Publisher retry | Outbox vẫn retryable |
| `TX17` | Kafka ack rồi marker DB update lỗi | Publisher retry | Consumer idempotency, không double effect |
| `TX18` | Consumer commit DB, offset chưa commit | Redelivery | Một business effect |
| `TX19` | Inventory HTTP 503→201 | Consumer retry | Một operation key, state cuối đúng |
| `TX20` | Inventory xử lý nhưng response mất | Request retry | Không tạo duplicate reservation |
| `TX21` | Consumer async có retry chờ | Test teardown | Không còn job làm bẩn test khác |
| `TX22` | Nhiều test chạy parallel | DB/Kafka/stub dùng chung có scope | Không xóa/đọc nhầm fixture |
| `TX23` | Context cache + Testcontainers | Nhiều class liên tiếp | DataSource không trỏ container đã stop |
| `TX24` | Read replica trễ | Query ngay sau primary commit | Không nhầm lag với rollback |

Không nhất thiết phải triển khai tất cả trong một class. Mỗi test nên có **Given, When, Then** rõ, dùng resource tối thiểu đủ chứng minh mục tiêu và bổ sung assertions ở các ranh giới đã cam kết.

## 26. Bài tập thực hành

### Bài tập A — Phân biệt flush và commit

Tạo `OrderRepositoryIT` với PostgreSQL Testcontainers và `@DataJpaTest`:

1. Lưu order bằng `saveAndFlush`; đọc lại bằng repository trong test TX.
2. Tạo một reader độc lập ở `READ COMMITTED`; cho biết nó có thấy row **trước** commit hay không.
3. Dùng `TestTransaction.flagForCommit(); end()`; đọc lại qua reader mới.
4. Tạo một case rollback và xác minh reader sau completion không thấy row.
5. Giải thích vì sao `entityManager.clear()` không thay cho reader độc lập.

**Kết quả mong đợi:** phân biệt được SQL đã flush, own uncommitted reads và committed visibility. Không nhầm hành vi rollback mặc định của `@DataJpaTest` thành lỗi.

### Bài tập B — Atomicity order/outbox

Dùng `OrderService.create` có `@Transactional`, hai repositories dùng PostgreSQL thật:

1. Success: tạo order/outbox rồi query committed state, cả hai có.
2. Failure: gây constraint violation ở outbox sau khi order insert đã thực thi, cả hai không có.
3. Thử một version sai dùng `REQUIRES_NEW` ở outbox; quan sát vì sao atomicity có thể bị phá.
4. So sánh với một unit test mock OutboxRepository ném exception: hai bài đang chứng minh điều khác nhau ra sao?

**Kết quả mong đợi:** test nhìn thấy failure ở transaction boundary thật, không dựa vào mock invocation.

### Bài tập C — HTTP thread và dữ liệu đã commit

Viết `@SpringBootTest(webEnvironment=RANDOM_PORT)` với `TestRestTemplate`:

1. Gửi POST /orders hợp lệ với external ID riêng; assert HTTP status.
2. Đọc committed row qua JdbcTemplate ở test thread.
3. Thêm `@Transactional` trên test và quan sát vì sao rollback không dọn row của server thread.
4. Thiết kế cleanup theo ID/disposable schema, không `TRUNCATE` toàn bảng.
5. Giải thích nếu response 202 xảy ra **trước** DB write, bài test cần Awaitility thế nào.

**Kết quả mong đợi:** mô tả đúng transaction boundary giữa JUnit và embedded HTTP server.

### Bài tập D — @TransactionalEventListener theo phase

Thiết kế `OrderCreatedDomainEvent` và listener `AFTER_COMMIT`:

- Commit thành công: listener được gọi và reader độc lập thấy order.
- Rollback: listener AFTER_COMMIT không chạy; listener AFTER_ROLLBACK nếu có được kích hoạt theo contract.
- Listener ghi audit DB: dùng bean riêng `REQUIRES_NEW`, xác minh audit độc lập.
- Listener ném lỗi: quan sát transaction order đã commit nhưng callback effect thất bại.

**Kết quả mong đợi:** biết listener event không thay thế outbox delivery guarantee.

### Bài tập E — Durable outbox và Kafka

Khởi động PostgreSQL/Kafka Testcontainers, cho publisher đọc committed outbox:

1. Tạo outbox chưa commit và kiểm tra poller không thấy row.
2. Commit writer transaction, publisher poll và gửi event, kiểm tra broker ack.
3. Tạo Kafka outage; assert outbox còn retryable.
4. Mô phỏng broker ack rồi DB marker failure; cho publisher gửi lại.
5. Consumer thật nhận duplicate event nhưng business state chỉ được cập nhật một lần theo idempotency key.

**Kết quả mong đợi:** phân biệt DB commit, broker acknowledgement và consumer commit, hiểu at-least-once delivery.

### Bài tập F — Fault ở Inventory sau DB commit

Dùng Inventory HTTP stub trên port thật:

- Success: 201 RESERVED, consumer commit CONFIRMED.
- Temporary failure: 503 rồi 201, retry đúng số lần theo policy.
- Network timeout sau khi stub ghi nhận request: consumer không được tự giả định reservation chưa xảy ra.
- Client retry cùng operation key: assert request journal dùng cùng idempotency key; nếu provider state test có sẵn, assert một reservation nghiệp vụ.

**Kết quả mong đợi:** không đồng nhất HTTP response, transport error và committed business side effect.

### Câu hỏi tự kiểm tra

1. `saveAndFlush()` và commit khác nhau ở điểm nào?
2. Vì sao đọc một JPA entity trong cùng persistence context không chứng minh commit?
3. `@DataJpaTest` mặc định rollback có phù hợp khi kiểm tra constraint không? Vì sao?
4. `TestTransaction.end()` giải quyết được gì, và vì sao không nên áp cho HTTP server thread?
5. `@AfterTransaction` khác `@AfterEach` khi test-managed transaction đang chạy như thế nào?
6. Vì sao dữ liệu đã commit có thể không hiện ra ngay nếu reader dùng `REPEATABLE READ` snapshot cũ hoặc read replica?
7. `@TransactionalEventListener(AFTER_COMMIT)` bảo đảm điều gì và không bảo đảm điều gì?
8. Vì sao ghi database trong after-commit callback có thể cần `REQUIRES_NEW`?
9. Nếu callback sau commit ném exception, PostgreSQL có rollback commit trước đó không?
10. Transactional outbox giải quyết khoảng trống lỗi nào của direct after-commit send?
11. Kafka producer ack có đồng nghĩa consumer đã commit trạng thái DB không?
12. Vì sao Kafka transaction không thể tự biến PostgreSQL + Inventory HTTP thành một ACID transaction toàn cục?
13. Một request timeout có nghĩa Inventory chưa tạo reservation không?
14. Tại sao assertion không có event cần kiểm tra publisher lifecycle/checkpoint chứ không chỉ poll một lần?
15. Khi nào `TRUNCATE` trong teardown làm test parallel flaky?

## 27. Checklist trước khi chấp nhận test commit và after-commit

- [ ] Test xác định rõ mốc cần chứng minh: flush, commit, broker ack, consumer commit hay provider effect.
- [ ] Không dùng `verify(repository.save)` hoặc object fields thay cho committed database assertion.
- [ ] Reader kiểm tra commit chạy từ transaction/connection độc lập, đúng database/schema và isolation.
- [ ] Không giữ persistence context hoặc repeatable-read snapshot cũ khi kiểm tra async updates.
- [ ] `@DataJpaTest`/test-managed `@Transactional` rollback được hiểu đúng; không tuyên bố đã commit từ assertion trong cùng TX.
- [ ] `@Commit`, `@Rollback(false)`, `TestTransaction`, `@AfterTransaction` chỉ được dùng khi test thật sự cần mốc đó.
- [ ] PostgreSQL Testcontainers sử dụng schema/migration/constraints thật; không vô tình kết nối H2 hoặc DB ngoài ý muốn.
- [ ] Service `@Transactional` được gọi qua Spring proxy và các repositories cần atomicity dùng transaction manager phù hợp.
- [ ] Atomicity được kiểm tra ở cả success và failure path **sau transaction completion**.
- [ ] Nếu có `REQUIRES_NEW`, test mô tả rõ vì sao state inner có thể còn sau outer rollback.
- [ ] `afterCommit`/ `@TransactionalEventListener` được test theo phase commit/rollback, không chỉ theo method invocation.
- [ ] DB writes cần transaction mới sau commit được tách qua proxy hoặc TransactionTemplate phù hợp.
- [ ] Không xem application event trong RAM như bảo đảm Kafka delivery bền vững.
- [ ] Outbox được ghi cùng order transaction; publisher chỉ phát committed records theo thiết kế.
- [ ] Kafka producer ack được phân biệt với consumer handling và consumer DB commit.
- [ ] Fault sau Kafka ack/ trước DB marker update được xử lý bằng retry/idempotency.
- [ ] HTTP client/Inventory stub gây lỗi đúng tầng: HTTP 503 khác connection refused/timeout.
- [ ] Timeout/cancel không bị suy là rollback của side effect đã commit.
- [ ] Async assertions dùng polling có giới hạn trên committed state, không `Thread.sleep` thay readiness.
- [ ] Business keys/event IDs/operation keys độc lập theo test; retries giữ key của cùng operation.
- [ ] Teardown chờ worker quiescent hoặc cô lập được jobs; không xóa dữ liệu test khác.
- [ ] Spring context cache và Testcontainers lifecycle tương thích, không giữ endpoint đã stop.
- [ ] CI chạy với Docker/test dependencies thực, dynamic endpoints và logging đã mask secrets.
- [ ] Tên test và báo cáo CI không hứa nhiều hơn ranh giới thật đã kiểm chứng.

## 28. Tổng kết

Kiểm tra transaction trong integration test không chỉ là xác nhận lệnh `save` không ném exception. **Flush** đồng bộ SQL trong transaction; **commit** làm thay đổi trở thành committed state; một **reader độc lập** giúp quan sát kết quả đó theo isolation phù hợp. Với Spring TestContext, test-managed transaction của JUnit thường rollback; còn HTTP server và Kafka consumer thường có transactions riêng, không bị rollback bởi test thread.

Sau commit, tác dụng phụ như Spring event listener, Kafka publish hoặc Inventory HTTP call **không tự nằm trong cùng PostgreSQL transaction**. `@TransactionalEventListener(AFTER_COMMIT)` giúp chọn thời điểm callback nhưng không tạo bảo đảm durable delivery; `REQUIRES_NEW` tạo transaction độc lập chứ không phục hồi atomicity xuyên hệ thống; **transactional outbox** lưu ý định phát event cùng order, còn publisher/consumer cần retry và idempotency để ứng phó at-least-once processing.

Với module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**, một bộ test đáng tin cần đặt assertion đúng **ranh giới và thời điểm**: PostgreSQL Testcontainers cho commit/rollback thật, HTTP client để kiểm tra server request thread, Kafka Testcontainers để kiểm tra broker và consumer, HTTP stub để kiểm soát fault, cùng fixture/correlation ID và polling có giới hạn để quan sát kết quả cuối. Khi tách bạch các mốc này, “test xanh” mới trở thành bằng chứng rằng **dữ liệu và tác dụng phụ đã đạt đúng trạng thái nghiệp vụ**, chứ không chỉ code đã đi qua một method.
